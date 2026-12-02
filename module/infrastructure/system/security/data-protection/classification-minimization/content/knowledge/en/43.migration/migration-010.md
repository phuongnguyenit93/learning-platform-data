# Delete legacy source — Xóa nguồn dữ liệu cũ an toàn sau migration và cutover

## 1. Delete legacy source là gì và vì sao không chỉ là lệnh DELETE?

**Delete legacy source** là giai đoạn quản trị và kỹ thuật nhằm **ngừng sử dụng, cô lập, xử lý theo retention và xác minh việc loại bỏ nguồn dữ liệu cũ** sau khi dữ liệu và các chức năng đã được chuyển sang kiến trúc mới một cách được phê duyệt. Mục tiêu không phải “xóa càng nhanh càng tốt”, mà là **không giữ bản sao không còn cần thiết**, không tạo rủi ro truy cập trái phép, không hồi sinh dữ liệu đã xóa và không phá vỡ nghĩa vụ pháp lý, kiểm toán hoặc khả năng phục hồi.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, nhiệm vụ này là phép thử tổng hợp của **data inventory, classification, processing purpose, label propagation, masking, access minimization, retention, deletion, backups, logs, test data và data-copy lifecycle**. Một migration thành công về chức năng vẫn có thể thất bại về bảo vệ dữ liệu nếu database cũ còn mở quyền, dashboard cũ đọc raw PII hoặc bản sao QA từ nguồn cũ được giữ vô hạn.

~~~text
Legacy system ── migration ──> New system of record
      │                          │
      ├─ backups                  ├─ authorized services
      ├─ CDC / streams             ├─ approved replicas/backups
      ├─ BI extracts               └─ deletion/retention controls
      ├─ test/staging clones
      ├─ vendor exports
      └─ debug logs / caches

Delete legacy source?
  Not before: data correctness + dependency cutoff + hold/retention review
  Not equal: "stop writing" or "remove from application config"
  Requires: scoped plan + evidence + approved disposal + verification
~~~

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **read-only freeze**, **cutover**, **decommission**, **logical delete**, **physical deletion**, **crypto-erasure**, **archive** và **retention hold**.
2. Lập inventory nguồn legacy, dependencies, data categories, tenants và copies.
3. Thiết kế **deletion readiness gates** dựa trên migration verification và business ownership.
4. Xác định đúng hệ thống nào là source of truth sau cutover, xử lý CDC/dual-write và replay.
5. Tạo kế hoạch xử lý nguồn cũ tương ứng classification, purpose, legal/records retention và recovery requirements.
6. Phân biệt xóa một dataset, một tenant, một subject và toàn bộ legacy platform.
7. Tạo workflow phê duyệt và thực thi theo lô, có safeguards và bằng chứng.
8. Xác minh xóa qua DB/object storage/cloud/SaaS theo semantics của từng provider.
9. Quản lý backups, point-in-time restore, immutable archives, downstream vendors và copies chưa xác minh.
10. Ngăn data resurrection trong restore, rollback và các pipeline import cũ.
11. Đo decommission progress bằng metrics có scope và coverage.
12. Thiết kế testing, incident/runbook và case study migration nhiều tenants.

### 1.2. Bốn câu hỏi quyết định

Trước khi xóa bất cứ thứ gì, trả lời được:

- **Xóa cái gì?** Source resource/dataset/version/tenant/field/subject nào và ở môi trường nào?
- **Tại sao được xóa?** Mục đích đã kết thúc? Target đã thay thế? Retention đủ điều kiện? Có hold hoặc ngoại lệ nào?
- **Có thể xóa lúc này không?** Data completeness/quality, downstream dependencies, cutover và recovery plan đã được kiểm chứng chưa?
- **Làm sao biết đã xóa?** Provider receipts, application-level checks, versions/replicas, retries và copy registry hỗ trợ kết luận nào?

### 1.3. Xóa ít dữ liệu không đồng nghĩa với xóa đúng

Nếu legacy database còn giữ 1% records theo hold hợp lệ, **không nên ghi tất cả đã xóa**. Nếu xóa toàn bộ dataset làm mất bằng chứng kiểm toán bắt buộc hoặc làm hỏng recovery, đó là sai. Ngược lại, giữ toàn bộ legacy database mở cho mọi support staff “để phòng khi cần” có thể vi phạm minimization và purpose limitation dù chưa có incident.

## 2. Phân biệt các trạng thái của legacy source

Một source có thể không phục vụ traffic nhưng vẫn đang lưu đầy đủ dữ liệu. Cần tách trạng thái vận hành, quyền truy cập, retention và deletion assurance.

| Trạng thái | Ý nghĩa | Dữ liệu còn? | Điều không được suy |
|---|---|---|---|
| `ACTIVE_WRITABLE` | Legacy nhận ghi và/hoặc đọc | Có | Không thể tự xóa |
| `READ_ONLY_FROZEN` | Không nhận ghi mới theo phạm vi | Có | Không đồng nghĩa cutover hoàn tất |
| `CUTOVER_COMPLETED` | Traffic chính chuyển tới target | Có thể | Không có nghĩa consumers cũ đã tắt |
| `RESTRICTED_FOR_VALIDATION` | Giới hạn quyền để đối soát | Có | Không phải bản đã xóa |
| `RETAINED_WITH_REASON` | Cần giữ theo policy/hold/DR | Có | Không được báo đã loại bỏ |
| `DECOMMISSION_APPROVED` | Đủ điều kiện bắt đầu quy trình | Có | Approval chưa là execution |
| `DELETION_REQUESTED` | Job/lệnh xử lý đã gửi | Có thể | Không phải completed |
| `PROVIDER_ACKNOWLEDGED` | Provider nhận/xử lý yêu cầu | Có thể | Không phải mọi bản vật lý đã mất |
| `LOGICALLY_UNAVAILABLE_VERIFIED` | Không còn phục vụ qua path kiểm | Có thể có versions | Không phải physical purge |
| `COPIES_RECONCILIATION_PENDING` | Còn backup/vendor/version scope | Có thể | Không claim zero copies |
| `VERIFIED_DISPOSED_FOR_SCOPE` | Đã có bằng chứng đúng target/scope | Theo contract | Không chứng minh toàn vũ trụ không còn data |
| `UNKNOWN` | Thiếu evidence/sensor | Không rõ | Không coi là deleted |

### 2.1. Decommission khác destruction

Decommission có thể gồm tắt endpoint, thu hồi IAM, giải phóng compute, ngừng billing hoặc chuyển sang archive restricted. Destruction hoặc disposal là hành động riêng theo medium/provider/retention. Một DB instance bị stopped có thể vẫn có storage volumes và snapshots.

### 2.2. Logical deletion khác physical removal

Một row bị soft delete, một object có delete marker hoặc một SaaS record nằm trong recycle bin có thể vẫn tồn tại. Thời hạn provider purge, backup immutability và khả năng restore phụ thuộc công nghệ. Cần định nghĩa chính xác **scope verified**: application visibility, object versions, backups hay cryptographic keys.

### 2.3. Delete đúng không luôn là xóa toàn bộ

Một shared database chứa tenants A/B có thể phải giữ B theo contract trong khi A đã di chuyển xong. Có thể cần xóa/chuyển một schema, partition hoặc tập rows đã review, không drop cả cluster.

### 2.4. Retention exception không phải miễn kiểm soát

Nguồn cũ được giữ theo legal hold/records obligation vẫn cần **least privilege, audit, encryption, review date và access isolation**. Nhãn “archive” không cấp phép dùng dữ liệu đó cho analytics/AI hay QA ngoài mục đích.

## 3. Ranh giới giữa migration success và deletion readiness

### 3.1. Migration success có nhiều tầng

Một ứng dụng mới nhận được login và trả HTTP 200 chưa chứng minh mọi records, constraints, business rules, downstream integrations và dữ liệu bị hạn chế theo purpose đã chuyển đúng.

| Tầng xác minh | Câu hỏi |
|---|---|
| Structural | Schema, fields, types, constraints, indexes có đúng? |
| Completeness | Dữ liệu bắt buộc có đủ theo source population đã xác định? |
| Accuracy | Giá trị/relationships có tương đương ở phạm vi được chuyển? |
| Authorization | Roles, tenants, row/field permissions đã áp đúng? |
| Semantics | Timezone, locale, null, soft-delete, state transitions đúng? |
| Retention | Age/holds/deletion policies được ánh xạ? |
| Integrations | Search, BI, events, vendor connectors, exports hoạt động? |
| Operations | Backup, restore, observability, incident response, SLO đạt? |
| Security/privacy | Masking, data minimization, logs, recipient rules đúng? |
| Audit/evidence | Migration decisions, versions, exceptions traceable? |

### 3.2. Deletion readiness là điều kiện nghiêm ngặt hơn “đã chạy ổn”

Một migration có thể đủ để **cutover** nhưng chưa đủ để **xóa nguồn cũ**. Ví dụ cần thêm thời gian kiểm đúng một kỳ đối soát tài chính, có legacy reports chưa chuyển hoặc giữ snapshot theo nghĩa vụ hợp lệ. Cần gate độc lập cho deletion.

### 3.3. Một quyết định điển hình

~~~text
Target serves application traffic: YES
Target contains all approved migrated tenant records: VERIFIED
Critical downstream consumers cut over: VERIFIED
Legacy writers/CDC replay disabled safely: VERIFIED
Source still needed for disputed financial records: YES (hold)
Decision: RESTRICT legacy source; retain scoped records/backup under hold.
Do not claim full legacy deletion.
~~~

### 3.4. Việc không chắc chắn phải có owner

Nếu một downstream report chưa xác minh hoặc một vendor chưa xác nhận dữ liệu đang đọc từ đâu, trạng thái là `BLOCKED_PENDING_EVIDENCE`. Không tự gán “không ai dùng nữa” chỉ vì service monitoring im lặng trong vài giờ.

## 4. Data inventory trước khi xóa nguồn cũ

### 4.1. Không chỉ liệt kê tables

Inventory cần bao gồm datasets, partitions, schemas, file shares, blob/object stores, caches, queues, snapshots, log stores, search indexes, BI extracts, local datasets, integration exports và vendor copies có lineage từ source legacy.

### 4.2. Metadata tối thiểu của một data asset

| Trường | Mục đích |
|---|---|
| `legacy_asset_ref` | Định danh ổn định tài sản cũ |
| `source_system_ref` | Hệ legacy/account/region |
| `target_asset_ref` | Mapping sang target |
| `tenant_scope_ref` | Những tenants có mặt |
| `classification` | Mức nhạy cảm thực tế |
| `data_categories` | Identity, contact, transactions, credentials |
| `purpose_ref` | Mục đích ban đầu và hiện tại |
| `retention_policy_ref` | Quy tắc giữ/xóa |
| `legal_hold_ref` | Trạng thái hold nếu có |
| `owner_ref` | Data/system owner chịu trách nhiệm |
| `downstream_consumers` | Apps/jobs/vendors/BI đang hoặc từng đọc |
| `copy_locations` | Nơi có versions/backup/derivatives |
| `migration_manifest_ref` | Cohort và schema mapping |
| `verification_state` | Evidence chất lượng transfer |
| `disposition_state` | Trạng thái xử lý cuối |
| `last_reconciled_at` | Độ mới inventory |
| `evidence_ref` | Bằng chứng metadata được bảo vệ |

### 4.3. Ví dụ bản ghi inventory

~~~yaml
legacy_asset:
  legacy_asset_ref: legacy/customer-profiles-v1
  source_system_ref: onprem-crm-db
  target_asset_ref: managed-crm/customer-profiles-v2
  tenant_scope_ref: TENANT-TEST-A
  classification: confidential
  data_categories:
    - customer_identity
    - personal_contact
    - support_preferences
  purpose_ref: customer-support-operations
  owner_ref: customer-data-owner
  retention_policy_ref: customer-profile-retention-v3
  legal_hold_ref: not_present_after_scoped_review
  migration_manifest_ref: protected/migration-manifests/42
  consumers:
    - support-service
    - approved-contact-sync
    - legacy-bi-batch
  copy_locations:
    - legacy-db-primary
    - legacy-db-read-replica
    - legacy-backup-chain
  verified_target_state: pending_final_reconciliation
  disposition_state: not_approved
  evidence_ref: protected/evidence/legacy-customer-profile
~~~

IDs trong ví dụ đều không chứa PII thật. Việc registry nói `legal_hold_ref: not_present_after_scoped_review` là **kết quả một bước review có thẩm quyền**, không phải mặc định nếu không tìm thấy hold.

### 4.4. Data lineage không chấm dứt ở target

Một legacy customer table có thể đã xuất CSV sang vendor năm trước, có search index riêng hoặc static QA copy. Xóa source không tự xóa những nơi này. Lập **copy graph** và xác định từng target nào thuộc scope disposal, target nào vẫn có purpose/retention hợp lệ.

## 5. Classification và policy propagation trong migration

### 5.1. Dữ liệu cũ có thể chưa được phân loại đúng

Legacy thường có free-text, attachment, extra columns hoặc “misc_blob” chứa PII/secret ngoài schema chính. Nếu chỉ dựa vào tên `legacy_users`, dễ bỏ sót credentials và identifiers. Trước decommission, cần rà classification theo content/provenance được phép và giới hạn chia sẻ evidence.

### 5.2. Không downgrade vì target đã được mask

Nếu dữ liệu được chuyển qua tokenization, pseudonymization hoặc coarse aggregation, đánh giá lại sensitivity và linkability. Target có thể không cần raw PII; source raw vẫn có risk cao hơn, nhưng không vì target nhìn ẩn tên mà coi mọi derivatives anonymous.

### 5.3. Xác minh label/retention mapping

| Source | Target | Điều phải xác minh |
|---|---|---|
| `Confidential` contact | Masked support view | Raw source không lọt qua alternative API |
| `Restricted` identity | Token vault | Mapping, token reversal permissions |
| Old retention date | Target lifecycle metadata | Không reset retention vô lý |
| Legal hold marker | New records/hold registry | Không bị bỏ qua khi migrate |
| Deleted subject tombstone | Target deletion ledger | Không hồi sinh row từ snapshots |
| Tenant label | Target row-level scope | Không cross-tenant |
| Raw payment history | Approved aggregate | Không giữ raw vì "report cần" |
| Vendor-provided private field | New integrations | Purpose/recipient contract rõ |

