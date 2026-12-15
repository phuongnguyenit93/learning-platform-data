# Tạo pull request trong cùng repository hoặc từ fork

Trong Bitbucket, **pull request (PR)** là đề nghị hợp nhất thay đổi từ một nhánh nguồn (*source branch*) vào nhánh đích (*destination branch*), kèm nội dung thay đổi, thảo luận, kiểm thử và quyết định của người rà soát. Người viết mã có thể tạo PR bằng **hai cách cộng tác phổ biến**: tạo nhánh trên **cùng repository** hoặc tạo nhánh trên **fork**, tức repository được sao chép theo cơ chế fork và có quan hệ với repository gốc. Cả hai cách đều dùng Git và quy trình review, nhưng khác nhau về quyền đẩy mã, vị trí lưu nhánh và cách đồng bộ.

Bài học thuộc chương **Pull request** của mô-đun **`COLLABORATION_BITBUCKET`**. Mục tiêu là giúp nhóm phối hợp trên workspace, repository, branch, PR và code review; đồng thời hiểu ảnh hưởng của quyền truy cập, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật khi đề xuất thay đổi trước khi phát hành.

> **Phạm vi:** Ví dụ tập trung vào **Bitbucket Cloud**. Tên nút và chính sách tạo fork/PR có thể thay đổi theo phiên bản, quyền repository, cài đặt workspace và loại repository (riêng tư/công khai). Bitbucket Data Center có khả năng PR từ fork nhưng giao diện và thiết lập quyền khác; hãy đối chiếu môi trường thực tế. Tất cả workspace, repository, tên branch và commit trong bài là ví dụ.

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa PR nội bộ cùng repository và PR từ fork.
2. Chọn quy trình phù hợp với quyền `read`/`write`, vai trò thành viên hay người đóng góp bên ngoài.
3. Thực hành tạo nhánh, commit, push và mở PR đúng repository nguồn/đích.
4. Thiết lập `origin` và `upstream` khi làm việc trên fork; cập nhật nhánh khi repository gốc thay đổi.
5. Đọc và xử lý kiểm tra PR, yêu cầu reviewer, xung đột merge và các giới hạn bảo mật của Pipelines đối với mã không tin cậy.
6. Nhận diện sự cố phổ biến như chọn nhầm nhánh đích, không có quyền push, fork đã lỗi thời hoặc pipeline không chạy.

## 2. Hiểu ba khái niệm trước khi bắt đầu

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Repository gốc (upstream repository)** | Kho mã chính do đội sở hữu và dùng làm điểm tích hợp thay đổi. | `acme-engineering/payments-api` |
| **Branch trên repository** | Con trỏ Git đến dòng lịch sử commit bên trong chính repository đó. | `feature/PAY-142-refund` |
| **Fork** | Repository riêng có liên hệ fork với repository gốc, cho phép người đóng góp phát triển mà không cần quyền push trực tiếp lên gốc. | `contributor-demo/payments-api` |

Đừng nhầm **fork** với **branch**. Một branch là một tham chiếu trong repository; fork là một repository khác, có người sở hữu và quyền truy cập riêng. Cũng không nên nhầm **Git fork** trên Bitbucket với thao tác `git clone`: clone là bản sao ở máy cá nhân, còn fork là repository do Bitbucket quản lý.

PR có hai đầu:

- **Source repository/branch:** nơi commit cần đóng góp đang tồn tại, ví dụ `payments-api:feature/PAY-142-refund`.
- **Destination repository/branch:** nơi muốn tích hợp, thường là `acme-engineering/payments-api:main`.

Khi PR được merge, thay đổi đi **từ source đến destination**. Không phải cứ đứng trên trang fork là destination tự động đúng. Cần kiểm tra rõ cả repository, branch và diff ở màn hình tạo PR.

## 3. Chọn PR cùng repository hay từ fork?

