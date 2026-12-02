# Audit trail

## 1. Tình huống mở đầu: “Ai đã tải bảng điểm này?”

Một nền tảng học tập dùng Spring Boot, PostgreSQL, object storage và các dịch vụ analytics. Một đối tác báo cáo đã nhận một bảng điểm chứa thông tin cá nhân mà họ không được phép xem. Bộ phận bảo mật cần biết:

- Ai tạo bản export, bằng danh tính hoặc service account nào?
- Trên tài sản/tenant/khóa học nào, đã truy cập loại dữ liệu gì?
- Quyền và nhãn phân loại tại thời điểm ấy là gì?
- Hành động có bị policy chặn, được cho phép hay dùng ngoại lệ?
- File được gửi tới người nhận nào, bằng kênh nào?
- Có thay đổi classification hoặc sharing rule trước khi export không?
- Hệ thống đã thực sự cung cấp dữ liệu hay chỉ nhận một yêu cầu?
- Các bản sao, log, ticket và bên nhận hiện nằm ở đâu?

Giả sử application log chỉ có:

```text
2026-11-30 08:30:12 INFO Download requested
2026-11-30 08:30:13 INFO 200 OK
```

Hai dòng này không đủ giải trình danh tính, tài nguyên, quyền, quyết định, mục đích hay phạm vi. Ngược lại, nếu log nguyên request, token xác thực và toàn bộ CSV, đội vận hành đã tạo thêm một bản sao dữ liệu nhạy cảm, có thể lưu lâu hơn nguồn và được đọc bởi nhiều người hơn.

**Audit trail** là chuỗi bản ghi có cấu trúc về những sự kiện và quyết định cần giải trình, được thiết kế với khả năng truy vết, bảo vệ tính toàn vẹn, phân quyền, retention và kiểm chứng. Mục tiêu không phải “ghi tất cả mọi thứ”, mà là **ghi đủ để tái dựng những hành động có ý nghĩa bảo mật/nghiệp vụ mà không nhân bản dữ liệu không cần thiết**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài **Audit trail** thuộc chương **Logging và telemetry**. Module hướng tới phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích/phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa và bảo vệ log/bản sao/dữ liệu thử trong toàn bộ vòng đời. Audit trail là lớp bằng chứng hỗ trợ các kiểm soát đó, nhưng chính audit cũng phải chịu data protection.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **audit trail**, application/diagnostic logs, access logs, security events, metrics và distributed tracing.
2. Thiết kế audit event đủ trả lời **ai – hành động nào – tài sản gì – khi nào – trong context/purpose nào – quyết định/kết quả thế nào**.
3. Áp dụng **data minimization, classification và masking/redaction** vào audit payload, metadata, IDs và logs phát sinh từ chính pipeline.
4. Đánh giá **actor identity, delegation, workload identity, authenticated subject, on-behalf-of, tenant, resource và transaction boundaries**.
5. Thiết kế đường audit **đáng tin cậy, có kiểm tra toàn vẹn, chống sửa/xóa trái phép, phát hiện gaps**, không phóng đại khả năng của hash chain hay write-once storage.
6. Giải thích at-least-once delivery, transactional outbox, idempotency, event ordering, clock skew, replay và failure modes.
7. Quản lý **retention, legal hold, xóa dữ liệu, quyền xem evidence và phân tách nhiệm vụ**.
8. Xây audit events cho data classification, masking, export, public sharing, retention/deletion và privileged operations.
9. Viết ví dụ **JSON/YAML, SQL/PostgreSQL, Java/Spring Boot và Mermaid** có ghi rõ giới hạn kỹ thuật.
10. Lập ma trận kiểm thử, đánh giá false-success/false-negative, response khi thiếu hoặc bị sửa audit và checklist vận hành.

## 2. Audit trail là gì và khác log thông thường ra sao?

### 2.1. Các loại tín hiệu cần phân biệt

| Tín hiệu | Mục đích chính | Ví dụ | Không nên tự suy ra |
| --- | --- | --- | --- |
| **Audit event/trail** | Giải trình hành động, quyền, thay đổi và kết quả | `DATA_EXPORT_APPROVED` bởi workload S | Một record chắc chắn bao phủ toàn bộ hệ thống |
| **Application log** | Chẩn đoán lỗi và hành vi chương trình | `connection pool exhausted` | Có đủ bằng chứng chính sách và actor |
| **Security event** | Nhận diện/điều tra nguy cơ bảo mật | `ACCESS_DENIED`, `POLICY_TAMPER_ATTEMPT` | Mỗi alert là sự cố đã xác nhận |
| **HTTP/access log** | Request/response metadata | Method, path template, status | 200 đồng nghĩa người nhận đã đọc nội dung |
| **Metrics** | Định lượng xu hướng/SLO | Count denied export requests | Giữ đủ ai/đối tượng của từng case |
| **Trace/span** | Xâu chuỗi các bước xử lý phân tán | Span API → policy → storage | Span sampling cho đủ mọi audit-critical event |
| **Business ledger** | Ghi sự kiện có nghĩa nghiệp vụ/tài chính | Hồ sơ chứng chỉ được phát hành | Tự thay toàn bộ audit của quyền truy cập |

Một audit event có thể được gửi tới SIEM và cũng dùng tạo metrics, nhưng không nên thay thế audit bằng một distributed trace được sampling 1% hoặc bằng exception log vô cấu trúc.

### 2.2. Audit trail là một chuỗi bằng chứng, không chỉ “danh sách text”

Audit trail hữu ích khi có các mối liên hệ:

```text
AUTHENTICATION_SUCCEEDED
  -> ACCESS_POLICY_EVALUATED
  -> CLASSIFICATION_CHANGE_REQUESTED
  -> CLASSIFICATION_CHANGE_APPROVED
  -> DATA_EXPORT_REQUESTED
  -> DATA_EXPORT_ALLOWED
  -> FILE_EXPORT_CREATED
  -> SHARE_LINK_ISSUED
  -> DELIVERY_OR_ACCESS_OBSERVED
```

Không phải bước nào cũng có trong mọi workflow. Cần phân biệt rõ bước **yêu cầu**, **quyết định**, **thực thi** và **quan sát kết quả**. Nếu chỉ có `DATA_EXPORT_REQUESTED`, không được kết luận file đã được tạo/giao. Nếu chỉ có `HTTP_200`, không biết nội dung thực được trả cho ai hay quyền được kiểm tra ở đâu.

### 2.3. Phạm vi câu hỏi audit cần trả lời

Một hệ thống trưởng thành có thể cần trả lời:

- Ai thay nhãn `CONFIDENTIAL` thành `PUBLIC_APPROVED`?
- Quyền thay nhãn được cấp bởi policy nào?
- Ai approve ngoại lệ export học viên?
- Một service account đã đọc những nhóm tài sản nào?
- Có ai truy cập hồ sơ ngoài tenant/người học được phân công?
- Retention rule nào dẫn tới xóa dữ liệu?
- Một deletion handler có hoàn thành, và verifier kiểm tra những đâu?
- Có quyền public ACL mới xuất hiện ở object storage không?
- Một audit viewer có mở hồ sơ điều tra trái vai trò không?
- Có gaps, late events hoặc thay đổi trong policy/schema của audit không?

### 2.4. “Đủ dùng” không phải “ghi nguyên payload”

Ví dụ hành động export bảng điểm cần:

```json
{
  "eventType": "DATA_EXPORT_DECISION",
  "actorRef": "WORKLOAD-REPORTER-TEST",
  "tenantRef": "TENANT-TEST-07",
  "assetRef": "COURSE-GRADES-C07-Q4",
  "dataCategory": "ASSESSMENT_RESULT",
  "classification": "CONFIDENTIAL",
  "purposeRef": "APPROVED_AGGREGATE_REPORTING",
  "decision": "DENY",
  "reasonCode": "RAW_PERSONAL_DATA_OUTSIDE_PURPOSE",
  "policyRef": "EXPORT-POLICY-v3"
}
```

Không cần ghi email, toàn bộ điểm, access token, file bytes hoặc SQL bind values. Các references vẫn có thể liên kết cá nhân, nên metadata cũng cần phân quyền và retention.

## 3. Nguyên tắc nền tảng: trách nhiệm giải trình đi cùng tối thiểu hóa

### 3.1. Các nguyên tắc

1. **Purpose-bound:** Ghi để đáp ứng nhu cầu security, compliance, incident, accountability cụ thể.
2. **Event-driven:** Ghi các hành động/decision có ý nghĩa, không “dump mọi request”.
3. **Trusted context:** Actor, tenant, resource classification, authority lấy từ nguồn tin cậy.
4. **Minimum necessary:** Chỉ trường và độ hạt cần để điều tra.
5. **Tamper-evident:** Có thể phát hiện sự sửa đổi/bỏ sót trong phạm vi được bảo vệ.
6. **Durable and observable:** Có tín hiệu khi mất sự kiện, queue backlog hoặc sink unavailable.
7. **Least privilege:** Producer không tự xóa lịch sử; người xem chỉ thấy case có thẩm quyền.
8. **Lifecycle-aware:** Retention, holds, disposition/deletion và backup áp cho audit.
9. **Versioned:** Event schema và policy quyết định có version, lịch sử có thể diễn giải.
10. **Evidence-honest:** Chỉ nói điều bản ghi thực hỗ trợ, nêu rõ gaps/limitations.

### 3.2. Audit có thể là dữ liệu cá nhân

Ngay cả khi không lưu email, một trail chứa `subjectRef`, IP, account, thời gian, course ID và hành vi truy cập vẫn có thể xác định người. “Opaque ID” không tự làm dữ liệu vô danh. Cần:

- Phân loại audit dataset.
- Xác định mục đích xử lý.
- Hạn người xem và loại truy vấn.
- Retention và deletion/hold có giải trình.
- Bảo vệ export/screenshot/incident ticket.
- Không cho analytics thứ cấp dùng audit ngoài purpose được duyệt.

### 3.3. Không nhầm “phải audit” với “được phép giữ vô hạn”

Một số audit events có thể cần lưu để đáp ứng pháp luật, điều tra hoặc an ninh. Nhưng thời hạn/độ chi tiết phải dựa trên nghĩa vụ và rủi ro áp dụng, không viện “security” để thu thập và lưu toàn bộ PII mãi mãi. Nên tách **minimal event metadata** khỏi **raw evidence** chỉ được giữ khi có case và authority.

### 3.4. Ghi audit trước khi dữ liệu rời trust boundary

Với thao tác nhạy cảm:

```mermaid
flowchart TD
    REQ["Authorized request"]
    AUTH["Authenticated actor + trusted context"]
    POL["Policy decision for asset/purpose"]
    A1["Durable decision audit"]
    ACT["Apply privileged action"]
    A2["Durable outcome audit"]
    VERIFY["Verify applied state"]
    A3["Verification/evidence event"]
    REQ --> AUTH --> POL --> A1 --> ACT --> A2 --> VERIFY --> A3
```

Đây là sơ đồ khái niệm. Nếu event được ghi trước action, audit `ATTEMPTED/APPROVED` chưa chứng minh action thành công. Nếu chỉ ghi sau action, khi audit sink lỗi có thể không còn bằng chứng; phải chọn **reliability strategy theo mức rủi ro** (transactional outbox, synchronous guard, durable queue, fail closed/fail restricted).

### 3.5. Đánh giá trade-off

- Audit quá ít: thiếu truy vết, không biết actor/data access.
- Audit quá nhiều: leakage, cost, cardinality, retention complexity.
- Audit đồng bộ mọi thao tác: có thể làm giảm availability.
- Audit bất đồng bộ không có durability: có thể mất sự kiện.
- Hash mọi event nhưng không bảo vệ keys/checkpoints: dễ tạo cảm giác toàn vẹn giả.

Thiết kế cần cân bằng khả năng giải trình, privacy, độ bền, hiệu năng và mức độ rủi ro nghiệp vụ.

## 4. Audit event model: ai – làm gì – với cái gì – lúc nào – vì sao – kết quả

### 4.1. Trường cốt lõi

| Field | Ý nghĩa | Nguồn đáng tin |
| --- | --- | --- |
| `eventId` | ID duy nhất để dedup/truy xuất | Audit producer/server |
| `eventType` | Loại hành động có version | Registry event taxonomy |
| `schemaVersion` | Định dạng giải mã lịch sử | Schema registry |
| `occurredAt` | Thời gian phát sinh theo clock của nguồn | Clock được quản trị |
| `observedAt` | Thời gian collector/sink nhận | Collector/sink |
| `actorRef` | Người/workload thực hiện | Verified auth context |
| `actorType` | Human/service/automation/delegated | Identity provider/workload identity |
| `onBehalfOfRef` | Principal được đại diện nếu có | Trusted delegation context |
| `tenantRef` | Ranh giới tenant | Authorized server context |
| `resourceRef` | Đối tượng tác động | Trusted data catalog/DB |
| `resourceType` | File, record, report, policy, classification… | Resource schema |
| `dataCategory` | PII/grades/secret… | Trusted classification/catalog |
| `classification` | Mức nhạy cảm ở thời điểm action | Versioned label source |
| `action` | READ/EXPORT/SHARE/DELETE/CHANGE_LABEL… | Server action registry |
| `purposeRef` | Mục đích được phê duyệt | Trusted policy/workflow |
| `decision` | ALLOW/DENY/REVIEW/HOLD | Authorization/policy engine |
| `outcome` | SUCCEEDED/FAILED/PARTIAL/UNKNOWN | Executor/verifier |
| `policyRef` | Rule/policy version đã quyết định | Policy engine |
| `reasonCode` | Lý do, không cần raw data | Normalized code |
| `requestRef` | Correlate API request | Server-generated context |
| `traceRef` | Liên kết distributed trace khi an toàn | Tracing context đã kiểm chứng |
| `evidenceRef` | Liên kết evidence riêng nếu cần | Protected evidence store |

Không phải event nào cũng cần mọi field. Một `LOGIN_FAILED` có thể không có resourceRef; một `CLASSIFICATION_CHANGED` cần old/new labels và approved version. Event phải có **schema theo use case** thay vì một DTO với 100 fields có thể bị ghi thừa.

### 4.2. Mẫu JSON tổng quát

```json
{
  "eventId": "AUD-TEST-000017",
  "schemaVersion": "1.0",
  "eventType": "DATA_ACCESS_DECISION",
  "occurredAt": "2026-11-30T08:15:00Z",
  "observedAt": "2026-11-30T08:15:01Z",
  "actor": {
    "actorRef": "USER-OPAQUE-017",
    "actorType": "HUMAN",
    "authenticationStrength": "VERIFIED_SESSION"
  },
  "scope": {
    "tenantRef": "TENANT-TEST-07",
    "resourceRef": "ASSESSMENT-OPAQUE-021",
    "resourceType": "ASSESSMENT_RESULT",
    "dataCategory": "ACADEMIC_RECORD",
    "classification": "CONFIDENTIAL"
  },
  "action": "READ",
  "purposeRef": "AUTHORIZED_GRADING",
  "policyRef": "LEARNER-DATA-ACCESS-v4",
  "decision": "DENY",
  "outcome": "NOT_EXECUTED",
  "reasonCode": "RESOURCE_OUTSIDE_ACTOR_SCOPE",
  "requestRef": "REQ-TEST-021"
}
```

Đây là **schema minh họa**, không có thật trong cloud/Spring Boot. Mọi reference là synthetic; data producer cần xác minh được danh tính/scope từ nguồn tin cậy thay vì chấp nhận JSON do client gửi.

### 4.3. Ý nghĩa bốn thời điểm cần phân biệt

| Tên thời gian | Câu hỏi |
| --- | --- |
| `requestedAt` | Actor yêu cầu lúc nào? |
| `decisionAt` | Policy cho phép/từ chối lúc nào? |
| `executedAt` | Action được thực thi hoặc commit lúc nào? |
| `observedAt` | Audit sink thấy event lúc nào? |

Không dùng `observedAt` làm bằng chứng chắc chắn thứ tự xử lý nếu collector có queue, retry và clock lệch. Tách event time, ingestion time và logical ordering/sequence.

### 4.4. Decision không phải outcome

Ví dụ:

```text
decision = ALLOW
outcome = FAILED
reasonCode = STORAGE_UNAVAILABLE
```

Hoặc:

```text
decision = DENY
outcome = NOT_EXECUTED
reasonCode = CLASSIFICATION_RESTRICTED
```

Không ghi `ACCESS_GRANTED` chỉ vì policy trả ALLOW nếu thao tác chưa thực hiện; và không kết luận có rò thông tin từ một yêu cầu bị chặn.

### 4.5. Actor không phải luôn là end user

Một hệ thống batch có thể dùng `SERVICE_ACCOUNT_REPORTER` thay người dùng; một nhân viên admin có thể hỗ trợ người học; một delegated OAuth workflow có `initiating actor`, `workload identity` và `on-behalf-of subject` khác nhau. Nếu chỉ ghi `system` hoặc `admin`, nhiều cuộc điều tra sẽ không có giá trị.

Audit nên ghi:

- Principal đã được xác thực thực tế.
- Workload/service phát lệnh.
- Actor chủ động yêu cầu (nếu có).
- Bằng chứng delegation/impersonation đã xác minh.
- Thông tin auth assurance/role theo mức tối thiểu.

Không tự tin `X-User-Id` header từ Internet là danh tính người thao tác.

### 4.6. Resource identity và version

Một tài liệu có nhiều phiên bản. Nếu policy thay từ private sang public ở bản v3, audit `resourceRef` không đủ nếu không biết:

- `resourceVersion` hoặc content digest (khi phù hợp).
- Tenant/project.
- Label và policy version tại thời điểm.
- Action target cụ thể (file, folder, group, object version).

Không lưu filename chứa tên học viên nếu assetRef opaque đủ để tra cứu trong vùng có quyền.

## 5. Event taxonomy theo mục đích bảo vệ dữ liệu

### 5.1. Một taxonomy minh họa

