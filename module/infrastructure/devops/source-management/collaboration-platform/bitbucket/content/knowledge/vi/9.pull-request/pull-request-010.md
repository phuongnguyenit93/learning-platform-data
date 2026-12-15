# Tìm kiếm, lọc và quản lý danh sách pull request

## 1. Mục tiêu và bối cảnh

Khi một nhóm có nhiều repository trong Bitbucket Cloud, danh sách **pull request (PR)** có thể gồm công việc đang chờ review, PR đang sửa theo góp ý, nhánh hotfix cần xử lý sớm, PR dạng nháp, các thay đổi đã hợp nhất và những đề xuất bị từ chối. Mở từng PR rồi đọc thủ công sẽ mất thời gian, nhất là khi người quản lý cần trả lời: **PR nào cần chú ý ngay, ai đang chờ phản hồi, có gì bị chặn và bản phát hành đã merge những thay đổi nào?**

Bài thuộc chương **Pull request** của module cộng tác phát triển trên Bitbucket. Nội dung tập trung vào việc **tìm đúng PR, thu hẹp danh sách, đánh giá trạng thái và tổ chức công việc tiếp theo**, không đi sâu vào cách viết mã, tạo pipeline hoặc phân quyền từ đầu.

Sau bài học, bạn có thể:

- Mở đúng trang danh sách PR theo repository và trang công việc review của bản thân.
- Phân biệt **Open, Merged, Declined** với thuộc tính **Draft**; biết cách hiển thị các PR nháp thường bị ẩn khỏi danh sách mặc định.
- Tìm một PR theo **repository, tiêu đề, mã issue, số PR, source/destination branch, tác giả hoặc reviewer** bằng các phương pháp phù hợp.
- Dùng bộ lọc và sắp xếp của giao diện; biết khi nào nên chuyển sang Bitbucket Cloud REST API để lọc có cấu trúc.
- Triage PR đang mở theo ưu tiên, tuổi PR, tiến độ review, comments/tasks, build status, merge checks và xung đột.
- Điều phối người review, cập nhật mô tả/branch, đánh dấu draft hoặc xử lý PR đã lỗi thời mà không bỏ qua quyền và quy trình bảo mật.
- Lập bảng theo dõi PR có bằng chứng và đo một số chỉ số đơn giản phục vụ review nhóm.

> **Phạm vi:** Bài dùng **Bitbucket Cloud** tại https://bitbucket.org. Giao diện có thể thay đổi theo bản cập nhật và quyền tài khoản; các trường lọc trên trang cụ thể cần được xác nhận trong workspace thực tế. Những tên workspace, repository và PR dưới đây là **ví dụ giả định**.

## 2. Các khái niệm phải phân biệt trước khi lọc

### 2.1. Một PR là đề xuất thay đổi, không phải một branch

PR chứa thông tin về **source repository/branch**, **destination repository/branch**, tiêu đề, mô tả, author, reviewers, commits, diff và hoạt động review. Một branch có thể liên quan đến nhiều PR theo những đích khác nhau; tên branch không đồng nhất với số PR.

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Workspace / repository | Kho mã chứa danh sách PR bạn đang xem. | `engineering-demo/checkout-api` |
| PR ID | Số định danh PR **trong repository**. | `#42` |
| Title | Mục đích ngắn của thay đổi. | `fix: prevent duplicate payment (PAY-218)` |
| Author | Người tạo PR. | Thành viên phụ trách chức năng. |
| Reviewers | Những người được thêm để xem xét code. | Một hoặc nhiều maintainer. |
| Source | Nhánh chứa thay đổi đề xuất. | `fix/PAY-218-duplicate-payment` |
| Destination | Nhánh sẽ nhận thay đổi khi merge. | `main` hoặc `develop` |
| Updated | Thời điểm PR được cập nhật gần nhất; **không nhất thiết** là thời điểm commit mới nhất. | Dùng để xếp PR mới có hoạt động lên trước. |
| State / Draft | Trạng thái vòng đời và thuộc tính sẵn sàng review. | `OPEN`, `MERGED`, `DECLINED`; `draft=true` |

**Chú ý:** `#42` ở `checkout-api` và `#42` ở `catalog-api` là **hai PR khác nhau**. Khi gửi link hoặc lập danh sách tổng hợp, luôn ghi **workspace/repo/#ID** để tránh nhầm.

### 2.2. Trạng thái vòng đời và mức độ sẵn sàng

| Trạng thái | Ý nghĩa sử dụng | Hành động thường gặp |
| --- | --- | --- |
| **Open** | PR chưa được merge hoặc decline, còn đang được xem xét. | Review, trả lời comment, sửa code, kiểm tra build và merge conditions. |
| **Draft** | PR được đánh dấu đang làm dở, **chưa sẵn sàng merge**. Đây là thuộc tính/cách hiển thị riêng, không nên đồng nhất với `DECLINED`. | Tiếp tục chuẩn bị; chuyển sang **Ready for review** khi đủ điều kiện. |
| **Merged** | Các thay đổi PR đã được hợp nhất theo hành động merge được ghi nhận. | Kiểm tra nhánh đích, lịch sử commit, việc xóa source branch và release. |
| **Declined** | Đề xuất được đóng mà không merge. | Ghi lý do từ chối, liên kết PR thay thế nếu có; không tính là thay đổi đã phát hành. |

Trong giao diện, một PR draft vẫn thuộc luồng công việc **chưa hoàn tất** nhưng có thể bị **ẩn khỏi danh sách mặc định**. Theo hướng dẫn Atlassian về draft PR, để xem chúng cần mở **Pull requests → Status filter → Draft**. Không nhầm một PR không hiện trên màn hình với một PR đã bị xóa.

