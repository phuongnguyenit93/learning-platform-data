# Lựa chọn công cụ nhập mã hoặc công cụ di chuyển của Atlassian

## 1. Mục tiêu bài học

Khi đưa mã nguồn vào Bitbucket Cloud, nhóm có thể nhập một Git repository bằng URL, tạo repository đích rồi push từ bản clone, hoặc dùng công cụ di chuyển chuyên dụng của Atlassian. Ba cách này đều có thể đưa Git commits sang đích, nhưng phạm vi dữ liệu và công việc sau chuyển đổi rất khác nhau.

**Bitbucket Cloud Migration Assistant (BCMA)** là công cụ do Atlassian phát triển để chuyển repository, pull request và một phần dữ liệu người dùng từ Bitbucket Server/Data Center sang Bitbucket Cloud. **Import repository** là chức năng nhập một Git repository bằng URL vào workspace. **Git mirror/push** là cách quản trị viên chủ động sao chép các refs Git sang repository mới bằng Git CLI.

Bài học thuộc chương **Di chuyển** của module `COLLABORATION_BITBUCKET`. Mục tiêu là chọn đúng phương pháp dựa trên nền tảng nguồn, số repository, nhu cầu giữ lịch sử cộng tác, quyền truy cập mạng, Git LFS và các cấu hình cần tái tạo.

Sau bài, bạn có thể:
- Phân biệt import repository, mirror/push và Bitbucket Cloud Migration Assistant.
- Chọn công cụ cho GitHub, GitLab, máy chủ Git tự quản lý, Bitbucket Server/Data Center hoặc SVN.
- Xác định dữ liệu nào được BCMA chuyển và dữ liệu nào cần xử lý thủ công.
- Đọc pre-migration report, nhận diện blocker và cảnh báo.
- Lập kế hoạch chuyển một repository hoặc nhiều project theo từng giai đoạn.
- Xử lý repository private, PAT, SSH, Git LFS, submodules, forks và repository lớn.
- Hiểu yêu cầu workspace, plan, phiên bản nguồn và quyền truy cập của BCMA.
- Chuẩn bị freeze window, kiểm tra dữ liệu và cutover.
- Xác minh branches, tags, commits, PRs, permissions, webhooks, merge checks và pipeline sau migration.
- Tránh các lỗi phổ biến như trùng slug, thiếu LFS objects, sai group membership hoặc mất liên kết fork.

> **Phạm vi:** Bài tập trung vào việc đưa Git code vào **Bitbucket Cloud**. BCMA dành cho chuyển Bitbucket Server/Data Center sang Cloud; không dùng BCMA như công cụ chung để chuyển Cloud-to-Cloud hoặc Data Center-to-Data Center. Khi chuyển giữa hai hệ thống Data Center, cần một kế hoạch riêng cho Git data, database, shared home, ứng dụng và cấu hình. Tính năng và giới hạn migration thay đổi theo phiên bản; luôn kiểm tra Marketplace compatibility, pre-migration report và tài liệu Atlassian tại thời điểm triển khai.

## 2. Phân biệt nhập Git repository và migration nền tảng

### 2.1. Git repository chứa những gì?

Git lưu lịch sử mã nguồn bằng các đối tượng commit, tree và blob. Một repository có thể chứa:
- Nhiều branch và tag.
- Commit history và thông tin tác giả/committer.
- Các file hiện tại cùng những phiên bản cũ trong lịch sử.
- Submodule references trong file `.gitmodules`.
- Git LFS pointer files trỏ tới binary nằm trong LFS storage.

Một thao tác clone/import/push Git thường chuyển **Git repository data**. Nó không tự động chuyển các đối tượng ngoài Git như pull request, comment, user, group, permission, webhook, build status hay cấu hình repository.

### 2.2. Migration nền tảng rộng hơn việc copy Git data

Khi chuyển từ Bitbucket Server/Data Center sang Bitbucket Cloud, nhóm thường cần giữ thêm:
- Pull request title, description, trạng thái và code diff.
- Comment, task, tác giả và reviewer của PR.
- Danh sách user cần có mặt ở workspace mới.
- Group, permission hoặc branch model nếu phiên bản BCMA và loại workspace hỗ trợ.
- Liên kết Jira, CI/CD, webhook và quy trình review.
- Quy tắc bảo vệ branch, default reviewers và merge checks.

Không phải tất cả các mục trên đều được BCMA chuyển. Một số dữ liệu chỉ được chuyển trong workspace do Atlassian Administration quản lý; một số phải cấu hình lại sau migration.

**Quy tắc quan trọng:** nếu mục tiêu chỉ là đưa mã nguồn và lịch sử Git vào một repository mới, importer hoặc Git push thường đủ. Nếu cần giữ lịch sử cộng tác Bitbucket, hãy đánh giá BCMA trước.

## 3. Ba phương pháp chính và cách lựa chọn

| Phương pháp | Nguồn phù hợp | Dữ liệu chính | Khi nên chọn |
| --- | --- | --- | --- |
| **Import repository** trên Bitbucket Cloud | GitHub, GitLab, SourceForge, CodePlex hoặc máy chủ Git có URL truy cập được | Bản clone Git repository | Một hoặc một số repository độc lập; không cần PR history hay user metadata |
| **Git mirror / push** | Git repository private, self-hosted, nội bộ hoặc nguồn cần script/batch | Git refs và object được clone; không gồm metadata nền tảng | Nguồn không thể truy cập từ Cloud importer, cần kiểm soát CLI hoặc tự động hóa nhiều repository |
| **Bitbucket Cloud Migration Assistant (BCMA)** | Bitbucket Server/Data Center sang Bitbucket Cloud | Git repository, một phần PR data, user và một số group/permission theo điều kiện | Chuyển nền tảng Bitbucket và muốn giữ lịch sử review/cộng tác |

