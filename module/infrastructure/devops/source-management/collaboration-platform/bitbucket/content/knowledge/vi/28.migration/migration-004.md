# Lập kế hoạch di chuyển Bitbucket Server hoặc Data Center sang Cloud

## 1. Mục tiêu và bối cảnh

Di chuyển Bitbucket Server hoặc Bitbucket Data Center sang **Bitbucket Cloud** là một thay đổi nền tảng, ảnh hưởng đến source code, pull request, danh tính người dùng, phân quyền, CI/CD, tích hợp và quy trình phát hành. Mục tiêu không chỉ là đưa Git repositories lên một workspace mới. Nhóm cần giữ được lịch sử cần thiết, khôi phục quyền đúng người, tái tạo các kiểm soát chất lượng và bảo đảm developer có thể tiếp tục clone, review, build và release sau cutover.

Atlassian cung cấp **Bitbucket Cloud Migration Assistant (BCMA)** để di chuyển repositories, pull requests và các dữ liệu liên quan được hỗ trợ từ Server/Data Center sang Cloud. Đây là phương pháp được Atlassian khuyến nghị. Tuy vậy, BCMA không chuyển toàn bộ cấu hình, Marketplace app data, webhook, CI secrets hoặc mọi quan hệ của repository. Kế hoạch phải có danh sách dữ liệu cần chuyển bằng công cụ, dữ liệu cần xử lý riêng và kiểm thử sau di chuyển.

Bài thuộc chương **Di chuyển** của module **COLLABORATION_BITBUCKET**. Module tập trung vào cộng tác Git, Pull Request, Pipelines và bảo mật Bitbucket. Bài này giúp nhóm lập kế hoạch chuyển từ môi trường tự quản lý sang dịch vụ Cloud, đồng thời chuẩn bị lại workspace, projects, repositories, quyền truy cập, branch policies, Pipelines, webhooks, runners và các tích hợp.

Sau bài học, bạn có thể:

1. Phân biệt mục tiêu và trách nhiệm của mô hình Server/Data Center với Bitbucket Cloud.
2. Chọn phương pháp migration phù hợp: BCMA, repository importer hoặc Git push/API automation.
3. Kiểm tra version tương thích, Git version, license/plan và điều kiện network.
4. Lập inventory cho projects, repositories, users, groups, permissions, pull requests, LFS, submodules, apps và CI.
5. Xác định chính xác dữ liệu nào được BCMA chuyển và dữ liệu nào phải xử lý riêng.
6. Thiết kế workspace Cloud, user identity, group mapping, project structure và repository naming.
7. Chuẩn bị migration trial, pre-migration report, waves và cutover window.
8. Thực hiện các bước kết nối Cloud, chọn users/groups/repositories và theo dõi tiến độ migration.
9. Kiểm chứng Git history, PRs, permissions, LFS, branch rules và tích hợp.
10. Tái tạo Pipelines, runners, secrets, webhooks, merge checks và default reviewers.
11. Lập phương án rollback, lưu giữ hệ thống cũ và xử lý lỗi sau migration.

> **Phạm vi và thời điểm đối chiếu:** Bài tập trung vào di chuyển Bitbucket Server/Data Center sang Bitbucket Cloud, cập nhật theo tài liệu Atlassian kiểm tra ngày **15/12/2026**. BCMA, supported versions, dữ liệu được chuyển và giới hạn repository có thể thay đổi theo bản phát hành. Ví dụ hostname, workspace, project, repository, số lượng và thời gian trong bài là giả định. Trước khi chạy production migration, phải dùng đúng phiên bản BCMA đang được hỗ trợ và đọc pre-migration report của chính kế hoạch đó.

## 2. Hiểu khác biệt giữa Server, Data Center và Cloud

### 2.1. Mô hình vận hành

| Mô hình | Cách vận hành | Trách nhiệm chính |
| --- | --- | --- |
| **Bitbucket Server** | Sản phẩm tự quản lý theo kiến trúc Server cũ. | Tổ chức vận hành máy chủ, database, storage, backup, bảo mật và nâng cấp. |
| **Bitbucket Data Center** | Tổ chức tự vận hành Bitbucket trên hạ tầng riêng hoặc cloud do mình quản lý; có thể triển khai cluster. | Tổ chức quản lý application nodes, database, shared home/Mesh, network, backup/DR, apps và CI integrations. |
| **Bitbucket Cloud** | Dịch vụ SaaS do Atlassian vận hành. | Atlassian vận hành nền tảng; khách hàng quản lý workspace, projects, repositories, users, permissions, Pipelines và cấu hình sử dụng. |

Hỗ trợ cho các sản phẩm Server đã kết thúc ngày **15/02/2024**. Một hệ thống Server cũ vẫn có thể cần di chuyển dữ liệu, nhưng không nên hiểu việc còn migration path là sản phẩm Server vẫn được hỗ trợ.

### 2.2. Những thay đổi về cấu trúc

Trong Bitbucket Data Center, tổ chức thường quản lý projects và repositories trong một instance. Trong Bitbucket Cloud, **workspace** là phạm vi quản trị/cộng tác chính; workspace chứa projects và repositories. Workspace nên được tạo trong Atlassian Administration để liên kết với organization và quản lý users/groups theo chính sách tổ chức.

Một workspace Cloud không phải là một bản sao nguyên trạng của instance Data Center. Tổ chức phải thiết kế lại:

- Workspace ownership, organization membership và domain verification.
- User accounts, groups, SSO, SCIM và access lifecycle.
- Project/repository naming và permission hierarchy.
- Branch permissions, branching model, merge checks và default reviewers.
- Pipelines, deployment environments, runners, variables và secrets.
- Webhooks, Jira integration, Marketplace apps, REST clients và automation.
- Data residency, retention, audit, compliance và subscription.

### 2.3. Cloud không phải lift-and-shift nguyên trạng

Git history và một phần PR history có thể được chuyển bằng BCMA. Nhiều thiết lập vận hành khác phải được cấu hình lại. Ví dụ:

- Git repository và commit history có thể được chuyển.
- PR title, description, status, diff, comments, tasks, authors và reviewers được hỗ trợ theo BCMA.
- Webhooks, merge checks, build statuses, default reviewers và nhiều repository settings không tự động được chuyển.
- Git LFS objects cần migration riêng.
- Marketplace app data và custom integrations cần đánh giá với vendor/owner.
- Cloud dùng cơ chế xác thực khác; App passwords đã kết thúc vòng đời và không dùng cho kết nối mới.

**Nguyên tắc lập kế hoạch:** chuyển dữ liệu và tái tạo hành vi là hai luồng công việc riêng. Mỗi workflow quan trọng cần có owner và bằng chứng kiểm thử trên Cloud.

## 3. Chọn phương pháp migration

### 3.1. Bitbucket Cloud Migration Assistant

BCMA là phương pháp Atlassian khuyến nghị khi di chuyển từ Bitbucket Server/Data Center. Ứng dụng được Atlassian phát triển và cung cấp miễn phí để cài đặt/sử dụng. BCMA có giao diện chọn projects/repositories, chọn users/groups/permissions trong các trường hợp được hỗ trợ, chạy pre-migration checks và theo dõi tiến độ.

Ưu điểm:

- Di chuyển Git repositories và pull request data được hỗ trợ.
- Có thể chọn project/repository thay vì bắt buộc chuyển toàn bộ instance.
- Có pre-migration report để phát hiện lỗi/cảnh báo trước khi chạy.
- Có thể chia thành nhiều wave theo project/repository.
- Có lựa chọn di chuyển users, groups, permissions và branch permissions/branching models tùy loại workspace Cloud.

### 3.2. Repository importer

Repository importer phù hợp khi chỉ cần nhập một repository hoặc số lượng nhỏ. Theo hướng dẫn Atlassian, source Bitbucket Server cần có domain **publicly accessible** để Bitbucket Cloud truy cập. Nếu source nằm sau firewall và không thể được Cloud truy cập, phương pháp này có thể không phù hợp.

Importer tập trung vào repository content. Không giả định nó chuyển users, permissions, PR history, apps, webhooks hoặc cấu hình CI.

### 3.3. Git clone/push hoặc API automation

Có thể tạo repository trống trên Cloud rồi push Git data từ source. Với một repository, ví dụ:

~~~bash
git clone --bare ssh://git@bitbucket.example.internal:7999/PROJ/sample.git
cd sample.git
git push --all https://bitbucket.org/example-workspace/sample.git
git push --tags https://bitbucket.org/example-workspace/sample.git
~~~

