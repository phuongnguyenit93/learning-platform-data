# Tạo kho mã thử nghiệm và kết nối máy cá nhân với Bitbucket

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Tạo một **repository Git thử nghiệm trên Bitbucket Cloud** trong workspace phù hợp và xác định URL của repository.
2. Cài đặt, kiểm tra Git trên máy cá nhân và thiết lập danh tính dùng cho commit.
3. Thiết lập xác thực **SSH** hoặc **HTTPS** để máy có thể làm việc với repository được cấp quyền.
4. **Clone**, tạo nhánh, commit và **push** thay đổi; kiểm chứng nội dung xuất hiện trên Bitbucket.
5. Phân biệt quy trình **clone repository có sẵn** với quy trình **đẩy dự án local lên repository trống**, đồng thời xử lý các lỗi kết nối phổ biến.

Đây là bài thực hành thuộc chương **Bắt đầu** của mô-đun **COLLABORATION_BITBUCKET**. Các bước thiết lập giúp chuẩn bị nền tảng cho việc cộng tác qua branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và quản lý bảo mật mã nguồn trong quy trình DevOps.

> **Phạm vi:** Bài sử dụng **Bitbucket Cloud** tại `bitbucket.org` và Git dòng lệnh. Giao diện hoặc quyền có thể khác theo workspace, gói dịch vụ và thay đổi sản phẩm. Nếu công ty dùng Bitbucket Data Center, hãy theo URL máy chủ và hướng dẫn xác thực của đơn vị vận hành thay vì áp dụng nguyên đường dẫn của Cloud.

## 1. Hiểu mô hình kết nối trước khi bắt đầu

Một repository Git có thể tồn tại trên máy cá nhân (**local repository**) và trên máy chủ Bitbucket (**remote repository**). Git lưu lịch sử thay đổi bằng commit; Bitbucket quản lý repository tập trung để mọi thành viên được cấp quyền cộng tác.

```mermaid
flowchart LR
    A["Máy cá nhân<br/>Thư mục + Git local"] -- "git push" --> B["Bitbucket Cloud<br/>Repository remote"]
    B -- "git clone / git fetch / git pull" --> A
    B --> C["Pull request<br/>review và kiểm tra"]
    C --> D["Nhánh chính<br/>main hoặc tên khác"]
```

Các khái niệm sẽ dùng trong bài:

| Thuật ngữ | Ý nghĩa thực tế |
| --- | --- |
| **Workspace** | Không gian làm việc của nhóm hoặc tổ chức, nơi chứa các repository. |
| **Project** | Cách nhóm các repository theo sản phẩm hoặc mục tiêu trong workspace. |
| **Repository** | Kho Git có lịch sử commit, branch, tag và các tệp được theo dõi. |
| **Local** | Bản repository nằm trên máy bạn. |
| **Remote** | Bản repository được truy cập qua mạng, trong bài này là Bitbucket Cloud. |
| **`origin`** | Tên remote mặc định mà `git clone` thường tạo; tên này có thể khác. |
| **`main`** | Tên thường dùng cho nhánh chính; phải kiểm tra tên nhánh thực tế của repo. |
| **`push` / `fetch` / `pull`** | Đẩy commit lên remote / tải thông tin remote / tải và tích hợp thay đổi vào nhánh local. |

**Phân biệt kết nối và đồng bộ:** Lệnh `git remote -v` chỉ cho biết địa chỉ remote đang cấu hình, chưa chứng minh bạn đăng nhập đúng hoặc có quyền push. Để kiểm tra truy cập thực tế, cần thử đọc remote (ví dụ `git ls-remote origin`) và thực hiện push một commit lên nhánh mà bạn được cấp quyền.

## 2. Điều kiện chuẩn bị

Trước khi thao tác, cần có:

- **Tài khoản Atlassian/Bitbucket** đã được đăng nhập và có quyền tạo repository trong workspace dự định dùng, hoặc được quản trị viên cấp một repository thử nghiệm có quyền ghi.
- **Git** cài trên Windows, macOS hoặc Linux và một terminal (Git Bash, PowerShell, Terminal, v.v.).
- Một trình chỉnh sửa văn bản hoặc IDE và mạng có thể kết nối đến Bitbucket Cloud.
- **Tên repository giả định:** `bitbucket-lab`; **workspace giả định:** `devops-lab-team`. Thay các tên này bằng workspace/repository của chính bạn, không xem URL ví dụ là địa chỉ thật.
- Một thư mục làm việc **chưa có repository Git khác bên trong**. Tránh tạo repo lồng vào repo đang làm việc.

Nên dùng repository **Private** cho thử nghiệm nếu chưa có lý do công khai mã. Chỉ làm việc với mã và dữ liệu bạn được phép sử dụng; không đưa bí mật hoặc mã nguồn nội bộ vào tài khoản/thư mục công cộng.

### 2.1. Kiểm tra Git

Mở terminal và chạy:

```bash
git --version
git config --global user.name
git config --global user.email
```

Nếu Git chưa được cài, cài bản Git phù hợp hệ điều hành từ nguồn chính thức hoặc bộ cài đã được tổ chức phê duyệt; mở lại terminal rồi kiểm tra. Hai lệnh `git config` có thể trả kết quả rỗng trên máy mới. Khi đó thiết lập thông tin dùng để ghi tác giả commit:

```bash
git config --global user.name "Nguyen Van A"
git config --global user.email "ban@example.com"
```

Thay bằng danh tính/email muốn hiển thị trong commit theo chính sách nhóm. Đây **không phải thông tin đăng nhập** Bitbucket và không cấp quyền truy cập repository. `--global` áp dụng cho các repository của tài khoản hệ điều hành hiện tại; nếu muốn khác nhau theo dự án, chạy `git config user.name "..."` và `git config user.email "..."` bên trong repo, bỏ `--global`.

> **Về phiên bản lệnh:** Ví dụ dùng `git switch` (Git tương đối mới). Với bản cũ, có thể thay `git switch -c <branch>` bằng `git checkout -b <branch>`.

## 3. Tạo repository thử nghiệm trên Bitbucket Cloud

Đăng nhập `https://bitbucket.org/`, chọn đúng **workspace**; trong mục Repositories hoặc nút tạo mới, chọn **Create repository** (tên mục có thể thay đổi theo giao diện). Điền:

| Trường | Gợi ý cấu hình | Lý do |
| --- | --- | --- |
| **Workspace** | Workspace thử nghiệm mà bạn có quyền | Xác định tổ chức quản lý repo và quyền thành viên. |
| **Project** | Project thử nghiệm có sẵn hoặc project được phép tạo | Gom các repository liên quan; không nhất thiết phải tạo project mới. |
| **Repository name** | `bitbucket-lab` | Tên dễ nhận biết và không chứa dữ liệu nhạy cảm. |
| **Access level** | **Private** | Hạn chế người ngoài nhóm xem mã. |
| **Version control** | **Git** | Bài tập sử dụng hệ thống quản lý phiên bản Git. |
| **README** | **Có / tạo README** nếu giao diện hỗ trợ | Tạo sẵn một commit trên remote, thuận tiện cho quy trình `clone`. |

Chọn **Create**. Sau khi repo được tạo, mở trang repository và kiểm tra:

1. Tên workspace và repo hiển thị đúng.
2. Mục **Source** (hoặc tương đương) hiển thị `README.md` và một commit khởi tạo.
3. Repository có chế độ riêng tư như mong muốn.
4. Nút **Clone** cung cấp URL SSH hoặc HTTPS.

URL có dạng minh họa:

```text
SSH:   git@bitbucket.org:devops-lab-team/bitbucket-lab.git
HTTPS: https://bitbucket.org/devops-lab-team/bitbucket-lab.git
```

