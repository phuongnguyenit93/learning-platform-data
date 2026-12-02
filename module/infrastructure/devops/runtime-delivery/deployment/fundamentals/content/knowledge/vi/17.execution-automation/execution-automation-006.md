# Lưu tiến độ và phân biệt bước đã làm với bước chưa hoàn tất

Một quy trình triển khai có thể gồm nhiều bước: kiểm tra đầu vào, lấy artifact, xác thực cấu hình, xin phê duyệt, cập nhật workload, chờ readiness và xác minh qua đường truy cập thực. Nếu pipeline bị ngắt giữa chừng, người vận hành cần biết chính xác bước nào đã hoàn tất, bước nào đang chạy, bước nào thất bại và bước nào chưa được thực hiện. Nếu chỉ nhìn một trạng thái chung như “pipeline failed”, họ có thể chạy lại cả quy trình và vô tình lặp lại những hành động đã thành công.

Tự động hóa thực thi đáng tin cậy cần lưu tiến độ một cách bền vững. Mỗi lần chạy phải có định danh riêng; mỗi bước phải có trạng thái, thời điểm, lần thử, đầu ra và bằng chứng phù hợp. Khi tiếp tục sau lỗi, hệ thống phải dựa trên trạng thái đã lưu và xác minh các tác động bên ngoài trước khi quyết định chạy lại.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này là nền tảng để thiết kế pipeline có thể tạm dừng, tiếp tục, retry và điều tra mà không nhầm lẫn giữa “đã bắt đầu”, “đã gửi yêu cầu” và “đã hoàn tất”. Lưu tiến độ đúng cách giúp giảm thao tác lặp, giữ audit trail và hỗ trợ khôi phục có kiểm soát.

## 1. Một lần chạy có nhiều trạng thái khác nhau

Không nên biểu diễn toàn bộ tiến trình bằng một biến boolean như success hoặc failed. Một workflow triển khai có thể đang chờ phê duyệt, đang retry, bị chặn do thiếu tài nguyên hoặc đã thực hiện xong một số bước nhưng chưa hoàn tất toàn bộ release.

Các khái niệm cần phân biệt:

- **Workflow run:** một lần thực thi cụ thể của quy trình, có run ID riêng.
- **Step:** một công việc có đầu vào, hành động, kết quả và điều kiện hoàn tất xác định.
- **Attempt:** một lần thử thực hiện step. Một step có thể có nhiều attempt.
- **Checkpoint:** trạng thái bền vững được lưu tại ranh giới an toàn để có thể tiếp tục.
- **Output/artifact:** kết quả do step tạo ra, ví dụ digest, release manifest, báo cáo kiểm tra hoặc deployment revision.
- **Evidence:** thông tin chứng minh step đã đạt điều kiện hoàn tất, ví dụ approval ID, rollout status hoặc kết quả smoke test.

Workflow run chỉ được xem là hoàn tất khi mọi step bắt buộc đã đạt trạng thái kết thúc phù hợp và điều kiện hoàn tất của toàn quy trình đã được xác nhận. Một step đã chạy qua không có nghĩa step đó đã thành công.

## 2. Mô hình trạng thái cho workflow và step

Một mô hình trạng thái rõ ràng giúp người vận hành và hệ thống tự động hiểu bước tiếp theo. Tên trạng thái có thể khác nhau giữa các công cụ, nhưng ý nghĩa cần nhất quán.

| Trạng thái | Ý nghĩa | Có được xem là hoàn tất thành công? |
| --- | --- | --- |
| Pending | Đã được lập kế hoạch nhưng chưa bắt đầu | Không |
| Ready | Đủ điều kiện để chạy, đang chờ worker | Không |
| Running | Đã bắt đầu thực thi | Không |
| Waiting approval | Đang chờ quyết định của người có quyền | Không |
| Retry waiting | Đang chờ thời điểm thử lại | Không |
| Succeeded | Hành động đã hoàn tất và kết quả được xác minh/lưu | Có |
| Failed | Step thất bại theo kết quả đã biết | Không |
| Blocked | Không thể tiếp tục do điều kiện hoặc phụ thuộc chưa đạt | Không |
| Skipped | Được bỏ qua theo rule đã định và có lý do | Không tự động |
| Cancelled | Đã dừng theo yêu cầu hoặc chính sách | Không |
| Outcome unknown | Không xác định được hành động bên ngoài đã thành công hay chưa | Không |
| Compensating | Đang thực hiện hành động bù để xử lý tác động trước đó | Không |
| Compensated | Hành động bù đã hoàn tất và được xác minh | Không đồng nghĩa workflow thành công |

