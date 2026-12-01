# Chuyển thao tác lặp lại sang tự động hóa có kiểm soát

Một thao tác vận hành được thực hiện thủ công nhiều lần thường là ứng viên tự động hóa: kiểm tra health, đối chiếu trạng thái replica, tạo báo cáo, drain worker, mở rộng consumer hoặc xử lý một nhóm cảnh báo quen thuộc. Tuy nhiên, chuyển một chuỗi lệnh thành script chưa đủ để tạo ra một quy trình tự động an toàn. Script có thể chạy nhầm môi trường, lặp side effect sau timeout, dùng quyền quá rộng, tiếp tục khi dữ liệu không còn hợp lệ hoặc làm sự cố lan rộng nhanh hơn con người.

**Tự động hóa có kiểm soát** là việc chuyển thao tác lặp lại thành quy trình máy thực thi được, với phạm vi, điều kiện, quyền hạn, approval, giới hạn tài nguyên, khả năng quan sát và cách dừng/phục hồi được xác định trước. Mục tiêu không chỉ là giảm thời gian thao tác mà còn làm kết quả nhất quán, có thể kiểm tra, truy vết và bàn giao cho đội vận hành.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, tự động hóa có kiểm soát là một phần của việc chuẩn bị quy trình thao tác và mức sẵn sàng production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy mỗi automation cần có owner, guardrail, audit, tín hiệu xác minh và đường fallback. Operational Readiness Review (ORR) cần xác nhận nhóm hiểu automation làm gì, có quyền gì, dừng trong điều kiện nào và cách khôi phục khi kết quả không như dự kiến.

## 1. Phân biệt script, automation và orchestration

Các thuật ngữ thường được dùng thay thế nhau nhưng phạm vi khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Script | Mã thực hiện một nhóm lệnh hoặc phép biến đổi | Script đọc trạng thái pod và in kết quả |
| Automation | Quy trình tự thực hiện một thao tác hoặc quyết định trong phạm vi được kiểm soát | Tự động drain node khi đủ điều kiện |
| Orchestration | Điều phối nhiều bước, hệ thống, dependency và trạng thái theo một workflow | Tạo change, kiểm tra health, drain, thay node, xác minh và đóng change |
| Self-service | Cho phép người dùng yêu cầu một thao tác đã được giới hạn qua giao diện/API | Yêu cầu tạo môi trường test từ catalog |
| Remediation | Hành động khắc phục một điều kiện đã phát hiện | Tự khởi động lại worker bị treo theo policy |

Một script có thể là thành phần của automation; automation có thể được orchestration điều phối. Self-service là cách người dùng khởi tạo, không tự động có nghĩa hành động được phép chạy không cần approval.

### 1.1. Tự động hóa không đồng nghĩa loại bỏ con người

Một quy trình có thể tự động thu thập bằng chứng và đề xuất hành động, nhưng vẫn yêu cầu người có thẩm quyền phê duyệt trước khi thay đổi production. Với thao tác rủi ro cao, human-in-the-loop là một control có chủ đích. Mức tự động hóa cần phù hợp với độ ổn định của quy trình, khả năng phát hiện sai lệch và mức độ có thể đảo ngược của hành động.

## 2. Chọn đúng thao tác để tự động hóa

Không phải mọi thao tác lặp lại đều nên tự động hóa ngay. Hãy bắt đầu từ một quy trình đã hiểu rõ và có kết quả đo được.

### 2.1. Dấu hiệu của một ứng viên phù hợp

- Được thực hiện thường xuyên với đầu vào và kết quả tương đối ổn định.
- Các bước đã được chuẩn hóa trong runbook.
- Có thể kiểm tra precondition bằng dữ liệu máy đọc được.
- Có thể xác định rõ điều kiện thành công/thất bại.
- Có idempotency hoặc cách xử lý retry an toàn.
- Phạm vi tác động và quyền cần thiết có thể giới hạn.
- Có cách quan sát tiến độ và xác minh kết quả.
- Có lợi ích đáng kể về thời gian, độ chính xác hoặc giảm toil.

Ví dụ phù hợp: tạo báo cáo định kỳ, kiểm tra certificate expiry, xác minh backup status, thu thập diagnostic bundle, dọn tài nguyên test đã hết hạn theo tag, hoặc mở một ticket khi một điều kiện rõ ràng xuất hiện.

### 2.2. Dấu hiệu cần chuẩn hóa trước

Chưa nên tự động hóa trực tiếp nếu:

- Người vận hành vẫn phải đoán bước tiếp theo vì runbook mơ hồ.
- Mỗi lần thực hiện có ngoại lệ khác nhau nhưng chưa được phân loại.
- Không xác định được ai sở hữu hệ thống hoặc dữ liệu.
- Điều kiện đầu vào thay đổi nhưng không có contract.
- Không thể biết thao tác đã commit hay chưa sau timeout.
- Hành động có side effect lớn mà chưa có rollback/compensation.
- Quy trình hiện tại có nhiều bước thủ công nhằm kiểm tra một rủi ro chưa được hiểu rõ.

Trong trường hợp này, hãy ghi lại cách thực hiện hiện tại, thống kê các nhánh và lỗi thường gặp, làm rõ quyền và điều kiện dừng, rồi mới chuyển từng phần ổn định sang máy thực thi.

### 2.3. Đánh giá giá trị và chi phí

Một mô hình đơn giản để so sánh ứng viên:

| Yếu tố | Câu hỏi |
|---|---|
| Tần suất | Thao tác diễn ra bao nhiêu lần mỗi ngày/tháng? |
| Thời gian | Mỗi lần cần bao nhiêu phút công của operator? |
| Error rate | Có lỗi thao tác, bỏ sót hoặc kết quả không nhất quán không? |
| Variability | Bao nhiêu phần trăm trường hợp cần xử lý ngoại lệ? |
| Risk | Nếu automation chạy sai, blast radius là gì? |
| Reversibility | Có thể dừng/hoàn nguyên hoặc bù trừ không? |
| Maintenance | Ai duy trì script, credential, dependency và test? |
| Observability | Có thể xác định automation đã làm gì và kết quả ra sao? |

Không chỉ tính số giờ tiết kiệm. Chi phí phát triển, kiểm thử, review quyền, vận hành nền tảng và xử lý lỗi automation cũng cần được tính. Một thao tác ít xảy ra nhưng có rủi ro cao có thể cần tự động hóa phần kiểm tra, trong khi quyết định thay đổi vẫn do con người đưa ra.

## 3. Chuẩn hóa quy trình trước khi viết automation

Runbook hiện tại là nguồn đầu vào để chuyển đổi. Mỗi bước cần được phân loại thành điều kiện, thao tác, kết quả và nhánh xử lý.

### 3.1. Tách quy trình thành các loại bước

| Loại bước | Mô tả | Cách tự động hóa |
|---|---|---|
| Observe | Đọc metric, log, trạng thái hoặc cấu hình | Tự động thu thập, lưu evidence |
| Validate | Kiểm tra precondition và policy | Tự động đánh giá, fail closed nếu không rõ |
| Decide | Chọn nhánh theo rủi ro và bối cảnh | Rule xác định cho trường hợp ổn định; yêu cầu người duyệt cho ngoại lệ |
| Approve | Xác nhận quyền thực hiện hành động | Approval workflow có actor, scope và expiry |
| Act | Thực hiện thay đổi có side effect | API/command có scope, timeout, idempotency và audit |
| Verify | Đo kết quả sau thao tác | Tự động kiểm tra postcondition và SLI |
| Recover | Dừng, rollback hoặc compensation | Workflow riêng có điều kiện và quyền tương ứng |
| Record | Ghi nhận kết quả và bàn giao | Tự động tạo report/change/incident reference |

### 3.2. Định nghĩa contract đầu vào và đầu ra

Một automation cần xác định:

- Input bắt buộc, kiểu dữ liệu và validation.
- Environment, resource, tenant, region và scope được phép.
- Identity của requester và execution identity.
- Preconditions và policy version.
- Output, status, evidence và error classification.
- Timeout, deadline, retry và cancellation behavior.
- Side effect và cách nhận diện lần chạy trùng.

Không nhận một chuỗi tự do như “xóa các máy cũ” rồi để script tự suy đoán. Dùng input có cấu trúc như project, resource tag, tuổi tối thiểu, environment và dry-run flag; xác thực scope trước khi thực thi.

### 3.3. Giữ lại các điểm kiểm tra quan trọng

Khi chuyển runbook thành automation, không bỏ qua các bước xác minh chỉ vì chúng tốn thời gian. Nếu runbook yêu cầu kiểm tra replica lag trước failover, automation phải thực hiện phép kiểm tra tương đương và dừng nếu dữ liệu không đủ. Không biến một quy trình an toàn thành một lệnh nhanh hơn nhưng mất guardrail.

## 4. Phân loại rủi ro và mức tự động hóa

Mức tự động hóa nên tăng dần theo độ ổn định, khả năng quan sát và khả năng phục hồi.

| Mức | Cách thực hiện | Ví dụ |
|---|---|---|
| A0 — Manual | Người thực hiện mọi bước | Operator tự kiểm tra và thay đổi |
| A1 — Assisted | Máy thu thập dữ liệu/đề xuất, người quyết định | Diagnostic bundle và remediation suggestion |
| A2 — Approval-gated | Máy kiểm tra precondition, người duyệt, máy thực thi | Scale worker sau khi owner phê duyệt |
| A3 — Guarded automatic | Máy tự thực hiện trong phạm vi nhỏ với guardrail chặt | Restart một worker stateless khi đủ điều kiện |
| A4 — Autonomous within policy | Máy tự quyết định trong policy đã giới hạn, có giám sát và fallback | Autoscaling hoặc remediation lặp lại đã được kiểm chứng |

Không cần đạt mức cao nhất cho mọi quy trình. Một số thao tác như xóa dữ liệu, sửa ledger, failover hoặc revoke credential có thể luôn cần approval theo chính sách tổ chức.

### 4.1. Ma trận rủi ro

| Rủi ro | Đặc điểm | Control tối thiểu |
|---|---|---|
| Thấp | Read-only, tác động nhỏ, dễ lặp | Scope validation, logging, timeout |
| Trung bình | Thay đổi có thể đảo ngược, blast radius giới hạn | Least privilege, idempotency, approval theo policy, post-check |
| Cao | Ảnh hưởng production, nhiều tenant hoặc dependency | Human approval, staged execution, change record, stop conditions, rollback/compensation |
| Rất cao | Dữ liệu/tiền/quyền truy cập, khó đảo ngược | Dual control hoặc approval nhiều bên, dry run, bounded scope, audit đầy đủ, manual oversight |

