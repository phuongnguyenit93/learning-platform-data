# Lifecycle evidence

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **lifecycle evidence** (bằng chứng vòng đời dữ liệu): tập bản ghi, dấu vết, kết quả kiểm chứng và quyết định có nguồn gốc rõ ràng giúp chứng minh dữ liệu được quản trị **từ lúc được tiếp nhận đến khi hết mục đích, bị hạn chế, chuyển giao, lưu giữ hoặc xóa**.
- Phân biệt **policy/intention, request, decision, execution, verification, acknowledgment và attestation**; không nhầm “đã gửi lệnh” với “đã hoàn thành ở mọi nơi”.
- Xây dựng **evidence map** cho các giai đoạn inventory, classification, labeling, collection, purpose, access, transformation, sharing, retention, archive, correction, deletion và backup restore.
- Thiết kế **schema bằng chứng tối thiểu** gồm asset, owner, tenant, activity, purpose, classification, policy version, action, actor, source version, scope, timestamps, outcome và tham chiếu kiểm chứng.
- Giải thích **provenance, lineage, correlation, chain of custody, integrity, tamper evidence, clock skew, sequence, key rotation và giới hạn của chữ ký số/hash** trong việc tạo chứng cứ đáng tin.
- Phân biệt bằng chứng **hệ thống tự khai** với bằng chứng được **kiểm độc lập**, bằng chứng primary với bằng chứng downstream/processor và xác nhận online với **backup pending**.
- Tổ chức **metadata audit an toàn** để không tạo thêm kho PII, credential, OCR text, raw request/response, AI prompt hoặc nội dung vốn đang cần xóa.
- Xây dựng **evidence requirements theo risk và processing purpose**, phân quyền đọc/xuất bằng chứng, retention độc lập và quy trình legal hold phù hợp.
- Thiết kế **state machine, policy YAML, JSON Schema, event ví dụ, SQL và pseudocode**, kiểm thử end-to-end bằng synthetic canary.
- Xác định **evidence gaps** và báo cáo một cách trung thực khi thiếu chứng cứ, có bản sao chưa kiểm tra, hệ thống offline hoặc processor chưa phản hồi.

Bài thuộc chương **Data lifecycle** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun tập trung phân loại và tối thiểu hóa dữ liệu thông qua kiểm kê, gắn nhãn nhạy cảm, xác định mục đích/phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử. **Lifecycle evidence** là cầu nối giữa **chính sách trên giấy** và **điều có thể kiểm chứng trong hệ thống**: tổ chức cần biết không chỉ “chính sách nói gì”, mà còn “hệ thống đã làm gì với những loại dữ liệu cụ thể, khi nào, dưới quyền nào, với kết quả và giới hạn nào”.

## 1. Lifecycle evidence là gì?

**Lifecycle evidence** là tập thông tin có thể truy nguyên về một hoạt động quản trị dữ liệu, gồm **căn cứ quyết định, hành động được yêu cầu, kết quả thực thi, đối tượng chịu ảnh hưởng, bằng chứng xác minh và trạng thái các bản sao**. Nó hỗ trợ kiểm toán, điều tra, quyền của chủ thể dữ liệu, vận hành retention và chứng minh việc thực hiện các kiểm soát được duyệt.

Một báo cáo có thể ghi:

```text
Policy: Xóa tài liệu tạm khi không còn mục đích.
Status: Done.
```

Hai câu trên **chưa đủ để chứng minh** cụ thể. Cần biết:

- Chính sách **phiên bản nào**, có hiệu lực từ lúc nào?
- Tài sản và **tenant/source revision** nào?
- Trigger retention hoặc request nào làm phát sinh quyết định?
- Có kiểm tra hold và các nghĩa vụ giữ hay chưa?
- Hệ thống nào đã nhận lệnh, hệ thống nào đã thực thi?
- “Done” có nghĩa xóa primary, không còn truy cập online, hay mọi bản sao đã được đối soát?
- Cache, replica, object version, report, RAG và vendor có trạng thái gì?
- Ai hoặc cơ chế nào **xác minh kết quả**, bằng phương pháp nào?
- Những phần nào còn chờ, không quan sát được hoặc nằm ngoài phạm vi?
- Bằng chứng nằm đâu, ai được quyền xem và giữ bao lâu?

### Ví dụ bằng chứng tốt hơn

```json
{
  "eventType": "data_deletion_verification",
  "evidenceRef": "EVID-EXAMPLE-104",
  "requestRef": "DEL-EXAMPLE-104",
  "assetRef": "DOC-EXAMPLE-104",
  "tenantRef": "TENANT-EXAMPLE-A",
  "policyRef": "RETENTION-ID-DOC-V2",
  "sourceRevision": 17,
  "primaryState": "VERIFIED",
  "searchState": "VERIFIED",
  "processorState": "ACK_PENDING",
  "backupState": "CONTROLLED_PENDING_EXPIRY",
  "overallState": "DOWNSTREAM_RECONCILING"
}
```

Tất cả định danh trong ví dụ là **giả lập**. Event không chứa ảnh, OCR text hay số định danh gốc. Nó cũng **không khẳng định mọi bản đã bị xóa** khi vendor và backup còn pending.

## 2. Bằng chứng khác với lời khẳng định

Không phải mọi log, dashboard hay email đều có cùng giá trị chứng minh.

| Loại | Ví dụ | Chứng minh được gì? |
| --- | --- | --- |
| **Intent/policy** | `retention=...` trong YAML đã duyệt | Chính sách dự kiến, chưa chứng minh thực thi |
| **Request** | API nhận `DELETE`, status 202 | Có yêu cầu được chấp nhận, chưa chắc đã xóa |
| **Decision** | PDP trả `ALLOW`, có policy version | Quy tắc đã ra quyết định với scope được ghi |
| **Execution record** | Worker ghi thao tác delete một target | Một hành động được thực hiện, cần xét độ tin cậy |
| **System response** | Storage API báo success | Hệ thống trả kết quả theo ngữ nghĩa API; không phải mọi copy |
| **Verification** | Đối chiếu record/version, kiểm endpoint | Một điều kiện cụ thể đã được kiểm tra tại thời điểm nhất định |
| **Recipient acknowledgment** | Processor xác nhận hoàn thành primary | Phạm vi được processor xác nhận, không tự bao phủ subprocessor |
| **Reconciliation report** | Primary/derived/backup/processor matrix | Bản đồ trạng thái và các phần chờ |
| **Independent test** | Synthetic canary kiểm mọi sink đã khai báo | Kiểm soát hoạt động trong scenario đã test |
| **Attestation** | Người có thẩm quyền ký kết luận dựa trên bộ hồ sơ | Lời xác nhận có trách nhiệm, không làm chứng cứ nền thành tuyệt đối |

Một log `deleteSuccess=true` do chính service xóa ghi ra là **tín hiệu hữu ích**, nhưng nếu service ghi trước khi transaction commit hoặc chưa kiểm object versions thì tuyên bố đó quá rộng.

### Mô hình năm câu hỏi

Khi đọc một bằng chứng, hỏi: **Ai/nguồn nào nói? Nói về phạm vi nào? Dựa vào quan sát gì? Ở thời điểm nào? Không bao phủ điều gì?**

## 3. Bằng chứng phải gắn với vòng đời, không chỉ lúc xóa

```mermaid
flowchart TD
  INV["Inventory: xác định asset và lineage"] --> CLASS["Classification và label"]
  CLASS --> COL["Collection/ingestion theo purpose"]
  COL --> PROC["Processing và transformation"]
  PROC --> ACCESS["Access, use và restriction"]
  ACCESS --> SHARE["Sharing/egress/processor"]
  SHARE --> RET["Retention, archive và holds"]
  RET --> FIX["Correction, review, reclassification"]
  FIX --> DEL["Deletion/expiry/crypto erasure"]
  DEL --> RECON["Backup, restore và copy reconciliation"]
  INV -. "Evidence refs + policy version" .-> EV["Lifecycle evidence registry"]
  COL -. "Decision/execution" .-> EV
  ACCESS -. "Authz outcomes" .-> EV
  SHARE -. "Recipient/field contract" .-> EV
  RET -. "Trigger/hold" .-> EV
  DEL -. "Per-target verification" .-> EV
  RECON -. "Pending/closed with scope" .-> EV
```

Ở mỗi giai đoạn phải có **đủ dấu vết cho mục đích cần kiểm**, nhưng không cần biến registry thành bản sao đầy đủ của payload.

| Giai đoạn | Câu hỏi kiểm chứng | Evidence phù hợp |
| --- | --- | --- |
| Inventory | Dữ liệu tồn tại ở đâu? | Asset registry, owner, source refs, dependency inventory |
| Classification | Vì sao gắn nhãn này? | Label decision, rule/version, reviewer, effective time |
| Collection | Thu đúng field và mục đích chưa? | Approved field contract, validation outcome, source/purpose refs |
| Processing | Dữ liệu được biến đổi để làm gì? | Processing activity, code/policy version, input/output asset refs |
| Access | Ai được truy cập trong scope nào? | Subject/action/tenant/resource decision, entitlement version |
| Masking | Output có đúng trường và độ che không? | Mask policy, output schema version, canary/test result |
| Sharing | Đã gửi gì tới ai? | Recipient contract, field set, delivery status, acknowledgment |
| Retention | Tại sao còn giữ? | Trigger basis, expiry/hold decision, review metadata |
| Correction | Phiên bản nào được sửa? | Source/derived revision, notification/invalidation outcome |
| Deletion | Các target đã xử lý thế nào? | Manifest, per-target state, verifier evidence |
| Backup/restore | Dữ liệu đã xóa có thể hồi sinh không? | Restore gate results, deletion ledger reconciliation |
| Incident | Chứng cứ nào hỗ trợ đánh giá tác động? | Incident scope, access restrictions, chain of custody, unresolved items |

Không nhất thiết tạo một event cho **mỗi lần đọc cột không nhạy cảm**. Mức chi tiết phải tương xứng rủi ro, nghĩa vụ và năng lực vận hành. Một hệ log quá nhiều raw data cũng có thể **vi phạm chính sách tối thiểu hóa**.

## 4. Evidence requirements bắt đầu từ mục đích và nghĩa vụ

Không nên thu thập bằng chứng chỉ để “có thật nhiều log”. Cần xác định **câu hỏi sẽ phải trả lời**.

Ví dụ:

- Ai phê duyệt quyền xuất dữ liệu restricted?
- Có quyền theo case assignment và tenant ở thời điểm gửi không?
- Một yêu cầu xóa đã được đánh giá theo retention và hold nào?
- Source document đã được loại khỏi tìm kiếm và retrieval chưa?
- Bản sao ở vendor đã được gửi yêu cầu xử lý hay đã xác nhận hoàn thành?
- Backup restore có áp current deletion decisions trước serving không?
- Có thiếu evidence từ một service hay giai đoạn không?
- Một incident lộ token có ảnh hưởng bao nhiêu sink và recipient?
- Một field mới có được thêm vào output contract mà không qua review không?
- Dữ liệu test đã được sinh synthetic thay vì trích production ngoài purpose chưa?

### Evidence requirement ví dụ

