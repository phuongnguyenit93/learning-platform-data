# Chuẩn bị tài khoản Atlassian và môi trường Git

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, Bitbucket được sử dụng để tổ chức cộng tác phát triển phần mềm: lưu trữ repository Git trong workspace, phân quyền thành viên, làm việc với branch và pull request, review mã nguồn, áp dụng merge checks, Pipelines, webhook, runner và các kiểm soát bảo mật. Trước khi thực hành những quy trình đó, mỗi thành viên cần có **đúng danh tính**, **đúng quyền truy cập** và **môi trường Git hoạt động**.

Sau bài học, bạn có thể:

1. Đăng nhập Bitbucket Cloud bằng tài khoản Atlassian, xác nhận email và truy cập workspace của nhóm.
2. Phân biệt tài khoản Atlassian, workspace, project và repository; nhận biết giới hạn quyền của mình.
3. Cài đặt Git, kiểm tra phiên bản và cấu hình tên/email tác giả commit.
4. Chọn một cách xác thực Git qua **HTTPS (Git Credential Manager hoặc API token)** hoặc **SSH key**.
5. Kiểm tra kết nối với repository được cấp quyền và hoàn thành một commit thử nghiệm an toàn trên máy cá nhân.

> **Phạm vi:** Bài này minh họa **Bitbucket Cloud** tại https://bitbucket.org. Bitbucket Data Center tự quản lý có URL, chính sách tài khoản và cách xác thực riêng. Tên nút/giao diện Atlassian có thể thay đổi; hãy dựa vào chức năng tương đương nếu màn hình khác ví dụ.

## 1. Hiểu các thành phần trước khi bắt đầu

Git là công cụ quản lý phiên bản chạy trên máy của lập trình viên. Bitbucket Cloud là nền tảng lưu trữ repository từ xa và phối hợp làm việc quanh Git. Chỉ đăng nhập được website Bitbucket chưa có nghĩa bạn có quyền xem hoặc đẩy mã vào mọi repository.

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| **Atlassian account** | Danh tính cá nhân dùng đăng nhập các dịch vụ Atlassian; tổ chức có thể quản lý bằng SSO | `an.nguyen@company.example` |
| **Bitbucket workspace** | Không gian thuộc nhóm/tổ chức, quản lý thành viên, nhóm, dự án và repository | `team-platform` |
| **Project** | Nhóm các repository có cùng sản phẩm/phạm vi | `BACKEND` |
| **Repository** | Kho mã Git, có lịch sử commit, branch, quyền và các thiết lập liên quan | `order-api` |
| **Local repository** | Bản sao Git trên máy để đọc, sửa và commit | `~/work/order-api` |
| **Remote `origin`** | Tên thường dùng của URL repository Bitbucket mà local Git kết nối tới | `git@bitbucket.org:team-platform/order-api.git` |

Sơ đồ luồng làm việc đơn giản:

~~~mermaid
flowchart LR
    A["Atlassian account<br/>+ quyền workspace/repository"] --> B["Bitbucket Cloud<br/>workspace / project / repository"]
    C["Git trên máy<br/>tên + email commit"] --> D["Xác thực HTTPS hoặc SSH"]
    D <-->|"clone / fetch / push"| B
~~~

Hai loại thông tin cần phân biệt:

- **Tác giả commit**: `user.name` và `user.email` trong cấu hình Git, ghi vào lịch sử commit. Hai giá trị này **không phải** tài khoản/mật khẩu để xác thực với Bitbucket.
- **Thông tin xác thực truy cập**: phiên đăng nhập Git Credential Manager, API token có scope hoặc cặp khóa SSH. Những thông tin này chứng minh quyền truy cập remote; quyền thực tế vẫn phụ thuộc chính sách workspace/repository.

## 2. Chuẩn bị tài khoản Atlassian và quyền truy cập Bitbucket

### 2.1. Tạo hoặc đăng nhập tài khoản

