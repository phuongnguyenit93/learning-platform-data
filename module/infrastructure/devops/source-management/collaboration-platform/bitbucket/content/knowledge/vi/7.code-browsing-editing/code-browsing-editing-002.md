# Đọc lịch sử commit và nhận diện tác giả thay đổi trong Bitbucket Cloud

Khi một dòng mã gây lỗi, một cấu hình bị thay đổi hoặc một tính năng bất ngờ xuất hiện, câu hỏi thường gặp là: **“Thay đổi này được đưa vào lúc nào, bởi ai và vì lý do gì?”** Trong Bitbucket Cloud, bạn có thể bắt đầu từ **lịch sử commit**, xem **diff** của từng commit và đối chiếu với **pull request** (PR), review và các kiểm tra liên quan. Tuy nhiên, cần phân biệt **tác giả được ghi trong Git** với **người thực sự đẩy mã lên server** hoặc **người phê duyệt việc merge**.

Bài thuộc chương **Duyệt và sửa mã** của mô-đun **COLLABORATION_BITBUCKET**. Kỹ năng truy vết thay đổi hỗ trợ làm việc nhóm qua workspace, repository Git, branch, pull request, code review và merge checks; đồng thời giúp đọc kết quả Bitbucket Pipelines, webhook, runner hoặc lịch sử phát hành khi cần điều tra sự cố.

> **Phạm vi:** Các ví dụ dùng **Bitbucket Cloud** và Git CLI. Tên nút trong giao diện có thể thay đổi, và Bitbucket Data Center có giao diện/cơ chế quản trị riêng. Tên công ty, repository, tài khoản và commit trong bài đều là minh họa.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

- Mở danh sách commit của đúng **repository** và **branch** trong Bitbucket Cloud.
- Đọc **commit hash, tác giả, người commit, thời điểm, message, parent và diff**.
- Dùng `git log`, `git show`, `git blame` và lịch sử một tệp để truy vết thay đổi.
- Hiểu vì sao thông tin **Author** hoặc **Committer** trong Git chưa đủ để kết luận chắc chắn ai thực hiện thao tác trên Bitbucket.
- Phân biệt **author, committer, người push, người tạo PR, reviewer và người merge**.
- Giải thích tác động của **merge commit, squash, rebase, cherry-pick và revert** lên lịch sử có thể quan sát.
- Trình bày một kết luận truy vết có **bằng chứng và giới hạn rõ ràng**.

## 2. Một commit chứa những thông tin gì?

**Commit** là một ảnh chụp logic của trạng thái mã nguồn tại một thời điểm trong lịch sử Git, gắn với metadata và liên kết tới commit cha. Một commit có thể thay đổi nhiều tệp; một tệp có thể trải qua nhiều commit.

| Trường / thông tin | Ý nghĩa | Lưu ý khi diễn giải |
| --- | --- | --- |
| **Commit hash / SHA** | Định danh của đối tượng commit trong Git. | Thường hiển thị dạng rút gọn; dùng hash đầy đủ khi cần đối chiếu chính xác. |
| **Author** | Tên và email của người được ghi nhận là **tác giả** thay đổi. | Được lưu trong metadata commit, có thể khai báo/ghi đè; không tự chứng minh danh tính thật. |
| **Author date** | Thời điểm ghi nhận tác giả đã viết thay đổi. | Có thể khác ngày commit, được chứa trong metadata Git và không mặc nhiên đáng tin như log máy chủ. |
| **Committer** | Tên và email của người/tiến trình tạo **đối tượng commit hiện tại**. | Có thể khác Author khi áp dụng patch, rebase hoặc cherry-pick. |
| **Commit date** | Thời điểm commit hiện tại được tạo. | Có thể mới hơn Author date; timezone và thao tác viết lại lịch sử ảnh hưởng giá trị. |
| **Message** | Mô tả thay đổi và mục đích do người commit ghi. | Có ích khi điều tra nhưng không thay thế việc đọc diff hoặc liên kết PR. |
| **Parent(s)** | Commit trước đó trong đồ thị lịch sử. | Merge commit thường có từ hai parent; commit gốc không có parent. |
| **Diff / changed files** | Phần thêm, xóa, sửa so với trạng thái cha được chọn. | Diff của merge commit cần đọc theo đúng parent/kiểu hiển thị. |

