# Phục hồi công việc sau sự cố mà không tạo trùng hoặc mất dấu tài nguyên

Một workflow của Internal Developer Platform (IDP) tạo service mới qua nhiều bước: đăng ký catalog, tạo Git repository, provision database, bind secret, triển khai workload và chạy smoke test. Trong một incident, worker bị restart sau khi cloud provider đã tạo database nhưng trước khi workflow store ghi nhận resource ID. Khi hệ thống khởi động lại, workflow vẫn ở trạng thái RUNNING và không biết provider đã thực hiện thao tác. Nếu worker chạy lại lệnh create với một request mới, nền tảng có thể tạo database thứ hai. Nếu operator đánh dấu FAILED và bỏ qua, database đầu tiên trở thành tài nguyên mồ côi, không có owner rõ ràng và có thể tiếp tục phát sinh chi phí.

Một sự cố khác làm broker mất một phần message trong khi workflow database vẫn giữ trạng thái QUEUED. Nếu chỉ replay toàn bộ queue, những message đã được consumer xử lý trước khi crash có thể chạy lại. Nếu chỉ tin vào workflow database, những side effect đã xảy ra bên ngoài có thể bị bỏ sót. Phục hồi an toàn cần khôi phục **sự thật về từng logical operation và từng tài nguyên**, sau đó tiếp tục công việc từ checkpoint có thể tin cậy.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Những workflow này thay đổi hệ thống bên ngoài như Git, cloud, Kubernetes, secrets, DNS và observability. Một transaction database không thể tự rollback side effect trên tất cả provider. Bài học này trình bày cách phục hồi workflow sau incident mà không tạo trùng hoặc mất dấu tài nguyên: đóng băng thay đổi có chọn lọc, bảo toàn bằng chứng, dùng operation identity/idempotency, resource ledger, checkpoint, reconciliation, resume/retry/compensation, fencing, replay có kiểm soát, xử lý orphan/duplicate, manual intervention, audit và kiểm thử.

Các state, schema, timeline và cấu hình trong bài là ví dụ thiết kế. Cần điều chỉnh theo provider API, transaction semantics, retention, security boundary, quota và yêu cầu của từng resource type. Không có thao tác replay hoặc retry nào an toàn chỉ vì nó được gọi là retry; độ an toàn phụ thuộc vào identity ổn định, bằng chứng side effect và khả năng đối soát.

## 1. Mục tiêu phục hồi: biết điều gì đã xảy ra trước khi tiếp tục

Sau incident, hệ thống có thể có ba loại thông tin:
- **Intent:** người dùng đã yêu cầu làm gì?
- **Recorded state:** workflow store ghi nhận đã làm đến đâu?
- **Actual side effects:** provider/runtime thực sự đã tạo, cập nhật hoặc xóa gì?

Ba loại này có thể không đồng bộ. Một workflow record QUEUED không chứng minh chưa có side effect; provider resource tồn tại không chứng minh workflow đã hoàn thành; queue message được ACK không chứng minh catalog đã reconcile.

Mục tiêu phục hồi là:
1. Bảo toàn intent và audit.
2. Ngăn worker cũ hoặc message replay tạo thêm side effect.
3. Xác định trạng thái thực tế của resource.
4. Nối mỗi resource với đúng tenant, service, environment và logical operation.
5. Tiếp tục từ bước chưa hoàn tất hoặc chuyển sang trạng thái cần xử lý.
6. Chỉ retry khi đã biết điều kiện an toàn.
7. Không xóa resource khi chưa chứng minh nó là orphan và không còn được sử dụng.
8. Xác minh postconditions trước khi báo SUCCEEDED.

### 1.1. Phân biệt recovery, retry, replay và compensation

| Hành động | Ý nghĩa | Khi dùng |
|---|---|---|
| **Recovery** | Quy trình đưa hệ thống/workflow về trạng thái nhất quán sau incident | Toàn bộ quá trình |
| **Resume** | Tiếp tục cùng logical workflow từ checkpoint hợp lệ | Các bước trước đã được xác minh |
| **Retry** | Thử lại một step/operation đã thất bại hoặc có thể thử lại | Side effect idempotent hoặc outcome đã xác định |
| **Replay** | Phát lại event/message đã lưu | Consumer cần xử lý lại theo delivery contract |
| **Reconcile** | So sánh desired state với actual state và cập nhật record/action | State không khớp hoặc outcome chưa rõ |
| **Compensation** | Thực hiện action bù để xử lý side effect đã xảy ra | Workflow không thể tiếp tục hoặc cần hoàn nguyên theo business rule |
| **Resubmit** | Tạo một logical request mới | Người dùng thực sự muốn operation mới |

Không dùng những thuật ngữ này thay thế nhau. Replay một event không nhất thiết là retry provider call; resume một workflow không nên chạy lại step đã hoàn tất; compensation không phải lúc nào cũng là xóa toàn bộ tài nguyên.

### 1.2. Nguyên tắc phục hồi

- Giữ nguyên logical operation ID xuyên suốt retries và recovery.
- Ghi intent trước khi gọi provider.
- Ghi provider operation/resource reference ngay khi có thể.
- Nếu response bị mất, đánh dấu UNKNOWN và reconcile.
- Kiểm tra state version và lease trước side effect.
- Dùng idempotency key ổn định.
- Không ACK/advance checkpoint trước khi state cần thiết được persist.
- Giữ evidence đủ lâu để điều tra và deduplicate.
- Chỉ mở lại throughput sau khi state consistency đạt điều kiện.

## 2. Phân loại incident trước khi chạy recovery

Không phải mọi sự cố đều cần replay. Trước tiên cần hiểu failure domain và phạm vi state bị ảnh hưởng.