~~~
PR mở bình thường ──────→ Review ──→ Đạt checks ──→ Merged
       │                     │
       │                     └────→ Declined khi không tiếp tục
       ↓
     Draft ─────────────→ Mark as ready ─────────→ Review
~~~

Mũi tên chỉ hành trình thông thường, không phải mọi chuyển trạng thái đều hợp lệ với mọi quyền/tình huống. Draft PR có thể được review sơ bộ, nhưng **không thể merge cho tới khi được đánh dấu Ready for review**. Các điều kiện merge khác vẫn tiếp tục áp dụng.

Nguồn: [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/).

## 3. Ba nơi thường dùng để tìm pull request

### 3.1. Danh sách trong một repository

Với người xử lý mã của một repo, đây là điểm bắt đầu:

1. Đăng nhập Bitbucket Cloud bằng tài khoản được cấp quyền.
2. Mở đúng **workspace → repository**, ví dụ `engineering-demo/checkout-api`.
3. Chọn **Pull requests** trong thanh điều hướng của repository.
4. Kiểm tra bộ lọc **Status**: trước tiên lấy những PR đang Open; sau đó chọn Draft, Merged hoặc Declined khi cần xem lịch sử.
5. Dùng các trường tìm/lọc/sắp xếp **được giao diện hiện tại cung cấp**; mở PR để xem chi tiết và đối chiếu.

Ví dụ, nếu cần tìm PR sửa timeout trong `checkout-api`, bắt đầu ở **repo đúng**, chọn trạng thái phù hợp rồi tìm cụm `timeout`, mã `PAY-218`, branch `hotfix/PAY-218-timeout` hoặc số PR từ thông báo, tùy ô tìm kiếm của trang đang hỗ trợ.

**Không kết luận** rằng mọi màn hình Bitbucket đều có bộ lọc Author/Reviewer/Branch giống nhau. Giao diện có thể thay đổi hoặc triển khai bộ lọc khác nhau; với bộ lọc chi tiết không có sẵn, dùng REST API hoặc bảng theo dõi có kiểm chứng.

### 3.2. Trang công việc cần bạn review

Atlassian hướng dẫn reviewer kiểm tra danh sách **Pull requests to review** trên dashboard **Your work**. Tại đây, bạn tập trung vào những PR mình đã được đề nghị xem xét.

- Mở **Your work → Pull requests to review** (tên menu có thể thay đổi).
- Kiểm tra các yêu cầu cần review, thời điểm cập nhật và repository liên quan.
- Mở PR cụ thể, xem **Overview**, **Files changed**, **Commits**, build/status và Tasks.
- Nếu đã được chọn làm reviewer nhưng không thấy PR, kiểm tra trạng thái Draft, quyền repo, tài khoản đang đăng nhập và thông báo mời review.

Bạn cũng có thể vào trang **Pull requests** của các repository thuộc workspace để giúp đồng nghiệp review những PR mà mình **chưa được thêm làm reviewer**. Chỉ có quyền xem PR không đồng nghĩa có quyền merge vào nhánh bảo vệ.

Nguồn: [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/).

### 3.3. Từ liên kết trực tiếp, thông báo hoặc Jira

Một link PR thường có dạng:

~~~text
https://bitbucket.org/<workspace>/<repository>/pull-requests/<id>
~~~

Ví dụ giả định:

~~~text
https://bitbucket.org/engineering-demo/checkout-api/pull-requests/42
~~~

Khi mở link từ email, chat hoặc Jira, xác minh **workspace, repo, PR ID, source/destination** trước khi hành động. Nếu không mở được, kiểm tra tài khoản và quyền repo; PR có thể vẫn tồn tại nhưng người nhận link không có quyền xem.

**Tìm kiếm toàn cục ≠ tìm danh sách PR:** Ô **Search Bitbucket** ở thanh trên cùng được Atlassian mô tả là tìm kiếm **file/repository/code**, đặt trọng tâm vào mã nguồn. Không mặc định rằng gõ tiêu đề PR ở đây sẽ thay thế bộ lọc PR của repository. Hãy dùng trang Pull requests, URL PR, thông báo review hoặc API phù hợp với mục tiêu.

Nguồn: [Atlassian — Search in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/search-in-bitbucket-cloud/).

## 4. Quy trình tìm, lọc và sắp xếp danh sách PR trên giao diện

Giả sử một repository có nhiều PR:

| PR | Title | State | Mục tiêu |
| --- | --- | --- | --- |
| `#41` | `feat: add discount UI (APP-301)` | Open | Chờ review vào `develop`. |
| `#42` | `fix: prevent duplicate payment (PAY-218)` | Open | Hotfix ưu tiên cao vào `main`. |
| `#43` | `docs: update onboarding` | Draft | Chưa sẵn sàng review chính thức. |
| `#39` | `chore: dependency cleanup` | Merged | Kiểm tra lịch sử thay đổi. |
| `#37` | `feat: replace payment API` | Declined | Tham khảo lý do đóng. |

Đây là **dữ liệu minh họa**, không khẳng định các PR thực tồn tại.

### Bước 1 — Chọn đúng phạm vi

Mở repository chứa PR mục tiêu. Trong hệ thống nhiều repo, hãy ghi lại slug workspace/repo và truy cập bằng bookmark đúng. Tránh lọc ở `catalog-api` khi vấn đề ở `checkout-api`; PR ID và branch có thể trùng nhau giữa các repo.

### Bước 2 — Chọn trạng thái

- **Open:** dành cho buổi daily review, theo dõi công việc cần merge hoặc đang bị chặn.
- **Draft:** dành cho người quản lý cần biết có gì đang chuẩn bị nhưng chưa sẵn sàng; phải bật lựa chọn Draft trong **Status filter** nếu mặc định bị ẩn.
- **Merged:** dành cho kiểm toán thay đổi, release notes, đối chiếu commit và thời điểm hợp nhất.
- **Declined:** dành cho việc tìm PR đã bị dừng, lý do quyết định, phương án thay thế.

