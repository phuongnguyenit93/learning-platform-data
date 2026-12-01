# Deletion completion rate

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa **Deletion completion rate** (tỷ lệ yêu cầu xóa được hoàn tất) bằng **đơn vị đếm, tập yêu cầu đủ điều kiện, phạm vi target, tiêu chí xác minh và mốc thời gian**; không nhầm số request, job và số bản sao.
- Phân biệt **request received, validated, eligible, scheduled, dispatched, acknowledged, executed, verified, partially completed, legally held, exception, unknown, failed và closed-with-scope**.
- Xây metric contract cho các phép đo **end-to-end verified deletion rate**, **on-time completion**, **active-serving suppression**, **per-target verification**, **backup pending**, **processor acknowledgment** và **coverage**.
- Thiết lập **denominator ổn định theo cohort** và timestamp cutoff; phân biệt yêu cầu đến hạn, mới nhận, bị hold được áp đúng quy tắc, bị từ chối hợp lệ và trùng lặp.
- Vẽ **lineage/copy graph** bao gồm database, object versions, logs, caches, CDN, search/analytics, RAG/AI artifacts, queues/DLQ/CDC, snapshots, backup/DR, dev/test và processor/subprocessor.
- Đặt **completion criteria và evidence methods** theo từng target mà không khẳng định physical overwrite hoặc model unlearning khi không có bằng chứng.
- Tính tỷ lệ, thời gian hoàn tất, độ trễ, p50/p95, backlog, failure/reopen và **UNKNOWN/PENDING** với mẫu số, độ phủ và cảnh báo rõ ràng.
- Thiết kế **event/state model, YAML contract, JSON Schema, SQL/PostgreSQL và Python aggregation/tests**, có xử lý dedup, time-valid joins, out-of-order events, retries, tombstones và restore gate.
- Kiểm soát **retention, purpose, legal hold, statutory obligations, processor contracts, data-subject rights và khả năng phục hồi** theo chính sách/luật áp dụng.
- Triển khai dashboard, audit metadata-only, cảnh báo, synthetic canary, fault injection, test matrix và một case study có dữ liệu số nhất quán.
- Tách **kết quả đã được xác minh trong phạm vi** với **những bản sao/hệ nhận không thể kiểm trực tiếp**, tránh biến thiếu quan sát thành “đã xóa”.

Bài thuộc chương **Metrics** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, có phạm vi thiết kế chính sách phân loại và tối thiểu hóa dữ liệu: kiểm kê, gắn nhãn nhạy cảm, xác định mục đích/phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa và bảo vệ logs/bản sao/test data trên toàn vòng đời. Chỉ số xóa hoàn tất không đơn thuần là một biểu đồ vận hành: nó phản ánh mức độ tổ chức **thực thi được quyết định lifecycle trên những nơi dữ liệu đã lan truyền**, trong giới hạn các nghĩa vụ giữ hợp lệ và khả năng kiểm chứng.

> **Luận điểm trung tâm:** `DELETE job success`, `HTTP 202 Accepted`, `source row deleted`, `processor ACK` và `all copies verified erased` là năm kết luận khác nhau. Một báo cáo tốt phải nêu rõ **đang đo kết luận nào**.

## 1. Deletion completion rate là gì?

**Deletion completion rate (DCR)** là tỷ lệ đơn vị nghĩa vụ xóa đã đạt **định nghĩa hoàn thành và bằng chứng cần thiết** trong một tập đủ điều kiện được xác định. Một metric phù hợp phải trả lời:

1. **Xóa cái gì?** Một record, tài liệu, subject, tenant, workflow hay yêu cầu gồm nhiều targets?
2. **Vì sao?** Hết purpose, hết retention, yêu cầu xóa có căn cứ, offboarding, correction hoặc incident response?
3. **Ở đâu?** Active DB, files, derived data, caches, logs, queue, backup, processor/subprocessor?
4. **Khi nào?** Received, due, executed, verified, snapshot/as-of và cohort boundaries.
5. **Hoàn thành theo tiêu chí nào?** Không còn serving, xóa active target, crypto-erasure, deletion attestation hay physical erase trong phạm vi xác minh?
6. **Ai xác nhận?** Source owner, target owner, vendor, independent verifier?
7. **Điều gì chưa biết?** Backup immutable, processor lower tiers, stale receipts, missing IAM/monitoring, unknown copies.

Một định nghĩa vận hành được khuyến nghị: **tỷ lệ các yêu cầu xóa đủ điều kiện trong cùng cohort đã thỏa toàn bộ target obligations bắt buộc, có evidence hợp lệ và được ghi nhận completion theo phạm vi policy tại thời điểm đánh giá**.

Không có một DCR duy nhất dùng được cho mọi tổ chức. Cần công bố **phiên bản định nghĩa** (metric contract) và báo các metric bổ sung để tránh che lấp incomplete targets.

## 2. Tại sao đếm `DELETE API` là sai?

Ví dụ một request xóa hồ sơ đã qua:

```text
Client requests delete
  -> API returns 202 Accepted
  -> DB row marked tombstone
  -> Object current version gets delete marker
  -> Search index removal queued
  -> AI/RAG vectors still serving
  -> Kafka DLQ retains old event
  -> External OCR processor has file + temporary logs
  -> Backup snapshot remains under finite retention
```

Nếu chỉ đếm `2xx responses`, dashboard có thể báo 100% dù dữ liệu vẫn còn trong kết quả tìm kiếm, retries hoặc nơi vendor. Nếu chỉ đếm `DELETE FROM table`, còn có MVCC/WAL, replicas, object versions và historical copies. **Đơn vị DCR nên gắn với request obligation và target-specific verification**, không phải một lệnh.

### Không đồng nhất “không thể thấy” với “đã xóa”

Khi không có quyền xem backup/vendor storage, phải dùng **UNKNOWN/PENDING** kèm owner và phương thức attestation hoặc nghĩa vụ chờ expiry. Đừng mặc định pass vì không query được records.

## 3. Đơn vị đo: request, subject, asset, target hay copy?

| Đơn vị | Phù hợp cho | Bẫy thường gặp |
| --- | --- | --- |
| **Deletion request** | DCR end-to-end theo business obligation | Một request gồm nhiều targets |
| **Subject** | Đánh giá thực hiện quyền của chủ thể | Một subject có nhiều requests/purposes |
| **Asset/record** | Đo data asset lifecycle | Một asset có versions/replicas |
| **Target** | Mức độ hoàn tất của từng system/recipient | Dễ bị target dễ xóa lấn át target khó |
| **Copy/version** | Object versions, cache, backup, index | Không có identity/copy inventory đầy đủ |
| **Deletion operation/job** | Kỹ thuật, retry throughput | Retry không phải request mới |
| **Processor acknowledgment** | Follow-up bên nhận | ACK không phải verified actual target |
| **Case/incident** | Governance điều phối | Một case có thể bao nhiều requests |
| **Subject-right outcome** | Compliance review theo điều kiện luật | Không phải tất cả requests đều phải được xóa |

Ví dụ: Một request có 8 targets, 7 verified và 1 pending. **Per-target rate** là \(7/8=87{,}5\%\), nhưng **end-to-end request completion = 0/1** theo policy yêu cầu đủ cả 8. Nếu target cuối là backup được giữ hợp lệ, một metric **active-data completion** có thể = 1/1 theo scope đã duyệt, còn **all-copies-erased** vẫn không được tuyên bố.

## 4. Phân biệt quyết định xóa với thực thi xóa

Một request có thể kết thúc về mặt workflow mà **không được xóa** nếu:

- Người yêu cầu không có quyền/identity không xác minh được.
- Không xác định được subject, record hoặc đúng mục đích.
- Yêu cầu trùng lặp với cùng phạm vi đã được xử lý.
- Retention obligation hoặc legal hold hợp lệ giới hạn khả năng xóa ngay.
- Dữ liệu không còn được tổ chức xử lý/không có bản đích, được xác minh.
- Một căn cứ từ chối/đáp ứng thay thế được privacy/legal đánh giá theo luật áp dụng.
- Request chỉ áp một category/purpose, không áp mọi records của người đó.
- Yêu cầu là **correction/restriction**, không phải deletion.

**Outcome của request không phải lúc nào cũng là data deletion success.** Nếu metric muốn đo nghĩa vụ phản hồi data subject, cần metric riêng như **DSR outcome resolution rate**, không tự nhập `DENIED_VALIDLY` vào numerator “data deleted”.

### Tách record chính sách

```text
Request adjudication:
  RECEIVED → VERIFIED → ELIGIBILITY_DECIDED

Eligible deletion:
  ELIGIBLE → TARGETED → DISPATCHED → VERIFYING → COMPLETE_WITH_SCOPE

Legitimate hold/exception:
  HOLD_REVIEW → RESTRICTED_PENDING_EXPIRY
  hoặc DECISION_NOT_TO_DELETE_WITH_BASIS

Request response:
  RESPONDED/COMMUNICATED (separate)
```

Hai luồng có thể chạy song song và có nghĩa vụ thời gian khác nhau.

## 5. Metric contract phải đóng đinh trước khi tính

Một metric contract nên có:

- `metric_id`, version, owner/approver.
- Business question và unit (distinct requestRef).
- Cohort selection rule, deadline/maturity semantics.
- Eligible denominator predicate và exclusion/exception policy.
- Scope of mandatory targets, snapshot/copy classification, processor/subprocessor rules.
- Decision/evidence definition của `VERIFIED_COMPLETE`.
- Partial, pending, failed, unknown, hold semantics.
- Retry/idempotency và dedup key.
- Created/received/eligible/due/completed/verified times.
- Allowed evidence source và freshness.
- Source assets, subject/tenant, purpose, retention, hold metadata refs.
- Policy version binding theo time window.
- Data source coverage, expected system inventory và reconciliation rule.
- Aggregation window/timezone/as-of cutoff.
- Correction/reopen/backfill method.
- SLO, alert thresholds và owner escalation.
- Data minimization/PII protection cho chính metrics.
- Reporting caveats và những target **chưa được quan sát**.

### Ví dụ định nghĩa ngắn

```text
Metric: deletion_completion_rate_due_cohort_v1
Unit: unique eligible deletion request
Population: requests with due_at in reporting month
Clock: due_at determined by approved applicable policy
Numerator: verified completed by due_at for all required targets
Denominator: all eligible requests due within month, including overdue
Hold: separate, excluded only if documented policy suspends eligibility
Unknown: remains in denominator as incomplete
Version: current metric contract v1, history immutable
```

Đây là mô hình cho **on-time verified completion rate**; metric overall completion có tiêu chí thời gian khác, không dùng cùng tên rồi so sánh sai.

## 6. Cohort: mẫu số ổn định theo nhóm yêu cầu

Một cohort có thể chọn theo:

1. **Received cohort:** requests được nhận trong một tuần/tháng.
2. **Eligibility-decided cohort:** requests được xác định đủ điều kiện trong kỳ.
3. **Due-date cohort:** requests có `due_at` trong kỳ.
4. **Matured cohort:** requests đã đủ thời gian theo SLA để đánh giá.
5. **Incident/offboarding cohort:** requests theo một chương trình xóa cụ thể.
6. **Target cohort:** targets đến hạn trong kỳ, không giống request-level cohort.

### Vì sao nên dùng due-date cohort cho on-time rate?

Nếu dùng tất cả requests vừa nhận hôm nay làm denominator, đa số chưa đến hạn nên tỷ lệ thấp không có ý nghĩa. Nếu chỉ dùng requests đã xử lý xong, tỷ lệ luôn gần 100% và che backlog. **Due-date cohort** có cơ sở so sánh các nghĩa vụ đã đến hạn trong cùng kỳ.

Một request có thể có multiple target due dates; deadline request end-to-end phải được xác định theo policy/legal/contract, **không lấy max(target deadlines) tự động** nếu có nghĩa vụ báo trước đó.

## 7. Điều kiện eligible và excluded phải tách

| Trạng thái quyết định | Có trong eligible deletion denominator? | Ghi chú |
| --- | --- | --- |
| `ELIGIBLE` | Có, theo cohort | Phải xóa đúng scope |
| `ELIGIBLE_OVERDUE` | Có | Không được bỏ vì trễ |
| `PENDING_EXECUTION` | Có khi đã eligible | Chưa hoàn thành |
| `PARTIALLY_VERIFIED` | Có | Không coi request-level complete |
| `VERIFICATION_UNKNOWN` | Có nếu eligible | Giữ incomplete |
| `IDENTITY_NOT_VERIFIED` | Chưa quyết định | Theo dõi intake/adjudication riêng |
| `DUPLICATE_SAME_OBLIGATION` | Không tạo request mới | Link canonical request |
| `LEGITIMATE_HOLD` | Tùy policy/legal clock; nhóm riêng | Không nói data erased |
| `VALIDLY_DENIED` | Không trong deletion rate | Nhưng phải theo dõi response |
| `OUT_OF_SCOPE` | Không trong rate nếu evidence/decision hợp lệ | Không auto mark success |
| `NOT_FOUND_WITH_EVIDENCE` | Quyết định riêng | Cần chứng minh source/scope, không đếm “xóa bytes” |
| `UNCLASSIFIED_REQUEST` | Chưa đưa vào rate chính | Báo queue/age riêng |

**Exclusions là nơi dễ “làm đẹp” metric.** Bất cứ request nào bị loại phải có `reasonCode`, decision authority, version/date và số lượng hiển thị riêng. Không tự loại incomplete requests bằng cách đổi status thành exception.

## 8. Công thức: tỷ lệ hoàn tất theo request

Đặt \(C\) là một cohort gồm các deletion requests **đã đủ điều kiện** theo contract, \(T\) là snapshot time, và \(V(r,T)\) đúng khi request \(r\) thỏa **tất cả mandatory completion criteria** trong scope và evidence có hiệu lực không muộn hơn \(T\).

