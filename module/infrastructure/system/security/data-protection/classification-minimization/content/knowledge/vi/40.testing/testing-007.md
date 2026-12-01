# Test deletion – Kiểm thử xóa dữ liệu xuyên vòng đời và các bản sao

**Test deletion** là hoạt động kiểm chứng rằng một **quyết định xóa, hạn chế xử lý hoặc chấm dứt lưu giữ dữ liệu** được áp dụng đúng cho **đối tượng, loại bản ghi, mục đích, phạm vi, hệ thống và các bản sao liên quan**, đồng thời không phá hủy dữ liệu đang phải giữ theo nghĩa vụ hợp lệ. Một kiểm thử xóa đạt yêu cầu không chỉ gọi API DELETE rồi nhìn thấy HTTP 200 hoặc kiểm một hàng trong database biến mất; nó phải xem dữ liệu có còn **được đọc, tìm kiếm, export, replay, phục hồi, sao chép hoặc xử lý bởi bên thứ ba** sau thời điểm quyết định có hiệu lực hay không.

Ví dụ, một khách hàng đã hoàn tất quy trình xóa thông tin liên hệ không còn cần thiết. Bảng **customer_profile** đã đổi contactEmail thành NULL, nhưng email cũ vẫn tồn tại ở **support SaaS, search index, Kafka before-image, object export, CI snapshot, error log và backup**. Một bài unit test chỉ assert customer.getEmail() == null sẽ PASS, trong khi hệ thống chưa chứng minh được việc xóa đúng phạm vi và chưa ngăn backup cũ **hồi sinh email** khi restore.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Testing**, bài học này gắn việc xóa với **kiểm kê dữ liệu, nhãn phân loại, mục đích xử lý, data minimization, masking, retention, quyền truy cập, log, bản sao, dữ liệu kiểm thử và nhà cung cấp**. Người học sẽ thiết kế **test oracle theo quyết định xóa, data-flow và copy graph, state machine, test fixtures synthetic, API/SQL/message/backup/vendor test cases, bằng chứng và metrics** để phân biệt phần đã xác minh với phần chỉ được vendor xác nhận hoặc chưa thể quan sát.

> **Nguyên tắc trung tâm:** **DELETE thành công ở một endpoint không đồng nghĩa toàn bộ dữ liệu đã biến mất.** Kết luận phải nêu **xóa cái gì, vì sao, ở đâu, từ lúc nào, đối với ai, phần nào phải giữ, copy nào đã được xử lý và bằng chứng nào chứng minh được**. Khi không thể kiểm tra một bản sao hoặc có valid hold/record-class restriction, dùng trạng thái có phạm vi như **PARTIALLY_VERIFIED, PROVIDER_ATTESTED, HOLD_APPLIED, RESTORE_SUPPRESSION_VERIFIED hoặc UNKNOWN**, không khẳng định ALL_COPIES_DELETED.

## 1. Test deletion là kiểm thử điều gì?

Một bài test xóa cần xem **quyết định**, **quá trình thực hiện** và **hiệu lực đối với người dùng/consumer**.

| Lớp kiểm thử | Câu hỏi | Ví dụ oracle |
| --- | --- | --- |
| **Decision authorization** | Yêu cầu xóa có được phép, đúng subject/tenant/purpose và record class? | Không xóa dữ liệu tenant B khi actor tenant A yêu cầu. |
| **Scope resolution** | Xác định đúng fields, records, relationships và retention obligations? | Chỉ xóa contact không cần, giữ hóa đơn theo valid policy nếu cần. |
| **Execution** | Các deletion tasks thực chạy ở đúng stores/copies? | Primary, search, cache và approved vendors có kết quả riêng. |
| **Serving suppression** | Dữ liệu bị hạn có còn được trả qua API/search/export không? | GET/export/AI retrieval không cung cấp email đã bị xóa. |
| **Propagation** | Decision tới queues, events, downstream services và replicas? | Consumer xử lý deletion event idempotently. |
| **Restore safety** | Historical backup/snapshot có phục vụ dữ liệu cũ sau restore? | Reconcile current deletion ledger trước mở reads/exports. |
| **Hold/exception** | Bản ghi có valid hold được bảo vệ đúng scope? | Không hard-delete record phải giữ; chặn mục đích sử dụng không còn phép. |
| **Evidence** | Có chứng minh trạng thái theo từng copy và thời điểm? | Task receipts, verification probes, vendor attestation với limitations. |

### Không chỉ là test HTTP DELETE

Trong nhiều hệ thống, deletion bắt đầu từ **privacy request**, **retention expiration**, **tenant offboarding**, **document withdrawal**, **contract end**, **data correction** hoặc **incident remediation**. Cùng một endpoint DELETE có thể không tồn tại; quy trình có thể là **workflow bất đồng bộ có approval, holds và downstream tasks**.

### Đích của bài học

Đưa ra những **testable invariants** để chứng minh các bản ghi và bản sao **không còn được xử lý ngoài scope**, đồng thời không tuyên bố quá mức về physical deletion khi chỉ có logical suppression, backup expiry hoặc attestations.

## 2. Phân biệt deletion, restriction, retention, correction và anonymization

| Hành động | Kết quả mong muốn | Không nên nhầm với |
| --- | --- | --- |
| **Hard delete** | Loại record/bytes khỏi một store theo semantics cụ thể | Xóa toàn backups, logs, replicas nếu chưa kiểm. |
| **Soft delete/tombstone** | Đánh dấu record không còn active/serve; có thể vẫn giữ bytes | Physical erasure. |
| **Logical restriction** | Ngăn use/disclosure ngoài mục đích được phép | Xóa dữ liệu khỏi tất cả stores. |
| **Retention expiry** | Bắt đầu disposition theo record-class trigger | Mọi tài sản hết hạn ngay tại một ngày cố định. |
| **Correction** | Giá trị mới thay giá trị cũ ở những copies liên quan | Xóa mọi lịch sử có nghĩa vụ giữ. |
| **Pseudonymization** | Thay định danh bằng token có thể link/mapping | Anonymous hoặc deletion. |
| **Anonymization** | Loại khả năng nhận diện trong phạm vi threat model hợp lý đã được đánh giá | Hash tên/email hoặc chỉ bỏ direct identifier. |
| **Crypto erasure** | Làm dữ liệu không thể giải mã theo key design và kiểm chứng được | Tự động xóa mọi plaintext/extracted copy. |
| **Return/export then delete** | Trả dữ liệu theo scope, sau đó disposition tại vendor | Revoke connection đơn thuần. |

**Test deletion phải dùng định nghĩa rõ ràng của completion**. Ví dụ **SUPPRESSED_FOR_SERVING** có thể đạt trước **PHYSICAL_PURGE_CONFIRMED**, trong khi **VALID_HOLD** yêu cầu tiếp tục giữ một bản sao restricted. Không ép mọi workflow về một boolean deleted=true.

## 3. Tại sao việc xóa khó hơn tạo và đọc?

Dữ liệu được sao chép để phục vụ **hiệu năng, tìm kiếm, phân tích, độ bền và tích hợp**. Một bản ghi có thể có **nhiều representations** và được xử lý bằng những công nghệ có semantics khác nhau.

~~~mermaid
flowchart TD
  R["Approved deletion / retention decision"] --> RES["Resolve subject, scope, holds and current policy"]
  RES --> LED["Durable deletion ledger and serving gate"]
  LED --> P["Primary database"]
  LED --> C["Cache and CDN"]
  LED --> S["Search / vector indexes / AI summaries"]
  LED --> E["CDC, broker, DLQ and replay"]
  LED --> W["Warehouse, exports and analytics"]
  LED --> V["Vendor SaaS and subprocessors"]
  LED --> B["Snapshots, backups, restore"]
  LED --> T["QA/test fixtures, logs and artifacts"]
  P --> PROOF["Per-copy status and evidence"]
  C --> PROOF
  S --> PROOF
  E --> PROOF
  W --> PROOF
  V --> PROOF
  B --> PROOF
  T --> PROOF
  PROOF --> DEC{"Scope verified?"}
  DEC -->|No| X["Pending / hold / exception / investigation"]
  DEC -->|Yes| FIN["Verified only within declared scope"]
~~~

### Ba dạng bất nhất

1. **Spatial:** primary đã xử lý, downstream copy chưa xử lý.
2. **Temporal:** lúc xóa đã đúng, nhưng retry, replay hoặc restore sau đó tạo lại dữ liệu.
3. **Semantic:** API báo deleted nhưng chỉ ẩn ở UI, hoặc chính sách nói xóa CONTACT nhưng còn email trong FREE_TEXT/AI summary.

### Ràng buộc hệ phân tán

Không phải mọi store hỗ trợ transaction ACID chung. Hệ thống thường cần **workflow, durable queue, idempotent handlers, retries, reconciliation và evidence theo thời điểm**; test phải đánh giá semantics phù hợp thay vì giả định xóa đồng bộ toàn thế giới.

## 4. Test oracle phải đến từ quyết định có thẩm quyền

Không lấy một lệnh SQL DELETE hoặc response status 200 làm nguồn quyết định. **Oracle** cần biết **ai yêu cầu, quyền gì, lý do/mục đích, record class nào, hold nào và data-map đang dùng phiên bản nào**.

~~~yaml
deletionDecision:
  decisionRef: "deletion-decision-test-042"
  decisionVersion: 3
  subjectRef: "subject-test-a"
  tenantRef: "tenant-test-a"
  action: DELETE_OR_RESTRICT
  purposeEndedRefs: [MARKETING_CONTACT, EXPIRED_SUPPORT_CONTACT]
  eligibleRecordClassRefs: [CUSTOMER_CONTACT, SUPPORT_TEMP_ATTACHMENT]
  protectedRecordClassRefs: [ACTIVE_FINANCIAL_RECORD]
  sourceClassificationRegistryRef: "DATA_LABELS@4"
  lifecyclePolicyRef: "RECORD_LIFECYCLE@6"
  holdDecisionRef: "hold-scope-review-opaque-1"
  approvedRecipientScopeRefs: [INTERNAL_CONTACT_SOR, APPROVED_SUPPORT_VENDOR]
  createdByRef: "authorized-privacy-workflow"
  approvedAt: "2026-11-30T08:30:00Z"
  currentState: APPROVED
~~~

Đây là **test fixture minh họa**, không phải thỏa thuận pháp lý hoặc cấu hình tự thực thi trong Spring Boot. Giá trị **subjectRef/tenantRef phải được resolve từ trusted identity registry**, không tin actor tự khai target subject rồi xóa của người khác.

### Phân biệt policy với runtime

Oracle cần hai loại evidence: **decision scope** cho biết điều phải xảy ra; **runtime verification** cho biết điều đã quan sát được. Nếu primary đã xóa nhưng search còn trả giá trị cũ, runtime FAIL dù decision được ký đúng.

## 5. Phân loại dữ liệu và record class điều khiển phạm vi xóa

Một chủ thể có thể có **contact profile, hóa đơn, ticket, identity document, log, backup** với mục đích và nghĩa vụ khác nhau. Chỉ dùng sensitivity cao/thấp để xác định thời hạn/xóa là sai.

| Asset | Classification gợi ý | Quyết định xóa cần hỏi |
| --- | --- | --- |
| **Contact email/phone** | CONTACT / CONFIDENTIAL | Purpose nào còn hiệu lực? Những vendor nào nhận? |
| **Shipping address** | LOCATION / CONFIDENTIAL | Shipment đã kết thúc? Có delivery evidence cần giữ? |
| **Invoice/ledger** | FINANCIAL_RECORD / RESTRICTED_BY_RECORD_CLASS | Nghĩa vụ lưu giữ hoặc hold hợp lệ nào áp dụng? |
| **Identity document** | IDENTITY / RESTRICTED | Dữ liệu raw, OCR, thumbnail, refs, verification results? |
| **Support ticket** | FREE_TEXT / CONTENT_SENSITIVE | Có contact/identity/secret trong notes, attachments? |
| **Fraud inference** | INFERRED_PROFILE / PURPOSE_RESTRICTED | Feature và purpose nào được phép giữ/use? |
| **Logs/traces** | METADATA hoặc PERSONAL_DATA tùy nội dung | Raw bodies, correlation keys, incident evidence/retention? |
| **Test fixtures** | SYNTHETIC hoặc PRODUCTION_DERIVED | Provenance và copies ở Git/CI/test DB? |
| **Backups** | Protection floor của dữ liệu có thể phục hồi | Expiry, restore controls, valid holds? |

**Deletion scope không mặc định là toàn tài khoản**. Một người yêu cầu xóa marketing profile có thể không đồng nghĩa yêu cầu xóa mọi hóa đơn; một record class có valid hold có thể tiếp tục lưu nhưng phải **bị hạn use/access đúng mục đích**.

### Kiểm thử ưu tiên nguồn

Trước khi kiểm “xóa đúng chưa”, xác nhận **source-of-record ownership**: profile ở đâu, derived copies do ai quản lý, mapping giữa userRef và customerRef có version hay không. Xóa ở service sai source có thể không thay đổi gì hoặc tạo split-brain.

## 6. Data inventory và graph bản sao là test scope

Không thể kiểm chứng “đã xóa hết” nếu không biết **các nơi dữ liệu có thể tồn tại**. Test deletion dùng **inventory có owner, copy type, region, retention, transform và lookup keys**, đồng thời có discovery để tìm những đường chưa được đăng ký.

| Copy surface | Câu hỏi |
| --- | --- |
| **Transactional DB** | Parent/child rows, JSON, audit history, soft delete, partitions? |
| **Read replica** | Replication lag và quyền phục vụ dữ liệu cũ? |
| **Object store** | Original, versions, thumbnails, OCR, presigned links? |
| **Cache/CDN** | Key chứa principal/tenant? Có invalidation sau revoke? |
| **Search/vector index** | Documents, chunks, embeddings, summaries, ACL filters? |
| **Kafka/CDC** | Before/after, snapshot, tombstone, topic retention, DLQ/replay? |
| **Warehouse/BI** | Raw joins, aggregates, exports, materialized views? |
| **SaaS/subprocessors** | Ingestion, internal logs, backups, AI, export? |
| **Logging/APM** | Bodies/headers/query params, support diagnostics, screenshots? |
| **QA/CI** | Fixtures, dumps, temp tables, reports, screenshots, local clones? |
| **Backup/DR** | Full/incremental, WAL/PITR, restore point, region, keys? |

### Coverage phải có mẫu số

Nếu catalog liệt kê 7 copies nhưng thực tế SDK gửi thêm error telemetry sang bên thứ ba, tuyên bố “7/7 copies đã xóa” chỉ phản ánh **inventory thiếu**. Kết hợp **source schemas, connector configs, event topics, network paths, vendor registers, log sinks và observed exports** để phát hiện gaps.

## 7. Các kiểu deletion có semantics khác nhau

| Kiểu | Ví dụ | Kiểm chứng tối thiểu |
| --- | --- | --- |
| **Record delete** | Xóa row và relations được phép | Không đọc/restore sai; referential integrity đúng. |
| **Field-level delete** | Gỡ contactEmail nhưng giữ orderRef | Field không xuất từ mọi representations; record class khác giữ đúng. |
| **Cascading delete** | Order attachment, preview, metadata | Không orphan hoặc xóa vượt scope. |
| **Tombstone/suppression** | CDC DELETE marker | Serving/consumer chặn, raw old value có lifecycle riêng. |
| **Partition expiry** | Drop partition log hết hạn | Chỉ đúng partition/record class, không xóa hold ngoài ý muốn. |
| **Object version purge** | Xóa phiên bản file | Current và prior versions, replication, derived previews. |
| **Crypto erasure** | Hủy key theo data scope | Không còn key/copy plaintext/alternate decrypt path. |
| **Vendor deletion** | Request SaaS purge | Receipt, search/export/backend retention và attestation scope. |
| **Retention suppression** | Hold giữ dữ liệu không cho use khác | Hold-only access, logging, expiry/review. |