```yaml
evidence_requirement:
  id: EVIDREQ-IDENTITY-EXPORT-V1
  state: DRAFT_FOR_REVIEW
  question: Was restricted data transferred to an approved recipient
  processing_activity_ref: ACT-IDENTITY-VERIFICATION
  data_owner_role: identity-data-owner
  scope:
    asset_classification: RESTRICTED
    actions: [external_api_transfer, bulk_export]
  minimum_fields:
    - actor_ref
    - tenant_ref
    - asset_ref
    - purpose_ref
    - policy_ref
    - policy_version
    - recipient_contract_ref
    - allowed_field_set_ref
    - execution_outcome
    - verification_ref
  prohibited_fields:
    - raw_identity_image
    - raw_ocr_text
    - authentication_secret
    - full_request_body
  retention_policy_ref: LIFECYCLE-EVIDENCE-RETENTION
  reviewer_role: privacy-and-security
  approval_ref: null
```

Cấu hình này **chưa được duyệt và không tự chạy trong ứng dụng**; nó chỉ mô tả yêu cầu bằng chứng. Phải có enforcement/test thực tế và hệ thống lưu phù hợp.

## 5. Ba lớp bằng chứng: quyết định, thực thi, kiểm chứng

Một thiết kế nên tách ít nhất ba lớp.

### Lớp A — Decision evidence

Ghi chính sách được áp:

- `policy_ref`, `policy_version`.
- Classification, label/source version.
- Authenticated actor/workload identity và role/relationship.
- Tenant/resource/action/purpose.
- Recipient và device posture nếu có ý nghĩa.
- `ALLOW`, `DENY`, `REVIEW_REQUIRED` hoặc hold decision.
- Các obligations: masking, field projection, expiry, approval.

Một quyết định `ALLOW` chưa chứng minh người dùng đã nhận dữ liệu hoặc task đã hoàn tất.

### Lớp B — Execution evidence

Ghi hệ thực thi đã cố làm gì:

- Job/event/request reference.
- Target/service và operation code.
- Thời điểm bắt đầu, transaction/outbox reference.
- Response category, retry, lỗi, partial state.
- Source revision, expected manifest, count của đúng scope nếu phù hợp.
- Trạng thái delivery `SENT`/`DELIVERED` theo ngữ nghĩa.

Một execution event thành công chưa chứng minh không còn bản sao khác.

### Lớp C — Verification evidence

Ghi kiểm chứng tại đúng boundary:

- Checker identity/version, method và target scope.
- Truy vấn/kiểm tra nào được thực hiện mà không lộ raw data.
- Quan sát tại thời điểm nào, sequence/revision tương ứng.
- Pass/fail/unknown; pending/exception.
- Evidence artifact ref, checksum/signature/integrity metadata nếu áp dụng.
- Những target chưa được kiểm và lý do.

**Không gộp ba lớp thành một field `done=true`.** Các hệ thống bất đồng bộ, nhất là vendor và backup, cần trạng thái độc lập.

## 6. Bản đồ evidence theo tài sản và bên nhận

Một deletion hoặc data-sharing case cần biết **bằng chứng nằm ở hệ nào**, không chỉ ở service chính.

```mermaid
flowchart LR
  APP["Ứng dụng nguồn"] --> DB["DB primary + replica"]
  APP --> OBJ["Object store + versions"]
  APP --> CACHE["Cache, index, BI"]
  APP --> EVT["Queues, CDC, DLQ"]
  APP --> OBS["Logs, traces, APM"]
  APP --> AI["OCR, RAG, prompt/cache"]
  APP --> VENDOR["External processors"]
  DB --> BAK["Backup/restore"]
  OBJ --> BAK
  DB -. "Target evidence" .-> REG["Evidence registry"]
  OBJ -. "Version evidence" .-> REG
  CACHE -. "Invalidation check" .-> REG
  EVT -. "Replay/tombstone state" .-> REG
  OBS -. "Audit metadata" .-> REG
  AI -. "Source-lineage check" .-> REG
  VENDOR -. "ACK + contract scope" .-> REG
  BAK -. "Expiry + restore gate" .-> REG
```

### Scope matrix mẫu

| Target | Trạng thái cần có | Evidence cụ thể |
| --- | --- | --- |
| Primary DB | `PRIMARY_VERIFIED` | Scoped query/transaction outcome và verifier |
| Replica | `REPLICA_APPLIED` hoặc `PENDING` | Replay/replication state, quyền read |
| Object versions | `ELIGIBLE_VERSIONS_HANDLED` | Version IDs/lock exceptions theo scope |
| Cache/search | `INVALIDATED_VERIFIED` | Search/cache check theo source revision |
| Warehouse/BI | `DERIVED_SCOPE_RECONCILED` | Asset lineage và output version |
| Event/CDC/DLQ | `REPLAY_SAFE` hoặc `PENDING` | Tombstone/retention/consumer watermarks |
| APM/log | `RESTRICTED/RECONCILED` | Log retention, raw findings, vendor scope |
| OCR/RAG | `DERIVED_RECONCILED` | Image/text/chunk/vector references |
| External processor | `ACK_PENDING`/`VERIFIED_BY_CONTRACT` | Recipient-specific evidence |
| Backup | `CONTROLLED_PENDING_EXPIRY` | Policy, snapshot window, restore gate |
| Recipient download | `OFFLINE_COPY_UNVERIFIED` nếu có | Revoke online khác delete offline |

Đây là **ví dụ về taxonomy**, không phải chuẩn độc quyền cho mọi nền tảng. Chính sách cần định nghĩa chính xác trạng thái `verified` và điều kiện đóng theo từng target.

## 7. Thiết kế lifecycle evidence registry

Một evidence registry có thể tập trung **metadata và liên kết tới chứng cứ hạn chế**, không cần lưu lại nội dung business.

### Các nhóm field

**Identity và correlation:**

- `evidence_id` duy nhất.
- `event_type`, `schema_version`.
- `request_ref` / `job_ref` / `correlation_ref`.
- `source_system_ref` / `producer_version`.
- `asset_ref`, `tenant_ref`, `source_revision` (đã phân loại và hạn chế).
- `processing_activity_ref` / `purpose_ref`.

**Decision context:**

- `policy_ref` / `policy_version` / `effective_at`.
- `classification_ref`, `label_version`.
- `actor_ref`, `action`, `recipient_ref`.
- `authorization_decision_ref`, `approval_ref`, `hold_review_ref`.

**Execution/verification:**

- `target_ref` / `operation_code`.
- `requested_at`, `decided_at`, `executed_at`, `verified_at`.
- `decision`, `execution_state`, `verification_state`.
- `verification_method_ref`, `verifier_ref`.
- `exception_code` và `retry_state`.
- `outstanding_target_refs`, `reconciliation_ref`.

**Governance:**

- `retention_policy_ref` cho evidence.
- `integrity_record_ref`.
- `access_scope` và owner.
- `redaction_policy_version`.
- `correction/supersession_ref` nếu bản ghi trước sai.

### Tránh tạo một định danh vĩnh viễn ngoài mục đích

`asset_ref`, `actor_ref` và `correlation_ref` vẫn có thể nối tới người thật. Registry phải có **need-to-know và retention riêng**. Không ghi email/số điện thoại/giấy tờ chỉ để tiện tìm log.

## 8. Evidence event JSON tối thiểu

```json
{
  "schemaVersion": 1,
  "eventType": "data_lifecycle_decision",
  "evidenceRef": "EVID-EXAMPLE-001",
  "recordedAt": "2026-11-30T09:45:00+07:00",
  "sourceSystemRef": "CASE-PLATFORM",
  "tenantRef": "TENANT-EXAMPLE-A",
  "assetRef": "DOC-EXAMPLE-104",
  "sourceRevision": 17,
  "processingActivityRef": "ACT-VERIFY-CASE",
  "policyRef": "RETENTION-ID-DOC-V2",
  "policyVersion": 2,
  "classificationRef": "RESTRICTED-IDENTITY",
  "action": "evaluate_deletion",
  "decision": "ELIGIBLE",
  "reasonCode": "RETENTION_DUE",
  "holdCheckRef": "HOLD-CHECK-EXAMPLE-104",
  "executionState": "NOT_STARTED",
  "verificationState": "NOT_ASSESSED"
}
```

Điều được chứng minh ở đây là **một decision event đã được ghi** với các thuộc tính được khai báo. `ELIGIBLE` **không chứng minh việc xóa đã xảy ra**; `NOT_ASSESSED` càng không được trình bày thành kiểm chứng đã đạt.

### Field phải có semantics rõ

- `recordedAt` là thời điểm **hệ evidence nhận/ghi** hay **producer xảy ra sự kiện**? Phải tách khi cần.
- `sourceRevision` là revision của asset hay revision của processing job? Không nhập nhằng.
- `decision` do engine nào tạo và policy đã load thành công chưa?
- `verificationState` có phương pháp và đối tượng kiểm tương ứng không?
- `reasonCode` là một enum được quản lý, không phải raw exception text.

**Structured JSON không tự an toàn.** Nếu thêm `payload: fullCustomerProfile` thì hệ evidence lại trở thành kho raw data.

## 9. JSON Schema: chặn field tùy ý

