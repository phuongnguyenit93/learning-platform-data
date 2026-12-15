# Kiểm kê repository, người dùng, quyền và tích hợp trước di chuyển

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm phát triển tổ chức công việc qua workspace, project, repository Git, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật. Khi chuyển Bitbucket sang một workspace Cloud, một cụm Data Center khác hoặc một máy chủ mới, việc sao chép Git objects chỉ là một phần của công việc.

Một lần di chuyển thành công cần bảo toàn dữ liệu cần thiết, khôi phục đúng danh tính và quyền truy cập, tái lập các tích hợp, và xác minh rằng nhóm vẫn có thể review, build, phát hành và audit thay đổi sau cutover.

Bài học này hướng dẫn **kiểm kê trước khi di chuyển**. Trọng tâm là biến môi trường nguồn thành một danh mục có thể đối chiếu với khả năng của đích và với phạm vi mà công cụ di chuyển thực sự hỗ trợ.

Sau bài học, bạn có thể:

1. Phân biệt ba hướng di chuyển phổ biến: Data Center sang Cloud, Data Center sang Data Center và chuyển một cài đặt Data Center sang máy chủ khác.
2. Lập danh mục project, repository, branch, tag, fork, Git LFS, submodule, PR và dữ liệu cộng tác.
3. Kiểm kê users, groups, external directories, service accounts, project/repository permissions, branch restrictions và exemptions.
4. Lập bản đồ webhook, CI/CD, Pipelines, runners, build statuses, Marketplace apps, custom plugins, Jira/Bamboo links và automation.
5. Xác định dữ liệu được di chuyển, dữ liệu không được di chuyển và dữ liệu cần tái tạo thủ công theo từng đích.
6. Phát hiện xung đột tên, email, group, repository slug, giới hạn dung lượng, dữ liệu cá nhân và các rủi ro nâng quyền.
7. Xây dựng inventory có owner, evidence, disposition, mapping và trạng thái xác minh.
8. Dùng pre-migration checks, test migration, rehearsal và cutover checklist để giảm sai lệch dữ liệu.
9. Thiết lập baseline so sánh sau migration và tiêu chí quyết định tiếp tục, dừng hoặc rollback.

> **Phạm vi:** Nội dung dùng Bitbucket Data Center và Bitbucket Cloud làm ví dụ chính. Các chi tiết về Bitbucket Cloud Migration Assistant (BCMA) và Data Center Migration thay đổi theo phiên bản, loại workspace và bản cập nhật công cụ. Tại ngày **15/12/2026**, hãy dùng báo cáo pre-migration của đúng phiên bản BCMA, tài liệu tương ứng với phiên bản Data Center đang chạy và xác nhận của Atlassian làm căn cứ cuối cùng. Các project, repository, user, URL và số liệu trong ví dụ đều giả lập. Không thực hiện cutover hoặc thay đổi quyền production trong các bài thực hành.

## 1. Vì sao phải kiểm kê trước khi di chuyển?

### 1.1. Di chuyển là chuyển cả quy trình làm việc

Một repository Git có thể chứa đầy đủ commits, branches và tags nhưng nhóm vẫn không thể làm việc nếu:

- Người dùng không đăng nhập được hoặc không được mời vào workspace đích.
- Group membership thay đổi khiến developer bị mất quyền hoặc nhận thêm quyền ngoài dự kiến.
- Branch restrictions, merge checks hoặc default reviewers không được tái tạo.
- Webhook tiếp tục gọi URL cũ hoặc dùng secret đã bị thu hồi.
- Pipeline YAML có trong Git nhưng variables, deployment environments, runner và credentials chưa được thiết lập ở đích.
- Git LFS objects, submodule URLs, fork relationships hoặc PR attachments không có ở đích.
- Marketplace app và dữ liệu do app tạo không được chuyển.
- Jira/Bamboo links, build statuses, audit evidence hoặc release automation không hoạt động.

Do đó, inventory phải bao gồm **dữ liệu, cấu hình, danh tính, quyền, tích hợp, vận hành và trách nhiệm sở hữu**.

### 1.2. Bốn câu hỏi cho mỗi đối tượng

Với mỗi repository, user, group, permission hoặc integration, trả lời bốn câu hỏi:

1. **Có gì ở nguồn?** Ghi ID, tên, owner, phạm vi, trạng thái, số lượng và bằng chứng.
2. **Đích hỗ trợ gì?** Đối chiếu tính năng, giới hạn, schema, phiên bản và công cụ migration.
3. **Đối tượng sẽ đi đâu?** Migrate bằng công cụ, recreate thủ công, thay bằng dịch vụ Cloud, archive hay retire?
4. **Ai xác nhận?** Chỉ định owner và cách kiểm tra sau khi chuyển.

Không ghi secret/token/password vào inventory. Ghi loại credential, owner, scope, nơi lưu an toàn, thời điểm rotate và người chịu trách nhiệm cấp lại.

### 1.3. Ba nhóm đích không dùng chung một kế hoạch

~~~text
Nguồn: Bitbucket Data Center
       |
       +-- Đích A: Bitbucket Cloud
       |      Công cụ chính: Bitbucket Cloud Migration Assistant
       |      Cần đánh giá tính năng Cloud, workspace, users/groups,
       |      permissions, app gaps và service configuration.
       |
       +-- Đích B: Bitbucket Data Center khác
       |      Công cụ: Data Center Migration export/import
       |      Cần kiểm kê users/directory, permissions, Git, PR,
       |      attachments, LFS và các setting không được export/import.
       |
       +-- Đích C: Máy chủ/hosting mới, cùng một cài đặt Data Center
              Công việc: chuyển database, BITBUCKET_HOME,
              installation, cấu hình, network và service identity.
~~~

| Hướng đi | Mục tiêu | Nhóm cần kiểm kê đặc biệt |
| --- | --- | --- |
| Data Center → Cloud | Chuyển sang dịch vụ Cloud và workspace | Cloud readiness, user/group mapping, feature gaps, app replacement, secrets và settings cần recreate |
| Data Center → Data Center | Hợp nhất instance hoặc chuyển project/repository | User directory đồng nhất, project/repo permissions, Git/PR/attachments, LFS và những cấu hình bị bỏ qua |
| Data Center → máy chủ khác | Chuyển hạ tầng nhưng giữ cài đặt | Database, BITBUCKET_HOME, installation, version, filesystem, certificates, network và config |

**Không dùng danh sách “what gets migrated” của BCMA để lập kế hoạch chuyển Data Center sang Data Center.** Hai công cụ có phạm vi dữ liệu khác nhau.

## 2. Xác định phạm vi, owner và kiến trúc đích

### 2.1. Ghi rõ nguồn và đích

Tạo một bản ghi migration charter với tối thiểu:

| Trường | Ví dụ |
| --- | --- |
| Migration ID | BB-MIG-2026-01 |
| Source | Bitbucket Data Center, production |
| Source version/build | 10.x.y / build number |
| Target | Bitbucket Cloud workspace hoặc Data Center instance |
| Target version/plan | Cloud Standard/Premium hoặc Data Center version |
| Migration path | BCMA / Data Center Migration / host move |
| Scope | Project keys, repositories, users, groups |
| Exclusions | Sandbox, archived repos, personal repos, legacy integrations |
| Business owner | Product/platform owner |
| Technical owner | Bitbucket administrator |
| Security owner | Identity/security lead |
| CI owner | Build/release platform team |
| Planned window | Ngày giờ và timezone |
| Downtime target | Thời gian chấp nhận |
| Rollback authority | Người có quyền quyết định |
| Source retirement date | Ngày dự kiến chỉ đọc/retire nguồn |

### 2.2. Xác định loại di chuyển trước khi kiểm kê chi tiết

- Nếu chuyển sang **Cloud**, xác định workspace thuộc Atlassian organization hay workspace cá nhân; nhóm, permission migration có những giới hạn riêng.
- Nếu chuyển sang **Data Center instance khác**, xác định dùng Data Center Migration export/import hay chỉ chuyển host.
- Nếu chỉ đổi máy chủ hoặc hosting provider, không cần tái tạo project/repo như một migration logic; cần chuyển đúng database, BITBUCKET_HOME, installation và cấu hình.
- Nếu hợp nhất nhiều nguồn, xác định mapping project key, repository slug, user identity và nhóm có tên trùng.

### 2.3. Lập RACI

Quy ước: **R** = thực hiện, **A** = chịu trách nhiệm cuối, **C** = tham vấn, **I** = được thông báo.

| Công việc | Bitbucket admin | Repo owner | IAM/Directory | Security | CI/Platform | Migration lead |
| --- | --- | --- | --- | --- | --- | --- |
| Chốt scope | R | C | C | C | C | A |
| Repository inventory | A/R | R | I | I | C | C |
| User/group mapping | C | I | A/R | C | I | C |
| Permission mapping | A/R | C | R | C | I | C |
| App/webhook inventory | A/R | R | I | C | R | C |
| Secret rotation | C | I | C | A | R | I |
| Test migration | R | R | R | C | R | A |
| Cutover | R | C | R | C | R | A |
| Acceptance | C | A/R | C | C | R | A |
| Source retirement | R | C | C | A/C | C | A |

Mỗi project/repository cần có một owner thực sự xác nhận dữ liệu và workflow sau migration.

## 3. Kiểm kê project và repository

### 3.1. Project inventory