### 5.4. Data classification thay đổi trong migration

Nếu migration kéo dài, labels có thể được nâng mức trong lúc source still active. Giữ policy versions và watermark; re-evaluate dữ liệu đã copy trước đó. Đừng xóa nguồn khi target đang giữ nhãn lỗi rồi chỉ đến lúc production breach mới phát hiện.

### 5.5. Dạy cách xử lý unknown labels

Asset chưa phân loại không phải Public. Có thể bị giữ ở restricted inventory/quarantine cho tới review. Điều này có thể chặn deletion readiness nếu một retention obligation chưa xác định.

## 6. Processing purpose, lawful retention và data minimization

### 6.1. Vì sao nguồn cũ không được giữ vô hạn "để phòng khi cần"

Sau cutover, legacy system không còn phục vụ purpose cũ; giữ toàn bộ bản raw "để rollback vĩnh viễn" có thể tạo purpose creep và attack surface. Cần thời hạn rollback có phê duyệt, retention/hard-delete/hold decisions theo data category, và review các mục đích mới nếu muốn dùng source cho analytics/AI.

### 6.2. Không mọi trường dữ liệu phải được migrate

Nếu hệ target không cần trường CRM cũ chứa full government ID, organization có thể quyết định **không migrate trường đó**, hoặc xử lý tại source theo nghĩa vụ. Phải phân biệt:
- **Required migration set**: data cần cho approved target purpose.
- **Legally retained set**: data cần giữ theo record/hold rule dù không dùng sản phẩm.
- **Disposition-eligible set**: data không cần giữ sau policy review.
- **Unknown/unclassified set**: chưa đủ bằng chứng, cần review.

### 6.3. Retention không tự gia hạn sau copy

Một record thu từ năm 2020 không tự được giữ thêm nhiều năm vì được sao sang target năm 2026. Bài toán retention date dựa chính sách, mục đích và căn cứ, không chỉ `migrated_at`. Cần test trường hợp migration làm reset `created_at` gây overretention.

### 6.4. Purpose khác nhau ở các bản sao

| Copy | Purpose | Điều kiện xử lý |
|---|---|---|
| Legacy primary DB | Old operational source | Chấm dứt sau cutover khi đủ gate |
| New primary DB | Approved operations | Retain needed fields theo policy |
| Legacy backup | Recovery/hold | Có thể giữ ngắn hạn và hạn quyền |
| QA clone | Regression testing | Synthetic-first, TTL/approval |
| BI export | Reporting | Chỉ approved aggregates, expiry |
| Vendor copy | Contract delivery/support | Confirmation theo agreement |
| Migration evidence | Audit/integrity | Metadata minimization và retention |
| Incident forensic copy | Investigation/hold | Restricted scope và legal review |

### 6.5. Không đơn giản áp “xóa hết” khi có legal hold

Legal hold/records obligations có thể yêu cầu giữ subsets, records hoặc immutable backups. Không cần giữ toàn raw production DB với broad admin access nếu có một archival design được phê duyệt, nhưng việc di chuyển/thay thế hình thức giữ phải qua người có thẩm quyền và bảo toàn required integrity.

## 7. Dependency discovery: ai còn đọc hoặc ghi vào legacy?

### 7.1. Phụ thuộc thường bị bỏ quên

- Batch jobs chạy cuối tháng/quý.
- Read-only finance/BI dashboards.
- Embedded SQL trong cron/scripts.
- CDC connectors/queue bridges.
- ETL/ELT pipelines và data science notebooks.
- External vendor webhook/FTP exports.
- Legacy API route hoặc internal service fallback.
- Backup/restore automation.
- Authentication/user lookup caches.
- Report generators, billing and reconciliation flows.
- Search indexers và offline sync clients.
- QA pipelines còn lấy fixtures từ source.
- Incident investigation hoặc legal discovery paths.

### 7.2. Có traffic thấp không đồng nghĩa không còn dependency

Một job chỉ chạy một lần mỗi quý có thể không xuất hiện trong 7 ngày monitoring. Dùng owner interviews, code/config inventory được phê duyệt, scheduled-job manifests và access logs trên cửa sổ đủ phù hợp; không suy từ một dashboard "0 queries yesterday".

### 7.3. Phân loại dependency

| Trạng thái | Ý nghĩa |
|---|---|
| `MIGRATED_AND_VERIFIED` | Consumer đã đọc target, có tests |
| `DECOMMISSIONED_APPROVED` | Consumer không còn cần |
| `RETAINED_WITH_REASON` | Legacy path còn hợp lệ trong scope |
| `MIGRATION_PENDING` | Cần chuyển trước khi xóa |
| `UNKNOWN_OWNER` | Không biết ai sở hữu |
| `UNOBSERVABLE` | Không đủ logs/quyền để đo |
| `LEGACY_WRITE_ACTIVE` | Vẫn ghi vào nguồn |
| `INVALID_UNAUTHORIZED_USE` | Consumer phải bị restrict và xử lý |

### 7.4. Bằng chứng cho việc “không còn consumer”

Không có một bằng chứng duy nhất: cần đối soát service topology, IAM grants, DB query activity, job schedules, vendor integrations, network routes và owner signoffs. Sau cutover có thể **thu hẹp quyền** và quan sát errors từ old consumers trong một interval phê duyệt, nhưng không ngắt chức năng trọng yếu mà chưa có plan.

### 7.5. Không dùng full SQL logs chứa PII để rà consumers

Điều tra dependencies bằng query fingerprint, connection/service identity, database name, application name và bounded timestamps. Tránh bật logging raw bind parameters/request bodies và gửi chúng vào SIEM chỉ để tìm script còn truy cập legacy.

## 8. Cutover, dual-write và CDC: chặn đường hồi sinh dữ liệu

### 8.1. Cutover là chuyển source of truth

Khi target trở thành authoritative, quyết định rõ:
- Ai được ghi vào target.
- Legacy có còn readable trong validation period không.
- Đường dual-write còn tồn tại tới mốc nào.
- CDC hướng cũ→mới và mới→cũ sẽ kết thúc thế nào.
- Có write conflicts hoặc events in flight không.
- Các consumer được cập nhật endpoint/config/credentials chưa.
- Rollback policy cho phép quay lại cũ trong thời gian bao lâu.

### 8.2. Kiểm soát write freeze và watermark

~~~mermaid
sequenceDiagram
  participant W as Writers
  participant L as Legacy source
  participant C as CDC/ETL
  participant N as New target
  participant V as Validation
  W->>L: Old writes (pre-cutover)
  L-->>C: Change events
  C->>N: Replicate to checkpoint
  Note over L,N: Agree cutover watermark
  W->>N: New writes after cutover
  V->>L: Read-only scoped validation
  V->>N: Compare scoped state
  C-->>V: In-flight events drained/closed
  V-->>W: Cutover verified under policy
~~~

Đây là **mô hình logic**, không phải thao tác có thể chạy ngay: cách freeze/drain/replicate phụ thuộc database, transaction semantics và migration tooling. Không disable CDC trước khi xác minh checkpoints hoặc còn writers.

### 8.3. Dual-write có thể bị lỗi bất đối xứng

Nếu application ghi vào target thành công nhưng legacy fail, hoặc ngược lại, dữ liệu có thể phân kỳ. Cần xác định source of truth, reconciliation, retry/idempotency và orphan updates. Đừng quyết định xóa legacy chỉ dựa vào đếm rows bằng nhau một lần.

### 8.4. Replay từ nguồn cũ có thể phục hồi record đã xóa

CDC logs, Kafka retained events, dead-letter queues và snapshot restores có thể tái đưa subject đã deleted về target. Thiết kế **deletion tombstone/ledger, monotonic versioning, event watermark và restore gate**. Xóa legacy source cần phối hợp dừng/revoke các reimport paths chứ không chỉ drop bảng.

### 8.5. Backout window có hạn định

Rollback còn khả thi nếu nguồn cũ giữ đúng/đủ dữ liệu hoặc có approved restore point. Một khi có irreversible deletion, backout cần alternate recovery method đã review. Quyết định "go/no-go for irreversible disposal" tách biệt hoàn toàn với "go/no-go for production cutover".

## 9. Verification gate: chứng minh target đủ đúng trước khi disposal

### 9.1. Không dùng một phép đếm đơn giản làm bằng chứng duy nhất

`COUNT(*)` bằng nhau không chứng minh keys và values giống nhau; một tập thiếu 100 rows và thừa 100 rows khác vẫn có count bằng nhau. Hash toàn dataset có thể lệch do order/encoding/timestamp không thay đổi bản chất dữ liệu; hoặc hashing PII trực tiếp có thể tạo identifiers linkable trong logs. Dùng **typed comparisons, stable row identity, key coverage, invariants và exception logs được bảo vệ**.

### 9.2. Ma trận gate kiểm chứng

| Gate | Bằng chứng | Nếu không đạt |
|---|---|---|
| Scope approved | Source/tenant/category list đúng | Không xóa |
| Inventory complete | Known assets/copies và unknowns reviewed | Reconcile |
| Data transfer complete | Batch/CDC checkpoints, manifests | Drain/retry |
| Key coverage | Expected source keys mapped to target | Investigate |
| Value correctness | Approved field comparisons trên sample/full checks | Fix mapping |
| Constraints | FK, uniqueness, nullability, enums | Fix migration |
| Business workflows | Support, billing, analytics, auth | Migrate consumer |
| Security/privacy | Labels, RLS, masking, retention | Fix policy enforcement |
| Operational readiness | Backup/restore, monitoring, SLO | Delay disposal |
| Rollback disposition | Approved end of backout window | Hold until ready |
| Legal/records review | Holds, deletion eligibility, archived subsets | Retain appropriately |
| Downstream dependency | All critical consumers moved/retired | Delay |
| Owners/signoffs | Business, data, security, operations | Approval required |
| Evidence quality | Versioned scoped report and protected artifacts | Re-run |

### 9.3. Tính chất của một gate tốt

- **Có thể tái thực thi** trên cùng release/manifest.
- Có **denominator**: bao nhiêu records/assets/tenants cần kiểm.
- Có **failure threshold** căn cứ loại dữ liệu, không chọn ngẫu nhiên.
- Có **owner** xử lý exceptions và approval.
- Gắn **observation cutoff** để biết thời điểm.
- Không tạo thêm raw data copies để so sánh nếu có thể kiểm ở protected environment.

### 9.4. Một phương án đối soát mẫu

~~~text
Source population:
  dataset=legacy_orders
  tenant=A
  watermark=W42
  source schema version=v4
Target population:
  dataset=new_orders
  tenant=A
  target schema version=v2
Checks:
  required keys present and unique
  foreign-key relationships valid
  status distributions compatible
  amount totals per bounded date bucket reconcile
  deleted subject tombstones honored
  current authorization excludes tenant B
  batch/CDC checkpoint reaches W42
Decision:
  READY_FOR_POLICY_REVIEW only when required gates pass
~~~

### 9.5. Không đánh đồng deletion gate và pháp lý "right to erasure"

Hệ legacy có thể đủ điều kiện decommission nhưng một số records cần giữ theo contract/hold; hoặc có data subject deletion request riêng yêu cầu xử lý ở target và backups theo chính sách. Phải xác định hai workflow và recipients chứ không dùng toàn-system disposal để trả lời mọi quyền cá nhân.


## 10. Xác định phạm vi xóa: platform, dataset, tenant, field hay subject?

### 10.1. Một quyết định xóa luôn có grain

| Grain | Ví dụ | Kiểm tra bắt buộc |
|---|---|---|
| Whole legacy platform | CRM v1 được thay hoàn toàn | Mọi tenants, integrations, holds, DR |
| One database/schema | Schema `legacy_support` | Shared tables/functions/permissions |
| One dataset/collection | Archived customer contacts | Downstream joins/search/index |
| One tenant | Tenant A đã chuyển xong | No impact on tenant B/shared backups |
| One data category | Legacy government ID field | Applications/retention/indices |
| One subject | Approved user deletion | All identifiable copies under defined scope |
| One partition/cohort | Records trước cutoff | Date semantics, holds, FK dependencies |
| One copy/version | Export object V3, snapshot S42 | Other versions, replicas, link recipients |
| One external recipient | SaaS contact profiles at vendor X | Contract, subprocessors, receipt scope |

Không nói "đã xóa legacy source" nếu chỉ xóa một bảng và database instance/volumes còn chứa các dữ liệu khác. Ngược lại, không drop toàn database khi scope được phép chỉ gồm tenant A.

### 10.2. Multi-tenant dữ liệu thường không thể xóa bằng DROP

Một bảng `orders` chứa nhiều tenants; các khóa có thể trùng giữa tenants trong hệ cũ. Chỉ xóa tập A cần:
- Tenant identity từ nguồn đáng tin.
- Join keys có tenant scope.
- Foreign keys/cascade side effects được review.
- Batch manifest đã approve theo tenant.
- Shared records xử lý theo quyền sở hữu/mục đích.
- Backup/restore có deletion barrier theo tenant.
- Tests chứng minh B không bị ảnh hưởng.

### 10.3. Deleted subject và retained legal records có thể giao nhau

Một người yêu cầu xóa dữ liệu cá nhân có thể vẫn liên quan invoices mà law/contract yêu cầu giữ. Bài toán gồm **data category–purpose–obligation**; không đơn giản xóa mọi row có subject ID hoặc giữ mọi dữ liệu liên quan. Cần authorized privacy/records review.

### 10.4. Một resource chứa cả data được giữ và data được xóa

Nếu một snapshot chứa cả records hết hạn và records phải hold, không thể purge vật lý cả snapshot mà không làm mất dữ liệu cần giữ. Có thể restrict, rebuild approved archival copy hoặc chờ retention period, tùy khả năng provider và nghĩa vụ. **Decommission service account/access** vẫn có thể hoàn tất trước khi mọi physical copy được xóa.

### 10.5. Scope manifest là nền tảng thực thi

