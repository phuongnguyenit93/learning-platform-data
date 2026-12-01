# Cung cấp thao tác đổi cấu hình, mở rộng và khởi động lại có giới hạn

Internal Developer Platform (IDP) không chỉ giúp developer tạo service và triển khai phiên bản mới. Khi workload đã chạy, nhóm phát triển còn cần những thao tác vận hành thường ngày: đổi cấu hình, tăng hoặc giảm dung lượng, khởi động lại process hay rollout một nhóm instance sau khi thay đổi. Nếu các thao tác này chỉ có thể thực hiện bằng ticket hoặc quyền quản trị trực tiếp trên hạ tầng, thời gian xử lý kéo dài và mỗi nhóm dễ áp dụng một quy trình khác nhau.

**Self-service operations** cho phép nhóm sở hữu thực hiện các thao tác vận hành được nền tảng công bố qua portal, CLI hoặc API. Nền tảng xác thực người yêu cầu, kiểm tra phạm vi và điều kiện an toàn, thực thi thay đổi theo giới hạn, theo dõi kết quả và lưu audit. Mục tiêu là giảm thao tác thủ công nhưng vẫn bảo vệ workload, dependency và các nhóm dùng chung hạ tầng.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, các thao tác đổi cấu hình, mở rộng và khởi động lại cần được thiết kế như những operation có hợp đồng rõ ràng. Mỗi operation phải nêu ai được thực hiện, trên tài nguyên nào, giới hạn ra sao, điều kiện nào phải đạt, khi nào cần approval và cách phục hồi nếu chỉ một phần thay đổi thành công.

## Self-service operations là một năng lực có guardrails

Một thao tác self-service không nên là một lệnh quản trị tổng quát được đưa lên portal. Nó là một hành động có phạm vi, tham số và điều kiện được định nghĩa trước. Ví dụ, developer có thể thay đổi một số giá trị cấu hình trong schema cho phép, yêu cầu tăng replicas trong khoảng được cấp, hoặc khởi động lại workload của nhóm mình với chiến lược rollout có kiểm soát.

Một operation contract cần mô tả:

- Loại tài nguyên và môi trường được phép tác động.
- Vai trò hoặc danh tính nào được gọi.
- Tham số đầu vào, kiểu dữ liệu, giá trị mặc định và giới hạn.
- Điều kiện preflight trước khi thực thi.
- Có cần dry-run, approval hoặc maintenance window không.
- Phạm vi tác động tối đa trong một lần chạy.
- Timeout, retry, concurrency và cooldown.
- Cách quan sát tiến độ, kết quả và lỗi.
- Cách rollback hoặc khôi phục khi có sự cố.
- Audit record và owner chịu trách nhiệm.

Guardrails cần được thực thi ở server và controller. Việc ẩn nút trong portal không phải là kiểm soát quyền vì client có thể gọi API trực tiếp. Mọi request phải được xác thực và kiểm tra policy ở ranh giới thực thi.

## Ba nhóm thao tác phổ biến

### Đổi cấu hình

Configuration change thay đổi cách workload hoạt động mà không nhất thiết phải tạo artifact mới. Ví dụ: thay endpoint của dependency, cập nhật feature flag hoặc mức log, thay giới hạn connection pool, thay biến môi trường không nhạy cảm, cập nhật secret reference hoặc thay tham số runtime như timeout và concurrency.

Cần phân biệt cấu hình có thể reload nóng với cấu hình yêu cầu restart. Một giá trị đổi được trong process đang chạy có thể được áp dụng nhanh; một giá trị chỉ được đọc lúc khởi động cần rollout hoặc restart. Contract phải nói rõ hành vi để developer hiểu tác động.

### Mở rộng hoặc thu hẹp

Scaling thay đổi năng lực runtime để đáp ứng tải hoặc tối ưu chi phí. Có thể thay đổi số replica của service hoặc worker, CPU và memory request/limit, worker concurrency, partition consumer, storage, connection hoặc tham số autoscaling.

Không phải mọi thông số đều có thể thay đổi online. Tăng memory của một managed database có thể cần failover; tăng số replica của worker có thể làm tải lên database phía sau tăng mạnh. IDP cần kiểm tra capacity và dependency trước khi chấp nhận.

### Khởi động lại

Restart có thể xử lý process bị treo, nạp cấu hình mới hoặc phục vụ bảo trì. Nhưng restart cũng làm gián đoạn kết nối và có thể gây mất công việc đang xử lý nếu không drain đúng cách.

