# Di chuyển metadata và trạng thái công việc có kiểm chứng

## 1. Vì sao metadata và trạng thái công việc cần được di chuyển có kiểm chứng?

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Trong quá trình nền tảng tiến hóa, tổ chức có thể thay service catalog, đổi schema của resource, chuyển workflow engine, thay API quản lý operation hoặc hợp nhất nhiều hệ thống metadata. Khi đó, dữ liệu cần chuyển không chỉ là tên service hay một vài nhãn. Nó còn gồm owner, dependency, runtime profile, policy reference, desired state, observed state, operation history và trạng thái những công việc đang chạy.

Hãy xét một platform có portal cũ lưu service ownership trong catalog, workflow engine lưu trạng thái provision, Kubernetes controller giữ observed state, CI pipeline lưu deployment status và một hệ thống ticket lưu approval. Platform Team muốn chuyển sang catalog và operation API mới. Nếu chỉ copy các record, metadata có thể mất quan hệ owner; operation đang chạy có thể bị đánh dấu hoàn tất dù provider chưa tạo tài nguyên; job đã retry có thể bị chạy lại; status cũ có thể ghi đè status mới do event đến trễ. Portal mới nhìn thấy mọi thứ màu xanh nhưng service thực tế chưa sẵn sàng.

**Di chuyển metadata và trạng thái công việc là di chuyển cả dữ liệu lẫn ý nghĩa của dữ liệu.** Cần bảo toàn identity, quan hệ, nguồn gốc, thứ tự sự kiện, state transition và bằng chứng về trạng thái thực tế. Một migration chỉ được coi là hoàn tất khi dữ liệu đích có thể được đối chiếu, các invariant còn đúng và hệ thống downstream hiểu cùng một trạng thái.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân loại metadata và trạng thái công việc trong một IDP.
2. Xác định source of truth, owner, identity và quan hệ giữa các record.
3. Thiết kế schema mapping, state mapping và migration contract.
4. Di chuyển dữ liệu có checkpoint, idempotency, provenance và audit.
5. Bảo toàn trạng thái job/operation đang chạy bằng lease, fencing và recovery plan.
6. Xử lý event ordering, duplicate delivery, retry và trạng thái không xác định.
7. Kiểm chứng migration bằng counts, hashes, invariants, reconciliation và business evidence.
8. Tổ chức cutover, rollback/roll-forward, retention và retirement an toàn.

## 2. Metadata trong IDP gồm những gì?

Metadata là thông tin mô tả, định danh, phân loại, quản trị và liên kết tài nguyên. Nó có thể nằm trong service catalog, Git, API database, Kubernetes annotations/labels, cloud tags, registry, workflow engine hoặc CMDB.

### Các nhóm metadata chính

| Nhóm | Ví dụ | Mục đích |
| --- | --- | --- |
| Identity | Service ID, resource ID, operation ID | Nhận diện ổn định qua các hệ thống |
| Ownership | Team, owner, escalation contact | Biết ai chịu trách nhiệm |
| Classification | Tier, criticality, data class | Áp dụng governance và support |
| Relationships | Depends-on, owned-by, runs-on | Mô tả graph phụ thuộc |
| Runtime intent | Profile, region, environment, resource class | Diễn đạt mong muốn của workload |
| Policy | Policy bundle, exception, approval reference | Kiểm soát và giải thích quyết định |
| Provenance | Source repo, revision, image digest, generator version | Truy vết nguồn tạo tài nguyên |
| Lifecycle | Created, deprecated, retired, support state | Quản lý vòng đời |
| Desired state | Replicas, endpoint, runtime profile | Mô tả trạng thái mong muốn |
| Observed state | Ready conditions, provider ID, actual version | Mô tả trạng thái được quan sát |
| Operational history | Operation, attempt, timestamps, reason codes | Điều tra và phục hồi |

Không phải mọi metadata đều có cùng mức độ tin cậy. Một label do developer nhập, một field được controller quan sát và một approval record từ hệ thống governance là ba loại evidence khác nhau.

### Metadata không phải tất cả đều là source of truth

Service catalog có thể là nguồn chính thức của ownership; Git là nguồn của declared configuration; provider API là nguồn quan sát tài nguyên thực; operation store là nguồn trạng thái workflow. Một migration cần xác định nguồn đúng cho từng field, không chọn một database rồi coi tất cả record ở đó là sự thật.

## 3. Phân biệt metadata mô tả, desired state và observed state

Một lỗi phổ biến là gom mọi thông tin vào một object rồi không phân biệt ai đã khai báo và điều gì đã xảy ra.

| Loại | Ví dụ | Nguồn điển hình | Có thể sửa bởi |
| --- | --- | --- | --- |
| Descriptive metadata | Description, tags, docs URL | Catalog/Git | Service owner |
| Ownership metadata | Team, escalation route | Identity/catalog | Owner/governance |
| Desired state | Runtime profile, replica target | Git/self-service API | Authorized developer |
| Observed state | Actual replicas, Ready condition | Controller/provider | Reconciler/provider |
| Operation state | Provisioning, retrying, succeeded | Workflow engine | Operation orchestrator |
| Approval state | Pending, approved, denied | Governance system | Approver/workflow |
| Evidence | Provider readback, test result, attestation | Provider/CI/security | Trusted producer |

**Không ghi observed state vào field desired state để làm dashboard trông xanh.** Nếu developer khai `status: READY` trong manifest, đó chỉ là input không đáng tin. Controller phải đọc provider state và phát sinh condition/evidence riêng.

### Ví dụ resource intent và status

~~~yaml
apiVersion: idp.example/v1
kind: Workload
metadata:
  id: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  runtimeProfileRef: http-standard@4.0.0
  replicas: 3
status:
  observedGeneration: 12
  phase: READY
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
      observedAt: "2026-12-01T10:30:00Z"
~~~

Đây là schema IDP minh họa. `spec` mô tả desired state; `status` do control plane/provider cập nhật. `observedGeneration` giúp biết status đang xác nhận generation nào. Nếu spec tăng generation lên 13 nhưng status vẫn quan sát generation 12, portal không được báo READY cho desired state mới.

## 4. Trạng thái công việc trong platform là một state machine

Một operation có thể cấp service, tạo database, triển khai workload, rotate credential hoặc nâng cấp capability. Nó thường chạy bất đồng bộ, có retry và có thể tồn tại lâu hơn một request HTTP.

