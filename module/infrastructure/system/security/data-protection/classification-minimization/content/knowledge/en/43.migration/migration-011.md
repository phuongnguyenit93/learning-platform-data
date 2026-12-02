# Migration evidence

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **migration evidence** (chứng cứ di chuyển dữ liệu) là tập hồ sơ có thể đối chiếu, tái hiện và kiểm toán cho **quyết định, phạm vi, biến đổi, truyền tải, đối soát, thực thi kiểm soát, cutover, rollback và dọn dẹp** trong một đợt migration cụ thể.
- Xác định **migration unit**, source/target scope, classification, data category, purpose, legal/contractual basis, tenant boundaries và owner trước khi chuyển dữ liệu.
- Phân biệt **source snapshot**, migration manifest, transform run, target ingest receipt, reconciliation result, authorization check, security verification và **completion approval**; không coi job status `SUCCESS` là toàn bộ chứng cứ hoàn tất.
- Lập **control–assertion–evidence matrix** cho các giai đoạn discovery, design, dry-run, extraction, transformation, load, verification, cutover, stabilization, decommission và rollback.
- Ghi version/lineage và traceability theo **source asset, source revision, target asset, transform version, run/batch/event IDs, schema version, policy version, cutover time**.
- Dùng **counts, keyed reconciliation, checksums/hashes, schema/constraint tests, business-semantic validation, referential integrity, classification inheritance, negative access tests** với giới hạn đúng, thay vì chỉ so tổng số dòng.
- Thiết kế **migration theo tối thiểu hóa dữ liệu**: chỉ chuyển approved fields/rows/copies, dùng masking hoặc pseudonymization đúng mục đích, kiểm free-text/OCR/metadata/hidden fields và không tạo data lake phụ từ staging/logs.
- Xử lý **CDC, dual-write, retries, DLQ, idempotency, source revisions, tombstones, late events và deletion/retention/legal hold** mà không hồi sinh dữ liệu đã xóa.
- Kiểm chứng **IAM/ABAC/RBAC, tenant isolation, approved recipients, network/region, encryption/key lifecycle, logging, storage, backups và test copies** tại cả source và target.
- Lập **cutover/rollback evidence gates** có owner, tiêu chí định lượng, exceptions, sign-off, residual risk và tính hợp lệ của restore/backfill.
- Quản lý evidence provenance, integrity, timestamps, confidentiality, retention và audit package, không đưa raw PII/secrets vào bảng metrics hoặc báo cáo.
- Xây **YAML migration policy, JSON Schema evidence manifest, PostgreSQL queries, Python reconciliation/tests và Java/Spring Boot boundary example**, cùng test matrix, synthetic canary và case study có số liệu kiểm được.
- Diễn đạt **PASS/FAIL/PARTIAL/PENDING/UNKNOWN** theo phạm vi, phương pháp và độ phủ; không tuyên bố mọi historical copies đã xóa chỉ vì target ứng dụng hoạt động.

Bài thuộc chương **Migration** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa, logs, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. **Migration evidence** phải nối được toàn bộ chuỗi đó khi dữ liệu thay đổi nơi lưu, hình dạng, người xử lý, quyền truy cập và thời hạn sống.

> **Nguyên tắc:** “Đã chuyển hết dữ liệu” không đồng nghĩa “đã chuyển đúng dữ liệu, đúng phạm vi, không phơi lộ, không phá retention/xóa và không còn bản sao cũ.” Migration cần chứng cứ **đúng của từng loại khẳng định**, không gom mọi thứ thành một dấu tick “done”.

## 1. Migration evidence là gì?

**Migration evidence** là thông tin được tạo/thu thập một cách có kiểm soát để chứng minh rằng một đợt chuyển dữ liệu thực hiện theo **approved migration plan**, bảo toàn hoặc thay đổi có chủ đích các thuộc tính dữ liệu, đáp ứng chính sách bảo mật/vòng đời và đạt **acceptance criteria** trong một scope xác định.

Nó gồm ít nhất bốn lớp:

1. **Intent/authorization:** Vì sao chuyển, ai duyệt, những dữ liệu/recipients/transform nào được phép?
2. **Execution/lineage:** Đã extract/transform/load những assets, versions, batches nào, vào targets nào?
3. **Target verification:** Nội dung/nhãn/quan hệ/quyền/retention/deletion ở target đúng không?
4. **Lifecycle/governance closure:** Cutover, cleanup, rollback safety, copy reconciliation, exceptions và handoff đã được phê duyệt chưa?

Một migration thường có nhiều bài toán đồng thời: **data correctness, privacy, security, operational recovery, compliance evidence và business continuity**. Một byte count chỉ chạm phần nhỏ trong đó.

## 2. Một ví dụ migration tưởng thành công

```text
Legacy customer DB -> New multi-tenant PostgreSQL
                       + object store + search index

Dashboard:
  rows extracted = 100000
  rows loaded    = 100000
  jobs SUCCESS   = 3/3

Nhưng:
  target tenantRef bị map sai 25 records
  free-text note chuyển cả thông tin không cần thiết
  source record đã deleted bị CDC replay
  old object versions còn public ở staging bucket
  processing purpose/retention không được chuyển
  target logs ghi raw contactEmail trong error path
  source backup và vendor exports chưa có cleanup owner

Kết luận:
  row_count PASS
  migration acceptance = NOT_MET
```

**Đếm đủ số lượng không chứng minh đúng bản ghi, đúng owner, đúng tenant, đúng nhãn hoặc đúng quyền xử lý.**

## 3. Các loại migration cần phân biệt

| Kịch bản | Rủi ro đặc thù | Evidence bổ sung |
| --- | --- | --- |
| Same-engine DB upgrade | Schema/extension, query/security semantics | DDL diffs, query/test parity |
| Cross-engine DB migration | Data types, collation, timezone, NULL, encoding | Type conversion matrix, value tests |
| Monolith → microservices | Split ownership, duplication, events | Domain/source-to-service lineage |
| Data warehouse move | Joins, aggregates, partitions, exports | Measure reconciliation, purpose/projection |
| On-prem → cloud | Region, IAM, transfer path, object permissions | Network/encryption/account boundary |
| Cloud provider/region change | Cross-border transfer, key lifecycle | Region/processor approval, key evidence |
| SaaS tenant/account move | External recipients, logs/backups | Contract/settings/share/attestations |
| File/object repository move | Metadata, versions, public links, EXIF | Object manifest, ACL/version tests |
| AI/RAG/vector store migration | Source linkage, embeddings, retrieval ACL | Chunk lineage, tenant negative tests |
| Backup/DR restoration migration | Stale policy/deletion/hold state | Restore gate and quarantine checks |
| Schema normalization/dedup | Record merges/splits, subject linkage | Mapping rules, collision review |
| Historical decommission | Old source, exports, copies, retention | Cleanup/retention/hold and evidence |

Không dùng cùng tiêu chí “100% rows copied” cho các trường hợp split, aggregation, data minimization hoặc de-identification vì **expected target population có thể khác nguồn một cách hợp lệ**.

## 4. Migration unit và “đã hoàn tất” nghĩa là gì?

Một migration có thể đếm theo:

- **Logical asset**: hồ sơ/tài liệu/dataset.
- **Record/entity**: row/business object.
- **Field**: cột/attribute trong source-to-target map.
- **Object version**: versioned file/media.
- **Partition/batch**: ngày, tenant, shard, topic.
- **Event/offset**: CDC/stream transition.
- **Subject**: cá nhân, có thể có nhiều records.
- **Tenant**: vùng cô lập theo khách hàng/tổ chức.
- **Target copy**: DB, cache, index, AI, vendor, backup.
- **Migration job/run**: attempt kỹ thuật.
- **Control assertion**: một yêu cầu chứng cứ phải PASS.

### Các trạng thái

```text
PLANNED
  -> APPROVED
  -> SOURCE_BASELINED
  -> EXTRACTED
  -> TRANSFORMED
  -> LOADED
  -> RECONCILING
  -> VERIFIED_WITH_SCOPE
  -> CUTOVER_APPROVED
  -> STABILIZING
  -> SOURCE_DECOMMISSION_REVIEW
  -> CLOSED_WITH_RESIDUAL_RISK

Failure/exception branches:
  FAILED | PARTIAL | BLOCKED | UNKNOWN | ROLLBACK_PENDING
```

**Một batch LOADED không tự hoàn tất control về legal hold, access, processor hoặc old backups**. Completion nên có **control-level gates**, không chỉ process status.

## 5. Scope contract: chính xác chuyển cái gì và không chuyển gì?

Một migration contract tối thiểu ghi:

1. `migrationRef`, business purpose và project owner.
2. `sourceSystemRef/targetSystemRef` cùng environment/account/region.
3. `sourceAssetRefs`, tenants, partition/time boundaries.
4. `classificationCategories` và authoritative policy versions.
5. `purposeRefs`/processing activities cho từng dữ liệu.
6. `fieldInclusion/exclusion`, transform/masking/aggregation rules.
7. `retentionPolicyRef`, age/expiry/hold và deleted tombstone rules.
8. `recipientProcessorRefs`/SaaS/AI providers.
9. `sourceSnapshotRef`, LSN/offset hoặc version/cutoff watermark.
10. `targetSchemaRef` và data mapping/lineage.
11. `acceptedEvidenceMethods` cho từng control.
12. `expectedOutputCardinality` và tolerance đã duyệt theo use case.
13. `securityInvariants`: IAM/tenant/region/egress/no raw logs.
14. `preflight/dryRun/cutover/rollbackAcceptance`.
15. `oldCopies/temporaryDataCleanup` và evidence retention.
16. `owners/approvers`, time window, change freeze.
17. `exceptions/knownGaps` và handling UNKNOWN.
18. `auditPackageRef`/version/review history.

Không ghi cả bảng source đầy đủ vào “scope JSON” chỉ để mô tả migration. **Manifest dùng opaque identifiers và metadata tối thiểu**, raw samples ở restricted review boundary khi thật cần.

## 6. Một migration có thể cố ý loại nhiều dữ liệu

Dữ liệu nguồn có thể chứa field hoặc records không cần cho purpose đích:

```text
Legacy record:
  customerId
  verificationStatus
  contactEmail
  identityImage
  oldSessionCookie
  deprecatedDeviceFingerprint
  internalAgentNote
  deletedAt
  retentionClass

Target purpose:
  Send approved status notification

Allowed output:
  notificationRecipientTokenRef
  verificationStatus
  templateRef
  purposeRef
  sourceRevisionRef

Must not copy:
  identityImage
  oldSessionCookie
  deprecatedDeviceFingerprint
  internalAgentNote
```

Vì thế, số target fields ít hơn nguồn **có thể là PASS về minimization**, không tự báo migration data loss. Nhưng **fields bắt buộc** bị mất hoặc biến đổi sai thì vẫn là FAIL.

### Ba đối chiếu cần tách

- **Expected included data:** đối soát completeness/value correctness.
- **Expected excluded data:** đối soát **absence at targets/secondary sinks**.
- **Legitimately retained separately:** hold/audit/backup theo policy, không gộp vào target serving data.

## 7. Control–assertion–evidence matrix theo từng giai đoạn

| Giai đoạn | Assertion | Evidence cần |
| --- | --- | --- |
| Discovery | Inventory nguồn và copies đủ scope | Catalog, cloud/SaaS discovery, reconciled gaps |
| Eligibility | Mỗi asset có purpose và retention basis | Policy/activity/hold refs và owner approval |
| Design | Mapping không tăng trường dữ liệu vô cớ | Approved field matrix, transform spec |
| Preflight | Source baseline và metadata version đáng tin | Snapshot/LSN/row/object manifests |
| Dry-run | Synthetic cases và negative tests PASS | Fixture run/version/results |
| Extract | Chỉ tập approved được đọc | Query/filter version, execution audit |
| Transfer | Đúng receiver/region/encryption boundary | Route/config/key/transport evidence |
| Transform | Values, labels, subjects và categories đúng | Deterministic versioned transforms + tests |
| Load | Target đúng namespace/schema/quota | Ingest manifest, idempotency evidence |
| Reconcile | Counts/keys/content/relations đáp ứng | Full/sampled checks, allowed tolerances |
| Access | Không mở quyền mới ngoài policy | Effective IAM/tenant/purpose negative tests |
| Sharing | Vendor nhận đúng scope | Contracts, processor account, outbound tests |
| Privacy | PII/secrets không rò staging/logs | Synthetic no-raw sink tests |
| Retention | Expiry/hold được chuyển đúng | Policy/TTL/hold mapping checks |
| Deletion | Tombstone thắng stale data | CDC/replay/restore tests, source revisions |
| Cutover | Gating criteria và sign-off đạt | Cutover decision with evidence bundle |
| Stabilization | Late events/reconciliation được theo dõi | Runtime monitoring, backlog exceptions |
| Cleanup | Temporary/old copies được xử lý | Per-target deletion/hold/backup inventory |
| Decommission | Source access và workloads đã chặn đúng | Read-only state, revoke, archive/retention |
| Rollback | Không tái lộ hoặc hồi sinh dữ liệu | Restore quarantine, current ledger checks |

Bảng chỉ là *khung*: mỗi control phải gắn **population, period, method, required thresholds, evidenceRef, reviewer và limitations**; không coi một screenshot là PASS cho tất cả.

## 8. Nguồn chứng cứ và độ tin cậy

| Nguồn | Chứng minh được | Chưa tự chứng minh |
| --- | --- | --- |
| Approved migration plan | Ý định/phạm vi/owner | Runtime làm đúng |
| Source snapshot manifest | Tập nguồn tại cutoff | Mọi shadow copies |
| CDC log/offset | Event stream đã đọc tới mốc | Consumer đã apply an toàn |
| ETL job report | Job chạy theo logic được ghi | Schema/value semantics đúng |
| Target row count | Cardinality tương ứng | Đúng keys/tenant/labels |
| Checksums | So sánh bytes/canonical values | Business meaning/authorization |
| Data contract tests | Kiểu/schema/constraints | Không có data thừa ngoài paths đã test |
| Negative authz test | Đường/actor đã test bị chặn | Mọi edge/recipient đều bị chặn |
| Vendor ACK | Bên nhận đã nhận yêu cầu | Mọi copy đã xóa |
| Deletion target verification | Một target đáp ứng method | Mọi backup/copy ngoài scope |
| Backup restore-gate test | Restore path synthetic có guard | Mọi snapshot đã purge |
| Reviewer sign-off | Thẩm quyền duyệt trên evidence | Evidence không có gap |
| Audit evidence package | Tập artifacts có nguồn, hạn chế | Chứng nhận compliance toàn tổ chức |