Nền tảng nên cung cấp restart theo phạm vi rõ ràng: một instance cụ thể, một nhóm replica theo rolling strategy, một worker pool với drain và giới hạn concurrency, hoặc một job execution theo cơ chế retry/run mới tùy ngữ nghĩa.

Không nên cung cấp một nút restart toàn bộ production workload mà không có xác nhận phạm vi và giới hạn blast radius.

## Phân loại mức rủi ro trước khi thực thi

Không phải mọi thao tác đều có cùng tác động. Đổi log level cho service development thường có rủi ro thấp hơn thay secret production, giảm số replica của một service quan trọng hoặc restart toàn bộ worker pool.

Có thể phân loại theo môi trường, criticality và SLO, số lượng instance hoặc consumer bị tác động, khả năng gián đoạn request/message, mức nhạy cảm của cấu hình và dữ liệu, tính đảo ngược, dependency/capacity còn lại và maintenance window.

| Mức rủi ro | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Thấp | Đổi log level trong development | Owner permission, schema validation, audit |
| Trung bình | Tăng replica service nội bộ ở staging | Quota, capacity check, rate limit và health verification |
| Cao | Thay config kết nối database production | Preflight, change review, approval và rollout từng bước |
| Rất cao | Restart đồng loạt workload quan trọng hoặc thay identity production | Approval nhiều vai trò, maintenance window, blast-radius cap và giám sát trực tiếp |

Risk classification phải được tính từ metadata đáng tin cậy và policy. Caller không được tự đặt mức rủi ro thấp để bỏ qua approval. Quyền thực thi cũng cần được kiểm tra lại ngay trước lúc operation bắt đầu, vì quyền hoặc trạng thái tài nguyên có thể đã thay đổi sau lúc request được tạo.

## Operation lifecycle và trạng thái bất đồng bộ

Thay đổi cấu hình, scale hoặc restart có thể mất từ vài giây đến nhiều phút. API nên tiếp nhận yêu cầu, tạo operation record và trả về operation ID thay vì giữ kết nối HTTP mở trong toàn bộ quá trình.

| Trạng thái | Ý nghĩa |
|---|---|
| Accepted | Request hợp lệ đã được tiếp nhận |
| Validating | Đang kiểm tra schema, quyền, quota và trạng thái hiện tại |
| AwaitingApproval | Cần người có thẩm quyền phê duyệt |
| Scheduled | Đã lên lịch cho maintenance window hoặc cooldown |
| Running | Đang thực thi |
| Verifying | Đang kiểm tra health và kết quả sau thay đổi |
| Succeeded | Đạt điều kiện hoàn thành |
| PartiallySucceeded | Một phần tác động đã hoàn tất, phần còn lại cần xử lý |
| Failed | Operation thất bại |
| TimedOut | Hết deadline trước khi hoàn tất |
| Cancelled | Đã hủy theo điều kiện cho phép |
| NeedsIntervention | Cần operator hoặc owner xử lý tiếp |

Resource state và operation state phải được phân biệt. Operation scale có thể kết thúc thành công sau khi replicas đạt 4; resource vẫn tiếp tục ở trạng thái Ready và sau đó có thể trở thành Degraded. Operation restart thành công không chứng minh ứng dụng sẽ luôn khỏe mạnh về sau.

Ví dụ API:

~~~http
POST /v1/workloads/orders-api/operations
Authorization: Bearer <access-token>
Idempotency-Key: scale-orders-api-2026-12-01
Content-Type: application/json
~~~