**Hãy sao chép URL trực tiếp từ nút Clone** của repository bạn vừa tạo. Tên hiển thị có thể khác *slug* trong URL (ví dụ dấu cách được chuyển thành dấu gạch), nên không tự đoán đường dẫn.

Nếu tổ chức chỉ cho phép quản trị viên tạo repository, hãy dùng repo thực hành đã được cấp quyền và tiếp tục từ phần kết nối. Không cần thay đổi quyền workspace để học bài này.

## 4. Chọn phương thức xác thực để kết nối máy cá nhân

Git cần xác thực để đọc repository private và đẩy commit. Bitbucket Cloud hỗ trợ các cách kết nối tùy chính sách hiện hành; hai hình thức người học thường gặp là **SSH** và **HTTPS**.

| Phương thức | Dạng URL | Phù hợp khi | Lưu ý |
| --- | --- | --- | --- |
| **SSH** | `git@bitbucket.org:workspace/repo.git` | Thường xuyên phát triển trên máy cá nhân, muốn dùng cặp khóa SSH. | Cần tạo/thêm khóa công khai vào Bitbucket và giữ an toàn khóa riêng. |
| **HTTPS** | `https://bitbucket.org/workspace/repo.git` | Mạng doanh nghiệp ưu tiên HTTPS hoặc dùng công cụ quản lý thông tin đăng nhập. | Có thể yêu cầu token/API token theo cơ chế được Bitbucket Cloud hỗ trợ; không dùng mật khẩu tài khoản nếu nền tảng không chấp nhận. |

**Chỉ cần chọn một phương thức** để hoàn thành bài. Có thể đổi URL remote sau này mà không làm mất lịch sử commit local.

### 4.1. Cách A — Thiết lập SSH

**Bước 1. Kiểm tra khóa hiện có.** Mở thư mục `~/.ssh` của tài khoản hệ điều hành. Nếu đã có một cặp khóa SSH dùng cho Bitbucket, có thể tái sử dụng theo chính sách bảo mật hoặc tạo khóa riêng. **Không ghi đè khóa hiện có** khi chưa rõ ứng dụng nào đang sử dụng.

**Bước 2. Tạo khóa mới khi cần.** Trên Git Bash, macOS Terminal hoặc Linux Terminal:

```bash
ssh-keygen -t ed25519 -C "ban@example.com"
```

Chọn tên file phù hợp khi được hỏi và đặt **passphrase** cho khóa riêng. Ví dụ mặc định thường là `~/.ssh/id_ed25519` (khóa riêng) và `~/.ssh/id_ed25519.pub` (khóa công khai). Nếu đã có file cùng tên, chọn tên khác để không làm mất khóa đang dùng. Việc dùng một tên khóa khác có thể yêu cầu cấu hình SSH để chọn đúng khóa.

**Bước 3. Thêm khóa công khai vào Bitbucket.** Mở file có đuôi `.pub` bằng trình soạn thảo văn bản, sao chép **toàn bộ một dòng khóa công khai**. Trong Bitbucket, mở phần cài đặt tài khoản cá nhân liên quan đến **SSH keys**, chọn thêm khóa mới, đặt nhãn máy và lưu khóa. Vị trí menu có thể khác tùy giao diện.

Ví dụ đọc public key trên Git Bash/macOS/Linux nếu sử dụng tên mặc định:

```bash
cat ~/.ssh/id_ed25519.pub
```

Trên Windows PowerShell:

```powershell
Get-Content $HOME\.ssh\id_ed25519.pub
```

Chỉ sao chép nội dung file `.pub`. **Tuyệt đối không tải lên hoặc chia sẻ `id_ed25519`, passphrase hay bất kỳ khóa riêng nào.** Không đưa khóa riêng vào repository.

**Bước 4. Kiểm tra xác thực SSH.** Sau khi thêm public key:

```bash
ssh -T git@bitbucket.org
```