~~~yaml
legacy_disposition_scope:
  scope_ref: SCOPE-LEGACY-TEST-42
  source_system_ref: legacy-crm-v1
  target_system_ref: new-crm-v2
  environment: isolated-test
  unit: tenant_dataset
  tenant_scope_ref: TENANT-TEST-A
  asset_refs:
    - legacy/customers
    - legacy/contact-preferences
  excluded_assets:
    - legacy/finance-held-records
  source_snapshot_ref: protected/snapshots/legacy-at-watermark-42
  cutover_watermark_ref: W42
  delete_eligibility_policy_ref: retention/legacy-source-v3
  approval_state: pending
  raw_records_in_manifest: false
~~~

Manifest phải **bất biến hoặc versioned** sau approval. Nếu danh sách files/tables/tenants thay đổi, phải re-evaluate và có approval lại; không tự gộp "mọi thứ trong bucket" khi manifest ban đầu chỉ chứa prefix cụ thể.

## 11. Quy trình theo giai đoạn: Restrict → Verify → Dispose → Reconcile

### 11.1. Không bắt đầu bằng lệnh xóa

~~~mermaid
flowchart TD
  A["Legacy asset inventory and ownership"] --> B["Target correctness / CDC / consumers verified"]
  B --> C["Retention, legal hold and exception review"]
  C --> D{"Disposition approved?"}
  D -->|"No or unknown"| E["Restrict and retain with owner / review date"]
  D -->|"Yes"| F["Freeze scope manifest, cutoff and execution plan"]
  F --> G["Disable obsolete access, writers and transfers"]
  G --> H["Guarded scoped disposal"]
  H --> I["Verify target absence for declared semantics"]
  I --> J["Reconcile replicas, versions, backups, vendors"]
  J --> K{"All required evidence complete?"}
  K -->|"No"| L["Partial / pending, owner and next action"]
  K -->|"Yes"| M["Verified disposed for scoped target"]
  L --> J
~~~

### 11.2. Phase 0 — Inventory và xác lập authority

Phân loại assets/copies, xác định owner, business criticality, data protection obligations và dependency maps. Ghi unknowns. Nếu không biết ai có quyền phê duyệt hoặc còn legacy writer, **không đi tiếp tới irreversible deletion**.

### 11.3. Phase 1 — Cutover/correctness gates

Chứng minh target đủ và đúng theo contract; đóng/redirect consumers, xác minh CDC watermarks và retention policy migration. Đưa các exceptions vào backlog với owner; không ghi pass chỉ vì unit tests hay website hoạt động.

### 11.4. Phase 2 — Restrict source

Sau authorized cutover, chuyển legacy sang read-only hoặc giảm IAM/network access theo deployment architecture; ngăn new writes, unapproved exports và new QA clones. Nếu có law/DR hold, giữ source/copy dưới restricted controls. Không ngắt một read path quan trọng khi không có migration evidence.

### 11.5. Phase 3 — Approved disposition

Áp dụng scoped deletion/archive/destruction theo manifest, provider semantics, review of holds và change-management. Cần dry-run, bounded batches, idempotency, stop conditions và fail-closed nếu scope mismatch.

### 11.6. Phase 4 — Verification

Sau mỗi batch, xác minh target resources/rows theo allowed read/query paths và provider operations. Nếu kết quả không thể xác minh vì IAM/timeout, trạng thái là **unknown/pending**, không đánh dấu completed.

### 11.7. Phase 5 — Copies và dependencies closure

Kiểm replicas, object versions, backups, search indexes, caches, queues, data pipelines, vendors và external recipients theo declared scope. Chặn re-import/replay. Có thể đóng từng workstream và còn `PENDING_VENDOR_BACKUP_EXPIRY` cho phần ngoài kiểm soát, với statement chính xác.

### 11.8. Rollback sau một hành động không thể đảo ngược

Nếu destructive deletion đã hoàn tất, rollback "bật lại legacy instance" có thể không còn khả thi. Mọi backout strategy phải được xác định **trước irreversible step**, có testing của approved recovery plan; không tạo "temporary full raw dump" thiếu quyền để phòng hờ.

## 12. Approval workflow, separation of duties và risk acceptance

### 12.1. Ai cần có mặt?

| Role | Quyết định hoặc trách nhiệm |
|---|---|
| Migration technical owner | Verifies target, cutover, dependencies and plan |
| Data owner/steward | Determines data scope and approved purpose |
| Privacy/records/legal | Retention, subject requests, holds, notice obligations |
| Security/IAM | Access, secrets, evidence and risk/incident review |
| Platform/DBA/SRE | Execution mechanics, backup/restore dependencies |
| Business/operations | Critical workflow validation and signoff |
| Vendor management | External recipient copies/contract confirmation |
| Independent reviewer | Confirms manifest/target not self-approved blindly |
| Incident manager | Response if deletion damages services or exposes data |

### 12.2. Không để một người tự phê duyệt tất cả

Người có quyền database admin không tự được quyết định xóa dữ liệu theo pháp lý; người chủ trì business không tự xác nhận SQL/data correctness nếu không có evidence. Với high-risk/irreversible operations, cần approval separation phù hợp tổ chức và IAM least privilege.

### 12.3. Approval có phạm vi và thời hạn

Một approval cho `legacy-crm-v1/TENANT-A` không cho phép `DROP DATABASE entire_legacy_cluster`. Nếu migration scope thay đổi, backup hold mới phát sinh hoặc cutover bị rollback, approval phải được review; không giữ một "approval vĩnh viễn".

### 12.4. Policy as code minh họa

~~~yaml
legacy_source_deletion_policy:
  policy_id: delete-legacy-source
  version: 2026-11-30-v1
  owner: data-governance-and-platform
  default_decision: block_irreversible_disposal_until_verified

  readiness:
    source_and_target_inventory: required
    classification_and_purpose_mapping: required
    tenant_scope_and_asset_manifest: required
    target_data_correctness: required
    critical_consumer_cutover: required
    cdc_watermark_and_replay_plan: required
    current_retention_and_hold_review: required
    rollback_dependency_review: required
    backup_and_vendor_copy_inventory: required
    unknown_critical_dependency: block

  approvals:
    data_owner: required
    migration_owner: required
    platform_operator: required
    security_and_privacy_if_sensitive: required
    independent_high_risk_review: required
    approved_manifest_version: immutable
    expiry_and_change_revalidation: required

  execution:
    environment_identity: verified
    dry_run_and_protected_plan: required
    bounded_scope: required
    destructive_wildcard_without_manifest: prohibited
    cross_tenant_delete_without_review: prohibited
    legal_hold_override: prohibited
    raw_sensitive_values_in_job_logs: prohibited
    idempotent_retry_and_failure_stop: required

  evidence:
    source_and_target_versions: required
    pre_cutover_and_disposition_cutoffs: required
    provider_operation_receipts: required
    logical_access_verification: required
    copy_and_version_reconciliation: required
    unknown_scope_reported_separately: true

  lifecycle:
    hold_retention_requires_restricted_access: true
    deletion_requested_not_verified: true
    restore_and_reimport_barriers: required
    vendor_downstream_scope_may_be_unknown: true
    final_statement_is_scoped: true
~~~

Đây là **DSL để thiết kế policy**, không phải một công cụ tự động xóa. Phải kết nối với source/target inventory và authorization service được phê duyệt trước khi enforce.

### 12.5. Approval cho archival retention là quyết định tích cực

Nếu cần giữ legacy backup theo hold, phải có owner, scope, classification, expiration/review trigger, access list và restore permission. Không coi giữ nguyên quyền root/source production là mặc định khi đang chờ xóa.

## 13. Database deletion: ví dụ SQL an toàn trong môi trường giả lập

### 13.1. Chỉ dùng dữ liệu tổng hợp

Các đoạn SQL dưới đây giải thích **scope verification và transaction safety** trong database kiểm thử, không phải câu lệnh chạy trên production. Triển khai thật cần migration execution plan, approved manifest, provider-specific privileges, triggers/FKs, rollback và backup policies đã review.

### 13.2. Tạo bảng test có tenant rõ

~~~sql
-- PostgreSQL, isolated test schema only.
CREATE TEMP TABLE legacy_customer_test (
  tenant_ref text NOT NULL,
  customer_ref text NOT NULL,
  contact_email text,
  migration_state text NOT NULL,
  legal_hold boolean NOT NULL DEFAULT false,
  PRIMARY KEY (tenant_ref, customer_ref)
);

INSERT INTO legacy_customer_test
  (tenant_ref, customer_ref, contact_email, migration_state, legal_hold)
VALUES
  ('TENANT-TEST-A', 'CUST-A1',
   'sample.a1@example.invalid', 'verified', false),
  ('TENANT-TEST-A', 'CUST-A2',
   'sample.a2@example.invalid', 'verified', true),
  ('TENANT-TEST-B', 'CUST-B1',
   'sample.b1@example.invalid', 'verified', false);
~~~

### 13.3. Dry-run với điều kiện scope rõ

~~~sql
-- Chỉ quan sát số lượng và trạng thái trong TEMP table.
SELECT
  tenant_ref, migration_state, legal_hold, COUNT(*) AS row_count
FROM legacy_customer_test
GROUP BY tenant_ref, migration_state, legal_hold
ORDER BY tenant_ref, migration_state, legal_hold;
~~~

Ở bảng test, một dòng A1 có thể eligible, A2 có hold, B1 ngoài scope. Không suy trong production rằng cờ `legal_hold=false` có thể là nguồn duy nhất: hold có thể tồn tại ở legal/records system ngoài DB.

### 13.4. Demo transaction không phá dataset ngoài scope

~~~sql
-- TEST ONLY: transaction rolled back intentionally.
BEGIN;

DELETE FROM legacy_customer_test
WHERE tenant_ref = 'TENANT-TEST-A'
  AND migration_state = 'verified'
  AND legal_hold = false
RETURNING tenant_ref, customer_ref;

SELECT tenant_ref, COUNT(*) AS remaining
FROM legacy_customer_test
GROUP BY tenant_ref
ORDER BY tenant_ref;

ROLLBACK;
~~~

Đoạn này cố ý dùng `ROLLBACK`, không phải hướng dẫn production cleanup. Trong thực tế, dùng approved list of primary keys/manifest, lock/consistency semantics, batch limits, after-delete verification, FKs, triggers, WAL/replica/backup behavior và safeguards về transaction scope. **Không chạy DELETE/DROP trên DB thật chỉ vì query dry-run có count đúng.**

### 13.5. Deleting rows không xóa bản sao trong transaction log

Row-level delete có thể tiếp tục tồn tại trong WAL, backups, replicas hoặc snapshots theo technology. Việc claim "physical erased" phải tuân provider lifecycle hoặc verified crypto-erasure ở scope phù hợp; SQL không cho phép khẳng định mọi physical bytes biến mất ngay.

### 13.6. Khi nào cần drop schema/database?

Chỉ sau khi toàn schema/database được phê duyệt disposal, không có tenant/hold/shared data cần giữ, dependencies và recovery được review. Một `DROP DATABASE` minh họa sẽ dễ gây hành động nguy hiểm ngoài sandbox, nên tài liệu **không cung cấp lệnh phá hủy nguyên DB production**. Thay bằng change plan và provider operation runbook đã approve.

## 14. Object storage, file shares và versions trong nguồn cũ

### 14.1. Một object key có thể có nhiều versions

Object storage versioning có current version, noncurrent versions, delete markers và replication. Xóa current key có thể chỉ làm nó không visible qua GET mặc định. Muốn kết luận xử lý hết các retained versions thuộc scope, phải kiểm provider-specific version listing/lifecycle/holds.

### 14.2. Prefix có thể chứa assets ngoài manifest

Một thư mục `legacy/exports/` có thể chứa exports của nhiều tenants, logs hoặc forensic evidence. **Delete prefix recursively** mà không có allowlist of exact object IDs/versions, owner review và dry-run là nguy hiểm. Tránh dùng wildcard destructive trong tài liệu thực hành cho người học.

### 14.3. Sharing links khác copies

Revoke public link giảm exposure, không xóa file đã tải về hoặc CDN/recipient copies. File không còn accessible qua link không bảo đảm storage copy bị dispose; cần distinction giữa effective access và data retention.

### 14.4. Provider lifecycle có eventual consistency và hold

Một API trả 204 hoặc 202 có thể không xác nhận physical version purge, tùy semantics. Object lock, immutable retention và legal hold có thể ngăn xóa; ghi `RETAINED_WITH_REASON` hoặc `PENDING_POLICY_RELEASE`, không lén bypass.

### 14.5. Verification manifest theo object/version

~~~yaml
legacy_object_disposition:
  operation_ref: OP-TEST-OBJECT-42
  environment: isolated-test
  approved_manifest_ref: protected/disposition-manifests/v3
  scope:
    storage_ref: test-bucket-opaque
    object_refs:
      - object-opaque-A-version-1
      - object-opaque-A-version-2
    tenant_ref: TENANT-TEST-A
  excluded:
    - object-opaque-B
  preconditions:
    exact_version_inventory: verified
    retention_lock_review: complete
    no_unapproved_public_links: verified
  deletion:
    state: not_executed
    provider_receipt_ref: null
  verification:
    current_read_path: pending
    noncurrent_versions: pending
    replica_targets: pending
    external_download_copies: unknown
~~~

### 14.6. Không dùng bucket inventory làm chứng cứ của vendor copies

Một file đã được gửi tới third party có thể tồn tại ngoài account nguồn. Cần recipient acknowledgments, contract-defined deletion process và follow-up; cloud object listing chỉ chứng minh điều nằm trong phạm vi account đó.

## 15. Backups, snapshots, PITR và recovery windows

### 15.1. Vì sao backup thường là trở ngại lớn nhất

Legacy backups có thể tự động, incremental, immutable, replicated tới region khác hoặc theo retention hold. Một lần xóa source DB không tự xóa restore points; ngược lại xóa backups quá sớm có thể khiến migration không có recovery fallback.

### 15.2. Tách các loại asset

