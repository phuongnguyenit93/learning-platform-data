# Kết nối công việc Jira với commit và pull request

Một thay đổi mã chỉ có giá trị khi nhóm hiểu nó giải quyết công việc nào, ai chịu trách nhiệm và đã đi tới đâu trong quá trình review. Khi Jira và Bitbucket được kết nối, issue có thể hiển thị branch, commit, pull request, build và deployment liên quan. Developer cũng có thể mở branch hoặc pull request ngay từ issue. Việc liên kết này dựa trên **issue key** được đặt nhất quán trong tên branch, commit message và pull request.

Bài thực hành này theo một thay đổi mẫu từ Jira tới Bitbucket rồi quay lại Jira: nhận issue, tạo branch, commit mã, mở pull request, review/merge và xác minh Development panel. Người học cũng cấu hình kết nối, thử Smart Commits, kiểm tra tự động hóa workflow và xử lý các tình huống issue không nhận commit hoặc pull request.

Bài thuộc chương **Thực hành** của mô-đun **COLLABORATION_BITBUCKET**. Phạm vi tập trung vào cách tổ chức cộng tác phát triển trên workspace, Git repository, branch, pull request và code review; đồng thời áp dụng phân quyền, merge checks và CI để theo dõi thay đổi mã. Hướng dẫn tách riêng Bitbucket Cloud với Jira Cloud và Bitbucket Data Center với Jira Data Center/Cloud, vì đường dẫn thiết lập và một số tính năng không giống nhau.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

1. Giải thích mối quan hệ giữa Jira issue, Git branch, commit và pull request.
2. Nhận diện cấu trúc issue key và đưa key vào tên branch, commit message, PR title.
3. Kết nối Bitbucket Cloud workspace với Jira Cloud.
4. Thiết lập Application Link giữa Bitbucket Data Center và Jira.
5. Phân biệt AppLinks, OAuth và đồng bộ DVCS.
6. Tạo branch từ Jira issue hoặc bằng Git.
7. Tạo commit có issue key và kiểm tra liên kết trong Bitbucket.
8. Mở pull request với title/description có issue key và review thay đổi.
9. Đọc Development panel trong Jira để theo dõi branch, commit, PR và build.
10. Hiểu Smart Commits và quyền cần có khi comment, log work hoặc transition issue.
11. Cấu hình workflow automation theo sự kiện branch/commit/PR.
12. Xử lý lỗi thiếu issue key, sai user mapping, AppLink/OAuth hoặc thiếu quyền.
13. Thu thập bằng chứng để xác nhận toàn bộ luồng Jira–Bitbucket hoạt động.

## 2. Mô hình liên kết Jira và Bitbucket

Jira quản lý công việc và trạng thái workflow. Bitbucket quản lý mã nguồn và hoạt động cộng tác. Issue key là dấu tham chiếu chung để hai hệ thống nhận ra hoạt động phát triển nào liên quan tới một work item.

~~~mermaid
flowchart LR
    A["Jira issue PAY-123"] --> B["Create branch"]
    B --> C["feature/PAY-123-idempotency"]
    C --> D["Commits with PAY-123"]
    D --> E["Pull request with PAY-123"]
    E --> F["Review and merge"]
    F --> G["Build / deployment"]
    C --> H["Jira Development panel"]
    D --> H
    E --> H
    G --> H
~~~

Khi kết nối và nhận diện issue key đúng:

- Trong Jira, Development panel có thể hiển thị branch, commit, pull request và thông tin build liên quan.
- Trong Bitbucket, người dùng có thể chọn issue key để xem thông tin issue hoặc mở issue trong Jira.
- Jira có thể tạo branch và pull request từ issue.
- Workflow có thể phản hồi các sự kiện phát triển như branch created hoặc pull request merged.
- Với Bitbucket Pipelines, thông tin deployment có thể xuất hiện ở khu vực Releases của Jira tùy cách tích hợp.

**Issue key không thay thế code review hoặc merge checks.** Nó tạo mối liên hệ truy vết giữa công việc và thay đổi mã. Reviewer vẫn phải kiểm tra diff, build, approvals, tasks và chính sách branch trước khi merge.

## 3. Issue key và quy ước đặt tên

Issue key thường gồm project key viết hoa, dấu gạch ngang và số issue. Ví dụ:

~~~text
PAY-123
AUTH-48
PLAT-902
~~~

Bitbucket Data Center mặc định nhận diện issue key theo dạng hai chữ cái in hoa trở lên, dấu gạch ngang và số. Một số tích hợp Jira phụ thuộc định dạng mặc định ở cả hai ứng dụng. Nếu tổ chức dùng định dạng key tùy chỉnh, quản trị viên phải cấu hình pattern tương ứng; không nên tự đổi regex trong production khi chưa kiểm thử và backup. <https://confluence.atlassian.com/bitbucketserver/use-custom-jira-issue-keys-776640410.html>

### 3.1. Đặt key ở đâu?

| Vị trí | Ví dụ | Mục đích |
| --- | --- | --- |
| Branch name | feature/PAY-123-idempotency | Nhận diện công việc khi bắt đầu phát triển |
| Commit message | PAY-123 Add idempotency key to payment request | Gắn từng thay đổi mã với issue |
| Pull request title | [PAY-123] Prevent duplicate payment submissions | Hiển thị issue ngay trong danh sách PR |
| Pull request description | Resolves PAY-123; explains implementation and tests | Cung cấp ngữ cảnh cho reviewer |

