# Giảm công việc thủ công lặp lại nhưng vẫn giữ khả năng kiểm tra

Đội vận hành thường dành nhiều thời gian cho những việc lặp lại: kiểm tra backup, đối chiếu dashboard, tạo tài khoản theo yêu cầu, xoay vòng chứng thư, dọn tài nguyên hết hạn, tổng hợp báo cáo, chạy health check và cập nhật ticket. Tự động hóa có thể giảm thao tác và thời gian phản hồi, nhưng một job chạy sai có thể ảnh hưởng hàng trăm tài nguyên nhanh hơn con người. Nếu automation không có owner, quyền hạn rõ, log và bằng chứng, nhóm sẽ khó giải thích nó đã làm gì, vì sao làm và có thể phục hồi ra sao.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, routine operations cần được thực hiện nhất quán, có thể quan sát và có thể kiểm tra. Bài học này hướng dẫn cách nhận diện công việc thủ công lặp lại, chuẩn hóa quy trình trước khi tự động hóa, thiết kế automation có precondition, approval, least privilege, idempotency và guardrail, lưu audit/evidence, xử lý exception và duy trì đường vận hành thủ công an toàn. Mục tiêu là giảm toil mà vẫn giữ khả năng truy vết, kiểm soát và chứng minh kết quả trong vận hành production và Operational Readiness Review (ORR).

## 1. Phân biệt routine operation, toil và automation

Routine operation là công việc vận hành được thực hiện định kỳ hoặc theo trigger đã biết để duy trì trạng thái dịch vụ. Công việc có thể cần chuyên môn và phán đoán, chẳng hạn kiểm tra capacity, review alert, xác minh backup hoặc gia hạn certificate.

Toil là phần công việc thủ công, lặp lại, có thể tự động hóa và không tạo thêm giá trị tương xứng khi tiếp tục thực hiện theo cách hiện tại. Không phải mọi thao tác thủ công đều là toil. Điều tra một incident mới, đánh giá rủi ro thay đổi hoặc quyết định chấp nhận exception cần judgment của con người.

Automation là việc dùng script, workflow, scheduler, event handler hoặc platform capability để thực hiện một phần quy trình. Automation không đồng nghĩa với bỏ kiểm soát. Một automation tốt làm cho hành động nhất quán hơn và kết quả dễ kiểm tra hơn.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Routine operation | Công việc nào cần thực hiện để giữ service khỏe? | Kiểm tra backup hằng ngày. |
| Toil | Phần nào lặp lại, tốn công và có thể chuẩn hóa? | Mở từng dashboard rồi copy số liệu vào báo cáo. |
| Automation | Bước nào có thể giao cho hệ thống thực hiện? | Thu thập metric và tạo báo cáo có timestamp. |
| Control | Làm sao ngăn automation thao tác sai? | Chỉ đọc dữ liệu, kiểm tra scope và giới hạn truy vấn. |
| Evidence | Làm sao chứng minh kết quả? | Run ID, input reference, output, status và audit record. |

### 1.1. Giảm toil không phải là tự động hóa mọi thứ

Trước khi viết script, hãy hỏi liệu công việc có thể được loại bỏ, giảm tần suất, đơn giản hóa hoặc chuyển về hệ thống nguồn hay không. Tự động hóa một quy trình không cần thiết chỉ làm cho lãng phí chạy nhanh hơn.

Một thứ tự cân nhắc hữu ích:

1. **Eliminate:** loại bỏ bước không còn cần hoặc báo cáo không ai dùng.
2. **Simplify:** giảm số lần chuyển giao, form trùng lặp và thao tác không cần thiết.
3. **Standardize:** thống nhất input, precondition, output và tiêu chí thành công.
4. **Automate:** tự động hóa các bước ổn định, có thể kiểm tra và có ranh giới rõ.
5. **Review:** đo hiệu quả, lỗi và rủi ro; cập nhật khi hệ thống thay đổi.

### 1.2. Giữ lại quyết định cần judgment

Những quyết định như chấp nhận residual risk, xóa dữ liệu production, thay đổi security policy, failover, xử lý giao dịch không rõ trạng thái hoặc đóng incident có thể cần người có thẩm quyền. Automation có thể thu thập bằng chứng và đề xuất hành động, nhưng chỉ tự thực hiện khi policy đã xác định rõ phạm vi được ủy quyền.

## 2. Nhận diện và ưu tiên công việc có thể tự động hóa

Không nên bắt đầu từ danh sách script muốn viết. Hãy quan sát công việc thực tế và đo chi phí, tần suất, mức độ biến động và hậu quả nếu thao tác sai.

### 2.1. Thu thập inventory công việc

Với mỗi routine, ghi:

- Tên công việc và mục tiêu vận hành.
- Trigger: lịch, alert, ticket, event hoặc yêu cầu người dùng.
- Tần suất và số lần thực hiện.
- Thời gian trung bình và thời gian cao điểm.
- Người thực hiện, reviewer và owner.
- Hệ thống, môi trường và tài nguyên bị tác động.
- Input, output, nguồn dữ liệu và quyền cần dùng.
- Các bước quyết định thủ công và exception phổ biến.
- Lỗi thường gặp, rework và hậu quả.
- Evidence hiện đang lưu và nơi lưu.

### 2.2. Phân nhóm routine