Ví dụ metadata minh họa:

```text
commit 8f2a1c9... (full hash sẽ dài hơn)
Author:     An Nguyen <an.dev@example.org>
AuthorDate: 2026-12-10 09:15:00 +0700
Commit:     Binh Tran <binh.dev@example.org>
CommitDate: 2026-12-12 16:30:00 +0700

    fix(api): validate pagination limit
```

Trong ví dụ này, **An được ghi là Author** còn **Bình được ghi là Committer**; từ đó **chưa thể suy ra Bình là người push**, là người phê duyệt PR, hoặc email trong commit đã được Bitbucket xác thực là của người tương ứng. Đó là các câu hỏi cần thêm bằng chứng.

### Sơ đồ: lịch sử và các vai trò

```mermaid
flowchart LR
    A["Thay đổi nội dung"] --> B["Commit Git\nAuthor / Committer"]
    B --> C["Branch trên Bitbucket"]
    C --> D["Pull request\nTác giả PR / reviewer"]
    D --> E["Merge theo quyền và merge checks"]
    E --> F["Branch đích và lịch sử phát hành"]
    G["Lệnh push / audit event"] -. "bằng chứng hoạt động riêng" .-> C
    H["Pipelines / runner"] -. "kiểm tra và triển khai theo cấu hình" .-> D
```

**Quan trọng:** Git cung cấp metadata của commit. Bitbucket cung cấp thêm dữ liệu hoạt động cộng tác, ví dụ PR, review và kết quả kiểm tra. Để trả lời câu hỏi “ai làm gì”, cần đặt chúng đúng ngữ cảnh và không đánh đồng các vai trò.

## 3. Đọc lịch sử trên giao diện Bitbucket Cloud

Giả sử workspace `acme-dev` có project `PORTAL`, repository `customer-api`. Nhóm đang tìm nguyên nhân thay đổi cách kiểm tra dữ liệu đầu vào.

### Bước 1 — Mở đúng repository và branch

1. Đăng nhập Bitbucket Cloud và chọn **workspace → project → repository**.
2. Xác nhận repository là `customer-api`, tránh nhầm với `customer-ui` có tên gần giống.
3. Tìm mục **Commits** từ menu repository (một số bố cục đặt dưới **Source** hoặc nhóm điều hướng mã).
4. Chọn **branch** cần kiểm tra, ví dụ `main` hoặc một nhánh phát triển. Nếu giao diện có bộ lọc branch, kiểm tra lại phạm vi lọc.

Một commit trên `feature/validate-input` **có thể chưa xuất hiện trong lịch sử `main`** cho đến khi thay đổi được đưa vào branch đó. Danh sách commit cũng không nhất thiết bao gồm những thay đổi thuộc nhánh đã bị xóa hoặc lịch sử bị viết lại.

### Bước 2 — Xem danh sách commit

Danh sách thường hiển thị **commit message**, **hash rút gọn**, thông tin tác giả và thời điểm. Hãy chọn commit gần thời gian xảy ra vấn đề; nếu có nhiều commit, sử dụng bộ lọc branch hoặc tìm trong lịch sử của tệp liên quan.

Khi nhấn vào commit, cần đọc:

- **Commit hash** để nhận diện duy nhất đối tượng đang điều tra.
- **Author/Committer và timestamp** (nếu giao diện hiển thị; có thể đối chiếu bằng Git CLI).
- **Message**, danh sách tệp thay đổi và **diff**.
- Các đường dẫn đến **PR liên quan**, nếu Bitbucket có cung cấp hoặc nếu bạn tìm được PR qua mã issue/tên branch.

Diff đánh dấu những dòng **thêm**, **xóa** và **ngữ cảnh**. Một commit chứa thay đổi trên nhiều file, vì vậy đừng chỉ dựa vào thông điệp `fix bug` rồi kết luận nguyên nhân; hãy xem nội dung và ảnh hưởng thực tế.

### Bước 3 — Kiểm tra lịch sử của một tệp / dòng

Từ mục **Source**, mở đường dẫn tệp như `src/validation/pagination.ts`. Tùy giao diện, chọn **History** hoặc mục lịch sử tệp để xem các commit có sửa tệp đó. Nếu có chức năng **Blame**, dùng nó để xác định commit gần nhất gắn với từng dòng; nếu không có, dùng `git blame` tại máy.

