# Chọn gọi API, webhook, sự kiện hoặc đối soát định kỳ theo bài toán

Một **Internal Developer Platform (IDP)** tốt giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn mà không phải hiểu chi tiết Git provider, CI, Kubernetes hay cloud. Phía sau nút **Create service** hoặc **Deploy**, nền tảng cần yêu cầu hệ thống khác thực hiện thay đổi, tiếp nhận tín hiệu trạng thái, thông báo cho nhiều thành phần và kiểm tra xem tài nguyên thật đã đạt điều kiện mong muốn chưa.

Bốn cơ chế phổ biến là **gọi API (request/response)**, **webhook**, **sự kiện qua broker hoặc stream (event-driven messaging)** và **đối soát định kỳ (periodic reconciliation)**. Chúng khác nhau ở ai chủ động giao tiếp, bảo đảm khi giao nhận, độ trễ, độ phụ thuộc và cách kiểm chứng kết quả. Chọn sai cơ chế có thể làm job bị kẹt khi worker restart, mất tín hiệu khi webhook không đến, tạo database trùng do retry hoặc báo Deploy thành công trong khi ứng dụng chưa chạy đúng phiên bản.

Bài học thuộc chương **Tích hợp hệ thống** của mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Trong bối cảnh thiết kế IDP **như một sản phẩm nội bộ**, mục tiêu là dùng service catalog, template, self-service API, policy guardrails và quy trình vận hành để tích hợp hệ thống bên dưới theo cách **có thể dự đoán, bảo mật, quan sát và phục hồi**. Bài giải thích cách chọn từng cơ chế theo yêu cầu nghiệp vụ, rồi phối hợp khi một cơ chế không đủ bảo đảm.

## 1. Chọn theo ngữ nghĩa công việc, không theo công nghệ quen dùng

Cùng một đối tượng `orders-api` có thể phát sinh những nhu cầu tích hợp khác nhau:

| Nhu cầu | Bản chất | Cơ chế nên xem xét |
| --- | --- | --- |
| Developer yêu cầu tạo repository | **Command:** đề nghị thay đổi có quyền | Gọi API qua Git adapter |
| Portal cần xem database đã tồn tại chưa | **Query:** đọc trạng thái có thẩm quyền | API đọc trực tiếp hoặc projection có freshness |
| CI báo run build hoàn tất | **Notification:** hệ thống ngoài thông báo | Webhook được xác thực |
| Service được đăng ký và nhiều consumer cần biết | **Domain event:** sự thật nghiệp vụ đã commit | Transactional outbox và broker |
| Worker timeout sau khi gọi CreateDatabase | **Unknown outcome:** có thể đã có side effect | API observe + reconciliation |
| Controller cần giữ Deployment theo revision mong muốn | **Desired/observed convergence** | Watch/event để đánh thức và reconcile |
| Catalog projection bị mất owner-change event | **Repair:** phục hồi từ nguồn chính | Periodic reconciliation |

**Điểm quan trọng:** API, webhook, event và reconciliation **không phải bốn lựa chọn luôn loại trừ nhau**. Một workflow có thể gọi API để submit, nhận webhook để biết sớm, dùng event để fan-out nội bộ và định kỳ reconcile để xác minh trạng thái thật khi thông báo bị mất.

### Command, event và observation khác nhau

- **Command** yêu cầu một hành động như `ProvisionDatabase`, có target, người yêu cầu, quyền, deadline và trạng thái tiếp nhận.
- **Event** diễn tả một sự thật đã xảy ra ở nguồn có thẩm quyền, như `ServiceRegistered` sau khi catalog commit thành công.
- **Observation** là bằng chứng trạng thái resource đang được đọc, như database `CREATING` hoặc Deployment có `observedGeneration=12`.

Không phát `DatabaseReady` khi provider mới trả `202 Accepted` và đang tạo resource. Tên event và trạng thái workflow phải phản ánh điều kiện thực sự đã đạt.

## 2. So sánh bốn cơ chế theo cùng một hệ tiêu chí

| Tiêu chí | Gọi API | Webhook | Broker/event stream | Periodic reconciliation |
| --- | --- | --- | --- | --- |
| Ai chủ động? | Caller | Hệ thống ngoài push | Producer publish sau thay đổi | Scheduler/controller đọc lại |
| Kiểu giao tiếp | Request → response | HTTP callback đến ingress | Publish → broker → consumer | Read/compare, có thể repair |
| Phù hợp | Command, query, check | Provider notification | Decoupling, fan-out | Hội tụ, drift, khôi phục tín hiệu mất |
| Độ trễ | Theo request | Theo provider delivery | Theo producer/broker/consumer lag | Theo tần suất scan |
| Coupling runtime | Caller phụ thuộc nguồn đích | Endpoint nhận phụ thuộc nguồn gửi | Tách producer khỏi consumer | Phụ thuộc API đọc nguồn thật |
| Duplicate/retry | Caller có thể gửi lại | Provider có thể gửi lại | Broker thường có redelivery | Mỗi scan thấy lại cùng trạng thái |
| Thứ tự | Một request riêng | Không mặc định đảm bảo | Có thể theo key/partition | Dựa trên state lúc quan sát |
| Dữ liệu hiện hành | Có nếu API đọc authoritative | Chỉ notification | Event history cần projection | Rất phù hợp nếu API quan sát tin cậy |
| Rủi ro chính | Timeout mơ hồ, coupling | Replay/giả mạo/mất webhook | Schema/backlog/order | Poll storm, eventual consistency |

Bảng chỉ mô tả hành vi điển hình. **Không mặc định** mọi provider có webhook đáng tin, mọi broker bảo đảm thứ tự toàn cục hoặc mọi read API có strong consistency. Cần kiểm contract thật của hệ thống bên dưới và công bố giới hạn của adapter.

## 3. Bộ câu hỏi ra quyết định trước khi tích hợp

Với mỗi điểm nối vào Git, CI, cloud hay Kubernetes, hãy trả lời:

1. **Cần ra lệnh hay chỉ cần biết?** Command, query, notification, event hay desired-state convergence?
2. **Ai có thẩm quyền?** Catalog cho service owner, Git/CRD cho desired revision, Kubernetes/cloud cho observed state?
3. **Ai chủ động?** IDP gửi lệnh, hay provider báo một thay đổi không dự đoán chính xác thời điểm?
4. **Kết quả cần nhanh tới đâu?** Vài giây cho validation hay vài phút để resource đạt Ready?
5. **Nếu thông báo mất thì sao?** Có API để tra cứu lại trạng thái hiện hành không?
6. **Gửi lại lệnh có an toàn không?** Có idempotency token, resource key ổn định và owner/version precondition?
7. **Fan-out bao nhiêu consumer?** Một workflow hay nhiều projection/compliance/analytics?
8. **Nguồn hỗ trợ những gì?** Webhook, polling status, watch/change cursor, pagination, sequence, rate limit?
9. **Rủi ro side effect?** Read-only hay deploy production/delete database?
10. **Khả năng phục hồi thế nào?** Durable inbox/outbox, job store, retry, deadline và operator action?

~~~mermaid
flowchart TD
    A["Xác định nhu cầu"] --> C{"Command hoặc query trực tiếp?"}
    C -->|Có| API["API qua adapter"]
    C -->|Không| N{"Nguồn hỗ trợ push notification?"}
    N -->|Có| WH["Webhook ingress: verify + durable inbox"]
    N -->|Không| POLL["Polling/watch theo source contract"]
    API --> L{"Write async hoặc outcome không rõ?"}
    L -->|Có| VER["Verify/reconcile observed state"]
    L -->|Không| RES["Đánh giá completion contract"]
    WH --> BUS["Normalize + broker nếu cần fan-out"]
    POLL --> VER
    BUS --> VER
    RES --> DONE["Persist outcome + audit"]
    VER --> DONE