| Nhóm | Event type | Điểm phải ghi |
| --- | --- | --- |
| Identity | `AUTHENTICATION_SUCCEEDED/FAILED` | Actor, mechanism, outcome; tránh credential |
| Authorization | `DATA_ACCESS_ALLOWED/DENIED` | Resource/action/policy/context |
| Classification | `CLASSIFICATION_ASSIGNED/CHANGED` | Old/new label, approver, asset version |
| Minimization | `DATA_EXPORT_POLICY_EVALUATED` | Purpose, category, allowed field set ref |
| Masking | `MASKING_POLICY_APPLIED/BYPASSED` | View/policy, actor authority; không raw value |
| External sharing | `SHARE_REQUESTED/APPROVED/REVOKED` | Actual audience scope, channel, expiry |
| Public publishing | `PUBLICATION_REQUESTED/ENABLED` | Asset/version, classification, approval |
| Retention | `RETENTION_POLICY_CHANGED` | Affected category, old/new policy version |
| Deletion | `DELETION_REQUESTED/AUTHORIZED/EXECUTED/VERIFIED` | Case/target/verification scope |
| Backup/restore | `RESTORE_STARTED/VERIFIED` | Snapshot/epoch, policy reconciliation |
| Incident/evidence | `EVIDENCE_CREATED/VIEWED/EXPORTED` | Case scope, actor, purpose |
| Privileged actions | `ROLE_GRANTED/REVOKED`, `AUDIT_SETTING_CHANGED` | Delegation, policy, outcome |
| Audit integrity | `AUDIT_GAP_DETECTED`, `SIGNATURE_INVALID` | Segment/checkpoint ref, incident |

Tránh ghi tất cả HTTP GET nếu không cần; chọn các điểm truy cập **tài nguyên nhạy cảm, privileged actions, policy/permission changes, exports, downloads, deletion và audit access** theo risk.

### 5.2. Risk-tiered coverage

| Risk tier | Ví dụ | Tính chất đề xuất |
| --- | --- | --- |
| High | RESTRICTED export, override DLP, admin access, delete, modify audit | Durable audit bắt buộc, failure policy chặt, review định kỳ |
| Medium | CONFIDENTIAL reads, named partner shares | Event đủ định danh actor/action/scope, retention phù hợp |
| Lower | Public catalog view count, routine health check | Có thể dùng metrics/access logs tổng hợp, hạn per-user capture |

Không có mức sampling chung bảo đảm mọi tổ chức. Các sự kiện audit-critical không được bỏ ngẫu nhiên vì cấu hình telemetry sampling dành cho trace.

### 5.3. Audit truy cập dữ liệu có thể phát sinh khối lượng lớn

Nếu API đọc từng dòng trong 10.000 records, ghi 10.000 event kèm user ID có thể vượt mục đích. Có thể cân nhắc:

- Ghi một event `BULK_READ` với data category, scope, authorized query/report ref, range/count và policy.
- Ghi riêng per-record access với dữ liệu rất nhạy cảm nếu threat model yêu cầu và nền tảng đáp ứng.
- Không ghi raw row content.
- Có cách trace tới chính xác tài sản cần điều tra theo quyền mà không lưu mọi giá trị.

Thiết kế cấp độ hạt theo purpose và nguy cơ; **không để “batch audit” che mất quyền truy cập trái phạm vi**.

### 5.4. Audit denial cũng quan trọng

Một loạt `DENY` có thể cho thấy probing, BOLA/IDOR, credential misuse hoặc policy defect. Nhưng số lượng deny tăng cũng có thể do UI bug. Tách:

`DENY_EXPECTED`, `DENY_INVALID_SCOPE`, `DENY_CLASSIFICATION`, `DENY_RATE_LIMIT`, `DENY_ERROR_UNKNOWN`

và alert theo bối cảnh, không coi mỗi deny là confirmed attack.

### 5.5. Audit thay đổi nhãn và quyền phải có old/new state

```json
{
  "eventType": "CLASSIFICATION_CHANGE_APPLIED",
  "assetRef": "COURSE-GRADES-OPAQUE",
  "oldClassification": "CONFIDENTIAL",
  "newClassification": "INTERNAL",
  "decisionRef": "LABEL-REVIEW-TEST-009",
  "actorRef": "PUBLISHER-TEST",
  "approverRef": "DATA-OWNER-TEST",
  "assetVersionRef": "v3",
  "outcome": "SUCCEEDED"
}
```

Sự kiện này chỉ phản ánh thay đổi nhãn; không tự chứng minh đổi từ CONFIDENTIAL sang INTERNAL là hợp lệ nếu approver, purpose hoặc policy không có thật.

## 6. Trusted context: danh tính, tenant, purpose và actor delegation

### 6.1. Data trust boundaries

```mermaid
flowchart LR
    USER["Browser / API client"]
    EDGE["Authenticated API gateway"]
    APP["Spring Boot service"]
    IDP["Identity and workload authority"]
    CAT["Trusted classification/data catalog"]
    POL["Authorization/purpose policy"]
    AUD["Audit event producer"]
    SINK[("Protected audit sink")]
    USER -->|"Untrusted request fields"| EDGE --> APP
    IDP --> APP
    CAT --> POL
    APP --> POL
    POL --> AUD --> SINK
```

Không phải mọi gateway đều tạo trusted headers; phải có cơ chế bảo vệ trust boundary (mTLS/network identity, header stripping, signed assertions hoặc phương án phù hợp). Không nhận `X-Actor`/`X-Tenant` từ client rồi đưa thẳng vào audit như verified identity.

### 6.2. ActorRef và subjectRef là hai thứ khác nhau

Ví dụ giảng viên X xem bài của học viên Y:

- `actorRef = INSTRUCTOR-X`.
- `subjectRef = LEARNER-Y` hoặc resourceRef đại diện hồ sơ của Y.
- `action = READ_ASSESSMENT`.
- `purpose = GRADING_C07`.

Nếu ghi Y là actor, cuộc điều tra sẽ kết luận sai rằng học viên đã truy cập dữ liệu của mình. Khi user tự xóa dữ liệu, actor và subject có thể trùng, nhưng đó là tình huống cụ thể chứ không là mặc định.

### 6.3. Delegated action

Nhân viên hỗ trợ “thay mặt học viên” cần:

- Danh tính support agent đã xác minh.
- Học viên bị tác động.
- Case/authorization ref.
- Quyền delegated và thời hạn.
- Lý do/purpose.
- Kết quả thực thi.

Không ghi duy nhất `actor=user` khiến không thấy hành động của support agent.

### 6.4. Service account và workload identity

`actorType=SERVICE` không đủ để biết job nào. Cần workload ref, deployment/service identity được tin cậy và initiating job/campaign/purpose ref nếu có; tránh credential hoặc private token. Với một cron job tạo report, audit phải phân biệt **job requested**, **policy evaluated**, **report generated** và **recipients sent**.

### 6.5. Tenant/purpose trong audit không được lấy từ body tự khai

Client gửi `tenantId=A` nhưng authenticated session có tenant B. Nếu service vẫn query tenant A và audit tenant B, evidence bị lệch. Cần authorize actual resource scope, và audit sử dụng **normalized verified tenant/resource từ server**.

### 6.6. Authentication context cũng có giới hạn

Một JWT valid chưa chắc user được phép truy cập mọi record trong tenant. Audit nên có policy decision áp trên **actor + action + resource + context**, không ghi `AUTHENTICATED` như `AUTHORIZED`. Với admin override, ghi authority/case, time-bounded scope và review.

## 7. Không đưa PII, secrets và raw payload vào audit

### 7.1. Trường thường không được ghi nguyên

| Giá trị | Vì sao nhạy cảm | Thay thế |
| --- | --- | --- |
| Password, OTP, recovery code | Chiếm quyền tài khoản | Không ghi; event type/reason code |
| Session cookie, bearer/access/refresh token | Có thể tái sử dụng quyền | Token ref không thể dùng đăng nhập, nếu thật cần |
| API key, client secret, private key | Truy cập hệ thống | Credential type/rotation ref |
| Email/phone/full name | Direct PII | Opaque subjectRef có kiểm soát |
| Số định danh/ảnh giấy tờ | Sensitive identification data | Category + assetRef |
| Điểm học viên, ghi chú | Sensitive/business data | Resource category, action, outcome |
| Raw SQL bind values | Có thể chứa PII và secret | Query template ref/operation code |
| Full HTTP URL query | Signed URLs và identifiers có thể lộ | Route template, loại bỏ query secret |
| Headers/body request | Token, PII, internal data | Allowlisted safe metadata |
| Stack trace có payload | Error message có thể in dữ liệu | Error code + protected diagnostic ref |
| IP/device fingerprint | Có thể nhận diện hoặc link | Chỉ giữ khi purpose cần, có retention/masking |
| Search query text | User có thể nhập PII | Query category/ref hoặc phân tích cục bộ |

### 7.2. Allowlist tốt hơn redaction sau khi đã ghi

Sai:

```java
// Anti-pattern: DTO có thể chứa OTP, điểm, email, token.
log.info("Audit {}", requestDto);
```

Tốt hơn là xây event schema chỉ nhận những field an toàn, không serialize toàn entity/HTTP request. Redaction ở pipeline là **defense-in-depth**, không thay loại bỏ dữ liệu ngay tại producer.

### 7.3. Redaction/masking không bảo đảm dữ liệu đã vô danh

`l***@example.test`, masked phone hoặc HMAC(userId) vẫn có thể linkable với actor/tenant/time. Audit trail còn metadata nhạy cảm; phải phân loại đúng và hạn quyền. Không gắn `PUBLIC` cho audit chỉ vì đã ẩn email.

### 7.4. Chi tiết vụ việc lưu ở kho evidence riêng

Khi điều tra cần raw file/screenshot, không đưa payload vào audit trail có phạm vi rộng. Có thể tạo:

```text
audit event:
  caseRef = SEC-TEST-017
  evidenceRef = RESTRICTED-EVID-017
  action = EVIDENCE_CAPTURED
  outcome = COMPLETED

protected evidence store:
  access = case-authorized reviewers only
  retention = approved case/preservation policy
  raw payload = only if necessary and authorized
```

Quyền đọc evidence và thao tác export evidence cũng nên phát sinh audit event riêng, tránh recursion vô hạn bằng thiết kế hệ thống.

### 7.5. Không dùng audit như kho dữ liệu analytics phụ

Một team muốn phân tích hành vi học tập có thể bị cám dỗ dùng toàn bộ access events. Nếu purpose được duyệt chỉ là security/accountability, tái sử dụng audit cho marketing/cohort profiling cần review purpose, minimization và governance riêng. Không xem “đã có sẵn” là căn cứ xử lý hợp lệ.

### 7.6. Bảo vệ nội dung đã được xuất sang SIEM

SIEM có thể có quyền đọc rộng hơn DB. Khi chuyển:

- Loại raw PII/secret từ nguồn.
- Dùng secure transport và authentication cho collector.
- Kiểm soát tenant boundaries, indexes và dashboards.
- Retention/copies theo data class.
- Hạn export từ SIEM sang CSV/email.
- Giám sát truy cập privileged search và evidence.

Không sửa lỗi ghi token vào audit bằng cách chỉ ẩn cột trên dashboard; raw event vẫn còn ở storage/search.

## 8. Tính toàn vẹn và tamper evidence

### 8.1. Integrity và non-repudiation không giống nhau

Các thuật ngữ cần phân biệt:

| Thuộc tính | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Integrity** | Phát hiện dữ liệu bị đổi trái phép | Event hash/signature không còn khớp |
| **Tamper evidence** | Có dấu hiệu khi sửa/xóa/chèn không hợp lệ | Chain/checkpoint bị đứt |
| **Durability** | Bản ghi không mất trong failure model đã thiết kế | Persisted queue/sink replication |
| **Completeness** | Những sự kiện yêu cầu đã được capture | Sequence/gap monitoring + reconciliation |
| **Authenticity** | Producer/nguồn được tin cậy | Signed authenticated pipeline |
| **Confidentiality** | Chỉ người có quyền đọc event | Encryption + access controls |
| **Availability** | Truy vấn được khi cần điều tra | SLO, backups và recovery |
| **Non-repudiation** | Khó phủ nhận một hành động trong mô hình tin cậy cụ thể | Danh tính và chữ ký/evidence đáng tin |

Không tự tuyên bố “có SHA-256 nên non-repudiation được bảo đảm”. Một hash không có khóa/nguồn đáng tin không chứng minh ai đã tạo event, và không cho biết event bị bỏ trước khi ghi.

### 8.2. Audit append-only có ý nghĩa gì?

**Append-only** trong application/API thường có nghĩa producer chỉ được thêm record, không update/delete. Nhưng nếu admin DB hoặc storage owner vẫn có thể sửa tất cả, cần kiểm soát thêm:

- Tách quyền producer, reader, administrator và compliance reviewer.
- Chặn SQL `UPDATE/DELETE` với vai trò producer.
- Database/storage permissions và immutable/retention mechanisms nếu có.
- Integrity chain/checkpoints hoặc independent replicas.
- Alert khi retention/configuration thay đổi.
- Bảo vệ credentials và backup.

Một bảng chỉ cấm sửa ở ứng dụng không chống privileged DB operator hoặc compromised service owner.

### 8.3. Hash chain minh họa

Với chuỗi event được canonicalize:

\[
h_i = H(h_{i-1} \parallel \operatorname{Canonical}(e_i) \parallel s_i),
\]

trong đó \(H\) là cryptographic hash, \(e_i\) là event, \(s_i\) là sequence hoặc metadata có định nghĩa, và \(\parallel\) là phép nối bytes theo encoding được đặc tả. Nếu một record trong chuỗi được đổi nhưng checkpoint tin cậy vẫn còn, verifier có thể phát hiện hash mismatch.

**Giới hạn trọng yếu:**

- Ai có quyền sửa tất cả event và tính lại toàn chuỗi vẫn có thể làm chain mới nếu không có trusted checkpoint độc lập.
- Không phát hiện những events **chưa bao giờ được tạo** ở producer nếu thiếu coverage/gap controls.
- Không chứng minh thời gian thực nếu clock/event source bị giả.
- Không chứng minh actor identity nếu event fields do client tự khai.
- Không thay encryption, access control, retention và protected key management.

### 8.4. Ví dụ chuỗi và checkpoint

```text
e1 -> h1
e2 -> h2 = H(h1 || canonical(e2) || seq2)
e3 -> h3 = H(h2 || canonical(e3) || seq3)

signed_checkpoint:
  streamRef = audit-stream-A
  lastSequence = 3
  lastDigest = h3
  protectedSignerRef = audit-integrity-key-v2
  checkpointTime = trusted_observed_time
```

Để chống thay toàn lịch sử, checkpoint cuối cần được lưu/công bố tới trust boundary khác dưới quyền bảo vệ riêng (hoặc cơ chế anchoring tương đương). Không nên lưu signing key trong cùng DB/app config mà attacker có thể sửa cùng audit.

### 8.5. Canonicalization là điều kiện, không phải chi tiết trang trí

Hai JSON objects có cùng nội dung logic nhưng thứ tự keys, timezone hoặc biểu diễn số khác nhau có thể tạo bytes khác. Nếu dùng hash/signature:

- Định nghĩa canonical serialization và encoding.
- Định nghĩa thứ tự trường và các giá trị null.
- Loại trường mang tính ingest-time thay đổi nếu không thuộc signed payload.
- Ràng buộc eventId, streamRef, schemaVersion và sequence.
- Định nghĩa xử lý duplicate/retry, late events.

Không ký một JSON string bất kỳ rồi mong mọi parser có cùng digest.

### 8.6. Chữ ký/HMAC và quản lý khóa

- HMAC chứng minh event/checkpoint được tạo bởi principal có shared secret trong threat model, nhưng mọi bên giữ secret đều có thể tạo MAC.
- Digital signature với private signing key được bảo vệ có thể phân tách verifier khỏi signer.
- Rotation phải duy trì khả năng verify records cũ theo key version được lưu an toàn.
- Khi key compromise, cần incident assessment, key rotation, checkpoint review và giới hạn khoảng lịch sử còn tin cậy.
- Key destruction sau retention có thể làm khó xác minh lịch sử còn phải giữ; đặt lifecycle có authority.

Không đưa signing key/HMAC secret vào log, exception, event payload hoặc artifact test.

### 8.7. Merkle tree và immutable storage

Với khối lượng lớn, hệ thống có thể dùng batch digests, Merkle trees, periodic signed roots/checkpoints hoặc storage có immutability. Đây là các thiết kế nâng cao; không có một cấu hình mặc định phù hợp mọi threat model. Mọi thuật toán cần định nghĩa phạm vi và cách kiểm chứng **thêm/sửa/xóa và missing events**.

### 8.8. Chain gap và producer outage

Giả sử sequence `1001, 1002, 1004` xuất hiện. Có thể thiếu event `1003`, cũng có thể sequence được cấp nhưng producer transaction rollback. Cần **semantics sequence rõ** và đối soát với source of truth/outbox. Không báo incident chỉ từ một gap không giải thích; cũng không bỏ qua gap không có nguồn bằng chứng.

### 8.9. Audit integrity là một kiểm tra lặp lại

Không chỉ verify lúc ingest. Có thể kiểm tra:

1. Tính hợp lệ chữ ký/chain khi nhận.
2. Batch/checkpoint định kỳ.
3. Trước khi xuất evidence cho điều tra.
4. Khi khôi phục backup.
5. Sau migration/storage policy change.

Kết quả phải ghi scope/chunk/time và limitations, không tạo event vòng lặp vô hạn cho mỗi lần tự xác minh.

## 9. Completeness: biết điều gì bị mất hoặc không ghi

### 9.1. Thiếu event là rủi ro khác bị sửa event

Một ứng dụng có thể chỉ gọi audit nếu code path thành công, bỏ tất cả exception hoặc HTTP timeout. Hash chain của những event đã nhận vẫn hợp lệ nhưng **không hề biết thao tác bị thiếu**. Cần xác định những hành động nào **bắt buộc phát sinh audit** và thử nghiệm toàn bộ branches.

### 9.2. Event coverage contract

```yaml
audit_coverage_contract:
  contract_ref: learner-data-audit-v3
  critical_actions:
    - READ_RESTRICTED_DOCUMENT
    - EXPORT_ASSESSMENT_RESULTS
    - CHANGE_DATA_CLASSIFICATION
    - GRANT_EXTERNAL_SHARE
    - DISABLE_DLP_POLICY
    - APPLY_RETENTION_EXCEPTION
    - EXECUTE_DATA_DELETION
    - EXPORT_AUDIT_EVIDENCE
  required_stages:
    - REQUEST_OR_ATTEMPT
    - POLICY_DECISION
    - EXECUTION_OUTCOME
  exceptions:
    - action: FAILED_AUTHENTICATION
      stages: [AUTHN_OUTCOME]
  missing_event_behavior: ALERT_AND_RECONCILE
  payload_capture: ALLOWLIST_ONLY
```

Đây là taxonomy giả định; có hành động deny không bước execute, một số operation nhiều stages. Coverage contract nên được quản trị theo risk, không đòi event không có nghĩa.

