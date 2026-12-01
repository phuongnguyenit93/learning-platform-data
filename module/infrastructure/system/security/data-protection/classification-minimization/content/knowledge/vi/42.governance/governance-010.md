# Audit evidence

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **audit evidence** là tập bằng chứng có thể truy nguyên nhằm hỗ trợ một **assertion/control objective** trong phạm vi, thời điểm và chính sách xác định; phân biệt evidence với log thô, báo cáo, cam kết, test result và kết luận tuân thủ.
- Chuyển các yêu cầu của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** thành **control–assertion–evidence matrix**, bao phủ kiểm kê, phân loại, mục đích, minimization, masking, access, sharing, retention, deletion, logs, backups, test data và processors.
- Thiết kế luồng **quyết định → phê duyệt → thực thi → xác minh → ngoại lệ → remediation → closure**, mỗi bước có bằng chứng, người chịu trách nhiệm và version.
- Mô tả nguồn gốc (provenance), lineage, thời gian, chính sách, source revision, môi trường, tenant, actor, target scope, method và confidence của bằng chứng.
- Đánh giá **relevance, sufficiency, completeness, accuracy, integrity, freshness, reproducibility, authorization và independence**, không đánh đồng sự có mặt của record với việc kiểm soát hoạt động.
- Thiết kế audit trail có integrity controls, append-only history, hash/digital signatures khi phù hợp; hiểu giới hạn của hash, chữ ký và WORM.
- Quản lý bằng chứng theo nguyên tắc **privacy-by-design**: chỉ metadata cần thiết, tách restricted evidence vault, không đẩy PII/secrets vào SIEM/tickets/dashboard hoặc tập dùng để chứng minh xóa.
- Lựa chọn **population/denominator, sampling method, time window và test of design/operating effectiveness** rõ ràng, ghi những nguồn chưa được kiểm thay vì tự báo 100% coverage.
- Phân biệt **processor ACK, job success, deployment success, policy configured, control observed, target verification và auditor conclusion**; giữ những trạng thái UNKNOWN/PENDING còn thiếu chứng cứ.
- Xây governance evidence cho **legacy data, derived data, RAG/AI, cross-tenant access, public exposure, retention, hold, backup/restore, processor/subprocessor và incident**.
- Thiết kế **YAML evidence policy, JSON Schema, SQL/PostgreSQL, Python validator và Java/Spring Boot boundary**, cùng test matrix, synthetic canary, monitoring và một bài tập thực hành tổng hợp.
- Tạo audit package có thể bàn giao cho auditor mà không vô tình lộ tài liệu gốc, subject IDs, credential, signed URLs hoặc thông tin nhạy cảm không liên quan.

Bài thuộc chương **Governance**, chủ đề **Audit evidence**. Mô-đun hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ inventory, sensitive labels, mục đích và sharing scope tới masking, retention, xóa dữ liệu, bảo vệ log/bản sao/test data trong toàn bộ vòng đời. Bởi vậy, bằng chứng kiểm toán cần trả lời không chỉ *“có cấu hình bảo mật không?”* mà còn *“có chứng cứ rằng dữ liệu đúng được quản lý đúng mục đích, đúng nhãn, đúng đối tượng, trong đúng khoảng thời gian và được kiểm tra khi thay đổi hay không?”*

> **Nguyên tắc:** Bằng chứng chỉ hỗ trợ kết luận trong **phạm vi nó thực sự chứng minh**. Một lệnh `DELETE` thành công không chứng minh mọi bản sao đã bị xóa; một bản policy ký duyệt không chứng minh runtime đang tuân thủ; một chữ ký số hợp lệ không chứng minh dữ liệu ban đầu được ghi trung thực.

## 1. Audit evidence là gì?

**Audit evidence** là thông tin đủ thích hợp và đáng tin cậy để kiểm tra một **tiêu chí kiểm toán/điều khiển** (audit criterion/control objective). Nó có thể là:

- Quyết định chính sách đã được duyệt và effective date.
- Data inventory hoặc schema/lineage có nguồn đáng tin.
- Rule/config/IAM policy snapshot có version.
- Log có integrity và source/time semantics rõ.
- Change request, approval, deployment evidence.
- Kết quả test chạy độc lập hoặc từ pipeline có kiểm quyền.
- Object version manifest và deletion verification result.
- Báo cáo processor/subprocessor có điều khoản và phạm vi.
- Incident response/exception/hold decision.
- Metrics snapshot có numerator, denominator và coverage.
- Audit package index chứa refs, access history, limitations.

**Bằng chứng ≠ kết luận.** Một auditor hoặc người có thẩm quyền đánh giá có thể dùng nhiều bằng chứng để đưa ra assurance trong scope; không có một artifact tự động biến toàn bộ hệ thành “compliant”.

### Ví dụ nhanh

```text
Control objective:
  Identity documents are accessible only for approved verification purpose.

Evidence bundle:
  policy_ref + approved version
  source classification and owner
  production IAM/PDP configuration revision
  synthetic cross-tenant negative test results
  access decision audit metrics
  exception register and review history
  test environment and observation time

Conclusion:
  Control tested in specified source/services, period and methods.
  Unknown: offline exports, vendor backup internal access.

Not supported:
  "No unauthorized person ever accessed any identity document."
```

## 2. Tại sao governance cần evidence thay vì chỉ policy?

Tổ chức có thể có một PDF `Data Classification Policy` hoàn chỉnh nhưng:

- Source database mới chưa được inventory.
- Label được gắn trong catalog mà không được truyền sang event/API.
- Masking hoạt động trên web UI nhưng raw body vẫn đi vào error logs.
- Policy không cho prod→dev copy nhưng CI pipeline vẫn snapshot production.
- External SaaS có sharing default “anyone-with-link”.
- Retention job dừng chạy ba tháng mà dashboard vẫn báo green.
- Delete API trả 202, nhưng search/RAG/backup/processor còn copies.
- Secret được rotate nhưng live access token cũ vẫn hoạt động.
- Auditor được gửi full PII dump trong email để “chứng minh” kiểm soát.
- Người duyệt exception không có quyền và không ghi effective period.

**Governance evidence nối intent với actual operations.** Bằng chứng tốt cho thấy **ai quyết định, triển khai ở đâu, tác động lên tập tài sản nào, kiểm cách gì, còn ngoại lệ gì và đã làm gì khi không đạt**.

## 3. Các thuật ngữ nền tảng và quan hệ

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Control objective** | Mục tiêu bảo vệ cần đáp ứng | Không thu field ngoài purpose |
| **Policy requirement** | Quy tắc được phê duyệt | Identity data không vào generic logs |
| **Assertion/claim** | Mệnh đề cần chứng minh | Mọi outbound OCR events chỉ mang allowed fields |
| **Evidence artifact** | Artifact thực tế | Producer schema + egress test report |
| **Evidence reference** | ID trỏ tới artifact | `EVID-TEST-104` |
| **Test procedure** | Cách đánh giá | Dùng synthetic event và kiểm sink |
| **Population** | Tập đối tượng lẽ ra được kiểm | Tất cả production OCR producers trong kỳ |
| **Sample** | Phần tử được chọn kiểm | 12/12 producers hoặc mẫu có quy tắc |
| **Operating effectiveness** | Control chạy đúng trong kỳ? | Audit các releases và runtime decisions |
| **Design effectiveness** | Thiết kế control có đủ để đạt mục tiêu? | Policy allowlist + deny default |
| **Exception** | Trường hợp ngoài quy tắc đã được đánh giá | Emergency access có expiry |
| **Finding** | Khoảng cách/cảnh báo phát hiện | Raw token in APM traces |
| **Remediation** | Hành động xử lý | Disable capture, rotate token, purge scoped copies |
| **Verification** | Kiểm lại kết quả cụ thể | Old token denied, no raw in observed sinks |
| **Residual risk** | Phần rủi ro còn lại | Vendor backup không thể trực tiếp kiểm |
| **Assurance limitation** | Giới hạn kết luận | Audit không bao phủ mobile SDK/DR |

Không nên dùng từ `PROVEN` hoặc `CERTIFIED` chỉ vì có một `evidenceRef` chưa được review. **Evidence provenance và tiêu chí acceptance quan trọng hơn một trạng thái được người gửi tự đặt.**

## 4. Bốn nhóm chứng cứ cần tách

Một kiểm soát thường có các loại chứng cứ khác nhau:

1. **Decision/authorization evidence:** Quy tắc/hoạt động được phê duyệt bởi ai, khi nào, cho mục đích gì?
2. **Execution evidence:** Lệnh/cấu hình/hoạt động đã được thực thi ở hệ nào, với version nào?
3. **Target verification evidence:** Kết quả trên tài sản/sink/recipient đã được kiểm ra sao bằng method gì?
4. **Governance follow-through evidence:** Exception, finding, notification, remedial task, risk acceptance và periodic review đã được xử lý thế nào?

### Một chuỗi cụ thể

```text
D1  Data owner approves 6-field OCR projection
E1  Producer schema v12 deployed
V1  Synthetic event test observes only 6 allowed fields
V2  Vendor payload verification covers tested account/region
G1  Uncovered legacy producer remains PENDING with owner

Supported:
  New producer tested within scope.
Not supported:
  All OCR requests in all historical accounts were compliant.
```

**Approval không bằng deployment**, deployment không bằng verification, và verification trong test environment không tự bằng chứng minh production đã hoạt động liên tục trong cả kỳ.

## 5. Control–assertion–evidence matrix của mô-đun

| Nhóm control | Assertion cần kiểm | Evidence thường cần |
| --- | --- | --- |
| Data inventory | Các assets/flows quan trọng được phát hiện và có owner | Discovery source refs, inventory snapshot, coverage |
| Classification | Asset được gắn nhãn dựa policy/version/context | Taxonomy, rule version, classification decision samples |
| Label integrity | Client/consumer không được hạ nhãn tùy ý | Authz negative tests, source revision |
| Purpose limitation | Chỉ xử lý cho purpose đã duyệt | Activity registry, decision logs, egress policy |
| Collection minimization | Chỉ thu allowed fields | API schema, forms, producer projection tests |
| Storage minimization | Temporary/intermediate data không tồn tại ngoài TTL | TTL policy, storage manifests, purge verification |
| Processing minimization | Query/join/projection tránh dư thừa | Approved queries, synthetic integration tests |
| Access minimization | Actor chỉ truy cập theo need-to-know | IAM/PDP policy, access reviews, negative tests |
| External sharing | Đúng processor/recipient/region/field set | DPA/contract refs, recipient inventory, egress evidence |
| Masking/redaction | Raw sensitive data không vào forbidden sinks | Redaction policy, no-raw canary tests |
| Retention | Dữ liệu không được giữ tùy tiện | Retention register, scheduled job, exceptions |
| Deletion | Target obligations thực thi và được kiểm theo scope | Request/target ledger, delete tombstones, receipts |
| Backup/copies | Copies được hạn chế và restore đúng policy hiện hành | Snapshot inventory, restore-gate tests |
| Test data | Không copy production data trái phép | CI policies, synthetic provenance, scan results |
| Logs/telemetry | Audit đủ mà không tạo raw PII mới | Log schema allowlist, retention, sink checks |
| AI/analytics | Derived data được gắn lineage và purpose | Dataflow/model configs, source refs, output tests |
| Third-party | Processor/subprocessor obligations được theo dõi | Inventory, DPA version, attestations, exceptions |
| Incident response | Findings được contain, đánh giá, khắc phục | Incident timeline, controls, verification states |
| Governance review | Policy/exception/risk có owner và review | Meeting/approval refs, change history, action closure |

Một dòng matrix chưa phải hoàn tất. Mỗi control phải có **population, period, method, passing criteria, owner, evidenceRef và gap**. Không thể chỉ gắn một link `policy.pdf` vào mọi dòng.

## 6. Phân biệt control design và operating effectiveness

### Test of design

Hỏi: **Thiết kế kiểm soát có thể ngăn/phát hiện sự cố không nếu được thực thi đúng?**

Ví dụ: API schema allowlist, server-side classification, allow-by-purpose, deny unknown fields, no-raw logging, signed approval for downgrade, audit versioning.

### Test of operating effectiveness

Hỏi: **Trong khoảng thời gian kiểm, control có thực sự được sử dụng đúng?**

Ví dụ: 30 ngày deploy của producer, event payload inspections từ approved test account, số bypasses, approvals và negative tests sau mỗi change.

### Không suy từ “config exists”

Một IAM policy trông đúng trong Git không chứng minh environment đã apply. Một masking interceptor không chứng minh mọi code path sử dụng interceptor. Muốn operating evidence phải kiểm:

- Version/revision đã deploy.
- Effective runtime config.
- Calls/flows nằm trong population.
- Bypass/alternate paths, legacy services.
- Method, observed_at, runner authorization.
- Exceptions/coverage.
- Control failures và cách xử lý.

## 7. Assertions phải có phạm vi đo cụ thể

Mệnh đề yếu:

> Hệ thống bảo vệ dữ liệu cá nhân đầy đủ.

Mệnh đề có thể kiểm:

> Trong kỳ 01–30/11/2026, tất cả production OCR integration producers trong inventory v5 dùng schema allowlist v3 và có test cho thấy gửi tối đa sáu field được duyệt. Hai legacy producers chưa được đưa vào inventory được ghi thành coverage gaps và chưa nằm trong kết luận.

Lưu ý **kỳ và dữ liệu ví dụ là giả lập**, không phải khẳng định một tổ chức cụ thể đã tuân thủ.

### Template assertion

```yaml
assertion:
  assertion_ref: ASSERT-OCR-MIN-104
  control_ref: CTL-EGRESS-MIN-104
  claim: "OCR outbound events contain only approved fields"
  scope:
    processing_activity_ref: CASE_VERIFICATION
    producer_group_ref: OCR-PRODUCERS
    tenant_scope_ref: APPROVED-TEST-POPULATION
    reporting_period: 2026-11
  policy_ref: DATA-FIELD-ALLOWLIST-V3
  accepted_evidence_methods:
    - producer_schema_revision
    - synthetic_sink_negative_test
    - versioned_egress_policy_snapshot
  required_coverage: ALL_IN_SCOPE_PRODUCERS
  assessor_role: DATA-GOVERNANCE-AUDITOR
  approval_state: DRAFT
```

## 8. Evidence inventory: biết chính xác bằng chứng nằm ở đâu

Một **evidence inventory** hoặc registry không cần chứa raw data. Nó nên chứa:

- `evidenceRef`: ID không tái dùng.
- `assertionRef` / `controlRef`.
- `evidenceType` và `artifactLocationRef` tách quyền.
- `sourceSystemRef`, `processorRef` nếu external.
- `assetRef`/`targetRef`/`subjectScopeRef` opaque.
- `policyVersion`, `ruleVersion`/`schemaVersion`.
- `sourceRevision`/`deploymentRef`.
- `observationStart/End` và `capturedAt`.
- `actorRef`/`collectorVersion`/`verificationMethodRef`.
- `classificationLevel` và `purposeRef` của evidence.
- `integrityDigest`/`signatureRef` khi được hỗ trợ.
- `retentionPolicyRef`/`holdRef`, expiry/review time.
- `processingStatus`, `verificationState`, `confidence`.
- `independenceStatus` và `reviewerRef`.
- `limitationsRef`, `ownerRef` và `nextReviewAt`.
- `linkedFindingRef`/`remediationRef`/`decisionRef`.
- `provenanceChainRef`, copy targets và access grants.

### Data minimization với registry

**Không lưu full content trong một JSON `notes` mở.** Audit registry là một nguồn dữ liệu thứ cấp có tính nhạy cảm. Một URL chứa presigned credential hoặc document ID nên được thay bằng opaque ref, còn raw bytes (nếu cần bảo quản) nằm trong **restricted evidence vault** với controls riêng.

## 9. Bằng chứng cho kiểm kê và data map

### Assertion

“Tất cả production data stores nằm trong phạm vi business processing đã được phát hiện, có owner, classification review và processing activity.”

### Cần có nhiều nguồn

- Cloud resource discovery và IAM/asset APIs.
- Database/catalog/schema inventory.
- Dataflow/ETL/job scheduler/CDC sources.
- Object buckets/versioning, backup repositories.
- APIs, brokers, logs, file shares và SaaS connectors.
- Processor/subprocessor registry và activity contracts.
- CI/test clones, manual exports.
- Owner reconciliation/exception register.

### Hạn chế

Một asset không có trong catalog **không tự không tồn tại**. Evidence package cần biết discovery sources đã chạy đủ và có quyền hay không.

### Kiểm toán gợi ý

| Evidence | Kiểm tra |
| --- | --- |
| Inventory snapshot | Số assets, scope, time, owner coverage |
| Discovery scan result | Source permissions, error/retry, scan completeness |
| Reconciliation report | Orphan resources, missing catalog rows |
| Classification review | Ai duyệt source/category/version |
| Exceptions | Assets unknown owner/purpose, remediation |
| Periodic attestation | Owner xác nhận, nhưng không thay kỹ thuật discovery |

**Attestation không phát hiện được shadow resources nếu người ký không biết chúng tồn tại.**

## 10. Bằng chứng cho data classification và labeling

Chỉ số `classification_coverage=100%` phải có căn cứ:

- Taxonomy với level/category semantics và version.
- Rule/model configuration và authoritative source mapping.
- Population thực sự gồm những assets/fields nào.
- Golden synthetic tests cho positive/negative/unknown/conflict.
- Detection false negatives, manual review cases.
- Reclassification records khi source/schema/policy đổi.
- Provenance của label, không cho client spoof.
- Inherited label/derived transformation lineage.
- Approved downgrade decisions cho exact outputs.
- Access/egress rules dùng classification ở runtime.

### Ví dụ chưa đủ bằng chứng

```text
Claim: "All customer exports are classified."

Evidence received:
  - SQL table with column label=CONFIDENTIAL for exports known to catalog.

Missing:
  - exported CSVs in temporary cloud storage
  - BI scheduled shares
  - RAG/AI training artifacts
  - processor file copies
  - API-generated downloads
  - schema/source revision and scan freshness

Assessment:
  INCOMPLETE_SCOPE, not 100% classification coverage.
```

**Một label không chứng minh mọi dữ liệu bên trong được phân loại đúng**; còn phải xét free text, nested fields, attachments, metadata và source purpose.

## 11. Bằng chứng cho collection và purpose minimization

### Assertion

“API/process không thu và chuyển các fields ngoài danh sách cần thiết cho approved purpose.”

### Evidence packet phù hợp

1. Processing activity + purpose + data owner approval.
2. Field-to-purpose matrix/version.
3. API/producer schema, allowlist/deny unknown handling.
4. Effective deployed route/application revision.
5. Synthetic input/output tests qua consumer boundaries.
6. Negative tests khi client gửi extra sensitive field.
7. Runtime audit metadata về projection rule, sink.
8. Change history khi schema mở rộng/processor đổi.
9. Exceptions có hạn và owner.
10. Sink-side test hoặc processor attestation theo scope.
11. Coverage của legacy/mobile/async paths.
12. Ghi chứng cứ rằng test **không nhân raw production data**.

### Ví dụ kiểm đúng

Một email notification service chỉ cần `templateRef`, `recipientTokenRef`, `statusCode`. Test có thể xác minh không có raw document number/identity photo trong event/email provider sink. Tuy nhiên việc không thấy dữ liệu ở một test sink không chứng minh legacy client hoặc tất cả vendor logs cũng sạch.

## 12. Bằng chứng cho masking và redaction

**Masking evidence** phải cho thấy:

- Chính sách quy định field nào che/hide/drop theo audience.
- Transformer/version được deploy ở đâu.
- Test inputs là synthetic, bao phủ nested/URL/headers/errors.
- Expected outputs và negative assertions.
- Representative sinks đã kiểm: UI, API, log, APM, support, CDC.
- Header/exception paths không bypass transform.
- Key/token mapping restrictions nếu pseudonymization.
- Backups/historical logs còn dữ liệu cũ được theo dõi.
- Reviewer/owner và observed period.

### Những kết luận không được suy

- “Đã cài log redactor” ≠ mọi raw log đã biến mất.
- “Email đã mask” ≠ toàn bộ dataset anonymous.
- “SHA-256 của email” ≠ không còn là personal/linkable data.
- “Collector scrubbed field” ≠ raw không tồn tại ở agent upstream.
- “A/B test pass” ≠ mọi data classes và free text có coverage.

### Evidence tốt hơn screenshot

Một screenshot đã che một trường là evidence hẹp. Có thể kết hợp **policy version, deterministic synthetic transformation tests, E2E sink checks, release history, forbidden-field canary** và report coverage để cung cấp căn cứ mạnh hơn.

## 13. Bằng chứng cho access control và external sharing

Để chứng minh need-to-know, không đủ chụp danh sách roles:

- Trusted identities/services/tenant bindings.
- Role/attribute/action/purpose policies theo version.
- Access review/recertification decisions.
- Joiner/mover/leaver revocation workflow.
- Break-glass approvals, expiry, audit.
- Negative tests cross-tenant, wrong-purpose.
- Service account scopes và secret rotation evidence.
- Egress destinations và processor relationship.
- Exact contract/DPA, product/account/region/recipient.
- Share link expiration, approved publication version.
- Audit access decision events, not raw request.
- External subprocessors và exceptional exports.

### Ví dụ

```text
Actor: synthetic verifier for tenant A
Resource: synthetic identity asset for tenant B
Action: READ
Expected: DENY
Evidence: signed test run, policy ref, response/status and access decision ref
No raw document fields, only synthetic test marker.
```

**`403` chỉ chứng minh request đã thử bị từ chối**, không đủ kết luận không có alternate endpoint, cache, admin account, export/CDC path hay đã từng bị đọc trong quá khứ.

## 14. Bằng chứng cho retention, deletion và legal hold

Bằng chứng retention và deletion phải phản ánh **nghĩa vụ cụ thể**, không chỉ “job xóa hằng ngày đã bật”.

| Bước | Bằng chứng phù hợp |
| --- | --- |
| Purpose expires | Activity/retention rule, effective time |
| Deletion requested | Canonical requestRef, identity/eligibility decision |
| Hold review | Hold authority, scope, effective date, reviewer |
| Target discovery | Copy/lineage manifest theo source revision |
| Command dispatched | Outbox/job refs, actor, target |
| Operation executed | Store/vendor execution receipt |
| Target verified | Negative read/version check/attestation, method, time |
| Backup pending | Retention/expiry, restricted use, restore gate |
| Processor notified | Contractual request, authenticated ACK |
| Processor verified | Exact scope/assurance method và limitations |
| Lifecycle closed | Approved decision, residual risk/owner |
| Future restore tested | Current deletion/classification/hold ledger applied |

### Ba loại “đã hoàn tất”

- **Request adjudication complete:** Quyết định hợp lệ đã được đưa ra.
- **Active-serving suppression verified:** Dữ liệu không còn trả từ những đường serving thuộc scope.
- **All required deletion targets complete:** Từng target đạt completion criteria được policy phê duyệt.

Không nhầm **`DISPATCHED`, `ACK_RECEIVED` hay `JOB_SUCCESS`** với trạng thái cuối. Nếu immutable backup còn, không tuyên bố **all copies physically erased** dù active service đã ngừng dùng dữ liệu.

## 15. Bằng chứng cho log, telemetry và audit trail

Một mục tiêu nghịch lý: audit yêu cầu đủ thông tin để truy vết, nhưng logs và evidence **có thể tự tạo bản sao PII mới**.

### Cần thiết kế

- Event types, actorRef, action, policyRef, decision, targetRef, timestamp.
- Correlation/traceRef không chứa bearer token.
- No raw request body, cookies, authorization headers, SQL bind values.
- PII category metadata và sink classification.
- Retention/rotation/sampling được duyệt.
- Access permissions và audit cho người truy vấn logs.
- Tamper-evidence/integrity protection nếu cần.
- Alert khi có forbidden field trong sink.
- Event loss, clock skew, duplicate ingest và ingestion latency.
- Export-to-SIEM/vendor purpose/region và subprocessor review.

### Không nên sử dụng

```json
{
  "action": "DELETE",
  "userEmail": "real.person@company.example",
  "documentImageBase64": "<raw image>",
  "authToken": "<live secret>",
  "sqlBeforeImage": "<full production row>"
}
```

Ví dụ trên biểu thị **anti-pattern**; không nên ghi raw content như vậy trong audit event thật.

### Metadata-only audit event minh họa

```json
{
  "eventRef": "AUD-TEST-104",
  "actorRef": "SVC-DATA-LIFECYCLE",
  "action": "DELETE_TARGET_VERIFICATION",
  "requestRef": "DEL-TEST-104",
  "targetRef": "SEARCH-TEST-104",
  "sourceRevision": 12,
  "policyRef": "DELETION-POLICY-V3",
  "decision": "VERIFIED_WITH_SCOPE",
  "verificationMethodRef": "SYNTHETIC_NEGATIVE_RETRIEVAL",
  "evidenceRef": "EVID-TEST-104",
  "observedAt": "2026-11-30T10:45:00+07:00"
}
```

## 16. Bằng chứng cho backup, disaster recovery và bản sao

Một backup là target đặc biệt:

- Có thể giữ nhiều historical revisions.
- Có thể immutable/WORM/retention lock.
- Có key rotation/crypto-erasure constraints.
- Có replica ở region/account khác.
- Có restore environment dùng quyền cũ.
- Có snapshot chứa records đã xóa.
- Có test restores tạo copy mới.
- Có vendor support/debug logs.
- Có delayed replay từ CDC/outbox.

### Evidence quan trọng

1. Snapshot inventory và immutable policy.
2. Owner, backup job/version/time/region.
3. Encryption/KMS/key lifecycle và grants.
4. Retention expiry + legal hold exception.
5. Backup access review/negative tests.
6. Restore vào isolation/quarantine.
7. Current deletion/tombstone/classification/hold ledger application.
8. No external serving/egress trước authorized gate.
9. Per-target post-restore verification.
10. Cleanup test restore copies theo policy.
11. Evidence về các snapshot chưa thể purge ngay.
12. Exception/risk owner và next review.