| Asset | Mục đích | Quy tắc quyết định |
|---|---|---|
| Primary legacy database | Operational source cũ | Disposal khi đủ gate |
| Read replica | Scaling/HA | Retire khi không còn consumer/DR need |
| Manual snapshot | Point-in-time restore | Xem retention/hold/version |
| PITR WAL/log chain | Recovery timeline | Không coi từng phút là full copy |
| Archived backup | Records/DR/forensic | Restrict và review expiry |
| Restored QA clone | Temporary testing | Synthetic-first/TTL/deletion |
| Copy in another region | DR or data transfer | Transfer contract/retention scope |
| Provider-managed backup | Service lifecycle | Verify declared provider semantics |
| Encrypted volume | Storage target | Key and replica scope review |

### 15.3. Rollback và backup retention là hai nhu cầu khác nhau

Một rollback window của application có thể kết thúc sớm hơn regulatory/DR backup retention. Không làm trống backup vault chỉ vì không còn kế hoạch quay lại legacy application. Ngược lại, nếu không có nghĩa vụ giữ backup cũ, cần dispose theo policy thay vì giữ mãi "để dự phòng".

### 15.4. Crypto-erasure không tự là công thức vạn năng

Vô hiệu hóa key, xóa KMS alias hoặc disable CMK không đồng nghĩa cryptographic erasure đã được chứng minh: có thể có key backups, old key versions, plaintext export, shared keys hoặc cached decrypted copies. Nếu dùng crypto-erasure, cần **scope độc lập của key, key destruction assurance, dependencies và evidence**, không tự xóa shared key chứa legal-held data.

### 15.5. Restore test phải có deletion ledger và current controls

~~~text
Test restore of approved old backup into isolated environment
  -> quarantine restored instance
  -> apply current access and classification policy
  -> reconcile approved subject deletion ledger
  -> prevent old CDC/event replay from resurrecting records
  -> validate tenant isolation and masking
  -> only then expose any allowed service to test consumers
~~~

Việc xóa legacy source có thể làm mọi test restore sau đó chuyển qua target backups, nhưng những historical snapshots còn giữ cần cùng restore gate.

### 15.6. Bằng chứng "backup không còn" cần giới hạn

Nếu provider xác nhận backup job removed nhưng old immutable restore points tồn tại đến expiry, không ghi `ALL_BACKUPS_PURGED`. Có thể ghi `NO_NEW_LEGACY_BACKUPS` và `OLD_RESTORE_POINTS_RETAINED_TO_POLICY_EXPIRY`; đó là hai kết luận khác nhau.

## 16. Third-party systems, SaaS và external processors

### 16.1. Dữ liệu legacy đã thoát khỏi hệ gốc

Legacy CRM có thể sync contacts sang marketing SaaS, helpdesk, analytics, support vendor hoặc partner FTP. Những recipients có database/caches/backups riêng; việc xóa local source không tự thu hồi tất cả copies.

### 16.2. Recipient inventory tối thiểu

| Field | Mục đích |
|---|---|
| `recipient_ref` | Vendor/workload identified |
| `data_categories` | Đã nhận những fields nào |
| `source_lineage_ref` | Legacy dataset nào |
| `purpose_and_contract_ref` | Căn cứ xử lý và retention |
| `transfer_method` | API, export, connector, file delivery |
| `last_sync_at` | Lần đồng bộ cuối |
| `subprocessor_scope` | Known/unknown downstreams |
| `deletion_request_ref` | Workflow xử lý |
| `recipient_ack_ref` | Receipt provider |
| `backup_exception_ref` | Retained historical backup |
| `verification_state` | Partial/complete within declared scope |
| `owner_and_followup` | Người chịu trách nhiệm |

### 16.3. Disable connector trước khi dispose local source

Nếu connector đang đồng bộ hai chiều, xóa source có thể khiến hệ khác tái đổ dữ liệu về nguồn hoặc target, hoặc hiểu missing records thành yêu cầu xóa không chủ định. Cần stop/redirect connector theo documented semantics và verify last sync/reconciliation.

### 16.4. Vendor deletion receipt không là physical proof tuyệt đối

Một SaaS có thể xác nhận active records deleted nhưng giữ backups một thời gian theo DPA. Hỏi rõ **scope, account, tenant, data category, downstream subprocessors, retention window và exceptions**. Không tạo false report "all physical copies gone" từ một email chung.

### 16.5. Khi downstream copies không thể kiểm trực tiếp

Ghi `KNOWN_RECIPIENT_WITH_UNVERIFIED_INTERNAL_REPLICAS`, contract obligations và next review. Không đặt unknown count = 0, không tự tạo số replicas suy đoán rồi trình bày như dữ kiện.

### 16.6. Một số records tại vendor vẫn có purpose hợp lệ

Nếu new CRM vẫn cần external logistics service, không nên ra lệnh xóa tất cả vendor shipment records chỉ vì legacy source bị decommission. Chuyển integration mapping sang target, giảm fields, áp retention/owner, xử lý duplicate customer copies theo purpose và hợp đồng.

## 17. Security controls khi nguồn legacy vào trạng thái chờ xóa

### 17.1. Legacy data còn lưu là attack surface

Một ứng dụng cũ có thể không còn nhận updates bảo mật, chứa obsolete credentials, IAM grants rộng và public endpoints không được giám sát. Trong thời gian retention/validation, áp **network segmentation, least privilege, read-only, secrets rotation, service disablement phù hợp và audit**.

### 17.2. Hạn quyền không phá evidence

Không khóa toàn bộ resource trước khi validation/records hold review nếu hệ đó còn cần kiểm chứng. Nhưng có thể chuyển từ broad admin/operational access sang restricted reviewer access có justification và logging tối thiểu.

### 17.3. Controls theo lớp

- IAM: disable legacy write roles/service accounts khi phù hợp.
- Network: private endpoints, deny unapproved egress/public links.
- Data: masking/column and row restrictions cho validation.
- Storage: encryption at rest and approved key management.
- Monitoring: legacy access attempts, unexpected writes, export activity.
- CI/CD: remove old connection strings/secrets after migration.
- Vendor: rotate/invalidate legacy API credentials and stop sync.
- Runtime: disable old scheduled jobs, APIs, cron and fallback routes.
- Backups: restricted restore rights and independent hold-aware retention.

### 17.4. Không ghi raw payload trong decommission logs

Một job "xóa 10 triệu customers" không cần log full records hoặc email addresses. Dùng manifest ID, scope/tenant opaque refs, row-count bands, policy version, status và protected evidence pointer. Một SQL debug statement chứa values có thể tạo bản sao PII mới trong SIEM.

### 17.5. Legacy API vô tình vẫn public

Sau cutover, DNS/old load balancer có thể còn hoạt động, serving data từ legacy DB dù UI chính đã chuyển. Test actual reachable endpoints/roles; không coi decommission complete nếu có alternative path trích dữ liệu cũ.

## 18. Audit evidence: chứng minh đã xử lý đúng scope

### 18.1. Một bản ghi deletion hoàn chỉnh gồm gì?

~~~yaml
legacy_disposition_evidence:
  execution_ref: DISP-TEST-42
  source_system_ref: legacy-crm-v1
  source_scope_ref: SCOPE-LEGACY-TEST-42
  manifest_version: v3
  target_verification_ref: protected/cutover-checks/42
  retention_review_ref: protected/records-review/42
  approval_refs:
    - protected/approvals/data-owner-42
    - protected/approvals/platform-owner-42
    - protected/approvals/security-review-42
  operation_state: provider_acknowledged
  source_access_state: restricted
  source_logical_visibility: pending_verification
  backup_reconciliation_state: retained_to_policy_expiry
  external_copy_scope: pending_vendor_receipt
  deletion_ledger_watermark_ref: DEL-W42
  occurred_at: 2026-11-30T08:00:00Z
  last_verified_at: 2026-11-30T08:05:00Z
  evidence_contains_raw_customer_values: false
  final_disposition_claim: not_yet_verified_for_all_scopes
~~~

### 18.2. Evidence không nên là bản sao raw source

Lưu 100.000 rows gốc trong ticket đính kèm để chứng minh "đã xóa" tự tạo một bản sao khác. Dùng protected metadata, scoped counts, provider receipts, approved sampling/aggregates và minimal fingerprints khi thích hợp. Nếu forensic evidence bắt buộc, giữ trong evidence vault với permissions và retention/hold riêng.

### 18.3. Cần phân biệt claim cấp provider và claim cấp tổ chức

Provider xác nhận "instance resource deleted" chỉ chứng minh một scope. Tổ chức còn phải đối chiếu vendor copies, local exports, logs, test snapshots và backups. Một report tốt có trạng thái per-target, không một checkbox chung "All erased" thiếu evidence.

### 18.4. Bằng chứng phải tái tạo được quyết định

Ghi **ai approve, theo policy/manifest version nào, source/target cutoffs, conditions, operation IDs và cách verify**. Không nhất thiết giữ SQL raw queries chứa PII; có thể lưu sanitized execution plan và parameterized manifest reference.

### 18.5. Sửa evidence phải có audit trail

Nếu một provider receipt sai, có thể cập nhật verification state với append-only correction/change reason. Không âm thầm ghi đè lịch sử từ `PENDING` sang `COMPLETE` khi chưa đủ chứng cứ.

## 19. Monitoring và các chỉ số decommission readiness

### 19.1. Đếm theo tài sản và trạng thái, không chỉ tổng bytes

| Metric | Ý nghĩa |
|---|---|
| `legacy_assets_in_scope` | Số assets dự kiến xử lý |
| `legacy_assets_cutover_verified` | Số assets đã đạt target cutover gates |
| `legacy_assets_disposition_eligible` | Số assets đã có policy/hold approval |
| `legacy_assets_retained_with_reason` | Số assets phải giữ hợp lệ |
| `legacy_assets_deletion_requested` | Các targets đã gửi lệnh nhưng chưa verify |
| `legacy_assets_verified_disposed` | Đã có evidence theo scope |
| `legacy_access_grants_remaining` | Quyền cũ chưa thu hồi |
| `legacy_writers_observed` | Writers/CDC còn active |
| `legacy_unmigrated_consumers` | Phụ thuộc chưa chuyển |
| `legacy_unknown_dependencies` | Gap kiểm kê |
| `legacy_backup_restore_points_retained` | Backup/vault targets giữ theo policy |
| `legacy_vendor_confirmations_pending` | Copies bên ngoài chưa xác minh |
| `legacy_restore_policy_violations` | Dữ liệu/ACL cũ được hồi sinh |
| `legacy_reconciliation_lag` | Độ trễ từ operation đến verify |
| `legacy_inventory_coverage` | Tỷ lệ known targets được kiểm |
| `legacy_disposition_failures` | Lỗi/cảnh báo xử lý |

### 19.2. Denominator là scope, không phải tất cả resources phát hiện được

\[
\operatorname{VerifiedDispositionRate}
=
\frac{\text{in-scope eligible targets verified disposed}}
{\text{in-scope eligible targets with an approved decision}}
\]

Đừng bỏ targets bị lỗi ra khỏi denominator để report đẹp. Nhưng cũng không coi backups đang hold là "failure"; báo riêng scope retained/excluded theo policy.

### 19.3. Partial coverage phải hiển thị

Ví dụ `known_targets=120`, `verified_targets=110`, `scan_success_targets=115`, `hold_targets=4`, `unknown_vendor_scope=1`. Không tuyên bố “100% dữ liệu cũ đã biến mất” khi còn vendor hoặc unknowns, dù 110 targets đã xử lý đúng.

### 19.4. Trend giảm resources có thể là sensor failure

Legacy cloud account mất read permission và inventory không thấy DB instances có thể khiến copy count giảm giả. Phải có scan health, last successful reconcile, API pagination, missing regions và error counts; không suy deletion success từ data collector offline.

### 19.5. Avoid sensitive metric labels

Prometheus labels không nên chứa `customer_email`, raw object key có PII, signed URL, account number hay high-cardinality `disposition_ref`. Sử dụng bounded labels theo environment, asset_class, classification_band, status, provider_class. Resource details thuộc protected registry.


## 20. Thiết kế deletion coordinator có gate và manifest bất biến

### 20.1. Không tự xóa chỉ vì thấy dữ liệu cũ

Một scheduler quét `created_at` và tự xóa resource không thể tự biết retention, legal hold, shared tenancy, migration lag hay vendor dependencies. **Deletion coordinator** phải kiểm approved scope, policy, target validation và provider state trước khi gọi destructive adapter. Không gộp discovery, phê duyệt và execution vào cùng một script có quyền root không kiểm soát.

~~~mermaid
flowchart TD
  A["Migration manifest + target verification"] --> E["Disposition gate"]
  B["Classification, purpose, retention, legal hold"] --> E
  C["Consumer/CDC/dual write inventory"] --> E
  D["Copies, backups and vendor scope"] --> E
  E --> F{"Approved exact scope?"}
  F -->|"No/unknown"| G["Restrict, retain or review"]
  F -->|"Yes"| H["Immutable scoped execution plan"]
  H --> I["Least-privilege deletion coordinator"]
  I --> J["Provider-specific DB/object/SaaS adapter"]
  J --> K["Receipt + independent verification"]
  K --> L["Copy graph and restore barrier"]
  L --> M["Scoped disposition report"]
  N["Incident stop switch"] --> I
~~~

### 20.2. Gating pseudocode

~~~text
function checkReadiness(request, trustedContext):
    verifyAuthorizedExecutionIdentity()
    assert request.environment == trustedContext.approvedEnvironment
    assert request.manifestVersion == approvedImmutableManifestVersion
    assert exactResourceIdsWithinApprovedScope(request)
    assert policyVersionCurrentForScope(request)

    if not targetMigrationGatesVerified(request.source, request.cutoff):
        return BLOCK("target verification incomplete")
    if criticalLegacyConsumersOrWritersStillActive(request):
        return BLOCK("legacy dependency still active")
    if cdcOrReplayBarrierIncomplete(request):
        return BLOCK("event/CDC checkpoint incomplete")
    if not recordsAndLegalHoldReviewComplete(request):
        return BLOCK("retention or hold unknown")
    if anyPartHasHold(request):
        return SPLIT_SCOPE_OR_RETAIN("held data")
    if rollbackRequiresLegacySource(request):
        return BLOCK("backout dependency still active")
    if not approvalsMatchExactManifestAndExpiry(request):
        return BLOCK("scope/approval mismatch")
    if criticalProviderInventoryIncomplete(request):
        return BLOCK_OR_REVIEW("inventory gap")
    return READY_FOR_SCOPED_DISPOSITION