### 3.1. Cây quyết định

```text
Nguồn hiện tại là gì?
       |
       +-- Bitbucket Server / Data Center
       |       |
       |       +-- Đích là Bitbucket Cloud?
       |       |       |
       |       |       +-- Cần PR history / users / migration report?
       |       |               |
       |       |               +-- Có -> Đánh giá BCMA
       |       |               +-- Không -> Import URL hoặc Git mirror/push
       |       |
       |       +-- Đích là Data Center khác?
       |               +-- Dùng kế hoạch Git + platform migration riêng
       |
       +-- GitHub / GitLab / Git server khác
       |       |
       |       +-- URL truy cập được, chỉ cần Git history?
       |               +-- Có -> Import repository
       |               +-- Không -> Git mirror/push
       |
       +-- SVN hoặc hệ thống chưa dùng Git
               +-- Chuyển đổi sang Git trước, sau đó import/push
```

### 3.2. Ví dụ chọn công cụ

- Một nhóm cần đưa một repository GitHub public vào Bitbucket Cloud và chỉ cần commits/branches/tags: dùng **Import repository**.
- Một công ty chuyển 150 repository từ Bitbucket Data Center, muốn giữ pull requests và một phần user/group metadata: đánh giá **BCMA**, chạy thử theo project và batch.
- Một Git server private chỉ truy cập qua VPN nội bộ, Cloud importer không thể kết nối: dùng **Git mirror/push** từ máy migration được cấp quyền.
- Một hệ thống SVN cần chuyển lịch sử sang Git: chuyển đổi bằng quy trình SVN-to-Git trước; sau đó import/push repository Git mới.
- Một nhóm chỉ muốn chuyển một repository Bitbucket Data Center nhưng vẫn cần comment, task và PR history: cân nhắc BCMA thay vì clone/push đơn thuần.

## 4. Bitbucket Cloud Migration Assistant là gì?

BCMA là ứng dụng migration do Atlassian xây dựng và duy trì. Ứng dụng được cài trên Bitbucket Server/Data Center để tạo migration plan, kết nối workspace Cloud, chọn project/repository/user, chạy pre-migration checks và theo dõi kết quả.

Các lợi ích chính:
- Chọn project và repository cụ thể để chuyển.
- Chuyển theo giai đoạn thay vì phải chuyển tất cả cùng lúc.
- Có giao diện hướng dẫn và pre-migration report.
- Phát hiện một số vấn đề về user, project, repository name/slug và repository size trước khi chạy.
- Có thể chuyển một phần PR data và user data cùng Git repository.

BCMA được Atlassian cung cấp miễn phí để cài đặt/sử dụng. Tuy nhiên, workspace đích cần đáp ứng plan và điều kiện migration của Bitbucket Cloud; tài liệu hiện hành yêu cầu **Standard hoặc Premium** cho migration. Chi phí subscription Cloud, user count và Marketplace apps vẫn phải được dự toán riêng.

### 4.1. Điều kiện trước khi cài

- Nguồn phải là Bitbucket Server/Data Center ở phiên bản được BCMA hỗ trợ. Tài liệu hướng dẫn nêu phiên bản **7.0 trở lên**; hãy kiểm tra Marketplace compatibility matrix cho đúng bản Data Center đang chạy.
- Cài bản BCMA mới nhất tương thích với source instance.
- Có workspace Bitbucket Cloud đích; Atlassian khuyến nghị workspace thuộc organization được quản lý qua Atlassian Administration.
- Có quyền quản trị cần thiết trên source và destination.
- Có thể kết nối từ source instance tới các dịch vụ Atlassian cần thiết. Nếu source nằm sau firewall, kiểm tra yêu cầu outbound access tới atlassian.com.
- Chấp nhận bước kết nối và cho phép Atlassian truy cập dữ liệu migration theo quy trình/điều khoản của BCMA.
- Kiểm tra Standard/Premium plan và số user cần migrate.
- Chuẩn bị user có email duy nhất, hợp lệ; xử lý email lỗi hoặc trùng trước khi chạy.

### 4.2. Workspace đích phải được chọn đúng

Tạo hoặc chọn workspace phù hợp với tổ chức. Atlassian khuyến nghị tạo workspace trong admin.atlassian.com, đặc biệt khi tổ chức đã dùng Jira hoặc Confluence Cloud.

Không nên dùng personal/default workspace tự tạo cho từng tài khoản làm workspace đích của tổ chức. Việc đổi tên personal workspace không biến nó thành team/shared workspace có đầy đủ chức năng quản trị.

### 4.3. Chỉ chạy một migration tại một thời điểm

Tài liệu Atlassian hiện cảnh báo chạy nhiều migration đồng thời có thể làm migration thất bại. Lập lịch theo thứ tự và chờ migration hiện tại hoàn tất trước khi chạy migration tiếp theo.
## 5. BCMA chuyển dữ liệu nào?

Phạm vi thực tế phụ thuộc phiên bản, loại workspace và các lựa chọn trong migration plan. Bảng dưới đây tóm tắt tài liệu Atlassian; pre-migration report của plan cụ thể mới là căn cứ cuối cùng.

