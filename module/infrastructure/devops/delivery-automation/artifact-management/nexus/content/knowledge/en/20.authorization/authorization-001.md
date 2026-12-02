# Mô hình user, role và privilege trong Nexus

## Mục tiêu bài học

Sonatype Nexus Repository quản lý artifact được nhiều nhóm và hệ thống CI/CD cùng sử dụng. Developer có thể chỉ cần tải dependency; pipeline release cần publish vào hosted repository; người vận hành cần tạo repository và role; auditor cần xem cấu hình mà không được thay đổi. Nếu cấp quyền trực tiếp, rộng và không có quy ước, Nexus dễ tích lũy tài khoản dùng chung, role khó hiểu và privilege toàn cục vượt quá nhu cầu.

Nexus Repository sử dụng **Role-Based Access Control (RBAC)**: privilege xác định hành động được phép trên tài nguyên, role gom các privilege thành vai trò, và user/group được gán một hay nhiều role. Mô hình này quản lý quyền theo công việc thay vì cấp quyền riêng lẻ cho từng request.

Bài thuộc chương **Phân quyền** trong module vận hành Nexus Repository để quản lý hosted/proxy/group, Maven, npm, Docker registry, quyền truy cập và CI/CD. Sau bài học, bạn có thể:

- Giải thích quan hệ User, Role, Privilege, User Group, Default Role và Anonymous Role.
- Phân biệt quyền nội dung repository, quyền quản lý repository và quyền sử dụng tính năng Nexus.
- Thiết kế role theo nhiệm vụ: consumer, publisher, CI service account, repository admin và security auditor.
- Cấp browse/read/add/edit/delete đúng phạm vi; hiểu khác biệt giữa browse và read.
- Hiểu privilege cộng dồn, vì sao quyền hẹp không thể phủ định quyền rộng đã gán.
- Phân biệt quyền trên group endpoint với quyền truy cập trực tiếp từng member.
- Dùng Content Selector giới hạn namespace/path rồi gắn selector vào privilege và role.
- Quản lý anonymous access, Default Role và security realm an toàn.
- Kiểm tra effective permissions, audit user/role và xử lý 401/403.
- Áp dụng least privilege cho CI/CD, token, offboarding và review định kỳ.

> **Phạm vi:** Nexus Repository 3.x và RBAC theo tài liệu Sonatype hiện hành. Tên menu/UI, security realm, quyền API và một số hành vi khác nhau theo phiên bản/edition. Các role, repository và user trong bài là ví dụ. Xác nhận privilege trên instance trước production; không suy quyền chỉ từ tên hiển thị.

## 1. RBAC gồm những đối tượng nào?

| Thành phần | Vai trò | Câu hỏi nó trả lời |
|---|---|---|
| **User** | Danh tính người hoặc service account đăng nhập Nexus | Ai đang thực hiện request? |
| **User Group** | Nhóm danh tính do Nexus hoặc identity provider quản lý | Những user nào có chung membership? |
| **Role** | Tập hợp privilege, có thể bao gồm role khác | Người này làm nhiệm vụ gì? |
| **Privilege** | Quyền cụ thể trên repository, namespace hoặc tính năng Nexus | Được phép thực hiện hành động nào? |
| **Security Realm / Identity Provider** | Nơi xác thực và cung cấp danh tính/group | Danh tính được xác thực từ đâu? |
| **Default Role** | Privilege tự động cấp cho mọi user đã xác thực | Mọi authenticated user có quyền nền nào? |
| **Anonymous Role** | Quyền của request không xác thực khi anonymous access bật | Người chưa đăng nhập được làm gì? |

Quan hệ tổng quát:

~~~mermaid
flowchart TD
    Identity["Identity Provider / Security Realm"] --> User["User"]
    Identity --> Groups["User Groups"]
    GroupRole["Group mapping"] --> Groups
    User --> Assigned["Assigned Roles"]
    Groups --> Assigned
    Default["Default Role"] --> Effective["Effective privileges"]
    Assigned --> Effective
    Privileges["Privileges"] --> Role["Role"]
    Nested["Included Roles"] --> Role
    Role --> Assigned
    Anonymous["Anonymous User + Anonymous Role"] --> Unauth["Unauthenticated request"]
    Unauth --> EffectiveAnon["Anonymous effective privileges"]
~~~

Sơ đồ mô tả cấu trúc khái niệm. Cấu hình cụ thể có thể đến từ local realm, LDAP/AD hoặc identity provider được hỗ trợ. Một user có thể nhận role trực tiếp, qua group và từ Default Role; khi kiểm tra quyền cần tính tất cả nguồn này.

### 1.1. User: người hoặc hệ thống gọi Nexus

User có thể đại diện cho developer đăng nhập UI, CI service account publish package, deployment agent tải installer, auditor đọc thông tin hoặc administrator quản trị repository/security.

