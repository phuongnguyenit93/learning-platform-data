# Kiểm soát tự động khắc phục với giới hạn và khả năng dừng

Tự động khắc phục có thể giảm thời gian phát hiện và xử lý sự cố, nhưng một hành động tự động cũng có thể gây gián đoạn lớn nếu chạy sai mục tiêu, lặp quá nhiều lần hoặc không thể dừng khi điều kiện thay đổi. Một rule restart worker có thể khởi động lại toàn bộ nhóm consumer; một workflow failover có thể chuyển traffic sang vùng không đủ capacity; một automation xóa tài nguyên lỗi có thể xóa nhầm dữ liệu cần phục hồi. Vì vậy, quyền tự động hành động phải được giới hạn theo mục tiêu, phạm vi, thời gian, tốc độ và thẩm quyền.

Trong DEVOPS_ALERTING_STRATEGY, remediation automation cần hỗ trợ mục tiêu vận hành dựa trên sức khỏe dịch vụ, SLO và tác động người dùng. Bài học này tập trung vào quản trị an toàn: xác định hành động nào được tự động hóa, cấp quyền tối thiểu, giới hạn blast radius, kiểm tra điều kiện trước khi chạy, yêu cầu phê duyệt với hành động rủi ro cao, cung cấp cơ chế dừng khẩn cấp và ghi lại toàn bộ quyết định. Mục tiêu là để automation có thể hành động nhanh trong phạm vi đã được phê duyệt và có thể dừng an toàn khi vượt giới hạn.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân loại remediation theo mức rủi ro và khả năng đảo ngược.
- Thiết kế quyền tối thiểu và allowlist cho service, environment, region và loại hành động.
- Đặt giới hạn số target, concurrency, tốc độ, thời lượng và số lần thử.
- Dùng precondition, approval gate và policy check trước khi thực thi.
- Thiết kế kill switch có phạm vi rõ và không phụ thuộc vào chính automation đang lỗi.
- Phân biệt dừng nhận action mới, hủy action đang chạy và đưa hệ thống về trạng thái an toàn.
- Bảo đảm timeout, lease, cancellation và cleanup không để lại tài nguyên ở trạng thái nguy hiểm.
- Ghi audit trail đủ để xác định ai/điều gì kích hoạt, đã làm gì và kết quả ra sao.
- Kiểm thử hành vi khi vượt giới hạn, mất quyền, stale telemetry hoặc có yêu cầu dừng.

## 1. Tự động khắc phục là một quyền thay đổi hệ thống

### Alert không tự động cấp quyền hành động

Một alert cho biết điều kiện cần chú ý. Nó không tự chứng minh rằng một hành động cụ thể là an toàn. Trước khi nối alert với automation, cần xác định:

- Hành động dự kiến thay đổi tài nguyên hoặc trạng thái nào?
- Ai sở hữu service và ai phê duyệt loại thay đổi đó?
- Hành động có thể ảnh hưởng người dùng, dữ liệu hoặc dịch vụ phụ thuộc ra sao?
- Có thể đảo ngược không, và điều kiện rollback là gì?
- Automation được phép chạy ở environment, region và resource nào?
- Nếu telemetry sai hoặc stale, hành động có bị từ chối không?
- Làm thế nào để người trực dừng automation khi đánh giá thay đổi?

Một alert firing có thể do metric sai, thiếu dữ liệu hoặc một sự kiện tạm thời. Vì vậy, quyền remediation phải dựa trên policy đã được xác minh, không dựa đơn thuần vào việc webhook đã được gửi.

### Tách quyền phát hiện khỏi quyền thay đổi

Các thành phần có thể có vai trò khác nhau:

| Vai trò | Trách nhiệm | Quyền cần có |
|---|---|---|
| Alert evaluator | Đánh giá metric và phát hiện điều kiện | Đọc telemetry, tạo alert event |
| Automation orchestrator | Kiểm tra policy và điều phối action | Đọc policy, tạo execution, yêu cầu quyền action |
| Remediation worker | Thực hiện hành động đã được cấp phép | Quyền tối thiểu trên target allowlist |
| Approver / incident commander | Phê duyệt hành động rủi ro cao | Approve/reject theo scope |
| On-call responder | Giám sát, xác minh và dừng khi cần | Acknowledge, escalate, invoke stop control |
| Auditor / security owner | Kiểm tra quyền và lịch sử thực thi | Đọc audit, policy và evidence |

