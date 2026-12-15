# Sử dụng Sourcetree cùng repository Bitbucket

## 1. Mục tiêu bài học

**Sourcetree** là ứng dụng giao diện đồ họa giúp làm việc với Git trên máy cá nhân. **Bitbucket Cloud** là nơi lưu repository từ xa, quản lý quyền truy cập, branch, pull request (PR), code review, merge checks và các tích hợp CI/CD. Khi kết hợp hai công cụ, developer có thể thao tác commit, branch, fetch, pull, push, merge, stash và xem lịch sử bằng giao diện, trong khi nhóm vẫn quản lý việc cộng tác và kiểm soát thay đổi trên Bitbucket.

Bài học thuộc chương **Tích hợp mở rộng**, module `COLLABORATION_BITBUCKET`. Sau bài, người học có thể:

- Giải thích vai trò của Sourcetree, Git local repository, Bitbucket remote repository và remote `origin`.
- Cài đặt Sourcetree, thêm tài khoản Bitbucket Cloud và chọn phương thức xác thực HTTPS/API token hoặc SSH.
- Clone repository Bitbucket vào thư mục local và kiểm tra cấu hình remote.
- Tạo/checkout branch, xem commit graph, stage thay đổi, viết commit message và push branch lên Bitbucket.
- Phân biệt **Fetch**, **Pull** và **Push**, hiểu tác động của từng thao tác.
- Dùng Sourcetree để xem diff, xử lý merge conflict, stash thay đổi tạm thời, xem tag và lịch sử commit.
- Kết hợp Sourcetree với giao diện Bitbucket Cloud để tạo PR, review, kiểm tra build status và merge theo chính sách nhóm.
- Sử dụng Git LFS khi repository có file lớn và biết các giới hạn cần lưu ý.
- Xử lý lỗi xác thực, SSH key, remote URL, non-fast-forward, branch restriction, conflict và LFS.
- Bảo vệ token/SSH private key, không nhầm thao tác Git local với quyền được cấp trên Bitbucket.

> **Phạm vi:** Sourcetree trên Windows/macOS làm việc với **Bitbucket Cloud Git repository**. Các tên menu có thể khác đôi chút theo phiên bản và hệ điều hành. Hướng dẫn API token bên dưới dựa trên tài liệu Atlassian hiện hành; phiên bản tối thiểu được Atlassian ghi nhận là **Sourcetree 3.4.24 trên Windows** và **4.2.14 trên macOS** để hỗ trợ API tokens đầy đủ. Không commit hoặc gửi private key/token vào repository, PR hay chat.

## 2. Hiểu kiến trúc làm việc: Sourcetree không thay thế Bitbucket

Sourcetree là **Git client** trên máy tính. Nó không phải nơi lưu repository trung tâm, không tự tạo quyền cho đồng đội và không thay thế quy trình PR/merge checks trên Bitbucket.

```text
Máy developer                               Bitbucket Cloud
----------------                            ----------------
Sourcetree                                   Workspace
  |                                            |
  +-- Local Git repository                     +-- Repository
  |     |                                      |     |
  |     +-- working tree                       |     +-- Branches
  |     +-- staging area                       |     +-- Commits
  |     +-- local commits                      |     +-- Tags
  |     +-- local branches                     |     +-- Pull requests
  |     +-- remote-tracking refs               |     +-- Pipelines/build status
  |                                            |
  +-- Fetch / Pull --------------------------->|
  |<-------------------------------------------+
  |
  +-- Commit / Push -------------------------->|
  |                                            |
  +-- Open Bitbucket in browser --------------> PR / Review / Merge
```

Các khái niệm:

| Thành phần | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| **Working tree** | Máy developer | File đang sửa trong thư mục project |
| **Staging area / index** | Git local | Các thay đổi được chọn để đưa vào commit kế tiếp |
| **Local commit** | Git local repository | Snapshot thay đổi đã được commit |
| **Local branch** | Git local | Con trỏ tới commit trong clone hiện tại |
| **Remote repository** | Bitbucket Cloud | Nơi nhóm chia sẻ code và lịch sử |
| **Remote-tracking branch** | Git local, ví dụ `origin/main` | Bản tham chiếu trạng thái branch từ lần fetch gần nhất |
| **Pull request** | Bitbucket Cloud | Nơi đề xuất, review và hợp nhất thay đổi |
| **Pipelines** | Bitbucket Cloud | Chạy build/test theo trigger và cấu hình CI |

**Sourcetree không đồng bộ tức thời mọi thay đổi.** Bạn cần fetch/pull để lấy cập nhật từ Bitbucket, commit để lưu thay đổi local, rồi push để gửi commit lên remote. Một commit đã tạo trên máy chưa có nghĩa đồng đội đã nhìn thấy nó.

## 3. Cài đặt và chuẩn bị Sourcetree

### 3.1. Cài ứng dụng từ nguồn chính thức