Một contract có thể ngăn producer đính kèm raw object ngoài dự kiến.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "LifecycleDecisionEvidenceV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "eventType",
    "evidenceRef",
    "recordedAt",
    "sourceSystemRef",
    "tenantRef",
    "assetRef",
    "policyRef",
    "policyVersion",
    "action",
    "decision",
    "verificationState"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventType": {"const": "data_lifecycle_decision"},
    "evidenceRef": {"type": "string", "maxLength": 64},
    "recordedAt": {"type": "string", "format": "date-time"},
    "sourceSystemRef": {"type": "string", "maxLength": 64},
    "tenantRef": {"type": "string", "maxLength": 64},
    "assetRef": {"type": "string", "maxLength": 64},
    "sourceRevision": {"type": "integer", "minimum": 0},
    "processingActivityRef": {"type": "string", "maxLength": 64},
    "policyRef": {"type": "string", "maxLength": 64},
    "policyVersion": {"type": "integer", "minimum": 1},
    "classificationRef": {"type": "string", "maxLength": 64},
    "action": {"enum": ["evaluate_deletion", "evaluate_retention"]},
    "decision": {"enum": ["ELIGIBLE", "HOLD_REVIEW", "NOT_ELIGIBLE"]},
    "reasonCode": {"type": "string", "maxLength": 64},
    "holdCheckRef": {"type": "string", "maxLength": 64},
    "executionState": {"enum": ["NOT_STARTED", "REQUESTED", "EXECUTING"]},
    "verificationState": {"enum": ["NOT_ASSESSED", "PENDING", "VERIFIED", "FAILED"]}
  }
}
```

**Giới hạn:** `additionalProperties: false` có tác dụng khi validator được chạy, không tự kiểm actor/tenant/asset references có hợp lệ hoặc có PII trá hình. `format: date-time` của JSON Schema draft 2020-12 có thể được xử lý khác nhau tùy validator/config; cần test validation thực được chọn. Schema này chỉ dành cho **decision evidence**, không gộp mọi event type vào một object khổng lồ chứa nhiều field tùy ý.

### Khi schema validation thất bại

Không ghi `logger.error("invalid evidence={}", eventRaw)`. Chỉ ghi **event type, schema version, producer ref, policy ref, loại lỗi/field name đã giới hạn**, không dump rejected payload. Field names có thể do client kiểm soát nên cũng cần giới hạn ký tự và độ dài.

## 10. Độ tin cậy của nguồn chứng cứ

Một event có thể chính xác về cú pháp nhưng đến từ producer không đáng tin.

### Những câu hỏi quan trọng

1. Producer được xác thực bằng workload identity hay chỉ truyền `source="trusted"` từ request?
2. Có quyền tạo event loại đó cho asset/tenant cụ thể không?
3. Event được tạo trước hay sau transaction commit?
4. Có durable outbox để tránh mất event khi service crash không?
5. Có hai service cùng nói “xóa thành công” nhưng khác source revision không?
6. Event bị duplicate, đến trễ hoặc đảo thứ tự sẽ được xử lý ra sao?
7. Có thể sửa/xóa event sau khi ghi không? Ai được phép?
8. Dữ liệu thời gian dựa vào đồng hồ nào? Có độ lệch không?
9. Nếu producer tự kiểm chứng mình, có nguồn độc lập để đối soát rủi ro cao không?
10. Registry có phân biệt event từ production, staging và synthetic test không?

### Trust levels minh họa

| Mức | Ví dụ | Cần hạn chế kết luận |
| --- | --- | --- |
| **Self-reported** | Service phát `SUCCESS` | Chỉ là khai báo của service |
| **Authenticated execution** | Event từ workload identity + outbox commit | Có nguồn gốc tốt hơn, còn cần ngữ nghĩa |
| **Target-observed** | Target storage/API xác nhận xử lý đúng asset version | Phạm vi target cụ thể |
| **Independently verified** | Checker khác xác nhận invariant theo cách được duyệt | Có thêm độc lập, vẫn có giới hạn kiểm tra |
| **Contractual attestation** | Processor ký xác nhận/biên bản theo scope | Chứng cứ từ bên nhận, không phải quan sát nội bộ trực tiếp |
| **Reconciled** | Mọi target bắt buộc có outcome và ngoại lệ | Có thể đóng với scope theo policy; không tự tuyên bố tuyệt đối |

Không lấy **mức tin cậy cao hơn** làm lý do bỏ giới hạn phạm vi. Chữ ký số của một câu “đã xóa mọi nơi” chỉ giúp xác minh ai ký/tính toàn vẹn của câu đó, không làm nội dung câu trở thành đúng.

## 11. Provenance và data lineage

**Provenance** trả lời bằng chứng **được tạo bởi ai, khi nào, từ hệ/căn cứ nào và đã trải qua những biến đổi gì**.

**Data lineage** trả lời dữ liệu **từ nguồn nào, được chuyển hóa và tạo những asset/bản sao nào**, giúp tìm nơi cần bằng chứng.

Ví dụ:

```text
DOC-EXAMPLE-104 (source revision 17)
  -> OCR-EXAMPLE-104 (OCR parser version 4)
  -> CHUNKSET-EXAMPLE-104 (splitter version 2)
  -> VECTOR-INDEX-EXAMPLE-104 (index generation 8)
  -> SUPPORT-STATUS-EXAMPLE-104 (workflow version 3)
  -> EXPORT-EXAMPLE-104 (recipient contract version 5)
```

Để chứng minh deletion, registry phải biết **target nào được liệt kê ở revision nào**, thay vì chỉ tìm một ID trong một table. Nếu index được rebuild từ bản snapshot cũ sau khi source bị xóa, cần có **deletion ledger/tombstone và restore evidence** để ngăn hồi sinh.

### Lineage không nhất thiết chứa raw values

Có thể dùng opaque references, asset version, operation code và field-set ID; hạn chế lưu raw document/title/filename/subject email. Nhưng một opaque ID vẫn có thể là **linkable identifier** và cần classification/ACL phù hợp.

## 12. Correlation ID, request ID và bằng chứng theo chuỗi

Để đối soát nhiều bước, dùng các references có ngữ nghĩa:

- `processing_activity_ref` — hoạt động đã duyệt.
- `asset_ref` — tài sản nguồn.
- `source_revision` — phiên bản tại thời điểm quyết định.
- `request_ref` — yêu cầu retention/export/deletion.
- `decision_ref` — lần đánh giá policy.
- `execution_ref` — thao tác worker/transaction.
- `verification_ref` — lần kiểm kết quả.
- `recipient_ack_ref` — xác nhận của processor.
- `restore_run_ref` — đợt phục hồi snapshot.
- `correlation_ref` — nối các bước thuộc một workflow.

**Không lấy email, số định danh, raw token hoặc filename nhạy cảm làm correlation ID**. Nếu cần tra ngược từ ref tới người, mapping phải có quyền, purpose và retention riêng.

### Đừng gán một ID duy nhất cho toàn bộ đời người

Một stable cross-system ID có thể giúp liên kết các hoạt động ở nhiều dịch vụ ngoài need-to-know. Khi cần trace, cân nhắc refs **theo case/workflow/tenant và thời hạn**, thay vì public identity nhất quán ở mọi môi trường.

## 13. Thời gian và thứ tự sự kiện

Bằng chứng có thể mang nhiều thời điểm:

| Thời điểm | Ý nghĩa |
| --- | --- |
| `event_occurred_at` | Producer cho biết sự kiện xảy ra lúc nào |
| `decision_at` | PDP đánh giá policy lúc nào |
| `execution_started_at` | Worker bắt đầu thao tác |
| `execution_committed_at` | Transaction/target commit được ghi nhận |
| `collector_received_at` | Evidence service nhận event |
| `verified_at` | Checker kiểm trạng thái |
| `processor_ack_at` | Bên nhận gửi ACK |
| `effective_at` | Chính sách hoặc grant có hiệu lực |
| `retention_due_at` | Trigger xóa/nhắc review theo policy |
| `restored_at` | Snapshot được phục hồi |

### Không dùng timestamp một cách mơ hồ

Clock skew, timezone, delayed queue và replay có thể làm `event_occurred_at` không phản ánh thứ tự commit. Một event cũ có timestamp sớm nhưng đến sau tombstone mới không được tự tạo lại record.

Dùng **source revision, monotonic sequence, transaction/outbox reference** khi cần ordering, không chỉ so sánh wall-clock timestamps. Nếu cần bảo đảm thứ tự giữa nhiều hệ, phải thiết kế giao thức có ngữ nghĩa rõ; không giả định đồng hồ máy chủ tuyệt đối đồng bộ.

### Time-bound assertions

Một checker chỉ quan sát “không tìm thấy record lúc 11:00” chứng minh trạng thái **theo phạm vi query và quyền của checker tại 11:00**. Nó chưa chứng minh record đã không từng tồn tại ở 10:59 hay không bị replay sau 11:01. Cần kiểm thêm event/replay controls, caches và target versions.

## 14. Tính toàn vẹn và tamper evidence

Một registry bằng chứng đáng tin cần ngăn hoặc phát hiện **sửa/xóa trái phép**. Các kỹ thuật có thể gồm:

- Append-only semantics phù hợp với workload.
- Chữ ký điện tử của producer hoặc receipt.
- Hash digest của **canonical event bytes**, không phải dữ liệu gốc.
- Sequence number/hash chaining giữa events theo stream.
- Write-once/immutable retention trong phạm vi phù hợp.
- Access controls, separation of duties, audit của admin actions.
- Centralized evidence collector khác quyền với app producer.
- Khóa ký, rotation, revoke và kiểm chứng certificate/key identity.
- Backup/recovery có cùng retention và tamper-evidence.
- Independent reconciliation giữa business state và evidence state.

### Hash chain minh họa

```text
E1: H1 = Hash(canonical(E1))
E2: H2 = Hash(H1 || canonical(E2))
E3: H3 = Hash(H2 || canonical(E3))
```

Nếu một event ở giữa bị thay, tính toán lại hash chain từ đầu sẽ khác **nếu** có một checkpoint/anchor đáng tin được bảo vệ để so sánh. Nhưng:

- Một attacker có toàn quyền sửa mọi event **và mọi hash/checkpoint** có thể dựng lại chain.
- Hash không chứng minh payload event là sự thật.
- Hash không chứng minh event là đầy đủ, không có sự kiện bị bỏ sót.
- Nếu hash trực tiếp email/số định danh miền nhỏ, digest có thể vẫn bị đoán/liên kết.
- Chữ ký điện tử chỉ có giá trị theo quản trị khóa và trust model.
- Không tự gọi hash chaining là “chứng cứ pháp lý đầy đủ” hoặc “không thể sửa” trong mọi hoàn cảnh.

### WORM/immutable storage có giới hạn

Immutable store giúp giữ bản đã ghi trong thời gian bảo vệ, nhưng có thể xung đột với **minimization/retention và yêu cầu xóa** nếu event vô tình chứa raw PII. Thiết kế bằng chứng tối thiểu từ đầu quan trọng hơn cố giữ mọi payload không được phép trong kho WORM.

## 15. Chain of custody và kiểm soát truy cập

**Chain of custody** là hồ sơ liên tục về việc chứng cứ được thu thập, lưu giữ, truy cập, chuyển giao, xử lý và xuất ra bởi ai/khi nào/theo thẩm quyền nào, nhằm hỗ trợ đánh giá tính toàn vẹn và nguồn gốc.

### Những lần chuyển chứng cứ

1. Producer phát event hoặc target trả verification.
2. Evidence collector nhận và xác thực nguồn.
3. Event được schema-validate, gắn receipt/correlation.
4. Dữ liệu được lưu ở vùng có quyền/retention đã duyệt.
5. Analyst truy vấn hoặc export theo mục đích.
6. Một phần chứng cứ được đưa vào case/incident/legal workflow.
7. Người nhận xác nhận tiếp nhận và phạm vi.
8. Chứng cứ hết hạn, hold hoặc archive theo policy.
9. Khi xóa evidence, ghi việc xử lý ở mức metadata phù hợp, tránh vòng lặp giữ vô hạn.

### Audit việc xem bằng chứng

Không phải ai có thể vận hành hệ thống cũng có quyền đọc evidence về người dùng. Với evidence liên quan chủ thể hoặc incident, cần **least privilege, need-to-know, separation of duties**, và giám sát việc export/copy evidence.

Một chain-of-custody record chỉ có ý nghĩa nếu **không thay thế chứng cứ gốc bằng lời tự khai** hoặc làm mất các lần chuyển quan trọng.

## 16. Retention của evidence khác retention của dữ liệu nguồn

Một câu hỏi khó: “Khi xóa dữ liệu khách hàng, có phải xóa cả bằng chứng đã xóa nó?”

Câu trả lời phụ thuộc mục đích và nghĩa vụ áp dụng. Có thể cần giữ **metadata tối thiểu** để giải trình việc đã xử lý yêu cầu; nhưng không được dùng bằng chứng làm cách giữ lại hồ sơ gốc ngoài thời hạn.

### Tách hai tài sản

| Tài sản | Ví dụ | Lifecycle |
| --- | --- | --- |
| Business source | Ảnh giấy tờ, OCR text, hồ sơ người dùng | Purpose/retention/nghĩa vụ riêng |
| Evidence metadata | Policy/version, request ref, decision, target outcome | Purpose chứng minh/kiểm toán và retention riêng |
| Restricted evidence artifact | Snapshot chẩn đoán trong một incident có căn cứ | Quyền hẹp, approval, thời hạn và xử lý riêng |
| Cryptographic integrity metadata | Chữ ký/receipt/checkpoint | Vẫn xem linkage và thời hạn |
| Linkage mapping | Ref → subject/asset gốc | Tài sản nhạy cảm, quyền và retention riêng |

Không tự giữ mọi event evidence mãi mãi vì “audit phải bất biến”. **Immutability trong một thời hạn** và **retention hữu hạn có căn cứ** không mâu thuẫn nếu thiết kế ngay từ đầu.

### Khi nguồn đã bị xóa

- Chỉ giữ fields cần cho chứng minh.
- Gỡ những raw/derived fields không còn được phép.
- Xem identifier nào có thể liên kết tới subject.
- Đánh giá legal hold và nghĩa vụ giữ có phạm vi.
- Không thiết kế hệ evidence có chức năng **khôi phục lại nội dung đã xóa** qua một hidden snapshot nếu không có căn cứ.

## 17. Bằng chứng cho inventory và classification

Inventory và labeling có thể thay đổi theo thời gian. Một bản ghi chỉ nói `classification=RESTRICTED` thiếu thông tin “vì sao, từ khi nào, theo rule nào”.

### Classification evidence nên có

- Asset/source ref và revision.
- Proposed label, effective label.
- Rule/model/version, nơi áp dụng.
- Manual reviewer và approval khi cần.
- Confidence/uncertainty nếu nguồn là classifier tự động.
- Override reason đã kiểm soát, không raw text.
- Effective time và superseded label.
- Phạm vi thừa kế label tới derived assets.
- Reclassification event và downstream effects.

### Ví dụ

```json
{
  "eventType": "classification_changed",
  "assetRef": "DOC-EXAMPLE-104",
  "sourceRevision": 18,
  "oldLabelRef": "INTERNAL",
  "newLabelRef": "RESTRICTED",
  "classifierRef": "CONTENT-RULES-V4",
  "reviewRef": "LABEL-REVIEW-EXAMPLE-09",
  "effectiveAt": "2026-11-30T10:00:00+07:00",
  "downstreamPolicyReevaluation": "PENDING"
}
```

Label đã đổi ở primary **không chứng minh** search cache, export grant hay vendor share đã nhận nhãn mới. `downstreamPolicyReevaluation: PENDING` cần được theo dõi tới kết quả.

## 18. Bằng chứng cho minimization khi thu thập và xử lý

Trong một form/API, việc thu thập tối thiểu cần được thể hiện qua **field contract** và kiểm thử output.

### Cần biết

1. Một processing activity có mục đích nào.
2. Source endpoint/form version nào.
3. Field allowlist và các field bị cấm.
4. Client/server có thu các field ngoài contract không?
5. Khi thêm field, ai review và version hợp đồng?
6. Request body có bị dump vào log khi validation error không?
7. Derived data và processor nào nhận output?
8. Tài liệu/test cases nào xác minh không thu field thừa?

### Contract evidence

```yaml
collection_evidence:
  activity_ref: ACT-CASE-STATUS-CHECK
  api_contract_ref: CASE-STATUS-INPUT-V3
  policy_ref: COLLECTION-MINIMIZATION-V2
  allowed_input_field_refs:
    - case_ref
    - request_context_code
  prohibited_field_categories:
    - identity_document_image
    - raw_ocr_text
    - password_or_token
  schema_validation_ref: CONTRACT-TEST-CASE-STATUS-V3
  production_schema_version: 3
  policy_review_state: APPROVED
