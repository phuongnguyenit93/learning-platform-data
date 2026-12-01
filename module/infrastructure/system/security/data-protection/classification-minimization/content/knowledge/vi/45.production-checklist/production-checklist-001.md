# Đã lập data inventory

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích tiêu chí **“Đã lập data inventory”** trong **checklist production**: không chỉ có một danh sách bảng, mà có **tập tài sản dữ liệu được kiểm kê trong phạm vi công bố, đủ thuộc tính quản trị, có owner, evidence, kiểm tra độ phủ và quy trình cập nhật**.
- Phân biệt **data inventory**, **data catalog**, **data map**, **record of processing activities**, **data lineage**, **copy manifest**, **classification register** và **access register**; sử dụng các khái niệm cùng nhau nhưng không xem chúng là một.
- Chọn **đơn vị inventory** phù hợp (system, dataset, table, field, object group, stream, processor copy, derived artifact), dùng canonical asset ID và stable references để tránh đếm trùng.
- Thiết lập bộ metadata tối thiểu cho **system/tenant/environment/region, owner, business purpose, processing activity, data category, classification, field-level sensitivity, retention, deletion/hold, downstream recipients, access và evidence**.
- Tổ chức discovery và reconciliation cho **database, object storage, file shares, APIs, brokers/CDC/DLQ, caches, search, analytics, logs/traces, backups/DR, CI/dev/test, SaaS/third-party, AI/RAG** và những bản sao tạm.
- Phân biệt **observed, attested, inferred, stale, unknown, unregistered, exempt-with-basis**, tránh xem “không được scanner nhìn thấy” thành “không tồn tại dữ liệu”.
- Tính **coverage** theo population có nguồn, freshness, completeness, ownership, classification và lineage; báo numerator, denominator, excluded/unknown kèm hạn chế thay vì “inventory 100%”.
- Chứng minh inventory có liên hệ với **purpose limitation, collection/storage/access/sharing minimization, masking, retention, deletion, backups và dữ liệu kiểm thử** ở runtime, không chỉ là nhãn trong file.
- Xây **production readiness gates**, checklist evidence và workflow owner review; không cho qua các thiếu hụt nghiêm trọng như unowned restricted data, public export không rõ purpose, thiếu retention/deletion owner hoặc luồng processor chưa được duyệt.
- Thiết kế mô hình YAML, JSON Schema, SQL/PostgreSQL và Python audit/diff/test cùng ví dụ boundary Java/Spring Boot, sử dụng **opaque refs, synthetic fixtures** thay vì nhân bản dữ liệu cá nhân thật.
- Lập kế hoạch giám sát sau launch: phát hiện **schema/asset drift, shadow data, new processors, sensitive field changes, missing scanner permissions, expired approvals và copy reintroduction**.
- Phân biệt việc viết tài liệu/đọc lại file thành công với **đã có bằng chứng vận hành production** và việc hoàn tất QA chuyên môn.

Bài học thuộc chương **Checklist production**, trong phạm vi mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích xử lý/phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa và bảo vệ logs, bản sao, dữ liệu thử nghiệm trên toàn bộ vòng đời.

> **Nguyên tắc trọng tâm:** Có một bảng `assets.csv` không đồng nghĩa **đã lập data inventory**. Điều kiện production là có **phạm vi và population rõ, asset identities ổn định, metadata quản trị cần thiết, liên kết luồng/bản sao, phát hiện sai lệch, owner, evidence và cơ chế duy trì tính đúng**.

## 1. “Đã lập data inventory” có nghĩa gì trong checklist production?

Data inventory là tập thông tin có cấu trúc về những tài sản dữ liệu mà hệ thống/tổ chức **lưu, nhận, xử lý, truyền, chia sẻ, sao lưu hoặc tạo dẫn xuất**, gắn với **ngữ cảnh và trách nhiệm quản trị**.

Một inventory dùng được ở production phải trả lời:

1. **What?** Có tài sản/danh mục/field nào và dữ liệu có tính nhạy cảm ra sao?
2. **Where?** Nằm ở account, môi trường, service, store, region, vendor nào?
3. **Why?** Dùng cho purpose/processing activity nào, có còn cần thiết không?
4. **Who?** Ai là owner, steward, processor/recipient, ai có quyền đọc/sửa/xuất?
5. **How?** Đi vào từ source nào, biến đổi thế nào, đến các sink và copies nào?
6. **How long?** Quy tắc retention/expiry/hold, xóa và restore ra sao?
7. **Under which controls?** Classification, access, masking, DLP, egress, audit và backup controls nào áp dụng?
8. **What is unknown?** Những hệ chưa scan, source identity chưa rõ, các bản sao vendor chưa được xác minh?
9. **How do we know?** Observation, inventory connector, schema discovery, audit event, attestation hay owner review nào hỗ trợ?
10. **What changes?** Ai cập nhật khi deploy schema mới, onboard SaaS, tạo export, chuyển region hoặc đổi purpose?

**Inventory là nền để áp control.** Không biết data nằm ở đâu thì khó chứng minh dữ liệu được masking, không bị chia sẻ thừa, đến hạn xóa ở mọi target hoặc không bị hồi sinh sau restore.

## 2. Mục tiêu production: trạng thái inventory không phải boolean đơn giản

Một checklist có thể có ô “Data inventory complete: Yes/No”, nhưng hệ thống cần giữ trạng thái chi tiết:

| Trạng thái | Diễn giải | Có được tính đã xác minh? |
| --- | --- | --- |
| `DISCOVERED` | Scanner/API nhìn thấy asset | Chưa đủ |
| `REGISTERED` | Có canonical assetRef và vị trí | Chưa đủ |
| `OWNED` | Owner được xác định và nhận trách nhiệm | Chưa đủ nếu thiếu nhãn/purpose |
| `CLASSIFIED` | Có category/label theo policy version | Chỉ một thuộc tính |
| `MAPPED` | Source, recipients và copies chính được gắn | Chưa tự bảo đảm đầy đủ |
| `VALIDATED` | Metadata và controls được đối chiếu | Theo exact scope/method/time |
| `ATTESTED_WITH_SCOPE` | Owner/vendor xác nhận phạm vi | Cần xem method/giới hạn |
| `PRODUCTION_READY` | All required gates đạt, exception hợp lệ | Có trong scope được duyệt |
| `STALE` | Evidence hoặc inventory quá cũ | Không tự PASS |
| `UNKNOWN` | Không có đủ thông tin để kết luận | Không tự PASS |
| `UNREGISTERED` | Discovery thấy asset chưa có entry | Finding cần xử lý |
| `EXEMPT_WITH_BASIS` | Ngoại lệ hợp lệ có authority/time | Không phải “data đã biến mất” |

**Một asset có metadata đầy đủ nhưng public read trái phép vẫn không được đánh giá production-safe.** Ngược lại, asset không chứa PII vẫn cần owner/purpose khi nó có thể chứa logs, secrets hoặc mission-critical data.

## 3. Phân biệt inventory, catalog, map và lineage

| Khái niệm | Trả lời | Không thay thế được |
| --- | --- | --- |
| **Data inventory** | Tài sản nào tồn tại, ở đâu, ai sở hữu và được quản lý thế nào? | Kiểm runtime mọi data flows |
| **Data catalog** | Dataset/schema/field và mô tả để tìm kiếm, sử dụng | Evidence về backups/shadow exports |
| **Data map** | Dữ liệu đi qua systems/regions/actors nào? | Kiểm chi tiết field value |
| **Lineage** | Source→transform→target/derived versions liên quan thế nào? | Quyết định purpose/retention |
| **Processing activity registry** | Vì sao xử lý, vai trò, nghĩa vụ/basis nào? | Phát hiện resource ở cloud |
| **Classification register** | Category/level/policy và quyết định nhãn | Mọi copy giữ nhãn đúng |
| **Access register** | Identities/roles/permissions và reviews | Mọi use đúng purpose |
| **Copy manifest** | Replicas, exports, caches, backups, processor copies | Data source owner registry |
| **Deletion ledger** | Quyết định xóa, tombstone, targets, verification | Discovery toàn bộ tài sản |
| **Audit evidence registry** | Refs chứng minh controls theo scope | Thay thế chính controls |

Một giải pháp thực tế liên kết các registry qua **opaque/stable IDs** và quyền truy cập, tránh sao chép full raw data sang một “central inventory” nhạy cảm.

## 4. Định nghĩa asset và mức hạt phù hợp

Một hệ thống có thể chứa:

- PostgreSQL cluster → database → schema → table → column.
- Object bucket → prefix/group → logical object → object versions.
- Kafka cluster → topic → partition → message schema.
- API/webhook → route/event type → request/response field.
- Redis cache → key namespace, value schema và TTL.
- Search/RAG → index → document/chunk/embedding group.
- Warehouse → dataset/table/view/materialized view/export.
- Log/APM → signal category/attributes/traces/sink.
- Backup → job/repository/snapshot/version/region.
- SaaS → workspace/product/account → document/share/export.
- CI/dev/test → fixture/artifact/snapshot, source provenance.
- Model/AI → prompt/eval dataset/output, provider/subprocessor.

### Chọn granularity để không mù rủi ro

**Table-only inventory** có thể không phát hiện cột `identityNumber`. **Row-by-row inventory** thường gây chi phí lớn, lưu thêm personal identifiers và không cần thiết cho governance level. Thực tế có thể dùng **dataset/table + field classification + logical document group + version/copy lineage**; kiểm record-level khi có subject/target obligations theo purpose, bằng cách tham chiếu an toàn.

### Không nhầm số tài sản

Một logical document có 3 object versions, một thumbnail, hai cache paths và một processor copy. Có thể báo **1 logical asset** và **7 observed physical/derived instances** theo định nghĩa; không cộng hai metric như cùng một đơn vị.

## 5. Canonical asset identity và chống đếm trùng

Một `assetRef` tốt cần:

- Ổn định qua nhiều discovery runs.
- Không dựa vào raw subject email/phone/document number.
- Có namespace/system/account/tenant phù hợp.
- Không vô tình trùng khi nhiều providers dùng cùng resource name.
- Có `sourceAssetRef`, `copyRef`, `versionRef` khi sinh alias/derived copies.
- Cho phép asset rename/move mà vẫn bảo toàn history.
- Có trạng thái merge/split/deprecated/tombstoned.
- Có source-of-truth và method đối chiếu identity.
- Không tự dedup các tenants khác nhau bằng content hash.
- Không dùng bucket/list index thay durable identifier.

### Ví dụ

```text
canonical_asset_ref: ASSET-CASE-DOCUMENTS
physical_instances:
  - STORE-PRIMARY-OBJECT-V3
  - STORE-REPLICA-REGION-B
  - CACHE-DOC-THUMBNAILS
  - PROCESSOR-OCR-TEMP
  - BACKUP-SNAPSHOT-2026-11
derived_assets:
  - ASSET-OCR-TEXT
  - ASSET-RAG-CHUNKS
```

**Content hash có thể giúp kiểm integrity**, không đủ làm business identity; hai tenants có file giống nhau vẫn phải có quyền/retention/subject scope khác.

## 6. Bộ metadata tối thiểu cho một production inventory record

| Nhóm | Trường ví dụ | Lý do |
| --- | --- | --- |
| Identity | `assetRef`, `assetType`, `version` | Stable identity |
| Source | `sourceSystemRef`, `authoritativeSource` | Không suy từ bản sao |
| Location | `accountRef`, `environment`, `regionRef` | Phạm vi vận hành |
| Ownership | `dataOwnerRef`, `technicalOwnerRef` | Có người chịu trách nhiệm |
| Classification | `dataCategoryRefs`, `classificationRef` | Chọn controls |
| Field/schema | `schemaRef`, `sensitiveFieldRefs` | Phát hiện PII/secret |
| Purpose | `processingActivityRef`, `purposeRef` | Không xử lý tùy tiện |
| Legal/contract | `basisDecisionRef`/`processorContractRef` khi áp | Governance |
| Retention | `retentionPolicyRef`, `expiryRuleRef` | Không giữ vô hạn |
| Hold | `holdScopeRef`, `reviewAt` khi có | Không xóa trái nghĩa vụ |
| Deletion | `deletionPolicyRef`, `tombstoneLedgerRef` | Xóa/không hồi sinh |
| Access | `accessPolicyRef`, `reviewRef` | Need-to-know |
| Sharing | `recipientRefs`, `egressPolicyRef` | Kiểm bên nhận |
| Lineage | `upstreamRefs`, `downstreamRefs`, `copyRefs` | Truy dấu flows |
| Backup | `backupPolicyRef`, `restoreGateRef` | Historical copies |
| QA | `testDataProvenanceRef` nếu applicable | Không leak production |
| Discovery | `collectorRef`, `lastObservedAt` | Tính độ mới |
| Evidence | `evidenceRefs`, `verificationMethodRef` | Có thể kiểm toán |
| Status | `inventoryState`, `gapRefs`, `ownerReviewAt` | Follow-up |
| Protection | `inventoryClassificationRef`, `retentionForMetadata` | Bảo vệ chính registry |

Không phải mỗi loại asset đều cần tất cả fields theo cùng cách. Một synthetic test fixture có thể không có personal-data legal basis; một processor-held export cần contract/account/region cụ thể. **“N/A” phải có căn cứ**, không tự đặt để qua gate.

## 7. Một inventory record minh họa

Mẫu chỉ chứa refs giả và aggregate metadata:

```yaml
data_asset:
  asset_ref: ASSET-TEST-CASE-DOCS
  asset_type: OBJECT_GROUP
  lifecycle_state: ACTIVE
  source_system_ref: CASE-API-TEST
  physical_location_ref: OBJECT-STORE-ACCOUNT-TEST
  environment: PRODUCTION_SCOPE_EXAMPLE
  tenant_scope_ref: TENANT-TEST-A
  region_ref: REGION-TEST-A
  authoritative_source_ref: CASE-SOURCE-TEST
  data_owner_ref: OWNER-CASE-TEAM
  technical_owner_ref: OWNER-PLATFORM-TEAM
  schema_ref: CASE-DOCUMENT-SCHEMA-V4
  category_refs:
    - IDENTITY_DOCUMENT
  classification_ref: RESTRICTED
  classification_policy_ref: CLASSIFICATION-POLICY-V3
  purpose_ref: CASE_VERIFICATION
  processing_activity_ref: PROC-ACT-CASE-VERIFY
  retention_policy_ref: RETAIN-CASE-DOCUMENT-V3
  deletion_policy_ref: DELETE-CASE-DOCUMENT-V2
  hold_scope_ref: null
  access_policy_ref: ABAC-CASE-DOC-V4
  upstream_asset_refs:
    - ASSET-TEST-CASE-REQUEST
  downstream_asset_refs:
    - ASSET-TEST-OCR-TEXT
    - ASSET-TEST-SEARCH-INDEX
  processor_relationship_refs:
    - PROCESSOR-OCR-CONTRACT-TEST
  copy_manifest_ref: COPIES-CASE-TEST-104
  backup_policy_ref: BACKUP-CASE-TEST-V2
  restore_gate_ref: RESTORE-CURRENT-LEDGER-V2
  discovery:
    method: CLOUD_RESOURCE_AND_SCHEMA_RECONCILIATION
    collector_ref: COLLECTOR-TEST-104
    last_observed_at: "2026-11-30T08:00:00Z"
  verification:
    state: PENDING_OWNER_REVIEW
    method_ref: INVENTORY-VALIDATION-V2
    evidence_ref: EVID-INVENTORY-TEST-104
  inventory_metadata_classification: INTERNAL_RESTRICTED
```

**Đây là ví dụ học tập, không chứng minh asset production thật đã được kiểm kê.** Các refs phải trỏ tới authoritative registry, có quyền đọc/ghi và source version; chuỗi `RESTRICTED` không tự làm hệ thống runtime áp masking, IAM hay retention.

## 8. Scope inventory phải bắt đầu từ ranh giới production

Liệt kê rõ **included** và **excluded with reason**.

### Những nguồn thường thuộc phạm vi

1. Production cloud accounts/projects/subscriptions.
2. Primary/replica databases và managed databases.
3. Object/blob/file stores, noncurrent versions.
4. API gateways, backend services, background workers.
5. Message brokers/topics, webhooks, CDC/outbox/DLQ.
6. Caches, CDN, edge storage, search indexes.
7. BI/warehouse/lake, exports, dashboards.
8. Observability pipelines: app logs, APM, traces, metrics labels.
9. Backups, snapshots, DR, test restores.
10. CI/CD artifacts, developer/test environments chứa data dẫn từ production.
11. Vendor SaaS workspaces, shared links, support attachments.
12. OCR/AI/LLM/RAG/feature stores và evaluation datasets.
13. Mobile/desktop client storage/offline sync khi thuộc data flow.
14. Manual exports/download workflows và file transfer locations.
15. Incident forensic evidence, audit vault, quarantine/restricted stores.
16. Decommissioning/legacy systems và archives.
17. Temporary files, ETL staging, migration/replay batches.
18. Cross-region/cross-account replicas và external recipients.

### Exclusions phải kiểm soát

Một cloud sandbox hoàn toàn synthetic có thể ngoài **production-data inventory**, nhưng cần provenance và kiểm không có prod copy. Một deprecated system có thể không nhận traffic nhưng vẫn còn personal records; không được loại chỉ vì service đã shutdown.

**Scope không tự rộng bằng tên tổ chức.** Nếu chỉ kiểm một business unit/region, dashboard phải nêu rõ.

## 9. Data discovery: phối hợp nhiều nguồn thay vì một scanner

Nguồn discovery có thể gồm:

- Cloud resource inventory/asset APIs.
- Database metadata/catalog/DDL và data dictionaries.
- Object storage bucket/prefix metadata/version inventories.
- IAM policies/service identities và access logs metadata.
- Kafka topics/schema registry/broker configs.
- API specifications/route registries/webhook catalogs.
- ETL/ELT/CDC DAGs, scheduled jobs, CI/CD IaC.
- Network egress destinations và vendor allowlists.
- SaaS admin APIs/share/export inventories.
- Backup tools/snapshot manifests.
- DLP/classifiers/PII scans với quyền và sampling phù hợp.
- AI provider account settings/knowledge base configs.
- Change requests/incident tickets/manual owner attestations.
- External processor relationship/contract registry.
- Data deletion and retention systems.
- Passive workload/lineage metadata theo privacy policy.

### Đọc scanner đúng bản chất

Một scanner thấy `SELECT permission denied` hoặc pagination timeout phải báo **partial/unknown**, không phải “0 tables”. Scanner không tìm thấy PII regex cũng không chứng minh dữ liệu an toàn; ảnh, PDF, free-text, nested JSON, mã hóa, token và dữ liệu dẫn xuất có thể cần phương pháp khác.

### Khi cần inspect content

- Ưu tiên schema/metadata và source-side aggregate.
- Nếu content sampling thực sự cần, dùng quyền riêng và risk-owned method.
- Không đưa mẫu hồ sơ thật vào inventory rows hoặc general logs.
- Lưu only evidenceRef, sample-size/method/result/limitations.
- Có retention và incident process cho samples đã xử lý.
- Không tạo public object share để “test phát hiện”.

## 10. Owner: sự hiện diện của tên chưa đủ

Một inventory row có `owner=team-x` vẫn có thể không được quản trị nếu nhóm không biết hoặc không nhận trách nhiệm.

### Vai trò thường dùng

- **Business/data owner:** quyết định purpose, classification/retention requirements, dùng/chia sẻ.
- **Technical/service owner:** triển khai và khắc phục controls.
- **Data steward:** duy trì metadata/quality và lineage.
- **Privacy/legal reviewer:** nghĩa vụ theo luật/hợp đồng, hold, rights/processor.
- **Security owner:** access/egress/DLP/public exposure/incident.
- **Processor relationship owner:** hợp đồng, subprocessor và notice.
- **Backup/DR owner:** snapshots, restore, immutable expiry.
- **Audit/metrics owner:** evidence adequacy, coverage/freshness.
- **System operator:** health và scanner permissions.

### Kiểm owner

- IdentityRef/group còn tồn tại, có review cycle.
- Owner đã attested exact asset/scope/version.
- Có backup owner/escalation và handoff khi đổi team.
- Pending issues có owner, due/next action.
- Không cho unowned restricted dataset đạt production gate.
- Owner self-attestation **không thay independent discovery**.

## 11. Data categories, fields và dữ liệu nhạy cảm

Một dataset có thể chứa đồng thời:

- Direct PII: email, phone, số giấy tờ, ảnh cá nhân.
- Indirect/quasi-identifiers: địa chỉ chi tiết, ngày giờ hiếm, device identifiers.
- Credentials/secrets: API keys, session cookies, private tokens.
- Financial/health hoặc other sensitive categories tùy context.
- Operational/security records: access/incident details.
- Free text, PDF, attachment, OCR, embedded metadata.
- Derived data: embeddings, risk scores, behavioral features.
- Pseudonymized IDs vẫn linkable.
- Aggregates có nhóm rất nhỏ và disclosure risk.
- Public marketing content đã approved publication.

### Field/category inventory

- `schemaFieldRef`, type/nullable/nested path.
- `dataCategoryRef`, sensitivity label và rule version.
- `sourceOfClassification`, confidence và reviewer.
- `inheritance/derivedFrom`.
- `purposeRequiredForField`.
- `masking/projectionRuleRef`.
- `retention/deletion obligations` nếu field-specific.
- `recipientAllowed` theo processing activity.
- `unknown/classifier limitations`.

**PII regex không phải đủ taxonomy**. Một document OCR có thể chứa image data và text hiếm không phát hiện được; một field không tên PII vẫn có thể là identifier trong context.

## 12. Inventory gắn với purpose và processing activity

Một asset không nên chỉ có nhãn `CONFIDENTIAL` mà thiếu lý do xử lý.

### Mapping đề xuất

| Asset | Purpose | Fields thực cần | Recipient | Review |
| --- | --- | --- | --- | --- |
| Case document | Identity verification | Image/metadata theo approved scope | OCR processor đã duyệt | Restricted, retention |
| Notification event | Gửi trạng thái | Opaque recipient token, status, template | Notification processor | No raw ID/image |
| Analytics KPI | Aggregate performance | Counts/aggregates và limited dimensions | Internal BI | Reidentification check |
| Debug log | Điều tra lỗi | EventRef, errorCode, hashed/opaque resourceRef | Approved telemetry sink | No raw payload |
| Test fixture | QA regression | Synthetic fake fields | Isolated CI | Provenance/expiry |

### Gate questions

1. Purpose/processing activity còn active?
2. Có approved field-to-purpose map?
3. Asset có fields dư từ legacy?
4. Recipient/region có phù hợp purpose?
5. Data giữ vượt expiry vì “có thể sẽ dùng”?
6. Dùng classification thấp để “giải quyết” vấn đề không?
7. Data subject request hoặc hold có ảnh hưởng?
8. Mục đích mới có cần review trước reuse không?

Không tự suy mọi purpose có chung legal basis. Căn cứ xử lý, quyền chủ thể, thông báo và thời hạn tùy jurisdiction/contract/context; registry phải chứa **decisionRef** do người có thẩm quyền xác nhận.

## 13. Data lineage và copy graph cần được nối với inventory

```mermaid
flowchart TD
  IN["User/API/partner intake"] --> SOURCE["Authoritative records + asset inventory"]
  SOURCE --> OBJECT["Objects / revisions / replicas"]
  SOURCE --> EVENT["Events / CDC / brokers / DLQ"]
  SOURCE --> ANALYTICS["Warehouse / BI / exports"]
  SOURCE --> AI["OCR / RAG / model artifacts"]
  SOURCE --> LOGS["Logs / traces / diagnostics"]
  OBJECT --> BACKUP["Backup / snapshots / restore"]
  EVENT --> CONSUMER["Internal and third-party consumers"]
  ANALYTICS --> OUT["Scheduled report / external share"]
  SOURCE --> POLICY["Purpose, classification, access, retention, deletion"]
  POLICY -.-> OBJECT
  POLICY -.-> EVENT
  POLICY -.-> ANALYTICS
  POLICY -.-> AI
  POLICY -.-> BACKUP
  POLICY -.-> CONSUMER
  OBJECT --> INV["Inventory/copy reconciliation"]
  CONSUMER --> INV
  AI --> INV
  BACKUP --> INV
  LOGS --> INV
```

### Inventory entry và lineage edge

Một edge nên có:

- `fromAssetRef` / `toAssetRef`.
- `processingActivityRef`, `purposeRef`.
- `dataCategoryRefs`, `fieldProjectionRef`.
- `transformRef`, `schema/sourceRevisionRef`.
- `recipientRef`/processor/region/tenant.
- `copyType` và retention/hold/deletion propagation.
- `observedAt`/effective policy version.
- `owner` và evidence method.
- `unknown or hidden copies` khi chưa đủ thông tin.

Có graph không đồng nghĩa graph đầy đủ. So sánh nó với **egress, SaaS exports, broker subscriptions, backups, object versions và runtime observations** để phát hiện missing edges.

## 14. Classification gắn với nguồn và chính sách hiệu lực

Một label tại catalog cần trả lời:

- Nó do rule/model/manual decision nào sinh?
- Taxonomy/version nào áp dụng?
- Có owner/reviewer/lastReviewedAt?
- Label có đúng với **source field/content revision** không?
- Có unknown/conflict và fallback secure?
- Derived/copied assets có inherited classification không?
- External recipient/sink có được nhận mức đó?
- Có evidence declassification/approved publication không?
- Có downgrade bởi untrusted client hoặc migration mapping không?
- Class có còn đúng sau schema/AI feature changes?

### Ví dụ

```text
Source: identity_image = RESTRICTED, revision 8
Derived: OCR text, source revision 8
Incorrect: OCR text = PUBLIC because regex found no ID number
Correct: inherit classification or authorized review;
         missing confidence does not mean safe to downgrade.
```

**Data inventory đã “phân loại” trên giấy chưa đủ**. Production phải nối nhãn với enforcement IAM/masking/egress/retention ở nơi dữ liệu thật được xử lý.

## 15. Inventory phải phát hiện việc thu và giữ dữ liệu thừa

Trong checklist production, hỏi:

- Có field chưa có mapping đến một mục đích cần thiết?
- API thu request body quá rộng thay vì projection?
- Events gửi cả entity khi consumer chỉ cần status?
- BI export chứa raw identifiers không dùng?
- Logs và error handlers lưu full payload/headers?
- Cache giữ trước/ngoài TTL policy?
- Temporary ETL staging giữ không có cleanup owner?
- Object metadata/EXIF/filename lộ PII ngoài content?
- SDK/processor nhận fields không trong approval?
- Old backups/test copies bị bỏ quên?
- RAG/evaluation logs giữ dữ liệu nguồn nhạy cảm?
- Record hết purpose nhưng retention chưa được áp?

### Hành động

Gắn `minimizationFindingRef` vào asset/field/edge, có target, owner, action và verification evidence. **Không tự xóa dữ liệu cần giữ hợp lệ**; thay đổi field/retention phải xét nghĩa vụ và legal hold. Một finding phải phân biệt **sensitive but necessary** với **collected without purpose**.

## 16. Retention, deletion, hold và expiry trong inventory

Một asset phải có:

1. Retention rule version và authority.
2. Processing purpose, applicable category/contract/context.
3. Retention clock start/expiry semantics.
4. Data age/last updated field theo đúng clock.
5. HoldRef (nếu có) và phạm vi, authority, reviewAt.
6. Deletion policy/target owner.
7. Source tombstone/deletion ledger references.
8. Downstream propagation obligations.
9. Backups/immutable snapshot expiry.
10. Restore gate áp current retention/deletion/hold policy.
11. Stale copies/unknown processors.
12. Evidence về cleanup/expiry/verification methods.

### Phân biệt trạng thái

| Dữ liệu | Cách inventory ghi |
| --- | --- |
| Active đúng purpose | `ACTIVE_POLICY_SCOPED` |
| Expired, pending cleanup | `EXPIRED_PENDING_DELETION` |
| Đã ra lệnh xóa | `DELETE_DISPATCHED`, chưa phải verified |
| Active target verified absent | `ACTIVE_DELETION_VERIFIED_WITH_SCOPE` |
| Backup immutable còn | `BACKUP_CONTROLLED_PENDING_EXPIRY` |
| Dữ liệu giữ hợp lệ | `RESTRICTED_ON_HOLD` |
| Không biết downstream status | `COPY_STATUS_UNKNOWN` |
| Đã phát hiện replay | `REOPENED_FOR_RECONCILIATION` |

