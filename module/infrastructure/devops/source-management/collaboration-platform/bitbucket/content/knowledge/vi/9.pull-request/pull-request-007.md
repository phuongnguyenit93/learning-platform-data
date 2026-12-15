# Thêm người rà soát và quản lý người tham gia

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, pull request (PR) là nơi nhóm trao đổi và đánh giá thay đổi trước khi tích hợp mã vào nhánh đích. Một PR có thể liên quan đến tác giả, reviewer, người bình luận, người phê duyệt, người theo dõi thông báo và các hệ thống tự động như Bitbucket Pipelines, webhook, runner hoặc Jira.

Chọn đúng reviewer giúp mã được đánh giá bởi người hiểu phần thay đổi. Theo dõi đúng participants giúp nhóm biết ai đang đóng góp ý kiến và trạng thái review ra sao. Hai khái niệm này liên quan nhưng không đồng nghĩa.

Sau bài học, bạn có thể:

1. Phân biệt **author**, **reviewer**, **participant** và **watcher** của một PR.
2. Thêm hoặc gỡ reviewer khi tạo PR và khi PR đã mở trên Bitbucket Cloud.
3. Cấu hình **Default reviewers** ở repository/project và dùng **CODEOWNERS** để đề xuất reviewer theo tệp được thay đổi.
4. Theo dõi participant, bình luận, task, trạng thái phê duyệt và thông báo trong PR.
5. Kết hợp reviewer với merge checks, branch restrictions và CI/CD để kiểm tra thay đổi trước khi merge.
6. Xử lý trường hợp người cần review không xuất hiện, không nhận thông báo hoặc không thể gỡ khỏi danh sách reviewer.

> **Phạm vi:** Bài học áp dụng cho **Bitbucket Cloud** tại https://bitbucket.org. Bitbucket Data Center có giao diện và REST API riêng. Các tên workspace, repository, branch và người dùng trong ví dụ là giả lập. Vị trí menu có thể thay đổi theo giao diện; hãy tìm chức năng tương ứng nếu tên hiển thị khác.

## 1. Phân biệt vai trò trong một pull request

### 1.1. Author, reviewer, participant và watcher

| Vai trò/khái niệm | Ý nghĩa | Cách xuất hiện |
| --- | --- | --- |
| **Author** | Người tạo PR, chịu trách nhiệm mô tả thay đổi và phản hồi review | Trường tác giả của PR |
| **Reviewer** | Người được chỉ định rõ để xem xét thay đổi, bình luận và phê duyệt | Danh sách **Reviewers** |
| **Participant** | Người đã tham gia trao đổi của PR; có thể là reviewer hoặc người không được assign reviewer nhưng đã bình luận/phê duyệt | Danh sách/field **Participants** |
| **Watcher** | Người đăng ký theo dõi cập nhật để nhận thông báo | Có thể chọn **Unwatch** để ngừng theo dõi |

**Reviewer là một nhóm con trong hoạt động cộng tác của PR.** Một người được thêm làm reviewer sẽ trở thành participant; một người chỉ bình luận hoặc phê duyệt nhưng không được chỉ định reviewer cũng có thể xuất hiện trong danh sách participants.

Cần phân biệt:

- **Reviewer assignment** là lời giao nhiệm vụ review rõ ràng. Người được giao xuất hiện trong danh sách Reviewers và nhận thông báo.
- **Participant** mô tả người đã tham gia thảo luận/review. Danh sách này rộng hơn reviewer.
- **Watcher** là đăng ký thông báo; theo dõi PR không tự biến người đó thành reviewer.
- **Repository permission** là quyền truy cập mã nguồn. Được nhắc tên hoặc xuất hiện trong PR không tự cấp quyền đọc repository private.

### 1.2. Quyền truy cập cần thiết

Người được chọn làm reviewer phải có quyền truy cập repository tương ứng. Với repository private, hãy kiểm tra họ đã được cấp quyền qua workspace, project, group hoặc repository.

Theo hướng dẫn Bitbucket Cloud, người có quyền **Read trở lên** có thể xem, bình luận và phê duyệt PR. Khả năng ghi mã hoặc merge vẫn phụ thuộc quyền Write, branch restrictions và merge policy.

Do đó, **có thể review không đồng nghĩa có quyền merge**. Nhóm có thể giao review cho chuyên gia chỉ có Read, trong khi quyền merge vẫn thuộc maintainer.

### 1.3. Ví dụ một PR có nhiều reviewer và participant

~~~text
PR: payments-api#42

Author:
  Minh Nguyen

Reviewers:
  Lan Tran       — Backend reviewer
  An Pham        — Security reviewer