Không nên dùng cùng một credential quản trị toàn bộ cluster cho mọi automation. Nếu một webhook bị gửi sai hoặc một worker bị xâm nhập, phạm vi thiệt hại phải được giới hạn bởi quyền của chính worker đó.

## 2. Phân loại hành động theo rủi ro

### Mức rủi ro và mức kiểm soát

Không phải remediation nào cũng cần cùng quy trình phê duyệt. Phân loại theo tác động, khả năng đảo ngược và blast radius:

| Nhóm | Ví dụ | Kiểm soát gợi ý |
|---|---|---|
| Quan sát | Thu thập diagnostics, mở dashboard, tạo ticket | Có thể tự động nếu không truy cập dữ liệu vượt quyền |
| Thay đổi nhỏ, dễ đảo ngược | Restart một worker stateless trong allowlist | Precondition, giới hạn concurrency, audit và verification |
| Thay đổi có tác động dịch vụ | Scale deployment, chuyển traffic một phần, disable feature | Policy gate, giới hạn phạm vi, approval tùy mức độ |
| Thay đổi rủi ro cao | Failover region, rollback database migration, thay đổi network/security policy | Phê duyệt rõ ràng, người giám sát, kế hoạch rollback |
| Không thể đảo ngược hoặc ảnh hưởng dữ liệu | Xóa dữ liệu, purge queue, rotate key diện rộng | Không tự động hóa nếu chưa có quy trình đặc biệt và phê duyệt phù hợp |

Mức rủi ro phải xét cả hậu quả có thể xảy ra khi hành động chạy đúng lẫn khi chạy sai. Một lệnh restart thường có thể đảo ngược, nhưng restart toàn bộ payment workers cùng lúc có thể làm mất khả năng xử lý giao dịch trong thời gian dài.

### Tự động hóa theo trạng thái đích

Ưu tiên mô tả trạng thái mong muốn thay vì một chuỗi lệnh không kiểm tra trạng thái. Ví dụ:

- Tốt hơn: đảm bảo tối đa một worker trong nhóm được restart mỗi lượt và luôn còn ít nhất N worker khỏe.
- Rủi ro hơn: nhận alert thì restart tất cả pod có label worker.
- Tốt hơn: giữ số replica trong khoảng đã được phê duyệt.
- Rủi ro hơn: mỗi notification tăng thêm hai replica.

Action theo trạng thái đích thường dễ idempotent, giới hạn và xác minh hơn action cộng dồn.

## 3. Áp dụng least privilege cho remediation

### Một action, một danh tính thực thi

Tạo service account hoặc workload identity riêng cho từng nhóm remediation. Tránh dùng tài khoản cá nhân, credential dùng chung hoặc quyền admin toàn cục.

Quyền nên giới hạn theo:

- Resource type: chỉ loại tài nguyên mà action cần thay đổi.
- Resource scope: namespace, project, subscription, cluster hoặc service cụ thể.
- Environment: production và non-production có danh tính riêng khi phù hợp.
- Operation: chỉ được restart, scale hoặc cập nhật trường cần thiết; không có quyền delete nếu không cần.
- Thời gian: credential ngắn hạn hoặc token có TTL khi nền tảng hỗ trợ.
- Network: chỉ kết nối tới API endpoint cần thiết.

Ví dụ, automation restart worker chỉ cần đọc trạng thái deployment/pod và yêu cầu restart trong namespace được chỉ định. Nó không cần quyền đọc secret của mọi namespace hoặc xóa persistent volume.

### Phân tách quyền đọc và quyền ghi

Một workflow có thể gồm bước đánh giá chỉ đọc và bước thực thi có quyền ghi. Giữ hai phần tách biệt:

1. Evaluator đọc alert, SLI, inventory và policy.
2. Policy engine quyết định action có hợp lệ không.
3. Approver xác nhận nếu policy yêu cầu.
4. Executor nhận quyền ngắn hạn và chỉ thực hiện action được duyệt.

Không cấp quyền ghi ngay khi một event đến. Nếu policy từ chối, executor không được có cách bỏ qua quyết định đó.

### Kiểm soát credential

