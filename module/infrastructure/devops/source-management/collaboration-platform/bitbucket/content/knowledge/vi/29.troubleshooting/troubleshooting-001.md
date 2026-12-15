# Chẩn đoán SSH Permission denied và khóa không đúng tài khoản

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi SSH authentication, lỗi quyền repository, lỗi host-key verification và lỗi quyền ghi file trên máy local.
2. Đọc SSH clone URL của Bitbucket Data Center và xác định đúng hostname, SSH port, project key, repository slug và SSH user.
3. Kiểm tra SSH keys trên máy, fingerprint, file permissions và trạng thái `ssh-agent`.
4. Xác định private key nào thực sự được SSH client gửi tới Bitbucket bằng verbose logging.
5. Gắn đúng public key vào đúng tài khoản Bitbucket; hiểu vì sao khóa cá nhân và access key dùng cho hệ thống có phạm vi khác nhau.
6. Cấu hình nhiều SSH identities trên cùng máy bằng `~/.ssh/config` và host aliases.
7. Phân biệt SSH authentication với Git commit author (`user.name`, `user.email`) và quyền read/write của repository.
8. Chẩn đoán cấu hình SSH trên Windows, Git Bash, macOS, Linux, Sourcetree và CI runners.
9. Xây dựng runbook an toàn, thu thập log cần thiết và kiểm thử lại bằng Git command thực tế.

Bài học thuộc chương **Xử lý sự cố** của mô-đun **COLLABORATION_BITBUCKET**. Bitbucket cho phép developer dùng SSH keys để clone, fetch và push Git repositories. Lỗi `Permission denied (publickey)` thường xuất hiện khi SSH server không chấp nhận key được client đưa ra. Một nguyên nhân dễ bị bỏ sót là máy đang chọn key của tài khoản Bitbucket khác, nhất là khi developer dùng đồng thời tài khoản công ty và tài khoản cá nhân.

> **Phạm vi chính:** Bài học tập trung vào Bitbucket Data Center. URL, hostname và port phải lấy từ nút **Clone → SSH** của đúng repository. Ví dụ dùng port `7999` chỉ là mặc định thường gặp, không phải giá trị bắt buộc. Bitbucket Cloud dùng hostname khác; không sao chép URL Cloud vào cấu hình Data Center hoặc ngược lại.

## 1. Hiểu đúng thông báo lỗi

### 1.1. `Permission denied (publickey)`

Ví dụ:

```text
git pull
git@bitbucket.example.com: Permission denied (publickey).
fatal: Could not read from remote repository.
Please make sure you have the correct access rights
and the repository exists.
```

SSH client đã kết nối tới SSH service nhưng không hoàn thành được public-key authentication. Có thể xảy ra một trong các tình huống:

- Client không tìm thấy private key.
- Client không nạp private key vào `ssh-agent`.
- Client đang gửi key của tài khoản khác.
- Public key tương ứng chưa được thêm vào tài khoản Bitbucket đúng.
- Key đã hết hạn, bị thu hồi hoặc không còn được policy của administrator chấp nhận.
- SSH server không nhận key do thuật toán/chữ ký không tương thích.
- SSH agent có key nhưng không thể ký bằng private key.
- Remote URL trỏ nhầm host, port hoặc SSH endpoint.

Lỗi này **chưa chứng minh** rằng repository không tồn tại. Trước hết cần xác định key có được gửi và Bitbucket có chấp nhận key đó không.

### 1.2. Phân biệt authentication và authorization

Hai giai đoạn này thường bị nhầm:

| Giai đoạn | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| **Authentication** | Bạn đang kết nối với tư cách tài khoản nào? | `Permission denied (publickey)` |
| **Authorization** | Tài khoản đó có quyền thực hiện thao tác trên repository không? | Không có quyền đọc, push bị từ chối, branch permission từ chối |

SSH key cá nhân được gắn vào tài khoản Bitbucket. Khi key được chấp nhận, Bitbucket xác định tài khoản tương ứng và áp dụng quyền của tài khoản đó. Nếu key của tài khoản cá nhân được dùng trong repository công ty, kết nối có thể xác thực thành công nhưng tài khoản cá nhân không có quyền đọc repository.

### 1.3. Các lỗi gần giống nhưng cần xử lý khác

| Thông báo | Lớp lỗi cần kiểm tra trước |
| --- | --- |
| `Permission denied (publickey)` | SSH identity, agent, key registration, SSH endpoint |
| `Connection refused` | Host/port, SSH service, load balancer hoặc port forwarding |
| `Connection timed out` | DNS, firewall, route, network policy |
| `Host key verification failed` | Server host key trong `known_hosts` |
| `Repository not found` hoặc không thể truy cập repository sau khi xác thực | URL/project/repository path và quyền |
| Push bị từ chối vì branch restriction | Branch permissions, merge policy hoặc hook |
| `Permission denied` khi tạo thư mục/file local | Quyền ghi trên filesystem của máy developer |

Không sửa SSH keys khi lỗi thực tế là local folder permission, host-key mismatch hoặc branch restriction.

### 1.4. Sơ đồ luồng xác thực

```mermaid
flowchart TD
    A["Git chạy clone/fetch/push"] --> B["Đọc remote URL"]
    B --> C["SSH chọn host, port, user và IdentityFile"]
    C --> D["SSH agent / private key ký challenge"]
    D --> E["Bitbucket SSH service kiểm tra public key"]
    E --> F{"Key được chấp nhận?"}
    F -- "No" --> G["Permission denied (publickey)<br/>Kiểm tra key, agent, tài khoản, endpoint"]
    F -- "Yes" --> H["Bitbucket ánh xạ key tới user/access key"]
    H --> I{"Có quyền thao tác?"}
    I -- "No" --> J["Authorization / repository permission denied"]
    I -- "Yes" --> K["Git operation tiếp tục"]
```

## 2. Xác định đúng Bitbucket và SSH endpoint

### 2.1. Lấy URL từ repository

Trong Bitbucket Data Center:

1. Mở đúng project.
2. Mở đúng repository.
3. Chọn **Clone**.
4. Chọn tab **SSH**.
5. Sao chép URL do Bitbucket cung cấp.

Ví dụ URL Data Center:

```text
ssh://git@bitbucket.example.com:7999/PLATFORM/service-api.git
```

Đọc URL:

| Thành phần | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| Scheme | `ssh://` | Dùng SSH |
| SSH user | `git` | User cố định của SSH Git endpoint, không phải username cá nhân |
| Host | `bitbucket.example.com` | SSH base URL của instance |
| Port | `7999` | Port SSH do administrator cấu hình |
| Project key | `PLATFORM` | Project chứa repository |
| Repository slug | `service-api.git` | Repository cần truy cập |

Trong Bitbucket Data Center, URL clone thường dùng `git` làm SSH user. **Không thay `git` bằng username đăng nhập Bitbucket của bạn.** Bitbucket nhận diện tài khoản thông qua public key được gửi lên, không phải bằng cách điền tên tài khoản người dùng vào phần SSH user.

### 2.2. Port mặc định và port forwarding

Port `7999` thường được dùng trong ví dụ Data Center. Administrator có thể:

- Cấu hình port SSH khác.
- Công bố SSH qua load balancer.
- Forward port `22` bên ngoài tới port SSH nội bộ `7999`.
- Đặt SSH base URL riêng, khác hostname của Bitbucket web UI.

Nếu bên ngoài dùng port `22` được forward tới Bitbucket, URL có thể không chứa `:7999`. Hãy dùng chính xác URL từ **Clone → SSH**, không tự đoán port.

### 2.3. SSH server của Bitbucket không phải OpenSSH trên máy chủ Linux

Bitbucket Data Center sử dụng SSH server tích hợp dựa trên Apache Mina SSHD cho Git hosting. SSH server này không xác thực theo user account của hệ điều hành trên host chạy Bitbucket và không cấp shell tương tác thông thường. Nó chỉ cho phép một số lệnh Git được hỗ trợ.

Vì vậy:

- `git` trong URL không phải tài khoản Linux cần tạo trên server.
- Không sửa `/etc/passwd` hoặc `authorized_keys` của Linux host để xử lý SSH user keys của Bitbucket.
- Không dùng `ssh bitbucket-host` với kỳ vọng nhận shell.
- Việc bật SSH access và SSH port/base URL là cấu hình của administrator trong Bitbucket.

### 2.4. Bitbucket Cloud khác Data Center

