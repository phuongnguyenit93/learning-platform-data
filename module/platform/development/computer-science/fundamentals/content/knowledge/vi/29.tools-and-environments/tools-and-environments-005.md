# Git: kho mã, vùng chuẩn bị, commit và lịch sử

Khi viết phần mềm, lập trình viên thường sửa nhiều tệp trong nhiều ngày, thử những cách triển khai khác nhau và cộng tác với người khác. Nếu chỉ lưu các tệp có tên như `main-final.py`, `main-final-v2.py`, ta khó biết ai đã sửa gì, tại sao sửa và phiên bản nào đang chạy ổn định. **Git** giải quyết phần quan trọng của vấn đề này bằng cách quản lý các **phiên bản nội dung** và lịch sử thay đổi của một dự án.

Bài học thuộc chương **Công cụ và môi trường** trong chương trình **COMPUTER_SCIENCE_FUNDAMENTALS**, nơi các khái niệm nền tảng khoa học máy tính được nối với công việc phát triển phần mềm. Hiểu Git giúp người học thấy rõ cách biểu diễn trạng thái bằng snapshot, cách các đối tượng được định danh bằng hàm băm, cách các commit tạo thành đồ thị có hướng và cách công cụ theo dõi những thay đổi trong hệ thống tệp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích repository, working tree, staging area (index), commit và history.
2. Mô tả đường đi của một thay đổi từ tệp đang chỉnh sửa đến commit đã lưu.
3. Dùng `git status`, `git diff`, `git add`, `git commit`, `git log` và `git show` để quan sát, chọn và lưu thay đổi.
4. Phân biệt tệp chưa được theo dõi, tệp đã theo dõi, thay đổi đã staging và thay đổi chưa staging.
5. Giải thích commit ID, quan hệ cha–con giữa commit, nhánh và con trỏ `HEAD`.
6. Phục hồi những thay đổi theo mục đích: bỏ staging, bỏ thay đổi cục bộ, hoàn tác một commit hoặc xem lại phiên bản cũ.
7. Nhận biết các rủi ro như commit nhầm bí mật, chỉnh sửa lịch sử đã chia sẻ hoặc hiểu sai tác dụng của `.gitignore`.

## 2. Git quản lý cái gì?

**Git** là hệ thống quản lý phiên bản phân tán (distributed version control system). Mỗi bản sao đầy đủ của kho Git thường chứa lịch sử commit cần thiết để xem lại và làm việc cục bộ, kể cả khi không kết nối mạng. Git có thể được dùng trên máy cá nhân, máy chủ và cùng các dịch vụ lưu trữ Git từ xa.

Các khái niệm cần tách biệt:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Repository (kho Git)** | Nơi Git lưu các đối tượng, tham chiếu và thông tin quản lý lịch sử | Thông thường nằm trong thư mục ẩn `.git/` của dự án |
| **Working tree (thư mục làm việc)** | Các tệp dự án mà lập trình viên mở, sửa và chạy | `src/main.py`, `README.md` trên ổ đĩa |
| **Index / staging area (vùng chuẩn bị)** | Bản ghi tạm về **nội dung sẽ được đưa vào commit tiếp theo** | Chọn một số tệp hoặc một phần thay đổi để commit |
| **Commit** | Một đối tượng lưu snapshot của dự án được chọn cùng metadata và liên kết tới commit cha | `Add input validation` |
| **History (lịch sử)** | Các commit liên kết với nhau theo quan hệ cha–con | Xem bằng `git log` |
| **Branch (nhánh)** | Một tham chiếu có thể di chuyển đến commit mới nhất của một dòng phát triển | `main`, `feature/login` |
| **HEAD** | Tham chiếu biểu thị commit/nhánh đang được checkout | Thường trỏ tới nhánh hiện hành |
| **Remote** | Tên cấu hình cho kho Git nằm ở nơi khác, thường qua mạng | `origin` trỏ đến một URL Git |

