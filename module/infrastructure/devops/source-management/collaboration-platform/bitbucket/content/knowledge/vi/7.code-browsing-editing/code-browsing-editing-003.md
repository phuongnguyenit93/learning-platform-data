# So sánh commit, nhánh và nội dung tệp

Khi một nhóm cùng phát triển trên Bitbucket, đọc nội dung mới nhất của repository chưa đủ để hiểu **ai thay đổi gì, thay đổi từ đâu và tác động đến phiên bản chuẩn ra sao**. Lập trình viên cần biết commit nào đưa lỗi vào hệ thống; reviewer cần biết một nhánh tính năng đã thay đổi những dòng nào so với nhánh đích; người vận hành cần đối chiếu mã của hai bản phát hành. Bitbucket cung cấp giao diện duyệt mã, lịch sử commit và so sánh thay đổi; Git CLI giúp đối chiếu chính xác khi giao diện không hiển thị đủ.

Bài học thuộc chương **Duyệt và sửa mã** của mô-đun **COLLABORATION_BITBUCKET**, hướng đến cộng tác qua workspace, repository Git, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và quy trình bảo mật phát hành. Ví dụ ưu tiên **Bitbucket Cloud**, đồng thời trình bày đường thao tác tương ứng của **Bitbucket Data Center**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa **commit**, **nhánh**, **commit SHA**, **nội dung tệp ở một revision** và **diff**.
2. Dùng giao diện Bitbucket Cloud để xem commit, so sánh nhánh/tag, duyệt nội dung tệp và kiểm tra file history.
3. Dùng trang **Compare** của Data Center để chọn source/destination là branch, tag hoặc commit.
4. Áp dụng Git CLI để so sánh **hai snapshot**, **các thay đổi riêng của nhánh** và **một tệp tại hai revision**, không nhầm `git diff` với `git log`.
5. Đọc kết quả diff khi review PR: dòng thêm/xóa, rename, file binary, quyền file, xung đột và giới hạn hiển thị.
6. Xác minh phạm vi thay đổi trước khi merge hoặc triển khai, đồng thời kiểm tra build, reviewer và merge checks liên quan.

## 2. Khái niệm cốt lõi

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Repository | Kho Git lưu các đối tượng, refs và lịch sử của dự án | `checkout-api` |
| Commit | Một ảnh chụp trạng thái mã có định danh và liên kết parent commit | `a1b2c3d` |
| Commit SHA | Mã nhận diện commit; nên dùng SHA đầy đủ khi cần truy vết chính xác | `a1b2c3d…` |
| Branch | Ref có tên trỏ tới một commit; trỏ sang commit mới khi branch tiến lên | `main`, `feature/coupon` |
| Tag | Ref dùng đánh dấu một commit, thường phục vụ phát hành | `v1.4.0` |
| File revision | Nội dung của đường dẫn tệp trong cây Git tại commit/tag/branch đã chọn | `src/cart.ts` tại `main` |
| Diff | Phần khác biệt giữa hai nội dung/trạng thái mã | Một hàm thêm vào hoặc một dòng bị xóa |
| Merge base | Một tổ tiên chung tốt nhất của hai commit trong đồ thị lịch sử | Điểm nhánh `feature` tách khỏi `main` |
| Source / destination | Nguồn thay đổi và nhánh/phiên bản đích cần đối chiếu | `feature/coupon` → `main` |

**Ba câu hỏi khác nhau cần ba cách xem:**

- **Một commit làm gì?** Xem diff của commit đó so với parent thích hợp: `git show COMMIT`.
- **Hai trạng thái mã hiện khác nhau ở đâu?** So sánh trực tiếp snapshot: `git diff A B`.
- **Nhánh feature đã thay đổi gì kể từ lúc tách khỏi main?** So sánh merge base với đầu feature: `git diff main...feature`.

Kết quả diff **không đồng nhất với danh sách commit**. Hai lịch sử có thể khác nhau trong khi nội dung cuối giống nhau (chẳng hạn squash merge, cherry-pick hoặc thay đổi được hoàn tác). Ngược lại, một commit SHA có thể tồn tại trên nhiều nhánh vì các nhánh cùng chứa commit đó.

## 3. Chuẩn bị môi trường và ví dụ xuyên suốt

Giả sử nhóm có repository private `team-commerce/checkout-api` trên Bitbucket Cloud. Nhánh `main` chứa phiên bản đang kiểm thử tích hợp; nhánh `feature/coupon` chứa thay đổi tính mã giảm giá. Nhóm muốn biết:

- Nhánh tính năng đã thêm, sửa hoặc xóa tệp nào?
- Mỗi commit trên nhánh tính năng thay đổi những gì?
- Nếu `main` cũng tiến lên, khác biệt giữa **hai đầu nhánh** có giống thay đổi của PR không?
- Nội dung `src/coupon.ts` trước và sau một commit ra sao?

