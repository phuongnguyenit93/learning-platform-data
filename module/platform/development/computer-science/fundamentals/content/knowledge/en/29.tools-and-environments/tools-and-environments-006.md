# Nhánh, hợp nhất, xung đột và cộng tác qua bản thay đổi

Trong phát triển phần mềm, nhiều người thường cùng sửa một hệ thống: một người bổ sung chức năng, người khác sửa lỗi, người thứ ba cải thiện kiểm thử. Nếu tất cả cùng sửa trực tiếp trên một phiên bản duy nhất mà không có cách theo dõi, rất khó biết ai thay đổi điều gì, vì sao thay đổi và làm thế nào để kết hợp công việc mà vẫn giữ chương trình đúng. **Hệ thống quản lý phiên bản**, tiêu biểu là Git, giải quyết bài toán này bằng lịch sử các bản thay đổi (commit), nhánh (branch) và cơ chế hợp nhất (merge).

Bài học thuộc chương **Công cụ và môi trường** trong nền tảng **COMPUTER_SCIENCE_FUNDAMENTALS**. Ngoài việc học lệnh Git, mục tiêu là hiểu các khái niệm khoa học máy tính đứng sau chúng: trạng thái, tham chiếu, đồ thị lịch sử, phép kết hợp thay đổi, tính nhất quán và kiểm chứng hành vi chương trình.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích commit, branch, HEAD, nhánh theo dõi từ xa và quan hệ tổ tiên trong lịch sử Git.
- Tạo nhánh, thực hiện commit, xem sự khác biệt và hợp nhất công việc một cách có kiểm soát.
- Phân biệt hợp nhất tiến thẳng (fast-forward) với hợp nhất tạo merge commit.
- Nhận diện, phân tích và giải quyết xung đột cả ở mức văn bản lẫn ý nghĩa chương trình.
- Thực hiện quy trình cộng tác qua pull request/merge request, code review và kiểm thử.
- Chọn giữa merge, rebase và squash theo mục tiêu và quy ước nhóm.

## 2. Mô hình nền tảng: commit, nhánh và đồ thị lịch sử

### 2.1. Commit là ảnh chụp có liên kết lịch sử

Git lưu các trạng thái dự án thành các **commit**. Mỗi commit mô tả một trạng thái của cây tệp, có thông điệp, thông tin tác giả và tham chiếu đến commit cha (trừ commit gốc). Trong phần lớn trường hợp, commit có một cha; merge commit thường có từ hai cha. Vì mỗi commit có thể liên kết đến những commit đi trước, lịch sử tạo thành một **đồ thị có hướng không chu trình** (DAG).

Một commit là một đơn vị lịch sử có định danh bằng hàm băm. Thay đổi nội dung hoặc lịch sử cha sẽ tạo định danh commit mới. Đây là lý do rebase có thể viết lại lịch sử commit, dù nội dung chương trình cuối cùng trông giống nhau.

### 2.2. Nhánh là tham chiếu có thể di chuyển

Một **branch** trong Git về cơ bản là tên trỏ tới một commit. Khi tạo commit mới trên nhánh đang làm việc, tham chiếu của nhánh tiến tới commit mới. Tạo nhánh không đồng nghĩa với sao chép toàn bộ thư mục dự án thành một bản độc lập.

Ví dụ:

```text
          C                 (main)
         /
A ------ B
         \
          D ------ E        (feature/search)
```

Hai nhánh cùng có lịch sử chung tại `B`. Sau đó, `main` có commit `C`, còn `feature/search` có các commit `D` và `E`. Ta gọi `B` là **tổ tiên chung** (common ancestor), và trong tình huống này cũng là điểm hợp nhất cơ sở (merge base).

