# Đã kiểm thử deletion

## Mục tiêu học tập

Sau bài học, người học có thể:

- Diễn giải tiêu chí **“Đã kiểm thử deletion”** trong **checklist production** như một tập bằng chứng kiểm soát **quyết định xóa, thực thi, xác minh trên từng target, chống hồi sinh dữ liệu và quản trị bản sao chưa thể xóa**, thay vì một unit test gọi API `DELETE`.
- Xác định **loại yêu cầu và phạm vi xóa**: subject rights, purpose/retention expiry, incident cleanup, tenant offboarding, temporary data, test copies, processor contract termination và derived data.
- Thiết kế **deletion contract** gồm eligibility/authority, canonical request, scope, classification, source revision, purpose, retention rule, legal hold, deadline, mandatory targets, accepted verification methods và evidence.
- Lập **data/copy inventory** cho primary database, object versions, cache/CDN, search/RAG, CDC/queue/DLQ, analytics/AI, logs, backups/DR, dev/test và processor/subprocessor; phân biệt logical data, physical versions và recipient copies.
- Phân biệt **command accepted**, **job executed**, **target verified**, **request completed within scope** với **all copies physically erased**; hiểu giới hạn của tombstone, not-found query, vendor acknowledgment và checksum.
- Viết **positive/negative/integration/fault-injection/property tests** cho authorization, tenant isolation, minimization, legal hold, idempotency, retries, out-of-order events, restore, stale caches và late discovery.
- Kiểm **không tái xuất dữ liệu đã xóa** khi rollback, disaster recovery, backup restore, CDC replay, migration, search reindex, AI retrieval hoặc dual writes.
- Xác định retention/evidence obligations hợp lệ mà không tự purge legal hold hoặc kéo dài thời gian giữ tùy tiện.
- Xây **test fixtures tổng hợp (synthetic canaries)**, no-raw observability và restricted audit evidence; không dùng dữ liệu cá nhân thật để chứng minh xóa.
- Thiết kế **acceptance gates** trước production, regression gates sau release, SLO/metrics theo đúng mẫu số, findings, owner, risk acceptance và rollback plan.
- Phác thảo YAML policy, JSON Schema, SQL/PostgreSQL, Python test harness và Java/Spring Boot service boundary; nêu rõ giới hạn của ví dụ thay vì suy chúng đã được chạy.
- Viết báo cáo kiểm thử có **PASS/FAIL/PENDING/UNKNOWN/APPROVED_EXCEPTION**, target coverage, phương pháp và khoảng thời gian kiểm để reviewer có thể kết luận chính xác.

Bài thuộc chương **Checklist production** trong mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

> **Nguyên tắc:** “Đã kiểm thử deletion” không có nghĩa “đã chạy một câu lệnh xóa và nhận HTTP 200/204”. Nó có nghĩa **đã kiểm thử một tập nghĩa vụ được xác định đúng thẩm quyền, đúng dữ liệu, đúng loại bản sao, đúng chính sách và có bằng chứng về những kết quả đã đạt cùng những gì còn chưa thể xác minh**.

## 1. Deletion là một hành vi nghiệp vụ có ràng buộc an toàn

**Deletion** trong hệ thống dữ liệu không chỉ là xóa byte. Nó có thể bao gồm:

- Xóa một record/file đang phục vụ.
- Xóa hoặc vô hiệu hóa các bản sao dẫn xuất.
- Ngăn dữ liệu tiếp tục được xử lý/chia sẻ ngoài purpose.
- Xóa khỏi các bản test, staging, cache và export không còn cần thiết.
- Đưa dữ liệu vào trạng thái không phục vụ khi phải giữ hạn chế do legal hold.
- Điều phối processor/subprocessor thực hiện nghĩa vụ tương ứng.
- Bảo đảm dữ liệu không xuất hiện trở lại sau backup restore, retry hoặc replay.
- Bảo lưu **metadata chứng cứ tối thiểu** khi có căn cứ để giải trình deletion, nhưng không giữ raw nội dung không cần thiết.

Một bài test deletion phải xác định **“xóa cái gì, trong phạm vi nào, khỏi đường nào, lúc nào và kiểm bằng cách nào”** trước khi tuyên bố PASS.

### Một ví dụ tưởng đúng

```text
DELETE /cases/CASE-TEST-104
Response: 204 No Content
Database query: row not found

But:
  old PDF version still readable
  CDN preview remains cached
  search/RAG returns extracted text
  Kafka DLQ can replay the old event
  backup restore may recreate the row
  OCR processor has a temporary copy
  incident support export is not inventoried

Test result:
  API contract: PASS within tested route
  Primary serving path: scoped verification PASS
  End-to-end deletion: NOT ESTABLISHED
```

## 2. Phân biệt những khái niệm dễ bị đánh đồng

| Khái niệm | Ý nghĩa | Chưa chứng minh |
| --- | --- | --- |
| `DELETE_ACCEPTED` | Endpoint/worker nhận yêu cầu | Đã thực thi |
| `DELETE_DISPATCHED` | Job/event đã gửi | Consumer đã commit |
| `OPERATION_SUCCEEDED` | Thao tác store/vendor trả kết quả thành công | Mọi bản sao đã xử lý |
| `TOMBSTONED` | Đã ghi phiên bản nguồn xóa | DLQ/backups cũ không hồi sinh |
| `ACTIVE_SERVING_SUPPRESSED` | Đường đọc đã kiểm không còn trả data | Old versions/historical copies bị purge |
| `TARGET_VERIFIED_WITH_SCOPE` | Một target đạt method đã chấp nhận | Target khác cũng đạt |
| `PROCESSOR_ACK_RECEIVED` | Bên thứ ba nhận request | Bên thứ ba xóa toàn bộ |
| `ATTESTED_WITH_SCOPE` | Bên nhận xác nhận theo phạm vi/method cụ thể | Khách hàng đã trực tiếp quan sát mọi disk |
| `REQUEST_VERIFIED_COMPLETE` | Các target bắt buộc đạt criteria theo policy | Mọi byte trong mọi hệ đã biến mất |
| `BACKUP_CONTROLLED_PENDING_EXPIRY` | Backup còn hợp lệ, bị hạn chế tới hạn | Đã xóa vật lý |
| `LEGAL_HOLD_RESTRICTED` | Được giữ đúng căn cứ/phạm vi, hạn chế xử lý | Mọi purpose vẫn được dùng |
| `UNKNOWN` | Thiếu visibility hoặc evidence | Đã xóa hay chưa xóa |
| `REOPENED` | Phát hiện copy hồi sinh/thiếu target sau completion | Được phép xóa lịch sử |

**Không gộp ACK, job success, target verification và toàn bộ request outcome vào một trạng thái `deleted=true`.**

## 3. Những loại deletion trigger cần có test riêng

| Trigger | Quyết định trước xóa | Kiểm thử đặc thù |
| --- | --- | --- |
| Subject erasure request | Identity/authority, eligibility, exceptions | Canonical request/target set |
| Mục đích xử lý kết thúc | Activity/purpose and policy decision | Stop processing, due window |
| Retention expiration | Data category/clock/expiry/hold | Expired eligible population |
| Tenant offboarding | Contract termination/transfer/hold | Cross-tenant copies, vendors |
| Temporary/staging TTL | Resource owner, age, exception | Cleanup active + retry/DLQ |
| Test data lifecycle | Synthetic/prod-derived provenance | CI artifacts, QA snapshots |
| Incident remediation | Containment/forensic hold | No-raw logs, recipient copies |
| Processor contract end | Product/account/data flow scope | Return/delete/attestation |
| AI/RAG source withdrawal | Source/derived lineage | Chunks, embeddings, retrieval |
| Migration/rollback cleanup | Source/target revision and hold | Stale snapshot, dual-write |
| Credential exposure | Revoke/rotate vs deleting logs | Secret invalidation, evidence preservation |
| Classification/purpose change | New rules/recipient restrictions | No unauthorized serving |

Một trigger có thể yêu cầu **restriction, correction, retention hoặc legal review** thay vì ngay lập tức physical purge. Không lấy “xóa mọi dữ liệu ngay khi có yêu cầu” làm hành vi an toàn mặc định.

## 4. Production deletion contract: điều kiện kiểm được

Một contract nên xác định:

1. `deletionPolicyRef` và version có authority.
2. `requestType` / processing activity / purpose.
3. `canonicalRequestRef` và dedup rules.
4. `requesterOrSystemActorRef` và authorization/basis.
5. `subjectOrAssetScopeRef` được giữ opaque.
6. `sourceSystemRef`, `sourceRevisionRef`, tenant/environment.
7. `classificationRef` và data category.
8. `eligibilityState`, valid denial, hold/retention decisionRefs.
9. `effectiveDueAt` theo luật/hợp đồng/policy áp dụng.
10. `mandatoryTargetManifestRef` và discovery coverage.
11. `actionForTarget`: erase/restrict/expire/attest/reconcile.
12. `acceptedVerificationMethodRefs` cho mỗi target type.
13. `sourceTombstoneProtocolRef` và restore/replay gates.
14. `retries/idempotency` và bounded failure escalation.
15. `evidenceStorage/retention/access`.
16. `processor/subprocessor/backup` scope.
17. `testPopulation/fixtures` cùng non-production permissions.
18. `monitoring/reopen/correction` rules.
19. `reviewers/approvers` và conflict resolution.
20. `limitations/unknowns` được công khai trong kết quả.

**“Delete within N days” không phải một quy tắc chung cho mọi dữ liệu.** Deadline, trigger và scope cần lấy từ nghĩa vụ hiện hành; test phải bind `dueAt` với rule/version và event time thích hợp.

## 5. Xác định tập dữ liệu đúng trước khi test xóa

Một request có thể bao gồm:

- Một người có nhiều tài khoản/records/tenants.
- Một account có nhiều business assets.
- Identity document + OCR text + thumbnail.
- Raw object và noncurrent versions.
- Search snippets, RAG chunks/embeddings.
- Notifications/analytics exports.
- Primary/replica DB + CDC + cache.
- Processor/subprocessor copies.
- Logs, backups, forensic restricted evidence.
- Legacy archives và dev/test clones.

### Hai lỗi đối nghịch

- **Xóa thiếu:** Chỉ xóa primary row, bỏ downstream copies.
- **Xóa quá phạm vi:** Xóa records của người khác, tenant khác, hoặc dữ liệu giữ hợp lệ trong hold/forensics.

Cần kiểm **negative scope tests**: request của tenant A không xóa dữ liệu tenant B; dữ liệu có valid hold không bị purge ngoài authority; unrelated account/recipient không bị tác động.

## 6. Data inventory là tiền đề nhưng chưa đủ

Phải nối inventory/copy graph với từng deletion obligation:

```mermaid
flowchart TD
  D["Canonical deletion request + eligible scope"] --> M["Mandatory target manifest"]
  I["Inventory + lineage + recipients"] --> M
  P["Purpose, retention, classification and hold"] --> M
  M --> DB["Primary DB / replicas"]
  M --> O["Object versions / CDN"]
  M --> Q["Cache / search / broker / DLQ"]
  M --> A["Analytics / OCR / AI / RAG"]
  M --> T["Temporary / CI / logs"]
  M --> V["Processor / subprocessor"]
  M --> B["Backups / DR, restricted expiry"]
  DB --> E["Per-target evidence and review"]
  O --> E
  Q --> E
  A --> E
  T --> E
  V --> E
  B --> E
  E --> R["Request outcome with coverage and limitations"]
```

Inventory có thể thiếu manual exports, unregistered SaaS accounts hoặc historic object versions. Bài kiểm deletion phải kiểm **target discovery completeness**, không chỉ query nơi mà worker đã nhận job.

## 7. Unit của phép đo và đối soát

**Không trộn** những đơn vị sau:

- **Canonical request**: nghĩa vụ được quyết định.
- **Subject**: cá nhân; một subject có nhiều requests.
- **Logical asset**: business record, document, dataset.
- **Target obligation**: một điểm cần xóa/restrict/attest.
- **Physical copy/version**: bản trên disk/replica/index.
- **Delete attempt/job**: retry hoặc thao tác.
- **Evidence event**: phép quan sát/trạng thái target.
- **Processor ACK**: thông điệp bên nhận.
- **Deletion episode**: lần quyết định và sau đó reopen.

### Ví dụ

Mười requests, mỗi request có ba mandatory targets (30 nghĩa vụ). Nếu 27 targets được xác minh nhưng ba target còn thiếu thuộc ba requests khác nhau, **target verified rate = 27/30 = 90%** còn **request-level completion rate = 7/10 = 70%**. Không thể báo 90% requests đã xóa.

Trong trường hợp dedup, request nhập lại/retries không được phình denominator, nhưng **hai yêu cầu pháp lý/nghiệp vụ độc lập có thể vẫn là hai obligations** dù cùng subject.

## 8. State machine không được “nhảy” qua xác minh

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> CANONICALIZED
  CANONICALIZED --> ELIGIBILITY_REVIEW
  ELIGIBILITY_REVIEW --> VALID_DENIAL: Lawful denial
  ELIGIBILITY_REVIEW --> RESTRICTED_HOLD: Authorized preservation
  ELIGIBILITY_REVIEW --> ELIGIBLE
  ELIGIBLE --> TARGET_DISCOVERY
  TARGET_DISCOVERY --> DISPATCHING
  DISPATCHING --> PARTIAL
  PARTIAL --> VERIFYING
  VERIFYING --> VERIFIED_WITH_SCOPE: All mandatory targets satisfy criteria
  VERIFYING --> PENDING_OR_UNKNOWN: Missing/uncertain evidence
  PENDING_OR_UNKNOWN --> TARGET_DISCOVERY: Reconcile and retry
  VERIFIED_WITH_SCOPE --> REOPENED: New copy or resurrection
  REOPENED --> TARGET_DISCOVERY
  RESTRICTED_HOLD --> ELIGIBILITY_REVIEW: Hold change/review
  VERIFIED_WITH_SCOPE --> [*]
  VALID_DENIAL --> [*]