| Nhóm dữ liệu | Khả năng chuyển | Ghi chú |
| --- | --- | --- |
| Git repository | Có | Commit, branch và tag; project đích được tạo hoặc dùng project trùng tên |
| Pull requests | Có | Title, description, trạng thái open/merged/declined, code diff, comments, tasks, authors và reviewers |
| Users | Có lựa chọn | Tất cả user hoặc user liên quan đến repository/PR được chọn |
| Groups | Có điều kiện | Chỉ áp dụng cho workspace do Atlassian Administration quản lý; có lựa chọn phạm vi group |
| Permissions | Có điều kiện | Có thể chọn migrate permissions cho user/group trong workspace được quản lý qua Atlassian Administration |
| Branch permissions/branching models | Có điều kiện | Có lựa chọn riêng trong workspace được Atlassian Administration quản lý; vẫn phải kiểm tra lại sau migration |
| Project settings | Không đầy đủ | Không nên giả định mọi project configuration được giữ |
| Repository settings | Không đầy đủ | Default reviewers, webhooks, merge checks và build statuses cần kế hoạch cấu hình lại |
| Marketplace apps và app data | Không | Kiểm tra nhà cung cấp app để xuất/nhập riêng |

### 5.1. PR comments có thể hiển thị khác

BCMA có thể chuyển comments và tasks, nhưng các comment/task từng được lồng nhau có thể được hiển thị phẳng trong phần thân PR và sidebar. Một số comment cũ có thể xuất hiện ở khu vực outdated comments.

Không đánh giá migration PR chỉ bằng tổng số comment. Hãy mở PR đại diện, kiểm tra author/reviewer, trạng thái, diff, comment, task và các comment cũ.

### 5.2. Nhóm và permission cần đánh giá cẩn thận

Group/permission migration chỉ có ở workspace được quản lý qua Atlassian Administration. Nếu Cloud đã có group cùng tên với source, BCMA có thể thêm thành viên từ source vào group hiện hữu. Điều này có thể khiến một số user nhận quyền truy cập mới ngoài dự kiến.

Trước khi chọn migrate groups:
1. So sánh group names ở source và Cloud.
2. Xác định group nào được đồng bộ bằng IdP/SCIM.
3. Đối chiếu thành viên và quyền sản phẩm của từng group.
4. Kiểm tra user inactive hoặc email không hợp lệ.
5. Chạy thử và kiểm tra quyền sau migration.

Nếu user/group đang được đồng bộ bằng IdP bên thứ ba, tài liệu Atlassian có hướng dẫn chọn **Do not migrate groups** và lựa chọn permission phù hợp với nhóm đã tồn tại trên Cloud. Không chọn chỉ theo tên option; phải hiểu tác động của membership và permission thực tế.

## 6. Những dữ liệu BCMA không tự chuyển

Đây là phần cần dùng để quyết định có cần công cụ bổ sung hoặc checklist post-migration hay không.

| Dữ liệu/quan hệ | Tình trạng | Cách xử lý |
| --- | --- | --- |
| Git LFS binary objects | Không tự chuyển cùng Git repository | Di chuyển LFS objects riêng và thiết lập Git LFS ở Cloud |
| Fork relationship | Repository có thể chuyển nhưng mất liên kết fork/origin | Merge PR từ fork trước và ghi lại quan hệ cần tái tạo |
| Git submodules | Git data của repository được chuyển nhưng URL submodule không tự cập nhật | Sửa file .gitmodules, kiểm tra quyền truy cập và test recursive clone |
| PR attachments | Không chuyển | Lưu trữ/export theo quy định và gắn lại tài liệu cần thiết |
| PR activity feed | Không chuyển đầy đủ | Lưu bằng chứng cần thiết theo chính sách audit |
| Repository trùng tên/slug | Có thể bị loại khỏi migration hoặc báo lỗi | Đổi tên/slug ở source trước và lập mapping |
| Thay đổi chưa commit trên máy developer | Không chuyển | Commit/push hoặc stash và lưu an toàn trước freeze |
| Personal repositories | Không được hỗ trợ như repository thuộc project | Chuyển vào project thông thường ở source trước |
| Default reviewers | Không chuyển như repository setting | Thiết lập lại ở Cloud |
| Webhooks | Không chuyển | Tạo lại endpoint, secret và event subscriptions |
| Merge checks | Không chuyển đầy đủ | Cấu hình lại và kiểm tra enforcement |
| Build statuses | Không chuyển | Tích hợp lại CI/CD và publish status mới |
| Marketplace app data | Không thuộc BCMA | Làm việc với app vendor, kiểm tra Cloud equivalent |
| Passwords, SSH keys, app passwords và user settings | Không chuyển như thông tin xác thực sử dụng được | Cấu hình lại SSO/SCIM, SSH keys và token theo policy |
| Project settings/permissions | Không nên giả định được giữ nguyên | Rà soát và tạo lại trên Cloud |

### 6.1. Lưu ý về fork

BCMA có thể chuyển repository nằm trong fork hierarchy nhưng repository ở Cloud có thể mất liên kết fork/origin và trở thành repository bình thường. Atlassian khuyến nghị merge các PR đang mở từ fork trước migration để tránh mất dữ liệu hoặc hỏng ngữ cảnh cộng tác.

Nếu fork relationship là quan trọng đối với workflow, hãy ghi nhận source repository, fork owner, PR và target branch. Sau migration, quyết định tạo lại fork relationships theo khả năng của Cloud hoặc thay đổi workflow.

### 6.2. Lưu ý về Git LFS

Git LFS pointer nằm trong Git repository, nhưng binary thực tế nằm ở LFS storage. Vì vậy chuyển commits/branches/tags không có nghĩa các file LFS đã được chuyển.

Trước migration:
- Liệt kê pattern trong .gitattributes.
- Kiểm tra LFS objects đang tồn tại và có thể tải.
- Xác định quyền truy cập LFS ở source.
- Chuẩn bị storage/allowance ở Cloud.
- Sau migration, thiết lập Git LFS và upload các object tương ứng.
- Clone một branch có file LFS để xác minh pointer được resolve thành nội dung thật.

### 6.3. Lưu ý về wiki và issue tracker

Wiki của Bitbucket được lưu như repository riêng nên có thể export bằng Git clone. Với workspace do Atlassian Administration quản lý, wiki và issue tracker của Bitbucket không được hỗ trợ như tính năng Cloud tương ứng; issue có thể export hoặc chuyển sang Jira theo nhu cầu.