| Tiêu chí | PR trong cùng repository | PR từ fork |
| --- | --- | --- |
| **Ai thường dùng?** | Thành viên đội được phép push nhánh tính năng lên repository chung. | Người chưa có quyền ghi repository gốc, cộng tác viên bên ngoài hoặc nhóm cần tách quyền ghi. |
| **Nơi lưu branch nguồn** | Chính repository đích, ví dụ `acme-engineering/payments-api`. | Repository fork, ví dụ `contributor-demo/payments-api`. |
| **Quyền Git cần thiết** | Thường cần quyền `write` trên repository chung và được phép tạo/push branch. | Cần quyền truy cập mã gốc để fork, quyền ghi trên fork của mình; không nhất thiết có quyền ghi kho gốc. |
| **Remote thường dùng** | Một remote `origin` trỏ tới kho chung. | `origin` trỏ fork; `upstream` trỏ kho gốc để fetch. |
| **Nơi PR cần merge vào** | Branch đích trên cùng kho, thường `main`. | Branch đích trên kho gốc, thường `main`. |
| **Tác động của quyền** | Thành viên có thể đã có quyền push một số branch chung. | Quyền ghi trên fork không cấp quyền push/merge repository gốc. |
| **Duy trì branch** | Đồng bộ trực tiếp với `origin/main`. | Đồng bộ thay đổi từ `upstream/main` vào branch trên fork. |
| **Kiểm soát bảo mật** | Vẫn cần review và CI đối với thay đổi nội bộ. | Cần xem mã từ fork là đầu vào có thể không tin cậy; kiểm soát quyền chạy CI và secret kỹ hơn. |

**Nguyên tắc chọn:** Nếu đội đã cấp quyền `write` đúng phạm vi và dùng branch restrictions để bảo vệ `main`, PR cùng repository là quy trình đơn giản. Nếu người đóng góp không có quyền ghi kho gốc, fork tạo không gian làm việc riêng rồi đề xuất thay đổi qua PR. Không nên cấp quyền quản trị repository chỉ để một người có thể gửi PR.

> **Giới hạn quan trọng:** Không phải mọi repository đều cho phép fork. Quản trị viên có thể hạn chế fork theo quyền, loại kho hoặc chính sách tổ chức; repository riêng tư có quy định truy cập riêng. Nếu không thấy thao tác **Fork** hoặc không thể chọn repository đích khi mở PR, hãy kiểm tra chính sách và quyền thay vì cố sao chép mã vào một repository không được phép.

## 4. Vòng đời PR dùng chung cho cả hai cách

```mermaid
flowchart TD
    A["Xác định yêu cầu và quyền truy cập"] --> B{"Có quyền push branch lên repo gốc?"}
    B -->|"Có và nhóm cho phép"| C["Tạo branch trên cùng repository"]
    B -->|"Không; fork được phép"| D["Tạo fork và branch trên fork"]
    C --> E["Sửa mã, kiểm thử, commit và push"]
    D --> E
    E --> F["Chọn đúng source và destination khi mở PR"]
    F --> G["Mô tả thay đổi, chọn reviewer"]
    G --> H["CI, review và merge checks"]
    H -->|"Cần sửa/kiểm thử lỗi"| E
    H -->|"Đạt điều kiện"| I["Người có quyền thực hiện merge"]
    I --> J["Xác minh tích hợp và phát hành theo quy trình"]
```

Lưu ý: Merge checks có thể yêu cầu số lượt approval, các task đã giải quyết hoặc build đạt; **khả năng chặn merge thực tế** phụ thuộc chính sách và gói Bitbucket đang dùng. Người có quyền mở PR không mặc nhiên có quyền merge. CI báo thành công cũng không thay thế code review.

## 5. Quy trình A — Tạo PR trong cùng repository

Giả sử thành viên đội Payments có quyền đóng góp vào repository `acme-engineering/payments-api`. Quy tắc nhóm là không push trực tiếp vào `main`; mọi thay đổi đi qua PR.

