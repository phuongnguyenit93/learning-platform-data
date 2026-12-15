# Đưa mã nguồn có sẵn từ máy cá nhân lên Bitbucket

## 1. Mục tiêu và phạm vi

Một dự án thường bắt đầu trên máy cá nhân: đã có mã nguồn, tài liệu và cấu hình chạy thử, nhưng chưa có nơi lưu trữ chung để đồng đội cộng tác. Đưa mã nguồn lên **Bitbucket Cloud** giúp nhóm sử dụng repository Git trong một workspace, phân quyền thành viên, phát triển bằng branch, mở pull request (PR), code review và về sau tích hợp Bitbucket Pipelines, webhook hoặc runner để kiểm tra và phát hành theo quy trình.

Bài thuộc chương **Kho mã** và tập trung vào thao tác **đưa dự án đang nằm trên máy lên một repository Bitbucket Cloud**. Sau khi học, bạn có thể:

- Xác định dự án đã được Git quản lý hay mới chỉ là một thư mục chứa file.
- Tạo repository Bitbucket Cloud trống trong đúng workspace, project và chế độ riêng tư.
- Chuẩn bị file cần theo dõi, `.gitignore`, danh tính commit và phương thức xác thực Git.
- Đưa mã lên remote bằng `git init`/`git add`/`git commit`/`git remote`/`git push` theo từng tình huống.
- Giữ nguyên lịch sử Git đã có, xử lý remote khác `origin` và tránh ghi đè nội dung đã tồn tại.
- Xác minh kết quả trên Bitbucket, nêu cách cộng tác tiếp theo và xử lý các lỗi thường gặp.

> **Phạm vi phiên bản:** Hướng dẫn áp dụng cho **Bitbucket Cloud** tại `https://bitbucket.org`, sử dụng Git CLI. Bitbucket Data Center có khác biệt về giao diện và cách quản lý xác thực. Các nút trong Cloud có thể đổi tên hoặc vị trí theo phiên bản.

## 2. Chọn đúng quy trình trước khi thực hiện

Đứng trong thư mục gốc của dự án và chạy:

```bash
git --version
git status
```

Nếu `git status` trả về thông báo `fatal: not a git repository`, thư mục chưa được Git quản lý; chọn **Trường hợp A**. Nếu Git hiển thị nhánh và trạng thái file, dự án đã là repository Git; chọn **Trường hợp B**.

| Tình huống | Cách làm phù hợp | Điều cần bảo vệ |
| --- | --- | --- |
| **A. Chỉ có file mã nguồn, chưa có `.git`** | Tạo repo **trống** trên Bitbucket; khởi tạo Git ở máy, kiểm tra file, tạo commit đầu tiên rồi push. | Không đưa bí mật, file build và dữ liệu cá nhân vào commit đầu tiên. |
| **B. Dự án local đã là repository Git** | Tạo repo **trống** trên Bitbucket; giữ lịch sử hiện có, thêm một remote mới hoặc cấu hình remote thích hợp rồi push nhánh. | Không xóa lịch sử hoặc ghi đè remote cũ ngoài ý muốn. |
| **C. Repo Bitbucket đã có commit/README** | Xác minh và phối hợp tích hợp với lịch sử remote; có thể clone remote rồi thêm file vào nhánh làm việc để tạo PR. | Tránh force push hoặc ép hợp nhất hai lịch sử không liên quan. |

Sơ đồ quyết định:

```mermaid
flowchart TD
    A["Dự án trên máy"] --> B{"git status có nhận diện repo?"}
    B -- "Không" --> C["A: Kiểm tra .gitignore, git init, commit"]
    B -- "Có" --> D["B: Kiểm tra branch, commit, remote"]
    C --> E{"Repository Bitbucket đã có commit?"}
    D --> E
    E -- "Chưa: repo trống" --> F["Kết nối remote và push"]
    E -- "Rồi: repo có lịch sử" --> G["Xem lịch sử, chọn cách tích hợp an toàn"]
    F --> H["Kiểm tra Source / Commits / Branches"]
    G --> H
```

