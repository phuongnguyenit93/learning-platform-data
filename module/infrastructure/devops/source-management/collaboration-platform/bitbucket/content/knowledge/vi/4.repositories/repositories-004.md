# Nhập repository từ dịch vụ Git khác vào Bitbucket Cloud

> **Chương:** Kho mã  
> **Module:** `COLLABORATION_BITBUCKET` — học quản lý cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Chuyển một **repository đã dùng Git** từ GitHub, GitLab, máy chủ Git tự quản hoặc dịch vụ Git khác sang **Bitbucket Cloud**. Với SVN và hệ thống quản lý phiên bản không phải Git, cần chuyển đổi sang Git trước.

Một nhóm đang phát triển `payment-api` trên GitHub muốn chuyển sang Bitbucket Cloud để dùng chung workspace, project, quy tắc review và Bitbucket Pipelines. Nếu chỉ tải mã hiện tại dưới dạng ZIP rồi tạo commit mới, nhóm sẽ đánh mất lịch sử commit và quan hệ giữa các nhánh. **Nhập repository Git** nhằm mang lịch sử đó sang địa chỉ Git mới, sau đó cấu hình lại những chức năng riêng của nền tảng lưu trữ.

Bài này giải thích hai cách thực hiện: **Import repository trên giao diện Bitbucket** và **clone/push bằng Git**. Cả hai đều cần bước kiểm tra dữ liệu và thiết lập cộng tác sau khi nhập.

## 1. Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt Git data (commit, branch, tag, file) với dữ liệu của dịch vụ lưu trữ (PR, issue, quyền, webhook, pipeline).
2. Chuẩn bị nguồn, workspace, project, quyền truy cập và thông tin xác thực trước khi import.
3. Nhập một Git repository qua giao diện Bitbucket Cloud.
4. Dùng `git clone --mirror` kết hợp `git push --all` và `git push --tags` khi cần chuyển bằng dòng lệnh.
5. Kiểm tra nhánh, tag, lịch sử, nhánh mặc định và Git LFS; nhận diện sự cố thường gặp.
6. Lập kế hoạch chuyển người dùng sang repository mới, thiết lập lại quyền, branch restrictions, code review và CI/CD mà không bỏ sót thay đổi trong thời gian chuyển.

**Yêu cầu thực hành:** Tài khoản có quyền truy cập nguồn Git; quyền tạo repository trong project đích hoặc được quản trị viên tạo sẵn repository; Git đã được cài đặt nếu thực hành dòng lệnh. Ví dụ trong bài dùng workspace và URL giả định; thay bằng thông tin thật ở môi trường thực hành.

## 2. Hiểu chính xác “nhập repository”

Một repository Git lưu đối tượng commit và các tham chiếu như branch/tag. Dịch vụ Git hosting (GitHub, GitLab, Bitbucket) lại quản lý thêm tài khoản, quyền truy cập và nhiều đối tượng không nằm trong lịch sử Git.

```text
GitHub / GitLab / Git server
│
├── Git repository
│   ├── Commits và lịch sử thay đổi
│   ├── Branches
│   ├── Tags
│   └── Source files (README, code, config, ...)
│          │
│          └── Import Git data ─────────────► Bitbucket Cloud repository
│
└── Dữ liệu của nền tảng (quản lý riêng)
    ├── Pull/Merge Requests + bình luận và approvals
    ├── Issues, milestones, project boards
    ├── Users/groups, branch protection, secrets
    ├── CI runs/artifacts, pipelines, deployments
    └── Webhooks, integrations, access tokens
                  │
                  └── Kiểm kê và chuyển/cấu hình riêng nếu cần
```

| Loại dữ liệu | Import Git thông thường | Cần làm thêm |
| --- | --- | --- |
| Lịch sử commit và nội dung tệp | **Có**, với các Git refs được chuyển | Đối chiếu commit ID và mã nguồn |
| Branch và tag Git | **Có thể chuyển**, cần kiểm tra đầy đủ | Kiểm tra nhánh/tag quan trọng |
| Nhánh mặc định của repository | Tên nhánh được chuyển nhưng **thiết lập default branch** cần xác minh | Đặt đúng nhánh mặc định trong Bitbucket |
| Pull/Merge requests cũ, comment, approval, task | **Không được chuyển bởi import Git thông thường** | Lưu trữ, đóng hoặc di chuyển riêng theo kế hoạch |
| Issue, wiki của nền tảng, discussion, release notes của nhà cung cấp | **Không mặc định được nhập như Git data** | Xuất/nhập hoặc dựng lại theo từng loại |
| Pipeline runs, logs, artifacts và secrets | **Không** | Cấu hình Bitbucket Pipelines và lưu secrets mới |
| Quyền người dùng, reviewers, branch protection, webhook | **Không** | Tạo lại theo chính sách workspace/project/repo |
| Đối tượng **Git LFS** | **Không được importer web chuyển tự động** | Chuyển LFS objects riêng |
| Git submodules | File `.gitmodules` và commit liên quan nằm trong Git | Kiểm tra URL và quyền ở các repository con |