### 5.1. Clone và tạo branch

```bash
# Clone repository gốc; cần có quyền đọc và SSH đã được cấu hình.
git clone git@bitbucket.org:acme-engineering/payments-api.git
cd payments-api

# Đồng bộ tham chiếu nhánh mặc định.
git fetch origin

# Tạo nhánh tính năng từ trạng thái origin/main mới được fetch.
git switch -c feature/PAY-142-refund origin/main

# Xem nhánh và trạng thái làm việc.
git branch --show-current
git status
```

Nếu repository dùng nhánh mặc định khác `main`, thay bằng nhánh được nhóm xác định. Tên branch `feature/PAY-142-refund` chỉ là quy ước ví dụ; một số dự án dùng `bugfix/`, mã ticket hoặc chuẩn tên khác.

### 5.2. Sửa mã, tự kiểm tra và push

Sau khi hoàn thành thay đổi:

```bash
# Kiểm tra diff và khoảng trắng/lỗi vá trước commit.
git diff
git diff --check

# Chọn có chủ đích những phần cần commit.
git add -p
git commit -m "Validate refund ownership before processing"

# Đẩy branch nguồn lên repository chung.
git push -u origin feature/PAY-142-refund
```

`git add -p` giúp rà soát các hunk trước khi stage; nếu tệp hoàn toàn mới, dùng `git add <path-to-new-file>` theo nhu cầu. Chạy test/lint thực tế của dự án trước khi tạo PR; ví dụ không giả định mọi repository dùng cùng công cụ kiểm thử.

Nếu `git push` bị từ chối vì thiếu quyền hoặc branch restrictions, xác nhận tài khoản/SSH key, repository, tên nhánh và chính sách. Không chuyển sang tài khoản admin hoặc tắt quy tắc nhánh để “làm cho xong”.

### 5.3. Mở PR trên Bitbucket Cloud

1. Mở repository **`acme-engineering/payments-api`** trong Bitbucket.
2. Vào **Pull requests** rồi chọn **Create pull request** (hoặc thao tác tương đương).
3. Chọn **source** là `feature/PAY-142-refund` trong repository này.
4. Chọn **destination** là `main` trong **cùng repository**.
5. Đọc phần diff và kiểm tra rằng thay đổi mong muốn đang đi vào đúng nhánh đích.
6. Nhập tiêu đề rõ hành vi, mô tả vấn đề, kiểm thử, tác động/rủi ro, liên kết ticket và cách triển khai khi cần.
7. Chọn reviewer phù hợp; xem các kiểm tra CI/PR và tạo PR.

Một PR tốt có thể có nội dung:

```markdown
## Mục tiêu
Chặn hoàn tiền nếu người yêu cầu không sở hữu giao dịch.

## Thay đổi
- Xác minh quyền sở hữu từ danh tính đã xác thực ở server.
- Trả về phản hồi lỗi phù hợp cho yêu cầu không được phép.
- Bổ sung test cho người dùng khác chủ sở hữu.

## Kiểm thử
- Unit test và integration test liên quan đã chạy.
- Theo dõi trạng thái Bitbucket Pipelines trên commit cuối cùng của PR.

## Rủi ro và triển khai
- Kiểm tra tác động đến client đang xử lý mã lỗi cũ.
- Theo dõi log lỗi sau phát hành và có phương án revert khi cần.
```

PR sẽ trở thành nơi trao đổi về **những commit đã push**, không phải các thay đổi còn nằm riêng trên máy người viết. Khi reviewer yêu cầu sửa, tác giả chỉnh branch, commit và push tiếp; Bitbucket cập nhật PR gắn với branch nguồn.

## 6. Quy trình B — Tạo PR từ fork

Giả sử cộng tác viên `contributor-demo` có quyền đọc repository `acme-engineering/payments-api`, nhưng **không có quyền push** vào repository gốc. Nếu chính sách cho phép fork, cộng tác viên có thể tạo một fork trong không gian được phép rồi mở PR về repo gốc.