### Không có một boolean chung đủ nghĩa

Một API trả **deleted=true** có thể đang nói “inactive in UI”, “primary row purged” hoặc “vendor accepted asynchronous job”. Test cần contract ghi **semantics, operation scope, job status, copies và proof**.

## 8. Definition of done: nhiều trạng thái thay vì một cờ

Để tránh báo thành công quá mức, dùng **state machine có hướng xóa và evidence**. Ví dụ:

~~~text
REQUESTED
  -> AUTHORIZED
  -> SCOPE_RESOLVED
  -> HOLDS_AND_RETENTION_EVALUATED
  -> SERVING_RESTRICTED
  -> TASKS_QUEUED
  -> PRIMARY_APPLIED
  -> DOWNSTREAM_IN_PROGRESS
  -> VERIFIED_IN_SCOPE

Exception paths:
  INVALID_REQUEST / UNAUTHORIZED
  HOLD_APPLIED
  RETRY_REQUIRED
  VENDOR_ATTESTATION_PENDING
  COPY_UNKNOWN
  PARTIALLY_VERIFIED
  FAILED_REQUIRES_REMEDIATION
~~~

### State nên bao hàm gì?

**PRIMARY_APPLIED** chỉ là một milestone, không phải global done. **VERIFIED_IN_SCOPE** chỉ khi các **required copies và expected behaviors** trong coverage contract đã được kiểm, và **unobserved copies/valid holds** được ghi rõ. Với deletion không thể trực tiếp xác minh, trạng thái có thể là **PROVIDER_ATTESTED_WITH_LIMITATIONS**, không tự đổi thành physical erasure verified.

### Gate hành động khi có quyết định

Để tránh tiếp tục phục vụ dữ liệu trong khi cleanup chạy, có thể áp **serving restriction/tombstone** ngay khi quyết định hợp lệ đến, rồi hoàn tất asynchronous purge phía sau. Test cần chứng minh **GET/search/export/retry** không bypass restriction khi queue chậm.

## 9. Những bất biến cần kiểm thử

Một thiết kế deletion tốt có các **invariants** kiểm được bằng test:

1. **Authorization:** actor không được tự xóa dữ liệu của tenant/subject khác; privileged delete cần scope rõ.
2. **Scope:** chỉ eligible record classes/fields bị xử lý, valid holds được tôn trọng.
3. **No serving after effective restriction:** dữ liệu bị hạn không tiếp tục xuất qua paths đã xác định.
4. **Idempotency:** lặp event/job không gây hỏng thêm data hoặc phát lại payload bị xóa.
5. **No resurrection:** retry, replay, sync, import, restore không làm data cũ được phục vụ lại.
6. **Monotonic decision:** decision cũ hơn không rollback restriction mới.
7. **Referential correctness:** không tạo orphan hoặc xóa vượt parent-child scope.
8. **Purpose boundaries:** xóa theo một purpose không phá valid retention hoặc chia data cho purpose mới.
9. **Per-copy evidence:** trạng thái từng store/recipient có bằng chứng, unknown không coi PASS.
10. **Safe diagnostics:** audit/test/report không tạo thêm raw PII copies ngoài scope.

### Invariant phụ thuộc semantics

Một hợp đồng backup có thể cho phép **bản mã hóa được giữ tới vòng expiry theo policy**, miễn **không được restore/serve lại records bị hạn** khi chưa reconciliation; vì vậy invariant thực dụng là **no unauthorized reactivation**, không phải khẳng định mọi physical bit đã biến mất ngay sau request.

## 10. Negative tests phải được thiết kế từ đầu

Chỉ test đúng input hợp lệ có thể bỏ sót **cross-tenant delete, over-deletion, bypass khi hold, cache stale và replay**.

| Case | Expected |
| --- | --- |
| User A gọi xóa subject B | DENY; B không bị sửa và không bị lộ thông tin tồn tại nhạy cảm. |
| User gửi tenantRef tự khai khác trusted identity | Không dùng header làm authorization proof. |
| Support role READ được phép nhưng DELETE không | DELETE bị chặn, audit metadata-only. |
| Valid hold giữ invoice nhưng request xóa toàn account | Invoice đúng scope được giữ/hạn dùng; contact eligible vẫn xử lý. |
| Job delete chạy hai lần | Idempotent; không xóa record khác hay làm event rollback. |
| Retention policy thay trong lúc job đang chạy | Resolve current policy/decision version theo quy tắc được duyệt. |
| Deletion event đến muộn sau re-created record mới | Không xóa object generation mới trái decision scope. |
| Audit log sinh thêm raw email khi delete fail | Log-sink scan FAIL. |
| SaaS trả accepted nhưng chưa completed | Không đánh dấu verified; tiếp tục theo dõi task. |
| Kafka replay lại create cũ sau delete | Serving gate/reconciler chặn hồi sinh record. |

**Không dùng dữ liệu cá nhân thật để chứng minh denial hoặc cleanup** khi synthetic fixtures có thể mô tả đầy đủ quyền, mốc thời gian, record class, version và restore path.

## 11. Kiểm thử API: DELETE, privacy request và semantics bất đồng bộ

HTTP DELETE chỉ mô tả một phương thức giao tiếp, không định nghĩa **toàn bộ business/legal deletion workflow**. Một số nghiệp vụ dùng POST tạo **deletion request** vì cần approval, scoped resolution và long-running tasks. API có thể trả **202 Accepted**, còn 200/204 có thể mang nghĩa khác theo contract.

### Contract minh họa

~~~http
POST /privacy/deletion-requests
Authorization: Bearer <test-only-placeholder>
Content-Type: application/json

{
  "subjectRef": "subject-test-a",
  "requestScopeRef": "EXPIRED_CONTACT_DATA"
}
~~~

**Đây là request mô phỏng bằng placeholder**, không dùng token còn hiệu lực. API thực tế không nên mặc định tin subjectRef do caller khai; phải kiểm trusted principal, verified representative/owner relationship và action riêng.

~~~json
{
  "requestRef": "deletion-request-test-042",
  "state": "ACCEPTED_FOR_EVALUATION",
  "statusUrl": "/privacy/deletion-requests/deletion-request-test-042",
  "decisionRef": null
}
~~~

### Những assertion quan trọng

| Bước | Expected |
| --- | --- |
| **Submit** | Không rò record existence cho người không có quyền; request được kiểm authentication/authorization. |
| **Decision** | Owner/record-class/hold/purpose được xác nhận; không tin raw client claims. |
| **Idempotency** | Retry cùng idempotency key/trusted request không tạo hai destructive workflows. |
| **Status** | Trạng thái phản ánh từng milestone, không báo completed chỉ vì queue accepted. |
| **Error** | Safe reasonCode, không đưa customer contact hay SQL row vào body/log. |
| **Cancellation/hold** | Được xử lý theo policy/tiến độ, không hứa undo physical deletion. |
| **Concurrent updates** | Deletion gate không bị PUT/PATCH ghi lại giá trị cũ. |
| **Response** | Không trả raw PII hoặc bản sao bị xóa để chứng minh kết quả. |

### No-op và not-found

Một yêu cầu xóa record không tồn tại có thể **idempotently đạt target state** mà không tiết lộ record existence. Điều này khác việc báo **mọi bản downstream đều đã xóa**: workflow vẫn cần xác minh **copies có thể còn từ history**, hoặc xác định không có record/copy nào trong scope.

## 12. Kiểm thử quyền xóa theo actor, tenant, purpose và action

Xóa dữ liệu là hành động có thể không đảo ngược. Test cần đảm bảo **data subject, delegated representative, support staff, retention scheduler, security operator và vendor service account** có quyền khác nhau.

| Actor | Action | Kết quả minh họa |
| --- | --- | --- |
| **Subject A** | Request deletion cho own eligible contact | Có thể submit sau identity/authorization validation. |
| **Subject A** | Delete financial data có valid hold của B | Không tác động tới B; hold/policy được áp chính xác. |
| **Support agent** | Tạo request hỗ trợ subject đã xác thực | Phải có delegated workflow/scope, không direct purge mọi bảng. |
| **Retention scheduler** | Expire records theo approved record class | Đúng job identity, immutable policy version và approved scope. |
| **Vendor integration** | Thực thi deletion task cho records vendor đã nhận | Không có quyền bulk delete ngoài scope. |
| **DB admin** | Run destructive maintenance command | Technical access không thay business approval và evidence. |
| **Unauthenticated caller** | Query status hoặc delete subject khác | DENY hoặc safe response theo threat model. |

### Test cross-tenant cần hai phía

Không chỉ assert tenant A không xóa được B; xác minh **record B giữ nguyên**, **audit không tiết lộ B's metadata**, **A không thể đoán subjectRef rồi xem deletion status** và **admin/service principals có scope tương ứng**.

### Bulk deletion

Bulk operation nguy hiểm vì row count có thể lớn và dữ liệu đa record class. Cần kiểm **max scope, approval, dry-run count theo quyền, batch progress, hold exclusion, rollback/stop behavior**. Không dùng SELECT * rồi xóa mọi row của tenant vì một mục đích đã kết thúc.

## 13. Retention trigger và legal hold: kiểm xóa đúng lúc, không xóa quá tay

Retention được quyết định theo **record class, purpose, trigger, nghĩa vụ, hợp đồng và valid hold**; classification hỗ trợ handling nhưng không tự đặt ngày xóa.

~~~text
Example record decisions:
  contactForMarketing:
    trigger = approved marketing purpose ended
    disposition = delete or restrict as appropriate

  invoiceRecord:
    trigger = relevant record-class retention event
    disposition = retain if required, restricted access

  incidentEvidence:
    trigger = case closure + authorized disposition review
    disposition = hold-aware restricted evidence lifecycle
~~~

### Những test case không thể thiếu

1. Record hết purpose nhưng **không có hold**: delete hoặc restrict theo policy đã duyệt.
2. Record hết purpose nhưng **có valid hold**: không hard-delete trong hold scope; cấm sử dụng ngoài purpose hợp lệ.
3. Hold chỉ áp một document: không giữ toàn customer account vô thời hạn.
4. Hold được release: reevaluate record class/purpose, không tự xóa nếu có nghĩa vụ khác còn hiệu lực.
5. Retention trigger được lùi/chỉnh: re-evaluate theo current approved policy, có audit.
6. Backup cũ được restore: giữ current hold/restriction decisions trước serving.
7. Mixed dataset: remove eligible fields/rows mà không phá transaction/ledger consistency.

### Không gắn số ngày tùy ý

Bài học không đặt một **hạn 7/30/90 ngày** bắt buộc cho mọi loại dữ liệu. Việc xác định thời hạn, ngoại lệ, nghĩa vụ thông báo và hold phụ thuộc **hệ thống, jurisdiction, hợp đồng và owner policy**. Test phải đọc **policyRef và trigger cụ thể**, không hardcode ngưỡng như một tuyên bố pháp lý.

## 14. SQL: field deletion, referential integrity và soft-delete behavior

SQL có thể hỗ trợ xóa có điều kiện, nhưng cần **row ownership và approved scope**, không trực tiếp lấy customerRef chưa kiểm từ client. Dưới đây là ví dụ **tối thiểu hóa field** trong PostgreSQL, không phải production migration có thể chạy ngay:

~~~sql
-- :trusted_tenant_ref / :approved_customer_ref được resolve ở server.
-- Preconditions: current decision approved; no incompatible hold for this field.
UPDATE customer_profile
SET
    contact_email = NULL,
    contact_phone = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_ref = :trusted_tenant_ref
  AND customer_ref = :approved_customer_ref
  AND contact_retention_state = 'ELIGIBLE_FOR_DELETION';
~~~

### Test assertion phải đi xa hơn affected rows

Nếu affected rows = 1, vẫn cần kiểm **change log, audit trail, search, replicas và downstream exports**. Nếu affected rows = 0 có thể do **record không tồn tại, hold, concurrency hoặc policy drift**; không tự coi error chung và cũng không tự kết luận toàn hệ thống sạch.

### Referential actions

| Quan hệ | Rủi ro | Test |
| --- | --- | --- |
| **ON DELETE CASCADE** | Xóa cả dữ liệu có retention/hold khác | Chỉ cascade đúng owned/eligible children. |
| **ON DELETE SET NULL** | Mất foreign key nhưng raw content còn trong child row | Scan nested/free-text fields và copies. |
| **Soft delete** | Default ORM filter ẩn record nhưng admin/export vẫn đọc | Raw access/query checks đúng policy. |
| **Audit history** | Before image giữ contact cũ | History classification/retention/access/hold. |
| **Trigger/outbox** | Trigger phát event với raw old values | Message schema/consumer/copy controls. |
| **Partition drop** | Mixed subjects/holds bị xóa cùng partition | Partition eligibility và hold-safe plan. |

### Temporal data và event sourcing

Trong hệ thống event sourced, không thể đơn giản DELETE một row rồi coi lịch sử mất. Test phải xem **projection rebuild, compacted state, immutable event constraints, cryptographic erasure nếu phù hợp và serving suppression**. Không hứa xóa lịch sử bất biến bằng một lệnh SQL khi kiến trúc chưa hỗ trợ.

## 15. Giao dịch, concurrency và isolation khi đang xóa

Trong lúc workflow cleanup chạy, một **PUT customer profile**, một scheduled sync hoặc consumer retry có thể ghi lại email cũ. Test nên mô phỏng **interleavings**, không chỉ sequential happy path.

~~~mermaid
sequenceDiagram
  participant U as Authorized Request
  participant D as Deletion Service
  participant L as Decision Ledger
  participant P as Primary DB
  participant C as Consumer
  U->>D: Request scoped deletion
  D->>L: Persist approved decision + version
  D->>P: Apply serving restriction and field purge
  P-->>D: Primary outcome
  D->>C: Emit idempotent deletion instruction
  C->>L: Read current version before applying replay
  alt old update event
    C-->>C: Reject reactivation
  else current deletion
    C-->>D: Verified scoped execution receipt
  end
  D->>L: Record per-copy evidence
~~~

### Những race cần test

- **Delete vs update:** PUT không làm contact cũ sống lại; có thể reject stale version.
- **Delete vs recreate:** New generation/record identity được phân biệt; không xóa nhầm record mới do old event.
- **Delete vs hold:** Hold mới hoặc release giữa workflow cần re-evaluate theo approved semantics, không đẩy quyết định cũ mù quáng.
- **Delete vs export:** Export đang chạy không được hoàn tất với dữ liệu đã bị restrict nếu policy đòi chặn ngay.
- **Delete vs API cache refresh:** Cache invalidation và fill không cho stale values trở lại.
- **Delete vs CDC replay:** Old create/update event không đảo ngược current restriction.

### TOCTOU và durable serving gate

Nếu kiểm authorized deletion trong DB rồi cập nhật nhiều nơi không đồng bộ, có khoảng thời gian dữ liệu vẫn còn được phát ra. Có thể cần **trusted decision ledger hoặc suppression check** ở egress/read path để chặn action nhạy cảm trong lúc các bản sao tiếp tục được dọn. Test hiệu lực thực ở **nhiều thời điểm**, không chỉ cuối batch.

## 16. Deletion task orchestration và idempotency

Một workflow thực tế gồm **tasks theo store**, có retry và phụ thuộc lẫn nhau. Chỉ một overall job flag làm mất thông tin copy nào đã xử lý.

### Task contract

~~~json
{
  "taskRef": "deletion-task-test-search-6",
  "decisionRef": "deletion-decision-test-042",
  "decisionVersion": 3,
  "assetRef": "support-search-index",
  "copyRef": "index-copy-test-19",
  "tenantRef": "tenant-test-a",
  "subjectRef": "subject-test-a",
  "action": "SUPPRESS_AND_PURGE_ELIGIBLE_CONTENT",
  "recordClassRefs": ["CUSTOMER_CONTACT", "SUPPORT_TEMP_ATTACHMENT"],
  "policyRef": "RECORD_LIFECYCLE@6",
  "deadlinePolicyRef": "APPROVED_ASYNC_PROCESSING_OBJECTIVE",
  "idempotencyRef": "opaque-idempotency-202",
  "state": "QUEUED"
}
~~~