| Nền tảng | SSH endpoint thường gặp | Ghi chú |
| --- | --- | --- |
| Bitbucket Data Center | Hostname/port do instance công bố, ví dụ `bitbucket.example.com:7999` | Lấy URL từ Clone → SSH |
| Bitbucket Cloud | `bitbucket.org` hoặc endpoint SSH Cloud được Atlassian hướng dẫn | Không dùng port/host Data Center |

Nếu đang xử lý Bitbucket Cloud, tham khảo hướng dẫn Cloud riêng. Các bước inventory key, agent và host alias vẫn tương tự, nhưng không dùng ví dụ URL Data Center trong bài này.

## 3. Thu thập thông tin trước khi sửa

Không bắt đầu bằng việc tạo key mới hoặc xóa toàn bộ SSH keys. Trước tiên ghi lại trạng thái hiện tại.

### 3.1. Kiểm tra remote URL

Trong thư mục repository:

```bash
git remote -v
git remote get-url origin
git config --show-origin --get core.sshCommand
```

Kiểm tra:

- `origin` có trỏ đúng Bitbucket instance không?
- URL dùng SSH hay HTTPS?
- Hostname và port có giống URL từ Clone → SSH không?
- Project key và repository slug có chính xác không?
- `core.sshCommand` có override SSH client hoặc IdentityFile không?

Nếu remote URL là `https://...`, các lệnh SSH key sẽ không tác động tới kết nối Git đó.

### 3.2. Kiểm tra SSH client

Linux/macOS/Git Bash:

```bash
ssh -V
which ssh
which git
```

Windows PowerShell:

```powershell
ssh -V
where.exe ssh
where.exe git
```

Nếu có nhiều bản OpenSSH, Git for Windows, PuTTY/Plink hoặc SSH client tích hợp trong IDE, ghi rõ công cụ nào Git đang gọi. Terminal và Sourcetree có thể dùng hai SSH clients khác nhau.

### 3.3. Kiểm tra các biến môi trường SSH/Git

Linux/macOS/Git Bash:

```bash
printf '%s\n' "$GIT_SSH"
printf '%s\n' "$GIT_SSH_COMMAND"
printf '%s\n' "$SSH_AUTH_SOCK"
```

Windows PowerShell:

```powershell
$env:GIT_SSH
$env:GIT_SSH_COMMAND
$env:SSH_AUTH_SOCK
```

Các biến này có thể làm Git dùng SSH client hoặc agent khác với dự kiến. Ghi lại giá trị trước khi thay đổi. Không đặt `GIT_SSH` thành đường dẫn của một file key; biến này trỏ tới SSH executable/wrapper, còn private key được chọn bằng SSH config hoặc `-i`.

### 3.4. Kiểm tra key files và fingerprint

Linux/macOS/Git Bash:

```bash
ls -la ~/.ssh
ssh-keygen -lf ~/.ssh/id_ed25519_work.pub
```

Windows PowerShell:

```powershell
Get-ChildItem "$env:USERPROFILE\.ssh"
ssh-keygen -lf "$env:USERPROFILE\.ssh\id_ed25519_work.pub"
```

Fingerprint SHA-256 giúp nhận diện key mà không cần chia sẻ nội dung private key. So sánh fingerprint của file `.pub` với fingerprint được hiển thị trong Bitbucket profile hoặc danh sách access keys.

### 3.5. Không gửi private key cho người khác

Trong cặp key:

- `id_ed25519_work` là **private key**: giữ bí mật trên máy/secret store.
- `id_ed25519_work.pub` là **public key**: có thể đăng ký trong Bitbucket.

Chỉ copy nội dung file `.pub` vào Bitbucket. Không gửi private key qua email, chat, ticket, repository, wiki hoặc log. Khi chia sẻ log SSH để nhờ hỗ trợ, rà soát và che hostname nội bộ, username, đường dẫn cá nhân, IP và thông tin nhạy cảm theo chính sách tổ chức.

## 4. Kiểm tra SSH agent và key được nạp

### 4.1. Liệt kê identities trong agent

Linux/macOS/Git Bash:

```bash
ssh-add -l
ssh-add -L
```

Windows PowerShell:

```powershell
Get-Service ssh-agent
ssh-add -l
ssh-add -L
```

- `ssh-add -l` liệt kê fingerprint của các key đã nạp.
- `ssh-add -L` hiển thị public keys mà agent có thể cung cấp.
- Nếu không có key, SSH client có thể thử các file mặc định trong `~/.ssh` hoặc những file được khai báo trong config.
- Nếu xuất hiện `Could not open a connection to your authentication agent`, agent chưa chạy hoặc shell không được nối với agent đó.

Không cần nạp tất cả private keys vào agent. Khi máy có nhiều identities, chỉ nạp các key cần dùng và cấu hình SSH chọn key chính xác.

### 4.2. Nạp đúng private key

Linux/macOS/Git Bash:

```bash
ssh-add ~/.ssh/id_ed25519_work
ssh-add -l
```

Windows PowerShell:

```powershell
ssh-add "$env:USERPROFILE\.ssh\id_ed25519_work"
ssh-add -l
```

Thay đường dẫn bằng private key thực tế. Nếu key có passphrase, nhập passphrase tại prompt của agent.

Trên Windows, OpenSSH Authentication Agent có thể cần được bật bởi administrator hoặc theo chính sách endpoint của tổ chức. Nếu đang dùng Pageant/Plink, phải bảo đảm Git thực sự sử dụng PuTTY toolchain đó; nạp key vào OpenSSH agent không tự động làm Pageant nhận key.

### 4.3. Kiểm tra agent có thể ký bằng key

Một dòng verbose như:

```text
Offering public key: /home/developer/.ssh/id_ed25519_work
Server accepts key: ...
Agent admitted failure to sign using the key.
```

cho biết server nhận diện public key nhưng client/agent không hoàn tất được thao tác ký. Kiểm tra:

- Private key có còn tồn tại và đọc được không?
- Agent đang giữ identity tương ứng hay chỉ có public key?
- Key có cần passphrase hoặc xác nhận phần cứng không?
- Có agent cũ, agent forwarding hoặc key manager khác đang can thiệp không?
- Terminal và IDE có dùng cùng `SSH_AUTH_SOCK`/agent không?

Với key dựa trên hardware authenticator, xác nhận thao tác chạm/hiện diện theo yêu cầu của key. Một số loại hardware key cần Bitbucket và OpenSSH phiên bản tương thích.

### 4.4. Kiểm tra private key file permissions

Trên Linux/macOS, private key thường cần chỉ cho owner đọc:

```bash
chmod 600 ~/.ssh/id_ed25519_work
```

Nếu OpenSSH báo private key permissions quá mở, client có thể từ chối sử dụng key. Không áp dụng lệnh `chmod` lên file public key để giải quyết lỗi xác thực.

Trên Windows, mở Properties → Security của private key và bảo đảm chỉ user phù hợp, SYSTEM và Administrators có quyền truy cập cần thiết. Không cấp quyền đọc cho Everyone/Users.

### 4.5. Agent nhiều key có thể khiến client gửi sai identity

Khi agent giữ nhiều identities, SSH có thể thử nhiều key theo thứ tự. Bitbucket có thể nhận một key hợp lệ nhưng key đó thuộc tài khoản không có quyền vào repository.

Đọc log để tìm:

```text
Offering public key: ...
Offering public key: ...
Offering public key: ...
```

Đừng chỉ kiểm tra rằng “một key đã được nạp”. Hãy xác định **fingerprint của key thực sự được offer** và đối chiếu với tài khoản mong muốn.

## 5. Đăng ký public key vào đúng tài khoản Bitbucket

### 5.1. Personal SSH key gắn với một tài khoản

Trong Bitbucket Data Center, personal SSH key được gắn vào tài khoản Bitbucket và sử dụng quyền của tài khoản đó. Administrator phải bật SSH access cho Git repositories trước khi người dùng có thể dùng SSH.

Quy trình:

1. Tạo hoặc chọn một key pair riêng cho tài khoản công ty.
2. Lấy fingerprint của public key.
3. Đăng nhập Bitbucket bằng đúng tài khoản công ty.
4. Mở profile/account settings.
5. Chọn **SSH keys → Add key**.
6. Dán toàn bộ nội dung file public key (`.pub`).
7. Đặt label rõ ràng, ví dụ `Work laptop - Windows`.
8. Kiểm tra expiry theo chính sách của administrator.
9. So sánh fingerprint sau khi lưu.