Không giả định rằng migration Git repository sẽ tự chuyển wiki, issue tracker hay nội dung Marketplace app.

## 7. Giới hạn và điểm cần xác minh trước khi chọn BCMA

Tài liệu Atlassian không phải lúc nào cũng được cập nhật đồng thời. Trang tổng quan Cloud migration methods có chỗ nêu repository limit **4 GB**, trong khi trang chi tiết “What gets migrated” hiện nêu repository rất lớn có giới hạn tối đa **10 GB**. Đây là khác biệt giữa các trang tài liệu công khai; không nên lấy một con số làm cam kết cho mọi phiên bản, plan hoặc repository.

Cách xử lý đúng:
1. Kiểm tra repository size thực tế ở source.
2. Kiểm tra giới hạn repository của workspace Cloud đích.
3. Cập nhật BCMA lên bản mới nhất được hỗ trợ.
4. Tạo migration plan và đọc pre-migration report.
5. Nếu repository gần/vượt giới hạn hoặc bị warning, xác nhận với Atlassian Support trước khi lên lịch production.
6. Không tự chia hoặc rewrite Git history chỉ để vượt giới hạn khi chưa có phương án bảo toàn commit identity và PR history.

Ngoài ra, tài liệu tổng quan cũ có thể mô tả permissions/groups chưa được migrate, trong khi tài liệu chi tiết hiện có lựa chọn groups, permissions và branch permissions cho Atlassian-administered workspaces. Hãy dựa vào lựa chọn và kết quả kiểm tra hiển thị trong đúng version BCMA đang chạy; vẫn cần post-migration permission audit.

## 8. Khi nào nên dùng Import repository?

Import repository là lựa chọn nhanh để đưa một Git repository vào Bitbucket Cloud khi có URL nguồn truy cập được.

### 8.1. Nguồn được hỗ trợ

Atlassian mô tả importer có thể nhận repository từ:
- GitHub.
- GitLab.
- SourceForge.
- CodePlex.
- Các Git-based hosting site khác.
- Máy chủ Git tự quản lý nếu có Git service và URL có thể truy cập.

Với GitHub/GitLab private, importer yêu cầu thông tin xác thực phù hợp, thường là personal access token. Nếu nguồn là máy chủ nội bộ không thể truy cập từ Internet, importer Cloud có thể không kết nối được; khi đó dùng Git mirror/push từ máy migration trong mạng được phép.

SVN không phải Git repository. Cần chuyển đổi SVN sang Git trước rồi mới import/push Git repository mới.

### 8.2. Quy trình Import repository qua giao diện

1. Mở Bitbucket Cloud workspace đích.
2. Chọn **Create → Repository**.
3. Trong trang tạo repository, chọn **Import repository**.
4. Chọn loại nguồn hoặc Git.
5. Nhập URL repository.
6. Nếu repository private, cung cấp thông tin xác thực/PAT theo yêu cầu của nguồn.
7. Chọn workspace và project đích.
8. Nhập repository name và kiểm tra slug.
9. Chọn private/public theo chính sách bảo mật.
10. Kiểm tra advanced settings.
11. Chọn **Import repository**.
12. Sau khi hoàn tất, clone repository Cloud và kiểm tra lịch sử Git.

Importer tạo một bản clone của Git repository trên Bitbucket Cloud. Nó không phải công cụ chuyển PR history, users, groups, permissions hoặc cấu hình Bitbucket Server/Data Center.

### 8.3. Kiểm tra sau import

```bash
# Clone repository mới từ Bitbucket Cloud:
git clone <bitbucket-cloud-repository-url>
cd <repository-folder>

# Xem branch và tag:
git branch -a
git tag --list

# Kiểm tra commit gần nhất:
git log --oneline --decorate -20

# Kiểm tra remote:
git remote -v
```

So sánh branch/tag và một số commit SHA đại diện với source. Nếu source có nhiều refs đặc biệt hoặc Git LFS, kiểm tra riêng thay vì cho rằng importer đã chuyển mọi thứ ngoài Git object store.
## 9. Khi nào nên dùng Git mirror/push?

Mirror/push phù hợp khi:
- Nguồn private hoặc chỉ truy cập trong mạng nội bộ.
- Importer không thể truy cập URL nguồn.
- Cần script hóa việc tạo repository và chuyển Git refs theo batch.
- Nhóm muốn kiểm soát thời điểm fetch, freeze và push.
- Chỉ cần Git repository data, không cần migration PR/users/platform metadata.

### 9.1. Mirror clone và push sang repository rỗng

Tạo repository rỗng ở Bitbucket Cloud trước. Không thêm README, tệp ignore hay license trong lúc tạo để tránh tạo lịch sử đích khác với nguồn.

Trên máy migration được phép truy cập source và destination:

```bash
# Tạo mirror clone từ source:
git clone --mirror <source-git-url> project-a.git
cd project-a.git

# Thêm remote đích:
git remote add destination <bitbucket-cloud-git-url>

# Kiểm tra refs sẽ được chuyển:
git show-ref

# Push mirror sang repository đích:
git push --mirror destination
```

Lệnh `git clone --mirror` lấy các refs mà source quảng bá và cấu hình repository ở chế độ mirror. Lệnh `git push --mirror` cập nhật các refs ở đích theo mirror source, kể cả xóa refs ở đích không có ở nguồn.

**Chỉ dùng `git push --mirror` khi repository đích rỗng hoặc bạn đã chủ động xác nhận sẽ thay thế toàn bộ refs ở đích.** Không dùng lệnh này để đồng bộ vào repository đang có commit của người khác.

### 9.2. Kiểm tra refs sau mirror push

