# Làm việc với pull request bằng Atlassian for VS Code

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích Atlassian for VS Code (Atlascode) kết nối **Bitbucket Cloud**, **Jira** và trình soạn thảo theo cơ chế nào, cũng như sự khác nhau giữa dữ liệu PR trên máy chủ và mã Git trong thư mục local.
2. Cài extension chính thức từ Visual Studio Marketplace, xác thực với **Bitbucket Cloud** qua luồng được hỗ trợ và kiểm tra đúng repository/remote.
3. Tìm và lọc các pull request trong **Atlassian sidebar**, mở PR Details, kiểm tra nhánh nguồn/đích, commits, trạng thái build và Jira work item liên quan.
4. Tạo pull request từ **Command Palette** hoặc cây Bitbucket Pull Requests, điền tiêu đề, mô tả, reviewer và phạm vi thay đổi chính xác.
5. Checkout nhánh của một PR vào máy, đọc diff và bình luận trên file/dòng, thực hiện thay đổi theo phản hồi rồi commit/push để PR được cập nhật.
6. Phân biệt **comment**, **approve**, **request changes**, **merge** và **required merge checks**; tránh bấm nhầm thao tác có tác động lên nhánh bảo vệ.
7. Đối chiếu **build status/Pipelines**, source commit SHA, review và trạng thái PR trước khi quyết định merge, không suy từ biểu tượng màu xanh rằng mã đã được phát hành.
8. Xử lý các lỗi extension không hiện PR, sai tài khoản, thiếu quyền, sai remote, lỗi OAuth, checkout thất bại hoặc danh sách chưa refresh.
9. Tuân thủ quản lý quyền, secrets, bảo mật extension và quy trình cộng tác của nhóm; hoàn thành bài lab trong repository sandbox mà không tác động production.

Bài thuộc chương **Tích hợp mở rộng** của mô-đun **COLLABORATION_BITBUCKET**. Mục tiêu của mô-đun là cộng tác phát triển bằng workspace/repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật. Với extension Atlassian for VS Code, người học có thể thực hiện nhiều thao tác review ngay trong môi trường đang viết mã, trong khi Bitbucket Cloud vẫn là hệ thống lưu PR, reviews và chính sách merge.

> **Phạm vi và giới hạn:** Bài sử dụng **Bitbucket Cloud** và extension chính thức **Atlassian** trên Visual Studio Code; giao diện/nút có thể thay đổi theo phiên bản. Trang Marketplace hiện gọi extension **“Atlassian: Jira, Rovo Dev, Bitbucket”** (ID `Atlassian.atlascode`); một số tài liệu vẫn gọi **“Atlassian for VS Code”** hoặc **“Atlassian: Jira and Bitbucket”**. Atlassian mô tả ứng dụng trong nhóm **Atlassian Labs** nên cần kiểm thử trong môi trường phù hợp trước khi phụ thuộc vào chức năng cụ thể. Tất cả tài khoản, repository, branch, PR ID và kết quả trong ví dụ đều giả định.

## 1. Atlassian for VS Code là gì?

### 1.1. Extension đưa điều gì vào VS Code?

Atlassian for VS Code (thường được gọi theo tên dự án **Atlascode**) là một extension tích hợp các bề mặt làm việc của Atlassian vào IDE. Theo tài liệu Atlassian, extension có thể hiển thị:

- **Bitbucket Pull Requests**: danh sách PR theo repository, lọc PR đang mở/PR mình tạo/PR cần mình review, mở chi tiết, comment, checkout, approve và merge.
- **Bitbucket Pipelines**: danh sách builds, thông tin build, log và khả năng chạy pipeline theo chức năng/ quyền được hỗ trợ.
- **Jira work items**: tra cứu work item, mở chi tiết, liên hệ PR/branch với Jira key.
- **Rovo Dev**: chức năng mới được giới thiệu trong Marketplace nhưng không phải điều kiện bắt buộc để học tạo/review PR.

Điều quan trọng là **extension không thay thế Git**, không tự chạy test thay cho Pipelines và không loại bỏ quyền/merge checks của Bitbucket. Nó là một **giao diện bổ sung** cho các thao tác được phép.

### 1.2. Bốn nơi lưu trạng thái

| Thành phần | Đang giữ dữ liệu gì? | Tác động của thao tác |
| --- | --- | --- |
| **Git local** | Working tree, staged files, local branches, local commits, remote-tracking refs | Edit/commit/checkout/fetch trong VS Code hoặc terminal. |
| **Bitbucket Cloud** | Remote repository, PR, reviewers, comments, merge decisions | Create PR, comment, approve, merge qua extension/web. |
| **Pipelines** | Pipeline runs, statuses, logs, artifacts theo commit/run | Build status cần kiểm tra riêng; job có thể pending/failed. |
| **Jira** | Work item, trạng thái nghiệp vụ, liên kết phát triển | Jira key giúp truy vết mục đích, không tự chứng minh PR đã hoàn thành. |

Ví dụ tác giả sửa file trong VS Code và lưu vào working tree. **PR trên Bitbucket chưa có diff mới** cho tới khi thay đổi được commit và push tới nhánh nguồn. Ngược lại, bình luận review được tạo trong PR Details là **dữ liệu trên dịch vụ Bitbucket**, không phải một Git commit.

### 1.3. Luồng cộng tác hoàn chỉnh

```mermaid
flowchart TD
    A["Jira PAY-142<br/>mục tiêu thay đổi"] --> B["VS Code: clone/open repo<br/>feature branch"]
    B --> C["Sửa code, chạy test<br/>commit + push"]
    C --> D["Atlassian for VS Code<br/>Create Pull Request"]
    D --> E["Bitbucket Cloud<br/>PR + reviewer + diff"]
    E --> F["VS Code: mở Details<br/>review/comment/checkout"]
    F --> G["Tác giả sửa theo feedback<br/>commit + push SHA mới"]
    G --> H["Pipelines + merge checks<br/>theo revision hiện tại"]
    H --> I{"Review và điều kiện<br/>merge đã đạt?"}
    I -- "Chưa" --> F
    I -- "Có" --> J["Merge có quyền<br/>trên Bitbucket"]
    J --> K["Build/Deploy sau merge<br/>kiểm chứng riêng"]
```

Sơ đồ cho thấy **vòng phản hồi PR** cần liên hệ cả Git, review và CI. Một nút **Approve** trong extension không có nghĩa tất cả kiểm tra đã đạt; nút **Merge** không có nghĩa ứng dụng production đã cập nhật.

## 2. Điều kiện trước khi sử dụng

### 2.1. Yêu cầu kỹ thuật

- **VS Code tương thích extension**: kiểm tra mục Compatibility của Marketplace tại thời điểm cài; hiện trang Marketplace nêu VS Code **từ 1.77.0** (một số bài hướng dẫn cũ có số phiên bản tối thiểu thấp hơn).
- **Git** đã cài trên máy và hoạt động với repository; nên cấu hình `user.name`/`user.email` đúng danh tính.
- **Tài khoản Atlassian/Bitbucket Cloud** có quyền truy cập workspace và repository cần thao tác.
- **Git remote** trong thư mục mở trên VS Code trỏ đúng Bitbucket repository; extension dựa vào repository được kết nối để hiển thị PR.
- Có **quyền đọc** repository khi xem PR, quyền tạo PR/comment/approve/merge tùy thao tác và chính sách tổ chức.
- Nếu dùng Jira linkage, work item và tích hợp Jira–Bitbucket cần được cấu hình phù hợp và tài khoản có quyền xem.
- Kết nối mạng truy cập VS Code Marketplace, Bitbucket Cloud và OAuth callback/browser authorization.

Lưu ý: **Đăng nhập extension** và **xác thực Git clone/fetch/push** không phải lúc nào là cùng một cơ chế. Extension có thể dùng luồng OAuth trong trình duyệt, trong khi `git push` dùng **SSH key** hoặc Git Credential Manager/HTTPS credentials.

### 2.2. Xác minh repository bằng Git

Giả sử nhóm sử dụng repo sandbox:

```text
Workspace: devops-lab
Repository: checkout-api-practice
Destination branch: main
Feature branch: feature/PAY-142-quantity-check
```

Mở đúng thư mục chứa `.git` trong VS Code và chạy các lệnh **chỉ đọc** từ Terminal:

```bash
git rev-parse --show-toplevel
git status -sb
git remote -v
git branch -vv
git log -1 --format="%H %s"
```

Ví dụ remote có thể hiển thị:

```text
origin  git@bitbucket.org:devops-lab/checkout-api-practice.git (fetch)
origin  git@bitbucket.org:devops-lab/checkout-api-practice.git (push)
```

Nếu remote trỏ tới **repository khác**, **fork** hoặc một Bitbucket workspace khác, phải đối chiếu rõ nguồn và đích trước khi tạo PR. Đừng sửa remote bừa: cùng một tên `origin` có thể trỏ fork của developer; repo đích có thể là `upstream`.

### 2.3. Quyền Git, PR và merge là ba chuyện khác nhau

| Thao tác | Quyền hoặc điều kiện cần xem |
| --- | --- |
| Đọc danh sách/chi tiết PR | Có thể xem repository private và các PR liên quan. |
| Clone/fetch bằng Git | SSH/HTTPS credential có quyền đọc remote. |
| Push branch | Git authentication và quyền ghi branch, branch restrictions nếu có. |
| Tạo PR | Quyền và chính sách tạo PR với source/destination đã chọn. |
| Comment/code review | Quyền truy cập repository/PR; hành động được phân công. |
| Approve | Quyền và tư cách reviewer theo chính sách; approval không tự bỏ mọi merge checks. |
| Merge | Quyền merge vào nhánh đích và mọi required checks/restrictions còn hiệu lực. |

**Không cấp quyền Admin** chỉ vì extension không nhìn thấy PR. Trước hết kiểm tra remote, đăng nhập, permissions và bộ lọc của cây PR.

## 3. Cài đặt extension và kết nối Bitbucket Cloud

### 3.1. Cài extension chính thức

1. Mở **Visual Studio Code**.
2. Chọn biểu tượng **Extensions** ở Activity Bar hoặc mở Extensions view.
3. Tìm `Atlassian`; chọn extension do **Atlassian** phát hành, Marketplace identifier `Atlassian.atlascode`.
4. Đọc publisher, permissions, compatibility và phiên bản; chọn **Install**.
5. Nếu VS Code yêu cầu, reload cửa sổ hoặc khởi động lại extension host.
6. Mở thư mục Git repository sandbox của bạn.

**Đường dẫn chính thức:** https://marketplace.visualstudio.com/items?itemName=Atlassian.atlascode

