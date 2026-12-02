# Temporary migration copy

## 1. Tình huống mở đầu: migration xong, bản sao “tạm” vẫn còn

Một nền tảng đào tạo dùng Spring Boot và PostgreSQL muốn chuyển dữ liệu học viên từ cơ sở dữ liệu cũ sang kiến trúc đa tenant. Nhóm kỹ thuật tạo một snapshot toàn bộ bảng `learner_profile`, `assessment_result` và `support_ticket`; tải snapshot lên object storage, restore vào một database trung gian, chạy backfill, bật Change Data Capture (CDC) để đồng bộ và giữ database cũ cho rollback. Trong quá trình kiểm tra, nhóm dữ liệu xuất thêm CSV đối soát, CI lưu log lỗi, một developer tải bản dump về máy, còn analytics tạo materialized view để so số liệu.

Sau khi chuyển traffic sang hệ thống mới, dashboard migration báo **100% records copied** và project được đánh dấu “DONE”. Nhưng các artifacts còn tồn tại:

- Database staging có bản đầy đủ của email, điểm và ghi chú hỗ trợ.
- File SQL dump trong bucket `migration-temp` không có expiration rule.
- Kafka CDC topic, retry/DLQ và connector offsets vẫn giữ event cũ.
- Read replica, WAL archive, snapshot và restored test environment vẫn truy cập được.
- CSV đối soát nằm trong CI artifact và shared drive.
- Debug log chứa một phần raw request/SQL parameters khi mapping lỗi.
- Tài khoản dịch vụ migration còn quyền đọc cả source và target.
- Một thử nghiệm rollback có thể đưa trở lại các record đã được yêu cầu xóa.

**Temporary migration copy** là bản dữ liệu được tạo hoặc duy trì để hỗ trợ **chuyển đổi schema, database, storage, nền tảng, region, tenancy, hệ thống ứng dụng hoặc dữ liệu sản phẩm**, với một mục đích và một giới hạn vòng đời cụ thể. “Temporary” mô tả **ý định sử dụng**, không tự bảo đảm rằng bản sao có TTL, đã được xóa, không có người tải về hoặc không nằm trong backup.

Trong chương **Migration** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài tập trung vào thiết kế chính sách phân loại và tối thiểu hóa dữ liệu khi migration: kiểm kê nguồn, gắn nhãn nhạy cảm, giới hạn fields/subjects, mục đích và phạm vi chia sẻ, masking/pseudonymization khi phù hợp, retention, xóa, bảo vệ logs, copies, test data và phục hồi.

**Thông điệp:** Migration thành công về kỹ thuật **không đồng nghĩa** việc các bản sao tạm đã được xử lý an toàn. Cần quản trị từng bản sao ngay từ trước khi tạo cho tới khi có bằng chứng disposition trong phạm vi xác định.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt migration copy với backup, replica, cache, extract, staging dataset và source system còn chạy phục vụ rollback.
2. Thiết kế inventory/lineage và mô hình `copy_ref`, `purpose_ref`, owner, category/classification, version, recipient, TTL, legal hold và evidence.
3. Chọn phương án copy tối thiểu theo fields, rows, time range, tenant/region và business necessity thay vì `SELECT *`.
4. Nhận diện rủi ro khi dùng snapshot, CDC, dual-write, shadow reads, cross-region replication và data validation exports.
5. Áp technical controls: IAM least privilege, KMS/encryption, network segregation, object ACL, key rotation, safe logs, masked comparison, integrity and retry semantics.
6. Thiết kế retention, cleanup, backup/rollback/restore safeguards và anti-resurrection cho dữ liệu đã bị xóa.
7. Theo dõi metrics/alerts về copy growth, quá hạn, drift, missing owner và unverified disposition.
8. Viết các ví dụ SQL, YAML, Java/Spring Boot, JSON và Mermaid để thực hành migration có kiểm soát.
9. Xây test plan, runbook, exception approval, case study và evidence trước khi đóng migration.

## 2. “Bản sao tạm” gồm những loại nào?

### 2.1. Snapshot/copy của nguồn

Một snapshot PostgreSQL hoặc object export phục vụ bootstrapping target, checksum/reconciliation, rollback. Có thể là bản đầy đủ hoặc subset. Nếu là full production snapshot, cần coi như dữ liệu production về classification/access, kể cả khi restore vào environment tên “test”.

### 2.2. Staging database

Database trung gian dùng normalize schema, map IDs, deduplicate, repair inconsistencies. Thường chứa raw source và dữ liệu bổ sung như `old_id → new_id` mapping, có thể **nhạy hơn** source vì bảng mapping cho phép liên kết dữ liệu đã pseudonymized.

### 2.3. Intermediate files và manifests

CSV, Parquet, JSONL, compressed archives, SQL dumps, batch partition files, schema mapping, key remap tables và reconciliation reports. Manifest có thể an toàn hơn raw payload nhưng vẫn tiết lộ IDs, số người học hiếm hoặc kiến trúc lưu trữ.

### 2.4. CDC/replication stream

Kafka topics, connector buffers, transaction logs, outbox, dead-letter queues, retry topics và mirrored streams giữ bản ghi hoặc thay đổi lịch sử. Delete event/tombstone có semantics riêng; không phải gửi delete là purge mọi historical event.

### 2.5. Dual-write/shadow copy

Trong dual-write, cùng một cập nhật được ghi vào source và target; shadow reads hoặc side-by-side validation có thể tạo temporary results. Khi thời gian chuyển đổi kéo dài, “bản tạm” dần trở thành data product thứ hai nếu không có ownership/expiry rõ.

### 2.6. Restore/rollback copy

Database cũ giữ read-only, snapshot bảo vệ rollback window, write-ahead logs/PITR và read replicas có legitimate availability purpose. Không nên xóa mù quáng chỉ vì đã chuyển DNS/traffic; phải có **rollback exit criteria** và kiểm restore/deletion obligations.

### 2.7. Operational/debug copy

CI artifacts, developer downloads, SQL query results, screenshots, failed-job payloads, tracing data, reconciliation CSV và incident evidence thường không nằm trong migration architecture diagram ban đầu nhưng vẫn là copies cần quản trị.

### 2.8. Derived/external copy

Analytics materialized views, search indexes, vector embeddings, third-party migration vendors, data quality SaaS hoặc file shares có thể được tạo trong migration. Derived không tự anonymous; vendor copy không tự biến mất khi tài khoản dịch vụ bị thu hồi.

## 3. Migration copy khác backup, replica và cache ra sao?

| Khái niệm | Mục đích điển hình | Vòng đời | Rủi ro chính |
| --- | --- | --- | --- |
| **Migration working copy** | Chuyển đổi/mapping/validation | Theo milestone/approval | Orphan, excessive fields, access |
| **Database replica** | Read scale/availability/CDC | Theo kiến trúc runtime | ACL, replication lag, duplicated PII |
| **Backup/snapshot** | Recovery/PITR/legal preservation | Theo DR/retention plan | Historical sensitive data, restore |
| **Cache** | Latency/performance | TTL/invalidation | Stale/deleted records |
| **Export file** | Báo cáo, batch handoff | Theo purpose/recipient | Offline copies, public links |
| **Test clone** | Reproduce lỗi/integration tests | Run-specific controlled TTL | Prod-derived data in lower trust zone |
| **Audit evidence** | Chứng minh hành động/incident | Theo approved audit/hold | Excessive raw PII in logs |

Một vật thể có thể phục vụ **nhiều mục đích**: snapshot migration có thể trở thành backup fallback; khi mục đích đổi, owner phải re-evaluate classification, allowed uses và retention, không “đổi tên file” để hợp thức hóa giữ vô hạn.

**Phân biệt ba câu hỏi:** bản sao có tồn tại ở đâu, nó có còn được sử dụng cho purpose nào, và bằng chứng disposal/expiry ở phạm vi nào? Các câu hỏi này không thể trả lời chỉ bằng trạng thái của job.

## 4. Threat model và nguồn gây rủi ro

### 4.1. Đối tượng và trust boundaries

Threat model có thể bao gồm developer, DBA, migration runner, CI service account, cloud storage administrators, incident responder, vendor operator và người dùng đọc report. Không giả định môi trường “nội bộ” luôn cùng mức tin cậy hoặc ai có quyền admin đều có business purpose xem raw student data.

### 4.2. Confidentiality

Source chứa email, academic scores, support notes, password reset tokens hoặc identity documents. Rủi ro đến từ data egress, broad IAM, logs, shared exports, unencrypted paths, vendor transfers và access links không hết hạn; key mapping trong staging có thể giúp tái định danh.

### 4.3. Integrity

Mapping sai `learner_id`, duplicate records, missing grades, misapplied deletion hoặc wrong-tenant association gây lỗi học tập/đánh giá, ngay cả khi không lộ dữ liệu. Checksum và reconciliation phải bảo vệ integrity nhưng không được in raw values ra shared report.

### 4.4. Availability

Xóa rollback snapshot hoặc drop replication slot sớm có thể gây mất recovery; ngược lại giữ full source hoạt động lâu tạo attack surface và chi phí. Cutover decision là cân bằng giữa recovery needs, legal obligations và tối thiểu hóa bản sao.

### 4.5. Linkability

Thay email bằng `learner_hash`, chuyển exact timestamp hay course/region code chưa chắc ẩn danh. Các bảng crosswalk và history đặc biệt nhạy; source/target cùng tồn tại tạo khả năng nối hồ sơ giữa hai hệ thống.

### 4.6. Privilege and lateral movement

Migration service account thường cần quyền rộng ở cả source/target; nếu credential lộ, kẻ tấn công có thể đọc/ghi hai hệ thống. Phân tách read/export/transform/write/cleanup roles, scope time-limited và audit riêng.

### 4.7. Supply chain/third-party

Vendor migration tool, cloud ETL, telemetry SDK hoặc managed database service có thể lưu staging logs, support dumps, backups. Contract và actual service settings cần review; không khẳng định mọi vendor giữ dữ liệu như nhau.

### 4.8. Assumptions và unknowns

Khi scanner không đọc được encrypted export, vendor không cung cấp backup inventory hoặc developer laptop không thuộc quản trị tập trung, ghi `UNKNOWN/PARTIAL_COVERAGE` và owner. Không báo “no copies” chỉ vì không nhìn thấy.

## 5. Phân loại dữ liệu khi tạo migration copy

### 5.1. Category, label và purpose

Một migration copy cần giữ metadata về loại dữ liệu (`PII_CONTACT`, `ACADEMIC_RECORD`, `SUPPORT_FREE_TEXT`, `AUTH_SECRET`), mức nhạy (`CONFIDENTIAL`/`RESTRICTED` minh họa), purpose, owner và allowed recipients. **Tên `tmp` hoặc environment `staging` không phải classification**.

### 5.2. Classification kế thừa có điều kiện

Full clone cần bảo vệ tương ứng source. Field projection hoặc aggregate có thể giảm dữ liệu được chuyển, nhưng label mới phải dựa actual output/threat model; không tự giảm cấp chỉ vì code gọi `mask()` hoặc `hash()`.

### 5.3. Mixed-content exports

Một archive chứa course descriptions PUBLIC và student results CONFIDENTIAL không thể công bố toàn ZIP như PUBLIC. Tách files/fields theo purpose hoặc bảo vệ artifact theo các constraints nhạy nhất trong scope.

### 5.4. Unknown schemas

Schema migration thêm field `guardian_phone` hoặc `support_note` phải có classification/owner/retention trước cutover; nếu source chưa được catalog, dùng protective default và review, không tiếp tục full export trong im lặng.

### 5.5. Derived state and crosswalk

`old_student_id ↔ new_student_id`, token vault, deterministic hashes và dedup keys có thể liên kết hệ thống. Crosswalk cần owner, confidentiality, purpose, separate access, retention ngắn theo migration/rollback, và disposition evidence.

### 5.6. Data quality metadata

Counts, checksums, hashes, error reports và sampling results ít nhạy hơn full records trong nhiều trường hợp, nhưng stable row hashes hoặc rare cohort counts có thể linkable. Audit/report nên dùng safe refs và aggregated results, không tên/email/bản ghi lỗi đầy đủ.

### 5.7. Copy versions

Một `snapshot-v1` chứa fields khác `snapshot-v2`; metadata phải theo source schemaVersion, transformVersion, cutoverEpoch, classificationPolicyRef và exact object/DB snapshot version. Không sửa label registry rồi giả old bytes cũng đã biến đổi.

### 5.8. Khi đối tác tham gia

Nếu bên thứ ba cần truy cập staging, phải có recipient contract/purpose, approved fields, environment isolation, data transfer/security, retention và offboarding evidence. Nhãn CONFIDENTIAL là input cho quyết định, không tự cấm hoặc cho phép mọi external sharing.

## 6. Phân tích nhu cầu: có thực sự cần full copy?

### 6.1. Mục đích và output tối thiểu

Trước khi tạo file dump, định nghĩa **migration objective**, dữ liệu nào phải ở target, historical records nào cần chuyển, vì sao cần staging, validation nào cần raw values, rollback cần gì, và khi nào hoàn thành. Chỉ copy để “phòng khi cần” không phải purpose kiểm chứng được.

### 6.2. Schema-first migration

Với nhiều thay đổi, chỉ cần deploy schema mới/DDL, feature flags, mapping code và synthetic fixtures để test trước, không cần chuyển toàn personal records vào dev. Sau đó backfill các records đủ điều kiện trong production trust zone.

### 6.3. Field projection

Thay vì:

```sql
-- Anti-pattern: copy mọi fields, bao gồm secrets/notes không cần.
SELECT *
FROM learning.learner_profile;
```

Ưu tiên projection theo schema contract:

```sql
-- Ví dụ: chỉ fields phục vụ mapping trạng thái học.
SELECT learner_ref,
       tenant_ref,
       course_ref,
       completion_state,
       updated_at
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
  AND updated_at >= :approved_window_start
  AND updated_at < :approved_window_end;
```

Các tham số phải từ authenticated/approved workflow; việc chọn ít fields **không chứng minh** dữ liệu đã ẩn danh hoặc mục đích được phê duyệt.

### 6.4. Row minimization

Chọn active subjects/allowed tenants/time windows thay vì copy archived/deleted/expired records. Không di chuyển các bản đã hết purpose nếu không có nghĩa vụ/điều kiện cần preserve. Nhưng cần xem legal hold và historical reporting rules trước khi loại records.

### 6.5. Aggregate-only comparison

Nếu mục tiêu kiểm tổng số người hoàn thành theo course group, so aggregated counts, distinct IDs, safe checksums theo policy trước; chỉ dùng restricted row-level diagnostics khi aggregate mismatch và có authority. Không tạo một full diff CSV ghi raw PII “để dễ kiểm”.

### 6.6. Sampling

Sampling có thể dùng cho functional performance smoke tests với synthetic/carefully governed samples; không bảo đảm reconcile đầy đủ. Nếu migration phải bảo toàn tất cả eligible records, correctness tests vẫn cần deterministic full-scope checks mà không cần export raw values ra public logs.

### 6.7. Sensitive fields not needed

Authentication secrets, raw support notes, full addresses, payment details hay unneeded attachments không được tự kéo theo chỉ vì cùng table. Nếu target cần một subset, thiết kế schema/API contract explicit và bảo vệ source còn lại theo retention/approved decommissioning.

### 6.8. Alternative to copying

Trong một số kiến trúc có thể dùng restricted read-only queries, in-place migration, server-side transform, streaming minimal projections hoặc virtual views thay full export. So sánh latency, availability, blast radius, correctness và cleanup burden; không mặc định một approach tốt cho mọi trường hợp.

## 7. Data copy inventory và lineage

### 7.1. Mỗi copy phải có identity

Một migration có thể tạo hàng nghìn chunks/versions. Cần canonical `migrationRef`, `copyRef`, `sourceRef`, `destinationRef`, `copyType`, schemaVersion, classification, purpose, owner, creation epoch, allowed recipient, expiry/review trigger và verification state.

### 7.2. Inventory record minh họa

```yaml
temporary_migration_copy:
  migration_ref: MIG-SYNTH-2026-017
  copy_ref: COPY-SYNTH-BATCH-017
  source_ref: LEARNING-COMPLETION-DB-v3
  source_schema_ref: COURSE-COMPLETION-v3
  target_ref: LEARNING-NEW-TENANT-DB-v4
  copy_type: APPROVED_BACKFILL_STAGING
  data_categories: [ACADEMIC_RECORD, PII_ACCOUNT]
  classification: CONFIDENTIAL
  purpose_ref: TENANT-SHARD-MIGRATION
  owner_ref: migration-data-steward
  tenant_scope_ref: SYNTH-TENANT-A
  field_contract_ref: COMPLETION-MINIMAL-PROJECTION-v2
  recipient_ref: INTERNAL-RESTRICTED-MIGRATION
  environment_ref: MIGRATION-TRUST-ZONE
  created_at: "2026-11-30T02:00:00Z"
  expiry_rule_ref: VERIFIED-CUTOVER-PLUS-ROLLBACK-END
  policy_ref: MIGRATION-COPY-HANDLING-v3
  disposition_state: ACTIVE_APPROVED
  observation_state: OBSERVED
```

Các IDs là synthetic; `expiry_rule_ref` phải được resolve thành mốc/rule rõ trong hệ thống thực tế, không coi một chuỗi mô tả đã thực thi TTL.

### 7.3. Phân biệt copy và observation

`copyRef` là asset, còn `scanRunRef` hoặc `observationRef` ghi lần kiểm lưu trữ; object có thể được quan sát nhiều lần. Không đếm mỗi lần scanner thấy object là “new copy”; nhưng nếu versioning tạo object version mới, phải nhận diện version riêng.