**Một backup được restore thành công chưa chứng minh policy/privacy recovery thành công**. Chỉ số backup recovery và deletion/retention evidence phải được đánh giá song song.

## 17. Bằng chứng cho môi trường dev/test và synthetic data

Một test/QA pipeline có thể vi phạm minimization nếu dùng production data làm fixtures.

### Assertion

“Non-production environments chỉ chứa synthetic hoặc dữ liệu đã được xử lý đúng policy, không dùng raw production copies khi chưa có thẩm quyền.”

### Evidence phù hợp

- Approved test-data policy.
- Synthetic generator và provenance.
- CI job permissions và environment isolation.
- Prohibition/approval gates cho prod→nonprod transfer.
- Asset/copy inventory của test buckets và artifacts.
- Test fixture scanners và forbidden-pattern findings.
- Cleanup/retention của CI logs, screenshots, recordings.
- Negative tests khi clone/export production.
- Exception review có scope/expiry nếu tổ chức cho phép theo policy.
- Processor AI test account/region restrictions.
- Backup/restore test dùng synthetic canary.
- Incidents khi phát hiện prod-derived data ở QA.

### Không tin tên file

`synthetic_customer.csv` không đủ chứng minh file có data giả. Cần nguồn tạo/copy provenance, reviewer/policy và khả năng kiểm tra phù hợp. Một file đã mask nhưng còn stable identifiers/location/rare fields cũng có thể linkable.

## 18. Bằng chứng cho analytics, AI/RAG và data dẫn xuất

Dữ liệu dẫn xuất không tự mất nhạy cảm chỉ vì không còn ở dạng record gốc. Những đường cần mapping: BI, materialized views, feature stores, public dashboards, OCR extracted text, prompts, tool calls, eval logs, model outputs, RAG chunks, vector indexes, annotations, human quality review và processor/subprocessor copies.

| Assertion | Evidence phù hợp |
| --- | --- |
| Derived output có lineage | Source/revision và transformationRefs |
| Không tự hạ classification | Rule/version và test output cụ thể |
| AI/analytics đúng purpose | Approved activity, data-flow/payload controls |
| AI training/evaluation use hợp đồng | Product, account, tier, current contract/settings |
| RAG respect access/tenant | Synthetic cross-tenant negative retrieval tests |
| Deletion propagates | Target-specific index/retrieval/processor evidence |
| Không copy raw vào prompt/log | Source-side minimization và synthetic sink checks |
| Child processor mới được duyệt | Change approval/subprocessor graph |
| Unknown model artifact có owner | Finding/exception registry |

Một API `delete file` không chứng minh model weights được `unlearn` hay mọi backup của provider đã biến mất. Một embedding vẫn có lineage và có thể linkable. Một vendor nêu “không train trên data” phải được xét theo **product/account/tier, contract effective date và thực tế config**; không biến marketing statement thành assurance kỹ thuật toàn bộ hệ.

## 19. Bằng chứng third-party và subprocessor

```mermaid
flowchart TD
  S["Source/data owner and purpose"] --> P["Processor account, service, region"]
  P --> C["Subprocessor and lower tiers"]
  P --> L["Logs, cache, support and backup copies"]
  C --> E["Scoped evidence and attestations"]
  L --> E
  S --> A["Policy, approval and contract version"]
  P --> A
  A --> R["Evidence reconciliation"]
  E --> R
  R --> G["Audit conclusion with limitations"]
```

Cần kiểm:

1. Vai trò theo processing activity (controller/processor/recipient), không suy từ tên vendor.
2. DPA/contract, entity, account/product/tier, region và subprocessor notices.
3. Data categories, purpose, recipients và approved field projections.
4. Runtime routing/feature flags và change history.
5. Active files/exports/logs/broker retry, AI evaluation/backup copies.
6. Processor support access và cross-border constraints.
7. Attestation signer, service scope, data classes, effective time, method.
8. Deletion/restriction request, ACK, completion claim và independent customer-side verification.
9. Child processor inheritance/flow-down terms và gaps.
10. Cases mà vendor không cho direct visibility được ghi `UNKNOWN` kèm owner/next action.

Báo cáo SOC/ISO, chứng nhận hoặc một văn bản hợp đồng có thể **hỗ trợ** đánh giá nhưng không tự chứng minh sản phẩm, tenant, region, thời kỳ và các processing paths cụ thể đều hoạt động đúng. Phải đọc scope, exclusions và complementary controls khi dùng bên thứ ba làm bằng chứng.

## 20. Bằng chứng cho incident, exception và risk acceptance

```text
Detection source + observedAt
  -> triage, classification, scope, risk owner
  -> containment decision and execution
  -> target-specific verification
  -> privacy/legal notification assessment
  -> evidence preservation + per-copy reconciliation
  -> remediation and negative regression
  -> residual risk/hold/exception review
  -> approved closure with owner and follow-up
```

Một incident cần tách facts **CONFIRMED / SUSPECTED / DISPROVEN / UNKNOWN**, không viết “không có truy cập trái phép” nếu chỉ thiếu log. Một exception phải có authority, reason, target, duration, compensating control và expiry; không phải boolean `skipAudit=true`.

Các kết luận không tương đương:

- `PATCH_DEPLOYED` ≠ `PATCH_VERIFIED`.
- `TOKEN_REVOKED` ≠ `NO_DATA_EXFILTRATION`.
- `BUCKET_PRIVATE` ≠ `ALL_CDN_COPIES_GONE`.
- `PROCESSOR_ACK` ≠ `SUBPROCESSOR_VERIFIED_DELETED`.
- `INCIDENT_TICKET_CLOSED` ≠ `NOTIFICATION_OBLIGATIONS_COMPLETED`.
- `HOLD_APPROVED` ≠ `ALL_DATA_MAY_BE_RETAINED_FOREVER`.

Forensic evidence có thể rất nhạy cảm; chỉ store trong restricted vault theo authority, không copy full incident chat vào SaaS/AI summarizer ngoài purpose.

## 21. Evidence chain: nguồn → thu thập → đánh giá

```mermaid
flowchart LR
  S["Source event/config/snapshot"] --> C["Trusted collector"]
  C --> V["Schema, source and provenance validation"]
  V --> E["Versioned evidence registry"]
  V --> Q["Quarantine invalid/unknown"]
  E --> R["Reviewer, method and scope checks"]
  R --> A["Assertion and control mapping"]
  A --> P["Audit package and limitation statement"]
  R --> F["Finding and remediation"]
  F --> E
  G["Access, classification and retention policy"] -.-> C
  G -.-> E
  G -.-> P
```

**Chain-of-custody** cần mô tả nguồn/actor/collector, bytes/ref, timestamps, transformations, location, grants, integrity baseline, exports và corrections. Một ID trong SIEM không tự cho thấy collector có quyền hoặc source đủ data.

### Mỗi chặng phải ghi

- `sourceSystemRef`, environment, region, actor identity.
- `sourceEventRef`, record/revision và dedup sequence.
- `eventAt`, `observedAt`, `ingestedAt`.
- Collector software/version, schema và filtering transform.
- `artifactRef`/vault scope và classification.
- `digestRef`/signatureRef nếu có trust anchor.
- `verificationMethodRef`, verifier, result và limitations.
- Retention/hold/copy/export audit.
- Changes/corrections có priorRef, không overwrite record gốc.

## 22. Tính toàn vẹn: hash, chữ ký, append-only, WORM

**Hash** có thể hỗ trợ phát hiện bytes bị thay khi có trusted baseline. Không chứng minh source trung thực, record đầy đủ, collector an toàn, input đúng người hay data chưa từng bị lộ.

**Chữ ký số** có thể gắn bytes với key holder. Muốn dùng làm bằng chứng còn phải xác minh signer identity/authorization, certificate/key lifecycle, thời điểm, canonicalization, signed fields và key compromise/revocation.

**Append-only/WORM** hạn chế thay/xóa ngoài ý muốn nhưng không chứng minh collector ingest đầy đủ; cũng không tự ngăn access trái phép, giữ raw PII vô thời hạn hay tránh quyền admin bypass. Cần kiểm policy, retention start/expiry, hold và access rights.

### Ví dụ tư duy

```text
Artifact hash: valid
Registry record hash: valid
Source log had 25% dropped events
Result: integrity of captured bytes may pass
        population completeness fails
```

Integrity là **một điều kiện**, không phải định nghĩa của accuracy, completeness hoặc compliance.

## 23. Thời gian, event order và policy effective period

Một evidence record có thể chứa:

- `eventAt`: sự kiện ở nguồn.
- `capturedAt`: collector nhận được.
- `ingestedAt`: lưu vào vault/warehouse.
- `verifiedAt`: assessor kiểm.
- `approvedAt`: decision được phê duyệt.
- `effectiveFrom/To`: policy, approval, hold hoặc ACL hiệu lực.
- `retentionExpiresAt`: evidence retention.
- `reportedAt`: bàn giao auditor.

```text
09:00  Source policy updated
09:08  Scanner observes new policy
10:15  Delayed source event arrives at evidence collector
10:20  Evidence normalized and versioned
```

Không suy source policy đổi lúc 10:15. Cần timezone, clock skew bounds, stable event IDs, source revisions, out-of-order handling, effective-dated joins, append-only corrections. Với deadline pháp lý/hợp đồng, **không tự dùng ticket.created_at** làm awareness/due trigger.

## 24. Tiêu chí đánh giá chất lượng evidence

| Thuộc tính | Câu hỏi |
| --- | --- |
| Relevance | Artifact có thực hỗ trợ claim không? |
| Sufficiency | Có đủ lượng/chất chứng cứ theo mục tiêu? |
| Completeness | Có bao hết population và ngoại lệ? |
| Accuracy | Source/method đo có đúng và được kiểm? |
| Integrity | Có kiểm được thay đổi trái phép không? |
| Provenance | Nguồn/collector/actor nào tạo record? |
| Freshness | Evidence còn hiệu lực với state hiện tại? |
| Reproducibility | Có thể lặp method trên fixture/scope? |
| Independence | Người kiểm có conflict of interest? |
| Authorization | Ai có quyền tạo, duyệt và export? |
| Confidentiality | Evidence có tự mang PII/secrets? |
| Time consistency | Snapshot và event times chính xác? |
| Scope binding | Đúng tenant, system, region, policy/version? |
| Corroboration | Có evidence độc lập khi rủi ro đòi hỏi? |
| Retention | Lưu, hold, xóa audit artifact có policy? |

Một screenshot “audit policy enabled” là evidence hẹp. Signed effective IAM snapshot + synthetic negative tests + sampled operating events có thể mạnh hơn, **nhưng cũng chỉ trong phạm vi và kỳ đã kiểm**. Không quy hết vào một “trust score” nếu chưa thiết kế/calibrate rõ.

## 25. Self-report, attestation và independent verification

Các lớp chứng cứ có thể là:

1. Claim tự khai của operator/vendor.
2. Policy/config/source snapshot.
3. Execution receipt/job status.
4. Verified target behavior.
5. Cross-source/negative-test corroboration.
6. Independent reviewer/assessor conclusion.

Không có nghĩa bắt buộc dùng tất cả lớp cho mọi control. Trong môi trường bên thứ ba, **contractual attestation trong phạm vi rõ** có thể là evidence được chấp nhận, nhưng **không được gọi physical erasure** nếu văn bản chỉ nói active storage.

```text
processor_assertion:
  target = active OCR documents
  stated_result = deleted
  evidence_method = contractual_attestation
  region_and_account = named scope
  signer = authorized processor officer
  backup_status = pending expiry
  lower_tier = not fully known
  customer_direct_visibility = limited
  overall_scope_state = RECONCILING
```

## 26. Population, denominator và chọn mẫu

Giả sử cần kiểm “mọi production data exports tuân thủ field-to-purpose”:

- Population có gồm manual exports, scheduled BI, SaaS, mobile, legacy endpoints?
- Có records duplicate do retries?
- Kỳ audit đủ các release/config changes?
- Có sample chỉ lấy successful jobs không?
- Sampling method random/risk-based/stratified có mô tả?
- Có nhiều data classes/tenants/regions/processor tiers không?
- Exception/unknown/error paths có được đưa vào?
- Sample size có đủ cho mức assurance yêu cầu?
- Người thực thi test có độc lập đúng nhu cầu?

### Anti-pattern

```text
Claim: deletion completion 100%
Denominator: only 100 requests marked SUCCESS
Excluded without explanation: 42 pending, 8 unknown vendor cases
Correct assessment: selected-success denominator, not valid DCR
```

| Sampling | Lợi ích | Giới hạn |
| --- | --- | --- |
| Full population | Đếm được mọi known events | Có thể thiếu nguồn/visibility |
| Random | Bớt selection bias | Rare sensitive cases có thể không xuất hiện |
| Stratified | Bao nguồn/region/category | Cần strata population đúng |
| Risk-based | Ưu tiên high-impact controls | Không tự suy tỷ lệ chung |
| Exception-focused | Tìm nguyên nhân failures | Không đại diện toàn population |
| Time-based | Kiểm xuyên kỳ/release | Vẫn có thể bỏ peaks |
| Synthetic canary | An toàn, tái hiện được | Không chứng minh prod history |
| Independent resampling | Đối chiếu self-report | Tốn quyền và quy trình |