**Source row bị xóa không chứng minh tất cả copies biến mất**; inventory cần liên kết target ledger và verification. Không tự reset retention khi migrate data sang store mới.

## 17. Access control, tenant scope và sharing metadata

Inventory phải trả lời **ai có thể đọc/chia sẻ** assets:

- IAM/service principal/role/group bindings.
- ABAC/RBAC rules theo classification, purpose, tenant.
- Public/anonymous, anyone-with-link, org-wide shares.
- Cross-account/region replication permissions.
- Signed/pre-signed links expiry/revocation semantics.
- Processor/subprocessor access và support roles.
- Database row/column-level policies.
- Read, export, join, train, infer, share operations.
- Break-glass grants, expiry và periodic access reviews.
- Public dashboard/cache/CDN paths.
- Backup/restore privileged roles.
- Default roles khi migrate/deploy schema mới.

### Đừng đánh đồng ba khái niệm

- **Internet reachable**: endpoint có kết nối mạng.
- **Data readable/public**: có thể truy cập dữ liệu theo identity/capability cụ thể.
- **Actually accessed/exfiltrated**: có bằng chứng actor đã đọc/tải.

Inventory ghi data location/permission, nhưng public exposure confirmation cần effective policy/authorized tests. **“Resource private trong catalog” không phải evidence effective authorization**.

## 18. Logs, telemetry và error-reporting cũng là data assets

Một hệ có inventory bảng khách hàng tốt nhưng **APM** ghi raw email, tokens hay identity document trong error path thì data lifecycle vẫn có lỗ hổng.

Cần kiểm kê: application/access/gateway logs; APM traces/baggage/MDC; error tracking và crash reports; OTEL agents/collectors/buffers; SIEM/log analytics/alerts; queues/DLQ; support/incident attachments; AI prompt/tool logs; vendor observability processors; hot/cold/archive/backup tiers.

| Field | Ví dụ |
| --- | --- |
| `signalType` | APP_LOG / TRACE / METRIC / AUDIT |
| `producerRef` | CASE-API-TEST |
| `sinkRef` | APPROVED-APM-ACCOUNT |
| `attributeSchemaRef` | NO-RAW-TELEMETRY-V3 |
| `classificationRef` | INTERNAL_RESTRICTED |
| `redactionRuleRef` | LOG-ALLOWLIST-V4 |
| `purposeRef` | OPERATIONS_AND_SECURITY |
| `retentionPolicyRef` | TELEMETRY-RETENTION-V3 |
| `processorRef` | CONTRACT-APM-TEST |
| `verificationRef` | SYNTHETIC_NO_RAW_TEST |

**Không thấy PII trong một log sample chỉ hỗ trợ kết luận trong scope/method đã kiểm.** Free text, nested JSON, request headers, SQL bind values, error/exception branches có thể lọt. Phải kiểm source-side minimization và downstream buffers, không chỉ SIEM view đã scrubbed.

## 19. Backups, snapshots, replicas và DR

Backup ít được query nhưng vẫn giữ dữ liệu nhạy cảm. Inventory cần:

1. Backup job/repository/vendor/account/region.
2. SourceAssetRef và snapshot, object versions, replica lineage.
3. Full/incremental/differential/PITR/WAL chain semantics.
4. Encryption key, KMS grants và restore roles.
5. Retention, immutable lock, expiry và legal hold.
6. Cross-region/offsite/DR destinations và subprocessors.
7. Access reviews và restriction of ordinary processing.
8. Restore into isolation/quarantine, current deletion ledger gate.
9. Last backup success **và** last privacy-safe restore test.
10. Nonproduction restore copy cleanup và evidence.
11. Historical snapshots chứa deleted records.
12. Owner, unknowns, next review/expiry.

```text
Source DOC-A deleted at revision 18.
Backup snapshot from revision 15 remains under approved finite retention.
Production restores revision 15 without a current deletion ledger gate.
Result: DOC-A reappears in active serving.

Inventory must show backup lineage, restriction, expiry,
restore gate evidence, and residual risk.
```

**Backup tồn tại không tự vi phạm policy** khi được giữ hợp lệ với restrictions, nhưng không thể báo “all copies erased” hay bỏ restore gate khỏi checklist production.

## 20. Dev/test, CI, notebook và migration staging

Một sản phẩm có production inventory tốt vẫn có thể rò dữ liệu qua bản sao ngoài production:

- Test/QA databases, object buckets và demo accounts.
- Developer workstation/container/IDE snapshots.
- CI logs, artifacts, screenshots, HAR, crash reports.
- Migration dry-run/staging và rollback snapshots.
- Data science notebooks, scratch warehouse, manual CSV.
- Test restore/DR drills.
- Synthetic generator outputs và artifacts.
- Debug/support bundles/bug tracker attachments.
- Repo history chứa sample credential hoặc dumped PII.
- AI evaluation/training/test datasets.
- Temporary file transfers và external shares.

### Bằng chứng

- Test-data provenance và policy/approval.
- Environment asset map/owner/access/retention.
- Synthetic generator version và nguồn fixture.
- Prod→nonprod export/clone gates.
- Scope-limited scans, error/coverage metrics.
- Cleanup verified for CI/broker/staging/backups.
- Processor test account/purpose/region controls.

**`synthetic_customer.csv` không phải bằng chứng data giả**. Dataset đã mask vẫn có thể giữ stable IDs, rare attributes và mapping keys; cần re-identification assessment nếu dùng dữ liệu dẫn từ production.

## 21. SaaS, third-party processors và subprocessors

Bản sao ngoài cloud account tổ chức có thể nằm ở CRM, support ticket, collaboration tools, email/SMS vendor, OCR/identity provider, AI/LLM provider, marketing/BI, APM, payment/finance integrations và child subprocessors.

Một relationship entry ví dụ:

```yaml
processor_relationship:
  relationship_ref: PROC-TEST-OCR-104
  legal_entity_ref: VENDOR-TEST
  service_account_ref: OCR-PRODUCT-ACCOUNT-TEST
  product_tier_ref: APPROVED-TIER
  region_scope_refs: [REGION-TEST-A]
  role_by_activity_ref: PROCESSOR-ROLE-DECISION
  purpose_ref: CASE_VERIFICATION
  field_category_scope_refs: [IDENTITY_IMAGE]
  contract_ref: DPA-TEST-V3
  subprocessor_manifest_ref: SUBPROCESSORS-TEST-V2
  retention_and_deletion_terms_ref: PROCESSOR-RETENTION-TEST
  account_configuration_evidence_ref: EVID-ACCOUNT-SETTINGS-104
  current_copy_visibility: PARTIAL_ATTESTED
  unknown_copy_owner_ref: PROCESSOR-RELATIONSHIP-OWNER
```

**Vendor ACK nhận yêu cầu xóa không bằng đã xóa tất cả target**; vendor compliance certificate không thay việc kiểm account/product/processing activity thật. Thiếu direct visibility thì ghi nguồn attestation, caveats, owner và follow-up, không tự báo zero copies.

## 22. AI, RAG, analytics và dữ liệu dẫn xuất

| Nhóm | Tài sản cần inventory | Nguy cơ |
| --- | --- | --- |
| Training/evaluation | Files, labels, annotations | Sai purpose/copy từ nguồn |
| Prompts/tool payloads | Context, tool results | Raw identity/log content |
| Model outputs | Summaries/transcripts/scores | Derived PII |
| Embeddings | Vector with source references | Linkability/source retention |
| RAG | Chunks, indexes, caches | ACL/tenant mismatch |
| Feature stores | IDs, risk scores, inferred attributes | Sensitive derived data |
| BI/warehouse | Aggregates, joins, exports | Re-identification/small groups |
| OCR | Images→text/annotations | Vendor and derived copy |
| Evaluator/trace sinks | Prompt/output records | Hidden processors |
| Model artifacts | Checkpoints/adapters | Memorization/unlearning limits |

Cần gắn `sourceAssetRefs`, purpose, model/transform versions, classification inheritance, data-use/training/retention settings, retrieval ACL, deletion target propagation, processor/subprocessor refs, backups và evidence.

Một embedding không chứa email thô vẫn có thể linkable. Xóa file nguồn không tự chứng minh model weights đã unlearn; lưu assurance target/method riêng.

## 23. Shadow data và tài sản ngoài catalog

**Shadow data** thường xuất hiện qua manual exports, cloud resources mới, SaaS share links, migration staging, developer notebooks và third-party routes.

```mermaid
flowchart TD
  D["Discover unregistered asset/flow"] --> R["Risk triage; restrict if necessary"]
  R --> ID{"Authoritative asset identity found?"}
  ID -- "Yes" --> C["Attach new copy/instance and lineage"]
  ID -- "No" --> N["Register provisional asset and owner"]
  C --> P["Purpose/classification/access/retention review"]
  N --> P
  P --> V["Verify controls and evidence"]
  V --> G["Close or escalate gaps; retain correction history"]
```

### Dấu hiệu

- Unregistered bucket/table/topic/CI artifact.
- Unknown external SaaS domain in egress logs.
- New BI/CSV export không có recipient mapping.
- Public CDN path không map logical asset.
- Raw incident/support attachment.
- Deprecated backup repository.
- New AI provider/model eval sink.
- Temporary export vượt TTL.

Khi cần đọc nội dung để xác minh, thực hiện tại **restricted, authorized inspection boundary**. Không mở public hoặc tải data không được phép chỉ để “xem nó có PII không”.

## 24. Coverage: mẫu số phải đến từ nguồn độc lập

Tỷ lệ `registered / registered` luôn 100%, vô nghĩa.

Đặt \(P\) là tập **distinct logical assets** thuộc production scope được xây từ discovered resources, architecture/processing expectations, catalog reconciliation và exclusions được duyệt tại snapshot \(T\). Đặt \(V(a,T)\) là tập điều kiện inventory đầy đủ/được kiểm với asset \(a\).

\[
\operatorname{InventoryReadinessRate}(P,T)=
\frac{\sum_{a\in P}\mathbf{1}[V(a,T)]}{|P|}.
\]

Nếu nguồn cloud/processor trong scope chưa thể quét, tỷ lệ này là **trong phạm vi quan sát**, không phải toàn tổ chức.

Các tỷ lệ riêng:

- **Discovery coverage:** systems/accounts/regions được scan đủ.
- **Registration coverage:** discovered assets có canonical refs.
- **Owner coverage:** owner verified, không chỉ có chuỗi tên.
- **Classification coverage:** category/label current theo policy.
- **Purpose/retention coverage:** current decisions.
- **Lineage/recipient coverage:** bản sao/luồng được mapping.
- **Freshness:** observation/verification còn hiệu lực.
- **Production-readiness rate:** **joint predicate** trên từng asset.

**Không lấy trung bình các tỷ lệ thành phần**. Hai chỉ số ownership=95% và classification=95% có thể cùng đúng nhưng chỉ 90% assets có cả hai.

## 25. Completeness, accuracy, freshness và confidence

| Chiều | Câu hỏi kiểm |
| --- | --- |
| Completeness | Mọi sources/accounts/regions và copy types đã discovery? |
| Accuracy | Asset identity/tenant/owner/label thực sự đúng? |
| Freshness | Source schema/processor/region đã đổi sau last review? |
| Lineage quality | Upstream/downstream/source revisions có hợp lệ? |
| Evidence adequacy | Method/actor/version/time phù hợp assertion? |
| Authorization | Reviewer có quyền duyệt? |
| Coverage | Scanner có quyền, kết quả pagination đầy đủ? |
| Data minimization | Inventory có raw PII thừa hay chỉ refs? |
| Exception validity | N/A/hold/exclusion có decisionRef/expiry? |
| Reconciliation | Source discovery và registry có chênh lệch? |

Một record có thể **high-confidence source identity**, nhưng **unknown processor backups**. Không dùng một trust score tổng thể che thiếu hụt quan trọng. `lastObservedAt` khác `lastVerifiedAt`; asset có được phát hiện lại không đồng nghĩa classification/purpose/retention đã review lại.

## 26. Dashboard metrics và quality gates

| Metric | Đơn vị | Cần đọc cùng |
| --- | --- | --- |
| `expected_systems_total` | Systems/accounts | Scope/version |
| `successfully_scanned_systems` | Systems/accounts | IAM/health/freshness |
| `registered_assets_total` | Logical assets | Population source |
| `unregistered_discovered_assets` | Logical assets | Không loại denominator |
| `unknown_owner_assets` | Assets | Risk/backlog |
| `unclassified_sensitive_candidates` | Assets/fields | Confidence |
| `purpose_unmapped_assets` | Assets | Decision pending |
| `retention_policy_missing_assets` | Assets | Lifecycle gate |
| `copy_manifest_unknown_targets` | Copy groups | No automatic safe |
| `unreviewed_vendor_flows` | Relationships | Contract/region |
| `stale_inventory_entries` | Assets | Age/source revision |
| `schema_drift_findings` | Events/assets | Change trigger |
| `active_public_exposure_candidates` | Assets/paths | Needs effective check |
| `deletion_manifest_gaps` | Requests/copies | Not completion |
| `audit_evidence_coverage` | Controls/assets | Accepted evidence |
| `asset_inventory_readiness_rate` | Eligible assets | Joint predicate |

Nếu 100% registered assets nhưng chỉ 60% systems được quét, **không có cơ sở khẳng định inventory đầy đủ**. Đừng giảm unregistered count bằng cách tắt scanner hoặc loại khó xử lý khỏi scope.

## 27. Đối soát source discovery với inventory registry

| Cặp đối chiếu | Phát hiện |
| --- | --- |
| Cloud asset API ↔ storage registry | Unregistered buckets/files/replicas |
| Information schema ↔ catalog | New tables/columns |
| Broker/schema registry ↔ pipeline map | Unknown topics/consumers |
| Runtime APIs ↔ dataflow registry | Old/new endpoints |
| Egress domain list ↔ approved processor | Shadow vendor |
| IAM/access logs ↔ asset refs | Unknown identities |
| Backup manifests ↔ copy graph | Untracked snapshots |
| ETL/CDC DAGs ↔ source/target edges | Hidden derived copies |
| CI/QA artifacts ↔ synthetic registry | Unauthorized prod clones |
| AI/RAG indexes ↔ source assets | Unknown chunks/derived data |
| Deletion ledger ↔ current store | Reintroduced records |
| SaaS admin shares ↔ recipient register | External link exposure |