```

Đây là minh họa evidence về **cấu hình và test**, không chứng minh từng request production không bao giờ chứa dữ liệu ngoài contract. Cần kết hợp schema enforcement, log hygiene và theo dõi drift thực tế.

## 19. Bằng chứng cho quyền truy cập và chia sẻ

Một lần chuyển dữ liệu nên được đối soát theo **actor, resource, tenant, purpose, action, recipient và field scope**.

### Phân biệt ba sự kiện

- **Authorization:** request được phép theo policy tại một thời điểm.
- **Egress execution:** payload theo field-set contract đã được gửi.
- **Recipient receipt/usage:** đối tác đã nhận hoặc xử lý theo contract.

Một `ALLOW` không tự chứng minh payload cuối đúng allowlist; một `HTTP 200` không tự chứng minh recipient sẽ không giữ/copy tiếp.

### Ví dụ chia sẻ đã giảm field

```json
{
  "eventType": "external_data_transfer",
  "sourceAssetRef": "CASE-EXAMPLE-104",
  "tenantRef": "TENANT-EXAMPLE-A",
  "action": "send_status",
  "purposeRef": "APPROVED-CASE-NOTIFICATION",
  "recipientContractRef": "CONTRACT-STATUS-ONLY-V5",
  "fieldSetRef": "STATUS-PROJECTION-V3",
  "authzDecisionRef": "AUTHZ-EXAMPLE-104",
  "executionState": "SENT",
  "deliveryState": "ACK_PENDING",
  "onwardTransferState": "NOT_ASSESSED"
}
```

Ngay cả `fieldSetRef` vẫn cần **kiểm thử payload thực tế tại điểm egress**. Một serializer khác có thể thêm raw field sau khi authorization đã pass. Không ghi toàn bộ payload vào evidence để chứng minh; dùng schema/integration test và kiểm các trường theo contract.

## 20. Bằng chứng cho masking, redaction và DLP

Masking có thể xảy ra ở service mapper, database view, API gateway, log appender hoặc export. Bằng chứng phải xác định **lớp đã được kiểm**.

| Kiểm soát | Evidence cần có | Điều không tự chứng minh |
| --- | --- | --- |
| Server-side masking | Field policy/version, output schema, response test | Mọi exporter khác đều dùng cùng mapper |
| Log redaction | Structured-event contract và canary tại stdout/collector | Không có raw tại SDK/traces nếu chưa test |
| Query projection | SQL/DTO schema, field/row authz test | Không có PII trong WHERE/ORDER/log |
| PDF redaction | Kiểm text layer, metadata, embedded objects | Chỉ screenshot “vùng che đen” |
| DLP endpoint | Hành động bị chặn ở OS/app đã test | Không thể chụp bằng camera ngoài |
| External sharing DLP | Recipient/action/field contract, egress outcome | Bản đã tải tự biến mất khi revoke |
| BI aggregation | Query và disclosure-risk review | Nhóm nhỏ không thể suy luận |
| AI/RAG controls | ACL trước retrieval, prompt field contract | Model không có dữ liệu từ nguồn khác |

### Một cách chứng minh không đúng

> “Có `masked=true` trong JSON, do đó file đã ẩn danh và an toàn để chia sẻ.”

`masked=true` chỉ là **nhãn trạng thái do producer ghi**. Muốn kết luận phải kiểm nội dung thực, recipient, purpose, khả năng liên kết và các đường xuất khác. **Masking không tự đồng nghĩa anonymization.**

## 21. Evidence cho retention, archive và legal hold

Retention không chỉ là một số ngày trong cấu hình. Bằng chứng phải cho thấy **căn cứ, trigger, phiên bản chính sách, phạm vi và kết quả thực thi**.

### Những mốc cần phân biệt

| Event | Câu hỏi kiểm chứng |
| --- | --- |
| `retention_policy_approved` | Ai quyết định, vì mục đích/loại asset nào? |
| `retention_started` | Tính từ sự kiện nào, nguồn thời gian nào? |
| `retention_due` | Đã đến kỳ theo trigger và timezone nào? |
| `hold_check_completed` | Hold/nghĩa vụ giữ nào còn hiệu lực? |
| `access_restricted` | Dữ liệu đã hết purpose còn được phục vụ online không? |
| `archive_transitioned` | Bản nào sang archive và ai còn quyền truy cập? |
| `deletion_eligible` | Asset nào đủ điều kiện xóa, có ngoại lệ gì? |
| `retention_exception_reviewed` | Chủ sở hữu, phạm vi và lần review tiếp theo? |

Ví dụ một event đánh giá retention:

```json
{
  "eventType": "retention_eligibility_evaluated",
  "assetRef": "DOC-EXAMPLE-104",
  "tenantRef": "TENANT-EXAMPLE-A",
  "sourceRevision": 17,
  "processingActivityRef": "ACT-VERIFY-CASE",
  "retentionPolicyRef": "RETENTION-ID-DOC-V2",
  "retentionTriggerRef": "VERIFICATION_PURPOSE_COMPLETED",
  "holdDecisionRef": "HOLD-CHECK-EXAMPLE-104",
  "eligibilityState": "ELIGIBLE",
  "decisionAt": "2026-11-30T10:00:00+07:00",
  "executionState": "NOT_STARTED"
}
```

`ELIGIBLE` chưa có nghĩa tài sản đã xóa. `holdDecisionRef` chỉ có giá trị khi có thể đối chiếu **đúng version của authoritative hold decision**, chứ không phải một giá trị do client tự đặt.

### Bằng chứng về hold cần giới hạn

- `hold_ref`, owner và reviewer có thẩm quyền.
- Asset/record/tenant scope cụ thể.
- Basis/reference được quản lý theo quy trình áp dụng.
- Effective time, status, lịch review và release/supersede event.
- Những quyền đọc được giữ lại và mục đích sử dụng bị hạn chế.
- Quyết định về những bản sao thuộc/không thuộc hold.

Không nên ghi lý do nhạy cảm tự do vào log dùng chung nếu chỉ cần `reason_category` và một protected review reference. **Hold không phải lý do giữ tất cả bản sao vô hạn.**

## 22. Evidence cho deletion cần theo target

Xóa dữ liệu thường là một **workflow nhiều bước, bất đồng bộ**. Event `DELETE_REQUESTED` không đủ chứng minh kết quả.

### Ba lớp cho một deletion request

1. **Eligibility:** scope được xác minh, purpose/retention, hold review, owner và policy version.
2. **Execution:** primary DB/object, caches, search, queue, logs, test, BI, AI, processor và backup được xử lý ra sao.
3. **Verification:** checker, phương pháp, kết quả, thời điểm, các bản còn pending hoặc exception.

```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> VALIDATING
  VALIDATING --> HOLD_REVIEW: Còn căn cứ giữ
  VALIDATING --> ELIGIBLE: Đủ điều kiện
  HOLD_REVIEW --> ELIGIBLE: Release và review
  HOLD_REVIEW --> RESTRICTED_RETAIN: Hold còn hiệu lực
  ELIGIBLE --> ACCESS_RESTRICTING
  ACCESS_RESTRICTING --> PRIMARY_EXECUTING
  PRIMARY_EXECUTING --> DERIVED_CLEANUP
  DERIVED_CLEANUP --> PROCESSOR_RECONCILING
  PROCESSOR_RECONCILING --> VERIFYING
  VERIFYING --> CLOSED_WITH_SCOPE: Đạt tiêu chí đóng
  VERIFYING --> PENDING_RETRY: Thiếu evidence
  PENDING_RETRY --> DERIVED_CLEANUP
  RESTRICTED_RETAIN --> [*]
  CLOSED_WITH_SCOPE --> [*]