\[
\operatorname{DCR}_{\mathrm{verified}}(C,T)
=
\frac{\sum_{r\in C}\mathbf{1}[V(r,T)]}
{|C|}.
\]

Với cohort request **đến hạn trong tháng**:

\[
\operatorname{DCR}_{\mathrm{on\mbox{-}time}}(C)
=
\frac{\sum_{r\in C}\mathbf{1}[V(r,t_r^{\mathrm{due}})]}
{|C|}.
\]

### Cách hiểu

- DCR verified tại \(T\): trong cohort đã chọn, bao nhiêu requests verified hoàn thành **tính đến T**, kể cả hoàn thành trễ.
- DCR on-time: bao nhiêu requests hoàn thành **không muộn hơn due_at** theo policy.
- Một request hoàn thành trễ có thể cải thiện overall eventual completion nhưng **không làm thay đổi on-time outcome lịch sử**, trừ khi due date được sửa theo quy tắc có authority.
- DCR per-target sử dụng \(Q\) là tập target obligations hợp lệ, với tử số verified targets; nó có **đơn vị và mục đích khác**.
- Không chia cho 0 và rồi báo 100%; khi cohort rỗng, ghi `N/A / NO_ELIGIBLE_REQUESTS`.

### Cần ghi số học cùng coverage

Một DCR 95% có thể đánh lừa nếu chỉ map được 50% processors. Ghi **target inventory completeness, verified method coverage và unresolved recipients** bên cạnh.

## 9. All-target completion và active-data completion

Đối với một request, bắt buộc định nghĩa target group:

- `ACTIVE_SERVING_TARGETS`: DB current rows, active object versions, search/index, cache, API-visible content.
- `DOWNSTREAM_ACTIVE`: analytics, event consumers, derived OCR/RAG/AI artifacts.
- `EXTERNAL_PROCESSORS`: vendors, partners, subprocessors theo approved data flows.
- `LOGS_AND_DIAGNOSTICS`: restricted logs và historical traces theo retention/exception.
- `BACKUP_AND_DR`: snapshots, immutable backups, disaster recovery replicas.
- `RETRY_AND_REPLAY`: queues, DLQ, CDC/outbox và delayed jobs.
- `TEST_AND_EXPORT`: dev/test/BI/manual exports/copies.
- `EVIDENCE_HOLD`: forensic/audit materials được giữ hợp lệ.

**Active-serving suppression rate** có thể đạt 100% khi tất cả API/search/cache read paths bị chặn; **request-level deletion completion** theo toàn bộ required targets có thể vẫn chưa đạt. Cũng có thể policy coi một backup không thể xóa chọn lọc là **controlled pending expiry** với restricted serving, finite retention và restore gate: được đóng **một scope đáp ứng chính sách** nếu legal/privacy/owner cho phép, nhưng **không gọi physical deletion completed ở backup**.

### Đặt tên metric thật rõ

- `active_data_deletion_verified_rate`
- `all_required_targets_completion_rate`
- `backup_expiry_reconciliation_rate`
- `processor_ack_completion_rate`
- `verified_physical_erasure_rate` (chỉ nếu evidence thực đủ)
- `deletion_request_on_time_rate`

Không đặt tất cả là `deletion_completion_rate` rồi mỗi team tự giải thích.

## 10. Điều gì được coi là một target bắt buộc?

Một target nghĩa vụ xóa phải có ít nhất:

- `requestRef` / `sourceAssetRef` / `subjectScopeRef` / `tenantRef` có quyền.
- `targetRef` và `copyType`.
- `processor/service/account/region` nếu bên ngoài.
- `operation` (DELETE/RESTRICT/RETURN/CRYPTO_ERASE/EXPIRE/QUARANTINE).
- `policyRef` / `purposeRef` / `holdRef`.
- `requiredForScope` và điều kiện kết thúc cụ thể.
- `ownerRef` / `nextAction` / `dueAt`.
- `sourceRevision`/tombstone sequence.
- `executionState` và `verificationState` tách riêng.
- `evidenceMethod`, `evidenceRef`, `verifiedAt`.
- `visibilityLimitations`/`retentionExpiry` khi có.
- `copyDiscoveryProvenance` để biết target xuất phát từ đâu.

**Một target không có ID không nên bị coi như không tồn tại.** Khi lineage chỉ ra “có thể tồn tại vendor backup” mà chưa biết target cụ thể, tạo **UNKNOWN_TARGET_SCOPE** có owner và không tự đóng.

## 11. Thứ tự trạng thái: request, execution, verification

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> IDENTITY_AND_SCOPE_CHECK
  IDENTITY_AND_SCOPE_CHECK --> REJECTED_WITH_BASIS: Invalid or out of scope
  IDENTITY_AND_SCOPE_CHECK --> HOLD_REVIEW: Obligation conflict
  HOLD_REVIEW --> RESTRICTED_ON_HOLD: Legitimate hold
  HOLD_REVIEW --> ELIGIBLE: Hold not applicable
  IDENTITY_AND_SCOPE_CHECK --> ELIGIBLE
  ELIGIBLE --> TARGET_DISCOVERY
  TARGET_DISCOVERY --> DISPATCHED
  DISPATCHED --> ACKNOWLEDGED
  ACKNOWLEDGED --> EXECUTION_IN_PROGRESS
  EXECUTION_IN_PROGRESS --> VERIFYING
  VERIFYING --> VERIFIED_COMPLETE: Required target criteria met
  VERIFYING --> PARTIAL: Some targets pending or unknown
  PARTIAL --> DISPATCHED: Retry or reconcile
  VERIFYING --> FAILED: Verified failure
  FAILED --> DISPATCHED: Remediation
  VERIFIED_COMPLETE --> REOPENED: Stale replay or newly discovered copy
  REOPENED --> TARGET_DISCOVERY
  RESTRICTED_ON_HOLD --> ELIGIBLE: Hold released
  REJECTED_WITH_BASIS --> [*]
  VERIFIED_COMPLETE --> [*]
```

**Sơ đồ chỉ mô tả các trạng thái chính**, không quy định một workflow pháp lý duy nhất. Notice/response, retention/hold và audit có thể chạy song song. Tình trạng “mở lại” sau completion cần **versioned correction/reconciliation**, không sửa lịch sử để xóa lần PASS trước đó.

### Chỉ số từ state machine

| State | Request completion numerator? | Action |
| --- | --- | --- |
| `RECEIVED` | Không | Verify scope/identity |
| `ELIGIBLE` | Không | Resolve mandatory targets |
| `DISPATCHED` | Không | Track delivery/retry |
| `ACKNOWLEDGED` | Không | Kiểm processing semantics |
| `VERIFYING` | Không | Verify all required targets |
| `PARTIAL` | Không | Owner cho target chưa xong |
| `FAILED` | Không | Retry/escalate |
| `VERIFIED_COMPLETE` | Có, nếu evidence/scope còn hiệu lực | Record completion timestamp |
| `REOPENED` | Không trong current snapshot nếu completion invalidated | Preserve previous history |
| `RESTRICTED_ON_HOLD` | Không là deleted | Hold separate policy group |
| `REJECTED_WITH_BASIS` | Không | Track resolution separately |

## 12. HTTP ACK, processor attestations và verification

| Sự kiện/bằng chứng | Chứng minh điều gì | Không chứng minh |
| --- | --- | --- |
| `POST /delete 202` | Request accepted theo API contract | Đã xóa hết |
| Queue message delivered | Worker nhận message | Worker xử lý thành công |
| Job status `SUCCESS` | Operation success theo service | Target đã absent tại read paths |
| DB row not found | Query/source scope không thấy row | WAL/backup/version khác không còn |
| Object delete marker | Current read semantics đổi | Old object versions đã purge |
| Cache invalidate requested | Lệnh invalidation gửi | Edge caches đã đồng bộ |
| Search reindex completed | Index job chạy | Mọi shards/query paths không trả dữ liệu |
| Vendor `ACK_RECEIVED` | Vendor nhận yêu cầu | Vendor/subprocessor đã hoàn tất |
| Vendor completion attestation | Vendor xác nhận target/scope | Direct physical check ở internal backups |
| Cryptographic erasure evidence | Key bị hủy theo method/scope | Mọi independent plaintext copies biến mất |
| Verified read denial | Đường phục vụ kiểm đã bị chặn | Historical copy đã bị xóa vật lý |
| Backup expiry evidence | Snapshot hết retention ở target được kiểm | Mọi bản backup khác đã xóa |

**Evidence được chọn theo target và mức assurance đã được duyệt.** Tổ chức có thể chấp nhận processor contractual attestation để hoàn tất một nghĩa vụ theo phạm vi; phải lưu **nguồn, điều kiện, giới hạn**, không “nâng cấp” nó thành direct physical verification.

## 13. Data map và copy lineage quyết định completeness

```mermaid
flowchart TD
  R["Deletion request / subject asset scope"] --> DEC["Authorization, purpose and hold decision"]
  DEC --> SRC["Source DB / object versions"]
  SRC --> A["Active API, cache and search"]
  SRC --> B["Outbox / CDC / queues / DLQ"]
  SRC --> C["BI, exports, analytics features"]
  SRC --> D["OCR / AI / RAG / vector index"]
  SRC --> E["Logs, traces, support tickets"]
  SRC --> F["External processor and subprocessors"]
  SRC --> G["Backup, replica and DR snapshots"]
  SRC --> H["Dev/test and temporary copies"]
  A --> VER["Target verification and evidence"]
  B --> VER
  C --> VER
  D --> VER
  E --> VER
  F --> VER
  G --> VER
  H --> VER
  VER --> RATE["Cohort completion and unknown coverage"]
```

Mọi edge phải mang **processing activity, purpose, category/classification, source revision, recipient và retention**. Không có edge không đồng nghĩa không có copy; shadow SaaS, manual exports và vendor internal backup có thể làm danh mục thiếu. Tỷ lệ hoàn tất cần đi kèm **copy inventory coverage**.

## 14. Legal hold, retention và ngoại lệ

Một request có thể yêu cầu xóa nhưng một phần dữ liệu phải giữ theo nghĩa vụ hợp lệ. Cần đánh giá:

- Hold source/ref, authority và áp dụng lên asset/record nào.
- Phạm vi fields/categories cần giữ, không mặc định toàn customer profile.
- Reason, valid start/end/review dates.
- Quyền truy cập trong thời gian giữ và purpose restrictions.
- Có được serving/business processing hay chỉ forensic/compliance storage?
- Retention bắt buộc của logs/financial records (nếu áp dụng).
- Backup immutable expiry và restore limitations.
- Quyết định khi hold released, retry/xóa thế nào.
- Giao tiếp với người yêu cầu theo quy định/hợp đồng.
- Quyết định loại khỏi denominator **chỉ khi metric contract định nghĩa hợp lệ**.

### Hai cách báo khác nhau

1. **Strict deletion completion:** hold giữ dữ liệu → chưa xóa, không tính completed; theo dõi hold cohort riêng.
2. **Obligation disposition rate:** request có decision hợp lệ “restricted-on-hold” có thể được coi là **resolved outcome**, nhưng đây không phải tỷ lệ data deleted.

Không tự gộp `RESTRICTED_ON_HOLD` vào `VERIFIED_DELETED` để đạt KPI đẹp.

## 15. Backup, immutable snapshots và restore

Backup có thể không hỗ trợ selective deletion ngay. Một giải pháp được duyệt có thể dùng:

- Finite backup retention/expiry và hạn chế access.
- Controlled backup keys và encryption.
- Restrict ordinary restore/use ngoài recovery purpose.
- **Restore gate** áp current deletion ledger, classification, retention, hold trước serving.
- Reconciliation of old snapshots, replicas, object versions.
- Incident/DSR evidence về copy scope, review/expiry time.
- Completion criteria riêng giữa **active serving suppressed** và **backup physical expiry**.

### Không nói “mọi bytes đã xóa” nếu backup còn

```text
Request DEL-104:
  active_database: VERIFIED_DELETED
  object_current: VERIFIED_READ_DENIED
  search_index: VERIFIED_NO_RESULT
  processor_active: ATTESTED_DELETED
  backup_immutable: CONTROLLED_PENDING_EXPIRY

Possible policy-scoped result:
  active-data-complete = true
  backup-physical-erasure = false
  all-copies-erased = false
  overall policy-completion = depends on approved contract
```

**“Depends on policy” không có nghĩa tùy tiện.** Điều kiện cần có: contract đã duyệt, legal/retention rationale, restricted access, restore protections, expiry và evidence. Nếu policy yêu cầu physical expiry ngay, request vẫn incomplete.

## 16. Reintroduction và “đã xóa rồi lại xuất hiện”

Dữ liệu có thể tái xuất hiện từ:

- CDC event trễ chứa record cũ.
- Queue retry hoặc dead-letter replay.
- Backup restore vào production.
- Cache warmup từ stale snapshot.
- Search/analytics reindex từ source không cập nhật.
- Processor replay hoặc webhook trả dữ liệu về.
- Offboarding data returned làm import lại.
- Old client synchronization conflict.
- Failed dedup/idempotency trong delete job.
- Data catalog/inventory không cập nhật source revision.

### Bất biến bảo vệ

**Delete tombstone/source revision mới phải thắng những sự kiện cũ.** Ví dụ:

```text
Revision 11: CREATE DOC-104
Revision 12: DELETE DOC-104
Replay of revision 11 after 12:
  expected = DO_NOT_RESURRECT
  log = STALE_EVENT_REJECTED
  deletion status = remains subject to target verification