**Kho mã không giống nền tảng lưu trữ Git.** Git là công cụ và định dạng lịch sử; GitHub, GitLab hoặc máy chủ Git nội bộ là các lựa chọn cung cấp nơi lưu trữ từ xa và có thể kèm giao diện review, quyền truy cập, CI/CD.

Đối với kho thông thường (non-bare repository), thư mục `.git/` chứa cơ sở dữ liệu đối tượng, tham chiếu và cấu hình cục bộ. Không nên tự chỉnh sửa các tệp bên trong `.git/` khi chưa hiểu định dạng. Một kho **bare** được dùng chủ yếu để trao đổi lịch sử, không có working tree như kho phát triển thông thường.

## 3. Ba trạng thái cần nhớ: working tree → index → commit

Một nhầm lẫn phổ biến là nghĩ `git commit` luôn lưu mọi thứ vừa sửa. Thực tế, Git sử dụng vùng **staging** để quyết định nội dung của commit sắp tạo.

~~~mermaid
flowchart LR
    A["Working tree<br/>Tệp đang chỉnh sửa"] -->|"git add"| B["Index / staging area<br/>Nội dung được chọn"]
    B -->|"git commit"| C["Local repository<br/>Commit + lịch sử"]
    C -. "git switch / git restore<br/>(tùy lệnh và trạng thái)" .-> A
~~~

- **Working tree:** nơi bạn sửa code, chạy chương trình, đọc tài liệu. Những thay đổi ở đây chưa mặc nhiên được đưa vào commit.
- **Staging area:** nơi bạn chọn chính xác snapshot nào sẽ trở thành commit tiếp theo. Staging có thể được cập nhật nhiều lần trước khi commit.
- **Repository:** nơi các commit được lưu bền vững theo cơ chế đối tượng của Git; sau khi commit, nhánh hiện hành thường tiến lên commit mới.

### 3.1. Minh họa cùng một tệp

Giả sử `README.md` đã được theo dõi trong commit hiện tại:

1. Bạn thêm câu A vào `README.md` trong trình soạn thảo. Lúc này A nằm trong working tree, chưa staging.
2. Chạy `git add README.md`. Git đưa phiên bản hiện tại của tệp, có câu A, vào index.
3. Bạn lại thêm câu B nhưng **không chạy `git add` lần nữa**.
4. Chạy `git commit -m "Update introduction"`.

Commit mới chứa **câu A**, còn **câu B vẫn là thay đổi chưa staging** trong working tree. Đây là lý do nên kiểm tra `git diff --staged` ngay trước khi commit: index là một **bản ghi nội dung**, không đơn giản là dấu chọn «tệp này sẽ luôn được commit theo phiên bản mới nhất».

### 3.2. So sánh ba trạng thái

| Lệnh | So sánh nội dung nào? | Khi nào dùng? |
|---|---|---|
| `git diff` | Working tree so với index, mặc định với thay đổi tệp đã theo dõi | Xem phần đã sửa nhưng chưa staging |
| `git diff --staged` | Index so với commit tại `HEAD` | Review chính xác phần sẽ đi vào commit |
| `git diff HEAD` | Working tree so với `HEAD` với tệp được Git theo dõi | Xem tổng thay đổi hiện có kể từ commit hiện tại |
| `git status` | Tổng quan trạng thái giữa working tree, index và `HEAD` | Biết tệp nào đã staging, chưa staging hoặc chưa được theo dõi |

**Lưu ý:** `git diff` theo mặc định không hiển thị nội dung tệp **untracked**. Phải staging tệp mới hoặc mở tệp trực tiếp để xem nội dung. Cụm `--cached` là một bí danh phổ biến của `--staged` trong lệnh `git diff`.

## 4. Tạo và nhận diện một kho Git

Bạn có thể thực hành trong một thư mục trống và nhập các lệnh sau ở terminal:

~~~bash
mkdir git-lab
cd git-lab
git init -b main
git status
~~~