Mô hình lịch sử minh họa:

~~~text
                  C  (main)
                 /
A ----- B ------+
         \
          D ----- E  (feature/coupon)

Merge base của main và feature/coupon là B.
Nhánh main có commit C sau B.
Nhánh feature/coupon có commit D và E sau B.
~~~

Trong ví dụ này:

| Truy vấn | Điều được so sánh | Cách hiểu |
| --- | --- | --- |
| `git diff main feature/coupon` | Nội dung tại **C** so với **E** | Khác biệt hiện tại của hai đầu nhánh |
| `git diff main...feature/coupon` | Nội dung tại **B** so với **E** | Thay đổi riêng của feature kể từ nhánh chung |
| `git log main..feature/coupon` | Các commit đi tới được từ E nhưng không đi tới được từ C | Danh sách commit D, E |
| `git log feature/coupon..main` | Các commit đi tới được từ C nhưng không đi tới được từ E | Danh sách commit C |
| `git log main...feature/coupon` | Commit thuộc riêng một trong hai phía | Commit C, D và E |

*Lưu ý:* sơ đồ giả định lịch sử đơn giản và chỉ có một merge base. Git hỗ trợ lịch sử phức tạp hơn với merge/rebase; vì vậy nên kiểm tra commit SHA và cấu trúc đồ thị thay vì chỉ nhìn số lượng commit.

### Quyền và dữ liệu cần thiết

Để duyệt một repository private trên Bitbucket, người học cần ít nhất quyền **Read** đối với repository theo mô hình quyền đang áp dụng. Để mở PR, bình luận hoặc merge có thể cần quyền/phê duyệt khác. Chỉ xem diff và chạy `git diff` không yêu cầu quyền Write; đừng tăng quyền tài khoản chỉ để thực hiện bài tập đọc mã.

## 4. Duyệt commit trong Bitbucket Cloud

### 4.1. Xem lịch sử commit

1. Mở đúng **workspace → repository** trong Bitbucket Cloud.
2. Chọn **Commits** trên thanh điều hướng repository.
3. Chọn nhánh hoặc tag cần theo dõi trong bộ lọc revision nếu giao diện cung cấp.
4. Đọc **commit message, tác giả, thời điểm và SHA**; mở một commit để xem file thay đổi và nội dung diff.
5. Đối chiếu commit SHA với PR hoặc kết quả build nếu có thông tin liên kết.

Nếu cần truy vết một bug, hãy bắt đầu ở commit gần thời điểm bug xuất hiện, xem các commit tác động tệp liên quan rồi kiểm tra diff. Không kết luận một commit gây lỗi chỉ vì thời gian commit gần lỗi; cần có test hoặc bằng chứng hành vi.

### 4.2. Xem một commit thay đổi gì

Khi mở một commit, đọc theo thứ tự:

1. **Commit metadata:** SHA, message, tác giả và parent(s).
2. **Danh sách tệp:** thêm, xóa, sửa, di chuyển/đổi tên hoặc thay đổi mode.
3. **Diff theo từng tệp:** các dòng thêm/xóa và phần ngữ cảnh.
4. **Liên hệ PR/build:** PR chứa commit, trạng thái Pipelines hoặc CI nếu có.

Một commit có nhiều parent là **merge commit**; diff khi xem merge commit có thể có quy tắc trình bày khác commit thường. Khi cần biết merge đưa nội dung nào vào nhánh đích, xác định **parent thứ nhất** và đối chiếu bằng Git CLI (xem mục 8).

## 5. So sánh các nhánh và tag trên Bitbucket Cloud

Tài liệu Atlassian hướng dẫn so sánh nhánh trực tiếp từ trang **Branches**:

1. Mở repository chứa nhánh cần đối chiếu.
2. Chọn **Branches** ở thanh bên.
3. Chọn một nhánh, ví dụ **feature/coupon**, để mở trang thông tin nhánh.
4. Trong vùng **Compare**, mở danh sách nhánh để chọn nhánh đối chiếu, ví dụ **main**.
5. Kiểm tra **Diff** và **Commits** mà Bitbucket hiển thị.
6. Xác nhận **chiều so sánh**: nhánh nào là source, nhánh nào là destination. Hoán đổi chiều hoặc chọn nhánh đích khác có thể làm kết quả thay đổi.

Khi so sánh branch/tag, Bitbucket Cloud hiển thị các thay đổi mã và danh sách commit tương ứng; nếu không có khác biệt, giao diện có thể hiển thị thông báo **No commits to display**. Đây là dấu hiệu cần kiểm tra lại **revision đã chọn và phép so sánh**, không phải bằng chứng chắc chắn hai nhánh không bao giờ có lịch sử khác nhau.

