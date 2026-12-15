# Lựa chọn merge commit, squash hoặc fast-forward theo tùy chọn hỗ trợ trên Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách **merge commit**, **squash** và **fast-forward** tác động đến đồ thị commit, khả năng truy vết và lịch sử nhánh đích.
2. Phân biệt **merge strategy** dùng khi hợp nhất pull request (PR) với thao tác đồng bộ branch, chính sách bảo vệ nhánh và điều kiện merge checks.
3. Đọc danh sách chiến lược được **Bitbucket Cloud hỗ trợ**, nhận biết các biến thể `Rebase, merge`, `Rebase, fast-forward` và `Squash, fast-forward only` mà không nhầm chúng với ba phương án cơ bản.
4. Chọn chiến lược theo yêu cầu audit, lịch sử tuyến tính, mức cần giữ các commit trung gian, khả năng rollback và quy ước nhóm.
5. Kiểm tra cấu hình mặc định của merge strategy ở project/repository, chọn phương án hợp lệ tại hộp thoại Merge PR và xác minh lịch sử thực tế sau merge.
6. Chẩn đoán tình huống không thể fast-forward, xung đột, thiếu quyền hoặc merge checks chưa đạt; không dùng force push để bỏ qua chính sách.

Bài thuộc chương **Quy tắc hợp nhất** của mô-đun **COLLABORATION_BITBUCKET**. Người học đã làm việc với workspace, repository Git, phân quyền, branch, pull request và code review. Việc chọn phương thức merge ảnh hưởng đến cách nhóm truy vết thay đổi, quản lý merge checks, Bitbucket Pipelines, webhook, runner và phát hành an toàn trên các nhánh dùng chung.

> **Phạm vi:** Ví dụ dựa trên **Bitbucket Cloud**, Git dòng lệnh và tài liệu Atlassian công khai được tham khảo. Bitbucket Data Center có thể có chiến lược, tên menu hoặc quy tắc khác. Một số tùy chọn, merge queue, điều kiện phê duyệt và tính cưỡng chế phụ thuộc cấu hình, quyền và gói sản phẩm; hãy xác minh trên repository thực tế. Tất cả tên workspace, repository, SHA và kết quả kiểm thử trong ví dụ là giả định.

## 1. Merge là thay đổi lịch sử, không chỉ chép nội dung file

Giả sử nhánh `main` đang có commit `A`, còn một feature branch bổ sung hai commit `F1` và `F2`:

```text
A                      main
 \
  F1 --- F2             feature/cart-validation
```

Người review đã kiểm tra PR từ `feature/cart-validation` vào `main`, và các điều kiện merge được thỏa mãn. Nhóm có thể đưa thay đổi lên `main` theo những cách khác nhau:

- **Merge commit:** Tạo một commit hợp nhất có **hai parent**, giữ lại các commit riêng của nhánh feature trong lịch sử của `main`.
- **Squash:** Tạo **một commit mới** trên `main` chứa thay đổi được tổng hợp từ nhánh feature. Những commit `F1`, `F2` vẫn có thể còn ở source branch, nhưng **không trở thành tổ tiên trực tiếp của `main`** qua squash.
- **Fast-forward:** Không tạo commit hợp nhất; di chuyển `main` tới commit đầu nhánh feature nếu `main` đã là tổ tiên của feature. Các commit `F1` và `F2` xuất hiện nguyên dạng trong lịch sử `main`.

Kết quả file có thể giống nhau khi không có xung đột và cách giải quyết khác biệt, nhưng **đồ thị lịch sử không giống nhau**. Sự khác biệt tác động đến cách xem `git log`, tìm commit lỗi, revert và quản lý audit.

### 1.1. Ba thành phần phải quan sát

| Thành phần | Ý nghĩa |
| --- | --- |
| **Commit** | Snapshot Git cùng metadata, SHA và liên kết tới commit cha. |
| **Branch ref** | Con trỏ có thể di chuyển đến commit mới nhất, ví dụ `refs/heads/main`. |
| **Parent relationship** | Quan hệ tạo nên đồ thị lịch sử; một commit thường có một parent, còn merge commit thường có từ hai parent. |

**Không nhầm “tất cả code đã vào `main`” với “tất cả commit gốc đã nằm trong lịch sử `main`”.** Với squash, code có thể đã được hợp nhất, nhưng các SHA trung gian của feature branch không được đưa vào chuỗi ancestry của `main`.

### 1.2. So sánh trực quan

```mermaid
flowchart TB
    S["PR đã review, kiểm tra và sẵn sàng"] --> Q{"Chọn chiến lược merge"}
    Q --> M["Merge commit<br/>giữ commit gốc + thêm nút merge"]
    Q --> SQ["Squash<br/>tạo một commit tổng hợp mới"]
    Q --> FF["Fast-forward<br/>dịch chuyển ref nếu đủ điều kiện"]
    M --> H["Kiểm tra lịch sử main<br/>và bằng chứng CI/CD"]
    SQ --> H
    FF --> H
```

## 2. Merge commit: giữ lịch sử nhánh và điểm hợp nhất

### 2.1. Cơ chế

Ở ví dụ ban đầu:

```text
A ------- M             main
 \       /
  F1 -- F2              feature/cart-validation
```

`M` là commit **merge**, có hai parent: `A` (đầu nhánh đích trước khi merge) và `F2` (đầu nhánh nguồn). Trong lịch sử đầy đủ của `main` sau merge vẫn có thể truy tới `F1` và `F2`.

Bitbucket Cloud mô tả chiến lược **Merge commit** là giữ tất cả commit của source branch và tạo điểm hợp nhất, tương đương về ý tưởng với:

```bash
# Minh họa trong repository local SANDBOX, không phải lệnh dùng
# để bỏ qua quy trình PR/bảo vệ branch trên Bitbucket.
git switch main
git merge --no-ff feature/cart-validation
```

`--no-ff` yêu cầu tạo merge commit ngay cả khi Git có thể fast-forward, trừ khi thao tác không tạo được merge vì lý do khác.

### 2.2. Khi nào phù hợp?

- Nhóm muốn giữ các commit nhỏ có ý nghĩa: sửa code, thêm test, thay đổi thiết kế sau review.
- Muốn nhìn rõ mốc **tích hợp một nhánh/PR** trong lịch sử với `git log --first-parent`.
- Nhiều người cùng đóng góp một nhánh, không muốn viết lại SHA đã chia sẻ.
- Muốn giữ lịch sử phân nhánh để phục vụ điều tra, audit hoặc tìm nguyên nhân regression.
- Công cụ vận hành dùng merge commit làm một mốc để liên hệ PR, build, phát hành hoặc revert theo quy trình được hỗ trợ.

### 2.3. Đánh đổi

