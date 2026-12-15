# Áp dụng yêu cầu commit có chữ ký theo tính năng được cấp

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, một commit Git chứa thông tin tác giả, người ghi commit, thời điểm, nội dung thay đổi và quan hệ với những commit trước. Tuy nhiên, các trường tên/email có thể được cấu hình trên máy bất kỳ; **chỉ nhìn tên tác giả không đủ chứng minh ai đã tạo và phê duyệt thay đổi**. Chữ ký số giúp liên kết nội dung commit với một khóa ký được xác minh và làm cho việc chỉnh sửa commit sau khi ký bị phát hiện.

Bài thuộc chương **Bảo mật** của module `COLLABORATION_BITBUCKET`, nơi nhóm tổ chức workspace/repository Git, phân quyền branch, pull request (PR), code review, merge checks và Bitbucket Pipelines. Trọng tâm là **ký commit bằng GPG hoặc SSH**, đọc trạng thái **Verified** và **bật yêu cầu bắt buộc có chữ ký tại phạm vi được gói Bitbucket Cloud cấp quyền**.

Kết thúc bài, người học có thể:

- Phân biệt `author`, `committer`, chữ ký commit, nhãn `Verified` và xác thực khi `git push`.
- Hiểu chữ ký **GPG/OpenPGP** và **SSH** hoạt động ở cấp đối tượng Git, khác `Signed-off-by`.
- Cấu hình ký commit bằng GPG hoặc SSH trên máy phát triển và kiểm tra chữ ký cả local/Bitbucket.
- Xác định tính năng **Require signed commits** có được cấp hay không; biết quyền **repository admin**, **project admin** hoặc **workspace admin** cần thiết.
- Cấu hình yêu cầu chữ ký ở **repository**, **project** hoặc **workspace** trên Bitbucket Cloud Premium khi môi trường đã hỗ trợ.
- Hiểu **enforcement tại `git push`**: commit không có chữ ký hoặc chữ ký không xác minh được sẽ bị từ chối; commit lịch sử không tự bị viết lại.
- Bật **signed system commits** cho commit do Bitbucket tạo để hỗ trợ quy trình merge và chỉnh sửa qua giao diện.
- Tích hợp chính sách với PR, branch restrictions, CI/CD, developer onboarding và kiểm soát bot.
- Chẩn đoán lỗi key/email, thiếu public key, GPG agent, SSH signer, merge strategy và repository được thừa kế policy.
- Thử nghiệm an toàn trên repository lab trước khi triển khai cho nhiều nhóm.

> **Phạm vi và thời điểm:** Bitbucket **Cloud** đến tháng 12/2026. Theo tài liệu Atlassian, việc **bắt buộc chữ ký hợp lệ** ở cấp repository/project/workspace là tính năng **Premium**. Atlassian công bố mở rộng phạm vi project/workspace và ký system commits trong tháng 11/2026; khả năng hiển thị UI còn tùy gói, quyền và tiến độ triển khai tính năng. Không nhầm với Bitbucket Data Center hoặc GitHub branch protection. Nếu tùy chọn chưa xuất hiện trong tenant của bạn, **không giả định có thể bắt buộc bằng một checkbox khác**.

## 2. Chữ ký commit giải quyết vấn đề gì?

### 2.1. Tên/email của commit không phải bằng chứng mật mã

Một commit có metadata:

```text
commit <SHA>
Author: Nguyen A <nguyen.a@example.com>
Commit: Nguyen A <nguyen.a@example.com>
Message: API-142 Validate access token
```

Git cho phép người dùng đặt `user.name` và `user.email`. Vì vậy một người có thể tạo commit ghi tên/email của người khác nếu không có biện pháp xác minh bổ sung. Git SHA xác định **nội dung đối tượng**, nhưng tự nó không chứng minh ai đang giữ khóa cá nhân hay ai đã phê duyệt commit.

**Signed commit** bổ sung chữ ký số cho nội dung Git commit. Khi xác minh, hệ thống kiểm tra dữ liệu commit không bị chỉnh sửa sau khi ký và khóa ký có được tin cậy/liên kết với danh tính tương ứng hay không.

```text
Developer
  |  private signing key (KHÔNG rời khỏi máy)
  v
Git commit --sign
  |  nội dung commit + signature
  v
git push --------------------> Bitbucket Cloud
                                  |
                       Xác minh chữ ký + public key
                                  |
                        +---------+---------+
                        |                   |
                   Verified             Unverified /
                        |               No Signature
                        v                   |
                   Push được           Nếu có policy
                   nếu đủ quyền        bắt buộc: từ chối push
```

**Ký commit không thay thế** việc kiểm thử, code review, xác minh dependencies, quét secrets, MFA, quản lý branch hoặc quyền push. Một commit do người có khóa hợp lệ ký vẫn có thể chứa mã lỗi hoặc độc hại; chữ ký chứng minh **mối liên hệ với khóa**, không phải **chất lượng/thẩm quyền phê duyệt nội dung**.

### 2.2. Các khái niệm dễ nhầm

| Khái niệm | Chức năng | Không đồng nghĩa |
| --- | --- | --- |
| `Author` | Người được ghi nhận tạo thay đổi | Không tự là người giữ khóa ký |
| `Committer` | Người tạo đối tượng commit cụ thể, có thể khác author | Không tự chứng minh danh tính |
| **GPG/SSH signature** | Chữ ký mật mã trên commit | Không phải đăng nhập Bitbucket |
| **Verified** | Bitbucket nhận diện chữ ký hợp lệ gắn với danh tính được chấp nhận | Không phải approval cho PR |
| **Unverified** | Có chữ ký nhưng Bitbucket không thể xác minh/ánh xạ như kỳ vọng | Không phải “không có chữ ký” |
| **No Signature** | Commit không có chữ ký được nhận diện | Không phải lỗi kết nối Git |
| `git commit -S` | **Ký bằng khóa GPG/SSH** theo cấu hình Git | Khác `git commit -s` |
| `git commit -s` | Thêm dòng `Signed-off-by: ...` trong message | **Không phải chữ ký mật mã** |
| SSH key dùng cho `git push` | Xác thực kết nối SSH với Bitbucket | Không tự ký nội dung commit |
| Git tag có chữ ký | Xác nhận tag release | Không tự ký tất cả commit bên dưới tag |

### 2.3. Vì sao cần trạng thái **Verified**, không chỉ “có chữ ký”?

Một commit có thể chứa một chữ ký nhưng vẫn **Unverified** trên Bitbucket nếu:

- Khóa public dùng để ký chưa được gắn vào tài khoản Bitbucket.
- Email trong commit/key không khớp định danh mà Bitbucket nhận diện.
- Khóa đã bị xóa, thu hồi, hết hiệu lực hoặc loại khóa không được hỗ trợ.
- Có lỗi xác minh định dạng chữ ký/thuật toán hoặc môi trường Git.

Vì vậy chính sách “mọi commit phải có chữ ký” phải nhắm tới **chữ ký đã được Bitbucket xác minh**, không chỉ sự tồn tại của trường `gpgsig`.

## 3. Ba chế độ vận hành: tự nguyện, bắt buộc, và commit do Bitbucket ký