**Ví dụ thực hành:** đang muốn review PR `feature/coupon → main`, hãy chọn source là **feature/coupon**, destination là **main**. Nếu `main` có commit mới trong lúc feature được phát triển, xem thêm thông tin nhánh đang ahead/behind; không giả định một diff hai đầu nhánh cho cùng kết quả với diff của PR.

### Khi nào dùng giao diện, khi nào dùng Git CLI?

| Cần biết | Nơi nên bắt đầu |
| --- | --- |
| Nhánh feature đang thay đổi những file nào trước PR? | **Branches → chọn nhánh → Compare** |
| Một commit cụ thể sửa dòng nào? | **Commits → mở commit** |
| Những thay đổi cần review và bình luận? | **Pull requests → Files changed** |
| Hai commit SHA bất kỳ có nội dung khác nhau ra sao? | **Git CLI** với `git diff SHA_A SHA_B`; Data Center có Compare với commit selector |
| Lịch sử một tệp từng bị đổi tên? | **Git CLI** với `git log --follow` |
| Diff quá lớn hoặc bị giới hạn ở giao diện? | **Git CLI** trên bản clone đầy đủ hoặc chia nhỏ PR |

## 6. So sánh trên Bitbucket Data Center

Với **Bitbucket Data Center**, Atlassian cung cấp trang **Compare** để so sánh **branch, tag và commit**, kể cả khi source/destination nằm ở các fork nếu cấu hình/phiên bản hỗ trợ.

1. Mở đúng **instance → project → repository**.
2. Chọn **Compare** từ thanh bên.
3. Chọn **Source** và **Destination** từ các ô chọn revision; có thể chọn nhánh, tag hoặc SHA.
4. Quan sát kết quả ở các tab **Diff** và **Commits**.
5. Nếu kết quả không đúng mong đợi, kiểm tra lại chiều source/destination và revision cụ thể.

Tài liệu Data Center mô tả kiểu **three-dot diff** dựa trên tổ tiên chung của nhánh so sánh với đầu source, và kiểu **two-dot diff** so sánh trực tiếp hai revision. Trên Cloud, đường thao tác và khả năng chọn revision có thể khác; không áp dụng nguyên menu Data Center vào Cloud.

**Ví dụ phát hành:** trên Data Center, chọn tag `v1.4.0` và `v1.5.0` để xem những file khác nhau giữa hai bản phát hành. Nếu cần xác định riêng các commit đã đưa vào bản mới, đọc thêm tab **Commits** và lịch sử merge; chỉ nhìn diff snapshot cuối không phản ánh đầy đủ mọi thay đổi đã làm rồi hoàn tác.

## 7. Duyệt và so sánh nội dung một tệp

### 7.1. Xem tệp và lịch sử tệp trên Cloud

1. Vào **Source** của repository.
2. Chọn branch/tag/revision cần xem và mở đường dẫn tệp.
3. Xem nội dung tệp tại revision đã chọn. Kiểm tra đường dẫn và tên nhánh ở giao diện trước khi kết luận.
4. Dùng các tùy chọn **Diff** hoặc **History** trên trang tệp (tên nút có thể khác theo giao diện) để xem khác biệt/lịch sử liên quan.
5. Mở commit trong lịch sử để xác định dòng đã đổi, người tạo commit và lý do qua message/PR.

Đọc **tệp tại một revision** là xem ảnh chụp nội dung; xem **History** là tìm những commit từng tác động tệp; xem **Diff** là tìm khác biệt giữa những revision. Chúng là ba mục tiêu khác nhau.

Lưu ý: lịch sử file trên Bitbucket Cloud có thể **không nối đầy đủ qua lần đổi tên tệp**. Atlassian hướng dẫn dùng `git log --follow -- path` trên máy cục bộ khi cần truy vết qua rename. Điều này không có nghĩa commit cũ đã bị xóa khỏi Git.

### 7.2. Ví dụ tệp được sửa ở hai revision

Giả sử `src/coupon.ts` ban đầu chứa:

~~~ts
export function discount(total: number): number {
  return 0;
}
~~~

Nhánh `feature/coupon` đổi thành:

~~~ts
export function discount(total: number, code?: string): number {
  if (code === "SAVE10") return Math.round(total * 0.1);
  return 0;
}
~~~

Một diff dạng unified có thể hiển thị:

~~~diff
 export function discount(total: number, code?: string): number {
+  if (code === "SAVE10") return Math.round(total * 0.1);
   return 0;
 }
~~~

Đoạn trên chỉ minh họa **một phần diff sau khi chữ ký hàm đã được thay đổi**; khi so sánh đầy đủ với bản đầu tiên, dòng khai báo hàm cũng được đánh dấu xóa/thêm. Để biết chính xác nội dung thay đổi, luôn đọc toàn bộ hunk và ngữ cảnh.

### 7.3. Hiểu ký hiệu unified diff