~~~

Đây là **hướng dẫn chọn ban đầu**, không phải một quy tắc áp dụng tuyệt đối. Provider có webhook vẫn có thể cần reconciliation; một query nhanh không nhất thiết cần broker.

## 4. Gọi API: phù hợp với lệnh, truy vấn và precondition rõ

API request/response là lựa chọn tự nhiên khi:
- Developer gửi yêu cầu self-service.
- Workflow muốn gọi `EnsureRepository` hoặc `ProvisionDatabase`.
- Adapter cần `DescribeResource` để xác minh owner/UID/trạng thái.
- Một bước cần xác nhận schema, capability hoặc quota.
- Thao tác ghi cần expected version, ETag/CAS, idempotency và quyền rõ ràng.

Ví dụ nhận yêu cầu:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-api-71
Content-Type: application/json

{
  "serviceId": "billing-api",
  "template": "http-service",
  "environment": "dev"
}
~~~

API ghi job, step state và outbox trong transaction rồi mới trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-71
Content-Type: application/json

{
  "operationId": "op-71",
  "status": "ACCEPTED"
}
~~~

**`202 Accepted` không đồng nghĩa repository/database đã tạo hoặc deployment đã Ready.** Nó chỉ nên được trả khi IDP đã tiếp nhận bền vững ý định; worker và observer tiếp tục thực thi và xác minh.

### Đồng bộ và bất đồng bộ là hai contract khác nhau

| Kiểu | Ví dụ | Hành vi phù hợp |
| --- | --- | --- |
| Synchronous query | `GET /repos/{id}` | Timeout ngắn, quyền phù hợp, freshness rõ |
| Synchronous validation | Kiểm profile/owner/policy | Lỗi rõ, không side effect |
| Synchronous write | Cập nhật catalog với CAS | Commit trước response và có version |
| Asynchronous write | `CreateDatabase → 202 + requestId` | Lưu request ID, observe đến completion |
| Long-running rollout | Deploy qua GitOps | Ghi desired revision rồi kiểm rollout, không giữ HTTP request lâu |

Một provider có thể nhận lệnh ngay nhưng hoàn thành sau nhiều phút. Hợp đồng IDP cần tách `submit` và `observe` thay vì chờ HTTP cho đến khi Ready.

## 5. API timeout: phản hồi thất bại không chứng minh side effect chưa xảy ra

Ví dụ:

~~~text
09:00:00  IDP -> Cloud API: CreateDatabase(opKey=op71:db)
09:00:02  Cloud nhận lệnh và bắt đầu tạo database
09:00:05  Response mất do network timeout
09:00:30  Provider hoàn tất tạo database
09:01:00  Retry bằng một tên khác có thể tạo database thứ hai
~~~

Vì vậy sau timeout của lệnh ghi, worker phải lưu `UNKNOWN_OUTCOME/VERIFYING` rồi tra provider theo operation key, resource ID hoặc request ID. Không thêm suffix ngẫu nhiên khi gặp `AlreadyExists`; cần kiểm owner, account, region và spec của resource hiện có.

Các tầng timeout cần tách biệt: API admission, provider call, step deadline, operation deadline, resource readiness deadline và lease/visibility timeout. Hết lease không có nghĩa cloud đã hủy lệnh tạo DB.

### API write cần concurrency control

Nếu hai operation cùng sửa catalog entity hoặc desired deployment, cần expected version/ETag/CAS hoặc resource serialization. `409 Conflict` không nên bị xem là lỗi mạng để retry đến khi ghi được. Phải đọc lại **ý định hiện hành** và policy, tránh job cũ ghi đè job mới.

## 6. Webhook: để hệ thống ngoài báo tín hiệu kịp thời

Webhook phù hợp khi hệ thống bên dưới chủ động thông báo:
- Git provider có PR/repository update.
- CI service báo pipeline/build complete.
- Cloud provider có callback long-running operation.
- Approval/identity system báo quyết định hoặc group membership thay đổi.
- SaaS quản trị gửi trạng thái mà IDP khó đoán thời điểm.

~~~mermaid
sequenceDiagram
    participant CI as CI provider
    participant IN as IDP webhook ingress
    participant DB as Durable inbox
    participant W as Event consumer
    participant JOB as Workflow store
    participant P as CI API

    CI->>IN: POST build completed + signature
    IN->>IN: Verify sender, signature, schema, limits
    IN->>DB: Commit event ID + correlation + payload an toàn
    DB-->>IN: Commit OK
    IN-->>CI: 2xx ACK
    W->>DB: Claim pending event
    W->>JOB: Match runId, operation, attempt
    W->>P: Verify current run nếu cần
    P-->>W: Status + artifact digest
    W->>JOB: Conditional transition + outbox
~~~

**Ingress nên ACK sau khi đã lưu tín hiệu bền vững**, không phải chỉ sau khi parse JSON trong RAM. HTTP 2xx từ ingress có thể chỉ nghĩa **đã tiếp nhận notification**; consumer xử lý nghiệp vụ ở pha sau.

## 7. Webhook là đầu vào không tin cậy cho đến khi xác minh

Một webhook có thể tự khai `operationId=op-71` và `status=SUCCEEDED`. Nếu tin trực tiếp, IDP có thể mở bước deploy production trái policy.

Các kiểm soát:
1. Xác thực chữ ký HMAC, mTLS hoặc cơ chế của provider.
2. Kiểm integration binding/tenant/account/repository/project.
3. Chống replay bằng event ID và timestamp/nonce nếu contract có.
4. Validate schema/version, Content-Type, kích thước và event type.
5. Liên kết provider request ID/run ID đến operation đã lưu, không tin job ID tự khai.
6. Kiểm **source authority**: Git webhook không có quyền đổi catalog owner khi catalog governance là nguồn chính.
7. Redact token, password và payload nhạy cảm trong log.
8. Tách ingress role chỉ nhận/lưu khỏi worker role có quyền tạo/xóa resource.
9. Rate/size limits để chống quá tải và chi phí ingest bất thường.
10. Audit những event được áp, bỏ qua, xử lý trùng hoặc bị quarantine.

**Authenticity khác authority:** chữ ký xác minh nguồn gửi, không trao quyền quyết định mọi dữ liệu mà payload đề cập. Cũng không cho webhook chỉ định URL tùy ý để worker có cloud credential gọi theo, tránh nguy cơ SSRF/confused deputy.

## 8. Webhook duplicate, callback muộn và sai thứ tự

Một run có thể phát các tín hiệu sau:

~~~text
e-12: pipeline RUNNING
e-14: pipeline SUCCEEDED
e-13: pipeline FINISHING (đến sau e-14)

Không được chuyển SUCCEEDED về RUNNING chỉ vì e-13 nhận sau.
~~~

Giải pháp:
- Inbox key `(integrationId, source, eventId)` khi event ID đáng tin.
- Correlate run ID, request ID, step attempt, desired revision.
- Không dùng thời điểm nhận làm thứ tự nghiệp vụ.
- Nếu thiếu sequence đáng tin, đọc API lấy state hiện hành.
- State machine chặn terminal transition lùi.
- Callback của job canceled/superseded vẫn có thể là evidence side effect, nhưng không hồi sinh job.
- Có scheduled resync khi callback bị mất hoặc cửa sổ retry của provider hết hạn.

