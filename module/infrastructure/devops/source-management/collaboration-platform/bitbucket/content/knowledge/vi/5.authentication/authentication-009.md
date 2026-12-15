# Sử dụng SSH access key cho tác vụ đọc mã tự động

## 1. Mục tiêu và bối cảnh

Trong Bitbucket Cloud, một máy chủ build, runner, công cụ kiểm thử hay dịch vụ sao lưu đôi khi chỉ cần **đọc mã nguồn** từ repository Git: chạy `git clone`, `git fetch` hoặc `git pull`. Những tác vụ này thường chạy theo lịch hoặc được hệ thống tự động hóa kích hoạt, nên không phù hợp với cách đăng nhập tương tác của một lập trình viên.

**SSH access key** giải quyết nhu cầu đó bằng cách gắn **public key** vào repository hoặc project trong Bitbucket. Tác vụ tự động giữ **private key** tương ứng để chứng minh danh tính khi kết nối Git qua SSH. Nếu chọn đúng loại repository/project access key, hệ thống được cấp **quyền đọc** mà không có quyền push mã nguồn.

Bài học thuộc chương **Xác thực** của module cộng tác phát triển trên Bitbucket, liên hệ trực tiếp đến repository Git, phân quyền, branch, pull request, code review, Bitbucket Pipelines, webhook, runner và bảo mật trong quy trình làm việc nhóm.

Sau bài học, bạn có thể:

- Phân biệt **repository access key**, **project access key**, **workspace SSH key**, **personal SSH key** và **access token**.
- Chọn phạm vi đọc mã nhỏ nhất cần thiết cho một công việc tự động.
- Tạo cặp khóa SSH riêng, bảo vệ private key, đăng ký public key lên Bitbucket Cloud.
- Cấu hình công cụ Git chọn **đúng khóa** trong môi trường không tương tác.
- Kiểm tra quyền clone/fetch/pull và hiểu rõ vì sao không thể push bằng read-only access key.
- Thiết lập quy trình quản lý, thu hồi và luân phiên khóa cũng như xử lý lỗi xác thực.

> **Phạm vi:** Các bước dành cho **Bitbucket Cloud** tại `https://bitbucket.org`; khác với Bitbucket Data Center. Ví dụ terminal chính sử dụng Bash trên Linux/macOS hoặc môi trường CI có OpenSSH. Với Windows, có thể sử dụng Git Bash/OpenSSH theo cấu hình tương ứng. Tên menu có thể thay đổi đôi chút khi Atlassian cập nhật giao diện.

## 2. SSH access key là gì và dùng trong trường hợp nào?

Một **cặp khóa SSH** gồm:

| Thành phần | Nơi lưu | Chức năng |
| --- | --- | --- |
| **Public key** (`.pub`) | Được đăng ký trong **Access keys** của repository/project trên Bitbucket Cloud. | Giúp Bitbucket nhận diện khóa được phép đọc mã. Có thể cung cấp cho quản trị viên để đăng ký. |
| **Private key** (không có đuôi `.pub`) | Chỉ ở máy/runner hoặc hệ thống quản lý bí mật của tác vụ. | Bằng chứng xác thực, **phải giữ kín**, không đưa vào repository, log, comment PR hoặc tin nhắn nhóm. |
| **SSH host key của Bitbucket** | Được kiểm tra với thông tin host chính thức và lưu trong `known_hosts`. | Giúp máy khách xác nhận đang kết nối đúng máy chủ, hạn chế kết nối nhầm máy chủ giả mạo. |

Khi công cụ chạy `git clone`, quy trình khái quát:

```mermaid
sequenceDiagram
    participant J as Job đọc mã / runner
    participant S as SSH client / Git
    participant B as Bitbucket Cloud
    J->>S: git clone qua SSH
    S->>B: Kết nối và xác minh SSH host key
    B->>S: Yêu cầu chứng minh sở hữu private key
    S->>B: Xác thực bằng private key cục bộ
    B->>B: Tra public key trong Access keys
    B-->>S: Cho phép đọc repository / project phù hợp
    S-->>J: Tải Git objects, branch và commit
```

Ví dụ thực tế:

- **Build server bên ngoài** Bitbucket tự động lấy nhánh `main` về để chạy unit test.
- **Runner** do nhóm quản lý dùng một container/job để lấy mã từ một repository phụ thuộc khác ở trạng thái read-only.
- **Máy dựng tài liệu** lấy Markdown từ repository riêng tư để tạo trang tài liệu nội bộ.
- **Job sao lưu** dùng `git fetch` hoặc `git clone --mirror` để lấy ref từ Bitbucket sang nơi lưu trữ được cấp phép; nó không cần push trở lại Bitbucket.

Nếu tự động hóa cần **push commit/tag**, cập nhật pull request, gọi REST API, quản lý webhook hoặc cấu hình Pipelines, chỉ SSH repository/project access key **không đáp ứng**. Khi đó cần giải pháp xác thực khác với phạm vi quyền tương ứng và được phê duyệt.

## 3. Phân biệt các loại khóa và token

Tên gọi gần giống nhau có thể dẫn đến cấp quyền quá rộng. Theo tài liệu Bitbucket Cloud, các loại thông dụng khác nhau như sau:

| Phương thức | Phạm vi | Quyền và cách dùng |
| --- | --- | --- |
| **Repository Access key (SSH)** | Một repository được thêm public key. | **Chỉ đọc** Git qua SSH: clone/fetch/pull. Một public key có thể được đăng ký vào nhiều repository, nhưng phạm vi thực tế tăng theo số repo đăng ký. |
| **Project Access key (SSH)** | Các repository thuộc project được thêm public key. | **Chỉ đọc** Git qua SSH cho repository trong project, kể cả các repo được bổ sung vào project về sau. |
| **Workspace-level SSH key** | Các repository của workspace theo cấu hình Atlassian. | **Đọc và ghi**, khác với repository/project access key. **Không dùng cho yêu cầu chỉ đọc** nếu không thật sự cần phạm vi đó. |
| **Personal SSH key** | Danh tính tài khoản người dùng Atlassian/Bitbucket. | Có quyền Git theo quyền tài khoản, có thể ghi nếu người dùng được cấp quyền; phù hợp làm việc cá nhân. |
| **Repository/Project/Workspace access token** | Token cho phạm vi đã chọn. | Phục vụ HTTPS Git hoặc API theo scope của token; không phải cặp khóa SSH và không được đặt ở mục SSH Access keys. |

**Nguyên tắc đặc quyền tối thiểu:** Một job chỉ clone `catalog-api` nên dùng **repository access key** của `catalog-api`. Một job hợp lệ phải clone nhiều repo trong project `BACKEND` có thể dùng **project access key**, với điều kiện chấp nhận nó đọc được mọi repository thuộc project đó. Nếu cần ghi mã, thiết kế một danh tính/tài khoản kỹ thuật hoặc token riêng theo chính sách nhóm; không mở rộng quyền của tác vụ chỉ đọc cho tiện.

**Giới hạn kỹ thuật:** Public key đã dùng làm repository/project access key không thể đồng thời gắn làm **personal SSH key** của một tài khoản. Dù một access key có thể được đăng ký lại ở nhiều repository/project, nên **tạo khóa khác nhau cho từng tác vụ hoặc nhóm tài nguyên** để dễ thu hồi và giới hạn mức ảnh hưởng khi lộ private key.

## 4. Chuẩn bị trước khi cấu hình

Ví dụ xuyên suốt bài học:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Workspace | `engineering-demo` |
| Project | `BACKEND` |
| Repository cần đọc | `catalog-api` |
| Job | `ci-catalog-read` |
| Mục đích | Clone nhánh `main` để build và kiểm thử, không push |
| Địa chỉ Git SSH | `git@bitbucket.org:engineering-demo/catalog-api.git` |
| Private key | `~/.ssh/bitbucket_ro_catalog` |
| Public key | `~/.ssh/bitbucket_ro_catalog.pub` |

Toàn bộ tên ở bảng trên là **ví dụ**, không phải repository thật. Người dùng cần lấy URL đúng từ nút **Clone** trong repository Bitbucket của mình.

Điều kiện để thực hành:

1. Máy hoặc môi trường CI có `git`, `ssh` và `ssh-keygen`:

   ```bash
   git --version
   ssh -V
   ```

2. Bạn có quyền quản trị cần thiết ở repository/project, hoặc có quản trị viên sẵn sàng đăng ký public key giúp bạn.
3. Hệ thống tự động có kết nối SSH đến Bitbucket, một nơi lưu private key an toàn và khả năng xác minh SSH host key.
4. Nhiệm vụ tự động thực sự chỉ cần **đọc** nội dung; không yêu cầu push, merge hoặc thao tác quản trị.
5. Repository/project đích thuộc đúng workspace, và bạn biết các quy định bảo mật của tổ chức về khóa không có passphrase, thời hạn sử dụng và thu hồi.

