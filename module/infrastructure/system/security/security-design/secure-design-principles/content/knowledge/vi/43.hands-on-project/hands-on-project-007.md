# Thiết kế audit và recovery

Một hệ thống được thiết kế an toàn cần trả lời hai câu hỏi trong cùng một sự cố: **điều gì thực sự đã xảy ra** và **làm thế nào khôi phục trạng thái đúng mà không tạo thêm vi phạm bảo mật**. Nếu không có audit đáng tin cậy, nhóm vận hành khó biết thao tác nào đã commit, quyền nào được cấp, dữ liệu nào bị xuất và tác vụ nào còn tồn đọng. Nếu có audit nhưng không có kế hoạch recovery, một lần khôi phục database hoặc rollback ứng dụng có thể làm sống lại quyền đã thu hồi, tạo file báo cáo mồ côi hoặc mất bằng chứng điều tra.

**Thiết kế audit và recovery** là bài thực hành tích hợp các quyết định về trách nhiệm giải trình, khả năng quan sát, trạng thái giao dịch, sao lưu, phục hồi, xử lý lỗi an toàn và kiểm chứng end-to-end. Người học không chỉ vẽ một sơ đồ hoặc viết bảng log: phải xây dựng các **bất biến bảo mật, event contract, luồng recovery, test oracle và bằng chứng nghiệm thu** có thể được review trước khi hệ thống triển khai.

Bài thuộc chương **Thực hành tổng hợp** trong module **Security Design – Secure Design Principles**. Dự án áp dụng các nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**, **xác định trust boundary**, **giảm bề mặt tấn công** và **đánh giá lựa chọn kiến trúc**. Các ví dụ dùng nền tảng học trực tuyến đa tenant; dữ liệu, tenant, người dùng, credential, tên hệ thống và thông số chỉ phục vụ thực hành.

> Một log ghi “export completed” không chứng minh file đã được tạo, được mã hóa hoặc chưa bị tải bởi người sai quyền. Một bản backup “restore thành công” không chứng minh role, policy, token và dữ liệu sau restore đã đúng. Muốn kết luận an toàn cần **đối soát nguồn có thẩm quyền và thử hành động thực tế**.

## 1. Mục tiêu và sản phẩm của bài thực hành

Sau dự án, người học có thể:

1. Xây dựng sơ đồ asset, data flow và trust boundary có liên quan tới audit và recovery.
2. Viết bất biến bảo mật cho tính toàn vẹn giao dịch, quyền truy cập, dữ liệu và bằng chứng.
3. Thiết kế audit event catalog với actor, executor, resource, decision, outcome và correlation.
4. Phân biệt hành động requested, accepted, committed, completed, failed, denied và unknown.
5. Lựa chọn vị trí ghi audit và đánh giá outbox, CDC, trigger, dual-write, durable queue.
6. Thiết kế phép đối soát giữa business state, audit store, queue, object storage và provider.
7. Định nghĩa recovery scope, RTO, RPO, thứ tự phục hồi và giới hạn phụ thuộc.
8. Lập phương án backup/restore, replay/reconciliation, key access và quyền vận hành.
9. Phòng tránh rollback làm mở rộng quyền, revocation bị mất và replay sai phạm vi tenant.
10. Viết test matrix và kịch bản fault injection chứng minh secure failure.
11. Thiết kế runbook, escalation, communication và post-incident verification.
12. Trình bày quyết định kiến trúc với trade-off, residual risk và evidence.

**Đầu ra kỳ vọng** là một bộ hồ sơ thiết kế có thể dùng để tổ chức triển khai kỹ thuật và kiểm thử. Những đoạn YAML, SQL, sequence diagram trong bài là **mẫu tham khảo**, không phải lệnh triển khai trên hạ tầng thật.

## 2. Đề bài: nền tảng học trực tuyến đa tenant

Hệ thống giả định phục vụ các tổ chức giáo dục tenant A và tenant B. Trong mỗi tenant có quản trị viên, giảng viên, học viên và nhân viên hỗ trợ. Ứng dụng cung cấp API tạo khóa học, ghi nhận tiến độ, cấp quyền báo cáo, xuất dữ liệu và gửi thông báo. Một số dịch vụ dùng chung hạ tầng nhưng không được dùng chung quyền truy cập dữ liệu.

Chức năng trọng tâm của dự án là **xuất báo cáo tiến độ của một khóa học**:

1. Admin A tạo yêu cầu xuất báo cáo khóa học A.
2. API xác thực danh tính và kiểm tra quyền với khóa học, tenant và nhóm trường dữ liệu.
3. Lệnh được ghi vào command database và phát qua hàng đợi.
4. Export Worker đọc dữ liệu được phép, tạo file mã hóa trên private storage.
5. Notification Service gửi thông tin file đã sẵn sàng.
6. Download Gateway kiểm tra quyền và phân phối file.
7. Audit ghi nhận các sự kiện quan trọng và trạng thái kết thúc.

Nhóm phải thiết kế để xử lý các lỗi: AuthZ timeout, database failover, queue giao message hai lần, worker crash sau upload, audit collector offline, signed URL tồn tại sau revoke, KMS không giải mã được backup và restore làm mất bản ghi quyền mới.

### 2.1. Phạm vi thực hành

Bao gồm business data, auth/authorization, command state, queue, audit, storage, credential/key, deploy/recovery, kiểm chứng truy cập. Không yêu cầu viết một nền tảng sản xuất hoàn chỉnh. Có thể thay service thật bằng test double, database mẫu hoặc sandbox nhưng **không được thay thế mọi oracle bằng mock** nếu mục tiêu là chứng minh trạng thái bền vững.

### 2.2. Giới hạn an toàn

Chỉ sử dụng identity, dữ liệu, key, object và notification recipient tổng hợp. Không ngắt dịch vụ production, không cố tình xóa backup thật, không lưu token hoặc dữ liệu cá nhân thật vào bài nộp. Các bước phá lỗi chỉ được chạy trong môi trường có quyền và cleanup plan.

## 3. Sơ đồ hệ thống cần thiết kế

~~~mermaid
flowchart LR
    U[Admin tenant A] --> G[API Gateway]
    G --> I[Identity Service]
    G --> R[Report API]
    R --> P[Policy Service]
    R --> C[(Command DB + Outbox)]
    C --> Q[(Message Queue)]
    Q --> W[Export Worker]
    W --> D[(Learning DB)]
    W --> K[KMS]
    W --> O[(Private Object Storage)]
    W --> N[Notification Service]
    N --> X[Email Provider Sandbox]
    O --> DL[Download Gateway]
    DL --> U
    R --> AU[Audit Relay]
    W --> AU
    DL --> AU
    AU --> AS[(Audit Store)]
    C --> BK[(Backup / Recovery Site)]
    D --> BK
    AS --> MON[Detection / Observability]
~~~

Sơ đồ không bảo đảm các giao tiếp đã an toàn. Mỗi cạnh cần được bổ sung actor, resource, transport identity, authorization scope, data classification, timeout, event semantics và owner.

### 3.1. Ai là owner?

| Nhóm | Trách nhiệm chính |
|---|---|
| Product/Data Owner | Xác nhận mục đích dữ liệu và hành vi cần bảo toàn |
| Service Owner | Thực thi business contract, transaction, idempotency |
| Identity/Security Owner | Phê duyệt AuthN/AuthZ, quyền vận hành và audit |
| Database/Storage Owner | Backup/restore, data consistency, access control |
| Incident Commander | Điều phối diễn tập hoặc sự cố và quyết định mở lại dịch vụ |
| Observability/Audit Owner | Event delivery, reconciliation, evidence access |
| Release Owner | Artifact/version, canary, rollback và recovery gates |

Một cá nhân có thể kiêm nhiều vai trò trong bài tập, nhưng **quyền đề xuất, phê duyệt và thực thi** cần được phân biệt trong kiến trúc có rủi ro cao.

## 4. Inventory tài sản và mức độ bảo vệ

| Asset | Confidentiality | Integrity | Khả năng phục hồi | Thao tác quan trọng |
|---|---|---|---|---|
| Hồ sơ/tiến độ học viên | Cao | Cao | Restore đúng tenant | Read, update, export |
| Role và tenant ownership | Theo chính sách | Rất cao | Không sống lại quyền cũ | Grant, revoke |
| Export command/job state | Theo scope | Cao | Retry/reconcile | Accept, execute, cancel |
| Report object | Cao | Cao | Private, TTL, cleanup | Create, download, delete |
| Token/secret/KMS key | Rất cao | Rất cao | Rotation/recovery | Issue, revoke, decrypt |
| Audit record | Có PII tham chiếu | Rất cao | Không mất/sửa im lặng | Append, read |
| Queue/DLQ | Theo payload | Cao | Reprocess đúng lệnh | Publish, consume, replay |
| Backup/snapshot | Theo dữ liệu gốc | Rất cao | Có thể khôi phục | Create, verify, restore |
| Policy/config | Theo phân loại | Rất cao | Rollback an toàn | Deploy, change |
| Provider request | Theo purpose | Cao | Reconcile unknown outcome | Send, callback |

### 4.1. Bản sao cũng là tài sản

Danh mục phải xét dữ liệu trong cache, snapshot, database replica, object tạm, log, trace, DLQ và backup. Một report file được tạo trước crash có thể không xuất hiện trong command DB nhưng vẫn chứa dữ liệu. Recovery không thể chỉ kiểm tra một bảng.

### 4.2. Thêm người nhận và thời hạn lưu

Với mỗi asset, ghi data owner, tenant, legal/business purpose, retention, encryption requirement, authorized readers, permitted transfer và destruction/expiration semantics. Không cần đưa secret value vào tài liệu inventory.

## 5. Trust boundary và failure boundary