Phân loại dựa trên tác động, không dựa trên độ dài script. Một lệnh một dòng xóa bucket production có thể rủi ro cao hơn một workflow hàng trăm bước chỉ đọc trạng thái.

### 4.2. Quy tắc fail closed

Nếu automation không xác minh được identity, environment, resource scope, approval hoặc trạng thái hiện tại, mặc định không thực hiện side effect. Trả trạng thái rõ như `BLOCKED_PRECONDITION` hoặc `REVIEW_REQUIRED`, kèm dữ liệu cần bổ sung.

Không dùng giá trị mặc định rộng như `all`, `*` hoặc production khi input bị thiếu. Không tiếp tục với cảnh báo “best effort” nếu điều kiện bị thiếu có thể làm sai phạm vi tác động.

## 5. Thiết kế quyền và danh tính thực thi

Automation thường chạy không có người ngồi trước terminal. Vì vậy, identity và quyền của nó phải được thiết kế riêng.

### 5.1. Tách requester, approver và executor

- **Requester:** người hoặc hệ thống yêu cầu automation.
- **Approver:** người có thẩm quyền chấp nhận hành động/rủi ro.
- **Executor:** service account/workload identity thực hiện lệnh.
- **Owner:** team chịu trách nhiệm logic, quyền và kết quả automation.

Một người có thể giữ nhiều vai trò trong quy trình ít rủi ro, nhưng với thao tác high-impact nên có separation of duties theo policy. Không dùng credential cá nhân của người tạo script làm identity chạy lâu dài.

### 5.2. Least privilege

Executor chỉ được phép thực hiện đúng hành động cần thiết trên đúng resource:

- Ưu tiên workload identity hoặc short-lived credential.
- Giới hạn quyền theo environment, namespace, project, resource tag hoặc API operation.
- Tách quyền read-only và quyền thay đổi.
- Không cấp quyền admin toàn nền tảng cho tiện triển khai.
- Không dùng cùng một service account cho các automation có blast radius khác nhau.
- Thu hồi quyền khi workflow bị deprecate hoặc owner thay đổi.

### 5.3. Secret management

Credential cần lấy từ secret manager hoặc identity federation tại thời điểm chạy. Không hard-code token trong source, YAML, container image, log hoặc notification. Rotation cần có owner và test; automation phải xử lý credential hết hạn bằng lỗi rõ ràng, không retry vô hạn.

### 5.4. Approval có ràng buộc

Approval cần gắn với:

- Automation ID và version.
- Environment/resource scope cụ thể.
- Input đã validate và plan/dry-run output.
- Hành động được phép.
- Thời hạn hiệu lực.
- Người phê duyệt và lý do.

Không dùng một approval chung vô thời hạn cho mọi lần chạy tương lai. Nếu input, scope hoặc plan thay đổi sau khi duyệt, cần đánh giá lại approval.

## 6. Idempotency, concurrency và trạng thái thực thi

Automation có thể bị retry bởi scheduler, workflow engine hoặc người dùng nhấn lại. Nếu không có định danh và trạng thái rõ, cùng một yêu cầu có thể tạo side effect nhiều lần.

### 6.1. Idempotency key

Tạo key ổn định từ automation ID, logical request ID và resource/business key. Retry của cùng yêu cầu phải dùng lại key đó.

Ví dụ:

```text
automation_id + request_id + target_resource_id + operation
```

Không đưa `attempt_number` hoặc timestamp retry vào key nếu mục tiêu là ngăn thực hiện trùng. Với tác vụ định kỳ, key nên đại diện cho logical occurrence, không phải worker instance.

### 6.2. Execution ledger

Lưu trạng thái từng lần chạy để có thể khôi phục sau crash hoặc timeout.

| Trạng thái | Ý nghĩa |
|---|---|
| `REQUESTED` | Yêu cầu đã được nhận |
| `VALIDATING` | Đang kiểm tra input, identity và precondition |
| `AWAITING_APPROVAL` | Đang chờ người có thẩm quyền |
| `APPROVED` | Plan đã được duyệt và còn hiệu lực |
| `RUNNING` | Đang thực thi |
| `VERIFYING` | Đang kiểm tra postcondition |
| `SUCCEEDED` | Hoàn tất và xác minh đạt |
| `FAILED_RETRYABLE` | Lỗi tạm thời, có thể retry theo policy |
| `FAILED_FINAL` | Lỗi không được retry tự động |
| `CANCELLED` | Đã hủy an toàn |
| `ROLLING_BACK` | Đang thực hiện rollback/compensation |
| `UNKNOWN` | Không xác định side effect đã commit hay chưa |
| `REVIEW_REQUIRED` | Cần người có thẩm quyền đánh giá |

Mỗi transition cần có actor, timestamp, version và reason. Tránh chuyển thẳng từ `RUNNING` sang `SUCCEEDED` chỉ vì command trả exit code 0; cần postcondition.

### 6.3. Chống chạy đồng thời

Nếu hai execution cùng thay đổi một resource, cần serialization hoặc concurrency control:

- Unique constraint trên idempotency key.
- Lock/lease có expiry và renewal.
- Fencing token hoặc version check để executor cũ không ghi sau khi mất lease.
- Optimistic concurrency khi cập nhật resource version.
- Per-resource concurrency limit.

Không giữ distributed lock vô thời hạn. Khi worker mất kết nối, trạng thái có thể là unknown; executor mới phải xác minh trạng thái resource trước khi tiếp tục.

### 6.4. Xử lý trạng thái không chắc chắn