Với mỗi project, ghi:

- Project key, name, description, URL và trạng thái.
- Project owner/admin và nhóm chịu trách nhiệm.
- Repository count và tổng dung lượng.
- Default branch conventions và branching model.
- Project permissions: users, groups, public/default access nếu có.
- Branch permissions và phạm vi project-level.
- Project links, Jira/Bamboo integration và các ứng dụng liên quan.
- Repository creation policy, naming conventions và archive/retention rules.
- Project-level webhooks, hooks hoặc automation có áp dụng.
- Mức độ quan trọng: Critical, Standard, Sandbox hoặc Retired.

Project key có thể được dùng trong links, scripts, CI variables, REST API và các ứng dụng ngoài Bitbucket. Nếu đổi key hoặc project slug, phải kiểm tra các tham chiếu này.

### 3.2. Repository inventory

Mỗi repository cần có một record riêng:

| Trường | Nội dung cần ghi |
| --- | --- |
| Project key | Project chứa repository |
| Repository ID | ID nội bộ ở nguồn |
| Repository name/slug | Tên hiển thị và slug |
| Description | Mô tả và mục đích |
| Owner/team | Nhóm chịu trách nhiệm |
| Visibility | Private/public hoặc phạm vi truy cập |
| Default branch | Nhánh mặc định |
| Repository size | Git objects và kích thước LFS riêng |
| Branch count | Số nhánh và nhánh quan trọng |
| Tag count | Số tags/releases |
| Commit count | Số commits có thể truy cập |
| Fork relationships | Parent/child và PR từ forks |
| LFS | Có dùng không, dung lượng và object count |
| Submodules | URL và dependency repository |
| PR status | Open, merged, declined và số lượng |
| Repository permissions | Users, groups, access keys |
| Branch permissions | Rule, matcher và exemptions |
| Merge checks | Inherited/override và cấu hình |
| Default reviewers | User/group |
| Webhooks | URL đích, events, owner |
| Build statuses | Build keys, CI source |
| Marketplace apps | App, version, data owner |
| Hooks/scripts | Server-side, repository-level, automation |
| Retention | Keep, archive, retire |
| Migration disposition | Migrate, recreate, replace, archive |

### 3.3. Đừng chỉ kiểm tra kích thước Git

Phân biệt các loại dữ liệu:

- **Git object database:** commits, trees, blobs, tags và refs.
- **Git LFS:** binary objects ngoài Git object database.
- **Pull request data:** metadata, comments, tasks, reviewers, attachments và activity.
- **Repository configuration:** permissions, branch restrictions, webhooks, default reviewers, merge checks.
- **External data:** CI artifacts, package registries, container images, Jira issues, app databases và build reports.

Một repository có Git size nhỏ vẫn có thể có nhiều LFS assets hoặc PR attachments cần kế hoạch riêng.

### 3.4. Kiểm tra branch, tag và refs

Tại một bản clone có quyền truy cập:

~~~bash
# Liệt kê remote branches và tags.
git ls-remote --heads --tags origin

# Đếm refs local/remote hiện có.
git for-each-ref --format="%(refname)" refs/heads refs/remotes

# Liệt kê tags.
git tag --list

# Đếm commits truy cập được từ refs trong clone.
git rev-list --count --all

# Kiểm tra kích thước object database local.
git count-objects -vH
~~~

Các lệnh này giúp đối chiếu Git refs và object data, nhưng không tự kiểm kê project permissions, PRs, webhooks hoặc LFS storage. Ghi rõ đây là số liệu từ local clone, không phải báo cáo tổng thể của server.

### 3.5. Kiểm tra Git LFS

~~~bash
# Xem file được theo dõi bằng Git LFS.
git lfs ls-files

# Xem các attributes liên quan tới một file.
git check-attr filter -- path/to/large-file.bin

# Xem thông tin LFS trong local clone.
git lfs env
~~~

Ghi repository có LFS enabled không, file patterns trong .gitattributes, tổng dung lượng/số objects, LFS storage endpoint, credentials/service accounts, object cần cho build/release và cách export/import LFS.

**Không giả định Git migration đã chuyển LFS objects.** Atlassian ghi rõ BCMA cần chuyển Git LFS thủ công sau migration; Data Center Migration export/import cũng yêu cầu quy trình LFS riêng.

### 3.6. Kiểm tra submodules

~~~bash
git submodule status --recursive
git config --file .gitmodules --get-regexp path
git config --file .gitmodules --get-regexp url
~~~

Ghi mỗi submodule: repository URL/owner, commit SHA được pin, read permission/authentication, SSH/HTTPS, phụ thuộc hostname/context path nguồn và nhu cầu cập nhật URL sau khi chuyển.

File .gitmodules không tự cập nhật URL chỉ vì repository đã được migrate. Các submodule URL cần được kiểm tra và sửa theo kế hoạch.

### 3.7. Forks và PR từ forks

Fork graph có thể ảnh hưởng đến PR source branch, permissions và lịch sử review.

Ghi parent repository, toàn bộ forks, owner, visibility, PR đang mở từ fork, CI/webhooks gắn với fork và commits chưa có trong upstream.

Với BCMA, repository fork có thể được migrate nhưng liên kết/association với fork parent có thể mất và repository được coi như repository bình thường. Atlassian khuyến nghị xử lý các PR mở từ forks trước migration để tránh mất liên kết hoặc dữ liệu cộng tác.

Với Data Center Migration, fork hierarchies được tính trong preview và được migrate đầy đủ theo tài liệu. Không dùng kết luận này cho BCMA.

## 4. Kiểm kê pull requests và lịch sử cộng tác

### 4.1. Pull request inventory

Ghi theo repository: PR ID/URL, title/description, source branch/fork, target branch, status, author/reviewers, approvals, comments, inline/file comments, tasks, attachments, build statuses/Code Insights, Jira links, ngày tạo/cập nhật và owner xử lý.

### 4.2. Xử lý PR đang mở

Atlassian khuyến nghị hoàn tất và merge hoặc đóng các PR đang mở trước khi chuyển Bitbucket Server/Data Center sang Cloud. Như vậy, PR mới sẽ được tạo trực tiếp ở Cloud sau cutover.

Trước khi đóng/migrate PR:

1. Xác định PR có source branch nằm trong fork không.
2. Kiểm tra có commits chưa push hoặc review comments quan trọng không.
3. Yêu cầu owner quyết định merge, decline, close hoặc giữ lại.
4. Lưu liên kết và evidence cần thiết.
5. Xác nhận target branch sẽ tồn tại ở đích.
6. Đánh dấu disposition trong inventory.

Không tự động đóng PR chỉ để làm migration report sạch hơn. PR là một phần lịch sử cộng tác và có thể mang theo quyết định kỹ thuật.

### 4.3. So sánh PR behavior theo đích

| Thành phần | BCMA sang Cloud | Data Center Migration sang DC |
| --- | --- | --- |
| PR title/description/status | Có trong phạm vi migrate | Có |
| Code diff | Có | PR metadata được migrate |
| Comments/tasks | Có, nhưng nested comments/tasks có thể hiển thị dạng flattened | Có comments; task support phải kiểm tra theo phiên bản |
| Authors/reviewers | Có metadata | Có PR user info |
| PR attachments | Không | Có trong bảng entities hỗ trợ |
| PR activity feed | Không | Không phải mục tiêu bảo toàn tổng thể |
| Fork relationship | Repository có thể thành standalone, mất association | Fork hierarchy được preview và migrate đầy đủ |
| Local uncommitted changes | Không | Không nằm trong Git/PR export |

BCMA có thể flatten nested comments/tasks; một số comments không hiển thị như kỳ vọng có thể nằm trong outdated comments. Phải đưa PR review vào user acceptance testing.

## 5. Kiểm kê users và danh tính

### 5.1. User inventory

Với mỗi user, ghi username/account ID ở nguồn, display name, email và trạng thái verified/valid, active/inactive/deleted, external directory/IdP, group memberships, global/project/repository permissions, PR authorship/reviewer activity, commit authorship/committer mapping, service account hay human account, owner/manager và disposition.

Không đưa password, API token, app password hoặc private SSH key vào bảng.

### 5.2. Email và username mapping

Với Cloud migration, BCMA preflight kiểm tra active users có email duy nhất và hợp lệ. User có email invalid có thể được migrate thành inactive user nếu chọn option tương ứng.

Chuẩn bị sửa email không hợp lệ/trùng, xác minh domain, xác định managed account/domain claim strategy, account đã tồn tại ở Cloud, mapping source username → Cloud account, account trùng/không còn owner và người đã rời công ty nhưng vẫn là author/reviewer của PR cũ.

Không dùng email giống nhau làm bằng chứng duy nhất rằng hai account thuộc cùng một người. Xác minh account identity theo quy trình IAM.

### 5.3. User directories và Data Center migration

Khi chuyển Data Center sang Data Center bằng Data Center Migration:

- User identities không được export/import như một danh sách user độc lập.
- Project/repository permissions được migrate và match theo **username**.
- Atlassian khuyến nghị source và destination cùng kết nối một user directory trước migration.
- Nếu username không tồn tại ở đích, permission có thể không được migrate và import sẽ ghi warning.
- Nếu cùng username nhưng là hai người khác nhau do directory khác, quyền có thể được cấp nhầm.

Do đó, user directory mapping là một hạng mục bảo mật trọng yếu, không chỉ là bước tiện ích sau migration.