1. Mở https://bitbucket.org và chọn **Log in**. Nếu chưa có Atlassian account, chọn cách **Sign up** hoặc **Create account** được hiển thị và làm theo các bước đăng ký.
2. Dùng **email công việc** nếu bạn tham gia repository của công ty. Với tổ chức dùng SSO, hãy đăng nhập qua phương thức SSO/identity provider mà quản trị viên yêu cầu, tránh tạo tài khoản cá nhân trùng với tài khoản được mời.
3. Hoàn tất xác nhận email hoặc bước xác minh được gửi đến hộp thư, nếu hệ thống yêu cầu.
4. Kiểm tra avatar/hồ sơ đăng nhập và **Bitbucket username** trong thiết lập tài khoản. Ghi nhớ username này vì có cách xác thực HTTPS bằng API token yêu cầu chính xác username, phân biệt chữ hoa/thường.
5. Nếu bạn đã có Atlassian account từ Jira hoặc Confluence, có thể sử dụng chính tài khoản đó để đăng nhập Bitbucket; quyền vào Bitbucket vẫn phải được cấp riêng theo chính sách tổ chức.

Không gửi mật khẩu, mã xác thực, liên kết khôi phục hay token vào chat, ticket, email nhóm hoặc commit Git.

### 2.2. Tham gia workspace của nhóm

Với repository do nhóm quản lý, hãy yêu cầu chủ workspace hoặc quản trị viên cung cấp **workspace ID**, tên project/repository và quyền cần thiết.

1. Mở email mời tham gia workspace và chấp nhận bằng **đúng Atlassian account được mời**. Nếu chưa có lời mời, liên hệ quản trị viên để được cấp quyền.
2. Chuyển sang workspace tương ứng trên Bitbucket và tìm project/repository đã được chỉ định.
3. Mở trang **Source** của repository để xác minh có thể xem mã; tìm nút **Clone** để xác định URL kết nối.
4. Nếu chỉ có quyền đọc, bạn có thể clone/fetch nhưng không nhất thiết được push. Quyền ghi repository cũng không đồng nghĩa có thể push trực tiếp vào branch được bảo vệ.

Nếu đang tự học và được phép tạo workspace riêng, Bitbucket có luồng tạo workspace từ **Atlassian Administration** (`admin.atlassian.com` → **Atlassian apps** → **Add app** → **Bitbucket**). Một số tổ chức giới hạn quyền tạo workspace, khi đó cần quản trị viên phê duyệt. **Không tự tạo workspace mới cho dự án công ty** khi đã có workspace được chỉ định.

### 2.3. Bảo vệ tài khoản trước khi đưa mã lên cloud

- Bật **xác minh hai bước/MFA** theo chính sách Atlassian và tổ chức; lưu recovery codes ở nơi riêng tư, an toàn.
- Kiểm tra thông tin đăng nhập khi trình duyệt yêu cầu quyền, đặc biệt khi có nhiều Atlassian account trên cùng máy.
- Chỉ cấp quyền tối thiểu cần thiết; tài khoản cá nhân không được chia sẻ cho đồng nghiệp hay quy trình tự động.
- Nếu laptop mất hoặc nghỉ khỏi dự án, báo quản trị viên để thu hồi phiên đăng nhập, token và SSH key liên quan.

## 3. Cài đặt Git và kiểm tra công cụ

Bạn cần một terminal, Git CLI và, nếu chọn SSH, OpenSSH client. Có thể làm việc bằng IDE/GUI, nhưng Git CLI giúp hiểu lỗi và xác minh chính xác trạng thái.

| Hệ điều hành | Cách cài phổ biến | Terminal để làm bài |
| --- | --- | --- |
| **Windows** | Tải **Git for Windows** từ https://git-scm.com/download/win rồi cài đặt; bản cài thông dụng đi kèm **Git Credential Manager (GCM)**. Có thể dùng `winget install --id Git.Git -e --source winget` nếu máy có winget. | **Git Bash** (các lệnh shell trong bài sử dụng cú pháp này) |
| **macOS** | `xcode-select --install` để cài Command Line Tools, hoặc `brew install git` nếu đã dùng Homebrew | Terminal / iTerm |
| **Ubuntu/Debian** | `sudo apt update`, sau đó `sudo apt install git openssh-client` | Terminal |
| **Fedora** | `sudo dnf install git openssh-clients` | Terminal |

Trong terminal, kiểm tra:

~~~bash
git --version
ssh -V
~~~

Ví dụ đầu ra mong đợi:

~~~text
git version 2.x.y
OpenSSH_...
~~~

Dấu `...` là viết tắt cho phiên bản thực tế. Nếu máy có chính sách cài phần mềm, dùng trình quản lý gói và phiên bản đã được đội IT phê duyệt.

**Lưu ý Windows:** Có thể chạy Git trong PowerShell hoặc Git Bash; ví dụ `eval "$(ssh-agent -s)"` và `cat` ở phần SSH được viết cho **Git Bash/macOS/Linux**. Nếu chạy PowerShell, cách khởi động dịch vụ `ssh-agent` có thể khác. Tránh trộn hai môi trường SSH/credential manager khi chưa rõ chúng dùng khóa nào.

## 4. Cấu hình danh tính Git

Chạy các lệnh sau và thay tên/email bằng thông tin của **chính bạn**:

~~~bash
git config --global user.name "Nguyen Van A"
git config --global user.email "an.nguyen@company.example"
git config --global init.defaultBranch main
~~~

- `--global` áp dụng mặc định cho các repository của tài khoản hệ điều hành hiện tại. Với máy chung hoặc nhiều khách hàng, nên đặt email riêng **bên trong từng repository** bằng `git config user.email "email-phu@company.example"` (không có `--global`).
- `init.defaultBranch main` quy định tên branch đầu tiên của repository **mới tạo bằng `git init`**. Nó không đổi tên branch mặc định của repository Bitbucket hiện có.
- Chọn email mà bạn có quyền sử dụng và muốn gắn với lịch sử commit. Git không tự đăng nhập Bitbucket khi bạn chạy các lệnh cấu hình này.

Đọc lại cấu hình:

~~~bash
git config --global --get user.name
git config --global --get user.email
git config --global --get init.defaultBranch
git config --list --show-origin
~~~

`--show-origin` cho biết giá trị đến từ file cấu hình nào, hữu ích nếu cấu hình cấp repository đang ghi đè cấu hình toàn cục. Khi tham gia dự án nhóm, tuân thủ quy định line endings, editor, ký commit và `.gitattributes` của nhóm; không cần tự áp một cấu hình `core.autocrlf` cho tất cả dự án.

## 5. Chọn phương thức xác thực Git với Bitbucket Cloud

**HTTPS** và **SSH** đều truyền dữ liệu qua kênh mã hóa. Chọn **một** phương thức để bắt đầu; URL sao chép từ nút **Clone** trong Bitbucket quyết định Git dùng phương thức nào.

| Phương thức | Khi phù hợp | Điều cần chuẩn bị |
| --- | --- | --- |
| **HTTPS + Git Credential Manager** | Người mới, đặc biệt trên Windows; máy đã có luồng đăng nhập trình duyệt/SSO | GCM, phiên Atlassian được cấp quyền, URL bắt đầu bằng `https://` |
| **HTTPS + API token có scope** | Git client không có GCM hoặc tác vụ/ứng dụng cần xác thực rõ ràng | API token có quyền phù hợp, Bitbucket username và phương án lưu token an toàn |
| **SSH key cá nhân** | Phát triển hằng ngày trên máy riêng, muốn làm việc với Git qua SSH | Cặp khóa công khai/bí mật, SSH agent, public key thêm vào tài khoản Bitbucket |

**Thay đổi quan trọng của Bitbucket Cloud:** App passwords cũ đã ngừng hoạt động từ **09/06/2026**; không tạo quy trình mới dựa trên app password. Mật khẩu Atlassian account thông thường cũng **không dùng làm mật khẩu cho Git HTTPS**. Tham khảo [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/) nếu cần xác thực bằng token.

### 5.1. Lựa chọn A — HTTPS với Git Credential Manager

Cách bắt đầu thường đơn giản nhất trên Git for Windows:

1. Đảm bảo Git/GCM đã cài; nếu cần, kiểm tra Git có hỗ trợ credential helper bằng `git config --show-origin --get credential.helper`. Không nhất thiết mọi hệ điều hành đều có GCM sẵn.
2. Vào repository bạn được cấp quyền trên Bitbucket → **Clone** → chọn **HTTPS** → sao chép URL.
3. Trong terminal tại thư mục chứa mã nguồn, chạy lệnh `git clone` với URL vừa sao chép.