`git init -b main` tạo một repository mới và đặt tên nhánh khởi đầu là `main` (hỗ trợ ở các phiên bản Git hiện đại). Ngay sau khi khởi tạo, kho **chưa có commit đầu tiên**; nhánh `main` đã được chọn làm tên nhánh ban đầu nhưng chưa trỏ tới một commit thực sự. Tên nhánh mặc định có thể khác nhau giữa các môi trường.

Git gắn tên và email của tác giả/committer vào metadata commit. Khi cần cấu hình danh tính cho riêng kho thực hành, có thể dùng:

~~~bash
git config user.name "Example Developer"
git config user.email "dev@example.invalid"
git config --local --list
~~~

Ví dụ dùng địa chỉ `.invalid` để minh họa; khi làm việc thật, hãy dùng danh tính theo quy định dự án. Cấu hình `--local` nằm trong kho hiện tại; cấu hình `--global` áp dụng cho các kho của người dùng nếu không bị ghi đè bởi cấu hình cụ thể hơn.

Nếu đã có dự án và muốn Git quản lý, thực hiện `git init` trong thư mục đó. Nếu muốn lấy một repository có sẵn từ một nơi khác, dùng `git clone <url>`; clone thường tải lịch sử và tạo working tree cho nhánh được chọn.

## 5. Thực hành: từ tệp mới tới commit đầu tiên

Mở thư mục `git-lab` trong trình soạn thảo, tạo tệp `README.md` với nội dung:

~~~markdown
# Git Lab

Kho thực hành quản lý phiên bản bằng Git.
~~~

Trở lại terminal:

~~~bash
git status
git status --short
~~~

Git sẽ cho biết `README.md` là **untracked** vì tệp tồn tại trên đĩa nhưng chưa được Git đưa vào quản lý. Trong dạng rút gọn, tệp có thể xuất hiện dưới dạng:

~~~text
?? README.md
~~~

Chọn tệp cho commit đầu tiên:

~~~bash
git add README.md
git status
git diff --staged
~~~

Trong `git status`, tệp mới nằm trong mục **Changes to be committed**; trong `git diff --staged`, bạn sẽ nhìn thấy toàn bộ dòng mới được đưa vào. Sau khi xác nhận:

~~~bash
git commit -m "docs: add project introduction"
git status
git log --oneline
~~~

Git tạo commit đầu tiên. Nếu không còn thay đổi khác, trạng thái sẽ báo working tree sạch (clean). `git log --oneline` hiển thị commit ID rút gọn cùng thông điệp commit.

### 5.1. Một vòng chỉnh sửa thông thường

Giả sử bạn thêm đoạn giới thiệu mới vào `README.md` và tạo thêm tệp `notes.md`.

~~~bash
git status --short
git diff
git add README.md notes.md
git diff --staged
git commit -m "docs: expand introduction and add notes"
git log --oneline -n 3
~~~

Quy trình cơ bản: **sửa → xem trạng thái → xem khác biệt → staging → review staging → commit → kiểm tra lịch sử**.

Tùy nhiệm vụ, bạn không cần staging tất cả tệp. Ví dụ một thay đổi tính năng và một chỉnh sửa tài liệu độc lập có thể thành hai commit để lịch sử dễ xem và dễ hoàn tác.

## 6. Trạng thái tệp: untracked, modified, staged, committed

Git phân biệt **tệp đã được theo dõi (tracked)** và **tệp chưa được theo dõi (untracked)**.

- **Untracked:** tệp hiện có trong working tree nhưng chưa nằm trong index hoặc lịch sử được theo dõi; Git không tự đưa vào commit.
- **Tracked, unmodified:** phiên bản trong working tree và index khớp với trạng thái Git đang theo dõi, không có chỉnh sửa cần ghi.
- **Tracked, modified, unstaged:** nội dung trên đĩa đã thay đổi, nhưng index chưa được cập nhật tương ứng.
- **Staged:** index khác snapshot tại `HEAD`; thay đổi đã sẵn sàng vào commit kế tiếp.
- **Committed:** snapshot đã được lưu dưới dạng commit và có thể tra cứu trong lịch sử.