- Lịch sử có thể nhiều merge commit và đồ thị khó đọc nếu PR nhỏ, mở liên tục.
- Một số commit trong feature branch có thể là sửa thử, fixup hoặc trung gian chưa được sắp xếp sạch.
- Việc revert một merge commit phải hiểu **parent chính**; khác với revert một commit thường.

**Lưu ý:** Giữ các commit không có nghĩa mọi commit đã được reviewer đánh giá độc lập. Vẫn cần kiểm tra **diff cuối cùng của PR** và bằng chứng test.

## 3. Squash: biến nhiều commit thành một thay đổi hợp nhất

### 3.1. Cơ chế

Vẫn bắt đầu từ `A` và hai commit `F1`, `F2`:

```text
A --- S                  main
 \
  F1 --- F2              feature/cart-validation
```

`S` là **commit mới** chứa kết quả tổng hợp của PR trên nhánh đích, thông thường có **một parent** (đầu `main` trước khi squash). `S` không phải phép đổi tên `F2`: nó có SHA riêng và không đưa `F1`, `F2` vào ancestry của `main`.

Ví dụ tương tự về ý tưởng trong Git local:

```bash
# Chỉ chạy ở repository sandbox do bạn kiểm soát.
git switch main
git merge --squash feature/cart-validation
git status
git commit -m "fix(checkout): validate cart quantity"
```

`git merge --squash` đưa thay đổi đã gộp vào index/working tree, **không tự tạo commit** như một lần merge thông thường; cần `git commit` để hoàn tất. Bitbucket sẽ thực hiện thao tác squash trong luồng Merge PR theo chiến lược người dùng chọn.

### 3.2. Khi nào phù hợp?

- Nhóm muốn mỗi PR ứng với một **commit logic dễ tra cứu trên `main`**.
- Feature branch có nhiều commit “fix typo”, “address comments”, “re-run tests”, không cần giữ riêng trong lịch sử nhánh đích.
- Đội có thói quen xem lịch sử `main` dạng tuyến tính, tập trung vào thay đổi hoàn chỉnh.
- Muốn đơn giản hóa thao tác revert một PR khi commit `S` còn là thay đổi độc lập và chưa có phụ thuộc phức tạp.

### 3.3. Đánh đổi

- Các commit gốc của feature branch không còn là tổ tiên của `main` sau squash; khó dựa vào các SHA gốc để xác định chính xác điểm tích hợp vào main.
- `git blame` trên `main` có thể quy thay đổi về commit tổng hợp, không phản ánh chi tiết từng commit trung gian ở branch nguồn.
- Nếu cần nghiên cứu lịch sử sửa lỗi qua các commit feature, phải dựa vào nguồn PR, branch còn lưu hoặc bản ghi khác được hệ thống giữ lại.
- Squash không biến các commit gốc thành “chưa từng tồn tại”: chúng có thể vẫn tồn tại trong repository/PR, nhưng **khả năng truy cập và lưu giữ** không nên được mặc định khi source branch bị xóa.

### 3.4. Lưu ý quan trọng với PR Bitbucket

Atlassian lưu ý: nếu bạn **tự squash merge bằng Git local rồi push lên remote**, Bitbucket có thể **không tự nhận PR đã merge** dựa trên đồ thị commit vì ancestry gốc không được nối vào branch đích; PR có thể vẫn ở trạng thái Open dù diff còn rất ít hoặc không còn. Vì vậy khi nhóm dùng PR + review/merge checks, **ưu tiên chọn Squash trong hộp thoại Merge của Bitbucket**, không tự push một squash commit vào nhánh được bảo vệ để “đi tắt”.

### 3.5. Phân biệt squash với amend/rebase

- `git commit --amend` sửa commit gần nhất, viết lại SHA của commit được sửa.
- `git rebase -i` với squash/fixup có thể gộp commit **trên nhánh nguồn**, thay SHA trước khi PR được merge.
- **Squash merge PR** tạo commit tổng hợp **trên nhánh đích** khi hợp nhất PR, không yêu cầu tác giả phải sửa source branch trước đó.

Ba thao tác đều có thể làm lịch sử ngắn lại, nhưng diễn ra ở **bối cảnh khác nhau** và không được thay thế tùy tiện.

## 4. Fast-forward: chỉ dịch chuyển con trỏ nhánh

### 4.1. Điều kiện bắt buộc

Fast-forward chỉ có thể thực hiện khi **đầu nhánh đích hiện tại là tổ tiên của đầu nhánh nguồn**. Ví dụ:

```text
Trước:
A                         main
 \
  F1 --- F2               feature/cart-validation

Sau fast-forward:
A --- F1 --- F2           main, feature/cart-validation
```

Không tạo commit mới. `main` được chuyển thẳng đến `F2`; các commit đã có trên feature branch được giữ nguyên SHA trong lịch sử `main`.

Trong Git local, cách diễn đạt trực tiếp:

```bash
# Minh họa chỉ trong repo sandbox có quyền.
git switch main
git merge --ff-only feature/cart-validation
```

`--ff-only` yêu cầu **chỉ fast-forward**; nếu lịch sử phân kỳ thì từ chối merge, không tự tạo merge commit.

### 4.2. Khi nào fast-forward thất bại?

Giả sử trong khi bạn làm feature, nhóm có commit mới `D1` ở `main`:

```text
A --- D1                  main
 \
  F1 --- F2               feature/cart-validation
```

`D1` không phải tổ tiên của `F2`, nên không thể dịch chuyển `main` đến `F2` mà bỏ qua `D1`. Fast-forward sẽ thất bại.

Đây **không phải lỗi quyền** và không tự chứng minh thay đổi mã có xung đột nội dung. Hai nhánh có thể phân kỳ nhưng sửa các file khác nhau; fast-forward vẫn yêu cầu điều kiện ancestry.

### 4.3. Cách khắc phục có kiểm soát

Trước hết:

```bash
git status -sb
git remote -v
git fetch origin
git log --oneline --graph --left-right origin/main...origin/feature/cart-validation
```

Nếu policy yêu cầu fast-forward:

- Đồng bộ feature branch với `main` theo quy trình nhóm (có thể **rebase** feature lên `origin/main` nếu branch riêng và chính sách cho phép, hoặc **merge** `main` vào feature).
- Giải quyết xung đột và chạy lại test.
- Cập nhật source branch qua PR theo quyền được cấp.
- Xem lại approval và CI trên phiên bản mới, vì rebase có thể làm đổi SHA.
- Thử merge lại khi ancestry và checks đã thỏa.

**Không sử dụng force push lên `main` để “biến nó thành fast-forward”.** Viết lại nhánh chính có thể phá lịch sử chung và vi phạm branch restrictions.

### 4.4. Kiểm chứng điều kiện bằng Git

Sau `git fetch origin`:

```bash
git merge-base --is-ancestor origin/main origin/feature/cart-validation
```

Đối với Git, **exit code 0** nghĩa là đầu `origin/main` hiện tại là tổ tiên của `origin/feature/cart-validation`, phù hợp với điều kiện ancestry cho fast-forward **tại thời điểm kiểm tra**. Exit code 1 nghĩa là không phải tổ tiên; lỗi khác có thể do ref không tồn tại.

Kết quả này **không bảo đảm** Bitbucket sẽ merge: remote có thể thay đổi ngay sau khi bạn kiểm tra, PR có thể còn conflict về chính sách, thiếu approval/CI hoặc người dùng không có quyền merge.

## 5. Bảng so sánh ba phương án chính

| Tiêu chí | Merge commit | Squash | Fast-forward |
| --- | --- | --- | --- |
| Tạo commit mới khi merge | **Có**, commit hợp nhất có nhiều parent | **Có**, commit tổng hợp một parent | **Không**, chỉ chuyển branch ref |
| Các commit feature trở thành ancestry của main | Có | Không, trừ khi đã tồn tại theo đường khác | Có |
| Giữ SHA commit feature | Có | Không đưa SHA gốc vào main | Có |
| Lịch sử main tuyến tính | Không nhất thiết | Thường có, xét theo các lần squash | Có trong trường hợp nhánh nguồn có lịch sử tuyến tính |
| Có cần main là tổ tiên của source | Không bắt buộc | Không bắt buộc cho Squash thường | **Có** |
| Mốc tích hợp PR trong Git | Merge commit | Squash commit | Không có merge commit riêng |
| Dễ đọc mỗi PR như một thay đổi | Có thể nhìn qua merge commit | Thường tốt | Phụ thuộc số commit nguồn và chất lượng commit messages |
| Chi tiết commit trung gian trên main | Giữ | Không giữ theo ancestry | Giữ |
| Revert nguyên PR | Có thể revert merge commit nhưng phải chọn parent chính | Thường revert một commit tổng hợp | Có thể cần revert nhiều commit hoặc phạm vi commit |
| Dễ phù hợp với branch nhiều người dùng chung | Thường thuận tiện | Không yêu cầu viết lại branch nguồn khi merge qua UI | Cần main/source có quan hệ tổ tiên phù hợp |

**Chú giải:** “Tuyến tính” trong bảng nói về cấu trúc commit trên nhánh đích. Nếu source branch tự chứa merge commit hoặc nhóm tích hợp các nhánh khác theo phương án khác, không nên khẳng định toàn bộ lịch sử mã luôn tuyến tính.

### 5.1. Chọn theo nhu cầu thay vì theo sở thích cá nhân

- **Muốn giữ lịch sử chi tiết và ranh giới PR rõ trong commit graph:** cân nhắc **Merge commit**.
- **Muốn một commit gọn cho một thay đổi hoàn chỉnh:** cân nhắc **Squash**.
- **Muốn giữ commit riêng nhưng không thêm merge commit, đồng thời chấp nhận yêu cầu lịch sử không phân kỳ:** cân nhắc **Fast-forward**.
- **Muốn lịch sử tuyến tính ngay cả khi nhánh nguồn đã bị chậm so với nhánh đích:** xem **Rebase, fast-forward** nếu môi trường hỗ trợ và quy định nhóm cho phép tạo SHA mới.

Một đội không nhất thiết áp dụng cùng chiến lược cho mọi repo. Tuy nhiên, nên có **mặc định thống nhất và ngoại lệ được giải thích** để tránh lịch sử khó hiểu hoặc cách rollback không nhất quán.

## 6. Các chiến lược và biến thể khác được Bitbucket Cloud mô tả

Theo tài liệu **Merge a pull request** của Atlassian, Bitbucket Cloud mô tả sáu lựa chọn sau. Danh sách thực tế trong hộp thoại Merge cần được kiểm tra theo repository/flow đang dùng:

| Tên chiến lược | Cơ chế chính | Khi cần lưu ý |
| --- | --- | --- |
| **Merge commit** | Giữ commit nguồn và tạo merge commit. | Lịch sử có thêm điểm merge. |
| **Fast forward** | Chuyển con trỏ destination đến source tip nếu không phân kỳ. | Không đủ điều kiện thì từ chối. |
| **Rebase, merge** | Phát lại commit nguồn lên đích dưới SHA mới, rồi tạo merge commit. | SHA mới ở lịch sử đích; source branch của PR **không bị sửa** bởi thao tác này. |
| **Rebase, fast-forward** | Phát lại commit nguồn lên đích dưới SHA mới, rồi fast-forward đích. | Duy trì lịch sử tuyến tính ở phần tích hợp, không tạo merge commit; source branch không bị sửa. |
| **Squash** | Gộp thay đổi nguồn thành một commit mới trên đích. | Không đưa các commit nguồn thành tổ tiên của đích. |
| **Squash, fast-forward only** | Chỉ squash nếu source không bị chậm so với target; nếu target đã tiến và điều kiện không đạt thì từ chối. | Ngăn squash từ nhánh chưa đồng bộ với target. |

### 6.1. Rebase trên server khác rebase local

Khi chọn **Rebase, merge** hoặc **Rebase, fast-forward** trong hộp thoại Bitbucket, tài liệu Atlassian mô tả thao tác phát lại commit lên destination và **không thay đổi PR source branch**.

Điều này khác với:

```bash
git switch feature/cart-validation
git rebase origin/main
```

Lệnh local viết lại commit trên **nhánh đang checkout** (nếu có commit cần phát lại). Nếu branch đã được push, việc cập nhật remote sau local rebase có thể đòi hỏi thao tác riêng và phối hợp reviewer. Không coi hai hành vi là một.

### 6.2. Squash, fast-forward only không phải Fast-forward thông thường

Hai tùy chọn đều có điều kiện liên quan trạng thái nhánh đích, nhưng:

- **Fast forward:** giữ các commit nguồn và chuyển ref tới source tip, không tạo commit.
- **Squash, fast-forward only:** tổng hợp các commit nguồn vào **một commit mới** nhưng chỉ khi đáp ứng điều kiện đồng bộ nhánh mà chiến lược này yêu cầu.

Hãy nhìn **đồ thị commit sau merge** để phân biệt, không chỉ suy từ chữ “fast-forward” trong tên chiến lược.

### 6.3. Giới hạn trong merge queues

Nếu workspace sử dụng **Bitbucket merge queues**, chiến lược hỗ trợ có thể khác với hộp thoại merge thông thường. Tài liệu merge queues mô tả các chiến lược như **Merge commit**, **Squash**, **Rebase + merge** cho flow dùng hàng đợi. Không suy rằng mọi biến thể của merge dialog đều khả dụng trong merge queue.