```

Nếu dữ liệu tái xuất hiện sau khi báo complete, ghi **REOPENED / REGRESSION** và điều chỉnh current metric; giữ lịch sử completion từng được báo và lý do sửa, không âm thầm xóa evidence.

## 17. Số lượng requests không bằng số người hay số bản sao

Một data subject có thể gửi ba yêu cầu về cùng hồ sơ. Một request có thể xóa 50 assets; một backup chứa nhiều triệu records; một vendor giữ nhiều derived artifacts.

### Các count khác nhau

- `requests_received`: mọi request messages đến.
- `canonical_requests`: dedup nghĩa vụ.
- `eligible_requests_due`: mẫu số due-date cohort.
- `requests_verified_complete`: tử số theo scope.
- `targets_total_required`: số target obligations.
- `targets_verified`: đã đạt bằng chứng cho target.
- `subject_scope_count`: số người theo phương pháp riêng.
- `assets_deleted`: số tài sản, có thể nhiều per request.
- `copies_known_remaining`: các bản cần theo dõi.
- `unknown_target_reach`: gaps/visibility.

**Không nhân số request với số targets để ước lượng số subjects**, cũng không chia target success count cho request count.

## 18. Thời gian: received, due, executed, verified và closed

Một timeline minh họa:

```text
T0 = request received
T1 = identity/scope validated
T2 = eligibility and hold decision
T3 = deletion workflow dispatched
T4 = active DB operation executed
T5 = vendor deletion request ACK received
T6 = search/index/processor target verification
T7 = all required target criteria verified (per scope)
T8 = response/notice sent, if required
T9 = backup expiry/reconciliation event, if applicable
T10 = case administrative closure and future review
```

**Completion timestamp** dùng cho numerator phải là mốc **đủ tất cả criteria** theo contract, không phải T3/T4/T5. **Response time** có thể có nghĩa vụ riêng; không coi T8 luôn bằng T7. Với backup controlled pending expiry, T9 có thể sau scoped active completion hoặc bắt buộc trước strict full completion tùy nghĩa vụ.

### Các đồng hồ cần ghi

- `received_at`: tiếp nhận.
- `eligible_at`: được xác định đủ điều kiện.
- `due_at`: deadline được policy/luật/hợp đồng xác nhận.
- `dispatched_at`.
- `last_target_execution_at`.
- `verified_complete_at`.
- `response_sent_at`.
- `reopened_at` và `reverified_at`.
- `hold_started_at`, `hold_ended_at`.
- `last_evidence_refresh_at`.

Mọi timestamp nên có timezone, source, provenance. Không dùng database update timestamp như legal-awareness/contract deadline mặc định.

## 19. On-time rate khác overall completion rate

Giả sử cùng cohort **10 eligible requests đã đến hạn trong tháng**:

- 6 requests verified complete **trước hoặc đúng hạn**.
- 2 requests verified complete **sau hạn**, trước snapshot báo cáo.
- 1 request vẫn pending.
- 1 request vẫn unknown target verification.

Khi đó:

\[
\operatorname{OnTimeDCR} = \frac{6}{10} = 60\%.
\]

\[
\operatorname{VerifiedDCR}_{\mathrm{as\ of\ snapshot}} =
\frac{6+2}{10} = 80\%.
\]

**Cả hai đều có thể đúng**, nhưng chúng trả lời hai câu hỏi khác nhau. Nếu báo “80% đáp ứng đúng hạn” sẽ sai; nếu báo “60% đã hoàn tất” mà không nêu snapshot và late completions cũng gây hiểu nhầm.

### Cần báo thêm

- `late_verified_requests = 2`.
- `pending_requests = 1`.
- `unknown_verification_requests = 1`.
- `cohort_size = 10`.
- `on_time_completed = 6`.
- `verified_as_of_snapshot = 8`.
- `late_completion_minutes/hours` theo rule tương ứng.
- `scope/target_count` và data coverage.

Nếu một trong hai requests còn pending thực tế được hoàn tất nhưng event đến trễ, sửa báo cáo theo **audit correction có provenance**; không bịa timestamp hoặc thay ngày deadline tùy tiện.

## 20. SLA, deadline và thay đổi điều kiện đủ

Một deadline có thể đến từ:

- Privacy/data subject request obligations của luật áp dụng.
- Internal retention/deletion service policy.
- Processor/contractual deletion terms.
- Incident containment/remediation requirement.
- Offboarding hoặc migration plan.
- Backup retention/immutable expiry.
- Data classification/purpose-specific rule.

**Không có một hạn xóa chung cho mọi dữ liệu, mọi jurisdiction và mọi service.** Contract phải ghi `deadline_policy_ref` và quy tắc time/cutoff được phê duyệt.

### Pausing clock là quyết định được kiểm

Một hold hợp lệ có thể dừng hoặc thay đổi nghĩa vụ xóa, tùy chính sách/luật. Hệ thống không được tự:

- Pause clock chỉ vì worker chưa xử lý.
- Đổi `due_at` khi thấy sắp trễ.
- Exclude request vì vendor chậm trả ACK.
- Gán `LEGAL_HOLD` khi chưa có căn cứ/authority.
- Dùng một backup immutable làm lý do giữ active data phục vụ tự do.
- Tự coi default retention dài là quyền phủ quyết deletion request.

Phải giữ **original due date, revised due date, reason, authority, effective time và audit trail**. On-time metrics có thể cần **original-deadline SLA view** và **legally adjusted-deadline view** riêng để không che operations delay.

## 21. Tổng hợp target-specific state lên request-level outcome

Một request có thể có các targets:

| Target | Operation | Verification | Required? |
| --- | --- | --- | --- |
| Primary database | Executed | Verified absent at authoritative read paths | Có |
| Object storage current | Delete marker | Current read denial verified; versions review separate | Có |
| Search index | Remove job complete | Query negative across relevant shards | Có |
| Cache/CDN | Invalidate requested | One edge still serving | Có |
| Kafka DLQ | Tombstone emitted | Old replay still possible | Có |
| Processor active storage | API 202 accepted | Vendor completion ACK pending | Có |
| Processor subprocessor | Unknown | No attestation | Có hoặc unknown obligation |
| Backup immutable | Controlled until expiry | Restore gate tested, expiry pending | Theo scope |
| Audit evidence | Restricted held | Retention/hold review | Policy obligation |

### Aggregation rule

Một **end-to-end verified** request chỉ hoàn thành nếu:

1. Eligibility và required target set được xác lập bằng inventory/lineage có quyền.
2. Mọi mandatory targets có final outcomes thỏa policy contract, không còn PENDING/FAILED/UNKNOWN.
3. Evidence đáp ứng type/method/freshness/identity/version của target.
4. Không có active serving/replay path trái policy.
5. Exceptions/holds được review, không bị dùng làm generic “deleted”.
6. Completion decision do authority xác nhận, event history preserved.
7. New copy discovery sau đó có reconciliation/reopen semantics.

Nếu target set chưa chắc đầy đủ, có thể cần `COPY_SCOPE_UNKNOWN` và request **không được tự tính verified complete** theo strict metric.

## 22. Metric hierarchy: tránh một KPI che nhiều tầng

Đề xuất một cây chỉ số:

```text
Deletion Lifecycle Metrics
  ├── Intake/eligibility
  │   ├── requests_received_total
  │   ├── canonical_requests_total
  │   ├── eligibility_review_pending
  │   ├── valid_hold_requests
  │   └── validly_denied_or_out_of_scope
  ├── Execution
  │   ├── targets_dispatched
  │   ├── target_operations_executed
  │   ├── target_operation_failures
  │   └── retry_and_dlq_backlog
  ├── Verification
  │   ├── targets_verified_with_scope
  │   ├── processor_ack_pending
  │   ├── backup_expiry_pending
  │   ├── unknown_copy_targets
  │   └── verification_coverage
  ├── Outcomes
  │   ├── request_verified_completion_rate
  │   ├── request_on_time_completion_rate
  │   ├── active_serving_suppression_rate
  │   ├── all_copies_erased_verified_rate
  │   └── reopened_after_completion_rate
  └── Operational
      ├── p50/p95 time_to_verified_complete
      ├── request_age_backlog
      ├── overdue_by_owner
      ├── stale_evidence_count
      ├── targets_not_in_inventory
      └── notification_or_response_pending