| Incident class | Ví dụ | Nguy cơ phục hồi |
|---|---|---|
| Worker/process crash | Worker dừng giữa hai step | Step đang chạy có thể đã có side effect |
| Broker/queue outage | Message mất, duplicate hoặc offset sai | Skip/replay sai |
| Workflow database failover | State bị rollback tới recovery point cũ | Actual provider state mới hơn DB |
| Provider timeout/outage | Request được gửi nhưng response không về | Unknown outcome |
| Identity/secret outage | Worker không thể xác thực hoặc bind | Credential có thể hết hạn/đã cấp một phần |
| Region/network partition | Worker cũ vẫn hoạt động ở region khác | Split brain và concurrent actions |
| Operator error | Replay nhầm, xóa nhầm hoặc sửa state thủ công | Evidence và ownership không nhất quán |
| Schema/deployment defect | Worker version mới đọc state cũ sai | State transition hoặc payload không tương thích |
| Data corruption | Workflow/catalog record sai | Reconciliation cần nguồn authority |
| Security incident | Credential/provider account bị compromise | Phải revoke/fence trước khi tiếp tục |

### 2.1. Xác định blast radius

Thu thập:
- Khoảng thời gian bắt đầu/kết thúc.
- Provider, region, account, tenant và operation type bị ảnh hưởng.
- Worker versions và deployment changes.
- Workflow IDs, queue partitions, offsets và retry attempts.
- Database failover/restore point và replication lag.
- Resource types có side effect.
- Các hành động thủ công đã thực hiện.
- Những credentials/keys cần rotate hoặc revoke.

Đừng bắt đầu bằng việc chạy lại toàn bộ workflow. Trước hết cần biết nhóm nào có thể resume tự động, nhóm nào cần reconciliation và nhóm nào cần manual review.

## 3. Đóng băng thay đổi có chọn lọc

Trong lúc state không đáng tin, tiếp tục nhận mọi request mới sẽ làm recovery khó hơn. Nhưng dừng toàn bộ IDP cũng có thể chặn read-only và emergency actions.

### 3.1. Các mức freeze

| Mode | Hành vi | Khi dùng |
|---|---|---|
| NORMAL | Nhận và xử lý mọi operation theo policy | Không có incident |
| ADMISSION_LIMITED | Giới hạn request mới/concurrency | Provider hoặc queue đang quá tải |
| CHANGE_PAUSED | Tạm dừng side effects mới | State/ownership chưa được xác minh |
| READ_ONLY | Cho phép xem snapshot có freshness rõ | Write path unavailable |
| RECOVERY_ONLY | Chỉ cho phép reconcile, cleanup/recovery đã ủy quyền | Incident đang được khắc phục |
| EMERGENCY | Cho phép một số action khẩn cấp với kiểm soát tăng cường | Rollback/revoke/mitigation critical |

### 3.2. Không freeze tất cả capability cùng lúc

Có thể tiếp tục:
- Đọc catalog snapshot nếu quyền và freshness còn hợp lệ.
- Xem workflow history.
- Đọc runbook và incident notice.
- Chạy read-only provider inventory.
- Thu thập evidence và audit.
- Thực hiện credential revocation hoặc rollback theo emergency path đã phê duyệt.

Có thể tạm dừng:
- Provisioning mới nếu idempotency/resource ledger không tin cậy.
- Cleanup destructive khi chưa xác định ownership.
- Bulk replay.
- Deployment/promotion nếu desired state không nhất quán.
- Automation tự động sửa drift khi source of truth đang được restore.

### 3.3. Ghi lại freeze decision

Mỗi freeze cần:
- Incident ID và người ra quyết định.
- Scope: tenant, region, provider, operation.
- Mode và thời điểm bắt đầu.
- Các action còn được phép.
- Điều kiện gỡ freeze.
- Người phê duyệt/incident commander.
- Audit trail cho thay đổi mode.

Không dùng một biến maintenance chung cho mọi workflow nếu nó có thể vô tình chặn recovery action quan trọng.

## 4. Bảo toàn evidence và snapshot trước recovery

Trước khi sửa state, lưu evidence để có thể giải thích điều gì đã xảy ra.

### 4.1. Evidence cần giữ

- Workflow records và state history.
- Outbox/inbox rows.
- Queue messages, offsets, consumer group state và DLQ.
- Provider operation IDs và resource inventory.
- Audit logs và actor identity.
- Worker logs/traces, version và deployment markers.
- Lease/fencing epochs.
- Database backup/WAL recovery point.
- Catalog records và projection checkpoints.
- Manual actions và approvals.

Evidence phải được bảo vệ theo data classification; redact secret/token và hạn chế quyền truy cập.

### 4.2. Không sửa trực tiếp workflow record để làm dashboard xanh

Nếu workflow đang UNKNOWN, đừng đổi thành SUCCEEDED chỉ vì provider resource có vẻ tồn tại. Hãy lưu bằng chứng, reconcile và thực hiện transition hợp lệ với reason/source. Manual state correction phải có actor, approval, evidence reference và audit.

### 4.3. Recovery snapshot

Có thể tạo snapshot logic cho mỗi cohort:
- Incident ID.
- Workflow IDs và versions.
- Current state/step.
- Attempts và deadlines.
- Resource references.
- Last known provider observation.
- Queue/outbox status.
- Owner/tenant/environment.
- Recovery classification.

Snapshot giúp tạo recovery plan có thể review trước khi mở worker.

## 5. Logical operation identity và idempotency

Để tránh duplicate, mọi side-effecting operation cần identity ổn định.

### 5.1. Phân biệt các ID

| Identifier | Phạm vi | Ví dụ |
|---|---|---|
| Request ID | Request từ caller | req-2042 |
| Workflow/Journey ID | Logical workflow xuyên nhiều step | wf-2042 |
| Step ID | Một step trong workflow | wf-2042/provision-db |
| Attempt ID | Một lần thực thi step | attempt-03 |
| Idempotency key | Cùng một logical side effect | tenant-a/db/wf-2042 |
| Provider operation ID | Operation được provider nhận | cloud-op-8831 |
| Provider resource ID | Tài nguyên thực tế | db-71a9 |
| Event ID | Một event/message | evt-9920 |
| State version | Phiên bản state tăng đơn điệu | 17 |

Retry tạo Attempt ID mới nhưng giữ Workflow ID, Step ID và idempotency key. Resubmit có chủ đích tạo workflow mới.

### 5.2. Idempotency contract