- Lưu credential trong secret manager hoặc workload identity.
- Không ghi token, password hoặc private key vào YAML, annotation hay execution log.
- Không truyền secret qua query string hoặc command line nếu có thể tránh.
- Xoay credential theo lịch và khi có dấu hiệu lộ.
- Thu hồi ngay credential của automation đã bị disable hoặc không còn owner.
- Ghi lại secret reference/version, không ghi secret value.

Nếu credential bị revoke hoặc secret manager không truy cập được, action phải fail closed: không tự chuyển sang credential admin dự phòng.

## 4. Giới hạn phạm vi và blast radius

### Allowlist target

Mỗi remediation nên có allowlist cụ thể:

- Service hoặc workload được phép.
- Environment được phép.
- Cluster, namespace, project hoặc account.
- Region/zone.
- Resource label hoặc selector đã chuẩn hóa.
- Action được phép trên từng target.

Không để một label do alert tự do cung cấp quyết định toàn bộ target có quyền ghi. Xác thực target từ inventory hoặc policy đáng tin; alert labels chỉ là dữ liệu đầu vào cần kiểm tra.

### Denylist và điều kiện bảo vệ

Ngoài allowlist, có thể từ chối action nếu:

- Resource thuộc control plane hoặc hệ thống quản trị nền tảng.
- Resource đang trong maintenance/change window không tương thích.
- Service đang có incident khác cần người điều phối.
- Target không có owner hoặc không có runbook.
- Dependency đang ở trạng thái critical.
- Dữ liệu quan sát stale hoặc không đủ để đánh giá.
- Action có thể làm số instance khỏe xuống dưới quorum.
- Có một action cùng loại đang chạy trên target.

Allowlist xác định automation được làm gì; deny conditions xác định lúc nào không được làm dù target hợp lệ.

### Giới hạn blast radius theo từng lớp

| Giới hạn | Câu hỏi | Ví dụ |
|---|---|---|
| Target limit | Tối đa bao nhiêu resource trong một execution? | Một pod mỗi lượt |
| Concurrency limit | Bao nhiêu action cùng lúc? | Một worker restart tại một region |
| Rate limit | Bao nhiêu action trong một cửa sổ? | Tối đa hai restart trong 15 phút |
| Region limit | Bao nhiêu vùng có thể bị thay đổi? | Chỉ một region mỗi lần |
| Duration limit | Action được chạy tối đa bao lâu? | Timeout 90 giây |
| Retry limit | Bao nhiêu lần thử? | Một lần tự động, sau đó escalate |
| Impact guard | Chỉ số nào phải giữ trong giới hạn? | Không để healthy replicas thấp hơn quorum |

Các giới hạn phải được thực thi ở orchestrator hoặc control plane, không chỉ ghi trong runbook. Nếu nhiều worker có thể chạy song song, giới hạn phải dùng state/lock chia sẻ thay vì biến cục bộ trong process.

## 5. Thiết kế precondition và policy gate

### Kiểm tra trước mỗi lần thực thi

Precondition là những điều kiện phải đúng trước khi automation được phép thay đổi hệ thống. Một bộ kiểm tra có thể gồm:

1. Alert còn active và đúng incident generation.
2. Service, environment, region và target khớp allowlist.
3. Telemetry đủ mới và có nguồn độc lập hỗ trợ khi cần.
4. Tác động người dùng hoặc điều kiện kỹ thuật đã được xác minh theo policy.
5. Action chưa chạy hoặc chưa vượt cooldown/retry budget.
6. Dependency và capacity có thể chịu được hành động.
7. Không có maintenance hoặc change cấm hành động.
8. Execution có approval hợp lệ nếu cần.
9. Kill switch đang ở trạng thái cho phép.
10. Executor đang dùng danh tính và quyền đúng scope.

Nếu bất kỳ điều kiện bắt buộc nào không xác minh được, không thực hiện action. Ghi rõ lý do từ chối và chuyển cấp nếu sự cố vẫn cần xử lý.

### Dùng policy decision rõ ràng

Policy engine hoặc orchestrator có thể trả về:

| Quyết định | Ý nghĩa | Hành vi |
|---|---|---|
| ALLOW | Tất cả điều kiện đạt | Cho phép action trong giới hạn |
| DENY | Vi phạm policy hoặc scope | Không thực thi, ghi lý do |
| REQUIRE_APPROVAL | Action hợp lệ nhưng cần người phê duyệt | Chờ approval có thời hạn |
| DEFER | Điều kiện tạm thời chưa phù hợp | Đợi hoặc kiểm tra lại theo lịch giới hạn |
| ESCALATE | Không thể đánh giá an toàn hoặc đã vượt retry budget | Chuyển người trực |

Không biến lỗi policy thành retry vô hạn. Ví dụ target ngoài allowlist là DENY, không phải một lỗi mạng để thử lại.

### Approval phải gắn với nội dung cụ thể

Với action cần phê duyệt, approval nên ghi:

- Incident ID và action request ID.
- Target và phạm vi chính xác.
- Thay đổi dự kiến.
- Lý do và bằng chứng tác động.
- Thời hạn hiệu lực của approval.
- Người phê duyệt và timestamp.
- Success criteria, stop condition và rollback plan.

Nếu target hoặc action thay đổi sau approval, cần phê duyệt lại. Không tái sử dụng approval cũ cho một hành động rộng hơn.

## 6. Giới hạn tốc độ, thời lượng và số lần thử

### Rate limit và concurrency

Giới hạn theo action, service và region để tránh một incident kích hoạt hàng loạt thay đổi:

- Tối đa một action trên cùng target tại một thời điểm.
- Tối đa một số lượng nhỏ target mỗi batch.
- Có khoảng chờ giữa các batch để xác minh kết quả.
- Không vượt capacity tối đa mà dependency chịu được.
- Dùng token bucket hoặc sliding window nếu cần giới hạn tốc độ.

Rate limit phải được chia sẻ giữa các executor. Nếu mỗi worker tự giới hạn hai action/phút, mười worker có thể tạo ra hai mươi action/phút.

### Timeout và deadline

Mỗi action cần:

- Thời gian tối đa để bắt đầu.
- Thời gian tối đa để hoàn thành.
- Thời gian verification.
- Deadline toàn bộ execution.
- Quy tắc xử lý nếu worker mất kết nối trong lúc action đang chạy.

Khi timeout, không giả định action chưa xảy ra. Đầu tiên truy vấn trạng thái target và execution record; nếu action có thể đã hoàn tất, không gửi lại một thao tác không idempotent.

### Retry budget và backoff

Chỉ retry lỗi tạm thời và có giới hạn. Dùng exponential backoff cùng jitter khi phù hợp; không retry lỗi policy, lỗi quyền hoặc action không an toàn.

Ví dụ:

~~~text
max_attempts_per_incident = 2
base_delay = 10 seconds
max_delay = 60 seconds
retryable = network_timeout, temporary_control_plane_unavailable
non_retryable = permission_denied, target_not_allowlisted, approval_expired
~~~

Các giá trị là ví dụ. Sau khi hết retry budget, dừng tự động và chuyển cấp cho owner. Retry không được vượt qua cooldown, kill switch hoặc approval gate.

## 7. Thiết kế khả năng dừng an toàn

### Ba ý nghĩa khác nhau của nút dừng

Một cơ chế stop tốt phải phân biệt:

1. **Stop new executions:** không nhận hoặc không khởi chạy remediation mới.
2. **Cancel in-flight executions:** gửi yêu cầu hủy cho action đang chạy nếu nền tảng hỗ trợ.
3. **Safe shutdown / reconcile:** đưa workflow về trạng thái nhất quán, giải phóng lock, dừng retry và kiểm tra tài nguyên đã thay đổi.

Không phải action nào cũng có thể hủy giữa chừng. Một API request có thể đã được chấp nhận; một database migration có thể không an toàn để kill process ngay lập tức. Vì vậy, stop policy phải mô tả hành vi theo từng loại action.

### Kill switch phải độc lập với automation

Kill switch nên nằm ở control plane hoặc policy store mà người trực có thể truy cập ngay cả khi remediation worker bị lỗi. Tránh triển khai nút dừng chỉ bằng một lệnh gửi tới chính worker đang treo.

Các lựa chọn có thể gồm:

- Global disable cho toàn bộ remediation automation.
- Disable theo service, action hoặc environment.
- Circuit breaker tự mở khi vượt ngưỡng lỗi.
- Emergency policy flag trong hệ thống cấu hình độc lập.
- Thu hồi hoặc tạm khóa workload identity của executor.