### Một số nguyên tắc

**Idempotency key** nên gắn với **decision/version + copy/operation**, không dùng customer email hoặc secret. Consumer phải phân biệt **duplicate** với **newer decision**. Một task queue accepted không tự chuyển thành **verified deletion**, và retry không được **copy raw sensitive payload vào DLQ** để debug.

### Error and partial failure

Khi một vendor API timeout, có thể không biết request đã được thực thi. Dùng **idempotent retry hoặc query status** trong phạm vi vendor hỗ trợ; ghi **INDETERMINATE/PENDING_VERIFICATION** thay vì tự động đánh dấu FAILED_FINAL rồi gửi lại raw record.

## 17. Cache, CDN và browser/mobile offline copies

Nếu UI không còn hiển thị email vì API đã bỏ field, **browser local storage, service worker cache, CDN, mobile offline storage hoặc các thiết bị đã tải** vẫn có thể giữ dữ liệu. Test phải phân biệt **bản sao do hệ thống kiểm soát** với **bản đã được người nhận tải về**, nơi không thể đảm bảo xóa vật lý.

| Copy | Assertion |
| --- | --- |
| **Application cache** | Key invalidation, no stale fill, current entitlement. |
| **CDN** | Không cache personalized raw data dùng chung hoặc có purge/ttl đúng scope. |
| **Browser local storage** | App cleanup cho keys trong quyền điều khiển; không mặc định xóa browser history toàn bộ. |
| **Mobile offline DB** | Xóa/restrict sau sync/revocation, app không phục vụ lại dữ liệu stale. |
| **Download/export file** | Hạn export, tracking recipient, không hứa xóa file đã do người dùng tự giữ. |
| **Support agent workstation** | Managed device/attachment policy, vendor endpoint controls khi áp dụng. |

### Negative test

User A tải thông tin khi còn quyền rồi bị revoke; user B dùng cùng cache key không được nhận dữ liệu. Khi app online lại sau thời gian dài, old mobile sync batch không được **re-upload giá trị đã xóa**. Với thiết bị offline lâu, báo rõ **convergence/bounds theo product policy** và hạn chế khả năng xác minh, không tuyên bố tức thì xóa mọi thiết bị.

## 18. Search, OCR, document previews và vector indexes

Một source document được xóa nhưng còn **thumbnail, OCR text, search term cache, vector chunk, embedding, AI summary** thì dữ liệu vẫn có thể bị tìm thấy hoặc suy ra.

~~~text
identityDocument (raw file)
  -> extractedText
  -> thumbnail / PDF preview
  -> search index document
  -> vector embedding / retrieval chunk
  -> AI summary / answer cache
  -> logs, traces and backup
~~~

### Test cho từng representation

1. **Direct lookup:** file ID/object URL không còn đọc được ngoài valid hold.
2. **Search:** query theo synthetic marker không trả document/metadata ngoài scope.
3. **OCR/text:** extracted content và text layers được xử lý theo decision.
4. **Preview:** thumbnail/PDF preview và object versions không còn phục vụ raw data.
5. **Vector retrieval:** chunk không được retrieve bằng mọi route/alternate index.
6. **AI output:** cached summary không còn lặp nội dung bị restrict.
7. **Reindex/rebuild:** old raw source từ snapshot không được tái nhập trước reconciliation.
8. **Evidence:** index version, purge result, access probe, scan coverage và limitations.

### Embedding deletion không đơn giản là xóa một file

Vector store có thể có **segments, snapshots, caches, replicas** với deletion semantics riêng. Một embedding có thể có linkability/semantic leakage; không tuyên bố nó vô hại chỉ vì không chứa plaintext. Test phải bám **provider capability + access/retrieval behavior + lifecycle evidence**.

## 19. Kafka, CDC, outbox và DLQ: chống hồi sinh sau replay

Các luồng bất đồng bộ thường lưu **historical updates và before-images**. Một event DELETE tới consumer rồi một event UPDATE cũ đến muộn có thể tạo lại record.

### Điều kiện test

| Scenario | Expected |
| --- | --- |
| **DELETE tombstone** | Consumer loại/restrict correct record và giữ decision version. |
| **Old UPDATE after DELETE** | Không ghi lại raw value đã bị hạn; stale event bị reject/quarantine. |
| **Duplicate DELETE** | Idempotent, không phá mới record generation. |
| **CDC snapshot after deletion** | Snapshot không phục vụ giá trị từ stale source/restore. |
| **Before-image retention** | Old raw values trong topic/DLQ có retention/recipient controls. |
| **Schema v1/v2** | Legacy payload không bypass current restriction. |
| **Broker consumer lag** | Egress gate vẫn không serve protected data ngoài policy. |
| **Topic compaction** | Không suy old versions đã bị physically wiped toàn broker/backup. |
| **Failed serialization** | Error logs không ghi full event body/secret. |

### Message envelope có quyết định, không chứa PII không cần

~~~json
{
  "eventId": "event-deletion-test-18",
  "eventType": "DATA_DISPOSITION_REQUESTED",
  "schemaVersion": 2,
  "subjectRef": "subject-test-a",
  "tenantRef": "tenant-test-a",
  "decisionRef": "deletion-decision-test-042",
  "decisionVersion": 3,
  "recordClassRefs": ["CUSTOMER_CONTACT"],
  "action": "SUPPRESS_AND_DELETE_IF_ELIGIBLE",
  "occurredAt": "2026-11-30T08:35:00Z"
}
~~~

**Không gửi email, address hoặc identity document chỉ để yêu cầu xóa** nếu stable opaque identifiers đã đủ. Các identifiers này vẫn có thể linkable, nên topic ACL/retention và log minimization tiếp tục cần bảo vệ.

### Kafka exactly-once không thay deletion correctness

Ngay cả khi broker hỗ trợ các semantics xử lý giao dịch, **downstream database, vendor API, restore, search và action retries** có thể không tham gia cùng transaction. Test cần **idempotency + reconciliation + effective current decision**, không coi một guarantee của broker là kết quả xóa toàn hệ thống.

## 20. Analytics, warehouse, aggregates và exports

Một bản ghi liên hệ bị xóa ở primary nhưng có thể còn trong **raw warehouse tables, materialized views, history partitions, BI extracts, CSV downloads và dashboards**.

### Hai câu hỏi khác nhau

1. **Output có thực sự chứa dữ liệu subject/linkable hay không?** Một aggregate đã được privacy review có thể không còn cho phép liên kết với cá nhân theo threat model; nhưng nhóm rất nhỏ hoặc repeated queries có thể suy ra một record.
2. **Có yêu cầu xóa hoặc giữ riêng cho derived record class không?** Không áp cùng một policy lên mọi metrics/history nếu mục đích và nghĩa vụ khác nhau.

### Test cases

- Remove raw contact from warehouse fact/dimension tables hoặc restrict theo decision.
- Invalidate/materialize lại các views chứa PII hoặc linkable references.
- Kiểm **small-group/differencing risk** cho aggregate trước khi khẳng định có thể giữ/chia sẻ rộng.
- Revoke/expire **signed URLs và download endpoints** do hệ thống quản lý.
- Rà **exports đã cấp cho authorized vendors/users** và ghi evidence/capability limitations; không hứa điều khiển được file đã tải về bên ngoài.
- Chạy **backfill/replay** sau deletion để chứng minh old raw rows không được repopulate.

### Provenance rất quan trọng

Nếu materialized aggregate được xây từ nguồn có deletion decision, không mặc định output phải bị xóa hoặc được giữ: cần **source-to-derived lineage, classification/purpose analysis và decision**. “Aggregate” là tên phép toán, không phải bằng chứng anonymous.

## 21. Logs, metrics, traces, security events và forensic evidence

Logging là một bản sao có lifecycle và quyền riêng. Khi xóa data source, không mặc định xóa toàn bộ security audit trail; cũng không giữ raw PII vô hạn chỉ vì gọi nó là **audit evidence**.

| Sink | Dữ liệu có thể còn | Test yêu cầu |
| --- | --- | --- |
| **HTTP/access logs** | Email trong URL/query, body, headers, token | Raw-value scan, log schema minimization. |
| **ORM SQL/bind logs** | Contact, address, identityRef trong SQL params | Disable/redact và kiểm output thực. |
| **APM/tracing** | Span attributes, tags, exception fields | Controlled synthetic canary và vendor scope. |
| **Application errors** | Expected/actual payloads, stack locals | Safe errorCode/ref, không echo sensitive data. |
| **Security audit store** | Actor/subjectRef, action, decision, source version | Need-to-know access, retention/record class, không full raw row. |
| **Metrics/alerts** | CustomerRef/email trong metric labels | Aggregate/ref-only schema, cardinality và access review. |
| **Crash/core dumps** | Memory chứa decrypted sensitive values | Dump creation/retention/access theo policy. |
| **CI/JUnit artifacts** | Screenshot, HTML reports, failed assertion output | Scan trước publish và lifecycle cleanup. |

### Kiểm thử tránh phát thêm PII

Sử dụng **synthetic canary** như contact-canary-opaque-71@example.invalid trong test job được phép, sau đó xác minh marker **không xuất hiện** ở những sink đã xác định là không được giữ raw contact. Không dùng email khách hàng thật để kiểm redaction. Nếu hệ thống cần giữ forensic evidence theo valid hold, test phải xác nhận **evidence store tách quyền và purpose/retention cụ thể**.

### Chứng minh deletion không cần in dữ liệu cũ

Test output có thể chứa **decisionRef, copyRef, fieldRef, status, affected count, verification timestamp, reasonCode**, không phải bản sao email/identity number để người kiểm tra “so cho chắc”.

## 22. Backups, WAL/PITR, snapshots và tính đúng của restore

Backup thường được thiết kế để khôi phục **trạng thái lịch sử**. Vì vậy bản đã xóa ở source hôm nay có thể tồn tại trong **full backup, incremental chain, WAL/PITR, replicated snapshots hoặc object versions**.

### Tách ba mục tiêu

1. **Operational deletion:** nguồn/live copies đã áp quyết định trong scope.
2. **Backup lifecycle:** bản lịch sử được bảo vệ và hết hạn/disposed theo chính sách backup/holds có hiệu lực.
3. **Restore suppression:** nếu restore từ thời điểm trước deletion, dữ liệu không được **phục vụ lại ngoài quyền/mục đích** trước khi current decisions được áp.

### Restore test bằng dữ liệu synthetic

~~~text
T0: Create synthetic subject A, contactValue=CANARY_A
T1: Capture test backup/restore point
T2: Approve deletion decision D(version=3) for A's eligible contact
T3: Apply primary deletion and suppression
T4: Restore T1 backup into isolated non-public environment
T5: Reconcile current decision ledger D, holds and label/policy updates
T6: Run synthetic read/search/export/integration probes
Expected:
    CANARY_A not served outside any valid hold/scope
    old sync/replay cannot republish CANARY_A
    restore copy has owner, label, region and expiry
    evidence says exactly which restore paths were tested
~~~

### Vì sao không thể chỉ kiểm retention config?

Backup policy ghi “expiry sau một khoảng thời gian” không chứng minh mọi **replica, restore snapshot, tape/archive, vendor copy hoặc local export** đã hết hạn. Test có thể xác minh **declared cycle và restoration behavior**, nhưng không nên tuyên bố physical destruction cho assets provider không cho quan sát.

### Những lỗi hay gặp

- Restore chạy **trước** khi load current deletion/correction ledger.
- Database restored ở QA kết nối lại **production notification/webhook**.
- Old backup chứa **outdated IAM/labels/hold flags**.
- Key access quá rộng cho những người chỉ cần thử recovery.
- PITR/WAL có historical raw PII nhưng bị quên trong copy inventory.
- Snapshot có **cross-tenant data**, được clone sang shared test mà không có approval.

## 23. Crypto-erasure: kiểm key scope và alternate plaintext paths

**Cryptographic erasure** có thể làm ciphertext không thể giải mã nếu **mọi key/decryption path cần thiết** bị hủy phù hợp với thiết kế. Nhưng việc revoke hoặc delete một key không tự xác minh những **bản plaintext đã export, caches, memory dumps, backups với key khác hoặc alternate data encryption keys** đã không còn.

### Các điều kiện kiểm thử

| Điều kiện | Kiểm thử |
| --- | --- |
| **Key-to-data mapping** | Key chuyên biệt cho exact dataset/subject? Có shared-key blast radius? |
| **Encryption coverage** | Những stores/versions/replicas nào dùng đúng key hierarchy? |
| **Key residency** | KMS, escrow, backups, rotated old versions hoặc exported key material? |
| **Decrypt grants** | Còn principal/service nào có quyền dùng key sau decision? |
| **Alternate plaintext** | Có log/index/export/raw memory copy chưa encrypted dưới key đó? |
| **Restore** | Backup có thể decrypt qua old wrapped keys hay recovery keys? |
| **Collateral impact** | Hủy key có phá dữ liệu khác vẫn cần giữ không? |
| **Evidence** | KMS state, scoped decryption tests, provider attestations và limitations. |

### Không dùng hủy key chung để xóa một người

Một key cho cả tenant hoặc nhiều record classes có thể liên quan hóa đơn/holds. **Crypto-shredding theo subject** chỉ khả thi khi key isolation và copy design hỗ trợ từ đầu. Test phải phát hiện **khóa dùng chung** và không tuyên bố deletion-by-key khi chỉ một trong nhiều plaintext paths bị vô hiệu.

## 24. Third-party SaaS, subcontractors và deletion evidence

Khi data tới vendor, deletion được truyền qua **API/contract/portal** với semantics khác nhau. Có vendor thực hiện logical delete tại primary, còn backups hoặc subprocessor copies theo chu kỳ riêng.

### Bằng chứng theo tầng

| Mức | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| **REQUEST_ACCEPTED** | Vendor API trả requestRef | Chưa chứng minh data đã xử lý. |
| **PRIMARY_ACTION_REPORTED** | Vendor status “ticket deleted” | Một action tại vendor, chưa đủ cho search/backup/exports. |
| **VERIFIED_VIA_ALLOWED_API** | Synthetic GET/search không trả record | Chứng minh đường được kiểm, không phải nội bộ tất cả stores. |
| **PROVIDER_ATTESTED** | Vendor letter/case report xác nhận scope | Attestation, có giới hạn/coverage. |
| **INDEPENDENTLY_ASSESSED** | Report độc lập đúng service/period | Hỗ trợ controls trong scope, không mặc định mỗi object đã purge. |
| **UNKNOWN_OR_UNSUPPORTED** | Không có delete API cho AI summary | Ghi risk/contract gap và restrict use. |

### Không đồng nhất revoke với delete

Revoke OAuth/service token chỉ ngăn **lấy dữ liệu mới từ source**, không xóa data mà vendor đã ingest. Offboarding cần **stop sync, return/export theo quyền, data disposition, subprocessor follow-up và per-copy evidence**.

### Vendor AI

Prompts, attachments, vector indexes, summaries, evaluation reports và model-provider logs có thể là copies. Kiểm contract **data use/training, processing regions, retention/deletion, access và onward transfers** theo feature thực, không suy từ vendor brand hoặc một chứng chỉ chung.

## 25. Data correction và deletion theo source-of-truth

Một bản ghi bị **correction** không nhất thiết bị xóa toàn bộ; đôi khi cần **thay giá trị cũ ở mọi destination được phép** và xóa/suppress giá trị cũ theo record class.

### Test workflow

~~~text
sourceValue(V0) -> correctedValue(V1)
     \-> change decision ledger with source record/version
         \-> target primary update
         \-> invalidate caches / rebuild indexes
         \-> vendor correction or restriction instruction
         \-> ETL / CDC version-aware update
         \-> restore reconciliation for V0 historical state