Ví dụ, automation gọi API tạo resource, provider đã tạo thành công nhưng response bị timeout. Không retry bằng request mới nếu chưa kiểm tra resource hoặc idempotency key. Tra cứu bằng provider reference, tag hoặc request ID; nếu không xác định được, chuyển `UNKNOWN/REVIEW_REQUIRED`.

## 7. Retry, timeout và giới hạn tải

Retry giúp vượt qua lỗi tạm thời nhưng cũng có thể làm sự cố nặng hơn nếu mọi executor retry đồng thời.

### 7.1. Phân loại lỗi

| Loại lỗi | Hành vi thường phù hợp |
|---|---|
| Validation/permanent 4xx | Không retry; trả lỗi và input cần sửa |
| Authentication/authorization | Dừng, cảnh báo owner/identity; không retry liên tục |
| Rate limit/429 | Retry theo `Retry-After` hoặc backoff policy |
| Timeout/network transient | Retry có giới hạn nếu thao tác idempotent hoặc đã xác minh state |
| Dependency 5xx | Exponential backoff với jitter, circuit breaker nếu phù hợp |
| Conflict/version mismatch | Đọc lại trạng thái và reconcile, không blind retry |
| Unknown commit state | Đối soát trước; không gửi side effect mới mù quáng |

### 7.2. Backoff và jitter

Một policy có thể dùng exponential backoff:

\[
delay_n = min(maxDelay, baseDelay \times 2^n) + jitter
\]

Giới hạn tổng thời gian, số lần thử và deadline của workflow. Jitter giúp tránh nhiều automation retry cùng lúc tạo burst. Với provider hỗ trợ `Retry-After`, tôn trọng thời gian đó trong giới hạn deadline.

### 7.3. Timeout và deadline

Phân biệt timeout của một request với deadline toàn workflow. Mỗi bước cần timeout riêng; workflow cần deadline tổng để không tiếp tục tiêu tốn tài nguyên sau khi kết quả không còn giá trị. Nếu deadline hết trong lúc side effect đang diễn ra, cần xác định cancellation có an toàn không.

### 7.4. Rate limit và concurrency budget

Giới hạn:

- Số automation chạy đồng thời.
- Số thao tác mỗi phút trên API/provider.
- Số resource được thay đổi trong một batch.
- Tốc độ đọc/ghi database.
- Tải nền tối đa được phép tạo ra.

Automation cần nhường capacity cho traffic người dùng. Nếu SLI dịch vụ suy giảm hoặc dependency bão hòa, pause automation không thiết yếu theo policy.

### 7.5. Circuit breaker và dead-letter

Nếu dependency lỗi liên tục, circuit breaker có thể tạm ngừng gọi để tránh làm tăng tải. Request không thể xử lý trong deadline có thể chuyển vào queue/DLQ có owner và quy trình xử lý. Không coi DLQ là nơi lưu trữ vô thời hạn; cần metric oldest age, retention và runbook replay/quarantine.

## 8. Human-in-the-loop và approval gate

Con người nên tham gia ở điểm mà phán đoán nghiệp vụ, rủi ro hoặc quyền hạn vượt khỏi policy máy có thể xác minh.

### 8.1. Các kiểu approval

- **Pre-approval:** policy phê duyệt trước một loại thao tác trong scope cố định.
- **Per-execution approval:** mỗi lần chạy cần người duyệt.
- **Dual approval:** hai vai trò độc lập xác nhận hành động high-impact.
- **Break-glass:** quyền khẩn cấp có thời hạn, lý do và audit bổ sung.
- **Post-action review:** hành động tự động trong policy được rà soát sau khi thực hiện.

### 8.2. Approval không nên chỉ là nút “Approve”

Người duyệt cần thấy:

- Target và environment.
- Plan/dry-run result.
- Các resource bị ảnh hưởng.
- Tác động dự kiến và blast radius.
- Precondition đã đạt/chưa đạt.
- Rollback/compensation option.
- Automation version và identity thực thi.
- Thời hạn approval.

Nếu plan thay đổi sau khi phê duyệt, approval cũ không tự động bao phủ hành động mới.

### 8.3. Revalidate ngay trước khi thực thi

Giữa thời điểm approval và execution, trạng thái hệ thống có thể thay đổi. Trước side effect, kiểm tra lại resource version, health, SLI, maintenance window, approval expiry và scope. Nếu bất kỳ điều kiện quan trọng nào không còn đúng, dừng và yêu cầu review lại.

### 8.4. Break-glass có kiểm soát

Break-glass dành cho tình huống khẩn cấp theo policy, không phải cách bỏ qua quy trình thường ngày. Ghi actor, lý do, thời điểm, quyền tạm cấp, thao tác, thời hạn thu hồi và post-incident review. Không lưu credential break-glass trong automation config.

## 9. Dry run, preview và giới hạn blast radius

Dry run cho người vận hành xem automation dự định làm gì trước khi có side effect.

### 9.1. Dry run cần thể hiện

- Resource/record được chọn và lý do chọn.
- Resource bị loại và lý do.
- Số lượng và phạm vi tác động.
- Các precondition và policy result.
- Hành động dự kiến theo thứ tự.
- Ước lượng thời gian/tải.
- Các điều kiện sẽ khiến execution dừng.
- Approval cần thiết.

Dry run phải dùng cùng logic selection/validation với execution thật. Không được có nhánh code khác nhau khiến preview hiển thị một phạm vi nhưng execution thực hiện phạm vi khác.

