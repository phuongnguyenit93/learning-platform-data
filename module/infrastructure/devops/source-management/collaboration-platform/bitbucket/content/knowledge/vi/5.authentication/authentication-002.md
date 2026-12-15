# Tạo và đăng ký SSH key cá nhân

> **Mô-đun:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; sử dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Xác thực  
> **Phạm vi:** Bitbucket **Cloud** và Git qua SSH từ Windows, macOS hoặc Linux. Bài này nói về **SSH key cá nhân** phục vụ developer, không thay thế hướng dẫn cho Pipelines, access keys của repository/project hoặc ký commit.

## Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **private key**, **public key**, **passphrase**, **ssh-agent** và **SSH host key**.
2. Tạo cặp khóa Ed25519 cho máy cá nhân và đăng ký **đúng public key** trong tài khoản Bitbucket Cloud.
3. Kiểm tra xác thực SSH, sao chép URL clone SSH và dùng Git với repository đã được cấp quyền.
4. Chọn đúng khóa khi máy có nhiều tài khoản hoặc nhiều dịch vụ Git.
5. Xử lý các lỗi thường gặp và thu hồi/thay mới khóa khi cần.

## 1. SSH key cá nhân hoạt động thế nào?

Git có thể kết nối với Bitbucket qua HTTPS hoặc SSH. Với SSH, máy của người phát triển giữ **private key**, còn tài khoản Bitbucket lưu **public key** tương ứng. Khi kết nối, SSH client chứng minh mình sở hữu private key mà **không cần gửi nội dung private key** lên Bitbucket.

```mermaid
flowchart LR
    DEV["Máy của developer"] --> AG["SSH client / ssh-agent"]
    AG -->|Sử dụng private key tại máy| SSH["SSH server Bitbucket"]
    PUB["Public key (.pub)"] -->|Đăng ký trong tài khoản| ACCOUNT["Personal Bitbucket SSH keys"]
    ACCOUNT --> SSH
    SSH --> WHO{"Xác thực danh tính?"}
    WHO -- "Không" --> DENY["Permission denied (publickey)"]
    WHO -- "Có" --> AUTH{"Có quyền đối với repository/branch?"}
    AUTH -- "Có" --> OK["Clone, fetch hoặc push theo quyền"]
    AUTH -- "Không" --> R["Từ chối thao tác Git"]
```

| Khái niệm | Nơi lưu và vai trò | Nguyên tắc |
| --- | --- | --- |
| **Private key** | File trên máy người dùng, ví dụ `id_ed25519_bitbucket_work`; dùng khi chứng minh danh tính | **Giữ kín tuyệt đối**; không dán vào web, chat, PR, ticket, pipeline hay repository |
| **Public key** | File cùng tên có đuôi `.pub`; đưa vào tài khoản Bitbucket | Có thể đăng ký/chia sẻ công khai đúng mục đích |
| **Passphrase** | Mã bảo vệ private key khi lưu trên ổ đĩa | Dùng passphrase mạnh và giữ kín; không phải mật khẩu Atlassian |
| **ssh-agent** | Tiến trình quản lý các private key đã nạp trong phiên làm việc | Giảm số lần nhập passphrase, nhưng không cấp quyền Bitbucket |
| **Host key** | Khóa công khai của máy chủ SSH Bitbucket | So fingerprint với nguồn Atlassian để tránh kết nối sai máy chủ |
| **known_hosts** | Danh sách các máy chủ SSH đã xác minh trên máy cá nhân | Khác hoàn toàn public key của người dùng |
| **Repository permissions** | Quyền do workspace/project/repository trong Bitbucket quyết định | SSH thành công không tự động cho phép push hay merge |

Ví dụ một developer được quyền đọc `checkout-api` nhưng không có quyền ghi: `ssh -T` có thể xác thực thành công và `git clone` hoạt động, trong khi `git push` bị từ chối. Việc merge pull request còn chịu branch restrictions, approval và merge checks. SSH chỉ giải quyết tầng **xác thực danh tính**, không thay thế các tầng kiểm soát đó.