1. Truy cập trang [Sourcetree](https://www.sourcetreeapp.com/) của Atlassian.
2. Chọn bản cài phù hợp với Windows hoặc macOS.
3. Cài đặt theo hướng dẫn của hệ điều hành và kiểm tra cập nhật.
4. Đảm bảo Git được cài/cấu hình theo lựa chọn của Sourcetree.
5. Mở Sourcetree, xác nhận phiên bản trong **Help/About Sourcetree** (Windows) hoặc **Sourcetree → About Sourcetree** (macOS).

Đối với **API token Bitbucket Cloud**, Atlassian yêu cầu tối thiểu:
- **Windows:** Sourcetree 3.4.24.
- **macOS:** Sourcetree 4.2.14.

Các bản cũ có thể gặp lỗi xác thực khi dùng API token; nên cập nhật phiên bản được hỗ trợ trước khi điều tra các lỗi token.

### 3.2. Cấu hình tên và email commit

Git ghi nhận tác giả/committer của commit bằng tên và email. Sourcetree dùng Git config của máy hoặc repository. Cấu hình phù hợp với danh tính công việc:

```bash
# Cấu hình cho mọi repository của user hiện tại:
git config --global user.name "Nguyen Van A"
git config --global user.email "nguyen.a@example.com"

# Kiểm tra:
git config --global --get user.name
git config --global --get user.email
```

Nếu repository cần danh tính khác, có thể cấu hình riêng khi đang đứng trong thư mục repo bằng `git config user.name` và `git config user.email` (không có `--global`). Không dùng email giả hoặc email của đồng nghiệp. Email commit cần tuân theo chính sách bảo mật/email visibility của tổ chức.

### 3.3. Thư mục clone và quy ước nhóm

Tạo thư mục dễ quản lý, ví dụ:

```text
D:\work\bitbucket\
  api-service\
  web-portal\
  platform-infra\
```

Tránh clone vào thư mục đồng bộ đám mây hoặc ổ đĩa mạng không phù hợp với Git nếu có nguy cơ file lock, permission hoặc latency. Không đặt nhiều clone khác nhau cùng tên bookmark khiến dễ thao tác nhầm repository.

## 4. Kết nối tài khoản Bitbucket Cloud với Sourcetree

Có hai phương thức thường dùng:

| Phương thức | Cơ chế | Khi phù hợp |
| --- | --- | --- |
| **HTTPS + API token** | Git qua HTTPS, Sourcetree gửi API token theo cấu hình tài khoản | Người dùng muốn xác thực qua token, có thể quản lý expiry/scope |
| **SSH key** | Git dùng cặp public/private key, xác thực bằng SSH | Developer đã quản lý SSH key và muốn clone/fetch/push qua SSH |

Chọn **một phương thức thống nhất** cho remote đang dùng; nếu đổi HTTPS ↔ SSH, cần kiểm tra lại remote URL và credentials trong Sourcetree.

## 5. HTTPS với API token: cấu hình tài khoản an toàn

### 5.1. Tạo token với scope tối thiểu cần dùng

Trong Bitbucket Cloud, API token được tạo ở phần **Atlassian Account → Security → Create and manage API tokens → Create API token with scopes**. Đối với Sourcetree làm việc với repository, tài liệu Atlassian liệt kê các scope:

- `read:user:bitbucket`: đọc thông tin user cần thiết.
- `read:workspace:bitbucket`: xem workspace.
- `read:repository:bitbucket`: đọc repository, clone/fetch.
- `write:repository:bitbucket`: push thay đổi repository.
- `read:pullrequest:bitbucket` và `write:pullrequest:bitbucket`: tùy chọn nếu cần thao tác PR được hỗ trợ.

**Chỉ cấp scope theo công việc.** Nếu Sourcetree chỉ cần clone/fetch, không cấp scope write chỉ để “cho chắc”. Nếu muốn push branch, cần quyền ghi phù hợp. Quyền API token cũng không vượt quyền repository của tài khoản: token có scope Write không giúp user push vào branch bị Bitbucket chặn bởi branch restrictions.

Khi tạo token:
1. Đặt tên có nghĩa, ví dụ `Sourcetree-workstation`.
2. Đặt ngày hết hạn theo policy tổ chức.
3. Chọn đúng scopes.
4. Tạo token, sao chép vào nơi quản lý bí mật phù hợp.
5. Không commit token, dán vào URL remote, ảnh chụp màn hình hoặc log.

### 5.2. Thêm API token vào Sourcetree

**Windows:**
1. Mở **Tools → Options**.
2. Chọn tab **Authentication**.
3. Chọn **Add** hoặc chỉnh tài khoản Bitbucket.
4. Host: **Bitbucket**.
5. Auth Type: **API Token**.
6. User Email: email Atlassian của tài khoản.
7. API Token: token vừa tạo.
8. Lưu cấu hình.

**macOS:**
1. Mở **Sourcetree → Preferences**.
2. Chọn tab **Accounts**.
3. Add/Edit tài khoản.
4. Host: **Bitbucket**; Auth Type: **API Token**.
5. Nhập email Atlassian và token.
6. Lưu cấu hình.

Sau khi thêm tài khoản, thử mở danh sách repository từ tab **Remote** hoặc clone repository được cấp quyền. Nếu token có expiry, khi hết hạn bạn phải tạo token mới và cập nhật trong Sourcetree. Không dùng app password cũ theo hướng dẫn lỗi thời khi Atlassian đã hướng dẫn chuyển ứng dụng bên thứ ba sang API tokens.

### 5.3. Xác thực không đồng nghĩa quyền repository

Nếu clone private repository báo lỗi:
- Xác nhận email và token đúng.
- Xác nhận token còn hạn và có `read:repository:bitbucket`.
- Kiểm tra user được cấp quyền Read trên đúng repository/workspace.
- Xem URL có đúng workspace slug và repository slug.
- Không thêm scope rộng hơn khi lỗi thực chất do user chưa được mời vào repository.

Nếu push bị từ chối, ngoài token scope cần kiểm tra **repository Write**, branch restrictions, branch permissions và PR policy.

## 6. SSH key: lựa chọn khác cho Git operations

### 6.1. Public key và private key

SSH sử dụng một cặp khóa:

- **Private key:** ở máy developer, được bảo vệ bằng passphrase và agent/keychain; không gửi lên Bitbucket.
- **Public key:** thêm vào Bitbucket Account settings → SSH keys.
- Khi kết nối, Bitbucket xác minh chữ ký bằng public key đã đăng ký; private key không rời máy.

Không gửi file private key `id_ed25519`, `.ppk` hoặc bản backup cho đồng đội. Nếu key bị lộ, gỡ/revoke key và tạo key mới.

### 6.2. Tạo SSH key trên Windows bằng Sourcetree

Tài liệu Atlassian mô tả luồng Windows:

1. Trong Sourcetree, thêm Bitbucket account và chọn **SSH** làm Preferred Protocol.
2. Vào **Tools → Create or Import SSH Keys**.
3. Dùng PuTTY Key Generator tạo key; thao tác chuột theo hướng dẫn để sinh entropy.
4. Đặt passphrase mạnh.
5. Lưu public key thành file `.pub` và private key theo định dạng mà công cụ cung cấp.
6. Mở **Pageant** (SSH authentication agent đi kèm Sourcetree), chọn **Add Key** và nạp private key.
7. Mở Bitbucket → Account settings → **SSH keys** → **Add key**.
8. Dán nội dung **public key**, đặt label dễ nhận diện và lưu.
9. Chọn SSH URL khi clone hoặc đổi remote.

**Chỉ public key được đưa lên Bitbucket.** Nếu sử dụng OpenSSH thay vì PuTTY/Pageant, cần cấu hình agent và định dạng khóa phù hợp; không trộn tùy tiện hai hệ công cụ.

### 6.3. macOS và OpenSSH

Trên macOS, có thể tạo Ed25519 key bằng OpenSSH:

```bash
# Tạo key mới, thay email bằng nhãn của chính bạn:
ssh-keygen -t ed25519 -C "nguyen.a@example.com"

# Bật ssh-agent và thêm key theo cấu hình macOS:
eval "$(ssh-agent -s)"
ssh-add --apple-use-keychain ~/.ssh/id_ed25519

# Hiển thị public key để copy vào Bitbucket:
cat ~/.ssh/id_ed25519.pub
```

Tùy phiên bản macOS/OpenSSH, tham số `--apple-use-keychain` có thể khác; nếu lệnh không được hỗ trợ, xem tài liệu hệ điều hành và `ssh-add --help`. Không dùng `cat ~/.ssh/id_ed25519` để copy private key lên Bitbucket.

### 6.4. Kiểm tra SSH và remote

URL SSH thường có dạng:

```text
git@bitbucket.org:<workspace>/<repository>.git
```

Có thể kiểm tra kết nối SSH theo hướng dẫn Bitbucket; sau đó xem remote trong Sourcetree hoặc terminal:

```bash
git remote -v
git ls-remote origin
```

`git ls-remote` đọc refs từ remote, không thay đổi working tree. Nếu đã clone HTTPS nhưng muốn đổi sang SSH, cập nhật remote URL theo URL copy từ nút **Clone** của repository. Không tự đoán slug hoặc dùng URL của một repository khác.

## 7. Clone repository Bitbucket bằng Sourcetree

### 7.1. Cách clone từ giao diện Bitbucket

1. Đăng nhập Bitbucket Cloud, mở đúng workspace/repository.
2. Chọn nút **Clone**.
3. Chọn **Clone in Sourcetree**.
4. Sourcetree mở hộp thoại **Clone this repository**.
5. Kiểm tra URL remote (HTTPS/SSH) đúng với tài khoản đã cấu hình.
6. Chọn **Destination Path** — thư mục lưu clone trên máy.
7. Chọn **Bookmark Name** — tên hiển thị trong Sourcetree.
8. Nhấn **Clone** và chờ tải repository.

Clone tạo bản sao local gồm working tree và Git metadata. Sourcetree thường hiển thị:

- **Branches list:** danh sách local/remote branches.
- **Files list:** file trong repository.
- **Action buttons:** Fetch, Pull, Push, Branch, Merge, Stash, Commit...
- **Commits list:** lịch sử commit và thông tin từng commit.
- **Diff panel:** nội dung khác biệt của file được chọn.

### 7.2. Clone từ tab Remote trong Sourcetree

1. Mở tab **Remote**.
2. Chọn Bitbucket account đã cấu hình.
3. Tìm workspace/repository cần clone.
4. Chọn **Clone**.
5. Xác nhận URL, destination và bookmark name.
6. Hoàn tất clone.

Nếu repository private không xuất hiện, không có nghĩa repository bị xóa: tài khoản có thể chưa có quyền Read, token thiếu scope, tài khoản sai workspace hoặc remote account chưa xác thực.

### 7.3. Kiểm tra clone sau khi hoàn tất

Trong Sourcetree:
- Mở đúng bookmark vừa clone.
- Kiểm tra branch hiện tại và commit mới nhất.
- Xem **Remotes → origin** có branch phù hợp.
- Mở **Repository Settings → Remotes** hoặc kiểm tra bằng lệnh `git remote -v`.

Ví dụ:

```text
origin  https://bitbucket.org/nhom-san-pham/api-service.git (fetch)
origin  https://bitbucket.org/nhom-san-pham/api-service.git (push)
```

Một remote thường có tên `origin`, nhưng tên này có thể được thay đổi. Không coi `origin` là từ khóa bắt buộc của Git; nó chỉ là tên remote mặc định phổ biến.

## 8. Branch, checkout và workflow feature branch

### 8.1. Tạo branch mới từ base branch đã cập nhật

Quy trình khuyến nghị:

1. Fetch từ Bitbucket để cập nhật remote-tracking refs.
2. Checkout base branch, thường là `main` hoặc `develop` theo quy ước nhóm.
3. Pull để cập nhật local base branch nếu cần.
4. Chọn **Branch** trong Sourcetree.
5. Nhập tên branch, ví dụ `feature/API-142-add-token-validation`.
6. Chọn điểm bắt đầu là base branch hiện tại.
7. Tạo branch và kiểm tra branch đang được checkout.

Branch là con trỏ Git local; khi tạo mới, chưa có nghĩa Bitbucket đã có branch đó.

### 8.2. Commit thay đổi trên branch riêng

Ví dụ workflow:

```text
main
  |
  +--- feature/API-142-add-token-validation
             |
             +-- commit A
             +-- commit B
             |
             +-- push to Bitbucket
             |
             +-- Pull request -> review -> merge
```

Trong Sourcetree:
- Thực hiện thay đổi trong editor/IDE.
- Mở tab **File Status**.
- Xem file modified/untracked.
- Chọn file hoặc phần thay đổi cần đưa vào staging.
- Kiểm tra diff trước khi commit.
- Viết message mô tả mục đích.
- Chọn **Commit**; nếu muốn gửi remote, tiếp tục Push sau đó.

Không commit file sinh tự động, log, secret, file cấu hình cá nhân hoặc dữ liệu build trừ khi dự án yêu cầu. Kiểm tra `.gitignore` trước khi stage.

### 8.3. Push branch lần đầu

Sau khi tạo local commits, chọn **Push**:
1. Chọn remote `origin`.
2. Chọn local branch muốn push.
3. Kiểm tra remote branch đích.
4. Bật tùy chọn **Track** hoặc thiết lập upstream nếu phù hợp.
5. Push và kiểm tra branch đã xuất hiện trên Bitbucket.

Push chỉ gửi commit lên remote. Nó **không tự tạo PR**, không tự approve và không merge vào `main`.

## 9. Fetch, Pull và Push: phân biệt trước khi thao tác

| Hành động | Ý nghĩa | Thay đổi working tree? | Khi dùng |
| --- | --- | --- | --- |
| **Fetch** | Tải refs/commit mới từ remote và cập nhật remote-tracking refs | Thường không thay file đang checkout | Trước khi xem cập nhật hoặc đồng bộ base branch |
| **Pull** | Fetch rồi tích hợp thay đổi vào branch hiện tại (merge hoặc rebase theo cấu hình) | Có thể thay đổi file/HEAD | Cập nhật branch local từ upstream |
| **Push** | Gửi local commits lên remote branch/tag được chọn | Không cập nhật working tree local | Chia sẻ commits với Bitbucket |
| **Checkout** | Chuyển sang branch/commit khác | Có thể thay nội dung working tree | Đổi branch để làm việc |
| **Merge** | Kết hợp lịch sử hai nhánh | Có thể tạo merge commit hoặc fast-forward | Tích hợp nhánh theo workflow |
| **Rebase** | Phát lại commits trên base mới | Viết lại commit IDs của nhánh được rebase | Làm lịch sử feature branch tuyến tính khi policy cho phép |

### 9.1. Fetch trước khi quyết định Pull

Fetch hữu ích vì nó cập nhật thông tin remote mà chưa trộn vào branch đang làm. Sau fetch, Sourcetree có thể cho thấy remote branch đã tiến thêm bao nhiêu commit và commit nào đang khác local.

```bash
git fetch origin
git status
git log --oneline --graph --decorate --all -15
```

Lệnh trên là thao tác đọc/đồng bộ metadata. Sau khi hiểu thay đổi, bạn chọn Pull, Merge hoặc Rebase theo quy ước nhóm.

### 9.2. Pull có thể tạo merge hoặc rebase

Tùy cấu hình Git/Sourcetree, Pull có thể tích hợp remote bằng merge hoặc rebase. Trước khi bấm, kiểm tra tùy chọn Pull và branch upstream. Với feature branch chưa chia sẻ, rebase có thể hữu ích; với branch đã chia sẻ, tránh viết lại lịch sử khiến đồng đội phải xử lý commit bị thay đổi.

### 9.3. Push bị từ chối

Lỗi `non-fast-forward` thường có nghĩa remote branch đã có commits mà local branch chưa tích hợp. Cách xử lý an toàn:

1. Fetch remote.
2. Xem commit graph và xác định thay đổi từ đồng đội.
3. Pull/merge hoặc rebase theo chính sách nhóm.
4. Giải quyết conflict nếu có.
5. Chạy test.
6. Push lại.

Không vội bấm **Force Push**. Force push có thể thay lịch sử remote và làm mất commit của người khác. Chỉ dùng khi branch riêng, hiểu rõ tác động và chính sách cho phép.

## 10. Stage, commit và xem diff trong Sourcetree

### 10.1. Staging area

Git tách thao tác sửa file khỏi thao tác commit:

```text
Working tree
  file A modified
  file B modified
  file C untracked
        |
        | chọn A và một phần B
        v
Staging area
  file A
  selected hunks of file B
        |
        | Commit
        v
Local commit
  snapshot chỉ gồm những thay đổi đã stage
```

Điều này cho phép một commit tập trung vào một mục đích, ngay cả khi bạn đang làm nhiều việc trên cùng working tree.

### 10.2. Kiểm tra diff trước commit

Trong Sourcetree, chọn file ở **File Status** để xem diff. Kiểm tra:
- Thay đổi có đúng ticket/PR không?
- Có vô tình đưa mật khẩu, token, file build hoặc dữ liệu cá nhân vào không?
- Có xóa logic hoặc đổi cấu hình ngoài phạm vi không?
- Tên file/line endings có bị thay đổi không mong muốn không?
- Test liên quan đã chạy chưa?

Có thể stage toàn bộ file hoặc stage từng hunk/line nếu phiên bản hỗ trợ. Khi stage một phần, phần còn lại vẫn ở working tree; kiểm tra lại tab File Status để không quên thay đổi ngoài dự định.

### 10.3. Commit message có thể truy vết

Một message rõ:

```text
API-142 Validate access token before creating session

- Reject expired tokens.
- Add tests for missing issuer.
```

Message nên nói **đã thay đổi điều gì và vì sao**; dùng issue key theo quy ước Jira/Bitbucket của nhóm. Tránh message chung chung như `update`, `fix`, `test`. Không nhét secret hoặc thông tin khách hàng vào message vì commit history có thể tồn tại lâu dài.

## 11. Tạo Pull Request và code review trên Bitbucket

Sourcetree quản lý Git local/remote; PR là quy trình cộng tác được quản lý trong Bitbucket Cloud. Sau khi push branch:

1. Mở repository trên Bitbucket.
2. Chọn **Create pull request** hoặc liên kết tạo PR xuất hiện sau push.
3. Chọn **source branch** vừa push và **destination branch** đúng (ví dụ `main`).
4. Nhập title/description, gắn issue key, mô tả test và rủi ro.
5. Chọn reviewer theo chính sách nhóm.
6. Tạo PR.

Trong PR:
- Reviewer đọc diff, trao đổi và để lại comments.
- Author sửa local bằng Sourcetree/IDE, commit và push tiếp lên **cùng source branch**.
- Bitbucket cập nhật PR với commits mới.
- Kiểm tra build status/Pipelines, approvals, tasks, merge checks và branch restrictions.
- Chỉ merge khi chính sách cho phép.

**Không nhầm:** Sourcetree push branch không tự đồng nghĩa PR được duyệt. Có quyền push vào feature branch không có nghĩa có quyền merge vào branch bảo vệ.

### 11.1. Sau khi PR được merge

Khi PR đã merge:
1. Quay lại Sourcetree.
2. Fetch để cập nhật remote refs.
3. Checkout base branch.
4. Pull để lấy merge commit hoặc trạng thái mới theo chiến lược merge của nhóm.
5. Xóa local feature branch khi không còn cần và đã xác minh merge thành công.
6. Nếu xóa remote branch qua UI, fetch/prune để dọn remote-tracking reference local.

Không xóa branch local trước khi xác nhận commit đã được merge hoặc lưu lại nếu nhóm cần giữ branch để audit.

## 12. Merge conflict: xem, giải quyết và xác minh

### 12.1. Vì sao có conflict?

Conflict xảy ra khi hai nhánh sửa cùng vùng file hoặc Git không thể tự kết hợp thay đổi. Sourcetree hiển thị file conflicted và hỗ trợ mở công cụ giải quyết conflict đã cấu hình.

Ví dụ:

```text
main:
  timeout = 30

feature:
  timeout = 60

Git không thể tự chọn giá trị cuối nếu cả hai nhánh cùng thay đổi dòng đó.
```

### 12.2. Quy trình xử lý

1. Fetch/pull base branch hoặc thực hiện merge/rebase theo workflow nhóm.
2. Sourcetree hiển thị danh sách **conflicted files**.
3. Mở từng file bằng merge tool/editor.
4. Đọc cả hai phiên bản, hiểu ý định của từng thay đổi.
5. Chỉnh file thành nội dung cuối hợp lệ và xóa conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).
6. Lưu file, chạy test/format/lint liên quan.
7. Trong Sourcetree, chọn **Mark Resolved** hoặc stage file đã giải quyết.
8. Hoàn tất merge commit hoặc tiếp tục rebase theo thao tác đang thực hiện.
9. Kiểm tra status và commit graph; push branch khi đã sẵn sàng.