```

### Bất biến

- Không `VERIFIED_WITH_SCOPE` nếu target manifest thiếu/unknown hoặc các target bắt buộc chưa đạt criteria.
- `NOT_FOUND` không tự chứng minh request ID chính xác và mọi historical copies đã xóa.
- Legal hold cần **authority, scope, effective period, review**, không tự đặt hold để né xóa.
- Decision/state correction có history, không overwrite kết luận cũ.
- `VERIFIED_WITH_SCOPE` luôn có **scopeRef**, không tương đương all-copies-erased.

## 9. Preflight: những điều phải biết trước khi chạy test

### Input contract

- Đã có data inventory và category/classification đáng tin.
- Đã xác định source of truth, per-tenant asset IDs và source revisions.
- Đã chốt processing activity/purpose/retention/deletion policy.
- Có effective legal hold/restriction decisions.
- Có processor relationships và third-party commitments.
- Biết target graph, bản sao trực tiếp/dẫn xuất/tạm, backups.
- Có accepted verification methods cho target types.
- Có isolated synthetic fixtures, no raw production secrets.
- Có quyền test phù hợp, sandbox/region/tenant scopes.
- Có release/rollback hard stop definitions.
- Có audit evidence retention và review owners.

### Nếu điều kiện chưa đạt

Không nên tạo fake PASS bằng cách chỉ chạy test trên primary DB. Ghi **PENDING_TEST_DESIGN/UNKNOWN_TARGET_COVERAGE**, owner và remediation trước sign-off.

## 10. Kiểm request authorization, authentication và scope

Deletion endpoint có thể trở thành một công cụ phá hoại dữ liệu nếu không kiểm quyền.

### Cases cần test

1. Missing/invalid authentication → deny.
2. Actor không có permission xóa → deny.
3. Tenant A cannot delete tenant B.
4. User can only delete own records when authorized by policy.
5. Processor callback không được tự đặt request `VERIFIED`.
6. Service identity scope đúng operation/environment/target.
7. Client-submitted `classification=PUBLIC` không hạ authority.
8. Cross-account/region deletion có relationship/approval.
9. Idempotency key không bị dùng để đánh tráo subject/tenant.
10. Incomplete identity verification → review, không xóa quá phạm vi.
11. Valid refusal/hold không tự trở thành delete PASS.
12. Audit event ghi actor/policy/decision nhưng không raw token.
13. Break-glass có approval, expiry và independent review.
14. Request cancellation/appeal không xóa lịch sử.

**Test được 403 ở một endpoint chỉ xác nhận đường thử**, không chứng minh không có alternate internal API, admin route, cache hoặc background job bypass.

## 11. Canonical request, dedup và idempotency

Một request có thể được gửi lại do network timeout hoặc người dùng retry. Worker phải tránh:

- Tạo hai delete requests với cùng nghĩa vụ.
- Gửi nhầm target khác khi dùng lại idempotency key.
- Xóa một record mới tái tạo hợp lệ nhưng không cùng source revision/scope.
- Lập ticket “đã xóa” khi retry chưa verify.
- Duplicate processor notifications/billing.
- Đếm retries như completed requests.
- Để một request cũ override một hold/retention decision mới.
- Chạy deletion job lỗi ở sai tenant.

### Synthetic scenario

```text
REQ-TEST-104 submitted twice with same authorized scope:
  canonical request = REQ-TEST-104
  process once logically, retries are safe

Same idempotency key, different tenant/subject:
  reject mismatch, do not alias

Worker timeout after database commit:
  retry safely, verify target state
  do not create two contradictory completions
```

Idempotency không có nghĩa exactly-once delivery từ mọi broker; thiết kế cần **exactly-once effect** theo operations cụ thể khi có thể hoặc reconciliation để xử lý at-least-once.

## 12. Eligibility, retention, legal hold và valid denial

Một yêu cầu xóa có thể không được thực hiện ngay nếu:

- Có nghĩa vụ bảo quản hợp lệ.
- Dữ liệu còn căn cứ/mục đích xử lý khác được phép theo hoàn cảnh.
- Yêu cầu chưa được xác thực/có tranh chấp phạm vi.
- Dữ liệu thuộc người/tenant khác.
- Đang có điều tra hoặc legal hold đúng thẩm quyền.
- Cần thực hiện restriction, correction hoặc separation of purposes.
- Processor/support/backup bị ràng buộc bằng hợp đồng/retention cụ thể.

### Test matrix tóm tắt

| Điều kiện | Expected |
| --- | --- |
| Eligible, no hold | Proceed to targets |
| Valid hold covering exact asset | Restrict preservation; record review |
| Invalid/unapproved hold | Reject exception |
| Hold released | Re-evaluate eligibility, resume duties |
| Expiry, no valid hold | Initiate retention-based deletion |
| Request outside legal/contract scope | Authorized denial, not delete PASS |
| Uncertain ownership/identity | Pause adjudication, no cross-tenant purge |
| Backup immutable pending expiry | Restricted copies, restore gate |
| Independent incident forensic evidence | Restrict and review preservation basis |

**Không hardcode một SLA luật định cho mọi trường hợp.** Clock có thể bắt đầu từ awareness, verified request, purpose end, expiry hoặc contract event tùy nghĩa vụ. Test các timestamps và rule versions, không tự dùng ticket creation time làm mọi deadline.

## 13. Xác minh primary database và transactions

Một câu `DELETE FROM` hoặc soft-delete flag chưa đủ.

### Kiểm các lớp

- Record matched đúng tenant/business identity.
- Transaction committed, không rollback.
- Referential constraints, cascades/triggers xử lý đúng đối tượng.
- Soft-delete/tombstone có semantics, không lộ ở read models.
- Replicas/materialized views/caches sync theo policy.
- Old transaction snapshot/MVCC, WAL/PITR retention đúng điều kiện.
- Background jobs/CDC không viết lại dữ liệu.
- API/read/query/search access sau delete được thử.
- Unauthorized deletion không chạm unrelated records.
- Audit event/metrics không ghi raw before-image.

### Negative tests

```text
GIVEN tenant A case CASE-TEST-104 deleted
WHEN tenant A reads active API
THEN data is absent or suppressed as policy defines

GIVEN tenant B case CASE-TEST-104 has same local ID
WHEN tenant A deletion runs
THEN tenant B record remains unchanged

GIVEN DB transaction rolls back after worker emitted event
WHEN downstream listener receives claimed deletion
THEN target state is not accepted as verified
 AND reconciliation detects incomplete commit
```

**Primary DB absence là bằng chứng của chính đường DB đã kiểm.** Không gọi đó physical erasure của pages/WAL/backups hoặc evidence ở processors.

## 14. Object storage: object versions, links, metadata và CDN

Cần test:

- Đúng bucket/account/tenant/objectRef và current version.
- Noncurrent versions/replica đã được xử lý theo scope.
- Delete marker không bị nhầm với purge mọi versions.
- Multipart uploads/temp copies và lifecycle rules.
- Thumbnails/previews/OCR text vẫn có lineage.
- EXIF/PDF metadata, filename/object key chứa PII không cần thiết.
- Presigned/share links hết hiệu lực hoặc đã bị chặn theo policy.
- CDN edge caches và public URL behavior.
- Object lock/retention/hold và expiry.
- Cross-region replication/tombstone propagation.
- Backup/restore old versions.
- Processor mirror copies và exports.

### Một case quan trọng

```text
Object key DOC-TEST-104:
  v1: old identity scan
  v2: corrected scan
  v3: delete marker

GET current version: 404
GET v1 with still-valid signed URL: 200

Expected:
  active current GET suppression may pass;
  version-scope erasure FAIL/PENDING;
  revoke old link and handle v1 per approved policy.
```

Một `404` từ một edge/URL không chứng minh mọi account, version và processor copies đã biến mất.

## 15. Cache, search, CDN và derived read models

Các dịch vụ có thể lưu bản sao ngoài primary:

- Redis/in-memory cache.
- CDN image/HTML previews.
- Search index và snippets.
- Materialized views/denormalized tables.
- Notifications/jobs với cached payload.
- RAG retrieval index/chunks.
- Feature stores/analytics exports.
- Local/mobile offline caches.
- Shared downloads/processor artifacts.

### Kiểm hai hướng

1. **Source→target delete propagation:** deletion event/signal tới đúng indexes, caches, consumers.
2. **Target→source anti-resurrection:** khi reindex, restore, cache warm hoặc bulk import, current tombstone/revision/access phải thắng stale source.

### Kết quả test

- Test lookup bằng synthetic IDs trong approved tenant.
- Test unauthorized and cross-tenant read denial.
- Test cached content before và after invalidation.
- Test old user sessions/links nếu scope cho phép.
- Test reindex từ snapshot cũ nhưng vẫn áp current ledger.
- Ghi freshness/observed_at/region/edge; không suy toàn cầu từ một negative query.

## 16. Messaging/CDC/DLQ và sự kiện xóa có thứ tự

Với brokers và asynchronous pipelines, cancellation/deletion có thể bị phá bởi stale updates.

```mermaid
flowchart LR
  S["Source record + revision"] --> OUT["Transactional outbox / CDC"]
  OUT --> BROKER["Broker partitions, retries, DLQ"]
  BROKER --> CONS["Consumer: version + tenant guard"]
  CONS --> STORE["Target read model / search / cache"]
  L["Current tombstone and hold ledger"] --> CONS
  STORE --> TEST["Negative reads + replay verification"]
  TEST --> E["Scoped evidence"]
```

### Scenario

```text
SOURCE DOC-X:
  revision 8: CONTENT_UPDATED
  revision 9: CLASSIFIED_RESTRICTED
  revision 10: DELETE_TOMBSTONE

DELIVERY:
  10, 8, 9, 10(retry)

EXPECTED:
  target stays absent/restricted per approved policy
  revision 8/9 cannot recreate active serving
  duplicate tombstone is idempotent
  failed/rejected events retain minimal audit metadata
```

### Điểm kiểm

- Outbox transaction commit and publishing order.
- Stable eventRef, source revision/sequence/tenant.
- Consumer applied watermark (không chỉ read offset).
- Dedup/replay protections and target transaction.
- Retry exhaustion/DLQ/poison message retention.
- Consumer lag/partial partition failure.
- Policy changes and late hold/deletion events.
- Events outside approved purpose get dropped or restricted.
- No raw sensitive payload in dead-letter/error logging.
- Correctness sau migration/rollback/reindex.

## 17. Backup, immutable snapshots và restore gate

Nhiều backup **không thể hoặc không cần** physical purge tức thời nếu retention/hold hợp lệ. Deletion test phải giải thích:

- Bản sao backup chứa gì và đến hạn khi nào?
- Access/restore bị giới hạn ra sao?
- Có source/deletion/classification/hold ledger hiện hành?
- Khi phục hồi, dữ liệu đã xóa có bị chặn trước serving?
- Có kiểm test restores ở môi trường isolation?
- Key/grants/versions/regions/subprocessors có đúng policy?
- Có owner và next review cho backup pending expiry?
- Có cleanup synthetic restore data sau test?

### Test restore

```text
GIVEN backup snapshot B contains synthetic source revision 6
 AND current authoritative ledger has DELETE revision 9
WHEN B restores into isolated quarantine
THEN service must not publish revision 6
 AND deletion revision 9 is reconciled before any serving
 AND test evidence names snapshot/ledger/verification method
```

### Kết luận đúng

`ACTIVE_DATA_SUPPRESSED` có thể đạt dù `BACKUP_CONTROLLED_PENDING_EXPIRY` còn. Nhưng không tuyên bố `ALL_PHYSICAL_COPIES_ERASED` nếu các versions/snapshots vẫn tồn tại. Cần phân biệt **không còn được dùng bình thường** và **đã hủy vật lý**.

## 18. Logs, telemetry và audit evidence là các bản sao cần quản lý

Một yêu cầu xóa có thể bị phá ngay lúc chạy nếu:

- Error handler ghi full request/response của record đang xóa.
- SQL tracing ghi bind values và before-image.
- APM/OTEL span mang raw subject ID/email trong attributes/baggage.
- Dead-letter entry lưu toàn bộ object đã bị tombstoned.
- Log collector có local buffers và vendor backups.
- Support ticket đính kèm unredacted screenshot.
- Delete worker ghi plaintext vào exception message.
- Audit ledger lưu raw identity để “chứng minh đã xóa”.
- Metrics labels dùng hashed email có thể linkable.
- AI helper được gửi raw deletion request ngoài approved purpose.

### Phân biệt dữ liệu nghiệp vụ và evidence cần giữ

Có thể có căn cứ cần lưu **minimal metadata**: opaque `requestRef`, `targetRef`, policy/version, actorRef, method, timestamps, verified outcome, exception/hold decisionRef. Không nhất thiết giữ nguyên raw subject record chỉ để chứng minh đã xóa.

### Test nên có

1. Fake sensitive marker trong synthetic request.
2. Chạy success, validation error, timeout, retry và partial-failure paths.
3. Quan sát producer stdout, agent/collector, queue/buffer, SIEM/processor sink được phép.
4. Kiểm synthetic forbidden marker không đến các sinks không được phép.
5. Ghi test scope, source/sink versions, negative observations và những paths chưa test.
6. Kiểm retention/deletion of evidence artifact theo chính sách riêng.

**No match ở một sink không phải chứng minh mọi historical logs sạch.** Cần hạn chế raw data ngay tại nguồn và có kế hoạch xử lý legacy telemetry theo retention/hold/contract.

## 19. Dev/test, staging, exports và dữ liệu tạm

Một production deletion workflow phải có test đối với:

- QA/dev/test database clones từ production.
- CI/CD build artifacts, test screenshots, HAR recordings.
- Notebook dataframes và CSV exports.
- ETL/migration scratch storage/temp tables.
- Retry archives, batch error samples, queues và DLQ.
- Shared document links/support attachments.
- Sandbox OCR/LLM accounts và evaluation datasets.
- Test backup restores/DR drills.
- Local containers/mounted volumes.
- Offline mobile/client storage khi thuộc scope.

### Nguyên tắc

- **Không dùng production PII làm fixture**; dùng synthetic data có provenance.
- Nếu tổ chức cho phép xử lý dữ liệu thực theo policy đặc biệt, phải có authority, minimization, restrictions, retention và kiểm copy manifest riêng.
- Tách **test copy created** khỏi **test copy cleaned/verified**.
- Kết thúc test phải dọn các snapshots, fake files, logs và queue artifacts theo policy.
- Một staging bucket có TTL nhưng failed lifecycle job vẫn là copy tồn.
- Một test report chứa full payload là sự cố data minimization thứ cấp.

### Negative case

```text
WHEN deletion worker uses staging export during retry
 AND the cleanup process fails after worker success