Merge queue có thể chạy build trên trạng thái tích hợp dự kiến trước khi hợp nhất; khi được bật cho một nhánh, PR có thể hiển thị thao tác **Add to Merge Queue** thay vì merge trực tiếp. Chi tiết quyền, trigger và trạng thái kiểm tra cần xem tại cấu hình hiện hành.

## 7. Cấu hình chiến lược mặc định tại repository và project

### 7.1. Kiểm tra ở cấp repository

Ví dụ repository private `acme-engineering/checkout-api` đang yêu cầu PR vào `main`. Với người có quyền quản trị repository:

1. Mở đúng workspace và repository trên Bitbucket Cloud.
2. Chọn **Repository settings** (ở giao diện hiện tại có thể qua menu `…` bên cạnh tên repository).
3. Trong phần workflow/tùy chọn PR, tìm **Merge strategies**.
4. Xem **Default merge strategy** hiện tại và danh sách chiến lược mà hộp thoại cho phép chọn.
5. Đối chiếu mục tiêu lịch sử đã thống nhất với team; thay đổi mặc định nếu được phê duyệt.
6. Lưu cấu hình, mở lại để xác minh, ghi ngày/người chỉnh và lý do.
7. Dùng PR sandbox để kiểm tra chiến lược được **chọn sẵn** trong hộp thoại Merge và kết quả Git thực tế.

**Cẩn trọng:** “Default merge strategy” là lựa chọn được đề xuất/chọn sẵn khi merge, không tự chứng minh mọi phương án khác đã bị cấm. Nếu tổ chức muốn cưỡng chế một kiểu lịch sử, phải xác minh **khả năng giới hạn chiến lược** hoặc dùng chính sách/kiểm soát bổ sung phù hợp; không cho rằng chỉ đổi default là đủ.

### 7.2. Kiểm tra ở cấp project

Theo tài liệu Bitbucket Cloud **Set up a merge strategy for a project**, project admin có thể:

1. Mở đúng **project** trong workspace.
2. Vào **Project settings → Workflow → Merge strategies** (tên menu có thể thay đổi).
3. Chọn `Default merge strategy` cho project.
4. Lưu và kiểm tra kết quả.

Tài liệu mô tả cài đặt project được phản ánh ở repository **tạo mới trong project**. Với repository **được thêm vào project đã tồn tại**, có thể cần vào repository đó và **chọn kế thừa cài đặt project** để áp dụng.

**Không mặc định thay một cấu hình project sẽ đổi mọi repo cũ**, và không coi project-level strategy thay thế việc quản lý branch restrictions/merge checks của từng repository.

### 7.3. Ghi nhận cấu hình trước/sau

| Trường audit | Ví dụ |
| --- | --- |
| Workspace | `acme-engineering` |
| Project | `COMMERCE` |
| Repository | `checkout-api` |
| Target branch | `main` |
| Merge strategy project | `Squash` — nếu đã cấu hình và có hiệu lực |
| Merge strategy repo | Kế thừa project / cấu hình riêng (quan sát thực tế) |
| Chiến lược được chọn sẵn ở PR | `Squash` |
| Chiến lược được sử dụng thật | `Squash` hoặc lựa chọn khác có lý do |
| Merge checks | Approval, build, task, branch restrictions tương ứng |
| Phê duyệt/cập nhật | Người quản trị, ngày và lý do |

Nếu PR được merge bằng chiến lược khác với mặc định, hãy ghi **lựa chọn thực tế** cùng PR/commit để việc audit không phải suy đoán từ config hiện tại.

## 8. Thực hiện merge pull request trên Bitbucket

### 8.1. Checklist trước khi chọn chiến lược

Trước khi nhấn Merge:

- [ ] Xác minh đúng **workspace, source repository/branch, destination repository/branch**.
- [ ] Đọc **diff PR hiện tại** và các commit thay đổi sau review.
- [ ] Các reviewer cần thiết đã xem **phiên bản mới nhất**.
- [ ] Approval và task được kiểm tra theo chính sách; không suy từ danh sách reviewer được mời.
- [ ] Trạng thái build/Bitbucket Pipelines gắn với **commit hoặc merge-result** mà chính sách yêu cầu.
- [ ] Không có secret, thay đổi quyền hoặc dữ liệu ngoài phạm vi chưa được review.
- [ ] Đã hiểu tác động tới webhook, runner, deployment hoặc release tag nếu liên quan.
- [ ] Chiến lược dự định phù hợp Git history và được cho phép ở repo/flow đang sử dụng.
- [ ] Có kế hoạch xử lý nếu fast-forward không khả thi, có conflict hoặc CI chưa đạt.

### 8.2. Các bước trên giao diện

1. Mở PR đã được xem xét.
2. Kiểm tra merge checklist/merge checks; nếu đang cảnh báo hoặc chưa đạt, xác minh **điều kiện nào thật sự cưỡng chế** theo gói và chính sách nhóm.
3. Khi có quyền và PR đủ điều kiện, chọn **Merge** hoặc thao tác tương ứng của flow hiện tại.
4. Trong hộp thoại, xem **Merge strategy** rồi chọn **Merge commit**, **Squash** hoặc **Fast forward** theo policy; nếu dùng biến thể khác phải hiểu cơ chế của biến thể đó.
5. Kiểm tra thông điệp commit được đề nghị. Với merge commit hoặc squash, thông điệp nên nêu mục tiêu PR và tham chiếu issue khi phù hợp.
6. Quyết định tùy chọn **Close source branch** khi có sẵn và khi nhánh nguồn không còn cần thiết. Không xóa nhánh đang được PR khác hoặc đồng nghiệp sử dụng.
7. Xác nhận merge, xem trạng thái PR và mở trang Commits/Branches để xác minh **SHA đích và cấu trúc commit**.
8. Nếu có CI/CD sau merge, quan sát Pipelines, deployment và webhook phù hợp thay vì coi nút Merge là kết thúc phát hành.

Nếu branch có **merge queue** đang hoạt động, thao tác có thể là thêm PR vào hàng đợi và chờ build của queue, không phải chọn Merge trực tiếp.

### 8.3. Phân biệt quyền merge và merge strategy

Theo tài liệu Atlassian, người có **Write** hoặc **Admin** ở repository có thể merge PR trong những điều kiện phù hợp, nhưng branch restrictions và merge checks có thể giới hạn việc đó. Cấu hình strategy không tự cấp thêm quyền.

Một developer có thể thấy dropdown strategy nhưng vẫn không thể merge nếu:

- Chưa đủ approval.
- Build bị fail/pending hoặc không đáp ứng điều kiện run mới nhất.
- Có task chưa xử lý.
- Không có quyền merge vào destination branch.
- Fast-forward không đủ điều kiện ancestry.
- PR có conflict hoặc source branch đã thay đổi trong lúc thao tác.

