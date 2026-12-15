# Sao lưu mã, LFS, wiki và kiểm kê metadata cộng tác riêng biệt trong Bitbucket Cloud

Một bản `git clone` thông thường giúp lấy mã nguồn về máy, nhưng **không phải bản sao lưu đầy đủ của mọi dữ liệu trong Bitbucket**. Lịch sử Git, tệp lớn Git LFS, wiki, pull request (PR), bình luận, webhook, quyền truy cập, Pipelines và dữ liệu Jira nằm ở những lớp khác nhau. Nếu chỉ lưu thư mục source hoặc tải file ZIP từ giao diện, nhóm có thể mất dữ liệu LFS, lịch sử review, cấu hình tích hợp hoặc khả năng phục hồi release.

Bài thuộc chương **Dữ liệu và hiệu năng** của mô-đun **COLLABORATION_BITBUCKET**. Trong quá trình cộng tác qua workspace, repository Git, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật, sao lưu cần giữ được cả **mã có thể checkout** lẫn **bằng chứng cộng tác và cấu hình vận hành**. Nội dung dưới đây tập trung vào Bitbucket **Cloud** và cách tổ chức backup độc lập cho từng loại dữ liệu.

> **Phạm vi và mốc sản phẩm:** Atlassian đã gỡ **Bitbucket Cloud native Wiki và Issue tracker khỏi giao diện và API vào ngày 20/08/2026**. Vì vậy, phần wiki/issue tracker trong bài là hướng dẫn bảo toàn bản sao đã tạo trước thời điểm đó và xử lý dữ liệu còn lưu trong backup. Tính đến **15/12/2026**, không được giả định có thể mở hoặc clone native Wiki/Issues từ Bitbucket Cloud như trước. Các tên repository, commit, đường dẫn và số liệu trong ví dụ đều giả định.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Git repository**, **Git LFS objects**, **wiki repository**, **Pipelines artifacts**, **Packages** và **collaboration metadata**.
2. Tạo bản sao Git đầy đủ bằng `git clone --mirror`, hiểu phạm vi refs và lịch sử được giữ lại.
3. Sao lưu **Git LFS payloads** riêng, không nhầm pointer file với nội dung tệp thật.
4. Hiểu vì sao ZIP/archive của repository không thay thế được backup Git + LFS.
5. Biết wiki Bitbucket Cloud từng là một Git repository riêng và cần được clone riêng trước khi sunset.
6. Nắm tình trạng hiện tại của native Wiki và Issue tracker sau ngày **20/08/2026**.
7. Kiểm kê PR, comments, review activity, tasks, branch restrictions, webhooks, permissions, deployments và cấu hình repository/workspace.
8. Dùng REST API chỉ đọc, xử lý pagination và lưu dữ liệu có cấu trúc.
9. Tách dữ liệu Bitbucket khỏi dữ liệu Jira/Confluence và các hệ thống bên ngoài.
10. Thiết kế lịch backup, retention, mã hóa, kiểm tra tính toàn vẹn và diễn tập restore.
11. Phân biệt khả năng backup nội bộ của Atlassian với bản sao lưu do tổ chức tự quản lý.
12. Lập checklist và ma trận phục hồi để chứng minh một bản backup thực sự dùng được.

## 2. Bốn lớp dữ liệu cần sao lưu riêng

| Lớp dữ liệu | Bao gồm | Phương pháp bảo toàn | Không tự bao gồm |
| --- | --- | --- | --- |
| **Git source** | Commit objects, branch refs, tags và lịch sử Git. | `git clone --mirror`, kiểm tra refs/objects, lưu bare repository. | LFS payload, PR/comments, settings, webhook, Jira. |
| **Git LFS** | Nội dung nhị phân lớn được tham chiếu bởi LFS pointer. | `git lfs fetch --all`, kiểm tra object, lưu cùng bản mirror hoặc kho backup riêng. | Metadata PR, quyền truy cập và cấu hình release. |
| **Wiki (lịch sử Bitbucket Cloud)** | Các trang wiki, tệp đính kèm và lịch sử wiki repository. | Trước sunset: clone riêng wiki Git repository; sau sunset: dùng bản clone/archive đã lưu. | Git repository mã nguồn và PR metadata. |
| **Collaboration metadata** | PR, comments, review activity, tasks, branch rules, webhook, permissions, deployment records và cấu hình. | REST API, export có cấu trúc, inventory và snapshot cấu hình. | Không được tự động tạo lại đầy đủ chỉ từ Git mirror. |

Các dữ liệu khác cũng cần kiểm kê: **Pipelines logs/artifacts, Packages, Downloads, snippets, SSH/deploy keys, access tokens, secured variables, Jira issues và Confluence pages**. Không gom chúng vào nhãn chung “source backup” rồi cho rằng đã bảo vệ hết.

### Sơ đồ các bản sao

```mermaid
flowchart TD
    A["Bitbucket Cloud workspace"] --> B["Git repository"]
    A --> C["Git LFS object storage"]
    A --> D["Historical Wiki repository"]
    A --> E["Collaboration metadata"]
    A --> F["Pipelines / Deployments / Packages"]
    A --> G["External Atlassian apps"]

    B --> B1["Mirror clone + Git integrity check"]
    C --> C1["LFS fetch --all + object validation"]
    D --> D1["Wiki mirror created before 20-Aug-2026"]
    E --> E1["REST exports + settings inventory"]
    F --> F1["Artifact/package/deployment inventory"]
    G --> G1["Jira / Confluence backup separately"]

    B1 --> H["Encrypted, versioned, offsite backup"]
    C1 --> H
    D1 --> H
    E1 --> H
    F1 --> H
    G1 --> H
```

## 3. Hiểu giới hạn của backup do Atlassian vận hành

Atlassian có cơ chế dự phòng và snapshot cho Bitbucket Cloud, nhưng **khả năng phục hồi của nhà cung cấp không thay thế bản backup do tổ chức kiểm soát**.

Theo tài liệu Support hiện hành:

- Repository source được lưu trên hạ tầng có dự phòng và được nhân bản sang vùng địa lý khác.
- Snapshot dữ liệu repository được tạo **mỗi giờ** và lưu trong AWS.
- Database chứa dữ liệu như tài khoản, issues và comments cũng có replication/snapshot.
- Support có thể hỗ trợ khôi phục **core repository content** trong cửa sổ **7 ngày** sau khi mất dữ liệu.
- Atlassian nêu rõ họ **không thể phục hồi metadata hoặc nội dung đã bị xóa quá 7 ngày**.