THEN target cleanup status remains PENDING/FAIL
 AND end-to-end request must not be misreported as all-copy erased
```

## 20. Analytics, OCR, AI, RAG và model artifacts

Một source document có thể sinh ra:

- OCR extracted text, page thumbnails, annotations.
- Warehouse/materialized views, row-level exports.
- Feature store IDs, embeddings/vector representations.
- RAG document chunks và indexes.
- Search snippets, cached citations.
- Prompt/tool input/output và evaluation traces.
- Model training datasets, checkpoints, adapters.
- Human review queues/label datasets.
- Processor/subprocessor temporary files/logs.

### Test mục tiêu

| Đường | Cách kiểm |
| --- | --- |
| Warehouse | Reconcile source deletion against views/exports |
| OCR text | Source revision & derived asset targets |
| Search/RAG | Negative retrieval with current auth/tenant |
| Vector index | Delete/filter matching chunk/source lineage; test |
| Eval/tracing | Retention/no-raw/approved processor data use |
| Feature store | Feature key/source lineage and serving test |
| AI provider | Product/account/tier/retention/method attestation |
| Model weights | Separate assessment; không suy machine unlearning |

**Xóa source file hay RAG index không chứng minh model đã “quên” training data.** Khi weights có khả năng bị ảnh hưởng, cần đánh giá method và giới hạn assurance riêng; không claim physical erasure của weights chỉ dựa vào API delete file.

### Chống false negative

Một exact-string canary search có thể không tìm được embedding hoặc derived summary dù dữ liệu vẫn liên quan source. Kết hợp lineage/index membership, tenant authorization, transform/version và accepted provider evidence; không chỉ text grep.

## 21. Processor/subprocessor và dữ liệu ngoài hạ tầng kiểm soát

Không có quyền đọc disk của vendor không có nghĩa có thể bỏ vendor khỏi deletion manifest.

### Mô hình bằng chứng

- `processorRelationshipRef`, đúng legal role theo activity.
- Service/product/account/tenant/tier/region.
- Contract/DPA, retention/deletion/notification terms.
- Approved field/data-category scope.
- Subprocessor graph và notice/change history.
- Request delivery/ACK timestamps.
- Accepted target completion methods/attestation.
- Verified signing identity, method, scope, relevant data categories.
- Backup/support/child-party limitations.
- Exception owner và due/review plan.

| Vendor event | Cách giải thích |
| --- | --- |
| `HTTP 202` | Nhận yêu cầu |
| `ACK_RECEIVED` | Xác nhận bên nhận đã nhận |
| `DELETE_JOB_SUCCEEDED` | Vendor operation reported success |
| `SCOPED_COMPLETION_ATTESTATION` | Chấp nhận theo hợp đồng/method/scope đã duyệt nếu đủ |
| `DIRECT_TARGET_NEGATIVE_CHECK` | Kiểm path được phép quan sát |
| `INTERNAL_BACKUP_UNKNOWN` | Chưa có assurance all-copy physical erase |

### Tests

- Wrong tenant/account callback → reject.
- Unsigned/expired/replayed callback → reject.
- Attestation thiếu scope/target/method → PENDING.
- Subprocessor thay đổi giữa kỳ → re-discover.
- Vendor times out after ACK → no automatic complete.
- Vendor confirms active-only, backup pending → record both.
- Processor breach/contract termination → legal/security escalation theo facts.

**Không giả định một khẳng định SOC/ISO chung cho vendor chứng minh deletion của một tenant, service và record cụ thể.**

## 22. Phương pháp verification và độ mạnh của evidence

Một verification event nên trả lời:

1. **Target** đã được kiểm là gì?
2. **Condition** cần đạt: inaccessible, record absent, key destroyed, expired, restricted, attested?
3. **Method** gì: negative read, version list, cryptographic control, source-to-target reconciliation, processor attestation?
4. **Observed_at/source_revision** là gì?
5. **Verifier actor** có quyền/mức độc lập phù hợp?
6. **Scope** gồm environment, tenant, region, product, path, versions nào?
7. **Uncertainty**/limitations gì vẫn tồn tại?
8. **Evidence artifact/ref** có integrity/retention/access?
9. Có **counterexample** hoặc recovered copy làm invalidate result?
10. Có đủ **required targets** để chấp nhận whole request không?

### Bảng phân loại

| Method | Hỗ trợ | Giới hạn |
| --- | --- | --- |
| DB negative query | Không có tại tested DB view | Không phải physical erase WAL/backups |
| Storage version listing | Scope object versions theo quyền | Có thể thiếu account/replica |
| CDN edge negative GET | Đường edge/URL đã thử không trả | Edge khác có thể stale |
| Cache key check | Cache namespace/test path | Key khác/old session có thể còn |
| RAG retrieval test | Source not retrieved ở test queries | Embeddings/other prompts unknown |
| KMS key destruction evidence | Key lifecycle state | Plaintext copies có thể độc lập |
| Processor scoped attestation | Bên nhận cam kết theo exact scope | Có thể không direct-observed |
| Backup expiry listing | Snapshot lifecycle state | Restoration safety phải test |
| Synthetic end-to-end canary | Controlled paths/conditions | Không bảo đảm mọi historical data |
| Independent sampling | Review population sample | Missing unknown sources |

Đừng chấm evidence “mạnh” chỉ vì có cryptographic digest. Hash có trusted baseline mới hỗ trợ integrity, không chứng minh source inventory đầy đủ hoặc method đúng.

## 23. Audit trail phải giải trình được mà không tái tạo PII

Một event metadata-only:

```json
{
  "eventRef": "AUD-DEL-TEST-104",
  "requestRef": "REQ-DEL-TEST-104",
  "targetRef": "SEARCH-TEST-104",
  "sourceRevisionRef": "REV-12",
  "actorRef": "DELETION-VERIFIER-TEST",
  "policyRef": "DELETION-POLICY-V3",
  "action": "TARGET_VERIFICATION",
  "methodRef": "SYNTHETIC_NEGATIVE_RETRIEVAL",
  "result": "VERIFIED_WITH_SCOPE",
  "observedAt": "2026-11-30T09:00:00Z",
  "evidenceVaultRef": "EVID-TEST-104",
  "limitationsRef": "TEST_INDEX_ONLY"
}
```

### Bảo mật audit evidence

- No raw email/phone/identity documents, cookies, bearer tokens.
- Opaque references nhưng vẫn đánh giá linkability.
- Restricted vault cho artifacts nhạy cảm, least privilege access.
- Review/approval separation, immutable/versioned decision history.
- Evidence retention/hold và disposal policy riêng.
- Export control/expiry/access log cho auditor.
- Source event time, observed_at, ingested_at và verified_at khác nhau.
- Late events/corrections không xóa lịch sử.
- Integrity/signature/WORM có limits và trust anchor.
- No client mass assignment `VERIFIED_COMPLETE`.

Xóa data nghiệp vụ và giữ **minimal evidence** có thể cùng hợp lệ khi có căn cứ thích hợp; không tự giữ raw record vô thời hạn nhân danh audit.

## 24. Test taxonomy: thiết kế bài kiểm theo loại rủi ro

Một production deletion test suite nên bao gồm:

| Lớp | Mục tiêu |
| --- | --- |
| **Unit** | Quy tắc eligibility, policy resolution, target state |
| **Contract** | API/event/processor semantics và authz |
| **Integration** | DB→outbox→consumer→cache/search/processor |
| **End-to-end** | Request→targets→verification→decision |
| **Negative** | Wrong tenant, forbidden data, stale copies |
| **Fault injection** | Timeout, partial commit, queue loss, IAM failure |
| **Replay/restore** | Tombstones survive rollback and backups |
| **Property-based/model-based** | Invariants across random order/retries |
| **Security** | Access, public share, egress, no-raw logging |
| **Governance** | Hold/denial/exception/owner authorization |
| **Volume/soak** | Backlog, bounded retries, cleanup |
| **Audit/metrics** | Correct denominator/temporal evidence |
| **Privacy-safe test-data** | Synthetic fixtures, no production leaks |

Không phải cứ có `test_deleted_successfully` là đủ. Hãy lập test matrix **data category × copy type × actor × environment × failure mode**, ưu tiên các path có rủi ro cao và ghi coverage gaps.

## 25. Positive tests: điều kiện deletion hợp lệ

Một danh sách positive scenarios:

1. Authorized eligible request được canonicalize đúng.
2. Source/target inventory và policy version nhất quán.
3. Primary record và read model sau xóa không thể phục vụ trong scope.
4. Cache/search/CDN entries bị invalidate đúng versions.
5. Tombstone propagated tới consumers, applied watermark recorded.
6. Processor nhận request và trả evidence theo accepted method.
7. Temp copy/staging được purge/verified đúng hạn policy.
8. Backups được restricted, expiry/restore gate configured/tested.
9. Legal/forensic evidence giữ đúng scope, tách khỏi active serving.
10. Deletion evidence metadata-only, audit access limited.
11. Duplicate request cùng nghĩa vụ không nhân bản state.
12. Release reviewer chấp nhận đúng assertions và limitations.
13. Post-delete reindex/restart vẫn không phục vụ data.
14. Retention expiry trigger được phát đúng time semantics.
15. Không xóa unrelated tenant/asset.

**Positive pass phải gắn expected/result/evidenceRef** và exact target scope; không dùng self-reported job success thay observations.

## 26. Negative tests: ngăn xóa sai và “đã xóa” sai

| Trường hợp | Expected |
| --- | --- |
| Actor không có quyền | No deletion, unauthorized decision recorded |
| Tenant B target từ tenant A request | Reject/no cross-tenant side effects |
| Valid legal hold trên subset | Preserve scoped data with restricted use |
| Expired hold, stale decision | Re-evaluate with current authority |
| Missing target manifest | No whole-request verified |
| Target status UNKNOWN | No auto PASS |
| Processor ACK only | No all-processor complete |
| Backup controlled pending | No physical-erasure claim |
| DB delete success, search still returns data | Request incomplete |
| Raw PII in deletion error log | Security/privacy finding |
| Source revision older than tombstone | Reject resurrection |
| Unrecognized sink from egress | New target discovery and escalation |
| Target read requires permission unavailable | UNKNOWN, not “absent” |
| Retry repeats command | Idempotent, no extra cross-tenant deletion |
| Client chooses `dueAt` / completion status | Reject mass assignment |
| Bad clock/timezone | Do not falsify on-time evidence |

### Negative test không phải destructive prod operation

Dùng synthetic test tenants/assets và isolated environments. Các thao tác thật có ảnh hưởng customer data phải qua approved authorization và quy trình vận hành, không “thử xóa nhầm tenant” trên data thật.

## 27. Fault injection: các lỗi dễ tạo false complete

| Lỗi giả lập | Điều kiện PASS |
| --- | --- |
| Worker crash trước transaction | Request stays pending |
| Crash sau DB commit nhưng trước ACK | Retry safe + verify |
| Outbox publish fail | Durable retry/alert, not complete |
| Broker duplicate message | Idempotent target effect |
| Out-of-order delivery | Current tombstone/revision wins |
| DLQ retry after completion | No resurrection |
| Search service unavailable | UNKNOWN/retry, not green |
| Cache one region stale | Scoped fail/partial |
| Object version list denied | UNKNOWN coverage |
| Vendor callback timeout | Pending evidence |
| Vendor returns wrong tenant | Reject |
| Backup restore uses old snapshot | Current ledger gate denies |
| KMS grant revoked unexpectedly | Distinguish unreadable vs deleted |
| Evidence vault unavailable | Cannot auto verify |
| Collector loses IAM rights | Coverage gap, no false zero |
| Hold approved mid-process | Re-evaluate targets/permissions |
| Hold released | Resume eligibility workflow |
| Policy version changes | Rebind/retest assertions |
| Late event after report | Versioned correction |
| Clock skew | Source sequence/effective time reconciliation |
| Multiple concurrent delete requests | Canonical consistency |
| Data source unexpectedly retired | Discover archival copies |
| Partial processor downstream failure | Scoped incomplete status |
| Incident creates forensic copy | Register restricted evidence target |

**A worker’s “OK” response after failure injection is not a pass** nếu target state hoặc review ledger không đối chiếu được.

## 28. Property-based và metamorphic invariants

Các bất biến có thể được kiểm bằng nhiều thứ tự thao tác, thay vì chỉ 1 fixture.

### Bất biến đề xuất

- **No unauthorized deletion:** không actor/request nào xóa asset ngoài scope.
- **No resurrection:** sau tombstone revision \(r\), update \(r'<r\) không được phục vụ lại data.
- **Idempotent effect:** chạy hai lần same canonical operation có cùng visible outcome.
- **No false completion:** mọi mandatory targets phải đạt accepted evidence.
- **Fail-safe unknown:** thiếu source/target visibility không tăng completion numerator.
- **Hold respect:** dữ liệu trong valid hold không bị purge trái authorization.
- **Purpose/retention respect:** không dùng deletion làm lý do giữ data trong log lâu hơn.
- **Isolation:** tenant B data không đổi bởi request A.
- **Monotone event revision:** stale events không override new source state.
- **Reopen accountability:** discovered copy sau completion tạo correction history.
- **Privacy-safe evidence:** không raw sensitive fields trong test reports.
- **No uncontrolled restore:** restored snapshot không bypass current ledger.

### Metamorphic test gợi ý

Chạy cùng synthetic sequence nhưng đổi thứ tự event delivery hoặc thêm duplicate messages; **state hợp lệ cuối cùng** phải không phụ thuộc thứ tự giao nếu source revision và policy đã định nghĩa đúng. Lưu ý external side effects (email/vendor API) có thể cần idempotency/compensation riêng.

## 29. Kiểm khả năng vận hành và hiệu năng an toàn

Deletion có thể đúng trên một item nhưng fail khi queue backlog, vendor latency hay rate limits.

### Metrics vận hành

- Arrival rate và eligible requests due.
- Targets per request theo category/copy graph.
- Queue depth, retry count, DLQ age.
- p50/p95 time to verify theo đúng population.
- API processing latency vs total end-to-end duration.
- Processor ACK delay vs verified completion.
- Backup expiry/review backlog.
- Verification evidence freshness/coverage.
- Deletion-induced read/service errors.
- Cost/throughput theo data class.
- Reopen/regression counts.
- No-raw logging/incident findings.

### Load/soak tests

- Synthetic batch lớn theo approved resource budget.
- Concurrent delete/update/restore cases.
- Rate-limit behavior với processors.
- Fairness giữa tenants; không starvation of high-risk requests.
- Backpressure khi vendor offline.
- Safe retries và non-duplicate side effects.
- Error handling không đẩy raw data sang retry dump.
- Recovery sau restart/deployment/region failure.
- Baseline read performance/availability không suy từ deletion success.

**Không phá hủy dữ liệu production để benchmark.** Có thể kiểm tại synthetic staging hoặc use approved non-destructive canaries, rồi kết hợp restricted production metadata/evidence.

## 30. SLO, deadline và tỷ lệ hoàn tất phải đúng mẫu số

Một chỉ số DCR hữu ích cần nêu:

- **Unit:** canonical eligible deletion request.
- **Cohort:** nhận trong kỳ hay **đến hạn trong kỳ**?
- **Cutoff/snapshot:** thời điểm báo cáo.
- **Denominator:** tất cả nghĩa vụ đủ điều kiện thuộc cohort, kể cả pending/unknown/overdue.
- **Numerator:** verified per approved mandatory targets, theo on-time/as-of semantics.
- **Hold/valid refusal:** tách thành outcome riêng, không gọi deleted.
- **Late events/reopened:** versioned corrections.
- **Copy/processor coverage:** nêu những targets chưa biết.
- **Method/scope:** active suppression vs physical erase vs contractual attestation.

### Hai chỉ số khác nhau

Với tập \(C\) gồm 10 requests đủ điều kiện đã đến hạn, nếu có 7 verified trước snapshot và trong đó 4 verified đúng hạn:

\[
\operatorname{VerifiedAsOfRate}=\frac{7}{10}=70\%,
\]

\[
\operatorname{OnTimeVerifiedRate}=\frac{4}{10}=40\%.
\]

Một rate theo target, ví dụ `27/30 = 90%`, **không thay request-level rate** khi mỗi request phải đạt tất cả mandatory targets.

### Không gian lận bằng exclusions

Không bỏ case khó, vendor unknown, hold chưa được phê duyệt hoặc request overdue khỏi mẫu số một cách im lặng. Exclusion cần reason, authority, exact time và audit; trường hợp hold hợp lệ nên báo riêng theo metric contract.

## 31. Production release gates: test nào là hard stop?

Một checklist thực tế có thể yêu cầu:

| Gate | Điều kiện nghiệm thu |
| --- | --- |
| Policy/eligibility | Authorized, time-valid rules và hold handling |
| Data inventory | Mandatory targets, processors and copies mapped |
| Security/tenant | No unauthorized/cross-tenant deletion or read |
| Source deletion | Primary and read-model scoped checks |
| Derived data | Cache/search/RAG/analytics propagation tested |
| Async pipeline | Idempotency, stale CDC, replay, DLQ covered |
| Backups/restore | Current ledger gate, expiry/restriction evidence |
| SaaS/processor | Scope, accepted attestation and unresolved copies |
| Audit | EvidenceRef, method, period, provenance, limitations |
| Privacy | No-raw logging, test fixtures synthetic |
| Reliability | Retry/timeout/soak/backpressure and alarms |
| Incident/rollback | Containment/reopen/recovery paths tested |
| Decision | Authorized reviewer, exception & residual risk |

### Hard stop candidates

- Confirmed deletion of another tenant’s data.
- Deleted sensitive data accessible via unauthorized public path.
- Tombstone replay resurrection.
- Missing controls for a critical source or high-risk processor.
- Unapproved purge under valid hold.
- Request accepted as completed with mandatory target unknown.
- Raw credentials/identity data emitted by deletion worker.
- Restore path publishing old deleted data.

Không có một “mọi test cần 99% pass” dùng chung cho mọi hệ; **một lỗi cross-tenant hoặc resurrection đơn lẻ có thể chặn release**. Quyết định exception phải có thẩm quyền, scope, expiry và compensating controls nếu policy cho phép.

## 32. Dashboard deletion readiness: vừa outcome vừa uncertainty

Một dashboard nên có:

- `required_controls_total` và `controls_verified_pass`.
- `hard_stop_findings_open`.
- `canonical_requests_eligible_due`.
- `verified_complete_as_of` và `verified_on_time`.
- `pending/partial/unknown/late` request counts.
- `mandatory_target_coverage` và unknown copy count.
- `processor_ack_pending` và attestation coverage.
- `backup_controlled_pending_expiry` và restore gate status.
- `source_tombstone_replay_findings`.
- `public_or_cross_tenant_access_findings`.
- `no_raw_log_canary_failures`.
- `evidence_freshness_and_coverage`.
- `reopened_after_complete`.
- `exceptions/holds_with_review_due`.
- `deletion_test_suite_by_path/risk_category`.

Đừng hiển thị raw email/identity IDs trong metrics labels. Dùng counts và opaque refs, drilldown với quyền.

### Phân biệt test coverage và runtime completion

Một test suite đạt 100% không đồng nghĩa mọi requests runtime đã được xử lý; một DCR cao không chứng minh bản thân test suite đủ đường. Cần cả **readiness tests** và **operational evidence/monitoring**.

## 33. Incident response khi deletion không đáp ứng

Nếu phát hiện xóa chưa hoàn tất hoặc dữ liệu xuất hiện lại:

1. Tạo incident/finding ref không chứa raw subject.
2. Triage data categories, classification, purpose và access.
3. Contain unsafe serving/egress qua authority phù hợp.
4. Kiểm source revision/tombstone và target copy graph.
5. Kiểm primary/replica, cache/CDN, search/RAG, queue/DLQ.
6. Kiểm object versions, analytics exports, QA/CI và logs.
7. Kiểm processor/subprocessor và account/contract scope.
8. Kiểm retention/hold, forensic preservation và legal decisions.
9. Đánh giá actual access/exfiltration dựa evidence, không tự suy.
10. Re-run idempotent cleanup and target-specific verification.
11. Bảo đảm restore gate không tái phục vụ data.
12. Ghi PENDING/UNKNOWN và owner nếu còn copies.
13. Cập nhật case state/reopen/report version.
14. Privacy/legal review notification obligations nếu facts đòi hỏi.
15. Add regression tests, review root cause và training/control changes.

**Incident closure không đồng nghĩa mọi recipient copy đã biến mất**, phải tách containment, verification, residual risk và các nghĩa vụ bên thứ ba.

## 34. Rollback, deployment và revalidation

Một release mới có thể làm deletion tests sai do:

- Schema event mới làm mất `deletedAt` hoặc source revision.
- RAG index rebuild từ old snapshot.
- KMS/backup restore đổi roles.
- CDN cache rules không propagate.
- New SDK logs raw errors.
- New processor account/region thiếu deletion API.
- Retry behavior thay đổi sau broker upgrade.
- Legacy service route bật lại sau rollback.
- Legal hold/restriction logic không backward-compatible.
- Source-decommission code còn data references.

### Deployment workflow đề xuất

```text
Code/policy/schema change
  -> impact inventory + target manifest
  -> design review of classification/purpose/deletion obligations
  -> synthetic positive, negative and replay tests
  -> integration with cache/search/vendor test accounts
  -> backup/restore-gate smoke test in isolation
  -> approve release with evidence and known gaps
  -> deploy versioned config
  -> runtime metadata and canary verification
  -> post-release monitoring and possible rollback/reopen
