# Bật Smart Commits và kiểm tra ánh xạ danh tính

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, nhóm lập trình phát triển qua repository Git, branch, pull request (PR), code review và Bitbucket Pipelines. Các thay đổi này thường liên quan đến một công việc trên **Jira Cloud**: ví dụ `API-142` là yêu cầu sửa lỗi xác thực. Việc liên kết mã với Jira giúp đồng đội tìm được lịch sử triển khai; **Smart Commits** còn cho phép cập nhật một số thông tin Jira ngay từ **Git commit message**.

Sau bài học thuộc chương **Jira và cộng tác**, bạn có thể:

- Phân biệt **tham chiếu issue key** trong tên branch/commit/PR với **lệnh Smart Commit** thực sự cập nhật Jira.
- Hiểu điều kiện liên kết Bitbucket Cloud workspace với Jira Cloud và cách bật Smart Commits theo repository.
- Cấu hình, kiểm tra **email định danh trong Git commit**, ánh xạ Bitbucket account và **người dùng Jira**.
- Dùng cú pháp có kiểm soát để thêm comment, log time và chuyển trạng thái Jira issue.
- Xác định các quyền Jira cần thiết, điều kiện workflow và time tracking.
- Kiểm tra kết quả thực tế sau khi push commit; xử lý trường hợp commit xuất hiện trong Jira nhưng lệnh không chạy.
- Đánh giá rủi ro giả mạo email tác giả commit và bảo vệ quy trình cộng tác nhóm.

> **Phạm vi:** Bài sử dụng **Bitbucket Cloud + Jira Cloud**. Jira có thể hiển thị khái niệm *issue*, *work item*, *project* hoặc *space* tùy giao diện. Đường dẫn menu cũng có thể đổi; khi đó tìm mục **DVCS accounts** trong phần **Integrations/Jira apps** của Jira. Ví dụ dùng issue và repository thử nghiệm, không yêu cầu sửa workflow production.

## 2. Smart Commits giải quyết vấn đề gì?

Khi Jira Cloud đã được liên kết với Bitbucket Cloud, đưa issue key vào **tên branch, commit message hoặc PR title** giúp Jira liên kết hoạt động phát triển với công việc tương ứng. Ví dụ:

```text
Jira issue:       API-142
Git branch:       feature/API-142-validate-token
Commit message:   API-142 Add token validation tests
PR title:         API-142 Validate token expiration
```

Thông tin này có thể được xem từ mục **Development** của Jira issue hoặc liên kết Jira trong Bitbucket khi tích hợp hoạt động. Nhưng việc nhắc đến `API-142` **chỉ để liên kết công việc**, không tự tạo comment, log giờ làm hay đổi trạng thái.

**Smart Commit** là commit message có **issue key + một lệnh được hỗ trợ**:

```text
API-142 #comment Đã bổ sung kiểm thử token hết hạn
API-142 #time 30m Viết kiểm thử hồi quy
API-142 #start-progress Bắt đầu triển khai thay đổi
```

Khi commit được đẩy đến repository đã kết nối và đồng bộ với Jira, bộ xử lý Smart Commits sẽ nhận diện issue key, xác định người thực hiện từ metadata commit, kiểm tra quyền Jira và thử thực hiện hành động. **Commit thành công trên Bitbucket không bảo đảm Smart Commit thành công trong Jira.**

| Thành phần | Vai trò | Tự thay đổi trạng thái issue không? |
| --- | --- | --- |
| Issue key trong branch, ví dụ `feature/API-142` | Gắn nhánh với công việc Jira | Không. |
| Issue key trong commit, ví dụ `API-142 Update tests` | Liên kết commit với issue | Không. |
| Issue key trong PR title | Liên kết PR với issue | Không tự kích hoạt Smart Commit. |
| Lệnh `#comment` trong Git commit message | Thử tạo comment trên issue | Có, nếu kết nối, email và quyền phù hợp. |
| Lệnh `#time` trong Git commit message | Thử ghi thời gian làm việc | Có, nếu bật time tracking và có quyền log work. |
| Lệnh chuyển trạng thái, ví dụ `#start-progress` | Thử chạy transition có tên tương ứng | Có, nếu workflow cho phép và người thực hiện có quyền. |
| Merge checks/Pipelines của Bitbucket | Kiểm soát chất lượng và trạng thái CI/merge | Không phải cơ chế Smart Commits. |

## 3. Điều kiện để Smart Commits hoạt động

Trước khi thực hiện, xác nhận đủ **bốn lớp**:

1. **Kết nối ứng dụng:** Workspace Bitbucket Cloud chứa repository đã kết nối với đúng Jira Cloud site và được Jira đồng bộ qua **DVCS accounts**.
2. **Bật tính năng:** Repository đích được đánh dấu **Smart Commits**. Tùy chọn mặc định cho repository mới không thay thế việc kiểm tra repo đã tồn tại.
3. **Danh tính duy nhất:** Email ghi trong metadata Git commit khớp **chính xác một người dùng Jira**. Email của người push không nhất thiết giống email của người tạo commit.
4. **Quyền và quy trình Jira:** Người được ánh xạ có quyền thực hiện hành động trên issue, ví dụ comment, log work hoặc transition; workflow/điều kiện bắt buộc vẫn phải cho phép.

```text
Git commit message
   "API-142 #comment Đã thêm unit test"
                 |
                 v
Push commit lên Bitbucket Cloud
                 |
                 v
Workspace kết nối Jira Cloud + repository đã đồng bộ?
                 |
                 v
Smart Commits có bật cho repository?
                 |
                 v
Email trong metadata commit -> đúng 1 tài khoản Jira?
                 |
                 v
Tài khoản Jira có quyền thao tác issue và workflow hợp lệ?
                 |
          +------+------+
          |             |
         Có            Không
          |             |
   Hành động Jira     Lệnh thất bại
   được thực hiện     (commit Git vẫn có thể tồn tại)
```

**Cần phân biệt:** Bitbucket **Email aliases** giúp dịch vụ gắn commit với Bitbucket account của bạn. Smart Commits sử dụng **email trong commit để tìm Jira user**. Hai việc có liên quan nhưng **không đồng nghĩa**: một email alias đã xác minh trên Bitbucket không chứng minh Jira sẽ nhận diện được người dùng và cấp quyền tương ứng.

## 4. Kết nối Jira Cloud với Bitbucket Cloud

Nếu workspace và Jira đã kết nối, **không cần tạo lại kết nối**; chuyển sang mục 5 và kiểm tra repository. Nếu chưa kết nối, nên thực hiện cùng quản trị viên được ủy quyền.

### 4.1. Kiểm tra quyền quản trị và phạm vi kết nối

- Có quyền quản lý workspace Bitbucket hoặc quyền phù hợp để cấu hình tích hợp.
- Có quyền quản trị Jira hoặc được Jira admin hỗ trợ cấp quyền kết nối/hoàn tất yêu cầu.
- Biết chính xác **Jira Cloud site**, **Bitbucket workspace** và repository cần liên kết. Tổ chức có thể có nhiều Jira site cùng lúc.
- Có kế hoạch cho phép truy cập ứng dụng; chỉ chấp thuận kết nối khi đã xem các quyền mà Jira/Bitbucket yêu cầu.

**Không dùng tài khoản không được ủy quyền để liên kết workspace sản xuất.** Tích hợp giúp Jira truy cập thông tin phát triển và có thể ảnh hưởng nhiều repository, không chỉ một PR.

### 4.2. Kết nối từ Bitbucket Cloud

Theo hướng dẫn Atlassian:

1. Đăng nhập Bitbucket Cloud, chọn **workspace** cần kết nối.
2. Mở **Settings (biểu tượng bánh răng) → Workspace settings**.
3. Trong **Atlassian integrations**, chọn **Jira**.
4. Chọn **Jira Cloud instance/site** cần dùng và nhấn **Connect**.
5. Xem yêu cầu quyền, chọn **Grant access** để Jira truy cập Bitbucket workspace.
6. Tiếp tục **Grant access** theo hướng ngược lại khi được yêu cầu.
7. Trong bước thiết lập, kiểm tra tùy chọn **automatically sync repositories** và **enable Smart Commits**; các tùy chọn này thường được chọn sẵn.
8. Xác nhận hoàn tất; chuyển sang Jira để xác minh kết nối và từng repository.

Nếu kết nối được bắt đầu từ **Jira**, có thể phải mở Bitbucket và hoàn tất phần Grant access ở cả hai phía. Khi Jira yêu cầu quản trị viên phê duyệt một kết nối chưa hoàn tất, cần nhờ Jira admin xử lý, không tự tạo thêm nhiều kết nối trùng lặp.

### 4.3. Xác minh DVCS accounts

Trên Jira Cloud với quyền admin:

1. Mở **Jira settings → Jira apps → DVCS accounts**; ở một số giao diện mục này nằm tại **Settings → Products → Integrations → DVCS accounts**.
2. Xem danh sách Bitbucket workspace/account đã liên kết.
3. Mở danh sách repository; xác nhận thấy repo dự kiến, ví dụ `api-service`.
4. Xem tình trạng đồng bộ. Nếu repository vừa được tạo mà chưa thấy, dùng **Refresh repositories** khi giao diện hỗ trợ và kiểm tra lại quyền kết nối.

**Liên kết thành công** mới là điều kiện nền. Bản thân việc repo xuất hiện trong DVCS accounts chưa chứng minh Smart Commits đã bật hay email commit đã ánh xạ đúng.

## 5. Bật Smart Commits cho đúng repository

### 5.1. Bật hoặc tắt theo từng repository

1. Đăng nhập Jira Cloud bằng tài khoản có quyền quản trị.
2. Mở **Jira settings → Jira apps → DVCS accounts** (hoặc đường dẫn **Products/Integrations** trong giao diện khác).
3. Tìm Bitbucket workspace/account được kết nối.
4. Trong danh sách các repository, tìm repository cần sử dụng.
5. Đánh dấu **Smart Commits** trên **hàng của repository đó** để bật; bỏ dấu để tắt theo quy trình phê duyệt.
6. Xác minh trạng thái lưu và ghi lại repository nào đã bật.

**Lưu ý:** Quản trị viên có thể bật/tắt **riêng từng repository**. Khi repo `api-service` hoạt động nhưng `web-client` không hoạt động, đừng vội kết luận lỗi do Jira account: cần kiểm tra cờ Smart Commits của từng repo.

### 5.2. Mặc định cho repository mới

Trong **DVCS accounts**, mở menu **More actions (•••)** của tài khoản/workspace và chọn **Default repository settings** hoặc **Configure default repository settings**. Bật **Enable Smart Commits for all repositories** / **Enable Smart Commits on new repositories**, tùy nhãn giao diện.

Theo Atlassian, repository **mới** thêm vào Bitbucket workspace đã liên kết thường được bật Smart Commits mặc định, trừ khi quản trị viên thay đổi. **Thay đổi thiết lập mặc định chỉ áp dụng cho các repository được thêm sau đó**; đối với repo đã đồng bộ từ trước, phải kiểm tra và cập nhật riêng cột **Smart Commits**.

| Nơi cấu hình | Tác động | Điều cần kiểm tra |
| --- | --- | --- |
| **DVCS accounts → Default repository settings** | Mặc định đối với repo được thêm mới sau thời điểm thay đổi | Không tự suy ra repo cũ đã bật/tắt theo cờ mới. |
| **DVCS accounts → cột Smart Commits của repo** | Bật hoặc tắt cho một repository cụ thể | Chọn đúng workspace và repository; không sửa nhầm repo production. |
| **Bitbucket Workspace settings → Jira** | Kết nối hai ứng dụng | Kết nối không thay thế ánh xạ người dùng và quyền Jira. |

## 6. Kiểm tra ánh xạ danh tính: bước quan trọng nhất

### 6.1. Git ghi danh tính nào vào commit?

Một commit Git chứa thông tin **author**, **committer** và email liên quan; các trường này có thể khác người thực hiện `git push`. Khi Git tạo commit thông thường, `user.name` và `user.email` trong cấu hình Git có ảnh hưởng đến danh tính được ghi.

Jira Smart Commits yêu cầu email commit/committer dùng để xử lý lệnh khớp **chính xác một người dùng Jira**. Việc user có tên hiển thị giống nhau hoặc có cùng username trên Bitbucket/Jira **không đủ**. Nếu hai tài khoản Jira trùng email, Jira không thể ánh xạ duy nhất; nếu email không tồn tại trong Jira, lệnh cũng không được thực hiện.

Ví dụ:

| Thành phần | Giá trị minh họa | Kết luận |
| --- | --- | --- |
| Email trên Jira account của An | `an@company.example` | Danh tính Jira được kỳ vọng |
| `git config user.email` tại repository | `an@company.example` | Phù hợp để tạo commit mới |
| Email được ghi trong commit | `an@company.example` | Có thể ánh xạ nếu Jira chỉ có một user đúng email |
| Người push commit lên Bitbucket | `build-bot` hoặc người khác | **Không** tự thay đổi danh tính trong commit |
| Email alias trong Bitbucket | `an.dev@company.example` | Hỗ trợ ánh xạ commit với Bitbucket, không tự cho Jira nhận email khác |

### 6.2. Kiểm tra cấu hình Git trên máy

Tại bản clone của repository được giao:

```bash
# Giá trị hiệu lực trong repository hiện tại:
git config user.name
git config user.email

# Xem nguồn thiết lập: local/global/system (chỉ đọc):
git config --show-origin --get user.email

# Nếu muốn kiểm tra giá trị global được dùng mặc định:
git config --global --get user.email
```

**Không mặc định thay cấu hình global** cho toàn bộ máy khi bạn làm việc với nhiều tổ chức. Nếu cần sửa, chỉ đặt email của **tài khoản Jira được ủy quyền** tại repository liên quan:

```bash
# Chạy trong repository này; thay bằng email Jira thực tế của bạn:
git config --local user.name "An Nguyen"
git config --local user.email "an@company.example"

# Xác nhận lại:
git config --local --get user.email
```

Thao tác trên chỉnh **cấu hình cho commit tương lai**, không sửa metadata của các commit đã tạo. Nếu email trong commit vừa tạo sai, phải xử lý theo quy trình Git của nhóm; sửa lịch sử commit đã push có thể đổi hash, gây conflict và ảnh hưởng PR. **Không force-push lên nhánh chia sẻ** chỉ để thử Smart Commits.

### 6.3. Kiểm tra email của commit thực tế

```bash
# Xem cả author và committer của commit mới nhất:
git log -1 --format=fuller

# In riêng name/email để dễ so sánh:
git log -1 --format='author: %an <%ae>%ncommitter: %cn <%ce>'

# Nếu commit cần kiểm tra không phải HEAD, thay HASH_COMMIT bằng hash thật:
git show -s --format=fuller HASH_COMMIT
```

Khi điều tra, đối chiếu **metadata thực của commit được push**, không chỉ `git config user.email` hiện tại. Commit có thể được tạo trên máy khác, do CI bot tạo, cherry-pick, rebase hoặc mang author/committer khác nhau. Nếu hai email không giống nhau, xem thông báo lỗi Jira và tài liệu cơ chế ánh xạ của kết nối; không dự đoán danh tính chỉ từ tài khoản hiện đang đăng nhập Bitbucket.

### 6.4. Kiểm tra Jira account và quyền issue

Xác nhận với Jira admin rằng:

1. Có **đúng một Jira user** phù hợp với email trong commit.
2. User đó còn hiệu lực và được truy cập project/space chứa issue.
3. User có quyền **Browse Projects/đọc issue**, đồng thời quyền tương ứng với lệnh: **Add Comments** cho `#comment`, **Work On Issues/Log Work** cho `#time`, **Transition Issues** cho chuyển trạng thái.
4. Issue key đúng, issue tồn tại và workflow cho phép transition từ **trạng thái hiện tại**.
5. Với `#time`, **Time tracking** được bật và các điều kiện ghi worklog đã đáp ứng.

Bitbucket hiển thị commit dưới tên một user không chứng minh user đó có đủ quyền để tạo comment hoặc chuyển Jira issue. Việc thêm email alias trong Bitbucket có thể sửa cách hiển thị tác giả Bitbucket, nhưng không cấp quyền Jira.

## 7. Cú pháp Smart Commits và ví dụ thực tế

Cú pháp tổng quát theo Atlassian:

```text
<nội dung tùy ý> ISSUE-KEY <nội dung tùy ý> #LENH <tham số nếu có>
```

Ví dụ issue key `API-142`: gồm **ít nhất hai chữ cái in hoa**, dấu gạch nối và số. Smart Commits hỗ trợ định dạng issue key Jira mặc định; đặt sai chữ hoa/thường hoặc dùng ID không đúng định dạng có thể làm lệnh không chạy. **Mỗi lệnh Smart Commit phải nằm trên một dòng**; có thể kết hợp nhiều lệnh trên cùng dòng theo cú pháp được hỗ trợ nhưng nên tách riêng rõ ràng khi học để tránh nhập nhằng.

### 7.1. `#comment` — thêm comment vào Jira

```text
API-142 #comment Đã bổ sung unit test cho token hết hạn.
```

Khi xử lý thành công, Jira sẽ thêm comment lên issue `API-142` với nội dung theo sau `#comment`. Cần có user được ánh xạ và quyền tạo comment trên issue. Đây là hành động **ghi dữ liệu** vào Jira, nên chỉ thử trên issue được phép dùng để thực hành.

Ví dụ tạo commit với message:

```bash
# Giả sử đã sửa mã và staging những tệp đã kiểm tra:
git commit -m "API-142 #comment Đã bổ sung unit test cho token hết hạn."
```

Lệnh `git commit` tạo commit **local**; Smart Commits được xử lý khi commit xuất hiện trong repository đã được kết nối và đồng bộ. Nếu không có thay đổi được stage, Git có thể báo không có gì để commit; không tạo commit rỗng vào repository production chỉ để thử tính năng.