Jira Cloud và Bitbucket Cloud hỗ trợ liên kết work item bằng cách thêm key vào branch name, commit message hoặc pull request title. Bitbucket Data Center cũng liên kết issue khi key xuất hiện trong commit, branch hoặc pull request. <https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/> <https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html>

### 3.2. Quy ước branch

Một mẫu dễ đọc:

~~~text
<type>/<ISSUE-KEY>-<short-description>
~~~

Ví dụ:

~~~text
feature/PAY-123-idempotency-key
bugfix/AUTH-48-refresh-token-expiry
hotfix/PLAT-902-runner-timeout
~~~

Quy tắc nhóm nên thống nhất:

- Giữ nguyên issue key viết hoa.
- Dùng mô tả ngắn, không đưa dữ liệu khách hàng hoặc bí mật vào tên branch.
- Chỉ gắn issue thực sự liên quan tới thay đổi.
- Nếu một branch chứa nhiều issue, xác định issue chính và liên kết các issue phụ trong PR description.
- Không dùng một branch dài hạn cho nhiều issue không liên quan.

### 3.3. Quy ước commit

Commit message nên trả lời được thay đổi gì và liên quan issue nào:

~~~text
PAY-123 Add idempotency key to payment request
PAY-123 Reject duplicate payment submission
PAY-123 Add tests for repeated request identifiers
~~~

Một commit nên đại diện cho một thay đổi có ý nghĩa và có thể review. Không chỉ thêm issue key vào một commit message rỗng nghĩa như “fix” hoặc “update”; phần mô tả vẫn cần đủ rõ để người khác hiểu mục đích.

### 3.4. Quy ước pull request

Ví dụ title:

~~~text
[PAY-123] Prevent duplicate payment submissions
~~~

PR description nên có:

- Issue liên quan và mục tiêu thay đổi.
- Nguyên nhân hoặc bối cảnh kỹ thuật.
- Tóm tắt cách triển khai.
- Cách kiểm thử và kết quả CI.
- Ảnh hưởng tương thích, migration hoặc rollout nếu có.
- Rủi ro, giới hạn và hướng rollback nếu cần.

Không chỉ dựa vào PR title để truy vết. Giữ issue key trong branch và commit giúp Jira liên kết các bước phát triển xuyên suốt.

## 4. Chuẩn bị issue mẫu

Trong lab, dùng một Jira issue thử nghiệm:

| Thuộc tính | Giá trị mẫu |
| --- | --- |
| Issue key | PAY-123 |
| Summary | Ngăn gửi thanh toán trùng lặp |
| Issue type | Story hoặc Bug |
| Status ban đầu | To Do |
| Assignee | Developer thực hiện lab |
| Repository | payment-api |
| Branch | feature/PAY-123-idempotency-key |
| PR title | [PAY-123] Prevent duplicate payment submissions |

Đảm bảo người thực hành:

- Có quyền Browse Projects và xem issue trong Jira.
- Có quyền đọc repository và tạo branch/push code trong Bitbucket.
- Có quyền tạo pull request và tham gia review theo policy.
- Dùng tài khoản Jira/Bitbucket được tổ chức cho phép.

Nếu dùng repository production, không tạo commit thử, Smart Commit hoặc transition issue trên issue thật. Hãy dùng sandbox repository và issue dành riêng cho đào tạo.

## 5. Kết nối Bitbucket Cloud với Jira Cloud

Phần này dành cho Bitbucket Cloud workspace và Jira Cloud site.

### 5.1. Điều kiện

- Có Jira subscription và Bitbucket account.
- Có Bitbucket workspace cần kết nối.
- Người thực hiện có quyền Jira administrator và quyền quản trị workspace Bitbucket.
- Jira site và workspace thuộc môi trường được hỗ trợ.

### 5.2. Kết nối từ Bitbucket workspace

Theo hướng dẫn Atlassian:

1. Đăng nhập Bitbucket Cloud và mở workspace.
2. Chọn biểu tượng Settings.
3. Mở Workspace settings.
4. Chọn Jira trong mục Atlassian Integrations.
5. Chọn Jira Cloud instance cần kết nối và nhấn Connect.
6. Cấp quyền để Jira truy cập Bitbucket workspace.
7. Cấp quyền để Bitbucket truy cập Jira.
8. Chọn tùy chọn đồng bộ repositories và Smart Commits theo policy.
9. Hoàn tất kết nối.

Sau khi kết nối, Jira administrator có thể kiểm tra workspace/repositories trong trang DVCS accounts. Tùy chọn đồng bộ và Smart Commits có thể được quản lý lại từ trang này. <https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/>

### 5.3. Kiểm tra kết nối Cloud

- Workspace settings hiển thị Jira integration đã kết nối.
- Jira administrator nhìn thấy Bitbucket workspace/repositories trong DVCS accounts.
- Hai bên đã cấp quyền truy cập theo đúng phạm vi.
- Repository cần dùng đã được đồng bộ.
- Smart Commits đang bật nếu nhóm có chủ đích sử dụng.
- Người dùng có quyền xem issue và repository liên quan.

Không cấp quyền workspace rộng hơn mức cần thiết chỉ để làm Development panel hiển thị. Dùng quyền quản trị để thiết lập kết nối, sau đó duy trì repository/workspace permissions theo least privilege.