Một operation contract cần xác định:
- Key được tạo từ logical request nào.
- Key scope: tenant, resource type, operation và environment.
- Thời hạn lưu key/dedup record.
- Hành vi khi cùng key với payload giống nhau.
- Hành vi khi cùng key nhưng payload khác nhau.
- Cách tra cứu kết quả operation đã nhận.
- Provider có hỗ trợ idempotency native không.
- Nếu không hỗ trợ, cách deterministic lookup/reconciliation.

Cùng key và cùng payload thường nên trả lại operation/result hiện có. Cùng key nhưng payload khác phải bị conflict, không âm thầm thực hiện request mới.

### 5.3. Idempotency không phải dedup ngắn hạn đơn giản

Nếu dedup record hết hạn sau 24 giờ nhưng message cũ có thể replay sau 7 ngày, duplicate vẫn xảy ra. Retention phải dài hơn maximum replay/retry horizon và được tính theo lifecycle của resource. Với resource tồn tại lâu dài, resource ledger và provider tags có thể cần giữ correlation lâu hơn dedup cache.

## 6. Checkpoint workflow trước và sau side effect

Một workflow cần persist state đủ chi tiết để biết thao tác nào đã bắt đầu, đã được provider chấp nhận và đã được xác minh.

### 6.1. Step lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> INTENT_RECORDED
    INTENT_RECORDED --> DISPATCHED
    DISPATCHED --> PROVIDER_ACCEPTED
    PROVIDER_ACCEPTED --> VERIFYING
    VERIFYING --> SUCCEEDED
    DISPATCHED --> UNKNOWN: Response lost / timeout
    PROVIDER_ACCEPTED --> UNKNOWN: Observation unavailable
    UNKNOWN --> VERIFYING: Reconciliation
    VERIFYING --> RETRYABLE_FAILED: Confirmed no side effect
    RETRYABLE_FAILED --> INTENT_RECORDED: Retry same operation
    VERIFYING --> NEEDS_ATTENTION: Ambiguous or partial state
    INTENT_RECORDED --> CANCELLED: Safe before dispatch
~~~

State names là ví dụ. Một số provider operation có thể đồng bộ và bỏ qua PROVIDER_ACCEPTED; một số operation bất đồng bộ cần poll nhiều lần.

### 6.2. Persist intent trước dispatch

Một trình tự an toàn:
1. Validate request và policy.
2. Tạo logical operation ID/idempotency key.
3. Persist step intent và desired payload/version.
4. Commit transaction.
5. Gửi provider request với cùng key/correlation nếu hỗ trợ.
6. Persist provider operation ID/response khi nhận được.
7. Poll hoặc query operation.
8. Verify postcondition.
9. Persist terminal outcome.
10. Publish event qua outbox.

Nếu worker crash ở bước 5, state cho biết request đã được dispatch nhưng outcome có thể unknown. Không gửi operation mới ngay; reconcile trước.

### 6.3. Transactional outbox/inbox

Outbox giúp state transition và event publication không bị tách rời. Inbox/dedup giúp consumer không xử lý cùng event nhiều lần. Tuy nhiên, outbox không bảo đảm external provider side effect exactly once; provider operation vẫn cần idempotency hoặc reconciliation.

## 7. Resource ledger: giữ dấu vết mọi tài nguyên được tạo

Workflow state có thể bị restore về thời điểm cũ trong khi provider đã tạo resource mới hơn. Resource ledger liên kết intent, workflow và actual resource.

### 7.1. Resource ledger record

~~~yaml
resourceLedger:
  logicalResourceKey: tenant-a/billing/staging/postgresql/primary
  tenantId: tenant-a
  serviceId: svc-billing
  environment: staging
  resourceType: postgresql
  provider: cloud-x
  region: region-a
  workflowId: wf-2042
  stepId: provision-db
  idempotencyKey: tenant-a/db/wf-2042
  providerOperationId: cloud-op-8831
  providerResourceId: db-71a9
  desiredGeneration: 12
  observedGeneration: 12
  lifecycleState: READY
  ownerTeam: team-billing
  createdAt: "2026-12-01T10:00:00Z"
  lastVerifiedAt: "2026-12-01T10:04:00Z"
~~~

Đây là schema minh họa. Không lưu credential/secret plaintext trong ledger. Các resource IDs và tenant metadata cần access control, audit và retention phù hợp.

### 7.2. Ledger cần hỗ trợ tra cứu hai chiều

- Workflow → các resources đã tạo.
- Resource → workflow/request đã tạo nó.
- Resource → tenant/service/environment/owner.
- Provider operation → logical operation.
- Logical resource key → provider resource candidates.
- Resource generation → desired/observed state.

Nếu chỉ có workflow ID nhưng không có provider resource ID, hoặc ngược lại, reconciliation sẽ khó và nguy cơ orphan tăng.

### 7.3. Ghi nhận cả resource tạm

Preview environments, temporary namespaces, short-lived databases, build artifacts và ephemeral credentials cần owner, expiry/TTL và cleanup workflow. Không bỏ qua tài nguyên tạm chỉ vì chúng không xuất hiện trong service catalog chính.

## 8. Reconcile desired state với actual provider state

Reconciliation là bước trung tâm khi workflow store, queue và provider có thể không đồng bộ.

### 8.1. Quy trình reconcile

1. Chọn cohort workflow/resource theo incident scope.
2. Đọc desired state và state version từ nguồn authority.
3. Đọc resource inventory từ provider bằng read-only API.
4. Match theo provider ID, tags, deterministic name và correlation.
5. Kiểm tra tenant, owner, region, resource type và generation.
6. Phân loại MATCHED, MISSING, ORPHAN_CANDIDATE, DUPLICATE_CANDIDATE, DRIFTED hoặc UNKNOWN.
7. Lưu evidence và observedAt.
8. Quyết định state transition hoặc manual review.
9. Chỉ thực hiện mutation sau policy/approval.
10. Verify postcondition và cập nhật ledger/catalog.

### 8.2. Match theo nhiều bằng chứng