Participants:
  Lan Tran       — Reviewer, đã approve
  An Pham        — Reviewer, đang review
  Hoa Le         — Bình luận về API contract, không được assign reviewer
  Minh Nguyen    — Author, phản hồi comment

Watchers:
  Nhóm phát hành — Theo dõi thông báo
~~~

Ví dụ trên mô tả cách tổ chức hoạt động. Danh sách participant thực tế do Bitbucket ghi nhận từ tương tác trên PR; watcher là trạng thái theo dõi thông báo riêng.

## 2. Thêm reviewer khi tạo pull request

### 2.1. Chuẩn bị trước khi chọn reviewer

Trước khi tạo PR, tác giả nên chuẩn bị:

- **Source repository/branch:** nơi chứa commit cần review.
- **Destination repository/branch:** nơi muốn tích hợp thay đổi.
- **Title và description:** mục tiêu, phạm vi, cách kiểm thử, rủi ro và liên kết ticket.
- **Diff/Commits:** các thay đổi cần reviewer xem.
- **Reviewer phù hợp:** người hiểu thành phần bị thay đổi, có quyền truy cập repo và có khả năng dành thời gian review.

Không chọn reviewer chỉ để tăng số lượng. Một reviewer hiểu phần mã và có trách nhiệm sở hữu thường hữu ích hơn nhiều người không nắm bối cảnh.

### 2.2. Thêm reviewer trong lúc tạo PR

Quy trình trên Bitbucket Cloud:

1. Mở repository có branch đã chứa thay đổi.
2. Chọn **Create → Pull request** trong khu vực **This repository**.
3. Kiểm tra **Source** và **Destination** để chắc chắn đúng repository/branch.
4. Nhập **Title** và **Description**. Mô tả nên nêu mục tiêu, thay đổi chính, cách test, rủi ro và điều reviewer cần chú ý.
5. Trong phần **Details** ở sidebar bên phải, tìm trường **Reviewers** và chọn **Add reviewer**.
6. Tìm theo tên/username của thành viên workspace, chọn người phù hợp và kiểm tra danh sách đã thêm.
7. Xem lại **Diff** và **Commits**, xác nhận không có thay đổi ngoài ý muốn.
8. Chọn **Create pull request** để tạo PR.

Khi PR được tạo với reviewer, Bitbucket gửi email thông báo tới reviewer được chỉ định. Họ cũng có thể tìm yêu cầu review trong **Your work → Pull requests to review**.

### 2.3. Thêm hoặc gỡ reviewer trên PR đã mở

Nếu PR đã tồn tại nhưng cần bổ sung hoặc thay người review:

1. Mở PR trên Bitbucket Cloud.
2. Quan sát **sidebar bên phải** trên trang PR chính.
3. Trong phần **Reviewers**, chọn **Add reviewer** để bổ sung người mới.
4. Tìm và chọn thành viên có quyền truy cập repository.
5. Để gỡ người được assign reviewer, dùng thao tác remove tương ứng bên cạnh tên trong danh sách reviewer.
6. Kiểm tra lại danh sách reviewer và trạng thái review sau khi cập nhật.

**Lưu ý về giao diện:** Bitbucket Cloud đã bỏ trang riêng **Update pull request** từ năm 2024. Việc thêm/gỡ reviewer được thực hiện ngay trên trang PR chính, ở khu vực Reviewers trong sidebar. Nếu đang theo hướng dẫn cũ yêu cầu mở trang Update/Edit PR, hãy dùng sidebar của PR hiện tại.

**Không nhầm gỡ reviewer với xóa participant:** người đã bình luận hoặc phê duyệt vẫn có thể xuất hiện trong lịch sử/participants sau khi không còn được giao reviewer. Gỡ assignment không xóa comment, task, approval hay hoạt động đã diễn ra.

## 3. Chọn reviewer theo loại thay đổi

### 3.1. Ma trận phân công gợi ý

| Loại thay đổi trong PR | Reviewer nên cân nhắc | Nội dung cần xem |
| --- | --- | --- |
| API/service logic | Maintainer của service | Logic nghiệp vụ, xử lý lỗi, tương thích API |
| Xác thực và phân quyền | Security owner hoặc người phụ trách identity | Kiểm soát truy cập, xác thực, dữ liệu nhạy cảm |
| Database/schema/migration | Database owner | Tương thích ngược, migration, rollback, dữ liệu |
| UI/frontend | Frontend owner hoặc design-system maintainer | Hành vi UI, accessibility, component dùng chung |
| `bitbucket-pipelines.yml`, build script | DevOps/build owner | Trigger, secret, runner, artifact, deploy |
| Webhook/integration | Integration owner | Payload, retry, idempotency, quyền API |
| Tài liệu hướng dẫn | Documentation owner hoặc maintainer sản phẩm | Tính chính xác, khả năng làm theo, liên kết |