**Điểm cốt lõi:** “Import thành công” có nghĩa phần mã Git đã đến nơi theo kết quả công cụ. Nó **không** có nghĩa toàn bộ hệ sinh thái GitHub/GitLab đã được di chuyển. Một pull request cũ không tự biến thành pull request mới trong Bitbucket chỉ vì commit của nó tồn tại ở đích.

### Import khác với clone, fork, mirror và chuyển đổi phiên bản

| Thao tác | Công dụng |
| --- | --- |
| **Import repository** | Bitbucket lấy mã Git từ dịch vụ khác để tạo repository ở Bitbucket |
| **Clone** | Tạo bản sao Git về máy; clone thông thường chủ yếu phục vụ phát triển |
| **Mirror clone** (`git clone --mirror`) | Sao chép các Git refs theo cấu hình mirror, thích hợp làm bản nguồn chuyển Git |
| **Push** | Gửi commit và refs đã chọn lên repository đích |
| **Fork** | Tạo repository liên quan tới repository gốc trong mô hình cộng tác/fork |
| **Chuyển SVN → Git** | Chuyển đổi hệ quản lý phiên bản khác sang Git trước khi nhập |

Nếu mục tiêu chỉ là chuyển mã Git và lịch sử, ưu tiên importer hoặc phương án mirror/push. Nếu tổ chức cần giữ cả PR, issue và các lịch sử đánh giá, lập **dự án migration riêng cho metadata** trước khi chọn công cụ.

## 3. Chuẩn bị trước khi nhập

Ví dụ giả định:

| Thuộc tính | Nguồn | Đích |
| --- | --- | --- |
| Nền tảng | GitHub | Bitbucket Cloud |
| Repository | `acme-platform/payment-api` | `payment-api` |
| Git URL | `https://github.com/acme-platform/payment-api.git` | `git@bitbucket.org:commerce-team/payment-api.git` |
| Workspace | Không áp dụng | `commerce-team` |
| Project | Không áp dụng | `PAYMENTS` |
| Quyền hiển thị | Private | Private |
| Nhánh mặc định mong muốn | `main` | `main` |

### 3.1. Kiểm kê những thứ cần giữ

Trước khi thao tác, ghi lại:

- URL clone nguồn chính xác (HTTPS hoặc SSH), Git provider và quyền đọc nguồn.
- Workspace/project đích, repo name/slug và ai có quyền tạo repo/đặt thiết lập.
- Nhánh mặc định, các branch quan trọng (`main`, `release/*`) và tag phát hành.
- Các PR đang mở, issue quan trọng, review chưa xong, tài liệu wiki và release artifacts cần lưu.
- Có dùng Git LFS, Git submodule, Git hooks, GitHub Actions/GitLab CI, webhook hoặc secrets không.
- Dung lượng repository, các file lớn, lịch sử có dữ liệu bí mật hay bị cấm đưa sang nơi lưu trữ mới không.

**Đừng nhập trực tiếp vào một repository đích đã có mã cần giữ** mà chưa kiểm tra xung đột và sao lưu. Với bài thực hành, tạo một repository đích rỗng và đặt private.

### 3.2. Quyền và thông tin xác thực

**Tại nguồn:** repository public thường cho phép đọc không cần đăng nhập; repository private cần quyền clone hợp lệ và credential mà provider hỗ trợ, ví dụ **personal access token (PAT)** của GitHub/GitLab hoặc SSH key được cấp quyền.

**Tại Bitbucket:** bạn cần quyền tạo repository trong project, hoặc nhờ người có quyền tạo repository đích. Với phương án push từ terminal, tài khoản/credential phải có quyền ghi vào repository đích. Chính sách branch restrictions cũng có thể hạn chế push vào những nhánh được bảo vệ.

Nên dùng token có **phạm vi đọc tối thiểu**, thời hạn ngắn và chỉ cấp cho nguồn cần nhập. Không ghi PAT vào tài liệu, commit, issue, ảnh chụp màn hình, URL được chia sẻ hay script được lưu trữ. Với Git qua HTTPS, sử dụng credential manager hoặc giao diện nhập credential an toàn; với SSH, xác minh key và host key theo quy trình tổ chức.

### 3.3. Chọn chiến lược chuyển nguồn

Đối với nhóm vẫn còn push code vào nguồn cũ, cần quyết định **thời điểm chuyển chính thức**:

1. **Kiểm kê và sao lưu** nguồn.
2. **Nhập thử** vào repo đích để phát hiện lỗi quyền, dung lượng, LFS, branch và tag.
3. **Tạm dừng push/merge** trên nguồn trong khoảng chuyển chính thức.
4. **Nhập/chuyển lần cuối**, kiểm tra ref và các tệp thiết yếu.
5. **Cấu hình quyền và CI/CD ở đích**, chạy kiểm thử cơ bản.
6. **Thông báo chuyển remote**, cập nhật tích hợp và hướng dẫn nhóm dùng Bitbucket.

Nếu vừa nhập xong mà nguồn vẫn nhận thêm commit, **Bitbucket không tự liên tục đồng bộ** những thay đổi đó. Tạo hai nơi cùng cho phép ghi dễ gây lệch lịch sử; cần quy định rõ đâu là nguồn chuẩn sau cutover.

## 4. Cách A — Nhập bằng giao diện Bitbucket Cloud

Dùng cách này khi Bitbucket có thể truy cập URL nguồn và nhà cung cấp hỗ trợ xác thực qua giao diện import.

### 4.1. Các bước thao tác

1. Đăng nhập `https://bitbucket.org/`, kiểm tra workspace đích.
2. Chọn **Create → Repository**. Trên màn hình tạo repository, chọn **Import repository**.
3. Nhập **URL** Git nguồn, ví dụ `https://github.com/acme-platform/payment-api.git`. Một số biến thể giao diện có thêm lựa chọn **Source/provider**.
4. Với repository private, mở phần **Requires authorization** nếu được hiển thị; điền thông tin xác thực phù hợp. GitHub/GitLab thường yêu cầu **personal access token** thay vì mật khẩu tài khoản.
5. Chọn **Workspace** đích `commerce-team` và **Project** `PAYMENTS`.
6. Nhập **Name** cho repository mới, ví dụ `payment-api`.
7. Xác nhận repository ở chế độ **private**; chỉ chọn public khi đã được phép công khai mã.
8. Kiểm tra lại URL nguồn, workspace/project đích và quyền; nhấn **Import repository**.
9. Khi giao diện báo hoàn tất, mở repository mới để kiểm tra **Source**, **Branches**, **Commits** và **Tags**.

Tùy nguồn/giao diện, bạn có thể gặp các trường bổ sung như loại repository và advanced settings. Thao tác theo tên trường thực tế. Không sao chép mật khẩu/token vào phần mô tả repository.

```text
Nguồn                       Bitbucket Cloud
------------------------    -----------------------------
Git URL (GitHub/GitLab)  -> Workspace: commerce-team
Credentials (nếu cần)    -> Project: PAYMENTS
                            Repository: payment-api
                            Visibility: Private
                            [Import repository]
```

### 4.2. Ví dụ repository public để luyện tập

Dùng một Git repository public được phép sử dụng làm nguồn. Không cần PAT nếu URL public thực sự có thể clone ẩn danh.

- URL nguồn: lấy từ nút **Code/Clone** của dịch vụ Git.
- Workspace/project: workspace thực hành của bạn.
- Repository name: đặt rõ ý nghĩa, chẳng hạn `git-import-practice`.
- Visibility: **Private** để tránh tình cờ công bố dữ liệu từ nguồn.
- Sau import: mở **Commits**, chọn một commit cũ và kiểm tra hash của commit đó với nguồn; xem thêm danh sách branch/tag.

Không nên dùng repository công ty chứa secrets hoặc dữ liệu khách hàng làm ví dụ thực hành.

### 4.3. Khi nào importer có thể không phù hợp?

- Server nguồn nằm sau VPN/firewall hoặc chỉ cho truy cập nội bộ, nên **dịch vụ import của Bitbucket** không thể kết nối.
- Kiểu xác thực của nguồn không tương thích với giao diện import.
- Repository chứa **Git LFS objects**, vì importer web không tự chuyển chúng.
- Nhóm cần chọn chính xác branch/tag nào được chuyển, hoặc cần kiểm soát Git refs trước khi push.
- Nguồn chưa phải Git, ví dụ Subversion, và cần bước chuyển đổi riêng.

Với trường hợp đó, cân nhắc phương án Git qua terminal ở phần tiếp theo.

## 5. Cách B — Chuyển bằng Git mirror clone và push

Phù hợp với GitHub, GitLab, Azure DevOps Git, server Git tự quản hoặc bất kỳ nguồn nào mà Git client trên máy thực hành có thể clone. Bạn thực hiện các bước này trên máy có quyền truy cập **cả nguồn và đích**.

### 5.1. Tạo repository đích rỗng

Trong workspace `commerce-team`, project `PAYMENTS`, tạo repository **private** tên `payment-api`.

- Nếu giao diện hỏi tạo README, chọn **không tạo README** để giữ repository mới rỗng.
- Không tạo thêm commit khởi tạo, `.gitignore` hoặc license ở đích.
- Sao chép **Git clone URL** của đích từ nút **Clone**.
- Thiết lập SSH key/credential manager có quyền ghi để lệnh `git push` hoạt động.