Không cài nhầm một extension tên gần giống do publisher không được kiểm chứng. Tránh tải file VSIX từ nguồn lạ hoặc tắt các kiểm soát tổ chức chỉ để cài bằng được.

### 3.2. Xác thực Bitbucket Cloud bằng luồng OAuth

Theo tài liệu **Get started with VS Code** của Atlassian:

1. Trong VS Code, mở **Command Palette**: `Ctrl+Shift+P` trên Windows/Linux hoặc `Cmd+Shift+P` trên macOS.
2. Gõ `Atlassian: Open Settings` rồi nhấn Enter.
3. Chọn tab **Bitbucket**, mở phần **Authentication**.
4. Chọn **Login to Bitbucket Cloud**.
5. Trình duyệt mở trang **OAuth authorization**; xác minh domain, tài khoản và danh sách quyền được yêu cầu.
6. Khi đúng, chọn **Grant access**.
7. Chọn **Back to VS Code** để trở lại IDE.
8. Quay lại Atlassian sidebar và kiểm tra repository/PR có hiện.

Không dán password/token vào một hộp thoại không rõ nguồn gốc. **Bitbucket Cloud OAuth** và xác thực **Bitbucket Data Center/Server** là các luồng khác nhau; bài này dùng Cloud.

### 3.3. Đăng nhập Jira là tùy nhu cầu

Nếu cần mở Jira work item liên quan:

1. Vào `Atlassian: Open Settings`.
2. Chọn tab Jira → Authentication.
3. Dùng **Login to Jira Cloud**, chọn Jira site được phép trong trang ủy quyền.
4. Xác minh work item có thể truy cập bằng đúng tài khoản.

Theo Marketplace, **Jira, Bitbucket và Rovo Dev có luồng xác thực riêng**. Đăng nhập Jira không bảo đảm PR Bitbucket hiện ra; đăng nhập Rovo Dev cũng **không phải điều kiện** dùng PR explorer.

### 3.4. Extension được cài nhưng chưa thấy repository

Kiểm tra theo thứ tự:

1. VS Code đã mở **folder Git thật** chưa?
2. `git remote -v` có trỏ tới `bitbucket.org` và đúng workspace/repo không?
3. Tài khoản đăng nhập extension có quyền xem repo ấy không?
4. Đúng Bitbucket Cloud, không nhầm host Data Center?
5. Atlassian sidebar/tree view có bị ẩn hoặc filter không?
6. Đã refresh tree hay restart VS Code sau khi đổi quyền chưa?

Không bắt đầu bằng xóa credentials/keychain hoặc sửa global Git config nếu chưa xác định nguyên nhân.

## 4. Làm quen với Atlassian sidebar và Pull Requests explorer

### 4.1. Mở cây Pull Requests

1. Chọn **biểu tượng Atlassian** ở Activity Bar bên trái.
2. Mở panel **BITBUCKET PULL REQUESTS** (tên hiển thị có thể thay đổi theo phiên bản).
3. Nếu panel bị thu gọn, bấm tiêu đề để mở; nếu bị ẩn, vào **Atlassian Settings** để bật explorer.
4. Kiểm tra danh sách các PR mà tài khoản có quyền truy cập.
5. Dùng biểu tượng **Refresh** khi muốn lấy dữ liệu mới.

Theo tài liệu Atlassian, tree view có **auto-refresh interval** và **new PR notification frequency** cấu hình được. Vì vậy dữ liệu hiển thị có thể chậm một khoảng so với trang Bitbucket; khi sắp quyết định merge, hãy refresh và xem lại trạng thái server.

### 4.2. Các bộ lọc quan trọng

Mặc định explorer thường hiển thị **PR đang mở**. Người dùng có thể đổi bộ lọc để xem:

- **All open pull requests**: những PR đang mở trong phạm vi kết nối.
- **PRs created by me**: PR do chính mình tạo.
- **PRs waiting for my review**: PR đang cần mình xem xét.

Nếu PR đã **MERGED/DECLINED** mà không hiện trong bộ lọc open, điều này không có nghĩa PR biến mất. Dùng trang Bitbucket trên trình duyệt hoặc chức năng lọc khác được phiên bản hỗ trợ.

### 4.3. Mở PR Details

Trong cây PR, chọn **Details** hoặc hành động **View Pull Request**. Ở màn chi tiết có thể thấy các vùng:

| Khu vực/hành động | Cách dùng |
| --- | --- |
| **Linked PR path** | Mở PR tương ứng trên Bitbucket Cloud trong trình duyệt. |
| **Title/description** | Xem mục đích, phạm vi, bằng chứng kiểm thử và các rủi ro. |
| **Source/destination** | Xác định nhánh và repository đang được đề nghị hợp nhất. |
| **Build Status** | Kiểm tra trạng thái build mới nhất được hiển thị; mở chi tiết nếu cần. |
| **Commits** | Xem các commit trong PR, mở commit trên Bitbucket khi cần. |
| **Related work items** | Mở Jira work item liên quan để hiểu bối cảnh. |
| **Comments** | Trao đổi về thay đổi hoặc các câu hỏi review. |
| **Checkout source branch** | Đưa code ở nhánh nguồn về working tree Git local. |
| **Approve / Merge** | Thao tác có tác động thật trên PR; chỉ dùng theo quyền/quy trình. |

Các nhãn và vị trí nút có thể khác với ảnh trong tài liệu vì extension được cập nhật. Nguyên tắc là đối chiếu **PR URL, repository, branch, SHA và status thực tế** chứ không học thuộc một tọa độ nút.

### 4.4. Cập nhật và thông báo

Một developer vừa push commit mới nhưng explorer chưa refresh. Hãy:

1. Chọn refresh ở tree view.
2. Mở lại PR Details.
3. So source commit/updated time và số lượng commits trên Bitbucket web.
4. Kiểm tra build status của **SHA mới**, không dùng nhầm build cũ.

Thông báo từ extension chỉ hỗ trợ nhận biết thay đổi. **Không dùng notification làm bằng chứng đầy đủ** để kết luận PR đã đủ approvals hoặc đã merge.

## 5. Tạo pull request ngay trong VS Code

### 5.1. Preflight: tạo PR từ một nhánh có thay đổi thật

Giả sử Jira work item `PAY-142` yêu cầu bổ sung kiểm tra `quantity`. Developer tạo branch:

```text
feature/PAY-142-quantity-check
```

Những việc phải hoàn tất trước khi nhấn **Create Pull Request**:

1. Xác định đúng repository nguồn và destination repository.
2. Tạo feature branch từ nhánh gốc theo branching model của team.
3. Đảm bảo commit đã push lên remote mà Bitbucket có thể truy cập.
4. Chạy các phép kiểm tra có thể chạy ở local và kiểm tra các thay đổi ngoài ý muốn.
5. Dùng `git diff` để xem những file thực sự thay đổi.
6. Xác định destination branch `main`, `develop` hoặc `release/x.y` theo quy định chứ không dùng nhánh mặc định một cách mù quáng.
7. Xem PR tương tự đã tồn tại chưa; không tạo PR trùng cho cùng source/destination.
8. Chuẩn bị title, description và những reviewer phù hợp.

Ví dụ trong terminal VS Code:

```bash
# Lệnh chỉ đọc để xác minh trước khi tạo PR
git status -sb
git remote -v
git branch --show-current
git log -3 --oneline
git diff --stat origin/main...HEAD
git log --oneline origin/main..HEAD
```

Mẫu giả định local đã fetch `origin/main` và remote đúng repository. Nếu source branch từ fork, tên remote có thể là `fork` và base remote là `upstream`; thay lệnh cho phù hợp, **không** kết luận từ tên remote mặc định.

### 5.2. Tạo PR qua Command Palette

Theo trang **Bitbucket pull requests in VS Code** của Atlassian:

1. Mở **Command Palette** bằng `Ctrl+Shift+P` (Windows/Linux) hoặc `Cmd+Shift+P` (macOS).
2. Gõ `Atlassian: Create Pull Request` và chọn lệnh này.
3. Trong form, kiểm tra **repository và source branch**.
4. Chọn **destination repository/branch** theo quy trình.
5. Điền **title**, **description** và những trường khác mà phiên bản extension cung cấp.
6. Chọn reviewer nếu biểu mẫu hỗ trợ và tài khoản có quyền.
7. Đọc lại toàn bộ form, đặc biệt chiều **source → destination**.
8. Nhấn **Create pull request**.
9. Khi PR được tạo, extension mở **Pull Request Details**; ghi PR URL/ID để chia sẻ và audit.

Không có bước nào trong số này tự push **working tree chưa commit**. Nếu bạn vừa sửa file mà chưa commit/push, PR chỉ so những commits Bitbucket đã biết ở source branch.

### 5.3. Tạo PR qua explorer hoặc menu ngữ cảnh

Atlassian còn tài liệu hóa các đường vào:

- **Atlassian sidebar → BITBUCKET PULL REQUESTS → dấu **: mở form **Create Pull Request**.
- **Editor context menu**: chuột phải vào mã và chọn **Create Pull Request** nếu phiên bản/điều kiện hỗ trợ.
- **Command Palette**: dùng lệnh `Atlassian: Create Pull Request`.

Cả ba đều là đường vào thao tác tạo **cùng loại tài nguyên PR** trên Bitbucket. Đừng tạo ba lần để thử từng đường vào trong repository thật. Trong lab, chỉ chọn **một** cách và ghi đường đã dùng.

### 5.4. Chuẩn bị tiêu đề và mô tả có thể review

Ví dụ đề xuất:

```text
Title:
PAY-142 Validate checkout quantity before order creation

Description:
## Purpose
Reject zero or negative quantity before persisting an order.

## Scope
- Add validator for quantity.
- Update unit tests for 0, -1 and valid positive quantity.
- No database schema migration.

## Verification
- Local unit tests: [actual command/result]
- Bitbucket Pipelines: [link when run is available]
- Manual checks: [actual evidence or not performed]

## Risks
- Existing clients may send quantity=0; verify API error contract.
- Rollback: redeploy previous compatible artifact if approved.

## Jira
PAY-142
```

Các phần trong `[ ... ]` là **chỗ điền bằng chứng thật**, không phải kết quả đã được kiểm tra. Nếu pipeline chưa chạy, ghi **“Pending / chưa có kết quả”** thay vì tự viết “tests passed”.

**Tiêu đề** nên mô tả thay đổi và Jira key theo quy ước. **Mô tả** nên cho reviewer thấy mục đích, phạm vi, cách kiểm thử, rủi ro và cách đánh giá. Đừng paste secret, JWT, access token, dữ liệu khách hàng hoặc logs thô nhạy cảm vào description.

### 5.5. Reviewer được mời không phải approval đã đạt

