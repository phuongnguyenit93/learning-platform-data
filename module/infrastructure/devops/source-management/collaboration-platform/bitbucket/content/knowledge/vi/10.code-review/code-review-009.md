# Kiểm tra lại thay đổi mới sau vòng phản hồi trong code review Bitbucket

## Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Giải thích tại sao **mỗi lần push sau khi nhận phản hồi** có thể làm thay đổi nội dung cần review và bằng chứng kiểm thử của pull request (PR).
2. Xác định chính xác **commit đã xem trước đó** và **commit mới nhất** của source branch, phân biệt diff giữa hai thời điểm với diff tổng thể của PR.
3. Kiểm tra tác giả đã xử lý comment, task và câu hỏi thiết kế **đúng yêu cầu**, chứ không chỉ đánh dấu chúng đã hoàn tất.
4. Đánh giá ảnh hưởng tới test, Bitbucket Pipelines, merge checks, branch restrictions, phân quyền và các cấu hình vận hành như webhook, runner hoặc secret.
5. Xử lý phù hợp khi commit được **amend, rebase, squash hoặc force-push**, khiến lịch sử và diff thay đổi so với vòng review trước.
6. Ghi nhận kết luận review lại có thể kiểm chứng, yêu cầu bổ sung thay đổi khi cần và chỉ phê duyệt theo chính sách trên **phiên bản mã đã thực sự xem**.

Bài thuộc chương **Rà soát mã** của mô-đun **COLLABORATION_BITBUCKET**. Bitbucket hỗ trợ cộng tác phát triển qua workspace, repository Git, phân quyền, branch, PR và code review. Trong vòng đời một PR, việc đối chiếu những thay đổi mới sau phản hồi là bước quan trọng để các điều kiện review, merge checks, CI/CD và phát hành của nhóm phản ánh đúng phiên bản mã sắp được merge.

> **Phạm vi:** Hướng dẫn dùng **Bitbucket Cloud** và Git, tập trung vào nguyên tắc review lại có thể kiểm chứng. Tên mục giao diện, khả năng xem các thay đổi kể từ lần review, cách xử lý approval sau push và tính cưỡng chế của merge checks phụ thuộc phiên bản/gói/cài đặt repository. Không giả định mọi workspace đều có nút “changes since last review” hay tự động hủy approval khi source branch đổi. Mọi repository, người dùng, hash và kết quả kiểm thử minh họa trong bài đều giả định.

## 1. Vòng phản hồi code review diễn ra như thế nào?

Một vòng review điển hình:

1. Tác giả mở PR từ `feature/order-validation` vào `main`.
2. Reviewer xem diff, đọc mô tả PR và đưa comment tại các dòng cần làm rõ.
3. Tác giả sửa mã, bổ sung test, tạo commit rồi push lên source branch.
4. Bitbucket cập nhật diff/commit của PR; pipeline có thể được kích hoạt tùy cấu hình.
5. Reviewer **kiểm tra lại** những thay đổi mới, so chúng với yêu cầu đã góp ý và đánh giá tác động phát sinh.
6. Nếu đạt, reviewer gửi approval hoặc xác nhận theo quy trình. Nếu chưa đạt, reviewer tiếp tục phản hồi.
7. Chỉ khi quyền merge và các **merge checks** được đáp ứng, người có trách nhiệm mới thực hiện merge.

Điểm cần nhớ: **PR không đứng yên**. Ngay cả khi tiêu đề và mục đích không đổi, source branch có thể nhận thêm commit, thay đổi nội dung test hoặc được rebase.

### 1.1. Sơ đồ một vòng phản hồi

```mermaid
flowchart TD
    A["PR tại commit A<br/>Reviewer đọc diff"] --> B["Comment / task / yêu cầu chỉnh sửa"]
    B --> C["Tác giả sửa và push commit B"]
    C --> D["Reviewer xác minh<br/>A → B và diff PR hiện tại"]
    D --> E{"Phản hồi đã được<br/>xử lý đúng?"}
    E -- "Chưa" --> F["Comment mới / yêu cầu thêm test"]
    F --> C
    E -- "Rồi" --> G{"CI mới nhất và<br/>merge checks phù hợp?"}
    G -- "Chưa" --> H["Chờ kết quả / khắc phục lỗi"]
    H --> D
    G -- "Đạt" --> I["Approval hoặc chốt review<br/>theo chính sách"]
    I --> J["Người có quyền tiến hành merge"]
```

Sơ đồ là quy trình nghiệp vụ, không phải mô tả một nút tự động. Việc Bitbucket hiển thị approval, chặn merge và reset approval có thể khác nhau theo cấu hình thực tế.

### 1.2. Bốn trạng thái không được đánh đồng

| Trạng thái | Ý nghĩa | Không chứng minh được |
| --- | --- | --- |
| **Comment đã được tác giả trả lời** | Có nội dung phản hồi trên PR | Mã đã được sửa đúng hoặc test đã chạy. |
| **Task được đánh dấu hoàn tất** | Một mục công việc được đánh dấu đã xử lý | Người reviewer đã kiểm tra kết quả xử lý. |
| **Reviewer từng approve** | Có approval được ghi tại một thời điểm | Reviewer đã xem commit mới được push sau đó. |
| **Pipeline xanh** | Các bước trong run cụ thể đã thành công | Mọi rủi ro bảo mật/nghiệp vụ được review hoặc run gắn với commit mới nhất. |

**Chỉ “comment resolved” không phải tiêu chí kết thúc review**; phải kiểm tra cả nội dung sửa và hậu quả của nó.

## 2. Xác định phiên bản đã xem và phiên bản đang được đề nghị merge

### 2.1. Những khái niệm quan trọng

| Khái niệm | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| **Source branch** | `feature/order-validation` | Nhánh chứa mã tác giả đề nghị merge. |
| **Destination branch** | `main` | Nhánh nhận thay đổi khi PR được merge. |
| **Old source HEAD** | `A` | Commit đầu nhánh nguồn mà reviewer đã kiểm tra ở vòng trước. |
| **New source HEAD** | `B` | Commit đầu nhánh nguồn **hiện tại** sau lần push. |
| **Merge base** | `M` | Tổ tiên chung, thường là điểm so diff PR với nhánh đích. |
| **Pipeline run** | Run gắn với `B` | Bằng chứng CI cho phiên bản mới, nếu cấu hình chạy. |
| **Approval/review event** | Thời điểm reviewer approve | Giúp đối chiếu phê duyệt xảy ra trước hay sau lần push. |