### 7.2. `#time` — ghi thời gian làm việc

```text
API-142 #time 30m Viết kiểm thử hồi quy
API-142 #time 1h 15m Sửa lỗi và kiểm tra quyền truy cập
```

Đơn vị theo tài liệu: `w` (tuần), `d` (ngày), `h` (giờ), `m` (phút), có thể dùng số thập phân. Nội dung sau thời lượng được đưa vào ghi chú worklog. Không cần thêm `#comment` để ghi chú trong worklog của lệnh `#time`.

Để thành công cần Jira **Time tracking** bật, người được ánh xạ có quyền log work và issue cho phép ghi thời gian. Không dùng `#time` cho công việc không được phân công hoặc để ghi thời gian giả.

### 7.3. Chuyển trạng thái workflow

Thay vì dùng một lệnh cố định `#transition Done`, Smart Commits dùng **tên transition của workflow** với dấu `#`. Ví dụ workflow có transition “Start Progress” hoặc “Close”:

```text
API-142 #start-progress
API-142 #close #comment Đã triển khai và kiểm tra xong
```

**Cách xác định tên hợp lệ:**

1. Mở Jira issue; xem trạng thái hiện tại.
2. Mở **View workflow** hoặc danh sách transition có thể thực hiện.
3. Chọn tên transition **đang khả dụng từ trạng thái hiện tại**.
4. Dùng lệnh phù hợp với tên transition; khi tên có dấu cách và cần phân biệt, thay bằng dấu gạch nối, ví dụ `#start-progress`.

Lưu ý:

- Với hai transition cùng bắt đầu bằng “Start” (ví dụ Start Progress và Start Review), `#start` có thể nhập nhằng: dùng tên cụ thể `#start-progress` hoặc `#start-review`.
- Nếu workflow yêu cầu nhập **trường bắt buộc** khác, Smart Commits có thể **thất bại âm thầm** vì không cung cấp được trường.
- Nếu bước chuyển yêu cầu **comment**, tài liệu Atlassian lưu ý **không kèm `#comment`** vào lệnh transition trong trường hợp này.
- Lệnh `#resolve` có thể kích hoạt transition phù hợp, nhưng **không đặt được giá trị Resolution** bằng Smart Commits.
- Người được ánh xạ phải có quyền chuyển trạng thái theo workflow; issue có thể yêu cầu thêm điều kiện/validator.

### 7.4. Điều không nên nhầm

| Thông điệp | Kết quả mong đợi |
| --- | --- |
| `API-142 Add token tests` | Liên kết commit với issue, **không** tạo comment. |
| `API-142 #comment Đã chạy unit test` | Thử tạo Jira comment. |
| `API-142 #time 30m Kiểm tra token` | Thử ghi worklog 30 phút, không phải tự chạy test. |
| `API-142 #start-progress` | Thử thực hiện transition mang tên tương ứng trong workflow. |
| PR title `API-142 Fix token validation` | Liên kết PR với Jira, không tự xử lý `#comment` hay `#time`. |
| `API-142 #transition Done` | **Không phải** cú pháp transition được tài liệu xác nhận; cần dùng tên transition thực. |

## 8. Thực hành kiểm tra ánh xạ và Smart Commit an toàn

**Bối cảnh minh họa:** Workspace Bitbucket `nhom-san-pham` có repository private `api-service-lab` đã kết nối với Jira Cloud site của nhóm. Jira có issue thử nghiệm `API-142`. Bạn được phép thêm comment vào issue này, còn việc chuyển trạng thái và log giờ phải có chấp thuận riêng.

### Bước 1 — Xác nhận từ Jira admin

Ghi lại:

- Jira Cloud site và key issue được phép thử.
- Repository xuất hiện trong **DVCS accounts** và cờ **Smart Commits** của repo đã bật.
- Tài khoản Jira được ánh xạ từ email commit có quyền **Add Comments**.
- Nếu muốn thử `#time` hoặc transition, xác nhận thêm Time tracking, quyền và transition được phép.

### Bước 2 — Xác minh metadata trước khi tạo commit

```bash
# Trong repository thử nghiệm đã clone:
git status
git config user.name
git config user.email
git log -1 --format='author: %an <%ae>%ncommitter: %cn <%ce>'
```

Nếu email chưa đúng, cập nhật `git config --local user.email` theo hướng dẫn mục 6 và **xác minh email Jira với quản trị viên**. Không sửa email của người khác hoặc tự cấu hình để giả danh user có nhiều quyền hơn.