## 6. Kết nối Bitbucket Data Center với Jira

Phần này áp dụng cho Bitbucket Data Center với Jira Data Center hoặc Jira Cloud theo phương thức được hỗ trợ.

### 6.1. Application Links với Jira Data Center

Full integration giữa hai ứng dụng Data Center cần Application Link hai chiều:

1. Đăng nhập Bitbucket bằng tài khoản quản trị.
2. Mở Settings → Application Links.
3. Nhập URL Jira và tạo link.
4. Hoàn tất wizard và cho phép tạo link ngược từ Jira về Bitbucket.
5. Xác nhận Jira cũng có link trỏ về Bitbucket.
6. Kiểm tra authentication mode ở hai đầu.

Atlassian yêu cầu link-back để có full integration; người thực hiện cần quyền System Administrator ở ứng dụng bên kia để hoàn tất. <https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html>

### 6.2. Ưu tiên OAuth cho Application Links

Atlassian khuyến nghị OAuth cho Application Links; không nên chọn Trusted Applications hoặc Basic authentication cho kết nối mới nếu có lựa chọn OAuth phù hợp. Với các phiên bản Data Center hỗ trợ OAuth 2.0, quản trị viên cần hoàn tất incoming và outgoing link ở cả hai sản phẩm, trao đổi Client ID/Client secret theo wizard và chỉ cấp scopes cần thiết. <https://confluence.atlassian.com/applinks/link-atlassian-applications-to-work-together-785449117.html> <https://confluence.atlassian.com/enterprise/link-to-atlassian-products-using-oauth-2-0-1688928427.html>

### 6.3. Bitbucket Data Center với Jira Cloud

Bitbucket Data Center có thể liên kết Jira Cloud qua Application Links và OAuth. Nếu Bitbucket nằm sau firewall, Atlassian khuyến nghị xem xét application tunnel. Nếu không dùng tunnel, server cần chứng chỉ SSL hợp lệ, endpoint truy cập được và firewall cho phép kết nối theo hướng dẫn/IP ranges hiện hành. <https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html>

### 6.4. AppLink và OAuth phục vụ hai hướng thông tin

Trong tích hợp Data Center với Jira Cloud, AppLink giúp Bitbucket lấy dữ liệu từ Jira; OAuth connection bổ sung khả năng gửi thông tin phát triển từ Bitbucket vào Jira Cloud. Tùy nhu cầu, cấu hình cả hai theo tài liệu của phiên bản đang dùng. Không cho rằng chỉ tạo một link là mọi panel, automation và báo cáo đã hoạt động.

### 6.5. Kiểm tra plugin và quyền

Bitbucket Data Center cần các plugin tích hợp Jira tương ứng được bật. Atlassian liệt kê Atlassian Navigation Links Plugin và Bitbucket Dev Summary Plugin trong các plugin hệ thống liên quan; chúng thường được bật mặc định. Nếu thiếu Development information, kiểm tra trạng thái plugin và application logs trước khi thay đổi cấu hình khác.

## 7. Tạo branch từ Jira issue

Khi kết nối đã hoạt động, người dùng có thể tạo branch từ issue. Jira có thể gợi ý branch type và branch name dựa trên issue type và summary.

### 7.1. Tạo branch bằng Jira Cloud

1. Mở issue PAY-123.
2. Mở Development panel.
3. Chọn Create branch.
4. Chọn repository payment-api nếu có nhiều repository.
5. Kiểm branch name có issue key PAY-123.
6. Tạo branch.
7. Mở Bitbucket và xác nhận branch xuất hiện.

### 7.2. Tạo branch bằng Git

Nếu tạo branch từ local:

~~~bash
git fetch origin --prune
git switch -c feature/PAY-123-idempotency-key origin/main
git push -u origin feature/PAY-123-idempotency-key
~~~

Thay origin/main bằng branch nền thực tế của nhóm. Sau khi push, Bitbucket có thể liên kết branch với Jira issue nhờ issue key trong tên branch.

### 7.3. Kiểm tra liên kết

Trong Jira issue:

- Development panel có branch mới.
- Branch link mở đúng repository và branch.
- Tên branch giữ đúng issue key.
- Người xem có quyền truy cập repository.

Nếu branch không xuất hiện, kiểm tra key, workspace/repository connection, đồng bộ DVCS, quyền và thời gian xử lý sự kiện.

## 8. Commit thay đổi có issue key

Giả sử developer sửa API để yêu cầu idempotency key cho mỗi yêu cầu thanh toán.

### 8.1. Tạo commit

~~~bash
git status --short
git add src/payment/PaymentController.java
git commit -m "PAY-123 Require idempotency key for payment requests"
git push origin feature/PAY-123-idempotency-key
~~~

Đây là ví dụ lệnh minh họa. Điều chỉnh đường dẫn file theo repository lab. Trước khi commit, xem staged diff và chạy test phù hợp.

### 8.2. Kiểm tra commit ở Bitbucket

1. Mở repository và branch.
2. Chọn commit vừa push.
3. Xác nhận commit message có PAY-123.
4. Chọn issue key nếu giao diện hỗ trợ.
5. Kiểm thông tin issue mở đúng Jira work item.

### 8.3. Kiểm tra ở Jira