Không đưa private key thực tế vào bài thực hành, issue tracker, wiki hay ticket. Nếu phải trình bày kết quả, chỉ ghi **tên job, nhãn access key, fingerprint, phạm vi và trạng thái kiểm tra**.

## 5. Bước 1 — Tạo một cặp khóa SSH riêng cho job

Trên Linux/macOS hoặc Git Bash, mở terminal dưới tài khoản thực thi job (hoặc tạo khóa tại máy quản trị được phép và chuyển private key vào secret store an toàn):

```bash
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
ssh-keygen -t ed25519 -f "$HOME/.ssh/bitbucket_ro_catalog" -C "ci-catalog-read"
```

OpenSSH sẽ hỏi passphrase khi tạo khóa. Với job không tương tác, một khóa không có passphrase có thể được dùng **nếu chính sách bảo mật chấp thuận** và private key được bảo vệ bằng quyền file/secret manager; phương án khác là dùng agent hoặc cơ chế nạp bí mật theo thiết kế của tổ chức. Không tự động chọn bỏ passphrase cho mọi môi trường. Không tái sử dụng private key cá nhân của lập trình viên.

Sau khi tạo:

```text
~/.ssh/bitbucket_ro_catalog      ← private key: bí mật
~/.ssh/bitbucket_ro_catalog.pub  ← public key: đăng ký lên Bitbucket
```

Đặt quyền truy cập trên hệ thống POSIX:

```bash
chmod 600 "$HOME/.ssh/bitbucket_ro_catalog"
chmod 644 "$HOME/.ssh/bitbucket_ro_catalog.pub"
```

`chmod` dùng trên Linux/macOS và môi trường có cơ chế quyền tương đương; với Windows native, kiểm soát file bằng ACL và quy trình quản lý secret theo hệ điều hành. Không cố áp dụng các lệnh Unix nguyên xi nếu công cụ không hỗ trợ.

Lấy public key:

```bash
cat "$HOME/.ssh/bitbucket_ro_catalog.pub"
```

Nội dung thường bắt đầu bằng `ssh-ed25519`, tiếp theo là chuỗi mã hóa và nhãn. Chỉ sao chép **toàn bộ một dòng** từ file `.pub`. Để ghi nhận fingerprint trong hồ sơ quản trị, chạy:

```bash
ssh-keygen -lf "$HOME/.ssh/bitbucket_ro_catalog.pub"
```

**Không dùng lệnh `cat` với private key** để kiểm tra, không đưa private key vào stdout/log CI, và không commit cả hai file khóa vào Git.

## 6. Bước 2 — Đăng ký public key ở đúng phạm vi trên Bitbucket

### 6.1. Repository Access key: một kho mã

Trong Bitbucket Cloud:

1. Mở repository `engineering-demo/catalog-api` bằng tài khoản được phép quản trị.
2. Chọn **Repository settings** (có thể qua menu **More actions → Settings**, tùy giao diện).
3. Trong mục **Security**, chọn **Access keys**.
4. Chọn **Add key**.
5. Đặt **Label** có ý nghĩa, ví dụ `ci-catalog-read / build-agent-01 / owner-platform`. Nhãn giúp truy vết nơi sử dụng và người phụ trách.
6. Dán **public key** từ file `bitbucket_ro_catalog.pub` vào ô khóa, rồi chọn **Add SSH key**.
7. Xác minh nhãn vừa tạo xuất hiện trong danh sách Access keys.

Đây là loại phù hợp nhất cho job chỉ lấy một repository riêng tư. Không thêm khóa này vào **Personal settings → SSH keys** của một nhân viên để làm thay chức năng access key.

### 6.2. Project Access key: nhiều kho mã trong một project

Chỉ dùng khi job được phép đọc **tất cả repository cần thiết trong project**:

1. Trong Bitbucket, mở **Projects** và chọn project `BACKEND` thuộc workspace đúng.
2. Mở **More actions (⋯) → Settings** của project.
3. Trong phần **Security**, chọn **Access keys → Add key**.
4. Nhập label, dán public key của job và lưu.
5. Kiểm tra danh sách key tại project, đồng thời thử clone một repository được phép trong project.

