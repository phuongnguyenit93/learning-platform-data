# Status check không xuất hiện hoặc gắn nhầm commit

Trong quy trình continuous inspection, status check cho biết một commit hoặc pull request (PR) đã hoàn thành các bước build, test, static analysis và quality gate hay chưa. Khi check không xuất hiện, luôn ở trạng thái pending hoặc hiển thị trên commit khác, nhóm có thể không merge được PR dù CI đã chạy, hoặc tệ hơn là merge một thay đổi chưa được kiểm tra đầy đủ.

Để chẩn đoán chính xác, cần phân biệt ba tình huống: workflow không được kích hoạt; workflow đã chạy nhưng không tạo check mà repository mong đợi; và check đã được tạo nhưng gắn với SHA, branch, PR hoặc context name khác. Những tình huống này có nguyên nhân và cách sửa khác nhau. Việc tạo thêm workflow hoặc đổi required checks ngay lập tức có thể che triệu chứng mà không sửa nguyên nhân.

Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, chương **Chẩn đoán sự cố**. Nội dung hướng dẫn kiểm tra vòng đời của status check, xác minh commit SHA và event context, phân tích workflow trigger, quyền API, check identity và branch protection, đồng thời xây dựng quy trình điều tra có bằng chứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt workflow run, job, check run và commit status.
- Xác định chính xác repository, commit SHA, branch, PR và event tạo ra một check.
- Chẩn đoán workflow không chạy, check không được tạo hoặc check gắn sai commit.
- Phân biệt PR head SHA với synthetic merge SHA và merge-group SHA.
- Kiểm tra trigger, branch/path filters, job conditions, concurrency và cancellation.
- Kiểm tra quyền của CI token hoặc integration app khi tạo check/status.
- Đối chiếu check name/context và nguồn phát hành với required checks.
- Xử lý check trùng tên, stale check, rerun và nhiều workflow cùng cập nhật trạng thái.
- Thiết kế check tổng hợp để không bỏ qua required jobs hoặc tạo kết quả xanh giả.
- Thu thập bằng chứng và kiểm thử lại sau khi sửa cấu hình.

## 2. Phân biệt workflow, job, check run và commit status

Các khái niệm này có liên quan nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Câu hỏi chẩn đoán |
|---|---|---|
| **Workflow run** | Một lần thực thi workflow do event hoặc lịch kích hoạt. | Workflow có được trigger không? |
| **Job** | Một nhóm bước chạy trong workflow, có dependency và điều kiện riêng. | Job có được lập lịch, bị skip hay fail? |
| **Step** | Một hành động hoặc command trong job. | Step tạo/publish check có chạy và hoàn tất không? |
| **Check run** | Kết quả kiểm tra gắn với một commit SHA, thường có tên, app nguồn và conclusion. | Check có tồn tại trên đúng SHA và đúng tên không? |
| **Commit status** | Một trạng thái có context được gắn với commit. | Context nào được cập nhật và trạng thái nào đang được ghi? |
| **Required check** | Điều kiện repository yêu cầu trước khi merge. | Required name/source có khớp check thực tế không? |

Một workflow run thành công không có nghĩa mọi check mong đợi đều đã được tạo. Một job bị skip có thể không tạo check như nhóm dự kiến. Một check run tồn tại trên SHA của PR head cũng không nhất thiết thỏa required check đang chờ trên một merge candidate SHA, tùy nền tảng và loại event.

### Mô hình vòng đời

~~~mermaid
flowchart TD
    A[Push / PR / merge queue event] --> B[Workflow trigger evaluation]
    B -->|Không khớp trigger| X[Không có workflow run]
    B -->|Khớp| C[Workflow run created]
    C --> D[Jobs scheduled]
    D -->|Skipped / cancelled| Y[Không có kết quả mong đợi]
    D -->|Executed| E[Build / tests / analysis]
    E --> F[Check run or commit status published]
    F --> G[Attached to repository + commit SHA + context]
    G --> H[Required-check evaluation]
    H --> I[PR merge eligibility]
~~~

Khi check bị thiếu, hãy xác định nó biến mất ở bước nào trong chuỗi. Nếu không có workflow run, điều tra trigger. Nếu run có nhưng job không chạy, điều tra job conditions. Nếu job chạy nhưng check không có, điều tra publisher và quyền. Nếu check tồn tại nhưng PR vẫn pending, kiểm tra SHA, name, source app và required-check configuration.

## 3. Xác định chính xác check đang được mong đợi