Điều này có nghĩa:

1. Snapshot phía Atlassian là một phần của độ bền dịch vụ và hỗ trợ disaster recovery.
2. Người dùng không có quyền tự chọn mọi snapshot, tự tải toàn bộ snapshot hoặc tự khôi phục mọi metadata bằng một nút.
3. Khôi phục core Git repository không đồng nghĩa khôi phục PR comments, webhook, branch restrictions, credentials, Jira hay wiki đã bị gỡ.
4. Không đợi xảy ra sự cố mới hỏi Support về bản sao của nhiều năm trước.
5. Mỗi tổ chức vẫn cần backup riêng, retention phù hợp và kiểm thử restore định kỳ.

**Nguyên tắc:** Dùng cơ chế của Atlassian cho khả năng phục hồi nền tảng; dùng backup do tổ chức quản lý để đáp ứng yêu cầu khôi phục, audit, migration và lưu trữ dài hạn.

## 4. Sao lưu Git repository bằng mirror clone

Atlassian khuyến nghị dùng **mirror clone** để sao lưu một repository. `git clone --mirror` tạo một **bare repository**, không có working directory; nó giữ full commit history và các extended refs của remote repository, đồng thời cấu hình remote tracking tương ứng.

### 4.1. Tạo mirror

Lấy clone URL chính xác từ nút **Clone** của repository. Ví dụ:

```bash
# Thay URL bằng clone URL thực của repository.
# Dùng SSH hoặc HTTPS credential manager được tổ chức phê duyệt.
git clone --mirror \
  git@ssh.bitbucket.org:acme-dev/orders-api.git \
  orders-api.git
```

Nếu dùng HTTPS, hãy dùng credential manager hoặc cơ chế token hợp lệ; **không nhúng password/token trực tiếp vào command line hoặc file script**.

### 4.2. Kiểm tra refs và object

```bash
# Xem danh sách refs có trong bản mirror.
git -C orders-api.git show-ref

# Kiểm tra tính nhất quán của Git objects.
git -C orders-api.git fsck --full

# Xem remote được mirror clone cấu hình.
git -C orders-api.git remote -v
```

Kết quả cần đối chiếu:

- Các branch quan trọng và branch release.
- Git tags dùng cho version/release.
- Commit mới nhất ở các refs cần bảo toàn.
- Kết quả `git fsck --full` không báo object thiếu/hỏng.
- Thời điểm backup và repository URL/UUID được ghi vào manifest.

**Lưu ý:** Mirror clone là bản sao của Git repository. Nó không phải bản sao của toàn bộ workspace, quyền, PR, comments, Pipelines, Packages hay dữ liệu LFS payload.

### 4.3. Lưu bản mirror

Có thể lưu thư mục bare repository thành archive:

```bash
tar -czf orders-api-git-mirror.tar.gz orders-api.git
sha256sum orders-api-git-mirror.tar.gz
```

Trên Windows PowerShell, có thể dùng `Compress-Archive` để nén và `Get-FileHash -Algorithm SHA256` để tạo checksum. Lưu checksum cùng manifest; kiểm tra hash khi sao chép sang kho backup hoặc khi restore.

### 4.4. Sao lưu nhiều repository

Atlassian có tài liệu về một script bulk backup mẫu, nhưng chính Atlassian ghi rõ script đó là **third-party/unofficial và không được Support hỗ trợ chính thức**. Nếu dùng công cụ bulk:

- Đọc toàn bộ script và kiểm tra nguồn tải.
- Chạy thử trên workspace sandbox.
- Giới hạn quyền token ở mức Read cần thiết.
- Không dùng `chmod 777` hay chia sẻ token qua command history.
- Ghi nhận repository nào thất bại hoặc bị bỏ qua; không coi script exit 0 là đủ.
- Đối chiếu tổng số repository trong inventory với số bản mirror thực sự được tạo.

## 5. Khôi phục Git mirror và những rủi ro của `--mirror`

Một bản backup chỉ có giá trị khi có thể restore vào một repository khác.

### 5.1. Khôi phục vào repository đích mới, đang trống

```bash
# Chỉ dùng target repository mới, đang trống và đã được duyệt.
git -C orders-api.git remote add restore \
  git@ssh.bitbucket.org:acme-dev/orders-api-restore.git

# Kiểm tra trước những ref sẽ được push.
git -C orders-api.git push --mirror --dry-run restore

# Chỉ sau khi review output mới thực hiện.
git -C orders-api.git push --mirror restore
```

`git push --mirror` đồng bộ refs từ mirror sang đích. Nó có thể **force-update hoặc xóa refs trên remote đích** để làm cho đích khớp với bản mirror. Vì vậy:

- Không chạy với remote production đang có người phát triển mà chưa có kế hoạch.
- Không dùng một repository đang chứa dữ liệu cần giữ.
- Xem output của `--dry-run`, xác minh target URL và owner.
- Lưu trạng thái target trước khi restore nếu đây không phải repository trống.
- Kiểm tra branch protection, default branch và permissions sau khi Git data được push.

### 5.2. Kiểm tra sau restore

```bash
git ls-remote restore
git clone git@ssh.bitbucket.org:acme-dev/orders-api-restore.git restored-worktree
git -C restored-worktree log --oneline -10
git -C restored-worktree tag --list
```

So sánh branch/tag, commit SHA và một số file quan trọng với manifest backup. Một Git mirror thành công không chứng minh các webhook, PR hoặc pipeline đã được tái tạo.

## 6. Git LFS phải sao lưu payload riêng

Git LFS lưu tệp lớn bên ngoài Git object database. Trong commit, Git thường lưu **pointer file** chứa OID/hash và kích thước; nội dung thật được tải từ LFS object storage.

```text
Trong Git commit:
  version https://git-lfs.github.com/spec/v1
  oid sha256:<object-hash>
  size <file-size>

Trong LFS storage:
  <object-hash> → nội dung nhị phân thật
```

Vì vậy, `git clone --mirror` bảo toàn Git history và pointer, nhưng **không được xem là đã có đủ mọi LFS objects** nếu chưa fetch riêng.

