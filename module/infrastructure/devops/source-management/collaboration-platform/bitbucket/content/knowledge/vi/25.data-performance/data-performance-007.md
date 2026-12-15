# Phân biệt Git mirror, bản sao lưu và hệ thống phục hồi trong Bitbucket Cloud

> **Chương:** Dữ liệu và hiệu năng  
> **Module:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Phạm vi:** Bitbucket Cloud; Git mirror clone, bản sao Git/LFS, Bitbucket Smart Mirroring, backup metadata và kế hoạch disaster recovery (DR). Nội dung đối chiếu tài liệu Atlassian và Git tại **15/12/2026**. Workspace/repository, SHA, URL và lịch backup trong ví dụ là giả định. Lệnh restore/push có thể ghi đè dữ liệu; chỉ thực hiện trong repository đích sandbox hoặc theo runbook đã được phê duyệt.

Một nhóm DevOps có repository `commerce-team/payment-api` chứa mã nguồn, tags phát hành, Git LFS files, Pipelines YAML, pull requests, branch restrictions và deployment configuration. Nhóm có một bản mirror ở máy nội bộ để clone nhanh. Một ngày, thành viên vô tình xóa nhánh `release/2.4`; vài giờ sau, một repository admin xóa nhầm cả repository. Nhóm phát hiện rằng bản mirror vẫn đang đồng bộ với Bitbucket Cloud, trong khi bản backup cuối cùng đã được tạo trước thời điểm sự cố.

Câu hỏi không chỉ là “có bản sao Git hay không”. Cần biết **bản sao đó chứa gì, được cập nhật thế nào, có giữ được phiên bản trước khi lỗi xảy ra không, có cả Git LFS và metadata không, và ai có thể khôi phục dịch vụ trong bao lâu**.

Ba khái niệm phải được phân biệt:

- **Git mirror:** một bản sao Git bare đồng bộ refs/objects hoặc phục vụ clone/pull từ một nguồn chính.
- **Backup:** một hoặc nhiều bản chụp có phiên bản, được lưu độc lập và có thể khôi phục về một thời điểm trước sự cố.
- **Recovery/DR:** quy trình và hạ tầng khôi phục dữ liệu, quyền truy cập, tích hợp và hoạt động kinh doanh trong mục tiêu RPO/RTO đã định.

**Một mirror có thể là nguồn tạo backup, nhưng mirror đang đồng bộ liên tục không tự động là backup độc lập. Một backup có dữ liệu nhưng chưa từng thử restore cũng chưa chứng minh hệ thống có thể phục hồi.**

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt Git clone thường, bare clone, `git clone --mirror`, mirror đồng bộ liên tục, Bitbucket Smart Mirroring và backup có version.
2. Giải thích Git objects, refs, branches, tags và extended refs được lưu trong mirror clone.
3. Tạo một bản Git mirror từ Bitbucket Cloud bằng SSH hoặc HTTPS/API token theo phương thức hiện hành.
4. Cập nhật mirror định kỳ và hiểu tác động của việc prune refs đã bị xóa ở nguồn.
5. Giải thích vì sao `git push --mirror` có thể force-update và xóa refs ở repository đích.
6. Xác định những gì `git clone --mirror` không bao gồm: Git LFS objects, PR metadata, permissions, webhooks, Pipelines settings, deployment settings và các dữ liệu ngoài Git.
7. Backup đầy đủ Git LFS objects, submodule repositories và các tài nguyên phụ thuộc.
8. Phân biệt **Smart Mirroring for Bitbucket Cloud** với bản backup Git tự quản.
9. Hiểu chính sách backup/DR do Atlassian quản lý và giới hạn hỗ trợ restore trong cửa sổ 7 ngày.
10. Thiết kế lịch backup có retention, encryption, offsite copy và immutable snapshots.
11. Đặt RPO/RTO theo mức độ quan trọng của repository và release process.
12. Phục hồi một branch, tag hoặc repository đã xóa từ bản mirror đã kiểm chứng.
13. Lập inventory và export metadata/settings ngoài Git.
14. Kiểm tra tính toàn vẹn bằng `git fsck`, so sánh refs/SHAs và thử checkout các phiên bản cần thiết.
15. Thực hiện restore drill, đo thời gian phục hồi và ghi lại coverage gap.
16. Xây dựng runbook khi xảy ra xóa nhầm, force-push sai, hỏng Git objects, mất LFS data hoặc gián đoạn Bitbucket Cloud.

## 2. Bốn khái niệm thường bị gọi chung là “mirror/backup”

| Khái niệm | Mục tiêu | Dữ liệu chính | Có giữ phiên bản cũ sau khi nguồn bị xóa/sửa không? |
| --- | --- | --- | --- |
| **Git mirror clone** | Sao chép Git repository và refs | Git objects và các refs được nguồn công bố | Có nếu giữ bản clone không cập nhật; không bảo đảm nếu ghi đè bằng lần sync mới |
| **Mirror đồng bộ liên tục** | Giữ một replica gần trạng thái nguồn | Refs/objects và có thể LFS tùy cơ chế | Thường không có point-in-time history độc lập |
| **Bitbucket Smart Mirroring** | Giảm độ trễ clone/pull cho team phân tán | Repository data được đồng bộ với Cloud primary | Không phải backup versioned để phục hồi lỗi người dùng |
| **Backup có phiên bản** | Khôi phục trạng thái tại thời điểm trước sự cố | Git, LFS, metadata và cấu hình theo phạm vi đã định | Có, trong retention nếu bản backup độc lập và còn nguyên |
| **Disaster recovery (DR)** | Khôi phục khả năng vận hành dịch vụ | Dữ liệu + hạ tầng + identity + quy trình + người chịu trách nhiệm | Phụ thuộc thiết kế và diễn tập thực tế |

### 2.1. Một mirror clone có thể là một backup snapshot

Khi chạy `git clone --mirror`, bạn tạo một bare repository chứa lịch sử và refs mà Bitbucket công bố tại thời điểm clone. Nếu lưu bản đó thành snapshot độc lập, kiểm tra tính toàn vẹn và giữ bất biến, nó có thể là **một thành phần của backup**.

Nhưng nếu một tác vụ chạy liên tục cập nhật mirror theo nguồn và xóa refs không còn tồn tại, bản sao có thể nhanh chóng phản ánh nhầm thao tác xóa hoặc force-push. Để có khả năng quay lại trạng thái trước đó, cần **nhiều generation/snapshot** hoặc versioned object storage.

### 2.2. “Có bản sao” không đồng nghĩa “có thể phục hồi”

Một bản backup chỉ có ích nếu:

- Dữ liệu thực sự có trong bản sao.
- Bản sao không bị lỗi hoặc bị mã hóa/xóa cùng nguồn.
- Có credential và quyền để tạo repository đích.
- Có quy trình nạp Git LFS và metadata.
- Có người biết cách restore và kiểm tra.
- Có thể hoàn thành trong thời gian RTO được cam kết.

## 3. Git lưu gì trong một repository?

Git là hệ thống quản lý phiên bản phân tán. Nội dung repository chủ yếu gồm:

| Thành phần | Ý nghĩa | Vai trò khi backup |
| --- | --- | --- |
| **Blob objects** | Nội dung file | Lưu dữ liệu file đã commit |
| **Tree objects** | Cấu trúc thư mục và liên kết blobs | Phục dựng cây thư mục |
| **Commit objects** | Snapshot, parent commits, author/committer, message | Lưu lịch sử |
| **Annotated tags** | Tag object có metadata/signature | Bảo toàn release tags và thông tin ký |
| **Lightweight tags** | Ref trỏ trực tiếp tới object | Giữ tên tag và target |
| **Branches** | Refs trỏ tới commit | Tiếp tục phát triển |
| **Other refs** | Notes hoặc refs được server công bố | Có thể quan trọng với workflow đặc biệt |
| **Git config** | Remote/refspec và cấu hình local | Giúp mirror cập nhật; cần rà secrets/URLs |

Một repository Git **không chứa mọi thứ hiển thị trên giao diện Bitbucket**. PR comments, reviewer approvals, repository permissions, webhook settings, Pipelines variables và deployment permissions không phải Git objects.

### 3.1. Commit SHA và refs

Một commit là object bất biến được định danh bằng hash. Branch thường là một ref có thể di chuyển tới commit mới:

```text
refs/heads/main           -> commit A
refs/heads/release/2.4    -> commit B
refs/tags/v2.4.0          -> commit/tag C
```

Nếu ai đó xóa `release/2.4`, commit B có thể vẫn còn trong object database hoặc một clone khác, nhưng **tên branch ref đã mất**. Bản backup có refs trước sự cố giúp phục hồi cả tên nhánh và vị trí commit.