`git status --short` thường có hai cột mã trạng thái: cột đầu mô tả **index so với HEAD**, cột thứ hai mô tả **working tree so với index**.

| Hiển thị thường gặp | Ý nghĩa |
|---|---|
| `?? file.txt` | Tệp chưa được theo dõi |
| ` M file.txt` | Tệp tracked có chỉnh sửa **chưa staging** |
| `M  file.txt` | Thay đổi nội dung đã staging |
| `MM file.txt` | Đã staging một phiên bản, sau đó lại sửa working tree |
| `A  file.txt` | Tệp mới đã staging |
| ` D file.txt` | Tệp tracked bị xóa trong working tree, chưa staging việc xóa |
| `D  file.txt` | Việc xóa tệp đã staging |

Các mã như `R` (rename), `C` (copy, khi có phát hiện phù hợp) và `U` (xung đột/chưa hợp nhất) cũng có thể xuất hiện. Cần đọc đúng khoảng trắng ở **hai cột** vì ` M` khác `M `.

### 6.1. `git add` thật sự làm gì?

`git add` cập nhật index dựa trên đường dẫn và nội dung tại **thời điểm chạy lệnh**. Một số biến thể thông dụng:

~~~bash
git add README.md      # Staging tệp chỉ định
git add src/           # Staging thay đổi trong thư mục src
git add -p             # Duyệt từng đoạn thay đổi (hunk)
git add -A             # Staging tất cả thay đổi trong phạm vi kho hiện tại
~~~

`git add -p` hữu ích khi một tệp chứa cả sửa lỗi lẫn thay đổi định dạng: bạn có thể tách thành các commit có ý nghĩa. Tuy nhiên, staging từng hunk vẫn phải bảo đảm mỗi commit là một trạng thái có thể hiểu và nếu dự án có kiểm thử thì đủ nhất quán để kiểm thử.

**Cẩn trọng với `git add -A`:** lệnh này có thể staging cả tệp mới, tệp xóa và dữ liệu bạn chưa định chia sẻ. Kiểm tra `git status` và `git diff --staged` trước khi commit.

### 6.2. `.gitignore` không xóa dấu vết tệp đã tracked

Một tệp `.gitignore` có thể chứa:

~~~gitignore
# Tệp sinh trong lúc chạy/chạy build
build/
*.log
.env
~~~

Các mẫu này giúp Git **bỏ qua những tệp phù hợp chưa được theo dõi**, để chúng không liên tục xuất hiện trong `git status`. Việc thêm một tệp đã tracked vào `.gitignore` **không** tự ngừng theo dõi tệp đó. Muốn ngừng tracking nhưng vẫn giữ bản trên đĩa, có thể dùng `git rm --cached <path>` và commit thay đổi; thao tác này không xóa tệp khỏi các commit cũ.

`.gitignore` không phải cơ chế bảo mật. Nếu token, mật khẩu hoặc khóa đã được commit, việc bỏ qua ở lần sau **không loại bỏ bí mật khỏi lịch sử**. Phải thu hồi/thay đổi thông tin bí mật bị lộ và xử lý lịch sử theo quy trình dự án.

## 7. Commit: snapshot, metadata và định danh

Mỗi commit ghi nhận **một snapshot của cây tệp được Git theo dõi**, cùng thông tin như:

- Tham chiếu đến đối tượng cây (tree) đại diện cấu trúc thư mục/tệp.
- Một hoặc nhiều **commit cha (parent)**, ngoại trừ commit đầu tiên không có cha.
- Tác giả (author), người tạo commit (committer), thời gian và thông điệp.

Git có các loại đối tượng cơ bản:

| Đối tượng | Lưu gì? | Quan hệ |
|---|---|---|
| **Blob** | Nội dung tệp | Được tree tham chiếu |
| **Tree** | Tên, mode và tham chiếu đến blob/tree con | Biểu diễn cấu trúc thư mục |
| **Commit** | Tham chiếu tree, parent(s) và metadata | Tạo lịch sử |
| **Tag object (annotated tag)** | Metadata và tham chiếu đối tượng được gắn nhãn | Đánh dấu phiên bản/phát hành |

