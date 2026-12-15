# Quản lý nhiều tài khoản Bitbucket bằng SSH config và ssh-agent

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích cách Git qua SSH xác thực với Bitbucket, vai trò khác nhau của **SSH key**, **`~/.ssh/config`** và **ssh-agent**.
2. Tạo và quản lý các cặp khóa SSH riêng cho tài khoản Bitbucket cá nhân và tài khoản công việc trên cùng máy.
3. Định nghĩa **Host alias** trong SSH config để chọn đúng khóa khi `clone`, `fetch`, `pull` và `push`.
4. Kiểm tra khóa mà SSH sẽ dùng, xác minh quyền với repository và thiết lập danh tính tác giả commit đúng phạm vi.
5. Chẩn đoán lỗi xác thực, nhầm tài khoản, sai remote URL hoặc nhầm chương trình SSH trên Windows; thực hiện các biện pháp bảo vệ khóa và thu hồi truy cập.

Bài thuộc chương **Xác thực** của mô-đun **COLLABORATION_BITBUCKET**. Tổ chức SSH đúng cách giúp một lập trình viên cộng tác qua workspace, repository, branch và pull request trên Bitbucket, đồng thời bảo vệ các hoạt động code review, merge checks, Bitbucket Pipelines, webhook, runner và phát hành theo nhóm khỏi việc sử dụng nhầm danh tính hoặc quyền truy cập.

> **Phạm vi:** Ví dụ dùng **Bitbucket Cloud** tại `bitbucket.org` và OpenSSH. Bitbucket Data Center có tên miền/máy chủ riêng nên cần thay `HostName` và xác nhận chính sách khóa. Tên menu, loại khóa và các giới hạn có thể khác tùy sản phẩm, phiên bản, hệ điều hành và quản trị viên. Không cần tạo tài khoản thật hoặc tải khóa bí mật lên bất kỳ dịch vụ nào để đọc hiểu bài học.

## 1. Vì sao cần quản lý nhiều tài khoản?

Một kỹ sư có thể làm việc với:

- **Tài khoản công việc**: truy cập workspace `acme-engineering`, repository `checkout-api` và `infra-modules`.
- **Tài khoản cá nhân**: truy cập workspace `mai-labs`, repository `git-practice`.
- **Một số dự án khách hàng**: mỗi nơi yêu cầu phạm vi quyền, tài khoản và quy trình bàn giao riêng.

Các repository này có thể đều nằm trên **cùng tên miền `bitbucket.org`**, nhưng cần dùng **khóa và tài khoản** khác nhau. Nếu cấu hình một khóa mặc định cho tất cả, Git có thể xác thực bằng tài khoản không có quyền với workspace được yêu cầu. Một trường hợp khác còn nguy hiểm hơn: lập trình viên nhầm remote đích, rồi vô tình đưa mã công ty lên repository cá nhân mà tài khoản đó có quyền ghi.

Giải pháp trên máy local là gắn mỗi nhóm tài khoản với một **SSH Host alias** và **cặp khóa riêng**, sau đó sử dụng alias ấy trong URL Git remote.

```mermaid
flowchart LR
    A["Git trên máy cá nhân"] --> B{"Remote SSH URL"}
    B -->|"git@bb-work:..."| C["Host bb-work<br/>IdentityFile: khóa công việc"]
    B -->|"git@bb-personal:..."| D["Host bb-personal<br/>IdentityFile: khóa cá nhân"]
    C --> E["SSH / ssh-agent<br/>ký thử thách bằng khóa riêng"]
    D --> E
    E --> F["bitbucket.org<br/>xác thực khóa công khai"]
    F --> G["Kiểm tra quyền<br/>workspace / repository"]
```

**Hai lớp kiểm tra riêng biệt:**

1. **Authentication – Xác thực:** Máy chủ nhận diện khóa công khai đã đăng ký với tài khoản nào. Khóa riêng ở máy ký thông điệp chứng minh quyền sở hữu khóa; khóa riêng không được gửi cho Bitbucket.
2. **Authorization – Phân quyền:** Tài khoản đã được nhận diện có quyền **đọc** hoặc **ghi** repository đó hay không. Xác thực SSH thành công chưa có nghĩa được push lên mọi repository hoặc được bypass branch restrictions.

## 2. Ba thành phần cần phân biệt

| Thành phần | Là gì? | Nhiệm vụ | Có lưu khóa riêng không? |
| --- | --- | --- | --- |
| **SSH key pair** | Cặp khóa **private key** và **public key** | Chứng minh quyền sở hữu danh tính bằng mật mã | Private key được lưu an toàn trên máy/ngăn bảo mật; public key đăng ký với Bitbucket. |
| **`~/.ssh/config`** | Tệp cấu hình của SSH client | Chọn tên máy, user, key và tùy chọn kết nối theo alias | Chứa **đường dẫn** khóa, không nên chứa bí mật. |
| **ssh-agent** | Tiến trình/dịch vụ hỗ trợ quản lý khóa SSH | Giữ khóa đã nạp trong bộ nhớ và thực hiện thao tác ký, giảm số lần nhập passphrase | Quản lý khóa đã mở trong một phiên/dịch vụ; cần bảo vệ phiên làm việc. |
| **Git remote** | URL repository từ xa | Chỉ định host, workspace, repo mà Git kết nối tới | Không nên chứa token/mật khẩu. |
| **Git `user.name` và `user.email`** | Metadata tác giả commit | Ghi danh tính vào commit | Không dùng để đăng nhập SSH; không quyết định quyền repo. |