### 6.1. Tải toàn bộ LFS objects

Trong mirror repository, sau khi đã cài Git LFS và xác thực hợp lệ:

```bash
git -C orders-api.git lfs fetch --all origin
```

`--all` yêu cầu tải các LFS objects được tham chiếu bởi refs mà Git LFS có thể truy cập trong repository. Không chỉ fetch file ở HEAD nếu mục tiêu là giữ dữ liệu cần cho branch/tag và lịch sử.

### 6.2. Kiểm kê và kiểm tra

```bash
# Liệt kê các LFS paths/pointers trên refs.
git -C orders-api.git lfs ls-files --all

# Kiểm tra tính toàn vẹn các LFS objects có trong local LFS storage.
git -C orders-api.git lfs fsck
```

Đối chiếu số lượng/định danh LFS objects với manifest của backup. Nếu tổ chức có công cụ lưu trữ object riêng, lưu checksum và mapping từ OID sang vị trí backup.

### 6.3. Vì sao ZIP từ Bitbucket không đủ?

Atlassian nêu rõ repository archives tải từ Bitbucket Cloud **không bao gồm Git LFS files thực tế**. Archive chỉ chứa pointer references. Vì vậy:

- ZIP branch/tag có thể mở được nhưng các file lớn vẫn chỉ là pointer text.
- Build từ ZIP có thể thiếu asset, model, video hoặc binary được quản lý bằng LFS.
- Không dùng archive tải trên UI làm bằng chứng full backup của repository có LFS.

### 6.4. Đẩy LFS objects sang repository khôi phục

Sau khi Git refs đã được restore vào repository mới, cần đẩy LFS objects:

```bash
# Remote restore phải được cấu hình trong mirror repository.
git -C orders-api.git lfs push --all restore
```

Sau đó clone target trong một thư mục test và kiểm tra một số tệp LFS đại diện:

```bash
git clone git@ssh.bitbucket.org:acme-dev/orders-api-restore.git verify-lfs
git -C verify-lfs lfs pull
git -C verify-lfs lfs ls-files
```

So sánh checksum nội dung file với manifest trước backup. **Chỉ nhìn pointer OID hoặc clone thành công chưa đủ** để xác nhận tệp nhị phân đã phục hồi.

## 7. Những hạn chế Git LFS cần tính vào kế hoạch

Atlassian liệt kê các hạn chế quan trọng của Git LFS trên Bitbucket Cloud:

| Tình huống | Ảnh hưởng | Hướng xử lý |
| --- | --- | --- |
| Repository chứa LFS không thể transfer theo luồng transfer thông thường được hỗ trợ | Owner mới có thể không có quyền lấy LFS objects; các pointer trong repo trở nên không tải được. | Tạo repository đích mới, clone Git và fetch/push toàn bộ LFS theo quy trình migration được tài liệu hóa. |
| Repository archive không có LFS payload | ZIP chỉ giữ pointer. | Mirror Git + `git lfs fetch --all` và lưu LFS objects riêng. |
| Fork repository có LFS | Fork Git không tự bảo đảm toàn bộ LFS objects đã được chuyển. | `git lfs fetch --all` từ origin và `git lfs push --all` sang fork khi được phép. |
| Xóa LFS files trong Settings | Xóa LFS object có thể làm các commit còn pointer không lấy được nội dung. | Kiểm tra mọi branch/tag/release và consumer trước khi xóa. |
| LFS locking | Bitbucket Cloud không hỗ trợ đầy đủ Git LFS file locking theo tài liệu hiện hành. | Dùng quy trình phối hợp file nhị phân khác; không giả định có lock server-side. |

**Cảnh báo migration:** Việc rewrite Git history để chuyển file lớn sang LFS có thể thay đổi commit SHA của nhiều branch/tag. Trước khi dùng BFG hoặc `git lfs migrate`, phải mirror backup Git **và** LFS, thử trên repository riêng, thông báo thành viên ngừng push, kiểm tra PR/forks và chuẩn bị force-push theo kế hoạch. Không dùng migration tool trên production chỉ để thử.

## 8. Wiki Bitbucket Cloud: một repository riêng và đã sunset

Trước khi bị gỡ, native Bitbucket Wiki **không nằm bên trong Git source repository**. Wiki là một Git repository riêng, lưu nội dung trang và lịch sử chỉnh sửa. Vì thế mirror clone của `orders-api.git` không tự bao gồm wiki.

### 8.1. Trạng thái hiện tại

Atlassian thông báo native **Bitbucket Cloud Wiki và Issue tracker đã bị gỡ khỏi ứng dụng, giao diện và API vào ngày 20/08/2026**. Atlassian hướng người dùng sang các giải pháp như **Confluence** cho tài liệu và **Jira** cho công việc/issues.

Do đó, vào thời điểm bài học này được biên soạn:

- Không thể dựa vào menu Wiki trong repository để tạo/đọc/clone wiki cũ.
- Không thể giả định wiki clone URL hoặc wiki API vẫn hoạt động.
- Không thể tạo một bản wiki backup mới từ dịch vụ đã bị gỡ.
- Nếu đã có local clone hoặc archive trước ngày sunset, cần kiểm tra và đưa nó vào kho backup riêng.
- Nếu không có bản sao, hãy hỏi Atlassian Support xem có khả năng hỗ trợ trường hợp cụ thể hay không, nhưng **không coi việc phục hồi là chắc chắn**. Chính sách backup của Atlassian nêu metadata không được phục hồi như core repository content.

### 8.2. Cách bảo toàn wiki trước ngày sunset (tham chiếu lịch sử)

Khi wiki còn khả dụng, cách được Atlassian khuyến nghị là dùng liên kết **Clone wiki** trong giao diện repository để lấy URL chính xác, rồi clone wiki như một Git repository riêng:

```bash
# Ví dụ lịch sử — chỉ áp dụng khi wiki còn được Atlassian cung cấp.
# Lấy URL từ nút Clone wiki khi dịch vụ còn hoạt động.
git clone --mirror "$WIKI_CLONE_URL" orders-api-wiki.git

git -C orders-api-wiki.git fsck --full
git -C orders-api-wiki.git show-ref
```