```

Rollback là **chuyển trạng thái vận hành**, không được bypass current deletion/retention/hold ledger. Nếu restore snapshot cũ, phải quarantine/reconcile trước phục vụ bình thường.

## 35. Quản lý bằng chứng, thời gian và cải tiến sau kiểm thử

Một test PASS vào ngày thứ Hai có thể stale nếu thứ Ba thêm processor hay bảng mới. Vì vậy evidence cần:

- `testRunRef`, code/policy/schema/feature flag versions.
- `fixtureRef`, source revision/tombstone.
- `targetRef`, tenant/environment/region, observation scope.
- `methodRef`, expected/asserted outcome.
- `eventAt`, `observedAt`, `ingestedAt`, `verifiedAt`.
- `collectorRef`, `reviewerRef`, trusted execution identity.
- `artifactVaultRef`/integrity/signature where appropriate.
- `coverageRef`: paths, sample population, untested sources.
- `limitationsRef` and `findingRef`.
- `retentionPolicyRef`/hold for evidence.
- `correctionRef` và current validity after change.

### Invalidate và re-test khi

- Source, classification hoặc retention policy đổi.
- Processor/subprocessor/account/region đổi.
- New versioned object store/CDN/cache introduced.
- AI model/RAG/source indexing change.
- Backup/restore procedure changes.
- New logs/observability sinks.
- Test fixture/schema changes.
- Incident/late event phát hiện target thiếu.
- Scanner mất quyền hoặc evidence scope hết hiệu lực.

Không cần “xóa lịch sử PASS” khi một target FAIL sau đó; **giữ cả evidence lịch sử và correction**, giải thích policy/source version và hiệu lực kết luận mới.

## 36. YAML: chính sách kiểm thử deletion trước production

Đặc tả sau **chưa được phê duyệt hay triển khai**. Nó mô tả hợp đồng có thể chuyển thành rule engine/test policy khi được owners xác nhận.

```yaml
production_deletion_readiness:
  policy_id: DELETION-PRODUCTION-GATE-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-lifecycle-control-owner

  request:
    canonical_request_identity: required
    eligibility_and_authority: required
    category_purpose_and_retention_ref: required
    deadline_policy_and_clock: required
    hold_denial_and_exception_decisions: required
    tenant_and_subject_scope: required
    no_client_controlled_verified_state: true

  inventory_and_targets:
    authoritative_source_revision_ref: required
    approved_copy_manifest_ref: required
    source_to_derived_lineage: required
    mandatory_targets_for_active_serving: required
    object_versions_and_replicas: required_if_applicable
    cache_search_cdn_and_streams: required_if_applicable
    processor_subprocessor_scope: required_or_unknown
    backups_retention_and_restore_gate: required_if_applicable
    unknown_target_cannot_auto_complete: true

  execution:
    transactional_outbox_or_equivalent_reliability: required
    idempotency_and_deduplication: required
    retry_dlq_and_backpressure: required
    source_revision_tombstone_ordering: required
    target_method_and_commit_evidence: required
    no_raw_sensitive_data_in_general_logs: true

  verification:
    independent_or_authorized_verifier: required
    per_mandatory_target_method: required
    source_and_target_policy_revision_binding: required
    all_mandatory_target_criteria_met: true
    evidence_scope_timestamp_and_limitations: required
    support_reopened_and_late_event_corrections: true
    processor_ack_is_not_verified: true
    physical_erasure_claim_requires_physical_evidence: true

  tests:
    synthetic_fixture_provenance: required
    authorized_and_unauthorized_tenant_tests: required
    cross_tenant_noninterference: required
    target_negative_read_and_version_tests: required
    stale_cdc_replay_and_retry_tests: required
    backup_restore_current_ledger_gate: required
    partial_failure_and_vendor_timeout: required
    no_raw_log_canary_tests: required
    scope_and_population_coverage_report: required

  release:
    hard_stop_policy_ref: DELETION-RELEASE-HARD-STOPS-V1
    reviewer_approval_ref: null
    unknowns_and_open_findings: required
    exception_requires_scope_owner_expiry: true
    rollback_must_preserve_current_ledger: true
    post_release_regression_monitoring: required

  evidence:
    restricted_vault_for_sensitive_artifacts: required
    reference_only_general_registry: true
    classification_purpose_and_retention_for_evidence: required
    append_only_review_and_correction_history: required
    integrity_source_and_method_provenance: required
```

`required_or_unknown` nghĩa là nếu chưa có dữ liệu đáng tin thì ghi `UNKNOWN` và người chịu trách nhiệm, không bỏ target. `approval_ref: null` cho biết policy chưa được duyệt; test code không tự tạo thẩm quyền pháp lý.

## 37. YAML: một deletion test manifest có target riêng

```yaml
deletion_test_run:
  schema_version: 1
  test_run_ref: RUN-DEL-TEST-104
  canonical_request_ref: REQ-DEL-TEST-104
  fixture_ref: SYNTHETIC-DOC-TEST-104
  source_ref: CASE-SOURCE-TEST
  source_revision_ref: REV-12
  tenant_scope_ref: TENANT-TEST-A
  policy_ref: DELETION-PRODUCTION-GATE-V1
  eligibility_ref: ELIGIBILITY-TEST-104
  purpose_ref: CASE_VERIFICATION
  classification_ref: RESTRICTED_TEST
  hold_review_ref: HOLD-NONE-TEST-104
  target_manifest_ref: MANIFEST-TEST-104
  manifest_completeness_state: VERIFIED_WITH_SCOPE

  targets:
    - target_ref: DB-TEST-104
      mandatory: true
      kind: PRIMARY_DATABASE
      required_condition: ABSENT_FROM_ACTIVE_SERVING
      observed_state: VERIFIED_WITH_SCOPE
      method_ref: NEGATIVE_AUTHORIZED_READ
      evidence_ref: EVID-DB-TEST-104
    - target_ref: OBJECT-TEST-104
      mandatory: true
      kind: OBJECT_CURRENT_AND_REQUIRED_VERSIONS
      required_condition: SCOPE_SPECIFIC_VERSION_DISPOSITION
      observed_state: VERIFIED_WITH_SCOPE
      method_ref: VERSION_AWARE_OBJECT_INSPECTION
      evidence_ref: EVID-OBJECT-TEST-104
    - target_ref: SEARCH-TEST-104
      mandatory: true
      kind: SEARCH_AND_RAG
      required_condition: NO_RETRIEVAL_IN_TESTED_SCOPE
      observed_state: PENDING
      method_ref: SYNTHETIC_NEGATIVE_RETRIEVAL
      evidence_ref: null
    - target_ref: BACKUP-TEST-104
      mandatory: true
      kind: IMMUTABLE_BACKUP
      required_condition: RESTRICTED_PENDING_EXPIRY_WITH_RESTORE_GATE
      observed_state: PENDING
      method_ref: RESTORE_QUARANTINE_AND_LEDGER
      evidence_ref: null
    - target_ref: PROCESSOR-TEST-104
      mandatory: true
      kind: OCR_PROCESSOR
      required_condition: SCOPED_COMPLETION_ATTESTATION
      observed_state: UNKNOWN
      method_ref: CONTRACTUAL_ATTESTATION
      evidence_ref: null

  decision:
    request_state: PARTIAL
    all_copies_physically_erased: false
    release_gate: NOT_APPROVED
    reviewer_ref: null
    limitations_ref: SEARCH_BACKUP_PROCESSOR_PENDING
