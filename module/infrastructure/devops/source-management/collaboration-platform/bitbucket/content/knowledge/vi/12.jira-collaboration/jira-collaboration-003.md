# Tạo nhánh và theo dõi hoạt động phát triển từ công việc Jira

> **Mô-đun:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển qua workspace, Git repository, phân quyền, branch, pull request và code review; kết hợp merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Jira và cộng tác  
> **Phạm vi:** **Jira Cloud** kết nối **Bitbucket Cloud**. Trong giao diện Jira mới, "issue" thường được gọi là **work item** (công việc) và "project" có thể được gọi là **space** (không gian). Bài dùng đồng thời các thuật ngữ này để người học nhận diện được giao diện; không áp dụng máy móc cho Jira/Bitbucket Data Center.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả luồng từ **công việc Jira → nhánh Git → commit → pull request (PR) → build → triển khai** và giới hạn của việc tự động liên kết.
2. Xác định điều kiện tích hợp Jira Cloud–Bitbucket Cloud, quyền cần có và nơi người quản trị kiểm tra kết nối.
3. Tạo nhánh trực tiếp từ **Development → Create branch** trong một công việc Jira, lấy nhánh về máy và push thay đổi an toàn.
4. Tạo nhánh từ Git CLI, dùng **Jira work item key** trong tên nhánh, commit message và tiêu đề PR để Jira nhận diện.
5. Đọc thông tin **Branches, Commits, Pull requests, Builds, Deployments** trên công việc Jira và truy cập chi tiết trên Bitbucket.
6. Phân biệt **liên kết thông tin phát triển** với **tự đổi trạng thái workflow Jira** bằng automation, workflow trigger hoặc Smart Commits.
7. Chẩn đoán công việc không hiển thị branch/PR/build và thực hiện quy trình nhóm có thể kiểm chứng.

## 1. Bức tranh tổng thể: một công việc Jira đi qua Git như thế nào?

Giả sử nhóm Commerce đang phát triển dịch vụ `checkout-api`. Jira có công việc:

- **Key:** `COM-142`.
- **Tiêu đề:** "Thêm timeout và retry có giới hạn cho cổng thanh toán".
- **Assignee:** Developer A.
- **Acceptance criteria:** không chờ vô hạn; test timeout chạy thành công; không ghi lộ dữ liệu thanh toán trong log.

Đội phát triển tạo một branch mang key `COM-142`, commit sửa mã có nhắc tới key, mở pull request để review và cho CI chạy kiểm thử. Khi đã kết nối Jira với Bitbucket, Jira có thể tổng hợp hoạt động này ngay trên công việc.

```mermaid
flowchart TD
    J["Jira work item COM-142"] --> B["Create branch tại Jira hoặc Git CLI"]
    B --> G["Bitbucket: feature/COM-142-payment-timeout"]
    G --> C["Commit có key COM-142"]
    C --> P["Pull request vào main"]
    P --> R["Code review + merge checks"]
    R --> T["Build bằng Bitbucket Pipelines/CI"]
    T --> M{"Đạt điều kiện merge?"}
    M -- "Chưa" --> F["Sửa code, push, review lại"]
    F --> C
    M -- "Đạt" --> ME["PR MERGED"]
    ME --> D["Triển khai theo quy trình release"]
    B --> DEV["Jira Development: Branches"]
    C --> DEV
    P --> DEV
    T --> DEV
    ME --> DEV
    D --> DEV
```

Điểm quan trọng:

- **Jira** quản lý yêu cầu, người chịu trách nhiệm, tiến độ và trạng thái workflow.
- **Bitbucket** quản lý mã nguồn, nhánh, commit, PR, quyền và quy tắc hợp nhất.
- **Pipelines/CI** cung cấp trạng thái kiểm thử; **deployment** cung cấp bằng chứng triển khai khi tích hợp hỗ trợ.
- **Work item key** là dấu nối giữa dữ liệu công việc và dữ liệu phát triển.
- Việc Jira hiển thị PR `MERGED` **không mặc nhiên có nghĩa** Jira tự chuyển công việc sang `Done` hoặc production đã deploy. Các cập nhật workflow cần thiết lập riêng.

### Vì sao liên kết bằng key tốt hơn chỉ dán URL?

| Cách làm | Lợi ích | Giới hạn |
| --- | --- | --- |
| Dán URL branch/PR vào comment Jira | Người đọc mở được một liên kết cụ thể | Không tự tạo đầy đủ tín hiệu development nếu không có key/kết nối |
| Đặt key trong tên branch | Jira có thể nhận diện nhánh liên quan | Cần kết nối, branch được tạo/push và đồng bộ |
| Đặt key trong commit message | Truy vết được những commit gắn với công việc | Key phải đúng; commit trên repository chưa kết nối sẽ không hiện như mong muốn |
| Đặt key trong tiêu đề PR | Tìm và đối chiếu được PR trên cả hai công cụ | Không thay thế reviewer, merge checks hay quyền |
| Dùng Jira **Create branch** | Tự mang key vào tên branch, giảm lỗi nhập tay | Cần tích hợp và quyền; vẫn phải checkout về máy để viết mã |

## 2. Điều kiện tiên quyết: kết nối, danh tính và quyền

Trước khi thực hành, kiểm tra bốn nhóm điều kiện:

### 2.1. Kết nối Jira Cloud với workspace Bitbucket Cloud

Một **Jira administrator** hoặc người quản trị được tổ chức ủy quyền cần kết nối Jira với Bitbucket; **workspace admin** trên Bitbucket có quyền cấp kết nối vào workspace. Việc chỉ sở hữu quyền quản trị một Jira space/project không nhất thiết cho phép tự liên kết tài khoản DVCS cho toàn site.

Khi đã kết nối, Jira có thể thu thập hoạt động từ các repository trong workspace được đồng bộ theo cấu hình. Một repository tồn tại trong Bitbucket **không đủ** để tất cả Jira sites có thể xem hoạt động đó; phải kiểm tra nó thuộc workspace và kết nối đang dùng.

### 2.2. Quyền của người phát triển

- Trong **Jira**, tài khoản cần quyền xem công việc. Để thấy Development panel, có thể cần quyền **View development tools** của space/project.
- Trong **Bitbucket**, người dùng cần quyền đọc repository; để tạo branch trực tiếp trên remote và push code cần quyền ghi thích hợp cùng chính sách branch restrictions.
- Người review phải có quyền xem PR và làm việc theo quyền được cấp; có tên trên Jira work item **không tự cấp quyền** Bitbucket.
- SSO, MFA, SSH key hoặc HTTPS credential dùng đăng nhập Git là lớp xác thực khác với liên kết Jira.

### 2.3. Dữ liệu chuẩn của công việc

Công việc nên có:

| Thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| Key | `COM-142` | Mã định danh dùng ở branch, commit, PR |
| Tóm tắt | Thêm timeout cho cổng thanh toán | Cung cấp ngữ cảnh kỹ thuật |
| Assignee | Developer A | Người phụ trách điều phối |
| Acceptance criteria | Retry có giới hạn, có unit test | Căn cứ review và nghiệm thu |
| Target release | Sprint 24 / phiên bản giả định | Theo dõi phát hành nếu nhóm sử dụng |
| Repository dự kiến | `acme-engineering/checkout-api` | Tránh tạo branch sai nơi |