**0 failures trong 10 samples không chứng minh defect rate = 0**. Nêu số phần tử, cách chọn, limitations và những kết luận thống kê phù hợp.

## 27. Evidence coverage và freshness metrics

Một báo cáo nên có các chỉ số:

- `controls_required_total` và `controls_with_accepted_evidence`.
- `assertion_population_coverage`.
- `evidence_freshness_by_control`.
- `policy_approval_current_rate`.
- `unowned_control_count`.
- `evidence_integrity_failures`.
- `missing_source_or_collector_events`.
- `unreviewed_exception_count`.
- `processor_attestation_pending_count`.
- `subprocessor_unknown_count`.
- `unsupported_verified_claim_count`.
- `raw_pii_in_evidence_findings`.
- `reopened_audit_findings`.
- `remediation_verification_pending`.
- `backup_restore_evidence_gaps`.
- `test_data_provenance_violations`.
- `evidence_snapshot_corrections`.

\[
\operatorname{AcceptedEvidenceCoverage}(T)=
\frac{\#\{\text{required controls with accepted current evidence}\}}
{\#\{\text{required controls in scoped population}\}}.
\]

**Có artifact không đồng nghĩa control effective.** Nếu 25/30 controls có record, trong đó 4 pending review, 2 stale và 1 wrong period, `25/30` chỉ là artifact presence, không phải pass rate. Một control có evidence **FAIL** vẫn là control có evidence — nhưng không phải “control passed”.

## 28. Evidence access control và phân loại audit packages

Tách các lớp:

- Governance summary đã duyệt: aggregate, không chứa raw PII.
- Internal audit metadata: policy/control/assertion IDs và states.
- Restricted forensic/support evidence: chỉ reviewer có quyền, theo purpose.
- Privileged legal/confidential material: lưu theo thẩm quyền riêng.
- Secrets/key material: không dùng làm audit attachment phổ thông.

### Controls

1. Authenticated auditor identity, purpose và signed/approved request.
2. Least-privilege scope theo system/tenant/period.
3. Time-bound access, expiry và revocation.
4. Vault storage, encryption/key separation và integrity.
5. Review trước export, redact fields không cần.
6. No raw token/signed URLs in downloadable reports.
7. Access audit cho view, copy, share, download.
8. Secure recipient/processor transfer theo contract.
9. Package version/manifest, evidence of delivery.
10. Retention/hold/deletion của package và copies.
11. Break-glass workflow có approval và review.
12. Monitoring exfil/public share của chính evidence vault.

Không gửi full production DB dump để chứng minh masking; nên trình bày metadata/fixtures và dùng restricted read-only review path chỉ khi thật cần.

## 29. Retention, deletion và legal hold của evidence

Evidence **cũng là data asset**. Một raw forensic dump chứa PII có thể cần hold hạn chế; một metrics record chỉ cần opaque refs và numerical aggregates.

### Quản trị vòng đời

1. Xác định evidence type, classification, purpose và legal/contractual basis.
2. Tối thiểu hóa fields, không lưu full payload mặc định.
3. Tách registry metadata khỏi restricted raw vault.
4. Ghi retention policy/version, start, expiry và data location.
5. Ghi hold authority/scope/review, không dùng `hold=true` vô thời hạn.
6. Restrict ordinary processing/exports khi evidence được giữ.
7. Khi hết giữ, delete/crypto-erasure theo policy và targets.
8. Đối soát backup, copies, auditor exports, vendor systems.
9. Dùng current retention/deletion/hold ledger trước restore serving.
10. Ghi disposal evidence **không giữ chính raw dữ liệu đã hết hạn mãi mãi**.

Có thể xóa business record và giữ **minimal audit metadata** chứng minh đã thực thi quyết định khi có căn cứ hợp lệ; không có một thời hạn chung cho mọi loại evidence/luật.

## 30. Audit package: index chứ không phải bản sao database

Một audit package logic:

```text
auditPackageRef
  - controlMatrixRef
  - reportingPeriodAndScopeRef
  - populationAndSamplingRef
  - policyAndApprovalRefs
  - sourceAndDeploymentRefs
  - testProcedureAndResultRefs
  - exceptionAndRemediationRefs
  - dataDeletionHoldRetentionRefs
  - processorAttestationRefs
  - integrityAndReviewerDecisionRefs
  - gapsAndLimitationsRef
  - deliveryAndAccessAuditRef

Restricted raw artifacts remain in evidence vault.
```

### Handoff checklist

- Package claim/period/scope/version minh bạch.
- Mỗi evidenceRef resolve đúng artifact bằng quyền hạn.
- Data classification/redaction trước export.
- No real credentials, signed URLs, customer dumps.
- Population/sampling method và exceptions được cung cấp.
- Owner/reviewer/signer/last verification rõ.
- Missing/unknown/fail không bị bỏ khỏi package.
- Integrity/format checks và approved delivery channel.
- Recipient, retention/expiry và revoke access được ghi.
- Có correction version nếu package cập nhật.

## 31. YAML governance evidence policy mẫu

Ví dụ sau là **specification chưa phê duyệt**, không tự là cấu hình SIEM/ISO audit tool:

```yaml
audit_evidence_governance:
  policy_id: AUDIT-EVIDENCE-GOV-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-governance-control-owner

  scope:
    control_objective_inventory: required
    asset_population_and_period: required
    classification_and_purpose: required
    source_revision_and_policy_version: required
    processor_and_subprocessor_visibility: required_or_unknown
    external_and_backup_copy_scope: required_or_unknown

  evidence:
    control_assertion_mapping: required
    decision_execution_verification_separated: true
    source_identity_and_method: required
    source_and_capture_timestamps: required
    artifact_version_and_integrity_ref: required
    sampling_population_and_selection: required
    reviewer_and_acceptance_method: required
    limitations_ref: required_or_unknown
    no_auto_certified_state: true

  privacy:
    no_raw_pii_in_general_registry: true
    no_live_credentials_in_audit_packages: true
    restricted_evidence_vault: required
    purpose_role_and_time_bound_access: required
    evidence_classification_and_retention: required
    legal_hold_review: required
    third_party_export_approval: required

  lifecycle:
    append_only_corrections: required
    missing_or_stale_evidence: UNKNOWN
    unverified_target_result: NOT_COMPLETE
    accepted_evidence_method_policy_ref: EVIDENCE-METHODS-V1
    backup_restore_uses_current_policy: true
    data_disposal_verification_scoped: true
    periodic_freshness_rechecks: required

  quality:
    source_and_population_coverage: required
    report_unscanned_untested_targets: true
    distinguish_pass_fail_pending_unknown: true
    independent_review_for_high_risk: true
    retest_on_policy_or_processor_change: true
    synthetic_canary_and_negative_tests: required

  governance:
    approval_ref: null
    reviewers:
      - data-owner
      - privacy-and-legal
      - security-engineering
      - internal-audit
      - service-owner
```

`required_or_unknown` nghĩa là phải ghi UNKNOWN, owner, next action. `approval_ref: null` xác nhận policy mẫu chưa được duyệt. Dữ liệu kỹ thuật cần mapped sang registry, CI, IAM, vault, verification và review workflow thật.

## 32. JSON Schema: evidence metadata không raw content

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "AuditEvidenceRecordV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "evidenceRef", "assertionRef",
    "controlRef", "sourceSystemRef", "evidenceType",
    "policyRef", "observedAt", "capturedAt",
    "verificationState", "classificationRef",
    "purposeRef", "artifactRef"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "evidenceRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "assertionRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "controlRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "sourceSystemRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "sourceRevisionRef": {"type": "string", "maxLength": 100},
    "evidenceType": {
      "enum": [
        "POLICY_APPROVAL", "SOURCE_SNAPSHOT", "DEPLOYMENT",
        "EXECUTION", "TARGET_VERIFICATION",
        "PROCESSOR_ATTESTATION", "INDEPENDENT_TEST",
        "EXCEPTION_DECISION", "REMEDIATION"
      ]
    },
    "policyRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "observedAt": {"type": "string", "format": "date-time"},
    "capturedAt": {"type": "string", "format": "date-time"},
    "verificationState": {
      "enum": [
        "UNREVIEWED", "VERIFIED_WITH_SCOPE",
        "ATTESTED_WITH_SCOPE", "FAILED", "PENDING", "UNKNOWN"
      ]
    },
    "classificationRef": {"type": "string", "maxLength": 100},
    "purposeRef": {"type": "string", "maxLength": 100},
    "artifactRef": {"type": "string", "maxLength": 120},
    "collectorRef": {"type": "string", "maxLength": 100},
    "verifierRef": {"type": "string", "maxLength": 100},
    "integrityDigestRef": {"type": "string", "maxLength": 120},
    "retentionPolicyRef": {"type": "string", "maxLength": 100},
    "holdRef": {"type": "string", "maxLength": 100},
    "limitationsRef": {"type": "string", "maxLength": 120},
    "populationRef": {"type": "string", "maxLength": 100},
    "samplingMethodRef": {"type": "string", "maxLength": 100}
  }
}
```

Validator thực còn phải kiểm **source/actor/authentication**, đúng policy/version/period/tenant, evidence method và verifier authority, digest baseline/signature, retention/hold, schema duplicate-key/Unicode/timezone, no untrusted mass assignment, no raw signed URLs/tokens. `format: date-time` tùy validator implementation. **Schema pass ≠ control effectiveness pass**.

## 33. SQL/PostgreSQL: evidence và audit assertions

Schema học tập, chưa phải migration production:

```sql
CREATE TABLE audit_controls (
    control_ref       TEXT PRIMARY KEY,
    owner_ref         TEXT NOT NULL,
    policy_ref        TEXT NOT NULL,
    category_ref      TEXT NOT NULL
);

CREATE TABLE audit_assertions (
    assertion_ref       TEXT PRIMARY KEY,
    control_ref         TEXT NOT NULL
        REFERENCES audit_controls(control_ref),
    period_start        TIMESTAMPTZ NOT NULL,
    period_end          TIMESTAMPTZ NOT NULL,
    population_ref      TEXT NOT NULL,
    sampling_method_ref TEXT NOT NULL,
    required_method_ref TEXT NOT NULL
);

CREATE TABLE audit_evidence (
    evidence_ref        TEXT PRIMARY KEY,
    assertion_ref       TEXT NOT NULL
        REFERENCES audit_assertions(assertion_ref),
    evidence_type       TEXT NOT NULL,
    source_system_ref   TEXT NOT NULL,
    source_revision_ref TEXT,
    policy_version_ref  TEXT NOT NULL,
    artifact_ref        TEXT NOT NULL,
    observed_at         TIMESTAMPTZ NOT NULL,
    captured_at         TIMESTAMPTZ NOT NULL,
    verification_state  TEXT NOT NULL,
    verifier_ref        TEXT,
    integrity_ref       TEXT,
    limitations_ref     TEXT,
    retention_policy_ref TEXT NOT NULL
);

CREATE TABLE audit_evidence_reviews (
    review_ref          TEXT PRIMARY KEY,
    evidence_ref        TEXT NOT NULL
        REFERENCES audit_evidence(evidence_ref),
    reviewer_ref        TEXT NOT NULL,
    review_decision     TEXT NOT NULL,
    method_ref          TEXT NOT NULL,
    reviewed_at         TIMESTAMPTZ NOT NULL,
    finding_ref         TEXT
);