~~~sql
CREATE TABLE webhook_inbox (
    integration_id       TEXT NOT NULL,
    source               TEXT NOT NULL,
    event_id             TEXT NOT NULL,
    event_type           TEXT NOT NULL,
    schema_version       TEXT,
    provider_request_id  TEXT,
    received_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    event_payload        JSONB NOT NULL,
    processing_status    TEXT NOT NULL DEFAULT 'RECEIVED',
    processed_at         TIMESTAMPTZ,
    PRIMARY KEY (integration_id, source, event_id)
);
~~~

Đây là schema **minh họa**; production cần tenant isolation, retention, claim/fencing, indexes, giới hạn payload và bảo mật dữ liệu. Inbox chỉ giúp chống duplicate delivery; không tự xử lý stale generation hoặc authorization.

## 9. Event broker/stream: fan-out sự thật đã commit

Khi một thay đổi nghiệp vụ **đã commit** và nhiều hệ thống cùng cần biết, event broker phù hợp hơn việc service A gọi HTTP lần lượt sang B, C, D:

- Service đã đăng ký: portal search, docs index, compliance và analytics nhận thông báo.
- Release approved: deployment scheduling, audit và notification cùng cập nhật.
- Resource provisioned: inventory, cost attribution và dashboard cần biết.
- Ownership transfer committed: policy projection, Git/CI permission sync và on-call automation nhận tín hiệu.

~~~mermaid
flowchart LR
    AUTH[("Authoritative IDP state")] --> OUT[("Transactional outbox")]
    OUT --> RELAY["Outbox relay"]
    RELAY --> BUS[("Event broker / stream")]
    BUS --> CAT["Catalog index"]
    BUS --> INV["Resource inventory"]
    BUS --> AUD["Audit/compliance"]
    BUS --> UI["Notification / portal"]
    BUS --> MET["Analytics"]
~~~

Broker giảm coupling vì producer không phải chờ mọi consumer. Nhưng nó thêm trách nhiệm: schema evolution, consumer lag, retention, ordering, DLQ, ACL, replay và monitoring.

### Đặt tên event theo sự thật

Phát `ServiceRegistered` sau khi catalog authority commit. Nếu mới có request, dùng `ServiceRegistrationRequested` hoặc `Accepted`. Phát `DatabaseReadyVerified` chỉ sau khi điều kiện provider/owner/spec được xác minh; không phát khi mới nhận HTTP 202.

## 10. Event envelope, scope và schema

Ví dụ event nội bộ:

~~~json
{
  "eventId": "evt-8fb",
  "eventType": "platform.service.registered",
  "eventVersion": 2,
  "producer": "idp-service-catalog",
  "tenantId": "tenant-a",
  "aggregateType": "Service",
  "aggregateId": "billing-api",
  "aggregateRevision": 17,
  "occurredAt": "2026-12-01T09:00:00Z",
  "correlationId": "corr-op-71",
  "causationId": "op-71",
  "data": {
    "serviceId": "billing-api",
    "ownerTeamId": "team-payments",
    "catalogRevision": "cat-r17"
  }
}
~~~

Schema **giả định**, không phải định dạng chung của mọi broker. Các trường quan trọng:
- `eventId` để dedup; `eventType/version` là hợp đồng consumer.
- `aggregateId/revision` để nhận biết ordering theo đối tượng nếu authority cấp revision.
- `occurredAt` để điều tra, không tự quyết định thứ tự nếu clock lệch.
- `correlationId/causationId` để trace golden path xuyên hệ thống.
- `tenantId` để hỗ trợ isolation, nhưng phải xác minh nguồn và quyền.
- `data` tối thiểu; không phát tokens, secrets, passwords hoặc toàn bộ SDK payload.

Khi đổi schema, cần compatibility tests và quy trình versioning. Không âm thầm đổi nghĩa `ResourceCreated` từ “provider đã nhận” sang “ứng dụng đã Ready”. Consumer cũ có thể xử lý sai dù JSON không đổi cấu trúc.

## 11. Transactional outbox chống lỗ hổng commit rồi chết trước publish

Phản ví dụ:

~~~text
1. INSERT service vào database.
2. COMMIT.
3. Publish ServiceRegistered vào broker.
Nếu tiến trình chết giữa bước 2 và bước 3, service tồn tại nhưng event mất.
~~~

Giải pháp: ghi trạng thái và outbox trong **cùng transaction**:

~~~sql
BEGIN;

INSERT INTO services (tenant_id, service_id, owner_team_id, revision)
VALUES (:tenant_id, :service_id, :owner_team_id, 1);

INSERT INTO outbox_events (
    id, aggregate_type, aggregate_id, event_type, payload, created_at
)
VALUES (
    :event_id, 'Service', :service_id,
    'ServiceRegistered', :event_payload, now()
);

COMMIT;
~~~

Relay sau đó publish những outbox events chưa gửi. Nếu publish thành công nhưng relay chết trước khi mark published, message có thể phát lần hai. **Outbox không mang lại exactly-once trên toàn chuỗi**; consumer phải xử lý duplicate.

~~~sql
BEGIN;

INSERT INTO consumed_events (consumer_name, event_id)
VALUES (:consumer, :event_id)
ON CONFLICT DO NOTHING;

-- Chỉ xử lý update projection nếu event được claim lần đầu,
-- có thẩm quyền cho field và còn đúng aggregate revision.

COMMIT;
~~~

SQL chỉ minh họa ý tưởng; thực tế cần kiểm row counts, transaction isolation, retry khi DB conflict và ràng buộc tenant.

## 12. Ordering của event có phạm vi, không có thứ tự chung cho mọi nguồn

Giả sử catalog phát:
- `OwnerChanged(service=orders-api, revision=41, owner=A)`
- `OwnerChanged(service=orders-api, revision=42, owner=B)`

Nếu consumer nhận revision 42 rồi mới 41, **không ghi owner trở lại A**. Có thể chọn partition key `tenantId/serviceId` nếu broker bảo đảm order theo partition/message group. Tuy nhiên:

- Nhiều producer không nhất thiết xuất bản đúng thứ tự commit.
- Redelivery/replay có thể mang event cũ đến sau.
- Consumer chạy song song có thể áp dữ liệu ngoài thứ tự nếu thiếu guard.
- Callback cloud/Git/K8s không có global sequence dùng chung.
- Git commit SHA không có quan hệ lớn-hơn/nhỏ-hơn theo chuỗi; token Kubernetes `resourceVersion` không nên so tùy tiện ngoài semantics API.

Khi nguồn không có comparator đáng tin, event nên là **invalidation/wake-up signal** để consumer đọc lại authoritative state. Đừng dùng `last event received wins` cho catalog owner, desired revision hoặc quyền.

## 13. Event chỉ là bằng chứng trong phạm vi thẩm quyền của nguồn

| Sự kiện | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| `BuildSucceeded` | CI run hoàn tất theo CI | Artifact được phê duyệt deploy production |
| `ReleaseApproved` | Approval đã commit theo policy | Approval còn hiệu lực lúc worker thực thi |
| `DesiredRevisionCommitted` | Desired state đã được ghi | Cluster đã sync và Ready |
| `DeploymentReadyObserved` | Observer từng thấy một revision Ready | Revision hiện hành vẫn Ready |
| `DatabaseProvisioningAccepted` | Provider nhận thao tác | Database đã dùng được |
| `ServiceOwnerChanged` | Catalog authority đổi owner | Git/cloud IAM đã đồng bộ |
| `PreviewExpired` | TTL đến hạn | Có quyền xóa resource chứa dữ liệu |