Không bắt buộc mọi công việc Jira đều dùng Git, nhưng một công việc có thay đổi code nên có key rõ ràng và mô tả đủ để reviewer hiểu.

### 2.4. Công cụ tại máy local

```bash
git --version
ssh -V

# Trên một repository đã clone:
git remote -v
git status
```

Nếu clone qua SSH, tài khoản Bitbucket phải có **public SSH key cá nhân** được đăng ký và quyền truy cập repository. Nếu clone qua HTTPS, sử dụng cơ chế xác thực mà tổ chức cho phép. Không đưa token, private key hay thông tin bí mật vào commit hoặc PR.

## 3. Nhận diện Jira work item key và quy tắc liên kết

Một key Jira thường có dạng **PROJECTKEY-123**, ví dụ `COM-142`: chữ cái/khóa dự án và dấu gạch nối cùng số. Luôn lấy **key thực** từ công việc đang mở; số đơn lẻ `142`, tên người nhận việc hoặc UUID bên ngoài không phải key Jira trong trường hợp này.

**Khuyến nghị quan trọng:** giữ key **chữ hoa và đúng thứ tự**. Ví dụ `COM-142`, không dùng `com-142`, `COM_142` hoặc `COM 142`. Các tài liệu Jira cảnh báo tên branch/commit có key sai định dạng có thể không được nhận diện.

### Những vị trí liên kết được Jira hỗ trợ

| Hoạt động | Cách dùng key | Ví dụ |
| --- | --- | --- |
| Branch | Có key trong tên nhánh | `feature/COM-142-payment-timeout` |
| Commit | Có key trong commit message | `COM-142: add timeout unit tests` |
| PR | Có key trong **tiêu đề** hoặc trong **tên source branch**; Bitbucket Cloud còn hỗ trợ commit trong PR có key (không phải merge commit) | `COM-142: Add bounded payment retry` |
| Build Bitbucket Pipelines | Key trong **tên branch** để liên kết build theo hướng dẫn Jira | Pipeline trên `feature/COM-142-payment-timeout` |
| Deployment | Commit liên quan tới deployment chứa key trong **commit message** | `COM-142: add payment timeout` được deploy |

**Một key trong một trong các vị trí được hỗ trợ có thể đủ để liên kết loại hoạt động tương ứng; dùng key nhất quán ở branch + commit + PR giúp tăng khả năng truy vết.** Không coi việc nhắc key trong một comment thường là điều kiện thay thế cho mọi loại dữ liệu development.

### Ví dụ tên branch nên và không nên dùng

| Tên branch | Đánh giá | Lý do |
| --- | --- | --- |
| `feature/COM-142-payment-timeout` | Tốt | Có key, loại công việc và mô tả ngắn |
| `bugfix/COM-155-order-status` | Tốt | Dễ tìm theo Jira key |
| `COM-142-timeout` | Dùng được | Có key, nhưng thiếu thông tin loại branch nếu nhóm cần |
| `feature/payment-fix` | Không khuyến nghị cho việc Jira | Thiếu key, khó liên kết branch |
| `feature/com-142-timeout` | Tránh | Key viết thường có thể không được nhận diện |
| `feature/COM-142/timeout?` | Tránh | Có ký tự không hợp lệ/khó dùng trong Git ref và shell |
| `main` / `release/2026-q4` | Phục vụ policy riêng | Không dùng làm branch riêng cho từng ticket |

Atlassian khuyến nghị tên branch tránh ký tự đặc biệt; các ký tự thông thường gồm chữ, số, dấu chấm, gạch nối, gạch dưới và `/`. Khi tạo qua giao diện, Bitbucket có thể thay ký tự không hợp lệ bằng ký tự hợp lệ. Hãy **xem lại tên cuối cùng** trước khi clone/checkout.

## 4. Kết nối Bitbucket Cloud với Jira Cloud: hướng dẫn cho quản trị viên

Người mới học không cần tự kết nối trong workspace công ty nếu không có quyền. Các bước dưới đây giúp hiểu nguyên nhân khi **Create branch** hoặc Development panel không xuất hiện.

### 4.1. Bắt đầu từ Bitbucket Cloud

Theo tài liệu **Connect Bitbucket Cloud to Jira Cloud**:

1. Đăng nhập Bitbucket bằng tài khoản có quyền quản trị workspace cần kết nối.
2. Chọn workspace (từ avatar hoặc **All workspaces**).
3. Vào biểu tượng **Settings → Workspace settings**.
4. Trong **Atlassian integrations**, chọn **Jira**.
5. Chọn đúng **Jira Cloud site** cần tích hợp và bấm **Connect**.
6. Phê duyệt các yêu cầu **Grant access** theo quyền của tài khoản; Bitbucket và Jira yêu cầu hai chiều theo luồng kết nối.
7. Xem tùy chọn tự động **Sync repositories** và **Enable Smart Commits** cho các repository; chọn theo chính sách.
8. Xác nhận và kiểm tra danh sách repository tại **DVCS accounts** trong Jira.

Không chọn một Jira site khác chỉ vì tên giống nhau: có thể có nhiều site dev/staging/production hoặc site thuộc tổ chức khác nhau. Việc cấp kết nối ảnh hưởng quyền truy cập metadata phát triển; chỉ người quản trị phù hợp thực hiện.

### 4.2. Bắt đầu từ Jira Cloud

Trong các Jira software spaces có mục **Development**:

1. Quản trị viên bật **Development** cho space nếu cần.
2. Mở **Development → Connections**.
3. Chọn **Connect Bitbucket** hoặc mục quản lý kết nối/`Code` tương ứng.
4. Chọn workspace Bitbucket được phép kết nối; phê duyệt quyền.
5. Kiểm tra connection và repository đã được đồng bộ.

Ở một số giao diện/site, người quản trị mở **Settings → Products/Jira apps → Integrations → DVCS accounts** rồi **Link Bitbucket Cloud account/workspace**. Tài liệu Atlassian có nhiều đường dẫn tùy loại space và bản giao diện; ưu tiên đường dẫn mà tổ chức đang sử dụng.

**Không làm nhầm:** tạo một **repository shortcut** trong Jira chỉ giúp điều hướng ở một số tình huống; cần chọn **Integrate Bitbucket**/kết nối DVCS đúng để dữ liệu development được đồng bộ đầy đủ. Nếu gặp lỗi quyền hoặc cần thay kết nối, dừng và trao đổi Jira admin.

### 4.3. Cách xác minh kết nối

Người quản trị xem:

- Jira site nào đang liên kết workspace Bitbucket nào?
- Repository `checkout-api` có nằm trong danh sách được đồng bộ trên **DVCS accounts** không?
- Smart Commits đã bật ở repository nào? Nếu chưa bật thì tính năng command trong commit message không hoạt động.
- Jira work item có hiện Development panel và người dùng có quyền View development tools không?
- Một branch mới có key đúng có xuất hiện sau khi **push/sync** hay không?