### 7.4. Lineage từ nguồn tới target

```mermaid
flowchart TD
    SRC[("Source PostgreSQL")]
    SNAP[("Encrypted bootstrap snapshot")]
    STAGE[("Restricted staging DB")]
    MAP["Field projection / ID mapping"]
    TARGET[("Target database")]
    CDC[("CDC/outbox topic")]
    DLQ[("Retry / DLQ")]
    VAL[("Safe reconciliation metrics")]
    BACKUP[("PITR / rollback snapshots")]
    LOG[("Logs / CI artifacts")]
    SRC --> SNAP --> STAGE --> MAP --> TARGET
    SRC --> CDC --> TARGET
    CDC --> DLQ
    SRC --> BACKUP
    STAGE --> VAL
    TARGET --> VAL
    MAP -. "Errors must be redacted" .-> LOG
```

Sơ đồ là một ví dụ; chỉ ghi những nhánh thực sự tồn tại khi triển khai, không tự tạo copies ngoài mục đích. Mọi nhánh cần owner/retention/access và một đường disposition.

### 7.5. Field-level lineage

`legacy_user_id` biến thành `learner_ref`, sau đó được lưu trong cache, webhook và analytics. Bảng ID mapping không được bỏ khỏi inventory chỉ vì final target không chứa raw email. Linkability có thể tăng khi đối chiếu với source.

### 7.6. Historical versions

Một schema change thêm field `guardian_phone` hoặc `support_note` ở epoch 2 có thể khiến v1/v2 copies khác classification. Inventory theo snapshot/schemaVersion/fieldContractRef; không chỉ thống kê “current migration config”.

### 7.7. Orphan detection

Object/DB clone không có owner/purpose/expiry hoặc không khớp expected manifest → `ORPHAN_CANDIDATE`. Điều này cần review và có thể restrict/quarantine, **không tự delete** nếu còn legal hold, incident evidence hoặc DR dependency.

### 7.8. Coverage và visibility

Inventory đã thấy 17/20 surfaces không thể nói 100% copies sạch. Các bản ở developer laptop, vendor backups hoặc managed physical replicas có thể chỉ được attest. Ghi `OBSERVED`, `INFERRED`, `ATTESTED`, `STALE` và `UNKNOWN`, không điền 0 cho vùng không quan sát được.

## 8. Phases của migration và loại copy tương ứng

### 8.1. Plan / preflight

Kiểm source schema, classification, purpose, data contracts, legal/retention constraints và inventory. Định nghĩa rollback window, copy count/bytes budgets, data transfer controls, security gates, evidence/owner của từng phase.

### 8.2. Bootstrap

Tạo initial snapshot/copy với minimal scope; encrypt at rest/in transit, encrypt key management, restrictive destinations. Ghi snapshot ID/checksum/manifest/retention, không print signed URLs hoặc DB passwords vào pipeline output.

### 8.3. Transform / backfill

Chuyển đổi schema/IDs trong restricted environment. Nếu mapping fails, record safe error codes và rowRef trong protected diagnostic mapping; không đưa raw source row vào error logs/DLQ không kiểm soát.

### 8.4. Continuous synchronization

CDC/outbox hoặc dual-write giữ target theo nguồn. Cần version/ordering, idempotency, lag monitoring, exclusion of deleted/expired records và replay guard. Tăng bản sao message/buffer/replica trong thời gian này là expected nhưng vẫn cần retention.

### 8.5. Validation

Đối chiếu counts, domain invariants, referential integrity, subject/tenant mapping, permissions, retention, privacy and performance. Nếu mismatch, chỉ mở scope diagnostics cần thiết; không dump entire differing records vào CI artifact.

### 8.6. Cutover

Chuyển read/write traffic với feature flags/routing và tiêu chí go/no-go; kiểm authz/tenant isolation, stale caches, CDC lag, rollback readiness và access đến source cũ. Cutover technically successful chưa cho phép tự xóa fallback.

### 8.7. Stabilize / rollback window

Giữ only approved recovery assets, lock down old source, tránh new business writes ngoài kế hoạch, monitor drift, last consumer offsets, deletion consistency và data quality. Window có owner/expiry/exception; không kéo dài mặc định khi deadline tới.

### 8.8. Decommission / verify

Khi rollback không còn được phê duyệt và target đã verified, dừng connector/copy generation, thu hồi credentials/access, dispose staging/exports/crosswalk theo policy, reconcile backups/vendors/holds, kiểm hậu điều kiện và đóng evidence record. Không đánh dấu `DONE` chỉ vì source database không còn nhận traffic.

## 9. Bootstrap snapshots và bản sao lưu khởi tạo

### 9.1. Full vs incremental

Full snapshot dễ khởi tạo nhưng tăng footprint, processing time và blast radius. Incremental/filtered extraction có thể giảm khối lượng nhưng đòi consistency/ordering/restore plan. Quyết định dựa data scale, capabilities, SLA và privacy/data minimization, không theo thói quen.

### 9.2. Consistent snapshot

Trong DB, một exported snapshot phải có consistency semantics (MVCC/transaction boundaries, schema version, WAL/LSN markers khi phù hợp). Nếu copy nửa trước/nửa sau của một transaction, target có thể sai; checksum một file không khắc phục business consistency.

### 9.3. Encryption and key handling

Backup/snapshot encryption at rest, TLS transport, KMS policies và key lifecycle phải được thiết kế cho source/target. Không hardcode encryption password trên CLI hiển thị trong process list/CI logs; kiểm exact vendor tool flags/version.

### 9.4. Object versioning

Upload lại cùng key `migration-raw.sql.gz` có thể tạo noncurrent object versions. Xóa current version không tự purge older versions; inventory cần objectVersionRef, retention, replication và hold status.

### 9.5. Expired credentials

Migration job dùng short-lived credentials, permission scope tối thiểu, separation read/writes và cleanup. Khi cutover xong, revoke/rotate các credentials không còn cần; không để backup access key có quyền wildcard ở developer machine.

### 9.6. Recovery prerequisites

Incremental snapshots/WAL cần chain để restore; không delete arbitrary parent snapshot chỉ vì bytes lớn. Exit criteria phải xác nhận restore/recovery khả thi và retention/hold constraints trước cleanup.

### 9.7. Access verification

Test một unrelated service account hoặc wrong tenant không thể list/download snapshots. Không đủ nếu chỉ nhìn file tag `CONFIDENTIAL`; kiểm IAM/bucket policy, account boundaries và signed link exposure.

### 9.8. Evidence

Ghi snapshotRef, manifest checksum/size, source schema, encryption keyRef (không secret), createdAt, owner, retention/rollback purpose, storage location category và last verified access/expiry. Audit không chứa full raw dump.

## 10. Backfill: dữ liệu đúng nhưng không quá mức

### 10.1. Batch design

Chia source records theo stable cursors/IDs hoặc ranges với transaction snapshot/CDC boundary đã xác định, không dùng offset pagination dễ mất/nhân rows khi data thay đổi. Batch state phải idempotent và checkpointed.

### 10.2. Projection contract

```yaml
backfill_projection_contract:
  migration_ref: MIG-SYNTH-2026-017
  source_ref: COURSE-COMPLETION-v3
  target_ref: COMPLETION-TARGET-v4
  approved_fields:
    - learner_ref
    - tenant_ref
    - course_ref
    - completion_state
    - updated_at
  prohibited_fields:
    - email
    - password_reset_token
    - raw_support_note
    - guardian_phone
  tenant_scope_ref: SYNTH-TENANT-A
  retention_eligibility_ref: SOURCE-DISPOSITION-POLICY-v3
  unknown_fields: FAIL_CLOSED
```

Chỉ là policy contract minh họa. Nếu target business truly requires một field, cần đề xuất/approved change chứ không thêm `SELECT *` vào code.

### 10.3. Referential integrity

Khi copy `course_completion`, mapping `learner_ref` và `course_ref` phải đồng nhất. Trong multi-tenant migration, kiểm không gán bản ghi tenant A vào learner tenant B; classification/tenant boundaries là phần correctness và security.

### 10.4. Deduplication

Idempotent upsert theo stable business key và source version/ordering để retry không tạo duplicates. Không coi mọi duplicate là data breach, nhưng unnecessary copies có thể kéo dài retention hoặc tạo nhầm điểm/notifications.

### 10.5. Row-level errors

Invalid record có thể được xử lý qua safe error code/opaque rowRef trong restricted repair queue. Không đưa toàn raw record, contact details hoặc credentials vào shared DLQ/CI artifact để debug.

### 10.6. Backfill completeness

Total rows copied chỉ là một dimension. Cần eligible count theo tenant/time, missing/duplicate, integrity constraints, source-to-target mapping, updated/deleted records và excluded-with-reason counts. Exclusion của expired/held/deleted phải dựa policy, không tự loại bỏ ngẫu nhiên.

### 10.7. Functional equivalence

Test API behaviors, course progression/grade calculations, time zone mappings và serialization changes trong target. Một record có cùng bytes nhưng business semantics khác vẫn là migration failure.

### 10.8. Cleanup intermediate chunks

Temporary batch files/failed partitions cần owner/expiry, mã hóa, restricted processing và manifest; deletion job phải xử lý cả unfinished batches, retries, object versions và local worker scratch khi có visibility.

## 11. CDC, outbox và replication trong thời gian migration

### 11.1. CDC không phải chỉ là kênh truyền

CDC có thể đọc WAL/binlog hoặc logical changes, đưa before/after images, primary keys, transaction metadata và tombstones vào broker/connector state. Với nguồn chứa PII, messages có thể là **bản sao lịch sử** ngay cả khi target không cần toàn bộ fields.

### 11.2. Scope event data

Chọn connector/event projection hỗ trợ chính sách fields, key/header/payload; tránh đưa `learner_profile.*` sang topic chung nếu consumer chỉ cần completion status. Nếu CDC yêu cầu full row image theo engine, cần isolate topic, restrict subscribers, TTL và transform trước egress.

### 11.3. Snapshot boundary/LSN

Quy trình bootstrap + stream phải có điểm giao giữa snapshot và CDC, sao cho updates xảy ra trong quá trình copy không bị mất hoặc xử lý hai lần sai. Tùy database/connector mà có snapshot marker, log sequence number, transaction ordering; kiểm semantics cụ thể chứ không tự đoán.

### 11.4. Ordering and dedup

Sự kiện đến trễ, retry hoặc mirror có thể làm target nhận old update sau new update. Dùng source version/epoch, idempotency keys và domain consistency checks. Một event `DELETE` cũ/mới có thể thay đổi dữ liệu nhạy; không chỉ kiểm row count.

### 11.5. DLQ và retry topics

Failed events có thể chứa original raw payload, headers và stack trace. Set classification/ACL/retention cho DLQ tương ứng nguồn; ngăn retention unbounded; exceptions chỉ chứa safe codes/refs trong shared alerts.

### 11.6. Replication slots/WAL

CDC consumer lag có thể giữ WAL lâu và tăng disk/storage copy footprint. Theo dõi lag, slot state, WAL retention và capacity; **không tự drop replication slot** trong production để giải phóng bytes nếu chưa đánh giá consistency/recovery impact.

### 11.7. Old topic after cutover

Topic/connector được “disable” chưa làm retained messages, state stores, mirrored replicas, object-tiered segments hay backups biến mất. Inventory từng destination/copy; cleanup theo retention/hold và safe broker operations.

### 11.8. Replay safety

Rebuild target từ historical CDC có thể hồi sinh deleted users hoặc stale sensitive fields. Reconcile authoritative deletion/retention ledger, event schema versions và current access rules trước khi dữ liệu được phục vụ.

## 12. Dual-write, shadow reads và thời gian tồn tại của hai hệ thống

### 12.1. Dual-write làm tăng bề mặt rủi ro

Trong cửa sổ chuyển đổi, cùng personal record có thể tồn tại ở source và target cùng nhiều retries/caches. Cần chỉ định authoritative write source, conflict policy, idempotency, rollback semantics và hạn window; không để dual-write thành thiết kế vĩnh viễn không được phê duyệt.

### 12.2. Partial failures

Ghi source thành công nhưng target thất bại tạo inconsistency; ngược lại target được ghi trước source transaction commit tạo orphan. Outbox/CDC hoặc transactional coordination tùy architecture giúp giảm rủi ro, nhưng cần test retries và compensation, không hứa distributed exactly-once đơn giản.

### 12.3. Shadow reads

Để đối soát, hệ thống có thể đọc target song song nhưng không dùng response trong business path. Shadow response/debug payload có thể bị log ở APM/CI; chỉ ghi safe aggregate mismatch metrics, không raw learner profile diff.

### 12.4. Conflict ownership

Khi hai hệ thống cùng nhận writes, định nghĩa source-of-truth theo epoch/field/domain; không để “last timestamp wins” vô điều kiện nếu clocks lệch hoặc data subject deletion cần ưu tiên đặc biệt. Cross-tenant mapping phải được xác minh.

### 12.5. Rollback to old schema

Target thay format/tokenization có thể không roundtrip về old schema, đặc biệt với deleted fields hoặc hashes. Rollback plan cần functional limits, data loss windows, legal/privacy conditions và test bằng synthetic records trước cutover.

### 12.6. Read authorization drift

Old source có ACL rộng hơn target hoặc ngược lại; during dual-run, quyền phải được so theo intended roles/tenant/purpose. Shadow internal endpoint không được bypass access chỉ vì dùng cho migration.

### 12.7. Time-bound dual-run

`dualRunStart`, plannedCutover, rollbackDeadline, exception expiry và finalDecommission có owner/approver. Monitor expired windows; nếu cần gia hạn, review necessity/risks/copies thay tự thay config thêm thời gian.

### 12.8. Stop-new-copies criterion

Trước cleanup phải xác nhận producer/connector/CI/export jobs không còn tạo copies mới, nếu không việc xóa hôm nay sẽ bị recreate ngày mai. Test run một retry/error path sau cutoff và xác minh không sinh raw temp artifacts.

## 13. Dịch chuyển schema, mapping và pseudonymization

### 13.1. Schema migration không tự đòi full personal clone

Thêm column/index, split table hoặc đổi normalization có thể làm trực tiếp qua migration scripts và batch backfill trong restricted production boundary. Cân nhắc schema-first, compatibility windows và phased feature rollout.

### 13.2. Identity mapping

Một mapping `legacy_user_id → tenant_scoped_learner_ref` dùng để giữ relational integrity. Mapping có thể đảo/đối chiếu được dù target token trông random; classify như data linkable, hạn viewers và TTL theo cutover/rollback.

### 13.3. Email hashing

`SHA-256(lowercase(email))` không phải anonymization đáng tin chỉ vì bỏ dấu `@`: attacker có candidate list có thể băm đối chiếu, và stable hash cho phép join datasets. Nếu cần pseudonym, dùng purpose-scoped keyed design theo policy, quản key, không tự coi output PUBLIC.

### 13.4. Masked staging

Masking phải được đánh giá trên **actual records/fields**, rare combination, unstructured notes, timestamps, attachments và downstream log files. Đừng gọi một staging clone an toàn vì chỉ thay email và full_name.

### 13.5. Referential constraints

Thay learnerRef mà không cập nhật khóa ngoại có thể ghép điểm của hai người. Dùng deterministic mapping trong authorized vault cho migration; test FK/tenant isolation, dedup và foreign key rewrites trên synthetic edge cases.

### 13.6. Retention field migration

Old source có `created_at`, `deleted_at`, `retention_due_at`, holds và policy version. Không reset `created_at` thành thời điểm migration rồi vô tình kéo dài data retention. Source semantics phải được map rõ vào target, giữ lineage và retention triggers.

### 13.7. Classification propagation

Thêm `guardianPhone` vào target schema hoặc chuyển `support_note` sang JSON cần data dictionary/field classification và output controls trước shipping. Không đánh giá privacy compatibility chỉ từ DB schema backward compatibility.

### 13.8. Verification

Kiểm source/target schema mapping bằng safe counts/invariants và isolated synthetic PII canaries; restricted row-level inspection khi absolutely needed, không log matched values. Ghi metadata/diff version và owner.

## 14. Database-to-cloud và cross-region migration

### 14.1. Data residency và roles

Chuyển database/on-prem sang managed cloud hoặc region khác có thể thay nơi lưu, access by vendor/subprocessors và applicable transfer restrictions. Review contract/legal/region before copy; mã hóa không tự giải quyết data localization/processing role.

### 14.2. Cloud IAM

Separate source read identity, target write identity, staging transform identity, validation read-only identity và cleanup identity. Role cleanup không mặc định có quyền toàn cluster/bucket; cross-account trust cần scope condition/expiry.

### 14.3. Network boundaries

Private endpoints/VPC controls, TLS peer validation, restricted egress, allowlisted service endpoints và secret store là baseline tùy architecture. Không dùng public bucket/unauthenticated temporary HTTP server để “chuyển nhanh một lần”.

### 14.4. KMS keys

Kiểm key ownership, regional availability, target service permissions, rotation/revocation và encrypted backup restore; không copy raw keys qua clipboard/chat. Revoke key sớm có thể phá recovery; postpone phải có owner/hold/risk.

### 14.5. Cross-region copies

Replication policy, backups và disaster-recovery replicas có thể tạo copies ngoài region dự kiến. Inventory physical/logical instances và verify allowed geography. Nếu provider chỉ có attestation, ghi đúng scope bằng chứng.

### 14.6. Object storage controls

