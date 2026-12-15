# Sử dụng Smart Commits với bình luận, thời gian và chuyển trạng thái

Khi một nhóm phát triển dùng **Bitbucket** để quản lý Git và **Jira** để quản lý công việc, một commit thường cần được liên kết với yêu cầu tương ứng. **Smart Commits** còn cho phép lập trình viên thực hiện một số hành động trên Jira **ngay từ thông điệp commit Git**: thêm bình luận, ghi thời gian làm việc và thực hiện một **workflow transition** hợp lệ. Nhờ vậy, người triển khai có thể cập nhật tiến độ gần lúc tạo thay đổi mã, giảm công việc nhập liệu lặp lại.

Bài học thuộc chương **Jira và cộng tác** của mô-đun **COLLABORATION_BITBUCKET**. Nó kết nối quy trình phát triển qua workspace, repository, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật với việc theo dõi issue/work item trên Jira. Nội dung tập trung vào **Bitbucket Cloud kết nối Jira Cloud**; phần riêng nêu cách áp dụng có điều kiện cho Bitbucket Data Center.

> **Nguyên tắc quan trọng:** Ghi mã issue trong commit để **liên kết mã với công việc** khác với thực hiện **Smart Commit action**. Chỉ khi repository đã liên kết và bật Smart Commits, cú pháp hợp lệ, commit được đồng bộ và người được nhận diện có quyền Jira phù hợp thì các thao tác như `#comment`, `#time` và `#start-progress` mới có thể được xử lý. **Git commit/push thành công không bảo đảm thao tác trên Jira thành công.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích luồng dữ liệu từ **Git commit → Bitbucket → tích hợp Jira → Jira work item** và các điều kiện tiên quyết.
2. Viết cú pháp Smart Commits với **issue key**, `#comment`, `#time` và **tên workflow transition**.
3. Tạo bình luận, ghi work log và chuyển trạng thái Jira bằng các ví dụ commit thực tế.
4. Kết hợp nhiều lệnh trên một dòng hoặc nhiều dòng mà không làm parser bỏ qua lệnh.
5. Phân biệt **workflow transition** với trạng thái đích và xác minh tên transition hợp lệ trước khi dùng.
6. Kiểm tra **commit author/committer email**, quyền Jira, time tracking và kết quả sau khi push.
7. Nhận biết giới hạn khi dùng Smart Commits trong nhánh, PR, CI/CD, fork và môi trường cần bảo mật.
8. Chẩn đoán các tình huống commit đã xuất hiện trong Jira nhưng không có bình luận, work log hoặc thay đổi trạng thái.

## 2. Smart Commits hoạt động như thế nào?

**Smart Commits** là cú pháp đặc biệt đặt trong **Git commit message** để yêu cầu Jira xử lý một work item/issue. Atlassian mô tả ba nhóm hành động:

| Nhóm lệnh | Cú pháp điển hình | Hiệu ứng trên Jira |
| --- | --- | --- |
| **Bình luận** | `PAY-241 #comment Đã thêm kiểm thử cho mã giảm giá` | Thêm **comment** trên work item `PAY-241` |
| **Ghi thời gian** | `PAY-241 #time 1h 30m Bổ sung unit test` | Tạo **work log** 1 giờ 30 phút kèm mô tả |
| **Chuyển trạng thái** | `PAY-241 #start-progress` | Thực hiện transition có tên **Start Progress**, nếu workflow cho phép |

Không phải mọi token sau dấu `#` đều là lệnh Smart Commits. Đối với nhóm **transition**, phải dùng **tên hành động chuyển trạng thái đang tồn tại trong workflow của issue**, chứ không có một lệnh tổng quát `#transition In Progress` áp dụng cho mọi project.

### Luồng xử lý từ Git đến Jira

~~~mermaid
sequenceDiagram
    participant D as Developer / Git local
    participant B as Bitbucket
    participant I as Jira integration / DVCS
    participant J as Jira work item
    D->>D: git commit -m "PAY-241 #comment ..."
    D->>B: git push lên repository đã liên kết
    B->>I: Commit được đồng bộ qua kết nối
    I->>I: Tìm issue key, parse Smart Commit
    I->>I: Ánh xạ email và kiểm tra quyền
    I->>J: Comment / Work log / Transition nếu hợp lệ
    J-->>D: Kiểm tra activity, work log, trạng thái
~~~

Nhánh `feature/PAY-241-coupon`, tên PR hoặc liên kết ticket có thể giúp Jira hiển thị **development information**. Nhưng **đặt issue key trong tên nhánh không tự thực hiện `#time` hoặc `#comment`**: hành động Smart Commits được khai báo trong **commit message** được hệ thống xử lý.

### Phân biệt các thời điểm

| Thời điểm | Điều gì chắc chắn xảy ra? | Điều gì chưa chắc xảy ra? |
| --- | --- | --- |
| Soạn commit message ở máy | Chỉ tạo nội dung để Git lưu | Chưa có cập nhật Jira |
| `git commit` thành công | Local commit được tạo | Jira chưa chắc đã nhận commit |
| `git push` thành công | Remote Bitbucket nhận commit, nếu push đúng repository | Smart Commits có thể đang chờ đồng bộ hoặc thất bại |
| Jira hiển thị commit trong Development | Commit/issue key đã được nhận diện liên kết | Bình luận, work log, transition có thể không được thực thi |
| Jira hiển thị bình luận/work log/trạng thái mới | Hành động tương ứng đã được xử lý | Không có nghĩa code đã đạt PR review/merge checks |

**Không coi việc Jira tự chuyển sang Done/Resolved là bằng chứng PR đã merge hoặc ứng dụng đã deploy**. Smart Commits có thể được xử lý từ commit được push trên **nhánh feature** trước khi người khác xem xét code.

## 3. Điều kiện tiên quyết: liên kết Bitbucket và bật Smart Commits

### 3.1. Bitbucket Cloud kết nối Jira Cloud

Theo hướng dẫn tích hợp chính thức:

1. Đảm bảo có một **workspace Bitbucket Cloud** chứa repository cần liên kết và một **Jira Cloud site** dùng quản lý công việc của nhóm.
2. Tài khoản thiết lập cần quyền **workspace admin** phía Bitbucket; quyền **Jira administrator** thường cần thiết để quản lý liên kết và DVCS accounts.
3. Trên Bitbucket, mở workspace → **Settings → Workspace settings → Atlassian integrations → Jira**.
4. Chọn Jira Cloud site cần kết nối và **Connect**; hoàn tất các bước **Grant access** cho hai chiều theo giao diện.
5. Xác nhận lựa chọn đồng bộ repository và **Enable Smart Commits** trong quy trình liên kết.
6. Vào trang quản trị Jira → **DVCS accounts** để kiểm tra Bitbucket workspace/repository đã xuất hiện trong danh sách liên kết.
7. Kiểm tra ô **Smart Commits** tại **đúng repository** cần sử dụng; repository mới trong workspace liên kết có thể được bật mặc định, nhưng Jira admin có thể tắt.