**HEAD** là tham chiếu cho biết vị trí hiện được checkout; thông thường HEAD trỏ tới nhánh hiện tại. **Working tree** là các tệp đang thấy trên đĩa, còn **staging area** (index) là tập thay đổi được chọn để đưa vào commit kế tiếp. Phân biệt ba lớp này giúp tránh hiểu lầm rằng “sửa tệp” đồng nghĩa với “đã commit”.

| Khái niệm | Ý nghĩa thực hành |
| --- | --- |
| Working tree | Nội dung tệp đang chỉnh sửa; có thể chứa thay đổi chưa staging. |
| Staging area | Nội dung dự kiến đưa vào commit tiếp theo. |
| Commit | Trạng thái được ghi lại trong lịch sử, kèm liên kết đến cha. |
| Branch | Tên tham chiếu trỏ tới commit đầu nhánh. |
| HEAD | Vị trí Git coi là đang checkout. |
| `origin/main` | Tham chiếu theo dõi nhánh `main` trên remote `origin`, được cập nhật khi fetch. |

> Git là hệ thống quản lý phiên bản phân tán: mỗi bản clone thường có lịch sử commit cục bộ. GitHub, GitLab hoặc nền tảng tương tự cung cấp nơi lưu trữ chung và quy trình review; chúng không phải là bản thân Git.

## 3. Làm việc trên một nhánh riêng

Giả sử nhóm đang phát triển hệ thống đặt hàng và cần bổ sung chức năng tìm kiếm. Với một repository đã clone, quy trình cơ bản có thể là:

```bash
# Xem trạng thái trước khi chuyển nhánh.
git status

# Lấy thông tin mới từ remote và cập nhật main bằng fast-forward.
git fetch origin
git switch main
git merge --ff-only origin/main

# Tạo nhánh mới từ main hiện tại.
git switch -c feature/search

# Sau khi chỉnh sửa và kiểm tra các tệp:
git diff
git add src/search.py tests/test_search.py
git diff --cached
git commit -m "Add product search"

# Đẩy nhánh lên remote để chia sẻ.
git push -u origin feature/search
```

Trong ví dụ, các đường dẫn `src/search.py` và `tests/test_search.py` là minh họa, cần thay bằng tệp thực tế. `git diff` xem thay đổi chưa staging; `git diff --cached` xem thay đổi đã staging. Tùy công cụ và phiên bản, lệnh `git switch` có thể thay bằng `git checkout`, nhưng `switch` diễn đạt rõ hơn mục đích đổi nhánh.

Một vài nguyên tắc hữu ích:

1. Mỗi nhánh nên phục vụ một mục tiêu rõ, chẳng hạn `feature/search` hoặc `fix/empty-cart`.
2. Commit thay đổi tương đối nhỏ, có ý nghĩa và thông điệp nêu được kết quả.
3. Không đưa khóa bí mật, mật khẩu, tệp sinh tự động không cần thiết hoặc dữ liệu riêng tư vào commit.
4. Kiểm tra `git status` trước khi chuyển nhánh hoặc hợp nhất. Nếu có sửa đổi dở dang, hãy commit hợp lý hoặc cất tạm bằng `git stash` sau khi hiểu tác động của nó.

Tên nhánh và tần suất commit là quy ước phối hợp; Git không bắt buộc mọi nhóm dùng cùng một cách đặt tên.

## 4. Hợp nhất các nhánh diễn ra như thế nào?

**Merge** là thao tác kết hợp lịch sử và nội dung từ nhánh nguồn vào nhánh đang checkout. Khi chạy `git merge feature/search` trên `main`, mục đích là đưa các thay đổi của `feature/search` vào `main`.

### 4.1. Fast-forward merge

Nếu `main` chưa có commit riêng kể từ khi tạo nhánh tính năng, Git có thể chỉ cần di chuyển con trỏ `main` về commit mới nhất của nhánh tính năng:

```text
Trước:
A --- B                  (main)
       \
        C --- D          (feature/search)

Sau fast-forward:
A --- B --- C --- D      (main, feature/search)
```