```

### Mỗi target cần ngữ nghĩa rõ

| Target | Execution evidence | Verification evidence |
| --- | --- | --- |
| RDBMS primary | Scoped transaction/row outcome | Tenant, revision, access-path check |
| Replica | Replication acknowledgment | Apply watermark, quyền read |
| Object store | Delete version request/response | Eligible versions, lock/retention exceptions |
| Cache | Invalidation event | Không phục vụ stale response |
| Search index | Remove/reindex operation | Truy vấn theo source/version có quyền |
| BI/warehouse | Cleanup/refresh job | Data lineage và output review |
| Queue/CDC | Tombstone/replay controls | Stale event không tái tạo asset |
| OCR/RAG | Chunk/vector invalidation | Không truy xuất theo source scope |
| Log/APM | Retention/incident cleanup | Sink và processor scope |
| Export | Link revoke/file deletion | Offline copy có thể chưa xác minh |
| Processor | Request và callback | ACK đúng scope, backup/subprocessor exception |
| Backup | Expiry/snapshot control | Restore test tái áp deletion ledger |

`VERIFIED` ở một target là kết quả **theo verification method và scope đã ghi**, không phải tuyên bố mọi bytes từng tồn tại đã bị ghi đè vật lý.

## 23. Negative evidence: chứng minh sự không tồn tại

Một câu “không còn dữ liệu” phải trả lời:

- **Không còn ở đâu?** Table, object version, index, API hay recipient?
- **Tại thời điểm nào?** Một lần kiểm hay cả khoảng quan sát?
- **Kiểm bằng quyền gì?** Checker có nhìn đủ phạm vi cần xét không?
- **Phương pháp nào?** Query, list object versions, inspect cache, replay check hay attestation?
- **Có nơi nào không quan sát được?** Offline CSV, backup, third-party logs?
- **Có thể hồi sinh không?** Stale CDC, cache repopulation, restore?
- **Có ngoại lệ hợp lệ không?** Hold hoặc lawful retention?

Ví dụ một khẳng định **hẹp nhưng có thể kiểm**:

```text
Đã xác minh DOC-EXAMPLE-104 không còn được phục vụ bởi
primary read API của TENANT-EXAMPLE-A ở source revision 17
tại thời điểm kiểm. Search index generation 8 đã invalidated.
Processor ACK và backup expiry vẫn đang chờ.
```

### “Không tìm thấy” không luôn là “đã xóa”

- Query có thể dùng sai tenant hoặc scope.
- Index hỏng có thể trả empty result.
- Checker thiếu quyền có thể bị trả `NOT_FOUND`.
- Cache/CDN vẫn có bản cũ.
- Object delete marker che một older version.
- Bên nhận giữ file offline mà server không kiểm tra được.
- Queue/replay có thể đưa record trở lại.

Verification cần phân biệt **PASS, FAIL, UNKNOWN, NOT_APPLICABLE**, không gộp mọi lần không đọc được thành PASS. `NOT_APPLICABLE` cũng phải có căn cứ theo manifest và policy.

## 24. Backup và restore: kiểm chứng khả năng hồi sinh

Một hệ có thể xóa ở primary nhưng phục hồi backup lịch sử làm asset xuất hiện trở lại. Bằng chứng phải gồm:

1. Backup/snapshot ID, vùng lưu và retention policy.
2. Thời điểm snapshot, source revision range.
3. Backup access và encryption/key-management scope.
4. Authoritative deletion ledger sau snapshot.
5. Restore run ID và môi trường cách ly.
6. Số và phạm vi deletion decisions đã áp lại.
7. Kiểm cache/index/materialized view sau rebuild.
8. Điều kiện mở serving/egress, approver.
9. Các backup chưa hết hạn hoặc chưa thể xử lý.

```mermaid
flowchart TD
  BK["Backup snapshot"] --> ISO["Restore trong vùng cách ly"]
  ISO --> LED["Load current deletion ledger, holds, policy"]
  LED --> APPLY["Reapply deletion, classification, ACL, revoke"]
  APPLY --> REBUILD["Rebuild cache, search, RAG, BI"]
  REBUILD --> CHECK{"Verification đạt?"}
  CHECK -- "Không" --> QUAR["Giữ cách ly, incident/retry"]
  CHECK -- "Có" --> APPROVE["Release gate theo thẩm quyền"]
  APPROVE --> SERVE["Phục vụ dữ liệu hợp lệ"]
  CHECK -. "Evidence" .-> REG["Lifecycle evidence registry"]
  APPROVE -. "Approval và scope" .-> REG
```

Retention expiry chỉ là **điều kiện phải xử lý**, không chứng minh physical purge đã xảy ra. Nếu immutable backup còn chờ lifecycle hoặc legal hold, phải ghi **controlled pending/exception**, hạn chế quyền và đảm bảo restore không phục vụ dữ liệu trái current policy.

## 25. Processor và subprocessor: xác nhận theo cấp

Khi dữ liệu rời tổ chức, evidence có thể từ hợp đồng, API receipt, callback, biên bản hoặc kết quả kiểm toán của bên nhận.

| Trạng thái | Ý nghĩa |
| --- | --- |
| `DELETION_REQUEST_SENT` | Đã gửi yêu cầu |
| `PROCESSOR_RECEIVED` | Bên nhận báo đã nhận |
| `PROCESSOR_ACCEPTED` | Bên nhận chấp nhận xử lý |
| `PROCESSOR_PRIMARY_COMPLETED` | Bản chính được xác nhận theo scope |
| `PROCESSOR_BACKUP_PENDING` | Bản backup còn chờ |
| `SUBPROCESSOR_RECONCILIATION_PENDING` | Nhà cung cấp phụ chưa được đối soát |
| `PROCESSOR_CLOSED_WITH_SCOPE` | Bên nhận báo đóng với giới hạn cụ thể |
| `UNVERIFIABLE_OFFLINE_COPY` | Không thể kiểm chứng file đã tải ngoại tuyến |

Một `HTTP 200` hoặc email “done” **không mặc nhiên chứng minh tất cả bản sao đã xóa**. Cần biết người xác nhận, tài sản/phạm vi, tiêu chí “completed”, backup/subprocessor và retention exception.

Không gửi nguyên ảnh, OCR text hay hồ sơ gốc cho vendor một lần nữa chỉ để họ tìm đúng bản cần xóa. Sử dụng recipient-scoped references và kênh có quyền, bảo vệ chính các references đó.

Nếu quá hạn nhận ACK, state vẫn là `PENDING/UNKNOWN` và cần escalation, **deadline không biến điều chưa chứng minh thành VERIFIED**.

## 26. AI/RAG và data-derived evidence

Một pipeline AI có thể tạo:

```text
Source document
 -> OCR text
 -> normalized text
 -> chunks
 -> embeddings/vector index
 -> retrieval results
 -> prompts/tool calls
 -> model responses
 -> evaluation/observability/cache
```

Evidence cần phân biệt:

- **Pre-retrieval authorization:** ACL/tenant/purpose trước khi model thấy chunk.
- **Field/chunk minimization:** những trường và source revision được phép.
- **Provider egress:** model/tool provider, recipient contract, payload category, outcome.
- **Index invalidation:** source/chunk refs và generation đã xử lý.
- **Prompt/response cache lifecycle:** retention và cleanup outcome.
- **Evaluation/training provenance:** nguồn dataset, mục đích, quyền, nơi lưu bản sao.

Xóa source document hoặc vector index **không tự chứng minh model đã mất mọi ảnh hưởng từ dữ liệu huấn luyện**. Nếu thiếu kỹ thuật hoặc verification phù hợp, ghi `MODEL_UNLEARNING_NOT_ASSESSED` thay vì tự khẳng định unlearning.

Embedding và stable token cũng không mặc nhiên anonymous; cần quản trị khả năng liên kết và truy cập.

## 27. Evidence manifest: liên kết các target

```yaml
deletion_evidence_manifest:
  request_ref: DEL-EXAMPLE-104
  schema_version: 1
  asset_ref: DOC-EXAMPLE-104
  tenant_ref: TENANT-EXAMPLE-A
  source_revision: 17

  eligibility:
    policy_ref: RETENTION-ID-DOC-V2
    hold_review_ref: HOLD-CHECK-EXAMPLE-104
    decision: ELIGIBLE
    evidence_ref: EVID-DECISION-EXAMPLE-104

  targets:
    - target_ref: primary_document_db
      execution_state: COMPLETED
      verification_state: VERIFIED
      verification_ref: EVID-PRIMARY-EXAMPLE-104
    - target_ref: object_store_versions
      execution_state: COMPLETED
      verification_state: VERIFIED
      verification_ref: EVID-OBJECT-EXAMPLE-104
    - target_ref: search_and_rag
      execution_state: PENDING
      verification_state: NOT_ASSESSED
    - target_ref: approved_ocr_processor
      execution_state: REQUEST_SENT
      verification_state: ACK_PENDING
    - target_ref: backup_restore_control
      execution_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_TESTED

  overall:
    state: DOWNSTREAM_RECONCILING
    all_copies_deleted: false
    reconciliation_owner_role: data-lifecycle-owner
```

Manifest là **dữ liệu giả minh họa**. Một `verification_ref` phải dẫn tới bằng chứng cụ thể có quyền và phương pháp tương ứng. Không thể tự lập mục tiêu với trạng thái `VERIFIED` rồi coi đã xác minh. Registry nên lưu quan hệ **policy decision → execution → verification → recipient ACK → closure review**, nhưng refs/tenant relationships vẫn nhạy cảm.

## 28. SQL schema minh họa cho evidence metadata

```sql
CREATE TABLE lifecycle_evidence_event (
    evidence_id        VARCHAR(80) PRIMARY KEY,
    event_type         VARCHAR(80) NOT NULL,
    schema_version     INTEGER NOT NULL,
    tenant_ref         VARCHAR(80) NOT NULL,
    asset_ref          VARCHAR(80) NOT NULL,
    source_revision    BIGINT,
    request_ref        VARCHAR(80),
    policy_ref         VARCHAR(80),
    policy_version     INTEGER,
    target_ref         VARCHAR(80),
    decision_code      VARCHAR(80),
    execution_state    VARCHAR(80),
    verification_state VARCHAR(80),
    producer_ref       VARCHAR(80) NOT NULL,
    occurred_at        TIMESTAMP WITH TIME ZONE,
    recorded_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    retention_ref      VARCHAR(80) NOT NULL
);
```

Đây là schema tối giản, chưa có row-level security, IAM, append-only, signatures, index, partition và retention enforcement. `asset_ref` và `tenant_ref` vẫn phải bảo vệ.

Query tìm những **event trạng thái chưa giải quyết**:

```sql
SELECT
    target_ref,
    verification_state,
    COUNT(*) AS event_count
FROM lifecycle_evidence_event
WHERE tenant_ref = :authorized_tenant
  AND request_ref = :authorized_request
  AND verification_state IN ('NOT_ASSESSED', 'PENDING', 'FAILED')
GROUP BY target_ref, verification_state;
```

**Quan trọng:** Bảng event append-only có thể chứa nhiều sự kiện một target; query chỉ đếm **events**, không xác định current state. Production cần một read model với sequence/source revision và dedup, hoặc latest-state query chính xác.

## 29. Current-state projection và event history

Một read model có thể dùng khóa compound:

```sql
CREATE TABLE deletion_target_state (
    tenant_ref         VARCHAR(80) NOT NULL,
    request_ref        VARCHAR(80) NOT NULL,
    target_ref         VARCHAR(80) NOT NULL,
    source_revision    BIGINT NOT NULL,
    state_version      BIGINT NOT NULL,
    current_state      VARCHAR(80) NOT NULL,
    latest_evidence_id VARCHAR(80) NOT NULL,
    updated_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (tenant_ref, request_ref, target_ref)
);
```

Chỉ chấp nhận state event mới hơn theo **ordering/version contract**, xử lý duplicates và stale events. Nhưng transitions không luôn tuyến tính: restore có thể **làm mất tính đúng của verification trước đó**. Khi ấy cần source/restore epoch và cơ chế reopen state, không chỉ chọn enum có thứ bậc.

### Nguyên tắc

- History phục vụ audit về các bước đã diễn ra.
- Current projection phục vụ dashboard và quyết định tiếp theo.
- Policy version gắn với quyết định tại thời điểm đó.
- Correction/supersession có dấu vết, không sửa lén nếu yêu cầu integrity.
- Dashboard hiển thị **UNKNOWN/PENDING/EXCEPTION**, không chỉ xanh/đỏ.
- Query/API của registry kiểm resource/tenant authorization, không chỉ user role.

## 30. Python: kiểm tra độ bao phủ theo target

Ví dụ chỉ xử lý **synthetic metadata**, không gọi dịch vụ thật hoặc xóa dữ liệu.

```python
from dataclasses import dataclass
from enum import Enum