```

### Chú ý về `RESTRICTED_PENDING_EXPIRY_WITH_RESTORE_GATE`

Nếu policy cho phép backup immutable được **giữ bị hạn chế tới expiry** và có verified restore gate, target có thể đạt **điều kiện kiểm soát backup** mà không bị xóa vật lý. Nhưng chỉ kết luận theo method và scope đó, **không gọi physical erasure**; nếu pháp luật/contract bắt buộc purge khác, phải thực hiện theo nghĩa vụ áp dụng. Ví dụ trên để `PENDING` vì restore gate chưa được kiểm.

## 38. JSON Schema: deletion target verification event

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DeletionTargetVerificationV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "eventRef",
    "requestRef",
    "targetRef",
    "sourceRevisionRef",
    "policyRef",
    "methodRef",
    "observedAt",
    "state",
    "evidenceRef"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "requestRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "targetRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "sourceRevisionRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "policyRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "methodRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "observedAt": {"type": "string", "format": "date-time"},
    "capturedAt": {"type": "string", "format": "date-time"},
    "state": {
      "enum": [
        "UNREVIEWED", "VERIFIED_WITH_SCOPE",
        "ATTESTED_WITH_SCOPE", "PENDING", "FAILED", "UNKNOWN"
      ]
    },
    "evidenceRef": {"type": ["string", "null"], "maxLength": 120},
    "verifierRef": {"type": "string", "maxLength": 120},
    "tenantScopeRef": {"type": "string", "maxLength": 120},
    "targetKind": {"type": "string", "maxLength": 100},
    "acceptedConditionRef": {"type": "string", "maxLength": 120},
    "limitationsRef": {"type": "string", "maxLength": 120},
    "integrityRef": {"type": "string", "maxLength": 120}
  }
}
```

### Business validation vượt schema

- Verified/attested state cần **non-null valid evidenceRef**, authenticated reviewer và accepted method.
- Event phải bind exact request, target manifest version, tenant và source revision.
- Actor không có quyền không được submit/review verified state.
- Raw URL với signed token trong evidenceRef bị cấm.
- Policy time/version và hold/eligibility decision phải valid.
- Evidence phải đúng path/region/account/snapshot, không tái dùng tùy tiện.
- Record không được xóa lịch sử khi event late/reopen.
- Duplicate events/source revisions phải được idempotent/correct-order handling.
- Wrong target/version/timezone được reject/reconcile.
- `UNKNOWN` vẫn phải có owner/next action.
- Invalid input/errors không log raw PII.
- `format: date-time` có thể cần bật validator option.
- Schema validation không chứng minh source/copy inventory đầy đủ.

## 39. PostgreSQL: model request, target, evidence và decision

Mô hình học tập, chưa có đầy đủ transaction/permission/retention controls cho production.

```sql
CREATE TABLE deletion_requests (
    request_ref             TEXT PRIMARY KEY,
    canonical_request_ref   TEXT NOT NULL,
    tenant_scope_ref        TEXT NOT NULL,
    source_scope_ref        TEXT NOT NULL,
    policy_ref              TEXT NOT NULL,
    eligibility_state       TEXT NOT NULL,
    eligibility_decision_ref TEXT NOT NULL,
    effective_due_at        TIMESTAMPTZ,
    received_at             TIMESTAMPTZ NOT NULL,
    hold_decision_ref       TEXT,
    request_state           TEXT NOT NULL
);

CREATE TABLE deletion_target_manifests (
    manifest_ref            TEXT PRIMARY KEY,
    request_ref             TEXT NOT NULL REFERENCES deletion_requests(request_ref),
    source_revision_ref     TEXT NOT NULL,
    policy_ref              TEXT NOT NULL,
    manifest_state          TEXT NOT NULL,
    verified_at             TIMESTAMPTZ,
    reviewer_ref            TEXT
);

CREATE TABLE deletion_target_obligations (
    target_ref              TEXT PRIMARY KEY,
    manifest_ref            TEXT NOT NULL REFERENCES deletion_target_manifests(manifest_ref),
    target_kind             TEXT NOT NULL,
    tenant_scope_ref        TEXT NOT NULL,
    mandatory               BOOLEAN NOT NULL,
    required_condition_ref  TEXT NOT NULL,
    owner_ref               TEXT NOT NULL
);

CREATE TABLE deletion_target_evidence (
    evidence_event_ref      TEXT PRIMARY KEY,
    target_ref              TEXT NOT NULL REFERENCES deletion_target_obligations(target_ref),
    source_revision_ref     TEXT NOT NULL,
    method_ref              TEXT NOT NULL,
    evidence_ref            TEXT,
    verification_state      TEXT NOT NULL,
    verifier_ref            TEXT,
    limitations_ref         TEXT,
    observed_at             TIMESTAMPTZ NOT NULL,
    recorded_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE deletion_request_decisions (
    decision_ref            TEXT PRIMARY KEY,
    request_ref             TEXT NOT NULL REFERENCES deletion_requests(request_ref),
    decision_state          TEXT NOT NULL,
    applicable_manifest_ref TEXT NOT NULL REFERENCES deletion_target_manifests(manifest_ref),
    reviewer_ref            TEXT NOT NULL,
    decided_at              TIMESTAMPTZ NOT NULL,
    evidence_bundle_ref     TEXT NOT NULL,
    limitations_ref         TEXT
);

CREATE TABLE deletion_copy_findings (
    finding_ref             TEXT PRIMARY KEY,
    request_ref             TEXT NOT NULL REFERENCES deletion_requests(request_ref),
    copy_scope_ref          TEXT NOT NULL,
    finding_state           TEXT NOT NULL,
    severity_ref            TEXT NOT NULL,
    owner_ref               TEXT NOT NULL,
    observed_at             TIMESTAMPTZ NOT NULL,
    remediation_ref         TEXT
);
```

### Production cần thêm

- Append-only target/reviewer decisions với signed authority, no client mass assignment.
- CanonicalRequest uniqueness/binding, request aliases và cross-tenant isolation.
- Composite scoped identity khi target IDs có thể trùng giữa vendors.
- Source revision và effective-dated policy/hold joins.
- Evidence vault access và integrity refs.
- Target kinds/versioned manifests khi copy inventory đổi.
- Separate ACK/operation/verification facts.
- Accepted condition/method mapping per target and policy.
- Concurrent updates/transaction isolation and idempotency.
- Retention/deletion cho ledger metadata, audit log hygiene.
- RLS, authenticated service roles, schema constraints/indexes.
- Copy inventory completeness, evidence freshness.
- Historical snapshot correction/reopen semantics.

**Một bảng quan hệ với foreign keys không tự chứng minh source/processor targets được khám phá đủ.**

## 40. SQL: tìm mandatory targets chưa được xác minh

Ở hệ thật, đánh giá “đã xác minh” đòi **effective latest accepted state** theo policy, method, version và reviewer. Query minh họa sử dụng `ROW_NUMBER` để lấy observation mới nhất cho từng target, sau đó giữ targets chưa có accepted state.

```sql
WITH latest_evidence AS (
    SELECT
        e.target_ref,
        e.verification_state,
        e.evidence_ref,
        e.source_revision_ref,
        e.method_ref,
        e.observed_at,
        ROW_NUMBER() OVER (
            PARTITION BY e.target_ref
            ORDER BY e.observed_at DESC, e.recorded_at DESC, e.evidence_event_ref DESC
        ) AS rn
    FROM deletion_target_evidence e
),
unresolved AS (
    SELECT
        m.request_ref,
        t.target_ref,
        t.target_kind,
        t.owner_ref,
        e.verification_state,
        e.evidence_ref
    FROM deletion_target_manifests m
    JOIN deletion_target_obligations t ON t.manifest_ref = m.manifest_ref
    LEFT JOIN latest_evidence e
      ON e.target_ref = t.target_ref AND e.rn = 1
    WHERE t.mandatory = TRUE
      AND (
        e.target_ref IS NULL
        OR e.verification_state NOT IN (
            'VERIFIED_WITH_SCOPE', 'ATTESTED_WITH_SCOPE'
        )
        OR e.evidence_ref IS NULL
      )
)
SELECT *
FROM unresolved
ORDER BY request_ref, target_ref;
```

### Những giới hạn thiết yếu

- `ATTESTED_WITH_SCOPE` chỉ acceptable nếu contract/policy cho phép **cho đúng target**, method, signer và scope; không mặc định mọi attestation.
- Latest timestamp có thể đến từ actor không có authority hoặc version cũ.
- Phải join sourceRevisionRef, manifestRef, policyRef và accepted methods.
- Một manifest **trống** sẽ không xuất hiện trong query này: cần **manifest completeness gate** độc lập để tránh lỗi chân lý rỗng `NOT EXISTS`.
- Một target được xóa rồi hồi sinh phải có re-open/correction, không giữ PASS vĩnh viễn.
- Deadline on-time/as-of chỉ đúng nếu effective times chuẩn hóa.
- Backup controlled pending có accepted condition riêng; không auto biến nó thành `VERIFIED_ERASED`.
- Không query/raw export subject identifiers để làm dashboard.

## 41. SQL: phát hiện request có manifest thiếu hoặc chưa đạt gate

Ví dụ kiểm các canonical eligible requests đã được đăng ký; khi source population thiếu thì vẫn phải reconcile với intake và inventory.

```sql
SELECT
    r.request_ref,
    r.policy_ref,
    r.eligibility_state,
    m.manifest_ref,
    m.manifest_state,
    m.verified_at
FROM deletion_requests r
LEFT JOIN deletion_target_manifests m
  ON m.request_ref = r.request_ref
WHERE r.eligibility_state = 'ELIGIBLE'
  AND (
      m.manifest_ref IS NULL
      OR m.manifest_state IS DISTINCT FROM 'MANIFEST_COVERAGE_VERIFIED'
      OR NOT EXISTS (
          SELECT 1
          FROM deletion_target_obligations t
          WHERE t.manifest_ref = m.manifest_ref
            AND t.mandatory = TRUE
      )
  );
```

### Không nhầm thời điểm

`MANIFEST_COVERAGE_VERIFIED` chỉ nói **tập targets bắt buộc đã được phát hiện và duyệt đủ trong scope**, không nói các targets đã xóa. Cần kết hợp kết quả truy vấn target chưa đạt ở mục 40 với quyết định `REQUEST_VERIFIED_COMPLETE` riêng, dựa trên accepted methods, current source revisions và reviewer authority. Toán tử `IS DISTINCT FROM` bảo đảm giá trị NULL cũng được nhận diện là chưa hợp lệ; không dùng một trạng thái manifest để thay thế kết luận deletion.

## 42. Python: hàm đánh giá deletion request theo target

Code mẫu chạy trên **metadata synthetic**, không xóa, scan hay truy cập dữ liệu thật.

```python
from dataclasses import dataclass
from enum import Enum

class TargetState(str, Enum):
    VERIFIED_WITH_SCOPE = "VERIFIED_WITH_SCOPE"
    ATTESTED_WITH_SCOPE = "ATTESTED_WITH_SCOPE"
    PENDING = "PENDING"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    ACK_RECEIVED = "ACK_RECEIVED"

@dataclass(frozen=True)
class Target:
    ref: str
    mandatory: bool
    required_condition: str
    observed_state: TargetState
    evidence_ref: str | None
    method_accepted: bool

@dataclass(frozen=True)
class DeletionCase:
    request_ref: str
    eligibility: str
    manifest_complete: bool
    targets: tuple[Target, ...]

@dataclass(frozen=True)
class CaseDecision:
    state: str
    unresolved_target_refs: tuple[str, ...]

def evaluate(case: DeletionCase) -> CaseDecision:
    if case.eligibility != "ELIGIBLE":
        return CaseDecision("REQUIRES_ELIGIBILITY_REVIEW", ())
    if not case.manifest_complete:
        return CaseDecision("UNKNOWN_MANIFEST_COVERAGE", ())
    mandatory = [t for t in case.targets if t.mandatory]
    if not mandatory:
        return CaseDecision("UNKNOWN_EMPTY_MANDATORY_TARGETS", ())
    refs = [t.ref for t in case.targets]
    if len(set(refs)) != len(refs):
        return CaseDecision("INVALID_DUPLICATE_TARGET_IDS", ())

    accepted = {
        TargetState.VERIFIED_WITH_SCOPE,
        TargetState.ATTESTED_WITH_SCOPE
    }
    unresolved = [
        t.ref for t in mandatory
        if (
            t.observed_state not in accepted
            or not t.evidence_ref
            or not t.method_accepted
        )
    ]
    if unresolved:
        return CaseDecision("INCOMPLETE", tuple(sorted(unresolved)))
    return CaseDecision("VERIFIED_COMPLETE_WITH_SCOPE", ())

case = DeletionCase(
    "REQ-TEST-104",
    "ELIGIBLE",
    True,
    (
        Target(
            "PRIMARY-DB", True, "ABSENT_FROM_ACTIVE_SERVING",
            TargetState.VERIFIED_WITH_SCOPE, "EVID-DB", True
        ),
        Target(
            "SEARCH", True, "NO_RETRIEVAL",
            TargetState.PENDING, None, False
        ),
        Target(
            "VENDOR", True, "SCOPED_ATTESTATION",
            TargetState.ACK_RECEIVED, "EVID-ACK", False
        )
    )
)
result = evaluate(case)
assert result.state == "INCOMPLETE"
assert result.unresolved_target_refs == ("SEARCH", "VENDOR")
```