Ví dụ một URL:

```text
git@bb-work:acme-engineering/checkout-api.git
│   │        └─ workspace/repository trên Bitbucket
│   └────────── tên alias do bạn tự đặt ở ~/.ssh/config
└────────────── user SSH của Bitbucket (thường là git)
```

**`bb-work` không phải tên một máy chủ Internet mới.** SSH config chuyển alias này thành `bitbucket.org` và lựa chọn private key tương ứng. Cách viết `git@bitbucket.org:...` trực tiếp có thể bỏ qua alias dành cho công việc, dẫn đến SSH thử một khóa khác.

## 3. Điều kiện chuẩn bị và kiểm kê cấu hình hiện có

Trước khi sửa máy:

1. Có hai tài khoản Bitbucket Cloud được phép sử dụng (trong ví dụ là công việc và cá nhân). Mỗi tài khoản có quyền với repository riêng.
2. Có Git và OpenSSH client. Git Bash trên Windows thường đi kèm OpenSSH; macOS/Linux thường có lệnh `ssh` sẵn.
3. Có quyền cập nhật SSH keys trong phần cài đặt **tài khoản Bitbucket của chính mình** hoặc quy trình do tổ chức quản lý.
4. Đã xác định rõ remote URL của từng repo từ nút **Clone** trên Bitbucket.
5. Máy cá nhân được phép lưu khóa truy cập công ty theo chính sách thiết bị và bảo mật của tổ chức.

Kiểm tra các công cụ:

```bash
git --version
ssh -V
ssh-add -l
```

- `git --version` xác nhận Git được cài.
- `ssh -V` cho biết bản SSH client đang chạy.
- `ssh-add -l` liệt kê các danh tính hiện được agent quản lý; thông báo *no identities* hoặc lỗi kết nối agent không có nghĩa máy không có tệp khóa.

Kiểm tra thư mục `~/.ssh` của tài khoản hệ điều hành trước khi tạo khóa mới. Với Git Bash/macOS/Linux:

```bash
ls -la ~/.ssh
```

Với PowerShell:

```powershell
Get-ChildItem -Force $HOME\.ssh
```

**Không xóa, di chuyển, ghi đè hoặc in nội dung private key đang tồn tại.** Các khóa đó có thể đang phục vụ repository hoặc ứng dụng khác. Nếu trong thư mục đã có `config`, cần đọc và chỉnh sửa đúng phần liên quan, giữ nguyên cấu hình còn dùng được.

> **Quy tắc của bài thực hành:** Các tên `bb-work`, `bb-personal`, `acme-engineering`, `mai-labs` chỉ là ví dụ. Thay bằng tài khoản, workspace và repo bạn được cấp phép truy cập.

## 4. Tạo cặp khóa SSH riêng cho từng tài khoản

### 4.1. Chọn tên file rõ ràng

Ví dụ dùng **Ed25519** cho hai danh tính:

| Tài khoản | Private key trên máy | Public key đăng ký trên Bitbucket |
| --- | --- | --- |
| Công việc | `~/.ssh/id_ed25519_bb_work` | `~/.ssh/id_ed25519_bb_work.pub` |
| Cá nhân | `~/.ssh/id_ed25519_bb_personal` | `~/.ssh/id_ed25519_bb_personal.pub` |

Mỗi public key nên được đăng ký với **đúng một tài khoản** có chủ đích. Nếu Bitbucket báo khóa đã được đăng ký/đang được sử dụng, kiểm tra tài khoản chứa khóa và tạo khóa mới phù hợp, thay vì cố dùng chung cùng một khóa cho hai danh tính.

### 4.2. Tạo khóa trên Git Bash, macOS hoặc Linux

```bash
ssh-keygen -t ed25519 -C "work@example.com" -f ~/.ssh/id_ed25519_bb_work
ssh-keygen -t ed25519 -C "personal@example.com" -f ~/.ssh/id_ed25519_bb_personal
```

Trong các lệnh trên, email sau `-C` chỉ là **nhãn/comment cho khóa**, không tự liên kết hoặc đăng nhập tài khoản Bitbucket. Bạn có thể dùng nhãn như `"laptop-work-2026"` nếu quy định tổ chức cho phép.

SSH sẽ hỏi **passphrase** cho private key. Đặt passphrase đủ mạnh để bảo vệ khóa nếu tệp bị sao chép và dùng ssh-agent để giảm số lần nhập. Khi SSH báo file đích đã tồn tại và hỏi có ghi đè không, **chọn không**, kiểm tra tên file rồi dùng một tên khác.

Trên Windows PowerShell có thể dùng cùng công cụ OpenSSH nếu đã cài:

```powershell
ssh-keygen -t ed25519 -C "work@example.com" -f "$HOME\.ssh\id_ed25519_bb_work"
ssh-keygen -t ed25519 -C "personal@example.com" -f "$HOME\.ssh\id_ed25519_bb_personal"
```

Nếu dùng Git Bash với bản SSH của Git và PowerShell với OpenSSH của Windows, hai chương trình có thể sử dụng **agent khác nhau**. Phần sau sẽ hướng dẫn kiểm tra; nên chọn một môi trường nhất quán cho các lệnh thực hành.

**Giữ an toàn private key:** Các file **không có đuôi `.pub`** là private key; không tải lên Git, Bitbucket, wiki, chat, CI log hoặc file đính kèm. Chỉ **public key** được gửi cho Bitbucket.