Tùy phiên bản giao diện Jira Cloud, đường dẫn có thể hiển thị qua **Administration → Applications/Products → DVCS accounts** hoặc trang **Development / Connections**. Tên menu thay đổi không làm thay đổi yêu cầu nền tảng: **kết nối hợp lệ + repo được đồng bộ + Smart Commits được bật**.

### 3.2. Bật/tắt theo từng repository

Trong **DVCS accounts**:

- Jira admin có thể chọn tài khoản/workspace để cấu hình mặc định **Enable Smart Commits on new repositories**.
- Với repository hiện hữu, có thể **chọn hoặc bỏ chọn Smart Commits** trên dòng repository.
- **Thay đổi cài đặt mặc định** cho repository mới không đồng nghĩa mọi repository cũ tự nhận cùng trạng thái; phải kiểm tra từng repo cần thiết.
- Nếu repository được chuyển workspace hoặc ngừng liên kết, cần xác minh lại đồng bộ và quyền.

**Không tự bật trên production** chỉ vì muốn thử một cú pháp: Smart Commits làm thay đổi dữ liệu Jira theo danh tính của commit. Quản trị viên cần đánh giá rủi ro và cho phép theo chính sách của tổ chức.

### 3.3. Các quyền Jira riêng cho mỗi lệnh

| Thao tác | Điều kiện tối thiểu cần kiểm tra |
| --- | --- |
| Hiển thị commit trong Jira | Kết nối/đồng bộ hoạt động, issue key có thể nhận diện, work item có thể truy cập |
| `#comment` | Email commit ánh xạ duy nhất với Jira user và user có quyền **bình luận** trên work item |
| `#time` | **Time tracking** đã bật; user có quyền **Log work**, work item cho phép ghi work log |
| Workflow transition | User có quyền **Transition issues/work items**, transition hợp lệ từ trạng thái hiện tại, không bị condition/validator chặn |
| Đồng bộ từ repository private | Kết nối giữa Jira và Bitbucket được cấp quyền đúng; không có lý do phải đổi repo thành public |

**Danh tính commit là điều kiện rất quan trọng.** Atlassian yêu cầu **địa chỉ email của committer trong metadata Git** khớp với **duy nhất một Jira user** có quyền thực hiện hành động. Git user được cấu hình sai, email ẩn/masked hoặc nhiều người dùng Jira cùng email có thể làm Smart Commits thất bại dù mã đã push thành công.

## 4. Cú pháp tổng quát và quy tắc parser

Mẫu Atlassian:

~~~text
<văn bản tùy ý> <ISSUE_KEY> <văn bản tùy ý> #<COMMAND> <đối số tùy chọn>
~~~

Ví dụ đơn giản:

~~~text
PAY-241 #comment Đã bổ sung kiểm thử cho mã giảm giá
PAY-241 #time 45m Rà soát các trường hợp coupon hết hạn
PAY-241 #start-progress
~~~

| Thành phần | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `PAY-241` | Jira issue/work item key | Chữ in hoa theo định dạng chuẩn, dấu gạch ngang và số |
| `#comment` | Thêm bình luận | Nội dung comment theo sau trên **cùng dòng** |
| `#time` | Ghi thời gian | Giá trị thời gian và mô tả work log theo sau |
| `#start-progress` | Chuyển trạng thái | Tên **workflow transition**, không phải tên trạng thái hiển thị tùy ý |
| Văn bản trước/sau issue key | Phần mô tả commit thông thường | Không biến thành action nếu thiếu cú pháp lệnh |

**Issue key chuẩn** theo tài liệu Smart Commits gồm **ít nhất hai chữ cái in hoa**, dấu `-`, rồi số, ví dụ `PAY-241` hoặc `OPS-73`. Đừng dựa vào `pay-241` viết thường hoặc key không đúng format chuẩn.

**Quy tắc dòng:** một **Smart Commit command không được trải qua nhiều dòng**. Có thể đặt **nhiều lệnh trên cùng một dòng** hoặc **mỗi dòng một lệnh**; nếu xuống dòng cho một lệnh mới thì **lặp lại issue key** ở đầu dòng mới để parser nhận diện.

~~~text
# Đúng: mỗi dòng có issue key
PAY-241 #comment Đã bổ sung unit test
PAY-241 #time 30m Viết test cho trường hợp lỗi

# Dễ sai: dòng thứ hai không mang issue key
PAY-241 #comment Đã bổ sung unit test
#time 30m Viết test cho trường hợp lỗi
~~~

Các dòng chú thích bắt đầu bằng `#` trong ví dụ trên **chỉ để giải thích**, không phải nội dung commit nên sao chép nguyên văn. Trong commit thực, dùng các dòng `PAY-241 ...` như bên trên.

### Một issue key, nhiều lệnh

~~~text
PAY-241 #time 1h 15m Bổ sung test và chỉnh service #comment Đã xử lý trường hợp mã giảm giá hết hạn #start-progress
~~~

Theo tài liệu Atlassian, mỗi lệnh mới mở đầu bằng một token `#...` hợp lệ; parser nhận diện chuỗi lệnh trên cùng dòng. Với công việc thực tế, **tách dòng và lặp lại issue key** thường dễ đọc, dễ kiểm tra tác động hơn.

## 5. Sử dụng `#comment` để cập nhật Jira

### 5.1. Mục đích và cú pháp

~~~text
ISSUE-KEY #comment <nội dung bình luận>
~~~

Ví dụ:

~~~text
PAY-241 #comment Đã thêm validation và unit test cho coupon hết hạn.
~~~

Sau khi commit được push/đồng bộ và lệnh hợp lệ, Jira thêm một **comment** vào work item `PAY-241` dưới danh tính Jira ánh xạ từ email commit. Nên viết comment giải thích **điều đã làm, lý do, bằng chứng hoặc việc còn lại**.

Ví dụ khác:

~~~text
PAY-241 #comment Đã cập nhật API contract. Integration test còn chờ môi trường staging.
~~~

**Tránh lạm dụng comment commit** để dán log dài, token, dữ liệu người dùng hoặc stack trace có thông tin nhạy cảm. Commit message có thể được lưu lâu dài trong Git history, xuất hiện trong PR, changelog, bản sao repository và cả bản ghi Jira.

### 5.2. Quyền và lỗi phổ biến

Nếu commit xuất hiện trong Jira Development nhưng comment không có:

1. Kiểm tra commit message có **`PAY-241 #comment ...` trên một dòng**.
2. Kiểm tra email committer trong metadata Git (mục 9).
3. Xác nhận Jira user ánh xạ có quyền bình luận trên work item đó.
4. Kiểm tra repository đã bật Smart Commits.
5. Xem email báo lỗi hoặc thông tin quản trị đồng bộ nếu Jira không tìm được người dùng.

**Comment thường** trên Jira và **inline comment của code review** trong Bitbucket PR là hai hệ thống khác nhau. `#comment` gửi vào **Jira work item**, không tự tạo inline code review comment trên một dòng Git diff.

## 6. Sử dụng `#time` để ghi thời gian làm việc

### 6.1. Định dạng thời gian

~~~text
ISSUE-KEY #time <giá trị>w <giá trị>d <giá trị>h <giá trị>m <mô tả>
~~~

Đơn vị:

| Ký hiệu | Đơn vị | Ví dụ |
| --- | --- | --- |
| `w` | Tuần làm việc | `1w` |
| `d` | Ngày làm việc | `2d` |
| `h` | Giờ | `1h` |
| `m` | Phút | `30m` |

Có thể kết hợp nhiều đơn vị hoặc dùng số thập phân theo cú pháp hỗ trợ. **Giờ/ngày làm việc quy đổi theo cấu hình time tracking của Jira**, không mặc định suy một ngày bằng 24 giờ hoặc một tuần bằng bảy ngày lịch.

~~~text
PAY-241 #time 45m Đọc yêu cầu và thiết kế validation
PAY-241 #time 1h 30m Viết kiểm thử cho discount
PAY-241 #time 1w 2d 4h 30m Triển khai tính năng xuyên sprint
~~~

Theo Atlassian, phần mô tả sau thời gian được ghi vào **Work Log** của issue. **`#time` đã có thể mang chú thích work log** mà không cần thêm `#comment`. Nếu muốn tạo **bình luận riêng** hiển thị trong comment stream, hãy dùng `#comment` như một hành động khác.

### 6.2. Time tracking cần được bật

Chỉ viết `#time 1h` **không tự bật Jira time tracking**. Admin phải bật tính năng này, người dùng phải có **Log Work** permission tương ứng; cấu hình của issue/workflow có thể thêm hạn chế khác.

Khi lệnh thành công, kiểm tra ở **Time tracking / Work log** của work item:

- Số thời gian được ghi có đúng đơn vị/giá trị không?
- Người ghi công có đúng Jira user không?
- Ngày và mô tả công việc phù hợp không?
- Có bị ghi lặp từ commit khác hay thao tác thủ công không?

**Rủi ro trùng lặp:** nếu một người vừa ghi thời gian thủ công vào Jira, vừa đưa cùng thời lượng vào Smart Commit, báo cáo công việc có thể bị ghi hai lần. Lựa chọn một nguồn ghi công cho mỗi phần việc và kiểm tra work log trước khi bổ sung.

### 6.3. Khi nào không nên ghi thời gian bằng commit?

- Nhóm không có chính sách đo thời gian theo task hoặc time tracking chưa được cấu hình.
- Một commit gom công việc của nhiều người; email committer không phản ánh toàn bộ người thực hiện.
- Cần ghi thời gian theo ngày thực tế, cost center hoặc trường work log đặc thù không thể biểu diễn bằng Smart Commits.
- Việc viết message kiểu `#time` trên nhánh được cherry-pick/rebase nhiều lần có thể khiến khó kiểm toán số lần xử lý.

Trong những trường hợp này, cập nhật **Work log** trực tiếp trong Jira hoặc bằng công cụ có cơ chế kiểm soát trùng lặp sẽ rõ ràng hơn.

## 7. Chuyển trạng thái bằng tên workflow transition

### 7.1. Không có lệnh chung `#transition In Progress`

Smart Commits dùng **`#<transition_name>`**, trong đó tên transition phải tồn tại và **khả dụng từ trạng thái hiện tại** của Jira issue.

Ví dụ, workflow có các bước:

~~~mermaid
flowchart LR
    A["To Do"] -->|"Start Progress"| B["In Progress"]
    B -->|"Start Review"| C["In Review"]
    C -->|"Resolve"| D["Done / Resolved"]
    C -->|"Reopen"| B
~~~

Khi đó commit message có thể dùng:

~~~text
PAY-241 #start-progress
PAY-241 #start-review
PAY-241 #resolve
~~~

**Các ví dụ nằm ở các thời điểm/trạng thái khác nhau**, không có nghĩa một người có thể chạy cả ba lệnh bất kỳ khi issue đang ở To Do. Mỗi transition phụ thuộc **workflow thực tế, trạng thái hiện tại, condition và permission**. Nếu workflow của nhóm không có `Resolve`, `#resolve` sẽ không thực hiện được.

### 7.2. Tìm transition name hợp lệ

1. Mở work item `PAY-241` trong Jira.
2. Xem trường **Status** và các hành động chuyển trạng thái mà tài khoản được phép thực hiện.
3. Nếu giao diện cung cấp, chọn **View Workflow** để xem tên các **transition** giữa trạng thái.
4. Xác định chính xác tên **action/transition**, không chỉ tên status đích.
5. Nếu có hai tên chung tiền tố, viết **đầy đủ có dấu gạch nối** để tránh mơ hồ.
6. Kiểm tra workflow có **required field, validator, condition hoặc permission** cần thao tác UI hay không.

Ví dụ workflow có **Start Progress** và **Start Review**. Cú pháp `#start` **mơ hồ**; Atlassian khuyến nghị:

~~~text
PAY-241 #start-progress
PAY-241 #start-review
~~~

Nếu tên transition có dấu cách, dùng **dấu gạch nối `-`** cho tên nhiều từ khi cần chỉ rõ hành động. Ví dụ `Finish Work` có thể nhận `#finish-work` (nếu đúng tên workflow); không dùng `#finishwork` hay tự suy tên từ status `Done`.

### 7.3. Những giới hạn của transition qua Smart Commits

- Người được nhận diện bởi commit phải có quyền Jira **Transition work items/issues** theo project và workflow.
- Transition chỉ thành công nếu có thể chuyển từ **trạng thái hiện tại**.
- Các trường bắt buộc khác trên màn hình transition có thể khiến Smart Commit **thất bại âm thầm** theo tài liệu Atlassian, vì không có chỗ nhập những trường đó trong commit.
- Atlassian lưu ý trường hợp **comment là required field trên transition** cần xử lý đặc biệt; tài liệu nói **không thêm `#comment` vào transition** trong trường hợp đó. Đối với workflow bắt buộc nhập thêm trường, tốt nhất thực hiện transition qua **giao diện Jira** hoặc công cụ tự động hóa phù hợp.
- Với `#resolve`, **không thể đặt trực tiếp trường Resolution** từ Smart Commits. Điều đó phải do workflow/default configuration/Jira xử lý.