### 5.4. Service accounts

Kiểm kê account dùng bởi CI/CD, webhook consumers, repository automation, release bots, deployment tools, mirroring/replication, backup/monitoring và custom scripts.

Ghi owner, mục đích, scope, repository/project, token/key reference, rotation date, expiry và nơi lưu secret. Tạo credential mới ở đích theo least privilege; không copy private keys hoặc token vào inventory.

## 6. Kiểm kê groups và membership

### 6.1. Group inventory

Với mỗi group, ghi group name/key, directory/IdP nguồn, member count, nested group relationships, owners/admins, global/project/repository permissions, branch permission exemptions, service accounts, product access ngoài Bitbucket và destination group mapping.

Nhóm có cùng tên nhưng khác membership có thể tạo ra quyền truy cập mới ngoài dự kiến khi migrate.

### 6.2. Rủi ro group trùng tên trên Cloud

BCMA có thể hợp nhất membership vào group Cloud đã tồn tại cùng tên. Ví dụ:

~~~text
Nguồn:
  Group platform-dev:
    Alice
    Bob

Đích đã có:
  Group platform-dev:
    Bob
    Carol

Sau khi migration:
  Group platform-dev:
    Alice
    Bob
    Carol
~~~

Một user mới được thêm vào group có thể nhận quyền ở các sản phẩm hoặc repository mà họ không có trước migration. Atlassian cảnh báo tình huống này có thể làm người dùng nhận thêm product/features access.

Trước migration, export membership ở nguồn và đích; so sánh group name/case/naming convention; phát hiện nhóm trùng tên nhưng khác mục đích; quyết định rename/merge/tạo group mới; kiểm tra app access và permissions sau hợp nhất; có Security/IAM sign-off cho group nhạy cảm.

### 6.3. Khi đang đồng bộ group qua IdP

Nếu Cloud đã đồng bộ users/groups từ IdP, Atlassian hướng dẫn cân nhắc:

- Chọn **Do not migrate groups**.
- Chọn **Migrate permissions for all users and groups** nếu vẫn cần chuyển permissions.

BCMA sẽ xử lý permissions cho các groups đã tồn tại trên Cloud với cùng tên trong trường hợp tương ứng. Kiểm tra chính sách IAM và group membership trước khi chọn; không để BCMA tạo một nhóm trùng với group provisioning đang được IdP quản lý mà chưa có kế hoạch.

### 6.4. Nhóm quyền cần được phân loại

| Loại group | Ví dụ | Kiểm tra |
| --- | --- | --- |
| Platform admins | bitbucket-admins | Ai là owner? Có break-glass admin không? |
| Project admins | core-project-admins | Project nào và quyền gì? |
| Developers | payments-dev | Có quyền ghi ở repo nào? |
| Reviewers | security-reviewers | Có default reviewers hoặc merge rules không? |
| Release managers | release-managers | Có exemption branch restriction không? |
| Automation | ci-bots | Credential nào và scope nào? |
| External collaborators | partner-team | Hợp đồng, expiry và access scope |

## 7. Kiểm kê permissions và policy

### 7.1. Các lớp permission

Ghi riêng global permissions, project permissions, repository permissions, branch permissions/restrictions, default reviewers/reviewer groups, merge checks, required builds, Code Insights merge checks, public/anonymous access, access keys/deploy keys, personal repository access và service account exemptions.

Không gom tất cả thành một cột “Access”. Cùng một user có thể Read ở project nhưng Write ở một repository, hoặc bị branch restriction chặn push lên main.

### 7.2. Permission matrix

Ví dụ:

| Identity | Project | Repository | Permission | Branch restriction | Owner |
| --- | --- | --- | --- | --- | --- |
| group core-dev | CORE | orders-api | Write | Không direct push main | Core lead |
| group core-reviewers | CORE | orders-api | Read | Reviewer policy | Core lead |
| group release-managers | CORE | payments-api | Write | Release exemption có điều kiện | Release owner |
| svc-ci-orders | CORE | orders-api | Write/API scope | Chỉ cập nhật refs được duyệt | CI owner |

### 7.3. Branch restrictions và merge policy

Kiểm kê từng rule: project hay repository level; branch name/pattern/branching model; Prevent changes without a pull request; Prevent rewriting history; Prevent deletion; Prevent branch creation (nếu phiên bản hỗ trợ); Prevent all changes; user/group/access-key exemptions; merge checks/required builds; project inheritance hoặc repository override.

Không giả định các policy được chuyển nguyên vẹn sang Cloud hoặc DC. BCMA có một lựa chọn migration branch permissions/branching models riêng trong một số workspace; các repo settings như default reviewers, webhooks, merge checks và build statuses vẫn nằm trong nhóm cần tái tạo/đối chiếu. Hãy kiểm tra từng mục trong migration plan report.

### 7.4. Kiểm tra quyền sau mapping

| Source identity | Target identity/group | Expected access | Effective access test | Status |
| --- | --- | --- | --- | --- |
| user-a | cloud-account-a | Read orders-api | Login + browse | Pending |
| core-dev | cloud-core-dev | Write feature branches | Push test branch | Pending |
| svc-release | target-release-bot | Release scope only | API/SSH test | Pending |
| former-user | Inactive/no target access | No active access | Verify denied | Pending |

Kiểm tra cả trường hợp **được phép** và **bị từ chối**. Chỉ test một user có quyền Admin sẽ không phát hiện quyền Write bị cấp rộng.

## 8. Kiểm kê tích hợp và automation

### 8.1. Webhooks

Với mỗi webhook, ghi webhook ID/owner, project/repository scope, destination URL, event types, authentication method, secret reference (không ghi giá trị), TLS certificate/CA requirements, IP allowlist/network route, retry/timeout/delivery log, consumer owner và cách test sau migration.

Webhook có thể gọi Jenkins, Bamboo, Slack, deployment service, security scanner hoặc hệ thống nội bộ. Nếu URL hoặc DNS đổi, event có thể gửi đến host cũ hoặc bị firewall chặn.

BCMA không migrate repository webhook settings theo danh sách dữ liệu không được migrate. Với Data Center Migration export/import, webhooks cũng không nằm trong entities được migrate. Hãy chuẩn bị danh sách recreate và test event sau cutover.

### 8.2. CI/CD và build statuses

Kiểm kê Bitbucket Pipelines YAML file và branch/tag trigger, Bamboo/Jenkins/CI server links, build status keys và commit association, required build checks, build variables và secured variables, deployment environments/permissions, runner labels/workspace/repository scope, runner host OS/image/network/cache/disk, service accounts/SSH keys/API tokens/secret stores, build artifacts/package/container registries, OIDC trust/deployment credentials/cloud roles, scripts dùng Bitbucket base URL/project key/repo slug/REST API và webhook events kích hoạt build.

**Pipeline YAML nằm trong Git** có thể đi cùng repository Git data. Nhưng không suy ra rằng variables, secret values, runner registrations, deployment environments, build statuses hoặc CI server configuration cũng tự động được chuyển.

### 8.3. Marketplace apps và custom plugins

Với mỗi app/plugin, ghi tên/vendor/version/license, project/repository/global scope, business function, data do app tạo, database/external storage riêng, API/Webhook dependencies, Cloud equivalent/alternative, export/import capability, vendor support contact, compatibility với target version và data retention/decommission steps.

BCMA không migrate Marketplace app data. Với Data Center Migration export/import, third-party plugins và data của chúng cũng không được chuyển theo mặc định. Một số vendor có API hoặc quy trình export/import riêng; phải xác minh trực tiếp với vendor.

### 8.4. Atlassian application links và issue tracking

Ghi Jira/Bamboo base URL và application links, OAuth/application link credentials, project/repository links, Smart commits/commit issue keys, PR issue links, build status publisher, Jira issue tracker integration, user identity mapping giữa Bitbucket và Jira, webhook/automation hai chiều và service accounts/permission scopes.

Data Center Migration export/import không migrate linked Jira issues theo danh sách entities không hỗ trợ. Với Cloud, issue tracker/wiki của Bitbucket không được hỗ trợ trong workspace do Atlassian quản trị; wiki là repository riêng có thể clone/export, còn issues cần export hoặc chuyển sang Jira theo kế hoạch.

### 8.5. SSH keys, access keys, tokens và secrets

Inventory metadata, không export giá trị bí mật:

| Credential type | Nơi sử dụng | Việc cần làm |
| --- | --- | --- |
| User SSH key | Git clone/push | User tạo/cài key mới ở đích |
| Repository access key/deploy key | Read-only automation | Recreate với owner và scope tối thiểu |
| HTTP access token | REST/API/automation | Tạo token mới theo scope được hỗ trợ |
| CI service credential | Pipeline/runner | Cấp lại qua secret manager |
| Webhook secret | Webhook consumer | Rotate và đồng bộ consumer |
| OAuth/app link credential | Jira/Bamboo/custom app | Tạo lại integration |
| Signing key | Signed commits/tags | Xác minh key ownership và trust chain |

Không sao chép private keys, access tokens, passwords hoặc webhook secrets sang file inventory, CSV, ticket hay chat. Dùng secret manager và quy trình rotation.

## 9. Kiểm kê platform, storage và network

### 9.1. Với Data Center