Commit SHA định danh nội dung Git. Tên branch có thể được chuyển sang một commit khác, nhưng SHA của một commit cụ thể không đổi. Vì vậy **“tôi đã review feature branch” chưa đủ** nếu không biết thời điểm hoặc commit nào.

### 2.2. Ví dụ lịch sử đơn giản

```text
Trước phản hồi:
M --- A1 --- A2          feature/order-validation (commit A)
 \
  D1                      main

Sau tác giả sửa và push:
M --- A1 --- A2 --- B1    feature/order-validation (commit B)
 \
  D1                      main
```

Ở đây:

- **`A → B`:** cho biết tác giả mới sửa những gì sau review.
- **`M → B`:** cho thấy thay đổi của PR tính từ nền chung với nhánh đích.
- Nếu `main` có thêm commit, **merge base hoặc diff tổng thể có thể thay đổi**; cần xem cả đích mới nhất.

Điều reviewer cần quan sát không chỉ là các dòng vừa được sửa ở `B1`, mà còn là **toàn bộ thay đổi ở PR có còn đáp ứng yêu cầu và tương thích với nhánh đích hay không**.

### 2.3. Lấy bằng chứng trên Bitbucket

Trong PR thật, dùng các tab hoặc mục như **Overview/Activity, Commits, Files changed, Builds/Pipelines, Tasks**, tùy giao diện:

1. Xác minh **workspace, source repository, destination repository và nhánh đích**.
2. Ghi lại **commit SHA** của source branch đã review lần trước từ ghi chú/timeline.
3. Xem commit SHA mới nhất trong **Commits** và thời điểm push.
4. Đọc Activity để xác định những comment, task và approval xuất hiện trước/sau push.
5. Trong Files changed, xem diff PR hiện tại và đối chiếu các file đã được reviewer đánh giá.
6. Nếu UI có tính năng phân biệt thay đổi mới kể từ lần review, có thể dùng để hỗ trợ; **vẫn kiểm tra lại SHA và diff tổng thể**.
7. Xem trạng thái pipeline/build áp dụng cho commit hiện tại, không suy từ một run xanh của vòng trước.

**Không dùng màu “đã xem” trong giao diện làm bằng chứng duy nhất.** Tính năng đánh dấu file đã xem, tùy giao diện, có thể chỉ là trạng thái hỗ trợ người dùng; nó không thay thế so sánh revision.

## 3. Phân biệt ba loại diff cần xem

### 3.1. Diff giữa hai lần review: A → B

Trả lời: **“Tác giả đã thay đổi thêm điều gì từ lúc tôi góp ý?”**

- Dòng được sửa để xử lý comment.
- Test mới thêm và test cũ bị thay.
- Đổi tên/move file, xóa code hoặc thay đổi ngoài phạm vi.
- Những phần được tác giả chỉnh nhưng **không được nhắc trong phản hồi**.

Đây thường là bước đầu hiệu quả nhất khi PR đã được xem kỹ ở vòng trước.

### 3.2. Diff tổng thể của PR: merge base → B

Trả lời: **“Nếu merge PR hiện tại, nhánh đích dự kiến nhận những thay đổi gì?”**

Review lại chỉ phần mới có thể làm bỏ sót:

- Mã cũ chưa được sửa nhưng giờ tương tác khác với đoạn mới.
- File test không còn bao phủ lỗi từ vòng trước.
- Một phần code mới sửa làm cách sử dụng hàm cũ không còn đúng.
- Thay đổi ở destination branch khiến giả định trước đó lỗi thời.

Do đó, sau khi xem delta A → B, cần ít nhất **đọc lại những vùng code chịu tác động** trong diff tổng thể.

### 3.3. Khác biệt ở nhánh đích: thay đổi nền tích hợp

Trong khi tác giả xử lý comment, một PR khác có thể đã merge vào `main`. Khi đó:

- PR của bạn có thể cần **fetch, merge hoặc rebase** theo quy định nhóm.
- CI trước đó có thể chạy trên một nền mã cũ.
- Xung đột hoặc rủi ro tương tác với code mới có thể xuất hiện.
- Các phép kiểm tra về tương thích API/schema/permissions có thể cần chạy lại.

**Mấu chốt:** Diff A → B không luôn đại diện cho toàn bộ thay đổi hành vi khi tích hợp vào `main` mới nhất.

### 3.4. Bảng quyết định

| Tình huống | Phạm vi reviewer nên ưu tiên |
| --- | --- |
| Một commit nhỏ bổ sung unit test theo comment | Xem A → B, đọc test và mã liên quan trong diff tổng thể. |
| Thay đổi cấu trúc validator trong nhiều file | Xem A → B và toàn bộ các file/hàm liên đới. |
| Rebase làm thay toàn bộ SHA | So nội dung/chủng loại commit trước–sau; đừng đánh đồng SHA mới với thay đổi logic. |
| `main` nhận thêm migration từ PR khác | Kiểm tra diff PR hiện tại với nhánh đích mới, test tích hợp và tương thích. |
| PR thay đổi Pipelines hoặc secret reference | Rà soát quyền, trigger, runner, CI trên commit mới; không chỉ comment ở dòng bị sửa. |
| PR đổi source/destination sau vòng review | Xem lại toàn bộ PR theo đích mới vì phạm vi so sánh và yêu cầu có thể khác. |

## 4. So sánh commit bằng Git để kiểm tra lại

Khi cần bằng chứng tường minh, dùng Git local với repository được cấp quyền. Các ví dụ giả định:

```text
Repository: acme-engineering/checkout-api
Destination: origin/main
Source: origin/feature/order-validation
OLD_SHA: commit đã review ở vòng trước
NEW_SHA: commit đầu nhánh nguồn của vòng hiện tại
```

### 4.1. Kiểm tra remote và cập nhật ref

```bash
git status -sb
git remote -v
git fetch origin
git branch -a
git log -1 --format="%H %s" origin/feature/order-validation
git log -1 --format="%H %s" origin/main
```

Chỉ làm việc với URL remote hợp lệ lấy từ Bitbucket. `git fetch` tải commit/ref mới; **không tự sửa nhánh local đang checkout**.

Nếu PR từ fork, source và destination có thể nằm ở **hai remote khác nhau** (`origin`/`upstream`); kiểm tra đúng repository trước khi dùng các lệnh so sánh.

### 4.2. So A → B khi cả hai commit còn truy cập được

Thay `OLD_SHA` và `NEW_SHA` bằng hai SHA thực mà bạn đã xác minh:

```bash
# Những file thay đổi giữa hai trạng thái source branch
git diff --name-status OLD_SHA NEW_SHA

# Tổng quan số file/dòng thay đổi
git diff --stat OLD_SHA NEW_SHA

# Diff nội dung đầy đủ
git diff OLD_SHA NEW_SHA

# Kiểm tra whitespace errors trên delta
git diff --check OLD_SHA NEW_SHA
```

Để tập trung vào một file có comment:

```bash
git diff OLD_SHA NEW_SHA -- src/orders/order-validator.ts
```

`git diff A B` so sánh **snapshot** của hai commit. Nó giúp xem thay đổi nội dung ngay cả khi commit cũ không còn là tổ tiên của commit mới (ví dụ sau rebase), **miễn là Git local còn cả hai đối tượng**. Đừng nhầm lệnh này với danh sách commit đã được thêm.

### 4.3. Kiểm tra commit mới khi lịch sử tiến thẳng

```bash
git log --oneline --decorate OLD_SHA..NEW_SHA
```

Lệnh liệt kê commit reachable từ `NEW_SHA` mà không nằm trong lịch sử reachable từ `OLD_SHA`. Nếu lịch sử là fast-forward đơn giản, đây là cách hợp lý để xem commit được bổ sung.

Nếu tác giả **rebase hoặc force-push**, các SHA cũ có thể bị thay thế và phép so tập commit này **không còn diễn giải đơn giản là “commit mới sau review”**. Khi đó ưu tiên so snapshot A → B, ghi nhận rewrite và đọc lại diff tổng thể/PR.

### 4.4. So với nhánh đích hiện tại

```bash
# Những thay đổi của source tính từ merge base với main
git diff --stat origin/main...origin/feature/order-validation
git diff origin/main...origin/feature/order-validation
```

Trong `git diff A...B`, ba dấu chấm lấy **merge base(A,B)** làm đầu so sánh với `B`. Đây thường là cách xem nội dung riêng của feature branch so với base chung. `git diff A B` (hai đầu snapshot) lại trả lời một câu hỏi khác. Lưu ý Bitbucket có thể hiển thị diff PR theo logic riêng khi có nhiều nhánh/merge, vì vậy cần đối chiếu giao diện thực tế.

Để xem những commit thuộc riêng một trong hai phía:

```bash
git log --oneline --left-right --graph origin/main...origin/feature/order-validation
```

Không suy rằng các lệnh `git log ...` và `git diff ...` có cùng ngữ nghĩa chỉ vì cùng dùng ba dấu chấm.

### 4.5. Cách đọc một delta có ý nghĩa

Ví dụ ở vòng trước:

```typescript
function isValidQuantity(quantity: number): boolean {
  return Number.isInteger(quantity);
}
```

Reviewer bình luận: “Cần từ chối quantity âm và bằng 0; hãy bổ sung test trường hợp biên.”

Sau phản hồi, tác giả sửa thành:

```typescript
function isValidQuantity(quantity: number): boolean {
  return Number.isInteger(quantity) && quantity > 0;
}
```

Ở delta A → B, reviewer cần hỏi:

1. `quantity > 0` có đáp ứng yêu cầu không?
2. Có thêm test cho `-1`, `0`, `1` và giá trị không phải số nguyên không?
3. Lỗi đầu vào được ánh xạ sang phản hồi API đúng chuẩn chứ?
4. Logic có áp dụng tại **tất cả đường vào** hay chỉ một controller?
5. Có trường hợp client cũ dựa vào giá trị `0` mà cần thông báo breaking change không?

Không dừng ở việc “đúng một dòng đã sửa” nếu hành vi cần được bảo đảm ở nhiều lớp.

## 5. Kiểm tra lại từng comment và task sau phản hồi

### 5.1. Từ comment đến điều kiện nghiệm thu

Một góp ý nên có **đầu ra có thể kiểm tra** thay vì yêu cầu mơ hồ. Ví dụ:

| Comment vòng trước | Điều cần thấy ở vòng sau |
| --- | --- |
| “Không chấp nhận quantity âm hoặc bằng 0.” | Code có ràng buộc phù hợp; test đầu vào âm/0/hợp lệ. |
| “Không để token hiện trong log.” | Loại bỏ log secret, test hoặc kiểm tra log; rà soát tác động tới dữ liệu/log đã phát sinh. |
| “Cần xử lý timeout của webhook.” | Có timeout/retry/idempotency phù hợp, test trường hợp lỗi. |
| “Pipeline này có thể deploy nhầm production.” | Trigger, điều kiện môi trường và quyền deploy đã được chỉnh/kiểm tra. |
| “Đổi hàm để dễ test.” | Cấu trúc mới có test độc lập và không làm đổi API ngoài ý muốn. |

Nếu comment chỉ nói “Fix this” hoặc “Refactor”, người làm cần làm rõ **mục đích và điều kiện đủ** trước khi đoán cách sửa. Reviewer nên dựa trên kết quả, không bắt buộc tác giả làm đúng từng chi tiết kỹ thuật nếu phương án khác an toàn và được giải thích rõ.

### 5.2. Quy trình rà lại comment

Cho từng comment ở vòng trước:

1. Đọc lại **ngữ cảnh dòng cũ và ý định phản hồi**; khi file đổi vị trí, comment có thể gắn vào phiên bản diff cũ.
2. Xem tác giả đã trả lời điều gì và chỉ rõ commit hoặc khu vực mã đã sửa hay chưa.
3. Mở **delta A → B** tại file/hàm tương ứng, đối chiếu điều kiện nghiệm thu.
4. Xem test mới và kết quả test (nếu comment yêu cầu test).
5. Xem lại diff PR tổng thể và các đường gọi chịu tác động.
6. Nếu đạt, ghi nhận kết quả; đánh dấu task resolved theo quy trình và quyền được cấp.
7. Nếu chưa đạt, nêu tình huống còn lỗi, đề xuất cách kiểm tra hoặc đặt câu hỏi cụ thể.

**Không “resolve tất cả” chỉ để giảm số task.** Trạng thái task trong Bitbucket là thông tin phối hợp; người reviewer cần xác nhận nội dung đã đáp ứng.

### 5.3. Comment nào cần giữ mở?

Giữ mở hoặc ghi rõ chưa hoàn tất khi:

- Tác giả trả lời “đã sửa” nhưng diff không có thay đổi liên quan.
- Test được hứa nhưng chưa có, hoặc pipeline cho commit mới vẫn pending/fail.
- Phản hồi làm xuất hiện trường hợp biên chưa được xử lý.
- Quyết định API/schema còn thiếu owner xác nhận.
- Tác giả đổi giải pháp mà chưa giải thích sự khác biệt hoặc trade-off.
- Comment liên quan secret, quyền hay production cần chuyên gia có thẩm quyền đánh giá.