**Không chỉ xóa conflict markers để Git báo sạch.** Cần xác minh logic của cả hai phía được bảo toàn. Nếu không chắc, trao đổi với tác giả thay đổi hoặc reviewer.

### 12.3. Abort khi không an toàn

Nếu không hiểu trạng thái merge/rebase, có thể hủy thao tác theo hướng dẫn Sourcetree/Git, ví dụ `git merge --abort` khi đang merge hoặc `git rebase --abort` khi đang rebase. Trước khi abort, bảo đảm các thay đổi chưa commit cần giữ đã được lưu/commit/stash; đọc status để tránh mất công việc.

## 13. Stash: cất tạm thay đổi chưa commit

Stash hữu ích khi cần chuyển branch nhanh nhưng chưa muốn tạo commit:

- Sourcetree chọn **Stash** để lưu thay đổi working tree/index.
- Đặt message để nhận diện mục đích.
- Nếu cần, chọn cả **untracked files** theo tùy chọn của phiên bản.
- Chuyển branch, thực hiện công việc khác.
- Khi quay lại, chọn stash và **Apply** hoặc **Pop**.

| Hành động | Kết quả |
| --- | --- |
| **Stash** | Lưu thay đổi tạm và làm working tree sạch theo thao tác được chọn |
| **Apply** | Áp stash nhưng giữ bản stash trong danh sách |
| **Pop** | Áp stash và xóa entry nếu áp thành công |
| **Drop** | Xóa stash; thao tác có thể làm mất thay đổi duy nhất còn lại |