```

Các chỉ số có **đơn vị/denominator khác nhau**. Ví dụ tỷ lệ target đã xong cao không chứng minh tỷ lệ request hoàn tất cao nếu mỗi request còn một backup/processor chưa xử lý.

## 23. Các nguồn dữ liệu làm mẫu số và tử số

| Nguồn | Sự thật có thể cung cấp | Giới hạn |
| --- | --- | --- |
| DSR/request intake | Canonical request, received, identity status | Không xác minh target data |
| Policy/legal registry | Eligibility, purpose, retention, hold, deadline | Không chứng minh execution |
| Data asset catalog | Source asset/category, owner/classification | Có thể thiếu shadow copies |
| Data flow/copy lineage | Downstream target mapping | Có thể stale/missing vendor internal |
| Orchestrator/outbox | Command dispatched, retries | ACK không phải target verified |
| DB audit/change feed | Tombstone/source revision | WAL/backup không tự xóa |
| Object/version inventory | Generation, delete marker, retention | CDN edge và replicas có thể khác |
| Search/cache checks | Negative serving result | Chỉ trong query/edge đã test |
| Broker/DLQ monitoring | Replay/retention state | Hidden retry queues |
| Processor APIs/contracts | Receipt/completion attestation | External visibility limits |
| Backup/DR platform | Snapshot expiry, restore constraints | Selective delete không luôn khả thi |
| Incident/forensic records | Exposure, hold, correction | Dữ liệu cần restricted access |
| Verification service | Method/result/time/evidence | Coverage và trust quan trọng |
| Metrics warehouse | Cohort, snapshots, trends | Có thể chậm, duplicate, stale |

**Không dùng bảng job statuses làm duy nhất source of truth cho verified completion**. Cần chứng cứ target layer và policy decision source.

## 24. PostgreSQL: metadata schema cho request, target, evidence

Schema dưới đây chỉ minh họa; cần bổ sung access controls, versioned relationships, immutable audit và lifecycle trong production.

```sql
CREATE TABLE deletion_requests (
    request_ref          TEXT PRIMARY KEY,
    canonical_request_ref TEXT NOT NULL,
    tenant_scope_ref     TEXT NOT NULL,
    subject_scope_ref    TEXT NOT NULL,
    request_type         TEXT NOT NULL,
    eligibility_state    TEXT NOT NULL,
    policy_ref           TEXT NOT NULL,
    deadline_policy_ref  TEXT,
    original_due_at      TIMESTAMPTZ,
    effective_due_at     TIMESTAMPTZ,
    received_at          TIMESTAMPTZ NOT NULL,
    eligible_at          TIMESTAMPTZ,
    hold_decision_ref    TEXT,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE deletion_target_obligations (
    request_ref          TEXT NOT NULL
        REFERENCES deletion_requests(request_ref),
    target_ref           TEXT NOT NULL,
    source_asset_ref     TEXT NOT NULL,
    source_revision_ref  TEXT NOT NULL,
    processor_ref        TEXT,
    copy_type            TEXT NOT NULL,
    operation_required   TEXT NOT NULL,
    required_for_scope   BOOLEAN NOT NULL,
    completion_rule_ref  TEXT NOT NULL,
    target_owner_ref     TEXT NOT NULL,
    target_state         TEXT NOT NULL,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY(request_ref, target_ref)
);

CREATE TABLE deletion_target_evidence (
    evidence_ref        TEXT PRIMARY KEY,
    request_ref         TEXT NOT NULL,
    target_ref          TEXT NOT NULL,
    evidence_method     TEXT NOT NULL,
    evidence_state      TEXT NOT NULL,
    source_ref          TEXT NOT NULL,
    verified_by_ref     TEXT NOT NULL,
    verified_at         TIMESTAMPTZ NOT NULL,
    policy_version      INTEGER NOT NULL CHECK(policy_version >= 1),
    FOREIGN KEY(request_ref, target_ref)
      REFERENCES deletion_target_obligations(request_ref, target_ref)
);

CREATE TABLE deletion_request_completion_events (
    completion_event_ref TEXT PRIMARY KEY,
    request_ref          TEXT NOT NULL
        REFERENCES deletion_requests(request_ref),
    event_state          TEXT NOT NULL,
    effective_at         TIMESTAMPTZ NOT NULL,
    recorded_at          TIMESTAMPTZ NOT NULL,
    decision_ref         TEXT NOT NULL,
    metric_contract_ref  TEXT NOT NULL,
    evidence_bundle_ref  TEXT NOT NULL
);

CREATE TABLE deletion_request_hold_history (
    hold_event_ref       TEXT PRIMARY KEY,
    request_ref          TEXT NOT NULL
        REFERENCES deletion_requests(request_ref),
    hold_decision_ref    TEXT NOT NULL,
    event_type           TEXT NOT NULL,
    effective_at         TIMESTAMPTZ NOT NULL,
    recorded_at          TIMESTAMPTZ NOT NULL,
    authority_ref        TEXT NOT NULL
);
```

### Giới hạn thiết kế

- `canonical_request_ref` cần authoritative dedup registry, không tự là đủ để chống duplicate.
- Completion event là **append-only** trong ý định; DB permissions/constraints phải thực thi.
- Hold effective history cần gắn legal/contract decision, không để worker update tùy ý.
- Target identity/version/tenant/processor/copy lineage phải được bảo vệ.
- `required_for_scope` không thể do client request tự sửa.
- `target_state` current dễ mất history; cần event log/versioning.
- Foreign keys không chứng minh target discovery đủ.
- Một target có thể có nhiều evidence theo thời gian, phải chọn authoritative latest.
- Data retention/evidence restrictions cho chính bảng.
- Partitioning/index/query latency và audit integrity tùy quy mô.

## 25. SQL: tính tỷ lệ đúng hạn từ authoritative completion facts

Giả sử hệ đã có bảng derived facts (được xây từ events, kiểm identity/policy/evidence):

```sql
CREATE TABLE deletion_request_effective_facts (
    canonical_request_ref TEXT PRIMARY KEY,
    metric_contract_ref   TEXT NOT NULL,
    eligibility_state     TEXT NOT NULL,
    cohort_due_at         TIMESTAMPTZ,
    verified_complete_at  TIMESTAMPTZ,
    required_targets_complete BOOLEAN NOT NULL,
    completion_evidence_ref TEXT,
    facts_as_of           TIMESTAMPTZ NOT NULL
);
```

Query một **due-date cohort November 2026**, tại snapshot report sau kỳ, chỉ lấy các facts đủ điều kiện đã được tái dựng đúng:

```sql
WITH cohort AS (
    SELECT
        canonical_request_ref,
        cohort_due_at,
        verified_complete_at,
        required_targets_complete
    FROM deletion_request_effective_facts
    WHERE metric_contract_ref = 'DELETION-DUE-COHORT-V1'
      AND eligibility_state = 'ELIGIBLE'
      AND cohort_due_at >= TIMESTAMPTZ '2026-11-01T00:00:00Z'
      AND cohort_due_at <  TIMESTAMPTZ '2026-12-01T00:00:00Z'
      AND facts_as_of <= TIMESTAMPTZ '2026-12-05T00:00:00Z'
)
SELECT
    COUNT(*) AS eligible_due_requests,
    COUNT(*) FILTER (
        WHERE required_targets_complete
          AND verified_complete_at IS NOT NULL
    ) AS verified_by_report_snapshot,
    COUNT(*) FILTER (
        WHERE required_targets_complete
          AND verified_complete_at <= cohort_due_at
    ) AS verified_on_time
FROM cohort;
```

### Cảnh báo về tính đúng của query

1. `facts_as_of <= cutoff` trên current table **không đủ xây snapshot as-of** nếu row sau cutoff ghi đè row cũ; production phải dùng **temporal facts/history** hoặc materialized snapshot immutable.
2. `required_targets_complete` chỉ đáng tin khi được **authorized workflow/verification** xác nhận; không tin `job_status`.
3. `verified_complete_at` phải có provenance, không dùng backdated timestamp tùy ý.
4. Những requests có hold được xử lý eligibility theo **cohort policy đã được review**; không tự loại retroactively.
5. Query không kiểm DSR response timeliness, cần metric khác.
6. Không bao gồm requests nhận mới nhưng chưa đến hạn; cần backlog/intake metric.
7. Không tự coi missing target rows là complete; copy inventory coverage phải được validate trước facts.
8. DCR on-time và verified-as-of nên chia đúng denominator `eligible_due_requests`; xử lý zero bằng `N/A`.
9. `completion_evidence_ref` chưa được kiểm trong query; factual ETL phải validate references/expiry.
10. Data subject scope vẫn cần tách tenant-level authority và restricted access.

### Vì sao không dùng `COUNT(*) WHERE status='DELETED'`?

Một request có thể chuyển `VERIFIED_COMPLETE → REOPENED` do phát hiện stale RAG copy. Nếu chỉ đọc current status, lịch sử on-time mất nghĩa và correction không được giải thích. DCR nên dựa **versioned decisions**, giữ metric snapshot history và ghi reopen/corrections riêng.

## 26. Python: hàm tính metric theo canonical requests

Mã thuần Python sau tính **on-time DCR** và **verified-by-snapshot DCR** trên dữ liệu metadata đã kiểm, không làm I/O và không tự suy legal eligibility.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

@dataclass(frozen=True)
class DeletionFact:
    canonical_ref: str
    eligible: bool
    due_at: datetime | None
    verified_complete_at: datetime | None
    required_targets_complete: bool
    reopened_at: datetime | None = None

@dataclass(frozen=True)
class DcrResult:
    eligible_due: int
    verified_by_snapshot: int
    verified_on_time: int
    pending_or_unknown: int
    eventual_rate: float | None
    on_time_rate: float | None

def calculate_dcr(
    facts: Iterable[DeletionFact],
    cohort_start: datetime,
    cohort_end: datetime,
    snapshot_at: datetime
) -> DcrResult:
    for dt in (cohort_start, cohort_end, snapshot_at):
        if dt.tzinfo is None:
            raise ValueError("TIMEZONE_REQUIRED")
    if not cohort_start < cohort_end <= snapshot_at:
        raise ValueError("INVALID_COHORT_WINDOW")

    selected: dict[str, DeletionFact] = {}
    for fact in facts:
        if not fact.eligible or fact.due_at is None:
            continue
        if not cohort_start <= fact.due_at < cohort_end:
            continue
        if fact.canonical_ref in selected:
            raise ValueError("DUPLICATE_CANONICAL_FACT")
        selected[fact.canonical_ref] = fact

    n = len(selected)
    verified = 0
    on_time = 0
    for fact in selected.values():
        done_at = fact.verified_complete_at
        if done_at is None or done_at > snapshot_at:
            continue
        if not fact.required_targets_complete:
            continue
        # This simple model treats a reopening before the snapshot
        # as invalidating current verified completion.
        if (fact.reopened_at is not None
                and fact.reopened_at <= snapshot_at):
            continue
        verified += 1
        if done_at <= fact.due_at:
            on_time += 1

    return DcrResult(
        eligible_due=n,
        verified_by_snapshot=verified,
        verified_on_time=on_time,
        pending_or_unknown=n - verified,
        eventual_rate=(verified / n if n else None),
        on_time_rate=(on_time / n if n else None)
    )

utc = timezone.utc
start = datetime(2026, 11, 1, tzinfo=utc)
end = datetime(2026, 12, 1, tzinfo=utc)
cutoff = datetime(2026, 12, 5, tzinfo=utc)
due = datetime(2026, 11, 20, tzinfo=utc)
early = datetime(2026, 11, 19, tzinfo=utc)
late = datetime(2026, 11, 21, tzinfo=utc)

fixtures = [
    DeletionFact("DEL-A", True, due, early, True),
    DeletionFact("DEL-B", True, due, late, True),
    DeletionFact("DEL-C", True, due, None, False),
    DeletionFact("DEL-D", False, due, None, False)
]
result = calculate_dcr(fixtures, start, end, cutoff)
assert result.eligible_due == 3
assert result.verified_by_snapshot == 2
assert result.verified_on_time == 1
assert result.eventual_rate == 2 / 3
assert result.on_time_rate == 1 / 3
```

### Giới hạn quan trọng

- Input `eligible` đã được **decision authority** xác định theo contract; một caller tự gắn True là không đủ.
- Một request `reopened_at` sau snapshot không ảnh hưởng snapshot lịch sử; mã mẫu không chứa full reverify history và **không đủ cho arbitrary historical backfill**.
- Nếu request được reopen rồi reverify, cần versioned completion episodes, không chỉ một boolean/timestamp.
- `pending_or_unknown` cố ý gộp cho logic đơn giản; production dashboard phải tách hai states.
- Chưa kiểm target inventory completeness/evidence validity; caller phải cung cấp **trusted effective facts**.
- Không có legal holds with pauses; phải xử lý trong cohort selection.
- Một due date khác timezone được Python so sánh nếu aware; vẫn cần time/source provenance.
- Không tái sử dụng Python sample làm quyền quyết định xóa hoặc metric compliance final.
- Không xử lý zero denominator thành 100%; dùng `None / N/A`.

## 27. Python unit tests cho cohort, deadline và dedup

Tiếp tục các definitions ở mục trước:

```python
def fact(ref, done=None, eligible=True, complete=True,
         due_at=due, reopened=None):
    return DeletionFact(ref, eligible, due_at, done, complete, reopened)

def test_late_completion_counts_eventual_not_on_time():
    data = [fact("DEL-TEST-1", late)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.verified_by_snapshot == 1
    assert result.verified_on_time == 0

def test_pending_target_keeps_request_in_denominator():
    data = [fact("DEL-TEST-2", early, complete=False)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.eligible_due == 1
    assert result.verified_by_snapshot == 0

def test_unresolved_request_does_not_disappear():
    data = [fact("DEL-TEST-3", done=None)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.eligible_due == 1
    assert result.pending_or_unknown == 1

def test_hold_not_automatically_counted_deleted():
    data = [fact("HOLD-TEST-4", eligible=False, done=None)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.eligible_due == 0
    assert result.eventual_rate is None

def test_duplicate_canonical_request_is_rejected():
    data = [
        fact("DEL-TEST-5", early),
        fact("DEL-TEST-5", early)
    ]
    try:
        calculate_dcr(data, start, end, cutoff)
    except ValueError as err:
        assert str(err) == "DUPLICATE_CANONICAL_FACT"
    else:
        raise AssertionError("Expected duplicate to be rejected")

def test_reopened_before_snapshot_is_not_current_verified():
    data = [fact("DEL-TEST-6", early, reopened=late)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.verified_by_snapshot == 0

for test in (
    test_late_completion_counts_eventual_not_on_time,
    test_pending_target_keeps_request_in_denominator,
    test_unresolved_request_does_not_disappear,
    test_hold_not_automatically_counted_deleted,
    test_duplicate_canonical_request_is_rejected,
    test_reopened_before_snapshot_is_not_current_verified
):
    test()
```

### Học gì từ tests?

- Dù job trễ hoàn tất, **on-time rate không được tăng**.
- Một missing mandatory target không được tính complete.
- Một pending/unknown eligible request **vẫn ở denominator**.
- Hold được loại **chỉ nếu định nghĩa eligibility cho phép và decision đã được kiểm**; test không chứng minh legal basis.
- Duplicate cùng canonicalRef phải resolve ở intake/ETL, không tăng tử/mẫu.
- Reopened có thể khiến current verified giảm, lịch sử cần audit correction.

Không đọc production hồ sơ để chạy các tests này; dùng synthetic facts.

## 28. JSON Schema cho deletion target verification event

Một payload metadata-only hỗ trợ event validation:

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
    "operationState",
    "verificationState",
    "policyRef",
    "observedAt"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventRef": {"type": "string", "maxLength": 100},
    "requestRef": {"type": "string", "maxLength": 100},
    "targetRef": {"type": "string", "maxLength": 100},
    "sourceRevisionRef": {"type": "string", "maxLength": 100},
    "operationState": {
      "enum": [
        "REQUESTED", "DISPATCHED", "ACK_RECEIVED",
        "EXECUTED", "FAILED", "RETRYING",
        "CONTROLLED_PENDING_EXPIRY"
      ]
    },
    "verificationState": {
      "enum": [
        "PENDING", "VERIFIED_WITH_SCOPE", "ATTESTED_WITH_SCOPE",
        "FAILED", "UNKNOWN", "NOT_APPLICABLE_WITH_EVIDENCE"
      ]
    },
    "copyType": {"type": "string", "maxLength": 80},
    "processorRef": {"type": "string", "maxLength": 100},
    "policyRef": {"type": "string", "maxLength": 100},
    "evidenceMethodRef": {"type": "string", "maxLength": 100},
    "evidenceRef": {"type": "string", "maxLength": 100},
    "observedAt": {"type": "string", "format": "date-time"},
    "verifiedAt": {"type": "string", "format": "date-time"},
    "scopeLimitationsRef": {"type": "string", "maxLength": 100}
  }
}
```

### JSON Schema kiểm được gì và không?

- Kiểm structure, enum, required fields nếu validator thực chạy.
- Không kiểm vendor attestation có thật hoặc signer hợp lệ.
- Không kiểm `VERIFIED_WITH_SCOPE` có correct method.
- Không xác định sourceRevision đã obsolete hoặc tombstone có hiệu lực.
- Không kiểm actor có quyền đổi verification state.
- Không xác định target completeness và legal hold.
- Không đảm bảo `verifiedAt` là thời điểm thực (client có thể giả).
- Không bắt buộc evidenceRef cho verified theo các conditional rules; production nên bổ sung.
- `format: date-time` behavior tùy validator.
- Không có raw payload giúp giảm exposure nhưng refs vẫn nhạy cảm.
- Mọi client events phải được **authentication, authorization, idempotency và provenance validation** trước aggregation.

## 29. YAML metric policy đề xuất

Ví dụ là **specification cần review**, không phải engine tự áp:

```yaml
deletion_completion_metric:
  metric_id: DELETION-DUE-COHORT-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-lifecycle-metrics-owner

  definition:
    unit: DISTINCT_CANONICAL_DELETION_REQUEST
    primary_measure: VERIFIED_ON_TIME_REQUEST_COMPLETION
    secondary_measure: VERIFIED_BY_SNAPSHOT_REQUEST_COMPLETION
    cohort_rule: ELIGIBLE_REQUEST_DUE_DURING_REPORTING_PERIOD
    time_zone: UTC
    denominator_zero: NOT_APPLICABLE
    pending_and_unknown_in_eligible_denominator: true
    approved_hold_eligibility_policy_ref: HOLD-ELIGIBILITY-V1
    duplicate_request_dedup_required: true
    external_request_outcome_not_equivalent_to_deletion: true

  completion:
    policy_required_target_manifest: required
    active_data_and_derived_targets: required
    external_processors_and_subprocessors: required_or_unknown
    backups_and_immutable_copies: policy_scoped_reconciliation
    per_target_evidence: required
    ACK_not_equivalent_to_verification: true
    physical_erasure_claim_requires_specific_evidence: true
    request_verified_only_when_all_mandatory_criteria_pass: true
    unobserved_copy_targets: NOT_AUTO_COMPLETE
    reintroduced_data_reopens_verification: true

  lineage:
    source_asset_and_revision: required
    tenant_and_subject_scope: required
    processing_purpose_ref: required
    classification_category_refs: required
    copy_targets_and_recipients: required
    source_tombstone_and_replay_gate: required

  evidence:
    allowed_methods_ref: DELETION-VERIFICATION-METHODS-V1
    provider_contract_scope: required_where_applicable
    timestamps_with_sources: required
    method_and_target_freshness: required
    raw_PII_in_metrics: prohibited
    audit_version_history: required

  data_quality:
    compare_source_inventory_to_target_manifest: required
    report_missing_or_unverifiable_targets: required
    preserve_late_events_and_reopened_state: required
    cohort_snapshots_immutable_or_versioned: required
    report_hold_denied_not_found_separately: true
    report_coverage_and_unknowns: true

  operations:
    owner_and_next_action_for_pending: required
    SLA_policy_ref: RISK-OWNED-DELETION-SLO
    notify_on_overdue_and_missing_evidence: true
    negative_and_restore_regression_tests: required
    synthetic_canary_tests: required
    processor_ack_age_alert: required

  governance:
    approval_ref: null
    reviewer_roles:
      - data-lifecycle-owner
      - privacy-and-legal
      - security-operations
      - service-owner