Trước khi đọc log, hãy ghi lại check identity mà repository hoặc PR đang chờ.

Một check nên được nhận diện bằng tổ hợp:

- Repository và project.
- Commit SHA đầy đủ.
- Tên check hoặc status context.
- Nguồn tạo check: CI provider, GitHub App, integration hoặc bot.
- Workflow/job tạo check.
- Event và branch/PR context.
- Run ID và attempt.
- Trạng thái: queued, in progress, success, failure, error, neutral hoặc skipped theo nền tảng.

Tên hiển thị giống nhau không đủ để chứng minh hai check là một. Hai app khác nhau có thể tạo check cùng tên trên cùng SHA; một workflow cũng có thể tạo nhiều check cùng tên trên các SHA khác nhau.

### Ghi nhận dữ liệu từ PR

Thu thập:

1. PR number và repository đầy đủ.
2. Source branch và target/base branch.
3. Head SHA hiện tại của PR.
4. Merge candidate hoặc synthetic merge SHA nếu nền tảng tạo.
5. Required checks đang pending hoặc missing.
6. Check run/status hiện có trên từng SHA liên quan.
7. Tên app hoặc integration được yêu cầu nếu policy có ràng buộc nguồn.

Đừng chỉ dựa vào tên branch. Branch có thể được cập nhật trong khi một workflow cũ vẫn đang chạy trên commit trước đó.

## 4. Kiểm tra commit SHA: head, merge và merge-group

Gắn nhầm SHA là nguyên nhân phổ biến khiến check đã chạy nhưng PR vẫn báo thiếu.

### Các loại SHA cần phân biệt

| SHA | Ý nghĩa |
|---|---|
| **Push SHA** | Commit được push lên branch trong event push. |
| **PR head SHA** | Commit mới nhất của source branch/PR contributor. |
| **PR merge SHA** | Commit tổng hợp mà nền tảng tạo để mô phỏng merge PR với base branch; cách dùng phụ thuộc event/provider. |
| **Merge-group SHA** | Commit đại diện cho nhóm thay đổi đang được kiểm tra trong merge queue. |
| **Base SHA** | Commit trên target branch tại thời điểm event hoặc workflow được xử lý. |

Một số nền tảng CI cung cấp nhiều biến SHA khác nhau. Với GitHub Actions, trong sự kiện pull_request, GITHUB_SHA thường đại diện cho merge commit của PR trên ref tổng hợp; PR head SHA có thể đọc từ metadata của pull request. Với push, GITHUB_SHA là commit được push. Với merge_group, workflow cần kiểm tra SHA của merge group. Hãy xác minh semantics theo event và tài liệu nền tảng đang dùng, không áp dụng một biến cho mọi loại trigger.

### Vì sao check gắn nhầm commit?

- Publisher lấy head SHA trong khi required check đang chờ trên merge candidate SHA.
- Workflow dùng base SHA hoặc SHA của branch mặc định thay vì SHA của event.
- Một script lấy HEAD từ checkout sau khi checkout ref khác với ref ban đầu.
- Job chạy trên commit cũ nhưng publish status lên SHA mới.
- Workflow được kích hoạt bởi push và PR cùng lúc, tạo hai check trên hai SHA khác nhau.
- Merge queue yêu cầu check trên merge-group SHA nhưng workflow chỉ lắng nghe pull_request.
- Integration nhận metadata PR nhưng dùng nhầm repository hoặc fork SHA.

### Nguyên tắc xử lý

1. Xác định SHA mà required-check evaluation đang kiểm tra.
2. Xác định SHA của source revision thực sự được checkout và test.
3. Xác định SHA mà publisher dùng để tạo check/status.
4. So sánh ba giá trị và giải thích mọi khác biệt.
5. Chọn một quy ước nhất quán theo event và policy của repository.
6. Đảm bảo kết quả được publish cho đúng commit đã được kiểm tra.

Không sửa bằng cách publish cùng một trạng thái xanh lên nhiều SHA chỉ để PR hết pending. Điều đó có thể tạo bằng chứng sai: commit được merge chưa chắc là commit đã được kiểm tra.

## 5. Xác minh checkout có đúng revision

Workflow có thể được trigger đúng nhưng checkout một ref khác.

Trong log, ghi lại:

- Event name và ref.
- Commit SHA từ event payload.
- Commit SHA thực tế sau checkout.
- Repository origin và remote URL đã làm sạch.
- Base/head SHA nếu là PR.
- Merge-group SHA nếu có merge queue.