### Phân biệt personal key với loại khóa khác

- **Personal SSH key:** đặt trong **Personal Bitbucket settings → SSH keys**, dùng Git CLI dưới danh tính **người** đang đăng nhập.
- **Repository/Project access key:** thường là **SSH key chỉ đọc** dành cho máy, job hoặc tích hợp clone/fetch mã.
- **Repository/Project/Workspace access token:** mã truy cập có phạm vi quyền riêng cho Git/API và tự động hóa; khác cơ chế SSH key.
- **Pipelines SSH key:** khóa do job CI/CD sử dụng khi cần giao tiếp với máy chủ khác; không nên là private key của nhân viên.
- **SSH signing key:** phục vụ ký commit/tag; không tự có chỉ vì đã đăng ký SSH key xác thực Git.
- **Đăng nhập web và MFA:** vẫn sử dụng chính sách tài khoản Atlassian; SSH không thay thế xác thực nhiều yếu tố trong giao diện.

## 2. Chuẩn bị thiết bị và kiểm tra khóa có sẵn

Điều kiện: máy có Git/OpenSSH client, bạn đăng nhập được Bitbucket Cloud bằng tài khoản riêng và đã được cấp quyền vào repository cần làm việc. Nếu tổ chức quy định thuật toán, thời hạn khóa, cấp phát máy hoặc lưu trữ chứng thực, áp dụng chính sách đó.

Kiểm tra công cụ:

```bash
# macOS / Linux / Git Bash
git --version
ssh -V
command -v ssh-keygen
ls -la ~/.ssh/
```

```powershell
# Windows PowerShell
git --version
ssh -V
Get-Command ssh-keygen
Get-ChildItem -Force "$HOME\.ssh" -ErrorAction SilentlyContinue
```

Thư mục `.ssh` có thể chứa `id_rsa`, `id_ed25519`, `known_hosts` hoặc `config` phục vụ các dịch vụ khác. **Không ghi đè** bất cứ file khóa đã tồn tại. Ví dụ xuyên suốt dùng cặp khóa mới tên `id_ed25519_bitbucket_work` để dễ xác định thiết bị và thu hồi.

**Thuật toán đề xuất:** Ed25519 qua `ssh-keygen -t ed25519`. Đây là lựa chọn phù hợp cho OpenSSH hiện đại; không cần tham số `-b 4096` khi dùng Ed25519. Nếu thiết bị/chính sách của doanh nghiệp không hỗ trợ, chọn thuật toán khác theo hướng dẫn đội bảo mật; không ưu tiên DSA hoặc phương án lỗi thời.

## 3. Tạo cặp khóa trên macOS và Linux

Thực hiện trên **máy cá nhân của chính bạn**, không phải trên server Bitbucket hoặc runner CI/CD.

```bash
# Tạo thư mục nếu cần, giới hạn quyền truy cập
mkdir -p ~/.ssh
chmod 700 ~/.ssh

# Thay email ví dụ bằng email bạn dùng để nhận diện khóa
ssh-keygen -t ed25519 -C "developer@example.com" \
  -f ~/.ssh/id_ed25519_bitbucket_work
```

Khi được hỏi passphrase, nhập mật khẩu dài và xác nhận. Công cụ sẽ tạo:

```text
~/.ssh/id_ed25519_bitbucket_work       ← private key: tuyệt đối giữ kín
~/.ssh/id_ed25519_bitbucket_work.pub   ← public key: đăng ký Bitbucket
```

Email phía sau `-C` chỉ là **comment** giúp phân biệt key; không phải bằng chứng sở hữu tài khoản và không bắt buộc trùng trường username SSH. Nếu công cụ hỏi có ghi đè một khóa đã tồn tại, hãy **dừng và chọn tên mới** thay vì chấp nhận xóa khóa cũ.