Lần đầu kết nối, SSH có thể hỏi tin cậy host key. Trước khi đồng ý, hãy **đối chiếu dấu vân tay (fingerprint) máy chủ với tài liệu chính thức của Bitbucket** hoặc thông tin do quản trị viên tin cậy cung cấp. Sau đó kiểm tra thông báo phản hồi: nhận diện được tài khoản là dấu hiệu SSH đã xác thực; Bitbucket không nhất thiết cung cấp shell tương tác.

Nếu dùng tên khóa tùy chỉnh hoặc nhiều khóa, trình SSH có thể không chọn đúng khóa. Khi đó dùng SSH agent hoặc cấu hình `~/.ssh/config` phù hợp với máy. Tránh tắt kiểm tra host key chỉ để làm cho lệnh chạy.

### 4.2. Cách B — Thiết lập HTTPS

Chọn tab **HTTPS** trong hộp thoại Clone để lấy URL. Khi Git cần xác thực, sử dụng phương thức thông tin đăng nhập/tokens mà **Bitbucket Cloud hiện hành** và chính sách tổ chức hỗ trợ. Với token, chỉ cấp phạm vi quyền tối thiểu cần thiết cho repository (đọc để clone, quyền ghi khi cần push), và đặt thời hạn nếu có thể.

Một số môi trường dùng Git Credential Manager hoặc trình quản lý mật khẩu của hệ điều hành để xác thực và lưu trữ thông tin an toàn. Nếu trình xác thực mở trang đăng nhập, thực hiện theo quy trình được hỗ trợ. Không đưa token vào lệnh Git, URL chứa username/password, file `.gitconfig`, log terminal, ảnh chụp hoặc commit.

> **Lưu ý:** Cách cấp token, tên loại token và các quyền được Bitbucket Cloud hỗ trợ có thể thay đổi. Dựa vào hướng dẫn xác thực mới nhất của Bitbucket và quản trị viên workspace, thay vì dùng một hướng dẫn cũ về app password.

## 5. Clone repository từ Bitbucket xuống máy cá nhân

**Đây là luồng chính của bài:** Repository trên Bitbucket đã có README và commit khởi tạo.

**Bước 1.** Mở terminal tại **thư mục cha** muốn lưu dự án, không đứng bên trong một repository Git khác.

**Bước 2.** Clone bằng URL sao chép từ nút Clone. Ví dụ nếu chọn SSH:

```bash
git clone git@bitbucket.org:devops-lab-team/bitbucket-lab.git
cd bitbucket-lab
```

Hoặc nếu chọn HTTPS:

```bash
git clone https://bitbucket.org/devops-lab-team/bitbucket-lab.git
cd bitbucket-lab
```

Chạy **một** trong hai lệnh `git clone`, không clone hai lần vào cùng thư mục. Lệnh clone tải lịch sử commit, tạo thư mục dự án và thường thiết lập remote tên `origin`.

**Bước 3.** Xác minh repo local đang trỏ đúng nơi:

```bash
git status
git remote -v
git branch --show-current
git log --oneline -3
git ls-remote origin
```

Diễn giải kết quả:

- `git status` báo đang ở trong repository, cho biết nhánh hiện tại và trạng thái file. Ngay sau clone thường chưa có chỉnh sửa local.
- `git remote -v` hiển thị URL fetch/push của `origin`. Đối chiếu workspace và repository để tránh push nhầm.
- `git branch --show-current` cho biết nhánh đang checkout; có thể là `main` hoặc tên khác.
- `git log --oneline -3` hiển thị commit khởi tạo đã có trên remote.
- `git ls-remote origin` yêu cầu Git kết nối remote và liệt kê tham chiếu; thành công xác nhận khả năng **đọc** repo, nhưng chưa chứng minh quyền **ghi**.

Nếu `ls-remote` thất bại, hãy xử lý xác thực/quyền trước khi sửa mã. Không cần xóa và clone lại khi chỉ sai phương thức xác thực.

## 6. Tạo thay đổi đầu tiên và push lên Bitbucket

Để giữ lịch sử nhánh chính rõ ràng và chuẩn bị cho code review, thực hành trên một **feature branch**.