Project access key có phạm vi rộng hơn repository access key: một job sở hữu private key tương ứng có thể **đọc những repo khác trong cùng project**, gồm các repo được thêm vào project sau này. Khi chuyển một repository sang project khác, cần đánh giá lại quyền đọc từ các project access key.

> **Phạm vi dễ nhầm:** Theo Atlassian, **workspace-level SSH key** có quyền đọc/ghi ở mức workspace. Vì vậy thao tác tạo khóa ở **Workspace settings → SSH Keys** không tương đương thêm khóa đọc-only vào **Repository/Project → Access keys**.

## 7. Bước 3 — Xác minh SSH host và chọn đúng private key

### 7.1. Xác minh SSH host key của Bitbucket

Trước kết nối lần đầu, SSH client cần tin cậy **host key của máy chủ Bitbucket**. Quản trị viên nên đối chiếu fingerprint host key với thông tin chính thức do Atlassian cung cấp rồi đưa khóa tin cậy vào `known_hosts` của môi trường chạy. Tránh:

```text
StrictHostKeyChecking=no
UserKnownHostsFile=/dev/null
```

Các tùy chọn trên làm yếu khả năng phát hiện máy chủ giả mạo. Cũng không nên chấp nhận một host key lạ chỉ vì hệ thống hiển thị câu hỏi xác nhận, nếu chưa đối chiếu với nguồn tin cậy. Tài liệu: [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/).

### 7.2. Chỉ định private key cho job

Khi máy chạy nhiều key (key cá nhân, key của job khác hoặc nhiều repo), SSH có thể thử nhầm một key đã được Bitbucket chấp nhận nhưng **không có quyền đọc repo đang yêu cầu**. Dùng `-i` và `IdentitiesOnly=yes` để chỉ định chính xác khóa.

Ví dụ kiểm tra kết nối:

```bash
ssh -i "$HOME/.ssh/bitbucket_ro_catalog" \
    -o IdentitiesOnly=yes \
    -o BatchMode=yes \
    -T git@bitbucket.org
```

Khi SSH xác thực được, Bitbucket có thể trả về thông báo dạng `authenticated via ssh key` và `Shell access is disabled`. Điều này **bình thường**: Bitbucket cho phép giao thức Git qua SSH, không mở shell tương tác. Lệnh kiểm tra SSH **chưa chứng minh key có quyền đọc đúng repository**, vì vậy vẫn phải thử `git ls-remote` hoặc `git clone` ở bước tiếp theo.

**Lưu ý cú pháp:** Dấu `\` cuối dòng trong ví dụ dùng để nối lệnh của shell Bash; trên PowerShell có thể chạy thành một dòng hoặc dùng cú pháp nối dòng riêng của PowerShell.

### 7.3. Hai cách cấu hình khóa cho Git

**Cách A — Đặt khóa cho từng lệnh bằng `GIT_SSH_COMMAND`** (phù hợp job CI, tránh ảnh hưởng đến cấu hình Git toàn máy):

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git ls-remote git@bitbucket.org:engineering-demo/catalog-api.git HEAD
```

**Cách B — Tạo alias SSH cho job** trong `~/.ssh/config`:

```sshconfig
Host bitbucket-catalog-read
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/bitbucket_ro_catalog
    IdentitiesOnly yes
    BatchMode yes
    StrictHostKeyChecking yes
```

Sau đó sử dụng alias làm hostname trong URL SSH:

```bash
git clone git@bitbucket-catalog-read:engineering-demo/catalog-api.git
```

Alias `bitbucket-catalog-read` là tên cục bộ trên máy CI; nó **không** phải workspace, repo hay tài khoản Bitbucket. `HostName bitbucket.org` đảm bảo kết nối tới dịch vụ thật; host key cần được quản lý theo hostname mà SSH dùng để xác minh.

Nếu một máy phải đọc nhiều repository bằng **các key khác nhau**, nên có một alias SSH riêng cho từng phạm vi hoặc dùng `core.sshCommand` theo từng repo. Không khai báo một `IdentityFile` chung tại `Host *` khiến tác vụ khác vô tình dùng nhầm key.

## 8. Bước 4 — Chạy công việc đọc mã và xác minh

### 8.1. Lấy danh sách ref của repository