Việc tự động làm mới danh sách repository hoặc dữ liệu có thể có độ trễ. Theo tài liệu Jira, sau khi push có thể cần vài phút để đồng bộ. Không lập tức coi tích hợp hỏng khi vừa push xong vài giây.

## 5. Cách A: Tạo nhánh trực tiếp từ công việc Jira

Đây là luồng nên dùng khi nhóm muốn giảm lỗi đặt tên và link đúng ticket ngay từ đầu.

### Bước 1 — Mở công việc

1. Trong Jira Cloud, mở công việc `COM-142`.
2. Đọc Summary, Description, Acceptance criteria, assignee và ticket liên quan.
3. Tìm khu vực **Development** trong work item details; ở một số giao diện, nó nằm cạnh các trường bên phải hoặc trong mục hoạt động phát triển.
4. Chọn **Create branch**. Nếu bạn có nhiều công cụ Git được kết nối, chọn **Bitbucket Cloud** đúng tổ chức/workspace.

Nếu **không có Create branch**, xem mục 13 về quyền, kết nối và việc Development có được bật/hiển thị không. Đừng tự yêu cầu quyền Admin rộng hơn chỉ để dùng nút này; có thể chuyển sang CLI với branch key đúng nếu đã có quyền ghi repository.

### Bước 2 — Chọn repository và tạo branch

Bitbucket mở màn hình tạo branch:

1. Chọn **workspace và repository** đích: ví dụ `acme-engineering/checkout-api`.
2. Chọn **Branch type** theo branching model nếu có, ví dụ Feature, Bugfix hoặc Hotfix.
3. Kiểm tra **Branch name**: Jira có thể thêm key `COM-142` tự động; có thể đề xuất chuỗi như `feature/COM-142-payment-timeout`.
4. Xác nhận **starting point/base branch** nếu giao diện cho chọn; thường là `main`, `develop` hoặc nhánh đã thống nhất theo quy trình nhóm.
5. Chọn **Create branch** và kiểm tra branch thật sự tồn tại trên Bitbucket.

**Branch type** trong giao diện giúp đặt tên/quy ước; **nó không tự bảo đảm branch được tạo từ đúng base** nếu bạn không kiểm tra. Ví dụ một hotfix cần xuất phát từ nhánh production theo quy trình release, không nhất thiết từ `develop`.

### Bước 3 — Checkout nhánh về máy

Tạo branch trên giao diện Bitbucket **không tự chuyển branch trên laptop**. Sau khi branch remote tồn tại, mở terminal trong repository local đã clone:

```bash
git remote -v

# Lấy thông tin branch mới từ origin
git fetch origin

# Xem branch remote thực tế
git branch -r

# Checkout branch từ remote, tạo local branch theo dõi
git switch --track origin/feature/COM-142-payment-timeout

# Kiểm tra đang ở đúng branch và tracking remote
git branch -vv
git status
```

**Thay tên branch bằng tên thực tế Bitbucket đã tạo**; `git switch --track` thường tạo local branch cùng tên và trỏ tracking tới remote. Nếu local branch đã có, không tạo lại bằng lệnh này; dùng `git switch <tên-branch>` và kiểm tra tracking. Nếu Git quá cũ không hỗ trợ `switch`, có thể dùng `git checkout -b ... origin/...`.

### Bước 4 — Thay đổi, commit, push

```bash
# Trong branch feature/COM-142-payment-timeout
git status

# Sau khi sửa file thực tế:
git add src/payments/timeout.ts tests/payment-timeout.test.ts

# Commit có Jira key
git commit -m "COM-142: add bounded payment timeout and tests"

# Push lên branch mà bạn đang theo dõi
git push origin feature/COM-142-payment-timeout
```

Tên file chỉ minh họa và phải tồn tại trong repository thực tế. Trước `git add`, đọc `git diff` để chắc chắn không thêm secret, khóa riêng, file `.env` hoặc dữ liệu khách hàng. Sau push, mở Jira work item và kiểm tra Development panel.

## 6. Cách B: Tạo nhánh bằng Git CLI nhưng vẫn liên kết Jira

Nếu nhóm tạo nhánh ở terminal hoặc IDE, Jira vẫn có thể phát hiện khi **tên branch chứa key chính xác**, repository đã kết nối và nhánh được push.

### Bước 1 — Đồng bộ nhánh cơ sở

```bash
git clone git@ssh.bitbucket.org:acme-engineering/checkout-api.git
cd checkout-api

git fetch origin
git switch main
git pull --ff-only origin main

# Tạo branch local gắn key Jira
git switch -c feature/COM-142-payment-timeout
```

`git clone` chỉ chạy nếu chưa có clone của repository; nếu đã clone thì vào thư mục repo hiện có. URL `acme-engineering/checkout-api` là ví dụ: dùng **Clone → SSH** từ repository đúng. `git pull --ff-only` có thể từ chối nếu local `main` có commit riêng; xử lý lịch sử đúng quy trình, không force/reset bừa.

### Bước 2 — Commit và công bố nhánh

```bash
git status
git diff

# Sau khi sửa những file của công việc:
git add src/payments/timeout.ts
git commit -m "COM-142: set timeout for payment gateway"

# Lần đầu push branch local
git push -u origin feature/COM-142-payment-timeout
```

Sau push, Bitbucket có remote branch và Jira có thể liên kết hoạt động theo key. Nếu người khác cần tham gia branch, gửi link Jira work item và URL branch/PR thay vì yêu cầu họ chép private key hoặc dùng chung tài khoản Git.

### Nếu làm nhiều công việc trong một branch

Một branch có key `COM-142` nhưng commit thực hiện thêm việc của `COM-155` có thể khiến Jira liên kết khác nhau theo tên branch và commit. Cố gắng giữ **mỗi branch/PR một mục tiêu rõ**; nếu cần nhiều ticket, ghi chính xác các key trong commit/PR tương ứng và giải thích mối quan hệ trong mô tả PR.

### Quy ước đặt tên có thể dùng

```text
feature/COM-142-payment-timeout
bugfix/COM-155-order-status
chore/COM-172-update-docs
hotfix/COM-181-retry-rollback
```

Đây là **quy ước nhóm đề xuất**, không phải các tiền tố bắt buộc của Jira. Bitbucket branching model có thể cấu hình cách sinh tên; điều bắt buộc để tự liên kết là key thực theo điều kiện của tích hợp.

## 7. Gắn commit và pull request với Jira work item

Đặt key trong branch là bước tốt, nhưng commit và PR cũng nên có key để giữ liên kết nếu branch được đổi tên hoặc PR đi qua nhiều nhánh.

### 7.1. Commit message

```bash
git commit -m "COM-142: reject retry after timeout budget"
git commit -m "COM-142: add integration test for upstream timeout"
```

Jira nhận diện commit có key khi commit được đẩy tới repository đã kết nối. Commit message nên mô tả **thay đổi thực tế**, không chỉ chứa key trống như `COM-142`.