Một commit ID được tạo từ hàm băm mật mã áp dụng lên **nội dung đối tượng đã mã hóa theo định dạng Git**, vì vậy thay đổi snapshot, parent hoặc metadata có thể làm commit ID thay đổi. Trên kho Git, định dạng ID có thể là SHA-1 hoặc SHA-256 tùy cấu hình/định dạng repository. Git thường hiển thị một tiền tố ID cho dễ đọc; tiền tố phải đủ dài để phân biệt các đối tượng trong kho.

**Commit không phải một tập tin bản vá đơn lẻ.** Git lưu các đối tượng biểu diễn nội dung và cây tệp; giao diện `git show` thường hiển thị khác biệt giữa commit và cha của nó, khiến người dùng dễ nhầm rằng diff chính là nội dung duy nhất của commit.

Hai commit có cùng nội dung các tệp nhưng khác commit cha, tên tác giả, thời gian hoặc thông điệp vẫn có thể mang ID khác nhau. Vì vậy, thao tác viết lại lịch sử sẽ tạo các commit ID mới, ngay cả khi mã nguồn cuối cùng không thay đổi.

## 8. Lịch sử commit là đồ thị, không chỉ là danh sách

Các commit liên kết với cha tạo thành một **đồ thị có hướng không chu trình (DAG)**. Thời gian tạo commit giúp quan sát quá trình làm việc, nhưng cấu trúc parent mới xác định quan hệ tổ tiên.

~~~text
A ---- B ---- C        main
        \
         D ---- E      feature/search
~~~

Trong sơ đồ:

- `A` là tổ tiên của `B`; `B` là tổ tiên của cả `C` và `D`.
- `main` và `feature/search` là hai **con trỏ nhánh** đến `C` và `E`.
- Khi tạo commit mới trên `feature/search`, nhánh đó di chuyển đến commit mới; `main` giữ nguyên.
- Khi merge bằng commit hợp nhất, commit mới có thể có **hai hoặc nhiều parent**. Khi fast-forward merge, Git có thể chỉ di chuyển con trỏ nhánh mà không cần tạo merge commit.

Tên nhánh không phải bản sao độc lập của toàn bộ thư mục trong cơ sở dữ liệu Git. Về mặt khái niệm, nó là tham chiếu đến một commit; Git tìm trạng thái tệp theo lịch sử và tree của commit tương ứng.

### 8.1. HEAD là vị trí làm việc hiện tại

Trong cách dùng thông thường, `HEAD` là tham chiếu tượng trưng đến nhánh hiện tại:

~~~text
HEAD → refs/heads/main → commit C
~~~

Khi `git commit` trên `main`, Git tạo commit mới có `C` là parent và di chuyển `main` tới commit mới. `HEAD` vẫn trỏ theo `main`.

Cũng có chế độ **detached HEAD**, khi `HEAD` trỏ trực tiếp tới một commit cụ thể, chẳng hạn khi checkout một commit cũ. Bạn có thể đọc và thử nghiệm trong chế độ này; nếu tạo commit mới rồi chuyển đi mà không tạo nhánh giữ lại, commit đó có thể không còn được tham chiếu bởi nhánh thông thường.

### 8.2. Các lệnh quan sát lịch sử

~~~bash
git log --oneline
git log --oneline --graph --decorate --all
git show HEAD
git show HEAD:README.md
git diff HEAD~1 HEAD
git blame README.md
~~~

Giải thích:

- `git log --oneline`: xem lịch sử ngắn gọn từ `HEAD`.
- `git log --graph --decorate --all`: vẽ nhánh và nhãn tham chiếu trong terminal.
- `git show HEAD`: xem metadata và thay đổi hiển thị cho commit hiện hành.
- `git show HEAD:README.md`: xem **nội dung tệp** tại commit `HEAD`, không sửa working tree.
- `git diff HEAD~1 HEAD`: so sánh commit hiện tại với parent đầu tiên của nó (chỉ chạy được khi có parent).
- `git blame README.md`: xem commit được quy cho từng dòng tại phiên bản đang xét; đây là gợi ý để điều tra lịch sử, không phải bằng chứng xác định ai chịu trách nhiệm cho lỗi.

