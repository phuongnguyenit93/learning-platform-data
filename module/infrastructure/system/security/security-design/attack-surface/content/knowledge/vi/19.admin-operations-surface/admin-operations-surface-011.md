# Batch trigger

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích Batch trigger và phân biệt API khởi chạy batch với API thực thi nghiệp vụ từng request.
- Xác định attack surface của bulk operation, scheduler, job queue, worker, batch runner và các hệ thống đích.
- Thiết kế authentication, authorization theo action/resource/tenant và approval cho batch có tác động lớn.
- Kiểm soát danh sách target, phạm vi, kích thước batch, thời gian chạy và quyền fan-out.
- Áp dụng idempotency, deduplication, concurrency limit, retry budget và cancellation an toàn.
- Xử lý partial failure, checkpoint, resume và compensation mà không tạo side effect trùng lặp.
- Bảo vệ payload, file import, secret, job parameter và dữ liệu trong queue/log.
- Giám sát batch trigger, job execution, privileged change và dấu hiệu lạm dụng.
- Kiểm thử Batch trigger trong phạm vi được phê duyệt và xác minh toàn bộ vòng đời job.

## 1. Batch trigger là gì?

**Batch trigger** là API, sự kiện hoặc cơ chế vận hành dùng để khởi chạy một tác vụ xử lý theo lô trên một tập hợp bản ghi, tài nguyên, tenant hoặc workload. Thay vì thực hiện một thao tác cho một đối tượng, trigger tạo một job có thể xử lý hàng trăm, hàng nghìn hoặc nhiều đối tượng theo từng batch.

Ví dụ:

- Kích hoạt tính toán báo cáo cuối ngày cho một nhóm tenant.
- Đồng bộ dữ liệu từ hệ thống nguồn sang hệ thống đích.
- Chạy lại các event bị lỗi hoặc tái lập chỉ mục search.
- Gửi thông báo theo danh sách người nhận.
- Thu hồi session hoặc credential theo một tập resource.
- Thực hiện cleanup, archive hoặc retention job.
- Chạy migration hoặc maintenance task theo namespace/region.
- Khởi chạy một đợt rollout hoặc xử lý lại dữ liệu theo partition.

Batch trigger thường chỉ tiếp nhận yêu cầu và tạo job. Worker hoặc job runner thực hiện công việc bất đồng bộ. Do đó, attack surface bao gồm cả API khởi chạy, bộ lập lịch, queue, job metadata, worker identity, dữ liệu đầu vào, hệ thống đích và chức năng cancel/retry/resume.

Batch trigger có thể tạo ra tác động lớn hơn nhiều so với một request thông thường. Một request được xác thực nhưng không kiểm tra đúng phạm vi có thể kích hoạt thao tác trên nhiều tenant hoặc tài nguyên. Một lỗi retry hoặc fan-out có thể gây tải lớn, gửi thông báo trùng lặp hoặc thay đổi trạng thái hàng loạt.

### 1.1. Batch trigger khác bulk API như thế nào?

Bulk API thường thực hiện nhiều thao tác ngay trong request hoặc trả kết quả đồng bộ. Batch trigger thường tạo job và xử lý sau đó. Một hệ thống có thể kết hợp cả hai: API nhận danh sách ID, xác thực phạm vi rồi tạo job để worker xử lý.

Điểm khác biệt quan trọng là thời điểm authorization và execution. Quyền của người gọi có thể thay đổi giữa lúc tạo job và lúc worker chạy. Hệ thống cần xác định policy được đánh giá ở thời điểm nào, quyền có được kiểm tra lại khi thực thi không và job có tiếp tục khi người khởi tạo mất quyền hay không.

### 1.2. Tác động của batch operation

- Thay đổi nhiều record hoặc resource ngoài dự kiến.
- Tạo lượng lớn email, notification, payment hoặc webhook.
- Làm cạn worker, queue, database connection hoặc API quota.
- Trộn dữ liệu giữa tenant hoặc môi trường.
- Lặp side effect khi retry hoặc resume.
- Xóa, archive hoặc export dữ liệu với phạm vi quá rộng.
- Tạo đường thực thi đặc quyền thông qua scheduler hoặc job runner.
- Làm khó điều tra nếu không lưu actor, target và kết quả từng phần.

## 2. Batch trigger flow và trust boundary

Một kiến trúc điển hình:

~~~text
Operator / Application / Scheduler
              |
              v
       Batch Trigger API
              |
      Authentication + Policy
              |
      Validate scope + approval
              |
              v
        Job record / Queue
              |
              v
       Batch orchestrator
              |
       +------+------+
       |             |
       v             v
    Worker A      Worker B
       |             |
       +------+------+
              |
              v
       Target services/data
              |
              v
       Results + audit trail