**Lưu ý:** Blame trả lời “commit nào gần nhất chạm vào dòng này trong lịch sử đang chọn”, **không tự trả lời** “ai viết logic ban đầu” hoặc “ai phải chịu trách nhiệm sự cố”. Một thay đổi định dạng hoặc di chuyển mã cũng có thể ảnh hưởng kết quả.

### Bước 4 — Đối chiếu với pull request

Mở **Pull requests** và tìm PR đã đưa commit/thay đổi vào nhánh đích. Xem phần **Commits**, **Diff/Files changed**, **Activity**, reviewer, approval và kết quả các kiểm tra theo quyền được cấp.

Việc một PR được tạo bởi An và approved bởi Bình **không có nghĩa** Bình là author của từng commit. Người thực hiện merge cũng có thể khác người tạo PR; dạng merge strategy được dùng sẽ ảnh hưởng cách commit xuất hiện trên branch đích.

## 4. Đọc lịch sử bằng Git CLI

Cách dùng Git giúp xem các trường metadata đầy đủ, lọc chính xác theo tệp hoặc branch và xác minh thông tin không được giao diện rút gọn hiển thị.

### 4.1. Đồng bộ tham chiếu trước khi điều tra

Trong thư mục của một repository được phép truy cập:

```bash
cd customer-api
git remote -v
git status
git fetch origin
git branch -a
```

`git fetch origin` cập nhật những tham chiếu remote-tracking được cấu hình, nhưng **không merge** vào nhánh hiện tại hoặc thay đổi working tree. Nó yêu cầu kết nối và quyền đọc repository. Nếu đang điều tra chính xác một thời điểm trong quá khứ, nhớ rằng `fetch` có thể cập nhật tham chiếu `origin/main`; ghi nhận hash hiện tại trước khi cập nhật khi cần lập bằng chứng.

### 4.2. Xem commit mới nhất của branch đích

```bash
# Xem 10 commit mới nhất mà origin/main đang tham chiếu
git log origin/main -n 10 --oneline --decorate

# Xem lịch sử dạng đồ thị, kể cả các nhánh remote-tracking đang có ở local
git log --graph --oneline --decorate --all -n 25
```

Ví dụ đầu ra giả định:

```text
8f2a1c9 fix(api): validate pagination limit
32a74bc feat(api): add pagination
db05ee0 docs: update usage examples
```

`--oneline` chỉ cho **hash ngắn + message**; nó hữu ích để định vị, nhưng chưa đủ để xác minh toàn bộ danh tính và tác động. `--all` nghĩa là tất cả ref Git mà bản sao local **đang biết**, không bảo đảm bao phủ mọi commit từng tồn tại trên Bitbucket.

### 4.3. Hiển thị đầy đủ Author và Committer

```bash
git show --no-patch --format=fuller 8f2a1c9

# Tùy chỉnh bản tóm tắt gồm cả hai danh tính và hai thời điểm
git log origin/main -n 10 --date=iso-strict \
  --format='%h | author: %an <%ae> | committer: %cn <%ce> | author-date: %ad | commit-date: %cd | %s'
```

Các placeholder quan trọng:

| Ký hiệu | Nội dung |
| --- | --- |
| `%H` / `%h` | Commit hash đầy đủ / rút gọn. |
| `%an` / `%ae` | Author name / author email. |
| `%cn` / `%ce` | Committer name / committer email. |
| `%ad` / `%cd` | Author date / committer date, theo định dạng `--date`. |
| `%s` | Dòng tiêu đề của commit message. |

Lệnh Git chỉ đọc metadata; **không cần checkout commit** để xem. Khi đưa kết quả vào ticket hoặc trao đổi nhóm, cân nhắc che bớt email cá nhân nếu không cần để giải quyết công việc.

### 4.4. Xem tệp và đoạn mã bị thay đổi

```bash
# Tóm tắt số lượng dòng thêm/xóa và tệp thay đổi
git show --stat 8f2a1c9

# Liệt kê tên và trạng thái các tệp trong commit
git show --format=fuller --name-status 8f2a1c9

# Xem diff của tệp cụ thể trong commit
git show 8f2a1c9 -- src/validation/pagination.ts
```