Đường dẫn wiki từng có dạng `/workspace/repository/wiki` hoặc `/workspace/repository.git/wiki` tùy URL clone được cung cấp. Không tự ghép URL cho một repository thật; dùng URL hiển thị trong giao diện lúc tính năng còn tồn tại.

Wiki từng lưu các trang dạng tệp `.wiki` và giữ lịch sử Git. Mirror clone bảo toàn lịch sử riêng của wiki, nhưng **không làm nó trở thành một phần của source repository**.

### 8.3. Nếu đã có bản wiki cục bộ

- Kiểm tra `git fsck --full`, refs và commit gần nhất.
- Lưu bare mirror/archive cùng checksum và metadata repository nguồn.
- Tạo bản xem trước/convert các trang cần thiết trước khi nhập vào Confluence hoặc thư mục `docs/`.
- Giữ nguyên file ảnh, attachment, liên kết tương đối và lịch sử commit nếu cần audit.
- Kiểm tra các link wiki cũ trong README, PR descriptions, source comments và tài liệu release.
- Ghi rõ trang nào đã migrate, trang nào chỉ được lưu archive và trang nào chưa khôi phục.

Không nhầm một bản export chỉ có nội dung trang hiện tại với bản mirror có toàn bộ lịch sử chỉnh sửa.

## 9. Native Bitbucket Issues cũng đã bị gỡ: tách khỏi Jira

Native Issue tracker của Bitbucket Cloud bị gỡ cùng Wiki vào ngày **20/08/2026**. Các endpoint API hỗ trợ Issue tracker cũng đã bị loại bỏ. Vì vậy, hiện tại không nên viết một backup job mới dựa trên endpoint native Issues cũ.

### Trước khi sunset, nhóm được khuyến nghị:

- Export dữ liệu issue để giữ bản lưu, hoặc migrate sang Jira.
- Giữ thông tin liên kết giữa issue key, commit, branch và PR nếu có.
- Lưu comments, trạng thái, người tạo/assignee, timestamps và các trường tùy chỉnh cần cho audit.
- Kiểm tra attachment và liên kết ngoài riêng, không chỉ export danh sách issue.

### Hiện tại cần phân biệt

| Dữ liệu | Nơi quản lý hiện tại | Cách backup |
| --- | --- | --- |
| **Jira issues** | Jira Cloud project | Dùng chức năng backup/export và API của Jira theo chính sách Jira. |
| **Bitbucket PRs** | Bitbucket Cloud repository | Pull requests REST API và export comments/activity/tasks riêng. |
| **PR comments / review** | Bitbucket PR resources | Export qua API, giữ PR ID, comment ID, anchor và timestamps. |
| **Commit/branch/tag** | Git repository | Mirror clone. |
| **Jira links trong commit/PR** | Bitbucket + Jira integration | Lưu mapping/URL và backup Jira riêng. |

**Jira không phải bản sao tự động của native Bitbucket Issues đã bị xóa.** Nếu tổ chức đã migrate trước sunset, kiểm tra project, issue counts, comments, attachments, links và workflow trong Jira. Nếu không có export/migration, không giả định Jira sẽ có lại dữ liệu cũ chỉ vì hai sản phẩm từng được liên kết.

## 10. Collaboration metadata còn lại: kiểm kê theo đối tượng

Git mirror không lưu phần lớn metadata cộng tác. Nhóm nên lập inventory theo từng nhóm dữ liệu:

| Metadata | Ví dụ cần giữ | Nguồn lấy |
| --- | --- | --- |
| **Pull requests** | ID, title, description, source/destination refs, author, state, timestamps, reviewers. | Pullrequests REST API. |
| **PR commits** | Danh sách commit trong PR, SHA, thứ tự. | PR commits endpoint. |
| **PR comments** | Text, author, parent/reply, inline anchor, file path, line/hash, state. | PR comments endpoint. |
| **PR activity/review** | Approvals, request changes, updates, merge/decline events. | PR activity endpoint và participant/status data. |
| **PR tasks** | Task text, author, state, liên kết comment. | PR tasks API. |
| **Commit statuses** | Build status, key, URL, state, description. | Commit statuses API. |
| **Branch restrictions** | Pattern, quyền write/merge, access groups/apps. | Branch restrictions API và settings snapshot. |
| **Default reviewers** | Reviewer list ở repo/project. | Default reviewers API/settings. |
| **Webhooks** | URL, events, active flag, description, secret reference. | Webhooks API/UI; không export secret value. |
| **Deployments** | Environment, state, deployment time, pipeline/build links. | Deployments API/history. |
| **Repository settings** | Name, slug, privacy, default branch, project, links. | Repository API/settings snapshot. |
| **Permissions** | User/group access, role và scope. | Repository/project/workspace permission APIs/settings. |
| **Deploy keys / SSH keys** | Public key, label, scope, owner/reference. | Settings/API; private key được quản lý riêng. |
| **Pipelines configuration** | `bitbucket-pipelines.yml`, variables inventory, runner labels. | Git source + settings inventory. |

Không phải mọi trường đều có thể khôi phục qua API thành một đối tượng Bitbucket tương đương. Ví dụ, export comment JSON giúp **lưu bằng chứng**, nhưng không có nghĩa có một endpoint import lại toàn bộ PR conversation với cùng IDs/anchors.

## 11. Export PR, comments, activity và tasks qua REST API

Bitbucket Cloud REST API 2.0 cung cấp các nhóm endpoint cho Pull requests, gồm:

```http
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/commits
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/comments
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/activity
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/tasks
```

Dùng **scope đọc phù hợp với từng endpoint** theo REST API scopes documentation; không cấp write/admin chỉ để export.

### Nguyên tắc lưu dữ liệu

1. Lấy danh sách PR và đi hết pagination.
2. Với mỗi PR, lưu raw JSON của detail, commits, comments, activity và tasks.
3. Giữ `pull_request_id`, `comment_id`, parent/reply, file path, anchor hash, author và timestamp.
4. Lưu response headers/metadata cần thiết để điều tra pagination/rate limit.
5. Ghi `exported_at` UTC, repository slug/UUID và API version.
6. Giữ JSON gốc bất biến; nếu cần tạo CSV/report thì lưu thành bản dẫn xuất riêng.
7. Không log access token, email/PII không cần thiết hoặc nội dung nhạy cảm vào kho không có quyền phù hợp.