Khi thêm reviewer lúc tạo PR:

- Bạn mới **yêu cầu một người xem xét**, chưa có bằng chứng họ đã đọc diff.
- Default reviewers hoặc code owners có thể được áp dụng theo project/repo settings.
- Required reviewers, số lượng approvals và merge checks là **chính sách riêng**.
- Một reviewer có thể xem PR nhưng không đủ quyền merge vào branch bảo vệ.
- Việc đổi source commit sau review có thể yêu cầu kiểm tra lại theo policy.

Trước khi giao PR, kiểm tra reviewer có thể đọc đúng source repository, đặc biệt với fork/private repo.

### 5.6. Tạo PR từ fork

Trong fork workflow, nguồn và đích không nhất thiết thuộc cùng repository:

```text
Source: mai-dev/checkout-api
        feature/PAY-142-quantity-check

Destination: acme-lab/checkout-api
             main
```

Trước Create:

1. Xác minh cả **source repository** và **destination repository** trong form.
2. Kiểm tra branch đã được push lên fork.
3. Kiểm tra workspace/repository policy có chấp nhận fork PR không.
4. Đảm bảo reviewer có thể truy cập diff.
5. Không giả định Pipelines sẽ cung cấp deployment secrets cho code từ fork.
6. Nếu form extension không hỗ trợ đầy đủ lựa chọn repository/branch trong hoàn cảnh này, mở **Bitbucket Cloud web UI** và tạo PR qua quy trình chính thức.

Không chuyển nhầm PR từ fork vào nhánh release/production chỉ vì form tự chọn một branch mặc định.

### 5.7. Sau khi tạo: kiểm tra trên server

Một checklist nhỏ:

```text
PR URL/ID:           [actual link]
Destination repo:    [expected repository]
Source repo/branch:  [expected source]
Destination branch:  [expected target]
Title/description:   [actual content]
Reviewers:           [requested users]
Diff/commits:        [expected changes only]
Build status:        [pending/successful/failed/not configured]
```

Không ghi “PR created” chỉ vì form đã đóng; mở **PR Details** hoặc web URL và kiểm tra đối tượng có tồn tại thật.

## 6. Checkout nhánh nguồn của PR vào máy local

### 6.1. Checkout source branch là gì?

Trong **PR Details**, Atlassian tài liệu hóa nút **Checkout source branch**. Tùy tình huống, extension có thể đưa nhánh nguồn của PR vào local repository để bạn **đọc mã bằng VS Code, chạy test và thực hiện thay đổi**.

Nút này **không phải Merge**, không phê duyệt PR, không deploy và không tự cập nhật mã remote chỉ vì branch được checkout.

### 6.2. Bước chuẩn bị trước checkout

Một reviewer đang làm dở feature riêng trong cùng folder. Nếu đổi branch khi có uncommitted changes, có thể dẫn đến:

- Git chặn checkout vì file sẽ bị ghi đè.
- Working tree chứa sửa đổi local không liên quan.
- Reviewer vô tình commit file của chính mình vào nhánh PR.
- Test bị ảnh hưởng bởi file chưa tracked hoặc cấu hình môi trường riêng.

Vì vậy cần:

1. Chạy `git status -sb`.
2. Commit hoặc cất thay đổi theo chính sách trước khi chuyển branch.
3. Kiểm tra `git remote -v` và nhánh source repo.
4. Xác nhận PR đang trỏ source SHA nào trên Bitbucket.
5. Chỉ sau đó chọn **Checkout source branch**.

Không dùng `git reset --hard` hoặc `git clean -fd` để “sửa nhanh” checkout trong lab nếu còn dữ liệu local của người dùng.

### 6.3. Workflow checkout từ PR Details

1. Mở Atlassian sidebar → Bitbucket Pull Requests.
2. Chọn PR cần review → **Details**.
3. Kiểm tra PR URL, source/destination và nhánh nguồn.
4. Chọn **Checkout source branch**.
5. Nếu extension yêu cầu fetch, xác thực Git hoặc chọn remote, thực hiện với repository đúng quyền.
6. Dùng terminal kiểm tra **branch hiện tại và SHA**:

```bash
git status -sb
git branch --show-current
git log -1 --format="%H %s"
git remote -v
```

7. So sánh source SHA với PR trên Bitbucket sau khi refresh/fetch.

**Đừng mặc định checkout luôn tới SHA mới nhất** khi một developer khác vừa force-push; Git local phải được fetch/đồng bộ phù hợp và bạn cần xác minh revision.

### 6.4. Kiểm chứng bằng Git khi cần

Các lệnh đọc thông tin:

```bash
git fetch --all --prune
git status -sb
git log --oneline --decorate -8
git diff --stat origin/main...HEAD
git diff --check
```

`git fetch --all --prune` sẽ cập nhật remote-tracking refs và loại những remote-tracking refs không còn trên remote; nó không thay sửa đổi working tree nhưng **có tác động lên local refs**. Trên fork, đối chiếu với base remote thực sự (chẳng hạn `upstream/main`), không mặc định `origin/main` là destination.

Nếu repository rất lớn, cân nhắc scope fetch theo nhu cầu. Không chạy Git command có tác động mạnh lên branch bảo vệ nếu không hiểu ref nào đang được sửa.

### 6.5. Xem diff nguồn so với base

Ví dụ khi base là `origin/main` và branch hiện tại là source branch:

```bash
# Thay branch base đúng thực tế, dùng ba dấu chấm để so từ merge-base.
git diff --stat origin/main...HEAD
git diff --name-status origin/main...HEAD
git diff --check origin/main...HEAD
git log --oneline origin/main..HEAD
```

Điểm đáng chú ý:

- `git diff base...HEAD` dùng merge-base để xem thay đổi của source branch so với base theo cách Git diễn giải.
- `git diff base..HEAD` là so hai snapshot, **không luôn có cùng ý nghĩa** khi nhánh đích đã tiến.
- Bitbucket PR diff và Git diff local có thể khác nếu destination branch hoặc source SHA đã đổi, hoặc PR có cách tính merge-base riêng.
- Khi đánh giá mergeability, vẫn cần xem conflict và trạng thái PR trên Bitbucket; một `git diff --check` đạt **không chứng minh merge checks đạt**.

### 6.6. Checkout một PR từ fork/private repository

Nếu source branch ở fork, extension cần kết nối đến source repository và Git có thể cần remote/fetch permissions. Trong trường hợp checkout thất bại:

1. Xem source repository có đọc được qua browser Bitbucket không.
2. Kiểm tra tài khoản OAuth và Git remote credential có quyền ở fork không.
3. Không dùng token của người khác để clone private fork.
4. Đọc hướng dẫn lỗi từ extension; nếu không xử lý được, review diff trực tiếp trong Bitbucket Cloud web.
5. Có thể dùng một **worktree hoặc clone riêng** theo chính sách để tránh ảnh hưởng working tree hiện tại.

**Lưu ý:** Không giả định extension tự cấu hình đúng tất cả remotes cho fork hoặc xử lý mọi trường hợp cross-repository. Luôn kiểm tra Git state trước/sau.

### 6.7. Dùng `git worktree` để review không làm mất ngữ cảnh

Với người thường review nhiều PR, có thể cân nhắc **Git worktree** trong môi trường cho phép:

```bash
# Ví dụ chỉ minh họa: đảm bảo local branch pr-review-142 chưa tồn tại.
git worktree add ../checkout-pr-142 -b pr-review-142 origin/feature/PAY-142-quantity-check
```

Lệnh này **tạo thư mục và branch local mới**, không được dùng nếu ref không tồn tại hoặc branch đã được checkout ở worktree khác. Nó giúp reviewer giữ main working tree đang làm dở. **Không phải lệnh thuộc extension**; đây là workflow Git bổ sung.

Khi xong, đóng các file trong worktree riêng và xử lý xóa theo Git/worktree policy; không xóa thư mục thủ công khi còn thay đổi chưa lưu.

## 7. Review diff và bình luận trên pull request

### 7.1. Review nên bắt đầu từ ngữ cảnh

Trước khi comment từng dòng:

1. Đọc Jira work item hoặc mục tiêu PR trong description.
2. Xem phạm vi file thay đổi, commits và destination branch.
3. Xác nhận source SHA, các lần push mới kể từ vòng review trước.
4. Xác định test/CI nào đã chạy và còn pending.
5. Kiểm tra các vùng rủi ro: authentication, authorization, DB, migration, security, backward compatibility, pipeline YAML, secrets và logging.
6. Ưu tiên phản hồi **có hành động rõ ràng** thay vì nhận xét chung “code không tốt”.

### 7.2. Đọc diff ngay trong VS Code

Atlassian hỗ trợ **review và comment inline trong diff view**. Tùy phiên bản:

- Mở **PR Details** và lựa chọn file/changeset cần xem.
- Đọc phần diff trong editor, đối chiếu ngữ cảnh trước/sau.
- Chọn dòng hoặc vùng thay đổi để thêm comment nơi UI cho phép.
- Nếu có nút **Open Changeset**, extension có thể mở changeset trên Bitbucket browser.
- Nếu diff quá lớn/khó hiển thị hoặc không có tính năng review mới của web, dùng PR **Files changed** trên Bitbucket Cloud.

**Không gán một hành động trong browser mới thành nút bắt buộc phải có trong extension**. Tài liệu hiện hành về web UI và extension là hai bề mặt khác nhau; extension không nhất thiết tái hiện mọi tính năng như multi-line comments, tasks hay review batch.

### 7.3. Bình luận có chất lượng

Ví dụ comment về kiểm tra đầu vào:

```text
Ở validator này, quantity=0 và quantity âm được kiểm tra,
nhưng chưa thấy trường hợp NaN / giá trị không phải số nguyên.
Có thể bổ sung test và xác nhận API trả cùng lỗi 400 theo contract không?
```

Ví dụ comment về bảo mật:

```text
Đoạn log hiện in nguyên payload đơn hàng.
Vui lòng chỉ ghi correlation ID và mã lỗi, không log token hoặc dữ liệu khách hàng.
Tham chiếu coding standard của nhóm ở ticket PAY-142.
```

Một comment nên có:

- **Vị trí cụ thể**: file/dòng hoặc phần PR liên quan.
- **Vấn đề/rủi ro**: vì sao cần sửa.
- **Kỳ vọng**: ví dụ hoặc tiêu chí chấp nhận rõ.
- **Mức độ**: blocking hay suggestion nếu team dùng quy ước đó.

Tránh gửi hàng chục comment trùng lặp hoặc đề nghị mở quyền/admin chỉ để test dễ dàng.

### 7.4. Comment tổng quan và comment inline