Không cần tạo merge commit mới vì commit cũ của `main` đã là tổ tiên của commit đích. Có thể yêu cầu kiểu hợp nhất này bằng:

```bash
git switch main
git merge --ff-only feature/search
```

Lệnh `--ff-only` sẽ dừng nếu hai nhánh đã phân kỳ, thay vì tự tạo merge commit. Điều này hữu ích khi nhóm muốn lịch sử tuyến tính và yêu cầu đồng bộ trước khi tích hợp.

### 4.2. Three-way merge và merge commit

Nếu cả hai nhánh đều có commit mới, Git phải kết hợp ba trạng thái: **tổ tiên chung**, đầu nhánh hiện tại và đầu nhánh muốn hợp nhất. Khi hợp nhất thành công theo cách thông thường, Git tạo **merge commit** có hai cha:

```text
          C ---------- M        (main sau merge)
         /            /
A ------ B           /
         \          /
          D ------- E            (feature/search)
```

`M` chứa trạng thái sau khi tích hợp thay đổi và ghi nhận cả hai nhánh lịch sử. Ví dụ:

```bash
git switch main
git merge feature/search
git log --oneline --graph --decorate --all
```

Nếu nhóm muốn giữ dấu mốc hợp nhất ngay cả khi có thể fast-forward, có thể dùng `git merge --no-ff feature/search`. Việc chọn có lưu merge commit hay không thuộc chính sách lịch sử của dự án.

### 4.3. Khi nào merge tự động thành công?

Git có thể tự tích hợp khi các thay đổi không xung đột theo cơ chế hợp nhất của nó. Chẳng hạn, một nhánh thêm bộ kiểm thử mới, nhánh kia sửa tài liệu ở tệp khác: thông thường có thể tự hợp nhất.

Tuy nhiên, **merge thành công không bảo đảm phần mềm đúng**. Hai nhánh có thể sửa hai tệp khác nhau nhưng tạo ra lỗi logic, thay đổi hợp đồng API không tương thích hoặc làm hỏng một giả định trong hệ thống. Vì vậy, kiểm thử sau merge vẫn bắt buộc theo quy trình chất lượng của nhóm.

## 5. Xung đột: khi Git không thể tự chọn kết quả

**Merge conflict** xuất hiện khi Git không thể tự tạo kết quả hợp nhất hợp lệ, điển hình là hai nhánh thay đổi cùng vùng nội dung theo những cách không thể kết hợp tự động. Xung đột cũng có thể xảy ra với tệp bị xóa ở một nhánh và chỉnh sửa ở nhánh khác, đổi tên tệp, hoặc tệp nhị phân.

Ví dụ, cùng từ một hàm tính phí vận chuyển ban đầu:

```python
def shipping_fee(total):
    return 30_000
```

Nhánh `feature/free-shipping` thêm quy tắc miễn phí cho đơn hàng từ 500.000 đồng. Nhánh `feature/express-shipping` thêm giao hàng nhanh có phí 60.000 đồng. Khi hợp nhất, Git có thể để lại các dấu phân cách trong vùng chưa phân giải, chẳng hạn:

```python
<<<<<<< HEAD
    if total >= 500_000:
        return 0
    return 30_000
=======
    return 60_000 if express else 30_000
>>>>>>> feature/express-shipping
```

Trong phép merge thông thường, `HEAD` chỉ phía nhánh đang checkout; phần sau `=======` đại diện cho phía đang được đưa vào. Đây là đoạn minh họa cho **thân hàm** bị xung đột; chữ ký hàm cũng cần được kiểm tra để có tham số `express` phù hợp. Những dấu `<<<<<<<`, `=======`, `>>>>>>>` không phải mã Python hợp lệ và phải được xử lý trước khi hoàn tất merge.

### 5.1. Giải quyết bằng ngữ nghĩa, không chỉ xóa dấu xung đột