**Không có nguồn nào một mình đủ cho tất cả assertions**. Cần đối chiếu độc lập và giữ trạng thái chưa chắc chắn.

## 9. Lineage: chứng minh dữ liệu đã đi theo đường nào

Một lineage đủ dùng cần có:

- `sourceAssetRef` và source environment/account/tenant.
- `sourceRevisionRef`, snapshot/partition/cutoff.
- `migrationRunRef`/batch/event id và idempotency.
- `transformRef`/version, field mapping và projection.
- `targetAssetRef`/target region/tenant/storage type.
- `derivedAssetRefs`: cache, index, AI, analytics, logs, backups.
- `processorRelationshipRef`/contract and purpose.
- `classificationBefore/After` và approver khi downgrade.
- `retentionBefore/After`, holdRef, deletion/tombstone.
- `evidenceRefs` theo extract/load/verify/copy cleanup.
- `verificationScopeRef` và state.

```mermaid
flowchart LR
  S["Source asset + snapshot/revision"] --> E["Approved extract/projection"]
  E --> T["Versioned transform/masking"]
  T --> L["Target ingest/tenant namespace"]
  L --> V["Reconciliation + access verification"]
  L --> I["Search/analytics/AI derived"]
  L --> B["Backup/logs/temporary copies"]
  S --> D["Deletion/hold/retention ledger"]
  D -.-> E
  D -.-> L
  D -.-> I
  V --> A["Evidence bundle + cutover gate"]
  I --> A
  B --> A
```

**Lineage metadata** được bảo vệ như một data asset: stable subject identifiers, object keys hay processing refs có thể nhạy cảm nếu liên kết được với người thật.

## 10. Source snapshot và chứng cứ về điểm cắt

Khi dữ liệu thay đổi liên tục, phải định nghĩa *“nguồn tại thời điểm nào?”*.

### Các phương pháp thường gặp

- Consistent DB snapshot / transaction snapshot.
- LSN/WAL/binlog position/CDC offset.
- Object storage generation/version IDs.
- Partition boundary theo event time với watermark.
- API export pagination + cursor/ETag/version.
- Business freeze/change window có owner.
- Backup snapshot timestamp, integrity ref.
- Source-of-truth revision cho từng asset.

### Rủi ro

Một source count đo lúc 09:00 còn target count đo lúc 10:00, dữ liệu mới vẫn phát sinh, nên số không khớp dù migration đúng. Ngược lại, số khớp có thể do một record bỏ sót và một record trùng.

### Evidence nên ghi

```yaml
source_baseline:
  migration_ref: MIG-TEST-104
  source_system_ref: LEGACY-DB-TEST
  snapshot_ref: SNAPSHOT-TEST-104
  isolation_method_ref: CONSISTENT_SNAPSHOT
  extracted_at: "2026-11-30T08:00:00Z"
  source_lsn_ref: LSN-TEST-104
  schema_version_ref: CUSTOMER-SCHEMA-V7
  classification_policy_ref: DATA-CLASS-V3
  eligible_population_ref: ELIGIBLE-DATASET-TEST-104
  excluded_by_policy_ref: EXCLUSION-RULES-V3
  owner_approval_ref: APPROVAL-TEST-104
```

Dữ liệu ở đây là **synthetic illustration**. Source baseline là điều kiện để có phép đối soát meaningful, không tự là bằng chứng target correct.

## 11. Migration manifests phải chỉ rõ phạm vi được phép chuyển

Một manifest tốt tách:

1. **Approved included assets/fields/records**.
2. **Excluded/expired/deleted data** với reason.
3. **Restricted-on-hold data**, chỉ chuyển vào boundary được phép nếu policy yêu cầu.
4. **Derived copies** dự kiến tạo ra ở target.
5. **Temporary staging and retry copies** cần TTL/cleanup.
6. **Vendor/processor copies** và contracts.
7. **Unknown/missing inventory items** cần owner.
8. **Data classifications** và exact source revisions.
9. **Acceptance/verification methods** theo từng group.
10. **Scope change workflow** khi bổ sung data.

### Ví dụ

```text
Run MIG-TEST-104
  INCLUDE:
    CASE_STATUS fields at source revision <= approved cutoff
    approved recipient token refs (no raw contact)
  EXCLUDE:
    legacy session cookies
    expired verification images
    obsolete free-text notes
    records with effective delete tombstone
  HOLD:
    records under authorized legal hold (separate restricted target)
  UNKNOWN:
    one SaaS export outside inventory, owner to reconcile
```

**Không tự “migrate everything now, minimize later”** nếu đang tạo thêm bản sao PII và thiếu cơ sở xử lý. Chỉ chuyển tập cần thiết, hoặc chứng minh vì sao staged full copy là bắt buộc, có thẩm quyền, thời hạn và controls nghiêm ngặt.

## 12. Chứng cứ về data classification trước và sau migration

Một migration có thể làm sai classification bằng cách:

- Đổi tên cột nhưng không chuyển sensitivity tag.
- Flatten nested JSON làm mất field-level labels.
- Mapping `RESTRICTED` về `INTERNAL` do target không hỗ trợ level.
- Copy OCR text ra bảng analytics mà không kế thừa nhãn.
- Lẫn data của hai tenants trong một shared schema.
- Tách file và metadata, làm đứt source lineage.
- Sử dụng `PUBLIC` làm default khi label missing.
- Biến hash/token thành “anonymous” không có review.
- Thay đổi mục đích hoặc recipients nhưng không reclassify.
- Tạo audit logs chứa raw restricted fields.

### Assertions

- Rule/taxonomy compatibility và versioned mapping.
- Source authoritative label được ghi cùng revision.
- Target label không hạ trái authority.
- Unknown/conflict xử lý **restrict/review**, không default public.
- Derived artifacts có classification inheritance/review.
- Label changes propagate to caches/events/AI/vendor flows.
- Public outputs phải có approval exact transformation/version.
- Negative tests cho client-supplied false label.
- Mapping exceptions và owner được ghi.

### Counterexample

```text
Source:
  identityScan = RESTRICTED
Target:
  imageObject = CONFIDENTIAL
  ocrText = PUBLIC because detector found no ID regex

Expected:
  Missing/weak detector cannot override authoritative source policy.
  MIGRATION_CLASSIFICATION_GATE_FAIL / REVIEW_REQUIRED
```

## 13. Field-to-purpose mapping và minimization evidence

Xây ma trận:

| Source field | Target field | Purpose | Operation | Evidence |
| --- | --- | --- | --- | --- |
| `caseId` | `caseRef` | Case processing | Opaque reference | Approved transform |
| `verificationStatus` | `statusCode` | Status notify | Copy/enum map | Enum parity test |
| `contactEmail` | `recipientTokenRef` | Notify | Tokenize in secure boundary | No-raw sink test |
| `identityImage` | — | Không cần notify | Exclude | Target/sink absence test |
| `sessionCookie` | — | Hết mục đích | Exclude/delete | Source/target version check |
| `oldAgentNote` | — | Not approved | Exclude/review | Free-text scan + manifest |
| `retentionClass` | policy metadata | Lifecycle | Map policy ref | Target TTL/hold test |
| `sourceRevision` | `sourceRevisionRef` | Ordering | Preserve | CDC/replay test |

**Mỗi target field phải có justification**, không chỉ target schema hỗ trợ. Một field mới do target team thêm sau freeze phải qua change approval và tests; không cho silently expand export population.

## 14. Chứng cứ đối soát số lượng: hữu ích nhưng chưa đủ

Một migration có thể báo:

\[
N_{\text{source eligible}} = N_{\text{target expected}}
\]

chỉ khi mapping **1:1** và cutoff/filters ổn định. Nếu có dedup, split, aggregate hoặc exclusion hợp lệ, phải xây expected cardinality theo transform.

### Ví dụ

- Source có 120.000 records.
- 5.000 expired/out-of-purpose không được chuyển.
- 2.000 đã deleted theo authoritative tombstone.
- 3.000 records duplicate được hợp nhất thành 1.500 logical entities.

Giả sử ba tập trên **không giao nhau**, expected target là:

\[
120000 - 5000 - 2000 - (3000-1500) = 111500.
\]

**Không thể kết luận target sai vì ít hơn source 8.500 rows** nếu các reductions được policy/transform chấp thuận và có evidence. Ngược lại, nếu 3.000 duplicates được gộp sai làm mất người/tenant khác thì mặc dù số lượng khớp 111.500 vẫn FAIL.

### Bằng chứng bổ sung

- Per-partition/per-tenant counts.
- Included/excluded/merged/split counts với reason.
- Constraint/foreign-key violations.
- Duplicate/fan-out analysis.
- Source-to-target mapping completeness.
- Exception/error/retry queues.
- Independent sampling, risk-based content checks.
- Classification/retention/access tests.

## 15. Keyed reconciliation và integrity checks

### Không chỉ `COUNT(*)`

Đếm khóa nghiệp vụ và phiên bản:

- Missing source keys đã approved include.
- Unexpected target keys không tồn tại ở eligible source.
- Duplicate target keys.
- Cross-tenant collisions/joins.
- Source version mismatch.
- Changed values ngoài transform rules.
- Referential integrity giữa parent/child.
- Wrong category/classification/retention.
- Records đáng lẽ deleted nhưng target còn.
- Rows outside approved purpose.

### Canonical checksums

Hash có thể hỗ trợ so sánh **canonical serialization** khi:

1. Dùng cùng encoding/collation/normalization và null semantics.
2. Định nghĩa field order, type-specific format, timestamp precision/timezone.
3. Có record identity/context (tenant/source revision).
4. Không hash raw PII vào dashboard công khai.
5. Source/target canonical values được tạo trong protected boundary.
6. Hash algorithm được phê duyệt, digest source/provenance đáng tin.
7. Hash của data đã transform được so với **expected transformed source**, không raw source.

**Một hash match không chứng minh đúng business semantics hoặc mọi bản sao chưa xuất hiện ở nơi khác.** Nếu transform intentionally changes data, so raw hashes là test sai.

## 16. Referential integrity và business-semantic correctness

Đối soát phải xét:

- Foreign keys/case↔customer/document links.
- Tenant ownership và row-level permissions.
- Nullable vs missing fields.
- Enum mappings và default values.
- Precision decimal, money/currency fields.
- Dates/timezones/DST, timestamps rounding.
- Unicode normalization, collation và casefolding.
- JSON key duplication, array order và nested data.
- Binary/blob/object links, MIME, filename/EXIF.
- Pseudonymization token mapping và key lifecycle.
- Multi-valued contacts, consent/purpose flags.
- Data dedup/merge/split semantics.
- Aggregates, group size và re-identification risks.
- Soft deletes vs hard deletes.
- Historical versions/active views.
- Out-of-order CDC events.
- Generated IDs, sequence gaps và uniqueness.

### Ví dụ

```text
Source amount: 10.005 (precise decimal, approved context)
Target amount: 10.00 after floating conversion

Row count: PASS
Business parity: FAIL unless rounding rule explicitly approved.
```

Với dữ liệu identity/case status, “gần đúng” thường không đủ; threshold phải do business owner/risk owner xác nhận. Với aggregate analytics, tolerance có thể hợp lệ nếu được định nghĩa rõ.

## 17. Migration security evidence: nguồn, đường truyền và đích

### Boundary phải kiểm

1. **Source query permissions:** read only approved assets/fields/tenants.
2. **Extract host identity:** service account scoped, time-limited.
3. **Transport:** TLS/channel auth, target identity, network route.
4. **Transfer location/region:** đúng approved data residency và contract.
5. **Staging storage:** encrypted/access limited/TTL and no public link.
6. **Transform runtime:** logs no raw, temporary files controlled.
7. **Target IAM:** tenant/purpose/RBAC/ABAC/row-level security.
8. **Target encryption/key lifecycle:** KMS grants/rotation/migration.
9. **Processor/egress:** only approved OCR/AI/SaaS recipients.
10. **Backup/DR:** copies/restore roles, snapshot retention.
11. **CI/dev/test:** synthetic only or separately approved compliant data.
12. **Monitoring:** metadata-only audit, exposure checks.
13. **Emergency admin:** break-glass approval, expiry and review.
14. **Post-migration revocation:** source/test transfer credentials disabled.

### Negative tests

- Tenant B cannot read tenant A migrated asset.
- Untrusted client cannot change classification/purpose to gain access.
- Raw identityImage cannot appear in notification event.
- Restricted object not anonymous accessible at target/CDN.
- Old source export link no longer usable after approved decommission.
- Source owner hold prevents unauthorized purge.
- Restore cannot serve deleted/reclassified record before reconciliation.

**Chứng cứ security cần phân biệt config available, effective permission và observed result.** Một policy trong Git không chứng minh effective runtime ở cloud target.

## 18. Transfer, staging và temporary copies

Một đợt migration thường phát sinh nhiều bản ngoài source/target:

```text
source
  -> DB export file
  -> encrypted object staging
  -> transfer agent local cache
  -> transform worker scratch space
  -> dead-letter/bad-record queue
  -> target bulk load temp table
  -> validation snapshot
  -> debug logs/APM/metrics
  -> backup of target
```

### Bằng chứng phải có

- Staging/copy inventory với owner, classification và purpose.
- Approved expiry/deletion schedule hoặc hold.
- Encryption/access grants và public exposure checks.
- Logs và error handling không raw PII.
- Failed batch artifacts/poison records đã có quarantine policy.
- Transfer checksum/delivery receipt.
- Copy deletion request + target-specific verification.
- Processor/vendor temporary data contract/attestation.
- Cost/size/TTL guardrails không thay privacy controls.
- Rerun/retry không nhân bản uncontrolled copies.

**Temporary không tự có nghĩa an toàn hoặc sẽ biến mất.** TTL config cần hiệu lực/health monitoring và evidence expiry; tránh vô tình giữ staging dumps trong CI artifacts hoặc support tickets.

## 19. CDC, dual-write và delta reconciliation

Với migration online, snapshot ban đầu thường không đủ vì source tiếp tục nhận writes.