**Không sử dụng `#resolve` hoặc `#close` để tự động đánh dấu Done ngay khi viết commit đầu tiên** nếu nhóm yêu cầu PR review, build/test hoặc triển khai trước khi công việc hoàn thành. Khi đó chỉ chuyển sang **In Progress** bằng một transition hợp lệ; bước Done nên gắn với chính sách xác nhận merge/release.

## 8. Kết hợp comment, time và transition

### 8.1. Nhiều lệnh trên cùng một issue

Atlassian hỗ trợ nhiều lệnh trên một dòng:

~~~text
PAY-241 #time 1h 15m Viết unit test và sửa xử lý coupon #comment Bổ sung trường hợp coupon hết hạn #start-progress
~~~

Nếu Jira xử lý thành công theo workflow/quyền, kết quả là:

1. Ghi **1 giờ 15 phút** với mô tả work log.
2. Thêm **comment** giải thích nội dung đã hoàn thành.
3. Thực hiện **Start Progress** nếu issue đang ở trạng thái cho phép.

Để code review rõ ràng hơn, nhóm có thể dùng nhiều dòng; hãy **lặp lại issue key**:

~~~text
PAY-241 feat: add discount expiry validation

PAY-241 #time 1h 15m Viết unit test và sửa xử lý coupon
PAY-241 #comment Bổ sung trường hợp coupon hết hạn
PAY-241 #start-progress
~~~

**Đừng tách một command qua dòng mới**:

~~~text
# Không nên: văn bản comment tự ý xuống dòng và lệnh mới thiếu key
PAY-241 #comment Bổ sung unit test cho trường hợp
coupon hết hạn
#time 1h Viết test
~~~

Parser có thể chỉ xử lý phần `Bổ sung unit test cho trường hợp`, và bỏ qua `#time` vì dòng đó thiếu issue key.

### 8.2. Một lệnh tác động nhiều Jira issues

Atlassian cũng hỗ trợ nhiều issue key cách nhau bằng **khoảng trắng hoặc dấu phẩy**:

~~~text
PAY-241 PAY-242 #comment Đã bổ sung kiểm thử chung cho luồng thanh toán
~~~

Lệnh có thể thêm **cùng một comment** vào **cả hai** issue nếu tài khoản có đủ quyền. Tương tự, cú pháp nhiều issue cùng `#time` có thể ghi **toàn bộ thời lượng vào từng issue**, không phải tự chia thời gian cho hai ticket.

**Cần thận trọng:**

- Không ghi `PAY-241 PAY-242 #time 2h` nếu thực tế tổng thời gian **2 giờ cho cả hai** và chỉ muốn phân bổ mỗi issue 1 giờ.
- Không dùng `#resolve` lên một loạt issue nếu các workflow/trạng thái đích không đồng nhất.
- Để dễ kiểm toán, với thời gian/cập nhật trạng thái quan trọng nên **tách dòng theo từng issue**, mỗi lệnh thể hiện chính xác trách nhiệm.

~~~text
PAY-241 #time 1h Viết validation
PAY-242 #time 1h Viết integration test
~~~

### 8.3. Những trường hợp parser dễ gây hiểu nhầm

| Nội dung commit | Đánh giá |
| --- | --- |
| `PAY-241 fix: handle expiry` | Chỉ mang **issue key**, liên kết development, không có lệnh Smart Commit |
| `PAY-241 #comment Đã bổ sung test` | Hợp lệ về cú pháp bình luận nếu điều kiện tích hợp/quyền đáp ứng |
| `PAY-241 #time 90m Viết test` | Hợp lệ về cú pháp ghi 90 phút |
| `PAY-241 #start-progress` | Chỉ hợp lệ khi có transition Start Progress khả dụng |
| `PAY-241 #transition In Progress` | **Không** phải cú pháp transition tổng quát được Atlassian mô tả |
| `pay-241 #comment ...` | Không đúng format issue key chuẩn được tài liệu Smart Commits hỗ trợ |
| `PAY-241 #comment Dòng một` rồi dòng sau `#time 30m` | Dòng thứ hai thiếu issue key, có thể bị bỏ qua |
| `PAY-241 PAY-242 #resolve` | Có thể chuyển **cả hai issue**, tiềm ẩn tác động rộng |

## 9. Thực hành Git CLI: tạo Smart Commit và push

**Bối cảnh giả lập:** repository private `commerce/checkout-api` được kết nối Jira Cloud; issue `PAY-241` ở trạng thái **To Do**, workflow có transition **Start Progress**, time tracking được bật. Người học có quyền Jira phù hợp và repository có branch `main`.

### 9.1. Kiểm tra Git identity trước khi tạo commit

~~~bash
# Đứng trong repository đã clone
git status --short --branch
git remote -v

# Xem email sẽ được sử dụng bởi Git tại repository hiện tại
git config --get user.name
git config --get user.email

# Kiểm tra metadata commit gần nhất, bao gồm committer email
git log -1 --format="%H%nAuthor: %an <%ae>%nCommitter: %cn <%ce>%nSubject: %s"
~~~

**Phân biệt author và committer:** Git có thể lưu hai danh tính khác nhau, nhất là khi cherry-pick, amend hoặc CI tạo commit thay người khác. Tài liệu Atlassian nhấn mạnh **committer email** phải khớp duy nhất với Jira user có quyền. Hãy đọc metadata thực tế của commit được push, không chỉ xem tên tài khoản đang đăng nhập Bitbucket.

Nếu cần cấu hình Git identity **chính danh của mình** cho repository:

~~~bash
# Chỉ minh họa; dùng tên và email Jira chính xác của bạn
git config user.name "Developer Example"
git config user.email "developer@example.com"
~~~

Đây là cài đặt **cục bộ trong repository**; không sao chép email ví dụ nguyên văn. Thay đổi `git config` **không sửa metadata các commit đã tạo trước đó**.

### 9.2. Tạo branch tính năng, commit một bình luận

~~~bash
git fetch origin
git switch -c feature/PAY-241-discount origin/main

# Sửa file thật bằng editor, sau đó stage file cần commit
git status --short
git add src/discount.ts tests/discount.test.ts
git diff --cached

# -m thứ hai tạo phần body có Smart Commit
git commit -m "PAY-241 feat: handle expired coupons" \
           -m "PAY-241 #comment Đã thêm validation và unit test cho coupon hết hạn."

# Kiểm tra message và committer trước khi đẩy lên server
git log -1 --format=fuller
git show -1 --format=%B --no-patch
git push -u origin feature/PAY-241-discount
~~~