Ví dụ **minh họa** (thay `WORKSPACE_ID` và `REPO_SLUG` bằng giá trị thật):

~~~bash
git clone https://bitbucket.org/WORKSPACE_ID/REPO_SLUG.git
~~~

Khi GCM mở trình duyệt, đăng nhập bằng tài khoản Atlassian được cấp quyền và chấp nhận yêu cầu xác thực. GCM quản lý thông tin đăng nhập trong kho thông tin bí mật phù hợp với hệ điều hành. Nếu máy chưa có GCM, bạn cần cài/cấu hình theo hướng dẫn nhà cung cấp hoặc sử dụng API token khi Git hỏi mật khẩu.

**Không đặt token hay mật khẩu trong URL clone**, vì URL có thể lưu trong file cấu hình Git, lịch sử terminal hoặc log.

### 5.2. Khi dùng HTTPS với API token

Tại Atlassian account settings, vào phần **Security → Create and manage API tokens** để tạo API token mới dành cho Bitbucket, chọn scope cần thiết theo tác vụ:

- Chỉ clone/fetch: `read:repository:bitbucket`.
- Clone và push: cả `read:repository:bitbucket` và `write:repository:bitbucket`.

Khi Git hỏi thông tin đăng nhập HTTPS, nhập **Bitbucket username** (kiểm tra trong Bitbucket profile settings, phân biệt chữ hoa/thường) và nhập **API token ở ô password**. Có thể sử dụng tên người dùng cố định `x-bitbucket-api-token-auth` theo tài liệu Atlassian nếu công cụ yêu cầu. Token không vượt qua được quyền của tài khoản đối với repository hoặc branch.

Token chỉ hiển thị đầy đủ lúc tạo: lưu an toàn, đặt phạm vi/hạn sử dụng thích hợp, thu hồi khi không cần. Không đưa token vào remote URL, file `.gitconfig`, mã nguồn, ảnh chụp màn hình hay biến môi trường được ghi log. API token dành cho Git/Bitbucket Cloud khác với repository/workspace access token dành cho mục đích tự động hóa.

### 5.3. Lựa chọn B — SSH key cá nhân

Các lệnh dưới đây chạy trong **Git Bash (Windows), macOS hoặc Linux**. Không ghi đè khóa SSH đang sử dụng; trước khi tạo, kiểm tra tên file đích chưa tồn tại.

**Bước 1. Tạo khóa Ed25519 với passphrase.**

~~~bash
mkdir -p ~/.ssh
ssh-keygen -t ed25519 -C "an.nguyen@company.example" -f ~/.ssh/id_ed25519_bitbucket
~~~

Khi được hỏi, đặt **passphrase mạnh** cho private key. Hai file được tạo:

| File | Vai trò |
| --- | --- |
| `~/.ssh/id_ed25519_bitbucket` | **Private key**: giữ trên máy, không gửi cho ai |
| `~/.ssh/id_ed25519_bitbucket.pub` | **Public key**: có thể đăng ký với Bitbucket |

**Bước 2. Đưa private key vào SSH agent.**

~~~bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_bitbucket
~~~

Nếu máy đã chạy SSH agent thì có thể bỏ bước khởi động. Với máy dùng nhiều khóa, bạn có thể thêm cấu hình cho hostname được URL clone sử dụng vào file `~/.ssh/config` hiện có (không ghi đè nội dung sẵn có):

~~~sshconfig
Host bitbucket.org ssh.bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bitbucket
    IdentitiesOnly yes
~~~

**Bước 3. Đăng ký public key vào Bitbucket.**

1. Chạy `cat ~/.ssh/id_ed25519_bitbucket.pub` và sao chép **toàn bộ một dòng public key**.
2. Trên Bitbucket, mở **Settings → Personal Bitbucket settings → SSH keys → Add key**.
3. Đặt nhãn nhận biết thiết bị, ví dụ `Work laptop - An`; dán public key, đặt hạn sử dụng nếu tổ chức yêu cầu, rồi lưu.

**Bước 4. Kiểm tra SSH và clone.**

~~~bash
ssh -T git@ssh.bitbucket.org
~~~