Không chọn chiến lược khác để né điều kiện về chất lượng/phân quyền.

## 9. Kiểm chứng lịch sử Git sau khi PR được merge

Sau khi Bitbucket báo PR merged, dùng bản clone có quyền và fetch:

```bash
git remote -v
git fetch origin
git log --oneline --graph --decorate --all -25
git log --first-parent --oneline origin/main -15
```

**Đọc kết quả:**

- Với **Merge commit**, thường thấy commit hợp nhất nối hai nhánh. `git log --first-parent` giúp xem trục các lần tích hợp trên nhánh đích.
- Với **Squash**, thường thấy commit tổng hợp `S` trên `main`; các SHA của feature branch có thể không còn reachable từ `main`.
- Với **Fast-forward**, `main` trỏ đến commit cuối của feature branch, không có merge commit riêng cho PR.

### 9.1. Xem parent của một commit

```bash
# Thay <SHA> bằng SHA thực của commit đang điều tra.
git show -s --format='%H%nParents: %P%nSubject: %s' <SHA>
```

Trong Git Bash/macOS/Linux, dùng dấu nháy đơn như trên. Nếu PowerShell diễn giải dấu nháy/`%` khác, có thể dùng dấu nháy kép phù hợp. Không nhập nguyên ký hiệu `<SHA>` với dấu ngoặc nhọn: đây là placeholder cần thay bằng SHA thật.

Một commit merge thường có **hai parent SHA** (trong tình huống thông thường). Commit squash có một parent (trừ trường hợp đặc biệt như root), và một commit feature bình thường cũng có một parent. **Không thể xác định chắc chắn “squash” chỉ từ số parent bằng 1**; cần đối chiếu PR, commit graph và nội dung.

### 9.2. Kiểm tra commit nguồn có nằm trong main không

Nếu bạn còn SHA của commit feature gốc:

```bash
git merge-base --is-ancestor <FEATURE_SHA> origin/main
```

Exit code 0 cho biết `FEATURE_SHA` là tổ tiên của `origin/main`; khi đó commit gốc đã nằm trong lịch sử main. Exit code 1 nghĩa không phải tổ tiên. Nếu commit không tồn tại trong clone, Git sẽ báo lỗi khác.

Với squash, commit gốc **thường không** là ancestor dù code tương đương đã được tích hợp. Với merge commit/fast-forward, commit feature thường trở thành ancestor, **trừ khi có thao tác viết lại hoặc các tình huống lịch sử khác**.

### 9.3. Xác minh nội dung chứ không chỉ topology

Sau merge, nhóm còn cần:

- Xác nhận file/behavior kỳ vọng nằm trên `origin/main` mới nhất.
- Xem CI run, artifact và commit mà pipeline đã kiểm tra.
- Xác minh release tag hoặc deployment tham chiếu commit phù hợp.
- Nếu có migration/secret/runner, đánh giá trạng thái vận hành thực tế.
- Kiểm tra PR/issue được liên kết và ghi nhận chiến lược merge đã dùng.

Mục tiêu là trả lời **mã nào đã tích hợp, lịch sử nào đã tạo ra, và điều gì đã được triển khai**, không chỉ nhìn nhãn “Merged”.

## 10. Tác động đến revert, audit và điều tra lỗi

### 10.1. Revert merge commit

Git có thể yêu cầu chỉ định **mainline parent** khi revert merge commit vì một commit có nhiều parent:

```bash
# Ví dụ nghiên cứu trong SANDBOX; KHÔNG chạy trực tiếp trên main production.
git revert -m 1 <MERGE_COMMIT_SHA>
```

`-m 1` chọn parent thứ nhất làm đường nền để tính phép đảo thay đổi; trong một merge PR thông thường, parent thứ nhất thường là nhánh đích trước merge. **Không áp dụng máy móc** nếu lịch sử lạ hoặc merge commit được tạo theo hướng khác: kiểm tra `git show`, parent, diff và tác động về sau.

Revert tạo **một commit mới đảo thay đổi**, không xóa lịch sử cũ. Nếu sau merge đã có commit khác phụ thuộc vào code này, revert có thể gây conflict hoặc làm hệ thống lỗi. Thực hiện theo quy trình PR/rollback đã được cấp phép.

### 10.2. Revert squash commit

Với một commit tổng hợp thông thường:

```bash
# Ví dụ SANDBOX, thay SHA và chạy theo quy trình review.
git revert <SQUASH_COMMIT_SHA>
```

Lợi thế là một thay đổi PR thường có một commit mục tiêu. Nhưng nếu squash chứa cả migration dữ liệu hoặc có thay đổi sau đó dựa vào tính năng, **revert một commit không tự khôi phục dữ liệu hay dịch vụ an toàn**.

### 10.3. Revert fast-forward

Fast-forward không tạo merge commit riêng, nên việc đảo **toàn bộ PR** có thể cần xác định **dải commit** của feature branch hoặc dùng cơ chế revert PR được nền tảng hỗ trợ khi có. Không chọn ngẫu nhiên một commit cuối vì có thể bỏ sót commit đầu.

Ví dụ phương án phân tích (không phải lệnh hoàn tác sản xuất):

```bash
git log --oneline --reverse <BASE_SHA>..<FEATURE_TIP_SHA>
```

Ghi lại base và tip thực từ lịch sử/PR trước khi chọn cách đảo từng commit, xử lý phụ thuộc và kiểm tra test. Mọi cách rollback phải xem schema, migration, secret và tác động runtime riêng.

### 10.4. Liên hệ với audit

| Câu hỏi điều tra | Merge commit | Squash | Fast-forward |
| --- | --- | --- | --- |
| “Khi nào PR vào main?” | Nhìn merge commit + PR metadata | Nhìn squash commit + PR metadata | Cần PR metadata, SHA/timestamp/ref update để phân biệt ranh giới PR |
| “Commit trung gian có gì?” | Có trong ancestry main | Có thể cần xem source PR/branch | Có trong ancestry main |
| “Ai phê duyệt?” | **Không** thể suy từ git log; cần Bitbucket review record | Tương tự | Tương tự |
| “Build nào pass?” | Cần CI run gắn revision phù hợp | Tương tự | Tương tự |
| “Có thể revert cả PR bằng một commit?” | Có thể revert merge commit với mainline phù hợp | Thường revert squash commit | Thường cần xác định tập commit hoặc công cụ PR |

**Git history không chứa toàn bộ dữ liệu review.** Approval, comments, tasks, merge checks, pipeline logs và quyết định triển khai cần được lưu/tra ở hệ thống tương ứng.

## 11. Ảnh hưởng tới Pipelines, webhook, runner và bảo mật

### 11.1. CI có thể chạy trên revision khác nhau