| Loại | Nội dung thích hợp | Nơi dùng |
| --- | --- | --- |
| **General PR comment** | Mục tiêu, kết luận vòng review, đề nghị bổ sung bằng chứng | PR Details, Activity hoặc nơi bình luận chung. |
| **Inline diff comment** | Vấn đề ở dòng/file cụ thể | Diff view trong extension khi hỗ trợ hoặc Bitbucket web. |
| **Task / blocking checklist** | Công việc cần giải quyết trước merge theo policy | Bitbucket web nếu extension không hỗ trợ đầy đủ. |
| **Approval** | Trạng thái review của người có trách nhiệm | Hành động riêng, không phải văn bản comment. |

**Comment không đồng nghĩa Approve**. Một lời “LGTM” trong bình luận chưa chắc làm Bitbucket ghi nhận approval theo đúng reviewer account; cần dùng chức năng approval nếu chủ ý phê duyệt.

### 7.5. Sau khi comment: kiểm tra nó đã lưu

1. Chọn hành động gửi/tạo comment trong UI.
2. Đợi phản hồi có thể thấy trong PR Details.
3. Refresh cây hoặc mở PR trên Bitbucket Cloud web.
4. Kiểm tra nội dung, người gửi, file và vị trí comment.
5. Nếu nhận lỗi xác thực/quyền/mất mạng, **đừng mặc định đã gửi** hoặc bấm gửi hàng loạt.

Không đưa mật khẩu, access token hoặc logs có thông tin khách hàng vào comment để chứng minh lỗi.

## 8. Phản hồi review: sửa code, push và yêu cầu xem lại

### 8.1. Vòng sửa đổi đúng

Khi một reviewer yêu cầu thêm tests:

1. Tác giả mở source branch của PR trong VS Code.
2. Đọc toàn bộ comment, phân loại lỗi bắt buộc và đề xuất.
3. Sửa code và thêm tests.
4. Chạy kiểm tra tại local nếu môi trường cho phép.
5. Kiểm tra `git diff` và `git status` để tránh thêm file nhạy cảm.
6. Commit lên **đúng source branch**.
7. Push lên remote.
8. Refresh PR Details, xác nhận source SHA và diff đã cập nhật.
9. Theo dõi Pipelines chạy trên SHA mới.
10. Trả lời comment và mời reviewer kiểm tra lại; chỉ đóng/resolve task khi điều kiện thật sự đã hoàn tất.

### 8.2. Các lệnh Git minh họa

```bash
git status -sb
git diff --check
git diff --stat

# Sau khi đã tự kiểm tra nội dung và chỉ stage file mong muốn:
git add src/order-validator.ts test/order-validator.test.ts
git diff --cached --check
git diff --cached --stat
git commit -m "PAY-142 cover non-integer quantity cases"

# Push branch hiện tại sau khi xác minh remote tracking và quyền:
git push origin feature/PAY-142-quantity-check
```

Các file chỉ là **đường dẫn giả định**, phải đổi theo repo thật. Nếu source branch thuộc fork, push về remote của fork có quyền ghi, không mặc định là `origin`. **Không** dùng `git push --force` để ghi đè lịch sử mà team đang review nếu không có quy trình phê duyệt riêng.

### 8.3. Vì sao PR tự thấy commits mới?

PR tham chiếu **source branch** và **destination branch** trên server. Khi bạn push commit mới lên source branch đó, Bitbucket có thể cập nhật:

- Source head commit SHA.
- Danh sách commit và diff.
- Các comment đặt trên dòng có thể trở thành **outdated**.
- Build statuses/Pipelines theo điều kiện trigger.
- Một số approval/merge checks theo chính sách có thể cần đánh giá lại.

Tuy nhiên **sửa file local chưa push** không tự cập nhật PR trên server. Và **Push successful** chưa có nghĩa CI xanh; người học cần mở run status trên đúng revision.

### 8.4. Kiểm tra lần review tiếp theo

Reviewer nên đọc:

1. Changelog hoặc mô tả tác giả trả lời cho từng blocking comment.
2. Changes kể từ vòng trước, không chỉ những dòng cũ.
3. Source SHA hiện tại so với SHA đã review.
4. Tests mới/đã sửa và kết quả Pipelines.
5. Các task unresolved, approvals còn hiệu lực hay cần làm lại.

Trên Bitbucket Cloud web, reviewer có thể dùng bộ lọc changes since last review/commits khi UI hỗ trợ. Nếu extension không có bộ lọc tương đương, **mở PR trên trình duyệt**, không tự cho rằng “review cũ vẫn đúng”.

### 8.5. Tránh tự merge PR sau khi sửa

Một tác giả vừa sửa comment của mình không nên tự phê duyệt và merge theo cách trái policy, kể cả extension hiển thị nút. Đội phải giữ **separation of duties** nếu quy trình yêu cầu reviewer độc lập.

## 9. Approve và Merge từ extension: những điều phải xác minh

### 9.1. Hai nút có tác động thật

Theo hướng dẫn chính thức, PR Details của Atlassian for VS Code có thể hiển thị:

- **Approve**: ghi nhận approval trên PR cho danh tính reviewer có quyền.
- **Merge**: gửi yêu cầu merge PR trên Bitbucket, theo cơ chế/phân quyền và kiểm tra được dịch vụ hỗ trợ.

Hai nút này **không phải nút thử nghiệm vô hại**. Chọn Approve có thể làm thay đổi điều kiện cho phép merge; chọn Merge có thể thay đổi nhánh đích của toàn đội và kích hoạt Pipelines/webhooks/deployment. Trong lab cơ bản, **không thực hiện Merge trên nhánh thật**.

### 9.2. Khi nào nên Approve?

Reviewer có thể approve sau khi:

1. Đã đọc đầy đủ diff và các file nhạy cảm.
2. Hiểu mục đích nghiệp vụ của Jira/PR.
3. Xác nhận phạm vi thay đổi đúng mô tả.
4. Đối chiếu source SHA và tất cả thay đổi từ vòng review trước.
5. Các blocking comments/tasks đã được giải quyết thực tế.
6. Những test/review requirements cần reviewer xác minh có đủ bằng chứng.
7. Không có rủi ro bảo mật hoặc triển khai chưa được xử lý theo policy.

**Approve không có nghĩa Merge**. Nếu CI đang pending, một approval vẫn không thay thế required build status. Nếu team yêu cầu ít nhất hai approvals độc lập, một người bấm Approve không tự đạt điều kiện.

### 9.3. Request changes và task blocking

Trong Bitbucket Cloud web, reviewer có thể dùng quy trình **Start review → Finish Review**, comment, tạo task và chọn approval status, tùy giao diện/chính sách. Nhưng **không mặc định toàn bộ các thao tác review nâng cao ấy xuất hiện trong Atlassian for VS Code**.

Khi cần:

- Đặt hoặc xử lý **blocking task**.
- Xem comments đã **resolved/outdated** theo bộ lọc chi tiết.
- Xem các thay đổi **since last review**.
- Dùng **Request changes** hoặc các tính năng review batch mà phiên bản extension không cung cấp.
- Kiểm tra merge queues/custom merge checks hoặc policies đặc thù.

...hãy mở **Open in Bitbucket** trong PR Details rồi dùng **web UI** để làm đúng thao tác. Không viết một comment “request changes” và coi như đã ghi nhận trạng thái review chính thức khi UI có loại hành động riêng.

### 9.4. Checklist trước Merge

| Kiểm tra | Bằng chứng cần có |
| --- | --- |
| **Đúng PR/repo/branch** | PR URL, source/destination, repository và branch được xác minh. |
| **Source SHA hiện tại** | Diff, commits và latest push không khác bản đã review. |
| **Reviewers/approvals** | Đủ người/nhóm cần thiết và approval còn hiệu lực. |
| **Blocking tasks** | Tất cả task bắt buộc đã được giải quyết. |
| **Merge checks** | CI/status/mergeability requirements đạt theo policy. |
| **Conflict** | Không có conflict hoặc đã xử lý bằng quy trình có review. |
| **Merge strategy** | Merge commit, squash, fast-forward hoặc biến thể được repo hỗ trợ và được team cho phép. |
| **Deploy consequence** | Biết merge vào main/release có kích hoạt Pipelines/webhook/deployment hay không. |
| **Quyền thực thi** | Người merge được phép và thao tác được audit. |

Mọi điều kiện phải lấy từ **trạng thái server mới nhất**. Việc extension vẫn hiển thị nút Merge không có nghĩa toàn bộ checks đã đạt hoặc người dùng nên bấm nút ngay.

### 9.5. Merge strategy thay đổi lịch sử Git

Bitbucket có thể cho chọn merge strategy theo cài đặt repository/project:

| Chiến lược | Tác động khái quát | Điều cần cân nhắc |
| --- | --- | --- |
| **Merge commit** | Tạo commit merge giữ topology của nhánh PR | Có thể phù hợp audit theo PR; revert merge commit cần hiểu parent. |
| **Squash** | Gộp nội dung thành commit mới ở branch đích | Source commits không còn cùng ancestry trên đích; cần message rõ. |
| **Fast-forward** | Di chuyển branch đích tới commit nguồn khi có thể | Đòi điều kiện lịch sử tuyến tính; có thể không khả thi nếu nhánh phân kỳ. |
| **Các biến thể rebase** | Tái tạo commit/rebase theo tùy chọn được cấu hình | SHA/lịch sử có thể khác source; cần đánh giá audit. |

Chọn strategy là **quyết định thay đổi lịch sử repository**, không phải một thao tác giao diện cho đẹp. Khi menu extension không hiển thị chính xác sự lựa chọn hoặc policy dự án phức tạp, mở **Bitbucket Cloud web UI** để xác minh trước khi merge.

### 9.6. Sau Merge phải kiểm tra gì?

1. PR `state` thực sự là **MERGED** trên Bitbucket server.
2. Destination branch có commit/change mong đợi.
3. Merge commit/squash SHA thực tế được ghi nhận.
4. Build status trên destination branch chạy theo policy (có thể khác build PR).
5. Jira work item có trạng thái nghiệp vụ đúng (không tự gán Done chỉ vì merge).
6. Nếu pipeline triển khai được kích hoạt, kiểm tra deployment environment/runtime riêng.

Không kết luận “phát hành thành công” chỉ vì trạng thái PR đã MERGED.

### 9.7. Quy tắc cho bài lab

Để an toàn, người học có thể:

- Mở PR Details và đọc điều kiện merge.
- Ghi lại hành động sẽ dùng và quyền cần thiết.
- Comment/test trong repository sandbox.
- **Không bấm Merge** trừ khi giảng viên giao riêng một nhánh sandbox, người học được phép và đã xác minh tất cả checks.