class CheckState(str, Enum):
    VERIFIED = "VERIFIED"
    PENDING = "PENDING"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"

@dataclass(frozen=True)
class TargetEvidence:
    target_ref: str
    state: CheckState
    evidence_ref: str | None

REQUIRED_TARGETS = {
    "primary_db",
    "object_versions",
    "search_rag",
    "processor",
    "backup_restore_gate",
}

def evaluate_scope(items: list[TargetEvidence]) -> dict:
    by_target = {item.target_ref: item for item in items}
    missing = sorted(REQUIRED_TARGETS - set(by_target))
    unresolved = sorted(
        target for target, item in by_target.items()
        if item.state in {
            CheckState.PENDING,
            CheckState.FAILED,
            CheckState.UNKNOWN,
        }
    )
    unproven = sorted(
        target for target, item in by_target.items()
        if item.state == CheckState.VERIFIED
        and not item.evidence_ref
    )
    return {
        "coverage_complete": not missing,
        "missing_targets": missing,
        "unresolved_targets": unresolved,
        "verified_without_reference": unproven,
        "eligible_for_full_verified_claim": (
            not missing and not unresolved and not unproven
            and all(
                by_target[t].state == CheckState.VERIFIED
                for t in REQUIRED_TARGETS
            )
        ),
    }

synthetic = [
    TargetEvidence("primary_db", CheckState.VERIFIED, "EVID-01"),
    TargetEvidence("object_versions", CheckState.VERIFIED, "EVID-02"),
    TargetEvidence("search_rag", CheckState.VERIFIED, "EVID-03"),
    TargetEvidence("processor", CheckState.PENDING, None),
    TargetEvidence(
        "backup_restore_gate", CheckState.VERIFIED, "EVID-05"
    ),
]
result = evaluate_scope(synthetic)
assert result["eligible_for_full_verified_claim"] is False
assert result["unresolved_targets"] == ["processor"]
```

**Giới hạn:** Hàm chỉ kiểm hiện diện/state của metadata, chưa kiểm nguồn, chữ ký, scope, thời gian, duplicate, source revision, phương pháp xác minh hoặc validity của evidence refs. `NOT_APPLICABLE` cần reviewer/policy phê duyệt, không phải để tự bỏ target khó xử lý. Tập target phải lấy từ asset lineage/manifest, không tự gắn cứng với mọi loại dữ liệu.

## 31. Java/Spring Boot: ghi event có kiểm quyền

Ứng dụng có thể phát structured event với **opaque refs** thay vì serialize request/entity chứa raw PII.

```java
package example.lifecycle;

import java.time.Instant;

public record LifecycleEvidenceEvent(
    String evidenceRef,
    String eventType,
    String requestRef,
    String assetRef,
    String tenantRef,
    long sourceRevision,
    String policyRef,
    int policyVersion,
    String targetRef,
    String executionState,
    String verificationState,
    Instant occurredAt
) {}
```

```java
package example.lifecycle;

public final class EvidenceApplicationService {
    private final EvidenceRepository repository;
    private final AuthorizationService authorization;

    public EvidenceApplicationService(
        EvidenceRepository repository,
        AuthorizationService authorization
    ) {
        this.repository = repository;
        this.authorization = authorization;
    }

    public void record(
        VerifiedWorkload workload,
        LifecycleEvidenceEvent event
    ) {
        if (!authorization.canRecord(
            workload,
            event.tenantRef(),
            event.assetRef(),
            event.eventType(),
            event.targetRef()
        )) {
            throw new SecurityException("EVIDENCE_WRITE_DENIED");
        }
        // Validation, source authn, transactional outbox và
        // integrity receipt phải được thiết kế thêm cho production.
        repository.append(event);
    }
}
```

Các interface/classes là giả lập và **mã không biên dịch độc lập**. Mục tiêu là tách quyền emit evidence theo resource/tenant, bảo vệ event schema và không lưu raw.

### Anti-pattern

```java
// Không log raw request/entity hoặc error message không tin cậy.
log.info("Evidence: {}", fullRequest);
log.error("Deletion failed: {}", untrustedException.getMessage());
```

Cần kiểm thêm logback/ORM bind logging, MDC, tracing, APM và vendor logs; một record đã tối thiểu hóa không tự làm các pipeline khác an toàn.

## 32. Append-only, correction và supersession

Một hệ evidence cần chống sửa trái phép, nhưng bằng chứng có thể **sai do clock skew, event duplicate, bug hoặc producer ghi trước commit**. Không nên âm thầm sửa event rồi để dashboard như chưa từng có sai sót.

### Quy trình sửa sai

1. Phát hiện discrepancy và mở review record.
2. Xác định asset, tenant, source revision, target và event bị ảnh hưởng.
3. Kiểm tra trực tiếp target/source bằng phương pháp có thẩm quyền.
4. Phát **correction/supersession event** trỏ evidence trước và nêu reason code.
5. Ghi reviewer/approver, thời điểm và phương pháp xác minh.
6. Cập nhật current projection nhưng bảo toàn history theo retention phù hợp.
7. Đánh giá các báo cáo/attestation đã dựa vào event sai.
8. Không dùng correction để hợp thức hóa hành động trái quyền.
9. Không đưa old/new raw business values vào correction event.

### Khi append-only gặp yêu cầu xóa

Nếu event cũ vô tình chứa raw PII hoặc secret, có thể xuất hiện xung đột giữa **tamper-evidence và privacy/minimization**. Phải có quy trình có thẩm quyền để cách ly, hạn chế, redact hoặc xử lý bản sai theo nghĩa vụ áp dụng và lưu **metadata chứng minh hành động khắc phục** khi phù hợp. Không tuyên bố “immutable nên miễn mọi yêu cầu xóa” hoặc “privacy nên xóa mọi chứng cứ bắt buộc” một cách cơ học.

## 33. Bảo vệ integrity receipt, hash và khóa ký

Hash chain, digital signature và immutable checkpoint giúp **phát hiện sửa đổi và truy nguồn** nếu triển khai đúng.

### Thành phần cần quản lý

- Canonical serialization theo schema version.
- Signing identity gắn với producer hoặc evidence service.
- Key lifecycle: provision, rotation, revoke, backup và access.
- Timestamp và sequence để chống replay.
- Anchor/checkpoint nằm ngoài quyền sửa của producer.
- Export verification và migration/restore checks.
- Segregation of duties giữa producer, verifier và registry admin.
- Retention theo loại evidence và cơ chế xử lý bản sai có căn cứ.

### Chữ ký không làm nội dung thành sự thật

Một event có chữ ký đúng vẫn có thể:

- Được ghi bởi producer có bug.
- Nói về asset/scope không đúng.
- Được ký trước khi transaction commit.
- Bỏ qua một processor hoặc object version.
- Không ghi sự kiện thất bại.
- Chưa kiểm được offline copies.

Chữ ký giúp chứng minh **ai ký và bytes không bị thay đổi theo trust model**, không tự chứng minh tính đầy đủ, tính đúng về nghiệp vụ hoặc mọi bản sao đã xóa. **Một câu khẳng định sai có chữ ký vẫn là câu khẳng định sai.**

### Hash identifier không phải anonymization

Một digest của email/ID có entropy thấp có thể bị thử đoán, giúp liên kết sự kiện. Nếu chỉ cần event ref, dùng opaque scoped identifier được quản lý; không hash trực tiếp PII để né trách nhiệm phân loại.

## 34. Quyền đọc evidence và retention riêng

Lifecycle evidence có thể lộ thông tin hành vi dù không chứa raw hồ sơ:

- Ai đã xem hoặc export một case.
- Một người có yêu cầu xóa hay không.
- Một asset thuộc hoạt động xử lý nhạy cảm nào.
- Một nhân viên truy cập dữ liệu của tenant nào.
- Processor nào đã nhận tài sản và khi nào.
- Một incident, hold hoặc correction đã xảy ra.

### Phân quyền theo need-to-know

| Vai trò | Nhu cầu có thể có | Giới hạn |
| --- | --- | --- |
| Data owner | Xem trạng thái tài sản/processing activity quản lý | Không tự có raw source |
| SRE | Debug target backlog | Dùng metadata và aggregate |
| Privacy reviewer | Review rights/deletion/purpose | Chỉ cases đã phân công |
| Security investigator | Điều tra có căn cứ | Restricted workflow, audit truy cập |
| External auditor | Evidence mẫu/attestation đã phê duyệt | Không bulk export toàn registry |
| Processor owner | Contract và ACK của vendor | Không đọc evidence vendor khác |
| Developer/tester | Synthetic fixtures, schema và test outcomes | Không dùng raw production events |
| General dashboard | Counts, coverage, pending trends | Không tiết lộ linkable identity refs |

Một công cụ quan sát hạ tầng không nên tự cấp quyền đọc mọi tenant evidence chỉ vì người dùng là admin hệ thống.

### Retention không phải vô hạn

Decision history, operational debug, security audit, incident evidence, processor ACK và cryptographic receipt có **mục đích và căn cứ giữ khác nhau**. Có thể bảo toàn bản ghi không cho sửa **trong một thời hạn** và xử lý theo retention khi hết hạn. Khóa linkage/mapping giúp tra raw cũng là tài sản nhạy cảm và cần lifecycle riêng.

## 35. Completeness, correctness và freshness

Ba tiêu chí quan trọng:

1. **Completeness:** đủ targets và event types bắt buộc theo policy, lineage và scope?
2. **Correctness:** event nói đúng điều target đã làm, có kiểm nguồn và phương pháp?
3. **Freshness:** sau backup restore, schema change, grant revoke hoặc stale event, bằng chứng còn phản ánh trạng thái mới không?

### Tình huống

Hôm qua verifier xác nhận search index không còn `DOC-EXAMPLE-104`. Hôm nay một CDC consumer đang offline quay lại và reinsert dữ liệu revision cũ. Bằng chứng hôm qua vẫn là **quan sát lịch sử**, nhưng không chứng minh search index hôm nay vẫn sạch.

Hệ thống cần:

- Source revision/tombstone gate.
- Monitoring stale recreation/replay.
- Reverification khi state thay đổi.
- Khả năng mở lại `CLOSED_WITH_SCOPE` khi tìm bản copy mới.
- Evidence validity/expiry semantics khi thích hợp.
- Bảo toàn kết luận lịch sử và cập nhật current projection có dấu vết.

Không tự chuyển `PASS` cũ thành cam kết vĩnh viễn.

## 36. Ma trận kiểm thử lifecycle evidence

Dùng **synthetic fixtures và test recipients**, không dùng hồ sơ cá nhân hoặc credential production làm canary.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Asset được nâng nhãn | Classification evidence có rule/reviewer/version và effective time |
| Classifier không chắc chắn | Review state, không tự VERIFIED |
| API collection thêm field ngoài allowlist | Metadata violation, không ghi raw value |
| User sai tenant truy cập case | DENY, không lộ existence của tenant khác |
| Masked field trả đúng scope | Policy/output contract ref và egress outcome |
| Export worker vô tình thêm nested raw field | Payload contract test fail |
| Recipient không được duyệt | Không gửi, audit reason code |
| HTTP 200 từ processor | Không tự đánh dấu mọi copy đã xóa |
| Retention chưa đến hạn | NOT_ELIGIBLE, không enqueue delete |
| Hold còn hiệu lực | HOLD_REVIEW hoặc RESTRICTED_RETAIN |
| Job mới enqueue | REQUESTED, không completed |
| Primary DELETE SQL báo một row | Execution state, cần verifier |
| Soft-delete flag được set | Không tuyên bố physical erasure |
| Object store versioning | Không coi delete marker là đủ |
| Cache trả stale document | Verification fail/retry |
| Search index nhận update revision cũ | Tombstone/version gate chặn |
| CDC tombstone có mặt | Không tự nói subscriber copies đã xóa |
| OCR image đã xóa nhưng OCR text còn | Derived target pending/fail |
| RAG chunk sai ACL được retrieval | Test fail, chặn trước prompt |
| AI provider chưa gửi deletion ACK | Processor pending |
| Backup chưa hết lifecycle | Controlled pending, restore gate |
| Restore snapshot cũ | Quarantine và reapply deletion trước serving |
| Guest bulk export evidence | Deny theo resource/action |
| Evidence JSON có `rawDocument` | Schema reject, metadata-only alert |
| Duplicate event | Dedup, không nhân kết quả |
| Event đến đảo thứ tự | Current projection theo version |
| Clock skew | Không suy order chỉ theo occurredAt |
| Signed event có scope sai | Integrity PASS nhưng semantic validation FAIL |
| Unknown producer workload | Reject/quarantine metadata |
| Checker thiếu quyền đọc target | UNKNOWN, không PASS |
| Processor quá deadline chưa ACK | Escalate, vẫn pending |
| Policy/label version đổi | Trigger downstream review |
| Incident evidence export | Phê duyệt scope, recipient, audit |
| Event retention hết hạn | Xử lý theo policy/hold, không giữ vô hạn |
| Backup restore hồi sinh raw log | Reconciliation trước phục vụ |
| Offline CSV chưa xác minh | Ghi limitation, không “all copies deleted” |

### Bảy lớp test

1. **Policy:** classification, purpose, retention, hold và authz.
2. **Producer:** event shape, source identity, no raw, outbox.
3. **Collector:** validation, dedup, schema drift, integrity, retention.
4. **Verifier:** target state, negative/unknown/exception.
5. **Distributed:** retry, ordering, revisions, processor ACK.
6. **Restore:** deletion ledger, rebuilt read models, serving gate.
7. **Reporting:** kết luận không vượt bằng chứng và mục đích.

Một test chỉ kiểm logger viết event `SUCCESS` chưa đủ chứng minh control vận hành đúng.

## 37. Synthetic canary và assertion thực hành

Dữ liệu giả:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "assetRef": "DOC-TEST-104",
  "sourceRevision": 7,
  "fakeContact": "canary-user@example.test",
  "documentText": "SYNTHETIC_DOCUMENT_CANARY_6P4",
  "fakeToken": "FAKE_TOKEN_CANARY_6P4",
  "processorRef": "MOCK-OCR-PROVIDER"
}
```