Nếu đã thêm key nhưng SSH vẫn xác thực bằng tài khoản khác, kiểm tra fingerprint của key được offer và danh sách key trên đúng profile.

### 5.2. Personal key và system access key không dùng thay nhau

Bitbucket Data Center có hai mục đích key khác nhau:

| Loại key | Gắn với | Phạm vi/permission |
| --- | --- | --- |
| **Personal SSH key** | Tài khoản người dùng | Kế thừa quyền project/repository của user đó |
| **Project access key** | Một project | Quyền được cấp cho hệ thống trên các repository trong project |
| **Repository access key** | Một repository | Quyền được cấp cho hệ thống trên repository đó |

Project/repository access key có thể được cấu hình **Read** hoặc **Read/Write**. Đây là key dùng cho hệ thống như build/deploy server, không phải identity cá nhân. Một key đã được dùng làm personal key không thể đồng thời tái sử dụng làm project/repository access key, và ngược lại.

### 5.3. Chọn đúng loại key theo tình huống

- Developer làm việc tương tác hằng ngày: dùng personal SSH key.
- CI job chỉ cần clone/fetch: cân nhắc system access key với Read permission.
- CI/deployment cần push/tag: chỉ cấp Read/Write khi thật sự cần.
- Không dùng personal private key của nhân viên làm credential dài hạn cho build server.
- Không cấp Read/Write chỉ để “thử cho chạy”; bắt đầu với quyền tối thiểu.

### 5.4. Kiểm tra key đã bị đăng ký ở nơi khác

Bitbucket có thể từ chối public key đã được gán cho một tài khoản hoặc access key khác. Nếu gặp thông báo key đã được đăng ký:

1. Không cố dùng cùng private key cho nhiều identities.
2. Xác định owner hiện tại bằng fingerprint và quản trị viên.
3. Nếu cần identity riêng, tạo key pair mới cho tài khoản/hệ thống mới.
4. Không xóa key cũ khi chưa xác định pipeline, deploy job hoặc máy khác đang sử dụng nó.

### 5.5. Kiểm tra quyền repository sau khi xác thực

Khi SSH key đã được Bitbucket nhận:

- Xác minh tài khoản được ánh xạ đúng.
- Kiểm tra repository membership/project permissions.
- Với clone/fetch, xác minh quyền Read.
- Với push, xác minh quyền Write và branch permissions.
- Nếu dùng system access key, kiểm tra Read hay Read/Write đã được cấp.
- Kiểm tra project/repository key có bị administrator giới hạn quản lý hay hết hạn không.

Không cấp quyền admin để sửa lỗi SSH. Chỉ cấp quyền tối thiểu đủ cho thao tác cần làm.

## 6. Cấu hình nhiều tài khoản bằng SSH host aliases

### 6.1. Tình huống thường gặp

Một developer dùng cùng máy cho:

- Tài khoản Bitbucket công ty: `developer@company.example`.
- Tài khoản Bitbucket cá nhân: `developer@personal.example`.

Nếu cả hai key cùng được nạp mà không có quy tắc chọn key, SSH có thể gửi nhầm identity. Git commit author vẫn có thể đúng email công ty trong khi SSH authentication lại dùng key cá nhân.

### 6.2. Tạo key riêng cho từng tài khoản

Linux/macOS/Git Bash:

```bash
ssh-keygen -t ed25519 -C "developer@company.example" \
  -f ~/.ssh/id_ed25519_bitbucket_work

ssh-keygen -t ed25519 -C "developer@personal.example" \
  -f ~/.ssh/id_ed25519_bitbucket_personal
```

Windows PowerShell có thể dùng cùng `ssh-keygen` với đường dẫn Windows:

```powershell
ssh-keygen -t ed25519 -C "developer@company.example" -f "$env:USERPROFILE\.ssh\id_ed25519_bitbucket_work"
ssh-keygen -t ed25519 -C "developer@personal.example" -f "$env:USERPROFILE\.ssh\id_ed25519_bitbucket_personal"
```

Đăng ký file `.pub` tương ứng vào đúng Bitbucket account. Giữ private keys trên máy và đặt passphrase theo chính sách bảo mật.

### 6.3. Cấu hình `~/.ssh/config`

Ví dụ cho một Bitbucket Data Center host, port SSH `7999`:

```sshconfig
Host bitbucket-work
    HostName bitbucket.example.com
    User git
    Port 7999
    IdentityFile ~/.ssh/id_ed25519_bitbucket_work
    IdentitiesOnly yes

Host bitbucket-personal
    HostName bitbucket.example.com
    User git
    Port 7999
    IdentityFile ~/.ssh/id_ed25519_bitbucket_personal
    IdentitiesOnly yes
```

Ý nghĩa:

- `Host`: nickname do developer tự đặt.
- `HostName`: hostname SSH thật của Bitbucket.
- `User git`: user của Git SSH endpoint.
- `Port`: port SSH thực tế do administrator công bố.
- `IdentityFile`: private key dành riêng cho identity đó.
- `IdentitiesOnly yes`: yêu cầu SSH ưu tiên identities được khai báo thay vì thử mọi key agent đang giữ.

Trên Windows, file thường ở `C:\Users\<username>\.ssh\config`. Đường dẫn `IdentityFile` có thể dùng dạng `C:/Users/<username>/.ssh/id_ed25519_bitbucket_work`.

### 6.4. Dùng alias trong Git remote

Với tài khoản công ty:

```bash
git clone ssh://git@bitbucket-work:7999/PLATFORM/service-api.git
```

Với tài khoản cá nhân:

```bash
git clone ssh://git@bitbucket-personal:7999/PERSONAL/demo.git
```

Nếu repository đã clone, cập nhật remote bằng URL tương ứng:

```bash
git remote set-url origin \
  ssh://git@bitbucket-work:7999/PLATFORM/service-api.git
git remote -v
```

Trong ví dụ, `bitbucket-work` là alias từ SSH config; Bitbucket vẫn nhận hostname thật `bitbucket.example.com`.

### 6.5. Kiểm tra SSH config được áp dụng

```bash
ssh -G bitbucket-work
```

Kiểm tra các giá trị đã resolve:

- `hostname`
- `user`
- `port`
- `identityfile`
- `identitiesonly`

Nếu giá trị không như mong đợi, kiểm tra thứ tự các block `Host`, wildcard `Host *`, `Include` và file config đang được SSH client sử dụng.

### 6.6. `git config user.name` không chọn SSH account

Ví dụ:

```bash
git config user.name "Developer Company"
git config user.email "developer@company.example"
```

Hai giá trị này xác định author/committer metadata của commit. Chúng **không chọn private key**, không thay đổi SSH identity và không đăng nhập vào Bitbucket bằng tài khoản có email tương ứng.

Để chọn SSH identity, dùng SSH config, `IdentityFile`, `IdentitiesOnly` hoặc `core.sshCommand` theo từng repository.

## 7. Kiểm tra kết nối bằng một key cụ thể

### 7.1. Thử SSH trực tiếp

Với Bitbucket Data Center port `7999`:

```bash
ssh -vvv -T \
  -p 7999 \
  -i ~/.ssh/id_ed25519_bitbucket_work \
  -o IdentitiesOnly=yes \
  git@bitbucket.example.com
```

Thay host, port và đường dẫn private key theo SSH URL của repository. Lệnh này:

- Bỏ qua việc Git chọn remote trong repository hiện tại.
- Chỉ định private key cụ thể bằng `-i`.
- Giới hạn SSH vào identity được chỉ định bằng `IdentitiesOnly=yes`.
- Bật verbose logging bằng `-vvv`.
- Không yêu cầu interactive terminal bằng `-T`.

Nếu dùng host alias:

```bash
ssh -vvv -T bitbucket-work
```

Bitbucket Data Center không cung cấp shell Linux thông thường. Không coi việc không nhận được shell prompt là lỗi; mục tiêu là xác định SSH handshake và public-key authentication có thành công hay không.

### 7.2. Kiểm tra Git operation thật

Sau khi SSH test xác thực được, kiểm tra repository:

```bash
git ls-remote origin
```

Lệnh này đọc refs từ remote và không thay đổi repository. Nếu cần kiểm tra quyền push, dùng repository sandbox và branch thử theo quy trình của nhóm; không push thử vào nhánh protected hoặc production.