### 9.2. Giới hạn blast radius

Thực hiện theo bước nhỏ:

- Một resource hoặc một tenant test trước.
- Một region/cohort trước khi mở rộng.
- Batch size giới hạn.
- Max affected resources.
- Stop sau mỗi batch để kiểm tra postcondition.
- Kill switch để ngừng tạo execution mới.

Không chỉ dựa vào số lượng resource. Một resource dùng chung cho nhiều service có thể có blast radius lớn hơn hàng trăm resource độc lập.

### 9.3. Không dùng dry run như bằng chứng duy nhất

Dry run không thể chứng minh provider sẽ chấp nhận request hoặc trạng thái resource không đổi trước execution. Với hành động rủi ro cao, cần sandbox/integration test và staged rollout.

## 10. Thiết kế automation workflow có kiểm soát

Một workflow tiêu chuẩn có thể gồm:

```mermaid
flowchart TD
    A[Request or trigger] --> B[Authenticate requester]
    B --> C[Validate input and scope]
    C --> D{Preconditions pass?}
    D -->|No| X[Reject / review required]
    D -->|Yes| E[Generate plan and dry-run evidence]
    E --> F{Approval required?}
    F -->|Yes| G[Wait for scoped approval]
    F -->|No| H[Revalidate current state]
    G --> H
    H --> I{Still safe and authorized?}
    I -->|No| X
    I -->|Yes| J[Execute bounded steps]
    J --> K[Verify postconditions]
    K --> L{Verified?}
    L -->|Yes| M[Record success and evidence]
    L -->|No| N[Stop / compensate / escalate]
```

### 10.1. Tách orchestration khỏi thao tác

Orchestrator quản lý state, timeout, retry, approval và sequencing. Worker thực hiện một operation có contract rõ. Tách hai phần giúp thay đổi lệnh thực thi mà không làm mất lịch sử workflow hoặc logic approval.

### 10.2. Thiết kế step có thể resume

Mỗi step cần:

- Input/output có cấu trúc.
- Idempotency key.
- Timeout và retry policy.
- Precondition và postcondition.
- Execution status.
- Evidence/reference.
- Compensation hoặc trạng thái cần review nếu thất bại.

Sau restart orchestrator, hệ thống đọc ledger và tiếp tục từ step an toàn. Không chạy lại toàn bộ workflow chỉ vì process điều phối bị restart.

### 10.3. Tách command khỏi policy

Không nhúng policy quyền hạn vào một script shell khó kiểm tra. Policy nên được quản lý, review và version hóa riêng; automation kiểm tra policy trước khi gọi operation. Khi policy thay đổi, execution cần ghi version đã áp dụng.

## 11. Observability và audit cho automation

Automation phải tự phát ra tín hiệu để người vận hành biết nó đang chạy, bị kẹt hay tạo tác động ngoài dự kiến.

### 11.1. Metrics

Các metric có thể theo dõi:

- Execution count theo automation ID/version/status.
- Success/failure/blocked/cancelled rate.
- Duration và queue wait.
- Retry count, timeout và dependency error.
- Approval wait time và expired approval count.
- Affected resource count và batch progress.
- Idempotency conflict/duplicate prevention count.
- Compensation/rollback count.
- Resource/SLI impact trong thời gian automation chạy.

### 11.2. Structured logs và trace

Log nên có automation ID, execution ID, step ID, requester, executor identity, target scope, policy version, approval reference và correlation ID. Không ghi secret, token hoặc payload nhạy cảm. Trace giúp liên kết orchestrator với API/provider/database calls.

### 11.3. Audit trail

Audit cần trả lời:

- Ai yêu cầu?
- Ai phê duyệt và phê duyệt nội dung nào?
- Automation version và policy version nào được dùng?
- Executor nào thực hiện?
- Resource nào bị ảnh hưởng?
- Thao tác nào đã xảy ra, khi nào và kết quả gì?
- Có retry, compensation hoặc break-glass không?
- Ai dừng hoặc tiếp tục workflow?

Audit record cần có integrity và retention theo policy. Không chỉ dựa vào log trong container có thể bị xóa khi worker restart.

### 11.4. Alert cho chính automation

Alert khi execution bị kẹt, retry tăng bất thường, approval hết hạn, credential sắp hết hạn, failure rate tăng, blast radius vượt ngưỡng hoặc automation làm SLI dịch vụ suy giảm. Alert phải route đến owner của automation và owner của service chịu ảnh hưởng khi cần.

## 12. Rollout và vận hành automation

Không đưa automation mới vào mọi production target cùng lúc.

### 12.1. Các giai đoạn rollout

1. Local/unit test cho logic và validation.
2. Sandbox với dependency giả lập hoặc test tenant.
3. Integration test với provider/API thật trong scope an toàn.
4. Dry-run trên dữ liệu đại diện.
5. Pilot với một resource/cohort giới hạn.
6. Approval-gated production run.
7. Mở rộng theo batch khi postcondition và SLI đạt.
8. Chuyển sang mức tự động cao hơn sau khi có bằng chứng ổn định.

### 12.2. Feature flag và kill switch

Feature flag giúp bật/tắt automation theo service, region hoặc cohort. Kill switch cần:

- Ngừng tạo execution mới.
- Quy định xử lý workflow đang chạy: finish, pause hoặc cancel an toàn.
- Giữ execution ledger và evidence.
- Có owner/quyền bật lại.
- Có kiểm tra để tránh automation tự bật lại sau restart.