Với merge commit, cách Git hiển thị diff có thể khác commit thường; hãy xem parent và dùng các tùy chọn so sánh phù hợp khi cần. Đừng coi diff trống ở một cách hiển thị là bằng chứng rằng merge không mang thay đổi.

### 4.5. Tìm các commit đã sửa một tệp

```bash
# Lịch sử những commit có ảnh hưởng đến đường dẫn này trên origin/main
git log origin/main --oneline -- src/validation/pagination.ts

# Theo dõi tệp qua thao tác đổi tên (trong các trường hợp Git phát hiện được)
git log origin/main --follow --oneline -- src/validation/pagination.ts

# Tìm commit có diff chứa thêm/xóa chuỗi cụ thể
git log origin/main -S 'MAX_PAGE_SIZE' --oneline -- src/validation/pagination.ts
```

`--follow` hỗ trợ theo dõi qua rename nhưng **không phải công cụ bảo đảm tìm mọi trường hợp sao chép/di chuyển mã**. `-S` tìm sự thay đổi về số lần xuất hiện của chuỗi trong diff, nên có thể bỏ sót trường hợp mã thay đổi nhưng số lần xuất hiện không đổi; khi đó hãy đọc diff hoặc dùng `-G` với biểu thức chính quy phù hợp.

### 4.6. Dùng blame để tìm commit gần nhất sửa một dòng

```bash
# Xem người/commit gắn với những dòng 20–40 của tệp ở origin/main
git blame -L 20,40 origin/main -- src/validation/pagination.ts

# Bỏ qua khác biệt khoảng trắng khi tìm nguồn gốc dòng
git blame -w origin/main -- src/validation/pagination.ts
```

Đầu ra thường gồm **hash commit**, **tác giả**, **ngày**, **số dòng** và nội dung từng dòng. Chọn một hash đáng quan tâm, rồi dùng `git show --format=fuller <hash>` để kiểm tra hoàn cảnh. Nếu tệp được chuyển vị trí, có thể cần thêm `-M` hoặc `-C` khi phân tích; hãy xem hướng dẫn Git trước khi dựa vào kết quả nâng cao.

**Không sửa tệp khi đang điều tra chỉ để thử blame.** Bạn có thể chạy các lệnh `log`, `show`, `blame` trên nhánh/ref cụ thể mà không thay đổi mã.

## 5. Những ai có thể liên quan đến một thay đổi?

Để nhận diện đúng trách nhiệm, hãy phân tách các vai trò:

| Vai trò | Nguồn thông tin thường dùng | Kết luận có thể đưa ra |
| --- | --- | --- |
| **Author của commit** | `git log`, `git show`, giao diện commit. | Tên/email **được ghi** là tác giả trong metadata commit. |
| **Committer của commit** | `git show --format=fuller`. | Danh tính **được ghi** là người tạo đối tượng commit đó. |
| **Người push** | Sự kiện hoạt động/audit/log server, nếu có và được phép xem. | Tài khoản đã thực hiện thao tác Git lên server tại thời điểm log ghi nhận. Không suy trực tiếp từ Author. |
| **Người tạo PR** | Thông tin PR trong Bitbucket. | Tài khoản mở đề xuất thay đổi, không nhất thiết viết từng commit. |
| **Reviewer / người approve** | Reviewers, approvals, comments, Activity của PR. | Người đã nhận xét hoặc phê duyệt PR theo hoạt động được lưu. |
| **Người merge PR** | Hoạt động PR / thông tin merge. | Người hoặc cơ chế đã hoàn tất thao tác merge theo bản ghi Bitbucket. |
| **Pipelines/runner** | Build log, trạng thái Pipelines, cấu hình credential, audit nếu có. | Công cụ đã chạy kiểm tra/triển khai; không nên đồng nhất bot với tác giả của mọi thay đổi. |

### Git config không tự xác thực danh tính

```bash
git config user.name
git config user.email
```

Hai giá trị này chỉ là **metadata mặc định** dùng khi tạo commit local. Một người có thể đặt tên/email tùy ý; thư điện tử trong commit **không phải chứng cứ xác thực** rằng người sở hữu hộp thư đã đăng nhập và viết mã.

Bitbucket có thể liên kết commit với tài khoản khi địa chỉ email/thiết lập danh tính phù hợp. Tuy nhiên, **avatar, tên hiển thị hoặc liên kết tài khoản trong giao diện không thay thế việc xác minh nguồn gốc hoạt động** nếu bạn đang điều tra sự cố nhạy cảm.