Các ký hiệu thường gặp: `HEAD^` là parent thứ nhất, `HEAD~2` là đi ngược theo parent thứ nhất hai bước. Đối với merge commit có nhiều cha, có thể chọn `HEAD^2` để chỉ parent thứ hai.

## 9. Commit có chất lượng giúp lịch sử hữu ích

Một commit tốt nên mô tả một thay đổi có mục đích rõ ràng, ví dụ:

~~~text
fix: reject empty usernames
docs: explain local setup
refactor: extract parsing function
test: cover timeout behavior
~~~

Thông điệp có thể theo quy ước nhóm phát triển; Git không bắt buộc cú pháp trên. Điều quan trọng là phần mô tả cho người đọc biết **điều gì đã thay đổi và vì sao**.

Trước khi commit, một nhịp làm việc có ích là:

~~~bash
git status
git diff
git add -p
git diff --staged
git commit -m "fix: reject empty usernames"
git status
~~~

Nếu thay đổi quá lớn và bao gồm nhiều mục đích độc lập, cân nhắc tách commit. Một lịch sử có các commit nhỏ, dễ hiểu giúp review, tìm lỗi và hoàn tác chọn lọc thuận tiện hơn.

**Phân biệt các lựa chọn tương tự:**

- `git commit -a -m "message"` tự staging **các tệp tracked bị sửa hoặc xóa**, nhưng không tự thêm tệp untracked.
- `git commit --amend` thay commit cuối bằng một commit mới (với ID có thể khác); phù hợp khi sửa commit cục bộ chưa chia sẻ, cần cân nhắc nếu đã push.
- Commit tạo ra **lịch sử cục bộ**; chưa đồng nghĩa với việc thay đổi đã được đẩy lên server, được review hoặc được triển khai.

## 10. Phục hồi thay đổi: chọn đúng thao tác

Git có nhiều lệnh trông giống «quay lại», nhưng ảnh hưởng đến các tầng dữ liệu khác nhau. Luôn xem `git status` và xác định bạn muốn thay đổi **working tree, index hay lịch sử commit**.

| Mục tiêu | Lệnh ví dụ | Tác động chính |
|---|---|---|
| Bỏ staging nhưng giữ nội dung đang sửa | `git restore --staged README.md` | Cập nhật index theo `HEAD`, working tree vẫn giữ sửa đổi |
| Bỏ sửa đổi chưa staging của một tệp tracked | `git restore README.md` | Working tree được thay bằng phiên bản trong index; **mất** sửa đổi chưa staging của tệp đó |
| Xem phiên bản đã commit mà không đổi tệp hiện tại | `git show HEAD~1:README.md` | Chỉ đọc |
| Tạo commit mới hoàn tác tác động của commit cũ | `git revert <commit-id>` | Giữ dấu vết commit cũ và thêm commit hoàn tác |
| Chuyển con trỏ nhánh về commit trước (tình huống cục bộ) | `git reset --soft HEAD~1` | Di chuyển nhánh/HEAD, giữ index và working tree |
| Bỏ commit cuối, đưa thay đổi về trạng thái chưa staging | `git reset HEAD~1` | Mặc định `--mixed`: cập nhật HEAD và index, giữ working tree |
| Đưa HEAD, index và working tree về một commit | `git reset --hard <commit-id>` | Có thể làm mất thay đổi cục bộ và bỏ tham chiếu đến commit phía sau |

Đối với người mới, **ưu tiên `git restore --staged`** khi chỉ muốn gỡ tệp khỏi staging và **ưu tiên `git revert`** để hoàn tác commit đã chia sẻ. `git reset` có thể viết lại nhánh cục bộ; đẩy lịch sử viết lại lên remote có khả năng ảnh hưởng người khác. `git reset --hard` là thao tác có nguy cơ mất dữ liệu, chỉ dùng khi đã hiểu và chắc chắn về phần cần bỏ.