Nếu giao diện cho chọn nhiều trạng thái, kiểm tra danh sách kết quả và nhãn trạng thái hiển thị trên từng PR; không suy diễn số lượng từ một bộ lọc chưa được áp dụng.

### Bước 3 — Thu hẹp theo nội dung hoặc người liên quan

Với các trường lọc/tìm kiếm **sẵn có trong giao diện đang dùng**:

| Câu hỏi | Dữ liệu dùng để tìm | Nếu UI thiếu bộ lọc |
| --- | --- | --- |
| PR cho issue `PAY-218` ở đâu? | Tiêu đề/mô tả, Jira key, tên source branch. | Dùng link từ Jira hoặc lọc qua API. |
| PR nào đang nhắm vào `main`? | Destination branch. | Kiểm tra chi tiết từng PR hoặc truy vấn API. |
| Ai tạo PR bị lỗi build? | Author + build/status. | Tra author trong PR, kết hợp bảng triage. |
| Những PR nào giao cho tôi review? | Reviewers / danh sách **Your work**. | Mở dashboard hoặc kiểm tra thành viên được thêm vào PR. |
| Những PR nào cũ, chưa ai phản hồi? | Updated/created date và activity. | Sắp xếp theo thời gian, kiểm tra Overview và Tasks. |
| PR nào đã được merge tuần trước? | State Merged + thời gian merge/closed. | Truy vấn API hoặc nhật ký phát hành. |

Không đưa từ khóa có bí mật, token hoặc dữ liệu khách hàng vào ô tìm kiếm hay URL chia sẻ. Tên PR/tên branch cũng có thể xuất hiện trong email và webhook.

### Bước 4 — Sắp xếp theo mục đích

Ưu tiên sắp xếp theo **mới cập nhật** khi cần phản hồi nhanh, hoặc **cũ cập nhật** khi tìm PR bị bỏ quên. Khi giao diện có các tùy chọn khác, chọn theo câu hỏi hiện tại thay vì mặc định. Lưu ý:

- **Updated gần đây** có thể chỉ do comment mới; không chứng minh code đã được sửa.
- **Created lâu** chưa chắc bị chậm: PR có thể là draft có chủ đích hoặc thay đổi lớn đã được thống nhất.
- **Merged gần đây** khác **created gần đây**; để báo cáo hiệu suất release nên xem thời điểm merge thực.
- Nếu danh sách chỉ hiển thị một phần, tiếp tục phân trang/tải thêm; kết quả màn hình đầu không đại diện toàn bộ PR.

### Bước 5 — Mở PR rồi xác minh trạng thái thật

Danh sách là cửa ngõ, không phải bằng chứng cuối cùng để quyết định merge. Bên trong PR, kiểm tra:

1. **Source / Destination:** có đúng hướng merge?
2. **Description:** mục đích, Jira link, test, thay đổi ngoài phạm vi?
3. **Files changed / Commits:** có commit mới sau lần review cuối?
4. **Reviewers / approvals:** còn thiếu reviewer nào?
5. **Tasks / unresolved comments:** tác giả còn việc phải xử lý?
6. **Build / Pipelines status:** test hiện tại đang pending, failed hay successful?
7. **Merge checks / branch restrictions:** PR có đủ điều kiện và người thao tác có quyền merge?
8. **Draft / Ready:** đã được đánh dấu sẵn sàng review hay chưa?

Nguồn: [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/).

## 5. Nhận diện các PR cần hành động ngay

Một trang PR dài thường khó phân biệt **tình trạng** và **động tác tiếp theo**. Hãy dùng ma trận triage:

| Dấu hiệu | Việc cần làm | Người phù hợp |
| --- | --- | --- |
| Draft, chưa sẵn sàng | Hỏi thời điểm dự kiến Ready; không gây áp lực merge. | Author / người quản lý công việc. |
| Open, chưa có reviewer | Thêm reviewer đúng năng lực và quyền, hoặc nhờ maintainer điều phối. | Author / maintainer. |
| Reviewer đã góp ý, task chưa xong | Tác giả sửa code, trả lời discussion, cập nhật PR. | Author. |
| PR có commit mới sau approval | Kiểm tra lại diff và chính sách phê duyệt lại. | Reviewer / maintainer. |
| Build/Pipelines failed | Mở log, xác định lỗi code, hạ tầng hay secret; sửa rồi chạy lại theo quy trình. | Author / CI owner. |
| Merge conflict | Đồng bộ branch, xử lý conflict, chạy test và push commit. | Author / người phụ trách nhánh. |
| Đủ checks, có quyền merge | Xác minh destination rồi merge theo chiến lược repo. | Người có quyền merge. |
| PR trùng lặp/lỗi thời | Xác định PR thay thế, ghi lý do, cân nhắc Decline theo quy trình. | Author / maintainer. |
| PR đã Merged | Kiểm tra nhánh đích và release tracking; không còn là việc chờ review. | Release lead / người theo dõi. |

### Đặt ưu tiên khi có nhiều PR

Thứ tự tham khảo, điều chỉnh theo quy định nhóm:

1. **Hotfix/incident có ảnh hưởng production** hoặc lỗ hổng bảo mật đang cần xử lý — vẫn phải xác minh review và kiểm soát rủi ro.
2. **PR đang chặn release** hoặc chặn các PR khác; xác minh tình trạng build/conflict.
3. **PR chờ review đã quá thời hạn SLA nội bộ**, không có phản hồi trong thời gian dài.
4. **PR sắp đủ điều kiện merge**, cần hành động nhỏ để hoàn tất.
5. **PR draft/chưa hoàn tất** — theo dõi để hỗ trợ, không tính là backlog review ngay.