**Tránh trộn Smart Commit ngoài ý muốn:** câu `COM-142: add timeout tests` chỉ giúp gắn commit. Cú pháp có hashtag đặc biệt như `#comment`, `#time` hoặc `#transition-name` có thể thực hiện hành động lên Jira **nếu Smart Commits đã bật và quyền cho phép**. Nếu không muốn tự động đổi issue, không thêm các command này vào commit message.

### 7.2. Pull request

Sau khi push branch, vào Bitbucket Cloud:

1. Mở repository → **Pull requests → Create pull request**.
2. **Source:** `feature/COM-142-payment-timeout`.
3. **Destination:** `main` hoặc nhánh phát hành được team quy định.
4. **Title:** `COM-142: Add bounded timeout for payment gateway`.
5. Mô tả **What / Why / How tested / Risks / Rollback**, liên kết công việc Jira và các kiểm thử.
6. Chọn reviewer phù hợp (hoặc dựa vào Default reviewers/Code owners nếu đã cấu hình), rồi tạo PR.
7. Kiểm tra PR liên kết với `COM-142` trong Jira Development panel sau khi đồng bộ.

Jira Cloud có thể liên kết PR khi **ít nhất một** điều kiện sau được đáp ứng: key trong title, key trong source branch name, hoặc (riêng Bitbucket Cloud) một **commit không phải merge commit** trong PR chứa key trong commit message. Dùng key ở nhiều vị trí giúp người đọc hiểu nhanh nhưng không phải một yêu cầu nhân ba.

### 7.3. PR trạng thái OPEN, MERGED, DECLINED

| Trạng thái PR | Ý nghĩa cho công việc Jira | Bước tiếp theo |
| --- | --- | --- |
| **OPEN** | Thay đổi đang chờ/sắp review; chưa tích hợp vào destination | Giải quyết comment/task, CI, merge checks |
| **MERGED** | PR đã được Bitbucket hợp nhất vào destination | Kiểm tra build/deploy, nghiệm thu; cân nhắc chuyển trạng thái Jira theo workflow |
| **DECLINED** | Đề xuất này không được hợp nhất | Ghi lý do, cập nhật ticket; tạo PR mới nếu tiếp tục |

**PR MERGED không mặc nhiên là work item DONE**. Khi nào Jira chuyển sang `In Review`, `Done` hay một trạng thái khác phụ thuộc workflow trigger, automation, Smart Commits hoặc thao tác người phụ trách. Merge vào `main` cũng chưa chứng minh ứng dụng đã chạy trên production.

## 8. Theo dõi Development panel trong Jira Cloud

Khi Jira–Bitbucket đã kết nối và dữ liệu có key đúng, trên Jira work item có thể xuất hiện **Development** cùng các mục hoạt động.

### 8.1. Trên trang chi tiết công việc

1. Mở Jira work item `COM-142`.
2. Tìm khu vực **Development**.
3. Xem các chỉ số (tùy tích hợp): số **branches**, **commits**, **pull requests**, **builds**, **deployments**.
4. Chọn một mục, chẳng hạn **1 pull request**, để mở hộp thoại chi tiết và trạng thái PR.
5. Chọn link branch/commit/PR để điều hướng sang Bitbucket hoặc build/deployment tool.
6. Nếu dữ liệu không xuất hiện ngay, đợi đồng bộ ngắn và refresh; sau đó kiểm tra theo mục 13.

Jira có thể hiển thị dữ liệu tóm tắt dù người dùng **không có quyền mở chi tiết** ở Bitbucket. Quyền xem Jira và quyền xem repository private là hai lớp riêng; cần đăng nhập đúng tài khoản ở công cụ được liên kết.

### 8.2. Trên bảng Jira

Với board hỗ trợ hiển thị các development icons, thẻ work item có thể có biểu tượng cho branch, commit, PR hoặc deployment. Di chuột hoặc chọn biểu tượng để xem chi tiết. Hiển thị icon có thể phụ thuộc giao diện, điều kiện dữ liệu và quy mô board. **Không lấy việc thiếu icon trên board làm bằng chứng chắc chắn không có hoạt động phát triển**; kiểm tra work item detail và kết nối trước.

### 8.3. Trên trang Development của Jira

Ở software space có trang **Development** được bật, nhóm có thể xem hoạt động phát triển từ các công cụ kết nối, như:

- Liên kết đến pull requests và deployments.
- Các thông tin nổi bật giúp tìm việc đang chờ code review hoặc bị blocker.
- Chỉ số tổng hợp như PR cycle time và deployment frequency (tùy gói, cấu hình và dữ liệu hiện có).

Không sử dụng chỉ số trễ review hoặc số PR đơn lẻ làm thước đo năng suất cá nhân. Một task phức tạp cần thời gian review dài hơn là bình thường.

### 8.4. Những gì Jira có thể hiển thị

| Dữ liệu | Tín hiệu liên kết quan trọng | Điều Jira giúp nhóm trả lời |
| --- | --- | --- |
| **Branches** | Key ở tên branch | Có branch nào phục vụ `COM-142`? |
| **Commits** | Key trong commit message | Có thay đổi mã cụ thể nào đã được push? |
| **Pull requests** | Key trong title/source branch/commit phù hợp | Review đã mở, merge hay decline? |
| **Builds** | Đúng CI và liên kết; với Pipelines dùng key trong branch name | Code liên quan được kiểm thử thế nào? |
| **Deployments** | Công cụ triển khai tích hợp, commit triển khai chứa key | Thay đổi có bằng chứng deploy tới môi trường nào? |

**Không đồng nhất:** "Branches = 1" chưa nói branch đã được merge; "Builds = 1" chưa nói build pass; "Pull requests = 1" chưa nói PR đã được phê duyệt; "Deployment = production" cần xem trạng thái thành công/thất bại và quy trình phát hành.

## 9. Xem ngược Jira work item từ Bitbucket Cloud

Liên kết hai chiều giúp reviewer không phải liên tục chuyển tab để hiểu yêu cầu.

Khi Bitbucket Cloud đã kết nối Jira:

- Tại **Commit details**, nếu commit message có key như `COM-142`, người xem có thể chọn key để xem thông tin Jira work item.
- Trong **PR title/description/comments** có key được nhận diện, Bitbucket có thể hiển thị liên kết hoặc thông tin ngữ cảnh về công việc Jira.
- Tại khu vực **Jira work items** của repository nếu giao diện cung cấp, người dùng có thể xem công việc liên quan và điều hướng về Jira.

Điều đó không có nghĩa mọi người có quyền xem toàn bộ chi tiết của Jira work item; quyền người dùng và cấu hình tích hợp vẫn được áp dụng.

### Thói quen review tốt

Reviewer mở PR `COM-142: Add bounded timeout` nên đối chiếu:

1. Acceptance criteria trong Jira: timeout bao nhiêu, có retry không, log ra sao?
2. Diff ở Bitbucket: các file liên quan payment có đúng phạm vi?
3. Test: có unit/integration test cho đường timeout?
4. CI: build chạy trên commit nguồn mới nhất?
5. Merge checks: approvals, unresolved tasks và build đã đạt?
6. Rủi ro phát hành: feature flag, rollback, cấu hình môi trường?
7. Jira: ai chịu trách nhiệm kiểm thử nghiệm thu sau merge?