### State machine mẫu

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> RUNNING
    RUNNING --> FAILED
    RUNNING --> CANCELLING
    CANCELLING --> CANCELLED
    RUNNING --> TIMED_OUT
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    TIMED_OUT --> [*]
~~~

Đây là state machine rút gọn. Một workflow thực tế có thể có states như `WAITING_APPROVAL`, `BLOCKED`, `PAUSED`, `COMPENSATING`, `PARTIALLY_SUCCEEDED` hoặc `UNKNOWN`.

### Mỗi trạng thái phải có semantics rõ

| State | Ý nghĩa | Điều kiện |
| --- | --- | --- |
| SUBMITTED | Request đã được nhận vào API | Request validation đã bắt đầu/hoàn tất theo contract |
| ACCEPTED | Operation ID đã được tạo | Caller có quyền và intent hợp lệ |
| QUEUED | Đang chờ worker/capacity | Durable queue record tồn tại |
| RUNNING | Một worker đang thực hiện | Lease/claim hợp lệ |
| RETRY_WAIT | Chờ retry theo policy | Retryable failure và next-attempt time được ghi |
| BLOCKED | Chờ dependency/approval | Block reason và owner/action rõ |
| SUCCEEDED | Desired outcome đã được xác minh | Postconditions và provider evidence đạt |
| FAILED | Không thể tiếp tục theo policy | Failure reason và recovery path rõ |
| CANCELLING | Đang dừng có kiểm soát | Cancellation requested, side effects đang được xử lý |
| CANCELLED | Operation dừng và trạng thái cuối đã được xác minh | Không còn worker/side effect chưa kiểm soát |
| TIMED_OUT | Vượt deadline theo contract | Cần xác định provider operation có còn chạy không |
| UNKNOWN | Không đủ evidence để xác định | Cần reconciliation; không được coi là success |

### Không đồng nhất “worker kết thúc” với “operation thành công”

Worker có thể kết thúc vì process bị kill, lease hết hạn hoặc network timeout. Provider có thể đã tạo resource dù worker không nhận được response. Operation cần reconciliation để xác định kết quả thực tế. Nếu evidence thiếu, state phù hợp là `UNKNOWN` hoặc `RECONCILING`, không phải `FAILED` hay `SUCCEEDED` theo phỏng đoán.

## 5. Invariant trước khi di chuyển

Invariant là điều kiện phải đúng trước và sau migration. Chúng làm rõ dữ liệu nào không được mất hoặc thay đổi semantics.

### Invariant metadata

- Mỗi resource identity vẫn duy nhất.
- Mỗi service có owner hợp lệ hoặc được đánh dấu orphan có chủ đích.
- Relationship không trỏ tới entity không tồn tại.
- Criticality/data classification giữ nguyên hoặc có mapping được duyệt.
- Desired state không bị ghi đè bởi observed state.
- Source revision/image digest/provenance không bị mất.
- Lifecycle status không tự chuyển sang trạng thái mới chỉ vì migration.
- Exception/approval còn đúng scope và expiry.

### Invariant operation

- Operation ID không bị tái sử dụng.
- State transition tuân theo state machine.
- Terminal state không bị ghi đè bởi event cũ.
- Attempt count và retry history không giảm/mất.
- Idempotency key được bảo toàn trong scope.
- Running operation có owner/lease hoặc được đưa vào recovery.
- Job checkpoint và input reference được bảo toàn.
- Success chỉ được ghi khi postconditions có evidence.

### Invariant business

Một migration catalog có thể giữ đúng số record nhưng vẫn sai business nếu owner của payment service bị gán nhầm, dependency edge bị đảo hoặc một operation provision database bị đánh dấu thành công khi chưa có endpoint. Hãy viết invariant theo ý nghĩa nghiệp vụ, không chỉ theo cấu trúc database.

## 6. Xác định source of truth cho từng field

Trước khi mapping, lập field ownership matrix.

| Field | Source of truth đề xuất | Nguồn quan sát/đối chiếu |
| --- | --- | --- |
| Service ID | Catalog identity registry | Git metadata, runtime labels |
| Owner team | Identity/catalog governance | Directory/group membership |
| Description/tags | Catalog hoặc repo metadata theo policy | Catalog API |
| Declared runtime profile | Git/workload spec | Deployment manifest |
| Observed runtime profile | Controller/provider | Runtime inventory |
| Image digest | Artifact registry/deployment spec | Runtime container status |
| Operation state | Workflow/operation store | Worker events, provider readback |
| Approval status | Governance workflow | Audit record |
| Provider resource ID | Provider API/controller state | Cloud inventory |
| Exception expiry | Governance record | Policy engine |
| Job checkpoint | Job engine/durable checkpoint store | Execution log |

Một field có thể có nhiều bản sao cache. Chỉ một nơi được quyền quyết định; các bản sao phải có source reference, revision và last-synced timestamp.

### Tránh “last write wins” cho mọi metadata

Nếu owner được sửa trong Git và catalog cùng lúc, timestamp mới nhất không chứng minh thay đổi hợp lệ. Cần quy tắc authority: ví dụ owner chỉ đổi qua directory-backed catalog workflow, còn Git chỉ tham chiếu owner ID. Conflict phải được báo và giải quyết theo policy.

## 7. Identity mapping và giữ nguyên định danh

Di chuyển giữa hai hệ thống thường thay cách biểu diễn ID. Catalog cũ có thể dùng integer ID, catalog mới dùng URN hoặc compound key.

### Yêu cầu

- Giữ stable external ID nếu contract cho phép.
- Lưu mapping old ID → new ID.
- Không tái sử dụng ID cũ cho resource khác.
- Xử lý collision và namespace.
- Giữ alias/reference trong migration window.
- Chuyển mọi relationship và foreign key.
- Ghi provenance về hệ thống nguồn.
- Cho phép tra cứu ngược để điều tra lịch sử.

### Mapping record minh họa

~~~yaml
source:
  system: catalog-v1
  entityType: service
  id: "svc-004281"
target:
  system: catalog-v2
  entityType: Component
  id: component:default/orders-api
mapping:
  migrationId: catalog-move-2026-12
  mappedAt: "2026-12-01T11:00:00Z"
  method: explicit-registry-map
  verified: true
~~~

Không tạo ID đích bằng cách cắt chuỗi hoặc slugify tên nếu có thể gây collision. Tên hiển thị có thể thay đổi; identity phải ổn định.