**Lưu ý:** `git init` không tải mã lên Internet; `git commit` chỉ ghi lịch sử ở máy; `git push` mới gửi commit lên Bitbucket. `git clone` phù hợp khi bạn muốn lấy một repo từ Bitbucket về máy, còn bài này bắt đầu từ **mã đã có sẵn ở máy**.

## 3. Chuẩn bị quyền truy cập và repository trên Bitbucket Cloud

### 3.1. Điều kiện tối thiểu

Bạn cần Git CLI hoạt động, tài khoản Atlassian truy cập được Bitbucket Cloud và quyền **tạo repository** trong workspace được chọn hoặc một repository trống do quản trị viên tạo sẵn. Để push, tài khoản cần quyền ghi phù hợp và không bị branch restriction chặn thao tác. Nếu không có quyền, cần người quản trị workspace/repository hỗ trợ.

Ngoài ra, nên xác định:

- **Workspace ID** và **repository slug** của nhóm.
- Repository sẽ là **Private** hay **Public**; mã nguồn công ty thông thường cần Private trừ khi đã được phê duyệt công khai.
- **Project** mà repository sẽ thuộc về (project trong Bitbucket dùng để tổ chức các repository).
- Tên nhánh chính dự kiến, ví dụ `main`; không mặc định mọi dự án đều có nhánh `main`.
- Có chính sách branch restrictions, review hoặc CI/CD áp dụng cho lần đưa mã đầu tiên không.

### 3.2. Tạo repository **trống**