~~~

### 2.1. Ranh giới cần bảo vệ

- Human operator, client service và scheduler.
- API gateway và Batch trigger endpoint.
- Identity provider, authorization và approval service.
- Job store, queue, event bus và scheduler metadata.
- Orchestrator và worker runtime.
- Worker tới database, cloud API hoặc downstream service.
- Kết quả job, log, export và dashboard.
- Cancel, retry, resume và redrive interface.

Mỗi ranh giới cần xác định principal, quyền, dữ liệu, network path và audit. Không mặc định worker có cùng quyền với người đã tạo job.

### 2.2. Threat modeling

Với mỗi trigger, trả lời:

- Ai có thể khởi chạy job?
- Có thể chọn tenant, resource, region hoặc environment nào?
- Danh sách target được xác minh từ đâu?
- Job có thể tác động tối đa bao nhiêu đối tượng?
- Hành động có cần approval hoặc change window không?
- Job chạy bằng identity nào?
- Quyền được kiểm tra lúc tạo hay lúc thực thi?
- Có thể tạo job trùng hoặc chạy đồng thời không?
- Nếu job lỗi giữa chừng, resume sẽ tiếp tục từ đâu?
- Ai có thể xem output, cancel, retry hoặc xóa job?

### 2.3. Tài sản cần bảo vệ

- Batch trigger API và policy.
- Job definition, payload và parameter.
- Queue, scheduler, checkpoint và job metadata.
- Worker image, runtime identity và secret.
- Target data/resource và downstream service.
- Approval record, execution log và audit evidence.
- Availability, quota và tính toàn vẹn của kết quả.

## 3. Inventory batch trigger và job type

Không phải mọi batch job đều có mức rủi ro giống nhau. Cần kiểm kê từng trigger và phân loại theo hành động, phạm vi và khả năng đảo ngược.

### 3.1. Nhóm batch job

| Nhóm | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Read/aggregate | Báo cáo, thống kê, reconciliation | Lộ dữ liệu, query quá tải |
| Data transform | ETL, normalize, reindex | Sai mapping, dữ liệu sai |
| Notification | Email, SMS, webhook | Spam, duplicate, lộ recipient |
| State change | Update status, assign owner | Thay đổi hàng loạt ngoài quyền |
| Destructive | Purge, delete, archive | Mất dữ liệu, khó phục hồi |
| Security action | Revoke token, rotate key | Gián đoạn dịch vụ, mất quyền |
| Infrastructure | Restart, scale, rollout | Availability và blast radius |
| Recovery | Retry, replay, backfill | Side effect trùng, tải tăng đột biến |

### 3.2. Inventory tối thiểu

Với mỗi batch trigger, ghi:

- API method/path hoặc event name.
- Job type, version và owner.
- Actor, service principal và scheduler identity.
- Allowed target resource và tenant scope.
- Maximum batch size và fan-out.
- Execution window, timeout và concurrency.
- Retry, checkpoint, idempotency và cancellation behavior.
- Approval requirement và change reference.
- Worker image, secret và downstream dependency.
- Output location, retention và access policy.
- Audit event, alert và runbook.

### 3.3. Phát hiện trigger ẩn

Batch có thể được khởi chạy bởi cron, event rule, webhook, message consumer, admin dashboard hoặc script nội bộ. Kiểm kê cả trigger không đi qua public API. Một scheduler có quyền production vẫn là principal đặc quyền dù không có người tương tác.

## 4. Authentication cho người và automation

Batch trigger thường được gọi bởi operator, service hoặc scheduler. Mỗi caller cần identity riêng.

### 4.1. Human operator

- Dùng identity provider tập trung.
- Yêu cầu MFA phù hợp với impact.
- Dùng step-up authentication cho destructive hoặc cross-tenant job.
- Session có lifetime và revocation policy.
- Gắn actor với request và approval.
- Không dùng tài khoản dùng chung cho vận hành.

### 4.2. Service và scheduler identity

Mỗi scheduler hoặc service chỉ được phép gọi các job type cần thiết. Không dùng token admin chung cho mọi cron job. Ưu tiên workload identity hoặc credential ngắn hạn; ràng buộc issuer, subject, audience và environment.

### 4.3. Token validation

Kiểm tra issuer, signature, audience, expiry, scope và principal. Không tin role hoặc tenant header do client gửi nếu gateway chưa xác minh và ràng buộc. Token của staging không được chấp nhận cho production.

### 4.4. Identity của worker

Worker có identity riêng để truy cập target service. Nó không nên kế thừa toàn bộ quyền của operator. Cấp quyền theo job type, resource scope và thời gian; nếu worker xử lý nhiều tenant, cần kiểm soát tenant context rõ ràng.

