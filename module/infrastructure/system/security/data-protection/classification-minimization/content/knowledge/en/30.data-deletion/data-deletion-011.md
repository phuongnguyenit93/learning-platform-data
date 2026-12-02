# Deletion evidence: Chứng cứ xóa dữ liệu có thể kiểm tra trong toàn bộ vòng đời

Một khách hàng yêu cầu xóa dữ liệu liên hệ không còn cần thiết trong nền tảng đặt lịch. Bộ phận hỗ trợ thấy API trả **HTTP 200**, hệ thống vận hành thấy job **SUCCESS**, và database báo đã xóa 12 bản ghi. Tuy nhiên, email vẫn xuất hiện trong search index, bản xuất CSV trước đó còn ở object storage, một notification retry queue chưa hết hạn, và bản backup cũ có thể khôi phục lại dữ liệu. Nếu báo với khách hàng rằng “mọi dữ liệu đã được xóa hoàn toàn”, kết luận ấy không có đủ bằng chứng.

**Deletion evidence** là **tập hợp bằng chứng có nguồn gốc, phạm vi, thời điểm, chính sách và kết quả xác minh rõ ràng** chứng minh **những hành động xử lý dữ liệu đã được thực hiện đến đâu** tại từng nơi lưu hoặc bên nhận được xác định. Chứng cứ có thể bao gồm manifest, quyết định đủ điều kiện, log thực thi đã giảm dữ liệu, số lượng/định danh tham chiếu được đối soát, kết quả kiểm tra, attestation của nhà cung cấp và bài kiểm thử khôi phục. Nó **không phải một trạng thái SUCCESS đơn lẻ**, và cũng không phải lời hứa rằng không còn bất kỳ bit dữ liệu nào trong vũ trụ.

Bài thuộc chương **Data deletion** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, trong đó người học quản trị phân loại và tối thiểu hóa dữ liệu: từ kiểm kê, nhãn nhạy cảm, mục đích và phạm vi chia sẻ đến masking, retention, xóa, bảo vệ logs, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. Không có **SPECIAL_NOTE** bổ sung cho bài này.

Sau bài học, người học có thể:

- Phân biệt **deletion request, approval, execution, acknowledgment, verification, attestation và closure**.
- Thiết kế **deletion claim có phạm vi** gồm đối tượng, record cohort, nơi lưu, bản sao, policy, thời gian và phương pháp xóa.
- Xác định bằng chứng tại **primary database, caches, queues/DLQ, object versions, logs, BI, search/AI/RAG, vendor và backup/restore**.
- Đặt **retention, legal hold, purpose limitation, role và quyền thực thi** trước thao tác không thể đảo ngược.
- Xây **deletion manifest, evidence schema, trạng thái theo từng dependency, audit trail và kiểm chứng độc lập**.
- Thiết kế retry/idempotency, chống race condition, TTL/compaction, tombstone, restore replay và phạm vi kiểm chứng.
- Hiểu giới hạn của **cryptographic erasure, logical deletion, overwrite, purge, hash, digital signature và vendor attestation**.
- Viết policy YAML, SQL, Spring Boot Java, JSON, pseudocode, Mermaid, runbook, threat model, test suite và checklist.
- Giao tiếp trạng thái xóa một cách chính xác: **VERIFIED_FOR_SCOPE, PARTIAL, UNKNOWN, RETAINED_ON_HOLD**.

> **Giới hạn:** Mỗi tổ chức phải xác định chính sách retention, nghĩa vụ giữ, tiêu chuẩn xử lý và quyền của chủ thể dữ liệu theo luật, hợp đồng và hệ thống thực tế. Các mốc, định danh và tiêu chí trong bài chỉ là ví dụ kỹ thuật; không tạo thời hạn pháp lý hoặc bảo đảm có thể xóa tức thời mọi dữ liệu trong backup/processor.

## 1. Vì sao “đã chạy lệnh xóa” không đủ?

Xem một chuỗi sự kiện:

~~~text
2026-11-30 09:00  Customer request accepted
2026-11-30 09:02  Retention/hold/scope review approved
2026-11-30 09:04  Primary DELETE executed, 12 rows affected
2026-11-30 09:05  Cache invalidation acknowledged
2026-11-30 09:05  Search delete event queued
2026-11-30 09:07  Search consumer failed
2026-11-30 09:10  Vendor deletion request sent
2026-11-30 09:15  Vendor acknowledged request
2026-11-30 09:20  Backup policy/restore safeguard verified
~~~

Nếu đặt trạng thái tổng **COMPLETED** vào 09:04, ta đã nhầm **primary execution** thành **end-to-end verification**. Một hệ thống trung thực phải ghi kết quả riêng:

| Thành phần | Sự kiện | Kết luận có thể đưa ra |
|---|---|---|
| API | Request accepted | Đã tiếp nhận, chưa xóa |
| Retention reviewer | Scope eligible, no active hold | Đủ điều kiện theo policy và thông tin đang có |
| Primary DB | Delete committed, reconciliation passed | Xóa được phạm vi primary đã kiểm tra |
| Cache | Invalidation acknowledged; read negative | Không tìm thấy qua đường kiểm tra đã xác định |
| Search | Consumer failed | **FAILED/PARTIAL** |
| Vendor | Received request | **ACKNOWLEDGED**, không phải đã xóa |
| Backup | Restore test chưa chạy | Không khẳng định toàn bộ restore path an toàn |

**Deletion evidence là một chuỗi nhận định có điều kiện và chứng cứ**, không phải một cờ Boolean duy nhất.

### 1.1. Những câu hỏi nền tảng

1. **Xóa cái gì?** Asset, record, tenant, field, source version nào?
2. **Tại sao được xóa?** Mục đích hết, retention trigger, yêu cầu hợp lệ hay quy trình khác?
3. **Ai có thẩm quyền?** Owner, reviewer, executor và auditor?
4. **Xóa bằng cách nào?** Hard delete, field removal, sanitization, crypto erasure?
5. **Xóa ở đâu?** Primary, replica, caches, downstream, vendor và backup?
6. **Khi nào?** Request, execution, verification, expiry?
7. **Dựa vào bằng chứng nào?** Transaction result, negative lookup, reconciliation, attestation, restore?
8. **Giới hạn khẳng định là gì?** Bản copy không thể quét, backup chưa hết retention, bên nhận chưa phản hồi?

### 1.2. “Không tìm thấy” cũng cần hiểu đúng

Một API trả **404** có thể do ACL từ chối, index chưa cập nhật, request sai ID, service lỗi hoặc dữ liệu đã thực sự bị xử lý. Vì thế, **negative lookup** chỉ là bằng chứng hữu ích khi:

- Query kiểm tra đúng scope và source/version.
- Test identity có quyền xác minh, không bị access denial che khuất.
- Nguồn kiểm tra tương ứng với storage mục tiêu.
- Không còn transaction/replica lag chưa xử lý.
- Có đối soát với execution và manifest.
- Kết quả được lưu dưới dạng metadata an toàn.

Không coi một HTTP 404 từ UI là bằng chứng vật lý không còn data.

## 2. Deletion evidence và những khái niệm dễ nhầm

| Khái niệm | Thực chất | Không chứng minh điều gì |
|---|---|---|
| **Request receipt** | Yêu cầu đã được tiếp nhận | Chưa có thao tác xóa |
| **Eligibility decision** | Đủ điều kiện theo purpose/retention/hold | Chưa xóa |
| **Job scheduled** | Đã đưa vào hàng chờ | Chưa chắc worker chạy |
| **Worker ACK** | Worker đã nhận message | Chưa chắc commit |
| **Database commit** | Thay đổi đã commit ở primary | Không chắc replicas, logs, backups, exports |
| **Logical deletion** | Đánh dấu deleted/ẩn khỏi UI | Dữ liệu có thể còn trong table và storage |
| **Physical removal** | Loại đối tượng khỏi logical store theo cơ chế hỗ trợ | Storage blocks/copies có thể còn |
| **Anonymization** | Biến đổi dữ liệu để giảm/loại khả năng nhận diện theo đánh giá | Không giống xóa; phải chứng minh tiêu chí |
| **Cryptographic erasure** | Vô hiệu hóa vật liệu khóa theo thiết kế phù hợp | Không áp dụng nếu còn plaintext/copy/key khác |
| **Attestation** | Tuyên bố của executor/vendor | Mức tin cậy phụ thuộc phạm vi/bằng chứng |
| **Integrity signature** | Chứng minh artifact không bị thay từ lúc ký | Không chứng minh hành động thực sự đã xảy ra |
| **Verification** | Kiểm tra thực tế trong phạm vi định nghĩa | Không bao phủ mọi nơi không có trong scope |
| **Closure** | Kết thúc workflow theo tiêu chí | Có thể có ngoại lệ được ghi rõ |

### 2.1. Chứng cứ và bảo đảm tuyệt đối là hai việc khác nhau

Trong môi trường phân tán, khó chứng minh **mọi bản sao vật lý** đã bị xóa tuyệt đối. Chứng cứ tốt mô tả:

- Phương pháp và guarantee của từng hệ thống.
- Phạm vi tài sản đã kiểm kê.
- Hạn chế của consistency, vendor, cloud hay backup.
- Cơ chế kiểm tra có thể tái lập.
- Những chỗ **UNKNOWN** được quản lý.
- Thời điểm kết luận có hiệu lực.

Chính sách có thể chấp nhận một số cơ chế giữ backup hạn chế theo nghĩa vụ/kiến trúc, nhưng không được nói **“instant physical erase of all copies”** nếu không thể xác minh.

## 3. Mô hình “deletion claim”: khẳng định điều gì cho ai?

Một claim có thể viết:

> “Theo policy BOOKING_RETENTION_V3, hệ thống đã xử lý bản ghi thuộc cohort C trong primary database, cache và search index. Các tác vụ tại ba nơi đã được kiểm tra đến ngày 30-11-2026; bản vendor vẫn ở trạng thái chờ xác nhận, backup sẽ tuân thủ chính sách riêng và phải áp lại deletion ledger khi restore.”

Câu này khác nhiều so với:

> “Đã xóa sạch toàn bộ dữ liệu của khách hàng.”

### 3.1. Các trường của claim

| Field | Câu hỏi |
|---|---|
| Claim ID/version | Phiên bản bằng chứng nào đang được xem? |
| Asset/record scope | Cohort nào, tenant nào, trường/bản nào? |
| Data category/classification | Có PII/secret và độ nhạy nào? |
| Legal/purpose basis ref | Vì sao được/không được xử lý? |
| Source version | Bản ghi được quyết định trên snapshot nào? |
| Requested action | DELETE, ANONYMIZE, REDACT, RETAIN... |
| Effective method | Cơ chế thực tế tại mỗi sink là gì? |
| Copy dependencies | Những nơi/bên nhận nào thuộc phạm vi? |
| Verification method | Query, checksum, attestation, restore test nào? |
| Outcome and confidence | VERIFIED_FOR_SCOPE, PARTIAL, UNKNOWN... |
| Exception/hold refs | Phần nào không thể xử lý lúc này? |
| Evidence refs | Truy tới log/manifest/approval mà không đính kèm raw PII |
| Owner/reviewer | Ai nhận trách nhiệm và kiểm tra? |
| Timestamp | Request, commit, verify, sign-off? |
| Limitations | Những gì chưa kiểm chứng, không thể kiểm chứng? |

### 3.2. Phạm vi bằng chứng phải có định danh ổn định

Nếu chỉ ghi “đã xóa 12 rows” mà không ràng buộc với cohort/source version, cùng số lượng có thể là **12 bản ghi khác**. Cần **scoped reference**, manifest fingerprint hoặc cơ chế tương đương được bảo vệ; không nhất thiết lưu email/ID cá nhân thô trong public audit logs.

### 3.3. Trạng thái có tính thời điểm

Một kết quả **VERIFIED_AT_T** có thể bị vô hiệu nếu sau đó:

- CDC replay đưa record về.
- Restore snapshot cũ mở lại API.
- Import từ vendor tạo bản mới.
- Một service chưa cập nhật policy.
- Cache đã bị nạp lại từ source lỗi thời.

Lifecycle review nên có **recontamination monitoring** hoặc kiểm tra lại khi có restore/replay/migration.

## 4. Những cấp độ bằng chứng

Một taxonomy để giao tiếp, không phải tiêu chuẩn pháp lý phổ quát:

| Mức minh họa | Bằng chứng | Cách ghi chính xác |
|---|---|---|
| L0 | User/API nhận yêu cầu | REQUEST_ACCEPTED |
| L1 | Policy decision + approval + manifest | ELIGIBLE/APPROVED |
| L2 | Executor log + transaction/job completed | EXECUTED_FOR_SINK |
| L3 | Reconciliation, negative reads, replica/consumer checks | VERIFIED_FOR_SINK_SCOPE |
| L4 | Downstream/vendor/restore evidence theo scope | VERIFIED_FOR_DECLARED_COPIES |
| Exception | Một hoặc nhiều dependency thiếu/hold | PARTIAL/UNKNOWN/RETAINED_ON_HOLD |

Mức cao hơn không phải lúc nào cũng khả thi và không thể dùng nó thay việc xét **quyền xóa**. Ví dụ việc xóa một raw report sai mục đích dù khẩn cấp vẫn cần được xử lý có thẩm quyền, không tự dùng “trạng thái L4” để biện minh vi phạm hold.

### 4.1. Không chấm điểm “đã xóa” bằng số nơi phản hồi

Nếu 6/7 sink trả SUCCESS nhưng sink thứ bảy giữ backup plaintext chứa toàn bộ dữ liệu, kết quả không thể tự tính **86% dữ liệu đã xóa**. Percentage theo số hệ thống chỉ là chỉ báo vận hành; quyết định closure phải dựa trên **risk, scope và tiêu chí đầy đủ theo policy**.

## 5. Phạm vi xóa: source, bản sao và dữ liệu dẫn xuất

~~~mermaid
flowchart TD
    A["Source asset: booking contact"] --> B["Primary database / replicas"]
    A --> C["Application caches"]
    A --> D["Events / message brokers / DLQ"]
    A --> E["BI / raw staging / reports"]
    A --> F["Attachments / object versions"]
    A --> G["Search / OCR / RAG chunks / embeddings"]
    A --> H["Logs / traces / analytics SDK"]
    A --> I["Notification or export vendor"]
    B --> J["Backup / snapshots / DR replicas"]
    C --> K["Local / edge caches"]
    E --> L["Downloaded exports / shared links"]
    I --> M["Vendor subprocessors / retention"]
    F --> N["CDN / preview / thumbnails"]
~~~

**Đường dữ liệu thực tế có thể khác sơ đồ**, nhưng mỗi bản sao đã biết phải có:

- Asset/source reference.
- Technical owner hoặc processor/recipient.
- Purpose và classification.
- Retention/disposal method.
- Trigger được dùng.
- Execution evidence interface.
- Verification và limitations.
- Restore/replay behavior.
- Escalation nếu không thực thi được.

### 5.1. Source deletion không tự động purge mọi derivative

Nếu một PDF có OCR text, search chunks và vector embeddings, xóa PDF gốc không bảo đảm index không trả nội dung cũ. Một bản report có cột email đã bị bỏ trong schema mới không tự xóa CSV cũ ở vendor hoặc shared object storage.

### 5.2. Bản sao “không xác định” cũng là trạng thái cần quản lý

Nếu không biết một SDK analytics hoặc service mới đã copy email chưa, chưa thể ghi **NO_COPY_EXISTS**. Nên dùng **UNKNOWN_COPY_COVERAGE**, điều tra theo data map, egress logs, schemas và contracts; hạn chế phát dữ liệu mới khi cần.

## 6. Chuỗi quyết định và vòng đời evidence

~~~mermaid
flowchart TD
    A["Deletion request / approved retention event"] --> B["Authenticate + verify scope"]
    B --> C["Purpose, retention, hold / legal review"]
    C --> D{"Eligible and authorized?"}
    D -- "Không/không rõ" --> E["DENY / RETAIN_RESTRICTED / REVIEW"]
    D -- "Có" --> F["Create signed/versioned manifest"]
    F --> G["Resolve known copy dependencies"]
    G --> H["Dispatch scoped idempotent tasks"]
    H --> I["Per-sink execution receipts"]
    I --> J["Per-sink verification and reconciliation"]
    J --> K{"All required evidence available?"}
    K -- "Không" --> L["PARTIAL / UNKNOWN + retry/escalate"]
    L --> J
    K -- "Có" --> M["Owner/reviewer sign-off for scope"]
    M --> N["Evidence artifact + closure"]
    N --> O["Restore/replay monitoring"]
~~~

### 6.1. State machine gợi ý

~~~text
RECEIVED
  -> VALIDATING
  -> DENIED | RETAINED_ON_HOLD | ELIGIBLE
  -> APPROVED
  -> MANIFESTED
  -> DISPATCHED
  -> EXECUTING
  -> RECONCILING
  -> VERIFIED_FOR_SCOPE | PARTIAL | FAILED | UNKNOWN
  -> CLOSED_WITH_EXPLICIT_LIMITATIONS
~~~

**Không được tự chuyển thẳng RECEIVED → VERIFIED**. Những quyết định như hold có thể khiến một phần data cần được giữ và phần khác được phép xóa; cần scope và trạng thái đủ chi tiết.

### 6.2. Không để Retry làm sai thời điểm quyết định

Một job có thể chờ nhiều ngày. Trước thao tác không thể đảo ngược, phải kiểm tra lại **source version, current hold, current purpose/retention rule, ownership/authorization và approval expiry**. Approval được cấp cho cohort A không tự có hiệu lực với cohort B sau khi thay file hoặc thay tenant.

## 7. Deletion manifest: tài liệu gốc của workflow

Manifest là **bản mô tả được kiểm soát** xác định yêu cầu xử lý và các đích cần đạt. Nó không nên chứa raw payload nhạy cảm chỉ để công cụ chạy lại.

Ví dụ:

~~~json
{
  "manifestRef": "delete-manifest-demo-042",
  "assetRef": "booking/contact",
  "recordScopeRef": "verified-cohort-demo-018",
  "sourceSnapshotVersion": 25,
  "requestedAction": "DELETE",
  "approvedPolicyRef": "CONTACT_RETENTION_V3",
  "policyVersion": 3,
  "approvalRef": "authorized-deletion-review-demo-10",
  "holdCheckRef": "hold-check-demo-11",
  "createdAt": "2026-11-30T08:00:00Z",
  "deadlinePolicyRef": "DELETION_EXECUTION_SLO_V2",
  "dependencies": [
    {
      "copyRef": "booking-primary",
      "executorRef": "booking-retention-worker",
      "methodRef": "APPROVED_RECORD_DELETE_V2"
    },
    {
      "copyRef": "booking-cache",
      "executorRef": "cache-purge-worker",
      "methodRef": "INVALIDATE_BY_SOURCE_REF"
    },
    {
      "copyRef": "booking-search",
      "executorRef": "search-index-worker",
      "methodRef": "REMOVE_CHUNKS_BY_LINEAGE"
    },
    {
      "copyRef": "notification-vendor",
      "executorRef": "vendor-contract-workflow",
      "methodRef": "REQUEST_AND_RECONCILE"
    },
    {
      "copyRef": "booking-backup",
      "executorRef": "backup-policy-workflow",
      "methodRef": "APPROVED_RETENTION_AND_RESTORE_CONTROLS"
    }
  ],
  "initialStatus": "APPROVED_PENDING_EXECUTION"
}
~~~

### 7.1. Manifest phải “đóng băng” đúng điều gì?

- Request/asset/purpose/scope tại thời điểm duyệt.
- Policy, approver, hold check và version.
- Danh sách dependencies đã biết.
- Deletion method và executor cho từng nơi.
- Idempotency keys và retry semantics.
- Phương pháp kiểm chứng.
- Những exceptions được chấp nhận có thời hạn.
- Những trường hợp phải dừng và đánh giá lại.

Nếu có dependency mới phát hiện trong khi job đang chạy, không nên sửa manifest đã ký mà không có lịch sử. Có thể tạo **version/amendment** với reviewer và re-evaluation, giữ provenance của các phiên bản trước.

### 7.2. Fingerprint không tự chứng minh nội dung đã bị xóa

Một hash của manifest có thể giúp phát hiện manifest bị sửa; nhưng **hash của tài liệu hoặc danh sách record không phải deletion evidence**. Với dữ liệu có không gian giá trị nhỏ như email/phone, bare hash cũng có nguy cơ bị đoán lại. Giữ references an toàn, quyền hạn chế và tối thiểu hóa dữ liệu trong bằng chứng.

## 8. Trust chain: bằng chứng đến từ đâu?

Các tác nhân:

- **Requester:** khách hàng, hệ thống retention hoặc người có quyền gửi yêu cầu.
- **Approver:** chủ thể có thẩm quyền quyết định scope, policy và nghĩa vụ.
- **Orchestrator:** lập manifest, điều phối và đối soát.
- **Executor:** thành phần có quyền kỹ thuật trên một sink.
- **Verifier:** kiểm tra kết quả dựa trên cơ chế được duyệt.
- **Lifecycle/data owner:** ký nhận phạm vi và backlog.
- **Independent auditor:** đánh giá tính đầy đủ, kiểm soát, ngoại lệ.
- **Vendor contact:** cung cấp attestations/status theo hợp đồng.

### 8.1. Phân tách quyền

Một service account có quyền delete không nhất thiết được tự:

- Thay retention duration.
- Gỡ legal hold.
- Mở rộng tenant/record scope.
- Đánh dấu verified mà bỏ qua output checks.
- Sửa audit logs hoặc chứng cứ cũ.

**Least privilege + separation of duties** giúp ngăn sửa chứng cứ để che lỗi.

### 8.2. Nguồn chứng cứ phải có danh tính đáng tin

Một JSON do client tự gửi **deleted=true** là dữ liệu không đáng tin. Cần xác định executor identity (service identity, workload auth), quyền đọc audit, tính toàn vẹn logs và cách gắn receipt với manifest/scope. Với bên thứ ba, hiểu rõ **attestation theo hợp đồng** là gì và còn phần chưa xác minh nào.

### 8.3. Ký số và tamper-evident log

Có thể bảo vệ evidence bằng chữ ký số, lưu append-only, hash chaining, timestamp, quyền hạn chế và retention phù hợp. Nhưng:

- Chữ ký chỉ chứng minh ai/khóa nào đã ký dữ liệu và artifact không bị thay theo mô hình tin cậy; không chứng minh câu khẳng định nội dung là đúng.
- Timestamps cần nguồn đồng hồ đáng tin, không chỉ từ máy client.
- Một hệ log “bất biến” vẫn có thể ghi sai dữ liệu từ đầu.
- Quyền đọc evidence phải hạn chế; không biến audit thành kho bản sao PII không thể xóa.

## 9. Eligibility: phải có quyền xóa trước khi sinh chứng cứ

Một deletion request không tự tạo thẩm quyền hủy mọi record. Cần:

1. Xác minh request và đối tượng/tenant/record scope.
2. Xác định **purpose** còn hoạt động hay không.
3. Kiểm tra retention rule và trigger đã được phê duyệt.
4. Kiểm tra legal hold, nghĩa vụ hợp đồng và điều kiện preservation.
5. Xác định phần được xử lý và phần cần giữ hạn chế.
6. Xác định phương pháp: delete, anonymize, restrict, archive hay deny.
7. Xác minh approver/owner theo policy.
8. Sinh evidence về quyết định mà không lưu raw PII thừa.

### 9.1. Ví dụ trạng thái hỗn hợp

Một yêu cầu liên quan:

- Email marketing không còn purpose → có thể đủ điều kiện xử lý.
- Chứng từ giao dịch còn nghĩa vụ lưu → giữ theo điều kiện với quyền hạn chế.
- Log chẩn đoán không cần raw email → xử lý theo policy.
- Backup không hỗ trợ per-record delete ngay → áp backup lifecycle/restore safeguards được duyệt.

Báo cáo kết quả phải **phân tách theo mục đích và nơi lưu**, không chọn một nhãn “mọi dữ liệu đã xóa” cho cả nhóm.

### 9.2. Không biến hold thành quyền xử lý mới

Một bản ghi được giữ vì hold/retention-only **không có nghĩa** nó tiếp tục được dùng cho analytics/marketing/RAG ngoài mục đích. Evidence cần chứng minh cả **hạn chế sử dụng và quyền**, không chỉ “không xóa”.

## 10. Primary database: bằng chứng xóa đáng tin hơn row count

Giả sử dữ liệu nằm trong PostgreSQL với tenant isolation. Một command đạt 12 affected rows có thể vẫn không đủ nếu:

- WHERE clause chọn sai tenant.
- Query dùng ngày tạo thay cho approved retention trigger.
- Transaction rollback sau khi ghi event SUCCESS.
- Một bảng tham chiếu giữ dữ liệu ở field khác.
- Replica chưa đồng bộ.
- CDC/job nạp lại bản cũ.
- Trigger/cascade tác động ngoài scope.
- Logical delete chỉ đổi cờ nhưng consumer vẫn đọc raw.