```

Giải thích:

- `state: DRAFT_FOR_REVIEW` và `approval_ref: null`: **chưa được phê duyệt**.
- `required_or_unknown` không phải “có thể bỏ qua”; cần **UNKNOWN, owner, next action**.
- `policy_scoped_reconciliation` không tự cho phép loại backups khỏi mọi metric; phải công bố scope/expiry/hold.
- `SLA_policy_ref` chỉ đến deadline/clock rules được duyệt, không tự ấn định thời hạn chung.
- `external_request_outcome_not_equivalent_to_deletion` bảo vệ khỏi tính denied/duplicate vào completion.

## 30. Manifest YAML cho một request synthetic

```yaml
deletion_request_manifest:
  schema_version: 1
  request_ref: DEL-TEST-104
  canonical_request_ref: DEL-TEST-104
  tenant_scope_ref: TENANT-TEST-A
  source_asset_ref: DOC-TEST-104
  source_revision_ref: REV-12-DELETED
  subject_scope_ref: SUBJECT-TEST-104
  purpose_ref: CASE_VERIFICATION
  classification_ref: RESTRICTED_IDENTITY
  policy_ref: DELETION-SCOPE-V3

  eligibility:
    state: ELIGIBLE
    decision_ref: DECISION-ELIGIBLE-TEST-104
    hold_check_ref: HOLD-CHECK-TEST-104
    due_at: "2026-12-01T00:00:00Z"

  required_targets:
    - target_ref: active_database
      operation_state: EXECUTED
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: DB-READBACK-TEST-104
    - target_ref: object_all_relevant_versions
      operation_state: EXECUTED
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: OBJECT-VERSIONS-TEST-104
    - target_ref: search_and_rag
      operation_state: EXECUTED
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: SEARCH-TEST-104
    - target_ref: kafka_retry_dlq
      operation_state: DISPATCHED
      verification_state: PENDING
      evidence_ref: null
    - target_ref: processor_active_file
      operation_state: ACK_RECEIVED
      verification_state: UNKNOWN
      evidence_ref: VENDOR-RECEIPT-TEST-104

  conditional_copy_targets:
    - target_ref: immutable_backup
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: PENDING
      expiry_policy_ref: BACKUP-EXPIRY-TEST-V1
      restore_gate_ref: RESTORE-GATE-TEST-104

  outcome:
    active_serving_suppression: PENDING
    all_mandatory_targets_complete: false
    physical_all_copies_erased: false
    deletion_completion_rate_numerator: 0
    owner_role: data-lifecycle-owner
    next_action_ref: RETRY-DLQ-AND-PROCESSOR-VERIFY
```

**Đây là dữ liệu giả để học**, không là bằng chứng một request thật. Đặc biệt, một `vendor receipt` trong metadata không được coi là target `VERIFIED_WITH_SCOPE`; khi DLQ và processor chưa xong, numerator request vẫn = 0 dù ba target đầu đã đạt.

## 31. Processor, subprocessor và deletion SLA

Khi data đã được chuyển cho bên thứ ba, cần phân biệt:

1. **Processor notice sent**: yêu cầu đã được gửi theo kênh/hợp đồng.
2. **Request received/accepted**: processor xác nhận tiếp nhận.
3. **Processor completed declared scope**: họ khẳng định một số targets đã xử lý.
4. **Subprocessor cascade**: các bên thứ cấp nhận data và trạng thái ra sao.
5. **Vendor backups/logs**: retention và khả năng selective erasure.
6. **Contractual attestation**: câu chữ/đối tượng/thời điểm/phạm vi.
7. **Customer-side verification**: những gì tổ chức quan sát trực tiếp.
8. **Limitations**: những bản không có quyền kiểm, legal hold/backup expiry.
9. **Post-deletion prevention**: routing/retry/replay không tạo data mới.
10. **Offboarding**: revoke credentials và deletion/return evidence.

### Metric riêng

```text
processor_request_ack_rate
  = acknowledged processor deletion tasks / tasks sent

processor_declared_completion_rate
  = processor tasks reported complete / tasks eligible

processor_verified_scope_rate
  = processor targets meeting accepted evidence criteria /
    processor targets required for metric scope