Ví dụ shell:

~~~bash
echo "event_ref=$CI_EVENT_REF"
echo "event_sha=$CI_EVENT_SHA"
echo "checkout_sha=$(git rev-parse HEAD)"
echo "branch=$(git branch --show-current)"
git show -s --format='%H %P %s' HEAD
~~~

Các biến CI_EVENT_REF và CI_EVENT_SHA là placeholder, cần ánh xạ sang biến thật của provider. Không in toàn bộ environment vì có thể lộ token hoặc secret.

Nếu checkout SHA không khớp revision được kỳ vọng, kiểm tra:

- Checkout action/task có dùng ref mặc định hay ref chỉ định?
- Workflow có checkout base branch thay vì PR head/merge ref?
- Một step khác có thay đổi HEAD hoặc checkout repository con?
- Shallow clone có làm thiếu commit cần thiết cho merge-base hoặc diff?
- Submodule và generated source có đúng revision không?

## 6. Chẩn đoán workflow không được kích hoạt

Nếu không có workflow run, check chưa thể được tạo. Hãy kiểm tra trigger trước khi điều tra publisher.

### Event trigger

Xác minh workflow có lắng nghe đúng event:

- Push lên branch.
- Pull request được mở, đồng bộ hoặc reopen.
- Merge queue/merge group.
- Release hoặc tag.
- Scheduled run.
- Workflow dispatch hoặc event từ integration.

Một workflow chỉ lắng nghe push sẽ không tự chạy cho mọi PR event. Một workflow chỉ lắng nghe pull_request có thể không chạy cho merge queue nếu không khai báo event tương ứng.

### Branch filters

Kiểm tra pattern branch có khớp source branch hoặc target branch theo semantics của provider không. Cần chú ý:

- Pattern wildcard và thứ tự include/exclude.
- Tên branch có slash, prefix hoặc ký tự đặc biệt.
- Filter áp dụng cho head branch hay base branch.
- Workflow file có tồn tại trên branch/ref mà provider dùng để đánh giá event không.

### Path filters

Path filter có thể bỏ qua workflow khi diff không chứa file trong phạm vi. Điều này hữu ích để giảm chi phí, nhưng có thể khiến required check không được tạo cho PR chỉ thay đổi file ngoài pattern.

Hãy xác minh:

- Path filter đang xét file thay đổi nào.
- File workflow, build config hoặc shared script có nằm trong pattern không.
- Thay đổi ở shared library có cần trigger module consumer không.
- Khi workflow bị skip toàn bộ, provider thể hiện required check thế nào.

Không dựa vào assumption rằng một workflow bị skip luôn được coi là pass hoặc luôn được coi là fail. Hành vi required-check phụ thuộc nền tảng và cách check được tạo. Kiểm thử một PR chỉ thay đổi file ngoài path filter để xác nhận.

### Workflow file và quyền chạy

Kiểm tra workflow file có hợp lệ và được provider nhận diện không; repository có cho phép Actions/CI chạy không; workflow có bị disable hoặc giới hạn bởi policy tổ chức không; event từ fork có bị hạn chế theo security policy không.

## 7. Chẩn đoán job hoặc step bị skip

Workflow run tồn tại nhưng check mong đợi vẫn thiếu có thể do job condition hoặc dependency.

Các nguyên nhân:

- Job có điều kiện branch/PR label không đúng.
- Job phụ thuộc vào job trước đó bị fail hoặc skip.
- Điều kiện chỉ chạy trên default branch.
- Matrix job tạo tên khác với required check đang cấu hình.
- Step publish check bị skip vì condition sai.
- Workflow kết thúc sớm sau lỗi và không chạy bước tổng hợp.
- Concurrency group hủy run cũ khi commit mới được push.

### Kiểm tra job dependency

Vẽ lại dependency graph và xác định job nào tạo check bắt buộc. Nếu job tổng hợp phụ thuộc vào nhiều job, cần xác định cách nó xử lý:

- Một job fail.
- Một job bị skip hợp lệ.
- Một job bị cancel.
- Một job không tạo report.
- Một job chưa hoàn tất.

Job tổng hợp nên chạy theo semantics phù hợp để thu thập trạng thái các job trước đó. Tuy nhiên, nó không được biến job bắt buộc bị fail hoặc thiếu thành pass.

### Skip không đồng nghĩa pass

Phân biệt:

- **Skipped by design:** bước không áp dụng theo policy đã định nghĩa.
- **Skipped unexpectedly:** điều kiện cấu hình sai hoặc dependency bị bỏ qua.
- **Not run:** không có execution evidence.
- **Pass:** bước đã chạy và đạt điều kiện.

Nếu check là required, hãy xác định rõ trường hợp skip được chấp nhận hay phải tạo trạng thái trung gian/neutral. Không dùng trạng thái skip để che một bước chưa được thực thi.

## 8. Kiểm tra tên check và status context

Branch protection hoặc ruleset thường tham chiếu đến tên check/status context. Nếu tên thay đổi sau khi đổi workflow, job hoặc matrix, repository có thể tiếp tục chờ tên cũ.

### Các nguyên nhân phổ biến

- Đổi tên workflow hoặc job.
- Matrix job thêm suffix theo OS/JDK/module.
- Một check cũ được thay bằng nhiều check mới.
- Check name có dấu cách, dấu câu hoặc capitalization khác.
- Hai workflow tạo cùng một tên check.
- Check run name khác commit status context.
- Required check được cấu hình theo app nguồn cụ thể.

### Quy trình đối chiếu

1. Mở danh sách checks/statuses trên đúng commit SHA.
2. Ghi chính xác tên, trạng thái và nguồn app.
3. Mở branch protection/ruleset và ghi required check name/source.
4. So sánh từng ký tự, kể cả khoảng trắng và hậu tố matrix.
5. Kiểm tra check có được tạo từ app được yêu cầu không.
6. Cập nhật cấu hình theo tên thực tế hoặc ổn định tên check trong workflow.

Không đổi required check thành một tên gần giống chỉ để PR pass. Trước khi cập nhật, xác minh check mới thực hiện đúng các bước chất lượng mà policy yêu cầu.

### Dùng một check tổng hợp ổn định

Với pipeline có matrix hoặc nhiều job, có thể tạo một check tổng hợp có tên ổn định, ví dụ “Continuous Inspection”. Check này chỉ pass khi tất cả required jobs đã hoàn tất theo policy. Matrix jobs có thể thay đổi tên nội bộ mà không buộc branch protection thay đổi theo từng tổ hợp.

Check tổng hợp cần:

- Đợi tất cả required jobs.
- Phân biệt fail, error, skipped và not applicable.
- Xác minh report thuộc đúng commit.
- Không pass nếu thiếu một kết quả bắt buộc.
- Ghi liên kết đến các job/report chi tiết.

## 9. Kiểm tra quyền tạo check hoặc commit status

Workflow có thể chạy thành công nhưng publisher không có quyền ghi check/status.

### Nguồn tạo check

Check có thể do:

- CI provider tự tạo từ workflow job.
- GitHub App hoặc integration app.
- Bot dùng token/API.
- Một script gọi Checks API hoặc Commit Status API.
- Một dịch vụ phân tích bên ngoài gửi kết quả về repository.

Xác định đúng thành phần chịu trách nhiệm publish. Không mặc định mọi check đều do cùng một token hoặc app tạo.

### Quyền cần kiểm tra

Với publisher dùng GitHub API, có thể cần quyền checks: write để tạo check runs hoặc statuses: write để tạo commit statuses, tùy API được dùng. Integration app cũng cần được cài đặt vào đúng organization/repository và có quyền phù hợp. Native Actions job checks được nền tảng quản lý theo cơ chế riêng; không cấp thêm quyền API cho workflow nếu không có bước tự publish.

Kiểm tra:

- Token có hết hạn hoặc bị revoke không?
- Token thuộc đúng repository/organization không?
- App installation có bao gồm repository này không?
- Permission scope có đủ cho endpoint đang gọi không?
- Organization policy có giới hạn app hoặc workflow token không?
- Fork PR có bị giới hạn secret/token theo chính sách an toàn không?
- API response có trả 401, 403, 404, 422 hoặc rate limit không?

### Không mở rộng quyền quá mức

Chỉ cấp quyền tối thiểu cho publisher. Một bot chỉ cần tạo check không nên nhận quyền quản trị repository hoặc ghi source nếu không cần. Không đưa token vào log; chỉ ghi HTTP status, request ID và error category đã làm sạch.

## 10. PR từ fork và workflow có quyền đặc biệt

PR từ fork thường có trust level thấp hơn workflow trên protected branch. Nền tảng có thể hạn chế secret hoặc token write để tránh mã không tin cậy lấy credential.