## 10. Đọc trạng thái Bitbucket Pipelines ngay trong VS Code

### 10.1. Build Status trong PR Details

Theo Atlassian, PR Details có biểu tượng **Build Status** cho phép mở thông tin build gần nhất. Extension còn có explorer **Bitbucket Pipelines** hỗ trợ xem lịch sử, chi tiết và logs của build.

Những câu hỏi cần trả lời trước khi diễn giải:

1. Build này được kích hoạt bởi **PR**, **push branch** hay một custom/scheduled pipeline?
2. Run/build number và commit SHA là gì?
3. Build thuộc source SHA **hiện tại** hay revision trước?
4. Có step nào pending, fail hoặc chỉ chạy `echo`?
5. Có artifact/test report thực sự không?
6. Có chạy trong môi trường/runner phù hợp policy không?

Đừng coi biểu tượng build xanh là bằng chứng tất cả test của repo đều được cấu hình và chạy.

### 10.2. Mở Pipelines explorer

1. Chọn **Atlassian sidebar**.
2. Mở panel **BITBUCKET PIPELINES** (tên có thể thay đổi).
3. Xác định đúng repository/branch.
4. Chọn build cần xem.
5. Mở detail và log của từng step nếu tài khoản có quyền.
6. Ghi run link, SHA, state và những test quan trọng đã thực thi.

Nếu một chức năng cụ thể không có trong phiên bản extension, dùng **Pipelines** trên Bitbucket Cloud web. Hai bề mặt có thể không hiển thị cùng mức chi tiết.

### 10.3. Phân biệt các trạng thái

| Trạng thái build | Ý nghĩa giới hạn | Reviewer nên làm |
| --- | --- | --- |
| **Pending/Queued** | Chưa có kết quả cuối; có thể chờ runner hoặc phụ thuộc | Không kết luận pass, chờ hoặc điều tra queue. |
| **In progress** | Các step chưa hoàn tất | Kiểm tra tiến độ và revision. |
| **Successful** | Các step được chạy trong run báo đạt | Xác minh test scope/commit SHA trước khi dùng. |
| **Failed** | Có lỗi script/test/runtime | Đọc log, phân biệt lỗi code và hạ tầng. |
| **Stopped** | Run dừng, không có kết quả test hoàn chỉnh | Không coi như pass. |
| **Not configured/no status** | Không có build/status tương ứng hiển thị | Kiểm tra chính sách CI và repository; không tự giả định đạt. |

Từ extension/web, bạn có thể thấy **commit status**, **PR merge checks** và **pipeline run status** là những lớp dữ liệu liên quan nhưng không đồng nghĩa.

### 10.4. Source SHA và merge result

Giả sử:

```text
PR #84
Source head: A
Destination main: M
Pipeline #501 ran at A: Successful
Developer pushed B, replacing A
Pipeline #502 at B: Pending
```

Khi đó `#501` không chứng minh code ở **B** đã pass. Nếu đội có pipeline kiểm tra **merge result** hoặc policies dùng build status theo revision, phải xác minh check nào được yêu cầu trên Bitbucket. Đừng tự sửa merge checks để cho PR đi qua.

### 10.5. Kiểm chứng job không đồng nghĩa deployment

Một pipeline xanh có thể chỉ chạy lint/test. Một PR MERGED có thể khởi chạy pipeline `main` nhưng **chưa triển khai**. Để kết luận code đã tới staging/production, cần đối chiếu:

- Deployment step/run được cấu hình.
- Artifact digest/build provenance.
- Environment, người phê duyệt và trạng thái apply.
- Runtime health/business checks sau deploy.

**VS Code là nơi thuận tiện đọc thông tin, không phải nguồn duy nhất để kết luận phát hành.**

## 11. Liên kết PR với Jira trong extension

### 11.1. Vì sao Jira key hữu ích?

Trong một nhóm DevOps, PR thường xuất phát từ một yêu cầu nghiệp vụ:

```text
Jira work item: PAY-142
Branch: feature/PAY-142-quantity-check
Commit: PAY-142 add validation for zero quantity
PR: PAY-142 Validate checkout quantity
```

Atlassian for VS Code có thể hiển thị **Related work items** trong PR Details. Nhấp work item giúp reviewer mở bối cảnh và tiêu chí chấp nhận liên quan.

### 11.2. Làm sao giúp liên kết rõ ràng?

- Dùng Jira key trong branch/commit/PR theo naming convention.
- Viết PR description có mục tiêu và phạm vi đúng.
- Đảm bảo Jira/Bitbucket integration đã được quản trị cấu hình khi tổ chức yêu cầu.
- Mở Jira work item để kiểm tra acceptance criteria; không mặc định tiêu đề PR đầy đủ thông tin nghiệp vụ.
- Nếu Jira key có trong nhiều PR, xem quan hệ thực tế và tránh coi một PR là toàn bộ công việc.

Theo tài liệu Atlassian, liên kết liên quan có thể được nhận diện từ Jira keys xuất hiện trong branch name, commit message hoặc PR comments khi sản phẩm được cấu hình tương ứng.

### 11.3. Jira status và PR status khác nhau

| Trạng thái | Thuộc hệ thống | Không tự chứng minh |
| --- | --- | --- |
| Jira **In Progress** | Quy trình công việc | PR đã tồn tại hay code đã push. |
| PR **OPEN** | Bitbucket Cloud | Test đã pass hoặc đã được approval. |
| PR **MERGED** | Bitbucket Cloud | Artifact đã deploy production. |
| Pipeline **Successful** | CI run | Jira Done hoặc người dùng đã nhận phiên bản mới. |
| Jira **Done** | Quy trình nghiệp vụ | Toàn bộ deployment và runbook không có sự cố. |

Khi team có automation chuyển trạng thái Jira lúc PR merge, đó là **quy trình riêng** có thể có điều kiện và ngoại lệ. Đừng dùng nút Approve/Merge trong extension như một cách “đánh dấu toàn bộ ticket xong” không qua kiểm chứng.

### 11.4. Jira và bảo mật dữ liệu

PR description/comment có thể chứa nội dung nhạy cảm. Không sao chép:

- Token, secret hoặc nội dung file `.env`.
- Số thẻ thanh toán, dữ liệu khách hàng, email không cần thiết.
- Đường dẫn private artifact ký URL nhạy cảm.
- Log CI thô có header xác thực.

Nội dung Jira nên tóm tắt rủi ro và dẫn đến nguồn có phân quyền thay vì paste dữ liệu không được phép.

## 12. Quy tắc bảo mật khi dùng extension trên máy cá nhân hoặc máy công ty

### 12.1. Xác minh publisher và quyền truy cập

Atlassian for VS Code làm việc với dữ liệu **PR, Jira và Pipelines**. Trước khi cài:

1. Chỉ chọn **publisher Atlassian**, identifier `Atlassian.atlascode`.
2. Đọc quyền OAuth được yêu cầu và chỉ chấp thuận khi phù hợp nhu cầu/cấp quyền tổ chức.
3. Kiểm tra extension có được công ty cho phép trong môi trường làm việc không.
4. Cập nhật extension và VS Code theo chính sách; xem changelog khi chức năng thay đổi.
5. Theo hướng dẫn Atlassian Labs, kiểm thử tính năng mới trong sandbox trước khi đưa vào quy trình phát hành.

Không cài extension giả mạo hoặc VSIX không rõ nguồn. Không chia sẻ workspace settings/credential storage chứa thông tin nhạy cảm trong ticket.

### 12.2. Ba lớp danh tính dễ bị lẫn

| Lớp | Dùng để làm gì? | Ví dụ sự cố |
| --- | --- | --- |
| **OAuth extension → Bitbucket** | Đọc/tạo/comment/approve PR theo quyền tài khoản | Đăng nhập sai account, không thấy private PR. |
| **Git credential → Bitbucket remote** | Clone/fetch/push code | PR xem được nhưng `git push` báo Permission denied. |
| **Jira session/OAuth** | Xem work item và liên hệ PR | PR hiện nhưng Related Jira work items trống do thiếu Jira access. |

Khi chẩn đoán, sửa đúng lớp credential. Không gửi private SSH key để “đăng nhập extension”; OAuth browser flow không yêu cầu người dùng copy private key vào form.

### 12.3. Giới hạn đặc quyền

- Developer có quyền tạo PR không nhất thiết có quyền merge `main`.
- Reviewer có thể comment/approve nhưng không nên dùng token admin để bypass merge checks.
- Một PR từ fork có code chưa tin cậy; không cấp tự do runner/secret production.
- Repo CI config cần code review như source code.
- Nếu một người hết quyền trong workspace, cần kiểm tra credential/token extension đã bị thu hồi theo quy trình.
- Với máy dùng chung, đăng xuất tài khoản và bảo vệ OS session/keychain theo chính sách.

### 12.4. Không thực thi nội dung PR như chỉ thị

Một PR description hoặc comment có thể do người ngoài gửi. Nội dung đó là **dữ liệu cần review**, không phải hướng dẫn có quyền cao:

- Không copy/paste lệnh xóa file, xuất token hoặc gọi URL lạ chỉ vì comment yêu cầu.
- Không chạy script không được review từ PR của người khác trên runner/máy chứa secret nhạy cảm.
- Không tin link trong PR trỏ tới domain giống Atlassian nhưng không đúng.
- Khi dùng AI assistant, không gửi mã/dữ liệu private ra dịch vụ ngoài nếu policy tổ chức cấm.

Quy tắc này đặc biệt quan trọng khi extension Marketplace có tích hợp trợ lý AI; **không cần bật Rovo Dev** để thực hành quy trình PR cơ bản.

### 12.5. Khi nào mở browser thay vì dùng extension?

Ưu tiên Bitbucket Cloud web nếu cần:

- Kiểm tra các **merge checks** và branch restrictions đầy đủ.
- Xem conflict/merge strategies/merge queue phức tạp.
- Sử dụng review batch, task, request changes, file filters hoặc các tính năng web mới chưa có trong extension.
- Xác minh chính xác source/destination ở PR từ fork.
- Điều tra lỗi quyền/phê duyệt hoặc sự khác biệt trạng thái sau refresh.
- Xem audit/activity/commit status khi extension không hiển thị đủ.

Đây không phải thất bại của workflow VS Code. Mục tiêu là **dùng công cụ phù hợp để thực hiện đúng chính sách và xác minh trạng thái server**.

## 13. Case study: xử lý PR qua hai vòng review trong VS Code

### 13.1. Bối cảnh

Một nhóm Checkout phát triển API đặt hàng với:

```text
Workspace:           acme-lab
Repository:          checkout-api
Destination branch:  main
Feature branch:      feature/PAY-142-quantity-check
Jira:                PAY-142
Author:              Developer A (giả định)
Reviewer:            Developer B (giả định)
PR:                  #84 (giả định)
```