Ghi Bitbucket version/build và installed apps, operating system/Java/runtime/database version, database engine/size/backup/connection settings, BITBUCKET_HOME path/size/filesystem/ownership, shared/local home và repository storage, Git repository count/size, LFS storage và attachments, search/indexing data, cluster nodes/load balancer/reverse proxy/context path, SSH/HTTP(S) ports/base URL/certificates/DNS, external directories/LDAP/SSO/group sync, SMTP/notifications/outbound network/proxy, backup/restore time/RPO/RTO, Mirrors/Mesh/replication topology, scheduled jobs/hooks/scripts/cron/monitoring.

### 9.2. Với Cloud

Ghi Atlassian organization/workspace ownership, Cloud plan/user licensing, workspace/repository naming constraints, security/compliance/data residency, SSO/Atlassian Guard/IdP/SCIM, API token/SSH authentication policy, IP allowlisting/network egress, repository size/LFS quotas theo plan hiện hành, Pipeline build minutes/concurrency, runner capacity/location, workspace/repository variables/deployment environments, Marketplace Cloud apps/license cost và audit/retention requirements.

Không sao chép limit từ một bài viết cũ vào sizing sheet. Dùng preflight report và limits của Cloud plan hiện hành tại thời điểm migration.

### 9.3. Với chuyển máy chủ Data Center

Đối chiếu target: OS/database/hardware supported; database mới đã tạo và cấu hình; BITBUCKET_HOME và storage permissions; app installation directory/version; bitbucket.properties/database connection/base URL; DNS/reverse proxy/TLS/SSH fingerprints/ports; external directory availability; local System Administrator account để tránh lockout nếu external directory chưa truy cập được; hook file executable permissions, đặc biệt khi chuyển Windows sang Linux/Mac; backup/archive/restore test và outage window.

Atlassian hướng dẫn chuyển Data Center sang máy chủ khác theo các phần: chuẩn bị, chuyển dữ liệu/database, chuyển installation và cập nhật BITBUCKET_HOME, sau đó cập nhật bitbucket.properties nếu database được export/import.

## 10. Khác biệt dữ liệu theo migration path

### 10.1. Data Center → Bitbucket Cloud bằng BCMA

BCMA có thể migrate:

- Git repository information gồm branches, tags và commits.
- PR title, description, status, diff, comments, tasks, authors và reviewers.
- User accounts theo lựa chọn trong migration plan.
- Groups, permissions và branch permissions/branching models theo các lựa chọn có điều kiện dành cho Atlassian-administered workspaces.

BCMA không tự chuyển mọi cấu hình repository và user. Danh sách Atlassian hiện nêu những mục không được migrate hoặc cần xử lý riêng:

- Git LFS objects: migrate thủ công sau đó.
- Fork association: fork repository có thể đi như repository độc lập và mất liên kết.
- Submodule URLs/configuration: cần cập nhật thủ công.
- PR attachments và PR activity feed.
- Open changes chưa commit trên máy developer.
- Personal repositories (nên chuyển vào project bình thường trước).
- Repository settings như default reviewers, webhook management, merge checks và build statuses.
- User metadata như settings, avatars, passwords, timezones, SSH keys và app passwords.
- Marketplace app data.
- Project settings; project permissions phụ thuộc loại workspace và lựa chọn migration.
- Bitbucket Wiki/Issue Tracker trong workspace do Atlassian quản trị; wiki là repo riêng, issues cần export/chuyển theo quy trình khác.

**Nuance về branch permissions:** BCMA có bước chọn migrate branch permissions và branching models cho Atlassian-administered workspaces, nhưng tài liệu cũng liệt kê branch permissions trong nhóm repository settings không được chuyển mặc định. Vì vậy không đánh dấu “đã chuyển” chỉ dựa trên việc repo Git đã xuất hiện ở Cloud. Xác minh option trong plan, pre-migration report và effective settings ở đích.

PR comments/tasks có thể được flatten; review team phải kiểm tra một tập PR đại diện, bao gồm comments cũ/outdated comments.

### 10.2. Data Center → Data Center bằng Data Center Migration export/import

Data Center Migration tool phục vụ hợp nhất nhiều instance, chuyển từ Server sang Data Center hoặc chọn lọc export/import project và repository giữa các Data Center instances.

Theo tài liệu 10.4, các dữ liệu được liệt kê hỗ trợ gồm:

- Git repositories on disk.
- PR metadata, PR user info, comments, attachments và file comments.
- Project description và project permissions (user/group/public/default).
- Repository default branch.
- Forks.
- LFS enabled flag.
- Repository permissions (user/group/public).
- Git hooks on disk.

Các dữ liệu không nằm trong danh sách hỗ trợ, cần chuyển hoặc tái tạo riêng:

- Git LFS objects.
- Access keys và HTTP access tokens.
- Webhooks.
- Default reviewers và default tasks.
- Merge strategies và merge checks.
- Repository hooks/plugins.
- Branching model và branch permissions.
- Commit comments và commit file comments.
- PR tasks/likes/reactions theo bảng unsupported.
- Linked Jira issues.
- Build statuses.
- Watchers.
- Third-party plugins và dữ liệu plugin.

Không nhầm **Git hooks on disk** (được liệt kê trong entities) với **repository hooks/plugins** (không được migrate). LFS enabled flag có thể được giữ nhưng LFS objects vẫn cần migration riêng.

### 10.3. Data Center → máy chủ khác, cùng một cài đặt

Đây là bài toán chuyển application/data, không phải chỉ import repository:

- Database và dữ liệu cấu hình.
- BITBUCKET_HOME, bao gồm Git repositories, logs, plugins, SSH fingerprints, temporary files và caches.
- Installation directory.
- BITBUCKET_HOME environment variable.
- bitbucket.properties và database connection parameters.
- OS-level permissions, hook executable bits và filesystem ownership.
- Network, certificates, reverse proxy, base URL và external directory connectivity.

Atlassian yêu cầu dừng Bitbucket, tạo archive home directory, copy sang máy mới, dùng cùng version hoặc installation tương ứng, cập nhật BITBUCKET_HOME và cấu hình DB nếu cần. Trước cutover phải ngăn user cập nhật dữ liệu trên nguồn.

## 11. Bảng đối chiếu migration coverage

| Đối tượng | BCMA → Cloud | Data Center Migration → DC | Host move |
| --- | --- | --- | --- |
| Git commits/branches/tags | Có | Có | Có, qua home/repository storage |
| PR metadata | Có | Có | Có, qua DB/home |
| PR comments | Có, hiển thị có thể khác | Có | Có |
| PR attachments | Không | Có trong entities | Có trong dữ liệu home/DB liên quan |
| Fork association | Có thể mất association | Fork hierarchy được hỗ trợ | Giữ nếu chuyển đủ dữ liệu |
| Git LFS objects | Manual | Manual | Cần chuyển storage tương ứng |
| Users | Có lựa chọn migrate | User directory không được migrate như data; map username | Giữ theo database/directory config |
| Groups | Có điều kiện theo workspace | Dùng directory ở đích; kiểm tra mapping | Giữ theo database/directory |
| Project/repo permissions | Có điều kiện theo workspace/plan | Có | Có |
| Branch permissions | Tùy chọn/plan; phải xác minh | Không | Có |
| Webhooks | Không | Không | Có trong cùng cấu hình nếu home/DB đủ |
| Default reviewers | Không | Không | Có |
| Merge checks | Không | Không | Có |
| Build statuses | Không | Không | Có |
| Access keys/tokens | Không | Không | Có nếu thuộc data/config được giữ; xác minh credential store |
| Marketplace app data | Không | Không | Plugin/data có thể được chuyển cùng home/DB, nhưng phải kiểm tra tương thích |
| Pipeline variables/secrets | Recreate/verify | Recreate/verify theo môi trường | Giữ nếu được lưu trong data/config và secret store còn truy cập |
| Runners | Recreate/register/verify | Recreate/verify | Kiểm tra runner host/registration và network |
| Jira links | Reconfigure/verify | Không migrate linked Jira issues | Giữ nếu app links/config/database vẫn hợp lệ |

Bảng là bản tóm tắt lập kế hoạch, không phải cam kết kỹ thuật cho mọi version. Luôn so sánh với migration report và tài liệu version cụ thể.

## 12. Pre-migration checks cho Cloud

### 12.1. Điều kiện và workspace

BCMA yêu cầu Bitbucket Server/Data Center version **7.0 trở lên** theo tài liệu hướng dẫn cài đặt. Trước khi tạo plan:

- Cài bản BCMA mới nhất được hỗ trợ.
- Tạo hoặc chọn workspace Cloud phù hợp.
- Ưu tiên workspace thuộc Atlassian organization nếu cần quản trị users/groups/permissions.
- Xác nhận Standard hoặc Premium plan theo yêu cầu preflight hiện hành.
- Không dùng personal default workspace của từng user làm workspace chung.
- Nếu source ở sau firewall, cho phép domain/network cần thiết để BCMA kết nối.
- Chỉ chạy một migration plan tại một thời điểm; Atlassian ghi nhận chạy đồng thời nhiều migration có thể làm migration thất bại.

### 12.2. Những lỗi preflight BCMA kiểm tra

Theo tài liệu hiện hành, BCMA kiểm tra:

- Đang dùng phiên bản migration assistant mới nhất.
- Workspace và plan phù hợp.
- Workspace có trong Atlassian Administration khi cần.
- Active users có email hợp lệ và duy nhất.
- Project metadata hợp lệ (độ dài, format, ký tự).
- Repository còn tồn tại ở source.
- Repository nằm trong giới hạn kích thước Cloud hiện hành.
- Repository name/slug không trùng và hợp lệ.

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Green/pass | Check đạt | Lưu evidence |
| Warning | Có thể tiếp tục nhưng tồn tại rủi ro | Xác định owner, impact và mitigation |
| Error/blocker | Không thể chạy migration cho đến khi xử lý | Sửa lỗi, refresh checks và xác minh lại |

Không bỏ qua warning chỉ vì nút Run vẫn khả dụng. Mỗi warning phải có disposition, người chấp thuận và kế hoạch xử lý.

### 12.3. Repository name và slug

Server có thể có nhiều repositories trùng tên hoặc slug; Cloud yêu cầu tên/slug repository duy nhất trong workspace.

~~~text
Source project A / orders-api
Source project B / orders-api
Source project C / payments-api

Target workspace:
  orders-api already exists

Required decision:
  rename one repository before migration
  or map it to an existing target repository only after ownership review
~~~

Ghi mapping source project/repo → target project/repo trước khi chạy migration. Không dùng rename tạm thời mà không cập nhật links, scripts và consumers.

### 12.4. Forks, personal repositories và open PRs

- Xử lý PR đang mở từ forks trước khi chuyển Cloud.
- Migrate forked repository không đảm bảo giữ fork association.
- Chuyển personal repositories vào project thông thường trước nếu muốn migrate.
- Hoàn tất hoặc đóng PR đang mở theo quyết định của owner.
- Lưu danh sách PR/branch cần tiếp tục ở Cloud.
- Kiểm tra source branch tồn tại sau khi chuyển.

## 13. Pre-migration checks cho Data Center

### 13.1. Data Center Migration export/import

Trước export:

- Kiểm tra target/source versions và compatibility.
- Dùng preview REST endpoint để xem phạm vi export.
- Kiểm tra project name conflicts; project trùng key/name có thể bị rename khi import.
- Kiểm tra repository names trong personal projects.
- Tính dung lượng đĩa cho export; tài liệu nêu dung lượng cần trong export xấp xỉ Git data và attachments, cộng thêm space cho Elasticsearch và database.
- Ước lượng export/import duration theo dataset, load và traffic; import còn có indexing/validation nên thường lâu hơn export.
- Xác nhận source và destination cùng user directory hoặc có username mapping được kiểm soát.
- Kiểm tra plugin/custom data và danh sách cấu hình phải recreate.
- Lập kế hoạch LFS export/import riêng.

### 13.2. User directory và username

Permissions trên project/repository được map theo username. Nếu source/destination không cùng directory:

- Username có thể không tồn tại ở đích.
- Permissions có thể không được áp dụng.
- Cùng username có thể đại diện cho hai người khác nhau.
- Người không đúng có thể nhận quyền truy cập.

Hãy so sánh directory ID, username, group membership và status trước import. Nếu không thể dùng cùng directory, phải có mapping đã được IAM phê duyệt và test quyền bằng account đại diện.

### 13.3. Xung đột project

Tài liệu Data Center Migration nêu nếu project name đã được dùng ở destination, project import có thể được đổi tên. Vì project key/name được tham chiếu từ URL, API, scripts và links, cần:

1. Inventory project names/keys ở cả hai instance.
2. Đặt mapping đích.
3. Cập nhật scripts/links có liên quan.
4. Kiểm tra import warnings.
5. Xác minh target project và repositories sau import.

### 13.4. Preflight chuyển máy chủ

Với host move, kiểm tra supported OS/database/hardware, disk capacity/filesystem/permissions, backup/restore database, archive/copy BITBUCKET_HOME, application version/license, bitbucket.properties, DNS/TLS/reverse proxy/SSH/base URL, local System Administrator account, outage và rollback plan.

## 14. Thiết kế inventory workbook/CSV

### 14.1. Cấu trúc sheet đề xuất

| Sheet | Mục đích |
| --- | --- |
| 00-Scope | Source/target, owners, dates, RACI |
| 01-Projects | Project catalog và mapping |
| 02-Repositories | Repo catalog, size, owner, disposition |
| 03-Git-Refs | Branches, tags, default branch |
| 04-Forks-LFS | Fork graph, LFS, submodules |
| 05-Pull-Requests | PRs, status, reviewers, attachments |
| 06-Users | User identity, email, active state |
| 07-Groups | Groups, members, directory, duplicate names |
| 08-Permissions | Global/project/repo/branch permissions |
| 09-Integrations | Webhooks, Jira, Bamboo, CI, apps |
| 10-Credentials | Credential metadata only, no secret values |
| 11-Platform | Database, home, storage, OS, network |
| 12-Gaps | Source/target feature differences |
| 13-Preflight | BCMA/DC checks, warning, blocker |
| 14-Test-Cases | Rehearsal and acceptance evidence |
| 15-Cutover | Freeze, delta, DNS, communication, rollback |
| 16-Post-Migration | Reconciliation and sign-off |

### 14.2. Các cột chung cho inventory

~~~csv
object_type,source_id,source_name,source_scope,owner,criticality,source_state,target_id,target_name,target_owner,disposition,validation_method,evidence_uri,status,exception_id,reviewed_at
repository,repo-101,orders-api,CORE,team-orders,Critical,,orders-api,orders-api,team-orders,Migrate,Git refs and PR audit,,Pending,,
group,grp-20,core-dev,Global,iam-team,High,,core-dev,core-dev,iam-team,Map,Membership and permission diff,,Pending,,
webhook,wh-77,build-trigger,orders-api,ci-team,High,,,ci-team,Recreate,Test delivery and consumer logs,,Pending,,
~~~

Các giá trị disposition gợi ý: Migrate, Map, Recreate, Replace, Archive, Retire, Manual transfer và Exception.

### 14.3. Repository inventory mẫu

~~~csv
project_key,repo_slug,repo_owner,default_branch,git_size,lfs_size,branches,tags,forks,open_prs,submodules,webhooks,branch_rules,merge_checks,ci_system,disposition
CORE,orders-api,team-orders,main,1.2GB,4GB,42,18,3,6,2,2,4,5,Jenkins,Migrate
CORE,legacy-importer,team-data,master,650MB,0,12,7,0,0,0,1,2,2,Bamboo,Archive
~~~

Không dùng số liệu ví dụ làm ngưỡng migration. Dung lượng thực tế phải lấy từ source và so với giới hạn target hiện hành.

### 14.4. Permission inventory mẫu

