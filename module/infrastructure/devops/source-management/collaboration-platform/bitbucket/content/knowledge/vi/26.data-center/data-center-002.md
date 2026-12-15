# Phân biệt project, repository và quyền toàn cục của Data Center

Trong Bitbucket Data Center, một nhóm phát triển thường quản lý nhiều **project**, mỗi project chứa nhiều **Git repository**. Người dùng có thể được phép đăng nhập vào instance, được cấp quyền ở project, được thêm quyền riêng cho một repository, rồi vẫn bị giới hạn trên branch cụ thể. Nếu không phân biệt các phạm vi này, quản trị viên rất dễ cấp **Global Admin** chỉ để một developer tạo repository, hoặc cấp **Project Write** cho cả nhóm khi họ chỉ cần đọc một repo.

Bài học này giải thích cấu trúc **project – repository** và ba tầng quyền **global – project – repository**, đồng thời đặt **branch permissions** ở đúng vị trí trong mô hình kiểm soát. Người học sẽ biết ai được đăng nhập, ai tạo project, ai tạo repository trong project, ai push/merge và ai được thay đổi cấu hình instance.

Nội dung thuộc chương **Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Bài học gắn quản trị Bitbucket Data Center với cộng tác phát triển qua workspace/instance, Git repositories, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật mã nguồn theo nhóm. Trọng tâm ở đây là **Bitbucket Data Center tự quản lý (self-managed)**; không lấy cơ chế permission của Bitbucket Cloud để suy diễn cho Data Center.

> **Quy tắc cần nhớ:** **Global permission** quyết định quyền trên toàn instance (đặc biệt là quyền đăng nhập và quản trị hệ thống); **project permission** cấp quyền chung cho các repository trong một project; **repository permission** cấp thêm quyền cho một repo cụ thể; **branch permission** đặt hạn chế lên thao tác với branch/tag sau khi người dùng đã có quyền ở các tầng trên. Từ **Bitbucket Data Center 11.0** (phát hành ngày 08/12/2026), tài liệu hiện hành vẫn phân biệt rõ các tầng này. [Atlassian — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html).

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Bitbucket Data Center instance**, **project**, **repository**, **branch**, **tag** và **pull request**.
2. Giải thích vì sao một user có trong user directory vẫn chưa chắc đăng nhập được Bitbucket.
3. Phân biệt bốn mức **global permissions**: Bitbucket User, Project Creator, Admin và System Admin.
4. Phân biệt bốn mức **project permissions**: Read, Write, Create repository và Admin.
5. Phân biệt ba mức **repository permissions**: Read, Write và Admin.
6. Hiểu project permissions được kế thừa tới các repository hiện có và mới tạo trong project.
7. Biết repository permissions cấp thêm quyền cho một repository, không phải một cách hạ quyền kế thừa từ project.
8. Phân biệt **Global Project Creator** với **Project Create repository**.
9. Hiểu Project Admin có thể giới hạn repository admins thay đổi một số repository settings từ Bitbucket 8.8 trở lên.
10. Hiểu branch permissions là lớp hạn chế bổ sung, có thể áp dụng ở project hoặc repository.
11. Dùng nhóm người dùng để cấp quyền theo vai trò và quản lý quyền hiệu quả hơn cấp từng tài khoản.
12. Thiết kế ma trận quyền least privilege và kiểm chứng bằng các thao tác thực tế trên môi trường sandbox.

## 2. Bốn khái niệm cốt lõi: instance, project, repository và branch

### 2.1. Bitbucket Data Center instance

**Instance** là một hệ thống Bitbucket Data Center do tổ chức vận hành, thường được truy cập qua một base URL nội bộ, ví dụ:

~~~text
https://bitbucket.company.example
~~~

Instance chứa người dùng/nhóm, global permissions, projects, repositories, cấu hình ứng dụng, tích hợp, audit logs và các thiết lập quản trị. **Global permission** áp dụng ở phạm vi này.

### 2.2. Project

**Project** là một vùng logic dùng để nhóm nhiều Git repositories có cùng bối cảnh hoặc chủ sở hữu. Project giúp:

- Gom các repositories liên quan thành một nhóm dễ tìm và quản lý.
- Cấp **project permissions** một lần cho người dùng hoặc nhóm, áp dụng cho toàn bộ repositories thuộc project.
- Quản lý một số thiết lập ở cấp project như branch permissions, merge checks, merge strategies hoặc repository settings được kế thừa.
- Dùng **project key** làm định danh trong URL và giao diện.

Project trong Bitbucket Data Center là **đơn vị tổ chức repositories của Bitbucket**, không mặc nhiên là một Jira project. Hai sản phẩm có thể liên kết với nhau, nhưng quyền của Jira không tự trở thành quyền repository Bitbucket.

### 2.3. Repository

**Repository** là một kho Git cụ thể chứa:

- Git commits, branches, tags và nội dung mã nguồn.
- Pull requests, comments, tasks và review activity.
- Repository settings, hooks, access keys/tokens và branch settings.
- Các permission entries riêng ở cấp repository.

Ví dụ project COM có thể chứa:

~~~text
Project: COM — Commerce Platform
  ├── checkout-api
  ├── payment-service
  ├── order-worker
  └── shared-contracts
~~~

Mỗi repository là một Git repository độc lập, có URL clone, branch và lịch sử commit riêng.

### 2.4. Branch, tag và pull request

- **Branch** là một tham chiếu có thể di chuyển tới commit trong repository, ví dụ main, develop, feature/checkout.
- **Tag** là nhãn tham chiếu tới một commit, thường dùng đánh dấu release.
- **Pull request (PR)** là luồng đề xuất và review thay đổi từ source branch sang destination branch.
- **Branch permissions** có thể chặn push, xóa hoặc rewrite history của branch/tag; chúng không thay thế quyền đọc/ghi repository.

### 2.5. Sơ đồ cấu trúc

~~~mermaid
flowchart TD
    I["Bitbucket Data Center instance"] --> G["Global permissions / users / groups"]
    I --> P1["Project COM"]
    I --> P2["Project PLAT"]
    P1 --> R1["checkout-api"]
    P1 --> R2["payment-service"]
    P1 --> R3["shared-contracts"]
    P2 --> R4["runner-config"]
    R1 --> B1["main / develop / feature/*"]
    R1 --> T1["Tags / releases"]
    R1 --> PR["Pull requests / code review"]
    B1 --> BP["Branch permissions"]
~~~

Project là **container logic** cho repositories; repository mới là nơi Git lưu commits/branches/tags. Một user có quyền ở project có thể nhận quyền trên nhiều repository cùng lúc.

## 3. Mô hình quyền nhiều tầng

Bitbucket Data Center dùng nhiều phạm vi quyền kết hợp:

~~~mermaid
flowchart TD
    A["User hoặc group trong user directory"] --> G["Global permission: được đăng nhập?"]
    G --> P["Project permission: truy cập nhóm repositories?"]
    P --> R["Repository permission: quyền riêng trên một repo?"]
    R --> B["Branch permission: thao tác này có bị hạn chế?"]
    B --> X["Git / PR / settings operation"]
~~~

Đọc theo thứ tự:

1. **Identity/directory:** Bitbucket biết user hoặc group nào đang tồn tại.
2. **Global permission:** user/group có quyền đăng nhập và quyền quản trị instance ở mức nào?
3. **Project permission:** user/group có quyền trên các repositories thuộc project nào?
4. **Repository permission:** có quyền bổ sung nào trên một repository cụ thể?
5. **Branch permission:** thao tác push/merge/delete/rewrite trên branch/tag có bị giới hạn không?

### 3.1. Quyền là grant; branch rules là restriction

Global, project và repository permissions chủ yếu là **cấp quyền**. Project permission được kế thừa xuống repositories; repository permission cấp thêm quyền trên repo cụ thể. Branch permissions là **hạn chế bổ sung** được kiểm tra sau quyền project/repository.

Ví dụ:

~~~text
User Linh:
  Global: Bitbucket User
  Project COM: Write
  Repository payment-service: (không thêm quyền riêng)
  Branch main: Prevent changes without a pull request

Kết quả:
  - Linh đăng nhập được.
  - Linh có quyền Write trong payment-service qua Project COM.
  - Linh có thể push feature branch.
  - Linh không thể push trực tiếp vào main nếu branch restriction chặn.
~~~

**Không coi repository-level Read là lệnh hạ Project Write.** Repository permission được tài liệu mô tả là quyền **bổ sung ngoài những gì project đã cấp**. Nếu một nhóm đã có Write qua project, muốn thu hồi quyền ở một repo cần xem lại membership/project grant hoặc thiết kế nhóm/project phù hợp, không chỉ thêm một dòng Read ở repository.

## 4. Global permissions: quyền trên toàn instance

### 4.1. Bốn mức global permission

Bitbucket Data Center có bốn mức tài khoản toàn cục:

| Global permission | Đăng nhập / browse | Tạo project | Quản lý users/groups | Quản lý global permissions | Sửa application settings | Sửa infrastructure/server config |
| --- | --- | --- | --- | --- | --- | --- |
| **Bitbucket User** | Có | Không | Không | Không | Không | Không |
| **Project Creator** | Có | Có | Không | Không | Không | Không |
| **Admin** | Có | Có | Có | Có | Có | Không |
| **System Admin** | Có | Có | Có | Có | Có | Có |

Các mức cao hơn bao gồm quyền của mức thấp hơn. Vì vậy:

- **Bitbucket User** là mức tối thiểu để user có thể đăng nhập vào Bitbucket.
- **Project Creator** có thêm khả năng tạo project mới.
- **Admin** quản lý user/group, global permissions và application settings; theo Atlassian, Admin có quyền truy cập đầy đủ vào projects và repositories.
- **System Admin** có toàn quyền cấu hình hệ thống/hạ tầng ngoài các quyền Admin; nên giới hạn cho rất ít người.

**Tên “Admin” ở global scope khác “Project Admin” và “Repository Admin”.** Global Admin quản trị toàn instance; Project Admin quản trị một project; Repository Admin quản trị một repository. Không gán cùng một mức rủi ro cho ba quyền chỉ vì chúng cùng có chữ Admin.

### 4.2. Vì sao user trong directory vẫn chưa đăng nhập được?

Một tài khoản có thể tồn tại trong internal directory, LDAP, Jira directory hoặc Crowd nhưng **chưa có global Bitbucket access permission**. Trong trường hợp đó user chưa thể đăng nhập Bitbucket.

~~~text
Account exists in LDAP                  : YES
Group membership = developers           : YES
Global Bitbucket User permission        : NO
Login to Bitbucket                      : DENIED
~~~

Khi cấp quyền global Bitbucket User trực tiếp hoặc qua group:

~~~text
Account exists in LDAP                  : YES
Group membership = bitbucket-users      : YES
Group bitbucket-users has Bitbucket User: YES
Login to Bitbucket                      : ALLOWED
Project COM permission                  : still evaluated separately
~~~

**Bitbucket User không tự cấp quyền đọc mọi private repository.** User vẫn cần project/repository permissions hoặc nội dung được mở public theo cấu hình.

### 4.3. Cách quản lý Global permissions

Đường dẫn tổng quát trong UI:

~~~text
Administration
  → Accounts
  → Global permissions
  → Add Users / Add Groups
  → chọn Bitbucket User / Project Creator / Admin / System Admin
  → Save
~~~

Để sửa quyền user/group đã tồn tại, mở danh sách Global permissions, chọn hoặc bỏ chọn các checkbox phù hợp. Cấp quyền qua group giúp giảm thao tác từng tài khoản và dễ kiểm tra hơn.

### 4.4. Project Creator toàn cục khác Create repository ở project

Hai quyền dễ bị nhầm:

| Quyền | Phạm vi | Khả năng |
| --- | --- | --- |
| **Project Creator** | Global | Tạo project mới trên instance |
| **Create repository** | Một project | Tạo repository bên trong project đó; người tạo trở thành Repository Admin của repo do mình tạo |

Ví dụ một developer có Project Creator nhưng chưa có quyền trong project COM không mặc nhiên được tạo repository ở project đó. Ngược lại, một user chỉ có project-level Create repository có thể tạo repository trong COM nhưng không có quyền tạo project mới trên toàn instance.

### 4.5. Global Admin và System Admin cần được bảo vệ

Global Admin/System Admin có phạm vi rất rộng. Một thao tác nhầm có thể:

- Thay đổi user/group access cho toàn instance.
- Cấp hoặc thu hồi global permissions.
- Thay đổi application settings và ảnh hưởng nhiều project.
- Với System Admin, thay đổi infrastructure/server configuration.

Nguyên tắc:

1. Chỉ cấp global Admin cho nhóm vận hành Bitbucket thực sự cần.
2. Chỉ cấp System Admin cho người chịu trách nhiệm cấu hình hạ tầng/instance.
3. Không dùng Global Admin để giải quyết việc developer thiếu quyền tạo một repository.
4. Dùng project/repository permissions cho các nhóm phát triển.
5. Kiểm tra group membership và license count khi cấp Bitbucket User.

## 5. Project permissions: quyền dùng chung cho các repository trong project

### 5.1. Bốn mức project permission

Bitbucket Data Center có bốn mức project permission:

| Project permission | Browse | Clone / Pull | Tạo, xem, comment PR | Merge PR | Push | Tạo repository | Sửa project settings/permissions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Admin** | Có | Có | Có | Có | Có | Có | Có |
| **Create repository** | Có | Có | Có | Có | Có | Có; trở thành repo admin cho repo tự tạo | Không |
| **Write** | Có | Có | Có | Có nếu không bị hạn chế khác | Có | Không | Không |
| **Read** | Có | Có | Có | Không | Không | Không | Không |

### 5.2. Read

Project Read cho phép người dùng/nhóm:

- Browse repositories trong project.
- Clone/pull repositories.
- Browse và đóng góp vào pull requests theo quyền được tài liệu hỗ trợ.
- Không push commit vào repository.
- Không merge pull requests.
- Không tạo repository.
- Không sửa project settings hoặc project permissions.

Phù hợp với nhóm **auditors, stakeholders, downstream teams** cần đọc mã nguồn và theo dõi PR nhưng không được thay đổi Git refs.

### 5.3. Write

Project Write cho phép:

- Clone/pull repositories.
- Push commits vào repositories thuộc project.
- Tạo và đóng góp vào pull requests.
- Merge PR nếu không có branch restrictions hoặc điều kiện khác ngăn.
- Không tạo repository mới trong project.
- Không sửa project settings/permissions.

Write là quyền phổ biến cho developer, nhưng **không đồng nghĩa được push vào mọi branch**. Branch permissions có thể chặn main, release/* hoặc tags.

### 5.4. Create repository

Project Create repository bao gồm các hoạt động của Write và bổ sung khả năng:

- Tạo repository mới trong project.
- Trở thành **Repository Admin của các repositories do chính mình tạo**.
- Không trở thành Project Admin.
- Không có quyền sửa project-level permissions/settings chỉ vì đã tạo repository.

Đây là lựa chọn hữu ích khi nhóm cần chủ động tạo repo trong một vùng được quản trị, nhưng không cần quản lý toàn project.

### 5.5. Admin

Project Admin có quyền:

- Browse, clone/pull, push, merge theo các điều kiện còn lại.
- Tạo và quản trị repositories trong project.
- Sửa project settings và project permissions.
- Quản lý những thiết lập được hỗ trợ ở cấp project, bao gồm một số branch restrictions, merge settings và các repository settings được project quản lý.

Project Admin không phải System Admin; không được suy luận rằng họ có quyền sửa infrastructure/server configuration của Bitbucket.

### 5.6. Khi nào cấp project permission?

Cấp ở project khi nhiều repositories có cùng chủ sở hữu và nhóm cộng tác:

~~~text
Project COM:
  checkout-api
  payment-service
  order-worker
  shared-contracts

Group com-developers:
  Project Write

Group com-auditors:
  Project Read

Group com-platform-owners:
  Project Admin (chỉ những người quản trị toàn project)
~~~

Quyền project được áp dụng cho **các repositories hiện có và những repositories được tạo sau đó trong project**. Đây là lý do project permissions hữu ích cho các repositories có cùng boundary bảo mật.

## 6. Repository permissions: quyền riêng cho một Git repository

### 6.1. Ba mức repository permission

| Repository permission | Browse | Clone / fork / pull | Tạo/xem/comment PR | Merge PR | Push | Xóa PR, sửa repository settings/permissions |
| --- | --- | --- | --- | --- | --- | --- |
| **Admin** | Có | Có | Có | Có | Có | Có |
| **Write** | Có | Có | Có | Có nếu không bị hạn chế khác | Có | Không |
| **Read** | Có | Có | Có | Không | Không | Không |

### 6.2. Read

Repository Read cho phép:

- Xem repository.
- Clone/fetch/pull.
- Browse và đóng góp vào PR theo hành vi được hỗ trợ.
- Không push commit.
- Không merge PR.
- Không sửa repository settings hoặc repository permissions.

### 6.3. Write

Repository Write cho phép:

- Push commit vào repository.
- Tạo PR, comment và đóng góp vào review.
- Merge PR nếu không có branch permissions/merge restrictions khác ngăn.
- Không sửa repository settings/permissions.
- Không có các thao tác quản trị repo thuộc Admin.

### 6.4. Admin

Repository Admin quản lý một repository cụ thể:

- Sửa repository settings và repository permissions khi project không hạn chế.
- Quản lý các thiết lập repo như access keys, HTTP access tokens, hooks hoặc các tính năng khác được bật.
- Có các khả năng Read và Write.
- Xóa PR và thực hiện các thao tác quản trị repository theo chính sách.

Repository Admin **không tự trở thành Project Admin**. Một người có thể là Admin của checkout-api nhưng chỉ Read trong payment-service.

### 6.5. Khi nào cấp repository permission?

Dùng quyền riêng ở repo khi một nhóm chỉ cần ngoại lệ cho một repository:

~~~text
Project COM:
  com-developers = Write (mọi repo trong project)

Repository shared-contracts:
  shared-contracts-maintainers = Admin
  api-consumers = Read

Repository payment-service:
  payment-security-auditors = Read
~~~

Repository permissions được Atlassian mô tả là quyền cho user/group **ngoài quyền đã được project permission cấp**. Hãy kiểm tra cả project-level và repository-level entries khi audit quyền hiệu lực.

## 7. Kế thừa quyền từ project xuống repository

### 7.1. Quyền project được áp dụng cho repo

Mặc định, permissions đặt ở project được kế thừa bởi repositories trong project. Khi tạo repo mới, project permissions cũng được áp dụng.

Ví dụ:

~~~text
Project: COM
  Group com-developers → Write
  Group com-auditors   → Read

Repositories:
  checkout-api
  payment-service
  order-worker

Kết quả:
  com-developers có Write ở cả ba repos.
  com-auditors có Read ở cả ba repos.
~~~

Nếu ngày mai tạo thêm fraud-checker trong COM, các project permissions tiếp tục được áp dụng. Đây là lý do project permissions hữu ích cho các repositories có cùng boundary bảo mật.

### 7.2. Repository permissions là quyền bổ sung

Repository permissions cho phép thêm user/group vào một repo cụ thể:

~~~text
Project COM:
  com-developers → Write

Repository checkout-api:
  checkout-external-reviewers → Read
  checkout-maintainers → Admin
~~~

Các quyền này mở rộng danh sách người/nhóm được cấp quyền trên repo. **Không dùng một repository-level Read để kỳ vọng hạ Project Write của một user đã nhận qua group.** Nếu cần giảm quyền:

1. Kiểm tra user có thuộc group nào được cấp project Write không.
2. Kiểm tra các direct grants ở project.
3. Điều chỉnh group membership hoặc project-level assignment đúng phạm vi.
4. Xem repository-level entries và branch restrictions.
5. Kiểm thử bằng đúng tài khoản người dùng.

### 7.3. Phân tích ví dụ quyền cộng dồn

| User | Global | Project COM | Repository checkout-api | Kết quả cơ bản trên repo |
| --- | --- | --- | --- | --- |
| An | Bitbucket User | Write qua com-devs | Không có entry riêng | Write qua project |
| Bình | Bitbucket User | Read qua com-auditors | Write trực tiếp | Write được cấp thêm trên repo |
| Chi | Bitbucket User | Không có COM grant | Read trực tiếp | Read trên repo |
| Dũng | Project Creator | Không có COM grant | Không có entry | Có thể đăng nhập/tạo project theo global, chưa có quyền đọc repo COM |
| Hà | Global Admin | Không cần project grant để có full access | Không cần repo grant | Có quyền quản trị rộng toàn instance |

Bảng này minh họa mô hình; kết quả thực tế còn phụ thuộc nhóm, user directory, các global Admin/System Admin và branch restrictions.

## 8. Project Admin có thể giới hạn repository admins

### 8.1. Tính năng từ Bitbucket Data Center 8.8

Mặc định, repository settings kế thừa từ project có thể được repository admins sửa. Từ **Bitbucket Data Center 8.8**, Project Admin có thể dùng **Restrict changes to repository settings** để kiểm soát một số thay đổi ở repository level.

Tài liệu Atlassian liệt kê các vùng liên quan:

- Access keys.
- HTTP access tokens.
- Project permissions.
- Branches / branch settings.
- Merge checks.
- Merge strategies.
- Hooks.

Các mục hiển thị/cách áp dụng có thể phụ thuộc version. Kiểm tra UI đúng phiên bản instance trước khi đưa vào runbook.

### 8.2. Tác động quan trọng

Khi Project Admin bật hạn chế:

- Repository admins có thể bị ngăn sửa các loại settings được project kiểm soát.
- Project Admin giữ quyền quản trị tập trung cho những thiết lập đó.
- **Các repository-level permission entries đã tồn tại không tự bị xóa hoặc thay đổi** chỉ vì bật restriction.
- Cần audit quyền đã tồn tại trước khi bật; không coi restriction là công cụ tự dọn toàn bộ access.

### 8.3. Ví dụ

~~~text
Project PAY:
  Project Admins: platform-security
  Project Write: payments-developers

Repository payment-api:
  Repository Admin: payment-maintainers

Policy:
  Project Admin restricts repository admins from changing
  selected repository settings (for example, project permissions
  and hooks) where supported by this Bitbucket version.
~~~

payment-maintainers vẫn có thể quản trị các phần repo được cho phép, nhưng không được tùy ý thay đổi những cài đặt đã bị Project Admin khóa ở phạm vi project.

### 8.4. Cách kiểm tra trên UI

~~~text
Project
  → Settings
  → Project permissions / repository settings controls
  → Restrict changes to repository settings
  → chọn các settings muốn quản lý tập trung
  → Save
~~~

Tên menu cụ thể có thể thay đổi theo phiên bản. Thực hiện trên sandbox trước; sau khi bật, thử bằng một Repository Admin và xác nhận chính xác những settings nào còn được chỉnh sửa.

## 9. Branch permissions: hạn chế thao tác sau quyền project/repository

### 9.1. Branch permissions không phải repository permission

Project/Repository permission trả lời:

> Người này có quyền làm việc với repository hay không?

Branch permission trả lời:

> Người này có được thực hiện thao tác cụ thể trên branch/tag này không?

Ví dụ user có Write trong checkout-api nhưng branch main bị cấu hình **Prevent changes without a pull request**. User có thể push lên feature/checkout nhưng không thể push trực tiếp vào main.

### 9.2. Branch permission là restriction

Theo tài liệu Atlassian, branch permissions:

- Dựa trên user/group và có thể có ngoại lệ cho một số user/group/access key.
- Được kiểm tra sau project và repository permissions.
- Có thể chặn push hoặc xóa branch/tag không được phép.
- Có thể áp dụng cho branch name, branch pattern hoặc branching model.
- Có thể cấu hình ở project để áp dụng cho repositories thuộc project, hoặc riêng một repository.

Nếu không có branch permissions, người có commit access vào repository có thể push lên các branches theo quyền repository thông thường.

### 9.3. Các restriction thường gặp

| Restriction | Tác dụng |
| --- | --- |
| **Prevent all changes** | Chặn push vào branch được chọn; có thể chặn tạo branch trùng pattern theo mô tả của tính năng |
| **Prevent branch creation** | Chặn tạo branch mới khớp branch/pattern được cấu hình (có trong tài liệu 11.0) |
| **Prevent deletion** | Chặn xóa branch hoặc tag |
| **Prevent rewriting history** | Chặn force push/rebase làm rewrite history |
| **Prevent changes without a pull request** | Chặn direct push; thay đổi phải đi qua PR |

Một điểm cần đọc kỹ trong UI: ghi chú tổng quát của tài liệu nói branch permissions không ngăn tạo branch nói chung và được kiểm tra khi cập nhật refs hiện có; tuy nhiên Bitbucket Data Center 11.0 cũng có restriction riêng **Prevent branch creation**. Vì vậy phải phân biệt **restriction được chọn** và hành vi cụ thể của version, không suy diễn từ một câu mô tả chung.

### 9.4. Áp dụng ở cấp project

Để bảo vệ main của tất cả repositories trong project:

~~~text
Project COM
  → Project settings
  → Branch permissions
  → Add permission
  → Branches: main
  → Restrictions: Prevent changes without a pull request
  → Exemptions: release-bot (nếu được phê duyệt)
  → Create
~~~

Thao tác này cần Project Admin. Branch permission ở project áp dụng cho repositories trong project.

### 9.5. Áp dụng ở cấp repository

Nếu chỉ payment-service có nhánh release đặc biệt:

~~~text
Repository payment-service
  → Repository settings
  → Branch permissions
  → Add permission
  → Branch pattern: release/*
  → Restrictions: Prevent rewriting history
  → Create
~~~

Repository-level branch permissions là **bổ sung** cho những restrictions được áp dụng từ project.

### 9.6. Phân biệt branch restrictions và merge checks

- **Project/repository permissions** xác định quyền truy cập/push/merge chung.
- **Branch permissions** ngăn những thao tác cụ thể trên branch/tag, ví dụ direct push.
- **Merge checks** kiểm tra điều kiện PR như approvals, build status hoặc tasks.

Một user có Write và được phép merge có thể vẫn bị branch restriction chặn direct push. Ngược lại, branch permission yêu cầu PR không tự đảm bảo PR có đủ approvals hoặc CI xanh; cần cấu hình merge checks tương ứng.

## 10. Nhóm người dùng và external directories

### 10.1. Internal user directory

Bitbucket Data Center có **internal user directory** được bật sẵn khi cài đặt. Admin/System Admin có thể:

- Tạo user.
- Tạo group.
- Thêm user vào group.
- Gán global/project/repository permissions cho user hoặc group.
- Kiểm tra trạng thái license và user activity.

### 10.2. External user directories

Bitbucket Data Center có thể kết nối external directories như:

- LDAP / Microsoft Active Directory.
- Jira Data Center (theo khả năng và phiên bản được hỗ trợ).
- Atlassian Crowd.

External directory giúp tổ chức quản lý user/group tập trung. Tuy nhiên cần phân biệt bốn chức năng:

| Chức năng | Câu hỏi |
| --- | --- |
| Authentication | Ai đang gửi yêu cầu và danh tính được xác thực ra sao? |
| Authorization | User được phép truy cập project/repository nào? |
| User management | Thuộc tính hồ sơ user được quản lý ở đâu? |
| Group membership | Thành viên của group được lưu và cập nhật ở đâu? |

Một directory có thể được dùng cho một hoặc nhiều chức năng. **Kết nối LDAP/Jira/Crowd không tự cấp quyền đăng nhập Bitbucket**: vẫn phải gán global permission Bitbucket User trở lên cho user/group phù hợp.

### 10.3. External directory thường là read-only trong Bitbucket

Với external directory connection ở chế độ read-only, user và group được lấy từ hệ thống bên ngoài; thay đổi thành viên hoặc thuộc tính cần thực hiện ở **nguồn directory** thay vì sửa trong Bitbucket.

Ví dụ:

~~~text
LDAP group: grp-commerce-dev
  ├── An
  ├── Bình
  └── Chi

Bitbucket:
  grp-commerce-dev → Global Bitbucket User
  grp-commerce-dev → Project COM / Write
~~~

Khi một nhân viên được thêm vào group ở LDAP, Bitbucket có thể nhận membership theo đồng bộ directory; quyền tương ứng phát sinh từ group grants đã cấu hình trong Bitbucket.

### 10.4. Vì sao dùng group tốt hơn cấp user riêng?

- Onboarding: thêm user vào group theo vai trò.
- Chuyển nhóm: thay membership thay vì rà từng repository.
- Offboarding: xóa khỏi group nguồn và kiểm tra quyền trực tiếp còn sót.
- Audit: permission entries thể hiện rõ nhóm nào được cấp quyền.
- Consistency: cùng một nhóm có quyền tương tự trên nhiều repos.

Tuy nhiên, không tạo group quá rộng như all-employees rồi cấp Project Write cho project nhạy cảm. Group phải gắn với **business role** và owner chịu trách nhiệm.

## 11. Quyền tạo project và repository

### 11.1. Tạo project

Điều kiện: user có **global Project Creator** hoặc quyền global cao hơn.

Các bước:

1. Mở Bitbucket Data Center.
2. Chọn **Projects → Create project**.
3. Nhập project name.
4. Chọn project key ngắn, duy nhất, dễ nhận biết và dùng trong URL.
5. Thêm avatar nếu cần.
6. Chọn **Create project**.
7. Mở Project settings để cấu hình project permissions.

Project key ví dụ:

~~~text
Project name: Commerce Platform
Project key : COM
URL example : https://bitbucket.company.example/projects/COM
~~~

### 11.2. Tạo repository trong project

Điều kiện: có project permission **Create repository** hoặc **Admin** trong project (hoặc quyền cao hơn).

Các bước:

1. Mở project cần chứa repository.
2. Chọn **Create repository**.
3. Nhập repository name và slug theo chuẩn tổ chức.
4. Chọn các tùy chọn khởi tạo phù hợp.
5. Tạo repository.
6. Kiểm tra project permissions đã áp dụng cho repo mới.
7. Nếu cần ngoại lệ, mở **Repository settings → Repository permissions** và cấp quyền bổ sung.

Khi repository được tạo, project permissions được áp dụng cho repository. Điều đó có nghĩa repositories trong cùng project chia sẻ quyền nền tảng từ project.

### 11.3. Không cấp quyền vượt nhu cầu

| Nhu cầu | Quyền phù hợp |
| --- | --- |
| Đăng nhập và xem nội dung được cấp quyền | Global Bitbucket User + project/repo Read |
| Tạo project mới | Global Project Creator |
| Tạo repo trong project hiện hữu | Project Create repository |
| Push/merge PR trong project | Project Write (nếu không có restriction khác) |
| Quản trị một repository | Repository Admin |
| Quản trị toàn project | Project Admin |
| Quản lý user/global settings | Global Admin |
| Quản lý server/infrastructure configuration | System Admin |

**Không cấp Global Admin để tạo project/repository.** Project Creator hoặc project-level Create repository là hai phạm vi nhỏ hơn, phù hợp hơn.

## 12. Ví dụ thiết kế quyền cho nhóm Commerce

### 12.1. Cấu trúc project

~~~text
Bitbucket Data Center instance
  Project COM — Commerce Platform
    checkout-api
    payment-service
    order-worker
    shared-contracts

  Project PLAT — Platform Engineering
    runner-config
    deployment-templates
~~~

### 12.2. Global groups

| Group | Global permission | Mục đích |
| --- | --- | --- |
| bb-users | Bitbucket User | User đủ điều kiện đăng nhập |
| bb-project-creators | Project Creator | Nhóm được tạo project mới |
| bb-app-admins | Admin | Quản trị user và application settings |
| bb-sysadmins | System Admin | Quản trị infrastructure/server config |

### 12.3. Project COM groups

| Group | Project COM permission | Kết quả |
| --- | --- | --- |
| com-developers | Write | Push/PR/merge theo restrictions trên các repo COM |
| com-auditors | Read | Browse/clone và theo dõi PR |
| com-repo-creators | Create repository | Tạo repo mới trong COM và Admin repo tự tạo |
| com-project-owners | Admin | Quản trị project và các repos thuộc COM |

### 12.4. Ngoại lệ theo repository

| Repository | Group | Repository permission | Lý do |
| --- | --- | --- | --- |
| payment-service | payment-security-auditors | Read | Audit riêng mã thanh toán |
| checkout-api | checkout-maintainers | Admin | Quản trị repository cụ thể |
| shared-contracts | mobile-consumers | Read | Đọc contracts dùng chung |

### 12.5. Branch policy

~~~text
Project COM:
  main:
    Prevent changes without a pull request
    Prevent rewriting history
  release/*:
    Prevent deletion
    Prevent rewriting history

Repository payment-service:
  hotfix/*:
    chỉ nhóm payment-release được miễn một số restriction
~~~

Những branch rules trên chỉ là thiết kế minh họa; cần xác minh tên restriction, exemptions và khả năng áp dụng trong phiên bản Bitbucket Data Center đang chạy.

## 13. Kiểm tra quyền hiệu lực bằng các câu hỏi thực tế

Khi user báo không làm được một thao tác, hãy phân tích theo đúng tầng:

| Thao tác | Kiểm tra trước |
| --- | --- |
| Không đăng nhập được | User directory + global Bitbucket User permission + trạng thái license |
| Đăng nhập được nhưng không thấy project | Project permission hoặc quyền Global Admin/System Admin |
| Thấy project nhưng không clone được một repo | Project/repository Read, repo access và authentication Git |
| Clone được nhưng push bị từ chối | Project/repository Write, branch restrictions, authentication/token |
| Push feature branch được nhưng push main bị từ chối | Branch permission trên main |
| Tạo PR được nhưng không merge được | Write/Merge permission, branch restrictions, merge checks và trạng thái PR |
| Không tạo được repository | Project Create repository/Admin hoặc quyền cao hơn |
| Không tạo được project | Global Project Creator hoặc global Admin/System Admin |
| Repository Admin không sửa được settings | Project Admin đã restrict changes to repository settings |
| Không sửa được global permissions | Global Admin/System Admin |
| Không sửa được server config | Cần System Admin |

### 13.1. Không suy luận từ giao diện đơn lẻ

Một user không nhìn thấy nút Create repository không đủ chứng minh thiếu global permission; hãy kiểm tra project permission. Một user thấy project nhưng không thấy repository có thể thiếu quyền ở repo cụ thể hoặc repository bị archive/visibility khác. Một lệnh Git push bị từ chối có thể do branch permission, SSH/HTTP authentication hoặc hook — không chỉ do project role.

### 13.2. Audit bằng export

Bitbucket Data Center có thể xuất danh sách users và user permissions từ khu vực **Administration → Users → Export** theo tính năng và license hỗ trợ. Atlassian cũng mô tả việc lấy quyền của project/repository cụ thể qua REST API để lập báo cáo.

Khi audit:

1. Export users và global permissions.
2. Lập danh sách groups và membership từ nguồn directory.
3. Export project permissions cho các project nhạy cảm.
4. Kiểm repository-level exceptions.
5. Rà branch permissions và exemptions.
6. So sánh với owner/project inventory và ticket phê duyệt.

Không chỉ audit user grants; cần kiểm **group grants** vì một user có thể nhận quyền qua nhiều nhóm.

## 14. Global Policies cho việc xóa và archive repository

Global permissions có tab **Policies** để xác định mức quyền nào được phép:

- Delete repository.
- Archive/unarchive repository.

Theo tài liệu hiện hành, mặc định người có **Repository Admin trở lên** có thể xóa và archive/unarchive repositories. Admin có thể chọn mức permission khác theo chính sách tổ chức tại:

~~~text
Administration
  → Accounts
  → Global permissions
  → Policies
  → Delete repository policy
  → Archive/unarchive policy
  → Save
~~~

Đây là policy ở phạm vi instance. Nếu tổ chức không muốn Repository Admin tự xóa repo, hãy đặt ngưỡng cao hơn và thông báo quy trình yêu cầu xóa/archive. Trước khi thay đổi, kiểm tra các integrations/automation đang dựa vào hành vi cũ.

## 15. Các nguyên tắc thiết kế quyền an toàn

### 15.1. Least privilege

- Chỉ cấp global Bitbucket User cho những người thực sự cần đăng nhập.
- Không cấp Project Creator cho toàn bộ developers nếu project creation cần kiểm soát.
- Dùng Project Write thay vì Project Admin cho developers.
- Dùng Repository Admin cho owner chịu trách nhiệm một repo, không cấp cho mọi maintainer.
- Dùng branch permissions bảo vệ main, release/*, tags.
- Tách người viết code, người review và người quản trị policy nếu yêu cầu segregation of duties.

### 15.2. Ưu tiên groups

Nhóm nên phản ánh chức năng:

~~~text
bitbucket-users
project-com-developers
project-com-auditors
repo-payment-maintainers
repo-payment-release
bitbucket-global-admins
bitbucket-system-admins
~~~

Không dùng tên group chung như admins cho mọi phạm vi; ghi rõ global/project/repository để giảm nhầm lẫn.

### 15.3. Quản lý external directories

- Dùng directory có nguồn dữ liệu chính thức.
- Xác định nơi quản lý user/group membership.
- Đảm bảo external directory group có global Bitbucket access khi cần.
- Không chỉnh user/group trong Bitbucket nếu nguồn external directory là read-only.
- Giữ ít nhất một đường quản trị/khôi phục nội bộ theo hướng dẫn vận hành, tránh tự khóa instance khi thay đổi directory.
- Kiểm tra license count khi mở rộng group membership.

### 15.4. Review quyền định kỳ

Theo chu kỳ, rà:

- Global Admin/System Admin và Project Creator.
- Project Admin trên project nhạy cảm.
- Repository Admin trực tiếp và qua group.
- User/group grants không còn owner.
- Contractors/external accounts đã hết nhiệm vụ.
- Branch permission exemptions và access keys.
- Repository delete/archive policy.

## 16. Tình huống thực tế: vì sao cấp Global Admin là sai?

Một developer cần tạo repository fraud-rules trong project COM. Người quản trị cấp Global Admin để developer thấy nút tạo repository.

**Hậu quả:** developer có quyền quản trị users/groups, thay đổi global permissions và application settings trên toàn instance, trong khi nhu cầu thực tế chỉ là tạo một repo trong COM.

**Cách cấp đúng:**

1. Đảm bảo developer có global Bitbucket User để đăng nhập.
2. Cấp project-level Create repository trên COM.
3. Developer tạo fraud-rules.
4. Developer trở thành Repository Admin của repo mình tạo.
5. Project Admin kiểm tra branch settings, hooks, access tokens và review policy.
6. Nếu developer không cần tạo repo khác, không cấp Global Project Creator.

Đây là cách giảm blast radius mà vẫn đáp ứng công việc.

## 17. Tình huống: project-level Write quá rộng

Project PAY chứa:

~~~text
payment-api
payment-reconciliation
payment-secrets-docs
payment-migration
~~~

Nhóm payments-developers được cấp Project Write nên có Write ở tất cả repositories, bao gồm cả repo tài liệu nhạy cảm.

Nếu payment-secrets-docs chỉ nên cho nhóm security đọc, không nên cho payments-developers Write qua project. Hãy:

1. Xem lại boundary project; có thể tách repo nhạy cảm sang project riêng.
2. Nếu vẫn cùng project, điều chỉnh group/project grants để không cấp Write quá rộng.
3. Thiết kế groups theo trách nhiệm và dữ liệu.
4. Cấp repository-level grants bổ sung cho các nhóm cần truy cập.
5. Kiểm tra quyền hiệu lực qua user test accounts.

**Repository-level Read không phải deny override** cho một group đã có Project Write. Phải xử lý nguồn grant gây ra quyền Write.

## 18. Bài thực hành 1: mô hình hóa một project và các repositories

**Mục tiêu:** xác định phạm vi project/repository trước khi cấp quyền.

### Bối cảnh

Một nhóm Commerce cần quản lý:

~~~text
Project COM
  checkout-api
  payment-service
  order-worker
~~~

Các nhóm:

~~~text
com-developers
com-auditors
payment-maintainers
~~~

### Yêu cầu

1. com-developers được push và tạo PR trên cả ba repositories.
2. com-auditors chỉ đọc repositories.
3. payment-maintainers quản trị riêng payment-service.
4. Chỉ com-project-owners được sửa project permissions.
5. Chỉ bb-sysadmins được sửa infrastructure/server configuration.

### Bài làm mẫu

| Group | Global | Project COM | Repo riêng |
| --- | --- | --- | --- |
| bb-users | Bitbucket User | — | — |
| com-developers | Bitbucket User qua group | Write | — |
| com-auditors | Bitbucket User qua group | Read | — |
| payment-maintainers | Bitbucket User qua group | — | payment-service: Admin |
| com-project-owners | Bitbucket User qua group | Admin | — |
| bb-sysadmins | System Admin | Full access theo global scope | — |

**Câu hỏi thảo luận:** Nếu một user thuộc cả com-developers và com-auditors, kết quả quyền nào cần được kiểm tra? Hãy xác định toàn bộ grants và không giả định Read sẽ hạ Write.

## 19. Bài thực hành 2: phân biệt global Project Creator và project Create repository

Tạo một ma trận test trong môi trường sandbox:

| User thử nghiệm | Global permission | Project COM permission | Kết quả cần kiểm |
| --- | --- | --- | --- |
| User A | Bitbucket User | Read | Đăng nhập được; không tạo project/repo |
| User B | Project Creator | Không có COM grant | Tạo project mới; không mặc nhiên truy cập COM |
| User C | Bitbucket User | Create repository | Tạo repo trong COM; trở thành repo admin của repo tự tạo |
| User D | Bitbucket User | Write | Push/merge theo restrictions; không tạo repo |
| User E | Bitbucket User | Admin | Quản trị project và repositories |

Không dùng tài khoản thật có quyền production để thử thao tác tạo/xóa. Chỉ tạo project/repository sandbox có owner và cleanup plan.

## 20. Bài thực hành 3: kiểm chứng branch restrictions

**Mục tiêu:** chứng minh branch permissions được kiểm tra sau project/repository permission.

### Cấu hình thử

~~~text
Repository: checkout-api
Project COM: com-developers = Write

Project branch permissions:
  main:
    Prevent changes without a pull request
    Prevent rewriting history

Repository branch permissions:
  release/*:
    Prevent deletion
~~~

### Các bước test

1. Dùng user trong com-developers.
2. Push một commit lên feature/lab-branch — kỳ vọng được phép.
3. Thử push trực tiếp lên main — kỳ vọng bị chặn nếu restriction đúng.
4. Tạo PR từ feature branch sang main — kiểm tra quyền PR/review/merge.
5. Thử force push lên main trong sandbox — kỳ vọng bị chặn bởi Prevent rewriting history.
6. Tạo release branch và thử xóa — kiểm tra repository/project branch restriction.

### Kết quả cần ghi

| Thao tác | Project/Repo permission | Branch restriction | Kết quả |
| --- | --- | --- | --- |
| Push feature branch | Write | Không có rule chặn | Allowed |
| Push main trực tiếp | Write | Prevent changes without PR | Denied |
| Force push main | Write | Prevent rewriting history | Denied |
| Push qua PR merge | Write | PR path allowed; merge checks vẫn được kiểm tra | Theo policy |

## 21. Troubleshooting: lỗi quyền thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| User có trong LDAP nhưng không login được | Chưa cấp global Bitbucket User | Thêm user/group vào Global permissions |
| User login được nhưng không thấy project | Không có project grant hoặc project không public | Kiểm Project permissions |
| User thấy project nhưng không clone được một repo | Repo access/visibility/authentication | Kiểm project/repository permissions và Git credentials |
| User clone được nhưng push bị từ chối | Chỉ có Read hoặc branch restriction | Kiểm Write và branch rules |
| User có Write nhưng không push được main | Branch restriction hoạt động | Kiểm branch pattern, exemptions, đúng repository |
| Reviewer có Read nhưng tạo được PR | Đây có thể là hành vi đúng | Read có thể tạo/đóng góp PR nhưng không push/merge |
| User không merge được PR | Thiếu Write/Merge hoặc branch/merge checks ngăn | Kiểm quyền và trạng thái PR |
| User không tạo project | Thiếu global Project Creator | Cấp đúng global permission nếu nhiệm vụ yêu cầu |
| User không tạo repository trong project | Thiếu Project Create repository/Admin | Cấp project permission, không cấp global Admin |
| Repo Admin không sửa repository permissions | Project Admin bật Restrict changes | Yêu cầu Project Admin xử lý |
| Bật restrict nhưng user vẫn có quyền cũ | Existing repository-level permissions unaffected | Audit và chỉnh các entries hiện hữu |
| Project Write làm user có quyền trên repo mới | Project grants được kế thừa | Kiểm project boundary trước khi tạo repo |
| Global Admin không sửa infrastructure config | Chỉ có Admin, chưa có System Admin | Chỉ cấp System Admin nếu thực sự cần |
| External group thay đổi nhưng Bitbucket không cập nhật ngay | Directory sync/cache/order/connector issue | Kiểm source directory và đồng bộ |
| User group từ LDAP không chỉnh được trong Bitbucket | External directory là read-only | Thay membership tại LDAP/source directory |
| Repository Admin không xóa được repo | Global Policies hạn chế delete/archive | Kiểm Administration → Global permissions → Policies |
| Không biết user nhận Write từ đâu | Direct và group grants nhiều tầng | Audit global/project/repo groups và memberships |
| Repo permission Read không giảm project Write | Repo grant không phải deny override | Sửa nguồn Project Write/group membership |
| User tạo được repo nhưng không sửa project settings | Chỉ có Project Create repository | Cần Project Admin nếu nhiệm vụ thực sự yêu cầu |
| Branch pattern không khớp | Pattern sai hoặc branch name khác | Kiểm pattern và thử trong sandbox |
| Project branch permission không áp dụng repo dự kiến | Repo không thuộc project hoặc rule/exemption khác | Kiểm project membership và scope |

### Thứ tự chẩn đoán

~~~text
1. Xác định đúng Bitbucket Data Center instance và version.
2. Xác định user/group và user directory nguồn.
3. Kiểm Global permissions: user có được login không?
4. Kiểm Project permissions: quyền kế thừa là gì?
5. Kiểm Repository permissions: có grants bổ sung nào?
6. Kiểm Branch permissions: thao tác có bị restriction không?
7. Kiểm merge checks, hooks hoặc repository settings restriction.
8. Kiểm Git SSH/HTTP authentication và access token.
9. Kiểm Global Policies nếu thao tác delete/archive.
10. Ghi kết quả bằng user test và audit evidence.
~~~

## 22. Ma trận kiểm thử quyền tổng hợp

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| User không có global permission | Không đăng nhập được |
| User có Bitbucket User, không có project/repo grants | Đăng nhập được nhưng không có quyền vào private projects/repos |
| User có Project Read | Browse/clone/pull và đóng góp PR; không push/merge |
| User có Project Write | Push/merge PR nếu không có restriction khác |
| User có Project Create repository | Tạo repo trong project và thành repo admin của repo mình tạo |
| User có Project Admin | Quản trị project và repos trong project |
| User có Repository Read | Chỉ đọc/clone/fork repo cụ thể và đóng góp PR |
| User có Repository Write | Push/merge PR repo cụ thể nếu không bị hạn chế |
| User có Repository Admin | Quản trị repository settings/permissions theo policy |
| User có Global Project Creator | Tạo project mới trên instance |
| User có Global Admin | Quản lý users/groups/global permissions/application settings |
| User có System Admin | Có thêm quyền sửa infrastructure/server config |
| Project Write group áp dụng cho repo mới | User nhận Write ở repo mới qua project |
| Repo Read entry nhưng user có project Write | Không coi Read là hạ quyền; kiểm nguồn Write |
| Project Admin restrict settings | Repo Admin bị hạn chế với settings được chọn |
| Existing repo-level permission khi bật restrict | Không tự bị xóa; phải audit riêng |
| Branch Prevent changes without PR | Direct push bị chặn, PR path được dùng |
| Branch Prevent rewriting history | Force push/rebase rewrite bị chặn |
| Branch Prevent deletion | Xóa branch/tag bị chặn theo phạm vi |
| Global policy chặn delete repository | Repository Admin có thể không xóa được repo |
| External user có trong LDAP nhưng không có global permission | Không đăng nhập được |

## 23. Câu hỏi tự kiểm tra

1. **Project trong Bitbucket Data Center là gì?** Một vùng logic nhóm repositories và quản lý quyền chung.
2. **Repository là gì?** Kho Git chứa commits, branches, tags, PRs và repository settings.
3. **Global permission điều khiển điều gì?** Quyền đăng nhập và quyền quản trị toàn instance.
4. **Mức global tối thiểu để login?** Bitbucket User.
5. **Project Creator làm gì?** Tạo project mới trên instance.
6. **Create repository ở project làm gì?** Tạo repo trong project và trở thành repo admin của repo mình tạo.
7. **Global Admin khác System Admin thế nào?** System Admin có thêm quyền sửa infrastructure/server configuration.
8. **Project Read có push được không?** Không.
9. **Project Write có merge PR không?** Có nếu không có restriction khác.
10. **Project Create repository có sửa project permissions không?** Không.
11. **Project Admin có quản trị repositories trong project không?** Có.
12. **Project permission có được kế thừa xuống repositories không?** Có, theo mặc định.
13. **Repository permission có thể cấp thêm quyền cho repo riêng không?** Có.
14. **Repository Read có thể hạ Project Write không?** Không nên coi nó là deny override.
15. **Repository Write khác Admin ở đâu?** Write không quản trị repository settings/permissions.
16. **Branch permissions được kiểm tra khi nào?** Sau project/repository permissions như lớp restriction bổ sung.
17. **Branch permissions có thể áp ở project không?** Có, cho repositories trong project.
18. **Branch permissions có thể áp theo pattern không?** Có.
19. **Prevent changes without PR làm gì?** Chặn direct pushes, thay đổi đi qua PR.
20. **Prevent rewriting history ngăn gì?** Force push/rebase làm rewrite branch history.
21. **Từ Bitbucket 8.8 Project Admin có thể làm gì?** Hạn chế repository admins sửa một số repository settings.
22. **Bật Restrict changes có xóa repo-level permissions cũ không?** Không.
23. **User từ LDAP có thể login ngay sau khi kết nối directory không?** Không, cần global Bitbucket access.
24. **Nếu external directory read-only, sửa group membership ở đâu?** Ở nguồn directory.
25. **Global Policies có thể quản lý gì?** Ai được delete và archive/unarchive repositories.
26. **Project Creator và Project Create repository giống nhau không?** Không, một quyền toàn instance và một quyền trong project.
27. **Có nên cấp Global Admin cho mọi repository maintainer không?** Không.
28. **Khi user push thất bại trên main nhưng push feature branch được, kiểm gì trước?** Branch permissions.
29. **Một user nhận quyền qua nhiều groups thì cần audit gì?** Toàn bộ group memberships và grants ở global/project/repository.
30. **Project và Jira project có đồng nghĩa không?** Không, đó là các đối tượng khác nhau trong hai sản phẩm.

## 24. Checklist thiết kế và audit quyền

**Cấu trúc**

- [ ] Xác định đúng Bitbucket Data Center instance và version.
- [ ] Project có project key rõ ràng, owner và mục đích.
- [ ] Repositories được nhóm theo boundary dữ liệu/nhóm sở hữu.
- [ ] Không dùng project chỉ vì tên team nếu các repos có yêu cầu bảo mật khác nhau.

**Global permissions**

- [ ] Mỗi user/group cần login có Bitbucket User permission.
- [ ] Project Creator chỉ cấp cho người cần tạo project mới.
- [ ] Global Admin và System Admin được giới hạn rất ít.
- [ ] Global Admin không bị nhầm với Project/Repository Admin.
- [ ] Global delete/archive policies được rà soát.

**Project/repository permissions**

- [ ] Project Read/Write/Create repository/Admin được chọn đúng nhiệm vụ.
- [ ] Project permissions không cấp Write quá rộng cho repos nhạy cảm.
- [ ] Repository-level exceptions có owner và lý do.
- [ ] Không dùng repository Read để kỳ vọng hạ project Write.
- [ ] Repository Admin không tự động trở thành Project Admin.
- [ ] Kiểm tra Restrict changes to repository settings nếu project cần quản lý tập trung.
- [ ] Existing repository-level permission entries được audit sau khi bật restriction.

**Branch và PR**

- [ ] Branch restrictions bảo vệ main và release/*.
- [ ] Có rule phù hợp cho direct push, delete, history rewrite và PR-only changes.
- [ ] Exemptions chỉ dành cho users/groups/access keys đã phê duyệt.
- [ ] Merge checks/hook policies được xem cùng branch permissions.
- [ ] Có negative tests xác nhận push/merge bị chặn đúng.

**Users/groups và directories**

- [ ] Internal/external directory source of truth đã được xác định.
- [ ] External directory users/groups được cấp global access riêng.
- [ ] Group membership được quản lý tại đúng nguồn.
- [ ] License count được theo dõi khi thêm user vào global Bitbucket User.
- [ ] Offboarding rà cả direct user grants và group grants.
- [ ] Có admin nội bộ dự phòng theo hướng dẫn directory/lockout recovery.

**Bằng chứng**

- [ ] Có export/report global permissions.
- [ ] Có project/repository permission inventory.
- [ ] Có branch permission inventory và exemptions.
- [ ] Có owner cho mỗi global admin, project admin và repo admin.
- [ ] Có ngày review tiếp theo và ticket phê duyệt thay đổi.

## 25. Tổng kết và tài liệu tham khảo

Để quản trị đúng **project, repository và quyền toàn cục** trong Bitbucket Data Center, hãy nhớ:

1. **Instance** chứa global settings và toàn bộ projects/repositories.
2. **Project** gom repositories và cấp quyền chung theo nhóm.
3. **Repository** chứa Git history/branches/PR và có thể có permission riêng bổ sung.
4. **Global permissions** xác định ai đăng nhập, ai tạo project và ai quản trị instance.
5. **Project permissions** gồm Read, Write, Create repository, Admin.
6. **Repository permissions** gồm Read, Write, Admin.
7. **Branch permissions** là restriction bổ sung sau các quyền project/repository.
8. **External directory** quản lý danh tính/nhóm nhưng không tự cấp global Bitbucket access.
9. **Restrict changes to repository settings** giúp Project Admin giữ một số settings tập trung, nhưng không xóa permission entries đã tồn tại.
10. Luôn kiểm tra quyền hiệu lực bằng user/group test và audit grants ở mọi tầng.

### Tài liệu Atlassian chính thức đã đối chiếu

1. [Global permissions — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/global-permissions-776640369.html) — bốn global levels và Policies delete/archive.
2. [Using project permissions — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/using-project-permissions-776639801.html) — kế thừa project permissions, bốn project levels và restriction repository settings.
3. [Using repository permissions — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/using-repository-permissions-776639771.html) — ba repository levels, quyền bổ sung ngoài project và PR task permissions.
4. [Using branch permissions — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/using-branch-permissions-776639807.html) — branch restrictions, patterns, exemptions và thao tác bị chặn.
5. [Creating projects — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/creating-projects-776639848.html) — Project Creator, project key và Restrict changes to repository settings.
6. [Creating repositories — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/creating-repositories-776639815.html) — project permissions áp dụng khi tạo repository.
7. [Users and groups — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/users-and-groups-1822591309.html) — internal directory, groups, global access, license và export user permissions.
8. [External user directories — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/external-user-directories-1822591459.html) — LDAP/Jira/Crowd, authentication, authorization, user management và group membership.
9. [4 Levels of Bitbucket Server Permissions — Atlassian Support](https://support.atlassian.com/bitbucket-data-center/kb/4-levels-of-bitbucket-server-permissions/) — giải thích bốn phạm vi permission; bài KB cập nhật ngày 03/06/2026.
10. [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html) — mốc phát hành 08/12/2026 và version documentation.

*Lưu ý phiên bản:* Bài được xây dựng theo tài liệu Atlassian đối chiếu **tháng 12/2026**, với tài liệu permission hiện hành của Bitbucket Data Center 11.0 và một số trang user/directory 10.4. Tên menu, chức năng và khả năng có thể khác ở các phiên bản cũ hoặc instance đã tùy biến. Bitbucket Server đã kết thúc hỗ trợ; bài này tập trung **Bitbucket Data Center**. Không áp các vai trò, quyền workspace của Bitbucket Cloud cho Data Center. Khi thay đổi global permissions, project restrictions, repository permissions hoặc branch rules trên production, cần owner, phê duyệt, kiểm thử bằng tài khoản phù hợp và lưu lại bằng chứng audit.