### Bật ssh-agent và nạp private key

```bash
# Chỉ khởi tạo một agent mới nếu phiên shell chưa có agent sử dụng được
eval "$(ssh-agent -s)"

chmod 600 ~/.ssh/id_ed25519_bitbucket_work
ssh-add ~/.ssh/id_ed25519_bitbucket_work

# Xác minh agent đang chứa fingerprint của key vừa nạp
ssh-add -l
```

Trên macOS, agent có thể được hệ điều hành quản lý sẵn; nếu `ssh-add` hoạt động thì không cần khởi tạo agent mới. `ssh-add -l` hiển thị danh sách fingerprint, không in private key.

## 4. Tạo cặp khóa trên Windows

Sử dụng **PowerShell** và Windows OpenSSH client:

```powershell
New-Item -ItemType Directory -Force -Path "$HOME\.ssh" | Out-Null

ssh-keygen -t ed25519 -C "developer@example.com" -f "$HOME\.ssh\id_ed25519_bitbucket_work"
```

Sau khi nhập passphrase, hai file được lưu trong `C:\Users\<tên-người-dùng>\.ssh`. Trên Windows, PowerShell hỗ trợ đường dẫn `$HOME\.ssh` như ví dụ. Không mở hay chia sẻ file private key chỉ để “kiểm tra nội dung”.

### Nạp khóa vào OpenSSH Authentication Agent

```powershell
Get-Service ssh-agent

# Nếu service đã được cho phép chạy và có đủ quyền
Start-Service ssh-agent

ssh-add "$HOME\.ssh\id_ed25519_bitbucket_work"
ssh-add -l
```

Nếu `ssh-agent` bị tắt hoặc `Start-Service` báo thiếu quyền, liên hệ quản trị viên thiết bị để cấu hình Windows **OpenSSH Authentication Agent**. Không tự ý sửa chính sách của máy công ty. Không nhầm `ssh-agent` với `sshd`: `sshd` là SSH server, không cần bật chỉ để clone/push Bitbucket.

Nếu bạn dùng Git Bash thay PowerShell, có thể khởi tạo agent trong Git Bash bằng `eval "$(ssh-agent -s)"` và nạp khóa với `ssh-add ~/.ssh/id_ed25519_bitbucket_work`. Khi có nhiều bản OpenSSH/agent (Windows OpenSSH, Git Bash, PuTTY/Pageant), hãy xác định Git đang sử dụng bản nào; agent A không luôn chia sẻ khóa với agent B.

## 5. Sao chép đúng public key

Trên macOS/Linux/Git Bash:

```bash
cat ~/.ssh/id_ed25519_bitbucket_work.pub
ssh-keygen -lf ~/.ssh/id_ed25519_bitbucket_work.pub
```

Trên Windows PowerShell:

```powershell
Get-Content "$HOME\.ssh\id_ed25519_bitbucket_work.pub"
Get-Content "$HOME\.ssh\id_ed25519_bitbucket_work.pub" | Set-Clipboard
ssh-keygen -lf "$HOME\.ssh\id_ed25519_bitbucket_work.pub"
```

Public key OpenSSH có dạng **một dòng**:

```text
ssh-ed25519 <chuỗi-base64-của-public-key> developer@example.com
```

Đây chỉ là **dạng minh họa**, không phải một khóa có thể dùng để xác thực. Khi đăng ký, phải copy **toàn bộ dòng thực** từ file có hậu tố `.pub`. Fingerprint từ `ssh-keygen -lf` giúp nhận diện đúng key trong danh sách nhiều khóa.

**Quy tắc tránh nhầm:** file `id_ed25519_bitbucket_work` là **private key**, còn `id_ed25519_bitbucket_work.pub` là **public key**. Bạn chỉ đưa file thứ hai vào trường SSH key của Bitbucket.

## 6. Đăng ký SSH key cá nhân vào Bitbucket Cloud