Không dùng chung một user như build-bot cho mọi pipeline nếu các pipeline cần quyền và vòng đời khác nhau. Danh tính riêng giúp xác định log, giới hạn tác động khi lộ token, rotate credential và offboard chính xác.

### 1.2. User Group: quản lý theo nhóm

Ví dụ group:

- platform-engineers
- payments-developers
- release-automation
- security-auditors

Nếu dùng LDAP/Active Directory hoặc identity provider, membership có thể được quản lý bên ngoài Nexus. Sonatype khuyến nghị tận dụng external identity management khi phù hợp để giảm công việc tạo/sửa user thủ công. (https://help.sonatype.com/en/users.html)

Group không thay thế role. Mô hình dễ quản lý là gán role theo chức năng cho group, sau đó cập nhật membership ở identity provider. Ví dụ payments-developers nhận payments-read; payments-release-ci nhận payments-publish.

### 1.3. Role: gom quyền theo trách nhiệm

Role là tập privilege liên quan đến một nhiệm vụ. Ví dụ maven-consumer có browse/read trên repository group; npm-publisher có quyền deploy vào npm hosted; repo-auditor có quyền đọc cấu hình mà không sửa đổi.

Role có thể lồng role khác để tái sử dụng. Cần kiểm tra role được bao gồm để tránh kế thừa quyền rộng. Role không phải deny policy; nó chỉ thêm privilege vào effective permissions.

### 1.4. Privilege: quyền thực thi cụ thể

Nexus có các nhóm privilege chính:

1. **Repository content privileges**: browse, read, add, edit, delete nội dung.
2. **Repository management privileges**: tạo, đọc, cập nhật hoặc xóa cấu hình repository.
3. **Application/function privileges**: truy cập UI, security, task, script, logging, health check và tính năng quản trị.

Privilege được gán vào role; role được gán cho user/group. (Sonatype: https://help.sonatype.com/en/access-control.html và https://help.sonatype.com/en/privileges.html)

## 2. Luồng xác thực và phân quyền

Hai câu hỏi cần tách:

- **Authentication (xác thực):** Nexus hoặc security realm xác định identity nào đang gọi.
- **Authorization (ủy quyền):** Nexus tính effective privileges của identity và quyết định hành động có được phép hay không.

~~~mermaid
sequenceDiagram
    participant Client as Developer / CI
    participant Realm as Security Realm / IdP
    participant Nexus as Nexus Repository
    participant RBAC as RBAC evaluator
    participant Repo as Repository
    Client->>Nexus: Request + credential/token
    Nexus->>Realm: Authenticate identity
    Realm-->>Nexus: User + groups
    Nexus->>RBAC: Load roles and privileges
    RBAC-->>Nexus: Effective permissions
    Nexus->>RBAC: Authorize action on repository/path
    alt Allowed
        RBAC-->>Nexus: Grant
        Nexus->>Repo: Execute request
        Repo-->>Client: Response
    else Denied
        RBAC-->>Nexus: Deny
        Nexus-->>Client: 401/403 (context dependent)
    end
~~~

Ví dụ Maven deploy gửi request tới hosted repository. Realm xác thực service account. Nexus tính role/privilege account nhận từ direct assignment, group và Default Role. Sau đó Nexus kiểm tra quyền trên repository và thao tác deploy.

Không coi 401 và 403 là cùng lỗi:

- **401 Unauthorized** thường liên quan credential thiếu, sai, hết hạn hoặc authentication scheme/realm không đúng.
- **403 Forbidden** thường cho biết identity đã được nhận diện nhưng không có quyền thực hiện hành động.
- Một số endpoint/proxy có thể trả 404 để không tiết lộ tài nguyên hoặc khi path/repository không tồn tại; xem status cùng Nexus log và request thực.

## 3. Privilege nội dung repository: browse, read, add, edit, delete

| Action | Ý nghĩa | Ví dụ |
|---|---|---|
| **browse** | Xem/list component và asset qua Browse/UI hoặc chức năng browse | Xem artifact trong repository |
| **read** | Tải/đọc component và asset | GET Maven JAR, npm tarball, Docker blob |
| **add** | Tạo nội dung bằng thao tác POST tương ứng | Một số upload/client/REST operation |
| **edit** | Cập nhật/ghi nội dung bằng thao tác PUT tương ứng | Hầu hết client deploy dùng PUT |
| **delete** | Xóa nội dung | Xóa component/asset theo request được hỗ trợ |

### 3.1. Browse không đồng nghĩa Read

User có thể cần xem danh sách artifact mà không được tải file. Khi đó role có thể có browse nhưng không có read, theo version và API behavior đang chạy. Consumer dùng Maven/npm/pip/Docker cần read để tải nội dung; browse hữu ích cho UI nhưng không thay thế read.

Cần chú ý behavior tìm kiếm qua các phiên bản. Sonatype ghi nhận Nexus 3.57.0 thay đổi yêu cầu read khi search, nhưng từ **3.76.0** hành vi đã được khôi phục để search không còn yêu cầu read. Nếu chỉ cần xem kết quả search/browse mà không tải artifact, dùng nx-search-read và browse privileges phù hợp, rồi test đúng instance. (https://help.sonatype.com/en/privileges.html)

### 3.2. Add và Edit khác nhau ở HTTP method

Sonatype mô tả **edit** cho HTTP PUT và **add** cho POST. Nhiều build client deploy bằng PUT; một số ngoại lệ như Python/Twine dùng POST. REST API và UI upload component cũng có thể dùng POST. Vì vậy publisher có thể cần cả add và edit tùy format/client. (Sonatype Support, cập nhật 18-02-2026: https://support.sonatype.com/hc/en-us/articles/360013609554-What-is-the-difference-between-add-and-edit-privileges-for-repositories)

Không cấp add+edit cho mọi user chỉ vì một công cụ có lúc thất bại. Xác định HTTP method và repository privilege cần thiết; thử trên staging rồi cấp action cần cho publisher identity.

### 3.3. Delete nên tách khỏi Publish

Thông thường CI release chỉ cần publish package mới; xóa artifact cần quyền riêng và quy trình phê duyệt. Tách artifact-publisher khỏi artifact-cleaner giúp giảm tác động khi token publish bị lộ hoặc pipeline chạy nhầm.

Deployment Policy của repository kiểm soát redeploy; privilege xác định user có quyền thực hiện hành động. Không dùng delete/allow redeploy làm cách sửa version release đã phát hành nếu quy trình yêu cầu immutable artifact.

## 4. Repository privilege và Application privilege

| Phạm vi | Ví dụ | Mục đích |
|---|---|---|
| Repository View | nx-repository-view-maven2-maven-public-read | Đọc một Maven group/repository |
| Repository View wildcard | nx-repository-view-*-*-read | Đọc nhiều/all repository theo wildcard |
| Repository Content Selector | Selector + format/repository + actions | Giới hạn thao tác theo content path/namespace |
| Repository administration | Privilege tạo/đọc/sửa/xóa repository | Quản trị cấu hình |
| Security/Users/Roles | Privilege trên users, roles, privileges | Quản trị danh tính và quyền |
| Settings/Tasks/Scripts | Privilege tính năng tương ứng | Thao tác quản trị Nexus |

Một số privilege name phụ thuộc format, repository name và phiên bản. Chọn từ danh sách privilege trên instance thay vì tự gõ tên chưa xác minh. Nexus dùng wildcard permission model cho một số privilege; wildcard cần review đặc biệt vì có thể mở rộng phạm vi ngoài dự kiến.

Không cấp nx-all cho developer, build agent hoặc auditor chỉ vì cần một thao tác UI. nx-all là phạm vi quản trị rất rộng; service account phải nhận privilege tối thiểu tương ứng nhiệm vụ.

## 5. Privilege cộng dồn, không có deny

Nexus cấp quyền bằng cách tổng hợp tất cả privilege của user. Nếu một role cấp read toàn repository, thêm một role selector hẹp không thể thu hồi quyền rộng đó. Một privilege không có hiệu lực phủ định privilege khác.

Ví dụ:

~~~text
Role A: payments-read
  - read com/acme/payments/** trong maven-internal

Role B: all-maven-read
  - read toàn bộ maven-internal

User: alex
  - Role A
  - Role B
~~~

Kết quả: Alex đọc được cả namespace Payments và mọi namespace khác trong maven-internal vì Role B vẫn cấp quyền rộng. Role A không thu hẹp quyền Role B.

**Cách thiết kế đúng là cấp quyền từ đầu theo phạm vi cần thiết.** Khi user không còn cần quyền rộng, gỡ role/privilege rộng khỏi mọi direct/group/default assignment; không thêm một policy deny kỳ vọng sẽ ghi đè.

### 5.1. Default Role ảnh hưởng mọi authenticated user

Default Role được gán tự động cho tất cả user đã xác thực. Role này nên chứa quyền nền chung, không chứa quyền write/admin hoặc read wildcard trừ khi mọi user thực sự cần.

Ví dụ quyền nền có thể gồm quyền tối thiểu để truy cập UI/health hoặc read công khai theo chính sách tổ chức. Kiểm tra effective permissions của service account và người dùng sau khi thay đổi Default Role. (https://help.sonatype.com/en/access-control.html)

### 5.2. Anonymous Role là một nguồn quyền riêng

Anonymous user là identity cho request không đăng nhập khi anonymous access bật. Tài liệu Sonatype mô tả role mặc định nx-anonymous cho read/search/browse tất cả repository. Sonatype khuyến nghị tránh role anonymous mặc định trong production nếu không cần. Nếu cần public read, tạo role hẹp theo repository công khai. (https://help.sonatype.com/en/anonymous-access.html)

Tắt anonymous access buộc client xác thực. Nếu registry cần public read, chỉ cho anonymous browse/read trên repository công khai cụ thể; không mở wildcard mọi format/repository. Test request chưa đăng nhập để chắc private hosted không bị lộ qua group.

## 6. Thiết kế role theo nhiệm vụ

Một role tốt mô tả **công việc** thay vì tên cá nhân.

| Role | Privilege tiêu biểu | Không nên có |
|---|---|---|
| maven-consumer | browse/read maven-public | add/edit/delete |
| npm-consumer | browse/read npm-public | publish |
| payments-publisher | add/edit hoặc selector privilege trên Payments hosted | delete, nx-all |
| release-auditor | read thông tin repository cần audit | write, delete, security admin |
| repository-operator | Quản lý repository/task được phép | Quản trị toàn bộ security nếu không cần |
| security-admin | User/group/role/privilege/realm theo nhiệm vụ | Dùng token cho pipeline thường ngày |

Tên role có thể theo team + nhiệm vụ + scope, ví dụ payments-maven-publish. Mô tả cần nêu owner, repository, namespace, mục đích và quy trình request/review.

### 6.1. Consumer chỉ đọc Maven group

Giả sử hosted maven-internal-releases, proxy maven-central-proxy và group maven-public. Consumer chỉ cần tải dependency qua group:

- Tạo role maven-public-consumer.
- Gán browse/read trên maven-public.
- Không gán add/edit/delete.
- Gán role cho group developers hoặc service account consumer.

Quyền group cho phép truy cập content qua endpoint group như một repository tổng hợp. Theo Sonatype, quyền group không tự cấp quyền truy cập member repository trực tiếp. User có thể đọc artifact hosted qua group nếu member nằm trong group và group privilege cho phép, nhưng không nhất thiết truy cập trực tiếp hosted URL. (https://help.sonatype.com/en/privileges.html)

### 6.2. Publisher chỉ ghi hosted

Release CI publish Maven vào maven-internal-releases:

- Tạo role maven-release-publisher.
- Gán add/edit cho hosted cần publish, tùy HTTP method/client.
- Không gán read toàn bộ repository nếu pipeline không cần.
- Không gán delete hoặc repository administration.
- Chỉ protected release pipeline nhận token publisher.

Một deploy request có thể cần read metadata hoặc kiểm tra version trước upload. Nếu vậy cấp read trên repository cụ thể sau khi xác minh, không đưa wildcard read.

### 6.3. Tách quyền theo service account

| Service account | Read | Publish | Delete | Mục đích |
|---|---|---|---|---|
| ci-pr-reader | Public/group + dependency cần thiết | Không | Không | Build/test PR |
| ci-release-payments | Dependency cần thiết | Payments hosted | Không | Release bảo vệ |
| ci-deploy-fetcher | Repository release | Không | Không | Tải artifact triển khai |
| ci-cleanup | Metadata cần thiết | Không | Scope được duyệt | Cleanup riêng có approval |

Không tái sử dụng publisher token cho PR từ fork hoặc job chạy code chưa tin cậy. Build scripts có thể thực thi code; token publish chỉ nên tồn tại ở bước upload sau release gate.

## 7. Content Selector: giới hạn quyền theo namespace/path

Repository View privilege thường cấp quyền trên toàn repository. Nếu nhiều team chia sẻ một hosted nhưng chỉ cần ghi namespace riêng, Content Selector có thể giới hạn phạm vi content của custom privilege.

Chuỗi cấu hình:

~~~text
Content Selector
      ↓
Repository Content Selector Privilege
      ↓
Role
      ↓
User Group / User
~~~

Content Selector dùng biểu thức CSEL để chọn path/component. Sau khi tạo selector, tạo loại privilege **Repository Content Selector**, chọn selector/repository/actions rồi gán privilege cho role. (https://help.sonatype.com/en/content-selectors.html)

Ví dụ Maven selector cho namespace Payments:

~~~text
path =^ "/com/acme/payments/"
~~~

Tạo privilege chỉ trên Maven hosted maven-internal với action cần thiết (ví dụ add/edit, và read nếu publisher cần đọc), gán vào role payments-publisher rồi gán role cho group/service account.

### 7.1. Selector không tự cấp quyền

Tạo selector chưa có nghĩa user được phép làm gì. Nếu selector chưa được gắn vào privilege, privilege chưa vào role hoặc role chưa gán cho identity, không có quyền được trao.

### 7.2. Selector không thu hồi quyền rộng

Nếu user cũng có nx-repository-view-*-*-read hoặc role đọc toàn repository, selector hẹp không thể thu hồi quyền đó. Audit effective roles và Default Role.

Sonatype khuyến nghị Content Selector chủ yếu để cấp write access vào namespace cho team và tránh expression âm tính/phức tạp. Nếu private content cần read boundary chắc chắn, tách hosted/private group và cấp read riêng thường dễ kiểm chứng hơn. (https://help.sonatype.com/en/administration-best-practices.html)

### 7.3. Kiểm thử selector

| Path | Kỳ vọng selector Payments |
|---|---|
| /com/acme/payments/billing/1.2.0/billing-1.2.0.pom | Match |
| /com/acme/payments/api/2.0/api-2.0.jar | Match |
| /com/acme/payroll/service/1.0/service-1.0.jar | Không match |
| /com/acme/analytics/report/3.1/report-3.1.jar | Không match |

Dấu slash sau namespace giúp tránh prefix match nhầm như payments với payroll. Dùng selector Preview và test bằng publisher account trên staging. Quyền thực thi phụ thuộc action, repository, role và các privilege khác.

## 8. Quyền trên group và member repository

Group repository là endpoint tổng hợp hosted/proxy members. Client có thể chỉ biết URL group; quyền truy cập qua group vì vậy có ý nghĩa riêng.

| Privilege được cấp | Hành động user có thể làm |
|---|---|
| Read/browse trên group | Đọc/browse nội dung group trả về từ member |
| Read trực tiếp trên hosted | Truy cập trực tiếp hosted URL |
| Read trên proxy | Truy cập trực tiếp proxy URL |
| Read group nhưng không có member direct privilege | Có thể đọc qua group, nhưng không nhất thiết mở được member endpoint trực tiếp |

Ví dụ maven-company gồm private hosted maven-payments và public proxy. User có read trên group có thể lấy package Payments qua group URL; điều này không có nghĩa họ có read trực tiếp hosted endpoint. Ngược lại, read wildcard toàn repository có thể mở rộng phạm vi ngoài dự kiến.

**Thiết kế bảo mật:** không đưa private member vào group được cấp cho audience công khai. Tách maven-public và maven-payments-private; chỉ group private chứa hosted private và chỉ role Payments đọc group đó.

~~~mermaid
flowchart TD
    Central["maven-central-proxy"] --> Public["maven-public group"]
    Public --> Devs["General developers: read public"]
    PaymentsHosted["maven-payments hosted"] --> PaymentsGroup["maven-payments-private group"]
    PaymentsGroup --> Payments["Payments: read private"]
    ReleaseCI["Payments release CI"] -->|"Selector/add+edit"| PaymentsHosted
~~~

## 9. Anonymous access, Default Role và security realms

### 9.1. Anonymous access

Khi anonymous access bật, request chưa đăng nhập được xử lý theo anonymous user và role tương ứng. Có thể cấu hình trong:

- Nexus One UI: **Settings → Security → Anonymous Access**.
- Classic UI: **Settings → Anonymous Access**.

Bật/tắt cần privilege đọc/cập nhật settings phù hợp. Nếu tổ chức không cần public downloads hoặc anonymous UI, tắt anonymous access để buộc request xác thực. Nếu cần public read, tạo role custom với browse/read đúng repository công khai. (https://help.sonatype.com/en/anonymous-access.html)

### 9.2. Default Role

Default Role cấp cho mọi authenticated user. Role này nên chứa quyền chung tối thiểu. Không đưa read wildcard, write hoặc wildcard admin vào Default Role nếu mọi user không thực sự cần.

Khi user mới được tạo hoặc group mapping thay đổi, đánh giá Default Role để biết quyền nền tự động được nhận.

### 9.3. Security realms và identity provider

Security realm xác định nguồn danh tính/nhóm. Nexus có local user realm và tích hợp identity management được hỗ trợ. Best practice là quản lý user/group trong external identity provider khi tổ chức đã có onboarding/offboarding chuẩn.

Khi cấu hình realm:

- Chỉ bật realm cần thiết.
- Kiểm tra authentication realm và authorization/group mapping.
- Đảm bảo group membership đồng bộ đúng.
- Thử đăng nhập bằng user bình thường và service account.
- Giữ quy trình recovery/admin đã được kiểm tra.
- Khi disable realm/offboard group, xác minh token/session và quyền còn hiệu lực theo policy.

Không giả định LDAP group hiển thị giống local group; kiểm tra realm cụ thể.

## 10. Tạo user, role và privilege trong UI

Tên menu thay đổi theo Nexus UI/version, nhưng quy trình khái niệm:

### 10.1. Tạo hoặc liên kết user

1. Mở **Settings → Security → Users**.
2. Chọn realm phù hợp.
3. Tạo local user nếu dùng local realm, hoặc xác minh user/group từ identity provider.
4. Gán role theo quy trình onboarding.
5. Không dùng username chung cho nhiều con người.

Tài khoản local cần password policy, owner và expiry/rotation. Service account cần owner và job sử dụng token.

### 10.2. Tạo privilege

1. Mở **Settings → Security → Privileges**.
2. Chọn **Create Privilege**.
3. Chọn Repository View, Repository Content Selector, Application hoặc loại khác.
4. Chọn format/repository/action hoặc selector theo biểu mẫu.
5. Đặt tên/mô tả thể hiện scope.
6. Save và kiểm tra privilege trong role editor.

Tạo privilege theo repository và hành động cần thiết. Repository-specific privilege thường dễ review hơn wildcard.

### 10.3. Tạo role

1. Mở **Settings → Security → Roles**.
2. Chọn **Create Role**.
3. Chọn Nexus role nếu tạo role thủ công.
4. Nhập Role ID, Role Name và mô tả.
5. Chọn **Edit Privileges**, thêm privilege cần thiết.
6. Chỉ include role khác nếu hiểu toàn bộ quyền kế thừa.
7. Save; kiểm tra danh sách privilege thực tế.

Theo Sonatype, quản lý role yêu cầu nx-roles hoặc nx-all; tạo/sửa/xóa role cần quyền phù hợp như nx-privilege-read hoặc nx-all. Quyền chính xác phụ thuộc phiên bản và thao tác. (https://help.sonatype.com/en/roles.html)

### 10.4. Gán role

Gán role trực tiếp cho user hoặc group tương ứng. Nếu dùng external realm, mapping group tới Nexus role theo cơ chế realm đó. Sau khi gán, đăng nhập bằng user thử nghiệm và kiểm chứng effective permissions; không chỉ dựa trên danh sách role hiển thị.

## 11. API quản lý users, roles và privileges

Nexus cung cấp REST API cho security management. API reference của instance (thường ở **System → API**) là nguồn chuẩn về path, schema, auth và quyền cần thiết.

Ví dụ endpoint liệt kê users và roles:

~~~bash
# Credential lấy từ secret store
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_PASSWORD" \
  -H "accept: application/json" \
  "https://nexus.example.org/service/rest/v1/security/users"

curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_PASSWORD" \
  -H "accept: application/json" \
  "https://nexus.example.org/service/rest/v1/security/roles"
~~~

Đây là ví dụ read-only. Không để credential thật trong script, shell history hoặc output. User API với external realm có thể trả danh sách giới hạn/pagination khác theo thiết kế. Kiểm tra API docs instance trước khi automation. (https://help.sonatype.com/en/security-management-api.html; https://support.sonatype.com/hc/en-us/articles/360049994094-How-to-create-a-list-of-users-and-permissions-in-Nexus-Repository-3)

Workflow Infrastructure as Code:

1. Lưu role/privilege design trong Git dưới dạng khai báo có review.
2. Đọc cấu hình hiện tại từ API và so desired state.
3. Validate repository/selector tồn tại trước khi tạo privilege phụ thuộc.
4. Apply bằng service account quản trị hạn chế.
5. Test quyền bằng consumer/publisher identity riêng.
6. Lưu audit record, response và rollback plan.
7. Không tự động cấp nx-all để script “chạy cho chắc”.

## 12. Thiết kế authorization cho CI/CD

### 12.1. Tách pipeline theo nhu cầu

| Pipeline | Cần quyền gì? | Identity |
|---|---|---|
| Pull Request build | Read dependency | PR read-only |
| Main branch validation | Read dependency, có thể đọc artifact test | CI reader |
| Protected release | Read dependency và publish hosted cụ thể | Release publisher |
| Deployment | Read release artifact | Deploy consumer |
| Cleanup | Delete repository/path theo policy | Cleanup account riêng |
| Platform administration | Quản lý repository/security | Admin có kiểm soát |

Không cấp token publish cho fork PR, job chưa tin cậy hoặc test chạy arbitrary code. Service account cần tên, owner, mục đích, repository scope, expiry, rotation và nơi lưu secret.

### 12.2. Ví dụ Maven publisher

Role payments-maven-publisher có add/edit trên hosted maven-payments-releases; nếu client cần, thêm read repository-specific. Group payments-release-ci map vào role. Service account chỉ dùng token ở bước mvn deploy của protected pipeline.

### 12.3. Ví dụ npm publisher

Role web-platform-npm-publisher có quyền publish vào npm-web-hosted; consumer role chỉ read npm-public group. Không dùng cùng npm token write cho mọi developer nếu họ chỉ cần npm install.

### 12.4. Ví dụ Docker pull/push

Tách role pull image khỏi role push. Puller cần read trên Docker repository/endpoint. Publisher cần action deploy tương ứng Docker Registry API và Nexus format. Docker có connector/realm/port riêng theo cấu hình; kiểm thử đúng endpoint và account thay vì suy từ Maven privilege.

### 12.5. Rotate và revoke credential

1. Xác định mọi job/runner đang dùng token.
2. Cấp credential mới theo quy trình nếu cần tránh downtime.
3. Cập nhật secret store và xác minh job mới.
4. Revoke/disable credential cũ.
5. Kiểm tra audit/request log sau thời điểm revoke.
6. Ghi owner, timestamp và incident/change ID.

Không giữ credential cũ vô hạn vì lo gián đoạn build; cũng không xóa user trước khi hiểu job còn phụ thuộc.

## 13. Audit và kiểm thử effective permissions

Chỉ đọc role config không đủ. Test hành vi thực tế bằng identity của từng persona.

### 13.1. Ma trận quyền mẫu

| Thử nghiệm | Identity | Kết quả mong đợi |
|---|---|---|
| GET dependency từ public group | ci-pr-reader | ALLOW |
| GET private Payments qua private group | payments-consumer | ALLOW |
| GET private Payments qua public group không chứa private member | general-reader | DENY/404 theo endpoint |
| Upload vào Payments hosted | payments-publisher | ALLOW |
| Upload vào Analytics hosted | payments-publisher | DENY |
| Delete release package | payments-publisher | DENY |
| Sửa user/role | payments-publisher | DENY |
| Đọc repository settings | release-auditor | Theo privilege audit |
| Request không auth vào private group | Anonymous | DENY |
| Read public artifact anonymous | Anonymous | Chỉ ALLOW nếu policy yêu cầu |

Kết quả thực tế có thể là 401, 403 hoặc 404 theo endpoint/cấu hình. Tiêu chí là identity không thực hiện được action trái phạm vi.

### 13.2. Kiểm tra mọi nguồn cấp role

Với một user, audit direct roles, group roles, nested roles, Default Role, Anonymous Role nếu chưa xác thực, wildcard privileges, Content Selector privileges và group membership.

Tìm nx-all, wildcard *, repository-wide read, add/edit/delete và quyền quản lý users/roles. Đảm bảo role narrow không bị mở rộng bởi assignment khác.

### 13.3. Review định kỳ

Lịch review theo policy, ví dụ mỗi quý và sau thay đổi team/role. Nội dung:

- User không còn active hoặc owner đã rời tổ chức.
- Service account không có owner hoặc hết mục đích.
- Token/password không còn dùng.
- Role không còn được gán.
- Privilege wildcard không có justification.
- Anonymous access có còn cần thiết.
- Default Role có quyền nền quá rộng.
- Group/member thay đổi khiến private content xuất hiện qua endpoint rộng.
- CI pipeline có quyền publish/delete ngoài phạm vi.

Audit cần có owner, kết quả, exception expiry và ticket xử lý.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Đăng nhập thất bại/401 | Password/token sai, realm không đúng, credential expired | Xác minh realm, auth header, user state và IdP |
| Đăng nhập được nhưng GET 403 | Thiếu read privilege hoặc role/group mapping | Kiểm tra effective role và repository privilege |
| Browse được nhưng tải artifact 403 | Có browse nhưng thiếu read | Cấp read nếu nhiệm vụ cần download |
| Search không thấy nhưng GET URL được | Search privilege/behavior khác direct read | Kiểm tra nx-search-read, browse và version |
| Upload Maven/npm/Docker 403 | Thiếu add/edit hoặc permission format-specific | Xem HTTP method, repository privilege/client |
| PUT thành công nhưng POST fail | Có edit nhưng thiếu add | Xác định method, test staging, cấp action cần |
| Role hẹp nhưng user đọc toàn repo | Role khác/Default Role/wildcard cấp quyền rộng | Audit mọi role assignment |
| User thấy artifact qua group nhưng không vào member URL | Có quyền group, không có direct member privilege | Group endpoint/member scope có thể đúng |
| Anonymous đọc private content | Anonymous read wildcard hoặc group chứa private | Tắt anonymous/custom role, tách group |
| Thay role nhưng hành vi không đổi | Role qua group/default/nested hoặc permission cache/version | Tính effective roles, xác minh phiên bản và test mới |
| Content Selector không giới hạn user | Selector chưa gắn privilege/role hoặc có quyền rộng | Kiểm tra selector chain và mọi role |
| CI publish mọi repository | Wildcard/write privilege quá rộng hoặc admin token | Thu hẹp role, rotate token, kiểm tra log |

### 14.1. Browse được nhưng không download được

Browse và read là hai quyền khác nhau. Consumer cần read để tải artifact. Nếu chỉ cần UI browse/search, không tự động cấp read wildcard; kiểm tra behavior theo Nexus release vì search privilege đã thay đổi giữa các version.

### 14.2. Có read trên group nhưng không read member URL

Đây có thể là hành vi được thiết kế: quyền group cho phép truy cập qua group endpoint; privilege group không tự cấp quyền member direct. Kiểm tra URL client đang dùng và role trước khi thay cấu hình.

### 14.3. Content Selector không ngăn được quyền rộng

Selector chỉ thêm privilege giới hạn content; nó không deny. Tìm role khác hoặc Default Role đang cấp read rộng, rồi gỡ assignment không phù hợp. Nếu dữ liệu thực sự private, tách repository/group theo boundary và cấp read cho audience được duyệt.

### 14.4. Add/Edit nhầm với Deployment Policy

Add/edit kiểm soát quyền HTTP operation. Deployment Policy kiểm soát redeploy theo path/version. Nếu mục tiêu là không overwrite release, cấu hình Disable redeploy và test; đừng dùng privilege để thay Deployment Policy.

## 15. Bài tập thực hành

### Bài 1 — Thiết kế role consumer và publisher

Tổ chức có maven-public group, maven-payments-releases hosted và maven-analytics-releases hosted.

1. Tạo maven-public-consumer chỉ browse/read group public.
2. Tạo payments-publisher chỉ add/edit hosted Payments.
3. Gán role cho group tương ứng.
4. Dùng identity thử nghiệm kiểm tra GET/upload/delete.
5. Chứng minh publisher Payments không publish vào Analytics.

### Bài 2 — Tìm privilege làm rò private package

User chỉ có payments-reader theo thiết kế nhưng vẫn tải được package Analytics. Tìm các nguồn cấp quyền: Default Role, nested role, group membership, wildcard repository privilege, anonymous role hoặc group read rộng. Viết kế hoạch loại bỏ quyền không phù hợp.

### Bài 3 — Content Selector cho namespace

Tạo selector /com/acme/payments/, privilege trên Maven hosted, gán role publisher. Kiểm thử path Payments, Payroll và Analytics; thêm role có read toàn repository và quan sát vì sao selector không thu hồi read rộng.

### Bài 4 — Add hay Edit?

Một pipeline Maven deploy dùng PUT, còn upload Python dùng POST. Giải thích privilege có thể cần cho mỗi request, vì sao phải xem client method/version, và vai trò Deployment Policy khi chống redeploy.

### Bài 5 — Anonymous access

Public proxy cho developer chưa đăng nhập tải package public; hosted nội bộ chứa artifact bí mật. Thiết kế custom anonymous role chỉ read/browse repository public, group public không chứa private hosted và test request anonymous đến private path.

### Bài 6 — Audit CI credentials

Một token ci-admin dùng chung cho PR, release, deploy và cleanup. Thiết kế service account/role/token cho từng job, mô tả rotate/revoke và ma trận kiểm thử.

## 16. Checklist nghiệm thu

- [ ] Mọi user/service account có owner, mục đích và security realm rõ ràng.
- [ ] Group membership và external identity mapping được kiểm tra.
- [ ] Role theo nhiệm vụ, có mô tả và owner.
- [ ] Privilege chỉ gồm repository, namespace và action cần thiết.
- [ ] Read/browse được phân biệt; consumer có read đúng repository.
- [ ] Add/edit được chọn theo HTTP method/client; không nhầm Deployment Policy.
- [ ] Delete và administration tách khỏi publisher role.
- [ ] Không có wildcard/nx-all ngoài exception có phê duyệt.
- [ ] Default Role chỉ chứa quyền nền cho authenticated user.
- [ ] Anonymous access tắt nếu không cần; nếu cần dùng custom role giới hạn repository.
- [ ] Không có privilege rộng làm vô hiệu selector hẹp.
- [ ] Selector được nối đầy đủ: selector → privilege → role → group/user.
- [ ] Group endpoint và direct member access được test riêng.
- [ ] Private hosted không được đưa vào public group ngoài chủ đích.
- [ ] CI read, publish, deploy và cleanup dùng identity riêng.
- [ ] Token không lưu Git/log; có expiry, rotation và revoke procedure.
- [ ] Test ALLOW/DENY bằng identity của từng persona.
- [ ] Audit user/role/privilege định kỳ và sau thay đổi team/repository.
- [ ] Security API automation dùng schema đúng version, có review/audit/rollback.

## Tài liệu tham khảo chính thức

1. [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): RBAC object model, privilege, content selector, role, default/anonymous role và least privilege.
2. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html): repository view/content selector, browse/read, group privilege scope và search version behavior.
3. [Sonatype — Users](https://help.sonatype.com/en/users.html): local users, realms và external identity management.
4. [Sonatype — Roles](https://help.sonatype.com/en/roles.html): tạo role, include roles và gán privilege.
5. [Sonatype — Anonymous Access](https://help.sonatype.com/en/anonymous-access.html): bật/tắt anonymous và privilege cho anonymous user.
6. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): CSEL, selector → privilege → role → user/group.
7. [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): Default/Anonymous role, least privilege và selector phức tạp.
8. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): REST API quản lý users, roles và privileges.
9. [Sonatype Support — Difference between add and edit privileges](https://support.sonatype.com/hc/en-us/articles/360013609554-What-is-the-difference-between-add-and-edit-privileges-for-repositories): add tương ứng POST, edit tương ứng PUT và deployment policy.
10. [Sonatype Support — List users and permissions in Nexus Repository 3](https://support.sonatype.com/hc/en-us/articles/360049994094-How-to-create-a-list-of-users-and-permissions-in-Nexus-Repository-3): API liệt kê users/roles và giới hạn external realms.