Giả sử:

```text
PR feature HEAD: F2
PR test run:      PASS trên F2
Sau merge:
  Merge commit:  M
  Squash:        S
  Fast-forward:  F2
```

Với Merge commit hoặc Squash, SHA trên `main` có thể là **commit mới** so với SHA đã được test ở source branch. Test PR xanh ở `F2` không tự bảo đảm nội dung sau hợp nhất ở `M` hoặc `S` chạy đúng với những thay đổi mới trên `main`, đặc biệt nếu destination đã tiến trước merge.

Đội nên xác định rõ:

- Pipeline nào chạy **trên PR** và commit nào được build.
- Pipeline nào chạy **trên main sau merge** và có điều kiện bắt buộc không.
- Có **merge queue** hoặc kiểm tra merge-result trước khi cập nhật main không.
- Có bước tạo release artifact, ký artifact hoặc kiểm tra bảo mật theo SHA/tag nào.
- Khi có failure sau merge, ai được phép rollback hoặc ngăn deploy tiếp.

### 11.2. Webhook và runner

Một sự kiện merge/push có thể kích hoạt webhook hoặc pipeline, phụ thuộc loại sự kiện đăng ký và cấu hình. Lựa chọn merge strategy làm **đồ thị commit và SHA thay đổi**, nhưng không nên suy rằng nó tự cấp quyền mới cho runner hoặc đổi phạm vi secret.

Tích hợp phải tránh phụ thuộc vào giả định **“mọi PR luôn có merge commit”**:

- Với squash hoặc fast-forward, có thể **không có merge commit**.
- Job dùng Git history để tìm mốc phát hành phải hỗ trợ chiến lược được phép.
- Webhook consumer phải xử lý event/commit idempotently và xác minh nguồn sự kiện.
- Runner/CI cần dùng credential quyền tối thiểu; không đưa token/secret vào PR hoặc log.
- Nếu quy trình release dựa vào first-parent commit graph, cần thử nghiệm với chiến lược thực tế.

### 11.3. Review và branch restrictions không biến mất

Chọn squash hoặc fast-forward **không** thay thế:

- Quyền Write/Admin và quyền merge vào branch được bảo vệ.
- Review độc lập, default/required reviewers nếu nhóm có chính sách.
- Merge checks: approval, task, build status và các kiểm tra được hỗ trợ.
- Bảo mật nguồn và secret, scan dependency/Code Insights.
- Phê duyệt vận hành cho migration hoặc deployment production.

Một commit sạch về hình thức vẫn có thể chứa lỗ hổng; một đồ thị đẹp không phải bằng chứng mã an toàn.

## 12. Khi nào chọn chiến lược nào? Ma trận quyết định

| Tình huống | Gợi ý | Lý do và lưu ý |
| --- | --- | --- |
| PR chứa nhiều commit sửa code/test có ý nghĩa cần audit riêng | **Merge commit** | Giữ lịch sử chi tiết và mốc PR; chấp nhận đồ thị có nhánh. |
| PR nhỏ được chỉnh nhiều lần theo review, nhóm muốn một commit cho một PR | **Squash** | Main dễ đọc, nhưng mất ancestry commit feature. |
| Nhóm yêu cầu lịch sử tuyến tính và giữ từng commit được chuẩn bị kỹ | **Fast-forward** | Không tạo merge commit; cần main là tổ tiên của source. |
| Source chậm hơn main, team vẫn muốn lịch sử tuyến tính | **Rebase, fast-forward** nếu hỗ trợ | Server có thể tạo SHA mới; đánh giá tính phù hợp với CI/audit. |
| Nhóm ưu tiên theo dõi mốc tích hợp PR bằng merge commit | **Merge commit** hoặc biến thể rebase + merge | Có điểm merge, nhưng rebase có thể đổi SHA của commit nguồn trên đích. |
| Repo quản lý dữ liệu/production cần rollback rõ, commit feature nhiều fixup | **Squash** có thể hữu ích | Không thay thế migration plan, test và release gate. |
| Repo dùng merge queue | **Chiến lược queue hỗ trợ** | Không chọn một phương án không được queue cho phép. |
| Nhánh feature đang chia sẻ cho nhiều đồng đội | Tránh **local rebase/force push** tùy tiện; Merge commit thường dễ phối hợp | Đây là quy tắc phối hợp nhánh nguồn, không phải lệnh cấm mọi server-side merge strategy. |

### 12.1. Cây quyết định ngắn

```mermaid
flowchart TD
    A["PR sẵn sàng, checks đạt"] --> B{"Repo/flow cho phép<br/>những chiến lược nào?"}
    B --> C{"Muốn giữ commit<br/>nguồn trên main?"}
    C -- "Không" --> D["Squash"]
    C -- "Có" --> E{"Cần merge commit<br/>làm mốc tích hợp?"}
    E -- "Có" --> F["Merge commit"]
    E -- "Không" --> G{"Main là tổ tiên<br/>của source tip?"}
    G -- "Có" --> H["Fast-forward"]
    G -- "Không" --> I["Đồng bộ hoặc dùng<br/>chiến lược khác được phép"]
    D --> J["Kiểm tra lịch sử và CI sau merge"]
    F --> J
    H --> J
    I --> B
```

Cây trên hướng dẫn **tư duy lựa chọn**, không tự thay cho cấu hình thực tế và quyền được cấp.

## 13. Case study: ba PR vào checkout-api

### 13.1. Bối cảnh

Nhóm Commerce quản lý Bitbucket private `acme-engineering/checkout-api`. Mọi thay đổi tới `main` phải qua PR, reviewer phù hợp và pipeline kiểm thử. Nhóm có ba thay đổi:

| PR | Nội dung | Lịch sử nguồn | Rủi ro |
| --- | --- | --- | --- |
| **PR #101** | Bổ sung validation quantity và unit test | `F1` validation, `F2` tests, `F3` docs | Cần truy vết các quyết định sửa API. |
| **PR #102** | Sửa chính tả tài liệu endpoint | `D1`, `D2`, `D3` là các lần fix nhỏ | Runtime thấp, cần main gọn. |
| **PR #103** | Thêm cấu hình test branch trong Pipelines | `C1` cấu hình, `C2` test | Có rủi ro trigger/runner; main đã nhận commit mới. |

### 13.2. Quyết định được đề xuất

**PR #101 → Merge commit**

Lý do: Giữ các commit kiểm thử/logic để điều tra khi validation gây regression. Reviewer đã xem diff cuối và pipeline đạt trên revision cần thiết. Merge commit tạo mốc tích hợp rõ.

**PR #102 → Squash**

Lý do: Ba commit nhỏ cùng phục vụ một thay đổi tài liệu; main nhận một commit dễ tra cứu. Không cần đưa các commit fixup trung gian thành ancestry của main.

