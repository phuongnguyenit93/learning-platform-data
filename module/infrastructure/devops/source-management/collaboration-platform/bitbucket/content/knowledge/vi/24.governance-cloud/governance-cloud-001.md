# Phân biệt quản trị tổ chức Atlassian và quản trị workspace

Trong **Bitbucket Cloud**, không phải ai mang tên “admin” cũng có quyền quản lý mọi thứ. **Atlassian Organization admin** kiểm soát tổ chức Atlassian ở cấp danh tính, ứng dụng và bảo mật; **Bitbucket workspace admin** tập trung vào không gian cộng tác Git, các project/repository, nhóm và cài đặt phát triển. Ngoài ra có **user access admin**, **app admin**, **project admin**, **repository admin** và **billing admin**, mỗi vai trò có phạm vi riêng.

Sự phân biệt này đặc biệt quan trọng từ khi Bitbucket Cloud tham gia **Atlassian Administration**: hiện có **workspace được tạo trực tiếp trong Atlassian Administration** và **workspace Bitbucket cũ được liên kết với tổ chức**. Cả hai có thể hiển thị trong `admin.atlassian.com`, nhưng **quy trình quản lý thành viên và vai trò không đồng nhất**. Nhầm lẫn dễ dẫn tới thiếu quyền truy cập, lộ mã nguồn vì cấp Admin quá rộng hoặc làm yếu các kiểm soát branch, pull request, code review, merge checks, Pipelines, webhook và runner.

Bài học thuộc chương **Quản trị Cloud** của mô-đun **`COLLABORATION_BITBUCKET`**: tổ chức cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, PR, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.

> **Phạm vi:** Bitbucket **Cloud** và Atlassian **Cloud**, không áp dụng nguyên xi cho Bitbucket Data Center. Các quy trình và tên menu dựa trên tài liệu Atlassian đối chiếu tháng 12/2026. Vị trí cài đặt, quyền và tính năng phụ thuộc **loại workspace, mô hình user management, gói Bitbucket, gói Atlassian Guard và billing experience**. Mọi tên tổ chức, workspace, người dùng trong ví dụ là giả lập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tổ chức Atlassian, managed account, Bitbucket workspace, project và repository.
2. Giải thích phạm vi của **Organization admin** so với **workspace/app admin**.
3. Nhận diện **User access admin**, **Unit admin**, **Site admin**, **project admin**, **repository admin** và **billing admin**.
4. Phân biệt workspace **provisioned trong Atlassian Administration** với workspace **legacy/linked**.
5. Xác định nơi cấp app access, quyền thành viên workspace và quyền Git Read/Write/Admin.
6. Hiểu vì sao quyền organization admin **không tự động cho phép đọc mọi private repository**.
7. Tổ chức onboarding/offboarding bằng nguyên tắc ít quyền nhất.
8. Phân biệt chính sách SSO, SCIM, managed account và Atlassian Guard với Bitbucket branch restrictions/merge checks.
9. Phân chia trách nhiệm quản trị và kiểm tra audit ở đúng tầng.
10. Lập kịch bản liên kết legacy workspace, kiểm thử quyền và xử lý sự cố mà không thay đổi production tùy tiện.

## 2. Các tầng quản trị trong hệ sinh thái Bitbucket Cloud

~~~mermaid
flowchart TD
    A["Atlassian organization"]
    I["Managed accounts / app access / security"]
    W["Bitbucket Cloud workspace"]
    P["Bitbucket project"]
    R["Git repository"]
    C["Branches / PR / Pipelines / deployments"]
    A --> I
    A --> W
    W --> P
    P --> R
    R --> C
    I -. "Danh tính và quyền dùng ứng dụng" .-> W
~~~

| Tầng | Tài sản quản lý | Thao tác thường gặp |
| --- | --- | --- |
| **Organization** | Atlassian accounts, apps, domains, security policies, admin roles | Verify domain, quản lý account, app access, authentication policy |
| **Workspace** | Không gian cộng tác Bitbucket và cấu hình chung | Tổ chức project, workspace settings, nhóm hoặc app roles theo loại workspace |
| **Project** | Tập hợp repositories có cùng quy trình | Project permissions, default reviewers, branching model |
| **Repository** | Mã Git, branch, PR, webhook, pipelines | Quyền Read/Write/Admin, branch restrictions, merge checks |
| **CI/deployment** | Runner, environment, release credentials | Bảo vệ secrets, deployment access, workload isolation |

**Quy tắc:** Vai trò tại tầng trên **không tự đồng nghĩa với mọi quyền nội dung ở tầng dưới**. Phải kiểm tra **role cụ thể và hệ thống cấp quyền thực tế**.

## 3. Atlassian Organization admin quản lý những gì?

**Organization admin** là vai trò quản trị cao nhất trong phạm vi **Atlassian organization**. Theo tài liệu Atlassian, họ có thể:

- Quản lý người dùng, nhóm, quyền vào các Atlassian apps theo mô hình user management.
- Xác minh domain công ty và claim **managed Atlassian accounts**.
- Quản lý lifecycle của managed accounts như cập nhật, vô hiệu hóa hoặc xóa khi đủ điều kiện.
- Chỉ định và quản lý organization admins khác.
- Cấu hình authentication/security policies, SAML SSO và provisioning qua IdP/SCIM khi có tính năng.
- Thêm ứng dụng vào organization, xem các workspaces đã được liên kết.
- Xem audit và quản trị cấu hình của tổ chức theo gói, phạm vi quyền.
- Phối hợp billing và app owners; quyền billing cụ thể tùy trải nghiệm thanh toán.