### Bước 3 — Tạo thay đổi hợp lệ trên branch thử nghiệm

Tạo một sửa đổi nhỏ đã được nhóm cho phép (ví dụ bổ sung test hoặc tài liệu), rồi:

```bash
# Ví dụ branch cho issue đã được giao:
git switch -c docs/API-142-smart-commit-test
git status
git diff

# Chỉ stage tệp thử nghiệm mà bạn thực sự đã sửa:
git add docs/smart-commits.md
git commit -m "API-142 #comment Đã kiểm tra kết nối Smart Commits trên nhánh thử nghiệm."

# Xem metadata commit vừa tạo:
git log -1 --format=fuller

# Chỉ push khi được cấp Write và branch restrictions cho phép:
git push -u origin docs/API-142-smart-commit-test
```

Ví dụ giả định tệp `docs/smart-commits.md` đã tồn tại hoặc đã được tạo **trong repository thử nghiệm** như một thay đổi được phép. Nếu tệp không có hoặc không được giao, chọn tệp được nhóm phê duyệt; không stage hay commit mã ngoài phạm vi. Lệnh push đẩy commit lên Bitbucket, **không** đồng nghĩa comment Jira đã được ghi.

### Bước 4 — Kiểm tra kết quả trong Jira và Bitbucket

1. Mở commit trên Bitbucket; kiểm tra message chứa đúng `API-142` và `#comment`.
2. Mở Jira issue `API-142`; tìm commit trong **Development** sau khi đồng bộ.
3. Kiểm tra phần **Comments/Activity** của issue: comment có đúng nội dung và người thực hiện hay không?
4. Nếu commit hiện trong Development nhưng không có comment, tập trung điều tra **email metadata, quyền Jira, cú pháp và Smart Commits enabled**.
5. Nếu cả commit lẫn comment chưa xuất hiện trong Jira, kiểm tra **kết nối DVCS và đồng bộ repo** trước.
6. Kiểm tra email thông báo lỗi Smart Commits của Jira nếu có; không công khai dữ liệu nhạy cảm trong ticket hỗ trợ.

**Kết quả mong đợi:** Một Git commit được liên kết với issue và một comment được tạo bởi **đúng Jira user** có quyền. Nếu chỉ thấy commit được liên kết, bạn chưa hoàn thành kiểm tra Smart Commits.

### Bước 5 — Đóng thực hành

Không cần merge branch thử nghiệm vào `main`. Nếu nhóm muốn giữ commit và tạo PR để review, sử dụng quy trình PR/merge checks thông thường. Nếu muốn xóa branch/tài liệu thử nghiệm, chỉ làm sau khi được phép. Smart Commits có thể đã tạo comment hoặc worklog trong Jira; **xóa branch hoặc sửa commit sau đó không bảo đảm hoàn tác hành động Jira**.

## 9. Xử lý sự cố theo tầng

| Biểu hiện | Lớp cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Repository không xuất hiện trong Jira **DVCS accounts** | Workspace–Jira connection, quyền ứng dụng, đồng bộ | Xác nhận đúng Jira site và workspace, Grant access đủ, dùng Refresh repositories nếu cần. |
| Commit không xuất hiện trong Jira Development panel | Thiếu key, repo chưa sync, kết nối lỗi | Kiểm tra issue key đúng trong commit/branch/PR, repository đồng bộ và kết nối đúng site. |
| Commit xuất hiện trong issue nhưng `#comment` không tạo comment | Smart Commits bị tắt, email không khớp, thiếu quyền hoặc cú pháp sai | Kiểm tra cờ Smart Commits của repo, metadata commit, Jira user và Add Comments. |
| Lỗi **User not found by email** | Email commit không khớp Jira user hoặc trùng nhiều user | So sánh `git log -1 --format=fuller` với email Jira; nhờ admin kiểm tra ánh xạ duy nhất. |
| Bitbucket hiển thị **Author not mapped to Bitbucket users** | Email commit chưa khớp email/alias đã xác minh trên Bitbucket | Cập nhật Git email/alias theo chính sách; vẫn kiểm tra riêng ánh xạ Jira. |
| Người push đúng tài khoản nhưng Smart Commit chạy theo người khác hoặc thất bại | Metadata author/committer khác người push | Xem email trong commit thực tế; không dùng danh tính người push để suy ra quyền Jira. |
| `#time` không ghi worklog | Time tracking tắt, không có quyền log work, đơn vị thời gian sai | Kiểm tra cấu hình time tracking, quyền Jira và cú pháp `w/d/h/m`. |
| `#start` hoặc `#close` không chuyển issue | Sai tên transition, trạng thái hiện tại không cho phép, thiếu Transition Issues | Mở View workflow, dùng tên transition đúng và xác minh quyền/điều kiện. |
| Lệnh transition không báo lỗi nhưng không đổi trạng thái | Validator hoặc trường bắt buộc không được điền từ Smart Commit | Nhờ Jira admin kiểm tra workflow và điều kiện cần điền trong UI. |
| Repo mới hoạt động, repo cũ không | Thiết lập mặc định chỉ áp dụng repo mới, cờ repo cũ chưa bật | Bật Smart Commits riêng trên hàng repo cũ trong DVCS accounts. |
| Cùng commit xuất hiện qua nhiều fork nhưng lệnh chỉ chạy một lần | DVCS Connector xử lý Smart Commit **lần đầu gặp commit** | Không tạo thêm fork/push lại với kỳ vọng chạy hành động lần nữa; kiểm tra lịch sử xử lý. |
| Commit Git hợp lệ nhưng lệnh thất bại | Git và Jira có hai bước xử lý độc lập | Xem email lỗi Jira, log/thông tin hỗ trợ và kiểm tra từng điều kiện thay vì force-push. |