Mở PAY-123 và xem Development panel:

- Branch đã được liên kết.
- Commit mới xuất hiện.
- Commit mở đúng trang Bitbucket.
- Author/committer hiển thị phù hợp.

Trong Bitbucket Data Center, sau khi tạo Application Link tới Jira, Bitbucket bắt đầu scan commit messages để tìm issue key từ lần push đầu tiên sau khi link được tạo; việc scan có thể mất một khoảng thời gian. Nếu vừa tạo link, đừng kết luận lỗi ngay khi commit đầu chưa xuất hiện. <https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html>

## 9. Mở pull request gắn với issue

Khi thay đổi đã sẵn sàng review:

1. Mở repository trong Bitbucket.
2. Chọn Create pull request.
3. Chọn source branch feature/PAY-123-idempotency-key.
4. Chọn destination branch theo workflow, ví dụ main hoặc develop.
5. Đặt title có issue key.
6. Viết description mô tả thay đổi và cách kiểm thử.
7. Chọn reviewers.
8. Kiểm tra merge checks và tạo PR.

### 9.1. Ví dụ PR

~~~text
Title:
[PAY-123] Prevent duplicate payment submissions

Description:
Issue: PAY-123

Problem:
Repeated client requests can create duplicate payment records.

Change:
- Require an idempotency key for payment creation.
- Persist the request key with the payment operation.
- Return the original result for a repeated key.

Validation:
- Unit tests for first and repeated requests.
- Integration test for concurrent submissions.
- CI build: successful.

Review focus:
- Idempotency key uniqueness and retention.
- Behavior when the first request is still processing.
~~~

### 9.2. Kiểm tra issue từ PR

- PR title có PAY-123.
- Issue key trong PR mở đúng Jira issue.
- Jira Development panel hiển thị pull request.
- PR trạng thái Open, reviewers và source/destination branch chính xác.
- Build statuses hiển thị theo commit phù hợp.

Bitbucket Cloud và Jira Cloud cho phép tạo pull request trực tiếp từ Jira issue sau khi kết nối. Người dùng cũng có thể xem issue details từ Bitbucket bằng cách chọn issue key được liên kết. <https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/>

## 10. Review, merge và cập nhật trạng thái Jira

Jira liên kết PR và trạng thái phát triển; workflow của Jira có thể được cấu hình để phản hồi sự kiện từ Bitbucket.

Ví dụ luồng:

| Sự kiện Bitbucket | Hành động Jira có thể cấu hình |
| --- | --- |
| Branch created | Chuyển issue từ To Do sang In Progress |
| Commit created | Thêm thông tin phát triển; có thể kích hoạt automation |
| Pull request created | Chuyển issue sang In Review |
| Pull request merged | Chuyển issue sang Ready for QA hoặc Done theo workflow |
| Pull request declined | Đưa issue về trạng thái cần xử lý hoặc yêu cầu cập nhật |

Các sự kiện cụ thể phụ thuộc nền tảng và workflow. Với Data Center, tài liệu Jira integration liệt kê Branch created, Commit created, Pull request created, Pull request merged và Pull request declined. <https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html>

### 10.1. Không tự động chuyển issue sang Done chỉ vì có commit

Một commit mới chỉ cho biết có thay đổi mã; chưa chứng minh code đã review, test hoặc phát hành. Một workflow thường an toàn hơn:

- Branch created → In Progress.
- Pull request created → In Review.
- Pull request merged → Ready for QA.
- QA passed hoặc deployment hoàn tất → Done.

Điều chỉnh trạng thái theo quy trình thực tế. Không dùng transition tự động để bỏ qua approval hoặc QA.

### 10.2. Kiểm tra merge trước khi hoàn tất

Trước khi merge PR:

- Required reviewers đã approve.
- Requested changes đã được xử lý.
- Merge checks và build statuses đạt.
- Không còn task bắt buộc chưa hoàn tất.
- Branch restrictions được tuân thủ.
- PR vẫn liên kết đúng issue.

Sau merge, mở Jira issue và xác nhận trạng thái workflow được cập nhật theo automation đã cấu hình.

## 11. Smart Commits

Smart Commits là cú pháp đặc biệt trong commit message để xử lý Jira issue. Tùy cấu hình và nền tảng, developer có thể:

- Thêm comment vào issue.
- Ghi nhận thời gian làm việc.
- Thực hiện workflow transition.

Để dùng Smart Commits, Jira và công cụ phát triển phải được liên kết; Smart Commits phải được bật trong Jira. Với Bitbucket Cloud, quản trị viên Jira có thể quản lý mặc định và từng repository trong DVCS accounts. Với Bitbucket Data Center, Jira administrator có thể bật theo connected application account trong App Links. <https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/>

### 11.1. Cú pháp Smart Commit trong Data Center

Mẫu cơ bản:

~~~text
<text> ISSUE_KEY <text> #<COMMAND> <arguments>
~~~

Ví dụ comment:

~~~text
PAY-123 #comment Added idempotency validation and tests
~~~

Ví dụ log work:

~~~text
PAY-123 #time 2h 30m Implemented request deduplication
~~~

Ví dụ transition:

~~~text
PAY-123 #start-progress Implemented and ready for review
~~~