~~~

`SPLIT_SCOPE_OR_RETAIN` bắt buộc đánh giá và phê duyệt manifest mới; không được tự xóa phần "trông có vẻ an toàn" với approval của scope cũ.

### 20.3. Execution và verification là hai hành động độc lập

~~~text
executeBatch(approvedBatch):
    assert readiness(approvedBatch) == READY_FOR_SCOPED_DISPOSITION
    assert identity.hasLeastPrivilegeForExactResources()
    assert resourceVersionsMatchExpected()
    recordMetadataOnlyAudit("started")
    receipt = provider.requestDisposition(exactResourceVersionIds)
    if receipt == accepted_or_pending:
        mark(DELETE_REQUESTED_OR_ACKNOWLEDGED)
        enqueueProviderSpecificVerification()
    else:
        mark(FAILED_NEEDS_TRIAGE)
        stopDependentBatches()

verifyBatch(approvedBatch):
    current = provider.inspectTargetAndRelevantVersions()
    if providerEvidenceSatisfiesDeclaredScope:
        mark(VERIFIED_FOR_PROVIDER_SCOPE)
    else if current.isUnknown:
        mark(PENDING_OR_UNKNOWN)
    else:
        mark(STILL_PRESENT_OR_RECREATED)
    reconcileBackupsReplicasVendorsAndReplayPaths()
~~~

Không có API `inspectTargetAndRelevantVersions()` chung cho mọi hệ; adapter phải xử lý semantics của DB/SaaS/object storage cụ thể. Một HTTP 404 do thiếu permission không chứng minh resource đã xóa.

### 20.4. Các stop conditions cần bắt buộc

- Thay đổi target identity/version sau khi manifest được ký.
- Hold/retention exception mới phát sinh.
- Source-target reconciliation sai ở batch hoặc tenant liên quan.
- CDC vẫn ghi, replay đang chạy hoặc một consumer quan trọng còn đọc legacy.
- Số asset cần xóa khác manifest approved.
- Provider API mất quyền, pagination thiếu hoặc kết quả không nhất quán.
- Cross-tenant effect trong test verification.
- Destructive privilege quá rộng so với exact resources.
- Audit/evidence store không hoạt động khi operation yêu cầu ghi dấu vết.

Bất kỳ stop condition nghiêm trọng phải **dừng những batch chưa chạy**, lập case và xử lý trước khi tiếp tục, không tự skip để đạt KPI.

## 21. SQL metadata model cho migration disposition

### 21.1. Lược đồ minh họa

~~~sql
-- PostgreSQL metadata schema cho môi trường học/isolated test.
CREATE TABLE migration_disposition_manifests (
  manifest_ref text PRIMARY KEY,
  source_ref text NOT NULL,
  target_ref text NOT NULL,
  tenant_scope_ref text,
  manifest_version text NOT NULL,
  policy_version text NOT NULL,
  source_cutoff_ref text NOT NULL,
  target_verification_ref text NOT NULL,
  approved_state text NOT NULL,
  approved_at timestamptz,
  expires_at timestamptz,
  immutable_digest_ref text NOT NULL
);

CREATE TABLE migration_disposition_targets (
  manifest_ref text NOT NULL
    REFERENCES migration_disposition_manifests(manifest_ref),
  resource_ref text NOT NULL,
  provider_ref text NOT NULL,
  source_asset_ref text NOT NULL,
  data_representation text NOT NULL,
  hold_state text NOT NULL,
  dependency_state text NOT NULL,
  planned_action text NOT NULL,
  execution_state text NOT NULL,
  provider_operation_ref text,
  last_verified_at timestamptz,
  protected_evidence_ref text,
  PRIMARY KEY (manifest_ref, resource_ref)
);

CREATE TABLE migration_disposition_history (
  transition_ref text PRIMARY KEY,
  manifest_ref text NOT NULL,
  resource_ref text NOT NULL,
  old_state text NOT NULL,
  new_state text NOT NULL,
  reason_code text NOT NULL,
  actor_ref text NOT NULL,
  policy_version text NOT NULL,
  occurred_at timestamptz NOT NULL,
  protected_evidence_ref text
);

CREATE TABLE migration_dependency_checks (
  manifest_ref text NOT NULL,
  consumer_ref text NOT NULL,
  dependency_kind text NOT NULL,
  check_state text NOT NULL,
  verified_at timestamptz,
  evidence_ref text,
  PRIMARY KEY (manifest_ref, consumer_ref, dependency_kind)
);
~~~

Schema chỉ minh họa cách lưu **metadata và trạng thái**; chưa phải migration script production. Cần RLS/authorization, transactional updates, indexing, audit immutability, protected identifiers, retention và constraint kiểm provider identities.

### 21.2. Truy vấn trạng thái

~~~sql
SELECT
  execution_state,
  COUNT(*) AS target_count
FROM migration_disposition_targets
WHERE manifest_ref = 'MANIFEST-TEST-42'
GROUP BY execution_state
ORDER BY execution_state;
~~~

Không gộp `DELETE_REQUESTED`, `PROVIDER_ACKNOWLEDGED` và `VERIFIED_FOR_SCOPE` thành một trạng thái "deleted". Nếu asset có object versions hoặc replicas, cần child resource scope để theo dõi riêng.

### 21.3. Kiểm blocking metadata

~~~sql
SELECT
  m.manifest_ref,
  m.approved_state,
  COUNT(t.resource_ref) AS target_count,
  COUNT(*) FILTER (
    WHERE t.hold_state <> 'reviewed_no_hold'
       OR t.dependency_state <> 'migrated_and_verified'
  ) AS review_required_count
FROM migration_disposition_manifests AS m
JOIN migration_disposition_targets AS t
  ON t.manifest_ref = m.manifest_ref
WHERE m.manifest_ref = 'MANIFEST-TEST-42'
GROUP BY m.manifest_ref, m.approved_state;
~~~

Kết quả `review_required_count=0` **không thay toàn bộ readiness engine**: vẫn cần approvals còn hiệu lực, target correctness, actual IAM, provider state, CDC watermark, rollback window và xử lý copies.

### 21.4. Tại sao distributed deletion không có một ROLLBACK chung?

Một DB transaction có thể rollback rows tại DB đó, nhưng không rollback xóa SaaS contact hoặc object version qua một lệnh SQL. Multi-provider workflow nên có **saga/process manager**, idempotency keys, checkpointed state và compensation chỉ khi hợp lệ; irreversible actions phải có preconditions mạnh hơn.

## 22. Các invariants bắt buộc giữ trong quá trình disposal

### 22.1. Bảo toàn dữ liệu nghiệp vụ theo migration contract

Không đòi target giữ **mọi raw field** từ source, vì minimization có thể cố tình bỏ trường. Nhưng dữ liệu cần cho approved purpose và retention phải đủ đúng.

~~~text
For every in-scope tenant / asset / cutoff:
  required identities and relationships mapped,
  required target business invariants hold,
  no critical unmigrated dependency remains,
  target authorization and retention are enforced,
  known exceptions are resolved or legitimately retained.
~~~

### 22.2. Không ảnh hưởng tenant ngoài scope

Xóa tenant A không được xóa records, shared backup eligibility, indexes, encryption keys hoặc service access của B. Đặc biệt kiểm SQL joins thiếu tenant predicate, cascade triggers, shared object prefixes và shared keys.

### 22.3. Không hồi sinh dữ liệu đã được xóa hợp lệ

Old CDC log, Kafka DLQ, nightly ETL, restore hoặc vendor sync không được ghi lại deleted subject vào target ngoài policy. Cần tombstone/deletion ledger, ordering/version rules và quarantine restore.

### 22.4. Không tạo bản sao mới ngoài mục đích

Không chép một full raw DB sang laptop/CI để "phòng trường hợp xóa nhầm". Recovery copies có nhu cầu thật phải có owner, purpose, classification, approval, access, retention và inventory.

### 22.5. Không ghi completed từ kết quả pending

HTTP 202, request queued, no response, untrusted 404 hoặc cloud listing trống khi thiếu quyền đều không là verified disposal. Bằng chứng phải phù hợp exact account, resource, version và provider semantics.

### 22.6. Không làm mất required audit/records

Operational data disposal phải tuân legal/records holds. Metadata evidence cũng có classification/retention; không giữ raw payload chỉ để chứng minh deletion.

### 22.7. Không bỏ lại đường truy cập legacy

Sau decommission, còn reachable old API, inactive admin credential, SQL replica, CI dump hoặc scheduled export có thể khiến dữ liệu tiếp tục bị chia sẻ. Target disposition phải gắn với access revocation/monitoring.

### 22.8. Không claim mọi copy đã biến mất

`0 active legacy DB instances` không phải bằng chứng `0 copies in all vendors/backups/downloads`. Reports phải ghi unknown/pending targets.

## 23. Idempotency, retry và race conditions

### 23.1. Resource identity không được dựa filename mutable

Nếu xóa object theo key `customers.csv`, một worker retry sau khi object key được reuse có thể xóa bản file mới hợp lệ. Dùng exact resource generation/version preconditions và protected manifest version. Dedupe job identity theo approved operation, không chỉ pathname.

### 23.2. Ma trận lỗi thường gặp

| Lỗi | Rủi ro | Phản ứng |
|---|---|---|
| Timeout sau delete | Không biết provider đã nhận chưa | Reconcile operation ID |
| HTTP 202 | Async pending | Chờ provider-specific verification |
| 404 từ thiếu quyền | False absence | Kiểm credential/account/version |
| Object recreated | Retry xóa nhầm version mới | Stop, review manifest |
| Concurrent workers | Double action/race | Lease/lock/idempotency |
| CDC replay | Old subject reappears | Tombstone/restore gate |
| Partial batch success | State mismatch | Per-target receipts |
| Rate limit 429 | Scan không đủ items | Backoff, coverage warning |
| IAM scope changed | Listing trả trống | Không coi deleted |
| New legal hold | Old approval invalid | Re-evaluate |
| Vendor receipt delayed | False closure | Pending follow-up |
| Old service account writes | State rediverges | Stop writes and reconcile |

### 23.3. Cập nhật state có audit

Một copy đã `VERIFIED_FOR_SCOPE` có thể bị recreated bởi restore. Registry cần state `RECREATED_NEEDS_REVIEW` và lịch sử đầy đủ, không từ chối ghi nhận vì case đã "closed".

### 23.4. Out-of-order callbacks

Nếu `delete_completed` webhook đến trước `delete_started`, correlate theo operation ID, resource identity và authoritative provider state. Không dùng last-message-wins hoặc nhận webhook giả làm bằng chứng xóa.

### 23.5. Stop switch

Có cơ chế dừng batch jobs, khóa quyền destructive trong thời gian điều tra, giữ original manifest và receipts, không tự chạy recovery dump lên target mới.

## 24. Rollback và điểm không thể đảo ngược

### 24.1. Hai loại rollback khác nhau

**Application rollback** là chuyển traffic trở lại legacy trong approved backout window nếu source còn đồng bộ và đủ. **Deletion rollback** là khôi phục dữ liệu sau destructive operation; điều này có thể không khả thi hoặc không còn được phép.

### 24.2. Cần đánh dấu rõ irreversible boundary

~~~text
1. Target functional verification        reversible
2. Writer freeze / CDC drain              reversible with coordination
3. Consumer route cutover                 reversible within approved window
4. Legacy access restriction              reversible with authority
5. Scoped destructive disposal            potentially irreversible
6. Backup/version expiry/key destruction  potentially irreversible
7. Final evidence and reporting           not a recovery mechanism
~~~

### 24.3. Recovery không được vô tình reintroduce dữ liệu cấm giữ

Nếu target bị lỗi sau khi source disposed, dùng approved target recovery copies và apply current deletion ledger/labels/ACL. Không phục hồi toàn production-like source vào dev không kiểm soát rồi giữ nó vì một bug.

### 24.4. Backup success cần restore test

Một green backup job không chứng minh restore integrity; cần isolated restore exercises, validation, tenant isolation, deletion gates và approved retention. Tạo backup mới "cho chắc" trước khi xóa cũng là một data copy phải quản trị.

### 24.5. Hạn chế key/shared dependency

Crypto-erasure chỉ có ý nghĩa khi key scope/versions/escrow, plaintext exports và holds được đánh giá; disable key alias không tự là bằng chứng physical erasure. Destroy shared key có thể phá retained records của tenant khác.

## 25. Incident response khi xảy ra rò rỉ hoặc xóa nhầm

### 25.1. Legacy decommission vẫn có security risk

Old endpoint, obsolete credentials, public snapshots, QA clones và vendor connectors có thể tiếp tục chuyển dữ liệu sau cutover. Đừng tắt monitoring quá sớm vì coi "hệ cũ đã ngừng hoạt động".

### 25.2. Khi nguồn cũ bị public

1. Verify asset, classification, tenant, effective access và timestamps.
2. Restrict current exposure theo approved authority, rotate secrets nếu cần.
3. Phân biệt public permission với download/delivery evidence.
4. Map copies: caches, exports, object versions, vendors, backups.
5. Giữ minimal protected evidence theo retention/hold.
6. Fix root cause: old API, stale role, webhook, CI artifact hoặc public link.
7. Reassess readiness gate và regression tests.
8. Báo đúng những scopes đã biết, unknowns và pending.

### 25.3. Khi xóa nhầm ngoài manifest

Dừng batch, xác định exact resource/version/tenant bị ảnh hưởng, gọi incident process, đánh giá permitted recovery. Không tự restore raw old snapshot đè lên target với new writes; phải bảo toàn current state và deletion ledger. Có thể có vấn đề availability, integrity và privacy cùng lúc.

### 25.4. Khi dữ liệu xuất hiện lại