Nếu repo đích đã tồn tại và có commit, không tự force-push vào đó. Cần phân tích nhánh và chọn cách gộp hoặc tạo repo rỗng mới.

### 5.2. Sao chép Git data từ nguồn

Dưới đây là ví dụ với nguồn GitHub và đích Bitbucket. Thay toàn bộ định danh bằng URL thực tế:

```bash
# Bước 1: tạo bản mirror của nguồn tại máy migration.
git clone --mirror https://github.com/acme-platform/payment-api.git payment-api.git

# Bước 2: chuyển vào Git repository dạng bare.
cd payment-api.git

# Bước 3: kiểm tra nơi đang trỏ tới và danh sách ref.
git remote -v
git show-ref

# Bước 4: thêm remote đích; giữ nguyên remote origin là nguồn.
git remote add bitbucket git@bitbucket.org:commerce-team/payment-api.git

# Bước 5: đẩy các branch, sau đó các tag sang repo rỗng.
git push bitbucket --all
git push bitbucket --tags
```

**Ý nghĩa lệnh:**

- `git clone --mirror` tạo kho Git dạng bare có các refs từ nguồn; thư mục `payment-api.git` không có working tree như clone thông thường.
- `git show-ref` hiển thị các tham chiếu đã có trong bản mirror.
- `git remote add bitbucket` tạo tên remote đích mà không thay `origin` nguồn.
- `git push bitbucket --all` đẩy toàn bộ **local branches**.
- `git push bitbucket --tags` đẩy **tags**. Không nên giả định `--all` tự bao gồm mọi tag.

Cách này dùng `--all` và `--tags` có chủ đích để chuyển các branch/tag thông thường, tránh gửi các ref riêng của provider. Trong bài thực hành, **không dùng `git push --mirror` vào repository đã có dữ liệu**, vì mirror push có thể xóa refs ở đích để khớp nguồn và đẩy cả các ref không mong muốn.

> **Cảnh báo lệnh trên máy phát triển:** Nếu bạn chưa chắc `payment-api.git` đang là bare/mirror clone mới, kiểm tra `git remote -v` và `git show-ref` trước khi push. Đặc biệt không thay đổi URL `origin` của repository làm việc đang được đồng đội sử dụng mà chưa có kế hoạch chuyển.

### 5.3. Nếu nguồn có thay đổi sau lần mirror đầu tiên

Trong thời gian chạy thử, repo nguồn có thể tiếp tục nhận commit. Hãy **đóng băng thay đổi tại nguồn** rồi lấy bản mirror mới hoặc cập nhật mirror và push các branch/tag cần thiết, sau đó đối chiếu.

Một lệnh `git fetch -p origin` trong **mirror clone** có thể cập nhật các ref dựa trên cấu hình fetch mirror. Hãy kiểm tra trạng thái nguồn và đích, không tự động force-push hoặc xóa ref trên Bitbucket khi đã có người bắt đầu làm việc ở đích. Với cutover chính thức, tốt nhất là **chưa cho nhóm push vào đích cho đến khi kết thúc xác minh**.

### 5.4. Nếu chỉ có một clone làm việc bình thường

Trong repository Git làm việc thông thường, bạn có thể:

```bash
git remote -v
git remote add bitbucket git@bitbucket.org:commerce-team/payment-api.git

# Chỉ đẩy các local branches đã kiểm tra.
git push bitbucket --all
git push bitbucket --tags
```

**Hạn chế:** clone làm việc bình thường có thể chỉ có một số nhánh local; `git push --all` không tự biến mọi remote-tracking branch thành local branch. Vì vậy với mục tiêu chuyển **đầy đủ lịch sử nhánh**, ưu tiên bản mirror clone hoặc xác nhận từng ref.

Không dùng `git init` + copy thư mục làm phương pháp chuyển Git history: cách đó thường chỉ tạo lịch sử mới, không giữ các commit gốc.

## 6. Trường hợp đặc biệt: Git LFS, submodules và nguồn chưa phải Git

### 6.1. Git LFS cần chuyển đối tượng riêng

Git LFS lưu **pointer** trong Git và nội dung file lớn trong kho lưu LFS. Công cụ **Import repository** của Bitbucket không tự mang các đối tượng LFS từ nguồn theo hướng dẫn hỗ trợ của Atlassian. Nếu không chuyển riêng, người dùng clone repo mới có thể nhìn thấy file pointer hoặc bị lỗi tải nội dung thực tế.

Sau khi Git refs đã được chuyển, ví dụ xử lý LFS từ một working clone độc lập có quyền đọc LFS nguồn:

```bash
# Máy đã cài Git LFS, dùng working clone của nguồn.
git clone https://github.com/acme-platform/payment-api.git payment-api-lfs
cd payment-api-lfs

# Xác minh Git LFS sẵn sàng và lấy đối tượng trên các ref có thể truy cập.
git lfs version
git lfs fetch --all origin

# Đẩy LFS objects tới Bitbucket; không tự thay đổi Git history.
git remote add bitbucket git@bitbucket.org:commerce-team/payment-api.git
git lfs push --all bitbucket
```

Khi hoàn tất, **clone repository từ Bitbucket bằng máy khác** và kiểm tra một file LFS thực tế; chỉ có pointer trong Git chưa đủ chứng minh dữ liệu file lớn đã đầy đủ.

**Phân biệt:** chuyển **LFS objects hiện có** không giống việc **chuyển file Git thường sang Git LFS**. Trường hợp thứ hai thường phải rewrite history, đổi commit hash và có rủi ro lớn; không thực hiện trong quy trình import thông thường nếu không có kế hoạch riêng.

### 6.2. Git submodules

Nếu repo nguồn có `.gitmodules`, nội dung `.gitmodules` sẽ được chuyển theo Git. Tuy nhiên đường dẫn URL có thể vẫn trỏ về GitHub/GitLab:

```ini
[submodule "shared-config"]
    path = shared-config
    url = https://github.com/acme-platform/shared-config.git
```

Sau khi chuyển, hãy quyết định giữ nguồn submodule cũ hay chuyển cả repo submodule sang Bitbucket rồi cập nhật URL trong một **commit mới có review**. Kiểm tra quyền đọc của runner CI và người phát triển; import repo cha không mặc nhiên import repo con.

### 6.3. Nếu nguồn là SVN hoặc hệ thống khác

Nguồn Subversion không có cấu trúc refs/commits Git giống Git native. Cần chuyển SVN sang Git bằng công cụ phù hợp trước, xác minh lịch sử và nhánh/tag được ánh xạ đúng, rồi nhập repository Git thành phẩm vào Bitbucket. Không dùng lệnh `git clone --mirror` trực tiếp với URL SVN như thể đó là một Git remote.

## 7. Kiểm tra sau nhập: không dừng ở thông báo “Success”

Khi importer báo hoàn tất hoặc lệnh push kết thúc với mã thành công, cần chứng minh rằng repository mới có **đúng dữ liệu** và **đủ điều kiện để nhóm tiếp tục phát triển**.

### 7.1. Đối chiếu Git refs và commit

Từ máy có quyền đọc cả hai phía, chạy:

```bash
# Liệt kê nhánh ở nguồn và đích.
git ls-remote --heads https://github.com/acme-platform/payment-api.git
git ls-remote --heads git@bitbucket.org:commerce-team/payment-api.git

# Liệt kê tag ở nguồn và đích.
git ls-remote --tags https://github.com/acme-platform/payment-api.git
git ls-remote --tags git@bitbucket.org:commerce-team/payment-api.git
```

Đối chiếu **tên ref** và **commit hash**; với annotated tags, `ls-remote --tags` có thể in thêm dòng `^{}` cho commit mà tag trỏ tới. Khi history không bị viết lại, hash commit/tag tương ứng phải khớp cho các ref đã chuyển.

Nếu có nhiều refs, xuất kết quả vào file tạm *bên ngoài repository*, chuẩn hóa và so sánh; tránh đăng thông tin nhạy cảm lên kênh công khai.

### 7.2. Clone thử từ Bitbucket

Đừng chỉ kiểm tra danh sách tệp trên web. Hãy clone từ Bitbucket Cloud vào thư mục mới:

```bash
git clone git@bitbucket.org:commerce-team/payment-api.git payment-api-check
cd payment-api-check

git branch -a
git log -5 --oneline
git tag --list
git status
```

Sau đó chọn một tag phát hành và một branch quan trọng để kiểm tra file; chạy lệnh build/test mà repository định nghĩa. Nếu dùng LFS, mở file LFS thật để xác minh nội dung đã tải được.

### 7.3. Danh sách kiểm tra sau chuyển

| Hạng mục | Bằng chứng đạt | Nếu không đạt |
| --- | --- | --- |
| Workspace, project, visibility | Repo nằm đúng nơi và private/public đúng chính sách | Sửa vị trí/phân quyền theo admin |
| Branch mặc định | UI mở đúng `main` hoặc nhánh được quy định | Chọn đúng **default branch** |
| Branches | Các branch cần giữ đều có trong Bitbucket | Kiểm tra mirror refs và push |
| Tags | Tag phát hành quan trọng có tên/hash khớp | `git push bitbucket --tags`, kiểm tra quyền |
| Commit history | SHA và nội dung commit mẫu khớp nguồn | Kiểm tra import chưa đầy đủ hoặc rewrite history |
| LFS | Clone đích tải được file LFS thực | Fetch/push LFS objects riêng |
| Submodules | URLs và quyền truy cập hợp lệ | Chuyển repo con/cập nhật `.gitmodules` |
| Build/test | Chạy kiểm thử thành công ở clone từ Bitbucket | Kiểm tra cấu hình môi trường |
| PR và review mới | Có default reviewers, merge checks, branch restrictions phù hợp | Thiết lập cấp project/repository |
| Pipelines | Chạy được build đầu tiên và đọc được logs | Tạo cấu hình Pipelines, variables và runner |
| Webhooks/deployments | Tích hợp nhận đúng sự kiện từ repo mới | Cập nhật URL, secret và endpoint |