Một số quy trình dùng **commit được ký** và cơ chế xác minh chữ ký để tăng độ tin cậy. Dấu hiệu “verified” (nếu được Bitbucket hỗ trợ/hiển thị trong cấu hình đang dùng) cần được hiểu theo **khóa, danh tính và chính sách tin cậy**; cũng không chứng minh ai đã kiểm tra logic hay ai bấm merge.

### Author và Committer khác nhau là chuyện bình thường

Ví dụ An viết patch, Bình cherry-pick patch đó vào nhánh release. Commit mới có thể ghi **An là Author**, **Bình là Committer**, và **hash mới** vì parent/metadata thay đổi. Tương tự, rebase thường giữ Author nhưng tạo commit mới và có thể đổi Commmitter/CommitDate.

Đó không nhất thiết là hành vi đáng ngờ; cần xem **lịch sử thao tác** và **quy trình cộng tác** trước khi kết luận.

## 6. Merge strategy làm thay đổi cách đọc lịch sử

| Cách đưa thay đổi vào nhánh đích | Dạng lịch sử thường gặp | Ảnh hưởng khi truy vết |
| --- | --- | --- |
| **Merge commit** | Tạo commit merge có nhiều parent, giữ các commit nhánh nguồn trong đồ thị. | Có thể xem các commit tác giả ban đầu và commit merge riêng; đọc PR để biết ai approve/merge. |
| **Squash merge** | Gom thay đổi của nhiều commit thành một commit trên nhánh đích. | Commit mới có hash và metadata riêng; các commit nguồn có thể không xuất hiện trên đường lịch sử chính. Cần đọc PR để xem nguồn gốc chi tiết. |
| **Rebase / fast-forward** | Lịch sử có thể thành một chuỗi tuyến tính, ít hoặc không có merge commit. | Rebase có thể viết lại hash/committer; fast-forward có thể giữ nguyên commit gốc. |
| **Cherry-pick** | Sao chép thay đổi từ commit sang nhánh khác dưới một commit mới. | Hash và Committer có thể đổi; Author thường được giữ, nhưng vẫn cần đối chiếu mã và hoàn cảnh. |
| **Revert** | Tạo commit mới đảo ngược thay đổi trước đó. | Commit ban đầu vẫn nằm trong lịch sử; không được hiểu rằng mọi dòng của nó còn hiệu lực. |
| **Force push / rewrite** | Di chuyển tham chiếu branch sang chuỗi commit khác. | Một số hash cũ không còn được tham chiếu trong lịch sử đang thấy; cần audit/log/PR và bản sao được lưu nếu phải truy vết thay đổi cũ. |

Sơ đồ minh họa hai kiểu nhập thay đổi:

```text
Merge commit:                    Squash merge:
main:     A---B---------M        main:    A---B---S
               \       /                    (S tổng hợp thay đổi)
feature:        C---D            feature:       C---D
```

Trong trường hợp **squash**, đừng gán toàn bộ đóng góp của `C` và `D` cho người được hiển thị trên commit `S`; PR, commit nguồn và hoạt động review có thể cho bức tranh chính xác hơn.

## 7. Quy trình điều tra thực tế: ai thay đổi giới hạn phân trang?

**Tình huống:** Sau một đợt phát hành, API trả lỗi khi `pageSize` lớn hơn 50. Nhóm nghi một thay đổi trong `src/validation/pagination.ts`. Mục tiêu là tìm **bằng chứng về lịch sử thay đổi**, không suy đoán trách nhiệm chỉ qua tên.

### Bước 1 — Xác định đúng phiên bản gây lỗi

Ghi nhận môi trường, thời điểm phát hành, repository, branch hoặc tag/commit đang được triển khai. Nếu Pipeline có build/deployment ID liên kết với commit, ghi lại hash đó để thu hẹp phạm vi. Nhánh `main` hiện tại **có thể đã đi xa hơn** phiên bản đang chạy ở production.

### Bước 2 — Tìm commit liên quan

```bash
git fetch origin
git log origin/main --oneline -- src/validation/pagination.ts
git log origin/main -S 'MAX_PAGE_SIZE' --oneline -- src/validation/pagination.ts
git blame origin/main -- src/validation/pagination.ts
```