### 6.1. Tạo fork trên Bitbucket

1. Mở repository gốc `acme-engineering/payments-api`.
2. Chọn **Fork** ở giao diện repository (vị trí có thể khác theo UI).
3. Chọn workspace/điểm đến mà tài khoản có quyền tạo fork.
4. Kiểm tra tên, mô tả và **mức hiển thị/quyền riêng tư** của fork theo chính sách.
5. Hoàn tất, mở trang fork và xác nhận quan hệ với repository gốc.

Ở ví dụ này, URL clone của fork là `git@bitbucket.org:contributor-demo/payments-api.git`. Tên workspace `contributor-demo` là minh họa, không phải Bitbucket username bắt buộc trùng với workspace hoặc tên fork.

Không nên thay thế thao tác fork bằng cách tạo một repository bất kỳ rồi copy/paste mã: repository tự tạo không nhất thiết có quan hệ fork mà Bitbucket dùng để đề xuất PR xuyên repository. Nếu chính sách cấm fork kho riêng tư, hãy đề xuất chủ kho cấp quyền đóng góp phù hợp hoặc dùng quy trình được tổ chức phê duyệt.

### 6.2. Clone fork và cấu hình upstream

```bash
# Clone fork: 'origin' mặc định trỏ tới fork của người đóng góp.
git clone git@bitbucket.org:contributor-demo/payments-api.git
cd payments-api

# Thêm remote tới repository gốc để lấy cập nhật.
git remote add upstream git@bitbucket.org:acme-engineering/payments-api.git

# Xem cả hai remote trước khi thao tác.
git remote -v

# Fetch trạng thái hiện tại của repository gốc.
git fetch upstream

# Tạo branch trên fork từ upstream/main.
git switch -c feature/PAY-142-refund upstream/main
```

Ý nghĩa của hai remote:

| Remote Git | Trỏ tới đâu? | Tác vụ chính |
| --- | --- | --- |
| **`origin`** | Fork `contributor-demo/payments-api`. | Push branch của người đóng góp và fetch từ fork. |
| **`upstream`** | Repository gốc `acme-engineering/payments-api`. | Fetch nhánh gốc, xem commit mới để đồng bộ. |

Tên `upstream` là **quy ước Git phổ biến**, có thể chọn tên khác. `git remote add upstream` chỉ thêm địa chỉ remote trong bản clone, **không cấp quyền ghi** repository gốc. Một người vẫn có thể fetch từ kho gốc và chỉ được push lên fork.

### 6.3. Sửa mã và push lên fork

```bash
# Sửa mã trong repository hiện tại và chạy test phù hợp.
git status
git diff --check
git add -p
git commit -m "Validate refund ownership before processing"

# Đẩy branch lên fork, không đẩy vào upstream.
git push -u origin feature/PAY-142-refund
```

Khi làm việc ở fork, sai lầm thường gặp là `git push upstream ...`: nếu không có quyền, server sẽ từ chối; nếu vô tình có quyền rộng hơn mong đợi, thao tác có thể đẩy vào kho gốc ngoài quy trình. Luôn xem `git remote -v` và kiểm tra repository nhận push.

### 6.4. Mở PR từ fork về repository gốc

Trên Bitbucket Cloud, có thể bắt đầu từ trang fork hoặc trang repository gốc, tùy giao diện và quyền được cấp. Ở màn hình **Create pull request**, kiểm tra đầy đủ:

- **Source repository:** `contributor-demo/payments-api` (fork).
- **Source branch:** `feature/PAY-142-refund` (branch đã push lên fork).
- **Destination repository:** `acme-engineering/payments-api` (repository gốc).
- **Destination branch:** `main` (nhánh tích hợp do đội xác định).