```

Ba tỷ lệ này khác nhau. Không thể lấy `processor_request_ack_rate` để báo “100% dữ liệu đã xóa ở vendor”.

### Không tự đặt universal processor deadline

Hạn có thể theo contracts, loại service, mục đích, regulation và data storage semantics. Một portal vendor có ghi “job complete in 30 days” chưa chắc bao gồm backups/subprocessors. Lưu **product/tier/account/contract version** tại thời điểm yêu cầu.

## 32. Logs, audit và retention của chính bằng chứng xóa

Xóa dữ liệu phục vụ nghiệp vụ không có nghĩa phải **xóa toàn bộ bằng chứng rằng xóa đã được yêu cầu và thực hiện**. Nhưng evidence cũng không được giữ vô hạn không mục đích.

### Nên lưu

- Opaque requestRef, sourceAssetRef, targetRef và sourceRevision.
- Policy/eligibility/hold decision refs.
- Operation/verification state và reason.
- Verified time, actor/service identity, evidenceMethod.
- Processor attestation ref và scope limitations.
- Case owner, due date và next action.
- Aggregate counts và metric version.

### Không đưa vào general metrics

- Raw hồ sơ/ảnh giấy tờ, địa chỉ, email, phone.
- Access tokens, signed URLs/cookies.
- Full OCR text, prompts, SQL bind parameters.
- Incident forensic dumps.
- Arbitrary serialized entity/debug messages.
- Sensitive backup keys hoặc vendor credentials.

### Cẩn trọng với pseudonymization

Hash subject IDs vẫn có thể linkable nếu input nhỏ hoặc cùng salt. Dùng stable opaque refs được quản lý, access-controlled lookup tách biệt và retention theo purpose. Metrics warehouse/dashboard không cần trực tiếp biết người bị xóa là ai để tính numerator/denominator.

## 33. Target verification methods và độ tin cậy

| Target | Method ví dụ | Giới hạn |
| --- | --- | --- |
| Database active | Authorized readback + tombstone/revision check | WAL/MVCC/backups ngoài scope |
| Object storage | Version-aware inventory/list+get denial | Replication/CDN/external downloads |
| Cache/CDN | Expiry/invalidation + scoped negative reads | Edge/location coverage |
| Search index | Query negative + shard/alias verification | Snapshot/rebuild/retry |
| Kafka/DLQ | Topic retention/replay guard + tombstone check | Consumer local copies |
| Analytics export | Asset copy inventory + access/expiry verification | Manually downloaded files |
| AI/RAG embeddings | Source lineage/index removal + retrieval tests | Provider eval/log/model artifacts |
| Processor active | Authenticated completion attestation + available tests | Provider internal visibility |
| Subprocessor | Cascaded evidence/contractual attestation | Lower-tier unknowns |
| Backup immutable | Expiry/restore gate/restricted use evidence | Physical erasure pending |
| Crypto-erasure | Key-destruction evidence + isolation assumptions | Other plaintext/key backups |
| Dev/test | Sanitized synthetic environment + copy purge verification | Shadow copies/backups |

### Assurance không đồng nhất

Một `readback not found` không phải proof mọi media overwritten. Một vendor `attested` không phải customer-side direct disk inspection. Một `key destroyed` có ý nghĩa theo design: các independent copies có plaintext/other keys phải được xét. Ghi đúng **scope, method, signer, confidence và caveats**.

## 34. Độ phủ và các target chưa kiểm chứng

Một DCR cao có thể do target manifest thiếu. Cần metric quality:

- `request_discovery_coverage`: requests từ mọi channels được ingest?
- `canonical_dedup_accuracy`: duplicate mapping đúng?
- `eligible_cohort_coverage`: quyết định eligibility đầy đủ?
- `mandatory_target_manifest_coverage`: mọi paths/recipients đã map?
- `processor_subprocessor_coverage`: cascade hiện tại có đủ?
- `backup_snapshot_coverage`: versions/regions/retention được xét?
- `verification_method_coverage`: target có evidence thật?
- `unknown_target_count`: không có nguồn kiểm.
- `stale_evidence_count`: evidence cũ không áp state hiện tại.
- `unregistered_copy_target_count`: phát hiện copy sau khi tính.
- `reopen_after_complete_count`: data tái xuất hiện.
- `metric_snapshot_revision_count`: corrections/backfill.

### Ví dụ diễn giải

Cohort DCR = **100% (6/6 eligible requests)** nhưng chỉ biết 3/5 downstream processors và chưa inventory backups. Đây có thể là **100% theo phạm vi hiện kiểm**, **không phải 100% all copies deleted**. Nếu contract yêu cầu target coverage đủ, metric strict phải **không xác nhận completion** hoặc báo metric invalid/incomplete cho đến khi gap được xử lý.

### Chênh lệch do thiếu dữ liệu

Nếu ETL không lấy được target rows trong ngày, **không cho request tự thành complete vì JOIN trả 0 target**. Quy tắc should be **no validated target manifest → no verified request completion**.

## 35. Data freshness, event time và backfill

Một event có thể xuất hiện muộn:

```text
09:00  Request DEL-A becomes eligible
09:20  DB deletion executes
09:45  Processor confirms deletion effective at 09:40
10:10  Verification service receives processor event
10:20  Warehouse ingests fact
11:00  Dashboard recomputes metric
```

Nếu `verified_at` được ghi từ evidence và compliance requirements cho phép, báo cáo cần nêu **observed_at vs effective_at vs recorded_at**, cách sử dụng khi đánh giá on-time và policy cụ thể về retroactive correction. Không cho vendor tự backdate để né SLA.

### Bất biến ingestion

- Event IDs/idempotency keys ổn định; retry không tạo request mới.
- State transitions được validate bởi trusted workflow.
- Source revision/tombstone sequence không cho stale events thắng.
- Late events không được xóa audit history.
- Metric snapshots immutable/versioned; corrections có reason.
- Mọi completion/evidence timestamps có source/timezone.
- Deadline changes cần authority/historical view.
- Unknown/missing source và ETL errors vẫn được báo.
- Reopened events phải cập nhật current completion theo scope.
- Không trộn cumulative event counts với cohort outcome rate.

### Temporal correctness

Một SQL join chỉ lấy `latest_current_state` rồi lọc theo historical reporting month có thể **reconstruct sai**. Cần effective-dated facts/decision history và freeze snapshots với watermark/cutoff.

## 36. Dashboard: số hoàn tất phải đi cùng việc còn tồn đọng

Một dashboard vận hành nên có những panel tối thiểu:

| Panel | Đơn vị | Cần đọc kèm |
| --- | --- | --- |
| `on_time_verified_completion_rate` | % canonical requests | Due cohort, numerator/denominator |
| `verified_completion_as_of_snapshot` | % canonical requests | Time cutoff và policy scope |
| `eligible_requests_due` | Requests | Cohort basis, exclusions/holds |
| `late_verified_count` | Requests | Hoàn tất nhưng trễ hạn |
| `pending_request_count` | Requests | Age/owner/next action |
| `unknown_verification_count` | Requests | Evidence/source gaps |
| `partial_completion_count` | Requests | Mandatory target còn thiếu |
| `hold_and_valid_denial_count` | Requests | Được tách khỏi “deleted” |
| `active_serving_suppression_rate` | % targets/requests | Không bằng all-copy erased |
| `processor_target_attestation_coverage` | % processor targets | Evidence method/contract |
| `backup_pending_expiry_count` | Targets/copies | Expiry/restricted restore |
| `verified_target_completion_rate` | % mandatory targets | Không thay request DCR |
| `reopened_after_completion` | Requests/episodes | Regression, late discovery |
| `p50_p95_time_to_verify` | Time | Population/completed-only bias |
| `overdue_by_priority_and_owner` | Counts | Sensitivity/risk-tier |
| `manifest_coverage` | % requests/assets | Unknown copy targets |
| `evidence_freshness_gap` | Counts | Last checked timestamp |
| `dedup_or_cohort_corrections` | Events | Metric version/source issues |
| `notification_response_pending` | Requests | Separate legal/customer service |
| `backup_restore_regression_findings` | Cases | Current ledger gate |

### Ví dụ báo cáo

> Cohort các yêu cầu **đủ điều kiện và đến hạn trong tháng 11** có 10 requests. Đến snapshot 05/12, 7 requests đã đạt tiêu chí xác minh theo phạm vi chính sách; 4 trong số đó hoàn tất đúng hạn. Còn 3 chưa đủ bằng chứng, và 1 request có hold hợp lệ được báo riêng, không gộp vào “deleted”.

Một câu như vậy trung thực hơn dòng duy nhất **“Deletion success 70%”** mà không phân biệt on-time, hold và target coverage.

## 37. Cảnh báo và SLO: ưu tiên rủi ro hơn chỉ số đẹp

Một tổ chức có thể cần cảnh báo khi:

- Request đủ điều kiện sắp/đã quá `due_at`.
- Target `UNKNOWN` không có owner hoặc quá thời gian triage.
- Processor ACK received nhưng không có completion evidence.
- Backup expiry/restore gate chưa được đối soát.
- Một target `FAILED` nhiều retries hoặc dead-letter tồn đọng.
- Một request bị đánh `VERIFIED_COMPLETE` dù thiếu mandatory target.
- Legal hold không có decision authority hoặc quá ngày review.
- Class RESTRICTED còn active serving sau deletion instruction.
- Old version/cache/search vẫn trả dữ liệu đã tombstoned.
- Reclassification/retention rule đổi khiến request target map stale.
- Vendor change/subprocessor mở rộng đường data flow.
- Metric ETL mất source hoặc không lấy đủ rows.
- Tỷ lệ DCR tăng bất thường sau khi số exclusions tăng.
- Reopen/correction tăng sau backup restore.
- Chuyển production data sang dev/test làm nảy sinh copy chưa nằm trong manifest.
- Incident containment cần revoke ngay, không chờ cohort report.

### Tách response và deletion SLO

**Thời gian phản hồi một yêu cầu** và **thời gian physical erasure mọi backup** có thể có nghĩa vụ khác nhau. SLA cần gắn exact activity/copy/mục đích/contract; không dùng một “xóa trong 30 ngày” mặc định cho mọi dữ liệu.

### Không tạo động lực gian lận

Nếu chỉ thưởng khi DCR vượt 99%, team có thể:

- Mark ACK là verified.
- Loại tất cả cases khó bằng exception.
- Tự đóng Unknown.
- Không discovery thêm vendor copies.
- Sửa due date sau khi trễ.
- Xóa các requests khỏi cohort.

Giám sát **quality/coverage, excluded reasons, pending age và reopen** để không biến KPI thành động lực che giấu.

## 38. Xếp ưu tiên theo classification, không chỉ request age

Một request về dữ liệu nhạy cảm có thể đòi hỏi kiểm soát nhanh:

| Tình huống | Ưu tiên điều tra | Lưu ý |
| --- | --- | --- |
| Live credential vẫn trong log sau delete | Cao, cần secret containment | Deletion + revoke, không đợi batch |
| Identity image còn public CDN | Cao, security incident review | Public exposure count liên quan |
| Contact trong email/SMS processor | Theo sensitivity, purpose, contract | Processor ACK không phải delete |
| Temporary test file synthetic | Theo test/security policy | Không mặc định personal data breach |
| RAG embedding derived từ restricted source | Cần lineage/serving kiểm | Không tự “anonymous” |
| Backup immutable bị giữ hợp lệ | Control access, restore/expiry | Tách physical pending |
| Log evidence đang legal hold | Restrict, review authority | Không xóa trái preservation obligation |
| Aggregated metrics không còn linkable | Đánh giá semantic/reidentification | Không gán xóa vô điều kiện |

**Mức classification không tự quyết lý do xóa hợp lệ.** Eligibility cần purpose/retention/rights/contract; classification giúp chọn protection/priority/verification. Một asset `RESTRICTED` còn legal hold không được xóa bất chấp authority; ngược lại, một asset `INTERNAL` hết purpose có thể vẫn phải xóa.

## 39. Fault injection cho deletion pipeline

Đừng chỉ chạy happy-path unit tests. Thử các lỗi có thể khiến DCR sai:

| Lỗi | Expected |
| --- | --- |
| Queue event gửi trùng | Một canonical obligation, idempotent |
| Worker timeout sau khi DB đã xóa | Retry-safe, không tạo false complete |
| DB transaction rollback | Không phát completion event sai |
| Object delete marker nhưng versions còn | Separate target status |
| Search reindex job 200 nhưng query vẫn thấy doc | Verification FAIL/PENDING |
| Redis cache service unavailable | UNKNOWN/retry, không auto verified |
| CDN edge một region còn old copy | Mandatory path open nếu trong scope |
| Kafka DLQ replay tạo lại record | Reopened/reconcile |
| Vendor API 202 rồi im lặng | ACK_PENDING/UNKNOWN |
| Vendor response sai contract/account | Reject mismatched evidence |
| Subprocessor đổi sau manifest | Re-discover, adjust mandatory targets |
| Backup restore dùng snapshot trước tombstone | Restore gate deny |
| Legal hold đến giữa workflow | Re-evaluate eligibility/permissions |
| Legal hold released | Requeue eligible work với audit |
| Date-time thiếu timezone | Reject/fix source, không suy |
| Source policy upgrade làm target set đổi | Version-aware re-evaluation |
| Metric job chỉ load half of targets | Coverage gap, no false completion |
| Completion event đến trước operation event | Causal validation/out-of-order queue |
| Late delete verification arrives after snapshot | Audited correction/time semantics |
| Reviewer không có quyền set VERIFIED | Authorization deny |
| Client tự ghi due_at xa hơn | Reject mass assignment |
| Processor receipt không có requestRef | Reconcile/UNKNOWN |
| Evidence vault bị mất quyền truy cập | UNKNOWN evidence, not deleted |
| Retry command tạo copy vào temp log | Incident/remediation |
| Test pipeline dùng production PII | Reject; use synthetic data |

### Tư duy kiểm thử

Một pipeline “thành công” khi vừa **đạt dữ liệu đúng trạng thái**, vừa **không làm phát sinh bản sao mới**, vừa **không tính sai metric** trong các lỗi/nhánh bất thường.

## 40. Test matrix đầy đủ cho Deletion completion rate

| ID | Kịch bản | Expected outcome |
| --- | --- | --- |
| DCR-001 | Request received, chưa verify | Không numerator |
| DCR-002 | API 202 Accepted | Không numerator |
| DCR-003 | Operation job SUCCESS, target chưa verify | Không numerator |
| DCR-004 | Đã verify 4/5 mandatory targets | Request incomplete |
| DCR-005 | 5/5 mandatory targets verified | Complete if scope/evidence valid |
| DCR-006 | One target UNKNOWN | Incomplete |
| DCR-007 | One target FAILED | Incomplete và escalate |
| DCR-008 | No target rows vì inventory lỗi | Không auto complete |
| DCR-009 | Duplicate same request | Canonical dedup, no denominator inflation |
| DCR-010 | Two independent requests cùng subject | Theo distinct obligations |
| DCR-011 | Request received hôm nay, due next month | Không ở due cohort tháng này |
| DCR-012 | Eligible overdue request | Giữ denominator |
| DCR-013 | Late verified completion | Eventual yes, on-time no |
| DCR-014 | Zero eligible cohort | DCR N/A, not 100% |
| DCR-015 | Validly denied request | Response metric, not deleted numerator |
| DCR-016 | Legal hold valid, eligibility paused | Hold cohort separately per policy |
| DCR-017 | Worker tự gán legal hold | Reject unauthorized state |
| DCR-018 | Hold expired/released | Resume review/workflow |
| DCR-019 | Backdated due date without approval | Preserve original; review |
| DCR-020 | Deadline luật/hợp đồng khác | Rule-specific clock, no hardcoded global |
| DCR-021 | Primary DB row absent | DB-specific evidence only |
| DCR-022 | MVCC/WAL vẫn có old pages | Không claim physical erase |
| DCR-023 | Object current delete marker | Version-aware check pending |
| DCR-024 | Object v2 còn readable | Required target unresolved |
| DCR-025 | CDN invalidation requested | Not verified |
| DCR-026 | CDN verified denied at tested edges | Scope-specific pass |
| DCR-027 | Search index still returns chunk | Request not complete if required |
| DCR-028 | RAG vector from deleted source still retrieved | Reclassification/deletion fail |
| DCR-029 | Analytics export cached externally | Copy target pending |
| DCR-030 | Kafka DLQ old event remains | Replay prevention required |
| DCR-031 | CDC v11 arrives after tombstone v12 | No resurrection |
| DCR-032 | Duplicate deletion event | Idempotent target processing |
| DCR-033 | Processor receives request via 202 | Only accepted |
| DCR-034 | Processor ACK_COMPLETE without scope | Verification/evidence review |
| DCR-035 | Processor attestation covers exact active target | Accepted within defined assurance |
| DCR-036 | Subprocessor missing from manifest | Inventory coverage fail |
| DCR-037 | Vendor backup unknown | Separate pending/unknown |
| DCR-038 | Immutable backup controlled pending expiry | Not physical erase |
| DCR-039 | Restore backup before current deletion ledger | Block serving |
| DCR-040 | Restored record reappears after completion | Reopen/correct metric |
| DCR-041 | Forensic evidence on authorized hold | Restrict and review, not auto delete |
| DCR-042 | Production data copied to QA for test | Security finding/copy cleanup |
| DCR-043 | Metrics log raw email/identity | No-raw data governance fail |
| DCR-044 | Hash of user email used as metrics label | Linkability assessment |
| DCR-045 | Same processor target in two systems | Scope-aware dedup, not collapse blindly |
| DCR-046 | Vendor response for wrong tenant | Reject evidence |
| DCR-047 | Target evidence expired | Reverify/review |
| DCR-048 | Verification time after due date | Not on-time |
| DCR-049 | Event ingested late but source timely | Follow approved correction clock semantics |
| DCR-050 | Current state overwrites historical snapshot | Temporal correctness fail |
| DCR-051 | Scanner loses IAM right | UNKNOWN/coverage, not zero backlog |
| DCR-052 | Unregistered archive discovered | Scope remediation/reopen |
| DCR-053 | Partial target success 90%, requests 70% | Report units separately |
| DCR-054 | Completion report only includes successful jobs | Denominator selection bias |
| DCR-055 | Request status CLOSED but notification pending | Separate DSR response metric |
| DCR-056 | Tenant scope changed after request | Reauthorize/re-evaluate targets |
| DCR-057 | Policy revision raises classification | Review effect on restrictions/copies |
| DCR-058 | Source asset no longer present in catalog | Validate no data/copies, not blind pass |
| DCR-059 | Processor contract expired during execution | Escalate/reconcile access and obligations |
| DCR-060 | SLA increased retroactively to hide delay | History and authority test fail |
| DCR-061 | Synthetic canary absent only in primary DB | Insufficient all-target evidence |
| DCR-062 | Synthetic canary absent in approved test sinks | Scoped verification only |
| DCR-063 | Physical key destroyed but independent plaintext copy exists | All-copies claim invalid |
| DCR-064 | Canceled/unverified request silently removed | Intake/eligibility integrity fail |
| DCR-065 | Unreviewed exception automatically marked resolved | Exclusion governance fail |
| DCR-066 | Reopen after reported success | Preserve history, current metric corrected |
| DCR-067 | Count completed jobs instead of canonical requests | Unit mismatch fail |
| DCR-068 | Fresh due-date cohort with many requests not yet due | Cohort membership test |
| DCR-069 | On-time and eventual rates identical by accident | Verify timestamps/definition |
| DCR-070 | 100% DCR with 30% copy inventory coverage | No all-copies claim |

### Chọn coverage theo rủi ro

Một test plan thực không nhất thiết chạy mọi tổ hợp data category × copy type × region × vendor × time. Nên chọn **paths có hậu quả cao**, kiểm các invariant cốt lõi (no resurrection, no false completion, no unauthorized purge), ghi coverage gap, và ưu tiên negative tests cho những trạng thái dễ đánh nhầm như ACK/backup/hold.

## 41. Synthetic canary: thử xóa mà không dùng dữ liệu người thật

Tạo tài sản giả:

```json
{
  "requestRef": "DEL-CANARY-TEST-104",
  "subjectRef": "SUBJECT-SYNTHETIC-104",
  "tenantRef": "TENANT-TEST-A",
  "assetRef": "DOC-SYNTH-104",
  "sourceRevision": 11,
  "classificationRef": "RESTRICTED_TEST",
  "marker": "SYNTHETIC_DELETION_CANARY_3N8",
  "fakeContact": "deletion-canary@example.test",
  "fakeSecret": "FAKE_DELETION_SECRET_3N8",
  "environment": "ISOLATED_SYNTHETIC_TEST"
}
```

### Test flow

```text
GIVEN a synthetic document at source revision 11
 AND derived copies in approved test DB, cache, search and queue
WHEN a valid deletion request is accepted
THEN the request is ELIGIBLE but not yet VERIFIED_COMPLETE

GIVEN a delete command was accepted by a test worker
WHEN database operation completes but cache still serves document
THEN request remains PARTIAL
 AND active-data completion is not claimed

GIVEN the source has tombstone revision 12
WHEN old revision 11 CDC event is replayed from synthetic queue
THEN service denies resurrection and records stale-event evidence

GIVEN processor test API returns HTTP 202
WHEN no processor completion evidence exists
THEN processor target verification remains PENDING

GIVEN all mandatory test targets pass approved verification
WHEN authoritative completion decision is recorded
THEN request counts once in verified numerator
 AND the evidence references exact target/method/time

GIVEN a synthetic backup is restored in quarantine
WHEN restore ledger indicates deleted source revision 12
THEN the old source cannot be served
 AND restore evidence shows policy/current classification applied

GIVEN a new synthetic derived copy is discovered after completion
WHEN copy obligation is confirmed required
THEN case moves REOPENED/RECONCILING
 AND current DCR and copy coverage are updated without deleting history