**Thứ tự điều tra nên dùng:** (1) thấy repo trên DVCS accounts → (2) thấy commit liên kết issue → (3) repo bật Smart Commits → (4) email commit khớp đúng một Jira user → (5) user có quyền thao tác → (6) cú pháp và workflow hợp lệ. Cách này tránh sửa Git history hoặc cấp quyền Jira quá mức khi chưa biết nguyên nhân.

## 10. Bảo mật và vận hành khi dùng Smart Commits

### 10.1. Rủi ro giả mạo email trong metadata Git

Git cho phép người tạo commit đặt metadata author/committer, và người `git push` có thể khác người được ghi trong commit. Atlassian cảnh báo rằng nếu chỉ dựa vào email này, một commit có thể được gán với Jira user có quyền cao hơn người thực sự push, dẫn đến **rủi ro leo thang quyền trong Jira** khi Smart Commits xử lý lệnh.

Biện pháp cần cân nhắc theo chính sách tổ chức:

- Chỉ bật Smart Commits trên những repository cần tính năng và đã đánh giá rủi ro.
- Kiểm soát quyền Write, branch restrictions và quy trình code review đối với mã/commit có thể được đồng bộ.
- Kiểm tra sự phù hợp của email commit với danh tính của người đóng góp, nhất là khi repository cho nhiều cộng tác viên.
- Không dùng email của quản trị viên hoặc service account đặc quyền làm email mặc định của nhóm.
- Rà soát audit trail trên Jira khi Smart Commit gây chuyển trạng thái bất thường.
- Nếu rủi ro spoofing không thể chấp nhận, quản trị viên có thể **tắt Smart Commits** và yêu cầu cập nhật Jira qua giao diện/quy trình automation được kiểm soát tốt hơn.

**Không xem Smart Commits là một cơ chế chứng minh danh tính bằng chữ ký số.** Nội dung commit và email metadata không thay thế xác thực, ủy quyền hay kiểm toán của Jira.

### 10.2. Giữ nguyên kỷ luật Git và PR

- Đặt issue key trong branch/commit/PR title để hỗ trợ truy vết.
- Dùng Smart Commit trên issue được phép tác động; review kỹ trước khi push vì lệnh có thể cập nhật Jira ngay khi commit được đồng bộ.
- Không để token, password, SSH key, thông tin cá nhân hoặc bí mật CI trong commit message hay comment.
- Không dùng `#time` để ghi thời gian thay người khác hoặc `#close` để đóng issue trước khi yêu cầu nghiệm thu được đáp ứng.
- Bitbucket Pipelines, merge checks, webhook và runner có cơ chế quyền riêng; một Smart Commit **không** tự thay thế kiểm thử, approval hoặc điều kiện merge.

## 11. Bài tập tình huống

**Tình huống A — Có liên kết, không có hành động.**

Commit message là `API-142 #comment Đã kiểm tra API`. Jira Development panel hiển thị commit nhưng không có comment. Tài khoản Jira của người push có quyền Add Comments, nhưng `git show -s --format=fuller` ghi committer email là `ci-bot@company.example`.

**Phân tích:** Jira xử lý danh tính theo metadata commit, **không chỉ tài khoản push**. Kiểm tra email `ci-bot@company.example` có ánh xạ **duy nhất** đến một Jira user và user đó có quyền hay không; đồng thời kiểm tra Smart Commits enabled, cú pháp và email lỗi. Không vội cấp Admin cho người push.