| Nhóm | Ví dụ | Tiềm năng tự động hóa |
|---|---|---|
| Read-only checks | Health, capacity, certificate expiry, backup status. | Cao nếu nguồn dữ liệu ổn định và có ngưỡng rõ. |
| Reporting | Tổng hợp SLI/SLO, incident, capacity và maintenance. | Cao nếu định nghĩa metric và nguồn thống nhất. |
| Repetitive provisioning | Tạo namespace, project, role hoặc resource theo template. | Cao nếu có approval và policy guardrail. |
| Lifecycle tasks | Rotate certificate, cleanup artifact, expire temporary access. | Trung bình đến cao; cần kiểm soát thời điểm và dependency. |
| Remediation | Restart workload, scale service, clear queue. | Chỉ tự động khi trigger và tác động đã được giới hạn, thử nghiệm. |
| Destructive changes | Xóa dữ liệu, revoke identity, drop resource. | Rủi ro cao; thường cần approval hoặc xác nhận con người. |
| Judgment-heavy work | Incident diagnosis, risk acceptance, architecture decision. | Hỗ trợ bằng dữ liệu; không tự động quyết định tùy tiện. |

### 2.3. Chấm điểm ưu tiên

Có thể đánh giá theo các chiều sau:

| Yếu tố | Điểm cao khi |
|---|---|
| Frequency | Công việc diễn ra thường xuyên. |
| Effort | Tốn nhiều phút/giờ của người trực. |
| Error rate | Dễ sai do copy/paste, quên bước hoặc lệch quy trình. |
| Standardization | Input và quy trình tương đối ổn định. |
| Observability | Có thể đo precondition, kết quả và trạng thái. |
| Risk | Tác động nếu sai thấp và có thể giới hạn. |
| Reversibility | Có thể retry/rollback an toàn. |
| Business value | Giảm thời gian phản hồi hoặc tăng độ tin cậy rõ rệt. |

Ưu tiên routine có tần suất cao, quy trình ổn định, dễ kiểm tra và rủi ro có thể kiểm soát. Một công việc rất tốn thời gian nhưng có nhiều ngoại lệ và tác động phá hủy có thể cần chuẩn hóa hoặc chia nhỏ trước khi tự động hóa.

### 2.4. Ước tính giá trị

Một ước tính đơn giản về thời gian tiết kiệm mỗi tháng:

\[
SavedHours = \frac{RunsPerMonth \times (ManualMinutes - AutomatedMinutes)}{60}
\]

Ví dụ, một báo cáo chạy 40 lần mỗi tháng, trước đây mất 18 phút và sau automation cần 3 phút kiểm tra, tiết kiệm khoảng 10 giờ mỗi tháng. Cần trừ thời gian bảo trì automation, xử lý lỗi và review kết quả để có số liệu thực tế.

## 3. Chuẩn hóa quy trình trước khi tự động hóa

Automation chỉ có thể thực hiện đúng quy trình đã mô tả. Nếu mỗi operator làm một cách khác nhau, script sẽ mã hóa một trong những cách đó mà không giải quyết được nguyên nhân sai lệch.

### 3.1. Viết runbook hiện tại

Ghi từng bước, mục đích, input, output, owner và điều kiện dừng. Phân biệt:

- Bước bắt buộc với bước tùy theo tình huống.
- Kiểm tra read-only với thao tác thay đổi trạng thái.
- Điều kiện cần approval với thao tác được ủy quyền.
- Kết quả thành công với trạng thái chưa xác định.
- Lỗi có thể retry với lỗi cần dừng và escalation.

### 3.2. Định nghĩa input/output contract

Mỗi workflow cần input có kiểu và giới hạn rõ ràng. Tránh lấy trực tiếp một chuỗi tự do từ chat hoặc ticket rồi đưa vào lệnh shell.

Ví dụ input contract:

```yaml
request:
  service: catalog-api
  environment: staging
  operation: certificate_expiry_check
  target_scope:
    - ingress/catalog
  requested_by: platform-operator
  change_reference: CHG-2041
  dry_run: true
```

Workflow cần xác thực service, environment, operation, scope, requester và change reference. Với production, phải kiểm tra thêm approval và quyền tương ứng.

Output nên bao gồm:

- Run ID và correlation ID.
- Input đã chuẩn hóa hoặc reference đến input.
- Start/end timestamp và timezone.
- Version của workflow/script.
- Step đã chạy và kết quả từng step.
- Resource/record bị tác động.
- Warnings, errors và exception.
- Evidence link hoặc artifact reference.
- Final status: succeeded, partially_succeeded, failed, skipped hoặc requires_review.

### 3.3. Xác định precondition và postcondition

Precondition mô tả điều phải đúng trước khi chạy. Postcondition mô tả trạng thái cần đúng sau khi chạy.

Ví dụ routine kiểm tra backup:

- Precondition: đúng environment, quyền đọc backup catalog có hiệu lực, thời gian dữ liệu và retention policy được xác định.
- Action: lấy trạng thái job, backup ID, timestamp và restore test record.
- Postcondition: mỗi database thuộc scope có trạng thái được phân loại; backup thiếu hoặc quá hạn được báo rõ.

Không kết luận “backup tốt” chỉ từ job status thành công. Nếu mục tiêu là chứng minh khả năng phục hồi, cần bằng chứng restore/integrity theo policy.

### 3.4. Xử lý exception trước khi viết code

Liệt kê trường hợp thiếu dữ liệu, tài nguyên đã bị xóa, API timeout, permission denied, trạng thái không xác định và kết quả một phần. Mỗi exception cần quyết định retry, skip, pause, manual review hoặc escalation. Không để script tự chọn một hành động phá hủy khi gặp trạng thái lạ.

## 4. Thiết kế automation có khả năng kiểm tra

Một automation vận hành cần có ranh giới rõ từ trigger đến evidence. Nên thiết kế theo các lớp: trigger, validation, authorization, execution, verification và record.

```mermaid
flowchart TD
    A[Schedule / Event / Request] --> B[Normalize input]
    B --> C[Validate scope and preconditions]
    C --> D{Authorized and approved?}
    D -->|No| E[Stop and request review]
    D -->|Yes| F[Execute bounded action]
    F --> G[Verify postconditions]
    G --> H{Expected state?}
    H -->|Yes| I[Store evidence and report]
    H -->|No| J[Stop, record partial state, escalate]
```