```

### Những giới hạn cần ghi

- Canary chỉ thử những sinks có thể quan sát; không chứng minh vendor backups thật đã xóa.
- Exact-marker search có thể bỏ sót encoded/hashed/derived data.
- Synthetic paths có thể đơn giản hơn production; ghi coverage boundary.
- Không đưa raw production data hoặc credential thật vào test.
- Backup restore test phải ở isolated/quarantine, không mở public API.
- External processors chỉ được dùng test account/contract/flow đã được phép.
- Cleanup synthetic test copies sau test theo policy, kể cả logs/DLQ.

## 42. Kiểm thử toàn vẹn metrics khi dữ liệu quan sát không đầy đủ

Giả sử pipeline nhận được 9 trong 10 target receipts; người vận hành không thể đơn giản tính **9/9 = 100%** và ghi “all deletion done”.

### Nguyên tắc

- **Expected target population** phải bắt nguồn từ approved inventory/lineage, không là “những targets đang có receipts”.
- Distinguish `DISCOVERED`, `EXPECTED`, `REQUIRED`, `NOT_APPLICABLE_WITH_BASIS`.
- Nếu thiếu record, ghi missing target với owner.
- Đặt source freshness và target evidence validity.
- Không dùng inner join làm mất unresolved requests.
- Định nghĩa error budgets và detection SLO cho scanner/ETL.
- Có reconciliation giữa request ledger, copy inventory, processor registry, backup catalog, active APIs.
- Evidence unavailable không là implicit deletion.
- Missing classifier/subject scope phải gây REVIEW/UNKNOWN, không default safe.
- Report count corrections khi mới phát hiện targets.

### SQL anti-pattern

```sql
-- SAI: chỉ đếm target đã có evidence VERIFIED;
-- nếu thiếu target record, nó biến mất khỏi mẫu số.
SELECT COUNT(*)
FROM deletion_target_evidence
WHERE evidence_state = 'VERIFIED_WITH_SCOPE';
```

Query trên là **verified evidence event count**, không phải deletion completion rate. Đếm unique requests đủ điều kiện theo authoritative registry rồi dùng **NOT EXISTS unresolved mandatory target** sau khi **target manifest completeness được chứng thực**; nếu manifest trống/thiếu thì request không hoàn thành.

## 43. Test incident response khi xóa không hoàn tất

Một lỗi xóa có thể trở thành sự cố bảo mật/quyền riêng tư nếu dữ liệu vẫn có thể bị phục vụ hoặc chia sẻ ngoài mục đích.

### Runbook

1. Xác định request/target refs và classification/purpose.
2. Đánh giá còn active/public/processor read path không.
3. Contain unsafe serving và uncontrolled egress bằng quyền được duyệt.
4. Kiểm source revision và delete tombstone.
5. Xác định missing derived copies từ search, AI/RAG, analytics, logs, exports.
6. Kiểm queue/DLQ/CDN/backups, old versions, cross-region replicas.
7. Liên hệ processor/subprocessor theo contracts; không gửi raw PII vào ticket.
8. Đánh giá legal hold/retention/incident forensic obligations.
9. Nếu đã lộ/tiếp tục xử lý trái phép, gọi privacy/legal review notifications theo luật áp dụng.
10. Re-run deletion targets/restore reconciliation với idempotency.
11. Thu scoped evidence và ghi CONFIRMED/PENDING/UNKNOWN.
12. Điều chỉnh current DCR/metrics qua versioned correction.
13. Kiểm positive/negative synthetic tests trước reopening flow.
14. Post-incident review và cập nhật inventory/ownership.

**Sửa một job không xóa historical recipient copy.** Incident closure phải tách current serving suppression và downstream data reconciliation.

## 44. Java/Spring Boot: kiểm quyền trước khi nhận completion event

Trong một hệ Spring Boot, một processor có thể gửi callback “completed”. Callback là **thông tin đầu vào**, không phải quyền trực tiếp tăng numerator.

```java
package example.deletionmetrics;

import java.time.OffsetDateTime;

public record TargetCompletionCallback(
    String requestRef,
    String targetRef,
    String sourceRevisionRef,
    String evidenceRef,
    OffsetDateTime reportedAt
) {}

public record VerifiedProcessorIdentity(
    String processorRef,
    String serviceAccountRef
) {}

public record CompletionReviewResult(
    String caseRef,
    String reviewState
) {}
```

Service boundary minh họa:

```java
package example.deletionmetrics;

public final class DeletionCallbackIntake {
    private final TargetRegistry targets;
    private final ProcessorAuthorizer authorizer;
    private final CompletionEvidenceStore evidenceStore;
    private final DeletionAudit audit;

    public DeletionCallbackIntake(
        TargetRegistry targets,
        ProcessorAuthorizer authorizer,
        CompletionEvidenceStore evidenceStore,
        DeletionAudit audit
    ) {
        this.targets = targets;
        this.authorizer = authorizer;
        this.evidenceStore = evidenceStore;
        this.audit = audit;
    }

    public CompletionReviewResult acceptCallback(
        VerifiedProcessorIdentity actor,
        TargetCompletionCallback callback
    ) {
        var target = targets.requireExpectedTarget(
            callback.requestRef(),
            callback.targetRef()
        );

        authorizer.requireProcessorForTarget(actor, target);
        target.requireMatchingRevision(
            callback.sourceRevisionRef()
        );

        var review = evidenceStore.recordPendingVerification(
            target,
            actor.processorRef(),
            callback.evidenceRef(),
            callback.reportedAt()
        );

        audit.recordProcessorReceipt(
            target.requestRef(),
            target.targetRef(),
            review.reviewState()
        );

        return new CompletionReviewResult(
            review.caseRef(),
            "EVIDENCE_REVIEW_REQUIRED"
        );
    }
}
```

### Giới hạn

Các interfaces và implementation là **minh họa, chưa biên dịch độc lập**. Production cần:

- Authenticated/mTLS/signed webhook identity, replay protection.
- Binding processorRef với đúng relationship/service/account.
- No arbitrary target IDs, cross-tenant source revision validation.
- Idempotency/duplicate callbacks, late versions and concurrency.
- Integrity, provenance, content and expiration of evidence.
- No client mass assignment of `VERIFIED_COMPLETE`, `due_at` hay hold.
- Nonblocking but durable queues, outbox/transaction handling.
- Restricted audit metadata, no raw data/credentials.
- Reviewer/verification workflow có authority và test coverage.
- Failure behavior không tự làm numerator tăng.

**Callback ACK được nhận thành công chưa phải dữ liệu đã được kiểm xóa.**

## 45. Postmortem và cải tiến DCR

Khi tỷ lệ không đạt, phân loại nguyên nhân thay vì chỉ thúc worker chạy nhanh:

| Root cause | Cải tiến khả thi |
| --- | --- |
| Target inventory thiếu | Discover copy paths từ data map/egress/backup |
| Processor ACK trễ | Contract contact/cadence/alerts |
| Retention/hold không rõ | Authorized policy decision registry |
| Object versioning | Version-aware deletion/verification |
| Queue replay tạo bản lại | Tombstone/source revision guard |
| Search/RAG chưa index xóa | Source lineage + retrieval negative tests |
| Backup restore gây hồi sinh | Quarantine + current ledger gate |
| Token/role quá quyền | Least privilege, expiry, offboarding |
| Metrics mất nguồn | Coverage/freshness/ETL alerts |
| DCR quá cao giả | Review denominator/exclusions/evidence |
| Hàng đợi review bị quá tải | Risk-based routing, staffing, bounded SLA |
| Log chứa PII | No-raw telemetry design |
| Dev/test dùng bản production | Synthetic-only QA and copy cleanup |
| Model/processor change | Change review + target manifest update |
| Incident closure quá sớm | Per-target verification and residual risk tracking |

Mỗi hành động PIR nên có owner, deadline, test/acceptance criterion, status và evidenceRef. **Không nên chỉ ghi “đã nhắc nhở đội vận hành”** khi root cause là thiếu IAM control, inventory, schema hoặc replay protection.

## 46. Bài tập tính số: cohort deletion requests giả lập

### Bối cảnh

Một nền tảng xử lý identity verification, customer contact, OCR, notification, RAG và analytics có các hệ:

- **A — Request intake:** canonicalization và identity check.
- **B — Policy/retention/legal hold:** eligibility, due times.
- **C — Source database và object store:** rows, versions, source revision.
- **D — Cache/search/RAG:** derived serving copies.
- **E — Kafka/CDC/DLQ:** delayed/replay messages.
- **F — OCR processor/subprocessor:** external file/temporary logs.
- **G — Email/SMS processor:** contact data for notifications.
- **H — Analytics warehouse:** exports/derived features.
- **I — Backup/DR:** snapshots/restore gate.
- **J — Dev/test:** synthetic fixtures only.
- **K — Evidence/verification ledger:** evidence, state versions, owners.
- **L — Metrics dashboard:** cohort and target coverage.

Mọi refs và timestamps bên dưới **đều giả định**, không phải dữ liệu một hệ thực.

### Cohort cần tính

Chọn **các canonical eligible deletion requests có effective due date trong tháng 11/2026 (UTC)**, snapshot báo cáo 05/12/2026 00:00 UTC. Hold hợp lệ trong trường hợp ví dụ làm request chưa đủ điều kiện xóa theo contract, nên báo separate hold cohort.

| Input | Eligibility / due_at (UTC) | Verified_complete_at (UTC) | Kết quả |
| --- | --- | --- | --- |
| **R01** | Eligible, 10/11 | 09/11 | Verified on time |
| **R02** | Eligible, 11/11 | 12/11 | Verified late |
| **R03** | Eligible, 12/11 | Chưa; search still serving | Partial |
| **R04** | Eligible, 13/11 | 13/11 | Verified on time |
| **R05** | Authorized hold, 14/11 prospective | Không | Hold separate; not deleted |
| **R06** | Eligible, 15/11 | Chưa; processor unknown | Unknown |
| **R07** | Duplicate của R01 | Không | Dedup canonical R01 |
| **R08** | Validly denied, outside applicable scope | Không | Request disposition, not deleted |
| **R09** | Eligible, 16/11 | 16/11 | Verified on time |
| **R10** | Eligible, 17/11 | 20/11 | Verified late |
| **R11** | Eligible, 18/11 | Chưa; mandatory backup target pending | Partial |
| **R12** | Eligible, 19/11 | 18/11 | Verified on time |
| **R13** | Eligible, due 15/12 | Chưa đến hạn | Không thuộc cohort tháng 11 |
| **R14** | Eligible, 25/11 | 01/12 | Verified late |

Giả định `verified_complete_at` là timestamp đã được kiểm đủ mandatory targets theo policy, không phải job finished. Những ngày chỉ có DD/MM đều ở năm 2026 và múi giờ UTC. Các targets backup có thể được xử lý theo điều kiện scope khác nhau, nhưng R11 **được xác định bắt buộc** nên chưa completed.

### Bài toán 1 — Xác định denominator

Cohort đủ điều kiện và đến hạn:

```text
R01, R02, R03, R04, R06,
R09, R10, R11, R12, R14
= 10 canonical requests.
```

Không đếm R05 (hold đã được phê duyệt và có điều kiện loại được xác nhận trong mô hình), R07 (duplicate), R08 (valid denial), R13 (due tháng 12). Không coi các trường hợp đó là đã xóa; báo số riêng.

### Bài toán 2 — Tử số verified as-of snapshot

Verified complete trước snapshot:

```text
R01, R02, R04, R09, R10, R12, R14 = 7.
```

\[
\operatorname{DCR}_{\mathrm{verified,\ snapshot}}
=\frac{7}{10}=70\%.
\]

### Bài toán 3 — Tử số on-time

Verified không muộn hơn due_at:

```text
R01, R04, R09, R12 = 4.
```

\[
\operatorname{DCR}_{\mathrm{on\mbox{-}time}}
=\frac{4}{10}=40\%.
\]

Ba requests hoàn thành sau hạn: R02, R10, R14. Ba requests chưa hoàn thành: R03, R06, R11.

### Bài toán 4 — Request-level vs target-level rate

Giả sử mỗi trong 10 requests eligible có **đúng 3 mandatory target obligations**. Bảy requests verified đều có 3/3 verified. Ba requests chưa complete có 2/3 verified.

Khi đó:

\[
\operatorname{TargetVerifiedRate}
=\frac{7\cdot3+3\cdot2}{10\cdot3}
=\frac{27}{30}=90\%.
\]

Nhưng DCR end-to-end as-of snapshot **vẫn = 70%**; không dùng `90% target success` thay `70% request completion`.

### Bài toán 5 — Reopen sau snapshot

Giả sử ngày 06/12, phát hiện một RAG index mandatory bị bỏ sót thuộc R04: đây là target **chưa được xác minh** nên tại snapshot mới R04 phải **REOPENED/RECONCILING**. Nếu các điều kiện của metric đòi target đó, current verified count chuyển từ 7 xuống 6:

\[
\frac{6}{10}=60\%.
\]

**Đây là thay đổi theo scope/evidence mới**, không làm giả rằng ngày 13/11 chưa từng có completion decision. Cần giữ report version cũ, correction reason, event times và separate original on-time view. Khi tái tính historical strict completeness có thể phải chú thích outcome R04 cũ không còn đủ bằng chứng; không tùy tiện sửa mọi timestamp hay xóa audit.

## 47. Bài thực hành: thiết kế hệ đo DCR end-to-end

Từ bối cảnh mục 46, người học thực hiện:

1. Viết **metric contract** cho on-time và verified-as-of.
2. Tạo bảng metadata canonical requests, eligibility/hold decisions.
3. Vẽ copy graph A→C/D/E/F/G/H/I/J.
4. Chọn mandatory targets cho identity document và contact data theo purpose.
5. Ghi source classification, sourceRevision và tombstone.
6. Phân biệt active serving suppression với backup physical expiry.
7. Định nghĩa processor ACK và accepted attestation methods.
8. Tạo SQL event tables và truy vấn due-date cohort.
9. Chạy logic aggregation bằng synthetic fixtures (trong bài chỉ thiết kế, không cần production data).
10. Kiểm request-level vs per-target metrics.
11. Thiết kế hold review và legitimate refusal paths.
12. Viết dashboard gồm numerator, denominator, backlog, excluded/unknown.
13. Bổ sung negative tests cho duplicate/out-of-order/missing target.
14. Thiết kế restore-gate test ở isolated environment.
15. Lập runbook khi RAG reintroduces old data.
16. Kiểm processor subprocessor/backup scope.
17. Thiết kế audit refs, privacy-safe metrics và evidence access controls.
18. Viết báo cáo case R04 reopened theo event/version semantics.
19. Xây 5 alerts theo severity/overdue/evidence gaps.
20. Đưa ra change-management/CI regression plan.

### Hướng giải rút gọn

| Yêu cầu | Hướng giải |
| --- | --- |
| Unit | Canonical eligible deletion request |
| Cohort | Due trong tháng 11/2026 UTC |
| Numerator on-time | 4 |
| Denominator | 10 |
| On-time rate | 40% |
| Verified as-of numerator | 7 |
| Verified as-of rate | 70% |
| Outstanding | 3 (2 partial, 1 unknown) |
| Late completed | 3 |
| Authorized hold | 1 separate |
| Duplicate | 1 alias of R01, not a new obligation |
| Validly denied | 1 separate outcome |
| Future due | R13, separate backlog |
| Per-target rate | 27/30=90% under given assumptions |
| Backup | Policy-scoped, never auto physical erase |
| Vendor | ACK≠complete; scope/attestation/visibility |
| R04 discovery | Reopen and preserve versioned metrics history |
| Audit | No raw PII, versioned evidence, actor and timestamp |

### Báo cáo giả lập

```text
Metric: DELETION-DUE-COHORT-V1
Cohort: Eligible requests due 2026-11-01 .. 2026-11-30 UTC
Snapshot: 2026-12-05T00:00:00Z
Unit: distinct canonical deletion request
Denominator: 10