## 5. Authorization theo action, resource và tenant

Batch trigger cần authorization ở nhiều cấp.

### 5.1. Action-level authorization

Một principal có thể được phép chạy báo cáo nhưng không được phép purge dữ liệu. Role cần phân biệt job type và hành động thực tế, không chỉ quyền chung như `operator`.

### 5.2. Resource-level authorization

Kiểm tra quyền trên từng resource hoặc tập resource được yêu cầu. Không chỉ xác thực quyền với endpoint rồi tin danh sách ID do client gửi. Một request có thể chứa ID thuộc nhiều project hoặc tenant khác nhau.

### 5.3. Tenant isolation

Tenant context phải đến từ identity hoặc server-side context đáng tin cậy. Không lấy tenant ID trong request làm bằng chứng quyền. Với batch đa tenant, cần một policy đặc biệt, owner và approval rõ ràng.

### 5.4. Authorization lúc tạo và lúc chạy

Có hai cách tiếp cận chính:

- **Snapshot authorization:** ghi lại quyền và phạm vi đã được phê duyệt khi tạo job. Cần bảo đảm snapshot không thể bị sửa và có expiry.
- **Execution-time authorization:** worker kiểm tra lại quyền khi thực thi. Điều này phản ánh thay đổi quyền mới nhất nhưng có thể khiến job chỉ hoàn tất một phần nếu quyền bị thu hồi giữa chừng.

Một số hệ thống kết hợp cả hai: kiểm tra và approval lúc tạo, sau đó kiểm tra lại các điều kiện quan trọng ở thời điểm chạy. Cần định nghĩa rõ behavior khi quyền thay đổi.

### 5.5. Deny by default

Job type mới, resource mới hoặc tenant mới không tự động được phép. Mặc định từ chối và yêu cầu policy cụ thể.

## 6. Target selection và phạm vi batch

Sai phạm vi là một trong những nguyên nhân nguy hiểm nhất của batch operation.

### 6.1. Không tin danh sách target từ client

Client có thể gửi danh sách ID, filter, query hoặc file import. Server cần xác minh từng target hoặc dùng một selector được giới hạn theo policy. Không để một filter tùy ý quyết định resource ngoài scope.

### 6.2. Canonicalize target

Trước khi tạo job:

- Resolve ID sang resource có thẩm quyền.
- Kiểm tra account/project/region/environment.
- Kiểm tra tenant và owner.
- Loại bỏ duplicate theo quy tắc rõ.
- Kiểm tra resource đã xóa hoặc đổi trạng thái.
- Xác định số lượng target thực tế.
- Lưu snapshot hoặc query criteria đã canonicalize.

Không chỉ dựa vào tên hiển thị hoặc tag do người gọi có thể tự sửa.

### 6.3. Maximum scope

Đặt giới hạn tối đa theo job type, principal, tenant và environment. Job vượt ngưỡng cần chia nhỏ, approval bổ sung hoặc quy trình riêng. Không cho phép giá trị “all” hoặc wildcard nếu không có guardrail đặc biệt.

### 6.4. Preview và dry run

Cung cấp preview gồm số lượng, phạm vi và tác động dự kiến trước khi thực thi. Dry run phải dùng cùng target resolution và policy logic như execution. Kết quả preview cần có thời hạn; nếu tài nguyên thay đổi trước khi chạy, cần xác minh lại.

### 6.5. Snapshot versus dynamic selection

Danh sách target có thể được chụp tại thời điểm tạo job hoặc query lại khi worker chạy. Snapshot giúp xác định chính xác phạm vi đã duyệt; dynamic selection có thể bao gồm resource mới xuất hiện sau approval. Với hành động rủi ro cao, ưu tiên phạm vi bất biến hoặc yêu cầu re-approval nếu kết quả thay đổi.

## 7. Input validation và job definition

Batch request thường có nhiều tham số và có thể ảnh hưởng lớn tới execution.

### 7.1. Schema validation

- Validate job type và version.
- Kiểm tra kiểu, range, enum và format.
- Giới hạn payload size, số target và độ sâu object.
- Reject field không hỗ trợ.
- Không bind request trực tiếp vào internal job model.
- Chuẩn hóa timezone, timestamp và duration.
- Xác minh file/import format nếu có.

### 7.2. Job template allowlist

Nếu API nhận tên job hoặc task, chọn từ registry phía server. Không cho client truyền tên executable, container image, shell command, module hoặc plugin tùy ý.

### 7.3. Parameter injection

Không ghép input vào shell, SQL, template hoặc query expression. Dùng argument binding và parameterized API. Với identifier như table, column, namespace hoặc operation, dùng allowlist và kiểm tra quyền.

### 7.4. Versioned job schema