### 4.1. Trigger

Trigger có thể là:

- Schedule: cron, calendar hoặc workflow scheduler.
- Event: alert, message, webhook hoặc resource state change.
- Request: ticket, self-service portal hoặc approved API call.
- Threshold: capacity, expiry, queue age hoặc SLO condition.

Trigger cần chống chạy trùng và có policy khi event đến muộn, thiếu hoặc lặp. Một job định kỳ nên có owner, timezone, lịch chạy, concurrency policy và cách xử lý lần chạy trước chưa hoàn tất.

### 4.2. Validation

Trước khi thực hiện, kiểm tra:

- Input đầy đủ, đúng kiểu và nằm trong allowlist.
- Environment và resource scope đúng.
- Resource tồn tại và trạng thái phù hợp.
- Không có change freeze hoặc maintenance conflict.
- Dependency cần thiết đang khỏe.
- Run ID/request ID chưa được xử lý thành công trước đó.
- Backup/recovery prerequisite đáp ứng nếu thao tác có rủi ro.
- Approval còn hiệu lực và áp dụng đúng scope.

### 4.3. Authorization

Automation nên chạy bằng workload identity riêng, có quyền tối thiểu theo operation. Không nhúng credential cố định trong source code, script hoặc log. Secret được lấy qua secret manager theo cơ chế được duyệt và có audit.

### 4.4. Execution

Thực hiện theo bước nhỏ, có giới hạn số lượng tài nguyên, thời gian và concurrency. Với thay đổi nhiều đối tượng, ưu tiên batch nhỏ/canary và dừng khi postcondition không đạt.

### 4.5. Verification

Kiểm tra trạng thái thực tế từ nguồn độc lập phù hợp, không chỉ tin exit code của script. Ví dụ sau khi rotate certificate, xác minh endpoint đang trình bày certificate mới và client handshake thành công.

### 4.6. Evidence and reporting

Ghi kết quả vào hệ thống có thể truy cập và retention phù hợp. Report cần phân biệt success, partial success, skipped và failed. Không gộp mọi trạng thái thành một màu xanh.

## 5. Các nguyên tắc an toàn cốt lõi

### 5.1. Least privilege và workload identity

- Mỗi automation có identity riêng, không dùng tài khoản cá nhân.
- Chỉ cấp quyền trên resource/scope cần thiết.
- Tách quyền read, write, approve và delete.
- Dùng credential ngắn hạn hoặc managed identity khi có thể.
- Audit việc cấp quyền, sử dụng quyền và thu hồi quyền.
- Không để quyền tạm thời tồn tại sau khi workflow kết thúc.

### 5.2. Separation of duties

Người tạo automation, người phê duyệt và người review kết quả có thể là các vai trò khác nhau. Với thao tác rủi ro cao, không để cùng một identity tự tạo yêu cầu, tự phê duyệt và tự xóa bằng chứng.

### 5.3. Scope restriction

Không cho phép workflow nhận wildcard rộng tùy ý. Dùng allowlist service/environment/resource label. Production destructive operation cần scope cụ thể, giới hạn count và approval riêng.

### 5.4. Dry-run và preview

Dry-run phải cho biết chính xác những gì sẽ thay đổi, không chỉ in câu “would execute”. Preview nên có resource identifier, operation, before/after summary và lý do chọn resource.

Dry-run không thay thế test trong môi trường phù hợp. Một số API có thể tạo side effect ngay cả khi được gọi với tham số preview; phải xác minh semantics của công cụ.

### 5.5. Rate limit, batch size và circuit breaker

Đặt giới hạn:

- Số resource xử lý mỗi batch.
- Số operation đồng thời.
- Request rate tới API/provider.
- Tổng thời gian workflow.
- Retry count và retry budget.
- Số lần lỗi liên tiếp trước khi pause.

Nếu provider trả 429/5xx hoặc dependency đang degraded, giảm tốc độ hoặc dừng theo policy. Không tăng retry vô hạn.

### 5.6. Stop switch và kill path

Operator cần có cách dừng workflow đang chạy mà không gây trạng thái tệ hơn. Thiết kế cần hỗ trợ pause, cancel an toàn, disable trigger và ngăn lần chạy tiếp theo. Với thao tác đang ở giữa transaction/batch, cần xác định cách biết bước nào đã commit.

### 5.7. Không ghi secret vào log

Log chỉ ghi metadata cần thiết: secret reference, version, identity, result code và correlation ID. Mask token, password, private key, personal data và payload nhạy cảm. Kiểm tra cả exception stack trace và debug output.

## 6. Idempotency, retry và concurrency

Routine automation thường được chạy lại khi timeout, scheduler retry hoặc operator bấm lại. Nếu workflow không idempotent, retry có thể tạo tài nguyên trùng, gửi notification nhiều lần hoặc thực hiện giao dịch hai lần.

### 6.1. Idempotency

Một operation idempotent có thể được gọi nhiều lần với cùng input mà trạng thái cuối không bị nhân đôi ngoài ý muốn.

Các cách thường dùng:

- Stable request ID hoặc idempotency key.
- Upsert thay vì create vô điều kiện.
- Kiểm tra desired state trước khi thay đổi.
- Lưu execution record theo operation/resource.
- Dùng conditional update/version check.
- Đánh dấu completed chỉ sau khi postcondition được xác minh.

Không giả định API của vendor hỗ trợ idempotency nếu tài liệu không xác nhận. Nếu operation không thể làm idempotent, cần kiểm tra trạng thái trước retry hoặc yêu cầu manual review.

### 6.2. Retry có kiểm soát

Retry phù hợp với lỗi tạm thời như timeout hoặc throttling, nhưng không phù hợp với mọi lỗi. Phân loại:

- Transient: có thể retry với exponential backoff và jitter.
- Permanent: input sai, permission denied hoặc resource không tồn tại; dừng và báo lỗi.
- Ambiguous: timeout sau khi gửi mutation, không biết server đã commit chưa; query trạng thái trước khi retry.
- Security/policy: không retry để vượt qua policy hoặc quyền bị từ chối.

### 6.3. Concurrency và locking

Hai lần chạy đồng thời có thể sửa cùng resource. Dùng scheduler concurrency policy, distributed lock, lease hoặc optimistic concurrency phù hợp. Lock cần TTL/lease renewal và cách xử lý khi worker chết. Tránh lock vĩnh viễn hoặc chỉ dựa trên file lock cục bộ khi có nhiều runner.

### 6.4. Exactly-once không phải giả định mặc định

Trong hệ thống phân tán, event có thể được giao nhiều lần hoặc kết quả response bị mất sau khi server commit. Thiết kế thực tế thường dựa trên at-least-once delivery cùng idempotent processing, deduplication và reconciliation. Nếu cần exactly-once semantics, phải xác định chính xác phạm vi đảm bảo của storage/broker/transaction boundary.

## 7. Lưu audit trail và evidence

Khả năng kiểm tra phụ thuộc vào việc có thể trả lời ai đã chạy gì, trên scope nào, theo phiên bản workflow nào, dựa trên approval nào và kết quả thực tế ra sao.

### 7.1. Trường audit tối thiểu

| Trường | Mục đích |
|---|---|
| Run ID | Định danh duy nhất một lần chạy. |
| Workflow/script version | Biết logic nào đã thực thi. |
| Trigger/source | Schedule, event, ticket hoặc requester. |
| Actor/workload identity | Ai hoặc identity nào thực hiện. |
| Approver | Ai phê duyệt nếu operation yêu cầu. |
| Scope | Environment, service, resource và tenant bị tác động. |
| Input reference | Request/parameters đã chuẩn hóa hoặc reference an toàn. |
| Start/end time | Timeline và timezone. |
| Step results | Kết quả từng bước, retry, skip và exception. |
| Before/after state | Trạng thái trước/sau ở mức cần thiết. |
| Evidence links | Log, report, metric, change và ticket reference. |
| Final status | Success, partial, failed, cancelled hoặc requires review. |

### 7.2. Log, metric và trace

- Log ghi event và quyết định theo structured fields.
- Metric đo số lần chạy, duration, failure, retry, skipped và backlog.
- Trace/correlation ID liên kết workflow với API/provider hoặc service downstream.
- Audit record giữ actor, approval và resource change theo retention policy.

Không dùng log ứng dụng thay cho audit trail nếu log có thể bị sửa bởi chính identity đang thực hiện thao tác. Với hành động nhạy cảm, lưu audit ở hệ thống có quyền tách biệt và retention được kiểm soát.

### 7.3. Evidence cần đủ nhưng không thừa dữ liệu

Evidence nên chứng minh kết quả mà không sao chép toàn bộ dữ liệu nhạy cảm. Dùng resource ID, checksum, count, timestamp, status và reference thay vì payload đầy đủ nếu không cần.

### 7.4. Retention và truy cập

Đặt retention theo audit, security, compliance và operational policy. Phân quyền ai có thể xem, export hoặc xóa evidence. Kiểm tra backup và khả năng truy xuất khi cần điều tra incident.

## 8. Phân loại kết quả và xử lý lỗi

Một workflow có thể thành công một phần. Report cần biểu diễn chính xác thay vì đánh dấu xanh khi một số resource chưa được xử lý.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Succeeded | Tất cả bước và postcondition đạt. | Lưu evidence và đóng run. |
| Partially succeeded | Một số đối tượng đạt, một số bị skip/fail. | Ghi từng đối tượng, owner và follow-up. |
| Skipped | Không thực hiện vì precondition/eligibility không đạt. | Ghi lý do; không tính là thành công. |
| Failed | Operation thất bại hoặc postcondition không đạt. | Dừng, phân loại lỗi và escalation. |
| Requires review | Trạng thái không rõ hoặc cần judgment. | Không retry mutation; chuyển người có thẩm quyền. |
| Cancelled | Bị dừng bởi operator/policy. | Ghi checkpoint và trạng thái resource đã xử lý. |

### 8.1. Fail closed khi không xác định được trạng thái

Nếu automation không biết resource đã thay đổi hay chưa, không nên tiếp tục bước tiếp theo dựa trên giả định. Query trạng thái thực tế, kiểm tra audit hoặc chuyển manual review. Với data mutation, payment, identity và deletion, ambiguous state cần xử lý đặc biệt thận trọng.

### 8.2. Retry, rollback hay compensation

- Retry khi lỗi transient và operation có thể lặp an toàn.
- Rollback khi có target đã xác định và thao tác đảo ngược được.
- Compensation khi side effect đã xảy ra và cần giao dịch bù.
- Manual review khi trạng thái không rõ hoặc cần quyết định nghiệp vụ.
- Stop/escalate khi scope, permission hoặc guardrail bị vi phạm.

Không tự động rollback một workflow chỉ vì một bước cuối thất bại nếu rollback có thể làm hỏng các bước đã commit trước đó. Dùng checkpoint và recovery plan theo từng loại operation.

## 9. Thiết kế đường vận hành thủ công và exception

Automation có thể bị lỗi do scheduler, credential, API, network hoặc logic. Service vẫn cần một phương án vận hành có kiểm soát khi workflow không khả dụng.

### 9.1. Manual fallback

Runbook thủ công cần nêu:

- Khi nào được phép chuyển sang manual mode.
- Ai phê duyệt và ai thực hiện.
- Bước read-only để xác định trạng thái hiện tại.
- Input, scope, precondition và lệnh/công cụ được duyệt.
- Dual control cho thao tác critical.
- Cách ghi nhận request/run ID để tránh trùng.
- Cách xác minh kết quả và lưu evidence.
- Cách đồng bộ lại state khi automation hoạt động trở lại.