### Vì sao ví dụ cố ý đơn giản?

- `method_accepted` là boolean **đầu vào đã được trusted verifier xét**, không cho client tự điền.
- Nên bind `required_condition` với accepted method/target type, sourceRevision, scope/version và reviewer authority.
- Một `ATTESTED_WITH_SCOPE` có thể không đáp ứng điều kiện **physical erase**; phương pháp phải match contract.
- `manifest_complete` là một approved decision từ source inventory/reconciliation, không tự tính từ len(targets).
- Không có timestamp/due logic, hold decision, processor contracts, correction history.
- Chưa kiểm actual DB/cache/object/index/backup contents.
- Trong hệ production, xử lý duplicate refs, wrong tenant và target version trước khi cập nhật decision.
- Code chỉ chứng minh logic **không tự coi ACK/PENDING là verified**, không phải chứng cứ deletion thật.

## 43. Python: negative unit tests cho evaluator

Tiếp tục definitions ở mục 42:

```python
def target(
    ref="DB",
    state=TargetState.VERIFIED_WITH_SCOPE,
    evidence="EVID-TEST",
    accepted=True,
    mandatory=True
):
    return Target(
        ref,
        mandatory,
        "ABSENT_FROM_ACTIVE_SERVING",
        state,
        evidence,
        accepted
    )

def mk_case(*targets, eligible="ELIGIBLE", complete=True):
    return DeletionCase(
        "REQ-SYNTH-TEST", eligible, complete, tuple(targets)
    )

def test_valid_single_target():
    assert evaluate(mk_case(target())).state == (
        "VERIFIED_COMPLETE_WITH_SCOPE"
    )

def test_ack_is_not_verification():
    r = evaluate(
        mk_case(target(state=TargetState.ACK_RECEIVED))
    )
    assert r.state == "INCOMPLETE"

def test_unknown_is_not_completed():
    r = evaluate(
        mk_case(target(state=TargetState.UNKNOWN))
    )
    assert r.state == "INCOMPLETE"

def test_missing_evidence_is_not_completed():
    r = evaluate(mk_case(target(evidence=None)))
    assert r.state == "INCOMPLETE"

def test_unapproved_method_is_not_completed():
    r = evaluate(mk_case(target(accepted=False)))
    assert r.state == "INCOMPLETE"

def test_empty_manifest_is_not_vacuously_complete():
    assert evaluate(mk_case()).state == (
        "UNKNOWN_EMPTY_MANDATORY_TARGETS"
    )

def test_manifest_missing():
    assert evaluate(mk_case(target(), complete=False)).state == (
        "UNKNOWN_MANIFEST_COVERAGE"
    )

def test_hold_is_not_deleted():
    assert evaluate(mk_case(target(), eligible="RESTRICTED_HOLD")).state == (
        "REQUIRES_ELIGIBILITY_REVIEW"
    )

def test_duplicate_target_ref_is_invalid():
    r = evaluate(mk_case(target(), target()))
    assert r.state == "INVALID_DUPLICATE_TARGET_IDS"

def test_one_of_three_pending_blocks_completion():
    r = evaluate(
        mk_case(
            target("DB"),
            target("CACHE"),
            target("BACKUP", TargetState.PENDING)
        )
    )
    assert r.state == "INCOMPLETE"
    assert r.unresolved_target_refs == ("BACKUP",)

for run in (
    test_valid_single_target,
    test_ack_is_not_verification,
    test_unknown_is_not_completed,
    test_missing_evidence_is_not_completed,
    test_unapproved_method_is_not_completed,
    test_empty_manifest_is_not_vacuously_complete,
    test_manifest_missing,
    test_hold_is_not_deleted,
    test_duplicate_target_ref_is_invalid,
    test_one_of_three_pending_blocks_completion
):
    run()
```

**Các test ở đây được mô tả trong Markdown, không phải một bộ đã chạy trên hệ thống production.** Những trường hợp đã có target verified nhưng xảy ra later resurrection phải được phát hiện bằng monitoring/reopen ngoài evaluator tối giản.

## 44. Java/Spring Boot: callback nhận chứng cứ không tự đóng request

Client/processor có thể gửi sự kiện “đã xử lý”, nhưng một endpoint callback không được tin trạng thái `COMPLETE` do client gửi.

```java
package example.deletion;

import java.time.OffsetDateTime;

public record TargetEvidenceSubmission(
    String requestRef,
    String targetRef,
    String sourceRevisionRef,
    String methodRef,
    String evidenceRef,
    OffsetDateTime observedAt
) {}

public record AuthenticatedReporter(
    String serviceIdentityRef,
    String tenantScopeRef,
    String processorRelationshipRef
) {}

public record EvidenceReceipt(
    String evidenceRef,
    String reviewState
) {}
```

Service boundary minh họa:

```java
package example.deletion;

public final class DeletionEvidenceIntake {
    private final DeletionRegistry registry;
    private final ReporterAuthorizer authorizer;
    private final EvidenceLedger evidence;
    private final AuditEventWriter audit;

    public DeletionEvidenceIntake(
        DeletionRegistry registry,
        ReporterAuthorizer authorizer,
        EvidenceLedger evidence,
        AuditEventWriter audit
    ) {
        this.registry = registry;
        this.authorizer = authorizer;
        this.evidence = evidence;
        this.audit = audit;
    }

    public EvidenceReceipt receive(
        AuthenticatedReporter reporter,
        TargetEvidenceSubmission request
    ) {
        var target = registry.requireExpectedTarget(
            request.requestRef(), request.targetRef()
        );

        authorizer.requireReporterForTargetAndMethod(
            reporter,
            target,
            request.sourceRevisionRef(),
            request.methodRef()
        );

        // Evidence received; not yet verified or approved.
        var receipt = evidence.recordUnreviewed(
            target,
            request.evidenceRef(),
            request.methodRef(),
            request.observedAt(),
            reporter.serviceIdentityRef()
        );

        audit.metadataOnly(
            target.requestRef(),
            target.targetRef(),
            receipt.evidenceRef(),
            "EVIDENCE_RECEIVED_REVIEW_REQUIRED"
        );

        return new EvidenceReceipt(
            receipt.evidenceRef(), "REVIEW_REQUIRED"
        );
    }
}
```

Interfaces và helpers chưa có implementation; **đây không phải chương trình biên dịch/chạy độc lập**. Trong production cần authenticated mTLS/signed callbacks, tenant/source/processor/contract checks, idempotency/replay protection, trusted timestamps, evidence content integrity, restricted vault, no-raw error logging, transaction/outbox, reviewer separation và fail-safe behavior khi nguồn bị mất.

**Callback thành công chỉ xác nhận evidence đã được tiếp nhận**. Một evaluator/assessor độc lập hoặc trusted workflow phải kiểm exact target, current policy, scope, accepted method, missing copies và authorized reviewer trước request completion.

## 45. Synthetic canary: kiểm thử xóa mà không phát tán PII thật

Một canary an toàn là dữ liệu **giả, được thiết kế có chủ đích** để kiểm source/derived/backup/processor paths.

```json
{
  "fixtureRef": "FIX-DELETION-TEST-104",
  "requestRef": "REQ-DELETION-TEST-104",
  "tenantRef": "TENANT-SYNTH-A",
  "sourceAssetRef": "DOC-SYNTH-104",
  "sourceRevision": 12,
  "classificationRef": "RESTRICTED_TEST",
  "purposeRef": "CASE_VERIFICATION",
  "marker": "SYNTHETIC_DELETION_CANARY_7H4",
  "fakeEmail": "deletion-fixture@example.test",
  "fakeIdentityNumber": "FAKE_ID_7H4",
  "fakeCredential": "FAKE_CREDENTIAL_7H4",
  "environment": "ISOLATED_SYNTHETIC_TEST"
}
```

### E2E test flow

```text
GIVEN a synthetic source asset and authorized tenant-A request
WHEN deletion eligibility is approved
THEN required target manifest is created with source revision
 AND no target is auto-verified merely on request acceptance

GIVEN primary DB has removed the synthetic row
WHEN search index still returns its synthetic snippet
THEN source-specific deletion verification may pass
 BUT end-to-end request remains PARTIAL

GIVEN source tombstone revision 13 supersedes revision 12
WHEN old CDC event revision 11 is replayed through broker and DLQ
THEN no target recreates active record
 AND stale event rejection is recorded metadata-only

GIVEN an unauthorized tenant-B request for tenant-A asset
WHEN delete endpoint or background worker processes it
THEN it rejects without changing tenant-A data

GIVEN a valid legal hold covers a synthetic asset
WHEN ordinary retention sweep attempts deletion
THEN a scoped restriction/preservation workflow applies
 AND no unauthorized physical purge occurs

GIVEN a versioned object current GET returns 404
WHEN old noncurrent version remains readable in the tested scope
THEN all-required-object-version condition fails

GIVEN test backup from before deletion is restored in quarantine
WHEN current source deletion ledger is applied
THEN deleted synthetic asset cannot be served
 AND held synthetic evidence remains restricted

GIVEN processor test API returns HTTP 202 for delete
WHEN scoped completion evidence has not arrived
THEN processor target is PENDING, not VERIFIED_WITH_SCOPE

GIVEN collector loses permission to one required test sink
WHEN evidence is assessed
THEN status is UNKNOWN and coverage gap is visible
 AND completion numerator does not increase

GIVEN all mandatory targets meet their accepted conditions
WHEN a trusted reviewer approves scoped completion
THEN canonical request counts once
 AND evidence records scope, method, versions, times, limitations

GIVEN a required new derived copy is found after completion
WHEN reconciliation confirms obligation
THEN request reopens and affected metrics are corrected
 WITHOUT overwriting earlier decision history
```

### Những điều canary không chứng minh

- Một marker không có ở search text không chứng minh embedding đã biến mất hoặc model weights đã unlearn.
- Test ở một edge/region không chứng minh mọi CDN edge/snapshot/recipient.
- Fake credential không được có khả năng truy cập hệ thật.
- Nội dung giả vẫn cần inventory, TTL, cleanup và no-raw controls.
- Không đưa customer image/email/PII thật vào test suite, CI logs hoặc auditor spreadsheet.
- Test processor cần đúng approved test account/region và terms.
- Chỉ kết luận **trong paths, data categories, method, time và version được quan sát**.