Tên transition phải phù hợp với workflow Jira. Cú pháp và command được hỗ trợ phụ thuộc phiên bản; kiểm tra trạng thái transition thực tế của issue trước khi dùng. Tài liệu Data Center mô tả các lệnh comment, time và workflow transition. <https://confluence.atlassian.com/bitbucketserver/use-smart-commits-802599018.html>

### 11.2. Điều kiện thực thi

- Committer email phải khớp với một Jira user duy nhất.
- User phải có quyền xem/comment/log work/transition tương ứng.
- Time tracking phải được bật nếu ghi work log.
- Transition phải tồn tại trong workflow và không mơ hồ.
- Smart Commits phải được bật cho repository/account.

Với Data Center, một Smart Commit command không được trải qua nhiều dòng commit message; có thể dùng nhiều command theo cú pháp tài liệu. Không giả định cú pháp giống nhau tuyệt đối giữa mọi phiên bản Jira Cloud và Data Center.

### 11.3. Lưu ý bảo mật

Smart Commits có thể thay đổi trạng thái issue hoặc ghi work log từ commit message. Atlassian cảnh báo Git cho phép commit được gán cho một user khác với người push; do đó Smart Commits có thể tạo ra quyền thực thi cao hơn dự kiến nếu không kiểm soát author identity và quyền Jira. Nếu không cần chức năng này, quản trị viên có thể tắt Smart Commits. Không đưa lệnh transition nhạy cảm vào commit message mà chưa được nhóm chấp thuận. <https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/>

## 12. Tự động hóa Jira theo sự kiện Bitbucket

Sau khi kết nối, Jira có thể nhận thông tin branch, commit, PR và build. Workflow triggers/automation có thể phản hồi các sự kiện để giảm cập nhật thủ công.

### 12.1. Ví dụ quy tắc

| Trigger | Điều kiện | Hành động |
| --- | --- | --- |
| Branch created | Branch chứa issue key hợp lệ | Chuyển issue sang In Progress |
| Pull request created | PR liên kết với issue | Chuyển sang In Review |
| Pull request merged | PR target đúng branch release | Chuyển sang Ready for QA |
| Pull request declined | Issue chưa hoàn tất | Thêm comment hoặc chuyển về In Progress |

### 12.2. Thiết kế rule có kiểm soát

1. Xác định event đầu vào và issue key cần nhận diện.
2. Chỉ áp dụng cho project/issue type cần thiết.
3. Kiểm tra trạng thái hiện tại và transition hợp lệ.
4. Tránh tạo vòng lặp khi automation cập nhật issue lại kích hoạt rule khác.
5. Ghi audit log và theo dõi rule failures.
6. Thử trên issue sandbox trước khi bật rộng.

Jira Cloud có thể cấu hình workflow triggers để phản hồi các sự kiện development tool; ví dụ branch được tạo từ issue có thể chuyển trạng thái từ Open sang In Progress. <https://support.atlassian.com/jira-software-cloud/docs/configure-development-tools/>

## 13. Development panel trong Jira

Development panel là nơi kiểm tra tiến độ phát triển từ ngữ cảnh issue.

| Dữ liệu | Điều cần xác minh |
| --- | --- |
| Branches | Branch liên quan và repository đúng |
| Commits | Commit message có issue key và SHA đúng |
| Pull requests | PR title, trạng thái, reviewers và link |
| Builds | Build status gắn với commit cần kiểm tra |
| Deployments | Môi trường và kết quả phát hành nếu tích hợp cung cấp |

Jira có thể hiển thị branch, commits, pull requests và builds từ công cụ phát triển được kết nối; deployment information có thể hiển thị ở Releases panel tùy tích hợp, ví dụ Bitbucket Pipelines. <https://confluence.atlassian.com/jirasoftwarecloud/visor-the-development-information-for-an-issue-777002795.html>

### 13.1. Đọc đúng trạng thái

- Có branch chưa có nghĩa đã commit code.
- Có commit chưa có nghĩa đã mở PR.
- PR Open chưa có nghĩa đã approve.
- PR Merged chưa có nghĩa đã deploy production.
- Build thành công cần được đối chiếu với commit SHA.
- Deployment status cần đối chiếu với environment và release.

Development panel giúp truy vết; không thay thế các màn hình chi tiết trong Bitbucket, CI hoặc deployment platform.

## 14. Phân biệt Cloud và Data Center

| Nội dung | Bitbucket Cloud + Jira Cloud | Bitbucket Data Center + Jira |
| --- | --- | --- |
| Kết nối chính | Workspace settings → Atlassian Integrations → Jira | Application Links giữa các ứng dụng |
| Cấp quyền | Grant Jira access to Bitbucket và Bitbucket access to Jira | Link-back, authentication và OAuth theo phiên bản |
| Đồng bộ repositories | DVCS accounts trong Jira | AppLinks và Jira integration |
| Issue key | Branch name, commit message, PR title | Branch, commit và PR |
| Smart Commits | Bật mặc định cho repository mới sau khi kết nối; admin có thể thay đổi | Jira admin bật cho connected app account |
| Development panel | Branch, commit, PR, builds; deployments có thể ở Releases | Branch, commit, PR, builds; OAuth mở rộng gửi dữ liệu lên Jira Cloud |
| Workflow events | Jira workflow triggers/automation theo kết nối | Jira integration events như branch/commit/PR |
| Commit checker | Tùy tính năng Cloud và policy hiện hành | Data Center có Commit checker for Jira issues, cần license phù hợp |