~~~csv
scope,project,repository,identity_type,identity,permission,branch_matcher,restriction,exemption,owner
Project,CORE,,Group,core-dev,Write,,,No,core-lead
Repository,CORE,orders-api,Group,release-managers,Write,release/**,Prevent branch creation,Yes,release-owner
Repository,CORE,orders-api,User,user-a,Admin,,,No,repo-owner
~~~

### 14.5. Integration inventory mẫu

~~~csv
integration_id,source_scope,type,consumer,events,auth_type,secret_reference,network_dependency,target_action,owner,test_case
wh-77,orders-api,Webhook,Jenkins,repo:push,Shared secret,vault/bitbucket/wh77,Internal DNS,Recreate,ci-webhook-01,ci-team
ci-12,CORE,Build status,Jenkins,commit status,Service account,vault/ci/bitbucket,HTTPS,Reconfigure,build-key-map,platform-team
app-4,Global,Marketplace plugin,Security scanner,PR update,OAuth,vault/scanner/oauth,Outbound HTTPS,Replace,app-assessment,security-team
~~~

### 14.6. Trạng thái và bằng chứng

| Status | Ý nghĩa |
| --- | --- |
| Not started | Chưa kiểm kê |
| Inventory complete | Đã ghi nhận nguồn |
| Mapping complete | Đã xác định đích/disposition |
| Ready | Có owner, evidence và kế hoạch |
| Blocked | Có blocker chưa xử lý |
| Rehearsed | Đã test migration |
| Verified | Đã kiểm tra trên đích |
| Accepted | Owner ký xác nhận |
| Retired | Đã archive/retire theo quyết định |

Evidence có thể là export report, API response đã redact, screenshot, log, test result hoặc approval ticket. Không đính kèm secret values.

## 15. Kiểm kê bằng REST API và công cụ đọc

### 15.1. Quy tắc sử dụng API

Dùng API để thu thập metadata khi inventory lớn. Trước khi gọi, xác định API version của instance; dùng tài khoản read-only hoặc scope tối thiểu; xử lý pagination; ghi source base URL và timestamp; redact usernames/PII nếu báo cáo chia sẻ rộng; không ghi credentials vào shell history, URL, Git hoặc logs; không dùng POST/PUT/DELETE khi chỉ kiểm kê.

### 15.2. Các nhóm API nên kiểm tra

| Nhóm dữ liệu | Nội dung |
| --- | --- |
| Projects | Project keys, names, descriptions |
| Repositories | IDs, slugs, project mapping, sizes nếu endpoint hỗ trợ |
| Branches/tags | Refs và default branch |
| Permissions | Global/project/repository access |
| Branch restrictions | Matchers, restrictions, exemptions |
| Pull requests | Status, authors, reviewers, comments |
| Webhooks | URLs, events, enabled state |
| Build statuses | Build keys, states, commit associations |
| Required builds/merge checks | Conditions và enforcement |
| Users/groups | Directory identities và membership |
| Apps/plugins | Installed apps và version inventory |

Tên endpoint và quyền cần thiết khác nhau theo version. Dùng REST API documentation tương ứng với phiên bản nguồn; không copy endpoint của Cloud sang Data Center hoặc ngược lại.

### 15.3. Không đọc secret từ endpoint chỉ để inventory

Nếu endpoint trả token hoặc credential metadata, chỉ ghi reference/ID và scope. Giá trị secret phải ở secret manager; không đưa vào CSV hoặc export report được chia sẻ.

## 16. Đánh giá rủi ro và quyết định disposition

### 16.1. Risk register

| Rủi ro | Tác động | Cách phát hiện | Mitigation |
| --- | --- | --- | --- |
| Repo slug trùng | Migration fail hoặc mapping sai | Name/slug diff | Rename có mapping |
| Email user invalid/duplicate | User inactive hoặc identity mismatch | BCMA preflight/IAM report | Fix/verify domain and account |
| Group trùng tên, khác membership | Quyền bị mở rộng | Membership diff | Rename/merge có approval |
| User directory khác | Permission map sai | Username/Directory comparison | Shared directory hoặc mapping được duyệt |
| Fork association mất | PR workflow bị ảnh hưởng | Fork graph + open PR list | Close/merge PR từ forks trước |
| LFS chưa chuyển | Build thiếu assets | LFS inventory | Manual LFS transfer and verify |
| Submodule URL cũ | Build/checkout fail | .gitmodules audit | Update URL and credentials |
| Webhook endpoint cũ | CI/automation không chạy | Webhook inventory | Recreate, test delivery |
| Marketplace app data mất | Thiếu workflow/data | App assessment | Vendor export/import hoặc replacement |
| Branch rules không có ở đích | Direct push hoặc policy gap | Permission diff | Recreate and negative-test |
| Build status không có | PR checks không hoạt động | Build key/status inventory | Reconnect CI and republish |
| Secret hết hạn/không hợp lệ | Pipeline/deploy fail | Credential metadata review | Rotate/reissue |
| Project name conflict | URL/API mapping thay đổi | Source/target project diff | Rename/mapping |
| Database/home backup không nhất quán | Instance không khởi động hoặc data loss | Restore rehearsal | Coordinated backup and freeze |
| Disk không đủ | Export/import thất bại | Capacity report | Expand disk and retest |
| Source vẫn nhận writes | Delta bị mất | Freeze validation | Restrict writes and communicate |

### 16.2. Quyết định giữ, chuyển, thay thế hay retire

Với từng object:

- **Migrate:** công cụ đích chuyển trực tiếp và có bằng chứng.
- **Manual transfer:** cần quy trình riêng, ví dụ Git LFS.
- **Recreate:** cấu hình cần tạo lại, ví dụ webhooks, merge checks, runners.
- **Replace:** app/integration cũ được thay bằng Cloud app hoặc service mới.
- **Archive:** giữ read-only hoặc export để tham chiếu.
- **Retire:** không còn cần, có approval.
- **Exception:** chấp nhận rủi ro có thời hạn và owner.

Không để trường disposition trống. Một đối tượng chưa biết xử lý thế nào là blocker của planning, không phải “mặc định migrate”.

## 17. Rehearsal và test migration

### 17.1. Mục tiêu rehearsal

Rehearsal xác minh công cụ kết nối được source và target, phạm vi export/import đúng, dữ liệu và permissions có thể đối chiếu, gap đã biết có phương án xử lý, thời gian migration/downtime thực tế, UAT có thể chạy và rollback có thể thực hiện trong thời gian chấp nhận.

Atlassian khuyến nghị chạy thử trong testing/staging site hoặc Cloud migration trial để phát hiện lỗi, xác thực dữ liệu và xây timeline trước production migration.

### 17.2. Chọn sample đại diện

Không chỉ thử một repository nhỏ. Chọn repo nhỏ/lớn/nhiều branches/tags, repo dùng Git LFS, repo có submodules, repo có forks/open PRs, repo có nhiều groups/permissions, repo có branch restrictions/merge checks, repo có webhooks/CI, repo dùng Marketplace app/custom plugin và repo critical có deployment pipeline.

### 17.3. Test cases

| ID | Kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| MIG-01 | Repo name/slug mapping | Unique, đúng project |
| MIG-02 | Commit count/HEAD | Khớp baseline theo refs |
| MIG-03 | Branch/tag refs | Refs cần thiết tồn tại |
| MIG-04 | Git LFS | Objects truy cập được |
| MIG-05 | Submodules | Checkout thành công |
| MIG-06 | PR history | PR sample, comments và status đúng |
| MIG-07 | User mapping | Author/reviewer được nhận diện |
| MIG-08 | Group membership | Không có quyền tăng ngoài dự kiến |
| MIG-09 | Repository permissions | Positive và negative tests đúng |
| MIG-10 | Branch restrictions | Direct push/force push bị chặn đúng |
| MIG-11 | Merge checks | PR không đạt điều kiện bị block |
| MIG-12 | Webhooks | Event đến consumer, response đúng |
| MIG-13 | CI build | Build đúng commit và status được publish |
| MIG-14 | Pipeline secrets | Secret reference có hiệu lực, không lộ log |
| MIG-15 | Runner | Job chạy trên runner đúng |
| MIG-16 | Jira links | Issue/commit/PR links đúng |
| MIG-17 | Apps/plugins | Tính năng thay thế hoạt động |
| MIG-18 | Audit | Sự kiện quan trọng được ghi nhận |
| MIG-19 | Performance | Clone/fetch/build trong ngưỡng |
| MIG-20 | User acceptance | Owner xác nhận workflow |

### 17.4. Reconcile số lượng và mẫu dữ liệu

So sánh project count, repository count, Git branches/tags/commits theo từng repo, PR count theo trạng thái, user/group mapping count, permission rules count và effective access, webhook/integration count, LFS object count/size, build key/CI coverage và exception count.

Số lượng khớp không đồng nghĩa nội dung khớp. Lấy sample theo repository critical và kiểm tra commits, file, PR comments, user identity, permission và pipeline end-to-end.

## 18. Cutover planning và freeze

### 18.1. Chuẩn bị trước cutover

- Chốt inventory và scope.
- Chốt mapping project/repository/user/group.
- Fix preflight blockers.
- Rehearse và ký acceptance.
- Xác nhận backup/restore.
- Chuẩn bị target workspace/instance và admins.
- Chuẩn bị secrets/keys mới.
- Recreate webhook/CI/app configuration.
- Chuẩn bị user communication và help desk.
- Xác định freeze window, DNS/base URL và rollback authority.
- Chỉ định người xác nhận Git, PR, permissions, CI và security.

### 18.2. Freeze source writes

Trước migration production:

1. Thông báo thời gian freeze và hành vi bị ảnh hưởng.
2. Yêu cầu developer push/merge công việc đang dở trước freeze.
3. Hoàn tất hoặc đóng PR theo migration plan.
4. Ngừng automation tạo branch, tag, PR hoặc push.
5. Ngăn writes trên source trong thời gian export/import cuối.
6. Ghi timestamp và trạng thái freeze.
7. Xác minh không có write mới.
8. Chạy migration.
9. Thực hiện delta/reconciliation nếu công cụ và kế hoạch hỗ trợ.
10. Không mở source writes cho đến khi quyết định cutover/rollback được phê duyệt.

Atlassian khuyến nghị khóa source hoặc nhắc người dùng không thay đổi trong migration window để tránh dữ liệu source và target lệch nhau.

### 18.3. Một migration plan tại một thời điểm

Với BCMA, Atlassian nêu không nên chạy nhiều migrations đồng thời vì có known issue có thể khiến migration fail.

Nếu migration bị Stop/Failed:

- Kiểm tra destination đã có repository nào được migrate một phần.
- Không tự động chạy lại plan mà không đọc migration details.
- Khi retry, xác định có cần xóa repositories đã được tạo dở ở đích hay không.
- Nếu dữ liệu ở đích đã được chỉnh sửa sau lần chạy trước, không xóa tùy tiện.
- Ghi rõ retry plan và owner phê duyệt.

BCMA có thể hoàn thành với trạng thái “Success with errors”; cần kiểm tra dữ liệu thực tế và log lỗi, không chỉ nhìn trạng thái hoàn thành.

## 19. Post-migration acceptance

### 19.1. Repository acceptance

- Repository tồn tại đúng project/slug.
- Default branch đúng.
- Commits/branches/tags cần thiết có mặt.
- Clone/fetch hoạt động.
- LFS objects có thể tải.
- Submodules checkout được.
- Fork/PR workflow đúng với target.
- Repository visibility đúng.

### 19.2. Identity and permissions acceptance

- Users có thể đăng nhập bằng phương thức được hỗ trợ.
- Groups và membership đúng.
- Admins/service accounts đúng owner.
- Developer chỉ có quyền cần thiết.
- User bị revoke không còn truy cập.
- Direct push bị chặn trên protected branches.
- PR review/merge checks hoạt động.
- Access keys/tokens được cấp lại và rotation hoàn tất.

### 19.3. Integration acceptance

- Webhook event đến đúng consumer.
- CI build chạy trên đúng commit.
- Build status gắn với commit/PR.
- Pipeline variables/deployment environments hoạt động.
- Runners online và thực thi job.
- Jira/Bamboo links và notifications hoạt động.
- Marketplace/custom apps được thay thế hoặc xác nhận không còn cần.
- Monitoring, audit và alerting hoạt động.

### 19.4. Sign-off matrix

| Owner | Xác nhận |
| --- | --- |
| Repository owner | Git data, PRs, branches, tags, LFS, submodules |
| IAM owner | Users, groups, directories, permissions |
| Security owner | Access, secrets, compliance, audit |
| CI/Platform owner | Pipelines, webhooks, runners, build status |
| Project owner | Workflow, reviewers, merge policy |
| Migration lead | Scope, reconciliation, exceptions, cutover |
| Business owner | Chấp nhận hoạt động và thời điểm retire source |

## 20. Rollback và source retirement

### 20.1. Định nghĩa rollback trước khi migration

Rollback plan cần chỉ rõ trigger rollback, người ra quyết định, source instance còn nguyên vẹn đến khi nào, source có bị writes trở lại không, target có phát sinh commits mới chưa, cách xử lý divergence nếu target đã nhận writes, DNS/base URL/links sẽ quay lại ra sao, secrets/tokens cần revoke hoặc rotate, data được tạo ở target sẽ được bảo toàn thế nào và RTO/RPO.

Không xem rollback là đổi DNS đơn giản nếu target đã nhận commits, PRs hoặc deployments mới.

### 20.2. Không xóa nguồn ngay sau cutover

Giữ source theo retention/contract và quyết định của tổ chức: có thể đặt read-only; giữ backup đã kiểm tra restore; giữ export evidence/migration reports; giữ audit logs theo retention policy; chỉ retire khi business, Security và platform owner ký xác nhận; ghi ngày, người phê duyệt và phương thức xóa/retire.

## 21. Tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| BCMA báo active user email invalid | Email sai, trùng hoặc chưa xác minh | Sửa/verify identity và refresh preflight |
| Repository không qua preflight | Slug trùng, project metadata sai hoặc vượt Cloud size limit | Rename, sửa metadata, xử lý size |
| Cloud group có thêm member ngoài dự kiến | Group trùng tên được hợp nhất | So sánh membership và rà soát app access |
| User có quyền ngoài dự kiến | Permission/group mapping quá rộng | Review effective permissions, revoke excess access |
| Branch restriction không có ở Cloud | Không migrate hoặc plan không hỗ trợ option | Recreate, test direct push |
| LFS file trả pointer nhưng không tải được | LFS objects chưa chuyển hoặc auth sai | Chuyển LFS riêng, kiểm tra credential |
| Submodule clone fail | URL source cũ hoặc auth không còn hợp lệ | Sửa .gitmodules, provision access |
| PR từ fork mất parent association | BCMA migrate fork như repo độc lập | Merge/close PR từ forks trước; xử lý mapping |
| Webhook không trigger CI | Webhook settings không migrate | Recreate webhook, test delivery |
| Build status thiếu | CI không publish vào target commit | Cấu hình integration/build key mới |
| Default reviewers bị mất | Repo settings không migrate | Recreate reviewer rules |
| Merge checks không hoạt động | Policy không migrate | Recreate và test negative PR |
| Marketplace app data không có | App data nằm ngoài migration scope | Vendor export/import hoặc replacement |
| DC import không map permissions | User directory khác hoặc username missing | Đồng bộ directory/username trước import |
| DC import cấp quyền sai user | Same username nhưng identity khác | Verify unique identity mapping trước import |
| DC project bị rename | Project name conflict | Map key/name, cập nhật links và scripts |
| Export/import thiếu LFS | LFS objects là migration riêng | Chạy LFS migration và verify |
| Host move không khởi động | BITBUCKET_HOME/DB/config sai | Kiểm tra properties, permissions, DB và logs |
| Hook không chạy sau Windows→Linux | Executable bits không được giữ | Restore executable permission theo hướng dẫn |
| BCMA Success with errors | Một số entity migrate lỗi | Đọc details, kiểm tra target và tạo retry plan |
| Retry báo Invalid repository | Destination còn repo từ lần chạy trước | Kiểm tra trạng thái và xử lý partial destination có kiểm soát |
| Pipeline secret fail sau cutover | Secret/runner config không được recreate | Provision qua secret manager, test runner |
| Developer push vào source sau freeze | Freeze chưa được enforce | Stop writes, đánh giá delta và chạy reconciliation |

## 22. Bài thực hành A — Kiểm kê một project trước khi chuyển Cloud

**Chỉ dùng dữ liệu giả lập hoặc sandbox được cấp phép.**

### Bối cảnh

~~~text
Source: Bitbucket Data Center
Target: Bitbucket Cloud workspace thuộc Atlassian organization

Project: CORE
Repositories:
  orders-api
  payments-api
  customer-profile

Identity:
  85 active users
  12 inactive users
  9 groups
  3 groups đã tồn tại trên Cloud với cùng tên

Integrations:
  4 webhooks
  Jenkins
  2 repositories dùng Git LFS
  1 Marketplace security plugin
  2 open PRs từ forks
~~~

### Nhiệm vụ

1. Lập repository inventory cho ba repositories.
2. Lập danh sách users/groups và mapping.
3. Phát hiện group trùng tên và đề xuất cách tránh permission escalation.
4. Ghi project/repo/branch permissions.
5. Liệt kê webhook, CI build keys, LFS objects và Marketplace app data.
6. Đối chiếu BCMA what-is/what-isn't migrated.
7. Đánh dấu dữ liệu cần manual transfer/recreate.
8. Xác định PR nào cần merge/close trước migration.
9. Lập preflight blockers/warnings.
10. Tạo acceptance test sau migration.

### Tiêu chí đạt

- Không giả định Git migration chuyển LFS/webhooks/merge checks.
- Có mapping users/groups rõ ràng.
- Group collision được Security/IAM review.
- PR từ forks được xử lý.
- Có owner cho từng manual transfer.

## 23. Bài thực hành B — Kiểm kê Data Center sang Data Center

### Bối cảnh

~~~text
Source DC: bitbucket-source
Target DC: bitbucket-target

Projects:
  CORE
  PAYMENTS
  LEGACY

Directory:
  Source uses LDAP-A
  Target uses LDAP-B

Data:
  220 repositories
  35 GB Git data
  14 GB Git LFS
  600 open/closed PRs
  7 Marketplace plugins
~~~

### Nhiệm vụ

1. Chọn Data Center Migration export/import phù hợp.
2. Dùng preview để xác định scope.
3. Kiểm tra project name conflicts và repository mapping.
4. Xác định cách map users giữa LDAP-A và LDAP-B.
5. Giải thích rủi ro cùng username nhưng khác identity.
6. Liệt kê dữ liệu được migrate và không migrate.
7. Lập kế hoạch LFS migration riêng.
8. Lập danh sách webhook, access keys, tokens, branch permissions, merge checks cần recreate.
9. Tính disk space cho export, Elasticsearch và DB.
10. Tạo rehearsal plan và rollback.

### Tiêu chí đạt

- Biết permissions map theo username.
- Không cho rằng Data Center Migration tự migrate users/groups identity hoặc LFS objects.
- Tách Git hooks on disk khỏi repository hooks/plugins.
- Có phương án cho plugin data và các setting không hỗ trợ.

## 24. Bài thực hành C — Chuyển Data Center sang máy chủ mới

### Bối cảnh

~~~text
Current:
  Bitbucket Data Center on Windows
  External database on host db-old
  BITBUCKET_HOME on storage-old
  Reverse proxy and HTTPS

Target:
  Linux host
  New supported database host
  storage-new
  Same Bitbucket version for the move
~~~

### Nhiệm vụ

1. Inventory OS, database, hardware và filesystem support.
2. Inventory BITBUCKET_HOME, repository data, plugins, logs, SSH fingerprints và caches.
3. Lập backup/restore rehearsal cho database và home.
4. Xác định local System Administrator account.
5. Xác định cách ngăn source writes.
6. Lập thứ tự dừng app, copy archive, cài app và cập nhật BITBUCKET_HOME.
7. Xác định bitbucket.properties/database connection changes.
8. Kiểm tra hook executable permissions khi chuyển Windows sang Linux.
9. Test base URL, DNS, TLS, SSH, reverse proxy và external directory.
10. Đặt điều kiện rollback và giữ source.

### Tiêu chí đạt

- Không trộn migration logic sang Cloud với host move.
- Có backup và outage plan.
- Dùng version tương ứng trong lúc chuyển.
- Kiểm tra file permissions và database config.

## 25. Câu hỏi tự kiểm tra

1. Vì sao clone Git đầy đủ chưa đủ để xem migration hoàn tất?
2. Ba hướng migration chính trong bài là gì?
3. Repository inventory cần những trường nào?
4. Git object database khác Git LFS như thế nào?
5. Vì sao phải kiểm kê submodules?
6. BCMA migrate những loại PR data nào?
7. BCMA có chuyển Git LFS objects tự động không?
8. Fork association có được giữ khi migrate sang Cloud không?
9. Vì sao cần xử lý PR đang mở từ forks?
10. Cloud yêu cầu gì với repository name/slug?
11. BCMA preflight kiểm tra những gì?
12. Warning khác blocker như thế nào?
13. BCMA yêu cầu version source tối thiểu nào theo tài liệu hướng dẫn?
14. Vì sao chỉ chạy một migration plan tại một thời điểm?
15. Group trùng tên trên Cloud có thể gây rủi ro gì?
16. Khi đang sync groups qua IdP, nên cân nhắc lựa chọn nào trong BCMA?
17. User và group migration có điều kiện workspace nào?
18. Permission migration của BCMA bao gồm những lớp nào khi được hỗ trợ?
19. Vì sao không được đưa token/password vào inventory?
20. Webhook có được BCMA migrate không?
21. Pipeline YAML khác Pipelines variables/secrets như thế nào?
22. Marketplace app data có được BCMA migrate không?
23. Data Center Migration export/import hỗ trợ những loại Git/PR data nào?
24. Data Center Migration có migrate Git LFS objects không?
25. Data Center Migration có migrate branch permissions và merge checks không?
26. Vì sao source và target nên dùng cùng user directory khi DC export/import?
27. Permissions của Data Center Migration được map theo thuộc tính nào?
28. Điều gì xảy ra nếu cùng username nhưng là hai người khác nhau?
29. Khi chuyển host, BITBUCKET_HOME chứa những dữ liệu gì?
30. Vì sao cần local System Administrator account?
31. Khi chuyển Windows sang Linux/Mac cần kiểm tra quyền gì trên hooks?
32. Vì sao phải ngăn source writes trong cutover?
33. Rehearsal giúp xác định điều gì?
34. Vì sao số lượng repository khớp chưa đủ chứng minh data integrity?
35. Những điều kiện nào cần đạt trước khi retire source?
36. Khi BCMA Success with errors, cần làm gì?
37. Vì sao phải inventory webhooks và build statuses riêng?
38. Disposition Manual transfer khác Recreate như thế nào?
39. Rollback có thể phức tạp ra sao nếu target đã nhận writes?
40. Ai phải sign-off permission/security acceptance?

### Gợi ý đáp án trọng tâm

- **Câu 1:** Permissions, users, LFS, integrations, secrets, PR workflow và settings có thể không được chuyển.
- **Câu 2:** Data Center → Cloud, Data Center → Data Center, Data Center → máy chủ mới.
- **Câu 4:** Git object database chứa commits/trees/blobs; LFS lưu binary objects ngoài Git.
- **Câu 7:** Không, cần manual transfer.
- **Câu 8:** Repository có thể migrate nhưng mất fork association.
- **Câu 10:** Cloud cần repository names/slugs duy nhất.
- **Câu 12:** Warning có thể tiếp tục sau review; blocker phải xử lý trước Run.
- **Câu 14:** BCMA ghi nhận nhiều migration đồng thời có thể gây fail.
- **Câu 15:** Membership hợp nhất có thể cấp quyền/product access ngoài dự kiến.
- **Câu 16:** Không migrate groups và migrate permissions cho users/groups nếu phù hợp hướng dẫn IdP.
- **Câu 19:** Tránh lộ credential; chỉ lưu reference, owner và scope.
- **Câu 20:** Không.
- **Câu 23:** Git data, PR metadata/comments/attachments/file comments và một số project/repo settings được liệt kê.
- **Câu 24:** Không, LFS objects cần quy trình riêng.
- **Câu 25:** Không, các setting đó nằm trong danh sách không migrate.
- **Câu 26:** Vì permissions map theo username.
- **Câu 28:** Quyền có thể được cấp nhầm cho identity khác.
- **Câu 29:** Git repositories/data directories, logs, plugins, SSH fingerprints, temporary files và caches.
- **Câu 30:** Tránh bị khóa khỏi instance khi external directory chưa hoạt động.
- **Câu 31:** Executable file permissions trên git-hooks và repository hooks.
- **Câu 32:** Tránh source và target phát sinh dữ liệu khác nhau trong quá trình migration.
- **Câu 34:** Nội dung refs, LFS, PR, permissions và integrations vẫn có thể sai.
- **Câu 36:** Đọc lỗi, kiểm tra target, quyết định retry và không bỏ qua partial data.
- **Câu 39:** Target có thể có commits/PR mới; quay lại source cần reconcile divergence.
- **Câu 40:** IAM/Security, repository/project owners và migration lead theo RACI.

## 26. Checklist trước khi phê duyệt migration

### Scope và ownership

- [ ] Đã xác định rõ source, target, migration path và version.
- [ ] Đã xác định projects/repositories trong scope.
- [ ] Có owner cho mỗi project/repository.
- [ ] Có RACI, change window, freeze window và rollback authority.
- [ ] Có disposition cho mọi object: migrate, map, recreate, replace, archive, retire hoặc exception.

### Repository và Git

- [ ] Đã kiểm kê project keys, repository names/slugs và owner.
- [ ] Đã kiểm tra repository name/slug collision.
- [ ] Đã đo Git size, LFS size và storage requirements.
- [ ] Đã kiểm kê branches, tags, default branch và forks.
- [ ] Đã kiểm kê Git LFS objects và có plan chuyển riêng.
- [ ] Đã kiểm kê submodules và URL/auth.
- [ ] Đã kiểm kê PRs, attachments, comments, tasks và open PRs.
- [ ] Đã xác định personal repos và repo cần archive.

### Users, groups và permissions

- [ ] Active/inactive users đã được phân loại.
- [ ] Email/username/account mapping đã được kiểm tra.
- [ ] External directory/IdP mapping đã được xác nhận.
- [ ] Groups và nested membership đã được export/đối chiếu.
- [ ] Group name collision đã được xử lý.
- [ ] Global/project/repository/branch permissions đã được inventory.
- [ ] Branch exemptions, access keys và service accounts có owner.
- [ ] Permission matrix có positive/negative test.
- [ ] Security/IAM đã review quyền đích.

### Integrations và security

- [ ] Webhooks, consumers, events và secrets đã được inventory.
- [ ] CI systems, build keys, statuses và pipelines đã được inventory.
- [ ] Variables, secrets, deployment environments và runners có kế hoạch recreate.
- [ ] Marketplace apps/custom plugins đã được assess với vendor.
- [ ] Jira/Bamboo/application links đã được mapping.
- [ ] SSH keys, tokens và access keys có rotation/reissue plan.
- [ ] Network, DNS, TLS, proxy và firewall dependencies đã được kiểm tra.
- [ ] Compliance, data residency, retention và audit requirements được đáp ứng.

### Preflight và rehearsal

- [ ] BCMA/Data Center Migration preview đã được review.
- [ ] Tất cả blockers đã được xử lý.
- [ ] Warnings có owner, impact và approval.
- [ ] Disk/DB/storage capacity đủ.
- [ ] Test migration đã chạy trên dataset đại diện.
- [ ] Repository/PR/permission/CI acceptance tests đã pass.
- [ ] Migration duration và downtime đã được đo.
- [ ] Backup/restore hoặc rollback đã được rehearsal.

### Cutover và post-migration

- [ ] Người dùng đã được thông báo.
- [ ] Source write freeze có cách enforce và verify.
- [ ] Migration chỉ chạy theo concurrency policy của công cụ.
- [ ] Target data đã được reconcile.
- [ ] Webhooks/CI/runners/secrets đã được test.
- [ ] Project/repository owners ký acceptance.
- [ ] Security/IAM ký permission acceptance.
- [ ] Source được giữ read-only/backup theo retention.
- [ ] Source chỉ retire sau khi có sign-off.

## Tài liệu Atlassian chính thức

- [Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/): phạm vi dữ liệu Cloud, security/compliance, app assessment, user cleanup, authentication, unique repository names, test migration và cutover planning.
- [Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/): prerequisites, workspace setup, lựa chọn users/groups/permissions, branch permissions, preflight errors/warnings và migration execution.
- [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/): Git/PR data được migrate, dữ liệu không migrate, LFS, fork relationships, submodules, repository settings và Marketplace app data.
- [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/): so sánh phương pháp di chuyển và vai trò BCMA.
- [After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/): review repository data, user permissions và post-migration checks.
- [Bitbucket Data Center 10.4 — Export and import projects and repositories](https://confluence.atlassian.com/bitbucketserver104/export-and-import-projects-and-repositories-1822591900.html): Data Center Migration preview, disk requirements, project conflicts, user directory mapping, entities included/excluded và LFS migration.
- [Bitbucket Data Center 11.0 — Migrating Bitbucket Data Center to another server](https://confluence.atlassian.com/bitbucketserver/migrating-bitbucket-data-center-to-another-server-776640406.html): chuẩn bị, downtime, database, BITBUCKET_HOME, installation, configuration và permissions.
- [Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/bitbucket-cloud-migration-assistant/): tài liệu tổng hợp và roadmap của BCMA.
- [Atlassian Marketplace](https://marketplace.atlassian.com/): kiểm tra app thay thế và phiên bản Cloud/Data Center tương thích.
- [Atlassian Trust Center](https://www.atlassian.com/trust): security, privacy và compliance khi đánh giá Cloud.

> **Ghi nhớ:** Inventory phải trả lời được dữ liệu nào sẽ đi theo công cụ, dữ liệu nào cần chuyển riêng, dữ liệu nào phải tái tạo và ai chịu trách nhiệm xác nhận. Git repositories là lõi, nhưng users, groups, permissions, branch policies, LFS, webhooks, CI, runners, apps và secrets mới quyết định nhóm có thể tiếp tục làm việc an toàn sau cutover hay không. Hãy dùng migration report và rehearsal để kiểm chứng từng giả định trước khi khóa nguồn.