Không match chỉ bằng tên resource vì tên có thể trùng hoặc được tái sử dụng. Kết hợp:
- Provider resource ID.
- Immutable correlation tag.
- Logical resource key.
- Tenant/account/region.
- Creation timestamp window.
- Resource type/config fingerprint.
- Attachment/network/secret binding.
- Workflow/provider operation reference.

Nếu evidence mâu thuẫn, không tự động adopt hoặc delete resource.

### 8.3. Reconciliation không phải tự động sửa mọi drift

Có ba lớp:
- **Observe:** đọc và phân loại.
- **Plan:** đề xuất state transition hoặc mutation.
- **Apply:** thực hiện action đã được policy/approval cho phép.

Trong incident recovery, ưu tiên observe/plan trước. Apply có thể cần approval cho destructive action hoặc production resource.

## 9. Quyết định resume, retry, compensate hay manual review

| Evidence hiện tại | Quyết định gợi ý | Điều kiện |
|---|---|---|
| Step chưa dispatch, intent đã persist | Resume dispatch | Lease/version hợp lệ |
| Provider xác nhận operation đang chạy | Resume polling | Dùng provider operation ID |
| Provider xác nhận resource đã tạo và đúng desired state | Reconcile rồi resume step tiếp theo | Match đủ owner/tenant/config |
| Provider xác nhận không có operation/resource | Retry same logical operation | Cùng idempotency key, retry budget còn |
| Timeout, provider lookup không kết luận | UNKNOWN/NEEDS_ATTENTION | Không tạo operation mới |
| Resource tồn tại nhưng owner/config không khớp | Manual review/security triage | Không adopt/delete tự động |
| Một step thành công, step sau thất bại | Resume hoặc compensate theo workflow policy | Đánh giá dependency/usage |
| Resource tạo trùng được xác minh | Chọn canonical, plan cleanup duplicate | Approval, data/traffic safety |
| Cleanup request đã gửi nhưng response mất | Reconcile deletion state | Không gửi delete lặp mù quáng |
| Workflow hết deadline nhưng resource đang dùng | Preserve resource, escalate | Không xóa chỉ vì workflow expired |

### 9.1. Resume

Resume phù hợp khi:
- Các step trước có terminal evidence.
- Checkpoint/version còn hợp lệ.
- Desired state chưa thay đổi.
- Lease/fencing token hiện hành.
- Các dependency cần thiết đã phục hồi.

### 9.2. Retry

Retry phù hợp khi:
- Lỗi được phân loại retryable.
- Side effect trước đó được xác minh chưa xảy ra hoặc operation idempotent.
- Cùng logical operation key.
- Deadline/retry budget còn.
- Provider quota/circuit cho phép.

### 9.3. Compensation

Compensation phù hợp khi:
- Workflow không thể tiếp tục theo business contract.
- Side effects đã xảy ra và có action bù an toàn.
- Resource không còn được sử dụng hoặc đã được chuyển trạng thái phù hợp.
- Owner/approval rõ với destructive action.
- Compensation có idempotency và audit riêng.

### 9.4. Manual review

Dùng NEEDS_ATTENTION khi:
- Provider outcome mơ hồ.
- Ownership không khớp.
- Resource có thể chứa dữ liệu.
- Duplicate candidates không thể phân biệt.
- Side effect không thể đảo ngược.
- Security/audit evidence thiếu.

Manual review là một trạng thái có owner, deadline và evidence; không phải nơi đẩy mọi lỗi khó rồi quên.

## 10. Phát hiện và xử lý resource trùng

Duplicate có thể xuất hiện khi:
- Retry dùng idempotency key mới.
- Worker cũ và worker mới cùng chạy.
- Provider tạo resource nhưng response bị mất.
- Queue replay và consumer dedup record đã hết hạn.
- Workflow DB được restore về trước side effect.
- Human operator submit lại request.
- Provider operation được gửi hai lần qua failover.

### 10.1. Duplicate detection

So sánh:
- Logical resource key.
- Correlation/idempotency tags.
- Tenant, service, environment.
- Provider resource ID và creation time.
- Configuration fingerprint.
- Attachment/network/secret binding.
- Actual usage/traffic/data state.

Hai resource cùng tên chưa chắc là duplicate; hai resource có ID khác nhau nhưng cùng logical key và generation có thể là duplicate candidate.

### 10.2. Chọn canonical resource

Không tự động giữ resource tạo trước hoặc rẻ hơn. Xem:
- Resource nào đã được workload sử dụng.
- Resource nào chứa dữ liệu mới nhất.
- Resource nào có secret/network binding đúng.
- Resource nào đang được catalog tham chiếu.
- Có migration/replication an toàn không.
- Owner và change approval.

### 10.3. Cleanup duplicate an toàn

1. Xác minh duplicate bằng nhiều evidence.
2. Chọn canonical resource và cập nhật ledger/catalog.
3. Kiểm tra workload traffic/data connections.
4. Kiểm tra snapshots/backups và retention.
5. Detach route/secret/consumer theo plan.
6. Có approval cho destructive action.
7. Delete duplicate bằng operation ID/idempotency.
8. Verify resource đã gone và không còn attachment.
9. Ghi audit, cost impact và incident reference.

Không xóa candidate chỉ vì nó không có catalog record; đó có thể là resource vừa được tạo trong khoảng state lag.

## 11. Phát hiện và xử lý orphan resource

Orphan là resource không còn owner/workflow mapping hợp lệ hoặc không còn được quản lý. Nhưng một resource chưa được reconcile không tự động là orphan.

### 11.1. Orphan candidate signals

- Provider resource không có catalog mapping.
- Workflow terminal nhưng resource còn tồn tại ngoài desired state.
- Owner/team không tồn tại hoặc không còn quyền.
- TTL đã hết.
- Resource không có traffic/attachment trong thời gian dài.
- Correlation tag trỏ tới workflow không tồn tại.
- Resource ở trạng thái pending/failed kéo dài.
- Cost tăng mà không có owner rõ.

Các signal này chỉ tạo candidate; cần xác minh trước khi cleanup.

### 11.2. Grace period và quarantine