Block public access, restrictive ACL/IAM, lifecycle/TTL/versioning, integrity checks và audit events; thử truy cập bằng unauthenticated/wrong-role synthetic requests để xác minh. Tag `migration=true` không tự hạn truy cập.

### 14.7. Vendor tooling

Cloud migration/ETL service có thể cache tasks, logs, intermediate staging hoặc diagnostic dumps. Kiểm configuration, vendor retention, contract/subprocessor processing, support access và offboarding before transfer.

### 14.8. Exit review

Khi cutover, đánh giá source account, cloud access keys, network tunnel, temporary buckets, test DB, DR copies và monitoring vendor. Không coi “hết VPN kết nối” là bằng chứng đã xóa bản sao.

## 15. Tenant migration, data isolation và subject correctness

### 15.1. Tách tenant không phải chỉ đổi schema

Trong multi-tenant database, source `tenant_id` có thể nằm trong row, partition key hoặc association; target chuyển sang separate DB/schema. Migration phải xác định **tenant boundary** cho mọi tables và linked references, không chỉ WHERE một table rồi tin joins đúng.

### 15.2. Quên tenant filter

Nếu export `assessment_result` theo learnerRef nhưng không thêm tenant join constraint, cùng learnerRef giữa tenants có thể gây cross-tenant copy. Query/mapper cần verified tenant scope và composite uniqueness khi phù hợp.

### 15.3. Cross-tenant shared resources

Các bảng course catalog, media/teaching staff, shared content và enrollment links có thể dùng chung. Phải quyết policy: chia sẻ reference hay copy, tenant ownership, rights và dedup strategy. Không copy một shared instructor's private notes sang mọi tenant.

### 15.4. Data subject lifecycle

Account bị xóa, suspended, legal hold hoặc archived có different eligibility. Không lấy trạng thái hiện tại của learner mà bỏ lịch sử của grades/appeals nếu legal/contractual requirements khác; cần domain-level retention policy.

### 15.5. Synthetic tenant tests

Seed `SYNTH-TENANT-A` và `SYNTH-TENANT-B` với overlapping learner/course IDs, guardian relationships và deleted accounts. Đối chiếu không có record B trong target A; kiểm API authorization sau cutover và cache/search indexes.

### 15.6. Reports and aggregations

Sau chia tenant, một global report có thể vô tình tổng hợp PII across tenants; aggregation output cần authorized purpose/recipient và small-cell disclosure review. Chỉ cộng counts không tự anonymous.

### 15.7. Tenant-specific rollback

Rollback tenant A phải không rollback/destroy target data tenant B. Check routing, versions, ownership và deletion epochs; hold/retention phải áp đúng subject scope.

### 15.8. Evidence by scope

Ghi test outcome theo tenantRef (opaque), source/target assetRef, eligible count, excluded-by-policy count, integrity findings và remaining unknowns. Không đưa tenant user emails hay raw rows vào shared checklist.

## 16. IAM, secrets và encryption cho migration copy

### 16.1. Least privilege theo job stage

Read source, write target, observe metrics, access mapping vault, approve export và delete temporary copies là các quyền riêng. Không cấp một service account `superuser` ở cả source và target cho mọi người chỉ để migration nhanh.

### 16.2. Identity lifecycle

Đặt service identity theo migrationRef, expiry, credential rotation và allowed network context, audit actions. Giảm quyền theo phase: sau bootstrap có thể dừng full snapshot permission, trong validation chỉ read minimal aggregates; sau decommission revoke identity.

### 16.3. Secrets không đi qua artifact

Migration connection strings, JWT, KMS data keys, storage access tokens và temporary signed URLs không được ghi trong YAML committed, CLI history, CI logs hoặc error stack. Dùng secret manager/injected identities và masking logger, với test actual process output.

### 16.4. Data encryption at rest

Source/target/staging/snapshot/temp files và CI artifacts nếu có sensitive data cần at-rest protection theo policy. Tách keyRef metadata và key material; key policies phải phục vụ rotation, restore và disposition. Encryption không tự loại bỏ need-to-know controls.

### 16.5. Data encryption in transit

TLS/secure peer authentication, network isolation và validation của remote endpoint. Không disable certificate verification để giải quyết lỗi migration; một cross-region channel có thể vẫn chịu residency/contract requirements ngoài TLS.

### 16.6. Migration tool permissions

Database dump tools có thể yêu cầu quyền liệt kê schema/roles/functions hoặc đọc hàng nhạy; review granted permissions trước khi chạy, tránh `--all-databases` hay wildcard IAM. Với tool hỗ trợ encryption/compression flags, kiểm đúng phiên bản; không đoán defaults.

### 16.7. Access verification

Thử wrong-role and unauthenticated listing/download, cross-tenant source read, overwriting other tenant data, unauthorized cleanup, public artifact links bằng synthetic fixtures. Đọc successful migration job không chứng minh IAM least privilege.

### 16.8. Post-migration credential disposition

Revoke temporary roles, disable trust policies, rotate exposed/shared secrets theo risk, remove CI environment variables, expire signed links và verify attempts bị từ chối sau cutoff. Không xóa KMS keys mà còn required DR backups, trừ khi approved cryptographic erasure path thực sự phù hợp.

## 17. Logs, metrics và debug artifacts trong migration

### 17.1. Logging là một đường tạo copy

Một lỗi transform có thể in `learnerEmail`, nguyên row JSON hoặc SQL bind parameters. Error bursts nhân raw PII qua container logs, log shipper, SIEM, APM, alert tickets và vendor support. Policy cần default structured safe logs và giới hạn debug.

### 17.2. Safe logging event

```json
{
  "eventType": "MIGRATION_BATCH_REJECTED",
  "migrationRef": "MIG-SYNTH-2026-017",
  "batchRef": "BATCH-SYNTH-041",
  "tenantScopeRef": "SYNTH-TENANT-A",
  "errorCode": "SOURCE_VERSION_CONFLICT",
  "classification": "CONFIDENTIAL",
  "rawRowLogged": false,
  "observedAt": "2026-11-30T03:10:00Z"
}
```

`rawRowLogged=false` là intent; phải kiểm actual emitted logs. Opaque refs/linkability và log access vẫn cần policy.

### 17.3. Anti-pattern

```java
// Không dùng trong production migration code:
log.error("Cannot migrate learner {}", learnerEmail, exception);
// Có thể lộ email, SQL literals và stacktrace chứa payload.
```

Trong thực tế, một `exception.getMessage()` từ DB/HTTP library có thể chứa input/token; safe error code/diagnostics vault có authority tốt hơn unrestricted logger.

### 17.4. Metrics

Đo batch rows processed, eligible, failed, retried; lag, copy bytes, overdue artifacts, scan failures và missing owner. Prometheus labels chỉ dùng low-cardinality `stage,classification,error_class,environment`; không dùng learnerRef/email/path hoặc signed URLs.

### 17.5. High cardinality và nhạy cảm

`migrationRef` và `batchRef` có thể nhiều values và tiết lộ topology. Nên để exact refs trong protected event ledger, metrics aggregate theo pipeline/type; drill-down truy cập qua authenticated dashboard có audit.

### 17.6. Debug mode time-bound

Nếu cần raw forensic trace cho incident, phải có approved case, encrypted restricted storage, minimization, short TTL và cleanup. Không bật full row body logging trên toàn prod migration chỉ vì một batch lỗi; không gửi forensic samples sang public issue tracker.

### 17.7. Error response and CI reports

JUnit assertion diff, migration tests, failed query logs và screenshots có thể chứa PII. Dùng synthetic inputs, safe error codes, restricted job artifact access và retention; tests phải kiểm log payload thực tế.

### 17.8. Observation uncertainty

Zero log DLP findings khi scanner không chạy hoặc chỉ sample 1% không chứng minh no leak. Dashboard cần scan coverage/freshness, unobserved external sinks và test status, không silent PASS.

## 18. CI/CD, ETL jobs và migration control plane

### 18.1. Job manifest

Mỗi run cần `migrationRef`, `runRef`, source/target, data field contract, environment/tenant scope, identities, owner/approver, classification, expected copy types, rollback/cleanup plan, schedule và decision status.

### 18.2. Job parameters

```yaml
migration_run_contract:
  migration_ref: MIG-SYNTH-2026-017
  run_ref: RUN-SYNTH-041
  source_asset_ref: COMPLETION-SOURCE-v3
  target_asset_ref: COMPLETION-TARGET-v4
  fields_contract_ref: COMPLETION-MINIMAL-v2
  tenant_scope_ref: SYNTH-TENANT-A
  classification: CONFIDENTIAL
  stage: BACKFILL
  dry_run_uses: FULLY_SYNTHETIC_FIXTURES
  approved_service_identity_ref: MIGRATION-BACKFILL-IDENTITY
  max_copy_scope_ref: TENANT-AND-TIME-WINDOW-v2
  cleanup_policy_ref: MIGRATION-COPY-LIFECYCLE-v3
  unauthorized_new_field_action: DENY_OR_REVIEW
  review_state: APPROVED_FOR_DEFINED_STAGE
```

YAML không phải syntax native GitHub Actions/Kubernetes/AWS/Spring; executor phải enforce trusted parameters, IAM/policy and audit.

### 18.3. Pipeline stages

```mermaid
flowchart LR
    PLAN["Approve plan, fields and risk"]
    PRE["Preflight IAM/retention/copy inventory"]
    COPY["Create scoped copy"]
    LOAD["Transform and load"]
    RECON["Verify privacy + integrity"]
    CUT["Approved cutover"]
    STOP["Stop source of new copies"]
    DIS["Disposition per-copy and revoke credentials"]
    EVI["Evidence/unknowns, close migration"]
    PLAN --> PRE --> COPY --> LOAD --> RECON --> CUT --> STOP --> DIS --> EVI
```

Stages có thể chạy lặp, rollback hoặc tạm dừng; không coi diagram tuyến tính là quy trình runtime duy nhất. Policy gates phải kiểm state transitions và authority, không chỉ passing status flags.

### 18.4. Pipeline artifacts

Build/test logs, SQL dumps, CSV, Parquet, profiler heap dumps, container layer volumes và notebook checkpoints là potential data copies. Source data không được ghi vào public CI artifacts; dry-run dùng fully synthetic fixtures khi feasible.

### 18.5. Failure handling

Nếu job fail giữa upload, còn incomplete multipart object, orphan staging table hoặc half-written target. Cần idempotent retry/recovery và cleanup manifest; không tự remove dữ liệu còn thuộc backup/hold ngay khi fail.

### 18.6. Human approval

High-risk external transfer, new region, production-derived test clone, scope expansion hoặc rollback cutover yêu cầu approval theo delegated authority. Operator không tự đổi `classification=PUBLIC` hoặc `approved=true` trong job YAML để bypass.

### 18.7. Concurrency

Hai migration runs song song có thể ghi target/crosswalk và cleanup đè nhau. Lock/lease/idempotency per migrationRef/tenant, versioned checkpoints và controlled ownership, tránh job A xóa copy mà job B đang cần.

### 18.8. Artifact provenance

Lưu commit/schema/tool version, hash/checksum, source snapshot/LSN, policy/approver refs, run result và safe evidence; không serialize raw values vào plan. Reproducibility phục vụ audit nhưng không biện minh giữ production dumps mãi.

## 19. Đối soát dữ liệu: kiểm đúng mà không tạo rò rỉ mới

### 19.1. Mỗi metric chứng minh điều gì?

Row count khớp không chứng minh correct tenant mapping hoặc data values; checksum file khớp không chứng minh source/target có cùng business semantics; API smoke test pass không chứng minh mọi rare record/retention state được xử lý.

### 19.2. Layers of reconciliation

| Lớp | Kiểm tra | Hạn chế |
| --- | --- | --- |
| Volume | Eligible row count per tenant | Không phát hiện swaps có cùng count |
| Identity | Unique key/tenant association | Source/target key mapping có thể nhạy |
| Integrity | FK, domain invariants, uniqueness | Không bao mọi nghiệp vụ |
| Transformation | Field mapping, format/time zones | Có thể cần synthetic edge cases |
| Authorization | Wrong-role/tenant deny | Không chỉ compare bytes |
| Privacy | Prohibited fields/logs/access | Scanner có false negatives |
| Retention | Deleted/expired/held categories | Cần policy/law/context |
| Temporal | CDC lag/order/cutover epoch | Eventual consistency |
| Lifecycle | Old copies/versions/TTL | Vendor/backup visibility |

### 19.3. Aggregate comparison

```sql
-- Chạy riêng tại source/target protected databases, trả aggregate.
SELECT tenant_ref,
       COUNT(*) AS total_completion_rows,
       COUNT(DISTINCT learner_ref) AS distinct_learners,
       COUNT(*) FILTER (WHERE completion_state = 'FINAL')
           AS finalized_rows
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
GROUP BY tenant_ref;
```

`COUNT(DISTINCT learner_ref)` khác total attempts/records; business grain phải được định nghĩa. TenantRef thậm chí có thể linkable, chỉ hiển thị theo allowed roles.

### 19.4. Checksums

Digest raw row content có thể giúp phát hiện mismatch nhưng stable per-person hashes có thể linkable, dictionary risk; dùng trusted in-enclave comparison, purpose-scoped keyed digests khi thiết kế phù hợp, không đưa full digests của sensitive rows vào shared report.

### 19.5. Field mappings

Một điểm `8.5/10` chuyển sang `85/100` phải được test với rounding/precision/NULL/locale; timestamps UTC vs local date phải kiểm. Dữ liệu chính xác quan trọng như data protection, đặc biệt academic outcomes.

### 19.6. Authorized row-level diagnostics

Khi aggregate mismatch, debug theo scoped batch/tenant trong enclave có quyền, dùng safe references/redacted output và ngắn hạn. Không tạo “diff_all_personal_data.csv” làm CI artifact vô hạn.

### 19.7. Privacy correctness

Kiểm field allowlist, no unexpected PII, source retention status, tenant isolation, leaked secret/no raw payload in logs và cross-release linkability của derived aggregates khi cần. Data accuracy PASS nhưng privacy FAIL vẫn không cho cutover/sharing.

### 19.8. Cutover acceptance

Một release gate cần tách `SOURCE_INTEGRITY_PASS`, `TARGET_INTEGRITY_PASS`, `AUTHORIZATION_PASS`, `PRIVACY_CONTROL_PASS`, `ROLLBACK_READY`, `RETENTION_PLAN_APPROVED` và `COPY_INVENTORY_COVERAGE`; khi unknown critical, HOLD/REVIEW, không ép thành một số 100%.

## 20. Cutover: tiêu chí go/no-go và bản sao hợp lệ trong rollback window

### 20.1. Trước cutover

Đối soát source/target theo defined eligible scope, monitor CDC lag, check tenant authorization, verify feature flag/routing, schema version, DR/backup ability, privacy/retention contracts và active migration credentials. Data owner/systems/security/pháp lý khi cần nắm residual risks.

### 20.2. Commit point

Xác định source-of-truth tại một cutover epoch: hệ thống nào nhận writes, CDC streams đang đi chiều nào, cache invalidation và consumer offsets. Không cho old and new systems cùng xử lý user deletion requests trái quy tắc.

### 20.3. Rollback window purpose

Một rollback snapshot/source read-only có thể được giữ trong **approved time-bound window** để xử lý failure; không tự coi đó là hoạt động kinh doanh vĩnh viễn. Định nghĩa expiry theo sự kiện, owner, backup dependencies và incident/legal holds.

### 20.4. Restrict old system

Sau traffic cutover, giới hạn network/IAM truy cập old source, disable unnecessary write paths/exports, audit read access. Old source có thể chưa xóa do rollback but should not be an unofficial analytics datasource.

### 20.5. Monitor post-cutover

Các chỉ số: data divergence, wrong-tenant attempts, unexpected source writes, stale cache reads, CDC lag, deleted subject resurfacing, duplicate notifications, migration job copy creation after cutoff.

### 20.6. Rollback decision

Rollback không đơn thuần re-point DNS. Cần xem target-only writes, schema incompatibility, missed deletions, service credentials, data subject requests và old copy classification. Decision owner phải rõ, bằng chứng lưu safe.

### 20.7. Exit rollback window

Chỉ đóng khi các stability/error budgets, domain correctness, backup/restore tests, pending incidents/holds và authorized sign-off đạt. Nếu rollback period phải gia hạn, ghi exception có scope/expiry và review thêm copy exposure.

### 20.8. Prepare decommission

Freeze creation of new snapshots/exports, catalogue remaining versions/replicas, schedule per-target disposition, remove temporary identities after safe handoff, keep minimal evidence with policy-specific retention. Không tuyên bố CLEANUP_COMPLETE trước readback/verification.

## 21. Retention và expiry của temporary migration copies

### 21.1. “Temporary” phải có mốc kết thúc

Mỗi copy cần **expiry trigger**, policy version và người chịu trách nhiệm: snapshot bootstrapping khi backfill verified, migration mapping sau rollback window, failed batch artifacts sau case closure, old source sau approved decommissioning; exception/hold có quy tắc riêng.

### 21.2. Duration không suy từ classification

Nhãn CONFIDENTIAL/RESTRICTED xác định handling baseline, không cho biết phải lưu 7/30/90 ngày. Retention phụ thuộc purpose, data category, cutover/rollback event, legal/contractual obligations, incident hold, recovery dependencies và vendor settings.

### 21.3. Mốc thời gian

```text
createdAt                 When copy first materialized
lastUsedAt                Last verified use for approved migration purpose
cutoverAt                 Traffic/writes switch point
rollbackWindowEndsAt      Approved fallback decision deadline
dispositionDueAt          Policy-derived cleanup/hold review
dispositionRequestedAt    Cleanup command accepted/scheduled
verifiedAt                Tested scoped postcondition
```