Đây là ba chức năng khác nhau, có thể phối hợp:

| Cơ chế | Ai bật? | Phạm vi | Ý nghĩa |
| --- | --- | --- | --- |
| **Developer tự ký commit** | Người phát triển cấu hình Git/GPG/SSH | Commit do cá nhân tạo | Có thể thấy `Verified` sau khi public key được Bitbucket tin cậy; không cần tổ chức bật enforcement mới tạo chữ ký |
| **Require verified signatures** | Admin đủ quyền; **Premium** | Repository, project hoặc workspace theo tính năng được cấp | Bitbucket từ chối `git push` chứa commit mới không được xác minh |
| **Automatically sign commits made through Bitbucket** | Workspace admin, nếu tùy chọn đang có | Commit do chính Bitbucket tạo | Bitbucket dùng **system GPG signing key** ký các commit qua web/API/merge; **không** tự ký commit được developer đẩy từ CLI |

Một số đội nhầm rằng bật **signed system commits** sẽ ký hộ mọi commit từ máy developer. Không đúng: commit từ CLI vẫn phải được cá nhân/bot ký bằng khóa phù hợp trước khi push. Ngược lại, chỉ bật **Require signed commits** mà không chuẩn bị cho các commit merge/web-edit do Bitbucket tạo có thể làm quy trình cộng tác bị vướng.

### 3.1. Mô hình phạm vi chính sách trong tổ chức

```text
Workspace: nhom-san-pham
  |
  +-- Project: DICH-VU-CORE
  |      +-- Repository: api-service
  |      +-- Repository: auth-service
  |
  +-- Project: FRONTEND
         +-- Repository: web-app
```

- **Repository level:** áp yêu cầu cho một repository.
- **Project level:** áp cho các repository thuộc project.
- **Workspace level:** áp cho toàn bộ repository trong workspace.
- **Premium:** hỗ trợ enforcement ở các cấp nói trên nếu tính năng đã triển khai cho tenant.

Atlassian thông báo **chính sách ở cấp cao được thừa kế** xuống project/repository và **không thể bị vô hiệu hóa ở cấp thấp** để bỏ qua yêu cầu. Vì vậy phải kiểm tra cấp workspace/project trước khi kết luận vì sao một repository không thể push commit không ký.

**Tác động vận hành:** Càng rộng phạm vi, càng nhiều developer, bot, mirror, tool Git, IDE và quy trình merge có thể bị ảnh hưởng. Khuyến nghị thử một repository lab trước rồi mở rộng có kiểm soát.

## 4. Điều kiện trước khi bật yêu cầu bắt buộc

### 4.1. Kiểm tra plan, vai trò và UI

Trước khi thao tác, xác minh:

1. Workspace đang ở **Bitbucket Cloud Premium** nếu muốn dùng enforcement chính thức.
2. Người đổi chính sách có quyền tương ứng: **repository admin**, **project admin** hoặc **workspace admin**.
3. Các mục **Signed commits** thực sự có trong **Repository details → Advanced**, **Project details** hoặc **Workspace settings**.
4. Team đã có hướng dẫn ký Git trên Windows/macOS/Linux; Git và GPG/SSH đang hoạt động.
5. Public signing keys đã được đăng ký vào tài khoản Bitbucket tương ứng.
6. Email trong Git commit phù hợp với email tài khoản/khóa và quy định bảo mật nội bộ.
7. Tác vụ tự động có tạo commit hay không: dependency update bot, release bot, formatter, CI job hoặc mirror.
8. Merge strategy của repository có tương thích với signed system commits/enforcement hay không.
9. Có người trực xử lý push lỗi, có repository lab thử nghiệm và có kế hoạch rollback **cấu hình**, không yêu cầu rewrite hàng loạt lịch sử.

**Không thao tác bật enforcement trên production trước khi onboarding key.** Nếu không, mọi push chứa commit mới không được xác minh có thể bị từ chối, làm ngừng sửa lỗi khẩn cấp.

### 4.2. Bảng ra quyết định theo khả năng gói

| Tình trạng workspace | Có thể thực hiện | Không nên khẳng định |
| --- | --- | --- |
| Free/Standard hoặc chưa có enforcement UI | Developer **vẫn có thể tự ký GPG/SSH**, review trạng thái, dùng CI/policy bổ sung phù hợp | Không nói Git push đã bị chặn bằng tính năng Premium |
| Premium, chỉ quản trị một repository | Cấu hình yêu cầu tại repository nếu được hiển thị | Không giả định một repo rule tự áp cho mọi repo |
| Premium, project admin | Đặt yêu cầu ở project cho repository thuộc project | Không giả định có thể gỡ rule ở repo con |
| Premium, workspace admin | Bật yêu cầu theo workspace; quản lý system signing | Không coi bật system signing là đủ để chặn unsigned push |
| Tính năng chưa hiện dù đúng plan | Kiểm tra rollout, quyền và tài liệu tenant, làm việc với Atlassian Support | Không tự suy ra tên checkbox hoặc sửa API không được công bố |

**Điểm quan trọng:** Merge checks về approvals/builds và **signed-commit push enforcement** là hai cơ chế riêng. Không thay một tính năng bằng tính năng kia rồi tuyên bố tương đương về phạm vi bảo vệ.

## 5. Cách 1 — ký commit bằng GPG/OpenPGP

GPG là công cụ quản lý cặp khóa công khai/bí mật để Git ký commit. Với Bitbucket Cloud, người dùng đăng **public GPG key** vào tài khoản cá nhân; **private key và passphrase chỉ giữ trên máy hoặc trong môi trường ký được bảo vệ**.

### 5.1. Kiểm tra Git và GPG

```bash
git --version
gpg --version
git config --get user.name
git config --get user.email
gpg --list-secret-keys --keyid-format LONG
```

Nếu máy chưa có GPG, cài qua nguồn uy tín: GnuPG, Gpg4win (Windows), GPG Suite/Homebrew (macOS) hoặc package manager Linux phù hợp. Không chia sẻ private key qua file chat hoặc commit trong repo.

### 5.2. Tạo khóa GPG cá nhân

```bash
# Chỉ thực hiện trên máy phát triển cá nhân hoặc môi trường test được duyệt:
gpg --full-generate-key

# Xem danh sách khóa và fingerprint:
gpg --list-secret-keys --keyid-format LONG

# Xuất CHỈ public key (thay bằng fingerprint thật):
gpg --armor --export YOUR_GPG_FINGERPRINT
```

Khi tạo khóa, dùng email phù hợp với tài khoản Bitbucket và thiết lập passphrase mạnh. Public key ở dạng ASCII armor bắt đầu bằng `BEGIN PGP PUBLIC KEY BLOCK` và kết thúc bằng `END PGP PUBLIC KEY BLOCK`. **Không dùng `--export-secret-keys`** để thêm khóa lên Bitbucket: lệnh đó xuất vật liệu bí mật.

### 5.3. Đăng public GPG key trên Bitbucket