```bash
# Trong mirror clone:
git ls-remote destination

# So sánh với source:
git ls-remote origin
```

Đối chiếu:
- `refs/heads/*` cho branches.
- `refs/tags/*` cho tags.
- SHA của default branch.
- Commit SHA đại diện ở các release quan trọng.

Git mirror không chuyển pull requests, comments, reviewers, users, group membership, permissions, webhooks, merge checks hoặc build statuses. Hãy xem đây là công cụ copy Git data.

### 9.3. Không dùng mirror push như migration platform

Mirror push không có pre-migration report và không hiểu các đối tượng nghiệp vụ của Bitbucket. Nó không tự:
- Tạo project/user/group theo cấu trúc nguồn.
- Chuyển PR status, comments hoặc tasks.
- Map user identity trong Cloud.
- Tạo webhook, default reviewers, merge checks hoặc branch restrictions.
- Chuyển Marketplace app data.
- Chuyển Git LFS binary objects nếu không thực hiện thêm bước LFS.

Nếu cần các dữ liệu trên, dùng BCMA hoặc lập kế hoạch chuyển thủ công qua API và kiểm tra từng loại dữ liệu.

## 10. Chuyển Git LFS và submodules riêng

### 10.1. Git LFS

Trước tiên kiểm tra LFS được dùng hay không:

```bash
git lfs version
git lfs ls-files
git check-attr -a -- path/to/large-file.bin
```

Khi dùng mirror clone, kiểm tra Git LFS có được cài và xác thực ở cả source/destination. Một quy trình tham khảo là fetch toàn bộ LFS objects từ remote nguồn, sau đó push các LFS objects cần thiết sang remote đích:

```bash
git lfs fetch --all origin
git lfs push --all destination
```

Chạy lệnh theo tài liệu Git LFS/Bitbucket Cloud của phiên bản đang dùng và xác nhận object đã tải lên. Không chỉ kiểm tra file pointer trong Git; hãy clone một commit có LFS file và mở nội dung thật.

### 10.2. Git submodules

Git submodule ghi URL repository phụ trong file .gitmodules. Sau khi chuyển repository chính, URL cũ có thể vẫn trỏ về máy chủ cũ.

Kiểm tra:

```bash
cat .gitmodules
git submodule status
git submodule update --init --recursive
```

Cập nhật URL submodule sang repository Cloud, xác minh quyền đọc của developer/CI và thử clone đệ quy từ một máy sạch.

Nếu submodule nằm trong project khác hoặc cần quyền riêng, kiểm tra token/SSH key được dùng bởi pipeline. Một repository chính import thành công không chứng minh toàn bộ submodule dependencies đã chuyển.

## 11. Quy trình tạo migration plan bằng BCMA

### 11.1. Kết nối source và Cloud workspace

Sau khi cài BCMA:

1. Mở khu vực **Manage your migration** hoặc **Migrate to Cloud** trong Bitbucket Server/Data Center.
2. Chọn **Create a new migration**.
3. Đặt tên migration plan.
4. Kết nối với workspace Cloud đã chuẩn bị.
5. Nhập source Bitbucket base URL.
6. Chọn destination workspace.
7. Xác nhận bước cho phép Atlassian truy cập migration data theo hướng dẫn trên giao diện.
8. Xác nhận kết nối.

### 11.2. Chọn repository và project

- Lọc theo project hoặc repository.
- Chọn project/repository cần migrate.
- Chọn user cần chuyển: tất cả hoặc chỉ user liên quan đến repository/PR được chọn.
- Chọn group và permission nếu workspace/phiên bản hỗ trợ.
- Chọn branch permissions và branching models nếu tùy chọn có sẵn.
- Xem project trùng tên: nếu project cùng tên tồn tại ở Cloud, BCMA có thể đưa repository vào project đó.
- Xem repository slug trùng lặp và xử lý trước khi chạy.

### 11.3. Đọc pre-migration checks

BCMA có thể kiểm tra:
- BCMA có phải bản mới nhất không.
- Cloud plan có phù hợp không.
- Destination workspace có được cấu hình đúng không.
- Active users có email duy nhất/hợp lệ không.
- Project name/description có ký tự/độ dài hợp lệ không.
- Repository nguồn có còn tồn tại không.
- Repository size có trong giới hạn không.
- Repository name/slug có trùng hoặc sai định dạng không.

Ý nghĩa trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Pass/green tick | Kiểm tra đạt | Tiếp tục review |
| Warning | Có rủi ro nhưng có thể tiếp tục | Đọc chi tiết, ghi owner và biện pháp giảm rủi ro |
| Error/blocker | Không thể chạy migration | Sửa lỗi, refresh checks rồi review lại |

Không bỏ qua warning chỉ vì giao diện cho phép chạy. Ví dụ group trùng tên có thể làm thay đổi membership; repository lớn có thể gặp vấn đề storage; email lỗi có thể làm user thành inactive.

### 11.4. Review, save hoặc run

Trước khi chọn Run:
- Đọc pre-migration report.
- Xác nhận repository/project scope.
- Xác nhận user/group/permission options.
- Xác nhận warning đã được chấp nhận bởi owner.
- Xác nhận destination không có dữ liệu xung đột.
- Xác nhận backup source và freeze window.
- Xác nhận đội hỗ trợ có mặt trong migration window.

Có thể Save migration plan để quay lại sau khi sửa blockers. Khi Run, theo dõi trạng thái và error details trong dashboard.

Atlassian cảnh báo chạy một migration tại một thời điểm. Migration có thể mất từ vài phút đến vài giờ tùy số repository, kích thước dữ liệu và tốc độ upload.

### 11.5. Nếu migration bị stop hoặc thất bại