Không đặt ưu tiên chỉ bằng thời gian tạo PR. Một tài liệu lớn có thể mở lâu nhưng không chặn release, trong khi một hotfix tạo gần đây cần kiểm tra trước.

## 6. Quản lý reviewer, thảo luận, tasks và trạng thái Draft

### 6.1. Điều phối reviewer

Khi PR chưa có reviewer hoặc người review đã chuyển nhóm:

- Kiểm tra **Reviewers** trên PR và trách nhiệm thật sự của từng người.
- Thêm hoặc thay reviewer bằng người có kiến thức phù hợp, đủ quyền xem repo.
- Nếu repo dùng default reviewers hoặc code owners, đối chiếu người được tự động gợi ý với người phụ trách hiện tại.
- Khi cần hỗ trợ, sử dụng comment và mention đúng người; tránh ping cả nhóm nhiều lần.

Theo hướng dẫn Atlassian, reviewer được thêm có thể nhận email khi PR tạo/cập nhật, có comment, approval hoặc merge; người dùng có thể thay đổi chế độ theo dõi thông báo. **Thông báo không thay thế trạng thái review**; phải xem PR để biết reviewer đã approve/request changes hay còn task.

### 6.2. Góp ý, tạo task và kết thúc review

Reviewer có thể comment ở cấp PR, file hoặc dòng mã, và tạo task cần giải quyết. Với giao diện review hiện hành, có thể gom nhiều comment/task trong một lượt **Start review → Finish Review** để hạn chế gửi nhiều email liên tục.

Khi triage:

1. Mở **Overview → Activity**, xem các thảo luận mới và task liên quan.
2. Dùng bộ lọc của **Activity feed** như **All activity, My comments, All comments, Tasks, Commits, Statuses** nếu cần.
3. Ở **Files changed**, xem comment chưa giải quyết và file có thay đổi sau lần review cuối.
4. Giao nhiệm vụ rõ ràng cho author; sau khi sửa, kiểm tra commit mới và phản hồi reviewer.
5. Không đánh dấu task đã giải quyết chỉ để cho PR vượt qua merge checks; reviewer cần xác nhận nội dung thực.

**Phân biệt hai loại lọc:** Bộ lọc trong **Activity feed** hoặc nút **Filter files/Search changes** trên tab Files changed chỉ lọc **nội dung bên trong một PR**, không lọc danh sách PR của repository.

### 6.3. Xử lý PR nháp (Draft)

PR draft dành cho công việc còn đang thử nghiệm hoặc cần trao đổi sớm nhưng chưa sẵn sàng để merge.

1. Tại **Pull requests**, chọn **Status filter → Draft** để hiển thị những draft PR vốn có thể bị ẩn.
2. Mở PR draft, kiểm tra mục tiêu và những vấn đề còn dở.
3. Khi author hoàn thành kiểm tra ban đầu, chọn **Mark as ready** để chuyển sang trạng thái sẵn sàng review. Reviewers được thêm sẽ nhận thông báo theo thiết lập.
4. Nếu PR đang Open thông thường cần quay lại sửa tiếp, trong menu thao tác PR (`…`) chọn **Mark as draft** nếu chức năng có sẵn.
5. Xác minh lại trạng thái và thứ tự trên danh sách PR sau chuyển đổi.

Theo Atlassian, reviewer vẫn có thể comment/approve draft, và các trạng thái review có thể được giữ khi đánh dấu Ready. Nhưng **draft không đủ điều kiện merge** cho tới khi chuyển sang Ready. Đừng dùng một bộ lọc chỉ Open để kết luận đội không còn việc chuẩn bị.

Nguồn: [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/).

## 7. Quản lý PR đã sẵn sàng merge và PR không tiếp tục

### 7.1. Một PR hiện Open nhưng không có nghĩa merge được

Trước khi cho phép merge, kiểm tra:

- **Review approvals:** đáp ứng quy định về số lượng/người review.
- **Unresolved tasks:** các nhiệm vụ phải giải quyết trước merge.
- **Build statuses:** Pipelines hoặc hệ thống CI ngoài có kết quả hợp lệ trên commit hiện tại.
- **Branch restrictions/merge checks:** chính sách cấp repo/project có cho phép người thực hiện merge không.
- **Conflicts/branch behind:** source có cần cập nhật từ destination hoặc giải quyết conflict không.
- **Draft:** đã Ready for review nếu trước đó là draft.

Một số merge checks trong Bitbucket Cloud có thể ở chế độ **khuyến nghị** hoặc **bắt buộc**, tùy tính năng/gói dịch vụ. Vì thế không suy rằng có cảnh báo đồng nghĩa nút Merge luôn bị khóa. Nhóm cần ghi rõ tiêu chuẩn release và chính sách enforcement của mình.

### 7.2. Khi PR cũ không còn cần thiết

Không nên để các PR đã thay thế nằm Open mãi. Nhưng hành động **Decline** có ý nghĩa quy trình và cần lý do rõ ràng:

1. Kiểm tra PR đã được thay bằng PR nào, công việc có bị hủy hay branch vẫn đang được phát triển.
2. Comment giải thích ngắn gọn, dẫn link PR mới hoặc issue liên quan (nếu được phép).
3. Nếu có quyền và trách nhiệm, chọn hành động **Decline** theo giao diện.
4. Xác minh PR chuyển sang trạng thái Declined; ghi nhận trong bảng công việc.
5. Không tự xóa source branch trước khi chắc chắn không ai còn sử dụng hoặc cần dữ liệu.

**Declined không phải Merged.** Lịch sử PR vẫn hữu ích để hiểu vì sao một thay đổi không được đưa vào code. Không dùng Decline như cách tránh giải quyết vấn đề chất lượng đang chặn một PR cần thiết.