1. Đăng nhập Bitbucket Cloud bằng tài khoản cá nhân.
2. Mở **Settings → Personal Bitbucket settings → Security → GPG keys**.
3. Chọn **Add key**.
4. Đặt nhãn để phân biệt máy/khóa khi UI hỗ trợ.
5. Dán **public key** đã export.
6. Lưu và kiểm tra fingerprint hoặc thông tin khóa hiển thị.

Khi xoay khóa hoặc hủy một laptop, hãy gỡ khóa cũ theo quy trình của tổ chức. Không dùng chung **một private signing key cho cả nhóm developer**, vì điều đó phá khả năng truy vết cá nhân.

### 5.4. Cấu hình Git ký bằng GPG

Ví dụ chỉ cấu hình **trong repository lab** thay vì thay đổi mọi repository trên máy:

```bash
# Đứng trong clone lab, không áp dụng toàn máy:
git config --local user.name "Nguyen Van A"
git config --local user.email "nguyen.a@example.com"
git config --local gpg.format openpgp
git config --local user.signingkey YOUR_GPG_FINGERPRINT

# Tự động ký các commit MỚI trong repository:
git config --local commit.gpgsign true

# Kiểm tra:
git config --local --get user.signingkey
git config --local --get commit.gpgsign
```

Nếu muốn sử dụng ở mọi repository của user, có thể đổi `--local` thành `--global` **sau khi** đã thử thành công và biết chính sách tài khoản. Với các hệ thống CI/automation, không bật `--global` trên host dùng chung nếu sẽ làm script khác bất ngờ cần GPG passphrase.

### 5.5. Tạo và xác minh commit ký GPG

```bash
# Chỉ trên branch lab, sau khi đã stage thay đổi được phép:
git add README.md

# -S là ký mật mã; khi commit.gpgsign=true có thể không cần -S,
# nhưng đưa -S vào lệnh giúp rõ mục đích.
git commit -S -m "SEC-142 Demonstrate GPG-signed commit"

# Kiểm tra local:
git log -1 --show-signature
git verify-commit HEAD
git cat-file -p HEAD
```

`git verify-commit HEAD` dùng public key/trust của môi trường Git/GPG local. Nó không đảm bảo Bitbucket cũng gắn `Verified` nếu **email hoặc public key chưa được đăng ký đúng**. `git cat-file -p HEAD` có thể hiển thị trường `gpgsig` của commit, nhưng việc thấy trường này cũng chưa chứng minh signature hợp lệ.

### 5.6. Khi GPG báo lỗi pinentry hoặc không có TTY

Trên Unix/macOS, một số môi trường cần:

```bash
export GPG_TTY="$(tty)"
gpg --list-secret-keys
```

Nếu vẫn lỗi, kiểm tra `gpg-agent`, pinentry, khóa có khả năng signing, `gpg.program` và biến môi trường của shell/IDE. Không vô hiệu hóa passphrase, không gửi private key vào CI logs để “sửa nhanh”. Trên Windows, xem cấu hình Gpg4win và terminal phù hợp.

## 6. Cách 2 — ký commit bằng SSH key

Từ **Git 2.34**, Git hỗ trợ ký commit bằng SSH. Bitbucket Cloud chấp nhận chữ ký SSH đối với commit được đẩy từ CLI theo tài liệu Atlassian hiện hành. Khóa SSH dùng để xác thực Git remote **có thể** dùng ký commit, nhưng đó là hai hành động khác nhau.

### 6.1. Chuẩn bị SSH signing key

Nếu đã có khóa SSH cá nhân được quản lý an toàn, có thể cân nhắc dùng khóa đó. Tuy nhiên **tách riêng SSH signing key và SSH authentication key** thường giúp quản lý thu hồi, phân quyền và audit rõ ràng hơn.

Ví dụ tạo khóa riêng cho ký commit, chỉ trên máy người dùng:

```bash
ssh-keygen -t ed25519 -C "nguyen.a@example.com" -f ~/.ssh/id_ed25519_git_signing

# Public key được dùng để đăng lên Bitbucket:
cat ~/.ssh/id_ed25519_git_signing.pub

# Kiểm tra Git hỗ trợ SSH signing:
git --version
```

Giữ an toàn file private `~/.ssh/id_ed25519_git_signing` và passphrase; chỉ đăng file `.pub`. Theo giao diện tài khoản Bitbucket, thêm public SSH key vào mục **SSH keys** hoặc phần **SSH signing keys** nếu phiên bản giao diện phân biệt. Kiểm tra tài liệu người dùng của tenant trước khi chọn vị trí. Không thêm khóa riêng tư vào `.ssh` của repository.

### 6.2. Cấu hình ký SSH trong repository

```bash
# Đứng trong clone repository lab:
git config --local user.name "Nguyen Van A"
git config --local user.email "nguyen.a@example.com"

git config --local gpg.format ssh
git config --local user.signingkey ~/.ssh/id_ed25519_git_signing.pub
git config --local commit.gpgsign true

# Xác minh config:
git config --local --get gpg.format
git config --local --get user.signingkey
```

Sourcetree hoặc IDE có thể gọi Git theo các tùy chọn khác nhau; nếu công cụ GUI chưa hỗ trợ đầy đủ SSH signing, thử bằng **Git CLI** trước. Tài liệu Bitbucket Cloud ghi giới hạn xác minh chữ ký SSH/GPG của commit đẩy qua CLI; **không mặc định mọi commit được tạo qua web UI sẽ sử dụng khóa cá nhân đó**.

### 6.3. Tạo `allowed_signers` để Git xác minh SSH local

Với SSH signatures, Git cần một file liệt kê các public key và danh tính được phép dùng để xác minh local. Ví dụ sử dụng email giả định của **chính người học**:

```bash
mkdir -p ~/.ssh

# Nội dung mỗi dòng: email SPACE ssh-ed25519...comment
printf 'nguyen.a@example.com %s\n' \
  "$(cat ~/.ssh/id_ed25519_git_signing.pub)" \
  > ~/.ssh/allowed_signers

git config --local gpg.ssh.allowedSignersFile ~/.ssh/allowed_signers
```

`allowed_signers` dùng cho **xác minh Git trên máy local**; nó **không thay thế** việc đăng public key lên Bitbucket. File này có thể được quản lý tập trung theo chính sách tổ chức, nhưng phải giới hạn quyền chỉnh sửa để tránh tin một khóa giả do kẻ tấn công đưa vào.

### 6.4. Ký và kiểm tra commit SSH

```bash
# Trên branch lab, sau khi đã stage một thay đổi được phép:
git commit -S -m "SEC-143 Demonstrate SSH-signed commit"

git log -1 --show-signature
git verify-commit HEAD

# Chỉ khi được phép mới đẩy lên repository lab:
git push origin feature/signed-commit-lab
```

Nếu CLI không mở được SSH agent hoặc private key tương ứng, cần nạp khóa qua `ssh-agent`, kiểm tra file permissions và passphrase. Không dùng lệnh thêm **public key** làm private key cho ssh-agent. Với macOS/Windows, cơ chế quản lý keychain và agent có thể khác Linux.

## 7. So sánh GPG và SSH signing khi chọn cho nhóm