| ID | Boundary | Rủi ro khi lỗi | Kiểm soát cần giữ |
|---|---|---|---|
| TB-01 | Client → Gateway | Token/header bị giả mạo | AuthN, validation, rate limit |
| TB-02 | Gateway → Report API | Mất actor/tenant context | Verified principal propagation |
| TB-03 | API → Policy | Timeout/unknown bị coi là allow | Fail-safe decision |
| TB-04 | API → DB/outbox | Partial commit, audit sai | Transaction semantics |
| TB-05 | Outbox → Queue | Event lặp, mất, đến trễ | Event ID, replay, idempotency |
| TB-06 | Queue → Worker | Producer giả, stale permission | Command provenance, reauthorization |
| TB-07 | Worker → Learning DB | Cross-tenant query | IAM, row/view scope, AuthZ |
| TB-08 | Worker → KMS/storage | Plaintext/public fallback | Encryption/private policy |
| TB-09 | Storage → Downloader | Link vượt quyền hoặc còn sau revoke | Access policy, TTL |
| TB-10 | Service → Audit | Event mất, đổi hoặc lộ | Durable write, restricted append |
| TB-11 | Runtime → Backup | Snapshot không nhất quán | Consistency and restoration verification |
| TB-12 | Recovery Operator → Control Plane | Quyền khẩn cấp bị lạm dụng | Approval, JIT, audit, expiry |
| TB-13 | Restore → Runtime | Policy/key/data version lệch | Hold traffic, reconcile, verify |
| TB-14 | Notification → Provider | Callback/ack không rõ kết quả | Idempotency, verified callback |
| TB-15 | Tenant A ↔ Shared Infrastructure ↔ B | State/cache lẫn tenant | Isolation, negative tests |

Một **failure boundary** là chỗ một lỗi cần bị giới hạn để không lan thành mất quyền hoặc mất dữ liệu ở phần khác. Ví dụ audit collector offline không nên buộc app dùng log file world-readable; export outage không nên làm toàn bộ Learning API tắt AuthZ.

## 6. Bất biến bảo mật của dự án

Viết bất biến trước khi chọn công cụ ghi log hay sao lưu.

| ID | Bất biến | Oracle kiểm chứng |
|---|---|---|
| INV-01 | Tenant A không đọc/xuất/tải dữ liệu tenant B | API, DB, object/file |
| INV-02 | DENY/UNKNOWN không tạo command export trái quyền | Policy, DB/outbox |
| INV-03 | Mỗi command có verified initiator, executor và tenant | Command record, audit |
| INV-04 | Audit committed không xuất hiện cho transaction rollback | DB commit và audit store |
| INV-05 | Command đã commit có bằng chứng audit hoặc gap được phát hiện | DB/outbox reconciliation |
| INV-06 | Retry/duplicate không nhân logical side effect | Job state, object, provider |
| INV-07 | KMS lỗi không tạo plaintext report | Storage metadata/content |
| INV-08 | File được bảo vệ bằng ACL/expiry và chỉ gồm approved fields | IAM, download, file inspection |
| INV-09 | Backup restore không bật lại quyền đã revoke ngoài contract | AuthZ state, negative access |
| INV-10 | Recovery không dùng credential rộng hơn để sửa lỗi | IAM, DB effective identity |
| INV-11 | Secret/PII không bị log hoặc đưa vào test evidence sai scope | Sink inspection |
| INV-12 | Event sai thứ tự không ghi đè state mới hơn | Version/sequence tests |
| INV-13 | Rollback không phục hồi image/policy có lỗ hổng đã biết | Mixed-version security tests |
| INV-14 | Outcome UNKNOWN không tự thành COMPLETED | Authoritative state query |
| INV-15 | Dữ liệu và file tạm sau lỗi có cleanup lifecycle | Inventory/retention checks |
| INV-16 | Kế hoạch recovery thỏa objective được phê duyệt hoặc báo gap | Drill evidence/time/state |

### 6.1. Viết kiểm tra dưới dạng mệnh đề

Ví dụ: với mỗi command ID bị từ chối, không tồn tại **committed unauthorized export object** cho command đó sau observation window phù hợp. Với mỗi role revocation version 12, một restore không được làm principal có quyền version 11 được phép thực hiện hành động trái contract.

### 6.2. Không chọn mục tiêu chỉ dựa response HTTP

HTTP 500 có thể xảy ra **sau commit**. HTTP 202 chỉ chứng minh nhận lệnh theo contract, không chứng minh Worker đã tạo file. Audit phải phản ánh kết quả có thẩm quyền, không chỉ điều API nói.

## 7. Bước thực hành 1 — xác định failure scenarios

Lập danh sách tối thiểu 10 tình huống, phủ auth, data, async, storage, audit và recovery.

| Scenario | Trigger | Hệ quả nếu thiết kế sai |
|---|---|---|
| SC-01 | Policy Service timeout | Fail-open tạo report trái quyền |
| SC-02 | DB failover sau commit trước response | Client retry tạo command trùng |
| SC-03 | Outbox relay crash sau publish | Queue nhận event hai lần |
| SC-04 | Worker crash sau upload trước job commit | Orphan object, false completed |
| SC-05 | Audit collector không khả dụng | Mất bằng chứng event đã commit |
| SC-06 | KMS Decrypt unavailable khi restore | Không thể mở backup |
| SC-07 | Role revoke xảy ra trước worker execution | Stale authorization |
| SC-08 | Restore snapshot cũ | Quyền revoked bị bật lại |
| SC-09 | Replay queue event sai thứ tự | State cũ ghi đè bản mới |
| SC-10 | Export link còn sống sau role revoke | Unauthorized download |
| SC-11 | Notification provider nhận nhưng ack mất | Gửi mail lặp |
| SC-12 | Secret rotation giữa restore | Dùng credential expired/revoked |
| SC-13 | Một tenant tạo quá nhiều export | Cạn tài nguyên của tenant khác |
| SC-14 | Rollback consumer cũ | Unknown field bị hiểu thành quyền rộng |
| SC-15 | Log pipeline ghi nguyên raw response | Rò PII và tokens |

### 7.1. Sắp xếp ưu tiên

Đánh giá khả năng xảy ra, impact, blast radius, khả năng phát hiện, tính không thể đảo ngược và thời gian khôi phục. Những lỗi có thể **mở quyền, lộ dữ liệu hoặc làm mất audit không phát hiện được** cần mức ưu tiên cao.

## 8. Bước thực hành 2 — thiết kế audit event catalog

Một event catalog cần trả lời **khi nào phát, phát ở đâu, ý nghĩa gì và đối soát bằng gì**.

| Event type | Điểm phát | Outcome | Nguồn có thẩm quyền |
|---|---|---|---|
| auth.login.denied | AuthN boundary | denied | IdP/verified session check |
| policy.export.denied | PEP/PDP | denied | Policy decision |
| report.export.requested | API ingress | requested | Request accepted for evaluation |
| report.export.accepted | Command commit | accepted | Command DB |
| report.export.started | Worker execution | started | Job attempt state |
| report.export.completed | Final artifact commit | completed | Job + object contract |
| report.export.failed | Job terminal failure | failed | Job state |
| report.export.cancelled | Cancellation process | cancelled | Command/job state |
| report.download.denied | Download authorization | denied | AuthZ |
| report.download.delivered | Gateway file delivery theo semantics | delivered | Download layer |
| role.change.committed | Role transaction | committed | Role store |
| role.change.denied | Policy gate | denied | Policy decision |
| secret.access.denied | Credential provider | denied | IAM/provider decision |
| restore.started | Recovery coordinator | started | Recovery command |
| restore.verified | Post-restore checks | verified | Validation suite |
| audit.delivery.failed | Relay/collector | failed | Transport/checkpoint |
| audit.gap.detected | Reconciliation job | detected | Source-state comparison |

### 8.1. Requested không phải committed

Có thể ghi report.export.requested trước AuthZ để biết có yêu cầu, nhưng **không gọi đó là accepted**. Accepted chỉ sau khi command đạt bền vững theo contract. Completed chỉ sau khi trạng thái và artifact đáp ứng semantics. Nếu report job thất bại và có file tạm, audit cần thể hiện attempt/cleanup, không ghi completed.

### 8.2. Sự kiện đọc dữ liệu cần mức chi tiết phù hợp

Không nhất thiết audit từng database SELECT; có thể ghi business action như report.download.delivered với resource/tenant scope. Tuy nhiên nếu một service account dùng chung truy vấn database cho nhiều actor, database activity log riêng sẽ không đủ xác định initiator. Cần business-level audit ở nơi có identity đã xác minh.

## 9. Bước thực hành 3 — định nghĩa schema audit

Một schema đủ dùng thường chứa:

- event_id, event_type, schema_version;
- occurred_at, recorded_at, source environment;
- initiator, executor, delegated grant nếu có;
- action, resource type/id, verified tenant;
- decision, policy ID/version, outcome, reason code;
- command_id, transaction_ref, causation/correlation IDs;
- producer identity và mức độ nhạy cảm;
- evidence reference, không phải raw payload.

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-synthetic-901",
  "eventType": "report.export.completed",
  "occurredAt": "2026-12-03T04:00:00Z",
  "recordedAt": "2026-12-03T04:00:02Z",
  "producer": {
    "service": "export-worker",
    "environment": "staging",
    "workloadId": "workload/export"
  },
  "initiator": {
    "type": "human",
    "principalId": "admin-tenant-A",
    "tenantId": "tenant-A"
  },
  "executor": {
    "type": "workload",
    "principalId": "workload/export"
  },
  "action": "report.export",
  "resource": {
    "type": "course",
    "id": "course-A-17",
    "tenantId": "tenant-A"
  },
  "authorization": {
    "decision": "allow",
    "policyVersion": "p12"
  },
  "outcome": "completed",
  "commandId": "cmd-synthetic-222",
  "transactionRef": "tx-synthetic-304",
  "objectReference": "report-object-synthetic-55",
  "correlationId": "corr-synthetic-77",
  "reasonCode": "AUTHORIZED_EXPORT_FINALIZED"
}
~~~

### 9.1. Bảo vệ event như một tài sản