### 3.2. Git history không bảo đảm lưu mọi trạng thái chưa commit

Git mirror không chứa:

- File đang sửa nhưng chưa commit trên máy developer.
- Staged changes chưa commit.
- Untracked files.
- Local-only branches/refs chưa push.
- Reflog của các máy cá nhân.
- Cấu hình toolchain và environment ngoài Git.

Khuyến khích commit/push công việc có giá trị và có backup riêng cho dữ liệu phát triển ngoài Git nếu quy trình cần.

## 4. `git clone --mirror` hoạt động như thế nào?

Lệnh:

```bash
git clone --mirror git@ssh.bitbucket.org:commerce-team/payment-api.git payment-api.git
```

`--mirror` ngầm bao gồm `--bare`, nên thư mục đích không có working tree. Khác với clone thông thường, mirror clone ánh xạ **các refs được server công bố** trực tiếp vào repository đích và cấu hình refspec để cập nhật các refs đó.

Theo tài liệu Git:

- `--mirror` tạo bare repository.
- Ánh xạ mọi refs được lấy từ nguồn, gồm branches, remote-tracking refs, notes và các refs khác được công bố.
- Cấu hình remote/refspec để `git remote update` có thể cập nhật các refs này.
- Không checkout một branch vào working directory.

Atlassian mô tả mirror clone là bản clone đầy đủ của Git repository, chứa commit history và extended refs của repository nguồn.

### 4.1. So sánh clone thường, bare và mirror

| Lệnh | Working tree? | Branches/tags | Refs ngoài branches/tags | Mục đích |
| --- | --- | --- | --- | --- |
| `git clone URL` | Có | Remote-tracking branches và tags theo cấu hình | Không phải mirror đầy đủ | Developer làm việc |
| `git clone --bare URL` | Không | Branch heads trực tiếp trong bare repo | Không tự động mirror mọi refs theo cách `--mirror` | Git server/repository bare |
| `git clone --mirror URL` | Không | Được ánh xạ trực tiếp | Có, trong phạm vi nguồn công bố | Mirror/backup Git |

**Không dùng `--depth` hoặc shallow clone khi mục tiêu là backup toàn bộ lịch sử.** Shallow clone chủ động cắt lịch sử ở ranh giới commit.

### 4.2. Xác thực với Bitbucket Cloud

Trước khi clone:

- Dùng SSH key được cấp quyền Read repository; hoặc
- Dùng HTTPS với API token/Git Credential Manager theo tài liệu hiện hành.

Sao chép clone URL trực tiếp từ nút **Clone** của repository. Không nhúng token vào URL hoặc lưu trong shell history.

**Lưu ý:** Một số Atlassian backup KB cũ vẫn hiển thị ví dụ HTTPS dùng app password. App passwords Bitbucket Cloud đã bị vô hiệu hóa trong năm 2026; không làm theo hướng dẫn app-password cũ. Dùng phương thức xác thực hiện hành.

## 5. Tạo Git mirror snapshot từ Bitbucket Cloud

Ví dụ với repository sandbox:

```bash
# Sao chép URL SSH từ nút Clone trong Bitbucket.
git clone --mirror \
  git@ssh.bitbucket.org:commerce-team/payment-api.git \
  payment-api.git

cd payment-api.git

# Kiểm tra refs được sao chép.
git show-ref

# Kiểm tra tính toàn vẹn Git objects.
git fsck --full --strict

# Kiểm tra remote và mirror configuration.
git remote -v
git config --get remote.origin.mirror
git config --get-all remote.origin.fetch
```

### 5.1. Điều gì được xác nhận?

- `git show-ref`: liệt kê refs hiện có trong bản mirror.
- `git fsck --full --strict`: kiểm tra liên kết và tính toàn vẹn của Git objects.
- `git remote -v`: xác nhận mirror lấy dữ liệu từ đúng repository.
- `remote.origin.mirror`: xác nhận cấu hình mirror nếu có.

**Các lệnh này chỉ kiểm tra Git repository**, chưa chứng minh Git LFS objects, metadata hay cấu hình Bitbucket đã được backup.

### 5.2. Lưu snapshot độc lập

Sau khi clone:

1. Ghi nhận source workspace/repo, thời điểm UTC và commit/ref inventory.
2. Đóng gói hoặc snapshot thư mục `.git`/bare repo theo phương thức lưu trữ đã phê duyệt.
3. Mã hóa dữ liệu khi truyền và lưu.
4. Tính checksum cho file backup.
5. Đẩy sang kho lưu trữ tách biệt với Bitbucket workspace.
6. Giữ một generation không thể bị tài khoản Bitbucket thông thường xóa.
7. Kiểm tra restore trên một môi trường sandbox.

Không chỉ giữ một thư mục `payment-api.git` trên máy của người quản trị. Nếu máy đó hỏng, bị ransomware hoặc tài khoản người dùng bị chiếm, cả nguồn và bản backup có thể cùng mất.

## 6. Cập nhật mirror định kỳ và nguy cơ đồng bộ xóa nhầm

Một mirror đang hoạt động cần lấy các refs mới từ upstream. Ví dụ:

```bash
cd payment-api.git

# Cập nhật refs theo remote mirror.
git remote update --prune

# Kiểm tra lại trạng thái refs và object integrity.
git show-ref
git fsck --full --strict
```

### 6.1. Vì sao `--prune` cần được hiểu rõ?

`--prune` loại bỏ refs local tương ứng với refs đã bị xóa ở upstream theo refspec. Đây là điều hợp lý nếu mục tiêu là **mirror đúng trạng thái hiện tại**.

Nhưng nếu branch bị xóa nhầm ở Bitbucket, lần đồng bộ tiếp theo có thể làm nhánh đó biến mất khỏi mirror hiện tại. Nếu không có snapshot trước đó, bạn đã đồng bộ cả lỗi vào bản sao.

### 6.2. Mô hình hai lớp

```text
Bitbucket Cloud primary
          │
          ▼
Current Git mirror (frequently refreshed)
          │
          ├── Used for fast restore / staging
          │
          ▼
Versioned backup snapshots
  ├── 2026-12-10
  ├── 2026-12-11
  ├── 2026-12-12
  └── 2026-12-13
          │
          ▼
Immutable/offsite storage
```

- **Current mirror:** phản ánh trạng thái mới nhất, tiện phục vụ migration/restore.
- **Versioned snapshots:** giữ các thời điểm lịch sử để quay lại trước khi xảy ra xóa/ghi đè.
- **Immutable/offsite storage:** giảm nguy cơ một tài khoản hoặc sự cố tại nguồn xóa luôn bản sao.

Không dùng duy nhất một mirror liên tục cập nhật để đáp ứng yêu cầu point-in-time recovery.

## 7. `git push --mirror`: thao tác mạnh và có thể phá dữ liệu đích

`git push --mirror` đồng bộ mọi refs trong local repository lên remote:

- Tạo refs còn thiếu ở đích.
- Force-update refs đã thay đổi.
- Xóa refs ở đích không tồn tại trong nguồn.

Đây là semantics chính thức của Git, không chỉ là một lệnh “copy branches”.

### 7.1. Ví dụ rủi ro

```text
Backup mirror:
  main -> commit A
  release/2.4 -> commit B

Destination:
  main -> commit C
  release/2.4 -> commit B
  hotfix/customer -> commit D

Run git push --mirror:
  main may be force-updated from C to A
  release/2.4 remains
  hotfix/customer may be deleted
```

Nếu `hotfix/customer` là nhánh đang được sử dụng nhưng không có trong backup mirror, thao tác mirror push có thể xóa nó.

### 7.2. Quy tắc an toàn

- Không chạy `git push --mirror` vào repository production đang có người làm việc.
- Dùng `--dry-run` để xem thay đổi dự kiến trước.
- Chỉ cân nhắc exact mirror push vào **repository đích mới, rỗng**, hoặc trong maintenance window đã được phê duyệt.
- Kiểm tra tất cả refs được push, đặc biệt `refs/remotes/*`, notes hoặc custom refs.
- Nếu chỉ cần phục hồi branches/tags, ưu tiên lệnh có phạm vi rõ `git push --all` và `git push --tags`.
- Không dùng lệnh này như một cron backup đẩy ngược về primary.

Ví dụ xem trước:

```bash
git push --mirror --dry-run restore
```

Chỉ khi đã kiểm tra nguồn, đích, refs và được phê duyệt mới cân nhắc thực thi:

```bash
git push --mirror restore
```

**Đích `restore` trong ví dụ phải là remote sandbox/new repository đã xác nhận.** Không thay tên remote bằng `origin` một cách máy móc.