Nên chỉ định reviewer dựa trên **tệp và phạm vi thay đổi**. Một PR sửa cấu hình Pipelines có thể cần reviewer DevOps dù phần lớn diff nằm trong repository Backend.

### 3.2. Số lượng reviewer hợp lý

Không có một con số duy nhất phù hợp cho mọi PR:

- PR nhỏ, ít rủi ro: một reviewer hiểu khu vực thay đổi.
- PR ảnh hưởng nhiều thành phần: reviewer chính và reviewer chuyên môn cho phần rủi ro.
- Thay đổi bảo mật, dữ liệu hoặc phát hành: thêm người có trách nhiệm kiểm soát tương ứng theo chính sách tổ chức.

Nhiều reviewer không tự động làm chất lượng tốt hơn. Quá nhiều người được giao review có thể khiến trách nhiệm bị phân tán hoặc tạo thời gian chờ không cần thiết. Hãy phân biệt **người cần approve** với **người chỉ cần được thông báo/tham gia thảo luận**.

## 4. Tự động thêm reviewer bằng cấu hình mặc định

Khi một repository có nhiều PR hoặc luôn cần cùng nhóm maintainer kiểm tra, cấu hình **Default reviewers** giúp Bitbucket tự động thêm người review thay vì tác giả phải chọn lại mỗi lần.

### 4.1. Default reviewers ở cấp repository

Người có quyền quản trị repository có thể:

1. Mở repository.
2. Chọn **Repository settings**.
3. Trong phần **Pull requests**, mở **Default reviewers**.
4. Nhập username hoặc tên thành viên và chọn **Add**.
5. Xác nhận người được thêm có quyền truy cập repository.
6. Tạo một PR thử nghiệm để xác minh reviewer mặc định được tự động thêm.

Repository default reviewers được áp dụng cho PR mới của repository. Đây là cơ chế phân công reviewer mặc định, **không phải** quyền truy cập mới và cũng không tự buộc người đó approve.

### 4.2. Default reviewers ở cấp project

Nếu nhiều repository cùng project cần một nhóm reviewer chung:

1. Trong sidebar, tìm tên project.
2. Chọn **More actions (…) → Settings**.
3. Trong mục **Pull Requests**, mở **Default reviewers**.
4. Chọn **Add reviewers**.
5. Thêm thành viên workspace phù hợp.
6. Xác minh các repository trong project có nhận reviewer mặc định theo cấu hình.

Reviewer ở cấp project phải là **thành viên workspace chứa project** và có ít nhất **Read project permission**. Project default reviewers áp dụng cho PR trong các repository thuộc project, trừ trường hợp thiết lập repository có quy định khác.

### 4.3. So sánh cấu hình thủ công và mặc định

| Cơ chế | Phạm vi | Khi nên dùng |
| --- | --- | --- |
| Reviewer thêm thủ công trên PR | Một PR cụ thể | PR cần chuyên gia riêng theo nội dung |
| Repository Default reviewers | Các PR mới trong một repository | Mọi PR đều cần maintainer của repository |
| Project Default reviewers | PR trong các repository thuộc project | Project có reviewer chung cho nhiều repo |
| CODEOWNERS | Reviewer dựa trên đường dẫn/tệp thay đổi | Repository có nhiều nhóm sở hữu các khu vực mã khác nhau |

**Default reviewers và CODEOWNERS có tính bổ sung:** reviewer từ hai cơ chế có thể cùng xuất hiện trên PR. Nếu cùng một người được chọn bởi nhiều quy tắc, hãy kiểm tra danh sách hiệu lực để tránh nhầm số lượng người cần review.

## 5. Dùng CODEOWNERS để đề xuất reviewer theo tệp

### 5.1. CODEOWNERS hoạt động thế nào?

Bitbucket Cloud hỗ trợ tệp **`.bitbucket/CODEOWNERS`** để ánh xạ đường dẫn mã nguồn với cá nhân hoặc nhóm sở hữu. Khi tạo PR, Bitbucket đọc quy tắc từ **destination branch** của PR và thêm reviewer phù hợp dựa trên các tệp bị thay đổi.

Cách này phù hợp khi một repository có nhiều vùng trách nhiệm:

- `src/payments/` thuộc nhóm Payments.
- `src/identity/` thuộc nhóm Identity.
- `bitbucket-pipelines.yml` thuộc nhóm DevOps.
- `docs/` thuộc nhóm Documentation.

### 5.2. Ví dụ CODEOWNERS

Tạo file `.bitbucket/CODEOWNERS` trong repository:

~~~text
# Reviewer mặc định cho toàn repository
* @team-platform/backend-reviewers

# Các tệp thanh toán
/src/payments/** @team-platform/payments-reviewers

# Các tệp xác thực
/src/identity/** @team-platform/identity-reviewers

# Cấu hình CI/CD
/bitbucket-pipelines.yml @team-platform/devops-reviewers

# Tài liệu
/docs/** @team-platform/docs-reviewers
~~~

Các tham chiếu group dùng dạng `@workspace-slug/group-slug`. Có thể chỉ định username hoặc email cá nhân theo cú pháp Atlassian hỗ trợ.

**Quy tắc quan trọng:**

- CODEOWNERS phải nằm trong thư mục `.bitbucket` ở root repository.
- Quy tắc được đọc từ **destination branch**, ví dụ PR vào `main` thì Bitbucket dùng CODEOWNERS trên `main`.
- Thứ tự quy tắc có ý nghĩa; **quy tắc khớp cuối cùng có độ ưu tiên cao hơn** cho đường dẫn tương ứng.
- Nếu PR thay đổi nhiều nhóm tệp, nhiều quy tắc có thể cùng khớp và thêm các nhóm reviewer khác nhau.
- Reviewers từ Default reviewers và Code owners được cộng thêm theo chính sách; không coi CODEOWNERS là cơ chế thay thế hoàn toàn reviewer mặc định.

### 5.3. Ví dụ xác định reviewer theo diff

Giả sử PR thay đổi:

~~~text
src/payments/retry.ts
bitbucket-pipelines.yml
docs/retry-policy.md
~~~

Các vùng sở hữu tương ứng:

| Tệp thay đổi | Nhóm reviewer được đề xuất |
| --- | --- |
| `src/payments/retry.ts` | `payments-reviewers` |
| `bitbucket-pipelines.yml` | `devops-reviewers` |
| `docs/retry-policy.md` | `docs-reviewers` |

PR có thể nhận reviewer từ nhiều nhóm vì diff chạm nhiều vùng trách nhiệm. Tác giả vẫn nên kiểm tra danh sách cuối cùng, đảm bảo reviewer phù hợp và không có người ngoài phạm vi được cấp quyền.

### 5.4. Nhóm reviewer và chiến lược chọn người

CODEOWNERS có thể tham chiếu workspace group; Bitbucket Cloud hỗ trợ các chiến lược chọn thành viên như:

- `all`: thêm tất cả thành viên phù hợp trong nhóm.
- `random(N)`: chọn ngẫu nhiên N người.
- `least_busy(N)`: ưu tiên người đang có ít PR cần review hơn.

Nếu không chỉ định chiến lược, cách chọn mặc định có thể là một thành viên trong group. Chọn chiến lược dựa trên mức độ bắt buộc phải có toàn nhóm review và khả năng phân phối tải. Không dùng `all` cho group lớn nếu mỗi PR không thực sự cần toàn bộ thành viên.

## 6. Quản lý participants trong quá trình review

### 6.1. Participant không phải danh sách reviewer thứ hai

Trong Bitbucket Cloud, thông tin PR có hai danh sách riêng:

- **Reviewers:** những người được chỉ định rõ là reviewer.
- **Participants:** những người đã tham gia vào PR. Danh sách này có thể bao gồm reviewer và người không được assign reviewer nhưng đã bình luận hoặc phê duyệt.

Ví dụ: một chuyên gia QA không được chọn làm reviewer chính nhưng vào PR để bình luận về test case. Người đó có thể xuất hiện trong participants sau khi tham gia thảo luận, dù không có tên trong Reviewers.

Participants không phải một group permission và không cấp quyền truy cập repository.

### 6.2. Theo dõi hoạt động và trao đổi trên PR

Mở PR và dùng các khu vực sau:

| Khu vực | Dùng để |
| --- | --- |
| **Overview / Activity** | Theo dõi bình luận, cập nhật, commit, trạng thái và hoạt động của người tham gia |
| **Files changed** | Xem diff theo từng tệp, bình luận trực tiếp trên dòng mã |
| **Reviewers** | Xem người được giao review và trạng thái approve |
| **Comments** | Tìm bình luận chưa giải quyết, đã giải quyết hoặc đã lỗi thời |
| **Tasks** | Theo dõi các việc cần sửa trước khi merge |
| **Commits** | Kiểm tra commit mới nhất của source branch và lịch sử thay đổi |

Có thể bình luận ở ba cấp:

1. **Toàn PR:** nhận xét tổng thể về thiết kế hoặc hướng triển khai.
2. **Tệp:** góp ý về nội dung một file.
3. **Dòng mã:** chỉ ra chính xác vấn đề tại dòng cụ thể.

Dùng `@mention` để hướng sự chú ý tới người phù hợp. Mention giúp thông báo/ngữ cảnh trao đổi; nó **không tự thêm người đó vào Reviewers**. Nếu muốn giao nhiệm vụ review, hãy thêm người vào danh sách reviewer.

### 6.3. Tạo task để theo dõi phản hồi

Khi reviewer phát hiện vấn đề cần xử lý:

1. Bình luận tại PR hoặc dòng mã.
2. Tạo **Task** gắn với nội dung cần thay đổi.
3. Ghi yêu cầu cụ thể và tiêu chí hoàn thành.
4. Tác giả sửa code và push commit mới.
5. Người review kiểm tra lại thay đổi và resolve task khi phù hợp.

Task hữu ích khi cần phân biệt góp ý thảo luận với việc bắt buộc sửa trước khi merge. Repository admin có thể cấu hình merge checklist yêu cầu task được resolve trước khi merge.

### 6.4. Thông báo và Unwatch

Khi một workspace member được thêm làm reviewer, Bitbucket gửi email thông báo. Sau thông báo ban đầu, reviewer có thể tiếp tục nhận email khi:

- Tác giả cập nhật PR.
- Người khác thêm bình luận.
- Reviewer khác approve.
- PR được merge.

Nếu không muốn nhận thông báo tiếp, người dùng có thể chọn **Unwatch** PR. Cần nhớ:

- **Unwatch** chỉ thay đổi việc theo dõi thông báo.
- Unwatch không tự gỡ người đó khỏi danh sách reviewer.
- Gỡ reviewer không xóa comment hoặc hoạt động đã ghi nhận.
- Người chỉ theo dõi PR không nhất thiết là reviewer.

## 7. Thực hiện review và quản lý trạng thái phê duyệt

### 7.1. Quy trình của reviewer

Một reviewer nên:

1. Mở PR từ **Your work → Pull requests to review** hoặc trang PR của repository.
2. Kiểm tra source branch, destination branch, mô tả và commit mới nhất.
3. Mở **Files changed** để đọc diff.
4. Kiểm tra logic, trường hợp biên, xử lý lỗi, bảo mật, hiệu năng và test.
5. Bình luận trực tiếp trên PR/file/dòng mã; tạo task nếu cần hành động cụ thể.
6. Dùng **Start review** để gom nhiều comment/task thành một lượt review.
7. Xem lại các comment/task đang chờ, sau đó chọn **Finish Review** và trạng thái review phù hợp.
8. Chọn **Approve** khi đã hài lòng với thay đổi và các vấn đề cần xử lý đã được giải quyết.

Khi reviewer approve, dấu xác nhận xuất hiện cạnh tên trong phần Reviewers. Nếu PR nhận commit mới sau review, reviewer cần xem lại những phần bị thay đổi và xác nhận phê duyệt vẫn còn phù hợp với commit mới nhất.

### 7.2. Reviewer assignment không tự bắt buộc merge

Thêm một reviewer vào PR chỉ xác định người được yêu cầu review. Nó **không tự đảm bảo** PR phải nhận được approval trước khi merge.

Để kiểm soát điều kiện merge, repository admin cần cấu hình **merge checks** và **branch restrictions** phù hợp:

- Số lượng approval bắt buộc.
- Không còn task chưa giải quyết.
- Build/test thành công trên commit mới nhất.
- Giới hạn người có thể merge hoặc push trực tiếp vào nhánh đích.

Bitbucket Cloud Premium cho phép repository admin ngăn merge nếu PR chưa có đủ số approval theo cấu hình. Nếu chỉ hiển thị cảnh báo hoặc đề xuất mà không bật cơ chế enforcement, reviewer assignment có thể không đủ để ngăn merge. Hãy xác minh khả năng chặn thực tế theo gói dịch vụ và cài đặt repository.

### 7.3. Phân biệt ba trạng thái thường gặp

| Tình trạng | Ý nghĩa |
| --- | --- |
| **Reviewer được thêm** | Người đó đã được giao review; chưa đồng nghĩa đã xem hoặc approve |
| **Reviewer đã approve** | Người đó xác nhận thay đổi đạt yêu cầu theo góc nhìn review của mình |
| **PR đủ điều kiện merge** | Các approval, task, build, branch policy và quyền merge đã thỏa yêu cầu của repository |

Không suy ra PR đủ điều kiện merge chỉ vì tất cả reviewer đã được thêm hoặc vì một reviewer đã approve.

## 8. Kiểm tra participants qua Bitbucket Cloud REST API

### 8.1. Đọc thông tin một PR

Bitbucket Cloud REST API trả về cả trường **`reviewers`** và **`participants`** trong đối tượng pull request. Endpoint đọc chi tiết một PR có dạng:

~~~http
GET https://api.bitbucket.org/2.0/repositories/WORKSPACE/REPO_SLUG/pullrequests/PR_ID
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

Thay `WORKSPACE`, `REPO_SLUG` và `PR_ID` bằng giá trị thật. Token phải có scope đọc pull request phù hợp; không ghi token vào source code, URL hoặc log.

Khi kiểm tra response:

- `reviewers` cho biết danh sách người được assign reviewer.
- `participants` cho biết những người đã tham gia PR.
- `author` là thông tin tác giả PR.
- `state` cho biết trạng thái PR như OPEN, MERGED hoặc DECLINED.

Đây là cách hữu ích để báo cáo hoặc đối chiếu PR trong automation. Nếu cần lấy thông tin chi tiết của một PR cụ thể, hãy gọi endpoint PR detail thay vì chỉ dựa vào danh sách PR tổng hợp.

### 8.2. Phân biệt REST API của Cloud và Data Center

Bitbucket Data Center có các REST API riêng để đọc hoặc gán vai trò participant. Không sao chép endpoint kiểu `/projects/{projectKey}/repos/{repoSlug}/pull-requests/{id}/participants` vào Bitbucket Cloud.

Trong **Bitbucket Cloud**, participant và reviewer được thể hiện trong đối tượng PR; việc thêm/gỡ reviewer có luồng giao diện và API riêng của Cloud. Không xem participants như một tài khoản workspace cần cấp quyền hoặc như một danh sách người dùng có thể xóa độc lập khỏi lịch sử PR.

### 8.3. Kiểm tra reviewer mặc định hiệu lực

Khi một PR tự động thêm reviewer không như mong đợi, cần kiểm tra cả cấu hình repository và project. REST API Cloud có endpoint **effective default reviewers** để xem reviewer mặc định ở cấp repository cùng reviewer kế thừa từ project:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/effective-default-reviewers
~~~

Đây là endpoint đọc cấu hình hiệu lực. Nếu thay đổi reviewer mặc định qua API, cần quyền quản trị repository phù hợp; không cấp token quyền Admin cho một job chỉ cần đọc danh sách reviewer.

## 9. Tình huống thực tế

### Tình huống A — PR thay đổi logic thanh toán

PR `payments-api#42` sửa logic retry giao dịch và cập nhật một số test:

- **Author:** Minh, developer phụ trách thay đổi.
- **Reviewer chính:** Lan, maintainer của Payments.
- **Reviewer bổ sung:** An, phụ trách kiểm tra bảo mật.
- **Participant khác:** Hoa, QA, bình luận về test case; Hoa có thể xuất hiện trong participants mà không cần assign reviewer.
- **Watcher:** nhóm phát hành theo dõi để nhận thông báo.

Quy trình phù hợp:

1. Minh tạo PR, thêm Lan và An vào Reviewers.
2. Lan kiểm tra logic retry và bình luận tại diff.
3. An kiểm tra xử lý dữ liệu và quyền truy cập.
4. Hoa tham gia bình luận về test case.
5. Minh bổ sung test và push commit mới.
6. Reviewer kiểm tra lại commit mới, resolve task và approve.
7. Merge checks xác minh approval/build/task; maintainer có quyền merge thực hiện tích hợp.

### Tình huống B — Một PR chạm nhiều vùng mã

PR `platform-api#58` thay đổi:

~~~text
src/payments/retry.ts
src/identity/token.ts
bitbucket-pipelines.yml
docs/release.md
~~~

Nếu repository dùng CODEOWNERS, Bitbucket có thể đề xuất reviewer từ nhóm Payments, Identity, DevOps và Documentation. Tác giả cần xem danh sách cuối cùng, đảm bảo reviewer phù hợp và không có người ngoài phạm vi được cấp quyền.

### Tình huống C — Reviewer không còn phù hợp

Một reviewer ban đầu được thêm vì phụ trách khu vực mã, nhưng sau khi PR mở, nhóm xác định cần chuyên gia khác:

1. Mở PR và kiểm tra Reviewers trên sidebar.
2. Thêm reviewer thay thế có quyền truy cập repository.
3. Thông báo rõ phạm vi cần review và phần đã được review trước đó.
4. Nếu reviewer cũ đã comment/approve, giữ lại lịch sử trao đổi để duy trì audit trail.
5. Gỡ reviewer cũ nếu phù hợp và giao việc review tiếp theo cho người thay thế.

Nếu Bitbucket không cho gỡ reviewer do trạng thái review hiện có, hãy kiểm tra trạng thái approve/request changes và phối hợp với reviewer hoặc quản trị viên theo quy trình hỗ trợ. Không coi việc gỡ tên reviewer là cách xóa bỏ lịch sử phê duyệt.

## 10. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Không tìm thấy người trong **Add reviewer** | Người đó chưa có quyền truy cập repository, chưa là workspace member hoặc chọn nhầm account | Xác minh Atlassian account và quyền Read của repository/project |
| Reviewer mặc định không xuất hiện | Chưa cấu hình Default reviewers, quyền người dùng không phù hợp hoặc PR thuộc repository/project khác | Kiểm tra Repository settings và Project settings; xem effective default reviewers |
| CODEOWNERS không đề xuất reviewer | File không nằm trong `.bitbucket/CODEOWNERS`, sai cú pháp hoặc chưa có trên destination branch | Kiểm tra vị trí file, pattern và nhánh đích của PR |
| Người được mention không xuất hiện trong Reviewers | Mention chỉ tạo ngữ cảnh thông báo/thảo luận, không assign reviewer | Thêm người đó trong Reviewers nếu cần giao review |
| Người đã bình luận không có trong Reviewers | Bình luận có thể khiến họ trở thành participant nhưng không được assign reviewer | Phân biệt participant với reviewer; thêm reviewer thủ công nếu cần |
| Reviewer không nhận email | Thông báo bị lọc, cấu hình email hoặc người dùng đã Unwatch | Kiểm tra email/notification preferences và trạng thái theo dõi |
| Gỡ reviewer không thành công | Reviewer có trạng thái review hoặc PR đang ở trạng thái không cho phép chỉnh sửa tương ứng | Kiểm tra approval/request changes và xử lý qua luồng review phù hợp |
| PR có reviewer nhưng vẫn merge được khi chưa đủ approval | Chưa bật merge check bắt buộc hoặc gói không hỗ trợ enforcement | Kiểm tra merge checks, branch restrictions và gói Bitbucket |
| Participants và Reviewers hiển thị khác nhau | Participants bao gồm người bình luận/phê duyệt không được assign reviewer | Đọc đúng mục tiêu của từng danh sách; không xem đây là lỗi đồng bộ |
| Reviewer không thể mở PR private | Được mention hoặc có tên trong dữ liệu PR nhưng không có quyền repository | Cấp quyền truy cập phù hợp qua workspace/project/repository trước khi giao review |
| Reviewer approve trên commit cũ | Source branch có commit mới sau lần review | Kiểm tra diff mới, yêu cầu reviewer xem lại phần thay đổi và xác nhận trạng thái hiện tại |

## 11. Bài thực hành: thêm reviewer và theo dõi participants

### Chuẩn bị

Dùng một repository **sandbox** có branch thử nghiệm và tài khoản người học cùng ít nhất một thành viên khác đã có quyền Read. Không thay đổi PR đang phục vụ phát hành thật.

### Phần A — Tạo PR và thêm reviewer

1. Tạo branch `feature/reviewer-lab` và commit một thay đổi tài liệu nhỏ.
2. Mở repository → **Create → Pull request**.
3. Chọn source là `feature/reviewer-lab`, destination là nhánh đích thử nghiệm.
4. Nhập title `docs: practice reviewer assignment` và mô tả mục đích.
5. Trong **Details → Reviewers**, thêm một thành viên có quyền Read.
6. Tạo PR và xác nhận người đó xuất hiện trong Reviewers.
7. Kiểm tra email/notification hoặc yêu cầu reviewer xác nhận PR xuất hiện trong **Pull requests to review**.

### Phần B — Thêm participant qua hoạt động review

1. Một thành viên khác có quyền Read mở PR.
2. Mở **Files changed**, bình luận trên một dòng thay đổi.
3. Có thể dùng `@mention` để yêu cầu tác giả giải thích.
4. Tạo một task mô tả việc cần kiểm tra, ví dụ `Bổ sung ví dụ cho trường hợp lỗi timeout`.
5. Tác giả phản hồi và bổ sung commit.
6. Kiểm tra danh sách Reviewers và participants: người bình luận có thể xuất hiện trong participants dù không được assign reviewer.

### Phần C — Cấu hình reviewer mặc định

Nếu người học có quyền quản trị sandbox:

1. Mở **Repository settings → Pull requests → Default reviewers**.
2. Thêm một maintainer có quyền truy cập repository.
3. Tạo một PR mới từ branch khác.
4. Kiểm tra reviewer mặc định được tự động thêm.
5. Nếu có project sandbox, thử cấu hình Project default reviewers và so sánh phạm vi với repository default reviewers.

Nếu không có quyền admin, chỉ cần đọc cấu hình và giải thích kết quả; không xin quyền Admin chỉ để hoàn thành bài thực hành.

### Phần D — CODEOWNERS (tùy chọn)

1. Tạo `.bitbucket/CODEOWNERS` trên nhánh đích của sandbox.
2. Thêm một quy tắc cho thư mục tài liệu hoặc mã thử nghiệm.
3. Commit file lên nhánh đích theo quy trình nhóm.
4. Tạo PR mới thay đổi tệp nằm trong đường dẫn được chỉ định.
5. Kiểm tra reviewer được Bitbucket đề xuất dựa trên CODEOWNERS.

### Kết quả cần xác nhận

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| PR mới | Source/destination đúng, title/description rõ |
| Reviewer | Thành viên có quyền Read được thêm vào danh sách |
| Participant | Người bình luận có thể xuất hiện trong participants mà không cần assign reviewer |
| Activity | Bình luận/task được hiển thị trên PR |
| Notification | Reviewer nhận thông báo hoặc biết cách kiểm tra Pull requests to review |
| Default reviewer | PR mới tự thêm người theo cấu hình |
| CODEOWNERS | Reviewer được đề xuất theo tệp bị thay đổi và destination branch |
| Merge policy | Biết kiểm tra approval/build/task requirements trước khi merge |

### Câu hỏi tự kiểm tra

1. Người được mention trong comment có tự động trở thành reviewer không?
2. Người chỉ có quyền Read có thể bình luận và approve PR không? Điều đó có đồng nghĩa họ được merge không?
3. Participants khác Reviewers ở điểm nào?
4. Nếu gỡ một reviewer đã bình luận và approve, lịch sử hoạt động có bị xóa không?
5. Project Default reviewers khác Repository Default reviewers như thế nào?
6. Vì sao CODEOWNERS phải có trên destination branch của PR?
7. Reviewer mặc định được thêm có đồng nghĩa PR bắt buộc phải nhận approval không?
8. Unwatch PR có gỡ người dùng khỏi danh sách reviewer không?
9. Nếu API trả về cả `reviewers` và `participants`, tại sao hai danh sách có thể khác nhau?
10. Khi PR thiếu approval nhưng vẫn merge được, cần kiểm tra những merge checks và branch restrictions nào?

### Checklist hoàn thành

- [ ] Tôi phân biệt được Author, Reviewer, Participant và Watcher.
- [ ] Tôi biết thêm/gỡ reviewer khi tạo PR và trên trang PR đã mở.
- [ ] Tôi biết reviewer cần quyền truy cập repository.
- [ ] Tôi hiểu participant có thể gồm người bình luận/phê duyệt không được assign reviewer.
- [ ] Tôi biết theo dõi Activity, comments, tasks, notifications và Unwatch.
- [ ] Tôi biết cấu hình Repository Default reviewers và Project Default reviewers.
- [ ] Tôi hiểu vị trí và cách dùng `.bitbucket/CODEOWNERS`.
- [ ] Tôi biết reviewer mặc định không tự động bắt buộc approval khi merge.
- [ ] Tôi biết kiểm tra danh sách reviewer/participant qua PR detail REST API của Bitbucket Cloud.
- [ ] Tôi biết phân biệt API Bitbucket Cloud với API participant của Bitbucket Data Center.

## Tài liệu tham khảo chính thức

- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): tạo PR, chọn source/destination và chuẩn bị nội dung.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): author, reviewer, thông báo, approval, Default reviewers và CODEOWNERS.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): Activity feed, diff, comment, task, review và approval.
- [Atlassian — Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/): cấu hình reviewer mặc định cấp project và điều kiện thành viên/quyền.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): Default reviewers cấp repository và các thiết lập PR.
- [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/): CODEOWNERS, group, teams và chiến lược chọn reviewer.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): yêu cầu approval, build và điều kiện merge.
- [Atlassian Developer — Bitbucket Cloud REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): PR detail, reviewers, participants và API default reviewers.
- [Atlassian — Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): các trường reviewers và participants trong payload Pull Request.
- [Atlassian — Bitbucket Cloud is removing the Update pull request page](https://community.atlassian.com/forums/Bitbucket-articles/Bitbucket-Cloud-is-removing-the-Update-pull-request-page/ba-p/2730344): thông báo về việc bỏ trang Update riêng và chuyển thao tác reviewer về trang PR chính.

> **Ghi nhớ:** Reviewer là người được giao xem xét; participant là người đã tham gia trao đổi; watcher là người theo dõi thông báo. Hãy **giao reviewer rõ ràng, dùng Default reviewers/CODEOWNERS để tự động đề xuất, theo dõi participants qua hoạt động PR và dùng merge checks để kiểm soát điều kiện tích hợp mã**.
