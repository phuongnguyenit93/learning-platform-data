# Di chuyển từ nền tảng Git khác vào Bitbucket Cloud

> **Mô-đun:** COLLABORATION_BITBUCKET — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Di chuyển.  
> **Phạm vi:** Chuyển repository và quy trình cộng tác từ GitHub, GitLab, Azure DevOps, host Git tự quản lý hoặc Bitbucket Server/Data Center sang Bitbucket Cloud. Nội dung phân biệt chuyển Git data với chuyển cả hệ thống ALM/CI/CD.  
> **Ngày tham chiếu:** 15/12/2026. Giao diện, giới hạn, tính năng BCMA và quota có thể thay đổi; kiểm tra migration preflight report và tài liệu đúng thời điểm thực hiện. Các URL, workspace, repository, token và số liệu trong ví dụ là giả định.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chọn đúng phương pháp chuyển dữ liệu: Bitbucket importer, mirror clone/push, hoặc Bitbucket Cloud Migration Assistant (BCMA).
2. Phân biệt dữ liệu Git (commits, branches, tags) với metadata của nền tảng nguồn (pull requests, issues, reviews, permissions, CI/CD, webhooks).
3. Lập inventory repository, owner, project, branch, tags, forks, submodules, Git LFS, dung lượng và phụ thuộc trước khi di chuyển.
4. Đánh giá giới hạn repository size, file size, Git LFS storage và rủi ro khi history có binary lớn hoặc secret.
5. Dùng mirror clone để giữ Git history, branches và tags khi chuyển giữa các Git hosting services.
6. Di chuyển toàn bộ Git LFS objects riêng biệt và xác minh pointer files có thể tải được trên Bitbucket Cloud.
7. Hiểu dữ liệu BCMA có thể chuyển từ Bitbucket Server/Data Center, bao gồm pull request và lựa chọn user/group/permission/branch settings.
8. Chuẩn bị workspace, project, repository privacy, token, groups và access policies trên Cloud.
9. Chuyển hoặc tái thiết kế branch restrictions, merge checks, default reviewers, webhooks, Jira links, CI variables và deployment environments.
10. Lập kế hoạch freeze, final sync, cutover, smoke tests và rollback.
11. Phân tích lỗi import, LFS, authentication, repository size, branch refs, CI/CD và permission mapping.
12. Hoàn thành bài lab chuyển một repository mẫu, kiểm tra tính toàn vẹn và lập biên bản nghiệm thu.

## 1. Xác định phạm vi di chuyển

“Di chuyển Git sang Bitbucket Cloud” có thể có nghĩa rất khác nhau:

- Chuyển source code cùng toàn bộ commit history.
- Chuyển branches, tags và default branch.
- Chuyển pull requests, comments, reviewers, users và permissions.
- Chuyển issues, wiki, releases, artifacts và packages.
- Chuyển CI/CD, secrets, variables, deployment environments, runners.
- Chuyển webhooks, integrations, branch policies và merge checks.

Một thao tác import Git không tự chuyển toàn bộ hệ thống quản lý phát triển của nền tảng nguồn. Hãy tách phạm vi thành **Git data**, **collaboration metadata**, **identity/access**, **automation/integrations** và **artifacts**.

### 1.1. Chọn phương pháp theo nền tảng nguồn

| Nguồn | Phương pháp thường dùng | Dữ liệu chính có thể chuyển | Việc phải làm riêng |
| --- | --- | --- | --- |
| GitHub | Bitbucket importer hoặc mirror clone/push | Git repository, branches, tags, commits | Pull requests, issues, Actions, secrets, environments, webhooks, rulesets, releases |
| GitLab.com / self-managed | Bitbucket importer hoặc mirror clone/push | Git repository, branches, tags, commits | Merge requests, issues, CI variables, runners, protected branches, webhooks, packages |
| Azure DevOps Repos | Generic Git importer hoặc mirror clone/push qua Git URL | Git repository, branches, tags, commits | Pull requests, work items, pipelines, service connections, policies, variable groups |
| Git server tự quản lý | Generic Git importer hoặc mirror clone/push | Git repository có thể truy cập qua Git service | Identity, reviews, permissions, hooks, CI, artifacts |
| Bitbucket Server/Data Center | **Bitbucket Cloud Migration Assistant (BCMA)** cho migration có metadata; mirror clone/push cho Git-only | BCMA có thể chuyển Git data, PR data, users và một số tùy chọn permission/branch settings | LFS objects, webhooks, Marketplace app data, một số repo/project settings và dữ liệu ngoại lệ |
| Subversion (SVN) | Chuyển SVN history sang Git trước, sau đó import/push | Commit history sau khi chuyển đổi | SVN-specific metadata, review/work item history, CI và permissions |
| Perforce hoặc hệ thống không phải Git | Dùng công cụ chuyển đổi sang Git theo thiết kế riêng | Có thể chuyển file/changeset theo mapping | Phải kiểm chứng author mapping, branch model, labels, review history và metadata |

**Quy tắc chọn nhanh:**

- Nếu chỉ cần đưa code và Git history từ GitHub/GitLab/Azure DevOps vào Cloud, dùng importer hoặc mirror clone/push.
- Nếu cần giữ pull request và user metadata từ Bitbucket Server/Data Center, đánh giá BCMA.
- Nếu cần chuyển issue tracker, CI, packages hoặc review workflows từ nền tảng khác, lập migration stream riêng cho từng loại dữ liệu.
- Nếu có Git LFS, luôn lập workstream riêng cho LFS objects, kể cả khi dùng BCMA.

### 1.2. Importer và mirror clone/push khác nhau thế nào?

**Importer** là luồng giao diện của Bitbucket Cloud. Người dùng tạo repository mới, chọn Import repository, nhập URL, workspace, project, tên và quyền riêng tư. Importer lấy một clone của repository nguồn và host nó trên Bitbucket Cloud.

**Mirror clone/push** cho phép kiểm soát trực tiếp quá trình đồng bộ Git refs:

- Dùng được với nhiều Git hosts nếu có quyền đọc source và ghi destination.
- Có thể kiểm tra, backup và chạy final sync theo maintenance window.
- Giữ Git commit graph, branches và tags theo các refs được push.
- Không tự tạo pull requests, comments, issues, users, groups hoặc pipeline settings.

Importer từ GitHub/GitLab yêu cầu Personal Access Token của nền tảng nguồn để truy cập private repositories. Với self-hosted Git server, dịch vụ Git phải cho phép Bitbucket importer truy cập URL nguồn. Nếu không thể truy cập URL hoặc nguồn không được hỗ trợ, dùng mirror clone/push từ một migration host có quyền kết nối cả hai đầu.

## 2. Xác định dữ liệu nào sẽ được chuyển

### 2.1. Phạm vi Git repository

Một Git repository thông thường chứa:

- Commit objects và parent relationships.
- Branch refs.
- Annotated/lightweight tags.
- File tree và blobs.
- Commit author/committer metadata.
- Commit messages và timestamps.
- Git notes hoặc custom refs nếu được bảo toàn và nền tảng đích cho phép.

Git history lưu author/committer name và email dưới dạng commit metadata. Việc giữ nguyên commit không đồng nghĩa tự động liên kết mọi email với đúng tài khoản Atlassian Cloud. Hãy rà email cũ, email riêng tư/noreply và author mapping để lịch sử hiển thị đúng người nếu cần.

### 2.2. Dữ liệu nền tảng không nằm trong Git