Điểm quan trọng là chỉ dùng Succeeded khi có bằng chứng cho thấy điều kiện hoàn tất đã đạt. Một command trả exit code 0 có thể là bằng chứng cho bước chạy command, nhưng nếu bước đó nhằm triển khai production thì cần thêm xác minh workload thực tế đã cập nhật đúng release.

### Trạng thái workflow tổng thể

Workflow run có thể có các trạng thái:

- **Running:** có ít nhất một step đang thực thi và chưa bị tạm dừng.
- **Waiting:** đang chờ phê duyệt, lịch chạy, lock hoặc dependency.
- **Succeeded:** tất cả step bắt buộc hoàn tất thành công hoặc được bỏ qua hợp lệ.
- **Failed:** workflow không thể tiếp tục theo chính sách và có lỗi đã xác định.
- **Cancelled:** đã dừng theo yêu cầu hoặc chính sách.
- **Partially completed:** một số tác động đã xảy ra nhưng mục tiêu tổng thể chưa đạt.
- **Needs reconciliation:** có step outcome unknown cần đối chiếu trạng thái bên ngoài trước khi resume.

Không nên gộp Partially completed hoặc Needs reconciliation vào Failed rồi lập tức chạy lại từ đầu. Các trạng thái này cho biết cần kiểm tra và xử lý tiến độ trước khi tiếp tục.

## 3. Tách “đã bắt đầu” khỏi “đã hoàn tất”

Một step thường có nhiều mốc:

1. Được lập kế hoạch.
2. Được worker nhận.
3. Bắt đầu thực thi.
4. Gửi yêu cầu hoặc tạo tác động bên ngoài.
5. Nhận phản hồi.
6. Xác minh kết quả.
7. Lưu trạng thái hoàn tất bền vững.

Các mốc này không tương đương. Ví dụ, pipeline gửi lệnh cập nhật Deployment rồi bị mất kết nối trước khi nhận phản hồi. Không thể kết luận lệnh thất bại chỉ vì client timeout; Kubernetes có thể đã nhận và thực hiện yêu cầu. Step lúc này cần được đánh dấu outcome unknown, sau đó đọc trạng thái Deployment để đối chiếu.

Tương tự, việc bắt đầu một smoke test không có nghĩa test đã đạt. Việc tạo một yêu cầu phê duyệt không có nghĩa đã được phê duyệt. Việc tải artifact không có nghĩa digest đã được xác minh. Mỗi step cần định nghĩa rõ điều kiện chuyển sang Succeeded.

### Quy tắc hoàn tất

Một step nên chỉ chuyển sang Succeeded khi:

- Hành động đã thực hiện xong theo hợp đồng của step.
- Kết quả đầu ra đã được thu thập.
- Điều kiện thành công đã được kiểm tra.
- Output/evidence cần thiết đã được lưu bền vững.
- Trạng thái Succeeded đã được ghi vào execution store.

Nếu hệ thống bên ngoài đã thay đổi nhưng chưa lưu được kết quả vào execution store, cần reconciliation trước khi retry. Nếu không, workflow có thể lặp lại hành động đã xảy ra.

## 4. Lưu tiến độ bền vững bằng checkpoint

Checkpoint là bản ghi bền vững về trạng thái workflow tại một điểm có thể tiếp tục an toàn. Checkpoint nên chứa đủ thông tin để biết:

- Run ID và workflow definition/version.
- Step hiện tại và trạng thái các step phụ thuộc.
- Input đã được chốt cho lần chạy.
- Output và reference đến artifact.
- Attempt count, thời điểm bắt đầu/kết thúc và worker identity.
- Approval hoặc decision đã nhận.
- Evidence và trạng thái xác minh.
- Thông tin cần để resume hoặc reconcile.