Điều này có thể khiến:

- Scanner không upload được report.
- Bot không tạo được commit status.
- Check từ external app không xuất hiện.
- Workflow chỉ chạy các bước read-only.
- Một workflow đặc quyền không được trigger như kỳ vọng.

Hãy kiểm tra event type và quyền thực tế của token. Không giải quyết bằng cách cấp secret ghi quyền cao cho job chạy mã từ fork. Nếu cần status từ một integration riêng, dùng kiến trúc tách biệt: job không tin cậy chỉ tạo dữ liệu đầu vào an toàn; publisher đặc quyền xác minh nguồn và metadata trước khi ghi check, không thực thi artifact/script không tin cậy trong cùng trust boundary.

## 11. Merge queue và merge-group checks

Repository dùng merge queue có thể yêu cầu check trên một merge-group commit chứ không chỉ trên PR head SHA.

Nếu workflow chỉ lắng nghe pull_request, check có thể xuất hiện trong PR nhưng merge queue vẫn báo thiếu. Hãy:

- Xác định repository có bật merge queue hay không.
- Kiểm tra event merge_group hoặc event tương ứng của provider.
- Xác minh workflow chạy trên merge-group SHA.
- Đảm bảo required checks được tạo trên đúng merge-group commit.
- Kiểm tra concurrency không hủy run merge-group trước khi hoàn tất.
- Không tái sử dụng report của PR head nếu merge-group commit chứa thêm thay đổi từ queue.

Merge-group validation cần kiểm tra đúng nội dung tích hợp dự kiến. Một PR riêng pass không tự chứng minh nhóm thay đổi sau khi xếp hàng vẫn pass.

## 12. Concurrency, cancellation và rerun

Một PR được push nhiều lần có thể tạo nhiều workflow runs. Nếu concurrency policy hủy run cũ, check trên SHA cũ có thể bị giữ ở trạng thái pending/cancelled; check trên SHA mới có thể chưa hoàn tất.

### Các tình huống

- Commit mới được push khi run cũ đang chạy.
- Hai workflow cùng chạy cho push và pull_request.
- Retry/rerun tạo attempt mới nhưng dashboard hiển thị cả attempt cũ.
- Job publisher bị cancel trước khi tạo check.
- Check được publish nhưng run sau đó bị thay thế hoặc stale.

### Cách điều tra

- So sánh run ID và attempt với commit SHA.
- Xác định run nào mới nhất cho PR head và merge candidate.
- Kiểm tra concurrency group key có dùng repository/PR/ref phù hợp không.
- Xem run cũ bị cancelled hay chỉ chậm.
- Kiểm tra publisher có chạy ở attempt hiện tại không.
- Không dùng check xanh từ commit cũ làm bằng chứng cho commit mới.

### Nguyên tắc thiết kế

Concurrency có thể hủy run cũ để tiết kiệm tài nguyên, nhưng pipeline cần đảm bảo commit mới có required check tương ứng. Với job publish/finalize, cân nhắc điều kiện cancellation và tránh để một run cũ ghi đè trạng thái của run mới.

## 13. Hai workflow cùng tạo check

Một repository có thể chạy workflow ở cả push và pull_request. Nếu hai workflow cùng tạo check tên giống nhau, PR có thể hiển thị trạng thái khó hiểu hoặc required check bị ràng buộc với nguồn không mong đợi.

Các dấu hiệu:

- Hai check cùng tên nhưng app/source khác nhau.
- Một check pass, một check pending.
- Một workflow chạy trên head SHA, workflow khác trên merge SHA.
- Check status thay đổi sau khi workflow khác hoàn tất.
- Branch protection báo required check chưa được tạo dù có check tên tương tự.

Cách xử lý:

- Quy định một nguồn authoritative cho mỗi required check.
- Đặt tên check ổn định và có namespace theo workflow/job khi cần.
- Loại bỏ trigger trùng nếu không cần.
- Nếu cả hai event đều cần, phân biệt rõ check theo mục đích và SHA.
- Không để bot và native CI cùng ghi một context nếu không có cơ chế phối hợp.

## 14. Dùng API/CLI để kiểm tra check trên đúng SHA

Khi UI không đủ thông tin, hãy truy vấn check runs và commit statuses của commit cụ thể. Cần dùng quyền đọc phù hợp và không in token.

Ví dụ với GitHub CLI, sau khi xác định owner, repository và SHA:

~~~bash
gh api repos/OWNER/REPO/commits/SHA/check-runs
gh api repos/OWNER/REPO/commits/SHA/status
~~~

Các lệnh này minh họa cách đọc Check Runs API và Commit Status API. Thay OWNER, REPO và SHA bằng giá trị thực; không dùng tên branch nếu mục tiêu là kiểm tra một revision chính xác.

Khi đọc kết quả, ghi:

- Check run name/context.
- App/integration ID hoặc nguồn.
- Head SHA được trả về.
- Status và conclusion.
- Started/completed timestamps.
- External ID hoặc details URL nếu có.
- Số lượng check/status trên SHA.

Nếu API trả về rỗng, xác minh SHA có thuộc repository đó không và token có quyền đọc không. Rỗng không nhất thiết có nghĩa CI chưa chạy; có thể bạn đang truy vấn nhầm repository hoặc SHA.

## 15. Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| Không có workflow run | Event/branch/path filter không khớp, workflow disabled hoặc policy chặn. | Event payload, trigger config, repository Actions settings. |
| Workflow run có nhưng job không xuất hiện | Job condition false, dependency skip hoặc matrix không tạo tổ hợp. | Job graph, evaluated conditions và workflow logs. |
| Job pass nhưng required check pending | Check name/source mismatch hoặc check được gắn SHA khác. | Checks API trên đúng SHA và branch protection rules. |
| Check xuất hiện trên PR head nhưng không trên merge candidate | Publisher dùng head SHA trong khi policy chờ merge SHA. | Head/base/merge SHA và publisher target SHA. |
| Check xuất hiện trên commit cũ | Run cũ hoàn tất sau push mới hoặc publisher dùng stale SHA. | Run ID, attempt, timestamps và SHA. |
| Check publisher trả 403 | Token/app thiếu permission hoặc installation scope. | API response, token identity và app permissions. |
| Check name thay đổi sau refactor workflow | Job/workflow/matrix name đã đổi. | Tên check thực tế và required check config. |
| Merge queue báo thiếu check | Không trigger merge_group hoặc check sai SHA. | Merge-group event, SHA và workflow run. |
| PR fork thiếu scanner status | Secret/token bị hạn chế hoặc integration không có quyền. | Event type, permissions và app installation. |
| Hai check cùng tên có trạng thái khác | Nhiều workflow/app cùng publish context. | Source app, run ID, SHA và workflow identity. |
| Check pending sau cancellation | Publisher/finalizer bị hủy hoặc run mới chưa tạo check. | Concurrency config, cancellation reason và run attempts. |

## 16. Quy trình điều tra có thứ tự

Để tránh thay đổi nhiều cấu hình cùng lúc, hãy điều tra theo chuỗi:

1. **Chụp trạng thái:** PR, repository, required check name/source và SHA đang bị chờ.
2. **Tìm workflow run:** có run cho event đó không? Nếu không, kiểm tra trigger.
3. **Kiểm tra job graph:** job tạo check có được schedule, skip, fail hay cancel?
4. **Xác minh revision:** event SHA, checkout SHA và publish SHA có khớp policy không?
5. **Kiểm tra publisher:** step/API/app nào tạo check, response và permission ra sao?
6. **Đối chiếu check identity:** name/context, app source và SHA có đúng required check không?
7. **Kiểm tra concurrency/rerun:** có run cũ hoặc publisher khác ghi đè không?
8. **Kiểm tra branch protection/ruleset:** required check còn đúng tên và source không?
9. **Sửa một nguyên nhân:** thay trigger, SHA mapping, permission hoặc name theo bằng chứng.
10. **Chạy lại và xác minh:** tạo commit/run mới, truy vấn check trên đúng SHA và xác nhận merge policy.

Ghi lại giả thuyết, bằng chứng trước sửa, thay đổi đã thực hiện và kết quả sau sửa. Nếu thay đồng thời nhiều thứ, sẽ khó biết nguyên nhân thực sự.

## 17. Thiết kế check tổng hợp đáng tin cậy

Với pipeline có nhiều job như compile, tests, coverage và static analysis, một check tổng hợp có thể tạo điểm kết luận duy nhất cho PR.

Check tổng hợp cần:

- Có tên ổn định được khai báo trong branch protection/ruleset.
- Chạy trên đúng event revision và SHA mà repository mong đợi.
- Đợi mọi required jobs hoàn tất hoặc xác định rõ trạng thái không áp dụng.
- Đọc kết quả từ đúng workflow run và commit.
- Không pass nếu một job bắt buộc fail, error hoặc thiếu report.
- Không chấp nhận artifact từ commit khác.
- Ghi lý do fail và link đến từng job/report.
- Chỉ có một publisher authoritative cho check đó.