Đây là ví dụ chuyển **branch refs, tags và Git objects**. Nếu cần chuyển custom refs, phải inventory và kiểm thử riêng; không mặc định mọi ref nội bộ của source đều được Cloud chấp nhận. Cách này không tự chuyển PR history, users, groups, permissions, branch policies, Marketplace app data, webhooks hoặc build settings. Cần kiểm thử Git LFS riêng.

Với nhiều repositories, có thể dùng Bitbucket Cloud REST API để tạo projects/repositories và tự động hóa thao tác Git. Script cần có retry, rate-limit handling, idempotency, mapping source-to-target và báo cáo lỗi. Không dùng API automation như một cách thay thế BCMA nếu cần bảo toàn PR history mà chưa chứng minh được dữ liệu đó được xử lý.

### 3.4. Ma trận chọn phương pháp

| Nhu cầu | Phương pháp nên đánh giá | Lưu ý |
| --- | --- | --- |
| Chuyển nhiều projects, repositories và PR history | BCMA | Phải kiểm tra version, pre-migration report và giới hạn dữ liệu. |
| Chuyển một repository Git đơn giản | Repository importer hoặc Git push | PR/users/permissions có thể không đi cùng. |
| Chuyển hàng trăm repositories theo mapping riêng | BCMA theo waves; API/Git automation cho phần phù hợp | Có thể cần kết hợp nhiều phương pháp và báo cáo đối soát. |
| Chuyển Git LFS | Quy trình LFS riêng sau/đồng thời theo kế hoạch | BCMA không chuyển LFS objects. |
| Source version chưa được BCMA hỗ trợ | Chờ compatibility chính thức hoặc đánh giá importer/API | Không ép cài app không tương thích. |

Không có phương pháp nào tự động bảo đảm toàn bộ hành vi Data Center được tái tạo trên Cloud. Hãy quyết định theo dữ liệu cần bảo toàn, mức độ downtime chấp nhận được và khả năng kiểm thử.

## 4. BCMA: version, điều kiện và các điểm phải xác minh

### 4.1. Điều kiện nền tảng

Tài liệu BCMA nêu source Bitbucket Server/Data Center cần từ **version 7.0 trở lên** để cài và sử dụng assistant. Marketplace listing yêu cầu Git **2.25+** trên source instance. Đây là điều kiện tối thiểu được tài liệu nêu; version đích của BCMA có thể có compatibility matrix hẹp hơn.

**Compatibility cần kiểm tra theo hai nguồn:**

1. Trang Marketplace/version history của đúng BCMA release.
2. Tài liệu migration hiện hành và pre-migration checks của source instance.

Tại thời điểm kiểm tra **15/12/2026**, version history Marketplace hiển thị BCMA **2.7.11** hỗ trợ Bitbucket Data Center **10.0.0–10.5.2**; listing không thể hiện Data Center 11.0 trong dòng compatibility mới nhất. Vì vậy, nếu source đang chạy Data Center 11.0, không được mặc định BCMA đã tương thích. Hãy kiểm tra Marketplace mới nhất và xác nhận hỗ trợ trước khi cài hoặc nâng cấp source chỉ để migration.

### 4.2. Destination Cloud

Trước khi tạo migration plan:

- Tạo hoặc chọn một Bitbucket Cloud workspace thuộc organization.
- Atlassian khuyến nghị tạo workspace trong **Atlassian Administration** nếu tổ chức dùng Jira/Confluence hoặc cần quản lý users/groups tập trung.
- Dùng workspace team/shared thực sự; workspace cá nhân được tạo tự động cho từng user có chức năng hạn chế. Đổi tên workspace cá nhân không biến nó thành workspace team/shared đầy đủ.
- Chuẩn bị **Standard hoặc Premium** cho migration theo hướng dẫn BCMA hiện hành.
- Kiểm tra số lượng users và chi phí subscription.
- Có quyền quản trị phù hợp ở source và destination.

### 4.3. License và Git version

- BCMA được cung cấp miễn phí để cài đặt/sử dụng.
- Bitbucket Cloud subscription là chi phí riêng; license/maintenance của Server/Data Center không tự chuyển thành license Cloud.
- Source phải đáp ứng Git version yêu cầu của BCMA và supported platforms.
- Không nâng Bitbucket hoặc Git trên production chỉ để “thử” migration. Thực hiện đánh giá compatibility, backup và rehearsal trước.

### 4.4. Network và firewall

Nếu source instance nằm sau firewall/reverse proxy, cần cho phép outbound access tới các domain Atlassian mà BCMA sử dụng. Tài liệu cài đặt yêu cầu cho phép truy cập atlassian.com; các domain/IP ranges cụ thể có thể thay đổi. Dùng tài liệu firewall preparation hiện hành để cấu hình allowlist, không sao chép một danh sách IP cũ vào firewall production.

Kiểm tra:

- Source Bitbucket có thể truy cập các dịch vụ Atlassian cần thiết.
- TLS inspection/proxy không làm hỏng token, callback hoặc HTTPS.
- DNS và certificate chain hợp lệ.
- Outbound traffic được log và có owner.
- Security/privacy team đã duyệt lựa chọn **Allow Atlassian to access migration data** trong quá trình kết nối.

### 4.5. Không chạy nhiều migration đồng thời

Atlassian ghi nhận lỗi có thể xảy ra nếu chạy nhiều migration cùng lúc và khuyến nghị **chỉ chạy một migration tại một thời điểm**. Có thể chuẩn bị nhiều plans hoặc waves, nhưng điều phối thực thi tuần tự, theo dõi xong một migration rồi mới chạy migration tiếp theo.

## 5. Xác định phạm vi dữ liệu: BCMA chuyển gì?

### 5.1. Git repository data

BCMA hỗ trợ Git repository information:

- Commit history.
- Branches.
- Tags.
- Repository content trong giới hạn hỗ trợ.
- Project association theo project name: nếu project cùng tên chưa có trên Cloud, BCMA có thể tạo project; nếu đã có, repositories được thêm vào project đó.

Repository name/slug phải duy nhất trong Bitbucket Cloud workspace. Trong Server/Data Center, có thể tồn tại repositories trùng tên/slug ở các project khác nhau; cần inventory và giải quyết xung đột trước khi migration.

### 5.2. Pull request data

Các trường PR được BCMA hỗ trợ gồm:

- Title và description.
- PR status: open, merged hoặc declined.
- Code diff.
- Comments và tasks.
- Authors và reviewers.

Có một số khác biệt hiển thị sau migration: comments/tasks vốn lồng nhau có thể bị flatten vào phần nội dung PR và sidebar. Nếu không thấy comment, kiểm tra mục outdated comments của PR.

Atlassian khuyến nghị hoàn tất, merge hoặc đóng các PR đang mở trước migration để các PR mới được tạo trực tiếp trên Cloud sau cutover. Nếu tổ chức cần giữ PR đang mở, hãy đưa chúng vào pilot/UAT và xác minh trạng thái, reviewers, comments, tasks, diff và branch references.

### 5.3. Users, groups và permissions

BCMA cho phép chọn users cần chuyển, ví dụ:

- Tất cả users.
- Users có read access hoặc xuất hiện trong PR trên repositories được chọn.
- Users đã tham gia PR trong repositories được chọn.

Với workspace được quản lý trong **Atlassian Administration**, BCMA hiện có các lựa chọn:

- Migrate groups: tất cả groups, groups liên quan đến users/permissions đã chọn hoặc không migrate groups.
- Migrate permissions: chuyển permissions của users/groups đã chọn hoặc không chuyển permissions.
- Migrate branch permissions và branching models hoặc bỏ qua.

Các lựa chọn này phụ thuộc destination workspace được quản lý trong Atlassian Administration. Inactive users có thể được tạo trên Cloud nhưng permissions/branching model liên quan đến họ không được chuyển. Users có email không hợp lệ có thể được chuyển thành inactive users.

**Không mặc định mọi quyền được bảo toàn.** Đọc pre-migration report, kiểm tra user/group mapping và đối chiếu permission matrix sau migration. Nếu dùng workspace không thuộc organization/Atlassian Administration, một số lựa chọn migrate groups/permissions không khả dụng.

### 5.4. Giới hạn và dữ liệu không tự chuyển