Một quy trình an toàn:
- Phát hiện candidate.
- Đối chiếu nhiều nguồn.
- Gắn ORPHAN_CANDIDATE.
- Thông báo owner và đặt grace period.
- Chuyển resource sang quarantine/deny-new-usage nếu policy cho phép.
- Chụp snapshot/backup khi cần.
- Review dependency, data retention và legal/security constraints.
- Phê duyệt cleanup.
- Xóa và xác minh.
- Lưu audit và cost closure.

Không xóa ngay resource mới tạo trong thời gian incident hoặc resource có dữ liệu chưa được phân loại.

### 11.3. Orphan có thể là dấu hiệu catalog lag

Nếu catalog event stream bị chậm, hàng loạt resource vừa tạo có thể tạm thời không có record. Dùng projection lag và creation window để tránh cleanup nhầm. Khi evidence chưa đủ, giữ UNKNOWN/ORPHAN_CANDIDATE.

## 12. Cleanup và delete cũng là workflow cần phục hồi

Delete thường nguy hiểm hơn create vì side effect có thể không thể đảo ngược.

Một cleanup workflow cần:
- Validate owner, tenant và resource generation.
- Xác minh TTL/retirement request.
- Kiểm tra resource không còn được workload sử dụng.
- Lưu intent và approval.
- Gửi delete với idempotency/correlation.
- Theo dõi provider operation.
- Verify deletion hoặc terminal retained state.
- Cập nhật catalog/ledger.
- Reconcile attachments, snapshots, secrets và DNS.

### 12.1. Delete timeout

Nếu delete request timeout:
- Không giả định resource vẫn tồn tại.
- Không gửi delete với key mới.
- Query provider operation/resource state.
- Nếu resource đang DELETING, tiếp tục polling.
- Nếu resource đã gone, reconcile thành DELETED.
- Nếu provider không xác định, giữ UNKNOWN và không báo cleanup complete.
- Nếu delete failed, chuyển NEEDS_ATTENTION với owner.

### 12.2. Finalizers và dependency ordering

Resource có thể có dependencies: database cần snapshot/backup; namespace chứa workload; DNS trỏ tới ingress; secret binding được dùng bởi deployment. Cleanup cần thứ tự và finalizer rõ. Không xóa secret/network trước khi workload ngừng dùng nếu điều đó gây outage; cũng không giữ credential vô thời hạn sau retirement.

## 13. Fencing và ngăn worker cũ tiếp tục

Sau network partition hoặc worker pause, worker cũ có thể tỉnh lại trong khi worker mới đã nhận lease.

### 13.1. Lease và fencing token

Mỗi ownership epoch có fencing token tăng đơn điệu. State store và provider adapter nên từ chối action từ token cũ. Nếu provider không hỗ trợ fencing, adapter phải kiểm tra lease/epoch ngay trước dispatch và dùng idempotency/conditional operation để giảm race.

~~~text
Worker A owns workflow wf-2042 with epoch 17
Worker A loses coordinator connection
Lease expires
Worker B claims workflow with epoch 18
Worker B reconciles provider state and resumes
Worker A resumes and attempts stale action with epoch 17
State/adapter rejects epoch 17
~~~

### 13.2. Checkpoint compare-and-set

Worker chỉ được chuyển state nếu version hiện tại khớp expected version. Ví dụ:
- Expected: RUNNING, version 17.
- Actual: RUNNING, version 18.
- Update từ worker cũ bị từ chối.

Điều này tránh stale worker ghi đè state mới. Tuy nhiên, CAS trong database không tự ngăn provider call đã được gửi trước khi kiểm tra; cần fencing/idempotency ở side-effect boundary.

## 14. Queue replay có kiểm soát

Replay message không đồng nghĩa mọi message đều nên chạy lại.

### 14.1. Phân loại message trước replay

- **Safe to replay:** consumer idempotent, state/version còn phù hợp.
- **Already applied:** dedup/inbox hoặc state chứng minh đã xử lý.
- **Expired:** deadline/TTL đã hết, không còn giá trị.
- **Superseded:** desired generation mới hơn đã thay thế.
- **Needs reconciliation:** side effect outcome chưa rõ.
- **Manual review:** destructive/security-sensitive hoặc evidence thiếu.
- **Dead-letter:** lỗi terminal cần sửa trước.

### 14.2. Replay plan

1. Chọn cohort theo incident/time/partition/job type.
2. Snapshot offsets và message IDs.
3. Join với workflow state và outbox/inbox.
4. Deduplicate logical operations.
5. Reconcile external side effects.
6. Loại expired/superseded messages theo policy.
7. Xác định rate/concurrency/priority.
8. Replay batch nhỏ trong staging/canary nếu có thể.
9. Theo dõi duplicate, DLQ, provider throttle và oldest age.
10. Tăng throughput dần.
11. Xác minh terminal outcomes và catalog consistency.
12. Giữ replay report/audit.

### 14.3. Không replay bằng cách reset offset tùy tiện

Reset consumer offset có thể:
- Bỏ qua message chưa xử lý.
- Chạy lại side effect đã thực hiện.
- Vi phạm ordering.
- Làm hết retention dedup.
- Tạo retry storm.

Dùng workflow state/outbox/inbox và provider inventory để quyết định replay range; không dựa duy nhất vào một offset.

## 15. Recovery ordering và cohort rollout

Sau incident lớn, khôi phục tất cả workflow cùng lúc có thể làm provider quá tải hoặc tạo state race.

Một thứ tự tham khảo:
1. Bảo vệ identity, KMS, secrets và audit.
2. Khôi phục state stores và verify schema/consistency.
3. Fence worker/leader cũ.
4. Khôi phục broker, outbox/inbox và offsets.
5. Chạy read-only inventory/reconciliation.
6. Xử lý UNKNOWN và partial side effects.
7. Khôi phục catalog/resource ledger.
8. Resume critical recovery/cleanup/revocation.
9. Resume production workflows theo cohort.
10. Resume standard onboarding/provisioning.
11. Resume preview/noncritical jobs.
12. Drain DLQ/replay approved messages.
13. Re-enable normal admission.
14. Verify SLI/SLO và close incident.

