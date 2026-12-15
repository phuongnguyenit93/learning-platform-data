# Theo dõi trạng thái mở, hợp nhất và từ chối

> **Mô-đun:** `COLLABORATION_BITBUCKET` — cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Pull request  
> **Phạm vi:** **Bitbucket Cloud**. Ví dụ minh họa dùng workspace `acme-engineering`, repository `checkout-api` và nhánh đích `main`. Tên mục giao diện và tính năng tùy quyền, cấu hình repository, gói dịch vụ và cập nhật sản phẩm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích chính xác ba trạng thái vòng đời chính của pull request (PR): **OPEN**, **MERGED** và **DECLINED**.
2. Phân biệt **trạng thái PR** với tình trạng draft, approval, yêu cầu sửa, task chưa giải quyết, build và deployment.
3. Tìm, lọc, theo dõi và ghi nhận PR theo trạng thái trong Bitbucket Cloud.
4. Đánh giá các điều kiện trước khi hợp nhất; xác minh thay đổi đã vào đúng nhánh sau merge.
5. Từ chối PR có lý do rõ ràng, hiểu tác động của decline và cách mở PR mới nếu muốn tiếp tục.
6. Lập bảng theo dõi, tiêu chí nhắc việc và báo cáo an toàn bằng giao diện hoặc REST API.

## 1. Pull request là một quy trình ra quyết định

Khi developer tạo nhánh `feature/COM-142-timeout` và push các commit, mã mới chưa tự động đi vào `main`. Pull request là **đề nghị tích hợp thay đổi** từ nhánh nguồn (*source*) vào nhánh đích (*destination*), đồng thời tập hợp diff, thảo luận, reviewers, task và thông tin CI.

Một PR có thể trải qua nhiều vòng chỉnh sửa, nhưng cuối cùng người phụ trách cần quyết định:

- **Tiếp tục mở để review và hoàn thiện**.
- **Hợp nhất** vì thay đổi được chấp nhận và đáp ứng chính sách.
- **Từ chối** vì không muốn hợp nhất thay đổi đó trong trạng thái hiện tại.

```mermaid
flowchart TD
    A["Nhánh tính năng có commit"] --> B["Tạo pull request"]
    B --> O["OPEN: đang theo dõi / review"]
    O --> R["Review, tasks, CI, sửa lỗi"]
    R --> O
    O --> D{"Quyết định?"}
    D -->|"Đạt yêu cầu và có quyền merge"| M["MERGED"]
    D -->|"Không tiếp nhận thay đổi trong PR này"| X["DECLINED"]
    M --> V["Xác minh commit trên nhánh đích, tiếp tục release"]
    X --> H["Ghi lý do; giữ lịch sử trao đổi"]
    H --> N["Muốn tiếp tục? Tạo PR mới"]
    N --> O
```

**Tư duy quan trọng:** trạng thái PR mô tả **quyết định review/tích hợp**, không phải trạng thái deploy trên production và cũng không phải trạng thái tồn tại của branch. Một PR đã merge vẫn có thể cần pipeline triển khai, nghiệm thu hoặc rollback riêng.

## 2. Ba trạng thái chính của PR

Bitbucket Cloud sử dụng các giá trị `state` trong API là `OPEN`, `MERGED` và `DECLINED`. Trên giao diện, các trạng thái thường hiển thị với cách viết **Open**, **Merged**, **Declined**.

| Trạng thái | Ý nghĩa | Có tiếp tục review/cập nhật bằng push? | Hành động tiếp theo |
| --- | --- | --- | --- |
| **OPEN** | PR còn hoạt động; thay đổi chưa được quyết định hợp nhất hay từ chối | Có thể cập nhật nhánh nguồn; review, comment, task và CI tiếp tục | Phân công, xem diff, xử lý task/build/conflict; merge hoặc decline khi có quyết định |
| **MERGED** | Bitbucket đã hợp nhất PR vào nhánh đích bằng chiến lược được chọn | PR đóng về vòng đời merge; dùng lịch sử để truy vết | Xác minh commit/nội dung, đóng ticket, kiểm tra pipeline phát hành và cân nhắc dọn nhánh |
| **DECLINED** | Người có quyền quyết định không hợp nhất PR này | Có thể đọc/bình luận lịch sử, nhưng commit push mới **không còn cập nhật PR đã decline** | Ghi lý do; nếu vẫn cần thay đổi thì tạo **PR mới** từ branch phù hợp |

### Chuyển trạng thái

```text
OPEN  ──merge thành công──▶ MERGED
OPEN  ──decline────────────▶ DECLINED

DECLINED ──không có thao tác reopen──▶ (tạo PR mới nếu cần)
MERGED   ──không quay lại OPEN─────▶ (revert bằng thay đổi/PR mới nếu cần)
```

Theo tài liệu Bitbucket Cloud, **decline một PR không thể hoàn tác bằng nút Reopen**; muốn review tiếp cùng branch phải tạo PR mới. Decline không xóa branch nguồn hoặc đích và giữ lại comment/task. Khi PR đã merge, không thể đơn giản “unmerge”; rollback thường là tạo commit hoặc PR revert riêng. <https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/>