Mục tiêu: kiểm API/egress, log, telemetry, evidence registry, deletion lineage, restore và vendor test adapter mà không dùng dữ liệu thật.

```text
GIVEN collection contract chỉ cho {caseRef, status}
WHEN producer vô tình thêm documentText
THEN schema reject/drop theo policy
 AND evidence registry chỉ ghi reasonCode, không raw value

GIVEN manifest có primary, index, processor, backup
WHEN primary/index VERIFIED nhưng processor chưa ACK
THEN overallState = DOWNSTREAM_RECONCILING
 AND all_copies_deleted != true

GIVEN một signed event có claim sai source revision
WHEN checker so khớp state và target
THEN integrity có thể PASS nhưng semantic verification FAIL

GIVEN snapshot trước deletion được restore
WHEN service chuẩn bị mở serving
THEN current deletion ledger/ACL được áp lại
 AND restore gate evidence PASS trước release

GIVEN checker không có quyền nhìn đủ object versions
WHEN query trả NOT_FOUND
THEN verificationState = UNKNOWN
 AND không ghi PRIMARY_VERIFIED cho toàn bộ object store
```

Không thấy canary trong một số sink **không chứng minh mọi đường chưa test đều an toàn**. Cần inventory, threat model, producer/collector controls và giám sát drift.

## 38. Xử lý evidence gap và incident

Khi thiếu event, sai chữ ký, mất logs hoặc target không có verification:

1. Ghi **evidence gap** cùng target, time window, policy, asset class và phạm vi ảnh hưởng.
2. Nếu rủi ro cao, hạn chế quyền/egress đang tiếp tục; không tự xóa toàn bộ dữ liệu.
3. Xác định nguyên nhân: collector outage, SDK schema change, queue loss, producer bug hoặc vendor offline.
4. Kiểm target/source bằng **phương pháp độc lập khi có thể**.
5. Phân biệt `PASS/FAIL/UNKNOWN/PENDING` và mô tả giới hạn.
6. Không tạo events backdated như thể đã được thu đúng thời điểm.
7. Nếu phục dựng, ghi `reconstructed_at`, nguồn, phương pháp, reviewer, limitations.
8. Đánh giá nghĩa vụ ứng phó/thông báo theo dữ liệu và quy định áp dụng với người có thẩm quyền.
9. Sửa producer/outbox/collector/retention/verification controls.
10. Cập nhật attestation/reports đã sử dụng evidence sai và regression tests.

### Bằng chứng phục dựng khác log gốc

Một snapshot đọc hôm nay có thể hỗ trợ tái dựng trạng thái hôm qua khi có căn cứ; nó **không tương đương một event đã thực sự được ghi hôm qua**. Chain-of-custody cần thể hiện điều đó.

## 39. Metrics và báo cáo có giới hạn

| Metric | Câu hỏi |
| --- | --- |
| `lifecycle_evidence_coverage` | Bao nhiêu assets/activities có requirements và owner? |
| `evidence_schema_conformance` | Producer tuân allowlist đến đâu? |
| `untrusted_event_count` | Events không xác thực nguồn? |
| `evidence_ingest_lag` | Độ trễ từ occurrence đến receipt? |
| `evidence_gap_backlog` | Phạm vi thiếu target/event/verification? |
| `deletion_target_unverified` | Targets UNKNOWN/PENDING/FAILED? |
| `processor_ack_pending` | Bên nhận nào chưa xác nhận? |
| `backup_restore_gate_failures` | Restore nào chưa áp ledger? |
| `stale_revision_events` | Replay nguy cơ hồi sinh dữ liệu? |
| `policy_version_drift` | Producer dùng version không được duyệt? |
| `label_propagation_pending` | Derived assets chưa cập nhật nhãn? |
| `egress_without_recipient_contract` | Luồng chuyển chưa có contract? |
| `raw_value_in_evidence_alerts` | Evidence vô tình chứa raw? |
| `false_verified_claims` | Report hoàn tất bị verifier bác? |
| `evidence_reconstruction_count` | Sự kiện nào đã phục dựng? |
| `evidence_retention_overdue` | Bằng chứng giữ quá hạn? |
| `restricted_evidence_access` | Ai đọc/export evidence nhạy cảm? |
| `synthetic_contract_test_failures` | Test canary bắt được đường rò nào? |

### Ví dụ báo cáo

```text
Scope: RESTRICTED_IDENTITY / approved cases
Period: November 2026

Requests accepted: 120
Eligibility reviewed: 120
Primary target verified: 116
Derived targets verified within scope: 108
Processor ACK pending: 9
Backup lifecycle pending: 15
Cases closed with scope: 97
Coverage gaps requiring review: 4

Definitions: các trạng thái có thể giao nhau theo target.
Không suy ra 120 requests đã xóa sạch mọi bản sao.
```

Các số là **minh họa giả lập**, không phải dữ liệu thật. Báo cáo cần mẫu số, định nghĩa, thời điểm, scope, pending và ngoại lệ rõ; tránh một chỉ số “100% compliant” chỉ vì mọi request đã được tiếp nhận.

## 40. Lộ trình triển khai lifecycle evidence

### Pha A: câu hỏi cần chứng minh

1. Inventory assets, sources, derived copies và processors.
2. Ghi evidence questions cho collection, access, sharing, retention, deletion và restore.
3. Ưu tiên các risk classes như credential, identity, cross-tenant, processor.
4. Chọn evidence requirements và target-specific verification.
5. Xác định owner, quyền và retention riêng; không log raw mặc định.

### Pha B: hợp đồng và kiến trúc

6. Version event schemas, policy refs và field allowlists.
7. Tách decision, execution, verification và recipient acknowledgments.
8. Thiết kế asset refs, correlation và lineage theo purpose.
9. Xác thực producer/workload identity và quyền emit.
10. Dùng transactional outbox/durable ingest khi cần.
11. Áp collector validation, dedup và metadata-only errors.
12. Chọn integrity/checkpoint/chain-of-custody phù hợp threat model.
13. Xây deletion manifest/per-target states và vendor reconciliation.
14. Tích hợp backup restore gate và stale-replay protections.

### Pha C: kiểm thử và vận hành

15. Test synthetic canary, invalid payload, rights và missing events.
16. Test outages, duplicates, ordering, revision và policy drift.
17. Đối chiếu dashboards với target state thực.
18. Alert evidence gaps và pending vượt deadline đã duyệt.
19. Review quyền đọc/export evidence và processor copies.
20. Kiểm current evidence sau reclassification, restore và reindex.
21. Di chuyển legacy logs theo retention; không dump raw vào registry.
22. Diễn tập restore và tái áp deletion ledger trước serving.
23. Review khi schema, purpose, label, AI provider hoặc storage đổi.
24. Ghi rõ unresolved limitations và accountability.

**Không triển khai bằng cách bật debug logging toàn hệ thống.** Việc đó tạo thêm raw data trong khi chưa chứng minh được mục đích, quyền, kết quả và scope thực.

## 41. Những lỗi thiết kế phổ biến