Nếu UI cung cấp bộ chọn repository, chọn đúng kho nguồn/đích. Nếu không có lựa chọn repository gốc, kiểm tra fork có quan hệ đúng, tài khoản có quyền đọc kho gốc, chính sách fork/PR và giới hạn phiên bản; không kết luận rằng việc push lên fork đã tự động tạo PR trên kho gốc.

Sau khi xác nhận nguồn/đích, nhập nội dung tương tự PR nội bộ, chỉ định reviewer hoặc để maintainers phối hợp lựa chọn theo quy trình, rồi tạo PR. Người có quyền quản lý/review trên repository gốc sẽ đánh giá PR. Người đóng góp vẫn sửa trên branch thuộc fork và `git push origin ...`; **các commit mới trên source branch** thường xuất hiện trong PR đang mở.

## 7. Đồng bộ fork khi repository gốc thay đổi

Fork và repository gốc có lịch sử liên quan nhưng **không tự đồng bộ mọi commit mới** theo Git. Khi `upstream/main` tiến lên sau nhiều PR khác, branch của fork có thể bị tụt phía sau và xuất hiện xung đột khi merge.

### 7.1. Cập nhật nhánh làm việc

Với nhánh đang có PR, có thể chọn merge cập nhật từ repository gốc để giữ lịch sử đã chia sẻ:

```bash
git fetch upstream
git switch feature/PAY-142-refund
git merge upstream/main

# Nếu có conflict: chỉnh tệp, kiểm thử, git add rồi git commit khi được yêu cầu.
git status

# Khi merge hoàn tất, đẩy cập nhật lên fork.
git push origin feature/PAY-142-refund
```

Nếu `git merge` báo xung đột, **dừng để giải quyết xung đột trước**, không tiếp tục `git push` trong trạng thái chưa hợp nhất. Đọc hai phía thay đổi, chỉnh mã phù hợp, chạy test và hoàn thành merge. Trong trường hợp nhóm quy định rebase để giữ lịch sử tuyến tính, có thể dùng `git rebase upstream/main` **theo quy trình của nhóm**, nhưng cần hiểu rằng rebase viết lại commit và có thể cần force push có điều kiện. Không force push lên nhánh nhiều người đang sử dụng mà chưa phối hợp.

### 7.2. Đồng bộ nhánh mặc định của fork

Nếu muốn duy trì `main` trên fork theo repository gốc:

```bash
git fetch upstream
git switch main
git merge --ff-only upstream/main
git push origin main
```

`--ff-only` chỉ thành công khi lịch sử fork có thể fast-forward; nó **từ chối thay đổi** nếu nhánh fork đã có commit khác. Đây là tín hiệu cần kiểm tra lịch sử trước khi quyết định merge/rebase. Không dùng reset cứng hoặc force push để “ép đồng bộ” khi chưa rõ đang giữ công việc của ai.

### 7.3. Khi nào cần cập nhật?

- PR bị báo **out of date**, nhánh đích có commit mới hoặc merge có xung đột.
- Kiểm thử phải chạy lại trên nền mã hiện tại theo quy định của nhóm.
- Reviewer yêu cầu xử lý tương thích với thay đổi đã merge ở repository gốc.
- PR thay đổi phạm vi lớn hoặc tồn tại lâu, cần kiểm chứng lại trước khi merge.

Cần phân biệt **PR vẫn có thể merge được** với **PR đã kiểm thử trên revision đích mới nhất**. Merge checks có thể yêu cầu điều kiện khác nhau theo chính sách. Sau khi cập nhật branch, kiểm tra pipeline, comment và approval có cần xem xét lại hay không.

## 8. Review, merge checks và quyền merge

Tạo PR chỉ là **đề xuất**, không phải hành động tích hợp ngay. Quy trình điển hình:

1. Tác giả đẩy commit và mở PR với mô tả đầy đủ.
2. Bitbucket hiển thị diff; Pipelines hoặc dịch vụ kiểm thử thực thi khi được cấu hình.
3. Reviewer đọc thay đổi, đặt câu hỏi, yêu cầu bổ sung test hoặc chỉnh mã.
4. Tác giả cập nhật branch nguồn (trên cùng repository hoặc fork), trả lời comment và yêu cầu review lại khi cần.
5. Hệ thống và người có quyền merge kiểm tra approval, task review, build status, branch restrictions và các check khác thực sự được hỗ trợ.
6. Người được phép thực hiện merge vào repository đích; sau đó nhóm theo dõi pipeline/triển khai và dọn branch theo quy trình.

**Approval không đồng nghĩa với quyền merge.** Người đóng góp từ fork có thể được trao quyền gửi PR mà không có quyền thay đổi nhánh `main` của kho gốc. Dù là PR nội bộ, người có quyền `write` cũng có thể bị branch restrictions chặn push trực tiếp và bị merge checks chặn merge.

### 8.1. Cẩn trọng với Pipelines từ fork

Mã trong PR từ fork có thể được đóng góp bởi người chưa được tổ chức tin cậy. Nếu tự động chạy script của PR bằng runner có quyền mạng nội bộ hoặc credential production, script độc hại có thể cố truy cập secret hoặc tài nguyên nhạy cảm.

| Rủi ro | Cách kiểm soát |
| --- | --- |
| PR thay đổi script build rồi đọc biến nhạy cảm. | Hạn chế secret trên job chạy mã chưa tin cậy; không mặc định đưa deployment credentials vào pipeline PR. |
| Fork PR kích hoạt runner nội bộ có quyền cao. | Dùng runner được cô lập, quyền hệ điều hành và mạng tối thiểu, không mount credential không cần thiết. |
| Người đóng góp nhận được kết quả build từ nguồn không đáng tin. | Chỉ tin trạng thái kiểm thử từ pipeline/công cụ có nguồn và cấu hình được xác minh. |
| Bot tự sửa pipeline và tìm cách merge nhanh. | Bảo vệ nhánh đích, yêu cầu review độc lập đối với mã và cấu hình CI/CD, áp dụng merge checks. |
| Tích hợp webhook phát hành ngay khi thấy sự kiện PR. | Xác minh chữ ký/sự kiện, repository và trạng thái merge; áp dụng quyền triển khai độc lập. |

Khả năng tự chạy Pipelines cho PR từ fork, nguồn secret có thể truy cập và hành vi kích hoạt có thể phụ thuộc cài đặt, gói và phiên bản. **Không giả định mọi fork PR đều được tự chạy hoặc luôn được giữ secret an toàn**; phải kiểm tra cấu hình cụ thể của tổ chức. Dùng nhánh/runner thử nghiệm để xác minh thực tế.

### 8.2. Tài khoản dịch vụ và fork

Nếu bot cần đề xuất thay đổi nhiều repository, có thể dùng mô hình tạo branch trên repository mà bot được cấp quyền ghi, hoặc tạo fork theo chính sách. Chọn mô hình **theo quyền tối thiểu**:

- Bot chỉ cần đọc mã: access key/token có quyền đọc, không cấp quyền push.
- Bot cần mở PR: cấp quyền tạo branch/push trên phạm vi thích hợp và scope API PR thực sự cần.
- Bot không cần merge vào `main` hoặc chỉnh branch restrictions: không cấp quyền quản trị chỉ để PR chạy được.
- Dùng credential riêng cho build, cập nhật mã và triển khai; không dùng token workspace admin cho mọi tác vụ.