### Ví dụ truy vấn chỉ đọc

```bash
# Ví dụ dùng OAuth access token đã được cấp scope đọc phù hợp.
# Cơ chế auth thực tế có thể khác tùy loại token.
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BITBUCKET_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api/pullrequests?pagelen=100" \
  > pullrequests-page-1.json
```

Đây chỉ là **một trang** kết quả. Bitbucket API trả trường `next` cho collection có phân trang; consumer phải đi theo URL `next` tới khi không còn trang. Không tự giả định 100 kết quả là toàn bộ lịch sử.

### Pseudocode xử lý pagination

```python
# Pseudocode: request_json phải dùng credential trong secret manager,
# kiểm tra status/rate limits và không in token hoặc payload nhạy cảm.
url = first_page_url
while url:
    page = request_json(url)
    save_raw_json(page)
    url = page.get("next")
```

Đối với mỗi PR, gọi thêm endpoint con theo ID để lấy comments/activity/tasks/commits. Nếu một endpoint trả 403, kiểm tra scope/quyền; không âm thầm bỏ qua rồi ghi báo cáo “backup đầy đủ”.

## 12. Export webhook, branch rules, permissions và settings

Các cấu hình này thường không nằm trong Git history, nên cần snapshot riêng.

### Webhooks

Ghi lại:

- Repository/workspace scope.
- URL receiver, events được chọn, active flag, description.
- Ngày tạo/cập nhật nếu API trả về.
- Secret **chỉ lưu tham chiếu tới secret manager**, không lưu giá trị bí mật trong JSON backup thông thường.
- Owner và cách tái tạo webhook.

Sau restore, tạo webhook ở trạng thái chưa kích hoạt hoặc dùng endpoint test/sandbox trước; tránh gửi event trùng vào hệ thống production.

### Branch restrictions và merge governance

Ghi lại:

- Branch pattern và loại restriction.
- Ai được push/write, ai được merge.
- Yêu cầu PR, approvals và merge checks.
- Default reviewers, code owners và liên kết với project.
- Các ngoại lệ tạm thời và người phê duyệt.

Các rule phải được **đối chiếu lại trên repository đích**; không giả định mirror clone mang theo branch restriction.

### Permissions và settings

Tối thiểu kiểm kê:

- Workspace/project/repository identity.
- User/group access và role.
- Default branch, privacy, fork policy.
- Project links, Jira connection và integrations.
- Deploy keys, SSH keys, access tokens và trạng thái/owner/expiry.
- Pipeline variables theo tên, scope và loại secured/non-secured.
- Runner scope, labels và host inventory.

**Không backup secret value bằng cách dump settings hoặc environment.** Khi phục hồi, tạo credential mới, cấp scope tối thiểu, lưu trong secret manager và thu hồi credential cũ khi thích hợp.

## 13. Những tài sản không nằm trong Git mirror

| Tài sản | Vì sao cần backup riêng | Gợi ý kiểm kê |
| --- | --- | --- |
| **Pipelines artifacts** | Có retention riêng, không nằm trong Git history. | Build ID, artifact path, digest, nơi lưu dài hạn. |
| **Pipelines logs/test reports** | Bằng chứng CI, test, release có thể hết hạn. | Build number, step, timestamps, kết quả và export nếu cần audit. |
| **Packages (npm/Maven/NuGet/PyPI/container)** | Registry lưu package versions/manifests/blobs riêng. | Package name/version, digest/checksum, registry export/copy policy. |
| **Downloads** | File phát hành đính kèm repository không nằm trong Git refs. | Filename, checksum, release mapping và bản sao ngoài. |
| **Snippets** | Tài nguyên riêng của workspace. | Owner, visibility, files, comments nếu cần. |
| **Deployment records** | Environment/status/actor không nằm trong Git. | Deployment ID, environment, commit, pipeline, timestamp. |
| **Jira projects/issues** | Dữ liệu thuộc Jira Cloud. | Jira backup/export, issue links và attachments. |
| **Confluence pages** | Tài liệu sau migration wiki. | Confluence backup/export, space, page tree, attachments. |
| **Secrets và private keys** | Không nên nằm trong bản export cấu hình thông thường. | Secret manager reference, owner, scope, expiry, rotation plan. |

Không đồng nhất **Pipelines artifact**, **package registry artifact** và **Git LFS object**. Chúng có storage, lifecycle và cách phục hồi khác nhau.

## 14. Lập manifest để biết bản backup gồm những gì

Mỗi lần backup nên có manifest máy đọc được và một báo cáo dễ xem.

### Ví dụ manifest JSON

```json
{
  "backup_id": "bb-acme-dev-orders-api-2026-12-15T010000Z",
  "source": {
    "workspace": "acme-dev",
    "repository": "orders-api",
    "repository_uuid": "{repository-uuid}"
  },
  "created_at": "2026-12-15T01:00:00Z",
  "components": {
    "git_mirror": {
      "path": "git/orders-api.git",
      "status": "complete",
      "sha256": "<archive-sha256>",
      "refs_count": 42
    },
    "git_lfs": {
      "path": "lfs/orders-api",
      "status": "complete",
      "objects_verified": 128
    },
    "wiki_archive": {
      "path": "wiki/orders-api-wiki.git",
      "status": "not_available_after_sunset"
    },
    "collaboration_metadata": {
      "path": "metadata/orders-api",
      "status": "complete",
      "exported_at": "2026-12-15T01:25:00Z"
    }
  }
}
```

Đây là **schema minh họa do tổ chức tự thiết kế**, không phải manifest chuẩn của Bitbucket. Không điền UUID/hash/số lượng giả vào bản audit thật; nếu chưa có bằng chứng, ghi `unknown`, `not_exported` hoặc `not_applicable` rõ ràng.

### Các trường nên có

- Backup ID, source workspace/repository UUID và thời điểm UTC.
- Tool/version, phương thức xác thực (không có token value).
- Git refs/commit, LFS objects count và checksum.
- Thành phần metadata đã export và số trang API.
- Wiki archive có hay không, cùng lý do.
- Packages/artifacts/deployments được xử lý ở đâu.
- Mã hóa, storage location, retention và người sở hữu.
- Kết quả integrity check và lần restore test gần nhất.

## 15. Lịch backup, retention và mục tiêu phục hồi