### 4.3. Đăng ký khóa công khai với đúng tài khoản

Ở Git Bash/macOS/Linux, xem public key công việc:

```bash
cat ~/.ssh/id_ed25519_bb_work.pub
```

Tương tự cho tài khoản cá nhân:

```bash
cat ~/.ssh/id_ed25519_bb_personal.pub
```

Trong Bitbucket Cloud:

1. Đăng nhập **tài khoản công việc**.
2. Mở phần cài đặt tài khoản cá nhân, tìm mục **SSH keys**; tên/vị trí menu có thể thay đổi theo giao diện.
3. Thêm public key từ `id_ed25519_bb_work.pub`, đặt nhãn nhận diện máy và lưu.
4. Đăng xuất/chuyển phiên bảo đảm đang ở **tài khoản cá nhân**, sau đó thêm public key từ `id_ed25519_bb_personal.pub` vào tài khoản cá nhân.
5. Kiểm tra cả hai bản ghi đã ở đúng tài khoản. Không gửi private key trong bất kỳ bước nào.

**Phân biệt account SSH key với repository access key:** Khóa đăng ký ở tài khoản người dùng dùng để xác thực danh tính người dùng. Khóa được thêm ở cấp repository/project (nếu nền tảng hỗ trợ) có phạm vi và quyền khác, thường phục vụ truy cập tự động; không nên dùng thay cho khóa cá nhân khi mục đích là quản lý hai tài khoản người dùng. Quyền chính xác của từng loại khóa cần đối chiếu tài liệu phiên bản Bitbucket.

## 5. Viết ~/.ssh/config để chọn đúng tài khoản

Đây là phần cốt lõi: **hai alias trỏ cùng hostname nhưng chọn hai private key khác nhau**.

### 5.1. Cấu hình mẫu

Mở hoặc tạo `~/.ssh/config` bằng trình soạn thảo văn bản, lưu UTF-8 và không thêm đuôi `.txt`. Ví dụ:

```sshconfig
# Bitbucket Cloud - tai khoan cong viec
Host bb-work
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bb_work
    IdentitiesOnly yes

# Bitbucket Cloud - tai khoan ca nhan
Host bb-personal
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bb_personal
    IdentitiesOnly yes
```

| Chỉ thị | Tác dụng |
| --- | --- |
| `Host bb-work` | Tạo alias local mà bạn dùng trong lệnh Git/SSH. |
| `HostName bitbucket.org` | Máy chủ thực để thiết lập kết nối. |
| `User git` | User SSH phục vụ Git trên Bitbucket Cloud, **không phải username tài khoản Atlassian**. |
| `IdentityFile ...` | Chỉ định private key ứng với alias. |
| `IdentitiesOnly yes` | Hạn chế SSH dùng các danh tính khác do agent cung cấp; giúp tránh chọn nhầm tài khoản khi agent chứa nhiều khóa. |

**Đặt tên alias tùy ý nhưng rõ nghĩa**, chẳng hạn `bb-customer-a` và `bb-company`. Alias chỉ tồn tại trong file cấu hình của máy này; đồng nghiệp không cần tạo alias y hệt nếu họ dùng cách quản lý SSH riêng.

Nếu file đã có các mục `Host *` hoặc cấu hình cho `bitbucket.org`, kiểm tra thứ tự và giá trị nhận được: OpenSSH áp dụng tùy chọn theo các mục `Host` khớp và phần lớn tùy chọn lấy giá trị đầu tiên được thiết lập. Đặt cấu hình cụ thể trước các quy tắc chung để hạn chế ảnh hưởng ngoài ý muốn.

### 5.2. Xác minh SSH đọc đúng cấu hình

```bash
ssh -G bb-work
ssh -G bb-personal
```

`ssh -G` in cấu hình đã được SSH phân giải; tìm các giá trị `hostname`, `user`, `identityfile` và `identitiesonly`. Chẳng hạn `bb-work` phải cho thấy `hostname bitbucket.org` và đường dẫn `id_ed25519_bb_work`.

Lệnh này giúp kiểm tra **cấu hình local**; nó không yêu cầu máy chủ xác thực và không chứng minh tài khoản có quyền truy cập repository.

**Quyền file:** Trên macOS/Linux/OpenSSH phù hợp, bảo vệ thư mục và file:

```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/config
chmod 600 ~/.ssh/id_ed25519_bb_work
chmod 600 ~/.ssh/id_ed25519_bb_personal
```

Quyền private key không được mở cho người khác. Trên Windows, ACL của file phụ thuộc cách cài OpenSSH và hệ thống tệp; lệnh `chmod` của Git Bash **không nhất thiết sửa đúng ACL Windows**, nên làm theo hướng dẫn của OpenSSH/IT nếu client báo khóa quá rộng quyền.

### 5.3. Kiểm tra host key trước lần kết nối đầu

Lần đầu SSH kết nối đến `bitbucket.org`, client có thể hỏi có tin tưởng **host key** của máy chủ hay không. Đây là khóa xác minh **máy chủ**, khác với SSH key cá nhân mà bạn vừa tạo.

Hãy đối chiếu fingerprint host key với **thông tin chính thức do Atlassian công bố** hoặc nguồn tin cậy do quản trị viên cung cấp, rồi mới chấp nhận. Nếu SSH báo host key thay đổi bất thường, dừng lại và xác minh nguyên nhân. **Không đặt `StrictHostKeyChecking no` để bỏ qua cảnh báo**.