1. Đăng nhập [Bitbucket Cloud](https://bitbucket.org/), chọn **Create → Repository**.
2. Chọn đúng **Workspace** và **Project** theo yêu cầu của nhóm.
3. Nhập **Repository name**; Bitbucket sử dụng tên/slug tương ứng trong đường dẫn repo.
4. Chọn **Git** nếu giao diện có lựa chọn loại hệ thống quản lý phiên bản.
5. Giữ repository là **Private**, trừ khi nhóm đã đồng ý công khai mã.
6. Tại mục **Include a README?**, chọn **No** vì dự án đã có file trên máy và mục tiêu là đẩy lịch sử local lên **remote trống**.
7. Chọn **Create**. Kiểm tra trang Source của repository mới chưa có commit.

> **Vì sao chọn No cho README?** Nếu tạo README ngay trên Bitbucket, remote sẽ có commit ban đầu. Khi đó push lịch sử local độc lập có thể bị từ chối vì hai phía không có chung tổ tiên. Với repo mới dùng để nhập mã từ máy, tạo remote trống sẽ đơn giản và an toàn hơn.

### 3.3. Lấy URL remote chính xác

Từ repository vừa tạo, chọn **Clone** để xem địa chỉ SSH hoặc HTTPS. Ví dụ giả định:

```text
SSH:   git@bitbucket.org:team-example/sample-app.git
HTTPS: https://bitbucket.org/team-example/sample-app.git
```

Trong ví dụ, `team-example` là **workspace ID**, `sample-app` là **repository slug**. Hãy thay bằng giá trị trên Bitbucket của bạn, không sao chép nguyên URL ví dụ.

### 3.4. Xác thực Git: SSH hoặc HTTPS

| Cách | Chuẩn bị | Ghi chú |
| --- | --- | --- |
| **SSH** | Tạo/có SSH key cá nhân, thêm **public key** vào tài khoản Bitbucket hoặc cấu hình khác được tổ chức cho phép. | Dùng URL SSH từ nút Clone; không chia sẻ private key. |
| **HTTPS** | Dùng Git Credential Manager hoặc API token Bitbucket với phạm vi quyền thích hợp. | Nên để trình quản lý thông tin xác thực lưu token an toàn; tránh đặt token trong URL. |

Với **API token** dùng cho Git qua HTTPS, Atlassian quy định scope **`read:repository:bitbucket`** để đọc/clone và thêm **`write:repository:bitbucket`** để push. Khi Git yêu cầu mật khẩu HTTPS, nhập **API token**, dùng Bitbucket username đúng chữ hoa/thường khi được yêu cầu. Các **app password** Bitbucket cũ đã ngừng được hỗ trợ từ ngày **9/6/2026**; không xây dựng quy trình mới dựa trên chúng.

Với URL có Bitbucket username, một ví dụ dạng an toàn hơn việc nhúng token là:

```text
https://<bitbucket-username>@bitbucket.org/<workspace-id>/<repository-slug>.git
```

Chỉ dùng đúng username của tài khoản và nhập API token qua prompt hay credential manager nếu phương thức này được áp dụng. **Không viết** `https://username:token@...` vào lệnh, ghi chú, file cấu hình hoặc ảnh chụp màn hình.

Tham khảo: [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/), [Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/) và [Change the remote URL](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/).

## 4. Kiểm tra dự án và lọc file trước lần push đầu tiên

Đây là bước quan trọng nhất về bảo mật khi đưa mã lên một repository mới. Trước khi chạy `git add`, rà soát thư mục gốc của dự án, cấu hình môi trường và file nhạy cảm.

| Nên đưa vào Git | Thường không nên đưa vào Git |
| --- | --- |
| Source code, file cấu hình mẫu không chứa secret | `.env` chứa khóa API hoặc mật khẩu thật |
| `README.md`, tài liệu cài đặt, tài liệu kiến trúc | Private key, certificate key, token truy cập |
| Lockfile cần thiết cho build tái lập (theo chuẩn dự án) | `node_modules/`, `dist/`, cache, log, file biên dịch |
| Test, cấu hình lint và CI không có bí mật | Database dump nhạy cảm, dữ liệu khách hàng, file cá nhân |

### 4.1. Chuẩn bị `.gitignore`

Trong thư mục dự án, mở hoặc tạo `.gitignore` nếu chưa có. Ví dụ dành cho dự án Node.js (chỉ là mẫu, cần chỉnh theo công nghệ thực tế):

```gitignore
# Tài nguyên được cài đặt hoặc sinh tự động
node_modules/
dist/
coverage/
*.log

# Bí mật môi trường; chỉ đưa bản mẫu vào Git
.env
.env.*
!.env.example

# File tùy biến theo máy
.DS_Store
Thumbs.db
```

`.gitignore` giúp Git bỏ qua các file **chưa được theo dõi**; nó **không tự xóa** file đã có trong lịch sử commit trước đó. Nếu nghi ngờ mã bí mật đã được commit, cần thay/thu hồi thông tin xác thực và xử lý lịch sử bằng quy trình bảo mật của nhóm trước khi push.

### 4.2. Rà soát trước khi commit

Các lệnh có ích:

```bash
git status --short
git diff --stat
git diff --check
```

Với dự án **chưa khởi tạo Git**, hãy thực hiện những lệnh này **sau** `git init`; riêng `git diff` chưa hiển thị nội dung file *untracked*. Sau khi stage, dùng `git diff --cached` để xem những gì sắp đi vào commit. Mục tiêu không phải đưa mọi file trong thư mục lên Git, mà là đưa **đúng tài liệu, mã nguồn và cấu hình không nhạy cảm**.

Nếu có ảnh, video, dataset hoặc file nhị phân lớn cần quản lý theo phiên bản, cân nhắc **Git LFS** theo chính sách dung lượng của Bitbucket; không xem Git LFS là cách bảo vệ dữ liệu bí mật. [Tìm hiểu Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/).

## 5. Trường hợp A — Mã nguồn mới chỉ có trên máy, chưa có Git

Giả sử dự án nằm trong thư mục `sample-app` và bạn đã tạo **repository trống** `team-example/sample-app` trên Bitbucket.

### Bước 1: Mở terminal tại thư mục gốc

```bash
cd sample-app
git init
git status
```

Lệnh `git init` tạo thư mục ẩn `.git`, nơi Git quản lý metadata và lịch sử phiên bản. Các file ứng dụng hiện tại **chưa tự được commit**.

### Bước 2: Cấu hình danh tính tác giả commit

Kiểm tra:

```bash
git config user.name
git config user.email
```

Nếu chưa đúng, đặt tên/email được nhóm chấp thuận cho **repo hiện tại**:

```bash
git config user.name "Nguyen Van An"
git config user.email "an@example.com"
```

Đây là dữ liệu tác giả commit Git; không đồng nghĩa Bitbucket username hoặc mật khẩu đăng nhập. Không bắt buộc đặt `--global` nếu chỉ muốn áp dụng cho dự án này.

### Bước 3: Stage file sau khi đã loại bỏ dữ liệu không phù hợp

Tạo/kiểm tra `.gitignore`, sau đó:

```bash
git add .
git status
git diff --cached --stat
git diff --cached --check
git diff --cached
```

**Dừng lại nếu** danh sách stage có `.env` thật, credential, file nhị phân quá lớn hoặc thay đổi không thuộc dự án. Gỡ những file đó khỏi staging và điều chỉnh `.gitignore` trước khi đi tiếp. `git add .` chỉ phù hợp khi bạn đã kiểm tra toàn bộ nội dung.

### Bước 4: Tạo commit đầu tiên và thống nhất nhánh `main`

```bash
git commit -m "chore: import existing project"
git branch -M main
git log -1 --oneline
git status
```

Trong quy trình này, `git branch -M main` đặt tên nhánh local hiện tại là `main` sau khi có commit đầu tiên. Chỉ thực hiện khi **nhánh mới chưa có người khác phụ thuộc**; đối với một repo local vừa `git init`, thao tác đổi tên nhánh này là hợp lý. Nếu nhóm dùng `master` hoặc tên khác, hãy thay tên cho nhất quán.

### Bước 5: Kết nối repository trên Bitbucket

```bash
git remote add origin git@bitbucket.org:team-example/sample-app.git
git remote -v
```

Nếu dùng HTTPS, thay địa chỉ SSH bằng URL HTTPS từ Bitbucket, không thêm token vào URL. Kết quả `git remote -v` phải trỏ tới **đúng workspace và repository** mà bạn định nhập mã.

### Bước 6: Push commit đầu tiên

```bash
git push -u origin main
```

`-u` thiết lập upstream cho nhánh local: những lần sau, khi đang ở nhánh đó, thông thường có thể sử dụng `git push` và `git pull` theo remote đã liên kết. Nếu nhánh mặc định Bitbucket được đặt tên khác, phối hợp quản trị viên chọn nhánh đích nhất quán sau khi push.

### Bước 7: Xác minh trên Bitbucket

Vào repo `team-example/sample-app`, mở **Source** để xem file `README.md`, source code và các thư mục đã push. Mở **Commits** để tìm commit `chore: import existing project`; mở **Branches** để thấy nhánh `main`. Kiểm tra thêm rằng file bí mật, thư mục build hoặc dữ liệu cá nhân **không** xuất hiện.

Lưu ý: Push thành công tạo bản lưu trữ trên remote; không đồng nghĩa file đã được build, triển khai hay chạy thành công. Các kiểm tra chất lượng và quy trình phát hành cần thiết lập riêng.

## 6. Trường hợp B — Dự án local đã có Git và lịch sử commit

Trường hợp này phổ biến khi dự án từng được phát triển riêng, đã có nhiều commit hoặc đang dùng Git remote của nền tảng khác. **Mục tiêu là giữ nguyên lịch sử**, không `git init` lại hoặc xóa thư mục `.git`.

### Bước 1: Xác định trạng thái hiện tại

```bash
cd sample-app
git status
git branch --show-current
git log -5 --oneline
git remote -v
```

Đọc kết quả trước khi quyết định remote:

- Nếu `git remote -v` **không hiển thị** remote, có thể đặt Bitbucket làm `origin`.
- Nếu đã có `origin` trỏ tới nơi khác (ví dụ GitHub, GitLab hoặc server nội bộ), không tự động ghi đè. Dùng remote tên `bitbucket` để bảo toàn remote đang sử dụng.
- Nếu đã có `origin` trỏ đúng Bitbucket mong muốn, chỉ cần xác nhận quyền và push.
- Nếu đang có file chưa commit, hãy giải quyết và rà soát chúng trước khi nhập mã; **push chỉ gửi các commit**, không gửi thay đổi chưa commit.

### Bước 2: Chỉ thêm remote phù hợp

**Nếu repo chưa có remote:**

```bash
git remote add origin git@bitbucket.org:team-example/sample-app.git
git remote -v
```

**Nếu repo đã có `origin` khác và muốn giữ remote cũ:**

```bash
git remote add bitbucket git@bitbucket.org:team-example/sample-app.git
git remote -v
```

Ví dụ thứ hai tạo hai đích độc lập: `origin` vẫn dùng cho hệ thống cũ, còn `bitbucket` dùng cho Bitbucket Cloud. Khi sau này nhóm quyết định chuyển hẳn sang Bitbucket làm nguồn chính, cần thống nhất thời điểm và cấu hình upstream phù hợp; không đổi remote ngầm giữa chừng.

### Bước 3: Kiểm tra nhánh cần đưa lên

```bash
git branch --show-current
git branch --list
git status
```

Giả sử nhánh hiện tại tên `main`, đang sạch và các commit đã phù hợp để chia sẻ. Nếu nhánh bạn đang sử dụng là `master` hoặc tên khác, **dùng tên nhánh thực tế** khi push; không đổi tên một nhánh đang được đồng đội theo dõi nếu chưa thống nhất.

### Bước 4: Push nhưng giữ lịch sử commit

Nếu Bitbucket đã được cấu hình là `origin`:

```bash
git push -u origin main
```

Nếu thêm remote mới tên `bitbucket`, bạn có thể push mà **không đổi upstream hiện tại**:

```bash
git push bitbucket main
```

Với repository có nhiều nhánh hoặc tag, hãy xác định cái nào được phép chuyển. Ví dụ chỉ gửi thêm nhánh và tag cần thiết:

```bash
git push bitbucket feature/onboarding
git push bitbucket v1.0.0
```

Chỉ dùng các lệnh trên nếu nhánh `feature/onboarding` hoặc tag `v1.0.0` **thực sự tồn tại** trong repo local. Khi đang thực hiện **di chuyển toàn bộ repository**, có thể cần `git push <remote> --all` và `git push <remote> --tags`; thao tác này đưa nhiều lịch sử lên Bitbucket, nên phải rà soát các branch/tag cũ và bí mật có trong lịch sử trước khi làm. Không dùng `git push --mirror` trên repository đích đang có dữ liệu nếu chưa có kế hoạch di chuyển được phê duyệt: `--mirror` có thể ghi đè/xóa ref trên remote.

### Bước 5: Kiểm tra lịch sử và nhánh

Đối chiếu trong Bitbucket:

- File ứng dụng hiển thị ở tab **Source** tại nhánh bạn vừa push.
- Tab **Commits** chứa chuỗi commit cũ, không chỉ commit mới nhất.
- Tab **Branches** có nhánh dự định chia sẻ.
- Các tag quan trọng nếu được push xuất hiện ở vị trí quản lý tag.

Nếu muốn nhánh vừa push trở thành **default branch** của repo, cần người có quyền chỉnh cài đặt repo cập nhật đúng nhánh trong Bitbucket. Không suy rằng `git push -u ... main` luôn tự thay đổi default branch của một remote đã có lịch sử.

## 7. Trường hợp C — Bitbucket đã có README hoặc commit trước đó

Trong lúc tạo repo, đôi khi bạn đã chọn khởi tạo `README.md`, `.gitignore` hoặc đồng nghiệp đã push một commit. Lúc này local và remote có thể có **hai lịch sử độc lập**, nên `git push` có thể báo `non-fast-forward`.

### 7.1. Kiểm tra nguyên nhân thay vì force push

Ví dụ khi local đã có remote `origin`:

```bash
git remote -v
git ls-remote --heads origin
git fetch origin
git branch -a
```

`git ls-remote --heads origin` liệt kê các nhánh mà remote đang quảng bá. Nếu có `refs/heads/main` hoặc nhánh khác, repo không trống. `git fetch origin` tải thông tin lịch sử từ remote nhưng **chưa tự hợp nhất** với nhánh local.

**Không** giải quyết bằng `git push --force`. Lệnh này có thể thay thế con trỏ nhánh của đồng đội, làm mất khả năng truy cập dễ dàng tới commit trên remote.

### 7.2. Cách an toàn cho dự án chưa có Git: bắt đầu từ remote

Nếu remote đã có lịch sử và mã nguồn trên máy **chưa** được quản lý bằng Git, có thể:

1. Clone repo Bitbucket vào **một thư mục mới riêng**, giữ nguyên thư mục nguồn ban đầu.
2. Từ thư mục nguồn, sao chép các file cần đưa lên vào bản clone; **không sao chép thư mục `.git`**, secret hoặc file build.
3. Tạo branch riêng trong bản clone (nếu repo có nhánh mặc định và quyền cho phép).
4. Stage, commit, push branch và mở PR để đưa mã vào nhánh chính theo quy trình nhóm.

Ví dụ:

```bash
git clone git@bitbucket.org:team-example/sample-app.git sample-app-bitbucket
cd sample-app-bitbucket
git switch -c import/existing-code
# Sao chép các file đã rà soát từ thư mục dự án cũ vào đây bằng công cụ quản lý file
git status
git add .
git diff --cached --stat
git commit -m "chore: import existing local project"
git push -u origin import/existing-code
```

Sau đó tạo PR từ `import/existing-code` vào nhánh mặc định, kiểm tra diff và yêu cầu review. Nếu remote chỉ có README khởi tạo, cách này vẫn bảo toàn lịch sử README và tạo commit mới trên nền lịch sử remote. Xử lý các file trùng tên (như `README.md`) có chủ đích trước khi commit.

### 7.3. Dự án local đã có Git và remote có lịch sử khác

Không sao chép thư mục `.git` của repo local vào bản clone. Nếu cần giữ nguyên lịch sử local **và** lịch sử remote, đây là bài toán kết hợp hai lịch sử có thể không cùng tổ tiên; cần xác nhận phương án với người quản lý kho mã. Có thể chọn repo đích trống để chuyển nguyên lịch sử, hoặc thiết kế thao tác tích hợp có review (với Git merge/rebase/cherry-pick khi thực sự phù hợp).

Tránh sử dụng `--allow-unrelated-histories`, `reset --hard` hoặc `push --force` như một cách sửa lỗi tự động. Chúng không thay thế việc quyết định lịch sử nào là nguồn chính.

## 8. Những lỗi phổ biến khi đưa mã lên Bitbucket

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý an toàn |
| --- | --- | --- |
| `fatal: not a git repository` | Đang ở sai thư mục hoặc chưa `git init`. | Kiểm tra thư mục gốc; chỉ `git init` theo trường hợp A. |
| `remote origin already exists` | Repo local đã có remote `origin`. | Chạy `git remote -v`; giữ remote cũ và thêm `bitbucket`, hoặc đổi URL khi đã thống nhất. |
| `Permission denied (publickey)` | SSH key chưa đúng hoặc tài khoản không chấp nhận key. | Kiểm tra public key đã đăng ký, SSH agent và quyền repo; không chia sẻ private key. |
| `Authentication failed` với HTTPS | Dùng sai username/token, token hết hạn hoặc thiếu scope. | Dùng API token có quyền đọc/ghi repo phù hợp và credential manager theo hướng dẫn tổ chức. |
| `Repository not found` | URL sai slug/workspace hoặc tài khoản không có quyền xem. | Sao chép URL từ **Clone**, kiểm tra workspace, tên repo và quyền truy cập. |
| `src refspec main does not match any` | Chưa có commit đầu tiên hoặc branch thực tế không phải `main`. | Kiểm tra `git log -1` và `git branch --show-current`; tạo commit/ dùng tên nhánh thật. |
| `non-fast-forward` hoặc `fetch first` | Remote đã có commit mà local chưa chứa. | Dùng `git fetch`, đối chiếu lịch sử, chọn cách tích hợp đúng; không force push. |
| Push bị từ chối bởi branch restriction | Thiếu quyền, nhánh được bảo vệ hoặc chính sách bắt buộc review. | Xin quyền hoặc push nhánh riêng rồi mở PR nếu có thể. |
| `nothing to commit` | File chưa thay đổi, bị `.gitignore` loại trừ hoặc đã commit. | Kiểm tra `git status`, `git check-ignore -v <file>` và đúng thư mục đang làm. |
| Push quá lớn hoặc thất bại do kích thước | Repo/commit chứa file nhị phân, dữ liệu build hoặc lịch sử lớn. | Rà soát file, cân nhắc Git LFS và phương án chỉnh sửa lịch sử theo quy trình nhóm. |
| File chưa xuất hiện trên giao diện dù push đã chạy | Đang xem nhánh khác hoặc push tới remote khác. | Kiểm tra `git remote -v`, `git branch --show-current` và bộ chọn branch trong Source. |

### Nếu phát hiện bí mật đã được commit

Không coi việc thêm `.env` vào `.gitignore` sau đó là đã xử lý xong: nội dung nhạy cảm có thể vẫn nằm trong commit cũ. Dừng chia sẻ, thông báo theo quy trình bảo mật nội bộ, **thu hồi hoặc thay khóa/token bị lộ**, rồi phối hợp người quản trị xử lý lịch sử Git và các bản sao trên remote. Với repository Public, nên giả định nội dung từng push đã có thể bị truy cập.

## 9. Kiểm tra kết quả cuối cùng

Sau khi push, chạy các lệnh đọc trạng thái tại repo local:

```bash
git status
git log -1 --oneline
git remote -v
git branch -vv
```

Với cấu hình `origin` và nhánh `main` theo Trường hợp A, có thể kiểm tra remote:

```bash
git ls-remote --heads origin main
```

Kết quả mong đợi là remote hiển thị nhánh `main` với mã commit tương ứng, và Bitbucket có source code/commit. `git status` nên sạch nếu không còn file chỉnh sửa. Khi theo dõi upstream, `git branch -vv` giúp xem nhánh local có liên kết remote nào; nếu bạn chỉ dùng `git push bitbucket main` mà không đặt upstream thì thông tin liên kết có thể vẫn hướng về remote cũ, đây là trạng thái hợp lệ có chủ đích.

Trên giao diện Bitbucket, xác nhận thêm:

1. Repo thuộc **đúng workspace và project**; tên/slug chính xác.
2. Quyền **Private/Public** phù hợp chính sách và chỉ mời đúng thành viên có nhu cầu.
3. Tab **Source** thấy file cần thiết và không thấy dữ liệu không nên chia sẻ.
4. Tab **Commits** hiện lịch sử dự định gửi; **Branches** hiện nhánh đã push.
5. Nhánh mặc định được quản trị viên thiết lập phù hợp; quy tắc PR/merge checks, Pipelines hay webhook có thể được bổ sung sau theo quy trình của nhóm.

## 10. Sau khi nhập mã: chuyển sang cộng tác có kiểm soát

Repository đầu tiên đã xuất hiện trên Bitbucket mới là điểm xuất phát cho làm việc nhóm. Thay vì mỗi lần chỉnh sửa đều push trực tiếp vào nhánh mặc định, hãy áp dụng chu trình cơ bản:

```mermaid
flowchart LR
    A["main đã có mã"] --> B["Tạo feature branch"]
    B --> C["Sửa + test + commit"]
    C --> D["Push branch"]
    D --> E["Mở pull request"]
    E --> F["Review + merge checks + Pipelines nếu có"]
    F --> G["Merge vào main"]
```

Ví dụ sau khi đã đồng bộ nhánh `main`:

```bash
git switch main
git pull --ff-only origin main
git switch -c docs/add-setup-guide
# Chỉnh sửa file bằng editor
git add README.md
git commit -m "docs: add setup guide"
git push -u origin docs/add-setup-guide
```

Chỉ dùng ví dụ này khi `origin` đã trỏ đúng Bitbucket và `README.md` thực sự là file bạn cần sửa. Trên Bitbucket, mở PR vào `main`, mời reviewer và tuân thủ các điều kiện merge của repo. Chính sách branch restrictions có thể yêu cầu mọi thay đổi, kể cả import ban đầu, được phê duyệt bởi quản trị viên.

## 11. Bài thực hành

**Bối cảnh:** Bạn có một ứng dụng nhỏ `sample-app` trên máy, gồm mã nguồn, `README.md` và một file `.env` chứa giá trị dùng khi chạy tại máy. Nhóm yêu cầu đưa mã lên Bitbucket Cloud trong workspace dùng chung để chuẩn bị cho quy trình phát triển bằng branch và PR.

**Yêu cầu thực hiện:**

1. Xác định thư mục đã có Git hay chưa bằng `git status` và ghi rõ bạn chọn Trường hợp A hay B.
2. Xác định file cần theo dõi, tạo/kiểm tra `.gitignore` để không commit `.env` hay output build.
3. Trong workspace được cấp quyền, tạo một repository Git **Private**, **không tạo README từ giao diện** khi bắt đầu với remote trống.
4. Chọn SSH hoặc HTTPS có xác thực đúng; ghi lại tên remote và loại URL (**không ghi token/khóa**).
5. Nếu chưa có Git, khởi tạo và tạo commit đầu tiên. Nếu đã có Git, giữ lịch sử và cấu hình remote đúng.
6. Push một nhánh có nội dung lên Bitbucket, kiểm tra tab Source, Commits, Branches và trạng thái quyền repo.
7. Nếu repo đích đã có commit, mô tả phương án xử lý an toàn thay vì force push.

**Mẫu báo cáo thực hành:**

```text
Workspace / repository: ...
Trạng thái Git local ban đầu: Chưa có Git / Đã có Git
Nhánh được push: ...
Tên remote và giao thức: ...
Commit kiểm tra (mã rút gọn): ...
Đã kiểm tra .gitignore và dữ liệu nhạy cảm: Có/Chưa
Đã thấy Source và Commits trên Bitbucket: Có/Chưa
Chế độ truy cập repository: Private/Public
Vướng mắc, quyền hoặc merge checks cần hỗ trợ: ...
```

### Tiêu chí hoàn thành

| Mục | Đạt khi |
| --- | --- |
| Chọn quy trình | Xác định đúng repo local đã có Git hay chưa, không làm mất lịch sử. |
| Bảo mật | Không commit/push mật khẩu, token, private key hoặc file sinh tự động không cần thiết. |
| Remote | `git remote -v` dẫn tới đúng repository Bitbucket; không ghi đè remote cũ ngoài kế hoạch. |
| Đưa mã lên | Push thành công nhánh được phép, có commit và source code xem được trên Bitbucket. |
| Kiểm tra | Xác nhận đúng workspace, project, nhánh, lịch sử và chế độ truy cập repo. |
| Làm việc nhóm | Biết tiếp tục bằng feature branch, PR, reviewer và merge checks theo chính sách. |

## 12. Tổng kết

- Có hai con đường chính: **thư mục chưa có Git** thì `git init → git add → git commit → git remote add → git push`; **repo đã có Git** thì giữ lịch sử và chỉ cấu hình remote/push phù hợp.
- Khi nhập dự án local vào Bitbucket lần đầu, **tạo repository trống** giúp tránh xung đột hai lịch sử độc lập.
- Bảo vệ mã nguồn bằng `.gitignore`, rà soát staged files, repo Private và xác thực SSH hoặc API token phù hợp; `.gitignore` không xóa bí mật khỏi commit đã tồn tại.
- **Remote** là địa chỉ Git để đồng bộ; **workspace/project** là cấu trúc tổ chức trên Bitbucket; **branch/PR/review/merge checks** là cách đưa mã vào quy trình cộng tác.
- Sau khi push, phải kiểm tra cả **lịch sử, file, nhánh và quyền truy cập** trên Bitbucket trước khi bàn giao cho nhóm.

## Tài liệu tham khảo chính thức

- [Atlassian — Set up your repositories](https://support.atlassian.com/bitbucket-cloud/docs/set-up-your-repositories/)
- [Atlassian — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/)
- [Atlassian — Add unversioned code to a repository](https://support.atlassian.com/bitbucket-cloud/docs/add-unversioned-code-to-a-repository/)
- [Atlassian — Push updates to a repository](https://support.atlassian.com/bitbucket-cloud/docs/push-updates-to-a-repository/)
- [Atlassian — Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
- [Atlassian — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Atlassian — Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs/)