Không thể quyết định chọn một bên chỉ vì mã của bên đó ngắn hơn. Hai yêu cầu nghiệp vụ đều có giá trị. Giả sử nhóm thống nhất rằng giao hàng nhanh **không** được hưởng miễn phí, phiên bản đã kết hợp có thể là:

```python
def shipping_fee(total, express=False):
    if express:
        return 60_000
    if total >= 500_000:
        return 0
    return 30_000
```

Sau khi sửa, cần chứng minh rằng các trường hợp quan trọng vẫn hoạt động:

```python
assert shipping_fee(100_000) == 30_000
assert shipping_fee(500_000) == 0
assert shipping_fee(600_000, express=True) == 60_000
```

Nếu yêu cầu kinh doanh quy định đơn hàng lớn vẫn được miễn phí cả khi giao nhanh, kết quả sẽ khác. **Người giải quyết xung đột phải hiểu ý định của cả hai bản thay đổi** và xác nhận quy tắc với người liên quan khi cần.

### 5.2. Quy trình xử lý xung đột an toàn

Giả sử đang ở nhánh `feature/free-shipping` và chạy merge từ nhánh `feature/express-shipping`:

```bash
git switch feature/free-shipping
git merge feature/express-shipping

# Nếu Git báo conflict:
git status
git diff

# Mở các tệp đang conflict, sửa thành kết quả cuối cùng,
# xóa các conflict marker và kiểm thử chương trình.
git add src/shipping.py
git diff --cached
git diff --check
git commit
```

Khi xảy ra xung đột, `git status` cho biết tệp nào chưa được giải quyết. `git add` đánh dấu một tệp là đã được giải quyết sau khi chỉnh sửa; khi tất cả xung đột đã được xử lý, `git commit` hoàn tất merge. Trước lúc commit, kiểm tra thêm rằng không còn dấu conflict marker và không vô tình xóa logic hợp lệ của đồng đội.

Nếu quyết định bỏ phép hợp nhất đang diễn ra, thường có thể dùng `git merge --abort`. Nên bắt đầu merge từ working tree sạch để thao tác quay lại an toàn hơn. Với xung đột phức tạp, công cụ so sánh ba phía (base, ours, theirs) giúp nhìn được cả nguồn gốc và hai phương án thay đổi.

### 5.3. Xung đột văn bản khác xung đột ngữ nghĩa

| Trường hợp | Git có thể báo conflict? | Việc nhóm cần làm |
| --- | --- | --- |
| Hai người sửa cùng biểu thức theo hai hướng khác nhau | Thường có | Chọn hoặc kết hợp quy tắc đúng, kiểm thử. |
| Một người đổi kiểu dữ liệu trả về, người khác sửa bên gọi ở tệp khác | Có thể không | Kiểm thử tích hợp, kiểm tra hợp đồng API. |
| Hai nhánh cùng thêm chức năng có tên trùng | Tùy cấu trúc thay đổi | Xác định thiết kế cuối và tránh chức năng trùng. |
| Một nhánh sửa tệp, nhánh kia xóa tệp | Có thể có | Quyết định tệp có còn cần thiết không. |
| Hai nhánh thay đổi tệp nhị phân | Có thể có | Dùng công cụ phù hợp hoặc thống nhất giữ phiên bản nào. |

Xung đột mà Git phát hiện là tín hiệu kỹ thuật về việc kết hợp dữ liệu; xung đột ngữ nghĩa là vấn đề về hành vi và yêu cầu phần mềm, có thể tồn tại dù merge không báo lỗi.

## 6. Merge, rebase và squash khác nhau ở đâu?

`git rebase` đặt lại các commit của nhánh hiện tại lên một điểm nền mới, bằng cách áp dụng lại chuỗi thay đổi. Việc này thường tạo **commit mới với hash mới**, khiến lịch sử trông tuyến tính hơn. `squash` gộp nhiều commit thành một thay đổi tích hợp; nhiều nền tảng hỗ trợ squash khi merge pull request.