Không reset `createdAt` vì file được renamed, moved hoặc re-uploaded. Không suy `lastUsedAt` từ một object access event chưa có đủ audit coverage.

### 21.4. Event-triggered expiry

Một rule có thể là “sau khi cutover accepted, rollback window kết thúc, no active hold, và backups theo DR đã an toàn”. Phải resolve các conditions thành trạng thái testable và due time; không gắn TTL ngắn tùy ý phá recovery.

### 21.5. Legal/preservation hold

Hold có authority, scope, start/end/review, limited use và access controls. Nó có thể tạm hoãn disposition một phần nhưng không cho phép unrestricted analytics/AI training. Khi hold release, policy được đánh giá lại; không giữ vĩnh viễn do quên update trạng thái.

### 21.6. Multiple purposes

Một snapshot được dùng vừa cho rollback vừa cho legal hold: cần ghi hai obligationRefs với giới hạn riêng, không simply delete khi một purpose hết. Nhưng không được tiếp tục dùng snapshot cho development khi chỉ còn hold cho evidence.

### 21.7. Archived copies

Cold storage tier chỉ thay cost/latency, không xóa data, không thay classification hoặc privacy requirements. Nếu bản tạm được chuyển sang archive, cần purpose/retention/restore guard và có thể cần review vì “temporary” đã đổi thành long-term.

### 21.8. Overdue management

Theo dõi `EXPIRY_DUE`, `OVERDUE`, `HOLD_ACTIVE`, `DISPOSITION_REQUESTED`, `VERIFIED_IN_SCOPE` và `UNKNOWN`. Unapproved overdue high-risk copy có thể cần restrict access ngay trong khi review; tránh auto-delete khi evidence/DR chain chưa được xác minh.

## 22. Cleanup plan: xóa bản tạm nhưng không xóa sai nguồn

### 22.1. Trước khi cleanup

Kiểm authoritative source/target, cutover status, rollback capability, legal holds, data subject rights, retention policies, pending reconciliation issues và other workloads using copy. Không xóa nhầm target database mới hoặc backup còn cần cho DR.

### 22.2. Stop producers first

Dừng job snapshot/backfill, CDC staging exports, scheduled reports, CI artifact creation, debug logging và vendor sync tương ứng **trước** khi disposal, nếu không copies có thể được tái tạo sau cleanup. Nhưng không stop production CDC business stream nếu migration-specific connector mới là đối tượng cần tắt.

### 22.3. Target inventory

Lập danh sách:

- Staging databases/tables/volumes và local workdirs.
- Object keys **và versions**, incomplete uploads, replication destinations.
- Broker topics/segments/state stores/DLQ với retention semantics.
- Backups/PITR snapshots/archived logs.
- CI artifacts, test reports, notebooks, screenshots.
- Query results, BI extracts, caches và search indexes.
- Secret stores/temp credentials, signed URLs, shared-drive downloads.
- Vendor processors/subprocessors/offline recipients.

Không dùng một `rm -rf` trên prefix khi chưa có inventory và dependency review; hành động xóa không thể tự khôi phục có thể phá DR/legal evidence.

### 22.4. Scoped disposition

Yêu cầu theo `migrationRef,copyRef,storageVersionRef,tenantScope,policyVersion,authorizedActor`. Executor phải kiểm deletion authority, retention/hold status, current owner/target mapping và safe boundaries. Không nhận unrestricted bucket/prefix từ user-supplied request.

### 22.5. Idempotency

Retry cleanup sau timeout phải không xóa asset ngoài scope hoặc báo failure giả khi đã xử lý. Dùng dispositionRef/operation state và read-after-write verification khi storage semantics cho phép, phân biệt 404 đúng scope với permission issue.

### 22.6. Soft delete

Soft delete/tombstone/TTL ở live DB có thể chỉ ẩn object; historical versions/replicas/backups vẫn còn. Các trạng thái phải rõ `LOGICAL_DELETE_APPLIED`, `TARGET_NOT_RETRIEVABLE`, `BACKUP_EXPIRY_PENDING` thay Boolean `deleted=true` chung.

### 22.7. Credentials and crosswalk

Sau cleanup data, kiểm temp service identities, stored connection strings, ID mapping tables, token vault access, signed URLs và old BI dashboards. Credential revoke không xóa copies; data purge không tự ngăn accounts còn tạo lại copies.

### 22.8. Approval to close

Owner/DBA/security/privacy/DR reviewers theo risk xác nhận postconditions/known residuals. Kết thúc có thể là `CLOSED_WITH_DOCUMENTED_BACKUP_ASSURANCE` hoặc `PARTIAL_VERIFICATION` chứ không hứa physical purge từ vendor snapshots không quan sát được.

## 23. Deletion/retention verification và anti-resurrection

### 23.1. Four evidence categories

| Evidence type | Có thể khẳng định | Không tự khẳng định |
| --- | --- | --- |
| API acknowledgement | Lệnh nhận/xếp hàng | Physical purge xong |
| Scoped readback | Không truy xuất được qua role/path cụ thể | Mọi backups/offline copies đã mất |
| Provider lifecycle/attestation | Cam kết/quan sát theo scope provider | Các external recipients khác cũng đã xóa |
| Restore/replay test | Data deletion được áp trong path tested | Mọi restore mode và vendor backups đều safe |

### 23.2. Per-target states

```text
ACTIVE_APPROVED
  → DISPOSITION_DUE
  → DISPOSITION_REQUESTED
  → EXECUTION_ACKNOWLEDGED
  → VERIFYING
  → VERIFIED_NON_RETRIEVABLE_IN_SCOPE

Alternative:
  HOLD_ACTIVE | BACKUP_EXPIRY_ASSURED | PARTIAL
  UNKNOWN | FAILED | BLOCKED_BY_DEPENDENCY
```

Không cho API 202 tự nhảy từ REQUESTED sang VERIFIED. Không suy scanner permission denied nghĩa object không còn.

### 23.3. Verify object versions

Nếu storage có versioning, listing current objects không đủ. Cần version-aware inventory/retention policy, replicated versions và legal hold semantics. Với immutable objects, xác minh expiry/hold/restricted use và vendor assurance, không cố override legal immutability.

### 23.4. Verify staging databases

Kiểm authorized DB instance/table/storage volumes không còn accessible data theo expected state; xem replicas/backups/migration snapshots riêng. Drop staging DB có thể để lại WAL/history trong backups tới expiry; status đúng phải có scopes/limitations.

### 23.5. Verify CDC streams

Tombstone, log compaction và retention có độ trễ/cơ chế riêng; mirror/tiered storage/state stores có thể còn. Cleanup topic không được phá unrelated consumers và DR; test messages/data absent theo exact scope/epoch khi được phép.

### 23.6. Restore anti-resurrection

Một full backup trước deletion có thể chứa records đã được xử lý ở source sau backup. Restore vào quarantine, apply authoritative deletion ledger/hold/retention and current authz before serving. Test synthetic deleted learner not reappearing in API/search/analytics.

### 23.7. Offline copies

Downloaded CSV hoặc email attachments không nhất thiết revoke từ xa. Track recipients/transfer logs/contract follow-up, ghi `UNKNOWN_OFFLINE_COPY` hoặc assurance status, không điền zero. Incident/legal review khi sensitive unapproved transfers xảy ra.

### 23.8. Closing evidence

Kết quả nên có copyRef, version/scope, desired postcondition, evidence method/date/actor, verified/unknown/hold state, outstanding owner. Không lưu raw PII trong evidence report nếu safe references đủ.

## 24. SQL: schema inventory cho temporary copies

### 24.1. Catalog khác database nguồn

Inventory ghi metadata của copies, **không cần lưu toàn learner rows**. Tách `migration_run`, `migration_copy_asset` và `migration_copy_observation` giúp theo dõi version, ownership, purpose, size, state và evidence. Schema dưới đây minh họa.

### 24.2. DDL PostgreSQL

```sql
CREATE TABLE migration_run (
    migration_ref          VARCHAR(160) PRIMARY KEY,
    source_ref             VARCHAR(160) NOT NULL,
    target_ref             VARCHAR(160) NOT NULL,
    owner_ref              VARCHAR(160) NOT NULL,
    policy_ref             VARCHAR(160) NOT NULL,
    run_state              VARCHAR(64) NOT NULL,
    approved_at            TIMESTAMPTZ,
    cutover_at             TIMESTAMPTZ,
    rollback_deadline_at   TIMESTAMPTZ,
    created_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE migration_copy_asset (
    copy_ref              VARCHAR(160) PRIMARY KEY,
    migration_ref         VARCHAR(160) NOT NULL
                          REFERENCES migration_run(migration_ref),
    source_asset_ref      VARCHAR(160) NOT NULL,
    destination_ref       VARCHAR(160) NOT NULL,
    copy_type             VARCHAR(64) NOT NULL,
    classification_label  VARCHAR(40) NOT NULL,
    purpose_ref           VARCHAR(160) NOT NULL,
    owner_ref             VARCHAR(160) NOT NULL,
    field_contract_ref    VARCHAR(160),
    retention_policy_ref  VARCHAR(160) NOT NULL,
    disposition_state     VARCHAR(64) NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    due_at                TIMESTAMPTZ,
    asset_version         BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE migration_copy_observation (
    observation_ref       VARCHAR(160) PRIMARY KEY,
    copy_ref              VARCHAR(160) NOT NULL
                          REFERENCES migration_copy_asset(copy_ref),
    scan_ref              VARCHAR(160) NOT NULL,
    observed_at           TIMESTAMPTZ NOT NULL,
    object_version_ref    VARCHAR(160),
    logical_bytes         BIGINT,
    physical_bytes        BIGINT,
    observation_status    VARCHAR(64) NOT NULL,
    evidence_ref          VARCHAR(160)
);

CREATE INDEX idx_mig_copy_due
    ON migration_copy_asset(disposition_state, due_at);

CREATE INDEX idx_mig_copy_obs
    ON migration_copy_observation(copy_ref, observed_at DESC);
```

Migration metadata schema là minh họa; production cần constraints/enums, tenant scoping, legal hold and approval tables, non-null/size validations, unique scan/version semantics, audit immutability, access grants và retention cho catalog.

### 24.3. Tìm orphan/overdue candidates

```sql
SELECT c.copy_ref, c.migration_ref, c.copy_type,
       c.classification_label, c.owner_ref,
       c.disposition_state, c.due_at
FROM migration_copy_asset c
WHERE c.disposition_state IN ('ACTIVE_APPROVED', 'REVIEW_DUE')
  AND c.due_at < NOW()
ORDER BY c.due_at, c.copy_ref;
```

Query chỉ tạo **candidate list**; phải join/evaluate holds và recovery dependencies trước khi cho phép delete. Missing due_at không xuất hiện trong filter, cần rule riêng.

### 24.4. Missing metadata

```sql
SELECT copy_ref, migration_ref, copy_type, destination_ref
FROM migration_copy_asset
WHERE owner_ref = ''
   OR purpose_ref = ''
   OR retention_policy_ref = ''
   OR classification_label IN ('UNKNOWN', 'UNCLASSIFIED');
```

DDL NOT NULL không cấm empty string; production nên dùng CHECK constraints/validated refs. Query không phát hiện copies **chưa được discover**; cần reconcile actual storage inventory.

### 24.5. Observation coverage

Liên kết last successful scanRun/observation status với active copies; missing permissions/scan outages phải mark stale/unknown, không tự chuyển `disposition_state=VERIFIED`. Một object có nhiều versions cần key/version identity riêng.

### 24.6. Security

Chỉ cho authorized migration reviewers đọc exact destinationRefs/tenants. Không lưu signed URLs/raw file paths chứa email; dùng opaque IDs và protected mapping. Catalog history cần audit/retention, không thành privacy leak mới.

### 24.7. TTL source-of-truth

`due_at` có thể được tính từ cutover/rollback/hold/contract rules và policy version. Không cho job retry reset dueAt hoặc do UI edit làm mất nghĩa retention.

### 24.8. Disposition ledger

Nên có bảng sự kiện `disposition_requested`/`target_ack`/`verified` với operationRef, authority, evidenceMethod, scope và outcome; không biến một update metadata row thành bằng chứng target storage đã xóa.

## 25. SQL: nguồn dữ liệu và phép kiểm migration an toàn

### 25.1. Source structure

Để chuyển bảng học tập, xác định khóa nghiệp vụ, tenant, status, source updated/deleted epochs, retention eligibility và foreign keys. Không dùng `SELECT *` hay dump full course/learner data ngoài authorized source trust boundary.

### 25.2. Sample migration projection

```sql
-- Ví dụ read-only eligibility query trong trusted migration process.
SELECT c.tenant_ref,
       c.learner_ref,
       c.course_ref,
       c.completion_state,
       c.updated_at
FROM learning.course_completion c
WHERE c.tenant_ref = :approved_tenant_ref
  AND c.updated_at < :snapshot_cutoff
  AND c.disposition_state = 'ACTIVE';
```

Điều kiện `disposition_state='ACTIVE'` là giả định data model của ví dụ, không thể copy y nguyên nếu schema thực không có cột này. Eligibility phải review cả holds/retention/business semantics.

### 25.3. Scoped reconciliation count

```sql
SELECT tenant_ref,
       COUNT(*) AS eligible_rows,
       COUNT(DISTINCT learner_ref) AS distinct_learners,
       COUNT(*) FILTER (WHERE completion_state = 'FINAL')
         AS final_states
FROM learning.course_completion
WHERE tenant_ref = :approved_tenant_ref
  AND updated_at < :snapshot_cutoff
  AND disposition_state = 'ACTIVE'
GROUP BY tenant_ref;
```

Chạy tương ứng trên target theo mapping (có thể table names khác). Row count bằng nhau chưa bảo đảm mapping đúng hay deleted records không bị migrate.

### 25.4. Cross-tenant integrity

Nếu target dùng khóa composite:

```sql
-- Illustrative orphan check in a tenant-scoped target schema.
SELECT COUNT(*) AS invalid_tenant_learner_links
FROM target.course_completion c
LEFT JOIN target.learner_profile l
  ON l.tenant_ref = c.tenant_ref
 AND l.learner_ref = c.learner_ref
WHERE l.learner_ref IS NULL;
```

Zero orphans chỉ là một constraint; cần thêm unique business keys, authorization tests, cross-tenant forbidden joins, data quality và semantics of intentionally deleted profiles.

### 25.5. Timestamp precision

Thay đổi precision/time zone có thể làm ordering/retention trigger sai. So source/target theo normalized time semantics, không chỉ text equality; các test phải bao gồm daylight saving/time zone nếu nghiệp vụ liên quan.

### 25.6. Checksums không tự an toàn

Một stable digest của toàn row có thể giúp debug nhưng có nguy cơ linkable nếu người khác có candidate data. Chạy comparison trong enclave/DB; báo aggregated mismatches và protected evidence refs, tránh xuất list hashes per learner vào CI.

### 25.7. Snapshot consistency

Nếu source thay đổi trong lúc copy, query count tại T1 và target count tại T2 có thể chênh lệch hợp lệ. Ghi snapshot marker/cutover epochs và CDC lag, không kết luận “lost data” trước khi đồng bộ context.

### 25.8. No destructive SQL as validation

Không chạy `TRUNCATE`/`DROP DATABASE` chỉ để thấy giảm bytes khi chưa approved. Test deletion trên synthetic/staging có quyền; cleanup thật phải qua scoped disposition workflow và verified dependencies.

## 26. Java/Spring Boot: trạng thái copy và policy gate

### 26.1. Đừng cho controller tự quyết cleanup

Một REST endpoint nhận `migrationRef` và `delete=true` từ client rồi tự `DROP DATABASE` là anti-pattern. Cần verified identity, owner/authority, purpose/hold/rollback checks, exact copyRef/version, executor scope và postcondition verification. Ví dụ sau là domain sketch, không tự thực thi hủy dữ liệu.

### 26.2. Types minh họa

```java
package com.example.learning.migration;

public enum MigrationCopyState {
    ACTIVE_APPROVED,
    DISPOSITION_DUE,
    DISPOSITION_REQUESTED,
    EXECUTION_ACKNOWLEDGED,
    VERIFYING,
    VERIFIED_NON_RETRIEVABLE_IN_SCOPE,
    HOLD_ACTIVE,
    BLOCKED_BY_DEPENDENCY,
    PARTIAL,
    UNKNOWN,
    FAILED
}
```

Không dùng enum ordinal để suy thứ tự hoặc quyền. States có nhánh, không phải mọi transition tăng tuyến tính.

### 26.3. Copy record

```java
package com.example.learning.migration;

import java.time.Instant;

public record GovernedMigrationCopy(
        String copyRef,
        String migrationRef,
        String sourceRef,
        String destinationRef,
        String fieldContractRef,
        String classification,
        String purposeRef,
        String retentionPolicyRef,
        String ownerRef,
        MigrationCopyState state,
        Instant createdAt,
        Instant dispositionDueAt
) {}
```

Record không chứa raw learner data, nhưng source/destination refs có thể tiết lộ topology; protected registry cần authz. Missing/unknown fields phải được validate.

### 26.4. Decision response

```java
package com.example.learning.migration;

public record DispositionDecision(
        boolean allowed,
        String safeReasonCode,
        String policyVersionRef
) {}
```

Một Boolean chỉ đủ minh họa. Production decision có thể gồm `REVIEW_REQUIRED`, obligations, target/version constraints, hold state, approvalRef và retry/window semantics.

### 26.5. Policy boundary