### Các mốc cần xác định

- `snapshotAt` và consistent source position `LSN0`.
- `cdcStartPosition`/`cdcEndPosition` của batch.
- Source schema/transform/policy versions trong mỗi event.
- `targetAppliedPosition` theo partition và consumer.
- Event time, ingestion time và processing time.
- Source revision/sequence per entity.
- Catch-up/liveness lag và cutover watermark.
- Duplicate/retry/DLQ/drop metrics.
- Tombstones/legal hold/classification change events.
- Final freeze/dual-write boundary.

```mermaid
flowchart TD
  S["Consistent source snapshot @ LSN0"] --> BULK["Bulk extract and load"]
  S --> CDC["CDC from LSN0 forward"]
  BULK --> TARGET["Target state, version-aware"]
  CDC --> NORMAL["Normalize, validate, deduplicate"]
  NORMAL --> TARGET
  TARGET --> PARITY["Key/value/tenant/label/retention reconciliation"]
  PARITY --> CAUGHT{"Lag and unknowns within approved gate?"}
  CAUGHT -- "No" --> RETRY["Investigate retry, DLQ, missing events"]
  RETRY --> CDC
  CAUGHT -- "Yes" --> CUT["Cutover decision and evidence"]
```

### Không nhầm offset với dữ liệu đã apply

Consumer `readOffset=9000` không chứng minh tất cả events `<=9000` đã **committed** vào target hoặc derivative sinks. Có thể có batches failed, retries, out-of-order, DLQ và target transaction rollback. Evidence cần ghi **applied and verified watermark** theo partition/table, không chỉ latest fetched offset.

### Dual-write

Dual-write có thể tạo trạng thái không đồng nhất nếu một sink commit thành công, sink kia thất bại. Cần outbox/transaction semantics hoặc reconciler, idempotency key và **observed parity evidence**; không tuyên bố atomicity giữa hai databases nếu thiết kế không bảo đảm.

## 20. Idempotency, duplicate và out-of-order evidence

Một source event có thể bị giao nhiều lần. Migration nên có:

- Stable eventRef/batchRef.
- Source aggregate revision.
- Target idempotency key trong correct tenant/scope.
- Dedupe trong thời hạn/retry window.
- Exactly-once *effect* nếu claim có cơ sở, không suy broker delivery semantics.
- Dead-letter retention/owner và reprocessing plan.
- Conflict resolution không hạ classification hoặc revive deletion.
- Target transaction commit evidence.
- Negative tests khi duplicate delivered/replayed.
- Event version/ordering gap detection.

### Ví dụ

```text
Source DOC-TEST-104:
  revision 9: CONTACT_UPDATED
  revision 10: CLASSIFIED_RESTRICTED
  revision 11: DELETED_TOMBSTONE

Delivery order:
  11, 9, 10, 11(retry)

Expected:
  target stays deleted/restricted as required by current policy
  no stale data recreated from revisions 9 or 10
  duplicate rev11 is idempotent
  evidence records stale replay attempts and target verification
```

Một **COUNT DISTINCT eventRef** không chắc đủ nếu hai events của cùng operation có ID khác; cần business idempotency/canonical source revision.

## 21. Migration và deletion ledger: chống hồi sinh dữ liệu

Một đợt migration thường dùng snapshot quá khứ nên có nguy cơ mang lại dữ liệu đã bị xóa.

### Bất biến cơ bản

Nếu record bị deletion decision có hiệu lực tại thời điểm serving target, dữ liệu đó **không được xuất hiện ở active serving paths** chỉ vì snapshot cũ chứa nó.

```mermaid
flowchart TD
  B["Source snapshot with historic records"] --> STAGE["Quarantine/staging ingest"]
  D["Current deletion/hold/retention ledger"] --> GATE["Eligibility + version reconciliation"]
  STAGE --> GATE
  GATE --> DEC{"Allowed to serve/process?"}
  DEC -- "No: deleted/expired/unapproved" --> X["Suppress, delete or restricted-hold handling"]
  DEC -- "Yes" --> PUB["Target activation with current controls"]
  PUB --> CHECK["Negative tests + tombstone replay checks"]
  CHECK --> EVID["Scoped migration evidence"]
  X --> EVID
```

### Evidence

- Source record ID + latest authoritative source revision.
- Delete tombstone/version/subject scope.
- Retention/purpose expiry và hold exceptions.
- Reconciliation job/run result per target.
- Target not-found/read-denial hoặc authorized alternate method.
- Cache/search/AI index/processor/backup status.
- Replay guard and restore gate test results.
- PENDING/UNKNOWN với owner khi copy không thể quan sát.
- Post-cutover monitoring to catch regressions.

### Trường hợp hold

Một record dưới legal hold không nhất thiết được phục vụ lại cho business purpose. Cần target restricted storage/limited processing theo hold basis và current access policy; không gộp với migration active dataset nếu policy không cho phép.

## 22. Retention-policy migration: không copy TTL sai

Dữ liệu nguồn có thể có **collectedAt**, **purposeEndAt**, **retentionClass**, **holdRef** và **expiryAt**. Khi chuyển sang target, đừng:

- Đặt `createdAt=now()` rồi khởi động lại thời hạn retention.
- Chuyển mọi records sang default retention dài nhất.
- Quên policy hiệu lực tại source/country/processing activity.
- Đánh dấu `UNKNOWN` như never-expire.
- Mất timezone/precision làm xóa sớm hoặc muộn.
- Cho một stale source field override current hold decision.
- Rút ngắn retention trái preservation obligation.
- Đổi storage class nhưng không đổi access/expiry.
- Dùng TTL cache làm bằng chứng physical erase backups.
- Không theo dõi object versions và derivative data.

### Ví dụ

```text
Source:
  collectedAt = 2025-04-01
  retentionEndsAt = 2026-12-01
  sourceRevision = 8
Migration:
  loadAt = 2026-11-30

Incorrect:
  target.retentionEndsAt = 2027-11-30  // 1-year-after-load
Correct:
  preserve approved effective expiry,
  re-evaluate current policy/hold,
  verify target scheduling and restrictions.
```

**Không giả định một universal retention duration**; phải ghi `retentionPolicyRef` và approved exception semantics cho từng data class/purpose.

## 23. Legal hold và regulatory/contract obligations trong migration

Migration có thể tác động hồ sơ cần được giữ:

- Kế toán/tài chính theo nghĩa vụ cụ thể.
- Investigation/forensic artifacts.
- Records thuộc dispute/litigation hold.
- Contract/processor termination obligations.
- Regulatory preservation constraints.
- Privacy/subject-right requests pending.
- Historic versions cần kiểm theo retention policy.
- Incident evidence trong restricted vault.

### Bắt buộc tách outcome

| Tình trạng | Target disposition | Evidence |
| --- | --- | --- |
| Approved migrate for active purpose | Active target đúng scope | Approval, mapping, runtime tests |
| Expired and no hold | Exclude/delete | Policy ref, tombstone, target absence |
| Legal hold valid | Restricted preservation target | Hold authority/scope/access |
| Hold expired/released | Re-evaluate deletion/migration | Revisioned decision |
| Incomplete legal decision | Quarantine/UNKNOWN | Owner, no silent serving |
| Processor copy subject to contract | Scoped request/restriction | ACK/attestation/visibility |

**“Không migrate” không đồng nghĩa “đã xóa source”**; vẫn cần separate source retention/disposal proof. Ngược lại, nếu hold hợp lệ, team không được xóa tài liệu bắt buộc bảo quản chỉ để đạt zero copies.

## 24. Access migration: policies và effective permissions

Đổi IAM/role mappings có thể vô tình mở rộng quyền:

- Legacy role `viewer` có semantics khác target `reader`.
- Target IAM default permissions khác.
- Row-level security chưa được bật.
- Tenant discriminator không được chuyển đúng.
- Service account có wildcard access.
- Audit/service principal không bị giới hạn purpose.
- Signed share URLs bị tái sử dụng.
- Public CDN website hosting tự bật.
- Debug endpoints/DB snapshots mở public.
- Processor support/admin access thay đổi.
- Backup restore account dùng privileged defaults.
- Data export endpoint không kiểm classification trước serving.

### Evidence gates

1. Mapping legacy role→target role được review.
2. Effective IAM/RBAC/ABAC policies theo target account/region.
3. Synthetic allow/deny tests theo actor/tenant/purpose.
4. Cross-tenant IDOR/BOLA negative tests.
5. Sensitive field masking/projection tests.
6. Break-glass policy và audit.
7. Old/source credentials expiry/revocation.
8. Public exposure surface scan trong approved scope.
9. Logs không chứa raw tokens/auth headers.
10. Change/deployment evidence gắn đúng revision.

**Một target đã mã hóa không thay authorization.** Encryption at rest giảm một số rủi ro nhưng không ngăn application admin/user tải data không được phép qua API.

## 25. Encryption và key migration evidence

Chuyển key có thể cần:

- KMS/HSM/key alias identity và ownership.
- Approved encryption algorithms/protocol versions.
- Source/target key grants và principals.
- Key material exportability/protection assumptions.
- Key wrapping/rewrapping operations.
- Cryptographic integrity/MAC của ciphertext.
- Envelope encryption metadata/version.
- Rotation schedule và revoked legacy access.
- Backup/replica key dependencies.
- Crypto-erasure feasibility và independent plaintext copies.
- Regional/processor access boundaries.
- Recovery drills và disaster scenarios.

### Không overclaim

- **Encrypted transfer** không bảo đảm đúng recipient và purpose.
- **Key rotated** không chứng minh old plaintext/logs đã bị xóa.
- **Key destroyed** không tự chứng minh physical erasure của mọi independent plaintext copies.
- **Checksum ciphertext pass** không chứng minh schema/tenant/labels chính xác.
- **Signed manifest** không chứng minh signer's authorization nếu key trust không được xét.

Một KMS grant quá rộng có thể tạo data exposure dù target storage policy private.

## 26. Object migration: versions, metadata, CDN và attachments

Đối với ảnh giấy tờ/PDF/log archive:

| Thuộc tính | Kiểm tra |
| --- | --- |
| Logical object identity | Source objectRef ↔ targetRef ổn định |
| Version/generation | Chuyển đúng các versions có purpose/hold |
| Content integrity | Canonical bytes/digest qua trusted boundary |
| Metadata | EXIF/PDF/filename/signed tags đã được kiểm |
| Classification | Source label kế thừa/review đúng |
| Access | ACL/tenant/source grant và signed URL semantics |
| Region | Approved location/processor/replication |
| Retention | Object lifecycle noncurrent versions/expiry |
| CDN/cache | Không public unintended cached previews |
| Thumbnails/OCR | Derived outputs và source lineage |
| Deletion | Tombstone và old versions/backup rules |
| Cleanup | Staging copies, export links, processor files |
| Evidence | Manifest + per-target tests và unknown |

### Lỗi thường gặp

Migrate object current v5 nhưng để v2 ở public old bucket; source decommission báo complete nhưng public path v2 vẫn tồn tại. **Target migration success và source decommission completeness phải là hai claims riêng.**

## 27. API/message contract migration evidence

Thay đổi schema producer/consumer có thể tạo data leak:

- Legacy full entity event → target status-only event.
- Old API responses với extra identity fields.
- Unknown JSON properties được preserve tự động.
- Headers/URLs chứa tokens trong telemetry.
- Events chứa stale classification/tenant context.
- DLQ giữ raw payload ngoài retention.
- Replay từ Kafka/CDC hồi sinh tombstoned data.
- Dual-publish làm data xuất hiện ở hai vendors.
- Consumer fails open khi missing purpose/label.
- Old API version được dùng sau cutover.
- Webhook recipients thay account/region.

### Validation

- Contract test của approved projection.
- Negative tests cho extra/untrusted fields.
- Source revision/classification/tenant bindings.
- Event schema version compatibility.
- Producer/consumer inventory and subscriptions.
- Outbox/CDC/dedup applied watermark.
- Dead-letter retention and replay guard.
- Egress policy + processor approved list.
- Sink-side synthetic evidence nơi được phép.
- Deprecation/retirement proof cho old endpoints.
- Không raw PII trong errors, traces và metrics labels.

### Câu hỏi

**Nếu API trả đúng dữ liệu nhưng access logs ghi full Authorization header, migration có PASS về security/minimization không?** Không; cần remediation và evidence no-raw ở log path.

## 28. Analytics/AI/RAG migration evidence

Với analytics và AI:

- Data source/model lineage và approved use/training settings.
- Query/view projections, row filters, tenant partitioning.
- Aggregation/small-group re-identification controls.
- RAG document/chunk/embedding sourceRefs.
- Vector index permissions và retrieval filters.
- Prompt/tool/eval/test artifacts, provider logs.
- Dataset release approval, field/category labels.
- Deletion propagation sang derived outputs.
- Provider/subprocessor storage account/tier/region.
- Model version và behavior drift trong retrieval.
- Public demo endpoints/BI dashboard exports.
- Staging/benchmark synthetic fixture provenance.

### Những claim cần tách

1. **Feature data parity**: approved features đúng giá trị/ngữ nghĩa.
2. **Purpose and minimization**: không mang extra raw identifiers.
3. **Access parity**: không cho unauthorized retrieval/cross-tenant.
4. **Deletion compliance**: tombstoned source không còn phục vụ từ index.
5. **Processor obligations**: approved routing và retention.
6. **Model unlearning**: không được suy từ xóa source file/index nếu model đã được train; cần method và vendor/technical scope riêng.

Một vector embedding có thể còn khả năng liên kết tới sensitive source. Không gắn `PUBLIC` mặc định chỉ vì không có raw identity number trong embedding.

## 29. Migration với dữ liệu dev/test và quality environments

**Dry-run không mặc định cho phép copy production dataset sang QA.**

### Lựa chọn an toàn

- Synthetic fixtures thể hiện cùng schema/business invariants.
- Synthetic tenant A/B, fake identity docs và fake tokens.
- Generated edge cases cho Unicode/NULL/duplicate/decimal.
- Metamorphic tests/properties trên fake datasets.
- Hash/count aggregate verification trong restricted production boundary khi cần.
- Controlled restricted sampling theo approval, không trích raw rows vào CI logs.
- Isolated backup/restore test và cleanup.
- Policy-approved de-identification với residual-risk review, nếu mục đích thực cần.
- Developer access/use audit, TTL và nonprod inventory.