**PR #103 → Kiểm tra điều kiện trước khi chọn**

Nếu mục tiêu là fast-forward nhưng `main` có commit mới không nằm trong feature, PR **chưa đủ điều kiện** cho fast-forward. Cần đồng bộ source theo chính sách, re-review cấu hình Pipelines, chạy CI và xác minh quyền runner/secret. Nếu nhóm cho phép Merge commit và muốn giữ lịch sử nguồn, đây là một lựa chọn khác; không mặc định chuyển chiến lược chỉ để tránh test/review.

### 13.3. Ghi quyết định vào PR

Ví dụ phần mô tả (dữ liệu giả định):

```markdown
## Merge strategy
- Dự kiến: Squash.
- Lý do: Các commit của PR đều sửa cùng một lỗi tài liệu,
  mong muốn một commit logic trên main.
- Không thay đổi API/runtime, không migration.
- Reviewer: [người được cấp phép] đã kiểm tra diff.
- CI: [link run thực, commit SHA và trạng thái].
- Sau merge: xác minh một squash commit trên main,
  PR đã đóng và pipeline main theo quy định.
```

Mô tả này hữu ích khi nhóm cần giải thích tại sao chiến lược của một PR khác mặc định; không nên biến mọi PR nhỏ thành một biên bản dài nếu chính sách không yêu cầu.

## 14. Bài thực hành: nhận diện đồ thị và chọn merge strategy

**Bối cảnh lab:** Repository sandbox `devops-lab/merge-playground` có branch `main` và nhánh thử `feature/example`. Người học có quyền làm bài trong sandbox, không có quyền bỏ qua bảo vệ branch thật.

### Phần A — Phân tích ba đồ thị

Với chung trạng thái ban đầu:

```text
A             main
 \
  B --- C     feature/example
```

Nhiệm vụ:

1. Vẽ trạng thái `main` sau **Merge commit**, ghi tên commit mới và hai parent.
2. Vẽ trạng thái sau **Squash**, ghi tên commit tổng hợp và chỉ ra `B`/`C` có là ancestor của main hay không.
3. Vẽ trạng thái sau **Fast-forward**, giải thích vì sao không có commit hợp nhất mới.
4. Tính xem chiến lược nào có SHA `C` trở thành tip của main trong trạng thái đơn giản này.

### Phần B — Kiểm tra chiến lược mặc định trong Bitbucket

Nếu có quyền quản trị trên sandbox:

1. Mở **Project settings → Merge strategies** và ghi default nếu giao diện hỗ trợ.
2. Mở **Repository settings → Merge strategies**, xác định repo đang kế thừa hay dùng cấu hình riêng nếu tính năng có.
3. Lưu trạng thái trước thay đổi; nếu được phép, chọn một chiến lược mặc định trong repo sandbox.
4. Tạo PR thử từ nhánh feature; quan sát chiến lược được chọn sẵn trong hộp thoại.
5. Chỉ merge PR demo khi policy cho phép và đã hoàn tất test; đối chiếu lịch sử bằng Git.

Nếu không có quyền Admin, chỉ **quan sát cấu hình được cấp quyền xem** hoặc dùng đồ thị giả định, không yêu cầu/chiếm credential của quản trị viên.

### Phần C — Kiểm chứng bằng Git local

Với sandbox có sẵn hai branch và không có thay đổi chưa commit, có thể dùng các lệnh quan sát:

```bash
git fetch origin
git log --oneline --graph --decorate --all -20
git merge-base --is-ancestor origin/main origin/feature/example
git log --first-parent --oneline origin/main -10
```

Sau một lần merge thử, lấy SHA trên main:

```bash
git log -1 --format="%H %P %s" origin/main
```

Nếu PR đã merge trên Bitbucket nhưng `origin/main` local còn cũ, chạy `git fetch origin` trước rồi xem lại. Đối chiếu PR metadata khi không thể kết luận chỉ từ cấu trúc commit.

### Phần D — Tình huống fast-forward thất bại

Giả sử trong lúc làm feature, `main` nhận `D`:

```text
A --- D               main
 \
  B --- C             feature/example
```

Nhiệm vụ:

1. Giải thích vì sao `git merge --ff-only feature/example` từ main bị từ chối.
2. Đề xuất cách cập nhật feature branch theo chính sách nhóm.
3. Phân biệt **xung đột nội dung** và **không đạt điều kiện ancestry**.
4. Chỉ rõ lúc nào cần chạy lại CI và xin reviewer xem lại.
5. Không sử dụng `git push --force origin main` làm lời giải.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Cơ chế Git | Vẽ đúng parent/commit/ref của cả ba chiến lược. |
| Điều kiện fast-forward | Biết kiểm tra ancestry, không nhầm với permission hay conflict. |
| Cấu hình Bitbucket | Phân biệt default ở project/repo với chiến lược được dùng thật. |
| Review & CI | Biết xác nhận approval, merge checks, pipeline và SHA mới nhất. |
| Audit | Biết đối chiếu `git log`, parent và PR metadata. |
| An toàn | Không force-push nhánh chính, không bypass branch restrictions. |
| Lựa chọn | Có lý do cho chiến lược đề xuất, không chọn chỉ theo thói quen. |

## 15. Khắc phục sự cố và ngộ nhận

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| **Fast-forward bị từ chối** | Main không phải tổ tiên của source tip | Fetch, kiểm tra graph, đồng bộ/rebase/merge theo policy, chạy lại test. |
| **Merge conflict** | Hai nhánh sửa cùng vùng hoặc thao tác file xung đột | Xem file conflict, giải quyết tại nhánh được phép, kiểm thử rồi cập nhật PR. |
| **Không thấy chiến lược mong muốn** | Flow hiện tại, quyền/gói/cấu hình chỉ có một số tùy chọn | Kiểm tra Repository/Project settings và hướng dẫn nền tảng. |
| **Default ở project không phản ánh trên repo cũ** | Repository chưa chọn kế thừa setting project | Xác minh cấu hình inheritance tại repo theo tài liệu. |
| **Có thể chọn Squash nhưng PR vẫn bị chặn** | Merge checks hoặc branch restrictions chưa đạt | Kiểm tra điều kiện thực, không đổi strategy để bypass. |
| **PR vẫn Open sau squash local và push main** | Bitbucket không tự nhận ancestry PR sau squash local | Dùng luồng Merge PR của Bitbucket; xử lý PR tồn đọng theo maintainer. |
| **Không thấy merge commit sau merge** | Đã chọn Squash/Fast-forward hoặc biến thể FF | Đối chiếu PR strategy và SHA thực; không tự cho là merge lỗi. |
| **Commit SHA của feature không nằm trong main** | Squash hoặc rebase tạo commit mới | Kiểm tra squash commit, PR metadata và diff thực. |
| **Merge đã xong nhưng pipeline chưa chạy** | Cấu hình trigger không áp dụng hoặc CI đang chờ | Kiểm tra `bitbucket-pipelines.yml`, status, runner và event. |
| **Pipeline PR xanh nhưng main lỗi sau merge** | SHA/merge-result khác, main vừa có thay đổi hoặc môi trường khác | Xem build main, artifact, rollout và xử lý sự cố theo runbook. |
| **Xóa branch sau squash mà `git branch -d` từ chối** | Git không thấy commit source trở thành ancestor của main | Đối chiếu PR đã merge và dữ liệu cần giữ, không dùng `-D` trước khi xác minh. |
| **Revert merge commit báo yêu cầu -m** | Merge commit có nhiều parent | Xác định mainline parent đúng trong sandbox/quy trình rollback. |
| **Không thể revert cả PR fast-forward chỉ bằng tip commit** | PR có nhiều commit và không có merge commit riêng | Xác định base/tip và kế hoạch revert theo commit range, có test. |