Kill switch không nên xóa queue hoặc trạng thái đang chạy. Mục tiêu là chặn tác động mới và giữ khả năng điều tra/phục hồi.

### 12.3. Canary automation

Chạy automation trên một phần nhỏ target, so sánh kết quả và tác động với baseline. Theo dõi failure, duplicate, latency, dependency load và SLI của service. Chỉ mở rộng khi các guardrail đạt; nếu không, pause và điều tra.

### 12.4. Version và backward compatibility

Execution có thể kéo dài qua thời điểm deploy version mới. Lưu workflow version và đảm bảo state cũ có thể được đọc/resume. Không thay đổi semantics của step giữa chừng mà không có migration strategy. Với workflow đang chạy, có thể giữ executor version cũ cho đến khi hoàn tất hoặc chuyển qua một migration có kiểm soát.

## 13. Fallback, rollback và compensation

Không phải side effect nào cũng có thể rollback. Cần phân biệt các kiểu phục hồi.

| Cách phục hồi | Ý nghĩa | Ví dụ |
|---|---|---|
| Stop | Ngừng bước mới, giữ trạng thái hiện tại | Pause batch khi error rate tăng |
| Resume | Tiếp tục từ checkpoint sau khi precondition đạt | Tiếp tục xử lý partition còn lại |
| Rollback | Đưa cấu hình/resource về trạng thái trước | Revert config revision |
| Compensation | Tạo thao tác bù để xử lý side effect đã commit | Hủy reservation hoặc tạo adjustment record |
| Manual fallback | Chuyển về quy trình người thực hiện theo runbook | Operator xử lý một ngoại lệ chưa được policy hỗ trợ |
| Reconcile | Đối chiếu source of truth để xác định trạng thái đúng | Kiểm tra provider transaction sau timeout |

### 13.1. Xác định recovery strategy trước khi bật automation

Với mỗi side effect, ghi rõ:

- Có thể đảo ngược trực tiếp không?
- Có thể đã được hệ thống ngoài commit không?
- Có transaction boundary hoặc checkpoint không?
- Có compensation action và owner không?
- Có dữ liệu cần đối soát trước khi retry không?
- Khi nào phải chuyển sang manual review?

Không gọi rollback nếu nó có thể xóa dữ liệu hợp lệ hoặc tạo side effect thứ hai. Với thao tác không thể đảo ngược, ưu tiên bounded execution, approval và compensation plan.

### 13.2. Manual fallback phải sẵn sàng

Nếu automation hỏng, người vận hành cần biết cách thực hiện thủ công trong giới hạn an toàn. Manual fallback phải dùng cùng policy, scope và evidence; không phải con đường bỏ qua approval. Cần kiểm tra người trực có quyền và công cụ để thực hiện, đặc biệt khi automation là con đường vận hành duy nhất trong giờ ngoài hành chính.

## 14. Ví dụ: tự động drain worker node

Một quy trình bảo trì node có thể được tự động hóa nếu workload có khả năng reschedule và capacity còn đủ.

### 14.1. Precondition

- Node thuộc đúng cluster/environment đã chọn.
- Node không chạy workload stateful cần quy trình riêng.
- Cluster còn capacity và disruption budget cho phép.
- Không có maintenance hoặc incident khác xung đột.
- Workload owner và maintenance window hợp lệ.
- Automation identity chỉ có quyền trên node scope được phê duyệt.

### 14.2. Workflow

1. Nhận request có cluster, node ID, reason và change reference.
2. Validate identity, scope, maintenance window và approval.
3. Thu thập workload, capacity, disruption budget và health baseline.
4. Tạo dry-run plan với workload dự kiến bị di chuyển.
5. Revalidate ngay trước thao tác.
6. Cordon node để ngăn schedule workload mới.
7. Drain theo policy, timeout và eviction budget.
8. Theo dõi pod reschedule, service SLI và cluster capacity.
9. Nếu postcondition không đạt, dừng và escalation; không tiếp tục xử lý node.
10. Khi node trống và workload healthy, ghi kết quả và chờ bước bảo trì riêng.

### 14.3. Stop conditions

- Disruption budget không cho phép eviction.
- Workload không thể reschedule hoặc capacity không đủ.
- SLI của service suy giảm vượt guardrail.
- Drain vượt timeout hoặc có pod stuck.
- Node/resource không còn khớp scope đã duyệt.

Không tự động tắt hoặc xóa node sau drain nếu đó là một change riêng cần approval. Workflow cần ghi rõ điểm kết thúc và người tiếp nhận.

## 15. Ví dụ: tự động xử lý certificate sắp hết hạn

Automation có thể phát hiện certificate sắp hết hạn, kiểm tra domain/owner và tạo rotation request. Tự động thay certificate production chỉ phù hợp khi provider, validation và rollback path đã được kiểm chứng.

Một workflow an toàn có thể:

1. Quét certificate inventory và phát hiện expiry trong cửa sổ policy.
2. Xác định service owner, domain, environment và certificate authority.
3. Kiểm tra DNS/ACME challenge hoặc quy trình cấp phát.
4. Tạo certificate mới trong trạng thái chưa active.
5. Kiểm tra chain, SAN, expiry và key usage.
6. Yêu cầu approval nếu thay đổi ảnh hưởng production hoặc shared endpoint.
7. Cập nhật secret/config theo từng instance/cohort.
8. Kiểm tra TLS handshake, error rate và client compatibility.
9. Giữ certificate cũ trong thời gian rollback policy cho phép.
10. Thu hồi certificate cũ sau khi xác minh và theo policy.