### Bằng chứng

- Synthetic generator version và source provenance.
- No prod→dev unauthorized transfer gates.
- Pre/post test environment scan.
- CI artifacts/logs retention và no-raw policies.
- Temporary fake object/broker DLQ purge.
- Test processor account/region allowlist.
- Test review report và visibility limitations.

Một file tên `masked-prod-2026.csv` **không tự anonymous**; còn stable IDs, rare attributes hoặc mapping tables có thể tái nhận diện.

## 30. Third-party, cross-region và migration agreements

Migration có thể đổi:

- Cloud provider, legal entity, subprocessor chain.
- Data residency/region.
- Data usage/training/retention settings.
- Access support roles.
- Logging and diagnostic exports.
- Encryption KMS ownership.
- Deletion SLA/contract.
- Availability of export/return/delete functionality.
- Backup/DR locations and immutable periods.
- Data transfer mechanism.
- Incident/notification contact.

### Evidence requirements

1. Approved processing activity và legal/contract basis.
2. Effective DPA/service terms và exact account/product/tier.
3. Data field/category projection allowlist.
4. Cross-region transfer assessment khi áp dụng.
5. Processor/subprocessor inventory.
6. Secure transfer/read/egress control evidence.
7. Target access/retention/deletion settings.
8. Vendor import and data acceptance receipt.
9. Vendor active-data completion/old-system deletion attestation.
10. Known backups/support copies/limitations.
11. Contract termination and access revocation evidence.
12. Owner risk decision cho unknown copies.

**Vendor's “migration successful” email không chứng minh old source, backups hay logs đã được xử lý**. Gắn attestation đúng time/product/scope và giữ unknown statuses.

## 31. Cutover gates: khi nào cho phép chuyển traffic?

Cutover không nên chỉ là “row count PASS” hoặc “app health 200”.

| Gate | Acceptance criterion (ví dụ) | Evidence |
| --- | --- | --- |
| Scope | Approved manifest/version và exceptions | ApprovalRef |
| Source baseline | Consistent snapshot/watermark | SnapshotRef |
| Data completeness | Keyed reconciliation đạt điều kiện duyệt | ReconcileRef |
| Data correctness | Schema, values, relations, null/precision | TestRunRef |
| Classification | Labels/categories inherited/reviewed | Policy/LabelTestRef |
| Minimization | Forbidden fields không có ở target/sinks | NegativeTestRef |
| Tenant access | Cross-tenant denied theo test scope | AuthzTestRef |
| Sharing | Approved recipients and region only | EgressTestRef |
| Retention/hold | Current policies và exceptions mapped | LifecycleTestRef |
| Deletion | Tombstones/replay/restore gate tested | DeleteGateRef |
| Monitoring | No-raw telemetry, alerts, error budgets | ObservabilityRef |
| Recovery | Rollback plan và recovery methods tested | RollbackTestRef |
| Residual risk | PENDING/UNKNOWN có owner và approval | ExceptionRef |
| Cutover sign-off | Required approvers with effective time | DecisionRef |

### Không có một threshold chung

- Với identity/finance, một cross-tenant mismatch có thể là **hard stop** dù error rate nhỏ.
- Với aggregate analytics, sai số rất nhỏ có thể được chấp nhận nếu rule/impact đã duyệt.
- Với security invariants (public exposure, raw secrets, tombstone resurrection), **không lấy tỷ lệ overall PASS để che failure nghiêm trọng**.
- Legal hold và processor gaps có thể cần hold traffic/copy until evidence.
- Business availability tradeoffs phải được review, không tự bỏ privacy gate.

## 32. Rollback evidence: quay lại không được làm mất policy mới

Rollback có thể phục hồi chức năng nhưng cũng:

- Mở lại identity fields đã masked ở target.
- Phục hồi snapshots có records đã deleted.
- Chuyển traffic qua source dùng IAM cũ.
- Gửi event tới processor đã offboarded.
- Đổi retention/hold theo policy cũ.
- Reconnect CDN public old objects.
- Reenable debug logs raw data.
- Duplicate writes hoặc double notify.
- Mất event offsets/transaction consistency.
- Tạo thêm temporary backups/exports.

### Rollback acceptance

```text
Before rollback:
  freeze writes / capture authoritative watermark
  preserve delete/hold/classification decision ledger
  establish source-target-delta reconciliation
  inspect expected lost-write window and compensation
  confirm security/processor routing policy on rollback target

During rollback:
  isolate old snapshot from serving
  apply current tombstones and current access/retention
  test synthetic tenant/isolation/egress
  only then enable traffic

After rollback:
  reconcile copies and dual-write drift
  retire temporary credentials and staging copies
  record incident/exception/approval/evidence
```

**Rollback plan exists** không chứng minh rollback an toàn; cần controlled drill/test và timestamped artifact trong scope.

## 33. Source decommission và old copies

Hoàn tất migration phải xét số phận source:

- Source DB có còn accepting writes?
- Old API versions/credentials/cached exports còn accessible?
- Legacy service owners/access grants đã revoke?
- Processor vẫn nhận events từ source?
- Object versions và replicas còn public?
- Historical backups cần giữ hợp lệ đến khi nào?
- Logs/telemetry có raw fields bị bỏ quên?
- Data retention/hold ở source đã xét chưa?
- Old dev/test clones/extracted dumps đã cleanup?
- Archive/DR có phục vụ read ngoài approved purpose?
- Evidence vault có quyền và retention riêng?
- Contract termination yêu cầu return/delete notices?
- Có owner cho UNKNOWN copies ngoài inventory?

### Trạng thái theo target

```text
SOURCE_ACTIVE_WRITES: STOPPED_VERIFIED
SOURCE_READS: RESTRICTED
OLD_CDN_PATH: VERIFIED_DENIED
STAGING_BUCKET: DELETION_VERIFIED
PROCESSOR_CACHE: ATTESTED_WITH_SCOPE
IMMUTABLE_BACKUP: CONTROLLED_PENDING_EXPIRY
UNREGISTERED_EXPORT: UNKNOWN_OWNER_ASSIGNED
OVERALL: CLOSED_WITH_LIMITATIONS or PENDING per approved policy
```

Không nói **all copies erased** nếu immutable backup còn hoặc unexplored export có evidence thiếu. Tách **migration cutover complete** với **source/data lifecycle decommission complete**.

## 34. Migration evidence chain và chain-of-custody

Một evidence record nên có:

- Unique `evidenceRef`, `migrationRef`, assertion/control.
- Source system/target system/tenant/region.
- Actor/collector/verifier identity.
- Source baseline ref, data category và classification.
- Transformation/query/job version.
- Source event time, observation/capture/ingestion/review times.
- Snapshot/LSN/offset và target applied watermark.
- Artifact location **opaque ref**, not raw signed URL.
- Integrity digest/signature với trusted baseline khi applicable.
- Sample population/selection/denominator.
- Result enum, exceptions và limitations.
- Retention/hold, processor recipient, access grants.
- Prior evidenceRef/correction history và reviewer.

### Một chain

```text
Approved data scope / policy decision
  -> trusted source snapshot (revision+position)
  -> authenticated extract + field projection
  -> transform run/version
  -> target apply/commit receipt
  -> independently computed reconciliation tests
  -> security/lifecycle negative tests
  -> reviewer acceptance with exceptions
  -> cutover and aftercare evidence package
```

**Hash của payload không xác minh data source trung thực hoặc mapping đủ.** Signed manifest cũng không đảm bảo test đã chạy đủ trên target. Chain-of-custody phải kết hợp provenance, authorization, version và method.

## 35. Evidence privacy: không tạo kho PII mới khi chứng minh migration

Một số cách thu chứng cứ gây phản tác dụng:

- Export full source+target dumps vào review spreadsheet.
- Gắn email/phone/ID người thật vào test failure tickets.
- Log full SQL bind values và request headers.
- Đưa raw customer records vào CI snapshot artifacts.
- Tải sample lên external AI/tool không approved.
- Gửi signed cloud URLs qua chat để auditor đọc.
- Tạo permanent mapping file của pseudonymized IDs.
- Giữ unredacted PDF screenshots không có retention.
- Gửi backup key material vào runbook.
- Dùng public dashboard để hiển thị exposed object paths.

### Metadata-safe alternative

```json
{
  "evidenceRef": "EVID-MIG-TEST-104",
  "migrationRef": "MIG-TEST-104",
  "assertionRef": "ASSERT-TENANT-PARITY",
  "sourceSnapshotRef": "SOURCE-SNAP-TEST-104",
  "targetRevisionRef": "TARGET-REV-TEST-104",
  "testMethodRef": "SYNTHETIC_CROSS_TENANT_NEGATIVE",
  "result": "VERIFIED_WITH_SCOPE",
  "evidenceVaultRef": "VAULT-TEST-104",
  "collectorRef": "COLLECTOR-TEST-104",
  "verifierRef": "REVIEWER-TEST-104",
  "observedAt": "2026-11-30T09:35:00Z",
  "scopeLimitationsRef": "TEST-TENANTS-ONLY"
}
```

Đây là **dữ liệu giả**. Trong production, access đến evidence vault phải có purpose/role/expiry/audit và evidence cũng được phân loại, retained/deleted theo policy.

## 36. YAML: migration evidence policy và acceptance gates

Mẫu sau là **specification cần review**, không phải workflow chạy được nếu chưa gắn vào hệ thống thực:

```yaml
migration_evidence:
  policy_id: MIGRATION-EVIDENCE-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-migration-control-owner

  identification:
    migration_ref: MIG-TEST-104
    source_system_ref: LEGACY-CASE-DB
    target_system_ref: NEW-CASE-PLATFORM
    source_environment: APPROVED-SOURCE
    target_environment: APPROVED-TARGET
    source_snapshot_ref: SOURCE-SNAPSHOT-TEST-104
    source_watermark_ref: SOURCE-LSN-TEST-104
    target_schema_ref: CASE-SCHEMA-V4
    transformation_ref: CASE-MAPPING-V3
    classification_policy_ref: DATA-CLASSIFICATION-V3
    purpose_policy_ref: CASE-VERIFICATION-V3

  scope:
    approved_population_ref: ELIGIBLE-POPULATION-TEST-104
    included_and_excluded_field_matrix: required
    tenant_and_region_boundaries: required
    processors_and_subprocessors: required_or_unknown
    subject_deletion_and_hold_ledger: required
    copy_and_staging_inventory: required
    unknown_source_or_target_assets: NOT_AUTO_IGNORED

  execution:
    source_position_and_isolation: required
    extract_query_and_field_projection_version: required
    transform_version_and_job_identity: required
    target_transaction_receipt: required
    idempotency_and_duplicate_handling: required
    cdc_applied_watermark_by_partition: required
    late_and_out_of_order_events: required
    no_raw_pii_in_general_logs: true

  assertions:
    intended_schema_and_semantics: required
    keyed_completeness_and_unexpected_records: required
    count_and_expected_transform_cardinality: required
    tenant_ownership_and_referential_integrity: required
    classification_no_unauthorized_downgrade: required
    purpose_field_minimization_and_absence: required
    runtime_access_and_external_egress: required
    retention_hold_deletion_preservation: required
    source_tombstone_prevents_resurrection: required
    backup_restore_current_ledger_gate: required

  evidence:
    control_assertion_result_ref: required
    collector_and_verifier_ref: required
    source_and_target_revision_refs: required
    timestamps_and_method: required
    population_denominator_and_coverage: required
    digest_or_integrity_ref_if_policy_requires: true
    evidence_limitations_and_unknowns: required
    raw_customer_data_in_general_registry: prohibited
    restricted_evidence_vault: required

  cutover:
    gate_policy_ref: MIGRATION-CUTOVER-GATE-V1
    security_and_privacy_hard_stops: required
    exception_risk_owner_approval: required
    rollback_quarantine_and_reconciliation: required
    post_cutover_replay_and_regression_monitoring: required

  decommission:
    old_source_access_restriction: required
    staging_copy_purge_verification: required
    source_backup_and_hold_mapping: required
    vendor_processor_attestation: scoped
    unresolved_copy_targets: PENDING_OR_UNKNOWN
    no_all_copies_erased_claim_without_proof: true

  governance:
    approval_ref: null
    required_reviewers:
      - source-data-owner
      - target-service-owner
      - data-security
      - privacy-and-legal
      - migration-operations
```

### Giải thích các nhánh chưa rõ

`required_or_unknown` có nghĩa **thiếu visibility thì ghi UNKNOWN**, không phải được bỏ qua. `approval_ref: null` cho biết ví dụ chưa được duyệt. Những gates như `classification_no_unauthorized_downgrade` phải được chuyển thành rules và negative tests theo taxonomy của hệ thực, không chỉ YAML.

## 37. YAML manifest của một batch migration

```yaml
migration_batch:
  schema_version: 1
  migration_ref: MIG-TEST-104
  run_ref: RUN-TEST-104
  batch_ref: BATCH-TEST-104
  source_system_ref: SOURCE-TEST
  target_system_ref: TARGET-TEST
  source_tenant_scope_ref: TENANT-TEST-A
  target_tenant_scope_ref: TENANT-TEST-A
  source_snapshot_ref: SNAPSHOT-TEST-104
  source_revision_range_ref: SOURCE-REV-RANGE-TEST
  extract_policy_ref: MINIMIZED-EXTRACT-V3
  transform_ref: TRANSFORM-TEST-V3
  target_schema_ref: SCHEMA-TEST-V4
  classification_policy_ref: CLASSIFY-TEST-V3
  retention_policy_ref: RETENTION-TEST-V3
  deletion_ledger_watermark_ref: DELETION-WATERMARK-TEST

  counts:
    source_total: 120000
    expired_excluded: 5000
    deleted_excluded: 2000
    duplicates_collapsed_from: 3000
    duplicates_collapsed_to: 1500
    expected_target: 111500
    observed_target: null

  verification:
    keyed_reconciliation: PENDING
    semantic_parity: PENDING
    classification_inheritance: PENDING
    minimization_no_forbidden_fields: PENDING
    cross_tenant_negative_test: PENDING
    tombstone_replay_test: PENDING
    cdc_watermark_applied: UNKNOWN
    staging_cleanup: PENDING
    backup_restore_gate: PENDING

  governance:
    reviewer_ref: null
    cutover_decision: NOT_APPROVED
    exceptions_ref: MIG-EXCEPTIONS-TEST
    evidence_package_ref: EVID-PACK-TEST-104
```