Một notification hoặc event có thể đánh thức workflow, nhưng **policy và completion contract** phải được kiểm tại điểm thực thi/verify phù hợp. Không dùng event `PreviewExpired` làm giấy phép xóa mọi namespace theo tên.

## 14. Đối soát định kỳ: tìm sự thật khi tín hiệu bị mất hoặc trạng thái trôi

Periodic reconciliation đọc desired state, catalog/resource inventory và observed state để phát hiện:
- Resource đúng owner và version đã được tạo chưa?
- Deployment đã đạt desired generation/Ready?
- Job `VERIFYING` có provider request còn chưa xác minh?
- Webhook nào bị mất khi ingress/broker down?
- Catalog projection có stale so với authority?
- Resource nào tồn tại ở provider nhưng không liên kết operation/owner?
- Drift nào do thao tác ngoài IDP hoặc controller khác?

~~~mermaid
flowchart TD
    TIMER["Durable resync timer"] --> SCAN["Bounded scan resource keys"]
    SIGNAL["Webhook/event/watch"] --> SCAN
    SCAN --> DES["Read desired state + owner/policy"]
    DES --> OBS["Observe authoritative provider state"]
    OBS --> CMP{"Compare theo completion contract"}
    CMP -->|Matched/Ready| OK["Persist evidence / no-op"]
    CMP -->|Đang hội tụ| WAIT["Schedule next check"]
    CMP -->|Outcome chưa rõ| VERIFY["Verify request ID + resource UID"]
    CMP -->|Drift có thể sửa| GUARD{"Owner/rights/version hợp lệ?"}
    GUARD -->|Có| APPLY["Guarded reconcile"]
    GUARD -->|Không| BLOCK["Needs action / quarantine"]
    CMP -->|Unknown owner hoặc dữ liệu nhạy cảm| BLOCK
    APPLY --> WAIT
~~~

**Reconciliation không đồng nghĩa mutate.** Nhiều lần chỉ đọc và so sánh. Với field không thuộc IDP sở hữu, hoặc xóa tài nguyên chứa dữ liệu/backup, hành động đúng có thể là báo drift và chờ approval.

## 15. Polling, watch và adaptive resync

| Cơ chế quan sát | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Poll từng resource | Đơn giản, dễ giới hạn retry | Nhiều API calls nếu số resource lớn |
| List + pagination | Phù hợp inventory/full resync | Độ trễ snapshot, quota và xử lý pagination |
| Watch/change stream | Có tín hiệu thay đổi nhanh | Reconnect/relist khi connection mất/compaction |
| Webhook + targeted read | Tín hiệu sớm, kiểm chứng state | Duplicate/late/missed callbacks |
| Periodic full resync | Phát hiện drift/orphan không có event | Tốn quota, cần batch, rate budget |

Kubernetes watch là ví dụ: client có thể nhận event resource thay đổi nhưng phải thiết kế reconnect/relist và xử lý event mất/compacted theo API. Không tạo webhook riêng cho mọi Pod event nếu watch và controller đã giải quyết tốt; chỉ thêm thành phần khi có nhu cầu fan-out liên hệ thống.

### Điều chỉnh tần suất dựa trên giai đoạn

Ngay sau submit CreateDatabase, verifier có thể kiểm nhanh hơn; sau khi resource Ready và đã giao cho lifecycle controller, có thể poll chậm hơn. Khi provider `429/503`, giảm tần suất, backoff/jitter và tôn trọng `Retry-After`. Không đặt một cron “quét mọi tài nguyên mỗi giây” cho toàn cloud account.

Một HTTP `404` ngay sau create không phải bằng chứng chắc chắn provider chưa nhận lệnh: **eventual consistency** khiến lệnh ghi và read view cập nhật khác thời điểm. Cần provider operation-status API và idempotency semantics để phân biệt `NOT_FOUND_PENDING` với `CONFIRMED_NOT_APPLIED`.

## 16. Lịch verify phải bền vững thay vì ngủ trong worker

Không nên giữ worker qua một vòng ngủ hàng phút:

~~~python
# Phản ví dụ: trạng thái chính nằm trong tiến trình.
while not provider_is_ready():
    await sleep(10)
~~~

Thay vào đó, lưu trạng thái verify:

~~~json
{
  "operationId": "op-71",
  "stepKey": "provision_database",
  "status": "VERIFYING",
  "providerRequestId": "req-1009",
  "resourceKey": "tenant-a/billing-api/dev/database",
  "desiredGeneration": 7,
  "nextVerifyAt": "2026-12-01T09:10:15Z",
  "verificationDeadlineAt": "2026-12-01T09:20:00Z",
  "attempts": 4,
  "lastObservation": {
    "state": "CREATING",
    "observedAt": "2026-12-01T09:10:00Z"
  }
}
~~~

Scheduler chọn batch đến hạn; verifier claim bằng lease/fencing rồi đọc provider. Khi restart, `nextVerifyAt` vẫn ở database:

~~~sql
SELECT operation_id, step_key, resource_key
FROM verification_tasks
WHERE status IN ('VERIFYING', 'WAITING_CONVERGENCE')
  AND next_verify_at <= now()
  AND deadline_at > now()
ORDER BY next_verify_at
FOR UPDATE SKIP LOCKED
LIMIT 100;
~~~

Đây là SQL phác thảo: cần transaction/claim, indexes, quyền tenant, timeout và giới hạn số task xử lý. Sau outage, không gửi đồng thời hàng nghìn request chỉ vì chúng đều đến hạn.

## 17. Mô hình phối hợp: API submit, webhook đánh thức, reconcile xác nhận

Đây là mẫu phổ biến cho **long-running cloud operations**:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP API
    participant DB as Job + outbox
    participant W as Worker/adapter
    participant P as Cloud provider
    participant H as Webhook ingress
    participant V as Verifier/reconciler
    participant UI as Portal

    Dev->>API: Provision database
    API->>DB: Commit job + intent
    API-->>Dev: 202 + operationId
    DB-->>W: Dispatch qua outbox/queue
    W->>P: CreateDatabase(opKey=stable)
    P-->>W: 202 + providerRequestId
    W->>DB: SUBMITTED/VERIFYING + nextVerifyAt
    P-->>H: Provider event, nếu hỗ trợ
    H->>DB: Verify + durable inbox
    DB-->>V: Wake verification
    V->>P: Describe operation/resource
    P-->>V: AVAILABLE + owner/tier/region
    V->>DB: Commit verified READY + outbox
    UI->>DB: GET operation status
    DB-->>UI: SUCCEEDED + evidence
~~~

Nếu webhook không đến, durable timer vẫn chạy. Nếu callback đến nhưng provider chưa hội tụ, verifier chờ và đọc lại. Nếu response Create mất, stable operation key và resource identity giúp lookup. Mẫu này **dùng push để giảm độ trễ, pull để xác minh và phục hồi**.

### Không nhất thiết mọi bước cần cả bốn

Một API query đơn giản không cần broker. Một event audit nội bộ sau commit có thể không cần webhook. Controller đã có watch và resync có thể không cần thêm webhook proxy. Chỉ thêm cơ chế khi nhu cầu fan-out, độ trễ, quyền, phục hồi hoặc freshness cho thấy lợi ích rõ.