### Bước 1 — Tạo nhánh mới

Trong thư mục `bitbucket-lab` vừa clone:

```bash
git switch -c feature/first-note
git branch --show-current
```

Lệnh thứ nhất tạo và chuyển sang nhánh `feature/first-note` từ commit hiện tại. Nếu nhánh đã tồn tại, chọn tên khác hoặc dùng `git switch feature/first-note` để chuyển tới nhánh đó.

### Bước 2 — Thêm nội dung bằng trình soạn thảo

Tạo tệp `practice.md` ở **gốc repository**, nội dung ví dụ:

```markdown
# Bitbucket lab

Đây là thay đổi đầu tiên từ máy cá nhân.

- Repo được clone từ Bitbucket Cloud.
- Thay đổi nằm trên nhánh feature/first-note.
- Mục tiêu: kiểm tra quy trình Git local -> Bitbucket remote.
```

Lưu tệp dưới định dạng UTF-8. Bạn cũng có thể sửa một đoạn trong `README.md`, nhưng chỉ thêm `practice.md` giúp dễ quan sát thay đổi hơn.

### Bước 3 — Kiểm tra diff và commit

```bash
git status
git add practice.md
git diff --cached
git commit -m "docs: add first Bitbucket practice note"
git log --oneline -2
```

- `git status` xác định file mới/chưa theo dõi hoặc file đã được stage.
- `git add` đưa đúng file được chọn vào staging area.
- `git diff --cached` cho thấy nội dung sắp được ghi vào commit.
- `git commit` tạo commit **trên máy local**; commit chưa tự động xuất hiện trên Bitbucket.

Không dùng `git add .` một cách máy móc khi thư mục chứa file cấu hình bí mật, dữ liệu cá nhân hoặc các thư mục sinh ra khi build. Kiểm tra danh sách file trước khi commit.

### Bước 4 — Push nhánh lên remote

```bash
git push -u origin feature/first-note
```

Tham số `-u` thiết lập quan hệ theo dõi (*upstream*) giữa nhánh local và nhánh remote tương ứng. Các lần push sau khi đang ở nhánh đó thường chỉ cần `git push`. Khi thông báo lệnh thành công, vào trang Bitbucket, chọn danh sách **Branches** và kiểm tra nhánh `feature/first-note` đã xuất hiện.

Tiếp tục kiểm chứng:

```bash
git status -sb
git branch -vv
git rev-parse HEAD
```

`git status -sb` cho biết trạng thái ngắn gọn và thông tin tracking. `git branch -vv` cho biết nhánh local liên kết với remote nào. `git rev-parse HEAD` trả về commit SHA đang checkout, có thể đối chiếu với commit mới trên Bitbucket.

### Bước 5 — Tạo pull request (tùy quyền và quy trình nhóm)

Trong Bitbucket, tạo PR từ **source** `feature/first-note` vào **destination** là nhánh chính thật của repo (thường là `main`). Mô tả ngắn nội dung thay đổi, thêm người review nếu có và tuân thủ merge checks của workspace.

Nếu repo thử nghiệm có người review, dùng PR để thực hành nhận góp ý trước khi merge. Nếu bạn không có quyền merge hoặc chưa đủ điều kiện phê duyệt/CI, **giữ PR mở** và ghi lại trạng thái thay vì tìm cách bỏ qua bảo vệ nhánh. Mục tiêu cốt lõi của bài là xác minh clone và push thành công; merge là bước nối sang quy trình cộng tác.

## 7. Trường hợp khác: đã có dự án local, muốn đẩy lên Bitbucket

Phần 5 giả định remote có README. Nếu bạn **đã có thư mục dự án local** và muốn đưa dự án lên Bitbucket, nên tạo một **repository remote trống** (không tạo README, `.gitignore` hoặc license trên Bitbucket) để tránh hai lịch sử commit độc lập.

Trong thư mục gốc của dự án, trước hết kiểm tra xem đây đã là Git repository hay chưa:

```bash
git status
git remote -v
```

Nếu `git status` báo “not a git repository” và bạn chắc chắn đang ở đúng thư mục dự án, hãy khởi tạo:

```bash
git init
```

**Trước lần commit đầu**, tạo `.gitignore` phù hợp dự án. Ví dụ với Node.js:

```gitignore
node_modules/
dist/
.env
.env.*
!.env.example
*.log
```

File `.gitignore` chỉ ngăn các file **chưa được Git theo dõi** được thêm tự động; nó không xóa bí mật đã nằm trong lịch sử Git. Không thêm token, mật khẩu, khóa SSH hoặc dữ liệu nhạy cảm vào repository.

Kiểm tra và commit:

```bash
git status
git add README.md .gitignore
git diff --cached
git commit -m "chore: initialize repository"
git branch -M main
```

Ví dụ này giả định dự án có `README.md` và `.gitignore`; thay danh sách file bằng file thật của bạn. Nếu dự án đã có commit, không cần chạy `git init` hoặc commit khởi tạo lại; trước khi đổi tên nhánh hãy thống nhất chính sách đặt tên với nhóm.

Sau đó thêm URL của **remote trống**:

```bash
git remote add origin git@bitbucket.org:devops-lab-team/bitbucket-lab.git
git remote -v
git push -u origin main
```

Thay URL và kiểm tra nó thuộc repository dự định sử dụng. Nếu remote `origin` đã có, hãy xem `git remote -v` trước; **chỉ khi biết rõ URL đúng** mới dùng:

```bash
git remote set-url origin git@bitbucket.org:devops-lab-team/bitbucket-lab.git
```

Nếu remote đã có README/commit riêng, đừng ép lịch sử local đè lên bằng `git push --force`. Cách đơn giản, an toàn cho người mới là **clone repo remote có sẵn**, sao chép file nguồn cần thiết vào bản clone, kiểm tra nội dung, commit rồi push nhánh tính năng/PR. Với repo đang dùng chung, cần phối hợp nhóm để tránh ghi đè công việc của người khác.

| Tình huống ban đầu | Quy trình phù hợp |
| --- | --- |
| Repo Bitbucket đã có commit/README | **Clone** repo về máy → chỉnh sửa → commit → push nhánh. |
| Dự án local chưa có Git, remote Bitbucket trống | **git init** → tạo commit → **git remote add origin** → push. |
| Dự án local đã có Git, remote Bitbucket trống | Kiểm tra branch/remote → thêm hoặc sửa remote có chủ đích → push. |
| Cả local và remote có lịch sử commit riêng | Xem xét tích hợp lịch sử theo kế hoạch; với bài thực hành, ưu tiên clone remote rồi chuyển mã vào. |

## 8. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `git: command not found` hoặc Git không được nhận diện | Git chưa cài hoặc terminal chưa cập nhật đường dẫn | Cài/kiểm tra Git, mở lại terminal, chạy `git --version`. |
| `Permission denied (publickey)` | Chưa thêm đúng public key, SSH agent không nạp khóa hoặc dùng nhầm tài khoản | Kiểm tra khóa `.pub` trong tài khoản Bitbucket, cấu hình SSH và thử `ssh -T git@bitbucket.org`. |
| HTTPS trả `401` hoặc yêu cầu xác thực liên tục | Credential cũ/không hợp lệ hoặc sai cơ chế token | Dùng đúng phương thức xác thực hiện được hỗ trợ; cập nhật credential an toàn bằng trình quản lý thông tin đăng nhập. |
| `403` hoặc `repository not found` | Sai workspace/slug, không được cấp quyền, hoặc URL sai | So khớp URL từ nút Clone, xác nhận tài khoản và quyền đọc/ghi với chủ workspace. |
| `fatal: not a git repository` | Terminal đang ở sai thư mục | Chuyển vào thư mục repo đã clone; kiểm tra bằng `git status`. |
| `remote origin already exists` | Repo đã khai báo `origin` | Xem `git remote -v`; chỉ sửa URL nếu chắc chắn cấu hình hiện tại sai. |
| `src refspec main does not match any` | Nhánh không tên `main` hoặc chưa có commit | Kiểm tra `git branch --show-current`, `git status`; tạo commit và dùng đúng tên nhánh. |
| `non-fast-forward` / `rejected` | Remote đã có commit chưa được tích hợp ở local | Kiểm tra nhánh và commit từ remote; fetch/pull hoặc làm PR phù hợp, không force push để “sửa nhanh”. |
| Push vào `main` bị chặn | Nhánh có branch restriction hoặc thiếu quyền | Push lên feature branch và tạo PR theo quy trình được cấp phép. |
| SSH báo host key thay đổi | Khóa máy chủ lưu trên máy không khớp kết nối hiện tại | Dừng lại, kiểm chứng fingerprint qua kênh tin cậy và hỏi quản trị viên trước khi sửa `known_hosts`. |