Liên kết key giúp truy xuất yêu cầu; **không tự bảo đảm chất lượng**, nên phải kết hợp code review, branch permissions và CI/CD.

## 10. Builds và deployments: theo dõi đúng nguồn dữ liệu

Bitbucket Pipelines có thể đưa thông tin build và deployment vào Jira khi tích hợp đúng. Tuy nhiên, **điều kiện để liên kết build và deployment khác nhau**.

### 10.1. Build từ Bitbucket Pipelines

Theo tài liệu Jira Cloud, với **Bitbucket Pipelines**, chỉ cần **work item key trong branch name** để liên kết thông tin build. Một cấu hình minh họa cho dịch vụ Node.js:

```yaml
# bitbucket-pipelines.yml (ví dụ cho repository có package-lock.json)
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Validate COM branch
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm run build
```

Chỉ dùng ví dụ này khi repository có `package.json` và các npm scripts/lockfile tương ứng. Muốn dùng runner riêng hoặc môi trường triển khai, cần cấu hình riêng theo chính sách hạ tầng.

**Quan trọng:** Jira có thể hiện một build liên quan nhưng kết quả merge check trong Bitbucket vẫn cần được xác minh trên **commit nguồn mới nhất**. Build cũ xanh không chứng minh commit vừa push mới nhất đã qua kiểm thử.

### 10.2. Deployment từ commit chứa key

Theo Jira, deployment thông qua Bitbucket Pipelines/Bamboo được liên kết khi commit liên quan tới deployment **có key trong commit message**. Khi triển khai, cần xác minh:

- Pipeline nào chạy, commit SHA nào được deploy.
- Môi trường đích là development/test/staging/production nào.
- Trạng thái deploy thành công hay thất bại.
- Work item key có trong commit liên quan đúng không.
- Đã qua bước phê duyệt release theo quy định chưa.

**Ví dụ:** branch `feature/COM-142-payment-timeout` có commit `COM-142: set timeout budget`. Khi PR merge vào `main` và một phiên bản chứa commit đó được deploy, thông tin deployment có thể được Jira liên kết với `COM-142` nếu tích hợp và dữ liệu triển khai hỗ trợ.

Không coi bản ghi deployment trong Jira là nguồn sự thật duy nhất để vận hành production: xem thêm dashboard CI/CD, log deploy và công cụ giám sát.

### 10.3. Nếu dùng CI bên ngoài

Jenkins, GitHub Actions hoặc hệ thống khác có thể báo build/deployment với Jira nếu đã tích hợp đúng. Việc Bitbucket repository và Jira đã kết nối **không đồng nghĩa mọi CI bên ngoài tự gửi thông tin**. Kiểm tra plugin, webhook, quyền API và định dạng dữ liệu theo tài liệu của công cụ đó.

## 11. Tự động chuyển trạng thái Jira: phải cấu hình riêng

Sơ đồ hoạt động phát triển và Jira **workflow** là hai hệ thống khác nhau.

| Sự kiện Bitbucket | Jira có thể hiển thị development? | Work item tự chuyển trạng thái? |
| --- | --- | --- |
| Tạo branch có `COM-142` | Có, nếu tích hợp/đồng bộ đúng | **Chỉ khi** đã cấu hình trigger/automation phù hợp |
| Push commit có `COM-142` | Có | **Chỉ khi** có rule hoặc Smart Commit hợp lệ |
| Mở PR có `COM-142` | Có | Không mặc định; có thể tạo rule chuyển sang `In Review` |
| Merge PR | Có, hiện `MERGED` | Không mặc định; có thể tạo rule chuyển `Done` nếu tiêu chí đủ |
| Decline PR | Có, hiện `DECLINED` | Không mặc định; nên phân biệt với hủy yêu cầu |
| Build/Deploy | Có khi kết nối cung cấp dữ liệu | Không tự đồng nghĩa `Released` nếu không có policy |

### 11.1. Workflow triggers và Jira automation

Một Jira administrator có thể cấu hình các **development triggers** hoặc **Jira Automation**. Ví dụ minh họa:

```mermaid
flowchart LR
    B["Branch created + key COM-142"] --> A1["Automation: kiểm tra điều kiện"]
    A1 --> PROG["Jira: In Progress"]
    PR["Pull request created + key"] --> A2["Automation: kiểm tra điều kiện"]
    A2 --> REV["Jira: In Review"]
    M["Pull request merged"] --> A3["Automation: kiểm tra acceptance/deploy policy"]
    A3 --> DONE["Jira: Done hoặc Ready for QA"]
```

**Không áp dụng mặc định:** đối với nhiều nhóm, merge PR chỉ nên chuyển sang `Ready for QA`, không phải `Done`, vì test tích hợp, nghiệm thu và triển khai có thể chưa hoàn tất. Một work item cũng có thể liên kết **nhiều PR** hoặc nhiều repository; chuyển Done ngay khi **một** PR merge có thể sai.

Các trigger Jira Automation hiện có gồm **Branch created**, **Commit created**, **Pull request created/merged/declined** và sự kiện build/deployment tùy nguồn dữ liệu. Khi cấu hình, admin cần đặt điều kiện đúng project, work item type, branch, trạng thái hiện tại và người phê duyệt.

### 11.2. Smart Commits

**Smart Commits** là lệnh đặc biệt trong commit message khi Jira–Bitbucket đã kết nối, repository đã bật Smart Commits, người commit có danh tính/email phù hợp và đủ quyền Jira.

Các dạng thường gặp:

```text
COM-142 #comment Đã bổ sung unit test cho trường hợp timeout
COM-142 #time 1h 30m Viết test retry
COM-142 #start-progress
```

Các dòng là **minh họa cú pháp có thể tạo tác động trên Jira**, chỉ thử trên work item lab khi được phép. Tên transition như `#start-progress` **phụ thuộc workflow thực**; không phải lệnh mặc định tồn tại trong mọi Jira site.

**Phân biệt:**

- `COM-142: add timeout tests` → gắn commit với Jira, không yêu cầu action Smart Commit.
- `COM-142 #comment ...` → có thể tạo Jira comment nếu Smart Commits bật, người commit đủ quyền và email nhận diện đúng.
- `COM-142 #time ...` → có thể ghi worklog khi time tracking được bật và user đủ quyền.
- `COM-142 #transition-name` → có thể chạy một transition hợp lệ theo workflow.

Smart Commit thường yêu cầu **email của commit author khớp tài khoản Jira duy nhất** và quyền Comment/Log work/Transition tương ứng. Tránh commit lệnh không có ý định vì quá trình xử lý có thể chạy sau khi push và tạo thay đổi thực sự trên Jira.

### 11.3. Quy trình vận hành khuyến nghị

- Dùng **development data** để quan sát.
- Dùng **workflow automation** được thiết kế/kiểm thử để chuyển trạng thái.
- Dùng **Smart Commits** chỉ khi nhóm thực sự muốn nhập lệnh từ Git.
- Giữ **review, merge checks, branch restrictions và release approvals** độc lập với việc Jira chuyển trạng thái.
- Với automation quan trọng, ghi log, tránh vòng lặp và xử lý sự kiện lặp/đến muộn.