```java
package com.example.learning.migration;

public interface MigrationDispositionPolicy {
    DispositionDecision evaluate(
            VerifiedMigrationPrincipal principal,
            GovernedMigrationCopy copy,
            TrustedRetentionAndHoldContext context);
}
```

`VerifiedMigrationPrincipal` và `TrustedRetentionAndHoldContext` là app-specific types; chúng phải được backend xây từ authenticated identity, current policy/hold/DR registry, không client-supplied flags.

### 26.6. Service outline

```java
package com.example.learning.migration;

public final class MigrationCopyDispositionService {
    private final GovernedCopyRegistry registry;
    private final MigrationDispositionPolicy policy;
    private final ScopedDispositionScheduler scheduler;

    public MigrationCopyDispositionService(
            GovernedCopyRegistry registry,
            MigrationDispositionPolicy policy,
            ScopedDispositionScheduler scheduler) {
        this.registry = registry;
        this.policy = policy;
        this.scheduler = scheduler;
    }

    public DispositionReceipt requestDisposition(
            VerifiedMigrationPrincipal principal,
            String copyRef) {
        GovernedMigrationCopy copy =
                registry.requireCurrentCopy(copyRef);
        TrustedRetentionAndHoldContext context =
                registry.requireCurrentRetentionContext(copyRef);

        DispositionDecision decision =
                policy.evaluate(principal, copy, context);
        if (!decision.allowed()) {
            return DispositionReceipt.denied(
                    decision.safeReasonCode());
        }
        // Enqueue only a scoped, idempotent operation.
        // Completion/verification belongs to a separate workflow.
        return scheduler.enqueueVerifiedScope(copy, decision);
    }
}
```

**Code minh họa kiến trúc, không phải code production có thể biên dịch ngay**: các interface/classes `GovernedCopyRegistry`, `ScopedDispositionScheduler`, `DispositionReceipt` chưa được cung cấp. Production cần atomic version checks, typed authz, idempotent operations, events/audits, timeouts, holds, recovery and actual deletion executor.

### 26.7. TOCTOU và race

Giữa policy evaluate và enqueue, hold hoặc cutover status có thể đổi. Scheduler/executor phải revalidate current asset/policy/hold version ở thời điểm tác động, không chấp nhận stale ALLOW từ một request cũ.

### 26.8. Completion semantics

`enqueueVerifiedScope` chỉ xếp lịch, không gọi `VERIFIED`. Một verifier độc lập hoặc callback evidence cần kiểm actual target state theo storage semantics, object versions và downstream copies; status UNKNOWN nếu không đủ visibility.

## 27. Observability: copy growth, overdue và visibility

### 27.1. Đo ba lớp

**Logical copies** (datasets/staging tables), **physical copies/versions** (snapshots, WAL, replicas, object versions) và **sensitive exposure surfaces** (roles, recipients, regions). Một storage spike do DR có thể hợp lệ; một small CSV public có risk cao.

### 27.2. Metrics custom

```text
migration_copy_active_assets
migration_copy_observed_bytes
migration_copy_created_total
migration_copy_overdue_assets
migration_copy_disposition_requested_total
migration_copy_disposition_verified_total
migration_copy_inventory_scan_failures_total
migration_copy_unapproved_recipient_findings_total
migration_cdc_lag_seconds
migration_backfill_failed_batches_total
migration_restore_deleted_record_findings_total
```

Các tên trên là **metrics minh họa phải tự instrument**, không phải default metrics của Spring Boot/Prometheus/Kafka. Chọn counter/gauge theo semantics, tránh per-learner labels.

### 27.3. Active vs created

`migration_copy_created_total` là counter events tích lũy, có reset khi restart; không bằng số active assets. `migration_copy_active_assets` là gauge snapshot và có thể giảm vì scan failure, nên cần scanner health/freshness.

### 27.4. PromQL example: creation rate

```promql
sum by (copy_type) (
  rate(migration_copy_created_total[15m])
)
```

Số kết quả là events/giây ước lượng trong cửa sổ, không phải copy count. Instrumentation phải idempotent nếu retries có thể double-count created events.

### 27.5. PromQL example: overdue

```promql
sum by (classification,copy_type) (
  migration_copy_overdue_assets
)
```

Collector đã phải phân biệt hold/approved recovery retention với truly overdue, không tính mọi held copy như vi phạm cần auto-delete.

### 27.6. Scan failures

```promql
sum by (surface) (
  increase(migration_copy_inventory_scan_failures_total[1h])
)
```

Nếu scanner 403 hoặc vendor API unavailable, alert mất visibility; không biến `observed_bytes=0` thành bằng chứng target sạch.

### 27.7. Growth baseline

Backup mỗi ngày, dual-run 24h, CDC replay batch và migration retry có expected windows. Monitor actual copies vs declared plan, new recipients/regions, missing TTL, unclassified fields và creation after cutover; không alert chỉ vì “bytes tăng 10%” chung.

### 27.8. Cardinality and privacy

Metrics labels dùng `stage,copy_type,classification,environment,risk_tier`, không `email,learner_ref,file_path,signed_url,raw_snapshot_id`. CopyRef/tenantRef cần protected inventory; metric report phải có source/coverage date.

## 28. Third-party, vendor migration tools và exported copies

### 28.1. Data transfer authorization

Một vendor có thể cần hỗ trợ schema mapping hoặc verification, nhưng không tự có quyền nhận full raw source. Contract/purpose/processing role, approved fields, access, region, subprocessor list, retention/return/deletion và support logs phải review trước khi gửi.

### 28.2. Transfer ledger

```json
{
  "transferRef": "TRANSFER-SYNTH-017",
  "migrationRef": "MIG-SYNTH-2026-017",
  "sourceRef": "COURSE-COMPLETION-v3",
  "recipientRef": "APPROVED-MIGRATION-PROCESSOR",
  "fieldContractRef": "COMPLETION-MINIMAL-v2",
  "purposeRef": "TARGET-SCHEMA-VALIDATION",
  "classification": "CONFIDENTIAL",
  "policyVersionRef": "MIGRATION-COPY-HANDLING-v3",
  "transferState": "AUTHORIZED",
  "rawDataInLedger": false
}
```

Đây là manifest minh họa; một `AUTHORIZED` metadata không chứng minh external endpoint/config đúng, vì vậy phải test outbound fields/authz và network destinations.

### 28.3. Vendor temporary storage

Managed ETL/migration platform có thể tạo job staging, checkpoint, connector logs, cloud object snapshots, restored DB hoặc incident diagnostics. Không khẳng định mọi vendor lưu mọi thứ; xem actual service version, account settings, DPA, region/backup policy.

### 28.4. Subprocessors

Một processor có thể ủy quyền cho cloud storage/support monitoring bên khác; privacy/security review phải theo downstream disclosures và contractual obligations. Customer dashboard có thể không thấy physical storage; ghi `ATTESTED/UNKNOWN` thay tự điền 0.

### 28.5. Offboarding

Sau migration: stop transfers, revoke credentials, close support sessions, request deletion/return, track backups/archival retention, hold exceptions và evidence. API key revoke không đồng nghĩa vendor đã xóa internal logs/copies.

### 28.6. Offline reports

Consultant tải reconciliation CSV hoặc screenshots có thể giữ local copies; dù shared-drive link hết hạn, downloads có thể còn. Giảm data gửi từ đầu, use secure workspace, watermark/ACL hợp lý, record recipient obligations, do not promise impossible revocation.

### 28.7. Changes in contract/config

Vendor chuyển region hoặc bật auto diagnostics/raw payload capture trong thời gian migration phải trigger review. Không coi DPA ký từ năm trước đủ nếu actual product terms/subprocessors/settings đã đổi.

### 28.8. Evidence class

Đặt `OBSERVED_TARGET_DELETION`, `VENDOR_ATTESTED_RETENTION`, `CONTRACT_ASSURED`, `UNKNOWN_OFFLINE_COPY` rõ ràng; chỉ khẳng định trong scope verified, không nói “100% physical purge” khi vendor backup internal không quan sát được.

## 29. Legal, privacy và business obligation trong migration

### 29.1. Migration không mở mục đích mới

Chuyển DB từ system A sang B không tự hợp pháp hóa việc dùng học viên records để train AI, bán dữ liệu, tạo marketing profile hoặc chia sẻ với vendor ngoài purpose. Mọi secondary use cần assessment/approval riêng.

### 29.2. Data processing roles

Controller/processor/subprocessor và jurisdiction implications phụ thuộc actual activity/contract. Classification và technical controls giúp thực thi nhưng không tự quyết vai trò pháp lý; cần privacy/legal review nơi applicable.

### 29.3. Retention/legal hold

Old source record có nghĩa vụ giữ, hoặc dữ liệu phải xóa theo purpose/rights khi applicable. Migration không nên reset retention clocks/automatically override legal hold. Tách preservation copy với normal business use.

### 29.4. Data subject rights

Một yêu cầu truy cập/sửa/xóa/giới hạn xử lý tới trong rollback window: authoritative request handling phải được áp cho cả relevant source/target/copies. Không để deletion processed ở target rồi old snapshot phục hồi record trước khi reconcile.

### 29.5. Accuracy obligations

Grade records, appeals, certificates và account status cần integrity/accuracy; checksum storage không chứng minh semantic mapping hoặc access correct. Một wrong-tenant copy là security/privacy issue đồng thời integrity issue.

### 29.6. Sensitive minors/guardians

Learning platform có thể chứa dữ liệu của học viên và người giám hộ; obligations tùy bối cảnh/luật. Không dùng một learner account deletion flag để xóa/giữ mọi dữ liệu của guardian, instructor hoặc người thứ ba trong support text.

### 29.7. Cross-border transfers

Cloud region mới/vendor tool có thể đưa dữ liệu qua quốc gia khác. Review applicable restrictions, processing agreements, data localization và security before transfer; encryption at rest/in transit không tự giải quyết hết điều kiện.

### 29.8. No universal deadlines

Bài không đặt thời hạn 30/90 ngày cho migration copies như chuẩn pháp lý chung. Actual retention/notice/deletion windows phải được xác định theo policy, luật, hợp đồng, risk/DR requirements và documented authority.

## 30. Sự cố migration copy: phân biệt copy growth với data exposure

### 30.1. Incident triggers

Một restricted dump xuất hiện trên public bucket, credentials nằm trong logs, vendor không được duyệt nhận full gradebook, staging DB mở tới broad subnet, cross-tenant records bị copy hoặc old source tạo unauthorized exports sau cutover đều cần security/privacy triage.

### 30.2. Đánh giá evidence

Storage object accessible publicly chứng minh khả năng truy cập, không tự chứng minh đã có download; access logs có thể incomplete. Scanner finds synthetic canary khác actual PII; error 404 wrong role không chứng minh object gone.

### 30.3. Incident workflow

```mermaid
flowchart TD
    ALERT["Unexpected copy, access or sensitive field alert"]
    CONTAIN["Stop new copies, restrict exposure"]
    QUAL["Validate data class, actual access and telemetry"]
    TRACE["Map source, copies, recipients, versions"]
    HOLD["Check preservation, DR and legal constraints"]
    FIX["Fix pipeline/ACL/fields; scoped disposition"]
    VERIFY["Verify postconditions and restore/replay"]
    CLOSE["Record evidence, unknowns, owners, regression tests"]
    ALERT --> CONTAIN --> QUAL --> TRACE --> HOLD --> FIX --> VERIFY --> CLOSE
```

Trong incident đang rò, containment có thể cần trước khi hoàn tất diagnostic; preserve minimum evidence theo process, tránh xóa forensic logs/hold data bừa bãi.

### 30.4. Immediate controls

Block public object access, shorten/revoke exposed links, disable raw DEBUG/TRACE, quarantine staging, pause unapproved vendor egress và rotate compromised credentials theo risk. Không drop production recovery infrastructure khi chưa đánh giá.

### 30.5. Scope

Từ `migrationRef` xác định active copies, old versions, access paths, downloaded exports, Kafka retained streams, cloud regions và vendors. Không đưa raw records vào public incident issue để “chứng minh có người bị ảnh hưởng”.

### 30.6. Data subject impact

Xác định categories, plausible linkability, number/scope of affected subjects khi có evidence, who could access, confirmed accesses và legal/contractual notices nếu applicable. Báo cả uncertainty, không suy breach confirmed từ một isolated detection pattern.

### 30.7. Recovery

Sửa source-of-copy pipeline, ACL/authorization, field minimization và required retention, verify target correctness/access. Nếu rollback cần thiết, đảm bảo deleted subjects/holds và tenant boundaries không bị phá; theo dõi copy growth sau retry.

### 30.8. Postmortem

Đặt data contract/CI gates, lifecycle tags & enforced TTL, short-lived identities, safe logging, inventory coverage, deletion/restore tests và explicit owner/expiry từ đầu. Một incident đã close phải để lại kiểm thử tái diễn được bằng synthetic canaries.

## 31. Case study A: production clone dùng để test migration tồn tại quá hạn

### 31.1. Bối cảnh

Nhóm phát triển chuyển schema của hệ thống quản lý tiến độ từ monolith PostgreSQL sang service mới. Để test performance, họ dump toàn DB production vào môi trường staging, chạy script thay `email` và `full_name` bằng giá trị giả, rồi tiếp tục làm migration. Staging DB có ~500.000 records, trong đó còn `guardian_phone`, exact enrollment timestamps, rare support notes và grade history; một bản SQL dump được lưu lên bucket `migration-temp`.

### 31.2. Những assumption sai

“Đã mask hai trường nghĩa anonymous”; “test environment không cần policy production”; “bucket tên temp sẽ tự dọn”; “đã cutover là mọi snapshot hết giá trị”; “khi pipeline xanh, CI artifacts chỉ có log kỹ thuật”. Cả năm assumption đều cần verification, không có giá trị mặc định.

### 31.3. Root causes

- Chưa có approved full-data necessity/purpose.
- Script mask không kiểm QIs/free text/attachments.
- Staging credential cho developer roles quá rộng.
- Snapshot files có object versions và không có lifecycle rule.
- Failed migration test ghi raw row diff trong CI artifact.
- Không có owner/disposition plan/rollback deadline cho raw dump.
- Source/target classification tags không được propagate tới test copy.

### 31.4. Risk matrix synthetic

| Asset | Nhãn/source risk | Exposure | Action |
| --- | --- | --- | --- |
| Production source | CONFIDENTIAL/RESTRICTED mix | Restricted prod | Maintain normal policies |
| Full SQL dump | Same sensitive contents | Migration bucket | Restrict + policy review |
| Masked staging DB | Still linkable | Developer access | Quarantine/review |
| CI assertion artifact | Raw error rows | CI broad viewers | Contain + safe cleanup |
| Old object versions | Historical originals | Storage versions | Inventory expiry/holds |
| Local developer copy | Unobserved | Potential unmanaged | Incident/access assessment |

Các mức/role chỉ để minh họa; thực tế phải xác minh fields, access, contract and risk.

### 31.5. Remediation

1. Stop additional full clones và hạn staging/bucket access.
2. Xác định exact source, objects/versions, CI/download copies và recipients.
3. Chọn fully synthetic fixtures hoặc minimal production-derived protected subset nếu legitimate requirement.
4. Khi cần mask, test uniqueness/linkage/free text và actual downstream logs.
5. Đặt owner, TTL/hold, retention, deletion verification per copy.
6. Revoke temporary credentials sau khi rollback/DR requirement hết.
7. Kiểm restore/test pipelines không recreate raw dump.
8. Document unknown offline copies và follow-up.

### 31.6. Acceptance tests

```text
New routine integration tests: synthetic fixtures only
Full production clone job: disabled unless explicitly authorized
Staging access: scoped, time-bound and audited
SQL dump current/noncurrent versions: inventoried
CI failures: do not print raw student values
Rollback/DR dependencies: reviewed before disposal
Old copies: verified/held/unknown per target
```

### 31.7. Utility trade-off

Synthetic test data có thể thiếu rare query distributions; nếu performance mục tiêu cần real cardinalities, cân nhắc generated synthetic distributions/production-safe aggregate statistics hoặc approved restricted load test theo policy, thay vì copy raw notes/contact fields.

### 31.8. Bài học

**Một staging clone “đã mask” vẫn có thể là personal data và trở thành bản sao dài hạn không quản trị.** Full copy phải được chứng minh cần thiết; test artifacts và old object versions cần lifecycle.

## 32. Case study B: CDC replay/rollback làm record đã xóa xuất hiện trở lại

### 32.1. Bối cảnh

Trong migration sang multi-tenant DB, source chạy bootstrap snapshot tại T0 và CDC stream tới T3. Một học viên gửi yêu cầu xóa dữ liệu không còn phải giữ tại T1 và hệ thống live xử lý xóa ở source; tại T2, target được restore lại snapshot T0 vì kiểm thử rollback, sau đó replay old Kafka event nhưng consumer thiếu authoritative deletion epoch.

### 32.2. Failure mode

Target tái xuất hiện bản ghi của học viên trong search/analytics dù source hiện tại không còn. Việc Kafka có tombstone trong topic không tự chứng minh consumer đã xử lý đúng ordering, compaction, mirror/state store và policy. Restore operation thành công về kỹ thuật nhưng privacy lifecycle FAIL.

### 32.3. Timeline minh họa

```mermaid
sequenceDiagram
    participant S as Source DB
    participant D as Deletion Ledger
    participant K as Historical CDC
    participant T as Target DB
    participant R as Migration Restore
    Note over S,T: T0 Bootstrap snapshot
    S->>T: Initial copy contains synthetic learner
    Note over S,T: T1 Approved deletion
    S->>D: Record deletion epoch and scope
    S->>K: Emit deletion change / tombstone
    Note over T,R: T2 Restore old snapshot
    R->>T: Rehydrate data from T0
    K->>T: Replay prior event (potentially stale)
    D->>T: Reconcile current deletion obligations
    Note over T: Do not serve until verification
```