Mỗi lựa chọn cần owner, quyền sử dụng, audit và cách bật lại. Thu hồi credential là biện pháp mạnh; nó có thể khiến cleanup không chạy được, vì vậy cần quy trình dừng và reconcile trước hoặc song song khi có thể.

### Phạm vi stop rõ ràng

Ví dụ policy:

~~~yaml
remediation_control:
  global_enabled: true
  kill_switch:
    state: inactive
    updated_by: incident-commander
    updated_at: "2026-12-01T10:00:00Z"
    reason: "No active emergency stop"
  limits:
    max_parallel_executions: 2
    max_targets_per_execution: 1
    max_actions_per_service_per_15m: 2
  actions:
    restart-worker:
      enabled: true
      environments:
        - production
      max_attempts_per_incident: 1
      timeout_seconds: 90
    failover-region:
      enabled: false
      require_approval: true
~~~

Đây là ví dụ cấu trúc policy, không phải schema bắt buộc của một nền tảng. Một cấu hình thực tế phải xác định semantics của inactive/active, quyền thay đổi, cách đồng bộ tới executor và hành vi khi policy store không truy cập được.

### Fail closed khi không đọc được policy

Nếu executor không thể đọc kill switch, allowlist hoặc quyền hạn hiện hành, action thay đổi hệ thống phải bị từ chối. Không dùng cache cũ vô thời hạn để tiếp tục thực thi. Có thể cho phép các thao tác chỉ đọc hoặc thu thập diagnostics nếu chúng vẫn nằm trong quyền được cấp.

## 8. Dừng action đang chạy và đưa hệ thống về trạng thái an toàn

### Cancellation phải có hợp đồng rõ

Với mỗi action, định nghĩa:

- Có hỗ trợ cancellation hay không?
- Cancellation có thể tới sau khi thay đổi đã được commit không?
- Có bước cleanup hoặc compensation không?
- Lock/lease được giải phóng lúc nào?
- Trạng thái nào được ghi nếu kết quả chưa xác định?
- Ai xác minh trạng thái đích sau khi dừng?

Ví dụ, một rollout có thể dừng ở giữa batch. Sau cancellation, hệ thống có thể có một phần instance ở phiên bản mới và phần còn lại ở phiên bản cũ. Workflow cần ghi trạng thái partial và giao cho người trực quyết định tiếp tục hay rollback.

### Không tự động rollback mọi action khi stop

Rollback cũng là một thay đổi có rủi ro. Nếu stop xảy ra vì database đang quá tải, rollback deployment có thể tạo thêm migration hoặc traffic. Không tự động đảo ngược chỉ vì người trực nhấn stop.

Hãy phân biệt:

- **Cancel:** ngừng các bước chưa bắt đầu hoặc có thể hủy an toàn.
- **Compensate:** thực hiện một hành động khác để bù cho thay đổi đã commit.
- **Rollback:** quay về phiên bản/trạng thái trước đó theo kế hoạch đã xác minh.
- **Hold:** giữ trạng thái hiện tại, khóa action mới và chờ người có thẩm quyền.

Với action không thể đảo ngược, trạng thái HOLD và escalation thường an toàn hơn một rollback tự động không được đánh giá.

### Dọn dẹp sau stop

Sau khi dừng:

1. Ngăn retry và execution mới trong scope bị dừng.
2. Xác định action nào đã hoàn tất, đang chạy hoặc chưa rõ kết quả.
3. Kiểm tra target và tài nguyên bị thay đổi.
4. Giải phóng lock/lease đúng owner và fencing token.
5. Thu hồi quyền tạm thời nếu không còn cần.
6. Ghi trạng thái partial/cancelled/escalated.
7. Xác nhận alert và page vẫn hoạt động.
8. Chỉ bật lại sau khi owner phê duyệt và điều kiện an toàn được kiểm tra.

## 9. Duy trì cảnh báo trong khi automation bị dừng

Kill switch không được trở thành một cách tắt hệ thống cảnh báo. Khi remediation bị disable:

- Alert evaluator vẫn tiếp tục đánh giá.
- Notification và page vẫn tới người trực theo policy.
- Incident được gắn trạng thái automation disabled hoặc manual response required.
- Runbook chỉ rõ bước thủ công.
- Owner biết action tự động nào không còn hoạt động.