**Stash không phải backup lâu dài.** Stash có thể conflict khi áp lên branch khác; kiểm tra diff/status sau khi apply. Nếu công việc quan trọng, tạo commit WIP trên branch riêng hoặc lưu bằng cơ chế an toàn khác.

## 14. Xem lịch sử, tags và so sánh branch

### 14.1. Commit graph và blame/diff

Sourcetree cho phép:
- Xem commit graph để nhận biết branch diverged, merge commit và quan hệ lịch sử.
- Chọn commit để xem message, tác giả, file thay đổi và diff.
- So sánh hai commits/branches để hiểu thay đổi trước PR.
- Tìm commit theo hash/message/author trong phạm vi chức năng của phiên bản.

Khi điều tra regression, tìm commit đầu tiên chứa thay đổi đáng ngờ, so diff và liên kết với PR/issue trên Bitbucket. Commit graph chỉ là dữ liệu Git; nó không tự cho biết pipeline/production đã chạy thành công.

### 14.2. Git tags

Sourcetree có thể tạo/xem tag tại commit được chọn. Annotated tag có message mô tả release, phù hợp cho mốc phát hành. Nếu tạo tag local, cần **push tag** riêng (hoặc chọn tùy chọn push tags trong hộp thoại Push nếu phiên bản có hỗ trợ).