### Quy trình chẩn đoán ngắn

Khi gặp lỗi kết nối, kiểm tra theo thứ tự:

```bash
git --version
git status
git remote -v
git branch --show-current
git ls-remote origin
```

1. **Git chạy được không?** Nếu chưa, sửa cài đặt Git.
2. **Đang ở đúng repository local không?** Kiểm tra thư mục và tên nhánh.
3. **Remote đúng workspace/repo không?** So URL với Bitbucket.
4. **Đọc được remote không?** Nếu không, kiểm tra mạng, SSH/HTTPS và quyền truy cập.
5. **Push có bị từ chối không?** Nếu có, đọc thông báo về quyền nhánh, tracking hoặc lịch sử commit.

Tránh dùng `sudo`, tắt kiểm tra TLS/SSH hoặc `--force` để che lỗi xác thực. Những cách này có thể tạo nguy cơ bảo mật hoặc mất lịch sử của đồng đội.

## 9. Thói quen an toàn khi sử dụng repository

Ngay từ repository thử nghiệm, nên thực hiện các nguyên tắc sẽ cần đến khi triển khai DevOps thực tế:

1. **Chọn đúng workspace và mức riêng tư.** Không giả định repo demo mặc nhiên không chứa dữ liệu cần bảo vệ.
2. **Phân quyền tối thiểu.** Chỉ cấp quyền ghi cho người phải đóng góp; không chia sẻ khóa riêng hoặc token cho cả nhóm.
3. **Bảo vệ nhánh chính.** Với dự án nhiều người, dùng feature branch, pull request, review và merge checks phù hợp thay vì push thẳng vào nhánh phát hành.
4. **Tách mã và bí mật.** Lưu cấu hình mẫu `.env.example` khi cần, không lưu `.env` thật; dùng cơ chế quản lý secret khi sau này thiết lập Pipelines.
5. **Kiểm tra trước push.** Đọc `git status` và `git diff --cached`, tránh vô tình commit dữ liệu cá nhân, tệp nặng hoặc kết quả build.
6. **Xác minh bằng commit SHA.** Khi pipeline và quy trình phát hành được bổ sung, SHA giúp gắn một lần build/deploy với đúng phiên bản mã.
7. **Thu hồi quyền khi không còn dùng.** Gỡ khóa SSH cũ, token hết nhu cầu và quyền thành viên không còn hợp lệ.

Các tính năng **Bitbucket Pipelines, webhook và runner** chưa cần cấu hình để hoàn thành bài này. Tuy vậy, repository và cách truy cập an toàn là điểm xuất phát cho CI/CD sau này: mỗi lần push/PR có thể được kiểm thử tự động, kiểm soát merge và phát hành theo chính sách.

## 10. Bài thực hành và tiêu chí nghiệm thu

**Bối cảnh:** Bạn vừa tham gia một nhóm DevOps, được phép tạo repo `bitbucket-lab` trong workspace thử nghiệm và cần chứng minh máy cá nhân có thể gửi thay đổi qua Git.