Không có một tần suất đúng cho mọi repository. Lịch phải theo mức quan trọng và tốc độ thay đổi.

| Thành phần | Tần suất tham khảo | Kiểm tra bắt buộc |
| --- | --- | --- |
| Git mirror | Hằng ngày hoặc theo mức thay đổi; repository quan trọng có thể nhiều lần/ngày. | `show-ref`, `fsck`, commit SHA mới nhất. |
| LFS objects | Cùng chu kỳ Git backup hoặc sau khi có LFS push mới. | Object count, `lfs fsck`, tải thử file. |
| PR/comments/activity | Hằng ngày hoặc theo yêu cầu audit. | Pagination hoàn tất, counts, raw JSON và timestamps. |
| Settings/permissions/hooks | Khi có thay đổi và snapshot định kỳ. | So sánh diff cấu hình, owner, quyền và secret references. |
| Packages/releases | Theo từng release và retention policy. | Digest, manifest, consumer và rollback availability. |
| Jira/Confluence | Theo chính sách backup của từng sản phẩm. | Export/backup riêng, attachments, permissions. |

### RPO và RTO

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa tổ chức chấp nhận mất, ví dụ 24 giờ Git changes.
- **RTO (Recovery Time Objective):** thời gian tối đa để đưa dịch vụ/nhóm trở lại hoạt động, ví dụ 4 giờ cho repository build-critical.

Đặt mục tiêu riêng cho source code, LFS, metadata và tài liệu. Có thể Git mirror chạy hằng ngày nhưng PR metadata chỉ export hằng tuần; khi đó RPO của hai lớp không giống nhau.

### Retention

- Lưu nhiều phiên bản backup để chống xóa nhầm hoặc corruption được nhân bản.
- Có bản ngoài workspace/cloud account chính để giảm rủi ro account-level incident.
- Dùng mã hóa khi truyền và khi lưu; hạn chế ai đọc archive.
- Áp dụng immutable retention nếu policy hỗ trợ.
- Xóa backup hết hạn theo quy trình đã phê duyệt, không dựa vào tên folder.
- Lưu audit logs của job backup, lỗi và người thay đổi cấu hình.

## 16. Kiểm tra tính toàn vẹn và diễn tập restore

**Backup job thành công không đồng nghĩa restore thành công.** Cần thử phục hồi thường xuyên vào repository/workspace sandbox riêng.

### Kiểm tra Git

```bash
git -C orders-api.git fsck --full
git -C orders-api.git show-ref
git -C orders-api.git log --all --oneline -20
```

### Kiểm tra LFS

```bash
git -C orders-api.git lfs ls-files --all
git -C orders-api.git lfs fsck
```

Sau restore, clone repository đích và `git lfs pull` để tải một tập file mẫu đại diện. So sánh checksum với bản gốc.

### Kiểm tra metadata

- Tổng số PR theo trạng thái (open/merged/declined) có hợp lý không?
- Mỗi PR có đủ comments/activity/tasks theo endpoint đã export không?
- Có pagination chưa đọc hết không?
- Có branch restrictions/default reviewers/webhooks/permissions snapshot không?
- JSON có thể parse lại, timestamps/IDs/anchors còn nguyên không?
- Secret value có bị vô tình ghi vào archive/log không?

### Kiểm tra quy trình phục hồi

1. Tạo repository đích sandbox trống.
2. Restore Git mirror, sau đó LFS objects.
3. So sánh refs, commit SHA, tags và tệp đại diện.
4. Tái tạo permissions/branch rules theo manifest.
5. Tạo webhook sandbox, xác minh HMAC và event delivery.
6. Import/copy tài liệu wiki từ archive nếu có, hoặc kiểm tra Confluence migration.
7. Đối chiếu metadata PR bằng archive/API; không khẳng định comment đã được import nếu chỉ còn JSON.
8. Chạy pipeline test và xác nhận package/artifact dependencies.
9. Ghi thời gian thực hiện, lỗi, dữ liệu thiếu và RTO/RPO đạt được.

## 17. Những giới hạn cần nói rõ trong kế hoạch khôi phục

| Điều thường bị hiểu nhầm | Thực tế |
| --- | --- |
| `git clone --mirror` là backup toàn bộ Bitbucket. | Chỉ bao phủ Git refs/objects của repository được clone. |
| Git mirror chứa mọi tệp LFS. | LFS payload cần fetch và lưu riêng. |
| ZIP repository có đủ file LFS. | Archive có pointer, không có nội dung LFS thật theo giới hạn Atlassian. |
| Wiki là thư mục bên trong source repo. | Wiki từng là Git repository riêng; phải clone riêng. |
| Wiki/Issues còn dùng được qua API sau 20/08/2026. | Native features đã bị gỡ khỏi Bitbucket Cloud UI/API. |
| PR comments sẽ tự trở lại sau khi push Git mirror. | Comments, approvals, tasks và activity là metadata riêng. |
| Atlassian snapshot có thể restore mọi dữ liệu nhiều năm trước. | Support policy nêu cửa sổ core repository 7 ngày; metadata không được phục hồi theo cơ chế này. |
| Fork/clone của một thành viên là backup có kiểm soát. | Có thể thiếu LFS, không đủ quyền, không có retention/audit và có thể bị xóa. |
| Jira linked nghĩa là native Bitbucket Issues đã migrate đủ. | Cần kiểm tra số lượng, attachments, comments, trạng thái và mapping. |
| Một lần API export 200 OK là đã lấy đủ dữ liệu. | Phải đi hết pagination và kiểm tra số lượng/độ đầy đủ. |
| Backup chứa private keys/tokens sẽ thuận tiện khi restore. | Secret nên được quản lý và tái cấp riêng; archive chứa secret tạo rủi ro lớn. |

## 18. Ví dụ quy trình backup cho một repository

Ví dụ dưới đây mô tả **các bước chính** cho repository Linux/macOS runner hoặc máy backup được quản trị. Cần kiểm tra công cụ và credential trước khi triển khai.