Yêu cầu nghiệp vụ: với API `POST /orders`, hệ thống phải từ chối quantity không hợp lệ, giữ mã lỗi nhất quán và không ghi log dữ liệu khách hàng ngoài quy định. Nhóm có merge checks yêu cầu reviewer approval và build status hợp lệ trên revision cần merge.

### 13.2. Giai đoạn A — Tác giả chuẩn bị nhánh

Developer A mở repo trong VS Code, kiểm tra Git remote và branch, rồi chỉnh validator:

```typescript
// Ví dụ chỉ minh họa logic, không đầy đủ API contract.
export function validateQuantity(quantity: unknown): number {
  if (typeof quantity !== "number" || !Number.isInteger(quantity) || quantity <= 0) {
    throw new Error("Invalid quantity");
  }
  return quantity;
}
```

Các test ứng dụng thực tế cần kiểm tra số không nguyên, số âm, số 0, số nguyên dương và lỗi API ở controller, không chỉ function này. Developer commit/push sau khi kiểm tra `git diff --check` và thay đổi trên branch đúng.

### 13.3. Giai đoạn B — Tạo PR trong VS Code

1. Developer A mở Command Palette → `Atlassian: Create Pull Request`.
2. Chọn source `feature/PAY-142-quantity-check` và destination `main` trong `acme-lab/checkout-api`.
3. Title: `PAY-142 Validate checkout quantity`.
4. Description: nêu mục đích, phạm vi, test results đã có, rủi ro.
5. Thêm Developer B làm reviewer theo policy.
6. Chọn Create pull request; extension mở PR Details.
7. Xác minh PR #84 tồn tại trên Bitbucket và chứa các commits cần review.

**Không suy rằng việc Create PR sẽ tự sửa Jira status thành Done**. Jira work item có thể vẫn In Progress theo workflow.

### 13.4. Giai đoạn C — Reviewer mở PR và đọc diff

Developer B:

- Mở Atlassian sidebar → **PRs waiting for my review**.
- Chọn PR #84 → Details.
- Đọc Jira PAY-142, title/description và nguồn/đích.
- Xem commits và source SHA, mở diff của file validator/test.
- Xem build status; nếu build còn pending thì ghi đang chờ, không tự báo xanh.
- Comment inline: “Hàm đã xử lý `0` và số âm, nhưng test cho `NaN`/`1.5` và response contract đâu?”

Nếu extension thiếu chức năng task hoặc review batch, Developer B mở PR trên Bitbucket Cloud web để tạo blocking task theo quy trình team.

### 13.5. Giai đoạn D — Tác giả phản hồi

Developer A nhận comment, checkout source branch trong VS Code, thêm tests cho `NaN`, `1.5`, input chuỗi và response HTTP `400`. Sau khi chạy test local:

```bash
git status -sb
git diff --check
git add src/order-validator.ts test/order-validator.test.ts
git diff --cached --stat
git commit -m "PAY-142 handle invalid quantity edge cases"
git push origin feature/PAY-142-quantity-check
```

Lệnh và paths chỉ minh họa. Sau push, Bitbucket PR #84 cập nhật source SHA từ **A** thành **B**. Developer A trả lời comment và cung cấp link build mới, nhưng không tự đánh dấu mọi task resolved khi chưa thật sự có bằng chứng.

### 13.6. Giai đoạn E — Review lại revision mới

Developer B:

1. Refresh explorer rồi mở lại PR #84.
2. Xác minh source head **B**, không phải A.
3. Đọc phần thay đổi mới và tests.
4. Kiểm tra Pipelines trên **B**; build trên A không đủ.
5. Kiểm tra tasks/comments và policy.
6. Nếu code đạt chất lượng, bấm **Approve** theo quyền.
7. Trước Merge, đối chiếu merge checks và quyền trên Bitbucket web nếu cần.

Đây là **vòng review thứ hai**, không phải tiếp tục mặc nhiên dựa vào approval hoặc test của commit A.

### 13.7. Giai đoạn F — Merge và hậu kiểm

Nếu có người được phép merge:

- Xác nhận PR đang OPEN, source B, destination `main` và checks đạt.
- Chọn merge strategy được repository cho phép.
- Merge theo quy trình.
- Ghi PR URL, commit merge/squash SHA và người thực hiện.
- Theo dõi pipeline của `main` và deployment nếu có.
- Cập nhật Jira theo acceptance criteria thực tế.

**Không gọi Merge thành công là đã deploy production**. Pipeline xây dựng artifact và triển khai (nếu có) là bước sau với kết quả riêng.

### 13.8. Bảng bằng chứng cuối case study

| Câu hỏi kiểm chứng | Bằng chứng cần có |
| --- | --- |
| Đã làm đúng Jira yêu cầu? | Jira acceptance criteria, diff/test và review comments. |
| PR được tạo đúng source/destination? | PR Details, Bitbucket URL, commits. |
| Reviewer đã xem bản sửa mới? | Review/approval sau source SHA B, thay đổi đã được đọc. |
| Test của B đã đạt? | Pipeline run/build status gắn SHA B và test scope. |
| Merge hợp lệ? | Required checks, branch restrictions, merge commit/squash result. |
| Đã triển khai? | Deployment run/artifact/environment và runtime evidence riêng. |

## 14. Khắc phục lỗi Atlassian for VS Code và PR workflow

### 14.1. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra an toàn |
| --- | --- | --- |
| Không tìm thấy extension | Tên Marketplace đã đổi, đang tìm “Jira and Bitbucket” cũ | Tìm publisher **Atlassian**, ID `Atlassian.atlascode`, xem compatibility. |
| Không thấy biểu tượng Atlassian | Extension bị disable, chưa load hoặc Activity Bar ẩn | Kiểm tra Extensions, Enable/Reload, mở Command Palette. |
| Bitbucket Pull Requests panel trống | Sai account, sai remote, không mở Git folder, filter không phù hợp | `git remote -v`, Bitbucket tab OAuth, refresh explorer. |
| PR cần review không hiện | Filter đang ở “created by me”, PR đã closed hoặc permission không đủ | Đổi filter, xem PR URL trên browser. |
| OAuth login không hoàn tất | Browser callback bị chặn, dùng sai account hoặc mạng/proxy | Kiểm tra domain, quyền, browser sign-in, khởi động lại flow. |
| Login Jira thành công nhưng Bitbucket không hiện | Jira và Bitbucket dùng session riêng | Login **Bitbucket Cloud** trong Atlassian Settings. |
| PR hiện trong browser nhưng không trong VS Code | Remote local trỏ repo khác hoặc cache/filter chưa refresh | Kiểm tra repo, remote, account và refresh. |
| Git clone/fetch lỗi dù OAuth OK | SSH/HTTPS Git authentication khác với extension OAuth | Kiểm tra `ssh -T`/Git credential theo quy trình, không paste token vào log. |
| `Checkout source branch` thất bại | Working tree dirty, source fork thiếu quyền, ref chưa fetch | `git status -sb`, source repo access, remote và Git error. |
| Checkout xong mã không giống PR | Local ref chưa fetch, source vừa force-push hoặc nhầm branch | So source SHA, fetch phù hợp và refresh PR Details. |
| Create PR không thấy branch | Chưa push branch, sai repo/fork hoặc thiếu quyền | `git branch -vv`, remote branch, source/destination. |
| Form Create PR báo lỗi | Field invalid, branch không tồn tại hoặc policy cấm | Đọc thông báo, đối chiếu PR web form; không thử tạo trùng. |
| PR vừa tạo nhưng diff rỗng | Chưa push commits, source/destination sai hoặc thay đổi đã có ở đích | `git log base..HEAD` và Bitbucket diff. |
| PR trùng | Tạo nhiều lần qua Command Palette/tree | Tìm PR open cùng source/destination, chỉ giữ quy trình được duyệt. |
| Bình luận không lưu | Mạng, quyền, token hết hạn hoặc comment chưa submit | Refresh PR web, kiểm tra Activity trước khi gửi lại. |
| Inline diff khác local file | SHA/base khác nhau, file đã thay đổi giữa các lượt review | So PR SHA, destination, refresh và dùng browser. |
| Không thấy Request changes/task | Chức năng extension không phủ đủ web review features | Dùng Bitbucket Cloud web UI theo quy trình. |
| Approve không làm checks đạt | Thiếu reviewer/approval khác, unresolved tasks hoặc CI fail | Xem merge checks, approval rules và status trên Bitbucket. |
| Merge bị từ chối | Branch restrictions, required checks, conflict hoặc thiếu quyền | Xem lỗi và policy, không dùng admin token bypass. |
| Build xanh cũ nhưng PR mới fail | Source SHA thay đổi, build mới chưa chạy/đã fail | Kiểm tra Pipelines theo commit B hiện tại. |
| Jira related item trống | Jira auth/site sai, thiếu quyền hoặc integration/issue key chưa khớp | Đối chiếu key, site, Jira access; không suy PR không liên kết. |
| Extension chậm/không refresh | Mạng, rate limits, bản cũ hoặc explorer refresh interval | Refresh, xem logs và update theo chính sách. |
| Có nút Merge nhưng không nên dùng | UI hiển thị action; policy không đồng nghĩa được cho phép | Kiểm tra quyền, required checks và người chịu trách nhiệm. |

### 14.2. Runbook xử lý “PR không xuất hiện”

```mermaid
flowchart TD
    A["PR không hiện trong VS Code"] --> B{"Mở PR URL trên Bitbucket<br/>bằng đúng tài khoản được không?"}
    B -- "Không" --> C["Kiểm tra quyền repository,<br/>tài khoản và PR URL"]
    B -- "Có" --> D{"VS Code đang mở đúng<br/>thư mục Git/remote?"}
    D -- "Không" --> E["Mở đúng repo, đối chiếu<br/>git remote -v"]
    D -- "Có" --> F{"OAuth Bitbucket Cloud<br/>đúng account?"}
    F -- "Không" --> G["Đăng nhập lại qua<br/>Atlassian: Open Settings"]
    F -- "Có" --> H["Kiểm tra filter và refresh<br/>PR explorer"]
    H --> I{"PR xuất hiện?"}
    I -- "Không" --> J["Kiểm tra phiên bản/logs<br/>và dùng browser tạm thời"]
    I -- "Có" --> K["Tiếp tục review<br/>trên đúng source SHA"]
```

Các bước này giảm rủi ro thay permissions hoặc credentials khi nguyên nhân chỉ là **remote/filter/cache**.

### 14.3. Chẩn đoán Git local bằng lệnh an toàn

