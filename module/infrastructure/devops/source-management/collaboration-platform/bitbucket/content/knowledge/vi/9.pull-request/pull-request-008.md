# Cập nhật pull request bằng commit mới và thay đổi nhánh đích trong Bitbucket Cloud

> **Chương:** Pull request  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Quản lý một **pull request (PR) đang mở** trên **Bitbucket Cloud** khi cần bổ sung commit, giải quyết phản hồi reviewer hoặc đổi **destination branch**. Ví dụ workspace, repository, nhánh và số PR trong bài đều là dữ liệu giả định.

Một lập trình viên mở PR từ `feature/payment-timeout` vào `develop`. Reviewer yêu cầu thêm kiểm thử và xử lý timeout ở một trường hợp biên. Sau khi bổ sung commit, lập trình viên cần cập nhật **chính PR đó** để reviewer xem thay đổi mới, chứ không tạo PR khác cho cùng nhánh. Sau đó trưởng nhóm quyết định tính năng phải đưa vào `release/2.1` thay vì `develop`. Việc **đổi nhánh đích** thay đổi phạm vi so sánh mã, khả năng merge và các quy tắc phê duyệt; không thể coi là thay đổi một nhãn hiển thị đơn thuần.

Bài học hướng dẫn hai luồng tác nghiệp khác nhau nhưng thường đi cùng nhau: **(A) đẩy commit mới lên source branch** và **(B) đổi destination branch của PR**. Cả hai đều phải được xác minh lại bằng diff, commits, CI và merge checks trước khi merge.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích cấu trúc PR gồm **source repository/branch** và **destination repository/branch**, hiểu cái gì thay đổi khi cập nhật source và khi retarget.
2. Thêm commit vào PR đã mở bằng Git, không tạo PR mới hay push nhầm vào nhánh đích.
3. Dùng các tab **Overview, Diff, Commits, Activity** để kiểm tra nội dung mới và phản hồi review.
4. Đổi destination branch ngay trong giao diện Bitbucket Cloud cho PR đang mở, kiểm tra quyền và giới hạn thao tác.
5. Đối chiếu diff/commit trước và sau retarget; nhận biết trường hợp diff “phình to” do nhánh nền khác nhau.
6. Xử lý trường hợp source branch behind, conflict, rebase và force-push mà không mất việc của đồng đội.
7. Đánh giá tác động lên reviewers, approvals, tasks, build status, merge checks, Pipelines và branch restrictions.
8. Áp dụng checklist và bài thực hành để cập nhật PR an toàn trong quy trình cộng tác nhóm.

**Yêu cầu thực hành:** Tài khoản Bitbucket Cloud có quyền đọc một repository; quyền **Write** vào source branch hoặc fork để push commit mới; quyền cập nhật PR theo thiết lập tài nguyên. Các thao tác trên branch được bảo vệ có thể bị hạn chế dù tài khoản có Write.

## 2. Phân biệt cập nhật source với thay đổi destination

Một pull request đề nghị đưa thay đổi từ một **source branch** sang một **destination branch**:

```text
Workspace: commerce-team
Repository: payment-api

develop               A ── B ── C ── D             (nhánh đích ban đầu)
                           \
feature/payment-timeout     X ── Y                  (nhánh nguồn)
                                  │
                                  └── PR #42: feature/payment-timeout → develop

Reviewer yêu cầu bổ sung test:
feature/payment-timeout     X ── Y ── Z              (push Z → PR #42 cập nhật)

Sau đó retarget:
release/2.1           A ── B ── R                  (nhánh đích mới)
                           \
feature/payment-timeout     X ── Y ── Z              (source không tự đổi)

PR #42: feature/payment-timeout → release/2.1
```

| Hành động | Cái thực sự thay đổi | Cái không tự thay đổi |
| --- | --- | --- |
| **Push commit mới** vào source | Đầu nhánh source (SHA), danh sách commit, diff, kiểm thử tương ứng | Định danh PR và destination branch |
| **Đổi destination branch** | Nhánh mà PR đề nghị merge tới, nền so sánh/diff, điều kiện merge theo đích mới | Commit trên source branch; URL Git của source |
| **Sync source với destination** | Source được tích hợp commit mới từ destination, thường có merge commit | Destination branch của PR vẫn giữ nguyên |
| **Sửa title/description/reviewers** | Metadata thảo luận, người tham gia | Lịch sử Git của source/destination |
| **Merge PR** | Nhánh destination nhận thay đổi theo merge strategy được phép | Không phải thao tác để bổ sung commit vào PR đang mở |

**Điểm quan trọng:** PR gắn với **nhánh source đang được theo dõi**, không phải một tập commit cố định chụp tại thời điểm tạo PR. Vì thế một lần `git push` mới lên đúng source branch sẽ làm thay đổi PR đang mở. Đổi đích thì cập nhật **đối tượng PR**, không phải một lệnh Git đổi tên nhánh.

### 2.1. Thuật ngữ thường gây nhầm

- **Update PR:** có thể nói đến thêm commit, thay mô tả/reviewer hoặc đồng bộ nhánh; cần xác định chính xác mục tiêu.
- **Retarget PR / change destination:** chọn nhánh **đích mới**. Ví dụ `develop` → `release/2.1`.
- **Source branch:** nhánh có thay đổi đề xuất; có thể ở cùng repo hoặc repository fork.
- **Default branch:** nhánh mặc định của repository, chẳng hạn `main`; thay default branch trong **Repository settings** không đồng nghĩa đổi đích của PR #42.
- **Merge base:** tổ tiên chung của hai nhánh; dùng để hiểu phạm vi diff, nhất là khi đổi destination.

## 3. Chuẩn bị trước khi chỉnh sửa một PR đang mở