Với cách A:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git ls-remote --heads git@bitbucket.org:engineering-demo/catalog-api.git
```

Lệnh thành công cho thấy những nhánh trên remote mà Git có thể truy vấn. Nếu chỉ cần kiểm tra một branch:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git ls-remote --heads git@bitbucket.org:engineering-demo/catalog-api.git main
```

Không thấy `refs/heads/main` có thể do repository dùng nhánh `master` hoặc nhánh khác; cần xác nhận nhánh mặc định thay vì đoán.

### 8.2. Clone bằng key chỉ đọc

Khi đã xác minh repo và quyền:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git clone --branch main --single-branch \
  git@bitbucket.org:engineering-demo/catalog-api.git
```

Chuyển vào thư mục:

```bash
cd catalog-api
git status
git log -1 --oneline
git remote -v
```

Kết quả mong đợi: source code được tải xuống, có commit và `origin` trỏ về Bitbucket Cloud. `--single-branch` giới hạn các ref/nhánh Git được lấy, **không phải** giới hạn quyền của access key vào một nhánh. Tránh nhầm điều này với chính sách cấp quyền; access key vẫn có thể đọc các ref của repository nằm trong phạm vi nó được cấp.

### 8.3. Fetch/pull ở những lần chạy tiếp theo

Nếu sử dụng cách A mà chưa cấu hình key trong repo, mỗi tác vụ mạng phải tiếp tục chỉ định `GIT_SSH_COMMAND`:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git fetch origin
```

Muốn cập nhật nhánh local đã checkout mà không tự tạo merge commit mới:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git pull --ff-only origin main
```

Nếu dùng alias SSH của cách B, remote cần trỏ đến URL alias tương ứng; khi đó Git sẽ dùng `~/.ssh/config` và không cần đặt `GIT_SSH_COMMAND` cho từng lần gọi.

### 8.4. Chứng minh giới hạn read-only

Repository/project access key **không cấp quyền push**, kể cả khi tác vụ đã clone thành công. Đây là đặc tính quyền do Bitbucket áp dụng phía server, không phụ thuộc việc bạn có thể sửa file trên máy.

Để kiểm tra **mà không tạo thay đổi trên remote**, có thể xem trạng thái và log, rồi đối chiếu loại key tại trang Access keys. Không cần thực hiện push có tính ghi để chứng minh giới hạn: hành vi cố push có thể tạo log lỗi, kích hoạt cảnh báo hoặc vi phạm quy trình nhóm. Nếu yêu cầu kiểm chứng chặt chẽ, thực hiện trong repository thử nghiệm do quản trị viên cho phép, dùng nhánh test và ghi nhận thông báo bị từ chối.

## 9. Tích hợp khóa vào CI/CD hoặc runner

Sử dụng access key đặc biệt thích hợp cho **external CI**, build agent hoặc self-hosted runner phải tải một repository riêng tư. Pipeline chạy trong chính Bitbucket có thể có cơ chế checkout mặc định; **không nhất thiết** phải thêm một access key mới chỉ để lấy source code của repository chứa pipeline. Access key thường hữu ích khi cần clone một repository **khác** mà job được phép đọc.

### 9.1. Phân công trách nhiệm

| Vai trò | Công việc |
| --- | --- |
| Chủ repo/project | Quyết định job được phép đọc những repo nào và thêm public key đúng phạm vi. |
| DevOps/CI admin | Lưu private key vào secret manager, đưa public key vào hồ sơ quản trị, cấu hình xác thực host. |
| Chủ ứng dụng | Xác định nhánh/commit cần build, kiểm tra nội dung lấy về đúng phiên bản. |
| Bảo mật hoặc quản trị viên được phân công | Rà soát định kỳ, thu hồi khóa cũ và xử lý khi nghi ngờ bị lộ. |

### 9.2. Nạp private key an toàn trong một job

Trên nhiều hệ thống CI, private key có thể được cung cấp dưới dạng **secret file** hoặc một biến bí mật nhiều dòng. Ưu tiên cơ chế secret file được CI hỗ trợ. Nếu CI chỉ cấp biến `CI_BITBUCKET_READ_KEY`, ví dụ Bash tổng quát sau minh họa ý tưởng:

```bash
# CI_BITBUCKET_READ_KEY phải được cấu hình là secret/masked variable
# và được quản lý bởi nền tảng CI, không đưa vào mã nguồn.
install -d -m 700 "$HOME/.ssh"
printf '%s\n' "$CI_BITBUCKET_READ_KEY" > "$HOME/.ssh/bitbucket_ro_catalog"
chmod 600 "$HOME/.ssh/bitbucket_ro_catalog"