Gắn schema version với job. Worker chỉ xử lý version đã hỗ trợ. Khi deploy worker mới, cần compatibility window hoặc migration strategy cho job đang nằm trong queue.

### 7.5. Immutable job specification

Sau khi job được phê duyệt và enqueue, action, target, parameter và approval reference không nên bị sửa tùy ý. Nếu cần thay đổi, tạo job mới hoặc version mới có audit và authorization tương ứng.

## 8. Approval và privileged batch workflow

Batch có thể ảnh hưởng hàng loạt tài nguyên, vì vậy một số job cần approval hoặc separation of duties.

### 8.1. Khi nào cần approval?

Cân nhắc approval cho:

- Production hoặc cross-region operation.
- Cross-tenant batch.
- Export dữ liệu nhạy cảm.
- Delete, purge, archive hoặc overwrite.
- Credential revocation/rotation diện rộng.
- Notification tới số lượng người nhận lớn.
- Job vượt ngưỡng target hoặc cost.
- Thay đổi security policy hoặc infrastructure.

### 8.2. Approval phải gắn với nội dung cụ thể

Approval cần gắn với:

- Actor yêu cầu.
- Job type và version.
- Target scope hoặc snapshot hash.
- Parameter và số lượng target.
- Environment và thời hạn.
- Lý do, ticket hoặc incident reference.
- Approver và thời điểm.

Nếu payload, target hoặc tham số thay đổi, approval cũ không tự động áp dụng.

### 8.3. Separation of duties

Với job tác động lớn, người tạo không nên tự duyệt. Có thể yêu cầu hai approver hoặc hai principal độc lập. Không để cùng một automation token vừa tạo vừa tự phê duyệt job.

### 8.4. Emergency batch

Emergency operation cần quy trình break-glass riêng, scope nhỏ nhất, thời hạn ngắn, alert tức thời và review sau sự kiện. Khẩn cấp không phải lý do để bỏ audit.

## 9. Job queue, scheduler và orchestrator

Sau khi trigger được chấp nhận, job thường đi qua queue hoặc scheduler. Những thành phần này cần được bảo vệ như control plane.

### 9.1. Queue access

- Producer chỉ publish job type được phép.
- Worker chỉ consume queue phù hợp.
- Operator read, cancel và retry có quyền riêng.
- Không cho service thông thường sửa job message.
- Bảo vệ dead-letter queue và retry queue.
- Dùng TLS và encryption at rest khi broker hỗ trợ.
- Kiểm soát cross-account/namespace access.

### 9.2. Scheduler

Scheduler có thể khởi chạy job theo cron, event hoặc lịch một lần. Bảo vệ quyền tạo/sửa schedule, timezone, recurrence và target. Một schedule bị sửa trái phép có thể tạo job liên tục hoặc ngoài change window.

### 9.3. Orchestrator

Orchestrator quản lý dependency, fan-out, checkpoint và trạng thái. Cần RBAC, network isolation, versioned workflow definition và audit. Không expose management API hoặc dashboard rộng hơn nhu cầu.

### 9.4. Job message integrity

Job payload cần được tạo bởi API/orchestrator đáng tin và không thể sửa bởi producer ngoài policy. Nếu message đi qua nhiều broker hoặc account, xác minh nguồn, schema và correlation. Không coi metadata do producer tự khai là actor đã xác thực.

## 10. Fan-out, concurrency và quota

Fan-out chia một job thành nhiều task hoặc request. Đây là cơ chế hữu ích nhưng có thể khuếch đại tải và tác động.

### 10.1. Fan-out budget

Đặt giới hạn:

- Tổng số target mỗi job.
- Số task đồng thời.
- Request rate tới downstream.
- Số job active theo principal/tenant.
- Tổng CPU/memory và thời gian worker.
- Tổng dữ liệu đọc/ghi hoặc export.
- Số retry và tổng retry duration.

### 10.2. Tenant fairness

Một tenant không nên chiếm toàn bộ worker pool hoặc queue capacity. Dùng quota, fair scheduling, per-tenant concurrency và backpressure.

### 10.3. Downstream protection

Batch cần tôn trọng rate limit và capacity của hệ thống đích. Dùng token bucket, adaptive concurrency hoặc batch size phù hợp. Tránh tạo retry storm khi downstream đã quá tải.

### 10.4. Cost control

Một job đọc hàng triệu record hoặc gọi API bên ngoài có thể tạo chi phí lớn. Ước lượng cost trước khi chạy với job nặng; giới hạn thời gian, số record và output size. Cảnh báo khi vượt budget.

## 11. Idempotency, deduplication và exactly-once assumptions

Batch job thường chạy qua nhiều worker và có thể bị retry sau crash hoặc timeout. Không nên giả định mỗi task chỉ thực hiện đúng một lần.