**Điều không được suy ra:** Tên vai trò Organization admin **không tự cấp quyền Git Read/Write với mọi private repository**. Atlassian có thể cấp thêm app roles cho organization admins trong một số sản phẩm, nhưng phải phân biệt **role tổ chức** với **quyền ứng dụng/nội dung đang thực sự có**.

### 3.1. Managed accounts và external users

- **Managed account:** tổ chức xác minh domain email và **claim** account đó. Org admin có quyền quản lý theo chính sách được phép.
- **External/unmanaged account:** account không do organization quản lý; tổ chức có thể cấp hoặc thu hồi quyền sử dụng ứng dụng nhưng **không tự xóa toàn bộ account cá nhân của đối tác**.
- **Verify domain** chưa đủ nếu account chưa được claim.
- Với các tính năng SSO/SCIM và authentication policies của Atlassian Guard, kiểm tra gói và account scope trước khi áp dụng.

Ví dụ một contractor `partner@example.net` tham gia review PR: org admin có thể quản lý app access cho họ nhưng không có quyền sửa profile hoặc xóa tài khoản Atlassian cá nhân do bên khác sở hữu.

Nguồn: [What are managed accounts?](https://support.atlassian.com/user-management/docs/what-are-managed-accounts/); [What are the different types of admin roles?](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/).

## 4. Bitbucket workspace admin quản lý những gì?

Workspace là nơi các nhóm phát triển tổ chức repositories và dự án. Tùy thế hệ workspace và role cụ thể, người quản trị có thể:
- Cấu hình thông tin và cài đặt workspace.
- Quản lý nhóm/quyền workspace trong mô hình Bitbucket legacy.
- Ủy quyền quản trị project và repository.
- Quản lý những thiết lập Bitbucket liên quan private content, access controls hoặc plan khi đủ quyền.
- Phối hợp quản trị branch permissions, merge checks, repository webhooks, Pipelines, access tokens và runners.
- Xem audit/hoạt động workspace nếu tính năng cho phép.

**Workspace admin không tự thành Organization admin.** Quyền quản trị workspace không cho phép tự verify domain công ty, quản lý tất cả managed accounts của organization hoặc thay authentication policies trên các ứng dụng Atlassian khác.

### 4.1. Không nhầm workspace admin với repository admin

**Repository Admin** trên `payments-api` có quyền mạnh với repository đó, như sửa settings, quản lý access và xóa repo. Nhưng role này không cấp quyền quản trị workspace khác hoặc SAML SSO.

**Project Admin** quản trị một project cùng các repositories theo mô hình permissions của Bitbucket; không phải org admin.

### 4.2. Bảng so sánh

| Hoạt động | Organization admin | Bitbucket workspace/app admin |
| --- | --- | --- |
| Xác minh domain và claim managed account | Có, theo quyền tổ chức | Không chỉ nhờ workspace role |
| Cấu hình SAML/SSO/SCIM | Có, khi gói hỗ trợ | Không chỉ nhờ workspace role |
| Cấp quyền dùng Bitbucket app | Có theo mô hình org | Phụ thuộc workspace loại mới hay legacy |
| Cấp quyền Read/Write một private repository | Không tự suy ra từ org role | Qua content permissions Bitbucket theo quyền hiện có |
| Quản lý projects và repositories | Không tự có quyền toàn bộ Git | Có thể quản lý hoặc ủy quyền theo workspace/project role |
| Sửa branch restrictions/merge checks | Không tự có quyền repo | Cần quyền project/repository tương ứng |
| Quản lý workspace settings | Không tự là workspace admin legacy | Có khi role cho phép |
| Thay chính sách managed-account MFA/SSO | Có theo chính sách tổ chức | Không |
| Quản lý Bitbucket Premium private-content controls | Không chỉ vì org role | Cần quyền Bitbucket và gói phù hợp |
| Xem organization audit | Có theo gói/role | Không tự có quyền organization audit |
| Billing | Có giới hạn, tùy billing experience | Phụ thuộc vai trò và workspace model |

## 5. Hai loại workspace: khác biệt quan trọng nhất

Đây là phần thường gây hiểu nhầm trong Bitbucket Cloud hiện nay.

### 5.1. Workspace tạo trong Atlassian Administration

Với workspace **org-provisioned**:
- Được tạo từ `admin.atlassian.com`, thường qua **Apps → Atlassian apps → Add app → Bitbucket**.
- **User management và user invitations** của workspace được quản lý qua **Atlassian Administration**.
- Quyền cấp **Bitbucket app access** và gán workspace/app admin role thuộc những admin roles được phép trong Atlassian Administration, như org admin hoặc user access admin theo chức năng.
- **Project/repository content permissions vẫn cấu hình trong Bitbucket**.
- Non-admin không tự gửi lời mời thành viên như trong UI Bitbucket cũ.
- Theo tài liệu Atlassian, built-in Bitbucket issues/wikis không được hỗ trợ trong loại workspace này; dùng Jira/Confluence khi cần.

Một người đã được thêm vào Bitbucket app chưa chắc đã đọc được private repository. Đây là **hai bước cấp quyền** khác nhau.

### 5.2. Workspace cũ được liên kết với Atlassian organization

Với workspace **Bitbucket-administered legacy**:
- Ban đầu được tạo, quản lý members, user groups và admin roles trong Bitbucket.
- Có thể được **link** với Atlassian organization để hiển thị trong Atlassian Administration và hỗ trợ một số năng lực quản trị/audit.
- Khi link, **existing users, groups, repository permissions và Bitbucket admin roles vẫn giữ nguyên**.
- Liên kết **không tự chuyển đổi** workspace thành loại org-provisioned.
- Pipelines, integrations, service accounts và API tokens **không tự đổi** vì link.
- Cách tính billing/hoá đơn hiện hữu **không tự hợp nhất** với các sản phẩm khác chỉ sau thao tác link.

Tài liệu Atlassian đã công bố yêu cầu các workspaces legacy phải link với organization trước **15/03/2026**. Đây là mốc **đã qua** trong tháng 12/2026; khi kiểm tra một workspace cũ cần xác minh link status thực tế.

### 5.3. Ma trận hai mô hình

| Tiêu chí | Org-provisioned workspace | Legacy workspace đã linked |
| --- | --- | --- |
| Nơi tạo | Atlassian Administration | Bitbucket Cloud trước đó |
| Có thể xuất hiện dưới Atlassian apps? | Có | Có |
| App user management/invitations | Atlassian Administration | Quyền legacy group/membership tiếp tục ở Bitbucket theo tài liệu link |
| Gán workspace admin role | Qua Atlassian Administration theo model mới | Legacy roles được giữ nguyên |
| Project/repository permissions | Bitbucket | Bitbucket |
| Link có đổi users/groups/roles? | Không liên quan | **Không** |
| Link có tự đổi Pipelines/token? | Không liên quan | **Không** |
| Link tự nhập chung billing? | Không liên quan | **Không** |
| Link có chuyển đổi model quản trị? | Không liên quan | **Không** |

**Cảnh báo:** Thấy workspace hiển thị trong `admin.atlassian.com` **không đủ** để suy ra nó đã được provision trong Atlassian Administration. Nó có thể chỉ được **liên kết**.

Nguồn: [What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/); [Add a new Atlassian app or collection](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/).

## 6. Cách nhận diện workspace đang dùng

Trước khi đổi quyền:

1. Xác minh workspace ID và organization sở hữu.
2. Hỏi owner workspace được **tạo qua Atlassian Administration** hay tạo trực tiếp Bitbucket từ trước.
3. Mở `https://admin.atlassian.com` và kiểm tra workspace trong **Apps → Atlassian apps**; ghi nhận trạng thái, nhưng không dừng ở đây.
4. Kiểm tra **User management**: quyền mời user/gán admin nằm ở Atlassian Administration hay legacy Bitbucket settings?
5. Với legacy workspace, kiểm tra **Workspace settings → User groups** và các roles còn được quản lý trong Bitbucket.
6. Với org-provisioned workspace, kiểm tra app role/default groups trong Atlassian Administration; content permissions vẫn kiểm tra trong Bitbucket.
7. Ghi rõ loại workspace trong runbook/inventory, tránh dùng tutorial của loại khác.

Nếu chưa xác định loại, **không xóa nhóm hoặc chuyển admin roles** chỉ để thử UI. Hãy xác minh với organization/workspace owner.

## 7. Các vai trò Atlassian Administration khác

Ngoài Organization admin, Atlassian có những vai trò (có thể khác theo user management experience):

| Vai trò | Phạm vi thường gặp | Giới hạn |
| --- | --- | --- |
| **Organization admin** | Organization-wide users/apps/security | Không tự được Git content access |
| **Unit admin** | Users và apps trong **unit** được ủy quyền | Không quản lý org-wide security |
| **Site admin** | Quản trị site/app trong phạm vi được giao | Không tự là Bitbucket workspace admin |
| **User access admin** | Cấp/gỡ quyền dùng app theo phạm vi | Không tự được dùng hoặc sửa nội dung app |
| **App admin** | Quản trị cài đặt của app cụ thể | Không tự quản lý domain/organization security |
| **Billing admin** | Hóa đơn/subscription theo trải nghiệm billing | Không tự được sửa repository |
| **Project admin** | Bitbucket project và repositories liên quan | Không tự được quản trị org/workspace khác |
| **Repository admin** | Một Bitbucket repository | Không tự quản trị toàn tổ chức |

Một cá nhân có thể giữ **nhiều roles**, nhưng phải ghi rõ từng role được cấp và lý do. Với org-provisioned Bitbucket, app/admin roles có thể được quản lý ở Atlassian Administration; với legacy linked, roles cũ vẫn là một phần của mô hình Bitbucket.

### 7.1. Role không phải quyền nội dung

Tài liệu Atlassian nhấn mạnh:
- Organization admin role **tự thân không cấp app content access**. Nền tảng có thể gắn thêm app roles theo cơ chế quản trị, nhưng phải kiểm tra thực tế.
- User access admin có thể quản lý việc ai sử dụng app, **không tự được xem source code**.
- App/admin role và project/repository permissions là những phạm vi khác nhau.

**Không cấp Organization admin cho một developer chỉ để họ sửa một repository.** Cấp repo Write hoặc Admin theo đúng nhu cầu.

Nguồn: [What are the different types of admin roles?](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/).

## 8. Nơi thực hiện những công việc quản trị

### 8.1. Atlassian Administration

~~~text
https://admin.atlassian.com
~~~

Theo đúng vai trò và organization:
- **Directory / Users:** xem accounts, app access và vai trò.
- **Directory / Domains:** xác minh domain, claim accounts.
- **Security:** authentication policies, SSO, SCIM/provisioning theo subscription.
- **Apps → Atlassian apps:** thêm Bitbucket workspace mới hoặc kiểm tra/link workspace cũ khi đủ quyền.
- **Admin roles / Billing / Audit:** theo quyền và giao diện của tổ chức.

Tên menu có thể thay đổi vì Atlassian có **centralized/original user management** và cơ chế **units**. Nếu không thấy nút, kiểm tra role và mô hình quản trị trước khi kết luận lỗi phần mềm.

### 8.2. Bitbucket Cloud

Trong Bitbucket:
- Mở đúng workspace → **Settings → Workspace settings**.
- Với legacy workspace, xem **User groups**, default access và workspace settings.
- Mở **Project settings** để quản lý quyền theo project, branching model và các quy định khác.
- Mở **Repository settings** để kiểm tra user/group access, branch restrictions, merge checks, webhook và Pipelines.
- Kiểm tra **Access controls** cho nội dung private nếu workspace/gói hỗ trợ.

### 8.3. Hỏi đúng người, sửa đúng nơi

| Yêu cầu | Nơi/cấp quản trị |
| --- | --- |
| Xác minh email domain công ty | Atlassian Organization admin |
| Yêu cầu SSO/SCIM | Org admin + security team, theo Guard plan |
| Mời user vào org-provisioned workspace | Atlassian Administration admin có quyền user/app access |
| Thêm user vào legacy workspace | Bitbucket legacy workspace admin theo UI hiện hành |
| Cấp Read/Write vào private repository | Bitbucket project/repository content permissions |
| Thay default repository access trong nhóm legacy | Bitbucket Workspace settings → User groups |
| Bảo vệ `main` và yêu cầu review/CI | Bitbucket project/repository branch/merge settings |
| Xem audit organization | Atlassian Administration, theo role/plan |
| Xem audit workspace | Bitbucket workspace audit, theo quyền/plan |
| Thay đổi plan/thanh toán | Billing/workspace owner theo mô hình |

## 9. Quyền project và repository không phải quyền Organization admin

### 9.1. Quyền repository

Bitbucket Cloud thường dùng:
- **Read:** xem và clone private repository đã được cấp, theo chính sách.
- **Write:** có thể đóng góp/push code nhưng vẫn chịu branch restrictions.
- **Admin:** sửa repository settings và permissions, có thể xóa repository.

Đừng dùng repo Admin khi người dùng chỉ cần tạo PR hoặc push feature branch.

### 9.2. Quyền project

Project permissions có thứ bậc:
- **Read**: truy cập repositories thuộc project theo chính sách.
- **Write**: đóng góp vào các repositories thuộc project.
- **Create**: có thể tạo repositories trong project.
- **Admin**: quản trị project và các repositories tương ứng.

Cấp **Project Admin** có thể tác động nhiều repository, nên cần owner và review chặt. Mỗi project nên có người chịu trách nhiệm và nhóm access rõ ràng.

### 9.3. Default groups không giống repository-specific permissions

Với legacy workspace:
- User groups có thể có **workspace permissions** và **default repository access**.
- Default access có thể ảnh hưởng các repository **mới tạo**.
- Thay đổi group hoặc default access không tự suy ra sửa mọi permission cá biệt ở các repository cũ.
- Không đặt group có quyền **workspace admin** làm nhóm mặc định cho user mới.
- Với org-provisioned workspace, xem default app role/groups ở Atlassian Administration; vẫn kiểm tra repository permissions tại Bitbucket.

Nguồn: [Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/); [Grant repository access](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/); [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/).

## 10. Bảo vệ branch, PR, Pipelines và runner ở tầng nào?

Một Organization admin có thể quản lý danh tính người dùng, nhưng không tự thay thế **quality gates** ở repo:
- **Branch restrictions:** giới hạn người được push/merge, bảo vệ nhánh `main` và nhánh release.
- **Merge checks:** yêu cầu build pass, approvals, xử lý tasks theo chính sách/gói.
- **Review policy:** người sửa code không tự là người phê duyệt rủi ro cao.
- **Pipelines:** bảo vệ YAML/scripts/secured variables, không cho PR chưa duyệt đọc production secret.
- **Runners:** giới hạn repo/workspace scope, cô lập môi trường thực thi.
- **Webhooks/OAuth:** scopes và secrets, owner, rotation, cơ chế revoke.
- **Deployment:** environment permissions, approval và credential ngắn hạn.

### 10.1. Ví dụ Payments

Team Payments muốn:
1. Developers push `feature/*`.
2. Không ai ngoài nhóm release được push thẳng `main`.
3. PR phải có review và test phù hợp.
4. Chỉ job trên nhánh phát hành sau phê duyệt mới publish artifact.

**Nơi triển khai:** repo/project permission, branch restrictions, merge checks, Pipelines/deployment settings. **Không giải quyết bằng việc thêm Organization admins**.

### 10.2. Chú ý gói dịch vụ

Một số merge checks có thể được **đề xuất** ở gói thấp hơn, còn khả năng **cưỡng chế tất cả checks** yêu cầu gói Bitbucket Premium. Đừng viết policy nội bộ “mọi PR chắc chắn bị chặn” nếu chưa kiểm tra gói và cài đặt thực tế.

## 11. Bảo mật tổ chức và Bitbucket là hai lớp

### 11.1. Cấp tổ chức: danh tính và xác thực

Organization admin điều phối:
- Managed accounts và external users.
- Authentication policies, SSO/MFA, cấp quyền app.
- User provisioning/deprovisioning theo IdP nếu có.
- Security configuration và organizational audit.

**Atlassian Guard** có thể cần cho SAML SSO, các cơ chế quản trị identity/security hoặc audit nâng cao. Không mặc định mọi workspace đều có Guard chỉ vì là Atlassian Cloud.

### 11.2. Bitbucket Premium: bảo vệ private content

Tài liệu Atlassian nêu **Bitbucket Cloud Premium** có thể yêu cầu:
- Người truy cập private content phải bật two-step verification.
- Chỉ truy cập private content từ **IP được allowlist**.
- Hạn chế public content trong workspace nếu cần.

Các quy tắc này bảo vệ **private source và Git data**; một số metadata như PR title/comment **có thể không được bảo vệ cùng phạm vi**. Cần kiểm tra UI và plan.

**Không nhầm:** SSO ở tổ chức không tự bảo vệ `main`; IP allowlisting ở workspace không tự quản lý managed accounts; merge checks không thay thế MFA.

Nguồn: [Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/); [Verify a domain to manage accounts](https://support.atlassian.com/user-management/docs/verify-a-domain-to-manage-accounts).

## 12. Liên kết legacy workspace với tổ chức: hai quyền cùng cần

### 12.1. Điều kiện

Để **link Bitbucket workspace với Atlassian organization**, tài liệu yêu cầu người thực hiện có **đồng thời**:
- **Organization admin** của tổ chức đích.
- **Workspace admin** của Bitbucket workspace cần link.

Nếu chỉ có một vai trò, hai quản trị viên cần phối hợp. Việc cấp tạm vai trò thứ hai phải có phê duyệt và thời hạn rõ ràng.

### 12.2. Các bước tổng quát

1. Xác minh organization/workspace IDs và người sở hữu.
2. Chọn account có cả org admin lẫn workspace admin theo chính sách.
3. Vào `https://admin.atlassian.com`, chọn đúng organization.
4. Mở **Apps → Atlassian apps**.
5. Chọn **More actions → Link Bitbucket** (tên UI có thể thay đổi).
6. Chọn đúng workspace, kiểm tra thông tin và xác nhận.
7. Refresh danh sách apps, xác minh link status.
8. Ghi audit: người thực hiện, thời điểm, owner, ticket.
9. Kiểm tra lại groups, repository access, pipelines, integrations và billing.
10. Thu hồi quyền admin tạm nếu không còn cần.

**Điều link không làm:** Không tự chuyển legacy workspace sang org-provisioned user management; không tự đổi Bitbucket members/groups/roles; không tự nhập billing; không tự thay đổi API tokens/Pipelines/integrations.

Nguồn: [Add a new Atlassian app or collection](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/); [Linking Bitbucket Cloud workspace to an Atlassian Organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/).

## 13. Tạo workspace mới khác với link workspace cũ

### 13.1. Tạo mới

Theo tài liệu hiện hành:
1. Organization admin hoặc người được ủy quyền mở `admin.atlassian.com`.
2. Chọn organization phù hợp.
3. Mở **Atlassian apps → Add app → Bitbucket**.
4. Đặt tên workspace, xem workspace ID được tạo.
5. Hoàn thành tạo workspace/đề nghị phê duyệt nếu policy giới hạn workspace creation.
6. Gán workspace app access/admin roles theo model mới.
7. Thiết lập project/repository content permissions và security settings trong Bitbucket.

### 13.2. Không coi link là migration/conversion

Nếu legacy workspace đã link, điều đó **không** tạo một workspace mới và không tự đổi model. Atlassian hiện mô tả **conversion giữa Bitbucket-administered và org-provisioned workspace** là một khả năng khác, không được hỗ trợ như thao tác thông thường theo trang What is a workspace?. Đừng xóa/tạo lại workspace để “chuyển đổi” mà không có kế hoạch migration chính thức.

## 14. User lifecycle: onboard, move, offboard

### 14.1. Onboarding developer

Giả sử developer `dev@acme.example` cần làm ở repo `payments-api`:
1. IAM xác định managed/external account và authentication policy.
2. Người có quyền cấp **Bitbucket app/workspace access** theo model.
3. Repo/project owner cấp **Write** vừa đủ; không cấp Admin.
4. Branch `main` được bảo vệ; developer làm trên `feature/*`.
5. Test quyền: clone, push branch, mở PR thành công.
6. Test ngược: không được sửa repo settings, bỏ branch restriction hoặc merge bypass checks nếu chính sách có cưỡng chế.
7. Ghi owner/review date.

**Hai bước riêng:** có app access và có repo permission.

### 14.2. Chuyển team hoặc sang project khác

- Thu hồi quyền repo/project cũ nếu không cần.
- Cấp quyền mới theo nhóm dự án thay vì quyền cá nhân rải rác.
- Rà những quyền Workspace Admin, Project Admin, Repository Admin đang có.
- Rà token/SSH keys/service credentials liên quan.
- Kiểm tra Pipelines/deployment permissions và reviewer lists.

### 14.3. Offboarding managed account

Chỉ disable account tại Identity Provider là **chưa đủ** nếu còn bot token hoặc resource credentials.

| Lớp | Công việc |
| --- | --- |
| Identity | Deactivate managed account hoặc gỡ app access phù hợp account type. |
| Organization | Gỡ admin roles, app memberships, group/SCIM allocation. |
| Workspace | Gỡ membership/roles đúng control plane của loại workspace. |
| Project/repository | Gỡ permissions cá nhân và nhóm không còn cần. |
| Credentials | Kiểm tra personal API tokens, SSH keys, workspace/project/repo tokens, OAuth grants, deploy keys. |
| Pipelines/runner | Rotate secrets do user sở hữu, rà runner ownership/deployment permissions. |
| Audit | Ghi lại quyền đã thu hồi và các quyền còn giữ có lý do. |

### 14.4. Contractor/unmanaged account

Org admin có thể **gỡ app access** của contractor nhưng không tự xóa tài khoản Atlassian cá nhân. Quyền contractor nên giới hạn **một repo cụ thể**, có expiry và được audit. Đừng thêm họ vào default group có quyền Read tất cả private repositories chỉ để tiện onboarding.

## 15. Phân chia trách nhiệm qua ma trận RACI

Ký hiệu: **A** chịu trách nhiệm cuối, **R** thực hiện, **C** được tham vấn, **I** được thông báo. Đây là ma trận tổ chức **đề xuất**, không phải schema permission tự động của Atlassian.

| Tác vụ | IAM/Org admin | Workspace/Platform admin | Repo/Project owner | Security/Finance |
| --- | --- | --- | --- | --- |
| Claim domain, quản lý SSO/SCIM | **A/R** | I | I | C |
| Cấp app access cho org-provisioned workspace | **A/R** hoặc User Access admin | C | C | I |
| Quản lý groups legacy Bitbucket workspace | C | **A/R** | C | I |
| Cấp repo Read/Write | I | C | **A/R** | I |
| Branch restrictions/merge checks | I | C | **A/R** | C |
| Workspace Premium access controls | C | **A/R** | C | C |
| Liên kết legacy workspace vào org | **R đồng thời** | **R đồng thời** | I | C |
| Quản lý Guard và org audit | **A/R** | C | I | C |
| Thay đổi CI runner/secret | I | **A/R** | C | C |
| Billing/subscription | C | C | I | Finance/billing owner **A/R** |

Một người có thể giữ cả hai vai trò để link workspace, nhưng đó là **ủy quyền có kiểm soát**, không phải lý do cho mọi team lead giữ org admin lâu dài.

## 16. Billing và plan khác quyền truy cập source

- **Organization/billing admins** có trách nhiệm hóa đơn theo billing experience.
- **Bitbucket workspace owner/admin** có thể chịu trách nhiệm plan và payment của workspace legacy.
- **Bitbucket Free/Standard/Premium** quyết định tính năng branch/merge checks, access controls và các giới hạn dịch vụ.
- **Atlassian Guard Standard/Premium** liên quan identity security, SSO, provisioning/audit theo điều kiện.
- **Link legacy workspace** không tự đổi phương thức billing, không gộp hóa đơn và không tự mở trial.

**Không cấp workspace/repo Admin** cho finance chỉ vì họ cần theo dõi chi phí; cũng không cấp org admin cho kỹ sư chỉ để tăng Pipelines minutes.

## 17. Hai loại audit log và giới hạn của chúng

### 17.1. Organization audit

Atlassian Administration ghi những hoạt động như thay đổi managed account, app access, admin roles và chính sách tổ chức. Bitbucket workspace đã link có thể bổ sung **một số events** trong org audit khi plan/feature hỗ trợ.

Theo tài liệu cập nhật cuối 2026, thời gian lưu org audit **khác nhau theo Guard subscription và mốc chính sách**. Đừng hard-code retention cũ nếu cần đáp ứng compliance.

### 17.2. Bitbucket workspace audit

Bitbucket workspace audit theo dõi những sự kiện cấu hình:
- Workspace name/privacy/settings, nhóm và quyền.
- Project/repository settings.
- Một số sự kiện security như 2SV/IP allowlisting, token/key theo rollout.
- Các event khả dụng thay đổi theo rollout và plan.

**Không nhầm audit admin với toàn bộ Git commit history**. Muốn phân tích ai sửa code, xem Git commits, PR activity, Pipelines logs và nguồn bảo lưu khác. Khi điều tra incident, phối hợp cả hai loại audit và đảm bảo log không chứa secret.

Nguồn: [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/); [What activities does the audit log include?](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities).

## 18. Những nhầm lẫn phổ biến

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Org admin không clone private repo | Role tổ chức không tự cấp Git Read | Kiểm tra app access và repository/project Read |
| Workspace admin không mời user ở workspace mới | User management đã ở Atlassian Administration | Nhờ org/user access admin đúng phạm vi |
| Legacy workspace đã link nhưng group vẫn ở Bitbucket | Link không conversion | Quản lý legacy groups theo giao diện cũ |
| Repo Admin không bật SSO được | SSO là org security | Nhờ org admin, xác minh Guard |
| User đã có app access nhưng Git 403 | Thiếu repo Read, token/2SV/IP rules | Kiểm tra từng lớp |
| User có Write nhưng không push `main` | Branch restrictions | Dùng feature branch và PR |
| Không thấy org audit Bitbucket event | Link/Guard/rollout/retention khác | Kiểm tra org link và tính năng được cấp |
| Link workspace xong billing không đổi | Hành vi đúng theo tài liệu | Xử lý billing riêng |
| Có hai org admins nhưng không ai link được workspace | Không ai đồng thời có workspace admin | Phân công dual-role có approval |
| Gỡ managed account nhưng bot vẫn hoạt động | Access token/resource token độc lập | Thu hồi/rotate credential và audit |
| Developer cần sửa repo settings nhưng được cấp org admin | Cấp sai tầng | Thay bằng repo/project Admin có giới hạn |
| Không thấy tính năng Bitbucket IP allowlist | Thiếu Premium hoặc role | Kiểm tra subscription/permissions |

## 19. Bài tập thực hành: hai workspace trong một tổ chức

### 19.1. Bối cảnh

Tổ chức giả lập **Acme** có:
- **`acme-platform`**: workspace **org-provisioned**.
- **`acme-legacy`**: workspace cũ đã **link** với organization.
- Project `PAY` và repository `payments-api` trong `acme-platform`.
- Project `OPS` và repository `ops-scripts` trong `acme-legacy`.

Các nhân vật:
- **Lan**: Atlassian Organization admin.
- **Minh**: Bitbucket workspace/app admin của `acme-platform`.
- **Hà**: legacy workspace admin của `acme-legacy`.
- **Khoa**: repo admin của `payments-api`.
- **Bình**: developer mới, chỉ cần Write trên `payments-api`.
- **An**: contractor bên ngoài, chỉ cần Read trên một repo.

### 19.2. Yêu cầu thực hành

1. Vẽ organization → hai workspaces → projects → repositories.
2. Điền khác biệt org-provisioned/legacy-linked theo mục 5.
3. Ghi ai quản lý domain/SSO, ai quản lý user app access, ai cấp Git content permissions.
4. Lập quy trình onboarding Bình: ai cấp app access, ai cấp repo Write?
5. Kiểm tra Bình clone/push feature branch/PR được nhưng không sửa repo settings.
6. Ghi lý do không cấp Organization admin cho Bình.
7. Onboard An như external account, cấp Read đúng repo và đặt thời điểm thu hồi.
8. Trình bày vì sao Minh không tự được verify domain và Lan không tự được clone private repo chỉ từ org role.
9. Kiểm tra Hà vẫn quản lý legacy workspace groups sau link.
10. Mô tả cách tạo workspace thứ ba bằng **Add app → Bitbucket**, phân biệt với Link Bitbucket.
11. Lập chính sách cho `payments-api/main`: branch restrictions, reviewers, CI và merge checks.
12. Lập inventory admin roles, API tokens, SSH keys, OAuth consumers và deployment secrets.
13. Xây kế hoạch offboarding An/Bình, không bỏ sót resource tokens hoặc bot.
14. Đối chiếu organization audit và Bitbucket audit, giải thích vì sao Git history là nguồn riêng.
15. Viết change ticket mẫu cho việc **tạm cấp dual role** để link một legacy workspace.
16. Nộp bảng kết quả thử quyền bằng tài khoản test và phương án rollback.

### 19.3. Tiêu chí đánh giá

| Tiêu chí | Kết quả cần |
| --- | --- |
| Đúng model workspace | Không coi linked = converted |
| Đúng admin scope | Organization vs workspace vs project/repo rõ ràng |
| App access | Cấp ở đúng nơi và không tự cấp repo Read |
| Least privilege | Developers không có admin rộng |
| Security | Org SSO/Guard khác Bitbucket Premium access controls |
| Code protection | Branch restrictions/merge checks được kiểm chứng |
| Offboarding | Thu hồi group, app access, tokens và runner secrets |
| Audit | Không nhầm org/workspace logs với Git history |
| Dual-role linking | Có đủ org admin + workspace admin |
| Bằng chứng | Có screenshots/log đã khử dữ liệu nhạy cảm từ môi trường thử |

## 20. Ma trận kiểm thử quyền

Chỉ kiểm thử trong **organization/workspace/repository test đã được phép**.

| Ca | Danh tính | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| **T1** | Organization admin không có repo Read | Clone private repo | Không tự được cấp Git content access |
| **T2** | Org admin | Xem managed accounts của tổ chức | Có nếu đúng org và role |
| **T3** | Org-provisioned workspace admin không user access admin | Mời user mới vào app | Không tự được quyền mời chỉ nhờ workspace role |
| **T4** | User access admin | Cấp Bitbucket app access theo phạm vi | Có, nhưng chưa cấp repo Write |
| **T5** | Bitbucket app user không có Read repo | Clone private repo | Bị từ chối |
| **T6** | Repo Write | Push feature branch | Được nếu branch rules cho phép |
| **T7** | Repo Write không Admin | Xóa repository | Bị từ chối |
| **T8** | Repo Admin không org role | Claim domain email | Bị từ chối |
| **T9** | Legacy workspace admin | Quản lý legacy groups | Theo UI/role legacy |
| **T10** | Chỉ org admin | Link legacy workspace | Thiếu workspace admin, không hoàn thành |
| **T11** | Org admin + workspace admin | Link workspace test | Được theo quy trình |
| **T12** | Legacy workspace đã link | Đối chiếu group/roles | Giữ nguyên sau link |
| **T13** | Developer thiếu approval/CI | Merge vào protected `main` | Bị chặn nếu checks được cấu hình cưỡng chế |
| **T14** | External contractor | Đọc repo ngoài phạm vi | Bị từ chối |
| **T15** | Finance/billing user không Git permission | Push code | Không tự được phép |
| **T16** | Org admin bị mất app access | Đọc private code | Không có quyền chỉ từ org role |

**T13 chỉ đạt nếu tổ chức đã cấu hình mức cưỡng chế merge checks phù hợp.** Các hành động admin thay đổi trạng thái phải thử trên môi trường test, không dùng production để chứng minh quyền.

## 21. Checklist kiểm soát quyền trước khi vận hành

**Atlassian Organization**
- [ ] Có owner và admin dự phòng phù hợp.
- [ ] Đã phân biệt managed vs external accounts.
- [ ] Domain verified/claimed đúng; SSO/SCIM theo tính năng và plan.
- [ ] Org admins, user access admins, app admins được kiểm kê.
- [ ] Không cấp Org admin chỉ vì cần sửa một repo.
- [ ] App access và org audit được rà soát định kỳ.

**Bitbucket workspace**
- [ ] Mỗi workspace ghi model org-provisioned hoặc legacy/linked.
- [ ] Link status được đối chiếu với đúng organization.
- [ ] Không nhầm linking với conversion.
- [ ] User group/default access không làm lộ private repo.
- [ ] Workspace admin và project/repo admins có owner.
- [ ] App access và content permissions được kiểm tra riêng.

**Git, CI/CD và security**
- [ ] Repo Read/Write/Admin đúng nhu cầu.
- [ ] Branch restrictions và merge checks có người chịu trách nhiệm.
- [ ] Pipelines secrets, webhook, runner, access tokens và SSH keys được kiểm kê.
- [ ] PR từ nguồn chưa tin cậy không được cấp production secrets.
- [ ] Guard/organization policies không bị nhầm với Bitbucket Premium controls.
- [ ] Audit org/workspace kết hợp Git/PR/Pipelines logs.

**Vận hành và offboarding**
- [ ] Có RACI, review date và quy trình emergency access.
- [ ] Contractor có phạm vi hẹp và expiry.
- [ ] Khi chuyển team/leave, thu hồi group, app access, repo rights và credentials.
- [ ] Link workspace có approval và dual-role đúng yêu cầu.
- [ ] Có plan rollback và không để credential trong logs/tickets.

## 22. Tài liệu chính thức Atlassian

1. [What are the different types of admin roles?](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/) — Organization/Unit/Site/User access/App admin và giới hạn quyền.
2. [Organization admin abilities for cloud apps](https://support.atlassian.com/organization-administration/docs/organization-admin-abilities-for-cloud-products/) — bảng quyền Atlassian products và yêu cầu Guard.
3. [Navigate Atlassian Administration](https://support.atlassian.com/organization-administration/docs/explore-an-atlassian-organization/) — giao diện `admin.atlassian.com`.
4. [What is a Bitbucket workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — org-provisioned so với legacy workspaces.
5. [Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/) — tạo workspace mới qua Atlassian Administration.
6. [Add a new Atlassian app or collection](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/) — liên kết legacy workspace, thay đổi và giới hạn linking.
7. [Linking a Bitbucket Cloud workspace to Atlassian organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/) — yêu cầu có cả org/workspace admin.
8. [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — legacy group/default permissions.
9. [Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/) — group roles và default repo access.
10. [Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — Admin/Create/Write/Read.
11. [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/) — repo Read/Write/Admin.
12. [Control access to private content](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/) — Bitbucket Premium 2SV/IP.
13. [What are managed accounts?](https://support.atlassian.com/user-management/docs/what-are-managed-accounts/) — managed vs external.
14. [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/) — audit workspace và phạm vi sự kiện.
15. [What activities does the audit log include?](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities) — org audit theo gói.
16. [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — PR quality gates.

## 23. Ghi nhớ

**Organization admin quản trị danh tính, ứng dụng và bảo mật cấp tổ chức; Bitbucket workspace/app admin quản trị không gian cộng tác Git; project/repository admins quản trị nội dung trong phạm vi được cấp.** App access **không tự cấp** Read/Write với private repository.

Phải phân biệt **workspace tạo trong Atlassian Administration**, nơi app users và admin roles quản lý qua Atlassian Administration nhưng content permissions vẫn ở Bitbucket, với **legacy workspace đã link**, nơi Bitbucket users, groups, admin roles, Pipelines và billing **không tự thay đổi** chỉ vì linking. Việc link legacy workspace cần **đồng thời org admin và workspace admin**; linking **không phải conversion**.

Để cộng tác và phát hành an toàn, hãy cấp quyền ở đúng tầng, giữ **branch restrictions, code review, merge checks, Pipelines/runner security** độc lập với chính sách SSO/managed account, rà soát logs ở cả organization và workspace, và **thu hồi app/repo/token permissions** đầy đủ khi người dùng rời nhóm. Ít quyền nhất, rõ owner và có kiểm thử thực tế luôn tốt hơn cấp Admin rộng chỉ để xử lý nhanh một yêu cầu.