## 8. Git LFS: phần dữ liệu mirror clone không tự bao gồm

Git LFS thay nội dung file lớn bằng **pointer files** nằm trong Git objects; binary thật được lưu trong LFS storage riêng.

Một `git clone --mirror` có thể sao chép Git history và LFS pointer files, nhưng không tự bảo đảm mọi LFS binaries đã được tải về. Atlassian hướng dẫn backup/migration LFS bằng các lệnh riêng.

### 8.1. Backup LFS objects

Trong mirror repository:

```bash
cd payment-api.git

git lfs install --local
git lfs fetch --all origin
```

`git lfs fetch --all origin` lấy LFS objects được tham chiếu bởi toàn bộ refs theo khả năng của nguồn và cấu hình LFS.

### 8.2. Vì sao chỉ tải archive từ Bitbucket chưa đủ?

Atlassian nêu repository archive downloads không bao gồm các Git LFS binary files; archive chỉ chứa pointer references. Vì vậy archive tải từ branch/tag **không phải full LFS backup**.

### 8.3. Restore LFS objects

Khi đã tạo repository đích và cấu hình LFS:

```bash
git lfs push --all restore
```

Sau đó clone/checkout các branch cần thiết trong một working copy và xác minh LFS files thực sự tải được.

### 8.4. Fork và repository transfer có giới hạn LFS

Tài liệu Bitbucket Cloud hiện nêu một số hạn chế:

- Git LFS files không được sao chép đầy đủ khi fork repository.
- Repository chứa LFS có thể bị hạn chế transfer.
- Pointer files có thể vẫn tham chiếu LFS store cũ.
- PR cross-fork có thể gặp vấn đề truy cập LFS.
- Khi migration/restore, phải xử lý Git LFS objects riêng.

Đừng kết luận `git clone` hoặc `git push --all` đã phục hồi binary LFS chỉ vì file pointer xuất hiện trong commit.

## 9. Submodules, wiki và các repository liên quan

### 9.1. Git submodules

Superproject chỉ lưu commit reference tới repository con và file `.gitmodules`. Nó không chứa toàn bộ lịch sử/object của submodule.

Nếu project có:

```text
payment-api
  ├── shared-contracts (submodule)
  └── infra-modules (submodule)
```

Cần backup riêng:

- `payment-api`.
- `shared-contracts`.
- `infra-modules`.
- Git LFS objects của từng repository nếu có.

Sau restore, kiểm tra URL trong `.gitmodules`, quyền truy cập và commit SHA của submodules.

### 9.2. Wiki

Nếu repository/workspace sử dụng wiki, xác định cơ chế lưu và URL clone tương ứng theo cấu hình Bitbucket Cloud. Không mặc định nội dung wiki đã nằm trong Git mirror của source repository chính.

### 9.3. Các tài nguyên không phải Git

Downloads, packages, artifacts, snippets, issue data và các tài nguyên liên kết cần được inventory riêng theo cách sản phẩm lưu trữ và API/export được hỗ trợ.

## 10. Bitbucket Smart Mirroring khác Git mirror clone

Bitbucket Cloud có tính năng **Smart Mirroring for Bitbucket Cloud** sử dụng một cài đặt **Bitbucket Data Center do khách hàng tự host** để mirror các repository đặt trên Bitbucket Cloud.

Theo Atlassian:

- Bitbucket Cloud vẫn là **primary**.
- Team ở vị trí xa có thể clone/pull từ mirror gần hơn.
- Mirror và primary được tự động giữ đồng bộ.
- Authentication được ủy quyền về primary.
- Người dùng/groups/permissions của primary được phản ánh trên mirror.
- Các thao tác web như repository browsing và pull requests vẫn được cung cấp bởi Bitbucket Cloud.
- Người dùng có thể push qua mirror; thay đổi được phản ánh về primary.

### 10.1. Mục tiêu của Smart Mirroring

Smart Mirroring phục vụ **hiệu năng và phân phối dữ liệu Git** cho các nhóm ở xa hoặc có network latency cao. Nó giúp clone/pull nhanh hơn khi mirror đặt gần người dùng.

### 10.2. Vì sao Smart Mirroring không phải backup?

Một mirror được tự động đồng bộ với primary nhằm phản ánh trạng thái chính. Nếu branch bị xóa hoặc thay đổi ở primary, mirror cũng được đồng bộ theo mô hình đó; nó không tự cung cấp các generation snapshot độc lập để quay về trước sự cố.

| Tiêu chí | Smart Mirroring | Backup có phiên bản |
| --- | --- | --- |
| Mục tiêu | Clone/pull performance | Recovery |
| Nguồn chính | Bitbucket Cloud primary | Snapshot được quản lý riêng |
| Sync | Tự động giữ đồng bộ | Theo lịch/retention |
| Xóa/sửa ở primary | Có thể được phản ánh ở mirror | Giữ bản cũ theo retention |
| Lịch sử point-in-time | Không phải chức năng cốt lõi | Có |
| Metadata Bitbucket | Web/PR vẫn do Cloud | Phải backup riêng theo phạm vi |
| Restore sau xóa nhầm | Không phải cam kết | Có thể nếu snapshot còn |
| Quyền vận hành | Bitbucket Data Center mirror và Cloud | Backup storage/restore identities |

**Đừng nhầm ba thuật ngữ:** `git clone --mirror`, Bitbucket Smart Mirroring và backup snapshot là các cơ chế khác nhau dù đều dùng từ “mirror”.

## 11. Backup do Atlassian quản lý: có gì và giới hạn gì?

Atlassian công bố Bitbucket Cloud có các lớp resilience và backup do nền tảng quản lý:

- Repository storage dùng hạ tầng fault-tolerant, có redundancy trong region.
- Repository data được nhân bản tới một region địa lý khác.
- Database lưu account/issues/comments cũng được replicate.
- Snapshot backups được tạo **mỗi giờ** và giữ **7 ngày**.
- Snapshots được mã hóa khi lưu và có kiểm tra integrity định kỳ.
- Atlassian thực hiện các bài kiểm tra disaster recovery định kỳ.
- Với sự cố phù hợp, Support có thể hỗ trợ khôi phục **core repository content** trong cửa sổ 7 ngày.

### 11.1. Điều này không thay thế backup của khách hàng

Theo tài liệu Atlassian, Support chỉ có thể khôi phục core repository content trong trường hợp deletion/corruption còn nằm trong cửa sổ 7 ngày. Atlassian cũng nêu không thể phục hồi metadata hoặc nội dung đã xóa quá 7 ngày theo cơ chế này.

Vì vậy:

- Không giả định user có nút self-service để restore snapshot theo giờ.
- Không giả định PR metadata, comments, permissions, webhooks, variables hoặc settings sẽ được phục hồi như Git objects.
- Không chờ đến ngày thứ 6 mới báo Support nếu repository bị xóa.
- Không xem hourly snapshot là cam kết RPO/RTO do tổ chức tự kiểm soát.
- Không thay thế bản backup độc lập cho yêu cầu compliance hoặc long-term retention.

### 11.2. Khả năng phục hồi do vendor và backup do khách hàng

| Trách nhiệm | Atlassian-managed resilience/backup | Customer-owned backup |
| --- | --- | --- |
| Hardware/region redundancy | Atlassian vận hành | Không cần tự xây |
| Platform failover | Atlassian DR | Tổ chức chuẩn bị quy trình làm việc tiếp |
| Restore core repository trong 7 ngày | Support có thể hỗ trợ theo policy | Tổ chức có bản Git riêng |
| Khôi phục metadata/settings đã mất | Không được bảo đảm theo KB | Tổ chức phải backup/export phù hợp |
| Restore sau retention window | Không được bảo đảm | Phụ thuộc retention riêng |
| Restore LFS/binary và tài nguyên phụ | Phải xác minh scope | Backup riêng và test |
| Thời gian khôi phục nghiệp vụ | Theo dịch vụ/vendor | Theo RTO của tổ chức |

### 11.3. SLA uptime không phải backup guarantee

Bitbucket Cloud Premium có thể có uptime SLA theo gói. SLA về availability không đồng nghĩa nhà cung cấp cam kết phục hồi mọi repository metadata hoặc thao tác xóa của khách hàng. Phải đọc riêng **SLA, backup policy, support recovery policy và customer backup requirements**.

## 12. Backup phải bao phủ cả Git lẫn dữ liệu ngoài Git

Một repository trong Bitbucket Cloud có nhiều loại dữ liệu:

| Nhóm dữ liệu | Có trong Git mirror? | Chiến lược backup |
| --- | --- | --- |
| Commits, blobs, trees | Có | Git mirror snapshot |
| Branches/tags và refs được công bố | Có | Git mirror + ref inventory |
| Git notes/custom refs được công bố | Có | Kiểm tra `show-ref` |
| Git LFS binaries | Không tự bảo đảm | `git lfs fetch --all` |
| Submodule repository | Không | Mirror từng repo |
| Pull requests, comments, approvals | Không | API/export hoặc quy trình lưu trữ phù hợp |
| Repository/workspace permissions | Không | Inventory/export settings và access review |
| Branch restrictions/merge checks | Không | Settings inventory/API |
| Webhooks và destinations | Không | Inventory URL/event configuration, không lưu secret plaintext |
| Pipelines build history/logs | Không | Export/retention theo hệ thống CI |
| Pipeline variables/secrets | Không | Secret manager backup, không đưa secret vào Git |
| Deployment environments/permissions | Không | Inventory settings + IAM/secret references |
| Packages/containers | Không | Registry-specific retention/replication |
| Repository Downloads | Không | Backup riêng nếu sử dụng |
| Workspace/project configuration | Không | Admin inventory/export |
| Account/SSO/groups | Không | Atlassian org/IdP governance records |
| External Jenkins/Bamboo | Không | Backup config, logs, credentials và agents theo hệ thống đó |

### 12.1. Tách metadata khỏi secrets

Backup metadata có thể cần biết:

- Variable name và scope.
- Secret owner.
- Environment/target.
- Expiry/rotation date.
- Service identity.
- Cách tạo lại credential.

Không nhất thiết phải export plaintext secret. Credential thật phải được lưu trong **secret manager** có encryption, access policy, audit và backup riêng.

### 12.2. PR metadata và issue data

Nếu yêu cầu khôi phục PRs, comments, approvals hoặc issues, cần xác định API/export phù hợp và giới hạn hiện hành. Git mirror không chứa các đối tượng này.

Một repository duplicate từ Git mirror chỉ chuyển Git data; Atlassian ghi rõ settings, pull requests, Pipelines builds và các metadata khác không được chuyển theo phương thức duplicate Git-only.

## 13. Thiết kế kiến trúc backup độc lập

Một kiến trúc tham khảo:

```text
Bitbucket Cloud workspace
       │
       ├── Git repositories
       │       │
       │       ▼
       │   Read-only backup identity
       │       │
       │       ▼
       │   Git mirror + LFS fetch
       │       │
       │       ▼
       │   Integrity checks + manifest
       │       │
       │       ▼
       │   Versioned snapshots
       │
       ├── Metadata/settings
       │       │
       │       ▼
       │   API/export collector
       │
       ├── Packages/downloads
       │       │
       │       ▼
       │   Registry-specific backup
       │
       └── CI/Secrets/Identity
               │
               ▼
         Separate configuration/secret backup
                       │
                       ▼
             Encrypted offsite storage
                       │
                       ▼
               Immutable retention
                       │
                       ▼
                 Restore test
```

### 13.1. Các nguyên tắc thiết kế

- **Tách tài khoản:** backup identity chỉ có quyền đọc nguồn; restore identity có quyền ghi nhưng không dùng trong job backup thường ngày.
- **Tách vùng lưu:** không đặt toàn bộ backup trong cùng workspace hoặc cùng cloud account với nguồn.
- **Immutable:** ngăn tài khoản vận hành bình thường sửa/xóa bản backup đã chốt.
- **Mã hóa:** khi truyền và lưu; quản lý encryption keys riêng.
- **Versioned:** giữ nhiều mốc thời gian.
- **Integrity:** checksum, Git object verification và LFS validation.
- **Observability:** cảnh báo job thất bại, repo bị bỏ sót, dung lượng tăng bất thường.
- **Restore tested:** có biên bản và thời gian phục hồi đo được.

### 13.2. Mô hình 3-2-1-1-0

Một cách kiểm tra kiến trúc backup:

- **3** bản dữ liệu (production + ít nhất 2 bản sao).
- **2** loại media/storage khác nhau nếu phù hợp.
- **1** bản ở vị trí địa lý/tài khoản độc lập.
- **1** bản offline hoặc immutable.
- **0** lỗi chưa xử lý sau khi kiểm tra restore/integrity.

Đây là nguyên tắc thiết kế tham khảo, không phải cấu hình tự động của Bitbucket.

## 14. Xác định RPO và RTO

**RPO (Recovery Point Objective):** mức dữ liệu tối đa tổ chức chấp nhận mất, tính theo thời gian từ lần backup thành công gần nhất.

**RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ hoặc khả năng làm việc.

Ví dụ:

| Repository | Mức quan trọng | RPO mục tiêu | RTO mục tiêu | Chính sách backup ví dụ |
| --- | --- | --- | --- | --- |
| `payment-api` | Rất cao | 1 giờ | 4 giờ | Mirror refresh mỗi giờ + snapshots độc lập |
| `shared-utils` | Cao | 4 giờ | 8 giờ | Mirror refresh 4 giờ + snapshot hằng ngày |
| `internal-tools` | Trung bình | 24 giờ | 2 ngày làm việc | Mirror hằng ngày + snapshot tuần |
| `sandbox-labs` | Thấp | 7 ngày | 5 ngày làm việc | Snapshot tuần theo retention ngắn |

**Các con số là ví dụ để nhóm tự phê duyệt, không phải SLA của Atlassian.**

### 14.1. Không nhầm RPO với retention

- Backup chạy mỗi giờ không có nghĩa retention là một giờ.
- Retention 90 ngày không có nghĩa RPO là 90 ngày.
- Một mirror cập nhật liên tục không tự tạo 90 điểm khôi phục.
- Vendor giữ snapshot 7 ngày không có nghĩa tổ chức có thể tự restore bất cứ thời điểm nào trong 7 ngày.

### 14.2. RTO cho toàn bộ dịch vụ lớn hơn thời gian push Git

Sau khi có lại source, tổ chức còn cần:

- Tạo workspace/repository.
- Cấp lại permissions/groups.
- Thiết lập branch restrictions và merge checks.
- Khôi phục webhooks và CI integrations.
- Khôi phục secrets/variables/deployment environments.
- Khôi phục Packages/LFS/downloads.
- Xác minh builds và deployment.
- Thông báo developer cập nhật remote/URLs.

Do đó RTO phải đo **từ lúc khai báo sự cố đến khi team thực sự tiếp tục công việc**, không chỉ thời gian `git push`.

## 15. Lịch backup mẫu và quản lý snapshot

Một chính sách mẫu cho `payment-api`:

| Công việc | Lịch ví dụ | Mục đích |
| --- | --- | --- |
| Mirror refresh | Mỗi giờ | Giảm khoảng trễ dữ liệu Git |
| Git LFS fetch | Mỗi giờ hoặc theo thay đổi | Đồng bộ binary objects |
| Immutable snapshot | Mỗi ngày | Point-in-time recovery |
| Weekly snapshot | Mỗi tuần | Dài hạn hơn |
| Monthly archive | Mỗi tháng | Retention/compliance |
| Metadata export | Mỗi ngày và sau thay đổi lớn | Khôi phục settings/PR context |
| Restore drill | Mỗi quý | Chứng minh khả năng phục hồi |
| Access/retention review | Mỗi quý | Kiểm tra quyền và chi phí |

### 15.1. Snapshot manifest

Mỗi bản backup nên ghi:

```json
{
  "workspace": "commerce-team",
  "repository": "payment-api",
  "backup_type": "git-mirror-plus-lfs",
  "captured_at_utc": "2026-12-15T02:00:00Z",
  "source_url": "git@ssh.bitbucket.org:commerce-team/payment-api.git",
  "refs_manifest": "refs.txt",
  "git_object_check": "passed",
  "lfs_capture": "completed",
  "snapshot_id": "payment-api-2026-12-15T0200Z",
  "sha256": "REPLACE_WITH_REAL_HASH",
  "retention_class": "daily-90d"
}
```

Đây là **schema minh họa do tổ chức đề xuất**, không phải Bitbucket API response. Không ghi access token, SSH private key hoặc secret value vào manifest.

### 15.2. Ghi nhận kết quả và failure

Một backup job phải ghi rõ:

- Repository nào đã backup.
- Repository nào bị bỏ qua hoặc mất quyền.
- LFS fetch có thành công không.
- Refs count và object check.
- Snapshot có được upload/commit vào storage không.
- Checksum có khớp không.
- Thời gian chạy và thời gian hoàn tất.
- Lần backup gần nhất đã verified.

Không đánh dấu workspace “backup successful” chỉ vì script kết thúc exit code `0` khi một số repositories bị bỏ qua.

## 16. Backup hàng loạt cho workspace nhiều repositories