Không dùng tài khoản dùng chung hoặc bỏ audit chỉ vì automation đang lỗi.

### 9.2. Exception management

Exception cần có:

- Lý do không thể chạy workflow chuẩn.
- Resource/service/environment bị ảnh hưởng.
- Risk và compensating control.
- Approver và owner.
- Start time, expiry và review date.
- Manual procedure hoặc alternative workflow.
- Điều kiện đóng exception và evidence.

Exception không nên tự động kéo dài. Khi hết hạn, workflow cần cảnh báo hoặc từ chối tiếp tục tùy policy.

### 9.3. Reconciliation sau manual fallback

Khi automation trở lại, đối chiếu những hành động thủ công đã thực hiện để tránh job tự động lặp lại. Dùng stable reference, execution ledger hoặc state marker. Ghi rõ thao tác nào đã hoàn tất, thao tác nào đang pending và thao tác nào cần compensation.

## 10. Ví dụ routine có thể tự động hóa

### 10.1. Kiểm tra certificate expiry

Mục tiêu: phát hiện certificate sắp hết hạn và tạo work item có owner.

Luồng đề xuất:

1. Schedule thu thập certificate metadata từ inventory/endpoint allowlist.
2. Kiểm tra hostname, issuer, notBefore/notAfter và chain status.
3. Phân loại theo số ngày còn lại và criticality.
4. Bỏ qua endpoint không thuộc scope, ghi lý do.
5. Tạo hoặc cập nhật ticket idempotently theo certificate/resource key.
6. Lưu timestamp, certificate fingerprint, expiry và evidence link.
7. Alert owner khi vượt threshold hoặc collector không lấy được dữ liệu.

Không tự rotate certificate nếu chưa xác minh private key, trust chain, client compatibility và rollback/overlap plan.

### 10.2. Kiểm tra backup và restore evidence

Mục tiêu: phát hiện backup thiếu hoặc không có restore proof phù hợp.

Các bước:

- Đọc inventory database và backup policy.
- Thu thập backup ID, timestamp, type, retention và job result.
- Xác minh phạm vi asset đã được bao phủ.
- Đối chiếu restore rehearsal gần nhất và integrity result.
- Phân loại missing, stale, failed hoặc restore-unverified.
- Tạo finding có owner và due date.

Workflow read-only không được tuyên bố restore thành công nếu chưa có restore test evidence.

### 10.3. Provisioning theo template

Mục tiêu: tạo namespace/project/resource theo yêu cầu đã duyệt.

Kiểm soát:

- Request có service owner, cost center, environment và expiry.
- Policy check xác minh quota, naming, network và security baseline.
- Approval đúng role và scope.
- Workflow tạo resource với idempotency key.
- Postcondition kiểm tra label, RBAC, quota, network policy và audit.
- Evidence lưu resource ID, manifest/version và approver.
- Cleanup tự động chỉ chạy khi resource hết hạn và không có hold/exception.

### 10.4. Báo cáo vận hành định kỳ

Mục tiêu: tổng hợp SLI/SLO, incident, capacity, backup và overdue action.

Không chỉ copy số liệu. Report cần ghi:

- Khoảng thời gian, timezone và nguồn dữ liệu.
- Định nghĩa metric và query/version.
- Missing data và sampling limitation.
- Số liệu thực tế so với target.
- Link tới dashboard và incident/action record.
- Người review và thời điểm phát hành.

Nếu metric pipeline thiếu dữ liệu, report phải hiển thị “incomplete” thay vì tự điền zero.

### 10.5. Cleanup tài nguyên hết hạn

Đây là thao tác có rủi ro cao hơn read-only check. Trước khi xóa:

- Xác minh owner, expiry, environment và resource identity.
- Kiểm tra hold, legal retention, backup và dependency.
- Tạo preview danh sách resource và tác động.
- Yêu cầu approval theo policy.
- Giới hạn batch và có stop switch.
- Thực hiện soft-delete/quarantine nếu nền tảng hỗ trợ.
- Verify resource không còn được sử dụng và lưu audit.

Không tự động xóa chỉ dựa vào tag hoặc timestamp nếu metadata có thể thiếu hoặc stale.

## 11. Vòng đời phát triển và đưa automation vào vận hành

Automation là một phần của production software. Nó cần được review, version, test, deploy, monitor và retire như các thành phần khác.

### 11.1. Discovery và design

- Quan sát quy trình hiện tại và xác định toil.
- Định nghĩa outcome và metric trước/sau.
- Phân loại rủi ro và khả năng đảo ngược.
- Chọn phần có thể tự động hóa và phần cần approval.
- Xác định owner, operator, reviewer và support.
- Thiết kế input/output, pre/postcondition và exception.

### 11.2. Build và review

- Lưu source trong repository có version control.
- Review code/config bởi người khác.
- Scan dependency và secret.
- Dùng test cho happy path, boundary, permission và failure mode.
- Có dry-run/preview khi phù hợp.
- Ghi version và release notes.
- Không hard-code environment-specific secret hoặc resource ID.

### 11.3. Test và staged rollout

1. Unit/logic test với input hợp lệ và không hợp lệ.
2. Integration test với sandbox hoặc test tenant.
3. Dry-run trên inventory read-only.
4. Chạy canary trên một scope nhỏ đã duyệt.
5. So sánh output với manual baseline.
6. Mở rộng theo wave sau khi postcondition đạt.
7. Theo dõi lỗi, duration, resource impact và evidence quality.

### 11.4. Production readiness

Trước khi bật schedule hoặc event trigger production, xác nhận:

- Owner và backup owner.
- Permission/workload identity và secret rotation.
- Schedule, timezone, concurrency và timeout.
- Approval/exception path.
- Rate limit, batch size và stop switch.
- Monitoring, alert routing và runbook.
- Evidence store và retention.
- Manual fallback và recovery.
- Version, deployment/rollback và dependency support.

### 11.5. Change, update và retirement

Mỗi thay đổi logic hoặc permission có thể làm thay đổi blast radius. Dùng change control phù hợp, cập nhật test/evidence và thông báo owner. Khi automation không còn cần, disable trigger trước, xác minh không còn run đang hoạt động, thu hồi quyền/secret và lưu archive theo retention.

## 12. Vận hành scheduler và workflow engine

Job định kỳ có thể bị chạy trùng, chạy trễ hoặc bỏ qua khi scheduler gặp sự cố. Cần theo dõi chính scheduler và lịch chạy, không chỉ kết quả job.

### 12.1. Schedule semantics

Ghi rõ:

- Timezone và quy tắc daylight saving nếu có.
- Expected start window và maximum delay.
- Timeout và maximum runtime.
- Missed-run policy: skip, catch-up hoặc manual review.
- Concurrency policy: forbid, replace hoặc allow bounded parallelism.
- Retry policy và backoff.
- Holiday/maintenance calendar.

### 12.2. Catch-up không được gây burst

Nếu scheduler ngừng một ngày và tự chạy bù tất cả lần bị lỡ, workflow có thể tạo tải đột biến. Cần xác định job nào có thể gộp, job nào phải chạy theo thứ tự, job nào hết hạn và job nào cần approval.

### 12.3. Workflow dependency

Với workflow nhiều bước, xác định dependency và checkpoint. Nếu bước 4 thất bại sau khi bước 1-3 đã commit, cần biết resume từ đâu, có thể lặp bước nào và phải reconcile dữ liệu nào. Không chạy lại toàn workflow nếu có side effect không idempotent.

### 12.4. Monitoring scheduler

Theo dõi:

- Last successful run và next scheduled run.
- Job start delay, duration và timeout.
- Missed/duplicate run.
- Retry count và failure streak.
- Queue depth và worker availability.
- Credential expiry và permission error.
- Workflow version và deployment status.

## 13. Đo lường hiệu quả và chất lượng automation

Mục tiêu không chỉ là giảm số phút thao tác. Automation phải giảm toil mà không làm tăng incident, lỗi âm thầm hoặc chi phí bảo trì.

### 13.1. Chỉ số vận hành

| Metric | Ý nghĩa |
|---|---|
| Manual effort hours | Thời gian con người dành cho routine trước/sau. |
| Automation coverage | Tỷ lệ eligible runs được xử lý tự động. |
| Success rate | Tỷ lệ workflow hoàn tất và postcondition đạt. |
| Partial/failure rate | Tỷ lệ run một phần hoặc thất bại. |
| Retry/duplicate rate | Tần suất retry và operation trùng. |
| Mean time to complete | Thời gian từ trigger đến kết quả xác minh. |
| Exception rate | Tỷ lệ phải chuyển manual review hoặc exception. |
| Evidence completeness | Tỷ lệ run có đủ audit/evidence bắt buộc. |
| Change failure/incident rate | Sự cố phát sinh do automation hoặc thay đổi. |
| Maintenance cost | Thời gian cập nhật, support và sửa automation. |

### 13.2. Đo chất lượng thay vì số lượng script

Không dùng số lượng script hoặc số dòng code làm thước đo thành công. Một workflow có thể tiết kiệm nhiều giờ nhưng tạo lỗi khó phát hiện. Theo dõi cả lợi ích, failure, risk và effort duy trì.

### 13.3. Review định kỳ

Đánh giá:

- Automation còn được dùng và còn owner không?
- Logic còn đúng với architecture, API và policy không?
- Permission có thể thu hẹp thêm không?
- Có step nào không cần thiết hoặc không tạo evidence?
- Failure/exception có xu hướng tăng không?
- Có thể chuyển sang managed capability an toàn hơn không?
- Có cần retire hoặc viết lại workflow không?

## 14. Governance và ownership

Automation cần ownership xuyên suốt vòng đời. Một script không có owner có thể tiếp tục chạy sau khi người viết rời nhóm hoặc service đã thay đổi.

| Vai trò | Trách nhiệm |
|---|---|
| Automation owner | Chịu trách nhiệm logic, version, backlog và lifecycle. |
| Service owner | Chấp nhận tác động tới service và xác định readiness criteria. |
| Operator/on-call | Theo dõi run, xử lý exception và kích hoạt manual fallback. |
| Approver | Phê duyệt operation theo risk/authority matrix. |
| Security/IAM owner | Review identity, privilege, secret và audit. |
| Platform owner | Duy trì scheduler, runner, workflow engine và execution environment. |
| Evidence reviewer | Kiểm tra kết quả và completeness theo policy. |

### 14.1. Automation catalog

Catalog nên ghi:

- ID, tên và mô tả workflow.
- Business/service owner và technical owner.
- Source repository và version.
- Trigger/schedule và environment.
- Permission/identity và secret reference.
- Operation risk, scope và approval requirement.
- Runbook, dashboard, alert và evidence location.
- Manual fallback và recovery plan.
- Last review, expiry và retirement status.

### 14.2. Review access và secret

Định kỳ kiểm tra identity không còn dùng, quyền thừa, secret sắp hết hạn, owner đã rời nhóm và workflow không còn được duy trì. Khi retire, disable trigger trước khi thu hồi quyền để tránh job chạy dở trong trạng thái không xác định.

## 15. Ví dụ workflow có kiểm soát: certificate expiry report

Ví dụ dưới đây minh họa một routine read-only, tạo report và ticket khi certificate sắp hết hạn. Ngưỡng chỉ là ví dụ, cần điều chỉnh theo policy.