Nếu xác thực thành công, máy chủ có thể trả về nội dung tương tự:

~~~text
authenticated via ssh key.
You can use git to connect to Bitbucket. Shell access is disabled
~~~

Thông báo `Shell access is disabled` trong trường hợp trên là **bình thường**: Bitbucket cung cấp kết nối phục vụ Git, không cấp shell tương tác. Khi lần đầu xuất hiện thông báo xác nhận host key, hãy kiểm tra fingerprint với tài liệu Atlassian/trưởng nhóm trước khi đồng ý.

Sau đó sao chép **đúng SSH URL từ nút Clone** của repository. Dạng thường gặp:

~~~bash
git clone git@bitbucket.org:WORKSPACE_ID/REPO_SLUG.git
~~~

Nếu `Permission denied (publickey)`, cần kiểm tra public key đã đăng ký đúng account, private key có đang được SSH agent nạp và hostname trong `~/.ssh/config` khớp URL clone hay không. Lưu ý **SSH key của cá nhân** khác với **repository access key** thường dùng cho hệ thống tự động; không tự thêm private key vào Pipelines, README hoặc repository.

## 6. Thực hành kiểm tra Git trên máy cá nhân

Bài thực hành này **chỉ tạo repository local**, nên có thể thực hiện trước khi được cấp quyền push lên bất kỳ repository công ty nào. Trong Git Bash/macOS/Linux:

~~~bash
mkdir bitbucket-setup-lab
cd bitbucket-setup-lab
git init
echo "# Bitbucket setup lab" > README.md
git add README.md
git commit -m "docs: initialize git practice"
git status
git log -1 --oneline
~~~

Diễn giải kết quả:

1. `git init` tạo thư mục metadata `.git`; đây là repository local, chưa kết nối Bitbucket.
2. `git add` đưa thay đổi vào staging area; `git commit` lưu một phiên bản vào lịch sử local kèm danh tính tác giả đã cấu hình.
3. `git status` thường hiển thị `nothing to commit, working tree clean`; `git log -1 --oneline` hiển thị mã commit ngắn và thông điệp commit.
4. Không cần `git push` ở bài này. Chỉ push khi đã biết đúng remote, quyền, branch đích và quy trình review của nhóm.

Nếu đã có quyền đọc một repository Bitbucket, hãy mở một **thư mục làm việc khác**, clone bằng HTTPS hoặc SSH đã cấu hình rồi kiểm tra:

~~~bash
git clone URL_SAO_CHEP_TU_NUT_CLONE
cd TEN_THU_MUC_REPOSITORY
git remote -v
git status
git branch --show-current
~~~

**Thay** `URL_SAO_CHEP_TU_NUT_CLONE` và `TEN_THU_MUC_REPOSITORY` bằng URL/thư mục thực tế, không nhập nguyên placeholder. `git remote -v` phải trỏ đúng workspace/repository mong đợi; `git status` cho biết có thay đổi local không; `git branch --show-current` trả về branch hiện tại (không mặc định luôn là `main`). Nếu repository trống, branch có thể chưa có commit; khi đó đầu ra của một số lệnh sẽ khác.

### Ví dụ trong nhóm phát triển

Giả sử An được mời vào workspace `team-platform`, được cấp quyền đọc repository `order-api` và đã cấu hình Git với email công ty:

- An đăng nhập Atlassian bằng SSO, xác nhận mình thấy trang **Source** của `order-api`.
- An cài Git, thiết lập tên/email và chọn HTTPS + GCM hoặc SSH với public key riêng.
- An dùng **Clone** để sao chép đúng URL, clone repository vào máy, kiểm tra `git remote -v` và `git status`.
- Nếu An chưa có quyền ghi, quá trình clone vẫn có thể thành công, nhưng `git push` có thể bị từ chối. An xin đúng quyền và học quy trình branch → pull request → code review trước khi đề nghị tích hợp thay đổi.

Như vậy, **khả năng kết nối** và **quyền thay đổi repository** là hai điều riêng biệt.