| Dữ liệu | Importer / mirror push từ GitHub, GitLab, Azure DevOps | BCMA từ Bitbucket Server/Data Center |
| --- | --- | --- |
| Commits, branches, tags | Có, theo Git refs được import/push | Có |
| Commit author metadata | Có trong Git objects | Có trong Git objects |
| Pull request / merge request | Không tự chuyển | Có thể chuyển các trường PR được hỗ trợ |
| PR comments và tasks | Không | Có; một số nested comments/tasks có thể được flatten |
| PR attachments và activity feed | Không | Không được chuyển theo danh sách hiện hành |
| Issues / work items | Không | Issue Tracker của Bitbucket Server không phải dữ liệu BCMA chuyển đầy đủ; cần phương án riêng |
| Users | Không tự tạo danh sách users từ Git commit authors | Có thể chọn user migration |
| Groups / permissions | Không | Có lựa chọn trong Atlassian-administered workspace; phải kiểm tra điều kiện và mapping |
| Branch permissions / branching model | Không | Có tùy chọn trong luồng BCMA hiện hành ở Atlassian-administered workspace |
| Default reviewers | Không | Cần kiểm tra/tái tạo riêng |
| Webhooks | Không | Không được chuyển |
| Merge checks | Không | Không được chuyển theo danh sách repo settings hiện hành |
| Build statuses | Không | Không được chuyển theo danh sách repo settings hiện hành |
| Git LFS objects | Không tự chuyển cùng Git mirror | Không tự chuyển; phải migrate riêng |
| Fork relationship | Không | Repository có thể được chuyển nhưng mất liên kết fork; một số hướng dẫn mô tả fork migration là không hỗ trợ |
| Submodule URLs | Không tự đổi sang URL mới | Cấu hình submodule cần kiểm tra/cập nhật thủ công |
| Marketplace app data | Không | Không được chuyển bởi BCMA |
| CI/CD pipeline, secrets, runners | Không | Không được chuyển tự động như một pipeline hoàn chỉnh |

BCMA có thể chuyển pull request title, description, status, diff, comments, tasks, authors và reviewers. Comments/tasks từng được lồng trong thread có thể hiển thị khác sau migration. Hãy kiểm tra pull requests quan trọng trong migration test.

**Không dùng bảng này thay cho migration report của dự án thật.** Atlassian khuyến nghị xem pre-migration report trong BCMA để biết dữ liệu cụ thể được chuyển, bị bỏ qua hoặc có cảnh báo. Một số tài liệu tổng quan và trang hướng dẫn chi tiết có thể chưa cập nhật đồng thời; nếu chúng mâu thuẫn, dùng kết quả preflight của đúng phiên bản BCMA và xác nhận với Atlassian Support.

### 2.3. Các ngoại lệ đặc biệt khi dùng BCMA

- Repository có Git LFS: Git refs có thể chuyển nhưng LFS objects phải chuyển riêng.
- Forked repository: có thể mất quan hệ fork/parent; PR mở từ fork có thể bị ảnh hưởng. Xử lý các PR đó trước cutover và kiểm tra hiện trạng theo BCMA report.
- Submodules: file `.gitmodules` chứa URL repo nguồn. Các URL này không tự động đổi sang URL Cloud; cập nhật sau khi các repository phụ đã chuyển.
- Repository cá nhân: Atlassian hướng dẫn chuyển chúng vào project thông thường trước migration nếu cần.
- Repository lớn: các trang migration overview và preflight có thể nêu ngưỡng khác nhau theo thời điểm/công cụ. Không lấy một con số cũ làm bảo đảm; kiểm tra pre-migration checks của BCMA và giới hạn Cloud hiện hành.
- User có email không hợp lệ: có thể được chuyển thành inactive user; cần chuẩn hóa email trước khi chạy.
- Marketplace apps: dữ liệu app không nằm trong BCMA. Hỏi vendor xem có export/import riêng hay cần thay thế bằng app Cloud.
- Wiki và issue tracker: các tính năng này không tương đương hoàn toàn trong Cloud workspace được Atlassian Administration quản lý. Lập kế hoạch export/di chuyển riêng, hoặc chuyển issue workflow sang Jira nếu phù hợp.

## 3. Lập inventory và migration plan

Đừng bắt đầu bằng việc chạy importer trên toàn bộ tổ chức. Trước tiên tạo inventory có owner và trạng thái rõ ràng.

### 3.1. Inventory repository

| Trường | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Source platform | GitHub Enterprise | Chọn importer/mirror/BCMA |
| Source organization/project | commerce-platform | Nhóm theo owner |
| Source repository | checkout-api | Định danh nguồn |
| Destination workspace | commerce-eng | Đích Cloud |
| Destination project | PAY | Tổ chức repository |
| Destination repository | checkout-api | Tên/slug mới |
| Repository owner | Payments team | Người chịu trách nhiệm |
| Visibility | Private | Tránh vô tình public source |
| Default branch | main | Thiết lập branch mặc định |
| Branch count / tag count | 28 / 64 | So sánh sau migration |
| Commit count | 18,450 | Kiểm tra history |
| Git size | 1.2 GB | Kiểm tra limit |
| LFS usage | 3.4 GB | Kiểm tra quota/objects |
| Forks | 3 | Xử lý quan hệ fork |
| Submodules | 2 | Cập nhật URL |
| CI/CD | GitHub Actions | Lập pipeline migration |
| Webhooks | 4 | Tái tạo endpoint |
| Branch policies | main protected | Tái tạo branch restrictions |
| PR/issue dependencies | 32 open PRs | Lập cutover plan |
| Jira links | PAY-123 | Kiểm tra issue key/link |
| Migration strategy | mirror push | Phương pháp đã chọn |
| Cutover window | 2 hours | Điều phối freeze |

### 3.2. Phân nhóm migration wave

Có thể chia repository thành các wave:

1. **Pilot:** một repository ít rủi ro, đại diện cho ngôn ngữ/build system chính.
2. **Low-risk:** repository nhỏ, ít tích hợp, không có LFS hoặc fork phức tạp.
3. **Business-critical:** service có CI/CD, deployment, webhook, compliance hoặc nhiều PR đang mở.
4. **Large/LFS:** repository lớn, binary history hoặc LFS storage cao.
5. **Retire/archive:** repository không còn active; xác định có cần chuyển hay chỉ lưu archive.

Không chọn wave chỉ theo tên project. Chọn theo dependency, owner, repo size, release calendar và mức độ ảnh hưởng nếu cutover thất bại.

### 3.3. Migration register

Duy trì một bảng trạng thái tập trung:

| Repo | Owner | Preflight | Seed import | Final sync | Validation | Cutover | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| checkout-api | Payments | PASS | PASS | Pending | Pending | Pending | READY |
| catalog-web | Commerce | WARNING | PASS | Pending | Pending | Pending | REVIEW |
| ml-models | Data | BLOCKED: LFS quota | N/A | N/A | N/A | N/A | BLOCKED |

Mỗi warning/blocker phải có owner, remediation và deadline. Không đánh dấu READY khi chưa có destination owner, access policy, LFS plan hoặc validation criteria.

## 4. Chuẩn bị Bitbucket Cloud workspace và destination repositories

### 4.1. Workspace và project

1. Tạo hoặc chọn một workspace dùng chung của tổ chức.
2. Kiểm tra workspace ID/slug vì nó xuất hiện trong clone URL, pipeline variables, API và integration.
3. Tạo project theo team/domain/product; thống nhất project key.
4. Xác định workspace administrators và project administrators.
5. Chốt naming convention cho repository slug, branch và deployment environments.
6. Kiểm tra plan và tính năng cần dùng: private repositories, merge checks, access tokens, Pipelines, runners và Git LFS storage.
7. Xác định repository có cần public hay không; mặc định giữ private khi chưa được phê duyệt công khai.

Workspace mặc định gắn với tài khoản cá nhân không nhất thiết có đầy đủ chức năng của workspace dùng chung. Với tổ chức, tạo/chọn workspace phù hợp trong Atlassian Administration và xác nhận quyền quản trị.

### 4.2. Tạo repository đích