# Chỉ chạy sau khi SSH host key của Bitbucket đã được xác minh
# và known_hosts đã được CI admin cài đặt an toàn.
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git clone --depth 1 --branch main \
  git@bitbucket.org:engineering-demo/catalog-api.git
```

Điểm cần lưu ý:

- Một số nền tảng CI không che được secret **nhiều dòng** một cách hoàn hảo. Hãy ưu tiên **secret file/mount** hoặc chức năng quản lý key tích hợp của nền tảng.
- Tránh chạy `set -x`, bật shell debug, `echo` biến chứa khóa hoặc in private key để chẩn đoán. Hạn chế quyền đọc file key chỉ cho user chạy job.
- Chạy trên runner cô lập, ưu tiên filesystem tạm thời và cơ chế tự xóa secret sau job; không để private key trong Docker image, container layer, artifact hoặc cache.
- `known_hosts` phải được chuẩn bị từ host key **đã đối chiếu với Atlassian**. Không tự động vô hiệu hóa `StrictHostKeyChecking` để vượt qua lỗi.
- `--depth 1` chỉ lấy lịch sử nông cho nhu cầu build, không làm giảm quyền đọc của access key hoặc bảo đảm không truy cập được commit cũ bằng cách khác.

Ví dụ sử dụng khóa đọc mã trong pipeline **không cấp quyền deploy** và **không thay thế** token cần thiết cho webhook/API. Runner và webhook có cơ chế xác thực riêng khi giao tiếp với các hệ thống khác.

## 10. Vận hành nhiều khóa và nhiều repository

Một máy CI có thể dùng `catalog-api` và `shared-library` từ hai project khác nhau. Nếu dùng một khóa quá rộng cho tất cả tác vụ, khi bị lộ private key, kẻ có khóa có thể đọc nhiều mã nguồn hơn cần thiết.

**Khuyến nghị thiết kế:**

1. Mỗi job hoặc nhóm repo liên quan có private key riêng và nhãn rõ ràng.
2. Dùng repository access key cho một repo; chỉ dùng project access key khi job thực sự cần mọi repo ở project.
3. Cấu hình SSH alias riêng hoặc `GIT_SSH_COMMAND` cho từng lệnh để tránh SSH đưa ra key nhầm.
4. Tách runner và secret theo môi trường (development, staging, production) nếu các nhóm có mức tin cậy khác nhau.
5. Có danh mục ghi **fingerprint, chủ sở hữu, mục đích, phạm vi, ngày tạo, kế hoạch luân phiên**, nhưng tuyệt đối không lưu private key trong danh mục.

Ví dụ hai alias trong `~/.ssh/config`:

```sshconfig
Host bitbucket-catalog
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/bitbucket_ro_catalog
    IdentitiesOnly yes

Host bitbucket-library
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/bitbucket_ro_library
    IdentitiesOnly yes
```

Tương ứng:

```bash
git clone git@bitbucket-catalog:engineering-demo/catalog-api.git
git clone git@bitbucket-library:engineering-demo/shared-library.git
```

Nếu đã clone và muốn gán key riêng **chỉ cho repository local**, có thể sử dụng cấu hình `core.sshCommand` ở scope local:

```bash
cd catalog-api
git config --local core.sshCommand \
  "ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes"
