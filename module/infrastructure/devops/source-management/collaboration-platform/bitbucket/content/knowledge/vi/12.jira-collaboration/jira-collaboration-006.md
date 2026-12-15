# Thiết lập chuyển trạng thái Jira khi hợp nhất pull request

Trong nhóm phát triển dùng **Bitbucket Cloud** và **Jira**, một yêu cầu thường đi qua các bước: tiếp nhận → đang phát triển → đang rà soát → đã tích hợp → đã triển khai. Ví dụ, issue `PAY-142` yêu cầu sửa lỗi phân quyền hoàn tiền, còn pull request (PR) chứa phần mã đã sửa. Khi PR được merge vào nhánh đích, nhóm muốn Jira ghi nhận tiến độ mà không buộc lập trình viên nhớ cập nhật thủ công sau mỗi lần hợp nhất. Có thể làm điều đó bằng **chuyển trạng thái trực tiếp trong hộp thoại merge của Bitbucket**, **Jira Automation**, hoặc **workflow triggers** tùy môi trường.

Bài học thuộc chương **Jira và cộng tác** của mô-đun **`COLLABORATION_BITBUCKET`**. Đây là một mắt xích giữa workspace, Git repository, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và chính sách phát hành: một PR đã merge là **sự kiện phát triển**, trong khi trạng thái Jira là **quyết định quản lý công việc** dựa trên workflow và quyền hiện hành.

> **Phạm vi:** Bài tập trung vào **Bitbucket Cloud kết nối Jira Cloud**; đồng thời giải thích khác biệt khi Jira là **Jira Data Center**. Giao diện Jira hiện đại có thể gọi issue là *work item* và project là *space*. Tên bước, quyền, tính năng automation, workflow và cách xử lý sự kiện phụ thuộc phiên bản/gói/cấu hình. Không nên giả định “Merge PR = công việc đã triển khai production”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **merge Git**, **chuyển trạng thái issue Jira**, **approval** và **deployment**.
2. Đảm bảo Jira nhận diện PR qua issue key trong branch, commit hoặc tiêu đề PR.
3. Chọn một trong ba cơ chế: **thao tác trong Bitbucket Merge dialog**, **Jira Cloud Automation** hoặc **workflow trigger**.
4. Thiết kế chuyển trạng thái phù hợp từ `In Review` sang `Ready for QA` hoặc `Done` theo quy trình nghiệp vụ.
5. Kiểm tra điều kiện workflow, quyền người thao tác/rule actor, validator, màn hình bắt buộc và các giới hạn tự động hóa.
6. Xác minh tính năng bằng PR thử nghiệm, audit log, development panel và trường hợp lỗi.
7. Ngăn chuyển nhầm issue khi một PR chứa nhiều khóa Jira, nhánh đích không phù hợp hoặc có nhiều PR liên quan.

## 2. Các khái niệm phải tách riêng

| Khái niệm | Khi nào xảy ra? | Điều gì **không** được tự suy ra? |
| --- | --- | --- |
| **PR được approve** | Reviewer chấp thuận những thay đổi được xem xét. | Chưa chắc PR đã merge; có thể còn check CI hoặc task chưa đạt. |
| **PR được merge** | Thay đổi được tích hợp vào **branch đích** trong repository. | Không đồng nghĩa artifact đã deploy hoặc người dùng đã thấy tính năng. |
| **Jira issue chuyển trạng thái** | Jira thực thi một **workflow transition** hợp lệ. | Không tự xác minh chất lượng mã hoặc trạng thái production. |
| **Build/test thành công** | CI chạy và đạt điều kiện cụ thể cho một revision. | Không thay thế approval, quyền merge hay triển khai thành công. |
| **Deployment thành công** | Hệ thống triển khai ghi nhận artifact được đưa vào môi trường. | Không mặc định khẳng định tất cả tiêu chí nghiệp vụ đã đạt. |

Ví dụ: PR `PAY-142` merge vào `main` lúc 10:00, nhưng pipeline triển khai production chạy sau đó. Chính sách tốt có thể chuyển Jira từ `In Review` sang **`Ready for QA`** hoặc **`Ready for Deployment`** ngay khi merge, và chỉ chuyển sang **`Done`** sau kiểm thử hoặc triển khai thành công. Nếu công việc thực sự được coi hoàn tất tại lúc merge, nhóm mới nên chọn `Done`.

### 2.1. Vẽ workflow trước khi tạo automation

~~~mermaid
flowchart LR
    A["To Do"] --> B["In Progress"]
    B --> C["In Review"]
    C -->|"PR merged"| D["Ready for QA"]
    D -->|"QA accepted"| E["Done"]
    C -->|"PR declined / needs changes"| B
~~~

Đây là **workflow minh họa**, không phải các trạng thái Jira có sẵn trong mọi dự án. Jira chỉ cho phép chuyển trạng thái qua các **transition** được định nghĩa trong workflow hiện hành, tùy điều kiện, validator và quyền. Nếu dự án không có `In Review → Ready for QA`, việc cấu hình một rule muốn nhảy thẳng tới `Ready for QA` có thể thất bại.

## 3. Chuẩn bị dữ liệu phát triển và quyền truy cập

### 3.1. Kiểm tra liên kết Bitbucket – Jira

Trước khi thiết lập chuyển trạng thái:

1. Xác định **Bitbucket workspace** đang sở hữu repository và **Jira site/instance** có issue cần cập nhật.
2. Với **Jira Cloud**, xác minh workspace đã kết nối Jira qua **Workspace settings → Jira** (hoặc đường dẫn tương đương), và repository xuất hiện trong khu vực kết nối/DVCS.
3. Với **Jira Data Center**, xác minh **DVCS connector** đã liên kết Bitbucket Cloud workspace bằng cơ chế xác thực được Jira DC hỗ trợ.
4. Mở một Jira issue test và phần **Development**; kiểm tra branch/commit/PR liên quan có được nhận diện.
5. Thống nhất người quản trị Jira workflow, người tạo automation và người chịu trách nhiệm thay đổi quy tắc.