```bash
#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${BITBUCKET_GIT_CLONE_URL:?set repository clone URL}"
BACKUP_ROOT="${BACKUP_ROOT:?set approved backup directory}"
REPO_NAME="orders-api"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
RUN_DIR="${BACKUP_ROOT}/${REPO_NAME}/${STAMP}"

mkdir -p "$RUN_DIR"

# 1. Mirror all Git refs/history.
git clone --mirror "$REPO_URL" "${RUN_DIR}/${REPO_NAME}.git"

# 2. Fetch LFS payloads for all available refs.
git -C "${RUN_DIR}/${REPO_NAME}.git" lfs fetch --all origin

# 3. Verify Git and LFS data.
git -C "${RUN_DIR}/${REPO_NAME}.git" fsck --full
git -C "${RUN_DIR}/${REPO_NAME}.git" lfs fsck
git -C "${RUN_DIR}/${REPO_NAME}.git" show-ref \
  > "${RUN_DIR}/git-refs.txt"

# 4. Archive and checksum.
tar -czf "${RUN_DIR}/${REPO_NAME}-git-lfs.tar.gz" \
  -C "$RUN_DIR" "${REPO_NAME}.git"
sha256sum "${RUN_DIR}/${REPO_NAME}-git-lfs.tar.gz" \
  > "${RUN_DIR}/SHA256SUMS.txt"

# 5. Metadata export is a separate job using read-only API access.
# Save paginated PR/settings/webhook/deployment exports under metadata/.
```

**Điều kiện trước khi chạy:**

- `BITBUCKET_GIT_CLONE_URL` phải là clone URL thật và tài khoản có quyền Read.
- `BACKUP_ROOT` phải nằm trong kho backup được duyệt, có mã hóa và retention.
- Git LFS phải được cài đặt và xác thực tới LFS endpoint.
- Không đưa token vào URL hoặc biến có thể bị ghi vào log.
- Đây là **một repository mẫu**, không phải bulk-backup script hoàn chỉnh.
- Nếu một bước LFS fetch thất bại, job phải báo **backup incomplete**, không bỏ qua lỗi rồi ghi manifest thành complete.

## 19. Tình huống: phục hồi repository sau khi mất máy build

**Bối cảnh giả định:** Máy build chính bị mất. Nhóm có một Git mirror hôm qua, LFS backup cùng thời điểm, PR metadata export hằng ngày và một archive wiki tạo trước 20/08/2026.

| Dữ liệu | Trạng thái backup | Hành động phục hồi |
| --- | --- | --- |
| Git branches/tags/history | Mirror hôm qua, `fsck` PASS. | Tạo repository mới, `push --mirror`, so sánh refs. |
| Git LFS | Fetch all và checksum đã lưu. | `git lfs push --all`, clone test và kiểm tra file. |
| Wiki | Wiki mirror từ trước sunset. | Giữ archive và migrate trang cần dùng sang Confluence/docs. |
| PR/comments | JSON export ngày hôm qua. | Dùng để audit/đối chiếu; không mặc định có thể import lại nguyên vẹn. |
| Branch restrictions | Settings snapshot. | Tái tạo trên repository mới, kiểm thử quyền. |
| Webhooks | URL/events/active snapshot; secret reference. | Cấp secret mới, tạo receiver sandbox và kiểm tra trước production. |
| Pipelines | YAML có trong Git; secured variables nằm ở secret manager. | Tạo lại variables/runner connections và chạy test pipeline. |
| Jira issues | Jira Cloud project backup riêng. | Phục hồi theo quy trình Jira, đối chiếu liên kết PR/commit. |

### Thứ tự ưu tiên

1. Đưa Git repository và LFS về trạng thái checkout/build được.
2. Khôi phục quyền và branch restrictions để tránh mở rộng write access.
3. Khôi phục secret references, runners và pipeline variables.
4. Kiểm tra packages, deployments và artifact digests.
5. Tái tạo webhooks sau khi receiver được xác minh.
6. Đối chiếu PR metadata export và Jira/Confluence.
7. Thông báo người dùng, xác nhận build/release và đóng incident.

**Kết luận tình huống:** Repository có thể hoạt động lại trước khi mọi metadata được phục hồi. Báo cáo phải ghi rõ lớp nào đã phục hồi, lớp nào chỉ có archive để tra cứu và lớp nào đã mất.

## 20. Bài thực hành

**Bối cảnh sandbox:** Workspace giả định `acme-dev`, repository `orders-api` có branches/tags, LFS assets, PRs và Pipelines. Wiki native đã bị gỡ sau ngày 20/08/2026. Không cần thao tác trên production; nếu không có quyền API, dùng các mẫu và dữ liệu mô phỏng.

### Phần A — Lập ma trận backup

Điền bảng cho repository đang được giao:

| Data class | Backup method | Frequency | Last verified | Restore test | Owner |
| --- | --- | --- | --- | --- | --- |
| Git refs/objects | ... | ... | ... | ... | ... |
| LFS payload | ... | ... | ... | ... | ... |
| Historical Wiki | ... | ... | ... | ... | ... |
| PR/comments/activity | ... | ... | ... | ... | ... |
| Branch restrictions/permissions | ... | ... | ... | ... | ... |
| Webhooks | ... | ... | ... | ... | ... |
| Pipelines/deployments | ... | ... | ... | ... | ... |
| Jira/Confluence | ... | ... | ... | ... | ... |

Nếu chưa có dữ liệu, ghi **not configured / not verified**, không tự điền `PASS`.

### Phần B — Đọc lệnh Git/LFS

Cho các lệnh:

```bash
git clone --mirror "$GIT_URL" repo.git
git -C repo.git fsck --full
git -C repo.git lfs fetch --all origin
git -C repo.git lfs fsck
git -C repo.git push --mirror restore
git -C repo.git lfs push --all restore
```

Trả lời:

1. Lệnh nào bảo toàn refs và commit history?
2. Vì sao `git clone --mirror` chưa đủ khi repository dùng LFS?
3. `git lfs fetch --all` có mục tiêu gì?
4. Vì sao phải xác nhận `restore` là repository đích mới/trống trước `push --mirror`?
5. Làm sao chứng minh file LFS thật đã có ở đích thay vì chỉ có pointer?

### Phần C — Wiki và Issues sau sunset