### Bảng tổng hợp trạng thái

| Job | Trạng thái | Có phải required? | Kết quả check tổng hợp |
|---|---|---|---|
| Compile | PASS | Có | Tiếp tục đánh giá. |
| Unit tests | FAIL | Có | FAIL. |
| Coverage | PARTIAL | Có | Incomplete; không pass. |
| Static analysis | PASS | Có | Tiếp tục đánh giá. |
| Docs lint | SKIPPED | Không áp dụng theo policy | Không chặn nếu điều kiện skip đã được xác minh. |

Trong ví dụ, unit tests fail nên check tổng hợp phải fail dù các bước khác pass. Coverage partial cũng cần được thể hiện, không được coi là coverage zero hoặc pass.

## 18. Kiểm tra cấu hình required checks

Khi check thực tế đã tồn tại trên đúng SHA nhưng PR vẫn không cho merge, xem lại cấu hình branch protection hoặc repository ruleset.

Xác minh:

- Tên required check có khớp chính xác không?
- Check được yêu cầu từ app/integration cụ thể không?
- Có rule cũ và rule mới cùng áp dụng không?
- Required check có được đổi tên sau khi workflow refactor không?
- Có required workflow bị skip do path filter không?
- Merge queue có yêu cầu một check riêng trên merge-group SHA không?
- Branch rule áp dụng đúng repository và target branch không?

Chỉ thay đổi required-check policy khi đã xác minh check mới có cùng mức bảo đảm. Nếu thay một check chi tiết bằng check tổng hợp, phải chứng minh check tổng hợp chờ và tổng hợp đủ tất cả điều kiện bắt buộc.

## 19. Kiểm thử sau khi sửa

Không chỉ kiểm tra một PR đang bị lỗi. Hãy xác minh các event và đường đi liên quan:

| Kịch bản | Điều cần xác nhận |
|---|---|
| Push lên branch | Check gắn đúng push SHA. |
| Mở PR | Workflow chạy đúng event và check gắn đúng revision theo policy. |
| Push commit mới vào PR | Check cũ không được dùng thay check của commit mới. |
| PR chỉ đổi file ngoài path filter | Hành vi skip và required-check được xác định rõ. |
| PR từ fork | Quyền an toàn được giữ và status behavior được hiểu rõ. |
| Rerun workflow | Attempt mới không làm sai trạng thái của SHA hoặc run khác. |
| Hai trigger push/PR cùng hoạt động | Không tạo check trùng hoặc xung đột nguồn. |
| Merge queue | Check được tạo trên merge-group SHA. |
| Publisher mất quyền | Pipeline báo lỗi publish rõ ràng, không báo pass giả. |
| Job bị cancel | Check thể hiện trạng thái phù hợp và run mới có check tương ứng. |

Sau khi sửa, lưu bằng chứng gồm commit SHA, run ID, job logs, check identity và trạng thái required-check evaluation. Một lần PR pass là chưa đủ nếu các event khác vẫn có thể tạo check sai.

## 20. Ví dụ xuyên suốt: PR CI chạy nhưng branch protection vẫn pending

Một PR cập nhật source code. CI hiển thị workflow “Java Quality” đã chạy thành công, nhưng branch protection vẫn báo required check “Continuous Inspection” đang chờ.

### Điều tra

1. Mở PR và ghi head SHA hiện tại.
2. Xác định event là pull_request; ghi merge candidate SHA mà nền tảng dùng.
3. Kiểm tra workflow run: job compile, tests và analyzer đều pass.
4. Mở checks trên đúng SHA mà required-check evaluation đang chờ.
5. Phát hiện check “Java Quality” được tạo trên head SHA, còn required check “Continuous Inspection” chưa có trên merge SHA.
6. Kiểm tra cấu hình: workflow publisher dùng metadata head SHA và tên check cũ.

### Khắc phục

- Chọn một check tổng hợp authoritative tên “Continuous Inspection”.
- Publisher lấy SHA theo semantics của event và revision đã thực sự được kiểm tra.
- Bảo đảm workflow hỗ trợ event cần thiết, gồm merge queue nếu repository bật tính năng đó.
- Cập nhật required-check configuration sau khi xác minh check mới bao phủ đủ required jobs.
- Chạy lại PR và truy vấn checks trên đúng SHA.