Không dùng riêng kết quả `ssh-keyscan` làm bằng chứng máy chủ đáng tin: công cụ chỉ lấy khóa mà endpoint đang trả về, chưa xác minh endpoint có phải máy chủ mong muốn.

## 6. Nạp khóa vào ssh-agent

Với khóa có passphrase, ssh-agent giúp bạn xác thực nhiều lần mà không cần nhập lại ở mỗi lần kết nối trong phiên được quản lý. **Agent không thay thế SSH config**: config lựa chọn khóa cho host; agent hỗ trợ sử dụng khóa.

### 6.1. Trên Git Bash/macOS/Linux

Nếu agent chưa chạy trong môi trường terminal hiện tại, có thể khởi động phiên agent:

```bash
eval "$(ssh-agent -s)"
```

Nạp hai khóa:

```bash
ssh-add ~/.ssh/id_ed25519_bb_work
ssh-add ~/.ssh/id_ed25519_bb_personal
ssh-add -l
```

Các lệnh `ssh-add` có thể hỏi passphrase. `ssh-add -l` liệt kê fingerprint của khóa đã nạp, không in private key. Trên một số hệ điều hành, đã có agent do desktop/keychain hoặc service quản lý; **không cần tạo agent thứ hai** khi agent hiện tại hoạt động.

Nếu bạn muốn gỡ **một** khóa khỏi agent:

```bash
ssh-add -d ~/.ssh/id_ed25519_bb_personal
```

Lệnh chỉ gỡ danh tính đó khỏi agent, không xóa file trên đĩa và không thu hồi public key đã đăng ký trên Bitbucket. Tránh dùng `ssh-add -D` một cách tùy tiện trên máy đang có các khóa được ứng dụng khác sử dụng vì lệnh này yêu cầu gỡ mọi danh tính trong agent hiện tại.

### 6.2. Trên Windows

Có hai cách thường gặp và nên **chọn một cách nhất quán**:

**Cách 1 – Git Bash và agent trong phiên Git Bash**

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_bb_work
ssh-add ~/.ssh/id_ed25519_bb_personal
ssh-add -l
```

**Cách 2 – Windows OpenSSH Authentication Agent service**

Trong PowerShell, kiểm tra:

```powershell
Get-Service ssh-agent
```

Nếu dịch vụ chưa chạy, quản trị viên hệ thống hoặc người có quyền phù hợp có thể bật/khởi động theo chính sách máy; sau đó sử dụng OpenSSH `ssh-add` thuộc cùng bộ công cụ để nạp khóa. Ví dụ trên máy đã được cấu hình dịch vụ:

```powershell
ssh-add "$HOME\.ssh\id_ed25519_bb_work"
ssh-add "$HOME\.ssh\id_ed25519_bb_personal"
ssh-add -l
```

Nếu PowerShell báo không kết nối được agent, kiểm tra trạng thái dịch vụ. Nếu Git Bash báo không thấy khóa đã nạp từ PowerShell hoặc ngược lại, có thể hai chương trình đang dùng **khác SSH client/agent**, không phải khóa sai. Xác định Git đang gọi bản SSH nào và thống nhất client trong IDE/terminal trước khi kiểm tra tiếp.

**An toàn phiên agent:** Agent có thể giữ khả năng ký bằng khóa sau khi nạp; khóa có passphrase và máy có cơ chế khóa màn hình vẫn cần thiết. Đăng xuất/khóa máy khi rời chỗ; gỡ khóa khỏi agent khi kết thúc phiên dùng chung.

## 7. Dùng Host alias trong Git remote

Sau khi tạo khóa, đăng ký public key, viết config và chuẩn bị agent, phải bảo đảm **URL Git dùng đúng alias**. SSH không suy ra tài khoản công việc chỉ từ việc repository nằm trong workspace công việc.

### 7.1. Clone từng repository

Giả sử có hai repo được cấp quyền:

```text
Work:     acme-engineering/checkout-api
Personal: mai-labs/git-practice
```

Thay hostname `bitbucket.org` trong URL SSH thông thường bằng alias `bb-work` hoặc `bb-personal`:

```bash
# Clone repository cong viec
git clone git@bb-work:acme-engineering/checkout-api.git