Không nên chỉ lưu số thứ tự bước như “đang ở bước 6”. Nếu workflow definition thay đổi, số thứ tự có thể trỏ đến công việc khác. Nên dùng step ID ổn định và lưu workflow version để diễn giải checkpoint đúng với định nghĩa lúc chạy.

### Checkpoint ở ranh giới an toàn

Nên ghi checkpoint sau khi một step hoàn tất và trước khi step phụ thuộc bắt đầu. Với step dài, có thể lưu checkpoint con theo từng đơn vị công việc đã hoàn thành.

Ví dụ, backfill dữ liệu theo batch có thể lưu:

- Batch ID hoặc khoảng khóa đã xử lý.
- Số bản ghi đọc/ghi.
- Watermark hoặc cursor tiếp theo.
- Checksum hoặc kết quả đối soát.
- Thời điểm và trạng thái batch.

Khi tiếp tục, worker chỉ xử lý phần chưa hoàn tất sau khi xác minh checkpoint và dữ liệu đích. Checkpoint không thay thế tính idempotent; nó giúp xác định vị trí tiếp tục, còn idempotency giúp việc retry không tạo tác động lặp ngoài ý muốn.

## 5. Ví dụ cấu trúc execution record

Một execution store có thể lưu run và step riêng. Ví dụ rút gọn:

~~~yaml
run:
  id: deploy-orders-prod-9032
  workflow: production-deployment
  workflowVersion: "7"
  status: partially_completed
  createdAt: "2026-12-02T09:00:00Z"
  updatedAt: "2026-12-02T09:18:00Z"
  input:
    releaseId: orders-api-prod-2026-12-02-021
    artifactDigest: sha256:4d3f...full-digest
    configRevision: 8f31a2c...commit
    target: prod-cluster-a/orders
  steps:
    - id: validate-release
      status: succeeded
      attempts: 1
      outputRef: evidence/validate-release.json
    - id: deploy-workload
      status: succeeded
      attempts: 1
      outputRef: evidence/deployment-revision.json
    - id: verify-public-route
      status: running
      attempts: 1
      startedAt: "2026-12-02T09:17:00Z"
    - id: expand-traffic
      status: pending
      attempts: 0
~~~

Ví dụ chỉ minh họa cấu trúc. Giá trị digest, commit và thời gian cần được lấy từ hệ thống thực tế. Không lưu secret value trong execution record; chỉ lưu secret reference hoặc version ID được phép.

Với hệ thống yêu cầu audit cao, nên lưu event chuyển trạng thái theo dạng append-only hoặc có lịch sử thay đổi. Snapshot hiện tại giúp đọc nhanh, còn event history giúp tái dựng vì sao workflow đi đến trạng thái đó.

## 6. Lưu event và snapshot

Có hai cách lưu tiến độ thường gặp:

**Snapshot state:** lưu trạng thái mới nhất của run và từng step. Cách này dễ truy vấn và resume, nhưng nếu chỉ ghi đè mà không giữ lịch sử, việc điều tra sẽ khó hơn.

**Event history:** lưu các sự kiện như StepStarted, AttemptFailed, ApprovalGranted, StepSucceeded và RunPaused. Trạng thái hiện tại được tính từ chuỗi sự kiện. Cách này giữ được lịch sử chi tiết nhưng cần xử lý thứ tự, trùng lặp và dung lượng.

Nhiều hệ thống kết hợp cả hai: event history làm audit trail, snapshot làm trạng thái hiện tại để đọc nhanh. Cần bảo đảm snapshot và event được ghi nhất quán hoặc có cơ chế phát hiện và sửa sai lệch.

### Ghi trạng thái nguyên tử

Khi chuyển step sang Succeeded, output reference và trạng thái nên được ghi trong cùng transaction nếu cùng một database hỗ trợ. Nếu output được lưu ở object storage và state lưu ở database khác, cần thiết kế thứ tự ghi và reconciliation:

1. Ghi output vào nơi lưu trữ bền vững.
2. Xác minh output có thể đọc lại và checksum đúng.
3. Ghi reference cùng trạng thái step trong execution store.
4. Nếu bước 3 thất bại, giữ output như dữ liệu chưa được commit và reconcile trước khi retry.

Không đánh dấu Succeeded trước khi output quan trọng đã được lưu. Nếu state nói đã thành công nhưng evidence không tồn tại, lần resume có thể bỏ qua một bước thực ra chưa hoàn chỉnh.

## 7. Retry và tính idempotent

Retry là thực hiện lại một step sau lỗi tạm thời. Nhưng retry an toàn phụ thuộc vào bản chất hành động.

**Idempotent** nghĩa là thực hiện cùng một thao tác nhiều lần tạo ra kết quả tương đương với thực hiện một lần, trong phạm vi định nghĩa của thao tác. Ví dụ:

- Đặt desired replicas của Deployment thành 5 có thể được thiết kế idempotent.
- Tạo resource với một tên xác định và xử lý trường hợp đã tồn tại có thể idempotent.
- Ghi một bản ghi với idempotency key duy nhất có thể ngăn tạo trùng.
- Gửi email hoặc tạo thanh toán mới thường không tự động idempotent nếu không có cơ chế chống trùng.

Trước khi cấu hình retry, cần xác định:

- Step có tạo side effect không?
- Có idempotency key hoặc operation ID không?
- Có thể truy vấn trạng thái thao tác trước khi retry không?
- Lỗi là transient hay permanent?
- Số lần thử tối đa và khoảng chờ là bao nhiêu?
- Khi hết retry, workflow chuyển Failed, Blocked hay Needs reconciliation?

### Backoff và giới hạn retry

Với lỗi tạm thời như rate limit hoặc service unavailable, có thể dùng exponential backoff và jitter. Backoff tăng dần thời gian chờ giữa các lần thử; jitter thêm độ ngẫu nhiên để nhiều worker không cùng retry vào một thời điểm.

Không nên retry vô hạn. Cần giới hạn attempt, tổng thời gian, loại lỗi được retry và ngân sách retry theo dependency. Lỗi cấu hình, quyền bị từ chối hoặc input không hợp lệ thường cần sửa nguyên nhân thay vì retry liên tục.

## 8. Xử lý kết quả không xác định sau timeout

Một tình huống khó là worker gửi lệnh đến hệ thống bên ngoài, hệ thống đã thực hiện nhưng phản hồi bị mất. Worker chỉ thấy timeout.

Không nên tự động đánh dấu Failed rồi chạy lại. Trạng thái phù hợp là Outcome unknown hoặc Needs reconciliation.

Ví dụ:

1. Pipeline gửi yêu cầu cập nhật image digest cho Deployment.
2. API server nhận yêu cầu và cập nhật Pod template.
3. Kết nối giữa pipeline và API server bị ngắt trước khi phản hồi đến worker.
4. Worker timeout.
5. Workflow lưu attempt ở trạng thái outcome unknown.
6. Reconciliation đọc Deployment, kiểm tra template digest và rollout status.
7. Nếu trạng thái đích đã đạt, step có thể được xác nhận Succeeded.
8. Nếu chưa có tác động, worker có thể retry theo idempotency policy.
9. Nếu trạng thái không nhất quán, chuyển sang Blocked để người vận hành xem xét.

Đây là cách tránh giả định “không nhận được response” đồng nghĩa “hệ thống chưa thực hiện”.

## 9. Resume từ checkpoint thay vì chạy lại từ đầu

Khi workflow bị gián đoạn, resume cần:

1. Nạp run ID và workflow version.
2. Đọc snapshot và event history.
3. Xác minh input, artifact digest và target vẫn đúng.
4. Phân loại từng step: succeeded, failed, running, pending, skipped hoặc outcome unknown.
5. Reconcile các step có side effect hoặc attempt bị gián đoạn.
6. Xác minh output/evidence của step đã thành công vẫn tồn tại.
7. Kiểm tra approval còn hiệu lực và chưa hết hạn.
8. Tính các step có thể chạy tiếp dựa trên dependency graph.
9. Khởi động lại chỉ các step chưa hoàn tất hoặc được phép retry.
10. Ghi sự kiện resume và tiếp tục giám sát đến khi workflow đạt trạng thái kết thúc.