### 10.1. Hai bước xác minh

**Execution evidence**: transaction thực sự committed, manifest version, verified cohort và bản ghi nằm trong scope.

**Verification evidence**: kiểm tra quyền/truy vấn đúng nguồn sau commit; các reference trong manifest không còn ở vị trí đã xử lý, relationship cleanup đúng và không thấy reappearance trong cửa sổ/trigger kiểm tra được phê duyệt.

### 10.2. Ví dụ SQL kiểm tra metadata giả định

~~~sql
-- Ví dụ bảng metadata do tổ chức thiết kế, không phải bảng tự có.
SELECT
    copy_ref,
    execution_status,
    verification_status,
    verified_at
FROM deletion_dependency_outcomes
WHERE manifest_ref = :approved_manifest_ref
ORDER BY copy_ref;
~~~

Một truy vấn đúng không tự chứng minh backing store đã xóa. Nó chỉ đọc **trạng thái được báo cáo**; verifier cần kiểm tra bằng cơ chế có quyền trên nguồn tương ứng.

### 10.3. Tránh kiểm chứng sai quyền

Nếu test principal không thể đọc bản ghi, kết quả 0 rows có thể do **Row-Level Security** từ chối. Verifier phải là identity được cấp đúng quyền kiểm chứng, nhưng vẫn giới hạn record scope và không cần xem plaintext khi chỉ cần xác nhận sự tồn tại.

## 11. Cache, replicas, CDC và data reappearance

Một record bị xóa ở primary có thể còn xuất hiện từ:

- Redis cache/near-cache.
- CDN/edge cache.
- Read replica chưa đồng bộ.
- Materialized view.
- Event replay hoặc CDC snapshot cũ.
- Retry queue và DLQ.
- Offline mobile client chưa sync.

### 11.1. Tombstone, version và sự kiện xóa

Một **tombstone** hoặc deletion event theo source/version giúp downstream nhận ra **bản cập nhật cũ không được phép ghi đè quyết định xóa mới hơn**. Thiết kế phải tính đến:

- Event ordering và duplicate delivery.
- Retention/compaction của tombstone.
- Replay từ offset cũ hoặc snapshot lỗi thời.
- Source version/sequence.
- Consumer lag.
- Conflict resolution.
- Idempotency của purge.
- Khả năng kiểm chứng reappearance.

### 11.2. Không coi message ACK là index purge

Nếu consumer ACK message trước khi index commit, chứng cứ “event processed” có thể sai. Dùng result ack sau commit theo đảm bảo của hệ thống, idempotency và negative query đúng collection/index version; những nơi eventually consistent cần cách chờ/kiểm tra lặp trong giới hạn policy.

### 11.3. TTL không đồng nghĩa xóa ngay

TTL là chính sách hết hạn ở một số hệ thống; việc object bị xóa vật lý, replication, snapshots, compaction hoặc visibility có thể khác nhau. Evidence cần ghi phương pháp, thời điểm và giới hạn theo storage thực tế.

## 12. Object storage, versioning, exports, PDF và thumbnails

Một tài liệu có thể có:

- Current object.
- Previous versions.
- Multipart/temp uploads.
- Replicas.
- Access-controlled shared links.
- CDN caches.
- PDF text layer, metadata, embedded files.
- OCR/previews/thumbnails.
- Downloaded exports ở thiết bị cá nhân hoặc vendor.

### 12.1. Delete marker không phải xóa tất cả versions

Trong một hệ thống versioned object storage, xóa theo object key có thể chỉ tạo **delete marker**, còn các phiên bản trước vẫn lưu theo lifecycle. Phương pháp xác minh phải xét **version IDs, retention/immutability, lifecycle policy và backups** theo quyền và scope.

### 12.2. Link revoked không phải file deleted

Thu hồi signed URL, xóa liên kết công khai hoặc chặn truy cập là **access restriction**. Nó không chứng minh dữ liệu đã bị xóa trong object store hoặc không có bản tải xuống. Ghi rõ kết quả đúng như **ACCESS_REVOKED**, không tự ghi **COPY_DELETED**.

### 12.3. Redacted output có thể không đủ

Một PDF có hình chữ nhật đen che email có thể vẫn chứa text layer; điều đó cần **true redaction** và kiểm chứng trước chia sẻ. Nhưng redaction không đồng nghĩa deletion file nguồn. Nếu đã có raw versions/exports, phải theo dõi và xử lý riêng.

## 13. Logs, metrics, traces và hàng chờ

Các bản sao có thể sinh ra ngay cả khi application không chủ ý lưu email:

- Exception messages echo input.
- HTTP access logs có raw URL query.
- SQL tracing chứa bind parameters.
- Event payload trong retry/DLQ.
- Support diagnostic bundle.
- Session replay và telemetry SDK.
- Observability vendor đã nhận traces.

### 13.1. Giảm dữ liệu trước khi ghi là tốt nhất

Deletion evidence khó đạt nếu logs đang giữ raw PII ở hàng trăm services không có lineage. Bắt đầu bằng **structured logging allowlist, bỏ raw payload và field projection**. Với log cũ, dùng policy remediation/retention phù hợp, không chỉ sửa logger cho những lần sau.

### 13.2. Không log nội dung trước và sau xóa để “chứng minh”

Một job in ra:

~~~text
Deleting contactEmail = actual-person-address
Deleted contactEmail = actual-person-address
~~~

sẽ tạo **hai bản sao mới của thông tin cần xử lý**. Evidence an toàn hơn gồm manifest ref, operation, copy ref, counts/verification status được giới hạn và actor/workload reference.

## 14. AI/RAG và dữ liệu dẫn xuất

Một hệ AI có thể tạo:

~~~mermaid
flowchart TD
    A["Source ticket / attachment"] --> B["OCR / parser"]
    B --> C["Chunks + metadata"]
    C --> D["Vector embeddings"]
    C --> E["Search index"]
    D --> F["Retriever + cache"]
    E --> F
    F --> G["Prompt/model context"]
    G --> H["Provider handling / logs / response cache"]
    I["Source deletion or purpose expiry"] --> J["Lineage-based purge workflow"]
    J --> B
    J --> C
    J --> D
    J --> E
    J --> F
    J --> H
    J --> K["Evidence and residual-risk review"]
~~~

### 14.1. Khi nào evidence đủ?

Một flow xử lý có thể cần:

- Source asset/version và danh sách chunk IDs.
- Index/vector collection names và policy versions.
- Deletion API outcome và index consistency check.
- Cache invalidation results.
- Prompt history/log retention theo agreement.
- Provider handling claims và giới hạn kiểm chứng.
- Cơ chế rebuild index từ source đã xử lý.
- Test retrieval âm tính với một identity có quyền trong test scope.

**Xóa một vector ID không chứng minh provider đã xóa prompt từng nhận**, và không có lý do coi embeddings mặc định là dữ liệu vô danh. Việc người dùng không truy vấn được một chunk có thể do ACL thay vì delete; verifier cần phân biệt.

### 14.2. Model weight và training

Nếu dữ liệu từng được dùng trong huấn luyện model, **xóa source hoặc prompt log không tự có nghĩa các ảnh hưởng trong weights đã được loại bỏ**. Phạm vi các biện pháp xử lý cần đánh giá riêng theo kiến trúc, hợp đồng và khả năng kỹ thuật; không hứa “untrain hoàn toàn” khi chưa có phương pháp và evidence được phê duyệt.

## 15. Backup và disaster recovery: bằng chứng ở mức nào?

Backup có thể không hỗ trợ xóa theo từng record ngay. Điều đó không cho phép mặc nhiên khẳng định toàn bộ bản sao đã bị loại bỏ.

### 15.1. Các loại bằng chứng có thể thu

| Loại chứng cứ | Kết luận có thể hỗ trợ |
|---|---|
| Approved backup retention policy | Thời gian/phương pháp xử lý backup được quy định |
| Backup inventory và owner | Biết backup set/vị trí thuộc scope |
| Access controls | Hạn chế truy cập dữ liệu đang giữ |
| Snapshot expiry/deletion receipts | Backup set đã đi qua vòng đời được duyệt |
| Key lifecycle evidence | Quản lý vật liệu khóa theo thiết kế |
| Restore test + deletion ledger | Không tái phục vụ dữ liệu đã xóa sau restore |
| Exceptions/holds | Những set còn phải giữ được ghi rõ |
| Vendor backup attestation | Bên quản lý backup xác nhận xử lý theo thỏa thuận |

### 15.2. Ví dụ workflow restore

~~~mermaid
flowchart TD
    A["Restore từ snapshot cũ"] --> B["Cách ly môi trường phục hồi"]
    B --> C["Load current deletion/hold/policy ledger"]
    C --> D["Reapply authorized deletion, correction, revocations"]
    D --> E["Rebuild cache/index/BI if needed"]
    E --> F["Verify negative tests and allowed-purpose access"]
    F --> G{"Policy and evidence satisfied?"}
    G -- "Không" --> H["Do not reopen / remediate"]
    G -- "Có" --> I["Authorize service reopening"]
~~~

### 15.3. Xóa backup không đồng nghĩa dữ liệu phù hợp hơn

Hủy snapshot hoặc encryption key trái quy trình có thể làm mất khả năng phục hồi dữ liệu **phải giữ hợp lệ**. Cần phối hợp data owner, privacy/legal/records, backup owner và security theo nghĩa vụ cụ thể. “Không thể xóa per-record” cần được ghi rõ và có safeguards trong phạm vi được chấp nhận, không che dấu bằng từ **VERIFIED_ALL**.

## 16. Cryptographic erasure: có bằng chứng phá khóa chưa chắc đủ

**Cryptographic erasure** phụ thuộc dữ liệu được mã hóa bằng vật liệu khóa phù hợp và các đường truy cập plaintext/ciphertext còn lại không thể giải mã sau khi key material bị xử lý theo thiết kế. Cần xem:

- Key hierarchy: DEK/KEK và các bản bọc DEK.
- Các bản backup/escrow/replica của khóa.
- Plaintext copies, exports, cache, logs.
- Các data subject khác dùng chung khóa.
- Hardware/security guarantees và lifecycle của key.
- Khả năng khôi phục sau rotation/retirement.
- Hoạt động giữ bắt buộc và legal hold.
- Methods/evidence của KMS/HSM/vendor.

### 16.1. Rotation không phải erasure

Thay key để mã hóa dữ liệu mới không tự vô hiệu key cũ nếu hệ thống còn dùng nó để decrypt. Một lệnh **disable key** có thể đảo ngược hoặc còn key copies; không đồng nghĩa đã phá hủy theo mô hình cần thiết.

### 16.2. Shared keys tạo rủi ro xóa nhầm

Nếu nhiều tenant/datasets dùng cùng một DEK, phá khóa có thể khiến **dữ liệu còn phải giữ** không thể đọc. Crypto erasure chỉ phù hợp khi isolation, dependencies, policy và thẩm quyền được xác minh.

### 16.3. Đúng mức khẳng định

Một receipt KMS có thể chứng minh **key operation occurred**. Để suy ra dữ liệu không thể đọc, cần thêm **bằng chứng về mã hóa thực sự, thiếu plaintext copies, key isolation, backup material và khả năng khôi phục**. Đây là kết luận hệ thống, không thể chỉ dựa vào một API response.

## 17. Vendor, processors và bên nhận đã tải xuống

Khi dữ liệu được xuất cho bên thứ ba, lifecycle owner nội bộ không thể tự xác minh mọi storage nội bộ của họ. Cần:

- Recipient/contract data schedule.
- Transfer/copy IDs và mục đích.
- Delete/return requirement.
- Subprocessor/backups.
- Hạn trả lời và escalation theo thỏa thuận.
- Attestation/evidence phù hợp.
- Những giới hạn độc lập verification.
- Incident handling khi vendor không phản hồi hoặc phát hiện onward sharing.

### 17.1. Phân biệt trạng thái

| Vendor response | Trạng thái chính xác hơn |
|---|---|
| “We received your email” | REQUEST_ACKNOWLEDGED |
| “Deletion has been scheduled” | SCHEDULED |
| “Job completed for dataset X” | EXECUTION_ATTESTED_FOR_SCOPE |
| Báo cáo có method/coverage/exceptions | ATTESTED_WITH_EVIDENCE |
| Có kiểm tra độc lập theo thỏa thuận | VERIFIED_TO_DEFINED_ASSURANCE |
| Không trả lời | UNKNOWN/PENDING_ESCALATION |