Các số minh họa đúng theo giả định **ba tập loại trừ không giao nhau**. `observed_target: null` chưa có kết quả thì không được đánh PASS. Cần lưu intermediate counts/merge rules để biết vì sao target dự kiến ít hơn nguồn.

## 38. JSON Schema: một migration verification event

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "MigrationVerificationEventV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "eventRef",
    "migrationRef",
    "batchRef",
    "sourceSnapshotRef",
    "targetRevisionRef",
    "assertionRef",
    "verificationState",
    "methodRef",
    "observedAt"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "migrationRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "batchRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "sourceSnapshotRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "targetRevisionRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "sourceWatermarkRef": {"type": "string", "maxLength": 100},
    "targetWatermarkRef": {"type": "string", "maxLength": 100},
    "assertionRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "controlRef": {"type": "string", "maxLength": 100},
    "sourceSystemRef": {"type": "string", "maxLength": 100},
    "targetSystemRef": {"type": "string", "maxLength": 100},
    "scopeRef": {"type": "string", "maxLength": 120},
    "sourceSchemaVersionRef": {"type": "string", "maxLength": 100},
    "targetSchemaVersionRef": {"type": "string", "maxLength": 100},
    "transformVersionRef": {"type": "string", "maxLength": 100},
    "classificationPolicyRef": {"type": "string", "maxLength": 100},
    "verificationState": {
      "enum": [
        "UNREVIEWED", "PASS_WITH_SCOPE",
        "FAIL", "PENDING", "UNKNOWN", "NOT_APPLICABLE_WITH_BASIS"
      ]
    },
    "methodRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "observedAt": {"type": "string", "format": "date-time"},
    "capturedAt": {"type": "string", "format": "date-time"},
    "reviewedAt": {"type": "string", "format": "date-time"},
    "collectorRef": {"type": "string", "maxLength": 100},
    "verifierRef": {"type": "string", "maxLength": 100},
    "evidenceRef": {"type": "string", "maxLength": 120},
    "limitationsRef": {"type": "string", "maxLength": 120},
    "integrityDigestRef": {"type": "string", "maxLength": 120},
    "retentionPolicyRef": {"type": "string", "maxLength": 100}
  }
}
```

**Schema pass chỉ xác nhận dữ liệu có cấu trúc phù hợp một số rules**. Production cần kiểm thêm:

- Authenticated collector/verifier có quyền gửi event/declare PASS.
- Source/target/tenant/snapshot/transform/policy versions khớp approved run.
- Method được chấp nhận cho assertion và có evidence thật.
- Source snapshot/watermark vẫn hợp lệ, event chưa bị superseded.
- Reviewer/approver độc lập đúng mức và time-valid.
- `NOT_APPLICABLE` có exception basis/authority, không do scanner tự tạo.
- ArtifactRefs resolve qua restricted vault và no raw token URLs.
- Duplicate-key JSON/parser/Unicode/timestamp validation.
- Prevent replay/out-of-order overwrites, idempotency on eventRef.
- Completeness population/source inventory.
- Retention/hold của evidence.
- Unknown targets không tự loại khỏi cutover decision.

## 39. PostgreSQL: migration registry và evidence model

Schema là **ví dụ học tập**. Trong môi trường thật cần access controls, partitioning, immutable event log, data retention, code/review và validation.

```sql
CREATE TABLE migration_runs (
    migration_ref             TEXT NOT NULL,
    run_ref                   TEXT PRIMARY KEY,
    source_system_ref         TEXT NOT NULL,
    target_system_ref         TEXT NOT NULL,
    source_snapshot_ref       TEXT NOT NULL,
    source_watermark_ref      TEXT NOT NULL,
    transform_version_ref     TEXT NOT NULL,
    policy_version_ref        TEXT NOT NULL,
    run_state                 TEXT NOT NULL,
    started_at                TIMESTAMPTZ NOT NULL,
    completed_at              TIMESTAMPTZ
);

CREATE TABLE migration_asset_scope (
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    source_asset_ref          TEXT NOT NULL,
    tenant_scope_ref          TEXT NOT NULL,
    source_revision_ref       TEXT NOT NULL,
    inclusion_decision        TEXT NOT NULL,
    exclusion_reason_ref      TEXT,
    expected_target_asset_ref TEXT,
    classification_ref        TEXT NOT NULL,
    purpose_ref               TEXT NOT NULL,
    retention_policy_ref      TEXT NOT NULL,
    PRIMARY KEY (run_ref, source_asset_ref, tenant_scope_ref)
);

CREATE TABLE migration_target_facts (
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    target_asset_ref          TEXT NOT NULL,
    tenant_scope_ref          TEXT NOT NULL,
    source_asset_ref          TEXT,
    source_revision_ref       TEXT,
    target_revision_ref       TEXT NOT NULL,
    target_state              TEXT NOT NULL,
    observed_at               TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_ref, target_asset_ref, tenant_scope_ref)
);

CREATE TABLE migration_verification_events (
    event_ref                 TEXT PRIMARY KEY,
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    assertion_ref             TEXT NOT NULL,
    method_ref                TEXT NOT NULL,
    result_state              TEXT NOT NULL,
    source_watermark_ref      TEXT,
    target_watermark_ref      TEXT,
    evidence_ref              TEXT NOT NULL,
    reviewer_ref              TEXT,
    observed_at               TIMESTAMPTZ NOT NULL,
    recorded_at               TIMESTAMPTZ NOT NULL,
    limitations_ref           TEXT
);

CREATE TABLE migration_cutover_decisions (
    decision_ref              TEXT PRIMARY KEY,
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    decision_state            TEXT NOT NULL,
    gate_policy_ref           TEXT NOT NULL,
    approved_by_ref           TEXT NOT NULL,
    evidence_bundle_ref       TEXT NOT NULL,
    effective_at              TIMESTAMPTZ NOT NULL,
    recorded_at               TIMESTAMPTZ NOT NULL
);

CREATE TABLE migration_copy_cleanup (
    cleanup_ref               TEXT PRIMARY KEY,
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    target_copy_ref           TEXT NOT NULL,
    copy_type                 TEXT NOT NULL,
    owner_ref                 TEXT NOT NULL,
    cleanup_state             TEXT NOT NULL,
    evidence_ref              TEXT,
    retention_hold_ref        TEXT,
    verified_at               TIMESTAMPTZ
);
```

### Những ràng buộc còn phải bổ sung

- Asset scope should key stable source identity + correct tenant; nếu sourceAssetRef không unique globally, namespace.
- Effective source-to-target mapping có thể **1:n/n:1**; bảng minh họa không đủ cho merge/split, nên có mapping bridge và event history.
- Target observation snapshot theo batch/cutoff, không dùng current state để reconstruct historical runs tùy tiện.
- Reviewer/evidence events không được client tự set PASS mà thiếu authority.
- Chứng cứ source data phải có read-only/nonraw semantics.
- Immutable corrections thay overwrite `run_state` nếu cần audit history.
- Relational constraints không phát hiện shadow copies/processor exports.
- Dữ liệu refs vẫn có thể nhạy cảm và cần RLS/access audit.
- Bảng `migration_copy_cleanup` cần per-target verification method và separate ACK/physical expiry states trong production.

## 40. SQL: phát hiện missing, unexpected và cross-tenant targets

Giả sử một batch mapping 1:1 được duyệt, `migration_asset_scope` chứa eligible rows có `inclusion_decision='INCLUDE'` và expected target key. Queries chỉ dùng refs, không xuất raw production values.

### Source assets thiếu ở target

```sql
SELECT
    s.run_ref,
    s.source_asset_ref,
    s.tenant_scope_ref,
    s.expected_target_asset_ref
FROM migration_asset_scope s
LEFT JOIN migration_target_facts t
  ON t.run_ref = s.run_ref
 AND t.target_asset_ref = s.expected_target_asset_ref
 AND t.tenant_scope_ref = s.tenant_scope_ref
WHERE s.run_ref = 'RUN-TEST-104'
  AND s.inclusion_decision = 'INCLUDE'
  AND t.target_asset_ref IS NULL;
```

### Target records không có approved scope

```sql
SELECT
    t.run_ref,
    t.target_asset_ref,
    t.tenant_scope_ref
FROM migration_target_facts t
LEFT JOIN migration_asset_scope s
  ON s.run_ref = t.run_ref
 AND s.expected_target_asset_ref = t.target_asset_ref
 AND s.tenant_scope_ref = t.tenant_scope_ref
 AND s.inclusion_decision = 'INCLUDE'
WHERE t.run_ref = 'RUN-TEST-104'
  AND s.source_asset_ref IS NULL;
```

### Detect mapping cross-tenant (illustrative)

```sql
SELECT
    s.source_asset_ref,
    s.tenant_scope_ref AS expected_tenant_ref,
    t.tenant_scope_ref AS actual_tenant_ref
FROM migration_asset_scope s
JOIN migration_target_facts t
  ON t.run_ref = s.run_ref
 AND t.target_asset_ref = s.expected_target_asset_ref
WHERE s.run_ref = 'RUN-TEST-104'
  AND s.inclusion_decision = 'INCLUDE'
  AND s.tenant_scope_ref <> t.tenant_scope_ref;
```

**Giới hạn:** Nếu target ID cố ý split/merge hoặc được ánh xạ khác, cần approved mapping bridge. Nếu một record target có tenant sai nhưng trùng ID, query cross-tenant vẫn hữu ích để phát hiện; queries missing/unexpected không tự đảm bảo mọi sourceRevision, value, label, retention đúng. Các joins phải theo đúng run/snapshot/version, và source population đã đủ inventory. Không kết luận “0 missing = migration đúng hoàn toàn”.

## 41. Python: đối soát semantic trên synthetic source–target

Ví dụ sau kiểm **source eligible → target expected**, gồm identity/tenant, classification, projection, tombstones, unexpected keys và value semantics. Đây là code mô phỏng, không chạy/đọc production datasets.

```python
from dataclasses import dataclass

LEVEL_RANK = {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "CONFIDENTIAL": 2,
    "RESTRICTED": 3
}

@dataclass(frozen=True)
class SourceRow:
    tenant: str
    asset: str
    status: str
    classification: str
    revision: int
    eligible: bool
    deleted: bool

@dataclass(frozen=True)
class TargetRow:
    tenant: str
    asset: str
    status: str
    classification: str
    source_revision: int
    fields: tuple[str, ...]

@dataclass(frozen=True)
class ReconcileResult:
    expected_count: int
    target_count: int
    missing: tuple[tuple[str, str], ...]
    unexpected: tuple[tuple[str, str], ...]
    wrong_values: tuple[tuple[str, str], ...]
    weakened_labels: tuple[tuple[str, str], ...]
    forbidden_fields: tuple[tuple[str, str], ...]
    duplicated: tuple[tuple[str, str], ...]
    stale_revisions: tuple[tuple[str, str], ...]

ALLOWED_FIELDS = {
    "tenant", "asset", "status",
    "classification", "source_revision"
}

def reconcile(
    sources: list[SourceRow],
    targets: list[TargetRow]
) -> ReconcileResult:
    eligible = {
        (s.tenant, s.asset): s
        for s in sources if s.eligible and not s.deleted
    }
    # In a production implementation, detect duplicate source keys
    # before building a dictionary; this fixture assumes unique source.
    actual: dict[tuple[str, str], TargetRow] = {}
    duplicate_keys: set[tuple[str, str]] = set()
    for t in targets:
        key = (t.tenant, t.asset)
        if key in actual:
            duplicate_keys.add(key)
        else:
            actual[key] = t

    expected_keys = set(eligible)
    actual_keys = set(actual)
    missing = expected_keys - actual_keys
    unexpected = actual_keys - expected_keys

    wrong_values = set()
    weakened = set()
    forbidden = set()
    stale = set()
    for key in expected_keys & actual_keys:
        src, dst = eligible[key], actual[key]
        if src.status != dst.status:
            wrong_values.add(key)
        if LEVEL_RANK[dst.classification] < LEVEL_RANK[src.classification]:
            weakened.add(key)
        if set(dst.fields) - ALLOWED_FIELDS:
            forbidden.add(key)
        if dst.source_revision != src.revision:
            stale.add(key)

    return ReconcileResult(
        expected_count=len(eligible),
        target_count=len(targets),
        missing=tuple(sorted(missing)),
        unexpected=tuple(sorted(unexpected)),
        wrong_values=tuple(sorted(wrong_values)),
        weakened_labels=tuple(sorted(weakened)),
        forbidden_fields=tuple(sorted(forbidden)),
        duplicated=tuple(sorted(duplicate_keys)),
        stale_revisions=tuple(sorted(stale))
    )

SAMPLE_SOURCES = [
    SourceRow("T-A", "DOC-1", "VERIFIED", "RESTRICTED", 4, True, False),
    SourceRow("T-A", "DOC-2", "PENDING", "CONFIDENTIAL", 7, True, False),
    SourceRow("T-A", "DOC-3", "DELETED", "RESTRICTED", 8, True, True)
]

SAMPLE_TARGETS = [
    TargetRow(
        "T-A", "DOC-1", "VERIFIED", "RESTRICTED", 4,
        ("tenant", "asset", "status", "classification", "source_revision")
    ),
    TargetRow(
        "T-A", "DOC-2", "PENDING", "CONFIDENTIAL", 7,
        ("tenant", "asset", "status", "classification", "source_revision")
    )
]
r = reconcile(SAMPLE_SOURCES, SAMPLE_TARGETS)
assert r.expected_count == 2
assert r.target_count == 2
assert not any((
    r.missing, r.unexpected, r.wrong_values,
    r.weakened_labels, r.forbidden_fields,
    r.duplicated, r.stale_revisions
))
```

### Giới hạn nghiêm túc

- Không dùng `dict comprehension` trên source có duplicate keys mà không detect; ví dụ assume unique source.
- Level ranks chỉ là **taxonomy minh họa**; sensitivity có categories/tenant/purpose constraints không thể so bằng một số.
- Một approved declassification exact-output có thể hợp lệ nhưng đòi workflow riêng.
- Kiểm fields dựa `TargetRow.fields` đã khai báo là không đủ; phải lấy **schema/runtime sink evidence trusted**.
- Dữ liệu ngoài inventory không có trong input có thể không phát hiện; cần inventory reconciliation.
- Chỉ có status parity không chứng minh business semantic của mọi dữ liệu.
- Không kiểm processor, caches, backups, access, encryption, hold trong hàm mẫu.
- Không tự chạy code trên production PII; dùng synthetic fixtures và restricted metadata-only checks.

## 42. Unit tests: đếm đủ nhưng vẫn FAIL

Tiếp tục definitions ở mục 41:

```python
def src(asset, status="PENDING", level="RESTRICTED",
        rev=1, deleted=False, tenant="T-A"):
    return SourceRow(tenant, asset, status, level, rev, True, deleted)