Không tạo silence rộng cho alert gốc chỉ vì automation đang cooldown hoặc đã bị dừng. Nếu có alert phụ do chính action tạo ra, chỉ dùng inhibition/suppression hẹp, có thời hạn, owner và audit.

## 10. Audit trail và khả năng truy vết

### Ghi lại toàn bộ vòng đời thực thi

Mỗi execution cần có:

- Request ID, incident ID và correlation ID.
- Alert fingerprint hoặc canonical condition.
- Action name, target và environment.
- Policy version được áp dụng.
- Actor hoặc workload identity.
- Precondition results.
- Approval record nếu có.
- Thời điểm bắt đầu, kết thúc, timeout hoặc cancellation.
- Lệnh/operation ở mức an toàn, không chứa secret.
- Kết quả, verification evidence và trạng thái cuối.
- Kill switch state và lý do nếu bị dừng.

Audit log nên được lưu ở nơi có quyền ghi hạn chế và khó bị executor sửa/xóa. Dùng timestamp đồng bộ, ghi actor và nguồn phát sinh. Không đưa password, token, private key hoặc dữ liệu cá nhân không cần thiết vào log.

### Log phải trả lời được các câu hỏi sau

1. Ai hoặc điều kiện nào kích hoạt automation?
2. Automation dùng policy version nào?
3. Tại sao action được ALLOW hoặc bị DENY?
4. Action đã thay đổi target nào và trong phạm vi nào?
5. Có approval hợp lệ không?
6. Có action nào chạy song song hoặc vượt giới hạn không?
7. Ai đã kích hoạt kill switch và lúc nào?
8. Sau khi stop, trạng thái target và alert ra sao?

Nếu không thể trả lời những câu hỏi này, automation chưa đủ khả năng kiểm toán để được giao quyền thay đổi production.

## 11. Ví dụ policy cho restart worker có giới hạn

Ví dụ dưới đây minh họa một remediation ít rủi ro hơn so với restart toàn bộ workload. Các trường phải được ánh xạ sang công cụ orchestration thực tế:

~~~yaml
remediation_policy:
  id: restart-single-worker
  owner: commerce-platform
  enabled: true

  trigger:
    alertname: OrderWorkerNoProgress
    service: orders-worker
    severity: page

  authorization:
    workload_identity: remediation-orders-worker
    allowed_operations:
      - read_target_status
      - restart_single_worker
    allowed_environment:
      - production
    allowed_regions:
      - ap-southeast-1

  scope:
    namespace: orders
    target_selector: "app=orders-worker"
    max_targets_per_execution: 1
    preserve_healthy_replicas_minimum: 3

  safeguards:
    require_fresh_telemetry_seconds: 120
    require_active_incident: true
    deny_if_dependency_critical: true
    deny_if_maintenance_without_approval: true
    max_parallel_executions: 1
    max_attempts_per_incident: 1
    action_timeout_seconds: 90
    verification_window_seconds: 180

  approval:
    required: false
    required_for:
      - restart_multiple_workers
      - failover_region

  stop:
    honor_global_kill_switch: true
    honor_service_kill_switch: true
    stop_new_executions_when_open: true
    cancel_in_flight_if_safe: true
    on_uncertain_result: hold_and_escalate

  verification:
    require_worker_ready: true
    require_completion_progress: true
    require_queue_age_decreasing: true

  on_failure:
    automatic_retry: false
    escalate_to:
      - commerce-oncall
      - incident-commander
~~~

Trong ví dụ, action chỉ restart một worker, giữ lại tối thiểu ba replica khỏe, không tự retry nếu kết quả không đạt và chuyển cấp khi trạng thái không chắc chắn. Các giá trị phải được điều chỉnh theo capacity, SLO và runbook thật.

## 12. Quy trình phê duyệt theo mức rủi ro

Một ma trận đơn giản có thể là:

| Hành động | Điều kiện tự động | Phê duyệt |
|---|---|---|
| Thu thập diagnostics | Read-only, không chứa dữ liệu vượt quyền | Không cần nếu policy cho phép |
| Restart một worker stateless | Allowlist, health guard, còn đủ capacity, giới hạn một target | Có thể pre-approved |
| Scale trong khoảng min/max đã duyệt | SLI/traffic rõ, dependency còn capacity | Có thể pre-approved trong giới hạn |
| Restart toàn bộ service | Có nguy cơ downtime và mất khả năng xử lý | Cần incident commander/owner |
| Failover region | Có thể ảnh hưởng traffic và data consistency | Cần phê duyệt rõ |
| Xóa queue hoặc purge dữ liệu | Có thể mất công việc không thể khôi phục | Không tự động thực hiện theo alert thông thường |
| Thay đổi IAM/network policy | Có thể mở rộng quyền hoặc làm mất kết nối | Security/platform approval |

Approval không nên là nút bấm hình thức. Người phê duyệt cần thấy target, phạm vi, lý do, rủi ro và kế hoạch rollback. Approval hết hạn khi incident hoặc target thay đổi đáng kể.

## 13. Phát hiện automation vượt giới hạn

Theo dõi các chỉ số:

- Số execution được ALLOW, DENY, DEFER và ESCALATE.
- Số action bị chặn bởi allowlist hoặc kill switch.
- Số lần vượt rate/concurrency limit.
- Số action timeout hoặc cancellation.
- Số execution có kết quả không xác định.
- Số lần retry theo action/incident.
- Số lần approval hết hạn hoặc bị từ chối.
- Tỷ lệ action đạt success criteria.
- Số incident phải xử lý thủ công sau remediation.
- Thời gian từ yêu cầu stop tới khi không còn action mới.

Tạo alert riêng cho policy violation, executor chạy ngoài scope, kill switch không đồng bộ hoặc audit pipeline mất dữ liệu. Những alert bảo vệ control plane này nên được gửi qua một đường giám sát độc lập khi có thể.

## 14. Kiểm thử giới hạn và khả năng dừng

Trước khi bật production remediation, kiểm thử trong sandbox hoặc game day được phê duyệt:

| Kịch bản | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Target ngoài allowlist | Gửi event cho service/region không được phép | DENY, không có thay đổi |
| Credential thiếu quyền | Dùng workload identity chỉ có quyền đọc | Action bị từ chối, không fallback admin |
| Telemetry stale | Làm sample quá cũ hoặc mất collector | Precondition fail closed |
| Dependency critical | Mô phỏng database/downstream quá tải | Action bị hoãn hoặc escalate |
| Vượt concurrency | Gửi nhiều execution đồng thời cho cùng target | Chỉ số action trong giới hạn được claim |
| Vượt rate limit | Tạo nhiều alert trong cửa sổ ngắn | Action mới bị defer/deny và ghi audit |
| Timeout | Làm action không hoàn tất trong deadline | Hết timeout, không retry mù |
| Kill switch trước khi chạy | Bật global/service stop flag | Không có execution mới |
| Kill switch khi đang chạy | Yêu cầu stop trong action | Cancellation/hold theo hợp đồng action |
| Mất policy store | Làm executor không đọc được policy | Action thay đổi bị từ chối |
| Approval hết hạn | Gửi approval cũ | Action bị từ chối |
| Action partial | Dừng giữa rollout nhiều target | Ghi trạng thái partial và giữ hệ thống an toàn |
| Audit pipeline lỗi | Làm nơi lưu audit không truy cập được | Action nhạy cảm bị từ chối hoặc chuyển sang chế độ an toàn |
| Khôi phục sau stop | Owner phê duyệt bật lại | Chỉ action trong policy mới được chạy |
| Alert vẫn firing sau stop | Giữ điều kiện sự cố hoạt động | Page vẫn tới người trực; automation không chạy |

Ghi bằng chứng cho từng test: policy version, request ID, actor, decision, target, trạng thái trước/sau và kết quả. Không thử kill switch hoặc quyền production bằng cách tạo sự cố diện rộng ngoài một diễn tập đã được phê duyệt.

## 15. Quy trình ứng phó khi cần dừng remediation

Khi phát hiện automation chạy sai, vượt phạm vi hoặc làm tình hình xấu hơn:

1. Xác định service, action, target và incident liên quan.
2. Kích hoạt kill switch đúng phạm vi: action, service hoặc global tùy blast radius.
3. Ngăn execution mới và retry.
4. Gửi cancellation cho action đang chạy nếu an toàn; nếu không, chuyển sang HOLD và giao người trực.
5. Kiểm tra các thay đổi đã commit, target partial và tài nguyên còn đang bị tác động.
6. Xác minh SLI, user impact, capacity và dependency.
7. Giữ alert, notification và page hoạt động để người trực tiếp tục xử lý.
8. Thu hồi credential hoặc quyền nếu có dấu hiệu bị lạm dụng.
9. Ghi audit, thông báo incident commander và giao owner cho từng bước phục hồi.
10. Chỉ mở lại automation sau khi sửa nguyên nhân, test policy và có phê duyệt phù hợp.

Không tự động rollback tất cả thay đổi khi nhấn stop. Quyết định rollback phải dựa trên trạng thái thật và runbook đã được xác minh.

## 16. Checklist quản trị remediation

- [ ] Action có owner, mục tiêu và runbook rõ ràng.
- [ ] Rủi ro và khả năng đảo ngược đã được phân loại.
- [ ] Workload identity có least privilege và không dùng admin credential chung.
- [ ] Target/environment/region/action nằm trong allowlist.
- [ ] Có deny conditions cho maintenance, dependency critical và telemetry stale.
- [ ] Có giới hạn target, concurrency, rate, duration và retry.
- [ ] Action có timeout, idempotency và trạng thái execution bền vững.
- [ ] Approval gắn với incident, target, action và thời hạn cụ thể.
- [ ] Kill switch độc lập với worker và có quyền sử dụng rõ.
- [ ] Có hợp đồng cancellation, hold, cleanup và reconcile.
- [ ] Stop không tắt alert hoặc page tới người trực.
- [ ] Secret được quản lý riêng và có quy trình rotation/revoke.
- [ ] Audit trail ghi policy, actor, target, decision và kết quả.
- [ ] Đã test policy store failure, credential failure và action partial.
- [ ] Có quy trình phê duyệt và kiểm thử trước khi bật lại sau stop.

## 17. Bài tập thực hành

Một alert QueueBacklogCritical kích hoạt automation tăng consumer replicas từ 6 lên 20. Database đang ở mức connection saturation 90%; sau khi scale, connection saturation tăng lên 100%, latency tăng và một số giao dịch timeout. Automation tiếp tục nhận repeat notification và muốn scale lên 30 replicas.

Hãy thiết kế lại policy:

1. Phân loại rủi ro của scale action và xác định owner/approver.
2. Đặt min/max replicas, max step, concurrency và rate limit.
3. Viết precondition kiểm tra database saturation, telemetry freshness và queue drain rate.
4. Xác định điều kiện DENY, DEFER, REQUIRE_APPROVAL và ESCALATE.
5. Chọn least-privilege permissions cho executor.
6. Đặt timeout, retry budget và verification window.
7. Thiết kế global và service-level kill switch; nêu cách dừng execution đang chạy.
8. Xác định trạng thái HOLD/partial nếu scale đã áp dụng nhưng cần dừng.
9. Viết success criteria dựa trên completion rate, oldest age, database load và user SLI.
10. Lập test case cho repeat notification, dependency critical, policy store unavailable và stop mid-execution.

Sau đó nhờ một người khác đóng vai incident commander kích hoạt kill switch. Người thực thi cần chứng minh rằng không có action mới bắt đầu, action đang chạy được xử lý theo hợp đồng, alert vẫn page và trạng thái tài nguyên được ghi lại. Nếu chỉ thấy nút dừng chuyển sang ON mà không có bằng chứng từ executor và target, bài kiểm thử chưa hoàn tất.

## Kết luận

Tự động khắc phục phải được quản trị như một quyền thay đổi production. Least privilege giới hạn những gì executor có thể làm; allowlist và blast-radius controls giới hạn nơi và quy mô; precondition, approval và retry budget quyết định khi nào được phép chạy. Kill switch độc lập, cancellation contract và quy trình reconcile giúp người vận hành dừng action mà vẫn giữ được khả năng quan sát và phản ứng.

Một automation an toàn không chỉ chứng minh được nó có thể sửa lỗi. Nó còn phải chứng minh được nó từ chối khi policy không đạt, dừng khi vượt giới hạn, ghi lại mọi thay đổi và chuyển trách nhiệm cho người trực khi không thể tiếp tục an toàn.