## 8. Schema mapping và semantics mapping

Schema mapping chuyển field từ cấu trúc cũ sang mới. Semantics mapping xác định ý nghĩa tương đương, không chỉ đổi tên.

| Source field | Target field | Transformation | Verification |
| --- | --- | --- | --- |
| `team_slug` | `ownerRef` | Resolve qua team registry | Owner tồn tại và active |
| `service_name` | `metadata.name` | Normalize theo naming policy | Unique trong namespace |
| `runtime_class` | `runtimeProfileRef` | Lookup compatibility mapping | Profile được support |
| `is_live` | `lifecycle.status` | Boolean mapping có rule | Không suy ra runtime Ready |
| `last_deploy` | `lastDeploymentAt` | Parse timezone và format | So sánh source timestamp |
| `cluster_name` | `providerRef` | Resolve cluster identity | Provider inventory match |
| `job_state` | `operation.phase` | State transition mapping | State semantics tương đương |

### Các trường hợp cần xử lý riêng

- Null khác empty string.
- Unknown enum không được map thành success.
- Timestamp phải giữ timezone và precision.
- Units cần được chuyển đổi rõ ràng.
- Boolean legacy có thể gộp nhiều trạng thái khác nhau.
- Relationship nhiều-nhiều cần kiểm tra cardinality.
- Deprecated field có thể không có target tương đương.
- Field nhạy cảm cần redaction hoặc loại bỏ theo retention policy.

Nếu không thể map semantics một cách an toàn, giữ record ở trạng thái `UNMAPPED`/`REVIEW_REQUIRED` và đưa vào exception queue. Không tự đặt default có thể làm thay đổi quyền hoặc trạng thái vận hành.

## 9. Metadata migration plan theo từng giai đoạn

Một quy trình có thể kiểm chứng thường gồm:

1. **Discover:** inventory record, schema, relationships, consumers và owners.
2. **Classify:** xác định source of truth, sensitivity, criticality và transformation.
3. **Design:** viết mapping, invariants, error handling và rollback strategy.
4. **Snapshot:** tạo consistent snapshot và watermark.
5. **Dry-run:** chạy transform trên sample/copy, tạo report.
6. **Backfill:** chuyển dữ liệu theo batch/checkpoint.
7. **Shadow-read:** đọc song song source và target, so sánh kết quả.
8. **Reconcile:** sửa mismatch có owner và audit.
9. **Cutover:** chuyển reader/writer theo thứ tự.
10. **Observe:** theo dõi drift, errors và downstream behavior.
11. **Retire:** ngừng source cũ sau retention/recovery window.

~~~mermaid
flowchart TD
    A[Discover and inventory] --> B[Define mapping and invariants]
    B --> C[Snapshot with watermark]
    C --> D[Dry-run and validate]
    D --> E[Backfill target]
    E --> F[Shadow-read and compare]
    F --> G{Invariants pass?}
    G -->|No| H[Reconcile and repeat]
    H --> F
    G -->|Yes| I[Cut over readers/writers]
    I --> J[Observe and verify]
    J --> K[Retire source after recovery window]
~~~

Không xóa source ngay sau khi backfill xong. Cần thời gian quan sát target trong điều kiện traffic/operations thật.

## 10. Consistent snapshot, watermark và change capture

Nếu source vẫn nhận writes trong khi migration, snapshot đơn lẻ sẽ nhanh chóng stale.

### Ba cách phổ biến

- **Maintenance freeze:** tạm ngừng writes trong khoảng cutover; đơn giản nhưng có thể gây downtime.
- **Snapshot + change data capture (CDC):** copy snapshot trước, sau đó áp dụng changes từ log theo thứ tự.
- **Dual-write:** application ghi cả source và target; dễ tạo inconsistency nếu không có transaction/outbox và reconciliation.

### Watermark

Watermark đánh dấu điểm source snapshot đã bao phủ. Ví dụ:
- Database transaction/log sequence number.
- Event stream offset.
- Catalog revision.
- Monotonic update sequence.

Migration phải biết snapshot bao phủ đến đâu và CDC đã áp dụng đến đâu. Timestamp wall-clock đơn thuần có thể không đủ vì clock skew, transaction commit order và updates cùng timestamp.

### Snapshot consistency

Với database, dùng consistent snapshot/transaction isolation phù hợp. Với nhiều nguồn, có thể cần một cutover barrier hoặc version vector để biết trạng thái các nguồn tại thời điểm nhất quán. Không tuyên bố snapshot toàn hệ thống consistent nếu các hệ thống được chụp ở các thời điểm khác nhau mà không có reconciliation.

## 11. Idempotency và checkpoint cho migration

Migration job có thể bị retry vì network timeout, worker restart hoặc quota. Một bước phải có thể chạy lại mà không nhân đôi hoặc làm hỏng dữ liệu.

### Idempotent transform

Một transform nên xác định target record bằng stable source ID và migration version. Khi retry:
- Nếu target chưa có, tạo mới.
- Nếu target có cùng source revision, xác minh và bỏ qua.
- Nếu target có revision mới hơn, không ghi đè mù quáng.
- Nếu target khác nội dung không tương thích, tạo conflict.
- Ghi kết quả theo batch/checkpoint.

### Checkpoint record

~~~yaml
migrationId: catalog-move-2026-12
partition: services-0004
sourceWatermark: "lsn:0000A91F"
lastSourceId: "svc-004281"
processed: 500
created: 472
updated: 18
skipped: 7
failed: 3
targetRevision: "catalog-rev-8821"
updatedAt: "2026-12-01T11:30:00Z"
~~~

Checkpoint cần được commit sau khi batch target đã durable. Nếu ghi checkpoint trước data commit, retry có thể bỏ qua record chưa được lưu. Nếu ghi data trước checkpoint, retry có thể gặp lại record; idempotency xử lý trường hợp đó.

### Batch sizing

Chọn batch size dựa trên API rate limit, database lock, payload size, retry cost và reconciliation time. Batch nhỏ dễ resume nhưng overhead cao; batch lớn nhanh nhưng failure blast radius lớn. Đo throughput và error rate trong dry-run/canary trước khi tăng.

## 12. Di chuyển trạng thái công việc đang chạy

Metadata tĩnh thường dễ di chuyển hơn operation đang ở `RUNNING`, vì operation có side effects và tài nguyên đang được tạo.

### Phân loại operation trước cutover