| Cách tích hợp | Đặc điểm lịch sử | Phù hợp khi |
| --- | --- | --- |
| Fast-forward merge | Di chuyển con trỏ, không có merge commit mới. | Nhánh đích chưa phân kỳ; nhóm muốn lịch sử đơn giản. |
| Merge commit | Giữ hai tuyến lịch sử và điểm tích hợp có hai cha. | Muốn bảo toàn các mốc cộng tác hoặc lịch sử phân nhánh. |
| Rebase rồi merge | Tái tạo commit của nhánh tính năng trên nền mới. | Muốn lịch sử tuyến tính trước khi hợp nhất. |
| Squash merge | Đưa nhiều commit thay đổi thành một commit trên nhánh đích. | Muốn mỗi pull request là một đơn vị lịch sử dễ đọc. |

Ví dụ cập nhật nhánh tính năng theo `main`:

```bash
git fetch origin
git switch feature/search
git rebase origin/main

# Nếu xảy ra conflict trong rebase:
# sửa tệp, git add tệp đã giải quyết, rồi:
git rebase --continue

# Hoặc bỏ toàn bộ rebase đang thực hiện:
git rebase --abort
```

Chỉ chạy `--continue` khi Git đã dừng vì xung đột và việc sửa đã hoàn tất. Đối với nhánh đã được nhiều người cùng sử dụng, cần phối hợp trước khi rebase vì commit đã công bố có thể bị thay bằng commit mang hash mới. Không tùy tiện force push lịch sử mới lên nhánh dùng chung.

**Merge và rebase có thể đạt cùng nội dung cuối nhưng tạo lịch sử khác nhau.** Không có chiến lược nào luôn tốt nhất cho mọi dự án; điều quan trọng là cả nhóm thống nhất cách tích hợp và có khả năng truy vết thay đổi.

## 7. Cộng tác qua pull request và bản thay đổi có thể review

Trong Git, `git diff` thể hiện chênh lệch giữa hai trạng thái. Trên các nền tảng lưu trữ repository, **pull request (PR)** hoặc **merge request (MR)** biến bản thay đổi đó thành một đơn vị thảo luận: có mô tả mục đích, diff, bình luận theo dòng, kết quả kiểm thử và quyết định tích hợp.

Một quy trình nhóm phổ biến:

1. **Cập nhật nền và tạo nhánh** từ phiên bản ổn định của `main`; xác định vấn đề hoặc yêu cầu mà nhánh sẽ giải quyết.
2. **Sửa mã và kiểm tra tại máy**: chạy kiểm thử liên quan, xem diff, tránh thêm tệp không thuộc phạm vi công việc.
3. **Đẩy nhánh và mở PR/MR** với tiêu đề, bối cảnh, tác động, cách thử và những điểm cần người review chú ý.
4. **Review và phản hồi**: kiểm tra hành vi, thiết kế, bảo mật, trường hợp biên; sửa theo phản hồi và đẩy commit bổ sung lên nhánh.
5. **Tự động kiểm tra (CI)**: build, lint, unit test và kiểm thử tích hợp tùy cấu hình dự án; xử lý những lỗi liên quan.
6. **Cập nhật theo nhánh đích nếu cần**, xử lý conflict và kiểm thử lại phiên bản kết hợp.
7. **Hợp nhất theo chính sách nhóm**, xác nhận trạng thái nhánh đích, rồi dọn nhánh tính năng khi phù hợp.

Nếu PR đang mở mà `main` xuất hiện commit mới, một cách cập nhật nhánh tính năng bằng merge là:

```bash
git fetch origin
git switch feature/search
git merge origin/main

# Sau khi xử lý conflict (nếu có), chạy kiểm thử rồi:
git push origin feature/search
```