### 10.1. Ví dụ bỏ staging

Bạn staging nhầm `notes.md` trong một commit chỉ dành cho README:

~~~bash
git add README.md notes.md
git restore --staged notes.md
git status
git diff --staged
~~~

`notes.md` vẫn tồn tại trong working tree. Nếu trước đó tệp đã tracked, phần sửa đổi thường trở lại danh sách chưa staging; nếu là tệp mới, nó thường trở lại untracked.

### 10.2. Ví dụ hoàn tác commit đã chia sẻ

Giả sử commit `abc1234` đưa vào một thay đổi gây lỗi:

~~~bash
git revert abc1234
git log --oneline -n 4
~~~

Git cố tạo một commit mới đảo ngược tác động của commit được chọn. Có thể phát sinh xung đột nếu code đã thay đổi thêm; khi đó phải giải quyết xung đột và tiếp tục theo hướng dẫn của Git. Khác với reset, revert giữ lại lịch sử đã chia sẻ để đồng đội có thể hiểu được quá trình sửa.

### 10.3. Reflog khác log

`git log` xem các commit có thể đi tới từ tham chiếu bạn chọn; `git reflog` hiển thị **lịch sử dịch chuyển tham chiếu cục bộ** (như `HEAD`) còn được Git ghi lại. Reflog đôi khi giúp tìm commit sau reset hoặc chuyển nhánh nhầm:

~~~bash
git reflog
~~~

Reflog **không phải bản sao lưu vĩnh viễn hoặc được chia sẻ mặc định**: các mục có thể hết hạn và đối tượng không còn được tham chiếu có thể bị dọn dẹp. Do đó không nên chủ ý sử dụng lệnh có khả năng mất dữ liệu với giả định luôn khôi phục được.

## 11. Git phân tán và lịch sử từ xa

Phần lớn thao tác `git add`, `git commit`, `git log` và tạo nhánh là **cục bộ**. Khi làm việc nhóm, kho từ xa cho phép trao đổi commit:

~~~bash
git remote -v
git fetch origin
git log --oneline --graph --all --decorate
git push origin main
~~~

- `git remote -v` hiển thị những remote đã cấu hình; ở kho vừa `git init` thường chưa có remote.
- `git fetch origin` lấy các đối tượng/tham chiếu cần thiết từ remote, cập nhật các tham chiếu theo dõi từ xa như `origin/main` theo refspec cấu hình, **không tự hợp nhất vào nhánh làm việc**.
- `git push origin main` cố cập nhật nhánh `main` trên remote từ nhánh cục bộ. Có thể bị từ chối nếu không đủ quyền, có quy tắc bảo vệ nhánh hoặc lịch sử trên remote đã tiến lên.

`git pull` thường kết hợp `fetch` với bước tích hợp (merge hoặc rebase, tùy cấu hình/lựa chọn), nên có thể thay đổi nhánh làm việc và phát sinh xung đột. Người mới nên học cách quan sát những commit đã fetch trước khi tích hợp.

**Lịch sử Git không đồng nghĩa với bản sao lưu đầy đủ.** Git chủ yếu theo dõi các tệp đã được commit; tệp untracked, dữ liệu trong cơ sở dữ liệu, thông tin cấu hình chưa commit và các tệp ngoài repository không mặc nhiên được bảo vệ. Cần có chiến lược backup riêng cho dữ liệu quan trọng.

## 12. Bài tập có lời giải

### Bài 1 — Xác định nội dung commit

Tại `HEAD`, tệp `hello.py` có một dòng `print("A")`. Bạn sửa thành `print("B")`, chạy `git add hello.py`, rồi sửa tiếp thành `print("C")` và chạy `git commit -m "Update greeting"`.

**Hỏi:** Commit mới chứa B hay C? `git status --short` có thể hiện gì sau commit?

**Đáp án:** Commit chứa **B** vì index được chụp tại thời điểm `git add`. Trong working tree vẫn còn **C**, nên sau commit Git có thể hiển thị ` M hello.py`.