Dừng một migration đang chạy có thể khiến phải bắt đầu lại. Dữ liệu đã chuyển một phần có thể vẫn tồn tại trong Cloud workspace. Khi chạy lại, cần xem repository nào đã được tạo và xử lý xung đột theo hướng dẫn Atlassian; không tạo nhiều bản copy cùng slug hoặc xóa dữ liệu đích một cách tùy tiện.

Migration có thể kết thúc với trạng thái thành công nhưng vẫn có lỗi ở một số mục. Hãy mở destination workspace, kiểm tra repository cụ thể và quyết định chạy lại, xử lý thủ công hoặc liên hệ Support.

## 12. Pre-migration checklist cho cả ba phương pháp

### 12.1. Inventory source

Lập danh sách:
- Project, repository name và slug.
- Repository size và tốc độ tăng.
- Branch, tag, default branch và commit SHA quan trọng.
- Fork hierarchy và open PR từ fork.
- PR open/merged/declined và reviewer.
- Git LFS files và storage usage.
- Submodules, wiki, issue tracker và Downloads.
- User, group, permissions và branch restrictions.
- Webhooks, merge checks, default reviewers, build statuses.
- Marketplace apps và external integrations.
- CI/CD systems, deployment keys và credentials.

### 12.2. Chuẩn bị destination

- Chọn workspace do tổ chức quản lý.
- Chọn Standard/Premium plan phù hợp với số user và nhu cầu.
- Kiểm tra repository name/slug uniqueness.
- Xác định project mapping.
- Kiểm tra storage và LFS allowance.
- Chuẩn bị SSH keys, access tokens và group mapping.
- Xác định chính sách public/private.
- Chuẩn bị SSO/SCIM/Atlassian Guard nếu tổ chức sử dụng.
- Chuẩn bị pipeline secrets, webhooks và Jira integration.

### 12.3. Chuẩn bị source và người dùng

- Merge hoặc đóng PR không còn cần thiết, đặc biệt PR từ forks.
- Yêu cầu developer commit/push thay đổi local chưa được chia sẻ.
- Xóa/đổi tên repository trùng slug theo mapping đã duyệt.
- Xử lý personal repositories bằng cách chuyển vào project thông thường nếu dùng BCMA.
- Xác minh email user duy nhất/hợp lệ.
- Đánh giá inactive users và group memberships.
- Thông báo freeze window và quy định không ghi vào source trong cutover.

### 12.4. Bảo mật credential

- Dùng PAT/access token có quyền tối thiểu cần thiết.
- Không đặt token/password trong URL, source code, script commit hoặc shell history.
- Dùng secret manager hoặc cơ chế credential store phù hợp.
- Không chia sẻ credential nguồn cho cả nhóm migration nếu chỉ một service account cần dùng.
- Thu hồi hoặc rotate token tạm sau migration.
- Kiểm tra log migration để bảo đảm không ghi lộ credential.
## 13. Cutover và kiểm tra sau migration

### 13.1. Kiểm tra Git data

Với từng repository:
- So sánh số branch và tag.
- So sánh default branch.
- Kiểm tra commit SHA ở các mốc release.
- Kiểm tra merge base và commit history.
- Clone từ Cloud bằng một máy sạch.
- Kiểm tra Git LFS objects.
- Kiểm tra recursive submodule clone.
- Kiểm tra repository visibility và access.

### 13.2. Kiểm tra collaboration data

Nếu dùng BCMA:
- Mở PR đại diện ở từng trạng thái.
- So sánh title, description, status, diff, author, reviewer, comments và tasks.
- Kiểm tra comment cũ/outdated comments.
- Kiểm tra branch permissions/branching models nếu đã chọn migrate.
- Kiểm tra user/group membership và permission effective.
- Xác minh fork relationships có mất liên kết như dự kiến không.

### 13.3. Cấu hình lại dữ liệu không tự chuyển

Sau migration, lập checklist riêng cho:
- Default reviewers.
- Branch permissions/restrictions.
- Merge checks.
- Webhooks và secret signing.
- Build statuses và CI integration.
- Jira links/commit association.
- Marketplace apps và app data.
- SSH keys, access tokens và credential.
- Git LFS.
- Submodules.
- Wiki/issue tracker nếu còn dùng.
- Project settings, description và permissions.

Không coi trạng thái migration COMPLETE là nghiệm thu cuối cùng. Nghiệm thu chỉ hoàn tất khi developer, reviewer và CI có thể sử dụng repository đích theo workflow đã thống nhất.

### 13.4. Cutover người dùng và CI/CD

1. Đưa source vào read-only hoặc khóa quyền ghi trong freeze window.
2. Chạy migration cuối theo công cụ đã chọn.
3. Xác minh repository và PR data.
4. Cập nhật remote URL trong local clone:

`````````bash
git remote set-url origin <bitbucket-cloud-repository-url>
git remote -v
`````````

5. Cập nhật pipeline variables, SSH keys, access tokens và webhook endpoints.
6. Chạy pipeline thử, kiểm tra clone/fetch/push và pull request.
7. Công bố URL mới, hướng dẫn cập nhật clone và đầu mối hỗ trợ.
8. Giữ source cũ ở trạng thái read-only trong thời gian đối soát theo retention policy.
9. Chỉ ngừng hệ thống cũ sau khi owner xác nhận dữ liệu và workflow đã nghiệm thu.

## 14. Tình huống lựa chọn và lỗi thường gặp