| Tiêu chí | GPG/OpenPGP | SSH signing |
| --- | --- | --- |
| Công cụ | GnuPG + Git | SSH key/agent + Git 2.34+ |
| Loại khóa | Public/private GPG | Public/private SSH |
| Cấu hình Git | `gpg.format openpgp`, `user.signingkey fingerprint` | `gpg.format ssh`, `user.signingkey public-key-path` |
| Ký một commit | `git commit -S` | `git commit -S` |
| Tự ký các commit mới | `commit.gpgsign true` | `commit.gpgsign true` |
| Kiểm tra local | `git log --show-signature`, `git verify-commit` | Các lệnh tương tự; có thể cần `allowedSignersFile` |
| Đăng khóa trên Bitbucket | **Public GPG key** | **Public SSH key** |
| Ưu điểm thường thấy | Phù hợp hệ thống đã dùng GPG/signing key chính thức | Tận dụng công cụ SSH quen thuộc, dễ tích hợp Git mới |
| Rủi ro vận hành | Pinentry, key expiry, email UID mismatch | Key/agent mismatch, Git version, allowed signers |
| Có thay quyền push/merge? | **Không** | **Không** |

**Không lựa chọn chỉ theo cảm tính:** Kiểm tra doanh nghiệp có PKI/key lifecycle, người dùng chủ yếu dùng OS/IDE nào, Git version, bot integration và mức hỗ trợ Bitbucket đã được cấp. Một repository có thể nhận commit được xác minh bằng GPG **hoặc** SSH; chính sách yêu cầu chữ ký là chính sách về **trạng thái Verified**, không nhất thiết bắt mọi người dùng cùng một tool.

## 8. Kiểm tra trạng thái Signed/Verified trên Bitbucket Cloud

### 8.1. Xem trong commit view

Sau khi push một signed commit tới repository được phép:

1. Mở repository Bitbucket Cloud.
2. Chọn **Commits**, mở commit vừa đẩy bằng SHA/branch.
3. Tìm trạng thái liên quan đến chữ ký trong commit details.
4. Xác nhận nhãn **Verified** cùng thông tin khóa/identity mà giao diện hiển thị.
5. So sánh commit SHA với `git rev-parse HEAD` ở local.
6. Nếu thấy **Unverified** hoặc **No Signature**, chẩn đoán nguyên nhân trước khi bật enforcement rộng.

| Trạng thái | Diễn giải | Hành động |
| --- | --- | --- |
| **Verified** | Bitbucket đã xác minh chữ ký và liên kết nhận diện phù hợp | Tiếp tục các bước PR/CI theo policy |
| **Unverified** | Có chữ ký nhưng không xác minh được hoặc khóa/email không khớp | Kiểm tra public key, email, key expiry/revocation, định dạng |
| **No Signature** | Không phát hiện chữ ký commit mà Bitbucket hỗ trợ | Ký commit **mới** đúng cách; xem nguồn tạo commit |

**Giới hạn hiện hành:** Atlassian mô tả chỉ commit được push bằng CLI có thể được xác minh bằng chữ ký **cá nhân** GPG/SSH trong chức năng tương ứng. Các commit do **Bitbucket tự tạo** có cơ chế ký **system-signed commits riêng** nếu workspace đã bật; không coi web edit hoặc merge qua giao diện mặc định có chữ ký cá nhân.

### 8.2. Kiểm tra tại local bằng Git

```bash
git log -5 --pretty=fuller --show-signature
git log -1 --format='%H%n%an <%ae>%n%cn <%ce>%n%B'
git verify-commit HEAD
git config --show-origin --get commit.gpgsign
git config --show-origin --get user.signingkey
```

Đọc `gpg.format` trước khi so output xác minh:

```bash
git config --show-origin --get gpg.format
```

**Local verification và Bitbucket verification có thể khác** nếu tập khóa đáng tin của local, `allowed_signers`, email hoặc public key đăng trong Bitbucket không đồng bộ. Khi cần kiểm tra policy bắt buộc, hãy xem **Bitbucket status** và kết quả push thực tế.

## 9. Bật yêu cầu ở cấp repository (Premium)

Phạm vi repository phù hợp để thí điểm hoặc bảo vệ một repo đặc biệt nhạy cảm. Điều kiện: workspace đang có Premium, người thao tác là **repository administrator**, và đã chuẩn bị ký commit cho developer/bot.

### 9.1. Các bước cấu hình UI

1. Mở repository Bitbucket Cloud trong workspace đúng.
2. Chọn **More actions (…) → Settings** ở thanh bên.
3. Chọn **General → Repository details**.
4. Mở **Advanced** bên dưới thông tin repository.
5. Ở phần **Signed commits**, bật **Require all commits to have a verified signature**.
6. Lưu thay đổi nếu giao diện yêu cầu và xác nhận checkbox vẫn đang bật.
7. Kiểm tra bằng hai push trên **branch lab**: một commit đã Verified và một commit unsigned; chỉ làm trên repository lab có sự chấp thuận.

Nếu checkbox không hiển thị, kiểm tra **gói Premium, quyền Admin và tiến độ cấp tính năng**. Không tự khẳng định “đã bật” chỉ vì có trang Branch restrictions.

### 9.2. Hành vi bắt buộc ở repository

Khi bật:

- **Mọi commit mới được đẩy vào repository** phải mang chữ ký được Bitbucket chấp nhận; unsigned/invalid signature khiến `git push` bị từ chối.
- **Commit lịch sử** đã nằm trên remote **không tự bị sửa** hoặc bị xóa do bật policy.
- Policy tác động **lúc nhận push**, không đơn thuần lúc người dùng bấm **Merge** trên PR.
- Trạng thái Verified còn phụ thuộc khóa public và email liên kết; có chữ ký local nhưng Bitbucket chưa nhận ra vẫn bị từ chối.
- Không xem đây là “cấm người khác commit”: họ vẫn có thể tạo commit local không ký, nhưng sẽ **không push thành công** vào nơi có enforcement.

Một push có thể đưa lên **nhiều commit** qua một branch đã đi xa, chẳng hạn C1, C2, C3. Nếu C2 không được xác minh, toàn bộ push cập nhật đó có thể bị từ chối; không đủ nếu chỉ ký **commit cuối** C3.

## 10. Bật yêu cầu ở cấp project hoặc workspace (Premium)

### 10.1. Project: áp dụng cho các repository cùng dự án

Điều kiện: **Premium** và quyền **project admin**.

1. Mở Bitbucket project đích.
2. Ở phần tên project, chọn **More actions (…) → Settings**.
3. Chọn **General → Project details**.
4. Tại **Signed commits**, bật **Require verified signature on all commits pushed from outside Bitbucket**.
5. Chọn **Save project**.
6. Kiểm tra một repository lab nằm trong project, thử signed/unsigned push có kiểm soát.
7. Thông báo cho tất cả repository owners của project, cập nhật runbooks/bots.

Điểm khác với repository: không cần bật từng repository nếu policy project đã có hiệu lực. Người không thấy checkbox ở repository **không có nghĩa repository được miễn yêu cầu**.

### 10.2. Workspace: áp dụng nhất quán trên toàn workspace

Điều kiện: **Premium** và quyền **workspace admin**.