Trước khi thao tác, mở đúng repository → **Pull requests** → chọn **PR đang ở trạng thái Open**, ghi lại:

| Thông tin | Ví dụ | Lý do cần đối chiếu |
| --- | --- | --- |
| PR ID và URL | `#42`, `.../pull-requests/42` | Tránh cập nhật nhầm PR |
| Source repository | `commerce-team/payment-api` | Biết nơi cần push |
| Source branch | `feature/payment-timeout` | Push đúng ref |
| Source HEAD SHA | `SHA_SOURCE_BEFORE` | Đối chiếu commit mới |
| Destination repository | `commerce-team/payment-api` | Xác định phạm vi đích |
| Destination branch | `develop` | Xác định điều kiện hiện hành |
| Destination HEAD SHA | `SHA_DEST_BEFORE` | Đối chiếu thay đổi từ nhóm khác |
| Review state | Có 1 approval, 2 tasks mở | Biết tác động của commit mới |
| Builds / checks | Build xanh trên commit cũ | Phải kiểm tra trên commit mới |
| Repo/branch restrictions | Không cho push thẳng `develop` | Giữ đúng quy trình PR |

**Trước khi sửa**, xem lại **Diff** và **Commits** của PR. Nếu PR đã **Merged** hoặc **Declined**, các thao tác đổi nhánh đích như trên một PR Open không còn phù hợp; với yêu cầu thay đổi mới, tạo branch/PR mới theo chính sách. Đừng sửa hoặc force-push lịch sử đã merge để cố biến một PR cũ thành PR mới.

### 3.1. Quyền cần thiết

- **Đẩy commit mới:** có quyền ghi vào **source repository/branch**; branch restrictions có thể giới hạn direct push.
- **Đổi destination:** có quyền cập nhật PR và quyền đọc/xem nhánh đích theo chính sách Bitbucket. Nếu không thấy trình chọn hoặc nhận lỗi, kiểm tra trạng thái PR, quyền và thiết lập repository.
- **Merge về đích:** yêu cầu Write/Admin thích hợp ở destination repository, branch restrictions và merge checks. Quyền mở hoặc sửa PR **không tự cấp quyền merge**.

Nếu source ở một fork, `origin` trên máy thường trỏ tới **fork**, còn parent là remote khác (`upstream`). Không đẩy commit thẳng vào parent chỉ để cập nhật một PR fork-to-parent.

### 3.2. Working tree sạch, xác minh remote

Trong local clone chứa source branch:

```bash
# Đọc trạng thái trước khi chuyển nhánh hoặc tạo commit.
git status
git branch -vv
git remote -v
git branch --show-current
```

Nếu còn thay đổi chưa lưu, hãy commit phần hợp lệ hoặc lưu tạm theo quy trình nhóm. Không dùng `git reset --hard` để dọn cây làm việc vì có thể xóa thay đổi chưa commit.

Ví dụ tiếp theo giả định `origin` trỏ đúng `commerce-team/payment-api` (hoặc fork được phép push), nhánh `feature/payment-timeout` đã tồn tại và người học đã kiểm tra quyền.

## 4. Cách A — Thêm commit mới vào pull request hiện tại

### 4.1. Tạo commit phản hồi code review

Lập trình viên nhận phản hồi: “Cần bổ sung test cho timeout bằng 0”. Sau khi sửa mã và test ở máy:

```bash
# Bước 1: Lấy các refs mới nhất.
git fetch origin

# Bước 2: Chọn ĐÚNG source branch của PR.
git switch feature/payment-timeout

# Bước 3: Kiểm tra nơi đang đứng và thay đổi chưa commit.
git status
git branch --show-current
git diff --stat
git diff --check
```

Sau khi chỉnh sửa các tệp thực tế của repository (đường dẫn dưới đây là ví dụ):

```bash
# Bước 4: Stage tệp đã được kiểm tra.
git add src/payment/timeout.ts tests/payment/timeout.spec.ts

# Bước 5: Xem các thay đổi được đưa vào commit.
git diff --cached --stat
git diff --cached --check

# Bước 6: Tạo commit mới trên chính source branch.
git commit -m "test: cover zero-timeout payment requests"

# Bước 7: Xem commit đã tạo.
git log -1 --oneline
git status
```

**Giải thích:** Git commit nằm trên **nhánh hiện tại**. Nếu đang đứng ở `develop`, bạn sẽ tạo commit sai nhánh; nếu nhầm repo/remote, bạn có thể gửi mã tới sai nơi. Luôn kiểm tra `git branch --show-current` và `git remote -v` trước khi push.

Đường dẫn `src/payment/timeout.ts` và `tests/payment/timeout.spec.ts` chỉ minh họa; sử dụng đúng tệp đã thay đổi trong repository thực hành. Chạy build, unit test, lint và kiểm tra secret trước khi push.

### 4.2. Push commit vào đúng source branch

```bash
# Xác nhận remote origin đúng địa chỉ repo source của PR.
git remote get-url origin

# Chỉ push nhánh nguồn được chọn, không push vào destination.
git push origin feature/payment-timeout

# Kiểm tra ref remote sau khi push.
git fetch origin
git log -1 --oneline origin/feature/payment-timeout
```

Nếu nhánh mới chưa thiết lập tracking:

```bash
git push -u origin feature/payment-timeout
```

**Kết quả mong đợi:** Bitbucket cập nhật PR **#42** vì source branch của PR có HEAD mới. Vào cùng URL PR, mở **Commits** để thấy commit vừa thêm và **Diff** để kiểm tra kết quả so sánh. Thông thường không cần thao tác “Create pull request” lần nữa.

### 4.3. Theo dõi cập nhật trên giao diện

Trên **Pull requests → PR #42**:

1. **Overview / Activity:** xem phản hồi reviewer, nhiệm vụ chưa xử lý và hoạt động push.
2. **Commits:** tìm SHA/tên commit vừa push; kiểm tra commit hiện tại thuộc đúng source.
3. **Diff:** xem đoạn thay đổi mới, file mới/sửa/xóa và phạm vi PR đang đề nghị merge.
4. **Builds/Checks:** theo dõi build tương ứng với **HEAD mới nhất**, không chỉ build xanh từ commit trước.
5. **Reviewers:** thông báo reviewer về phần thay đổi đáp ứng yêu cầu, giải quyết task khi thực sự hoàn thành.

Theo hướng dẫn Atlassian, khi commit mới thay đổi tệp reviewer đã đánh dấu **Viewed**, Bitbucket có thể reset trạng thái Viewed của tệp đó để reviewer biết cần đọc lại. Một push chứa nhiều commit có thể chỉ tạo **một mục hoạt động** trong một số khu vực UI; hãy dùng **Commits** để đối chiếu đủ commit, không đếm notification thay cho Git history.

### 4.4. Vì sao không nên tạo PR thứ hai cho cùng source?

Nếu cùng source/destination đã có một PR Open, PR thứ hai có thể gây phân tán review, trùng lặp checks và khó truy vết quyết định. Cách phù hợp là **push thêm commit lên source branch của PR cũ**. Chỉ tạo PR mới khi tách scope, thay repository đích, hoặc nhóm đã quyết định đóng PR trước và mở lại theo quy trình.

## 5. Cách B — Đổi nhánh đích của PR trong Bitbucket Cloud

Trường hợp PR #42 ban đầu nhắm tới `develop`, nhưng sản phẩm yêu cầu merge thay đổi vào `release/2.1`. Bạn cần **retarget** PR, không phải đổi tên source branch và cũng không cần `git push` vào `release/2.1`.

### 5.1. Các bước trên giao diện hiện hành

1. Mở **Pull requests → PR #42**, kiểm tra PR vẫn **Open**.
2. Ở vùng tiêu đề/thông tin branch phía trên PR, tìm nhãn **destination branch** hiện tại (`develop`), thường hiển thị dạng một ô/tên nhánh cạnh source.
3. **Nhấp trực tiếp vào tên nhánh đích** để mở danh sách nhánh có thể chọn.
4. Chọn `release/2.1` trong **cùng destination repository**.
5. Kiểm tra hộp xác nhận về đích mới và xác nhận thay đổi.
6. Chờ PR cập nhật, đọc lại nhãn destination ở đầu trang. Kiểm tra **Diff, Commits, reviewers và merge checks** theo nhánh mới.

Atlassian đã chuyển thao tác thay đích sang **nhãn destination ở đầu PR**, thay vì yêu cầu mở trang **Edit PR** riêng. Vì vậy, nếu bạn không thấy menu `... → Edit` trong giao diện Cloud, hãy bấm tên nhánh đích. Tên nút có thể thay đổi sau cập nhật UI.

**Giới hạn quan trọng:** Thao tác này đổi **branch đích** của một PR trong repository đích; nó **không phải công cụ đổi sang một repository đích hoàn toàn khác**. Nếu yêu cầu chuyển PR sang repo khác hoặc mối quan hệ fork không còn hợp lệ, cần đánh giá tạo PR mới với source/destination đúng.

### 5.2. Điều gì sẽ thay đổi sau retarget?

| Thành phần | Trước: `develop` | Sau: `release/2.1` |
| --- | --- | --- |
| PR ID và URL | `#42` | Vẫn là `#42` khi thao tác retarget thành công |
| Source branch | `feature/payment-timeout` | Giữ nguyên |
| Source commit SHA | `S` | Giữ nguyên nếu chưa push/chỉnh lịch sử |
| Destination | `develop` | `release/2.1` |
| Merge base | Tổ tiên chung với `develop` | Có thể là tổ tiên khác với `release/2.1` |
| Diff / Commits so sánh | So với `develop` | **Tính lại** theo đích mới |
| Merge conflict | Đánh giá với `develop` | Đánh giá với `release/2.1` |
| Build/merge checks | Điều kiện theo bối cảnh đích cũ | Cần rà lại theo bối cảnh đích mới |
| Reviewers / approvals | Trạng thái trước chỉnh | **Phải kiểm tra lại**, không giả định mọi approval vẫn đủ |

**Retarget không tự merge `release/2.1` vào source branch**, cũng không thay đổi tệp hoặc commit đã có trên source. Chỉ nền so sánh và đích nhận thay đổi khi merge được đổi.

### 5.3. Đổi nhánh đích không phải đổi default branch

Đừng vào **Repository settings → Main branch** để xử lý nhầm. Thao tác đó thay **nhánh mặc định của cả repository**, ảnh hưởng các hoạt động khác; nó không thay riêng nhánh đích cho PR #42.

### 5.4. Khi nên giữ PR và khi nên mở PR mới?

**Có thể giữ PR và retarget** khi:

- Chỉ thay destination branch trong cùng repository.
- Các commit của source thực sự phù hợp với đích mới.
- Review và lịch sử thảo luận vẫn có ý nghĩa, có thể yêu cầu reviewer xem lại.
- Không có ràng buộc đặc biệt buộc tạo một PR riêng.

**Nên cân nhắc PR mới** khi:

- Muốn gửi sang **destination repository khác**.
- Source branch chứa nhiều commit từ `develop` không thích hợp cho release branch.
- Cần cherry-pick một phần commit thành nhánh mới có phạm vi chặt chẽ hơn.
- PR trước đã merged/declined hoặc yêu cầu quản trị đòi tách thay đổi.
- Retarget làm diff không thể review an toàn; phải tái cấu trúc branch và lấy chấp thuận nhóm.