| Dữ liệu/tính năng | Trạng thái theo tài liệu BCMA hiện hành | Việc cần làm |
| --- | --- | --- |
| Git branches/tags/commits | Được chuyển trong giới hạn hỗ trợ | Đối chiếu refs và commit SHA. |
| PR title/description/status/diff/comments/tasks/authors/reviewers | Được hỗ trợ | Kiểm tra PR sample, comment/task display và outdated comments. |
| Users | Có thể chọn users để chuyển | Kiểm tra email, account identity, inactive users và billing. |
| Groups/permissions | Có lựa chọn cho workspace Atlassian-administered | Kiểm tra group collision và permission escalation. |
| Branch permissions/branching models | Có lựa chọn cho workspace Atlassian-administered | Đối chiếu từng rule và kiểm thử Cloud behavior. |
| Fork relationships | Không bảo toàn quan hệ fork; repository có thể thành repo độc lập | Merge/close PR từ fork trước; lập mapping quan hệ fork. |
| Git LFS objects | Không chuyển bằng BCMA | Dùng Git LFS migration riêng. |
| Git submodule URL mapping | Không tự cập nhật file cấu hình trong code | Sửa URL trong .gitmodules và xác minh submodule access. |
| PR attachments | Không chuyển | Lưu trữ/di chuyển riêng nếu cần giữ bằng chứng. |
| PR activity feed | Không chuyển | Lưu trữ riêng nếu yêu cầu audit cần thiết. |
| Repositories trùng tên/slug | Không hỗ trợ các xung đột này | Chuẩn hóa tên/slug trước migration. |
| Repositories vượt giới hạn kích thước | Trang dữ liệu hiện hành nêu repo lớn hơn **10 GB** không được chuyển | Giảm kích thước, chia repo hoặc dùng phương án riêng đã kiểm thử. |
| Personal repositories | Không được chuyển trực tiếp | Chuyển vào project thông thường trước. |
| Default reviewers | Không chuyển | Cấu hình lại trên Cloud. |
| Webhooks | Không chuyển | Tạo lại và kiểm thử receiver/signature. |
| Merge checks | Không chuyển | Cấu hình lại theo policy. |
| Build statuses | Không chuyển | Kết nối lại CI và status reporting. |
| Repository settings | Không chuyển đầy đủ | Rebuild cấu hình theo inventory. |
| Project settings | Không chuyển | Cấu hình lại thủ công. |
| Marketplace apps/app data | Không chuyển bởi BCMA | Tìm Cloud equivalent và làm việc với vendor. |
| Passwords, SSH keys, source credentials/tokens và nhiều profile settings | Không chuyển | Thiết lập identity/authentication trên Cloud. |
| Permissions của inactive users | Không chuyển cùng user inactive | Rà soát quyền và owner trước cutover. |
| Wiki/Issue Tracker của workspace Atlassian-administered | Không được hỗ trợ như tính năng trong Cloud workspace; có thể bị disable | Export wiki riêng; export issues hoặc chuyển sang Jira. |

**Lưu ý về giới hạn kích thước:** một số trang tổng quan cũ của Atlassian vẫn hiển thị giới hạn 4 GB và mô tả quyền chưa được migrate. Trang chi tiết “What gets migrated” hiện hành ghi nhận giới hạn 10 GB và các tùy chọn migrate groups/permissions/branch permissions cho workspace Atlassian-administered. Vì tài liệu có thể cập nhật lệch thời điểm, hãy dùng pre-migration report của BCMA version thực tế làm nguồn quyết định cho từng repository.

### 5.5. Marketplace apps và custom integrations

BCMA không chuyển Marketplace app data. Trước migration:

1. Lập danh sách apps, version, vendor, license, data model và workflow sử dụng.
2. Tìm Cloud equivalent trong Atlassian Marketplace.
3. Xác minh tính năng Cloud có tương đương hay cần thay thế.
4. Hỏi vendor về export/import dữ liệu app, nếu app có lưu data.
5. Kiểm tra custom plugins, REST clients, webhook receivers, scripts và bot accounts.
6. Quyết định migrate, thay thế, viết lại hoặc retire từng integration.

Không cài bản Cloud app chỉ vì tên giống Server/Data Center app. Kiểm tra permissions, data access, subscription và behavior trên sandbox.

## 6. Kiểm kê source trước khi lập migration plan

### 6.1. Inventory projects và repositories

Tạo inventory có tối thiểu:

| Trường | Nội dung cần thu thập |
| --- | --- |
| Project key/name | Project key, tên hiển thị, owner, business unit. |
| Repository | Name, slug, project, owner, visibility. |
| Git size | Bare repository size, growth, branch/tag count, commit count. |
| Large files | Git LFS usage, large binaries, generated artifacts. |
| Relationships | Forks, submodules, shared dependencies, monorepo links. |
| Collaboration | Open PRs, reviewers, comments, default reviewers, branch model. |
| Access | Users, groups, global/project/repository permissions, branch permissions. |
| Integrations | Webhooks, Jira links, CI, build statuses, scanners, artifact systems. |
| Apps | Marketplace/custom apps, app data, licenses and vendors. |
| Criticality | Business impact, data classification, RTO/RPO and release schedule. |
| Target | Cloud workspace, project, repository slug and migration wave. |

### 6.2. Phát hiện xung đột tên

Bitbucket Server/Data Center có thể có nhiều repositories trùng tên hoặc slug trong các project khác nhau. Bitbucket Cloud yêu cầu tên/slug repository duy nhất trong workspace. Chuẩn hóa mapping trước:

~~~text
Source project: PAY
Source repository: api
Target workspace: acme-engineering
Target project: PAYMENTS
Target repository slug: payments-api

Source project: MOBILE
Source repository: api
Target workspace: acme-engineering
Target project: MOBILE
Target repository slug: mobile-api
~~~

Kiểm tra cả repositories đã tồn tại trong Cloud workspace. BCMA bổ sung dữ liệu vào workspace mà không ghi đè dữ liệu hiện có; điều đó không có nghĩa có thể nhập hai repositories cùng slug hoặc bỏ qua xung đột.

### 6.3. Kiểm kê user/group

- Loại bỏ accounts không còn hoạt động hoặc không cần quyền.
- Kiểm tra email hợp lệ và duy nhất cho user migration.
- Xác định managed accounts và domain verification/claim.
- So sánh groups giữa Bitbucket và Atlassian organization.
- Phát hiện duplicate group names.
- Xác định groups được provision bởi IdP/SCIM.
- Đối chiếu global/project/repository permissions và branch permissions.
- Xác định user/group owner sau migration.

**Cẩn trọng với group trùng tên:** Atlassian Cloud quản lý users/groups tập trung. Nếu group cùng tên đã tồn tại trên Cloud, thành viên từ source có thể được thêm vào group Cloud đó. Điều này có thể làm user nhận thêm quyền hoặc quyền truy cập sản phẩm ngoài dự kiến. Chuẩn hóa tên group và membership trước migration; không xử lý xung đột sau khi đã cấp quyền production.

### 6.4. Kiểm kê PR và nhánh

- Liệt kê open PR, draft PR, PR từ fork, PR chờ approval và PR phụ thuộc branch sẽ bị xóa.
- Xác định PR cần merge/close trước cutover.
- Xác định PR nào cần giữ history trên Cloud.
- Lưu default reviewers, reviewer groups, branch restrictions và branching model.
- Ghi lại merge checks, required approvals, successful builds và task completion rules.
- Kiểm tra commit status/build status do CI ngoài gửi.

### 6.5. Kiểm kê LFS, submodules và wiki

- Lập danh sách repositories bật Git LFS, dung lượng object và LFS endpoint.
- Xác định submodules và URL hiện tại trong .gitmodules.
- Xác định wiki repositories; wiki có thể là một Git repository riêng.
- Kiểm tra Issue Tracker cũ nếu đang dùng.
- Phân loại pull request attachments/activity feed cần lưu vì lý do audit.

## 7. Thiết kế Cloud destination

### 7.1. Organization và workspace

1. Tạo hoặc chọn Atlassian organization.
2. Thêm Bitbucket Cloud vào organization nếu cần quản trị tập trung.
3. Xác minh email domains và quy trình claim managed accounts theo chính sách.
4. Tạo workspace team/shared trong Atlassian Administration.
5. Chọn Standard hoặc Premium phù hợp với migration và các tính năng cần dùng.
6. Chỉ định organization admin, workspace admin và security owner.
7. Chuẩn bị trial/sandbox để rehearsal.

Không dùng personal workspace tự động tạo cho một user làm destination team workspace. Đổi tên personal workspace không biến nó thành workspace shared đầy đủ.

### 7.2. Project và repository structure

Thiết kế trước:

- Workspace boundaries theo business unit/security boundary.
- Project naming và project owners.
- Repository names/slugs duy nhất.
- Quy ước repository visibility và access.
- Quy trình tạo project/repository mới sau cutover.
- Mapping source project → Cloud project → Cloud repository.