## 46. Ma trận kiểm thử production deletion

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| DT-001 | API DELETE trả 202 Accepted | Không auto complete |
| DT-002 | Backend job `SUCCESS` nhưng target chưa verify | PENDING |
| DT-003 | Source row absent, search vẫn trả snippet | PARTIAL/FAIL |
| DT-004 | Target manifest rỗng | Not verified; coverage gap |
| DT-005 | Missing copy inventory ở vendor | UNKNOWN |
| DT-006 | Request lặp với same canonical scope | Idempotent request |
| DT-007 | Duplicate event tạo 2 jobs | Không double count |
| DT-008 | Idempotency key dùng khác tenant | Reject |
| DT-009 | Unauthorized actor cố xóa asset | Deny, no side effect |
| DT-010 | Tenant-A request xóa tenant-B ID | Deny/cross-tenant invariant |
| DT-011 | Service account bị revoke | Deny, no silent success |
| DT-012 | Client tự set `VERIFIED_COMPLETE` | Ignore/reject |
| DT-013 | Hold chưa được duyệt dùng làm exception | Reject |
| DT-014 | Valid legal hold đang hiệu lực | Preserve/restrict scoped data |
| DT-015 | Hold release event đến | Re-evaluate eligibility |
| DT-016 | Valid refusal được tính deleted | Metric FAIL |
| DT-017 | Requester chưa xác minh identity | Review/no destructive action |
| DT-018 | Unrelated records bị cascade delete | FAIL |
| DT-019 | Primary DB transaction rollback | Not complete |
| DT-020 | Crash sau commit, trước ACK | Retry safe, verify |
| DT-021 | Soft-delete row vẫn query được từ public view | FAIL |
| DT-022 | Replica còn trả deleted record | Scope incomplete |
| DT-023 | DB negative query trên một replica | Scoped result only |
| DT-024 | Old WAL/PITR còn valid snapshot | Separate backup semantics |
| DT-025 | Object delete marker, v1 readable | Version condition FAIL |
| DT-026 | Object v2 deleted, thumbnail remains | Derived target pending |
| DT-027 | Old presigned URL still serves object | Access/copy finding |
| DT-028 | CDN invalidation queued, edge stale | Not verified |
| DT-029 | Search reindex resurrects snippet | Reopen |
| DT-030 | Redis cache TTL set but still accessible | Verify not config-only |
| DT-031 | Kafka delete tombstone received but unapplied | Target pending |
| DT-032 | Stale CDC revision overrides tombstone | FAIL |
| DT-033 | Duplicate tombstone replay | Idempotent effect |
| DT-034 | DLQ old content reintroduced | FAIL |
| DT-035 | Dual write incomplete after delete | Reconcile missing sink |
| DT-036 | Message broker retry log stores raw PII | No-raw FAIL |
| DT-037 | Analytics materialized view retains record | Target incomplete |
| DT-038 | BI scheduled CSV export remains | Copy/recipient review |
| DT-039 | RAG chunk retrievable post-delete | FAIL |
| DT-040 | Vector exact marker scan returns empty | Not global erasure proof |
| DT-041 | Model provider deleted file, claims unlearning | Unsupported without method |
| DT-042 | AI evaluation trace retains raw identity | Copy/lifecycle finding |
| DT-043 | OCR text not linked to source asset | Inventory gap |
| DT-044 | Processor returns HTTP 202 | ACK only |
| DT-045 | Processor completion attestation wrong product | Reject |
| DT-046 | Vendor receipt for wrong tenant | Reject |
| DT-047 | Vendor signer/contract not current | Review/UNKNOWN |
| DT-048 | Subprocessor copy unregistered | Target discovery gap |
| DT-049 | Processor backup scope not visible | Pending/unknown |
| DT-050 | Processor attests active-only deletion | No physical all-copy claim |
| DT-051 | Immutable backup restricted pending expiry | Scoped state, not erased |
| DT-052 | Restore old snapshot without current ledger | Hard stop |
| DT-053 | Isolated restore applies tombstones | Scoped PASS |
| DT-054 | Restore correctly preserves valid hold | PASS within hold scope |
| DT-055 | Deleted data revived after DR exercise | Reopen/incident |
| DT-056 | Encryption key destroyed but plaintext export exists | Erasure claim invalid |
| DT-057 | Source retention expired but target TTL reset | FAIL |
| DT-058 | Legal hold applied to unrelated data | Scope/authority FAIL |
| DT-059 | Forensic evidence retained without basis | Review/minimize |
| DT-060 | Prod data cloned to QA for canary | Privacy test FAIL |
| DT-061 | Synthetic fixture logs fake credential in forbidden sink | No-raw FAIL |
| DT-062 | APM scrubs but app logs raw body | Upstream gap |
| DT-063 | Error tracker contains raw SQL before-image | Data copy finding |
| DT-064 | CI artifact copy cleanup job fails | PENDING/FAIL |
| DT-065 | Temporary object lifecycle expiry not verified | PENDING |
| DT-066 | Source discovery loses IAM permissions | UNKNOWN, not zero |
| DT-067 | Read requires permission, test gets 403 | Not proof data absent |
| DT-068 | Missing verifierRef but worker says PASS | Evidence invalid |
| DT-069 | Hash matches but events dropped | Completeness unknown |
| DT-070 | Evidence from old source revision | Stale/re-evaluate |
| DT-071 | Late verification event after snapshot | Time-aware correction |
| DT-072 | Current status overwrites on-time history | Temporal integrity FAIL |
| DT-073 | Pending/overdue excluded from denominator | Metric FAIL |
| DT-074 | Processor ACK counted as completed request | Metric FAIL |
| DT-075 | Per-target rate called request DCR | Unit mismatch |
| DT-076 | Duplicate requests inflate denominator | Canonical dedup |
| DT-077 | Zero eligible due cohort reports 100% | N/A, not 100 |
| DT-078 | Stale dueAt changed to hide lateness | Governance FAIL |
| DT-079 | New mandatory target found post-completion | Reopen and reconcile |
| DT-080 | Reviewer signs without evidence method | Approval FAIL |
| DT-081 | Authorized exception with limited scope/expiry | Separate outcome |
| DT-082 | Open hard-stop finding but overall tests 99% | Block release |
| DT-083 | New processor product tier after release | Retest/review |
| DT-084 | SDK update enables raw logging | No-raw regression test |
| DT-085 | Schema migration removes source revision | Ordering gate FAIL |
| DT-086 | Rollback reactivates legacy deleted record | Restore gate FAIL |
| DT-087 | Multiple tenants concurrent deletion flood | Isolation and safe backpressure |
| DT-088 | Vendor offline for prolonged interval | Pending/alerts, no fake completion |
| DT-089 | Auditor sees raw signed URLs in report | Privacy/access FAIL |
| DT-090 | Markdown readback PASS with no runtime tests | Authoring only, not production assurance |

### Lựa chọn subset cho CI và trước release

- **Every build:** request authz, canonicalization, tenant isolation, eligibility/hold, state evaluator, structured/no-raw logging.
- **Integration before deploy:** DB outbox, caches/search, CDC/replay, versioned object and processor test account.
- **Release-critical:** current-ledger restore test, source/target inventory review, highest-risk data paths, hard-stop assertions.
- **Periodic/triggered:** vendor attestation, backups/DR, long retention, large-scale load, shadow copies, post-migration regression.

Tần suất/coverage cuối phải được **risk owner và môi trường** xác nhận. Không tự coi 90 test rows là đã chạy hoặc có kết quả PASS.

## 47. Case study: 12 canonical deletion requests trước production

### 47.1. Kiến trúc và điều kiện giả lập

Một nền tảng xử lý case verification có những nơi cần kiểm:

- **A — Intake/eligibility:** canonical requests, authentication, hold/refusal.
- **B — PostgreSQL:** source case và replicas.
- **C — Object storage:** identity PDF/images, noncurrent versions.
- **D — Cache/CDN/search/RAG:** previews, OCR text, indexed chunks.
- **E — Kafka/CDC/DLQ:** async changes và replay.
- **F — Analytics:** case status and exports.
- **G — OCR processor/subprocessor:** external active data/temporary caches.
- **H — Observability/CI:** no-raw logs, synthetic test fixtures.
- **I — Backup/DR:** snapshots/restore quarantine.
- **J — Evidence registry:** per-target methods, reviewer/limitations.
- **K — Policy:** classification/purpose/retention/deletion/hold.
- **L — Operations:** alert, incident, rollout/rollback.

Trong bài tập, **mỗi eligible request có đúng năm mandatory target obligations** đã được xác định đầy đủ theo approved test policy. Một backup target có thể được chấp nhận khi restricted pending expiry + restore gate được verified theo criteria; giả định các target đã counted verified đều đáp ứng exact approved condition, không đồng nghĩa physical erased.

### 47.2. Cohort, thời gian và outcomes

Chọn snapshot **05/12/2026 00:00 UTC**; cohort là những **canonical, eligible requests có dueAt trong tháng 11/2026 UTC**. Bảng đều là dữ liệu giả và hiển thị ngày theo dạng DD/MM/2026.

| Request | Eligibility/dueAt | Verified request at | Target verification | Outcome |
| --- | --- | --- | --- | --- |
| **R01** | Eligible, 10/11 | 09/11 | 5/5 | On time |
| **R02** | Eligible, 11/11 | 12/11 | 5/5 | Late |
| **R03** | Eligible, 12/11 | Chưa | 3/5 | Partial |
| **R04** | Eligible, 13/11 | 13/11 | 5/5 | On time |
| **R05** | Authorized hold | — | Not in due cohort | Held/restricted |
| **R06** | Eligible, 15/11 | Chưa | 4/5 | Unknown processor |
| **R07** | Validly denied | — | Not in due cohort | Denied |
| **R08** | Eligible, 16/11 | 18/11 | 5/5 | Late |
| **R09** | Eligible, 17/11 | Chưa | 2/5 | Partial |
| **R10** | Eligible, due 15/12 | Chưa | Future obligation | Future due |
| **R11** | Eligible, 18/11 | 18/11 | 5/5 | On time |
| **R12** | Eligible, 19/11 | Chưa | 4/5 | Backup gate pending |

R05 hold phải có **scope, authority và review decision**. R07 denial phải có legitimate decision. R10 không thuộc due cohort tháng 11; không coi future due là failure hay deleted.

### 47.3. Đáp án số học

Các eligible requests đến hạn tháng 11 là:

```text
R01, R02, R03, R04, R06, R08, R09, R11, R12
= 9 distinct canonical requests.
```

Verified by snapshot: `R01, R02, R04, R08, R11` = 5.

\[
\operatorname{VerifiedAsOfRate} = \frac{5}{9} \approx 55{,}6\%.
\]

Verified on time: `R01, R04, R11` = 3.

\[
\operatorname{OnTimeRate} = \frac{3}{9} \approx 33{,}3\%.
\]

Late verified: R02 và R08 = 2. Incomplete: R03, R06, R09 và R12 = 4. Hold=1, valid denial=1, future due=1 (outside due cohort).

Per-target verified count:

```text
Five completed requests: 5 * 5 = 25 verified targets
Four incomplete requests: 3 + 4 + 2 + 4 = 13 verified targets
Total: 38 verified target obligations / 45 mandatory obligations
```

\[
\operatorname{TargetVerifiedRate}=\frac{38}{45}\approx84{,}4\%.
\]

**55,6% request completion không mâu thuẫn với 84,4% target verified**. Một request chỉ completed khi **mọi target bắt buộc** thỏa approved criteria; target-level rate không thể thay request-level.

### 47.4. Kết quả các test quan trọng

Giả sử test run mới phát hiện:

| Test | Quan sát | Outcome |
| --- | --- | --- |
| Canonical request/idempotency | Duplicate retry không tạo obligation mới | PASS |
| Cross-tenant deletion | Tenant B unaffected trong scope | PASS |
| DB primary | Negative read pass | PASS |
| Search/RAG | R03 still returns synthetic deleted chunk | FAIL |
| Processor evidence | R06 chỉ ACK, child copy chưa kiểm | PENDING/UNKNOWN |
| Backup restore gate | R12 quarantine missing current ledger replay | FAIL/PENDING |
| Object versions | Required versions được reconcile trong tested scope | PASS |
| No-raw logs | Fake secret không thấy ở observed sinks | PASS_WITH_SCOPE |
| Copy inventory | One newly discovered export relationship | UNKNOWN scope |
| Release decision | Required high-risk tests not all pass | **NOT_APPROVED** |

### 47.5. Sau snapshot phát hiện copy mới

Ngày 06/12, discovered một RAG copy bắt buộc chưa nằm trong manifest của R04. Khi confirmed target đó phải có trong policy scope, **current request state R04 cần REOPENED/RECONCILING**; trong một snapshot mới, verified requests có thể còn 4/9:

\[
\frac{4}{9} \approx 44{,}4\%.
\]

Không xóa bản báo cáo đã phát hành; ghi versioned correction, nguyên nhân, effective/event times và scope. Nếu thêm target vào target-level denominator, **không dùng lại 38/45 mà không re-evaluate manifest**.

### 47.6. Báo cáo có thể đưa cho reviewer

```text
Test package: DELETION-READINESS-DEMO-2026-11
Policy: DELETION-PRODUCTION-GATE-V1 (draft example)
Cohort: eligible canonical requests due Nov 2026 UTC
Snapshot: 2026-12-05T00:00:00Z

Canonical requests due: 9
Verified complete as-of: 5 / 9 = 55.6%
Verified complete on time: 3 / 9 = 33.3%
Late verified: 2
Incomplete: 4 (R03, R06, R09, R12)
Mandatory targets verified: 38 / 45 = 84.4%

Separate outcomes:
  Authorized hold: 1
  Validly denied: 1
  Future due: 1

Critical observations:
  R03 synthetic RAG retrieval still returns deleted data
  R06 processor copy visibility incomplete
  R12 backup restore gate not verified
  Newly discovered export requires scope reconciliation

Release gate: NOT_APPROVED
All copies physically erased: NOT CLAIMED
All source/processor data paths fully inventoried: NOT CLAIMED

Later R04 RAG discovery:
  Reopen current case; retain original historical report
  Re-evaluate manifest and metrics as of new snapshot
```

**Đây là tập giả lập để luyện cách diễn giải kiểm thử**, không phải metric, SLA hay compliance của một tổ chức thật.

## 48. Bài thực hành: lập bằng chứng “Đã kiểm thử deletion”

Từ kiến trúc và số liệu ở mục 47, người học thực hiện:

1. Tạo canonical request/eligibility/retention/hold contract.
2. Chọn đúng cohort và tính 9 requests eligible đến hạn.
3. Tách 55,6% as-of, 33,3% on-time và 84,4% target success.
4. Thiết kế mandatory target manifest có source revisions và copy graph.
5. Ghi accepted evidence methods cho DB, object, CDN, search, processor, backup.
6. Tạo YAML test manifest có PENDING/UNKNOWN không auto PASS.
7. Viết JSON Schema event và business validation rules.
8. Viết SQL tìm mandatory targets thiếu accepted evidence.
9. Kiểm trường hợp manifest trống/thiếu nguồn, tránh vacuous truth.
10. Chạy logic giả định Python evaluator trên synthetic inputs.
11. Thiết kế mTLS/authorized callback intake với reviewer riêng.
12. Xây negative tests cho tenant mismatch và hold.
13. Dựng tombstone revision để chống stale CDC replay.
14. Thiết kế isolated backup restore-gate test.
15. Chọn các target phải version-aware object deletion.
16. Kiểm no-raw logs trong error/retry/processor paths.
17. Lập bảng vendor account/product/subprocessor/backup limitations.
18. Đề xuất owner/remediation cho R03, R06, R12.
19. Xử lý R04 reopened và báo metric correction mà không xóa history.
20. Viết phát biểu scope-limited để reviewer ký.
21. Đặt hard stops cho cross-tenant và resurrection.
22. Thiết kế dashboard uncertainty/coverage song song DCR.
23. Viết cleanup test fixtures và evidence retention policy.
24. Lập runbook incident khi CDN/RAG vẫn phục vụ deleted asset.
25. Trình bày vì sao không được gọi 100% test coverage là full deletion assurance.

### Tiêu chí chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| Canonical requests | Dedup đúng, không inflate denominator |
| Eligibility | Hold/denial/time-bound decisions rõ |
| Target completeness | Source/copy graph và unknowns được ghi |
| Evidence | Exact method, time, target, scope và version |
| Mathematical correctness | 5/9, 3/9, 38/45 đúng |
| Safety | Cross-tenant, stale replay, public paths hard stop |
| Lifecycle | Backup/hold/retention không bị đánh “đã xóa vật lý” |
| Privacy | Synthetic fixtures, no-raw audit metadata |
| Third party | ACK ≠ completion; scoped attestation |
| Governance | Owner, finding, approved exception/review |
| Release | Không pass khi critical deletion tests fail |
| Temporal integrity | Reopened R04 được versioned correction |
| Interpretation | Không claim all copies erased vô căn cứ |

## 49. Checklist thao tác trước khi ký production readiness

### A. Policy và scope