Ví dụ:

```bash
# Tạo annotated tag local tại commit hiện tại:
git tag -a v1.4.0 -m "Release v1.4.0"

# Xem tag trỏ tới commit nào:
git show --no-patch v1.4.0

# Đẩy tag lên Bitbucket khi được phép:
git push origin refs/tags/v1.4.0
```

Không force-update tag đã phát hành nếu chưa có quy trình được duyệt. Tag Git đánh dấu source commit, không tự upload JAR hoặc publish package.

## 15. Git LFS khi repository có file lớn

### 15.1. LFS hoạt động ra sao?

Git LFS thay nội dung file lớn trong Git tree bằng **pointer file**; dữ liệu nhị phân thực được lưu trong LFS storage. Nhờ vậy clone/fetch lịch sử Git nhẹ hơn so với nhúng mọi phiên bản file lớn trực tiếp vào Git objects.

Bitbucket Cloud hỗ trợ Git LFS. Dung lượng và giới hạn sử dụng phụ thuộc plan/storage. Nếu dự án có file thiết kế, media, dataset hoặc binary lớn, hãy đánh giá LFS thay vì commit trực tiếp các bản nhị phân lặp đi lặp lại.

### 15.2. Cài và theo dõi file

Cần Git LFS client trên máy developer:

```bash
git --version
git lfs version
git lfs install

# Theo dõi loại file phù hợp với repository:
git lfs track "*.psd"
git lfs track "*.zip"

# Kiểm tra file .gitattributes:
git lfs track
git status
```