# Clone repository ca nhan
git clone git@bb-personal:mai-labs/git-practice.git
```

Git gọi SSH tới alias; SSH config ánh xạ alias tới `bitbucket.org` cùng khóa đã chỉ định. Phần sau dấu hai chấm vẫn là **workspace/repo thực** trên Bitbucket. Không chép nguyên các URL minh họa vào hệ thống công ty.

### 7.2. Đổi remote URL của repository đã clone

Nếu repo đã clone bằng địa chỉ mặc định:

```text
git@bitbucket.org:acme-engineering/checkout-api.git
```

Đứng trong **repo công việc** cần sửa và kiểm tra trước:

```bash
git status
git remote -v
```

Sau khi xác nhận URL đúng workspace và repo, thay remote `origin`:

```bash
git remote set-url origin git@bb-work:acme-engineering/checkout-api.git
git remote -v
git ls-remote origin
```

Với repo cá nhân, làm tương tự nhưng dùng `git@bb-personal:mai-labs/git-practice.git`. Lệnh `git remote set-url` chỉ thay **địa chỉ kết nối**, không đổi commit, nhánh, upstream hoặc quyền trên máy chủ.

Nếu có nhiều remote (ví dụ `origin` và `upstream`), kiểm tra từng URL; không giả định tất cả remote trong cùng repo phải dùng chung tài khoản.

### 7.3. Đặt danh tính tác giả commit theo từng repository

SSH key dùng để **xác thực kết nối**, còn metadata commit do `git config` điều khiển. Trong repo công việc:

```bash
git config --local user.name "Work Developer"
git config --local user.email "work@example.com"
git config --local user.name
git config --local user.email
```

Trong repo cá nhân:

```bash
git config --local user.name "Personal Developer"
git config --local user.email "personal@example.com"
```

Thay bằng tên/email hợp lệ theo chính sách. Cấu hình `--local` nằm trong repo cụ thể và có thể ghi đè cấu hình `--global`. Email ở commit nên phù hợp danh tính được nhóm chấp thuận, nhưng **việc đổi `user.email` không đổi tài khoản SSH** mà máy chủ nhận diện.

Nếu cần xác định giá trị đến từ file cấu hình Git nào:

```bash
git config --show-origin --get user.email
git config --show-origin --get user.name
```

## 8. Kiểm chứng tài khoản, quyền đọc và quyền ghi

Nên kiểm tra theo ba lớp: **cấu hình → xác thực → phân quyền repository**.

### 8.1. Kiểm chứng SSH alias

```bash
ssh -G bb-work
ssh -G bb-personal
```

Đối chiếu từng `identityfile` và `hostname`; nếu sai, sửa `~/.ssh/config` trước khi tiếp tục.

### 8.2. Kiểm chứng SSH đến Bitbucket

```bash
ssh -T git@bb-work
ssh -T git@bb-personal
```

Bitbucket Cloud có thể trả thông báo rằng bạn đã xác thực bằng SSH key và **không hỗ trợ shell tương tác**. Đọc **nội dung thông báo**, không suy luận chỉ từ exit code; máy chủ Git không cung cấp shell nên việc trả mã thoát khác 0 trong một số tình huống không đồng nghĩa sai khóa.

Thông báo thành công của `ssh -T` cũng **chưa chắc hiển thị rõ tên tài khoản** hoặc xác nhận quyền với repo. Nếu cần kiểm tra đã liên kết đúng tài khoản, đối chiếu public key trên trang SSH keys của từng tài khoản và thử truy cập một repository private mà tài khoản mong muốn có quyền.

### 8.3. Kiểm chứng quyền đọc repository

Trong bản clone công việc:

```bash
git remote -v
git ls-remote origin
```

Nếu `git ls-remote origin` trả danh sách ref/commit, bạn có thể đọc remote qua cấu hình hiện tại. Nếu lệnh thành công nhưng URL trỏ repo khác, đó **không phải** xác minh thành công cho repository mong muốn; cần đối chiếu remote với URL Clone trên Bitbucket.

Để phát hiện trường hợp tài khoản công việc đang được chọn sai, có thể thử:

```bash
git ls-remote git@bb-work:acme-engineering/checkout-api.git
git ls-remote git@bb-personal:mai-labs/git-practice.git
```

Chỉ dùng repo bạn được phép truy cập. Nếu hai tài khoản đều có quyền với cùng repo, lệnh đọc thành công chưa phân biệt được danh tính; hãy kiểm tra khóa đã đăng ký trên tài khoản và debug SSH theo phần 10.

### 8.4. Kiểm chứng quyền ghi một cách an toàn

Quyền đọc thành công **không chứng minh quyền push**. Trong repo demo mà bạn được cấp quyền tạo nhánh:

```bash
git switch -c test/ssh-account-check
```

Thêm một file ghi chú vô hại bằng trình soạn thảo, rồi:

```bash
git add ssh-account-check.md
git diff --cached
git commit -m "docs: verify SSH account routing"
git push -u origin test/ssh-account-check
```

Ví dụ giả định bạn đã tạo file `ssh-account-check.md` trước khi `git add` và Git identity đã được cấu hình. Xem nhánh trên Bitbucket; kiểm chứng workspace, tên repository và commit SHA. Nếu không đủ quyền push, **không** thử trên nhánh `main` được bảo vệ và không tìm cách bỏ qua branch restrictions; nhờ maintainer cấp quyền hợp lệ hoặc dùng repo sandbox.

### 8.5. Bảng kiểm tra kết quả

| Kiểm tra | Bằng chứng | Điều chưa thể kết luận |
| --- | --- | --- |
| `ssh -G bb-work` | Alias dùng đúng hostname/key | Key đã đăng ký hoặc có quyền repo. |
| `ssh-add -l` | Agent đang giữ khóa đã nạp | Git chắc chắn dùng đúng khóa hay tài khoản nào. |
| `ssh -T git@bb-work` | Máy chủ xác nhận cơ chế SSH | Có quyền push mọi repository. |
| `git ls-remote origin` | Có quyền đọc đúng remote nếu URL đã kiểm tra | Có quyền ghi nhánh. |
| `git push` vào nhánh thử nghiệm được phép | Có quyền ghi nhánh đó tại thời điểm thử | Có quyền bypass review/merge checks hoặc deploy. |

## 9. Bảo mật và vòng đời khóa SSH

Mỗi khóa mang một quyền truy cập thực tế. Với công việc DevOps, tác động có thể không dừng ở đọc mã: người có quyền push một số nhánh có thể kích hoạt CI, webhook hoặc quy trình phát hành. Vì vậy cần quản lý khóa theo vòng đời.

### 9.1. Nguyên tắc cơ bản

- **Một khóa cho một danh tính/mục đích rõ ràng:** Tách tài khoản công việc, cá nhân, và khi chính sách yêu cầu, tách thêm theo thiết bị. Không dùng chung một private key cho cả nhóm.
- **Passphrase và quyền file:** Bảo vệ private key trên đĩa; chỉ public key được đăng ký trên Bitbucket.
- **Quyền tài khoản tối thiểu:** SSH xác thực danh tính, còn quyền workspace/repository/branch cần được cấp theo vai trò thực sự.
- **Không đưa khóa vào Git:** Không commit `~/.ssh`, file private key, token, secret CI/CD hoặc bản sao lưu không mã hóa.
- **Xác minh remote trước push:** Đặc biệt khi đổi repo công ty sang repo cá nhân hoặc làm việc cho nhiều khách hàng.
- **Quản lý thiết bị:** Khóa màn hình, cập nhật SSH client và hệ điều hành; dùng trình quản lý khóa do tổ chức chấp thuận nếu có.
- **Không đánh đồng account key và deploy key:** Tự động hóa nên sử dụng phương thức xác thực riêng được quản lý và cấp quyền phù hợp, tránh phụ thuộc khóa cá nhân của nhân viên.

### 9.2. Luân chuyển khóa khi thay máy hoặc nghi lộ khóa

Quy trình chủ động:

1. Xác định những tài khoản và repo/tích hợp dùng khóa cũ.
2. Tạo cặp khóa mới với tên khác, bảo vệ bằng passphrase.
3. Đăng ký **public key mới** vào đúng tài khoản Bitbucket.
4. Cập nhật `IdentityFile` trong `~/.ssh/config` và nạp khóa mới vào agent.
5. Kiểm tra `ssh -T`, `git ls-remote` và thao tác Git được phép.
6. Gỡ **public key cũ** khỏi tài khoản Bitbucket; gỡ khỏi agent, xóa bản sao private key cũ theo chính sách bảo mật và xác minh không còn kết nối phụ thuộc khóa đó.
7. Cập nhật hồ sơ thiết bị/ownership và ghi nhận ngày luân chuyển theo quy định tổ chức.

Nếu nghi private key bị lộ, **thu hồi khóa bị ảnh hưởng ngay** theo quy trình sự cố, sau đó phát hành khóa mới và kiểm tra nhật ký/sự kiện liên quan; không trì hoãn thu hồi chỉ để bảo đảm thuận tiện. Việc gỡ một khóa khỏi ssh-agent **không thu hồi quyền trên Bitbucket** nếu public key tương ứng vẫn được đăng ký.

### 9.3. Khi rời dự án hoặc chuyển công ty

Người quản trị workspace hoặc tài khoản cần thu hồi quyền repository và vô hiệu hóa các khóa/tài khoản không còn được phép truy cập. Với dự án dùng khóa cá nhân làm đầu vào CI/CD, phải **thay thế phương thức xác thực của pipeline** trước hoặc trong quá trình bàn giao đã được phê duyệt, kiểm thử lại runner/webhook/deployment và thu hồi khóa cũ.

Không chuyển quyền bằng cách gửi private key cho người kế nhiệm. Người nhận nên có danh tính và khóa riêng có thể kiểm toán.

## 10. Khắc phục lỗi thường gặp

### 10.1. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `Permission denied (publickey)` | Sai alias/key, public key chưa đăng ký, agent không có khóa cần dùng, hoặc SSH client khác cấu hình | Kiểm tra `ssh -G`, key trong Bitbucket, `ssh-add -l`, `ssh -T`; xác minh đang dùng đúng client. |
| `Too many authentication failures` | SSH đưa ra quá nhiều khóa trước khi chọn đúng | Đặt `IdentityFile` và `IdentitiesOnly yes` cho từng alias, kiểm tra thứ tự config. |
| `Could not open a connection to your authentication agent` | Agent chưa chạy hoặc terminal trỏ sai agent | Khởi động/kiểm tra agent phù hợp với hệ điều hành và cùng SSH client. |
| `No such identity` | Đường dẫn `IdentityFile` sai hoặc file không tồn tại | Kiểm tra tên và vị trí private key; không dùng file có đuôi `.pub` làm IdentityFile. |
| `Repository not found` hoặc `403` | SSH có thể xác thực nhưng tài khoản không có quyền hoặc sai workspace/slug | Xem URL Clone, kiểm tra tài khoản sở hữu key, quyền repo và trạng thái private. |
| `Host key verification failed` | Known hosts thiếu, fingerprint chưa được tin cậy hoặc đã đổi | Xác minh fingerprint bằng nguồn tin cậy, xử lý thay đổi hợp lệ; không tắt kiểm tra host key. |
| Push sang tài khoản không mong muốn | Remote còn dùng `git@bitbucket.org` hoặc gắn nhầm alias | Kiểm tra `git remote -v`, sửa đúng URL cho repo trước khi push. |
| Commit hiển thị email cá nhân trong repo công việc | `user.email` local/global không đúng | Cấu hình `git config --local user.email` cho repo; xác thực SSH là vấn đề khác. |
| SSH từ terminal chạy được nhưng IDE thất bại | IDE gọi chương trình SSH, config hoặc agent khác | Kiểm tra SSH client được Git/IDE sử dụng và đường dẫn `~/.ssh/config`. |
| Push bị từ chối do branch restriction | Có quyền repo nhưng không có quyền push nhánh đích | Tạo feature branch và PR theo chính sách, không force push vào nhánh chính. |
| Key đã được sử dụng ở tài khoản khác | Dùng lại public key khi đăng ký nhiều danh tính | Đảm bảo cặp khóa độc lập và đăng ký với đúng tài khoản. |

### 10.2. Chẩn đoán có hệ thống, hạn chế lộ thông tin

Trong repo đang gặp lỗi:

```bash
git remote -v
git config --show-origin --get user.email
git branch --show-current
ssh -G bb-work
ssh-add -l
ssh -T git@bb-work
git ls-remote origin
```

Nếu vẫn lỗi, dùng chế độ debug **trong môi trường tin cậy**:

```bash
ssh -vT git@bb-work
```

Tìm các dòng nói về file khóa được thử và cơ chế xác thực. Khi nhờ hỗ trợ, chỉ chia sẻ đoạn log cần thiết và **che username, đường dẫn cá nhân, tên repo, IP nội bộ, token hoặc thông tin nhạy cảm**. Debug SSH thông thường không in private key, nhưng log có thể chứa metadata hạ tầng cần được bảo vệ.

Trên Windows, kiểm tra Git có bị cấu hình dùng SSH client khác không:

```bash
git config --show-origin --get core.sshCommand
```

Nếu Git Bash và PowerShell có kết quả khác, kiểm tra chương trình `ssh` được ưu tiên trong `PATH` và trạng thái agent tương ứng. **Không xóa hàng loạt SSH config hoặc thay biến môi trường toàn máy** chỉ để xử lý một repo; ưu tiên sửa alias/remote hoặc cấu hình client ở phạm vi cần thiết.

### 10.3. Quy trình quyết định nhanh

```mermaid
flowchart TD
    A["Git push/fetch lỗi"] --> B{"URL origin dùng<br/>đúng alias?"}
    B -- "Không" --> C["Đối chiếu URL Clone<br/>và sửa remote có chủ đích"]
    C --> B
    B -- "Có" --> D{"ssh -G trỏ<br/>đúng IdentityFile?"}
    D -- "Không" --> E["Sửa ~/.ssh/config,<br/>kiểm tra quyền file"]
    E --> D
    D -- "Có" --> F{"ssh -T xác thực?"}
    F -- "Không" --> G["Kiểm tra key trên<br/>tài khoản và ssh-agent"]
    G --> F
    F -- "Có" --> H{"git ls-remote<br/>đúng repo thành công?"}
    H -- "Không" --> I["Kiểm tra workspace,<br/>slug và quyền đọc"]
    H -- "Có" --> J["Kiểm tra quyền ghi,<br/>branch restrictions, PR"]