Ngược lại, không giữ task mở vì sở thích cá nhân về cách đặt tên nếu giải pháp đã đáp ứng style guide và yêu cầu nhóm. Phân biệt **blocker cần sửa**, **câu hỏi**, và **gợi ý tùy chọn** giúp vòng review có mục tiêu.

### 5.4. Ví dụ cách ghi phản hồi review lại

Phản hồi có thể ngắn nhưng kiểm chứng được:

```text
Đã đối chiếu thay đổi A → B tại order-validator.ts và các unit test.
quantity <= 0 hiện bị từ chối; test -1/0/1 có trong bộ test mới.
Đề nghị bổ sung ca payload thiếu quantity trước khi đóng task này.
Pipeline của commit B hiện đang chạy, chưa xác nhận trạng thái PASS.
```

Ví dụ này minh họa **cách diễn đạt**, không phải kết quả thật của repository nào. Người review cần thay SHA, file và kết quả test bằng dữ liệu thực tế.

## 6. Thay đổi mới có thể tạo rủi ro mới

Chỉ đọc phần mà comment chỉ tới có thể bỏ sót code bị sửa ngoài phạm vi. Sau mỗi lần push, hãy kiểm tra:

### 6.1. File và thay đổi ngoài kế hoạch

- `git diff --name-status OLD_SHA NEW_SHA` có xuất hiện file không liên quan không?
- Có file `.env`, private key, token, dữ liệu cá nhân, artifact build hoặc log nhạy cảm bị thêm vào không?
- Có sửa `bitbucket-pipelines.yml`, script release, dependency lockfile hoặc cấu hình IAM ngoài mô tả PR không?
- Có thay đổi tên endpoint, schema, migration hoặc quyền mà reviewer trước chưa xem không?
- Có xóa test hoặc nới lỏng assertion để pipeline xanh không?

Một test pass sau khi bỏ assertion không phải bằng chứng bug đã được sửa đúng.

### 6.2. Hồi quy và tính nhất quán

Ví dụ tác giả sửa validator để chặn quantity âm nhưng quên luồng bulk import dùng một validator khác. Đọc đúng một file mới sửa vẫn chưa đủ.

Hãy đối chiếu:

1. Call sites và các nhánh xử lý tương tự.
2. Các case biên, invalid input và xử lý lỗi.
3. Contract/serialization với client hoặc dịch vụ khác.
4. Thứ tự migration và tương thích backward/forward.
5. Hiệu năng và khả năng quan sát (metrics/log/trace) nếu thay đổi luồng nóng.
6. Tests hoặc cách kiểm chứng phù hợp với từng rủi ro.

### 6.3. Phân biệt độ lớn delta và độ lớn rủi ro

Một PR thêm 500 dòng tài liệu có thể ít rủi ro runtime hơn PR đổi một dòng phân quyền trên runner. Số dòng không phải tiêu chí review đủ. Ưu tiên:

- **Ảnh hưởng người dùng:** lỗi dữ liệu, API thay đổi, gián đoạn dịch vụ.
- **Bề mặt tấn công:** authentication, authorization, secret handling.
- **Khả năng hoàn tác:** thay đổi code thuần so với migration dữ liệu phá hủy.
- **Phạm vi tác động:** một module hay pipeline triển khai cho nhiều repo.
- **Mức có thể kiểm thử:** chạy unit test tại local hay cần staging/integration environment.

## 7. Xử lý approval và trạng thái PR sau khi có commit mới

### 7.1. Approval trước thay đổi mới không chứng minh approval cho mã mới

Giả sử reviewer Lan đã approve ở commit `A`. Tác giả push `B`, thêm logic kiểm tra token và cập nhật Pipelines. Khi đó:

- Về mặt **chuyên môn**, Lan phải kiểm tra lại vùng mới liên quan trước khi xác nhận mã sẵn sàng.
- Về mặt **Bitbucket**, approval có thể được giữ, bị reset hoặc thay đổi trạng thái theo các quy tắc và khả năng của môi trường đang sử dụng.
- Về mặt **merge policy**, điều kiện số lượng approval phải được kiểm tra lại trên PR hiện tại; không chỉ dựa vào cảm giác “đã có một dấu tick”.

Không khẳng định Bitbucket luôn tự hủy approval sau mỗi push. Nếu workspace có tùy chọn như reset approval khi source branch bị sửa, hãy xem cấu hình thực tế và kiểm chứng cách hoạt động; các merge checks khác cũng có thể áp dụng.

### 7.2. Khi nào reviewer nên yêu cầu review lại?

- Logic nghiệp vụ, API contract, schema hoặc quyền đã đổi sau approval.
- Có rebase/force-push hoặc đổi destination khiến diff thay đổi đáng kể.
- Test quan trọng bị thay/xóa, pipeline thay đổi trạng thái.
- Xử lý comment đưa thêm một thiết kế mới chưa từng được đánh giá.
- Tác giả sửa webhook, runner, secret reference hoặc deployment configuration.
- Nhánh đích nhận thay đổi mới có thể ảnh hưởng kết quả tích hợp.

Tác giả nên **chủ động báo reviewer** về phần đã sửa, kèm commit/đường dẫn, thay vì tin rằng thông báo push tự truyền đạt đủ ngữ cảnh.

### 7.3. Quy tắc tác giả và reviewer

| Vai trò | Việc cần làm sau lần push mới |
| --- | --- |
| **Tác giả** | Tóm tắt thay đổi từ feedback, nêu comment được xử lý, cập nhật phạm vi PR và test/CI mới. |
| **Reviewer** | Xem A → B, đối chiếu comment, đọc lại vùng bị ảnh hưởng của PR, đánh giá CI và approve khi đủ cơ sở. |
| **Maintainer** | Kiểm tra merge checks và branch restrictions; không bỏ qua điều kiện vì approval trước đó. |
| **CI/CD owner** | Xem ảnh hưởng job, runner, secret, permission và môi trường triển khai khi pipeline thay đổi. |
| **Service owner** | Xác nhận các rủi ro và quyết định vượt phạm vi thẩm quyền reviewer thông thường. |

## 8. Kiểm tra Bitbucket Pipelines và merge checks trên commit mới nhất

### 8.1. Phải xác định pipeline run gắn với revision nào

Một pipeline run thành công ở `A` không tự chứng minh `B` cũng đạt. Sau lần push:

1. Mở PR và xem commit SHA mới nhất.
2. Xem Pipelines/Builds và xác định run nào kiểm tra `B` hoặc revision/merge-result mà chính sách yêu cầu.
3. Đọc từng step bắt buộc: lint, unit, integration, build, scan.
4. Kiểm tra trạng thái **success, failed, pending, stopped/skipped**.
5. Nếu cần runner tự quản lý, xác minh job được thực thi bằng runner phù hợp và không bị bỏ qua vì thiếu label/quyền.
6. Nếu pipeline thiếu hoặc không khớp branch trigger, không ghi “CI xanh” dựa trên run khác.
7. Đối chiếu điều kiện merge checks có đang được **cưỡng chế** hay chỉ cảnh báo theo gói/cấu hình.

### 8.2. Tình huống CI xanh sai ngữ cảnh

```text
PR source trước review: A
Pipeline #101: PASS tại A

Sau phản hồi:
PR source mới nhất: B
Pipeline #102: PENDING tại B
```

**Kết luận đúng:** Hiện chưa có bằng chứng pipeline bắt buộc đã pass cho `B`. Reviewer có thể tiếp tục đọc code, nhưng không nên ghi “mọi kiểm tra đạt” hoặc yêu cầu merge trước khi xử lý điều kiện bắt buộc.

Một pipeline ở `B` cũng có thể chỉ chạy unit test mà thiếu integration test. **Run xanh là bằng chứng có phạm vi**, không phải chứng nhận tuyệt đối.

### 8.3. Merge checks và branch restrictions

Trong Bitbucket, chính sách có thể xem xét:

- Số lượng approval tối thiểu.
- Task chưa được xử lý.
- Build/pipeline status.
- Quyền push/merge trên nhánh đích.
- Các quy tắc bổ sung được tổ chức thiết lập.

**Khả năng cấu hình và cưỡng chế phụ thuộc gói/phiên bản.** Không suy rằng mọi check hiển thị đều chặn merge. Khi review lại, maintainer cần kiểm tra hiệu lực thực tế của chính sách trên destination branch.

### 8.4. Khi PR vừa đổi cấu hình Pipelines

Ví dụ comment vòng trước yêu cầu bỏ trigger deploy production trên branch feature. Tác giả sửa `bitbucket-pipelines.yml` trong `B`. Reviewer phải kiểm tra:

| Kiểm tra | Câu hỏi |
| --- | --- |
| **Trigger** | Job nào chạy khi push feature branch, khi tạo PR hoặc khi merge `main`? |
| **Deployment environment** | Có thể vô tình triển khai đến staging/production không? |
| **Credentials** | Có token/secret bị ghi trong YAML hoặc log không? |
| **Runner** | Runner nào thực thi, có quyền mạng/quyền máy chủ quá rộng không? |
| **Artifact** | Artifact được build từ SHA nào, có bị tái dùng từ commit khác không? |
| **Rollback** | Nếu job gây lỗi sau merge, có quy trình khôi phục phù hợp không? |

**Không chạy thử deployment production** chỉ để chứng minh một comment đã xử lý. Dùng môi trường sandbox/staging được phép và biên bản triển khai phù hợp.

## 9. Rebase, amend, squash và force-push: khi lịch sử không còn tuyến tính

### 9.1. Vì sao SHA thay đổi?

Tác giả có thể:

- Dùng `git commit --amend` thay commit cuối.
- `git rebase` lên `main` hoặc chỉnh sửa/sắp xếp commit.
- `git rebase -i` để squash/fixup các commit theo quy trình nhóm.
- Force-push một nhánh riêng sau khi lịch sử được viết lại.

Các thao tác viết lại lịch sử có thể tạo **SHA mới dù một số nội dung mã không thay đổi**. Ngược lại, SHA mới cũng có thể chứa thay đổi quan trọng cần review.

### 9.2. Vì sao `git log OLD_SHA..NEW_SHA` có thể gây nhầm lẫn?

Nếu `OLD_SHA` không còn là tổ tiên của `NEW_SHA`, lệnh `git log OLD_SHA..NEW_SHA` liệt kê commit reachable ở một phía, **không có nghĩa tất cả đều là các thay đổi nội dung phát sinh mới**.

Để kiểm tra:

1. Xác nhận Git local còn đủ cả hai commit; nếu không, đừng giả định có thể fetch mọi SHA cũ trực tiếp từ máy chủ.
2. So **snapshot** bằng `git diff OLD_SHA NEW_SHA`.
3. Xem diff tổng thể của PR so với destination hiện tại.
4. Đối chiếu tên/tác dụng commit và file thực tế.
5. Đọc lại các comment cũ có thể đã trở thành **outdated** do file/line thay đổi.
6. Chạy lại các test cần thiết và xác minh approval/merge checks hiện hành.

Các công cụ nâng cao như `git range-diff` có thể hỗ trợ so hai chuỗi commit, nhưng cần hiểu base/tip của mỗi chuỗi; không thay thế việc đọc nội dung mã và kiểm chứng test.

### 9.3. Rủi ro force-push

Force-push có thể làm remote branch không còn trỏ đến các commit từng được review; comment và approval cũ có thể không còn gắn với đúng diff. Trong branch nhiều người cùng dùng, việc viết lại lịch sử còn làm rối local clones của đồng nghiệp.

Không tự ý sử dụng `git push --force` để “dọn lịch sử” giữa vòng review. Nếu repo cho phép và nhóm chủ động dùng `--force-with-lease` trên branch riêng, cần trao đổi trước, kiểm tra remote ref và thông báo rõ **old/new SHA** cho reviewer. `--force-with-lease` giảm một số nguy cơ ghi đè nhưng không loại bỏ mọi rủi ro.

**Không force-push nhánh được bảo vệ** hoặc dùng thao tác này để bypass branch restrictions.

### 9.4. Nếu không còn OLD_SHA thì làm gì?

Trong một số trường hợp commit cũ đã bị thay thế, local không còn đối tượng Git và Bitbucket không còn cho truy cập revision cũ:

- Dùng Activity/Commits của PR để xác định những thông tin lịch sử còn hiển thị.
- Hỏi tác giả cung cấp old SHA, bản diff, hoặc thông tin trước/sau nếu còn được lưu hợp lệ.
- Dùng bản clone đã lưu revision cũ (nếu có và được phép), không tạo bản sao dữ liệu ngoài chính sách.
- Nếu không có đủ bằng chứng A → B, **review lại diff tổng thể hiện tại** và ghi rõ không thể chứng minh delta một cách đầy đủ.

Không báo “đã xác nhận tất cả thay đổi mới” khi không thể quan sát trạng thái đã review trước đó.

## 10. Thay đổi ở destination branch và trường hợp PR xung đột