```yaml
automation:
  id: certificate-expiry-monitor
  version: "2.3.0"
  owner: platform-operations
  trigger:
    type: schedule
    expression: "0 7 * * 1-5"
    timezone: "Asia/Ho_Chi_Minh"
    concurrency: forbid
  identity:
    type: workload_identity
    permissions:
      - certificate_inventory.read
      - ticket.create_or_update
  input:
    environment_allowlist: [production, staging]
    resource_scope: approved_certificate_inventory
  controls:
    dry_run_supported: true
    max_resources: 500
    timeout_minutes: 10
    retry_transient_only: true
    never_log_private_key: true
  rules:
    warning_days: 30
    critical_days: 7
  execution:
    validate_inventory: true
    collect_certificate_metadata: true
    calculate_expiry: true
    upsert_ticket_by_resource_fingerprint: true
  verification:
    ticket_has_owner: true
    evidence_has_fingerprint_and_timestamp: true
  output:
    status: succeeded_or_partial
    evidence_store: operations-evidence/certificate-expiry
```

Workflow này không tự rotate certificate. Nó chỉ thu thập metadata, phân loại và tạo work item. Việc rotate cần một quy trình khác có kiểm tra chain, private key handling, client compatibility, approval và post-change verification.

## 16. Ví dụ routine xử lý resource hết hạn

Một cleanup automation có thể giảm chi phí, nhưng việc xóa tài nguyên có thể gây mất dữ liệu hoặc gián đoạn dependency.

### 16.1. Luồng an toàn

1. Thu thập resource có expiry metadata từ inventory có thẩm quyền.
2. Loại resource production critical hoặc resource có legal/retention hold.
3. Xác minh owner và expiry đã qua grace period.
4. Kiểm tra resource không có dependency/traffic/active lease.
5. Tạo preview và báo cáo before state.
6. Yêu cầu approval cho scope đã xác định.
7. Quarantine/disable trước nếu nền tảng hỗ trợ.
8. Quan sát trong thời gian chờ theo policy.
9. Xóa theo batch nhỏ khi precondition còn đúng.
10. Verify resource state và lưu audit/evidence.

### 16.2. Điều kiện dừng

- Owner không xác định hoặc metadata mâu thuẫn.
- Resource đang được sử dụng hoặc có traffic.
- Có retention/legal/security hold.
- Preview khác với approved scope.
- Approval hết hạn hoặc không khớp environment.
- API trả trạng thái không rõ sau mutation.
- Batch failure vượt ngưỡng.

Khi một điều kiện dừng xảy ra, workflow chuyển `requires_review`, giữ nguyên evidence và không tiếp tục xóa các resource tiếp theo nếu chúng nằm trong cùng một scope rủi ro.

## 17. Incident response cho automation lỗi

Automation có thể trở thành nguồn incident nếu chạy lặp, dùng sai scope, làm lộ secret hoặc tạo tải quá mức.

### 17.1. Phản ứng ban đầu

- Pause scheduler/event trigger để ngăn run mới.
- Xác định run ID, workflow version, identity và resource scope.
- Xác minh trạng thái từng operation đã commit hay chưa.
- Bảo toàn audit/log/evidence.
- Đánh giá impact tới service, data, security và downstream.
- Gọi service/security/data owner theo loại tác động.
- Chỉ chạy rollback/compensation sau khi có recovery plan và approval phù hợp.

### 17.2. Không xóa evidence để dọn lỗi

Giữ log, run record và before/after state theo incident policy. Nếu automation làm lộ secret, rotate/revoke theo quy trình và tránh copy giá trị secret vào incident channel.

### 17.3. Khôi phục automation

Trước khi bật lại:

- Xác định nguyên nhân và sửa workflow/version/config.
- Kiểm tra scope và permission.
- Reconcile operation đã chạy một phần.
- Test idempotency và retry.
- Chạy dry-run và canary.
- Xác nhận monitoring, alert và stop switch.
- Có approval của owner theo policy.

## 18. Bằng chứng cần có cho ORR

| Nhóm | Bằng chứng | Reviewer cần xác minh |
|---|---|---|
| Toil inventory | Danh sách routine, tần suất, effort và error/rework. | Automation giải quyết nhu cầu thực tế. |
| Process/runbook | Quy trình chuẩn, input/output và exception. | Workflow phản ánh quy trình được duyệt. |
| Ownership | Owner, operator, approver, reviewer và backup. | Có trách nhiệm xuyên suốt vòng đời. |
| Source/version | Repository, review, version và release record. | Logic có thể truy vết và kiểm soát thay đổi. |
| Identity/access | Workload identity, permission, secret reference và audit. | Quyền tối thiểu và không hard-code credential. |
| Guardrails | Scope allowlist, batch/rate/time limit, dry-run và stop switch. | Blast radius được giới hạn. |
| Reliability | Idempotency, retry, concurrency và checkpoint. | Rerun không tạo side effect ngoài ý muốn. |
| Verification | Pre/postcondition và test result. | Kết quả được xác minh độc lập. |
| Audit/evidence | Run ID, actor, approval, timestamps và output reference. | Có thể tái dựng hành động. |
| Monitoring | Success/failure, duration, retry, exception và alert. | Lỗi automation được phát hiện. |
| Manual fallback | Runbook, approval, evidence và reconciliation. | Vận hành tiếp được khi automation lỗi. |
| Metrics | Effort saved, coverage, failure, exception và maintenance cost. | Lợi ích được đo cùng rủi ro. |
| Lifecycle | Review date, access review và retirement plan. | Automation không bị bỏ quên. |

Evidence cần ghi workflow version, environment, scope, timestamp/timezone, actor, approver, reviewer và giới hạn. Không đưa secret hoặc payload nhạy cảm vào evidence. Nếu automation chỉ hỗ trợ một phần quy trình, nêu rõ bước vẫn cần con người.