Nếu tạo PR mới, hãy ghi link đối chiếu ở PR cũ, giải thích vì sao chuyển hướng và xử lý PR cũ bằng **Decline** hoặc trạng thái thích hợp theo quy trình. Không âm thầm để cả hai PR cùng hướng tới một thay đổi và chờ chúng merge độc lập.

## 6. Hiểu đúng diff và commit list sau khi đổi đích

### 6.1. Đọc bằng Git trước khi retarget

Giả sử `origin` là cùng repository chứa `develop`, `release/2.1` và source. Trước khi thao tác:

```bash
git fetch origin

# Các ref mà máy đang biết.
git branch -r

# Commit của source không có ở develop.
git log --oneline origin/develop..origin/feature/payment-timeout

# So sánh thay đổi source kể từ merge-base với develop.
git diff --stat origin/develop...origin/feature/payment-timeout
git diff --name-status origin/develop...origin/feature/payment-timeout
```

`git diff A...B` có nghĩa Git so sánh **merge base của A/B** với B; đây là kiểu xem changes theo nhánh nguồn, không giống `git diff A B` so sánh trực tiếp hai đầu nhánh. Trong nhiều tình huống, cách này giúp lý giải diff mà Bitbucket hiển thị. Chi tiết UI và cách xử lý các lịch sử phức tạp có thể có khác biệt, vì vậy đối chiếu trên PR thật.

### 6.2. Dự đoán diff với đích mới

Trước khi nhấn xác nhận retarget, hãy so sánh với `release/2.1`:

```bash
git fetch origin

git merge-base origin/release/2.1 origin/feature/payment-timeout

git log --oneline origin/release/2.1..origin/feature/payment-timeout

git diff --stat origin/release/2.1...origin/feature/payment-timeout
git diff --name-status origin/release/2.1...origin/feature/payment-timeout
```

Nếu PR chỉ nên sửa 2 file nhưng khi đổi đích lại xuất hiện 37 file hoặc nhiều commit của `develop`, **dừng và điều tra**. Nhánh release có thể được cắt từ một commit cũ, còn feature branch đã dựa trên nhiều thay đổi chưa nằm trong release.

```text
main/develop:  A ── B ── C ── D ── E
                        \
feature:                X ── Y ── Z
              \
release/2.1:   R1 ── R2

So sánh với develop và release có merge-base/commit set khác nhau.
Retarget chỉ thay đích; không loại bỏ tự động commit ngoài phạm vi release.
```

Sơ đồ chỉ minh họa; cần dùng SHA và lệnh Git trên repository thực để biết chính xác quan hệ giữa các nhánh.

### 6.3. Khi diff chứa thay đổi đã có ở đích

Trong một số trường hợp, nhất là sau **squash merge** ở luồng trước đó, Bitbucket Cloud có thể hiển thị file đã từng merge do cách xác định **merge base** và tính topic diff. Không nên tự kết luận đã có commit bị nhân đôi hoặc Bitbucket ghi sai dữ liệu.

Hãy kiểm tra:

- Nhánh source có đang dựa trên **commit nền phù hợp** với destination mới không.
- Đích mới đã nhận cùng nội dung bằng squash commit khác SHA chưa.
- `git merge-base` và `git diff <base>...<source>` phản ánh điều gì.
- Reviewer có thể phân biệt phần thay đổi **mới cần merge** với phần đã tồn tại ở đích không.

Nếu diff quá nhiễu hoặc không có căn cứ để xác nhận release chỉ nhận phần mong muốn, chọn phương án **tách branch và cherry-pick có kiểm soát**, không chỉ bấm merge vì PR hiện nhãn “No conflicts”.

## 7. Xử lý source branch bị behind hoặc có merge conflict

Khi destination có commit mới, source branch có thể tụt lại. Đây là vấn đề **tích hợp lịch sử Git**, khác với thao tác đổi destination.

### 7.1. Sync trên giao diện PR

Theo hướng dẫn Bitbucket Cloud, từ nhánh/source của PR có thể mở tab **Commits** và chọn **Sync now → Sync** khi tính năng hiển thị, để đồng bộ commit mới từ destination vào source.

Trước khi bấm, xác nhận:

- Destination đã là nhánh mong muốn, nếu vừa retarget.
- Bạn có quyền ghi vào source branch; branch restrictions có thể chặn Sync.
- Không có thay đổi đang cần giữ trên máy chưa được đồng bộ.
- Có thời gian kiểm tra commit mới và build sau khi sync.

**Sync now không đổi nhánh đích.** Nếu bạn retarget từ `develop` sang `release/2.1` rồi Sync, mục tiêu là đưa thay đổi từ **release/2.1** vào source, không phải thay PR lại về `develop`.

### 7.2. Sync bằng Git local (ưu tiên khi có conflict)

Ví dụ PR source `feature/payment-timeout` đang target `release/2.1` trong cùng repo:

```bash
git status
git fetch origin

# Chọn source branch.
git switch feature/payment-timeout

# Kiểm tra có đúng nhánh và working tree sạch hay không.
git status
git log --oneline -5

# Merge nhánh đích hiện tại vào source branch.
git merge origin/release/2.1

# Nếu thành công: chạy test theo dự án rồi push source.
git push origin feature/payment-timeout
```

Cách merge giữ commit SHA cũ trên source, có thể thêm một merge commit. Với branch đã chia sẻ hoặc đang được review, đây thường là cách ít gây gián đoạn hơn so với rebase.

### 7.3. Nếu merge có conflict

Ví dụ:

```text
Auto-merging src/payment/timeout.ts
CONFLICT (content): Merge conflict in src/payment/timeout.ts
Automatic merge failed; fix conflicts and then commit the result.
```

Thao tác tiếp:

```bash
git status

# Mở các file đang conflict, chọn logic đúng, xóa conflict markers.
# Sau khi sửa và kiểm thử:
git add src/payment/timeout.ts

# Hoàn tất merge nếu không còn conflict.
git commit

# Chạy test lại, rồi push.
git push origin feature/payment-timeout
```

Không chọn “ours” hoặc “theirs” một cách máy móc; đối chiếu yêu cầu nghiệp vụ của release branch và source feature. Nếu không thể giải quyết, có thể **hủy merge đang dở** bằng:

```bash
git merge --abort
```

Chỉ làm trên một working tree đã sạch trước khi merge, để tránh rủi ro với thay đổi chưa commit.

### 7.4. Rebase và rủi ro viết lại lịch sử

`git rebase origin/release/2.1` có thể tái đặt commit source lên đích mới, tạo SHA mới cho các commit được replay. Đây không phải thao tác mặc định khi PR đã có reviewer.

| Lựa chọn | Lợi ích | Rủi ro |
| --- | --- | --- |
| **Merge destination vào source** | Giữ commit cũ; phù hợp source branch đã chia sẻ | Thêm merge commit, vẫn cần resolve conflict |
| **Rebase source lên destination** | Lịch sử tuyến tính hơn | Đổi SHA; cần phối hợp nếu branch đã push, có thể ảnh hưởng review |
| **Cherry-pick vài commit sang branch mới từ destination** | Kiểm soát rất chặt thay đổi vào release | Commit mới mang SHA khác; thường cần PR mới |
| **Force-push source** | Có thể cập nhật history đã rewrite | Có thể xóa commit trên remote và làm hỏng review của người khác |

Nếu nhóm cho phép rebase branch cá nhân đã push, cần hiểu tác động và **phối hợp reviewer** trước khi dùng `--force-with-lease`. Không dùng `git push --force` vào nhánh chung hoặc nhánh được bảo vệ chỉ để cập nhật PR nhanh.

## 8. Khi retarget làm PR chứa commit không liên quan: tách branch an toàn

Tình huống: source `feature/payment-timeout` bắt đầu từ `develop` đã có nhiều tính năng khác, nhưng đội chỉ muốn đưa **một sửa lỗi nhỏ** vào `release/2.1`. Nếu retarget trực tiếp, PR có thể mang nhiều commit ngoài ý muốn.

Giải pháp thường phù hợp là tạo một branch **mới từ đích release** rồi cherry-pick đúng commit:

```bash
# Bước 1: Fetch thông tin mới nhất từ server.
git fetch origin

# Bước 2: Tạo branch mới từ đúng release branch.
git switch -c hotfix/payment-timeout-release origin/release/2.1

# Bước 3: Đưa commit sửa lỗi đã kiểm tra sang branch mới.
# Thay <FIX_SHA> bằng mã commit thực; chỉ cherry-pick đúng commit cần.
git cherry-pick <FIX_SHA>

# Bước 4: Chạy test release và xem diff so với release branch.
git diff --stat origin/release/2.1...HEAD
git log --oneline origin/release/2.1..HEAD

# Bước 5: Push branch mới để tạo PR riêng.
git push -u origin hotfix/payment-timeout-release
```

Nếu cherry-pick báo conflict, sửa file, stage rồi dùng `git cherry-pick --continue`; hoặc hủy bằng `git cherry-pick --abort` khi quyết định chọn phương án khác.

### 8.1. Vì sao cần PR mới trong trường hợp này?

- Source branch của PR cũ là `feature/payment-timeout`, còn source branch mong muốn giờ là `hotfix/payment-timeout-release`.
- PR mới có diff gọn, chỉ chứa phần thay đổi được duyệt cho release.
- PR cũ có thể tiếp tục target `develop` cho các thay đổi rộng hơn, hoặc bị Decline có giải thích nếu không còn cần.
- Hệ thống CI và reviewers có thể đánh giá đúng branch đích và release policy.

**Không tự cherry-pick toàn bộ lịch sử `develop` vào release**. Chỉ chọn commit đã xác minh; trường hợp commit phụ thuộc vào phần code chưa có trong release cần phân tích và chỉnh riêng, không cố vượt qua lỗi build bằng cách nới lỏng merge checks.

## 9. Tác động đến reviewer, approvals, tasks và nhận xét

Một PR là nơi lưu **quyết định cộng tác**, không chỉ một diff tĩnh.

### 9.1. Khi push commit mới

Theo thiết lập merge checks của repository/project:

- File đã được reviewer đánh dấu **Viewed** mà bị thay đổi có thể được đưa về trạng thái cần xem lại.
- **Approvals** có thể được reset khi source branch thay đổi nếu bật quy tắc tương ứng (tùy gói dịch vụ/tính năng).
- Có tùy chọn giữ approval khi diff thực tế không đổi, tùy chính sách.
- Trạng thái **Changes requested** có thể được reset theo thiết lập nếu source branch đổi.
- **Tasks** chưa xử lý không tự được coi là đã giải quyết chỉ vì bạn push commit.
- Các comment gắn với dòng mã cũ có thể mất ngữ cảnh khi diff thay đổi; cần đọc lại Activity và giải thích thay đổi cho reviewer.

**Không giả định** “một approval cũ là đủ” sau push commit mới. Trước merge, xem trạng thái thực tế của approvals, comments và tasks theo chính sách repo đích.

### 9.2. Khi đổi destination branch

Retarget có thể biến phạm vi diff thành một thay đổi khác, ngay cả khi không có commit mới. Reviewer từng phê duyệt PR hướng `develop` chưa chắc đã chấp nhận rủi ro khi đưa cùng code vào `release/2.1`.

Quy trình an toàn:

1. Ghi lý do đổi đích trong **Description** hoặc comment Activity.
2. Đối chiếu toàn bộ Diff/Commits với destination mới.
3. Kiểm tra nhóm reviewer phù hợp với release; thêm người chịu trách nhiệm release nếu cần.
4. Yêu cầu **review lại** các phần thay đổi có ảnh hưởng dù UI vẫn hiển thị approval trước đó.
5. Giải quyết task chưa hoàn tất, đồng thời không xóa lịch sử thảo luận.
6. Chỉ merge khi các merge checks của đích mới đều đạt.

### 9.3. Tập trung vào bằng chứng, không vào biểu tượng

| Tín hiệu trên PR | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Commit mới hiển thị trong Commits | Source branch đang được PR theo dõi đã cập nhật | Unit test/build cho commit mới chắc chắn đạt |
| Reviewer đã xem một số file | Reviewer đã đọc phiên bản trước của file | Họ đã đọc diff mới sau push |
| Có approval | Có người đã approve tại một thời điểm | Approval còn phù hợp với destination mới |
| Không có merge conflict | Git có thể tìm đường hợp nhất tự động | Code đúng nghiệp vụ hoặc an toàn khi deploy |
| Build xanh trước retarget | Một build trước đó thành công | Build đã chạy với destination mới |
| Merge button có thể nhấp | Có quyền/hành động merge trong UI | Mọi rủi ro nghiệp vụ và điều kiện release đã được duyệt |

## 10. Kiểm tra Pipelines, merge checks và branch restrictions

### 10.1. Pipelines sau khi bổ sung commit

Bitbucket Pipelines có thể chạy theo **branch**, **default** và cấu hình `pull-requests`. Khi thêm commit vào source, hãy đối chiếu build **gắn với commit HEAD mới**.

Ví dụ `bitbucket-pipelines.yml` minh họa:

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Test the proposed change
          script:
            - npm ci
            - npm test