Không dùng đường dẫn menu Cloud để cấu hình Data Center hoặc ngược lại. Kiểm tra phiên bản và tài liệu hiện hành trước khi triển khai ở môi trường doanh nghiệp.

## 15. Commit checker và issue key bắt buộc trong Data Center

Bitbucket Data Center có tính năng Commit checker for Jira issues. Khi được cấp license Data Center phù hợp và cấu hình, quản trị viên có thể yêu cầu commit message chứa issue key hợp lệ. Push commit không có key có thể bị cảnh báo hoặc chặn theo cấu hình. <https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html>

Trước khi bật:

1. Kiểm tra mọi repository và automation đã dùng issue key đúng.
2. Kiểm tra commit message của merge bot, release bot và import scripts.
3. Kiểm tra định dạng custom issue keys nếu tổ chức có dùng.
4. Thử rule ở repository pilot.
5. Thông báo quy ước cho developer.
6. Bật enforcement sau khi có thời gian chuyển tiếp.

Nếu bật enforcement ngay, các bot hoặc hotfix commits không theo quy ước có thể bị chặn. Có quy trình ngoại lệ được kiểm soát cho những thay đổi không gắn issue.

## 16. Troubleshooting: issue không hiển thị branch/commit/PR

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Jira không có Development panel | Chưa kết nối development tool hoặc thiếu quyền | Kiểm tra kết nối và quyền admin |
| Issue không nhận branch | Branch thiếu/sai issue key | Đưa đúng key vào branch name và push |
| Issue không nhận commit | Commit message thiếu key hoặc chưa được scan | Tạo commit mới có key; kiểm tra lần push sau AppLink |
| PR không liên kết issue | PR title/branch thiếu key | Thêm key vào title và branch, kiểm tra repository connection |
| Key mở sai issue | Project key trùng ở nhiều Jira sites | Kiểm primary link và project links |
| Issue dialog không mở | Người dùng thiếu quyền Jira | Kiểm Browse Projects và issue security |
| Jira không hiện commit details | User mapping/email không khớp | Kiểm email author/committer và Jira account |
| Cloud workspace không xuất hiện | Grant access chưa hoàn tất | Cấp quyền hai chiều và kiểm DVCS accounts |
| Data Center link một chiều | Chưa tạo link-back | Hoàn tất reciprocal Application Link |
| OAuth connection lỗi | Sai URL, client credentials, scopes hoặc redirect | Kiểm incoming/outgoing link ở cả hai ứng dụng |
| Smart Commit không chạy | Chưa bật, sai cú pháp hoặc thiếu quyền | Kiểm DVCS/AppLinks settings và Jira permissions |
| Smart Commit transition không chạy | Transition không hợp lệ hoặc ambiguous | Xem workflow transition và dùng đúng tên |
| Build không hiển thị | CI chưa publish status hoặc SHA khác | Kiểm build status và commit SHA |
| Deployment không hiển thị | Chưa bật/tích hợp deployment reporting | Kiểm Pipelines deployment và Jira release view |
| Workflow không tự chuyển | Trigger/rule chưa bật hoặc điều kiện sai | Kiểm rule audit log và event conditions |

### 16.1. Kiểm tra issue key

- Key có đúng chữ hoa, project key và số issue không?
- Key có ký tự phân cách hợp lệ không?
- Issue có tồn tại và người xem có quyền không?
- Bitbucket có hỗ trợ custom key pattern đó không?
- Commit có được push lên repository đã kết nối không?

Với Data Center, mặc định key format là hai hoặc nhiều chữ cái in hoa, dấu gạch ngang và số. Nếu key tùy chỉnh, cấu hình pattern cần được thực hiện bởi quản trị viên và kiểm thử trước khi dùng. <https://confluence.atlassian.com/bitbucketserver/use-custom-jira-issue-keys-776640410.html>

### 16.2. Kiểm tra kết nối Data Center

- Bitbucket và Jira có link trỏ qua lại không?
- Authentication mode có khớp không?
- Các system plugins tích hợp Jira có enabled không?
- Base URL, context path, TLS và reverse proxy có đúng không?
- Nếu Bitbucket ở sau firewall, application tunnel hoặc firewall allowlist đã cấu hình chưa?
- Jira user có quyền xem issue hoặc thực hiện transition không?

### 16.3. Kiểm tra kết nối Cloud

- Workspace settings có Jira connection không?
- Đã Grant access ở cả hai phía chưa?
- Jira admin có thấy workspace/repositories trong DVCS accounts không?
- Repository có được sync và Smart Commits có được bật nếu cần không?
- Người dùng có quyền xem issue và repository không?

## 17. Runbook thực hành end-to-end: PAY-123

Mục tiêu: đưa một issue từ trạng thái chưa làm tới PR đã review, đồng thời xác minh thông tin development xuất hiện trong Jira.

### Bước 1 — Mở issue và xác nhận quyền

1. Mở Jira issue PAY-123.
2. Xác nhận Summary, Assignee và workflow status.
3. Xác nhận có quyền xem issue.
4. Xác nhận repository payment-api được kết nối.

### Bước 2 — Tạo branch

Từ Development panel chọn Create branch hoặc chạy:

~~~bash
git fetch origin --prune
git switch -c feature/PAY-123-idempotency-key origin/main
git push -u origin feature/PAY-123-idempotency-key
~~~