`git lfs track` ghi quy tắc vào `.gitattributes`; file này phải được commit để các thành viên khác nhận biết pattern. Không theo dõi mọi file binary bằng wildcard quá rộng nếu repository có artifact cần nằm ngoài Git/LFS.

### 15.3. Sourcetree và LFS

Sourcetree dùng Git local để làm việc với repository; Git LFS là extension riêng. Trước khi commit/push:
- Cài và chạy `git lfs install`.
- Kiểm tra `.gitattributes` đã được commit.
- Xem file lớn có pointer đúng thay vì nội dung nhị phân nằm thẳng trong Git object.
- Đảm bảo LFS credentials/quyền truy cập hoạt động.
- Nếu cần, dùng terminal tích hợp hoặc terminal hệ thống để chạy `git lfs status`, `git lfs ls-files` và `git lfs pull`.

Một số thao tác LFS có thể cần terminal thay vì nút GUI tùy phiên bản. Không cho rằng clone một archive ZIP từ Bitbucket sẽ chứa đầy đủ LFS payload; tài liệu Atlassian nêu repository archives có thể chỉ gồm pointer file. Clone/fetch bằng Git LFS là luồng phù hợp để lấy nội dung thực.

## 16. Thực hành theo quy trình cộng tác Bitbucket

### 16.1. Bối cảnh

Nhóm có repository lab `nhom-san-pham/api-service-lab`, branch đích `main` và issue `API-142`. Bạn được cấp quyền Read/Write trên repository lab và có thể push feature branch. Không thực hành force push, sửa branch protection hoặc merge thẳng vào branch bảo vệ.

### 16.2. Phần A — Kết nối và clone

1. Cài Sourcetree từ nguồn chính thức và kiểm tra version.
2. Thêm Bitbucket Cloud account bằng API token hoặc SSH key theo chính sách.
3. Mở repository lab trên Bitbucket và chọn **Clone → Clone in Sourcetree**.
4. Chọn thư mục local và bookmark name.
5. Xác nhận clone thành công, remote `origin` và branch hiện tại.

### 16.3. Phần B — Branch, commit và push