## 19. Điều kiện nghiệm thu cho routine automation

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| AUTO-TOIL-01 | Routine được mô tả và có baseline effort/error. | Toil inventory và process map. |
| AUTO-STD-02 | Quy trình, input/output và exception được chuẩn hóa. | Runbook/workflow contract. |
| AUTO-OWN-03 | Owner, operator, approver và reviewer được chỉ định. | Ownership/RACI record. |
| AUTO-IAM-04 | Workload identity và least privilege được xác minh. | IAM review và access test. |
| AUTO-SCOPE-05 | Scope allowlist và guardrail giới hạn blast radius. | Configuration và negative test. |
| AUTO-DRY-06 | Dry-run/preview thể hiện thay đổi dự kiến khi phù hợp. | Preview output và review. |
| AUTO-IDEM-07 | Retry/rerun không tạo side effect trùng. | Idempotency/concurrency test. |
| AUTO-STOP-08 | Có timeout, rate/batch limit và stop mechanism. | Failure/stop exercise. |
| AUTO-VERIFY-09 | Precondition/postcondition được kiểm tra. | Test result và verification record. |
| AUTO-AUDIT-10 | Run ID, actor, approval, scope và result được lưu. | Audit sample và evidence link. |
| AUTO-OBS-11 | Success, failure, retry và exception có monitoring/alert. | Dashboard và alert test. |
| AUTO-MANUAL-12 | Manual fallback và reconciliation được mô tả. | Runbook và rehearsal. |
| AUTO-METRIC-13 | Lợi ích, failure và maintenance cost được review. | Automation KPI/report. |
| AUTO-LIFE-14 | Version, access review và retirement owner được duy trì. | Catalog và periodic review. |

Automation chỉ sẵn sàng cho production khi quy trình chuẩn, quyền, scope, guardrail, verification và evidence đều được xác minh. Với thao tác phá hủy hoặc có tác động nghiệp vụ lớn, cần approval và recovery path phù hợp; nếu trạng thái không rõ, workflow phải dừng để review.

## 20. Những lỗi thường gặp

**Tự động hóa quy trình chưa chuẩn hóa.** Script mã hóa các bước tùy tiện và khó xử lý exception. Chuẩn hóa input, decision và postcondition trước.

**Dùng tài khoản cá nhân hoặc quyền admin rộng.** Khó audit và blast radius lớn. Dùng workload identity riêng và least privilege.

**Không có dry-run hoặc preview.** Operator không biết resource nào sẽ bị tác động. Hiển thị scope và before/after trước approval.

**Retry mutation sau timeout một cách mù quáng.** Server có thể đã commit. Query trạng thái và dùng idempotency key.

**Đánh dấu thành công chỉ từ exit code.** API có thể trả success nhưng resource chưa hội tụ. Kiểm tra postcondition từ nguồn phù hợp.

**Không giới hạn batch/concurrency.** Một lỗi logic có thể tác động toàn bộ inventory. Dùng canary, quota và stop switch.

**Log quá nhiều dữ liệu.** Secret hoặc personal data có thể bị lộ. Mask payload và lưu reference tối thiểu.

**Không lưu workflow version và actor.** Không thể tái dựng lần chạy. Ghi run ID, identity, version và approval.

**Gộp partial success thành success.** Resource bị skip hoặc fail bị bỏ sót. Phân loại status từng đối tượng.

**Không có manual fallback.** Scheduler/API hỏng làm routine bị dừng hoàn toàn. Duy trì runbook và reconciliation.

**Không có owner hoặc review date.** Script tiếp tục chạy sau khi service thay đổi. Đưa automation vào catalog và lifecycle review.

**Chỉ đo số giờ tiết kiệm.** Lợi ích có thể bị bù bởi incident và maintenance cost. Đo cả reliability, risk và effort duy trì.

## 21. Checklist trước khi đưa automation vào production

- [ ] Routine có mục tiêu rõ và được xác nhận là công việc cần duy trì.
- [ ] Baseline frequency, manual effort, error và rework đã được ghi.
- [ ] Quy trình hiện tại đã được chuẩn hóa và review.
- [ ] Input/output contract và resource scope được xác định.
- [ ] Precondition, postcondition và exception path được mô tả.
- [ ] Owner, operator, approver, reviewer và backup đã được chỉ định.
- [ ] Source code/config có version control và peer review.
- [ ] Workload identity có least privilege; secret không hard-code.
- [ ] Scope allowlist, environment guard và approval được kiểm tra.
- [ ] Dry-run/preview có thể cho biết tác động dự kiến khi phù hợp.
- [ ] Idempotency, retry, concurrency và ambiguous state đã được kiểm thử.
- [ ] Batch size, rate limit, timeout và stop switch đã được cấu hình.
- [ ] Postcondition được xác minh từ nguồn dữ liệu phù hợp.
- [ ] Run ID, actor, version, approval, timestamps và evidence được lưu.
- [ ] Log không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Dashboard/alert phát hiện missed run, failure, retry và partial success.
- [ ] Manual fallback và reconciliation được diễn tập.
- [ ] Canary/staged rollout và recovery plan đã được phê duyệt.
- [ ] KPI đo effort saved cùng failure, exception và maintenance cost.
- [ ] Automation catalog có owner, review date và retirement plan.

Giảm công việc thủ công lặp lại nhưng vẫn giữ khả năng kiểm tra đòi hỏi chuẩn hóa trước, tự động hóa có ranh giới và xác minh sau mỗi lần chạy. Mỗi workflow cần identity và quyền phù hợp, scope được giới hạn, retry an toàn, stop path rõ, audit trail có thể truy vết và manual fallback khi hệ thống tự động không hoạt động. Khi lợi ích và rủi ro được đo cùng nhau, automation giúp routine operations nhất quán hơn mà vẫn bảo vệ khả năng kiểm soát production và cung cấp bằng chứng cho ORR.