~~~json
{
  "type": "scale",
  "target": {
    "replicas": 4
  },
  "reason": "Increase capacity for planned traffic",
  "changeReference": "CHG-2048"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-982
~~~

~~~json
{
  "operationId": "op-982",
  "status": "VALIDATING",
  "statusUrl": "/v1/operations/op-982"
}
~~~

Đây là API minh họa. Contract thực tế cần quy định schema, quyền, idempotency scope, lỗi, trạng thái cuối và thời gian lưu operation history.

## Quy trình chung trước khi thay đổi

Một thao tác an toàn cần thực hiện preflight trước khi chạm vào runtime:

1. Xác định caller, owner, workload và environment.
2. Kiểm tra quyền cho đúng operation type và resource scope.
3. Đọc trạng thái hiện tại, generation/version và các operation đang chạy.
4. Validate input theo schema và policy.
5. Kiểm tra quota, capacity, dependency và maintenance window.
6. Ước tính blast radius và tác động đến SLO.
7. Xác định có cần approval, dry-run hoặc thông báo consumer không.
8. Tạo operation record và idempotency key.
9. Thực hiện theo chiến lược đã chọn.
10. Kiểm tra health và trạng thái thực tế sau thay đổi.
11. Ghi kết quả, audit và cập nhật service catalog.
12. Nếu không đạt điều kiện, dừng rollout hoặc chạy rollback/compensation phù hợp.

### Dry-run và preview

Dry-run cho developer biết một yêu cầu sẽ thay đổi điều gì mà chưa áp dụng. Preview nên hiển thị giá trị hiện tại và mục tiêu, tài nguyên bị tác động, policy và quota, capacity còn lại, approval cần thiết, khả năng restart/failover/downtime và những điều kiện chưa đạt.

Dry-run không thể bảo đảm trạng thái sẽ giữ nguyên đến lúc thực thi. Controller phải kiểm tra lại các điều kiện quan trọng ngay trước khi áp dụng. Nếu version của resource đã thay đổi từ lúc preview, operation cần đánh giá lại hoặc trả conflict.

## Đổi cấu hình an toàn

Configuration có thể ảnh hưởng trực tiếp đến hành vi, bảo mật và tính sẵn sàng của ứng dụng. Nền tảng cần xác định trường nào developer được phép đổi, giá trị hợp lệ và cách áp dụng.

### Schema và validation

Không nên cho phép gửi một map key-value tùy ý vào runtime. Mỗi workload hoặc runtime profile nên công bố schema có kiểu dữ liệu, enum, range, default và mức nhạy cảm.

Ví dụ:

~~~yaml
configurationSchema:
  logLevel:
    type: enum
    values: [debug, info, warn, error]
    default: info
    reload: hot
  requestTimeout:
    type: duration
    min: 100ms
    max: 30s
    default: 3s
    reload: restart
  maxConnections:
    type: integer
    min: 1
    max: 200
    default: 40
    reload: restart
~~~

Đây là schema khái niệm. Nền tảng cần xác định cú pháp duration, đơn vị, kiểu dữ liệu và quy tắc tương thích. Không đưa secret value vào schema hoặc request preview; chỉ tham chiếu đến secret đã được quản lý.

Validation nên bao gồm kiểu và miền giá trị, quan hệ giữa các trường, tương thích runtime version, quyền của caller đối với từng trường, secret reference tồn tại và truy cập được, policy theo environment/data classification và giới hạn ảnh hưởng đến capacity/dependency.

### Version hóa cấu hình

Mỗi lần thay đổi nên tạo một config revision bất biến. Workload có thể khai báo revision mong muốn và controller ghi revision đã áp dụng.

~~~yaml
metadata:
  workload: orders-api
  configRevision: 12
spec:
  values:
    logLevel: info
    requestTimeout: 3s
status:
  observedConfigRevision: 12
  phase: Applied
~~~

Nếu revision mong muốn là 13 nhưng observed revision vẫn là 12, portal hiển thị Updating thay vì báo thay đổi đã hoàn tất. Revision cũ có thể được giữ để rollback theo policy.

### Hot reload và restart-required

| Kiểu áp dụng | Hành vi | Rủi ro |
|---|---|---|
| Hot reload | Process nhận config mới mà không restart | Có thể chỉ một phần instance cập nhật hoặc reload thất bại |
| Rolling restart | Thay đổi config rồi restart lần lượt từng instance | Cần capacity dư và readiness gate |
| Recreate | Dừng phiên bản cũ rồi tạo lại | Có downtime nếu không có instance thay thế |
| Scheduled apply | Chờ maintenance window | Thay đổi có độ trễ nhưng giảm tác động ngoài giờ |

Không nên gộp mọi thay đổi config thành restart toàn bộ. Nếu một trường chỉ cần reload nóng, restart có thể tạo gián đoạn không cần thiết. Ngược lại, nếu ứng dụng chỉ đọc config khi khởi động, báo Applied ngay sau khi cập nhật ConfigMap là không chính xác; cần xác minh process đã dùng revision mới.

### Rollback cấu hình

Nếu health hoặc business metric suy giảm sau khi áp dụng revision mới, nền tảng có thể khôi phục revision trước nếu tương thích. Tuy nhiên, rollback config không luôn đảo ngược side effect đã xảy ra. Một config mới có thể đã làm ứng dụng ghi dữ liệu theo format khác hoặc gọi API ngoài.

Config change cần có diff trước/sau, revision trước đó, validation và dry-run, điều kiện health để xác nhận, rollback policy/giới hạn thời gian và audit ai thay đổi cùng lý do.

## Mở rộng và thu hẹp có giới hạn

Scaling giúp workload đáp ứng tải nhưng cũng có thể làm dependency phía sau quá tải hoặc tăng chi phí. IDP cần cho developer khả năng yêu cầu scale trong một envelope được cấp, còn policy quyết định thay đổi nào được thực hiện.

### Phân biệt các chiều scaling

- **Horizontal scaling:** tăng hoặc giảm số replica, worker hoặc partition.
- **Vertical scaling:** thay đổi CPU, memory hoặc resource profile.
- **Concurrency scaling:** thay đổi số tác vụ xử lý đồng thời trong mỗi worker.
- **Storage scaling:** tăng dung lượng hoặc throughput storage khi provider hỗ trợ.
- **Autoscaling policy:** điều chỉnh tự động dựa trên metric trong giới hạn min/max.

Mỗi loại scale giải quyết bottleneck khác nhau. Tăng replica không sửa được database đang bão hòa; tăng CPU không giải quyết queue consumer bị chặn bởi network. Portal nên hiển thị metric và lý do gợi ý scale thay vì chỉ cho nhập một con số.

### Guardrails cho scaling

Một scale operation cần có min/max replicas và resource profile theo service tier, quota theo team/environment, capacity check, giới hạn tốc độ thay đổi, cooldown, concurrency cap, kiểm tra dependency/downstream capacity, budget/cost impact và approval cho production hoặc thay đổi lớn.

Ví dụ, một service development có thể tự scale từ 1 đến 5 replicas. Service production critical có thể cho phép tăng từng bước 2 replicas, yêu cầu approval khi vượt mức thường trực và không cho giảm dưới mức bảo đảm availability.

### Stabilization và scale-down

Scale-up thường cần nhanh để đáp ứng tải, trong khi scale-down cần thận trọng để tránh dao động liên tục. Autoscaler có thể dùng stabilization window để chỉ giảm sau khi metric ổn định trong một khoảng thời gian. Với worker, cần drain công việc trước khi giảm replica. Với service, cần bảo đảm replica còn lại đủ capacity và phân bố qua failure domain.

Không nên đặt cooldown quá dài khiến workload không thể phục hồi khi tải tăng; cũng không nên đặt quá ngắn khiến autoscaler dao động. Giá trị cần dựa trên thời gian khởi động workload, thời gian quan sát metric và khả năng chịu tải của dependency.

Ví dụ policy scale:

~~~yaml
scalePolicy:
  workload: orders-api
  environment: production
  replicas:
    min: 3
    max: 12
    maxStep: 2
  controls:
    cooldown: 5m
    stabilizationWindow: 10m
    maxConcurrentOperations: 1
  approval:
    requiredWhen:
      replicasAbove: 8
  dependencies:
    database:
      maxConnectionBudget: 300
~~~

Các giá trị chỉ minh họa. Policy thực tế cần tính số connection trên mỗi replica, pool size, capacity database và headroom cho rollout. Nếu 12 replicas mỗi replica mở 40 connection, database có thể nhận tới 480 connection; scale policy phải ngăn cấu hình vượt budget này.

## Khởi động lại có kiểm soát

Restart là thao tác gây gián đoạn ở cấp process hoặc instance. Cần xác định rõ restart reason, scope, chiến lược, giới hạn concurrency và điều kiện dừng.

### Restart scope

| Phạm vi | Tác động | Kiểm soát |
|---|---|---|
| Một instance | Một replica tạm ngừng | Kiểm tra còn đủ replica khỏe |
| Rolling restart | Lần lượt thay instance | Max unavailable, readiness và rollout timeout |
| Worker pool | Worker dừng nhận hoặc trả message | Drain, ACK semantics và concurrency cap |
| Toàn bộ workload | Có thể gây downtime | Approval cao, maintenance window và outage plan |
| Scheduled job | Tác động một execution | Checkpoint, idempotency và retry semantics |

### Graceful shutdown và drain

Với service, runtime nên ngừng gửi traffic mới tới instance trước khi process dừng, cho request đang chạy thời gian hoàn tất và đóng connection đúng cách. Với worker, process cần ngừng nhận message mới, hoàn tất công việc đang xử lý hoặc trả message về broker theo contract. Với job, cần checkpoint hoặc cơ chế resume nếu execution dài và hỗ trợ.

Các tham số cần công bố gồm termination grace period, drain timeout, max unavailable, readiness transition trước khi terminate, hành vi với request/message đang chạy, xử lý khi process không dừng đúng hạn và điều kiện xác minh sau restart.

Nếu liveness probe không phù hợp, restart có thể tạo vòng lặp crash. Nền tảng cần phân biệt lỗi process, dependency tạm thời và lỗi cấu hình; không nên tự động restart liên tục chỉ vì một dependency bên ngoài chậm.

### Restart budget và cooldown

Để hạn chế tác động, policy có thể giới hạn số restart được phép trong một cửa sổ thời gian, số instance được restart đồng thời và khoảng cách tối thiểu giữa hai operation.

~~~yaml
restartPolicy:
  maxUnavailable: 1
  maxConcurrentRestarts: 1
  cooldown: 15m
  operationWindow: 1h
  maxRestartsPerWindow: 2
  requireHealthyQuorum: true
  drainTimeout: 45s
~~~

Nếu workload đang Degraded hoặc không còn đủ replica khỏe, nền tảng có thể từ chối restart thêm hoặc yêu cầu approval. Restart budget cần tính cả restart do self-service, rollout và automation để tránh nhiều hệ thống độc lập cùng vượt giới hạn.

## Kiểm soát blast radius

Blast radius là phạm vi tài nguyên và người dùng có thể bị ảnh hưởng bởi một thao tác. Một thao tác scale hoặc restart được phép về mặt quyền vẫn có thể gây sự cố nếu phạm vi quá rộng.

Các biện pháp giới hạn:

- Mặc định chỉ tác động workload hoặc instance cụ thể.
- Chặn thao tác wildcard trên nhiều service nếu không có quyền chuyên biệt.
- Chia rollout thành batch nhỏ.
- Giới hạn số instance unavailable cùng lúc.
- Yêu cầu health quorum trước mỗi batch.
- Dừng tự động khi error rate, latency hoặc saturation vượt ngưỡng.
- Tách tenant và môi trường.
- Dùng maintenance window cho thay đổi có downtime.
- Có operation cancel hoặc pause khi trạng thái cho phép.
- Ghi rõ danh sách resource target trước khi chạy.

Với thao tác hàng loạt, preview cần hiển thị số workload, số replica và nhóm consumer bị ảnh hưởng. Policy có thể yêu cầu phê duyệt theo số lượng hoặc criticality thay vì chỉ theo loại operation.

## Authorization, approval và separation of duties

Quyền self-service cần được thiết kế theo action và resource scope. Vai trò developer có thể được phép đổi một số config, nhưng không có nghĩa được phép sửa mọi trường hoặc restart mọi workload production.

| Vai trò | Thao tác điển hình | Giới hạn |
|---|---|---|
| Workload developer | Đọc trạng thái, preview, đổi config được phép | Chỉ workload thuộc team và môi trường được cấp |
| Service owner | Scale, restart hoặc thay config trong envelope | Chịu trách nhiệm tác động và SLO |
| Production operator | Thực hiện thay đổi nhạy cảm hoặc can thiệp | Quyền có audit và phạm vi rõ |
| Approver | Duyệt operation vượt ngưỡng | Không tự phê duyệt thay đổi do chính mình đề xuất nếu policy cấm |
| Platform controller | Áp dụng thay đổi theo policy | Workload identity và capability tối thiểu |

RBAC xác định vai trò, còn ABAC bổ sung thuộc tính như owner, environment, criticality, operation type, target size và change window. Quyết định cần được kiểm tra ở server và ngay trước lúc thực thi.

Approval thường phù hợp với thay đổi config nhạy cảm hoặc ảnh hưởng production, scale vượt quota/budget, restart nhiều instance hoặc service critical, thao tác ngoài maintenance window, thay đổi không có rollback tự động và hành động có thể ảnh hưởng nhiều consumer.

Approval cần gắn với operation ID, resource version, tham số và target environment. Nếu request thay đổi sau khi phê duyệt, approval phải được đánh giá lại. Với thao tác khẩn cấp, break-glass cần lý do, danh tính riêng, thời hạn và hậu kiểm.

## Concurrency, idempotency và xung đột thay đổi

Hai operation cùng sửa một workload có thể xung đột. Ví dụ, một người scale lên 8 replicas trong khi autoscaler hoặc người khác scale xuống 4. Một operation restart có thể bắt đầu trong lúc rollout mới đang thay instance.

Nền tảng nên sử dụng optimistic concurrency với resource version hoặc ETag, idempotency key cho request retry, giới hạn một operation thay đổi cùng loại trên một resource tại một thời điểm, lock hoặc queue theo resource key khi cần serialize, policy precedence giữa manual scaling và autoscaler, và revalidation trạng thái ngay trước khi apply.

Ví dụ request có If-Match để bảo đảm thay đổi dựa trên revision mà client đã đọc:

~~~http
PATCH /v1/workloads/orders-api/configuration
If-Match: "config-revision-12"
Idempotency-Key: config-orders-api-13
~~~

Nếu revision hiện tại đã là 13, server trả conflict thay vì âm thầm ghi đè. Client cần đọc lại config, xem diff và gửi request mới nếu thay đổi vẫn phù hợp.

Idempotency bảo vệ việc gửi lại cùng một ý định; optimistic concurrency bảo vệ trước thay đổi đồng thời. Hai cơ chế giải quyết hai vấn đề khác nhau và thường cần kết hợp.

## Health gate sau thay đổi

Operation không nên được đánh dấu thành công chỉ vì API provider trả về 200 hoặc controller đã gửi lệnh. Cần xác minh trạng thái thực tế.

Sau config change, kiểm tra workload đã nhận đúng config revision chưa, process có reload/restart thành công không, error rate và latency có tăng không, dependency connection có hoạt động không.

Sau scale, kiểm tra replica mới đã Ready chưa, capacity và latency có cải thiện không, database/queue/downstream có bị quá tải không, autoscaler có dao động hoặc scale ngược ngay không.

Sau restart, kiểm tra instance mới đã Ready và nhận traffic chưa, worker đã kết nối broker và xử lý message chưa, restart count có tiếp tục tăng không, tổng availability và error budget có bị ảnh hưởng không.

Nếu điều kiện không đạt, operation có thể pause, rollback config, scale về mức an toàn hoặc chuyển NeedsIntervention. Không phải mọi restart đều có thể rollback; trong trường hợp đó, cần hướng dẫn phục hồi thay vì báo thành công giả.

## Rate limit, quota và maintenance window

Self-service có thể làm tăng số thao tác đồng thời, nhất là khi nhiều nhóm cùng phản ứng với một cảnh báo. Nền tảng cần điều tiết để tránh control plane và runtime bị quá tải.

Có thể áp dụng rate limit theo user/team/workload/operation type, quota số operation đang chạy, concurrency limit theo dependency hoặc cluster, cooldown giữa các lần scale/restart, maintenance window theo môi trường, giới hạn operation hàng loạt và priority cho thao tác phục hồi sự cố theo policy.

Rate limit cần trả thông tin có thể hành động, chẳng hạn thời gian có thể thử lại. Quota cần phân biệt giới hạn chính sách với capacity thực tế. Khi hết quota, người dùng cần biết cách yêu cầu tăng hạn mức hoặc chờ cửa sổ tiếp theo.

Maintenance window nên lưu timezone và phạm vi áp dụng. Với thao tác khẩn cấp, policy có thể cho phép bỏ qua window bằng break-glass, nhưng cần audit và hậu kiểm.

## Xử lý lỗi một phần và rollback

Một operation có thể tác động đến một số instance rồi thất bại ở instance khác. Ví dụ, rolling restart đã hoàn tất 2/5 replicas nhưng instance thứ ba không Ready. Hệ thống cần giữ trạng thái partial, dừng batch tiếp theo và cung cấp quyết định rõ.

Nguyên tắc xử lý:

- Lưu checkpoint và danh sách resource đã thay đổi.
- Phân loại lỗi tạm thời, lỗi policy và unknown outcome.
- Retry có giới hạn và idempotency.
- Dừng rollout khi health gate không đạt.
- Chỉ rollback những thay đổi có thể đảo ngược an toàn.
- Không tự động xóa hoặc hạ capacity nếu điều đó gây mất dữ liệu hoặc availability.
- Chuyển NeedsIntervention khi cần quyết định của owner/operator.
- Ghi lại trạng thái trước và sau từng bước.

Config revision thường có thể quay lại revision cũ nếu tương thích. Scale có thể trả về mức trước nhưng cần kiểm tra capacity và tải hiện tại. Restart không thể undo; phục hồi thường là khởi động instance khỏe, điều chỉnh rollout hoặc roll forward.

## Audit và khả năng truy vết

Mọi thao tác vận hành cần có audit record. Điều này giúp owner biết ai thay đổi cấu hình, operator điều tra sự cố và tổ chức xác minh các thay đổi production.

Một record nên chứa operation ID và idempotency key reference, caller identity/team/role, workload ID/owner/environment, operation type và reason, giá trị trước/sau hoặc config revision, target resources và phạm vi tác động, policy version/approval/change reference, thời điểm tiếp nhận/bắt đầu/kết thúc, kết quả từng bước/lỗi/rollback và correlation ID cùng liên kết logs/traces.

Không ghi secret value, token hoặc dữ liệu nhạy cảm vào audit. Với config có secret reference, chỉ lưu ID tham chiếu và thao tác rotation/binding, không lưu nội dung bí mật.

Audit cần chống sửa đổi trái phép và có retention phù hợp. Service catalog nên liên kết operation history với workload, owner, dashboard và runbook.

## Observability cho self-service operations

Nền tảng cần đo chất lượng của cả operation và kết quả workload.

| Chỉ số | Ý nghĩa |
|---|---|
| Operation success rate | Tỷ lệ thao tác hoàn tất theo loại |
| Operation duration | Thời gian từ request đến trạng thái cuối |
| Validation rejection rate | Tỷ lệ request bị từ chối và lý do |
| Approval lead time | Thời gian chờ phê duyệt |
| Partial failure rate | Tỷ lệ operation chỉ hoàn thành một phần |
| Rollback/compensation rate | Tần suất phải phục hồi thay đổi |
| Config apply latency | Thời gian từ revision được yêu cầu đến revision được quan sát |
| Scale convergence time | Thời gian đạt số replica hoặc capacity mục tiêu |
| Restart availability impact | Mức ảnh hưởng đến availability trong restart |
| Restart budget exhaustion | Số request bị chặn do vượt restart budget |
| Rate-limit response | Tần suất bị giới hạn và thời gian chờ |
| Manual intervention rate | Tỷ lệ operation cần operator can thiệp |

Log và trace cần mang operation ID xuyên suốt API, workflow, controller và runtime. Metric cần phân biệt lỗi của control plane với lỗi của workload. Ví dụ, operation API thành công nhưng app error rate tăng là một tín hiệu khác với controller không thể kết nối cluster.

Cần có cảnh báo cho operation chạy quá lâu, workload không hội tụ, restart loop, scale vượt budget, config revision không được áp dụng và operation ở NeedsIntervention quá hạn.

## Ví dụ: đổi cấu hình, scale và restart orders-api

Giả sử team-commerce cần tăng maxConnections và replicas cho orders-api trước một đợt traffic dự kiến. Họ cũng muốn restart rolling để các instance nạp config mới.

Một quy trình có kiểm soát:

1. Owner mở portal và xem config revision, replica hiện tại, CPU, latency và connection saturation.
2. Owner gửi dry-run cho config change và scale target.
3. IDP kiểm tra schema, resource version, quota, database connection budget và maintenance window.
4. Policy xác định scale trong envelope cho phép nhưng config production cần approval.
5. Approver xem diff, tác động và health baseline rồi phê duyệt operation cụ thể.
6. Controller áp dụng config revision mới; nếu trường yêu cầu restart, operation chuyển sang rolling restart.
7. Runtime drain từng instance, giữ maxUnavailable bằng 1 và chờ readiness trước batch tiếp theo.
8. Autoscaler và manual operation phối hợp theo policy precedence để tránh ghi đè nhau.
9. Sau mỗi batch, health gate kiểm tra error rate, latency, replica count và database connections.
10. Nếu metric vượt ngưỡng, rollout pause; controller dừng batch tiếp theo và owner/operator quyết định rollback config hoặc roll forward.
11. Khi hoàn tất, operation và service catalog ghi nhận config revision, replica count, approval và audit.

~~~mermaid
sequenceDiagram
    participant Dev as Service owner
    participant Portal as IDP portal/API
    participant Policy as Policy engine
    participant Approver as Approver
    participant Ctrl as Runtime controller
    participant RT as Runtime
    participant Obs as Observability

    Dev->>Portal: Preview config + scale + restart
    Portal->>Policy: Validate scope, quota, risk
    Policy-->>Portal: Preview + approval required
    Portal->>Approver: Request approval
    Approver-->>Portal: Approve operation and target revision
    Portal->>Ctrl: Submit operation
    Ctrl->>RT: Apply config revision
    Ctrl->>RT: Rolling restart (bounded batch)
    RT-->>Ctrl: Instance readiness
    RT->>Obs: Health and runtime telemetry
    Obs-->>Ctrl: Gate signals
    alt Healthy
        Ctrl-->>Portal: Operation Succeeded
    else Unhealthy
        Ctrl-->>Portal: Paused / NeedsIntervention
    end
~~~

Trong ví dụ này, config change, scale và restart có thể được gom vào một operation plan nếu chúng có dependency rõ ràng. Tuy nhiên, từng bước vẫn cần trạng thái, giới hạn và health gate riêng. Nếu scale thất bại, không nên tiếp tục restart dựa trên giả định rằng capacity mới đã sẵn sàng.

## Những sai lầm thường gặp

- **Cung cấp quyền quản trị tổng quát qua portal:** một lỗi thao tác có thể tác động nhiều workload.
- **Chỉ ẩn nút ở giao diện:** API vẫn có thể bị gọi trực tiếp nếu server không kiểm tra authorization.
- **Không có preview hoặc diff:** developer không biết thay đổi sẽ ảnh hưởng đến tài nguyên nào.
- **Không version hóa config:** khó xác định instance nào đang dùng giá trị nào và rollback ra sao.
- **Restart toàn bộ workload:** tạo downtime hoặc làm giảm capacity đột ngột.
- **Scale không kiểm tra dependency:** tăng replicas có thể làm database hoặc queue quá tải.
- **Autoscaler và thao tác thủ công ghi đè nhau:** workload dao động hoặc không đạt trạng thái mong muốn.
- **Không có cooldown hoặc operation concurrency limit:** nhiều request liên tiếp tạo thay đổi liên tục.
- **Đánh dấu thành công khi chỉ gửi lệnh:** không xác minh trạng thái runtime và health.
- **Retry thao tác không idempotent:** tạo tài nguyên hoặc thay đổi trùng khi response bị mất.
- **Không xử lý partial success:** một phần instance đã thay đổi nhưng portal chỉ báo Failed chung chung.
- **Approval không gắn với tham số cụ thể:** request có thể bị thay đổi sau khi được duyệt.
- **Không lưu audit:** không thể truy vết ai thay đổi config hoặc restart service.
- **Không có owner/runbook:** operation thất bại nhưng không có nhóm chịu trách nhiệm.

## Checklist thiết kế self-service operations

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Contract | Operation type, input schema, scope và kết quả có được công bố không? |
| Identity | Caller và owner có được xác minh ở server không? |
| Authorization | Quyền có giới hạn theo action, workload và environment không? |
| Risk | Có phân loại rủi ro theo criticality và blast radius không? |
| Preview | Có dry-run, diff và capacity estimate trước khi áp dụng không? |
| Configuration | Schema, version, hot reload/restart và rollback có rõ không? |
| Scaling | Min/max, quota, step, cooldown và dependency budget có được kiểm tra không? |
| Restart | Có drain, maxUnavailable, restart budget và health gate không? |
| Approval | Approval có gắn với operation, resource version và tham số cụ thể không? |
| Concurrency | Có idempotency, optimistic concurrency và serialize operation xung đột không? |
| Safety | Có rate limit, maintenance window và blast-radius cap không? |
| Recovery | Partial failure, rollback, compensation và NeedsIntervention có được định nghĩa không? |
| Observability | Có operation ID, status, metrics, logs và traces xuyên suốt không? |
| Audit | Có caller, before/after, policy, approval và kết quả không? |
| Experience | Developer biết vì sao bị chặn và cần làm gì tiếp theo không? |

## Kết luận

Self-service operations giúp developer chủ động vận hành workload thông qua các thao tác đổi cấu hình, mở rộng và khởi động lại được nền tảng hỗ trợ. Để an toàn, mỗi operation cần có contract, schema, quyền, giới hạn, preflight, trạng thái, health gate và audit. Thao tác production hoặc có blast radius lớn cần approval phù hợp, còn thay đổi nhỏ có thể tự phục vụ trong envelope đã được kiểm chứng.

Đội platform engineering nên cung cấp operation API, policy engine, runtime controller, preview, quota, rate limit, rollout và telemetry như các năng lực dùng chung. Khi config được version hóa, scaling tính đến dependency, restart có drain và giới hạn đồng thời, developer có thể xử lý nhu cầu vận hành nhanh hơn mà vẫn giữ được khả năng kiểm soát, phục hồi và truy vết.