### 11.1. Idempotency key

Dùng key ổn định theo job, target và operation. Server lưu trạng thái để retry không tạo side effect trùng. Key cần có scope theo principal/tenant và retention phù hợp.

### 11.2. Deduplication

Queue có thể giao message nhiều lần. Worker cần kiểm tra task đã hoàn tất hay chưa trước khi thực hiện side effect. Deduplication store cần atomic operation và không được chia sẻ sai tenant.

### 11.3. Exactly-once

“Exactly-once” thường phụ thuộc phạm vi transaction và semantics của broker/consumer. Một message được xử lý một lần trong broker không tự bảo đảm external API, email hoặc database side effect chỉ xảy ra một lần. Thiết kế dựa trên idempotency và reconciliation thay vì giả định delivery guarantee bao phủ mọi hệ thống.

### 11.4. Side-effect boundary

Tách bước chuẩn bị, ghi nhận intent và commit side effect khi có thể. Với payment, notification hoặc provisioning, dùng idempotency key ở hệ thống đích nếu hỗ trợ.

## 12. Partial failure, checkpoint và resume

Batch thường xử lý nhiều target. Một phần thành công và phần khác thất bại là trạng thái bình thường cần được mô hình hóa.

### 12.1. Trạng thái theo item

Lưu kết quả từng target: pending, running, succeeded, failed, skipped hoặc cancelled. Không chỉ lưu một trạng thái chung cho cả job.

### 12.2. Checkpoint

Checkpoint cần ghi vị trí hoặc tập task đã hoàn thành một cách bền vững. Khi worker restart, chỉ tiếp tục phần chưa hoàn tất theo semantics đã xác định. Bảo vệ checkpoint khỏi sửa trái phép.

### 12.3. Resume

Trước resume:

- Xác minh job và target scope.
- Xác định item đã có side effect.
- Kiểm tra quyền hiện tại và approval còn hiệu lực.
- Xác minh dependency đã phục hồi.
- Chọn retryable item.
- Giới hạn concurrency và batch size.
- Ghi actor, lý do và thời điểm resume.

### 12.4. Compensation

Không phải mọi thao tác đều rollback được. Với workflow nhiều bước, có thể cần compensating action như hủy reservation hoặc đánh dấu giao dịch cần xử lý. Compensation phải có policy riêng và không tự động giả định có thể đảo ngược mọi side effect.

## 13. Retry, cancellation và timeout

### 13.1. Retry policy

Phân biệt transient failure với permanent failure. Dùng exponential backoff, jitter, retry budget và giới hạn tổng thời gian. Không retry vô hạn validation error hoặc authorization denial.

### 13.2. Cancellation

Cancel có thể ngăn task chưa chạy nhưng không thể đảo ngược task đã hoàn tất. API cần trả trạng thái cancellation chính xác và hỗ trợ graceful stop. Worker phải kiểm tra cancellation giữa các batch hoặc tại checkpoint an toàn.

### 13.3. Timeout

Đặt timeout cho toàn job, từng task và từng downstream call. Timeout ở client không có nghĩa job đã dừng; API cần cung cấp trạng thái và cơ chế truy vấn job ID.

### 13.4. Retry sau kết quả không rõ

Nếu worker mất kết nối sau khi hệ thống đích đã commit nhưng trước khi ghi checkpoint, kết quả có thể không rõ. Dùng idempotency và reconciliation trước khi thực hiện lại.

## 14. Scheduling, recurrence và time boundary

Scheduled batch có thể chạy ngoài giờ, lặp không mong muốn hoặc bị thay đổi lịch trái phép.

### 14.1. Schedule validation

- Validate cron expression và timezone.
- Giới hạn recurrence và ngày hết hạn.
- Kiểm tra job type và target scope.
- Giới hạn số schedule active.
- Ghi owner và mục đích.
- Review thay đổi schedule production.

### 14.2. Timezone và daylight saving

Xác định timezone rõ ràng; không dựa vào timezone mặc định của worker. Với hệ thống đa vùng, ghi timestamp theo chuẩn nhất quán và hiển thị local time rõ ràng.

### 14.3. Duplicate schedule

Một job có thể được kích hoạt đồng thời bởi scheduler, event và operator. Dùng deduplication key theo schedule window và job scope. Không giả định cron scheduler luôn chỉ phát một lần.

### 14.4. Change window

Với maintenance hoặc production batch, kiểm tra change freeze, business window và dependency. Schedule cần bị vô hiệu hóa hoặc cập nhật khi resource owner hoặc policy thay đổi.

## 15. Payload, file import và data privacy

Batch trigger có thể nhận payload lớn hoặc tham chiếu tới file chứa hàng loạt record.