Không nên chạy lại step Succeeded chỉ vì workflow tổng thể chưa thành công. Nếu cần chạy lại một step đã thành công do input thay đổi, tạo execution mới hoặc ghi nhận một lần re-execution có chủ đích, không sửa lịch sử để giả vờ step chưa từng hoàn tất.

## 10. Phụ thuộc giữa các step và điều kiện bỏ qua

Workflow thường có dependency graph. Ví dụ:

- Validate release phải hoàn tất trước khi deploy.
- Deploy phải hoàn tất trước khi kiểm tra rollout.
- Smoke test phải đạt trước khi mở rộng traffic.
- Approval production phải có trước khi thay đổi production.

Một step chỉ nên Ready khi tất cả prerequisite bắt buộc đã đạt trạng thái cho phép. Nếu prerequisite Failed hoặc Blocked, step phụ thuộc phải giữ trạng thái Blocked hoặc Pending theo mô hình, kèm lý do.

### Skipped không có nghĩa Succeeded

Một step có thể được bỏ qua vì điều kiện không áp dụng, ví dụ không cần migration khi release không thay đổi schema. Cần lưu:

- Rule hoặc điều kiện dẫn đến skip.
- Giá trị đầu vào được dùng để đánh giá rule.
- Người hoặc hệ thống quyết định.
- Thời điểm và workflow version.

Không nên đánh dấu Succeeded chỉ để làm workflow xanh nếu step chưa được thực hiện. Báo cáo cần phân biệt rõ Succeeded, Skipped và Not applicable.

Nếu một step bị skip nhưng lại là prerequisite bắt buộc của step sau, workflow definition cần quy định rõ skip có được xem là thỏa điều kiện dependency hay không.

## 11. Approval là trạng thái chờ, không phải bước đã hoàn tất

Các bước cần phê duyệt production thường kéo dài hơn một phiên làm việc. Khi gửi yêu cầu phê duyệt, workflow phải lưu trạng thái Waiting approval cùng:

- Approval request ID.
- Người hoặc nhóm có quyền phê duyệt.
- Phạm vi thay đổi và release ID.
- Nội dung cần review.
- Thời điểm gửi và thời hạn hiệu lực.
- Quyết định, người quyết định và lý do.

Chỉ khi nhận quyết định hợp lệ và xác minh đúng approval request, step mới chuyển sang trạng thái phù hợp như Succeeded hoặc Rejected/Failed. Việc gửi thông báo hoặc tạo ticket không đồng nghĩa đã được phê duyệt.

Nếu approval hết hạn, release input thay đổi hoặc artifact digest thay đổi sau phê duyệt, cần đánh giá lại và có thể yêu cầu approval mới. Không tái sử dụng phê duyệt cũ cho một nội dung triển khai khác.

## 12. Lưu output, log và evidence

Log cho biết điều gì đã xảy ra trong quá trình chạy; output là kết quả của step; evidence chứng minh điều kiện hoàn tất. Ba loại dữ liệu này có vai trò khác nhau.

| Loại dữ liệu | Ví dụ | Cách lưu |
| --- | --- | --- |
| Log | Command output, lỗi, thời gian chạy | Log store có retention và quyền truy cập |
| Output | Digest, release manifest, deployment revision | Artifact/object store hoặc execution store |
| Evidence | Approval ID, test report, rollout verification | Reference có version và checksum |
| State | Step status, attempt count, timestamps | Durable workflow database |
| Audit event | Actor, action, before/after, reason | Kho audit có kiểm soát sửa/xóa |

Nên lưu reference đến output lớn thay vì nhúng toàn bộ file vào state record. Reference phải đủ ổn định để đọc lại khi resume hoặc audit.

Không lưu token, password, private key hoặc nội dung secret trong log, output hay checkpoint. Nếu step cần secret, chỉ lưu secret reference/version ID và danh tính đã sử dụng theo chính sách.

## 13. Lock, lease và tránh hai worker chạy cùng step