1. **Coi YAML policy là evidence thực thi**.
2. **Coi API 202/200 là mọi bản đã hoàn tất**.
3. **Gộp request, decision và verification thành `success=true`**.
4. **Chỉ ghi chứng cứ lúc delete**, không có collection/access/sharing.
5. **Không có lineage**, bỏ sót OCR, BI, search, RAG, export.
6. **Không lưu policy version**, không giải thích được quyết định cũ.
7. **Dùng email hoặc số định danh làm correlation ID**, sao PII vào registry.
8. **Không xác thực producer**, client tự gửi `verified=true`.
9. **Hash event rồi coi nội dung là đúng**, bỏ semantic verification.
10. **Hash chain thiếu protected anchor**, dễ bị dựng lại khi attacker nắm mọi bản.
11. **Không quản trị khóa ký**, mất trust anchor.
12. **Coi chữ ký bảo đảm completeness**, không nhận ra events bị bỏ sót.
13. **Coi WORM là lý do giữ raw mãi mãi**, không có retention policy.
14. **Coi database commit là mọi bản đã xóa**, bỏ replica/vendor/backup.
15. **Không phân biệt occurred/recorded/verified timestamps**.
16. **Dùng wall-clock order cho distributed events**, bỏ qua replay.
17. **Không xử lý duplicate**, đếm sai số thao tác.
18. **Lấy event tới sau làm current state** dù source revision cũ.
19. **Không reopen evidence khi restore hồi sinh dữ liệu**.
20. **Index trả zero hits được coi physical erasure**, thiếu backup check.
21. **Object delete marker được xem là xóa mọi version**.
22. **Tombstone trong queue được xem là xóa mọi subscriber copy**.
23. **Evidence chứa raw request**, biến registry thành kho PII.
24. **Schema reject rồi log nguyên payload**, vô hiệu minimization.
25. **Evidence không có retention**, giữ linkable metadata vô hạn.
26. **Lưu full actor profile trong audit**, vượt mục đích.
27. **Mọi admin đọc mọi tenant evidence**, thiếu need-to-know.
28. **Export evidence bulk không có recipient review**.
29. **Không ghi field-set/recipient contract**, không chứng minh minimization.
30. **PROCESSOR_RECEIVED bị coi PROCESSOR_DELETED**.
31. **Không đối soát subprocessor và offline files**, báo all-copies-deleted.
32. **Không ghi hold exception**, xóa nhầm hoặc giữ quá rộng.
33. **Backup restore không áp deletion ledger**, dữ liệu tái xuất.
34. **Checker thiếu quyền nhưng trả PASS**, verification sai.
35. **Không nêu verification method**, không biết đã kiểm điều gì.
36. **Một lần verify được coi vĩnh viễn**, không giám sát stale events.
37. **Trộn synthetic test với production events**, báo cáo sai.
38. **Hash email rồi gọi anonymous**, còn dictionary/linkability.
39. **Masking được coi đủ quyền chia sẻ**, bỏ purpose/recipient.
40. **Reconstructed event được ghi như log gốc**, phá chain-of-custody.
41. **Không review schema mới của SDK/vendor**, coverage âm thầm giảm.
42. **Chỉ tin dashboard tự khai**, không đối soát target.
43. **Thiếu UNKNOWN/NOT_APPLICABLE**, ép mọi trạng thái xanh/đỏ.
44. **Collector outage bị coi đã deletion success**, thiếu chứng cứ.
45. **Thiếu source revision**, kiểm đúng ID nhưng sai version.
46. **Giữ mapping tra raw dưới tên evidence**, phá retention.
47. **Không tách retention nguồn và audit metadata**.
48. **Không biết bản sao ở đâu nhưng tự chứng nhận toàn vòng đời**.
49. **Attestation không ghi giới hạn**, tạo mức chắc chắn giả.
50. **Không có owner cho evidence gap**, pending vô thời hạn.

## 42. Bài thực hành tổng hợp: lifecycle evidence cho hệ hỗ trợ và xác minh

Một nền tảng giả lập có các tài sản:

- **A — Customer profile:** email, phone, address, account ref.
- **B — Support case:** ticket, status, assignment, tenant.
- **C — Identity document:** ảnh giấy tờ cho workflow xác minh.
- **D — OCR text:** nội dung trích từ C.
- **E — Verification status:** kết quả nghiệp vụ được phép sử dụng.
- **F — Search/RAG:** index, chunks, embeddings, retrieval cache.
- **G — Export/partner:** CSV/PDF, webhook và bản bên nhận.
- **H — Telemetry:** logs, metrics, traces, incident alerts.
- **I — Backup/test:** snapshots, CI fixtures, staging.
- **J — Processors:** vendor OCR, AI provider, subprocessor.
- **K — Policy registry:** labels, purpose, retention, holds, sharing contracts.
- **L — Evidence registry:** decisions, executions, verifications, attestations.

### Sự kiện theo thời gian

1. A/B/C được nhập; C lúc đầu mang nhãn `INTERNAL` do classifier chưa nhận dạng ảnh.
2. Reviewer nâng nhãn C thành `RESTRICTED`.
3. OCR tạo D; F có chunk từ source revision cũ.
4. Agent chỉ được xem E nhưng API debug ghi raw D vào H.
5. G gửi status cho partner, nhưng webhook thêm reference tới C ngoài contract.
6. Mục đích C/D kết thúc, retention đến hạn và deletion request được tiếp nhận.
7. Primary DB báo delete success; object store versioning vẫn còn older versions.
8. Search F invalidated, nhưng delayed CDC update có nguy cơ reinsert.
9. Processor J báo đã nhận yêu cầu xóa, chưa xác nhận backup/subprocessor.
10. Snapshot I restore làm raw C xuất hiện trong staging.
11. L chỉ có `DELETE_SUCCESS` self-report, chưa có verifier độc lập.
12. Auditor hỏi “mọi bản C/D đã xóa chưa?”; nhân viên muốn tải full H để kiểm.

### Nhiệm vụ

1. Lập evidence map theo lifecycle cho A–L: owner, purpose, source, target và quyền.
2. Phân loại các sự kiện thành **intent/request/decision/execution/verification/acknowledgment/attestation**.
3. Nêu evidence cho **reclassification** và việc đánh giá lại F/G.
4. Thiết kế field-set/recipient evidence chứng minh webhook chỉ gửi E/caseRef đúng scope.
5. Mô tả xử lý raw D ở H mà không copy vào registry và ticket rộng quyền.
6. Viết evidence requirement, schema và retention riêng cho C/D.
7. Tạo target manifest gồm primary, object versions, cache/index, processor, backup, test và export.
8. Giải thích vì sao `DELETE_SUCCESS` không phải toàn hệ thống hoàn tất.
9. Thiết kế per-target outcome khi J/I và replay risk còn pending.
10. Xây restore gate và evidence cho việc tái áp deletion ledger.
11. Chọn integrity/chain-of-custody controls phù hợp.
12. Lập ba test dương, sáu test âm, hai test processor/restore và một synthetic canary.
13. Viết báo cáo kiểm toán có **giới hạn và pending**.
14. Chỉ rõ ai có quyền đọc và giữ L bao lâu theo căn cứ riêng.

### Hướng giải

| Vấn đề | Bằng chứng cần | Kết luận |
| --- | --- | --- |
| C gắn nhãn sai | Reviewer, rule/model version, effective label | Reclassification recorded, downstream review pending |
| D sinh từ C | Provenance và source revision | Cần derived target riêng |
| F còn chunk cũ | Index/replay verification | Không coi xóa nguồn là đủ |
| H có raw OCR | Exposure finding và incident scope | Restrict/handle copies theo policy |
| G gửi quá field | Recipient contract, schema và egress test | `ALLOW` chưa chứng minh payload đúng |
| Primary DELETE success | DB execution record | Cần target verification |
| Object versioning | Version inventory và access checks | Delete marker không đủ |
| Delayed CDC | Tombstone/source version test | Chặn stale recreation |
| Processor đã nhận | Recipient receipt | `ACK/COMPLETION_PENDING` |
| Restore snapshot | Quarantine, ledger, verification | Không mở serving trước reconcile |
| Registry chỉ self-report | Source trust và independent check | Evidence gap |
| Auditor xin raw log | Scoped restricted review | Không bulk export PII vô cớ |

**Ba test dương:** Nâng nhãn C phát đúng event và trigger review F/G; status webhook đúng recipient/field contract; deletion manifest có verification refs cho các target hoàn tất.

**Sáu test âm:** raw OCR vào evidence; tenant khác đọc case; delete marker bị coi all versions removed; CDC reinsert source cũ; `PROCESSOR_RECEIVED` bị coi `PROCESSOR_DELETED`; checker thiếu quyền nhưng PASS; self-reported success thành attestation; raw AI trace bị giữ vô hạn.

**Restore test:** snapshot chứa C không được phục vụ trước khi apply ledger. **Processor test:** backup/subprocessor chưa ACK phải pending. **Canary test:** fake document/token không xuất hiện trong evidence registry hoặc alert ngoài contract.

### Báo cáo minh họa

```text
Scope: DOC-EXAMPLE-104 và derived assets được inventory.
Basis: retention policy version đã duyệt và authoritative hold check.

Đã có:
- Eligibility decision đúng tenant/asset scope.
- Một thao tác primary delete được ghi nhận.
- Search invalidation có kết quả trong scope đã kiểm.

Còn thiếu/chờ:
- Old object versions và kiểm access paths.
- Stale CDC replay safeguards.
- Processor backup/subprocessor confirmation.
- Restore reconciliation và raw telemetry H.

Overall: DOWNSTREAM_RECONCILING.
Chưa đủ chứng cứ để kết luận ALL_COPIES_DELETED.
```

Đây là báo cáo giả lập, **không phải chứng nhận tuân thủ thực tế**.

## 43. Câu hỏi tự kiểm tra

1. File `retention_days` có chứng minh dữ liệu đã dọn đúng hạn không?
2. Log `DELETE_REQUESTED` có đồng nghĩa primary đã xóa không?
3. Chữ ký số của event sai có làm nội dung event đúng không?
4. Hash email có tự biến giá trị thành anonymous không?
5. Query zero rows có đủ chứng minh không còn backup/cache/replica không?
6. `PROCESSOR_RECEIVED` có chứng minh subprocessor đã xóa không?
7. Registry không có raw payload vẫn có thể chứa metadata liên kết tới người không?
8. Bằng chứng cần tách decision, execution và verification không?
9. Restore có thể làm evidence verification trước đây trở nên stale không?
10. Có thể giữ metadata chứng minh xóa theo retention riêng mà không giữ ảnh/OCR không?
11. Checker thiếu quyền hoặc vendor không phản hồi nên ghi UNKNOWN/PENDING không?
12. Hash chain không có protected anchor có bảo đảm phát hiện mọi sửa đổi không?
13. Timestamp mới hơn có luôn là source revision mới hơn không?
14. Synthetic canary có thay thế hoàn toàn inventory/processor evidence không?
15. Schema validation fail có nên log raw event bị từ chối không?

**Đáp án:** Câu 1–6 và 12–15 là **không**; câu 7–11 là **có**. Mỗi kết luận phải có **nguồn, phiên bản, scope, thời điểm, cách kiểm chứng và giới hạn**.

## Ghi nhớ

**Lifecycle evidence không phải kho log khổng lồ hoặc một dashboard toàn màu xanh.** Đây là hệ thống **chứng minh có thể truy nguyên** rằng phân loại, thu thập, sử dụng, chia sẻ, retention, hạn chế và xóa được quyết định/thực thi **theo purpose, classification, quyền, tenant và policy đã duyệt**. Tách **intent → request → decision → execution → verification → recipient acknowledgment → attestation**, liên kết với **source revision, policy version, actor, target, thời gian, method và evidence ref**. Bảo vệ evidence bằng **producer authentication, provenance, integrity, chain-of-custody, need-to-know và retention riêng**; không đưa raw PII, credential, OCR text hay AI prompt vào registry. **Một lệnh, ACK, chữ ký hoặc truy vấn không tìm thấy không chứng minh mọi bản sao đã được xử lý.** Đối soát **primary, replica, cache, search/BI, log, OCR/RAG/AI, processor, test và backup restore**, duy trì trạng thái **UNKNOWN/PENDING/EXCEPTION** cùng bằng chứng hợp lệ. Mục tiêu cuối cùng là **đưa ra kết luận đúng với điều đã kiểm chứng, kể cả khi kết luận đó là chưa đủ bằng chứng để tuyên bố hoàn tất**.