Verified complete as-of snapshot: 7 / 10 = 70%
Verified complete on-time:      4 / 10 = 40%
Late verified:                 3
Incomplete:                    3
  - PARTIAL:                 R03, R11
  - UNKNOWN:                 R06

Outside due cohort:
  - Authorized hold:         R05
  - Duplicate of R01:        R07
  - Validly denied:          R08
  - Future due:              R13

Target-level illustration:
  - 27 / 30 mandatory targets = 90% verified
  - NOT equivalent to 90% request-level completion

After newly discovered R04 RAG copy (2026-12-06):
  - current verified as-of revised snapshot = 6 / 10 = 60%
  - preserve earlier report and correction history

No claim that:
  - all backups/processor copies are physically erased
  - all subjects received responses on time
  - source/target inventory has complete coverage
```

Đây là báo cáo **dữ liệu tổng hợp giả lập**, không phải kết quả vận hành của một tổ chức thật.

## 48. Danh sách câu hỏi kiểm toán trước khi công bố tỷ lệ

Trước khi báo KPI cho ban điều hành, cần hỏi:

- Đơn vị có phải canonical request?
- Cohort được xác định theo due hay received?
- Denominator có giữ overdue/pending/unknown?
- Requests trùng có được dedup bằng authority?
- Legal holds/exclusions có reason/owner/approval?
- Validly denied requests có được báo trong metric riêng?
- Completion đã xác minh theo mandatory targets?
- Target set dựa trên data lineage hiện hành?
- Có source revisions và tombstone/replay protection?
- Backup/immutable semantics có trong scope?
- Processor/subprocessor attestation có đúng product/contract/account?
- Có unknown targets hoặc shadow SaaS/test exports?
- Không có target rows có được coi là finding thay PASS?
- Evidence methods/signer/time có đủ?
- Timestamps được chuẩn hóa và deadlines approved?
- DCR on-time có tách eventual/late?
- Có versioned snapshots/backfill corrections/reopen?
- Phân vùng tenant/subject quyền truy cập đúng?
- Metrics warehouse/log có vô tình giữ raw PII?
- Dashboard có quality/coverage panels?
- Có actions/owners cho overdue/unknown?
- Có lưu target test coverage/negative results?
- Business continuity và restore gate đã thử?
- Metric version thay đổi có được annotation?
- Chỉ số có tránh khuyến khích hạ chuẩn hoàn thành?

Nếu thiếu những điều cốt lõi, cần công bố **limitation** hoặc trì hoãn khẳng định compliance full-scope, không ép một con số không có chứng cứ.

## 49. Những lỗi thiết kế Deletion completion rate thường gặp

1. **Lấy HTTP 202 làm deleted**, nhầm acceptance và completion.
2. **Lấy job SUCCESS làm all copies verified**, không kiểm target.
3. **Lấy DELETE FROM DB làm physical erasure**, bỏ WAL/backup.
4. **Object delete marker coi xóa mọi versions**, sai semantics.
5. **Cache invalidate requested coi cache không còn**, bỏ edge verification.
6. **Search job finished coi không còn output**, thiếu negative query.
7. **Kafka tombstone không kiểm DLQ replay**, dữ liệu sống lại.
8. **Source revision cũ ghi đè tombstone mới**, thiếu ordering guard.
9. **Vendor ACK received coi vendor/subprocessor xóa hết**, overclaim.
10. **Một vendor completed flag đại diện mọi product tiers**, sai scope.
11. **Không inventory shadow processors**, tỷ lệ cao giả.
12. **Không xét AI/RAG derived artifacts**, thiếu lineage.
13. **Không xét exports/test copies**, data còn ngoài production.
14. **Không kiểm logs/telemetry retention**, hidden copies.
15. **Backup immutable được coi physical purged**, sai evidence.
16. **Không có restore gate**, hồi sinh dữ liệu đã xóa.
17. **Một request 8 targets xong 7 được tính complete**, sai unit.
18. **Đếm operations/retries thay canonical requests**, phình mẫu.
19. **Đếm per-target rate rồi gọi request DCR**, làm đẹp số.
20. **Chỉ lấy requests đã đóng vào denominator**, tỷ lệ luôn cao.
21. **Loại pending vì chưa đến bước cuối**, che backlog.
22. **Không phân biệt received vs due cohort**, so thời gian sai.
23. **Tính on-time từ job dispatched**, sai mốc.
24. **Không lưu original due dates**, khó phát hiện trễ.
25. **Tự lùi deadline khi vendor chậm**, metric manipulation.
26. **Legal hold không có authority nhưng loại khỏi rate**, sai.
27. **Valid denial được tính data deleted**, đánh tráo outcome.
28. **Not-found không evidence được tính erased**, quá tin cậy.
29. **Unknown target không vào denominator**, che incompleteness.
30. **Không có target manifest mà dùng NOT EXISTS để complete**, vacuous truth.
31. **Missing ETL rows khiến request count giảm**, false improvement.
32. **Current status ghi đè history**, không đo được on-time.
33. **Late event làm reopen giả**, nhầm event/ingest time.
34. **Backdate verification để qua deadline**, sai integrity.
35. **Hết hạn evidence vẫn là verified vĩnh viễn**, thiếu freshness.
36. **Không test permission của verification service**, false negative.
37. **Test canary với dữ liệu người thật**, tạo privacy incident.
38. **Metrics dashboard chứa email/document ID**, tạo data lake mới.
39. **Hash subject ID coi anonymous**, bỏ linkability.
40. **Không báo mẫu số/cohort**, tỷ lệ không kiểm chứng.
41. **Không báo exclusions và holds**, KPI thiếu minh bạch.
42. **Không báo SLA/late count**, eventual completion che delay.
43. **Không báo target/copy coverage**, tỷ lệ 100% giả.
44. **Không có owner cho PENDING/UNKNOWN**, requests treo mãi.
45. **Không ghi processor contract revision**, attestation sai phạm vi.
46. **Dùng một global deletion deadline**, bỏ jurisdiction/purpose.
47. **Restore success được coi privacy restore safe**, nhầm.
48. **Không tách active suppression với physical erase**, overclaim.
49. **Không có re-open/correction process**, incident regression bị giấu.
50. **Chỉ tối ưu số jobs/giây**, không cải thiện target completeness.
51. **PIR chỉ nhắc nhở, không sửa policy/guardrails**, lỗi lặp lại.
52. **Nói Markdown readback đồng nghĩa Content QA/publish**, nhầm nhiệm vụ.

## 50. Câu hỏi tự kiểm tra

1. Deletion completion rate có thể được định nghĩa theo distinct canonical requests không?
2. Một request có 7/8 target verified có thể được gọi 100% end-to-end complete không?
3. HTTP 202 Accepted có chứng minh backend/processor đã xóa mọi bản sao không?
4. Eventual completion rate và on-time completion rate có thể khác nhau không?
5. Cohort due-date giúp so sánh nghĩa vụ đến hạn rõ hơn all-received snapshot không?
6. Một request đang trễ hạn có nên biến mất khỏi denominator không?
7. Một legal hold hợp lệ có tự là physical deletion không?
8. Legal hold cần thẩm quyền, scope và review date không?
9. Coi validly denied request là “deleted” có chính xác không?
10. Tỷ lệ per-target success có thể lớn hơn request-level DCR không?
11. SQL không thấy target row có tự chứng minh data không có copies không?
12. Một delete marker trên object có luôn purge noncurrent versions không?
13. Search index đã return no results trong test có chứng minh backup physical erased không?
14. Vendor ACK_RECEIVED có đồng nghĩa target verified complete không?
15. Processor attestation có thể được chấp nhận theo assurance scope có giới hạn không?
16. Một backup immutable có thể còn hợp lệ theo retention/hold dù active data đã restricted không?
17. Restore từ backup cũ có cần current deletion ledger/tombstone không?
18. Stale CDC replay có thể tái tạo dữ liệu đã xóa không?
19. Reopened case có cần history và correction event không?
20. Tỷ lệ DCR cao có tự chứng minh copy inventory đầy đủ không?
21. Missing processor evidence có nên tự coi completed vì không nhìn thấy không?
22. Nên ghi due date và verified time từ nguồn có thẩm quyền không?
23. Một request nhận hôm nay nhưng đến hạn tháng sau có thuộc due cohort tháng này không?
24. Zero eligible cohort có nên báo 100% compliance deletion không?
25. Log/telemetry, AI/RAG, DLQ và dev/test có thể là deletion targets không?
26. Có nên dùng raw production documents làm synthetic canary không?
27. Một job thử xóa chỉ nguồn chính đã đủ kiểm end-to-end không?
28. Nên báo backlog, unknowns, holds, target coverage và SLA cùng DCR không?
29. On-time DCR=40%, eventual verified=70% có mâu thuẫn không nếu đúng cohort không?
30. Bài Markdown đã ghi và readback PASS có đồng nghĩa QA chuyên môn/publish không?

**Đáp án:** Câu **1, 4, 5, 8, 10, 15–19, 22, 25, 28 và 29** là **có**. Các câu **2, 3, 6, 7, 9, 11–14, 20, 21, 23, 24, 26, 27 và 30** là **không**.

Ở câu 13, kết quả search negative là bằng chứng **theo search serving path đã thử**, không chứng minh physical erasure của backup. Ở câu 16, backup pending không có nghĩa được dùng cho processing bình thường. Ở câu 29, hai tỷ lệ dùng **hai điều kiện tử số khác nhau**.

## Thuật ngữ nhanh

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| **Deletion completion rate (DCR)** | Tỷ lệ đơn vị yêu cầu đủ điều kiện đạt completion criteria |
| **Canonical request** | Một nghĩa vụ xóa duy nhất sau dedup |
| **Cohort** | Tập requests theo quy tắc chọn và time window |
| **Due-date cohort** | Requests có deadline trong kỳ |
| **Eligible** | Đủ điều kiện xóa sau adjudication hợp lệ |
| **Denominator** | Số eligible canonical obligations trong cohort |
| **Numerator** | Số obligations đủ evidence completion theo contract |
| **On-time DCR** | Hoàn tất được xác minh không muộn hơn due_at |
| **Verified as-of DCR** | Hoàn tất được xác minh tính tới snapshot |
| **Target obligation** | Mỗi bản/đường dữ liệu bắt buộc xử lý |
| **Partial completion** | Một phần targets xong, request chưa đạt đủ |
| **Processor ACK** | Xác nhận bên nhận, không tự là target verification |
| **Scoped attestation** | Xác nhận có phạm vi/phương pháp/giới hạn |
| **Copy inventory/lineage** | Đồ thị dữ liệu active/derived/backup/recipient |
| **Legal hold** | Giữ dữ liệu theo nghĩa vụ và thẩm quyền có scope |
| **Controlled pending expiry** | Backup/copy còn được giới hạn tới hạn expiry |
| **Restore gate** | Kiểm current deletion/classification/hold trước serving |
| **Tombstone** | Dấu mốc phiên bản nguồn đã xóa, chống replay |
| **Reopened** | Case cần xác minh lại do copy/regression mới |
| **Unknown** | Thiếu evidence/visibility, không được tự PASS |
| **Metric contract** | Định nghĩa unit/cohort/criteria/version/scope |
| **Evidence freshness** | Độ mới và hiệu lực của bằng chứng xác minh |
| **Late event/backfill** | Dữ liệu sự kiện tới sau, cần time semantics |
| **Synthetic canary** | Dữ liệu giả để kiểm đường xóa mà không lộ dữ liệu thật |

## Ghi nhớ

**Deletion completion rate không phải tỷ lệ API DELETE trả thành công.** Một metric có ý nghĩa phải ghi rõ **canonical request, cohort và thời điểm chốt, điều kiện eligible/hold, mandatory target set, evidence method và scope**. Đếm **đủ điều kiện đã đến hạn** trong denominator, giữ pending/unknown/overdue, tách valid denial, duplicate và hold được phê duyệt; **không dùng những ngoại lệ để làm đẹp KPI**. Tách **on-time DCR** với **verified-by-snapshot DCR**, và **per-target success** với **end-to-end request completion**. Dữ liệu đã xóa ở primary DB vẫn có thể tồn tại tại **object versions, search/cache/CDN, queue/DLQ/CDC, logs, AI/RAG, analytics, dev/test, processor/subprocessor và backup**. ACK, job success, delete marker hay một kết quả readback không tự chứng minh mọi bản sao đã bị xóa vật lý. Với backup/hold hợp lệ, ghi **controlled pending expiry và restore gate**; không công bố all-copies-erased nếu chưa đủ bằng chứng. Bảo vệ evidence bằng opaque references và metadata tối thiểu, kiểm đúng policy/version/source revision, xử lý late events/reopen không xóa lịch sử, và dùng **synthetic canary** thay data production để test. Một dashboard tốt phải cho thấy **numerator, denominator, due cohort, late/pending/unknown, owner, copy coverage, processor acknowledgment và thời gian xử lý**. Mục tiêu không phải làm tỷ lệ đẹp, mà là **chứng minh nghĩa vụ xóa đã được thực hiện trong phạm vi nào và còn bản sao/điều kiện gì cần tiếp tục quản lý**.