Theo hướng dẫn Bitbucket Cloud của Atlassian:

1. Đăng nhập tài khoản cá nhân tại [bitbucket.org](https://bitbucket.org/).
2. Chọn biểu tượng **Settings** (bánh răng) → **Personal Bitbucket settings**.
3. Trong **Security**, mở **SSH keys**. Có thể truy cập [trang SSH keys cá nhân](https://bitbucket.org/account/settings/ssh-keys/) khi đã đăng nhập đúng tài khoản.
4. Chọn **Add key**.
5. Nhập **Label** có ý nghĩa, ví dụ `Laptop công ty – Windows – 2026` hoặc `MacBook làm việc – Dev`.
6. Dán **public key** lấy từ file `id_ed25519_bitbucket_work.pub` vào ô **Key**.
7. Chọn **Expiry** theo quy định: một ngày hết hạn cụ thể hoặc `No expiry` nếu chính sách cho phép. Giao diện Bitbucket Cloud hỗ trợ thiết lập ngày hết hạn cho personal SSH key.
8. Chọn **Add key**, kiểm tra khóa xuất hiện trong danh sách với Label và Expiry mong muốn.

**Không dán public key này vào `Repository settings → Access keys`** nếu mục tiêu của bạn là dùng Git dưới **danh tính cá nhân**. Repository/project access keys có phạm vi sử dụng khác và thường chỉ đọc.

### Nếu Bitbucket từ chối key

| Thông báo | Cách xử lý |
| --- | --- |
| `That SSH key is invalid` | Mở lại file `.pub`; copy đủ dòng đúng định dạng `ssh-ed25519 ...`, không dán private key hoặc nội dung bị cắt |
| `Someone has already registered that SSH key` | Key đang dùng ở tài khoản/đối tượng khác; kiểm tra nơi đã đăng ký và ưu tiên tạo **cặp khóa mới** |
| `SSH keys must be unique` | Bitbucket Cloud yêu cầu tính duy nhất giữa những vị trí đăng ký khóa không tương thích; không dùng chung một personal key cho hai tài khoản |
| Không thấy **Add key** | Xác minh đã đăng nhập đúng tài khoản và đang ở **Personal Bitbucket settings**, không phải project/repository settings |

Tạo **một cặp khóa riêng trên mỗi thiết bị** giúp thu hồi đúng máy khi mất hoặc đổi thiết bị. Không chia sẻ một private key cho nhiều nhân viên.

## 7. Cấu hình SSH client để chọn đúng khóa

Khi máy có nhiều private keys, OpenSSH có thể thử key không phù hợp. Để cố định khóa dùng với Bitbucket Cloud, thêm vào `~/.ssh/config` (macOS/Linux/Git Bash) hoặc `$HOME\.ssh\config` (Windows OpenSSH):

```sshconfig
Host ssh.bitbucket.org
    HostName ssh.bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bitbucket_work
    IdentitiesOnly yes
    AddKeysToAgent yes
```

**Ý nghĩa:**

- `HostName ssh.bitbucket.org`: máy chủ SSH mà tài liệu Bitbucket Cloud hiện sử dụng.
- `User git`: tài khoản kết nối SSH dùng cho Git, **không phải** username đăng nhập giao diện Atlassian.
- `IdentityFile`: đường dẫn tới **private key**, không thêm `.pub`.
- `IdentitiesOnly yes`: giới hạn key được đề xuất, hữu ích khi agent có nhiều khóa.
- `AddKeysToAgent yes`: cho phép client đưa khóa vào agent nếu được hỗ trợ.

**Không ghi đè file `config` sẵn có**. Hãy hợp nhất block mới, kiểm tra trùng `Host` và tránh làm hỏng cấu hình GitHub hoặc máy chủ khác. Trên macOS/Linux, có thể dùng `chmod 600 ~/.ssh/config` để bảo vệ cấu hình.

### Hai tài khoản Bitbucket trên cùng máy

Dùng **hai cặp khóa khác nhau** và alias riêng:

```sshconfig
Host bitbucket-work
    HostName ssh.bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bitbucket_work
    IdentitiesOnly yes

Host bitbucket-personal
    HostName ssh.bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bitbucket_personal
    IdentitiesOnly yes
```

Ví dụ clone qua alias máy bạn:

```bash
git clone git@bitbucket-work:acme-engineering/checkout-api.git
```

`bitbucket-work` là tên alias trong `~/.ssh/config` trên **máy cá nhân**, không phải một host do Atlassian cấp. Public key công việc phải đăng ký trên **tài khoản công việc** và public key cá nhân trên **tài khoản cá nhân**, không dùng chung một key.

## 8. Kiểm tra host key và xác thực SSH

SSH có hai lớp tin cậy: máy bạn cần biết đang kết nối đúng **SSH host Bitbucket**, rồi Bitbucket mới kiểm tra **personal public key** đã đăng ký.

### 8.1. Xác minh host key khi kết nối lần đầu

Lần đầu chạy SSH, máy có thể hỏi chấp nhận host key/fingerprint của `ssh.bitbucket.org`. **Trước khi đồng ý**, đối chiếu fingerprint với tài liệu [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/), hoặc nguồn host keys được quản trị viên tổ chức phê duyệt.

Không tự động chấp nhận fingerprint sai, không giải quyết bằng `StrictHostKeyChecking=no`, và không sao chép đầu ra `ssh-keyscan` vào `known_hosts` mà chưa xác minh. Nếu thấy `REMOTE HOST IDENTIFICATION HAS CHANGED`, phải dừng lại xác minh nguyên nhân trước khi sửa file `known_hosts`.

### 8.2. Kiểm tra đăng nhập SSH

Sau khi đăng ký public key và nạp private key:

```bash
ssh -T git@ssh.bitbucket.org
```

Thông báo thành công thường tương tự:

```text
authenticated via ssh key.
You can use git to connect to Bitbucket.
Shell access is disabled
```

Dòng **“Shell access is disabled” là bình thường**: Bitbucket hỗ trợ Git qua SSH chứ không cung cấp shell tương tác cho developer. Nếu có exit code khác 0 do không có shell, hãy đọc nội dung thông báo xác thực thay vì chỉ dựa vào exit code.

Để kiểm tra khi lỗi:

```bash
ssh-add -l
ssh -vT git@ssh.bitbucket.org
```

Lệnh `-vT` cho biết client thử key nào và bước nào thất bại. Trước khi gửi log chẩn đoán, loại bỏ đường dẫn hoặc thông tin nội bộ nhạy cảm nếu cần; **tuyệt đối không gửi private key hoặc passphrase**.

### 8.3. Dùng Git trên repository thật

Trên trang repository, chọn **Clone → SSH** để lấy URL chính xác. Một URL minh họa:

```bash
git clone git@ssh.bitbucket.org:acme-engineering/checkout-api.git
cd checkout-api
git remote -v
git fetch origin
```

Nếu repo cũ đang sử dụng **HTTPS**, cấu hình SSH key **không tự chuyển remote**. Khi đã kiểm tra URL từ Bitbucket, có thể dùng:

```bash
git remote -v
git remote set-url origin git@ssh.bitbucket.org:acme-engineering/checkout-api.git
git remote -v
git fetch origin
```

`git remote set-url` chỉ đổi URL remote; không thay đổi Git history và không tạo quyền truy cập mới. Chỉ thử `git push` trên một **nhánh được phép**, sau khi được cấp Write và tuân thủ branch restrictions; không push trực tiếp `main` để “test” xác thực.

## 9. Khi mạng công ty chặn cổng SSH 22

Nếu `ssh -T` trả `Connection timed out` trước bước xác thực, có thể mạng đang chặn **TCP port 22**. Atlassian hỗ trợ địa chỉ thay thế **`altssh.bitbucket.org` trên port `443`**.

Thử kết nối:

```bash
ssh -T -p 443 git@altssh.bitbucket.org
```

Clone qua URL có port rõ:

```bash
git clone ssh://git@altssh.bitbucket.org:443/acme-engineering/checkout-api.git
```

Hoặc cấu hình alias:

```sshconfig
Host bitbucket-work-443
    HostName altssh.bitbucket.org
    User git
    Port 443
    IdentityFile ~/.ssh/id_ed25519_bitbucket_work
    IdentitiesOnly yes
```

Sau đó:

```bash
ssh -T bitbucket-work-443
git clone git@bitbucket-work-443:acme-engineering/checkout-api.git
```

Lưu ý: việc port 443 được mở cho HTTPS **không đảm bảo SSH qua port 443 được phép**. Nếu proxy hoặc firewall kiểm tra giao thức, liên hệ quản trị mạng. Cũng cần xác minh host-key fingerprint cho endpoint thay thế trước khi tin cậy kết nối.

## 10. Chẩn đoán lỗi thường gặp

| Hiện tượng | Khả năng cao | Bước kiểm tra |
| --- | --- | --- |
| `Permission denied (publickey)` | Thiếu public key đăng ký, chọn sai private key, khóa hết hạn | `ssh-add -l`, `ssh -vT git@ssh.bitbucket.org`; kiểm tra SSH keys trong tài khoản cá nhân |
| `The agent has no identities` | Chưa nạp private key vào agent | `ssh-add` đúng đường dẫn file không có `.pub` |
| `Could not open a connection to your authentication agent` | Agent chưa chạy hoặc shell dùng agent khác | Khởi động đúng agent theo hệ điều hành; kiểm tra Git Bash/Windows OpenSSH |
| `That SSH key is invalid` | Copy thiếu dòng, sai format hoặc dán private key | Mở đúng file `.pub`, copy nguyên dòng OpenSSH |
| `SSH key already registered / must be unique` | Key thuộc tài khoản hoặc access-key khác | Tạo cặp khóa mới, đăng ký đúng tài khoản |
| `Connection timed out` | Port 22 bị firewall/proxy chặn hoặc lỗi mạng | Kiểm tra mạng; thử `altssh.bitbucket.org:443` nếu được phép |
| `Host key verification failed` | Host key chưa tin cậy hoặc fingerprint khác | So với tài liệu Atlassian; dừng nếu không khớp |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Máy chủ/đường kết nối có host key khác trước | Không tắt xác minh; nhờ admin đối chiếu nguồn chính thức |
| `Too many authentication failures` | Client thử quá nhiều key của agent | Đặt `IdentityFile` và `IdentitiesOnly yes` |
| `No such identity` | Cấu hình chỉ tới đường dẫn key sai hoặc key đã bị chuyển/xóa | Kiểm tra tên và vị trí file private key |
| `UNPROTECTED PRIVATE KEY FILE` | Quyền truy cập private key quá rộng | macOS/Linux: `chmod 600`; Windows: kiểm tra ACL theo hướng dẫn admin |
| SSH test thành công nhưng `Repository not found` | URL clone sai, repo không tồn tại hoặc bạn thiếu Read | Sao chép **Clone → SSH**, nhờ chủ repo kiểm tra quyền |
| SSH test thành công nhưng push bị từ chối | Bạn không có Write hoặc branch bị bảo vệ | Xem permission, branch restrictions, quy trình PR |
| Git vẫn đòi mật khẩu HTTPS | `origin` đang là URL HTTPS | `git remote -v`, chuyển đúng SSH URL nếu cần |

### Quy trình chẩn đoán theo tầng

```mermaid
flowchart TD
    A["Git clone/fetch/push thất bại"] --> B{"Kết nối được SSH server?"}
    B -- "Không" --> NET["Kiểm tra DNS, proxy, firewall và port 22/443"]
    B -- "Có" --> C{"ssh -T báo xác thực thành công?"}
    C -- "Không" --> KEY["Kiểm tra agent, private key, public key, expiry, SSH config"]
    C -- "Có" --> D{"URL repo và quyền có đúng?"}
    D -- "Không" --> PERM["Kiểm tra Clone SSH URL, quyền repo, branch restrictions"]
    D -- "Có" --> GIT["Xem thông báo lỗi cụ thể của Git/CI"]
```

Đừng tạo nhiều khóa mới nếu vấn đề thực tế là remote đang dùng HTTPS, hoặc người dùng chưa có quyền Read vào repository. Ngược lại, cấp thêm Write cũng không khắc phục `Permission denied (publickey)` xảy ra ở tầng xác thực.

## 11. Quản lý vòng đời và bảo mật khóa

**Nguyên tắc vận hành an toàn:**

1. Một cặp khóa riêng cho từng người/thiết bị khi phù hợp; đặt label để biết khóa thuộc máy nào.
2. Bảo vệ private key bằng passphrase, quyền file hợp lý, mã hóa ổ đĩa và chính sách thiết bị công ty.
3. Không đưa private key vào repository, CI variable dùng chung, tài liệu, email, chat, ảnh chụp hay nhật ký lỗi.
4. Chỉ đăng ký public key vào **tài khoản người** đúng danh tính; không dùng key cá nhân làm deployment credential cho runner/Pipelines.
5. Chọn ngày hết hạn theo quy định, rà soát khóa không dùng và thu hồi khóa khi nhân viên/máy không còn cần.
6. Kiểm tra SSH host key theo nguồn đáng tin; không vô hiệu hóa host-key verification để bỏ qua cảnh báo.
7. Tiếp tục dùng quyền tối thiểu, branch restrictions, code review, merge checks và pipeline riêng cho việc hợp nhất/phát hành.
8. Không hiểu nhầm rằng Git authentication đã ký commit: việc ký commit cần cấu hình và cơ chế kiểm chứng riêng.

### Thay khóa hoặc thu hồi khóa cũ

Nếu xoay vòng khóa thường lệ:

1. Tạo cặp khóa mới với **tên khác**, có passphrase riêng; không ghi đè khóa cũ.
2. Đăng ký **public key mới** tại Personal Bitbucket settings, chọn Label/Expiry phù hợp.
3. Cập nhật `ssh-agent` và `~/.ssh/config` để dùng khóa mới.
4. Xác minh `ssh -T` và `git fetch` hoạt động với khóa mới.
5. **Xóa/thu hồi public key cũ** trong danh sách personal SSH keys; kiểm tra đường truy cập cũ không còn hoạt động.
6. Cập nhật danh mục thiết bị và quản lý khóa nếu tổ chức yêu cầu.

**Nếu mất máy hoặc nghi lộ private key:** ưu tiên **thu hồi khóa cũ ngay**, báo đội bảo mật và theo quy trình xử lý sự cố. Không chờ đến khi tạo xong khóa mới. Thu hồi quyền SSH không thể đảo ngược việc dữ liệu đã bị truy cập trước đó.

## 12. Bài thực hành tổng hợp

**Tình huống:** Bạn gia nhập nhóm phát triển trong workspace `acme-engineering`, được cấp quyền đọc repository `checkout-api`. Mục tiêu là kết nối Git qua SSH bằng khóa cá nhân và chứng minh có thể fetch mã mà không chia sẻ private key.

### Các bước thực hành

1. Kiểm tra `git --version` và `ssh -V`, ghi rõ hệ điều hành và terminal.
2. Kiểm tra **tên file** trong `~/.ssh` để chọn tên khóa mới không trùng.
3. Tạo Ed25519 `id_ed25519_bitbucket_work` và đặt passphrase.
4. Nạp private key vào `ssh-agent`, xác minh bằng `ssh-add -l`.
5. Sao chép nội dung **file `.pub`**, đăng ký tại **Personal Bitbucket settings → SSH keys**. Đặt Label thể hiện máy dùng và chọn Expiry.
6. Xác minh SSH host-key fingerprint bằng tài liệu Atlassian. Chạy `ssh -T git@ssh.bitbucket.org`.
7. Sao chép URL **Clone → SSH** thực tế và chạy `git clone` / `git fetch` với quyền được cấp.
8. Ghi lại cách thu hồi key cá nhân và tình huống cần thu hồi ngay.

### Bằng chứng cần nộp

| Mục | Được phép ghi lại | Không được nộp |
| --- | --- | --- |
| Công cụ | Phiên bản Git/OpenSSH | Mật khẩu tài khoản |
| Khóa đã tạo | Tên khóa và fingerprint **public key** | Toàn bộ private key và passphrase |
| Đăng ký Bitbucket | Label và Expiry (ẩn thông tin không cần thiết) | Credentials nhạy cảm |
| SSH test | Thông báo xác thực thành công | Log có dữ liệu nhạy cảm |
| Repo test | Lệnh `git fetch` thành công và remote SSH | Nội dung mã nguồn private nếu chưa được phép |
| Vòng đời | Các bước revoke/rotate | Sao lưu private key lên repository |

**Đạt bài** nếu người học đăng ký đúng public key, bảo vệ private key, dùng SSH URL đúng, phân biệt SSH xác thực với quyền repository và giải thích cách thu hồi khóa.

### Câu hỏi tự kiểm tra

1. Vì sao chỉ file có đuôi `.pub` được đưa vào Bitbucket SSH keys?
2. Passphrase khác gì mật khẩu Atlassian và SSH public key?
3. Vì sao `ssh -T` thành công nhưng `git push origin main` vẫn có thể bị từ chối?
4. Nếu đã clone bằng HTTPS, key SSH được đăng ký có tự động chuyển URL `origin` sang SSH không?
5. Vì sao cần đối chiếu host-key fingerprint khi lần đầu kết nối?
6. Trường hợp nào nên dùng repository access key thay cho personal SSH key?
7. Hai tài khoản Bitbucket trên cùng máy nên sử dụng cấu hình nào?
8. Nếu mất laptop có private key, cần thu hồi key khi nào?
9. Khi mạng chặn port 22, bạn có thể thử endpoint nào?
10. SSH key có tự động giúp pull request vượt qua approval và merge checks hay không?

## 13. Tài liệu tham khảo chính thức

Tài liệu Atlassian cho **Bitbucket Cloud** (giao diện, host và quy định có thể đổi theo thời điểm; hãy xác minh phiên bản hiện hành khi thao tác):

- [Atlassian — Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/)
- [Atlassian — Set up personal SSH keys on macOS](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-macos/)
- [Atlassian — Set up personal SSH keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/)
- [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Atlassian — Log into or connect to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/log-into-or-connect-to-bitbucket-cloud/)
- [Atlassian — Permission denied (publickey)](https://support.atlassian.com/bitbucket-cloud/kb/permission-denied-publickey/)
- [Atlassian — SSH key must be unique](https://support.atlassian.com/bitbucket-cloud/kb/why-am-i-not-able-to-add-an-ssh-key-in-bitbucket-cloud/)
- [Atlassian — Port 22 is blocked on local network](https://support.atlassian.com/bitbucket-cloud/kb/port-22-is-blocked-on-local-network/)
- [OpenSSH — ssh-keygen](https://man.openbsd.org/ssh-keygen)
- [OpenSSH — ssh_config](https://man.openbsd.org/ssh_config)

> **Ghi nhớ:** Chỉ đăng ký **public key** vào SSH keys của tài khoản Bitbucket; giữ **private key và passphrase** trên máy an toàn. Dùng `ssh-agent`/`ssh_config` để chọn đúng khóa, xác minh host key, rồi kiểm tra cả **xác thực** lẫn **quyền repository** trước khi làm việc qua Git.