Atlassian có một KB hướng dẫn backup nhiều Git repositories bằng script, nhưng ghi rõ script bulk là **third-party/unofficial và không được hỗ trợ chính thức**. Một số phần của hướng dẫn cũ vẫn nhắc app passwords, nên cần rà soát authentication trước khi áp dụng.

### 16.1. Quy trình tổng quát

1. Liệt kê repositories trong workspace qua API có pagination.
2. Lưu inventory: workspace, project, repo slug, privacy, LFS usage nếu biết.
3. Với từng repo, tạo/refresh Git mirror.
4. Fetch LFS objects riêng.
5. Kiểm tra refs/object integrity.
6. Tạo versioned snapshot.
7. Lưu manifest/checksum.
8. Upload tới immutable/offsite storage.
9. Ghi trạng thái từng repo và tổng hợp report.
10. Đối chiếu inventory với danh sách backup để tìm repo bị bỏ sót.

### 16.2. Phân quyền backup identity

Backup identity nên:

- Chỉ đọc repository content.
- Có quyền đọc danh sách repositories cần backup.
- Không có quyền xóa repo, đổi branch restrictions hoặc sửa settings.
- Không có quyền deploy/publish packages nếu không cần.
- Dùng SSH key hoặc API token hiện hành.
- Có expiry/rotation và owner rõ ràng.

Restore identity nên tách riêng và chỉ được dùng khi có change approval.

### 16.3. Không dùng một script bulk không kiểm tra

Trước khi chạy script bên ngoài:

- Review source code.
- Kiểm tra API pagination.
- Kiểm tra rate limits và retry behavior.
- Kiểm tra tên repo/slug chứa ký tự đặc biệt.
- Kiểm tra credentials có bị log hay không.
- Thử trên workspace nhỏ.
- Bảo đảm partial failure không bị báo thành success toàn phần.
- Kiểm tra script có xử lý Git LFS hay chỉ Git refs.

## 17. Kiểm tra tính toàn vẹn của backup

### 17.1. Git object integrity

Trong bare mirror:

```bash
git fsck --full --strict
git show-ref
git count-objects -vH
```

- `fsck`: kiểm tra object graph và lỗi cấu trúc.
- `show-ref`: kiểm tra branch/tag/other refs.
- `count-objects`: xem object count, packed objects và dung lượng.

### 17.2. So sánh refs giữa nguồn và backup

Lưu danh sách refs/SHA ở thời điểm backup:

```bash
git show-ref --head | sort > refs.txt
```

Đối chiếu với bản snapshot sau khi restore. Khi so sánh cần hiểu refs nào Bitbucket công bố và refs nào được phép đẩy sang repository mới.

### 17.3. Kiểm tra LFS

- Xác nhận `git lfs fetch --all` đã hoàn tất.
- Ghi số lượng/size objects theo công cụ và storage metadata.
- Thử tạo working clone từ backup.
- Checkout các commits có LFS files quan trọng.
- Xác nhận binary thật được tải và checksum nội dung đúng.
- Không chỉ kiểm tra pointer file tồn tại.

### 17.4. Kiểm tra checksum của snapshot

Checksum bảo vệ tính toàn vẹn file backup sau khi đóng gói/truyền. Ví dụ:

```bash
sha256sum payment-api-backup.tar.zst
```

Trên Windows có thể dùng `Get-FileHash` với SHA256. Lưu hash ở manifest hoặc evidence store được bảo vệ độc lập.

**Checksum khớp chỉ chứng minh file không đổi so với manifest; không chứng minh dữ liệu gốc đã đầy đủ.** Cần restore test để xác nhận semantics.

## 18. Khôi phục một branch hoặc tag đã xóa

Nếu branch đã xóa nhưng commit còn trong một clone/mirror:

1. Xác định SHA cuối cùng của branch từ backup hoặc clone khác.
2. Xác minh commit thuộc repository đúng.
3. Kiểm tra branch name và branch restrictions hiện tại.
4. Tạo lại branch trong sandbox hoặc theo change approval.
5. Push ref mới lên Bitbucket.
6. Xác minh commit SHA trên giao diện và Git.

Ví dụ từ working clone:

```bash
# Tạo branch từ commit đã xác minh.
git branch release/2.4 <verified-commit-sha>

# Push riêng branch cần khôi phục.
git push origin refs/heads/release/2.4:refs/heads/release/2.4
```

### 18.1. Không khôi phục branch bằng cách push toàn bộ mirror

Nếu chỉ mất một branch, đừng dùng `git push --mirror`. Phạm vi sửa càng nhỏ thì rủi ro ghi đè refs khác càng thấp.

### 18.2. Kiểm tra branch protections sau restore

Branch được tạo lại không nhất thiết tự có mọi policy trước đó. Xác minh:

- Branch restriction.
- Merge checks.
- Required reviewers.
- Default reviewers.
- Deployment restrictions.
- Branch naming/permissions.
- CI status checks.

Git branch ref và Bitbucket branch policy là hai loại dữ liệu khác nhau.

## 19. Khôi phục repository đã xóa từ bản mirror

Atlassian Support có hướng dẫn reinstating deleted repositories từ local copy. Các điều kiện gồm:

- Có local repository chứa hầu hết hoặc toàn bộ branches.
- Có quyền tạo repository mới trong workspace đích.
- Có SSH key hoặc API token với quyền ghi repository phù hợp.

### 19.1. Quy trình khôi phục Git data

1. Xác định bản mirror/backup tốt gần nhất trước thời điểm xóa.
2. Kiểm tra source remote và branch inventory.
3. Chạy `git fsck --full --strict`.
4. Kiểm tra tags và các refs cần thiết.
5. Tạo repository mới trong workspace phù hợp.
6. Copy clone URL SSH/HTTPS từ repository mới.
7. Thêm remote `restore` vào bare mirror.
8. Push branches và tags.
9. Nếu dùng LFS, push toàn bộ LFS objects riêng.
10. Clone repository mới trong working directory và xác minh checkout.

Ví dụ:

```bash
cd payment-api.git

# Thêm repository đích mới, rỗng.
git remote add restore \
  git@ssh.bitbucket.org:commerce-team/payment-api-recovered.git

# Đẩy branches và tags.
git push restore --all
git push restore --tags

# Nếu mirror đã chứa LFS objects:
git lfs push --all restore
```

Đây là ví dụ minh họa. Kiểm tra branch policies, refs và LFS remote URL trước khi chạy trên repository thật.

### 19.2. Vì sao không tự động phục hồi PR metadata?

Atlassian nêu phương thức duplicate/recreate từ Git data chỉ chuyển Git content; repository settings, pull requests, Pipelines builds và metadata khác **không tự chuyển** theo.

Sau khi khôi phục Git, cần:

- Cấu hình lại repository privacy/description/project.
- Cấp lại user/group permissions.
- Tạo lại branch restrictions/merge checks.
- Tạo lại webhooks và integration settings.
- Khôi phục Pipelines variables/Deployment environments từ secret/config backup.
- Khôi phục Packages/Downloads/LFS nếu chưa nằm trong bản backup.
- Thông báo URL mới nếu slug/workspace thay đổi.
- Kiểm tra PR references và Jira links.

### 19.3. Khôi phục trong cửa sổ Atlassian Support

Nếu repository bị xóa hoặc corruption vừa xảy ra, liên hệ Atlassian Support sớm theo policy hiện hành. Tài liệu nêu hỗ trợ restore **core repository content** trong vòng 7 ngày; không giả định mọi metadata sẽ quay lại.

Nếu tự phục hồi sang repository mới, ghi nhận repository ID/slug mới và các hệ thống liên quan phải cập nhật.

## 20. Khôi phục sau force-push hoặc Git corruption

### 20.1. Force-push ghi đè branch

Nếu branch bị force-push sai:

- Dừng các tác vụ tiếp tục push vào branch.
- Xác định SHA đúng từ backup/local clone/release evidence.
- Kiểm tra branch HEAD hiện tại và commit graph.
- Tạo branch recovery để giữ bằng chứng.
- Thực hiện push có phê duyệt, ưu tiên non-force nếu phù hợp.
- Chỉ force update khi đã xác minh đích và được phép.
- Kiểm tra PRs đang mở và các clones của team.

### 20.2. Git object corruption

Nếu clone/CI báo missing blob/tree/commit:

1. Dừng thao tác GC hoặc cleanup có thể làm mất object còn cứu được.
2. Chạy `git fsck --full --strict` trên clone/backup để xác định object thiếu.
3. Kiểm tra các clone khác có object không.
4. Tạo backup của trạng thái lỗi trước khi sửa.
5. Nếu có clone tốt, dùng quy trình phục hồi được Atlassian Support hướng dẫn hoặc tạo repository phục hồi.
6. So sánh commit/refs sau repair.
7. Đối chiếu Git LFS riêng.