### Bài 2 — Chọn lệnh để đọc đúng loại thay đổi

Tệp `app.py` đã được staging, sau đó tiếp tục sửa thêm. Bạn muốn phân biệt phần sẽ vào commit với phần mới sửa.

**Đáp án:** Dùng `git diff --staged` để xem index so với `HEAD`; dùng `git diff` để xem working tree so với index. `git status --short` có thể hiển thị `MM app.py`.

### Bài 3 — Tránh commit nhầm

Bạn có `src/main.py`, `README.md` và `.env` trong working tree. Bạn chỉ muốn commit thay đổi code.

**Đáp án gợi ý:** Dùng `git status`, `git add src/main.py`, `git diff --staged`, rồi commit với thông điệp mô tả code. Đặt quy tắc `.gitignore` phù hợp cho `.env` chưa tracked, nhưng đừng coi `.gitignore` là biện pháp đủ để xử lý secret đã commit từ trước.

### Bài 4 — Chọn cách hoàn tác

Một commit lỗi đã được push lên nhánh chung và đồng đội đã pull. Bạn muốn đảo ngược tác động mà vẫn cho mọi người thấy lịch sử.

**Đáp án:** Xem xét `git revert <commit-id>`. Tránh reset và force-push lịch sử chung nếu không có quy trình phối hợp rõ ràng.

### Bài 5 — Giải thích lịch sử phân nhánh

Từ commit `B`, người A tạo `C` trên `main`; người B tạo `D` trên `feature`. Vì sao cả hai nhánh đều có thể tồn tại trong cùng một repository?

**Đáp án:** Hai branch là hai tham chiếu đến các commit khác nhau. Cả `C` và `D` đều có `B` là ancestor, nên chúng cùng tồn tại trong DAG của Git mà không cần sao chép toàn bộ kho cho mỗi nhánh.

## 13. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| `git add` tạo commit | `git add` cập nhật **index**; `git commit` mới lưu commit |
| `git commit` luôn lưu mọi thay đổi đang mở | Commit lưu **trạng thái index**, còn thay đổi chưa staging tiếp tục ở working tree |
| Commit chỉ lưu phần diff | Commit tham chiếu tới **snapshot**; Git tính diff khi so sánh các trạng thái |
| Nhánh là thư mục sao chép dự án | Nhánh là **tham chiếu đến commit**, Git dựng trạng thái tệp khi checkout |
| SHA/commit ID bảo đảm mọi thay đổi đều an toàn hoặc đáng tin | Hash giúp định danh và kiểm tra tính toàn vẹn theo cơ chế Git, nhưng không tự xác thực tác giả, bảo đảm mã an toàn hay thay thế review |
| Xóa secret khỏi bản mới là đủ | Secret đã commit có thể còn trong lịch sử và bản sao khác; cần thu hồi bí mật và xử lý theo quy trình |
| Mọi commit đều đã được gửi lên server | Commit cục bộ tồn tại độc lập với `push` |
| `git reset --hard` luôn khôi phục được | Có thể mất dữ liệu chưa commit; reflog không bảo đảm cứu được tất cả |

## 14. Tổng kết thực hành

Khi học Git, hãy luôn hình dung **ba nơi lưu trạng thái**: working tree là phần đang sửa; index là snapshot dự định ghi; repository là lịch sử commit đã lưu. `git add` cập nhật index, `git commit` tạo commit và di chuyển tham chiếu nhánh, còn `git log` cùng `git show` giúp truy lại các snapshot và lý do thay đổi.

Từ góc nhìn khoa học máy tính, Git là ví dụ thực tế của **định danh theo nội dung**, **cấu trúc dữ liệu dạng cây và đồ thị có hướng**, cùng cách mô hình hóa thay đổi trạng thái theo thời gian. Thành thạo việc đọc trạng thái và review index trước commit giúp người học kiểm soát chính xác mã nguồn, điều tra lỗi và phối hợp hiệu quả trong các dự án phần mềm.