## 12. Phân quyền, bảo mật và giới hạn hiển thị

Liên kết Jira–Bitbucket làm tăng khả năng theo dõi nhưng cũng tạo thêm bề mặt hiển thị metadata.

### 12.1. Hai hệ quyền không thay thế nhau

**Trong Jira:**

- Người dùng cần quyền xem work item và (nếu cần) **View development tools**.
- Quyền sửa trạng thái Jira do workflow/space permissions kiểm soát.
- Jira admin quản lý DVCS connection/automation.

**Trong Bitbucket:**

- Workspace/project/repository permissions quyết định ai đọc/push/quản trị mã.
- Branch restrictions và merge checks kiểm soát thay đổi trên nhánh.
- SSH key/token xác thực thao tác Git/API.
- CI credentials và runner có quyền riêng; không dùng personal secret cho pipeline chia sẻ.

Một reviewer thấy key `COM-142` trên Bitbucket không có nghĩa họ được xem mọi thông tin Jira; một người xem công việc Jira cũng không mặc nhiên clone được repository private.

### 12.2. Tránh lộ dữ liệu nhạy cảm

- Không đặt mật khẩu, token, private key hoặc PII vào **branch name**, commit message, PR title, ticket key hoặc Jira comment.
- Không đặt tên branch kiểu `feature/COM-142-customer-email-example-com` vì có thể lộ metadata và khó thay đổi.
- Không dán log production chứa dữ liệu khách hàng vào Jira nếu người đọc rộng hơn quyền phù hợp.
- Không cấp quyền workspace/repository quá rộng chỉ để "Development panel có dữ liệu".
- Khi kết nối Jira site khác hoặc chia sẻ với đối tác, kiểm tra chính sách dữ liệu và phân quyền trước.
- Không giả định rằng **xóa branch** sẽ xóa mọi thông tin liên kết đã hiển thị trong Jira; việc quản trị dữ liệu phát triển cần theo chính sách và hỗ trợ sản phẩm.

### 12.3. Audit và truy vết

Trong công việc có yêu cầu kiểm toán, có thể lưu:

- Jira work item key và owner.
- Link Bitbucket repository/branch/PR.
- Commit SHA và kết quả review/merge checks.
- CI build status của commit cuối.
- Link deployment và môi trường.
- Ai xác nhận nghiệm thu, khi nào công việc được chuyển trạng thái.

Một dòng "COM-142 Done" **không thay thế** các bằng chứng technical review và release.

## 13. Khắc phục sự cố: Jira không hiển thị hoạt động phát triển

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy **Development** trong Jira | Site/space chưa kết nối Bitbucket, mục Development bị ẩn hoặc user thiếu **View development tools** | Kiểm tra quyền Jira và liên kết với admin; thử công việc có data |
| Có Development nhưng không có **Create branch** | Repo chưa được kết nối/chọn, tài khoản thiếu quyền Bitbucket, giao diện/space khác | Kiểm tra connection, repository và quyền; dùng Git CLI với key đúng nếu có quyền |
| Tạo branch từ Jira nhưng máy chưa thấy | Branch được tạo trên **remote**, local chưa fetch | `git fetch origin`, `git branch -r`, checkout tracking branch |
| Git CLI đã tạo branch local nhưng Jira không có Branches | Chưa push lên Bitbucket hoặc key thiếu | `git push -u origin <branch>`; kiểm tra key và đồng bộ |
| Branch tên `feature/com-142-fix` không gắn Jira | Key viết thường/sai định dạng | Dùng key chính xác `COM-142` và tạo branch phù hợp theo quy trình |
| Commit không xuất hiện trong Jira | Không có key trong commit message, commit chưa push hoặc repo chưa đồng bộ | Kiểm tra `git log`, remote, key và connection |
| PR hiển thị trong Bitbucket nhưng không liên kết Jira | PR title/source branch/commit không chứa key hợp lệ hoặc sync chưa xong | Thêm key đúng vào title theo quy trình, kiểm tra dữ liệu và refresh |
| PR #42 trên Jira có trạng thái không như mong đợi | Có nhiều PR, PR fork, dữ liệu cũ hoặc filter chưa đúng | Mở PR chi tiết, xác nhận source/destination, refresh |
| Build không xuất hiện trong Jira | Pipeline không chạy, key thiếu trong branch hoặc tool CI không tích hợp | Kiểm tra Pipelines, branch name, project connection và build status |
| Jira thấy build nhưng không thấy deploy | Thiếu deployment tích hợp, commit triển khai thiếu key hoặc pipeline không công bố data | Kiểm tra commit SHA, deployment tool và cấu hình |
| Work item không tự chuyển `In Progress` khi tạo branch | Chưa cấu hình workflow trigger/automation | Kiểm tra automation admin; không kỳ vọng link tự đổi status |
| Smart Commit có `#comment` nhưng không thêm comment | Smart Commits chưa bật, email không khớp, user thiếu quyền hoặc lệnh sai format | Kiểm tra DVCS settings, author email, permission và syntax |
| Jira có link nhưng click Bitbucket bị từ chối | Quyền repository private khác quyền Jira | Đăng nhập đúng account, nhờ chủ repo cấp quyền tối thiểu |
| Repository mới chưa thấy trong DVCS accounts | Chưa refresh/sync hoặc repo thuộc workspace khác | Jira admin kiểm tra DVCS account → **Refresh repositories**, workspace kết nối |
| Dữ liệu vừa push chưa xuất hiện ngay | Có độ trễ đồng bộ | Đợi thời gian hợp lý, refresh, sau đó kiểm tra key/connection |
| Liên kết hiển thị dữ liệu lặp | Development dialog có thể hiện duplicate từ nguồn tích hợp | Mở chi tiết, so PR URL/commit SHA; không tự cộng dồn count |
| Jira site sai | Workspace kết nối site dev khác với site ticket hiện tại | Admin kiểm tra đúng site/workspace và quyền |

### Quy trình chẩn đoán từng tầng

```mermaid
flowchart TD
    A["Jira không thấy branch/commit/PR"] --> B{"Jira - Bitbucket đã kết nối?"}
    B -- "Chưa" --> C["Jira admin/Bitbucket workspace admin kết nối đúng site"]
    B -- "Có" --> D{"Repository nằm trong workspace được sync?"}
    D -- "Không" --> E["Kiểm tra DVCS accounts và Refresh repositories"]
    D -- "Có" --> F{"Có key Jira viết hoa đúng chỗ?"}
    F -- "Không" --> G["Sửa tên branch/commit mới/PR title theo quy trình"]
    F -- "Có" --> H{"Dữ liệu đã push và đồng bộ?"}
    H -- "Chưa" --> I["Push lên Bitbucket, đợi sync, refresh"]
    H -- "Có" --> J{"Người dùng có quyền xem?"}
    J -- "Không" --> K["Kiểm tra View development tools và repo access"]
    J -- "Có" --> L["Xem lỗi tích hợp, log và hỗ trợ admin"]
```