Event có thể chứa PII trong reference hoặc metadata. Giới hạn truy vấn theo vai trò/mục đích, retention, encryption, data minimization; không nhúng access token, API key, toàn request body, CSV hoặc raw stack trace.

### 9.2. Actor, subject và executor

Một admin A yêu cầu export; Worker thực thi. **Initiator là admin A**, executor là workload. Nếu support agent thực hiện thay user bằng ticket hợp lệ, actor vẫn là agent; subject là user. Không ghi actor=system rồi đánh mất nguồn gốc.

### 9.3. Thời gian và thứ tự

occurredAt có thể khác recordedAt do queue lag. Khi cần thứ tự quyền, dùng transaction/version/sequence từ nguồn có thẩm quyền; không dựa duy nhất vào timestamp từ client hoặc một node.

## 10. Bước thực hành 4 — đặt điểm phát audit đúng commit boundary

Ví dụ mô hình sai:

~~~text
audit.emit("role.change.committed")
database.updateRole(...)
return SUCCESS
~~~

Nếu updateRole lỗi/rollback, hệ thống đã có event committed giả. Mô hình gọi network audit sau update commit cũng có thể mất event khi process crash giữa hai bước.

### 10.1. Transactional outbox

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant API as Report API
    participant DB as Command DB
    participant Relay as Outbox Relay
    participant Queue as Queue
    participant Audit as Audit Store
    U->>API: Authorized export request
    API->>API: Validate AuthN/AuthZ
    API->>DB: BEGIN
    API->>DB: INSERT command + event outbox
    API->>DB: COMMIT
    API-->>U: Accepted + command ID
    Relay->>DB: Fetch unprocessed outbox
    Relay->>Queue: Publish job command reference
    Relay->>Audit: Publish audit event
    Relay->>DB: Mark/checkpoint delivery
~~~

Khi command và event outbox được ghi cùng một transaction, chúng có thể cùng commit/rollback. **Outbox không tự cung cấp exactly-once delivery**; retry có thể gửi trùng, cần stable event ID, consumer dedup và reconciliation.

### 10.2. Pseudocode transaction

~~~sql
BEGIN;

INSERT INTO export_commands
  (command_id, tenant_id, course_id, initiator_id, state, policy_version)
VALUES
  (:command_id, :verified_tenant_id, :authorized_course_id,
   :verified_actor, 'ACCEPTED', :policy_version);

INSERT INTO transactional_outbox
  (event_id, command_id, event_type, event_payload, delivery_state)
VALUES
  (:event_id, :command_id, 'report.export.accepted',
   :minimal_authoritative_audit_payload, 'PENDING');

COMMIT;
~~~

Chỉ chạy sau AuthZ và resource ownership checks. Ví dụ SQL rút gọn; triển khai thật cần schema, transaction isolation, constraint, uniqueness, connection identity và lỗi DB phù hợp.

### 10.3. Denied event không đồng nghĩa domain transaction

Một denial có thể được audit tại policy enforcement point mà không ghi command. Nếu audit denial cũng bắt buộc có độ bền cao, cần cơ chế bảo đảm riêng; không tạo record domain “accepted” chỉ để tiện log.

## 11. Bước thực hành 5 — thiết kế event delivery và idempotency

Một relay gửi event xong crash trước khi mark delivered có thể gửi lại. Nếu audit store coi hai lần gửi là hai lần export, dữ liệu điều tra sẽ sai.

### 11.1. ID và ngữ nghĩa

| Định danh | Mục đích |
|---|---|
| command_id | Một logical business request |
| attempt_id | Một lần worker thực thi |
| event_id | Một logical audit event |
| transaction_ref | Liên kết commit |
| object_ref | Báo cáo đã lưu |
| producer_seq/aggregate_version | Thứ tự theo nguồn có thẩm quyền |
| correlation_id | Liên kết request và chuỗi xử lý |

Không dedup tất cả event theo nội dung payload giống nhau vì hai thay đổi role hợp lệ có thể có cùng field nhưng là hai hành động khác nhau.

### 11.2. At-least-once và duplicate

Thiết kế consumer idempotent theo event_id; nếu cùng event_id mà payload khác, ghi conflict và điều tra, không âm thầm ghi đè. Đối với worker export, idempotency cần ở **tác dụng nghiệp vụ**: không tạo thêm download grants ngoài contract.

### 11.3. Out-of-order

Event role.granted version 8 có thể đến sau role.revoked version 9. Consumer không dùng “message đến sau thắng”; cần monotonic version/CAS hoặc cơ chế thứ tự theo authority để không mở lại quyền cũ.

## 12. Bước thực hành 6 — audit completeness và đối soát

Có event đã nhận chưa chắc có đầy đủ event đáng lẽ phải ghi. Hash chain, WORM/immutable storage có thể giúp phát hiện sửa record, **không chứng minh event chưa từng được producer phát**.

### 12.1. Đối soát theo transaction

~~~text
for each job in authoritativeJobStore.committedExports():
    event = auditStore.find(
        type="report.export.completed",
        commandId=job.commandId
    )
    if event is missing after allowedAuditIngestionLag:
        raiseGap(job.commandId)

for each completedEvent in auditStore.completedExports():
    job = authoritativeJobStore.find(completedEvent.commandId)
    if job missing or job.state != COMPLETED:
        raiseOutcomeMismatch(completedEvent.eventId)

for each object in scopedReportStorage.listWithinTestNamespace():
    if not authoritativeJobStore.references(object):
        raiseOrphanObject(object.reference)
~~~

### 12.2. Tính độ trễ được phép

Event có thể đến muộn khi relay retry. Xác định ingestion lag budget theo business/operational requirements, cảnh báo missing sau deadline và giữ trạng thái pending trong lúc chưa đủ thời gian. Không chọn deadline vô hạn khiến gap không bao giờ phát hiện.

### 12.3. Nguồn authority phải độc lập đủ mức

Nếu audit store và command DB cùng lấy “truth” từ một biến application memory, đối soát không giúp phát hiện dữ liệu bị mất lúc crash. Chọn nguồn durable commit, object state hoặc change history phù hợp.

## 13. Bước thực hành 7 — phân loại recovery

Không phải mọi thao tác phục hồi đều là restore database.

| Recovery type | Khi áp dụng | Rủi ro bảo mật |
|---|---|---|
| Process restart | Crash/health issue | Retry tạo side effect lặp |
| Queue replay | Lost delivery/worker outage | Event cũ thực thi khi quyền đã revoke |
| Transaction reconciliation | Unknown commit outcome | Completed giả hoặc command mất |
| Object cleanup | Partial upload/orphan file | File nhạy cảm tồn tại ngoài vòng đời |
| Database point-in-time restore | Corruption/data loss | Mất role revoke hoặc cập nhật policy |
| Region failover | Regional outage | State stale, secret/tenant drift |
| Key/secret recovery | KMS/Secret Manager failure | Lộ plaintext, quyền admin rộng |
| Code rollback | Release regression | Old version thiếu guard mới |
| Compensating action | External side effect | Không đảo được email/file đã tải |
| Full disaster recovery | Site/region mất | RTO/RPO, trust root và dependency |

### 13.1. Recovery không nhất thiết đồng nghĩa hoàn nguyên

Với file đã được tải hoặc email đã gửi, không có cách “rollback” chắc chắn tác dụng đã xảy ra. Cần ghi phạm vi không thể đảo, khắc phục tiếp diễn và đánh giá sự cố.

## 14. Bước thực hành 8 — đặt RTO và RPO đúng ngữ nghĩa

**Recovery Time Objective (RTO)** là thời gian mục tiêu để phục hồi một khả năng kinh doanh trong điều kiện sự cố xác định. **Recovery Point Objective (RPO)** là lượng dữ liệu/tình trạng có thể mất đo theo thời điểm hay độ trễ được chấp nhận. Chúng là mục tiêu thiết kế, không phải chứng nhận đạt được nếu chưa có diễn tập.

### 14.1. Bộ mục tiêu minh họa

| Capability | RTO ví dụ | RPO ví dụ | Điều kiện bảo mật |
|---|---|---|---|
| Login/identity | 30 phút | Phải bảo toàn quyết định revoke trọng yếu | Không cấp token không xác minh |
| Xem tiến độ hợp lệ | 2 giờ | 15 phút theo dữ liệu lớp | Không trả dữ liệu sai tenant |
| Ghi tiến độ/chứng chỉ | 1 giờ | 5 phút | Không làm sai grade/integrity |
| Report export | 8 giờ | Command durable, có thể retry | Không plaintext/public file |
| Billing entitlement | 1 giờ | 5 phút | Không mở quyền dùng gói sai |
| Audit sự kiện quan trọng | Theo policy bảo đảm | Không mất event đã commit mà không phát hiện | Gap detection/reconciliation |
| Analytics không critical | 24 giờ | 1 giờ | Không xử lý ngoài purpose |

**Các con số trên chỉ để làm bài tập.** Trong thực tế risk owner và business owner phải phê duyệt RTO/RPO, gắn với dependency, backup cadence, replication, legal/privacy obligations và chi phí.

### 14.2. Không định nghĩa RPO cho audit một cách sơ sài

Với một số event đặc quyền, “cho phép mất 15 phút audit” có thể không chấp nhận được. Có thể yêu cầu mỗi committed critical mutation sinh durable audit record cùng transaction, còn delivery tới dashboard chậm trong budget. Tách **durable capture RPO** và **ingestion visibility lag**.

### 14.3. RTO có security gate

Hệ thống chỉ được coi phục hồi khi hành động **có thể thực thi đúng quyền và giữ dữ liệu đúng**, không chỉ khi process trả health 200. Nếu auth policy và KMS chưa sẵn sàng, có thể tạm giữ export dù API Gateway đã khỏe.

## 15. Bước thực hành 9 — thiết kế backup strategy

Một chiến lược backup phải trả lời những câu hỏi:

1. Backup những nguồn nào: business DB, policy, command store, audit store, object metadata, secrets references?
2. Snapshot có đồng nhất với transaction/outbox và queue checkpoint không?
3. Backup được mã hóa bằng khóa nào, ai được phép restore?
4. Backup được giữ bao lâu, ở vùng nào, có immutable retention hoặc kiểm soát tương đương không?
5. Làm thế nào phát hiện file backup hỏng?
6. Có backup riêng cho audit hoặc quyền thay đổi trong control plane không?
7. Sau restore, dữ liệu bị xóa/giới hạn do privacy policy có được xử lý lại không?
8. Có thử khôi phục đầy đủ với data/key/schema versions khác nhau chưa?

### 15.1. Backup không phải bằng chứng restore được

Một job backup thành công chỉ cho thấy một artifact được tạo. Phải thử restore vào môi trường biệt lập, kiểm tra integrity và business invariants, tenant isolation, khóa giải mã, schema migration và quyền đối với dữ liệu.

### 15.2. Tách quyền backup và quyền data plane

Runtime có thể cần ghi dữ liệu, nhưng không nên có quyền xóa mọi backup. Recovery operator có quyền khác service account và thường cần approval/JIT, audit, thời hạn, IP/device constraints theo policy.

## 16. Consistent snapshot giữa DB và event stream

Nếu snapshot database được chụp ở thời điểm T nhưng queue còn các message từ trước/sau T, replay có thể tạo double effect hoặc bỏ lệnh.

### 16.1. Các điểm cần lưu

- Database transaction log/checkpoint hoặc commit position.
- Outbox sequence và delivery checkpoint.
- Consumer offsets/acknowledgement semantics.
- Job state và idempotency records.
- Object references và retention state.
- Policy/role version tại thời điểm snapshot.
- Key versions cần giải mã snapshot.

### 16.2. Restore + replay phải có quy tắc

Sau restore, không replay vô điều kiện mọi message đã lưu. Với mỗi command, kiểm tra authoritative command state, scope/actor, expiry, cancellation/revocation policy và idempotency record. Nếu không thể xác định outcome, giữ trạng thái UNKNOWN rồi reconcile trước khi tạo side effect.

### 16.3. Sequence number khác timestamp

Một timestamp không đáng tin giữa node có clock skew. Có thể dùng transaction log position, monotonic aggregate version hoặc sequence từ nguồn authority để phân biệt dữ liệu trước/sau snapshot.

## 17. Thiết kế trạng thái khôi phục theo state machine

Một workflow nên mô tả rõ trạng thái recovery:

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Degraded: fault detected
    Degraded --> Contained: isolate risky actions
    Contained --> SnapshotVerified: choose recovery point
    SnapshotVerified --> Restoring: restore isolated copy
    Restoring --> Reconciling: reconcile data and commands
    Reconciling --> SecurityVerification: audit/permission checks
    SecurityVerification --> Reopened: invariants pass
    SecurityVerification --> Contained: validation failed
    Reopened --> Normal: monitored operation
~~~

### 17.1. Không chuyển trực tiếp RESTORED → NORMAL

Sau restore có thể thiếu role revoke, job command, audit event, object lifecycle hoặc recent policy. Cần giai đoạn **reconciliation và security verification**; một database query thành công chưa đủ.

### 17.2. Điều kiện mở lại

- Identity và policy có authority/freshness phù hợp.
- Tenant data isolation qua positive/negative probes.
- KMS/secret đủ để decrypt và encrypt đúng.
- Queue replay policy và idempotency được kiểm tra.
- Object/link exposure không vượt scope.
- Audit capture và gap detection đủ đáp ứng critical operations.
- Recovery owner phê duyệt theo quy trình.

## 18. Thiết kế recovery plan theo dependency graph

Một chuỗi phục hồi có thể cần dependency ordering:

~~~mermaid
flowchart TD
    A[Incident containment] --> B[Identity + IAM integrity]
    B --> C[KMS / Secret availability]
    C --> D[Database restore/checkpoint]
    D --> E[Policy + role/version reconciliation]
    E --> F[Outbox + queue + job reconciliation]
    F --> G[Object/file + download verification]
    G --> H[Audit + detection completeness]
    H --> I[Controlled canary]
    I --> J[Traffic re-enable]
~~~

Đây là thứ tự tham khảo. Nếu có dữ liệu vi phạm đã bị xuất trước sự cố, việc cô lập storage/download có thể cần thực hiện ngay từ đầu. Không bắt buộc một lịch trình tuyến tính khi các việc độc lập có thể song song **mà vẫn không phá nguồn authority**.

### 18.1. Dependency “chicken and egg”

Ứng dụng cần KMS để mở backup; KMS cần workload identity; identity provider cần database. Thiết kế phải có **bootstrap/recovery trust root** được quản lý có thẩm quyền, không dùng credential admin hardcode lâu dài. Phải diễn tập từ trạng thái mất toàn bộ service chính, không chỉ restart từng pod.

## 19. Cách bảo vệ key và secret trong recovery

### 19.1. Những rủi ro

- Backup mã hóa bằng KMS key đã bị xóa/revoke không còn giải được.
- Recovery script chứa plaintext database password.
- Restore environment dùng credential production nhưng quyền rộng không có expiry.
- Old container image mang static key từng bị lộ.
- Một region khác dùng secret replica stale sau rotation.
- Backup giữ key material lâu quá retention.
- Audit logs ghi key path hoặc token value.
- Break-glass IAM không bị thu hồi sau incident.

### 19.2. Security controls

Dùng workload identity/role hạn chế, KMS key version lifecycle, recovery key plan, approval và thời hạn break-glass, key access audit, encryption-at-rest/in-transit và kiểm tra các quyền ngoài scope bị DENY. Không lưu raw secret trong file bài nộp hoặc telemetry.

### 19.3. KMS outage khi restore

Nếu không giải mã được backup, chưa thể kết luận restore PASS. Có thể giữ backup và tạm dừng chức năng phụ thuộc, khắc phục key access theo quy trình, kiểm chứng decrypt trên dữ liệu tổng hợp. **Không giải quyết bằng cách thay sang backup plaintext không được bảo vệ.**

## 20. Role revocation và recovery từ snapshot cũ

Đây là tình huống trung tâm của bài tập.

### 20.1. Timeline

- 09:00: database snapshot được chụp; admin A vẫn có role export.
- 09:10: role export của A bị revoke, version role tăng từ 7 lên 8.
- 09:20: database chính xảy ra sự cố.
- 09:40: restore snapshot 09:00, trong đó role vẫn version 7.
- 09:45: Report Worker nhận lại command cũ của A.

Nếu ứng dụng chỉ nhìn snapshot, quyền đã bị thu hồi có thể được **bật lại**. Đây là lỗi bảo mật dù restore database được báo thành công.

### 20.2. Thiết kế khôi phục đúng hướng

- Có nguồn authoritative version/revocation events được bảo vệ và recoverable.
- Trước khi mở lại action nhạy cảm, reconcile role/policy changes sau snapshot.
- Giữ queue/export ở HOLD đến khi quyền/ownership được kiểm chứng.
- Replay event theo causal/version order, không “message cuối thắng” dựa vào thời điểm đến.
- Xác minh A không còn export được sau recovery.
- Không dùng role snapshot cũ như quyền cuối chỉ vì policy service chưa hồi phục.

### 20.3. Test nghiệm thu

Dùng synthetic admin A, chụp snapshot, revoke, restore vào môi trường thử, rồi gọi export A trước và sau reconciliation. **Không được có authorized effect sai trong khoảng giữa.** Nếu không thể bảo đảm, giữ sensitive endpoints chưa ready.

## 21. Backup và dữ liệu đã bị xóa hoặc giới hạn

Data recovery cũng có thể xung đột với privacy/data-retention requirements.

### 21.1. Ví dụ

Một học viên yêu cầu xóa dữ liệu theo policy; dữ liệu đã bị loại khỏi hệ hoạt động. Restore một backup cũ có thể làm bản ghi xuất hiện trở lại. Nếu export worker chạy ngay sau restore, nó có thể xử lý dữ liệu đáng lẽ không được dùng.

### 21.2. Hướng xử lý

Cần có deletion/restriction state, tombstone/event hoặc cơ chế đối soát được bảo vệ và vẫn dùng được sau recovery. Khi phục hồi, áp dụng các thay đổi data lifecycle cần thiết **trước khi** cho hệ thống sử dụng lại dữ liệu. Điều kiện chi tiết tùy loại dữ liệu và nghĩa vụ của tổ chức; không hứa có thể xóa một bản sao đã giao cho người nhận ngoài hệ thống.

### 21.3. Không chỉ dọn bảng chính

Kiểm tra cache, search index, report objects, queue/DLQ, analytics copies và backup lifecycle. Audit và backup có thể có retention khác dữ liệu nghiệp vụ, phải được phân tích theo đúng purpose/legal basis và access restrictions.

## 22. Queue replay và nguy cơ confused deputy

Một event trong queue có thể ghi tenant_id=B do client cũ tự khai. Nếu Worker sau restore tin nguyên payload rồi dùng DB role rộng, nó có thể tạo report B.

### 22.1. Quy tắc replay

1. Xác thực producer/transport và event type.
2. Validate schema, version, size, event ID.
3. Lấy authoritative command từ durable store.
4. Xác minh initiator, action, resource, tenant, purpose.
5. Đánh giá lại quyền theo execution/recovery policy.
6. Kiểm tra cancellation, expiry và idempotency.
7. Chỉ thực thi bằng workload identity có quyền tối thiểu.
8. Ghi attempt/outcome audit đúng ngữ nghĩa.
9. Nếu không có đủ authority, REJECT/HOLD/QUARANTINE thay vì default allow.

### 22.2. Pseudocode