### 7.3. Khi PR đã Merged

Sau merge, kiểm tra:

- PR hiển thị **Merged**, đúng destination branch và thời điểm.
- Thay đổi đã xuất hiện trong nhánh đích; với **Squash**, commit SHA có thể khác commit trên source branch.
- Source branch có bị xóa theo cấu hình và còn được dùng bởi ai không.
- Build/release có liên kết PR, commit và tag phù hợp.
- Nếu PR dùng cho hotfix, bản sửa có cần **backport/forward-port** sang nhánh phát triển hoặc nhánh bảo trì khác không.

Chỉ số số lượng Merged giúp biết PR đã được xử lý, **không tự chứng minh đã deploy production**. Cần đối chiếu pipeline, artifact và release record nếu hỏi về phát hành.

## 8. Tìm kiếm và lọc nâng cao bằng Bitbucket Cloud REST API

Với nhiều repository hoặc cần báo cáo lặp lại, giao diện có thể không cung cấp mọi tổ hợp lọc. Bitbucket Cloud REST API **v2.0** cho phép liệt kê PR và lọc/sắp xếp ở mức repository bằng tham số `state`, `q` và `sort`.

> **Khi nào dùng API?** Khi cần danh sách PR theo state, author, reviewer, nhánh đích, thời gian cập nhật hoặc tổng hợp dashboard được xác minh bằng dữ liệu. Không dùng Bitbucket Data Center REST API `/rest/api/latest/...` cho Cloud: hai sản phẩm có endpoint khác nhau.

### 8.1. Endpoint và xác thực

Endpoint danh sách PR:

~~~text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests
~~~

Ví dụ dùng repository giả định:

~~~text
https://api.bitbucket.org/2.0/repositories/engineering-demo/checkout-api/pullrequests
~~~

Yêu cầu phải có quyền xem repository và scope **`read:pullrequest:bitbucket`** khi sử dụng API token tương ứng. Hãy dùng cơ chế lưu token bí mật hoặc hệ thống xác thực được tổ chức cho phép. **Không dán token vào URL, tài liệu công khai hoặc log CI.**

### 8.2. Liệt kê PR Open, Merged và Declined

Theo tài liệu API chính thức, endpoint **mặc định trả PR Open**. Muốn truy vấn một hoặc nhiều trạng thái, dùng tham số `state`; lặp lại `state` để lấy nhiều trạng thái:

~~~bash
# Token đã được cấp sẵn trong biến môi trường BB_API_TOKEN
# Ví dụ chỉ đọc; KHÔNG in giá trị token ra màn hình.
curl --silent --show-error --fail \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json" \
  --get "https://api.bitbucket.org/2.0/repositories/engineering-demo/checkout-api/pullrequests" \
  --data-urlencode "state=OPEN" \
  --data-urlencode "state=MERGED" \
  --data-urlencode "state=DECLINED"
~~~

Ví dụ trên giả định `BB_API_TOKEN` là một **Bearer token thực sự được API chấp nhận** theo phương thức cấp phát đã chọn. Với **Atlassian API token dùng HTTP Basic** hoặc credential khác, phải thay cơ chế `Authorization` theo hướng dẫn chính thức của loại token đó; không phải mọi chuỗi token đều có thể gắn sau từ `Bearer`. Không sử dụng `curl -v` nếu log có thể chứa thông tin xác thực.

Trạng thái trong API được viết chữ hoa, chẳng hạn `OPEN`, `MERGED`, `DECLINED`. Trường **draft** là thuộc tính riêng của PR; đừng tùy tiện gửi `state=DRAFT` nếu endpoint không định nghĩa `DRAFT` là giá trị state. Với draft, cần xử lý trường draft của kết quả hoặc bộ lọc giao diện.

### 8.3. Lọc có cấu trúc bằng `q=`

Ví dụ truy vấn các PR Open hướng vào `main`:

~~~text
state = "OPEN" AND destination.branch.name = "main"
~~~

Trong Bash, thay vì tự nối URL rồi dễ sai encoding, để `curl` mã hóa:

~~~bash
curl --silent --show-error --fail \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json" \
  --get "https://api.bitbucket.org/2.0/repositories/engineering-demo/checkout-api/pullrequests" \
  --data-urlencode 'q=state = "OPEN" AND destination.branch.name = "main"' \
  --data-urlencode 'sort=-updated_on'
~~~

Trong hệ thống API của Bitbucket, ký hiệu `-` trước `updated_on` nghĩa là **sắp xếp giảm dần**: PR có hoạt động gần đây được đưa lên trước. Khi muốn tìm PR cũ ít được cập nhật, có thể thử `sort=updated_on` theo thứ tự tăng dần.

Ví dụ thêm một số điều kiện được xây dựng từ cấu trúc PR:

~~~text
# PR đang mở hướng vào develop
state = "OPEN" AND destination.branch.name = "develop"

# PR có tiêu đề chứa chuỗi "timeout"
state = "OPEN" AND title ~ "timeout"

# PR mở từ một source branch cụ thể
state = "OPEN" AND source.branch.name = "feature/APP-317-search"

# PR được tạo bởi một danh tính Atlassian cụ thể (UUID minh họa)
state = "OPEN" AND author.uuid = "{00000000-0000-4000-8000-000000000001}"
~~~

Các giá trị tên nhánh và UUID là minh họa; chỉ dùng UUID thật của tài khoản được phép tra cứu. API cho phép lọc các trường trong PR object nhưng **không phải mọi biểu thức đều được endpoint chấp nhận như nhau**; khi gặp lỗi truy vấn, đọc thông báo API và giảm từng điều kiện để xác định phần không được hỗ trợ.