### 15.1. Data minimization

Chỉ gửi field cần thiết. Tránh nhúng password, token, private key hoặc dữ liệu cá nhân đầy đủ vào job payload. Ưu tiên reference tới object được kiểm soát và worker lấy dữ liệu qua identity riêng.

### 15.2. File import

Nếu trigger nhận CSV, JSON, spreadsheet hoặc archive:

- Kiểm tra format và schema.
- Giới hạn file size, row count và column count.
- Validate encoding, delimiter, formula và nested structure.
- Không tin filename, extension hoặc MIME do client gửi.
- Quét và phân tích file trong môi trường phù hợp.
- Lưu file trong quarantine/private storage.
- Kiểm tra tenant và owner của từng record.
- Không thực thi macro, formula hoặc embedded content.

### 15.3. Job payload encryption

Dùng TLS cho API/broker và encryption at rest cho job store khi phù hợp. Giới hạn ai có thể peek hoặc export payload. Encryption không thay thế authorization sau khi worker nhận plaintext.

### 15.4. Retention

Job payload, result và error detail có thể chứa dữ liệu nhạy cảm. Đặt retention, redaction và deletion policy. Không lưu payload vô hạn chỉ để thuận tiện debug.

## 16. Worker isolation và execution security

Worker thực thi job có thể có quyền đọc/ghi nhiều tài nguyên. Cần harden runtime và giới hạn blast radius.

### 16.1. Identity theo job type

Tách worker identity theo loại tác vụ và môi trường. Worker gửi email không cần quyền xóa database; worker export không cần quyền thay đổi network policy.

### 16.2. Runtime isolation

- Chạy non-root khi có thể.
- Giới hạn filesystem và writable path.
- Drop capability không cần.
- Dùng container/image được phê duyệt.
- Giới hạn CPU, memory, process và thời gian.
- Không mount host path, Docker socket hoặc secret không cần.
- Tách worker production khỏi job untrusted.

### 16.3. Network egress

Worker chỉ kết nối tới downstream cần thiết. Hạn chế truy cập metadata endpoint, control plane và mạng nội bộ không liên quan. Dùng egress allowlist hoặc private endpoint theo kiến trúc.

### 16.4. Dynamic code và plugin

Không cho job payload chọn code, script, plugin hoặc image tùy ý. Dùng registry job type và artifact đã ký/được phê duyệt. Nếu hỗ trợ user-defined task, cần sandbox và threat model riêng.

## 17. Observability, audit và job result

### 17.1. Audit event

Ghi:

- Actor và principal.
- Trigger source: API, scheduler, event hay manual.
- Job ID, job type và version.
- Target scope, tenant và environment.
- Approval/change reference.
- Payload hash hoặc reference, không nhất thiết lưu payload.
- Thời điểm tạo, start, finish, cancel và resume.
- Worker identity và artifact version.
- Số item thành công/thất bại/skipped.
- Retry, checkpoint và kết quả cuối.

### 17.2. Không log secret hoặc dữ liệu đầy đủ

Redact token, password, PII và payload không cần thiết. Job error có thể chứa connection string, request body hoặc record. Không trả raw stack trace hoặc raw exception tới người gọi.

### 17.3. Monitoring

Theo dõi:

- Số job trigger theo actor/type/tenant.
- Queue depth và oldest job age.
- Job duration, failure ratio và partial failure.
- Fan-out, concurrency và downstream rate.
- Retry count và dead-letter count.
- Cancel/resume/redrive frequency.
- Resource consumption và cost.
- Schedule changes và trigger ngoài change window.

### 17.4. Alert

Cảnh báo khi batch vượt scope, job type mới được kích hoạt, số target tăng đột biến, nhiều job cùng tenant, destructive action không có approval hoặc worker identity truy cập resource ngoài baseline.

## 18. Incident response cho Batch trigger

Khi phát hiện batch bị lạm dụng hoặc chạy sai:

1. Xác định job ID, trigger actor, scheduler và worker identity.
2. Tạm dừng schedule hoặc ngăn tạo job mới nếu cần.
3. Cancel task chưa thực hiện ở checkpoint an toàn.
4. Bảo toàn audit, job metadata, payload reference và worker log đã redacted.
5. Xác định target, tenant, record và side effect đã hoàn tất.
6. Thu hồi token hoặc credential có khả năng bị lộ.
7. Kiểm tra downstream service, database, queue và external provider.
8. Đối soát duplicate, partial update và dữ liệu đã export.
9. Thực hiện compensation hoặc recovery theo runbook.
10. Xác minh job không còn tiếp tục qua retry/scheduler.
11. Sửa authorization, target selection, quota hoặc workflow.
12. Chạy lại kiểm thử trong môi trường kiểm soát và cập nhật alert.