Thứ tự cụ thể phụ thuộc dependency graph. Không khởi động worker trước khi state và dedup evidence sẵn sàng.

### 15.1. Cohort recovery

Chia theo:
- Provider/region.
- Resource type.
- Tenant/team.
- Workflow state.
- Risk/criticality.
- Age/deadline.
- Side-effect uncertainty.

Bắt đầu với một cohort nhỏ có owner và rollback plan. Khi consistency và provider capacity được xác minh, mới mở rộng.

### 15.2. Backpressure trong recovery

- Giới hạn worker concurrency.
- Tuân provider rate/quota.
- Ưu tiên cleanup/revocation/recovery theo policy.
- Không chạy hàng loạt expired preview jobs.
- Tách queue theo provider/resource type.
- Jitter retry.
- Theo dõi queue age và recovery capacity.
- Giữ headroom cho normal serving/control requests.

## 16. Human intervention và NEEDS_ATTENTION

Không phải mọi state đều có thể tự động resolve. Một số trường hợp cần owner review:
- Resource tồn tại nhưng owner không khớp.
- Hai database chứa dữ liệu khác nhau.
- Provider không cung cấp lookup đủ tin cậy.
- Side effect không idempotent.
- Delete có thể mất dữ liệu.
- Credential/secret có nguy cơ compromise.
- Workflow bị restore từ snapshot quá cũ.
- Audit evidence không đầy đủ.

### 16.1. Manual task contract

Một task cần:
- Incident/workflow/resource IDs.
- Tóm tắt điều đã biết và chưa biết.
- Evidence links và timestamps.
- Possible actions và risk.
- Primary owner và fallback.
- Approval requirements.
- Deadline/escalation.
- Audit result.

Không giao task investigate mà không có context và next decision.

### 16.2. Manual override

Nếu operator phải sửa state:
- Chỉ dùng tool/API có audit, không sửa DB trực tiếp nếu có đường kiểm soát.
- Yêu cầu reason và evidence.
- Check state version/preconditions.
- Approval theo mức rủi ro.
- Ghi before/after và actor.
- Trigger reconciliation sau override.
- Đặt follow-up để kiểm tra automation không lặp lại lỗi.

## 17. Audit và chain of custody

Recovery có thể liên quan tới production resource, secrets, tenant boundaries và destructive operations. Cần biết ai quyết định gì và dựa trên evidence nào.

Audit record nên có:
- Incident ID.
- Actor/service identity.
- Operation/workflow/resource IDs.
- Action: pause/resume/retry/replay/reconcile/compensate/delete.
- Before/after state và version.
- Evidence references.
- Approval/change ticket.
- Timestamp.
- Provider operation ID.
- Result/reason.
- Correlation ID.

Không ghi secret plaintext hoặc token. Audit store cần retention/integrity và quyền truy cập riêng. Manual override không có audit sẽ làm mất khả năng giải thích trạng thái sau incident.

## 18. Status và thông điệp cho developer trong recovery

Trong recovery, developer cần biết request đang ở đâu và có nên hành động không.

| State | Thông điệp gợi ý | User action |
|---|---|---|
| RECOVERY_PAUSED | Yêu cầu đang tạm dừng để xác minh trạng thái tài nguyên | Chờ, không gửi lại |
| RECONCILING | Đang đối soát với nhà cung cấp | Theo dõi |
| RESUMING | Đang tiếp tục từ bước đã xác minh | Theo dõi |
| RETRY_WAIT | Sẽ thử lại cùng yêu cầu sau thời gian chờ | Không resubmit |
| NEEDS_ATTENTION | Một phần tài nguyên đã được tạo; cần nhóm nền tảng xử lý | Xem ticket/status |
| COMPENSATING | Đang thực hiện bước bù theo quy trình | Không thay đổi resource |
| SUCCEEDED | Tất cả hậu điều kiện đã xác minh | Tiếp tục sử dụng |
| FAILED | Có bằng chứng lỗi terminal, không còn side effect chưa rõ | Sửa nguyên nhân hoặc tạo request mới |
| UNKNOWN | Chưa xác định được kết quả | Không tạo request mới |

Hiển thị last observed time, source, affected step và next update. Không tiết lộ provider account/secret details.

## 19. SLI/SLO cho workflow recovery

Đo khả năng phục hồi, không chỉ uptime của orchestrator.

| SLI | Định nghĩa | Ý nghĩa |
|---|---|---|
| Recovery classification coverage | Tỷ lệ affected workflows được phân loại trong deadline | Biết phạm vi incident |
| Reconciliation completion | Tỷ lệ UNKNOWN/partial operations được reconcile | Giảm trạng thái mơ hồ |
| Duplicate prevention | Số duplicate side effects trong recovery cohort | Đo idempotency/fencing |
| Orphan detection coverage | Tỷ lệ provider resources được map với owner/workflow | Không mất dấu resource |
| Safe resume rate | Tỷ lệ workflows resume không cần manual repair | Chất lượng checkpoint |
| Recovery time | Thời gian từ incident mitigation tới terminal consistent state | Khả năng phục hồi |
| Replay correctness | Tỷ lệ replay không gây duplicate/skip | An toàn queue recovery |
| Cleanup verification | Tỷ lệ delete/compensation có postcondition proof | An toàn destructive action |

### 19.1. Không tối ưu recovery time bằng cách bỏ qua evidence

Một recovery nhanh nhưng tạo duplicate database hoặc xóa nhầm resource không phải thành công. SLI recovery cần kèm correctness guardrails, manual review rate và post-incident findings.

### 19.2. Error budget và backlog

Trong recovery, theo dõi:
- Number of UNKNOWN workflows.
- Oldest NEEDS_ATTENTION age.
- Orphan/duplicate candidates.
- Replay backlog and throughput.
- Provider rate limit.
- Resource cleanup age/cost.
- Terminal outcome verification.
- User-visible status freshness.

## 20. Runbook: phục hồi workflow sau worker/broker incident