~~~

### Các invariant

- **V0 không bị republish** bởi queued update hoặc old snapshot.
- **V1 được bảo vệ theo current classification và consent/purpose**, không tự chia rộng hơn vì là data mới.
- **History giữ V0 nếu valid policy yêu cầu**, nhưng không phục vụ trong user-facing APIs ngoài quyền.
- **Derived references** như geocodes, search terms, AI summaries chứa V0 được đánh giá.
- **Cross-tenant keys** không dẫn tới chỉnh dữ liệu của subject khác.

### Tại sao subject mapping cần review?

Một người có thể xuất hiện dưới **customerRef, email hash, deviceRef, paymentRef, partner user ID**. Nếu mapping thiếu, deletion chỉ xử lý một phần. Nhưng cũng không nên tập hợp thêm toàn bộ identifiers của người đó khi test chỉ cần synthetic mapping. Bảo vệ mapping như dữ liệu có thể liên kết, và chỉ resolve trong purpose được duyệt.

## 26. Test fixtures và môi trường development/CI

**Test deletion không nên tạo thêm rò rỉ dữ liệu thật.** Bộ fixture tốt mô phỏng **subject identity, tenant, record class, hold state, version, copy lineage và replay** bằng dữ liệu synthetic có khả năng lặp lại.

~~~yaml
deletionFixture:
  fixtureRef: DELETION_E2E_SYNTHETIC
  version: "2.0"
  sourceMode: VERIFIED_SYNTHETIC
  tenantRefs: [tenant-test-a, tenant-test-b]
  subjects:
    - subjectRef: subject-test-a
      contactMarker: "contact-test-a@example.invalid"
      recordClasses: [CUSTOMER_CONTACT, ORDER_STATUS, INVOICE_RECORD]
      holdScopes: [INVOICE_RECORD]
    - subjectRef: subject-test-b
      contactMarker: "contact-test-b@example.invalid"
      recordClasses: [CUSTOMER_CONTACT]
      holdScopes: []
  testCopies: [PRIMARY_TEST_DB, SEARCH_TEST_INDEX, BROKER_TEST_TOPIC, TEST_BACKUP]
  outboundNotificationAllowed: false
  environmentsAllowed: [ISOLATED_INTEGRATION_CI, APPROVED_QA]
  expectedPolicyRef: RECORD_LIFECYCLE_TEST@4
~~~

### Ngăn side effects

Chặn test jobs gửi **SMS, email, payments, webhook hoặc AI prompt** tới địa chỉ/người nhận thật. Dùng **reserved test domains, mocks, sandbox keys không có quyền production và network egress allowlist/deny**. Hệ thống fake data vẫn có thể tạo tác động thật nếu cấu hình sai endpoint.

### Cleanup không phải fixture deletion compliance

Xóa **test DB volume, Docker container, report và CI cache** sau run là vệ sinh dữ liệu kiểm thử. Nó không chứng minh xóa records production hoặc vendor copies. Bài test cần tách **cleanup test environment** với **subject deletion workflow**.

## 27. Unit test deletion decision trước khi động tới dữ liệu

Unit tests kiểm **decision logic**: subject scope, record class, purpose eligibility, holds, version và allowed action. Chúng không chứng minh actual DB/backup đã xóa.

| Test | Expected |
| --- | --- |
| Contact expired, no hold | Eligible field deletion/suppression. |
| Invoice with valid hold | RETAIN_RESTRICTED, không hard-delete. |
| Other subject/tenant | DENY trước action. |
| Unknown record class | REVIEW_REQUIRED, không xóa mù quáng. |
| Stale decision version | Không ghi đè newer restriction. |
| Empty/corrupt subject mapping | Không chọn row khác bằng fallback nguy hiểm. |
| Null/unknown retention trigger | Không hard-delete mặc định. |
| Hold released | Re-evaluate current policy, không tự purge tất cả. |
| Purpose still active | Không coi một request type là quyền xóa mọi data. |

### Test oracle độc lập

Định nghĩa expected decisions từ **policy test cases được owner review**; đừng tự tính expected bằng chính method đang test rồi so với response của nó. Với scenario nhạy cảm, dùng **explicit test matrix và contract version**.

## 28. Integration test: DB, broker, index và API

Integration test cần chạy **transaction thật hoặc container test** để bắt lỗi mà mock bỏ qua, nhưng vẫn dùng synthetic dataset và test-only credentials.

### Mẫu flow

~~~text
start isolated Postgres and broker/search test services
seed tenant A/B synthetic subjects + purpose/hold rules
verify before-delete data is readable only to authorized actor
create deletion decision for subject A's eligible contact
assert serving gate + primary field/row semantics
wait for async tasks by condition/polling with bounded test timeout
assert index/cache/consumer results and per-copy receipts
inject delayed UPDATE and duplicate DELETE
assert old contact value never becomes readable again
assert B unchanged and held A invoice preserved under restricted scope
inspect safe logs/artifacts
teardown test containers/volumes
~~~

### Tránh test flaky

Không dùng Thread.sleep cố định và khẳng định cleanup luôn xong sau N giây nếu kiến trúc bất đồng bộ; dùng **eventual assertions có timeout theo test environment**, phân biệt **liveness** và **safety**. Safety “không serve protected data sau gate” có thể kiểm ngay, trong khi purge tasks cần thời gian hội tụ có giới hạn phù hợp.

### Positive và negative cùng lúc

Sau deletion, actor tenant A không được đọc contact cũ; actor tenant B vẫn đọc dữ liệu **của B** khi có quyền; retained invoice của A chỉ truy cập theo **hold/restricted purpose**. Nếu test chỉ thấy contact A không còn mà cũng vô tình xóa B hoặc invoice, đó là **over-deletion bug**.

## 29. API/UI test và quyền của người đọc trạng thái

Deletion request status là **metadata có thể nhạy cảm**. Không cho client đoán requestRef rồi xem thông tin người khác, và không trả raw values từng được xóa để minh họa tiến độ.

~~~json
{
  "requestRef": "deletion-request-test-042",
  "state": "PARTIALLY_VERIFIED",
  "scopeRef": "EXPIRED_CONTACT_DATA",
  "milestones": [
    {"storeRef": "primary", "state": "VERIFIED"},
    {"storeRef": "search", "state": "VERIFIED"},
    {"storeRef": "vendor", "state": "ATTESTATION_PENDING"},
    {"storeRef": "backup", "state": "RESTORE_SUPPRESSION_VERIFIED"}
  ],
  "outstandingReasonRefs": ["VENDOR_COPY_EVIDENCE_PENDING"]
}
~~~

### Assertion bảo mật

Status API chỉ cho **authorized requester/delegated operator**, có field allowlist và không tiết lộ **identityDocument, full subject contact, hidden holds hay security details** không cần cho user. Admin dashboard có thể cần nhiều hơn nhưng phải có **role/purpose/audit** tương ứng.

### Accessibility và wording

UI không nên ghi “Đã xóa toàn bộ” khi trạng thái mới là **request accepted hoặc primary applied**. Có thể thông báo tiến độ/những dữ liệu được giữ theo chính sách mà không cung cấp thông tin nhạy cảm ngoài quyền.

## 30. Kiểm thử tính đầy đủ của copy graph

Test deletion không chỉ kiểm những stores đã được biết; cần phát hiện **copy mới do code/SDK/vendor config** phát sinh. Đây là **coverage problem**, không chỉ một danh sách TODO.

### Nguồn để discover

1. **Data inventory và lineage catalog** của field/record/asset/version.
2. **API/event schemas và actual egress captures** bằng synthetic fixtures.
3. **Database schema/triggers/views/CDC connector configs**.
4. **Cloud object bucket inventories, versioning, retention policies**.
5. **Search/vector index registries, AI tool logs và provider settings**.
6. **Third-party/vendor subprocessor registers, OAuth permissions, export lists**.
7. **CI/report/QA cleanup inventories và SDK telemetry configs**.
8. **Backup and restore catalog, key mappings, replication regions**.

### Kiểm tra drift

Nếu release mới bổ sung **AI summary cache** nhưng copy graph chưa cập nhật, deletion test không được báo coverage 100%. Đánh dấu **UNMAPPED_COPY**, chặn external action nhạy cảm theo policy và gán owner review, thay vì âm thầm bỏ qua cache vì “chưa được liệt kê”.

### Không suy absence từ một câu query

Một SQL query không tìm thấy record ở primary không chứng minh **old parquet export, vendor log, browser file hoặc backup** không có nó. Bằng chứng phải **gắn với cửa sổ thời gian và phương pháp quan sát** của từng loại store.

## 31. Policy-as-data YAML: yêu cầu kiểm thử xóa theo data flow

YAML sau là **mô hình policy minh họa**, không phải file cấu hình tự chạy của PostgreSQL, Spring Boot hoặc cloud provider. Cần được hiện thực bởi **trusted registry, authorization layer, workflow engine, connectors, tests và evidence store**.

~~~yaml
deletionVerificationPolicy:
  policyId: TEST_DATA_DELETION
  version: "4.0"
  approvalState: APPROVED
  dataOwnerRole: dataset_owner
  privacyReviewerRole: privacy_governance
  recordManagerRole: records_governance
  platformSecurityOwnerRole: security_engineering
  testOwnerRole: quality_engineering
  trustedSourceOfRecordRegistryRef: DATA_INVENTORY
  trustedRecordClassRegistryRef: RECORD_CLASSES
  trustedRetentionRegistryRef: RETENTION_POLICY_DECISIONS
  trustedHoldRegistryRef: AUTHORIZED_HOLDS
  trustedCopyRegistryRef: DATA_COPY_LINEAGE
  trustedIdentityRegistryRef: SUBJECT_IDENTITY_AND_TENANT_BINDINGS

  requestDecision:
    requireAuthenticatedAuthorizedRequester: true
    resolveSubjectTenantFromTrustedContext: true
    verifyDelegatedRepresentationWhenApplicable: true
    requireApprovedPurposeAndRecordClassScope: true
    prohibitClientProvidedDeletionAuthority: true
    recordDecisionVersionAndPolicyRefs: true
    evaluateCurrentValidHoldBeforeDestructiveAction: true
    unknownRecordClassAction: RESTRICT_AND_REVIEW
    unknownSubjectMappingAction: RESTRICT_AND_REVIEW

  servingSafety:
    requireEffectiveRestrictionWhenDecisionApplies: true
    forbidStaleDataFromCacheSearchExportAndAi: true
    recheckCurrentDecisionOnSensitiveEgress: true
    requireVersionAwareReplayAndRestoreSuppression: true
    forbidOldUpdateReactivatingDeletedValue: true
    prohibitReportCompletionFromApiAcceptedAlone: true

  execution:
    requirePerCopyTasksAndIdempotencyKeys: true
    requireTaskOwnerAndOperationScope: true
    requireBoundedRetriesAndReconciliation: true
    requireCopySpecificCompletionEvidence: true
    preserveInScopeValidHoldRecords: true
    requireNegativeOverDeletionTests: true
    prohibitRawPiiInTaskLogsAndDlq: true
    noUnknownCopyAutomaticPass: true

  stores:
    database:
      testFieldRowAndCascadeSemantics: true
      testRelatedRowsAndSoftDeleteBypass: true
      testConcurrencyAndRowOwnership: true
    cache:
      testInvalidationStaleFillAndCrossTenantKeys: true
    searchAndAi:
      testTextOcrPreviewEmbeddingsChunksSummariesAndAcl: true
    eventStream:
      testBeforeAfterTombstoneRetriesAndReplay: true
      testOutOfOrderAndDuplicateEvents: true
    analyticsAndExports:
      testMaterializedViewsAndRawDerivedCopies: true
      reviewAggregateLinkabilityBeforeRetention: true
    logsAndQa:
      testTelemetrySinksAndCiArtifactsWithSyntheticCanaries: true
      prohibitUnreviewedProductionFixtures: true
    backups:
      requireRestoreReconciliationBeforeServing: true
      requireFullIncrementalAndKeyScopeReview: true
      recordProviderEvidenceLimitations: true
    vendors:
      requireRecipientSubprocessorAndFeatureScope: true
      distinguishAcceptedCompletedAndAttested: true
      requireReturnAndDispositionWorkflowAtExit: true

  assurance:
    requireIndependentExpectedStateOracle: true
    requireMetadataAndEffectiveAccessAssertions: true
    requireSourceToSinkCopyCoverage: true
    requirePositiveAndNegativeTests: true
    requireEvidenceScopeAndTime: true
    distinguishDirectVerificationFromVendorAttestation: true
    prohibitAllCopiesDeletedClaimWithoutProof: true

  decisions:
    successState: VERIFIED_IN_SCOPE
    partialState: PARTIALLY_VERIFIED
    holdState: HOLD_APPLIED
    unknownState: UNKNOWN_OR_UNVERIFIED
    failureState: FAILED_REQUIRES_REMEDIATION
    requireOutstandingCopiesAndLimitsInReport: true

  reassessmentTriggers:
    - new_data_source_or_copy
    - new_vendor_or_subprocessor
    - new_ai_or_search_index
    - new_record_class_or_hold
    - retention_policy_or_deletion_rule_change
    - schema_or_serializer_change
    - backup_or_restore_architecture_change
    - new_event_replay_or_queue_version
    - authorization_or_tenant_scope_change
    - cleanup_failure_or_data_resurrection
~~~

### Vì sao policy cần nhiều chiều?

Một nhãn CONFIDENTIAL không định nghĩa **DELETE WHEN**. Cần **approved lifecycle trigger, eligible record classes, valid holds và recipient-specific operations**, sau đó kiểm thực thi. Các quy tắc cũng phải ngăn **xóa vượt scope**, không chỉ tập trung vào việc xóa thiếu.

### Thay đổi policy không sửa quá khứ tự động

Nếu retention/hold hoặc vendor feature thay, các **queued tasks, backup restore plans và existing approvals** có thể trở nên stale. Test phải xác minh **current policy reconciliation và version binding**, không áp file YAML mới lên mọi copy bằng cách suy đoán.

## 32. Deletion evidence manifest JSON: đúng scope và đúng giới hạn

Một báo cáo kiểm thử có thể lưu metadata theo **decision, từng copy, operation và loại bằng chứng**, tránh nhân bản dữ liệu đã được yêu cầu xóa.

~~~json
{
  "verificationRef": "deletion-verification-test-008",
  "testRunRef": "ci-run-opaque-251",
  "policyRef": "TEST_DATA_DELETION@4.0",
  "decision": {
    "decisionRef": "deletion-decision-test-042",
    "decisionVersion": 3,
    "tenantRef": "tenant-test-a",
    "subjectRef": "subject-test-a",
    "requestedScopeRef": "EXPIRED_CONTACT_DATA",
    "recordClassRefs": ["CUSTOMER_CONTACT"],
    "holdDecisionRef": "hold-scope-review-opaque-1"
  },
  "coverage": {
    "sourceInventoryVersion": "DATA_INVENTORY@9",
    "copyLineageRef": "copy-graph-test-opaque-27",
    "observedEdges": 12,
    "unobservedCopyRefs": ["vendor-cold-backup-opaque"],
    "testFixtureRef": "DELETION_E2E_SYNTHETIC@2"
  },
  "perCopyResults": [
    {
      "copyRef": "primary-profile-test-copy",
      "operation": "FIELD_PURGE",
      "state": "VERIFIED",
      "evidenceType": "SQL_AND_AUTHORIZED_API_PROBE",
      "evidenceRef": "db-test-result-opaque-1"
    },
    {
      "copyRef": "search-index-test-copy",
      "operation": "SUPPRESS_AND_PURGE",
      "state": "VERIFIED",
      "evidenceType": "SYNTHETIC_SEARCH_PROBE",
      "evidenceRef": "search-test-result-opaque-2"
    },
    {
      "copyRef": "test-backup",
      "operation": "RESTORE_RECONCILIATION",
      "state": "RESTORE_SUPPRESSION_VERIFIED",
      "evidenceType": "ISOLATED_RESTORE_TEST",
      "evidenceRef": "backup-test-result-opaque-3"
    },
    {
      "copyRef": "vendor-cold-backup-opaque",
      "operation": "BACKUP_RETENTION_AND_DISPOSITION",
      "state": "PROVIDER_ATTESTED_WITH_LIMITATIONS",
      "evidenceType": "VENDOR_ATTESTATION",
      "evidenceRef": "vendor-letter-opaque-4",
      "limitations": ["NOT_PHYSICALLY_OBSERVED"]
    }
  ],
  "effectiveServingRestrictionTest": "PASS",
  "negativeCrossTenantTest": "PASS",
  "negativeOverDeletionTest": "PASS",
  "result": {
    "state": "PARTIALLY_VERIFIED",
    "reasonCodes": ["VENDOR_PHYSICAL_COPY_UNVERIFIED"],
    "ownerRef": "data-protection-test-owner",
    "recordedAt": "2026-11-30T09:30:00Z"
  }
}
~~~