Không chạy `git gc --prune=now` trên bản duy nhất đang điều tra.

## 21. Disaster recovery: từ dữ liệu tới dịch vụ có thể làm việc

**DR không phải một câu lệnh Git.** Nó là kế hoạch khôi phục toàn bộ khả năng phát triển và phát hành.

### 21.1. Những gì cần phục hồi

```text
1. Source data
   ├── Git objects/refs
   ├── LFS objects
   └── submodules

2. Bitbucket configuration
   ├── workspace/project/repository settings
   ├── users/groups/permissions
   ├── branch restrictions/merge checks
   └── webhooks/integrations

3. Delivery capability
   ├── Pipelines configuration and variables
   ├── runners
   ├── packages/artifacts
   └── deployment environments/permissions

4. Identity and security
   ├── SSO/managed accounts
   ├── API tokens/SSH keys
   ├── secret manager
   └── audit/investigation evidence

5. Business operations
   ├── developer remotes/URLs
   ├── PR/review process
   ├── release approvals
   └── stakeholder communication
```

### 21.2. Kịch bản DR

| Kịch bản | Mục tiêu đầu tiên | Nguồn phục hồi |
| --- | --- | --- |
| Branch bị xóa | Phục hồi ref đúng | Git mirror/local clone |
| Repository bị xóa | Khôi phục core Git data, tạo repo nếu cần | Support window + backup riêng |
| Force-push sai | Quay lại SHA đúng | Immutable Git snapshot |
| LFS objects mất | Phục hồi binary objects | LFS backup |
| Workspace account compromise | Cô lập identity, revoke keys, restore config/data | Identity/secret/audit records + Git backup |
| Bitbucket Cloud outage | Tiếp tục truy cập code và điều phối công việc | Local Git copies/mirror, Atlassian Statuspage |
| Region/service disruption | Khôi phục hoạt động theo vendor DR và business continuity | Atlassian failover + local recovery plan |
| Toàn workspace bị xóa | Tạo workspace/repositories mới, khôi phục Git và cấu hình | Independent backups + inventory |

### 21.3. Không tạo split-brain

Nếu primary Bitbucket Cloud vẫn hoạt động một phần trong lúc restore, không để hai nơi cùng nhận writes mà không có quy tắc.

- Chọn một **authoritative primary** trong thời gian phục hồi.
- Tạm dừng pushes/deployments nếu cần.
- Ghi nhận last known good SHA.
- Đồng bộ phần commits hợp lệ phát sinh trong thời gian sự cố.
- Chỉ mở writes sau khi refs và ownership được xác minh.

Hai repository cùng có branch `main` không có nghĩa chúng tự hòa giải được.

## 22. Backup và migration không giống nhau

Migration chuyển dữ liệu sang nền tảng/đích mới; backup giữ bản sao để phục hồi. Một lần mirror push sang repository mới có thể giúp migration Git, nhưng chưa chắc chuyển PR metadata, LFS objects hoặc settings.

Atlassian migration documentation cũng nêu các giới hạn về LFS, PR attachments/activity, repository settings và các nội dung không được tự động chuyển tùy migration path.

### 22.1. Ma trận

| Nhu cầu | Mirror clone | Backup snapshot | Migration |
| --- | --- | --- | --- |
| Có bản sao Git objects/refs | Có | Có nếu bao gồm Git | Có thể |
| Giữ điểm khôi phục lịch sử | Chỉ nếu giữ nhiều snapshots | Có | Không phải mục tiêu |
| Chuyển sang workspace mới | Cần push/transfer có kiểm soát | Cần restore | Có |
| Chuyển PR/settings | Không | Chỉ nếu backup metadata | Phụ thuộc migration tool |
| Giữ LFS | Cần thao tác riêng | Cần LFS backup | Cần kiểm tra path |
| Test khả năng restore | Cần | Bắt buộc | Có thể |
| Bảo vệ khỏi xóa nhầm | Chỉ khi snapshot độc lập | Có theo retention | Không tự bảo vệ |

### 22.2. Lập kế hoạch trước migration

- Kiểm kê repositories, LFS, submodules và wiki.
- Xác định PRs/metadata cần giữ.
- Backup source trước migration.
- Thử migrate trên repository sandbox.
- So sánh refs, tags, LFS contents.
- Kiểm tra permissions và integrations.
- Giữ source snapshot bất biến cho tới khi sign-off.
- Chỉ đóng nguồn cũ sau khi đã kiểm chứng destination.

## 23. Bảo mật backup

Bản backup thường chứa toàn bộ source history, bao gồm secrets đã từng commit và dữ liệu nhạy cảm đã xóa khỏi branch hiện tại. **Xóa secret khỏi HEAD không xóa nó khỏi Git history hoặc backup cũ.**

### 23.1. Kiểm soát truy cập

- Backup storage có RBAC riêng, không dùng Bitbucket admin credentials.
- Backup job chỉ đọc nguồn.
- Restore permissions được cấp tạm thời khi cần.
- Không cho developers thông thường xóa immutable snapshots.
- Audit các lần đọc/tải/xóa backup.
- Tách encryption key khỏi backup data.
- Dùng MFA và approval cho quyền quản trị kho lưu.

### 23.2. Ransomware và account compromise

Nếu attacker có quyền xóa Bitbucket repo và backup storage cùng lúc, backup không độc lập. Vì vậy:

- Tách cloud account/subscription hoặc storage tenant.
- Dùng immutable/object-lock retention.
- Có offline/air-gapped copy nếu yêu cầu rủi ro cần.
- Dùng credentials khác nhau cho source read và backup delete.
- Cảnh báo bulk deletion và backup retention changes.
- Giữ bản snapshot trước thời điểm compromise.

### 23.3. Secrets trong Git history

Nếu phát hiện secret trong history:

- Revoke/rotate secret ngay theo loại credential.
- Xác định repositories/forks/clones/backups có bản cũ.
- Không xem backup như kho an toàn để chia sẻ rộng.
- Giữ quyền truy cập backup hạn chế.
- Xử lý lịch sử theo quy trình security; rewriting Git history không thay thế revoke secret.

## 24. Lưu trữ, retention và chi phí

Backup nhiều generation làm tăng dung lượng. Git có thể nén/deduplicate objects trong một repository, nhưng các file snapshots độc lập có thể tạo bản sao dữ liệu lớn; LFS thường là phần dung lượng đáng kể.

### 24.1. Retention mẫu

| Loại snapshot | Retention ví dụ | Mục tiêu |
| --- | --- | --- |
| Hourly recovery points | 48 giờ | Khôi phục thao tác gần nhất |
| Daily | 30–90 ngày | Khôi phục xóa/force-push |
| Weekly | 3–6 tháng | Lỗi phát hiện muộn |
| Monthly | 1–3 năm theo policy | Audit/long-term |
| Legal hold | Theo yêu cầu pháp lý | Bảo tồn evidence |

Các thời hạn trên là **chính sách minh họa**, phải phù hợp luật, data classification, hợp đồng và chi phí tổ chức.

### 24.2. Những gì cần đo

- Tổng Git object storage.
- Git LFS storage.
- Số repository và refs.
- Dung lượng mỗi generation.
- Thời gian backup và restore.
- Tỷ lệ job thành công.
- Số lần restore test thành công.
- Số repositories chưa có backup.
- Metadata coverage.
- Chi phí lưu trữ/egress và encryption/replication.

### 24.3. Không tối ưu dung lượng bằng cách xóa lịch sử trước khi đánh giá

Git history cũ có thể cần cho audit, bisect hoặc release reproduction. Dùng retention có phê duyệt; không tự ý rewrite/prune history để giảm chi phí backup.

## 25. Restore drill: chứng minh có thể phục hồi

Một restore drill là lần thực hành khôi phục có kiểm soát, không làm thay đổi production.

### 25.1. Quy trình định kỳ

1. Chọn một repository đại diện, có branch/tag/LFS/submodule nếu phù hợp.
2. Chọn snapshot theo một thời điểm đã ghi.
3. Xác minh checksum và manifest.
4. Khôi phục vào storage sandbox.
5. Chạy `git fsck --full --strict`.
6. So sánh refs và SHAs với manifest.
7. Tạo repository Bitbucket đích riêng tư hoặc local clone.
8. Push branches/tags theo kế hoạch.
9. Khôi phục LFS objects.
10. Checkout một số commit/tag và xác nhận nội dung file.
11. Khôi phục metadata/settings theo inventory.
12. Thử clone bằng tài khoản developer test.
13. Đo thời gian hoàn tất và ghi RTO thực tế.
14. Ghi chênh lệch RPO thực tế so với mục tiêu.
15. Xóa sandbox theo quy trình sau khi evidence được lưu.