1. Declare incident và xác định worker/broker scope.
2. Pause affected consumers hoặc đặt RECOVERY_ONLY.
3. Bảo toàn workflow DB, queue offsets, outbox/inbox và logs.
4. Fence stale workers/leases.
5. Xác định recovery point và schema/version compatibility.
6. Tạo cohort workflow theo state/step/provider.
7. Đối soát workflow records với provider inventory.
8. Gắn provider operation/resource IDs vào resource ledger.
9. Phân loại resume, retry, compensate, expired hoặc NEEDS_ATTENTION.
10. Xử lý duplicate/orphan candidates với approval phù hợp.
11. Replay message đã dedup theo batch và rate limit.
12. Resume critical workflows trước.
13. Theo dõi provider quota, queue age và duplicate signals.
14. Verify terminal outcomes, catalog, secrets và runtime.
15. Mở lại normal admission theo cohort.
16. Ghi recovery report và follow-up actions.

## 21. Runbook: resource unknown/duplicate/orphan

### 21.1. Unknown outcome

- Giữ nguyên logical operation/idempotency key.
- Query provider operation và resource inventory.
- Match bằng provider ID, tags, tenant, region và generation.
- Không retry bằng key mới.
- Cập nhật evidence/observedAt.
- Resume nếu postconditions đạt; nếu không, NEEDS_ATTENTION.

### 21.2. Duplicate candidate

- Xác minh cùng logical resource key và generation.
- Kiểm tra traffic/data/attachments.
- Chọn canonical resource với owner.
- Lập cleanup plan và approval.
- Detach dependencies theo thứ tự.
- Delete candidate bằng idempotent operation.
- Verify absence và cập nhật ledger.

### 21.3. Orphan candidate

- Kiểm tra catalog lag và workflow cohort.
- Tìm owner/correlation tags.
- Xác minh không có workload/traffic/data dependency.
- Gắn quarantine và grace period.
- Thông báo owner.
- Cleanup chỉ sau approval/policy.
- Lưu audit và cost closure.

## 22. Kiểm thử recovery và idempotency

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Worker crash before dispatch | Crash sau persist intent | Resume cùng operation |
| Worker crash after provider create | Response mất trước persist ID | UNKNOWN rồi reconcile, không tạo trùng |
| Duplicate message | Event gửi hai lần | Một logical side effect |
| Stale worker resumes | Lease epoch cũ | Fencing/CAS từ chối |
| DB restore behind provider | Workflow DB cũ hơn resource | Inventory reconcile trước replay |
| Queue offset rollback | Consumer nhận lại message | Inbox/idempotency dedup |
| Outbox relay crash | Publish xong, chưa mark sent | Duplicate event không tạo duplicate action |
| Provider lookup unavailable | Không thể xác minh side effect | NEEDS_ATTENTION, retry disabled |
| Same key, same payload | Client retry logical request | Trả lại operation hiện tại |
| Same key, different payload | Key bị dùng sai | Conflict, không mutate |
| Partial create workflow | Repo tạo, DB chưa xong | Resume step hoặc compensation theo policy |
| Delete timeout | Provider có thể đã xóa | Reconcile trước delete retry |
| Duplicate database | Hai resources cùng logical key | Canonical selection + approved cleanup |
| Orphan resource after outage | Resource không có catalog record | Candidate/grace period, không auto-delete |
| Expired preview replay | Cleanup job cũ được replay | Kiểm tra lifecycle generation/TTL |
| Out-of-order event | State version cũ tới sau | Không ghi đè state mới |
| Replay storm | Backlog lớn sau outage | Bounded concurrency/backpressure |
| Provider 429 during recovery | Quota thấp | Retry-After và ramp chậm |
| Manual override | Operator sửa state | Approval, CAS, audit và reconcile |
| Secret binding partial | Resource Ready, secret chưa bind | Không báo service usable |
| Cleanup with active workload | Orphan candidate còn traffic | Block destructive cleanup |
| Cross-tenant tag collision | Resource tags thiếu scope | Không adopt sai tenant |
| Recovery cohort canary | Một cohort được resume | Verify trước khi mở rộng |
| Recovery completion | Tất cả workflow terminal | Ledger/catalog/provider consistent |

### 22.1. Contract tests

- Idempotency key lifecycle và retention.
- State transition/terminal rules.
- Checkpoint transaction boundaries.
- Provider adapter unknown outcome.
- Resource ledger uniqueness.
- Fencing epoch/CAS.
- Replay eligibility and dedup.
- Compensation safety preconditions.
- Orphan grace period.
- Tenant ownership matching.
- Audit record completeness.
- Status/API retry guidance.

### 22.2. Drill thực tế

Trong staging:
1. Tạo workflow có nhiều provider side effects.
2. Kill worker ở các điểm trước/sau dispatch.
3. Drop provider response sau khi side effect hoàn tất.
4. Restore workflow DB về checkpoint cũ.
5. Replay duplicate/out-of-order events.
6. Làm provider inventory API chậm.
7. Tạo duplicate/orphan candidates.
8. Chạy recovery plan theo cohort.
9. Xác minh không duplicate, không mất owner và không cleanup nhầm.
10. Đo recovery time và cập nhật runbook.