| Tình huống/lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Import URL không kết nối được | Source private hoặc firewall chặn Cloud importer | Dùng PAT hợp lệ hoặc Git mirror/push từ mạng nội bộ |
| BCMA không cài được | Source version không tương thích hoặc app cũ | Kiểm tra Marketplace compatibility và cập nhật app |
| BCMA báo workspace/plan không hợp lệ | Workspace không phù hợp hoặc plan không đáp ứng migration | Chuẩn bị workspace organization và Standard/Premium |
| User chuyển thành inactive | Email không hợp lệ/không duy nhất | Sửa email trước migration, rà soát account mapping |
| Group migration làm user có thêm quyền | Group cùng tên ở Cloud được hợp nhất membership | Đánh giá group collisions trước khi chọn migrate groups |
| Permission không giống source | Workspace type hoặc lựa chọn migration không hỗ trợ đầy đủ | Kiểm tra Atlassian-administered workspace và audit permissions |
| Repository không migrate | Slug trùng, project invalid hoặc size vượt giới hạn | Đọc preflight report và sửa blocker |
| Repository fork mất liên kết | BCMA chuyển repository nhưng không giữ fork association | Merge PR từ fork trước; ghi nhận quan hệ cần tái tạo |
| LFS file chỉ hiện pointer | LFS binary chưa được chuyển | Chuyển LFS objects riêng và test clone |
| Submodule update thất bại | File .gitmodules vẫn trỏ URL cũ hoặc credential thiếu | Cập nhật URL và quyền truy cập |
| PR thiếu attachment | Attachment không nằm trong phạm vi migration | Export/retain riêng theo chính sách |
| PR comments hiển thị khác | Nested comments/tasks bị flatten hoặc outdated | Kiểm tra comment ở sidebar/outdated section |
| Webhook không chạy | Webhook không được migrate | Tạo lại URL, secret, event và kiểm tra delivery |
| Merge PR không bị chặn như trước | Merge checks chưa được tái cấu hình | Tạo lại checks và thử PR vi phạm policy |
| Git mirror xóa refs đích | Mirror push đồng bộ cả việc xóa refs không có ở nguồn | Chỉ push vào repository rỗng hoặc có phê duyệt thay thế refs |
| Mirror push thiếu PR | Git refs không chứa metadata PR | Dùng BCMA nếu cần PR history |
| SVN không import trực tiếp | SVN không phải Git repository | Chuyển SVN sang Git trước khi import |
| Migration chạy đồng thời bị lỗi | BCMA có known issue với concurrent migration | Chỉ chạy một migration tại một thời điểm |
| Migration dừng giữa chừng | Partial data còn ở workspace đích | Đọc migration detail và xử lý partial repos trước khi chạy lại |
| Developer push nhầm về source cũ | Remote URL chưa đổi hoặc source chưa khóa | Freeze source, cập nhật remotes và kiểm tra commit divergence |


## 15. Bài thực hành: chọn công cụ cho ba hệ thống

### 15.1. Bối cảnh

Một công ty muốn tập trung mã nguồn vào Bitbucket Cloud. Họ có ba nguồn:

| Nguồn | Quy mô | Nhu cầu |
| --- | --- | --- |
| GitHub organization | 4 repository public, 2 private | Chỉ cần Git history và tags |
| Bitbucket Data Center | 35 repository, nhiều PR, users, branch permissions | Muốn giữ PR history và một phần user/group metadata |
| SVN | 1 repository legacy | Muốn giữ commit history khi chuyển sang Git |

### 15.2. Phần A — Chọn phương pháp

- GitHub: dùng Import repository nếu URL/PAT được chấp nhận và không cần PR metadata.
- Bitbucket Data Center: lập BCMA plan, kiểm tra destination workspace, users/groups, PR scope và pre-migration report.
- SVN: chuyển đổi thành Git repository theo quy trình SVN-to-Git, sau đó push/import Git data.

Giải thích vì sao dùng cùng một phương pháp cho cả ba nguồn sẽ tạo thêm công việc hoặc làm mất dữ liệu cộng tác.

### 15.3. Phần B — Kiểm tra giới hạn và ngoại lệ

Cho repository Data Center có:
- 8 GB Git data.
- 1 GB LFS data.
- 3 fork repositories.
- 12 open PR.
- 4 webhook.
- 2 Marketplace apps.

Hãy lập bảng cho biết:
- Dữ liệu nào BCMA có thể chuyển.
- Dữ liệu nào cần chuyển riêng.
- Rủi ro fork và open PR.
- Giới hạn repository cần xác nhận trong preflight.
- Các app/integration phải kiểm tra với vendor.
- Cách xác minh LFS sau migration.

### 15.4. Phần C — Thiết kế cutover

Lập lịch:
1. Inventory và cleanup.
2. Tạo Cloud workspace và chuẩn bị plan.
3. Test migration.
4. Xử lý blockers/warnings.
5. Freeze source.
6. Run migration hoặc final import/push.
7. Validate repository/PR/users/permissions.
8. Cấu hình lại webhook, merge checks, reviewers, CI.
9. Cập nhật remote URLs và thông báo.
10. Giữ source read-only cho đến khi nghiệm thu.

### 15.5. Biên bản quyết định

`````````text
Migration project: [name]
Source platform: [GitHub / GitLab / Bitbucket DC / SVN / other]
Destination workspace: [workspace]
Destination plan: [Standard / Premium]
Chosen method: [Importer / Git mirror-push / BCMA / Convert to Git]

Repository inventory:
  Projects: [count]
  Repositories: [count]
  Largest Git repository: [size]
  LFS data: [size]
  Forks: [count]
  Open PRs: [count]
  Duplicate slugs: [count]
  Submodules: [count]

BCMA:
  Source version: [version]
  BCMA version: [version]
  Compatibility: [pass / needs review]
  Pre-migration blockers: [list]
  Warnings accepted by: [owner]
  Users/groups options: [selection]
  Branch permissions option: [selection]
  Migration window: [date/time]

Manual migration:
  LFS transfer: [owner/status]
  Submodule URL updates: [owner/status]
  Webhooks: [owner/status]
  Merge checks: [owner/status]
  Default reviewers: [owner/status]
  Marketplace apps: [vendor/plan]

Validation:
  Branch/tag/commit comparison: [pass/fail]
  PR review history: [pass/fail/not applicable]
  Permission audit: [pass/fail]
  LFS clone test: [pass/fail]
  CI/CD test: [pass/fail]
  Jira integration: [pass/fail]
  Cutover approval: [owner/date]
  Source retention: [policy]
`````````