**Không nhầm DECLINED với reviewer chọn “Request changes”.** Một reviewer yêu cầu chỉnh sửa chỉ phản ánh **trạng thái review**, PR vẫn có thể là OPEN. Decline là quyết định kết thúc vòng đời của PR đó.

### Draft là trạng thái nào?

Bitbucket Cloud hỗ trợ **draft pull requests** để author chia sẻ thay đổi đang thực hiện mà chưa sẵn sàng merge.

- Một PR có thể được đánh dấu **Draft**; thuộc tính `draft` khác với trường `state` trong dữ liệu PR.
- Draft mặc định có thể bị ẩn khỏi danh sách PR thông thường; trong trang Pull requests, bật bộ lọc **Draft** để xem.
- Reviewer vẫn có thể review/comment/approve draft; **draft không đủ điều kiện merge** cho đến khi author chọn **Ready for review**.
- Khi đánh dấu Ready for review, đây vẫn là PR đó, không phải tạo PR mới hoặc đổi sang `MERGED`.

Do đó, trong báo cáo nên tách **state = OPEN** và **draft = true/false**, thay vì coi Draft là một kết quả hoàn tất ngang với MERGED hoặc DECLINED. Xem [Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/).

## 3. Đọc đúng các tín hiệu trên trang PR

Trước khi kết luận PR đang bị chậm hoặc đã xong, mở chi tiết PR và kiểm tra đủ ngữ cảnh.

| Nhóm thông tin | Trường hoặc khu vực cần xem | Câu hỏi |
| --- | --- | --- |
| **Danh tính** | PR ID, tiêu đề, tác giả, đường dẫn PR | PR nào, giải quyết vấn đề gì? |
| **Phạm vi** | Source repository/branch; destination repository/branch | Thay đổi đề nghị hợp nhất vào đâu? Có phải fork không? |
| **Vòng đời** | `OPEN` / `MERGED` / `DECLINED`, thời điểm cập nhật | PR còn cần hành động nào? |
| **Người review** | Reviewers; Approve, Changes requested hoặc trạng thái tương ứng | Ai phải xem, ai đang chờ sửa? |
| **Task/comment** | Các nhận xét theo file/dòng; unresolved tasks | Có việc bắt buộc xử lý chưa? |
| **Diff/commit** | Files changed, commits, commit mới nhất | Review đang phản ánh phiên bản code nào? |
| **CI** | Build status/Bitbucket Pipelines hoặc hệ thống CI tích hợp | Build trên commit mới nhất có đạt không? |
| **Merge** | Merge checks, quyền merge, conflict, merge strategy | Đã đủ điều kiện hợp nhất chưa? |
| **Bằng chứng sau merge** | Merge commit/commit đích, tác giả merge, trạng thái release | Thay đổi đã tích hợp và được triển khai tới đâu? |

### Hai trục độc lập dễ bị nhầm

**Trục 1 — Trạng thái vòng đời:** OPEN / MERGED / DECLINED.

**Trục 2 — Tình trạng xử lý của PR OPEN:** draft, chờ review, được duyệt, có request changes, task chưa giải quyết, build đang chạy/thất bại, conflict hoặc sẵn sàng merge.

Ví dụ một PR có thể đồng thời có:

```text
PR #82
state: OPEN
draft: false
source: feature/COM-142-timeout
destination: main
review: 1/2 approvals
tasks: 2 unresolved
latest build: FAILED
merge conflict: none
action: tác giả sửa test, giải quyết task và nhờ reviewer xem lại
```

Không thể dùng một giá trị `OPEN` duy nhất để hiểu tiến độ đó. Ngược lại, PR `MERGED` có thể có build triển khai production bị lỗi: hai trạng thái thuộc hai giai đoạn khác nhau.

## 4. Lọc PR theo trạng thái trong giao diện Bitbucket Cloud

### 4.1. Từ repository

1. Đăng nhập Bitbucket Cloud, xác nhận đúng workspace và repository, ví dụ `acme-engineering/checkout-api`.
2. Trong sidebar, mở **Pull requests**.
3. Dùng bộ lọc **Status** / **Filter by** (tên có thể đổi theo phiên bản) để chọn **Open**, **Merged** hoặc **Declined**.
4. Nếu cần theo dõi PR chưa sẵn sàng review, bật lựa chọn **Draft** trong bộ lọc.
5. Sử dụng các bộ lọc sẵn có về tác giả, reviewer, branch hoặc thời gian nếu giao diện cung cấp, sau đó mở từng PR cần kiểm tra.
6. Xem ID, tiêu đề, author, source/destination, thời điểm cập nhật; **mở chi tiết** để biết reviewer, tasks, build và merge checks.

Để tìm những PR đã bị từ chối, tài liệu Atlassian chỉ rõ vào **Pull requests → Filter by → Declined**. Đừng suy rằng PR biến mất khỏi danh sách Open là nó đã được merge; nó có thể đã bị decline hoặc đang bị ẩn vì filter. <https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/>

### 4.2. Từ trang Your work và thông báo

Reviewer có thể theo dõi các PR được yêu cầu review trong mục **Pull requests to review** trên **Your work**. Thông báo email/app có thể báo khi PR được tạo, author cập nhật, có comment/approval hoặc merge. Tuy nhiên:

- Tắt hoặc bỏ lỡ thông báo **không làm PR biến mất**.
- Một reviewer xem thông báo không chứng minh đã review phiên bản commit mới nhất.
- Nhóm nên có bảng kiểm kê và nhắc việc định kỳ thay vì dựa hoàn toàn vào hộp thư của một cá nhân.

### 4.3. Danh sách ví dụ

| PR | Trạng thái | Tín hiệu thực tế | Ai cần xử lý? |
| --- | --- | --- | --- |
| #81 — Bổ sung timeout cho cổng thanh toán | OPEN | 1/2 approvals, build xanh | Reviewer còn lại |
| #82 — Thay cấu trúc bảng order | OPEN, Draft | Chưa sẵn sàng review chính thức | Author hoàn thiện và chọn Ready for review |
| #75 — Sửa lỗi xử lý trạng thái đơn | MERGED | Đã vào `main`, deployment staging đang chạy | Release owner/QA xác nhận |
| #69 — Thử cache checkout | DECLINED | Đã chọn phương án thiết kế khác | Author cập nhật ticket, dọn branch theo quy trình |
| #65 — Bổ sung kiểm soát input | OPEN | Task chưa resolve, build đỏ | Author sửa và reviewer đánh giá lại |

Bảng trên là **dữ liệu giả định để học**, không phải trạng thái thực tế của một repository nào.

## 5. Theo dõi PR đang OPEN

Một PR OPEN chưa phải là công việc “xong” hay “lỗi”; cần xác định **việc tiếp theo** và **người chịu trách nhiệm**.

### Quy trình kiểm tra từng PR

1. **Đúng source/destination?** PR từ `feature/COM-142-timeout` phải nhắm vào `main` nếu đó là nhánh tích hợp theo chính sách nhóm.
2. **Có ngữ cảnh đầy đủ?** Tiêu đề, ticket, mục đích, tiêu chí nghiệm thu, test và rủi ro đã được mô tả chưa?
3. **Có reviewer phù hợp?** Reviewer được chỉ định có quyền truy cập repository và đủ chuyên môn không?
4. **Đã review phiên bản mới nhất?** Khi tác giả push commit bổ sung, kiểm tra diff mới và các approval có cần reset theo chính sách không.
5. **Task và Changes requested thế nào?** Comment nhận xét không đồng nghĩa task đã được resolve; yêu cầu chỉnh sửa cần được xử lý và trao đổi.
6. **Build status của commit mới nhất?** Xem Bitbucket Pipelines hoặc build status tích hợp, phân biệt `SUCCESSFUL`, `FAILED` và `INPROGRESS` theo hệ thống.
7. **Có merge conflict hoặc nhánh đích đã đi xa?** Xem thông báo mergeability; đồng bộ branch hợp lý, giải quyết conflict và test lại.
8. **Có merge checks bắt buộc?** Xem checklist và nhánh được bảo vệ; không dựa vào nút Merge còn bấm được nếu gói dịch vụ chỉ cảnh báo.
9. **Chỉ định hành động tiếp theo:** ai sửa, ai review, khi nào kiểm tra lại, blocker là gì?

### Reviewer chấp thuận không phải MERGED

Một reviewer chọn **Approve** chỉ chứng tỏ họ đã chấp thuận thay đổi theo góc nhìn review. PR vẫn **OPEN** cho đến khi thực hiện merge thành công. Tương tự, một reviewer chọn **Request changes** không làm PR thành `DECLINED`.