## 9. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Không push được nhánh vào repository gốc. | Thiếu quyền write, sai SSH key, branch restrictions hoặc remote. | Kiểm tra danh tính, quyền, nhánh và remote; nếu được phép, dùng fork thay vì yêu cầu admin rộng. |
| Không thấy nút **Fork**. | Chính sách workspace/repository, quyền, loại repository hoặc UI khác. | Kiểm tra với owner/admin, không tạo bản copy trái chính sách. |
| PR mở nhưng hướng merge ngược. | Chọn nhầm source và destination. | Kiểm tra lại repository, branch, diff; sửa lựa chọn nếu UI cho phép hoặc đóng/tạo PR đúng. |
| PR từ fork không thấy repository đích. | Fork sai nguồn, thiếu quyền đọc, hạn chế chính sách hoặc bộ chọn trong UI. | Kiểm tra quan hệ fork, quyền, workspace và hướng dẫn phiên bản. |
| Push lên `origin` không cập nhật PR. | `origin` trỏ sai kho hoặc push nhầm branch; PR lấy nguồn từ nhánh khác. | Xem `git remote -v`, `git branch -vv` và nguồn PR. |
| PR “out of date” hoặc conflict. | Nhánh đích đã thay đổi sau khi branch được tạo. | Fetch `upstream` hoặc `origin`, merge/rebase theo quy trình, xử lý conflict, push và chạy lại test. |
| PR không chạy CI. | Trigger pipeline chưa được cấu hình, fork PR hạn chế, runner lỗi hoặc thiếu quyền. | Kiểm tra config, quyền, trigger và trạng thái runner; không đánh dấu “đã test” khi job chưa chạy. |
| Đã có approval nhưng không merge được. | Chưa đủ merge checks, task chưa xong, build lỗi hoặc người thao tác thiếu quyền. | Xem trạng thái chi tiết trên PR và chính sách thực thi, sửa đúng nguyên nhân. |
| Link PR/tệp không mở được với reviewer. | Reviewer thiếu quyền xem repository/fork hoặc link tới workspace sai. | Xác minh quyền truy cập và URL, không công khai repo để giải quyết nhanh. |
| PR từ fork vô tình chứa secret. | Secret bị commit hoặc in vào log CI. | Thu hồi/xoay vòng secret, xử lý lịch sử/log theo quy trình; dừng merge đến khi rủi ro được xử lý. |

Khi chẩn đoán, hãy xác định **nơi lỗi xảy ra**: ở máy Git của tác giả, ở repository nguồn, ở repository đích, trong cấu hình PR hay trong hạ tầng CI. Một lỗi pipeline không nhất thiết là lỗi quyền Git; một lỗi `Permission denied` khi push không đồng nghĩa với việc Bitbucket không hỗ trợ PR từ fork.

## 10. Thực hành: đóng góp sửa lỗi bằng hai mô hình

### 10.1. Bối cảnh

Nhóm Payments cần xử lý yêu cầu `PAY-142`: API hoàn tiền phải kiểm tra danh tính người dùng đã xác thực trước khi cho phép hoàn tiền một giao dịch.

**Kịch bản A:** An là lập trình viên nội bộ, có quyền push branch trên `acme-engineering/payments-api`. **Kịch bản B:** Bình là cộng tác viên có quyền đọc nhưng không có quyền ghi repository gốc; chính sách cho phép Bình fork.

### 10.2. Bài tập A — PR cùng repository

1. Tạo branch `feature/PAY-142-refund` từ `origin/main`.
2. Viết logic xác thực quyền sở hữu giao dịch và test trường hợp không được phép.
3. Commit, push lên `origin` và mở PR từ branch đó vào `main` trên cùng repository.
4. Điền mô tả, chọn reviewer, quan sát CI và trả lời ít nhất một comment giả lập.
5. Xác minh branch restrictions ngăn push trực tiếp `main` nếu chính sách nhóm yêu cầu.

**Kết quả mong đợi:** PR chỉ có một repository nguồn/đích, nhưng hai branch khác nhau; tác giả vẫn không được merge nếu chưa đủ điều kiện.

### 10.3. Bài tập B — PR từ fork