- Terminal: `SUCCEEDED`, `FAILED`, `CANCELLED`, `TIMED_OUT`.
- Queued: đang chờ worker.
- Running: worker đang giữ lease và có thể đã tạo side effect.
- Retry wait: đã có retry schedule.
- Blocked: chờ approval/dependency.
- Unknown: không xác định được provider/worker đã làm gì.

### Chiến lược theo trạng thái

| Source state | Chiến lược |
| --- | --- |
| Terminal | Copy history, status, timestamps và evidence; không chạy lại |
| Queued | Chuyển queue record có idempotency key và scheduling metadata |
| Running | Drain, checkpoint hoặc handoff lease có kiểm soát |
| Retry wait | Bảo toàn retry count, next-attempt time và error classification |
| Blocked | Chuyển dependency/approval reference và owner |
| Unknown | Reconcile provider trước khi quyết định retry hoặc kết thúc |

Không copy `RUNNING` thành `RUNNING` ở hệ thống đích nếu không có worker lease/ownership tương ứng. Hai worker cùng tin rằng mình sở hữu một operation có thể tạo tài nguyên trùng.

## 13. Lease, fencing token và worker ownership

Lease cho phép worker tạm thời sở hữu một operation. Nhưng lease hết hạn không chứng minh worker cũ đã dừng; process có thể bị partition mạng và tiếp tục chạy.

### Fencing token

Mỗi lần claim operation, cấp một token tăng đơn điệu. Provider adapter hoặc state store chỉ chấp nhận side effect từ token mới nhất.

~~~text
Operation op-123
  Worker A claims lease -> fencing token 41
  Worker A loses network; lease expires
  Worker B claims lease -> fencing token 42
  Worker B performs update with token 42 -> accepted
  Worker A resumes with token 41 -> rejected as stale
~~~

Fencing token phải được kiểm tra ở nơi side effect được commit, không chỉ trong worker memory. Nếu provider API không hỗ trợ token, dùng idempotency key, conditional update/ETag hoặc reconciliation để giảm rủi ro.

### Handoff khi migration

1. Ngừng nhận operation mới vào source queue.
2. Đợi operation đang chạy tới checkpoint hoặc safe point.
3. Thu hồi/expire lease theo protocol.
4. Xác nhận worker cũ không còn được quyền commit.
5. Chuyển operation và attempt metadata.
6. Cấp lease/token mới cho worker đích.
7. Resume từ checkpoint hoặc reconcile provider.
8. Xác minh side effects không bị nhân đôi.

Không kill worker đang chạy rồi giả định state đã an toàn. Nếu không có checkpoint/handoff, có thể phải chờ job hoàn tất hoặc đưa vào recovery queue.

## 14. Status mapping phải bảo toàn semantics

Một hệ thống cũ có thể có `DONE`, `ERROR`, `IN_PROGRESS`, trong khi hệ thống mới dùng state machine chi tiết hơn.

### Mapping không nên suy đoán

| Legacy state | Target state gợi ý | Điều kiện |
| --- | --- | --- |
| `NEW` | `SUBMITTED` | Request đã được ghi durable |
| `WAITING` | `QUEUED` hoặc `BLOCKED` | Phân biệt chờ worker với chờ dependency |
| `IN_PROGRESS` | `RUNNING` hoặc `UNKNOWN` | Có lease/worker evidence mới dùng RUNNING |
| `DONE` | `SUCCEEDED` | Có completion evidence và postconditions |
| `ERROR` | `FAILED` | Failure terminal; nếu retryable thì map khác |
| `CANCELLED` | `CANCELLED` | Cancellation đã dừng side effects |
| `TIMEOUT` | `TIMED_OUT` hoặc `UNKNOWN` | Xác định provider operation còn chạy hay không |
| `PARTIAL` | `PARTIALLY_SUCCEEDED`/`RECONCILING` | Có một phần side effects đã commit |

### Giữ legacy status và mapped status

Lưu cả:
- `sourceState` nguyên gốc.
- `targetPhase` đã mapping.
- `mappingRuleVersion`.
- `migrationId`.
- `evidenceRefs`.
- `mappedAt`.
- `confidence` hoặc `verificationStatus`.

Nhờ vậy, khi mapping rule được sửa, có thể tính lại target state mà không mất trạng thái ban đầu.

## 15. State transition versioning

State machine cũng là một contract có version. Thêm state, đổi terminal state hoặc đổi transition có thể ảnh hưởng worker cũ, dashboards và automation.

### Ví dụ transition rules

~~~text
SUBMITTED -> ACCEPTED
ACCEPTED  -> QUEUED | BLOCKED | REJECTED
QUEUED    -> RUNNING | CANCELLED
RUNNING   -> SUCCEEDED | RETRY_WAIT | FAILED | CANCELLING | UNKNOWN
RETRY_WAIT -> RUNNING | FAILED | CANCELLED
BLOCKED   -> QUEUED | CANCELLED | FAILED
CANCELLING -> CANCELLED | UNKNOWN
UNKNOWN   -> RECONCILING
RECONCILING -> SUCCEEDED | FAILED | RETRY_WAIT | MANUAL_REVIEW
~~~

Đây là ví dụ. Mỗi transition cần actor, precondition, expected generation/version và event record. Không cho client gửi trực tiếp `phase: SUCCEEDED` để cập nhật operation state.

### Terminal state phải được bảo vệ

Một event cũ `RUNNING` đến sau `SUCCEEDED` không được làm operation quay lại RUNNING. Dùng sequence number/generation, compare-and-set hoặc state transition validation. Nếu có correction sau terminal, ghi một correction/reconciliation event riêng với audit, không xóa lịch sử.

## 16. Event ordering, duplicate và stale update

Hệ thống phân tán thường giao event ít nhất một lần, có thể duplicate hoặc đến sai thứ tự. Migration không loại bỏ đặc tính đó.

### Mỗi status event nên mang

- Operation ID/resource ID.
- Event ID duy nhất.
- State sequence/version.
- Attempt number.
- Worker/fencing token.
- Event type và schema version.
- Occurred-at và recorded-at.
- Correlation/causation ID.
- Source system và migration lineage.

### Quy tắc xử lý

- Deduplicate theo event ID.
- Reject hoặc quarantine sequence cũ.
- Không dùng timestamp đơn lẻ làm ordering guarantee.
- Validate transition trước khi apply.
- Giữ raw event trong audit/retention scope.
- Reconcile nếu sequence gap.
- Tách event arrival time khỏi business occurrence time.