```

Đây chỉ là ví dụ cho dự án Node.js. Với PR pipelines, Bitbucket Cloud có cơ chế tích hợp destination branch vào source khi chạy kiểm thử; nếu không thể merge sạch, pipeline có thể dừng. **PR từ fork không tự kích hoạt pull-request pipelines** theo tài liệu Atlassian, nên cần một kế hoạch CI riêng cho fork, tránh coi không có pipeline là đã kiểm tra đủ.

Khi **retarget** sang `release/2.1`, không mặc định build xanh trên PR trước khi đổi đích chứng minh an toàn. Hãy xác minh pipeline/kiểm thử tương ứng với **đích hiện tại**; khi cần, chạy lại qua cách được nhóm cho phép.

### 10.2. Merge checks phụ thuộc bối cảnh

Tùy gói và cấu hình repository/project, các điều kiện có thể gồm:

- Số lượng **approvals** tối thiểu.
- **Không còn task** chưa giải quyết.
- **Không còn Changes requested** chưa xử lý.
- Số **successful builds** tối thiểu trên **last commit**; không có failed builds tương ứng.
- Giới hạn số commit source branch **behind** destination.
- Quy tắc reset approvals khi source thay đổi.
- Premium: chặn merge khi còn merge checks chưa đáp ứng, hoặc các custom checks theo cấu hình.

Sau retarget, phải xác minh quyền và chính sách **ở destination mới**, vì `release/*` có thể có branch restrictions nghiêm hơn `develop`.

### 10.3. Không bẻ chính sách để đổi đích cho xong

Trường hợp `Sync now` báo không đồng bộ được, nguyên nhân có thể là branch restrictions ngăn ghi vào source branch. Hãy:

1. Xác nhận destination/source và nhánh đang bị chặn.
2. Thử xử lý bằng local Git trên branch bạn **được phép** push.
3. Nếu thực sự cần quyền ngoại lệ, xin approval đúng quy trình quản trị.
4. Không tự tắt branch restrictions/merge checks hoặc cấp Admin rộng để bỏ qua một lỗi.

## 11. Thao tác tự động bằng REST API (khi thật sự cần)

Đối với một quy trình có nhiều PR và quản trị được phê duyệt, Bitbucket Cloud REST API hỗ trợ **Update a pull request**, bao gồm chỉnh các branch của một **PR Open**.

Endpoint theo tài liệu Bitbucket Cloud:

```http
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
Content-Type: application/json
```

Ví dụ **JSON minh họa** để chuyển đích sang `release/2.1`:

```json
{
  "destination": {
    "branch": {
      "name": "release/2.1"
    }
  }
}
```

Tài liệu REST hiện hành ghi rõ cập nhật PR cần scope phù hợp, ví dụ `read:pullrequest:bitbucket` và `write:pullrequest:bitbucket` khi dùng API token có scopes. Chỉ tài khoản/ứng dụng đủ quyền mới thực hiện được.

**Lưu ý vận hành:**

- Đây **không** phải lệnh cần chạy trong bài thực hành cơ bản; không tự gọi API thật từ môi trường không được ủy quyền.
- Không đưa API token vào URL, source code, log, ảnh chụp hoặc ticket; dùng cơ chế lưu credential được tổ chức chấp thuận.
- Với API cập nhật, phải tôn trọng hợp đồng request body chính thức tại thời điểm chạy; tránh làm rơi title, description, reviewers hoặc ghi nhầm nhánh khi quy trình/phiên bản API yêu cầu một số trường bổ sung.
- Đọc phản hồi và **GET lại PR** để xác minh destination thật sự đổi; xử lý lỗi permission/validation thay vì retry mù quáng.
- Endpoint này là của **Bitbucket Cloud 2.0**, không nhầm với API `/rest/api/latest` dành cho Bitbucket Data Center.

Với một PR đơn lẻ, giao diện chọn destination branch là phương án dễ kiểm soát, minh bạch với reviewer hơn.

## 12. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra | Xử lý an toàn |
| --- | --- | --- | --- |
| Push thành công nhưng PR không có commit mới | Push sai branch/repository hoặc PR source là fork khác | Source repo/branch trong PR, `git remote -v`, SHA | Push đúng source hoặc tạo PR mới theo quy trình |
| Đã commit nhưng Bitbucket chưa đổi | Commit mới chỉ nằm ở local, chưa push | `git status`, `git log -1`, `git ls-remote` | Push đúng remote/source branch |
| `non-fast-forward` khi push | Nhánh remote có commit bạn chưa lấy, hoặc rebase làm đổi SHA | `git fetch`, log/graph hai phía | Tích hợp thay đổi; không force bừa |
| `permission denied` / `pre-receive hook declined` | Thiếu Write hoặc branch restriction | Quyền user/group, branch restrictions | Xin quyền phù hợp, dùng PR theo chính sách |
| Không tìm thấy menu **Edit PR** | UI Cloud hiện dùng thao tác trực tiếp trên PR | Nhấp tên **destination branch** đầu PR | Chọn branch mới và xác nhận |
| Không có nhánh mới trong danh sách destination | Branch chưa tồn tại, quyền xem hoặc repository không phù hợp | Branches của destination repo | Xác nhận nhánh và quyền; không sửa default branch |
| Muốn đổi sang repository đích khác | Thao tác retarget nhánh không đổi repository | Kiểm tra owner/repo trên PR | Tạo PR phù hợp ở repo đích mới |
| Sau retarget, diff có nhiều file lạ | Merge-base khác, feature dựa trên develop, commit chưa có ở release | `merge-base`, diff 3 chấm | Cân nhắc branch mới từ release + cherry-pick |
| PR không thể merge dù trước đó mergeable | Conflict với destination mới hoặc merge checks khác | Diff, Commits, Checks, branch rules | Resolve conflict/test/review lại |
| `Sync now` thất bại | Không có quyền ghi source hoặc branch restriction | Lỗi UI, branch rule | Sync bằng Git tại nhánh cho phép hoặc nhờ admin |
| Build xanh nhưng review bị reset | Rule reset approvals khi source thay đổi | Merge checks và Activity | Xin re-approval, không bỏ qua checks |
| Pipeline không xuất hiện sau push từ fork | PR từ fork không kích hoạt pull-request pipeline | Kiểu source repo, Pipelines config | Dùng quy trình CI cho fork đã duyệt |
| Activity chỉ thấy một commit dù đã push ba commit | Activity side panel có thể tổng hợp theo lần push | Tab **Commits**, Git log | Xác minh SHA trong Commits thay vì notification |
| Comment review trỏ dòng cũ | Diff/source đã đổi, vị trí comment không còn cùng dòng | Activity và Diff hiện tại | Thảo luận lại, không xóa comment để che thay đổi |
| PR đã merged/declined không đổi đích được | Trạng thái PR không còn Open | Kiểm tra status | Tạo PR mới từ branch phù hợp |
| PR retarget xong nhưng source chưa cập nhật release | Retarget chỉ đổi đích, không merge branch vào source | `git log`, ahead/behind | Sync hoặc merge destination vào source nếu cần |

## 13. Tình huống xuyên suốt: cập nhật PR #42 và đổi từ develop sang release

Nhóm Payment có `commerce-team/payment-api`, PR #42:

```text
Title:       Fix timeout retry for payment capture
Source:      commerce-team/payment-api : feature/payment-timeout
Destination: commerce-team/payment-api : develop
Reviewers:   Backend maintainer, QA
Status:      Open
Tests:       Unit tests
```

**Yêu cầu mới:** (1) bổ sung unit test theo comment reviewer; (2) đưa sửa lỗi này vào `release/2.1` thay cho `develop`.

### Bước 1 — Thêm commit mới

```bash
git fetch origin
git switch feature/payment-timeout

# Sửa code và test trên máy, sau đó:
git add src/payment/timeout.ts tests/payment/timeout.spec.ts
git diff --cached --check
git commit -m "test: cover zero-timeout retries"
git push origin feature/payment-timeout
```

Xác nhận PR #42 vẫn **Open**, trong **Commits** có commit mới; CI cho source HEAD mới chạy đúng và task tương ứng được xử lý.

### Bước 2 — Đánh giá phạm vi khi đổi đích

```bash
git fetch origin

# Diff hiện tại theo develop.
git diff --stat origin/develop...origin/feature/payment-timeout

# Diff dự kiến khi đổi sang release.
git diff --stat origin/release/2.1...origin/feature/payment-timeout

# Commit source chưa có trong release.
git log --oneline origin/release/2.1..origin/feature/payment-timeout
```

Nếu diff release chỉ chứa thay đổi sửa timeout và phần phụ thuộc hợp lệ, tiếp tục retarget. Nếu xuất hiện nhiều thay đổi không liên quan từ `develop`, chọn giải pháp hotfix branch mới từ release để giữ scope đúng.

### Bước 3 — Thay destination ngay trên PR

1. Mở PR #42, nhấp nhãn `develop` ở đầu trang PR.
2. Chọn `release/2.1`, xác nhận.
3. Kiểm tra lại đường dẫn `feature/payment-timeout` → `release/2.1`.
4. Đọc **Diff, Commits, Checks**; bảo đảm không có thay đổi ngoài scope.
5. Ghi comment: “Đổi đích sang release/2.1 theo kế hoạch sửa lỗi; đã so sánh diff và chạy kiểm thử cho release.”

### Bước 4 — Xử lý branch mới và review

Nếu source tụt sau release, thực hiện `git merge origin/release/2.1` trên source sau khi fetch, giải quyết conflict (nếu có), test và push lại. Mời maintainer release review, xác minh approvals/task/build status và yêu cầu merge của `release/*`.

### Bước 5 — Kết luận

**Chỉ được coi là hoàn thành thao tác cập nhật PR** khi:

- Source commit mới đã đến đúng PR #42.
- Destination hiển thị `release/2.1`.
- Diff so với release đúng phạm vi dự kiến.
- Build/CI và reviewer đã xem bối cảnh mới.
- Không còn conflict hoặc merge check chưa xử lý.
- Chưa merge khi không có quyền hoặc chưa được approve.

## 14. Bài thực hành

### Bài A — Bổ sung commit vào PR sandbox

1. Tạo hai branch trên repository thử nghiệm: `main` và `feature/readme-update`.
2. Mở PR từ feature vào `main`, ghi PR ID và SHA source trước chỉnh.
3. Reviewer yêu cầu bổ sung một dòng giải thích trong README.
4. Trên **source branch**, sửa file, `git add`, `git commit`, `git push origin feature/readme-update`.
5. Mở **cùng PR**, xác nhận Commit mới và Diff đã cập nhật; xem Activity và trạng thái build/review.
6. Trình bày vì sao **không cần tạo PR thứ hai**.

### Bài B — Đổi destination và so sánh diff

1. Trong sandbox, tạo thêm branch `release/training` từ commit phù hợp và bảo đảm bạn có quyền xem.
2. Ghi lại `source`, `destination=main`, số file thay đổi và merge checks.
3. Chạy `git fetch origin`, so sánh diff 3 chấm với `main` và `release/training`.
4. Mở PR, **nhấp tên destination branch**, chọn `release/training` và xác nhận.
5. Ghi diff/commits/checks sau retarget; thảo luận vì sao kết quả có thể khác.
6. Yêu cầu review lại nếu phạm vi thay đổi; **không nhất thiết merge** để hoàn thành bài tập.

### Bài C — Xử lý trường hợp nhánh nền không phù hợp

Giả sử `feature/payment-timeout` dựa trên `develop`, nhưng PR phải gửi tới `release/2.1`. Sau retarget, diff cho thấy 40 file từ một tính năng chưa phát hành.

Hãy đề xuất kế hoạch không làm hỏng lịch sử:

- Xác định commit **sửa timeout** thực sự cần trong release.
- Tạo branch mới từ `origin/release/2.1`.
- Cherry-pick chính xác commit cần thiết, xử lý dependencies/conflicts.
- Kiểm thử riêng trên release branch; mở PR mới với scope nhỏ.
- Liên kết và quyết định trạng thái PR cũ; không force-push rồi xóa lịch sử review.

### Câu hỏi tự đánh giá

1. Vì sao `git push origin feature/...` cập nhật PR cũ mà không cần tạo PR mới?
2. Nếu bạn commit trên `develop` thay vì source branch, PR có nhận commit đó như thay đổi đề xuất không?
3. Đổi destination `develop` → `release/2.1` có tự thay đổi source HEAD không?
4. Vì sao retarget có thể khiến Diff hiển thị thêm nhiều file dù source không đổi?
5. Khác nhau giữa **đổi destination** và **Sync now** là gì?
6. Một approval đã có trước push commit mới có chắc còn hiệu lực theo quy tắc repo không?
7. Vì sao cần test lại sau khi đổi đích cho PR vào nhánh release?
8. Khi `merge --ff-only`/`git push` thất bại, vì sao không nên force-push?
9. Khi nào nên tạo PR mới với branch cherry-pick thay vì giữ PR đã retarget?
10. PR từ fork có tự kích hoạt Bitbucket Pipelines `pull-requests` không?
11. Có cần đổi main/default branch của repository để retarget một PR không?
12. Làm sao biết source commit đã được push đúng repository/branch?

**Tiêu chí đạt:** Người học bổ sung được commit mới vào **PR đang mở**, đổi đúng destination branch, phân tích diff/merge-base, biết tránh rewrite history nguy hiểm và xác minh lại reviewers, tasks, CI cùng merge checks trước khi đề nghị merge.

## 15. Tài liệu tham khảo

Nguồn chính thức về **Bitbucket Cloud** và Git:

- [Create a pull request for review — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Create a pull request — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Create and push a branch — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Review code in a pull request — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Merge a pull request in Bitbucket Cloud — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/)
- [Pull request and merge settings — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Suggest or require checks before a merge — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Resolve merge conflicts — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts/)
- [Pipeline start conditions — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Bitbucket Cloud REST API: Pull requests — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Why PR diff shows previously merged files — Atlassian](https://support.atlassian.com/bitbucket-cloud/kb/why-pull-request-diff-shows-files-that-were-already-merged-in-destination-branch/)
- [Commits missing from activity side panel — Atlassian](https://support.atlassian.com/bitbucket-cloud/kb/commits-missing-from-the-activity-side-panel-of-the-pull-request-page/)
- [Bitbucket Cloud PR “Unable to sync branch” — Atlassian](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-unable-to-sync-branch/)
- [Change PR destination branch — Atlassian product update](https://www.atlassian.com/blog/bitbucket/bitbucket-cloud-product-updates-august-2022)
- [Git diff — Git documentation](https://git-scm.com/docs/git-diff)
- [Git merge-base — Git documentation](https://git-scm.com/docs/git-merge-base)
- [Git cherry-pick — Git documentation](https://git-scm.com/docs/git-cherry-pick)

**Ghi nhớ:** Thêm commit là **cập nhật source**; đổi nhánh đích là **thay bối cảnh so sánh và merge**. Chỉ khi đã kiểm tra diff, test, review, quyền và merge checks theo **destination hiện tại** mới nên tiến hành merge. Giao diện, gói dịch vụ và điều kiện của Bitbucket Cloud có thể thay đổi; đối chiếu hướng dẫn Atlassian tại thời điểm triển khai.