Các đường dẫn nguồn chỉ là ví dụ, phải thay bằng file thực tế. Nếu source branch đã tồn tại, dùng `git switch <branch>` thay vì tạo trùng. Đảm bảo không có thay đổi chưa commit ngoài phạm vi bị mất khi chuyển branch.

Trong lệnh trên, **dấu `\` cuối dòng** là cú pháp tiếp dòng của Bash. Trên **Windows PowerShell**, có thể viết lệnh `git commit` trên **một dòng** hoặc dùng dấu tiếp dòng PowerShell đúng chuẩn:

~~~powershell
git commit -m "PAY-241 feat: handle expired coupons" -m "PAY-241 #comment Đã thêm validation và unit test cho coupon hết hạn."
~~~

### 9.3. Commit bổ sung work log

Khi hoàn thành phần kiểm thử, có thể tạo **commit mới có thay đổi mã thật** và ghi work log:

~~~bash
git add tests/discount.test.ts
git diff --cached
git commit -m "PAY-241 test: cover discount boundaries" \
           -m "PAY-241 #time 45m Bổ sung và chạy kiểm thử giới hạn"
git push origin feature/PAY-241-discount
~~~

**Không tạo commit trống chỉ để ghi thời gian** nếu quy trình Git của nhóm không cho phép. Có thể ghi work log trực tiếp trong Jira. Không dùng lại cùng mô tả `#time` trên một commit khác nếu chưa kiểm tra work log trước đó.

### 9.4. Chuyển trạng thái có chủ đích

Nếu Jira issue còn ở **To Do** và transition khả dụng là **Start Progress**, một commit có nội dung:

~~~text
PAY-241 #start-progress
~~~

có thể chuyển issue sang **In Progress** sau khi được xử lý. Nếu issue đã ở In Progress, transition này có thể không còn khả dụng; **không tạo commit giả** để buộc Jira chạy lại. Trước khi dùng lệnh, nên xem trạng thái Jira hiện tại và quy trình nhóm.

Để bắt đầu review, nhóm có thể sử dụng `#start-review` **nếu workflow thật có transition Start Review**, nhưng không nên tự ý chuyển Done/Resolved trước khi code được review và merge.

## 10. Kiểm chứng kết quả trên Bitbucket và Jira

Sau khi push, không nên kết luận Smart Commits thành công chỉ từ câu trả lời `git push`.

### 10.1. Kiểm tra trên Bitbucket

1. Mở đúng **workspace → repository → Commits**.
2. Chọn branch chứa commit vừa push.
3. Mở commit theo SHA thực tế, kiểm tra **commit message**, committer và issue key.
4. Nếu dùng PR, kiểm tra commit xuất hiện trong tab **Commits** của PR.

Đây là bằng chứng **commit đã lên Bitbucket**, chưa phải bằng chứng Jira đã thực thi lệnh.

### 10.2. Kiểm tra trên Jira

1. Mở Jira work item `PAY-241`.
2. Trong **Development**, kiểm tra liên kết commit/repository/branch phù hợp.
3. Tại **Activity / Comments**, xác nhận bình luận `#comment` đã xuất hiện.
4. Tại **Time tracking / Work log**, kiểm tra thời lượng và mô tả `#time`.
5. Tại **Status / History**, kiểm tra transition có xảy ra và tài khoản thực thi.
6. Nếu một trong các mục không xuất hiện, đối chiếu thời gian đồng bộ và bảng xử lý lỗi ở mục 13.

**Ba hành động độc lập:** Một commit có thể thêm được comment nhưng thất bại khi chuyển status do workflow; hoặc hiển thị trong Development nhưng không có work log do time tracking chưa bật. Hãy xác minh **từng hiệu ứng**, không chỉ một mục chung.

### 10.3. Quy tắc vận hành khi đồng bộ chậm

- Cho phép tích hợp xử lý theo cơ chế đồng bộ thực tế; không spam commit mới để thử khi chưa rõ lỗi.
- Nếu thiếu commit trong Development, Jira admin có thể xem **DVCS accounts → Refresh repositories / đồng bộ lại** theo giao diện.
- Nếu commit có nhưng action thiếu, kiểm tra **quyền Jira, email, format command và workflow** trước khi thực hiện lại.
- Nếu đã có action nhưng màn hình chưa cập nhật, reload/kiểm tra History hoặc Work log; tránh vô ý ghi lặp.

## 11. Kết hợp Smart Commits với PR, Pipelines và code review

### 11.1. Smart Commits không thay thế PR review

Một luồng nhóm nên tách rõ:

~~~mermaid
flowchart TD
    A["Jira issue PAY-241 ở To Do"] --> B["Tạo feature/PAY-241-discount"]
    B --> C["Commit có issue key và lệnh cần thiết"]
    C --> D["Push branch lên Bitbucket"]
    D --> E["Jira cập nhật comment/time/status nếu hợp lệ"]
    D --> F["Mở PR vào main"]
    F --> G["Reviewer đọc diff + Pipelines/build"]
    G --> H{"Merge checks đạt?"}
    H -->|"Chưa"| I["Sửa code / push commit mới"]
    I --> G
    H -->|"Đạt"| J["Merge theo quyền"]
    J --> K["Xác nhận Jira status theo policy"]
~~~

**Smart Commit chuyển issue sang In Progress** không có nghĩa **PR đã được approve**. Jira status, trạng thái PR và kết quả Pipelines là các tín hiệu khác nhau. Nếu nhóm muốn đóng issue **sau khi PR merge**, có thể xem tính năng tích hợp **Transition Jira work items during a pull request merge** hoặc Jira Automation tùy mô hình; không nhất thiết dùng `#resolve` trong commit ở giai đoạn code.

### 11.2. Pipelines và runner

**Bitbucket Pipelines** có thể chạy unit test/security scan sau push hoặc trên PR theo cấu hình, nhưng bản thân Pipelines **không xử lý Smart Commit command**. Jira xử lý lệnh thông qua **kết nối DVCS/Smart Commits**. Vì vậy:

- Pipeline **xanh** không chứng minh `#time` đã ghi thành công.
- Smart Commit **thành công** không chứng minh unit test hoặc build đã đạt.
- Self-hosted **runner** chỉ là nơi thực thi bước CI, không tự cấp quyền transition Jira.
- Nếu CI bot tạo commit, email committer bot có thể không khớp Jira user/permissions; không cấp quyền Jira cao cho bot chỉ để tất cả Smart Commits chạy được.

### 11.3. Webhook và thông báo

**Webhook** Bitbucket gửi sự kiện repository/commit/PR đến ứng dụng khác, còn **Smart Commits** là quy trình Jira phân tích **commit message** đã đồng bộ. Hai cơ chế có thể cùng hoạt động nhưng **không giống nhau**:

| Sự kiện | Phạm vi |
| --- | --- |
| Bitbucket push webhook | Thông báo có thay đổi trong repository |
| Smart Commit `#comment` | Yêu cầu thêm comment vào Jira issue |
| Smart Commit `#time` | Yêu cầu ghi work log Jira |
| Smart Commit `#start-progress` | Yêu cầu chạy workflow transition Jira |
| Jira automation rule | Hành động do rule cấu hình theo trigger/điều kiện riêng |

Để tránh cập nhật lặp, không nên cấu hình một webhook bot **và** Smart Commit cùng tự ghi work log cho một commit nếu chưa có cơ chế kiểm soát trùng lặp.

## 12. Bitbucket Data Center và Jira Data Center

Smart Commits cũng có thể dùng khi repository ở **Bitbucket Data Center** và Jira được kết nối phù hợp, nhưng **cách quản trị kết nối** khác Cloud:

1. Quản trị viên tạo **Application Link (AppLinks)** phù hợp giữa Bitbucket Data Center và Jira theo tài liệu từng phiên bản.
2. Trong quản trị Jira, bật **Smart Commits cho tài khoản/ứng dụng liên kết** theo khả năng và cấu hình Jira tương ứng.
3. Kiểm tra email committer ánh xạ tới Jira user và quyền comment/log work/transition trên project.
4. Kiểm tra cú pháp commit message bằng một issue test trong repository thử.
5. Dùng giao diện Jira issue và log liên quan để xác nhận từng hành động.

**Không sao chép nguyên đường dẫn** `Workspace settings → Jira` của Cloud sang Data Center. Data Center là **instance do tổ chức tự quản trị**, có phiên bản, thiết lập AppLinks, workflow, audit và plugin riêng. Cú pháp chung **`#comment`, `#time`, `#<transition>`** có thể giống nhau, nhưng bước cấu hình/quyền phải theo đúng sản phẩm và phiên bản Jira/Bitbucket đã triển khai.

## 13. Lỗi thường gặp và quy trình chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra và xử lý |
| --- | --- | --- |
| Commit không xuất hiện trong Jira Development | Workspace/repository chưa liên kết, chưa đồng bộ, sai issue key hoặc chưa push | Kiểm tra DVCS accounts, repository, issue key, Bitbucket Commits, refresh/sync nếu phù hợp |
| Commit hiện trong Jira, nhưng `#comment` không hoạt động | Smart Commits tắt, email không khớp Jira user hoặc thiếu Comment permission | Kiểm tra ô Smart Commits, committer email, quyền issue |
| Git push thành công nhưng Jira không đổi | Git và Jira là hai bước độc lập; action có thể fail | Xác minh từng phần ở Jira, không coi push success là action success |
| Jira báo **User not found by email** | Email committer không khớp duy nhất Jira account | Kiểm tra `git log`/`git config`, người dùng Jira, duplicate email; sync lại sau xử lý |
| `#time` không tạo work log | Time tracking tắt, thiếu Log Work, syntax thời gian sai | Admin bật time tracking, kiểm tra quyền và định dạng `1h 30m` |
| Có work log nhưng không có comment thường | `#time` tạo **work log description**, không tự tạo Jira comment stream | Thêm `#comment` riêng nếu thực sự cần |
| Ghi thời gian lặp ở Jira | Dùng cả Jira UI và Smart Commit, hoặc ghi lại bằng commit khác | Kiểm tra work log trước, thống nhất một nguồn ghi nhận |
| `#start` không chuyển status | Nhiều transition bắt đầu bằng Start, cú pháp mơ hồ | Dùng tên đầy đủ như `#start-progress` |
| `#resolve` không chạy | Workflow không có Resolve hợp lệ, issue đang sai trạng thái hoặc thiếu quyền | Xem View Workflow, Transition permission, conditions/validators |
| Transition thất bại mà ít thông báo | Workflow yêu cầu field bổ sung/validator, email/quyền không hợp lệ | Thử qua Jira UI ở issue test, nhờ Jira admin kiểm tra workflow |
| Dòng đầu được xử lý, dòng `#time` thứ hai bị bỏ qua | Dòng mới thiếu issue key | Lặp `PAY-241` trước từng command |
| Nhiều issue bị chuyển status ngoài ý định | Ghi nhiều keys trước một `#resolve` | Tách commands theo issue, hạn chế tác động hàng loạt |
| Jira issue không tìm thấy | Key sai, đổi project, user không có quyền xem, format không hỗ trợ | Xác nhận key chính xác và quyền truy cập |
| Commit do CI bot không tác động Jira | Bot email không khớp Jira user hoặc thiếu permission | Tách commit attribution/CI identity; tránh cấp quyền Jira vượt mức |
| Đã sửa Git user.email nhưng commit cũ vẫn lỗi | Metadata đã lưu cùng commit không tự đổi | Kiểm tra commit SHA và metadata; tránh rewrite shared history chỉ để sửa Jira |
| Fork chứa cùng commit nhưng hành động không lặp lại | DVCS Connector xử lý Smart Commit **lần đầu** gặp commit | Kiểm tra work item và kết nối fork; không kỳ vọng mỗi fork kích hoạt lại |

### Các bước xử lý theo thứ tự an toàn

1. **Bằng chứng Git:** có commit SHA trên Bitbucket chưa? Message có issue key và command đúng?
2. **Bằng chứng kết nối:** Jira DVCS accounts có repository tương ứng, Smart Commits đang bật?
3. **Danh tính:** email committer có đúng một Jira user tương ứng không?
4. **Quyền:** user có Comment/Log Work/Transition permission trên issue?
5. **Cú pháp:** lệnh cùng dòng issue key? Tên transition chính xác? Time tracking được bật?
6. **Trạng thái Jira:** comment, work log, History đã thực sự cập nhật chưa?
7. **Khắc phục:** sửa cấu hình/quyền hoặc ghi bổ sung qua Jira UI; **không liên tiếp tạo commit trống hay rewrite history** để “thử lại” trên repo chung.

## 14. Rủi ro bảo mật và quy tắc quản trị

### 14.1. Commit metadata có thể bị giả mạo

Git cho phép người dùng đặt **author/committer identity** trong metadata commit. Atlassian có lưu ý bảo mật rằng việc Smart Commits dựa vào email commit để ánh xạ Jira user có thể dẫn đến rủi ro **nâng quyền thực tế trên Jira** nếu tổ chức cho phép những commit mạo danh được xử lý. Vì vậy:

- Không dựa vào riêng `user.email` như bằng chứng định danh mạnh.
- Quản lý chặt **quyền push**, branch restrictions, yêu cầu code review và chính sách nguồn commit.
- Cân nhắc signed commits, verified contributors, kiểm soát bot/CI theo nhu cầu và hỗ trợ của nền tảng.
- Nếu mô hình rủi ro không chấp nhận được, Atlassian khuyến nghị cân nhắc **tắt Smart Commits** trên Jira/repository.
- Không cấp quyền Jira Transition/Log Work quá rộng cho tài khoản tự động.

**Signed commits có thể hỗ trợ truy xuất nguồn gốc commit**, nhưng không tự sửa cách Smart Commits ánh xạ email hoặc thay thế chính sách quyền Jira và kiểm soát repository.

### 14.2. Commit message là dữ liệu có khả năng tồn tại lâu dài

Không ghi vào commit message:

- Password, API token, SSH private key, access token hoặc webhook secret.
- Thông tin cá nhân nhạy cảm của khách hàng/nhân viên.
- Đường dẫn nội bộ đặc biệt nhạy cảm, dữ liệu thanh toán hoặc nội dung bí mật.
- Số giờ/số liệu công việc không có thật chỉ để làm đẹp báo cáo.

Nếu secret đã xuất hiện trong commit, **rotate/revoke secret** theo quy trình; xóa câu khỏi commit kế tiếp không xóa bí mật khỏi Git history đã được chia sẻ.

### 14.3. Không coi chuyển trạng thái Jira là giấy phép merge/deploy

Một Smart Commit có thể chuyển Jira issue sang trạng thái “Ready for Review” hoặc “Resolved” trước khi các **merge checks** được thỏa mãn. Hãy đặt chính sách rõ:

| Tình huống | Hành động phù hợp |
| --- | --- |
| Bắt đầu triển khai yêu cầu | Smart Commit chuyển **In Progress** nếu workflow có transition |
| Đã có code nhưng thiếu test | Comment cập nhật tiến độ, giữ issue ở trạng thái đang làm |
| PR đã sẵn sàng review | Dùng transition review nếu hợp quy trình, mở PR và thêm reviewer |
| Reviewer yêu cầu sửa | Cập nhật Jira/comment/task theo trách nhiệm, không tự đưa Done |
| Merge và release được xác nhận | Chuyển issue theo policy, có thể dùng Jira Automation/PR merge integration |
| CI fail hoặc runner offline | Sửa CI/runner, không “giải quyết” bằng `#resolve` |

## 15. Tình huống tích hợp: từ yêu cầu đến PR được duyệt

**Bối cảnh:** nhóm thanh toán quản lý repository `commerce/checkout-api` trên Bitbucket Cloud và Jira issue `PAY-241: Xử lý coupon hết hạn`. Các điều kiện giả định:

~~~text
Jira Cloud: đã kết nối workspace Bitbucket.
DVCS accounts: Smart Commits bật trên checkout-api.
Jira Time tracking: bật.
Developer: email commit khớp duy nhất Jira user.
Permissions: Browse, Comment, Log Work, Transition Issues.
Workflow: To Do --Start Progress--> In Progress --Start Review--> In Review.
Branch: feature/PAY-241-discount.
PR target: main; CI và merge checks theo chính sách nhóm.
~~~

### Giai đoạn 1 — Bắt đầu yêu cầu

1. Developer mở issue, xác nhận chưa có work log trùng.
2. Kiểm tra quyền, commit email và workflow.
3. Tạo branch và commit chứa transition **Start Progress**:

~~~text
PAY-241 feat: start coupon expiry handling

PAY-241 #comment Đã thống nhất validation và trường hợp lỗi cần kiểm thử.
PAY-241 #start-progress
~~~

4. Push commit lên Bitbucket; mở Jira xem comment và status. Không coi Git push thành công là Jira thành công.

### Giai đoạn 2 — Cập nhật thời gian và kết quả

Sau khi bổ sung unit test:

~~~text
PAY-241 test: cover expired coupon cases

PAY-241 #time 1h 30m Viết và chạy unit test cho coupon hết hạn
PAY-241 #comment Đã kiểm tra cả coupon hợp lệ, hết hạn và sai định dạng.
~~~

Jira cần có **work log 1 giờ 30 phút** và một **bình luận riêng**, không phải chỉ có một trong hai. Developer kiểm tra các mục độc lập.

### Giai đoạn 3 — Mở PR và sẵn sàng review

1. Mở PR `feature/PAY-241-discount → main`.
2. Kiểm tra code diff, reviewer, Bitbucket Pipelines và merge checks.
3. Nếu workflow có transition **Start Review** và policy cho phép, sử dụng Smart Commit với `#start-review` ở một commit hợp lệ, hoặc chuyển trạng thái trực tiếp trong Jira.
4. Reviewer yêu cầu sửa thì tiếp tục push commit và cập nhật issue; **không sử dụng `#resolve` sớm**.
5. Khi PR được merge và phát hành theo chính sách, xác nhận trạng thái Jira cuối cùng bằng quy trình nhóm.

### Bảng kiểm chứng kết quả

| Kiểm tra | Nơi xem | Kết quả mong muốn |
| --- | --- | --- |
| Branch và commit | Bitbucket → Branches/Commits | Đúng feature branch và SHA |
| Liên kết task | Jira → Development | Có commit thuộc `PAY-241` |
| Bình luận | Jira → Activity/Comments | Có cập nhật tiến độ đúng nội dung |
| Thời gian | Jira → Time tracking/Work log | 1h 30m, không bị ghi trùng |
| Trạng thái | Jira → Status/History | Chỉ chuyển khi workflow/quyền cho phép |
| Chất lượng code | Bitbucket → PR Diff/Review | Reviewer đã đánh giá |
| Test/build | Bitbucket Pipelines/CI | Build của commit cuối đạt theo rule |
| Merge | PR merge checklist | Đạt approvals, tasks, branch restrictions |

## 16. Bài tập tự luyện

Giả sử Jira và Bitbucket Cloud đã kết nối, Smart Commits được bật, email committer hợp lệ và người dùng có đủ quyền trừ khi câu hỏi nói khác.

### Câu hỏi

1. Commit message `PAY-241 fix: handle expiry` sẽ tự tạo comment hoặc work log không?
2. Viết một dòng Smart Commit để thêm comment “Đã kiểm tra trường hợp mã giảm giá hết hạn”.
3. Viết một dòng để ghi **1 giờ 45 phút** với mô tả “Viết integration test”.
4. Workflow có hai transition **Start Progress** và **Start Review**. Vì sao `#start` không nên dùng?
5. Muốn chuyển issue từ To Do sang In Progress, có phải luôn dùng `#in-progress` không?
6. Vì sao commit hiện trong Jira Development nhưng không ghi được thời gian?
7. Trong commit nhiều dòng, dòng `#time 30m Viết test` thiếu gì để được nhận diện?
8. `PAY-241 PAY-242 #time 2h ...` có nghĩa tự chia tổng 2 giờ cho hai issue không?
9. Nếu user Git email không khớp Jira user, Git push có vẫn thành công không?
10. Khi PR chưa merge, có nên dùng `#resolve` để đổi issue sang Done không?
11. Tại sao chỉ dựa vào committer email có thể gây rủi ro bảo mật?
12. Khi một workflow transition yêu cầu nhập trường bắt buộc ngoài khả năng Smart Commits, nên làm gì?