### Sequence example

Nếu target đã nhận sequence 18 `SUCCEEDED`, sau đó event sequence 16 `RUNNING` đến muộn, target bỏ qua state mutation nhưng vẫn có thể lưu raw event để audit. Nếu nhận sequence 20 mà thiếu 19, operation có thể chuyển sang `RECONCILING` để lấy snapshot mới từ source/provider.

## 17. Transactional outbox và dual-write

Khi một service vừa cập nhật database vừa phát event, có nguy cơ một thao tác thành công còn thao tác kia thất bại.

### Transactional outbox

Trong cùng transaction:
1. Cập nhật operation/resource record.
2. Ghi outbox event.
3. Commit database.
4. Publisher đọc outbox và phát event.
5. Consumer deduplicate event và cập nhật projection.

Điều này giảm tình trạng DB state thay đổi nhưng event bị mất. Nó không tự đảm bảo exactly-once end-to-end; consumer vẫn cần idempotency.

### Dual-write giữa source và target

Nếu migration ghi đồng thời vào hai catalog, một write có thể thành công còn write kia fail. Có thể dùng:
- Single writer + CDC replication.
- Outbox + target projector.
- Write-through orchestrator có retry/reconciliation.
- Temporary freeze và final delta sync.

Không để hai hệ thống cùng là authority mà không có conflict policy. Nếu dual-write bắt buộc, ghi rõ ordering, idempotency, retry và conflict resolution.

## 18. Metadata relationship và graph integrity

Service catalog là graph: component, API, resource, team, system, domain và dependency. Chuyển node mà quên edge sẽ làm catalog trông đủ record nhưng mất topology.

### Quan hệ cần kiểm tra

- Service → owner/team.
- Service → system/domain.
- Service → API/event.
- Workload → runtime profile/provider.
- Service → database/queue.
- Operation → resource/service.
- Resource → environment/cluster/region.
- Approval → operation/change.
- Exception → policy/resource/owner.
- Repository → source template/version.

### Graph migration

1. Migrate entity identities trước.
2. Tạo old-to-new ID map.
3. Migrate relationships sau khi target nodes tồn tại.
4. Kiểm tra dangling edges và duplicate edges.
5. Kiểm tra cardinality và direction.
6. Rebuild indexes/search projections.
7. So sánh dependency graph trước/sau.

Một `dependsOn` edge đảo chiều có thể khiến impact analysis sai. Relationship phải có semantics được document, không chỉ là cặp ID.

## 19. Migration metadata có phân loại nhạy cảm

Metadata có thể chứa owner email, endpoint, data classification, secret reference hoặc internal topology. Di chuyển sang hệ thống mới cần giữ quyền truy cập phù hợp.

### Security controls

- Classify fields trước khi copy.
- Chỉ migrate secret references/IDs, không export secret value nếu không cần.
- Preserve RBAC/ABAC scope và tenant boundaries.
- Validate target permissions trước cutover.
- Encrypt data in transit/at rest theo policy.
- Audit reads, exports, transforms và writes.
- Redact payload/logs.
- Không làm rộng visibility khi đổi namespace/project.
- Retain source snapshot theo retention policy.
- Xóa bản tạm theo quy trình đã duyệt.

### Owner data

Nếu `ownerRef` trỏ tới group không còn tồn tại, không map sang group mặc định. Đưa vào `OWNER_REVIEW_REQUIRED`, notify governance và ngăn resource quan trọng bị nhận ownership sai.

## 20. Migration dry-run và preview

Dry-run giúp phát hiện mapping errors trước khi thay đổi target.

### Report nên có

- Total records và relationships.
- Created/updated/unchanged/skipped.
- Invalid fields và unknown enum values.
- ID collisions.
- Missing owners/dependencies.
- Status mapping ambiguities.
- Sensitive fields excluded/redacted.
- Expected API/provider calls.
- Estimated duration and rate.
- Records requiring manual review.
- Source snapshot/watermark.

### Không chỉ test sample ngẫu nhiên

Chọn sample theo:
- Mỗi resource type.
- Mỗi lifecycle/status.
- Mỗi owner/team/environment.
- Legacy/edge-case schema.
- High criticality.
- Relationships nhiều-nhiều.
- Record có exception/approval.
- Operation đang queued/running/unknown.

Sau sample, chạy full dry-run và review error distribution. Nếu một nhóm record không thể map, cần quyết định explicit: block, quarantine hoặc approved transformation.

## 21. Verification: chứng minh target tương đương theo invariant

Không có một phép so sánh duy nhất phù hợp mọi metadata.

### Verification layers

| Layer | Kiểm tra |
| --- | --- |
| Structural | Count, required fields, uniqueness, nullability |
| Referential | Foreign keys, graph edges, owner/resource refs |
| Semantic | State mapping, units, defaults, lifecycle meaning |
| Temporal | Timestamps, event order, history continuity |
| Operational | Provider resource exists, job state, worker lease |
| Security | Access scope, secret refs, audit |
| Business | Service ownership, deployability, operation outcomes |

### Reconciliation counts

So sánh theo resource type, owner, environment và status. Tổng record bằng nhau không đủ nếu record bị phân loại sai. Dùng count vectors thay vì một total duy nhất.

### Hash/checksum

Có thể tính canonical hash trên field được chọn:
- Normalize field ordering.
- Chuẩn hóa timestamp/units theo contract.
- Exclude volatile fields như `updatedAt` nếu mục tiêu không so sánh chúng.
- Không đưa secrets vào hash report công khai.
- Lưu algorithm, canonicalization version và source snapshot ID.

Hash khác nhau cần được phân loại: legitimate transformation, expected default, missing data hay corruption.

## 22. Semantic verification và business invariants

Một migration có thể pass structural validation nhưng sai semantics.

### Ví dụ invariants

- Số service critical theo team không thay đổi ngoài thay đổi được duyệt.
- Mỗi production service có owner active hoặc exception/orphan status rõ.
- Workload desired profile giữ nguyên trong migration.
- Operation `SUCCEEDED` có provider resource ID và postcondition evidence.
- `CANCELLED` operation không có worker active hoặc resource orphan chưa được xử lý.
- Job checkpoint không vượt input watermark.
- Event consumer offset không bị lùi hoặc bỏ qua message.
- Approval gắn đúng operation và approver.
- Exception scope không rộng hơn source.
- Relationship dependency không mất hoặc đảo chiều.