```

## 11. Tình huống thực tế: quản lý công việc và dự án cá nhân

### Bối cảnh

Mai có tài khoản công việc với repo private `acme-engineering/checkout-api` và tài khoản cá nhân với repo private `mai-labs/git-practice`. Cả hai đều ở Bitbucket Cloud. Máy của Mai đang có khóa mặc định `id_ed25519` được đăng ký với tài khoản cá nhân. Khi Mai clone repo công việc bằng `git@bitbucket.org:acme-engineering/checkout-api.git`, SSH có thể chọn khóa cá nhân và báo không có quyền.

### Cách giải quyết

1. Mai giữ khóa cá nhân hiện có và tạo **cặp khóa công việc mới** `id_ed25519_bb_work`.
2. Mai đăng ký public key mới vào tài khoản công việc đúng quy trình.
3. Mai khai báo `bb-work` dùng `id_ed25519_bb_work`, `bb-personal` dùng khóa cá nhân tương ứng trong SSH config.
4. Mai chỉnh URL remote của repo công việc thành `git@bb-work:acme-engineering/checkout-api.git`.
5. Mai chạy `ssh -G bb-work`, `ssh -T git@bb-work`, `git ls-remote origin` và đối chiếu quyền trên Bitbucket.
6. Mai đặt `user.name`, `user.email` ở phạm vi repo để commit công việc có metadata đúng.
7. Khi muốn đóng góp mã, Mai tạo branch tính năng và PR theo branch restrictions, merge checks của workspace.

Kết quả mong muốn là hai repo có **hai cặp khóa độc lập**, URL remote phân biệt rõ, quyền ghi chỉ dùng ở repo được cấp phép. Việc repo dùng Bitbucket Pipelines không làm thay đổi yêu cầu xác thực Git; pipeline có danh tính/quyền và bí mật được quản trị riêng.

## 12. Bài thực hành

**Bối cảnh:** Bạn được cấp hai tài khoản Bitbucket demo hoặc hai môi trường thử nghiệm hợp lệ, mỗi tài khoản có một repository private riêng. Mục tiêu là clone và truy cập từng repo bằng đúng khóa, không làm thay đổi quyền nhánh chính.

### Phần A — Thiết lập danh tính

1. Kiểm tra `git --version`, `ssh -V`, nội dung cấu hình SSH và danh sách khóa hiện có **mà không in private key**.
2. Tạo hai cặp khóa Ed25519 đặt tên riêng, có passphrase.
3. Đăng ký đúng từng public key với tài khoản Bitbucket dự định; ghi lại nhãn và fingerprint khóa công khai nếu cần đối chiếu.
4. Viết `~/.ssh/config` với alias `bb-work` và `bb-personal`; dùng `ssh -G` kiểm tra đường dẫn IdentityFile.
5. Khởi động hoặc dùng agent hiện có, nạp các khóa và kiểm tra bằng `ssh-add -l`.

### Phần B — Kết nối Git

1. Clone repository công việc bằng URL chứa `bb-work`.
2. Clone repository cá nhân bằng URL chứa `bb-personal`.
3. Trong từng repo, đối chiếu `git remote -v` và `git ls-remote origin`.
4. Thiết lập `git config --local user.name`, `user.email` phù hợp cho từng repo.
5. Nếu được cấp quyền ghi, tạo một nhánh thử nghiệm, thêm file Markdown vô hại, commit và push; chỉ mở PR vào nhánh chính theo chính sách.

### Phần C — Xử lý một lỗi mô phỏng

Giả sử repo công việc đang có remote:

```text
origin  git@bitbucket.org:acme-engineering/checkout-api.git (fetch)
origin  git@bitbucket.org:acme-engineering/checkout-api.git (push)
```

Hãy giải thích vì sao remote này **không đảm bảo** chọn khóa công việc trong cấu hình có hai alias. Đưa ra lệnh chỉnh remote và bộ lệnh xác minh tiếp theo, không thực sự push vào repo công ty nếu không có quyền.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng phù hợp |
| --- | --- |
| Key tách biệt | Hai public key được đăng ký đúng tài khoản; không chia sẻ private key. |
| Alias rõ ràng | `ssh -G` của mỗi alias hiển thị đúng `HostName` và `IdentityFile`. |
| Agent hoạt động | `ssh-add -l` có thể liệt kê fingerprint khóa đã nạp (khi có sử dụng agent). |
| Đúng remote | `git remote -v` thể hiện alias mong muốn và workspace/repo thực. |
| Quyền đọc | `git ls-remote origin` thành công trên repo người học được cấp phép. |
| Quyền ghi (nếu được phép) | Nhánh test và commit xuất hiện trên đúng repo, không bypass quyền nhánh chính. |
| Metadata commit | `user.name`/`user.email` được cấu hình riêng theo repo. |
| Bảo mật | Bằng chứng nộp không chứa private key, passphrase hoặc token. |

Nếu chỉ có **một tài khoản Bitbucket**, người học vẫn có thể dựng ví dụ `~/.ssh/config` và phân tích luồng định tuyến, nhưng không thể chứng minh thực tế việc xác thực bằng **hai tài khoản khác nhau**. Hãy ghi rõ giới hạn đó trong kết quả thực hành, không tạo tài khoản trái chính sách tổ chức.

## 13. Câu hỏi tự kiểm tra

**1. Vì sao có hai tài khoản trên cùng `bitbucket.org` vẫn cần Host alias?**  
Vì tên miền máy chủ không phân biệt tài khoản. Alias cho phép chọn đúng IdentityFile theo từng remote URL.

**2. `IdentityFile` phải trỏ tới file nào?**  
Private key trên máy (ví dụ `id_ed25519_bb_work`), **không phải** file `.pub`. File `.pub` được đăng ký trên Bitbucket.

**3. `IdentitiesOnly yes` giúp gì khi agent có nhiều khóa?**  
Nó giới hạn các danh tính SSH đưa ra cho máy chủ theo cấu hình, giảm việc thử nhầm khóa hoặc chạm giới hạn xác thực.

**4. `ssh-add -l` có thể chứng minh account nào sẽ được Bitbucket dùng không?**  
Không. Nó liệt kê các khóa được nạp trong agent. Cần kiểm tra alias/IdentityFile, tài khoản đăng ký public key và quyền đối với repo.

**5. Vì sao đã `ssh -T` thành công nhưng `git push` vẫn bị từ chối?**  
SSH chỉ xác thực; quyền ghi repository và branch restrictions/merge checks là lớp kiểm soát khác.

**6. Đặt `git config --local user.email` có thay SSH account không?**  
Không. Cấu hình đó chỉ điều khiển metadata commit. SSH account phụ thuộc vào khóa và cách máy chủ ánh xạ public key.

**7. Nếu cần đổi khóa công việc, có nên xóa khóa cũ trước khi thử khóa mới không?**  
Trong luân chuyển có kế hoạch, thường thêm và xác minh khóa mới rồi thu hồi khóa cũ. Nếu khóa cũ nghi bị lộ, ưu tiên thu hồi ngay theo quy trình ứng phó sự cố.

**8. Vì sao không nên dùng khóa SSH cá nhân làm credential chung cho Bitbucket Pipelines hoặc runner?**  
Vì quyền tự động hóa sẽ phụ thuộc một cá nhân, khó quản trị và thu hồi; nên sử dụng phương thức truy cập dành cho tích hợp được tổ chức phê duyệt và hạn chế quyền.

## Tóm tắt

Khi quản lý nhiều tài khoản Bitbucket trên cùng máy, cần tách **cặp khóa SSH**, định nghĩa **Host alias trong `~/.ssh/config`**, quản lý phiên khóa với **ssh-agent** và đặt **Git remote URL** dùng đúng alias. Sau khi xác thực, phải kiểm tra quyền truy cập ở cấp workspace/repository/branch và cấu hình `user.name`/`user.email` riêng cho metadata commit. Thực hiện các bước kiểm tra này trước khi push mã giúp tránh nhầm tài khoản, giữ khả năng truy vết và bảo vệ quy trình cộng tác, code review cùng CI/CD của nhóm.