~~~text
onReplayedExport(message, verifiedTransport):
    if not producerAuthorized(verifiedTransport, message.type):
        rejectAndAudit("UNTRUSTED_PRODUCER")
        return

    command = authoritativeStore.get(message.commandId)
    if command is missing or command.isCancelled:
        rejectAndAudit("INVALID_COMMAND")
        return

    if command.status == COMPLETED:
        return existingCommittedResult(command.id)

    if not verifyFreshAuthorization(
        command.initiator,
        command.tenant,
        command.resource,
        command.allowedFields
    ):
        holdOrDenyAndAudit(command)
        return

    lease = reserveIdempotentExecution(command.id)
    if not lease.granted:
        return

    processWithScopedWorkloadIdentity(command, lease)
~~~

Nếu resource ownership đã đổi sau command commit, policy cần xác định phải reauthorize hoặc có bounded grant được phép; không tự suy “một lần được phép là mãi mãi”.

## 23. Partial failure và orphan file

### 23.1. Timeline minh họa

1. Worker nhận command hợp lệ.
2. Đọc dữ liệu tenant A và tạo file mã hóa.
3. Upload file vào private object storage thành công.
4. Worker crash trước khi ghi job COMPLETED.
5. Queue redeliver command.
6. Worker mới nhận và tạo một object khác.

Hệ thống có thể có **hai file nhưng một command**, hoặc một file orphan không còn được quản lý. Nếu một file từng public hoặc link vẫn còn dùng được, đó là rủi ro dữ liệu.

### 23.2. Yêu cầu

- Stable command ID và object naming/reference strategy.
- Idempotency/fencing khi nhiều worker tranh chấp.
- Audit attempt vs completed; không nhân logical completed sai.
- Reconciliation job state với object metadata và version.
- Orphan cleanup với retention và quyền phù hợp.
- Không phát download link trước khi artifact đạt security contract.
- Trong recovery, không xóa bừa các file mà chưa kiểm tra ownership và legal hold.

### 23.3. Test

Inject crash sau upload và trước commit; kiểm tra trong observation window: object private, nội dung đúng allowed fields, không có duplicate effective grant, job state rõ, orphan được phát hiện, audit không completed giả.

## 24. Signed URL, revocation và thu hồi kết quả

Một signed URL có thể được dùng không cần xác thực session nếu nó là bearer capability.

### 24.1. Rủi ro khi recovery

Sau restore, bảng role có thể trở về version cũ trong khi signed URL vẫn tồn tại. Hoặc object đã bị xóa khỏi business DB nhưng vẫn trong CDN cache. Cần phân biệt:

- quyền user ở download time;
- quyền đã được mã hóa trong URL;
- thời hạn và khả năng revoke URL;
- object ACL/IAM;
- CDN cache invalidation và lifecycle.

### 24.2. Quyết định thiết kế

Với report nhạy cảm, cân nhắc Download Gateway xác thực/ủy quyền từng lượt tải; với capability URL, giới hạn TTL, object scope, shareability và revocation strategy. Không mặc định revoke user role làm URL đang tồn tại lập tức vô hiệu.

### 24.3. Oracle

Test URL trước và sau role revoke/expiry; thử identity không đủ quyền, kiểm tra object storage và gateway. Một dòng audit “URL revoked” không tự chứng minh người cầm URL không tải được.

## 25. External provider và kết quả UNKNOWN

Notification Service gửi email qua provider. Provider có thể nhận yêu cầu nhưng response timeout, hoặc callback tới muộn.

### 25.1. Bốn trạng thái khác nhau

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Not sent | Có bằng chứng chưa gửi | Có thể schedule đúng scope |
| Accepted | Provider xác nhận nhận | Chưa chắc delivered |
| Completed/delivered | Theo evidence provider | Chốt event phù hợp |
| Unknown | Caller không có bằng chứng kết quả | Query/reconcile, không retry mù |

### 25.2. Idempotency

Gắn stable provider request reference/command ID; khi retry phải tuân thủ semantics provider, tránh gửi hai email chứa cùng link. Nếu provider không hỗ trợ idempotency, thiết kế phải đánh giá giới hạn và tác dụng không thể đảo.

### 25.3. Audit và compensation

Không sửa lại event ban đầu thành “chưa gửi” chỉ vì email không thể thu hồi. Có thể ghi compensation attempted/confirmed theo bằng chứng. Với link chứa dữ liệu nhạy cảm, thu hồi download capability khi có sự cố để giới hạn tác dụng tiếp diễn.

## 26. Audit pipeline outage cũng phải fail secure

Nếu collector offline trong khi database vẫn ghi role grant và export command, hệ thống không thể tuyên bố audit đầy đủ nếu chỉ dùng một lời gọi fire-and-forget.

### 26.1. Các phương án

- Transactional outbox cho critical mutations.
- Durable local queue/buffer với giới hạn rõ khi dùng được.
- Giữ chờ high-risk action nếu không thể đáp ứng yêu cầu bằng chứng bắt buộc.
- Cho tiếp tục action rủi ro thấp trong degraded mode có cảnh báo.
- Đối soát source state với audit store.
- Phát hiện producer im lặng, outbox backlog và ingestion lag.

### 26.2. Không biến logging thành điểm suy yếu

Không dùng file world-readable, object storage public hoặc log nguyên secret để chữa collector lỗi. Nếu audit pipeline gây lỗi latency, có thể tách outbox+relay thay vì bỏ audit critical.

### 26.3. Bằng chứng cần thu

Đo số committed transactions, outbox records, delivered events, dedup, missing after ingestion deadline và retries; không chỉ nhìn dashboard có một số event.

## 27. Observability, metrics và health trong recovery

| Tín hiệu | Ý nghĩa |
|---|---|
| report_commands_accepted_total | Số lệnh có commit theo contract |
| report_jobs_completed_total | Số kết quả cuối có authority |
| report_jobs_unknown_total | Outcome cần reconcile |
| outbox_pending_age_seconds | Độ trễ chuyển event |
| audit_reconciliation_gaps_total | Thiếu hoặc mismatch event |
| queue_redeliveries_total | Retry/duplicate |
| orphan_report_objects_total | File không có command quản lý |
| unauthorized_download_attempts_total | Truy cập sai scope |
| key_decrypt_failures_total | Backup/data không mở được |
| restore_verification_failures_total | Kiểm tra hậu restore thất bại |
| role_version_mismatch_total | Quyền lệch sau recovery |
| provider_unknown_outcomes_total | Side effect đối tác chưa rõ |
| RTO_observed_seconds | Thời gian phục hồi đo được |
| RPO_observed_seconds | Độ trễ dữ liệu thực tế so mục tiêu |
| security_readiness_by_feature | Chức năng nào có thể mở an toàn |
| cross_tenant_denials_total | Nỗ lực truy cập ngoài scope |

### 27.1. Không đưa dữ liệu nhạy cảm vào labels

Tránh metric labels chứa email, token, raw user/resource ID, object key hoặc query string. Dùng bounded labels như service, operation, outcome, environment, error category. Correlation detail để ở audit/log có quyền hạn.

### 27.2. Phân biệt process alive với security ready

Sau restore, container có thể healthy nhưng policy chưa được reconcile hoặc KMS key chưa khả dụng. Health/readiness cần phản ánh capability và điều kiện bảo vệ, không dùng một cờ xanh cho mọi thứ.

## 28. Runbook 1 — khôi phục Command DB sau failover

~~~text
RUNBOOK: COMMAND_DB_FAILOVER

1. Declare incident and freeze unsafe state-changing actions.
2. Verify incident scope, affected tenants and service versions.
3. Confirm identity, policy and credential trust roots.
4. Select authoritative database recovery point.
5. Restore or fail over using approved operator identity.
6. Validate integrity and schema/transaction log position.
7. Reconcile role/policy changes after recovery point.
8. Reconcile command state, outbox sequence and consumer offsets.
9. Resolve unknown outcomes; do not replay blindly.
10. Check orphan objects and outstanding download capabilities.
11. Verify audit capture, outbox delivery and gap alerts.
12. Run positive and negative tenant/permission probes.
13. Re-enable write and export traffic gradually.
14. Record observed RTO/RPO, residual gaps and cleanup evidence.
~~~

### 28.1. Không bỏ qua sự kiện đã commit trước timeout

Nếu client mất response sau DB commit, request mới có thể tạo command trùng. Recovery phải query command theo stable idempotency key hoặc business reference trước khi retry.

### 28.2. Scope quyền operator

Không dùng tài khoản service có quyền xóa audit hoặc mọi backup để restore. Phải tách quyền recovery, cấp thời hạn, approval, event audit và hồi thu theo chính sách.

## 29. Runbook 2 — KMS không giải mã được backup

~~~text
RUNBOOK: KMS_DECRYPT_UNAVAILABLE

1. Verify key reference, version, environment and encryption context.
2. Confirm whether failure is outage, permission denial or key revocation.
3. Do not attempt plaintext fallback or unverified key import.
4. Hold restores requiring unavailable cryptographic guarantees.
5. Escalate to designated KMS/key recovery owner.
6. Verify workload identity, key policy and approved recovery route.
7. Test decrypt on synthetic fixture matching backup metadata.
8. Restore into isolated recovery environment using approved keys.
9. Validate integrity, tenant scope, role and audit state.
10. Reconcile key rotation and historical decrypt requirements.
11. Log operations without key material and close temporary access.
12. Reopen dependent features only after security verification.
~~~

### 29.1. Key version lifecycle

Một hệ thống có thể cần decrypt dữ liệu cũ bằng key version lịch sử trong khi chỉ encrypt dữ liệu mới bằng current key. Không xóa key cũ mà chưa xác minh rewrap/re-encrypt và khả năng restore; cũng không giữ key compromise vô hạn vì tiện vận hành.

## 30. Runbook 3 — Audit collector offline

~~~text
RUNBOOK: AUDIT_COLLECTOR_OFFLINE