Nếu validation thất bại, không thay certificate đang hoạt động. Nếu rollout một phần, ghi rõ instance nào dùng version nào và có thể quay lại ra sao.

## 16. Ví dụ: automation xử lý alert

Một alert như `WorkerHeartbeatMissing` có thể kích hoạt remediation, nhưng cần xác minh trước khi restart.

Điều kiện có thể gồm:

- Alert đã firing đủ thời gian và không phải telemetry gap.
- Worker không có task critical đang commit.
- Worker stateless hoặc có checkpoint được xác nhận.
- Không có maintenance/incident đang điều phối cùng resource.
- Restart count chưa vượt giới hạn trong cửa sổ.
- Cluster còn capacity.

Nếu tất cả điều kiện đạt, automation có thể restart một instance, chờ readiness và kiểm tra SLI. Nếu cùng service có nhiều instance lỗi, vượt giới hạn restart hoặc SLI vẫn xấu, dừng auto-remediation và escalation. Không để automation restart liên tục trong một vòng lặp khiến mất evidence hoặc gây thundering herd.

## 17. Kiểm thử automation

Kiểm thử cần chứng minh cả hành vi đúng và hành vi dừng đúng.

### 17.1. Unit test

- Input validation và scope matching.
- Policy evaluation và approval expiry.
- State transition hợp lệ.
- Idempotency key và duplicate request.
- Retry classification và deadline.
- Stop condition và compensation selection.

### 17.2. Integration test

- Identity/credential và least privilege.
- API/provider response, rate limit và timeout.
- Execution ledger và transaction boundary.
- Audit event và notification.
- Dashboard/metric/trace được phát đúng.

### 17.3. Fault injection

Thử các tình huống:

- Worker crash trước side effect.
- Crash sau side effect nhưng trước acknowledgement.
- Provider timeout với commit state không rõ.
- Credential hết hạn giữa workflow.
- Approval hết hạn trước execution.
- Resource version thay đổi sau dry run.
- Dependency rate limit hoặc 5xx.
- Orchestrator restart giữa các step.
- Hai request đồng thời cùng target resource.
- Kill switch được kích hoạt khi workflow đang chạy.

### 17.4. Kiểm thử postcondition

Không chỉ xác minh command trả thành công. Kiểm tra trạng thái resource, SLI, business invariant, audit record và downstream effects. Một automation có thể exit code 0 nhưng đã thay đổi sai resource hoặc bỏ qua một partition.

## 18. Quản lý thay đổi và vòng đời automation

Automation là một thành phần production cần quản trị như code và service khác.

### 18.1. Version hóa

Lưu source, workflow definition, policy reference, dependency version và release artifact. Mỗi execution ghi lại version đã dùng. Thay đổi quyền hoặc side effect cần review phù hợp với risk tier.

### 18.2. Owner và support

Mỗi automation cần:

- Business/service owner.
- Technical maintainer.
- On-call hoặc escalation path.
- Security/IAM contact khi dùng quyền nhạy cảm.
- Runbook xử lý automation failure.
- Lịch review credential, dependency và permission.

### 18.3. Deprecation

Khi automation không còn dùng, dừng trigger, xử lý execution đang chạy, thu hồi credential, xóa quyền không cần thiết, lưu audit theo retention và cập nhật catalog/runbook. Không chỉ xóa repository mà để lại service account có quyền production.

## 19. Mẫu automation specification

Mẫu dưới đây mô tả một automation có approval, dry run và giới hạn blast radius:

```yaml
automation:
  id: worker-node-drain
  version: 3
  owner: platform-operations
  purpose: "Drain an approved worker node for maintenance"
  risk_tier: high
  trigger:
    type: approved_request
  identity:
    requester: authenticated_user
    executor: workload_identity
    permissions:
      - "read selected cluster/node state"
      - "cordon and drain approved node"
    scope_required: true
  input:
    environment: required
    cluster_id: required
    node_id: required
    change_reference: required
  controls:
    dry_run_required: true
    approval:
      required: true
      role: platform-change-approver
      bind_to_plan_hash: true
      expires_after: "[approved duration]"
    max_targets_per_execution: 1
    max_concurrency: 1
    idempotency_key: "automation_id + request_id + node_id"
    revalidate_before_action: true
  preconditions:
    - "maintenance window is active"
    - "cluster has sufficient capacity"
    - "disruption budget permits eviction"
    - "node is not protected or already draining"
  execution:
    timeout: "[approved duration]"
    retry_transient_only: true
    stop_if_service_sli_degrades: true
  verification:
    - "node is cordoned and drained"
    - "workloads are healthy on remaining nodes"
    - "service SLI remains within guardrail"
  recovery:
    on_failure: stop_and_escalate
    manual_runbook: "[node maintenance runbook]"
  audit:
    record_requester: true
    record_approver: true
    record_executor: true
    record_target_and_actions: true
```

Đây là cấu trúc minh họa, không phải schema của một automation platform cụ thể. Quyền, tên API, policy, timeout và guardrail cần được xác định theo môi trường thực tế.

## 20. Mẫu execution report

Mỗi execution nên tạo report có thể kiểm tra:

| Trường | Nội dung |
|---|---|
| Execution ID | Định danh duy nhất |
| Automation ID/version | Logic đã thực thi |
| Requester | Người/hệ thống yêu cầu |
| Approver | Actor và approval reference |
| Executor identity | Workload/service identity |
| Target scope | Environment, region, resource và operation |
| Policy version | Policy được áp dụng |
| Dry-run/plan hash | Phạm vi và kế hoạch đã được xem/duyệt |
| Started/completed | Timestamp và timezone/UTC |
| Step results | Trạng thái từng bước, retry và output reference |
| Side effects | Thay đổi đã xảy ra và resource bị ảnh hưởng |
| Verification | Postcondition, SLI và invariant |
| Recovery | Stop, rollback, compensation hoặc manual fallback |
| Outcome | Succeeded, failed, blocked, unknown hoặc review required |
| Follow-up | Owner và deadline cho vấn đề còn lại |

Không đưa secret hoặc dữ liệu nhạy cảm vào report. Lưu link đến evidence có RBAC thay vì sao chép toàn bộ payload vào log.

## 21. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Tự động hóa runbook chưa ổn định | Máy thực hiện nhanh một quy trình sai hoặc mơ hồ | Chuẩn hóa nhánh, precondition và expected result trước |
| Dùng quyền admin chung | Một lỗi automation có blast radius lớn | Workload identity và least privilege |
| Không có idempotency | Retry tạo side effect trùng | Stable key, execution ledger và reconcile |
| Tin exit code 0 | Resource có thể ở trạng thái sai dù command thành công | Kiểm tra postcondition và business invariant |
| Retry mọi lỗi | Tạo retry storm hoặc lặp thao tác vĩnh viễn | Phân loại lỗi, backoff, jitter và deadline |
| Approval không gắn scope | Approval cũ bị dùng cho target khác | Bind approval với plan hash, scope và expiry |
| Không revalidate sau approval | Trạng thái đã đổi nhưng automation vẫn thực hiện | Kiểm tra lại ngay trước side effect |
| Dry run khác execution logic | Preview và tác động thật không khớp | Dùng chung selection/validation code path |
| Không có kill switch | Khó ngăn automation gây tác động tiếp | Dừng trigger mới và xử lý workflow đang chạy an toàn |
| Không có manual fallback | Khi automation lỗi, đội trực không thể tiếp tục | Duy trì runbook và diễn tập fallback |
| Không quan sát automation | Không biết workflow bị kẹt hoặc gây suy giảm | Metrics, logs, trace, audit và alert |
| Không thu hồi quyền khi deprecate | Credential cũ vẫn có thể thay đổi production | Decommission có kiểm tra identity/permission |

## 22. Checklist ORR cho tự động hóa có kiểm soát

Reviewer cần xác nhận:

1. Quy trình đã được chuẩn hóa và có runbook/manual fallback.
2. Ứng viên tự động hóa có tần suất, giá trị, ngoại lệ và rủi ro được đánh giá.
3. Risk tier và mức tự động hóa phù hợp với blast radius/reversibility.
4. Input contract, target scope, precondition và postcondition được định nghĩa.
5. Requester, approver, executor và owner được phân biệt.
6. Executor dùng least privilege, workload identity và secret management phù hợp.
7. Approval gắn với action, target, plan/version và expiry; có revalidation trước execution.
8. Idempotency, execution ledger, concurrency control và trạng thái unknown được xử lý.
9. Retry, timeout, deadline, rate limit, circuit breaker và DLQ có policy.
10. Dry run, batch limit, canary và kill switch đã được kiểm tra.
11. Có stop conditions, rollback/compensation và manual fallback.
12. Metrics/logs/traces/audit đủ để tái dựng ai đã làm gì, ở đâu và khi nào.
13. Automation có owner, alert, dashboard và runbook xử lý lỗi.
14. Đã kiểm thử duplicate request, timeout sau side effect, crash/resume, credential expiry và dependency failure.
15. Postcondition xác minh SLI, resource state và business correctness.
16. Có quy trình versioning, review quyền và deprecation/revocation.

Các thiếu sót có thể chặn phát hành gồm: automation có quyền rộng hơn scope; side effect không idempotent hoặc không thể đối soát; không có approval cho hành động high-impact; thiếu kill switch hoặc manual fallback; không quan sát được execution; và không có owner chịu trách nhiệm khi automation thất bại. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

## 23. Tiêu chí hoàn thành

Một thao tác lặp lại sẵn sàng được tự động hóa trong production khi nhóm có thể trả lời:

- Quy trình nào được tự động hóa và tại sao?
- Những input và resource nào nằm trong phạm vi?
- Điều kiện nào phải đạt trước khi chạy?
- Ai yêu cầu, ai phê duyệt và identity nào thực thi?
- Retry hoặc request trùng có tạo side effect lặp không?
- Khi dependency lỗi hoặc trạng thái commit không rõ, automation dừng thế nào?
- Ai nhận alert và có thể kiểm tra execution evidence ở đâu?
- Có thể pause, resume, rollback, compensate hoặc chuyển về manual ra sao?
- Tín hiệu nào chứng minh thao tác hoàn tất và dịch vụ vẫn khỏe?
- Ai duy trì code, policy, credential và runbook?

Tự động hóa có kiểm soát giúp giảm thao tác lặp và sai sót, đồng thời giữ được quyền quyết định, giới hạn tác động và khả năng phục hồi. Khi automation có owner, least privilege, approval phù hợp, idempotency, observability và fallback đã được kiểm thử, ORR có thể đánh giá nó như một năng lực vận hành production có bằng chứng thay vì chỉ là một script chạy được.