### Đừng coi tên state là proof

Một record tự ghi state=VERIFIED không có evidence có thể bị sai. Cần binding **runRef, actor/test identity, source/target versions, observed behavior và scoped evidenceRef**; nếu vendor chỉ trả lời bằng thư, ghi **attested** chứ không giả định có quyền kiểm tra physical storage.

### Giữ metadata an toàn

SubjectRef/copyRef có thể **linkable**. Evidence store phải có classification, IAM, retention và auditing. Không lưu raw email, document number, API keys hoặc toàn deleted record như “bằng chứng”.

## 33. SQL catalog: quyết định, copy graph, task và verification

Ví dụ dùng PostgreSQL để lưu **quản trị metadata**, không phải tables application thật. Trong triển khai thực tế cần thêm **row-level authorization, immutable history, optimistic locking, foreign keys đến registries, job leasing và security boundaries**.

~~~sql
CREATE SCHEMA IF NOT EXISTS deletion_governance;

CREATE TABLE deletion_governance.deletion_decision (
    decision_ref             text PRIMARY KEY,
    decision_version         bigint NOT NULL,
    subject_ref              text NOT NULL,
    tenant_ref               text NOT NULL,
    request_scope_ref        text NOT NULL,
    policy_ref               text NOT NULL,
    hold_decision_ref        text,
    approved_action_ref      text NOT NULL,
    decision_state           text NOT NULL,
    authorized_by_ref        text NOT NULL,
    approved_at              timestamptz NOT NULL
);

CREATE TABLE deletion_governance.deletion_copy (
    copy_ref                 text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES deletion_governance.deletion_decision(decision_ref),
    asset_ref                text NOT NULL,
    destination_ref          text NOT NULL,
    source_lineage_ref       text NOT NULL,
    record_class_ref         text NOT NULL,
    effective_label_ref      text NOT NULL,
    retention_policy_ref     text NOT NULL,
    disposition_state        text NOT NULL,
    current_evidence_ref     text,
    last_verified_at         timestamptz
);

CREATE TABLE deletion_governance.deletion_task (
    task_ref                 text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES deletion_governance.deletion_decision(decision_ref),
    copy_ref                 text NOT NULL
        REFERENCES deletion_governance.deletion_copy(copy_ref),
    idempotency_ref          text NOT NULL,
    operation_ref            text NOT NULL,
    task_state               text NOT NULL,
    attempt_count            integer NOT NULL DEFAULT 0,
    last_reason_code         text,
    last_attempt_at          timestamptz,
    completed_at             timestamptz,
    UNIQUE (decision_ref, copy_ref, idempotency_ref)
);

CREATE TABLE deletion_governance.deletion_verification (
    verification_ref         text PRIMARY KEY,
    task_ref                 text NOT NULL
        REFERENCES deletion_governance.deletion_task(task_ref),
    method_ref               text NOT NULL,
    evidence_ref             text NOT NULL,
    assurance_state          text NOT NULL,
    coverage_ref             text NOT NULL,
    policy_version_ref       text NOT NULL,
    source_version_ref       text NOT NULL,
    observed_at              timestamptz NOT NULL
);

CREATE TABLE deletion_governance.deletion_exception (
    exception_ref            text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES deletion_governance.deletion_decision(decision_ref),
    copy_ref                 text,
    exception_type_ref       text NOT NULL,
    authority_ref            text NOT NULL,
    reason_code              text NOT NULL,
    scope_ref                text NOT NULL,
    review_due_at            timestamptz,
    resolved_at              timestamptz
);
~~~

### Không dùng catalog như data source để xóa trực tiếp

Các rows này chỉ lưu **decision/task/evidence refs**. Hệ thống phải resolve **actual data subject mapping** qua service có thẩm quyền, kiểm allowed record classes và holds trước truy cập databases. Không dùng SQL DELETE dựa trên subjectRef từ request chưa kiểm quyền.

### Một quyết định có thể gồm nhiều record classes

Ví dụ bảng trên một decision_ref cho một request scope; production có thể cần **decision_record_class mapping table** và **copy version/subject scope**. Ví dụ tối giản để hiểu lifecycle, không thay schema governance hoàn chỉnh.

## 34. SQL truy vấn phát hiện pending copies và false completion

~~~sql
-- Những copies chưa có evidence verified trong phạm vi áp dụng.
SELECT
    c.decision_ref, c.copy_ref, c.asset_ref,
    c.destination_ref, c.disposition_state,
    c.last_verified_at
FROM deletion_governance.deletion_copy AS c
WHERE c.disposition_state IN (
    'UNKNOWN', 'PENDING', 'PARTIAL', 'PROVIDER_ATTESTED_ONLY'
)
   OR c.last_verified_at IS NULL;

-- Task đã báo completed nhưng chưa có bằng chứng ghi nhận.
SELECT
    t.task_ref, t.copy_ref, t.task_state,
    t.completed_at
FROM deletion_governance.deletion_task AS t
WHERE t.task_state = 'COMPLETED'
  AND NOT EXISTS (
      SELECT 1
      FROM deletion_governance.deletion_verification AS v
      WHERE v.task_ref = t.task_ref
  );

-- Những task cần retry hoặc có kết quả không xác định.
SELECT
    decision_ref, copy_ref, task_ref,
    operation_ref, task_state, attempt_count, last_reason_code
FROM deletion_governance.deletion_task
WHERE task_state IN ('RETRY_REQUIRED', 'INDETERMINATE', 'FAILED');

-- Exception/hold chưa giải quyết hoặc đến hạn review.
SELECT
    decision_ref, exception_ref, copy_ref,
    exception_type_ref, scope_ref, review_due_at
FROM deletion_governance.deletion_exception
WHERE resolved_at IS NULL;

-- Decision vẫn pending theo trạng thái tổng hợp.
SELECT
    decision_ref, tenant_ref, request_scope_ref,
    decision_state, approved_at
FROM deletion_governance.deletion_decision
WHERE decision_state IN (
    'PARTIALLY_VERIFIED', 'UNKNOWN_OR_UNVERIFIED', 'RETRY_REQUIRED'
);
~~~

### Query chỉ cho tín hiệu có thể hành động

Không có record trong danh sách pending **không chứng minh mọi copy đã xóa**: có thể **copy chưa vào inventory**, evidence stale hoặc task áp sai record. Completion gate phải đối chiếu **known copy graph, required verification methods, current versions và accepted exceptions**, không chỉ COUNT(*)=0.

### Báo cáo không làm lộ thêm dữ liệu

Các query chỉ nên trả **opaque IDs và reason codes**, không lấy contactEmail hoặc raw ticket để cho dashboard. Quyền đọc metadata về những record đang deletion cũng phải hạn chế.

## 35. Pseudocode: authorize, suppress, dispatch, verify, reconcile

~~~text
function processDeletionRequest(request, actor):
    assertAuthenticated(actor)
    subject = trustedSubjectDirectory.resolveAuthorizedTarget(actor, request)
    if subject is null:
        return SAFE_DENIAL_OR_NONDISCLOSING_RESPONSE

    purpose = trustedPurposeRegistry.resolve(request.scopeRef)
    policy = trustedRecordLifecycleRegistry.currentFor(subject, purpose)
    hold = trustedHoldRegistry.currentScopedHolds(subject)
    if purpose is null or policy is null:
        return RESTRICT_AND_REVIEW("MISSING_LIFECYCLE_DECISION")

    decision = trustedDecisionEngine.evaluate(
        subject, policy, hold, actor.action
    )
    if decision.unauthorized:
        return DENY("ACTION_NOT_ALLOWED")

    persistDecisionAndVersionAtomically(decision)
    enforceServingGateForEligibleScope(decision)

    copies = trustedCopyRegistry.resolveRequiredCopies(
        subject, decision.eligibleRecordClasses, decision.version
    )
    if copies.unresolvedOrUnknown:
        recordFinding("COPY_INVENTORY_INCOMPLETE", copies.unknownRefs)
        keepExternalEgressRestrictedForAffectedData(decision)

    for copy in copies.known:
        if decision.validHoldAppliesTo(copy):
            registerScopedHoldAndRestrictedAccess(copy, decision)
        else:
            enqueueIdempotentTask(
                decisionRef = decision.ref,
                decisionVersion = decision.version,
                copyRef = copy.ref,
                action = chooseApprovedDisposition(copy, policy)
            )

    return ACCEPTED_WITH_DECISION_REF(decision.ref)

function reconcileDeletion(decisionRef):
    decision = trustedDecisionRegistry.getCurrent(decisionRef)
    ensureServingGateActiveForAffectedScope(decision)

    for task in trustedTaskRegistry.tasks(decision):
        if task.isStaleAgainstCurrentDecision():
            quarantineOrReplan(task)
            continue
        result = executeOrQueryCurrentTaskStatusIdempotently(task)
        evidence = verifyWithApprovedMethod(
            task.copyRef, result, decision,
            includeNegativeServingAndResurrectionChecks = true
        )
        recordMetadataOnlyEvidence(task.ref, evidence)

    outstanding = evaluateCopyCoverageAndExceptions(decision)
    if outstanding.any:
        return PARTIALLY_VERIFIED_WITH_REASONS(outstanding)
    return VERIFIED_IN_DECLARED_SCOPE(decision.ref)
~~~

### Không nhầm test oracle với implementation

Pseudocode phản ánh **quy trình phải kiểm**. Test oracle cần có **expected decision độc lập**, không lấy decision do cùng code tạo rồi tuyên bố tự đúng. Với hệ thống thật, điều kiện **atomic persist + serving gate** cần thiết kế nhất quán, tránh trường hợp process chết sau persist trước khi gate được áp.

### Thứ tự giữ an toàn

Ưu tiên **durable decision + restriction trước khi tasks kéo dài**; nếu không có transaction chung, sử dụng **outbox/saga/reconciliation** và fail-safe egress rules để hạn cửa sổ rò rỉ.

## 36. Java: mô hình decision theo record class và valid hold

Ví dụ sau dùng **Java 17 records**, tập record class và hold scoped để minh họa **không xóa vượt phạm vi**. Nó không tự thực hiện xác minh danh tính, không biết nghĩa vụ pháp lý và **không xóa database**; caller phải cung cấp **trusted, pre-authorized scope** và current policies.

~~~java
package com.example.dataprotection.deletion;

import java.util.Objects;
import java.util.Set;

enum RecordClass {
    CONTACT, TEMP_ATTACHMENT, INVOICE, INCIDENT_EVIDENCE
}

enum DispositionAction {
    DELETE_ELIGIBLE,
    RETAIN_RESTRICTED,
    REVIEW_REQUIRED
}

record DeletionContext(
    String tenantRef,
    String subjectRef,
    Set<RecordClass> eligibleClasses,
    Set<RecordClass> validHoldClasses,
    long policyVersion
) {
    DeletionContext {
        Objects.requireNonNull(tenantRef);
        Objects.requireNonNull(subjectRef);
        Objects.requireNonNull(eligibleClasses);
        Objects.requireNonNull(validHoldClasses);
        eligibleClasses = Set.copyOf(eligibleClasses);
        validHoldClasses = Set.copyOf(validHoldClasses);
    }
}

record DispositionDecision(
    RecordClass recordClass,
    DispositionAction action,
    long policyVersion
) {}

final class DeletionDecisionPolicy {
    private DeletionDecisionPolicy() {}

    static DispositionDecision decide(
        DeletionContext context,
        RecordClass recordClass
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(recordClass);
        if (context.policyVersion() <= 0) {
            return new DispositionDecision(
                recordClass, DispositionAction.REVIEW_REQUIRED,
                context.policyVersion()
            );
        }
        if (context.validHoldClasses().contains(recordClass)) {
            return new DispositionDecision(
                recordClass, DispositionAction.RETAIN_RESTRICTED,
                context.policyVersion()
            );
        }
        if (context.eligibleClasses().contains(recordClass)) {
            return new DispositionDecision(
                recordClass, DispositionAction.DELETE_ELIGIBLE,
                context.policyVersion()
            );
        }
        return new DispositionDecision(
            recordClass, DispositionAction.REVIEW_REQUIRED,
            context.policyVersion()
        );
    }
}
~~~

### Vì sao thứ tự kiểm quan trọng?

Ví dụ ưu tiên **valid hold** trước **eligible deletion** cho cùng record class. Trong triển khai thật, **hold phải được resolve tới đúng subject/record, thẩm quyền và current validity**, không đơn thuần Set từ client. Một class “không eligible” có thể phải tiếp tục giữ, không xóa chỉ vì nó không có hold.

### Không kết luận production-safe từ snippet

Code này **không** thực hiện authentication, audit, source mapping, transactional gating hoặc copy propagation. Nó chỉ cho phép test một **decision function thuần** với input trusted; không dùng làm deletion endpoint trực tiếp.

## 37. JUnit 5: kiểm eligible, hold và unknown policy

~~~java
package com.example.dataprotection.deletion;

import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DeletionDecisionPolicyTest {
    private static DeletionContext scenario(long policyVersion) {
        return new DeletionContext(
            "tenant-test-a",
            "subject-test-a",
            Set.of(RecordClass.CONTACT, RecordClass.TEMP_ATTACHMENT),
            Set.of(RecordClass.INVOICE),
            policyVersion
        );
    }

    @Test
    void eligibleContactCanBeDeletedInApprovedScope() {
        DispositionDecision decision =
            DeletionDecisionPolicy.decide(scenario(4), RecordClass.CONTACT);
        assertEquals(DispositionAction.DELETE_ELIGIBLE, decision.action());
        assertEquals(4, decision.policyVersion());
    }

    @Test
    void heldRecordMustNotBeHardDeleted() {
        DispositionDecision decision =
            DeletionDecisionPolicy.decide(scenario(4), RecordClass.INVOICE);
        assertEquals(DispositionAction.RETAIN_RESTRICTED, decision.action());
    }

    @Test
    void unlistedRecordNeedsReviewInsteadOfDefaultDeletion() {
        DispositionDecision decision = DeletionDecisionPolicy.decide(
            scenario(4), RecordClass.INCIDENT_EVIDENCE
        );
        assertEquals(DispositionAction.REVIEW_REQUIRED, decision.action());
    }

    @Test
    void staleOrMissingPolicyVersionFailsSafe() {
        DispositionDecision decision =
            DeletionDecisionPolicy.decide(scenario(0), RecordClass.CONTACT);
        assertEquals(DispositionAction.REVIEW_REQUIRED, decision.action());
    }

    @Test
    void holdOverridesDeletionEligibility() {
        DeletionContext context = new DeletionContext(
            "tenant-test-a",
            "subject-test-a",
            Set.of(RecordClass.CONTACT),
            Set.of(RecordClass.CONTACT),
            4
        );
        DispositionDecision decision =
            DeletionDecisionPolicy.decide(context, RecordClass.CONTACT);
        assertEquals(DispositionAction.RETAIN_RESTRICTED, decision.action());
    }
}
~~~