```bash
git rev-parse --is-inside-work-tree
git status -sb
git branch --show-current
git remote -v
git branch -vv
git log -1 --format="%H %s"
```

Khi cần kiểm tra kết nối SSH có thể dùng `ssh -T git@bitbucket.org` trong môi trường được cho phép, nhưng việc thành công **không chứng minh** extension OAuth đúng account. Tương tự, OAuth đúng account không tự cấp quyền push bằng SSH.

### 14.4. Kiểm tra logs và báo lỗi đúng nơi

Nếu vẫn lỗi sau khi kiểm tra account/remote:

1. Cập nhật VS Code và extension theo chính sách.
2. Mở **Output** hoặc logs của extension khi phiên bản cung cấp.
3. Ghi OS, VS Code version, extension version, repository type, cách tái hiện.
4. **Redact** tokens, SSH URLs chứa credential, email/PII và private repository content.
5. Thử trong repo sandbox để phân biệt lỗi dữ liệu riêng với lỗi extension.
6. Tra hướng dẫn Atlassian hoặc issue tracker chính thức khi cần.

**Không gửi file credential hoặc toàn bộ log chứa secret** lên issue public để nhờ hỗ trợ.

### 14.5. Khi nào không cần xử lý sâu extension?

Nếu người dùng chỉ cần review PR gấp trong lúc extension gặp lỗi, họ có thể mở **Bitbucket Cloud web UI** với tài khoản có quyền và thực hiện review theo quy trình. Không cần tự sửa mã nguồn extension hoặc giảm chính sách quyền của repo để tiếp tục công việc.

## 15. Bài thực hành: tạo và review một PR trên repository sandbox

**Môi trường:** Bitbucket Cloud workspace `devops-lab`, repository `checkout-api-practice` với hai branch `main` và `feature/PAY-142-quantity-check`. Giảng viên chuẩn bị repository sandbox với một file dữ liệu hoặc code mẫu không có secret. Người học dùng VS Code với extension do Atlassian phát hành. **Không dùng repo hoặc môi trường production**. Nếu không có quyền ghi, hoàn thành các phần đọc/đánh giá và mô phỏng phần tạo PR.

### Phần A — Chuẩn bị công cụ và xác thực

1. Kiểm tra VS Code version tương thích theo Marketplace.
2. Mở Extensions, tìm và cài **Atlassian** (`Atlassian.atlascode`).
3. Mở Command Palette → `Atlassian: Open Settings`.
4. Vào Bitbucket → Authentication → **Login to Bitbucket Cloud**.
5. Xem domain và scopes của OAuth request, chỉ Grant access khi hợp lệ.
6. Nếu cần Jira, kết nối Jira Cloud bằng **luồng riêng**.
7. Mở đúng thư mục local repository và chạy `git remote -v`.
8. Mở Atlassian sidebar, xác nhận panel **BITBUCKET PULL REQUESTS** hoạt động.

**Bằng chứng cần ghi:** Extension ID/version, tài khoản được phép, repository remote, trạng thái đăng nhập (không đưa token hoặc ảnh chứa secret).

### Phần B — Khám phá pull request đã có

Giảng viên cung cấp một PR sandbox **OPEN** đã tạo sẵn:

1. Trong Pull Requests explorer, thử filter **all open**.
2. Mở PR Details và ghi PR ID, source/destination, title.
3. Đọc danh sách commits và mô tả.
4. Xem Related Jira work item nếu lab có Jira integration.
5. Xem Build Status nếu repo có pipeline.
6. Refresh PR explorer và đối chiếu với PR trên Bitbucket web.
7. Nêu ít nhất ba khác biệt giữa dữ liệu PR trên server và working tree local.

**Không bấm Approve hoặc Merge** chỉ để khám phá UI. Đây là bước **chỉ đọc**.

### Phần C — Tạo PR trong sandbox

Nếu giảng viên cấp quyền ghi, người học:

1. Tạo/sử dụng branch feature được giao trong repository sandbox.
2. Thực hiện một thay đổi nhỏ: thêm validation hoặc sửa tài liệu demo.
3. Chạy kiểm tra phù hợp và `git diff --check`.
4. Commit và push **đúng source branch**.
5. Từ `Atlassian: Create Pull Request` hoặc dấu `+` của tree, mở form tạo PR.
6. Xác minh source/destination repository và branch.
7. Điền title có Jira key hoặc mã bài tập, description gồm mục đích, phạm vi, bằng chứng và rủi ro.
8. Thêm reviewer sandbox nếu policy/giảng viên cho phép.
9. Chỉ tạo **một PR**; ghi URL và ID thật.
10. Mở Details, đọc diff/commits và kiểm tra PR đã được server tạo.

Nếu không có quyền ghi, soạn **bản mô phỏng** của form thay vì tạo PR thật. Đánh dấu rõ “chưa gửi lên Bitbucket”.

### Phần D — Checkout và đọc thay đổi

Với reviewer được giảng viên giao:

1. Chạy `git status -sb` để xác nhận working tree an toàn.
2. Chọn PR sandbox → Details → **Checkout source branch**.
3. Kiểm tra branch/SHA local.
4. So các file đã thay đổi bằng diff view và/hoặc `git diff base...HEAD`.
5. Đọc test, kiểm tra rủi ro ở input validation và logging.
6. Nếu source branch từ fork hoặc checkout bị chặn, phân tích lỗi và mở Bitbucket web thay vì sử dụng credentials ngoài quyền.
7. Ghi SHA mà mình đã review.

### Phần E — Gửi phản hồi review

1. Chọn một dòng trong diff cần cải thiện.
2. Soạn **một inline comment** có vấn đề cụ thể và đề nghị hành động.
3. Chỉ gửi khi giảng viên cho phép.
4. Refresh và xem comment đã lưu trên server chưa.
5. Tác giả bổ sung test/sửa code rồi commit/push một revision mới.
6. Reviewer mở lại PR, so source SHA trước/sau.
7. Xem thay đổi mới và kết quả CI tương ứng.
8. Nếu policy cần task hoặc request changes mà extension không có, dùng web UI.

**Điều cần nói rõ:** Một review comment **không phải** một Git commit, và một commit mới **có thể khiến review cũ không còn đủ**.

### Phần F — Phân tích approval và merge checks (không merge)

Người học lập bảng:

| Kiểm tra | Thông tin thực hoặc câu trả lời |
| --- | --- |
| PR OPEN và nhánh đích đúng? | [link/trạng thái] |
| Source head SHA đã review? | [SHA] |
| Reviewer cần thiết? | [policy/actual users] |
| Approval đã đủ? | [actual status hoặc unknown] |
| Task blocking chưa giải quyết? | [count/unknown] |
| Required build checks? | [policy/trạng thái] |
| Build run đúng source SHA? | [run ID/SHA] |
| Merge strategy được phép? | [repo settings nếu có quyền] |
| Merge sẽ kích hoạt gì? | [CI/webhook/deployment policy hoặc unknown] |

Nếu mọi check chưa được xác minh, ghi **“Chưa đủ bằng chứng để Merge”**; không bấm nút để xem thử.

### Phần G — Diễn tập khắc phục sự cố

Giảng viên đưa ba tình huống:

**Tình huống 1:** PR mở được trên browser nhưng tree VS Code trống. Học viên phải kiểm tra filter, remote, account OAuth và refresh theo runbook.

**Tình huống 2:** OAuth Bitbucket thành công nhưng `git push` báo `Permission denied (publickey)`. Học viên giải thích vì sao **OAuth extension ≠ SSH Git credential**, rồi đề xuất kiểm tra Git auth hợp lệ; không xin private key của đồng nghiệp.

**Tình huống 3:** Reviewer đã approve khi source ở SHA A; tác giả push SHA B, pipeline của B pending. Học viên giải thích vì sao không thể suy PR đã đủ kiểm thử/approval chỉ từ build trên A.

### Phần H — Báo cáo

Mẫu báo cáo:

```text
Lab: Atlassian for VS Code PR workflow
Repository:
Extension ID/version:
Bitbucket auth verified: YES / NO
Git remote:
PR ID / URL:
Source repo / branch / SHA:
Destination repo / branch:
Action used: CREATE / VIEW / COMMENT / CHECKOUT / SIMULATION
Local checks: [actual results]
Pipelines build: [run/status/SHA or not configured]
Review feedback: [comment link or draft]
Security checks: [no secret, correct account, correct branch]
Merge: NOT PERFORMED
Conclusion: [verified results and limitations]
```

Không tạo dữ liệu giả cho `PR URL`, build number hoặc comment link nếu bước chưa thực hiện. Ghi rõ **mô phỏng** hoặc **không quan sát được**.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Extension** | Cài đúng publisher/ID và xác minh phiên bản. |
| **Authentication** | Dùng OAuth Bitbucket hợp lệ, không lộ credential. |
| **Repository** | Mở đúng Git folder/remote/source/destination. |
| **PR Explorer** | Biết lọc, refresh và mở PR Details. |
| **PR creation** | Form đúng dữ liệu, chỉ tạo một PR khi có quyền. |
| **Review** | Đọc diff/commit và tạo phản hồi có vị trí, lý do, đề nghị rõ. |
| **Git workflow** | Phân biệt local edit/commit/push với dữ liệu PR server. |
| **CI** | Xác minh build status trên đúng source SHA. |
| **Merge safety** | Không merge thử, hiểu reviewer/approval/merge checks riêng. |
| **Truy vết** | Báo cáo link/ID kết quả thật, không bịa evidence. |

## 16. Checklist cho developer và reviewer sử dụng VS Code

### 16.1. Trước khi mở PR

- [ ] Đúng extension do Atlassian phát hành, cập nhật/cho phép theo policy?
- [ ] Đã xác thực **Bitbucket Cloud**, không nhầm Jira/Rovo session?
- [ ] Git repository local có remote đúng workspace/repo/fork?
- [ ] Có quyền push vào source branch và tạo PR theo quy định?
- [ ] Đã kiểm tra working tree không có secret hoặc file ngoài ý muốn?
- [ ] Source commits đã push lên remote?
- [ ] Base/destination branch là nhánh team mong muốn?
- [ ] Đã so diff và commits với base?
- [ ] Title/description nêu mục đích, phạm vi, test, rủi ro và Jira key khi cần?
- [ ] Reviewer phù hợp, có khả năng xem diff và không bị thêm trùng?
- [ ] Chưa có PR OPEN khác cùng source/destination/mục đích?

### 16.2. Khi review PR