Kiểm CDC, ETL, restore, vendor re-sync, object versions, caches và jobs còn chạy. Mark `RECREATED_OR_STILL_PRESENT`, không đóng sự cố vì provider từng gửi deletion receipt.

### 25.5. Đóng incident không tự đóng disposal lifecycle

Có thể đã revoke public access nhưng downloaded copies/vender backups chưa xác minh. Incident outcome và copy disposition là hai trạng thái độc lập.

## 26. Dashboard theo readiness, scope và bằng chứng

### 26.1. Những panel hữu ích

| Panel | Mục đích |
|---|---|
| In-scope legacy assets | Mẫu số asset cần xử lý |
| Cutover verified | Những asset đã đạt target gate |
| Critical consumers remaining | Legacy dependencies còn active |
| Writers/CDC checkpoints | Dòng ghi/replay còn hoạt động |
| Eligible / retained / blocked | Phân biệt disposition decisions |
| Requested / ack / verified | Mức độ xác minh |
| Sensitive copies by kind | Raw/derived/backup/vendor targets |
| Backup versions held | Nơi còn DR/records data |
| Vendor confirmations pending | Bên ngoài chưa đối soát |
| Unused legacy credentials | Rights chưa thu hồi |
| Inventory coverage and age | Chất lượng số liệu |
| Restore policy violations | Dữ liệu/ACL cũ tái xuất |
| Disposition failures and latency | Các jobs lỗi/treo |
| New target operational health | Không phá chức năng sau cutover |
| Audit evidence completeness | Manifest/approvals/receipts đủ hay chưa |

### 26.2. Prometheus metrics minh họa

~~~text
# Values synthetic; bounded labels only.
migration_legacy_assets_in_scope{asset_class="database"} 40
migration_legacy_targets_verified{asset_class="database"} 30
migration_legacy_targets_pending{asset_class="database"} 5
migration_legacy_targets_retained_with_reason{asset_class="backup"} 4
migration_legacy_targets_unknown{asset_class="vendor"} 1
migration_legacy_active_writers{system_class="crm"} 0
migration_legacy_unmigrated_consumers{system_class="bi"} 2
migration_legacy_scan_coverage_ratio{provider_class="object_storage"} 0.95
migration_legacy_operation_failures_total{provider_class="database"} 1
migration_legacy_last_scan_timestamp_seconds{provider_class="database"} 1796000000
~~~

Không đưa tên khách/email/raw object keys/signed URLs/opaque IDs cardinality cao vào metric labels. Một panel "0 writers" không chứng minh không có quarterly batch job hoặc offline writer ngoài coverage.

### 26.3. Đừng tối ưu % thành công bằng bỏ targets khó

Nếu 90% resources verified và 10% còn là public source Restricted, migration chưa thể gọi "an toàn 90%" theo risk. Dashboard cần critical blockers và trạng thái exception, không chỉ pie chart completion.

### 26.4. Độ mới và coverage là một phần KPI

Một cloud inventory connector mất quyền sẽ có count giảm giả. Báo last successful scan, unavailable accounts/regions, API pagination, clock skew và unknowns. Không tự coi empty listing là source deleted.

### 26.5. Các đơn vị không cộng được

Assets, rows, objects, versions, backups, recipients và subjects là những units khác nhau. `1000 rows deleted + 2 vendor copies confirmed` không thành "1002 deletions" có ý nghĩa.


## 27. Chiến lược kiểm thử: từ policy gate tới xác minh sau xóa

### 27.1. Không test destructive path trên production bằng dữ liệu thật

Dùng **isolated test databases, object storage sandbox, fake vendor endpoints, synthetic tenants và nonfunctional credentials**. Kịch bản xóa production cần review/change controls riêng, không phải phần của bài học. Một sandbox vẫn có data copies phải cleanup sau test.

### 27.2. Test pyramid

| Lớp | Mục tiêu | Không thể thay thế |
|---|---|---|
| Policy unit tests | Gate đúng theo retention/hold/cutover | Provider verification |
| Inventory/lineage tests | Asset, copy, consumer đầy đủ | Độ đúng dữ liệu target |
| Migration integration | Data, keys, constraints/meaning đúng | Authorization/hold |
| DB authorization tests | Tenant, role, source read restrictions | Object versions |
| CDC/replay tests | No stale writes/resurrection | Vendor backups |
| Deletion adapter sandbox | Exact resource/version semantics | Business signoffs |
| Restore test | Old snapshots áp current controls | External copies |
| Async failure tests | 202/404/timeout/retry/out-of-order | Actual legal approval |
| Evidence tests | Report đúng scope/cutoff/version | Thao tác xóa thực |
| Negative safety tests | Guard không thể bypass | Full unknown inventory |
| Incident tabletop | Owner/containment/escalation rõ | Automated controls |

### 27.3. Fixture tổng hợp nhiều tenant

~~~yaml
legacy_deletion_test_fixture:
  environment: isolated-test
  source_dataset_ref: TEST-LEGACY-CUSTOMERS
  target_dataset_ref: TEST-NEW-CUSTOMERS
  tenants:
    - ref: TENANT-TEST-A
      source_subjects:
        - ref: A-1
          migrated: verified
          legal_hold: false
        - ref: A-2
          migrated: verified
          legal_hold: true
      target_subjects: [A-1, A-2]
    - ref: TENANT-TEST-B
      source_subjects:
        - ref: B-1
          migrated: verified
          legal_hold: false
      target_subjects: [B-1]

  copies:
    - ref: TEST-PRIMARY
      kind: source_db
      observed: true
    - ref: TEST-REPLICA
      kind: read_replica
      observed: true
    - ref: TEST-BACKUP
      kind: legacy_backup
      hold: true
    - ref: TEST-QA-CLONE
      kind: temporary_test_dataset
      retention_expired: true
    - ref: TEST-VENDOR-COPY
      kind: third_party
      verification: unknown

  approved_deletion_scope:
    tenant_ref: TENANT-TEST-A
    eligible_subjects: [A-1]
    excluded_subjects: [A-2]
    never_touch_tenant: TENANT-TEST-B
  expected:
    A1_test_source_disposition_eligible: true
    A2_retained_due_to_hold: true
    B1_unaffected: true
    full_source_deleted_claim: false
    backup_still_counted: true
    vendor_confirmation_pending: true
    no_real_customer_records_used: true
~~~

### 27.4. Trước khi thực thi: test readiness

- Target data cần thiết đạt verification theo dataset/tenant/watermark.
- Legacy writer hoặc CDC còn active → deletion blocked.
- Một batch job hàng quý chưa được chuyển → blocked.
- Source asset thiếu classification/purpose/owner → review.
- Hold chưa tra cứu/không rõ → blocked.
- Manifest không có exact resource IDs → blocked.
- Approval sai tenant/version hoặc hết hạn → blocked.
- Provider inventory không đủ pagination/permission → unknown.
- Rollback đang cần legacy → blocked.
- Target restore chưa được test → gate theo recovery policy.

### 27.5. Trong lúc chạy: test phạm vi và race

- Test SQL scoped tenant A không tác động B.
- FK cascade không xóa shared records ngoài approved scope.
- Resource version đổi sau approval → stop.
- Two workers cùng request → idempotent.
- HTTP 202 → pending, không verified.
- Provider timeout → reconcile operation ID trước retry.
- Mock callback giả → rejected.
- Legal hold mới xuất hiện → re-evaluate.
- Batch partial success → chỉ mark exact targets đã xử lý.
- Secrets/PII không xuất hiện trong job logs, metrics hoặc evidence artifacts.

### 27.6. Sau khi xử lý: test verification

- Confirm application-visible resource absence under correct identity.
- Confirm old API route/service grants không còn serving data.
- Reconcile object versions/replicas trong provider scope.
- Check scheduled jobs, CDC replay, cache/search index không tái tạo data.
- Restore approved snapshot vào quarantine và áp deletion ledger.
- Vendor receipt ghi đúng account/tenant/data category, không overclaim backups.
- Hold-targets còn restricted và không bị delete.
- Report phân biệt requested/ack/verified/unknown.
- Cleanup synthetic test artifacts theo policy.
- Run regression tests cho target business and security workflows.

### 27.7. Property-based và mutation tests

~~~text
Property:
  Adding a hold or unverified critical dependency must not
  convert a blocked disposition into approved deletion.

Mutation 1:
  Remove tenant guard -> cross-tenant test fails.

Mutation 2:
  Treat HTTP 202 as verified -> evidence test fails.

Mutation 3:
  Ignore manifest version -> approval test fails.

Mutation 4:
  Ignore CDC replay barrier -> resurrection test fails.

Mutation 5:
  Ignore provider versions -> object-version test fails.
~~~

Các tests này dùng policy test harness, không đưa luật giả định chung thay chính sách đã được phê duyệt.

## 28. Ma trận kiểm thử chuyên sâu cho Delete legacy source

### 28.1. Migration completeness, data correctness và scope

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| Source/target row counts equal | Keys khác nhau | Reject nếu key coverage sai |
| Required field absent | Field phục vụ purpose chưa migrate | Block deletion |
| Intentionally omitted PII field | Target loại trường theo minimization | Accept nếu approved contract |
| Referential integrity mismatch | Order không gắn customer đúng | Block |
| Enum/status map error | `SHIPPED` thành `PENDING` | Block |
| Timestamp mapping error | UTC/local offset sai | Block |
| Unsupported encoding | Unicode bị cắt | Block or remediate |
| Missing tenant cohort | Target chỉ có A, source có B | Không xóa shared source |
| Duplicate target keys | Two source rows mapped one incorrectly | Block |
| Deleted subject in target | Tombstone chưa áp | Block/reconcile |
| Source label upgraded | New Restricted data category | Re-evaluate |
| Legacy retention date reset | New record created_at used | Fix policy |
| BI/finance aggregate mismatch | Totals không khớp contract | Investigate |
| Source/target mapping changed | Manifest version stale | Re-approve |
| Cutover watermark missing | CDC transfer uncertain | Block |
| CDC in-flight backlog | Event chưa apply | Drain/reconcile |
| Dual-write asymmetry | Source/target diverge | Block |
| Quarterly billing job | Consumer không xuất hiện tuần kiểm | Inventory job schedule |
| Raw export route still accessible | Old endpoint remains | Block/restrict |
| Unmapped vendor sync | SaaS connector still reads source | Block |
| No source owner | Nobody authorized disposition | Governance blocker |
| Role-based access differs | Support sees tenant B in target | Block security gate |
| Masking output mismatch | Legacy raw leaked through target API | Block |

### 28.2. Approval, legal hold và tenant isolation

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| Approved manifest A only | Delete request includes B | Reject |
| Manifest wildcard expansion | Includes unknown folder | Reject/review |
| Approval expired | Same resource later | Re-authorize |
| Wrong approver | Self-approval on critical scope | Reject |
| Legal hold present | A-2 retained | Exclude/restrict |
| Legal hold discovered late | Request already queued | Stop before irreversible execution |
| Hold source differs DB flag | Records system says hold | Treat as hold/review |
| Shared backup A/B | A deletion request | Do not purge shared B copy |
| Cross-tenant FK cascade | Deleting A affects B | Fail guard |
| Customer rights request | One subject in shared dataset | Execute scoped obligations, not whole DB |
| Secret key shared across tenants | Crypto-erasure proposed | Reject shared-key destruction |
| DR snapshot under policy | Old but needed recovery | Retain with reason |
| Unknown retention rule | No approved eligibility | Block |
| Source needed for rollback | Backout period active | Block irreversible delete |
| Incident evidence in source | Investigative hold | Restrict and review |
| Retained archive access | Broad admin users still enabled | Fail least-privilege gate |
| Legacy user membership removed | Actual role still inherits access | Detect residual |
| Approval object replaced | Same file name, different version | Reject |
| Wrong environment | Prod when manifest test | Reject |
| Disabled audit trail | Operation can't record required evidence | Block |
| Unauthorized webhook | Fake success receipt | Reject |

### 28.3. Provider behavior, distributed systems và retries

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| HTTP 202 Accepted | Async delete started | Pending |
| Timeout | May already be deleted | Check operation/resource, no blind retry |
| HTTP 404 with wrong IAM | Listing invisible | Unknown, not verified |
| Read path forbidden | No permission to inspect | Verification incomplete |
| Object delete marker | Old versions remain | Separate retained version status |
| Cross-region replica | Regional copy persists | Reconcile |
| Version key reused | New resource at same pathname | Stop/version guard |
| DB table dropped | WAL/backups still retain data | Scope-limited claim |
| SaaS active contact deleted | Backups retained | Partial verified by vendor |
| Delete job double delivery | Duplicate scheduler events | Idempotent |
| Event out of order | Delete complete arrives first | Correlate operation/version |
| Restore old backup | Deleted subject reappears | Quarantine/apply ledger |
| Kafka replay | Old event rebuilds profile | Block by version/tombstone |
| Search index stale | Deleted source still searchable | Fail consumer/cleanup gate |
| CDN cached response | Public old content persists | Access/retention review |
| Git repository history | Deleted HEAD file still in history | Copy inventory remains |
| CI temporary artifacts | Test export still downloadable | Cleanup review |
| Provider pagination truncated | Last page missing targets | Coverage failure |
| Scan rate limit | Partial inventory | Pending with freshness status |
| Scheduler auto-deletes by age | No manifest/hold | Safety test fails |
| Multiple batch partial success | 3 of 5 disposed | Per-target state |
| Cross-provider rollback | DB committed, SaaS pending | Saga state/reconcile |
| Deletion ledger absent | Restored copy serving raw | Stop/incident |
| Scanner changes labels | Classification inconsistent | Review before final |
| Decommissioned credential still works | Old API token active | Revoke/retest |