**Đây là ví dụ chưa được chạy trong project**; cần dependencies JUnit 5 và JDK tương thích. Những tests này chỉ kiểm **decision logic**. Chúng không chứng minh contact đã biến mất ở REST, search, Kafka hoặc backup; cần integration/E2E tests riêng.

### Mở rộng test

Nên có tests **hold revoked/new hold, multi-record-class request, delegation, tenant mismatch, current policy version change**, với input đã được authorization service trusted resolve. Có thể dùng parameterized tests cho ma trận eligible/hold/policy version.

## 38. Spring Boot + Testcontainers: khung kiểm chứng xóa ở primary

Một test với DB tạm giúp kiểm **JPA mapper, SQL update/delete, transaction boundaries, RLS, triggers và outbox** hơn unit mock. Testcontainers không tự khiến dữ liệu production trở thành an toàn; seed phải là **verified synthetic data**.

~~~java
package com.example.dataprotection.integration;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class ContactDeletionIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("deletion_testdb")
            .withUsername("test_fixture_user")
            .withPassword("inert-test-only-password");

    @DynamicPropertySource
    static void configureDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", database::getJdbcUrl);
        registry.add("spring.datasource.username", database::getUsername);
        registry.add("spring.datasource.password", database::getPassword);
    }

    @Test
    void eligibleContactShouldNotBeReadableAfterDeletion() {
        // 1. Seed synthetic tenant A/B data with known record classes.
        // 2. Create trusted deletion decision for A's eligible contact.
        // 3. Execute application service, not arbitrary raw SQL.
        // 4. Assert A's contact gone or restricted by approved semantics.
        // 5. Assert held invoice A and all records B remain correct.
        // 6. Inspect outbox, API, logs and per-copy task status.
        // 7. Separate E2E jobs must verify search/vendor/backup paths.
    }
}
~~~

### Giới hạn của skeleton

Phần assertion để ở comment vì repository schema và application APIs không được cung cấp. Để chạy thật phải **khởi tạo migrations, test principal, repositories/HTTP endpoints và fixtures** của dự án. Không nhận đây là test passing thực tế; nó minh họa kiến trúc test và boundary.

### Isolation và cleanup

Test DB/container phải nằm trong **test network**, không cấp production credentials hoặc outbound SMS/email/payment URLs. Bảo vệ stdout/logs và container volumes; **container stopped** không tự bảo đảm tất cả underlying snapshots/artifacts đã bị xóa.

## 39. Property-based và metamorphic tests cho deletion

Một số tính chất có thể test trên nhiều **subjects, tenants, record classes, holds, versions, copy graphs** do synthetic generator tạo.

| Property trong điều kiện xác định | Ý nghĩa |
| --- | --- |
| **Idempotent deletion** | D và D lặp lại cho cùng scope không tạo over-deletion. |
| **Scope isolation** | Xóa A không thay đổi B nếu policy/relationships tách biệt. |
| **Hold safety** | Thêm valid hold không làm xóa thêm record phải giữ. |
| **No permission widening** | Actor ít quyền hơn không thể xóa nhiều hơn. |
| **No stale reactivation** | Old update/replay không làm data bị restrict xuất hiện lại. |
| **Copy coverage monotonicity** | Phát hiện copy mới không tự làm trạng thái verified rộng hơn. |
| **Completion evidence** | Không VERIFIED nếu required copy thiếu verification hoặc valid exception evidence. |
| **Version coherence** | Decision/version cũ không ghi đè current restriction. |
| **No-overdelete** | Record classes không eligible không bị xóa vì cùng subject. |
| **Restore safety** | Sau apply current decisions, restored data không phục vụ ngoài scope. |

### Không áp property sai bối cảnh

**“Càng nhiều hold càng ít xóa”** chỉ đúng trong cùng policy model và scope, không đủ thay cho đánh giá những nghĩa vụ khác. **“Deletion luôn monotonic”** không có nghĩa một record không bao giờ có thể được **tạo mới hợp pháp**; cần phân biệt **object generation, nguồn dữ liệu mới và quyết định cũ** để tránh xóa sai bản mới.

### Fault injection

Test với **vendor timeout, broker duplicate, registry unavailable, partial task failure, stale read replica, lost acknowledgement, DB transaction rollback và snapshot restore**; kỳ vọng **safety trước**, sau đó kiểm liveness/convergence khi dependency khôi phục.

## 40. CI/CD gate và release tests cho deletion

Schema/mapping thay đổi có thể tạo **copy mới** hoặc khiến deletion không tìm đúng record. CI phải xem **data inventory, schema migrations, connector changes, retention policies và deletion workflows** trước release.

~~~mermaid
flowchart TD
  CH["Code/schema/connector/config change"] --> DIFF["Diff data maps and new copies"]
  DIFF --> POL["Check record classes, labels, retention, holds"]
  POL --> CONTRACT["Verify deletion/restore/recipient contracts"]
  CONTRACT --> UNIT["Unit decision and authorization tests"]
  UNIT --> INT["Integration synthetic deletion/replay tests"]
  INT --> E2E["API, index, log, export and restore probes"]
  E2E --> G{"Critical deletion safety gaps?"}
  G -->|Yes| B["Block affected release/egress; assign findings"]
  G -->|No| A["Approve only verified scope"]
  A --> MON["Runtime monitoring and reconciliation"]
  MON --> TR{"New copy, incident or policy drift?"}
  TR -->|Yes| DIFF
  B --> FIX["Remediate, re-review and rerun tests"]
  FIX --> POL
~~~

### Release gate nên kiểm

- **New data fields, JSON paths, backups, CDC topics, vendor AI features** có được thêm vào copy graph?
- Deletion workflow có **current source-to-subject mapping** và correct permissions?
- Unit test **hold/cross-tenant/no-overdelete** có PASS?
- Integration test **DB + outbox + retries** có PASS?
- E2E test **cache/search/API/export and restore suppression** trong phạm vi đã định có PASS?
- Vendor evidence **đúng service/region/feature và thời điểm** hay đã stale?
- Test failures/logs có leak synthetic canary?
- **Physical erasure claims** có match evidence hay phải ghi attested/unknown?

### Không cần chặn mọi release vì một vùng chưa quan sát

Nếu feature analytics mới chưa có deletion capability, có thể **chặn riêng dữ liệu nhạy cảm đi vào feature đó** và cho phép những flows nội bộ đã verify tiếp tục theo chính sách. Điều kiện là restriction **được enforce thật**; không phải ghi “sẽ sửa sau” rồi vẫn sync full customer profile.

## 41. Metrics/KRI: deletion effectiveness và copy lifecycle

Metrics nên đo **đúng quyết định, serving safety, completeness của graph, kết quả per-copy và rủi ro phục hồi**, không chỉ số lượng HTTP DELETE thành công.

| Metric/KRI | Ý nghĩa | Tín hiệu điều tra |
| --- | --- | --- |
| **Authorized decision rate** | Request có verified identity/action/scope | Delete vượt tenant hoặc thiếu approval. |
| **Record-class scope correctness** | Eligible/held/excluded records được xử lý đúng | Over-deletion và under-deletion. |
| **Serving restriction latency** | Thời gian từ effective decision tới no-serving gate | Cache/index/export tiếp tục cấp raw data. |
| **Primary disposition verified** | DB/source behavior xác minh qua test/receipt | Soft delete nhầm là hard delete. |
| **Downstream task completion** | Các copy tasks đạt state mong đợi | Consumer lag và retry backlog. |
| **Required-copy inventory coverage** | Known graph và new discovered sinks | Shadow logs/exports/AI/vendor. |
| **Unknown/unverified copies** | Copies chưa có evidence đủ | False-global-completion. |
| **Vendor attestation backlog** | Provider chưa xác nhận hoặc xác nhận thiếu scope | Inability to verify subprocessor/backup. |
| **Restore reconciliation pass rate** | Restore tests áp current deletion decisions | Historical data resurrection. |
| **Replay resurrection attempts** | Old create/update event bị chặn | Tombstone/versioning defect. |
| **Over-deletion incidents** | Eligible vs retained record scope sai | Bad cascades/hold parsing/mapping. |
| **Hold-handling exceptions** | Valid hold còn active/review overdue | Hold scope creep, unlawful purge risk. |
| **Timeout/indeterminate tasks** | Vendor/broker status chưa biết | Blind retries hoặc false success. |
| **Index/cache stale serving** | Search/CDN trả value cũ sau gate | Invalidation race/current policy bypass. |
| **Secret/PII canary hits in logs** | Test artifacts phát raw forbidden fields | Debug/telemetry leakage. |
| **Deletion decision version drift** | Tasks áp version không current | Old jobs rollback hoặc xóa object generation mới. |
| **Data return/offboarding completeness** | Revoke/export/disposition theo vendor | Historical copies tồn tại ngoài source. |
| **Evidence scope completeness** | Test methods bao phủ copy/action/version hiện hành | Historical PASS áp nhầm release. |

### Không tạo PII mới trong monitoring

Sử dụng **decisionRef, copyRef, recordClassRef, policyRef, reasonCode, resultState, duration buckets**. Không gắn **contactEmail/phone/identityDocument** vào metric labels, exception stack trace hoặc alert webhook. SubjectRef có thể linkable nên quyền dashboard và retention cũng phải được review.

### “100% deletion success” có thể sai

Nếu denominator chỉ gồm **tasks đã chạy**, nhưng một export bucket không có task, tỷ lệ 100% che lấp copy chưa được kiểm kê. Cần phân biệt **discovered required copies, observed results, outstanding copies, provider-attested limitations và unknown paths**.

## 42. Ma trận E2E Test deletion: positive, negative và failure injection

| Kịch bản | Expected |
| --- | --- |
| Subject A yêu cầu xóa contact hợp lệ | Quyết định được authorize, đúng record/purpose scope. |
| Subject A yêu cầu xóa dữ liệu tenant B | Deny, không thay đổi B và không lộ B. |
| Client tự khai tenantRef khác authenticated context | Không tin tenantRef tự khai để xóa. |
| Delegated agent thiếu quyền DELETE | Deny riêng action, dù READ được. |
| Request không chỉ rõ scope và không có policy default an toàn | REVIEW_REQUIRED, không xóa toàn account. |
| Delete contact nhưng invoice có valid hold | Contact eligible xử lý; invoice giữ restricted. |
| Hold chỉ bảo vệ một attachment | Không tự giữ toàn ticket/account ngoài hold scope. |
| Unknown record class xuất hiện | Không hard-delete; owner review. |
| Valid hold được release | Re-evaluate current retention, không tự purge quá mức. |
| Retention trigger chưa đến hạn | Không xóa chỉ vì thời gian giả định. |
| Duplicate delete request same idempotency | Không tạo destructive workflow lặp sai. |
| Same deletion job retries sau timeout | Idempotent, trạng thái vendor được query nếu cần. |
| User PATCH field trong lúc deletion | Không ghi lại stale contact sau gate. |
| New record generation dùng reused ID | Old delete event không xóa nhầm generation mới. |
| DB soft-delete flag=true | API/search/export không serve; raw store còn được phân loại. |
| DB hard-delete row | Correct row/children, không phá FK/held records. |
| Cascade delete qua order items | Chỉ eligible children bị xóa; không phá ledger. |
| SQL trigger giữ old contact trong audit table | Source label/retention/access đúng; không auto-global-done. |
| Materialized view chứa old email | Refresh/invalidate, synthetic query không còn trả ngoài scope. |
| Search index còn OCR/thumbnail | Derived copies có task và verification. |
| Vector index còn chunk của ticket đã xóa | Retrieval deny/invalidate/reindex theo policy. |
| AI summary chứa tên/số liên lạc cũ | Output cache/summary lifecycle được đánh giá, không tiếp tục phục vụ. |
| GET trả status accepted trước khi task chạy | Không báo đã hoàn tất toàn hệ thống. |
| HTTP error trả lại full deleted object | Fail output field minimization/log safety. |
| GET deletion status của request khác subject | Deny/safe response, không lộ metadata. |
| Cache stale-fill race sau invalidation | Không repopulate raw contact. |
| CDN shared cache theo URL | Không lẫn dữ liệu A/B hoặc serve data đã bị hạn. |
| Mobile offline sync sau nhiều ngày | Không re-upload old deleted value; theo policy convergence. |
| Vendor API returns HTTP 202 | State ACCEPTED, không chuyển VERIFIED. |
| Vendor deletion timeout và response không xác định | INDETERMINATE, query/reconcile, không blind mark done. |
| Vendor chỉ xóa primary, search còn data | PARTIAL, outstanding copy rõ. |
| Vendor backup chỉ có letter | PROVIDER_ATTESTED, limitation rõ. |
| Vendor AI subprocessor mới nhận ticket | Reassess recipient/retention, không auto-approved. |
| OAuth revoked nhưng vendor copies còn | Offboarding chưa complete. |
| Kafka DELETE tombstone | Correct consumer state và decision/version evidence. |
| Old Kafka UPDATE phát sau DELETE | Không hồi sinh data đã restrict. |
| Broker DLQ vẫn giữ raw before-image | Copy/retention/ACL review, không all-copies-done. |
| Consumer xử lý duplicate events | Idempotent và no unexpected copy. |
| Event v1 replay vào consumer v2 | Current decision/field policy áp, không raw publish. |
| CDC bootstrap từ backup trước delete | Reconciliation/suppression trước serving. |
| Full restore từ snapshot cũ | Không trả lại deleted contact cho user/vendor sau apply current ledger. |
| PITR restore giữ WAL history | Scoped backup evidence, không tuyên bố physical purge nếu chưa có. |
| Backup encrypted nhưng key có nhiều grants | Review decrypt access và restore behavior. |
| Hủy key chung của nhiều subject để xóa A | Block nếu phá dữ liệu hợp lệ của B/hold. |
| Crypto erasure có plaintext export khác | Không claim all-copies-erased. |
| Report CSV đã được tải xuống | Phân biệt managed URL purge và external recipient-held copy. |
| Logs lưu contact trong request body | Scan finding; retention/incident/sanitization. |
| Test uses production identity document | Fail fixture policy, thay synthetic document. |
| CI JUnit XML giữ raw contact canary | Block artifact publication và sửa logger. |
| QA restore connect tới production SMS gateway | Network test chặn side effects. |
| Subject mapping thiếu một vendor identity | Copy coverage incomplete, không completion. |
| Data map không có new analytics sink | Discovery drift phát hiện missing copy. |
| Current decision upgraded while task queued | Stale task bị re-evaluate/quarantine. |
| Old hold event overwrites new decision | Version check ngăn rollback. |
| External vendor cannot verify backup purge | State UNKNOWN/ATTESTED, không VERIFIED physical deletion. |
| Request purpose còn active cho một record class | Không xóa sai class vì contact purpose ended. |
| New field added to source but not deletion mapping | CI release gate flag schema/copy drift. |
| Access role with READ attempts bulk DELETE | DENY, audit metadata only. |
| Bulk delete request includes other tenant | Scope filter và negative test đảm bảo không chạm B. |
| Incident evidence under valid hold | Restricted evidence store, owner/expiry/review. |
| Same subject has multiple record classes | Per-class decision/evidence; không một boolean. |
| Runtime serving PASS nhưng backup unknown | PARTIAL hoặc VERIFIED_SERVING_ONLY, không ALL_COPIES. |

### Thứ tự chạy bộ test

**Unit:** decision/holds/versions/idempotency. **Integration:** SQL/cascade/outbox, API auth, cache/index/broker. **E2E:** source→derived→consumer/vendor with synthetic probes. **Recovery:** isolated restore with current decisions. **Governance:** evidence and copy graph closure. **Fault tests:** timeout, duplicate, ordering, partial failures, stale configuration.

### Không gộp fail do thiếu evidence với fail do leak