### Đáp án tham khảo

1. **Không.** Chỉ có issue key và nội dung commit thường, chưa có Smart Commit command.
2. `PAY-241 #comment Đã kiểm tra trường hợp mã giảm giá hết hạn`.
3. `PAY-241 #time 1h 45m Viết integration test`.
4. Vì có **hai transition cùng tiền tố**; phải dùng `#start-progress` hoặc `#start-review` theo workflow hiện hành.
5. **Không.** Dùng tên **transition** thật, ví dụ `#start-progress`, không suy từ tên status đích.
6. Có thể time tracking chưa bật, thiếu **Log Work**, email không khớp hoặc `#time` sai cú pháp.
7. **Issue key trên chính dòng đó**, ví dụ `PAY-241 #time 30m Viết test`.
8. **Không.** Lệnh có thể ghi cùng 2 giờ vào **mỗi issue**; hãy tách và phân bổ đúng.
9. **Có.** Git và thao tác Jira là hai bước; Smart Commit action có thể thất bại riêng.
10. Chỉ khi **workflow và policy nhóm** cho phép; thường cần review/merge/release trước khi Done.
11. Git metadata có thể bị khai báo không chính xác/mạo danh; cần hạn chế push/quyền Jira hoặc tắt tính năng nếu rủi ro không chấp nhận.
12. Chuyển trạng thái bằng **Jira UI** hoặc automation/API phù hợp, đáp ứng đủ required fields và validator thay vì ép Smart Commit.

## 17. Checklist trước và sau Smart Commit

**Trước khi commit**

- [ ] Đúng Jira site, Bitbucket workspace/repository và kết nối DVCS.
- [ ] Smart Commits đang bật cho **đúng repository**.
- [ ] Issue key chuẩn, work item tồn tại và người dùng có quyền truy cập.
- [ ] Email committer khớp duy nhất với Jira user được phép.
- [ ] Time tracking bật và user có Log Work nếu dùng `#time`.
- [ ] Đã xác minh tên workflow transition và trạng thái hiện tại.
- [ ] Message có đúng cú pháp, mỗi dòng lệnh chứa issue key.
- [ ] Nội dung không chứa secret, dữ liệu nhạy cảm hoặc bình luận quá dài.
- [ ] Không vô tình tạo nhiều lệnh cho nhiều issue ngoài phạm vi.

**Sau khi push**

- [ ] Commit đã đến đúng branch/repository trên Bitbucket.
- [ ] Jira Development hiển thị commit gắn issue.
- [ ] Comment xuất hiện trong Jira Comments khi dùng `#comment`.
- [ ] Work log có thời lượng, mô tả và người ghi đúng; không bị ghi trùng.
- [ ] Jira Status/History thay đổi đúng nếu dùng transition.
- [ ] Không có lỗi email/permission/workflow hoặc đồng bộ kéo dài bất thường.
- [ ] PR review, Pipelines, branch restrictions và merge checks vẫn được tuân thủ.
- [ ] Nếu có lỗi, xử lý theo thứ tự kết nối → danh tính → quyền → cú pháp → workflow, không sửa Git history một cách thiếu kiểm soát.

## 18. Tổng kết và tài liệu tham khảo

**Smart Commits kết nối công việc Jira với hành động trong commit Git**, nhưng thành công của mỗi lệnh phụ thuộc **kết nối repo, cài đặt Smart Commits, email committer, quyền Jira và cú pháp**. Cần nhớ ba nhóm:

- **`#comment`** thêm bình luận vào Jira issue.
- **`#time`** ghi work log theo đơn vị `w/d/h/m` và có thể kèm mô tả work log.
- **`#<transition_name>`** thực hiện **workflow transition cụ thể**, chẳng hạn `#start-progress` hoặc `#resolve` khi transition có thật và được phép.

**Đừng nhầm** “commit đã liên kết với Jira”, “đã thực hiện Smart Commit”, “PR được duyệt” và “mã đã phát hành”. Chúng là các giai đoạn độc lập cần kiểm tra từng bước. Với đội nhóm yêu cầu tính toàn vẹn cao, chú ý rủi ro **giả mạo email committer** và quản trị quyền cùng chính sách Git.

**Nguồn Atlassian chính thức đã đối chiếu:**

1. [Use Smart Commits — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-commits/) — cú pháp bình luận, thời gian, chuyển trạng thái, nhiều lệnh và điều kiện email.
2. [Enable Smart Commits — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/enable-smart-commits/) — bật theo DVCS repository, AppLinks và lưu ý bảo mật về commit attribution.
3. [Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/) — kết nối workspace, Grant access, Smart Commits và DVCS accounts.
4. [Connect Jira to Bitbucket — Jira Cloud administration](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/) — các luồng kết nối từ phía Jira.
5. [Process work items with Smart Commits — Jira Software Cloud](https://support.atlassian.com/jira-software-cloud/docs/process-issues-with-smart-commits/) — cú pháp và điều kiện xử lý issue.
6. [Enable Smart Commits — Jira Cloud administration](https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/) — cài đặt cho Jira admin.
7. [Use Smart Commits — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver102/use-smart-commits-1791788147.html) — cơ chế tương ứng trên instance Data Center.
8. [Processing issues with Smart Commits — Jira Data Center](https://confluence.atlassian.com/jirasoftwareserver/processing-issues-with-smart-commits-938845602.html) — quy tắc Jira Data Center.
9. [DVCS Smart Commits not working due to User not found by email — Atlassian KB](https://support.atlassian.com/jira/kb/dvcs-smart-commits-are-not-working-due-to-user-not-found-by-email/) — chẩn đoán lỗi ánh xạ email.
10. [Git — git-commit](https://git-scm.com/docs/git-commit) và [git-log](https://git-scm.com/docs/git-log) — cú pháp commit message và metadata người tạo commit.

*Lưu ý thời điểm:* Tài liệu được đối chiếu với Atlassian và Git trong **tháng 12/2026**. Giao diện Jira (issue/work item, project/space), tên menu, workflow, quyền và cách đồng bộ có thể khác theo phiên bản/cấu hình; xác minh trên workspace/Jira site thực tế trước khi áp dụng với dữ liệu production.