def dst(asset, status="PENDING", level="RESTRICTED",
        rev=1, fields=None, tenant="T-A"):
    names = fields or (
        "tenant", "asset", "status", "classification", "source_revision"
    )
    return TargetRow(tenant, asset, status, level, rev, tuple(names))

def test_parity_with_wrong_values():
    result = reconcile(
        [src("DOC-X", status="VERIFIED")],
        [dst("DOC-X", status="PENDING")]
    )
    assert result.expected_count == result.target_count == 1
    assert result.wrong_values == (("T-A", "DOC-X"),)

def test_restricted_label_must_not_drop():
    result = reconcile(
        [src("DOC-Y", level="RESTRICTED")],
        [dst("DOC-Y", level="INTERNAL")]
    )
    assert result.weakened_labels == (("T-A", "DOC-Y"),)

def test_no_forbidden_legacy_fields():
    bad = (
        "tenant", "asset", "status",
        "classification", "source_revision", "legacyIdentityImage"
    )
    result = reconcile([src("DOC-Z")], [dst("DOC-Z", fields=bad)])
    assert result.forbidden_fields == (("T-A", "DOC-Z"),)

def test_deleted_data_must_not_be_reintroduced():
    result = reconcile(
        [src("DOC-DELETED", deleted=True)],
        [dst("DOC-DELETED")]
    )
    assert result.unexpected == (("T-A", "DOC-DELETED"),)

def test_cross_tenant_key_is_not_equivalent():
    result = reconcile(
        [src("DOC-T", tenant="T-A")],
        [dst("DOC-T", tenant="T-B")]
    )
    assert result.missing == (("T-A", "DOC-T"),)
    assert result.unexpected == (("T-B", "DOC-T"),)

def test_outdated_revision_is_rejected():
    result = reconcile([src("DOC-R", rev=12)], [dst("DOC-R", rev=11)])
    assert result.stale_revisions == (("T-A", "DOC-R"),)

def test_duplicates_are_not_silent():
    result = reconcile(
        [src("DOC-D")],
        [dst("DOC-D"), dst("DOC-D")]
    )
    assert result.duplicated == (("T-A", "DOC-D"),)

for fn in (
    test_parity_with_wrong_values,
    test_restricted_label_must_not_drop,
    test_no_forbidden_legacy_fields,
    test_deleted_data_must_not_be_reintroduced,
    test_cross_tenant_key_is_not_equivalent,
    test_outdated_revision_is_rejected,
    test_duplicates_are_not_silent
):
    fn()
```

**Các tests là ví dụ tác giả mô tả, không phải một suite đã chạy trong nhiệm vụ viết bài này.** Chúng thể hiện bất biến: dù counts khớp, wrong value/label/field/tenant/revision vẫn phải FAIL; và số target tăng do duplicate không được âm thầm qua.

## 43. Java/Spring Boot: evidence intake không tự duyệt PASS

Một migration worker có thể gửi kết quả “reconciled”. Service nhận callback không cho client tự tăng trạng thái `CUTOVER_APPROVED`.

```java
package example.migration;

import java.time.OffsetDateTime;

public record MigrationEvidenceSubmission(
    String migrationRef,
    String batchRef,
    String assertionRef,
    String sourceSnapshotRef,
    String targetRevisionRef,
    String methodRef,
    String evidenceRef,
    OffsetDateTime observedAt
) {}

public record AuthenticatedCollector(
    String serviceIdentityRef,
    String environmentRef
) {}

public record EvidenceReceipt(
    String evidenceRef,
    String state
) {}
```

Service boundary minh họa:

```java
package example.migration;

public final class MigrationEvidenceIntake {
    private final MigrationRegistry registry;
    private final CollectorAuthorizer authorizer;
    private final EvidenceLedger ledger;
    private final AuditWriter audit;

    public MigrationEvidenceIntake(
        MigrationRegistry registry,
        CollectorAuthorizer authorizer,
        EvidenceLedger ledger,
        AuditWriter audit
    ) {
        this.registry = registry;
        this.authorizer = authorizer;
        this.ledger = ledger;
        this.audit = audit;
    }

    public EvidenceReceipt receive(
        AuthenticatedCollector caller,
        MigrationEvidenceSubmission submission
    ) {
        var run = registry.requireApprovedRun(
            submission.migrationRef(), submission.batchRef()
        );
        authorizer.requireAllowedAssertionAndSource(
            caller,
            run,
            submission.assertionRef(),
            submission.sourceSnapshotRef(),
            submission.targetRevisionRef(),
            submission.methodRef()
        );

        // Client supplies evidence; a separate trusted reviewer
        // determines whether the assertion passes.
        var item = ledger.recordAsPendingReview(
            run, submission, caller.serviceIdentityRef()
        );

        audit.writeMetadataOnly(
            item.evidenceRef(),
            item.assertionRef(),
            "MIGRATION_EVIDENCE_RECEIVED"
        );

        return new EvidenceReceipt(
            item.evidenceRef(), "REVIEW_REQUIRED"
        );
    }
}
```

Các interfaces bên ngoài ba records và service minh họa **chưa biên dịch độc lập**. Production cần mTLS/signed identity, idempotency, approved run version/tenant/region, trusted event source timestamps, vault reference validation, no raw PII, authorization separation, reviewer decisions, durable transaction/outbox, timeout/fail-safe rules, audit/history và anomaly alerts.

### Nếu callback báo “100% success”

Nó chỉ là **claim từ worker**, chưa thành cutover decision. Reviewer/gate service phải so target evidence, phương pháp, source/target versions, coverage, hard stops và exceptions được phê duyệt trước khi chấp nhận.

## 44. Monitoring sau cutover: nghiệm thu không kết thúc ở thời điểm đổi traffic

Một migration có thể PASS tại cutover nhưng phát sinh regression do:

- CDC lag và retries chưa dừng.
- Legacy producer gửi events vào old/new target.
- Cache/search rebuild từ stale source.
- Access grants/secret sharing đổi sau cutover.
- Retention TTL job chạy trên clock mới.
- Backup restore hoặc failover dùng old snapshots.
- Processor webhook reroute sang account cũ.
- Model/AI index còn dữ liệu source đã xóa.
- Staging bucket chưa được purge.
- Incident remediation reopen path.
- New tenant được onboard nhưng policy chưa cover.
- Schema evolution làm classification tags mất.

### Chỉ số vận hành nên theo dõi

| Metric | Câu hỏi | Bẫy |
| --- | --- | --- |
| `migrated_assets_verified` | Bao nhiêu assets đạt checks? | Không bằng total copies clean |
| `eligible_source_coverage` | Inventory/filters đủ chưa? | Missing data không auto zero |
| `keyed_reconciliation_mismatch` | Thiếu/thừa/sai khóa? | Count-only miss |
| `value_semantic_mismatch` | Business values/precision đúng? | Threshold phải có approval |
| `cross_tenant_mismatch` | Tenant mapping có sai? | Một lỗi có thể hard stop |
| `classification_downgrade_findings` | Label inheritance lỗi? | Unknown không được public |
| `forbidden_field_exposures` | Data dư trong API/log/processor? | Sink coverage hạn chế |
| `cdc_applied_lag` | Target apply tới mốc nào? | Read offset khác commit |
| `out_of_order_rejected` | Events cũ bị chặn? | Count cao có thể là attack/bug |
| `deleted_asset_reintroduction` | Tombstone bị phá? | Critical finding |
| `retention_hold_mismatches` | TTL/hold sai? | Không tự restart retention |
| `processor_copy_unknown` | Bên thứ ba còn gì? | ACK chưa đủ |
| `staging_cleanup_pending` | Temp copies có owner? | TTL configured ≠ verified |
| `source_decommission_backlog` | Old paths/grants còn? | Cutover ≠ decommission |
| `evidence_freshness_gap` | Checks còn đúng với revision hiện tại? | Pass cũ có thể stale |
| `cutover_gate_exceptions` | Hard stops/waivers tồn tại? | Exclusion làm đẹp số |
| `rollback_readiness` | Quarantine/ledger gates test? | Plan tồn tại không đủ |
| `backup_restore_regressions` | Old snapshots revive data? | DR path ít được kiểm |

**Đừng tối ưu chỉ target row count hoặc throughput.** Một đợt migration có thể rất nhanh và mất ít dữ liệu nhưng vi phạm privacy nếu mọi record mới được mở cho all authenticated users.

### Alerts

- Source/target count drift vượt **điều kiện được duyệt**.
- New restricted asset có effective target label thấp.
- Synthetic cross-tenant canary read thành công trái quyền.
- Tombstoned record được phục vụ lại.
- CDC lag vượt cutover gate hoặc DLQ tăng.
- Unknown data category/object version được chuyển mà không review.
- New processor destination không thuộc allowlist.
- Staging temp copy quá TTL hoặc public-exposure candidate.
- Source backup/restore path thiếu current deletion ledger.
- Evidence collector mất quyền khiến PASS coverage không được cập nhật.

Cảnh báo gắn **owner, severity/risk tier, evidenceRef, action và current confidence**; không đưa raw customer IDs/credentials vào alerts.

## 45. Synthetic canary cho migration evidence

Thay vì copy dữ liệu production làm test, tạo các assets giả cố ý có thuộc tính cần bảo vệ:

```json
{
  "fixtureRef": "FIX-MIGRATION-TEST-104",
  "sourceSystemRef": "SYNTHETIC-LEGACY-TEST",
  "targetSystemRef": "SYNTHETIC-NEW-TEST",
  "tenantRef": "TENANT-TEST-A",
  "assetRef": "DOC-SYNTHETIC-104",
  "sourceRevision": 12,
  "classificationRef": "RESTRICTED_TEST",
  "purposeRef": "CASE_VERIFICATION",
  "fakeEmail": "migration-canary@example.test",
  "fakeDocumentId": "SYNTHETIC_ID_6K2",
  "fakeToken": "FAKE_MIGRATION_SECRET_6K2",
  "marker": "SYNTHETIC_MIGRATION_CANARY_6K2",
  "sourceEnvironment": "ISOLATED_TEST"
}
```

### Assertions E2E

```text
GIVEN a source asset with authoritative RESTRICTED_TEST label
WHEN transform/load migrates the asset
THEN target label remains at least as restrictive
 AND source revision and policy version remain traceable

GIVEN a status-only approved target purpose
WHEN projection produces output
THEN identity image, raw fake token, and old session fields are absent
 AND permitted status/opaque refs are preserved

GIVEN an unauthorized synthetic tenant-B actor
WHEN reading migrated tenant-A asset by API/cache/search
THEN all tested read paths deny access
 AND negative-test evidence is retained with scope

GIVEN a source delete tombstone revision 13
WHEN snapshot revision 12 or CDC revision 11 is replayed
THEN data cannot be reactivated
 AND old-event rejection is recorded

GIVEN the migration worker reports success
WHEN one object version remains public in test staging
THEN security/copy-cleanup gate fails
 AND cutover decision is not auto-approved

GIVEN processor test API returns HTTP 202 accepted
WHEN no deletion or transfer-completion verification exists
THEN processor evidence remains PENDING/UNKNOWN

GIVEN rollback restores an earlier synthetic snapshot
WHEN serving gate evaluates current deletion and hold ledgers
THEN stale deleted record stays suppressed
 AND allowed held data remains restricted

GIVEN collector IAM rights disappear
WHEN audit package is generated
THEN coverage decreases and UNKNOWN is reported
 AND no global 100% migration claim is produced