### 7.3. Bật log cho đúng Git command

SSH không dùng HTTP transport; `GIT_CURL_VERBOSE` không giúp giải thích SSH public-key authentication. Dùng Git trace và SSH verbose.

Linux/macOS/Git Bash:

```bash
GIT_TRACE=1 GIT_SSH_COMMAND="ssh -vvv" git ls-remote origin
```

Windows PowerShell:

```powershell
$env:GIT_TRACE = '1'
$env:GIT_SSH_COMMAND = 'ssh -vvv'
git ls-remote origin
Remove-Item Env:GIT_TRACE
Remove-Item Env:GIT_SSH_COMMAND
```

Các biến trên chỉ được đặt tạm trong terminal hiện tại. Xóa chúng sau khi thu thập log để tránh ảnh hưởng những Git operations tiếp theo.

### 7.4. Ép Git dùng một private key để xác nhận giả thuyết

Trong Git Bash/Linux/macOS, có thể chạy một lệnh kiểm tra không thay đổi cấu hình repository:

```bash
GIT_SSH_COMMAND="ssh -vvv -i ~/.ssh/id_ed25519_bitbucket_work -o IdentitiesOnly=yes" \
  git ls-remote origin
```

Trong PowerShell:

```powershell
$env:GIT_SSH_COMMAND = 'ssh -vvv -i C:/Users/DEV/.ssh/id_ed25519_bitbucket_work -o IdentitiesOnly=yes'
git ls-remote origin
Remove-Item Env:GIT_SSH_COMMAND
```

Thay `DEV` và path bằng đường dẫn thực tế. Nếu lệnh ép key hoạt động nhưng lệnh thường thất bại, nguyên nhân thường nằm ở SSH config, agent, IDE hoặc Git SSH override.

## 8. Đọc verbose SSH log để tìm đúng nguyên nhân

### 8.1. Các dòng quan trọng

| Dòng log | Cách hiểu |
| --- | --- |
| `Connecting to host ... port ...` | Xác nhận hostname/port mà client đang gọi |
| `Connection established` | TCP connection đã được thiết lập |
| `identity file ... type -1` | SSH không nhận diện được key tại đường dẫn đó hoặc file không tồn tại |
| `no such identity: ...` | Đường dẫn key trong config không tồn tại |
| `Offering public key: ... SHA256:...` | Client đang gửi key này; đối chiếu fingerprint |
| `Server accepts key` | Server nhận diện public key; vẫn cần hoàn tất bước ký |
| `Agent admitted failure to sign using the key` | Agent/private key không ký được challenge |
| `Authentications that can continue: publickey` | Server vẫn yêu cầu public-key auth; key được offer chưa hoàn tất/được chấp nhận |
| `Authentication succeeded (publickey)` | SSH authentication đã thành công |
| `Host key verification failed` | Client không xác minh được danh tính SSH server |
| `Connection timed out` | Không hoàn thành kết nối TCP tới endpoint |

### 8.2. Không thấy dòng `Offering public key`

Kiểm tra:

1. `IdentityFile` có đúng private key path không?
2. File có tồn tại và có thể đọc không?
3. SSH config có áp dụng đúng `Host` alias không?
4. `IdentitiesOnly yes` có giới hạn key ngoài dự kiến không?
5. Agent có đang hoạt động và giữ key không?
6. IDE có dùng SSH client khác với terminal không?

Nếu log báo `no such identity`, sửa path tới **private key**. Không trỏ `IdentityFile` tới file `.pub`.

### 8.3. Có `Offering public key` nhưng sai fingerprint

So sánh fingerprint trong log với fingerprint:

```bash
ssh-keygen -lf ~/.ssh/id_ed25519_bitbucket_work.pub
```

Nếu fingerprint khác:

- Kiểm tra `IdentityFile` đang được áp dụng.
- Kiểm tra agent có offer nhiều key không.
- Thêm `IdentitiesOnly yes` trong host block.
- Dùng alias riêng cho tài khoản công ty và cá nhân.
- Xác minh Git remote có dùng đúng alias.

### 8.4. Server accepts key nhưng agent không ký được

Đây là tình huống khác với public key chưa đăng ký. Server đã nhận diện public key nhưng client không thể chứng minh đang sở hữu private key tương ứng.

Kiểm tra:

- Agent có giữ private key tương ứng không?
- Key có passphrase chưa được unlock không?
- Private key có bị di chuyển/xóa sau khi agent được nạp không?
- Agent có lỗi với key manager/hardware authenticator không?
- Thử chỉ định trực tiếp private key bằng `-i` và `IdentitiesOnly=yes`.

Không đăng ký lại cùng public key nhiều lần; trước tiên sửa khả năng ký ở client.

### 8.5. Authentication thành công nhưng Git operation vẫn thất bại

Khi log cho thấy `Authentication succeeded (publickey)`, chuyển sang kiểm tra authorization:

1. Key fingerprint có thuộc đúng tài khoản công ty không?
2. Tài khoản đó có quyền Read/Write trên repository không?
3. Repository URL có đúng project key và slug không?
4. Nếu clone/fetch, tài khoản/access key có Read permission không?
5. Nếu push, có Write permission và không bị branch permission/hook chặn không?
6. Nếu dùng access key, key có scope đúng project/repository không?

Không tiếp tục thay key nếu SSH authentication đã thành công và lỗi xuất hiện ở bước Git authorization.

## 9. Bảng chẩn đoán nhanh theo dấu hiệu

| Dấu hiệu | Nguyên nhân thường gặp | Hành động |
| --- | --- | --- |
| `no such identity` | `IdentityFile` sai hoặc key bị di chuyển | Kiểm tra file và sửa SSH config |
| `Offering public key` là key cá nhân | Agent/config chọn nhầm account | Dùng host alias và key công ty |
| Không có key nào được offer | Không có key phù hợp, agent/config chưa nạp | Kiểm tra `ssh-add -l`, `IdentityFile` |
| `Agent admitted failure to sign` | Agent không ký được bằng private key | Unlock/reload key, kiểm tra agent và key manager |
| `Permission denied (publickey)` ngay sau khi offer key | Public key chưa đăng ký, sai tài khoản, policy/algorithm không phù hợp | Đối chiếu fingerprint và SSH key policy |
| `Connection refused` | SSH port không lắng nghe hoặc port forwarding sai | Xác minh port/base URL với admin |
| `Connection timed out` | Firewall, route hoặc DNS | Kiểm tra network tới endpoint và port |
| `Host key verification failed` | Host key thay đổi hoặc sai host | Xác minh fingerprint server trước khi sửa `known_hosts` |
| SSH auth thành công, `git ls-remote` bị từ chối | Sai repo path hoặc thiếu quyền Read | Kiểm tra remote URL và repository permissions |
| Clone được nhưng push bị từ chối | Chỉ có Read, branch restriction hoặc hook | Kiểm tra Write permission và branch policy |
| Terminal chạy được, Sourcetree thất bại | Sourcetree dùng SSH client/agent khác | Đồng bộ SSH client và identity configuration |

## 10. Xử lý các nguyên nhân thường gặp

### 10.1. Public key chưa được thêm vào đúng profile

Triệu chứng:

- SSH đã offer đúng fingerprint.
- Bitbucket tiếp tục trả `Permission denied (publickey)`.
- Public key không xuất hiện trong SSH keys của tài khoản mong muốn.

Cách xử lý:

1. Lấy fingerprint từ private/public key pair local.
2. Đăng nhập Bitbucket bằng đúng account.
3. Mở **Manage account → SSH keys**.
4. Kiểm tra fingerprint, label và expiry.
5. Nếu chưa có key, thêm nội dung `.pub`.
6. Chạy lại SSH test bằng đúng private key.

Nếu key đã được gắn vào account khác, tạo key pair riêng cho account mới thay vì cố đăng ký lại cùng key.

### 10.2. Key đã hết hạn hoặc bị policy chặn

Bitbucket administrator có thể đặt giới hạn về loại key, độ dài key và expiry. Kiểm tra:

- Key có expiry date đã qua không?
- Administrator có giới hạn key algorithms không?
- SSH client có hỗ trợ thuật toán mà Bitbucket cho phép không?
- Hardware-backed key có được phiên bản Bitbucket và SSH client hỗ trợ không?

Bitbucket Data Center hỗ trợ các loại key như ED25519, RSA2, ECDSA và một số security-key types; administrator có thể giới hạn loại key được dùng. DSA là loại cũ và không nên chọn cho key mới.