### Xác minh

PR chỉ được coi là đủ điều kiện khi check tổng hợp xuất hiện trên đúng revision, có nguồn publisher mong đợi và kết luận dựa trên đầy đủ required jobs. Không sao chép trạng thái pass từ head SHA sang merge SHA nếu nội dung hai revision khác nhau.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ nhìn trạng thái workflow run. | Bỏ qua việc check có được tạo trên đúng SHA hay không. | Kiểm tra check run/status riêng. |
| Dùng một biến SHA cho mọi event. | Check gắn nhầm head, merge hoặc merge-group commit. | Ánh xạ SHA theo event và policy. |
| Đổi required check ngay khi thấy pending. | Có thể bỏ qua kiểm tra bắt buộc thật. | Xác minh check identity và mức bảo đảm trước khi đổi. |
| Tạo thêm workflow trùng để “thử”. | Nhiều check cùng tên và nguồn, khó xác định authoritative. | Điều tra run hiện có và chỉ có một publisher. |
| Cấp token quyền rộng cho PR fork. | Mã không tin cậy có thể truy cập secret/quyền ghi. | Tách trust boundary và cấp quyền tối thiểu. |
| Bỏ qua path-filter behavior. | PR không tạo required check và bị pending. | Thiết kế check trung gian hoặc trigger phù hợp; kiểm thử skip semantics. |
| Không xử lý merge queue. | PR pass nhưng merge group thiếu check. | Lắng nghe merge-group event và check đúng SHA. |
| Dùng check xanh từ commit cũ. | Commit mới chưa được kiểm tra nhưng có thể được merge. | Gắn run/check với đúng revision và từ chối stale evidence. |
| Cho nhiều workflow ghi cùng context. | Trạng thái bị ghi đè hoặc hiển thị mâu thuẫn. | Chỉ định nguồn authoritative và tên check rõ ràng. |
| Không kiểm tra API response. | Publisher lỗi permission nhưng pipeline vẫn báo xanh. | Kiểm tra response, ghi request ID và fail đúng policy. |

## 22. Checklist chẩn đoán status check

### Identity và SHA

- [ ] Đã ghi repository, PR, branch và required check name/source.
- [ ] Đã xác định head SHA, merge SHA, base SHA hoặc merge-group SHA phù hợp.
- [ ] Checkout SHA và publish SHA được đối chiếu với revision đã kiểm tra.
- [ ] Không dùng check của commit cũ làm bằng chứng cho commit mới.

### Workflow và job

- [ ] Event trigger và branch/path filters khớp.
- [ ] Workflow file được enable và provider chấp nhận.
- [ ] Job tạo check không bị skip/cancel ngoài dự kiến.
- [ ] Dependency graph và matrix job names được kiểm tra.
- [ ] Merge queue event được hỗ trợ nếu repository dùng merge queue.
- [ ] Concurrency/rerun không làm publisher cũ ghi đè trạng thái mới.

### Publisher và required checks

- [ ] Xác định đúng publisher: native CI, app, bot hay API script.
- [ ] Token/app có quyền tối thiểu cần thiết và đúng repository scope.
- [ ] Check name/context khớp chính xác required-check configuration.
- [ ] Check source app đúng với policy nếu có ràng buộc.
- [ ] Chỉ có một nguồn authoritative cho required check.
- [ ] Check tổng hợp không pass khi required report thiếu hoặc job fail.

### Bằng chứng và xác minh

- [ ] Đã xem workflow run, job logs, API response và check trên đúng SHA.
- [ ] Có run ID, attempt, timestamp và analysis/build identity.
- [ ] Đã kiểm thử push, PR, fork, path-filter, rerun và merge queue phù hợp.
- [ ] Đã xác minh PR chỉ pass khi đúng commit được kiểm tra.
- [ ] Thay đổi cấu hình và kết quả sau sửa được ghi lại.

Status check không xuất hiện hoặc gắn nhầm commit thường là vấn đề về event, revision, publisher hoặc check identity. Bằng cách lần theo vòng đời từ trigger đến workflow, job, publisher, SHA và required-check evaluation, nhóm có thể xác định chính xác điểm đứt. Khi check được tạo bởi một nguồn authoritative, gắn với đúng commit đã kiểm tra và tổng hợp đầy đủ các điều kiện bắt buộc, continuous inspection mới cung cấp bằng chứng đáng tin cậy cho quyết định merge.