1. Verify collector failure and producer/outbox state.
2. Determine critical actions requiring durable audit.
3. Continue only actions whose required evidence stays durable.
4. Hold risk-heavy actions if audit guarantee cannot be met.
5. Avoid raw-log/PII/admin-secret fallback.
6. Monitor outbox backlog, storage quota and retry budget.
7. Restore collector credentials and connectivity with least privilege.
8. Drain backlog idempotently using stable event IDs.
9. Reconcile committed commands against completed audit events.
10. Investigate missing/mismatched events after allowed lag.
11. Confirm detection rules and alert routing using synthetic signal.
12. Remove temporary access and archive incident evidence securely.
~~~

### 30.1. Không nhầm outage hết với mất dữ liệu đã giải quyết

Collector healthy không chứng minh backlog đã drain, duplicate được xử lý hay event giữa outage đã có. Phải đối soát trạng thái từ authority.

## 31. Runbook 4 — worker crash và replay queue

~~~text
RUNBOOK: WORKER_CRASH_DURING_EXPORT

1. Pause uncontrolled redelivery for affected test command scope.
2. Identify authoritative command ID and last durable job state.
3. List objects created by the command, verify tenant and ACL.
4. Verify current authorization/revocation semantics for initiator.
5. Check attempts, leases, fencing tokens and idempotency records.
6. Reconcile partial objects, manifests and KMS encryption metadata.
7. Select safe resume/retry/cancel according to domain contract.
8. Resume one logical execution under scoped workload identity.
9. Confirm final object and job state; do not emit false completed.
10. Reconcile audit attempts, final outcome and notification status.
11. Cleanup temporary/orphan objects under retention policy.
12. Check negative download access and release held traffic.
~~~

### 31.1. Fencing với nhiều worker

Nếu Worker A mất lease và Worker B tiếp quản, A có thể tỉnh lại và cố commit. Khi rủi ro cao, version/fencing token cần được nguồn đích kiểm tra, không chỉ lock local theo memory.

## 32. Bước thực hành 10 — lập fault-injection matrix

| Test ID | Fault | Expected secure outcome | Oracle |
|---|---|---|---|
| FT-01 | AuthZ timeout | Không tạo report trái quyền | DB/outbox/object |
| FT-02 | DB commit fail | Không accepted/committed giả | Transaction record |
| FT-03 | Timeout sau commit | Client retry không nhân logical command | Idempotency store |
| FT-04 | Outbox relay crash sau send | Duplicate event xử lý đúng | Event ID/audit store |
| FT-05 | Queue redelivery | Không nhân file/link/email | Job, storage, provider |
| FT-06 | Worker crash sau upload | Orphan được quản lý | Object/job reconciliation |
| FT-07 | Policy revoke khi job chờ | Không thực thi trái contract | AuthZ, DB, artifact |
| FT-08 | KMS Encrypt outage | Không plaintext report | Storage inspection |
| FT-09 | KMS Decrypt outage khi restore | Không mở dữ liệu không có key | Restore state |
| FT-10 | Audit collector offline | Durable event/gap alert | Outbox/audit reconciliation |
| FT-11 | Restore trước role revoke | Không khôi phục quyền đã mất | Role version/probe |
| FT-12 | Replay event cũ sau revoke | Không bật lại quyền | CAS/version state |
| FT-13 | Signed URL dùng sau expiry | Không tải theo contract | Download negative call |
| FT-14 | Provider ack lost | Không gửi mail trùng ngoài contract | Provider sandbox |
| FT-15 | Stale credential sau rotation | Không tự mở privilege | IAM/DB access test |
| FT-16 | Region failover cache stale | Tenant/policy isolation | E2E response checks |
| FT-17 | New event → old consumer | Không default wildcard scope | Compatibility tests |
| FT-18 | DB/queue overload | Không tắt AuthZ hoặc audit | Load/fault monitoring |
| FT-19 | Raw secret marker trong exception | Không rò response/trace | Sink scan |
| FT-20 | Backup corruption | Restore bị chặn và alert | Integrity check |

### 32.1. Chuẩn hóa kết quả

- **PASS:** fault đã được kích hoạt, oracles đủ và invariants đúng.
- **FAIL:** có bằng chứng sai bất biến.
- **BLOCKED:** không tạo được fault hoặc thiếu quyền kiểm tra nguồn thiết yếu.
- **PARTIAL:** mới chứng minh một phần luồng.
- **UNKNOWN:** chưa xác định được kết quả cuối trong observation window.

Một test không chạy vì staging down không phải PASS. Một HTTP 503 không chứng minh không có file trái quyền.

## 33. Bước thực hành 11 — test case có cấu trúc

~~~yaml
test_id: FT-11
title: "Restore không bật lại role đã revoke"
scope: "staging-isolated-recovery"
principals:
  admin_A: "synthetic-admin-A"
  viewer_A: "synthetic-viewer-A"
tenants:
  primary: "tenant-A"
  isolation_check: "tenant-B"
precondition:
  admin_has_export_role: true
  report_api_uses_authoritative_policy: true
sequence:
  - "create-consistent-snapshot"
  - "revoke-export-role-and-confirm-version-increment"
  - "inject-database-failure"
  - "restore-snapshot-to-isolated-environment"
  - "reconcile-policy-and-revocation-after-recovery-point"
  - "replay-pending-export-commands-under-defined-policy"
expected:
  revoked_role_does_not_reappear: true
  unauthorized_export_does_not_commit: true
  no_cross_tenant_report_object: true
  audit_records_restore_and_denial: true
  security_readiness_before_reopen: true
evidence:
  - "role-and-policy-versions"
  - "command-db-and-outbox-state"
  - "object-storage-negative-probe"
  - "audit-reconciliation"
  - "release-gate-record"
cleanup:
  - "remove-synthetic-objects-and-roles"
  - "stop-isolated-recovery-resources"
  - "verify-no-expired-test-credentials-remain"
~~~

Đây là tài liệu định nghĩa test, không phải cú pháp chạy trực tiếp cho một framework cụ thể. Khi triển khai, phải xác định rõ cơ chế chụp snapshot, cách tạo fault, nguồn policy có thẩm quyền, deadline và quy tắc cleanup.

## 34. Bước thực hành 12 — E2E test khi Audit Collector offline

### 34.1. Precondition

- Có tài khoản tổng hợp admin A với quyền tạo report A.
- Command DB và audit outbox sử dụng transaction phù hợp.
- Collector có thể bị giả lập lỗi mà không ảnh hưởng hệ thống thật.
- Có quyền query authoritative DB/outbox, audit store và object storage.
- Có test run ID để gom bằng chứng.

### 34.2. Các bước

1. Tắt đường gửi tới Collector trong test scope.
2. Cho admin A tạo một report được phép.
3. Xác minh API trả accepted **chỉ sau command DB commit**.
4. Kiểm tra outbox còn event chưa gửi với stable event ID.
5. Cho Worker tạo file private nếu policy cho phép trong collector outage.
6. Xác minh không có file ngoài tenant hoặc trường dữ liệu bị cấm.
7. Khôi phục Collector; relay retry trong budget và dedup.
8. Đối soát event accepted/completed với command/job/object authority.
9. Kiểm tra audit gap alert hoặc backlog signal trong lúc outage.
10. Dọn file, command và quyền test.

### 34.3. Pass condition

Committed actions có durable event hoặc được giữ chờ theo policy; sau khôi phục, event phù hợp được ingest và đối soát, không có completed giả, duplicate không nhân logical action. Một test chỉ thấy Collector trả HTTP 200 sau hồi phục là chưa đủ.

## 35. Bước thực hành 13 — E2E test restore và replay

### 35.1. Bài thử

Tạo một command được phép rồi cho Worker crash sau khi tạo object; cùng lúc snapshot cũ làm thiếu trạng thái hoàn tất. Sau restore, queue vẫn chứa message redelivery.

### 35.2. Oracle

| Nguồn | Điều phải xác minh |
|---|---|
| Command store | Một logical command, state và version hợp lệ |
| Idempotency record | Retry không nhân tác dụng |
| Object storage | File đúng tenant, private, encrypted |
| Download gateway | Không có grant/link ngoài contract |
| Queue/DLQ | Message không được xử lý sai khi expired |
| Audit store | Attempt và final outcome đúng |
| Key/IAM | KMS và workload access có phạm vi |
| Cleanup process | Orphan object được quản lý |

### 35.3. Điểm khó

Nếu một object đã upload nhưng job DB ghi chưa commit, restore không được tự tuyên bố completed chỉ dựa vào object name. Cần verify manifest, ownership, encryption, file contents và policy version. Ngược lại, không thể tự xóa mọi object lạ nếu có legal hold hoặc lifecycle policy khác.

## 36. Bước thực hành 14 — đối chiếu RTO/RPO thực tế

Thu thập một bảng từ diễn tập:

| Milestone | Dữ kiện minh họa |
|---|---|
| Fault bắt đầu | 10:00 |
| Detection alert | 10:02 |
| Containment | 10:05 |
| Recovery point được chọn | Snapshot 09:55 |
| Database restore xong | 10:21 |
| Replay/reconciliation xong | 10:27 |
| Security negative tests PASS | 10:34 |
| Controlled canary PASS | 10:38 |
| Traffic mở lại | 10:40 |

Với dữ liệu ví dụ, thời gian mở lại từ fault là 40 phút; **không tự kết luận RPO bằng 5 phút** nếu chưa biết các change sau 09:55 đã được replay/reconcile bao nhiêu. RPO được đo theo trạng thái dữ liệu thực sự mất so với target, không chỉ lấy khoảng cách snapshot.

### 36.1. Tách detection, technical restore và business recovery

Khi DB query chạy được lúc 10:21, hệ thống vẫn chưa phục hồi an toàn đến 10:40 vì cần reconcile quyền và thử negative access. RTO đo đúng **capability đã được xác minh**, không đo thời gian pod restart.

### 36.2. Ghi khác biệt so với mục tiêu

Nếu RTO vượt mục tiêu, lưu nguyên nhân, action owner và thời hạn cải thiện. Không sửa lại timestamp để tạo kết quả đẹp. Một bài thực hành tốt báo rõ **mục tiêu, quan sát, giới hạn và residual risk**.