Giả sử tìm thấy hash rút gọn `8f2a1c9`. Hãy ghi lại **hash đầy đủ** và kiểm tra:

```bash
git show --no-patch --format=fuller 8f2a1c9
git show --stat 8f2a1c9
git show 8f2a1c9 -- src/validation/pagination.ts
```

### Bước 3 — Tìm bối cảnh cộng tác

Trong Bitbucket, tìm PR chứa thay đổi bằng branch, hash commit hoặc liên kết issue (nếu có). Đọc **description, trao đổi review, approvals, kết quả merge checks và Pipelines** liên quan đến commit hoặc PR. Kiểm tra thay đổi có được squash/cherry-pick hay không trước khi so khớp hash.

### Bước 4 — Viết báo cáo dựa trên dữ kiện

Ví dụ một kết luận phù hợp:

> Commit `8f2a1c9` trên nhánh `main` thay đổi kiểm tra `pageSize` từ 100 xuống 50 trong `pagination.ts`. Git ghi **Author: An** và **Committer: Bình**. PR tương ứng ghi nhận Bình đã merge sau khi review. Chưa có dữ liệu audit về người thực hiện lệnh push, vì vậy chưa thể kết luận ai trực tiếp đẩy commit lên Bitbucket. Cần kiểm tra bản build đã phát hành để xác nhận commit này có mặt trong môi trường gặp lỗi.

Báo cáo tách **điều quan sát được**, **điều suy luận** và **điều chưa kiểm chứng**. Mục tiêu là khắc phục lỗi, cải thiện test và quy trình review; không đổ lỗi cá nhân chỉ vì một dòng hiện tên người đó trong `git blame`.

## 8. Những lỗi và hiểu nhầm thường gặp

| Nhận định / vấn đề | Vì sao chưa đúng hoặc chưa đủ | Cách xử lý |
| --- | --- | --- |
| “Tên Author trong Git chắc chắn là người đã push.” | Author là metadata của commit; push là hoạt động khác. | Xem PR/activity và log/audit push nếu có. |
| “Hai commit có cùng message thì là một.” | Message không định danh đối tượng. | So sánh hash đầy đủ, parent và diff. |
| “Không thấy commit trên main nên nó chưa từng tồn tại.” | Commit có thể ở branch khác, nhánh bị xóa hoặc lịch sử đã rewrite. | Kiểm tra các ref được phép truy cập, PR và audit có sẵn. |
| “Blame chỉ ra An, vậy An tạo ra lỗi.” | Blame phản ánh commit cuối chạm vào dòng theo ref/chế độ đang xét. | Đọc diff, PR, thiết kế ban đầu và chuỗi thay đổi. |
| “Commit date chính là ngày tác giả viết code.” | AuthorDate và CommitDate có thể khác; thời gian metadata có thể được thay đổi. | Xem `--format=fuller`, timezone và hoạt động PR/audit. |
| “Sau squash chỉ còn một người đóng góp.” | Squash gom nhiều commit; thông tin đóng góp trong PR/nhánh nguồn có thể phong phú hơn. | Đọc PR, commit nguồn, reviewer và hoạt động merge. |
| “Review approval bằng chứng đã chạy mọi test.” | Approval là hành động review; kết quả test nằm ở hệ thống kiểm tra riêng. | Kiểm tra trạng thái Pipeline, kiểm tra merge và phiên bản build. |
| “Tên/email commit không khớp tài khoản nghĩa là giả mạo.” | Có thể do cấu hình email, alias, bot hoặc rebase/cherry-pick. | Kiểm tra cấu hình, quy trình và bằng chứng trước khi kết luận. |

### Danh sách lệnh tóm tắt

```bash
git log origin/main -n 10 --oneline                    # Các commit mới
git log --graph --decorate --all --oneline             # Đồ thị ref hiện biết
git show --no-patch --format=fuller <commit>            # Author/Committer/ngày
git show --stat <commit>                                # Tệp và số dòng thay đổi
git show <commit> -- path/to/file                       # Diff trên một tệp
git log origin/main -- path/to/file                     # Lịch sử tệp
git log origin/main --follow -- path/to/file            # Theo dõi rename
git blame origin/main -- path/to/file                   # Commit của từng dòng
git remote -v                                           # Kiểm tra đúng remote
```