CREATE TABLE audit_findings (
    finding_ref         TEXT PRIMARY KEY,
    control_ref         TEXT NOT NULL
        REFERENCES audit_controls(control_ref),
    finding_state       TEXT NOT NULL,
    owner_ref           TEXT NOT NULL,
    remediation_ref     TEXT,
    last_reviewed_at    TIMESTAMPTZ
);
```

Trong production cần versioned/append-only history, tenant RLS, vault grants, valid state constraints, index/partition, source event provenance, sampling population, independent review, evidence retention và current policy joins. **Đủ FK không chứng minh source inventory đầy đủ**.

## 34. SQL: phát hiện assertions thiếu evidence được chấp nhận

```sql
-- Chỉ mô tả logic; production cần temporal effective review,
-- method, sampling, policy version và period joins.
WITH accepted AS (
    SELECT DISTINCT e.assertion_ref
    FROM audit_evidence e
    JOIN audit_evidence_reviews r
      ON r.evidence_ref = e.evidence_ref
    WHERE e.verification_state = 'VERIFIED_WITH_SCOPE'
      AND r.review_decision = 'ACCEPTED_WITH_SCOPE'
),
gaps AS (
    SELECT a.assertion_ref, a.control_ref,
           a.population_ref, a.period_start, a.period_end
    FROM audit_assertions a
    LEFT JOIN accepted e
      ON e.assertion_ref = a.assertion_ref
    WHERE e.assertion_ref IS NULL
)
SELECT * FROM gaps
ORDER BY control_ref, assertion_ref;
```

Query chỉ tìm assertions chưa có accepted evidence row theo những trường minh họa. Nó không đủ xác định coverage, evidence current trong kỳ, reviewer authority, source completeness hoặc scope. **Đừng dùng COUNT(evidence rows) làm compliance success rate**.

## 35. Python: kiểm bất biến tối thiểu cho record metadata

Mã thuần Python trên dữ liệu giả; không chạm production và không chứng nhận evidence.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class VerificationState(str, Enum):
    UNREVIEWED = "UNREVIEWED"
    VERIFIED_WITH_SCOPE = "VERIFIED_WITH_SCOPE"
    ATTESTED_WITH_SCOPE = "ATTESTED_WITH_SCOPE"
    FAILED = "FAILED"
    PENDING = "PENDING"
    UNKNOWN = "UNKNOWN"

@dataclass(frozen=True)
class EvidenceRecord:
    evidence_ref: str
    assertion_ref: str
    control_ref: str
    source_system_ref: str
    artifact_ref: str
    policy_ref: str
    observed_at: datetime
    captured_at: datetime
    state: VerificationState
    verifier_ref: str | None
    method_ref: str | None
    limitations_ref: str | None

def validate_metadata(e: EvidenceRecord) -> tuple[str, ...]:
    errors: list[str] = []
    refs = (
        e.evidence_ref, e.assertion_ref, e.control_ref,
        e.source_system_ref, e.artifact_ref, e.policy_ref
    )
    if any(not x or not x.strip() for x in refs):
        errors.append("REQUIRED_REF_MISSING")
    for dt in (e.observed_at, e.captured_at):
        if dt.tzinfo is None or dt.utcoffset() is None:
            errors.append("TIMEZONE_REQUIRED")
    if e.state is VerificationState.VERIFIED_WITH_SCOPE:
        if not e.verifier_ref or not e.method_ref:
            errors.append("VERIFIER_OR_METHOD_MISSING")
    if e.state is VerificationState.ATTESTED_WITH_SCOPE:
        if not e.method_ref or not e.limitations_ref:
            errors.append("ATTESTATION_SCOPE_UNKNOWN")
    if e.artifact_ref.startswith(("http://", "https://")):
        errors.append("RAW_URL_FORBIDDEN_IN_GENERAL_REGISTRY")
    return tuple(errors)

now = datetime(2026, 11, 30, 10, tzinfo=timezone.utc)
example = EvidenceRecord(
    "EVID-TEST-104", "ASSERT-TEST-104", "CTL-TEST-104",
    "SYNTHETIC-TEST-RUNNER", "VAULT-OPAQUE-104",
    "AUDIT-EVIDENCE-GOV-V1", now, now,
    VerificationState.VERIFIED_WITH_SCOPE,
    "REVIEWER-TEST-104", "SYNTHETIC_NEGATIVE_TEST",
    "TEST-SCOPE-LIMITATIONS"
)
assert validate_metadata(example) == ()
```

### Đừng overclaim

`validate_metadata(example) == ()` chỉ cho biết một số **metadata invariants** đã thỏa trong code ví dụ. Nó không kiểm digest bytes, reviewer thật, compliance, population, signing authority, active vendor copies hoặc luật áp dụng. Khi vận hành phải thêm authentication, risk-owned method policy, schema versions, source-to-assertion mapping, time-valid population và independent review.

## 36. Python: unit tests cho evidence metadata và counterexamples

Các test dưới đây dùng `validate_metadata` ở mục trước. Chúng minh họa **hợp lệ về hình thức không bằng hợp lệ về nội dung**.

```python
def evidence(**changes) -> EvidenceRecord:
    defaults = dict(
        evidence_ref="EVID-TEST-A",
        assertion_ref="ASSERT-A",
        control_ref="CTL-A",
        source_system_ref="SYNTHETIC",
        artifact_ref="VAULT-REF-A",
        policy_ref="AUDIT-EVIDENCE-GOV-V1",
        observed_at=now,
        captured_at=now,
        state=VerificationState.VERIFIED_WITH_SCOPE,
        verifier_ref="TEST-REVIEWER",
        method_ref="NEGATIVE_TEST",
        limitations_ref="SCOPE-A"
    )
    defaults.update(changes)
    return EvidenceRecord(**defaults)

def test_complete_metadata():
    assert validate_metadata(evidence()) == ()

def test_missing_verifier():
    item = evidence(verifier_ref=None)
    assert "VERIFIER_OR_METHOD_MISSING" in validate_metadata(item)

def test_unknown_source_not_accepted():
    item = evidence(source_system_ref="")
    assert "REQUIRED_REF_MISSING" in validate_metadata(item)

def test_untrusted_web_url_not_in_general_registry():
    item = evidence(
        artifact_ref="https://example.test/report?token=fake"
    )
    assert "RAW_URL_FORBIDDEN_IN_GENERAL_REGISTRY" in validate_metadata(item)

def test_attestation_with_unknown_limitations():
    item = evidence(
        state=VerificationState.ATTESTED_WITH_SCOPE,
        limitations_ref=None
    )
    assert "ATTESTATION_SCOPE_UNKNOWN" in validate_metadata(item)

def test_missing_timezone():
    naive = datetime(2026, 11, 30, 10)
    item = evidence(observed_at=naive)
    assert "TIMEZONE_REQUIRED" in validate_metadata(item)

for run in (
    test_complete_metadata,
    test_missing_verifier,
    test_unknown_source_not_accepted,
    test_untrusted_web_url_not_in_general_registry,
    test_attestation_with_unknown_limitations,
    test_missing_timezone
):
    run()
```

### Test không thể thay policy

Các assertions trên kiểm một số fields, không kiểm **người ký là ai, source records có thật, method đã chạy, sample có thiên lệch, sensitive data đã lộ hay chưa**. Trong production cần verified actor identity, signed attestation policy, event/source versions, append-only mutation guards, tenant/purpose authorization và independent assessor procedures.

## 37. Java/Spring Boot: boundary ingest evidence với quyền hạn

Mẫu records:

```java
package example.auditgov;

import java.time.OffsetDateTime;

public record EvidenceIntakeRequest(
    String controlRef,
    String assertionRef,
    String sourceRef,
    String artifactRef,
    String methodRef,
    OffsetDateTime observedAt
) {}

public record VerifiedCollector(
    String serviceIdentityRef,
    String tenantScopeRef,
    String environmentRef
) {}

public record EvidenceIntakeResult(
    String evidenceRef,
    String state
) {}
```

Service có phân tách ingestion và authorization review:

```java
package example.auditgov;

public final class EvidenceIntakeService {
    private final ControlRegistry controlRegistry;
    private final CollectorPolicy collectorPolicy;
    private final EvidenceRegistry evidenceRegistry;
    private final AuditEventWriter audit;

    public EvidenceIntakeService(
        ControlRegistry controlRegistry,
        CollectorPolicy collectorPolicy,
        EvidenceRegistry evidenceRegistry,
        AuditEventWriter audit
    ) {
        this.controlRegistry = controlRegistry;
        this.collectorPolicy = collectorPolicy;
        this.evidenceRegistry = evidenceRegistry;
        this.audit = audit;
    }

    public EvidenceIntakeResult ingest(
        VerifiedCollector caller,
        EvidenceIntakeRequest request
    ) {
        var control = controlRegistry.requireApprovedControl(
            request.controlRef(),
            request.assertionRef()
        );

        collectorPolicy.requireAuthorizedSourceAndMethod(
            caller, control, request.sourceRef(), request.methodRef()
        );

        var item = evidenceRegistry.recordAsUnreviewed(
            control,
            request.sourceRef(),
            request.artifactRef(),
            request.methodRef(),
            request.observedAt(),
            caller.serviceIdentityRef()
        );

        audit.recordMetadataOnly(
            item.evidenceRef(),
            item.controlRef(),
            "EVIDENCE_RECEIVED_UNREVIEWED"
        );

        return new EvidenceIntakeResult(
            item.evidenceRef(),
            "REVIEW_REQUIRED"
        );
    }
}
```

Các interfaces/classes bên ngoài ba records là **minh họa chưa biên dịch độc lập**. Mô hình thật cần:

1. Authenticated collector identity, mTLS/signature khi phù hợp.
2. Source/account/tenant/region binding với control registry.
3. Assertion/period/policy version validation.
4. ArtifactRef là opaque vault locator, không raw URL có credential.
5. Schema, size, content type, malformed JSON/duplicate fields validation.
6. Idempotency/eventRef và out-of-order handling.
7. Virus/malware/unsafe attachments controls khi ingest.
8. No-raw exception logging và secret redaction.
9. Durable transactional outbox nếu ingestion có workflow asynchronous.
10. Untrusted client không được đặt `VERIFIED_WITH_SCOPE` hay `APPROVED`.
11. Independent review endpoint với actor/quorum/authority riêng.
12. Retention/hold/default deny cho evidence vault.
13. Audit event cho readers, exporters, reviewers và corrections.
14. Fault handling khi vault hoặc registry unavailable không silently accept.

**Intake trả success chỉ chứng minh record được tiếp nhận**, không nghĩa assertion được chấp nhận hoặc control đã tuân thủ.

## 38. Evidence report: có evidence vẫn có thể kết luận FAIL

Một sai lầm phổ biến là **đếm “đã có evidence” thành “đã vượt audit”**.

Giả sử 12 required control objectives với trạng thái:

| Control | Evidence condition | Control outcome |
| --- | --- | --- |
| C01 Inventory | Accepted/current | PASS |
| C02 Classification | Accepted/current | PASS |
| C03 Collection minimization | Accepted/current | PASS |
| C04 Tenant/access | Accepted/current | PASS |
| C05 Log redaction | Accepted/current | **FAIL**: raw fake token in synthetic trace |
| C06 External sharing | Accepted/current | PASS |
| C07 Retention | Accepted/current | PASS |
| C08 Deletion | Accepted/current | **FAIL**: test RAG returns deleted canary |
| C09 Backup/restore | PENDING verification | PENDING |
| C10 Nonproduction copies | Evidence stale | STALE |
| C11 AI provider artifacts | Source visibility unknown | UNKNOWN |
| C12 Subprocessor scope | Evidence missing | MISSING |

**Tính toán minh họa:**

- Artifact presence nếu có một record kể cả pending/stale/unknown ở C01–C11: \(11/12 \approx 91{,}7\%\), nhưng **presence rất yếu**.
- Controls có evidence **được chấp nhận đủ để xác định outcome**: C01–C08 = \(8/12 \approx 66{,}7\%\).
- Controls đã chứng minh PASS trong kỳ: C01–C04, C06–C07 = \(6/12=50\%\).
- Controls với verified failure: C05 và C08 = 2.
- Chưa kết luận: C09, C10, C11, C12 = 4.

**Không gọi 91,7% hay 66,7% là “compliance score” nếu mục tiêu là số controls PASS.** Chỉ số evidence adequacy, control operating-effectiveness và remediation closure cần tách.

### Vì sao FAIL có thể là evidence tốt?

Một test được thực hiện đúng, trên fixture đúng, trong môi trường đúng, chứng minh raw token vẫn đi vào APM là **evidence hợp lệ về failure**. Không được giấu nó để tăng “evidence quality”. Auditor cần phân biệt **evidence đủ chứng minh không đạt** với **evidence thiếu hoặc không đáng tin**.

## 39. Test of design và operating effectiveness end-to-end

Một test plan nên gồm:

### Test of design

- Policy objective rõ, đúng owner và approved purpose.
- Rule/config thực sự đủ khả năng ngăn hoặc phát hiện vi phạm.
- Unknown/error state có safe handling.
- Access/egress không phụ thuộc nhãn do client tự gửi.
- Data minimization thực hiện trước outbound/log/backup clone.
- Exception workflow có authority/time-bound.
- Evidence method phù hợp với assertion.
- Design có kiểm derived/legacy/processor/restore paths.

### Test of operating effectiveness

- Review deployment và effective config/version.
- Chọn production population và kỳ cần kiểm.
- Chạy synthetic E2E / read-only operational check được duyệt.
- Kiểm các actual failed/denied/bypassed paths.
- Confirm sample selection và methodology.
- Cross-check source/collector/warehouse counts.
- Verify remediation targets và closure.
- Báo exceptions/unknowns cùng coverage.
- Kiểm lại sau policy/SDK/vendor change.
- Revalidate when sources are restored/retired.

**Một test trong test environment chứng minh control path ở test scope**, không chứng minh mọi prod copies/historical changes đã được che phủ.

## 40. Ma trận test âm tính cho hệ audit evidence