Không thể đưa mọi vendor lên cùng cấp chứng cứ nếu hợp đồng và khả năng kiểm tra khác nhau. **Attestation có thể là bằng chứng đủ theo chính sách trong một số trường hợp**, nhưng không phải bằng chứng kỹ thuật tuyệt đối mọi bản sao đã biến mất.

### 17.2. Không nhầm signed URL hết hạn với file đã được bên nhận xóa

Tệp đã tải về có thể còn ở laptop, email attachment hoặc backup của vendor. Hết hạn liên kết chỉ hạn chế **truy cập qua liên kết**, không làm mất bản đã tải.

## 18. YAML: Deletion evidence policy theo scope và từng bản sao

Chính sách sau là **schema học tập**, không phải định dạng cấu hình có sẵn của PostgreSQL, Kubernetes, KMS, Spring hoặc công cụ DLP. Nó nêu những dữ kiện mà một workflow thật cần ánh xạ tới policy registry, system owners, verification API và approval.

~~~yaml
policy_id: BOOKING_DELETION_EVIDENCE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
state: APPROVED_EXAMPLE
policy_version: 1

asset:
  ref: booking/contact
  classification_registry_ref: BOOKING_LABELS_V3
  data_categories:
    - PERSONAL_CONTACT_EMAIL
    - SUPPORT_FREE_TEXT
  purposes_ref: BOOKING_PURPOSES_V3
  source_registry_ref: BOOKING_ASSET_INVENTORY_V2

governance:
  lifecycle_owner_ref: team/data-governance
  data_owner_ref: team/booking-business
  retention_approver_ref: role/records-authority
  preservation_authority_ref: role/approved-hold-reviewer
  technical_executor_ref: service/scoped-delete-worker
  security_reviewer_ref: team/security
  vendor_owner_ref: team/vendor-management
  evidence_auditor_ref: role/lifecycle-auditor
  no_implicit_owner_delete_permission: true

eligibility:
  retention_policy_ref: CONTACT_RETENTION_APPROVED_V3
  require_verified_trigger: true
  require_scope_and_tenant_authorization: true
  require_current_purpose_review: true
  require_current_hold_and_other_obligation_check: true
  unknown_policy_or_hold: BLOCK_AND_ESCALATE
  stale_source_version: REEVALUATE
  no_arbitrary_date_cutoff: true

manifest:
  required: true
  require_policy_version: true
  require_source_version: true
  require_approval_ref: true
  require_copy_coverage: true
  require_executor_identity: true
  require_idempotency_ref: true
  require_verification_plan: true
  version_on_dependency_change: true

dependencies:
  PRIMARY_DATABASE:
    copy_ref: booking-db
    owner_ref: team/booking-platform
    method_ref: APPROVED_RECORD_DELETE
    evidence:
      - transaction_committed
      - scoped_reconciliation
      - negative_read_with_authorized_verifier

  CACHE_AND_SESSIONS:
    copy_ref: booking-cache
    owner_ref: team/platform
    method_ref: SCOPED_INVALIDATION
    evidence:
      - scoped_invalidation_ack
      - verified_post_invalidation_read

  EVENT_AND_DLQ:
    copy_ref: booking-events
    owner_ref: team/messaging
    method_ref: EVENT_LIFECYCLE_AND_REPLAY_GUARD
    evidence:
      - consumer_and_dlq_scope_reconciliation
      - tombstone_or_sequence_handling
      - replay_validation

  BI_AND_EXPORTS:
    copy_ref: booking-analytics
    owner_ref: team/analytics
    method_ref: SCOPED_RAW_COPY_DISPOSAL
    evidence:
      - raw_staging_reconciliation
      - approved_aggregate_review
      - export_copy_inventory

  SEARCH_AND_AI:
    copy_ref: booking-search-rag
    owner_ref: team/search-ai
    method_ref: LINEAGE_BASED_PURGE
    evidence:
      - chunks_and_index_ids_handled
      - authorized_negative_retrieval_test
      - cache_and_reindex_guard

  VENDOR:
    copy_ref: approved-notification-processor
    owner_ref: team/vendor-management
    method_ref: CONTRACTUAL_DELETE_OR_RETURN
    evidence:
      - scoped_vendor_request
      - attestation_or_approved_verification
      - exception_tracking
    ack_is_not_verified: true

  BACKUP:
    copy_ref: booking-dr-snapshots
    owner_ref: team/infrastructure
    method_ref: APPROVED_BACKUP_LIFECYCLE
    evidence:
      - retention_and_access_policy
      - restore_replay_safeguards
      - representative_restore_test
      - backup_set_expiry_as_applicable
    do_not_claim_instant_per_record_erase: true

defaults:
  unknown_copy: PARTIAL_AND_ESCALATE
  unknown_executor: BLOCK_OR_REVIEW
  missing_verification: NOT_VERIFIED
  no_raw_payload_in_evidence: true
  no_raw_identifiers_in_general_logs: true
  no_auto_closure_from_http_200: true
  fail_safe_on_hold_registry_error: true

closure:
  require_per_copy_outcomes: true
  require_declared_scope: true
  require_explicit_limitations: true
  require_owner_signoff: true
  forbid_unverified_global_claim: true
  accepted_states:
    - VERIFIED_FOR_SCOPE
    - PARTIAL
    - FAILED
    - UNKNOWN
    - RETAINED_ON_HOLD

evidence:
  integrity_policy_ref: AUDIT_CHAIN_POLICY_V2
  read_permission_ref: DELETE_EVIDENCE_VIEW_V2
  retention_policy_ref: DELETION_EVIDENCE_RETENTION_V2
  access_review_required: true
  collect_only_necessary_metadata: true
  prohibit_embedded_plaintext_contacts: true

review_triggers:
  - new_storage_or_cdc_pipeline
  - new_sensitive_field
  - new_derived_ai_artifact
  - source_schema_changed
  - legal_hold_or_retention_change
  - new_vendor_or_subprocessor
  - restore_or_backup_configuration_changed
  - deletion_failure_or_reappearance
~~~

**APPROVED_EXAMPLE** không phải quyết định được chấp nhận trong production. Một file ghi trạng thái `VERIFIED_FOR_SCOPE` cũng không có giá trị nếu chưa có hệ thống xác minh dữ liệu và bằng chứng thật.

### 18.1. Không một policy dùng cùng method cho mọi sink

- PostgreSQL có transaction và truy vấn được.
- Redis có key/TTL và eviction.
- Object storage có versioning và retention.
- Kafka-like broker có log retention/compaction và consumers.
- Search có index refresh và deleted documents.
- Vendor có hợp đồng/attestation.
- Backup có thiết kế restore/lifecycle.
- AI provider có hợp đồng lưu/không lưu dữ liệu riêng.

Một **deletion manifest** có thể dùng schema chung, nhưng **verification method** phải đặc thù theo sink. “SELECT 0 rows” không kiểm chứng được vendor hay SSD physical blocks.

## 19. Evidence bundle: mô hình dữ liệu JSON có thể đối soát

Một **evidence bundle** gom các claims theo từng dependency, có nguồn, thời điểm, method và giới hạn. Không lưu raw email chỉ để minh họa.

~~~json
{
  "bundleRef": "evidence-bundle-demo-042",
  "bundleVersion": 2,
  "manifestRef": "delete-manifest-demo-042",
  "assetRef": "booking/contact",
  "scopeRef": "verified-cohort-demo-018",
  "approvedPolicyRef": "CONTACT_RETENTION_V3",
  "approvedPolicyVersion": 3,
  "sourceVersion": 25,
  "ownerRef": "team/data-governance",
  "requestReceivedAt": "2026-11-30T08:00:00Z",
  "lastEvaluatedAt": "2026-11-30T10:45:00Z",
  "dependencies": [
    {
      "copyRef": "booking-primary",
      "methodRef": "APPROVED_RECORD_DELETE_V2",
      "executorRef": "booking-retention-worker",
      "executionState": "COMMITTED",
      "verificationState": "VERIFIED_FOR_SINK_SCOPE",
      "verificationMethod": "SCOPED_RECONCILIATION",
      "evidenceRef": "primary-reconcile-demo-88"
    },
    {
      "copyRef": "booking-search",
      "methodRef": "REMOVE_CHUNKS_BY_LINEAGE",
      "executorRef": "search-index-worker",
      "executionState": "FAILED",
      "verificationState": "NOT_VERIFIED",
      "evidenceRef": "search-failure-demo-99"
    },
    {
      "copyRef": "approved-notification-vendor",
      "methodRef": "CONTRACTUAL_DELETE_OR_RETURN",
      "executorRef": "vendor-contract-workflow",
      "executionState": "REQUEST_ACKNOWLEDGED",
      "verificationState": "PENDING_VENDOR_ATTESTATION",
      "evidenceRef": "vendor-ticket-demo-33"
    }
  ],
  "coverage": {
    "expectedCopyCount": 3,
    "verifiedCopyCount": 1,
    "pendingCopyCount": 1,
    "failedCopyCount": 1
  },
  "overallOutcome": "PARTIAL",
  "limitations": [
    "Search index purge has not succeeded",
    "Vendor has acknowledged but not attested deletion"
  ],
  "nextReviewRef": "owner-review-demo-14"
}
~~~

### 19.1. Không suy trạng thái từ count mà bỏ qua critical sink

Ngay cả khi `verifiedCopyCount == expectedCopyCount`, vẫn phải kiểm tra registry đầy đủ và trạng thái backup/unknown dependencies. Nếu manifest bỏ sót một export cũ, mọi dependency trong manifest có thể PASS mà claim toàn hệ thống vẫn sai.

### 19.2. Mỗi evidenceRef phải có provenance

Một reference có thể liên kết tới:

- Thực thể phát event và workload identity.
- Manifest/asset/source version.
- Method implementation version.
- Transaction/operation ID được bảo vệ.
- Timestamp và clock source.
- Validation method, test principal và sink.
- Kết quả, exception, reviewer.
- Integrity/signature metadata.

Một reference mồ côi hoặc chỉ có text “deleted” không đủ để xác minh lại.

## 20. SQL: lưu manifest và per-copy evidence

Ví dụ PostgreSQL bên dưới chỉ tạo **bảng metadata**. Thiết kế production còn cần authorization, constraint validation, encryption, partitioning, retention, audit và foreign keys phù hợp. Không coi schema ví dụ là công cụ xóa dữ liệu production.