Nếu project cùng tên đã có trên Cloud, BCMA có thể đưa repositories vào project hiện có. Kiểm tra project đó có đúng owner, visibility và policy trước khi chạy migration.

### 7.3. Identity, SSO và SCIM

Bitbucket Cloud dùng Atlassian accounts và quản lý users/groups tập trung ở organization. Lập kế hoạch:

- Xác minh domain và claim managed accounts theo yêu cầu.
- Chọn IdP cho SAML SSO nếu organization cần.
- Cấu hình Atlassian Guard theo plan/policy.
- Cấu hình SCIM provisioning và group mapping nếu dùng.
- Kiểm tra email trùng/không hợp lệ và group name collision.
- Chuẩn bị break-glass admin account theo chính sách.
- Đảm bảo users biết quy trình đăng nhập Cloud mới.

SSO cho giao diện web không đồng nghĩa Git credentials được kế thừa từ SSO. Người dùng cần cấu hình SSH keys hoặc phương thức token/API authentication được Bitbucket Cloud hỗ trợ.

### 7.4. Security, compliance và data residency

Trước khi quyết định Cloud, security/procurement/legal cần xem:

- Data residency và vùng lưu trữ được phép.
- Data classification, privacy, retention và deletion.
- Atlassian Trust Center, security controls và compliance requirements.
- External sharing, workspace visibility và invitation policy.
- Audit logging, incident response và access review.
- Secret management, token scope/expiry và key rotation.
- Quy định đối với source code, credentials, customer data và regulated workloads.

Không đưa source nhạy cảm vào trial workspace nếu chưa có phê duyệt dữ liệu và quyền truy cập.

### 7.5. Subscription và tổng chi phí

Bitbucket Cloud tính phí theo subscription/user plan. License Server/Data Center hiện tại không tự chuyển thành subscription Cloud. Dự toán:

- Standard/Premium plan và số users active.
- Marketplace Cloud apps và license riêng.
- Atlassian Guard/SSO/SCIM nếu cần.
- Runner/build minutes, storage và artifact services theo mô hình sử dụng.
- CI migration, network egress và engineering effort.
- Support/partner và giai đoạn vận hành song song.

Đừng so sánh chỉ bằng chi phí máy chủ đã loại bỏ; tính cả chi phí SaaS, app subscriptions, identity/security và thay đổi quy trình.

## 8. Lập migration strategy và waves

### 8.1. Chọn chiến lược

| Chiến lược | Mô tả | Phù hợp khi |
| --- | --- | --- |
| **Big bang** | Chuyển toàn bộ scope trong một cutover window. | Instance nhỏ, dependencies ít, downtime được chấp nhận. |
| **Phased by project** | Chuyển từng nhóm projects/repositories theo waves. | Nhiều team, cần giảm rủi ro và học từ pilot. |
| **Hybrid/temporary coexistence** | Một số teams dùng Cloud, một số vẫn dùng DC trong thời gian chuyển đổi. | Cần migration dài hạn, có ranh giới owner và tránh dual-write. |
| **Manual/API migration** | Dùng importer, Git push và API automation cho scope đặc biệt. | BCMA không tương thích hoặc cần xử lý ngoại lệ đã kiểm thử. |

BCMA hỗ trợ chia migration thành các plans/waves. Tuy nhiên, không chạy đồng thời nhiều migration plans; chỉ chạy một migration tại một thời điểm để tránh lỗi đã được Atlassian ghi nhận.

~~~mermaid
flowchart LR
    A["Assess source<br/>Inventory and data coverage"] --> B["Design Cloud<br/>Organization and workspace"]
    B --> C["Pilot migration<br/>Pre-migration report"]
    C --> D{"Pilot passes?"}
    D -->|No| E["Remediate and repeat pilot"]
    E --> C
    D -->|Yes| F["Prepare source<br/>Backup and freeze plan"]
    F --> G["Run one migration wave"]
    G --> H["Validate Git, PRs,<br/>permissions and integrations"]
    H --> I{"Go / no-go"}
    I -->|No-go| J["Hold Cloud access<br/>Reconcile or rollback"]
    I -->|Go| K["Cut over users<br/>Stabilize and retain source"]
~~~

### 8.2. Thứ tự waves

Một thứ tự mẫu:

1. **Pilot:** project nhỏ, ít tích hợp, ít rủi ro.
2. **Standard engineering:** repositories phổ thông, branch policies rõ ràng.
3. **CI-intensive:** repositories có Jenkins/Bamboo, runners, webhooks và build statuses.
4. **Large/LFS:** repositories lớn, LFS, submodules hoặc nhiều dependencies.
5. **Critical/security-sensitive:** repositories có yêu cầu compliance, quyền phức tạp hoặc release windows riêng.

Đừng để project có dependency cross-repository bị chia wave tùy tiện. Lập dependency graph và chuyển các repositories liên quan cùng wave hoặc có kế hoạch compatibility rõ ràng.

### 8.3. RACI và ownership

| Vai trò | Trách nhiệm |
| --- | --- |
| Migration lead | Scope, timeline, decisions, go/no-go và cutover coordination. |
| Bitbucket DC admin | Source inventory, BCMA, source preparation, backup và freeze. |
| Atlassian organization admin | Organization, workspace, user management, SSO/SCIM và Cloud plan. |
| Workspace/project admins | Projects, repositories, groups, permissions và Cloud policies. |
| Security/IAM | Data approval, domain, identity, token, group collision và access review. |
| CI/CD owner | Pipelines, runners, variables, webhooks, build status và deployment workflows. |
| Repository owner | PR review, branch policy, CODEOWNERS/reviewers, smoke tests và sign-off. |
| Network/Operations | Firewall, proxy, DNS, source availability, monitoring và incident response. |
| Vendor/Partner | Marketplace app export/import, compatibility và migration assistance. |
| Service desk/Comms | User communications, training, FAQs và incident intake. |

Mỗi project/repository cần một owner chịu trách nhiệm ký xác nhận sau migration.

## 9. Pilot và pre-migration rehearsal

### 9.1. Vì sao phải chạy thử?

Atlassian khuyến nghị trial migration trên testing/staging site. Pilot giúp:

- Xác nhận source version/BCMA compatibility.
- Phát hiện duplicate repository slugs, invalid users và permission conflicts.
- Đo thời gian migration thực tế.
- Kiểm tra PR history, comments/tasks và branch behavior.
- Kiểm tra LFS/submodules/apps/webhooks/CI.
- Xây timeline production có buffer troubleshooting.
- Chuẩn bị user communications và training.

### 9.2. Chọn pilot representative

Chọn một project có đủ đặc trưng của hệ thống thật:

- Một repository nhỏ và một repository trung bình.
- Một vài open/merged/declined PR.
- Branch restrictions và merge checks.
- Users/groups với quyền khác nhau.
- Webhook và CI integration.
- Git LFS hoặc submodule nếu production có sử dụng.

Không dùng duy nhất một repository trống làm bằng chứng migration đã sẵn sàng.

### 9.3. Dùng pre-migration report

Trong BCMA, phần **Review and Migrate** cung cấp pre-migration report; với saved plan, có thể xem lỗi/cảnh báo trong View Details. Đọc report trước khi chạy:

1. Kiểm tra repository nào được chọn.
2. Kiểm tra users/groups/permissions có được chọn đúng.
3. Xem lỗi version, duplicate name/slug, kích thước hoặc data mapping.
4. Xem cảnh báo về PR, forks, personal repositories, LFS và project settings.
5. Ghi remediation owner và trạng thái xử lý.
6. Không chạy production migration khi còn lỗi blocker chưa được xử lý.

BCMA thêm dữ liệu vào workspace Cloud mà không ghi đè dữ liệu hiện có. Điều này không thay thế việc kiểm tra xung đột tên, mapping project hoặc repository đã được tạo trước đó.

## 10. Chuẩn bị source Bitbucket

### 10.1. Dọn dẹp repositories

- Xóa hoặc archive repositories không còn dùng theo retention policy.
- Chuẩn hóa repository names/slugs để duy nhất.
- Di chuyển personal repositories vào projects thông thường.
- Đánh giá repositories vượt 10 GB theo giới hạn hiện hành.
- Xác định repositories có Git LFS.
- Kiểm tra fork relationships và PR từ forks.
- Xác định repositories chứa submodules và sửa URL mapping sau migration.
- Lập danh sách repositories cần giữ lại để archive riêng.

### 10.2. Dọn dẹp users và groups