Một vendor chưa cung cấp attestation có thể là **ASSURANCE_GAP**; một API trả deleted contact cho unauthorized user là **RUNTIME_SECURITY_FAILURE**. Cả hai có thể chặn completed state nhưng **ưu tiên phản ứng và evidence** khác nhau.

## 43. Runbook khi phát hiện undeleted data hoặc dữ liệu hồi sinh

Nếu phát hiện dữ liệu vẫn được phục vụ sau deletion, cần **kiểm rủi ro disclosure** và **tìm nguồn tái tạo**; không chỉ chạy lại DELETE một lần rồi đóng ticket.

### Quy trình xử lý

1. **Triage:** xác định decisionRef/version, subject/tenant scope, record class, source/copy, thời điểm và loại failure; không gửi raw PII vào ticket rộng.
2. **Contain:** chặn read/export/AI retrieval hoặc vendor sync liên quan, invalidate cache/disable replay path trong phạm vi cần.
3. **Resolve authority:** kiểm current retention/hold/legal-purpose policy; không xóa nhầm valid evidence.
4. **Locate source:** primary, snapshots, CDC replay, stale ORM cache, search index, SaaS sync hoặc manual import.
5. **Assess exposure:** actor/recipient nào có thể đọc, time window, data category, actual versus potential disclosure và affected copies.
6. **Fix root cause:** version fencing, copy mapping, consumer idempotency, restore gate, SQL cascade, index invalidation hoặc vendor task semantics.
7. **Re-run scoped tasks:** idempotent, giữ per-copy receipts, không copy raw values vào retry logs.
8. **Verify no-serving and no-overdelete:** actor A/B, record class holds, export and cached variants, replay/recovery paths.
9. **Handle obligations:** nếu có disclosure thực tế, phối hợp incident/legal/privacy theo policy và quy định áp dụng; không tự bịa timeline thông báo.
10. **Update governance:** copy inventory, source schema/retention/hold decisions, runbook, test matrix và monitoring.

### Phân biệt rollback và restoration

Nếu một job xóa nhầm dữ liệu hợp lệ (**over-deletion**), không tự restore nguyên database production từ backup để sửa, vì có thể hồi sinh data đã xóa hợp lệ của nhiều subjects khác. Cần **targeted recovery với current decisions/holds và kiểm authorization** trước phục vụ.

### Status và evidence

Ghi **EGRESS_BLOCKED, ROOT_CAUSE_IDENTIFIED, PRIMARY_FIXED, SEARCH_RECONCILED, REPLAY_SUPPRESSED, RESTORE_TEST_PASSED, VENDOR_ATTESTATION_PENDING**; không nói “resolved” chỉ vì một test case đơn lẻ không thấy canary.

## 44. Deletion report: cách kết luận trung thực

Một báo cáo tốt tách **những nơi có quyền quan sát thực**, **những nơi do provider tự chứng nhận**, **những bản chưa tìm được** và **những bản phải giữ có kiểm soát**.

| Claim | Evidence phù hợp | Wording nên dùng |
| --- | --- | --- |
| **Primary contact field purged** | Authorized SQL read + API test, đúng version | “Đã xác minh tại primary DB trong scope này.” |
| **API không còn serve contact** | Positive/negative REST/search tests | “No-serving verified trên các routes/roles đã test.” |
| **Vendor processed deletion** | Vendor job receipt/status | “Vendor reported completion đối với records X, chưa chắc backup.” |
| **Search/vector index không trả record** | Test queries/ACL, index version | “Query/retrieval paths đã kiểm không còn trả record.” |
| **Backup suppressed on restore** | Isolated restore and current ledger replay | “Restore suppression tested for restore path Y.” |
| **All physical copies destroyed** | Chỉ khi có coverage/evidence phù hợp tất cả relevant stores | Không tuyên bố nếu chỉ có logical deletion hoặc attestation hẹp. |
| **Valid hold retained** | Approved hold scope + restricted read tests | “Retained under scoped hold, not served ngoài mục đích.” |
| **Unknown historical copy** | Copy register gap/finding | “Disposition pending/unknown, owner/action assigned.” |

### Độ tin cậy cần gắn phiên bản

Một test từ quý trước trên connector v2 không chứng minh connector v3 đã thêm AI log sink có deletion. Báo cáo ghi **decisionVersion, policyVersion, data map/copy graph version, integration version, test environment, time window và observed output**.

### Chứng minh kỹ thuật khác với bảo đảm pháp lý

Test chứng minh behavior trong phạm vi đã thử; việc quyết định nghĩa vụ xóa/giữ theo pháp luật và hợp đồng vẫn cần **owner/legal/privacy review** tương ứng. Không dùng trạng thái kỹ thuật VERIFIED_IN_SCOPE để tuyên bố mọi yêu cầu pháp lý của mọi jurisdiction đã được đáp ứng.

## 45. Bài tập tình huống: xóa contact ở nền tảng giao hàng đa tenant

Một công ty thương mại điện tử xây hệ thống **Spring Boot + PostgreSQL + Kafka + Redis/CDN + OpenSearch/vector retrieval + warehouse + support SaaS**. Bộ phận Data Protection muốn kiểm thử một workflow xóa dữ liệu liên hệ đã hết mục đích, nhưng hiện hệ thống chỉ có test gọi API DELETE và kiểm HTTP 204.

### Dữ liệu và lifecycle

~~~text
Primary DB:
  customer_profile:
    tenantRef, customerRef, contactEmail, contactPhone,
    savedAddress, preferences, updatedAt

  orders:
    tenantRef, orderRef, customerRef, orderStatus,
    shipmentRef, deliveryAddress, paymentRef

  invoices:
    tenantRef, invoiceRef, customerRef, financialRecord, createdAt

  support_ticket:
    tenantRef, ticketRef, customerRef, message,
    attachmentRefs, status, assignedAgentRef

  deletion_request:
    requestRef, tenantRef, subjectRef, state, createdAt

Approved fictional policy model for testing:
  subject A contact purpose ended:
    customerProfile.contactEmail/contactPhone eligible to delete
    old support contact excerpts require review and scoped cleanup

  subject A invoices:
    currently subject to a valid record-class hold
    retained in restricted store and not usable for marketing

  subject B (another tenant):
    no deletion request; data must remain unchanged

  shipment:
    some delivery evidence still under active approved purpose
    not all address records should be erased immediately

Current data labels:
  CONTACT, LOCATION, FINANCIAL_RECORD,
  SUPPORT_FREE_TEXT, LINKABLE_IDENTIFIER, AUTH_SECRET

Current status endpoint:
  DELETE /customers/{customerRef}
    -> SET customer_profile.deleted=true
    -> returns HTTP 204 synchronously
    -> no per-copy task/decision version
~~~

### Data flows và bản sao

~~~text
customer_profile + support_ticket
  -> Spring REST API / GraphQL
  -> CDC full before/after events
  -> Kafka topic customer-changelog-v1
  -> Kafka retry topic / DLQ / replay archive
  -> support SaaS workspace with AI summaries
  -> analytics warehouse customer_order_join
  -> CSV export bucket

customer_profile
  -> Redis customer cache
  -> CDN API response cache
  -> mobile app offline storage

support_ticket
  -> OpenSearch index
  -> OCR extracted text / attachment preview
  -> vector embeddings / AI retrieval chunks

shared operations
  -> gateway request/response logging
  -> APM error tracker
  -> CI test report and QA clone
  -> nightly full backup + incremental/WAL restore chain
~~~

### Sự kiện kiểm thử

~~~text
Event A:
  Authorized privacy workflow approves deletion D(version=5)
  subject A contact for expired purpose
  invoice record class is under valid hold

Event B:
  Java service marks customer_profile.deleted=true
  GET /customers/subjectA returns 404
  support SaaS and warehouse still have old contact

Event C:
  Redis invalidation runs, but concurrent cache fill re-inserts old email
  CDN cache key contains only URL path

Event D:
  Kafka deletion event version=5 is delayed
  older UPDATE event version=3 is replayed afterwards
  consumer applies it and recreates contact field

Event E:
  Search index removes ticket ID, but OCR document preview
  and vector chunks still contain old synthetic contact marker

Event F:
  Vendor support SaaS responds HTTP 202 to delete request
  team records global state "all copies deleted"
  SaaS AI summary and vendor backup status are unverified

Event G:
  Warehouse raw join remains readable by BI service account
  a CSV export was downloaded by an external partner last month

Event H:
  Team restores a pre-deletion PostgreSQL backup to QA
  restored service reconnects to live webhook
  it republishes subject A's old contact

Event I:
  Developer uses real customer support screenshot in JUnit report
  CI artifact retention is not documented

Event J:
  A data operator proposes DELETE FROM invoices WHERE customerRef=A
  to "finish the deletion" even though invoices have valid hold

Event K:
  User B from tenant B submits DELETE for subject A's customerRef
  endpoint trusts tenantRef from an HTTP header

Current tests:
  Test 1: DELETE returns 204
  Test 2: customer_profile.deleted == true
  Test 3: GET returns 404
  Nothing covers invalid authorization, hold, copies, replay or restore.
~~~

### Nhiệm vụ cho người học

1. Định nghĩa **test oracle độc lập** từ approved decision D, record classes, tenant, purpose và hold.
2. Nêu vì sao **HTTP 204 + deleted flag + GET 404** chưa đủ.
3. Vẽ **copy graph** từ source tới API/Redis/CDN, Kafka/DLQ, search/OCR/vector, SaaS/AI, warehouse/CSV, logs/CI, backups và vendor subprocessors.
4. Đề xuất **state machine** và per-copy deletion tasks với idempotency/decisionVersion.
5. Xác định đường **no-serving gate** phải bảo vệ khi asynchronous cleanup còn đang chạy.
6. Thiết kế negative test **tenant B không xóa được subject A**, không được xem request status.
7. Xây **SQL/source assertions** cho contact deletion nhưng invoice hold và shipment purpose vẫn đúng.
8. Thiết kế test **Redis stale fill, CDN cross-tenant cache và mobile offline sync**.
9. Thiết kế replay test **version 3 sau version 5** không hồi sinh contact.
10. Thiết kế test **search/preview/OCR/vector/AI summaries** theo synthetic marker.
11. Đề xuất vendor deletion evidence, phân biệt **202 accepted** với verified.
12. Kiểm warehouse/export và **bản CSV đã tải về**; mô tả phần có/không có quyền kiểm soát.
13. Thiết kế **restore test** không republish old contact hoặc gửi webhook production.
14. Chỉ ra dữ liệu thật trong screenshot/CI là một **incident/fixture governance finding**.
15. Đánh giá đề xuất xóa toàn invoices và mối quan hệ với **valid hold**.
16. Đề xuất **metrics và completion report** ghi rõ scope, provider attestation và unknown copies.
17. Thiết kế kiểm thử **retry/idempotency, partial outage, task timeout, schema change**.
18. Trình bày phương án **khắc phục không cần thêm raw PII vào logs hoặc test data**.

## 46. Hướng giải tham khảo cho tình huống

### Bước 1 – Tách quyết định và thao tác thực thi

Tạo **DeletionDecision D(version=5)** trong trusted ledger, gắn **tenant A, subject A, contact fields eligible, support excerpts review, invoice hold, shipment purpose và retention policy refs**. Không ghi D là “xóa mọi dữ liệu về A”. Bảo vệ request status và ledger bằng authorization; từ chối user B dùng customerRef/tenantRef tự khai.

### Bước 2 – Áp serving restriction và sửa API semantics

**Mark deleted=true** có thể là trạng thái trung gian, nhưng không chứng minh primary field/derived copies đã xử lý. API request nên trả trạng thái đúng như **ACCEPTED_FOR_EVALUATION hoặc IN_PROGRESS**, theo contract; status endpoint cho authorized actor xem **per-copy progress metadata**, không raw contact. **No-serving gate** chặn GET/search/export/AI retrieval ngoài quyền ngay khi quyết định có hiệu lực, trước purge bất đồng bộ.

### Bước 3 – Xử lý primary theo record class

Xóa/suppress **contactEmail/contactPhone** và những bản sao thuộc purpose đã hết theo policy; giữ **invoice trong valid hold** với quyền hẹp; shipment đang active chỉ được xử lý theo record class/purpose, không tự xóa toàn address. SQL tests assert **A contact eligible xử lý, A invoice retained-restricted, B toàn vẹn**. Không dùng DELETE FROM invoices mù quáng.

### Bước 4 – Dùng task orchestration có idempotency

Tạo task riêng cho **profile DB, API cache, search/OCR, vector, Kafka consumers, warehouse, SaaS, export bucket, logs/QA và restore evidence**, với **copyRef, decisionVersion, operationRef, idempotencyRef, owner, receipt/evidence**. Completion gate yêu cầu đúng expected states; task bị timeout vào **INDETERMINATE**, không tự chuyển SUCCESS.

### Bước 5 – Ngăn cache stale fill và cross-tenant leak

Đổi cache scope thành **principal/tenant/contract-aware** hoặc no-store cho data nhạy cảm; recheck current decision khi cache hit/fill. Kiểm cả concurrent fill đang chạy trước invalidation. Test user A/B có cùng orderRef synthetic không nhận cache của nhau. Mobile offline sync phải **không upload lại email cũ** khi online, có lifecycle/hạn kiểm được.

### Bước 6 – Chống Kafka replay hồi sinh

Consumer so **current durable decision version** với event version/source generation. Old UPDATE v3 không được reapply sau deletion v5 nếu nó sẽ hồi sinh contact; duplicate DELETE idempotent. Review **before/after images, retry topic, DLQ, replay archive và consumer logs** vì old raw values có thể vẫn tồn tại trong lịch sử.

### Bước 7 – Xóa representations dẫn xuất

Search document đã mất nhưng **OCR preview/vector chunks** vẫn chứa canary: chưa đủ. Xử lý **object versions, thumbnails, OCR text, index segments, chunks, summaries và relevant caches**, kiểm bằng **synthetic retrieval/search/access tests** có cả actor denied. Nếu feature AI/vendor không có deletion API đủ hẹp, ghi finding, hạn feature/data egress và theo dõi evidence.

### Bước 8 – Vendor 202 và warehouse

Vendor HTTP 202 chỉ cho biết **request accepted**, không thể là ALL_COPIES_DELETED. Poll vendor job/result nếu hỗ trợ, test synthetic API/search, lấy **provider evidence cho stores/backup/subprocessors** và ghi limitations. Warehouse raw join, materialized views và export bucket cần xử lý theo scope; bản CSV đã được external partner tải trước đó có thể **không thể thu hồi vật lý**, cần recipient/contract workflow và incident/assurance status rõ ràng.

### Bước 9 – Restore an toàn

QA restore từ bản trước D phải **cách ly network, tắt webhook/SMS/email/production integrations**, apply current deletion/correction/hold ledger và kiểm A contact không thể được serve/republish trước khi mở dịch vụ. Backup có thể tồn tại tới expiry theo policy, nhưng không được dùng nó để **phục hồi dữ liệu đã bị hạn ngoài scope**.

### Bước 10 – Chặn dùng dữ liệu thật trong test

Thay screenshot khách hàng thật bằng **synthetic UI fixture**, kiểm ảnh/PDF metadata và CI reports; hạn quyền hoặc disposition các artifacts đã chứa data thật theo quy trình sự cố. Không dùng real token/email/document để tái hiện bug xóa.

### Bước 11 – Kiểm lại both safety và liveness

**Safety:** không serve data cũ, không xóa B/held invoice, không rollback decision v5, không public export. **Liveness:** primary/search/consumer/vendor tasks hội tụ hoặc được ghi pending với owner và retry/reconciliation. Một task còn chưa xong không thể được che bằng 200 ở API.

### Bước 12 – Kết luận kiểm thử minh họa