### Reconciliation output

Mỗi mismatch cần:
- Record/resource ID.
- Source/target value reference.
- Invariant violated.
- Severity.
- Owner.
- Proposed action.
- Resolution evidence.
- Timestamp and audit reference.

Không tự động “sửa” mọi mismatch bằng cách copy source đè target; target có thể đã nhận legitimate updates sau snapshot.

## 23. Shadow-read và dual-read verification

Shadow-read gửi cùng một logical read tới source và target nhưng chỉ một kết quả được trả cho user. Kết quả còn lại dùng so sánh.

### Quy trình

1. Chọn cohort và fields được phép compare.
2. Đọc source theo snapshot/revision.
3. Đọc target theo mapping revision tương ứng.
4. Canonicalize values.
5. Compare structural/semantic fields.
6. Phân loại mismatch và ghi metrics.
7. Không cho shadow path tạo side effects.

### Dual-read trong cutover

Khi target bắt đầu là primary, có thể fallback sang source nếu target thiếu dữ liệu trong thời gian giới hạn. Cần tránh fallback âm thầm che migration defects. Ghi metric, alert và deadline để loại fallback sau khi ổn định.

## 24. Cutover: chuyển source of truth và write authority

Cutover là thời điểm thay hệ thống được quyền quyết định. Cần xác định chính xác reader/writer nào chuyển trước.

### Cutover sequence mẫu

1. Announce freeze/cutover window.
2. Chặn schema changes không liên quan.
3. Capture final source watermark.
4. Apply final CDC/delta.
5. Verify invariants và reconciliation backlog.
6. Quiesce source writers.
7. Switch readers to target.
8. Enable target writer.
9. Verify new writes and observed status.
10. Monitor error/drift.
11. Keep source read-only trong recovery window.
12. Retire source sau sign-off.

### Tránh split-brain

Không để source và target cùng nhận writes độc lập sau cutover. Nếu cần failback, phải có quy trình reverse replication/merge có kiểm chứng và xác định writer authority. DNS switch hoặc config flag đơn lẻ không đủ để chứng minh mọi client đã ngừng ghi source.

## 25. Rollback và roll-forward cho metadata migration

Rollback có thể an toàn trước khi target nhận writes mới. Sau cutover, target có thể chứa dữ liệu mới mà source không có.

| Giai đoạn | Recovery thường phù hợp |
| --- | --- |
| Dry-run | Sửa mapping, chạy lại |
| Backfill chưa cutover | Xóa/quarantine target batch theo migration ID hoặc resume |
| Shadow-read | Giữ source primary, sửa target và compare lại |
| Reader cutover, writer còn freeze | Chuyển reader về source nếu final delta không làm mất dữ liệu |
| Target writer đã bật | Thường cần reverse sync hoặc roll-forward |
| Source đã retired | Restore từ snapshot/backup hoặc phục hồi theo data migration contract |

### Recovery plan cần có

- Last known good snapshot/watermark.
- Current writer authority.
- Target/source revisions.
- Delta direction and conflict policy.
- Operation/job leases.
- Provider resources already created.
- Audit trail.
- Stop conditions and decision owner.
- Reconciliation procedure.

Không xóa target batch nếu operation đã tạo external resource. Metadata rollback không tự xóa resource thật; resource lifecycle cần compensation hoặc reconciliation riêng.

## 26. Job status migration và retry semantics

Operation/job status phải bảo toàn attempt history và retry policy.

### Fields quan trọng

- Operation ID và parent/correlation ID.
- State và state sequence.
- Attempt number/maximum attempts.
- Retryable/non-retryable classification.
- Next retry time/backoff policy.
- Started/updated/completed timestamps.
- Worker/lease/fencing token.
- Checkpoint/progress.
- Input/output references.
- Provider operation/resource IDs.
- Error code, safe message và evidence.
- Cancellation request and completion state.

### Không reset attempt count khi chuyển hệ thống

Nếu một job đã retry 4 lần và max attempts là 5, reset về 0 có thể làm nó chạy thêm nhiều lần, gây duplicate side effects. Giữ retry budget và lịch sử. Nếu target engine có retry semantics khác, map rõ và xin approval cho behavior mới.

### Retry classification

- Transient: network timeout, rate limit, temporary provider failure.
- Permanent: invalid intent, unsupported capability, authorization denied.
- Unknown outcome: request có thể đã thành công ở provider nhưng response mất.
- Manual recovery: cần người xử lý hoặc external dependency.

Unknown outcome cần query/reconcile trước retry. Không coi timeout là bằng chứng provider chưa tạo resource.

## 27. Di chuyển job có checkpoint và progress

Một job dài có thể chạy hàng giờ hoặc nhiều ngày. Chỉ copy phase `RUNNING` là không đủ.

### Checkpoint cần mô tả

- Input dataset/version/watermark.
- Last completed unit/partition.
- Output commit reference.
- Progress unit và total.
- Side effects đã commit.
- Retry-safe boundary.
- Resume token/state format version.
- Code/artifact digest.
- Runtime dependencies.
- Timestamp và checkpoint checksum.

### Safe point

Chỉ handoff tại safe point mà job có thể tiếp tục mà không lặp hoặc bỏ sót công việc. Nếu job không có checkpoint, có thể:
- Chờ job hoàn tất trước cutover.
- Cancel và restart nếu side effects idempotent.
- Tạo compensation/reconciliation.
- Giữ worker cũ xử lý cohort trong thời gian chuyển đổi.

### Checkpoint compatibility

Checkpoint được serialize bởi code version cũ có thể không đọc được bởi code mới. Version hóa checkpoint schema và cung cấp converter hoặc giữ worker compatibility cho checkpoint cũ. Không deserialize untrusted payload tùy tiện.

## 28. Job queue migration

Queue migration có thể dùng broker bridge, mirror topic hoặc drain-and-switch.

### Drain-and-switch

1. Ngừng publish message mới vào queue cũ.
2. Đợi consumer xử lý backlog tới ngưỡng 0/known.
3. Chuyển publisher sang queue mới.
4. Xác minh consumer group offsets và subscriptions.
5. Resume producer/consumer theo cohort.
6. Giữ queue cũ read-only trong replay window.
7. Retire sau khi DLQ/archive đã được xử lý.

### Mirror/bridge