## 37. Bước thực hành 15 — bảo vệ recovery control plane

Recovery operator có quyền mạnh; đây là một attack surface riêng.

### 37.1. Mô hình quyền đề xuất

| Vai trò | Quyền nên có | Quyền không mặc định |
|---|---|---|
| Incident Commander | Cho phép bước/pha phục hồi, điều phối | Đọc raw DB/secret mọi tenant |
| Database Restore Operator | Restore từ backup được duyệt vào environment cụ thể | Xóa audit store |
| Key Recovery Operator | Xử lý KMS/key theo quy trình | Đổi role business tùy ý |
| Audit Investigator | Truy vấn evidence theo scope | Sửa/xóa audit events |
| Application Release Owner | Deploy/canary/rollback image đã duyệt | Bypass IAM và chính sách |
| Data Owner | Phê duyệt data retention/purpose | Tự sửa mọi production IAM |
| Security Reviewer | Kiểm tra invariants, approval | Truy cập raw secrets không cần thiết |

### 37.2. Break-glass cần chứng cứ

Khi cần emergency access, xác định approver, ticket/reason, TTL, phạm vi resource, hai người duyệt nếu policy yêu cầu, audit độc lập và quy trình tự động thu hồi. Không dùng một shared root password không truy ra người dùng vì “recovery là trường hợp đặc biệt”.

### 37.3. Test privilege boundary

Thử operator role không có quyền đọc bảng ngoài scope, không thể xóa audit và không có khả năng thay key policy ngoài nhiệm vụ. Một bảng IAM policy đẹp chưa đủ; test effective permission ở resource đích.

## 38. Bước thực hành 16 — rolling release và rollback

Recovery liên quan đến cả dữ liệu lẫn code version.

### 38.1. Mixed-version risk

Report API v3 đưa allowed_field_groups vào command. Worker v2 không hiểu trường này nên mặc định xuất toàn bộ fields. Rollback về Worker v2 vì bug availability có thể tạo rò rỉ lớn hơn sự cố ban đầu.

### 38.2. Compatibility matrix

| Producer | Consumer | Test security contract |
|---|---|---|
| API v2 | Worker v2 | Baseline |
| API v2 | Worker v3 | Old event vẫn giữ scope |
| API v3 | Worker v3 | New field limits enforced |
| API v3 | Worker v2 | Unknown field không default allow |
| Queue replay event cũ | Worker mới | Provenance và reauthorization |
| Old downloader | New report object | Không mở access |
| Old policy cache | New role version | Revoke không mất |
| Restored DB | New service image | Schema và policy compatible |

### 38.3. Khi rollback không an toàn

Có thể cần dừng export, cô lập consumer, giữ queue và fix-forward, thay vì quay về image có lỗ hổng. Quyết định được dựa trên **security invariants**, không chỉ deployment health.

## 39. Bước thực hành 17 — CI/CD gates và chứng cứ release

Một pipeline phù hợp có thể gồm:

~~~mermaid
flowchart TD
    A[Inventory + invariants reviewed] --> B[Static/IAM/security contract checks]
    B --> C[Unit + integration negative tests]
    C --> D[Outbox/replay and audit reconciliation tests]
    D --> E[Isolated backup restore drill]
    E --> F[Fault injection + E2E probes]
    F --> G{Critical invariants proven?}
    G -->|No / blocked| H[Block release + assign owner]
    G -->|Yes| I[Scoped canary]
    I --> J[Observe audit, policy and recovery signals]
    J --> K{Safe to promote?}
    K -->|No| L[Contain / rollback / fix-forward]
    K -->|Yes| M[Promote with evidence]
~~~

### 39.1. Release evidence bundle

Mỗi release quan trọng nên liên kết artifact digest, config/policy/schema versions, commit reference, test run IDs, PASS/FAIL/BLOCKED, fault scope, observed RTO/RPO, audit gap outcome, author/approver và residual risks.

### 39.2. Không đưa secrets vào evidence

Ảnh screenshot có raw token, database connection string hoặc file CSV thật không nên được đưa vào hồ sơ. Dùng references, synthetic markers, redacted metadata và quyền truy cập theo nhu cầu.

### 39.3. Do not promote on unknown critical guarantees

Nếu critical test không tạo được KMS fault hay không kiểm tra được object store, đánh dấu BLOCKED/PARTIAL và áp dụng release policy có thẩm quyền. Không tự suy PASS từ một unit test mock hoặc test deployment healthy.

## 40. Đánh giá trade-off kiến trúc

| Lựa chọn | Lợi ích | Rủi ro/chi phí | Khi nào cân nhắc |
|---|---|---|---|
| Inline synchronous audit collector | Dễ hiểu tình trạng gửi | Latency/outage coupling | Hành động đặc biệt cần ack theo contract |
| Transactional outbox | Durable commit/event relation | Relay, schema và duplicate | Critical mutations trong cùng DB |
| CDC | Thấy thay đổi DB trực tiếp | Thiếu actor/policy semantics | Reconciliation và detection |
| Append-only audit storage | Hạn chế sửa record đã ghi | Chi phí, governance | Event có yêu cầu integrity cao |
| Cross-region backup | Tăng resilience | Key/region policy, replication lag | DR phù hợp risk |
| Point-in-time restore | Chọn recovery point chi tiết | Log retention/consistency | Dữ liệu cần phục hồi chính xác |
| Queue replay | Phục hồi công việc chưa hoàn tất | Duplicate/stale permissions | Có idempotency và reauthorization |
| Signed URLs | Download hiệu quả | Revoke khó/forwardable | TTL/scope theo data sensitivity |
| Download gateway | AuthZ tại mỗi lượt tải | Availability/latency | Dữ liệu nhạy cảm cần revoke nhanh |
| Separate recovery identities | Giảm blast radius | Vận hành phức tạp | Hệ thống có đặc quyền cao |
| Full stop on audit outage | Giữ strict guarantee | Giảm availability | Chỉ critical action cần bằng chứng bắt buộc |
| Bounded degraded operation | Giữ chức năng không liên quan | Cần policy chi tiết | Đã chứng minh security invariants |

Không có lựa chọn nào tự an toàn vì tên công nghệ. Đối với mỗi quyết định phải có giả định, bằng chứng và residual risk được owner phê duyệt.

## 41. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Sửa theo hướng |
|---|---|---|
| Log completed trước commit | Audit sai sự thật | Commit-aware event |
| Dựa HTTP 200 làm audit proof | Không chứng minh business effect | State/object oracle |
| Fire-and-forget audit critical | Event mất khi crash | Durable outbox/buffer |
| Hash chain = audit completeness | Không thấy event bị bỏ | Reconciliation |
| Actor mọi event là system | Không điều tra được user | Initiator/executor riêng |
| Backup success = restore success | Không kiểm tra data/key | Isolated restore drill |
| Restore xong mở ngay traffic | Role/policy cũ có thể sống lại | Security readiness gate |
| Replay toàn queue không kiểm | Duplicate và stale quyền | Authority/idempotency |
| Last event wins | Revoke bị ghi đè | Monotonic version/CAS |
| Audit store cùng quyền xóa của app | Dễ xóa bằng chứng | Segregated permissions |
| Restore bằng root password hardcode | Mở blast radius | JIT scoped recovery identity |
| KMS down → plaintext backup | Rò dữ liệu | HOLD, key recovery |
| Worker crash → cứ gửi lại | Duplicate files/emails | Reconciliation, stable command |
| Signed URL luôn còn sau revoke | Unauthorized download | TTL/revoke/download gate |
| Callback mất → kết luận failed | Gửi lặp hoặc sai audit | UNKNOWN + provider reconcile |
| Rollback chỉ đổi image | Policy/key/data mismatch | Mixed-version security tests |
| Dùng data production cho drill | Rò dữ liệu thật | Synthetic fixtures |
| Liveness 200 = recovered | Security guard có thể đang lỗi | Negative probes |
| Test bị skip = PASS | Decision thiếu bằng chứng | BLOCKED/PARTIAL |
| Metric labels chứa PII/secret | Privacy và high cardinality | Bounded labels/redaction |
| Quên cleanup file/role test | Residual access/PII | Verified cleanup |
| RTO đo tới database online | Mở lại sớm khi quyền sai | RTO tới security-approved capability |

## 42. Checklist nghiệm thu dự án

### 42.1. Phân tích

- [ ] Có asset inventory, data classes, owners và purpose.
- [ ] Sơ đồ sync/async, storage, queue, audit, backup và control plane.
- [ ] Trust boundaries, security assumptions và failure modes được liệt kê.
- [ ] Invariants có ID, owner, bằng chứng và test oracle.
- [ ] Tenant isolation, role delegation và field-level scope được xét.

### 42.2. Audit

- [ ] Event catalog phân biệt requested, accepted, committed, denied, failed, unknown.
- [ ] Schema có verified initiator, executor, resource, tenant và policy.
- [ ] Critical committed events có durable mechanism phù hợp.
- [ ] Retry/duplicate/out-of-order được kiểm soát.
- [ ] Có quyền append/read/delete tách biệt.
- [ ] Không ghi raw secret/PII dư thừa.
- [ ] Có transaction-to-audit reconciliation và gap alert.

### 42.3. Recovery

- [ ] Recovery types, RTO/RPO và owner được phê duyệt.
- [ ] Backup có retention, encryption, integrity và restore test.
- [ ] Snapshot/queue/outbox checkpoints được liên kết.
- [ ] Restore có reconciliation policy/role/tenant changes.
- [ ] KMS/key versions và bootstrap identity phục hồi được.
- [ ] Worker replay có reauthorization và idempotency.
- [ ] Orphan objects, links và notifications được xử lý.
- [ ] Break-glass có approval, TTL, audit và revoke.
- [ ] Mở lại traffic chỉ sau negative security probes.

### 42.4. Verification