Diagram minh họa pattern, không khẳng định mọi Kafka connector phát tombstone cùng semantics; actual source delete event/log compaction/config cần kiểm.

### 32.4. Root causes

- Deletion/hold ledger không được đưa vào migration plan.
- Replay consumer chỉ xét latest event theo một timestamp chưa đủ tin cậy.
- Restore traffic được mở trước khi reconcile current deletion state.
- Temporary target cache/search index không có invalidation.
- Rollback test chỉ xem row count và service health.
- Historical CDC topics/backup copy inventory thiếu verification.

### 32.5. Remediation

1. Quarantine restored target và stop serving unauthorized records.
2. Lấy current authoritative deletion/hold/purpose policy trong phạm vi hợp lệ.
3. Reconcile subject/tenant deletion epochs, apply required removals/limitations.
4. Verify search/cache/analytics indexes and downstream copies.
5. Test event ordering/idempotency, tombstones, replay and concurrent updates.
6. Review backup expiry/hold and retention of historical CDC.
7. Update restore runbook/gates before traffic switch.
8. Record verified and unknown backup/vendor scopes.

### 32.6. Negative/positive tests

Negative: synthetic deleted learner restored from old snapshot phải không xuất trong API/search sau reconciliation. Positive: academic record đang legal hold và retention required phải không bị xóa trái phép; active learners/grades vẫn đúng và available.

### 32.7. Evidence

```yaml
case_b_postrestore_evidence:
  case_ref: MIG-CASE-B-SYNTH
  restored_snapshot_ref: SYNTH-T0-SNAPSHOT
  deletion_ledger_scope: SYNTH-TENANT-A
  restore_quarantine_applied: true
  replay_ordering_test: PASS_IN_TESTED_SCOPE
  deleted_subject_api_check: PASS_IN_TESTED_SCOPE
  search_cache_check: REVIEW_COMPLETE_IN_TEST
  external_backup_scope: UNKNOWN
  overall_state: PARTIAL_VERIFICATION
```

### 32.8. Bài học

**Rollback và restore là một phần của data privacy lifecycle.** Backups hợp lệ cho DR vẫn có thể khôi phục dữ liệu đã bị xóa; cần current deletion ledger và post-restore verification trước phục vụ.

## 33. Case study C: cloud migration tạo export ngoài region và ngoài owner

### 33.1. Bối cảnh

Một nhóm chuyển data warehouse sang managed analytics platform. Migration job full-export grades/contact data thành Parquet vào bucket tạm; vendor connector tự tạo staging object trong region phụ và ghi diagnostic logs ở support SaaS. Nhóm tin chỉ có một copy Parquet, nhưng thực tế có current/noncurrent versions, retry files, download manifests và vendor backups.

### 33.2. Findings synthetic

```text
Declared temporary object             1
Current staged Parquet objects         24
Noncurrent object versions             13
Incomplete multipart uploads            2
Unapproved secondary recipient          1
Vendor backup copies             UNOBSERVED
Bucket lifecycle expiry                 MISSING
Analytics purpose-approved fields       PARTIAL
```

Số liệu giả định. Không cộng các categories thành “41 physical copies” nếu measurement units/overlap chưa được chuẩn hóa; phải tách logical dataset/keys/versions/transfers.

### 33.3. Root causes

- Full-export không theo approved field contract.
- Cross-region/vendor settings chưa được review.
- Job retry dùng unique keys, không cleanup incomplete uploads.
- Bucket tag `migration-temp` không gắn actual lifecycle policy.
- Public link/permissions hoặc broad access chưa được runtime verified.
- Handoff vendor không có retention/deletion confirmation.
- Không có orphan detection hoặc owner cho các artifacts sau cutover.

### 33.4. Containment và triage

Stop unauthorized egress and new exports; restrict bucket/vendor access; xác định actual regions/recipients, sensitive fields, confirmed accesses và copy versions. Preserve minimum protected evidence; assess contractual/legal obligations, không gắn nhãn “confirmed breach” nếu chỉ là potential exposure.

### 33.5. Chính sách mới

```yaml
cloud_migration_copy_controls:
  policy_ref: MIG-CLOUD-COPY-v3
  fields_contract_ref: ANALYTICS-MINIMAL-PROJECTION-v2
  approved_regions_ref: APPROVED-DATA-REGIONS-v2
  approved_recipients_ref: DATA-TRANSFER-CONTRACT-v2
  unknown_destination_action: DENY
  require_object_version_inventory: true
  require_expiry_or_hold_review: true
  require_vendor_copy_assurance: true
  block_public_raw_exports: true
  evidence_storage_ref: RESTRICTED-MIGRATION-EVIDENCE
```

Policy contract không tự cấu hình cloud IAM/lifecycle; cần actual provider/vendor settings và tests.

### 33.6. Remediation

Create only minimal approved exports, enforce regional IAM and recipient constraints, idempotent object naming/cleanup, use version-aware lifecycle, review vendor/subprocessors and temporary account access, set rollback/expiry controls, verify postconditions and document unknowns.

### 33.7. Test scenarios

Unapproved region/recipient must be denied; object with CONFIDENTIAL tag must not be anonymously downloaded; same run retry not produce uncontrolled orphan files; versions expire per approved policy; vendor API 202 not treated as purge; legitimate approved DR copy remains recoverable.

### 33.8. Bài học

**Một file “tạm” trong cloud có thể dẫn tới nhiều physical copies, regions và recipients.** Data classification, purpose/recipient restrictions, copy lineage, actual IAM/lifecycle và evidence là yêu cầu xuyên suốt trước, trong và sau migration.

## 34. Ma trận kiểm thử chấp nhận Temporary migration copy

### 34.1. Inventory, owner, classification và purpose

| Test | Tình huống | Expected outcome |
| --- | --- | --- |
| Approved copy created | Known source/destination/owner | Inventory record & purposeRef |
| Unknown owner | New stage DB | REVIEW_REQUIRED/restrict |
| Unknown classification | Export has no label | No default PUBLIC |
| Field category drift | New `guardianPhone` | Schema/purpose review |
| Source reclassified | Support note becomes RESTRICTED | Downstream copy review |
| Derived mapping table | Old↔new IDs | Linkability/classification assessed |
| Unapproved purpose | Marketing tries migration copy | DENY |
| New recipient | Vendor not in approved contract | DENY/escalate |
| Unapproved region | Cross-border staging | Block/review |
| Old copy version | v1 still in bucket | Historical inventory |
| Missing TTL | Temp file no due rule | Finding and owner action |
| Orphan copy | Manual CSV no manifest | Quarantine/review, not blind purge |
| Mixed archive | Public+private content | Sensitive handling |
| Unknown vendor backup | No visibility | UNKNOWN/ATTESTED, not zero |
| Scanner outage | 403/pagination failure | Coverage alert, not deletion |

### 34.2. Minimization/field and row eligibility

| Test | Tình huống | Expected outcome |
| --- | --- | --- |
| Full entity export | Target needs only status | Block/projection required |
| Prohibited field | Reset token in backfill DTO | Test FAIL |
| Tenant scope | Tenant A job sees B record | DENY/isolated run |
| Time window | Out-of-window archived row | Excluded per approved policy |
| Deletion eligibility | Already-deleted subject in source snapshot | Evaluate current ledger |
| Hold active | Preserved academic record | Not blindly dropped |
| No source changes | Dry-run schema-only | No production copy needed |
| Rare QI | Exact course/time in external analytics | Disclosure review |
| Hash email | Stable digest exported | Treat pseudonymous/linkable |
| Test data | Source is production-derived | Not auto synthetic/anonymous |
| Unknown fields | Unrecognized JSON key | Fail/review |
| Free text | Guardian info in support note | Context/PII check |
| Mixed subjects | Learner and instructor data | Correct per-subject handling |
| Aggregate-only purpose | Job demands full gradebook | Necessity challenge |

### 34.3. Bootstrap/backfill/CDC/dual-write

| Test | Tình huống | Expected outcome |
| --- | --- | --- |
| Snapshot consistency | Concurrent update during extract | Correct snapshot/CDC boundary |
| CDC duplicate | Retry same change | Idempotent target |
| CDC out-of-order | Older update arrives later | Version/order guard |
| CDC deletion | Tombstone after snapshot | Target correct state |
| CDC lag | Consumer stopped | Alert/WAL capacity review |
| CDC source field new | Guardian phone added | Privacy schema gate |
| Kafka key/header | Email/JWT included | Block/remediate |
| DLQ | Raw failed payload present | Restricted scope/TTL |
| Dual-write partial fail | Source success, target fail | Recovery/compensation |
| Shadow read | PII diff in APM | Safe aggregated metrics |
| Mapping collision | Same ID across tenants | Correct isolation |
| Partial batch | Job crashes at 60% | Idempotent resume |
| Duplicate target record | Retry upsert | Unique/business keys preserved |
| Crosswalk | Mapping exposed | Access denied to analyst |
| Old and new writes | Conflicting source-of-truth | Cutover epoch/rules applied |
| Row count equal | Wrong learner score mapped | Additional integrity tests fail |

### 34.4. Database/cloud security

| Test | Tình huống | Expected outcome |
| --- | --- | --- |
| Read credentials | Pipeline identity overly broad | Least privilege finding |
| Cleanup identity | Delete arbitrary production DB | DENY |
| TLS | Certificate verification disabled | Fail security gate |
| Secret in CI | Connection string logged | Block/rotate/review |
| At-rest encryption | Sensitive unencrypted snapshot | Block/remediate |
| KMS disabled too soon | Backup cannot restore | DR readiness FAIL |
| Cross-region replication | New region without approval | Review/deny |
| Public bucket | Confidential export downloadable anonymously | Containment |
| Signed URL | Signature logged to SIEM | Log finding |
| Object versioning | Old raw version retained | Version-aware cleanup |
| Multipart orphan | Interrupted upload | Orphan detection |
| Shared developer clone | Laptop unmanaged | Endpoint/governance review |
| Policy tag mismatch | Tag private, ACL public | Runtime security FAIL |
| Vendor processing | Contract/data use mismatch | Block transfer |
| Reused credentials | Role remains after decommission | Revoke test |

### 34.5. Retention, deletion và restore

| Test | Tình huống | Expected outcome |
| --- | --- | --- |
| Migration complete | Rollback window still active | Preserve approved copy |
| Rollback over | No hold, due copy still present | Disposition workflow |
| Hold active | Legal preservation | Restricted retention, no unauthorized use |
| Hold released | No other need | Re-evaluate expiry |
| Migration retry | File recreated after cleanup | Stop-producer control |
| Delete request 202 | Async accepted | Not VERIFIED |
| Wrong-role 404 | Verifier lacks access | UNKNOWN |
| Object current deleted | Noncurrent versions remain | Partial disposition |
| Backup snapshot | Immutable historical copy | Expiry/restore control/evidence |
| Restore old DB | Deleted subject appears | Quarantine/reconcile |
| Kafka replay | Old record recreates data | Anti-resurrection guard |
| Search/cache stale | API still returns old record | Verification FAIL |
| Offboarding vendor | API key revoked only | Old copies pending |
| Permission after cutoff | Temp identity still works | Access cleanup FAIL |
| Cleanup target wrong | Potential delete live DB | Hard stop/approval |
| No rollback plan | Aggressive cleanup requested | HOLD_FOR_RECOVERY_REVIEW |
| Audit evidence | Raw student rows stored | Minimize/restrict evidence |

### 34.6. Monitoring, incident và positive tests

| Test | Tình huống | Expected outcome |
| --- | --- | --- |
| Counter semantics | Created_total used as active count | Correct metric design |
| Gauge scan failure | Active drops to zero | STALE not zero proof |
| Metric labels | Learner email attached | Test FAIL |
| Copy growth after cutover | New exports still created | Alert/root cause |
| Copy count vs bytes | Replicas/versions double-counted | Separate dimensions |
| Overdue copy | No owner | Escalation, restrict by risk |
| Unknown third-party storage | No inventory | UNKNOWN with owner |
| Public exposure | 10 KiB PII file | High risk despite low bytes |
| Normal DR backup | Approved generation increase | No blind destructive cleanup |
| Approved minimal backfill | All gates pass | Allowed |
| Approved rollback | In window and correct source | Functional recovery preserved |
| Synthetic CI test | No real PII, correct edge cases | Allowed |
| Authorized research aggregate | Privacy/utility reviewed | Allowed in scope |
| Incident evidence | Only safe copy refs | Audit PASS |
| Vendor backup attestation | No direct measurement | Assurance correctly labeled |
| Repeated cleanup request | Same dispositionRef | Idempotent behavior |

### 34.7. Synthetic acceptance fixture

```yaml
migration_acceptance_fixture:
  mode: SYNTHETIC_ONLY
  source_ref: COURSE-COMPLETION-SYNTH-v3
  target_ref: TENANT-SCOPED-COMPLETION-SYNTH-v4
  tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  subjects: [SYNTH-LEARNER-A1, SYNTH-LEARNER-B1]
  seeded_copy_types:
    - BOOTSTRAP_SNAPSHOT
    - STAGING_DATABASE
    - CDC_TOPIC
    - DLQ
    - RECONCILIATION_EXPORT
    - OBJECT_VERSION
    - ROLLBACK_SNAPSHOT
    - CI_ARTIFACT
  injected_faults:
    - MISSING_TTL
    - WRONG_TENANT_MAPPING
    - DUPLICATE_CDC_EVENT
    - UNAPPROVED_RECIPIENT
    - DEBUG_PII_LOGGING
    - SCANNER_PERMISSION_DENIED
    - DELETED_SUBJECT_REPLAYED
  expected_unknowns:
    - VENDOR_BACKUP_NOT_OBSERVABLE
```

Không dùng production-derived identities/credentials trong fixtures. Test logs/artifacts cũng phải sạch synthetic canary values nếu policy cấm.

### 34.8. Verdict

```text
PASS_IN_DEFINED_SCOPE   Tested postcondition observed for a named copy/tenant
FAIL                    Policy or integrity/privacy violation confirmed
REVIEW_REQUIRED         Authority, contract, hold or DR decision outstanding
UNKNOWN                 Insufficient scan/evidence/provider visibility
NOT_APPLICABLE          Out of scope with approved rationale
```

Một bộ positive/negative tests đạt không tự chứng minh **mọi** old backup/vendor/offline copy đã được xử lý. Ghi coverage, last observation, evidence method và owner.

## 35. Anti-pattern: những suy luận dẫn đến bản sao “tạm” tồn tại mãi

| Nhầm lẫn | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Migration copy là temporary nên không cần owner.” | Không ai có trách nhiệm disposal | Owner + ledger |
| “Chuyển xong nghĩa dump đã xóa.” | File/versions/backups còn | Per-target verification |
| “Bucket tên tmp có TTL.” | Prefix không enforce lifecycle | Actual policy test |
| “Full DB clone nhanh hơn nên luôn tốt.” | Copy unneeded PII | Projection/necessity |
| “Mọi dữ liệu test đã synthetic.” | Prod-derived clone | Provenance assessment |
| “Mask name/email là anonymous.” | QIs/free text còn | Privacy evaluation |
| “Hash email xóa định danh.” | Stable linkage/dictionary | Pseudonym handling |
| “Crosswalk không chứa PII.” | IDs mapping link users | Restricted controls |
| “CDC là transport, không lưu.” | Topics/segments/DLQ retention | Inventory |
| “Kafka key không tính.” | Keys/headers có identifiers | Whole event contract |
| “Một retry không tạo copy mới.” | Tool có thể tạo file/version | Actual observations |
| “Tắt connector là purge topic.” | Retained logs/backups remain | Broker lifecycle |
| “CDC tombstone chứng minh đã xóa mọi bản.” | Compaction/replicas/backups delay | Verify scope |
| “Dual-write có exactly-once tự nhiên.” | Partial failure/retries | Idempotency/reconciliation |
| “Last timestamp wins mọi conflicts.” | Clock/subject deletion issues | Source version/epoch |
| “Source row count bằng target là đủ.” | Wrong mapping vẫn count bằng | Semantic/integrity tests |
| “Checksum file là privacy test.” | Không kiểm PII disclosure | Separate gates |
| “Shadow reads không có side effects.” | Logs/APM can capture payload | Safe comparison |
| “Staging nằm trong network nội bộ nên an toàn.” | Broad IAM/exports/vendor | Trust boundary review |
| “Encrypted dump có thể public.” | Key/misconfig/metadata risk | IAM + access restrictions |
| “KMS dùng rồi không cần rotate/expire.” | Long-lived broad authority | Key lifecycle |
| “Migration account cứ giữ phòng khi cần.” | Permanent privileged path | Time-bound revoke |
| “Login success nghĩa access policy đúng.” | Wrong-role/tenant might pass | Negative authz tests |
| “Copy đã nén thì ít dữ liệu nhạy hơn.” | Compression không giảm sensitivity | Same classification |
| “Object key deleted là hết versions.” | Noncurrent versions | Version-aware handling |
| “Storage bytes giảm nghĩa learner đã xóa.” | Compaction/tiering | Verify record/copy scope |
| “CI artifacts chỉ là kỹ thuật.” | Failed dumps/logs contain PII | Artifact governance |
| “Error logger có thể in raw row để debug.” | Alert/CI/APM copy PII | Safe refs/error codes |
| “Token trong command line tiện.” | History/process list/logs | Secret store/identity |
| “Metrics label learnerRef giúp root cause.” | Cardinality/linkability | Protected detail store |
| “No scan results means no copies.” | Scanner permission/coverage | STALE/UNKNOWN |
| “Every backup after cutover is redundant.” | DR chain/hold requirements | Recovery review |
| “Rollback deadline vô hạn là an toàn nhất.” | Exposure indefinitely | Explicit time-bound |
| “Cleanup càng sớm càng tốt bất chấp DR.” | Availability/data loss risk | Authorized disposition |
| “Old source read-only là đã decommission.” | Still accessible data | Access/retention/verification |
| “Ngừng source writes là không còn copy mới.” | Retry/CI/vendor jobs may run | Stop producers/scans |
| “Delete API 202 là physical purge.” | Async acknowledgement | Scoped verifier |
| “404 nghĩa backup cũng không còn.” | Could be wrong role/path | Evidence semantics |
| “Xóa source database đủ cho GDPR/compliance.” | Còn derived/vendor/backup, legal varies | Per-copy assessment |
| “Restore backup không ảnh hưởng deletion.” | Records can resurrect | Deletion ledger reconciliation |
| “Vendor có DPA nên xóa xong.” | Contract ≠ direct observation | Assurance/evidence |
| “Offboarding bằng revoke credential.” | Vendor histories persist | Disposition follow-up |
| “Cold storage không tính copy.” | Vẫn tồn tại | Full lifecycle |
| “Một report aggregate luôn anonymous.” | Small-cell/overlap | Disclosure review |
| “New region dùng TLS là đủ.” | Legal/residency still apply | Contract/region check |
| “Legal hold cho phép mọi secondary use.” | Preservation purpose only | Restricted hold state |
| “Policy tag PUBLIC từ client đáng tin.” | Client-controlled | Trusted catalog |
| “Owner tự hạ label để export nhanh.” | Conflict of interest | Approval/SoD |
| “Approved plan đủ, không cần runtime check.” | Config drift | Integration/evidence |
| “Migration dashboard 100% = lifecycle complete.” | Copies/disposal unknown | Exit checklist |