PR có thể được xem ở `A` khi `main` còn tại `D1`, nhưng đến `B` thì `main` đã tiến tới `D2`.

```text
               A --- B    feature/order-validation
              /
M --- D1 --- D2          main
```

Trước merge, phải xác định:

- Hai nhánh có còn tương thích không; có conflict không?
- Test hiện tại có chạy trên nền phù hợp với `D2` không?
- PR có được Bitbucket cập nhật diff theo base mới không?
- Có thay đổi API/schema/migration ở `D2` khiến logic `B` cần điều chỉnh không?
- Chính sách nhóm yêu cầu đồng bộ feature với `main` trước merge hay kiểm tra merge-result riêng?

### 10.1. Quy trình an toàn cho tác giả khi cần cập nhật

Trên nhánh feature riêng, theo quy trình nhóm:

```bash
git status
git fetch origin
git switch feature/order-validation
git merge origin/main
```

Nếu xung đột, xử lý cẩn thận, chạy test, hoàn tất merge rồi push theo quyền được cấp:

```bash
git status
# Sau khi xử lý hết conflict và git add những file liên quan:
git merge --continue
git push origin feature/order-validation
```

Chỉ dùng các lệnh khi bạn thực sự đang trong ngữ cảnh merge tương ứng. Nếu nhóm chọn rebase thay merge, cần hiểu việc thay SHA và cách phối hợp review lại. Reviewer không tự sửa hoặc force-push source branch của tác giả chỉ để làm PR hết conflict.

### 10.2. Sau khi đồng bộ main, reviewer kiểm gì?

1. Commit mới là kết quả merge `main` hay sửa logic mới?
2. Conflicts đã được xử lý bằng lựa chọn hợp lý và có test hồi quy?
3. PR hiện tại có thêm file/behavior ngoài scope từ việc giải xung đột không?
4. Test/CI mới nhất có bao phủ revision mà chính sách merge yêu cầu không?
5. Reviewer có cần đọc lại vùng code tương tác với các commit mới của `main` không?

Một merge commit từ `main` không tự chứng minh feature đã tương thích về mặt nghiệp vụ.

## 11. Cách ghi một lần review lại có thể truy vết

### 11.1. Mẫu phản hồi cho reviewer

```markdown
## Kết quả review lại
- PR: [link PR nội bộ]
- Đã xem trước đó: [OLD_SHA hoặc thời điểm/sự kiện review]
- Source HEAD hiện tại: [NEW_SHA]
- Destination: [repository:branch, SHA nếu cần]

## Thay đổi mới đã kiểm tra
- [ ] Delta OLD_SHA → NEW_SHA
- [ ] Diff PR tổng thể và vùng bị ảnh hưởng
- [ ] Phản hồi/comment cũ và test bổ sung
- [ ] Thay đổi ngoài scope, secret và cấu hình CI/CD

## Bằng chứng kiểm thử
- CI run ứng với commit hiện tại: [link, trạng thái thật]
- Unit/integration/manual: [phạm vi, kết quả thật]
- Giới hạn chưa được kiểm chứng: [...]

## Kết luận
- [ ] Có thể approve theo chính sách
- [ ] Cần sửa thêm: [vấn đề cụ thể]
- [ ] Chờ CI/owner quyết định: [điều kiện chưa đạt]
```

Mẫu chỉ là cấu trúc ghi chú, **không có checkbox nào được tự xem là hoàn tất**. Trên PR thật, bỏ các placeholder khi đã có kết quả; nếu một kiểm tra chưa làm, ghi rõ và không đánh dấu pass.

### 11.2. Mẫu thông báo của tác giả sau phản hồi

```markdown
Cảm ơn góp ý vòng trước. Đã push commit [NEW_SHA].

Đã xử lý:
- Comment 1: bổ sung validation quantity > 0 tại OrderValidator.
- Comment 2: thêm unit test cho -1, 0 và 1.
- Comment 3: [cần thống nhất API error code; chưa thay].

Những thay đổi mới ngoài comment:
- [liệt kê nếu có; không có thì ghi không có].

Kiểm tra:
- [lệnh + kết quả quan sát thực].
- Bitbucket Pipelines: [run gắn với NEW_SHA, trạng thái thực].

Nhờ reviewer kiểm tra lại phần validation và phản hồi về
API error code trước khi PR được xem là sẵn sàng merge.
```

Thông báo tốt tập trung vào **thay đổi thực và điều kiện còn mở**, không chỉ nói “Done, please review”.

### 11.3. Khi cần ghi blocker và chuyển người xử lý

Nếu có quyết định nằm ngoài chuyên môn của reviewer thường trực, ví dụ migration tác động dữ liệu hoặc runner có quyền production, hãy:

- Nêu rõ rủi ro và phần code/config liên quan.
- Gắn owner phù hợp qua cơ chế review hoặc kênh nội bộ được phép.
- Ghi yêu cầu quyết định và bằng chứng cần có.
- Không đánh dấu task hoàn tất hoặc cấp quyền rộng chỉ để nhanh merge.

## 12. Checklist review lại sau mỗi lần push

### 12.1. Checklist về nội dung

- [ ] Đúng workspace, repository, source và destination branch.
- [ ] Có old SHA/thời điểm đã review và new SHA hiện tại.
- [ ] Đã xem delta A → B hoặc ghi rõ giới hạn nếu không thể.
- [ ] Đã xem những vùng chịu tác động trong diff PR tổng thể.
- [ ] Các file được thêm/xóa/đổi tên không vượt phạm vi mà không giải thích.
- [ ] Mọi comment/task quan trọng được kiểm tra bằng code và test, không chỉ trạng thái resolved.
- [ ] Không có regression trong logic, API, dữ liệu và xử lý lỗi.
- [ ] Không có secret, quyền quá rộng hoặc thông tin nhạy cảm mới được đưa vào code/log.

### 12.2. Checklist về bằng chứng và merge

- [ ] Test mới có trường hợp dương, âm và biên phù hợp thay đổi.
- [ ] Lint/build/integration/security scan được kiểm tra theo quy định.
- [ ] CI run tương ứng với commit mà chính sách yêu cầu; status không bị nhầm với run cũ.
- [ ] Destination branch có cập nhật nào cần test tích hợp lại không.
- [ ] Merge checks, branch restrictions và approval hiện hành được kiểm chứng.
- [ ] Reviewer có quyền, đủ chuyên môn và đã xem phiên bản mã đang approve.
- [ ] Quyết định còn mở được ghi rõ trước khi merge.

### 12.3. Checklist riêng cho thay đổi DevOps