Nếu key cũ dùng chữ ký RSA/SHA-1 và client/server không còn chấp nhận thuật toán này, tạo key mới theo policy hiện hành, ưu tiên ED25519 khi được hỗ trợ. Không bật lại thuật toán yếu chỉ để né lỗi.

### 10.3. SSH config trỏ tới private key đã di chuyển

Triệu chứng:

```text
debug1: Trying private key: /home/dev/.ssh/id_ed25519_work
debug3: no such identity: /home/dev/.ssh/id_ed25519_work: No such file or directory
```

Hành động:

1. Kiểm tra file private key có tồn tại không.
2. Kiểm tra đường dẫn trong `IdentityFile`.
3. Dùng đường dẫn tuyệt đối nếu shell/IDE có HOME khác nhau.
4. Kiểm tra symbolic link, mounted home và quyền đọc file.
5. Reload key vào agent sau khi sửa.

### 10.4. Windows dùng lẫn OpenSSH và PuTTY

Windows có thể có nhiều SSH toolchains:

- Windows OpenSSH (`ssh.exe`, `ssh-agent`).
- Git for Windows OpenSSH.
- PuTTY (`plink.exe`) và Pageant.
- SSH client được tích hợp trong Sourcetree hoặc IDE.

Kiểm tra:

```powershell
where.exe ssh
where.exe plink
where.exe git
git config --show-origin --get core.sshCommand
```

Quy tắc:

- Nếu Git dùng OpenSSH, nạp key vào OpenSSH agent và cấu hình `~/.ssh/config`.
- Nếu Git dùng Plink, nạp key vào Pageant và bảo đảm `GIT_SSH`/Git SSH configuration trỏ đúng Plink executable.
- Không đặt `GIT_SSH` trỏ tới Pageant; Pageant là agent, không phải SSH client.
- Không giả định key nạp trong Pageant sẽ xuất hiện trong `ssh-add -l` của OpenSSH.
- Sau khi thay đổi environment variables, mở lại terminal/IDE để nhận cấu hình mới.

Trong Sourcetree, kiểm tra SSH client được chọn trong Tools/Options và đảm bảo nó dùng đúng key manager. Nếu command line hoạt động nhưng Sourcetree không hoạt động, so sánh SSH executable, agent và remote URL giữa hai môi trường.

### 10.5. SSH agent chưa chạy hoặc không được nối với terminal

Linux/macOS:

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_bitbucket_work
ssh-add -l
```

Windows:

```powershell
Get-Service ssh-agent
ssh-add "$env:USERPROFILE\.ssh\id_ed25519_bitbucket_work"
ssh-add -l
```

Nếu service không chạy hoặc không thể start, làm theo chính sách máy/endpoint hoặc nhờ administrator. Không vô hiệu hóa endpoint security để chạy SSH agent.

### 10.6. Network hoặc port không đúng

PowerShell:

```powershell
Test-NetConnection bitbucket.example.com -Port 7999
```

Linux/macOS:

```bash
nc -vz bitbucket.example.com 7999
getent hosts bitbucket.example.com
```

Thay port bằng giá trị trong SSH clone URL. Nếu TCP không kết nối:

- Xác minh hostname resolve đúng.
- Kiểm tra VPN, firewall, proxy và outbound rules.
- Xác nhận SSH port đang được load balancer publish.
- Kiểm tra port forwarding từ external port tới Bitbucket SSH listener.
- Xác nhận SSH service/app đã được administrator bật.

Nếu TCP connection đã thiết lập nhưng bị `Permission denied (publickey)`, tập trung vào identity và key registration thay vì tiếp tục mở firewall.

### 10.7. Server host key thay đổi

SSH duy trì danh sách host keys đã tin cậy trong file `known_hosts`. Nếu server host key thay đổi, client có thể báo:

```text
WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!
Host key verification failed.
```

Đây là kiểm tra **danh tính máy chủ**, khác với public key cá nhân dùng để xác thực người dùng. Nguyên nhân có thể là Bitbucket được migrate, SSH endpoint đổi máy chủ hoặc có nguy cơ kết nối tới host giả mạo.

Quy trình an toàn:

1. Dừng kết nối và không tắt host-key checking.
2. Liên hệ Bitbucket administrator qua kênh tin cậy để xác minh fingerprint host key mới.
3. So sánh fingerprint nhận được với fingerprint từ kênh quản trị độc lập.
4. Chỉ sau khi xác minh mới loại bỏ entry cũ tương ứng.

Ví dụ tìm entry của SSH port không mặc định:

```bash
ssh-keygen -F '[bitbucket.example.com]:7999'
```

Sau khi administrator xác nhận fingerprint mới, có thể xóa entry cũ:

```bash
ssh-keygen -R '[bitbucket.example.com]:7999'
```

Lần kết nối sau, kiểm tra fingerprint được hiển thị trước khi chấp nhận. Không dùng `StrictHostKeyChecking=no` như cách sửa mặc định.

### 10.8. Đường dẫn remote sai hoặc nhầm SSH/HTTPS

Chạy:

```bash
git remote -v
```

So sánh với URL Clone → SSH. Những lỗi thường gặp:

- Dùng hostname web UI nhưng SSH base URL lại là hostname khác.
- Dùng port nội bộ thay vì port public qua load balancer.
- Sai project key do viết hoa/thường không đúng.
- Sai repository slug.
- Copy URL HTTPS nhưng lại kiểm tra SSH key.
- Dùng alias chưa khai báo trong SSH config.

Lấy lại URL từ Bitbucket UI và cập nhật bằng `git remote set-url origin <SSH_URL>`.

### 10.9. Quyền ghi local folder

Nếu SSH authentication đã thành công nhưng Git báo không thể tạo thư mục, lock file hoặc ghi object vào local repository, kiểm tra:

- Bạn đang đứng trong đúng thư mục repository không?
- User hiện tại có quyền write trên thư mục không?
- Antivirus, backup agent hoặc file sync có khóa file không?
- Repository có thuộc user khác hoặc được clone bằng elevated privileges không?

Không chạy toàn bộ Git commands bằng Administrator/root để né lỗi permission. Giữ cùng một user identity cho clone và thao tác hằng ngày.

## 11. Kiểm tra cấu hình phía Bitbucket Data Center

### 11.1. Administrator cần xác minh SSH service

Nếu nhiều developer cùng gặp lỗi, hoặc không ai SSH được tới instance, administrator cần kiểm tra:

1. SSH access đã được bật trong **Server settings** chưa?
2. Ứng dụng **Bitbucket Server - SSH** có đang enabled không?
3. SSH port và SSH base URL có đúng không?
4. Load balancer có listener và TCP forwarding cho SSH không?
5. Port bên ngoài có được forward tới SSH listener của Bitbucket không?
6. Firewall có cho phép source network của developer/runner không?
7. Hostname trong URL Clone → SSH có resolve tới đúng load balancer/endpoint không?

Bitbucket Data Center yêu cầu cấu hình load balancer cho SSH access. HTTP reverse proxy phục vụ web UI không tự động có nghĩa SSH cũng được proxy đúng.

### 11.2. Kiểm tra account mapping

Khi SSH client đã offer đúng fingerprint nhưng Bitbucket ánh xạ sang tài khoản không mong muốn:

- Tìm fingerprint trong profile SSH keys của tài khoản mong muốn.
- Kiểm tra key có bị đăng ký trên account khác không.
- Kiểm tra key expiry và key policy.
- Xác minh user account còn active và có quyền truy cập project/repository.
- Nếu dùng access key, xác minh key nằm ở đúng project/repository và có đúng Read/Read/Write permission.

Không dựa vào email comment trong file `.pub` để kết luận tài khoản Bitbucket. Comment là nhãn do người tạo key đặt; fingerprint và danh sách key trong Bitbucket mới xác định key đã được đăng ký ở đâu.

### 11.3. Kiểm tra SSH URL và load balancer

Administrator cần so sánh:

| Cấu hình | Câu hỏi |
| --- | --- |
| Bitbucket base URL | Web UI dùng hostname nào? |
| SSH base URL | Git SSH URL công bố hostname nào? |
| SSH port | Listener dùng port nào? |
| Port forwarding | Có forward từ port ngoài tới port nội bộ không? |
| Load balancer | Có TCP listener/backend cho SSH không? |
| Firewall | Đường từ developer/runner tới SSH endpoint có mở không? |

Nếu proxy HTTP chạy trên host khác với Bitbucket, SSH base URL có thể cần trỏ tới host thực sự phục vụ SSH hoặc host/port được port-forward. Không tự thay hostname theo URL web.

### 11.4. SSH host key của server

Administrator nên công bố fingerprint host key qua kênh nội bộ tin cậy, đặc biệt khi:

- Migrate Bitbucket sang host mới.
- Thay SSH service hoặc load balancer endpoint.
- Rotate host key.
- Thay đổi port forwarding.

Developer so sánh fingerprint nhận được với thông báo của administrator trước khi cập nhật `known_hosts`.

## 12. Tích hợp SSH key trong CI và hệ thống tự động

### 12.1. Dùng system access key cho build/deploy

Bitbucket Data Center hỗ trợ project/repository access keys cho hệ thống khác như build server hoặc deployment service. Cách này tránh lưu credential cá nhân của developer trên máy chạy job.

Chọn quyền:

| Nhu cầu của job | Quyền phù hợp |
| --- | --- |
| Clone/fetch source code | Read |
| Push branch/tag hoặc thao tác Git ghi | Read/Write nếu thực sự cần |

Access key được gắn vào project hoặc repository. Project key có thể áp dụng cho mọi repository trong project; repository key chỉ áp dụng cho repository đó.

### 12.2. Bảo vệ private key trong CI

- Lưu private key trong secret store/credential manager của CI.
- Không commit key vào repository hoặc pipeline YAML.
- Không in private key hoặc passphrase ra build logs.
- Giới hạn quyền đọc secret cho đúng project/pipeline.
- Ưu tiên key riêng cho từng hệ thống/job hoặc phạm vi nhỏ.
- Đặt expiry/rotation và có owner chịu trách nhiệm.
- Thu hồi key khi runner/service bị retire hoặc nghi ngờ lộ lọt.

### 12.3. `known_hosts` trên runner

CI runner cũng cần xác minh host key của Bitbucket. Không tự động chấp nhận mọi host key bằng cách tắt strict checking.

Quy trình:

1. Lấy fingerprint host key từ administrator qua kênh tin cậy.
2. Tạo known_hosts entry từ nguồn đáng tin cậy.
3. Lưu entry trong CI variable/secret hoặc image đã được quản trị.
4. Kiểm tra hostname và port trùng với SSH URL.
5. Rotate entry theo quy trình khi SSH endpoint thay đổi.

### 12.4. Không dùng nhầm key cá nhân trong pipeline

Nếu pipeline log cho thấy SSH đang offer fingerprint của developer:

- Kiểm tra biến secret/SSH agent của job.
- Kiểm tra `IdentityFile` và `GIT_SSH_COMMAND`.
- Xác minh key đó có phải system access key không.
- Thay bằng access key riêng có scope/permission phù hợp.

Không khắc phục bằng cách cấp quyền repository rộng hơn cho tài khoản cá nhân chỉ để pipeline chạy.

## 13. Runbook xử lý lỗi theo thứ tự

### 13.1. Quy trình 8 bước

```mermaid
flowchart TD
    A["1. Thu thập error + git remote"] --> B["2. Xác minh host/port/SSH URL"]
    B --> C{"TCP connect được?"}
    C -- "No" --> D["Kiểm tra DNS, VPN, firewall, LB, port"]
    C -- "Yes" --> E["3. Kiểm tra SSH client, config và agent"]
    E --> F["4. Chạy ssh -vvv với key cụ thể"]
    F --> G{"Đúng fingerprint được offer?"}
    G -- "No" --> H["Sửa IdentityFile, agent, host alias"]
    G -- "Yes" --> I["5. Đối chiếu key trong Bitbucket"]
    I --> J{"SSH authentication thành công?"}
    J -- "No" --> K["Kiểm tra key registration, expiry, algorithm"]
    J -- "Yes" --> L["6. Kiểm tra account và repository permission"]
    L --> M["7. Chạy git ls-remote / Git test"]
    M --> N["8. Ghi kết quả và cập nhật runbook"]