## 18. Ví dụ IDP 1: tạo repository và đăng ký service catalog

Lộ trình `CreateService` minh họa:

1. API nhận ý định, kiểm identity, owner từ catalog, template revision và idempotency.
2. Workflow gọi Git adapter `EnsureRepository` bằng repository key, owner và template commit ổn định.
3. Git API trả repo ID hoặc conflict/`AlreadyExists`.
4. Adapter đọc repo thực, kiểm owner, template revision, default branch và các guardrail cần thiết.
5. Workflow ghi resourceRef/evidence rồi gọi catalog authority đăng ký entity.
6. Catalog transaction commit entity cùng outbox `ServiceRegistered`.
7. Broker phân phối event đến search index, portal notification, compliance, analytics.
8. Periodic reconciliation đối chiếu catalog entity ↔ Git repo ID/owner/URL và phát hiện drift.

| Việc cần làm | Cơ chế chính | Lý do |
| --- | --- | --- |
| Tạo repository | API qua adapter | Command có precondition và kết quả rõ |
| Repo permission/branch thay đổi ngoài IDP | Git webhook nếu có | Tín hiệu nhanh từ provider |
| Catalog entity đã commit | Domain event qua outbox | Nhiều consumer cập nhật |
| Repo bị xóa, webhook mất | Periodic reconciliation | Đọc lại authority và resource thật |

**Tránh đồng bộ hai chiều không có chủ sở hữu.** Nếu catalog là authority của `ownerTeamId`, Git webhook không được overwrite field đó; nó chỉ tạo drift/proposal. Nếu Git metadata là authority được chọn, portal phải tạo PR/chờ ingestion thay vì sửa catalog database trực tiếp.

## 19. Ví dụ IDP 2: CI pipeline, artifact và release approval

~~~mermaid
flowchart LR
    G["Git commit"] --> CI["CI build/test/scan"]
    CI --> WH["BuildCompleted webhook"]
    WH --> IN[("Inbox + verification")]
    IN --> V["GET CI run + artifact digest"]
    V --> EV["BuildVerified event"]
    EV --> AP["Release policy/approval"]
    AP --> DS[("Desired release")]
    DS --> CTRL["Deployment controller"]
    CTRL --> OBS["Runtime observed state"]
~~~

Lựa chọn cơ chế:
- **API:** yêu cầu chạy pipeline hoặc đọc build run/artifact theo run ID.
- **Webhook:** CI báo hoàn tất để tránh polling quá thường xuyên.
- **Domain event:** IDP phát `BuildArtifactVerified` sau khi kiểm run ID, commit, digest, provenance; các consumer tiếp tục theo quyền.
- **Reconciliation:** tìm webhook bị mất, kiểm pipeline config và artifact thực tế.

**Không để webhook `BuildSucceeded` tự động deploy production chỉ vì nó chứa service name.** Cần kiểm artifact digest, release approval và desired revision. Pipeline thành công không có nghĩa Deployment đã Ready.

### Tại sao artifact digest thay vì tag?

Tag có thể được gắn lại; digest xác định nội dung artifact theo cách registry cung cấp. Artifact được approved phải gắn commit, build run, provenance và digest; release desired state dùng digest đã duyệt; observer kiểm revision/digest đang chạy. Mỗi bước có nguồn thẩm quyền riêng.

## 20. Ví dụ IDP 3: Kubernetes/GitOps — watch cho nhanh, reconcile để đúng

Kubernetes controller thường vận hành theo desired-state reconciliation: đọc trạng thái mong muốn, quan sát trạng thái thực rồi áp điều chỉnh có kiểm soát. Watch giúp phản ứng nhanh, nhưng controller vẫn cần relist/resync khi kết nối ngắt hoặc event bị bỏ qua.

Một golden path:
1. Developer gửi lệnh Deploy qua self-service API; policy kiểm service owner, environment, artifact và approval.
2. Workflow ghi desired revision trong Git/CRD/release store có version.
3. GitOps/controller nhận watch/event hoặc quét lại desired state.
4. Controller cập nhật resource Kubernetes thuộc field ownership của nó.
5. Verifier kiểm desired image/digest, observed generation, ReplicaSet/Pod readiness và endpoint nếu contract yêu cầu.
6. Khi đúng điều kiện, job ghi verified evidence và thông báo.
7. Lifecycle reconciler tiếp tục kiểm drift về sau.

~~~mermaid
flowchart TD
    APP["IDP Deploy command"] --> REV[("Desired revision 42")]
    REV --> WATCH["Watch/event wake"]
    WATCH --> REC["Reconciler đọc latest desired"]
    RESYNC["Periodic resync"] --> REC
    REC --> K["Kubernetes Deployment"]
    K --> OBS["Observed generation/image/conditions"]
    OBS --> CMP{"Đúng revision 42 và Ready?"}
    CMP -->|Có| DONE["Verified deploy"]
    CMP -->|Chưa| WAIT["Tiếp tục chờ / điều tra"]
~~~

### Vì sao không chỉ dựa vào Kubernetes watch?

Watch có thể bị ngắt, event đến trễ hoặc phản ánh nhiều phiên bản. Khi restart phải relist và kiểm state theo semantics của API; không dùng event arrival time làm desired generation. Một `Deployment.status.observedGeneration` phù hợp và `readyReplicas` đầy đủ là bằng chứng quan trọng, nhưng nếu IDP hứa **URL truy cập được** còn cần kiểm Ingress/Service/TLS/health phù hợp.

### Tránh hai writer cùng trường

Nếu GitOps đã quản lý `spec.image`, workflow không nên đồng thời patch trực tiếp Deployment bằng một adapter khác. Hai writer có thể giằng co. Chọn một nguồn desired state và field owner, dùng version/resourceVersion/SSA theo khả năng Kubernetes thực tế và so desired generation trước khi ghi.

## 21. Ví dụ IDP 4: cloud database không hỗ trợ webhook

Giả sử cloud provider chỉ có `CreateDatabase`, `GetOperation` và `DescribeDatabase`.

Phương án thích hợp:
- API submit trả provider request ID.
- Lưu `SUBMITTED/VERIFYING`, deadline và `nextVerifyAt` bền vững.
- Scheduler poll API trạng thái bằng interval/backoff, rate limits và per-account concurrency.
- Khi provider báo `AVAILABLE`, kiểm account, region, tier, owner và secret/network binding theo completion contract.
- Ghi evidence và phát event `DatabaseReadyVerified` nếu inventory/portal/cost attribution cùng cần.
- Periodic inventory reconciliation tìm orphan database từ crash hoặc provider callback không có.

**Không cần dựng “webhook giả” để ứng dụng tự gửi HTTP cho chính nó.** Polling là lựa chọn hợp lệ khi provider không có push API đáng tin. Nếu provider read trả `404` ngay sau timeout, vẫn phải xét eventual consistency và operation status trước retry ghi.

## 22. Ví dụ IDP 5: danh tính, entitlement và service ownership

Một IDP phải kiểm quyền Deploy production và quản lý vòng đời team/service.

| Nhu cầu | Cơ chế | Ý nghĩa |
| --- | --- | --- |
| Login | OIDC/SAML với IdP | Authentication và token/session |
| Cho phép Deploy production | PDP với identity/catalog/approval facts | Authorization theo scope và policy hiện hành |
| Đồng bộ tạo/disable account | SCIM/directory integration | User/group lifecycle có độ trễ |
| Thông báo group membership thay đổi | Event/webhook nếu nguồn hỗ trợ | Cập nhật projection nhanh |
| Sửa missed deprovisioning | Periodic reconciliation | Đối chiếu directory authority |
| Chuyển owner service | Catalog authoritative API/change workflow | Không tự sửa theo group claim từ token |