Findings có thể là `DISCOVERED_NOT_REGISTERED`, `REGISTERED_NOT_OBSERVED`, `FIELD_UNCLASSIFIED`, `PURPOSE_MISSING`, `COPY_UNKNOWN`, `PROCESSOR_UNAPPROVED`, `EVIDENCE_STALE` và `SCANNER_PERMISSION_FAILURE`.

**Registered-not-observed** có thể do source bị xóa, di chuyển, scanner mất quyền hoặc stale alias. Cần phân giải theo source evidence và event time; không tự xóa entry để làm đẹp tỷ lệ.

## 28. Risk-based prioritization: không đánh đồng mọi thiếu hụt

| Finding | Risk signal | Next action |
| --- | --- | --- |
| Restricted asset without owner | High governance risk | Immediate owner/escalation |
| Public restricted object | Possible exposure | Safe verification/containment |
| Unknown processor receiving identity images | Unauthorized sharing risk | Restrict/review contract |
| Tombstoned source still in RAG | Deletion violation risk | Index/ledger reconciliation |
| Live credential in log | Critical security | Revoke and remediate |
| Unmapped backup | Restore/retention risk | Copy inventory/gate |
| Missing retention policy | Unbounded storage risk | Legal/owner decision |
| Synthetic fixture missing description | Lower risk if provenance known | Metadata remediation |
| Scanner access lost | Unknown scope | Restore visibility, never report zero |
| Approved public brochure | May be intended | Check publication revision/approval |

Severity depends on **classification, purpose, reachable paths, recipients và business impact**. Một finding high-impact dù chỉ một asset có thể là hard stop.

## 29. Trạng thái và workflow inventory

```mermaid
stateDiagram-v2
  [*] --> DISCOVERED
  DISCOVERED --> IDENTITY_RECONCILIATION
  IDENTITY_RECONCILIATION --> REGISTERED
  IDENTITY_RECONCILIATION --> UNKNOWN_SCOPE
  REGISTERED --> OWNER_REVIEW
  OWNER_REVIEW --> POLICY_MAPPING
  POLICY_MAPPING --> CONTROL_VERIFICATION
  CONTROL_VERIFICATION --> PRODUCTION_READY: Required gates pass
  CONTROL_VERIFICATION --> PENDING_REMEDIATION: Missing/failed
  PENDING_REMEDIATION --> OWNER_REVIEW
  PRODUCTION_READY --> STALE: Schema/region/purpose change
  STALE --> OWNER_REVIEW
  PRODUCTION_READY --> RETIRED_REVIEW: Decommission
  RETIRED_REVIEW --> COPY_PENDING: Backup/hold/processor
  COPY_PENDING --> VERIFIED_DISPOSITION
  VERIFIED_DISPOSITION --> [*]
  UNKNOWN_SCOPE --> IDENTITY_RECONCILIATION
```

- Scanner phát hiện **candidate fact**, không duyệt chính sách.
- Canonicalization phải giữ tenant isolation.
- Owner/classification/purpose decisions cần authority.
- Validation cần runtime/evidence, không tin client `ready=true`.
- Unknown/PENDING có owner/due/next action.
- Schema changes invalidate review tương ứng.
- Decommission không đồng nghĩa backups/copies đã xóa.
- Correction history append-only/versioned.

## 30. Bằng chứng để ký “Đã lập data inventory”

| Assertion | Evidence | Không suy ra |
| --- | --- | --- |
| Scope approved | Source/system/account/region inventory, owner | Mọi shadow source đã phát hiện |
| Discovery complete | Run, permissions, pagination/health results | Không thấy = không tồn tại |
| Canonical identities | Reconciliation/dedup report | Hash đủ cho business identity |
| Owners confirmed | Current reviewer/owner references | Name string là approval |
| Classification current | Rule/policy/source revision/tests | Regex no-match = PUBLIC |
| Purpose mapped | Activity/field-purpose decisions | Có schema = có purpose |
| Retention/hold set | Effective policies/exception decisions | TTL set = physical erase |
| Deletion tracked | Tombstone/target verification | API 202 = all copies erased |
| Access/sharing safe | IAM/egress/tenant/processor checks | Git config = runtime |
| Copies covered | Log/CI/AI/backup/vendor inventories | Catalog table = all data |
| Gaps reported | Finding ledger and owner | Exceptions tự hợp lệ |
| Freshness proven | Observed/verified/review times | Một lần scan đủ mãi |
| Release decision | Authorized policy-version sign-off | File tồn tại = production ready |

Evidence registry nên lưu **refs và kết quả**, raw artifacts ở vault có quyền/truy cập hạn chế và retention riêng. Không copy sensitive records vào audit spreadsheet.

## 31. Production release gates: hard stop và chấp nhận có điều kiện

Hard stops theo rủi ro thường gồm:

- Restricted data không owner/classification.
- Confirmed cross-tenant read trái quyền.
- Unapproved public share của sensitive data.
- Processor/region/field route chưa được duyệt.
- Raw tokens/identity payload ở forbidden logs.
- Deleted records bị replay/restore vào serving.
- Thiếu retention/deletion/hold policy ở critical sources.
- Core scanner không có quyền nhưng dashboard khẳng định all clear.
- Không xác định source/processor cho high-risk flow.
- Unauthorized exception/risk acceptance.

Reviewable gaps có thể gồm mô tả chưa chuẩn, synthetic-only fixture thiếu periodic review, backup archive được giữ hợp lệ nhưng attestation chưa đến, hoặc processor lower-tier visibility giới hạn với authority/risk owner.

**Không có ngưỡng 95% chung cho mọi hệ**. Một asset high-risk thiếu evidence có thể chặn release dù tỷ lệ chung 99%.

```text
INVENTORY_GATE_STATE:
  PASS_WITH_SCOPE
  FAIL_HARD_STOP
  PENDING_REVIEW
  UNKNOWN_INCOMPLETE_VISIBILITY
  APPROVED_EXCEPTION_WITH_EXPIRY

Required:
  scopeRef, populationRef, policyVersion, sourceEvidenceRefs,
  lastVerifiedAt, reviewerRef, limitationsRef, openFindingRefs
```

## 32. Ai ký production readiness?

| Team | Trách nhiệm | Evidence |
| --- | --- | --- |
| Data owner | Category/purpose/owner validation | Attestation and field-purpose map |
| Platform | All declared systems discovered | Discovery manifests, scanner health |
| Security | IAM, public, tenant, egress | Effective negative tests |
| Privacy/legal | Retention/hold/rights/contracts | Authorized decision refs |
| App/API | Schemas, fields, logs, flows | Projection and no-raw tests |
| Analytics/AI | Derived data and vendor settings | Lineage/ACL/processor evidence |
| Backup/DR | Copies, expiry, restore gate | Snapshot/restore tests |
| Processor owner | SaaS accounts, subcontractors | DPA/product/account refs |
| QA/CI | Synthetic provenance and cleanup | Fixture registry/artifact scans |
| Governance/audit | Method/scope/freshness review | Evidence and exceptions package |
| Operations | Alerts/runbooks and ownership | Monitoring and on-call docs |

Một reviewer không tự thay kiểm soát của team khác. Sign-off phải ghi **exact scope/time/version**, không tạo approval vô thời hạn sau khi hệ thay đổi.

## 33. Khi chưa đủ inventory: fail-safe và backlog

1. Ghi chính xác missing field/system/source/copy/owner.
2. Phân loại rủi ro theo category, recipients, access, criticality.
3. Hạn chế egress/serving nguy cơ cao theo authority.
4. Gắn owner, due và next action, không để UNKNOWN mãi.
5. Kiểm collector permissions, pagination và source availability.
6. Reconcile architecture, contracts, brokers, backups và dataflows.
7. Tạo provisional asset/copy IDs, không dùng raw subject refs.
8. Review classification/purpose/retention/hold.
9. Verify runtime controls nếu finding liên quan.
10. Version corrections và cập nhật relevant gate/metrics.
11. Không lặng lẽ loại “asset khó” khỏi denominator.
12. Retest negative/synthetic cases sau remediation.

Empty inventory không phải evidence no data nếu chưa chứng minh nguồn không chứa tài sản trong declared scope.

## 34. Duy trì inventory theo CI/CD và change management

Những thay đổi làm review cũ stale:

- New DB column, endpoint/GraphQL field, topic/webhook.
- SaaS/processor/subprocessor/region/tenant mới.
- Schema/label/policy/model/SDK upgrade.
- Bật raw trace/log attribute.
- Backup retention hoặc replication đổi.
- AI/RAG ingest thêm source/chunk strategy.
- Business purpose/legal obligation thay đổi.
- Restore/migration/rollback có historical copies.
- CI environment bị clone từ production.
- Scanner mất quyền hoặc collector đổi.
- External sharing default đổi sang anyone-with-link.

```text
Proposed schema/route/vendor change
  -> detect affected assets/fields/copy edges
  -> review purpose, classification, retention, access
  -> update inventory draft and owner approval
  -> run synthetic negative tests
  -> deploy versioned config
  -> reconcile runtime discovery
  -> renew evidence and acceptance gate
  -> monitor drift and unexpected recipients
```

Git/IaC là source tốt cho **declared resources**, nhưng không tự biết manual cloud copies, vendor exports, emitted logs và runtime shadow resources.

## 35. Bảo vệ chính inventory và evidence registry

Inventory có thể tiết lộ topology, sensitive data locations, tenant structure, bucket paths, processors, access models, retention/deletion schedules và incident findings.

- Opaque assetRef/copyRef/sourceRef; không raw subject email/phone.
- Field allowlist và hạn chế free-text `notes`.
- Restricted evidence vault thay vì raw samples trong registry.
- RBAC/ABAC theo purpose/tenant/role và time-bound review.
- Audit view/export/change và access expiry của auditor/vendor.
- Encryption/key lifecycle và secure transport.
- No bearer token/signed URL trong general metadata.
- Protection chống injection/CSV formula, malicious attachments.
- Versioned source attestations/corrections và integrity checks.
- Retention/hold/deletion policy cho metadata và backups.
- Executive dashboard aggregates, không expose vulnerable URLs.

**Inventory không được tự trở thành một kho shadow PII**. Mọi bản export của registry cũng có recipient/purpose/retention cần quản trị.

## 36. YAML: policy cho production data inventory gate

Đặc tả dưới đây là **mẫu chờ phê duyệt**, không phải hệ thống tự quét và tự tuân thủ.

```yaml
production_data_inventory:
  policy_id: DATA-INVENTORY-PROD-GATE-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-governance-owner

  scope:
    system_account_region_manifest: required
    production_and_prod_derived_copies: required
    legacy_decommissioned_systems: required_or_reconciled
    processor_subprocessor_inventory: required_or_unknown
    source_and_target_environment_refs: required
    exclusions_with_authority_and_expiry: required

  identity:
    canonical_asset_ref: required
    source_system_and_revision_ref: required
    tenant_namespace_or_appropriate_scope: required
    physical_copy_and_version_refs: required_where_applicable
    dedup_across_source_aliases: required
    no_raw_person_identifier_in_asset_ref: true

  governance:
    accountable_data_owner_ref: required
    technical_owner_ref: required
    processing_activity_and_purpose_ref: required
    classification_category_and_policy_version: required
    field_level_sensitive_mapping: required_where_applicable
    access_policy_and_review: required
    processor_contract_product_region_ref: required_where_applicable

  lifecycle:
    retention_policy_ref: required
    deletion_target_and_tombstone_ref: required_where_applicable
    legal_hold_scope_review_ref: required_if_applicable
    backups_and_restore_gate: required_where_applicable
    dev_test_copy_provenance: required_where_applicable
    unknown_data_or_copy_locations: PENDING_REVIEW

  evidence:
    discovery_source_and_collector_ref: required
    scan_permission_health_and_pagination: required
    source_event_and_capture_timestamps: required
    evidence_method_and_scope_ref: required
    owner_review_and_last_verified_at: required
    freshness_policy_ref: required
    population_coverage_and_gaps: required
    no_raw_pii_or_live_credentials_in_registry: true
    restricted_evidence_vault: required_if_content_needed

  production_gate:
    hard_stops:
      - unowned_restricted_data
      - unapproved_sensitive_public_sharing
      - cross_tenant_access_confirmed
      - unauthorized_processor_or_data_region
      - deleted_data_served_from_current_target
      - critical_inventory_source_unobservable
    unknown_does_not_equal_pass: true
    exception_requires_scope_authority_expiry: true
    cutover_review_refs: required
    post_launch_drift_monitoring: required

  governance_approval:
    approval_ref: null
    required_reviewers:
      - data-owner
      - service-owner
      - security
      - privacy-and-legal
      - platform-operations
```

**Lưu ý:** `DRAFT_FOR_REVIEW` và `approval_ref: null` là trạng thái của ví dụ, không chứng minh policy đã được áp dụng. Không tự coi `required_where_applicable` là N/A khi chưa có decisionRef chứng minh asset không có target tương ứng.

## 37. YAML: evidence package khi ký checklist

Một package không nên chứa raw customer records:

```yaml
inventory_readiness_evidence:
  package_ref: INV-PACK-TEST-2026-11
  audit_scope_ref: CASE-PLATFORM-PRODUCTION-TEST
  policy_ref: DATA-INVENTORY-PROD-GATE-V1
  snapshot_at: "2026-11-30T09:00:00Z"
  environment_scope:
    production_account_manifest_ref: ACCOUNTS-TEST-V3
    processor_scope_ref: PROCESSORS-TEST-V2
  population:
    expected_systems: 9
    scanned_systems: 8
    observed_logical_assets: 15
    registered_assets: 14
    ready_assets: 9
    no_scan_systems: 1
  discovery:
    collector_refs:
      - CLOUD-DISCOVERY-TEST
      - DATABASE-SCHEMA-DISCOVERY-TEST
      - PROCESSOR-ATTESTATION-TEST
    source_health_report_ref: SCAN-HEALTH-TEST-104
    asset_reconciliation_ref: RECONCILE-TEST-104
  policy_checks:
    owner_review_ref: OWNER-REVIEW-TEST-104
    classification_review_ref: CLASS-REVIEW-TEST-104
    purpose_retention_review_ref: PURPOSE-RETAIN-TEST-104
    copy_lineage_check_ref: COPY-GRAPH-TEST-104
    access_and_egress_check_ref: ACCESS-TEST-104
  findings:
    - FIND-UNREGISTERED-TEST-104
    - FIND-UNOWNED-TEST-104
    - FIND-UNCLASSIFIED-TEST-104
    - FIND-PURPOSE-TEST-104
    - FIND-RETENTION-TEST-104
    - FIND-PROCESSOR-TEST-104
  gate:
    decision: NOT_APPROVED
    reason: OPEN_GAPS_AND_MISSING_SOURCE_COVERAGE
    reviewer_ref: null
    limitations_ref: SCOPE-LIMITATIONS-TEST-104
    next_action_ref: REMEDIATE-RECONCILE-TEST-104
  raw_personal_data_embedded: false
```

Các con số chỉ là **case study tổng hợp** sẽ được giải thích ở phần cuối. Một package ghi `ready_assets: 9` không tự chứng minh 9 assets đã đạt; cần linked per-asset method/time/evidence/owner và exact policy criteria.

## 38. JSON Schema cho inventory metadata record

Schema minh họa giúp từ chối payload tùy ý, nhưng **không kiểm được data thực bên trong source**.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ProductionDataInventoryAssetV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "assetRef", "assetType", "sourceSystemRef",
    "environment", "ownerRef", "classificationRef",
    "purposeRef", "retentionPolicyRef", "discoveryMethodRef",
    "lastObservedAt", "inventoryState"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "assetRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "assetType": {
      "enum": [
        "DATABASE", "TABLE", "OBJECT_GROUP", "MESSAGE_STREAM",
        "API_DATAFLOW", "CACHE", "SEARCH_INDEX", "LOG_SINK",
        "BACKUP_GROUP", "EXTERNAL_SAAS_COPY", "AI_DERIVED_DATASET",
        "TEST_ARTIFACT", "OTHER_WITH_REVIEW"
      ]
    },
    "sourceSystemRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "sourceRevisionRef": {"type": "string", "maxLength": 120},
    "environment": {"type": "string", "maxLength": 60},
    "tenantScopeRef": {"type": "string", "maxLength": 120},
    "regionRef": {"type": "string", "maxLength": 100},
    "ownerRef": {"type": "string", "maxLength": 100},
    "technicalOwnerRef": {"type": "string", "maxLength": 100},
    "classificationRef": {"type": "string", "maxLength": 100},
    "classificationPolicyRef": {"type": "string", "maxLength": 100},
    "dataCategoryRefs": {
      "type": "array",
      "uniqueItems": true,
      "items": {"type": "string", "maxLength": 80}
    },
    "purposeRef": {"type": "string", "maxLength": 100},
    "processingActivityRef": {"type": "string", "maxLength": 100},
    "retentionPolicyRef": {"type": "string", "maxLength": 100},
    "holdDecisionRef": {"type": "string", "maxLength": 100},
    "deletionPolicyRef": {"type": "string", "maxLength": 100},
    "copyManifestRef": {"type": "string", "maxLength": 100},
    "accessPolicyRef": {"type": "string", "maxLength": 100},
    "discoveryMethodRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "evidenceRef": {"type": "string", "maxLength": 100},
    "lastObservedAt": {"type": "string", "format": "date-time"},
    "lastVerifiedAt": {"type": "string", "format": "date-time"},
    "inventoryState": {
      "enum": [
        "DISCOVERED", "REGISTERED", "PENDING_OWNER_REVIEW",
        "PRODUCTION_READY_WITH_SCOPE", "STALE", "UNKNOWN",
        "UNREGISTERED", "RETIRED_WITH_COPIES"
      ]
    },
    "gapRefs": {
      "type": "array",
      "uniqueItems": true,
      "items": {"type": "string", "maxLength": 100}
    }
  }
}
```

### Kiểm thêm ngoài JSON Schema

1. Authenticated collector identity và authorization.
2. `assetRef` canonical trong correct source/account/tenant.
3. `ownerRef` chỉ đến owner được xác thực.
4. `classificationRef` có effective policy và source evidence.
5. `purposeRef`/retention phù hợp processing activity.
6. Event/source versions và timestamps trusted, không client backdate.
7. `PRODUCTION_READY_WITH_SCOPE` chỉ do workflow có authority tạo.
8. `evidenceRef` tồn tại trong restricted registry, method/freshness đúng.
9. Copy/recipient/processor relationships được verify.
10. Không có signed URLs/tokens/raw subject IDs trong refs.
11. N/A phải được authorized review và scope binding.
12. `format: date-time` có thể cần bật validator option.
13. Duplicate JSON keys, Unicode, oversized fields/error logs.
14. Source scanner completeness và permission health.
15. Data retention/deletion của chính inventory entry.

**Schema validation PASS ≠ data inventory production ready**.

## 39. PostgreSQL: mô hình inventory, discovery và copy lineage

Mô hình tối thiểu dưới đây minh họa cách tách **authoritative inventory** khỏi **observations** và **gaps**.

```sql
CREATE TABLE inventory_sources (
    source_ref         TEXT PRIMARY KEY,
    source_type        TEXT NOT NULL,
    environment_ref    TEXT NOT NULL,
    account_ref        TEXT NOT NULL,
    region_ref         TEXT,
    expected_scope_ref TEXT NOT NULL,
    owner_ref          TEXT NOT NULL,
    discovery_policy_ref TEXT NOT NULL
);