Không xóa job record hoặc purge queue trước khi giữ đủ bằng chứng cần thiết.

## 19. Kiểm thử Batch trigger có phạm vi

Kiểm thử cần xác định API, job type, tenant, environment, target dataset, worker và giới hạn tải. Dùng dữ liệu thử nghiệm; không tạo batch lớn, gửi thông báo thật hoặc thực hiện destructive action trên production ngoài kế hoạch được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Authentication | Caller thiếu/sai token hoặc audience | Bị từ chối |
| Job authorization | Role không được trigger job type | Bị từ chối |
| Resource scope | Target ngoài project/tenant/environment | Bị từ chối |
| Target selection | ID trùng, không tồn tại hoặc đổi owner | Được canonicalize/loại bỏ theo policy |
| Batch size | Số target vượt ngưỡng | Bị giới hạn hoặc yêu cầu approval |
| Approval | Destructive/cross-tenant job không có approval | Không được enqueue |
| Approval binding | Target/parameter thay sau khi duyệt | Approval mất hiệu lực |
| Job integrity | Sửa job spec sau enqueue | Bị phát hiện hoặc không thể sửa |
| Queue ACL | Principal không được consume/peek | Bị từ chối |
| Worker identity | Worker gọi service ngoài scope | Bị chặn |
| Idempotency | Gửi lại cùng trigger | Không tạo side effect trùng |
| Concurrency | Nhiều batch chạy đồng thời | Quota/fairness được áp dụng |
| Retry | Lỗi transient và permanent | Retry đúng policy |
| Partial failure | Một phần target lỗi | Trạng thái từng item chính xác |
| Resume | Tiếp tục job sau crash | Không lặp side effect đã hoàn tất |
| Cancel | Hủy job đang chạy | Dừng tại điểm an toàn, trạng thái rõ |
| Schedule | Cron/timezone/duplicate trigger | Lịch đúng, không kích hoạt trùng |
| File import | File sai schema/size/tenant | Bị cách ly hoặc từ chối |
| Logging | Payload có PII/secret | Được redacted |
| Audit | Trigger, approve, run, cancel, resume | Actor và kết quả được truy vết |
| Abuse | Trigger spike hoặc fan-out lớn | Rate/quota/alert hoạt động |

### 19.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm job type hoặc batch trigger endpoint.
- Thay target selector, filter hoặc tenant model.
- Thay worker identity, image hoặc permission.
- Thay queue, scheduler, orchestrator hoặc retry policy.
- Thay maximum batch size, concurrency hoặc quota.
- Thay approval, break-glass hoặc change window.
- Thay file import, schema hoặc payload format.
- Thay idempotency, checkpoint, resume hoặc compensation logic.
- Thay audit, retention, monitoring hoặc alert.

Mỗi phát hiện cần gắn job type, endpoint, actor, target scope, worker identity, policy, bằng chứng và kết quả xác minh lại.

## 20. Ví dụ: Batch trigger cho việc thu hồi session hết hạn

Một nền tảng cần thu hồi session của người dùng theo chính sách bảo mật. Operations API nhận yêu cầu, tạo job và worker thực hiện revoke trên session store.

### 20.1. Thiết kế có rủi ro

- API cho caller gửi `all=true` hoặc danh sách user ID tùy ý.
- Chỉ kiểm tra role chung `operator`.
- Job runner dùng credential quản trị session store.
- Không có preview số lượng session.
- Trigger có thể gửi lặp và tạo nhiều job.
- Worker retry sau timeout mà không kiểm tra trạng thái đã revoke.
- Không lưu trạng thái từng item.
- Log chứa token/session identifier đầy đủ.

Các lỗi này có thể thu hồi session của tenant khác, tạo tải lớn hoặc làm lộ credential.

### 20.2. Thiết kế an toàn hơn

- Caller được xác thực mạnh và có quyền trên tenant/service cụ thể.
- Server resolve target theo policy, không tin tenant ID từ request.
- Job có scope snapshot, số lượng target và expiry.
- Batch vượt ngưỡng hoặc ảnh hưởng nhiều tenant cần approval.
- Job spec bất biến sau khi được phê duyệt.
- Worker identity chỉ có quyền revoke session trong phạm vi cần thiết.
- Dùng idempotency key theo session và job.
- Worker lưu trạng thái từng item và checkpoint.
- Concurrency, rate và retry budget được giới hạn.
- Audit ghi actor, target count, worker identity và kết quả; session token được redacted.

### 20.3. Luồng tham khảo

~~~text
Operator request
       |
       v
Authenticate + authorize tenant
       |
       v
Resolve session targets
       |
       v
Preview count + impact
       |
       v