Với mirror push, tạo repository rỗng trước:

- Chọn đúng workspace và project.
- Đặt repository name/slug theo migration register.
- Đặt private/public theo data classification.
- Chọn Git repository.
- Không tạo README, .gitignore hoặc license commit đầu tiên nếu muốn push history nguồn vào repository rỗng; hai lịch sử độc lập có thể gây unrelated histories khi hợp nhất.
- Lưu clone URL SSH/HTTPS và repository owner.
- Cấp quyền cho migration operator.

Nếu dùng Import repository UI, importer sẽ tạo repository mới trong workspace/project được chọn. Không tạo trước repository cùng slug nếu importer cần tự tạo đích.

### 4.3. Quyền và credential cho migration operator

Dùng credential riêng cho migration:

- Chỉ cấp quyền đọc ở source.
- Cấp quyền ghi vào destination repository.
- Dùng SSH key hoặc access token với scope tối thiểu.
- Không nhúng token/password vào shell history, URL lưu trong file, pipeline YAML hoặc tài liệu migration.
- Không dùng token cá nhân lâu dài làm credential cho automation.
- Lưu credential trong secret manager được tổ chức phê duyệt.
- Thu hồi/rotate token sau migration và xác minh không còn job nào phụ thuộc token cũ.

Repository/workspace access tokens có scope giới hạn theo loại API. Chọn đúng scope cho repository, pull requests, webhooks, Pipelines hoặc runners nếu migration tooling gọi API tương ứng. Workspace-level access tokens là tính năng phụ thuộc plan; kiểm tra quyền hiện hành của workspace.

## 5. Kiểm tra repository size, file lớn và Git LFS trước khi chuyển

### 5.1. Giới hạn dung lượng Bitbucket Cloud

Theo tài liệu Reduce repository size của Atlassian:

- Khuyến nghị giữ mỗi repository dưới **2.0 GB** để clone/download nhanh.
- Bitbucket Cloud áp dụng giới hạn repository **4.0 GB**; khi đạt/vượt giới hạn, push mới có thể bị từ chối (ngoại trừ thay đổi để undo commits gần nhất theo hành vi giới hạn).
- Trên Free plan, workspace có giới hạn tổng repository storage; tài liệu hiện hành nêu **1 GB tổng**.
- Push file **lớn hơn 100 MB** bị chặn theo mặc định bằng setting “Block pushes with files over 100 MB”; admin có thể cấu hình setting này.
- Git LFS có quota theo plan và có thể mua thêm storage.

Giới hạn có thể thay đổi theo plan và chính sách Cloud. Hãy kiểm tra repository details, workspace billing và LFS storage trước khi chuyển; đừng chỉ kiểm tra kích thước thư mục working tree.

### 5.2. Đo repository size ở source

Với local clone/mirror:

```bash
# Tổng dung lượng Git object database và số pack/loose objects
git count-objects -vH

# Kiểm tra dung lượng thư mục bare/mirror
du -sh checkout-api.git

# Phân tích các object lớn trong history
git filter-repo --analyze
```

Trên Windows có thể dùng công cụ filesystem tương ứng để đo folder size. Đo cả:

- Git object database.
- Git LFS objects.
- Submodule repositories.
- Repository archives/releases.
- Artifacts/packages lưu ngoài Git.

git count-objects không tính LFS object store nằm ngoài Git object database.

### 5.3. Xử lý file lớn

Nếu repository vượt ngưỡng khuyến nghị:

1. Xác định file lớn nhất trong toàn bộ history, không chỉ file hiện tại.
2. Phân loại file: source code, generated artifacts, dependency cache, model, media, installer, database dump.
3. Xóa generated files không cần version control và thêm pattern vào .gitignore.
4. Nếu file phải version, đánh giá Git LFS.
5. Nếu cần loại bỏ binary/secret khỏi history, dùng công cụ rewrite như git filter-repo, BFG hoặc Git LFS migration theo runbook.
6. Tạo mirror backup trước khi rewrite.
7. Test clone, build và tag/branch references sau rewrite.
8. Chỉ cutover sau khi owner chấp nhận thay đổi commit IDs.

Thêm file vào .gitignore **không xóa** blob đã commit khỏi history. Muốn giảm Git object history phải rewrite history; mọi commit hash phía sau điểm rewrite có thể thay đổi.

### 5.4. Git LFS là luồng dữ liệu riêng

Git LFS lưu pointer file trong Git repository và lưu nội dung lớn ở LFS storage. Vì vậy:

- Mirror clone bảo toàn Git refs/objects nhưng không đảm bảo đã tải tất cả LFS objects.
- Importer và BCMA không tự chuyển LFS object store theo luồng Git thông thường.
- Phải xác minh quota LFS ở workspace đích.
- LFS tracking patterns trong .gitattributes phải được giữ.
- Người dùng và CI cần Git LFS client tương thích.
- Bitbucket Cloud không hỗ trợ Git LFS file locking theo trang limitations hiện hành; nếu quy trình phụ thuộc lock, phải thiết kế thay thế trước cutover.
- Không thể chỉ copy pointer files rồi kết luận LFS đã chuyển xong.

Với repository LFS, quy trình tổng quát:

```bash
# Clone mirror source
git clone --mirror <source-repo-url> checkout-api.git
cd checkout-api.git

# Fetch all LFS objects from source
git lfs fetch --all origin

# Add the destination remote
git remote add cloud <bitbucket-cloud-repo-url>

# Push Git branches and tags
git push --all cloud
git push --tags cloud

# Upload every LFS object reachable from the mirror
git lfs push --all cloud
```

Lệnh cụ thể cần điều chỉnh theo auth và LFS endpoint của source/destination. Kiểm tra git lfs env, git lfs ls-files, LFS fetch/push output và clone thử từ Bitbucket Cloud. Nếu dùng BCMA, làm theo hướng dẫn LFS migration riêng của Atlassian sau khi Git/PR migration hoàn tất.

## 6. Phương pháp A: import GitHub/GitLab bằng Bitbucket importer

### 6.1. Khi nào nên dùng?

- Repository là GitHub hoặc GitLab.
- Muốn chuyển nhanh một repository.
- Có URL clone và token source.
- Không cần importer tự chuyển PRs/issues/reviews.
- Repository có dung lượng/refs phù hợp với importer và Cloud limits.

### 6.2. Quy trình giao diện

1. Mở Bitbucket Cloud.
2. Chọn **Create → Repository**.
3. Chọn **Import repository**.
4. Nhập source URL.
5. Chọn workspace và project.
6. Đặt repository name.
7. Chọn private/public theo chính sách.
8. Với GitHub/GitLab private repository, nhập Personal Access Token của source platform theo yêu cầu importer.
9. Chọn **Import repository**.
10. Khi import xong, clone destination về máy kiểm tra.

Importer tạo clone của Git repository và host nó trên Bitbucket. Nó không tự chuyển GitHub Issues/PRs/Actions hoặc GitLab Issues/Merge Requests/CI variables. Nếu các metadata đó quan trọng, phải có kế hoạch export/import riêng.

### 6.3. Azure DevOps và Git host khác

Nếu nguồn có Git clone URL và cho phép truy cập từ Bitbucket importer, có thể dùng generic Git source/importer. Nếu importer không truy cập được do private network, firewall, auth method hoặc host-specific behavior, dùng mirror clone/push từ một migration host có quyền kết nối cả hai đầu.

Đối với self-hosted Git server, cần bật Git service và cung cấp URL clone mà importer/migration host truy cập được. Không mở public endpoint chỉ để migration nếu có thể dùng migration host trong mạng được kiểm soát.

## 7. Phương pháp B: mirror clone và push sang Bitbucket Cloud

Mirror clone/push là phương pháp tổng quát khi source và destination đều là Git repositories.

### 7.1. Tạo mirror và backup