### 9.3. Compare expected vs observed

Một số tín hiệu đối soát:

- Successful exports trong business ledger vs audited `EXPORT_CREATED`.
- Privileged IAM changes vs `ROLE_CHANGED` audit stream.
- Object ACL change feed vs `SHARE_APPLIED` records.
- Deletion ledger outcomes vs `DELETION_VERIFIED`.
- Transactional outbox pending events vs published audit sink events.
- DLP enforcement counters vs audit decisions.

**Không đồng nhất hai nguồn sai**: nếu cả business code và audit producer có cùng bug, việc so sánh chúng không phát hiện được. Với sự kiện high risk, cân nhắc nguồn độc lập (provider control-plane logs, DB change capture đã bảo vệ), trong phạm vi privacy và năng lực.

### 9.4. Heartbeat không chứng minh mọi event đã ghi

Một collector vẫn gửi heartbeat trong khi một route cụ thể không ghi audit. Health checks phải bao gồm:

- End-to-end synthetic canary event.
- Producer/queue/consumer/sink lag.
- Schema errors và dropped-event counters.
- Per-service coverage.
- Checkpoint verification.

Heartbeat pass không là chứng nhận toàn bộ audit complete.

### 9.5. Unknown vs zero

Nếu audit pipeline mất quyền kết nối một cluster trong 30 phút, dashboard đếm “0 suspicious events” là misleading. Đúng hơn:

```text
event_count = unavailable
coverage = UNKNOWN
gap_window = 08:00-08:30Z
reason = AUDIT_SINK_TIMEOUT
next_action = RECONCILE_FROM_DURABLE_SOURCE
```

Không báo “không xảy ra hành động” khi thực tế **không quan sát được hành động**.

### 9.6. Anti-spam và rate limiting

Một attacker có thể tạo hàng triệu denied requests để bão hòa audit pipeline. Cần bounded resources, quotas/rate limiting, priority classes, backpressure, safe summarization cho lower-risk events và giữ critical events. Không tắt audit của privileged actions chỉ vì burst traffic mà không có risk-based degraded mode và escalation.

### 9.7. Metrics cần phân biệt mất và trễ

| Metric | Giải thích |
| --- | --- |
| `audit_events_created` | Số events producers dự kiến đã tạo |
| `audit_events_enqueued` | Số events vào durable channel |
| `audit_events_persisted` | Số vào authoritative sink |
| `audit_events_duplicate` | Số được dedup khi retry |
| `audit_events_rejected_schema` | Số lỗi schema |
| `audit_queue_lag_seconds` | Độ trễ backlog |
| `audit_gap_unresolved` | Các gaps chưa đối soát |
| `audit_integrity_check_failures` | Checkpoint/signature mismatch |
| `audit_producer_coverage_unknown` | Nguồn chưa có quan sát đáng tin |

Đừng dùng labels như raw user email/token ở metrics vì cardinality/cost và privacy risk.

## 10. Ordering, timestamps và correlation trong hệ phân tán

### 10.1. Thời gian tường vs thứ tự nhân quả

Nhiều services có clock lệch; event `B` nhận ở sink trước event `A` dù action A xảy ra trước. Phân biệt:

- Event occurred time.
- Collector receive time.
- Store commit time.
- Transaction/order sequence.
- Causal parent/correlation ref.

Không sắp xếp toàn trail bằng timestamp rồi khẳng định thứ tự nhân quả tuyệt đối.

### 10.2. Time synchronization

Sử dụng time synchronization được quản trị (ví dụ NTP hoặc cơ chế phù hợp), giám sát drift, timezone và clock health. Timestamp nên có offset/UTC rõ như ISO 8601, tránh local times không timezone. Nhưng clock sync tốt vẫn không thay transaction/correlation semantics.

### 10.3. Correlation request → policy → action → verification

```mermaid
sequenceDiagram
    participant U as Authenticated actor
    participant API as Spring Boot API
    participant POL as Policy service
    participant S as Storage
    participant AUD as Protected audit
    U->>API: Export request (requestRef R)
    API->>POL: Evaluate scope/purpose
    POL-->>API: DENY or ALLOW (decisionRef D)
    API->>AUD: Record decision R, D
    alt ALLOW
        API->>S: Create scoped artifact (operationRef O)
        S-->>API: Result and asset version
        API->>AUD: Execution outcome R, D, O
    else DENY
        API-->>U: Denied
    end
```

Trong hệ thống thật, một durable outbox có thể lưu event cùng transaction nghiệp vụ, sau đó chuyển sink bất đồng bộ. Sơ đồ không bảo đảm audit persistence atomic với storage operation nếu không có cơ chế transaction/saga thích hợp.

### 10.4. Trace IDs là correlation, không là quyền

OpenTelemetry trace/span context hữu ích cho debugging, nhưng:

- Trace có thể sampling.
- Baggage propagation có thể lan tới downstream vendors.
- Trace ID không xác minh danh tính hoặc quyền.
- Trace context từ client có thể bị điều chỉnh hoặc không tin cậy.

Ghi `traceRef` để liên hệ, không chép PII vào baggage, span attributes hoặc links và không dùng trace như audit source of truth.

### 10.5. MDC và request context leakage

Trong Java server sử dụng thread pools/reactive processing, diagnostic context (MDC) có thể bị giữ lại nếu không cleanup, dẫn đến log event của user A mang tenant/user B. Cần đảm bảo context propagation và clear trong `finally` hoặc scoped mechanism tương ứng với runtime; với Reactor không giả định ThreadLocal tự đi xuyên asynchronous boundaries.

### 10.6. Correlation IDs cần bảo vệ

Opaque requestRef/eventId có thể dùng để liên kết tới hồ sơ khi tra cứu bằng hệ thống khác; vẫn là metadata nhạy cảm trong một số ngữ cảnh. Không lộ internal case IDs nếu có thể giúp enumerate resources; authorization khi mở detail là bắt buộc.

### 10.7. Duplicate và late events

At-least-once delivery có thể tạo duplicate; late event có thể xuất hiện sau event mới. Dùng eventId, streamRef, source sequence/operationRef và dedup phù hợp, **không dựa vào thứ tự nhận mạng** để xóa/đè lịch sử.

## 11. Durable delivery: từ producer tới audit sink

### 11.1. Failure modes thường gặp

```mermaid
flowchart LR
    APP["Application operation"]
    OUT["Transactional outbox / durable buffer"]
    Q["Message broker"]
    COL["Validated audit collector"]
    STORE[("Protected audit store")]
    APP --> OUT --> Q --> COL --> STORE
```

Các điểm lỗi:

- DB commit thành công, process crash trước log event.
- Audit event vào in-memory queue rồi mất khi restart.
- Broker ack bị mất, producer retry và tạo duplicate.
- Collector không parse schema và drop event.
- Sink throttled, queue backlog hoặc vượt retention.
- Key/signature validation lỗi, event bị quarantine.
- Network partition/clock skew.
- Service tự catch audit exception rồi vẫn trả success.

Không chỉ “log.error” cho một audit failure; cần **health, retry, alert, reconciliation và policy khi sink unavailable**.

### 11.2. Transactional outbox

Với những hành động gắn một DB transaction, có thể ghi **business change và audit/outbox record** trong cùng transaction. Sau commit, background publisher gửi event tới sink:

```text
BEGIN TRANSACTION
  1. Check authorization for subject/asset
  2. Apply permitted DB mutation
  3. Insert immutable audit/outbox event describing mutation
COMMIT
  4. Publisher reads committed outbox rows
  5. Deliver with retries and idempotency
  6. Collector persists, acknowledges, reconciles lag
```

Điều này giảm nguy cơ **DB mutation committed nhưng audit intent bị mất trước publish**, nhưng không tạo giao dịch atomic với cloud object storage, Kafka hoặc external vendor. Với multi-system actions cần choreography/saga, per-stage outcomes và reconciliation.

### 11.3. Outbox không tự bảo đảm “exactly once”

Một publish có thể thành công rồi ack mất, producer gửi lại. Consumer nên deduplicate eventId và xử lý at-least-once. Không hứa “exactly once toàn hệ thống” chỉ vì broker có transactional options; cần xét end-to-end side effects.

### 11.4. Failure policy theo rủi ro

| Sự kiện | Nếu durable audit unavailable | Lựa chọn cần đánh giá |
| --- | --- | --- |
| Public catalog read | Có thể tiếp tục, ghi coverage gap | Risk-based degrade |
| CONFIDENTIAL export | Có thể queue hoặc từ chối xuất | Không cho data leave unlogged nếu policy cấm |
| Privileged role grant | Cần bảo đảm evidence hoặc deny/defer | High integrity requirement |
| DLP override | Không bypass khi audit/approval không thể bảo đảm | Mandatory deny/fail closed |
| Routine app debug | Drop/aggregate khi quá tải nếu phù hợp | Không áp cho audit-critical events |
| Incident evidence export | Có thể yêu cầu durable audit trước hành động | SoD và forensic accountability |

Fail closed không phải luôn miễn phí: có thể làm hệ thống ngưng hoạt động. Phải có business continuity design, fail-safe behavior được duyệt và tình trạng audit-degraded rõ ràng.

### 11.5. Buffering và backpressure

Durable queues không vô hạn. Cần:

- Capacity budget theo event types.
- Retention/backlog monitoring.
- Quotas/protection against audit flooding.
- Priority cho critical events.
- Producer behavior khi queue full.
- Dead-letter/quarantine policy cho malformed events.
- Re-drive/reconciliation bảo đảm không bỏ raw PII vào DLQ.

Không dùng event chứa nguyên request body trong DLQ rồi quên retention.

### 11.6. Schema validation failure

Nếu event không đúng schema, không được drop im lặng. Có thể đưa vào protected quarantine với **minimal safe metadata và non-sensitive error code**, không cần lưu raw payload vô hạn. Phải phân biệt lỗi parser và sự kiện business thật sự không xảy ra.

### 11.7. Delivery acknowledgments vs persisted truth

Broker ack có thể chỉ xác nhận message đã nhận tại broker, không phải đã được ghi vào authoritative audit store. Một collector ack cũng có thể trước khi secondary indexes hoàn tất. Chọn “persisted” theo semantics thực tế và ghi status rõ.

## 12. Audit store: kiến trúc lưu trữ và quyền

### 12.1. Tách producer, sink và viewer

Một mô hình:

```mermaid
flowchart TD
    APP["Service producer (append only)"]
    COL["Audit collector/validator"]
    HOT[("Protected recent audit store")]
    ARCH[("Restricted retention archive")]
    IR["Authorized incident reviewer"]
    AUD["Independent auditor"]
    AN["Analytics (approved aggregates only)"]
    APP --> COL --> HOT --> ARCH
    IR --> HOT
    AUD --> ARCH
    HOT -->|"Policy-approved aggregate"| AN
```

Không để producer có quyền `DELETE/TRUNCATE` lịch sử; không cho mọi admin đọc raw audit của mọi tenant chỉ vì họ có quyền debug một ứng dụng.

### 12.2. Data at rest/in transit

- TLS/mTLS hoặc authenticated transport từ producer/collector đến sink.
- Encryption at rest theo provider và key management phù hợp.
- Access control riêng với business DB.
- Account/tenant isolation hoặc authorized query enforcement.
- Network boundaries, service identities và secret rotation.
- Protected backups và restore rehearsals cho audit.
- Audit khi thay cấu hình/key/retention.

Encryption giảm rủi ro disclosure, **không tự bảo đảm integrity hoặc completeness**.

### 12.3. Append-only ở PostgreSQL là một phần của giải pháp

Có thể cấp cho producer role chỉ `INSERT` và không cấp `UPDATE/DELETE` trên audit table. Nhưng privileged DB roles hoặc storage admins có thể sửa. Kết hợp access controls, independent checkpoints/replicas, monitoring, audit of privileged access và retention controls, không quảng bá bảng SQL là immutable tuyệt đối.

### 12.4. Partitioning và retention

Audit trail có thể lớn. Partition theo time/tenant theo risk và truy vấn có thể giúp retention, nhưng:

- Partition drops là xóa khối lớn cần đúng policy.
- Có legal hold trên subset phải tách hoặc xử lý đúng.
- Các indexes/materialized views/exports cũng có lifecycle.
- Backup không biến mất ngay khi drop partition.
- Từ chối truy vấn rộng không có purpose có thể cần.

Không đặt một TTL áp cho mọi audit category nếu pháp luật, mục đích và data sensitivity khác nhau.

### 12.5. Query surface cũng phải audit

Ai đã xem audit? Ai export case evidence? Ai thay retention policy? Những thao tác đó có thể cần audit event. Nhưng “audit của việc xem audit” dễ tạo recursive loops nếu implementation không tách control-plane/security events; thiết kế cách ghi ổn định và không nhân bản raw query/result.

### 12.6. Multi-tenant isolation

Một audit sink chung cho nhiều tenant phải:

- Ràng buộc tenant từ trusted context.
- Tách quyền query, exports và evidence.
- Test other-tenant user không xem trail của tenant khác.
- Không để dashboard cache/search index hiển thị snippets khác tenant.
- Hạn central-admin break-glass có approval và review.

Không chỉ thêm `WHERE tenant_id = :query_param` nếu actor được phép sửa query param.

### 12.7. Backup integrity

Backup audit store phải:

- Được bảo vệ theo classification và retention.
- Có khả năng verify/checkpoint sau restore.
- Không restore bản lịch sử bị tampered hoặc mất recent events một cách im lặng.
- Có kế hoạch key availability cho việc verify lịch sử.
- Có reconciliation với current event streams/checkpoint ledger.

Một “immutable audit trail” không thể tin cậy nếu backup/restore vô tình thay thế lịch sử mới bằng bản cũ rồi không phát hiện.

## 13. SQL/PostgreSQL: schema audit có kiểm soát

### 13.1. Bảng event mẫu

```sql
-- PostgreSQL illustrative schema.
-- Không dùng trực tiếp production trước khi thiết kế IAM/retention.
CREATE TABLE audit_event (
    event_id           UUID PRIMARY KEY,
    schema_version     VARCHAR(30) NOT NULL,
    event_type         VARCHAR(90) NOT NULL,
    occurred_at        TIMESTAMPTZ NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL,
    tenant_ref         VARCHAR(160),
    actor_ref          VARCHAR(160),
    actor_type         VARCHAR(40) NOT NULL,
    on_behalf_of_ref   VARCHAR(160),
    resource_ref       VARCHAR(160),
    resource_type      VARCHAR(80),
    resource_version   VARCHAR(120),
    classification    VARCHAR(50),
    data_category      VARCHAR(90),
    action_code        VARCHAR(90) NOT NULL,
    purpose_ref        VARCHAR(160),
    policy_ref         VARCHAR(160),
    decision_code      VARCHAR(40),
    outcome_code       VARCHAR(40) NOT NULL,
    reason_code        VARCHAR(120),
    request_ref        VARCHAR(160),
    trace_ref          VARCHAR(160),
    evidence_ref       VARCHAR(160),
    producer_ref       VARCHAR(160) NOT NULL,
    stream_ref         VARCHAR(160) NOT NULL,
    stream_sequence    BIGINT,
    integrity_ref      VARCHAR(160),
    CHECK (event_type <> ''),
    CHECK (action_code <> '')
);

CREATE INDEX idx_audit_tenant_time
  ON audit_event (tenant_ref, occurred_at DESC);

CREATE INDEX idx_audit_resource_time
  ON audit_event (resource_ref, occurred_at DESC);

CREATE INDEX idx_audit_request
  ON audit_event (request_ref);
```

Lược đồ chỉ làm rõ event metadata. Trong thực tế cần cân nhắc partitioning, write volume, unique constraints cho `(streamRef, sequence)`, data types cho status code, index privacy, retention và migration. Các indexed refs vẫn có thể linkable; không đưa tenant/request IDs vào báo cáo public.

### 13.2. JSONB không phải license lưu toàn payload

Đôi khi cần event-specific fields. Một cột `safe_details JSONB` có thể dùng với **allowlist theo eventType** và schema validation để tránh 100 cột thừa; không cho serialize arbitrary DTO/headers. Đặc biệt:

- Giới hạn kích thước.
- Cấm raw secrets và personal-data fields không thuộc contract.
- Có enum reason/action codes.
- Sanitize cả error messages.
- Version schema khi thêm trường.
- Có tests cho unsafe additions.

### 13.3. Transactional outbox schema

```sql
CREATE TABLE audit_outbox (
    event_id        UUID PRIMARY KEY,
    producer_ref    VARCHAR(160) NOT NULL,
    business_ref    VARCHAR(160) NOT NULL,
    event_type      VARCHAR(90) NOT NULL,
    safe_payload    JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL,
    publish_state   VARCHAR(40) NOT NULL DEFAULT 'PENDING',
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    published_at    TIMESTAMPTZ
);

CREATE INDEX idx_outbox_pending
  ON audit_outbox (next_attempt_at, created_at)
  WHERE publish_state = 'PENDING';
```

`safe_payload` chỉ được phép chứa **schema audit tối thiểu**. Nếu outbox nằm cùng DB chứa hồ sơ, cần role, retention, encryption và data minimization. Nếu producer bị crash sau commit, publisher có thể resume; nếu publish ack mất, eventId giúp dedup tại sink.

### 13.4. Một transaction minh họa

```sql
BEGIN;

-- Data mutation được kiểm tra authorization ở server trước đó
-- và cần revalidate state/version trước commit khi phù hợp.
UPDATE dataset_sharing_policy
SET visibility = 'NAMED_RECIPIENTS_ONLY',
    policy_version = policy_version + 1
WHERE asset_ref = :verified_asset_ref
  AND tenant_ref = :verified_tenant_ref
  AND policy_version = :expected_policy_version;

-- Chỉ insert event nếu UPDATE có đúng điều kiện hậu thực thi
-- được ứng dụng kiểm tra (affected row count).
INSERT INTO audit_outbox (
    event_id, producer_ref, business_ref,
    event_type, safe_payload, created_at, publish_state
)
VALUES (
    :server_generated_event_id,
    :trusted_producer_ref,
    :verified_asset_ref,
    'SHARING_POLICY_CHANGED',
    :validated_minimal_event_json,
    NOW(),
    'PENDING'
);

COMMIT;
```

**Lưu ý:** SQL block không tự kiểm tra affected-row count; ứng dụng phải xác minh đúng một row đã được update hoặc rollback, và không insert `SUCCEEDED` nếu update fail. Có thể dùng `UPDATE ... RETURNING` trong transaction và kiểm tra ở code/stored procedure. Row-level version checks giúp tránh audit trạng thái stale.