Các dấu `<commit>` và `path/to/file` là **chỗ cần thay giá trị**, không phải chuỗi nhập nguyên xi. Các lệnh giả định local đã có ref `origin/main`; nếu repository dùng `master` hoặc branch khác, thay bằng ref phù hợp.

## 9. Bài thực hành tự kiểm tra

Sử dụng một repository Bitbucket Cloud mà bạn **được phép đọc**. Nếu không có môi trường thực hành, tự tạo repo mẫu riêng với một vài commit giả lập và một PR thử nghiệm theo chính sách của nhóm.

1. Trong Bitbucket, mở danh sách **Commits** của branch mặc định. Ghi lại hash và message của ba commit gần nhất.
2. Chọn một commit thay đổi tệp nguồn. Xem danh sách changed files và diff để mô tả chính xác phần thay đổi.
3. Trong Git CLI, dùng `git show --no-patch --format=fuller <hash>`. So sánh **Author/AuthorDate** với **Committer/CommitDate**; giải thích nếu chúng khác nhau.
4. Dùng `git log <branch> -- <file>` và `git blame <branch> -- <file>` để tìm commit gần nhất sửa một dòng. Ghi rõ branch/ref và đường dẫn đã kiểm tra.
5. Tìm PR có liên quan (nếu có). Xác định tác giả PR, reviewer và người merge dựa trên hoạt động Bitbucket; phân biệt với Author commit.
6. Viết báo cáo 4–6 câu nêu **hash, dòng/tệp đã đổi, metadata Git, dữ liệu PR và phần chưa kiểm chứng**.

### Câu hỏi ôn tập

1. `Author` và `Committer` khác nhau ở điểm nào? Trường hợp nào khiến chúng khác nhau?
2. Vì sao `git blame` chưa đủ để kết luận ai gây ra lỗi?
3. Tại sao có thể nhìn thấy commit trên feature branch nhưng chưa thấy trên `main`?
4. Nếu PR dùng **squash merge**, bạn sẽ tìm các commit nguồn ở đâu?
5. Nếu muốn biết **ai push** thay đổi lên Bitbucket, bạn cần thêm nguồn dữ liệu nào ngoài `git log`?
6. Khi điều tra lỗi production, vì sao cần xác định **commit/tag của bản đang chạy** thay vì chỉ xem `main` hiện tại?

**Gợi ý:** (1) Author là tác giả ghi trong metadata, Committer là người/tiến trình tạo đối tượng commit; rebase/cherry-pick có thể đổi Committer; (2) blame chỉ cho commit gần nhất gắn với dòng; (3) nhánh khác nhau; (4) tab Commits của PR hoặc các ref/nhánh nguồn còn tồn tại; (5) sự kiện/audit/log push nếu được cung cấp; (6) lịch sử nhánh có thể tiến lên sau khi phát hành.

## 10. Tài liệu tham khảo

- [Git — git-log](https://git-scm.com/docs/git-log): lọc lịch sử và định dạng metadata.
- [Git — git-show](https://git-scm.com/docs/git-show): xem nội dung, metadata và diff của commit.
- [Git — git-blame](https://git-scm.com/docs/git-blame): xác định commit liên quan tới từng dòng.
- [Git — gitrevisions](https://git-scm.com/docs/gitrevisions): cách tham chiếu commit, branch và parent.
- [Atlassian Bitbucket Cloud documentation](https://support.atlassian.com/bitbucket-cloud/): hướng dẫn Source, Commits, Pull requests và các tính năng theo phiên bản Cloud đang dùng.

## Tổng kết

Khi đọc lịch sử trong Bitbucket, hãy xác định **đúng repository, branch hoặc commit phát hành**, sau đó xem **hash, metadata Author/Committer, message và diff**. Dùng **lịch sử tệp** và **blame** để khoanh vùng mã, rồi đối chiếu **pull request, review, merge checks, Pipelines** và bản ghi hoạt động khi cần. Git cho biết **danh tính được ghi trong commit**; để xác định người thực hiện hành động trên Bitbucket và đánh giá trách nhiệm, cần thêm bằng chứng phù hợp. Một kết luận tốt luôn nói rõ điều đã xác minh và giới hạn của dữ liệu.