1. Mở biểu tượng **Settings cog → Workspace settings**.
2. Trong phần **Signed commits**, bật **Require verified signature on all commits pushed from outside Bitbucket**.
3. Chọn **Update workspace**.
4. Xác minh policy có hiệu lực ở các project/repository thuộc workspace.
5. Kiểm tra bot/mirror/CLI integrations trước khi áp dụng rộng; duy trì đường hỗ trợ developer đã mất key.
6. Lưu bản ghi thay đổi, người thực hiện và kế hoạch rollback cấu hình.

Atlassian mô tả enforcement cấp cao được **thừa kế** xuống cấp thấp, **không thể vô hiệu hóa ở một repository con** để vượt policy. Vì vậy yêu cầu rollback phải do admin cấp đã bật policy xử lý, không phải từng developer tự gỡ trong repo settings.

### 10.3. Ma trận phạm vi và quyền

| Cấp | Người bật | Đối tượng chịu ảnh hưởng | Tên tùy chọn chính |
| --- | --- | --- | --- |
| Repository | Repository admin, **Premium** | Một repo | `Require all commits to have a verified signature` |
| Project | Project admin, **Premium** | Các repo thuộc project | `Require verified signature on all commits pushed from outside Bitbucket` |
| Workspace | Workspace admin, **Premium** | Repo trong workspace | `Require verified signature on all commits pushed from outside Bitbucket` |

**Chú ý:** Đây là chính sách **push** và tính năng Premium được Atlassian giới thiệu/mở rộng trong 2026. Nếu UI/plan không cấp, không nên chỉ định người học tự tìm một checkbox không tồn tại. Cần kiểm tra tenant thực tế rồi áp dụng phương án ký tự nguyện, kiểm tra qua PR/CI hoặc tham khảo Atlassian Support.

## 11. Signed system commits: cho các commit do Bitbucket tạo

### 11.1. Vì sao cần?

Ngay cả khi developer luôn ký commit CLI, Bitbucket Cloud còn có thể tạo commit theo các quy trình:

- Hợp nhất PR tạo merge commit.
- Chỉnh sửa file trực tiếp trên web.
- Chấp nhận code suggestions trong comment.
- Những hành động qua Bitbucket UI/API được hỗ trợ có phát sinh commit.

Các commit đó **không được ký bằng private key cá nhân của developer**. Để hỗ trợ chuỗi lịch sử có chữ ký, Bitbucket cung cấp **Automatically sign commits made through Bitbucket**: hệ thống ký bằng **system public GPG identity** trong khi author metadata vẫn phản ánh người thực hiện hành động.

### 11.2. Bật ký tự động ở workspace

1. Đăng nhập bằng tài khoản có quyền **workspace admin**.
2. Vào **Settings cog → Workspace settings**.
3. Trong **Signed commits**, bật **Automatically sign commits made through Bitbucket**.
4. Chọn **Update workspace**.
5. Trên repository **lab**, tạo hành động hợp lệ qua UI/merge để kiểm tra commit mới mang chữ ký hệ thống.
6. Ghi rõ trong runbook: **system-signed ≠ personally signed**. Bitbucket system key xác nhận commit được tạo qua hệ thống, không tự nhận developer đã ký bằng khóa cá nhân.

Tài liệu Atlassian nêu chức năng system signing **mặc định tắt** và **độc lập** với tùy chọn yêu cầu chữ ký cho commit đẩy từ ngoài Bitbucket. Việc các tùy chọn này hiển thị hoặc có gói riêng cần được xác nhận trên workspace tại thời điểm áp dụng.

### 11.3. Kiểm chứng system public GPG key

Atlassian công bố endpoint public key của workspace:

```text
https://api.bitbucket.org/2.0/workspaces/{workspace}/settings/gpg/public-key/
```

Admin hoặc người có quyền phù hợp có thể tải **public key** từ nguồn chính thức để xác minh local các commit do Bitbucket ký. **Public key không phải secret**; không nhầm với private key của hệ thống.

### 11.4. Hạn chế merge strategy rất dễ bỏ sót

Theo tài liệu Signed system commits, khi cùng bật:

- **Automatically sign commits made through Bitbucket**, và
- **Require verified signature on all commits pushed from outside Bitbucket**

thì các chiến lược **`Rebase Fast-Forward`** và **`Rebase merge`** **không được hỗ trợ**.

Trước khi bật toàn workspace, cần kiểm tra **Repository settings → Pull request/merge settings** và thống nhất chiến lược merge thay thế phù hợp, không thay đổi âm thầm cách nhóm quản lý lịch sử. Với squash/rebase/merge commit, luôn xác minh commit thực được tạo ở đích có chữ ký và không làm lẫn lộn tác giả với hệ thống ký.

## 12. Ảnh hưởng khi push, tạo PR, merge và phát hành

### 12.1. Enforce tại push chứ không chỉ cuối PR

Giả sử feature branch có lịch sử:

```text
main:     A---B
               \
feature:        C1(signed)---C2(unsigned)---C3(signed)
```

Khi policy yêu cầu Verified đang áp dụng ở repo/project/workspace, push feature branch có C2 unsigned sẽ **bị từ chối**; không có tác dụng chỉ ký C3.

**Không thể “đánh dấu C2 là signed” mà không thay đổi Git object:** chữ ký là một phần dữ liệu commit, muốn ký một commit chưa ký phải tạo **commit object mới**, dẫn đến SHA khác và có thể thay đổi SHA của các descendants. Nếu branch đã được chia sẻ, cần phối hợp với đồng đội trước khi rewrite.

### 12.2. Commit lịch sử không tự bị quét lại/sửa

Khi bật enforcement trên repo đã tồn tại, các commit **đã có từ trước** vẫn nằm trong Git history. Điều đó **không chứng minh mọi commit lịch sử có chữ ký**. Policy áp dụng cho commit mới được nhận qua các push tiếp theo theo phạm vi kiểm tra của Bitbucket.

Không chạy script rewrite **toàn bộ history** của repository chỉ để đổi các commit cũ thành signed: điều này làm thay đổi hàng loạt commit hashes, phá tag/releases, PR links và bản clone của đồng đội. Muốn chuẩn hóa lịch sử cũ cần dự án bảo trì riêng, đánh giá rủi ro và phê duyệt đặc biệt.

### 12.3. Git signed tags không thay ký commit

```bash
# Ký một tag release bằng GPG:
git tag -s v1.4.0 -m "Release v1.4.0"

# Xác minh tag:
git tag -v v1.4.0
```

Signed tag xác nhận **tag object**, không tự làm commit trước đó có chữ ký. Enforce “commit has verified signature” không thể được thay bằng việc chỉ ký `v1.4.0`. Và một container image tag ký số là cơ chế khác trong chuỗi cung ứng phần mềm.

### 12.4. PR, branch permissions, merge checks và CI/CD vẫn cần thiết

- **Branch restrictions** kiểm soát ai được push/merge vào nhánh đích.
- **PR code review** đánh giá tính đúng đắn, phạm vi và chất lượng.
- **Merge checks** kiểm tra approvals, tasks và build status; enforcement các điều kiện merge khác nhau tùy gói.
- **Pipelines** chạy unit tests, security scan, dependency check và release steps.
- **Signed-commit enforcement** kiểm tra nguồn chữ ký đã xác minh **khi nhận commits qua push**.
- **Deployment permissions** kiểm soát ai deploy vào staging/production.