Một commit SHA khớp **không** thay thế việc kiểm tra quyền và CI; một pipeline xanh **không** chứng minh các PR cũ đã được nhập. Mỗi loại dữ liệu cần bằng chứng riêng.

## 8. Cấu hình lại cộng tác và phát hành trên Bitbucket

Mục tiêu của module `COLLABORATION_BITBUCKET` là sử dụng repository vừa nhập để nhóm có thể review, kiểm soát thay đổi và phát hành an toàn. Các thiết lập hosting phải làm riêng sau khi có Git data.

### 8.1. Workspace, project và quyền truy cập

- Kiểm tra repo ở **đúng workspace và project**.
- Cấp **Read/Write/Admin** theo vai trò ở cấp project hoặc repository; không sao chép nguyên xi quyền từ dịch vụ cũ mà không đánh giá lại.
- Đặt **branch restrictions** cho `main`, `release/*` theo chính sách nhóm.
- Chọn default reviewers, merge checks và các quy tắc trước khi merge PR.
- Kiểm tra thành viên cũ/đối tác có thực sự cần quyền trên repo mới không; không cấp Admin rộng chỉ để xử lý lỗi push.

Nếu người dùng có Write nhưng không được push lên `main`, đó có thể là **branch restriction mong muốn**. Hãy yêu cầu họ tạo branch tính năng và pull request theo quy trình.

### 8.2. Pipeline, runners và bí mật

Ví dụ: nguồn dùng GitHub Actions trong `.github/workflows/ci.yml`. File này có thể được nhập vì là **Git file**, nhưng Bitbucket Pipelines **không tự chạy** workflow GitHub Actions.

Muốn build trong Bitbucket, nhóm có thể thêm file sau qua một pull request:

```yaml
# bitbucket-pipelines.yml, ví dụ cho dự án Node.js
image: node:22

pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - npm ci
          - npm test
```

Sau đó bật Pipelines nếu cần, cấu hình repository/workspace/deployment variables, quyền truy cập secrets và runner riêng nếu quy trình có sử dụng. **Không** chuyển mật khẩu/PAT từ nền tảng cũ bằng cách đưa vào Git file hoặc hiển thị trong log.

Khi đưa CI mới vào vận hành, đối chiếu điều kiện thành công với hệ thống cũ: bước test nào là bắt buộc, môi trường build nào cần có, ảnh container hoặc package registry nào cần quyền truy cập. Thiết lập merge checks phù hợp để tránh merge PR khi build chưa đạt theo chính sách.

### 8.3. Webhook, tích hợp và URL clone

- **Webhooks:** tạo lại endpoint/sự kiện/secret tại Repository settings; webhook của GitHub/GitLab không tự chuyển sang Bitbucket.
- **Jira và công cụ quản trị công việc:** kiểm tra liên kết và tài khoản tích hợp; link PR/commit cũ có thể vẫn trỏ đến nền tảng nguồn.
- **CI/CD ngoài Bitbucket:** cập nhật Git URL và credentials nếu hệ thống build bên ngoài kéo mã.
- **Deploy keys/SSH, token, service accounts:** tạo và lưu lại theo chính sách nguồn mới; hủy quyền không còn dùng sau khi xác minh.
- **README, tài liệu developer, deployment scripts, badges:** tìm các URL hard-code trỏ về GitHub/GitLab và sửa bằng PR.
- **Pull requests đang mở:** quyết định hoàn tất trên nguồn trước cutover, hoặc tạo PR tương ứng trên đích từ các branch đã chuyển; lịch sử comment/approval cũ cần lưu theo quy định nếu bắt buộc.

### 8.4. Chuyển remote của máy phát triển

Sau khi repository Bitbucket đã kiểm tra thành công và nhóm thống nhất thời điểm chuyển, mỗi người có thể cập nhật local clone:

```bash
# Kiểm tra remote hiện tại trước khi sửa.
git remote -v

# Đổi URL origin sang Bitbucket cho local clone đang có.
git remote set-url origin git@bitbucket.org:commerce-team/payment-api.git

# Kiểm tra remote và lấy cập nhật mới.
git remote -v
git fetch origin
```

Giữ URL nguồn cũ làm remote riêng nếu nhóm cần đối chiếu:

```bash
# Tùy chọn: lưu tên nguồn cũ để đọc, không dùng để push tùy tiện.
git remote add old-github https://github.com/acme-platform/payment-api.git
```

Không chạy lệnh đổi remote cho người khác từ hệ thống dùng chung. Mỗi developer tự thay tại repo cục bộ sau khi nhóm xác nhận đích là nguồn chuẩn. Đồng thời cập nhật remote trong các job build, automation hoặc hệ thống triển khai.

## 9. Những lỗi phổ biến và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| **Authentication failed / HTTP 401** | Token hết hạn, sai scope hoặc dùng mật khẩu thay PAT | Thử `git ls-remote` bằng credential đúng, tạo PAT chỉ quyền đọc cần thiết |
| **Repository not found / HTTP 404** | URL nguồn sai hoặc tài khoản không có quyền xem private repo | Sao chép Clone URL từ nguồn, kiểm tra quyền và workspace/owner |
| **Failed to connect / timeout** | Máy chủ Git nội bộ không truy cập được từ importer | Dùng máy được phép truy cập nguồn và phương án mirror/push |
| **Import thành công nhưng ít branch hơn** | Công cụ không thấy các refs mong muốn hoặc dùng clone thường | So sánh `ls-remote --heads`, dùng mirror clone đầy đủ |
| **Không thấy tags** | Chưa push tags hoặc có vấn đề về quyền/ref | So sánh `ls-remote --tags`; push tags riêng |
| **Push rejected / non-fast-forward** | Repo đích có commit, branch đã tồn tại khác lịch sử | Kiểm tra repo đích, tránh force-push; chọn repo rỗng hoặc kế hoạch merge |
| **Push lên main bị từ chối** | Branch restrictions hoặc thiếu Write | Kiểm tra quyền, nhánh bảo vệ và quy trình PR |
| **Clone được nhưng LFS báo lỗi tải file** | Importer chuyển pointer nhưng thiếu LFS objects | `git lfs fetch --all` từ nguồn, `git lfs push --all` sang đích |
| **Submodule checkout thất bại** | `.gitmodules` còn URL cũ hoặc runner thiếu quyền | Kiểm tra URL và credentials của từng repo con |
| **Không có PR/issue cũ** | Import Git không bao gồm metadata hosting | Dùng kế hoạch migration riêng hoặc lưu snapshot theo quy định |
| **Không có pipeline chạy** | File CI cũ không phải cấu hình Bitbucket, Pipelines chưa bật | Tạo `bitbucket-pipelines.yml`, thiết lập variables, runner và kiểm thử |
| **Commit author hiển thị lạ** | Email/tài khoản tác giả chưa được nhận diện trên Bitbucket | Kiểm tra Git author email và liên kết tài khoản; không rewrite commit chỉ để đổi tên hiển thị |

Nếu import thất bại, đừng thử lặp lại liên tục với token quyền rộng. Đọc thông báo lỗi, xác minh một nguyên nhân cụ thể, sau đó chạy lại trên repository thử nghiệm hoặc yêu cầu người quản trị hỗ trợ.

## 10. Tình huống thực tế: chuyển `payment-api` từ GitHub sang Bitbucket

Nhóm có 3 nhánh chính cần giữ: `main`, `release/1.8`, `feature/limit-validation`; hai tag `v1.7.0`, `v1.8.0`; một PR đang mở và một workflow CI trên GitHub.

### Kế hoạch chuyển đề xuất

**Trước khi chuyển**

- Ghi lại SHA đầu nhánh và tag, số PR đang mở, workflow CI và webhook.
- Tạo project `PAYMENTS` và repository private `payment-api` trong workspace đích.
- Chọn thử importer UI, kiểm tra refs và quyền.
- Xác định PR đang mở: hoàn tất ở nguồn hoặc tái tạo PR ở đích từ branch tương ứng.

**Trong lúc chuyển**

- Thống nhất giờ ngừng push vào nguồn.
- Chạy import lần cuối hoặc mirror/push nếu importer không đáp ứng.
- Kiểm tra `git ls-remote --heads`, `--tags`, clone và build.
- Chuyển dữ liệu LFS riêng nếu dùng; chuyển hoặc xác nhận submodule.
- Đặt branch restrictions, reviewer, merge checks; kiểm tra Pipeline chạy trên nhánh phù hợp.

**Sau khi chuyển**

- Thông báo Git URL Bitbucket và hướng dẫn đổi `origin`.
- Cập nhật webhook, CI ngoài, deployment secrets, package registry và liên kết tài liệu.
- Chạy thử PR nhỏ qua review/test/merge đúng quy trình.
- Giữ repo nguồn ở chế độ lưu trữ/read-only theo quy định trong một thời gian, sau đó quyết định việc đóng theo chính sách tổ chức.

### Mẫu biên bản đối chiếu