```

### 13.2. Thông tin cần ghi trong incident

| Trường | Ví dụ |
| --- | --- |
| Nền tảng | Bitbucket Data Center 11.0 |
| SSH endpoint | `bitbucket.example.com:7999` |
| Repository | `PLATFORM/service-api` |
| Remote URL | SSH URL đã che thông tin nội bộ theo policy |
| Lệnh thất bại | `git fetch origin` |
| Error | `Permission denied (publickey)` |
| SSH client | OpenSSH version |
| Expected account | Tài khoản công ty |
| Offered fingerprint | SHA256 fingerprint, không phải private key |
| Agent | OpenSSH agent/Pageant/IDE agent |
| Result of direct SSH test | Success/Failure |
| Result of `git ls-remote` | Success/Failure |

### 13.3. Thu thập log an toàn

Verbose SSH logs có thể chứa:

- Username và hostname nội bộ.
- Đường dẫn home directory.
- Fingerprint của public key.
- IP/port của hệ thống.
- Các thông tin proxy/agent.

Không gửi private key, passphrase, token hoặc secret trong ticket. Chỉ chia sẻ log đã rà soát và được phép theo quy định bảo mật của tổ chức.

### 13.4. Khi nào cần nhờ Bitbucket administrator?

Escalate khi:

- SSH access chưa bật hoặc SSH app không hoạt động.
- Nhiều user cùng lỗi trên một endpoint.
- Load balancer/firewall/port forwarding nằm ngoài quyền developer.
- Key fingerprint đã đúng nhưng Bitbucket không nhận key.
- Key bị đăng ký nhầm account hoặc bị policy/expiry chặn.
- Cần xác minh server host key sau migration/rotation.
- Authentication thành công nhưng quyền repository không đúng.

Đính kèm timestamp, SSH endpoint, repository path, fingerprint được offer, SSH client version và log đã làm sạch.

## 14. Case study: máy developer dùng nhầm key cá nhân

### 14.1. Bối cảnh

Một developer có hai tài khoản:

- Account công ty: `dev@company.example`, có quyền Read/Write trên project `PLATFORM`.
- Account cá nhân: `dev@personal.example`, chỉ có quyền trên project cá nhân.

Máy có hai private keys:

```text
~/.ssh/id_ed25519_work
~/.ssh/id_ed25519_personal
```

Repository công ty có SSH URL:

```text
ssh://git@bitbucket.example.com:7999/PLATFORM/payments.git
```

Khi chạy `git fetch origin`, developer nhận:

```text
git@bitbucket.example.com: Permission denied (publickey).
fatal: Could not read from remote repository.
```

### 14.2. Chẩn đoán

1. `git remote -v` xác nhận URL đúng project/repository và port.
2. `ssh-add -l` cho thấy cả hai key đang được nạp.
3. `ssh -vvv -T -p 7999 git@bitbucket.example.com` cho thấy SSH offer fingerprint của key cá nhân trước.
4. Fingerprint đó thuộc account cá nhân, không phải account công ty.
5. Bitbucket không xác thực key theo account có quyền trên repository công ty.

Nguyên nhân không phải do sai `git config user.email`. SSH client đã chọn nhầm private key.

### 14.3. Khắc phục

Thêm hai host aliases vào `~/.ssh/config`:

```sshconfig
Host bitbucket-work
    HostName bitbucket.example.com
    User git
    Port 7999
    IdentityFile ~/.ssh/id_ed25519_work
    IdentitiesOnly yes

Host bitbucket-personal
    HostName bitbucket.example.com
    User git
    Port 7999
    IdentityFile ~/.ssh/id_ed25519_personal
    IdentitiesOnly yes
```

Đăng ký public key của `id_ed25519_work` trong account công ty. Sau đó cập nhật remote:

```bash
git remote set-url origin \
  ssh://git@bitbucket-work:7999/PLATFORM/payments.git