## 36. Câu hỏi thường gặp

**Q1. Temporary migration copy là gì?** Là bản dữ liệu được tạo/giữ để chuyển schema/system/storage/tenant hoặc hỗ trợ đối soát, CDC và rollback, với mục đích/expiry đã xác định.

**Q2. Vì sao “temporary” không có nghĩa an toàn?** Vì dữ liệu có thể còn raw PII, broad access, old versions, backups, logs và vendor copies; tên file không enforce TTL.

**Q3. Migration copy khác backup?** Migration copy phục vụ chuyển đổi; backup phục vụ recovery/preservation. Một snapshot có thể có cả hai purpose, cần ghi rõ dependencies và retention riêng.

**Q4. Full clone khi nào hợp lý?** Khi có legitimate technical/business requirement, risk/access controls và không có phương án ít dữ liệu hơn đáp ứng được; phải được approval/expiry, không mặc định.

**Q5. Có cần copy toàn email/notes để chuyển trạng thái hoàn thành?** Không nếu target chỉ cần course/status; ưu tiên explicit field projection và source-bound validation.

**Q6. Đã mask email và name là anonymous?** Không. Exact timestamps, rare courses, stable IDs, free text hoặc crosswalk có thể liên kết.

**Q7. SHA-256(email) có làm bản sao vô danh?** Không mặc định; stable digest có khả năng dictionary/linkage. Xem purpose-specific pseudonymization/keys và field minimization.

**Q8. Crosswalk ID có nhạy không?** Có thể, vì nó cho phép nối source/target identities. Phải hạn quyền, purposes, retention/verification.

**Q9. Classification có kế thừa source không?** Với raw/full copy, controls tương ứng source. Derived/minimized output cần đánh giá actual content/audience, không hạ nhãn tự động.

**Q10. Staging có classification riêng?** Có, theo actual content và scope. `TEST` hoặc `STAGING` là môi trường, không phải nhãn privacy.

**Q11. Khi nào đặt TTL?** Trước khi copy; từ purpose/cutover/rollback/hold/contract rules, không chờ project xong mới nghĩ.

**Q12. Có một TTL chung cho mọi migration?** Không; rollback/DR/legal/contract constraints và loại copy khác nhau. Ngưỡng do policy/owner phê duyệt.

**Q13. Snapshot full backup có thể xóa ngay khi cutover?** Chưa chắc; còn rollback/DR dependencies. Cần verified exit criteria trước cleanup.

**Q14. CDC có tạo bản sao dữ liệu không?** Có thể. Topics, log segments, mirrors, DLQ, state stores và backups có thể giữ payload/keys/headers.

**Q15. Tombstone Kafka có nghĩa physical purge?** Không tự động; phụ thuộc retention/compaction/mirrors/backups và consumer semantics.

**Q16. Replication slot bị lag cần xử lý thế nào?** Triage connector/lag/WAL capacity; không drop slot không có recovery/consistency review.

**Q17. Dual-write có đảm bảo source=target?** Không. Partial failures, retries/order/conflicts cần idempotency, monitoring và reconciliation.

**Q18. Shadow reads có làm lộ dữ liệu không?** Có thể nếu raw diff/requests đi vào logs/APM/CI; dùng safe aggregates và protected diagnostics.

**Q19. Row count khớp có chứng minh migration đúng?** Không; có thể wrong mapping/tenant/grade. Cần domain/authorization/integrity tests.

**Q20. Checksum của row có thể public không?** Không mặc định; stable per-person digest có thể linkable. Protected comparison và aggregated reporting phù hợp hơn.

**Q21. Migration copy cần metadata gì?** copyRef/migrationRef, source/destination, owner/purpose, classification, fields, tenant/recipient, version, expiry/holds, state/evidence.

**Q22. Một object key có thể là nhiều copies?** Có thể có noncurrent versions/replicas/backups; report units đúng và không double-count.

**Q23. Đổi storage tier sang archive có làm giảm rủi ro?** Có thể giảm accessibility/cost tùy controls nhưng không xóa dữ liệu hoặc loại bỏ retention obligations.

**Q24. Có nên dùng CI để test full production dump?** Không mặc định. Dùng synthetic; khi thật sự cần production-derived phải có protected environment/approval/minimal scope/TTL.

**Q25. Local developer dump có nằm trong inventory?** Không luôn; endpoint DLP/governance và processes cần phát hiện/remediate copies ngoài centralized storage.

**Q26. IAM migration account nên thế nào?** Short-lived, scoped theo source read/target write/validation/cleanup, least privilege và audit; revoke sau purpose.

**Q27. KMS key có thể xóa ngay sau migration?** Không khi còn required encrypted backups/DR dependencies, trừ khi approved cryptographic deletion phù hợp và được verified.

**Q28. Có thể dùng public bucket để truyền file nếu bật encryption?** Không nên mặc định; access/recipient/TTL/regulatory risks vẫn còn. Chọn restricted delivery với verified IAM.

**Q29. Signed URL hết hạn có xóa file?** Không. Chỉ hết một access capability; object/offline download vẫn có thể còn.

**Q30. Logs có chứa PII dù chỉ in errors?** Có, exception text, SQL bind values, raw request/response, tokens trong stack/headers có thể lộ.

**Q31. Có thể dùng learnerRef làm metric label?** Không nên; high-cardinality và linkability. Dùng low-cardinality categories, safe protected drill-down.

**Q32. Khi scan thất bại thì count copies bằng 0?** Không. Ghi STALE/UNKNOWN và alert mất visibility.

**Q33. Created_total có bằng active copies?** Không; counter tích lũy events, khác gauge/current inventory và có reset khi process restart.

**Q34. Đã gọi DELETE vendor API 202 có coi VERIFIED?** Không; chỉ có thể accepted/queued. Cần theo dõi actual job/readback/assurance phù hợp.

**Q35. HTTP 404 có chứng minh mọi bytes bị xóa?** Không; phụ thuộc role/path/tenant và còn backups/versions/offline copies.

**Q36. Nếu backup immutable thì phải làm sao?** Kiểm policy/hold, hạn access/reuse, expiry/restore reconciliation, vendor assurance và report limitations; không phá recovery chain tùy tiện.

**Q37. Restore old backup có thể đưa dữ liệu đã xóa trở lại?** Có. Cần quarantine và reconcile current deletion/retention ledger trước phục vụ.

**Q38. Legal hold có giữ toàn bộ migration copy không?** Tùy scope; nên hạn tới dữ liệu/evidence cần preserve, không blanket cả unrelated data.

**Q39. Migration có reset retention time không?** Không chỉ vì chuyển nơi lưu; cần map trigger/source timestamps và current obligations chính xác.

**Q40. Một user deletion request trong cutover xử lý thế nào?** Xác định authoritative workflow/epoch và synchronize tới source/target/copies theo luật/policy; verify no resurrection.

**Q41. Migrating to new region có cần legal review?** Có thể, tùy applicable data localization/cross-border rules và vendor roles/contract; TLS không tự đủ.

**Q42. DPA vendor có bảo đảm không còn backup copies?** Chỉ theo phạm vi cam kết/assurance; không tự là direct per-object physical verification.

**Q43. Offboard vendor xong khi revoke key?** Không; old logs, exports, backups và subprocessors có thể còn. Cần return/deletion obligations và evidence.

**Q44. Orphan file có nên xóa ngay?** Cần contain/review source/hold/DR dependency, không auto-delete dữ liệu chưa rõ nhiệm vụ nếu có risk mất recovery/evidence.

**Q45. Cutover 100% có nghĩa migration complete?** Không. Còn cleanup, credentials, source decommission, backups/copies/vendor states và post-restore verification.

**Q46. Có cần test positive migration cases?** Có. Valid backup/recovery, correct teacher access, approved reports và domain correctness phải hoạt động, không chỉ test DENY.

**Q47. Có thể có dữ liệu UNKNOWN mà vẫn close project?** Tùy risk/authority và documented residuals; không report COMPLETE_PHYSICAL_PURGE nếu không verified, assign owner/follow-up.

**Q48. Một tiny file chứa token đáng lo hơn terabytes backup?** Có thể, nếu public exposure/credential compromise; ưu tiên dựa classification/reachability, không chỉ GB.

**Q49. Bằng chứng cleanup tối thiểu gồm gì?** Exact copy/version/scope, intended postcondition, authority, method/date, outcome, hold/unknown limits và owner.

**Q50. Bắt đầu migration an toàn thế nào?** Kiểm kê/purpose/copy necessity, projection/field contracts, IAM/retention/rollback plan, telemetry và gates trước khi tạo bản sao đầu tiên.

## 37. Bài tập thực hành

Thực hành trên learning platform **giả lập**, dữ liệu fully synthetic, không đọc/xóa/di chuyển production data thật khi chưa có authority. Các examples/thresholds là bài tập thiết kế, không phải cấu hình production đã được kiểm.

### 37.1. Discovery và lập kế hoạch

1. Phân biệt migration copy với source replica, backup, cache, export và test clone.
2. Vẽ source PostgreSQL → snapshot → staging → target → CDC → rollback lineage.
3. Tạo copy inventory manifest có owner, classification, purpose, TTL và recipient.
4. Định nghĩa business purpose cho chuyển `course_completion` sang multi-tenant service.
5. Liệt kê fields cần và không cần của gradebook trong migration chỉ chuyển trạng thái.
6. Thiết kế eligibility filters theo tenant/time/record status.
7. Tạo classification cho `email`, `score`, `reset_token` và `support_note`.
8. Đánh giá rủi ro của `oldLearnerId ↔ newLearnerRef` mapping table.
9. Liệt kê data copy surfaces thường bị quên: CI, DLQ, caches, backups, vendor logs.
10. Thiết kế threat model cho migration cloud cross-region.
11. Xác định các vai trò owner/steward/DBA/security/privacy/vendor manager.
12. Viết RACI cho snapshot creation, cutover, rollback, cleanup.
13. Tạo contract cho external migration vendor với approved fields/retention.
14. Định nghĩa protective defaults cho unclassified new fields.
15. Đặt mục tiêu “no new raw copies after cutoff” và cách quan sát.

### 37.2. Backfill, CDC và correctness

16. Viết SQL projection không dùng `SELECT *` cho course completion.
17. Viết SQL count eligible rows theo tenant và distinct learners.
18. Thiết kế snapshot/CDC boundary để không mất transaction updates.
19. Giải thích vì sao offset pagination có thể bị drift khi source writes.
20. Thiết kế idempotent upsert với version/transaction ordering.
21. Tạo test duplicate Kafka event không tạo duplicate grade.
22. Tạo test event out-of-order không ghi đè newer data.
23. Thiết kế DLQ error message không chứa raw learner contact.
24. Mô tả vì sao replication slot/WAL lag có thể làm disk tăng.
25. Tạo shadow-read comparison chỉ xuất aggregated mismatches.
26. Thiết kế test dual-write source success/target fail.
27. Kiểm mapping từ `legacy_user_id` sang tenant-scoped ID không cross tenant.
28. Test timestamps/score scale normalization và NULL semantics.
29. Viết cutover gate tách integrity/privacy/authz/rollback readiness.
30. Mô phỏng rollback với target-only writes và deletion events.

### 37.3. Security, CI, storage

31. Xây IAM matrix source reader/target writer/validator/cleanup.
32. Tạo synthetic credentials và test chúng không xuất trong CI logs.
33. Thiết kế cloud object encryption/ACL policy cho confidential snapshot.
34. Test wrong role/anonymous không list/download staged files.
35. Phân biệt current object keys và historical versions.
36. Thiết kế cleanup incomplete multipart uploads khi job fail.
37. Tạo CI pipeline dry-run dùng fully synthetic fixtures.
38. Viết negative test thêm `guardianPhone` vào backfill DTO.
39. Mô phỏng DEBUG/ORM TRACE lộ synthetic email và sửa logger.
40. Thiết kế DLP scanner coverage không coi 403 là zero findings.
41. Tạo telemetry labels low-cardinality cho migration stage/classification.
42. Viết PromQL `rate(created_total)` và giải thích ý nghĩa.
43. Viết PromQL alert copies overdue và scan failure.
44. Thiết kế copy inventory database schema và appropriate indexes.
45. Viết truy vấn tìm orphan/missing TTL candidates nhưng không auto-delete.

### 37.4. Retention, deletion, legal, incident

46. Định nghĩa rollback window expiry rule và exception workflow.
47. Tạo legal hold có scope trên một synthetic academic record.
48. Thiết kế disposition state machine tách REQUESTED/ACK/VERIFIED.
49. Viết anti-resurrection test sau restore snapshot cũ.
50. Mô phỏng Kafka replay của synthetic deleted learner.
51. Thiết kế version-aware cleanup cho object storage.
52. Giải thích vì sao API 202 và HTTP 404 không đủ chứng minh physical purge.
53. Lập plan xử lý vendor backups chỉ có annual attestation.
54. Tạo offboarding checklist cho migration service identity/vendor.
55. Đánh giá khả năng data localization khi chuyển region.
56. Thiết kế incident triage cho public CSV gradebook export.
57. Viết case report confirmed observations vs unknown copies.
58. Phân biệt legal preservation với purpose cho AI training.
59. Thiết kế positive test DR restore vẫn hoạt động sau cleanup.
60. Soạn exit report migration với owner, copies, verified states và residual risks.

### 37.5. Tình huống phản biện

**Tình huống A:** Snapshot đầu vào mã hóa, nhưng source access key bị in trong CI logs. Xác định trust boundary, immediate containment, secret rotation, impacted copies và vì sao encryption at rest chưa đủ.

**Tình huống B:** Backfill count 100% theo tenant A, nhưng một phần `learner_ref` của tenant B được map sai. Đề xuất kiểm integrity/authorization, không in personal rows ra report, và corrective migration.

**Tình huống C:** Rollback snapshot đã quá hạn nhưng vẫn cần PITR chain phục vụ DR. Xác định approved retention/dependency review, hạn quyền và cách báo overdue/hold không gây mất khả dụng.

**Tình huống D:** Cloud vendor thông báo xóa dữ liệu tạm qua API, trong khi contract ghi retention của backups theo lịch riêng. Hãy phân biệt evidences và cách báo `VERIFIED_IN_SCOPE` so với `BACKUP_EXPIRY_ASSURED`.

**Tình huống E:** Một learner deletion request được xử lý giữa T0 snapshot và T2 cutover, sau đó Kafka replay historical event. Thiết kế ledger/epoch và test no resurrection.

### 37.6. Tiêu chí đánh giá

Bài làm đạt khi:

- Có field/row minimization, correct tenant/subject eligibility, classification và owner.
- Định nghĩa dataflow đầy đủ tới temporary copies và historical versions.
- Tách integrity, privacy, authz, availability và cleanup as independent gates.
- Không tạo raw production dumps để test thường ngày, không in PII/secrets trong telemetry.
- Có TTL/rollback/hold/retention rules và per-target evidence states.
- Có positive/negative tests cho CDC/retry, restore/deletion, wrong tenant và cloud access.
- Báo UNKNOWN/ATTESTED thay false physical purge, giữ appropriate DR/recovery.

## 38. Mini-lab: một migration có backfill, CDC và cleanup có bằng chứng

### 38.1. Mục tiêu

Thiết kế sandbox chuyển dữ liệu synthetic `course_completion` từ schema cũ sang target theo tenant, có backfill, simulated CDC, rollback snapshot, staging objects, fake DLQ, metrics và disposition ledger. Chứng minh đúng **records eligible, tenant isolation, copy lifecycle, privacy/logging và khả năng khôi phục**; tuyệt đối không dùng production learner records, secrets hay vendor endpoints thật.