1. Fetch để cập nhật remote refs.
2. Checkout `main` và pull theo workflow nhóm.
3. Tạo branch `feature/API-142-sourcetree-lab`.
4. Tạo một thay đổi nhỏ được giao, ví dụ chỉnh README trong repository lab.
5. Xem diff trong Sourcetree; chỉ stage file cần commit.
6. Tạo commit message `API-142 Document Sourcetree workflow`.
7. Push branch lên `origin` và xác minh branch xuất hiện trên Bitbucket.

### 16.4. Phần C — PR và review

1. Mở Bitbucket trên trình duyệt, tạo PR từ branch lab vào `main`.
2. Mô tả thay đổi và test đã chạy.
3. Chọn reviewer theo quy ước lab.
4. Reviewer xem diff, để lại comment nếu cần.
5. Author sửa local, commit và push thêm.
6. Kiểm tra PR cập nhật commit mới và build status.
7. Chỉ merge nếu reviewer/policy cho phép; nếu không, giữ PR mở và ghi nhận trạng thái.

### 16.5. Phần D — Thử Fetch, Pull, Stash và conflict

- **Fetch:** xem remote branch thay đổi nhưng không tự ghi đè file local.
- **Stash:** tạo thay đổi chưa commit, stash, chuyển branch rồi apply lại.
- **Conflict:** nếu có branch lab thứ hai được chuẩn bị, merge hai thay đổi cùng dòng trong một file; giải quyết và chạy test.
- **Pull:** sau khi teammate push một commit mới, fetch và pull theo chiến lược merge/rebase của nhóm.

Không tạo conflict trên branch production; dùng branch lab có thể xóa sau khi kết thúc.

### 16.6. Biên bản kết quả

```text
Repository / workspace: [repo lab]
Sourcetree version / OS: [version, Windows/macOS]
Authentication: [HTTPS API token / SSH]
Clone URL type: [HTTPS / SSH]
Local path: [đường dẫn clone]
Remote: [origin URL đã che thông tin nhạy cảm]
Feature branch: [tên branch]
Commit: [hash + message]
Push: [thành công/thất bại]
PR: [ID/link, source -> destination]
Review/build status: [kết quả]
Stash/conflict: [đã thử và kết quả]
LFS: [không dùng / đã kiểm tra]
Security: [không lộ token/private key]
Kết luận: [workflow đã hoàn tất hay còn bước cần xử lý]
```

## 17. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Repository không xuất hiện trong Remote | Tài khoản chưa thêm, sai workspace hoặc thiếu quyền Read | Kiểm tra account, token scopes, workspace membership và repo access |
| HTTPS clone báo authentication failed | Token sai/hết hạn, sai email, Sourcetree quá cũ | Cập nhật Sourcetree; dùng API token và email Atlassian |
| Token hợp lệ nhưng push bị từ chối | Thiếu `write:repository:bitbucket` hoặc user không có Write | Kiểm tra scopes và repository permissions |
| SSH báo Permission denied (publickey) | Public key chưa đăng ký, private key chưa load, sai key/agent | Kiểm tra SSH keys trong Bitbucket và Pageant/ssh-agent |
| Windows Pageant không nhận key | Sai định dạng key hoặc chưa add key | Dùng PuTTY Key Generator theo docs và nạp private key vào Pageant |
| macOS SSH không tìm thấy key | Agent/keychain chưa nạp key hoặc file permission sai | Kiểm tra `ssh-add -l`, `~/.ssh/config` và keychain |
| Remote URL sai workspace/repo | Copy URL của repo khác hoặc remote cũ | Xem Repository Settings → Remotes và nút Clone của repo |
| SSH URL nhưng lỗi lại báo HTTPS | Git `url.*.insteadOf` đang rewrite remote | Kiểm tra `git config --list --show-scope` và cấu hình rewrite |
| Push rejected: non-fast-forward | Remote có commit mới | Fetch, xem graph, integrate theo workflow rồi push |
| Push bị branch restriction | Branch đích bảo vệ hoặc không đúng pattern | Push feature branch, mở PR; không force push để né policy |
| Có conflict khi Pull/Merge | Hai nhánh sửa cùng vùng | Mở diff, trao đổi ý định, resolve, test và mark resolved |
| File thay đổi mất sau checkout | Working tree chưa commit/stash, thao tác chuyển branch gây xung đột | Xem File Status, commit hoặc stash trước khi checkout |
| Stash apply conflict | Branch hiện tại khác ngữ cảnh stash | Xem conflicted files, resolve/test; giữ stash cho tới khi xác nhận |
| LFS pointer thay vì file thực | Chưa cài/configure Git LFS hoặc LFS pull thất bại | `git lfs install`, kiểm tra attributes/auth và `git lfs pull` |
| LFS push bị lỗi quota/permission | Plan storage hoặc token/repo permission | Kiểm tra LFS usage và quyền, không commit binary lại vào Git |
| Commit hiện tên/email sai | Git config local/global không đúng | Kiểm tra `git config user.name`/`user.email` |
| PR không có build status | Pipeline chưa bật/trigger không khớp hoặc run chưa hoàn tất | Kiểm tra `bitbucket-pipelines.yml` và Pipelines tab |
| Sourcetree thấy branch cũ sau merge | Chưa fetch/prune hoặc chưa checkout/pull base branch | Fetch, cập nhật local base và dọn remote-tracking refs khi phù hợp |

## 18. Nguyên tắc làm việc an toàn