**Không nên sửa Git history tùy tiện** để thêm key cho một commit đã được chia sẻ. Với repository có nhiều người, sửa commit message bằng rebase/force-push có thể làm thay đổi SHA, ảnh hưởng PR review và CI. Ưu tiên đặt key vào **PR title** hoặc một commit mới phù hợp, sau khi xác minh chính sách và cách Jira liên kết.

## 14. Quy ước cộng tác đề xuất cho nhóm

Để có bảng phát triển Jira đáng tin cậy, nhóm nên thống nhất các quy ước tối thiểu:

### Quy ước đặt tên và commit

| Thành phần | Quy ước đề xuất | Mục đích |
| --- | --- | --- |
| Branch | `feature/COM-142-payment-timeout` | Mã ticket + thay đổi |
| Commit | `COM-142: add timeout test` | Link commit và mô tả diff |
| PR title | `COM-142: Add bounded payment timeout` | Link PR và dễ tìm |
| PR description | Jira link, acceptance criteria, test, rủi ro, rollback | Reviewer hiểu bối cảnh |
| Review | Ghi câu hỏi và task cụ thể, chỉ approve phiên bản đã kiểm tra | Đảm bảo chất lượng |
| Merge | Merge checks, pipeline, protected branch | Giảm nguy cơ lỗi tích hợp |
| Deployment | Ghi môi trường, artifact/commit và trạng thái | Truy vết phát hành |
| Ticket status | Theo automation đã duyệt hoặc cập nhật thủ công | Không nhầm code merge với hoàn tất nghiệp vụ |

### Ví dụ template mô tả pull request

```markdown
## Jira
- Work item: COM-142 (link Jira của tổ chức)

## Thay đổi
- Bổ sung timeout tối đa cho yêu cầu gửi cổng thanh toán.
- Thêm retry có giới hạn.
- Không log dữ liệu nhạy cảm.

## Kiểm thử
- Unit test: PASS
- Integration test: PASS
- Bitbucket Pipelines ở commit mới nhất: PASS

## Rủi ro / Rollback
- Có thể ảnh hưởng timeout trên provider chậm.
- Rollback bằng revert PR/feature flag theo quy trình.

## Checklist
- [ ] Acceptance criteria đã đối chiếu
- [ ] Reviewer phù hợp đã được mời
- [ ] Không còn unresolved PR tasks
- [ ] Merge checks và branch restrictions đạt
```

Các tiêu chí trong template phải được cập nhật theo dữ liệu thực tế, không tự ghi "PASS" khi chưa xem CI. Link Jira nội bộ có thể được thêm khi sử dụng trong tổ chức; không sao chép dữ liệu riêng tư sang repo public.

### Những tình huống cần giữ nguyên tắc linh hoạt

- Một Jira work item thay đổi **nhiều repository**: có thể có nhiều branch/PR cùng chứa một key, mỗi PR có owner và review riêng.
- Một PR giải quyết **nhiều work items**: cần mô tả rõ phạm vi và tránh thiếu nghiệm thu cho công việc phụ.
- Branch release/hotfix dùng cho nhiều ticket: không giả định branch name có thể biểu diễn tất cả; commit messages và PR titles nên mang key tương ứng.
- **Fork** từ upstream: Jira và Bitbucket có thể cần xem quyền và kết nối của source repo; phải phân biệt fork branch và branch upstream khi kiểm tra dữ liệu.
- Khắc phục lỗi production: vẫn cần ticket, bằng chứng review và release theo chính sách incident; không dùng Smart Commit để bỏ qua phê duyệt.

## 15. Tình huống thực tế: COM-142 từ backlog tới triển khai

**Bối cảnh:** sprint Commerce cần thêm timeout cho `checkout-api`. Jira work item `COM-142` có acceptance criteria rõ, workspace Bitbucket đã kết nối Jira.

| Bước | Jira | Bitbucket/Git | Người kiểm tra |
| --- | --- | --- | --- |
| 1. Chuẩn bị | `COM-142` trạng thái To Do, có assignee và AC | Repository có quyền Write | Developer/PM |
| 2. Tạo branch | Development → Create branch | `feature/COM-142-payment-timeout` từ `main` | Developer |
| 3. Làm code | Development có Branches | Checkout local, sửa code, commit có key | Developer |
| 4. Push và CI | Development có Commits/Builds sau sync | Push, pipeline unit/integration test | Developer/CI maintainer |
| 5. Mở PR | Development có Pull requests | `COM-142: Add payment timeout` → `main` | Developer |
| 6. Review | Có thể dùng automation `In Review` nếu cấu hình | Reviewers, comments, tasks, merge checks | Reviewers |
| 7. Merge | Development thấy PR MERGED | Merge vào `main` theo chiến lược nhóm | Maintainer |
| 8. Deploy | Development có Deployments khi tích hợp hỗ trợ | Pipelines/deployment flow | Release owner |
| 9. Nghiệm thu | QA xác minh AC, cập nhật Done khi hợp lệ | Xem commit đã deploy và kết quả test | QA/PM |

**Kết quả mong muốn:** bất kỳ thành viên có quyền phù hợp nào cũng bắt đầu từ `COM-142` và tìm được branch, commit, PR, CI và deployment liên quan. Nếu PR đã merge nhưng staging test thất bại, công việc cần phản ánh đúng trạng thái cần sửa, không tự Done chỉ vì merge.

### Bài học từ tình huống

1. Key Jira cần đi theo quá trình phát triển, không chỉ xuất hiện trên một link chat.
2. Tạo branch từ Jira tiện nhưng branch **local** vẫn cần checkout.
3. PR là nơi review và merge; Jira là nơi mô tả mục tiêu/tiến độ.
4. CI/build và deployment là **bằng chứng riêng**, có thể đến muộn so với merge.
5. Automation phải dựa trên điều kiện nghiệp vụ của nhóm thay vì chỉ dựa một event.

## 16. Bài thực hành tổng hợp và tiêu chí đánh giá

**Môi trường:** Jira Cloud và Bitbucket Cloud thử nghiệm do tổ chức cho phép. Không dùng repository production hoặc thực hiện Smart Commit có tác động lên ticket thật nếu chưa được duyệt.

### Phần A — Chuẩn bị

1. Tạo hoặc nhận work item thực hành `TRAIN-201` (dùng key thực của Jira lab, không tự bịa key trong môi trường thật).
2. Kiểm tra user có quyền xem Development và clone repository lab.
3. Xác nhận người quản trị đã kết nối Bitbucket Cloud workspace với Jira site đúng.
4. Chọn repository thử nghiệm và nhánh đích; ghi lại owner và acceptance criteria.

### Phần B — Tạo nhánh từ Jira

1. Mở work item → **Development → Create branch**.
2. Chọn repository, Branch type và Branch name chứa key.
3. Kiểm tra branch đã tồn tại trong Bitbucket.
4. Ở local, chạy `git fetch origin` rồi `git switch --track origin/<tên-branch>`.
5. Sửa một file không nhạy cảm, commit message có key, push remote.
6. Refresh Jira; ghi lại nơi Branches/Commits xuất hiện và thời điểm đồng bộ.