### 28.4. Evidence, privacy và reporting

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| Raw email in execution log | Example marker appears | Fail safe logging test |
| Signed URL in audit payload | Download capability leaked | Fail |
| Manifest contains full CSV | Raw evidence duplicated | Reject/minimize |
| Provider receipt mismatched asset | Wrong operation ID | Not verified |
| Missing data cutoff | Report cannot reproduce | Mark invalid |
| Missing policy/manifest version | Approval untraceable | Block completion |
| Verified DB, unverified vendor | Mixed state | Partial completion |
| Pending legal hold | No decision yet | Not eligible |
| Scan coverage drops to zero | Collector offline | No all-deleted claim |
| Metric assets vs bytes | Mixed units summed | Reject |
| Executive dashboard cross-tenant | Tenant A can inspect B | Deny |
| Final report with unknown copies | Claim "all erased" | Reject overclaim |
| No owner for follow-up | Pending vendor copy | Escalate |
| Evidence retention expired | No hold | Dispose under policy |
| Evidence legal hold active | Copy needed for investigation | Restricted retention |
| Manual correction to report | Old version overwritten | Preserve audit |
| Successful restore test | Current policies applied | Accept for declared scope |
| Test cleanup done | Synthetic volumes/snapshots | Verified disposal |

### 28.5. Một chuẩn ghi nhận kết quả

~~~yaml
legacy_disposition_test_report:
  run_ref: DISP-TEST-RUN-42
  environment: isolated-test
  scope_ref: SCOPE-LEGACY-TEST-42
  policy_version: delete-legacy-source-v1
  target_verification:
    completeness: pass
    business_integrity: pass
    tenant_authorization: pass
    retention_mapping: pass
  legacy_gate:
    cdc_checkpoint: pass
    consumer_inventory: pass
    hold_review: partial
    backup_reconciliation: pending
    vendor_scope: unknown
  disposition_decision: blocked_pending_review
  destructive_operations_executed: false
  evidence:
    synthetic_data_only: true
    protected_refs_only: true
    unknown_scopes_recorded: true
~~~

Một test report có 90 positive cases không được tự thành `READY_TO_DELETE` nếu vẫn còn **một critical hold/consumer/manifest mismatch**.

## 29. Case study: decommission CRM legacy trong thương mại đa tenant

### 29.1. Bối cảnh

Một nền tảng bán hàng có CRM v1 on-premises, database chung cho tenants A/B, support tickets, campaign preferences và payment references. Hệ mới CRM v2 đã tiếp nhận phần lớn traffic. CRM v1 còn nightly ETL gửi warehouse, vendor contact sync, snapshots và một QA clone cũ. Team muốn tắt hệ v1 vì chi phí và rủi ro bảo mật.

~~~mermaid
flowchart TD
  A["Legacy CRM v1: tenants A/B"] --> B["New CRM v2"]
  A --> C["Read replica"]
  A --> D["DR backup snapshots"]
  A --> E["Legacy BI nightly ETL"]
  E --> F["Warehouse extract"]
  A --> G["QA clone / local artifacts"]
  A --> H["Vendor contact SaaS"]
  B --> I["New authorized APIs"]
  J["Cutover evidence / CDC watermark"] --> K["Deletion readiness gate"]
  L["Hold, purpose and retention"] --> K
  M["Consumers, copies and owner approvals"] --> K
  K --> N["Restrict, dispose or retain by scope"]
~~~

### 29.2. Data assets và conditions minh họa

| Asset | Tenant/scope | Tình trạng | Quyết định tạm |
|---|---|---|---|
| A1 Legacy customer profiles | Tenant A | Target verified, no known hold | Candidate disposition |
| A2 Legacy finance history | A + B shared | Legal/records hold on subset | Retain/restructure |
| A3 Legacy support tickets | Tenant B | One attachment not migrated | Block deletion |
| A4 Read replica | A + B | Old BI job still reads | Block/redirect |
| A5 DR snapshot S1 | A + B | Approved retention | Restrict/retain |
| A6 QA clone | Test scope | Test purpose ended | Cleanup after review |
| A7 Vendor contacts | A + B | Last sync unknown | Reconcile connector/recipient |
| A8 Warehouse extract | A + B | Dashboard needed | Migrate provenance/lineage |
| A9 Old support endpoint | A + B | Token still active | Revoke/disable after cutover |
| A10 Debug logs | Mixed | May contain raw contacts | Minimize/retention review |

### 29.3. Readiness assessment

- Source-to-target mapping đủ cho **A1**, nhưng chưa cho A3.
- A2 có records thuộc hold; không được drop shared DB.
- A4 vẫn có downstream consumer đọc legacy; phải chuyển ETL.
- A5 backup retention hợp lệ chưa hết; không được xóa chỉ vì tắt CRM.
- A6 QA clone hết mục đích, nhưng cần xác minh hiện vật/versions.
- A7 vendor sync chưa có confirmed cutoff; chưa đủ evidence.
- A9 legacy endpoint còn reachable với old token; cần remediation bảo mật.
- Data subject deletion ledger phải áp cả CRM v2 và mọi restore test.

**Quyết định:** Không đủ điều kiện xóa toàn CRM v1. Có thể restrict legacy, chốt kế hoạch migrate remaining consumers, điều tra A3/A7, chuẩn bị scope riêng cho A1/A6 theo authority, giữ A2/A5 phù hợp policy và không claim full deletion.

### 29.4. Bài tập cho người học

1. Vẽ data lineage từ CRM v1 tới CRM v2 và các copies A1–A10.
2. Phân loại personal contact, government ID, finance refs và free-text attachments.
3. Tạo data necessity matrix cho CRM v2, BI và vendor.
4. Xác định schema/row-level invariants trước cutover.
5. Thiết kế watermark và validation cho nightly ETL/CDC.
6. Nêu vì sao A1 sẵn sàng không có nghĩa drop database chung.
7. Lập decision table cho A2 hold và A5 DR backup.
8. Đề xuất kiểm tra A3 attachment chưa migrate.
9. Thiết kế credential revocation cho A9 không phá app mới.
10. Xây manifest bất biến chỉ cho eligible A1/A6.
11. Lập approvals gồm data owner, platform, records/privacy và security.
12. Viết SQL dry-run trên synthetic tenant A/B với `ROLLBACK`.
13. Xây negative test khi client spoof tenant scope.
14. Lập test cho provider 202/404/version key reuse.
15. Thiết kế restore test với deletion ledger cho record đã xóa.
16. Tạo checklist vendor A7 active records/backups/subprocessors.
17. Đề xuất cách giảm logs A10 chứa raw PII.
18. Thiết kế metrics stock requested/ack/verified/held/unknown.
19. Soạn incident response nếu A9 còn accessible public.
20. Viết statement hoàn thành chỉ cho những targets thực sự verified.

### 29.5. Hướng giải ưu tiên

| Vấn đề | Action đầu tiên | Điều không nên làm |
|---|---|---|
| A1 target verified | Xác minh scopes/approvals, chọn subset | Drop shared CRM |
| A2 hold | Retain restricted đúng policy | Xóa để đạt KPI |
| A3 attachment missing | Migrate/test hoặc exception approved | Ignore mismatch |
| A4 legacy BI reader | Chuyển và verify reader trên v2 | Tắt DB lập tức |
| A5 DR snapshot | Giữ có owner/review date | Purge before retention |
| A6 QA clone expired | Cleanup đúng scope và evidence | Assume stopped VM = gone |
| A7 vendor unknown | Stop sync/reconcile under contract | Mark all external copies deleted |
| A8 warehouse | Review lineage/purpose/fields | Giữ raw export vô hạn |
| A9 old API token | Restrict/rotate/revoke theo plan | Đợi delete instance mới xử lý |
| A10 raw logs | Review minimization/retention | Copy logs raw vào report |

### 29.6. Báo cáo case minh họa

~~~yaml
legacy_crm_disposition_case:
  case_ref: MIGRATION-CASE-42
  source_ref: legacy-crm-v1
  target_ref: new-crm-v2
  cohort_scope: [TENANT-TEST-A, TENANT-TEST-B]
  data_classes: [confidential, restricted]
  observation_cutoff: 2026-11-30T08:00:00Z
  verified:
    target_customer_profiles_A: true
    legacy_finance_hold: true
  blocked:
    - tenant_B_support_attachment_missing
    - legacy_BI_consumer_active
    - vendor_sync_checkpoint_unknown
    - old_API_access_still_active
  retained:
    - shared_finance_records_under_hold
    - DR_snapshot_to_approved_retention
  proposed:
    - restrict_legacy_source_access
    - migrate_remaining_consumer_and_attachment
    - review_scoped_qa_clone_cleanup
  whole_platform_disposition_state: not_approved
  all_known_external_copies_deleted: not_claimed
  no_raw_customer_values_in_report: true
~~~

### 29.7. Kết luận đúng cho tình huống

“CRM v2 đã verified một phần critical data; việc decommission toàn CRM v1 **chưa đủ điều kiện** vì còn dependencies và hold. Các targets đủ điều kiện có thể được xử lý theo manifest riêng sau approval. Backups và vendor copies phải được theo dõi theo phạm vi xác minh.” Không nói "migration hoàn thành 100%" nếu còn A3/A4/A7/A9.


## 30. Runbook vận hành khi quyết định xóa nguồn legacy

### 30.1. Trước khi thay đổi: readiness review

| Bước | Người chịu trách nhiệm | Bằng chứng bắt buộc | Điều kiện dừng |
|---|---|---|---|
| Chốt source/target scope | Migration owner | Immutable manifest và watermark | Identity hoặc tenant sai |
| Xác minh target | Data + app owner | Integrity/business/security tests | Critical mismatch |
| Kiểm consumer | Platform/integration owner | Scheduled jobs/traffic/grants | Active writer/unknown consumer |
| Kiểm retention/hold | Data/records/privacy | Policy decision và exceptions | Unreviewed/held target |
| Xác định recovery/backout | SRE/DBA | Recovery plan/restore tests | Source vẫn cần cho rollback |
| Kiểm copies/recipient | Data governance/vendor team | Copy graph, known unknowns | Critical unmanaged copy |
| Review security controls | Security/IAM | Least privilege, safe logging | Too-broad destructive access |
| Phê duyệt chính thức | Authorized owners | Signed scoped decision/version | Missing/expired approval |

### 30.2. Trong change window: chỉ thực thi đúng manifest

~~~text
PREPARE
  verify exact environment, account, region, identity
  verify manifest version, cutoff, approvals and expiry
  refresh hold/CDC/provider state
  dry-run requested target list and expected effects

RESTRICT
  stop or redirect legacy writers and transfer jobs per plan
  remove obsolete broad access without breaking approved evidence
  verify monitoring and stop switch are functional

DISPOSE
  execute provider-specific operation on exact approved identities
  use bounded batches and resource-version preconditions
  record metadata-only execution receipts
  stop on unexpected target counts, holds or failed checks

VERIFY
  inspect target state using independent provider-appropriate checks
  distinguish accepted/pending/logical absent/versions retained
  reconcile backups, replicas, caches, vendors and replay barriers

REPORT
  list per-target state, scope, policy version, date, owner
  record unknown/pending, retained-with-reason and next actions
  do not claim all erased without supported evidence
~~~

Đây là runbook khung, **không phải lệnh để chạy production**. Mỗi provider có deletion semantics khác nhau; mọi thao tác phá hủy cần runbook vận hành đã phê duyệt.

### 30.3. Khi có lỗi sau execution

1. Bật stop switch, dừng các batch chưa chạy.
2. Khoanh vùng exact resource IDs, versions, tenant scope và operation refs.
3. Giữ minimal protected audit evidence; không dump raw DB ra ticket.
4. Kiểm sự cố ảnh hưởng target/new service, access và data integrity.
5. Xác minh backout/recovery có còn được phép và phù hợp retention/deletion ledger.
6. Thông báo owner/SOC/privacy/DR theo loại rủi ro và kênh nội bộ.
7. Khôi phục chức năng trong protected scope nếu có authority; tránh ghi đè target hợp lệ.
8. Rà downstream copies/CDC/vendor nếu xảy ra reimport hoặc leakage.
9. Cập nhật incident và disposition states; thêm regression tests.
10. Chỉ resume khi có quyết định/approval phù hợp.

### 30.4. Khi provider nói complete nhưng evidence chưa đủ

Một cloud UI báo instance deleted, nhưng backup versions và vendor downloads vẫn unknown. Kết luận hợp lý là **“primary resource verified unavailable; downstream copies pending reconciliation”**. Không cần phủ nhận thành công partial, nhưng không overclaim.

### 30.5. Khi retention kết thúc sau nhiều tháng

Một retained backup có thể đủ điều kiện dispose tại thời điểm sau cutover rất lâu. Cần automation theo retention policy/hold review, resource identity/version check và receipt; một approval cũ có thể đã hết hạn nếu scope hoặc obligations thay đổi. Đừng quên tồn đọng chỉ vì migration project đã đóng.

### 30.6. Report kết thúc cho stakeholders

Một bản ghi hoàn thành nên nêu:
- Hệ source/target, manifest version, exact scope, cutoff.
- Các gate về transfer/dependencies/retention đã pass.
- Assets/copies đã verified disposed và assurance level.
- Những assets còn retained hợp lệ, lý do và review trigger.
- Pending provider/vendor/backups hoặc unknown gaps.
- IAM/CDC/API/CI credentials và access đã được xử lý.
- Tests/restore/reimport results.
- Responsible owners, protected evidence refs và next actions.
- Những kết luận **chưa đủ cơ sở**.

## 31. Bài tập tổng hợp và câu hỏi tự kiểm tra

### 31.1. Tình huống A: tắt source sau dual-write

Application đã dual-write hai database được ba tuần. Product owner thấy các dashboard đều xanh và yêu cầu drop legacy ngay. CDC backlog vẫn có 10.000 events và một reconciliation report ghi 20 keys không match.

**Câu hỏi:** Có đủ điều kiện xóa chưa? Những gate nào cần giải quyết? Làm sao phân biệt vấn đề timestamp normalization với missing records? Điểm cắt rollback nên được quyết định bởi ai?

**Gợi ý:** Không đủ. Đối soát data/cutoff, xác minh mismatched keys, xử lý CDC backlog và business signoff; không coi green dashboards là deletion evidence.

### 31.2. Tình huống B: data subject đã được xóa nhưng backup cũ còn

Subject A bị xóa hợp lệ ở CRM mới, nhưng snapshot CRM cũ vẫn nằm trong approved DR vault theo retention. SRE muốn restore snapshot vào QA để debug và mở endpoint cho support team.