Có thể mirror message sang queue mới trong thời gian chuyển. Cần:
- Stable message ID.
- Partition/key mapping.
- Ordering guarantee.
- Duplicate detection.
- Schema compatibility.
- Offset/watermark mapping.
- DLQ/replay policy.

Mirror có thể tạo duplicate; consumer phải idempotent. Không tự tăng offset hoặc bỏ message chỉ để hai queue có cùng con số.

## 29. Audit và lineage cho mỗi migration

Mọi thay đổi dữ liệu và state cần trace được về nguồn và quy tắc.

### Migration audit record

~~~yaml
migrationId: catalog-move-2026-12
artifact: service-catalog
source:
  system: catalog-v1
  snapshot: snapshot-2026-12-01-01
  watermark: revision-8801
target:
  system: catalog-v2
  schemaVersion: catalog/v3
  revision: revision-8821
transform:
  mappingVersion: catalog-map/v2
  codeDigest: sha256:MIGRATOR_DIGEST
verification:
  structural: PASS
  semantic: PASS
  relationships: PASS
  security: PASS
  observedAt: "2026-12-01T12:00:00Z"
actor:
  type: service
  id: migration-controller
~~~

Không ghi secret values, raw customer payload hoặc sensitive token vào audit. Dùng references và access-controlled evidence.

### Lineage cần bảo toàn

- Source system/record/revision.
- Transform rule version.
- Migrator image/code digest.
- Migration operation ID.
- Target record ID/revision.
- Verification result.
- Manual correction/approver.
- Timestamp and actor identity.

Nếu mapping rule thay đổi, lineage cho biết record nào cần reprocess và bằng logic nào.

## 30. API cho metadata và operation migration

Self-service API có thể cung cấp workflow migration nhưng phải expose state rõ.

### API shape minh họa

~~~text
POST /v1/migrations
GET  /v1/migrations/{migrationId}
POST /v1/migrations/{migrationId}/validate
POST /v1/migrations/{migrationId}/apply
POST /v1/migrations/{migrationId}/pause
POST /v1/migrations/{migrationId}/resume
GET  /v1/migrations/{migrationId}/reconciliation
GET  /v1/operations/{operationId}/history
~~~

### Contract cần có

- Idempotency key cho create/apply.
- Expected source/target revision.
- Owner authorization và scope.
- Dry-run/plan output.
- Async operation ID và polling/event subscription.
- State transition semantics.
- Retry/cancel/pause behavior.
- Conflict/error reason codes.
- Audit and evidence references.
- Rate limits and quotas.

`POST apply` trả HTTP 202 không có nghĩa migration thành công. Client phải theo dõi operation đến terminal state và đọc verification summary.

## 31. Observability trong khi migration

Cần đo cả tiến độ lẫn chất lượng.

### Metrics gợi ý

- Records discovered/processed/created/updated/skipped/failed.
- Relationship count and dangling edges.
- Batch throughput and latency.
- Checkpoint age and resume count.
- Source/target watermark lag.
- CDC lag and duplicate event count.
- State mapping distribution.
- Unknown/unmapped status count.
- Running jobs handed off/paused/reconciled.
- Lease expiry and stale worker rejection.
- Provider orphan resource count.
- Reconciliation mismatch count/age.
- Shadow-read mismatch rate.
- Target API error rate.
- Migration completion and recovery duration.

### Dashboard nên hiển thị

- Migration phase và current owner.
- Source/target snapshot/watermark.
- Batch progress và estimated remaining work.
- State distribution trước/sau.
- Failed/unmapped records và remediation.
- Active leases/worker attempts.
- Verification gates.
- Cutover readiness.
- Rollback/roll-forward status.

Không dùng một progress percentage làm success indicator. 99% record đã copy nhưng 1% còn lại là critical payment services có thể khiến cutover chưa an toàn.

## 32. Data retention và xóa source cũ

Sau cutover, source cũ thường cần được giữ trong recovery/audit window.

### Cần xác định

- Retention period theo data classification.
- Legal/audit hold.
- Backup/snapshot expiry.
- Read-only access và approver.
- Encryption key lifecycle.
- PII/secret deletion requirements.
- Consumer access to historical operation records.
- Disaster recovery restore path.
- Evidence retention for compliance.

### Retire source có kiểm soát

- Chặn new writes.
- Giữ read-only nếu policy cho phép.
- Xác minh backup/restore.
- Xác minh target coverage và reconciliation.
- Thu hồi credentials/service accounts.
- Gỡ replication/CDC.
- Xóa temporary exports/snapshots theo retention.
- Cập nhật catalog/docs/runbooks.
- Lưu decommission record.

Không giữ dữ liệu nhạy cảm vô thời hạn chỉ để tiện rollback. Recovery window và retention phải cân bằng risk, legal obligations và privacy.

## 33. Case study: chuyển catalog và operation status sang control plane mới

**Bối cảnh:** IDP có catalog v1 và workflow engine cũ. Platform muốn chuyển sang catalog v2 và operation API mới. Catalog v1 có 2.400 service/resource records; workflow store có 180 operations terminal, 23 queued, 7 running và 4 unknown.

### Bước 1 — Inventory và source of truth

Team xác định:
- Ownership lấy từ directory-backed team registry.
- Declared runtime profile lấy từ Git/workload spec.
- Observed runtime state lấy từ provider/controller.
- Operation state lấy từ workflow engine.
- Approval state lấy từ governance service.

Không lấy field `is_live` của catalog cũ làm runtime Ready vì semantics của nó chỉ có nghĩa service từng được deploy.

### Bước 2 — Mapping và invariants

- Giữ stable service IDs qua mapping table.
- Chuyển `team_slug` sang `ownerRef`.
- Chuyển runtime class sang profile reference bằng compatibility registry.
- Giữ legacy operation state và map sang target phase.
- Chuyển relationships sau khi entities đã tồn tại.
- Đặt các owner không resolve được vào review queue.

### Bước 3 — Dry-run và snapshot

Tạo consistent snapshot, lưu catalog revision và workflow watermark. Dry-run phát hiện 12 duplicate service names, 9 missing owner refs, 3 invalid profile aliases và 2 operation states không rõ semantics. Các record này được phân loại, không tự map về default.

### Bước 4 — Backfill metadata

Chạy batch có checkpoint. Target catalog lưu source ID, mapping version và lineage. Shadow-read so sánh owner, relationship, lifecycle và runtime references. Team sửa mismatch theo owner approval.