- Loại bỏ user không còn hoạt động hoặc không cần di chuyển.
- Kiểm tra email address hợp lệ.
- Xác minh user nào cần được migrated theo repository access/PR involvement.
- Chuẩn hóa groups và xử lý duplicate names.
- Kiểm tra nested groups/IdP-managed groups.
- Đối chiếu quyền global, project, repository và branch.
- Ghi lại inactive users có quyền để quyết định owner thay thế.

### 10.3. Xử lý PR đang mở

Atlassian khuyến nghị hoàn tất/merge hoặc đóng open PR trước migration. Việc này giúp các PR mới được tạo trực tiếp trên Cloud sau cutover và giảm khác biệt trong review workflow.

Nếu không thể đóng tất cả PR:

- Xác định PR cần được chuyển cùng history.
- Đóng hoặc merge PR từ fork nếu quan hệ fork sẽ bị mất.
- Kiểm tra source/target branches còn tồn tại.
- Kiểm tra reviewer identities và comment/task mapping trong pilot.
- Thông báo cho reviewers về khả năng comment/task hiển thị khác.

### 10.4. Chuẩn bị source cho BCMA

1. Kiểm tra source version và BCMA compatibility.
2. Kiểm tra Git version đáp ứng yêu cầu của BCMA.
3. Backup source database, repositories, shared home/Mesh data và cấu hình cần thiết.
4. Kiểm tra health của Bitbucket, database, storage và reverse proxy.
5. Cho phép outbound network tới các domain Atlassian cần thiết.
6. Cài đúng BCMA version được hỗ trợ.
7. Chạy pre-migration checks trên pilot.
8. Không thay đổi cấu hình source trong lúc migration đang chạy.

### 10.5. Backup và bảo toàn nguồn

Trước mọi production wave:

- Backup database và Git repositories nhất quán.
- Backup Git LFS objects và app data cần xử lý riêng.
- Lưu cấu hình webhooks, branch permissions, merge checks, reviewers và integrations.
- Export/inventory user/group/permission mappings.
- Lưu app versions, app vendor contacts và migration instructions.
- Thử restore backup nếu có thể.

Giữ source Server/Data Center ở trạng thái có thể truy cập theo chính sách trong thời gian validation. Không decommission ngay sau khi BCMA báo migration complete.

## 11. Chuẩn bị destination và chạy BCMA

### 11.1. Kết nối Cloud

Quy trình giao diện có thể thay đổi theo BCMA version, nhưng luồng chính gồm:

1. Mở BCMA trong Bitbucket Server/Data Center.
2. Chọn **Manage your migration** và **Create a new migration**.
3. Đặt tên migration plan.
4. Chọn workspace Cloud đã tạo hoặc bắt đầu Cloud migration trial.
5. Chọn **Connect to cloud**.
6. Nhập source Bitbucket Base URL.
7. Chọn workspace destination.
8. Đọc và phê duyệt lựa chọn **Allow Atlassian to access migration data** theo security/privacy approval.
9. Xác nhận kết nối.

Base URL của source được lấy từ Administration → System → Server settings. Không dùng một hostname nội bộ mà migration assistant hoặc Cloud service không thể truy cập.

### 11.2. Chọn projects và repositories

1. Tìm project/repository theo inventory.
2. Chọn repositories của wave hiện tại.
3. Xác minh project đích.
4. Kiểm tra repositories cùng tên đã tồn tại trên Cloud.
5. Thêm scope vào migration plan.
6. Kiểm tra pre-migration report.
7. Chỉ chạy migration khi report được review và remediation đã được ký nhận.

### 11.3. Chọn users

Chọn user scope theo nhu cầu:

- Tất cả users.
- Users có access hoặc tham gia PR trong repositories đã chọn.
- Users tham gia PR trong repositories đã chọn.

Users có email không hợp lệ có thể được migrate thành inactive users. Inactive users không giữ permissions/branching models như active users. Vì vậy, cần kiểm tra email và account mapping trước migration.

### 11.4. Chọn groups và permissions

Các tùy chọn groups/permissions chỉ áp dụng với workspace được quản lý trong Atlassian Administration. Trước khi chọn:

- Nếu groups đang được đồng bộ từ IdP/SCIM, quyết định source of truth là IdP hay BCMA.
- Nếu group name đã tồn tại trên Cloud, user memberships có thể được hợp nhất vào group hiện tại.
- Nếu không migrate groups nhưng chọn migrate permissions, BCMA có thể ánh xạ permission tới groups cùng tên đã tồn tại trên Cloud.
- Kiểm tra quyền trước và sau migration để tránh privilege escalation.

Đặc biệt, nếu group có cùng tên nhưng membership khác nhau ở các Atlassian products, người dùng có thể nhận thêm product access sau khi group được hợp nhất. Hãy xử lý group name collision trước khi chạy migration.

### 11.5. Chọn branch permissions và branching models

Nếu destination và BCMA version hỗ trợ, chọn migrate branch permissions/branching models. Sau migration:

- Đối chiếu từng branch restriction.
- Kiểm tra users/groups được tham chiếu có tồn tại và đúng membership.
- Kiểm tra inactive users không còn gắn với quyền cũ.
- Test protected branches, merge policies và reviewer workflows.
- Cấu hình lại các merge checks không thuộc phạm vi migration.

Không coi việc checkbox migration thành công là bằng chứng policy hoạt động giống source. Phải test bằng user có quyền khác nhau.

### 11.6. Chạy và theo dõi

1. Chỉ chạy **một migration tại một thời điểm**.
2. Theo dõi progress và error/warning details.
3. Ghi lại project/repository đã thành công, thất bại hoặc hoàn tất có lỗi.
4. Không chạy lại một plan mà không kiểm tra trạng thái dữ liệu đích.
5. Nếu migration thất bại, dùng lỗi cụ thể để remediation và tạo plan/retry theo hướng dẫn.
6. Nếu cần chạy lại, xử lý repositories đã migrate dở dang theo hướng dẫn Atlassian; không tự xóa dữ liệu Cloud khi chưa xác định ảnh hưởng.

Migration có thể kết thúc với trạng thái hoàn tất nhưng vẫn có errors. Luôn vào Cloud workspace để kiểm tra phần đã được chuyển và xem error report.

## 12. Di chuyển Git LFS và submodules

### 12.1. Git LFS không đi cùng BCMA

BCMA chuyển Git repository content nhưng không chuyển LFS objects. Nếu chỉ chuyển Git refs mà không chuyển LFS objects, clone có thể thành công nhưng checkout file LFS sẽ thất bại hoặc chỉ có pointer file.

Lập kế hoạch LFS riêng:

1. Inventory repositories bật LFS và dung lượng objects.
2. Tạo/kiểm tra repository Cloud đích đã bật LFS.
3. Dùng Git LFS client tương thích.
4. Clone mirror từ source.
5. Fetch toàn bộ LFS objects.
6. Trỏ LFS URL tới repository Cloud.
7. Push toàn bộ LFS objects.
8. Clone thử từ một thư mục mới và xác minh file thực tế.

### 12.2. Ví dụ chuyển LFS sau khi repository đã được tạo trên Cloud

~~~bash
# Clone mirror từ source Bitbucket Server/Data Center
git clone --mirror ssh://git@bitbucket.example.internal:7999/PROJ/assets.git
cd assets.git

# Khởi tạo Git LFS trong local mirror và tải mọi LFS object từ source
git lfs install --local
git lfs fetch --all
git lfs env

# Trỏ LFS endpoint tới repository Cloud đích
git config lfs.url https://bitbucket.org/example-workspace/assets.git/info/lfs

# Gửi toàn bộ LFS objects lên Cloud
git lfs push --all https://bitbucket.org/example-workspace/assets.git
~~~

Ví dụ chỉ minh họa Git LFS transfer; thay URL bằng URL thật của source/destination. BCMA đã chuyển Git refs/PR data, vì vậy không push lại refs bằng lệnh mirror trừ khi có kế hoạch riêng để tránh ghi đè hoặc tạo khác biệt ngoài dự kiến. Bảo vệ token/credential, không đưa token vào command history hoặc URL được lưu trong logs.

### 12.3. Xác minh LFS

- Xác nhận LFS object count và dung lượng đã chuyển.
- Clone repository Cloud vào một thư mục mới.
- Checkout branch có chứa file LFS.
- Kiểm tra nội dung file thực, không chỉ pointer.
- Kiểm tra CI agents có thể tải LFS qua credential phù hợp.
- Lưu báo cáo repository/LFS object đã kiểm tra.

### 12.4. Submodules

File .gitmodules chứa URL submodule. BCMA không tự sửa các URL này. Sau migration:

1. Tìm toàn bộ .gitmodules trong source.
2. Map từng source repository sang Cloud workspace/repository.
3. Cập nhật URL submodule trong branch cần thiết.
4. Commit thay đổi mapping.
5. Test clone --recurse-submodules bằng user/CI identity.
6. Xác nhận token/SSH key có quyền đọc tất cả submodules.

## 13. Cutover: chuyển quyền ghi và người dùng sang Cloud

### 13.1. Xác định cutover window

Chọn thời gian ít hoạt động, có owner từ mọi team và đủ buffer cho troubleshooting. Lịch cần tính:

- Thời gian freeze writes.
- Thời gian BCMA chạy.
- LFS transfer.
- Recreate webhooks/apps/branch policies.
- CI/Pipelines validation.
- User acceptance testing.
- Go/no-go decision.
- User communications và support coverage.

### 13.2. Freeze source

Ngay trước production migration:

1. Thông báo freeze window và thời điểm kết thúc.
2. Yêu cầu developer không push, tạo branch hoặc cập nhật PR trên source.
3. Dừng/pausing CI jobs có thể push tags, commits hoặc build statuses.
4. Chốt danh sách PR được merge/close và PR được giữ lại.
5. Chốt repository scope cuối.
6. Backup và ghi source baseline: repo count, refs, commit SHAs, PR counts.
7. Khóa write access trên source theo runbook nếu phù hợp.

Không cho source và Cloud cùng nhận writes sau cutover mà không có cơ chế đồng bộ được thiết kế. Hai nơi không tự giữ trạng thái nhất quán.

### 13.3. Chạy production migration

- Chạy BCMA theo plan đã rehearsal.
- Chỉ một migration chạy tại một thời điểm.
- Theo dõi errors/warnings.
- Chạy LFS transfer và các bước ngoài BCMA theo wave plan.
- Ghi kết quả và đối chiếu baseline.
- Không mở Cloud cho toàn bộ developers trước khi validation và go/no-go hoàn tất.

### 13.4. Go/no-go

Go khi:

- Git repositories/branches/tags/commits trong scope đã được xác minh.
- PR history quan trọng đã được kiểm tra.
- User/group/permissions đúng theo policy.
- Branch restrictions và merge checks đã được test.
- LFS/submodules hoạt động.
- CI/Pipelines, webhooks, runners và secrets đã được tái tạo.
- Security owner và repository owners ký xác nhận.
- Service desk/communication sẵn sàng.

No-go khi có lỗi ảnh hưởng source integrity, permission, security, release pipeline hoặc repository quan trọng. Quay lại source theo runbook và giữ Cloud ở trạng thái hạn chế truy cập cho tới khi xử lý xong.

## 14. Tái tạo workflow trên Bitbucket Cloud

### 14.1. Branch permissions và branching model

Kiểm tra:

- Main/default branch đúng.
- Branch naming convention.
- Branch restrictions và merge access.
- Branching model (feature, bugfix, release, hotfix).
- User/group mapping và inactive users.
- Protected branches và direct push policy.

Test bằng account developer, reviewer, release manager và admin. Không chỉ test bằng workspace admin vì admin có thể vượt qua các hạn chế mà user thông thường phải tuân thủ.

### 14.2. Pull request và default reviewers

- Xác nhận PR status, title, description, diff, comments và tasks.
- Kiểm tra author/reviewer mapping sang Atlassian accounts.
- Tạo lại default reviewers.
- Xác minh reviewer groups và ownership rules.
- Kiểm tra PR từ fork đã được xử lý trước migration.
- Hướng dẫn team về thay đổi giao diện/comment/task nếu nội dung cũ được flatten.

### 14.3. Merge checks

BCMA không chuyển merge checks. Recreate:

- Minimum approvals.
- Required successful builds.
- Required tasks completed.
- Branch restrictions và merge access.
- Merge strategy/merge policy theo khả năng Cloud.
- Quy tắc review/security scanning bắt buộc.

Thử cả tình huống pass và fail. Một PR thiếu approval hoặc build status phải bị chặn đúng như policy đã duyệt.

### 14.4. Webhooks và integrations

BCMA không chuyển webhooks. Lập bảng:

| Trường | Nội dung |
| --- | --- |
| Source repository/project | Nơi webhook cũ được đăng ký. |
| Event types | Push, PR, repository, build hoặc event khác. |
| Receiver URL | Endpoint nhận event. |
| Authentication | Secret/signature hoặc cơ chế xác thực. |
| Owner | Team quản lý receiver. |
| Retry/idempotency | Cách xử lý duplicate hoặc delivery failure. |
| Validation | Test event và expected response. |

Tạo lại webhook trên Cloud, rotate secrets khi cần và test receiver. Không sao chép URL/secret cũ mà chưa xác nhận endpoint và quyền truy cập.

### 14.5. Bitbucket Pipelines, runners và CI

Nếu source là Bitbucket Data Center, CI thường được tích hợp qua Bamboo, Jenkins hoặc hệ thống ngoài. Khi chuyển sang Cloud, có thể dùng Bitbucket Pipelines hoặc tiếp tục CI ngoài nếu phù hợp.

Phân biệt:

- File .bitbucket-pipelines.yml nằm trong Git repository; nếu nằm trong branch được chuyển, nội dung file sẽ đi cùng Git history.
- Pipeline configuration, secured variables, deployment environments, deployment permissions, runner registrations và credentials cần cấu hình lại trên Cloud.
- Self-hosted runners là hạ tầng/agent riêng; không tự di chuyển cùng Git repository.
- Build statuses và webhook integrations không được BCMA tự tái tạo.
- Artifact registries, deployment targets và secret stores phải được kết nối lại.

Checklist cho Pipelines:

1. Review .bitbucket-pipelines.yml theo runtime/image mới.
2. Tạo repository/workspace/deployment variables cần thiết.
3. Chuyển secrets qua secret manager và cấu hình Cloud variables; không commit secrets vào YAML.
4. Tạo deployment environments và permission gates.
5. Cài/configure self-hosted runners nếu cần.
6. Kiểm tra network access tới artifact registry, package registry và deployment target.
7. Chạy pipeline trên branch pilot.
8. Xác nhận build status được liên kết với đúng commit/PR.
9. Test rollback/deploy approval.

### 14.6. Authentication và credentials

Bitbucket Cloud đã loại bỏ App passwords: không thể tạo App passwords mới từ **09/09/2025** và App passwords hiện hữu bị vô hiệu hóa từ **28/07/2026**. Do đó, không dùng App passwords trong migration runbook hoặc cấu hình automation mới.

Chọn phương thức hiện được hỗ trợ:

- SSH keys cho Git operations tương tác của developer.
- Scoped API tokens cho các tác vụ cần user-based API authentication.
- Repository/project/workspace access tokens cho automation/CI theo đúng scope và quyền cần thiết.
- OAuth cho ứng dụng/integration cần user authorization flow.

Access tokens nên có scope tối thiểu, expiry phù hợp, owner rõ ràng, secret storage an toàn và quy trình rotate/revoke. Workspace access tokens là tính năng Premium; kiểm tra plan trước khi thiết kế phụ thuộc.

Các SSH keys, app passwords và nhiều user profile settings của source không được BCMA chuyển. Người dùng phải thiết lập SSH keys/credentials Cloud mới theo hướng dẫn tổ chức.

### 14.7. Jira và công cụ khác

Sau migration:

- Kết nối Bitbucket Cloud workspace với Jira Cloud hoặc Jira Data Center theo mô hình tổ chức.
- Kiểm tra commit/branch/PR/build/deploy links.
- Cài lại Cloud Marketplace apps đã được chọn.
- Cập nhật IDE, Sourcetree, scripts, bots và REST clients.
- Thay source URLs trong CI/CD, documentation, runbooks và developer templates.
- Cập nhật status dashboards, alerts và service catalog.

## 15. Kiểm chứng sau migration

### 15.1. Git data validation

Đối với mỗi repository quan trọng:

- Repository tồn tại trong đúng workspace/project.
- Default branch đúng.
- Branches/tags có đủ.
- Commit SHA tại các điểm kiểm tra khớp source.
- Git clone/fetch hoạt động với user phù hợp.
- Submodules và LFS files tải được.
- Repository visibility và access đúng.

Ví dụ kiểm tra refs:

~~~bash
git ls-remote --heads https://bitbucket.org/example-workspace/sample.git
git ls-remote --tags https://bitbucket.org/example-workspace/sample.git
~~~

So sánh với baseline đã lưu từ source; chú ý branch/tag có thể được cập nhật trước freeze.

### 15.2. PR validation

Chọn mẫu PR:

- Open, merged và declined.
- PR có nhiều comments/tasks.
- PR có nhiều reviewers.
- PR có diff lớn hoặc branch đã bị xóa.
- PR có comment/outdated comment.

Kiểm tra status, diff, author, reviewers, comments, tasks và links. Ghi rõ những phần BCMA không chuyển như attachments và activity feed.

### 15.3. Permission validation

Tạo ma trận test:

| Persona | Đọc repo | Push branch | Tạo PR | Approve | Merge protected branch |
| --- | --- | --- | --- | --- | --- |
| Developer | Theo project | Theo policy | Có | Theo policy | Không nếu thiếu điều kiện |
| Reviewer | Theo project | Theo policy | Có thể | Có | Theo merge checks |
| Release manager | Theo project | Theo policy | Có | Có | Theo release policy |
| Read-only user | Có | Không | Theo policy | Không | Không |
| Workspace admin | Theo admin role | Theo quyền admin | Có | Theo policy | Theo admin/policy |

Đây là bảng mẫu; điền quyền thật của tổ chức. Test cả negative cases để phát hiện permission escalation.

### 15.4. CI/Pipelines validation

- Pipeline trigger đúng branch/PR.
- Build status gắn đúng commit.
- Runner được assign đúng labels/capacity.
- Secrets không xuất hiện trong logs.
- Deployment environment có approval gate.
- Artifact được publish đúng registry.
- Webhook event tới receiver và retry/idempotency hoạt động.
- Jira/build/deploy links hiển thị đúng.

### 15.5. Performance và user acceptance

Theo dõi:

- Clone/fetch/push latency.
- Pipeline queue/build duration.
- API error rate và webhook delivery.
- Repository storage/LFS usage.
- User login/SSO and permission errors.
- PR review/merge workflow.

Cho mỗi team chạy UAT với task thật: clone, branch, commit, push, PR, review, build, merge và release trong Cloud.

## 16. Rollback, coexistence và giữ source cũ

### 16.1. Rollback trước cutover

Nếu pilot hoặc production migration chưa được go-live:

1. Dừng wave tiếp theo.
2. Giữ source làm authoritative system.
3. Thu thập migration errors và logs.
4. Remediate pre-migration issues.
5. Làm lại pilot hoặc chọn phương pháp thay thế.
6. Không xóa destination data nếu chưa xác định ảnh hưởng đến lần retry.

### 16.2. Rollback sau cutover

Sau khi Cloud đã nhận writes, rollback không còn đơn giản là bật lại source. Cloud và source có thể đã diverge:

- New commits/branches/PRs trên Cloud không tự xuất hiện trên source.
- Permissions/identity và integrations có thể đã đổi.
- CI/deploy có thể đã chạy từ Cloud.
- Releases có thể đã được tạo sau cutover.

Nếu buộc phải quay lại:

1. Dừng writes ở Cloud theo incident runbook.
2. Lập inventory commits/branches/tags/PRs phát sinh sau cutover.
3. Xác định data cần chuyển ngược và phương pháp có thể kiểm chứng.
4. Đối chiếu permissions, secrets và deployment state.
5. Chỉ mở writes trên source sau khi reconciliation được phê duyệt.

Không bật đồng thời hai nơi làm source of truth nếu chưa có quy trình đồng bộ rõ ràng.

### 16.3. Retain và decommission source

Giữ source Server/Data Center ở trạng thái read-only hoặc hạn chế truy cập trong thời gian retention được phê duyệt. Giữ backup, logs, export và audit evidence theo policy. Chỉ decommission khi:

- Repository owners đã sign off.
- LFS/submodules/apps/integrations được xử lý.
- CI/Pipelines/deployment workflows chạy ổn định.
- Security/compliance và data owners phê duyệt.
- Retention/legal hold được kiểm tra.
- DNS, certificates, secrets, service accounts và infrastructure được thu hồi có kiểm soát.

## 17. Case study: di chuyển ba nhóm phát triển

### 17.1. Bối cảnh giả định

Một tổ chức có Bitbucket Data Center với:

~~~text
Source: Bitbucket Data Center 10.5.x
Projects: 18
Repositories: 240
Active developers: 180
CI: Jenkins + Bamboo
Git LFS: 12 repositories
Marketplace apps: 4
Destination: Atlassian organization + Bitbucket Cloud workspace
Plan: Standard/Premium (to be confirmed)
~~~

Nhóm muốn chuyển Cloud theo ba wave:

| Wave | Scope | Rủi ro chính |
| --- | --- | --- |
| 1 — Pilot | 2 projects, 12 repositories | Kiểm tra BCMA, identity, permissions, PRs. |
| 2 — Product teams | 10 projects, 150 repositories | Webhooks, CI, LFS, submodules, branch rules. |
| 3 — Critical services | 6 projects, 78 repositories | Release approvals, data sensitivity, deployment integrations. |

### 17.2. Kế hoạch

1. Tạo workspace trong Atlassian Administration và cấu hình organization identity.
2. Kiểm tra BCMA compatibility và Git version trên source.
3. Chuẩn hóa repository slugs, group names và user emails.
4. Chạy pilot với projects đại diện.
5. Xử lý LFS, webhooks, default reviewers, merge checks và app replacements.
6. Rehearse cutover với một wave.
7. Freeze source, backup và chạy production wave theo thứ tự.
8. Validate Git/PR/permissions/CI và user acceptance.
9. Mở Cloud làm source of truth, giữ source read-only theo retention.

### 17.3. Quyết định kỹ thuật

- Workspace thuộc Atlassian Administration để có lựa chọn migrate groups/permissions/branch permissions.
- Groups có tên trùng được đổi tên trước migration để tránh hợp nhất membership ngoài ý muốn.
- Open PR từ forks được merge/close trước migration.
- LFS objects chuyển riêng bằng Git LFS.
- Jenkins/Bamboo vẫn chạy trong wave đầu; pipeline/cloud integration được tái tạo sau.
- Webhooks và merge checks được tạo lại từ inventory.
- Developer dùng SSH keys hoặc scoped tokens; App passwords không còn được hỗ trợ.

### 17.4. Điều kiện go-live

Chỉ go-live khi mọi project owner đã kiểm tra repository/PR sample, CI owner đã chạy build/deploy, Security đã duyệt permission matrix, và service desk đã sẵn sàng nhận yêu cầu. Nếu một repository quan trọng thiếu LFS objects hoặc một group bị cấp quyền sai, wave đó chưa được xem là hoàn thành.

## 18. Bài thực hành: lập migration runbook

### 18.1. Mục tiêu

Tạo một kế hoạch migration có thể review và diễn tập cho một Bitbucket Server/Data Center source giả định.

~~~text
Source URL: https://bitbucket-source.lab.example
Source version: 10.5.x (example)
Git version: 2.25+ (verify)
Target organization: acme-engineering
Target workspace: acme-bitbucket
Projects: DEV, PAY, OPS
Repositories: 35
Users: 45
Git LFS: 3 repositories
CI: Jenkins
Migration method: BCMA
Cutover window: Sunday 00:00-06:00 (example)
~~~

Chỉ dùng môi trường lab/trial và dữ liệu giả. Không chạy production migration, thay firewall, đổi permissions hoặc xóa source data khi chưa có phê duyệt.

### 18.2. Phần A — Inventory và data coverage

1. Liệt kê projects/repositories và owner.
2. Ghi size, branches, tags, commits và repo slug.
3. Liệt kê PR open/merged/declined và fork relationships.
4. Liệt kê users, groups, permissions và branch restrictions.
5. Liệt kê LFS, submodules, wikis và issues.
6. Liệt kê webhooks, apps, CI integrations và build statuses.
7. Đánh dấu từng data item: BCMA, manual, recreate, archive hoặc retire.

### 18.3. Phần B — Cloud destination

1. Tạo Atlassian organization và workspace team/shared.
2. Xác nhận Standard/Premium plan và billing owner.
3. Kiểm tra domain, users, groups, SSO/SCIM.
4. Tạo project/repository mapping.
5. Kiểm tra duplicate repo names/slugs và group names.
6. Review security, data residency và Marketplace apps.

### 18.4. Phần C — Pilot

1. Kiểm tra source version, Git 2.25+ và BCMA compatibility.
2. Cài đúng BCMA version trong môi trường lab.
3. Kết nối Cloud workspace và cho phép migration data access theo approval.
4. Chọn project/repositories/users/groups.
5. Review pre-migration report.
6. Chạy migration và ghi progress/errors.
7. Validate Git refs, PRs, users, groups và permissions.
8. Tái tạo LFS, webhooks, merge checks và CI.
9. Thu feedback từ developer/reviewer.