Nếu Jira chưa nhận được thông tin PR, trigger dựa trên **PR merged** có thể không biết issue nào cần chuyển. Đừng tạo rule rồi bù lỗi bằng việc cấp toàn quyền workspace cho bot.

### 3.2. Gắn issue key đúng ngay từ đầu

Jira liên kết hoạt động phát triển với issue khi key xuất hiện trong các vị trí được hỗ trợ:

~~~text
Jira issue:      PAY-142
Branch:          feature/PAY-142-refund-authorization
Commit message:  PAY-142 Validate refund ownership
PR title:        PAY-142 Check authorization before refund
Destination:     main
~~~

Khi mở PR, **đưa issue key vào tiêu đề hoặc commit/branch ngay từ đầu**. Không chỉ thêm `PAY-142` trong mô tả hoặc comment: việc phát hiện và liên kết ở một số luồng Bitbucket có thể không kích hoạt chỉ vì mô tả chứa key. Nếu sửa tiêu đề để bổ sung key **sau khi PR đã tạo**, cũng không nên giả định sự kiện liên kết được xử lý lại. Cần kiểm tra Development panel thực tế trước khi dùng PR để test transition.

Tài liệu Atlassian: [Jira issue keys do not show on Pull Request Jira tab](https://support.atlassian.com/bitbucket-cloud/kb/jira-issue-keys-do-not-show-on-pull-request-jira-tab/).

### 3.3. Quyền và điều kiện workflow

| Người/hệ thống | Cần kiểm tra |
| --- | --- |
| **Tác giả PR** | Quyền Git cần thiết để tạo/push source branch và mở PR. |
| **Người merge** | Quyền merge vào destination branch và tuân thủ branch restrictions/merge checks. |
| **Người chuyển trạng thái từ Bitbucket** | Quyền trên Jira issue, workflow transition hợp lệ và kết nối hai sản phẩm. |
| **Jira automation rule actor** | Quyền **Browse** issue, quyền **Transition**, cùng điều kiện/validator workflow cho action đó. |
| **Jira admin** | Quyền tạo/sửa workflow hoặc automation ở phạm vi cần thiết. |
| **Người xem kết quả** | Quyền xem issue và Development panel theo Jira; link repo private vẫn tuân thủ quyền Bitbucket. |

Một rule được tạo bởi admin **không có nghĩa** actor thực thi sẽ có mọi quyền. Jira có thể từ chối transition nếu actor không có quyền, bị workflow condition chặn, hoặc transition yêu cầu dữ liệu bổ sung.

## 4. Ba phương án chuyển trạng thái: chọn theo nhu cầu

| Phương án | Điều khiển lúc nào? | Phù hợp khi | Hạn chế chính |
| --- | --- | --- | --- |
| **A. Chọn transition trong Bitbucket Merge dialog** | Người merge chọn Jira work item và transition **ngay khi merge**. | Nhóm muốn quyết định thủ công, có ngữ cảnh và biết trạng thái thích hợp. | Chỉ thao tác trên issue đã liên kết; không có mọi transition nếu yêu cầu trường nhập qua màn hình. |
| **B. Jira Cloud Automation: Pull request merged** | Rule chạy **sau sự kiện PR merged** được tích hợp gửi tới Jira. | Muốn đồng bộ nhất quán, có điều kiện và audit log, ít thao tác thủ công. | Phải cấu hình đúng trigger, workflow, actor, điều kiện và phạm vi dự án. |
| **C. Workflow trigger trên Jira** | Sự kiện PR merged được gắn với **một transition trong workflow**. | Muốn quy tắc gắn với quy trình trạng thái; đặc biệt hữu ích cho company-managed Jira Cloud hoặc Jira Software Data Center. | Phải có transition phù hợp, kết nối development tool; hạn chế hơn so với rule automation nhiều nhánh. |

Có thể tồn tại đồng thời nhiều cơ chế, nhưng **không nên kích hoạt tất cả cho cùng một thay đổi trạng thái** nếu chưa thiết kế tránh trùng lặp. Ví dụ Bitbucket Merge dialog chuyển issue sang `Ready for QA` còn Jira Automation muốn chuyển `In Review → Done`: rule có thể lỗi vì trạng thái hiện tại đã đổi, hoặc bỏ qua quy trình QA.

## 5. Phương án A — Chuyển trạng thái trong lúc merge PR ở Bitbucket Cloud

Theo tài liệu Bitbucket Cloud, khi Jira site gắn với Bitbucket workspace và PR có liên hệ với một Jira work item, **hộp thoại merge có thể cho phép chọn work item và workflow transition**. Đây là thao tác **có chủ đích** ở thời điểm merge, không phải điều kiện auto-transition áp dụng cho mọi PR.

### 5.1. Các bước thực hiện

1. Mở repository Bitbucket Cloud, chọn PR đang chờ merge, ví dụ `PAY-142 Check authorization before refund`.
2. Xem cột **Jira work items** ở bên phải và xác nhận đúng issue `PAY-142`. Nếu không thấy, kiểm tra liên kết Jira và issue key trước.
3. Kiểm tra **Files changed**, review task, reviewer approval, merge checks và build trên commit cần tích hợp.
4. Khi đã đủ quyền và điều kiện, chọn **Merge** để mở hộp thoại hợp nhất.
5. Trong hộp thoại, xem **danh sách Jira work items được liên kết** và đánh dấu những issue muốn thay đổi.
6. Chọn **workflow transition** hợp lệ của mỗi issue, ví dụ `Ready for QA` nếu đây là **tên transition** được Jira cung cấp.
7. Đọc lại source/destination và các lựa chọn merge, rồi xác nhận **Merge**.
8. Mở Jira issue và History/Activity để kiểm tra trạng thái đã cập nhật đúng; lưu liên kết tới PR và commit merge.

**Lưu ý quan trọng của Atlassian:** Dropdown trong màn hình merge liệt kê **workflow transitions**, không phải tùy ý mọi trạng thái Jira. Những transition **cần màn hình nhập trường** sẽ không khả dụng trong luồng này, bất kể trường đó được định nghĩa mandatory hay optional. Nếu không thấy transition mong muốn, cần kiểm tra workflow hoặc chuyển trạng thái tại Jira theo quy trình phù hợp; không ép hệ thống bằng quyền admin hay bỏ validator.

Nguồn: [Transition Jira work items during a pull request merge](https://support.atlassian.com/bitbucket-cloud/docs/transition-jira-issues-during-a-pull-request-merge/).

### 5.2. Khi PR liên kết nhiều issue

Một PR có thể liên quan `PAY-142`, `PAY-155` và `SEC-41`. Không nên mặc định chuyển cả ba sang `Done`. Trước khi merge, người thao tác phải xem mỗi issue có thực sự đáp ứng điều kiện hay không:

- `PAY-142`: code hoàn tất, được chuyển `Ready for QA`.
- `PAY-155`: chỉ sửa một phần, vẫn `In Progress`.
- `SEC-41`: phát hiện lỗ hổng cần xác nhận độc lập; có thể cần giữ `In Review`.

Đây chính là điểm mạnh của thao tác chọn tay: người merge có thể tránh việc một PR vô tình đóng nhiều công việc chưa hoàn thành. Mặt khác, nó phụ thuộc vào việc **người merge thực hiện đúng các bước**; nếu nhóm muốn chính sách đồng nhất, hãy cân nhắc Jira Automation có điều kiện chặt chẽ.

## 6. Phương án B — Jira Cloud Automation khi PR được merge

Jira Cloud Automation cung cấp trigger **Pull request merged** khi Jira đã tích hợp công cụ quản lý mã nguồn tương thích. Có thể kết hợp trigger với **conditions** và action **Transition work item** để cập nhật đúng các issue liên quan.

### 6.1. Thiết kế rule theo điều kiện an toàn

Ví dụ chính sách của nhóm Payments:

~~~text
WHEN:
  Pull request merged (development event from connected Bitbucket Cloud)

IF:
  Work item thuộc project PAY
  AND trạng thái hiện tại = In Review
  AND PR/branch đích thỏa chính sách của nhóm
  AND issue không có nhãn/điều kiện buộc review thủ công

THEN:
  Transition work item qua workflow transition: Ready for QA

AUDIT:
  Ghi nhận PR, issue key, thời gian và kết quả automation
~~~

Đây là **pseudocode chính sách**, không phải file YAML/JSON import được vào Jira. Điều kiện lọc theo **destination branch/repository** chỉ nên cấu hình nếu Jira Automation cung cấp trường/smart value tương ứng trong ngữ cảnh trigger và bạn đã xác nhận dữ liệu đó ở rule audit log. Đừng tự đoán tên thuộc tính trong `{{pullRequest}}`. Nếu không thể kiểm tra an toàn branch đích trong rule, cân nhắc workflow hoặc tích hợp được xác minh khác thay vì tự động đóng tất cả issue.

### 6.2. Các bước trên Jira Cloud

1. Đăng nhập Jira Cloud bằng tài khoản có quyền cấu hình automation cho project/space `PAY`.
2. Mở **Project/Space settings → Automation** (hoặc trang Automation quản trị tương đương ở giao diện đang dùng).
3. Chọn **Create rule / Create automation**.
4. Chọn **Trigger → DevOps → Pull request merged**; xác nhận Jira đã kết nối Bitbucket Cloud workspace tương ứng.
5. Thêm **condition** để giới hạn phạm vi:
   - Issue thuộc project `PAY`;
   - Trạng thái hiện tại đang là `In Review`;
   - Những điều kiện nghiệp vụ khác được rule hỗ trợ và đã kiểm tra.
6. Thêm **Action → Transition work item** và chọn **transition hợp lệ** sang `Ready for QA` theo workflow dự án.
7. Kiểm tra **rule actor**, phạm vi project/global, quyền transition và quyền đọc issue.
8. Đặt tên rõ ràng, ví dụ `PAY - PR merged to Ready for QA`, thêm mô tả về owner và điều kiện.
9. Bật rule sau khi thử trong project test; mở **Audit log** để quan sát sự kiện đã được trigger, điều kiện match và kết quả transition.
10. Ghi lại cách tắt/rollback rule nếu phát hiện chuyển sai.

Nguồn: [Jira Automation triggers](https://support.atlassian.com/cloud-automation/docs/jira-automation-triggers/), [Jira Automation actions](https://support.atlassian.com/cloud-automation/docs/jira-automation-actions/).

### 6.3. Không thể nhảy trạng thái nếu workflow không cho phép

Giả sử workflow chỉ có:

~~~text
To Do → In Progress → In Review → Ready for QA → Done
~~~

Nếu issue đang ở `To Do` và rule cố chuyển thẳng sang `Ready for QA`, có thể không tồn tại transition hợp lệ. Giải pháp không phải luôn thêm một **global transition** từ mọi trạng thái tới `Done`, bởi điều đó có thể bỏ qua các bước xét duyệt.

Hãy:
- Giới hạn điều kiện: chỉ chạy khi issue đang `In Review`.
- Thiết kế transition `In Review → Ready for QA` có điều kiện rõ.
- Kiểm tra transition có màn hình/validator yêu cầu trường hay permission không.
- Xem **Audit log** khi action bị từ chối; thông báo “No transitions to specified status” thường chỉ ra workflow hoặc actor chưa phù hợp.
- Nếu bắt buộc đi qua nhiều bước, cân nhắc **thay đổi workflow đúng chuẩn** hoặc xử lý có giám sát, thay vì “ép Done”.

Nguồn: [Transition a work item with automation](https://support.atlassian.com/cloud-automation/docs/transition-an-issue-with-automation/).

### 6.4. Giữ rule có tính lặp an toàn (idempotent)

Sự kiện tích hợp có thể đến chậm, được retry hoặc được xử lý sau thời điểm một người đã tự chuyển issue. Cần đảm bảo:

- Rule **chỉ tác động lên trạng thái nguồn dự kiến** (ví dụ `In Review`).
- Không ghi đè trạng thái `Reopened`, `Blocked` hay `Ready for Deployment` khi không còn phù hợp.
- Một PR liên kết nhiều issue phải có điều kiện xử lý từng issue và kiểm soát mức độ hoàn thành.
- Nếu có hai PR cho cùng issue, không để việc merge PR thứ nhất tự đánh dấu issue hoàn tất nếu công việc còn trên PR thứ hai.
- Không dùng comment/retry webhook như tín hiệu hoàn tất độc lập khi thiếu xác minh PR thật sự đã merge.

Rule actor cần quyền tối thiểu và audit log được kiểm tra khi có lỗi. Đừng dùng tài khoản admin cá nhân làm actor chung cho tất cả automation chỉ để tránh xử lý permission scheme.

## 7. Phương án C — Workflow trigger tại Jira Cloud

Ngoài Automation, **company-managed Jira Cloud software spaces/projects** hỗ trợ cấu hình trigger trực tiếp trên **workflow transition**, bao gồm sự kiện **Pull request merged** từ công cụ phát triển đã được kết nối.

### 7.1. Chuẩn bị workflow

Ví dụ từ `In Review` sang `Ready for QA`:

1. Xác định issue type và **workflow thực sự** đang áp dụng cho project `PAY`.
2. Xác minh tồn tại transition `In Review → Ready for QA`; tạo/sửa transition nếu được phép và qua quy trình duyệt.
3. Kiểm tra workflow có được **chia sẻ giữa nhiều projects/spaces** không: sửa một workflow chung có thể ảnh hưởng đến các nhóm khác.
4. Xác nhận Bitbucket Cloud đã được kết nối qua Development tools.

### 7.2. Thêm trigger và cập nhật workflow

1. Vào cấu hình quản trị workflow, mở **Workflow editor** cho đúng workflow.
2. Chọn **transition** muốn xảy ra khi PR merged.
3. Trong khu vực properties, chọn thêm **Triggers** và sự kiện **Pull request merged**.
4. Lưu theo giao diện, rồi **Update workflow** để áp dụng.
5. Thử trên issue test đang ở `In Review` và PR có issue key hợp lệ.
6. Xem Activity/History của issue, kết nối Development tools và trạng thái workflow sau khi merge.

Atlassian nêu rõ workflow triggers theo cách này chỉ dành cho **company-managed** trong Jira Cloud; không áp dụng nguyên xi cho mọi team-managed space. Không thêm trigger vào transition toàn cục từ mọi trạng thái nếu chưa đánh giá tác động.

Nguồn: [Configure workflow triggers](https://support.atlassian.com/jira-cloud-administration/docs/configure-workflow-triggers/), [Use workflow triggers for company-managed spaces](https://support.atlassian.com/jira-cloud-administration/docs/use-workflow-triggers-for-company-managed-projects/).

### 7.3. Chọn Automation hay workflow trigger?

- **Workflow trigger** phù hợp khi quan hệ sự kiện → transition là một phần **cố định của workflow**, được quản trị cùng chính sách trạng thái.
- **Jira Automation** phù hợp khi cần **nhiều điều kiện**, hành động đi kèm, ghi log, gửi thông báo hoặc lọc theo thông tin phát triển trong khả năng được hỗ trợ.
- **Bitbucket Merge dialog** phù hợp khi người merge cần **chọn issue và trạng thái từng lần**, đặc biệt PR liên quan nhiều công việc.

Không nên dùng hai cơ chế tự động cho cùng một transition mà thiếu điều kiện chống lặp. Ưu tiên **một chủ sở hữu rõ ràng** của chính sách trạng thái và chứng minh nó hoạt động trên dữ liệu test trước khi triển khai.

## 8. Jira Data Center: workflow trigger khác Jira Automation Cloud

Khi **Bitbucket Cloud** kết nối với **Jira Data Center**, cần đặc biệt phân biệt hai sản phẩm/chức năng của Jira Data Center:

1. **Jira Software Data Center workflow triggers:** tài liệu Atlassian mô tả sự kiện **Pull request merged**, được Jira nhận từ công cụ phát triển tích hợp qua DVCS connector. Quản trị viên có thể gắn trigger này vào **workflow transition** phù hợp.
2. **Jira Data Center Automation:** bộ trigger DevOps như `Pull request merged` của **Jira Cloud Automation** **không có** trong danh sách trigger tương ứng của Automation DC theo tài liệu về khả năng tương thích. Do đó không nên tìm kiếm rule Cloud rồi giả định có cùng tùy chọn tại Data Center.

Đây **không phải mâu thuẫn**: chúng là **hai cơ chế cấu hình khác nhau** trong Jira DC. Trong bài học này, cách ưu tiên ở Jira DC là **workflow trigger** nếu phiên bản Jira Software DC và DVCS connector hỗ trợ.

### 8.1. Quy trình thiết lập Jira DC

1. Xác minh **Jira Software Data Center** phiên bản đang chạy và tình trạng kết nối **Bitbucket Cloud → DVCS accounts**.
2. Trong **Administration → Issues → Workflows**, mở workflow của issue type và project cần cấu hình.
3. Tìm transition mục tiêu, ví dụ `In Review → Ready for QA` hoặc `In Review → Done` theo chính sách.
4. Chọn **Triggers → Add trigger** và sự kiện **Pull request merged** nếu có trong môi trường tích hợp.
5. Lưu/publish workflow theo quy trình quản trị Jira; lưu ý tác động tới các project dùng chung.
6. Tạo PR test có issue key trong commit/branch/title, merge vào kho thử nghiệm và quan sát Jira issue tương ứng.
7. Xem **trigger diagnostics**, DVCS synchronization và lịch sử transition nếu không có thay đổi.
8. Đánh giá trường hợp actor được ánh xạ **anonymous** hoặc thiếu quyền/validator; kiểm tra lại user mapping và workflow conditions.

**Nguồn:** [Jira Data Center — Configuring workflow triggers](https://confluence.atlassian.com/adminjiraserver111/configuring-workflow-triggers-1652462114.html), [Automation Data Center — Compatibility of DevOps templates](https://confluence.atlassian.com/automation101/use-the-jira-automation-template-library-1456179602.html).

### 8.2. Tình huống user mapping và webhook

Khi Bitbucket gửi sự kiện PR, DVCS connector có thể ánh xạ người thực hiện sang tài khoản Jira bằng thông tin user/email được đồng bộ; một số trường hợp thiếu ánh xạ sẽ được xử lý như **anonymous**. Nếu transition có condition/post-function yêu cầu danh tính, nó có thể bị từ chối.

Ngoài ra, kết nối từ Jira DC ra Bitbucket thành công **không chứng minh** webhook inbound và quá trình đồng bộ đều đang hoạt động. Phải kiểm tra:
- OAuth/credential của DVCS account.
- Repository đã được liên kết và đồng bộ.
- DNS, TLS, proxy, firewall cho các chiều kết nối cần thiết.
- Chẩn đoán workflow trigger và lỗi transition.
- Jira issue key có mặt trong nội dung PR mà connector nhận diện.

Đừng mở toàn bộ Jira DC lên Internet hoặc vô hiệu hóa TLS/validator để sửa lỗi trigger; cần phối hợp với nhóm quản trị hạ tầng.

## 9. Thiết kế trạng thái phù hợp vòng đời phát hành

Một vấn đề nghiệp vụ có thể cần nhiều PR: backend, frontend, IaC và test. Merge một PR không đồng nghĩa toàn bộ issue hoàn tất.

| Sự kiện | Trạng thái Jira phù hợp *theo ví dụ* | Lý do |
| --- | --- | --- |
| Tạo branch tính năng | `In Progress` | Công việc bắt đầu có thay đổi mã. |
| Tạo PR backend | `In Review` | Có bản sửa chờ review. |
| PR backend merge vào `main` | `Ready for QA` **nếu toàn bộ phạm vi phát triển đã hoàn tất** | Cần kiểm thử tích hợp hoặc nghiệm thu. |
| Merge PR nhưng frontend còn thiếu | Giữ `In Progress`/`In Review` theo thực trạng | Issue chưa xong dù một repo đã merge. |
| Build/test hoàn thành | Có thể ghi kết quả và chuyển tiếp theo chính sách | Kiểm thử không đồng nghĩa triển khai. |
| Triển khai staging thành công | `Ready for Acceptance` nếu workflow có | Cần QA/UAT hoặc kiểm tra nghiệp vụ. |
| Triển khai và nghiệm thu thành công | `Done` | Điều kiện hoàn thành theo Definition of Done. |
| PR được decline | Quay lại `In Progress` nếu đúng quy trình | Không nên coi decline là đã xử lý xong. |

**Khuyến nghị:** Bắt đầu bằng chuyển `In Review → Ready for QA` khi merge để giảm rủi ro, trừ khi nhóm đã xác định việc merge là điều kiện kết thúc công việc. Nếu cần `Done` sau deployment, cấu hình trigger dựa trên **deployment thành công** hoặc bước xác nhận riêng được tổ chức hỗ trợ, không dùng PR merged để đại diện cho deployment.

### 9.1. Nhiều issue trên một PR

Giả sử PR có `PAY-142` và `SEC-41`. Nếu Automation chạy cho tất cả work item liên quan, nó có thể chuyển cả hai. Trước khi bật rule diện rộng, cần quyết định:
- Chỉ issue chính hay tất cả issue được liên kết?
- Những loại issue nào đủ điều kiện (Bug, Story, Task)?
- Issue thuộc đúng project và đang ở trạng thái nguồn không?
- Có yêu cầu xác nhận từ reviewer bảo mật hoặc QA?
- Nếu một issue chỉ được sửa một phần, có rule nào ngăn chuyển quá sớm?

Nếu không đủ khả năng kiểm soát tự động, ưu tiên **chọn transition thủ công** trong Merge dialog hoặc tách PR/issue theo phạm vi.

### 9.2. PR merge vào nhánh không phải `main`

Một PR merge vào `feature/integration` hoặc `release/2026.12` có thể không có cùng ý nghĩa với merge vào `main`. Đừng chuyển `Done` cho tất cả sự kiện `Pull request merged` nếu chính sách chỉ công nhận nhánh tích hợp cuối cùng.

Khi dùng Jira Cloud Automation, kiểm tra khả năng lọc theo **destination branch/repository** và giá trị smart value thực tế. Nếu trigger/workflow không hỗ trợ lọc tin cậy, hãy dùng trạng thái trung gian và quy trình xác nhận riêng, không dựa hoàn toàn vào từ `main` xuất hiện trong tiêu đề PR hoặc comment.

## 10. Quy trình kiểm thử toàn trình trong môi trường thử nghiệm

### 10.1. Chuẩn bị

Tạo project Jira thử nghiệm với issue `PAY-142` ở trạng thái `In Review`, repository Bitbucket thử nghiệm `acme-engineering/payments-api` và PR riêng `feature/PAY-142-refund-authorization → main`. Đảm bảo:
- PR có issue key từ khi tạo, không chỉ thêm ở comment.
- Jira Development panel đã thấy PR và repository đúng.
- Có reviewer, branch restrictions và merge checks theo yêu cầu.
- Rule/trigger được cấu hình ở **phạm vi thử nghiệm**, không thay workflow production trước khi đánh giá.
- Người tham gia biết ai có quyền merge và ai được phép chuyển trạng thái.

### 10.2. Các bước kiểm thử

1. **Xác minh trước merge:** Jira đang `In Review`; PR mở, chưa merge; liên kết Development đúng.
2. **Kiểm tra quyền:** Người không có quyền merge không thể tích hợp PR. Người có quyền chỉ merge khi các checks thật sự đạt.
3. **Thử trạng thái nguồn sai:** Đưa issue thử nghiệm sang một trạng thái ngoài phạm vi, chẳng hạn `Blocked`, rồi xem rule có bỏ qua sự kiện đúng thiết kế không.
4. **Thử đường chính:** Với issue trong `In Review`, merge PR hợp lệ vào `main`.
5. **Kiểm tra Jira:** Issue đổi sang `Ready for QA` qua transition hợp lệ, History ghi nhận hành động và Audit log/diagnostics không có lỗi.
6. **Thử nhánh đích khác:** Merge PR vào branch không phải `main` để xác định điều kiện nhánh có ngăn chuyển sai không, nếu nhóm thiết kế như vậy.
7. **Thử nhiều issue:** PR chứa hai key test, xác minh chỉ các issue đủ điều kiện được chuyển.
8. **Thử trường hợp chưa deploy:** Xác minh merge không tự đánh dấu production đã triển khai.
9. **Kiểm tra lặp:** Tạo sự kiện test phù hợp hoặc cập nhật trạng thái thủ công trước event để xác nhận rule không đảo ngược tiến độ.
10. **Ghi lại:** Chụp/tổng hợp log không có secret, rule owner, issue key, PR URL, commit và kết quả.

### 10.3. Ma trận kiểm thử

| Tình huống | Điều cần quan sát | Kỳ vọng |
| --- | --- | --- |
| PR có `PAY-142`, merge `main`, issue `In Review` | Development event + transition | Sang `Ready for QA`. |
| PR không có issue key liên kết | Development panel | Không chuyển nhầm issue khác. |
| PR bị decline | Không có event merged | Không chạy chuyển trạng thái do merge. |
| PR chỉ mới được approve | Chưa có event merged | Không tự chuyển vì approval. |
| PR merge vào nhánh khác | Điều kiện destination | Bỏ qua nếu chính sách chỉ chấp nhận `main`. |
| Issue đang `Blocked` | Condition/trạng thái nguồn | Không vượt quy trình bằng cách nhảy trạng thái. |
| PR liên kết hai issue | Danh sách issue được xử lý | Chỉ chuyển issue đạt điều kiện nghiệp vụ. |
| Actor thiếu Transition permission | Audit log/diagnostics | Rule thất bại có ghi nhận, không âm thầm coi đã hoàn tất. |
| Workflow có required transition screen | Khả năng chọn transition trong Bitbucket Merge dialog | Không thể chọn transition đó qua dialog; cần đường xử lý Jira phù hợp. |
| CI đang fail | Merge checks Bitbucket | Merge bị chặn khi chính sách check được cưỡng chế. |

Chỉ thao tác merge và chuyển trạng thái trên dữ liệu thử nghiệm được tổ chức cho phép; không cố tạo PR sai hoặc tắt bảo vệ nhánh của repository production để test.

## 11. Chẩn đoán khi Jira không chuyển trạng thái

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Bitbucket Merge dialog không hiện Jira issue | PR không được liên kết, issue key sai/được thêm quá muộn, kết nối Jira thiếu. | Kiểm tra key trong branch/commit/PR title ngay khi tạo; Development panel và Workspace settings → Jira. |
| Dropdown không có transition `Done` | `Done` là tên status, không phải tên transition; transition có màn hình nhập field hoặc không hợp workflow. | Kiểm tra workflow transition hợp lệ; dùng Jira để hoàn tất nếu cần nhập thông tin bắt buộc. |
| Jira Automation không có trigger PR merged | Chưa kết nối dev tool tương thích, chọn nhầm loại Jira hoặc scope/plan không phù hợp. | Kiểm tra Jira **Cloud** và DevOps triggers; với Jira DC dùng workflow triggers. |
| Trigger chạy nhưng issue không đổi | Thiếu quyền actor, condition sai hoặc workflow không cho transition từ status hiện tại. | Xem Audit log, actor, workflow conditions/validators và action. |
| Automation chuyển sai tất cả issue | Thiếu filter project/status, PR chứa nhiều issue key. | Thêm điều kiện chặt, dùng trạng thái trung gian hoặc cơ chế chọn thủ công. |
| PR merge thành công nhưng event đến muộn | Sync/webhook delay hoặc lỗi kết nối tạm. | Kiểm tra trạng thái DVCS, log và cơ chế retry; không chạy rule trùng gây đổi sai. |
| Jira DC trigger không hoạt động | DVCS account chưa liên kết repo, OAuth/webhook lỗi, user mapping anonymous. | Xem workflow trigger diagnostics, DVCS sync và log hạ tầng. |
| Jira Cloud workflow trigger không có ở team-managed | Tính năng workflow triggers nêu trên chỉ hỗ trợ company-managed. | Chọn Jira Cloud Automation nếu phù hợp. |
| Có hai lần transition sau merge | Đã cấu hình Merge dialog, Automation và workflow trigger cùng mục tiêu. | Chọn một chính sách chính, thêm điều kiện nguồn và tắt cơ chế trùng. |
| Issue chuyển `Done` nhưng deploy thất bại | Chính sách đồng nhất “merged” với “deployed”. | Chuyển sang `Ready for QA/Deployment`, thiết kế luồng hoàn tất dựa deployment/QA. |
| Không thấy PR trong Jira dù tên branch có key | Sai Jira site/workspace, metadata chưa đồng bộ, người xem thiếu quyền. | Kiểm tra kết nối, repository discovery, issue key, Dev panel và quyền người dùng. |

**Thứ tự chẩn đoán:** PR đã merge thật chưa? → PR có được Jira nhận diện không? → Cơ chế nào chịu trách nhiệm transition? → trigger đã chạy chưa? → conditions có đúng? → workflow/actor có cho phép không? → có rule khác can thiệp không?

## 12. Bảo mật và quản trị thay đổi tự động

- **Không cấp admin Bitbucket/Jira quá rộng** cho automation chỉ vì một transition bị từ chối; sửa nguyên nhân quyền/workflow cụ thể.
- **Không lấy PR merged làm bảo đảm an toàn:** merge có thể xảy ra dù yêu cầu nghiệp vụ chưa hoàn tất, hoặc CI không cưỡng chế. Kiểm tra merge checks trên Bitbucket.
- **Không bỏ qua review:** rule chỉ xử lý sự kiện từ PR đã merge; không tự xác minh approval độc lập.
- **Kiểm soát scope của rule:** tránh automation global tác động nhiều Jira project không liên quan, đặc biệt những project có cùng key quy ước hoặc workflow khác nhau.
- **Bảo vệ webhook/connector:** xác minh nguồn, HTTPS/TLS, quyền OAuth và truy cập inbound của Jira DC; không đưa token/secret vào log.
- **Cách ly credential CI/CD:** runner và Bitbucket Pipelines có quyền mạng/secret riêng; trạng thái Jira không tự cấp quyền deployment.
- **Theo dõi Audit log:** lỗi transition, tần suất chạy cao bất thường, rule actor thay đổi, và sự kiện xử lý lặp cần được giám sát.
- **Có owner và rollback:** ghi lý do chuyển trạng thái, người phê duyệt, quy trình tắt rule/trigger và hướng sửa các issue đã bị chuyển sai.
- **Rà soát khi sửa workflow:** thêm hoặc đổi condition, validator, trạng thái hay screen có thể làm hỏng cấu hình đang chạy; thử lại trước khi áp dụng toàn diện.

### 12.1. Mẫu hồ sơ cấu hình

~~~yaml
# Hồ sơ quản trị MINH HỌA - KHÔNG phải YAML import cho Jira.
name: PAY - PR merged to Ready for QA
owner: payments-platform
source: connected-bitbucket-cloud
jira_project: PAY
event: pull-request-merged
expected_source_status: In Review
target_transition: Ready for QA
destination_policy: main-only-if-verifiable
mode: jira-cloud-automation
test_issue: PAY-142
audit:
  - jira-automation-audit-log
  - jira-issue-history
  - bitbucket-pr-url
rollback: disable-rule-and-review-affected-issues
~~~

Không lưu access token, OAuth secret, webhook secret hoặc dữ liệu khách hàng trong hồ sơ. Các tên `event`, `mode` và `destination_policy` chỉ diễn tả **chính sách**; không phải cấu hình thực thi được Jira tự nhận.

## 13. Bài tập thực hành: PAY-142 từ review tới QA

### 13.1. Bối cảnh

Nhóm Payments có repository `acme-engineering/payments-api` và Jira issue `PAY-142` về kiểm tra quyền sở hữu giao dịch khi hoàn tiền. Issue đang ở `In Review`. PR có tiêu đề `PAY-142 Validate refund owner`, source `feature/PAY-142-refund-authorization` và destination `main`.

Nhóm yêu cầu: Khi PR được merge sau review/test, Jira chuyển issue sang **`Ready for QA`**, chưa phải `Done`. QA có quyền kiểm tra API và sẽ chuyển Done sau khi nghiệm thu.

### 13.2. Thực hiện theo ba cách

**Nhóm A — Bitbucket Merge dialog:** Xác minh issue xuất hiện trong panel Jira của PR; sau khi đủ merge checks, mở Merge, chọn work item `PAY-142` và transition thích hợp nếu workflow cung cấp; merge, rồi kiểm tra Jira history.

**Nhóm B — Jira Cloud Automation:** Trên project test, tạo rule với trigger `Pull request merged`, điều kiện issue thuộc `PAY` và trạng thái `In Review`, action transition `Ready for QA`. Kiểm thử merge hợp lệ, xem Audit log, thử nhánh đích không phải `main` và kiểm tra không chuyển sai.

**Nhóm C — Jira Data Center workflow trigger:** Xác minh kết nối DVCS với Bitbucket Cloud, mở workflow test, gắn trigger `Pull request merged` vào transition `In Review → Ready for QA`, lưu/publish và kiểm tra trigger diagnostics sau khi merge PR có issue key.

**Yêu cầu chung:** Chỉ **một** cơ chế thực hiện cùng transition cho mỗi lượt thử, tránh rule trùng lặp. Mỗi nhóm ghi nhận quyền, điều kiện, kết quả tích cực và trường hợp bị từ chối.

### 13.3. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Kết nối | Jira nhận diện đúng Bitbucket repository/PR. |
| Issue key | `PAY-142` có mặt đúng nơi và liên kết Development hoạt động. |
| Chuyển trạng thái | Dùng transition thực sự hợp workflow và được actor cho phép. |
| Đúng thời điểm | Chỉ diễn ra khi merge, không khi approve/decline. |
| Đúng phạm vi | Không chuyển nhầm issue hoặc project khác. |
| Quy trình chất lượng | PR vẫn cần reviewer, merge checks và CI theo chính sách. |
| Tách phát hành | `Ready for QA` khác `Done` và deployment production. |
| Có thể truy vết | Lưu Jira History/Audit log, Bitbucket PR và commit liên quan. |

## 14. Checklist triển khai

**Trước khi cấu hình**
- [ ] Đã xác minh kết nối Bitbucket Cloud với Jira Cloud hoặc Jira DC.
- [ ] Issue key có mặt trong branch, commit hoặc PR title từ khi tạo PR.
- [ ] Jira Development panel nhận đúng repository và PR.
- [ ] Workflow có transition từ trạng thái nguồn tới trạng thái mong muốn.
- [ ] Đã quyết định merge có đồng nghĩa Done hay chỉ Ready for QA/Deployment.
- [ ] Có owner và người phê duyệt cấu hình transition.

**Khi cấu hình**
- [ ] Chọn rõ Bitbucket Merge dialog, Jira Cloud Automation hay workflow trigger.
- [ ] Không bật hai cơ chế cùng cập nhật một issue mà không có điều kiện ngăn trùng.
- [ ] Đã kiểm tra quyền người merge, rule actor và workflow conditions/validators.
- [ ] Đã giới hạn project, trạng thái nguồn, repo/branch nếu có khả năng xác minh.
- [ ] Không làm lộ secret, token hoặc mở rộng quyền admin không cần thiết.

**Sau khi cấu hình**
- [ ] Đã thử PR merge thực tế trên môi trường test được cho phép.
- [ ] Đã thử negative cases: approve chưa merge, PR declined, thiếu issue key, sai trạng thái nguồn.
- [ ] Jira issue history và Audit log/diagnostics cho thấy đúng hành động.
- [ ] Không bị chuyển nhầm khi PR chứa nhiều issue hoặc merge vào nhánh khác.
- [ ] Đã ghi cách tắt/rollback và quy trình rà soát quyền kết nối.
- [ ] Có kiểm tra định kỳ khi workflow, branch strategy hoặc Jira integration thay đổi.

## 15. Tài liệu Atlassian tham khảo

- [Bitbucket Cloud — Transition Jira work items during a pull request merge](https://support.atlassian.com/bitbucket-cloud/docs/transition-jira-issues-during-a-pull-request-merge/): chọn transition ngay trong Merge dialog; các giới hạn về workflow transition và trường nhập.
- [Jira Cloud — Automation triggers](https://support.atlassian.com/cloud-automation/docs/jira-automation-triggers/): DevOps trigger **Pull request merged**.
- [Jira Cloud — Automation actions](https://support.atlassian.com/cloud-automation/docs/jira-automation-actions/): action **Transition work item**.
- [Jira Cloud — Transition a work item with automation](https://support.atlassian.com/cloud-automation/docs/transition-an-issue-with-automation/): workflow và quyền của rule actor.
- [Jira Cloud — Configure workflow triggers](https://support.atlassian.com/jira-cloud-administration/docs/configure-workflow-triggers/): tạo trigger trên workflow của company-managed spaces.
- [Jira Cloud — Use workflow triggers for company-managed spaces](https://support.atlassian.com/jira-cloud-administration/docs/use-workflow-triggers-for-company-managed-projects/): trigger có sự kiện PR merged.
- [Jira Data Center — Configuring workflow triggers](https://confluence.atlassian.com/adminjiraserver111/configuring-workflow-triggers-1652462114.html): workflow trigger với phát triển từ Bitbucket và DVCS.
- [Jira Data Center — Automation template compatibility](https://confluence.atlassian.com/automation101/use-the-jira-automation-template-library-1456179602.html): DevOps triggers của Automation Cloud không có sẵn trong Automation DC tương ứng.
- [Bitbucket Cloud — Jira issue keys do not show on Pull Request Jira tab](https://support.atlassian.com/bitbucket-cloud/kb/jira-issue-keys-do-not-show-on-pull-request-jira-tab/): vị trí và thời điểm nhận diện Jira issue key.

## 16. Ghi nhớ

**Chuyển trạng thái Jira khi hợp nhất PR** có thể thực hiện **thủ công trong Bitbucket Merge dialog** hoặc **tự động qua Jira Cloud Automation/workflow trigger**, trong khi **Jira Data Center** có hướng workflow trigger riêng với giới hạn khác Automation Cloud. Muốn hoạt động, cần kết nối Bitbucket – Jira, có **issue key đúng**, **workflow transition hợp lệ**, và quyền của người thực hiện hoặc rule actor. Quan trọng hơn, **merge không đồng nghĩa đã kiểm thử, nghiệm thu hay triển khai**: chọn trạng thái Jira phù hợp vòng đời sản phẩm, lọc phạm vi khi có nhiều PR/issue, kiểm tra audit log và giữ các kiểm soát branch restrictions, code review, merge checks, Pipelines, runner và deployment độc lập.