### Bước 5 — Handoff operations

- 180 terminal operations được copy cùng history/evidence, không chạy lại.
- 23 queued operations được chuyển với idempotency keys và next-attempt times.
- 7 running operations được drain tới checkpoint hoặc chờ hoàn tất.
- 4 unknown operations được query provider và đưa vào reconciliation; không retry mù.

### Bước 6 — Cutover

Ngừng source writes, áp dụng final delta, verify graph/invariants, chuyển portal/API readers sang catalog v2 và operation API mới. Target trở thành writer duy nhất. Source giữ read-only trong recovery window.

### Bước 7 — Verification và retirement

- Count và state distribution được đối chiếu theo resource type.
- Owner/relationship invariants pass.
- Provider readback xác nhận operations success.
- Queued/running operations tiếp tục từ đúng checkpoint/lease.
- No duplicate provisioned resources.
- Dashboard hiển thị observed state và migration lineage.
- Sau recovery window, retire source workflow/catalog theo retention policy.

### Bằng chứng hoàn tất

Migration chỉ được sign-off khi structural, semantic, operational và security verification đều đạt; các unknowns có resolution/exception; và service owners xác nhận các service critical.

## 34. Anti-pattern khi di chuyển metadata và job status

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Copy mọi field rồi gọi là migration | Semantics/ownership sai | Source-of-truth và mapping contract |
| Dùng tên service làm identity | Collision và broken references | Stable ID mapping |
| Map unknown state thành SUCCEEDED | Báo thành công giả | UNKNOWN/REVIEW_REQUIRED |
| Copy RUNNING mà không handoff lease | Hai worker chạy cùng operation | Lease/fencing/checkpoint |
| Reset retry count | Side effects lặp quá nhiều | Preserve attempt history/budget |
| Dùng timestamp để giải quyết mọi conflict | Clock skew và stale writes | Sequence/generation/authority |
| Dual-write không reconciliation | Source/target drift | Outbox/CDC/single writer |
| Checkpoint trước data commit | Bỏ sót record sau crash | Commit data rồi checkpoint |
| So sánh mỗi tổng record | Bỏ sót graph/state errors | Counts theo dimension và invariants |
| Đánh dấu success theo worker exit code | Provider resource có thể chưa sẵn sàng | Postcondition/provider readback |
| Cutover khi còn unknown operations | Resource duplicate hoặc mất job | Reconcile hoặc quarantine trước |
| Xóa source ngay sau copy | Không thể phục hồi/điều tra | Recovery window và retention |
| Ghi status từ user input | Status giả mạo | Controller-owned status/evidence |
| Không version mapping rules | Không tái lập được transform | Mapping version và lineage |

## 35. Checklist migration có kiểm chứng

### Discovery và thiết kế

- [ ] Xác định metadata types, operation states và consumers.
- [ ] Source of truth được định nghĩa theo từng field.
- [ ] Stable identity và old-to-new mapping được lưu.
- [ ] Schema/semantics mapping có version.
- [ ] Invariants structural, semantic, operational, security và business được viết.
- [ ] Unknown/unmapped values có quy trình review.
- [ ] Running jobs có lease/checkpoint/handoff strategy.

### Thực thi

- [ ] Consistent snapshot và watermark được ghi.
- [ ] Dry-run báo counts, collisions, missing refs và status ambiguities.
- [ ] Transform idempotent và có checkpoint.
- [ ] CDC/outbox/dual-write có ordering và reconciliation policy.
- [ ] Worker ownership dùng lease/fencing khi cần.
- [ ] Retry, event duplicate và stale status được xử lý.
- [ ] Audit/lineage ghi source, mapping version và target revision.

### Verification và cutover

- [ ] Structural counts/uniqueness/nullability đạt.
- [ ] Relationship graph không có dangling/duplicate edges ngoài dự kiến.
- [ ] Desired/observed/operation/approval states không bị trộn.
- [ ] Business invariants và provider postconditions đạt.
- [ ] Shadow-read mismatch được xử lý.
- [ ] Unknown operations được reconcile hoặc quarantine.
- [ ] Source writer được quiesce và target là writer duy nhất.
- [ ] Rollback/roll-forward dựa trên current writer authority và watermark.

### Sau migration

- [ ] Dashboard theo dõi drift, errors và operation status.
- [ ] Source giữ read-only trong recovery window.
- [ ] Retention, backup/restore và access controls được xác minh.
- [ ] Temporary exports/secrets được xử lý đúng policy.
- [ ] Catalog, runbooks và ownership được cập nhật.
- [ ] Source retirement có approval và audit.
- [ ] Post-migration review ghi lessons và corrective actions.

### Câu hỏi tự luyện

1. Vì sao metadata migration là chuyển cả ý nghĩa, không chỉ chuyển field?
2. Source of truth khác observed state như thế nào?
3. Tại sao một operation RUNNING không thể chỉ được copy sang target rồi tiếp tục?
4. Fencing token giải quyết vấn đề gì khi worker cũ hồi phục sau khi lease hết hạn?
5. Vì sao timestamp đơn lẻ không đủ để xử lý event ordering?
6. Checkpoint cần được commit ở thời điểm nào so với batch data?
7. Làm thế nào phân biệt FAILED với UNKNOWN khi provider response bị mất?
8. Vì sao relationship graph cần được migrate sau khi identity map đã tồn tại?
9. Những invariant nào cần kiểm tra trước cutover?
10. Khi nào rollback metadata migration không còn đơn giản?
11. Vì sao `POST apply` trả HTTP 202 không có nghĩa migration đã thành công?
12. Bằng chứng nào cho phép retire source catalog/workflow an toàn?

**Kết luận:** di chuyển metadata và trạng thái công việc có kiểm chứng đòi hỏi bảo toàn identity, ownership, relationships, provenance, state transitions, retry history và evidence về trạng thái thực tế. IDP cần source-of-truth matrix, schema/state mapping có version, snapshot/watermark, idempotent batch migration, checkpoint, lease/fencing cho job đang chạy, reconciliation và verification theo invariant. Chỉ chuyển writer authority sau khi target được đối chiếu về cấu trúc, semantics, operations và security; giữ source theo recovery/retention policy rồi mới retire. Khi trạng thái được xem như một hợp đồng có nguồn gốc và bằng chứng, platform có thể thay hệ thống catalog/workflow mà không tạo success giả, job trùng hoặc resource mồ côi.