Webhook `GroupChanged` không trực tiếp cấp quyền. Ingress xác thực source; projection đồng bộ theo version; policy kiểm quyền ở thời điểm cần thiết. Token đã phát có thể chứa group cũ đến khi hết hạn/thu hồi, nên môi trường nhạy cảm có freshness và revocation strategy riêng.

## 23. Thiết kế lựa chọn theo SLA, volume, latency và độ lệch chấp nhận được

Một cách tư duy:

| Tiêu chí | API | Webhook | Event broker | Reconciliation |
| --- | --- | --- | --- | --- |
| Phản hồi ban đầu | Tốt cho command/query ngắn | Theo lúc provider gửi | Theo event lag | Theo lịch/scan |
| Fan-out | Không tối ưu nếu gọi chuỗi | Một endpoint nhận | Rất phù hợp | Không phải kênh fan-out chính |
| Dữ liệu hiện hành | Tốt khi API authoritative | Chỉ là tín hiệu | Cần projection hoặc replay | Tốt cho observed state |
| Recovery khi mất thông báo | Retry/query | Inbox + provider retry + resync | Retention/replay + resync | Quét lại nguồn |
| Chi phí vận hành | API rate, timeout, coupling | Ingress, chữ ký, monitoring | Broker, schema registry, consumer lag | Polling budget, scan, drift |
| Bảo vệ quyền | Authz/adapter | Verify source + isolate ingress | ACL/topic/tenant | Read-only verifier, mutate worker tách riêng |
| Long-running outcome | Cần observe | Callback giúp biết sớm | Có thể phát tiến trình | Xác minh trạng thái thực |
| Lifecycle drift lâu dài | Không tự động | Chỉ các event được gửi | Nếu producer đủ coverage | Cơ chế nền tảng |

Ví dụ product SLO có thể yêu cầu “build complete xuất hiện trong portal gần thời gian thực” nên dùng webhook/event; “database được cấp trong nhiều phút và trạng thái đúng” nên dùng submit+reconcile; “drift production được nhận ra sớm” nên dùng watch/event và thêm resync. **Không có mốc thời gian mặc định**; hãy chọn ngưỡng bằng số liệu provider, UX và mức rủi ro.

## 24. Tách ingress, scheduler và worker theo quyền và trách nhiệm

~~~mermaid
flowchart LR
    USER["Developer/CI"] --> API["IDP API + policy"]
    EXT["External webhook"] --> ING["Ingress: auth + durable inbox"]
    API --> JOB[("Job/intent store + outbox")]
    ING --> JOB
    JOB --> SCHED["Scheduler + quotas"]
    SCHED --> WORK["Restricted execution workers"]
    WORK --> GIT["Git"]
    WORK --> K8S["Kubernetes"]
    WORK --> CLOUD["Cloud"]
    JOB --> VER["Read-only verifier"]
    VER --> GIT
    VER --> K8S
    VER --> CLOUD
~~~

- **Ingress** nhận và lưu tín hiệu, không có quyền xóa database.
- **Consumer event** cập nhật projection trong phạm vi authority, không tự nhận quyền admin.
- **Execution worker** có workload identity theo account/namespace/action.
- **Verifier** đọc thực trạng bằng quyền tối thiểu.
- **Mutating reconciler** dùng identity riêng, policy, owner/UID/version check, max affected resources.
- **Scheduler** giới hạn rate/concurrency/retry budget, không lấy webhook body làm authorization.

Tách quyền giúp ngăn **confused deputy**: một nguồn ngoài không thể “mượn” quyền cloud của IDP bằng notification giả hoặc payload bị sửa.

## 25. Hợp đồng integration thống nhất cho adapter

Workflow nên hiểu một tập trạng thái và lỗi ổn định thay vì chi tiết HTTP/SDK của từng provider:

~~~typescript
type DeliverySignal = {
  source: string;
  eventId: string;
  correlationId: string;
  providerRequestId?: string;
  resourceRef?: string;
};

type Submission =
  | { kind: "APPLIED"; resourceRef: string }
  | { kind: "ACCEPTED"; providerRequestId: string }
  | { kind: "UNKNOWN_OUTCOME"; operationKey: string }
  | { kind: "REJECTED"; code: string };

type Observation =
  | { kind: "MATCHED_READY"; evidenceRef: string }
  | { kind: "MATCHED_NOT_READY"; nextCheckHint?: string }
  | { kind: "NOT_FOUND_PENDING" }
  | { kind: "OWNERSHIP_CONFLICT" }
  | { kind: "CONFIG_CONFLICT" }
  | { kind: "OBSERVATION_UNAVAILABLE"; code: string };

interface ResourceIntegration<TIntent, TLookup> {
  submit(intent: TIntent, operationKey: string): Promise<Submission>;
  observe(lookup: TLookup): Promise<Observation>;
}
~~~

Đây là TypeScript **minh họa**, không phải SDK production. Triển khai thật cần scope/tenant, actor, policy decision reference, deadline, expected version, provider capability và typed resource ref.

**Adapter** biết provider API/status/errors. **Workflow** quyết định thứ tự, approval, deadline, retry/compensation. **Policy** quyết định ai được phép làm gì. **Verifier/reconciler** so desired/observed. Không biến một adapter thành cả workflow engine và policy engine.

## 26. Khi API, webhook và polling báo trạng thái mâu thuẫn

Tình huống:
- Webhook báo `DatabaseReady`.
- Poll ngay sau đọc `CREATING` vì read view còn trễ.
- Một callback khác báo `AVAILABLE`.
- Worker attempt cũ trả `TIMEOUT` sau đó.

Nếu “response cuối đến thắng”, step có thể lùi từ `READY` thành `CREATING` hoặc `FAILED`. Quy tắc an toàn:

1. Xác định source có thẩm quyền cho observed state.
2. So resource ID/UID, account, owner và provider request ID.
3. So desired generation/attempt hiện hành.
4. Kiểm freshness/version; đọc lại authority khi mâu thuẫn.
5. Chỉ cho transition hợp lệ, không để callback cũ hồi sinh canceled job.
6. Phân biệt **job success lịch sử** với **resource health hiện tại**.
7. Ghi evidence và audit về những observation conflict.

Mẫu **wake then read**:

~~~python
async def on_provider_notification(event):
    await verify_signature_schema_and_scope(event)

    # Operation mapping phải đến từ IDP registry; không tin job ID tự khai.
    operation = await request_registry.resolve(
        provider_request_id=event.provider_request_id,
        source=event.source,
    )

    if not await inbox.insert_if_new(event, operation):
        return "DUPLICATE_IGNORED"

    await scheduler.wake_verification_if_current(
        operation_id=operation.id,
        provider_request_id=event.provider_request_id,
    )
    return "ACCEPTED_FOR_VERIFICATION"
~~~

Mã giả. Trong production, inbox commit và dispatch/wake cần transaction/outbox hoặc recovery tương đương. Notification **đánh thức việc kiểm chứng**, không tự quyết định trạng thái Ready.

## 27. Retry và backpressure: bốn cơ chế đều có thể khuếch đại tải

Một request tạo preview có thể gây:
- Client gọi lại API sau timeout.
- Provider retry webhook vì thiếu ACK.
- Broker redeliver vì consumer chết trước ACK.
- Reconciler poll dồn dập vì chưa thấy resource.