**Lưu ý dữ liệu cá nhân:** Atlassian đã loại bỏ hoặc hạn chế nhiều kiểu truy vấn dựa trên username cũ. Nên dùng **UUID** khi cần lọc author chính xác, thay vì dựa vào nickname/username vốn có thể thay đổi hoặc không còn dùng cho một số truy vấn.

Nguồn: [Atlassian — REST API filtering and sorting](https://developer.atlassian.com/cloud/bitbucket/rest/intro/), [Atlassian — Pullrequests REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/).

### 8.4. Lọc theo reviewer: kiểm chứng thay vì suy từ email

Trường `reviewers` trong đối tượng PR là một tập người được mời review. Một số truy vấn có thể dùng tiêu chí reviewer qua cấu trúc đối tượng; tài liệu chung của Atlassian có ví dụ reviewer theo nickname cũ, nhưng cũng cảnh báo username filtering đã deprecated do thay đổi quyền riêng tư.

Khi xây dashboard mới:

1. Đọc response mẫu từ một PR mà bạn biết reviewer thực sự.
2. Đối chiếu cách nhận diện user hiện được API hỗ trợ (ưu tiên UUID).
3. Thử truy vấn reviewer ở repo lab, so với danh sách **Your work → Pull requests to review**.
4. Nếu không có filter ổn định theo reviewer, truy vấn danh sách PR thuộc quyền truy cập và **lọc các phần tử reviewers đã trả về** trong chương trình nội bộ theo UUID.
5. Không gửi danh sách email/UUID của nhân viên lên dịch vụ phân tích chưa được cấp phép.

### 8.5. Phân trang và giới hạn số lượng

API trả kết quả ở dạng **paginated** với `values` và các trường liên quan như `next`. Ví dụ cấu trúc rút gọn:

~~~json
{
  "values": [
    {
      "id": 42,
      "title": "fix: prevent duplicate payment",
      "state": "OPEN",
      "draft": false,
      "updated_on": "2026-12-01T08:30:00+00:00"
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/example/repo/pullrequests?page=2"
}
~~~

JSON chỉ là **minh họa** về cấu trúc, không phải phản hồi thật từ server. Nếu response có `next`, cần tiếp tục theo link đã trả về **trong cùng domain/endpoint được tin cậy** cho đến khi hết trang. Không suy rằng chỉ có số PR hiện trên trang đầu là toàn bộ backlog. Đối với dashboard lớn, cân nhắc `pagelen` và `fields` để giảm payload, đồng thời xử lý rate limit/error bằng quy trình retry phù hợp.

### 8.6. Truy vấn PR của một người trong workspace

Bitbucket Cloud còn có endpoint **List workspace pull requests for a user**:

~~~text
GET /2.0/workspaces/{workspace}/pullrequests/{selected_user}
~~~

Theo tài liệu API, endpoint này trả về **PR do user được chọn tạo** trong workspace, mặc định các PR Open; có thể chỉ định state và hỗ trợ lọc/sắp xếp. Nó **không phải** endpoint tổng hợp mọi PR của tất cả tác giả trong mọi repository của workspace. Với dashboard toàn workspace, nên thiết kế truy xuất theo danh sách repository có quyền và tổng hợp dữ liệu đúng scope.

Nguồn: [Atlassian — Workspace REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/).

## 9. Từ danh sách PR đến bảng điều phối công việc

Lập bảng thống nhất giúp nhóm không phải ghi nhớ ai đang chờ ai:

| Repo / PR | Loại | Trạng thái | Người cần hành động | Lý do đang chờ | Bước tiếp theo |
| --- | --- | --- | --- | --- | --- |
| `checkout-api/#42` | Hotfix | Open | Reviewer + release lead | Chờ review và test | Review diff, xác minh build, quyết định merge. |
| `checkout-api/#41` | Feature | Open | Author | Hai task chưa hoàn thành | Sửa, push và nhờ review lại. |
| `checkout-api/#43` | Docs | Draft | Author | Tài liệu chưa xong | Hoàn thiện, Mark as ready. |
| `checkout-api/#39` | Chore | Merged | Release lead | Chờ xác nhận phát hành | Kiểm tra commit/tag/deploy, không review lại. |

Đây là **bảng ví dụ**, không phải dữ liệu thật. Mỗi dòng nên liên kết tới PR cụ thể và có người chịu trách nhiệm rõ ràng.

### 9.1. Phiên triage 10–15 phút mỗi ngày

Một quy trình ngắn dành cho nhóm:

1. Lấy danh sách PR Open và Draft của các repository quan trọng.
2. Đánh dấu hotfix, PR chặn release và các PR sắp quá SLA review.
3. Với mỗi PR, xác nhận **người cần hành động tiếp theo**: author, reviewer, CI owner hay người merge.
4. Kiểm tra PR có build lỗi, task chưa xử lý, conflict hoặc destination sai.
5. Ghi quyết định: review hôm nay, author sửa, chờ điều kiện, chuyển Draft, Decline có lý do hoặc merge theo chính sách.
6. Đối chiếu ngày hôm sau xem các PR đã chuyển trạng thái; không để danh sách theo dõi trở thành sổ ghi chú không cập nhật.

### 9.2. Chỉ số nên theo dõi

| Chỉ số | Cách hiểu | Cạm bẫy |
| --- | --- | --- |
| **Open PR count** | Số PR đang mở, phân theo repo/nhánh/độ ưu tiên. | Không nên gộp Draft và Ready mà không phân biệt. |
| **PR age** | Thời gian từ tạo tới hiện tại/đóng, tùy mục tiêu. | PR Draft lâu có thể hợp lệ; không đánh giá người bằng age đơn lẻ. |
| **Time to first review** | Thời gian từ lúc PR sẵn sàng đến phản hồi review đầu tiên. | Nếu tính từ Draft, số liệu có thể không phản ánh tải reviewer. |
| **Time to merge** | Thời gian từ Ready/created tới merge theo quy ước đội. | PR Declined và PR Merged cần phân nhóm. |
| **Build failure backlog** | Số PR còn build lỗi chặn merge. | Build có thể lỗi do hạ tầng, không chỉ do tác giả. |
| **Unresolved tasks** | Số PR còn yêu cầu sửa; kết hợp mức ưu tiên. | Task có thể chờ quyết định kỹ thuật, không đồng nghĩa người viết bỏ quên. |
| **Review workload** | PR cần từng reviewer xử lý và trạng thái review. | Reviewer có thể đang ngoài giờ làm, nghỉ phép hoặc thiếu quyền. |

Nên phân tích xu hướng theo **nhóm và loại công việc**, tránh sử dụng thời gian review thô làm thước đo chất lượng cá nhân. Những PR phức tạp, nhạy cảm về bảo mật hoặc thay đổi kiến trúc cần thêm thời gian thẩm định.

## 10. Quyền truy cập và bảo mật khi tìm kiếm, báo cáo

Khi xây danh sách PR cho nhóm, chỉ thu thập dữ liệu mà danh tính đang dùng **được phép truy cập**.

- **Read access** thường cho phép xem PR của repository private; quyền comment/approve có thể phụ thuộc chức năng và chính sách.
- **Write permission** trên repository không mặc nhiên cho quyền merge mọi nhánh: **branch restrictions và merge checks** có thể giới hạn.
- Token API cần phạm vi phù hợp, ví dụ **`read:pullrequest:bitbucket`** cho danh sách PR. **Không cấp quyền ghi** chỉ để xây báo cáo read-only.
- Nếu cần hiển thị tác giả, reviewer và thống kê, bảo vệ thông tin tài khoản theo chính sách nội bộ, dùng UUID hoặc tên hiển thị ở mức cần thiết.
- Không xuất **mô tả PR chứa dữ liệu nhạy cảm**, comment, diff hoặc API token ra sheet công khai hoặc hệ thống bên ngoài chưa được phê duyệt.
- Với CI job/runner tự động tổng hợp PR, dùng credential chuyên dụng và secret store; không dùng token cá nhân gắn vào script có thể commit lên Git.
- Webhook có thể cập nhật dashboard khi có sự kiện PR, nhưng phải kiểm tra danh tính gửi, payload, retry, trùng lặp sự kiện và cơ chế đối chiếu với dữ liệu Bitbucket.

## 11. Xử lý sự cố khi tìm hoặc lọc PR

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không thấy PR mà đồng nghiệp gửi | Đang mở sai repo, chọn sai status, Draft bị ẩn, hoặc thiếu quyền xem. | Mở link đầy đủ, kiểm tra workspace/repo/ID, Status filter và tài khoản. |
| Ô Search Bitbucket không tìm ra tiêu đề PR | Ô tìm kiếm toàn cục tập trung vào code/repository/file, không phải danh sách PR. | Trở lại Pull requests của repo hoặc dùng API. |
| Draft không hiện trong danh sách | Mặc định danh sách có thể ẩn Draft. | **Status filter → Draft**. |
| PR mới cập nhật nhưng vẫn chưa merge được | Còn task, approval, build lỗi, conflict hoặc branch restriction. | Mở PR, xem Overview, Reviewers, Tasks, Pipelines, checks. |
| PR hiện Open nhưng team nói đã đóng | Có PR khác đã merge, hoặc danh sách chưa cập nhật/bộ lọc khác. | Đối chiếu URL PR, trạng thái hiện tại và Activity. |
| Author nhìn thấy PR nhưng reviewer không nhìn thấy | Reviewer chưa được mời hoặc không có quyền repo, PR đang Draft. | Kiểm tra quyền repo, reviewer list, trạng thái Draft/Ready. |
| API chỉ trả PR Open | Endpoint mặc định chỉ trả Open. | Gửi state thích hợp; lặp state khi cần nhiều trạng thái. |
| API báo 401 | Thiếu/sai credential hoặc token chưa hợp lệ. | Kiểm tra kiểu xác thực, không in token; dùng credential phù hợp. |
| API báo 403/404 | Thiếu quyền, scope hoặc đường dẫn workspace/repo sai. | Xác nhận slug/permission/scope; không đoán repo đã bị xóa. |
| API q/filter trả 400 | Cú pháp không hợp lệ, sai trường hoặc giá trị. | Thử truy vấn đơn giản, URL-encode `q`, kiểm tra schema và docs. |
| Số PR từ API ít hơn UI | State, draft, phân trang, repo, quyền hoặc bộ lọc khác nhau. | Đối chiếu query/state, theo `next` hết trang, xác nhận scope. |
| Tên người dùng không lọc được | Username filtering cũ đã deprecated/hạn chế. | Xác minh UUID và schema hoặc lọc reviewer client-side. |
| Dashboard đếm trùng PR | Cùng PR được lấy từ nhiều tập: author, reviewer, workspace. | Dùng khóa tổng hợp `workspace/repo/id` để khử trùng. |
| PR bị xem là “kẹt” dù chỉ Draft | Backlog trộn Draft/Ready và tính thời gian chưa đúng. | Tách trạng thái readiness, xem Activity và thời gian Ready thực. |

### Một ví dụ lỗi khó nhận ra

Một reviewer mở trang Pull requests và không thấy `#43` nên cho rằng không còn tài liệu cần review. Nhưng `#43` là **Draft** và bộ lọc trạng thái chưa bật Draft. Sau khi hiển thị Draft, reviewer chỉ nên kiểm tra tiến độ và hỏi author khi nào sẽ chuyển **Ready for review**; không áp dụng quy tắc “PR quá hạn review” như với PR đã sẵn sàng.

## 12. Bài thực hành — Dọn backlog PR của nhóm

**Bối cảnh:** Workspace thực hành `training-team` có repository private `commerce-api`. Người hướng dẫn chuẩn bị một số PR an toàn: một feature đang chờ review, một hotfix ưu tiên cao, một draft, một PR đã merge và một PR declined. Người học chỉ được thay đổi dữ liệu trong repo lab và theo quyền được cấp.

### Phần A — Tìm và lọc bằng giao diện

1. Mở repository và danh sách **Pull requests**.
2. Lần lượt xem các trạng thái **Open, Draft, Merged, Declined**, ghi số lượng mỗi nhóm tại thời điểm thực hành.
3. Tìm PR theo mã issue, tiêu đề và ID do người hướng dẫn đưa; xác nhận repo và source/destination.
4. Mở **Your work → Pull requests to review** để tìm các PR giao cho tài khoản của bạn; so với danh sách trong repository.
5. Với một PR, mở **Overview/Activity**, dùng các filter hoạt động; mở **Files changed**, dùng Filter files để tìm file thay đổi. Ghi vì sao hai bộ lọc này **không phải** bộ lọc danh sách PR.

### Phần B — Triage và quyết định hành động

1. Với PR hotfix, ghi review status, build, merge checks, conflict và người có quyền merge.
2. Với feature PR, xác định người cần hành động tiếp theo và lý do.
3. Với draft, ghi lý do chưa Ready; tác giả có thể chuyển Ready khi bài lab cho phép.
4. Với PR Merged, xác nhận commit/nhánh đích; với Declined, ghi lý do đóng.
5. Lập bảng **repo/PR, status, readiness, priority, owner, blocker, next action**.

### Phần C — Đối chiếu API ở chế độ chỉ đọc

Nếu được cấp API credential read-only:

1. Gọi endpoint `GET /repositories/{workspace}/{repo_slug}/pullrequests` với `state=OPEN`.
2. Thử lọc `q=state = "OPEN" AND destination.branch.name = "main"`, sắp xếp `sort=-updated_on`.
3. Gọi lại để lấy trạng thái `MERGED` và `DECLINED`; theo phân trang cho đến hết `next`.
4. So sánh kết quả với UI ở cùng repository, cùng thời điểm và cùng trạng thái.
5. Xác nhận không ghi token vào báo cáo, code sample hay commit.

Nếu không có quyền API, chỉ hoàn thành phần A/B và ghi phần C **NOT RUN – thiếu credential read-only**; không dùng token của đồng nghiệp.

### Mẫu bảng báo cáo

~~~text
Workspace / Repo: ...
Thời điểm kiểm tra: ...
Tài khoản/role kiểm tra: ...
Bộ lọc UI đã dùng: ...
Open: ... / Draft: ... / Merged: ... / Declined: ...
PR ID / URL: ...
Source → Destination: ...
Author / Reviewers: ...
Draft hay Ready: ...
Review / unresolved tasks: ...
Build / merge checks: ...
Priority / thời hạn dự kiến: ...
Người cần hành động: ...
Hành động tiếp theo và lý do: ...
API query đã thử (không chứa token): ...
Đã đối chiếu phân trang API: Có / Chưa / NOT RUN
Vướng mắc cần người quản trị hỗ trợ: ...
~~~

### Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Phạm vi** | Mở đúng repository, không nhầm PR ID của repo khác. |
| **Lọc trạng thái** | Phân biệt Open, Merged, Declined và hiển thị đúng Draft. |
| **Tìm kiếm** | Tra được PR qua URL, title/issue/branch hoặc bộ lọc hợp lệ; không nhầm code search. |
| **Triage** | Xác định được blocker và người cần hành động đối với PR đang mở. |
| **Review** | Biết xem Activity, Files changed, tasks, review status và build. |
| **API** | Hiểu GET danh sách, state, q, sort, phân trang và scope read-only. |
| **Bảo mật** | Không phát tán token, secret, comment/diff riêng tư hoặc vượt quyền merge. |
| **Báo cáo** | Có kết quả quan sát, bằng chứng và đề xuất hành động; không biến dữ liệu giả định thành dữ liệu thật. |

## 13. Ghi nhớ

- Bắt đầu ở **đúng repository → Pull requests**; dùng **Your work → Pull requests to review** để ưu tiên những PR bạn được giao review.
- **Open/Merged/Declined** là các trạng thái vòng đời; **Draft** là tình trạng chưa sẵn sàng và có thể bị ẩn theo mặc định, cần chọn **Status → Draft**.
- **Search Bitbucket** cho code/repository/file không thay thế việc tìm/lọc PR. Các bộ lọc **Activity/Files changed** cũng chỉ áp dụng **bên trong một PR**.
- Một PR Open vẫn có thể bị chặn vì thiếu reviewer, unresolved tasks, build lỗi, branch restrictions hoặc merge checks. **Không merge chỉ vì PR đã xuất hiện trong danh sách.**
- REST API Cloud hỗ trợ **state, q, sort, phân trang**; mặc định list endpoint trả PR Open. Cần kiểm tra draft riêng và xử lý phân trang trước khi tính tổng số.
- Quản lý PR hiệu quả là **giao việc tiếp theo rõ ràng, đo đúng trạng thái và không làm yếu kiểm soát code review**, chứ không chỉ cố giảm số lượng PR Open.

## Tài liệu tham khảo chính thức

- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/)
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Atlassian — Search in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/search-in-bitbucket-cloud/)
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Atlassian — REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Atlassian — REST API: Filter and sort objects](https://developer.atlassian.com/cloud/bitbucket/rest/intro/)
- [Atlassian — REST API: Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