Xác nhận branch xuất hiện ở Bitbucket và Jira.

### Bước 3 — Thực hiện thay đổi và commit

~~~bash
git status --short
git add src/payment/PaymentController.java
git commit -m "PAY-123 Require idempotency key for payment requests"
git push
~~~

Xác nhận commit xuất hiện trong Bitbucket và Jira issue.

### Bước 4 — Mở pull request

Tạo PR:

~~~text
Title: [PAY-123] Prevent duplicate payment submissions
Source: feature/PAY-123-idempotency-key
Destination: main
Reviewers: payment-api maintainers
~~~

Mô tả vấn đề, cách triển khai và kết quả test. Xác nhận Jira Development panel hiển thị PR.

### Bước 5 — Review và merge

1. Reviewer đọc diff.
2. Kiểm tra build status và merge checks.
3. Xử lý comments/changes requested.
4. Approve theo policy.
5. Merge PR khi đủ điều kiện.

### Bước 6 — Xác nhận Jira

Mở PAY-123 và kiểm:

- Branch có liên kết.
- Commit có liên kết.
- PR hiển thị trạng thái Merged.
- Build status đúng commit.
- Workflow transition chỉ xảy ra nếu rule đã được cấu hình.
- Deployment xuất hiện nếu có deployment integration.

## 18. Bài lab 1: truy vết một issue từ branch đến PR

**Đầu vào:** Jira issue sandbox PAY-123 và repository payment-api sandbox.

Thực hiện:

1. Kết nối workspace/repository với Jira hoặc xác nhận AppLink hiện tại.
2. Tạo branch feature/PAY-123-idempotency-key.
3. Thay đổi một file và chạy test.
4. Commit với message bắt đầu bằng PAY-123.
5. Push branch.
6. Tạo PR title có PAY-123.
7. Review và merge theo policy lab.
8. Mở Jira issue và kiểm Development panel.

**Bằng chứng cần nộp:**

- URL Jira issue.
- Tên branch.
- Commit SHA và message.
- PR URL/title/status.
- Ảnh chụp hoặc ghi nhận Development panel có branch, commit và PR.

## 19. Bài lab 2: Smart Commit và quyền Jira

**Đầu vào:** issue sandbox PAY-123; Smart Commits đã được bật bởi quản trị viên.

Thực hiện:

1. Xác nhận committer email khớp Jira user.
2. Tạo commit message có command comment trên issue.
3. Push commit.
4. Kiểm comment trong Jira issue.
5. Nếu time tracking được bật, thử command log work với giá trị nhỏ theo yêu cầu lab.
6. Chỉ thử workflow transition trên issue sandbox và sau khi xác nhận transition hợp lệ.
7. Ghi lại kết quả và quyền cần thiết.

**Bằng chứng cần nộp:** commit message, Jira comment/work log/transition và user permissions. Không chạy Smart Commit trên issue production nếu chưa được phê duyệt.

## 20. Bài lab 3: Jira workflow automation

**Đầu vào:** project Jira sandbox, repository Bitbucket sandbox.

Tạo rule thử nghiệm:

1. Khi branch có issue key được tạo, chuyển issue từ To Do sang In Progress.
2. Khi PR được tạo, chuyển issue sang In Review.
3. Khi PR được merge, chuyển issue sang Ready for QA.
4. Khi PR bị decline, thêm comment yêu cầu cập nhật.
5. Kiểm audit log của rule.
6. Tạo branch/PR thử và xác nhận mỗi event chỉ kích hoạt hành động mong đợi.

**Bằng chứng cần nộp:** cấu hình trigger, điều kiện, action, audit log và trạng thái cuối của issue.

## 21. Checklist vận hành

**Kết nối và quyền**

- [ ] Đúng Jira site và Bitbucket workspace/instance.
- [ ] Kết nối hai chiều được hoàn tất theo nền tảng.
- [ ] AppLinks/OAuth hoặc Cloud Grant access được xác minh.
- [ ] Jira và Bitbucket user có quyền phù hợp.
- [ ] Repository cần thiết đã được đồng bộ/kết nối.

**Truy vết issue**

- [ ] Issue key đúng và tồn tại.
- [ ] Branch name có issue key.
- [ ] Commit message có issue key.
- [ ] PR title/description có issue key.
- [ ] Branch, commit và PR mở đúng issue.

**Review và workflow**

- [ ] PR có reviewer và mô tả đầy đủ.
- [ ] Build status gắn đúng commit.
- [ ] Merge checks và approvals đạt.
- [ ] Jira automation chỉ chuyển trạng thái theo event hợp lệ.
- [ ] Smart Commits được bật có chủ đích và quyền được kiểm soát.

**Bằng chứng**

- [ ] Jira Development panel hiển thị branch.
- [ ] Jira Development panel hiển thị commit.
- [ ] Jira Development panel hiển thị PR.
- [ ] Build/deployment information hiển thị nếu tích hợp hỗ trợ.
- [ ] Audit log và kết quả lab được lưu.

## 22. Câu hỏi tự kiểm tra