Nếu không có giới hạn, một resource có thể bị đọc hoặc tạo hàng trăm lần.

| Cơ chế an toàn | Mục tiêu |
| --- | --- |
| Stable idempotency key ở API/side effect | Không tạo duplicate |
| Inbox dedup và conditional state transitions | Không xử lý lặp callback |
| Provider token bucket | Giới hạn request/giây |
| Concurrency pools theo tenant/provider | Chặn quá nhiều outstanding requests |
| Bounded retry/deadline | Không retry vô hạn |
| Exponential backoff + jitter | Tránh retry storm |
| Circuit breaker | Giảm tải dependency đang lỗi |
| Bounded reconciliation batch | Quét inventory theo quota |
| DLQ/re-drive có điều kiện | Không replay sai quyền/version |
| Queue age/capacity | Backpressure rõ với developer |

**Retry không được miễn quota vì đó là recovery.** Khi webhook storm hoặc broker backlog, ưu tiên task quan trọng nhưng vẫn tuân thủ rate limit, fairness và provider health.

### DLQ không phải nơi xóa lỗi nghiệp vụ

Event không tương thích schema hoặc thiếu mapping có thể đưa vào quarantine/DLQ với evidence. Re-drive sau khi sửa phải kiểm event version, current job state, owner, idempotency và policy. Không đưa toàn bộ DLQ vào broker bằng lệnh admin rồi coi như hoàn tất.

## 28. Bảo mật theo từng đường tích hợp

| Cơ chế | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| API call | Credential lộ, SSRF, over-privileged client | Workload identity, TLS, endpoint allowlist, redaction |
| Webhook | Giả mạo/replay, forged correlation, oversized payload | Signature/mTLS, schema, inbox, rate/size limit |
| Event broker | Lộ dữ liệu giữa tenant, consumer có quyền quá rộng | Topic ACL, isolation, minimal event, encryption |
| Reconciliation | Read access rộng, auto-delete nhầm, poll storm | Read-only verification, UID/owner/version, bounded batches |
| Identity events | Group claim cũ thành quyền mới | Canonical principal, authoritative lookup/freshness |
| Audit/projections | Sao chép PII/secret lâu dài | Data minimization, access, retention và redaction |

Không gửi kubeconfig, cloud token hoặc database password trong event payload. Một sự kiện có chữ ký hợp lệ không tự được phép thay ownership hoặc xóa resource có dữ liệu.

## 29. Observability: phân biệt tín hiệu đến, xử lý và hội tụ

| Metric | Câu hỏi vận hành |
| --- | --- |
| `integration_api_requests_total{provider,operation,result}` | API nào timeout/429/503? |
| `integration_api_latency_seconds{provider,operation}` | Provider call mất bao lâu? |
| `webhook_received_total{source,type}` | Webhook có đến không? |
| `webhook_auth_failures_total{source}` | Chữ ký/endpoint có vấn đề? |
| `webhook_inbox_age_seconds{source}` | Đã nhận nhưng xử lý chậm? |
| `webhook_duplicates_total{source}` | Provider retry nhiều? |
| `outbox_publish_lag_seconds{event_type}` | Commit → publish chậm bao lâu? |
| `broker_consumer_lag{group}` | Consumer theo kịp stream không? |
| `event_stale_ignored_total{event_type}` | Callback cũ nhiều không? |
| `reconcile_duration_seconds{resource_type}` | Đối soát có chậm? |
| `reconcile_drift_total{reason}` | Bao nhiêu resource lệch desired? |
| `reconcile_observation_age_seconds{type}` | Bằng chứng thực đã cũ? |
| `unknown_side_effects_total{provider}` | Còn bao nhiêu lệnh ghi chưa rõ? |
| `idp_time_to_verified_ready_seconds{template}` | Developer nhận kết quả dùng được khi nào? |

Metric labels nên có cardinality thấp; không đưa operation ID, user ID hay resource UID vào labels. Log/trace có phân quyền có thể chứa correlation ID, event ID, provider request ID, desired revision và resourceRef, nhưng không chứa secret.

### Ba độ trễ nên đo độc lập

1. **Delivery latency:** provider phát event → inbox commit.
2. **Processing latency:** inbox commit → job/projection transition.
3. **Convergence latency:** intent commit → tài nguyên đạt completion contract.

Webhook nhanh không làm database được cấp nhanh hơn. Provider nhanh nhưng consumer lag lớn vẫn khiến portal chậm cập nhật. Tách số đo mới biết đúng nút thắt.

## 30. Runbook: pipeline green nhưng portal vẫn hiển thị RUNNING

1. Lấy operation ID, expected revision và completion contract. `BuildSucceeded` không chứng minh Deploy Ready.
2. Đọc durable job/step store: bước đang `WAITING_EXTERNAL, VERIFYING, RETRY_WAIT` hay `SUBMITTED`?
3. Kiểm webhook ingress: event đến chưa, chữ ký hợp lệ, inbox đã commit?
4. Kiểm outbox/broker: event `StepReady` publish chưa, consumer lag/DLQ có tăng?
5. Đọc authoritative state: CI run, Git desired revision, Kubernetes observed generation/Pod image, cloud resource status.
6. So owner/resource UID/version: callback có thuộc attempt hoặc generation cũ?
7. Kích hoạt **read-only reconcile** có kiểm soát, không replay Create/Deploy mù.
8. Kiểm policy/quota/rate: worker có bị chặn đúng quyền hoặc provider đang 429/503?
9. Sửa đúng lớp: ingress, consumer schema, adapter, desired config hoặc runtime issue.
10. Lưu evidence mới và cập nhật portal với lý do chờ/next action; không xóa lịch sử để “làm đẹp” status.

Không dùng “xóa mọi resource rồi tạo lại” làm bước điều tra đầu tiên. Với production/database cần retention, backup, approval và owner validation.

## 31. Ma trận kiểm thử và fault injection

| Kịch bản | Kết quả phải đạt |
| --- | --- |
| Client POST CreateService bị timeout sau DB commit | Idempotency key trả operation cũ |
| Provider 202 nhưng resource chưa Ready | Status `SUBMITTED/VERIFYING`, không success sớm |
| Worker chết sau CreateDB trước lưu resource ID | Observe theo key/request ID, không create trùng |
| Webhook đến, ingress chết trước inbox commit | Không ACK giả; retry/resync khôi phục |
| Inbox commit nhưng ingress chết trước ACK | Duplicate được dedup |
| Webhook chữ ký sai | Reject/quarantine, không side effect |
| Webhook đúng chữ ký nhưng tenant/resource sai | Không áp vào job tenant khác |
| Callback `Succeeded` đến trước `Running` | Terminal state không chuyển lùi |
| Callback thuộc generation cũ | Không hoàn tất revision hiện hành |
| ServiceRegistered event phát trùng | Consumer idempotent, không tạo projection sai |
| Outbox relay chết sau publish trước mark sent | Redelivery không nhân side effect |
| Producer commit state rồi chết trước publish | Outbox relay phục hồi event |
| Broker retention hết trước khi consumer hồi phục | Resync/backfill từ authority |
| Schema event mới không tương thích consumer | Contract tests/migration chặn rollout |
| Git webhook owner khác catalog authority | Drift/proposal; không overwrite owner |
| CI báo build success nhưng artifact không tồn tại | API verify và không phát BuildVerified sai |
| Git desired B, Kubernetes vẫn image A | Job chưa Ready, reconcile theo B |
| Kubernetes watch ngắt/compacted | Relist/resync, không bỏ lỡ state |
| Provider GET trả 404 ngay sau create | Không coi là chắc chắn chưa tạo |
| Provider 429 khi polling | Rate limit, jitter, Retry-After và retry budget |
| 10.000 verification tasks cùng đến hạn sau outage | Bounded batch, fairness và quotas |
| Resource cùng tên có UID mới | Không nhận nhầm resource của job cũ |
| Preview expired nhưng DB có retention | Policy chặn auto-delete |
| Owner/approval bị thu hồi khi job chờ webhook | Recheck trước mutation |
| Tenant A đoán operation ID tenant B | Không lộ/ghi trạng thái cross-tenant |
| Re-drive DLQ sau workflow upgrade | Kiểm schema/version/owner/idempotency |

