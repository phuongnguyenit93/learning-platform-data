# Sử dụng trình theo dõi công việc tích hợp khi khả dụng

Trong một repository Git, file `README.md` và tài liệu kỹ thuật giải thích dự án hoạt động ra sao, còn **trình theo dõi công việc (issue/work item tracker)** giúp nhóm ghi nhận lỗi, yêu cầu mới, việc cần làm và trạng thái xử lý. Khi hai mảng này liên kết với nhau, người quản lý có thể đi từ một Jira work item đến branch, commit, pull request (PR), kết quả kiểm thử hoặc bản triển khai liên quan; lập trình viên có thể đọc ngữ cảnh công việc ngay trong Bitbucket.

Bài học thuộc chương **Tài liệu dự án** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung hướng đến cộng tác trên Bitbucket qua workspace, repository Git, phân quyền, branch, PR và code review; đồng thời kết nối thông tin công việc với merge checks, Bitbucket Pipelines, webhook, runner và quy trình bảo mật/phát hành theo nhóm.

> **Lưu ý thời điểm bắt buộc (tháng 12/2026):** **Trình theo dõi Issues tích hợp cũ của Bitbucket Cloud đã bị Atlassian loại bỏ hoàn toàn từ ngày 20/08/2026**, bao gồm giao diện và API. Không thể làm theo các hướng dẫn cũ để bật `Issues` hoặc tạo issue native trong Cloud. Hiện nay, cách làm chính thức là **kết nối Jira với Bitbucket** và sử dụng mục **Jira work items** trong repository khi được cấu hình; hoặc dùng hệ thống công việc bên ngoài theo chính sách nhóm. Atlassian đã thông báo ngừng cho phép bật Issues/Wikis mới từ tháng 04/2026 và kết thúc hỗ trợ các tính năng cũ vào 20/08/2026. Nguồn: [Atlassian — Announcing sunset of Bitbucket Issues and Wikis](https://community.atlassian.com/forums/discussion/3193882/announcing-sunset-of-bitbucket-issues-and-wikis) và [Bitbucket Cloud changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/).

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Bitbucket Cloud Issues đã ngừng hoạt động**, **Jira work items tích hợp**, **PR tasks** và file tài liệu trong repository.
2. Xác định môi trường hiện tại có hỗ trợ xem/quản lý work items qua Bitbucket không, thay vì giả định mọi repository đều có tab Issues.
3. Mô tả cách quản trị viên liên kết **Bitbucket Cloud workspace ↔ Jira Cloud site** và cách kiểm tra quyền.
4. Dùng **Jira work items** trong giao diện repository để tìm, lọc, đọc và theo dõi công việc.
5. Tạo một Jira work item từ **bình luận PR**, khi tài khoản và tích hợp được hỗ trợ.
6. Liên kết issue key với **branch, commit, PR**, theo dõi thông tin Development, CI/build và trạng thái xử lý.
7. Giải thích điểm khác biệt trên **Bitbucket Data Center**, nơi danh sách công việc hiển thị qua tích hợp Jira chứ không phải tracker Cloud đã bị khai tử.
8. Xử lý trường hợp không có tích hợp Jira hoặc có tài liệu cũ nhắc tới Bitbucket Issues; xây quy ước theo dõi thay thế an toàn.

## 2. Hiểu đúng từ “trình theo dõi công việc tích hợp”

Trước khi thao tác, xác định bạn đang nhìn thấy loại dữ liệu nào:

| Loại | Nằm ở đâu? | Mục đích | Trạng thái vào 12/2026 |
| --- | --- | --- | --- |
| **Bitbucket Cloud native Issues** | Tab `Issues` cũ trong repository | Tracker đơn giản gắn trực tiếp với repo: báo lỗi, yêu cầu, milestone, component | **Đã bị gỡ bỏ từ 20/08/2026**; không còn UI/API |
| **Jira work items trong Bitbucket Cloud** | Tab `Jira work items` khi workspace kết nối Jira Cloud và hiển thị được bật | Xem/tìm work items, liên kết code, điều hướng sang Jira | **Được hỗ trợ khi đã kết nối** |
| **Jira issues/work items trong Data Center** | Bitbucket Data Center `Your work`, link issue key và hộp chi tiết theo cấu hình | Xem công việc Jira được gán, liên kết branch/commit/PR | **Phụ thuộc tích hợp Jira và quyền/phiên bản** |
| **Pull request tasks** | PR review trong Bitbucket | Việc cần sửa trong **quá trình review một PR** | Không thay thế backlog/ticket trong Jira |
| **Tài liệu trong Git** | `README.md`, `docs/`, Markdown và ADR | Giải thích yêu cầu, thiết kế, hướng dẫn vận hành | Không tự có workflow, assignee hay trạng thái issue |
| **Công cụ bên ngoài khác** | Tracker do tổ chức chọn | Backlog/ticket độc lập với Jira | Cần tích hợp riêng nếu muốn xem từ Bitbucket |

**Không nên gọi Jira work item là “Bitbucket native issue”.** Jira quản lý dữ liệu, workflow, permission và lịch sử work item; Bitbucket **hiển thị/liên kết** thông tin để người viết mã có ngữ cảnh.

Ví dụ, nút **Create Jira work item** trong bình luận PR không phục hồi trình Issues đã bị gỡ khỏi Bitbucket Cloud: nó **tạo work item trong một Jira site/space được chọn**, nếu người thao tác có quyền Jira.

### Bốn câu hỏi để xác định khả năng sử dụng

1. Dự án đang dùng **Bitbucket Cloud** hay **Bitbucket Data Center**?
2. Workspace/repository có **Jira Cloud/Jira Data Center được liên kết** hoặc tracker bên ngoài không?
3. Tài khoản có quyền **đọc Jira work items**, **tạo work item**, **chuyển trạng thái** hay chỉ có quyền đọc Git?
4. Trong repository có tab **Jira work items** hay liên kết issue key hay không? Nếu tab không hiện, có thể **đã bị tắt hiển thị** hoặc chưa có kết nối; đừng vội kết luận tính năng đã mất.

## 3. Dòng thời gian thay đổi Bitbucket Cloud Issues

**Tháng 04/2026:** Atlassian dừng cho phép bật mới native **Issues** và **Wikis** ở những repository chưa sử dụng hai tính năng này.

**Ngày 20/08/2026:** Atlassian thông báo **đã gỡ native Issue tracker và Wiki khỏi Bitbucket Cloud**, người dùng không còn truy cập hai tính năng qua **UI hoặc API**. API endpoints tương ứng cũng đã bị loại bỏ theo Bitbucket Cloud changelog.

**Tháng 12/2026 (thời điểm của bài):** cần dùng **Jira/Confluence** hoặc những công cụ theo dõi và lưu tài liệu khác. Các trang hướng dẫn có tiêu đề cũ như “Create a work item in Bitbucket Cloud”, “Issue tracker”, “Enable issues”, “Wiki” có thể vẫn được máy tìm kiếm hoặc sidebar tài liệu liệt kê, nhưng **không phải bằng chứng thao tác cũ vẫn hoạt động**.

### Hướng xử lý theo hiện trạng dữ liệu

| Bạn đang gặp | Có thể làm gì vào 12/2026? | Không nên làm |
| --- | --- | --- |
| Repository mới cần quản lý bug/task | Thiết lập Jira work items qua kết nối Jira, hoặc tracker được tổ chức chấp thuận | Tìm nút bật native `Issues` của Bitbucket Cloud |
| Nhóm đã **xuất dữ liệu Issues trước 20/08/2026** | Kiểm kê bản export, kiểm tra format/attachment, dùng quy trình import/migrate sang Jira | Giả định export cũ tự động đồng bộ với Jira |
| Trước đây đã migrate Issues sang Jira | Xác minh mapping issue ID, owner, status, comment và liên kết Git | Tạo lại cùng ticket gây trùng |
| Không có bản export và chỉ còn URL issue cũ | Liên hệ quản trị viên/Atlassian Support hỏi khả năng phục hồi cụ thể; kiểm tra backup riêng nếu có | Cam kết dữ liệu cũ chắc chắn khôi phục được hoặc tiếp tục gọi API đã gỡ |
| Tài liệu nội bộ chứa link `/issues/123` của Bitbucket | Xác định tài liệu gốc và mapping Jira nếu đã chuyển; cập nhật liên kết theo quy trình tài liệu | Đổi URL hàng loạt bằng phỏng đoán |

Atlassian từng khuyến nghị **export native Issues hoặc migrate sang Jira trước hạn 08/2026**. Đây **không phải** một quy trình export trực tiếp còn khả dụng sau thời điểm gỡ tính năng. Nếu cần khôi phục dữ liệu, chỉ người quản trị có quyền và nhà cung cấp mới có thể xác minh khả năng thực tế.

## 4. Kiến trúc tích hợp Jira – Bitbucket

Trong cách làm hiện hành, **Jira giữ nguồn sự thật về work items**, còn Bitbucket giữ nguồn sự thật về **Git code, PR và CI/CD**.

~~~mermaid
flowchart TD
    J["Jira Cloud: work items, assignee, status, backlog"] --> L["Tích hợp Jira ↔ Bitbucket Cloud"]
    L --> T["Tab Jira work items trong repository"]
    L --> D["Development panel trong Jira"]
    G["Bitbucket: branch, commit, PR"] --> L
    P["Bitbucket Pipelines / build / deploy"] --> L
    T --> A["Developer xem ticket, tạo branch và PR"]
    D --> M["PM/QA theo dõi mã và tiến độ"]
~~~

Ví dụ liên kết:

~~~text
Jira site      : commerce-example.atlassian.net
Jira space     : PAY
Work item      : PAY-241 - Xử lý coupon hết hạn
Bitbucket      : workspace commerce / repository checkout-api
Source branch  : feature/PAY-241-coupon-expiry
Commit message : PAY-241 feat: validate expiry of coupon
PR title       : PAY-241: xử lý mã giảm giá hết hạn
~~~

Nếu cấu hình đúng, Jira có thể hiện **branch, commits, pull requests, build và deployment** liên quan đến `PAY-241`; Bitbucket có thể hiện liên kết và chi tiết work item tại vị trí chứa issue key.

### Ranh giới trách nhiệm

- **Jira:** tạo ticket, loại work item, summary, mô tả, assignee, priority, sprint, workflow, trạng thái và phân quyền.
- **Bitbucket:** quản lý repository, commit, branch, PR, reviewer, merge checks và pipeline execution.
- **Tích hợp:** liên kết development data dựa trên **Jira issue key** cùng quyền site/repository.
- **Jira Automation/Smart Commits:** có thể chuyển trạng thái hoặc thực hiện hành động khi có cấu hình riêng; **chỉ đặt issue key trong commit không tự đảm bảo trạng thái sẽ đổi**.

Không dùng Jira status “Done” làm bằng chứng merge checks đã đạt, cũng không dùng merge PR làm bằng chứng ticket đã được QA/phát hành trừ khi quy trình có bước xác nhận tương ứng.

## 5. Kết nối Bitbucket Cloud workspace với Jira Cloud

### 5.1. Điều kiện

- Có workspace Bitbucket Cloud chứa repository muốn liên kết.
- Có Jira Cloud site và space/project tương ứng.
- Người thiết lập có **quyền workspace admin trong Bitbucket** và quyền Jira phù hợp; Atlassian khuyến nghị có **Jira admin** khi quản lý kết nối.
- Việc cấp quyền OAuth/Grant access phải theo chính sách bảo mật của tổ chức.
- Người dùng thường chỉ cần quyền phù hợp để **xem work items và repository**; họ **không cần quyền admin** chỉ để đọc task.

### 5.2. Các bước cấu hình chính thức (vai trò quản trị viên)

1. Trong Bitbucket Cloud, chọn đúng **workspace**.
2. Tại phần đầu workspace, chọn **Settings → Workspace settings**.
3. Trong **Atlassian integrations**, chọn **Jira**.
4. Chọn **Jira Cloud site** muốn liên kết rồi chọn **Connect**.
5. Theo hộp thoại của Atlassian, **Grant access** cho Jira truy cập Bitbucket workspace.
6. **Grant access** cho Bitbucket truy cập Jira site.
7. Quyết định có bật **automatic repository synchronization** và **Smart Commits** cho repository hay không (theo chính sách).
8. Chọn **OK**, kiểm tra trạng thái kết nối.
9. Ở Jira, admin có thể mở **Settings → Products/Apps → DVCS accounts** để xác nhận workspace và các repository đã được nhận diện.

Đường menu Jira Cloud có thể hiển thị khác giữa trải nghiệm mới và cũ. Chỉ dùng **tài khoản quản trị** để thay đổi liên kết; nhân viên thường không tự tạo thêm một kết nối OAuth song song khi đã có quản trị viên vận hành.

### 5.3. Việc kết nối không tự cấp tất cả quyền

Một repository private có thể được liên kết Jira, nhưng người dùng không có quyền đọc repository **không tự xem được toàn bộ mã private**. Tương tự, người có quyền đọc mã trong Bitbucket **không tự được đọc mọi Jira ticket**, nhất là ticket có issue security scheme, project hạn chế hoặc dữ liệu nhạy cảm.

Quản trị viên cần xác minh:

- **Account/site**: đúng Jira site, không liên kết nhầm môi trường thử nghiệm và production.
- **Repository scope**: đúng workspace/repository được đồng bộ.
- **Jira permissions**: Browse/View, Create work items, Edit, Transition, Assign tùy nhu cầu.
- **Bitbucket permissions**: Read/Write/Merge theo chức năng, không mặc nhiên tăng quyền chỉ để xem backlog.
- **Đường kết nối**: OAuth, app configuration, quy tắc bảo mật và các webhook/tích hợp nếu có.

## 6. Mở và sử dụng tab Jira work items trong repository Cloud

Khi đã kết nối Jira Cloud, Atlassian mô tả mục **Jira work items** xuất hiện ở thanh bên trái của repository Bitbucket Cloud.

### 6.1. Xem danh sách và lọc

1. Mở **Bitbucket Cloud → workspace → repository**.
2. Trên thanh bên, chọn **Jira work items**.
3. Chọn Jira **site/space/project** tương ứng nếu có nhiều site/space được liên kết.
4. Dùng **Search** hoặc bộ lọc **site, space và status** để tìm work item cần xử lý.
5. Mở item để xem các thông tin Jira có thể truy cập và liên kết về trang Jira gốc.
6. Trước khi bắt đầu code, kiểm tra **summary, description, acceptance criteria, priority, assignee và status** trên nguồn Jira.

Danh sách chỉ hiển thị những work items thuộc những Jira spaces được coi là **liên quan** hoặc được **liên kết thủ công** với repository. Nếu danh sách trống, cần kiểm tra cấu hình liên kết trước khi kết luận công việc không tồn tại.

### 6.2. Khi nào một Jira space được liên kết tự động?

Atlassian mô tả một Jira space có thể được coi là liên quan khi có **issue key từ space đó xuất hiện trong commit message hoặc pull request** của repository. Ví dụ:

~~~text
PAY-241 feat: validate coupon expiry
~~~

hoặc PR:

~~~text
PAY-241: bổ sung xử lý coupon hết hạn
~~~

Khi các dữ liệu Git được đồng bộ, work item key có thể trở thành liên kết và Jira space tương ứng được hiển thị trong tab. Việc đưa key vào **mỗi branch, commit, PR** giúp truy vết xuyên công cụ, nhưng một key đơn lẻ không tạo ra work item mới nếu Jira chưa có ticket đó.

### 6.3. Liên kết một Jira space thủ công

Nếu space chưa xuất hiện tự động, người quản trị có thể:

1. Trong repository, mở **Jira work items**.
2. Chọn **biểu tượng thư mục** ở góc trên vùng danh sách.
3. Chọn **Manage linked spaces**.
4. Chọn Jira space phù hợp trong danh sách và chọn **Link space**.
5. Trở lại bộ lọc **Linked Jira Spaces** để kiểm tra.

Để hủy liên kết, mở lại **Manage linked spaces** và chọn **Unlink** tại space tương ứng. Người chỉ có quyền đọc không nên được yêu cầu tự chỉnh cấu hình liên kết; thao tác này cần quyền quản trị được Atlassian mô tả.

**Link/Unlink một space trên repository không đồng nghĩa xóa Jira space hoặc xóa các work items gốc.**

### 6.4. Khi tab Jira work items không xuất hiện

Có ít nhất ba khả năng:

- Chưa kết nối Jira Cloud site với workspace Bitbucket.
- Tùy chọn **Show Jira work items tab on the repositories navigation** đã được **tắt** ở **Workspace settings → Atlassian integrations → Jira**.
- Người dùng/thiết lập hiện tại không có quyền hoặc khả năng tương ứng; giao diện cũng có thể thay đổi.

Theo Atlassian, **tắt tab** chỉ ẩn mục điều hướng; **không ngắt kết nối Jira ↔ Bitbucket**. Liên kết issue key ở những nơi khác vẫn có thể hoạt động. Vì vậy đừng “Disconnect” site để thử khắc phục việc chỉ thiếu tab.

## 7. Tạo Jira work item từ bình luận pull request

Đây là cách **theo dõi công việc phát sinh ngay khi review code** mà vẫn giữ ticket chính trong Jira, thay vì cố dùng native Bitbucket Issues đã ngừng.

### 7.1. Khi nào phù hợp?

Trong PR `PAY-241`, reviewer phát hiện:

- Thiếu kiểm thử trường hợp coupon đã hết hạn.
- Cần bổ sung log an toàn không tiết lộ dữ liệu thanh toán.
- Một lỗi UI độc lập cần đưa vào backlog sprint sau.

Nếu vấn đề là **blocking review task** cần sửa **ngay trong PR**, có thể tạo **PR task**. Nếu cần người phụ trách, độ ưu tiên, sprint, theo dõi liên repository hoặc bàn giao QA, hãy tạo **Jira work item**.

### 7.2. Các bước UI Cloud

1. Đảm bảo repository/workspace có **Jira site được kết nối**.
2. Đảm bảo tài khoản có quyền **xem và tạo** work items trong Jira space đích.
3. Mở **repository → Pull requests → PR cần review**.
4. Viết **comment** mô tả lỗi hoặc mở một comment đã có.
5. Trong menu/tùy chọn của comment, chọn **Create Jira work item**.
6. Chọn **work item type** (ví dụ Bug/Task), Jira **site** và **space/project**.
7. Điền/kiểm tra summary, description và các trường Jira mà giao diện yêu cầu, rồi chọn **Create**.
8. Xác nhận **issue key và title** xuất hiện bên dưới comment.
9. Mở Jira work item để bổ sung **assignee, priority, label, sprint, acceptance criteria** hoặc trường bắt buộc theo workflow.

Khả năng Create Jira work item trong comment PR **phụ thuộc quyền “see and create”, kết nối và giao diện hiện hành**. Không tất cả repository/nhân viên đều thấy hành động này. Cũng không nhầm với nút **Create task** trong review; task có vòng đời review, không phải một Jira Bug.

### 7.3. Mẫu nội dung work item phát sinh từ PR

~~~text
Jira space : PAY
Type       : Bug
Summary    : Coupon hết hạn vẫn giảm giá khi cache stale
Description:
  Bối cảnh: PR #42, commit <SHA thật>.
  Bước tái hiện:
    1. Tạo coupon có expiresAt ở thời điểm trước hiện tại.
    2. Lưu coupon vào cache.
    3. Gửi request thanh toán có mã coupon đó.
  Hiện tại: hệ thống vẫn áp dụng discount.
  Mong đợi: từ chối coupon hết hạn, trả lỗi hợp đồng API.
Acceptance criteria:
  - Có unit/integration test tái hiện lỗi.
  - Không log token hoặc dữ liệu thanh toán nhạy cảm.
  - Kiểm thử hồi quy thành công trước merge/release.
Liên kết: PR #42 và file/line liên quan.
~~~

Mẫu này cần điền thông tin thật; không copy thông tin nhạy cảm hay dữ liệu khách hàng sản xuất vào comment Jira. Với issue được tạo từ PR, vẫn cần kiểm tra **trùng lặp** trước khi tạo ticket mới nếu lỗi đã có trong backlog.

## 8. Theo dõi công việc từ branch, commit và PR

### 8.1. Quy tắc ghi Jira issue key

Để liên kết thay đổi mã:

~~~text
Branch: feature/PAY-241-coupon-expiry
Commit: PAY-241 feat: reject expired coupons
PR: PAY-241: validate coupon expiry before checkout
~~~

Sau khi Jira và Bitbucket đồng bộ, mã key `PAY-241` cho phép điều hướng giữa **work item** và **đối tượng phát triển**. Không cần cấu hình Smart Commits chỉ để đặt issue key trong tên branch/commit/PR; Smart Commits là khả năng **thêm hành động trong commit message** nếu quản trị viên bật riêng.

**Không đặt token, dữ liệu cá nhân, bí mật thanh toán hoặc nội dung khách hàng vào tên branch/commit/PR** vì những dữ liệu này có thể hiển thị trong lịch sử Git, sự kiện webhook, log CI và liên kết Jira.

### 8.2. Ví dụ Git CLI từ work item

Trong một bản clone đã có quyền, branch `main` và remote `origin`:

~~~bash
# Kiểm tra repo đúng và có thay đổi chưa commit không
git remote -v
git status --short --branch

# Cập nhật dữ liệu remote
git fetch origin

# Tạo branch mới từ trạng thái main trên remote
git switch -c feature/PAY-241-coupon-expiry origin/main

# Sửa file thật bằng editor trước khi stage/commit
git status --short
git add src/discount.ts tests/discount.test.ts
git diff --cached
git commit -m "PAY-241 feat: reject expired coupons"

# Đẩy branch lên Bitbucket để hệ thống tích hợp nhận diện
git push -u origin feature/PAY-241-coupon-expiry
~~~

Các đường dẫn chỉ mang tính minh họa; lệnh `git add` yêu cầu file tồn tại. Không chạy lại `git switch -c` khi branch đã tồn tại; kiểm tra `git branch -a` và chuyển sang branch phù hợp.

Lệnh `git commit`/`git push` không tự tạo ticket Jira mới. Ticket `PAY-241` phải tồn tại trong đúng Jira site/space và kết nối có quyền đồng bộ.

### 8.3. Xác minh liên kết Development

**Trên Bitbucket:**

1. Mở **Branches** hoặc **Commits**, chọn branch/commit có key `PAY-241`.
2. Kiểm tra issue key hiển thị thành liên kết.
3. Mở PR và kiểm tra tên, mô tả, diff và phần linked Jira work items nếu giao diện có.

**Trên Jira:**

1. Mở `PAY-241`.
2. Xem vùng **Development**: branch, commit, PR và build/deployment nếu đã tích hợp.
3. Kiểm tra đúng repository, commit SHA và PR source/destination; không chỉ nhìn số lượng.
4. Nếu trống, kiểm tra thời gian đồng bộ, permission **View development tools** và kết nối.

### 8.4. Phân biệt linked item và công việc được hoàn thành

| Dấu hiệu | Có thể kết luận | Không thể kết luận |
| --- | --- | --- |
| Issue key xuất hiện trong commit | Commit có tham chiếu work item | Công việc đã Done |
| Jira Development hiện PR | PR có liên kết với work item | PR đã Approve/Merge |
| PR có một approval | Một reviewer đã duyệt | Merge checks đã đạt |
| Pipelines build thành công | Job tương ứng thành công trên SHA đó | Mọi requirement/QA đều đạt |
| PR đã merge | Thay đổi đã được tích hợp vào nhánh đích | Đã deploy production |
| Jira status = Done | Work item đã được chuyển trạng thái | Tự động chứng minh branch/PR/build đạt |

**Theo dõi công việc tích hợp giúp nhìn thấy dấu vết phát triển**, không thay thế công việc kiểm chứng chất lượng hay quyền merge.

## 9. Cập nhật Jira work item trong quá trình merge PR

Bitbucket Cloud hỗ trợ tùy chọn **Transition Jira work items during a pull request merge** khi kết nối Jira. Đây là cách cập nhật workflow gắn với thời điểm merge, khác với việc đẩy commit chứa Smart Commit.

### Cách sử dụng khi được hỗ trợ

1. Mở PR đã liên kết với ít nhất một Jira work item key.
2. Kiểm tra reviewer approvals, task chưa giải quyết, Pipelines/build và merge checks.
3. Khi PR đã đủ điều kiện, người có quyền chọn **Merge**.
4. Trong màn hình merge, nếu Jira work items liên quan xuất hiện, chọn work item và **workflow transition** hợp lệ muốn thực hiện.
5. Xem lại các lựa chọn rồi xác nhận **Merge**.
6. Kiểm tra PR thực sự **Merged** và Jira **History/Status** ghi nhận chuyển trạng thái đúng.

**Giới hạn:** giao diện chỉ đưa ra những **transition** được workflow cho phép, không phải bất kỳ tên status đích nào. Atlassian nêu các transition đòi **điền trường trên màn hình** không được hỗ trợ ở thao tác merge này. Nếu cần nhập các trường bắt buộc, chuyển trạng thái trực tiếp ở Jira hoặc theo automation chính thức.

Không chọn chuyển Jira sang **Done** nếu nhóm phân biệt **merge, release, triển khai và QA acceptance**. Có thể chỉ chuyển sang trạng thái **Ready for QA** hoặc **In Review** nếu workflow và chính sách phù hợp.

## 10. Kết nối công việc với Bitbucket Pipelines và deployment

Jira–Bitbucket integration có thể hiển thị **build/deployment information** từ Bitbucket Pipelines trong Jira work item, phục vụ theo dõi tiến độ và phát hành.

### 10.1. Ví dụ pipeline kiểm tra PR

Giả sử repository Node.js có `package-lock.json` và script `npm test`:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          script:
            - npm ci
            - npm test
~~~

Đây chỉ là **mẫu minh họa**, cần kích hoạt Pipelines và có cấu hình project thật tương ứng. Pipeline xanh trên một commit không tự chuyển Jira status và không tự cho phép merge nếu còn **branch restrictions, reviewer yêu cầu sửa hoặc merge checks** chưa đạt.

### 10.2. Vai trò runner, webhook và CI bên ngoài

- **Self-hosted runner:** nơi thực thi bước Pipelines đã cấu hình; runner không phải tracker Jira và không tự quyết định ticket Done.
- **Webhook:** gửi sự kiện push/PR/build cho hệ thống bên ngoài; không đồng nhất với Jira work item data sync.
- **Jenkins/Bamboo:** có thể báo build status và được tích hợp nếu cấu hình đúng. Phải kiểm tra build gắn với **commit SHA** của PR.
- **Jira Automation:** có thể chuyển trạng thái theo PR merged, branch created hoặc build/deploy event; phải kiểm soát quy tắc không gây cập nhật trùng/đảo trạng thái.

**Không trao token production cho mọi PR test job chỉ để tracker cập nhật được.** Quyền API, secret và deployment environments cần tách theo nguyên tắc least privilege.

## 11. Khi nào có thể tạo Jira work item trực tiếp từ kết quả test?

Atlassian cũng có hướng dẫn **Create Jira work items directly from a test** cho các repository có giao diện **Tests** được cung cấp:

1. Workspace Bitbucket phải được kết nối với ít nhất một Jira site.
2. Người dùng cần quyền tạo work item trong Jira space đích.
3. Trong repository, chọn **Tests** (khi tính năng này hiện hữu trên workspace/gói đang dùng).
4. Chọn menu **Actions (…) → Create Jira work item**, hoặc mở một test cụ thể rồi chọn hành động tương ứng.
5. Điền loại, mô tả, priority và các trường Jira cần thiết; chọn **Create**.
6. Kiểm tra work item mới được liên kết với kết quả test; dùng liên kết trở về Jira để theo dõi.

**Không giả định mọi repository Cloud đều có tab Tests**: khả năng này phụ thuộc rollout/tính năng Pipelines và gói tại thời điểm sử dụng. Nếu không có, tạo Jira ticket trực tiếp trên Jira site vẫn là lựa chọn hợp lệ.

## 12. Bitbucket Data Center: xem công việc Jira khi có tích hợp

**Bitbucket Data Center** là sản phẩm khác Cloud, được triển khai theo instance/project/repository do tổ chức quản lý. Tài liệu Atlassian Data Center mô tả **Jira integration**, không phải quay lại sử dụng native Cloud Issues đã bị loại bỏ.

### 12.1. Các chức năng thường có khi Data Center được kết nối Jira

- Trên trang **Your work** của Bitbucket Data Center, có thể thấy **những Jira issues đang được gán cho bạn** (theo kết nối, quyền và bản quyền Data Center).
- Mở issue key để xem chi tiết Jira và có thể tạo branch từ item.
- Những key đặt trong **branch, commit, PR** được chuyển thành liên kết tới Jira.
- Jira issue hiển thị development data tương ứng: commit, branch, PR và thông tin khác.
- Admin có thể dùng **commit checker for Jira issues** để yêu cầu commit message phải chứa issue key đúng quy tắc.

### 12.2. Chuẩn bị và thao tác

1. Quản trị viên liên kết Bitbucket Data Center với Jira (Data Center/Cloud) theo hướng dẫn **Application Links/OAuth** tương ứng cho phiên bản instance.
2. Người dùng đăng nhập Bitbucket Data Center và mở **Your work**.
3. Nếu danh sách Jira issues xuất hiện, lọc/chọn item được gán, mở nội dung hoặc tạo branch từ menu hành động.
4. Trong repository, mở commit/PR có key như `PAY-241`, chọn liên kết để xem Jira issue.
5. Nếu trang Your work không có Jira issues, kiểm tra kết nối, licensing, quyền người dùng và phiên bản, không áp dụng nguyên đường dẫn UI của Cloud.

Một số chức năng cần **Data Center license** theo tài liệu Atlassian. Jira work item vẫn được Jira quản lý; việc xem trong Bitbucket không tự đồng nghĩa cấp quyền sửa/transition ticket.

### 12.3. So sánh nhanh

| Nội dung | Bitbucket Cloud 12/2026 | Bitbucket Data Center |
| --- | --- | --- |
| Native issue tracker của Bitbucket | **Đã xóa UI và API** | Không suy ra tồn tại từ tài liệu Cloud cũ; ưu tiên Jira integration |
| Danh sách issue trong giao diện Bitbucket | **Jira work items** khi Cloud workspace liên kết Jira | **Your work → assigned Jira issues** khi kết nối/phiên bản hỗ trợ |
| Mối liên hệ key với code | Branch, commit, PR title | Branch, commit, PR |
| Tạo Jira issue từ PR comment | Có trong Cloud khi tài khoản có quyền | Xác minh chức năng theo phiên bản/tích hợp tại instance |
| Quản trị kết nối | Workspace settings → Atlassian integrations → Jira | Application Links/OAuth và cấu hình instance |
| API tạo/sửa issue | **Jira REST API**, không dùng Bitbucket Issues API đã bị gỡ | **Jira API** theo phiên bản/site và permissions |

## 13. Nếu không có Jira hoặc không thấy tính năng tích hợp

Không phải tổ chức nào dùng Bitbucket cũng có Jira. Bài học được đặt tên “**khi khả dụng**” vì vậy cần đưa ra **phương án dự phòng**, không ép người dùng bật một tính năng không có.

### Phương án A — Tổ chức có tracker khác

Ví dụ tổ chức dùng Azure Boards, Linear, YouTrack hoặc service nội bộ:

- Dùng hệ thống được tổ chức phê duyệt làm **nguồn sự thật về ticket**.
- Quy định **issue ID** trong tên branch, commit và PR (ví dụ `TASK-412`), kèm liên kết đầy đủ trong PR description.
- Nếu cần đồng bộ tự động, sử dụng tích hợp chính thức/webhook/API được bảo mật.
- Không giả định Bitbucket sẽ biến mọi ID của tracker khác thành Jira smart link.
- Kiểm tra quyền riêng của tracker và Bitbucket trước khi đưa URL private vào tài liệu.

### Phương án B — Nhóm nhỏ chưa có tracker

Có thể bắt đầu với **một bảng backlog có chủ sở hữu rõ**, ví dụ trong hệ thống dự án đã được duyệt. File `TODO.md` hoặc issue list ở tài liệu version-controlled có thể ghi:

~~~markdown
| ID | Tiêu đề | Người phụ trách | Ưu tiên | Trạng thái | Liên kết PR |
| --- | --- | --- | --- | --- | --- |
| TASK-001 | Thêm validation coupon | Dev A | High | In Progress | PR #42 |
| TASK-002 | Viết integration test | Dev B | Medium | To Do | - |
~~~

Đây **không phải tracker tích hợp**: không có tự động phân quyền, bình luận, lịch sử workflow, SLA hay đồng bộ development information. Nếu quy mô hoặc yêu cầu truy vết lớn hơn, nên chọn Jira hoặc tracker phù hợp.

### Phương án C — Muốn dùng Jira nhưng thiếu quyền

Người dùng thông thường có thể:

1. Liên hệ **workspace admin/Jira admin** để hỏi Jira site đã được kết nối chưa.
2. Nêu rõ repository, Jira space và nhu cầu (chỉ xem, tạo ticket, transition, tích hợp CI).
3. Yêu cầu **quyền tối thiểu** cần thiết thay vì quyền Admin.
4. Trong lúc chưa kết nối, ghi **issue URL/Jira key** vào PR description theo policy, vẫn thực hiện review/CI bình thường.
5. Khi kết nối hoàn tất, kiểm tra việc đồng bộ Development, không tự tạo lại ticket đã tồn tại.

## 14. Viết tài liệu dự án để không phụ thuộc tính năng đã bị gỡ

Vì bài nằm trong chương **Tài liệu dự án**, tracker và tài liệu nên bổ trợ nhau. Các trang `README.md` và `docs/CONTRIBUTING.md` có thể mô tả nơi báo lỗi, quy trình ticket → branch → PR → review → merge. Không nên để hướng dẫn kiểu “Click Issues tab trong Bitbucket Cloud” tồn tại như thể vẫn đúng năm 2026.

### Mẫu mục “Báo lỗi và theo dõi công việc” cho README

~~~markdown
## Báo lỗi và yêu cầu tính năng

Nhóm quản lý công việc ở Jira space PAY.
Không tạo issue tại tab Issues cũ của Bitbucket Cloud vì tính năng đã ngừng.

1. Tìm ticket trùng trong Jira trước khi tạo mới.
2. Với lỗi mới, chọn Bug và ghi steps to reproduce,
   expected/actual result, môi trường và bằng chứng đã loại bỏ secret.
3. Gắn Jira key vào tên branch, commit và tiêu đề pull request.
4. PR phải qua code review, CI và merge checks của repository.
5. Chỉ chuyển ticket Done theo quy trình QA/release được phê duyệt.

Mẫu branch: feature/PAY-241-coupon-expiry
Mẫu commit: PAY-241 feat: reject expired coupon
~~~

**Đây chỉ là mẫu học tập, không ghi vào một README thật nếu chưa được ủy quyền.** Chủ sở hữu dự án có thể chọn hệ thống khác Jira nhưng phải cập nhật link/nhãn theo thực tế.

### Quy tắc tài liệu khi migration từ Bitbucket Issues

Nếu trước đây tài liệu trỏ tới `https://bitbucket.org/<workspace>/<repo>/issues/<id>`:

1. Kiểm kê **những link bị ảnh hưởng** trong tài liệu đang sở hữu.
2. Tìm mapping **old issue ID → Jira issue key** từ bảng migrate/export đã được xác nhận.
3. Chỉ sửa sang Jira URL khi mapping đáng tin cậy.
4. Với link không còn dữ liệu, ghi “link lịch sử không truy cập được” và chủ sở hữu cần xác minh.
5. Kiểm tra quyền xem ticket Jira; việc đổi URL không giải quyết quyền truy cập.
6. Giữ log migration theo quy trình quản lý thay đổi, không tạo bản sao ticket chỉ từ tiêu đề link cũ.

Không sử dụng Bitbucket native Issues REST API để thực hiện migration mới sau 20/08/2026: Atlassian đã gỡ các endpoints tương ứng.

## 15. Bảo mật, quyền truy cập và tính chính xác dữ liệu

### 15.1. Theo nguyên tắc quyền tối thiểu

| Vai trò | Bitbucket | Jira | Nên giới hạn |
| --- | --- | --- | --- |
| Người đọc tài liệu/mã | Read repo nếu private | Browse/View công việc liên quan | Không tự cấp Write/Admin |
| Lập trình viên | Write feature branch theo quyền, tạo PR | Xem/cập nhật issue được giao | Không mặc nhiên merge vào main |
| Reviewer | Quyền xem PR/approve theo sản phẩm | Xem ticket, điều kiện chấp nhận | Không dùng quyền Jira Admin chỉ để comment code |
| QA | Xem PR/build và artifact phù hợp | Tạo Bug, cập nhật test status | Không để lộ dữ liệu khách hàng trong ticket |
| Jira/Bitbucket admin | Cấu hình tích hợp và quyền | Quản lý Jira site, permission schemes | Chỉ các quản trị viên được ủy quyền |
| CI bot | Scopes giới hạn cho pipeline/status | Tích hợp nếu được phê duyệt | Không cấp token production vào PR không tin cậy |

**Không mặc định rằng vì ai đó thấy issue key trên commit thì họ được đọc toàn bộ Jira work item.** Liên kết có thể hiển thị còn nội dung bị bảo vệ bởi permissions.

### 15.2. Giảm lộ dữ liệu nhạy cảm

- Không đưa mật khẩu, token, secret, dữ liệu khách hàng, thông tin nội bộ nhạy cảm vào issue title, branch name, commit message hoặc PR comment.
- Với Bug, dùng dữ liệu **đã ẩn danh/masked**, log được làm sạch và quyền truy cập đính kèm hợp lệ.
- Tránh cấu hình webhook Jira/Bitbucket bắn toàn bộ payload sang kênh chat công khai mà không lọc trường.
- Với CI build và deployment, chỉ gắn link/metadata cần thiết; không truyền credentials vào các trường mô tả work item.
- Nếu phát hiện secret trong Git history, thực hiện rotate/revoke theo quy trình; xóa trong commit mới không đủ bảo vệ.

### 15.3. Không tự đồng bộ ticket dựa trên dấu hiệu mơ hồ

Một bot thấy PR title có `PAY-241` không nên tự:

- Đánh dấu Jira item **Done** ngay khi PR được tạo.
- Cấp approval thay reviewer thật.
- Merge PR khi Pipelines fail.
- Triển khai production vì issue status đã đổi.

Mọi tự động hóa cần trigger, quyền, điều kiện kiểm tra và cơ chế xử lý trùng lặp rõ ràng. Nếu dùng webhook, đối chiếu trạng thái hiện tại bằng API trước hành động quan trọng, tránh dựa vào một thông báo cũ hoặc tới trễ.

## 16. Bài thực hành: tạo Bug từ code review và truy vết tới Jira

**Bối cảnh giả lập:** Nhóm `commerce` có repository private `checkout-api` trên Bitbucket Cloud. Workspace đã liên kết Jira Cloud site có space `PAY`; nhóm bật tab **Jira work items**. PR `#42` sửa lỗi coupon hết hạn, nhưng reviewer phát hiện thêm vấn đề về cache.

### Bước A — Tìm ticket trước khi tạo

1. Trong repository, mở **Jira work items**.
2. Chọn đúng Jira site/space `PAY`, lọc **status** phù hợp.
3. Tìm “coupon cache”, “expired coupon” hoặc key có liên quan.
4. Nếu đã có Bug tương đương, **liên kết/đối chiếu ticket hiện có** thay vì tạo bản sao.
5. Nếu chưa có, thực hiện bước B.

### Bước B — Tạo work item từ PR comment

1. Mở PR `#42`, đọc diff tại phần cache.
2. Để comment:

~~~text
Khi coupon hết hạn nhưng cache chưa refresh, API vẫn áp dụng giảm giá.
Cần regression test và làm rõ chiến lược invalidation.
~~~

3. Chọn **Create Jira work item** từ comment (nếu được hỗ trợ).
4. Chọn **Bug**, Jira space `PAY`, điền summary/steps/expected/actual.
5. Xác nhận Jira tạo key mới, ví dụ `PAY-318` (chỉ minh họa).
6. Mở `PAY-318`, phân công người xử lý, ưu tiên và acceptance criteria.

### Bước C — Liên kết mã với ticket mới

Người xử lý tạo branch mới từ base được nhóm phê duyệt:

~~~bash
git fetch origin
git switch -c bugfix/PAY-318-coupon-cache origin/main

# Sửa mã và viết test trong repo thực tế
git status --short
git add src/discount.ts tests/discount.test.ts
git diff --cached
git commit -m "PAY-318 fix: invalidate expired coupon cache"
git push -u origin bugfix/PAY-318-coupon-cache
~~~

Sau đó mở PR `PAY-318: loại bỏ coupon hết hạn khỏi cache` vào `main`. Reviewer đọc diff và Bitbucket Pipelines; người có quyền merge xử lý merge checks.

### Bước D — Xác minh từ Jira

Mở `PAY-318` trong Jira:

| Mục cần kiểm tra | Kết quả mong muốn |
| --- | --- |
| Summary và description | Bug mô tả rõ expected/actual |
| Người phụ trách | Đúng developer được giao |
| Development → branch | `bugfix/PAY-318-coupon-cache` |
| Development → commit | Có SHA commit cùng key |
| Development → PR | Có PR mới trỏ tới `main` |
| Builds/Deployment | Có status khi Pipelines/tích hợp hỗ trợ |
| Workflow | Chuyển status có chủ đích, không tự Done trước QA |

**Tiêu chí đạt:** người học xác định được **Jira là nguồn dữ liệu work item**, Bitbucket là nguồn dữ liệu Git/PR và không tìm cách bật native Issues. Không cần thực hiện thao tác trên repository thật để chứng minh bài học nếu chưa được cấp quyền.

## 17. Chẩn đoán tình huống không sử dụng được tracker tích hợp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tài liệu cũ bảo vào tab `Issues` nhưng không thấy | **Native Bitbucket Cloud Issues đã bị gỡ 20/08/2026** | Dùng Jira hoặc tracker mới; cập nhật tài liệu cũ |
| API `/issues` của Bitbucket Cloud không hoạt động | Endpoint native Issues đã bị loại bỏ | Không viết integration mới dựa vào API cũ; dùng Jira API theo quyền |
| Không thấy `Jira work items` | Chưa kết nối Jira hoặc toggle hiển thị tab đã tắt | Kiểm tra Workspace settings → Jira, hỏi admin |
| Có tab Jira nhưng danh sách trống | Chưa có space liên quan, chưa link thủ công, key chưa đồng bộ hoặc filter sai | Kiểm tra linked spaces, site/space/status filter và đồng bộ |
| Không thấy Jira space cần dùng | Repository chưa liên kết space | Admin dùng **Manage linked spaces → Link space** |
| Issue key trong commit không thành link | Sai key, thiếu tích hợp, repository chưa đồng bộ hoặc quyền thiếu | Kiểm tra Jira issue, kết nối và thời gian đồng bộ |
| Link key mở Jira nhưng không xem được item | Jira permission/security scheme hạn chế | Nhờ Jira admin kiểm tra Browse/View và issue security |
| Có thể đọc PR nhưng không thấy Create Jira work item | Thiếu kết nối, thiếu quyền create hoặc UI tính năng không hiện | Kiểm tra quyền “see and create”, dùng Jira UI trực tiếp |
| Tạo work item từ PR comment bị lỗi | Jira yêu cầu trường bắt buộc, site/space sai, quyền không đủ | Mở Jira tạo trực tiếp, nhập trường bắt buộc và link PR |
| Jira Development không thấy branch/PR | Sai issue key, chưa push, đồng bộ chậm hoặc thiếu View development tools | Xác minh Git SHA, kết nối, quyền và refresh theo admin |
| Jira status không tự đổi khi PR merge | Chưa bật/cấu hình transition, workflow không hợp lệ | Kiểm tra Jira automation hoặc transition khi merge |
| Jira chuyển Done dù chưa release | Rule automation quá rộng hoặc transition bị dùng sớm | Sửa rule/policy, tách merge khỏi release/QA acceptance |
| Không có `Tests` tab | Tính năng chưa khả dụng trong workspace/gói | Tạo Bug ở Jira hoặc từ PR comment nếu có |
| Thấy công việc của Jira site sai | Workspace kết nối nhầm site hoặc chọn filter sai | Admin xác minh integration, người dùng kiểm tra site/space |
| Jira issue bị tạo trùng | Chưa tìm ticket cũ trước khi tạo mới | Hợp nhất/liên kết ticket theo policy, cải thiện quy trình tìm kiếm |
| URL Bitbucket Issues cũ không còn nội dung | Legacy tracker bị loại bỏ, không có redirect/mapping | Tìm export/migration, hỏi admin/support; không đoán dữ liệu |
| Dữ liệu nhạy cảm xuất hiện trong issue | Comment/log/attachment không được làm sạch | Hạn chế quyền, xóa/che theo chính sách, xử lý incident nếu cần |

### Quy trình gỡ lỗi theo thứ tự

1. **Xác nhận nền tảng và thời điểm:** Cloud 2026 không còn native Issues; Data Center có Jira integration riêng.
2. **Xác nhận kết nối:** đúng workspace, Jira site, repository và liên kết space.
3. **Xác nhận hiển thị:** tab Jira work items có bị tắt không? Filter có chọn đúng site/space/status?
4. **Xác nhận quyền:** người dùng được Browse/Create Jira item, View development tools và Read repo theo nhu cầu?
5. **Xác nhận tham chiếu:** key Jira trong branch/commit/PR có đúng, commit đã push lên Bitbucket?
6. **Xác nhận đồng bộ:** DVCS accounts/webhook/tích hợp hoạt động, Jira Development cập nhật?
7. **Xác nhận workflow:** tự động chuyển trạng thái có hợp lệ/được phê duyệt và không ghi trùng?
8. **Ghi nhận kết quả:** tạo báo cáo ngắn kèm ticket, repo, SHA, thời gian và bằng chứng không nhạy cảm.

## 18. Câu hỏi tự kiểm tra

1. **Vào 12/2026 có thể bật lại Bitbucket Cloud native Issues không?** Không. Atlassian đã gỡ giao diện/API từ 20/08/2026.
2. **Mục Jira work items nằm trong Bitbucket có phải issue database native mới không?** Không. Jira quản lý work items; Bitbucket hiển thị và liên kết.
3. **Điều kiện để tab Jira work items xuất hiện?** Workspace được kết nối Jira Cloud, hiển thị tab được bật và người dùng có khả năng/quyền tương ứng.
4. **Tab Jira work items tắt có nghĩa Jira bị ngắt kết nối không?** Không; theo Atlassian, toggle ẩn tab không disconnect site.
5. **Khi nào một Jira space tự trở nên liên quan với repository?** Khi issue key trong space xuất hiện trong commit hoặc PR được liên kết/đồng bộ.
6. **Ai có thể tạo Jira work item từ PR comment?** Người có quyền xem/tạo item trong Jira space được kết nối và giao diện hỗ trợ.
7. **PR task có thay thế Jira Bug không?** Không; task phục vụ review PR, Bug phục vụ backlog/workflow của Jira.
8. **Đặt `PAY-241` trong commit có tự tạo issue Jira không?** Không. Ticket phải tồn tại; key chỉ là tham chiếu/liên kết.
9. **Build xanh có đồng nghĩa ticket được QA approve không?** Không. CI và QA/acceptance là các điều kiện khác nhau.
10. **Bitbucket Data Center có mục công việc nào được Atlassian mô tả?** `Your work` với Jira issues được gán nếu tích hợp và bản quyền/quyền hỗ trợ.
11. **Nếu chỉ còn link native Issues cũ, có thể export qua REST API Bitbucket 2026 không?** Không; cần tìm export/migration có sẵn hoặc hỏi admin/Support.
12. **Khi tạo Jira Bug từ PR, nên làm gì trước tiên?** Tìm ticket trùng, xác minh quyền và thu thập bằng chứng đã loại bỏ dữ liệu nhạy cảm.

## 19. Checklist và tài liệu tham khảo

**Checklist thao tác**

- [ ] Xác định Cloud hay Data Center; không nhầm native tracker cũ với Jira.
- [ ] Không cố bật native Issues trong Bitbucket Cloud sau 20/08/2026.
- [ ] Jira Cloud site và Bitbucket workspace được kết nối đúng.
- [ ] Chỉ admin có quyền phù hợp thực hiện Grant access/Link space.
- [ ] Tab Jira work items được bật khi nhóm cần sử dụng.
- [ ] Search/site/space/status filters và linked spaces chính xác.
- [ ] Người dùng có quyền Jira Browse/Create/Transition cần thiết và quyền Git tương ứng.
- [ ] Trước khi tạo ticket, đã tìm work item trùng.
- [ ] Issue key xuất hiện đúng trong branch/commit/PR.
- [ ] Jira Development nhận đúng branch/commit/PR/build/deployment khi có tích hợp.
- [ ] PR vẫn qua code review, merge checks và CI trước merge.
- [ ] Chỉ chuyển Jira status theo workflow/QA/release policy.
- [ ] Không để secret, dữ liệu nhạy cảm trong ticket, comment, commit và CI logs.
- [ ] Tài liệu nội bộ cũ tham chiếu `/issues/` được xử lý bằng mapping đã xác minh.

**Tài liệu Atlassian chính thức và tài liệu kỹ thuật:**

1. [Atlassian Community — Announcing sunset of Bitbucket Issues and Wikis (cập nhật 20/08/2026)](https://community.atlassian.com/forums/discussion/3193882/announcing-sunset-of-bitbucket-issues-and-wikis) — ngày ngừng, loại bỏ UI/API và hướng chuyển sang Jira/Confluence.
2. [Atlassian Developer — Bitbucket Cloud changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/) — xác nhận gỡ native Issue tracker API vào **20/08/2026**.
3. [Atlassian — Integrate Bitbucket and Jira](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-cloud-and-jira-together/) — tổng quan liên kết work items với code.
4. [Atlassian — Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/) — Workspace settings, Grant access và DVCS accounts.
5. [Atlassian — Use Jira Cloud spaces in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-jira-software-projects-in-bitbucket/) — tab Jira work items, lọc, Manage linked spaces và toggle ẩn tab.
6. [Atlassian — Create Jira work items from Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/create-a-jira-issue-within-a-pull-request/) — tạo work item từ PR comment.
7. [Atlassian — Transition Jira work items during a pull request merge](https://support.atlassian.com/bitbucket-cloud/docs/transition-jira-issues-during-a-pull-request-merge/) — chuyển Jira status khi merge nếu workflow cho phép.
8. [Atlassian — Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/) — xem Development và issue key trong các đối tượng Git.
9. [Atlassian — Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/) — dùng issue key và quyền xem development.
10. [Atlassian — Integrate Jira and Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/integrate-jira-and-pipelines/) — hiển thị build/deployment theo Jira work item.
11. [Atlassian — Create Jira work items directly from a test](https://support.atlassian.com/bitbucket-cloud/docs/create-jira-work-items-directly-from-a-test/) — áp dụng nếu trang Tests được bật.
12. [Atlassian — Jira integration, Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html) — Your work, issue key, branch/PR và commit checker.

*Lưu ý phiên bản:* Bài được viết theo khả năng sản phẩm và tài liệu Atlassian kiểm tra **tháng 12/2026**. Các tài liệu cũ trên Internet có thể còn mô tả Bitbucket Cloud native Issues đã bị gỡ; khả năng của Jira work items, Tests, giao diện liên kết và phân quyền còn phụ thuộc gói/phiên bản/tổ chức. Luôn kiểm tra hệ thống thực tế và chính sách dữ liệu trước khi áp dụng vào môi trường sản xuất.