## 16. Câu hỏi tự kiểm tra

1. Import repository khác BCMA ở điểm nào?
2. Khi nào nên dùng Git mirror/push?
3. BCMA được thiết kế cho hướng migration nào?
4. BCMA có chuyển Git branches, tags và commits không?
5. Những trường dữ liệu PR nào được chuyển?
6. Vì sao Import repository không giữ PR history của nền tảng nguồn?
7. Điều kiện phiên bản nguồn và Cloud plan của BCMA là gì?
8. Vì sao workspace đích nên được quản lý trong Atlassian Administration?
9. Tại sao không nên chạy nhiều BCMA migrations đồng thời?
10. Pre-migration report giúp phát hiện loại vấn đề nào?
11. Warning khác blocker ra sao?
12. Vì sao group trùng tên ở Cloud có thể tạo permission escalation?
13. Branch permissions và branching models được migrate trong điều kiện nào?
14. Git LFS binary objects có tự chuyển cùng Git repository không?
15. Fork relationship thay đổi như thế nào sau BCMA?
16. Tại sao phải xử lý open PR từ fork trước migration?
17. Vì sao phải cập nhật file .gitmodules sau khi chuyển repository?
18. Những repository settings nào thường phải cấu hình lại?
19. Lệnh git push --mirror có thể xóa refs ở đích trong trường hợp nào?
20. SVN cần làm gì trước khi dùng Bitbucket importer?
21. Tại sao cần freeze source trong cutover window?
22. Những kiểm tra nào cần hoàn thành trước khi công bố workspace Cloud mới?

## 17. Checklist hoàn thành

- [ ] Tôi phân biệt import Git repository, Git mirror/push và BCMA.
- [ ] Tôi chọn công cụ theo nguồn, đích và loại metadata cần giữ.
- [ ] Tôi biết importer tạo clone Git và cần URL truy cập được.
- [ ] Tôi biết nguồn private cần PAT/credential phù hợp hoặc mirror push.
- [ ] Tôi biết SVN phải được chuyển đổi thành Git trước.
- [ ] Tôi hiểu BCMA dành cho Bitbucket Server/Data Center sang Cloud.
- [ ] Tôi kiểm tra source version, BCMA compatibility, Cloud workspace và plan.
- [ ] Tôi biết BCMA có pre-migration report và không nên chạy nhiều migration cùng lúc.
- [ ] Tôi phân biệt dữ liệu Git, PR, user, group, permission và repository settings.
- [ ] Tôi kiểm tra giới hạn size qua preflight và tài liệu hiện hành.
- [ ] Tôi xử lý repository trùng slug, personal repo và fork hierarchy.
- [ ] Tôi biết Git LFS objects cần chuyển riêng.
- [ ] Tôi cập nhật submodule URLs sau migration.
- [ ] Tôi tạo lại default reviewers, webhooks, merge checks và build statuses.
- [ ] Tôi kiểm tra Marketplace app data và Jira integration riêng.
- [ ] Tôi dùng lệnh mirror push cẩn thận, chỉ khi hiểu tác động tới refs đích.
- [ ] Tôi test migration trong staging trước production.
- [ ] Tôi freeze source và cập nhật remote URLs trong cutover.
- [ ] Tôi kiểm tra branches, tags, commits, PRs, permissions, LFS và CI/CD.
- [ ] Tôi chỉ kết thúc migration khi có owner xác nhận nghiệm thu.

**Kết luận:** Chọn công cụ theo phạm vi dữ liệu cần giữ. Import repository hoặc Git mirror/push phù hợp khi chỉ cần chuyển Git history; Bitbucket Cloud Migration Assistant phù hợp hơn khi chuyển từ Bitbucket Server/Data Center sang Cloud và cần thêm PR/user metadata. Dù dùng phương pháp nào, nhóm vẫn phải kiểm tra Git LFS, submodules, fork relationships, repository settings, permissions, webhooks, merge checks và CI/CD. Pre-migration report, staging test, freeze window và post-migration validation là các bước quyết định để tránh mất lịch sử cộng tác hoặc mở sai quyền truy cập.

## Tài liệu tham khảo chính thức

- [Cloud migration methods for Bitbucket — Atlassian Support](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/)
- [Use the Bitbucket Cloud Migration Assistant to migrate — Atlassian Support](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/)
- [What gets migrated with Bitbucket Cloud Migration Assistant — Atlassian Support](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/)
- [Bitbucket pre-migration checklist — Atlassian Support](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/)
- [After migrating to Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/)
- [Import a repository — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/import-a-repository/)
- [Import a repository from GitHub or GitLab — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/import-a-repository-from-github-or-gitlab/)
- [Import or convert code from an existing tool — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/import-or-convert-code-from-an-existing-tool/)
- [Migrate from SVN to Git — Atlassian Git Tutorial](https://www.atlassian.com/git/tutorials/migrating-overview)
- [Git convert: Migrate from SVN to Git — Atlassian Git Tutorial](https://www.atlassian.com/git/tutorials/migrating-convert)
- [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Use Git LFS with existing Bitbucket repositories — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/)
- [Git clone — Git Documentation](https://git-scm.com/docs/git-clone)
- [Git push — Git Documentation](https://git-scm.com/docs/git-push)
- [Bitbucket Cloud Migration Assistant — Atlassian Marketplace](https://marketplace.atlassian.com/apps/1226610/bitbucket-cloud-migration-assistant)