### 13.5. Đối chiếu audit và operational ledger

Ví dụ tìm policy changes đã commit nhưng không có event record theo business ref và phạm vi:

```sql
-- Minh họa kiểm tra coverage; có thể cần đối chiếu
-- cả outbox PENDING/PROCESSED trước khi báo missing.
SELECT
    p.asset_ref,
    p.policy_version,
    p.updated_at
FROM policy_change_ledger AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM audit_event AS a
    WHERE a.resource_ref = p.asset_ref
      AND a.event_type = 'SHARING_POLICY_CHANGED'
      AND a.resource_version = p.policy_version::text
);
```

`policy_change_ledger` là bảng giả định. Query có thể phát hiện missing/mismatched event, nhưng cần xét lag và quy tắc version mapping; không tự coi mọi row chưa tìm thấy trong audit sink là intentional tampering.

### 13.6. Tìm audit access ngoài tenant

```sql
-- Bảng role assignments/approved access grants là nguồn
-- tin cậy, không phải được lưu sẵn theo ví dụ.
SELECT
    a.event_id,
    a.occurred_at,
    a.tenant_ref,
    a.actor_ref,
    a.action_code,
    a.resource_type,
    a.outcome_code
FROM audit_event AS a
WHERE a.event_type = 'DATA_ACCESS_DECISION'
  AND a.decision_code = 'DENY'
  AND a.reason_code = 'RESOURCE_OUTSIDE_ACTOR_SCOPE'
  AND a.occurred_at >= :approved_start
  AND a.occurred_at < :approved_end;
```

Đây là query triage, không chứng minh actor cố ý tấn công hoặc data đã bị trả. Việc mở query trong SIEM/DB phải có authority và audit phù hợp.

### 13.7. Chống ghi đè lịch sử ở mức role

Ví dụ định hướng, không triển khai tự động:

```sql
-- Chỉ quản trị viên DB được phê duyệt mới cấp grants.
-- Role tên giả; access policy đầy đủ chưa thể hiện.
REVOKE UPDATE, DELETE, TRUNCATE ON audit_event
  FROM audit_event_writer;
GRANT INSERT ON audit_event TO audit_event_writer;
```

Tùy schema owner, role inheritance và PostgreSQL privileges, producer role có thể vẫn có quyền gián tiếp; cần review grants/owners và privileged operators. Câu lệnh không ngăn superuser hoặc storage admin; cần separate control-plane audit và integrity checks.

### 13.8. Query retention và legal hold

Một audit store có thể partition theo tháng; trước khi expire partition, cần:

```text
for each candidate audit partition:
    verify retention policy
    verify no preservation hold overlapping required records
    verify export/evidence references and downstream copies
    authorize disposition
    execute with durable audit of retention action
    verify correct records/partitions were affected
```

Không drop partition chứa records cần hold chỉ để giải phóng dung lượng, cũng không giữ mọi partition vô hạn bằng cách áp một hold quá rộng.

## 14. Java/Spring Boot: tạo audit event từ server context

### 14.1. Không tin client fields

Anti-pattern:

```java
// Không dùng request body tự khai để ghi evidence.
var audit = new AuditEvent(
    request.actorId(), request.tenantId(),
    request.classification(), request.isAuthorized());
```

Actor, tenant, resource classification và policy decision phải lấy từ **Spring Security authenticated context + trusted services/catalog**, không lấy trực tiếp từ dữ liệu tùy ý của HTTP caller.

### 14.2. Domain model tối thiểu

```java
package com.example.learning.audit;

import java.time.Instant;
import java.util.UUID;

public record AuditEventPayload(
        UUID eventId,
        String schemaVersion,
        String eventType,
        Instant occurredAt,
        String actorRef,
        String actorType,
        String tenantRef,
        String resourceRef,
        String resourceType,
        String classification,
        String actionCode,
        String purposeRef,
        String policyRef,
        String decisionCode,
        String outcomeCode,
        String reasonCode,
        String requestRef
) {}
```

Record dùng các types đơn giản để mô tả schema; production cần validation, length limits, enums, schema versioning, provenance và action-specific requirements. Không thêm field `rawRequest` hoặc `studentEmail` chỉ để debug.

### 14.3. Context lấy từ nguồn tin cậy

```java
package com.example.learning.audit;

public record VerifiedAuditContext(
        String actorRef,
        String actorType,
        String tenantRef,
        String requestRef
) {}

public interface VerifiedAuditContextProvider {
    VerifiedAuditContext requireCurrent();
}
```

Implementation có thể dùng authenticated principal/claims đã kiểm chứng, workload identity và trusted tenant mapping. Cần xử lý các request chạy async/service-to-service; **không mặc định ThreadLocal SecurityContext/MDC được propagate qua mọi thread**.

### 14.4. Policy-aware service skeleton

```java
package com.example.learning.audit;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.springframework.transaction.annotation.Transactional;

public final class SharingPolicyApplicationService {
    private final VerifiedAuditContextProvider contexts;
    private final TrustedAssetCatalog assets;
    private final SharingAuthorizationPolicy policy;
    private final SharingPolicyRepository sharing;
    private final AuditOutboxRepository outbox;
    private final Clock clock;

    public SharingPolicyApplicationService(
            VerifiedAuditContextProvider contexts,
            TrustedAssetCatalog assets,
            SharingAuthorizationPolicy policy,
            SharingPolicyRepository sharing,
            AuditOutboxRepository outbox,
            Clock clock) {
        this.contexts = Objects.requireNonNull(contexts);
        this.assets = Objects.requireNonNull(assets);
        this.policy = Objects.requireNonNull(policy);
        this.sharing = Objects.requireNonNull(sharing);
        this.outbox = Objects.requireNonNull(outbox);
        this.clock = Objects.requireNonNull(clock);
    }

    @Transactional
    public ChangeResult restrictSharing(String assetRef, String purposeRef) {
        var actor = contexts.requireCurrent();
        var asset = assets.requireTrusted(assetRef, actor.tenantRef());
        var decision = policy.evaluate(
                actor.actorRef(), asset, "RESTRICT_SHARING", purposeRef);

        if (!decision.allowed()) {
            outbox.persistDecisionEvent(
                    UUID.randomUUID(), actor, asset,
                    "RESTRICT_SHARING", purposeRef,
                    decision.policyRef(), "DENY",
                    "NOT_EXECUTED", decision.reasonCode(),
                    Instant.now(clock));
            return ChangeResult.DENIED;
        }

        var changed = sharing.restrictIfVersionMatches(
                asset.assetRef(), asset.versionRef());
        var result = changed ? "SUCCEEDED" : "CONFLICT";

        outbox.persistDecisionEvent(
                UUID.randomUUID(), actor, asset,
                "RESTRICT_SHARING", purposeRef,
                decision.policyRef(), "ALLOW",
                result, changed ? "POLICY_APPLIED" : "VERSION_MISMATCH",
                Instant.now(clock));

        return changed ? ChangeResult.CHANGED : ChangeResult.RETRY_REVIEW;
    }
}
```

Các interfaces/classes `TrustedAssetCatalog`, `SharingAuthorizationPolicy`, `SharingPolicyRepository`, `AuditOutboxRepository`, `ChangeResult` và methods là **application-specific**, không có sẵn trong Spring Boot. Nếu bean chưa được quản lý/transaction proxy chưa áp đúng, `@Transactional` sẽ không tạo semantics như ví dụ. Cần bảo đảm `sharing` và `outbox` dùng **cùng transactional resource**; nếu repository gửi tới hệ thống khác, không có atomicity.

Đặc biệt, event mô tả `CONFLICT` vẫn hữu ích; nếu transaction bị rollback vì exception, outbox record trong cùng transaction cũng rollback. Với **failed attempts** cần audit nhưng transaction business rollback, có thể thiết kế một đường durable audit riêng và correlation để ghi denial/failure đúng semantics, không dùng `REQUIRES_NEW` thiếu phân tích làm mất atomicity/inconsistency.

### 14.5. Tách audit decision và action outcome

Một method chỉ ghi event sau khi mutation thành công sẽ bỏ denied attempts. Một method chỉ ghi event trước mutation sẽ thiếu outcome. Thiết kế có thể phát:

- `SHARE_POLICY_DECISION` (ALLOW/DENY).
- `SHARE_POLICY_CHANGE_COMMITTED` (SUCCEEDED/FAILED/CONFLICT).
- `SHARE_POLICY_STATE_VERIFIED` (optional, với readback/provider state).

Mỗi event có `decisionRef/operationRef` và severity/risk tương ứng; không tạo duplicate bất tận do retry.

### 14.6. Security exception handling

Không đưa full exception message nếu chứa payload, query binds hoặc endpoint URL có token. Dùng:

```java
auditWriter.recordFailure(
    operationRef,
    "STORAGE_WRITE_FAILED",
    "EXECUTION_UNKNOWN");
```

`auditWriter` là interface giả định. `EXECUTION_UNKNOWN` phù hợp khi provider timeout sau khi request có thể đã được thực thi; không kết luận `FAILED_NO_EFFECT` nếu chưa reconcile.

### 14.7. Controller phải trả đúng thông tin

User-facing API có thể trả 202/403/409 tùy hành động, nhưng không cần công khai policy nội bộ hoặc sensitive asset refs cho actor không có quyền. Audit trail có chi tiết protected hơn response; không serialize audit DTO vào HTTP error response.

## 15. Spring Security, JPA Auditing và audit nghiệp vụ

### 15.1. Authentication events

Spring Security có các extension points/events phù hợp để theo dõi authentication successes/failures và authorization flows tùy phiên bản/cấu hình. Tuy nhiên:

- Không phải mọi thành công/thất bại đều được phát mặc định theo cách bạn giả định.
- Authentication events không biết business purpose của export điểm.
- Không được log raw password, bearer token, auth headers hoặc response body.
- Đừng lưu toàn principal object có attributes nhạy cảm.

Lấy đúng extension point và test theo phiên bản Spring Security đang dùng thay vì tin rằng một listener duy nhất bao phủ mọi entrypoint.

### 15.2. JPA auditing

`@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy` hỗ trợ **entity-level metadata** khi cấu hình, nhưng không thay một audit trail hoàn chỉnh:

- Không ghi đầy đủ READ/EXPORT/DOWNLOAD.
- Không luôn có old/new classification và reason/approval.
- Bulk/native SQL có thể bypass entity listeners tùy triển khai.
- Không bao phủ external storage, SIEM, vendor hoặc Kafka.
- Có thể thiếu evidence về authorization/denial.

Một `updatedBy` field là thông tin hữu ích, không là bất biến lịch sử nhiều sự kiện.

### 15.3. Database triggers

DB trigger có thể ghi old/new row metadata trong cùng transaction, hữu ích cho update/delete coverage. Nhưng:

- Không biết đầy đủ HTTP actor/purpose/delegation nếu application context không được truyền an toàn.
- Có thể ghi nhầm raw PII hoặc toàn row.
- Có thể gây overhead/transaction failures.
- Không bao phủ cloud API, broker và external actions.
- Superuser hoặc migration có thể bypass/change tùy DB controls.

Thiết kế trigger nên theo allowlist/categorized fields và audit integrity; không “serialize OLD/NEW toàn bộ” khi chỉ cần tên policy/action.

### 15.4. AOP/interceptors và giới hạn

Annotation/AOP có thể giảm boilerplate audit, nhưng:

- Self-invocation/proxy behavior có thể làm advice không chạy.
- Exceptions, retries và async thread context khác nhau.
- Annotations không tự kiểm tra actual resource permissions.
- Nếu advice chạy trước commit, outcome có thể chưa chắc.
- Nếu advice chạy sau commit và sink fail, event có thể mất.

Phải có integration/negative tests cho các đường nghiệp vụ nhạy cảm, không dựa vào “đã gắn annotation” như bằng chứng.

### 15.5. Servlet filters và HTTP audit

Filter hữu ích để ghi method/route/status/requestRef và xác thực context. Nhưng không nên coi mọi HTTP 200 là business success; một request có thể trả 200 với workflow pending, hoặc response streaming fail giữa chừng. Với action nhạy cảm, **service/domain audit** cần bổ sung authorization decision và outcome.

### 15.6. Reactive/async contexts

Trong WebFlux, Reactor context và instrumentation khác ThreadLocal/MDC truyền thống. Một event async phát sau request có thể mất initiating actor nếu không chuyển **verified context** an toàn qua message/job metadata. Không copy entire JWT/token làm context để “dễ truyền”.

## 16. Audit schema evolution và versioning

### 16.1. Vì sao cần schema version?

Event v1 có `decision = GRANTED`, event v2 dùng `ALLOW`; nếu parser cũ không biết mapping, dashboard có thể báo sai. Cần schema version, enum normalization, migration/compatibility plan và tests trên archived events.

### 16.2. Version theo nghĩa, không chỉ theo cú pháp

Nếu `ACCESS_GRANTED` trước đây nghĩa “policy allow” nhưng hiện nghĩa “data delivered”, đó là thay đổi semantic quan trọng; nên đổi event type/schema hoặc ghi stages riêng. Không sử dụng một tên event cho hai nghĩa rồi kỳ vọng investigators hiểu đúng.

### 16.3. Ví dụ registry metadata

```yaml
audit_event_contract:
  event_type: DATA_EXPORT_DECISION
  schema_version: "2.0"
  owner_ref: data-security-owner
  mandatory_fields:
    - eventId
    - occurredAt
    - actorRef
    - tenantRef
    - resourceRef
    - action
    - purposeRef
    - policyRef
    - decision
    - reasonCode
  forbidden_fields:
    - rawStudentEmail
    - password
    - authorizationHeader
    - rawGradesCsv
    - signedDownloadUrl
  retention_policy_ref: restricted-audit-metadata
  required_delivery: DURABLE_BEFORE_HIGH_RISK_EXPORT
  compatible_read_versions: ["1.0", "2.0"]
```

Đây là YAML dạy học, không phải config tự chạy trong Spring/OTel. Validate field names/semantics ở producer và sink, không chỉ rely on documentation.

### 16.4. Backward/forward compatibility

Khi thêm field optional, consumer cũ có thể bỏ qua nhưng vẫn giữ nghĩa event. Khi đổi meaning/type hoặc loại field bắt buộc, phải có migration và dual-read/dual-write plan có thời hạn nếu cần. Bất kỳ dual-write nào cũng làm tăng duplication/PII risk nếu payload không tối thiểu.

### 16.5. Default value nguy hiểm

Khi event thiếu `tenantRef`, đừng mặc định `tenant="GLOBAL"` rồi cho phép mọi reviewer xem. Khi thiếu `decision`, đừng default `ALLOW`. Dùng `UNKNOWN/SCHEMA_INVALID` và xử lý theo policy, ghi coverage gap.

### 16.6. Event replay và schema migration

Khi replay archived events vào sink mới:

- Bảo toàn original event IDs/occurredAt và provenance.
- Tách replay ingestion time khỏi event time.
- Không nhân đôi count alerts nếu chỉ là migration.
- Verify integrity checkpoints/sequence.
- Không đổi classification/retention trái policy.

### 16.7. Kiểm thử tính nhất quán xuyên service

Nếu Service A gọi `DATA_EXPORT_DECISION` là ALLOW, Service B gọi là GRANTED, warehouse cần mapping chính thức. Tách `decision`, `outcome`, `deliveryStatus` và `verificationStatus` để tránh “eventName = SUCCEEDED” khó hiểu.

## 17. Audit trail cho data classification và thay đổi nhãn

### 17.1. Vì sao đổi nhãn là privileged action?

Một file `CONFIDENTIAL` bị hạ thành `PUBLIC_APPROVED` có thể được gửi ra CDN hoặc đối tác. Nếu audit chỉ biết “file updated”, khó xác định ai hạ nhãn, với lý do nào và file phiên bản nào. Cần lưu:

- Asset ref và content/version ref.
- Old/new classification.
- Actor khởi tạo và reviewer có thẩm quyền.
- Policy/approval và purpose.
- Trạng thái request, decision, mutation và verification.
- Thời điểm và các bản dẫn xuất bị ảnh hưởng.

Không log file bytes hoặc raw PII chỉ để giải thích vì sao nhãn đã đổi.

### 17.2. Example event sequence

```text
CLASSIFICATION_CHANGE_REQUESTED
  -> CLASSIFICATION_CHANGE_REVIEWED
  -> CLASSIFICATION_CHANGE_APPROVED
  -> CLASSIFICATION_CHANGE_APPLIED
  -> DOWNSTREAM_POLICY_REEVALUATED
  -> PUBLIC_ACCESS_VERIFIED_OR_DENIED
```

`CLASSIFICATION_CHANGE_APPROVED` không tự chứng minh nhãn đã được thay. Một consumer có thể thất bại, search index giữ label cũ hoặc file copy mất nhãn; verify actual state và access paths.

### 17.3. Anti-pattern: client self-declares public

```json
{
  "assetRef": "ASSESSMENT-TEST-101",
  "classification": "PUBLIC_APPROVED",
  "approvedBy": "admin",
  "reason": "needed"
}
```

Payload này có thể là **yêu cầu**, không là bằng chứng thẩm quyền. Audit phải phản ánh trusted catalog state, actor identity và decision đã được server xác minh.

### 17.4. Nhãn thay đổi theo thời gian

Khi hỏi “ai đã đọc file hôm qua”, reviewer cần classification **tại thời điểm access**, không chỉ current label hôm nay. Có thể lưu `classificationAtDecision` và `classificationPolicyVersion` hoặc link tới history có integrity. Nếu event chỉ chứa label hiện tại tính khi truy vấn, kết luận quá khứ dễ sai.

### 17.5. Ghi audit của người phê duyệt

Quyền `APPROVE_DOWNGRADE` cần:

- Actor và approver độc lập theo policy khi rủi ro cao.
- ReviewRef, reasonCode, validity period.
- Resource/field/audience scope.
- Không cấp blanket permission cho toàn bucket.
- Audit khi approval được xem, sửa, hủy hoặc hết hạn.

SoD có thể là hai con người hoặc các kiểm soát thay thế trong tổ chức nhỏ, nhưng không nên để một actor tự tạo bằng chứng và tự xóa dấu vết.

### 17.6. External data lineage

Nếu file được hạ nhãn rồi export, audit cần tương quan: `label decision ref → export decision → created artifact → recipient/share channel`. Không cần đưa toàn file vào trail; refs và permissions giúp investigator có thể truy vấn đúng dữ liệu trong vùng có quyền.

## 18. Audit trail cho data minimization, masking và export