Nếu workflow engine có nhiều worker, hai worker có thể cùng nhận một step do retry, network partition hoặc lease hết hạn. Cần cơ chế điều phối để tránh thực hiện đồng thời các side effect không an toàn.

Các kỹ thuật thường dùng:

- **Lease:** quyền xử lý step có thời hạn; worker phải gia hạn khi tiếp tục.
- **Lock:** ngăn worker khác thực hiện cùng tài nguyên trong một khoảng thời gian.
- **Fencing token:** số thứ tự tăng dần để hệ thống đích từ chối thao tác từ worker có lease cũ.
- **Compare-and-swap/version check:** chỉ cập nhật state nếu version hiện tại vẫn đúng.
- **Idempotency key:** hệ thống đích nhận diện các lần gọi lặp của cùng một operation.

Lock đơn thuần không đủ nếu worker cũ vẫn có thể tiếp tục sau khi lease hết hạn. Fencing token hoặc kiểm tra version ở hệ thống đích giúp ngăn worker cũ ghi đè kết quả mới.

## 14. Hủy workflow và hành động bù

Hủy một workflow không có nghĩa mọi tác động đã xảy ra tự động biến mất. Nếu pipeline đã tạo tài nguyên, thay đổi traffic hoặc chạy migration, cần quyết định hành động tiếp theo.

Một số step có thể có compensation:

- Tạo canary route có thể được bù bằng cách đưa weight về 0.
- Tăng replica có thể được bù bằng cách khôi phục desired replicas.
- Tạo tài nguyên tạm có thể được bù bằng cách xóa tài nguyên đó.
- Ghi dữ liệu có thể cần nghiệp vụ bù hoặc roll-forward, không phải xóa ngược tùy tiện.

Compensation là một hành động mới, có trạng thái và evidence riêng. Không nên sửa lịch sử step ban đầu thành “chưa từng chạy”. Lưu cả sự kiện ban đầu và hành động bù để audit.

Một workflow có thể ở trạng thái Compensating trong khi thực hiện các hành động bù, rồi chuyển sang Compensated khi đã xác minh. Nếu compensation thất bại, cần báo rõ các tác động còn tồn tại và yêu cầu reconciliation hoặc can thiệp.

## 15. Ví dụ: pipeline triển khai orders API có thể resume

Một workflow production gồm các step:

| Step ID | Công việc | Điều kiện Succeeded |
| --- | --- | --- |
| validate-release | Kiểm tra release manifest | Artifact/config/target hợp lệ, policy đạt |
| verify-artifact | Xác minh image | Digest và chữ ký/provenance đạt |
| request-approval | Xin phê duyệt | Approval ID hợp lệ và đúng release |
| deploy-workload | Cập nhật Deployment | Pod template chứa digest mong muốn |
| wait-available | Chờ rollout | Replica mới đạt số lượng available |
| verify-public-route | Kiểm tra domain thực | Smoke test đạt và release ID đúng |
| expand-traffic | Mở rộng canary | Traffic policy cập nhật và được đọc lại |
| record-release | Ghi release record | Metadata và evidence được lưu bền vững |

Giả sử workflow đã hoàn tất bốn bước đầu, đang chờ wait-available thì worker bị restart. Execution store ghi:

~~~yaml
runId: deploy-orders-prod-9032
status: running
steps:
  validate-release: succeeded
  verify-artifact: succeeded
  request-approval: succeeded
  deploy-workload: succeeded
  wait-available:
    status: running
    attempt: 1
  verify-public-route: pending
  expand-traffic: pending
  record-release: pending
~~~

Khi resume, workflow không chạy lại build, verify artifact hoặc deploy chỉ vì worker cũ đã dừng. Nó đọc lại Deployment, kiểm tra digest và trạng thái rollout. Nếu Pod mới đã available, step wait-available được xác nhận Succeeded và workflow tiếp tục verify-public-route. Nếu rollout vẫn đang tiến triển, workflow tiếp tục chờ theo deadline. Nếu rollout thất bại, workflow chuyển sang xử lý lỗi đã định.