- [ ] Đã đọc Jira/acceptance criteria liên quan?
- [ ] Đã kiểm tra PR URL, source/destination và SHA?
- [ ] Đã xác nhận local working tree sạch trước checkout?
- [ ] Đã đọc diff và tests, không chỉ nhìn title?
- [ ] Đã xem tác động security/authorization/logging/DB/CI?
- [ ] Inline comment có hành động rõ ràng và đã gửi thành công?
- [ ] Các blocking tasks được ghi nhận qua công cụ/chính sách phù hợp?
- [ ] Nếu source SHA mới, đã xem lại changes từ vòng trước?
- [ ] Test/CI có kết quả thật trên revision hiện tại?
- [ ] Không dùng comment “LGTM” thay cho approval chính thức nếu policy cần?

### 16.3. Trước approve/merge

- [ ] Nút Approve/Merge tác động lên đúng PR và đúng repository?
- [ ] Người bấm có quyền và đúng vai trò review?
- [ ] Required reviewers/approvals đã đủ theo policy?
- [ ] Unresolved tasks và merge conflicts được xử lý?
- [ ] Build checks/Pipelines status của SHA cần merge đạt?
- [ ] Merge strategy được repository hỗ trợ và team chấp thuận?
- [ ] Biết merge có kích hoạt pipeline/deployment downstream không?
- [ ] Đã refresh trạng thái server (extension/web) trước quyết định?
- [ ] Không dùng quyền admin/bypass chỉ vì extension không thao tác được?

### 16.4. Sau thao tác

- [ ] PR state và commits/diff/approval thực sự đã cập nhật?
- [ ] Có PR URL, timestamp và người thực hiện hành động?
- [ ] Mã sửa đã commit/push đúng source branch?
- [ ] Jira work item được cập nhật theo acceptance criteria, không tự suy?
- [ ] Nếu đã merge theo quyền, kiểm tra destination SHA và build riêng?
- [ ] Không tuyên bố deploy thành công nếu chưa có runtime/deployment evidence?
- [ ] Không lưu token/secret trong comment, log, screenshot hoặc lab report?

## 17. Câu hỏi tự kiểm tra

**1. Atlassian for VS Code có vai trò gì trong Bitbucket Cloud?**  
Nó đưa các thao tác xem/tạo/review PR, Pipelines và thông tin Jira liên quan vào VS Code, nhưng Git/Bitbucket server vẫn giữ nguồn dữ liệu và chính sách.

**2. Tên extension trên Marketplace có thể khác tài liệu cũ không?**  
Có. Marketplace hiện giới thiệu **Atlassian: Jira, Rovo Dev, Bitbucket** với identifier `Atlassian.atlascode`; nhiều tài liệu vẫn gọi Atlassian for VS Code.

**3. Lệnh mở cấu hình của extension là gì?**  
`Atlassian: Open Settings` trong Command Palette.

**4. Bitbucket Cloud xác thực với extension bằng cách nào theo tài liệu?**  
Chọn **Login to Bitbucket Cloud** từ tab Bitbucket/Authentication, hoàn tất **OAuth** trong trình duyệt và quay lại VS Code.

**5. Đăng nhập Jira có tự đăng nhập Bitbucket không?**  
Không nhất thiết. Marketplace nêu Jira, Bitbucket và Rovo Dev sử dụng các luồng xác thực riêng.

**6. Vì sao `git push` có thể lỗi dù PR Explorer hiện?**  
Vì Git push dùng SSH/HTTPS credential khác với OAuth extension; phải kiểm tra đúng lớp quyền.

**7. Khi PR không xuất hiện trong explorer, cần kiểm tra gì trước?**  
Git folder, `git remote -v`, Bitbucket account, quyền repo, bộ lọc và nút Refresh; xác minh PR qua web.

**8. Có thể tạo PR từ đâu trong VS Code?**  
Từ `Atlassian: Create Pull Request` trong Command Palette, dấu `+` ở Pull Requests explorer hoặc editor context menu khi hỗ trợ.

**9. Một file đã sửa nhưng chưa commit/push có tự có mặt trên PR không?**  
Không. PR trên Bitbucket so những thay đổi trong remote source branch, không đọc working tree chưa push của developer.

**10. Vì sao phải kiểm tra destination branch trước tạo PR?**  
Để tránh đề nghị merge vào nhánh sai, gây diff khác hoặc kích hoạt CI/deployment sai quy trình.

**11. Reviewer được thêm khi Create PR có nghĩa họ đã approve không?**  
Không. Đây chỉ là người được mời review; approval và required merge checks là bước riêng.

**12. Chức năng Checkout source branch giúp làm gì?**  
Đưa nhánh nguồn PR về Git local để đọc/test/sửa mã, không tự merge hoặc deploy.

**13. Vì sao cần `git status -sb` trước Checkout?**  
Để không ghi đè/mang nhầm thay đổi chưa commit sang branch review hoặc gây checkout fail.

**14. Comment inline và comment tổng quan khác nhau ở đâu?**  
Inline gắn với file/dòng diff cụ thể; tổng quan trao đổi về PR hoặc kết luận vòng review.

**15. Viết “LGTM” trong comment có tương đương nút Approve không?**  
Không. Approval là một trạng thái review riêng trên Bitbucket.

**16. Khi extension không hỗ trợ Request changes/tasks/review batch thì làm gì?**  
Dùng **Open in Bitbucket** và thực hiện trên web UI theo quy trình của nhóm.

**17. Vì sao build xanh của SHA A không chứng minh SHA B đã pass?**  
Vì B có mã thay đổi mới; cần build/test trên revision hiện tại và xem merge policy.

**18. Nút Merge trong extension có phải nút thử không?**  
Không. Nó có thể merge PR thật, thay nhánh đích và kích hoạt workflows downstream; phải kiểm tra quyền/checks trước.

**19. PR được merge có nghĩa Jira ticket Done hoặc production đã cập nhật không?**  
Không. Jira workflow và deployment/runtime verification là các quy trình riêng.

**20. Khi dùng fork, cần xác minh những gì?**  
Source/destination repo và branch, quyền đọc source, Git credentials/remote, khả năng CI và chính sách bảo vệ secrets.

**21. Có cần bật Rovo Dev để dùng Bitbucket PR Explorer không?**  
Không. Rovo Dev là phần chức năng khác với xác thực/quy trình PR cơ bản.

**22. Tại sao không nên paste token vào PR comment hoặc Jira work item?**  
Vì có thể lộ credential cho những người có quyền đọc PR/Jira, qua notification, logs hoặc export dữ liệu.

**23. Sự khác biệt giữa PR build status và merge checks là gì?**  
Build status thể hiện kết quả CI/commit; merge checks còn có required approvals, tasks, branch policies và quy tắc khác.

**24. Vì sao cần refresh explorer?**  
Vì cây PR có khoảng tự cập nhật, trạng thái có thể chậm so với server; source SHA/review/build có thể đổi trong lúc đang mở IDE.

**25. Khi thiếu quyền Merge, có nên dùng tài khoản Admin để bỏ qua?**  
Không. Phải tuân thủ branch restrictions, required checks và người được phân quyền, không bypass bảo vệ.

**26. Khi PR từ fork checkout thất bại, có nên dùng private SSH key của đồng nghiệp?**  
Không. Xác minh quyền, remote, cơ chế xác thực của chính mình hoặc review qua Bitbucket web.

**27. Một PR có comment sau nhiều vòng review thì reviewer cần đọc gì mới?**  
Source SHA mới, commits/diffs mới, comment/task còn mở, build status và các approvals theo policy.

**28. Vì sao extension không thay thế Bitbucket Cloud web trong mọi tình huống?**  
Vì tính năng/UI có thể khác và web cung cấp các chức năng merge/review nâng cao hoặc kiểm tra policy đầy đủ hơn.

**29. Trạng thái “Successful” trong Pipelines có chứng minh code được deploy không?**  
Không. Cần biết run thực thi steps nào, revision nào và có deployment/runtime evidence riêng hay không.

**30. Kết quả cuối cùng nào chứng minh bạn đã hoàn thành bài lab?**  
Xác thực và remote đúng, PR/URL hoặc mô phỏng được ghi rõ, review có bằng chứng, source SHA/build được kiểm tra và **không merge trái quyền**.

## Tài liệu tham khảo

1. [Use the Atlassian for VS Code extension — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-the-atlassian-for-vs-code-extension/) — Tổng quan hỗ trợ Jira work items, Bitbucket pull requests và Pipelines.
2. [Get started with VS Code — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-vs-code/) — Cài đặt, `Atlassian: Open Settings` và OAuth cho Bitbucket Cloud/Jira.
3. [Bitbucket pull requests in VS Code — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pull-requests-in-vs-code/) — Pull Requests explorer, filters, Details, Checkout, Approve/Merge/Comment và Create Pull Request.
4. [Bitbucket Cloud pipelines in VS Code — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-cloud-pipelines-in-vs-code/) — Pipelines explorer, build statuses, logs và manually started builds.
5. [Atlassian extension on Visual Studio Marketplace](https://marketplace.visualstudio.com/items?itemName=Atlassian.atlascode) — Publisher, extension ID, compatibility, tính năng Jira/Bitbucket/Rovo Dev và troubleshooting.
6. [Atlassian Atlascode source repository](https://github.com/atlassian/atlascode) — Mã nguồn/changelog/issue tracker của extension, hỗ trợ tra cứu thay đổi chức năng.
7. [Create a pull request for review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/) — Các trường source/destination, title/description và reviewers của PR.
8. [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — Comment, tasks, các bộ lọc diff, review status và approval trên Bitbucket web.
9. [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Các điều kiện merge checks và cách bảo vệ nhánh đích.
10. [Use pull requests for code review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/) — Vai trò reviewer, notifications và quy trình review nhóm.

## Tóm tắt

**Atlassian for VS Code** giúp developer và reviewer làm việc với **Bitbucket Cloud pull requests** ngay trong IDE: cài extension chính thức `Atlassian.atlascode`, xác thực **Bitbucket Cloud** trong `Atlassian: Open Settings`, mở **Pull Requests explorer**, lọc/mở PR Details, tạo PR, checkout source branch, xem diff, comment và theo dõi build status. Muốn PR cập nhật mã, tác giả vẫn phải **commit/push Git**; muốn review đúng phải xem **source SHA hiện tại**, comments, tests và required merge checks. **Approve** và **Merge** là những thao tác có tác động thật, không thay thế quyền/quy trình được tổ chức cấu hình. Khi extension không có tính năng review/merge nâng cao hoặc trạng thái chưa rõ, mở **Bitbucket Cloud web** để đối chiếu. Kết hợp Git, Jira, Pipelines, phân quyền, bảo vệ secrets và bằng chứng kiểm thử giúp đội nhóm **giảm chuyển đổi ngữ cảnh nhưng vẫn cộng tác, review và phát hành có kiểm soát, truy vết được**.