CREATE TABLE inventory_assets (
    asset_ref          TEXT PRIMARY KEY,
    source_ref         TEXT NOT NULL REFERENCES inventory_sources(source_ref),
    tenant_scope_ref   TEXT NOT NULL,
    asset_type         TEXT NOT NULL,
    source_revision_ref TEXT,
    owner_ref          TEXT,
    technical_owner_ref TEXT,
    classification_ref TEXT,
    purpose_ref        TEXT,
    retention_policy_ref TEXT,
    deletion_policy_ref TEXT,
    copy_manifest_ref  TEXT,
    inventory_state    TEXT NOT NULL,
    last_owner_review_at TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE inventory_discovery_runs (
    run_ref            TEXT PRIMARY KEY,
    source_ref         TEXT NOT NULL REFERENCES inventory_sources(source_ref),
    collector_ref      TEXT NOT NULL,
    started_at         TIMESTAMPTZ NOT NULL,
    completed_at       TIMESTAMPTZ,
    run_state          TEXT NOT NULL,
    permission_state   TEXT NOT NULL,
    pagination_complete BOOLEAN NOT NULL DEFAULT FALSE,
    evidence_ref       TEXT
);

CREATE TABLE inventory_observations (
    observation_ref    TEXT PRIMARY KEY,
    run_ref            TEXT NOT NULL REFERENCES inventory_discovery_runs(run_ref),
    canonical_asset_ref TEXT NOT NULL,
    physical_instance_ref TEXT NOT NULL,
    source_revision_ref TEXT,
    observed_at        TIMESTAMPTZ NOT NULL,
    evidence_ref       TEXT NOT NULL
);

CREATE TABLE inventory_lineage_edges (
    edge_ref           TEXT PRIMARY KEY,
    from_asset_ref     TEXT NOT NULL REFERENCES inventory_assets(asset_ref),
    to_asset_ref       TEXT NOT NULL REFERENCES inventory_assets(asset_ref),
    purpose_ref        TEXT NOT NULL,
    transform_ref      TEXT,
    recipient_ref      TEXT,
    copy_type          TEXT NOT NULL,
    policy_ref         TEXT NOT NULL,
    evidence_ref       TEXT
);

CREATE TABLE inventory_findings (
    finding_ref        TEXT PRIMARY KEY,
    source_ref         TEXT NOT NULL REFERENCES inventory_sources(source_ref),
    asset_ref          TEXT,
    reason_code        TEXT NOT NULL,
    severity_ref       TEXT NOT NULL,
    finding_state      TEXT NOT NULL,
    owner_ref          TEXT,
    next_action_ref    TEXT,
    observed_at        TIMESTAMPTZ NOT NULL,
    evidence_ref       TEXT
);

CREATE TABLE inventory_readiness_decisions (
    decision_ref       TEXT PRIMARY KEY,
    asset_ref          TEXT NOT NULL REFERENCES inventory_assets(asset_ref),
    policy_ref         TEXT NOT NULL,
    decision_state     TEXT NOT NULL,
    decision_at        TIMESTAMPTZ NOT NULL,
    reviewer_ref       TEXT NOT NULL,
    evidence_bundle_ref TEXT NOT NULL,
    limitations_ref    TEXT
);
```

### Giới hạn và cải tiến production

- `asset_ref` toàn cục có thể dùng UUID/namespace; tenant scope bắt buộc cho authority.
- Source/target/copies không luôn 1:1; lineage cần version/event history.
- `inventory_assets.inventory_state` current chỉ là materialization; giữ **append-only decisions**.
- Phải track owner/classification/retention versioned effective time.
- Physical copy records cần relationship to asset/processor/backup.
- RLS/ACL, immutable evidence, validated enums, indexes, partitions, constraints.
- Scanner `permission_state` và pagination dùng để phân biệt no observations với no assets.
- Inventory source là expected source; phải reconcile với cloud/architecture registry.
- No raw production PII trong registry; refs vẫn nhạy cảm và cần quyền.
- Source schema changes cần invalidate affected readiness decisions.
- Foreign keys **không chứng minh discovered population đầy đủ**.
- Event/observation times cần provenance và correction records.

## 40. SQL: tìm tài sản phát hiện nhưng chưa được đăng ký

Đối soát theo canonical refs và source identity:

```sql
SELECT DISTINCT
    r.source_ref,
    o.canonical_asset_ref
FROM inventory_observations o
JOIN inventory_discovery_runs r
  ON r.run_ref = o.run_ref
LEFT JOIN inventory_assets a
  ON a.asset_ref = o.canonical_asset_ref
 AND a.source_ref = r.source_ref
WHERE r.run_state = 'COMPLETED'
  AND r.permission_state = 'AUTHORIZED'
  AND r.pagination_complete = TRUE
  AND a.asset_ref IS NULL;
```

Query chỉ xét **observations từ các runs được báo COMPLETED**. Nó không phát hiện một source hoàn toàn chưa scan hoặc thiếu quyền. **Không lấy kết quả query rỗng để suy inventory coverage = 100%**.

### Assets đăng ký nhưng thiếu metadata cốt lõi

```sql
SELECT
    asset_ref,
    source_ref,
    inventory_state,
    owner_ref,
    classification_ref,
    purpose_ref,
    retention_policy_ref
FROM inventory_assets
WHERE owner_ref IS NULL
   OR classification_ref IS NULL
   OR purpose_ref IS NULL
   OR retention_policy_ref IS NULL;
```

Đây là **candidate gaps**, không tự kết luận vi phạm: một asset có thể không cần retention riêng nếu có inherited policy đã được kiểm. Tuy vậy, `NULL` không được tự coi N/A; cần policy decisionRefs.

### Phát hiện nguồn chưa scan đủ

```sql
SELECT s.source_ref
FROM inventory_sources s
WHERE NOT EXISTS (
    SELECT 1
    FROM inventory_discovery_runs r
    WHERE r.source_ref = s.source_ref
      AND r.run_state = 'COMPLETED'
      AND r.permission_state = 'AUTHORIZED'
      AND r.pagination_complete = TRUE
      AND r.completed_at IS NOT NULL
);
```

Query này không kiểm evidence freshness; production cần threshold theo `discovery_policy_ref` và as-of snapshot, không dùng một thời hạn cho mọi source.

## 41. SQL: kiểm freshness và effective readiness

Giả sử reporting cutoff là `2026-11-30T12:00:00Z`. Query sau hiển thị last decisions, **không tự chứng minh** policy/approval còn hiệu lực:

```sql
WITH latest_decision AS (
    SELECT
        asset_ref, policy_ref, decision_state,
        decision_at, reviewer_ref,
        ROW_NUMBER() OVER (
            PARTITION BY asset_ref ORDER BY decision_at DESC, decision_ref DESC
        ) AS rn
    FROM inventory_readiness_decisions
    WHERE decision_at <= TIMESTAMPTZ '2026-11-30T12:00:00Z'
)
SELECT
    a.asset_ref,
    a.source_ref,
    a.owner_ref,
    a.classification_ref,
    a.purpose_ref,
    a.retention_policy_ref,
    d.decision_state,
    d.decision_at
FROM inventory_assets a
LEFT JOIN latest_decision d
  ON d.asset_ref = a.asset_ref AND d.rn = 1
WHERE d.decision_state IS DISTINCT FROM 'PASS_WITH_SCOPE';
```

### Phạm vi giới hạn

- Latest timestamp không đủ xác thực signer/policy/target evidence.
- Decision may be stale do source schema/processor changes.
- Missing rows/fields vẫn phải được báo.
- Một `PASS_WITH_SCOPE` có thể chứa approved exception, không có nghĩa mọi copies đã erase.
- Nên có join to source observation freshness, missing source scope và open critical findings.
- Không dùng chỉ trạng thái hiện tại để reconstruct historical decisions nếu records bị sửa.
- Khi denominator rỗng, rate nên `N/A`, không 100%.

## 42. Python: kiểm checklist readiness trên metadata giả

Code minh họa **không có I/O, không quét máy thật và không xử lý PII production**. Nó nhận những facts đã được discovery/authority đối soát.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable

@dataclass(frozen=True)
class InventoryFact:
    asset_ref: str
    source_ref: str
    registered: bool
    owner_ref: str | None
    classification_ref: str | None
    purpose_ref: str | None
    retention_ref: str | None
    lineage_scope_verified: bool
    evidence_state: str
    last_verified_at: datetime | None

@dataclass(frozen=True)
class InventoryCheck:
    total_discovered: int
    registered: int
    ready: int
    gaps: dict[str, tuple[str, ...]]
    registered_rate: float | None
    readiness_rate: float | None

def inventory_check(
    facts: Iterable[InventoryFact],
    snapshot: datetime,
    allowed_evidence_age: timedelta
) -> InventoryCheck:
    if snapshot.tzinfo is None or snapshot.utcoffset() is None:
        raise ValueError("SNAPSHOT_TIMEZONE_REQUIRED")
    if allowed_evidence_age.total_seconds() <= 0:
        raise ValueError("FRESHNESS_POLICY_INVALID")

    seen = set()
    registered = 0
    ready = 0
    gaps: dict[str, tuple[str, ...]] = {}

    for a in facts:
        # Assume a.source_ref + a.asset_ref uniquely identifies
        # a logical asset in this approved sample scope.
        key = (a.source_ref, a.asset_ref)
        if key in seen:
            raise ValueError("DUPLICATE_CANONICAL_ASSET")
        seen.add(key)

        issues = []
        if a.registered:
            registered += 1
        else:
            issues.append("UNREGISTERED")
        if not a.owner_ref:
            issues.append("OWNER_UNKNOWN")
        if not a.classification_ref:
            issues.append("CLASSIFICATION_UNKNOWN")
        if not a.purpose_ref:
            issues.append("PURPOSE_UNKNOWN")
        if not a.retention_ref:
            issues.append("RETENTION_UNKNOWN")
        if not a.lineage_scope_verified:
            issues.append("LINEAGE_UNVERIFIED")
        if a.evidence_state != "VERIFIED_WITH_SCOPE":
            issues.append("EVIDENCE_NOT_VERIFIED")
        if a.last_verified_at is None:
            issues.append("VERIFICATION_TIME_MISSING")
        elif (
            a.last_verified_at.tzinfo is None
            or a.last_verified_at.utcoffset() is None
            or a.last_verified_at > snapshot
            or snapshot - a.last_verified_at > allowed_evidence_age
        ):
            issues.append("VERIFICATION_STALE_OR_INVALID")

        if issues:
            gaps[a.asset_ref] = tuple(issues)
        else:
            ready += 1

    count = len(seen)
    return InventoryCheck(
        total_discovered=count,
        registered=registered,
        ready=ready,
        gaps=gaps,
        registered_rate=(registered / count if count else None),
        readiness_rate=(ready / count if count else None)
    )

utc = timezone.utc
snapshot = datetime(2026, 11, 30, 12, tzinfo=utc)
recent = datetime(2026, 11, 29, 12, tzinfo=utc)
facts = [
    InventoryFact(
        "ASSET-A", "SOURCE-1", True,
        "OWNER-1", "RESTRICTED", "CASE_VERIFY", "RETAIN-V3",
        True, "VERIFIED_WITH_SCOPE", recent
    ),
    InventoryFact(
        "ASSET-B", "SOURCE-1", False,
        None, "CONFIDENTIAL", "CASE_VERIFY", "RETAIN-V3",
        False, "PENDING", None
    )
]
result = inventory_check(facts, snapshot, timedelta(days=7))
assert result.total_discovered == 2
assert result.registered == 1
assert result.ready == 1
assert result.registered_rate == 0.5
assert result.readiness_rate == 0.5
assert "UNREGISTERED" in result.gaps["ASSET-B"]
```

### Các giới hạn thiết kế

- **Inputs phải đến từ trusted discovery+review**, không cho client tự gắn `VERIFIED_WITH_SCOPE`.
- Source scope có thể có nhiều accounts/tenants dùng cùng ID; canonicalization phải chắc chắn trước hàm.
- Hàm không kiểm scanner chạy đủ; missing source **không có trong facts** phải được đánh qua source-level coverage riêng.
- Không có deep verification cho copy graphs/processor/backup; boolean chỉ là trusted derived fact khi đã được review.
- Một policy khác có thể cho phép N/A có căn cứ, cần model decisionRef thay vì hardcode.
- Freshness 7 ngày là **fixture**; production do risk/policy/version quyết định.
- Một empty population trả rate `None/N/A`, không 100%.
- `gaps` key chỉ là assetRef, có thể collide giữa sourceRefs; production key nên canonical scoped identity.
- Không coi chạy được mã giả là có inventory production thật.

## 43. Python: kiểm thử các failure modes

Tiếp tục definitions của mục 42, dùng fixtures synthetic:

```python
def fact(ref, **overrides):
    data = dict(
        asset_ref=ref,
        source_ref="SOURCE-X",
        registered=True,
        owner_ref="OWNER-X",
        classification_ref="RESTRICTED",
        purpose_ref="CASE_VERIFY",
        retention_ref="RETAIN-V3",
        lineage_scope_verified=True,
        evidence_state="VERIFIED_WITH_SCOPE",
        last_verified_at=recent
    )
    data.update(overrides)
    return InventoryFact(**data)

def check(*rows):
    return inventory_check(rows, snapshot, timedelta(days=7))

def test_ready_asset():
    out = check(fact("A"))
    assert out.ready == 1

def test_missing_owner_is_not_ready():
    out = check(fact("B", owner_ref=None))
    assert out.ready == 0
    assert "OWNER_UNKNOWN" in out.gaps["B"]

def test_unknown_copy_lineage():
    out = check(fact("C", lineage_scope_verified=False))
    assert "LINEAGE_UNVERIFIED" in out.gaps["C"]

def test_scanner_self_claim_not_enough():
    out = check(fact("D", evidence_state="PENDING"))
    assert out.ready == 0

def test_old_review_is_stale():
    old = datetime(2026, 10, 1, tzinfo=utc)
    out = check(fact("E", last_verified_at=old))
    assert "VERIFICATION_STALE_OR_INVALID" in out.gaps["E"]

def test_unregistered_discovered_asset_in_denominator():
    out = check(fact("F", registered=False))
    assert out.total_discovered == 1
    assert out.registered == 0
    assert out.ready == 0

def test_duplicate_asset_is_rejected():
    try:
        check(fact("G"), fact("G"))
    except ValueError as err:
        assert str(err) == "DUPLICATE_CANONICAL_ASSET"
    else:
        raise AssertionError("Expected duplicate failure")

def test_empty_population_is_not_full_compliance():
    out = check()
    assert out.total_discovered == 0
    assert out.readiness_rate is None

for test in (
    test_ready_asset,
    test_missing_owner_is_not_ready,
    test_unknown_copy_lineage,
    test_scanner_self_claim_not_enough,
    test_old_review_is_stale,
    test_unregistered_discovered_asset_in_denominator,
    test_duplicate_asset_is_rejected,
    test_empty_population_is_not_full_compliance
):
    test()
```

**Những tests kiểm thuật toán mẫu**, không kiểm authoritative source, hợp đồng, actual PII, IAM hoặc scope của production. Trong hoạt động học này, mã được viết để minh họa, không phải suite đã chạy trên hệ thống thật.

## 44. Java/Spring Boot: giới hạn quyền khi ingest inventory observation

Một collector có thể gửi discovery event, nhưng không được tự quyết data asset `PRODUCTION_READY`.

```java
package example.inventory;

import java.time.OffsetDateTime;

public record DiscoveryObservation(
    String sourceRef,
    String canonicalAssetRef,
    String physicalInstanceRef,
    String sourceRevisionRef,
    OffsetDateTime observedAt
) {}

public record AuthenticatedCollector(
    String identityRef,
    String environmentRef
) {}

public record InventoryReceipt(
    String observationRef,
    String reviewState
) {}
```

Ví dụ service boundary:

```java
package example.inventory;

public final class InventoryObservationIntake {
    private final SourceRegistry sources;
    private final CollectorAuthorizer authorizer;
    private final ObservationStore observations;
    private final AuditEventWriter audit;

    public InventoryObservationIntake(
        SourceRegistry sources,
        CollectorAuthorizer authorizer,
        ObservationStore observations,
        AuditEventWriter audit
    ) {
        this.sources = sources;
        this.authorizer = authorizer;
        this.observations = observations;
        this.audit = audit;
    }

    public InventoryReceipt ingest(
        AuthenticatedCollector caller,
        DiscoveryObservation event
    ) {
        var source = sources.requireApprovedSource(event.sourceRef());
        authorizer.requireCollectorForSource(
            caller,
            source,
            event.canonicalAssetRef(),
            event.physicalInstanceRef()
        );

        var saved = observations.recordAsUnreviewed(
            source, caller.identityRef(), event
        );

        audit.recordMetadataOnly(
            saved.observationRef(),
            source.sourceRef(),
            "ASSET_DISCOVERED_PENDING_REVIEW"
        );

        return new InventoryReceipt(
            saved.observationRef(), "REVIEW_REQUIRED"
        );
    }
}
```

Các interfaces/helper classes không có implementation nên **mẫu chưa biên dịch độc lập**. Production cần authentication/mTLS, tenant/source binding, source-of-truth canonicalization, schema/size/field validation, idempotency, source revision/time ordering, no-raw logs, durable outbox và authz riêng cho owner/processor/retention decisions.

**HTTP 202/200 từ collector intake chỉ chứng minh sự kiện đã được nhận**, không nghĩa asset đã classified, approved hoặc production-safe.

## 45. Synthetic canary: kiểm đường dữ liệu mà không dùng production PII

Synthetic canary là bộ dữ liệu giả giúp chứng minh discovery, classification, lineage và negative controls trên các paths đã được phê duyệt.

```json
{
  "fixtureRef": "FIX-INVENTORY-TEST-104",
  "sourceSystemRef": "SYNTHETIC-CASE-API",
  "sourceAssetRef": "DOC-SYNTH-TEST-104",
  "sourceRevision": 12,
  "tenantRef": "TENANT-TEST-A",
  "classificationRef": "RESTRICTED_TEST",
  "purposeRef": "CASE_VERIFICATION",
  "fakeContact": "inventory-canary@example.test",
  "fakeDocumentId": "SYNTHETIC_ID_9K2",
  "fakeSecret": "FAKE_INVENTORY_SECRET_9K2",
  "marker": "SYNTHETIC_DATA_INVENTORY_CANARY_9K2",
  "environment": "ISOLATED_SYNTHETIC_TEST"
}
```

### Assertions E2E

```text
GIVEN a synthetic restricted source object
WHEN scanner discovers its source database and object copy
THEN one canonical logical asset is registered
 AND physical instance/copy refs remain separately traceable

GIVEN the same object flows through an approved OCR test processor
WHEN outbound event and resulting derived text are inspected
THEN processor relationship and derived copy appear in lineage
 AND raw fields outside approved purpose are absent from observed sink

GIVEN untrusted client requests classification downgrade to PUBLIC
WHEN inventory/label service processes this input
THEN authoritative source label remains RESTRICTED_TEST
 AND downgrade requires approved authority and exact output scope

GIVEN an unregistered synthetic object is created in test bucket
WHEN discovery reconciliation runs
THEN UNREGISTERED finding is created with owner/next action
 AND production-readiness numerator does not increase

GIVEN a synthetic tenant-B identity requests tenant-A asset
WHEN API/search/backup restore gates are tested
THEN cross-tenant access is denied in tested scope
 AND evidence includes actor/policy/source revision/time

GIVEN source tombstone revision 13
WHEN old snapshot revision 12 or CDC revision 11 is replayed
THEN restored old data cannot enter active serving
 AND inventory/deletion copy state is reconciled

GIVEN a vendor test endpoint returns 202 Accepted
WHEN processor copy inventory has no completion evidence
THEN processor target is PENDING/UNKNOWN, not VERIFIED_DELETED

GIVEN scanner permission is removed from an approved test source
WHEN expected coverage report is generated
THEN source enters SCAN_FAILED_OR_UNKNOWN
 AND dashboard does not report 100% all-source coverage
```

### Giới hạn

- Canary kiểm các sinks/versions/regions/account có thể quan sát, không tự chứng minh mọi backups/vendor internal copies đã xóa.
- Exact-marker scan có thể không thấy dữ liệu đã mã hóa, hash, aggregate hay derived theo nhiều bước.
- Test tenant permissions có thể khác production; phải ghi scope.
- Không tạo public bucket chứa dữ liệu người thật để kiểm.
- Không dùng live token, production customer email hoặc ảnh giấy tờ thật.
- Test environment, artifacts, logs và queues cũng cần cleanup/retention.
- Một test PASS không tự chứng minh data inventory toàn tổ chức đạt production gate.

## 46. Ma trận kiểm thử “Đã lập data inventory”

| ID | Trường hợp | Expected |
| --- | --- | --- |
| DI-001 | Có file CSV assets nhưng không source scope | NOT_READY |
| DI-002 | Catalog có tables nhưng không inventory object storage | COVERAGE_GAP |
| DI-003 | Expected cloud account chưa scan | UNKNOWN_SYSTEM |
| DI-004 | Scanner thiếu IAM quyền | NOT_ZERO_RESULTS |
| DI-005 | API pagination chỉ lấy page đầu | INCOMPLETE_DISCOVERY |
| DI-006 | Source observation đến muộn | Event-time/provenance review |
| DI-007 | Hai scanner thấy cùng asset | Canonical dedup |
| DI-008 | Hai tenants có cùng object filename | Distinct scoped identities |
| DI-009 | Content hashes trùng nhưng owners khác | Không tự gộp |
| DI-010 | Asset đã rename/move | Preserve canonical history |
| DI-011 | Physical replica mới tạo | Add copyRef/lineage |
| DI-012 | Old logical asset retired, backup còn | RETIRED_WITH_COPIES |
| DI-013 | Unregistered bucket discovered | Finding, not auto PASS |
| DI-014 | Registered asset not observed | Investigate, not auto remove |
| DI-015 | Raw user email dùng làm asset ID | Metadata minimization FAIL |
| DI-016 | Source schema thêm identityNumber | Reclassify/field review |
| DI-017 | Label PUBLIC do client gửi | Reject authoritative downgrade |
| DI-018 | Restricted source→OCR derived public | Classification inheritance FAIL |
| DI-019 | PII regex không tìm ra image content | Do not claim no PII |
| DI-020 | Nested JSON unknown property chứa identifier | Field/content review |
| DI-021 | EXIF location còn sau masking | Metadata minimization finding |
| DI-022 | Pseudonymized ID được coi anonymous | Linkability review |
| DI-023 | OwnerRef có tên nhưng team không nhận | Ownership unverified |
| DI-024 | Owner thay tổ chức, review cũ hết hiệu lực | Reassign/review |
| DI-025 | Asset không processing activity | Purpose gap |
| DI-026 | API chuyển full entity cho status notification | Data minimization FAIL |
| DI-027 | Analytics group size 1 public export | Reidentification risk |
| DI-028 | Processor nhận extra identity field | Egress violation |
| DI-029 | Vendor product/account đổi | Contract and inventory refresh |
| DI-030 | New subprocessor không inventory | Scope gap |
| DI-031 | SaaS anyone-with-link document | Effective sharing review |
| DI-032 | HTTP 200 trả login page | Không tự confirmed data public |
| DI-033 | Bucket private nhưng CDN cache public | Path-specific finding |
| DI-034 | Object current delete marker, old version readable | Copy/versions incomplete |
| DI-035 | Delete request API returns 202 | Không verified all targets |
| DI-036 | Search index trả tombstoned source | Deletion target FAIL |
| DI-037 | CDC replay từ backup hồi sinh record | Restore/replay FAIL |
| DI-038 | Backup immutable còn hợp lệ | Controlled pending expiry |
| DI-039 | Backup restore không chạy current ledger | Gate FAIL |
| DI-040 | Retention reset khi migration | Policy FAIL |
| DI-041 | Legal hold không authority | Reject hold as exception |
| DI-042 | Held evidence bị xóa trái nghĩa vụ | Preservation finding |
| DI-043 | Expired staging copy còn accessible | Lifecycle finding |
| DI-044 | CI artifact chứa production image | Test data policy FAIL |
| DI-045 | Test fixture filename synthetic nhưng nguồn prod | Provenance FAIL |
| DI-046 | Debug log chứa fake token marker | No-raw log test FAIL |
| DI-047 | APM collector scrub nhưng producer logs raw | Upstream copy gap |
| DI-048 | DLQ giữ full payload quá TTL | Copy/retention finding |
| DI-049 | Observability metrics labels chứa email | Metric PII finding |
| DI-050 | AI eval logs không map source purpose | Processing flow gap |
| DI-051 | RAG chunks không map source | Lineage incomplete |
| DI-052 | Vector index không enforce tenant filter | Access FAIL |
| DI-053 | Provider training toggle chưa biết | Vendor settings UNKNOWN |
| DI-054 | Synthetic canary vắng ở một sink | Scoped PASS only |
| DI-055 | Negative test uses real customer file | Unsafe test design |
| DI-056 | One restricted unowned asset among 1000 | Hard stop candidate |
| DI-057 | 100% registered nhưng 60% systems scanned | No global readiness claim |
| DI-058 | Scanner disabled reduces unregistered count | Metric gaming FAIL |
| DI-059 | N/A set without decisionRef | Exception invalid |
| DI-060 | Stale owner attestation reused | Freshness FAIL |
| DI-061 | LastObserved recent, classification review old | Not automatically current |
| DI-062 | Policy revision changes retention | Refresh affected assets |
| DI-063 | Source/target region changed | Processor residency review |
| DI-064 | New CDC topic unknown to inventory | Discover/register |
| DI-065 | Manual export to new SaaS | Shadow data escalation |
| DI-066 | Audit metadata contains signed URL | Secondary leak |
| DI-067 | Auditor has permanent admin DB access | Least privilege FAIL |
| DI-068 | Inventory exported without retention rules | New copy finding |
| DI-069 | Owner self-attests all systems, discovery fails | Visibility gap |
| DI-070 | Valid owner review covers different asset revision | Version mismatch |
| DI-071 | Row-level ACL exists only in Git, not deployed | Runtime control gap |
| DI-072 | Cross-tenant read succeeds on new API | HARD_STOP |
| DI-073 | Public brochure approved exact revision | Intended public; scope review |
| DI-074 | New revision includes restricted customer data | Revoke/re-review publication |
| DI-075 | Backup object has no restore gate test | PENDING |
| DI-076 | Vendor ACK receipt used as deletion proof | Method overclaim |
| DI-077 | Unknown backup removed from denominator | Coverage manipulation |
| DI-078 | Empty population reported as 100% ready | Metric semantic FAIL |
| DI-079 | One discovery event delivered twice | Idempotent observation |
| DI-080 | Event-time older than latest source revision | Ignore stale overwrite |
| DI-081 | Access logs show unknown service identity | Reconcile actor/asset |
| DI-082 | Contract terms changed but processor inventory stale | Review required |
| DI-083 | Incident forensic vault omitted | Evidence/copy discovery gap |
| DI-084 | Release has critical finding but aggregate rate 99% | Gate BLOCK |
| DI-085 | Reviewer lacks authority to approve exception | Deny |
| DI-086 | Deprecated service still has customer backups | Retired copy tracking |
| DI-087 | CI schema change creates new sensitive field | Pre-release review |
| DI-088 | Inventory PASS with no source evidence | Unsupported claim |
| DI-089 | Root collector outage, dashboard still green | Source-health monitoring FAIL |
| DI-090 | Markdown written and readback passes | Authoring only, not production proof |

### Phương pháp test

- **Positive:** approved source, owner, purpose, classification, retention, copy graph, evidence.
- **Negative:** unknown accounts, extra fields, wrong tenant, untrusted labels, out-of-scope processors, raw logs, deleted data reintroduction.
- **Fault injection:** scanner IAM failure, partial pagination, stale source revisions, duplicate/out-of-order observations, vendor outage.
- **Integration:** discovery→canonicalization→owner review→policy mapping→verification→release gate.
- **Governance:** exception/hold authority, legal basis, reviewer separation, risk acceptance, retention and audit access.

Không bắt buộc chạy mọi tổ hợp service/field/tenant/region để tuyên bố đã test 90 cases. Cần test plan có **risk-based coverage**, phương thức, kết quả và limitations cụ thể.

## 47. Giám sát sau launch và cảnh báo inventory drift

Bảng inventory không phải deliverable làm một lần rồi bỏ. Cần monitor:

| Trigger | Detection | Owner action |
| --- | --- | --- |
| New resource created | Cloud/schema events | Create/reconcile assetRef |
| New sensitive field | Schema diff/classifier | Classify and map purpose |
| New processor/domain | Egress/contract changes | Review recipient/region |
| New public share | SaaS/storage policy change | Effective exposure triage |
| Scanner source failure | Permission/health check | Restore coverage, mark UNKNOWN |
| Source/target lineage change | CDC/ETL pipeline change | Refresh edges/retention |
| New backup/restore | Backup catalog events | Add copies and gate review |
| AI/RAG new index/provider | Model/ingest config | Add derived assets/ACL |
| New log attribute | SDK/config release | No-raw sink test |
| Data purpose expiry | Retention scheduler | Target deletion review |
| Hold released | Hold event | Re-evaluate retention |
| Source deleted/retired | Asset lifecycle transition | Copy cleanup/reconciliation |
| New support export | DLP/SaaS auditing | Validate purpose/recipient |
| Policy version upgrade | Governance change | Re-review affected assets |

### Alert contents

Chỉ cần **findingRef, assetRef, classification band, ownerRef, policyRef, sourceRef, observedAt, severity, nextAction**, không cần raw PII, full signed URLs hoặc secrets. Alert không được thay decision; high-risk path cần responder xác minh trong authorized boundary.

### Giữ lịch sử

Một asset được phát hiện ngày thứ Hai nhưng identity mapping sửa ngày thứ Ba nên metric thứ Hai cần annotation/correction. Ghi `event_time`, `observed_at`, `ingested_at` và source revision để tránh coi backfill là assets mới hôm nay.

## 48. Case study: production gate với 9 systems và 15 assets

### 48.1. Kiến trúc giả định

Một nền tảng quản lý hồ sơ xác minh danh tính có **9 hệ thống thuộc production inventory scope**:

1. **Case API** — request/status/identity metadata.
2. **Primary PostgreSQL** — case records.
3. **Object storage** — identity images và versions.
4. **Kafka/CDC** — events, DLQ.
5. **Search/RAG** — indexed derived records.
6. **Logs/APM** — traces/error sinks.
7. **Backup/DR** — snapshots and restore.
8. **OCR SaaS** — external processor/export.
9. **Legacy archive account** — historical files, chưa scan được.

Giả định đã **scan đầy đủ 8/9 systems** và tìm thấy **15 distinct logical assets** trong phần có thể quan sát. System 9 chưa scan có thể có thêm assets; vì vậy con số 15 **không phải total toàn tổ chức**.

### 48.2. Asset population và trạng thái

Chọn 15 synthetic canonical IDs. Để dễ học, mỗi asset chỉ có **một blocker chính**; trong thực tế blockers có thể trùng nhau.

| Asset | Description | Registration | Primary issue | Gate status |
| --- | --- | --- | --- | --- |
| A01 | Case status table | Yes | None | READY |
| A02 | Approved identity object group | Yes | None | READY |
| A03 | Kafka status topic | Yes | None | READY |
| A04 | Search status index | Yes | None | READY |
| A05 | Internal redacted access log | Yes | None | READY |
| A06 | Approved backup group | Yes | None | READY_WITH_SCOPE |
| A07 | Controlled OCR input | Yes | None | READY |
| A08 | Aggregate BI dataset | Yes | None | READY |
| A09 | Synthetic QA fixture | Yes | None | READY |
| **A10** | New staging object group | **No** | UNREGISTERED | NOT_READY |
| **A11** | Sensitive legacy export | Yes | OWNER_UNKNOWN | NOT_READY |
| **A12** | New OCR free-text dataset | Yes | CLASSIFICATION_UNKNOWN | NOT_READY |
| **A13** | Notification payload archive | Yes | PURPOSE_UNKNOWN | NOT_READY |
| **A14** | Old copied analytics table | Yes | RETENTION_UNKNOWN | NOT_READY |
| **A15** | External SaaS derived copy | Yes | PROCESSOR_SCOPE_UNKNOWN | NOT_READY |

**Giả định:** A01–A09 đều có đúng owner, purpose, classification, retention, source/copy lineage và evidence trong scope; A10–A15 thiếu điều kiện như bảng, có owner xử lý hoặc đang triage. Các ids và trạng thái là **dữ liệu giả lập**, không có khách hàng thật.

### 48.3. Tính chỉ số

<text>Độ phủ hệ thống đã scan:</text>

\[
\frac{8}{9}\times100\%\approx88{,}9\%.
\]

Tỷ lệ registered trên discovered:

\[
\frac{14}{15}\times100\%\approx93{,}3\%.
\]

Tỷ lệ fully ready trên observed population:

\[
\frac{9}{15}\times100\%=60\%.
\]

Số assets chưa ready: \(15-9=6\), gồm đúng 1 unregistered, 1 unowned, 1 unclassified, 1 purpose gap, 1 retention gap, 1 processor gap (trong bộ dữ liệu ví dụ). System chưa scan: **1** — số assets có thể nằm trong system đó **UNKNOWN**.

### 48.4. Vì sao chưa đạt production gate?

- A10 có bản sao staging chưa qua scope/retention review.
- A11 sensitive export thiếu owner, không có ai chịu trách nhiệm cho cleanup/access.
- A12 OCR free text không classified, có thể chứa identifiers.
- A13 payload archive không map approved processing purpose.
- A14 bảng analytics copy không có retention/lifecycle rule.
- A15 derived copy ở processor chưa đủ scope/contract/region/retention evidence.
- Legacy archive account không scan, không thể khẳng định toàn nguồn đã inventory.

Tùy policy và risk, A11/A15 hay legacy archive gap có thể là **hard stops**; không được báo `93,3% registered` rồi quyết định PASS khi thiếu high-risk control.

### 48.5. Report đúng

```text
Metric contract: INVENTORY-READINESS-SCOPED-V1 (synthetic)
Snapshot: 2026-11-30T09:00:00Z
Expected inventory sources: 9
Sources scanned with valid coverage: 8 / 9 = 88.9%
Unscanned sources: 1 (legacy archive account)

Observed distinct logical assets (scanned scope): 15
Canonical registered assets: 14 / 15 = 93.3%
Production-ready in observed scope: 9 / 15 = 60.0%
Not ready: 6
  - A10 unregistered
  - A11 owner unknown
  - A12 classification unknown
  - A13 purpose unknown
  - A14 retention unknown
  - A15 processor scope unknown

Gate decision: NOT_APPROVED
Reasons:
  - Material inventory gaps and unscanned source
  - Classification/purpose/owner/retention and processor gaps

Supported:
  8/9 expected sources scanned
  9/15 observed assets meet the illustrative joint checklist

NOT supported:
  All organization assets inventoried
  All third-party copies verified
  No PII exists outside registered assets
  Every data deletion obligation completed
```

### 48.6. Kế hoạch khắc phục và verification

1. Khôi phục quyền discovery đúng phạm vi cho legacy archive, ghi scanner completeness.
2. Register A10 với source/copy/TTL/owner và verified staging cleanup.
3. Assign accountable owner cho A11, kiểm sensitive export access/retention.
4. Inspect classification A12 qua source/metadata, controlled content review khi cần, không copy raw OCR text vào registry.
5. Review A13 field-to-purpose, receiver và expiry.
6. Gán retention/hold/deletion rule cho A14, so backup/derived copies.
7. Xác định processor A15 exact account/product/region/subprocessor và evidence.
8. Reconcile newly discovered assets tại system 9; cập nhật denominator hợp lệ.
9. Test negative cases cho cross-tenant/public paths/tombstone reintroduction.
10. Rerun inventory joint predicate và record policy-scoped review.
11. Publish updated dashboard với corrections/unknowns, không thay report lịch sử im lặng.
12. Chỉ phê duyệt release nếu all hard gates/exception rules được đáp ứng.

## 49. Bài tập thực hành

Người học triển khai trên bộ synthetic model ở mục 48:

1. Tạo một **inventory scope manifest** cho 9 systems.
2. Vẽ source/target/processor/backup copy graph.
3. Định nghĩa asset identity và source namespace cho 15 logical assets.
4. Ghi required metadata cùng owner/status/verificationRef.
5. Xác định mẫu số hợp lệ của system coverage, registration rate và readiness rate.
6. Tính 8/9, 14/15, 9/15 và giải thích khác biệt.
7. Tạo YAML inventory policy và evidence package.
8. Tạo JSON records cho A10, A11, A15 mà không chứa raw PII.
9. Xây PostgreSQL schema và query tìm unregistered observations.
10. Viết query tìm missing owners/classification/purpose/retention.
11. Viết Python test loại asset thiếu owner khỏi readiness numerator.
12. Viết duplicate identity test cho hai tenants cùng filename.
13. Thiết kế canary ở source/API/log/processor/backups.
14. Test deletion tombstone chống replay trên synthetic data.
15. Kiểm whether telemetry pipeline tạo raw copy.
16. Vẽ processor/subprocessor flow với contractual scope.
17. Liệt kê source limitations khi legacy scanner mất quyền.
18. Đề xuất risk-based hard stops và reviewable exceptions.
19. Thiết kế ownership handoff và recurring review.
20. Lập incident runbook khi discovered asset đang public.
21. Thiết kế release decision document có reviewer/evidence/unknowns.
22. Xử lý change trigger khi schema thêm sensitive field.
23. Viết API boundary không cho collector tự approve ready.
24. Đề xuất policy retention của chính inventory metadata.
25. Viết kết luận không overclaim.

### Chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| Đúng scope/population | 9 expected sources, 15 observed chỉ trong 8 scanned |
| Toán học | 88,9%; 93,3%; 60% |
| Canonical asset identity | Không gộp tenants/versions sai |
| Metadata | Owner/classification/purpose/retention/copy refs |
| Governance | Authoritative decision và signed review |
| Privacy | No raw PII/tokens trong registry |
| Runtime evidence | Discovery health, ACL, copy/target verification |
| Unknowns | Unscanned source/processor gaps được báo |
| Lifecycle | Tombstone, backup/restore/hold/expiry |
| Launch gate | High-risk gaps không bị che bởi average |
| Change handling | CI/schema/vendor changes invalidate stale reviews |
| Conclusion | Chỉ claim trong đúng scope và method |

## 50. Những lỗi thường gặp khi báo “đã lập inventory”

1. **Có Excel file danh sách table là done** → thiếu object/copy/flow evidence.
2. **Inventory chỉ từ CI IaC** → bỏ runtime/manual exports.
3. **Scanner không có quyền mà báo 0 assets** → visibility failure.
4. **Không lấy đủ pagination** → population thiếu.
5. **Lấy registered/registered làm 100% coverage** → denominator bias.
6. **Không có canonical IDs** → đếm alias/version trùng.
7. **Hash file giống nhau gộp khác tenants** → identity/scope sai.
8. **Chỉ inventory physical buckets, không logical assets** → mất purpose/owner.
9. **Chỉ inventory logical assets, không copies** → backup/vendor gaps.
10. **Không có data owner** → không có người quyết định purpose/retention.
11. **Có owner string chưa xác minh** → false accountability.
12. **Không có technical owner** → remediation không ai xử lý.
13. **PII regex no match ⇒ PUBLIC** → false negative.
14. **Không kiểm OCR/attachments/free text/EXIF** → hidden sensitive data.
15. **Unknown label mặc định INTERNAL hay PUBLIC** → fail-safe sai.
16. **Hash email coi anonymous** → linkability risk.
17. **Không map source revision cho labels** → stale classification.
18. **Không có approved purpose** → processing ngoài scope.
19. **Migrate all fields rồi minimize sau** → unnecessary copies.
20. **Event full entity cho consumer cần status** → field oversharing.
21. **Không inventory API/webhook response schemas** → unknown egress.
22. **Không inventory cache/CDN** → public/stale data paths.
23. **Bỏ Kafka DLQ/CDC/outbox** → hidden replay copies.
24. **Không inventory logs/APM/errors** → raw PII in telemetry.
25. **Collector scrubbed nên producer safe** → upstream raw buffers.
26. **Không inventory CI artifacts** → production data in QA.
27. **Tên file synthetic chứng minh nguồn giả** → provenance missing.
28. **Không inventory SaaS shares** → shadow external links.
29. **Vendor certificate chứng minh mọi tenant settings** → scope mismatch.
30. **Bỏ subprocessors khỏi inventory** → copy graph incomplete.
31. **Không review new vendor region** → transfer governance gap.
32. **Không inventory AI training/eval logs** → derived unknown use.
33. **Embeddings mặc định anonymous** → source linkability risk.
34. **Xóa source row ⇒ tất cả RAG copies erased** → propagation gap.
35. **Không inventory backup old versions** → restore resurrection risk.
36. **Backup restore success ⇒ privacy-safe** → current ledger gate missing.
37. **Reset retention khi đổi system** → kéo dài giữ không duyệt.
38. **Legal hold dùng boolean vô hạn** → thiếu authority/review.
39. **Đếm DELETE API 202 là data erased** → execution vs verification.
40. **Không monitor public access của unregistered asset** → security exposure.
41. **Dùng tổng score để che critical finding** → release gate failure.
42. **Gắn exception tự do để loại asset khó** → governance gaming.
43. **Không có owner cho UNKNOWN** → backlog vô hạn.
44. **Không có lastVerifiedAt/version** → stale decisions.
45. **Thay schema mà không reclassify** → hidden sensitive fields.
46. **Không kiểm scanner permission health** → fake green metrics.
47. **Không so discovery với architecture expected sources** → unobserved accounts.
48. **Không tách observed asset count khỏi all-org total** → overclaim.
49. **Không có denominator cho processor coverage** → meaningless percent.
50. **Không có audit trail cho đổi owner/label/purpose** → accountability gap.
51. **Raw user email làm asset ID** → secondary PII disclosure.
52. **Raw signed URL trong evidence** → token leak.
53. **Inventory dashboard public chứa vulnerable topology** → new attack surface.
54. **Cứ giữ evidence lâu cho chắc** → violation of minimization/retention.
55. **Không tách approved-public brochure khỏi exposure** → false positive.
56. **Không test cross-tenant authz** → restricted asset exposed.
57. **Không cập nhật inventory sau migration/decommission** → old copies hidden.
58. **Một canary pass ⇒ toàn production an toàn** → scope overclaim.
59. **Không có runbook khi asset mới xuất hiện** → monitoring không hành động.
60. **Markdown readback PASS ⇒ inventory production đã tồn tại** → nhầm authoring và evidence.

## 51. Câu hỏi tự kiểm tra

1. Có file danh sách table là đủ xác nhận data inventory production-ready không?
2. Inventory cần nối owner, purpose, classification, retention và lineage không?
3. Hai tenants có cùng file hash có tự là cùng một logical asset không?
4. Scanner không thấy dữ liệu khi bị thiếu quyền có chứng minh source trống không?
5. Mẫu số có cần lấy từ discovery/expected scope thay vì chỉ registered assets không?
6. Owner name có tự chứng minh accountable owner đã review không?
7. Data catalog có thay thế được toàn bộ copy graph/backups không?
8. Có cần kiểm field-level sensitivity của bảng chứa PII không?
9. Một OCR text dẫn xuất có thể kế thừa classification từ source image không?
10. Pseudonymization bằng hash có tự khiến data anonymous không?
11. Purpose/processing activity có giúp xác định fields thật sự cần không?
12. Notification service cần status có mặc định được nhận full identity image không?
13. Logs/APM và error paths có thể chứa PII ngoài DB không?
14. Object delete marker có tự chứng minh mọi versions đã purged không?
15. Legal hold hợp lệ có cần scope/authority/review không?
16. Backup snapshot hợp lệ có thể còn dữ liệu đã xóa ở source không?
17. Restore phải kiểm current deletion/retention/hold trước serving không?
18. SaaS share và processor/subprocessor copies có thuộc inventory scope không?
19. AI/RAG embedding có thể còn linkable với sensitive source không?
20. Vendor ACK received có đồng nghĩa đã xóa mọi backup không?
21. Missing owner ở restricted asset có thể chặn release không?
22. Registered rate cao có tự bảo đảm scanner đã bao phủ mọi expected systems không?
23. Không thấy fake canary ở một test sink có chứng minh mọi copies sạch không?
24. Synthetic fixtures có thể kiểm negative access/dataflow mà tránh raw production PII không?
25. Unknown processor copy có nên bị bỏ khỏi denominator không?
26. Một readiness gate có cần evidence, reviewer và policy version không?
27. Raw signed object URL có nên nằm trong public inventory dashboard không?
28. Khi schema thêm identity field, có cần refresh classification và purpose không?
29. Asset được retire có tự xóa historical backup/exports không?
30. Một request bị deleted ở DB nhưng vẫn query được từ RAG có cần inventory/deletion reconciliation không?
31. Case 8/9 systems scanned có nghĩa full coverage toàn scope không?
32. Case 9/15 fully ready có bằng 60% trong observed population không?
33. Missing asset từ unscanned system có số lượng chính xác bằng 0 không?
34. Audit inventory được lưu nên chính nó cũng cần access/retention rules không?
35. Markdown được viết/readback thành công có chứng minh production inventory đã được vận hành không?

**Đáp án:** Câu **2, 5, 8, 9, 11, 13, 15–19, 21, 24, 26, 28, 30, 32 và 34** là **có**. Các câu **1, 3, 4, 6, 7, 10, 12, 14, 20, 22, 23, 25, 27, 29, 31, 33 và 35** là **không**.

Ở câu 9, inheritance cần xét transform/declassification được duyệt; không mặc định mọi derived output luôn cùng nhãn nếu đã có quyết định hợp lệ theo exact scope. Ở câu 32, **60% chỉ là tỷ lệ trong 15 assets đã quan sát**, chưa bao phủ unknown assets của system 9.

## 52. Thuật ngữ, checklist nhanh và ghi nhớ

### Thuật ngữ

| Từ khóa | Ý nghĩa |
| --- | --- |
| **Data inventory** | Tập tài sản dữ liệu có identity, owner, scope và governance metadata |
| **Production readiness gate** | Điều kiện có evidence để cho phép triển khai |
| **AssetRef** | Định danh logic ổn định, không chứa raw subject identity |
| **CopyRef / instanceRef** | Một bản vật lý hoặc derived copy |
| **Data catalog** | Mô tả/tìm kiếm datasets/schema/fields |
| **Data map** | Biểu diễn nguồn–đích–recipient/purpose |
| **Lineage** | Source→transform→copy/derived target và revisions |
| **Processing activity** | Ngữ cảnh vì sao và ai xử lý data |
| **Data classification** | Category/level, policy/evidence và controls |
| **Field-to-purpose mapping** | Mối quan hệ field thực sự cần cho mục đích |
| **Data owner** | Đầu mối chịu trách nhiệm mục đích/retention/classification |
| **Discovery coverage** | Mức quét được expected systems/resources |
| **Registration coverage** | Tỷ lệ observed assets được đăng ký canonical |
| **Readiness rate** | Tỷ lệ assets thỏa toàn bộ required gates trong scope |
| **UNKNOWN** | Thiếu visibility/evidence, không tự PASS |
| **Unregistered asset** | Phát hiện resource chưa có authoritative entry |
| **Stale evidence** | Bằng chứng không còn phù hợp state/policy/version |
| **Copy manifest** | Bản sao/replica/cache/export/processor/backup lineage |
| **Legal hold** | Giữ theo nghĩa vụ và authority có scope |
| **Tombstone** | Mốc xóa/version giúp chống replay |
| **Restore gate** | Kiểm policy/hold/deletion hiện tại khi phục hồi |
| **Synthetic canary** | Data giả có marker để test đường xử lý |
| **EvidenceRef** | Ref tới bằng chứng theo đúng quyền và retention |
| **Shadow data** | Bản sao/flow ngoài data map/catalog được duyệt |

### Checklist production có thể dùng trong review

- [ ] Production/account/region/vendor/legacy scope đã phê duyệt.
- [ ] Discovery sources, scanner permissions và completeness được kiểm.
- [ ] Canonical asset IDs/tenant namespace và dedup đúng.
- [ ] Data owners/technical owners xác nhận và có escalation.
- [ ] Field categories, classification, policy/source versions hiện hành.
- [ ] Processing activity/purpose và field-to-purpose projection rõ.
- [ ] IAM/tenant/recipient/region/processor sharing scope được đối soát.
- [ ] Lineage/copy graph gồm cache, logs, AI, exports, SaaS, backups.
- [ ] Retention, deletion/hold/restore semantics và target owner gắn đủ.
- [ ] Dev/test/CI artifacts có provenance, không raw prod ngoài authority.
- [ ] Scanner source-health, freshness, unknowns và unregistered findings hiển thị.
- [ ] Evidence refs/method/version/time hỗ trợ review, không chứa raw PII.
- [ ] Hard-stop findings không bị che bởi aggregate inventory score.
- [ ] Exception có reason, authority, expiry, compensating controls.
- [ ] CI/processor/schema/migration changes tạo re-review triggers.
- [ ] Operations monitoring, incident response, backup owner và next actions sẵn sàng.
- [ ] Sign-off ghi đúng scope/version/population/limitations.
- [ ] Không tuyên bố “100% organization inventoried” khi source chưa quan sát đủ.

### Ghi nhớ

**“Đã lập data inventory” là một trạng thái production có bằng chứng, không phải một bảng spreadsheet.** Trước khi ký checklist, xác định **phạm vi systems/accounts/regions/processors**, tạo canonical asset IDs và **đối soát discovery với inventory**, gắn owner, classification/category, purpose/field projection, IAM/sharing, retention, hold và deletion cho đúng data asset. Mapping phải theo cả **source→derived→copies**: database, object versions, brokers/DLQ, caches/CDN, analytics, logs/APM, AI/RAG, CI/test, SaaS, backups và restore. Tính **discovery coverage, registration coverage và joint readiness rate** bằng mẫu số có nguồn; báo **UNKNOWN/PENDING/STALE/UNREGISTERED** khi chưa quan sát, không tự cho “0” hay PASS. Evidence phải có provenance, policy/version, method, time, reviewer, limitations và quyền truy cập; chính inventory cũng là dữ liệu cần tối thiểu hóa và bảo vệ. Khi có unknown high-risk source, unowned restricted asset, unintended public path, unapproved processor hoặc deleted data reintroduced, phải **triage và chặn release theo policy**, không để tỷ lệ trung bình che sự cố. Duy trì inventory sau launch qua schema/processor/region changes, synthetic canaries, runtime reconciliation và kiểm soát bản sao. Một inventory thực sự hữu ích là inventory giúp **tìm, hiểu, bảo vệ, hạn chế, xóa và kiểm toán dữ liệu theo đúng mục đích trong suốt vòng đời**.