Nếu worker mất kết nối ngay sau khi gửi lệnh deploy, trạng thái deploy-workload phải được reconcile trước khi retry. Không thể suy luận từ timeout rằng Deployment chưa được cập nhật.

## 16. Những lỗi thường gặp

**Chỉ lưu trạng thái workflow tổng thể:** không biết step nào đã hoàn tất và dễ chạy lặp tác động. Lưu state riêng cho từng step và attempt.

**Đánh dấu Succeeded khi command vừa bắt đầu:** trạng thái không phản ánh kết quả. Chỉ hoàn tất sau khi kiểm tra điều kiện và lưu evidence.

**Retry mọi lỗi:** lỗi cấu hình hoặc quyền không tự biến mất khi retry; side effect có thể bị lặp. Phân loại lỗi và thiết kế idempotency.

**Coi timeout là thất bại chắc chắn:** hệ thống bên ngoài có thể đã thực hiện yêu cầu. Dùng Outcome unknown và reconciliation.

**Chạy lại từ đầu khi resume:** có thể lặp deploy, migration, gửi thông báo hoặc tạo tài nguyên. Tiếp tục từ checkpoint sau khi xác minh các step trước.

**Không lưu workflow version:** checkpoint cũ có thể bị diễn giải theo logic mới. Gắn version definition với mỗi run.

**Coi Skipped là Succeeded:** che giấu việc một bước chưa được thực hiện. Lưu lý do và rule skip riêng.

**Lưu secret trong checkpoint hoặc log:** tạo thêm bản sao credential. Chỉ lưu reference/version ID và redaction output.

**Không có lock hoặc fencing:** hai worker có thể cùng xử lý một step và ghi đè kết quả. Dùng lease, version check và idempotency phù hợp.

**Hủy workflow nhưng không xử lý side effect:** trạng thái run có thể là Cancelled trong khi tài nguyên hoặc traffic vẫn thay đổi. Cần compensation/reconciliation có audit.

## 17. Checklist thiết kế lưu tiến độ thực thi

- [ ] Mỗi workflow run có ID duy nhất và workflow version cố định.
- [ ] Mỗi step có ID ổn định, dependency và điều kiện hoàn tất rõ ràng.
- [ ] Phân biệt Pending, Running, Waiting approval, Succeeded, Failed, Skipped và Outcome unknown.
- [ ] Attempt count, thời điểm và worker identity được lưu.
- [ ] Checkpoint được ghi tại ranh giới an toàn và có thể đọc lại.
- [ ] Output/evidence được lưu bền vững trước khi step được đánh dấu Succeeded.
- [ ] Retry policy phân loại transient/permanent error và có giới hạn.
- [ ] Step có side effect được thiết kế idempotent hoặc có reconciliation.
- [ ] Timeout sau lời gọi bên ngoài không bị coi mặc định là thất bại.
- [ ] Resume chỉ chạy step chưa hoàn tất sau khi xác minh state bên ngoài.
- [ ] Approval được lưu như trạng thái chờ và gắn với đúng release input.
- [ ] Skipped có rule và lý do riêng; không bị gộp vào Succeeded.
- [ ] Lock/lease/fencing ngăn nhiều worker cùng thực hiện tác động không an toàn.
- [ ] Compensation có step, state và evidence riêng.
- [ ] Log, checkpoint và audit không chứa secret value.
- [ ] Có cảnh báo cho run bị kẹt, outcome unknown và checkpoint không nhất quán.

## Kết luận

Lưu tiến độ thực thi đáng tin cậy đòi hỏi phải phân biệt rõ bước chưa bắt đầu, đang chạy, đã thất bại, đã bỏ qua và đã hoàn tất có bằng chứng. Checkpoint bền vững, step ID ổn định, workflow version, attempt history và output reference giúp workflow có thể resume sau lỗi. Với các hành động bên ngoài, cần idempotency và reconciliation để xử lý timeout không xác định; với thay đổi đã xảy ra, cần compensation có audit thay vì xóa dấu vết. Khi những nguyên tắc này được áp dụng, pipeline có thể tiếp tục từ trạng thái thực tế và tránh lặp lại những tác động đã hoàn tất.