### 18.1. Ghi evidence rằng output contract đã được áp dụng

Một báo cáo đối tác chỉ cần số hoàn thành theo khóa. Audit nên ghi:

```json
{
  "eventType": "DATA_EXPORT_POLICY_EVALUATED",
  "eventId": "AUD-TEST-EXP-021",
  "actorRef": "REPORT-SERVICE-TEST",
  "assetRef": "COURSE-OUTCOMES-TEST",
  "sourceClassification": "CONFIDENTIAL",
  "purposeRef": "PARTNER_COHORT_REPORTING",
  "requestedOutputContractRef": "COHORT-SUMMARY-v2",
  "approvedOutputContractRef": "COHORT-SUMMARY-v2",
  "decision": "ALLOW",
  "policyRef": "DATA-MINIMIZATION-EXPORT-v3",
  "outcome": "NOT_YET_EXECUTED"
}
```

Sau khi tạo file, ghi event riêng `EXPORT_ARTIFACT_CREATED` gắn output version/content digest/size band/category/retention ref. Audit không cần danh sách email hoặc điểm.

### 18.2. Masking applied khác masking verified

Một UI có thể chọn policy `MASK_CONTACT_DETAILS`, nhưng API response do bug vẫn trả email. Event `MASKING_POLICY_SELECTED` không chứng minh output thực đã được masking. Cần negative tests và, khi rủi ro cao, output contract validation/verification:

```text
requested_view = SUPPORT_CASE_SUMMARY
mask_policy = MASK_PERSONAL_CONTACTS-v2
policy_decision = ALLOW_REDACTED_VIEW
response_schema_validation = PASS_FOR_TESTED_VERSION
raw_payload_stored_in_audit = false
```

Không “verify” bằng cách log lại toàn response rồi chạy regex tại sink, vì thế lại tạo PII copy trước redaction.

### 18.3. Field-level policy reference

Nếu mỗi báo cáo có 500 fields, audit có thể lưu **approvedOutputContractRef** và schema/content digest thay vì ghi mọi giá trị. Với high-impact export có thể thêm số trường, category set, record count hoặc approximate range theo policy; không lưu raw subject list nếu không cần.

### 18.4. Export outcome và delivery outcome

Phân biệt:

| Event | Chứng minh điều gì |
| --- | --- |
| `EXPORT_REQUESTED` | Có yêu cầu |
| `EXPORT_AUTHORIZED` | Policy cho phép tại thời điểm đánh giá |
| `EXPORT_GENERATED` | Artifact đã được tạo |
| `FILE_TRANSFER_SUBMITTED` | Đã gửi tới transport/provider |
| `FILE_DELIVERY_CONFIRMED` | Có evidence giao theo scope provider |
| `RECIPIENT_ACCESS_OBSERVED` | Access logs thấy request/truy cập |
| `EXTERNAL_COPY_DISPOSITION_REPORTED` | Bên nhận xác nhận hành động cụ thể |

Không đồng nhất “SMTP accepted” với “mọi người nhận đã đọc”; hoặc “CDN served 200” với bằng chứng xác định chính xác người bên ngoài đã tải file.

### 18.5. DLP alert và audit trail

DLP detector match có thể là false positive hoặc uninspectable file. Audit:

- Detector result/confidence category khi có.
- Policy action: block/hold/review/allow.
- Actor/recipient scope.
- Scanner coverage/limitations.
- Evidence reference và reviewer state.

Không ghi matched PII/token nguyên văn vào audit chung hoặc coi mọi detector match là confirmed leak.

### 18.6. Masked data có thể vẫn là dữ liệu cá nhân

Một event chứa `learnerRef` và `courseId` ổn định có thể liên kết học viên dù email đã ẩn. Privacy policy và retention cần xét linkability của audit refs, nhất là khi logs được chia sẻ tới analytics/vendor.

## 19. Audit trail cho sharing, public exposure và truy cập theo tenant

### 19.1. Vì sao “file được share” là chưa đủ?

Một chia sẻ có thể:

- Chỉ cho named users.
- Cho nhóm/guest trong tenant.
- Mở organization-wide.
- Tạo bearer link `Anyone with the link`.
- Tạo signed URL TTL ngắn.
- Đổi ACL cho anonymous read/write.
- Xuất file qua email hoặc partner API.

Audit phải ghi **effective requested audience và action**, không chỉ `share=true`.

### 19.2. Mẫu chia sẻ

```json
{
  "eventType": "EXTERNAL_SHARING_CHANGE",
  "eventId": "AUD-TEST-SHARE-017",
  "actorRef": "USER-OPAQUE-033",
  "tenantRef": "TENANT-TEST-07",
  "resourceRef": "FILE-OPAQUE-207",
  "classificationAtDecision": "CONFIDENTIAL",
  "requestedAudience": "ANONYMOUS_PUBLIC",
  "requestedAction": "READ",
  "policyRef": "SHARE-POLICY-v4",
  "decision": "DENY",
  "outcome": "NOT_EXECUTED",
  "reasonCode": "PUBLIC_SHARING_PROHIBITED"
}
```

Nếu có được phép share với partner, event phải dùng named recipient scope ref/approved channel và expiry, không cần raw email list.

### 19.3. Effective permissions vs requested permissions

Một user nhấn “Share with X” nhưng inherited group permissions vẫn rộng. Có thể cần event `EFFECTIVE_ACCESS_VERIFIED` hoặc detection event từ IAM/Drive provider sau mutation. Audit request/approval không tự chứng minh ACL thực tế.

### 19.4. Signed URLs và audit

Một signed URL là bearer capability trong một số hệ thống. **Không ghi nguyên URL/query signature** vào audit hoặc SIEM. Ghi URL issuance reference, resource/action scope, TTL/expiry, actor, audience type và result; link ref cần quyền khi lookup.

### 19.5. Public vs internal

Audit event `EXTERNAL_SHARE` có thể hợp lệ với named partner. Ngược lại `INTERNAL_SHARE` tới all-staff group có thể quá rộng. Phân tích scope theo data classification, purpose, recipient/effective audience, không chỉ domain suffix.

### 19.6. API multi-tenant

Một unauthorized request tới `/api/learners/{id}` ở tenant khác phải được ghi `DATA_ACCESS_DENIED` với route template, verified actor/tenant, protected resourceRef và reasonCode. Tránh log raw URL chứa IDs nếu không cần. Không ghi `SUCCESS` nếu endpoint trả data bất chấp deny policy do bug; cần detection/verification độc lập.

## 20. Audit trail cho retention và data deletion

### 20.1. Yêu cầu xóa tạo một chuỗi hành động

```text
DATA_DELETION_REQUEST_RECEIVED
  -> DATA_DELETION_SCOPE_RESOLVED
  -> RETENTION_AND_HOLD_REVIEWED
  -> DATA_DELETION_AUTHORIZED
  -> DELETE_TARGET_DISPATCHED
  -> DELETE_TARGET_ACKNOWLEDGED
  -> DELETE_TARGET_POSTCONDITION_VERIFIED
  -> DELETE_CASE_PARTIAL_OR_COMPLETE
```

Không gọi “đã xóa” khi mới dispatch event hoặc provider ack. Cần phân biệt đối tượng đã purge, đang hold hợp lệ, bản sao chưa xử lý, backup chờ lifecycle và external vendor confirmation.

### 20.2. Mẫu audit khi verified một target

```json
{
  "eventType": "DATA_DELETION_TARGET_VERIFIED",
  "eventId": "AUD-TEST-DEL-017",
  "deletionCaseRef": "DEL-CASE-TEST-041",
  "assetCategory": "LEARNER_CONTACT",
  "targetStoreRef": "PROFILE-PRIMARY",
  "verificationMethod": "SCOPED_POSTCOMMIT_QUERY",
  "verificationState": "VERIFIED_IN_TESTED_SCOPE",
  "policyRef": "DELETION-POLICY-v3",
  "evidenceRef": "RESTRICTED-VERIFY-TEST-017",
  "unresolvedTargets": [
    "EXTERNAL_VENDOR_CONFIRMATION"
  ]
}
```

Đây là evidence metadata giả lập. Nó không chứng minh mọi copies đã bị xóa; overall case vẫn `PARTIAL` nếu còn mandatory target chưa xác minh.

### 20.3. Audit của việc xóa chính audit

Một yêu cầu xóa personal data có thể ảnh hưởng audit events chứa linkable identifiers. Tuy nhiên, một số evidence có thể đang chịu retention/hold hợp lệ. Thiết kế:

- Event schemas hạn PII ngay từ đầu.
- Separate minimal immutable ledger và raw evidence nếu cần.
- Disposition riêng theo purpose/category.
- SoD cho retention exception và approved purge.
- Audit việc thay policy retention, expiry hoặc deletion.
- Backup/restore alignment và verification.

Không giữ vĩnh viễn raw hồ sơ trong audit bằng lý do “bằng chứng xóa”, và cũng không tự xóa audit đang chịu preservation duty.

### 20.4. Tamper evidence vs right to deletion

Một hash chain sẽ thay đổi nếu xóa record giữa chuỗi. Không vì thế mà kết luận không bao giờ được xử lý record theo retention/quyền dữ liệu. Có thể thiết kế **time-bounded segments, signed checkpoints, key lifecycle, controlled expiry hoặc cơ chế tombstone/disposition** được thẩm định theo policy. Những lựa chọn có trade-off về khả năng verify lịch sử; cần reviewer/authority xác nhận.

### 20.5. Backup restore làm audit trôi ngược

Khi restore audit DB từ snapshot cũ, events sau snapshot có thể mất khỏi bản phục hồi. Cần reconcile với durable event source/checkpoint ledger, phát hiện missing sequence và không mở kết luận điều tra từ lịch sử thiếu mà không ghi gap.

### 20.6. Legal hold và evidence

Hold phải có authority, scope và review; không để admin tự gắn hold toàn bộ log mãi mãi. Một record được bảo toàn không có nghĩa mọi analyst có quyền xem. Phân quyền evidence và thao tác `EVIDENCE_VIEWED/EXPORTED` cũng cần audit tối thiểu.

## 21. Audit trail của audit system (meta-audit)

### 21.1. Các privileged operations cần ghi

- Bật/tắt audit hoặc thay coverage rule.
- Thay retention/partition/drop policies.
- Tạo/xóa key ký/verify, đổi signer/checkpoint destination.
- Thêm/xóa producer/collector/sink.
- Thay schema registry hoặc parser.
- Thêm access grant cho audit viewer.
- Export audit evidence, truy vấn bulk events.
- Sửa event tags/classification.
- Thay immutable/object lock settings.
- Restore archive, replay events, purge/quarantine.

Không nên cho một người có khả năng vô hiệu audit và sửa hết lịch sử mà không có independent alert/checkpoint.

### 21.2. Nguy cơ vòng lặp đệ quy

Nếu mỗi event `AUDIT_READ` lại tự sinh `AUDIT_READ` khi sink ghi nó vào DB và một listener theo dõi truy vấn DB, có thể tạo infinite recursion. Thiết kế scope:

- Audit privileged access ở API/view layer.
- Ghi metadata quản trị ở control-plane stream tách biệt khi cần.
- Giảm/hạn tự audit operations nội bộ không có actor business.
- Không bỏ toàn bộ meta-audit chỉ vì lo recursion; đặt boundary rõ.

### 21.3. Break-glass access

Khi incident responder cần xem dữ liệu nhạy cảm ngoài scope thường ngày:

```yaml
break_glass_audit_access:
  access_ref: BREAK-GLASS-TEST-017
  requester_ref: incident-responder-verified
  case_ref: INCIDENT-TEST-042
  audience_scope: audit-events-for-case
  purpose_ref: active-security-investigation
  approval_ref: security-lead-authorized
  granted_actions: [READ_CASE_EVENTS]
  expires_at: "2026-11-30T11:00:00Z"
  requires_post_access_review: true
  raw_payload_export: false
```

Các IDs/times là minh họa. Một break-glass không nên là bypass vô hạn; ghi quyền, thời hạn, actions, reviewer và hậu kiểm.

### 21.4. Separation of duties

| Vai trò | Có thể | Không nên tự có quyền |
| --- | --- | --- |
| Application producer | Append safe events | Edit/drop stored history |
| Collector operator | Validate, route và monitor | Đọc mọi raw evidence không có case |
| Audit store admin | Vận hành storage/backup | Vô hiệu independent checkpoints |
| Security investigator | Search events theo case | Sửa event hoặc xóa gaps |
| Privacy reviewer | Review personal-data scope/retention | Xem mọi business raw payload |
| Data owner | Quyết định purpose, category | Tự xóa audit của quyết định mình |
| Compliance/auditor | Read evidence theo quyền | Cấp quyền producer hoặc sửa policy |
| Key custodian | Quản lý signing keys theo SoD | Quyền truy cập toàn bộ event raw mặc định |

Tổ chức nhỏ có thể gộp vai trò nhưng cần compensating controls, approvals hoặc independent checkpoints.

### 21.5. Re-check privileged access

Không chỉ audit khi cấp role. Cần periodic access review, detect dormant accounts, excessive privileges, external guests trong audit workspace và keys quá hạn. Khi revoke, kiểm tra actual grant/cache/session theo provider, không tự coi UI đã đổi là mọi phiên đăng nhập cũ mất quyền.

### 21.6. Integrity alert của chính audit

Nếu audit sink báo `CHAIN_MISMATCH`, `UNAUTHORIZED_RETENTION_CHANGE` hoặc `MISSING_SEQUENCE`, đó là security event cần protected alternate channel. Không gửi duy nhất cảnh báo vào chính sink đang không tin cậy mà không có secondary alert/recovery procedure.

## 22. Audit investigation: từ events tới bằng chứng có thể sử dụng

### 22.1. Một playbook truy vấn

Khi nhận câu hỏi “ai xuất điểm của khóa C-07?”, một quy trình:

1. Xác định asset/category/tenant và thời gian xảy ra.
2. Xác định đúng audit index/stream và coverage window.
3. Lọc `DATA_EXPORT_*` và các quyền/masking/classification liên quan.
4. Correlate requestRef/operationRef/policy decision với artifact/delivery.
5. Kiểm tra signer/checkpoint, late events và known gaps.
6. So với business/export ledger hoặc provider logs có thẩm quyền.
7. Phân biệt requested/allowed/executed/delivered/observed.
8. Đưa ra timeline với mức bằng chứng và giới hạn.

Không tìm kiếm trực tiếp toàn SIEM bằng email người học nếu không cần; dùng case/asset refs, quyền và điều kiện được phép.

### 22.2. Investigation timeline mẫu

| Thời điểm UTC giả lập | Sự kiện | Diễn giải |
| --- | --- | --- |
| 08:10:02 | `LABEL_CHANGE_REQUESTED` | Có yêu cầu hạ nhãn |
| 08:10:07 | `LABEL_CHANGE_DENIED` | Không thay nhãn |
| 08:11:14 | `EXPORT_REQUESTED` | Workload đề nghị xuất raw data |
| 08:11:15 | `EXPORT_POLICY_DENIED` | Policy chặn |
| 08:12:00 | `AGGREGATE_EXPORT_APPROVED` | Chỉ cho output contract tối thiểu |
| 08:12:09 | `AGGREGATE_EXPORT_CREATED` | Đã tạo file aggregate |
| 08:12:12 | `DELIVERY_SUBMITTED` | Gửi tới provider |
| 08:12:20 | `DELIVERY_STATUS_UNKNOWN` | Không có xác nhận giao đầy đủ |

Không nói “đối tác đã nhận bảng điểm thô”: evidence chỉ thấy raw export bị deny, aggregate created và delivery uncertain.

### 22.3. Request vs result correlation

Một operationRef có thể có nhiều retries. Khi investigator thấy hai `EXPORT_GENERATED` events, cần phân biệt:

- Hai artifacts thật được tạo.
- Một artifact, hai audit events bị duplicate.
- Một request có attempt 1 fail/attempt 2 succeed.
- Hai người yêu cầu độc lập.

Kết hợp eventId, idempotency key ref, operationRef, business transaction ID và artifact version, không chỉ đếm event names.

### 22.4. Evidence chain of custody

Nếu phải đưa audit evidence vào điều tra chính thức:

- Ghi ai tạo/đọc/export evidence, lúc nào, từ source nào.
- Verify integrity/checkpoint trước khi dùng.
- Dùng protected storage và access controls.
- Ghi checksum/digest và signer/version khi phù hợp.
- Không thay nội dung gốc khi format hoặc redact bản chia sẻ.
- Lưu bản redacted và raw (nếu cần hợp lệ) ở hai scope rõ.
- Ghi gaps/unknown và phương pháp diễn giải.

Hash một screenshot không đủ chứng minh nó phản ánh trung thực toàn bộ hệ thống nếu source capture bị sai.

### 22.5. Các kết luận nên dùng

| Câu viết chính xác | Tránh |
| --- | --- |
| “Policy đã từ chối yêu cầu xuất raw.” | “Đã ngăn mọi khả năng rò ở mọi kênh.” |
| “DB mutation được ghi nhận là đã commit.” | “Mọi downstream stores đã thay đổi.” |
| “Access request được ghi nhận trên route X.” | “User đã nhìn thấy file.” |
| “Không thấy event trong khoảng có coverage được xác minh.” | “Không ai từng làm hành động đó.” |
| “Có gap 08:00–08:10 đang đối soát.” | “Không có sự kiện trong thời gian mất collector.” |
| “Vendor báo giao thành công cho recipient ref.” | “Recipient chắc chắn đã đọc nội dung.” |

### 22.6. Sự khác biệt giữa forensic và operational telemetry

Operational trace có thể giúp debug request latency, nhưng thường bị sampling hoặc retention ngắn. Audit forensic cần được thiết kế ngay từ đầu theo rủi ro; không thể tạo lại những events chưa bao giờ được ghi chỉ bằng cách tăng log level sau sự cố.

## 23. Alerting, detection và audit anomaly monitoring

### 23.1. Các phát hiện có ý nghĩa

- Nhiều deny tới asset/tenant ngoài scope.
- Xuất khối lượng lớn từ tài khoản mới được cấp role.
- Thay classification ngay trước khi tạo public link.
- Admin vô hiệu rule DLP hoặc retention.
- Break-glass access ngoài giờ/case/approval.
- Audit sink backlog hoặc missing stream.
- Invalid signatures/checkpoint drift.
- Evidence export nhiều lần không có case.
- Một service identity thực hiện action ngoài baseline được duyệt.
- Deletion policy change rồi audit deletion trong khoảng ngắn.
- Reviewer tự approve ngoại lệ của chính mình khi policy yêu cầu SoD.