- [ ] `bitbucket-pipelines.yml`: triggers, steps, test/build/deploy có khớp branch?
- [ ] Webhook: payload, filtering, retry, idempotency và endpoint?
- [ ] Runner: labels, permission, môi trường mạng, giới hạn thực thi?
- [ ] Secret/token/SSH key: chỉ tham chiếu từ nơi lưu an toàn, không lộ giá trị?
- [ ] Deployment: environment, feature flag, rollout, rollback/forward fix?
- [ ] Có cần CI/CD owner/Security/Service owner phê duyệt riêng?

## 13. Tình huống thực tế: một vòng phản hồi ở checkout-api

### 13.1. Bối cảnh

Nhóm Checkout có repo private `acme-engineering/checkout-api`. PR `#84` từ `feature/validate-quantity` sang `main` nhằm chặn quantity không hợp lệ trước khi ghi đơn hàng. Lan là reviewer, Bình là tác giả.

**Vòng 1 (commit A):**

```typescript
export function validQuantity(q: number): boolean {
  return Number.isInteger(q);
}
```

Lan nhận xét: “Giá trị âm và 0 vẫn là số nguyên. Cần chặn các giá trị này; bổ sung unit test để tránh hồi quy.”

**Vòng 2 (commit B):**

```typescript
export function validQuantity(q: number): boolean {
  return Number.isInteger(q) && q > 0;
}
```

Bình thêm unit test cho `-1`, `0`, `1` và push. Bình trả lời comment “Đã sửa ở commit B”. Pipeline `#213` chạy lại.

### 13.2. Cách review chưa đủ

Lan thấy comment được trả lời, một test `1` pass ở máy Bình, rồi approve ngay mà không đọc `B`. Cách này bỏ sót:

- Test cho `-1` và `0` có thực sự tồn tại/được chạy chưa?
- Các luồng gọi validator có còn bỏ qua trường hợp payload thiếu hoặc giá trị chuỗi không?
- Pipeline `#213` ở `B` đã hoàn tất chưa, hay chỉ run trước `#212` ở `A` xanh?
- Bình có đổi file khác không, ví dụ `bitbucket-pipelines.yml` hoặc script phát hành?
- `main` có nhận commit mới gây xung đột trong lúc review không?

### 13.3. Cách review lại có kiểm chứng

Lan thực hiện:

1. Ghi **A** (đã review) và **B** (source HEAD mới), xác minh PR đích vẫn là `main`.
2. Xem delta A → B: validator và unit tests, cùng mọi file được sửa.
3. Kiểm tra test kỳ vọng: `-1`/`0` bị từ chối, `1` hợp lệ; xem thêm giá trị không phải số nguyên.
4. Đọc diff tổng thể, kiểm tra nơi gọi validator và cách API chuyển lỗi đầu vào.
5. Xem pipeline `#213` gắn với `B` và các step bắt buộc; ghi trạng thái **thực tế**.
6. Kiểm tra comment còn mở, task và yêu cầu review khác nếu có.
7. Nếu đủ, xác nhận review/approve theo quyền; nếu thiếu test hoặc run pending, nêu rõ blocker.

### 13.4. Biến thể khó hơn: thay đổi ngoài comment

Trong lần push `B`, Bình đồng thời sửa:

```yaml
# Minh họa về một cấu hình CI, không phải lời khuyên triển khai thật
pipelines:
  branches:
    main:
      - step:
          name: Unit tests
          script:
            - npm ci
            - npm test
```

Nếu trước đây pipeline đã có các điều kiện deploy hoặc PR khác, sửa cấu hình này có thể thay thế các bước quan trọng; reviewer cần so **file YAML đầy đủ**, không chỉ kiểm tra tính hợp lệ cú pháp. Có thể phải yêu cầu tách thay đổi CI sang PR khác hoặc mời CI/CD owner review trước khi merge.

**Kết quả mong muốn:** Review lại khẳng định việc sửa quantity đúng, mọi thay đổi mới đã được nhận diện, CI của commit mới được xem và rủi ro vận hành được xử lý. Một PR có thể cần thêm vòng review mà không đồng nghĩa quy trình đang thất bại; đó là cách bảo vệ chất lượng khi phạm vi thay đổi phát triển.

## 14. Bài thực hành: review hai phiên bản PR

**Bối cảnh lab:** Repository sandbox Bitbucket `devops-lab/order-api` có nhánh `main` và một PR thử nghiệm từ `feature/input-check`. Người học được cấp quyền Read/Review và chỉ push vào nhánh thử khi được phép.

### Phần A — Chuẩn bị vòng 1

1. Tác giả tạo một thay đổi nhỏ trong hàm kiểm tra quantity và mở PR đích `main`.
2. Reviewer ghi lại source HEAD `A`, thời điểm xem và các file trong diff.
3. Reviewer tạo hai comment: một yêu cầu xử lý `quantity <= 0`, một yêu cầu test giá trị biên.
4. Ghi rõ điều kiện để xác nhận từng comment đã được xử lý.

### Phần B — Vòng 2 sau phản hồi

1. Tác giả sửa mã, thêm test và commit/push.
2. Reviewer xác minh source HEAD mới `B` khác `A`.
3. Dùng Bitbucket Files changed/Commits và các lệnh Git trong phần 4 để xem A → B.
4. Lập bảng: **comment cũ → thay đổi mới → test/bằng chứng → trạng thái**.
5. Xem lại những vùng chịu ảnh hưởng trong diff PR tổng thể.
6. Kiểm tra pipeline/build của `B` nếu repo sandbox có CI; nếu không, ghi rõ chưa có kiểm chứng CI.

### Phần C — Thử một tình huống phát sinh

Chọn một trong hai tình huống mô phỏng:

- **Tình huống 1:** Tác giả bổ sung một thay đổi ngoài comment trong `bitbucket-pipelines.yml`.
- **Tình huống 2:** Tác giả rebase feature branch, khiến commit SHA thay đổi và comment cũ trở thành outdated.

Nhiệm vụ: xác định các bước review bổ sung, rủi ro, người cần phối hợp và bằng chứng còn thiếu. Không force-push trên nhánh dùng chung để tạo tình huống lab.

### Phần D — Chốt kết luận

Người học viết kết luận tối đa một trang:

- Old SHA / New SHA và branch đích.
- Danh sách thay đổi mới đã xem.
- Comment nào đã được đáp ứng, comment nào chưa.
- Run CI/test nào có kết quả thật trên revision hiện tại.
- Rủi ro mới, giới hạn kiểm tra, người cần xác nhận.
- Kết luận: **approve**, **yêu cầu thay đổi**, hoặc **chờ bằng chứng/owner**.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| **Xác định revision** | Old SHA, New SHA, source/destination chính xác. |
| **So sánh thay đổi** | Có delta A → B, file thay đổi và đánh giá diff tổng thể. |
| **Xử lý feedback** | Comment được liên kết với code/test, không chỉ câu “Done”. |
| **Bằng chứng CI** | Run/test gắn với revision đang review hoặc ghi đúng giới hạn chưa có. |
| **Quyết định review** | Phân biệt comment đã trả lời, task resolved, approval và merge checks. |
| **Rủi ro nâng cao** | Có đánh giá rebase/force-push, nhánh đích mới và thay đổi CI/CD khi liên quan. |
| **An toàn** | Không lộ secret, không bypass branch restrictions, không merge production để thử. |

## 15. Những sai lầm thường gặp và cách xử lý

| Sai lầm | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| “Tôi đã approve trước đó nên không cần xem lại.” | Source branch có thể đã đổi logic/test. | Đối chiếu thời điểm approve với new SHA và review delta. |
| Chỉ mở comment và nhấn Resolve | Trạng thái task không chứng minh mã đáp ứng. | Đọc code, test và các luồng liên quan. |
| Chỉ xem commit mới mà không xem diff PR | Có thể bỏ sót tương tác với mã cũ. | Xem A → B **và** vùng chịu ảnh hưởng của PR tổng thể. |
| Chỉ nhìn trạng thái build xanh cũ | Run có thể áp dụng cho SHA khác. | Kiểm tra run theo revision/merge-result cần thiết. |
| Không kiểm tra thay đổi ngoài comment | Secret/CI/config có thể được sửa cùng commit. | Xem danh sách file và diff mọi thay đổi mới. |
| Đồng nhất SHA mới với thay đổi hành vi mới | Rebase có thể viết lại SHA mà nội dung giữ nguyên. | So snapshot, commit range và base phù hợp. |
| Bỏ qua thay đổi trên destination branch | PR có thể không tương thích với mã mới merge. | Fetch, xem diff/CI trên nền mới. |
| Tự force-push để sửa lịch sử review | Có thể mất commit và làm comment/approval lỗi thời. | Tuân thủ chính sách branch; phối hợp tác giả. |
| Review theo screenshot không có SHA | Không xác định snapshot đã được chụp. | Ghi URL repo, branch, commit và thời điểm. |
| Bỏ qua thay đổi pipeline/runner vì “chỉ review code” | Một dòng YAML có thể kích hoạt deployment/ảnh hưởng secret. | Đánh giá DevOps và mời owner có thẩm quyền. |

## 16. Câu hỏi tự kiểm tra

**1. Vì sao cần xác định old SHA và new SHA sau khi tác giả push?**  
Để biết phiên bản đã review và phiên bản hiện tại, từ đó xem chính xác phần thay đổi mới thay vì dựa vào một trạng thái branch chung.

**2. `git diff OLD_SHA NEW_SHA` khác `git diff origin/main...HEAD` như thế nào?**  
Lệnh thứ nhất so hai snapshot của source ở hai thời điểm; lệnh thứ hai xem phần thay đổi từ merge base với `main` đến `HEAD` của nhánh hiện tại.

**3. Một comment được đánh dấu resolved có chứng minh tác giả đã sửa đúng không?**  
Không. Reviewer phải đối chiếu nội dung sửa, điều kiện nghiệm thu và test phù hợp.

**4. Vì sao một pipeline xanh có thể chưa đủ để approve commit mới?**  
Vì run xanh có thể gắn với SHA cũ hoặc không bao phủ các bước bắt buộc của PR hiện tại.

**5. Rebase ảnh hưởng việc review lại ra sao?**  
Rebase tạo SHA mới cho các commit được phát lại; cần so nội dung trước/sau, nhận diện các phần thực sự thay đổi và xem lại comment/approval nếu cần.

**6. Nếu old SHA không còn truy cập được, có nên khẳng định đã xem toàn bộ delta không?**  
Không. Ghi rõ giới hạn, xem lại diff tổng thể của PR và dùng bằng chứng lịch sử còn có nếu phù hợp.

**7. Tại sao cần kiểm tra thay đổi trên nhánh đích?**  
Vì code mới merge vào destination có thể làm thay đổi tương thích, phát sinh xung đột hoặc yêu cầu chạy lại test.

**8. Nếu tác giả chỉ bổ sung unit test theo comment, có cần xem lại code liên quan không?**  
Có. Cần xác nhận test thực sự kiểm tra hành vi mong muốn và không che giấu lỗi từ code trước đó.

**9. Default reviewers và approval sau push có được Bitbucket xử lý giống nhau ở mọi repo không?**  
Không nên giả định. Hành vi reset approval và merge checks phụ thuộc cài đặt/tính năng; người review vẫn phải xem version mới một cách có trách nhiệm.

**10. Tại sao PR chỉ đổi một dòng `bitbucket-pipelines.yml` vẫn có thể rủi ro cao?**  
Vì một dòng có thể đổi trigger, quyền runner, xử lý secret hoặc môi trường triển khai. Cần review bởi người hiểu CI/CD và kiểm chứng ở môi trường an toàn.

**11. Sau khi xử lý feedback, tác giả cần thông báo điều gì?**  
Source SHA mới, comment đã sửa và cách sửa, những thay đổi ngoài comment, test/CI hiện tại, giới hạn và câu hỏi còn mở.

**12. Khi nào có thể chốt approval?**  
Khi reviewer đã đánh giá phiên bản hiện tại, các vấn đề blocking được xử lý, bằng chứng kiểm tra đủ theo phạm vi thay đổi và điều kiện chính sách liên quan được đáp ứng.

## Tóm tắt

**Review lại sau vòng phản hồi** không phải thao tác kiểm tra xem tác giả đã nhấn “Resolve” hay chưa. Reviewer cần xác định **phiên bản trước và sau** bằng commit SHA, xem **delta A → B**, đối chiếu comment và test mới, rồi rà soát các vùng chịu ảnh hưởng trong **diff PR tổng thể**. Khi có rebase, force-push, thay đổi trên nhánh đích hoặc cấu hình Pipelines/webhook/runner, phạm vi kiểm tra phải được mở rộng tương ứng. Cuối cùng, approval, merge checks, branch restrictions và kết quả CI phải phản ánh **revision đang được đề nghị merge**, không phải phiên bản đã xem ở vòng trước. Quy trình này giúp nhóm Bitbucket quản lý phản hồi có truy vết, bảo toàn chất lượng code review và giảm rủi ro khi phát hành.