### 18.5. Phần D — Cutover rehearsal

1. Chọn cutover window.
2. Gửi thông báo freeze.
3. Chốt PR, source baseline và backup.
4. Chạy migration theo wave.
5. Chạy LFS transfer.
6. Recreate integrations.
7. Chạy smoke tests và UAT.
8. Thực hiện go/no-go.
9. Ghi rollback plan và điều kiện mở lại source.

### 18.6. Mẫu migration report

~~~text
Source version / Git version: ...
BCMA version / compatibility: ...
Destination organization/workspace: ...
Cloud plan: ...
Migration method: ...
Projects/repositories in scope: ...
Repository count / size baseline: ...
Users/groups selected: ...
Permissions/branch models selected: ...
Pre-migration errors: ...
Pre-migration warnings: ...
Git refs/commit validation: PASS / FAIL / NOT RUN
Pull request validation: PASS / FAIL / NOT RUN
User/group mapping: PASS / FAIL / NOT RUN
Permission matrix: PASS / FAIL / NOT RUN
Git LFS transfer: PASS / FAIL / NOT RUN
Submodule URLs: PASS / FAIL / NOT RUN
Webhooks recreated: PASS / FAIL / NOT RUN
Merge checks/default reviewers: PASS / FAIL / NOT RUN
Pipelines/runners/secrets: PASS / FAIL / NOT RUN
Marketplace apps/custom integrations: ...
Security/data residency approval: ...
Cutover freeze start/end: ...
Actual migration duration: ...
Errors / remediation owner: ...
Rollback criteria: ...
Repository owner sign-off: ...
Go/no-go: ...
Final state: pilot complete / ready / blocked
~~~

### 18.7. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Scope** | Projects/repos/users/apps được inventory và có owner. |
| **Compatibility** | BCMA version, source version và Git version được xác nhận. |
| **Destination** | Workspace thuộc đúng organization, plan và security policy. |
| **Data coverage** | Biết dữ liệu nào migrate, manual, recreate hoặc không chuyển. |
| **Identity** | Users/groups/email/domain/SSO được kiểm tra. |
| **Git/PR** | Commit/branches/tags/PRs được đối chiếu. |
| **Permissions** | Negative/positive access tests đạt. |
| **CI/CD** | Pipelines/runners/secrets/webhooks/build statuses hoạt động. |
| **Cutover** | Freeze, backup, go/no-go và rollback runbook được diễn tập. |
| **Evidence** | Có report, lỗi/remediation và sign-off của owners. |

## 19. Checklist trước, trong và sau migration

### Trước migration

- [ ] Xác định Server/Data Center source version và BCMA compatibility.
- [ ] Xác minh Git version yêu cầu của BCMA.
- [ ] Kiểm tra license, plan và destination workspace.
- [ ] Tạo Atlassian organization/workspace team/shared.
- [ ] Phê duyệt security, privacy, compliance và data residency.
- [ ] Inventory projects, repositories, users, groups, permissions, PRs và integrations.
- [ ] Chuẩn hóa repository names/slugs và group names.
- [ ] Kiểm tra repo size; xử lý repositories vượt giới hạn hiện hành.
- [ ] Chuyển personal repos vào projects thông thường.
- [ ] Xử lý fork relationships và open PRs từ forks.
- [ ] Lập kế hoạch Git LFS và submodules.
- [ ] Đánh giá Marketplace apps và custom integrations.
- [ ] Backup source và lưu baseline.
- [ ] Chạy pilot/trial và đọc pre-migration report.
- [ ] Chốt migration waves và chỉ chạy một migration tại một thời điểm.
- [ ] Thông báo freeze window, downtime và user support.

### Trong migration

- [ ] Kết nối đúng source Base URL và Cloud workspace.
- [ ] Phê duyệt Allow Atlassian access migration data theo policy.
- [ ] Chọn đúng repositories, users, groups và permissions.
- [ ] Chọn branch permissions/branching models nếu được hỗ trợ.
- [ ] Review errors/warnings trước khi chạy.
- [ ] Theo dõi progress; không chạy migration song song.
- [ ] Ghi lại migrated/failed/partial repositories.
- [ ] Chạy LFS/submodule tasks riêng.
- [ ] Giữ source freeze và tránh dual writes.

### Sau migration

- [ ] Đối chiếu Git refs, branches, tags và commit SHAs.
- [ ] Kiểm tra PR statuses, comments, tasks, authors và reviewers.
- [ ] Kiểm tra users, groups, permissions và inactive accounts.
- [ ] Recreate default reviewers, branch rules và merge checks.
- [ ] Recreate webhooks, build statuses và Marketplace apps.
- [ ] Cấu hình Pipelines, runners, variables, deployment environments và secrets.
- [ ] Kiểm tra LFS objects và submodule URLs.
- [ ] Cấu hình SSH keys hoặc scoped API/access tokens; không dùng App passwords.
- [ ] Cập nhật Git remotes trên developer machines và CI agents.
- [ ] Kết nối Jira và integrations.
- [ ] Chạy UAT và thu sign-off từ repository owners.
- [ ] Giữ source read-only theo retention; decommission sau approval.

## 20. Ghi nhớ

- Di chuyển Bitbucket Server/Data Center sang Cloud là dự án thay đổi dữ liệu, danh tính, quyền, CI/CD và vận hành; không chỉ copy Git repositories.
- **Bitbucket Cloud Migration Assistant (BCMA)** là phương pháp Atlassian khuyến nghị; repository importer và Git/API automation là lựa chọn cho scope đặc biệt.
- Kiểm tra source version, BCMA compatibility và Git version trước khi cài. Tại ngày 15/12/2026, Marketplace version history hiển thị BCMA 2.7.11 hỗ trợ Data Center 10.0–10.5.2; không giả định Data Center 11.0 đã được hỗ trợ.
- BCMA chuyển Git history và các trường PR được hỗ trợ; users/groups/permissions/branch permissions có thể chọn trong workspace Atlassian-administered.
- BCMA không chuyển Git LFS objects, fork relationships, PR attachments/activity, webhooks, merge checks, build statuses, default reviewers, Marketplace app data và nhiều repository/project settings.
- Trang chi tiết migration hiện hành ghi giới hạn repo 10 GB; một số trang tổng quan cũ vẫn ghi 4 GB. Dùng pre-migration report và BCMA version thực tế để quyết định.
- Chuẩn hóa repository slugs, group names và user emails; group name collision có thể hợp nhất membership và gây cấp quyền ngoài ý muốn.
- Tạo workspace team/shared trong Atlassian Administration nếu cần migrate groups/permissions; workspace cá nhân không thay thế workspace tổ chức.
- Chỉ chạy một BCMA migration tại một thời điểm.
- App passwords đã kết thúc ngày 28/07/2026; dùng SSH keys, scoped API tokens, access tokens hoặc OAuth theo use case.
- Git LFS, submodules, Pipelines, runners, webhooks, merge checks, default reviewers và Marketplace integrations cần kế hoạch riêng.
- Freeze source writes, backup, pilot, pre-migration report, validation và go/no-go là các bước bắt buộc của một cutover có kiểm soát.
- Sau cutover, giữ source theo retention policy; rollback phải reconcile writes đã phát sinh trên Cloud.

## Tài liệu tham khảo chính thức

- [Atlassian — Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/)
- [Atlassian — Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/)
- [Atlassian — Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/)
- [Atlassian — What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/)
- [Atlassian Marketplace — Bitbucket Cloud Migration Assistant](https://marketplace.atlassian.com/apps/1226610/bitbucket-cloud-migration-assistant)
- [Atlassian Marketplace — Bitbucket Cloud Migration Assistant version history](https://marketplace.atlassian.com/apps/1226610/bitbucket-cloud-migration-assistant/version-history)
- [Atlassian — After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/)
- [Atlassian — Guide to migrating repositories containing LFS from Bitbucket Server/Data Center to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/guide-to-migrating-repositories-containing-lfs-from-bitbucket-server-data-center-to-bitbucket-cloud/)
- [Atlassian — Revoke an App password: App passwords replaced by API tokens](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
- [Atlassian — App password end-of-life timeline (28 July 2026)](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps)
- [Atlassian — Bitbucket Cloud access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/)
- [Atlassian — Resolve duplicate group names to avoid permission escalation](https://support.atlassian.com/migration/docs/resolve-duplicate-group-names-to-avoid-permission-escalation/)
- [Atlassian — Prepare your firewall to migrate using BCMA](https://support.atlassian.com/bitbucket-cloud/kb/preparing-your-firewall-to-migrate-using-bitbucket-cloud-migration-assistant/)