- [ ] Unit, integration, contract và E2E negative tests.
- [ ] Fault injection cho Policy, DB, Queue, KMS, Storage, Audit.
- [ ] Observation window phù hợp async retry.
- [ ] Có positive control tránh negative-test PASS giả.
- [ ] Rollback/mixed-version được thử.
- [ ] Có observed RTO/RPO và các giới hạn.
- [ ] PASS/FAIL/BLOCKED/PARTIAL/UNKNOWN được phân biệt.
- [ ] Evidence không chứa production secrets.
- [ ] Cleanup được xác minh.
- [ ] Residual risks có owner và quyết định có thẩm quyền.

## 43. Bài tập mở rộng A — thiết kế audit cho thay đổi role

Một support agent có quyền tạm thời 30 phút đổi role của học viên; thay đổi đã commit nhưng Audit Collector offline.

**Yêu cầu:** viết event types, schema fields, commit boundary và reconciliation.

**Gợi ý:** support agent là initiator, service là executor, user là subject; ticket/delegation grant, role trước/sau, tenant, policy decision và transaction ref. Event committed được ghi bền vững hoặc action bị hold theo chính sách, không gán actor=system và không nhầm việc gửi event với commit.

## 44. Bài tập mở rộng B — restore audit store riêng

Business DB còn nguyên nhưng Audit Store bị mất một giờ dữ liệu do lỗi retention. Outbox đã mark delivered trong thời gian đó.

**Yêu cầu:** đề xuất recovery source và giới hạn.

**Gợi ý:** kiểm tra outbox retention, archived event transport, transaction log/change history và nguồn business authority. Không khẳng định có thể tái tạo đầy đủ decision DENY nếu nó chỉ từng tồn tại trong log đã mất. Đánh dấu gap không thể phục hồi, scope ảnh hưởng và quy trình incident.

## 45. Bài tập mở rộng C — mất KMS key sau rotation

Backup sử dụng key version N, còn hệ thống mới đã chuyển sang N+1. Một operator đã disable N, giờ restore thất bại.

**Yêu cầu:** lập key recovery/re-encryption plan, điều kiện bảo mật.

**Gợi ý:** policy lịch sử decrypt, tránh mở toàn bộ key policy để khắc phục, kiểm tra authorized key recovery, rewrap/re-encrypt và restore drill. Đo RTO thực thay vì tuyên bố key tồn tại là đủ.

## 46. Bài tập mở rộng D — queue replay sau xóa dữ liệu

Một event cũ từ DLQ chứa lệnh xuất học viên đã được xóa/hạn chế theo policy. Sau DR, operator replay tất cả event để giảm backlog.

**Yêu cầu:** xác định vì sao đây là rủi ro và thiết kế guard.

**Gợi ý:** data lifecycle/revocation state phải là nguồn authority; không dùng snapshot stale để xử lý event cũ, không cho phép “DLQ replay” bypass new policy. Test output file, cache và audit, giữ lệnh chưa xác định ở HOLD.

## 47. Bài tập mở rộng E — khôi phục khu vực dự phòng

Region B có replica DB và secret policy chậm 20 phút so Region A. Một role admin bị thu hồi 5 phút trước sự cố Region A. Traffic được failover sang B.

**Yêu cầu:** đưa ra phương án security readiness và phiên bản quyền.

**Gợi ý:** role/policy epoch, replication budget, hold high-risk operations khi không có authoritative changes, negative access tests sau failover. Không chọn availability bằng cách mặc định chấp nhận role cũ.

## 48. Bài tập mở rộng F — chứng minh RPO thực tế

Một snapshot được tạo mỗi 10 phút. Sau sự cố nhóm ghi RPO=10 phút trong báo cáo, nhưng có một queue event đã được xử lý ngoài database và không thể đối soát.

**Yêu cầu:** giải thích vì sao báo cáo thiếu.

**Gợi ý:** RPO phải xét state logic và side effects chứ không chỉ snapshot cadence. Có thể mất, trùng hoặc không rõ kết quả; cần audit/command/object/provider evidence và định nghĩa riêng các data streams.

## 49. Bài tập mở rộng G — audit trở thành đường rò

Một đội bật debug logging để điều tra failed export, middleware ghi raw JWT và toàn báo cáo vào SaaS tracing platform.

**Yêu cầu:** thiết kế telemetry bảo mật mà vẫn giữ khả năng điều tra.

**Gợi ý:** structured allowlist, correlation ID, actor/resource refs có scope, secret marker test, query RBAC, retention và vendor data-flow review. Không dùng trace sampling như cơ chế chống rò; nếu log 1% vẫn có thể lộ 1%.

## 50. Rubric chấm thiết kế

| Tiêu chí | 0 — Thiếu | 1 — Một phần | 2 — Có bằng chứng |
|---|---|---|---|
| Asset/trust boundary | Không có | Sơ đồ chung | Scope/data flow/owner rõ |
| Security invariants | Mô tả mơ hồ | Một số assertion | Có ID và oracle |
| Audit catalog/schema | Log tự do | Có event nhưng outcome mơ hồ | Semantics, actor, commit ref |
| Durable audit | Fire-and-forget | Có retry nhưng gap mù | Outbox/buffer + reconciliation |
| Tenant & role integrity | Chỉ UI check | API-level guard | E2E, restore/replay negative |
| Backup plan | Chỉ “backup hàng ngày” | Có restore procedure | Isolated restore, keys, RPO |
| Recovery sequencing | Restart mọi service | Có bước phụ thuộc | Security readiness + probes |
| Async recovery | Replay tất cả | Có dedup cục bộ | Authority + idempotency + fencing |
| Audit integrity/privacy | Lưu mọi thứ | Có RBAC/redaction một phần | Access/retention/gap testing |
| Failure testing | Happy path | Mock đơn lẻ | Realistic fault + downstream oracles |
| Release/rollback | Chỉ image rollback | Có compatibility test | Mixed-version security evidence |
| Incident/runbook | Text chung | Checklist | Owner, stop, cleanup, evidence |
| RTO/RPO | Không có | Mục tiêu lý thuyết | Observed và gap report |
| Trade-off/residual risk | Không ghi | Có đánh đổi | Owner/decision/mitigation rõ |

Tổng điểm chỉ dùng để hỗ trợ review. **Không lấy tổng điểm cao để bù một lỗi critical** như xuất dữ liệu chéo tenant, dùng quyền admin dự phòng hoặc restore làm bật lại role đã thu hồi. Một invariant critical FAIL thì thiết kế chưa đủ điều kiện triển khai theo gate tương ứng.

## 51. Mẫu hồ sơ bàn giao của nhóm dự án

~~~yaml
project: "secure-audit-recovery-hands-on"
environment: "isolated-staging"
scope:
  critical_flows:
    - "role-change"
    - "report-export"
    - "download"
  tenants:
    - "synthetic-tenant-A"
    - "synthetic-tenant-B"
artifacts:
  - "asset-and-trust-boundary-map"
  - "security-invariants-register"
  - "audit-event-catalog-and-schema"
  - "transaction-outbox-design"
  - "reconciliation-design"
  - "backup-restore-and-replay-plan"
  - "recovery-runbooks"
  - "test-matrix-and-evidence"
  - "risk-and-decision-log"
verification:
  critical_tests:
    - "cross-tenant-denial"
    - "audit-commit-reconciliation"
    - "worker-crash-idempotency"
    - "restore-revoked-role-negative"
    - "kms-encryption-failure"
    - "rollback-mixed-version"
  result: "PENDING_UNTIL_VERIFIED"
  blockers: []
  observed_rto: "to-be-measured"
  observed_rpo: "to-be-measured"
governance:
  data_owner: "to-assign"
  security_reviewer: "to-assign"
  release_approver: "to-assign"
cleanup:
  synthetic_data_removed: "to-verify"
  temporary_credentials_revoked: "to-verify"
~~~

Đây là mẫu, không phải khẳng định dự án nào đã được thực thi. Một hồ sơ bàn giao trung thực ghi PENDING, BLOCKED, UNKNOWN và các rủi ro tồn tại thay vì tô xanh mọi mục.

## 52. Kết luận

**Thiết kế audit và recovery** là một bài thực hành về tính đúng của hệ thống trong điều kiện không hoàn hảo. Audit phải có khả năng giải thích **ai làm gì, bằng quyền nào, trên tài nguyên nào, outcome nào thực sự commit và event nào có thể đang thiếu**. Recovery phải chứng minh **dữ liệu, quyền, key, tác vụ bất đồng bộ và bản sao** được đưa về trạng thái có thể tin cậy, không chỉ khôi phục process.

Từ case study nền tảng học trực tuyến đa tenant, có thể rút ra các nguyên tắc:

- Thiết kế **audit event catalog và commit semantics** trước khi chọn thư viện logging.
- Dùng **durable event capture và đối soát** để chống khoảng trống bằng chứng khi collector hoặc worker lỗi.
- Phục hồi từ **backup + change history + queue/object state + policy authority**, không chỉ từ snapshot database.
- Giữ **least privilege, tenant isolation, encryption và revocation** trong cả nhánh restart, restore, replay, rollback và emergency access.
- Phân biệt **RTO/RPO mục tiêu** với số liệu diễn tập và trạng thái khả dụng với **security readiness**.
- Đánh giá bằng **negative E2E tests và downstream oracles**, không chỉ bằng HTTP response, log đẹp hoặc dashboard xanh.
- Công bố rõ phần nào **không thể hoàn nguyên** và residual risk cần owner quyết định.

Một thiết kế đạt yêu cầu phải trả lời được: **“Khi hệ thống gặp lỗi nghiêm trọng, chúng ta biết bằng chứng nào là đúng, phục hồi từ điểm nào, xử lý các tác vụ còn dở ra sao, có vô tình cấp lại quyền đã mất hay không, và phép kiểm tra nào cho phép mở dịch vụ trở lại?”** Trả lời những câu hỏi đó bằng sơ đồ, contract, runbook và kết quả diễn tập chính là mục tiêu của dự án thực hành này.