| ID | Tình huống | Expected |
| --- | --- | --- |
| AE-001 | Policy PDF có nhưng không effective approval | Không claim approved |
| AE-002 | Rule approval đúng nhưng chưa deploy | Design evidence only |
| AE-003 | Deploy success nhưng negative test fail | Operating effectiveness FAIL |
| AE-004 | Screenshot masked field trong UI, API vẫn raw | Insufficient evidence for claim |
| AE-005 | APM chứa fake token canary | Redaction FAIL |
| AE-006 | Client tự gửi classification=PUBLIC | Trust boundary reject |
| AE-007 | Source asset chưa inventory nhưng export exists | Completeness gap |
| AE-008 | Scanner mất IAM quyền giữa kỳ | UNKNOWN, not full coverage |
| AE-009 | Evidence source changed after collection | Review binding/source revision |
| AE-010 | Evidence thiếu policy version | Not accepted |
| AE-011 | Report period khác kỳ audit | Period mismatch |
| AE-012 | Timestamp không timezone | Reject/review |
| AE-013 | Late event trùng eventRef | Idempotent ingest |
| AE-014 | Event đến trễ ghi đè newer decision | Temporal failure |
| AE-015 | Reviewer tự review evidence của mình trái policy | Independence review |
| AE-016 | Unauthorized user set VERIFIED_WITH_SCOPE | Deny |
| AE-017 | Client gửi arbitrary artifact URL có token | Reject/sanitize |
| AE-018 | SHA-256 đúng nhưng log nguồn thiếu 25% events | Completeness FAIL |
| AE-019 | Signer key đã revoke/compromised | Signature assurance review |
| AE-020 | WORM bật nhưng public-read accessible | Confidentiality FAIL |
| AE-021 | Evidence digest mismatch | Integrity FAIL and incident |
| AE-022 | Artifact bị overwrite không có version history | Auditability FAIL |
| AE-023 | Evidence store holds raw prod PII trong general log | Privacy finding |
| AE-024 | Test suite dùng production identity image | Reject/protect source |
| AE-025 | Synthetic fixture tên fake nhưng có prod copy lineage | Provenance FAIL |
| AE-026 | Hash subject ID vẫn linkable | Data classification review |
| AE-027 | Source audit log ghi full SQL before-image | Minimize/restrict |
| AE-028 | Export audit package chứa live credentials | Block export |
| AE-029 | Auditor được admin access toàn DB | Least privilege FAIL |
| AE-030 | Evidence export link không expiry | Access/revocation finding |
| AE-031 | Vendor attests deletion active, backups unknown | Scoped attestation only |
| AE-032 | Vendor acknowledgment chỉ nhận request | Not target verification |
| AE-033 | Subprocessor ngoài approved chain | Governance gap |
| AE-034 | DPA khác account/region/product hiện dùng | Contract scope mismatch |
| AE-035 | AI vendor model training config chưa xác minh | UNKNOWN |
| AE-036 | RAG trả lại synthetic record đã deleted | Deletion evidence FAIL |
| AE-037 | Kafka replay hồi sinh deleted source | Restore/replay FAIL |
| AE-038 | Object delete marker nhưng old version còn | Physical/all-copy claim invalid |
| AE-039 | Backup restore mở serving trước deletion ledger | Restore gate FAIL |
| AE-040 | Legal hold bị auto tạo vì quá hạn xóa | Reject unauthorized hold |
| AE-041 | Hold hợp lệ bị cleanup job xóa forensic evidence | Preservation/control FAIL |
| AE-042 | Retention hết nhưng evidence raw vẫn tồn tại | Evidence lifecycle FAIL |
| AE-043 | Control FAIL được xếp PASS vì có artifact | Outcome computation FAIL |
| AE-044 | Evidence stale được coi current | Freshness FAIL |
| AE-045 | Một assertion có sample 5/500 nhưng claim all 500 | Scope overclaim |
| AE-046 | Chỉ chọn jobs SUCCESS làm denominator | Sampling bias |
| AE-047 | Duplicate event làm tăng “controls verified” | Dedup/counting FAIL |
| AE-048 | Population includes legacy producer not scanned | Gap reported |
| AE-049 | Không có evidence nhưng auto mark NOT_APPLICABLE | Exception authority FAIL |
| AE-050 | Một verified test được dùng cho 2 policy versions | Version-binding review |
| AE-051 | Processor callback gắn target khác tenant | Authentication/authorization FAIL |
| AE-052 | Contractual attestation được gọi disk overwrite | Method overclaim |
| AE-053 | Report bỏ bớt failed exceptions khi export | Integrity/completeness FAIL |
| AE-054 | Finding owner absent | Remediation governance gap |
| AE-055 | Incident ticket closed, target still public | Closure evidence FAIL |
| AE-056 | Test public canary ngoài isolated approved scope | Test design security finding |
| AE-057 | Scanner no match ở một sink, claim no copies anywhere | Scope overclaim |
| AE-058 | Metrics dashboard công khai vulnerable resource refs | Secondary disclosure |
| AE-059 | Policy new version changes category but no retest | Change trigger FAIL |
| AE-060 | Artifact hash checked without trusted baseline | Integrity assurance limited |
| AE-061 | Correction overwrites historical review silently | Audit history FAIL |
| AE-062 | Clock skew reverses event order | Source sequence review |
| AE-063 | Duplicated SaaS paths to one asset | Asset/path unit distinction |
| AE-064 | Manual review queue fails and labels default PUBLIC | Fail-safe policy FAIL |
| AE-065 | Auditor certificate expired but old broad token valid | Access revocation FAIL |
| AE-066 | External audit package retained beyond approved expiry | Retention FAIL |
| AE-067 | Team marks dashboard 100% despite unknown processors | Coverage overclaim |
| AE-068 | Evidence record imported via untrusted webhook | Source authority validation |
| AE-069 | Synthetic cross-tenant test passes, real cache key not scoped | E2E coverage gap |
| AE-070 | Audit evidence package archived after closure, no access log | Access monitoring gap |

### Test grouping

- **Positive tests:** valid signed/authorized source evidence, verified policy configuration, approved synthetic negative test, scoped attestation.
- **Negative tests:** forged claims, cross-tenant, raw PII, client-controlled status, stale evidence, incomplete population, false closure.
- **Fault injection:** collector outage, vault unavailable, duplicate/reordered events, signature failures, missing IAM permissions.
- **Integration:** source → collector → evidence vault → review → audit package → retention/deletion.
- **Governance:** reviewer separation of duties, exceptions/holds, third-party audit and incident response.

Không thử bằng cách cố ý đặt dữ liệu người thật vào public bucket hay leak token thật để “có chứng cứ”. Dùng **synthetic assets, approved test tenants và methods không tạo disclosure mới**.

## 41. Synthetic canary: chứng minh trong phạm vi thay vì dùng production data

Một fixture:

```json
{
  "fixtureRef": "FIX-AUDIT-TEST-104",
  "sourceEnvironment": "ISOLATED_SYNTHETIC_TEST",
  "tenantRef": "TENANT-TEST-A",
  "sourceAssetRef": "DOC-TEST-104",
  "sourceRevision": 12,
  "classificationRef": "RESTRICTED_TEST",
  "marker": "SYNTHETIC_AUDIT_EVIDENCE_CANARY_7P4",
  "fakeContact": "audit-canary@example.test",
  "fakeSecret": "FAKE_AUDIT_SECRET_7P4",
  "purposeRef": "CASE_VERIFICATION"
}
```

### Assertions

```text
GIVEN a synthetic identity field in a verified source schema
WHEN classification engine evaluates it
THEN an authoritative RESTRICTED_TEST label is recorded
 AND untrusted client PUBLIC claim cannot downgrade it

GIVEN a test outbound notification for status only
WHEN event is produced and observed at approved test sink
THEN only purpose-approved fields are sent
 AND raw identity fields are absent in observed scope

GIVEN synthetic identity data is processed by log agent
WHEN traces, headers and error paths are inspected
THEN no fake secret, document ID or raw body appears
 AND test report states source and sink coverage

GIVEN deletion tombstone revision 12 supersedes revision 11
WHEN stale CDC or backup is replayed in isolated test
THEN old data cannot be served
 AND verification is bound to current policy and source revision

GIVEN processor returns ACK_RECEIVED for a test delete
WHEN evidence is ingested into registry
THEN target state remains unverified
 AND auditor cannot claim all copies erased

GIVEN reviewer lacks approval authority
WHEN reviewer requests status VERIFIED_WITH_SCOPE
THEN access is denied with metadata-only audit event

GIVEN collector access is lost for one required source
WHEN audit package is prepared
THEN coverage gap and UNKNOWN remain visible
 AND the report does not claim 100% operating effectiveness
```

### Giới hạn

- Canary absence trong một log sink chỉ hỗ trợ claim **ở sink/version/time đã kiểm**, không chứng minh backup hay vendor không có copy.
- Test marker có thể bị encoded/hashed/truncated; exact search có false negatives.
- Fixture fake credential không thể truy cập production.
- Không gửi raw dữ liệu người thật, không sử dụng production copy làm benchmark.
- Test account/region/processor phải thuộc approved scope.
- Lưu synthetic artifacts theo retention/testing policy.
- Kết quả test là **evidence**, không tự là compliance certificate.

## 42. Bảo vệ bản thân hệ thống evidence trước tấn công

Evidence registry/vault có thể trở thành mục tiêu vì chứa topology và findings.

### Threats

- Attacker xóa/chỉnh record để che public exposure.
- Người có quyền admin thay cả payload và digest.
- Vendor gửi forged `VERIFIED_DELETED`.
- Replay callback cũ ghi đè correction mới.
- Log poisoning: user-controlled strings chứa fake instructions/JSON.
- Stored XSS/CSV injection trong export report.
- Raw signed URLs/credentials trong artifactRef.
- Export link bị rò, auditor access không expiry.
- Retention/hold bị bypass.
- Backup restore hồi sinh evidence/policies cũ.
- Test tool chụp raw screenshot của hồ sơ thật.
- Malware trong PDF/attachment evidence.
- Clock tampering/backdating decision.
- Role conflict: collector tự phê duyệt own PASS.

### Controls

- Source signatures/authentication và explicit trust anchors.
- Service-to-service authz và tenant/source/version binding.
- Append-only versioned decisions, independent integrity checks.
- Restricted vault, encryption/KMS, least privilege.
- Malicious attachment isolation/sanitization.
- Escape/encode UI, CSV formula injection guards.
- Explicit reviewer workflow and separation of duties.
- Network egress/recipient allowlist.
- Event replay, dedup, source revision checks.
- Time/provenance and source completeness monitoring.
- Tamper alerts, incident escalation và recovery tests.
- Safe audit package export and expiry.

**Không coi evidence platform là “out of scope” của data classification/minimization**. Chính audit metadata và source refs cũng có classification, purpose, retention và sharing restrictions.

## 43. Dashboard governance evidence: đo đúng điều gì?

Một dashboard nên tách ít nhất **artifact status, control outcome, inventory coverage và audit process health**.

| Panel | Metric gợi ý | Điều kiện diễn giải |
| --- | --- | --- |
| Required controls | Total trong audit scope | Registry/version được duyệt |
| Evidence presence | Artifacts present / required | Chỉ availability, chưa là PASS |
| Evidence adequacy | Assertions có accepted current evidence | Method/scope/reviewer đã kiểm |
| Control effectiveness | Controls PASS / controls required | FAIL và untested không tự PASS |
| Findings | FAIL theo severity/owner/age | Không ẩn để tăng pass rate |
| Unknown/untested | PENDING, STALE, UNKNOWN, MISSING | Cần action/freshness |
| Population coverage | Sampled/tested vs total population | Có nguồn xác định denominator |
| Processor coverage | Current providers/children evaluated | Hợp đồng/region/backup gaps |
| Evidence freshness | Too old for policy period | Scanner changes/late events |
| Sensitive artifact findings | Raw PII/secrets in evidence/report | Remediation + incident review |
| Remediation effectiveness | Verified fixes / approved tasks | Ticket close không đủ |
| Evidence retention | Artifacts nearing expiry/hold review | Privacy và preservation |
| Access rights | Auditor grants, suspicious exports | Vault access audit |
| Provenance integrity | Signature/digest/chain errors | Không che conflict |
| Change impact | Controls needing retest | Policy/model/vendor changes |

**Tỷ lệ PASS không nên tăng vì denominator giảm do loại controls khó kiểm.** Khi scope thay đổi, ghi policy/version/cause và so sánh cùng population hoặc diễn giải khác biệt.

### Điều kiện cảnh báo

- Restricted-data control FAIL hoặc high-impact UNKNOWN quá hạn.
- Evidence được submit bằng actor không có quyền.
- Auditor export chứa raw token/PII.
- Bằng chứng digest mismatch hoặc missing source events.
- Hold/retention expiry không có review.
- Unknown processor/subprocessor copy tăng.
- Rule/policy deploy version mới không có regression tests.
- Evidence coverage sụt do IAM scanner permission loss.
- Một issue `CLOSED` nhưng target verification vẫn PENDING.
- Snapshot report được sửa sau kỳ mà không có correction event.

SLO/threshold phải do owner đánh giá theo risk/required cadence; không bịa một mốc thời gian chung cho mọi data/luật.

## 44. Periodic review, control change và evidence refresh

Một control có thể đúng hôm nay nhưng sai sau khi:

- Thêm field/schema column chứa PII.
- Thêm AI/OCR provider hoặc model version.
- Đổi SaaS sharing default hoặc subprocessor.
- Nâng log agent/SDK và bật raw traces.
- Điều chỉnh IAM/tenant/role scope.
- Đổi retention/hold rules hoặc legal obligations.
- Thêm object versioning/backup region.
- Đổi RAG chunking/retrieval policy.
- Restore snapshot cũ hoặc chạy migration.
- Tái sử dụng bảng test có production-derived data.
- Chỉnh masking/tokenization và output declassification.
- Thay collector hoặc event schema của evidence system.

### Trigger table

| Thay đổi | Bằng chứng phải refresh |
| --- | --- |
| Classification taxonomy mới | Label tests, source mapping, runtime enforcement |
| Purpose/field projection đổi | Approved field matrix, E2E outbound test |
| External processor/subprocessor mới | Contract scope, dataflow, retention, egress |
| Access policy đổi | Authz negative tests, effective config |
| Log agent version đổi | No-raw sink tests, sampling coverage |
| Deletion process đổi | Tombstone/replay/target verification |
| Backup retention/snapshot đổi | Restore gate, immutable expiry evidence |
| AI/RAG provider/model đổi | Source lineage, data usage, retrieval tests |
| Evidence collector/schema đổi | Completeness/integrity/normalization tests |
| Incident finding | Root-cause remediation và follow-up evidence |

### Review evidence không phải lặp lại nguyên quy trình xóa

Sau khi chứng minh source đã xóa, **không restore dữ liệu thật** vào môi trường mở chỉ để kiểm. Dùng metadata và synthetic restore-gate test. Auditor cần đủ assurance nhưng nguyên tắc data minimization vẫn áp dụng.

## 45. Tabletop: evidence không đồng nhất giữa các bên

### Tình huống giả lập

Ngày 30/11/2026, nhóm Governance nhận thông báo từ ba nguồn:

- Security nói token của CRM vendor đã revoke.
- Data lifecycle nói 20 deletion requests có job `SUCCESS`.
- QA nói đã kiểm 12/12 test fixtures nhưng CI log chứa vài raw fake identity markers.
- Privacy cần xác định những kết luận nào có thể đưa vào báo cáo audit.

### Phân tích

1. **Token revoke:** cần identity/grant/access negative tests; còn historical downloads/recipient copies chưa rõ.
2. **20 deletion jobs:** phải map `canonical request → mandatory targets → verification`, không ghi 20/20 deleted.
3. **QA test 12/12:** cần biết fixtures có đại diện population, controls và runtime versions không. Raw fake markers trong log là **finding** của no-raw path, không tự là confirmed breach dữ liệu người thật.
4. **Vendor attestation:** product/account/region/time/backups/children có được nêu rõ không?
5. **Evidence registry:** có source/time/actor/version/integrity/evidenceRef không?
6. **Change/incident:** có scope change mới làm invalidate kết luận cũ?
7. **Privacy/legal:** có obligation review theo facts/contract applicable, không suy từ severity kỹ thuật.
8. **Auditor package:** bao gồm cả FAIL/PENDING và limitations, không chỉ screenshots xanh.
9. **Postmortem:** change action nào cải thiện collection/projection/risk?
10. **Repeatability:** có thể kiểm lại bằng synthetic negative tests và metadata-only evidence không?

### Kết quả tabletop đúng

```text
Audit assertion: Production deletion completed end-to-end
Status: NOT_ESTABLISHED
Why: job success does not verify all mandatory targets

Audit assertion: Old token revoked for tested service identity
Status: VERIFIED_WITH_SCOPE
Limitations: historical access/exfil unknown

Audit assertion: Log redaction effective for all paths
Status: FAILED_IN_TESTED_SCOPE
Why: synthetic forbidden marker reached observed CI log

Audit conclusion:
  Include precise evidence, scope, owner, follow-up deadlines.
  Do not claim global compliance.
```

## 46. Bài thực hành tổng hợp: lập audit package cho vòng đời dữ liệu

### Kiến trúc giả định

Một nền tảng quản lý hồ sơ:

- **A — Source inventory:** record, asset, classification/category và owner.
- **B — API/forms:** thu dữ liệu theo purpose/field allowlist.
- **C — IAM/PDP:** tenant/role/need-to-know.
- **D — Object storage:** ảnh giấy tờ, versions, metadata.
- **E — OCR processor và subprocessor:** temporary files, extraction outputs.
- **F — Kafka/CDC/DLQ:** copies và delayed replay.
- **G — Logs/APM:** traces, headers, diagnostics.
- **H — Analytics/BI:** aggregates, scheduled exports.
- **I — AI/RAG:** chunks, embeddings, retrieval.
- **J — Retention/deletion service:** tombstones, jobs, receipts.
- **K — Backup/DR:** snapshots, restore gate.
- **L — Nonproduction/CI:** synthetic test catalog, artifacts.
- **M — Governance evidence registry/vault:** artifact refs, reviews, retention.
- **N — Privacy/security/audit:** approvals, findings, exceptions.
- **O — Contract/processor inventory:** account, region, product, subprocessors.

Đây là một **mô hình giả lập**, không phải mô tả hạ tầng thật.

### Nguồn chứng cứ hiện có

Giả sử có 12 required controls (C01–C12) và tất cả đều thuộc kỳ review tháng 11/2026. Các giả định:

- C01–C08 có **adequate accepted evidence** để quyết định PASS/FAIL.
- C01–C04, C06–C07 PASS (6 controls).
- C05 có evidence hợp lệ cho FAIL vì raw synthetic marker trong CI/APM log.
- C08 có evidence hợp lệ cho FAIL vì RAG vẫn trả deleted synthetic document.
- C09 có evidence PENDING cho backup restore gate.
- C10 có artifact nhưng quá hạn/khác effective config (STALE).
- C11 có record collector “không đủ quyền xem AI provider internals” (UNKNOWN).
- C12 thiếu evidence cho subprocessor (MISSING).
- Có artifact/index entry cho C01–C11; C12 không có.

| Control | Assertion tóm tắt | Evidence status | Outcome | Action |
| --- | --- | --- | --- | --- |
| C01 Inventory | Known assets có owner/source | ACCEPTED | PASS | Periodic discovery |
| C02 Classification | Source labels theo taxonomy | ACCEPTED | PASS | Monitor schema change |
| C03 Collection | Only approved fields collected | ACCEPTED | PASS | Retest after API revision |
| C04 Access | Tenant isolation verified | ACCEPTED | PASS | Monitor role changes |
| C05 Redaction | No raw secret/PII in logs | ACCEPTED | FAIL | Disable capture and retest |
| C06 Sharing | Approved OCR purpose/fields | ACCEPTED | PASS | Check subprocessor changes |
| C07 Retention | Retention policies run and sampled | ACCEPTED | PASS | Monitor TTL/hold |
| C08 Deletion | Deleted records absent in RAG | ACCEPTED | FAIL | Fix replay/reindex and retest |
| C09 Backup | Restore applies current ledger | PENDING | UNKNOWN | Controlled restore-gate test |
| C10 Nonprod | No production data in test | STALE | UNKNOWN | Refresh provenance scan |
| C11 AI | Provider derived copies bounded | UNKNOWN | UNKNOWN | Contract/request vendor facts |
| C12 Subprocessor | Approved chain verified | MISSING | UNKNOWN | Resolve relationship and evidence |

### Bài toán 1 — Tính các chỉ số

Theo số liệu đã giả định:

\[
\text{Artifact presence}=\frac{11}{12}\approx91{,}7\%.
\]

\[
\text{Adequate evidence coverage}=\frac{8}{12}\approx66{,}7\%.
\]

\[
\text{Verified control PASS coverage}=\frac{6}{12}=50\%.
\]

Những con số không mâu thuẫn; chúng đo **artifact hiện diện**, **evidence đủ để quyết định**, và **control thực sự đạt**. C05/C08 có evidence tốt nhưng kết quả là FAIL.

### Bài toán 2 — Tạo evidence manifest cho C05

```yaml
evidence_packet:
  package_ref: PACK-C05-DEMO-104
  control_ref: C05
  assertion_ref: ASSERT-NO-RAW-LOGS-DEMO
  policy_ref: LOG-REDACTION-V3
  reporting_period_ref: "2026-11"
  source_system_ref: CI-APM-SYNTHETIC
  observed_artifact_ref: VAULT-LOG-TEST-104
  fixture_ref: FIX-AUDIT-TEST-104
  forbidden_marker_ref: SYNTHETIC_AUDIT_EVIDENCE_CANARY_7P4
  evidence_method_ref: SYNTHETIC_SINK_INSPECTION
  verification_state: VERIFIED_WITH_SCOPE
  control_outcome: FAIL
  result_reason: FORBIDDEN_MARKER_IN_OBSERVED_SINK
  collector_ref: AUDIT-COLLECTOR-TEST-104
  verifier_ref: AUDIT-REVIEWER-TEST-104
  finding_ref: FIND-LOG-REDACTION-104
  remediation_owner_ref: OBSERVABILITY-OWNER
  limitations_ref: ONLY_APPROVED_TEST_PATHS_CHECKED
  raw_production_data_in_packet: false
```

**Khác biệt quan trọng:** `verification_state=VERIFIED_WITH_SCOPE` ở đây xác nhận bằng chứng đã kiểm đúng **một control FAIL**. Không được đổi `control_outcome=PASS` chỉ vì evidence đã verified.

### Bài toán 3 — Tạo evidence manifest cho C08

```yaml
evidence_packet:
  package_ref: PACK-C08-DEMO-104
  control_ref: C08
  assertion_ref: ASSERT-RAG-DELETION-DEMO
  source_asset_ref: DOC-SYNTH-104
  source_revision: 12
  tombstone_ref: TOMBSTONE-TEST-104
  policy_ref: DELETION-CASE-V3
  test_method_ref: SYNTHETIC_NEGATIVE_RETRIEVAL
  observed_result: DOCUMENT_STILL_RETRIEVABLE
  verification_state: VERIFIED_WITH_SCOPE
  control_outcome: FAIL
  finding_ref: FIND-RAG-DELETE-104
  affected_target_ref: RAG-INDEX-TEST-104
  required_followup:
    - REINDEX_OR_DELETE_TARGET
    - CHECK_CDC_REPLAY_GUARD
    - REVERIFY_WITH_CURRENT_SOURCE_REVISION
    - REVIEW_PROCESSOR_COPIES
  limitations_ref: TEST_INDEX_ONLY
  evidence_ref: VAULT-RAG-TEST-104
```

Một retrieval test trên **index test** chỉ chứng minh lỗi trong scope test, không tự chứng minh production RAG đã lộ tài liệu thật.

### Bài toán 4 — Viết kết luận cho auditor

```text
Audit package: AUDIT-CASE-DEMO-2026-11
Scope: 12 required controls for synthetic platform model
Period: November 2026
Policy: AUDIT-EVIDENCE-GOV-V1 (draft example)

Artifact references present: 11/12 (91.7%)
Adequate accepted evidence:   8/12 (66.7%)
Controls verified PASS:        6/12 (50.0%)
Controls verified FAIL:        2
Evidence pending:             1
Evidence stale:               1
Evidence unknown visibility:  1
Evidence missing:             1

Findings:
  C05: Forbidden synthetic marker in observed CI/APM sink
  C08: Deleted synthetic document still retrievable in test RAG

Limitations:
  - Processor subprocessor coverage incomplete
  - AI provider internal copies not directly visible
  - Backup restore-gate verification pending
  - Nonproduction evidence needs refresh

Claim supported:
  Specified controls passed or failed within declared methods/period.

Claims NOT supported:
  "All controls are compliant"
  "No personal data ever leaked"
  "All backup and vendor copies were erased"
  "No unknown sources or subprocessors exist"
```

Đây là **báo cáo minh họa dựa trên số liệu giả**, không phải kết quả audit thực.

## 47. Nhiệm vụ thực hành cho người học

Từ mô hình mục 46, hãy:

1. Lập control–assertion–evidence matrix cho C01–C12.
2. Xác định population, period, tenant/environment và sampling frame.
3. Phân biệt adequate evidence với PASS outcome ở C05/C08.
4. Tính ba rates và giải thích số học.
5. Viết YAML policy và evidence manifest với opaque refs.
6. Kiểm JSON Schema và business validation cho evidence events.
7. Thiết kế SQL query tìm required assertions thiếu accepted evidence.
8. Viết positive/negative tests cho status untrusted và wrong source version.
9. Xây chain-of-custody cho C05: collector/transform/digest/vault/reviewer.
10. Tạo negative test tránh raw PII/secret trong audit package export.
11. Ghi action C08: reindex, CDC tombstone và processor follow-up.
12. Kiểm C09 restore gate bằng synthetic data ở quarantine.
13. Refresh C10 provenance khi dev/test environments đổi.
14. Yêu cầu C11 attestation đúng product/contract/region/model config.
15. Bổ sung C12 subprocessor graph và owner/escalation.
16. Tạo reviewer independence policy cho high-risk controls.
17. Lập retention/hold schedule cho metadata và restricted evidence.
18. Thiết kế audit package recipient access/expiry và delivery evidence.
19. Viết monitoring/KPI có pending/stale/unknown rõ ràng.
20. Đề xuất rollout và change triggers để evidence không stale.
21. Chạy tabletop cho missing evidence khi scanner mất IAM permission.
22. Soạn thông báo finding không tiết lộ PII vào general ticket.
23. Xử lý auditor yêu cầu full production dataset bằng phương án an toàn hơn.
24. Liệt kê evidence mà một vendor `ACK_RECEIVED` chưa chứng minh.
25. Viết câu kết luận audit không overclaim.