```bash
# Clone all refs from source into a bare mirror
git clone --mirror <source-repo-url> checkout-api.git

# Create an offline copy before changing remotes or rewriting history
# Example on Linux/macOS:
cp -a checkout-api.git checkout-api-backup.git

cd checkout-api.git

# Inspect configured refs/remotes
git remote -v
git show-ref --heads
git show-ref --tags
git count-objects -vH
```

Mirror clone là bare repository, không có working tree thông thường. Nó được thiết kế để giữ refs và object database. Giữ bản backup ở vị trí an toàn, tách khỏi working directory migration.

### 7.2. Thêm destination remote

```bash
git remote add cloud <bitbucket-cloud-repo-url>
git remote -v
```

Sử dụng SSH URL hoặc HTTPS URL được tổ chức phê duyệt. Với HTTPS, không đưa credential trực tiếp vào URL nếu có thể; dùng credential manager hoặc token được lưu an toàn.

### 7.3. Push branches và tags

```bash
# Push all branch refs
git push --all cloud

# Push all tags
git push --tags cloud
```

Atlassian có hướng dẫn dùng mirror clone rồi push toàn bộ branches và tags sang Cloud. Trên destination mới tạo, kiểm tra không có refs xung đột hoặc commit đầu tiên độc lập trước khi push.

**Thận trọng với git push --mirror:** lệnh này đồng bộ mọi refs và có thể xóa refs ở destination nếu chúng không tồn tại ở source. Không dùng nó một cách máy móc với repository Cloud đã có dữ liệu, refs hệ thống hoặc repository đang được người dùng sử dụng. Nếu cần mirror exact state, phải hiểu rõ refs sẽ được ghi/xóa và thử trên destination rỗng trước.

### 7.4. Kiểm tra kết quả

```bash
# Compare source mirror refs
git show-ref --heads
git show-ref --tags

# Inspect destination refs without cloning
git ls-remote --heads cloud
git ls-remote --tags cloud

# Verify Git object database integrity locally
git fsck --full
```

So sánh:

- Tên branches và tags.
- Commit OID của các branch/tag quan trọng.
- Commit count trên các refs chính.
- Default branch.
- Annotated tags và tag signatures.
- Submodule paths và URLs.
- Git LFS pointers/objects.

Nếu destination branch/tag thiếu, xác định ref nào không được push và vì sao. Không tự tạo branch mới có cùng tên chỉ để làm cho số lượng khớp.

### 7.5. Cập nhật default branch

Sau khi push:

1. Mở Repository settings.
2. Chọn default branch trùng với source, ví dụ main.
3. Xác minh branch protection/branch restrictions.
4. Kiểm tra branch có build status hoặc merge requirements cần tái tạo không.
5. Kiểm tra clone URL mới trong README, deployment manifests và CI configs.

Git repository có thể chứa nhiều branches nhưng default branch setting là metadata của hosting service; nó không được quyết định chỉ bởi số lượng branch được push.

## 8. Phương pháp C: Bitbucket Cloud Migration Assistant cho Server/Data Center

### 8.1. Khi nào dùng BCMA?

BCMA được Atlassian xây dựng cho việc chuyển **Bitbucket Server/Data Center sang Bitbucket Cloud**. Đây là lựa chọn phù hợp khi muốn chuyển Git repositories cùng các pull request và một số dữ liệu người dùng được hỗ trợ.

Không dùng BCMA như công cụ chung để chuyển GitHub, GitLab hoặc Azure DevOps sang Cloud. Với những nguồn đó, dùng importer/mirror và migration stream riêng cho metadata.

### 8.2. Lập kế hoạch BCMA

1. Xác nhận source Bitbucket Server/Data Center đáp ứng version yêu cầu của BCMA; tài liệu migration methods nêu Server 7.0+.
2. Cài/cập nhật Bitbucket Cloud Migration Assistant trên source.
3. Tạo workspace Cloud đích phù hợp, tốt nhất thuộc tổ chức trong Atlassian Administration nếu cần migrate groups/permissions.
4. Kết nối source Bitbucket với destination workspace.
5. Chọn projects/repositories theo migration wave.
6. Chọn users cần migrate.
7. Nếu workspace được Atlassian Administration quản lý, xem các tùy chọn groups, permissions, branch permissions và branching models.
8. Chạy pre-migration checks và đọc toàn bộ errors/warnings.
9. Lưu migration plan và pre-migration report.
10. Chạy migration theo wave; không chạy nhiều migration cùng lúc nếu công cụ/tài liệu cảnh báo chỉ nên có một migration tại một thời điểm.
11. Theo dõi migration status và xử lý partial failures.
12. Kiểm tra destination trước khi cho phép developer cutover.

BCMA có thể tạo project Cloud nếu project cùng tên chưa tồn tại; nếu project cùng tên đã có, repositories có thể được thêm vào project đó. Vì vậy phải kiểm tra naming collision và dữ liệu đã có trong workspace đích trước khi chạy.

### 8.3. Pre-migration checks

BCMA kiểm tra các nhóm điều kiện như:

- Phiên bản migration assistant.
- Bitbucket Cloud plan và workspace đích.
- Active users có email hợp lệ, duy nhất.
- Project names/descriptions và giới hạn formatting.
- Repository còn tồn tại ở source.
- Repository size nằm trong giới hạn công cụ/Cloud.
- Repository names/slugs không trùng hoặc vượt giới hạn.
- Các dữ liệu cần chuyển có thể được đọc từ source.

Kết quả preflight thường có ba loại:

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| Pass | Điều kiện kiểm tra đạt | Tiếp tục review |
| Warning | Có rủi ro nhưng công cụ có thể cho phép tiếp tục | Đọc chi tiết, quyết định risk owner |
| Error/blocker | Không đủ điều kiện chạy | Khắc phục rồi refresh checks |

Không bỏ qua warning chỉ vì nút Run vẫn được bật. Ghi rõ ai chấp nhận rủi ro và dữ liệu nào có thể không được chuyển.

### 8.4. Users, groups và permissions

- BCMA cho phép chọn tất cả users hoặc chỉ users có quyền/đã tham gia PR trong repository được chọn.
- User có email không hợp lệ có thể được chuyển thành inactive user.
- Groups và permissions có tùy chọn trong workspace được Atlassian Administration quản lý.
- Có thể chọn migrate branch permissions và branching models trong luồng BCMA hiện hành.
- Permission mapping phụ thuộc user/group có được chọn migrate và có tồn tại ở Cloud không.
- Nếu dùng IdP/SCIM để đồng bộ users/groups, phải thống nhất nguồn sự thật của identity trước migration; tránh tạo group trùng tên hoặc cộng dồn thành viên ngoài ý muốn.
- Inactive users không giữ đầy đủ permission/branch-model association như active users.

Đọc kỹ mapping report và xác minh quyền trên destination. Không chỉ so sánh số lượng user/group; kiểm tra một số role mẫu: workspace admin, project admin, repo admin, write, read, branch merge access và automation identities.

### 8.5. Pull requests sau BCMA

BCMA có thể chuyển title, description, status, diff, comments, tasks, authors và reviewers. Tuy nhiên:

- Nested comments/tasks có thể được flatten.
- Một số comment có thể nằm trong outdated comments.
- PR attachments và activity feed không được chuyển theo danh sách hiện hành.
- Pull requests từ forks có thể bị ảnh hưởng nếu quan hệ fork không được giữ.
- Default reviewers, merge checks, build statuses và webhooks phải kiểm tra/tái tạo riêng.

Sau migration, chọn PR mẫu thuộc các trạng thái open, merged và declined. Kiểm tra diff, participants, comment/task, source/destination branch, links và status.

## 9. Chuyển Git LFS sau khi chuyển Git repository

### 9.1. Vì sao phải tách LFS?