~~~diff
diff --git a/src/coupon.ts b/src/coupon.ts
--- a/src/coupon.ts
+++ b/src/coupon.ts
@@ -1,3 +1,4 @@
-export function discount(total: number): number {
+export function discount(total: number, code?: string): number {
+  if (code === "SAVE10") return Math.round(total * 0.1);
   return 0;
 }
~~~

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `--- a/file` | Phía nội dung **cũ** |
| `+++ b/file` | Phía nội dung **mới** |
| `@@ -1,3 +1,4 @@` | Hunk có 3 dòng bắt đầu từ dòng 1 ở bản cũ và 4 dòng từ dòng 1 ở bản mới |
| `-dòng` | Dòng có trong bản cũ nhưng không còn nguyên trạng ở bản mới |
| `+dòng` | Dòng xuất hiện ở bản mới |
| ` dòng` | Dòng ngữ cảnh không thay đổi |

**Thêm/xóa trong diff không nhất thiết là hành vi người dùng gõ thêm hoặc xóa đúng thời điểm đó.** Diff mô tả sự khác nhau giữa hai snapshot, còn Git commit history mô tả lịch sử thay đổi đã được ghi.

## 8. So sánh commit và nhánh chính xác bằng Git CLI

### 8.1. Cập nhật dữ liệu trước khi so sánh

Trên bản clone đã có quyền đọc:

~~~bash
git status --short --branch
git remote -v
git fetch origin
git branch -a
git log --oneline --graph --decorate --all -n 20
~~~

`git fetch origin` tải refs/objects cần thiết từ remote và cập nhật remote-tracking refs; nó **không tự merge** vào nhánh đang checkout. Trong ví dụ bên dưới, dùng `origin/main` và `origin/feature/coupon` để so sánh trạng thái nhánh remote sau lần fetch. Không đổi nhánh hay xóa thay đổi local chỉ để thực hiện đối chiếu.

Nếu repository có tên remote khác `origin`, dùng tên thực từ `git remote -v`. Một branch chưa được push lên Bitbucket sẽ **không có** ref `origin/branch` để so sánh.

### 8.2. So sánh trực tiếp hai snapshot

~~~bash
# So sánh đầu hai nhánh (hai snapshot)
git diff origin/main origin/feature/coupon

# Cú pháp hai dấu chấm của git diff tương đương phép so sánh trên
git diff origin/main..origin/feature/coupon

# Chỉ xem số file/dòng thay đổi
git diff --stat origin/main origin/feature/coupon

# Chỉ xem tên file và trạng thái A/M/D/R
git diff --name-status origin/main origin/feature/coupon
~~~

Với sơ đồ ở mục 3, phép so sánh đầu nhánh tính diff từ **C đến E**. Nếu commit C thay đổi file khác với D/E, diff này có thể chứa cả hiệu ứng của tiến trình main đang đi trước so với điểm tách nhánh.

### 8.3. So sánh riêng phần thay đổi của feature từ merge base

~~~bash
# Phép so sánh thường hợp với câu hỏi "feature đã thay đổi gì?"
git diff origin/main...origin/feature/coupon

# Hiện merge base mà Git dùng làm mốc
git merge-base origin/main origin/feature/coupon

# Đối chiếu tương đương với một merge base duy nhất
git diff "$(git merge-base origin/main origin/feature/coupon)" origin/feature/coupon
~~~

Trong ví dụ, mốc là **B**, đầu source là **E**. `git diff main...feature` **không có tính đối xứng**:

- `git diff main...feature` là diff từ merge base đến **feature**.
- `git diff feature...main` là diff từ merge base đến **main**.

**Thứ tự có ý nghĩa.** Đảo source/destination làm đổi phía được trình bày. Nếu muốn xem **nội dung thực tế khi tích hợp feature vào main**, ngoài diff feature còn cần xem những thay đổi mới trên main, khả năng xung đột và kết quả CI. Three-dot diff không đảm bảo merge sẽ không xung đột.

### 8.4. Danh sách commit không phải diff nội dung

~~~bash
# Commit có trên feature mà không nằm trong lịch sử main
git log --oneline origin/main..origin/feature/coupon

# Commit riêng của hai phía, có đánh dấu chiều
git log --oneline --left-right origin/main...origin/feature/coupon

# Lịch sử rẽ nhánh minh họa bằng đồ thị
git log --oneline --graph --decorate origin/main origin/feature/coupon
~~~

Đối với `git log`:

- `A..B` là **set commit có trên B nhưng không có trên A**.
- `A...B` là **symmetric difference** của commit graph: commit chỉ có ở một trong hai phía.

Đối với `git diff`:

- `A..B` và `A B` cùng so sánh hai snapshot.
- `A...B` lấy **merge base của A/B** làm phía cũ, so với **B**.

**Đây là điểm phân biệt thường gặp nhất trong review:** cùng cú pháp ba dấu chấm nhưng `git log` và `git diff` có ngữ nghĩa khác nhau.

### 8.5. So sánh một commit với parent

~~~bash
# Thông tin và patch của commit đã chọn
git show --stat --oneline a1b2c3d
git show --format=fuller a1b2c3d

# Liệt kê tên file thay đổi trong commit so với parent thứ nhất
git diff-tree --no-commit-id --name-status -r a1b2c3d^ a1b2c3d

# So sánh tệp cụ thể giữa commit với parent của nó
git diff a1b2c3d^ a1b2c3d -- src/coupon.ts
~~~

Các SHA ở đây là **minh họa**, phải thay bằng SHA có thật từ `git log`. Với **merge commit**, `^` chỉ parent thứ nhất; nếu muốn đối chiếu parent thứ hai, dùng `^2`. Với **root commit** không có parent, cú pháp `COMMIT^` sẽ không tồn tại; khi đó dùng `git show COMMIT` hoặc phương án phù hợp cho root commit.

### 8.6. So sánh một tệp giữa hai revision

~~~bash
# Tệp đã thay đổi thế nào từ tag phát hành tới main?
git diff v1.4.0 origin/main -- src/coupon.ts

# Chỉ xem danh sách commit tác động đường dẫn đã chọn
git log --oneline origin/main -- src/coupon.ts

# Theo dấu lịch sử tệp khi bị rename (giới hạn theo cơ chế heuristic Git)
git log --follow --oneline -- src/coupon.ts

# In nguyên nội dung của tệp tại từng revision, không checkout
git show v1.4.0:src/coupon.ts
git show origin/main:src/coupon.ts
~~~

Đường dẫn nằm sau `--` là **pathspec** giới hạn so sánh hoặc lịch sử theo tệp. Khi đường dẫn chứa dấu cách, đặt trong dấu nháy. Nếu ở revision cũ tệp chưa tồn tại hoặc đã đổi tên, `git show REV:path` có thể lỗi; phải tìm đúng đường dẫn của tệp **ở revision đó**.

### 8.7. So sánh nội dung đang sửa nhưng chưa commit

~~~bash
# File đang làm việc so với vùng staging/index
git diff -- src/coupon.ts

# Những thay đổi đã git add, so với HEAD
git diff --cached -- src/coupon.ts

# Tóm tắt đường dẫn thay đổi
git status --short
~~~

Các lệnh này là **so sánh local**, khác với so sánh commit/branch đã push trên Bitbucket. Nếu teammate không thấy thay đổi trên Bitbucket, có thể là thay đổi **chưa commit hoặc chưa push** lên remote.

## 9. So sánh qua pull request và code review

Khi một feature đã sẵn sàng review:

1. Tạo PR với **Source = feature/coupon**, **Destination = main**.
2. Mở PR trong **Pull requests**.
3. Chọn **Files changed** để duyệt diff theo từng tệp, xem file tree và thay đổi dòng.
4. Chọn **Commits** để xem các commit thuộc PR; có thể xem một commit hoặc một phạm vi commit nếu giao diện hỗ trợ.
5. Đánh dấu chỗ cần sửa bằng **inline comment** hoặc task theo quy trình nhóm.
6. Kiểm tra reviewer, **build status/Pipelines**, branch restrictions và **merge checks** trước khi xem xét merge.

Tài liệu Bitbucket Cloud mô tả **Files changed** cho phép lọc toàn bộ thay đổi, thay đổi kể từ lần review trước hoặc chọn commit/phạm vi commit từ danh sách. Vì vậy, khi hai reviewer thấy diff khác nhau, hãy kiểm tra **bộ lọc diff** và revision đã chọn trước khi cho rằng Git history khác nhau.

**So sánh branch trước PR** giúp tác giả tự kiểm tra; **so sánh trong PR** còn gắn với bình luận review, trạng thái phê duyệt và các điều kiện merge. Diff trông hợp lý chưa đủ để kết luận PR được phép merge.

### Khi main tiến lên sau lúc tạo feature

Giả sử commit C mới được đẩy lên main sau khi feature tách tại B. Diff PR thường mô tả thay đổi **từ merge base B đến đầu feature E**. Nếu main đã nhận code tương tự qua cherry-pick hoặc squash, PR vẫn có thể hiển thị thay đổi tưởng như đã được merge do quan hệ lịch sử commit không ghi nhận chúng cùng ancestry. Hãy kiểm tra các commit/review thực tế và kết quả merge, tránh suy diễn từ số dòng diff.

Các thao tác **merge, rebase, force push** làm thay đổi lịch sử hoặc cập nhật nhánh, nên cần tuân theo chính sách Git/PR của nhóm. Chỉ xem diff thì không cần thực hiện chúng.

## 10. Những giới hạn và trường hợp dễ đọc sai

### 10.1. Diff quá lớn hoặc không hiển thị

Bitbucket Cloud đặt giới hạn khi hiển thị diff trong PR; tài liệu Atlassian hiện liệt kê các ngưỡng ví dụ:

- Một file diff tối đa **2.000 dòng thay đổi** hoặc khoảng **100 KB dữ liệu diff thô**.
- Toàn bộ diff tối đa **8.000 dòng thay đổi**.
- Tối đa **200 tệp** trong một diff.

Khi chạm giới hạn, giao diện có thể chuyển sang **tải từng tệp**, ẩn bớt hoặc không hiển thị nội dung. Có thể dùng **Files changed → Settings → Load files → Individually** theo giao diện hiện hành, hoặc lấy diff qua bản clone Git đầy đủ. Đây là **giới hạn hiển thị**, không mặc nhiên là Git đã mất commit hay thiếu file.

### 10.2. Tệp binary, LFS và generated files

- Ảnh hoặc file binary thường không có diff dòng văn bản hữu ích. Kiểm tra kích thước, tên, hash hoặc quy trình review artifact tương ứng.
- Với Git LFS, Git tree chứa **pointer file**; cần bảo đảm đã tải đúng object LFS để xem nội dung thật khi cần.
- File được sinh tự động hoặc vendor code có thể làm diff rất dài. Tách PR theo mục đích, sử dụng cơ chế lọc/loại trừ hiển thị nếu được quản trị viên cho phép, nhưng không bỏ qua review security có liên quan.
- Một tệp chỉ đổi **file mode** (ví dụ từ `100644` sang `100755`) có thể xuất hiện trong diff dù nội dung dòng không đổi. Dùng `git show SHA` để xem metadata thay đổi.

### 10.3. Đổi tên và lịch sử tệp

Git không lưu “rename” như một đối tượng độc lập trong commit; trình xem thường **suy luận** rename từ độ giống nhau của nội dung và đường dẫn. Khi diff không hiển thị rename hoặc lịch sử tệp bị đứt quãng:

~~~bash
git log --follow --oneline -- path/to/new-name.ts
git diff --find-renames OLD_COMMIT NEW_COMMIT -- path/to/
~~~

`--follow` theo dấu rename của **một tệp** trong lịch sử, nhưng không đảm bảo bắt mọi lần đổi tên khi nội dung thay đổi quá nhiều. **Bitbucket Cloud** có giới hạn về file history qua rename được Atlassian ghi nhận; dùng Git CLI để kiểm tra lịch sử đầy đủ hơn khi cần.

### 10.4. Whitespace, encoding và thứ tự dòng

Một diff có thể trông như mọi dòng đều thay đổi khi tệp đổi từ CRLF sang LF, thay đổi indent hoặc encoding. Kiểm tra:

~~~bash
# Bỏ qua thay đổi khoảng trắng khi phân tích nguyên nhân
git diff -w origin/main origin/feature/coupon -- src/coupon.ts

# Xem thay đổi theo từ, hữu ích với tài liệu/text
git diff --word-diff=plain origin/main origin/feature/coupon -- README.md

# Cảnh báo whitespace lỗi trong diff
git diff --check origin/main origin/feature/coupon
~~~

`-w` chỉ là **cách xem**, không thay đổi nội dung hay bỏ qua lỗi logic. Khi code phụ thuộc khoảng trắng (ví dụ YAML, Python), không được xem diff đã ẩn whitespace là bằng chứng hai phiên bản tương đương.

### 10.5. PR bị squash và kết quả so sánh khác kỳ vọng

Squash merge có thể tạo **một commit mới** trên nhánh đích thay vì giữ nguyên SHA của các commit nguồn. Khi so sánh theo ancestry, một số commit trên feature vẫn có vẻ là “chưa thuộc main” dù thay đổi tương ứng đã có trong nội dung main. Để kiểm tra:

1. So sánh **snapshot thực tế**: `git diff main feature`.
2. So sánh **topic diff** của feature: `git diff main...feature`.
3. Kiểm tra commit graph và lịch sử squash/merge trong PR.
4. Chạy kiểm thử, không kết luận chỉ từ SHA hoặc số commit ahead/behind.

## 11. Quy trình nhóm trước merge và phát hành

| Giai đoạn | So sánh cần thực hiện | Kết quả mong muốn |
| --- | --- | --- |
| Bắt đầu feature | So sánh source với `main`, kiểm tra điểm tách nhánh | Nắm baseline |
| Trước khi mở PR | `git diff main...feature`, `git log main..feature` | Chỉ có file/commit thuộc phạm vi công việc |
| Review PR | Files changed + Commits + comment/task | Thay đổi được giải thích, reviewer hiểu tác động |
| Trước merge | Diff hiện tại, trạng thái branch, Pipelines/CI, merge checks | Không bỏ sót conflict hoặc test lỗi |
| Trước release | So sánh tag release trước và tag/revision dự kiến | Xác định mã sẽ phát hành và thay đổi nhạy cảm |
| Điều tra lỗi | So sánh commit/tag tốt và lỗi, file history | Thu hẹp commit hoặc thay đổi cần kiểm tra |

**Rà soát nội dung bảo mật:** Diff có thể tiết lộ secret từng bị commit rồi xóa. Không chia sẻ patch của repo private ra công cụ công khai khi chưa được phép; nếu phát hiện credential trong commit, xử lý theo quy trình thu hồi/rotate secret. Git history có thể vẫn lưu nội dung dù dòng đã bị xóa ở commit mới.

## 12. Thực hành từng bước: xem PR của checkout-api

**Tình huống:** đội phát triển có `main` và `feature/coupon`. Commit đầu tiên trên feature tạo `src/coupon.ts`, commit thứ hai thêm test, trong khi main nhận một commit cập nhật cấu hình CI. Nhóm muốn review trước khi merge vào main.

### Bước A — Xem trên Bitbucket Cloud

1. Mở repository `checkout-api` trong workspace có quyền đọc.
2. Chọn **Branches → feature/coupon → Compare**, chọn **main**.
3. Ghi lại số commit riêng phía feature, file đổi, loại thay đổi và phạm vi diff.
4. Mở các commit để phân biệt commit tạo logic coupon với commit bổ sung test.
5. Mở PR `feature/coupon → main`. Ở **Files changed**, kiểm tra code, test và các file bị tác động; ở **Commits**, kiểm tra lịch sử.
6. Đối chiếu build trạng thái Pipelines và merge checks; không merge nếu kiểm tra chưa đạt theo chính sách.

### Bước B — Đối chiếu bằng Git

~~~bash
git fetch origin

# Xem lịch sử của hai nhánh
git log --oneline --graph --decorate origin/main origin/feature/coupon

# Tìm mốc chung
git merge-base origin/main origin/feature/coupon

# Commit riêng của feature
git log --oneline origin/main..origin/feature/coupon

# Những file bị feature thay đổi kể từ điểm tách nhánh
git diff --name-status origin/main...origin/feature/coupon

# Nội dung cụ thể của file coupon trên feature so với merge base
git diff origin/main...origin/feature/coupon -- src/coupon.ts

# So sánh trực tiếp hai đầu nhánh
git diff --stat origin/main origin/feature/coupon
~~~

### Bước C — Ghi kết quả review

Mẫu biên bản ngắn:

~~~text
Repository: checkout-api
Source: feature/coupon
Destination: main
Merge base: <SHA thực tế>
Commit riêng của feature: <danh sách SHA>
Tệp thay đổi: <danh sách và trạng thái>
Rủi ro: validation mã giảm giá, làm tròn tiền, cấu hình CI
Kiểm thử: unit test + integration test / trạng thái Pipelines
Kết luận review: approve / yêu cầu sửa / chưa đủ thông tin
~~~

Người review chỉ approve khi hiểu diff, tác động nghiệp vụ và trạng thái kiểm thử. **SHA, số dòng hoặc nút Compare không thay cho đánh giá chất lượng code.**

## 13. Bài tập vận dụng

Cho lịch sử:

~~~text
P --- Q --- R --- S     (main)
       \
        T --- U         (feature/invoice)
~~~

Commit `R` sửa cấu hình CI; `S` sửa README; `T` thay `src/invoice.ts`; `U` bổ sung `tests/invoice.test.ts`.

**Yêu cầu:**

1. Xác định merge base của hai nhánh.
2. Với `git diff main feature/invoice`, thay đổi của `R` và `S` có thể góp phần làm khác biệt giữa hai snapshot không?
3. `git diff main...feature/invoice` cho biết thay đổi nào?
4. `git log main..feature/invoice` liệt kê những commit nào?
5. `git log main...feature/invoice` liệt kê những commit nào?
6. Muốn xem nội dung `src/invoice.ts` ở commit `T` thì dùng lệnh nào?
7. Nếu PR hiển thị “không có thay đổi” nhưng log có commit riêng, hãy nêu hai khả năng cần kiểm tra.

**Gợi ý đáp án:**

1. **Q**.
2. **Có.** Diff hai đầu nhánh so sánh snapshot ở S với U; các thay đổi chỉ có ở main tạo khác biệt giữa hai đầu nhánh.
3. So sánh snapshot **Q với U**, tập trung nội dung feature kể từ điểm chung.
4. **T, U**.
5. **R, S, T, U** (symmetric difference).
6. `git show T:src/invoice.ts` nếu đường dẫn có tồn tại tại T.
7. Các commit thay đổi nội dung rồi hoàn tác hoặc đã được tích hợp bằng một commit SHA khác (cherry-pick/squash); ngoài ra cần kiểm tra **bộ lọc/revision** trong giao diện.

## 14. Lỗi thường gặp và cách xử lý

| Hiện tượng | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Không thấy nhánh feature trong Bitbucket | Nhánh chưa push, chọn sai repository/fork hoặc thiếu quyền | `git branch -a`, `git remote -v`; xác minh remote đúng |
| `unknown revision` khi dùng `origin/feature` | Chưa fetch, tên nhánh sai hoặc chưa có ref remote | `git fetch origin` và kiểm tra `git branch -r` |
| Diff khác với PR | So sánh **hai đầu nhánh** thay vì merge-base diff, chiều A/B khác hoặc PR filter khác | Dùng `git diff main...feature` và kiểm tra source/destination |
| Diff rỗng nhưng commit list không rỗng | Patch được hoàn tác, squash/cherry-pick hoặc các đầu nhánh cho cùng nội dung | Kiểm tra `git log --graph` và `git diff A B` |
| Tệp không có lịch sử cũ | Đã đổi tên tệp hoặc đang ở branch/revision không phù hợp | `git log --follow -- path` và kiểm tra đường dẫn cũ |
| Diff quá lớn, nội dung bị ẩn | Giới hạn hiển thị Cloud hoặc file binary/LFS | Tải từng tệp, so sánh bằng Git CLI, cân nhắc tách PR |
| Tệp hiển thị thay đổi nhưng không khác dòng | Thay đổi file mode hoặc whitespace bị ẩn | `git show SHA`, `git diff --summary`, kiểm tra tùy chọn whitespace |
| `fatal: bad revision` khi so sánh với `COMMIT^` | Commit không có parent hoặc SHA sai | Kiểm tra commit bằng `git show`, tránh dùng parent của root commit |
| Không thấy diff của file sau đổi tên | File path tại revision cũ khác hoặc rename detection chưa nhận diện | Dùng path cũ đúng revision, `--find-renames`, `git log --follow` |
| Reviewer không thể approve/merge | Thiếu quyền, merge checks hoặc CI chưa đạt | Kiểm tra quyền PR, reviewer, branch permissions và build status |

## 15. Ghi nhớ và tài liệu tham khảo

- **Commit diff** trả lời “commit này thay đổi gì”; **snapshot diff** trả lời “hai trạng thái mã khác nhau thế nào”; **three-dot diff** trả lời “source đã thay đổi gì kể từ mốc chung”.
- Với `git diff`, **`A..B`** so sánh hai snapshot, còn **`A...B`** so sánh **merge base → B**.
- Với `git log`, **`A..B`** là commit chỉ có phía B; **`A...B`** là commit riêng của một trong hai phía.
- Bitbucket Cloud có **Branches → Compare**, **Commits**, **Source** và PR **Files changed/Commits**; Data Center có trang **Compare** với branch/tag/commit selectors.
- Khi giới hạn giao diện hoặc rename làm lịch sử tệp khó theo dõi, dùng Git CLI để xác minh; không thay đổi Git history chỉ để xem diff.
- Diff là một phần của review. Quyền, reviewer, build status, branch restrictions và merge checks vẫn cần được thực thi trước khi merge.

Nguồn chính thức để đối chiếu khi thực hành:

1. [Atlassian Bitbucket Cloud — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/) — hướng dẫn **Branches → Compare**, phần Diff/Commits và chiều so sánh.
2. [Atlassian Bitbucket Cloud — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/) — duyệt **Source**, file Diff/History và commit.
3. [Atlassian Bitbucket Cloud — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — **Files changed**, bộ lọc diff và bình luận code review.
4. [Atlassian Bitbucket Cloud — Limits for viewing content and diffs](https://support.atlassian.com/bitbucket-cloud/docs/limits-for-viewing-content-and-diffs/) — giới hạn hiển thị diff/PR.
5. [Atlassian Bitbucket Cloud — File history after migration or renames](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-commits-full-history-does-not-appear-after-migration-to-cloud/) — lý do file history có thể thiếu khi đổi tên.
6. [Atlassian Bitbucket Cloud — Why PR diff shows files already merged](https://support.atlassian.com/bitbucket-cloud/kb/why-pull-request-diff-shows-files-that-were-already-merged-in-destination-branch/) — topic diff và squash merge.
7. [Atlassian Bitbucket Data Center — Compare branches, tags, and commits](https://confluence.atlassian.com/bitbucketserver104/compare-branches-tags-and-commits-1822591296.html) — Source/Destination, two-dot và three-dot.
8. [Git — git-diff](https://git-scm.com/docs/git-diff), [git-log](https://git-scm.com/docs/git-log), [git-show](https://git-scm.com/docs/git-show), [git-merge-base](https://git-scm.com/docs/git-merge-base) — ngữ nghĩa lệnh Git.

*Lưu ý:* Giao diện và giới hạn có thể khác giữa phiên bản Bitbucket Cloud/Data Center, gói dịch vụ và thiết lập repository. Nội dung biên soạn theo tài liệu Atlassian/Git tra cứu **tháng 12/2026**; khi triển khai, hãy xác nhận tên menu và hành vi trên hệ thống thực tế.