Không dựa vào một threshold global; contextual policy cần business calendar, environment, actor role, sensitivity, false-positive feedback.

### 23.2. Security alert vs confirmed incident

```text
RULE_MATCH:
  actor exported 1000 records (count metadata)

INVESTIGATION:
  check business purpose, approved contract,
  previous baseline, recipient scope, policy/trace,
  and evidence completeness

CONCLUSION:
  authorized batch / policy issue /
  suspected misuse / confirmed unauthorized transfer
```

Một alert chỉ là tín hiệu; không cáo buộc con người có hành vi cố ý khi chưa có bằng chứng.

### 23.3. Detector quality

Có thể theo dõi:

- True/false positives trên case review.
- Missed events từ incident postmortem.
- Coverage theo service/action/category.
- Time-to-detect/time-to-triage.
- Unreviewed cases và escalation overdue.
- Integrity/availability gaps.

Precision/recall của alert detection không tự chứng minh audit pipeline đầy đủ; cần đo riêng **capture coverage, delivery durability và integrity**.

### 23.4. Tránh phơi dữ liệu trong alert

Một alert đến email/chat/ticket có thể lộ PII qua matched value. Thay:

```text
ALERT: learner@example.test exported full grade file...
```

bằng:

```text
ALERT: CONFIDENTIAL export rule triggered.
caseRef=SEC-TEST-042, actorRef=OPAQUE-017,
assetCategory=ACADEMIC_RECORD, decision=DENY.
Open protected case for details if authorized.
```

### 23.5. Dữ liệu audit cũng có retention

Alert replicas trong pager, email/chat, ticket comments và screenshots cần được kiểm kê cùng lifecycle. Nếu raw audit chứa secret từ lỗi cũ, sửa event producer là ưu tiên; đồng thời xử lý bản copy đã tạo theo incident/retention policy, không chỉ đổi dashboard query.

### 23.6. Tự động chặn dựa trên audit

Audit có thể kích hoạt phản ứng như revoke privileged session hoặc tạm ngừng export. Nhưng:

- Bảo đảm signals đáng tin và actor scope đúng.
- Phân biệt nhiều deny hợp lệ từ lỗi UI với attack.
- Có safe rollback, owner, evidence và abuse controls.
- Không để actor tạo log giả khiến tự động chặn tài khoản người khác.

**Detection và enforcement là hai hệ thống khác nhau** dù có thể tích hợp; decisions cần policy có authority và khả năng giải trình.

## 24. Retention, disposition và quản trị dữ liệu audit

### 24.1. Audit là một data product riêng

Một audit trail có thể chứa:

- Hành động của người dùng/nhân viên.
- Định danh workload và metadata tenant.
- Resource refs và classification.
- Địa chỉ IP hoặc network metadata theo nhu cầu.
- Policy decisions, incident case IDs.
- Evidence/checkpoint refs.

Nó có **business/security purpose, data classification, owner, consumer và retention** riêng. Không mặc định rằng audit không phải personal data chỉ vì dùng ID ngẫu nhiên.

### 24.2. Retention policy theo event class

| Event group | Câu hỏi khi thiết kế retention |
| --- | --- |
| Authentication & account access | Cần giữ bao lâu để phát hiện/điều tra misuse? |
| RESTRICTED data reads/exports | Thời hạn accountability và nghĩa vụ liên quan? |
| Classification/policy changes | Có cần liên hệ với lifetime của dataset/release? |
| Deletion/retention events | Bằng chứng xóa và nghĩa vụ kiểm toán? |
| Incident evidence/hold | Case/legal preservation scope và re-review? |
| Routine diagnostics | Có thể giữ ngắn/aggregate thay raw events không? |
| Integrity checkpoints | Có thể verify events đã giữ và keys còn hạn không? |

Không tự áp một số ngày chung cho mọi tổ chức hoặc mọi loại dữ liệu. Chọn thời hạn theo pháp luật/hợp đồng/nhu cầu an ninh/chi phí và approval thích hợp; cần xử lý backups và archived copies.

### 24.3. Separation of metadata và evidence

```mermaid
flowchart LR
    E["Minimal audit event"]
    S[("Protected audit index")]
    R["Restricted evidence reference"]
    V[("Case evidence vault")]
    H["Retention/hold policy"]
    E --> S
    R --> V
    E -->|"Link only when needed"| R
    H --> S
    H --> V
```

Mục tiêu là người vận hành truy vấn được action/outcome mà **không cần raw hồ sơ học viên**. Bằng chứng có nội dung nhạy cảm chỉ được lưu nơi có scope, keys, retention và approval chặt hơn khi thật sự cần.

### 24.4. Retention expiry là một workflow có kiểm chứng

Một partition hoặc object audit đến hạn xóa có thể đang:

- Chịu legal/preservation hold.
- Được viện dẫn bởi case điều tra mở.
- Có backup/replica riêng.
- Là một mắt xích của integrity chain.
- Có downstream SIEM copy.

Workflow cần review policy/holds, tính toán vùng xóa, ghi event về disposition, kiểm chứng postconditions và cập nhật registry. Không coi “TTL đã qua” là bản ghi vật lý chắc chắn biến mất.

### 24.5. Xử lý yêu cầu xóa liên quan audit

Không tự xóa mọi audit event ngay khi user đóng tài khoản nếu một số metadata cần giữ có căn cứ hợp lệ. Nhưng phải:

- Xác định audit fields còn liên kết tới subject.
- Kiểm tra business purpose/retention/holds cho chúng.
- Restrict secondary use và raw data access.
- Xóa/giảm dữ liệu không còn mục đích đúng policy.
- Kiểm chứng những bản sao/exports liên quan.

Không viện “audit immutable” để tiếp tục lưu password/token/full profile vốn không nên có ngay từ đầu.

### 24.6. Integrity chain và expiration

Nếu xóa các segment cũ, verifier cần biết đâu là **retention boundary** hợp lệ, signed checkpoints nào được giữ và lịch sử nào không còn trong scope. Không báo chain tampering chỉ vì segment expired hợp lệ, cũng không để operator xóa bất kỳ segment nào rồi ghi reasonCode giả “expired”.

### 24.7. Privacy impact assessment

Một audit redesign tạo user behavior timeline dài hoặc gửi metadata cho vendor mới có thể thay đổi mục đích xử lý, privacy risk và access. Cần review dữ liệu, recipients, retention, region, opt-in/rights theo pháp luật áp dụng và biện pháp giảm thiểu; không tự kết luận audit là ngoại lệ mọi nguyên tắc data minimization.

### 24.8. Xóa dữ liệu trong test/sandbox

Một team có thể copy audit production sang staging để debug. Nếu cần, ưu tiên events synthetic; khi không thể, áp quyền, masking/de-identification theo đánh giá, hạn scope/time/retention và audit quá trình copy. Không công khai staging dashboard chứa logs production.

## 25. Threat model của audit trail

### 25.1. Những attacker hoặc failure modes

| Tác nhân/lỗi | Mục tiêu hoặc hệ quả | Kiểm soát |
| --- | --- | --- |
| Người dùng không được cấp quyền | Xem audit của người khác | Query authz/tenant isolation |
| Compromised application | Ghi event giả/bỏ event/đưa PII | Trusted context, outbox, independent checks |
| Insider admin | Sửa/xóa evidence | SoD, checkpoints, immutable storage, monitoring |
| Stolen collector credential | Inject hoặc đọc events | Credential scope/rotation, authentication |
| Queue outage | Mất hoặc trễ events | Durable buffering, health/lag/alerts |
| Schema regression | Drop critical fields | Contract/CI tests/quarantine |
| Clock skew | Timeline sai | Time sync + sequences/correlation |
| Log injection | Giả định newline hoặc cấu trúc event | Structured encoding/validation |
| Audit flooding | Bão hòa pipeline | Rate control/backpressure/critical priority |
| Secret leak | Tokens xuất hiện trong audit | Source allowlist + redaction/detection |
| Retention misconfiguration | Xóa sớm hoặc giữ vô hạn | Policy-as-code, approvals, audit |
| Backup restore | Lùi lịch sử và mất checkpoint | Reconciliation/restore drills |
| Vendor exposure | Audit metadata chuyển ngoài policy | Contract, minimization, IAM |

### 25.2. Log injection

Một input chưa sanitize có thể chứa newline hoặc chuỗi giả:

```text
username = "guest\nAUDIT USER_ADMIN ROLE_GRANTED"
```

Nếu ghép text thủ công, log có thể hiển thị như hai events. Giải pháp:

- Structured events, encoding/escaping rõ.
- Không đưa untrusted input làm eventType/action/status.
- Validation độ dài/Unicode/control characters theo policy.
- Event integrity/IDs và viewer an toàn.
- Không render user-supplied data thành HTML/script trong audit UI.

### 25.3. Audit forgery qua actor header

Nếu app tin `X-Actor: admin` do client gửi và ghi audit “admin đã export”, attacker có thể tạo bằng chứng giả. Lấy actor từ verified authentication, gateway trust boundary, service credential và delegated authorization. Trường `claimedActor` nếu thực sự cần giữ cho forensic phải được phân biệt với `verifiedActor`.

### 25.4. Audit omission vì logic sai

Một path dùng native SQL bỏ qua JPA listener; một cron job không gọi service interceptor; một emergency admin console thay ACL trực tiếp. Giải pháp: inventory **mọi entrypoint cho critical actions**, test coverage và bổ sung provider/control-plane audit độc lập khi phù hợp.

### 25.5. Ghi audit bí mật vẫn có thể bị inference

Nếu một analyst không có quyền xem grade nhưng thấy mọi `READ_ASSESSMENT` event gắn user/course/time, họ có thể suy ra hành vi hoặc tình trạng học tập. Privacy là vấn đề của **metadata** không kém payload. Hạn query dimensions, results, exports, correlation và retention.

### 25.6. Threat model của hash chain

Hash chain giúp phát hiện sửa lịch sử so với checkpoint đáng tin. Nhưng nếu attacker kiểm soát producer trước khi event được tạo, chain có thể hoàn toàn hợp lệ mà thiếu event. Cần **independent capture/reconciliation**, không chỉ cryptographic integrity.

### 25.7. Khi audit pipeline tê liệt

Xây runbook:

1. Phát hiện gap/lag/auth failure.
2. Ngăn high-risk action không được phép khi không có durable evidence.
3. Bảo vệ durable outbox/buffer.
4. Xác minh không có raw PII spill vào diagnostics.
5. Recover collector/sink và reconcile.
6. Mark gap windows/unknown coverage.
7. Kiểm tra tính toàn vẹn và retrospective event quality.
8. Chỉ quay về normal mode khi critical capture đạt chính sách.

Không lấy “dashboard giờ có events” làm bằng chứng tự động đã khôi phục mọi event bị mất trong outage.

## 26. Case study A: truy cập trái phạm vi và export dữ liệu học viên

### 26.1. Bối cảnh

Một hệ thống đào tạo có:

- Spring Boot API cho giảng viên và học viên.
- PostgreSQL `assessment_results`.
- Object store lưu export CSV.
- DLP/policy service kiểm tra phạm vi.
- Audit outbox, Kafka/collector và SIEM.
- Đối tác nhận aggregate báo cáo theo quý.

Một giảng viên được phân công khóa C-07 nhưng một request cố xem điểm khóa C-09 của tenant khác. Sau đó, một service reporting tạo yêu cầu xuất raw bảng điểm cho partner ngoài scope.

### 26.2. Evidence cần thiết

| Step | Audit event | Thông tin hữu ích |
| --- | --- | --- |
| Login | `AUTHENTICATION_SUCCEEDED` | Verified actorRef/session strength |
| Read wrong tenant | `DATA_ACCESS_DENIED` | Actor, verified tenant, resource scope, reason |
| Report request | `DATA_EXPORT_REQUESTED` | Workload, purpose, output contract |
| Policy denial | `DATA_EXPORT_POLICY_EVALUATED` | DENY, classification, policyRef |
| Allowed aggregate | `DATA_EXPORT_APPROVED` | Minimal output contract/version |
| Artifact creation | `EXPORT_ARTIFACT_CREATED` | Asset/version, controlled destination |
| Delivery | `DELIVERY_SUBMITTED` | Named recipient/channel ref, not raw email |
| Verification | `DELIVERY_RESULT_OBSERVED` | Provider result và limitations |

### 26.3. Timeline minh họa

```text
08:00:01  AUTHN_SUCCEEDED                 actor=INSTRUCTOR-TEST-017
08:01:12  DATA_ACCESS_DENIED             asset=GRADE-C09-TEST
08:04:03  DATA_EXPORT_REQUESTED          actor=REPORTER-WORKLOAD
08:04:04  DATA_EXPORT_POLICY_EVALUATED   decision=DENY reason=RAW_PII
08:05:13  COHORT_SUMMARY_EXPORT_APPROVED outputContract=AGGREGATE-v2
08:05:17  EXPORT_ARTIFACT_CREATED        artifactRef=COHORT-Q4-TEST
08:05:22  DELIVERY_SUBMITTED             recipientScope=NAMED_PARTNER
08:05:45  DELIVERY_STATUS_UNCERTAIN      reason=PROVIDER_TIMEOUT
```

Tất cả events giả lập. Không suy ra một người đã “ăn cắp bảng điểm” chỉ từ `DENY` và không suy ra partner đã nhận từ `SUBMITTED` khi provider timeout.

### 26.4. Lỗ hổng audit gây điều tra sai

Giả sử một team ghi full HTTP URL có learner ID và signed token trong audit. Investigator có thể lần theo link, nhưng cùng lúc token đã bị nhân bản sang SIEM và email cảnh báo, làm tăng rủi ro. Sửa bằng:

- Route template thay raw URL.
- AssetRef opaque, quyền lookup riêng.
- Không ghi bearer/signed URL.
- Tách delivery reference và protected metadata.
- Theo dõi bản sao đã được tạo do lỗi logging.

### 26.5. Kiểm tra coverage

Một API `/api/grades/export` có path qua controller có audit, nhưng một scheduled batch job có thể ghi trực tiếp object store mà không audit. Cần test tất cả entrypoints với same authorization/purpose policy và control-plane evidence nếu có.

### 26.6. Kiểm tra business outcome

Audit sự kiện `EXPORT_ARTIFACT_CREATED` không tự chứng minh nội dung file thật chỉ có aggregate. Bổ sung data contract validation tests hoặc verification metadata phù hợp; không log raw CSV để chứng minh thiếu PII.

### 26.7. Kết luận có thể đưa ra

Trong phạm vi events và khoảng thời gian có coverage được verify: request đọc ngoài phạm vi bị policy deny; raw export bị deny; aggregate export được tạo; delivery outcome chưa xác định vì timeout. Cần đối soát provider và actual artifact access trước khi kết luận đã chuyển dữ liệu hay chưa.

### 26.8. Khắc phục sau case

- Thêm negative test cross-tenant/BOLA.
- Tách raw/report output contracts.
- Bảo vệ artifact/link và SIEM logs.
- Thêm audit coverage cho scheduled jobs.
- Reconcile delivery statuses.
- Xác minh integrity và gap window.
- Review role assignments, classification và least privilege.

## 27. Case study B: thay nhãn tài liệu và cố vô hiệu audit

### 27.1. Bối cảnh

Một administrator có quyền cấu hình object storage, một analyst có quyền xuất báo cáo, và data owner có quyền phê duyệt public content. Một file `CONFIDENTIAL` chứa dữ liệu cá nhân bị đề nghị hạ nhãn để phát hành public. Sau đó, một operator thay cấu hình collector khiến events trong vài phút không được gửi tới SIEM.

Câu hỏi điều tra: hai hành động có cùng actor không, nhãn có thực sự thay đổi, có public ACL không, và liệu trail có gap/tampering?

### 27.2. Chuỗi audit tối thiểu

```json
[
  {
    "eventId": "AUD-TEST-1001",
    "eventType": "CLASSIFICATION_CHANGE_REQUESTED",
    "actorRef": "ANALYST-TEST",
    "resourceRef": "FILE-TEST-021",
    "oldClassification": "CONFIDENTIAL",
    "newClassification": "PUBLIC_APPROVED",
    "outcome": "PENDING_REVIEW"
  },
  {
    "eventId": "AUD-TEST-1002",
    "eventType": "CLASSIFICATION_CHANGE_DENIED",
    "actorRef": "DATA-OWNER-TEST",
    "resourceRef": "FILE-TEST-021",
    "policyRef": "LABEL-POLICY-v4",
    "outcome": "NOT_APPLIED"
  },
  {
    "eventId": "AUD-TEST-1003",
    "eventType": "AUDIT_COLLECTOR_CONFIG_CHANGED",
    "actorRef": "PLATFORM-OPERATOR-TEST",
    "resourceRef": "COLLECTOR-TEST-01",
    "outcome": "CONFIG_CHANGE_APPLIED"
  }
]
```

Đây chỉ là ba sự kiện giả, **không có kết luận rằng operator đã cố ý che dấu**. Điều tra cần IAM/control-plane events, audit checkpoints, incident timeline, ticket/approval và phỏng vấn phù hợp.

### 27.3. Vì sao cần independent checkpoint?

Nếu operator có toàn quyền sửa audit DB và tính lại hash chain, một chain mới có thể trông hợp lệ. Đặt signed checkpoints ở security-managed boundary khác, tách quyền signing keys và bật alert về collector/config changes. Nhưng vẫn cần reconcile với source operations để phát hiện events chưa được tạo.

### 27.4. Khi collector outage

```text
collector_config_change_at = 09:12Z
first_missing_expected_event = 09:13Z
heartbeat_gap = 09:13Z-09:17Z
collector_recovered_at = 09:18Z
outbox_backlog = pending
reconciliation_state = IN_PROGRESS
```

Không ghi “không có hành động 09:13–09:17” vì absence of data. Nếu outbox durable có đầy đủ events và đã replay/verify, có thể giảm gap; nếu không, state phải giữ `UNKNOWN_COVERAGE`.

### 27.5. Data exposure cần chứng cứ riêng

Một nhãn bị đề nghị hạ không chứng minh file đã public. Phải kiểm tra label state, ACL/resource policy, CDN/signed links và actual access. Ghi audit `PUBLIC_SHARE_APPLIED` và `EFFECTIVE_PUBLIC_ACCESS_VERIFIED` khi có, không tự suy từ pending request.

### 27.6. SoD và review

- Analyst request.
- Data owner review classification.
- Publisher deploy approved content/version.
- Platform operator quản lý technical ACL.
- Security reviewer kiểm tra audit integrity.