Các lớp bổ sung cho nhau. Một commit Verified **không cấp quyền merge**; một PR có hai approvals **không làm commit unsigned trở thành signed**.

## 13. Tác động đến bot, CI và ứng dụng Git

### 13.1. Nhận diện ai đang tạo commit thật

Không phải mọi pipeline đều cần signing key. Nếu Pipeline chỉ **checkout/test/build**, không có commit mới cần ký. Nhưng các automation sau có thể tạo commit và push:

- Dependency update bot hoặc automated version bump.
- Release/version plugin tạo commit/tag.
- Formatter tự commit vào branch.
- Synchronization/mirroring job tạo commit.
- Job cập nhật file cấu hình, lockfile hoặc tài liệu trong CI.

Khi bật enforcement, **commits do bot push cũng phải Verified**. Bot cần khóa ký được quản lý riêng, public key đăng cho danh tính bot hợp lệ và `user.email` nhất quán.

### 13.2. Không đưa private signing key vào YAML

Với bot thực sự cần ký:

1. Dùng **service identity** tách khỏi danh tính cá nhân.
2. Tạo **signing key chuyên biệt cho bot**, không tái sử dụng khóa cá nhân developer.
3. Lưu private key trong secret manager/KMS hoặc cơ chế cấp phát phù hợp; không commit vào Git.
4. Hạn chế quyền bot ở repo/branch tối thiểu và không cho bot tự nâng quyền.
5. Thiết kế lifecycle: tạo, xoay, thu hồi khóa, giám sát và log fingerprint.
6. Kiểm tra signed commit thực tế sau khi bot push; không chỉ kiểm tra exit code.
7. Tránh cho untrusted PR code có thể đọc secrets dùng ký commit hoặc deploy.

**Không nên** minh họa lệnh echo private key vào log, upload private key làm artifact hoặc đặt `GPG_PRIVATE_KEY` trực tiếp trong `bitbucket-pipelines.yml`. Key có khả năng ký dưới danh tính bot là tài sản nhạy cảm; nếu bị lộ, attacker có thể tạo commit giả mạo bot trong những nơi policy tin khóa đó.

### 13.3. GUI client và IDE

Sourcetree, IntelliJ IDEA, VS Code và các Git GUI khác có thể hỗ trợ signing theo phiên bản và cách chúng gọi Git. Khi bật policy:

- Đảm bảo GUI đang dùng cùng **Git executable, signing key, agent** với terminal đã thử.
- Kiểm tra một commit test bằng `git log --show-signature`, sau đó push lên lab và xem Verified.
- Nếu GUI tạo unsigned commit, bật ký trong cấu hình GUI/Git hoặc dùng CLI cho commit cần chính sách.
- Không cố tắt enforcement để “làm GUI dễ dùng” khi chưa thảo luận với quản trị viên.

Atlassian mô tả giới hạn xác minh GPG/SSH cho commit được push bằng CLI. Với công cụ GUI, phải kiểm tra **kết quả thực tế trên Bitbucket**, không tự kết luận hỗ trợ hoàn toàn chỉ vì có nút Sign commit.

## 14. Triển khai chính sách theo từng giai đoạn trong tổ chức

### 14.1. Giai đoạn 1 — Khảo sát và đo độ sẵn sàng

Lập danh sách:

| Đối tượng | Thông tin cần xác minh |
| --- | --- |
| Developer | OS/Git/GPG/SSH version, signing method, public key, email |
| Repository | Owners, branch restrictions, merge strategies, forks/PR flow |
| Workspace/project | Plan Premium, rollout, admin và policy đang thừa kế |
| Bots | Tài khoản service, repo quyền Write, jobs tạo commits |
| CI runners | Secrets/keys, nguồn script và ai được sửa YAML |
| Support | Onboarding key, người xử lý push fail, quy trình rotate/revoke |
| Audit | Log thay đổi cấu hình, reviewer, PR và bằng chứng Verified |

Khi một developer chưa có khóa đúng, hỗ trợ **trước khi** bật enforcement. Cũng cần thẩm định laptop mới, mất key, key bị thu hồi, email bị đổi sau đổi tên tài khoản.

### 14.2. Giai đoạn 2 — Tự nguyện và xác minh

1. Chọn repository lab.
2. Mỗi developer cấu hình Git/GPG hoặc Git/SSH.
3. Tạo commit ký mới trên branch lab và push.
4. Xác minh **Verified** trong Bitbucket UI.
5. Chạy build/test và mở PR theo quy trình hiện hành.
6. Test bot trên sandbox; đo lỗi signer/agent/email.
7. Ghi nhận các trường hợp không tương thích hệ điều hành hoặc IDE.

Chỉ khi đa số luồng commit quan trọng đã hoạt động, chuyển sang enforcement.

### 14.3. Giai đoạn 3 — Bật enforcement ở phạm vi nhỏ

1. Admin bật yêu cầu ở **repository lab** (Premium).
2. Đẩy commit ký hợp lệ; xác nhận được nhận.
3. Thử đẩy commit unsigned lên branch lab được phép; xác nhận push **bị từ chối**.
4. Ghi nhận error response và cách khắc phục.
5. Kiểm tra merge qua web, chỉnh file web và system-signed commits nếu có.
6. Xem bot/release automation có cần sửa gì không.
7. Chỉ mở rộng sang project/workspace sau khi đủ bằng chứng và có người chịu trách nhiệm.

### 14.4. Giai đoạn 4 — Mở rộng và giám sát

- Thông báo mốc hiệu lực, phạm vi và hướng dẫn signing.
- Bật policy project/workspace sau khi xác minh plan Premium và UI.
- Theo dõi số lỗi push reject, key rotation, số commit Unverified, incident release.
- Thiết lập runbook onboarding developer mới/bot mới.
- Kiểm tra định kỳ policy tại cấp cao để tránh thay đổi không mong muốn.
- Khi có sự cố nghiêm trọng, admin đánh giá rollback **setting ở cấp đã áp dụng**. Không xóa policy tùy tiện hoặc force-push lịch sử chỉ để khôi phục tốc độ phát triển.