Approval if threshold exceeded
       |
       v
Create immutable job + idempotency key
       |
       v
Scoped worker / bounded batches
       |
       v
Revoke + record per-item result
       |
       v
Audit + reconcile + report
~~~

### 20.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Identity | Operator MFA và scheduler identity riêng |
| API | Schema validation và job type allowlist |
| Authorization | Tenant/resource scope và action permission |
| Approval | Threshold, target snapshot và expiry |
| Queue | ACL, encryption và message integrity |
| Worker | Identity tối thiểu và runtime isolation |
| Execution | Idempotency, checkpoint, quota và cancellation |
| Operations | Audit, alert, reconciliation và incident response |

## 21. Sai lầm thường gặp

- **Chỉ xác thực quyền gọi endpoint:** không kiểm tra quyền trên từng target.
- **Tin danh sách ID hoặc tenant do client gửi:** có thể tạo cross-tenant operation.
- **Cho phép wildcard/all:** một request có thể ảnh hưởng toàn hệ thống.
- **Không preview phạm vi:** operator không thấy số lượng và tác động thực tế.
- **Approval chỉ gắn job ID:** payload hoặc target có thể bị đổi sau khi duyệt.
- **Dùng identity của operator cho worker:** quyền người gọi bị kéo dài và mở rộng.
- **Không tách scheduler identity:** lịch tự động có thể tạo job với quyền quá rộng.
- **Retry không idempotent:** side effect có thể lặp.
- **Không lưu trạng thái từng item:** khó resume và đối soát partial failure.
- **Cancel được hiểu là rollback:** task đã hoàn tất có thể không thể đảo ngược.
- **Không giới hạn fan-out:** downstream có thể quá tải.
- **Không có tenant fairness:** một tenant chiếm worker pool.
- **Tin exactly-once của broker:** external side effect vẫn có thể bị lặp.
- **Cho job chọn script/image tùy ý:** tạo đường thực thi code không kiểm soát.
- **Log payload đầy đủ:** có thể lộ PII, token và dữ liệu nghiệp vụ.
- **Không bảo vệ schedule:** trigger có thể bị sửa để chạy ngoài dự kiến.
- **Không xác minh quyền lúc thực thi:** job có thể tiếp tục sau khi quyền bị thu hồi.

## 22. Checklist rà soát Batch trigger

- [ ] Tất cả batch trigger API, scheduler, event rule và manual trigger được inventory.
- [ ] Mỗi job type có owner, purpose, version và data classification.
- [ ] Human, service và scheduler identity được tách riêng.
- [ ] Authentication kiểm tra issuer, audience, expiry và scope.
- [ ] Authorization kiểm tra action, resource, tenant và environment.
- [ ] Target được resolve/canonicalize phía server; không tin wildcard hoặc ID từ client.
- [ ] Có maximum batch size, fan-out, concurrency, runtime và cost limit.
- [ ] Preview/dry run hiển thị target count và impact.
- [ ] Approval gắn với job type, target snapshot, parameter và expiry.
- [ ] Job spec bất biến sau approval/enqueue.
- [ ] Queue, scheduler và orchestrator có ACL/RBAC và audit.
- [ ] Worker identity least privilege theo job type và target scope.
- [ ] Worker runtime, image, filesystem và egress được harden.
- [ ] Job payload được validate, giới hạn size và không chứa secret không cần thiết.
- [ ] File import có quarantine, schema validation và tenant check.
- [ ] Idempotency/deduplication bảo vệ side effect khỏi duplicate.
- [ ] Checkpoint và per-item status hỗ trợ resume/partial failure.
- [ ] Retry, timeout, cancellation và compensation có semantics rõ.
- [ ] Schedule có owner, timezone, expiry và duplicate protection.
- [ ] Job output, log và export có redaction, access control và retention.
- [ ] Có alert cho trigger spike, fan-out, backlog, retry và privileged action.
- [ ] Audit ghi actor, job, target, approval, worker và kết quả.
- [ ] Có runbook dừng job, revoke credential, reconcile và recover.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Batch trigger mở ra khả năng thực hiện tác vụ trên nhiều tài nguyên bằng một yêu cầu, vì vậy sai sót về authorization, target selection hoặc execution control có thể khuếch đại thành sự cố diện rộng. Bảo vệ cần bắt đầu từ inventory job type, identity riêng cho người và automation, kiểm tra quyền trên từng target, preview phạm vi và approval gắn với job spec bất biến. Queue, scheduler và worker phải có ACL, least privilege, quota, idempotency, checkpoint và audit. Khi partial failure, retry, cancel và resume được thiết kế rõ, tổ chức có thể vận hành batch an toàn mà vẫn kiểm soát được tác động, dữ liệu và khả năng phục hồi.