Git history có pointer files, còn LFS object binaries nằm trong storage riêng. Nếu chỉ push Git history, destination có thể chứa pointer nhưng không tải được file thật. Đây là lỗi phổ biến khi clone/import repository có LFS.

### 9.2. Quy trình LFS khi dùng mirror

```bash
# From a mirror clone with source remote named origin
git lfs install --local

# Fetch all LFS objects from source history
git lfs fetch --all origin

# Confirm LFS endpoint and tracked paths
git lfs env
git lfs ls-files

# Push Git refs to the destination first
git push --all cloud
git push --tags cloud

# Upload all LFS objects to the destination
git lfs push --all cloud
```

Nếu dùng BCMA, Atlassian có hướng dẫn riêng: sau khi BCMA chuyển repository, mirror clone từ Server/Data Center, fetch tất cả LFS objects, cấu hình LFS URL về Bitbucket Cloud rồi push all LFS objects. Kiểm tra endpoint, authentication và workspace LFS quota.

### 9.3. LFS history rewrite

Nếu source có file lớn nằm trực tiếp trong Git history và cần chuyển sang LFS:

- Chỉ thêm git lfs track cho file mới không loại blob cũ khỏi lịch sử.
- Dùng BFG hoặc git lfs migrate import để rewrite history.
- Backup mirror trước khi rewrite.
- Freeze writes và yêu cầu mọi thành viên push changes trước.
- Kiểm tra LFS quota phải đủ cho mọi phiên bản file trong lịch sử.
- Sau rewrite, mọi commit IDs có thể thay đổi; developer phải clone lại repository mới.
- Force push cần được thực hiện theo change plan và chỉ trên destination đã được freeze.

Atlassian lưu ý BFG là công cụ bên thứ ba, không được Atlassian support như sản phẩm; migration rewrite history có thể mất thời gian. Ngoài ra, Bitbucket Cloud có refs nội bộ để giữ diffs của merged PRs; do đó local Git size giảm không bảo đảm Cloud reported repository size giảm tương ứng. Muốn loại bỏ các refs ẩn, cần làm việc với Atlassian Support; thao tác này có thể ảnh hưởng lịch sử PR.

## 10. Tái tạo access model, branch policies và pull request workflow

### 10.1. Workspace/project/repository access

Tạo mapping từ source groups sang Cloud groups:

| Source role/group | Cloud role/group | Kiểm tra |
| --- | --- | --- |
| Organization owner | Workspace admin | Chỉ cấp cho số người cần quản trị |
| Team maintainers | Project/repository admin | Có quyền quản lý settings, members |
| Developers | Write | Có thể push branch và tạo PR |
| Reviewers | Read/Write tùy workflow | Có thể review/comment và merge nếu được cấp |
| CI service identity | Repository/workspace token với scope tối thiểu | Chỉ truy cập repo/API cần thiết |
| External collaborator | Read hoặc Write theo hợp đồng | Kiểm tra private repository access |

Không mặc định giữ nguyên quyền nguồn khi hệ thống đích khác mô hình. Dùng least privilege và kiểm tra cả quyền trực tiếp lẫn quyền thông qua group.

### 10.2. Branch restrictions và merge checks

Sau khi Git refs được chuyển, tái tạo:

- Protected branch rules cho main, release/*, hotfix/*.
- Chỉ định ai được write và ai được merge qua pull request.
- Minimum approvals/reviewer requirements.
- Build status checks.
- Merge checks cho successful builds và unresolved tasks.
- Yêu cầu approval lại khi source branch thay đổi (nếu plan/feature hỗ trợ).
- Signed commit requirements nếu cần.
- Merge strategy (merge commit, squash, fast-forward theo chính sách).
- Default reviewers ở project/repository.

Một số merge checks enforcement chỉ có ở plan/feature nhất định, ví dụ Bitbucket Premium. Phân biệt check được khuyến nghị với check được enforce. Kiểm tra license/plan trước khi thiết kế policy.

### 10.3. Pull request workflow

- Đặt default reviewers theo project/repository.
- Xác minh target branch mặc định.
- Kiểm tra PR templates và review instructions trong repository.
- Kiểm tra merge strategy và delete-source-branch policy.
- Kiểm tra commit message conventions, Jira issue keys và build status integration.
- Hướng dẫn reviewer tìm lại PR cũ sau khi URL repository thay đổi.
- Cập nhật các link PR trong wiki, runbooks, incident tickets và release notes.

### 10.4. Webhooks và integrations

Webhooks không được tự động chuyển trong nhiều migration path. Inventory từng webhook:

| Trường | Cần lưu |
| --- | --- |
| Event | push, pull request, tag, deployment, issue (nếu dùng) |
| Destination URL | Endpoint receiver |
| Secret/signature | Secret phải cấp lại/rotate |
| Authentication | Header/token/mTLS nếu có |
| Retry behavior | Receiver idempotency |
| Owner | Team phụ trách |
| Test | Test event và xác minh receiver |

Tạo webhook mới trên Cloud sau khi endpoint đã sẵn sàng. Không bật đồng thời source và destination webhook trong cutover nếu receiver không phân biệt được duplicate events.

### 10.5. SSH keys, deploy keys và access tokens

- Developer cần cập nhật SSH key hoặc credential theo Cloud account.
- Deploy keys/service credentials phải được tạo lại và giới hạn đúng repository.
- Tạo access tokens riêng cho automation.
- Không sao chép source platform token sang Cloud.
- Rotate token sau cutover.
- Xác minh CI có thể clone private repository bằng đúng identity.
- Rà lại deploy keys không còn dùng và thu hồi key của service đã retire.

## 11. Chuyển CI/CD sang Bitbucket Pipelines hoặc tiếp tục dùng CI ngoài

### 11.1. Không bắt buộc phải chuyển CI cùng lúc với Git

Bitbucket Cloud có thể kết nối Jenkins, Bamboo hoặc CI tools khác. Có thể chuyển repository trước, tiếp tục chạy pipeline cũ trong thời gian chuyển đổi, rồi migrate CI theo wave.

Nếu muốn chuyển sang Bitbucket Pipelines:

- Tạo file bitbucket-pipelines.yml ở root repository.
- Chuyển build stages, caches, artifacts, test reports và deployment steps.
- Chọn cloud runner hay self-hosted runner.
- Recreate workspace/repository/deployment variables.
- Recreate deployment environments và deployment permissions.
- Cấu hình OIDC/secret manager nếu thiết kế dùng.
- Cấu hình concurrency, timeout, cache, artifacts và parallel steps.
- Chạy pipeline trên branch thử nghiệm trước khi bật cho main.

### 11.2. Chuyển từ Jenkins

Atlassian cung cấp hướng dẫn và công cụ chuyển declarative Jenkins pipelines (Groovy) sang Bitbucket Pipelines YAML:

- Công cụ tự động hỗ trợ **declarative pipelines**; scripted pipelines không được hỗ trợ bởi converter.
- Công cụ chỉ tạo điểm bắt đầu; Jenkins plugin ecosystem không thể chuyển hoàn toàn tự động.
- Kiểm tra các Jenkins plugins được converter hỗ trợ.
- Recreate variables/secrets thủ công trong Bitbucket Cloud.
- Reconfigure cron/scheduled builds trong UI Pipelines nếu cần.
- Test từng stage, deployment và artifact retention.
- Với mission-critical workflows, rollout theo từng repository và có thể dùng hybrid Jenkins + Pipelines trong giai đoạn chuyển tiếp.

### 11.3. Variables và secrets

Bitbucket Pipelines hỗ trợ variables ở các cấp workspace, repository, deployment và pipeline. Deployment variables có thể override repository/workspace values theo scope. Secured variables được mã hóa/mask trong log; secret không được đặt trong YAML hoặc commit.

Checklist:

- [ ] Liệt kê variable name và scope ở source.
- [ ] Recreate non-secret variables.
- [ ] Cấp secret mới; không copy secret plaintext vào migration register.
- [ ] Dùng secured variables hoặc external secret manager.
- [ ] Recreate deployment environments: test, staging, production.
- [ ] Recreate environment restrictions và deployment permissions.
- [ ] Rotate credentials và revoke source tokens khi cutover xong.
- [ ] Xác minh logs không làm lộ secret.

### 11.4. Self-hosted runners

Nếu build cần truy cập private network, internal registry, hardware hoặc proprietary tools:

- Đánh giá self-hosted runner.
- Cấu hình runner labels và repository/workspace association.
- Cấp network egress/ingress theo least privilege.
- Không dùng chung runner có secret production với job untrusted.
- Xác minh Docker image, toolchain, cache, artifact path và concurrency.
- Kiểm tra runner registration token và quyền quản trị runner.

### 11.5. Ví dụ pipeline tối thiểu

Ví dụ minh họa cho một repository Node.js. Thay image, commands và test theo dự án thật.

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Install, test, and build
        caches:
          - node
        script:
          - npm ci
          - npm test
          - npm run build
        artifacts:
          - dist/**

  branches:
    main:
      - step:
          name: Validate main
          caches:
            - node
          script:
            - npm ci
            - npm test
            - npm run build
```

Commit YAML này vào branch thử nghiệm, bật Pipelines trong repository settings và kiểm tra kết quả. Trước khi gắn merge checks vào main, xác minh build status của đúng commit được cập nhật.

## 12. Freeze, final sync và cutover

### 12.1. Seed migration

Với repository lớn hoặc nhiều người dùng:

1. Tạo destination workspace/project/repository.
2. Import hoặc mirror clone/push lần đầu.
3. Di chuyển LFS objects.
4. Tái tạo access policies, branch restrictions và CI settings trên môi trường test.
5. Chạy smoke tests.
6. Giữ source hoạt động trong thời gian người dùng tiếp tục làm việc, nhưng chưa công bố destination là nguồn chính.

### 12.2. Freeze window

Trước cutover:

- Thông báo thời gian freeze cho developer, CI owners và release managers.
- Yêu cầu push mọi local commits lên source.
- Merge hoặc quyết định rõ các open PRs.
- Dừng source CI jobs có thể push tags/commits.
- Tạm dừng merge/write trên source.
- Ghi lại source commit OIDs, branch list và tag list.
- Kiểm tra không còn pending LFS uploads.
- Chụp backup/snapshot theo chính sách source platform.

### 12.3. Final sync

Với mirror workflow:

```bash
# Refresh the mirror from the source after writes have been frozen
git fetch --prune origin

# Push the final branch and tag state
git push --all cloud
git push --tags cloud

# Push any LFS objects added since the seed migration
git lfs fetch --all origin
git lfs push --all cloud
```

Đây là ví dụ cho một mirror đã có remote origin là source và cloud là destination. Nếu branch/tag đã bị xóa ở source trong giai đoạn seed-to-cutover, kiểm tra và xử lý refs đích một cách có chủ đích; git push --all không tự xóa branch đã bị xóa ở source. Không dùng --mirror để xóa refs ở destination nếu chưa kiểm tra tác động.

### 12.4. Cutover

1. Xác nhận destination validation PASS.
2. Chuyển quyền write/merge cho Cloud theo kế hoạch.
3. Cập nhật clone URL trong README, developer docs và scripts.
4. Cập nhật CI checkout URLs, webhook receivers, deploy keys và service credentials.
5. Cập nhật submodule URLs trong .gitmodules.
6. Cập nhật Jira links, status checks và build integrations.
7. Cho developer cập nhật remote:

```bash
git remote set-url origin <bitbucket-cloud-repo-url>
git remote -v
git fetch origin
```

8. Hướng dẫn developer clone mới nếu history đã được rewrite (ví dụ chuyển LFS hoặc xóa secret khỏi history).
9. Giữ source read-only trong giai đoạn rollback đã thống nhất.
10. Không cho phép hai nền tảng nhận writes song song nếu chưa có chiến lược đồng bộ hai chiều.

## 13. Kiểm tra sau migration

### 13.1. Git integrity

- [ ] Tất cả branch names quan trọng tồn tại.
- [ ] Branch OIDs khớp với source tại thời điểm freeze.
- [ ] Tags đầy đủ, bao gồm annotated tags quan trọng.
- [ ] Default branch đúng.
- [ ] Commit history và author metadata được giữ.
- [ ] Clone mới thành công.
- [ ] Fetch/push thử nghiệm thành công.
- [ ] Submodule URLs truy cập được.
- [ ] Git LFS files có thể tải xuống, không chỉ pointer files.
- [ ] Repository size nằm trong giới hạn và có headroom.

### 13.2. Collaboration workflow

- [ ] Workspace members/groups đúng.
- [ ] Repository visibility đúng.
- [ ] Read/write/admin permissions đúng.
- [ ] Branch restrictions hoạt động.
- [ ] Merge checks enforce đúng plan và branch.
- [ ] Default reviewers đúng.
- [ ] Tạo PR mới, review, comment và merge thử nghiệm.
- [ ] PR lịch sử cần thiết có thể truy cập.
- [ ] Jira issue links/commit references hoạt động.
- [ ] Webhooks nhận đúng event và receiver không xử lý duplicate sai.

### 13.3. CI/CD và release

- [ ] Pipeline checkout đúng branch.
- [ ] Variables/secrets được cung cấp và mask.
- [ ] Runners online và đúng labels.
- [ ] Build/test/lint thành công.
- [ ] Artifacts được lưu và tải đúng.
- [ ] Deployment environments đúng.
- [ ] Approval/restrictions hoạt động.
- [ ] Build status được gắn vào commit/PR.
- [ ] Release/tag workflow chạy đúng.
- [ ] Monitoring, notifications và incident runbooks đã cập nhật.

### 13.4. User acceptance testing

Chọn đại diện cho:

- Repository owner.
- Developer thường xuyên push/branch.
- Pull request reviewer.
- CI/CD engineer.
- Release manager.
- Workspace/project administrator.
- Security/compliance owner.

Mỗi người xác nhận workflow thật của mình, không chỉ kiểm tra repository có xuất hiện trong UI.

## 14. Rollback và coexistence strategy

Rollback cần được thiết kế trước cutover.

### 14.1. Rollback đơn giản nhất

Nếu Cloud chưa nhận writes:

- Giữ source read-only hoặc đóng băng merge.
- Nếu smoke tests thất bại, mở lại source theo change plan.
- Thông báo developer remote URL cũ.
- Sửa lỗi ở Cloud rồi chạy lại migration.

### 14.2. Khi Cloud đã nhận writes

Nếu Cloud đã có commits/PRs mới:

- Không chuyển source thành writable ngay mà không reconcile commits.
- Xác định branch nào đã thay đổi ở mỗi nơi.
- Chọn source of truth cho từng repository.
- Cherry-pick/rebase hoặc mirror lại theo kế hoạch có kiểm soát.
- Tránh force push làm mất commit mới.
- Giữ log quyết định và approval.

Không có rollback tự động an toàn nếu cả hai nền tảng cùng nhận writes. Tốt nhất là một cửa sổ freeze ngắn, một destination source of truth và một thời hạn read-only cho hệ thống cũ.

## 15. Troubleshooting thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Importer không truy cập private GitHub/GitLab | PAT sai scope/expired, URL clone không đúng, SSO policy | Tạo PAT đúng quyền, kiểm tra URL và source authentication |
| Importer không truy cập self-hosted Git | Firewall, DNS, TLS hoặc Git service không reachable từ importer | Dùng migration host có network access rồi mirror push |
| Push bị từ chối vì repository quá lớn | Git repository vượt Cloud limit | Phân tích objects, bỏ generated files, chuyển binary sang LFS hoặc rewrite history |
| Push bị từ chối vì file trên 100 MB | Default push file size limit đang bật | Đưa file vào LFS hoặc đánh giá setting với workspace/repo admin |
| Clone thành công nhưng LFS download lỗi | LFS objects chưa được fetch/push hoặc auth endpoint sai | Dùng git lfs fetch/push all, kiểm tra LFS endpoint |
| Branch thiếu sau migration | Chỉ push branch hiện tại, remote refs chưa đồng bộ | So sánh show-ref và ls-remote, push branch còn thiếu |
| Tag thiếu | Quên push tags | Chạy git push --tags cloud sau khi đối chiếu |
| Default branch sai | Branch setting là metadata riêng | Đổi default branch trong repository settings |
| PR history không có | Dùng generic importer/mirror từ GitHub/GitLab/Azure DevOps | Chuyển PR metadata bằng quy trình/tool riêng nếu có; mirror Git không tạo PR |
| BCMA báo email lỗi | User email trùng hoặc invalid | Chuẩn hóa email, kiểm tra duplicate/identity trước khi chạy |
| Permission mapping sai | Groups/users không được migrate hoặc không cùng identity | Kiểm tra migration choices, group collisions và Cloud permissions |
| PR comment hiển thị khác | Nested comments/tasks được flatten | Kiểm tra outdated comments và hướng dẫn reviewer |
| PR từ fork mất liên kết | Fork relationship không được giữ | Merge PR cần thiết trước migration; tái tạo fork workflow trên Cloud |
| Submodule checkout fail | .gitmodules vẫn trỏ URL source | Cập nhật URL Cloud, commit thay đổi và kiểm tra access |
| Pipeline fail sau cutover | Secrets/variables/runner chưa tái tạo | So sánh env variables, secret scopes, images, network và runner labels |
| Webhook receiver không nhận event | Webhook không tự migrate hoặc endpoint secret sai | Tạo lại webhook, rotate secret và test event |
| Build status không hiển thị trên PR | CI integration/status API chưa kết nối | Cấu hình integration/commit status reporter và kiểm tra commit hash |
| Duplicate repository name/project | Destination đã có repo/project trùng | Resolve mapping trước migration; không overwrite repository hiện có |
| Migration dừng giữa chừng | BCMA run bị stop/failure hoặc nhiều migration chạy đồng thời | Xem migration details, sửa blocker và theo hướng dẫn retry; kiểm tra dữ liệu đã được tạo ở Cloud |
| Repository size Cloud không giảm sau LFS rewrite | Cloud có hidden refs giữ PR diffs | Liên hệ Atlassian Support; không tự giả định local GC đã giải phóng Cloud storage |
| User không push được sau cutover | Access level/token/key chưa đúng | Kiểm tra repo permission, branch restrictions và credential mới |
| Source và Cloud có commit khác nhau | Dual writes trong giai đoạn coexistence | Dừng writes, chọn source of truth, reconcile branches có kiểm soát |

## 16. Case study: chuyển dịch vụ checkout từ GitLab sang Bitbucket Cloud

### 16.1. Bối cảnh giả định

Một team có repository checkout-api trên GitLab:

- 42 branches, 80 tags.
- 15.000 commits.
- Git repository 1.1 GB.
- Git LFS 2.5 GB.
- 3 submodules.
- 8 open merge requests.
- GitLab CI với 5 pipeline stages.
- 12 CI variables, 4 secrets.
- Protected main và release branches.
- 3 webhooks tới chat, deployment service và security scanner.

Team muốn chuyển sang workspace commerce-eng, project PAY, repository checkout-api.

### 16.2. Chọn chiến lược

Dùng mirror clone/push vì nguồn là GitLab, cần giữ Git history/branches/tags và không cần importer chuyển merge request. Lập migration stream riêng cho merge requests cần lưu, CI/CD, secrets, protected branches, webhooks và LFS.

### 16.3. Thực hiện

1. Inventory branch/tag, submodule, LFS, MR, variables và webhook.
2. Tạo repository private trên workspace Cloud.
3. Mirror clone GitLab repository.
4. Backup mirror.
5. Fetch all LFS objects.
6. Push branches và tags sang Cloud.
7. Push all LFS objects.
8. Cập nhật .gitmodules sang Cloud URLs trong một change commit sau cutover.
9. Tạo branch restrictions cho main và release branches.
10. Recreate merge checks, reviewers và webhook.
11. Chuyển GitLab CI stages thành bitbucket-pipelines.yml hoặc quyết định tiếp tục dùng external CI.
12. Tạo lại variables/secrets bằng secured variables hoặc secret manager.
13. Chạy test clone, LFS checkout, build, PR và deployment.

### 16.4. Cutover

- Freeze GitLab pushes và merge requests.
- Fetch final refs từ source.
- Push final branches/tags/LFS.
- So sánh branch/tag OIDs.
- Cập nhật developer remotes và CI checkout URL.
- Mở quyền write trên Cloud.
- Giữ GitLab read-only trong thời hạn rollback.
- Chỉ retire GitLab project khi owner ký nghiệm thu.

### 16.5. Tiêu chí nghiệm thu

| Tiêu chí | Kết quả mong đợi |
| --- | --- |
| Git history | 15.000 commits có thể truy cập theo refs |
| Branch/tag | 42 branches, 80 tags được đối chiếu |
| LFS | Tải được mọi file LFS cần thiết |
| Submodules | Cả 3 URL truy cập được từ Cloud |
| PR workflow | PR mới tạo/review/merge được; MR cũ được archive hoặc chuyển bằng quy trình riêng |
| CI | 5 stages được test trên pipeline mới hoặc external CI |
| Secrets | 4 secrets được cấp lại và mask |
| Access | Team có quyền đúng, external collaborators không có quyền thừa |
| Webhooks | 3 receivers nhận event và không xử lý duplicate sai |
| Cutover | Source read-only, Cloud là source of truth |

Số liệu trên là ví dụ học tập, không phải cam kết về thời gian hay kết quả migration.

## 17. Bài thực hành: chuyển một repository Git nhỏ sang Bitbucket Cloud

### 17.1. Mục tiêu

Thực hành mirror clone/push, xác minh branches/tags, thiết lập quyền và chạy smoke tests trên repository đích.

### 17.2. Chuẩn bị

- Một Git repository lab có ít nhất 3 branches, 2 tags và nhiều commits.
- Một Bitbucket Cloud workspace dùng cho lab.
- Một repository destination rỗng và private.
- SSH key hoặc token được cấp quyền tối thiểu.
- Git client cài đặt sẵn.
- Git LFS client nếu repository có LFS.

Không dùng repository production hoặc dữ liệu có secret thật trong lab.

### 17.3. Thực hành mirror migration

```bash
# Clone source into a mirror
git clone --mirror <source-url> migration-lab.git

# Enter the bare mirror
cd migration-lab.git

# Record source refs before pushing
git show-ref --heads
git show-ref --tags

# Add Bitbucket Cloud destination
git remote add cloud <bitbucket-cloud-url>

# Push all branches and tags
git push --all cloud
git push --tags cloud

# Compare refs on destination
git ls-remote --heads cloud
git ls-remote --tags cloud
```

Nếu có LFS, fetch/push tất cả LFS objects bằng lệnh tương ứng trước khi nghiệm thu.

### 17.4. Thiết lập Cloud workflow

1. Xác nhận repository private.
2. Tạo nhóm developer/reviewer.
3. Cấp read/write/admin đúng vai trò.
4. Đặt default branch.
5. Thêm branch restriction cho main.
6. Thiết lập merge checks phù hợp plan.
7. Tạo PR thử nghiệm và review.
8. Thêm pipeline YAML tối thiểu hoặc kết nối CI ngoài.
9. Tạo webhook test endpoint nếu bài lab có receiver.
10. Kiểm tra audit/access theo nhu cầu của workspace.

### 17.5. Bài nộp

Nộp migration register cho repository lab gồm:

- Source URL và destination URL (không ghi credential).
- Branch/tag list và kết quả đối chiếu.
- Commit count và Git object size.
- LFS inventory/verification nếu có.
- Destination permissions.
- Default branch và branch restrictions.
- Pipeline/CI test result.
- Webhook test result.
- Các metadata không được chuyển và phương án lưu trữ.
- Rollback plan và người chịu trách nhiệm.

### 17.6. Rubric

| Tiêu chí | Đạt khi |
| --- | --- |
| Chọn đúng phương pháp | Phân biệt importer, mirror và BCMA |
| Git data | Branches/tags/history được giữ và đối chiếu |
| LFS | Không còn pointer bị thiếu object |
| Destination | Workspace/project/repo đúng, private |
| Access | Quyền đúng vai trò, không dùng token thừa |
| Workflow | PR/merge checks/build status hoạt động |
| Cutover | Có freeze, final sync và source-of-truth |
| Evidence | Có report, logs và checklist |
| Rollback | Có phương án trước khi Cloud nhận writes |

## 18. Câu hỏi tự kiểm tra

1. Khi nào nên dùng Bitbucket importer và khi nào nên dùng mirror clone/push?
2. Vì sao importer GitHub/GitLab không tự chuyển pull requests và issues?
3. Mirror clone giữ những thành phần Git nào?
4. Commit author email có tự động trở thành Cloud account identity không?
5. Vì sao phải inventory branch/tag trước migration?
6. Vì sao destination nên được tạo private mặc định?
7. Repository Cloud được khuyến nghị giữ dưới dung lượng nào?
8. Giới hạn repository Cloud được tài liệu nêu là bao nhiêu?
9. Push file lớn hơn 100 MB bị xử lý thế nào theo default setting?
10. .gitignore có xóa binary đã commit khỏi history không?
11. Vì sao Git LFS objects cần chuyển riêng?
12. Lệnh nào fetch toàn bộ LFS objects từ source?
13. Lệnh nào push toàn bộ LFS objects sang Cloud?
14. Vì sao LFS quota phải được kiểm tra trước migration?
15. Git LFS lock có được Bitbucket Cloud hỗ trợ không?
16. BCMA được thiết kế để chuyển từ những nền tảng nào?
17. BCMA có thể chuyển các trường pull request nào?
18. Vì sao nested PR comments/tasks có thể hiển thị khác sau migration?
19. Dữ liệu nào không được BCMA chuyển như webhook và Marketplace app data?
20. Vì sao phải kiểm tra fork relationships?
21. Submodule URL cần cập nhật ở file nào?
22. Vì sao email user không hợp lệ có thể ảnh hưởng migration?
23. Groups/permissions migration có điều kiện workspace nào?
24. Vì sao pre-migration report quan trọng hơn một bảng giới thiệu tổng quát?
25. Vì sao không nên chạy nhiều BCMA migrations đồng thời?
26. Tại sao git push --all và git push --tags là hai bước riêng?
27. Rủi ro của git push --mirror trên destination đã có dữ liệu là gì?
28. Default branch là Git ref hay repository setting?
29. Vì sao phải freeze source writes trước final sync?
30. Tại sao không nên cho source và Cloud cùng nhận writes?
31. Branch restrictions khác merge checks thế nào?
32. Vì sao default reviewers phải được kiểm tra riêng?
33. Webhook secret có nên copy nguyên trạng từ source không?
34. Vì sao CI variables/secrets phải được tạo lại?
35. Jenkins converter hỗ trợ loại pipeline nào và có giới hạn gì?
36. Vì sao phải test runner sau cutover?
37. Tại sao clone success chưa đủ để kết luận migration thành công?
38. Khi nào cần liên hệ Atlassian Support về repository size sau LFS rewrite?
39. Vì sao Git LFS pointer files không chứng minh LFS object đã có ở destination?
40. Rollback trở nên phức tạp thế nào nếu Cloud đã nhận commits mới?
41. Vì sao cần kiểm tra .gitmodules và URLs?
42. Các metadata không chuyển được cần được lưu ở đâu?
43. Ai cần tham gia user acceptance testing?
44. Khi nào source platform có thể được retire?
45. Một biên bản nghiệm thu migration cần những bằng chứng nào?

## 19. Tài liệu tham khảo chính thức

### Import và Git mirror

- [Import or convert code from an existing tool](https://support.atlassian.com/bitbucket-cloud/docs/import-or-convert-code-from-an-existing-tool/): importer, Git hosting sources và chuyển SVN sang Git.
- [Import a repository from GitHub or GitLab](https://support.atlassian.com/bitbucket-cloud/docs/import-a-repository-from-github-or-gitlab/): importer và Personal Access Token của source.
- [How to git push an existing repository/project to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/how-to-git-push-an-existing-repository-project-to-bitbucket-cloud/): mirror clone, remote Cloud và push branches/tags.
- [Git documentation — git-clone](https://git-scm.com/docs/git-clone): clone và mirror behavior.
- [Git documentation — git-push](https://git-scm.com/docs/git-push): push refs, branches, tags và mirror risks.

### Bitbucket Server/Data Center to Cloud

- [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/): khi nào dùng BCMA và các giới hạn migration.
- [Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/): migration plan, users, groups, permissions, branch settings, preflight và execution.
- [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/): Git/PR data, LFS, forks, submodules và Marketplace app limitations.
- [Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/): chuẩn bị source, dữ liệu và migration readiness.
- [After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/): kiểm tra Cloud site, users, permissions, branch rules, webhooks, merge checks và Jira integration.

### Git LFS, repository limits và large files

- [Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): 2 GB recommended, 4 GB repository limit, 100 MB push setting và large files.
- [Storage policy for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/): LFS quotas theo plan.
- [Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/): bật LFS cho repo hiện có.
- [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/): transfer/fork/archive limitations và LFS locks.
- [Guide to migrating repositories containing LFS from Bitbucket Data Center to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/guide-to-migrating-repositories-containing-lfs-from-bitbucket-server-data-center-to-bitbucket-cloud/): fetch/push LFS objects sau BCMA.
- [Moving Git Large Files to Git LFS in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/): dùng git lfs migrate import để rewrite history.
- [Use BFG to migrate a repo to Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/): BFG workflow và cảnh báo history rewrite/hidden PR refs.

### Access, branch policy và CI/CD

- [Workspace-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-token-permissions/): token scopes và quyền.
- [Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/): quyền token theo repository.
- [Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): branch access rules.
- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): merge checks và successful build requirements.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): workspace/repository/deployment variables và secured secrets.
- [Migrate to Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/migrate-to-bitbucket-pipelines/): lựa chọn CI/CD migration.
- [How to migrate from Jenkins to Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/how-to-migrate-from-jenkins-to-bitbucket-pipelines/): Jenkins declarative converter, limits và secret migration.

> **Ghi nhớ:** Chuyển Git repository và chuyển toàn bộ quy trình phát triển là hai phạm vi khác nhau. Với GitHub/GitLab/Azure DevOps, importer hoặc mirror clone/push chuyển Git data; PRs, issues, permissions, webhooks, CI secrets và pipelines cần phương án riêng. Với Bitbucket Server/Data Center, đánh giá BCMA và pre-migration report để biết chính xác PR/user/permission data nào có thể chuyển. Git LFS objects luôn phải được kiểm tra và chuyển riêng. Chỉ cutover khi branches, tags, commits, LFS, access, PR workflow, CI/CD, webhooks và rollback đều đã được xác minh.