git ls-remote origin
```

Kết quả mong đợi: SSH offer fingerprint của work key, Bitbucket xác thực account công ty và `git ls-remote` đọc được refs.

### 14.4. Xác minh cuối

- `ssh -G bitbucket-work` hiển thị đúng HostName, User, Port và IdentityFile.
- `ssh -vvv -T bitbucket-work` offer đúng fingerprint.
- `git remote -v` hiển thị host alias `bitbucket-work`.
- `git ls-remote origin` thành công.
- `git config user.name` và `user.email` vẫn được đặt theo commit author policy của công ty.
- Key cá nhân vẫn dùng được trong repository cá nhân qua alias `bitbucket-personal`.

## 15. Bài thực hành: tìm key sai và cấu hình đúng account

**Môi trường:** Một Bitbucket Data Center test instance hoặc sandbox do giảng viên cung cấp. Dùng tài khoản thử nghiệm và key pair mới. Không dùng private key production hoặc private key cá nhân đang dùng cho công việc thật.

### Phần A — Inventory

1. Kiểm tra SSH client version.
2. Liệt kê file trong `.ssh`.
3. Liệt kê fingerprint của các public keys.
4. Chạy `ssh-add -l` và ghi lại identities hiện có.
5. Chạy `git remote -v` trong repository sandbox.
6. Xác nhận URL lấy từ Clone → SSH.

### Phần B — Kiểm tra một key cụ thể

1. Chọn private key thử nghiệm.
2. Chạy `ssh -vvv -T -p <SSH_PORT> -i <PRIVATE_KEY> -o IdentitiesOnly=yes git@<SSH_HOST>`.
3. Ghi fingerprint trong dòng `Offering public key`.
4. Đối chiếu với fingerprint trong Bitbucket account test.
5. Nếu authentication thất bại, phân loại theo log: key không tồn tại, agent không ký, key chưa đăng ký, key policy hoặc endpoint.

Không đưa private key vào báo cáo. Chỉ ghi fingerprint SHA-256 và tên file đã che nếu cần.

### Phần C — Tạo hai identities và host aliases

1. Tạo hai key pair thử nghiệm riêng cho account A và account B.
2. Đăng ký public key A vào account A, public key B vào account B.
3. Thêm hai host blocks vào SSH config.
4. Chạy `ssh -G <ALIAS_A>` và `ssh -G <ALIAS_B>`.
5. Xác minh IdentityFile, HostName, User và Port của từng alias.
6. Clone hai repository sandbox qua alias tương ứng.
7. Chạy `git remote -v` để xác minh remote URLs.

### Phần D — Phân biệt authentication và authorization

Thực hiện các phép thử trên repository sandbox:

- Account A có Read: `git ls-remote` phải thành công.
- Account A không có Write: thử push chỉ trên branch sandbox và ghi lại kết quả bị từ chối.
- Cấp Write cho account B theo hướng dẫn giảng viên: thử push branch sandbox.
- Thu hồi quyền sau bài lab.

Không thay đổi branch protection hoặc cấp quyền rộng trên repository dùng chung để hoàn thành bài lab.

### Phần E — Mô phỏng agent chọn nhầm key

1. Nạp cả hai key thử nghiệm vào agent.
2. Chạy verbose SSH và xác định thứ tự identities được offer.
3. Thêm `IdentitiesOnly yes` và IdentityFile vào host aliases.
4. Chạy lại verbose SSH.
5. So sánh fingerprint trước/sau cấu hình.

### Phần F — Kiểm tra Git trace

Git Bash/Linux/macOS:

```bash
GIT_TRACE=1 GIT_SSH_COMMAND="ssh -vvv" git ls-remote origin
```

PowerShell:

```powershell
$env:GIT_TRACE = '1'
$env:GIT_SSH_COMMAND = 'ssh -vvv'
git ls-remote origin
Remove-Item Env:GIT_TRACE
Remove-Item Env:GIT_SSH_COMMAND
```

Rà soát output và che username, hostname, đường dẫn home, IP hoặc thông tin nhạy cảm trước khi nộp.

### Phần G — Báo cáo lab

```text
LAB: Bitbucket SSH identity troubleshooting
BITBUCKET_PLATFORM: <DATA_CENTER_OR_CLOUD>
BITBUCKET_VERSION: <VERSION_OR_NA>
SSH_HOST: <REDACTED_HOST>
SSH_PORT: <PORT>
REPOSITORY: <PROJECT_AND_REPO>
REMOTE_URL_TYPE: <SSH_OR_HTTPS>
SSH_CLIENT: <CLIENT_AND_VERSION>
EXPECTED_ACCOUNT: <TEST_ACCOUNT_A_OR_B>
OFFERED_KEY_FINGERPRINT: <SHA256_FINGERPRINT>
KEY_REGISTERED_TO: <TEST_ACCOUNT_OR_ACCESS_KEY>
AGENT: <OPENSSH_PAGEANT_OTHER>
SSH_CONFIG_ALIAS: <ALIAS>
DIRECT_SSH_TEST: <PASS_FAIL>
GIT_LS_REMOTE: <PASS_FAIL>
READ_PERMISSION: <PASS_FAIL>
WRITE_PERMISSION: <PASS_FAIL_OR_NOT_TESTED>
ROOT_CAUSE: <CLASSIFICATION>
FIX_APPLIED: <DESCRIPTION>
PRIVATE_KEY_SHARED: NO
```

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Inventory** | Liệt kê đúng SSH client, key fingerprints, agent và remote URL |
| **Identity** | Xác định chính xác key được offer và account sở hữu key |
| **Configuration** | Hai host aliases chọn đúng key/host/port |
| **Authentication** | Direct SSH test thành công với đúng identity |
| **Authorization** | Phân biệt Read, Write và branch restriction |
| **Git** | `git ls-remote` thành công với remote đã cấu hình |
| **Security** | Không chia sẻ private key; log được làm sạch |
| **Cleanup** | Thu hồi quyền thử nghiệm và xóa secret khỏi môi trường lab theo hướng dẫn |

## 16. Checklist chẩn đoán và phòng ngừa

### 16.1. Khi bắt đầu xử lý lỗi

- [ ] Đã xác nhận Bitbucket Cloud hay Data Center?
- [ ] Đã lấy đúng SSH URL từ Clone → SSH?
- [ ] Đã kiểm tra `git remote -v` và SSH port?
- [ ] Đã xác định SSH client mà Git thực sự sử dụng?
- [ ] Đã kiểm tra `GIT_SSH`, `GIT_SSH_COMMAND` và `core.sshCommand`?
- [ ] Đã kiểm tra identities trong SSH agent?
- [ ] Đã xác định fingerprint của key được offer?
- [ ] Đã đối chiếu fingerprint với đúng Bitbucket account?
- [ ] Đã kiểm tra SSH config và `IdentityFile`?
- [ ] Đã phân biệt authentication, authorization và host-key verification?

### 16.2. Trước khi thay đổi key/config

- [ ] Đã backup SSH config hiện tại?
- [ ] Đã xác định máy/CI job nào đang sử dụng key?
- [ ] Đã kiểm tra key expiry và algorithm policy?
- [ ] Đã xác minh owner của key cũ?
- [ ] Đã tạo key riêng nếu cần account/system identity mới?
- [ ] Chỉ public key `.pub` được đăng ký trong Bitbucket?
- [ ] Private key được bảo vệ bằng passphrase/ACL/secret store phù hợp?
- [ ] Quyền access key là Read hoặc Read/Write đúng nhu cầu?

### 16.3. Trước khi kết thúc incident

- [ ] SSH offer đúng fingerprint?
- [ ] Bitbucket ánh xạ key tới đúng account/access key?
- [ ] `git ls-remote` hoạt động?
- [ ] Push được kiểm tra an toàn trong sandbox nếu cần?
- [ ] Sourcetree/IDE/CI dùng cùng identity configuration dự kiến?
- [ ] Host key đã được xác minh nếu có thay đổi?
- [ ] Log đã được làm sạch trước khi chia sẻ?
- [ ] Không có private key/passphrase/token trong ticket hoặc report?
- [ ] Runbook và root cause đã được cập nhật?

## 17. Câu hỏi tự kiểm tra

**1. `Permission denied (publickey)` thường biểu thị điều gì?**  
SSH client không hoàn tất public-key authentication với Bitbucket; cần xác định key nào được offer và vì sao server không chấp nhận.

**2. Authentication và authorization khác nhau thế nào?**  
Authentication xác định identity; authorization quyết định identity đó có quyền đọc/ghi repository hay không.

**3. SSH URL Data Center thường dùng user nào?**  
Thường dùng `git`; tài khoản Bitbucket thật được xác định từ public key đã đăng ký.

**4. Có nên thay `git@host` bằng username Bitbucket không?**  
Không. Dùng SSH URL do Clone → SSH cung cấp; `git` là SSH user của Git endpoint.

**5. `git config user.name` có quyết định SSH account không?**  
Không. Nó đặt author metadata của commit; SSH account được xác định bởi key mà SSH client gửi.

**6. Personal SSH key được gắn vào đâu?**  
Vào tài khoản Bitbucket và sử dụng quyền của tài khoản đó.

**7. Project/repository access key dùng cho ai?**  
Cho hệ thống như build/deploy server cần truy cập repository mà không dùng credential cá nhân.

**8. Personal key có thể dùng lại làm repository access key không?**  
Không. Bitbucket phân biệt key cho user account và key cho system/project/repository access.

**9. `ssh-add -l` dùng để làm gì?**  
Liệt kê fingerprints của các identities hiện có trong SSH agent.

**10. `ssh-add -L` khác `ssh-add -l` thế nào?**  
`-L` in public keys của identities trong agent; `-l` in fingerprints.

**11. `IdentityFile` phải trỏ tới file nào?**  
Private key, không phải file public key có đuôi `.pub`.

**12. `IdentitiesOnly yes` có tác dụng gì?**  
Giới hạn SSH dùng các identity được cấu hình cho host, tránh thử nhiều key khác trong agent.

**13. Vì sao cần host aliases khi dùng hai Bitbucket accounts?**  
Mỗi alias có thể chỉ định private key riêng, giúp repository công ty và cá nhân dùng đúng identity.

**14. Có thể dùng cùng một key pair cho account công ty và account cá nhân không?**  
Không nên. Tạo key pair riêng để mỗi fingerprint gắn với đúng account và có thể thu hồi độc lập.

**15. Dòng `Offering public key` trong verbose log cho biết gì?**  
Key mà client đang thử gửi; đối chiếu fingerprint để biết SSH có đang dùng đúng account key không.

**16. `no such identity` thường có nghĩa gì?**  
SSH không tìm thấy file private key tại đường dẫn đã cấu hình.

**17. `Agent admitted failure to sign using the key` gợi ý điều gì?**  
Agent nhận diện key nhưng không thể ký challenge; kiểm tra private key, passphrase, agent và hardware authenticator.

**18. Nếu server đã accepts key nhưng vẫn publickey denied, nên kiểm tra gì?**  
Kiểm tra bước ký của agent và client; server nhận diện public key chưa đồng nghĩa authentication đã hoàn tất.

**19. Nếu log báo `Authentication succeeded (publickey)` nhưng clone bị từ chối, cần kiểm tra gì?**  
Account mapping, repository path và Read permission.

**20. Nếu clone thành công nhưng push bị từ chối, cần kiểm tra gì?**  
Write permission, loại access key, branch permissions và repository hooks.

**21. Port SSH Data Center luôn là 7999 không?**  
Không. 7999 là ví dụ phổ biến; administrator có thể cấu hình port hoặc port forwarding khác.

**22. Bitbucket Data Center có dùng OpenSSH của Linux host để xác thực user không?**  
Không. Bitbucket có SSH server tích hợp cho Git hosting; nó không dùng Linux user accounts của host.

**23. `ssh -T` có nghĩa là không cần shell prompt?**  
Đúng. `-T` không yêu cầu pseudo-terminal; Bitbucket Data Center không cấp shell tương tác thông thường.

**24. Có nên dùng `GIT_CURL_VERBOSE` để chẩn đoán SSH không?**  
Không. SSH không dùng HTTP/cURL transport; dùng `GIT_TRACE` và `GIT_SSH_COMMAND="ssh -vvv"`.

**25. Nếu terminal chạy được nhưng Sourcetree thất bại thì sao?**  
So sánh SSH client, agent, Pageant/Plink/OpenSSH, environment variables và remote URL mà Sourcetree sử dụng.

**26. `Host key verification failed` có giống `Permission denied (publickey)` không?**  
Không. Host-key verification xác minh máy chủ; public-key authentication xác minh user/key của client.

**27. Có nên xóa `known_hosts` hoặc tắt StrictHostKeyChecking khi host key thay đổi không?**  
Không. Xác minh fingerprint host key với administrator trước, sau đó mới cập nhật entry cụ thể.

**28. Nên dùng loại key nào cho key mới?**  
Ưu tiên ED25519 nếu Bitbucket và SSH client/admin policy hỗ trợ; tuân thủ loại key và độ dài do administrator quy định.

**29. Vì sao CI nên dùng system access key thay cho personal key?**  
Để credential không phụ thuộc tài khoản nhân viên, có thể giới hạn scope, quyền và vòng đời riêng cho job.

**30. CI chỉ cần clone repository nên cấp quyền nào?**  
Read. Chỉ cấp Read/Write khi job thực sự cần push hoặc thao tác ghi.

**31. Vì sao không chia sẻ private key trong ticket hỗ trợ?**  
Private key cho phép bên nhận giả mạo identity; chỉ public key và fingerprint được chia sẻ theo quy trình.

**32. Nếu public key đã được đăng ký cho account khác thì sao?**  
Xác minh owner và tạo key pair mới cho account mới; không tái sử dụng private key giữa các identities.

**33. `git ls-remote origin` có thay đổi repository không?**  
Không. Nó đọc refs từ remote và hữu ích để kiểm tra kết nối/read authorization.

**34. Khi nào cần kiểm tra firewall/load balancer?**  
Khi TCP connection timeout/refused, hoặc nhiều người cùng lỗi trên một SSH endpoint; publickey denied sau TCP connect thường cần kiểm tra identity trước.

**35. Khi nào cần nhờ Bitbucket administrator?**  
Khi SSH access/service, SSH base URL/port, load balancer, key policy, account mapping hoặc repository permissions nằm ngoài quyền developer.

## Tài liệu tham khảo

1. [Git Operations Fail - Permission denied - publickey — Atlassian Support, Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/git-operations-fail-permission-denied-publickey/) — Verbose SSH, xác định key được chọn, `IdentityFile`, agent và key registration.
2. [SSH user keys for personal use — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-user-keys-for-personal-use-776639793.html) — Personal keys gắn với account, supported key types, expiry và thêm SSH key.
3. [SSH access keys for system use — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-access-keys-for-system-use-776639781.html) — Project/repository access keys, Read/Read/Write permission và use case CI.
4. [Enable SSH access to Git repositories — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-access-776640358.html) — Bật SSH, SSH base URL, port, load balancer và URL clone.
5. [Creating SSH keys — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/creating-ssh-keys-776639788.html) — Tạo ED25519/RSA key trên Windows, Linux và macOS.
6. [Troubleshooting SSH issues — Atlassian Support](https://confluence.atlassian.com/bbkb/troubleshooting-ssh-issues-302811847.html) — Phân tích verbose SSH log và các vấn đề key/host.
7. [Git remote — Atlassian Git tutorials](https://www.atlassian.com/git/tutorials/syncing) — Quản lý remote URL và thao tác đồng bộ Git.
8. [OpenSSH ssh_config manual](https://man.openbsd.org/ssh_config) — `Host`, `HostName`, `User`, `Port`, `IdentityFile` và `IdentitiesOnly`.
9. [OpenSSH ssh-agent manual](https://man.openbsd.org/ssh-agent) — SSH agent và quản lý private keys trong phiên làm việc.
10. [OpenSSH ssh-add manual](https://man.openbsd.org/ssh-add) — Liệt kê, nạp và gỡ identities khỏi agent.

## Tóm tắt

**`Permission denied (publickey)` là lỗi xác thực SSH cho tới khi log chứng minh điều khác.** Bắt đầu bằng URL SSH lấy từ Clone → SSH, xác minh hostname/port, xem key fingerprint thực sự được offer và kiểm tra agent/IdentityFile. Trong Bitbucket Data Center, SSH URL thường dùng user `git`; public key được gắn vào personal account hoặc system access key để Bitbucket xác định identity. Nếu một máy có nhiều tài khoản, tạo key pair riêng và dùng `~/.ssh/config` với `Host` aliases cùng `IdentitiesOnly yes`. Khi SSH authentication thành công, chuyển sang kiểm tra quyền Read/Write, repository path và branch policy. Phân biệt host-key verification với user-key authentication; xác minh server fingerprint trước khi cập nhật `known_hosts`. Trong CI, dùng system access key có quyền tối thiểu, bảo vệ private key và duy trì host-key checking. Kết thúc incident bằng `git ls-remote` hoặc Git test trên sandbox, ghi lại fingerprint/root cause và không bao giờ chia sẻ private key.