Thực hiện theo thứ tự:

1. Kiểm tra `git --version`, thiết lập `user.name`/`user.email` cho commit.
2. Tạo repo **Private** trên Bitbucket Cloud, có README khởi tạo; ghi lại workspace và URL Clone.
3. Chọn **SSH** hoặc **HTTPS**, cấu hình xác thực theo tài khoản được cấp quyền.
4. Clone repo, chạy `git remote -v`, `git branch --show-current` và `git ls-remote origin`.
5. Tạo nhánh `feature/first-note`, thêm `practice.md`, review staged diff và commit.
6. Push với `git push -u origin feature/first-note`; đối chiếu SHA local với commit hiển thị trên Bitbucket.
7. Tạo PR vào nhánh chính nếu nhóm cho phép; ghi nhận trạng thái review/merge checks thay vì bỏ qua chúng.
8. Viết 3–5 câu mô tả phương thức kết nối đã chọn, cách xác nhận quyền đọc/ghi và một lỗi bạn biết cách xử lý.

**Minh chứng cần nộp:** URL repo thử nghiệm (không chứa token), tên nhánh, commit SHA, kết quả push và ảnh/link PR nếu có. Không đính kèm khóa riêng, passphrase, API token hoặc log chứa thông tin xác thực.

**Đạt yêu cầu khi:**

- Repository thuộc workspace đúng và có quyền truy cập như dự định.
- `git remote -v` trỏ đến đúng repo, `git ls-remote origin` đọc được remote.
- Nhánh `feature/first-note` và commit mới xuất hiện trên Bitbucket sau push.
- Bạn giải thích được sự khác biệt giữa **commit local**, **push remote** và **merge PR**.
- Không có bí mật bị đưa lên repository.

## 11. Câu hỏi tự kiểm tra

**1. `git clone` khác `git init` thế nào?**  
`git clone` tạo bản local từ repository đã có; `git init` khởi tạo repository Git trong thư mục local hiện tại. Sau `git init`, muốn kết nối Bitbucket cần thêm remote.

**2. `origin` có nghĩa là Bitbucket không?**  
Không. `origin` chỉ là tên remote thường được Git đặt khi clone; URL có thể trỏ đến Bitbucket hoặc máy chủ Git khác.

**3. Tại sao `git commit` thành công nhưng trên Bitbucket chưa thấy file?**  
Vì commit ban đầu chỉ nằm trong lịch sử local. Cần push đúng nhánh đến remote để Bitbucket nhận được commit.

**4. `git ls-remote origin` thành công có bảo đảm push được không?**  
Không. Lệnh này xác minh khả năng truy cập đọc remote; quyền ghi có thể bị hạn chế hoặc branch có quy tắc bảo vệ.

**5. Có nên chèn token vào URL HTTPS để không bị hỏi mật khẩu?**  
Không. Token trong URL có thể lộ qua lịch sử lệnh, cấu hình hoặc log. Hãy dùng cơ chế xác thực/credential manager được hỗ trợ.

**6. Làm gì khi remote có README nhưng local đã có commit khởi tạo độc lập?**  
Đánh giá lịch sử ở cả hai nơi; với bài lab, an toàn nhất là clone remote, đưa file cần thiết vào bản clone, commit và push nhánh thay vì force push.

## Tóm tắt

Để bắt đầu làm việc với Bitbucket trên máy cá nhân, hãy tạo một **repository thử nghiệm** thuộc workspace được phép, cấu hình Git và xác thực, dùng **clone** để lấy repo đã có về máy, tạo thay đổi trên nhánh riêng rồi **commit và push**. Các lệnh `git remote -v`, `git ls-remote origin`, `git status` và `git rev-parse HEAD` cung cấp bằng chứng rõ ràng rằng bạn đang làm việc với đúng kho và đúng phiên bản mã. Đây là nền tảng để bước tiếp theo quản lý pull request, code review, merge checks và tích hợp CI/CD an toàn.