1. Tạo fork hợp lệ từ `acme-engineering/payments-api` sang workspace thử nghiệm được duyệt.
2. Clone fork; cấu hình `upstream` tới repository gốc và kiểm tra `git remote -v`.
3. Fetch `upstream/main`, tạo branch `feature/PAY-142-refund` trên bản clone, viết test, commit và push **vào fork**.
4. Mở PR với source repository = **fork**, destination repository = **repository gốc**, destination branch = `main`.
5. Giả lập upstream có thêm commit; cập nhật branch từ `upstream/main`, xử lý conflict nếu có rồi push lại fork.
6. Kiểm tra tác giả không thể tự push `main` của repo gốc, và CI từ mã fork không có credential production.

**Kết quả mong đợi:** PR liên kết hai repository có quan hệ fork; người đóng góp cập nhật source branch trên fork, nhóm sở hữu repository gốc review và merge theo chính sách.

### 10.4. Bảng tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Nguồn/đích chính xác | Xác định được source/destination repository và branch, không nhầm chiều merge. |
| Quyền tối thiểu | Tác giả A chỉ có quyền cần thiết trên nhánh; tác giả B không cần quyền write kho gốc. |
| Lịch sử Git rõ ràng | Có commit mô tả rõ ràng, diff không chứa sửa đổi ngoài phạm vi. |
| Review có thể thực hiện | PR có mô tả, reviewer, bằng chứng test và cách phản hồi comment. |
| Fork đồng bộ được | Có `origin` và `upstream` đúng, biết fetch/merge để cập nhật branch. |
| CI/CD an toàn | PR chạy kiểm thử theo chính sách, không làm lộ secret/credential triển khai. |
| Merge hợp lệ | Người merge có quyền và các checks được cấu hình đã đạt. |

## 11. Checklist trước khi bấm Create pull request

**Chọn nguồn và đích**

- [ ] Đúng workspace và repository cần phát triển.
- [ ] Đã quyết định dùng branch cùng repository hay fork theo quyền hiện có.
- [ ] Nếu dùng fork: fork đúng nguồn, `origin` trỏ fork và `upstream` trỏ repository gốc.
- [ ] Source repository/branch chứa các commit muốn đề xuất.
- [ ] Destination repository/branch là nơi nhóm muốn merge thay đổi.
- [ ] Đã xem diff và xác nhận không có commit hoặc tệp không liên quan.

**Chất lượng PR**

- [ ] Tiêu đề mô tả hành vi; phần mô tả nêu yêu cầu, thay đổi và rủi ro.
- [ ] Có test phù hợp và kết quả kiểm thử được ghi rõ, không giả định pipeline đã chạy.
- [ ] Không có token, SSH private key, dữ liệu riêng tư hay credential trong commit/log.
- [ ] Đã chọn người rà soát hoặc tuân theo quy trình phân công reviewer.
- [ ] Biết branch restrictions và merge checks của nhánh đích.

**Sau khi mở PR**

- [ ] Theo dõi comment, task và build status.
- [ ] Khi sửa: commit/push đúng **source branch** của PR.
- [ ] Khi nhánh đích thay đổi: cập nhật branch và kiểm thử lại theo chính sách.
- [ ] Không dùng quyền quản trị để né review hoặc đưa secret vào job chạy mã từ fork chưa tin cậy.
- [ ] Sau merge: xác minh pipeline phát hành, liên kết ticket và dọn branch khi thích hợp.

## 12. Ghi nhớ

**PR trong cùng repository** phù hợp với thành viên có quyền push nhánh vào kho chung; **PR từ fork** cho phép người không có quyền ghi kho gốc đóng góp qua repository riêng. Trong cả hai mô hình, luôn xác định đúng **source repository/branch → destination repository/branch**, chuẩn bị diff rõ ràng, chạy kiểm thử, mời reviewer và tuân thủ merge checks. Khi dùng fork, nhớ `origin` là fork và `upstream` là kho gốc, đồng bộ khi `main` thay đổi và bảo vệ CI khỏi secret hoặc quyền triển khai không cần thiết. Tạo PR là bước **đề xuất và rà soát thay đổi**; việc merge và phát hành vẫn phụ thuộc quyền, chính sách và kết quả kiểm tra của nhóm.