| Đích | Kết luận cần hướng tới | Evidence |
| --- | --- | --- |
| Primary contact | VERIFIED sau cleanup | SQL/API reads + decision scope. |
| Invoice hold | RETAIN_RESTRICTED | Hold evidence + restricted access test. |
| Tenant B | UNCHANGED | Cross-tenant negative/no-overdelete tests. |
| Redis/CDN | VERIFIED_SERVING_RESTRICTION | Concurrent cache/cross-tenant probes. |
| Kafka replay | VERIFIED_NO_RESURRECTION | v3 after v5 + duplicate tests. |
| OCR/search/vector | VERIFIED sau remediation | Query/retrieval and object-version probes. |
| Support SaaS | PENDING / PROVIDER_ATTESTED | Vendor operation result + scope limitations. |
| Warehouse and managed exports | VERIFIED_IN_SCOPE after cleanup | Raw/view/export pipeline tests. |
| Externally downloaded CSV | OUTSIDE_DIRECT_CONTROL / FOLLOW_UP | Recipient/contract evidence, không claim physical deletion. |
| Backup restore | RESTORE_SUPPRESSION_VERIFIED | Isolated restore + ledger reconciliation. |
| CI screenshot | INCIDENT_REMEDIATION | Restricted artifact access and synthetic replacement. |

Khi **vendor backups và external download** chưa thể xác minh, overall result phải là **PARTIALLY_VERIFIED hoặc VERIFIED_SERVING_ONLY với outstanding scope rõ**, không tự nói đã xóa toàn bộ. Kết luận tuân thủ pháp lý thuộc thẩm quyền review riêng, không suy trực tiếp từ kết quả một test kỹ thuật.

## 47. Anti-pattern và lỗi thường gặp khi Test deletion

| Anti-pattern | Vì sao sai hoặc không đủ | Cách cải thiện |
| --- | --- | --- |
| HTTP DELETE trả 200/204 nên đã xóa | Chỉ xác nhận response semantics của endpoint | Test decision, tasks, stores và no-serving. |
| DB deleted=true là physical deletion | Soft delete còn raw bytes | Phân biệt soft/hard/suppression và lifecycle. |
| GET 404 chứng minh data không tồn tại | Search/admin/export/backups vẫn đọc được | Source-to-sink negative tests. |
| Chỉ xóa profile row cho toàn request | Record class/attachments/vendor copies chưa xét | Scoped decision và copy graph. |
| Xóa mọi bảng có customerRef | Phá invoice/hold hoặc dữ liệu B | Record-class eligibility/ownership/hold. |
| Xóa dữ liệu vì sensitivity cao | Classification không tự cho biết retention trigger | Purpose/record class/hold policy. |
| Bỏ qua hold vì request đã được duyệt | Nghĩa vụ lưu giữ có thể khác purpose ended | Current hold evaluation trước destructive action. |
| Giữ tất cả data vì có một hold | Hold scope creep và excessive retention | Scoped hold/permission review. |
| Tin tenantRef từ header của client | Có thể xóa chéo tenant | Trusted authenticated subject/tenant mapping. |
| Role có READ tự có DELETE | Destructive action khác quyền đọc | Action-level authorization/approval. |
| Tin idempotency key là secret | Key có thể đoán/không chứng minh quyền | Auth + scoped idempotency/version binding. |
| Retry DELETE với raw payload liên tục | Tạo leak vào queues/logs và duplicate effects | Opaque refs/idempotent retries/query status. |
| Vendor trả 202 thì all-copies-done | Accepted chưa có execution result | Poll/query and scoped evidence. |
| Vendor nói đã xóa là verified physical | Attestation có scope/limitations | Distinguish reported/attested/direct tests. |
| OAuth revoke là deletion | Vendor đã có historical copies | Return/disposition/subprocessor follow-up. |
| Không biết vendor backup thì mặc định đã purge | Không có visibility | UNKNOWN/ATTESTED_WITH_LIMITATIONS. |
| Xóa một key chung để xóa một subject | Có thể phá valid data/holds khác | Granular key design/dependency review. |
| Dùng cryptographic erasure để bỏ qua plaintext copies | Raw exports/logs/keys khác còn dữ liệu | Scan alternate decrypt/plaintext paths. |
| CDN invalidate xong thì không còn copies | Browser/mobile/downloads khác vẫn tồn tại | Per-surface coverage và serving gate. |
| Cache chỉ theo URL path | Cross-tenant/user cache leakage | Scope by principal/tenant/contract or no-store. |
| Cache delete rồi stale fill lại | Race giữa read và invalidation | Version-aware read/fill checks. |
| Search delete ID nhưng vector chunks còn | Derived representations vẫn có content | OCR/preview/chunk/summary tests. |
| Model được nhắc “đừng nói email” là deletion | Dữ liệu vẫn nằm trong retrieval/model input | Upstream data minimization và index disposition. |
| Xóa object current version là mọi bytes gone | Object versions/replicas vẫn có | Versioned inventory/lifecycle verification. |
| Kafka tombstone đã xóa mọi history | DLQ/replay/broker retention chứa before image | Consumer tests + historical copy policy. |
| Exactly-once Kafka giải quyết mọi store | Vendor/DB/cache nằm ngoài broker transaction | Durable decisions + reconciliation. |
| Old event có quyền apply dù quyết định mới hơn | Hồi sinh dữ liệu sau deletion | Version/generation checks và suppress. |
| Restore backup và bật API ngay | Khôi phục old data không còn được phép | Quarantine + current ledger reconciliation. |
| Backup encrypted nghĩa là đã xóa | Key/restore vẫn có plaintext | Backup lifecycle, current no-serving tests. |
| Full backup giữ toàn bộ lịch sử vô hạn | Không có purpose/expiry rõ | Backup policy, hold scope, retention review. |
| Xóa source đồng nghĩa xóa warehouse exports | Raw/parquet/CSV copies độc lập | Per-derived-copy disposition. |
| Aggregate chắc chắn anonymous nên không xét | Inference từ nhóm nhỏ/repeated queries | Privacy review theo recipient/threat model. |
| Old CSV tải về có thể bị remote xóa chắc chắn | External recipient ngoài quyền trực tiếp | Limit sharing và record follow-up/uncertainty. |
| Chỉ test bảng customer_profile | Logs/AI/vendor/QA/history bị bỏ qua | Copy graph + discovery drift. |
| Test với PII thật cho độ thực tế | Tạo thêm dữ liệu nhạy cảm ở QA/CI | Verified synthetic fixtures/mocks. |
| CI logs toàn bộ deleted record để debug | Vi phạm minimization và nhân bản dữ liệu | Metadata-only structured logging. |
| Test chỉ happy path | Cross-tenant, hold, replay, outage chưa kiểm | Negative/fault tests. |
| Sleep cố định rồi assert cleanup | Flaky và không bảo đảm safety | Bounded eventual assertions + gate checks. |
| Test từng task nhưng không verify inventory | Missing copy không được đếm | Graph discovery & coverage denominator. |
| All tasks state COMPLETED = all data gone | Task status có thể thiếu evidence, stale | Per-copy evidence/versions và unobserved paths. |
| One historical PASS dùng cho release mới | New schema/connector/vendor copy | Bind tests to exact current versions. |
| Xóa dữ liệu nhạy cảm nhưng giữ raw proof ở ticket | Bằng chứng chính là leak mới | Opaque refs, restricted forensic store. |
| Security log phải được giữ vô hạn | Logs vẫn có record classes/PII | Minimized events + retention/hold review. |
| Hạ nhãn vì dataset tên anonymized | Linkability hoặc mapping có thể còn | Content and provenance risk tests. |
| Delete event chứa full customer object | Phát lại PII cho mọi consumer | Opaque decisionRef, narrow event contract. |
| Quên side effects QA restore | Email/SMS/webhook chạy tới production | Isolated networks, test-only credentials. |
| Over-deletion được coi là chấp nhận vì privacy | Phá record cần giữ và business integrity | Negative scope/hold tests ngang mức under-deletion. |
| Deletion report chỉ có PASS/FAIL | Che attestation, unknown, hold và partial scope | Explicit per-copy states/evidence/limitations. |
| Một test kỹ thuật được coi là compliance pháp lý | Obligations khác theo role/jurisdiction | Owner/legal/privacy decision và scoped claims. |

## 48. Checklist tự đánh giá và kết quả học tập

### Trước khi thực hiện xóa

- Tôi hiểu **Test deletion** khác kiểm tra HTTP DELETE hoặc soft-delete flag?
- Tôi có **trusted source of record, subject/tenant identity mapping và data inventory**?
- Tôi biết **purpose, eligible record classes, retention triggers, valid holds và record ownership**?
- Tôi không lấy **sensitivity level** thay cho retention/deletion policy?
- Tôi phân biệt **DELETE, RESTRICT, CORRECT, RETAIN_UNDER_HOLD, CRYPTO_ERASE** và các mức hoàn tất?
- Tôi không tin **subjectRef/tenantRef** do client tự gửi để cấp quyền xóa?
- Actor có quyền **DELETE action**, không chỉ READ/EXPORT?
- Tôi có quyết định versioned với **owner, action scope, policy refs và effective time**?
- Tôi có **test oracle độc lập** với implementation và đúng source/hold versions?
- Tôi đã lập **copy graph** từ DB tới cache, events, logs, index, AI, warehouse, backup, QA và vendors?
- Tôi đã đánh giá **field-level deletion** và **xóa đúng record class** thay vì xóa toàn tài khoản mù quáng?
- Tôi biết một file/object reference có thể là **capability truy cập nội dung nhạy cảm**?
- Khi thiếu nguồn/record class/hold, workflow có **safe fallback/review**?

### Trong quá trình xóa

- Có **durable decision ledger** hoặc cơ chế tương đương để chặn serving và replay?
- Serving gate có được enforce sớm khi quyết định đủ điều kiện, kể cả cleanup bất đồng bộ?
- Mỗi copy/task có **operation, owner, idempotency key, decisionVersion và receipt/evidence**?
- Workflow có xử lý **timeout, partial failure, retry, duplicate event và status indeterminate**?
- Có kiểm **race giữa delete với update/recreate/export/cache fill**?
- Có kiểm **DELETE cũ không xóa nhầm record generation mới**?
- Có kiểm **cascades, foreign keys, triggers và row-level policies**?
- Dữ liệu giữ theo hold có **access restriction đúng scope** chứ không vẫn được marketing/analytics dùng?
- Có kiểm xóa một subject **không làm thay đổi tenant khác**?
- Có kiểm những **record classes cần giữ** vẫn chính xác và có quyền hạn chế?
- Có kiểm **soft delete không bị bypass qua admin/raw query hoặc export**?
- Có kiểm **audit/exception logs không ghi lại toàn raw PII**?

### Downstream, lưu trữ và bản sao

- REST/GraphQL/gRPC, error response, headers, export endpoints có còn trả field đã bị hạn?
- Cache/CDN có **invalidation, scoped keys, no stale fill và current authorization**?
- Mobile/browser offline data có cơ chế convergence và không reupload old values?
- Search/OCR/previews/vector chunks/AI summaries có được xử lý theo source decision?
- Kafka CDC before/after, tombstone, retries và DLQ/replay có ngăn resurrection?
- Warehouse/raw joins/materialized views và reports/CSV có được đánh giá theo data/recipient scope?
- Tôi có phân biệt **managed export** với **bản đã tải khỏi quyền điều khiển trực tiếp**?
- Vendor/subprocessor có **deletion capability, per-copy receipt và limitations**?
- API vendor trả 202 có được ghi **ACCEPTED** thay VERIFIED?
- SaaS AI/training/telemetry/backup copy có được xem là **processing recipient** cần review?
- Object storage có versioning, thumbnails, OCR metadata và backup lifecycle được kiểm?
- Crypto-erasure có **key isolation, coverage và alternate plaintext paths** được xác minh?
- Backup/full-incremental/WAL/PITR có **retention, hold và restore safety**?
- Restore từ snapshot cũ có **current deletion/correction/hold reconciliation trước phục vụ**?
- QA clone/CI artifacts dùng **synthetic data và test-only credentials**, không production PII?

### Kiểm chứng và báo cáo

- Unit tests kiểm **eligibility, hold, stale policy, unknown class, scope isolation**?
- Integration tests kiểm **database, service, outbox, broker, cache và index**?
- E2E tests có **positive, denied actor/tenant và missing-copy cases**?
- Fault tests có **vendor timeout, registry outage, stale replicas, old replay và concurrent PUT**?
- Tôi đã kiểm **safety** và **liveness/convergence** riêng?
- Metrics đo **required-copy coverage**, không chỉ task completed?
- Tôi ghi **source/decision/policy/schema/copy graph versions** vào evidence?
- Tôi phân biệt **REQUEST_ACCEPTED, PRIMARY_APPLIED, VERIFIED_IN_SCOPE, PROVIDER_ATTESTED, PARTIALLY_VERIFIED, UNKNOWN**?
- Tôi không đưa raw deleted data vào **test report, audit ticket, monitoring label** để chứng minh xóa?
- Khi tìm thấy dữ liệu hồi sinh, tôi biết **contain, trace, reconcile, re-test và incident-assess**?
- Khi xóa nhầm, tôi không **restore full DB** rồi hồi sinh dữ liệu đã được xóa hợp lệ của subject khác?
- Tôi có thể giải thích rõ **cái gì đã được xác minh, cái gì phải giữ, cái gì chỉ được attested và cái gì còn UNKNOWN**?
- Tôi không tuyên bố **all physical copies deleted** nếu backup/vendor/downloads chưa có bằng chứng?

### Bộ hồ sơ tối thiểu

1. **Decision và data map:** trusted subject/tenant mapping, source asset/field classification, approved purpose, record class, retention/hold và copy lineage.
2. **Policy và task contracts:** state machine, serving gate, per-copy idempotency, current decision/version rules và vendor/restore restrictions.
3. **Executable tests:** synthetic fixture, unit decision tests, SQL/JPA/REST/CDC/Kafka/cache/search/vector integration, recovery/restore, cross-tenant/hold/over-delete/fault tests.
4. **Evidence và vận hành:** per-copy manifest, result/assurance state, metrics, unknown copies, incident response, vendor attestations, cleanup/offboarding và time/version scope.

Nếu thiếu **(1)**, không xác định được đúng những gì phải xóa/giữ. Nếu thiếu **(2)**, một job có thể xóa sai hoặc hồi sinh dữ liệu. Nếu thiếu **(3)**, hệ thống chỉ có tuyên bố chính sách mà chưa chứng minh behavior. Nếu thiếu **(4)**, việc báo COMPLETED dễ che lấp backups, vendors hoặc các bản sao lịch sử.

**Kết quả học tập mong đợi:** người học có thể xây dựng và kiểm thử **quy trình xóa dữ liệu đúng scope, purpose và record class** cho module bảo vệ dữ liệu; phân biệt hard delete, soft delete, serving restriction, retention/hold và crypto-erasure; kiểm **authorization/tenant, idempotency/concurrency, DB/cascade, cache, CDC/Kafka, search/OCR/AI, warehouse/exports, logs, vendor, QA và backup/restore**; sử dụng **policy YAML, evidence manifest JSON, SQL catalog/queries, Java/JUnit và Spring Boot Testcontainers skeleton, pseudocode/Mermaid, property/E2E test matrix, metrics, runbook và case study** để chứng minh hiệu quả trong phạm vi quan sát.

**Kết luận:** Test deletion không kết thúc ở một lệnh DELETE thành công, một bản ghi bị ẩn khỏi UI hay một email xác nhận của vendor. Kết quả đáng tin đòi hỏi **quyết định có thẩm quyền, dữ liệu được phân loại đúng, không xóa vượt scope, serving safety, propagation tới các bản sao, chống replay/restore hồi sinh và bằng chứng per-copy trung thực**. Chỉ báo **VERIFIED_IN_SCOPE** khi phạm vi thực sự được kiểm; luôn nêu rõ **valid holds, vendor attestations, unknown copies và những giới hạn không thể xác minh**.