### 38.2. Synthetic input

```json
[
  {
    "tenantRef": "SYNTH-TENANT-A",
    "learnerRef": "SYNTH-LEARNER-A1",
    "courseRef": "SYNTH-COURSE-101",
    "completionState": "FINAL",
    "email": "learner.a1@example.test",
    "score": 89,
    "updatedAt": "2026-11-30T02:00:00Z",
    "dispositionState": "ACTIVE"
  },
  {
    "tenantRef": "SYNTH-TENANT-B",
    "learnerRef": "SYNTH-LEARNER-B1",
    "courseRef": "SYNTH-COURSE-101",
    "completionState": "IN_PROGRESS",
    "email": "learner.b1@example.test",
    "score": null,
    "updatedAt": "2026-11-30T02:01:00Z",
    "dispositionState": "ACTIVE"
  }
]
```

Điền thêm synthetic records cho deleted, held, late updates và invalid mappings. Email `example.test` và IDs giả; không sao chép cấu trúc unique của người thật.

### 38.3. Contract

```yaml
mini_lab_migration:
  migration_ref: MIG-LAB-SYNTH-017
  source_ref: COMPLETION-SOURCE-v3
  target_ref: COMPLETION-TARGET-v4
  source_mode: SYNTHETIC_ONLY
  approved_tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  approved_fields:
    - tenantRef
    - learnerRef
    - courseRef
    - completionState
    - updatedAt
  forbidden_fields:
    - email
    - score
    - rawSupportNote
    - resetToken
  expected_copy_types:
    - INITIAL_SNAPSHOT
    - TEMP_STAGING_TABLE
    - CDC_TEST_TOPIC
    - VALIDATION_ARTIFACT
    - ROLLBACK_SNAPSHOT
  privacy_control_ref: SYNTH-FIELD-ALLOWLIST-v2
  rollback_rule_ref: SYNTH-APPROVED-ROLLBACK-WINDOW
  disposition_rule_ref: SYNTH-PER-COPY-VERIFICATION
```

YAML mẫu, không phải cấu hình chạy thực tế tự động. Xác định approval/expiry trong lab code/simulator và record evidence, không dùng real cloud deletion.

### 38.4. Dòng công việc

```mermaid
flowchart TD
    S[("Synthetic source")]
    CAT["Policy, owners, inventory"]
    SNAP["Simulated snapshot and version"]
    TRANS["Field projection and tenant mapping"]
    T[("Synthetic target")]
    CDC["Simulated CDC/retry"]
    VAL["Safe integrity/privacy checks"]
    CUT{"Cutover gate passed?"}
    HOLD["Hold/repair in restricted lab"]
    TEMP["Stop temp producers and revoke lab access"]
    DISP["Simulated scoped disposition"]
    VER["Verify postconditions and no resurrection"]
    EVI[("Safe evidence report")]
    S --> CAT --> SNAP --> TRANS --> T
    S --> CDC --> T
    T --> VAL --> CUT
    CUT -->|"No"| HOLD --> TRANS
    CUT -->|"Yes"| TEMP --> DISP --> VER --> EVI
```

Thực hành mọi bước trên test data. Không cần chạy lệnh xóa storage production để chứng minh hiểu lifecycle.

### 38.5. Step-by-step

1. Tạo source/target schemas riêng với data hoàn toàn synthetic.
2. Tạo registry `migrationRef`, copy types, owner và retention/rollback policies.
3. Tạo initial snapshot manifest; giả lập source content/size/version.
4. Chạy field projection chỉ giữ 5 allowed fields.
5. Thử intentionally thêm `email` vào output và assert CI gate fail.
6. Tạo tenant A/B trùng learnerRef suffix để test isolation.
7. Chạy backfill idempotent và ghi batch checkpoint safe refs.
8. Giả lập CDC update trễ/out-of-order; verify source version guard.
9. Giả lập duplicate CDC event; target không nhân rows.
10. Giả lập DLQ failure; chỉ log safe errorCode/batchRef.
11. So eligible source count với target count theo từng tenant.
12. So domain invariants `FINAL`/`IN_PROGRESS` và FK mapping.
13. Tạo một synthetic deleted subject, ghi authoritative deletion epoch.
14. Giả lập rollback restore T0 rồi replay event cũ.
15. Verify deleted subject không hiện trong target/API/cache simulator.
16. Simulate cutover with correct rights và zero critical mismatches.
17. Tạo temp object có version v1/v2; inventory cả hai.
18. Giả lập scan failure, dashboard phải chuyển STALE/UNKNOWN.
19. Đặt rollback window active; cleanup yêu cầu delete phải bị HOLD theo policy.
20. Hết rollback window và no hold; request scoped disposition.
21. Verifier kiểm đúng object versions/DB copies trong sandbox.
22. Simulate vendor ack 202; status chưa được VERIFIED.
23. Revoke fake service identity và test không đọc staging.
24. Ghi audit/events với safe refs, không raw learnerEmail.
25. Tổng hợp report có verified, pending, unknown và owner.

### 38.6. Example test report

```yaml
mini_lab_result:
  migration_ref: MIG-LAB-SYNTH-017
  source_data: SYNTHETIC_ONLY
  stage: DECOMMISSION_REVIEW
  checks:
    field_allowlist: PASS
    tenant_isolation: PASS
    idempotent_cdc: PASS
    source_target_invariants: PASS_IN_TESTED_SCOPE
    no_pii_in_shared_logs: PASS_IN_TESTED_SCOPE
    deleted_subject_after_restore: PASS_IN_TESTED_SCOPE
    inventory_scan_failure_reporting: PASS
    version_aware_disposition: PASS_IN_TESTED_SCOPE
    service_identity_revocation: PASS
    vendor_backup_evidence: UNKNOWN
  completed_copy_disposition_refs:
    - COPY-SYNTH-001
    - COPY-SYNTH-002
  pending_review_refs:
    - VENDOR-BACKUP-ASSURANCE-SYNTH
  overall_result: PARTIAL_WITH_DOCUMENTED_UNCERTAINTY
```

`PARTIAL_WITH_DOCUMENTED_UNCERTAINTY` trong lab là expected khi có mock vendor backup chưa quan sát. Không nâng lab PASS thành production assurance; cần actual runtime/contract/DR evidence trước vận hành thật.

### 38.7. Failure injection

Các injected faults gồm scanner 403, missing TTL, leaked SQL bind canary, duplicate event, wrong-tenant mapping, CDC reordering, unauthorized region, expired exception và restore-deleted-subject. Mỗi fault phải dẫn tới **đúng gate/outcome**, không chỉ báo chung “job failed”.

### 38.8. Đánh giá

Một bài lab tốt giải thích rõ **copy gì được phép tạo, trong bao lâu, ai được đọc, dữ liệu nào phải bỏ từ đầu, điều kiện nào cho cutover và bằng chứng nào đủ đóng cleanup**. Kết quả cần ghi unknowns và giới hạn, giữ khả năng DR hợp lệ và không tạo thêm bản sao nhạy trong telemetry.

## 39. Checklist triển khai Temporary migration copy

### A. Trước khi tạo bản sao

- [ ] Migration có purpose, scope, decision owner, service owner và approval record.
- [ ] Biết source/target versions, tenants, data subjects/categories và lawful/contractual constraints.
- [ ] Có data dictionary/classification theo field, không chỉ table tag.
- [ ] Đã challenge necessity của full copy và chọn minimal fields/rows/time range.
- [ ] Có explicit schema/field contract, deny unknown sensitive fields.
- [ ] Có threat model cho source/staging/target/recipients/cross-border paths.
- [ ] Có rollback/DR policy và giới hạn window rõ.
- [ ] Có retention/expiry trigger, hold handling và cleanup owner per copy.
- [ ] Có copy inventory/lineage plan cho snapshots, versions, logs, CDC, CI, AI/venders.
- [ ] Có phân loại UNKNOWN/UNOBSERVED và kế hoạch bổ sung coverage.

### B. Security controls

- [ ] IAM đọc source, ghi target, validate và cleanup được phân quyền riêng.
- [ ] Service identities/temporary credentials có scope/time limit và audit.
- [ ] Không đưa secrets/keys/signed URLs vào code, CLI history, logs, CI.
- [ ] Source, target, staging, artifacts có encryption/secure transport phù hợp.
- [ ] KMS/key management không làm phá recovery trước thời hạn.
- [ ] DB/staging network boundaries và vendor endpoints được xác minh.
- [ ] Object bucket IAM/ACL không public khi chứa dữ liệu nhạy.
- [ ] Download links, file shares, cross-region replication được review.
- [ ] Role/tenant/purpose checks áp tại source/target/API, không chỉ frontend.
- [ ] Wrong-role/anonymous/other tenant tests chạy bằng synthetic records.

### C. Data movement và integrity

- [ ] Snapshot consistency boundary và CDC replay order được xác định.
- [ ] Backfill theo stable cursor/identity và field projection.
- [ ] Retention/deletion eligibility được áp theo authoritative policy.
- [ ] Mapping old IDs/new IDs/foreign keys đúng từng tenant.
- [ ] Idempotent retries và checkpointing xử lý failures.
- [ ] CDC key/header/payload và DLQ không chứa unapproved fields/secrets.
- [ ] Dual-write có source-of-truth/conflict/compensation plan.
- [ ] Shadow reads không log raw row diffs.
- [ ] Validation kiểm counts, invariants, authorizations, privacy, temporal correctness.
- [ ] Kết quả mismatches chỉ lưu safe refs/aggregates; protected diagnostics có TTL.

### D. Logs, monitoring và copies

- [ ] CI/test dùng synthetic fixtures trước, không full production clones mặc định.
- [ ] Loggers/ORM/HTTP/APM không raw serialize PII/secrets theo mặc định.
- [ ] Không có per-user IDs/email/path trong metrics labels.
- [ ] Inventory nhận biết physical versions, logical datasets và different recipients.
- [ ] Object storage/CI/tmp/volumes/DLQ/query caches được discover theo scope.
- [ ] Có scanner health/freshness và UNKNOWN state khi mất quyền.
- [ ] Metrics đo created/active/overdue/verified copies riêng.
- [ ] Alert unapproved destination, missing TTL, post-cutover copy creation.
- [ ] Không cộng chồng logical/physical bytes hoặc coi compression là deletion.
- [ ] Vendor backup assurances và unobserved surfaces có owner/follow-up.

### E. Cutover và rollback

- [ ] Go/no-go gate có integrity, authorization, privacy, DR readiness và approval.
- [ ] Cutover epoch/authoritative write direction/CDC offsets rõ.
- [ ] Old source bị giới hạn quyền và không tiếp tục được dùng sai purpose.
- [ ] Rollback snapshots còn chỉ trong approved window/hold.
- [ ] Rollback test có cả subject deletion/retention và tenant isolation.
- [ ] Stale caches/search/materialized views được xử lý theo policies.
- [ ] Cutover không tự đánh dấu all copies deleted.
- [ ] Nếu window gia hạn, có documented exception/expiry/owner.
- [ ] Stop temp copy producers trước khi cleanup.
- [ ] Positive tests xác minh valid backup/restore, academic records and access remain functional.

### F. Cleanup, verification và legal

- [ ] Disposition plan liệt kê staging DB, object versions, backups, CDC, CI và vendor copies.
- [ ] Có phân biệt DISPOSITION_REQUESTED, ACKNOWLEDGED, VERIFIED, ASSURED, UNKNOWN.
- [ ] Cleanup executor dùng exact copyRef/version/scope với authorization/idempotency.
- [ ] Legal hold/DR dependencies được review trước destructive operations.
- [ ] Không dùng HTTP 202 hoặc wrong-role 404 làm physical purge proof.
- [ ] Verify actual target postcondition và report backup/version limitations.
- [ ] Restore/replay reconciliation ngăn resurrect deleted/expired data.
- [ ] Temp IAM keys, network trusts, signed URLs và old accesses đã revoke.
- [ ] Offboarding vendors có return/deletion evidence/contract obligations.
- [ ] Remaining offline/third-party copies được ghi đúng unknown/assurance status.

### G. Governance và bàn giao

- [ ] Có owner/approver và escalation cho copy orphan, expired hoặc unclassified.
- [ ] Có CI/schema gate cho fields/categories/purpose changes.
- [ ] Exceptions time-bound và không tự nâng quyền vô hạn.
- [ ] Data subject rights/retention có authoritative ledger qua migration.
- [ ] Runbook hỗ trợ incident public dump, wrong tenant, vendor transfer và credential leak.
- [ ] Evidence ledger không chứa raw PII không cần.
- [ ] Test matrix có cả positive/negative scenarios, bằng chứng đúng scope.
- [ ] Dashboard ghi scan coverage, last observation, owner và unresolved conditions.
- [ ] Chỉ close migration sau disposition/hold/unknowns được review theo authority.
- [ ] Final handoff ghi đầy đủ **nguồn, copies, versions, mục đích, rollback status, trách nhiệm, phép xác minh và residual risk**.

## 40. Tổng kết và hướng triển khai thực tế

### 40.1. Lộ trình 1 — Thiết kế trước migration

Phân loại nguồn, xác minh purpose, mapping data categories, field/row requirements, tenant boundaries, source/target/recipient roles và security baseline. Thiết kế một copy inventory/ownership plan từ đầu, thay vì đợi cleanup mới đi tìm files.

### 40.2. Lộ trình 2 — Hạn chế nhân bản dữ liệu

Ưu tiên in-place/schema-first, approved field projection, source-bound transformations và synthetic testing. Chỉ tạo full snapshot, staging clone hoặc vendor transfer khi nhu cầu được giải trình và có owner/time-bound controls.

### 40.3. Lộ trình 3 — Chạy migration có kiểm

Áp scoped IAM, encryption, metadata, idempotency/consistency, CDC ordering, tenant authorization, safe logging và policy gates. Monitor versions/lag/bytes, but prioritize data categories, reachability and retention, không chỉ storage cost.

### 40.4. Lộ trình 4 — Đối soát business và privacy

Kiểm eligible record counts, FK/domain invariants, updates/deletes, wrong-tenant access, unknown fields, leaked secrets, log/CI copies và vendor egress. Một source-target checksum PASS không thay security/privacy reviews.

### 40.5. Lộ trình 5 — Cutover và rollback có hạn

Chỉ cutover khi go/no-go authority và recovery criteria đạt; lock down old source, giữ rollback snapshots có purpose/time/hold, thử restore và anti-resurrection. Không đánh đồng cutover thành hoàn tất cleanup.

### 40.6. Lộ trình 6 — Stop producers và xử lý mọi bản tạm

Sau rollback window, dừng new temp copy generation, thu hồi migration identities, dispose staging/exports/mapping/CI/DLQ/versions theo policy, kiểm per-target evidence. Với backup/vendor unknown, giữ scope/status trung thực và assigned owner.

### 40.7. Những điều không được khẳng định quá mức

Không tự hứa xóa vật lý mọi byte chỉ vì file biến mất khỏi listing; không tuyên bố staging “anonymous” vì bỏ tên/email; không hứa mọi vendor backup đã purge từ một HTTP ACK; không lấy scan outage thành kết quả sạch. Actual assurance phụ thuộc storage semantics, identity, evidence coverage, obligations và risk review.

### 40.8. Ghi nhớ

**Temporary migration copy là một data asset có vòng đời riêng, không phải file dùng xong tự biến mất.** Việc tạo bản sao cần điều kiện: **purpose đúng, dữ liệu tối thiểu, owner/label/recipient rõ, IAM và retention enforced, lineage/monitoring đầy đủ, rollback/DR hợp lệ và hậu điều kiện xóa được xác minh đúng phạm vi**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình chuẩn là **kiểm kê nguồn và phân loại → giới hạn fields/rows/tenants/time → đăng ký mọi snapshot/CDC/staging/export/backup copy → copy qua trust boundary đã duyệt → kiểm integrity/authz/privacy/utility → cutover và rollback window có giới hạn → dừng tạo copies mới → xử lý retention/holds/deletion theo target → verify và báo residual unknowns**.

Ba nguyên tắc quan trọng nhất:

1. **Migration không phải lý do để copy dữ liệu không cần thiết.** Full clone, raw error dump và stable hash đều có thể làm tăng exposure không có purpose.
2. **Đúng dữ liệu không đồng nghĩa đúng quyền hay đúng vòng đời.** CDC/backfill/cutover phải kiểm tenant, purpose, classification, retention và anti-resurrection.
3. **Cleanup cần bằng chứng, không chỉ trạng thái job.** Disposition requested/acknowledged/verified/backup assured/unknown là các trạng thái khác nhau; giữ đúng DR và legal holds thay vì delete mù quáng.

**Tài liệu tham khảo định hướng:** PostgreSQL backup/MVCC/logical replication/WAL documentation, Kafka/CDC/connector and DLQ semantics, Spring Boot/Spring Security/Micrometer, cloud storage object versioning/lifecycle/IAM/KMS and vendor migration documentation, OWASP Data Protection/Logging/Authorization guidance, NIST Privacy Framework và các nguyên tắc classification/minimization/retention/deletion/incident management. SQL, Java, YAML, JSON, PromQL, Mermaid, sample thresholds, IDs và case studies trong bài **chỉ để học**, không phải config/tool syntax production đã được kiểm, quy định pháp lý áp dụng chung hoặc chứng nhận migration đã compliant. Trước khi triển khai cần xác minh tool/version, quyền, hợp đồng, loại dữ liệu, business correctness, recovery plan và bằng chứng thực tế.