### Tiêu chí chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| Đúng unit/rate | Presence, adequacy, effectiveness tách riêng |
| Population | Denominator có nguồn/coverage |
| Provenance | Source/time/actor/version/method minh bạch |
| Data protection | No raw PII/credentials trong general registry |
| Target scope | Những hệ/copies chưa kiểm thành UNKNOWN |
| Governance | Approval, hold, reviewer, remediation có owner |
| Integrity | Hash/signature limits hiểu đúng |
| Reproducibility | Synthetic tests và referenced fixtures |
| Audit conclusion | PASS/FAIL/PENDING/UNKNOWN tách riêng |
| Remediation | Target verification, không ticket-only closure |

## 48. Các lỗi thường gặp và cách tránh

1. **Policy được ký là toàn hệ compliant** → kiểm deployment và operating effectiveness.
2. **Có log nghĩa là có evidence đủ** → map assertion, source, method và scope.
3. **Một screenshot cho toàn hệ** → ghi path/time và coverage.
4. **Coi test fixture PASS thay production review** → tách test và runtime evidence.
5. **Dùng raw customer export làm evidence** → metadata, synthetic fixtures, restricted review.
6. **Gắn full token trong ticket** → opaque refs, rotate/revoke nếu lộ.
7. **Hash artifact rồi suy mọi nguồn đáng tin** → trusted baseline và source provenance.
8. **Chữ ký hợp lệ nghĩa signer có thẩm quyền** → kiểm role/key lifecycle.
9. **WORM tức không thể lộ** → kiểm read access và retention.
10. **Audit log giữ vô thời hạn** → evidence-purpose retention/hold.
11. **Không biết source time** → ghi event/capture/ingest/verified times.
12. **Late event overwrite review** → versioned append-only corrections.
13. **Missing evidence tự thành PASS** → PENDING/UNKNOWN.
14. **Stale evidence được xem current** → freshness/retest.
15. **Reviewer tự phê duyệt thay đổi của mình** → separation of duties.
16. **Client tự gắn `VERIFIED`** → server-authoritative review.
17. **Đếm accepted evidence là controls PASS** → tách adequacy/outcome.
18. **Chỉ sample successful jobs** → population unbiased/due cohort.
19. **Dùng count hiện tại mà không có denominator** → source/sampling coverage.
20. **Không lấy các cases exception vào audit** → audit exceptions và bias.
21. **Chỉ dùng vendor marketing statement** → product/period/contract scope.
22. **Processor ACK là target verification** → scoped method/attestation.
23. **Không có subprocessor là không có data** → graph/unknowns.
24. **Class label trong catalog chứng minh data đúng** → field/content/lineage tests.
25. **Server 403 nghĩa không có access path khác** → negative tests và alternate routes.
26. **Mask UI nghĩa logs sạch** → test agent/APM/collector.
27. **Hash user ID là anonymous** → re-identification review.
28. **Partial export được gọi minimization đầy đủ** → verify field-to-purpose.
29. **DELETE 202 nghĩa all erased** → target ledger/verification.
30. **Object marker nghĩa old versions purged** → version-aware review.
31. **CDN invalidation requested nghĩa không còn served** → scoped edge tests.
32. **Backup restore success là policy safe** → current deletion/hold/classification gate.
33. **AI file deletion nghĩa weights unlearned** → provider method/limitations.
34. **RAG chunks không chứa raw ID nên public** → source lineage/access testing.
35. **Incident ticket closed nghĩa không còn risk** → verification/recipient/backup scope.
36. **Không cần xem contract revision** → exact service/account/region.
37. **Auditor cần admin toàn hệ** → least-privilege/time-bound review.
38. **Audit package link không expiry** → secure delivery, revoke/retention.
39. **Sao chép evidence sang vendor khác không review** → processor/purpose check.
40. **Dùng error tracker ghi raw verification payload** → no-raw audit.
41. **Không kiểm evidence collector mất quyền** → coverage/health alert.
42. **Bỏ raw finding để tăng PASS** → finding integrity, accountable remediation.
43. **Chỉ báo một compliance percentage** → present evidence/Pass/Fail/unknown separately.
44. **Một digest ở registry tự đủ** → hash/source/permissions independent trust.
45. **Kết luận toàn tổ chức từ một QA cohort** → scope-limited assertion.
46. **Không review approval effective dates** → time-valid policy/version joins.
47. **Không xét old audit package versions** → history/correction handling.
48. **Giữ evidence sau expiry để “phòng khi cần”** → retention review/disposal.
49. **Không track who accessed exported audit package** → access audit.
50. **Có control matrix nhưng không remediation owner** → action ledger.
51. **Không có test cho failure paths** → fault injection/negative coverage.
52. **Không retest sau schema/vendor/AI changes** → change-triggered refresh.
53. **Không phân biệt failure evidence với thiếu evidence** → outcome vs adequacy.
54. **Không có nguồn cho population** → ungrounded denominator.
55. **Log hash hợp lệ được coi source complete** → completeness controls.
56. **Evidence vault ra public link** → secondary data exposure.
57. **Production data copy dùng làm canary** → synthetic-only fixture.
58. **Không version reviewer decision** → immutable audit history.
59. **Nói đã certified vì bài Markdown được ghi** → nhầm authoring với audit thực.
60. **Bỏ unknown khi gửi executive summary** → không minh bạch về giới hạn.

## 49. Câu hỏi tự kiểm tra

1. Có một policy PDF đã ký có tự chứng minh runtime compliant không?
2. Audit evidence có thể là bằng chứng một control đã FAIL không?
3. Một evidenceRef có tự chứng minh evidence đáng tin và đầy đủ không?
4. Cần phân biệt decision, execution, target verification không?
5. Hash SHA-256 có chứng minh source log được thu đầy đủ không?
6. Chữ ký số có tự chứng minh signer có authority không?
7. WORM có tự đảm bảo không ai đọc raw data trái phép không?
8. Có nên ghi source event time và collector capture time riêng không?
9. Một on-call engineer tự duyệt evidence của mình luôn đủ independence không?
10. Khi audit sample 10/1000, có thể khẳng định mọi record compliant không?
11. Population/denominator có phải lấy từ tập được kiểm thực và nguồn đủ không?
12. Có thể giữ raw production PII trong general SIEM vô thời hạn “cho audit” không?
13. Một masked email có tự làm dataset anonymous không?
14. Retention và legal hold có áp cho chính evidence không?
15. Callback processor ACK có đồng nghĩa mọi backup xóa không?
16. Có thể chấp nhận scoped vendor attestation nhưng phải ghi limitations không?
17. Negative tenant test có kiểm một đường theo method mà không chứng minh toàn hệ không?
18. Restore backup cũ có cần current deletion/classification/hold ledger không?
19. AI/RAG chunks có thể cần source lineage và classification không?
20. Auditor có thể dùng opaque evidenceRefs thay export full customer data không?
21. Một control FAIL có adequate evidence có được tính là PASS không?
22. 8/12 accepted evidence có thể cùng tồn tại với 6/12 controls PASS không?
23. Evidence PENDING/STALE/UNKNOWN/MISSING có nên báo riêng không?
24. Nếu chỉ chọn các jobs SUCCESS để lấy denominator, rate có unbiased không?
25. Client gửi `verificationState=VERIFIED_WITH_SCOPE` có đáng tin mà không authz không?
26. Một canary không thấy trong APM có chứng minh vendor backup sạch không?
27. CI regression nên chạy khi schema/SDK/processor thay đổi không?
28. Audit package cũng cần access/retention/deletion governance không?
29. Data source không trong inventory có nên tự coi nonexistent không?
30. Markdown readback PASS có đồng nghĩa academic Content QA/compliance certification không?

**Đáp án:** Câu **2, 4, 8, 11, 14, 16–20, 22, 23, 27 và 28** là **có**. Các câu **1, 3, 5–7, 9, 10, 12, 13, 15, 21, 24–26, 29 và 30** là **không**.

Ở câu 11, nguồn để tạo denominator phải đủ tin cậy, có thể cần reconciliation với systems khác. Ở câu 22, **evidence đủ** cho một kết luận FAIL vẫn là accepted evidence, nhưng không là PASS. Ở câu 26, canary chỉ giới hạn ở các sink mà test kiểm được.

## 50. Thuật ngữ, checklist bàn giao và ghi nhớ

### Thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Audit evidence** | Bằng chứng hỗ trợ kiểm một assertion trong scope |
| **Control objective** | Mục tiêu của control được duyệt |
| **Assertion** | Mệnh đề cụ thể cần kiểm chứng |
| **Evidence artifact** | File/event/snapshot/record có nguồn |
| **Evidence registry** | Index metadata refs, states, provenance |
| **Restricted evidence vault** | Nơi giữ artifacts nhạy cảm có quyền |
| **Evidence adequacy** | Mức độ phù hợp/đủ tin để kết luận |
| **Control effectiveness** | Kiểm soát hoạt động đạt kỳ vọng? |
| **Population** | Tập đối tượng lẽ ra được kiểm |
| **Sampling** | Phương pháp chọn kiểm một phần population |
| **Provenance** | Nguồn, actor, revision, collection và history |
| **Chain-of-custody** | Chuỗi lưu giữ/truy cập/bàn giao evidence |
| **Digest/signature** | Công cụ hỗ trợ kiểm integrity và nguồn ký |
| **WORM** | Cơ chế hạn chế viết lại/xóa trong điều kiện cấu hình |
| **Scoped verification** | Kết luận chỉ trong target/time/method được kiểm |
| **Attestation** | Xác nhận của bên thứ ba có scope/assurance |
| **UNKNOWN** | Thiếu visibility/evidence, không tự PASS |
| **Residual risk** | Rủi ro còn lại có owner và next action |
| **Append-only correction** | Bổ sung quyết định mới mà không xóa lịch sử |
| **Evidence retention** | Vòng đời lưu/giữ/xóa của chính chứng cứ |
| **Audit package** | Bộ refs, matrix, results, findings và limitations cho auditor |

### Checklist cuối

- [ ] Control objective/assertion, period và population được phê duyệt.
- [ ] Evidence gắn source/asset/version/actor/method/timestamps.
- [ ] Decision, execution và verification tách riêng.
- [ ] Retention/hold/deletion và processor scope được đối soát.
- [ ] Test data thật sự synthetic, không raw production PII.
- [ ] Evidence registry chỉ giữ metadata tối thiểu.
- [ ] Restricted artifacts có access/expiry/audit.
- [ ] Reviewer/assessor có thẩm quyền và mức độc lập phù hợp.
- [ ] Hash/signature có trusted baseline và kiểm key lifecycle.
- [ ] Có sampling frame, denominator và source coverage.
- [ ] PASS, FAIL, PENDING, STALE, UNKNOWN, MISSING tách rõ.
- [ ] Findings/remediation có owner và target verification.
- [ ] Audit package có limitation statement, integrity và delivery evidence.
- [ ] Policy/processor/schema changes trigger retest.
- [ ] Completion claim không vượt quá bằng chứng đã kiểm.

### Ghi nhớ

**Audit evidence là cơ sở kiểm chứng governance, không phải một kho chứa logs hay file PDF.** Để chứng minh chính sách phân loại và tối thiểu hóa dữ liệu có hiệu lực, hãy bắt đầu bằng **control objective và assertion cụ thể**, khai báo **population, period, policy version, source/tenant/recipient/target scope**, rồi thu **decision, execution, verification và reviewer evidence** có provenance/integrity/freshness. Kết quả **PASS, FAIL, PENDING, STALE, UNKNOWN** phải được giữ riêng; bằng chứng đủ để kết luận **FAIL** vẫn là evidence có giá trị, còn artifact hiện diện không tự là control PASS. Dùng source refs/metadata tối thiểu và restricted evidence vault khi thật cần dữ liệu nhạy cảm, không gửi raw PII hoặc credentials qua SIEM, tickets hay audit packages. Kiểm cả **API/DB, logs, masks, third-party processors, AI/RAG, test data, retention/deletion, backup/restore và derived copies**; phân biệt ACK/job success với target verification có giới hạn. Hash, chữ ký và WORM hỗ trợ integrity nhưng không chứng minh accuracy/completeness. Khi auditor cần kết luận, cung cấp **control matrix, evidence lineage, sample/denominator/coverage, exceptions, method limitations và remediation ownership**. Điều quan trọng nhất là **nói đúng điều đã chứng minh và hiển thị trung thực điều còn chưa biết**, để governance thực sự cải thiện bảo vệ dữ liệu thay vì chỉ tạo hồ sơ kiểm toán đẹp.