```text
Repository: payment-api
Nguồn: GitHub acme-platform/payment-api
Đích: Bitbucket commerce-team/PAYMENTS/payment-api
Phương pháp: Import UI / Git mirror + push
Nhánh mặc định: main
Nhánh cần có: main, release/1.8, feature/limit-validation
Tags: v1.7.0, v1.8.0

Kiểm tra:
[ ] SHA của các nhánh quan trọng khớp
[ ] Tags quan trọng có mặt
[ ] Clone từ Bitbucket và build/test thành công
[ ] File LFS (nếu có) tải được
[ ] Các repo con/submodules hoạt động
[ ] Quyền truy cập, reviewers, branch restrictions đúng
[ ] Pipelines, variables, runner và webhook được cấu hình
[ ] PR/issues cũ đã có phương án lưu trữ/chuyển riêng
[ ] Nhóm đã chuyển remote và xác nhận nguồn chuẩn mới
```

Mẫu này là checklist để ghi nhận **bằng chứng**, không tự động chứng nhận thành công chỉ nhờ điền đủ các ô.

## 11. Bài thực hành

### Bài A — Nhập repository Git public vào workspace thử nghiệm

1. Chọn một Git repository public nhỏ, được phép sử dụng; ghi URL, tên hai branch/tag (nếu có) và một SHA commit.
2. Trong Bitbucket Cloud, **Create → Repository → Import repository**, nhập URL nguồn.
3. Chọn workspace/project thử nghiệm, đặt repo private và import.
4. Mở `Source`, `Branches`, `Commits`, `Tags`; ghi số branch/tag ở nguồn và đích.
5. Clone Bitbucket repo về thư mục mới và chạy `git log -5 --oneline`.
6. Trình bày ít nhất **hai loại dữ liệu** được chuyển và **hai loại metadata** không tự chuyển.

### Bài B — Chọn phương án khi nhập bị hạn chế

Xem các tình huống sau và giải thích lựa chọn:

| Tình huống | Hướng giải quyết kỳ vọng |
| --- | --- |
| Repo GitLab private, có PAT chỉ đọc, Bitbucket importer kết nối được | Import UI, giữ private và kiểm tra refs |
| Repo Git nội bộ chỉ truy cập từ máy VPN | Mirror clone/push từ máy có quyền vào cả nguồn và đích |
| Repo có hàng trăm Git LFS objects | Nhập Git refs và fetch/push LFS objects riêng, clone thử |
| Repo đang có 15 PR mở và phải lưu comments | Xây kế hoạch lưu/trích xuất metadata; import Git riêng |
| Repo nguồn là SVN | Chuyển SVN sang Git trước, rồi import Git |
| Bitbucket đích đã có nhiều commit sản phẩm | Không dùng mirror push xóa refs; phân tích cách tích hợp hoặc tạo repo mới |

### Câu hỏi tự kiểm tra

1. Vì sao tải ZIP rồi `git init` ở Bitbucket không giữ nguyên lịch sử?
2. Import Git có tự chuyển pull request và reviewer của GitHub/GitLab không?
3. `git push bitbucket --all` có đẩy cả tag hay phải dùng thêm lệnh nào?
4. Vì sao **Git LFS** có thể thiếu dù clone Bitbucket vẫn nhìn thấy file pointer?
5. Sau import, bằng chứng nào giúp xác minh branch `release/1.8` là đúng commit?
6. Khi source vẫn nhận push mới sau khi import, rủi ro gì phát sinh?
7. Cần thay đổi những gì để CI/CD, webhook và merge checks hoạt động ở đích?

**Tiêu chí hoàn thành:** Bạn có thể nhập repository Git mẫu, xác minh branch/tag/commit, chỉ ra các giới hạn của import, và mô tả kế hoạch cấu hình lại hợp tác nhóm sau cutover.

## 12. Tài liệu tham khảo

Tài liệu chính thức của Atlassian cho **Bitbucket Cloud**:

- [Import a repository from GitHub or GitLab](https://support.atlassian.com/bitbucket-cloud/docs/import-a-repository-from-github-or-gitlab/)
- [Import or convert code from an existing tool](https://support.atlassian.com/bitbucket-cloud/docs/import-or-convert-code-from-an-existing-tool/)
- [How to git push an existing repository/project to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/how-to-git-push-an-existing-repository-project-to-bitbucket-cloud/)
- [Resolve repository import errors (exit code 128)](https://support.atlassian.com/bitbucket-cloud/kb/repository-import-failed-with-the-remote-git-clone-failed-error-message/)
- [Create a repository](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository/)
- [Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Git LFS import wizard omits LFS files](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-import-existing-code-using-import-wizard-is-omitting-lfs-files/)
- [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/)
- [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)

Trong môi trường doanh nghiệp, xác thực lại yêu cầu provider, quyền và chính sách gói dịch vụ hiện tại trước khi chuyển repository sản xuất.