### Phần C — Tạo PR và theo dõi

1. Mở PR có key trong title, source chứa key, destination theo nhóm.
2. Chọn reviewer phù hợp; tạo một comment/task học tập nếu được phép.
3. Xem trạng thái build trên commit mới nhất.
4. Quan sát PR từ Jira Development, mở ngược về Bitbucket.
5. Chỉ merge khi có quyền và merge checks đạt; ghi nhận trạng thái `MERGED`.
6. Kiểm tra Jira work item **có tự chuyển trạng thái không** và lý do (có automation hay không).
7. Nếu lab có Pipelines deployment, xác minh dữ liệu deployment; nếu không, ghi rõ **không có dữ liệu** thay vì tự đánh dấu thành công.

### Phần D — Tạo branch từ CLI

1. Tạo một work item khác ở lab với key riêng.
2. Trong Git CLI, tạo `feature/<KEY>-small-change` và push lên Bitbucket.
3. Thêm commit message `<KEY>: update documentation`.
4. Kiểm tra Development panel có liên kết hoạt động tương tự branch tạo từ Jira hay không.
5. So sánh ưu/nhược điểm hai cách tạo branch.

### Biểu mẫu bằng chứng

| Thông tin | Dữ liệu minh họa | Kết luận cần nêu |
| --- | --- | --- |
| Jira key | `TRAIN-201` | Key đúng và hiện trên work item |
| Repository | `acme-engineering/checkout-api-training` | Đã kết nối đúng workspace |
| Branch name | `feature/TRAIN-201-readme` | Có key viết hoa |
| Commit | `TRAIN-201: update readme` | Có key trong message, đã push |
| PR | `TRAIN-201: Update README` | Có key trong title, đúng source/destination |
| Builds | 1 pipeline SUCCESSFUL | Có kết quả trên commit phù hợp |
| Deployments | Không cấu hình trong lab | Không giả định đã triển khai |
| Jira status | `In Progress` hoặc `In Review` theo cấu hình thực tế | Giải thích rule/automation đã chạy hay chưa |
| Thời điểm đồng bộ | Thời gian quan sát thực tế | Có thể cần refresh/chờ sync |

**Chỉ nộp link, tên branch, commit SHA và ảnh chụp đã che thông tin nội bộ theo quy định.** Không đính kèm token, SSH private key, thông tin khách hàng hoặc source code private vào báo cáo ngoài hệ thống được phép.

### Tiêu chí hoàn thành

- Tạo branch bằng **Jira Development** và checkout thành công tại local.
- Có thể tạo branch bằng **Git CLI** chứa key và liên kết vào work item.
- Commit/PR có key đúng và hiển thị trong Jira sau đồng bộ.
- Giải thích được Development panel, build/deployment và quyền truy cập.
- Phân biệt đồng bộ thông tin phát triển với tự chuyển trạng thái Jira.
- Biết chẩn đoán ít nhất hai tình huống không thấy Development/branch/PR.
- Giữ đúng quy trình code review, merge checks và bảo mật.

### Câu hỏi tự kiểm tra

1. Muốn dùng nút **Create branch** từ work item Jira, cần điều kiện tích hợp nào?
2. Khi Jira tạo branch trên Bitbucket, laptop của developer tự checkout branch đó không?
3. Dạng key `COM-142` nên xuất hiện ở những vị trí nào để truy vết tốt?
4. Có bắt buộc đồng thời key trong branch, commit và PR title thì Jira mới nhận diện PR không?
5. Vì sao một branch mới tạo ở local chưa xuất hiện trên Jira?
6. Nếu commit message là `COM-142: add retry test`, đây có phải Smart Commit làm đổi workflow?
7. Vì sao Smart Commit có thể không chạy dù đã push commit chứa `#comment`?
8. Jira hiển thị một PR MERGED có chứng minh work item đã Done hoặc release production đã thành công không?
9. Quyền **View development tools** của Jira khác gì quyền Read repository trong Bitbucket?
10. Khi user thấy development summary nhưng không xem được PR chi tiết, nguyên nhân có thể là gì?
11. Vì sao Jira không thấy build nếu Bitbucket Pipelines chưa chạy hoặc key không nằm trong branch name?
12. Quy tắc automation "PR merged → Done" có thể sai trong tình huống nào?
13. Nếu nhiều PR/repository cùng liên quan `COM-142`, cần nghiệm thu và ghi nhận trạng thái ra sao?
14. Khi một repo mới thêm vào workspace nhưng chưa hiện trong Jira, quản trị viên nên kiểm tra đâu?

## 17. Tài liệu tham khảo chính thức

Các tài liệu dưới đây dành cho **Jira Cloud + Bitbucket Cloud**. Tên menu có thể thay đổi theo loại Jira space, quyền và cập nhật giao diện; kiểm tra trang hướng dẫn Atlassian tại thời điểm cấu hình.

- [Atlassian — Connect Jira to Bitbucket](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/): điều kiện kết nối, đường dẫn trên Jira và quản trị site/workspace.
- [Atlassian — Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/): kết nối từ Workspace settings → Jira, cấp quyền hai chiều, DVCS accounts và đồng bộ repository.
- [Atlassian — Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/): liên kết work item bằng key trong branch, commit, PR, build, deployment và lưu ý thời gian đồng bộ.
- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): tạo branch từ Bitbucket, Jira hoặc Git CLI, xác minh tên branch và checkout.
- [Atlassian — View development information for a work item](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/): Development panel, quyền View development tools, link tới công cụ và giới hạn hiển thị.
- [Atlassian — Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/): tích hợp hai chiều, work item key, PR và workflow.
- [Atlassian — Configure development tools](https://support.atlassian.com/jira-software-cloud/docs/configure-development-tools/): kết nối, work item development và workflow triggers.
- [Atlassian — Jira automation triggers](https://support.atlassian.com/cloud-automation/docs/jira-automation-triggers/): Branch created, Commit created, Pull request created/merged/declined và các sự kiện DevOps.
- [Atlassian — Enable Smart Commits](https://support.atlassian.com/bitbucket-cloud/docs/enable-smart-commits/): cấu hình Smart Commits theo DVCS account/repository.
- [Atlassian — Use Smart Commits](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-commits/): `#comment`, `#time`, workflow transitions, quyền Jira và yêu cầu email.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): ví dụ pipeline và trigger kiểm thử trên PR.
- [Atlassian — Integrate Bitbucket and Jira](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-cloud-and-jira-together/): tổng quan tích hợp, quản lý work item trên Bitbucket và liên kết development.

> **Ghi nhớ:** Kết nối Jira Cloud–Bitbucket Cloud, sử dụng đúng **Jira work item key** trong branch/commit/PR và **push** mã lên repository được đồng bộ để thấy hoạt động phát triển trong Jira. **Development data chỉ phản ánh hoạt động kỹ thuật**; việc chuyển Jira workflow, phê duyệt PR, merge checks và triển khai production phải được quản lý bằng quy trình/automation riêng.