## 7. Xử lý lỗi thiết lập thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `git: command not found` hoặc `git is not recognized` | Chưa cài Git hoặc terminal chưa nạp PATH mới | Cài Git từ nguồn chính thức, mở lại terminal, chạy `git --version` |
| Commit báo `Please tell me who you are` | Chưa có `user.name` hoặc `user.email` | Chạy lại `git config --global ...` và xem `git config --list --show-origin` |
| HTTPS báo `Invalid username or password` / 401 | Dùng mật khẩu Atlassian/app password cũ, sai username, token hết hạn/thiếu scope, credential cache lỗi | Dùng GCM hoặc API token mới có scope; kiểm tra Bitbucket username và xóa credential lỗi khỏi kho thông tin đăng nhập hệ điều hành |
| SSH báo `Permission denied (publickey)` | Private key chưa nạp hoặc public key chưa thêm vào tài khoản, cấu hình host sai | Kiểm tra `ssh-add -l`, SSH keys trong Bitbucket, chạy `ssh -vT git@ssh.bitbucket.org` để xem quá trình chọn khóa |
| `Repository not found` / `You do not have access` | Sai workspace ID/slug hoặc thiếu quyền repository | Sao chép lại URL qua nút **Clone**, xác nhận đăng nhập đúng account và nhờ admin kiểm tra quyền |
| Có thể clone nhưng không thể push | Chỉ có quyền đọc, branch restrictions hoặc yêu cầu pull request | Xác minh quyền và quy định branch/merge của nhóm; không thử bỏ qua bảo vệ branch |
| Git hiển thị email commit không đúng | Cấu hình toàn cục bị ghi đè bởi cấu hình local | Tại repository chạy `git config --show-origin --get user.email` và cập nhật đúng phạm vi |
| SSH cảnh báo host key khác trước | Host key phía máy chủ thay đổi, cấu hình mạng/proxy, hoặc nguy cơ giả mạo | Dừng xác nhận, so sánh fingerprint với nguồn Atlassian chính thức và hỏi IT trước khi sửa `known_hosts` |

Để phân biệt lỗi **xác thực** và lỗi **phân quyền**, hãy nhớ: SSH/GCM hợp lệ chỉ chứng minh danh tính; quyền đọc/ghi và branch policies quyết định thao tác nào được phép.

## 8. Checklist hoàn thành

Đánh dấu sau khi tự kiểm tra:

- [ ] Đăng nhập được Bitbucket Cloud bằng Atlassian account đúng tổ chức, đã xử lý xác nhận email/SSO và thiết lập MFA theo quy định.
- [ ] Nhìn thấy workspace và repository mà nhóm giao; hiểu mình đang có quyền đọc hay ghi.
- [ ] `git --version` hoạt động, `user.name` và `user.email` đúng, `init.defaultBranch` được cấu hình.
- [ ] Có một phương thức Git remote sử dụng được: **HTTPS + GCM/API token** hoặc **SSH key**.
- [ ] Đã tạo được một commit local, kiểm tra `git status` và `git log -1 --oneline`.
- [ ] Nếu có repository thực hành được cấp quyền, đã clone thành công và xác minh `git remote -v` trỏ đúng đích.

**Tự kiểm tra kiến thức**

1. Vì sao đặt `git config user.email` không thay thế được việc xác thực khi `git clone` một repository private?
2. Trong trường hợp clone thành công nhưng push lên `main` bị từ chối, bạn cần kiểm tra những quyền/chính sách nào?
3. Khi dùng API token cho thao tác chỉ đọc repository, scope tối thiểu nào nên được chọn? Vì sao không lưu token trực tiếp trong URL?
4. Sự khác nhau giữa `id_ed25519_bitbucket` và `id_ed25519_bitbucket.pub` là gì?

## Tài liệu tham khảo chính thức

- [Atlassian — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/).
- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/).
- [Atlassian — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/).
- [Atlassian — Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/), [macOS](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-macos/), [Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/).
- [Atlassian — Enable two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/enable-two-step-verification/).
- [Git — Installation](https://git-scm.com/downloads/) và [Git — First-Time Git Setup](https://git-scm.com/book/en/v2/Getting-Started-First-Time-Git-Setup).

> Các lệnh và URL chứa `WORKSPACE_ID`, `REPO_SLUG` hoặc email `.example` chỉ là ví dụ. Luôn thay bằng thông tin được cấp của bạn và tuân thủ chính sách của tổ chức.