Lưu ý: `git fetch` chỉ lấy thông tin và đối tượng mới từ remote; nó không tự thay đổi nội dung nhánh làm việc. `git pull` về cơ bản thực hiện fetch rồi tích hợp theo cấu hình (merge hoặc rebase). Việc hiểu sự khác biệt này giúp kiểm soát thời điểm có thể phát sinh conflict.

### 7.1. Reviewer cần xem gì?

Một review tốt không chỉ xét định dạng mã. Cần đặt câu hỏi: thay đổi có giải quyết đúng yêu cầu không, ảnh hưởng đường chạy cũ ra sao, trường hợp lỗi được xử lý thế nào, và thử nghiệm có đủ khả năng phát hiện hồi quy không? Với thay đổi cơ sở dữ liệu hoặc API, cần kiểm tra tương thích ngược, migration và thứ tự triển khai. Một review có giá trị còn đánh giá độ dễ hiểu và khả năng bảo trì của giải pháp.

Để review hiệu quả, PR nên có phạm vi tập trung. Một PR chứa cùng lúc nâng cấp lớn, đổi tên hàng loạt và thêm chức năng thường khó xác định đâu là lỗi nghiệp vụ mới xuất hiện.

### 7.2. Kiểm soát phiên bản chung

Nhóm có thể bảo vệ `main` bằng yêu cầu PR được chấp thuận, CI thành công và cấm push trực tiếp. Đây là **quy tắc của nền tảng/quy trình cộng tác**, không phải tính chất cố định của lệnh `git merge`. Quy tắc cụ thể cần phù hợp với kích thước nhóm và mức độ quan trọng của hệ thống.

## 8. Thói quen giúp giảm xung đột và lỗi tích hợp

- **Chia phạm vi thay đổi rõ ràng:** các tính năng độc lập giúp giảm số vùng nội dung bị nhiều người sửa đồng thời.
- **Trao đổi sớm về giao diện chung:** tên hàm, cấu trúc dữ liệu, hợp đồng API và hành vi nghiệp vụ cần có thỏa thuận trước khi các nhánh phát triển quá xa nhau.
- **Tích hợp thường xuyên:** nhánh sống quá lâu thường khó review và khó hợp nhất hơn vì khoảng cách với nhánh đích tăng lên.
- **Giữ commit có ý nghĩa:** thông điệp và diff dễ đọc giúp xác định nguyên nhân lỗi bằng `git log`, `git blame` và `git bisect` khi phù hợp.
- **Chạy kiểm thử sau khi tích hợp:** ưu tiên những kịch bản giao nhau giữa các tính năng, không chỉ kiểm thử riêng từng nhánh.
- **Kiểm tra trạng thái và lịch sử trước khi thao tác:** dùng `git status`, `git log --graph` và `git diff` để biết chính xác mình đang đứng ở đâu.
- **Hạn chế xử lý xung đột bằng chọn toàn bộ một phía:** lựa chọn `ours` hay `theirs` có thể bỏ sót chức năng; trong ngữ cảnh rebase, cách diễn giải hai phía còn khác với merge thường.

Tình huống quan trọng: hai nhánh cùng cập nhật một kiểu dữ liệu dùng chung, nhưng thay đổi ở hai tệp khác nhau nên Git tự merge thành công. Chỉ khi chạy kiểm thử hoặc chạy thử luồng thực tế mới lộ ra lỗi. Đây là lý do quản lý phiên bản và bảo đảm chất lượng phải phối hợp với nhau.

## 9. Bài thực hành: tạo phân kỳ và giải quyết xung đột

Bài thực hành này có thể làm trên một repository Git mới, không cần tài khoản GitHub hay GitLab.

**Chuẩn bị:** tạo repository rỗng, nhánh `main`, một tệp `shipping.py` có hàm `shipping_fee` trả về 30.000 đồng, rồi commit trạng thái gốc. Nếu Git yêu cầu tên và email tác giả, cấu hình bằng `git config user.name` và `git config user.email` trong repository thực hành.

**Thử nghiệm:**