**Tiêu chí PASS** phải kiểm tài nguyên và quyền thực, không chỉ HTTP 200 của ingress hoặc broker ack. Test crash ở ranh giới commit/publish/ACK, provider timeout, event lặp và sai thứ tự.

## 32. Bài tập tình huống

### Bài tập 1 — Cloud API không có webhook

Cloud provider có `CreateDatabase` và `GetDatabase`; database cần 5–12 phút để Ready. Chọn kiến trúc nào?

**Gợi ý:** API submit + durable job/verification state + bounded polling và API observation + event nội bộ khi Ready đã xác minh. Không giữ HTTP request nhiều phút, không dựng webhook giả.

### Bài tập 2 — Webhook CI bị mất

CI gửi `BuildCompleted` nhưng IDP ingress down quá thời hạn retry; portal mãi `WAITING_BUILD`.

**Gợi ý:** periodic reconciliation hoặc scan CI run status theo run ID; webhook giúp nhanh, không phải nguồn duy nhất cho kết quả.

### Bài tập 3 — Broker giao trùng

Relay publish `ServiceRegistered` hai lần sau crash; consumer gửi hai email chào mừng.

**Gợi ý:** event ID ổn định, inbox idempotency và side-effect idempotency key riêng cho notification. Outbox không tự bảo đảm exactly-once ở email provider.

### Bài tập 4 — Git webhook sửa owner

Catalog governance quyết định `orders-api` thuộc team B, nhưng Git webhook có `owner=team A` và consumer cập nhật catalog.

**Gợi ý:** sai nguồn authority. Webhook có thể báo drift/proposal, không overwrite `ownerTeamId` khi catalog là source chính.

### Bài tập 5 — Event sai thứ tự

Pipeline phát `run-71:RUNNING` rồi `run-71:SUCCEEDED`, broker giao `SUCCEEDED` trước.

**Gợi ý:** dùng event sequence/version nếu có; nếu không, đọc run hiện hành, chỉ cập nhật state machine hợp lệ, không last-arrival-wins.

### Bài tập 6 — Deployment Ready nhưng URL lỗi

Kubernetes báo 3 replicas Ready, Ingress vẫn 502. Golden path hứa URL sử dụng được.

**Gợi ý:** completion contract chưa đạt; ngoài Deployment cần Service/Ingress/TLS hoặc health probe phù hợp. Watch chỉ là tín hiệu, verified readiness là mục tiêu.

### Bài tập 7 — Dùng webhook cho mọi trạng thái

Đội platform muốn mọi Git/CI/cloud/Kubernetes webhook tự cập nhật `job=SUCCEEDED`.

**Gợi ý:** rủi ro sai authority, callback trùng/muộn, mất event, chưa Ready, owner mismatch, thiếu recheck policy. Cần normalize, inbox, workflow transitions, authoritative read và reconcile.

### Bài tập 8 — Polling gây quá tải

Sau outage có 8.000 database jobs cùng đến hạn poll; provider trả 429.

**Gợi ý:** batch, per-account rate/concurrency, backoff/jitter, deadline, fair scheduling và circuit breaker; không đổ toàn bộ backlog một lúc.

### Bài tập 9 — Xóa trả 202 nhưng resource chưa biến mất

Cleanup namespace được Kubernetes nhận nhưng còn finalizer.

**Gợi ý:** API submit chuyển sang `DELETING`, verifier quan sát UID/finalizers đến completion policy rồi mới `REMOVED`; 202 không chứng minh resource đã xóa.

## 33. Checklist chọn cơ chế tích hợp cho IDP

1. **Phân loại đúng:** command, query, notification, domain event hay convergence.
2. **Xác định authority:** nơi quyết định identity, owner, desired revision và observed resource.
3. **Chọn cơ chế chính:** API cho command/query; webhook cho nguồn ngoài; broker cho fan-out; reconciliation cho sự thật cuối.
4. **Kết hợp khi cần:** API submit → webhook/event wake → authoritative read → verified completion.
5. **Có completion contract:** `ACCEPTED, APPLIED, READY, REMOVED` mang nghĩa khác nhau.
6. **Durable execution:** job/step/effect, outbox, inbox, nextVerifyAt và deadline sống qua restart.
7. **Identity vững:** operation key, provider request ID, tenant/service/env, resource UID, desired generation.
8. **Chống trùng/sai thứ tự:** idempotency, inbox dedup, revision/CAS và state machine.
9. **Webhook security:** verify sender, replay protection, schema, source scope và correlation.
10. **Event governance:** schema/version, producer authority, retention, tenant ACL và consumer tests.
11. **Không coi callback là Ready tuyệt đối:** quan sát resource thật và ghi evidence.
12. **Giới hạn polling/resync:** provider rate, concurrency, backoff/jitter, circuit breaker, batch.
13. **Recheck policy/approval:** trước side effect có quyền cao, không tin cache cũ.
14. **Tách worker roles:** ingress, consumer, verifier và mutating reconciler quyền tối thiểu.
15. **Tôn trọng eventual consistency:** `NOT_FOUND_PENDING` khác `CONFIRMED_NOT_APPLIED`.
16. **Bảo vệ secret:** không đưa credential trong message hoặc raw log.
17. **Giám sát theo chuỗi:** delivery lag, processing lag, observation age, time-to-verified-ready.
18. **Runbook và DLQ:** re-drive có kiểm schema, owner, version và idempotency.
19. **Fault tests định kỳ:** timeout, webhook mất, duplicate/out-of-order, broker downtime, restart, stale generation.
20. **UX minh bạch:** developer thấy tài nguyên đã tạo, lý do chờ, last observed và hành động tiếp theo.

## Ghi nhớ

**API, webhook, event và đối soát định kỳ là bốn công cụ bổ trợ, không phải bốn nhãn công nghệ để chọn theo sở thích.** API phù hợp với command/query có hợp đồng trực tiếp; webhook giúp nhận tín hiệu từ hệ thống ngoài nhanh; event giúp nhiều consumer xử lý sự thật đã commit mà không ghép chặt; reconciliation đọc nguồn thật, phát hiện drift và khôi phục khi tín hiệu bị mất.

Với Internal Developer Platform, một mẫu đáng tin là **nhận ý định và commit job → gọi adapter/provider bằng stable idempotency key → dùng webhook/event đánh thức → quan sát nguồn có thẩm quyền → chỉ công bố hoàn tất khi completion contract đạt**, cùng periodic resync để sửa sai lệch. Khi chọn đúng vai trò, self-service có thể **nhanh mà không báo thành công sai, linh hoạt mà không mất quyền kiểm soát và vận hành được cả khi hệ thống bên dưới gián đoạn**.