## 15. Chẩn đoán lỗi khi ký hoặc push

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Bitbucket hiện **No Signature** | Commit tạo khi chưa bật `commit.gpgsign` hoặc không dùng `-S` | Tạo commit ký mới trên branch lab; không gắn nhãn bằng tay |
| Có chữ ký nhưng **Unverified** | Public key chưa thêm vào Bitbucket | Đăng public GPG/SSH key đúng tài khoản |
| Local verify pass nhưng Bitbucket Unverified | Email key/commit không khớp Bitbucket account hoặc trust khác | Kiểm tra `user.email`, UID và public key đã đăng |
| `gpg: command not found` | Chưa cài GPG hoặc `gpg.program` sai | Cài GnuPG đúng nguồn, kiểm tra PATH |
| `gpg failed to sign the data` | Pinentry/agent/TTY sai, private key thiếu, hết hạn | Kiểm tra `gpg --list-secret-keys`, passphrase, `GPG_TTY` |
| SSH `error: gpg.ssh.allowedSignersFile needs to be configured` | Local chưa có allowed signers | Tạo file chỉ chứa public key và email tin cậy, đặt `gpg.ssh.allowedSignersFile` |
| SSH ký thất bại trên Git cũ | Git trước phiên bản hỗ trợ hoặc format sai | Dùng Git 2.34+, `gpg.format ssh`, kiểm tra SSH agent |
| `No private key found` | Đặt `user.signingkey` sai hoặc agent thiếu khóa | Kiểm tra cặp key và agent, không dán private key vào logs |
| `git commit -s` nhưng push vẫn bị từ chối | `-s` chỉ ghi `Signed-off-by` | Dùng `git commit -S` với signing key đã config |
| Chỉ commit cuối signed, push nhiều commits bị reject | Một parent commit mới chưa Verified | Kiểm tra toàn chuỗi commits được đưa lên, xử lý branch có phối hợp |
| Tạo signed tag nhưng unsigned commit vẫn bị reject | Tag signature không thay commit signature | Ký **commit** cần push |
| Bật policy rồi không push được bot commits | Bot chưa có signing key/identity hợp lệ | Tạo bot signing identity riêng, bảo vệ private key |
| Repo không có checkbox enforcement | Plan không Premium, thiếu Admin hoặc feature rollout | Kiểm tra gói, quyền và liên hệ Atlassian nếu cần |
| Repo không tắt được yêu cầu | Rule được thừa kế từ project/workspace | Kiểm tra policy cấp trên, liên hệ admin phù hợp |
| Browser merge tạo commit bị vướng | System signing chưa bật hoặc merge strategy không hỗ trợ | Kiểm tra workspace system signed commits/merge settings |
| `Rebase Fast-Forward`/`Rebase merge` không dùng được | Kết hợp system signing + external signed enforcement | Chọn merge strategy tương thích theo docs |
| CI check pass nhưng unsigned push vẫn reject | CI không thay thế server-side verified-signature enforcement | Sửa signing trước khi push, không sửa YAML test để né policy |
| Người có quyền Write bị push reject | Quyền Write không vượt qua signature policy | Xác minh commit và khóa ký, đừng cấp Admin |
| Nghi signing key bị lộ | Private key compromise | Thu hồi khóa theo quy trình, rotate key, rà soát commits liên quan |

**Quy trình triage hiệu quả:** (1) Có enforcement ở cấp nào? → (2) commit được push là những SHA nào? → (3) có `gpgsig` không? → (4) local verification ra sao? → (5) Bitbucket status Verified/Unverified? → (6) public key/email/agent khớp chưa? → (7) có bot/merge/system-generated commits liên quan không?

### 15.1. Xử lý commit chưa ký đã tồn tại local

Nếu chỉ mới tạo **một commit cuối chưa push**, có thể ký lại bằng:

```bash
# CHỈ trên branch cá nhân chưa chia sẻ, sau khi đã kiểm tra status:
git status
git commit --amend -S --no-edit
git verify-commit HEAD
```

**Lưu ý:** `--amend` tạo **commit SHA mới**. Đối với nhiều commit hoặc branch đã chia sẻ, không chạy `rebase --exec`/`filter-repo` hàng loạt tùy tiện. Cần lập kế hoạch sửa từng commit, báo đồng đội, kiểm tra signed results, chạy test lại và dùng force-with-lease **chỉ khi policy cho phép**. Đừng rewrite `main`/release tags đã phát hành.

## 16. Bài thực hành an toàn: phát hiện và thử chính sách trên repo lab

### 16.1. Bối cảnh và yêu cầu

Nhóm có repository thử nghiệm `nhom-san-pham/signed-commits-lab`, branch `feature/signed-commit-lab`. Bạn được cấp quyền Write ở branch lab; người quản trị chỉ bật repository-level enforcement nếu **gói Premium và tổ chức cho phép**. Tuyệt đối không sửa workspace/project production để học.

### 16.2. Phần A — Khảo sát cấu hình hiện có (read-only)

1. Kiểm tra `git --version`; nếu dùng SSH signing cần Git 2.34+.
2. Xem `git config --get user.email` và `git config --get commit.gpgsign`.
3. Xem danh sách public GPG/SSH keys của chính tài khoản trong Bitbucket.
4. Hỏi admin plan và signed commit policy áp ở repository/project/workspace nào.
5. Kiểm tra chiến lược merge trong repo lab và tình trạng `Automatically sign commits made through Bitbucket`.
6. Ghi các phát hiện mà **không** in private key, passphrase hay token.

### 16.3. Phần B — Tạo commit ký mới

1. Chọn **GPG hoặc SSH** dựa trên công cụ được tổ chức cho phép.
2. Đăng public key của chính mình vào Bitbucket.
3. Cấu hình `user.signingkey`, `gpg.format` và `commit.gpgsign` chỉ cho repo lab.
4. Tạo thay đổi nhỏ trong README của branch lab.
5. Stage và commit bằng `git commit -S -m "SEC-142 Verify signed commit"`.
6. Chạy `git log -1 --show-signature` và `git verify-commit HEAD`.
7. Khi được quyền push, push lên branch lab; mở Bitbucket commit view xác nhận **Verified**.
8. Mở PR lab để reviewer xác nhận build/PR status; không merge vào protected main nếu chưa được cho phép.

### 16.4. Phần C — Kiểm tra từ chối unsigned push (chỉ khi được duyệt)

**Chỉ admin có quyền Premium mới thay đổi enforcement.** Người học không được tự bật trên production.

1. Admin bật **Require all commits to have a verified signature** trên repo lab.
2. Dùng branch lab riêng, tạo **commit thử nghiệm không ký** một cách cố ý và ghi lại SHA; không chứa secret hoặc mã công việc thật.
3. Thử push theo quyền lab; kỳ vọng server **từ chối** vì commit chưa có chữ ký được xác minh.
4. Không dùng `--force`, không gỡ policy để “cho qua”.
5. Trên branch lab chưa chia sẻ, dùng `git commit --amend -S --no-edit` để tạo commit mới có chữ ký; xác minh local và thử push lại.
6. Xem Bitbucket commit details; xác nhận SHA mới Verified và việc có chữ ký thực sự được enforce tại push.
7. Trả lại setting lab theo quyết định admin và ghi biên bản; không động tới chính sách ở cấp khác.

Để tạo commit unsigned **cục bộ** trong lab mà không thay đổi `commit.gpgsign` toàn máy, có thể dùng:

```bash
# CHỈ trên một branch lab mới và một thay đổi lab đã stage:
git -c commit.gpgsign=false commit -m "SEC-142 Intentionally unsigned lab commit"

# Kiểm tra, rồi chỉ push nếu admin xác nhận đây là bài test policy:
git log -1 --show-signature
```

### 16.5. Phần D — Test commit do Bitbucket tạo

Nếu workspace admin đã bật **Automatically sign commits made through Bitbucket**, trên repo lab:

- Thử edit một tệp lab qua Bitbucket web (nếu policy cho phép).
- Hoặc merge một PR lab dùng merge strategy hỗ trợ.
- Kiểm tra commit tạo ra có chữ ký **Bitbucket system** được xác minh.
- So sánh `author` của commit và signer là system key; không nhầm chữ ký hệ thống với chữ ký cá nhân.
- Nếu repo dùng rebase strategies bị hạn chế, dừng lại và trao đổi với admin thay vì đổi setting production.

### 16.6. Bảng kết quả cần thu thập

| Trường | Cần ghi |
| --- | --- |
| Workspace/project/repo lab | Tên tài nguyên được phép |
| Plan/tính năng | Premium? repository/project/workspace enforcement có hiển thị? |
| Người đổi policy | Vai trò admin và người phê duyệt |
| Signing method | GPG hoặc SSH, Git/GPG version |
| Public key | Fingerprint/định danh không nhạy cảm, **không ghi private key** |
| Commit | Full SHA, author/committer email, trạng thái |
| Verified in Bitbucket | Verified/Unverified/No Signature |
| Unsigned push test | Từ chối hoặc không áp dụng, nguyên nhân |
| Signed push test | Kết quả và commit SHA |
| System signing test | Không dùng/đã thử, nguồn commit |
| PR/build policy | Approvals, merge checks, CI |
| Security/rollback | Key lifecycle, cách phục hồi khi signer hỏng |
| Kết luận | Policy hoạt động/giới hạn thực tế/điểm cần bổ sung |

## 17. Câu hỏi tự kiểm tra

1. Vì sao tên/email author của Git commit không đủ chứng minh danh tính?
2. Signature `Verified` chứng minh điều gì, và không chứng minh điều gì?
3. `git commit -S` khác `git commit -s` thế nào?
4. Một Git tag có chữ ký có làm mọi commit được tag trở thành signed không?
5. Public signing key và private signing key phải lưu ở đâu?
6. Tại sao local `git verify-commit` thành công mà Bitbucket vẫn có thể hiển thị Unverified?
7. Git version tối thiểu nào hỗ trợ SSH signing?
8. `gpg.ssh.allowedSignersFile` được dùng cho mục đích gì?
9. Repository-level Require signed commits cần gói và quyền nào?
10. Project-level và workspace-level enforcement tác động ra sao tới repo con?
11. Khi nào Bitbucket từ chối unsigned commit: khi `git commit`, `git push` hay chỉ lúc merge PR?
12. Commit lịch sử sẽ bị sửa hay xóa khi bật yêu cầu ký?
13. Tại sao chỉ ký commit cuối chưa đủ nếu push gồm nhiều commit mới?
14. **Signed system commits** là gì và khác developer signature ra sao?
15. Vì sao bật system signing và external signed requirement có thể ảnh hưởng `Rebase merge`?
16. Nếu CI không tạo commit mới, nó có cần private signing key không?
17. Vì sao bot cần signing identity riêng thay vì dùng key của developer?
18. Nếu workspace không có Premium, những bước nào vẫn có thể thực hiện an toàn?
19. Nếu developer mất key, nên xử lý thế nào thay vì tắt enforcement rộng?
20. Signed commit, branch restrictions, merge checks và deployment permissions bảo vệ những lớp khác nhau như thế nào?

## 18. Checklist hoàn thành

- [ ] Tôi phân biệt commit metadata, chữ ký GPG/SSH và quyền truy cập Bitbucket.
- [ ] Tôi hiểu sự khác nhau giữa Verified, Unverified và No Signature.
- [ ] Tôi không nhầm `-S` với `-s` hoặc chữ ký Git tag với commit signature.
- [ ] Tôi biết cài/cấu hình GPG hoặc SSH signing phù hợp với Git/OS đang dùng.
- [ ] Tôi quản lý public/private key đúng nơi, không công khai private key.
- [ ] Tôi có thể bật `commit.gpgsign` cho repository lab và ký commit mới.
- [ ] Tôi biết xem `git log --show-signature` và kiểm tra status trên Bitbucket.
- [ ] Tôi hiểu yêu cầu bắt buộc chữ ký được cấp trên Bitbucket Cloud Premium.
- [ ] Tôi biết vị trí cấu hình repository, project và workspace theo quyền admin.
- [ ] Tôi hiểu policy project/workspace được thừa kế xuống repo con.
- [ ] Tôi biết enforcement xảy ra tại **push**, không phải thay thế PR merge check.
- [ ] Tôi biết lịch sử cũ không tự bị sửa khi bật rule.
- [ ] Tôi biết bật signed system commits là thiết lập khác và nhận diện system signer.
- [ ] Tôi nhớ hạn chế của `Rebase Fast-Forward`/`Rebase merge` khi bật kết hợp các tùy chọn.
- [ ] Tôi biết kiểm soát bot/CI tạo commit, signing key lifecycle và quyền tối thiểu.
- [ ] Tôi biết chẩn đoán lỗi GPG agent, SSH allowed signers, email/key mismatch.
- [ ] Tôi không rewrite branch chia sẻ hay force-push chỉ để sửa signature khi chưa được duyệt.
- [ ] Tôi đã kiểm tra signed/unsigned commits trong repository lab khi plan/quyền cho phép.
- [ ] Tôi vẫn dùng code review, build checks, secrets scanning và branch permissions cùng chữ ký commit.
- [ ] Tôi ghi được bằng chứng kiểm toán: Git SHA, key fingerprint, Bitbucket Verified status và người đổi policy.

**Kết luận:** Chữ ký Git giúp gắn **một commit cụ thể** với khóa được Bitbucket xác minh. Nhưng **tự nguyện ký**, **bắt buộc Verified lúc push** và **Bitbucket ký các commit do hệ thống tạo** là **ba cơ chế riêng**. Muốn thực thi yêu cầu nghiêm ngặt theo tính năng được cấp, nhóm cần **Premium**, quyền admin phù hợp, onboarding khóa GPG/SSH và rollout có kiểm soát ở repository/project/workspace. Kết hợp với branch restrictions, PR review, merge checks và CI/CD, chính sách commit có chữ ký tăng khả năng truy vết mà không thay thế các lớp kiểm soát khác.

## Tài liệu tham khảo chính thức

- [Require signed commits for a repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits)
- [Require signed commits for a project — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits-for-a-project/)
- [Signed system commits and requiring signed commits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/)
- [Use GPG keys to sign commits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/)
- [Use SSH keys to sign commits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/)
- [Troubleshooting common Bitbucket Cloud GPG issues — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-common-bitbucket-cloud-gpg-key-issues-to-use-signed-commits/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Set up and use custom merge checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/)
- [Secure code at scale: system signed commits and project/workspace enforcement — Atlassian Blog, 19/11/2026](https://www.atlassian.com/blog/bitbucket/secure-code-at-scale-with-system-signed-commits-and-project-workspace-level-enforcement)
- [Git configuration: commit.gpgSign and signing keys — Git Documentation](https://git-scm.com/docs/git-config)
- [Git commit: signing a commit — Git Documentation](https://git-scm.com/docs/git-commit)
- [Git verify-commit — Git Documentation](https://git-scm.com/docs/git-verify-commit)