1. Từ `main`, tạo `feature/free-shipping`. Sửa hàm để trả về 0 khi `total >= 500_000`, rồi commit.
2. Quay lại `main`, tạo `feature/express-shipping`. Thêm tham số `express=False` và phí 60.000 đồng cho giao nhanh, rồi commit.
3. Quay lại `feature/free-shipping` và chạy `git merge feature/express-shipping`. Quan sát `git status` và các vùng conflict nếu Git báo.
4. Kết hợp hai yêu cầu thành hàm đúng quy tắc đã thống nhất ở mục 5; chạy ba phép kiểm tra `assert`; hoàn thành merge.
5. Chạy các lệnh sau để quan sát kết quả và giải thích vì sao lịch sử có hai nhánh cùng một tổ tiên:

```bash
git status
git log --oneline --graph --decorate --all
git diff main...feature/free-shipping
```

Trong lệnh `git diff main...feature/free-shipping`, cú pháp ba dấu chấm của `git diff` so sánh nhánh tính năng với **merge base** của hai nhánh, thường hữu ích để xem thay đổi mà nhánh tính năng đưa vào. Nó khác với việc so sánh trực tiếp hai đầu nhánh bằng `git diff main feature/free-shipping`.

**Tiêu chí hoàn thành:** có thể chỉ ra commit tổ tiên chung, thấy merge commit sau khi giải quyết xung đột, không còn tệp ở trạng thái unmerged, kiểm tra chức năng giao hàng tiêu chuẩn và giao nhanh đều đạt. Nếu Git tự merge mà không tạo conflict do cách chỉnh sửa, hãy chủ động sửa cùng một dòng trên cả hai nhánh rồi thử lại để quan sát dấu conflict marker.

## 10. Tự kiểm tra kiến thức

**Câu 1.** Vì sao tạo branch không cần sao chép toàn bộ lịch sử sang một thư mục mới?

*Gợi ý trả lời:* branch là tên tham chiếu trỏ vào DAG commit đã tồn tại; các nhánh có thể dùng chung cùng những commit tổ tiên.

**Câu 2.** Khi nào Git có thể fast-forward merge?

*Gợi ý trả lời:* khi commit hiện tại của nhánh đích là tổ tiên của commit đầu nhánh nguồn, nên chỉ cần di chuyển tham chiếu mà không phải kết hợp hai tuyến lịch sử đã phân kỳ.

**Câu 3.** Nếu merge chạy thành công và không báo xung đột, đã có thể kết luận chương trình đúng chưa?

*Gợi ý trả lời:* chưa. Git không chứng minh tính đúng đắn của nghiệp vụ; các lỗi tích hợp và xung đột ngữ nghĩa vẫn có thể tồn tại.

**Câu 4.** Tại sao rebase nhánh nhiều người đang cùng sử dụng cần thận trọng?

*Gợi ý trả lời:* rebase có thể tái tạo commit với hash khác, làm lịch sử của nhánh địa phương và nhánh đã công bố không còn khớp.

**Câu 5.** Một PR có kiểm thử tự động thành công còn cần code review không?

*Gợi ý trả lời:* thường vẫn cần. Kiểm thử chỉ bao phủ các trường hợp được mã hóa thành kiểm tra; reviewer còn xem thiết kế, yêu cầu, khả năng bảo trì và những rủi ro chưa có test.

## 11. Ghi nhớ để áp dụng

Branch giúp tách công việc nhưng vẫn chia sẻ lịch sử; merge là quá trình tích hợp các trạng thái dựa trên quan hệ tổ tiên; conflict yêu cầu con người quyết định cách kết hợp khi Git không thể tự chọn. PR/MR biến thay đổi kỹ thuật thành quy trình cộng tác có mô tả, thảo luận, kiểm thử và trách nhiệm review. Người dùng Git hiệu quả luôn kiểm tra cả **lịch sử thay đổi** lẫn **hành vi cuối cùng của phần mềm**.