1. **Issue key dùng để làm gì?** Liên kết Jira work item với branch, commit và pull request.
2. **Issue key mẫu có cấu trúc gì?** Project key, dấu gạch ngang và số issue, ví dụ PAY-123.
3. **Nên đặt issue key ở đâu?** Branch name, commit message và pull request title.
4. **Vì sao branch name nên có key?** Giúp truy vết ngay từ lúc bắt đầu phát triển.
5. **Vì sao commit message cần mô tả thay đổi?** Key chỉ liên kết issue; mô tả giúp reviewer hiểu nội dung commit.
6. **Jira Development panel hiển thị gì?** Branches, commits, pull requests và build information; deployments tùy tích hợp.
7. **Có thể tạo branch từ Jira không?** Có, khi development tool đã kết nối và người dùng có quyền.
8. **Kết nối Bitbucket Cloud với Jira Cloud ở đâu?** Workspace settings → Atlassian Integrations → Jira.
9. **Cloud connection cần cấp quyền nào?** Jira truy cập Bitbucket workspace và Bitbucket truy cập Jira.
10. **DVCS accounts dùng để làm gì?** Quản lý tài khoản/repositories được đồng bộ với Jira Cloud.
11. **Data Center cần gì để full integration với Jira Data Center?** Application Link hai chiều.
12. **OAuth có vai trò gì?** Cấp quyền trao đổi dữ liệu giữa các ứng dụng theo scopes.
13. **Bitbucket Data Center scan commit issue keys từ khi nào sau tạo AppLink?** Từ lần push đầu tiên sau khi link được tạo; có thể cần thời gian.
14. **Smart Commits làm được gì?** Comment, log work và workflow transition nếu đã bật và có quyền.
15. **Smart Commits có tự chạy khi chưa bật không?** Không; cần kết nối và enable trong Jira.
16. **Điều kiện email quan trọng của Smart Commits là gì?** Committer email phải khớp đúng Jira user có quyền tương ứng.
17. **Vì sao cần thận trọng với Smart Commits?** Commit attribution có thể khác người push, tạo nguy cơ thực thi hành động với quyền Jira không dự kiến.
18. **PR merged có luôn đồng nghĩa issue Done không?** Không; transition phải theo workflow và điều kiện QA/release của nhóm.
19. **Vì sao issue không hiển thị commit dù đã push?** Key sai, repository chưa kết nối, user thiếu quyền hoặc quá trình scan/sync chưa hoàn tất.
20. **Commit checker Data Center có tác dụng gì?** Có thể yêu cầu commit message chứa issue key hợp lệ theo cấu hình và license.
21. **PR title có nên chứa issue key?** Có, giúp nhận diện issue và tạo liên kết trong Jira/Bitbucket.
22. **Build status cần đối chiếu với gì?** Commit SHA được kiểm thử.
23. **Jira workflow có thể phản hồi sự kiện Bitbucket nào?** Branch created, commit created, PR created, merged hoặc declined tùy tích hợp.
24. **Khi nào cần kiểm Application Links?** Khi Development panel không hiển thị, issue link lỗi hoặc các hệ thống không trao đổi dữ liệu.
25. **Khi nào coi luồng Jira–Bitbucket hoàn tất?** Khi issue liên kết branch, commit, PR và các trạng thái review/build/merge được phản ánh đúng.

## 23. Tài liệu Atlassian chính thức đã đối chiếu

1. [Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/) — kết nối workspace, grant access hai chiều và đồng bộ DVCS.
2. [Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/) — issue key trong branch, commit, PR và Smart Commits.
3. [Configure development tools](https://support.atlassian.com/jira-software-cloud/docs/configure-development-tools/) — Development panel, tạo branch/PR từ issue và workflow triggers.
4. [Viewing the development information for an issue](https://confluence.atlassian.com/jirasoftwarecloud/visor-the-development-information-for-an-issue-777002795.html) — thông tin development panel theo công cụ được kết nối.
5. [Link Bitbucket with Jira — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html) — Application Links, OAuth, issue key scan và kết nối Jira Cloud.
6. [Jira integration — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html) — branch/commit/PR, Development panel, workflow events và commit checker.
7. [Link Atlassian applications to work together](https://confluence.atlassian.com/applinks/link-atlassian-applications-to-work-together-785449117.html) — Application Links và khuyến nghị OAuth.
8. [Link to Atlassian products using OAuth 2.0](https://confluence.atlassian.com/enterprise/link-to-atlassian-products-using-oauth-2-0-1688928427.html) — incoming/outgoing links và OAuth 2.0 scopes.
9. [Enable Smart Commits](https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/) — enable Smart Commits cho Bitbucket Cloud/Data Center và lưu ý bảo mật.
10. [Use Smart Commits — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/use-smart-commits-802599018.html) — cú pháp comment, time và workflow transition.
11. [Use custom Jira issue keys — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver/use-custom-jira-issue-keys-776640410.html) — issue key pattern mặc định và cấu hình custom.
12. [Troubleshoot application links](https://confluence.atlassian.com/applinks061/troubleshoot-application-links-867188763.html) — kiểm tra reciprocal links và authentication.

*Lưu ý phiên bản và quyền:* Các bước menu, loại authentication, Smart Commits và Development panel có thể thay đổi theo Jira Cloud, Jira Data Center, Bitbucket Cloud hoặc Bitbucket Data Center version. Dùng issue/repository sandbox để thực hành. Không dùng Smart Commit transition, log work hoặc comment trên issue production khi chưa được phép. Luôn kiểm tra quyền user, issue key và workflow trước khi bật automation.