git config --local --get core.sshCommand
```

Lệnh này lưu **đường dẫn tới private key**, không lưu nội dung khóa, trong cấu hình Git của clone hiện tại. Không nên cấu hình `--global` cho một khóa riêng của job, vì có thể ảnh hưởng đến các repository khác. Khi copy clone sang máy khác, đường dẫn private key có thể không hợp lệ và cần được cấu hình lại.

## 11. Thu hồi, luân phiên và xử lý lộ khóa

### 11.1. Luân phiên khóa có kiểm soát

Để đổi khóa mà giảm gián đoạn:

1. Tạo **cặp SSH key mới** riêng biệt; giữ key cũ hoạt động tạm thời.
2. Thêm **public key mới** vào cùng repository/project ở mục Access keys, đặt nhãn khác để phân biệt.
3. Đưa private key mới vào hệ thống quản lý bí mật của CI và thay đường dẫn/secret đang dùng.
4. Chạy thử một job chỉ đọc bằng **khóa mới**, xác minh `git ls-remote` hoặc clone thành công.
5. Gỡ **public key cũ** khỏi danh sách Access keys trong Bitbucket.
6. Xóa private key cũ khỏi secret store và runner theo chính sách lưu giữ; cập nhật hồ sơ quản trị.

Nếu cùng public key từng được gắn ở **nhiều repo/project**, kiểm tra tất cả vị trí đăng ký để không bỏ sót phạm vi cấp quyền.

### 11.2. Khi nghi ngờ private key bị lộ

**Thu hồi ngay access key** tại những repo/project bị ảnh hưởng và ngừng job đang dùng khóa đó theo quy trình sự cố. Tạo key mới, rà soát job log, artifact, máy chạy và quyền đọc đã cấp. Một repository access key chỉ đọc không cho phép push, nhưng mã nguồn riêng tư vẫn có thể bị sao chép; **read-only không có nghĩa là không có rủi ro bảo mật**.

Không đưa private key vào ticket hỗ trợ để nhờ xử lý. Khi báo lỗi, gửi fingerprint public key, nhãn, repo/project và thông điệp lỗi đã loại bỏ thông tin nhạy cảm.

## 12. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `Permission denied (publickey)` | SSH chưa dùng key mong muốn, public key chưa được đăng ký, key bị thu hồi hoặc permission file sai. | Kiểm tra `-i`, `IdentitiesOnly=yes`, public key trong đúng mục Access keys và quyền file. |
| `The requested repository either does not exist or you do not have access` | Xác thực bằng một key khác đã được Bitbucket chấp nhận nhưng không có quyền repo này; URL/slug sai. | Chỉ định đúng key, kiểm tra đúng workspace/slug từ nút Clone và phạm vi repository/project. |
| `Host key verification failed` | `known_hosts` thiếu hoặc fingerprint host không khớp. | Dừng kết nối, kiểm tra host key chính thức và xử lý cấu hình `known_hosts` an toàn; không dùng `StrictHostKeyChecking=no`. |
| `That SSH key is invalid` khi thêm | Dán nhầm private key, thiếu ký tự hoặc dùng định dạng không hỗ trợ. | Mở file `.pub` và sao chép đầy đủ một dòng public key; không gửi private key. |
| `Key is already associated with an account` hoặc xung đột đăng ký | Public key đã gắn với tài khoản hoặc loại key khác không tương thích. | Tạo cặp key mới chuyên dụng; không tái sử dụng personal SSH key. |
| Clone thành công nhưng `git push` bị từ chối | Access key repository/project **chỉ có quyền đọc**. | Đây là thiết kế đúng; nếu cần ghi, dùng phương thức xác thực riêng với quyền ghi được phê duyệt. |
| Job chạy tay thành công nhưng CI thất bại | CI chạy dưới user khác, thiếu private key, known_hosts hoặc biến secret, hoặc CI dùng Git HTTPS. | Xác minh user thực thi, URL `git@...`, đường dẫn private key và cấu hình secret/host. |
| Có nhiều key trong ssh-agent, repo cụ thể vẫn lỗi | SSH thử key khác trước và Bitbucket nhận key thiếu quyền repo mục tiêu. | Dùng alias riêng, `-i` và `IdentitiesOnly=yes` cho key được cấp phạm vi phù hợp. |
| `git ls-remote` thành công nhưng không thấy `main` | Nhánh thực tế khác `main`. | Mở Branches trên Bitbucket hoặc liệt kê `git ls-remote --heads`; dùng tên thật. |
| Sau khi chuyển repo sang project khác, job không đọc được | Project access key cấp ở project cũ không còn phạm vi đối với repo đã chuyển. | Thẩm định lại yêu cầu đọc mã, đăng ký key ở project/repository mới phù hợp. |

Khi cần chẩn đoán chuyên sâu, có thể chạy SSH ở chế độ verbose trong **môi trường quản trị an toàn**. Log có thể chứa hostname, username, đường dẫn và fingerprint key nên cần kiểm soát nơi lưu và loại bỏ dữ liệu nhạy cảm trước khi chia sẻ. Tránh bật debug chi tiết liên tục trong pipeline production.

## 13. Bài thực hành: Máy build đọc repository riêng tư

**Bối cảnh:** Nhóm sở hữu repository private `engineering-demo/catalog-api`. Máy build `build-agent-01` cần clone mã nhánh `main` mỗi khi chạy kiểm thử, **không cần push commit hoặc tạo PR**.

**Yêu cầu:**

1. Nêu lý do chọn **repository access key** thay vì personal SSH key hay workspace-level SSH key.
2. Tạo cặp key Ed25519 chuyên dụng cho `build-agent-01`, bảo vệ private key và ghi lại fingerprint từ file `.pub`.
3. Nhờ quản trị viên đăng ký public key vào **Repository settings → Security → Access keys**, đặt nhãn thể hiện job và chủ sở hữu.
4. Xác minh SSH host key bằng thông tin chính thức; cấu hình job chọn đúng private key với `IdentitiesOnly=yes` và `BatchMode=yes`.
5. Chạy `git ls-remote --heads` tới repository, tiếp theo clone nhánh thực tế. Xác nhận Git có commit và source code mong đợi.
6. Đọc phần mô tả quyền của key và giải thích vì sao thao tác push không được cấp phép. Không thử ghi lên repository thật.
7. Tạo kế hoạch luân phiên key: thêm key mới, thử job, thu hồi key cũ và xóa secret khỏi runner.

**Mẫu báo cáo (không chứa bí mật):**

```text
Workspace / repository: ...
Tác vụ tự động: ...
Loại key: Repository Access key / Project Access key
Nhãn access key: ...
Fingerprint public key: ...
Private key được cất trong: Secret file / CI secret manager / ...
Đã xác minh SSH host key: Có / Chưa
Lệnh đọc kiểm tra: git ls-remote ... / git clone ...
Kết quả đọc repo: Thành công / Thất bại
Tác vụ có quyền push hay không: Không
Người phụ trách và quy trình thu hồi: ...
Vướng mắc cần quản trị viên hỗ trợ: ...
```

### Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Phạm vi quyền** | Chọn key chỉ đọc đúng repository/project cần thiết, không cấp quyền ghi ngoài mục đích. |
| **Danh tính máy** | Key riêng cho job, có label và fingerprint quản trị; private key không bị tiết lộ. |
| **Kết nối** | SSH host được xác minh, lệnh Git dùng đúng identity và URL repo. |
| **Kiểm chứng** | `git ls-remote` hoặc `git clone` đọc được mã nguồn; hiểu rõ giới hạn push. |
| **Tự động hóa** | Job không yêu cầu tương tác, secret được quản lý an toàn và không đưa vào log/artifact. |
| **Vận hành** | Có cách luân phiên/thu hồi key, biết xử lý lỗi quyền và key bị lộ. |

## 14. Ghi nhớ

- **Repository/Project Access keys** trong Bitbucket Cloud dùng SSH để **clone, fetch, pull mã nguồn ở chế độ chỉ đọc**. Repository key có phạm vi một repo; project key mở rộng tới các repo của project.
- **Workspace-level SSH keys** là loại khác và có thể **đọc/ghi** trên workspace. Không nhầm với access key chỉ đọc của bài này.
- **Public key** nằm ở Access keys trên Bitbucket; **private key** nằm trong môi trường chạy hoặc secret manager, được giới hạn quyền truy cập và không xuất hiện trong repo hay log.
- Dùng `IdentitiesOnly=yes`, một alias SSH hoặc `GIT_SSH_COMMAND` để CI chọn chính xác khóa; xác minh SSH host key trước khi kết nối.
- **Read-only không loại bỏ rủi ro lộ mã**. Cần phân quyền tối thiểu, ghi nhận chủ sở hữu, luân phiên khóa và thu hồi nhanh khi nghi ngờ sự cố.

## Tài liệu tham khảo chính thức

- [Atlassian — Set up Repository Access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/)
- [Atlassian — Set up Repository Access keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-windows/)
- [Atlassian — Set up Project Access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-project-access-keys-on-linux/)
- [Atlassian — Difference between Repository, Project and Workspace Access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/)
- [Atlassian — Managing multiple Repository Access keys on one device](https://support.atlassian.com/bitbucket-cloud/docs/managing-multiple-repository-access-keys-on-one-device/)
- [Atlassian — Managing multiple Project Access keys on one device](https://support.atlassian.com/bitbucket-cloud/docs/managing-multiple-project-access-keys-on-one-device/)
- [Atlassian — Log into or connect to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/log-into-or-connect-to-bitbucket-cloud/)
- [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