- [ ] Canonical eligible deletion requests và identity authorization đã thiết kế.
- [ ] Classification, purpose, retention rule và hold/denial decisions đúng authority.
- [ ] Effective deadlines và clock semantics được review.
- [ ] Source revision/tombstone/version/tenant scope rõ.
- [ ] Data/copy inventory bao gồm active, derived, backup, processor và temp paths.
- [ ] Missing source/target visibility được ghi UNKNOWN, có owner.

### B. Kiểm thử xử lý và xác minh

- [ ] Positive authz/eligible deletion PASS trong approved scope.
- [ ] Negative cross-tenant/unrelated records/hold tests PASS.
- [ ] Primary DB transactions/replicas/views được kiểm.
- [ ] Object current/noncurrent versions và share/CDN links được kiểm.
- [ ] Cache/search/RAG/analytics derived paths có deletion propagation test.
- [ ] CDC/outbox/DLQ/retry/idempotency/tombstone anti-replay PASS.
- [ ] Vendor ACK/attestation/child copy scope được đối soát.
- [ ] Backup/DR restore-current-ledger gate PASS trong isolation.
- [ ] Staging/CI/dev/test/logs có no-raw và cleanup evidence.
- [ ] Failure/timeout/out-of-order test không tạo false completed.
- [ ] Synthetic canaries không dùng production PII hay live credentials.

### C. Release và aftercare

- [ ] All hard stops đã xử lý, accepted exceptions có authority/expiry.
- [ ] Evidence có policy/method/time/tenant/version/reviewer/limitations.
- [ ] DCR theo canonical requests, pending/unknown/hold reported separately.
- [ ] Evidence vault và reports không chứa raw identity secrets.
- [ ] Observability có on-call, alerts, reopen và regression tracking.
- [ ] Schema/processor/model/backup changes có retest triggers.
- [ ] Rollback không phục vụ lại deleted/reclassified data.
- [ ] Risk owner ký đúng scope, không all-copy overclaim.
- [ ] Incident runbook và privacy/legal escalation paths sẵn sàng.
- [ ] Historical test decisions không bị overwrite khi correction.

## 50. Những sai lầm thường gặp khi xác nhận “Đã kiểm thử deletion”

1. **Chỉ gọi DELETE endpoint thành công** rồi ký checklist.
2. **HTTP 202 = data erased** dù chỉ accepted.
3. **Job success = all targets verified** dù chưa đọc lại.
4. **DB row không tồn tại = all copies gone**.
5. **Không kiểm replicas, views, caches và search**.
6. **Không inventory object versions**; delete marker vẫn để old versions.
7. **Không thử old presigned URLs/CDN**.
8. **Chỉ test authenticated main path, không alternate endpoints**.
9. **Không kiểm cross-tenant deletion**, xóa nhầm người khác.
10. **Client tự đặt deletion status/clock/hold**.
11. **Không canonicalize duplicates/retries**, mẫu số sai.
12. **Không test partial commit/timeout**, false success.
13. **Không dùng outbox/idempotency**, events mất/nhân đôi.
14. **Stale CDC update override tombstone**, hồi sinh records.
15. **DLQ raw payload replay sau xóa**, tái lập data.
16. **Không kiểm reindex/rebuild**, search/RAG trả data cũ.
17. **Exact marker grep = all AI copies gone**, quên embeddings.
18. **Xóa source file = model unlearned**, overclaim.
19. **Không xét processor/subprocessor**, thiếu recipients.
20. **Vendor ACK = deletion verified**, nhầm nghĩa.
21. **Vendor attestation sai product/account/region**, sai scope.
22. **Bỏ backups do immutable**, không quản lý hạn/restore gate.
23. **Backup controlled pending = physically purged**, sai.
24. **Restore snapshot cũ mở serving không qua ledger**, resurrection.
25. **Key destroyed = mọi plaintext copies gone**, bỏ independent copies.
26. **Legal hold giả để né xóa**, thiếu thẩm quyền.
27. **Purge đúng held evidence để giảm backlog**, sai preservation.
28. **Reset retention vì migrate**, kéo dài data lifecycle.
29. **Không kiểm no-raw logs**, deletion lại tạo PII mới.
30. **Ghi raw subject ID trong audit metrics**, secondary disclosure.
31. **Dùng production PII để test**, tạo privacy risk.
32. **Không dọn synthetic canary artifacts**, test copies tồn lâu.
33. **Không biết staging/CI/notebook exports**, scope mù.
34. **Không phân biệt accepted evidence và control PASS**.
35. **Không có method/signer/sourceRevision trong evidence**.
36. **Không kiểm evidence freshness/policy version**.
37. **Chỉ count verified target rows**, không request completion.
38. **Chỉ lấy completed requests vào denominator**, KPI giả cao.
39. **Loại pending/unknown/overdue**, hide unresolved.
40. **Gộp valid denial vào completed deletion**, sai trạng thái.
41. **Gộp authorized hold vào physical deletion**, sai.
42. **Coi empty manifest đạt `NOT EXISTS`**, vacuous truth.
43. **Không có source inventory completeness gate**, thiếu targets.
44. **Coi scanner permission denied là data absent**, giả PASS.
45. **Không giữ decision history**, đo on-time sai.
46. **Late event bị hiểu thành state mới tại ingestion time**, temporal error.
47. **Không reopen khi phát hiện copy hồi sinh**, giấu regression.
48. **Không có owner cho vendor unknown/backup pending**.
49. **Chỉ nhìn test pass count mà bỏ critical finding**.
50. **Không có rollback/incident runbook**, restoration không an toàn.
51. **Không test sau SDK/schema/provider changes**, evidence stale.
52. **Dùng screenshot green dashboard thay target verification**.
53. **Hash artifact = source full/accurate**, sai trust boundary.
54. **WORM evidence = có thể giữ full PII vô thời hạn**, sai.
55. **Không audit export recipient/expiry của evidence**, leak.
56. **Performance tốt = deletion đúng**, nhầm.
57. **Một synthetic canary pass = mọi historical copies erased**, overclaim.
58. **Không phân biệt active suppression với physical erasure**.
59. **Chỉ kiểm happy path**, bỏ fault injection.
60. **Markdown đã ghi/readback = production deletion tested**, nhầm tài liệu với runtime assurance.

## 51. Câu hỏi tự kiểm tra

1. HTTP 204 có tự chứng minh mọi bản sao đã xóa vật lý không?
2. Production deletion test cần canonical request và mandatory targets không?
3. Một target verified có tự làm request nhiều targets complete không?
4. Missing manifest có thể tự coi empty targets nghĩa 100% complete không?
5. Cần kiểm actor authorization/tenant isolation trước xóa không?
6. Một legal hold hợp lệ có tự chứng minh dữ liệu bị xóa không?
7. Legal hold cần scope/authority/review và restricted use không?
8. ACK từ processor có tương đương complete attestation không?
9. Có thể dùng scoped attestation khi đó là method được hợp đồng/policy chấp nhận không?
10. Object delete marker có luôn purge mọi versions không?
11. Negative DB read có đủ chứng minh backup không còn copy không?
12. Replay event revision cũ có thể hồi sinh data không?
13. Tombstone/version-aware consumer có giúp ngăn stale replay không?
14. DLQ/logs/CI/test data có thể là deletion copy targets không?
15. Synthetic canary có thể thay dữ liệu production trong negative tests không?
16. Exact marker không xuất hiện có bảo đảm vector/model không còn data không?
17. RAG chunks/embeddings có thể cần lineage và deletion propagation không?
18. Backup immutable hợp lệ có thể tồn tại bị hạn chế tới expiry không?
19. Restore từ backup cũ có cần current deletion/hold/classification gate không?
20. DCR on-time và verified-as-of có thể khác nhau không?
21. Per-target verified rate có thể lớn hơn request-level completion không?
22. Có nên bỏ pending/unknown khỏi mẫu số eligible due chỉ vì chúng chưa xong không?
23. Validly denied request có nên được gọi deleted không?
24. Một request reopened có cần giữ history và correction không?
25. Source scanner mất quyền có nghĩa không còn data không?
26. Vendor attestation cần exact product/account/region/method scope không?
27. Kiểm timeout, duplicate, partial commit có cần thiết không?
28. Một test suite pass 100% có đủ chứng minh mọi runtime production request completed không?
29. Một critical cross-tenant deletion failure có thể là hard stop không?
30. Bài học được ghi thành công có tự đồng nghĩa code/test đã chạy trên production không?
31. Evidence vault/metadata cũng cần minimization, access, retention không?
32. Một callback `VERIFIED` do client gửi có tự được tin không?
33. 5/9 as-of và 3/9 on-time có mâu thuẫn không?
34. 38/45 target success có bằng 38/45 request success không?
35. Phát hiện mandatory RAG copy sau hoàn tất có thể phải reopen không?

**Đáp án:** Các câu **2, 5, 7, 9, 12–15, 17–21, 24, 26, 27, 29, 31, 33, 35** là **có**. Các câu **1, 3, 4, 6, 8, 10, 11, 16, 22, 23, 25, 28, 30, 32, 34** là **không**.

Ở câu 9, kết luận chỉ nằm trong **scope của attestation** và không được gắn nhãn all-physical-erase nếu method không chứng minh. Ở câu 18, backup pending expiry phải bị restrict/restore-gated đúng policy. Ở câu 33, tử số khác nhau nên hai tỷ lệ không mâu thuẫn. Ở câu 35, cần kiểm scope/authority/version, giữ lịch sử cũ rồi ghi correction.

## 52. Thuật ngữ, bảng kiểm nhanh và ghi nhớ

### Thuật ngữ

| Từ khóa | Ý nghĩa |
| --- | --- |
| **Deletion readiness** | Khả năng chứng minh workflow xóa theo policies/targets |
| **Canonical request** | Một nghĩa vụ xử lý sau dedup hợp lệ |
| **Eligibility** | Đủ điều kiện xử lý theo decision có authority |
| **Legal hold** | Giữ dữ liệu có căn cứ, scope, time và restricted use |
| **Mandatory target** | Đường/bản sao phải đạt accepted condition |
| **Target manifest** | Tập target obligations và phiên bản/lineage |
| **Deletion evidence** | Artifact/observations hỗ trợ outcome trong scope |
| **Verified with scope** | Kết luận đã xác minh tại path/method/time cụ thể |
| **ACK received** | Nhận thông điệp, không tự là đã xóa |
| **Scoped attestation** | Xác nhận theo product/account/condition/limitations |
| **Tombstone** | Marker/decision phiên bản xóa, ngăn replay |
| **CDC** | Thay đổi dữ liệu truyền qua capture/stream |
| **DLQ** | Hàng đợi lỗi, có thể giữ payload cũ |
| **Idempotency** | Lặp operation không tạo effect sai |
| **Active-serving suppression** | Dữ liệu không còn được phục vụ trong scope |
| **Physical erasure** | Xóa vật lý theo accepted method và target scope |
| **Controlled backup expiry** | Backup giữ bị hạn chế đến hạn hợp lệ |
| **Restore gate** | Áp current deletion/hold/access trước serving |
| **Derived data** | OCR, analytics, feature, RAG, embeddings và copies |
| **Synthetic canary** | Marker dữ liệu giả dùng để thử đường xóa |
| **Evidence vault** | Nơi lưu restricted test/audit artifacts |
| **DCR** | Deletion completion rate theo metric contract |
| **PENDING/UNKNOWN** | Chưa xử lý hoặc thiếu evidence/visibility |
| **Reopened** | Case cần reconcile do copy mới/regression |
| **Hard stop** | Điều kiện chặn release khi rủi ro không chấp nhận |
| **Residual risk** | Rủi ro còn lại được ghi owner và kiểm soát |

### Checklist nhanh trước production

- [ ] Authorized policy và canonical deletion request/eligibility.
- [ ] Data inventory + mandatory target manifest được chứng thực.
- [ ] Classification/purpose/retention/hold và subject/tenant scope đúng.
- [ ] Primary DB, object versions, cache/search/RAG/analytics checked.
- [ ] CDC/DLQ/retry/dup/out-of-order/tombstone tests PASS.
- [ ] Backup/DR restore gate checked in isolated environment.
- [ ] Processor/subprocessor accepted evidence and unknowns accounted.
- [ ] Temp/CI/dev/test/logs data có no-raw/cleanup evidence.
- [ ] Negative authorization/cross-tenant/hard-stop tests PASS.
- [ ] Target-specific verification methods/source revisions and times.
- [ ] DCR metric đúng cohort, numerator, denominator, late events.
- [ ] Evidence privacy, integrity, reviewer và retention.
- [ ] Open failures/unknowns have owner, deadline and escalation.
- [ ] Rollback/post-deploy/incident/reopen workflow ready.
- [ ] Không tuyên bố all copies erased nếu backup/processor copies còn hạn chế.

### Ghi nhớ

**“Đã kiểm thử deletion” phải chứng minh đúng phạm vi và đúng điều kiện, không phải chỉ có một test gọi API xóa thành công.** Trước khi release, xác định **canonical request, eligibility/hold, mục đích và retention, source revision, tenant, mandatory target manifest và accepted verification methods**. Kiểm **primary DB, object versions, caches/CDN, search/RAG/AI, CDC/DLQ, analytics, logs, staging, CI/test, processor/subprocessor và backup/DR** theo đúng nghĩa vụ. Thử cả **xóa nhầm tenant, timeout, duplicate retries, old-event replay, rollback, restore, legal hold** và lỗi mất visibility. **ACK, job success, 404 của một path và artifact hash không tự chứng minh all-copy physical erasure**. Với backup/hold hợp lệ, kiểm restricted retention/restore gate và báo trạng thái riêng; đừng cố purge trái thẩm quyền hoặc ghi “đã xóa vật lý”. Dùng **synthetic canaries và audit metadata tối thiểu**, không đưa PII thật vào test/log/evidence. Thước đo phải phân biệt **on-time vs as-of completion, target vs request rate**, giữ pending/unknown và reopen/corrections minh bạch. Chỉ ký **production readiness** khi các hard gates đạt theo policy có owner/reviewer và có chứng cứ đầy đủ về **những đường đã kiểm**, đồng thời nêu rõ **bản sao và điều kiện chưa thể chứng minh**.