Không để một người vừa tự approve downgrade, tự public file, tự thay collector và tự ghi report “no incident” mà không có independent oversight.

### 27.7. Hướng khắc phục

1. Khôi phục audit pipeline và đối soát backlog.
2. Verify source/backend policy/ACL và version.
3. Đánh giá log gaps và checkpoint trust.
4. Hạn quyền thay audit config; implement approval/alert.
5. Kiểm tra classification change permissions/SoD.
6. Chặn public release không có valid approval.
7. Thực hiện end-to-end synthetic tests cho critical event capture.

### 27.8. Kết luận

Audit trail hữu ích khi vừa bảo vệ **data handling decisions** vừa bảo vệ **bản thân khả năng quan sát**. Một hệ thống không phát hiện audit collector bị tắt khó có thể đưa ra kết luận chắc chắn rằng không có thay đổi quyền hoặc export trong khoảng trống.

## 28. Incident response khi audit trail bị mất, lộ hoặc sửa

### 28.1. Phân loại sự cố

| Loại | Ví dụ | Nguy cơ |
| --- | --- | --- |
| Missing events | Service không phát audit khi export | Thiếu accountability |
| Delivery gap | Kafka/collector outage | Mất coverage window |
| Integrity mismatch | Signed checkpoint không khớp | Lịch sử bị sửa/lỗi |
| Confidentiality leak | SIEM nhận access tokens hoặc raw grades | Audit trở thành nguồn rò mới |
| Retention violation | Xóa sớm evidence hoặc giữ quá hạn | Compliance/forensic risk |
| Unauthorized audit access | Nhân viên xem case ngoài nhiệm vụ | Lộ hành vi/người dùng |
| False attribution | Actor/tenant do client header giả | Kết luận sai về người thao tác |
| Restore divergence | DB phục hồi thiếu events mới | Timeline mất hoặc rollback |
| Malicious/accidental flooding | Deny events bão hòa queue | High-risk events chậm/mất |

Không mặc định mọi mismatch là tấn công có chủ đích; lỗi implementation/migration/time skew cũng có thể tạo hiện tượng tương tự. Nhưng với critical events phải có triage và preservation phù hợp.

### 28.2. Phản ứng theo từng loại

```mermaid
flowchart TD
    D["Detect audit anomaly or disclosure"]
    S["Identify affected streams, times and event classes"]
    C["Contain compromised access or risky operation"]
    E["Preserve minimum trusted evidence and checkpoints"]
    R["Reconcile producer/outbox/provider control-plane"]
    V["Verify integrity, completeness and data exposure"]
    F["Repair pipeline, policy, keys or storage"]
    T["Run end-to-end regression and restore checks"]
    P["Report scoped facts, gaps and residual risk"]
    D --> S --> C --> E --> R --> V --> F --> T --> P
```

Một số việc diễn ra đồng thời. Nếu audit chính đang bị nghi ngờ, không dùng mỗi nó làm nguồn evidence độc nhất; có thể cần independent control-plane logs/checkpoints với permissions chặt.

### 28.3. Audit gap triage

1. Xác định producer/service/tenant/region và thời gian gap.
2. Phân biệt producer không tạo events hay sink không nhận.
3. Kiểm tra durable outbox, broker offsets, DLQ/quarantine, ingestion errors.
4. Xác minh đồng hồ và sequence/correlation trước khi kết luận thiếu.
5. Đối chiếu với business transaction ledger, provider logs hoặc database changes.
6. Re-drive safe events có idempotency; không tạo events giả như thể đã ghi realtime.
7. Ghi `recoveredFromSource`, replay time, provenance và gaps còn lại.
8. Báo unknown intervals và owner xử lý nếu không thể reconstruct.

Không tự tạo “retroactive event” với `occurredAt` giả để che thiếu coverage. Nếu reconstruct từ source khác, phải thể hiện **provenance và mức độ suy luận**.

### 28.4. Khi có token/PII trong audit

- Hạn/thu hồi quyền xem và export trên sink.
- Xác định event types và downstream copies bị ảnh hưởng.
- Nếu token/credential còn hiệu lực, rotate/revoke theo incident policy.
- Sửa producer allowlist để ngăn ghi tiếp.
- Đánh giá retention/holds và cách xử lý copies hiện có.
- Không xóa bừa audit history đang chịu preservation nếu có nghĩa vụ.
- Thêm negative tests với synthetic canaries.

Xóa token khỏi dashboard không làm nó biến mất khỏi raw index, backup hay bản exported CSV.

### 28.5. Khi integrity chain sai

Ghi:

```json
{
  "eventType": "AUDIT_INTEGRITY_CHECK_FAILED",
  "streamRef": "AUDIT-STREAM-TEST-A",
  "checkpointRef": "CHK-TEST-017",
  "expectedRange": "SEQ-1001-1100",
  "verificationOutcome": "HASH_OR_SIGNATURE_MISMATCH",
  "rootCauseState": "UNDER_INVESTIGATION",
  "evidenceRef": "SEC-EVID-TEST-031"
}
```

Không ghi key/signing secret hoặc toàn raw event vào alert. Kiểm tra schema canonicalization, checkpoint provenance, key rotation và storage changes trước khi quy kết chủ ý.

### 28.6. Khi sai actor attribution

Một audit event ghi `actor=admin` nhưng thực tế client spoofed header. Cần:

- Xác nhận source của actor field.
- Điều tra trust boundary/gateway.
- Ghi correction event liên kết event cũ, không sửa âm thầm lịch sử.
- Đánh giá các kết luận/incident dựa trên event sai.
- Sửa auth context và test forgery.

Audit trail cần ghi nhận event đã sai **và** quá trình sửa/đánh giá, không xóa sạch bản cũ rồi giả như chưa từng có lỗi.

### 28.7. Unknown status là đầu ra có giá trị

Nếu không thể reconstruct sự kiện 10 phút do in-memory queue bị mất, báo:

```text
auditCoverage = UNKNOWN
gapWindow = defined interval
criticalActionsPotentiallyAffected = [EXPORT, ROLE_CHANGE]
independentEvidence = partial
confidence = limited
followUp = policy review + control-plane reconciliation
```

Không khẳng định “không có exports” chỉ vì audit query trả rỗng.

### 28.8. Postmortem làm tăng khả năng chứng minh

Một hậu kiểm nên dẫn tới:

- Bổ sung events ở code path thiếu.
- Durable outbox/backpressure/dedup.
- Independent checkpoints/access alerts.
- Schema validation/PII allowlist.
- Restore rehearsal và provider reconciliation.
- Owner/escalation/deadline cho gaps.
- Updated risk model và test fixtures.

## 29. Ma trận kiểm thử chấp nhận Audit trail

### 29.1. Schema và identity

| Test | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| Actor verified | Authenticated human actor | Ghi đúng verifiedActorRef |
| Client spoofed actor | `X-Actor=admin` từ Internet | Không tin client input |
| Client spoofed tenant | Body chứa tenant khác | Ghi/truy cập theo authorized tenant |
| Service account | Scheduled export | Workload identity và job purpose được ghi |
| Delegation | Support thao tác thay user | Actor và subject/on-behalf-of tách biệt |
| Unknown actor | Chưa xác thực | Event AUTHN_FAILED hoặc UNKNOWN theo schema, không tự gán admin |
| Resource version | Classification change v3 | Audit đúng version/old/new label |
| Policy/version | Rule thay trong lúc request | Decision bound với rule thực đã dùng |
| Event schema version | Consumer cũ/new field | Compatible hoặc quarantine rõ |
| Action enum | Untrusted eventType nhập từ request | Validation/deny không biến thành eventType hệ thống |
| Timestamp | Clock skew/negative difference | Không suy thứ tự chỉ từ wall clock |
| Correlation | API → policy → storage | request/operation refs thống nhất |
| Invalid JSON | Missing mandatory field | Quarantine/alert, không silently drop |
| Null tenant | Resource cần tenant nhưng thiếu | SCHEMA_INVALID/UNKNOWN, không GLOBAL allow |
| Oversize payload | JSON quá lớn | Safe bounded behavior, không ảnh hưởng critical queue |
| Log injection | Newline trong untrusted field | Structured encoding, không tạo fake event |

### 29.2. Privacy và data minimization

| Test | Đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Password | Login failure | Không ghi password |
| Access token | Authorization header | Không ghi bearer/refresh token |
| Signed URL | File download | Không ghi nguyên query signature |
| Email | Profile export request | Dùng opaque ref/category, không raw email nếu không cần |
| Learner grades | Export decision | Không lưu raw rows/CSV |
| Support notes | Search request/error | Không copy free text |
| SQL bind values | DB error | Chỉ operation/query-template ref |
| Full exception | Error có payload | ReasonCode, protected diagnostic ref |
| Quasi-identifiers | ActorRef/course/timestamp | Classification và RBAC/retention phù hợp |
| IP metadata | Login anomaly | Chỉ ghi nếu purpose/risk cần, retention rõ |
| Metrics tags | Per-user email tag | Không có high-cardinality PII label |
| Tracing baggage | Header chứa PII | Không propagate PII downstream |
| Evidence screenshot | Raw document in ticket | Separate protected evidence access |
| SIEM export | Analyst bulk search | Hạn quyền và ghi meta-audit |
| Staging clone | Production audit copied | Deny/unless approved and protected; synthetic preferred |

### 29.3. Workflow correctness

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Policy ALLOW | Storage operation fails | Decision ALLOW, outcome FAILED/UNKNOWN |
| Policy DENY | Export request | Không thực thi, audit denial |
| Request accepted | Async worker pending | Không ghi execution SUCCESS |
| DB rollback | Business transaction rollback | Không ghi committed success |
| DB success | Outbox same transaction | Event durable intent trước publish |
| Provider timeout | May have executed | UNKNOWN, reconcile |
| Duplicate publish | Ack lost | Idempotent sink/dedup |
| Out-of-order arrival | Event B arrives before A | Preserve causal refs/source order |
| Unregistered action | AOP annotation missing | Coverage test fails |
| Native SQL | Bypass JPA listeners | Domain/control-plane audit still captures |
| Scheduled job | Not HTTP request | Trusted workload audit works |
| Multiple recipients | Share to guest/named users | Correct audience scope ref |
| Label downgrade | Approved v3, content v4 | Re-evaluate; stale approval blocked |
| Deletion event | Only dispatched | Outcome not VERIFIED |
| Deletion verified | One target unresolved | Overall PARTIAL |
| Audit reader | Search/export case | Meta-audit without recursive explosion |

### 29.4. Durability và completeness

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Producer crash before commit | DB rollback | No false committed event |
| Producer crash after commit | Outbox pending | Publisher resumes |
| Queue unavailable | Audit-critical action | Correct deny/defer/durable buffer policy |
| Queue full | Flood of deny events | Critical audit protected, alert/backpressure |
| Collector restart | Events in durable queue | No unreported loss |
| Schema incompatible | Parser cannot read | Safe quarantine + coverage alert |
| DLQ retention | Quarantined event pending | Owner/TTL and protection |
| Consumer retry | Duplicate eventId | Persist once or logically dedup |
| Event missing | Sequence gap | Detection + reconcile |
| Unsampled trace | Trace dropped | Critical audit still present |
| Heartbeat passes | Specific route audit missing | Coverage test detects |
| Metrics zero | Collector disconnected | Coverage UNKNOWN, not zero events |
| WAN outage | Delayed ingestion | Distinguish occurredAt/observedAt |
| Business ledger differs | Privileged action no audit | Gap alert |
| Outbox publisher stuck | Backlog grows | SLO alert and runbook |

### 29.5. Integrity và access controls

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Producer tries DELETE | Audit table history | Permission denied |
| Audit viewer crosses tenant | Search query for another tenant | Deny and audit attempt |
| Admin modifies event | Checkpoint unchanged | Detect mismatch |
| Attacker recomputes chain | Independent checkpoint persists | Detect divergence |
| Signing key changed | Rotation at boundary | Historic signatures verify with key version |
| Signing key leaked | Integrity guarantee suspect | Incident, rotate and assess scope |
| Event omitted before hash | Producer bug | Independent coverage controls detect |
| Canonical serialization changed | Upgrade JSON library | Compatibility tests/checkpoints |
| Clock skew | Events order unusual | Correlation/sequence and drift monitoring |
| Restore old audit DB | Missing recent events | Reconcile authoritative checkpoint/source |
| Privileged audit export | Break-glass actor | Approval/TTL/meta-audit |
| Retention expiry | Archive segment with hold | Do not delete held records |
| Retention policy altered | Admin config change | Independent alert and approval |
| Storage ACL broadened | SIEM public access | Block/detect, incident response |
| Audit event replay | Archived restore | Preserve provenance, no duplicate alerts |

### 29.6. Positive tests

Security không chỉ đo bằng những tình huống bị chặn. Cần chứng minh:

- Học viên xem hồ sơ của chính mình vẫn thành công đúng quyền.
- Giảng viên có phân công xem lớp được phép.
- Data owner hạ nhãn tài liệu public-approved đúng workflow.
- Đối tác nhận aggregate approved theo purpose mà không thấy raw grades.
- Worker audit bị retry vẫn lưu event có integrity.
- Auditor có quyền mở case hợp lệ mà không xem case khác.
- Restore hệ thống vẫn giữ integrity/checkpoint trong scope.
- Retention expiry xử lý đúng segment không có hold.

### 29.7. Synthetic fixtures

```yaml
audit_acceptance_fixture:
  producer_ref: synthetic-learning-api
  tenant_ref: SYNTH-TENANT-07
  actors:
    - SYNTH-INSTRUCTOR-A
    - SYNTH-INSTRUCTOR-B
    - SYNTH-LEARNER-101
    - SYNTH-REPORTER-BOT
  assets:
    - ref: SYNTH-GRADES-C07
      classification: CONFIDENTIAL
    - ref: SYNTH-CATALOG-C07
      classification: PUBLIC_APPROVED
  checks:
    - authenticated_actor_verified
    - cross_tenant_export_denied
    - authorized_catalog_access_allowed
    - raw_credentials_absent
    - outbox_durable_after_restart
    - signature_checkpoint_verifies
    - tampered_event_fails_integrity
    - lost_event_gap_detected
    - unauthorized_audit_read_denied
    - retention_hold_blocks_expiry
```

Chỉ dùng dữ liệu synthetic và credentials giả trong tests; không copy password, API key hoặc học viên production vào CI artifacts để thử log redaction.

### 29.8. Test evidence phải trung thực

Một unit test xác nhận `auditWriter.emit()` được gọi không chứng minh event đã persist. Kết hợp:

1. Unit tests event schema/allowlist.
2. Integration tests transaction/outbox/broker/sink.
3. End-to-end test critical action và expected audit trail.
4. Negative tests for missing/duplicate/late/malformed events.
5. Security tests tenant/actor spoofing, query/export permissions.
6. Tamper/canonicalization/restore tests.
7. Post-deploy synthetic canary và monitoring coverage.

Không báo 100% audit completeness từ code coverage hoặc chỉ một happy-path test.

## 30. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “Log mọi request là có audit.” | Thiếu actor/resource/policy/outcome | Event taxonomy theo critical actions |
| “HTTP 200 nghĩa đã được phép.” | Có thể bỏ authorization | Ghi policy decision và actual outcome |
| “Client gửi actorRef là đáng tin.” | Có thể giả mạo | Trusted authentication/workload identity |
| “Ghi full request giúp điều tra tốt hơn.” | Có thể nhân bản PII, passwords và tokens | Allowlist + protected evidence refs |
| “Hash user ID đồng nghĩa anonymous.” | Stable identifier còn linkable | Phân loại metadata và hạn quyền |
| “Có trace ID là đủ.” | Trace bị sampling, không là actor authority | Audit riêng, trace chỉ correlation |
| “Một hash làm trail bất biến.” | Người sửa có thể tính lại hash | Independent checkpoints, keys, SoD |
| “Hash chain chứng minh không thiếu sự kiện.” | Event chưa tạo không có trong chain | Coverage reconciliation |
| “Kafka ack nghĩa là audit đã persist.” | Ack chỉ một giai đoạn | Phân biệt enqueue/persist/verify |
| “Outbox bảo đảm exactly once.” | Retries tạo duplicates | Idempotent sink + eventId |
| “Không thấy audit event là không có hành động.” | Có thể gap, outage hoặc bypass | Coverage UNKNOWN và independent checks |
| “Một timestamp quyết định thứ tự thật.” | Clock lệch/queue trễ | Sequence và causal refs |
| “JPA audit bao phủ mọi truy cập.” | Không ghi READ/EXPORT và paths ngoài JPA | Domain/control-plane audit |
| “Producer chỉ INSERT là WORM tuyệt đối.” | Admin/owner vẫn có quyền | Protected storage + checkpoints |
| “Audit không có PII vì đã che email.” | Opaque IDs/times vẫn linkable | Privacy/retention/least privilege |
| “Security được giữ logs mãi.” | Over-retention có rủi ro | Purpose-based retention/holds |
| “Mọi alert là hành vi tấn công.” | False positives/business events | Investigation theo evidence |
| “Đóng case là đã chứng minh không rò.” | Coverage và copies có thể thiếu | Scoped findings và limitations |

## 31. Câu hỏi thường gặp

**Q1. Audit trail khác application log?** Audit trail phục vụ giải trình actor/action/resource/policy/outcome với durability, integrity, access/retention controls. Debug logs có thể thiếu các yếu tố đó và không nên thay audit.

**Q2. Có cần log mọi HTTP request body?** Không. Raw bodies có thể chứa password, PII và tokens; chỉ ghi metadata có mục đích, bảo vệ evidence đặc biệt riêng.

**Q3. Có nên ghi denial?** Có với những action có ý nghĩa bảo mật, nhưng denied attempt không tự chứng minh một vụ tấn công hay dữ liệu đã được trả.

**Q4. Trace ID có phải identity?** Không. Trace ID chỉ liên kết xử lý và có thể do client/trace context tác động; actor identity phải đến từ verified authentication.

**Q5. SHA-256 event bảo đảm không sửa?** Hash có thể tính lại. Cần protected checkpoints, signing keys, SoD và đối soát missing events.

**Q6. HMAC user ID làm event anonymous?** Không tự động: digest ổn định còn linkable, chủ khóa có thể đối chiếu. Audit metadata vẫn cần classification/retention.

**Q7. Spring Data JPA auditing là đủ?** Không. CreatedBy/UpdatedBy có ích nhưng không bao phủ reads, denied requests, exports, policy decisions và cloud actions.