**Tình huống B — Repo mới chạy, repo cũ không.**

Hai repository cùng thuộc workspace và cùng nối Jira. Tùy chọn “Enable Smart Commits for all repositories” đã bật nhưng chỉ repo mới hoạt động.

**Phân tích:** Thiết lập này là **mặc định cho repository thêm mới**; repo cũ cần được bật riêng trong bảng DVCS accounts.

**Tình huống C — Chuyển trạng thái bị từ chối.**

Message là `API-142 #finish`. Jira issue đang ở `To Do` và workflow chỉ cho phép `Start Progress` từ trạng thái này.

**Phân tích:** `#finish` không hợp lệ từ trạng thái hiện tại. Xem workflow và dùng transition được phép, chẳng hạn `#start-progress` nếu đúng tên. Kiểm tra thêm quyền Jira và validator; không bỏ qua quy trình bằng cách đổi tên giả.

**Tình huống D — Tác giả trùng email trên Jira.**

Hai tài khoản Jira cùng email với commit. Smart Commit thất bại dù push và việc liên kết commit hoạt động.

**Phân tích:** Smart Commits yêu cầu email khớp **một user duy nhất**. Jira admin cần giải quyết sự trùng lặp, không thay `git config user.email` sang email giả để vượt kiểm soát.

### Câu hỏi tự kiểm tra

1. Chỉ đưa `API-142` vào commit message có tự tạo comment Jira không?
2. Smart Commits được bật trong trang nào của Jira Cloud? Cờ mặc định ảnh hưởng repo mới hay repo cũ?
3. Điều kiện ánh xạ email Git commit và Jira user là gì?
4. Tại sao người push và người Jira thực hiện hành động Smart Commit có thể khác nhau?
5. Khi nào dùng `#comment`, `#time` và `#start-progress`?
6. Vì sao không nên dùng `#transition Done` như lệnh mặc định?
7. Commit xuất hiện trong Development nhưng không chuyển issue: cần kiểm tra gì trước?
8. Những rủi ro bảo mật nào xuất hiện khi Git cho phép giả metadata email commit?

## 12. Checklist hoàn thành

- [ ] Tôi phân biệt được **liên kết Jira issue bằng key** với **Smart Commit có lệnh**.
- [ ] Tôi xác minh đúng Bitbucket workspace, Jira Cloud site và repository trong DVCS accounts.
- [ ] Tôi biết bật Smart Commits cho **từng repository** và hiểu cấu hình mặc định chỉ ảnh hưởng repo mới.
- [ ] Tôi xem được `git config user.email` và metadata author/committer của commit thực tế.
- [ ] Tôi hiểu email commit phải khớp **duy nhất một Jira user**; Bitbucket email aliases không thay thế việc kiểm tra này.
- [ ] Tôi xác định được quyền Jira cần thiết cho comment, worklog và transition.
- [ ] Tôi biết cú pháp `#comment`, `#time` và cách lấy tên transition hợp lệ từ workflow.
- [ ] Tôi biết kiểm tra cả **Development panel** lẫn **Comments/Work Log/Status** để xác minh kết quả.
- [ ] Tôi có thể xử lý lỗi không tìm thấy user theo email, thiếu quyền, sai cú pháp, thiếu đồng bộ hoặc workflow không hợp lệ.
- [ ] Tôi hiểu rủi ro spoofing metadata Git, không dùng email đặc quyền và không thay đổi production để thử nghiệm.

Khi cấu hình đúng, Smart Commits giúp nối lịch sử Git, pull request và hoạt động Jira, giảm thao tác cập nhật thủ công. Nhưng việc **ánh xạ đúng danh tính, phân quyền tối thiểu và xác minh kết quả** là điều kiện cần để tính năng này hỗ trợ cộng tác mà không làm suy yếu quy trình code review, merge checks và Bitbucket Pipelines.

## Tài liệu tham khảo chính thức

- [Connect Bitbucket Cloud to Jira Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/)
- [Enable Smart Commits — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/)
- [Use Smart Commits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-commits/)
- [Process work items with Smart Commits — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/process-issues-with-smart-commits/)
- [DVCS Smart Commits are not working due to User not found by email — Atlassian Support](https://support.atlassian.com/jira/kb/dvcs-smart-commits-are-not-working-due-to-user-not-found-by-email/)
- [Set email aliases — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-email-aliases/)
- [Use Jira Cloud with Bitbucket — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/)