~~~sql
CREATE TABLE deletion_manifests (
    manifest_ref TEXT PRIMARY KEY,
    asset_ref TEXT NOT NULL,
    scope_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    approval_ref TEXT NOT NULL,
    hold_check_ref TEXT NOT NULL,
    manifest_version INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE deletion_dependency_outcomes (
    manifest_ref TEXT NOT NULL
        REFERENCES deletion_manifests(manifest_ref),
    copy_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    method_ref TEXT NOT NULL,
    executor_ref TEXT NOT NULL,
    execution_status TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    verification_method_ref TEXT,
    evidence_ref TEXT,
    last_attempt_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    PRIMARY KEY (manifest_ref, copy_ref)
);

CREATE TABLE deletion_evidence_events (
    event_ref TEXT PRIMARY KEY,
    manifest_ref TEXT NOT NULL
        REFERENCES deletion_manifests(manifest_ref),
    copy_ref TEXT,
    event_kind TEXT NOT NULL,
    actor_or_workload_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    policy_version INTEGER NOT NULL,
    evidence_ref TEXT,
    recorded_at TIMESTAMPTZ NOT NULL
);
~~~

### 20.1. Truy vấn các copy chưa verified

~~~sql
SELECT
    manifest_ref,
    copy_ref,
    owner_ref,
    execution_status,
    verification_status,
    last_attempt_at
FROM deletion_dependency_outcomes
WHERE verification_status <> 'VERIFIED_FOR_SINK_SCOPE'
ORDER BY manifest_ref, copy_ref;
~~~

**Điều kiện này chỉ có nghĩa trên dependencies đã đăng ký**. Không có dòng cho một copy chưa được inventory **không phải bằng chứng copy ấy không tồn tại**.

### 20.2. Reconciliation summary theo manifest

~~~sql
SELECT
    manifest_ref,
    COUNT(*) AS known_copy_count,
    SUM(CASE
          WHEN verification_status = 'VERIFIED_FOR_SINK_SCOPE'
          THEN 1 ELSE 0 END) AS verified_copy_count,
    SUM(CASE
          WHEN verification_status IN ('UNKNOWN', 'NOT_VERIFIED', 'PARTIAL')
          THEN 1 ELSE 0 END) AS unresolved_copy_count
FROM deletion_dependency_outcomes
GROUP BY manifest_ref
ORDER BY manifest_ref;
~~~

Cần thêm catalog/lineage snapshot để so **expected copies** với **known copies**; query này chỉ đếm bảng outcomes, không bảo đảm coverage.

### 20.3. Không dùng row count làm chính sách

~~~sql
-- PHẢN VÍ DỤ: không được xóa production chỉ theo điều kiện này.
DELETE FROM appointments
WHERE created_at < :arbitrary_date;
~~~

Nó thiếu tenant/cohort, verified retention trigger, purpose/hold, approval, version và dependency evidence. Query minh họa cho lỗi thiết kế, **không phải đoạn script được phép chạy**.

### 20.4. Tại sao không lưu source identifiers thô?

Một danh sách email trong manifest/evidence có thể trở thành **bản sao mới cần xóa**. Dùng references đã bảo vệ, stable surrogate IDs theo scope, token vault nếu cần và có quyền, cùng một protected record selection mechanism. Không sử dụng bare hash của email rồi khẳng định không còn PII.

## 21. Pseudocode: xây evidence qua orchestrator

~~~text
evaluateDeletionRequest(request):
    actor = authenticateTrustedRequester(request)
    asset = catalog.requireVerifiedAsset(request.assetRef)
    scope = scopeResolver.resolveAuthorizedRecords(
        actor, asset, request.requestedScope
    )

    if scope.isUnknown or scope.isEmpty:
        return BLOCK_OR_REVIEW("UNVERIFIED_SCOPE")

    owner = ownershipRegistry.requireCurrent(asset.ref)
    policy = retentionRegistry.requireApprovedCurrent(asset.retentionRef)
    trigger = sourceRegistry.requireVerifiedTrigger(asset, scope)
    holds = holdRegistry.checkCurrentScope(asset, scope)
    purposes = purposeRegistry.checkCurrentPurposes(asset, scope)

    if owner.missing or policy.missing or trigger.unknown:
        return REVIEW("UNKNOWN_OWNER_POLICY_OR_TRIGGER")

    if holds.active or holds.unknown:
        return RETAIN_RESTRICTED_OR_REVIEW("HOLD_OR_OBLIGATION")

    eligibility = policyEvaluator.evaluate(
        asset, scope, trigger, purposes, policy
    )

    if eligibility != APPROVED_ELIGIBLE:
        return eligibility

    dependencies = lineageRegistry.resolveKnownCopies(asset, scope)
    if dependencies.incomplete:
        return PARTIAL_OR_REVIEW("UNKNOWN_COPY_COVERAGE")

    approval = approvalRegistry.requireValidScope(
        actor, asset, scope, dependencies, policy.version
    )

    manifest = manifestStore.createImmutableVersioned(
        assetRef = asset.ref,
        scopeRef = scope.safeRef,
        sourceVersion = sourceRegistry.currentVersion(asset, scope),
        policyRef = policy.ref,
        policyVersion = policy.version,
        approvedBy = approval.safeRef,
        holdCheckRef = holds.safeRef,
        dependencyRefs = dependencies.refs,
        idempotencySeed = trustedRandomScopedIdentifier()
    )

    return manifest.ref
~~~

### 21.1. Ràng buộc request để chống lệch scope

Một user không thể dùng approval của tenant A, dữ liệu A hay recipient A cho tenant B/record B. Nên ràng buộc **asset, verified tenant, record scope, policy version và source version**, không chỉ token tiếp tục.

## 22. Pseudocode: thực thi, đối soát và ký nhận

~~~text
executeAndVerify(manifestRef):
    manifest = manifestStore.requireApproved(manifestRef)
    executor = authenticateScopedWorkload()

    if manifest.isClosed:
        return manifest.currentOutcome

    if not executor.isAuthorizedFor(manifest):
        return DENY("INVALID_EXECUTOR")

    current = sourceRegistry.getCurrentVersionAndEligibility(manifest)
    holds = holdRegistry.checkCurrentScope(manifest.asset, manifest.scope)
    approval = approvalRegistry.checkCurrent(manifest.approvalRef)

    if current.version != manifest.sourceVersion:
        return BLOCK_AND_REEVALUATE("STALE_SOURCE_VERSION")

    if holds.active or holds.unknown or not approval.valid:
        return BLOCK_OR_REVIEW("AUTHORITY_CHANGED")

    outcomes = []
    for copy in manifest.dependencies:
        if not copy.ownerAndMethodVerified:
            outcomes.add(copy.ref, "UNKNOWN")
            continue

        response = dispatchIdempotentScopedAction(
            executor = copy.approvedExecutor,
            action = copy.approvedMethod,
            scope = manifest.scope,
            version = manifest.sourceVersion,
            idempotencyKey = manifest.keyFor(copy.ref)
        )

        outcome = verifyWithSinkSpecificMethod(
            copy.ref, response, manifest.scope
        )

        outcomes.add(copy.ref, outcome)

    recordMetadataOnly(manifest.ref, outcomes)

    if not lineageRegistry.isCoverageComplete(manifest):
        return PARTIAL("UNKNOWN_COPIES")

    if outcomes.anyFailedOrUnknown:
        scheduleBoundedRetryOrEscalation(manifest, outcomes)
        return PARTIAL

    ownerSignoff = authorizedOwner.reviewEvidenceAndLimitations(
        manifest, outcomes
    )

    if ownerSignoff.approved:
        evidenceBundleStore.sealVersionedEvidence(
            manifest, outcomes, ownerSignoff
        )
        return VERIFIED_FOR_DECLARED_SCOPE

    return REVIEW("SIGNOFF_NOT_GRANTED")
~~~

### 22.1. Idempotent không có nghĩa “bắn lệnh vô hạn”

- Cần giới hạn retry và xử lý dead-letter của deletion commands.
- Mỗi retry phải giữ scope/version và đúng system owner.
- Nếu source/hold/approval thay đổi, block và review thay vì lặp lệnh cũ.
- Không cần đánh dấu lỗi fatal nếu DELETE lặp trả 0 rows sau lần đầu, nhưng phải có reconciliation chứng minh **đúng cohort** đã được xử lý.
- Thực thi đa hệ thống thường **không có transaction toàn cục**; phải quản lý eventual outcomes, compensation/correction có thẩm quyền và trạng thái PARTIAL.

## 23. Spring Boot/Java: tách receipt, execution và verification

Ví dụ dưới đây là **skeleton kiến trúc**, dùng những interface/record chưa triển khai. Nó không tự xóa DB hoặc tích hợp cloud, và không thay quy trình review pháp lý. Điểm chính là **không trả VERIFIED chỉ vì task được enqueue**.

~~~java
@Service
public class DeletionEvidenceService {

    private final ManifestRepository manifests;
    private final ApprovalRegistry approvals;
    private final HoldRegistry holds;
    private final CopyEvidenceRepository evidence;
    private final DeletionDispatcher dispatcher;

    public DeletionEvidenceService(
            ManifestRepository manifests,
            ApprovalRegistry approvals,
            HoldRegistry holds,
            CopyEvidenceRepository evidence,
            DeletionDispatcher dispatcher) {
        this.manifests = manifests;
        this.approvals = approvals;
        this.holds = holds;
        this.evidence = evidence;
        this.dispatcher = dispatcher;
    }

    @PreAuthorize("hasAuthority('deletion:manifest:execute')")
    public SubmissionReceipt submit(
            Authentication principal,
            String manifestRef) {

        VerifiedWorkload executor =
                VerifiedWorkload.fromAuthentication(principal);

        ApprovedManifest manifest =
                manifests.requireApprovedForExecutor(
                    manifestRef, executor
                );

        if (!approvals.isStillValid(manifest.approvalRef())) {
            throw new AccessDeniedException("APPROVAL_NOT_VALID");
        }

        HoldCheck hold = holds.checkCurrent(
                manifest.assetRef(), manifest.scopeRef()
        );

        if (!hold.isVerified() || hold.isActive()) {
            throw new AccessDeniedException("HOLD_REVIEW_REQUIRED");
        }

        // Dispatcher phải recheck source version/current eligibility
        // và bảo đảm idempotency theo manifest+copy.
        dispatcher.enqueueScopedCommands(manifest);

        // Đây mới là receipt đã submit, KHÔNG phải deletion verified.
        return new SubmissionReceipt(
                manifest.ref(), "DISPATCHED_PENDING_VERIFICATION"
        );
    }

    @PreAuthorize("hasAuthority('deletion:evidence:read')")
    public EvidenceSummary getEvidence(
            Authentication principal,
            String manifestRef) {

        // Repository phải enforce asset/tenant/case access control.
        ApprovedManifest manifest =
                manifests.requireVisibleTo(principal, manifestRef);

        return evidence.readScopedSummary(
                manifest.ref(), manifest.scopeRef()
        );
    }
}
~~~

### 23.1. Những điều production phải có ngoài skeleton

- Authentication và authorization theo tenant/asset/case, không chỉ role.
- Transaction boundary và transactional outbox nếu thích hợp.
- Secure service identities, bounded retries và DLQ.
- Schema validation và prevent mass assignment.
- Concurrency/TOCTOU rechecks ở worker trước destructive action.
- Versioned manifests và signed/append-only evidence khi phù hợp.
- Sink-specific verification, status transition invariants.
- Redaction logging, access checks và retention của evidence.
- Restore/replay monitoring.
- Negative integration tests với nguồn dữ liệu thật của môi trường test.

### 23.2. Không dùng API để che trạng thái thật

Một response an toàn:

~~~json
{
  "manifestRef": "delete-manifest-demo-042",
  "requestStatus": "ACCEPTED",
  "executionStatus": "IN_PROGRESS",
  "verificationStatus": "PARTIAL",
  "verifiedCopyCount": 3,
  "unresolvedCopyCount": 2,
  "message": "Deletion processing has not been fully verified."
}
~~~

Nếu user-facing API cần đơn giản hơn, có thể tóm tắt nhưng không được nói **đã xóa hoàn tất** khi thực tế còn dependencies chưa được kiểm chứng.

## 24. Thiết kế bộ xác minh cho từng sink

| Sink | Execution evidence | Verification phù hợp | Giới hạn cần ghi |
|---|---|---|---|
| PostgreSQL primary | Commit/transaction + scope | Authorized scoped negative reads, FK/related copy checks | WAL/backups/replica không tự được xử lý |
| Read replicas | Replication/LSN checkpoint tùy nền tảng | Consistent read sau apply | Lag/failover/retention |
| Redis/cache | Invalidation/delete receipt | Read theo đúng key/source scope | TTL/eviction/replica/snapshot |
| Kafka-like event store | Tombstone/retention/purge action | Compaction/consumer checks theo topic/version | Event history và DLQ |
| Object storage | Object/version delete receipts | Version inventory và retrieval checks | Lifecycle, lock, CDN, downloaded copies |
| Search index | Delete/purge + refresh | Query/index ID validation theo lineage | Index lag, cache, rebuild/replay |
| Vector/RAG | Chunk/vector deletion receipt | Scoped retrieval check, pipeline lineage | Prompt logs/model providers |
| BI staging | Data product cleanup job | Scoped query và export inventory | Snapshots/downloads/aggregates |
| Vendor | Request/attestation | Contractual verification/assurance | Subprocessors/offline copies |
| Backup | Expiry/key/lifecycle and restore evidence | Restore test + policy replay | Không chắc per-record physical erase |
| Printed paper | Hủy/bàn giao record theo quy trình | Physical custody/destruction evidence | Ảnh chụp/copies ngoài kiểm soát |
| Mobile/offline device | MDM sync/retire acknowledgment | Device state/allowed scope checks | Thiết bị offline và copies đã chia sẻ |

### 24.1. Không kiểm chứng chỉ bằng một HTTP status

Mã **200, 202 hoặc 204** có thể chỉ mang ý nghĩa API cụ thể, không tự khẳng định dữ liệu đã được purge vật lý và tất cả consumers đã ngừng truy cập. Phải xem **semantic của từng API/vendor** và thực hiện verification bổ sung khi có thể.

### 24.2. Eventual consistency

Một index hoặc replica có thể chưa hội tụ ngay. Tài liệu kiểm chứng nên ghi:

- Thời gian tối đa theo SLO được phê duyệt.
- Phương pháp đọc và điều kiện chờ hội tụ.
- Số lần và thời điểm retry.
- Dấu hiệu phải escalate.
- Kết quả cuối được ghi **VERIFIED, PARTIAL, FAILED hoặc UNKNOWN**.
- Không biến “chưa thấy sau 1 giây” thành **không còn ở mọi bản sao**.

### 24.3. Kiểm chứng độc lập có thể là sampling

Với một số backend, kiểm tra toàn bộ ở mức physical là không khả thi. Có thể dùng **method assurance, sampling, platform guarantees, attestations và representative restores** theo risk/contract; nhưng báo cáo phải nói **phạm vi phương pháp**, không tuyên bố đã đọc từng block.

## 25. Bảo vệ chính evidence: tối thiểu hóa, phân quyền và retention

Evidence có thể chứa user identifier, tenant reference, asset IDs, timestamps, vendor names và thông tin về hold hoặc incidents. Một hệ thống chứng cứ thiết kế sai có thể trở thành **kho PII thứ hai**.

### 25.1. Data minimization trong bằng chứng

Nên lưu:

- Safe manifest/asset/scope references.
- Policy/approval versions.
- Actor/workload identity reference.
- Method/verification version.
- Per-copy status và hạn chế.
- Counts/metrics cần thiết.
- Evidence integrity metadata.
- Reviewer decision và thời gian.

Không mặc định lưu:

- Full email/phone/identity document.
- Full record bodies.
- Old/new field values.
- API secrets, auth tokens, DEKs/KEKs.
- Raw SQL query với binding values.
- Toàn bộ văn bản PDF/ticket.
- Data subject request nguyên văn trong mọi log.
- Raw stack trace có PII.

### 25.2. Evidence retention là một policy độc lập

Một dữ liệu nguồn đã được xóa nhưng **metadata cần chứng minh** có thể còn được giữ theo mục đích/nghĩa vụ được phê duyệt. Ngược lại, không nên giữ mọi event/identifier vĩnh viễn chỉ vì “audit”. Cần xác định:

- Vì sao giữ chứng cứ.
- Field tối thiểu nào đủ.
- Người nào được xem.
- Retention trigger của evidence.
- Archive/hold và cleanup.
- Khi data subject request liên quan evidence, quy trình nào đánh giá nghĩa vụ.
- Khả năng truy xuất bằng chứng mà không phục hồi dữ liệu đã xóa.

### 25.3. Signature và chain of custody

Một hệ thống có thể ký bằng workload key hoặc ghi append-only evidence; cần quản lý:

- Key rotation/verification khi bằng chứng sống lâu.
- Access controls đến key và chứng cứ.
- Clock/time synchronization.
- Root of trust/service identity.
- Revocation/compromised signer handling.
- Immutable audit vs lawful retention/deletion tradeoffs.
- Scope của independent review.

Không đưa dữ liệu nhạy cảm lên **public blockchain** với lý do cần chống sửa evidence; tính bất biến công khai có thể trái với mục tiêu tối thiểu hóa.

## 26. KPI và mức độ bảo đảm cho Deletion evidence

| Chỉ số | Điều được đo | Không được suy luận |
|---|---|---|
| Manifest coverage | Tỷ lệ request có manifest/version | Không chứng minh action đã chạy |
| Per-copy owner coverage | Copy có executor/recipient owner | Không biết hết mọi bản chưa inventory |
| Verified-for-scope rate | Số workflow đủ evidence trong scope | Không có nghĩa physical eradication tuyệt đối |
| Unknown/partial backlog | Những dependencies chưa xác minh | Không được ẩn khỏi báo cáo |
| Hold-related review accuracy | Không xóa record đang có nghĩa vụ giữ | Không xem hold là quyền reuse |
| Reconciliation mismatch rate | Chênh execution/verified cohort | Không kết luận intent từ mismatch |
| Search/index residue | Dữ liệu còn truy vấn được sau source deletion | Phải phân biệt ACL và actual deletion |
| Restore recontamination count | Bản xóa bị khôi phục lại | Cho thấy restore controls |
| Vendor attestation completeness | Bên nhận phản hồi đúng scope | Attestation chưa phải physical proof |
| Evidence integrity failures | Thay đổi/chữ ký sai | Integrity PASS không chứng minh claim đúng |
| Accidental over-deletion | Xóa nhầm ngoài approved scope | Kiểm tra policy/authorization |
| Stale approvals blocked | Số yêu cầu bị recheck chặn | Không tự quy là user malicious |
| Deletion processing time | Từ approved đến verification | Phân biệt pending hold và eligible |
| Evidence read access review | Ai đọc metadata | Không cần quyền xem plaintext |
| Schema drift detection | Field/copy mới có review | Đảm bảo future coverage |
| DLP audit data minimization | Raw PII trong evidence/logs | Không đánh giá chỉ qua file size |

### 26.1. SLO: phải có điều kiện đầu vào

Một SLO xử lý deletion nên định nghĩa:

- Khi nào bắt đầu: request received hay eligible/approved?
- Khi nào kết thúc: primary committed hay all declared copies verified?
- Hold/exception được tạm dừng hoặc loại khỏi denominator thế nào?
- Vendor/backup obligations được báo cáo riêng thế nào?
- Mức dữ liệu/priority có khác nhau không?
- Khi vượt hạn ai được thông báo, xử lý và quyết định?
- Metrics có lấy từ nguồn đáng tin và không tiết lộ PII thừa không?

Không dùng mục tiêu thời gian để **bỏ qua legal hold**, xóa dữ liệu chưa được phê duyệt hoặc giả tạo SUCCESS.

### 26.2. Đừng đo “số record xóa” làm kết quả duy nhất

Một executor xóa 1 triệu rows sai scope không tốt hơn một executor xử lý đúng 100 records. **Chất lượng bằng chứng, quyền và tính đầy đủ bản sao quan trọng hơn raw deletion count**.

## 27. Threat model: bằng chứng xóa có thể sai thế nào?

Một evidence system không chỉ có nguy cơ **xóa không hết**; nó còn có nguy cơ **xóa nhầm, giả mạo kết quả, lộ dữ liệu qua log và đánh giá sai mức bảo đảm**.

| Rủi ro | Nguyên nhân | Kiểm soát chính |
|---|---|---|
| Request accepted bị coi là deleted | Trạng thái gộp | Tách receipt/execution/verification |
| Database row count giả tạo đủ scope | Query sai hoặc rollback | Transaction+cohort/version reconciliation |
| Access denied bị hiểu là deleted | Test principal thiếu quyền | Independent scoped verification identity |
| Cache vẫn có bản cũ | Chỉ xóa DB | Cache invalidation+readback |
| Replica chưa đồng bộ | Lag/failover | Consistency checkpoint/replica checks |
| CDC replay làm hồi sinh data | Thiếu tombstone/version guards | Replay tests và deletion ledger |
| Kafka DLQ còn raw payload | Không inventory | Consumer/DLQ retention owner |
| Object version vẫn tồn | Chỉ tạo delete marker | Version-aware lifecycle evidence |
| Shared link revoked được gọi deleted | Nhầm access và erasure | Phân biệt trạng thái |
| PDF thumbnail/OCR còn PII | Derived copies thiếu lineage | Purge/rebuild theo source |
| Search/vector còn chunks | Index không nhận event | Per-index negative checks |
| AI provider vẫn có prompt logs | Chỉ xóa local vector | Provider contract/status/limitations |
| Vendor ACK được gọi verified | Nhầm xác nhận yêu cầu | Attestation/assurance levels |
| Backup phục hồi data cũ | Không áp current deletion decisions | Isolated restore+replay |
| Key disabled bị gọi destroyed | Không hiểu key lifecycle | Key hierarchy/copy evidence |
| Shared key bị xóa nhầm | Tenant isolation kém | Key dependency/hold checks |
| Policy hết hạn | Dùng rule cũ | Version and current-eligibility recheck |
| Legal hold bị bỏ qua | SLO ép tiến độ | Hold registry fail-safe |
| Manifest bị thay | Không lưu version/integrity | Immutable/versioned manifest |
| Evidence forged | Client gửi deleted=true | Trusted workload identity/signatures |
| Old evidence replay | Không ràng buộc scope | Manifest/version/timestamp binding |
| Log chứa raw PII | Dump before/after | Metadata-only audit |
| Audit bị xóa/sửa | Privileges quá rộng | Separation of duties, integrity controls |
| Unknown copy bị bỏ qua | Inventory thiếu | Copy coverage policy + PARTIAL |
| Môi trường test PASS được báo production PASS | Scope bị diễn giải rộng | Explicit environment/scope |
| Deletion timeout bị retry vô hạn | Thiếu idempotency | Scoped command, bounded retry |
| Xóa nhầm tenant khác | Client-supplied tenant | Verified record authorization |
| Approval bị thu hồi nhưng worker vẫn chạy | TOCTOU | Pre-execution recheck |
| Nhiều source version cùng tên asset | Manifest không version | Record/source version |
| Claim không có giới hạn | Marketing/legal communication overclaim | Evidence review and wording gate |

### 27.1. Claim fraud có thể vô tình hoặc cố ý

Một hệ thống có thể **sai do hiểu nhầm trạng thái** thay vì một người cố ý giả mạo. Nhưng quyền sửa evidence hoặc override trạng thái mà không có audit vẫn tạo rủi ro lớn. Cần test cả lỗi tích hợp lẫn actor có quyền quá rộng.

### 27.2. “Không thấy PII” không chứng minh không còn mọi dấu vết

Một full-text search không trả email có thể vì index chưa có quyền, tokenization khác hoặc query sai. Một regex không match không có nghĩa không còn email Unicode/ảnh/metadata. Verification method phải phù hợp content type và scope đã công bố.

## 28. Incident runbook: xử lý khi deletion evidence không khớp thực tế

### 28.1. Sự cố A — Primary VERIFIED nhưng search index còn email

**Tình huống:** Ticket support đã bị xóa khỏi DB, nhưng RAG chatbot vẫn tìm thấy nội dung qua một chunk cũ.

**Containment:**

1. Chặn/hạn chế retrieval hoặc output sai scope theo năng lực và thẩm quyền.
2. Dừng ingestion/reindex có nguy cơ khôi phục raw data từ snapshot cũ.
3. Không copy full prompt/chunk có email vào issue tracker công khai.
4. Giữ manifest, source version, index references và metadata cần cho điều tra.

**Investigation:**

1. Đối chiếu source asset, chunk lineage, index version và policy.
2. Kiểm tra deletion event, consumer offset, DLQ, retry và index refresh.
3. Phân biệt retrieval do cache với còn raw index.
4. Xác định các bản tương tự tại OCR storage, vector index, prompt cache.
5. Đánh giá quyền/recipient thực tế và nghĩa vụ sự cố với security/privacy.

**Remediation/verification:**

1. Search owner purge/rebuild theo manifest có quyền.
2. Dùng authorized test principal kiểm tra các chunk IDs và retrieval.
3. Chạy replay/restore negative tests khi thuộc scope.
4. Ghi search **VERIFIED_FOR_INDEX_SCOPE** sau bằng chứng phù hợp.
5. Giữ manifest **PARTIAL** nếu vendor/backup chưa đủ evidence.
6. Thêm integration test ngăn lặp.

### 28.2. Sự cố B — Vendor xác nhận đã nhận yêu cầu nhưng không có bằng chứng xóa

1. Chuyển dependency sang **ACKNOWLEDGED_PENDING_ATTESTATION**.
2. Xác định file/transfer IDs, data schedule, processor và subprocessors.
3. Vendor owner dùng kênh hợp đồng để yêu cầu outcome theo scope.
4. Không gửi lại raw file để “giúp vendor tìm” nếu không cần.
5. Hạn chế dữ liệu tiếp tục chuyển nếu có rủi ro và được phép.
6. Privacy/legal/security đánh giá nghĩa vụ và tác động theo bối cảnh.
7. Ghi rõ giới hạn, reviewer, mốc follow-up và trạng thái **UNKNOWN/PARTIAL**.
8. Review contract/evidence interface để ngăn lặp lại.

### 28.3. Sự cố C — Restore từ backup làm tài khoản đã xóa xuất hiện lại

1. Cách ly môi trường restore, không mở API cho user.
2. Đọc deletion/correction/hold ledger hiện hành từ nguồn tin cậy.
3. Reapply trong approved scope với executor có quyền.
4. Cập nhật cache/search/BI/events liên quan.
5. Chạy test negative retrieval và authentication/authorization.
6. Không xóa backup bừa nếu có nghĩa vụ lưu hợp lệ.
7. Ghi restore evidence, approval và những nơi chưa kiểm chứng.
8. Chỉ reopen theo kiểm tra policy, owner và vận hành.

### 28.4. Sự cố D — Job đã xóa nhầm vì dùng sai retention trigger

1. Dừng executor, scheduler và retries cùng manifest/method bị lỗi.
2. Bảo toàn metadata và scope chính xác; không dump raw data ra log.
3. Xác định nhầm trigger **created_at** với **verified closed_at** hay logic khác.
4. Tham vấn data owner, legal/privacy và incident lead về nghĩa vụ và khả năng khôi phục.
5. Restore theo quy trình nếu có thẩm quyền và có dữ liệu phù hợp.
6. Áp lại current ACL, holds và deletion ledger trước khi mở phục vụ.
7. Sửa rule/version, thêm test cho ACTIVE/REOPENED/HOLD/UNKNOWN.
8. Ghi hậu kiểm với **over-deletion impact**, không chỉ “đã chạy lại job”.

### 28.5. Sự cố E — Evidence bundle bị sửa hoặc ký bởi workload sai

1. Hạn chế quyền ghi/chốt evidence.
2. Bảo vệ artifact, signature logs, workload identities và event timestamps.
3. So sánh manifest version với audit append-only và executor receipts.
4. Xác định scope những claim bị ảnh hưởng.
5. Không tin/chia sẻ các deletion certificates chưa xác minh.
6. Thu hồi/quản lý khóa hoặc service identity bị lộ theo quy trình.
7. Reconstruct evidence từ nguồn đáng tin nếu khả thi.
8. Báo rõ claim nào đã mất integrity và mức tin cậy còn lại.

### 28.6. Không đóng incident bằng một câu chung

Một kết luận tốt:

> **Primary, cache và search đã xác minh trong scope S. Vendor đang chờ attestation, backup được quản lý theo policy B và restore test R đã pass tại môi trường đã xác định. Closure còn điều kiện được ghi ở manifest M.**

Một kết luận kém:

> **Đã xóa tất cả, sự cố kết thúc.**

## 29. Bộ kiểm thử Deletion evidence: policy, execution và proof

Các tình huống dưới đây dùng dữ liệu tổng hợp, không sử dụng raw PII production trong CI.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| T01 | Deletion request được nhận | Status RECEIVED, chưa VERIFIED |
| T02 | Request có asset_ref không tồn tại | Reject/review, không tự xóa |
| T03 | Actor sai tenant yêu cầu xóa | Deny trước khi tạo manifest |
| T04 | Actor không có role approve | Không thể tự duyệt |
| T05 | Owner có quyền review nhưng không quyền execute | Cannot run destructive action |
| T06 | Retention policy chưa approved | Block/review |
| T07 | Trigger không có nguồn tin cậy | UNKNOWN; không tính hạn |
| T08 | Ticket vẫn ACTIVE | Không đủ điều kiện disposal theo rule |
| T09 | Ticket đã đóng nhưng chưa đến điều kiện | Không xóa |
| T10 | Purpose khác vẫn đang hợp lệ | Giữ đúng phần/điều kiện |
| T11 | Active legal hold | BLOCK/RETAIN_RESTRICTED |
| T12 | Hold registry timeout | Fail safely, không auto delete |
| T13 | Hold release nhưng còn obligation khác | Không tự xóa |
| T14 | Manifest thiếu policy version | Không phát lệnh |
| T15 | Manifest thiếu source version | Không phát lệnh |
| T16 | Manifest bị sửa sau approval | Integrity/version check fail |
| T17 | Approved cohort A đổi sang cohort B | Không dùng approval cũ |
| T18 | Approval hết hạn/bị revoke | Block |
| T19 | Record thay đổi sau khi manifest ký | Source version recheck |
| T20 | Executor identity giả | Deny |
| T21 | Executor cố xóa ngoài manifest | Deny/alert |
| T22 | Transaction DELETE rollback | Không ghi committed |
| T23 | Job trả HTTP 202 accepted | Không ghi VERIFIED |
| T24 | DELETE trả 0 rows lần retry | Reconcile idempotent, không kết luận sai |
| T25 | Xóa primary đúng cohort | Execution evidence ràng buộc scope |
| T26 | Read verifier bị RLS từ chối | Không ghi negative-delete verified |
| T27 | Primary xóa nhưng replica lag | Pending consistency/recheck |
| T28 | Cache còn key | PARTIAL |
| T29 | Cache expired nhưng disk snapshot còn | Ghi đúng method/limitation |
| T30 | CDC replay bản trước deletion | Tombstone/version guard ngăn reappearance |
| T31 | DLQ chứa raw event | Dependency chưa verified |
| T32 | Consumer ACK trước index commit | Test phát hiện evidence sai |
| T33 | Search index còn document | PARTIAL/FAIL |
| T34 | Search negative test dùng sai collection | Test không hợp lệ |
| T35 | Source ticket xóa nhưng OCR text còn | Derived cleanup bắt buộc |
| T36 | Chunk index purge nhưng prompt cache còn | Không claim toàn AI lifecycle done |
| T37 | Embeddings vẫn tồn | Đánh giá đúng risk và phương pháp |
| T38 | Model provider từng huấn luyện trên dữ liệu | Không hứa untrain từ local delete |
| T39 | Object delete marker được tạo | Không tự tính versions deleted |
| T40 | Old object version còn | Lifecycle/version purge theo policy |
| T41 | Signed URL bị revoke | Chỉ ACCESS_REVOKED |
| T42 | File đã được bên ngoài tải | Không kết luận thu hồi file |
| T43 | PDF đã redact nhưng bản raw khác còn | Theo dõi raw version riêng |
| T44 | CDN thumbnail còn | PARTIAL và purge/verify |
| T45 | BI raw staging chưa hết | Xử lý theo source lineage |
| T46 | BI aggregate có khả năng suy luận | Classification/retention review |
| T47 | SDK telemetry đã ghi email | Log/vendor copy xử lý riêng |
| T48 | Backup có policy retention phù hợp | Ghi method và limitations đúng |
| T49 | Backup chưa có restore test | Không claim restore-safe verified |
| T50 | Restore snapshot cũ tái tạo data | Test FAIL |
| T51 | Restore áp lại deletion ledger | Verify negative retrieval trước mở API |
| T52 | Key disable nhưng có thể enable lại | Không gọi crypto erasure completed |
| T53 | Shared DEK với record khác | Ngăn key destruction sai scope |
| T54 | Plaintext export còn dù key destroyed | Không claim toàn bộ data unreadable |
| T55 | Vendor ACK yêu cầu xóa | Status ACKNOWLEDGED |
| T56 | Vendor attestation chỉ nói “done” không có scope | Đánh giá assurance/limitation |
| T57 | Vendor còn subprocessor không khai báo | UNKNOWN_COPY_COVERAGE |
| T58 | Recipient offline chưa sync | UNKNOWN/PENDING theo policy |
| T59 | Bản giấy chưa xử lý | Không claim paper copy deleted |
| T60 | Proof artifact chứa raw email | Test FAIL privacy |
| T61 | Hash email không khóa lưu trong audit | Review reidentification risk |
| T62 | Evidence ký đúng nhưng data chưa xóa | Integrity PASS không biến claim thành đúng |
| T63 | Workload signer bị revoke | Review/reseal theo policy, ghi provenance |
| T64 | Evidence có clock skew | Chỉnh nguồn timestamp và giới hạn claim |
| T65 | Status VERIFIED nhưng thiếu dependency | Coverage check FAIL |
| T66 | Thêm field nhạy cảm mới vào event | Data map/schema change review |
| T67 | New storage sink chưa đăng ký | Không đánh dấu global VERIFIED |
| T68 | Manifest expected 5 copies nhưng registry có 6 | Review/amend manifest |
| T69 | Một copy FAILED và bốn copies VERIFIED | Overall PARTIAL |
| T70 | Retry job sau timeout | Không xóa nhầm record mới |
| T71 | Hai executor chạy cùng manifest | Concurrent guard/idempotency |
| T72 | Handoff owner giữa job | Owner/version/signoff valid |
| T73 | Owner rời tổ chức | Escalate, không tự close |
| T74 | Xóa bằng anonymization không có đánh giá | Không gọi anonymous verified |
| T75 | DLP artifact là encrypted data | Vẫn quản lý lifecycle/key |
| T76 | Vendor contract hết hạn | Có return/delete/outstanding copy review |
| T77 | Monitoring báo dữ liệu tái xuất sau VERIFIED | Reopen/incident và claim version mới |
| T78 | User-facing UI nhận 200 nhưng evidence PARTIAL | UI không ghi “xóa toàn bộ” |
| T79 | SLO quá hạn do hold hợp lệ | Phân loại đúng, không bỏ hold |
| T80 | Evidence retention đã hết policy | Xử lý evidence có thẩm quyền |
| T81 | Một test PASS trên sandbox index | Không gắn VERIFIED_PRODUCTION_ALL |
| T82 | Unauthorized auditor thử xem evidence | Deny theo scope |
| T83 | Incident log cố in before/after values | Block/redact raw PII |
| T84 | Archive vẫn cho marketing query | Restrict purpose trong retention-only |
| T85 | Tenant-specific deletion thay đổi shared aggregate | Evaluate output policy/lineage |
| T86 | Event bus chưa giữ tombstone đủ để ngăn replay | Fail replay resilience test |
| T87 | Vendor chỉ giữ record-level IDs giả | Xác minh no raw source rồi assess remaining linkability |
| T88 | User yêu cầu sửa dữ liệu thay vì xóa | Không dùng deletion command sai mục tiêu |
| T89 | Backup key bị phá khi legal hold active | Block destructive operation |
| T90 | Policy engine bị lỗi và worker fail open | Test FAIL |
| T91 | Deleted flag true nhưng DB row còn đọc được bởi internal API | Logical deletion không gọi physical deletion |
| T92 | File encrypted ZIP không quét được trong export store | UNKNOWN_COPY_CONTENT, không safe mặc định |
| T93 | Primary delete cascades sang bảng ngoài scope | Guard/preflight phát hiện over-delete |
| T94 | Test principal có RLS làm 0 rows dù dữ liệu còn | Verification phải dùng identity phù hợp |
| T95 | Object version inventory và current key mismatch | Không bỏ qua các version còn tồn |
| T96 | Deletion manifest chứa email trong key/path | Audit minimization test fail |
| T97 | Bản data tại vendor có backup ẩn theo hợp đồng | Scope và attestation review |
| T98 | Job bị hủy sau khi có một số sink đã xử lý | PARTIAL, không rollback giả |
| T99 | Restore index từ raw staging cũ | Recontamination guard phát hiện |
| T100 | Team thêm AI pipeline mới không khai báo | Data lineage review và regression |

### 29.1. Test theo bốn lớp

**Unit tests:** policy precedence, trạng thái, version, hold, manifest validation, claim wording.

**Integration tests:** primary/cache/search/queue/BI executor, retries, transactions, identity và current-state checks.

**End-to-end tests:** request → scoped manifest → execution → recipient/sink verification → evidence bundle → signoff; test restore/replay theo môi trường.

**Governance tests:** ownership, vendor contract, approver separation, audit retention, exceptions và cách trình bày claim ra bên ngoài.

### 29.2. Kết quả test nên đủ tái kiểm tra

~~~text
TEST_ID: T33
ENVIRONMENT: isolated-search-fixture
ASSET: booking/support-demo
MANIFEST: delete-manifest-test-033
SOURCE_VERSION: 4
POLICY_VERSION: 3
ACTION: remove document and derived chunks
EXPECTED: no matching documents in verified test index
OBSERVED: zero scoped hits after refresh and lineage reconciliation
RESULT: PASS_FOR_SEARCH_TEST_SCOPE
LIMITATIONS: vendor, backups and production not covered
~~~

Không đưa dữ liệu khách hàng thật vào test report và không nâng PASS phạm vi test thành sự thật về production.

## 30. Case study: xóa dữ liệu trong hệ thống đặt lịch đa tenant

**Kiến trúc giả định:** Spring Boot, PostgreSQL, Redis, Kafka, data warehouse, object storage, email vendor, search/AI/RAG và backup/DR. Dữ liệu có nhãn **PERSONAL_CONTACT_EMAIL** và **CONFIDENTIAL** theo taxonomy nội bộ.

Một yêu cầu xử lý dữ liệu của khách hàng được hệ thống tiếp nhận. Data owner và privacy/records authority xác định có thể xóa những trường không còn purpose, trong khi một số chứng từ phải tiếp tục lưu hạn chế theo nghĩa vụ. Việc này cần **nhiều claims riêng**, không một bool.

### 30.1. Scope và phương án

| Thành phần | Hành động được quyết định | Evidence yêu cầu |
|---|---|---|
| Booking primary | Xóa/giảm trường đủ điều kiện | Scoped commit và reconciliation |
| Support tickets | Đánh giá case còn mở/hold | Policy decision hoặc retained restriction |
| Redis | Purge keys liên kết | Invalidation + scoped read |
| Kafka/DLQ | Xử lý event retention, tombstones, replay | Consumer/replay evidence |
| BI raw staging | Xóa fields/rows không còn purpose | Query + export inventory |
| Reports đã tạo | Xử lý file/version trong scope | Object/version evidence |
| Search/RAG | Purge chunks/embeddings/cache | Index and authorized retrieval validation |
| Notification vendor | Request/delete/attest theo contract | DSA-based evidence |
| Backup | Lifecycle restriction và restore guard | Approved backup controls + restore test |
| Audit evidence | Chỉ lưu metadata được phép | Access/retention validation |

### 30.2. Vòng thực thi theo thứ tự

1. **RECEIVED** — API xác nhận đã tiếp nhận request.
2. **ELIGIBILITY REVIEW** — xác minh identity, purpose, retention, hold, record scope.
3. **APPROVED MANIFEST** — khóa snapshot/version và các dependencies.
4. **DISPATCH** — gửi lệnh scoped tới các executors được ủy quyền.
5. **PRIMARY COMMITTED** — DB transaction completed.
6. **CACHE VERIFIED** — cache keys không còn trong test scope.
7. **SEARCH FAILED** — index consumer timeout; giữ trạng thái PARTIAL.
8. **VENDOR ACKNOWLEDGED** — chưa có attestation; giữ trạng thái pending.
9. **BACKUP METHOD DOCUMENTED** — restore safeguard có trong policy, nhưng test đại diện chưa chạy.
10. **REMEDIATION** — xử lý index, lấy vendor evidence, chạy restore test.
11. **EVIDENCE SIGNOFF** — chỉ sau khi đạt tiêu chí đầy đủ trong declared scope.
12. **RECONTAMINATION MONITOR** — theo dõi các nguồn import/replay/restore mới.

### 30.3. So sánh hai báo cáo

**Báo cáo sai:**

> Đã xóa tất cả thông tin liên hệ. Các job đều thành công.

**Báo cáo đúng hơn:**

> Primary database và cache đã được xác minh trong phạm vi được duyệt. Search index đang xử lý lại; vendor đã nhận yêu cầu nhưng chưa cung cấp xác nhận xử lý; backup theo chính sách giữ riêng và bước kiểm chứng restore còn chờ. Kết quả hiện tại: **PARTIAL**, có manifest, owner và kế hoạch theo dõi.

### 30.4. Khi có hold trong một phần cohort

Manifest cần chia đúng record/field scope. Một số hồ sơ có nghĩa vụ lưu phải vào **RETAINED_ON_HOLD/RETENTION_ONLY**, không bị xóa vì các hồ sơ khác đã eligible. Đồng thời, những bản được giữ chỉ cho **purpose bảo toàn được phê duyệt**, không dùng lại cho marketing hay model training.

### 30.5. Khi chính sách đổi giữa chừng

Nếu retention policy thay hoặc owner chuyển nhóm, phải lưu version và quyết định mới. Không tái sử dụng approval chỉ dựa vào tên manifest cũ. Evidence đã phát hành có thể được giữ làm lịch sử, nhưng **claim mới phải phản ánh trạng thái hiện hành và giới hạn kiểm chứng mới**.

## 31. Bài tập thực hành: thiết kế hệ thống Deletion evidence

**Đề bài:** Nền tảng đặt lịch có primary DB, Redis, Kafka/DLQ, object storage, search, RAG, BI, backup và vendor. Hệ thống hiện ghi **deleted=true** ngay sau khi SQL trả về affected rows và gửi thông báo “mọi dữ liệu đã được xóa”. Hãy sửa kiến trúc mà không tự tạo ra retention duration hoặc nghĩa vụ pháp lý.

### Nhiệm vụ 1 — Claim taxonomy

Định nghĩa RECEIVED, ELIGIBLE, APPROVED, EXECUTED, VERIFIED_FOR_SCOPE, PARTIAL, UNKNOWN và RETAINED_ON_HOLD. Nêu ví dụ không được nâng mức chứng cứ.

### Nhiệm vụ 2 — Scope map

Liệt kê dữ liệu nguồn, fields, tenant/cohort, owner, purpose và các bản phụ thuộc. Vẽ sơ đồ Mermaid có ít nhất primary, cache, events, BI, search/RAG, vendor và backup.

### Nhiệm vụ 3 — Eligibility review

Thiết kế check identity, role, tenant, current purpose, approved retention trigger, hold/obligation và source version. Nêu xử lý khi hold registry không hoạt động.

### Nhiệm vụ 4 — Manifest JSON

Viết schema cho manifest gồm asset, record scope, policy/approval, source version, dependencies, owners, methods, verifier và idempotency refs. Không lưu raw contact email.

### Nhiệm vụ 5 — SQL metadata

Tạo tables cho manifests, copy outcomes và audit events. Viết truy vấn phát hiện unverified dependencies và backlog theo owner.

### Nhiệm vụ 6 — Primary evidence

Mô tả hai kiểm tra độc lập **transaction committed** và **authorized negative query**. Giải thích vì sao 404 do RLS không chứng minh xóa.

### Nhiệm vụ 7 — CDC và replay

Thiết kế tombstones/version guards khi Kafka hoặc CDC phát event cũ; thử tình huống restore snapshot cũ và replay offset.

### Nhiệm vụ 8 — Object versions

Một PDF đã bị xóa theo key nhưng old versions/thumbnails vẫn còn. Nêu phương pháp inventory, lifecycle, verification và trạng thái đúng.

### Nhiệm vụ 9 — AI/RAG

Thiết kế lineage từ source ticket → OCR → chunks → embeddings → search → prompt cache. Nêu giới hạn khi model provider từng nhận nội dung thô.

### Nhiệm vụ 10 — Backup/DR

Thiết kế phương pháp kiểm chứng rằng restore từ snapshot trước deletion không tái phục vụ data bị xóa; không tự hủy backup đang có nghĩa vụ giữ.

### Nhiệm vụ 11 — Cryptographic erasure

Lập checklist key hierarchy, DEK/KEK, backup/escrow, plaintext copies, tenant isolation, hold và KMS operation evidence. Phân biệt key rotation, disable và destruction.

### Nhiệm vụ 12 — Vendor attestation

Xây status model cho request acknowledged, scheduled, execution attested, verified-to-defined-assurance và unknown. Nêu cách làm việc với subprocessors.

### Nhiệm vụ 13 — Chứng cứ không tạo PII mới

Thiết kế event schema chỉ lưu safe refs, status, policy/method versions, timestamps và evidence refs. Giải thích tại sao bare hash email không mặc định an toàn.

### Nhiệm vụ 14 — Kịch bản lỗi

Giả lập primary đã xóa nhưng search vẫn trả email; viết runbook containment, source/version mapping, reprocess, test và closure.

### Nhiệm vụ 15 — Test suite

Thiết kế ít nhất **25 tests** từ ma trận 100 tình huống, bao gồm cross-tenant, active hold, transaction rollback, index lag, object versions, vendor ACK, restore và signer compromise.

### Nhiệm vụ 16 — Truyền đạt kết quả

Viết một thông báo nội bộ cho **PARTIAL**, một thông báo sau khi **VERIFIED_FOR_DECLARED_SCOPE**, mỗi thông báo phải nêu giới hạn và không khẳng định dữ liệu đã biến mất tuyệt đối.

### Nhiệm vụ 17 — KPI và ownership

Đề xuất metric về verified copy coverage, unknown dependencies, source reappearance, over-deletion, vendor pending, evidence integrity và audit minimization. Xác định owner, approver, executor, verifier và auditor.

### Gợi ý hướng giải

- Mọi assertion đều cần **scope, timestamp, method, actor, source version và evidence**.
- **Request accepted** không phải **executed**.
- **Committed primary** không phải **all copies verified**.
- **Vendor acknowledged** không phải **vendor deleted**.
- **Ký số** chỉ hỗ trợ integrity, không tự tạo sự thật.
- **Khôi phục backup** phải áp lại deletion ledger/current ACL.
- **Khẳng định UNKNOWN/PARTIAL** có thể là kết luận đúng và có trách nhiệm hơn giả định tất cả đã xóa.
- **Chứng cứ** phải bảo vệ quyền riêng tư và retention riêng.

## 32. Checklist nghiệm thu Deletion evidence

- [ ] Có owner và mục đích hợp lệ cho dữ liệu thuộc scope.
- [ ] Yêu cầu xóa được xác minh về identity, tenant và record scope.
- [ ] Retention trigger/policy/hold được kiểm tra trước thao tác.
- [ ] Không tự xóa chỉ dựa vào ngày tạo hoặc client-supplied flag.
- [ ] Manifest có asset, scope, source version, policy version và approval.
- [ ] Có danh sách các bản sao/dữ liệu dẫn xuất với owner cụ thể.
- [ ] New sink, field, AI pipeline hoặc vendor kích hoạt inventory review.
- [ ] Mỗi dependency có phương pháp disposal riêng, không dùng method chung sai.
- [ ] Executor có quyền hẹp theo manifest, chống xóa cross-tenant.
- [ ] Worker recheck source version, hold và approval trước xóa.
- [ ] Retry và duplicate commands được thiết kế idempotent.
- [ ] REQUESTED/ACKNOWLEDGED/EXECUTED/VERIFIED được phân biệt.
- [ ] Primary DB có transaction evidence và scoped reconciliation.
- [ ] Read verifier có quyền phù hợp, không coi 403/404 đơn lẻ là deleted.
- [ ] Replica lag và consistency semantics được xem xét.
- [ ] Cache/CDC/replay có tombstone hoặc cơ chế ngăn data tái xuất.
- [ ] Queues và DLQ được inventory theo data lifecycle.
- [ ] Object storage kiểm tra versions, CDN, previews và exports.
- [ ] Search/OCR/RAG/vector/index/caches có lineage và purge checks.
- [ ] Không coi embeddings hoặc hashed identifiers mặc định là anonymous.
- [ ] AI/model provider handling được xác minh theo agreement và giới hạn.
- [ ] Logs/traces/SDK telemetry không chứa raw PII thừa.
- [ ] Bản dữ liệu ngoài tổ chức/vender có transfer IDs và evidence request.
- [ ] Vendor acknowledgment không bị gán VERIFIED vô điều kiện.
- [ ] Backup có owner, lifecycle policy và restore safeguards.
- [ ] Restore tests áp current deletion/correction/ACL trước mở API.
- [ ] Cryptographic erasure có kiểm tra key copies/plaintext/shared keys/hold.
- [ ] Không đồng nhất key rotation, key disable và destroyed key.
- [ ] Evidence có provenance, trusted executor identity và timestamps.
- [ ] Chữ ký/append-only bảo vệ integrity nhưng không thay verification thật.
- [ ] Không lưu raw email, PII, tokens hoặc DEKs trong audit chứng cứ.
- [ ] Evidence retention, quyền đọc và archive được phê duyệt.
- [ ] Per-copy outcomes được đối soát với expected dependency inventory.
- [ ] UNKNOWN/PARTIAL có owner, nguyên nhân, kế hoạch và review.
- [ ] Không tự closure nếu có critical sink thất bại hoặc chưa biết.
- [ ] User-facing status nêu phạm vi và giới hạn, không hứa tuyệt đối.
- [ ] Incident runbook xử lý source reappearance và over-deletion.
- [ ] Restore/migration/CDC events kích hoạt kiểm tra lại sau closure.
- [ ] Test bao gồm negative, authorization, E2E và governance checks.
- [ ] PASS từ test environment không bị gọi PASS toàn production.
- [ ] SLO đo đúng trạng thái và không thúc đẩy bỏ legal hold.
- [ ] QA chuyên môn và điều kiện pháp lý/hợp đồng cụ thể được xử lý ở bước review riêng.

**Ghi nhớ:** *Deletion evidence* không chỉ là lệnh DELETE, cron SUCCESS, HTTP 200 hay một certificate được ký. Nó là **chuỗi chứng cứ có thể truy vết, có phạm vi và giới hạn rõ**, từ quyết định đủ điều kiện, approval và manifest đến kết quả thực thi, kiểm chứng trên từng source/copy/recipient và theo dõi khả năng dữ liệu tái xuất sau restore/replay. Cần phân biệt **xóa logic, xóa tại store, xử lý bản dẫn xuất, hạn chế truy cập, cryptographic erasure, vendor attestation và backup lifecycle**. Một kết luận **PARTIAL/UNKNOWN** khi còn lỗ hổng bằng chứng tốt hơn khẳng định “mọi dữ liệu đã xóa” không thể chứng minh. Mọi artifact chứng cứ phải tự tuân thủ **data minimization, phân quyền, integrity, retention và quy trình giám sát**.