Không thực hiện destructive fault injection trên production resource hoặc tenant thật nếu chưa có authorization và blast-radius plan.

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Retry bằng request ID mới | Tạo resource trùng | Stable logical operation/idempotency key |
| Tin workflow DB là actual truth | Bỏ sót provider side effects | Reconcile provider inventory |
| Tin provider resource tồn tại là workflow success | Secret/catalog/deploy có thể chưa xong | Verify toàn bộ postconditions |
| Replay toàn bộ queue | Duplicate và sai ordering | Cohort, dedup và replay plan |
| Reset offset tùy tiện | Skip/replay sai message | Join outbox/inbox/workflow state |
| ACK trước durable checkpoint | Mất job | Persist-before-ack contract |
| Resume worker trước fencing | Stale worker chạy đồng thời | Fence old epochs |
| Restore DB rồi chạy worker ngay | Side effect sau restore bị lặp | Reconcile actual state trước |
| Xóa resource không có catalog record | Xóa resource vừa tạo | Orphan candidate + grace period |
| Delete timeout được coi là delete fail | Gửi delete trùng hoặc sai state | Query provider trước retry |
| Compensation luôn xóa mọi step | Mất resource/data đang dùng | Business-specific compensation |
| Manual state edit không audit | Mất evidence | Audited recovery action |
| Dedup retention quá ngắn | Replay cũ tạo duplicate | Retention theo replay horizon |
| Chỉ dùng resource name để match | Adopt nhầm tenant/resource | Multi-signal matching |
| Drain queue tối đa ngay lập tức | Provider recovery storm | Bounded cohort/ramp |
| NEEDS_ATTENTION không có owner | Resource tồn tại vô chủ | Owner/deadline/escalation |
| Status xanh trước hậu điều kiện | Developer dùng resource chưa usable | Evidence-based terminal success |
| Cleanup không kiểm tra traffic/data | Mất dữ liệu hoặc gây outage | Usage/ownership/approval checks |

## 24. Checklist phục hồi workflow an toàn

Trước khi resume/replay sau incident, hãy xác nhận:

1. **Incident scope:** provider, region, tenant, workflow type và time range đã rõ?
2. **Freeze:** admission/worker mode và allowed actions được ghi nhận?
3. **Evidence:** DB, queue, outbox/inbox, logs, audit và provider inventory được bảo toàn?
4. **Identity:** request/workflow/step/attempt/event/provider IDs được nối?
5. **Idempotency:** stable key, dedup retention và provider support đã rõ?
6. **Checkpoint:** intent persisted trước dispatch; outcome được xác minh?
7. **Resource ledger:** resource có owner, tenant, environment và provider ID?
8. **Reconciliation:** desired/actual state đã được so sánh bằng nhiều evidence?
9. **Decision:** từng cohort được phân loại resume/retry/compensate/manual/expired?
10. **Fencing:** stale workers/leaders bị ngăn side effect?
11. **Replay:** offsets/messages đã dedup, order, deadline và rate được kiểm soát?
12. **Duplicate:** canonical resource và cleanup approval rõ?
13. **Orphan:** grace period, owner notice, usage/data check và audit?
14. **Delete:** side effect và postcondition được verify?
15. **Secrets:** credential/secret bindings và rotation state hợp lệ?
16. **Capacity:** provider quota, queue, DB và worker headroom đủ?
17. **User status:** UNKNOWN/DEGRADED/NEEDS_ATTENTION và next action trung thực?
18. **Ownership:** primary owner, fallback, deadline và escalation?
19. **Validation:** cohort canary, terminal outcomes và catalog/provider consistency?
20. **Closure:** recovery report, RPO/RTO, duplicate/orphan count và follow-up?

### Bài tập thực hành: phục hồi provisioning sau broker outage và database rollback

Một IDP phục vụ 40 đội phát triển. Workflow tạo service gồm:
- Tạo catalog record.
- Tạo Git repository.
- Provision PostgreSQL.
- Bind secret.
- Deploy workload.
- Chạy smoke test.
- Cập nhật service readiness.

Lúc 10:00, message broker mất một partition trong 12 phút. Worker A đã gửi yêu cầu tạo PostgreSQL cho provider nhưng bị timeout trước khi lưu provider resource ID. Worker B nhận lại message sau khi broker phục hồi. Đồng thời workflow database được failover về replica có replication lag 60 giây. Một số cleanup jobs của preview environment cũng bị replay. Portal hiển thị nhiều request Pending; một số provider resources có thể đã tồn tại nhưng chưa xuất hiện trong catalog.

Hãy thiết kế:

**A — Incident scope:** xác định workflow cohort, partition/offset, worker version, database recovery point, provider region và các side effects có thể xảy ra.

**B — Freeze policy:** quyết định admission, worker pause, read-only và emergency recovery actions; xác định ai phê duyệt.

**C — Identity/checkpoint:** lập mapping request/workflow/step/attempt/idempotency/event/provider IDs; xác định checkpoint đáng tin cậy.

**D — Resource ledger:** thiết kế record cho PostgreSQL/repository/namespace/secret; quy định correlation tags và uniqueness.

**E — Reconciliation:** tìm resource được tạo nhưng workflow chưa commit; match tenant/service/environment/generation; phân loại matched, unknown, duplicate và orphan candidates.

**F — Recovery decision:** quyết định resume, retry cùng key, compensate hoặc NEEDS_ATTENTION cho từng step.

**G — Queue replay:** xác định message được replay, dedup, expired hoặc manual review; đặt batch/concurrency/rate limits.

**H — Cleanup safety:** xử lý preview cleanup replay, active workload, finalizers, snapshots và orphan grace period.

**I — Fencing/ownership:** ngăn worker cũ tiếp tục; xác định lease epoch, CAS và manual override audit.

**J — Validation:** lập ít nhất mười lăm test cho crash-before/after-provider-call, DB rollback, duplicate message, unknown outcome, stale worker, delete timeout, orphan, duplicate, cross-tenant mismatch, replay storm và recovery canary.

Đầu ra cần có incident recovery plan, state/identity map, resource ledger schema, reconciliation matrix, retry/resume/compensation policy, queue replay plan, cleanup approval flow, runbooks, SLI và test matrix. Đánh giá thành công khi nhóm nền tảng xác định được **mỗi logical request đã tạo những tài nguyên nào, side effect nào đã xảy ra, bước nào có thể tiếp tục, thao tác nào cần bù và resource nào cần owner xử lý** mà không tạo trùng hoặc xóa nhầm.

**Phục hồi công việc sau sự cố là quá trình khôi phục tính nhất quán giữa intent, workflow state và actual resources.** Khi IDP giữ identity ổn định, checkpoint trước side effect, resource ledger đầy đủ, reconcile trước retry, fence worker cũ và replay theo cohort có giới hạn, nền tảng có thể tiếp tục công việc mà không đánh mất dấu vết tài nguyên hoặc tạo thêm thay đổi ngoài ý muốn.