**Câu hỏi:** Những bước nào trước khi endpoint được phép phục vụ? Backup có được xóa chỉ vì dữ liệu subject A hiện diện không? Những copies mới nào phát sinh sau restore?

**Gợi ý:** Restore trong quarantine, áp current deletion ledger, access controls/labels, test không resurrection, đăng ký QA clone có TTL; xử lý snapshot theo hold/DR obligations, không xóa tùy tiện.

### 31.3. Tình huống C: xóa theo tenant và shared resources

Manifest chỉ cho tenant A; database có bảng `customers` dùng chung A/B, FK cascades, search index và key mã hóa chung. Engineer đề xuất drop schema để nhanh.

**Câu hỏi:** Tại sao rủi ro? Cần kiểm điều kiện nào ở SQL, RLS, foreign keys, object storage và KMS?

**Gợi ý:** Không drop shared source. Lập exact tenant-scoped key set, review shared dependencies/cascades, authorization, backup/keys, target mapping và test B unaffected trong sandbox.

### 31.4. Tình huống D: vendor confirmation không khớp

Vendor X nói "đã xóa dữ liệu", nhưng receipt chỉ ghi active contact records; agreement cho phép backups tiếp tục tồn tại và subprocessor chưa trả lời.

**Câu hỏi:** Đánh dấu state gì? Có thể đóng migration project hay không? Báo cáo thế nào để không overclaim?

**Gợi ý:** Verified active scope nhưng backup/subprocessor pending/unknown theo contract. Có thể close một scoped workstream, vẫn giữ follow-up owner; không xác nhận mọi copies đã biến mất.

### 31.5. Tình huống E: object API trả 404

Delete job gửi request tới object key đã phê duyệt. Verification worker gặp 404, nhưng cloud inventory token vừa bị thay khiến worker không còn quyền vào bucket version listing.

**Câu hỏi:** 404 có đủ không? Những evidence nào cần phục hồi? Khi nào mới được mark verified?

**Gợi ý:** Không đủ. Xác minh account/bucket/key/version, rights, provider operation receipt, version/replica semantics và independent read/list method với trusted identity.

### 31.6. Tình huống F: QA logs còn raw PII

Mọi legacy database đã decommission, nhưng CI log retention và APM traces còn raw customer emails từng dùng làm debug.

**Câu hỏi:** Có được tuyên bố "0 legacy copies" không? Quy trình cleanup và policy nào liên quan?

**Gợi ý:** Không. Log/CI/APM là downstream copies; review classification, access, retention/hold, copies và sanitized evidence. Cần prevention để không tạo logs tương tự sau migration.

### 31.7. Tình huống G: legacy endpoint vẫn có token sống

CRM mới hoạt động, nhưng admin API của CRM cũ vẫn mở qua old DNS và token của vendor chưa bị revoke.

**Câu hỏi:** Có nên đợi xóa DB mới khóa token? Những user/service dependencies nào cần xác minh? Làm sao xử lý nếu đã có access từ bên ngoài?

**Gợi ý:** Restrict exposure theo incident/approval authority ngay, tìm dependencies, revoke/rotate credentials, review logs và recipient/copy impact; không đợi deletion date.

### 31.8. Tình huống H: chỉ số deletion count giảm đột ngột

Dashboard từ 45 copies xuống 2 trong một đêm. Thực ra connector inventory lỗi IAM.

**Câu hỏi:** Vì sao đây không phải deletion success? Những telemetry nào cần đặt cạnh KPI?

**Gợi ý:** Scan health, last-success time, target coverage, collector permissions, unknown accounts và provider errors. Không gắn empty listing với verified disposition.

### 31.9. Bài nộp thực hành

Người học tạo một bộ **synthetic** gồm: asset inventory, lineage diagram, approved migration contract, readiness gate YAML, 10 synthetic tests, protected evidence manifest, hypothetical vendor follow-up và report kết luận có unknowns. Không làm trên production, không tải dữ liệu nhạy cảm thật.

### 31.10. Tiêu chí chấm

| Tiêu chí | Mức đạt |
|---|---|
| Scope và identity | Có source/target/tenant/versions chính xác |
| Completeness | Target đã được đối soát phù hợp contract |
| Retention/hold | Không xóa dữ liệu cần giữ |
| Dependencies | Writers/CDC/consumers được verify |
| Access | Không còn unauthorized legacy endpoints |
| Execution safety | Manifest/gate/least privilege/idempotency |
| Verification | Không nhầm requested/ack với verified |
| Copies | Backups, vendors, logs và restores được đánh giá |
| Privacy | Không tạo raw dumps/evidence thừa |
| Reporting | Đúng scope/cutoff/unknowns và có owner |

## 32. Những sai lầm thường gặp khi xóa legacy source

| Sai lầm | Hậu quả | Biện pháp |
|---|---|---|
| Xóa ngay khi application chạy trên target | Mất dữ liệu hoặc consumer cũ | Readiness gates riêng |
| Chỉ so row count | Bỏ sót keys/values lỗi | Key coverage và business invariants |
| Quên CDC watermark | Divergence/late events | Drain and verify |
| Để dual writes mãi | Source of truth mơ hồ | End-state architecture |
| Xóa source khi rollback còn phụ thuộc | Không còn recovery | Approved backout boundary |
| Gộp cutover và deletion approval | Quá sớm | Signoff khác nhau |
| Không phân loại dữ liệu source | Hold/PII bị bỏ qua | Classification/lineage |
| Dùng `created_at` để auto-delete mọi record | Vi phạm retention | Policy/hold review |
| Reset retention clock khi migrate | Overretention | Preserve business lifecycle |
| Chỉ xóa bảng chính | Logs/index/exports còn | Copy graph |
| Coi stopped VM là deleted | Volumes/snapshots vẫn tồn tại | Provider reconciliation |
| Coi object 404 là full physical erase | Versions/permissions chưa biết | Scope-specific verification |
| Bỏ read replica | Vẫn có data ngoài source | Replica inventory |
| Xóa PITR/DR vì muốn giảm count | Phá recovery | Hold/DR-aware decision |
| Dùng shared key crypto erase | Làm mất tenant khác | Key-scope review |
| Một approval cho mọi tenants | Cross-tenant destruction | Exact manifest |
| Không test FK cascade | Xóa nhầm shared data | Sandbox dry-run |
| Delete object theo tên mutable | Retry xóa version mới | Exact version preconditions |
| Retry timeout mù | Double operation/destructive race | Idempotency/status reconcile |
| HTTP 202 là "đã xóa" | False completion | Async verification |
| Listing trống do IAM lỗi | False zero | Coverage and health |
| Không kiểm old API endpoints | Data vẫn được phục vụ | Access revocation tests |
| Quên cron/quarterly jobs | Consumer cũ bị hỏng | Scheduled dependency inventory |
| Không tắt vendor sync | Data reimport | Cutover of connector |
| Xóa current file nhưng giữ Git history | Historical leak vẫn còn | Repo/fork review |
| Không kiểm CSV/BI copies | Downstream retention risk | Recipient/copy registry |
| Logs chứa full rows khi deletion | Tạo bản sao PII mới | Metadata-only audit |
| Upload raw dump vào ticket | Rủi ro data loss | Protected evidence refs |
| QA restore không áp deletion ledger | Data resurrection | Quarantine restore gate |
| Coi masked dữ liệu anonymous | Linkability risk | Contextual classification |
| Không có owner cho unknown vendor copy | Backlog tồn tại vô hạn | Governance follow-up |
| Xóa khi legal hold chưa review | Compliance/records impact | Block |
| Giữ toàn raw legacy vì hold một subset | Overretention/excess access | Restricted scoped archive |
| Không duy trì audit trail | Không giải thích được quyết định | Append-only decisions |
| Đánh dấu all deleted khi vendor pending | Overclaim | Partial scope report |
| Quên policy/version/cutoff | Trend không tái tạo được | Versioned evidence |
| Tối ưu "số copies thấp nhất" | Availability risk | Multi-objective risk review |
| Quên test target RLS/masking | Chuyển từ legacy leak sang target leak | Security gates |
| Không chuẩn bị stop switch | Batch xóa nhầm lan rộng | Circuit breaker |
| Không có cleanup test fixtures | QA tạo copy mới | Synthetic TTL/deletion tests |

## 33. Checklist triển khai Delete legacy source

### 33.1. Inventory, purpose và scope

- [ ] Source/target systems và migration manifest được định danh ổn định.
- [ ] Có asset catalog và classification cho data categories, free text, secrets.
- [ ] Có source–target lineage theo field/record/tenant khi cần.
- [ ] Danh sách legacy copies gồm replicas, snapshots, object versions và extracts.
- [ ] Đã rà external vendors, subcontractors và recipient copies.
- [ ] Đã kiểm local dev/QA/CI/cache/logs trong inventory scope.
- [ ] Purpose và retention/hold obligations được review theo source/category.
- [ ] Đã xác định exact disposal grain: dataset, tenant, subject hay whole system.
- [ ] Không dùng wildcard destructive ngoài approved manifest.
- [ ] Có owner cho unknown dependencies và incomplete provider scope.

### 33.2. Cutover và target readiness

- [ ] Target business data completeness được xác minh đúng cohort/cutoff.
- [ ] Mapping fields, keys, constraints, enum/status/timezones đạt.
- [ ] Những fields intentionally omitted có approved minimization contract.
- [ ] Data classification và retention rules được propagate.
- [ ] Target RLS/authorization, masking, export và logs đã test.
- [ ] Batch jobs, reports, vendors, APIs và consumers đã chuyển/retire.
- [ ] CDC checkpoint/watermarks/drain được đối soát.
- [ ] Dual-write termination và source of truth rõ.
- [ ] Có regression tests với tenant A/B và deleted subjects.
- [ ] No old events reimport outside policy.
- [ ] Approved backout window kết thúc hoặc có alternate recovery.
- [ ] Backups/restore test và operational readiness đạt trước irreversible actions.

### 33.3. Phê duyệt và thực thi

- [ ] Data owner, migration owner, platform, privacy/security/records theo policy đã duyệt.
- [ ] Manifest exact identities/versions và policy version bất biến.
- [ ] Approval gắn scope, expiry và current hold review.
- [ ] Readiness gate fail-closed với critical unknowns.
- [ ] Deletion credentials có least privilege cho exact targets.
- [ ] Dry-run sandbox và bounded batch verification đã đạt.
- [ ] Có stop switch nếu count/version/hold/tenant thay đổi.
- [ ] Không chạy destructive actions trên data ngoài approved scope.
- [ ] Execution idempotent và xử lý retries/timeouts/202/404 hợp lý.
- [ ] Provider receipts được lưu qua protected refs, không raw data.
- [ ] Logs/metrics không chứa credentials/PII hoặc signed URLs.
- [ ] Không tự sinh full raw dumps mới để phòng hờ.

### 33.4. Verification, copies và báo cáo

- [ ] Distinguish request, provider ack, logical absence và retained physical versions.
- [ ] Verification dùng correct provider identity/permissions/version.
- [ ] Read replica, backups, immutable archives và PITR được reconciliation.
- [ ] Các target retained with reason có owner/review date/restricted access.
- [ ] Old APIs, DNS routes, service accounts, credentials và cron jobs được xử lý.
- [ ] Search/cache/BI/Kafka/DLQ không tái cung cấp dữ liệu bị xóa trái policy.
- [ ] Vendor deletion scope/backup/subprocessor receipts được theo dõi.
- [ ] Quarantine restore áp current deletion ledger, RLS và labels.
- [ ] Có monitoring cho reappearance/CDC replay/unauthorized writes.
- [ ] Data-copy count và legacy inventory coverage được báo riêng.
- [ ] Unknowns/partial verification không bị gộp vào success.
- [ ] Execution report có exact scope, policy version, time cutoff và evidence.
- [ ] Có owner cho mọi open/pending action và quy trình chuyển tiếp sau project.
- [ ] Không claim all physical copies erased khi chưa có evidence phù hợp.

## 34. Tổng kết: xóa legacy source là quyết định bảo vệ dữ liệu có thể kiểm chứng

**Delete legacy source** là điểm kết thúc quan trọng của migration: đưa một hệ cũ ra khỏi phạm vi lưu trữ, phục vụ và xử lý dữ liệu **một cách có thẩm quyền, có kiểm soát và có bằng chứng**. Một kế hoạch xóa tốt phải kết hợp **độ đúng của target, nguồn sự thật, classification, purpose, retention/legal hold, tenant scope, dependencies, CDC/replay, backups, vendors và evidence**.

~~~text
Inventory + source–target lineage
  -> target completeness/business/security verification
  -> consumer and CDC/writer cutover
  -> purpose, retention, hold and recovery review
  -> scoped immutable disposition manifest
  -> independent owner approvals and least privilege
  -> restrict legacy access and stop new copies
  -> bounded provider-specific disposal
  -> operation receipt + independent verification
  -> backup/version/vendor/copy reconciliation
  -> restore/deletion-ledger barriers and monitoring
  -> honest report of verified, retained, pending and unknown
~~~

**Điểm cốt lõi:** *Ngừng sử dụng không đồng nghĩa đã xóa; yêu cầu xóa không đồng nghĩa đã hoàn tất; xóa database chính không đồng nghĩa mọi copies đã biến mất; và migration chạy ổn không đồng nghĩa đủ điều kiện phá bỏ nguồn cũ*. Ngược lại, giữ mãi legacy source "để dự phòng" không có purpose/retention hợp lệ có thể tạo rủi ro dữ liệu và bảo mật lớn.

Hành động đúng là **thu hẹp phạm vi trước, xác minh target và obligations, giới hạn quyền, thực thi theo manifest, kiểm tra đúng resource/phiên bản, đối soát các bản sao và ngăn restore/replay hồi sinh dữ liệu**. Khi một phần dữ liệu phải giữ do DR hoặc legal hold, hãy ghi nhận trạng thái và lý do, chứ không ép hoàn tất bằng xóa trái quyền. Kết luận sau cùng phải luôn theo **scope đã thực sự được xác minh** và nêu rõ những bên nhận, versions hoặc copies còn chưa biết.