1. **Clone đúng repository:** xác minh workspace, slug và remote URL trước khi sửa.
2. **Dùng branch riêng:** tránh commit/push trực tiếp vào branch bảo vệ.
3. **Fetch trước khi tích hợp:** xem lịch sử remote để hạn chế conflict và non-fast-forward.
4. **Review diff trước commit:** tránh đưa nhầm secret, file build hoặc thay đổi không liên quan.
5. **Commit có ý nghĩa:** một commit tập trung một mục đích, message có issue key theo quy ước.
6. **Không force push tùy tiện:** đặc biệt trên branch dùng chung.
7. **Bảo vệ credential:** token có expiry/scope tối thiểu; private SSH key có passphrase, không chia sẻ.
8. **Để Bitbucket cưỡng chế policy:** branch restrictions, PR approvals, merge checks và build status được áp dụng ở remote; Sourcetree không bỏ qua chúng.
9. **Kiểm tra đúng commit:** PR và build status phải khớp source commit mới nhất.
10. **Xác nhận merge trước khi xóa branch:** tránh mất nhánh còn thay đổi chưa được hợp nhất.
11. **Quản lý LFS đúng cách:** cài client, commit `.gitattributes` và theo dõi storage.
12. **Cập nhật ứng dụng:** cập nhật Sourcetree/Git và thu hồi token/key không còn sử dụng.

## 19. Câu hỏi tự kiểm tra

1. Sourcetree là Git server hay Git client?
2. Git local repository khác Bitbucket remote repository ở điểm nào?
3. Vì sao clone repository private cần cả xác thực và quyền Read?
4. API token cho Sourcetree cần scope nào để clone/pull và push?
5. Phiên bản Sourcetree tối thiểu nào được Atlassian ghi nhận hỗ trợ API token trên Windows/macOS?
6. Private SSH key có được upload lên Bitbucket không?
7. Fetch khác Pull như thế nào?
8. Vì sao commit local chưa có nghĩa đồng đội đã thấy thay đổi?
9. Push branch có tự tạo PR và merge không?
10. Khi push bị non-fast-forward, tại sao nên fetch và xem graph trước?
11. Stash khác commit như thế nào? Vì sao stash không phải backup?
12. Khi resolve conflict, chỉ xóa conflict markers đã đủ chưa?
13. Branch restrictions và merge checks được áp dụng ở đâu?
14. Sourcetree có thể thay thế Bitbucket PR review không?
15. Git LFS lưu nội dung file lớn như thế nào?
16. Vì sao archive tải từ Bitbucket có thể không chứa LFS payload?
17. Nếu SSH URL bị rewrite thành HTTPS, cần kiểm tra cấu hình Git nào?
18. Sau khi PR merge, cần thao tác gì để local base branch cập nhật?

## 20. Checklist hoàn thành

- [ ] Tôi giải thích được Sourcetree là Git GUI và Bitbucket Cloud là remote collaboration platform.
- [ ] Tôi cài Sourcetree đúng phiên bản và cấu hình tên/email commit.
- [ ] Tôi kết nối Bitbucket bằng API token hoặc SSH theo policy.
- [ ] Tôi hiểu token scopes, expiry và không lưu credential trong URL/log/Git.
- [ ] Tôi biết clone bằng **Clone in Sourcetree** và xác minh local path/remote.
- [ ] Tôi tạo và checkout feature branch từ base branch cập nhật.
- [ ] Tôi xem diff, stage đúng file/hunk và tạo commit message rõ.
- [ ] Tôi phân biệt Fetch/Pull/Push và biết khi nào tích hợp remote changes.
- [ ] Tôi push branch và xác minh commit trên Bitbucket.
- [ ] Tôi tạo PR, làm review, xử lý comments và kiểm tra build status.
- [ ] Tôi xử lý merge conflict có kiểm tra logic và chạy test.
- [ ] Tôi dùng stash có chủ đích và biết rủi ro khi Apply/Pop/Drop.
- [ ] Tôi hiểu tag, commit graph và Git LFS ở mức cần thiết.
- [ ] Tôi không force push branch dùng chung hoặc tìm cách né branch restrictions.
- [ ] Tôi biết Bitbucket merge checks và PR approvals được quản lý ở remote.
- [ ] Tôi hoàn thành bài thực hành trên repository lab và không để lộ credential.

**Kết luận:** Sourcetree giúp developer thao tác Git trực quan trên máy cá nhân; Bitbucket Cloud cung cấp repository từ xa, quyền truy cập, PR, code review, merge checks và Pipelines. Workflow hiệu quả là **clone đúng repo → tạo branch riêng → xem diff/stage/commit → fetch/pull khi cần → push → tạo PR trên Bitbucket → review/build checks → merge theo policy**. Dùng đúng xác thực, bảo vệ SSH private key/API token và tôn trọng branch restrictions giúp GUI client trở thành một phần an toàn của quy trình cộng tác nhóm.

## Tài liệu tham khảo chính thức

- [Sourcetree — Atlassian](https://www.sourcetreeapp.com/)
- [Clone a Git repository — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Clone a repository into Sourcetree — Atlassian Support](https://support.atlassian.com/sourcetree/kb/clone-a-repository-into-sourcetree/)
- [Add an API token to Sourcetree or another application — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/add-an-api-token-to-sourcetree-or-another-application/)
- [Set up SSH with Sourcetree — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-ssh-with-sourcetree/)
- [Configure SSH and two-step verification — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Change the remote URL to your repository — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
- [Create and push a branch — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Create a pull request for review — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Review code in a pull request — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Use Git LFS with Bitbucket — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Current limitations for Git LFS with Bitbucket — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/)
- [Troubleshooting Bitbucket Git issues — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-git-issues/)