Với Bitbucket Cloud, cấu hình **merge checks** có thể kiểm tra số approvals, approvals từ default reviewers, request changes, unresolved tasks, build trên commit cuối và độ lệch so với nhánh đích. **Khả năng chặn merge cứng** khi check chưa đạt phụ thuộc chính sách và gói dịch vụ, ví dụ tính năng Premium. Không viết quy trình dựa trên giả định mọi check luôn chặn ở mọi gói. Tham khảo [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

### Mẫu comment nhắc việc phù hợp

```text
PR #81 hiện đang OPEN:
- Source → destination: feature/COM-142-timeout → main
- Chưa đạt: 1 approval còn thiếu, 1 task cần phản hồi
- Build ở commit mới nhất: SUCCESSFUL
- Hành động: reviewer thứ hai xem thay đổi retry/timeout;
  tác giả cập nhật mô tả kiểm thử trường hợp timeout
- Kiểm tra lại: phiên review kế tiếp của nhóm
```

Thay vì thúc giục “merge ngay”, ghi bằng chứng và yêu cầu cụ thể. Tránh đăng token, payload nhạy cảm, dữ liệu người dùng hoặc thông tin production trong bình luận.

## 6. Khi nào chuyển OPEN thành MERGED?

**Merge** là quyết định tích hợp mã từ source vào destination; không nên dựa duy nhất vào số approvals hoặc màu xanh của một build.

### Checklist trước merge

| Kiểm tra | Tiêu chí |
| --- | --- |
| Source/destination | Đúng repository và branch, không nhầm upstream/fork hoặc branch release |
| Nội dung thay đổi | Diff phù hợp ticket, không chứa secret, thay đổi ngoài phạm vi đã được giải thích |
| Review | Đủ reviewer/approval theo chính sách, không có yêu cầu sửa quan trọng còn bỏ ngỏ |
| Tasks | Tất cả task bắt buộc được resolve theo merge checks |
| CI | Build/test trên commit mới nhất đạt mức yêu cầu; kết quả có thể tái hiện |
| Mergeability | Không còn conflict chưa xử lý; branch đáp ứng các restriction |
| Quyền | Người merge có quyền Write/Admin phù hợp và được cho phép merge vào nhánh đích |
| Release | Có ghi chú migration, feature flag, rollback hoặc bước triển khai nếu thay đổi có rủi ro |

### Thao tác merge trên Bitbucket

1. Mở PR ở trạng thái **OPEN**.
2. Xem checklist, commit/diff và trạng thái build; giải quyết những kiểm tra chưa đạt.
3. Chọn **Merge** khi có quyền và thay đổi đã sẵn sàng.
4. Chọn **merge strategy** mà repository cho phép: merge commit, fast-forward hoặc squash, tùy chính sách.
5. Kiểm tra commit message và lựa chọn **Close source branch** nếu source/destination thuộc cùng repository, branch là nhánh ngắn hạn không còn cần và việc xóa được cho phép.
6. Xác nhận **Merge**, rồi tải lại PR và xác nhận trạng thái **MERGED**.

Một số PR khác có nội dung commit nằm hoàn toàn trong branch vừa được merge cũng có thể được Bitbucket đánh dấu merged; vì vậy khi báo cáo kiểm tra PR riêng và không suy rằng mỗi PR đều trải qua một thao tác Merge độc lập. <https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/>

### Vì sao merge strategy ảnh hưởng kiểm tra sau merge?

| Chiến lược | Đặc điểm lịch sử | Cách xác minh |
| --- | --- | --- |
| **Merge commit** | Giữ các commit source và thường tạo merge commit trên nhánh đích | Xem merge commit và commit graph trên destination |
| **Fast-forward** | Di chuyển nhánh đích tới commit mới nếu lịch sử cho phép | Xem commit đầu mút và lịch sử destination |
| **Squash** | Gộp thay đổi thành commit mới, không nhất thiết giữ SHA gốc | Xem commit squash, diff và nội dung trên destination |

**Không dùng `git branch --merged` làm bằng chứng duy nhất** với squash/cherry-pick/rebase, vì commit ancestry có thể không phản ánh việc patch đã được tích hợp.

### Sau merge cần theo dõi gì?

- Xác nhận PR hiển thị `MERGED` và destination chính xác.
- Kiểm tra commit của thay đổi xuất hiện trên branch đích theo chiến lược đã chọn.
- Theo dõi pipeline sau merge: build/test/deploy staging hoặc production có thể chạy độc lập.
- Cập nhật ticket, release note hoặc lịch phát hành nếu nhóm yêu cầu.
- Xác nhận có thể dọn source branch hay phải giữ theo vòng đời release/hotfix.
- Nếu phát hiện lỗi, đánh giá **revert** hoặc fix-forward bằng thay đổi mới; không sửa trạng thái PR cũ bằng tay.

Bitbucket Cloud có quy trình **Revert pull request** tạo branch với commit đảo thay đổi và dẫn tới tạo PR mới trong những trường hợp hỗ trợ. Hỗ trợ revert trong giao diện có giới hạn theo merge strategy, đặc biệt với một số kiểu fast-forward/squash; nếu gặp lỗi phải xử lý bằng Git và review theo quy trình, không tuyên bố rằng mọi PR đã merge đều revert được bằng một nút. <https://support.atlassian.com/bitbucket-cloud/kb/unable-to-revert-pull-request-in-bitbucket-cloud/>

## 7. Khi nào và cách nào DECLINE pull request?

**Decline** phù hợp khi nhóm quyết định **không tích hợp thay đổi của PR này trong trạng thái hiện tại**. Nó không phải nút báo reviewer chưa đồng ý một chi tiết nhỏ.

### Tình huống có thể cần decline

- Yêu cầu nghiệp vụ/ticket đã bị hủy hoặc không còn đúng ưu tiên.
- Giải pháp được thay thế bởi PR khác hoặc một thiết kế được chọn khác.
- PR mở nhầm source/destination hoặc được tạo trùng và cần thay bằng PR đúng.
- Branch chứa thay đổi không còn phù hợp; author và người phụ trách thống nhất không tiếp tục.
- Một thay đổi cần chia nhỏ/thực hiện lại từ đầu để đáp ứng tiêu chí kiểm thử hoặc bảo mật.

**Chưa nên decline chỉ vì:** chưa đủ approvals, build đỏ, có merge conflict, còn task, reviewer yêu cầu sửa. Các tình trạng này thông thường cần sửa PR đang OPEN, trừ khi nhóm chủ động quyết định dừng đề xuất.

### Thao tác decline trên Bitbucket Cloud

1. Mở PR và xác minh đây là PR cần kết thúc.
2. Thảo luận với author/owner nếu PR có công việc đang tiếp diễn hoặc liên quan release.
3. Ghi lý do ngắn gọn ở comment/description hoặc trường lý do nếu được cung cấp; trỏ tới ticket hoặc PR thay thế.
4. Trong menu **More options (…)** của PR, chọn **Decline** (vị trí có thể khác ở giao diện mới).
5. Xác nhận thao tác và kiểm tra trạng thái chuyển sang **DECLINED**.
6. Mở bộ lọc **Declined** để tìm lại PR và xác nhận comment/tasks vẫn còn.

Theo tài liệu hiện hành của Atlassian, **tác giả PR hoặc reviewer** có thể decline. Quyền và chính sách tổ chức có thể giới hạn thao tác trong trường hợp cụ thể; không thử decline PR thật khi chưa được phép. <https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/>

### Hệ quả rất quan trọng

- **Không có thao tác Reopen PR đã DECLINED** trên Bitbucket Cloud theo hướng dẫn Atlassian.
- **Source branch và destination branch không bị thay đổi** chỉ vì decline.
- **Comment và task vẫn được giữ lại** để tham khảo lịch sử ra quyết định.
- Có thể tiếp tục bình luận trong PR declined, nhưng **commit mới push lên source branch sẽ không cập nhật PR declined**.
- Nếu nhóm muốn tiếp tục thay đổi từ branch đó, cần tạo **PR mới** và liên kết tới PR cũ để giữ ngữ cảnh.
- Xóa source branch sau decline là **quyết định dọn branch riêng**, không diễn ra mặc nhiên và không nên thực hiện khi còn commit cần bàn giao.

### Mẫu ghi lý do từ chối

```text
Decline PR #69 — thử nghiệm cache checkout.

Lý do: Sau thử tải, nhóm thống nhất chuyển sang cache tại
tầng gateway; giải pháp trong PR #69 không được đưa vào main.

Phạm vi: Chỉ decline đề xuất trong PR này, không xóa nhánh nguồn.
Theo dõi: Ticket COM-180 ghi quyết định; PR thay thế sẽ được tạo
từ nhánh mới khi thiết kế được chấp thuận.

Xác nhận: Author và tech lead đã thống nhất.
```

Một lý do rõ ràng giúp người khác hiểu **tại sao PR không được merge**, không phải nhầm với reviewer chưa đọc hoặc quên xử lý CI.

## 8. Từ DECLINED quay lại vòng phát triển như thế nào?

**Không dùng trạng thái cũ làm PR đang hoạt động.** Nếu yêu cầu quay lại, quy trình là:

1. Đọc lại lý do decline, comment và task của PR cũ.
2. Xác minh ticket vẫn còn nhu cầu và có owner mới hoặc cũ.
3. Kiểm tra source branch còn tồn tại; nếu đã xóa, xác định commit/tác phẩm cần khôi phục theo quyền và quy trình.
4. Cập nhật branch trên nền destination hiện tại, sửa nội dung và chạy test.
5. Tạo **pull request mới** từ branch phù hợp.
6. Mô tả PR mới và dẫn link tới PR declined cũ; chỉ định reviewer và kiểm tra merge checks lại từ đầu.

```mermaid
flowchart LR
    OLD["PR #69 DECLINED"] --> REVIEW["Xem lý do và quyết định"]
    REVIEW --> NEED{"Yêu cầu còn cần?"}
    NEED -- "Không" --> END["Lưu lịch sử; dọn branch theo chính sách"]
    NEED -- "Có" --> NEWBR["Tiếp tục branch hoặc tạo branch mới"]
    NEWBR --> TEST["Sửa code, cập nhật test"]
    TEST --> NEWPR["Tạo PR mới; liên kết PR #69"]
    NEWPR --> OPEN["OPEN: review lại"]
```

Tạo PR mới **không tự chuyển approvals** từ PR declined sang PR mới và không có nghĩa CI cũ đủ dùng. Reviewer phải xem trạng thái mã hiện tại.

## 9. Báo cáo và theo dõi trạng thái theo nhóm

Nếu hàng tuần nhóm chỉ hỏi “Có bao nhiêu PR open?”, có thể bỏ sót PR chờ review, chờ CI, draft hoặc PR bị decline do sai quy trình. Nên theo dõi cả **kết quả** lẫn **điểm nghẽn**.

### Bảng theo dõi khuyến nghị

| Trường | Ví dụ | Tại sao cần? |
| --- | --- | --- |
| Repository/PR | `checkout-api#81` | Định danh không nhầm giữa các repository |
| Author/owner | Developer A | Người chịu trách nhiệm xử lý tiếp |
| Source → destination | `feature/COM-142 → main` | Kiểm tra phạm vi hợp nhất |
| State | OPEN | Mức vòng đời chính |
| Draft/Ready | Ready for review | Biết reviewer có thể chốt chưa |
| Reviewers | 1/2 approved | Điểm chờ review |
| Tasks | 1 unresolved | Việc cần giải quyết |
| Latest build | FAILED / INPROGRESS / SUCCESSFUL | CI ở commit hiện hành |
| Mergeability | Conflict hoặc merge checks chưa đạt | Lý do chưa merge |
| Updated | Thời điểm cập nhật PR | Dùng để nhận diện ứng viên cần theo dõi |
| Next action | Developer sửa test retry | Hành động thực tế, không chỉ con số |
| Outcome | MERGED/DECLINED + link quyết định | Chứng cứ kết thúc và audit trail |

**Dùng thời gian cập nhật cẩn thận:** `updated_on` không phải lúc author lần cuối viết mã. Comment và thay đổi metadata có thể làm thời gian cập nhật PR thay đổi. Nếu đặt SLA, ghi rõ đo từ thời điểm nào: tạo PR, Ready for review, reviewer được chỉ định, commit cuối hay lần reviewer phản hồi.

### Đề xuất cách tổ chức hoạt động hằng ngày

- **Đầu ngày/sprint:** xem PR OPEN đang cần reviewer; tách PR Draft chưa sẵn sàng và PR có blocker.
- **Trong review:** cập nhật comment/task, theo dõi build mới nhất sau mỗi push.
- **Sau merge:** xác nhận PR MERGED, pipeline sau merge, cập nhật ticket và dọn source branch theo chính sách.
- **Sau decline:** ghi lý do, trỏ tới PR thay thế/ticket và xác định vòng đời branch còn lại.
- **Định kỳ:** phân loại PR OPEN lâu ngày theo owner và blocker, tránh tự động decline chỉ vì quá thời gian.

Có thể áp dụng ngưỡng nhắc việc **theo quy ước nội bộ**, ví dụ PR chờ review quá hai ngày làm việc cần nhắc reviewer. Đây là gợi ý tổ chức công việc, **không phải mặc định Bitbucket**.

### Chỉ số gợi ý

| Chỉ số | Cách hiểu hữu ích | Tránh diễn giải sai |
| --- | --- | --- |
| Số PR OPEN | Quy mô công việc đang trong pipeline review | Không phải tất cả đều chậm |
| PR OPEN chờ review | Nút thắt nguồn lực reviewer | Không quy trách nhiệm khi thiếu ngữ cảnh |
| PR OPEN có build lỗi | Công việc cần hỗ trợ CI/test | Build đỏ không đồng nghĩa mã chắc chắn sai |
| PR MERGED theo kỳ | Số đề xuất đã tích hợp | Không tự đo chất lượng hay deployment |
| PR DECLINED có lý do | Truy vết quyết định không tích hợp | Tỷ lệ decline cao chưa đủ kết luận team kém |
| Thời gian từ Ready đến quyết định | Độ trễ quy trình review | Cần tách weekends, blocker và thay đổi ưu tiên |

Chỉ sử dụng các số liệu này để phát hiện vấn đề quy trình và hỗ trợ nhóm, không biến chúng thành đánh giá năng suất cá nhân thiếu ngữ cảnh.

## 10. Dùng REST API để tra cứu trạng thái (nâng cao)

Bitbucket Cloud có REST API để truy xuất PR theo repository. Đây là phương án cho báo cáo hoặc dashboard; không cần thiết với người mới chỉ sử dụng giao diện.

**Endpoint đọc danh sách:**

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests
```

Mặc định API trả về **PR OPEN**. Để lấy trạng thái khác, dùng tham số truy vấn `state`; nhiều trạng thái có thể được lấy bằng cách **lặp lại state**:

```text
# Mỗi URL minh họa một thao tác tra cứu; không có token thật trong tài liệu
https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=OPEN

https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=MERGED

https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=DECLINED

https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=OPEN&state=MERGED
```

Ví dụ dùng cURL để đọc PR đã MERGED (placeholder token, **không** sao chép credential thật vào tài liệu/repository):

```bash
curl --request GET \
  --url 'https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=MERGED' \
  --header 'Accept: application/json' \
  --header 'Authorization: Bearer <TOKEN_DOC_CHI_DUNG_VI_DU>'
```

Token thật cần có **phạm vi đọc pull request** phù hợp, ví dụ `read:pullrequest:bitbucket` đối với API token theo mô hình hiện hành. Cơ chế cấp token, loại auth và quy định doanh nghiệp có thể khác; không hard-code token vào script, tài liệu, command line lưu lịch sử hay build logs. Dùng secret manager/kênh bảo mật đã được phê duyệt khi triển khai automation.

Một **response rút gọn minh họa**, không phải dữ liệu thật:

```json
{
  "pagelen": 10,
  "values": [
    {
      "id": 75,
      "title": "COM-155: Fix order status",
      "state": "MERGED",
      "draft": false,
      "created_on": "2026-11-20T09:00:00+00:00",
      "updated_on": "2026-11-21T10:30:00+00:00",
      "source": {"branch": {"name": "fix/COM-155-order-status"}},
      "destination": {"branch": {"name": "main"}}
    }
  ]
}
```

**Lưu ý phân trang:** `values` là danh sách **một trang**; cần theo đường dẫn `next` khi API trả về để lấy đầy đủ PR, không tự đoán số trang tiếp theo. Chỉ số `size` có thể không luôn xuất hiện. API cũng hỗ trợ lọc `q` và sắp xếp `sort`, nhưng phải URL-encode chính xác biểu thức.

Các webhook events liên quan có tên **`pullrequest:created`**, **`pullrequest:updated`**, **`pullrequest:fulfilled`** (merge) và **`pullrequest:rejected`** (decline). Tên event ở API/webhook không nhất thiết trùng chữ của nhãn trạng thái trong UI. Hệ thống nhận webhook phải xác minh nguồn gửi và xử lý trùng lặp/trễ/mất sự kiện; để làm báo cáo chính xác nên **đối chiếu trạng thái hiện tại bằng API** thay vì coi một webhook riêng lẻ là sự thật vĩnh viễn.

Tài liệu chính thức: [Bitbucket Cloud REST API — Pull requests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) và [Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/).

## 11. Các tình huống nhầm trạng thái và cách xử lý

| Hiện tượng | Diễn giải đúng | Hành động |
| --- | --- | --- |
| PR không thấy trong danh sách Open | Có thể MERGED, DECLINED hoặc Draft bị ẩn | Kiểm tra các bộ lọc trạng thái và Draft |
| Reviewer đã Approve nhưng PR vẫn OPEN | Approval là trạng thái review, không phải merge | Kiểm tra merge checks/quyền, thực hiện Merge khi sẵn sàng |
| Reviewer chọn Changes requested | PR vẫn OPEN, cần author sửa | Ghi task rõ ràng, cập nhật commit và review lại |
| Build xanh nhưng Merge bị chặn | Thiếu approval, có task, conflict hoặc branch restriction | Xem merge checklist, kiểm tra commit mới nhất |
| Build đỏ mà vẫn bấm được Merge | Check có thể chỉ cảnh báo trên gói/cấu hình hiện tại | Tuân thủ chính sách nhóm; không bỏ qua lỗi chỉ vì nút còn hoạt động |
| PR đã MERGED nhưng branch nguồn vẫn còn | Lựa chọn Close source branch chưa áp dụng hoặc branch được giữ | Đánh giá lifecycle và dọn nhánh theo quy trình |
| PR đã MERGED nhưng production chưa có tính năng | Merge khác deployment; pipeline có thể chưa chạy/xong | Xem pipeline và trạng thái phát hành |
| PR DECLINED vẫn còn source branch | Decline không xóa Git branch | Bàn giao/xem commit, sau đó dọn branch riêng nếu phù hợp |
| Không thể Reopen PR DECLINED | Bitbucket Cloud không hỗ trợ reopen declined PR | Tạo PR mới từ branch thích hợp, link PR cũ |
| Push thêm commit nhưng PR DECLINED không cập nhật | PR declined không tiếp tục theo dõi commit mới | Tạo PR mới thay vì dùng lại PR cũ |
| Pull request mới không kế thừa approval cũ | Đây là PR khác, diff/commit có thể khác | Review và kiểm tra CI lại |
| PR có diff rỗng hoặc nhánh đã tích hợp qua squash | Git commit graph và nội dung có thể không tương ứng đơn giản | Xem PR history, commit/patch trên destination |
| API chỉ trả về PR OPEN | Đó là trạng thái mặc định của endpoint list | Truyền `state=MERGED`/`DECLINED`, phân trang đúng |
| PR #75 trên repo A và #75 trên repo B | ID PR có ngữ cảnh theo repository | Ghi workspace/repo cùng PR ID trong báo cáo |

## 12. Kịch bản thực tế: theo dõi bốn PR trong một sprint

**Bối cảnh:** Nhóm Commerce quản lý repository `checkout-api`. Cuối sprint, tech lead rà soát:

| PR | Hiện trạng | Quyết định đề xuất |
| --- | --- | --- |
| #81 — Timeout thanh toán | OPEN, build pass, còn 1 approval | Giữ OPEN, nhờ reviewer còn lại xem |
| #82 — Thay đổi bảng order | OPEN, Draft, test chưa xong | Giữ Draft, author hoàn thành migration/test |
| #75 — Sửa lỗi trạng thái đơn | MERGED, staging chạy | Xác nhận staging, theo dõi release rồi dọn source |
| #69 — Cache checkout cũ | DECLINED, có quyết định kiến trúc mới | Giữ lịch sử và link ticket, không tự reopen |

### Trình tự xử lý

**PR #81:** mở PR, kiểm tra diff và build trên commit cuối. Không merge khi review chưa đáp ứng chính sách. Gắn rõ người review còn lại và thời điểm xem lại.

**PR #82:** author chưa sẵn sàng nên để Draft. Không xếp chung với các PR Ready đang chờ reviewer; khi đủ test thì chuyển Ready for review và nhờ reviewer kiểm tra.

**PR #75:** xác minh destination branch/commit và merge strategy, cập nhật ticket và tình trạng staging. Trạng thái PR vẫn MERGED dù production chưa deploy.

**PR #69:** đọc lý do decline, đảm bảo giải pháp mới có owner. Nếu sau này quay lại phương án cache thì tạo PR mới; không kỳ vọng PR #69 mở lại.

### Biên bản rà soát mẫu

```text
Repository: acme-engineering/checkout-api
Kỳ rà soát: Sprint Commerce 24

OPEN (Ready): #81 — chờ 1 reviewer; build pass.
OPEN (Draft): #82 — author còn hoàn thiện migration và test.
MERGED: #75 — code đã vào main; staging cần QA xác nhận.
DECLINED: #69 — quyết định thay thiết kế; giữ link tới ticket.

Hành động:
- Developer A: cập nhật test/description #81 nếu review yêu cầu.
- Reviewer B: hoàn thành review #81.
- Developer C: chuyển #82 sang Ready khi CI và migration đạt.
- QA/Release owner: nghiệm thu #75 trên staging.
- Tech lead: ghi quyết định của #69 vào ticket.
```

Bảng theo dõi nên ghi **thời điểm chụp trạng thái**, vì PR có thể thay đổi sau phiên rà soát.

## 13. Bài thực hành có tiêu chí đánh giá

Thực hành trên **repository thử nghiệm** hoặc repository bạn được cấp quyền; không tự merge/decline PR thật của đồng nghiệp ngoài phạm vi cho phép.

### Nhiệm vụ

1. Tạo branch `feature/TRAIN-201-readme`, cập nhật một đoạn README và mở PR vào nhánh đích thực hành (chẳng hạn `main`).
2. Ghi lại PR ID, source/destination, author, reviewer, trạng thái `OPEN`, thông tin Draft/Ready và build.
3. Nhờ một reviewer bình luận, tạo task hoặc approval theo chính sách; giải thích vì sao PR vẫn OPEN.
4. Đưa PR đủ điều kiện và merge nếu bạn được phép; ghi nhận trạng thái `MERGED`, merge strategy và commit trên destination.
5. Tạo PR thứ hai `experiment/TRAIN-202-cache`. Với sự thống nhất của người phụ trách, ghi lý do rồi decline; kiểm tra trạng thái `DECLINED` và source branch vẫn còn.
6. Muốn tiếp tục thử nghiệm, tạo PR **mới** từ branch phù hợp và liên kết tới PR đã decline.
7. Dùng bộ lọc Open/Merged/Declined/Draft để tìm lại từng PR. Nếu có quyền API, thử GET từng `state` theo ví dụ không dùng token thật trong tài liệu.
8. Nộp bảng kiểm kê PR và giải thích khác biệt giữa PR state, review, CI và deployment.

### Bảng tiêu chí đạt

| Tiêu chí | Bằng chứng mong đợi |
| --- | --- |
| Xác định PR state đúng | Open/Merged/Declined tương ứng lịch sử thao tác |
| Phân biệt Draft/Ready | Không coi Draft là trạng thái merge cuối |
| Theo dõi review và CI | Ghi approval, task và build ở commit mới nhất |
| Merge an toàn | Đúng destination, đáp ứng chính sách, xác minh commit/nội dung |
| Decline đúng quy trình | Có lý do, PR cũ không reopen, branch nguồn không tự xóa |
| Quay lại yêu cầu | PR mới link PR declined cũ |
| Báo cáo có hành động | Ghi owner, next action, kỳ rà soát và blocker |
| Bảo mật | Không đưa token, secrets hoặc dữ liệu repo private ra nơi không được phép |

### Câu hỏi tự kiểm tra

1. PR `OPEN` có thể đã được reviewer Approve chưa? Vì sao?
2. `Draft` có phải trạng thái API `state` ngang với MERGED và DECLINED không?
3. Một PR có build xanh nhưng vẫn không merge được vì những lý do nào?
4. PR `MERGED` có đảm bảo ứng dụng đã phát hành trên production không?
5. Điều gì xảy ra với branch và comments khi PR bị decline?
6. Vì sao không thể chỉ bấm Reopen trên PR `DECLINED` ở Bitbucket Cloud?
7. Nếu PR đã decline mà author vẫn push commit mới lên source branch, PR cũ có cập nhật không?
8. Muốn lấy PR đã MERGED qua API, bạn cần truyền tham số nào?
9. Vì sao báo cáo cần kèm repository cùng PR ID?
10. Nếu kết quả merge checks chỉ cảnh báo, trách nhiệm thực thi quy trình review thuộc về ai?

## 14. Tài liệu tham khảo chính thức

- [Atlassian — Create a pull request to merge your change](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-to-merge-your-change/): tạo PR và đặt ngữ cảnh review.
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): reviewer, approvals, comments và decline.
- [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/): Draft/Ready for review, bộ lọc Draft và khả năng merge.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): merge dialog, chiến lược merge, checklist và source branch.
- [Atlassian — Decline a pull request](https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/): quyền decline, tác động và không thể reopen.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): reviews, task, build và giới hạn gói dịch vụ.
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): CI/build status theo commit và PR.
- [Atlassian — Unable to revert pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/unable-to-revert-pull-request-in-bitbucket-cloud/): giới hạn revert theo merge strategy.
- [Atlassian Developer — Bitbucket Cloud REST API: Pull requests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): trường `state`, truy vấn danh sách, phân trang và token scopes.
- [Atlassian — Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): webhook events cho PR created/updated/fulfilled/rejected.

> **Ghi nhớ:** **OPEN** có nghĩa PR còn trong vòng quyết định; **MERGED** xác nhận Bitbucket đã tích hợp thay đổi vào nhánh đích; **DECLINED** chấm dứt PR đó mà không xóa branch và không thể reopen. Khi theo dõi, luôn kèm review, CI, destination, owner và hành động tiếp theo — trạng thái PR một mình không nói hết chất lượng hoặc tiến độ phát hành.