```

### Giới hạn của canary

- Canary chỉ kiểm đúng **paths/methods/versions/regions/tenants** đã chạy.
- Exact marker search không phát hiện mọi encoded/hashed/derived copy.
- Test account không đồng nhất với production policy ở mọi edge.
- Không dùng live secret, customer email hay ảnh giấy tờ thật.
- Không tạo public cloud bucket chứa production assets để minh họa lỗi.
- Vendor/processor test cần account/purpose/contract được phép.
- Evidence test cũng có retention/cleanup và access policy.
- Snapshot/quarantine restore không được tự mở serving API.

## 46. Ma trận kiểm thử Migration evidence

| ID | Điều kiện | Expected assertion |
| --- | --- | --- |
| ME-001 | Manifest không có approved source scope | BLOCK/REVIEW |
| ME-002 | Data owner approval không khớp purpose | NOT_APPROVED |
| ME-003 | Source snapshot thiếu consistent watermark | Evidence insufficient |
| ME-004 | Target count bằng source nhưng wrong row keys | FAIL |
| ME-005 | Target count khớp nhưng tenant bị tráo | FAIL/HARD_STOP |
| ME-006 | Approved field projection loại field thừa | PASS nếu target parity đúng |
| ME-007 | Legacy secret được copy sang target log | FAIL |
| ME-008 | Target default label PUBLIC khi source unknown | FAIL/RESTRICT |
| ME-009 | RESTRICTED source thành INTERNAL không approval | FAIL |
| ME-010 | Hash/token của PII bị coi tự anonymous | Review linkability |
| ME-011 | Transformation version khác được duyệt | Gate FAIL |
| ME-012 | Source schema thay sau freeze | Rebaseline/review |
| ME-013 | Source revision thay nhưng target stale | FAIL |
| ME-014 | Source count 120k, approved target 111.5k | Có thể PASS theo transform |
| ME-015 | Exclusion counts overlap không báo | Reconcile FAIL |
| ME-016 | Dedup gộp sai hai tenant cùng hash | FAIL |
| ME-017 | Decimal rounding ngoài tolerance | FAIL |
| ME-018 | UTC offset/conversion làm sai deadline | FAIL |
| ME-019 | NULL và missing bị đồng nhất trái schema | FAIL |
| ME-020 | Nested JSON PII field không mapped | Review/minimization FAIL |
| ME-021 | Free text vẫn chứa restricted ID | Detection/label review |
| ME-022 | Object EXIF chứa sensitive location | Metadata review |
| ME-023 | Old noncurrent object version public | FAIL/cleanup |
| ME-024 | CDN path vẫn phục vụ old preview | FAIL current path |
| ME-025 | Source snapshots giữ hợp lệ vì hold | Restricted target, no auto purge |
| ME-026 | Retention ends reset to migration date | FAIL |
| ME-027 | HoldRef bị mất sau transfer | FAIL |
| ME-028 | Deleted record trong snapshot được load active | FAIL |
| ME-029 | Tombstone rev13 thắng stale event rev11 | PASS test scope |
| ME-030 | Source CDC offset advanced, target apply fail | NOT_CAUGHT_UP |
| ME-031 | Duplicate event không idempotent | FAIL |
| ME-032 | Kafka DLQ raw payload không retention | FAIL |
| ME-033 | Dual write chỉ commit một side | Reconcile and repair |
| ME-034 | Event ordering stale classification overrides new | FAIL |
| ME-035 | Unknown processor added without approval | Gate BLOCK |
| ME-036 | Vendor HTTP 202 nhập file | Not import verification |
| ME-037 | Processor ACK “deleted” nhưng backup unknown | Scoped only |
| ME-038 | Region mới ngoài approved data residency | FAIL/REVIEW |
| ME-039 | Target encrypted nhưng all users read | Access FAIL |
| ME-040 | Cross-tenant API read succeeds | HARD_STOP |
| ME-041 | Client header `classification=PUBLIC` trusted | FAIL |
| ME-042 | Target IAM default too broad | FAIL |
| ME-043 | Legacy service account tồn tại sau decommission | Cleanup PENDING |
| ME-044 | Source URL public old file sau cutover | FAIL |
| ME-045 | Target key rewrap pass nhưng wrong KMS grant | Security FAIL |
| ME-046 | Staging object TTL set but cleanup not verified | PENDING |
| ME-047 | Debug log writes raw customer identity | FAIL |
| ME-048 | CI sample chứa production records | No-prod-copy policy FAIL |
| ME-049 | Masked dataset vẫn stable userRef linkable | Privacy review |
| ME-050 | RAG retrieval bỏ tenant filter | FAIL |
| ME-051 | Source deleted nhưng vector chunk còn | Deletion FAIL |
| ME-052 | Model file deletion được báo model unlearning | Unsupported claim |
| ME-053 | Analytics aggregate group size 1 | Re-identification review |
| ME-054 | Expected 1:n split nhưng query 1:1 | Wrong reconciliation method |
| ME-055 | Foreign-key relation bị đứt | FAIL |
| ME-056 | Import job success nhưng target transaction rollback | FAIL |
| ME-057 | Scanner thiếu IAM permission | UNKNOWN/coverage gap |
| ME-058 | Test sample chỉ lấy successful batches | Denominator bias |
| ME-059 | Digest đúng nhưng source log thiếu events | Completeness FAIL |
| ME-060 | Evidence source version khác kỳ | Stale/invalid |
| ME-061 | Vendor attestation khác product/account | Scope mismatch |
| ME-062 | Reviewer không có cutover authority | Deny |
| ME-063 | Cutover rule có critical gate FAIL nhưng aggregate 99% | BLOCK |
| ME-064 | Cutover approved dù no rollback test | Policy exception required |
| ME-065 | Rollback phục hồi deleted record | Gate FAIL |
| ME-066 | Rollback tái mở public object version | Security FAIL |
| ME-067 | Source decommission nhưng backup vẫn giữ theo policy | Separate scoped outcome |
| ME-068 | Old transfer credentials chưa revoke | Cleanup PENDING |
| ME-069 | Hash baseline do cùng untrusted worker sửa | Integrity assurance limited |
| ME-070 | Evidence packet có raw signed URL | Reject/redact |
| ME-071 | Job completion report lacks target ledger | No all-copy claim |
| ME-072 | New copy discovered after closure | Reopen/reconcile |
| ME-073 | SLO met but processor copy unknown | Incomplete assurance |
| ME-074 | Duplicate failure notices tạo 2 incidents | Dedup by canonical incident |
| ME-075 | Synthetic canary missing only in one log | Scoped PASS, not global proof |
| ME-076 | Audit reviewer only receives green cases | Package completeness FAIL |
| ME-077 | Invalid hold used to exclude records | Authority review/FAIL |
| ME-078 | Data source missing from catalog | Discovery gap |
| ME-079 | Approved PUBLIC brochure migrated with exact scope | Allowed public |
| ME-080 | Publication version changes to include identity field | Re-review/block |
| ME-081 | Data deleted then historical snapshot restored | Current ledger guard required |
| ME-082 | Evidence timestamps out of order from clock skew | Source revision/time review |
| ME-083 | Target change after verification | Refresh/recheck evidence |
| ME-084 | Vendor deletes active but not logs/backups | Scoped disposition, pending copies |
| ME-085 | Same record has two approved destinations | Lineage both, dedup properly |
| ME-086 | One target version cannot be read due lack of permission | UNKNOWN not PASS |
| ME-087 | Reclassification policy upgraded sensitivity post-load | Reconcile labels/access |
| ME-088 | Data source expired during long migration | Re-evaluate eligibility |
| ME-089 | Source metrics dashboard says 0 errors but reports missing | Coverage invalid |
| ME-090 | Evidence readback passes but not security tests | Technical write ≠ academic QA |

### Test design

- **Positive:** đúng schema/field projection, source revision, idempotent CDC, authorized paths, current tombstones.
- **Negative:** wrong tenant, fake labels, unexpected fields, missing holds, stale payloads, public staging, unauthorized vendor.
- **Fault injection:** collector IAM revoked, queue duplicates, partial commits, retry exhaustion, KMS restrictions.
- **End-to-end:** extract→transform→load→verify→cutover→stabilize→cleanup.
- **Governance:** approved population/exception, reviewer authority, evidence method, correct limitations.

Không mặc định 90 tests là đủ hết mọi tổ hợp. Đánh giá theo **risk, data categories, population, versions, flow paths và coverage**; ghi rõ combinations chưa kiểm.

## 47. Incident response khi migration làm lộ hoặc hồi sinh dữ liệu

### Dấu hiệu

- Public bucket/CDN chứa staging extract.
- Raw restricted field bị gửi sang processor ngoài approved purpose.
- Cross-tenant access sau schema migration.
- Deleted subject được CDC replay sau cutover.
- Target logs ghi secret từ legacy payload.
- Wrong classification downgrade trên derived OCR/RAG.
- Backup restore phục vụ snapshot cũ không qua ledger gate.
- Retention reset làm dữ liệu tồn tại quá hạn.
- Audit evidence bị giả, mất hoặc bất nhất.
- Processor/subprocessor chuyển dữ liệu sang region không được duyệt.

### Runbook

1. **Contain** unsafe serving/egress/copy propagation bằng quyền được duyệt.
2. Preserve minimal forensic evidence có integrity/access controls.
3. Gắn incidentRef với migrationRun, source/target versions và timeline.
4. Xác định classification, categories, subject/tenant scope và purpose.
5. Tìm data-copy graph: staging, backup, CDC, logs, CI, AI, vendors.
6. Đánh giá actual access/transfer vs potential config exposure, không suy khi thiếu logs.
7. Review retention/legal hold và các nghĩa vụ theo luật/hợp đồng với privacy/legal.
8. Fix transform/IAM/mapping/CDC event gating.
9. Reprocess idempotently và kiểm không hồi sinh/hạ nhãn.
10. Verify target-specific negative tests, old versions, vendor ACK/attestation.
11. Decide cutover pause/rollback/forward fix theo approved gates.
12. Lưu PENDING/UNKNOWN owners, không gọi mọi copy đã xóa.
13. Cập nhật metrics/incident snapshot với correction provenance.
14. Thêm synthetic regression tests, review root-cause và policy design.
15. Handoff audit package gồm supported claims và limitations.

**Không tạo bản copy production rộng hơn chỉ để điều tra**, đặc biệt khi việc đó có thể nhân thêm tài sản nhạy cảm.

## 48. Case study: migration data minimization và deletion safety

### Kiến trúc giả lập

Một nền tảng xác minh hồ sơ chuyển từ legacy monolith sang dịch vụ quản lý case, object storage, search/RAG và notification.

- **A — Source legacy DB:** hồ sơ, profile, notes, raw documents.
- **B — Source object storage:** identity images, old versions.
- **C — Approved extract/staging:** read-only snapshot, restricted TTL.
- **D — Transformation worker:** schema mapping, purpose projection, masking.
- **E — Target PostgreSQL:** tenant-isolated case data.
- **F — Target object store:** versioned approved files.
- **G — Kafka/CDC/DLQ:** delta updates/tombstones.
- **H — Search/analytics/RAG:** derived data.
- **I — Notification processor:** status-only outbound events.
- **J — OCR processor/subprocessor:** approved identity processing.
- **K — Logs/APM/CI:** restricted metadata only.
- **L — Backup/DR:** snapshots và restore gate.
- **M — Evidence/control registry:** manifest, validation, audit.
- **N — Privacy/security/data owners:** cutover, exceptions, incident.

Mọi mã/khối dữ liệu trong ví dụ **đều là dữ liệu tổng hợp giả lập**.

### 48.1. Policy và expected population

Nguồn A có **120.000 records** tại consistent snapshot. Các tập:

- **5.000** records expired/no longer needed → excluded.
- **2.000** records deleted bằng authoritative tombstone → excluded.
- **3.000** duplicate records của cùng entities sau kiểm tenant/purpose, được gộp thành **1.500** target entities.
- Ba tập không giao nhau.
- Các records còn lại phải chuyển theo approved field projection.

Expected:

\[
120000 - 5000 - 2000 - (3000 - 1500) = 111500.
\]

### 48.2. Observed load

Worker trả:

```text
source_rows_seen:               120000
expired_excluded:                 5000
tombstone_excluded:               2000
duplicate_rows_collapsed_from:    3000
duplicate_entities_after_merge:   1500
expected_target_entities:      111500
target_entities_loaded:        111500
job_status:                   SUCCESS
```

**Count parity = PASS**, nhưng chưa cho phép cutover.

### 48.3. Negative reconciliation findings

Đợt kiểm trong phạm vi đã duyệt phát hiện:

- 4 records sai tenantRef (cross-tenant mapping bug).
- 2 records target có classification `INTERNAL` trong khi source `RESTRICTED`.
- 3 old CDC revisions sau tombstone không được guard, một synthetic test record tái xuất.
- 1 legacy identity field không thuộc purpose được giữ lại trong target exporter.
- 1 APM error path lưu raw synthetic token.
- 1 public staging object version đang anonymous readable.
- 1 processor subscription cũ vẫn nhận full payload.
- Immutable backup source còn theo retention hợp lệ, nhưng restore gate chưa verified.
- 2 missing subprocessor copy attestations.
- Negative tests của phần còn lại chỉ trong selected tenants/path/version.

### 48.4. Assertion-level report

| Gate | Result | Điều kiện còn thiếu |
| --- | --- | --- |
| Approved source snapshot | PASS | Correct consistent snapshot and cutoff |
| Expected count | PASS | 111.500 expected/observed |
| Keyed/tenant reconciliation | FAIL | 4 wrong tenant mappings |
| Classification inheritance | FAIL | 2 unauthorized downgrades |
| Deletion/replay safety | FAIL | Stale CDC resurrects synthetic data |
| Field-to-purpose minimization | FAIL | Legacy identity field in exporter |
| Log minimization | FAIL | Raw synthetic marker in APM |
| Staging public exposure | FAIL | One publicly readable version |
| Processor egress | FAIL | Legacy subscription full payload |
| Backup restore gate | PENDING | Isolated test not completed |
| Vendor/subprocessor copies | UNKNOWN | Two attestations missing |
| Evidence retention/access | PENDING | Need review of staging/vault expiry |
| Cutover sign-off | NOT_APPROVED | Hard stops unresolved |

### 48.5. Remediation plan

1. Fix tenant mapping và kiểm **all affected keyed population**, không chỉ 4 findings.
2. Reconcile authoritative label/current policy, enforce no client downgrade.
3. Implement tombstone/source revision guard trước consumer/restore serving.
4. Remove unapproved identity field from exporter và verify at sink.
5. Turn off raw APM capture, inspect relevant log copies, retest.
6. Block public staging path + old version/CDN checks.
7. Remove legacy processor subscription, verify routing/purpose/recipient.
8. Test isolated backup restore gate, current hold/deletion/reclassification.
9. Request scoped subprocessor evidence, report UNKNOWN until resolved.
10. Update manifests, rerun full impacted suite, obtain owner approvals.
11. Verify temporary data cleanup and post-cutover monitoring.
12. Only then consider cutover decision; report residual risk objectively.

### 48.6. Correct conclusion

> **Migration data count meets approved cardinality, but cutover acceptance fails security/privacy and deletion/lineage gates.** Các findings về cross-tenant, classification, tombstone, minimization và public staging phải được xử lý, kiểm lại với evidence trước khi chuyển traffic. Backup/processor gaps vẫn PENDING/UNKNOWN. Không có cơ sở công bố “migration complete and all old copies erased”.

### 48.7. Thực hành cho người học

1. Tính expected target count, giải thích giả định không giao nhau.
2. Viết field-to-purpose mapping cho notification projection.
3. Xác định **critical hard stops** bất kể row parity.
4. Viết SQL tìm missing/unexpected/cross-tenant target keys.
5. Thiết kế synthetic fake identity fixtures (không production dump).
6. Viết Python tests for label weakening và stale source revision.
7. Định nghĩa allowed exclusions và chứng cứ của 5.000 expired records.
8. Chứng minh 2.000 deleted records không được migrate/restore.
9. Vẽ CDC watermarks và event ordering for tombstones.
10. Lập object version/backup/CDN evidence target manifest.
11. Ghi sai lệch về retention/classification không bị che bởi count parity.
12. Thiết kế log-no-raw test từ source đến APM/processor sink.
13. Thiết kế vendor account/region/subprocessor verification.
14. Viết gate report PASS/FAIL/PENDING/UNKNOWN.
15. Đề xuất risk owner và remediation expiry for each finding.
16. Xác định cách rollback mà không revive deleted records.
17. Chuẩn bị audit package với privacy-safe evidence refs.
18. Thiết kế post-cutover drift/reopen monitoring.
19. Chọn kiểm lại full affected population vs sampling khi có sai tenant.
20. Trình bày conclusion không gọi technical write/readback là academic QA.

## 49. Checklist triển khai và nghiệm thu

### Trước migration

- [ ] Có business purpose/data owner và signed migration scope.
- [ ] Source inventory/processing activity/tenant boundaries đầy đủ trong phạm vi.
- [ ] Source snapshot/CDC cutoff chính xác, source revision/version rõ.
- [ ] Source-to-target schema/field mapping và exclusion reason approved.
- [ ] Classification/taxonomy compatibility và downgrade review.
- [ ] Retention/hold/deletion ledger, tombstone protocol defined.
- [ ] Secure transfer, staging, region, KMS, processor allowlist.
- [ ] Synthetic fixture catalogs, negative tests, QA permission controls.
- [ ] Cutover/rollback gates, owners, hard stops and communication plan.
- [ ] Evidence registry/vault access/retention được duyệt.

### Trong migration

- [ ] Extract read scopes chỉ approved fields/assets.
- [ ] Record events, source revisions, watermarks, transform and target commit.
- [ ] Keyed/semantic/tenant reconciliation, not only counts.
- [ ] No-raw logs/error handling and temp copy controls.
- [ ] Dedup/idempotency, out-of-order/late event handling.
- [ ] Classification/purpose/deletion and hold invariants.
- [ ] Processor/region/tenant access and negative tests.
- [ ] Fail/unknown data không tự được phục vụ.
- [ ] Exceptions có owner/evidence, không bị bỏ khỏi denominator.

### Sau migration

- [ ] Current/source deletion/retention/hold ledger applied at serving.
- [ ] Cutover sign-off gắn exact test/baseline/target versions.
- [ ] Post-cutover CDC/dual-write/backfill reconciliation.
- [ ] Read access/tenant/caches/search/AI/processor correctness.
- [ ] Staging/DLQ/CI/temp exports purge target verification.
- [ ] Old source access/credential/decommission decisions.
- [ ] Backups/restore gate/immutable expiry/holds recorded.
- [ ] Processor and subprocessor evidence scope reconciled.
- [ ] Evidence artifact retention/copy access restricted.
- [ ] Findings and residual PENDING/UNKNOWN tracked to closure.

## 50. Những sai lầm migration evidence phổ biến

1. **100% rows loaded = migration complete**, bỏ semantic/security.
2. **Không có snapshot/LSN cutoff**, so dữ liệu hai thời điểm.
3. **Nguồn chưa inventory đủ**, missing assets bị gọi nonexistent.
4. **Chỉ dùng COUNT(*)**, bỏ wrong keys.
5. **Same row count nên business data chính xác**, có thể bù thiếu/thừa.
6. **Quên tenantRef trong join/dedup**, cross-tenant collisions.
7. **Dùng checksum raw trên transformed target**, so sai mục tiêu.
8. **Hash match = compliance**, thiếu scope/permission.
9. **Không kiểm Decimal/Unicode/timezone/NULL**, semantic drift.
10. **Không lập relation checks**, foreign keys hỏng.
11. **Migrate full entity rồi minimize sau**, tạo bản sao thừa.
12. **Coi masked field là anonymous**, còn stable linkability.
13. **Không test nested/metadata/free text**, PII lọt qua.
14. **Coi target supports field là được phép chuyển**, thiếu purpose.
15. **Không gắn classification với source revision**, stale labels.
16. **Default PUBLIC khi unknown**, unauthorized disclosure.
17. **Coi transform hạ nhãn tự động hợp lệ**, thiếu authority.
18. **Chỉ kiểm source permissions**, bỏ target IAM.
19. **Có TLS là đủ bảo mật**, bỏ identity/region/recipient.
20. **Target encrypted nên all users read không sao**, nhầm.
21. **Không tách processor/vendor copies**, mù scope.
22. **Vendor ACK là target verified**, overclaim.
23. **Không xét subprocessor logs/backups**, shadow copies.
24. **Không xét public CDN/object versions**, old paths.
25. **Staging TTL configured = files purged**, thiếu verification.
26. **Logs giữ raw request/error trong migration**, secondary leak.
27. **Dùng production docs làm fixtures**, vi phạm test minimization.
28. **Không kiểm CI artifacts/DLQ**, copies tồn tại lâu.
29. **Chỉ đọc CDC offset, không applied watermark**, catch-up giả.
30. **Out-of-order event override tombstone**, dữ liệu sống lại.
31. **Không dedup retries**, duplicate target writes.
32. **Dual-write assumed atomic**, sai khi partial failure.
33. **Source delete marker = mọi versions xóa**, sai.
34. **Reset retention dựa loadAt**, kéo dài thời gian lưu.
35. **Giữ hold bằng boolean không authority**, governance thiếu.
36. **Xóa held records để đạt 0 copies**, sai preservation.
37. **Không test restore gate**, snapshot cũ phục vụ lại.
38. **AI/RAG chunk không xem là copy có lineage**, deletion leak.
39. **Xóa vector index = model unlearned**, unsupported.
40. **Không review provider training/config/region**, risk.
41. **Báo cutover PASS khi hard stop fail**, aggregate score che nguy hiểm.
42. **Rollback chỉ chú trọng availability**, tái mở rights cũ.
43. **Không pin source/target/policy versions tại sign-off**, khó audit.
44. **Không có correction history**, evidence stale/overwritten.
45. **Không kiểm reviewer authorization**, forged PASS.
46. **Dùng raw URLs/tokens trong evidence registry**, lộ data.
47. **Không phân biệt execution vs target verification**, receipt giả hoàn tất.
48. **Không report UNKNOWN**, dashboard green giả.
49. **Chỉ sample successful batches**, selection bias.
50. **Scan mất quyền nhưng count 0**, false assurance.
51. **Old source credentials còn active sau cutover**, mở attack path.
52. **Old source backup còn nhưng claim all erased**, sai scope.
53. **Một synthetic canary pass ⇒ all production paths safe**, overclaim.
54. **No test of reclassification after migration**, labels stale.
55. **Dùng một rate cho requests/assets/copies/jobs**, unit mismatch.
56. **Không có owner cho remediation/decommission**, backlog treo.
57. **Coi cutover complete là decommission complete**, nhầm scope.
58. **Không có post-cutover monitoring**, regression bị bỏ qua.
59. **Sửa metric bằng cách loại records sai**, che findings.
60. **Nói readback Markdown là QA/hệ đã deploy**, nhầm quy trình.

## 51. Câu hỏi tự kiểm tra

1. Migration evidence có cần chứng minh đúng dữ liệu và quyền, không chỉ job status?
2. `COUNT(source)=COUNT(target)` có tự bảo đảm đúng keys và tenants không?
3. Một migration minimization hợp lệ có thể giảm số fields/rows không?
4. Cần cùng snapshot/cutoff khi so source và target không?
5. Hash match có tự chứng minh business semantics và privacy không?
6. Nhãn nguồn RESTRICTED có được mặc định đổi INTERNAL nếu detector không thấy PII không?
7. Chuyển data vào staging có tự được phép giữ lâu hơn retention không?
8. Source-to-target lineage cần version/transform/sourceRef không?
9. CDC read offset có đủ chứng minh events đã apply thành công không?
10. Event duplicate có nên được xử lý idempotently không?
11. Source tombstone mới có nên thắng stale event không?
12. Legal hold hợp lệ có nên được xử lý theo restricted scope không?
13. LoadAt có nên mặc định restart retention clock không?
14. Row-level security/tenant authz ở target có cần negative tests không?
15. TLS transport có tự thay access policy/purpose không?
16. Object current delete marker có tự purge all versions không?
17. Vendor `202 Accepted` có tự chứng minh migration/data deletion complete không?
18. Processor attestation cần product/account/region/scope limitations không?
19. RAG index có thể giữ derived copies và source classification không?
20. AI model file deletion có tự chứng minh model unlearning không?
21. Một source deleted trong snapshot được phục vụ ở target có thể là FAIL không?
22. Backup restore có cần kiểm current deletion/hold/classification ledger không?
23. Public staging bucket chứa raw data có thể hard stop cutover không?
24. Raw production data có nên copy vào QA chỉ để dry-run không?
25. Evidence registry nên dùng opaque refs, không raw signed URLs không?
26. Một audit evidence PASS trong test scope có chứng minh mọi historical prod copies safe không?
27. Cutover gate cần gắn approval/evidence/source-target revision không?
28. Rollback có thể làm hồi sinh data hoặc mở quyền cũ không?
29. Decommission source và hoàn tất cutover có nhất thiết cùng thời điểm không?
30. Missing processor/subprocessor evidence có nên tự trở thành PASS không?
31. Một target value mismatch có thể xảy ra khi counts bằng nhau không?
32. Chỉ báo một tỷ lệ overall 99% có thể che critical tenant failure không?
33. Sampling population và source coverage có cần minh bạch không?
34. CI synthetic canary có thể thay dữ liệu người thật trong nhiều negative tests không?
35. Markdown readback kỹ thuật có tự là Content QA chuyên môn không?

**Đáp án:** Câu **1, 3, 4, 8, 10–12, 14, 18, 19, 21–23, 25, 27, 28, 31–34** là **có**. Các câu **2, 5–7, 9, 13, 15–17, 20, 24, 26, 29, 30, 35** là **không**.

Ở câu 29, cutover có thể xong trong khi decommission nguồn/backup vẫn PENDING có kiểm soát. Ở câu 23, public staging chứa restricted data là critical risk cần contain; mức gate cụ thể do chính sách được duyệt quy định. Ở câu 33, transparency không chỉ là lấy mẫu bao nhiêu mà còn là **đã bao phủ hệ thống nào và bỏ sót gì**.

## 52. Thuật ngữ và ghi nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Migration evidence** | Bằng chứng kiểm các quyết định, xử lý và outcome của chuyển dữ liệu |
| **Migration manifest** | Phạm vi/versions/targets/permissions được phê duyệt |
| **Source baseline** | Snapshot/watermark nhất quán tại mốc nguồn |
| **Source revision** | Version có thẩm quyền của asset |
| **Lineage** | Quan hệ source→transform→target→derived copies |
| **Projection** | Chỉ chọn approved fields cần cho mục đích |
| **Reconciliation** | Đối soát expected vs observed keys/values/semantics |
| **Cardinality** | Số đơn vị expected, thay đổi hợp lệ sau split/merge |
| **CDC** | Change Data Capture cho updates phát sinh trong migration |
| **Applied watermark** | Vị trí event đã thật sự apply/commit và xác minh |
| **Dual-write** | Ghi đồng thời source/target, cần kiểm partial failure |
| **Idempotency** | Retry không tạo thêm tác động không mong muốn |
| **Tombstone** | Quyết định/marker xóa có revision chống resurrection |
| **Legal hold** | Nghĩa vụ giữ có thẩm quyền/phạm vi, access bị giới hạn |
| **Cutover gate** | Bộ điều kiện trước chuyển traffic |
| **Rollback gate** | Điều kiện an toàn khi trở lại target trước |
| **Decommission evidence** | Bằng chứng khóa/thu hồi/dọn nguồn và copies cũ |
| **Target verification** | Kiểm chính xác trạng thái một target/path |
| **Synthetic canary** | Dữ liệu giả để kiểm transformation và security |
| **Evidence vault** | Nơi lưu artifacts theo phân quyền và retention |
| **Evidence package** | Bộ assertions, refs, methods, findings và limitations |
| **UNKNOWN/PENDING** | Thiếu kiểm chứng/đang xử lý; không là PASS |

### Checklist cuối

- [ ] Chọn đúng migration unit, purpose, scope và approved target fields.
- [ ] Source snapshot/cutoff, CDC positions và source revisions rõ.
- [ ] Có transforms/lineage và expected cardinality có giải thích.
- [ ] So sánh keyed values, semantics, classifications, tenant identities.
- [ ] Negative tests cho forbidden fields, access, external processor và logs.
- [ ] Retention, deletion, hold và replay/restore gates được áp.
- [ ] Không copy production data vào QA ngoài thẩm quyền.
- [ ] Staging/CI/DLQ/CDN/old versions có inventory và cleanup evidence.
- [ ] Provider/subprocessor/region/backup assumptions đúng scope.
- [ ] Cutover/rollback có hard stops, reviewer và evidence bundle.
- [ ] Source decommission tách với target cutover và có owner.
- [ ] Audit evidence chỉ giữ metadata cần thiết và unknown coverage minh bạch.

### Ghi nhớ

**Migration evidence không chỉ trả lời “đã copy được bao nhiêu?” mà trả lời “đã chuyển đúng những gì được phép, theo phiên bản và mục đích nào, có đối soát đầy đủ và có kiểm soát mọi bản sao/phơi lộ hay chưa?”.** Bắt đầu từ **approved source/target population, classification, field-to-purpose mapping, retention/hold/deletion ledger**, lấy consistent snapshot/watermark và ghi **sourceRevision → transform → targetRevision → derived copies**. Kiểm **counts đúng theo expected transformations**, đồng thời đối soát **keys, tenant, values, schema, classification, forbidden fields, access và business meaning**. Với migration online, kiểm **CDC applied watermark, dual-write drift, retries, DLQ, idempotency và tombstone anti-resurrection**. Bảo vệ transfer/staging/log/CI/vendors/AI/backups bằng minimization, access, encryption, no-raw telemetry, expiry và copy inventory; không dùng production PII làm test fixture. **Cutover chỉ PASS khi hard gates đạt với evidence và owner**, rollback phải qua current deletion/hold/access policy, còn decommission nguồn là một nghĩa vụ riêng. Mọi bằng chứng cần provenance, method, period/version, confidence, reviewer, integrity khi phù hợp và **PENDING/UNKNOWN** cho những paths chưa kiểm. Một báo cáo có count parity đẹp nhưng sai tenant, hạ nhãn hoặc hồi sinh dữ liệu đã xóa **không phải một migration thành công về an toàn dữ liệu**.