1. Native Bitbucket Cloud Wiki và Issue tracker đã bị gỡ vào ngày nào?
2. Trước sunset, wiki phải được backup riêng hay nằm trong source Git mirror?
3. Nếu có local wiki clone, nên giữ dữ liệu nào ngoài nội dung trang?
4. Nếu không có bản wiki clone trước cutoff, có thể mặc định gọi API để lấy lại không?
5. Native Issues khác Jira Cloud issue như thế nào?
6. Khi thiếu dữ liệu sau sunset, phải ghi trạng thái nào trong manifest?

### Phần D — Export metadata

Thiết kế một quy trình export:

- Lấy danh sách PR và xử lý pagination.
- Với mỗi PR, lấy comments, activity, commits và tasks.
- Snapshot branch restrictions, default reviewers, webhooks và permissions.
- Lưu raw JSON cùng `exported_at`, repository UUID và API scopes.
- Đưa secrets vào secret manager, không vào JSON.
- Ghi số trang, số đối tượng và các endpoint bị 403/404.

### Phần E — Câu hỏi tự kiểm tra

1. Mirror clone khác clone thường ở đâu?
2. Git archive có giữ toàn bộ refs và LFS payload không?
3. Vì sao LFS pointer không phải nội dung tệp?
4. Wiki từng là một repository riêng có lịch sử như thế nào?
5. Trạng thái native Wiki/Issues hiện tại sau 20/08/2026 là gì?
6. Dữ liệu PR comments có nằm trong Git objects không?
7. REST API collection có cần xử lý pagination không?
8. Tại sao không lưu token trong backup manifest?
9. Vì sao webhook nên được khôi phục sau khi receiver test?
10. Atlassian support backup có thay thế backup do khách hàng quản lý không?
11. Nếu JSON metadata còn nhưng không thể import lại PR comments, archive vẫn có giá trị gì?
12. Điều kiện nào để một backup được đánh dấu `complete`?

**Gợi ý:** (1) mirror là bare và giữ refs mở rộng; (2) không; (3) pointer chỉ tham chiếu OID/size; (4) riêng; (5) đã bị gỡ UI/API; (6) không; (7) có; (8) bảo mật; (9) tránh event trùng; (10) không; (11) audit/evidence/tra cứu; (12) có integrity check, manifest, LFS payload và restore test theo phạm vi cam kết.

## 21. Checklist trước khi tuyên bố backup hoàn tất

- [ ] Đã ghi workspace, repository slug/UUID và thời điểm backup UTC.
- [ ] Git mirror có đầy đủ refs/branch/tags cần bảo toàn.
- [ ] `git fsck --full` hoàn tất và kết quả được lưu.
- [ ] Đã fetch **tất cả LFS objects** cần giữ; không chỉ lưu pointer.
- [ ] `git lfs fsck` và sample restore/download LFS thành công.
- [ ] Không dùng ZIP/archive đơn thuần làm backup đầy đủ cho repo có LFS.
- [ ] Wiki archive được xác định rõ có/không; không nhầm Wiki cũ với source repo.
- [ ] Đã ghi native Wiki/Issues sunset ngày 20/08/2026 và trạng thái dữ liệu.
- [ ] Jira/Confluence có backup/export riêng nếu tổ chức sử dụng.
- [ ] PRs, comments, activities, tasks và commit statuses được export riêng nếu cần audit.
- [ ] Branch restrictions, default reviewers, webhooks, permissions và repo settings đã có snapshot.
- [ ] Pipelines artifacts, Packages, Downloads và Deployments đã được kiểm kê riêng.
- [ ] Secrets/private keys không nằm trong archive; manifest chỉ giữ secret references.
- [ ] API export đã đọc hết pagination và ghi nhận lỗi/thiếu dữ liệu.
- [ ] Backup được mã hóa, có checksum, retention và bản sao ngoài hệ thống nguồn.
- [ ] Có owner, RPO/RTO và runbook restore.
- [ ] Đã diễn tập restore vào môi trường sandbox.
- [ ] Đã ghi rõ metadata chỉ có thể tra cứu hay thực sự có thể import lại.
- [ ] Không đánh dấu `complete` nếu Git/LFS/API export còn thiếu hoặc lỗi.

## 22. Tài liệu Atlassian tham khảo

1. [Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/) — mirror clone, bulk backup và phạm vi hỗ trợ.
2. [Does Bitbucket Cloud back up my repositories?](https://support.atlassian.com/bitbucket-cloud/kb/does-bitbucket-cloud-backup-my-repositories/) — snapshot theo giờ, cửa sổ phục hồi core repository và giới hạn metadata.
3. [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/) — LFS không nằm trong repository archives, transfer và các workaround.
4. [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — cài đặt, tracking và LFS storage.
5. [Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/) — LFS history, xóa LFS files và backup trước khi xóa repo.
6. [Clone and edit pages (historical Bitbucket Wiki)](https://confluence.atlassian.com/bitbucket/clone-and-edit-pages-317195798.html) — wiki từng là Git repository riêng và cách clone trước sunset.
7. [Announcing sunset of Bitbucket Issues and Wikis](https://community.atlassian.com/forums/Bitbucket-articles/Announcing-sunset-of-Bitbucket-Issues-and-Wikis/ba-p/3193882) — thông báo Atlassian Team và cập nhật gỡ UI/API ngày 20/08/2026.
8. [Bitbucket Cloud Pullrequests REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — PRs, comments, activity, commits và tasks.
9. [Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/rest/) — repositories, refs, settings và các API resources.
10. [Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/) — scope cần thiết cho từng nhóm dữ liệu.
11. [Bitbucket Cloud Webhooks REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — cấu hình webhook và events.

## Tổng kết

Muốn sao lưu Bitbucket Cloud đầy đủ, hãy tách **Git source, Git LFS, wiki, collaboration metadata và tài sản vận hành** thành các luồng backup riêng. Dùng **mirror clone** cho Git, `git lfs fetch --all` cho LFS objects, giữ wiki archive đã clone trước khi native Wiki bị gỡ ngày **20/08/2026**, và export PR/comments/activity/settings qua REST API có pagination. Native Issue tracker và Wiki hiện không còn truy cập qua UI/API; Jira và Confluence cần được backup theo chính sách riêng. Cuối cùng, chỉ đánh dấu backup hoàn tất khi có **manifest, checksum, kiểm tra integrity và một lần restore test**. Một thư mục source hoặc một file ZIP không đủ chứng minh toàn bộ lịch sử mã, tệp lớn và dữ liệu cộng tác đã được bảo toàn.