### 25.2. Những gì phải ghi trong biên bản

- Backup snapshot ID và timestamp.
- Nguồn repository và target.
- Người thực hiện/phê duyệt.
- Git refs count và checksum.
- LFS coverage.
- Metadata coverage.
- Kết quả clone/build/deploy thử nếu cần.
- RTO measured.
- RPO measured.
- Failures và remediation.
- Người chịu trách nhiệm đóng findings.

### 25.3. “Backup job xanh” không thay thế restore drill

Một job có thể hoàn tất mà thiếu LFS, bỏ qua repository riêng tư, lỗi pagination hoặc chỉ lưu snapshot ở cùng account. Restore drill mới chứng minh các thành phần có thể được đọc và sử dụng ở đích.

## 26. Kịch bản thực tế: `payment-api` bị xóa nhầm

### 26.1. Hiện trạng giả định

```text
Workspace: commerce-team
Repository: payment-api
Last good backup: 2026-12-14T02:00Z
Git mirror: payment-api.git
LFS backup: fetched
Metadata inventory: 2026-12-13
Deleted: 2026-12-15T08:15Z
```

### 26.2. Phản ứng

1. Xác nhận đúng repository bị xóa và thời điểm.
2. Không tái tạo repository bằng cùng slug một cách vội vàng nếu Support đang xử lý.
3. Liên hệ Atlassian Support sớm nếu cần vendor restore trong cửa sổ 7 ngày.
4. Cô lập account/token nghi gây xóa.
5. Bảo tồn audit/approval evidence.
6. Kiểm tra mirror và snapshot có tồn tại, integrity pass.
7. Xác định restore path: Support core content hay tạo repository mới từ backup.
8. Nếu tạo mới, phục hồi Git branches/tags và LFS.
9. Khôi phục permissions, branch rules, webhooks, variables và integrations.
10. Kiểm tra Pipelines và deployment environments.
11. Chạy CI sandbox, xác minh artifacts và source SHA.
12. Cập nhật developer remotes/URLs và thông báo owner.
13. Theo dõi các PR/issue links hoặc metadata không phục hồi được.
14. Đóng incident khi team có thể clone, review, build và release theo policy.

### 26.3. Kết quả mong đợi

- Git history/branches/tags cần thiết đã phục hồi.
- LFS binary files được tải đúng.
- Permissions/branch protection đã được kiểm tra.
- CI secrets được cấp lại an toàn.
- PR metadata gaps được document.
- Team tiếp tục phát triển mà không có hai primary độc lập.

## 27. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Mirror clone chỉ có một branch | Clone shallow/single branch hoặc URL sai | `git show-ref`, command history | Tạo lại full `--mirror` |
| Không có tags | Fetch config/tag options hoặc refs không được công bố | `git show-ref --tags` | Kiểm tra nguồn/clone |
| Mirror không cập nhật branch mới | Job refresh lỗi/auth/remote sai | `git remote -v`, logs | Sửa credential và refresh |
| Branch đã xóa cũng mất khỏi mirror | `--prune` đồng bộ deletion | Snapshot generations | Restore từ snapshot trước |
| `git push --mirror` báo rejected | Branch restrictions/hidden refs/permissions | Dry-run, push output | Restore theo refs cụ thể |
| Branch không có sau restore | Chưa push branch hoặc branch không có trong backup | `git show-ref`, `git branch -a` | Tìm clone/snapshot khác |
| Tag không được restore | Chỉ dùng `git push --all` | `git show-ref --tags` | `git push --tags` |
| LFS file chỉ hiện pointer | LFS objects chưa fetch/push | LFS fetch/push logs | `git lfs fetch --all`, `git lfs push --all` |
| Archive download thiếu binary | Archive chỉ chứa LFS pointers | `.gitattributes`, pointer file | Backup LFS riêng |
| Submodule không clone | Submodule repo không được backup hoặc URL cũ | `.gitmodules` | Backup/restore từng submodule |
| Repository mới thiếu PRs | Git-only duplicate không chuyển metadata | PR history/inventory | Export/restore metadata riêng nếu hỗ trợ |
| Settings không có sau restore | Git mirror không chứa Bitbucket settings | Metadata inventory | Cấu hình lại |
| Support không restore metadata | Vendor recovery chỉ core repo content | Support policy | Dùng customer metadata backup |
| Support window đã quá 7 ngày | Vượt retention recovery được mô tả | Deletion time | Dùng backup riêng |
| Không tìm thấy snapshot cũ | Chỉ có một mirror đồng bộ | Storage versions/immutability | Tạo versioned backup |
| Backup bị xóa cùng workspace | Cùng quyền/account/storage | IAM and storage audit | Tách backup account |
| `git fsck` báo lỗi | Object corruption/incomplete backup | Full output and other clones | Cô lập bản lỗi, phục hồi từ nguồn tốt |
| LFS fetch 401/403 | Credential thiếu quyền LFS | LFS URL/token permissions | Cấp quyền phù hợp |
| Backup script bỏ sót repo | API pagination/permission/error handling | Inventory vs manifest | Sửa collector, chạy lại |
| Bulk job báo success nhưng có failures | Script không fail toàn job | Per-repo result report | Tổng hợp status chặt |
| Restore push bị branch policy chặn | Branch restriction/permission | Destination settings | Quy trình restore có phê duyệt |
| Mirror chứa refs không mong muốn | Extended refs/remote-tracking refs | `git show-ref` | Chọn refs cần push |
| Smart Mirror có dữ liệu nhưng không khôi phục PR | Smart Mirror chỉ mirror Git data | Cloud UI/API | Dùng primary hoặc metadata backup |
| RTO vượt mục tiêu | Metadata/config restore chậm | Drill timings | Tự động hóa inventory/restore |
| Hash mismatch sau upload | File thay đổi/truyền lỗi | Checksum source/destination | Tải lại từ snapshot tốt |
| Không biết backup có LFS không | Manifest thiếu coverage | Snapshot manifest | Coi backup là chưa đủ, bổ sung |
| Git backup chứa secret cũ | Secret từng được commit | Secret scanning/history | Revoke/rotate, hạn chế backup access |

## 28. Bài thực hành

### Bài A — Phân biệt ba loại mirror/backup

Giải thích bằng ví dụ:

1. `git clone --mirror`.
2. Mirror được cập nhật mỗi giờ và prune refs cũ.
3. Bitbucket Smart Mirroring for Cloud.
4. Snapshot hằng ngày được lưu immutable 90 ngày.
5. DR plan có RPO 1 giờ, RTO 4 giờ.

Với mỗi trường hợp, nêu nó giải quyết hiệu năng, backup hay recovery.

### Bài B — Tạo mirror clone trên sandbox

1. Tạo repository sandbox trong workspace thử nghiệm.
2. Tạo ít nhất hai branches và một tag.
3. Chạy `git clone --mirror`.
4. Kiểm tra `git show-ref`.
5. Chạy `git fsck --full --strict`.
6. Lưu snapshot và manifest.
7. Tạo một branch mới ở nguồn.
8. Chạy `git remote update --prune`.
9. Xác nhận branch mới xuất hiện.
10. Xóa một branch thử nghiệm ở nguồn và quan sát tác động prune.
11. Không làm trên production repo.

### Bài C — Kiểm tra Git LFS

1. Tạo một LFS file giả lập trong sandbox.
2. Commit/push lên repository.
3. Mirror clone repo.
4. Chạy `git lfs fetch --all origin`.
5. Tạo restore target.
6. Push Git branches/tags và LFS objects riêng.
7. Clone target và xác minh binary tải được.
8. So sánh với archive download chỉ có pointer.

### Bài D — Restore branch đã xóa

Một developer xóa `release/2.4` nhưng backup mirror có branch đó.

- Xác định SHA cuối.
- Tạo branch từ SHA.
- Push riêng ref cần khôi phục.
- Kiểm tra branch restrictions/merge checks.
- Ghi evidence.
- Giải thích vì sao không cần `git push --mirror`.

### Bài E — Restore repository đã xóa

Giả sử `payment-api` bị xóa:

1. Xác định backup trước thời điểm xóa.
2. Xác minh Git/LFS integrity.
3. Tạo repo mới trong sandbox.
4. Push branches/tags.
5. Khôi phục LFS.
6. Reapply permissions/branch restrictions.
7. Khôi phục webhook/Pipelines config từ inventory.
8. Xác minh clone/build.
9. Ghi metadata không được phục hồi.
10. Tính RTO thực tế.

### Bài F — Tính RPO/RTO

Tổ chức yêu cầu:

```text
payment-api:
  RPO <= 1 hour
  RTO <= 4 hours

shared-utils:
  RPO <= 4 hours
  RTO <= 8 hours
```

Hãy thiết kế:

- Mirror refresh frequency.
- Snapshot frequency.
- LFS backup schedule.
- Metadata export schedule.
- Retention.
- Immutable storage.
- Restore test frequency.
- Owner/approval.

### Bài G — Threat model backup

Một admin bị chiếm tài khoản và xóa workspace, mirror, backup storage đều nằm cùng account.

Hãy đề xuất:

- Backup account độc lập.
- Read-only source identity.
- Immutable retention.
- Offline copy nếu cần.
- Encryption key separation.
- Restore credential tách biệt.
- Alert khi xóa hàng loạt.
- Diễn tập phục hồi.

### Bài H — Phân tích `git push --mirror`

Đích có branch `hotfix/customer` nhưng backup không có. Hãy mô tả hậu quả có thể xảy ra với `git push --mirror`, cách dùng `--dry-run`, khi nào chỉ push `--all`/`--tags`, và tại sao chỉ dùng mirror push trên đích mới/rỗng hoặc đã phê duyệt.

## 29. Câu hỏi tự đánh giá

1. Git mirror clone khác clone thông thường thế nào?
2. `--mirror` ngầm bao gồm lựa chọn nào?
3. Git mirror clone chứa những loại refs nào?
4. Vì sao shallow clone không phù hợp backup toàn bộ lịch sử?
5. Git objects và refs có vai trò gì?
6. `git remote update --prune` làm gì?
7. Vì sao một mirror cập nhật liên tục có thể mất branch đã xóa?
8. Vì sao cần nhiều snapshot generations?
9. `git push --mirror` có thể force-update và delete refs như thế nào?
10. Khi nào nên dùng `git push --all` và `git push --tags`?
11. Vì sao `git push --mirror` không nên chạy vào primary production tùy tiện?
12. Git LFS pointer khác binary content ở điểm nào?
13. Lệnh nào lấy LFS objects cho toàn bộ refs?
14. Vì sao archive download không phải full LFS backup?
15. Git submodule cần backup thế nào?
16. PR metadata có trong Git mirror không?
17. Workspace/repository permissions có trong Git objects không?
18. Bitbucket Smart Mirroring dùng Bitbucket Data Center hay Git bare repository?
19. Smart Mirroring phục vụ mục tiêu gì?
20. Vì sao Smart Mirroring không thay thế immutable backup?
21. Atlassian snapshot backup được tạo với tần suất nào theo KB?
22. Retention snapshot Atlassian được mô tả là bao lâu?
23. Support có thể hỗ trợ restore core repository content trong cửa sổ nào?
24. Metadata có được bảo đảm khôi phục cùng core Git data không?
25. Vì sao SLA uptime khác backup/restore policy?
26. RPO là gì?
27. RTO là gì?
28. Vì sao RPO 1 giờ không tự suy ra từ việc vendor có hourly snapshots?
29. Vì sao backup job success chưa chứng minh restore thành công?
30. Manifest cần ghi những trường nào?
31. `git fsck --full --strict` kiểm tra gì?
32. Vì sao checksum không chứng minh dữ liệu nguồn đầy đủ?
33. Khi restore repository mới, những Bitbucket settings nào cần tạo lại?
34. API token backup nên có quyền gì?
35. Vì sao backup identity nên tách restore identity?
36. Immutable backup giảm rủi ro ransomware như thế nào?
37. Làm sao tránh split-brain khi primary vẫn hoạt động một phần?
38. Khi nào cần liên hệ Atlassian Support thay vì tự restore?
39. Vì sao phải ghi coverage gap của LFS/PR metadata?
40. Một restore drill tốt cần đo những gì?

**Tiêu chí đạt:** Người học tạo được mirror clone đầy đủ, xác minh Git refs/object integrity, nhận diện LFS và metadata gaps, giải thích Smart Mirroring không phải backup, thiết kế backup versioned/offsite, và khôi phục thành công branch hoặc repository sandbox với RPO/RTO được đo.

## 30. Checklist triển khai

### Git mirror và repository content

- [ ] Clone dùng `--mirror`, không dùng shallow clone.
- [ ] Đúng workspace/repository URL và authentication.
- [ ] `git show-ref` được lưu trong manifest.
- [ ] `git fsck --full --strict` thành công.
- [ ] Branches/tags/extended refs được kiểm tra.
- [ ] LFS objects được fetch riêng.
- [ ] Submodules được backup riêng.
- [ ] Wiki/downloads/packages được kiểm kê theo nhu cầu.
- [ ] Không dùng `git push --mirror` vào primary tùy tiện.

### Backup và retention

- [ ] Có nhiều snapshot generations.
- [ ] Có bản lưu ngoài Bitbucket account.
- [ ] Có immutable/offline copy theo yêu cầu.
- [ ] Encryption at rest/in transit.
- [ ] Checksum và manifest.
- [ ] Lịch backup phù hợp RPO.
- [ ] Retention phù hợp compliance/cost.
- [ ] Job report từng repository, không bỏ sót lỗi.
- [ ] Backup identity chỉ có quyền đọc.
- [ ] Restore identity tách biệt.

### Metadata và integrations

- [ ] Workspace/project/repository permissions.
- [ ] Branch restrictions/merge checks.
- [ ] Pull requests/comments/approvals theo yêu cầu.
- [ ] Webhooks và event subscriptions.
- [ ] Pipelines configuration, variables và runner inventory.
- [ ] Deployment environments/permissions.
- [ ] Packages, Downloads và external artifacts.
- [ ] Secrets được quản lý riêng, không plaintext trong Git.
- [ ] Jira/IdP/CI integrations có owner và recovery notes.

### Disaster recovery

- [ ] RPO/RTO đã được business owner duyệt.
- [ ] Có runbook xóa branch/repository/force-push/corruption/outage.
- [ ] Có đầu mối Atlassian Support và biết cửa sổ 7 ngày.
- [ ] Có sandbox restore test định kỳ.
- [ ] Đo thời gian restore và completeness.
- [ ] Có quy tắc chọn authoritative primary.
- [ ] Có quy trình cập nhật developer remotes.
- [ ] Có thông báo incident và post-incident review.
- [ ] Coverage gaps được ghi nhận rõ.

## 31. Tài liệu tham khảo chính thức

Các nguồn dưới đây dành cho **Bitbucket Cloud** và Git. Một số Atlassian KB về authentication có thể còn ví dụ app password cũ; khi thực hiện phải dùng SSH hoặc API token/Git Credential Manager hiện hành.

- [Backup Bitbucket Cloud Git repositories — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/)
- [Does Bitbucket Cloud back up my repositories? — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/does-bitbucket-cloud-backup-my-repositories/)
- [Reinstating deleted Bitbucket repositories from a local copy — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/reinstating-deleted-bitbucket-repositories-from-a-local-copy/)
- [How to duplicate a Bitbucket Cloud repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-duplicate-a-bitbucket-cloud-repository/)
- [Work with Bitbucket Smart Mirroring — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/work-with-bitbucket-smart-mirroring/)
- [Use Smart Mirroring for Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-mirroring-for-bitbucket-cloud/)
- [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Current limitations for Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/)
- [Moving Git Large Files to Git LFS in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/)
- [Git clone documentation — Git SCM](https://git-scm.com/docs/git-clone)
- [Git push documentation — Git SCM](https://git-scm.com/docs/git-push)
- [Git remote documentation — Git SCM](https://git-scm.com/docs/git-remote)
- [Clone a Git repository — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Set up and use repository access keys — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys/)
- [Bitbucket Cloud API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/)
- [Bitbucket Cloud REST API — Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/)
- [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [Bitbucket Cloud Migration Assistant — What gets migrated](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/)

**Ghi nhớ:** `git clone --mirror` tạo bản sao Git bare với lịch sử và refs được công bố; nó **không tự backup LFS binaries, PR metadata, permissions, webhooks, Pipelines settings hoặc deployment secrets**. Bitbucket Smart Mirroring giúp clone/pull nhanh và đồng bộ với Cloud primary, nên không phải point-in-time backup. Atlassian quản lý snapshot hourly với retention 7 ngày và Support có thể hỗ trợ khôi phục core repository content trong cửa sổ đó, nhưng không bảo đảm khôi phục metadata. Hệ thống an toàn cần **snapshot có phiên bản, immutable/offsite, LFS + metadata coverage, RPO/RTO rõ ràng và restore drills**. Đặc biệt, `git push --mirror` có thể force-update và xóa refs ở đích; chỉ sử dụng sau khi kiểm tra kỹ trên đích được phê duyệt.