### Bộ lệnh chẩn đoán ít rủi ro

```bash
git status -sb
git remote -v
git fetch origin
git branch -vv
git log --oneline --graph --decorate --all -25
git log --first-parent --oneline origin/main -15
```

Các lệnh quan sát và fetch trên giúp xác minh trạng thái local/remote nhưng **không tự hợp nhất mã** vào nhánh đang checkout. Đừng chạy `git reset --hard` hoặc `git push --force` chỉ để đồ thị “trông đúng”.

## 16. Câu hỏi tự kiểm tra

**1. Merge commit giữ lại những gì so với Squash?**  
Giữ các commit feature trong ancestry của nhánh đích, đồng thời tạo merge commit nối hai lịch sử. Squash thường tạo một commit tổng hợp mới, không đưa các SHA feature gốc thành tổ tiên của main.

**2. Khi nào Fast-forward hợp lệ?**  
Khi đầu nhánh đích là tổ tiên của đầu nhánh nguồn tại thời điểm merge; điều kiện này cần kiểm tra lại nếu branch vừa được cập nhật.

**3. Vì sao nhánh không có xung đột nội dung vẫn có thể không fast-forward được?**  
Vì fast-forward cần quan hệ ancestry, không chỉ cần mã có thể hợp nhất. Hai nhánh phân kỳ ở những file khác nhau vẫn không đạt điều kiện.

**4. Squash có tạo merge commit hai parent không?**  
Không, squash PR thường tạo một commit tổng hợp mới trên destination với một parent.

**5. Tại sao `git merge --squash` trong máy local không luôn khiến Bitbucket đánh dấu PR merged?**  
Vì không có đường ancestry nối commit gốc của feature vào main, nên cơ chế dựa vào commit graph có thể không xác định PR đã được tích hợp. Nên merge qua UI của Bitbucket.

**6. Default merge strategy ở repository có tự ngăn chọn strategy khác không?**  
Không nên giả định. Default là lựa chọn mặc định; việc có thể chọn phương án khác phụ thuộc khả năng và chính sách thực tế của repo/flow.

**7. Rebase, fast-forward khác Fast-forward thường ở điểm nào?**  
Rebase trên server phát lại các commit nguồn lên đích thành SHA mới trước khi fast-forward, còn Fast-forward thường di chuyển ref đến commit nguồn hiện có nếu đủ điều kiện ancestry.

**8. Squash, fast-forward only khác Squash thường như thế nào?**  
Nó chỉ cho squash khi các điều kiện đồng bộ nhánh đích được đáp ứng; Squash thường có thể hợp nhất khi lịch sử nguồn/đích phân kỳ, nếu giải quyết được xung đột.

**9. Vì sao reviewer vẫn phải kiểm tra CI sau khi chọn Merge commit hoặc Squash?**  
Vì commit trên main có thể có SHA khác với commit source đã chạy test; cần xem pipeline/merge-result và rủi ro phát sinh sau hợp nhất.

**10. Chọn merge strategy có tự bypass approval hoặc branch restrictions không?**  
Không. Merge checks, quyền và branch restrictions là các lớp điều kiện riêng.

**11. Revert merge commit có gì đặc biệt?**  
Thường phải xác định mainline parent (`git revert -m <parent-number>`), vì merge commit có nhiều parent. Cần hiểu lịch sử và tác động trước khi chạy.

**12. Squash có đảm bảo rollback production chỉ cần một lệnh không?**  
Không. Dù có một squash commit, migration, dữ liệu, artifact và các thay đổi phụ thuộc có thể yêu cầu quy trình xử lý riêng.

**13. Vì sao cần ghi chiến lược thực tế vào hồ sơ PR khi audit?**  
Vì cấu hình mặc định có thể thay đổi theo thời gian; chiến lược thực sự dùng quyết định đồ thị commit, không thể suy chỉ từ setting hiện tại.

**14. Khi dùng merge queue có được mặc định chọn tất cả chiến lược trong Merge dialog không?**  
Không. Merge queue có thể hỗ trợ một tập chiến lược khác; cần xem cấu hình queue và tài liệu áp dụng.

## Tài liệu tham khảo

1. [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — Mô tả các merge strategies, điều kiện merge và lưu ý squash qua CLI.
2. [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — Cài đặt repository, chiến lược mặc định và các mục workflow liên quan.
3. [Set up a merge strategy for a project — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/) — Merge strategy ở project và việc kế thừa ở repository.
4. [Git fast forwards and branch management — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/git-fast-forwards-and-branch-management/) — Điều kiện fast-forward trong Git.
5. [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge checks, yêu cầu và mức cưỡng chế.
6. [Manage pull requests with merge queues — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/) — Hàng đợi, kiểm tra và chiến lược hỗ trợ trong merge queue.

## Tóm tắt

**Merge commit**, **Squash** và **Fast-forward** có thể đưa cùng một thay đổi lên `main` nhưng tạo ra **lịch sử Git khác nhau**. Merge commit giữ các commit nguồn và tạo mốc tích hợp; Squash tạo một commit tổng hợp mới; Fast-forward chỉ di chuyển con trỏ nếu nhánh đích là tổ tiên của nhánh nguồn. Bitbucket Cloud còn mô tả những biến thể rebase và squash có điều kiện, nên cần chọn **chiến lược thực sự được repository hoặc merge queue hỗ trợ**, phù hợp quy tắc nhóm. Cấu hình default ở project/repository, quyền merge, branch restrictions, merge checks và Pipelines là các lớp riêng cần xác minh. Sau mỗi lần merge, hãy đối chiếu **PR, commit graph, SHA, kết quả CI và trạng thái triển khai** để quản lý thay đổi, audit và phát hành DevOps một cách an toàn.