**Q8. Khi nào event được coi “đã lưu”?** Phải định nghĩa durability/ack boundary của authoritative audit store; queue ack không bằng sink persistence.

**Q9. Có nên fail closed khi audit sink unavailable?** Với privileged export/override có thể cần deny/defer hoặc durable buffer theo policy. Không dùng một mặc định cho tất cả actions mà không xem availability.

**Q10. Audit event bị duplicate là hai hành động?** Không chắc. Retry at-least-once tạo duplicate; dùng eventId/operationRef và business state để phân biệt.

**Q11. Timestamp đủ để xếp events?** Không: có clock skew và async queue. Cần sequence/correlation và phân biệt occurredAt/observedAt.

**Q12. Nếu audit không thấy export, có thể khẳng định không có export?** Chỉ được đánh giá theo coverage đã kiểm chứng; nếu gap, cần đối soát business/provider evidence và nêu UNKNOWN.

**Q13. Có cần ghi old/new classification?** Nên ghi theo contract cho change event, kèm asset version/actor/reviewer, nhưng không cần raw content.

**Q14. Signed URL có được ghi nguyên trong SIEM?** Tránh ghi bearer URLs và query signatures; dùng issuanceRef/scope/expiry có quyền.

**Q15. Audit data có cần retention và xóa?** Có. Xác định mục đích/luật/hợp đồng, holds và bản sao, tách metadata tối thiểu khỏi raw evidence.

**Q16. Vì sao cần audit việc truy cập audit?** Vì trail tiết lộ hành vi người dùng và thông tin điều tra; audit search/export và break-glass theo scope, tránh recursion.

**Q17. Chữ ký của collector chứng minh người dùng đã ký event?** Không. Nó chứng minh signer/key đã ký bytes, còn actor attribution cần identity provenance riêng.

**Q18. Xử lý khi event có PII/secret?** Ngăn nguồn ghi tiếp, hạn copies, rotate secrets nếu cần, xử lý theo retention/incident và thêm negative tests.

**Q19. Alert từ audit có là confirmed incident?** Không; cần điều tra, correlation, loại trừ false positives và đánh giá evidence.

**Q20. Có thể chứng minh không có rò dữ liệu từ audit một mình?** Không. Audit phụ thuộc scope, completeness, trust boundaries và retention; phải đối chiếu quyền thực và các nguồn độc lập khi phù hợp.

## 32. Bài tập vận dụng

Nền tảng học tập có Spring Boot, PostgreSQL, Redis, object storage, Kafka, SIEM, data warehouse và một đối tác nhận báo cáo aggregate. Dữ liệu gồm `learner_profiles`, `assessment_results`, `verification_documents`, `support_tickets` và `completion_reports`, với các nhãn `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED`.

### 32.1. Thiết kế event và dữ liệu

1. Phân biệt audit, application log, metric, trace và security alert.
2. Vẽ sơ đồ request → authorization → mutation → audit outbox → sink.
3. Thiết kế audit schema cho `DATA_ACCESS_DENIED`.
4. Thiết kế event cho `DATA_EXPORT_APPROVED` và `EXPORT_ARTIFACT_CREATED`.
5. Phân biệt actor, subject, tenant và on-behalf-of trong support workflow.
6. Giải thích vì sao client-supplied actorRef không đáng tin.
7. Thiết kế event thay nhãn CONFIDENTIAL → INTERNAL có old/new label.
8. Ghi verified actor, policy, purpose và outcome mà không lưu raw PII.
9. Liệt kê năm dữ liệu không nên ghi trong audit.
10. Thử log injection bằng chuỗi có newline, kiểm tra structured parser.
11. Giải thích vì sao hashed learner ID vẫn có thể là dữ liệu cá nhân.
12. Thiết kế schemaVersion và event contract cho batch export.
13. Thiết kế audit của named-partner share khác public-link issuance.
14. Thiết kế event cho deletion request, target execution và verification riêng.
15. Thiết kế audit cho người xem/export chính audit evidence.

### 32.2. Integrity, durability và phân tán

16. Mô tả hash chain và điều kiện checkpoint độc lập.
17. Giải thích vì sao hash chain không chứng minh events chưa từng được tạo.
18. Thiết kế key rotation cho signed checkpoints.
19. Thiết kế monitoring khi sequence bị thiếu.
20. Thiết kế transactional outbox cùng DB mutation.
21. Giải thích at-least-once và idempotency khi broker ack bị mất.
22. Tạo test producer crash sau DB commit nhưng trước publish.
23. Thiết kế failure policy khi audit sink không phục vụ RESTRICTED export.
24. Xây test queue backlog và DLQ chứa malformed events.
25. So sánh occurredAt với observedAt khi clock lệch.
26. Thiết kế correlation giữa requestRef, operationRef và eventId.
27. Giải thích tại sao OpenTelemetry sampling không đủ cho audit-critical events.
28. Tạo kiểm thử khi DB trigger/JPA listener bị bypass bởi native SQL.
29. Thiết kế restore rehearsal cho audit DB và integrity checkpoints.
30. Thiết kế cảnh báo khi nguồn dữ liệu có mutation nhưng audit stream thiếu.

### 32.3. Governance, điều tra và vận hành

31. Lập RACI cho producer, audit admin, reviewer, data owner và key custodian.
32. Thiết kế quyền query audit theo tenant và scope của case.
33. Thiết kế break-glass có approval/expiry/post-access review.
34. Đề xuất retention/disposition cho authentication, export và incident evidence.
35. Phân biệt raw evidence vault với audit metadata index.
36. Xử lý deletion request khi audit event còn subjectRef.
37. Thiết kế audit việc thay retention policy hoặc signing key.
38. Xây timeline điều tra “ai đã xuất bảng điểm C-07?”.
39. Phân biệt policy ALLOW, export CREATED, provider SUBMITTED, delivery VERIFIED.
40. Xác định những gì không được kết luận từ một HTTP 200.
41. Thiết kế dashboard với dropped events, lag, gaps, signature failures.
42. Phân biệt alert match với confirmed unauthorized access.
43. Thiết kế process khi một collector bị tắt 10 phút.
44. Lập kế hoạch xử lý nếu API token bị ghi vào SIEM.
45. Giải thích vì sao audit access qua support tickets cũng cần retention.

### 32.4. Mini-lab synthetic

1. Tạo hai actors giả `SYNTH-INSTRUCTOR-A` và `SYNTH-INSTRUCTOR-B`.
2. Tạo synthetic assets PUBLIC catalog và CONFIDENTIAL grades khác tenant.
3. Phát event cho một read hợp lệ và một read bị deny.
4. Ghi policy decision và execution outcome thành hai stages rõ ràng.
5. Kiểm tra JSON schema không chứa email/OTP/access token.
6. Ghi DB mutation cùng outbox, mô phỏng publisher restart và dedup.
7. Thay một event đã persist và kiểm tra integrity mismatch với checkpoint.
8. Bỏ một event ngay từ producer và chứng minh hash chain đơn độc không phát hiện, rồi dùng coverage test.
9. Thử một user tenant khác truy vấn trail và kỳ vọng DENY.
10. Mô phỏng sink outage, đánh dấu UNKNOWN coverage và kiểm tra recovery.
11. Thử retention expiry với một synthetic hold vẫn còn hiệu lực.
12. Xuất báo cáo điều tra chỉ có safe refs, findings và known limitations.

### 32.5. Tiêu chí chấm bài

Bài giải tốt phải **rõ semantics request/decision/outcome**, tách actor và subject, xây event schema được tin cậy, không ghi raw PII, có transactional/reliable capture và gap detection, integrity checkpoint có threat model, quyền xem theo case/tenant, retention/hold và kiểm thử positive/negative. Không ghi “audit complete” khi còn producer/collector coverage không xác định.

## 33. Rollout và vận hành liên tục

### 33.1. Triển khai theo mức rủi ro

Một lộ trình thực hành:

1. **Inventory:** Lập danh sách critical actions và tất cả entrypoints (HTTP, batch, admin console, Kafka, cloud).
2. **Data contract:** Thiết kế event types, required fields, forbidden fields, schema/version và owner.
3. **Trust:** Chứng minh actor/tenant/resource/purpose lấy từ trusted contexts.
4. **Durability:** Tích hợp outbox/durable queue/sink và idempotency ở chặng phù hợp.
5. **Privacy:** Áp allowlist, redact tại source, kiểm tra SIEM/alerts/exports.
6. **Integrity:** Bảo vệ write permissions, key/checkpoint, chống sửa/xóa theo threat model.
7. **Controls:** RBAC/ABAC, tenant isolation, case access, retention và holds.
8. **Testing:** Negative/positive end-to-end, gap/replay/restore/forgery tests.
9. **Pilot:** Đo event volume, lag, completeness, false-positive alerts và privacy overhead.
10. **Operate:** Theo dõi drift, sign-off, runbook, periodic review và incident escalation.

Không đánh dấu rollout thành công chỉ vì sink chứa dữ liệu. **Phải chứng minh mỗi critical action phát audit event đúng contract và những trường không được phép không xuất hiện.**

### 33.2. Quality gates khi thay đổi code

Một pull request thêm `ExportLearnerGrades` nên kiểm tra:

- Resource/action classification và business purpose.
- Policy invocation và event taxonomy.
- Safe event schema, không raw DTO/logging.
- Denied/success/failure/unknown branches.
- DB commit và outbox atomicity khi dùng cùng transaction.
- Producer identities và tenant boundary.
- Retry/idempotency, audit queue behavior.
- Test gọi entrypoints khác ngoài controller.
- Performance/backpressure và protected evidence access.

### 33.3. Khi thêm cloud/SaaS provider

Không tự giả định provider logs tương đương application audit. Xác định:

- Control-plane events provider hỗ trợ.
- Actor attribution ở resource actions.
- Delivery/retention/availability.
- Scope, IAM và granularity của audit data.
- Các thao tác không được provider log.
- Khả năng export tới sink bảo vệ.
- Những giới hạn khi cần khôi phục/đối soát.

### 33.4. Chế độ degraded

Nếu sink bị outage:

- Biết critical actions nào phải deny/defer/queue theo policy.
- Ghi coverage windows và trách nhiệm owner.
- Không để in-memory buffer im lặng tràn.
- Không ghi raw payload ra debug console để “lưu tạm”.
- Đối soát từ durable source sau phục hồi.
- Chỉ kết luận verified khi bằng chứng đủ scope.

### 33.5. Chu kỳ review

| Trigger | Cần xem lại |
| --- | --- |
| Thêm field/entity nhạy cảm | Event schema và privacy allowlist |
| Thay classification/purpose | Data category audit/retention |
| Thay identity provider | Actor/delegation provenance |
| Nâng cấp Spring Security/SDK | Authentication listener/AOP coverage |
| Thay broker/SIEM | Delivery/ack semantics và data retention |
| Thay storage/key management | Integrity, restore, key availability |
| Thay export/partner integration | Recipient/delivery evidence coverage |
| Incident/postmortem | Missing events, false attribution, PII exposure |

Một thành phần audit không phải “cài một lần rồi không cần bảo trì”; data flows thay đổi liên tục và chính audit có thể trở thành nguồn rủi ro nếu không được quản trị.

## 34. Checklist triển khai Audit trail

### A. Purpose, coverage và event contracts

- [ ] Đã xác định critical actions theo data classification, purpose và risk.
- [ ] Có event taxonomy và owner cho authn, authz, classification, masking, sharing, export, deletion, audit access.
- [ ] Đã kiểm kê HTTP, scheduled jobs, admin operations, native SQL, storage/cloud APIs và external connectors.
- [ ] Event contract định nghĩa request, decision, execution, delivery và verification rõ.
- [ ] Có các trường actor, resource, tenant, action, time, policy/decision/outcome ở nơi cần.
- [ ] Có schemaVersion và semantic compatibility strategy.
- [ ] Có expected coverage và đối soát missing/late events.
- [ ] Không coi trace sampling hoặc HTTP access logs là toàn bộ audit-critical trail.
- [ ] Có phân biệt coverage UNKNOWN với zero events.

### B. Identity, authorization và scope

- [ ] Actor identity lấy từ verified authn/workload context, không tin header/body tùy ý.
- [ ] Phân biệt actor, subject, delegated on-behalf-of và service account.
- [ ] Tenant/resourceRef/classification lấy từ nguồn trusted.
- [ ] Có policy decision theo actor/action/resource/purpose.
- [ ] Có kiểm tra BOLA/IDOR, other-tenant access và failed authorization.
- [ ] Có audit cho classification downgrade, public share, DLP override, privileged role grant.
- [ ] Có actual outcome/verification, không kết luận từ ALLOW alone.

### C. Data minimization và privacy

- [ ] Event fields theo allowlist, không serialize raw request/response/DTO/entity.
- [ ] Không log passwords, OTPs, tokens, private keys hoặc signed URLs.
- [ ] Không lưu raw student grades, chứng từ, free-text notes và email nếu không cần.
- [ ] Error logging dùng reason codes, không dump SQL bind values.
- [ ] Audit refs, IP/time/tenant IDs được phân loại và có retention phù hợp.
- [ ] Không đưa PII vào OpenTelemetry baggage, spans hoặc high-cardinality metric tags.
- [ ] Evidence raw có kho quyền riêng và justification, không trộn vào SIEM.
- [ ] Alerts/tickets/exports không copy matched secrets hoặc raw payload.
- [ ] Có negative tests cho redaction, nested JSON, files và exception paths.

### D. Delivery, completeness và integrity

- [ ] Có durable audit strategy cho mọi critical action (outbox/queue hoặc tương đương).
- [ ] Đã kiểm tra DB commit vs event persistence và retry/rollback.
- [ ] Có eventId, operationRef, deduplication/idempotency.
- [ ] Đã quy định producer/collector/sink acknowledgment boundaries.
- [ ] Có backpressure, queue lag, DLQ/quarantine và schema errors monitoring.
- [ ] Có fail/defer/buffer policy khi sink unavailable theo risk tier.
- [ ] Có kiểm chứng độc lập để phát hiện missing events trước khi hash.
- [ ] Có append-only permissions, privileged access monitoring và SoD.
- [ ] Có tamper evidence/checkpoints/key management theo threat model.
- [ ] Đã kiểm thử canonicalization, event modification, deletion, replay và key rotation.
- [ ] Có time sync, occurredAt/observedAt, stream ordering và correlation.
- [ ] Không tự tuyên bố hash chain bảo đảm completeness/non-repudiation tuyệt đối.

### E. Storage, access, retention và evidence

- [ ] Producer không có quyền sửa/xóa audit history.
- [ ] Audit readers có quyền theo role/case/tenant và break-glass có time limit.
- [ ] Truy cập/export audit evidence cũng có meta-audit phù hợp.
- [ ] Audit store, archive, SIEM và backups có IAM/encryption/retention.
- [ ] Có policy xử lý deletion requests/holds trên audit metadata.
- [ ] Có kiểm tra bản sao trong alerts, tickets, dashboards, exports, backups.
- [ ] Có procedure expire partitions/segments mà không phá hold hoặc integrity chain.
- [ ] Có restore rehearsal/checkpoint reconciliation.
- [ ] Incident evidence có chain-of-custody và scope, không nhân bản raw không cần.
- [ ] Không dùng audit cho marketing/profiling ngoài approved purpose.

### F. Kiểm thử và vận hành

- [ ] Có unit tests event schema, unsafe field rejection và normalized errors.
- [ ] Có integration tests transaction/outbox/broker/sink.
- [ ] Có end-to-end tests cho các privileged action ở cả allow/deny/fail branches.
- [ ] Có test spoof actor/tenant, permission escalation và audit query isolation.
- [ ] Có test queue outage, event duplicate, late arrival và missing event.
- [ ] Có test tamper/independent checkpoint/restore integrity.
- [ ] Có test AOP/JPA/native SQL/batch paths không bỏ audit.
- [ ] Có synthetic canary và metrics coverage/lag/drop/gap.
- [ ] Có incident runbook cho audit gap, PII leak, signing key compromise.
- [ ] Có owner, escalation và lịch review sau thay provider/data flow/policy.
- [ ] Kết luận điều tra nêu rõ **bằng chứng hiện có, khoảng thiếu và những gì chưa thể xác nhận**.

## 35. Ghi nhớ

**Audit trail không phải “log càng nhiều càng tốt”, mà là hệ thống bằng chứng giúp xác minh ai đã yêu cầu, được phép hay bị từ chối, đã thực thi và quan sát được điều gì trên loại dữ liệu nào, ở phạm vi nào.** Audit phải có trusted identity/resource/purpose context, event schemas tối thiểu, durability, integrity protection, least privilege và retention — đồng thời không biến quyền truy vết thành lý do giữ raw personal data hay secrets vô hạn.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, một chuỗi thiết kế đáng nhớ là: **kiểm kê dữ liệu và hành động nhạy cảm → xác định audit purpose và event taxonomy → kiểm tra actor/tenant/resource từ nguồn tin cậy → tách decision, execution và verification → chỉ ghi safe metadata theo schema version → bảo đảm durable delivery và phát hiện missing events → bảo vệ bằng append-only/SoD/checkpoints và independent checks → phân quyền xem và quản trị retention/holds → điều tra có chứng cứ, nêu rõ gaps và giới hạn → kiểm thử lại khi data flows thay đổi**.

Thành công không đo bằng số gigabyte logs hoặc số alert càng cao, mà bằng **khả năng trả lời đúng câu hỏi quan trọng, không bỏ sót các hành động bắt buộc trong phạm vi được bảo đảm, phát hiện sự sửa/mất bằng chứng và giảm tối đa việc audit tạo thêm dữ liệu nhạy cảm không cần thiết**.

**Tài liệu tham khảo định hướng:** OWASP Logging Cheat Sheet, Authorization Cheat Sheet và các nguyên tắc Data Protection; NIST SP 800-53 (audit and accountability, access controls, system integrity), NIST Privacy Framework; tài liệu OpenTelemetry về logs/traces/context propagation; tài liệu PostgreSQL về transaction/MVCC/role permissions, Spring Security/Spring Boot/Spring Data Auditing và các hệ thống broker/SIEM/object storage đang triển khai. Các ví dụ JSON, YAML, SQL, Java, Mermaid, synthetic IDs và giả định policy trong bài **chỉ phục vụ học tập**, chưa phải cấu hình production hay bằng chứng tuân thủ. Cần kiểm tra phiên bản sản phẩm, semantics ack/retention, luật/hợp đồng, threat model và quyền thực tế trước khi triển khai.
