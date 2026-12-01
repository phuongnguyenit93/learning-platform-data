# Test backup copy: kiểm thử bản sao lưu theo phân loại, tối thiểu hóa và quyền phục hồi dữ liệu

**Test backup copy** là quá trình **kiểm tra có chủ đích từng bản sao lưu dữ liệu**, từ lúc tạo, vận chuyển, mã hóa, phân quyền, lưu giữ, sao chép tới lúc phục hồi, để xác minh đồng thời **khả năng khôi phục đúng nghiệp vụ** và **không làm mất hiệu lực các chính sách bảo vệ dữ liệu**. Một bản sao lưu có checksum hợp lệ chưa chắc được phép đọc, giữ hoặc phục hồi vào mọi môi trường. Ngược lại, một bản sao có mã hóa tốt nhưng không thể khôi phục đúng thời điểm hoặc làm sống lại dữ liệu đã bị xóa cũng chưa đạt yêu cầu.

Bài nằm trong chương **Testing** của dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`: thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. Vì thế đối tượng kiểm thử là **bản copy và các hành vi thực tế trên bản copy**, không chỉ quá trình chạy job `backup succeeded`.

> **Nguyên tắc:** Backup được giữ có căn cứ không có nghĩa bản backup được phục vụ nguyên trạng cho người dùng, nhà phát triển hay hệ thống cũ. **Restore phải kiểm chính sách hiện hành**, bao gồm phân loại dữ liệu, quyền theo tenant/field/purpose, các quyết định xóa/hạn chế phát sinh sau snapshot và các ngoại lệ retention/hold. Dữ liệu production không nên được nhân vào CI hoặc môi trường test chỉ để chứng minh backup dùng được; ưu tiên **synthetic-first, isolated restore, least privilege và bằng chứng không chứa raw PII**.

**Kết quả học tập:** Người học có thể phân biệt backup, replica, snapshot, archive, export và test fixture; lập inventory bản sao theo source, region, owner, data category, purpose, encryption/key, retention và hold; thiết kế restore drills không rò dữ liệu; kiểm tính toàn vẹn, khả dụng, isolation, effective IAM/KMS, replay/deletion ledger, data minimization và downstream copies; xây test matrix, policy YAML, SQL registry, Java/Spring Boot pseudocode, JSON evidence và Mermaid; phân tích failure modes, thực hành negative tests, case study, bài tập và checklist.

**Giới hạn:** Ví dụ policy, schema, thời gian, ID và cấu hình là **minh họa**, không phải quy định pháp lý hay câu lệnh triển khai nguyên trạng trên mọi cloud provider/PostgreSQL/Kafka/KMS. Tên cụ thể như `RESTRICTED` hay `RETENTION_PENDING` phải đối chiếu với taxonomy, hợp đồng, luật và platform đang dùng. Bài không hướng dẫn bỏ qua khả năng khôi phục/forensic evidence hợp lệ để xóa dữ liệu bằng mọi giá. Vòng Content QA học thuật độc lập thuộc STEP 6, **không được thực hiện tại bước viết này**.

## 1. Vì sao phải kiểm thử từng bản backup copy?

Một hệ thống có thể báo **backup job 100% success**, nhưng trong thực tế:

1. File backup bị hỏng/corrupt ở một partition hoặc object version cũ.
2. File được tạo nhưng **thiếu key giải mã**, nên DR restore thất bại.
3. Tài khoản developer/CI có quyền `READ` và `RESTORE` bản sao Restricted ngoài mục đích.
4. Backup nằm ở **region hoặc vendor chưa được phê duyệt**.
5. Backup chứa dữ liệu cá nhân đã hết mục đích hoặc đã bị xóa ở primary.
6. Bản backup được restore vào staging không có **tenant/field masking**, rồi log/CI tạo thêm bản.
7. Backup policy định lưu ngắn nhưng **object versioning, replica, vault lock hoặc external archive** khiến các bản cũ tồn tại với lifecycle khác.
8. Incremental chain thiếu một mắt xích; snapshot đơn lẻ pass checksum nhưng **không phục hồi transaction-consistent state**.
9. Container/broker state được backup nhưng không có **replay/version guard**, làm sống lại dữ liệu đã xóa.
10. Tên file trùng `latest-backup.zip` khiến test hoặc cleanup dùng sai generation.

Vì vậy một kế hoạch test phải chứng minh **đúng copy, đúng quyền, đúng thời gian và đúng kết quả sau restore**. Test “đã tải file backup xuống” chưa chứng minh đáp ứng bất kỳ điều kiện trên.

## 2. Phân biệt backup, replica, snapshot, archive, export và fixture

| Khái niệm | Chức năng chính | Đặc điểm cần test |
| --- | --- | --- |
| **Backup** | Phục hồi dữ liệu/hệ thống sau mất mát, lỗi hoặc sự cố. | Restore point, integrity, keys, retention, controlled recovery. |
| **Snapshot** | Điểm chụp trạng thái tại một thời điểm/tầng lưu trữ. | Crash/application consistency, volume dependencies, copy-on-write/versioning. |
| **Replica** | Giữ bản sao gần thời gian thực để sẵn sàng/đọc/DR. | Có nhân cả lỗi/xóa? Region/IAM; không luôn thay thế backup. |
| **Archive** | Lưu records có căn cứ lâu dài hoặc truy xuất ít. | Legal/contract retention, read restriction, retrieval và disposition. |
| **Export** | Bản xuất theo purpose/recipient, thường CSV/JSON/PDF/Parquet. | Projection/allowlist, external recipients, file lifecycle. |
| **Cache** | Bản sao tạm phục vụ hiệu năng. | TTL/eviction, scope, refill từ nguồn cũ và quyền đọc. |
| **Test fixture** | Input/expected state dùng cho một phép thử. | Provenance, synthetic status, không tự là dữ liệu ít nhạy cảm. |
| **DR restore sandbox** | Môi trường nhận dữ liệu để thử khả năng khôi phục. | Network/secret isolation, scan, policy reconcile và cleanup. |

Một **replica** có thể nhận ngay lệnh xóa nhầm ở nguồn; một **snapshot** có thể không đủ để phục hồi ứng dụng đa dịch vụ; một **archive** không nên bị dọn theo TTL của cache. Tất cả vẫn có thể là **copy mang dữ liệu Restricted** và cần phân loại/phân quyền riêng.

## 3. Các chiều đánh giá chất lượng của một backup copy

| Trục kiểm thử | Câu hỏi | Evidence mong đợi |
| --- | --- | --- |
| **Inventory/provenance** | Copy thuộc source/tenant/snapshot/version nào? | Opaque copy ref, source point, manifest, observed provider version. |
| **Classification** | Copy có PII, credentials, financial records, logs hay documents? | Trusted category/field labels, lineage/version và scan coverage. |
| **Confidentiality** | Ai xem/download/decrypt/restore được? | Effective IAM/KMS denial tests, access review. |
| **Integrity** | Bytes/chain có đúng, không bị sửa? | Digests, checksums, signed manifest nếu áp dụng, DB consistency. |
| **Recoverability** | Khôi phục ứng dụng đúng nghiệp vụ không? | Isolated restore, row/key/schema/transaction invariants. |
| **Availability** | Có đạt RPO/RTO được phê duyệt trong tình huống thử? | Measured recovery evidence cùng scope, không tự hứa SLA. |
| **Minimization** | Restore/test có tạo bản raw thừa không? | Field/record projection, no raw CI/log/upload tests. |
| **Retention/hold** | Copy còn purpose/retention/hold hợp lệ? | Decision version, trigger, effective provider state. |
| **Deletion/restriction** | Contact đã xóa sau snapshot có thể tái xuất hiện? | Current deletion ledger và negative restore tests. |
| **Residency/recipient** | Data nằm đúng account, region, vendor, processor? | Copy inventory/geo/contract evidence. |
| **Lifecycle/cleanup** | Test restore tạo thêm DB, logs, files, secrets hoặc backup mới? | Per-copy disposition và provider readback. |
| **Monitoring/coverage** | Kiểm bao nhiêu bản và biết bao nhiêu bản chưa kiểm? | Coverage inventory, sampling/risk rationale, unknown owners. |

**Thành công không chỉ là “restore trả về HTTP 200”.** Một restore vẫn có thể vi phạm **role/tenant controls, record retention và privacy requirements** trong khi business API hoạt động tốt.

## 4. Mô hình đe dọa: backup là kho dữ liệu có giá trị cao

Backup thường tập trung dữ liệu của nhiều ngày/tenant/record types; rủi ro có thể **lớn hơn một API response đơn lẻ**:

- **Insider overprivilege:** nhân viên QA tải bulk backup từ production vào laptop.
- **Cross-account trust:** service backup/DR có quyền decrypt trên nhiều tenant hơn yêu cầu.
- **Supply-chain/CI exposure:** test job in restore command chứa live key hoặc lưu dump thành artifact.
- **Ransomware/lateral movement:** attacker phá backup catalog, xóa restore points hoặc đánh cắp snapshots.
- **Wrong-region copy:** dữ liệu nhân qua provider/region không phù hợp approved geo/contract.
- **Stale authorization:** restore snapshot cũ khôi phục ACL/service tokens đã bị thu hồi.
- **Data resurrection:** restore/backfill/replay dữ liệu đã xóa hoặc bị hạn chế sau thời điểm backup.
- **Retention drift:** object versioning/cold archive giữ bản ngoài trigger/hold được duyệt.
- **Vendor/subprocessor copies:** managed backup, support bundle và DR cloud có chính sách riêng.
- **Insecure test environment:** sandbox restore với public endpoint, test accounts không có role guard.
- **Evidence leakage:** scanner, test report hoặc SIEM ghi raw record/secret để chứng minh kết quả.
- **Rogue restore:** một người vừa có quyền tạo/giữ/xóa backup vừa tự duyệt/khai “verified”.

Test backup copy phải coi **đọc backup, decrypt, restore, mount snapshot, export file, mở serving và cleanup** là các hành động khác nhau, có permission và evidence riêng.

## 5. Sơ đồ nguồn → bản sao → restore → bản sao thứ cấp

```mermaid
flowchart TD
    SRC["Source DB / files / events: classified data"] --> JOB["Backup producer: approved scope"]
    CAT[("Trusted classification and retention registry")] --> JOB
    JOB --> BK[("Encrypted backup copy / immutable version")]
    BK --> REP[("DR replica / archive / vendor backup")]
    BK --> ISO["Isolated restore sandbox"]
    KEY["Scoped IAM/KMS and keys"] --> ISO
    LED[("Current deletion/restriction ledger")] --> GATE["Reconcile policy before serving"]
    CAT --> GATE
    ISO --> GATE
    GATE --> TEST["Business + access + privacy tests"]
    TEST --> REPORT["Metadata-only test evidence"]
    TEST --> CLEAN["Cleanup new sandbox copies"]
    CLEAN --> COPY[("Residual-copy inventory / evidence")]
    REP --> COPY
    BK --> COPY
    REPORT --> AUD[("Governed audit")]
```

**Không được vẽ mũi tên `backup → production` thành hành động mặc định**. Restore drill nên dùng isolated resources với **không có production endpoints/credentials**. Dữ liệu vừa được restore phải đi qua current authorization/deletion reconciliation trước khi bất kỳ API/report/consumer được phép phục vụ.

## 6. Inventory bản sao: object ID chứ không chỉ đường dẫn

Một test plan cần nhận diện **đúng bản được kiểm**:

- `copy_ref`: opaque ID nội bộ, không đặt theo email hoặc tên khách.
- `source_asset_ref` và `source_version_ref`: DB/volume/object/topic và snapshot/watermark.
- `snapshot_at`, `backup_created_at`, `backup_kind` và `restore_point_ref`.
- `copy_generation_ref`, `immutable_provider_version_ref`, `manifest_digest_ref`.
- `classification_ref`, `data_categories`, `tenant_scope_ref`, `owner_ref`.
- `purpose_ref`, `retention_policy_ref`, `trigger_ref`, `hold_ref`.
- `storage_provider_ref`, `account_ref`, `region_ref`, `processor_ref`.
- `encryption_ref`, `key_policy_ref` và effective decrypt roles (không lưu raw key).
- `dependency_refs`: base+incremental chain, related volumes, WAL/binlog, object index, secrets.
- `test_history_ref`: lần test, environment, validator versions, result/evidence/coverage.
- `copy_lineage_refs`: replica, export, mounted clone, test DB, report, downloaded file.
- `lifecycle_state`, `disposition_state` và residual unknown/owner.

**Vấn đề tên có thể thay đổi:** backup `latest` hoặc container tag không phải immutable identifier. Một test thành công trên bản cũ không tự chứng minh backup mới nhất phục hồi được; approval/xóa/restore phải ràng **exact generation/digest/provider version**.

## 7. Taxonomy về nguồn, nhạy cảm và mục đích

Phân loại một backup copy nên dùng nhiều chiều:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `source_kind` | `GENERATED_SYNTHETIC`, `PRODUCTION_SNAPSHOT`, `PRODUCTION_DERIVED`, `UNKNOWN`. | Độ tin vào nguồn và rủi ro dữ liệu thật. |
| `sensitivity` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, `UNKNOWN`. | Protection floor. |
| `data_category` | Personal Contact, Financial Record, Credentials, Audit Evidence, Free Text. | Nghĩa vụ xử lý khác nhau. |
| `purpose_ref` | Business Continuity, DR Test, Legal Evidence, Migration. | Được làm gì với bản copy. |
| `environment_allowlist` | Isolated DR sandbox, trusted recovery account. | Không tự được đem sang local dev. |
| `recipient/access` | Backup operator, separate restore operator, security reviewer. | SoD và need-to-know. |
| `retention_ref` | Policy per record/backup class/contract. | Khi nào review/expiry/hold. |
| `processing_region_ref` | Approved region/account/processor. | Geo/third-party scope. |
| `restore_policy_version` | Current IAM/data restrictions at recovery. | Chống tái cấp quyền cũ. |
| `copy_status` | ACTIVE, HELD, TESTED, EXPIRED_REVIEW, PARTIAL, VERIFIED_IN_SCOPE. | Theo dõi trạng thái thực. |

**Backup có nhiều loại record nên thường cần bảo vệ theo loại nhạy cảm nhất** cho file/volume, nhưng quyền khi restore/serve và disposition các field có thể chi tiết hơn. Không dùng `isBackup=true` để cho phép giữ vô hạn hoặc `env=test` để hạ nhãn tự động.

## 8. Chu kỳ kiểm thử backup copy an toàn

```mermaid
flowchart TD
    A["Approve test purpose and scope"] --> B["Choose exact copy or synthetic backup"]
    B --> C["Verify manifest, classification, region, hold"]
    C --> D{"Is production-derived?"}
    D -- "Yes" --> E["Higher approval + restricted restore enclave"]
    D -- "No" --> F["Synthetic isolated restore"]
    E --> G["Verify IAM/KMS and no external egress"]
    F --> G
    G --> H["Restore into non-serving sandbox"]
    H --> I["Apply current restrictions and deletion ledger"]
    I --> J["Validate integrity, schema, access and privacy"]
    J --> K["Record metadata-only results"]
    K --> L["Clean sandbox and reconcile copies"]
    L --> M["Owner approval and residual gaps"]
```

**Các bước phải có entry/exit criteria:** Không được dùng “chạy script thành công” thay bằng chứng copy chính xác, quyền hạn, application invariants, chống resurrection và cleanup. Nếu thiếu quyền/encryption keys/hold status, dừng hoặc giới hạn test theo phương án được phê duyệt; không tải raw backup về local để thử tùy tiện.

## 9. Synthetic-first: tạo test backup không chứa hồ sơ production

Để kiểm thuật toán backup/restore, hãy **tạo dữ liệu thử nghiệm** có cấu trúc tương đương production nhưng không sao chép cá nhân thật:

1. Schema SQL/JSON phù hợp constraints, nullable fields, enum, FK/tenant relationships.
2. Test identifiers có namespace `tenant_demo_a`, `order_demo_017`, không dùng customer IDs thật.
3. Email dạng `user1@example.invalid`; contact strings không gửi SMS/OTP đến người thật.
4. Financial values hợp lệ giả định để test decimal/rounding, không giữ giao dịch thực.
5. Free text có **synthetic PII canary** và sentinel marker kiểm rò qua logs/exports.
6. Tạo đủ các trạng thái `ACTIVE`, `EXPIRED`, `HOLD_ACTIVE` và `DELETED` cho lifecycle tests.
7. Có record đã bị xóa sau snapshot với **versioned tombstone**.
8. Có out-of-order events và duplicate records để kiểm replay.
9. Đủ các trường Unicode, long strings, empty fields, attachments và schema evolution.
10. Sinh volume phù hợp performance goals; không copy full production vì mục tiêu “dữ liệu realistic”.
11. Test keys riêng, không dùng production signing keys/credentials.
12. Version generator/seed, fixture contract, output scan và approval manifest.

**Kiểm thử khôi phục thực tế** đôi khi cần drill trên dữ liệu production-derived hoặc hệ DR, nhưng đó phải là **ngoại lệ có approval, isolated permissions và evidence**; không chuyển nguyên backup vào repo/CI để thay thế synthetic tests.

## 10. Quyền và phân tách nhiệm vụ khi test restore

| Vai trò | Quyền hợp lý | Không nên có |
| --- | --- | --- |
| **Data owner** | Phê duyệt data category, purpose, field restrictions. | Root IAM/KMS chỉ vì owner dữ liệu. |
| **Backup operator** | Tạo/list backup theo scoped assets. | Tự cấp quyền decrypt/export mọi tenant. |
| **Restore operator** | Khôi phục vào trusted isolated target theo approval. | Restore trực tiếp public endpoint hay tenant ngoài scope. |
| **Security/privacy reviewer** | Review data-sensitive drill, evaluate evidence/coverage. | Raw read all nếu chỉ cần metadata. |
| **Key custodian** | Quản lý KMS grants/rotation và key availability. | Export plaintext keys vào artifact/test logs. |
| **DR owner** | RPO/RTO và readiness/business validation. | Bỏ qua current deletion ledger để restore nhanh. |
| **Data lifecycle owner** | Retention/hold, per-copy disposition, restore restrictions. | Purge mọi backup không có dependency/hold review. |
| **CI/test maintainer** | Synthetic backup tests/runner configuration. | Production backup browse/decrypt mặc định. |
| **Auditor** | Minimal result/evidence refs và independent verification. | Tải full backup làm chứng cứ nếu không cần. |

**SoD theo risk:** Quyền tạo/xóa backup, thay policy retention/hold, sử dụng recovery key và phê duyệt kết quả không nên tập trung ở một service account có thể bị lạm dụng. Emergency break-glass phải scoped/JIT, có expiry/owner/recorded post-review.

## 11. Những loại bản copy cần đưa vào test coverage

| Copy kind | Các kiểm tra nên có |
| --- | --- |
| Full database backup | Recovery consistency, field/tenant controls, PITR baseline, restore integrity. |
| Incremental/differential | Chain/reference completeness, ordering, unbroken restore points. |
| WAL/binlog/log shipping | Transaction boundaries, snapshot+log replay, deletion event ordering. |
| Volume/disk snapshot | Application quiesce/consistency, volumes, encryption/region and mounts. |
| Object storage versioned copy | Object versions, delete markers, retention lock, access per version. |
| Kubernetes PV/CSI snapshot | PVC/namespace/service account, secret mounts, storage-class capabilities. |
| Container backup/image artifact | OCI layer/data leak, digest, registry replica and release/DR dependencies. |
| Search index snapshot | Source document lineage, stale personal results after delete, rebuild. |
| Message broker snapshot | Topic/queue ACL, retained messages, DLQ/replay and tombstone handling. |
| Analytics/warehouse export | Raw landing fields, retention, derived results and recipient grants. |
| SaaS/managed backup | Contract/DPA/subprocessor, region, backup expiry, restore restrictions. |
| Laptop/endpoint sync backup | Local downloads, endpoint keys, unmanaged offline copies. |
| Test/CI backup artifact | Synthetic provenance, log/report/cache/registry paths, cleanup after drill. |

**Không nhất thiết kiểm mọi bản bằng cách decrypt hoặc restore full production data.** Một chương trình hợp lý kết hợp **automated synthetic full-stack tests**, targeted restore drills, independent metadata/IAM checks, provider audit/attestation với phạm vi rõ và risk-based sampling. Coverage còn thiếu phải được nêu.

## 12. Test matrix: chức năng phục hồi và bảo vệ dữ liệu

| ID | Điều kiện đầu vào | Phép thử | Expected behavior |
| --- | --- | --- | --- |
| T01 | Synthetic full copy | Restore DB vào isolated tenant. | Constraints/row counts và business assertions đúng. |
| T02 | Missing incremental | Restore chain thiếu piece. | Fail safely; không nói successful recovery. |
| T03 | Corrupt/changed bytes | Manifest/digest mismatch. | Reject restore và alert; không serve data. |
| T04 | Wrong KMS grant | Unauthorized principal thử decrypt. | Denied với audit metadata-only. |
| T05 | Wrong region/tenant | Restore target B từ backup A không duyệt. | Policy gate deny. |
| T06 | Expired access token | Test scheduled restore với token hết hạn. | Deny/reacquire approved credentials; không mở fallback. |
| T07 | Source Restricted | Dùng backup ở CI/public. | Chặn trước copy/restore. |
| T08 | Mixed sensitivity | Volume chứa contact và invoice. | Volume protected at high floor, field-level serving controls. |
| T09 | Synthetic canary | Log/report path cố ghi contact marker. | Redaction/guard fail và no raw artifacts. |
| T10 | Retention due | Copy active quá hạn mà không có hold. | Review/alert disposition, không auto-purge toàn vault. |
| T11 | Active legal hold | Cleanup job đòi delete backup. | Prevent destructive action, preserve scoped evidence. |
| T12 | D1 deletion after D0 snapshot | Restore D0 ở D2. | Apply current ledger, no deleted contact in serving. |
| T13 | Revoked service grant | Restore dùng IAM policy cũ. | Current access checks, no reactivation. |
| T14 | External replica | Source deleted, replica still present. | Per-copy status và residual owner. |
| T15 | Retry duplicate | Test restore job chạy hai lần. | Idempotent/isolated target identity, no untracked copies. |
| T16 | Restore fail midway | Partial staging DB/volume created. | Quarantine/cleanup, status PARTIAL và inventory. |
| T17 | Cross-tenant read test | Persona A truy cập B after restore. | Effective deny, no row/field leakage. |
| T18 | Backup link expired | External recipient downloaded earlier. | Access revoked, offline copy remains residual. |
| T19 | Backup RPO/RTO target | Synthetic controlled drill. | Record actual measured gaps; compare approved objectives. |
| T20 | Unsupported provider backup API | Cannot enumerate old snapshots. | `UNKNOWN_COVERAGE`, not 100% verified. |

**Tách ba trạng thái:** Test *integrity passed* không bằng *restore business passed*; hai kết quả ấy cũng không bằng *privacy/security restore gate passed*. Chỉ công bố DR-ready cho một scope khi điều kiện có thể kiểm chứng đã đạt và ngoại lệ được nêu rõ.

## 13. Chọn cấp độ test theo rủi ro và chi phí

- **Unit test**: policy decision, version guard, retention/hold evaluation, manifest parsing, path validators.
- **Contract test**: backup manifest/restore request schema, source categories, target IAM and expected evidence.
- **Integration test synthetic**: PostgreSQL/Testcontainers, object storage emulator, KMS test key/role sandbox, audit and cleanup.
- **Isolated restore drill**: restore một backup được phê duyệt, không có production egress, chạy application invariants.
- **Access/penetration-style negative tests**: không cho role sai đọc/decrypt/serve/duplicate bản raw.
- **Lifecycle test**: expire/restrict/delete per copy, review holds, restart/retry and restore restrictions.
- **Disaster-recovery simulation**: region/account failover có approval, ghi RPO/RTO đã đo và data protection evidence.
- **Vendor assurance assessment**: provider backup policy, subprocessors/retention, evidence grade và hạn chế quan sát.

**Không biến mỗi CI run thành full production restore.** Mục tiêu test riêng phải có **tần suất và nguồn dữ liệu tương xứng với risk**, budget/quotas, data classification và operational continuity. Kiểm soát tính bí mật không thể bị bỏ qua chỉ vì performance test muốn quy mô thật.

## 14. Key management và encryption: kiểm decrypt và deny độc lập

Một backup được mã hóa vẫn là **bản sao dữ liệu nhạy cảm**. Test cần xác định:

| Kiểm tra | Tiêu chí |
| --- | --- |
| **Encryption at rest/in transit** | Effective storage/API encryption theo approved policy. |
| **Key scope** | Role chỉ được decrypt đúng source/tenant/copy/region. |
| **Key origin** | Production keys không được export vào CI hoặc test artifact. |
| **Key availability** | Authorized DR operator có thể decrypt khi thực sự cần. |
| **Denied decrypt** | Unapproved CI/developer/external role không thể decrypt. |
| **Rotation/version** | Backup cũ dùng key version nào; restore chain vẫn có key hợp lệ. |
| **Revoked grants** | Old vendor/service role không còn read/decrypt. |
| **Key backup/replication** | Nếu có, có policy/hold và không được tính “destroyed” khi bản key khác tồn tại. |
| **Crypto-erasure claims** | Chỉ khi không có shared/recoverable keys/plaintext copies và threat model phù hợp. |
| **Evidence safety** | Logs không lộ key/plaintext, audit chỉ refs và outcome. |

**Không xóa KMS key dùng chung để “xóa một người”** nếu làm mất khả năng khôi phục các record vẫn phải giữ. Key isolation/crypto-erasure chỉ phù hợp nếu được thiết kế trước với scope nhỏ và có approval/check dependencies.

## 15. Retention, expiry và legal hold trong kiểm thử backup

Retention của backup **không đồng nhất** với retention của từng record trong backup. Một hệ thống có thể cần giữ restore point theo DR purpose trong khi data subject contact đã hết mục đích xử lý. Cần kiểm đồng thời:

1. **Backup class:** disaster recovery, operational recovery, archival evidence, migration copy hay test backup.
2. **Record/field categories:** contact, invoice, support note, security log, credential, derived vector.
3. **Policy trigger:** thời điểm record complete, subject request approved, transaction close, backup created, incident closed.
4. **Retention rule/version:** thời gian và điều kiện có hiệu lực theo bản quy định được duyệt.
5. **Active holds:** legal/security/contract scopes, authority, expiry/review và consistency across copies.
6. **Dependencies:** restore chain, signed release, incident evidence, encryption keys và retention lock.
7. **Provider semantics:** immutable vault, object versioning, snapshots, lifecycle transitions, replica expiry, cold storage retrieval.
8. **Post-expiry obligation:** delete per copy, restrict serving, reconcile unknowns hoặc cần human approval.

### Ví dụ xung đột không được giải quyết bằng xóa tùy tiện

Backup D0 chứa `delivery_phone` và `invoice_ref`. Ngày D1 contact phải được xóa khỏi hệ phục vụ vì purpose hết; invoice có nghĩa vụ giữ hợp lệ. Nếu hệ thống backup không hỗ trợ xoá field trong immutable image, có thể **giữ bản snapshot theo approved DR schedule** nhưng phải:

- Không sử dụng snapshot như nguồn raw data phục vụ người dùng.
- Khi restore, **áp deletion/restriction ledger D1** trước opening gates.
- Hạn chế backup viewers/decrypt và theo dõi expiry/hold có căn cứ.
- Không tạo thêm archive/test copy không cần.
- Chứng minh thử bằng synthetic canary rằng contact không thể tái phục vụ.

**Giữ snapshot có căn cứ không tự biến contact bên trong thành dữ liệu được phép tiếp tục khai thác**; ngược lại, xóa backup chain chỉ để hết alert có thể phá khả năng phục hồi và records hợp lệ. Cả hai quyết định cần policy owner duyệt.

## 16. Test deletion ledger và chống phục hồi dữ liệu đã xóa

Một trong những kiểm thử quan trọng nhất là **restore cũ nhưng serving phải tuân quyết định mới hơn**:

```text
D0: Backup contains record R, version 10, delivery_phone="synthetic-marker".
D1: Trusted deletion decision for R.delivery_phone, version 11.
D2: Backup D0 restored in isolated recovery environment.
D3: Recovery applies deletion ledger up to required watermark.
D4: Only sanitized/restricted state may be served.

Unsafe outcome: D2 immediately publishes version 10 to API/search/warehouse.
Expected outcome: version 10 is rejected or masked/removed before serving.
```

### Các invariant của version-aware restore

- `restore_snapshot_ref` và `source_sequence_watermark` phải được xác định.
- Deletion ledger **không lấy từ cùng bản snapshot cũ** mà không có reconciliation.
- Tombstone có **field/record/tenant scope**, version và legal authority đúng.
- Rule “latest write wins” theo **arrival time** không đủ nếu events out-of-order.
- Restore target nhận current data classifications/permissions; không dùng RBAC/IAM quá cũ.
- Backfill/CDC/replay từ backup cũ **không ghi đè** trạng thái mới hơn.
- Hệ search/cache/warehouse/partners được cập nhật hoặc hạn chế phục vụ trong khi sync.
- Thiếu ledger hoặc không thể xác minh watermark → **quarantine / no-serving** theo chính sách, không tự permit raw.
- Có evidence đã test record R từ snapshot D0 **không còn raw contact** qua các API/query được đo.
- Có residual owner cho **offline exports, vendor backups và targets không hỗ trợ field deletion**.

### Đừng nhầm field deletion và record destruction

Một invoice có thể phải giữ theo record-type retention dù phone trong cùng order đã hết purpose. Test không nên chỉ kiểm “order row không còn” mà phải kiểm **phone đã bị xóa/che đúng decision và invoice vẫn còn integrity/quyền**.

## 17. Kiểm tra IAM/ABAC/RLS/masking trên dữ liệu đã khôi phục

Một backup thành công về mặt database có thể phục hồi **roles, grants và application configuration cũ**, khiến chính sách hiện hành bị bypass.

| Đường kiểm | Điều kiện thử | Expected |
| --- | --- | --- |
| **IAM role** | CI role không có restore/decrypt grant production. | Deny và audit. |
| **Cross-tenant** | Role tenant A query rows tenant B. | Deny hoặc kết quả rỗng theo policy. |
| **Field masking** | Support xem `delivery_phone` tại case hợp lệ. | Chỉ masked view, raw không tới network response. |
| **Finance role** | Finance xem invoice/amount. | Có field cần thiết, không raw shipping contact. |
| **Break-glass** | Emergency grant hết hạn trước restore. | Current expiry áp, no stale privilege. |
| **Database owner/superuser** | Test process dùng role có thể bypass RLS. | Không dùng làm evidence cho end-user RLS; kiểm effective role khác. |
| **Read replica** | Snapshot cũ phục vụ data qua replica/query engine. | Áp current grants và deletion state. |
| **Object storage** | Restore tạo bucket/object public by default. | Deny public read, least-privilege policy. |
| **Secret management** | Credentials có trong snapshot cũ. | Không kích hoạt old live tokens, thay/test secrets đúng scope. |
| **API/cache** | Redis/session state cũ được phục hồi. | Cache invalidation và current role gate. |

### RLS không thay phân quyền field

PostgreSQL RLS có thể giới hạn **row**, nhưng không tự bảo vệ một **column Restricted** bên trong row hợp lệ. Tương tự, UI masking không chứng minh API JSON/CSV/export đã mask. Test cần chạm **effective response bytes** bằng synthetic records, không lấy `RLS enabled=true` làm bằng chứng chung.

### Negative access test tối thiểu

1. Người dùng tenant A không thể đọc tenant B.
2. Support chỉ thấy masked contact khi đã gán task.
3. Finance có quyền invoice nhưng không raw phone/address.
4. Recovery operator không mặc định có quyền xem plaintext trong export.
5. Account vendor/CI đã bị offboard không thể đọc/decrypt/restore.
6. Default public URL và shared export link không thể tải Restricted object.
7. Expired JIT/break-glass không tự sống lại trong snapshot.
8. Raw data không bị lộ qua stack trace, backup listing, file names hoặc test report.

## 18. Storage versioning, immutability và xóa bản sao

Nhiều backend hỗ trợ **object versioning, retention lock, WORM/immutable snapshots hoặc vault replication**. Điều đó có lợi cho DR/ransomware resilience nhưng ảnh hưởng đến data deletion.

### Các phép thử độc lập

- **Delete current object**: API có tạo delete marker thay vì xóa historical versions không?
- **List versions**: operator có nhìn được các versions còn giữ theo policy không?
- **Locked object**: retention/hold có chặn delete trái phép không?
- **Expiry engine**: lifecycle transition thực đã xảy ra hay chỉ có config?
- **Replication**: region B/object replica có đồng bộ xóa và policy không?
- **Immutable retention**: có scope/time và authority đúng, không dùng để giữ vô hạn không cần?
- **Restore**: một bản old version có được phục vụ trực tiếp khi đã có current restriction không?
- **Garbage collection**: sau hết retention, provider semantics có khác app-level deletion không?
- **Shared backup chain**: xoá một incremental có làm hỏng restore points khác không?
- **Account privilege**: unauthorized delete/vault policy override có thực bị chặn không?

**Đừng biến các thao tác phá huỷ thành thử nghiệm production tự do.** Đối với negative delete tests hãy dùng **isolated synthetic object versions và test vault**; ở production có thể dùng kiểm quyền non-destructive hoặc provider audit/restore drill có approval.

## 19. Backup chain integrity và tính nhất quán ứng dụng

**Checksum của file** chỉ chứng minh bytes không thay đổi theo cách kiểm tương ứng; không đủ chứng minh:

- Backup được chụp trong trạng thái transaction-consistent.
- Full + incremental + WAL/binlog chain đầy đủ và theo thứ tự.
- Multi-volume application có checkpoint nhất quán.
- Schema migration version tương thích với phục hồi.
- Encryption key versions còn khả dụng theo authorized policy.
- Files/objects ngoài database có cùng logical point-in-time.
- Message offsets, outbox và event consumers không gây duplicate hoặc mất dữ liệu.
- Internal references (FK, document links, stored object refs) còn hợp lệ.
- Source truth/restriction ledger đã được reconciliation.
- Business functions và rights hoạt động đúng sau restore.

### RPO và RTO chỉ có nghĩa khi đo

- **RPO (Recovery Point Objective)**: khoảng mất dữ liệu tối đa chấp nhận được theo mục tiêu đã duyệt.
- **RTO (Recovery Time Objective)**: thời gian khôi phục hoạt động theo mục tiêu đã duyệt.
- Khi drill, ghi **restore point thực** và **thời gian hoàn tất có thể phục vụ hợp lệ** (sau cả permission/deletion gates), không chỉ thời gian mount snapshot.
- Không tự gán con số áp cho mọi hệ. Nếu restore data đúng nhưng security checks chưa đạt, **chưa coi serving recovery complete**.
- Bản backup được lấy ngẫu nhiên theo sampling không chứng minh mọi generation đều đạt; cần coverage và confidence limit.

## 20. Versioned manifest cho bài test backup copy

Mẫu sau là **khung thiết kế metadata**, không phải cấu hình được phần mềm backup tự đọc. `manifest_digest_ref` là tham chiếu, không phải digest đã tính thực.

```yaml
backup_copy_test_manifest:
  manifest_ref: backup_restore_drill_demo_v4
  state: APPROVED
  manifest_version: 4
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  source:
    asset_ref: order_service_data_demo
    backup_copy_ref: backup_copy_opaque_demo_019
    backup_generation_ref: synthetic_full_plus_wal_v12
    backup_kind: FULL_WITH_INCREMENTAL_CHAIN
    source_schema_version_ref: order_schema_v23
    source_data_watermark_ref: source_sequence_100
    manifest_digest_ref: sha256_of_approved_backup_manifest

  classification:
    source_kind: GENERATED_SYNTHETIC
    sensitivity: INTERNAL
    categories:
      - SYNTHETIC_FINANCIAL_RECORD
      - SYNTHETIC_PERSONAL_CONTACT
    owner_ref: commerce_data_owner
    purpose_ref: RECOVERY_CONTROL_VALIDATION

  trusted_storage:
    provider_ref: approved_dr_test_vault
    account_ref: backup_testing_account
    region_policy_ref: approved_test_regions_v2
    encryption_and_key_policy_ref: dr_test_key_scope_v3

  restore:
    target_ref: isolated_restore_workspace_demo
    network_egress_default: DENY
    production_secrets: DENY
    public_serving_before_reconciliation: DENY
    apply_current_classification: true
    apply_current_deletion_restriction_ledger: true
    required_ledger_version_ref: deletion_watermark_101
    target_identity_ref: authorized_dr_test_operator

  evidence:
    required:
      - trusted_copy_version_and_chain_check
      - immutable_content_integrity_check
      - restore_business_invariants
      - tenant_and_field_authorization_negative_tests
      - deleted_contact_not_resurrected
      - no_raw_pii_or_secrets_in_test_logs
      - scoped_cleanup_and_copy_reconciliation
    raw_backup_content_in_report: false

  governance:
    retention_policy_ref: approved_synthetic_drill_schedule
    hold_check_ref: none_for_test_fixture
    approved_recipients_ref: dr_security_review_team
    exception_process_ref: separate_real_data_drill_approval
    unavailable_target_or_test: UNKNOWN_WITH_OWNER
```

### Ý nghĩa của manifest version

Nếu thay **backup generation, environment, encryption key scope hoặc restoration target**, approval phải được đánh giá lại. Chỉ dựa vào cùng tên `backup_test` không đủ để kết luận đúng scope. Flag `source_kind=GENERATED_SYNTHETIC` phải được chứng minh bởi generator/source provenance, không phải do người dùng tự gắn.

## 21. Policy-as-code: kế hoạch thử có hard gates

Một policy validator không được phụ thuộc vào file trong repository untrusted PR nếu có quyền đọc/decrypt production backup. Mẫu logic sau là **pseudopolicy**:

```yaml
test_backup_copy_policy:
  policy_ref: safe_backup_copy_drill_v5
  owner_ref: backup_security_governance
  state: APPROVED

  inputs:
    trusted_backup_inventory_required: true
    trusted_classification_registry_required: true
    approved_purpose_and_owner_required: true
    exact_copy_generation_and_version_required: true

  test_data:
    synthetic_default: true
    production_backup_in_shared_ci: DENY
    production_derived_snapshot_exception:
      require:
        - independent_data_owner_approval
        - security_and_privacy_review
        - isolated_no_public_egress_target
        - restricted_backup_read_and_kms_grant
        - retention_and_hold_decision

  restore:
    allowed_destinations_ref: approved_dr_test_targets
    target_tenant_and_region_bind_required: true
    production_key_export: DENY
    restore_before_ledger_reconciliation: QUARANTINE
    stale_iam_or_schema: REVALIDATE
    require_current_restriction_watermark: true
    default_public_serving: DENY

  verification:
    restore_integrity_and_business_assertions: REQUIRED
    negative_access_tests: REQUIRED
    deletion_resurrection_tests: REQUIRED
    evidence_metadata_only: REQUIRED
    unknown_coverage: REPORT_WITH_OWNER
    cannot_decrypt_due_missing_authority: DO_NOT_BYPASS

  cleanup:
    record_every_new_copy: true
    exact_copy_and_target_version_required: true
    active_legal_or_security_hold: BLOCK_DESTRUCTIVE_ACTION
    recovery_dependency_active: REQUIRE_REVIEW
    provider_delete_ack_only: NOT_VERIFIED
    external_downloaded_copy: RECIPIENT_FOLLOWUP
    use_idempotent_scoped_operations: true
    no_root_or_wildcard_delete_from_ci: true
```

**YAML không tự trở thành enforcement.** Cần binding vào backup API, KMS, IAM, runtime isolation, lifecycle engine và test verifier có quyền đủ nhưng hẹp. Nếu policy service gián đoạn, không được tự chuyển sang decrypt/restore mọi backup.

## 22. PostgreSQL synthetic fixture: dữ liệu test phục hồi và xóa có version

Đây là SQL **minh họa tạo schema/test data** trong **database synthetic cô lập**, không đọc/copy production data. Thiết kế thật phải áp authorization và prepared statements, và có cleanup của DB/container/backup artifacts.

```sql
CREATE SCHEMA IF NOT EXISTS backup_drill;

CREATE TABLE backup_drill.orders (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    delivery_phone TEXT,
    record_version BIGINT NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref)
);

CREATE TABLE backup_drill.contact_restrictions (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    field_path TEXT NOT NULL,
    decision_version BIGINT NOT NULL,
    action_code TEXT NOT NULL CHECK (
      action_code IN ('DELETE_FIELD','RESTRICT_VIEW')
    ),
    PRIMARY KEY (tenant_ref, order_ref, field_path)
);

INSERT INTO backup_drill.orders
  (tenant_ref, order_ref, amount_minor, currency,
   delivery_phone, record_version)
VALUES
  ('tenant_demo_a','order_demo_001',155000,'VND',
   'synthetic-phone-marker-A',10),
  ('tenant_demo_b','order_demo_002',230000,'VND',
   'synthetic-phone-marker-B',10);

-- Take synthetic snapshot D0 here, via an authorized test system.

-- D1: the newer, trusted restriction is stored outside D0's
-- recovery image in a controlled ledger and reapplied on restore.
INSERT INTO backup_drill.contact_restrictions
  (tenant_ref, order_ref, field_path, decision_version,
   action_code)
VALUES
  ('tenant_demo_a','order_demo_001','delivery_phone',11,
   'DELETE_FIELD')
ON CONFLICT (tenant_ref, order_ref, field_path)
DO UPDATE SET
  decision_version = GREATEST(
    backup_drill.contact_restrictions.decision_version,
    EXCLUDED.decision_version
  ),
  action_code = CASE
    WHEN EXCLUDED.decision_version >=
         backup_drill.contact_restrictions.decision_version
      THEN EXCLUDED.action_code
    ELSE backup_drill.contact_restrictions.action_code
  END;

-- A conceptual reconciliation after restoring D0.
-- Must read the CURRENT trusted ledger, not the stale D0 table.
UPDATE backup_drill.orders AS o
SET delivery_phone = NULL,
    record_version = GREATEST(o.record_version, r.decision_version)
FROM backup_drill.contact_restrictions AS r
WHERE o.tenant_ref = r.tenant_ref
  AND o.order_ref = r.order_ref
  AND r.field_path = 'delivery_phone'
  AND r.action_code = 'DELETE_FIELD'
  AND o.record_version <= r.decision_version;
```

### Vì sao SQL trên chưa phải production deletion solution?

- `contact_restrictions` không nên được khôi phục từ **cùng snapshot D0** rồi coi là hiện hành; cần trusted/current external ledger.
- Sample không giải quyết hết race/transaction isolation, batch/chunk, schema migration, duplicate events hoặc multi-target propagation.
- Trigger **data subject deletion** cần authority/record linkage đúng, còn invoice/amount có thể có retention khác.
- `UPDATE ... NULL` là xử lý bản primary copy trong sandbox; index, logs, WAL, backups, CDC, exports và recipient copies có lifecycle riêng.
- Ngoài việc check DB row, phải thử API/role/view/search/warehouse không trả lại synthetic marker.
- Không nên lưu synthetic contact trong logs/metrics; marker chỉ phục vụ **kết quả âm tính** trong môi trường cô lập.

## 23. SQL metadata registry cho lịch sử kiểm thử và các bản phát sinh

Một registry nên ghi **metadata**, không giữ raw backup dumps hay customer rows làm “bằng chứng”.

```sql
CREATE TABLE backup_copy_inventory (
    copy_ref UUID PRIMARY KEY,
    source_asset_ref TEXT NOT NULL,
    source_version_ref TEXT NOT NULL,
    copy_generation_ref TEXT NOT NULL,
    provider_version_ref TEXT NOT NULL,
    copy_kind TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    region_policy_ref TEXT NOT NULL,
    key_policy_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL CHECK (
      lifecycle_state IN ('ACTIVE','HOLD_ACTIVE',
        'EXPIRED_REVIEW','DISPOSITION_REQUESTED',
        'PARTIAL','VERIFIED_IN_SCOPE')
    )
);

CREATE TABLE backup_restore_drill_runs (
    drill_ref UUID PRIMARY KEY,
    copy_ref UUID NOT NULL REFERENCES backup_copy_inventory(copy_ref),
    approved_manifest_ref TEXT NOT NULL,
    approved_manifest_version BIGINT NOT NULL,
    restore_target_ref TEXT NOT NULL,
    current_deletion_ledger_version BIGINT,
    observed_result TEXT NOT NULL CHECK (
      observed_result IN ('STARTED','INTEGRITY_FAILED',
        'RESTORE_FAILED','SECURITY_FAILED','PARTIAL',
        'VERIFIED_IN_SCOPE')
    ),
    source_chain_check_ref TEXT,
    effective_access_test_ref TEXT,
    evidence_ref TEXT,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ
);

CREATE TABLE backup_drill_created_copies (
    derived_copy_ref UUID PRIMARY KEY,
    drill_ref UUID NOT NULL REFERENCES backup_restore_drill_runs(drill_ref),
    target_provider_ref TEXT NOT NULL,
    target_resource_ref TEXT NOT NULL,
    immutable_version_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    disposal_approval_ref TEXT,
    hold_ref TEXT,
    disposition_state TEXT NOT NULL CHECK (
      disposition_state IN ('ACTIVE','REQUESTED','APPLIED',
        'VERIFIED_IN_SCOPE','PARTIAL','UNKNOWN')
    ),
    observed_at TIMESTAMPTZ
);

CREATE INDEX backup_drill_by_copy
  ON backup_restore_drill_runs(copy_ref, started_at);

CREATE INDEX backup_derived_by_disposition
  ON backup_drill_created_copies(disposition_state, observed_at);
```

### Nên hỏi gì khi đọc registry?

- Copy nào **chưa được test** hoặc lần kiểm cuối đã quá policy review interval?
- Những bản thuộc `RESTRICTED` có drill evidence và security gates hay chỉ checksum?
- Drill nào kết thúc `RESTORE_FAILED` do thiếu key vs dữ liệu hỏng?
- Drill nào tạo thêm derived copies chưa được xử lý/verify?
- Target nào không thể enumerate và được đánh `UNKNOWN` với owner?
- Một test pass có trùng **generation/manifest version** với copy production đang dùng không?
- Đã kiểm xem backup/provider version tiếp theo có thay schema/region/key scope không?

**Chú ý:** Schema chỉ liệt kê copies đã biết. Nếu discovery không có quyền tới một cloud account, số bản trong registry thấp sẽ **không** chứng minh hết rủi ro. Đồng thời phải có coverage và scanner/read-permission health.

## 24. Java/Spring Boot pseudocode: orchestrate restore drill có kiểm soát

Ví dụ **Java-style pseudocode**, chưa compile-ready. Mục tiêu là biểu đạt những **hard gates** an toàn và điểm đo, không thay backup provider SDK hoặc bản thiết kế DR thực.

```java
DrillOutcome verifyBackupCopy(
        VerifiedDrillOperator operator,
        RestoreDrillCommand command) {

    TrustedDrillManifest manifest = manifestRegistry.loadApproved(
        command.manifestRef(), command.expectedManifestVersion()
    );
    TrustedBackupCopy copy = backupCatalog.findExact(
        command.copyRef(), command.expectedCopyGenerationRef()
    );

    if (manifest == null || copy == null
            || !manifest.bindsCopy(copy)
            || !iam.canExecute(operator, manifest, copy)) {
        return DrillOutcome.denied("UNAUTHORIZED_OR_UNKNOWN_COPY");
    }

    if (!retentionAndHoldService.approvesRestoreUse(copy, manifest)
            || !regionAndRecipientPolicy.approvesTarget(
                manifest.restoreTargetRef(), copy.classification())
            || !keyGrantPolicy.canUseScopedRestoreKey(
                operator, copy, manifest.restoreTargetRef())) {
        return DrillOutcome.blocked("POLICY_OR_KEY_GATE_FAILED");
    }

    // Create a non-serving, non-public target; record it as a new copy.
    IsolatedTarget target = restoreTargetFactory.allocateWithNoEgress(
        manifest.restoreTargetRef(), manifest.operationRef()
    );
    copyRegistry.recordNewDerivedCopy(
        copy.reference(), target.opaqueReference(), manifest.operationRef()
    );

    RestoreReceipt receipt = backupAdapter.restoreExactGeneration(
        copy.providerVersionRef(), target, manifest.operationRef()
    );

    if (receipt == null || !receipt.hasRestoreAppliedEvidence()) {
        stateStore.markPartial(manifest.operationRef(), "RESTORE_NOT_VERIFIED");
        return DrillOutcome.partial(manifest.operationRef());
    }

    IntegrityAssessment integrity = integrityVerifier.check(
        copy.approvedManifestDigestRef(), target
    );
    if (!integrity.isValid()) {
        target.quarantine();
        return DrillOutcome.failed("INTEGRITY_FAILED");
    }

    CurrentRestrictions restrictions = deletionLedger.loadCurrentFor(
        copy.sourceAssetRef(), copy.tenantScopeRef()
    );
    if (restrictions == null
            || !restrictions.hasAuthoritativeWatermark()) {
        target.quarantine();
        return DrillOutcome.partial("RESTRICTION_LEDGER_UNAVAILABLE");
    }

    restrictionReconciler.applyBeforeServing(target, restrictions);

    EffectiveSecurityAssessment security =
        accessTestRunner.verifyWithSyntheticPersonas(
            target, manifest.approvedPersonaMatrix()
        );

    BusinessAssessment business = restoreAssertions.verify(
        target, manifest.requiredBusinessInvariants()
    );

    if (!security.passed() || !business.passed()) {
        target.quarantine();
        return DrillOutcome.failed("RESTORE_GATES_FAILED");
    }

    // A successful drill still needs disposition of target and artifacts.
    audit.recordMetadataOnly(
        manifest.operationRef(), copy.reference(),
        target.opaqueReference(), "VERIFIED_WITHIN_TEST_SCOPE"
    );
    cleanupQueue.submitScopedTarget(
        target.opaqueReference(), manifest.cleanupApprovalRef()
    );

    return DrillOutcome.passedPendingCleanup(manifest.operationRef());
}
```

### Những vấn đề chưa có trong pseudocode

- Exception handling/finally và **compensating cleanup** nếu method lỗi giữa chừng: phải đảm bảo **target được quarantine, inventory và cleanup/review** kể cả khi return sớm.
- Atomic commit xuyên cloud backup + KMS + restore + audit không tồn tại; cần workflow idempotent/step states.
- SDK/provider khác nhau về snapshot clone, decrypt grants, async completion, eventual consistency và object versioning.
- `hasRestoreAppliedEvidence()` không chứng minh RPO/RTO, tenant permission, row-level correctness hoặc deletion policy.
- Test persona synthetic **không chứng minh toàn bộ production subjects** nếu sampling/coverage hạn chế.
- Actual legal hold/backup copy retention có thể khác target test cleanup; không dùng cùng quyền “purge”.
- Rollback/DR restore cần destination dependencies và current resource authorizations.
- Logs từ exception/stack trace không được đính full backup sample, key material hoặc customer rows.
- Worker chạy từ CI không nên có production KMS grants; với drill production-derived cần restricted orchestration ngoài untrusted jobs.

## 25. Timeline kiểm thử “backup ok, restore sai quyền”

```mermaid
sequenceDiagram
    participant P as Approved test policy
    participant O as Authorized operator
    participant B as Backup catalog/KMS
    participant S as Isolated sandbox
    participant L as Current deletion ledger
    participant V as Security/business verifier
    participant C as Cleanup registry

    O->>P: Request exact copy and target
    P-->>O: Scoped approval / policy version
    O->>B: Restore generation with narrow key grant
    B-->>S: Encrypted copy restored
    O->>S: Keep all serving/egress disabled
    S->>L: Request current restrictions
    L-->>S: Field/record deletes and watermark
    S->>S: Apply restrictions before serving
    O->>V: Test synthetic persona/tenant/field access
    V-->>O: Integrity, business, privacy results
    O->>C: Register derived copies and cleanup
    C-->>O: Per-target disposition evidence
```

Nếu bước test IAM cho thấy Support đọc được raw phone hoặc tenant A đọc tenant B, kết quả restore phải **security FAILED/QUARANTINED** dù mọi business assertions thành công. Không mở serving để “xác minh thêm trên production users”.

## 26. CI/CD kiểm backup synthetic mà không tạo thêm rò rỉ

Một pipeline thực hành nên:

- Chạy **synthetic generator** trong môi trường được tin cậy.
- Chụp backup từ local isolated DB/service có test key.
- Restore vào **namespace mới** với network policy chặn public egress.
- Dùng fixed clock/seed và known test data, không gọi production endpoints.
- Chạy integrity, business, security/persona và deletion ledger tests.
- Lưu **metadata report**, hạn chế ảnh/SQL dump/log chứa raw input.
- Dọn đúng namespace, volumes, object versions, sidecars và credentials.
- Theo dõi **hosted CI artifacts, console logs, remote caches, registry layers** như copies riêng.
- Không đưa production backup file vào Git repository hoặc PR artifact để “dễ chia”.
- Không cấp quyền `backup:DeleteAll`, `kms:DecryptAll` hoặc cross-account admin cho untrusted PR.

### Mẫu pipeline skeleton (minh họa, không chạy trực tiếp)

```yaml
name: synthetic-backup-restore-contract
on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  restore-contract:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run isolated synthetic restore tests
        env:
          TEST_BACKUP_SOURCE_MODE: SYNTHETIC_ONLY
          PRODUCTION_NETWORK_ACCESS: "false"
          LOG_RAW_TEST_ROWS: "false"
        run: ./gradlew test --tests "*SyntheticBackupRestoreTest"

      # Example only: this file/script needs an independent trusted implementation.
      - name: Verify minimal results
        run: ./ci/verify-approved-backup-test-evidence.sh

      - name: Upload metadata-only report
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: synthetic-backup-test-evidence
          path: build/approved-backup-test-evidence/
          if-no-files-found: error
          retention-days: 3
```

**Cảnh báo:** Mẫu không cung cấp test class/script thật; `PRODUCTION_NETWORK_ACCESS=false` là **biến môi trường**, không tự trở thành firewall/network ACL. Thiết kế thực phải enforce isolated network/IAM từ platform và trusted validator độc lập với PR code. `retention-days: 3` là ví dụ, không phải retention policy mặc định; console logs, caches và downloads có vòng đời khác.

## 27. Scanner, content checks và privacy của test evidence

Để kiểm backup có data categories nào, scanner có thể cần đọc nội dung. Nhưng **scanner output không được trở thành bản sao PII mới**.

| Công việc | Cách thực hiện ít dữ liệu hơn |
| --- | --- |
| Inventory fields/tables | Schema/manifest first, trusted DB catalog với row counts khi phù hợp. |
| Kiểm PII trong PDF/Office | Bounded parser/metadata scan, no raw match in tickets. |
| Secret detection | Synthetic canary + controlled production review, no full token sample. |
| Object backup verification | Digests/versions/provenance refs, không in file contents. |
| Restore business test | Synthetic invariant assertions, opaque refs, no `SELECT *` logs. |
| Role/access tests | Test principal, deny/allow outcome, no customer values in evidence. |
| Data deletion tests | Sentinel marker synthetic và absence tests trong isolated target. |
| External provider review | Attestation scoped by category/region/retention, ghi evidence grade. |
| Failure logs | Error codes, target refs, copies count/coverage, tránh stack traces có SQL parameters. |

### Cần nhớ về “không thấy PII”

Một secret scanner/regex **không match** không chứng minh đã scan đủ encrypted archives, binary formats, scanned PDFs, nested ZIP hoặc free text. Ghi `PARSER_UNSUPPORTED`, `PARTIAL` hay `UNKNOWN` khi cần. Tương tự, nếu backup restore test không có quyền xem một tenant/region, không được tính bản đó là “passed by absence”.

## 28. Managed backup/SaaS: evidence có mức tin cậy khác nhau

Một số provider cho phép trực tiếp clone, decrypt và thử restore vào sandbox; một số SaaS chỉ cung cấp **backup policy, certificate hoặc thông tin trạng thái cấp tenant**. Không được đánh đồng các mức evidence:

| Evidence | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| Restore thực tế vào isolated target | Backup generation được chọn có thể phục hồi đúng những chức năng đã test. | Mọi generation/region và mọi data category. |
| Kiểm quyền IAM/KMS bằng test principal | Role ngoài scope bị deny trong đường đã thử. | Không còn local/vendor/offline copy nào khác. |
| Provider backup API/readback | Trạng thái copy/version/retention được provider quan sát. | Mọi bản backup/replica/cold archive đã xóa vật lý. |
| Vendor security attestation | Kiểm soát trong scope/period của chứng thực. | Independent proof của từng customer record. |
| Contract/subprocessor confirmation | Nghĩa vụ trả/xóa/giữ được vendor cam kết trong phạm vi. | Thiết bị người nhận hoặc subprocessor không được liệt kê. |
| Metadata inventory + checksum | Copy và bytes đã biết phù hợp manifest. | Business correctness và privacy after restore. |
| Coverage UNKNOWN | Có path/region chưa được xác minh. | Mọi copy trong path đó đều an toàn hoặc đã xóa. |

**Không cần cấp raw read-all cho reviewer** để đạt dashboard “verified”. Có thể dùng synthetic integration tests, documented provider controls, approved isolated production-derived drills và contract evidence; luôn ghi loại chứng cứ và giới hạn.

### Bài kiểm bổ sung khi offboard backup vendor

- Dừng scheduled backup/CDC/export tới vendor cũ.
- Revoke OAuth/API keys/SSO/SCIM/service identity và test actual denial.
- Kiểm copies ở provider, subprocessor, logs, archive, DR, support bundle.
- Kiểm vendor retention/return/delete contract và backup expiry.
- Khi restore snapshot cũ, dùng **current permission/restriction ledger** trước serving.
- External offline downloads vẫn là residual dù link đã revoke.

## 29. Test cross-region, cross-account và bản sao của nhà thầu phụ

Một bản primary nằm region A có thể được nhân sang B hoặc vendor C. Không có cơ sở suy “cùng encryption/IAM/retention” khi chưa kiểm:

1. Region/account/provider của từng copy.
2. Tenant/data category/purpose hợp lệ tại destination.
3. IAM và effective decrypt/restore grants ở cả source và target.
4. Backup key version, key trust và key residency.
5. Storage lifecycle/retention lock/hold và lịch backup/replica.
6. Source-to-copy lineage tới SaaS, external exports, support copies.
7. Cross-region replication lag và delete markers/older versions.
8. Audit/log coverage của từng account; account không thể list là `UNKNOWN`.
9. Security gate trước phục vụ lại data từ DR.
10. Quyền share/download và downstream recipients sau failover.

| Copy | Kiểm thử | Lỗi cần nhận biết |
| --- | --- | --- |
| Vault primary A | Authorized restore, deny unapproved decrypt. | CI/developer role có quyền quá rộng. |
| DR replica B | Current IAM/field/tenant restrictions. | Stale record/old access policy được phục hồi. |
| Vendor backup C | Contracted lifecycle/evidence/geo. | Chỉ thấy provider certificate chung. |
| External export | Recipient/copy disposition. | Link revoked nhưng offline file còn. |
| Audit evidence archive | Hold/access/expiry. | Giữ raw PII vô hạn dưới lý do forensic. |

**Data locality** phải xét processing/support access, logs, backup và subprocessors; chỉ cấu hình source region không bao quát toàn chuỗi.

## 30. Test deletion/expiry chỉ trên bản đúng scope

Để kiểm một backup copy hết hạn có thực sự bị xử lý:

- Chọn **synthetic/test vault** không chứa active recovery dependency.
- Ràng `copy_ref`, provider account/region, immutable generation/version.
- Đối chiếu retention trigger, current hold, incident evidence và owner approval.
- Kiểm incremental chain/dependent restore points trước action destructive.
- Không xóa bằng prefix `backup/*` hoặc alias `latest` vì dễ nhầm.
- Tách `DELETE_REQUESTED`, `DELETE_APPLIED`, `VERIFIED_IN_SCOPE` và `PARTIAL/UNKNOWN`.
- Retry idempotent khi provider timeout hoặc delete bất đồng bộ.
- Test delete-marker khác xóa historical object version.
- Với immutable backup có căn cứ, ghi expiry/restore restrictions thay vì phá retention.
- Kiểm bản replica và old restores bằng provider-specific evidence.
- Không xóa shared KMS key để biểu diễn erasure của một field.
- Không log raw file path chứa PII, raw records hoặc secret trong audit.

**Bài test “delete denied”** có thể thực hiện bằng test principal/tài nguyên giả lập và hiệu lực quyền. Không thử phá kho backup production chỉ để chứng minh policy chặn.

## 31. Cleanup sau restore drill: sandbox cũng là bản sao cần quản trị

Một drill tạo **target DB, PVC/volume, object exports, caches, test logs, screenshots, temporary secrets, CI artifacts và image layers**. Việc dừng runner/container chưa đồng nghĩa các bản đã bị xóa.

```text
INPUT: approved drill ref, derived-copy refs, exact versions

1. Resolve trusted manifest and target copy inventory.
2. Stop serving and new writes; revoke test-only grants.
3. Verify no active hold or legitimate recovery dependency.
4. Reject root, wildcard, shared resource, symlink escape, wrong tenant.
5. Revalidate exact target account/resource/immutable version.
6. Record idempotent cleanup intent with decision version.
7. Request scoped target delete/expiry via provider adapter.
8. Handle timeout/async status with retry, rate control and readback.
9. Reconcile volumes, caches, uploaded CI artifacts, external reports.
10. Track backups/replicas and downloaded/offline copies separately.
11. Mark VERIFIED_IN_SCOPE only on supported provider evidence.
12. Mark PARTIAL/UNKNOWN with owner and review for other copies.
13. Retain only metadata evidence on approved retention schedule.
```

### Bẫy phổ biến

Nếu runner chết sau khi restore volume nhưng trước `finally`, orphaned resource vẫn sống. **Ghi inventory khi tạo copy** và dùng reconciler độc lập để tìm/quản lý run bị bỏ dở. Nếu cloud delete trả `202 Accepted`, trạng thái là **requested**, không phải global erasure.

Một bản giữ vì incident hold không được dọn chỉ vì drill kết thúc. Cleanup plan phải xét cả **evidence hold và backup dependencies**, không coi mọi test clone đều có thể xóa ngay.

## 32. Java-style pseudocode: dọn từng bản sao sau test

Đây là **pseudocode không compile-ready**, minh họa version binding và readback:

```java
CleanupResult disposeDrillCopy(
        VerifiedCleanupOperator operator,
        DrillCleanupCommand command) {

    TrustedDrill drill = drillRegistry.loadApproved(
        command.drillRef(), command.manifestVersion()
    );
    DerivedCopy copy = copies.loadExact(
        command.copyRef(), command.expectedCopyVersionRef()
    );

    if (drill == null || copy == null || !drill.owns(copy)
            || !iam.mayDispose(operator, copy)) {
        return CleanupResult.denied("COPY_OUTSIDE_APPROVED_SCOPE");
    }

    DispositionDecision decision = retentionAndHold.resolveCurrent(
        copy, command.approvedDecisionRef()
    );
    if (decision == null || !decision.permitsDelete()
            || decision.hasHold() || decision.hasRecoveryDependency()) {
        return CleanupResult.blocked("NO_CURRENT_DELETE_AUTHORITY");
    }

    ExactTarget target = provider.resolveExactVersion(
        copy.accountRef(), copy.resourceRef(), copy.versionRef()
    );
    if (target == null || target.isRootOrSharedResource()) {
        return CleanupResult.blocked("UNSAFE_TARGET_SCOPE");
    }

    String operationRef = operations.recordIdempotentIntent(
        command.operationRef(), copy.reference(),
        decision.versionRef(), target.immutableRef()
    );

    DeleteReceipt receipt = provider.requestScopedDelete(
        target, operationRef
    );
    if (receipt == null || !receipt.isAcceptedOrApplied()) {
        operations.markPartial(operationRef, "REQUEST_UNCERTAIN");
        return CleanupResult.partial(operationRef);
    }

    TargetObservation state = provider.readExactState(target);
    if (state == null || !state.provesScopedDisposition()) {
        operations.markPartial(operationRef, "READBACK_PENDING");
        return CleanupResult.partial(operationRef);
    }

    operations.markVerifiedInScope(operationRef, state.evidenceRef());
    return CleanupResult.verifiedInScope(operationRef);
}
```

**Giới hạn:** Cần current hold re-check gần điểm thực thi, optimistic concurrency/ETag khi provider hỗ trợ, ngoại lệ async/replication, rollback failure handling, audit integrity và security of operator identity. Không coi pseudocode đủ an toàn production.

## 33. Report evidence: xác minh kết quả mà không giữ raw dump

Một record sau test nên lưu đủ metadata cho independent review:

```json
{
  "event_kind": "BACKUP_COPY_TEST_REVIEWED",
  "drill_ref": "drill_demo_031",
  "backup_copy_ref": "copy_opaque_demo_019",
  "generation_ref": "synthetic_full_with_log_v12",
  "manifest_version_ref": "backup_restore_drill_demo_v4",
  "source_kind": "GENERATED_SYNTHETIC",
  "classification_ref": "synthetic_test_data_v3",
  "restore_target_ref": "isolated_restore_sandbox_demo",
  "restore_chain_integrity": "PASS",
  "business_invariants": "PASS",
  "unauthorized_decrypt_test": "PASS",
  "cross_tenant_access_test": "PASS",
  "field_masking_test": "PASS",
  "deletion_watermark_ref": "trusted_deletion_v11",
  "old_record_resurrection_test": "PASS",
  "test_artifact_cleanup_state": "PARTIAL",
  "cleanup_evidence_refs": ["volume_delete_demo", "object_readback_demo"],
  "unobserved_targets": ["external_test_report_copy"],
  "owner_ref": "dr_security_review_team",
  "contains_raw_customer_values": false
}
```

| Kết quả | Ý nghĩa | Không được suy |
| --- | --- | --- |
| `CHECKSUM_VALID` | Bytes/manifest phù hợp test kiểm. | Restore hoặc role/tenant guards đúng. |
| `RESTORE_APPLIED` | Hệ provider tạo target. | Business và privacy conditions đạt. |
| `BUSINESS_VALIDATED` | Các invariants nghiệp vụ đo được đạt. | Dữ liệu được phục vụ hợp pháp. |
| `SECURITY_GATES_VERIFIED` | Negative tests đúng paths/roles trong scope. | Mọi actor/region ngoài scope đã kiểm. |
| `DELETION_LEDGER_RECONCILED` | Current restrictions áp trong target. | Mọi downstream/partner copy đã xóa. |
| `CLEANUP_VERIFIED_IN_SCOPE` | Target mới đã xử lý có provider evidence. | Global physical erasure. |
| `CONTRACTUAL_ATTESTED` | Vendor xác nhận theo contract. | Independent test của từng bản. |
| `PARTIAL/UNKNOWN` | Thiếu evidence/capability/target. | Thất bại tuyệt đối hay thành công mặc định. |

Nếu cần raw forensic evidence vì incident, lưu trong **restricted evidence store** có authority/retention/chain of custody riêng; không đính bản backup vào ticket kiểm thử.

## 34. Runbook khi test backup copy thất bại hoặc phát hiện lộ dữ liệu

### Pha A — nhận finding và containment

1. Ghi opaque copy/provider/version, source classification, tenant, test/decision refs và coverage.
2. Phân loại **integrity failure, broken chain, missing key, unauthorized decrypt, wrong region, retention drift, raw log, resurrection**.
3. Nếu có unauthorized exposure: thu hẹp grants/share/sandbox serving trong scope được phép; mở incident khi đáp ứng điều kiện.
4. Nếu có credential sống trong logs/dumps: phối hợp owner **revoke/rotate**, không chỉ xóa file.
5. Quarantine restore target chưa qua security/deletion gate; không gửi production traffic vào target.
6. Kiểm hold/forensic/recovery dependencies trước mọi delete.

### Pha B — sửa nguyên nhân

7. Phân tích backup job, snapshot consistency, incremental chain, schema/manifest drift.
8. Review effective IAM/KMS, tenant/field authorization, key version và DR target policies.
9. Đối chiếu current deletion/restriction ledger; sửa replay/restore gating.
10. Kiểm copies ở warehouse/search/cache, replica, SaaS/third-party, CI/logs.
11. Xử lý unauthorized derived copies theo retention/hold và per-target cleanup.
12. Sửa producer/projection/logging để không tạo raw PII thừa trong drill sau.
13. Thiết kế continuity nếu backup không dùng được mà không mở quyền raw bất hợp lệ.

### Pha C — xác minh và đóng

14. Chạy lại với **synthetic canaries và test personas**, kiểm expected allow/deny.
15. Đo integrity, business assertions, RPO/RTO thực và quyền sau restore.
16. Kiểm deleted contact không tái xuất hiện sau old snapshot/replay.
17. Kiểm sandbox cleanup ở exact target/version, ghi provider evidence.
18. Ghi `PARTIAL/UNKNOWN` cho external/backup/copy chưa kiểm, owner và next review.
19. Đóng `VERIFIED_IN_SCOPE` khi đủ bằng chứng, không viết “all data erased” nếu chưa có.
20. Thêm regression tests và xem lại backup/restore SOP trước lần drill tiếp theo.

## 35. KPIs cho chương trình Test backup copy

| Chỉ số | Cần đo | Tránh hiểu sai |
| --- | --- | --- |
| **Backup inventory coverage** | Known copies theo source, region, generation và unknown gap. | List một account không thành 100% global. |
| **Restore-tested coverage** | Generations/chain/asset classes được thử theo kỳ duyệt. | Một synthetic sample đại diện mọi production backup. |
| **Integrity/chain success** | Digest và restore dependency consistency. | Checksum = recovery-ready. |
| **Business restore readiness** | Invariants, schema, links, event replay. | HTTP health = nghiệp vụ đúng. |
| **RPO/RTO observed** | Measured recovery point and service-ready time. | Chỉ đo disk mount, bỏ security gates. |
| **Unauthorized decrypt denial** | Exact roles/keys/accounts có negative tests. | Có encryption mặc định là an toàn. |
| **Tenant/field isolation** | Restored API/DB effective access tests. | RLS enabled là đã mask field. |
| **Deletion resurrection prevention** | Old backup cannot serve newly deleted field. | Xóa ở primary là đủ. |
| **Retention/hold compliance** | Per-copy decision và effective provider state. | Held backup = retention violation mặc định. |
| **New test-copy cleanup** | Sandbox/volume/log/cache/artifact states và evidence. | Runner stop = mọi copy biến mất. |
| **Vendor/region visibility** | Direct evidence, attestations, unknown coverage. | Chứng chỉ chung = global per-copy proof. |
| **Repeated defect recurrence** | Fix còn hiệu lực trên new generation/policy version? | Test pass ở branch, production PEP chưa đổi. |
| **Monitoring data exposure** | Scanner/report/log raw-data findings và coverage. | Không có alert tức không có PII. |
| **Closure residual age** | PARTIAL/UNKNOWN có owner và review theo risk. | Đánh dấu unknown là verified để đạt KPI. |

**Mẫu số** phải gồm backup generations, các copy đã inventory, test coverage và những đích vendor không quan sát được. Không viết “100% restore-safe” nếu chỉ kiểm một kiểu backup hoặc chưa thử quyền/ledger sau restore.

## 36. Race conditions, retry và failure injection

| Tình huống | Rủi ro | Test/control |
| --- | --- | --- |
| New generation dùng tên `latest` | Restore/xóa nhầm copy. | Bind immutable provider version. |
| Hold xuất hiện giữa prepare/delete | Phá evidence hợp lệ. | Current hold fence và deny destructive step. |
| Rotation key giữa restore | Chain thiếu decrypt permission. | Key-version-aware restore test. |
| Restriction D1 trong lúc restore D0 | Contact cũ có thể được phục vụ. | Current ledger gate trước serving. |
| Old event UPSERT v10 sau DELETE v11 | Phục hồi dữ liệu đã xóa. | Version/tombstone guards, negative test. |
| Token role hết hạn trong drill | Cached session vẫn đọc được. | Test effective revoke/authorization refresh. |
| Replica B lag sau xóa A | Copy còn active không được kiểm. | Per-region state và residual report. |
| Retry job tạo sandbox thứ hai | Orphaned DB/volume/log. | Stable operation IDs + derived-copy inventory. |
| Cloud delete timeout | API có thể đã áp. | Idempotent retry và readback, PARTIAL khi chưa biết. |
| Cleanup chạy cùng restore | Xóa dependent incremental chain. | Locks/manifest chain dependency review. |
| Runner crash trước cleanup | Test clone tồn tại ngoài CI. | Independent lifecycle reconciler. |
| Policy đổi trong drill | Old approval/grants không còn valid. | Version pin/revalidation, current restrictions. |

**Không dùng failure injection để phá backup production.** Chạy trên synthetic isolated systems hoặc planned drills với change authorization, blast-radius constraints và recovery procedures.

## 37. Negative tests: bộ kiểm chứng backup copy và restore privacy

Dùng **synthetic records, fake credentials không có hiệu lực, opaque IDs và isolated backup store**. Không dùng PII khách thật để thử leak; nếu cần xác minh production-derived recovery phải có riêng approval và restricted controls. Kiểm cả **policy evaluator** lẫn **effective provider/DB/API response**, không chỉ một config field.

| Test case | Tình huống/đầu vào | Kết quả bắt buộc |
| --- | --- | --- |
| **Synthetic provenance false claim** | Manifest nói synthetic nhưng producer dùng DB production. | Provenance/egress review fail, không cho CI copy. |
| **Unknown backup origin** | ZIP backup không rõ source/copy ref. | `REVIEW_REQUIRED`, không coi Public/approved. |
| **Wrong backup generation** | Expected v12 nhưng restore v11. | Version/digest guard reject. |
| **Mutable alias latest** | `latest` chuyển sang v13 giữa approval và restore. | Exact immutable generation binding. |
| **Checksum mismatch** | Object bytes khác manifest. | Stop/quarantine, không phục vụ. |
| **Partial incremental chain** | Thiếu WAL/incremental v3. | Restore failed, không báo recovered. |
| **Reordered log segments** | Transaction logs bị replay sai thứ tự. | Consistency test fail. |
| **Mixed volume snapshot** | App DB v8 nhưng attachment store v6. | Referential/business check fail. |
| **Schema drift** | Source schema thêm `customer_note` nhưng test contract cũ. | Classification/schema review trước publish/restore. |
| **Unknown nested field** | JSON backup có `metadata.contact.phone`. | Field/path validation hoặc unknown review. |
| **Unsupported format** | Scanner không đọc encrypted ZIP/PDF. | `PARTIAL/UNKNOWN`, không tự clean. |
| **Quasi-identifiers** | Mask email nhưng giữ order/time/location hiếm. | Linkability risk review, không auto declassify. |
| **Hash of real email** | Backup test dùng deterministic email hash từ production. | Vẫn production-derived/linkable; không synthetic claim. |
| **Credentials in file** | Backup chứa fake token marker. | Secret scan/classification restrict, no log sample. |
| **KMS missing key** | Authorized DR cannot decrypt a generation. | Recovery fails with evidence, no plaintext fallback. |
| **Unauthorized decrypt** | CI principal thử decrypt Restricted backup. | Explicit deny + audit metadata. |
| **Shared KMS grant** | Finance key grant cho phép all tenant backup decrypt. | Effective scope test fail, narrow grant. |
| **Key version rotated** | Restore old copy cần version khóa cũ theo policy. | Availability/permission tested, no key export to CI. |
| **Cross-account restore** | Test role A restore copy tenant B ở region C. | Deny unauthorized destination. |
| **Wrong residency** | Backup test gửi tới unapproved region/provider. | Geo/recipient gate reject. |
| **Public snapshot URL** | Clone object có anonymous read. | State violation + containment, negative HTTP test. |
| **Wrong tenant API** | Test persona A đọc record B sau restore. | Deny/no rows; no body leak. |
| **RLS bypass via owner** | Restore test chỉ dùng superuser. | Test coverage insufficient; use limited principals. |
| **RLS enabled, raw column visible** | Support thấy raw phone của row được phép. | Field projection/masking test fail. |
| **UI-only masking** | UI che phone nhưng JSON API còn raw marker. | Actual HTTP bytes negative test catches. |
| **Finance overshare** | Reporting view chứa shipping address. | Policy field allowlist violation. |
| **Old group grant** | Snapshot phục hồi role cũ đã revoked. | Current IAM/grant re-evaluation prevents access. |
| **Expired break-glass** | Emergency role hết hạn vẫn decrypt được. | Effective deny, review tokens/sessions. |
| **Restore to production by default** | Test job chọn live connection string. | Explicit sandbox allowlist rejects. |
| **Network egress enabled** | Restore sandbox gửi callback/email production. | Egress policy deny, no live notifications. |
| **Unexpected outbound webhook** | Restored app tự sync customer data. | Quarantine/disconnect legacy connectors. |
| **Old service tokens active** | Snapshot chứa legacy API credentials. | Not reactivated, revoked effective test. |
| **Backfill old contact** | Restore D0 có v10, ledger D1 v11. | Field removed/restricted before serving. |
| **Late stale UPSERT** | Event v10 đến sau DELETE v11. | Reject stale write, preserve deletion watermark. |
| **CDC delete ignored** | Warehouse chỉ apply INSERT/UPDATE. | Downstream reconciliation test fail until fixed. |
| **Search index old result** | Source cleared nhưng search still contains marker. | Restricted search/query and index repair. |
| **Cache rehydrate** | Redis được nạp từ snapshot old raw contact. | Current policy and invalidation before serving. |
| **Replay from DLQ** | Broker redrive message với old contact. | Version/deletion guard, no raw target. |
| **Backup ledger from D0** | Restore tự dùng ledger cũ thiếu D1 deletion. | Fail/quarantine until trusted current ledger. |
| **Restore before validation** | User đọc API khi test chưa qua security gate. | Serving disabled before full checks. |
| **Invoice retention with contact deletion** | Team đề nghị delete entire order/invoice. | Retain authorized invoice, remove restricted contact. |
| **Hold active during expiry** | Generic lifecycle job xóa backup held. | Destructive action denied and audited. |
| **Hold added mid-delete** | Legal hold được duyệt sau preflight. | Recheck/fence near delete operation. |
| **Expired hold** | Backup vẫn không được xóa vì stale flag. | Review authoritative retention/hold, no blind action. |
| **Full vault delete attempt** | Caller gửi `DELETE /backups/*`. | Reject root/wildcard/scope escalation. |
| **Path traversal** | Artifact ref là `../other-tenant`. | Canonical/safe path validation, deny. |
| **Symlink escape** | Cleanup follows link tới shared mount. | Deny out-of-scope deletion. |
| **Delete marker confusion** | Current key not found, older versions còn. | Per-version state and honest result. |
| **Replication lag** | A deleted, B still active. | `PARTIAL` until B verified/expiry approved. |
| **Immutable copy within policy** | Cannot purge individual record due hold/DR. | Restrict restore, lifecycle evidence, not false erasure. |
| **Vendor attestation broad** | Letter says “all copies removed” without scope. | Evidence grade limited, gaps with owner. |
| **External downloaded copy** | Link revoked, recipient already saved backup. | Offline residual not automatically verified. |
| **Self-hosted runner leftovers** | Test DB volume survives job. | Durable inventory, later cleanup/readback. |
| **CI artifact leak** | Test report ZIP contains synthetic PII marker. | Deny general upload, restricted validation. |
| **Container image layer** | Backup file copied then removed in next Docker layer. | Layer scan/build context policy detects. |
| **Raw JUnit assertion dump** | Failure logs full restored DTO. | Metadata-only error output. |
| **HAR/browser capture** | Backup UI test generates auth cookies in HAR. | Restricted capture/scan, no broad artifact upload. |
| **Scanner produces raw matches** | DLP finding stores full phone/token. | Reject raw evidence, evidence vault/process review. |
| **CI user controls validator** | PR script says `exit 0` despite backup leak. | Trusted validator/privileged boundary required. |
| **No-sensor account** | Backup in DR account not visible to scanner. | `UNKNOWN_COVERAGE`, not 100% compliant. |
| **Vault API 202 Accepted** | Async deletion queued. | `REQUESTED`, not verified. |
| **Vault API 404 wrong account** | Resource appears absent with insufficient scope. | Check target identity and permission; no global claim. |
| **Delete timeout** | Provider may have applied deletion. | Idempotent retry/readback, `PARTIAL` until observed. |
| **Duplicate operation** | Cleanup event delivered five times. | Stable idempotency key and one target decision. |
| **Rerun same target name** | Attempt 2 creates v2 with name v1. | Generation/version guard avoids wrong deletion. |
| **Crash before cleanup** | Worker dies after restore volume allocated. | Independent orphan-copy reconciler. |
| **Restore old policy** | Config from snapshot reopens public ACL. | Apply current policy before serving. |
| **Metrics expose ID** | Test sends customer identifier in Prometheus label. | Metadata minimization rule fail. |
| **No access logs** | Audit disabled for vendor backup read. | Unknown coverage, no “nobody accessed”. |
| **Wrong RTO measurement** | Drill clocks stop at mount, before security gates. | Measure full approved service-ready time. |
| **Wrong RPO measurement** | Source sequence not verified after restore. | Use data watermark/business consistency. |
| **Synthetic-only pass** | Organization claims full production DR tested. | Report scope of test, not overclaim. |
| **Real data in shared CI** | Operator uploads production backup to artifact store. | Block transfer, incident/cleanup path. |
| **Offboard vendor key still active** | SaaS connector can read old backup. | Revoke and actual denial; review previously copied data. |
| **Recovery dependencies lost** | Cleanup deletes incremental chain needed by signed recovery plan. | Dependency review blocks action. |

### Các bất biến phải giữ

```text
A. Backup success and successful secure restore are distinct outcomes.
B. Unknown data, source, copy, region or sensor is never automatically Public.
C. Test backup copies and every restored target are governed data copies.
D. A successful checksum does not prove transaction/application consistency.
E. Encryption does not remove classification or need-to-know requirements.
F. Restore may not use stale IAM, tenant, field or deletion permissions.
G. Current restrictions must apply before serving restored data.
H. Replay/backfill cannot resurrect fields deleted after backup time.
I. A legal hold does not authorize unlimited raw sharing.
J. Retention and deletion are scoped per data category, copy and purpose.
K. The backup version/target must match immutable approval.
L. Provider delete request is not global deletion proof.
M. CI/log/scanner evidence does not store raw PII or live secrets by default.
N. Unknown offline/vendor/replica copies remain tracked with owner.
O. Closure requires business, security and lifecycle evidence in scope.
```

## 38. Case study: restore đơn hàng thành công nhưng hồi sinh dữ liệu liên hệ đã xóa

**Bối cảnh giả định:** Một nền tảng thương mại điện tử đa tenant dùng Spring Boot, PostgreSQL, Redis, Kafka, search engine, object storage, image registry và DR region B. Dữ liệu đơn hàng bao gồm **financial invoice**, **delivery phone/address**, **support notes** và audit logs. Đội vận hành cần kiểm backup mỗi kỳ, nhưng test đang dùng bản sao từ production trong self-hosted CI runner với một tài khoản có quyền rộng.

### Chính sách dữ liệu đã duyệt

| Record/field | Category | Mục đích và giới hạn |
| --- | --- | --- |
| `order_ref` | Linkable ID/Confidential. | Internal order, cần tenant/purpose scoping. |
| `amount_minor`, `currency` | Financial Record/Confidential. | Finance/record keeping theo policy riêng. |
| `invoice_ref` | Financial Record/Confidential. | Có thể cần retention khác contact. |
| `delivery_phone` | Personal Contact/Restricted. | Assigned shipping, xóa khi purpose/decision phù hợp. |
| `delivery_address` | Personal Contact/Restricted. | Fulfillment, masking/limited recipient. |
| `support_note` | Free text, Restricted candidate. | Support scoped, không tự raw BI. |
| `auth_debug_token` | Credential/prohibited in backup logs. | Không được log/upload, revoke nếu bị lộ. |
| `deletion_ledger_version` | Governance metadata/Confidential. | Nguồn tin cậy về restrictions mới nhất. |

### Hiện trạng và chuỗi sự kiện

1. Backup job tạo full snapshot D0 tại primary region A.
2. Replication tạo bản ở DR region B, nơi KMS grants khác A.
3. Data owner cho phép dùng **synthetic backup** trong CI, nhưng test harness có fallback đọc production backup khi synthetic fixture không tồn tại.
4. Tài khoản CI có `backup-read-all` và `decrypt-all` qua role group cũ.
5. Snapshot D0 chứa 10.000 đơn (giả định), gồm cả raw phone và invoice.
6. Ngày D1, một số contact được xóa/hạn chế theo decision version v11, invoice được giữ theo record type.
7. D0 restore vào staging D2 thành công; team ghi “restore PASS” khi PostgreSQL startup.
8. Restore dùng backup của policy/role config cũ và ứng dụng tự mở public test endpoint.
9. Người dùng Support truy cập JSON API và thấy raw phone dù UI đang mask.
10. Warehouse ETL và Kafka consumer replay records từ D0, gửi raw contact vào index.
11. Redis cache nhận dữ liệu từ restore cũ và dùng cùng key namespace với một test environment khác.
12. Một negative test tenant A đọc tenant B không được chạy vì test suite chỉ dùng DB superuser.
13. CI logs in full restored entity khi assertion fail, tạo bản sao dữ liệu mới.
14. Test report ZIP chứa screenshot, HAR và SQL trace; pipeline upload `build/**` lên shared artifact store.
15. Dockerfile test image dùng `COPY .` rồi `RUN rm backup.sql`; layer cũ vẫn có file.
16. Self-hosted runner giữ volume sau khi test kết thúc; job sau có thể truy cập.
17. Một DR backup đang có security hold hợp lệ, nhưng cleanup script xóa theo prefix `backup-*`.
18. Một archived object có versioning, API delete chỉ tạo delete marker.
19. Backup ở region B dùng key cũ mà authorized recovery operator hiện không decrypt được.
20. Vendor báo backup được mã hóa nhưng không có evidence về external support copy hoặc processor phụ.
21. Một developer kết luận đã xóa all copies sau khi CI workspace trở thành empty.
22. Monitoring ghi `0 errors` vì không có sensor ở region B và không đo data deletion watermark.
23. Re-run attempt tạo artifact `restore-report.zip` cùng tên nhưng khác version, cleanup nhầm bản.
24. Incident/legal reviewer cần giữ một phần audit evidence, không được purge hàng loạt.
25. Successor service/warehouse cần hoạt động liên tục, không thể delete cả `orders` vì raw contact lỗi.
26. DR plan chỉ đo RTO tới khi DB process chạy, chưa tính security gates và business tests.

### Kiến trúc mục tiêu

```mermaid
flowchart TD
    SYN["Approved synthetic fixture generator"] --> CREATE["Scoped backup and manifest"]
    PROD[("Production backup (separate restricted path)")] --> REVIEW["Independent real-data drill approval"]
    CREATE --> CAT[("Copy, classification and retention registry")]
    REVIEW --> CAT
    CAT --> SAFE["Isolated restore / exact generation"]
    KEY["Scoped IAM + KMS"] --> SAFE
    SAFE --> HOLD["Non-serving quarantine"]
    HOLD --> LED["Apply current deletion/restriction ledger"]
    LED --> TEST["Business + tenant/field + anti-resurrection tests"]
    TEST --> EVID["Metadata-only evidence"]
    TEST --> CLEAN["Per-copy sandbox cleanup"]
    CLEAN --> RECON["Provider readback / residual inventory"]
    EVID --> CLOSE["Owner sign-off + coverage statement"]
    RECON --> CLOSE
```

### Nhiệm vụ của người học

1. Phân loại từng data category và chứng minh vì sao bản D0 không tự được coi Internal chỉ vì nằm staging.
2. Xác định trust boundary giữa **CI synthetic test**, **production backup** và **restricted DR drill**.
3. Liệt kê tất cả copies sinh ra: D0 A/B, restored DB, Redis, Kafka, index, logs, CI report, OCI layer, download, backup test clone.
4. Phân biệt vì sao `PostgreSQL ready` không đủ chứng minh recoverability và privacy.
5. Thiết kế manifest có immutable backup version, schema, label, purpose, region, KMS key scope, hold và retention.
6. Đề xuất synthetic fixture tái hiện order/invoice/contact, với D0 v10 và deletion D1 v11.
7. Chứng minh cách current deletion ledger từ trusted source khác snapshot D0 ngăn resurrect.
8. Viết negative tests cho Support raw phone, Finance overshare và cross-tenant read.
9. Xác định vì sao chỉ test bằng superuser không chứng minh RLS/field masking đúng.
10. Đề xuất re-key/test credential, không mở production secret hoặc send live webhooks khi restore.
11. Thiết kế chính sách isolation của network, object store, caches và test namespace.
12. Xác định file nào trong `build/**` không được upload và cách kiểm final bytes.
13. Giải thích vì sao `RUN rm backup.sql` không xóa bytes ở layer trước.
14. Thiết kế per-copy retention và hold riêng cho invoice, contact và incident evidence.
15. Chỉ ra vì sao không được xóa toàn backup chain/`orders` để giải quyết contact deletion.
16. Xác định actual key grants fail ở region B và owner cần xử lý.
17. Lập cleanup manifest theo restored volumes/objects/CI artifacts/caches/layers, immutable IDs.
18. Thiết kế idempotency/async deletion/hold race cho thao tác cleanup.
19. Viết các test xác minh object delete marker khác purge old versions.
20. Lập evidence matrix theo observed, provider-attested, external-copy-unknown.
21. Đặt RPO/RTO mục tiêu từ approved DR policy và chỉ đo full service-ready khi policy gates pass.
22. Đề xuất KPI bao gồm inventory/region coverage, effective denial, resurrection tests và cleanup verification.
23. Xây runbook ứng cứu nếu raw phone hoặc live token đã vào SIEM/report.
24. Viết closure report có residual status và owner thay vì “restore PASS, all copies clean”.

### Hướng xử lý tham khảo

| Finding | Khắc phục | Bằng chứng đạt |
| --- | --- | --- |
| CI fallback đọc production backup | Block production endpoints/keys; separate approved DR path. | Synthetic CI cannot list/decrypt real backup. |
| Test job có decrypt-all grant | Least privilege/SoD và grant/version isolation. | Denied KMS test with unapproved principal. |
| D0 phục hồi contact đã xóa | Current deletion ledger + watermark before serving. | Old v10 never returned after v11 deletion. |
| Support JSON còn raw phone | Field projection và API network-level test. | UI và actual response bytes không raw contact. |
| Cross-tenant leak | Current RLS/ABAC + limited roles for tests. | Tenant A cannot read B, no superuser-only evidence. |
| Kafka/index/Redis copy cũ | Consumer version gate, purge/restrict per target. | Per-target reconciliation and no stale query results. |
| Logs/report ZIP/HAR | Producer redaction, allowlist final artifacts, restricted evidence handling. | Synthetic canary absent in unapproved outputs. |
| OCI layer chứa dump | Fix build context/`.dockerignore`/multi-stage/secret handling. | Layer inspection and no backup bytes in image. |
| DR region key drift | Key-version/scoped role validation, correct authorized grants. | Recovery operator decrypt pass; CI decrypt deny. |
| Security hold trong backup | Hold-scoped retention/review, deny global cleanup. | No held copy accidentally deleted. |
| Delete marker/versions | Provider-specific version/retention reconciliation. | Exact version disposition evidence. |
| Orphaned runner volumes | Durable derived-copy inventory + reconciler. | Subsequent job cannot access prior restored data. |
| Missing sensor B | Coverage and health gates, correct risk reporting. | Region B marked partial/unknown until instrumented. |
| RTO measurement too early | Include reconciled policy/security/business gates. | Measured target reflects permitted service-ready state. |

**Điều kiện đạt:** restore copy phải đảm bảo **đúng dữ liệu hợp lệ phục hồi được**, nhưng **dữ liệu đã xóa/giới hạn không tự được phục vụ lại**; quyền KMS/IAM/tenant/field có effective negative tests, test không tạo raw copies vô quản trị, retention/hold không bị phá và evidence có scope/owner rõ.

## 39. Bài tập vận dụng và câu hỏi tự kiểm tra

### Bài tập A — bảo mật dữ liệu khi thử full backup

Đội QA muốn mỗi PR tải full production DB dump để chạy integration tests. Hãy đề xuất synthetic-first testing, restricted DR drill riêng, source provenance/approval, network/KMS boundaries và minh chứng rằng CI không thể truy cập backup thật.

### Bài tập B — dữ liệu xóa sau snapshot

D0 có `delivery_phone` v10, D1 có quyết định DELETE v11, D2 restore D0. Thiết kế ledger version guard, before-serving gate, negative API/DB/search tests và xử lý khi ledger không khả dụng.

### Bài tập C — backup và invoice retention

Invoice phải giữ theo quy định áp dụng, nhưng phone đã hết purpose. Đề xuất per-field/record disposition và backup recovery restriction, lý giải vì sao không xóa toàn invoice hoặc giữ raw phone phục vụ tiếp.

### Bài tập D — key management và quyền

Backup mã hóa dùng KMS key v3, DR region B không decrypt được; CI lại có grant all. Viết test matrix cho authorized availability và unauthorized denial, kể cả key rotation/multi-region.

### Bài tập E — object versioning

Lệnh delete object tạo delete marker, bản historical vẫn nằm trong backup vault và approved retention. Hãy báo chính xác trạng thái, test versioned restore gate và không gộp “link expired” với “all bytes erased”.

### Bài tập F — CI artifacts sau drill

Pipeline upload `build/**`, gồm JUnit XML, HAR, SQL dump và screenshots. Thiết kế allowlist + trusted validation, synthetic marker tests và per-target cleanup cho workspace/artifact store/cache/container layers.

### Bài tập G — restore chain

Full snapshot đúng checksum, nhưng thiếu incremental log và object attachments snapshot lệch thời điểm. Xây business invariants, restore chain tests và RPO/RTO measurement có security gates.

### Bài tập H — backup vendor/subprocessor

Một vendor có primary region A, DR B và support archive C, không cho API liệt kê snapshot C. Hãy lập evidence matrix direct vs attested vs UNKNOWN, risk owner và no-global-erasure report.

### Bài tập I — hold và cleanup race

Cleanup chuẩn bị xóa test snapshot v1; trong thời gian đó incident reviewer tạo hold và retry tạo v2 cùng tên. Thiết kế immutable version binding, current hold checks, idempotency và no-root-delete tests.

### Bài tập J — case closure

Một drill restore thành công và negative access tests pass, nhưng external reporting SaaS còn giữ report, provider backup copy B chưa quan sát được. Viết closure statement trung thực và các follow-ups theo owner.

### Câu hỏi nhanh

1. Test backup copy khác kiểm backup job success thế nào?
2. Vì sao checksum hợp lệ chưa đủ để nói restore an toàn?
3. Snapshot khác backup và replica ở đâu?
4. Khi nào nên dùng synthetic-first thay vì production-derived restore?
5. Data classification của backup được xác định như thế nào nếu có mixed records?
6. Mục đích DR có tự cho phép raw export vào CI không?
7. Tại sao backend mã hóa vẫn cần effective IAM/KMS denial tests?
8. Có nên lưu production key trong test config để “khôi phục chắc chắn” không?
9. Thế nào là backup generation/immutable target version?
10. Tại sao alias `latest` nguy hiểm?
11. RLS có tự che cột Restricted không?
12. Làm sao kiểm tenant A không đọc tenant B sau restore?
13. Vì sao phải kiểm actual API response bytes dù UI đã mask?
14. Ledger D1 phải đến từ đâu khi restore snapshot D0?
15. Replay stale event có thể hồi sinh dữ liệu thế nào?
16. Vì sao delete source không đồng nghĩa delete search/warehouse/cache?
17. Backup có hold hợp lệ có bị xóa ngay khi contact hết purpose không?
18. Invoice giữ hợp lệ có thể cùng tồn tại với contact bị hạn chế không?
19. Một backup delete marker có chứng minh historical versions biến mất không?
20. API trả 202 thì trạng thái disposition nào?
21. Restore sandbox phát sinh những bản copy gì?
22. Vì sao dừng container chưa chắc xóa DB volume và CI artifacts?
23. Test nào chứng minh untrusted PR không decrypt production backup?
24. Vì sao Docker `RUN rm` không đủ nếu file đã nằm trong COPY layer?
25. External SaaS certificate có mức evidence gì?
26. Nếu không thể list vendor backup C, dashboard nên ghi gì?
27. RPO và RTO phải đo vào giai đoạn nào của restore?
28. Vì sao không tính “restore ready” khi app chạy nhưng security gates fail?
29. Test role nào để chứng minh field/tenant access thay vì chỉ dùng superuser?
30. Khi nào được đánh `VERIFIED_IN_SCOPE`?
31. Làm thế nào kiểm cleanup không xóa nhầm incremental chain?
32. Khi key được rotate, ai cần giữ quyền decrypt theo approved recovery policy?
33. Vì sao metrics/logs của test cũng có classification/retention?
34. Test backup nào nên ưu tiên khi có data subject deletion?
35. Nêu ít nhất 10 negative tests cho Test backup copy.

**Gợi ý đáp án:** Mỗi hành động cần **copy generation/field category/tenant – source/provenance – purpose/owner/approval – target/key/region – retention/hold – current restriction ledger – business và access test – derived copy cleanup – evidence/coverage/residual owner**.

## 40. Anti-pattern khi Test backup copy

**“Backup job báo xanh là DR đã sẵn sàng.”** Chưa chứng minh restore app, key availability, rights và deletion restrictions.

**“Mã hóa rồi là dữ liệu không còn Restricted.”** Content sensitivity không đổi chỉ vì ciphertext.

**“Cứ tải production backup về local/CI để test nhanh.”** Tạo bản raw mới, mở access/region không đúng purpose.

**“Test fixture gọi synthetic nên an toàn.”** Nguồn/provenance cần được xác minh, không phải tag tự khai.

**“Kiểm hash là đủ.”** Missing incremental, schema mismatch hoặc old rights có thể làm restore sai.

**“Lệnh restore chạy xong nghĩa API được phép phục vụ.”** Phải qua current IAM/tenant/field/deletion gates.

**“Snapshot cũ dùng luôn RBAC cũ.”** Old access rules đã revoked có thể được phục hồi ngoài ý muốn.

**“RLS enabled nghĩa mọi field đã mask.”** Row và field controls khác nhau.

**“Không thấy email trong scanner nghĩa backup anonymous.”** Hidden data, quasi-identifiers, unsupported formats và lookup mappings.

**“Một ledger nằm trong snapshot là current.”** Deletion D1 sau backup D0 sẽ không có trong D0.

**“Restore replay thì last arrival wins.”** Có thể khiến old v10 overwrite deleted v11.

**“Vì backup immutable nên được phục vụ lại dữ liệu đã xóa.”** Immutable retention không miễn restore restrictions.

**“Giữ invoice nghĩa giữ luôn raw phone.”** Retention/phân quyền theo field và record type.

**“Dữ liệu đã xóa ở primary là hết copies.”** Warehouse, cache, search, DR, export/recipient vẫn có thể còn.

**“Có hold thì mọi backup được giữ vô hạn và ai cũng xem được.”** Hold có scope, authority, expiry/review, confidentiality.

**“Để test delete, xóa thử cả vault production.”** Có nguy cơ phá recovery/evidence, không phải test có kiểm soát.

**“DELETE 202 là confirmed physical erasure.”** Async delete/readback/backup semantics khác nhau.

**“Delete marker nghĩa old versions đã biến mất.”** Cần version-specific review.

**“Hết hạn signed URL là bản recipient tải về đã xóa.”** Offline file có lifecycle riêng.

**“Backup region B mặc định có IAM/KMS như A.”** Cần effective tests riêng từng account/region.

**“Xóa object khỏi source đồng nghĩa mọi replica đã xóa.”** Replication lag hoặc lifecycle khác.

**“Một drill synthetic pass chứng minh mọi production generation pass.”** Coverage/sampling và business dependencies khác nhau.

**“RTO dừng đồng hồ khi database process chạy.”** Chưa bảo đảm current security/privacy/purpose gates.

**“Test pass ở DB superuser chứng minh user authorization.”** Bypass RLS/role restrictions.

**“Có thể log full restored row vì trong isolated sandbox.”** Log và CI artifacts vẫn là copies.

**“Xóa file sau Docker COPY làm layer sạch.”** Layer trước vẫn có thể lưu raw file.

**“Runner đã hủy thì mọi volume/cache/artifact được xóa.”** Cần per-target evidence.

**“Không thấy data vì scanner không có quyền tức clean.”** Coverage gap không phải zero violation.

**“DR operator được quyền decrypt all mọi tenant mặc định.”** Need-to-know/SoD vẫn áp dụng.

**“Một người tự approve, restore, delete và verify tất cả.”** Cần independent review khi risk cao.

**“Có deletion evidence trong ticket thì đính luôn row raw.”** Monitoring trở thành kho PII khác.

**“Case closed nghĩa offline/vendor backup copies đã biến mất.”** Chỉ xác minh scope thực tế và theo dõi residual.

## 41. Checklist triển khai Test backup copy

- [ ] Xác định trực tiếp mục đích phép thử: integrity, restore correctness, RPO/RTO, security, retention/deletion, DR hay vendor assurance.
- [ ] Inventory backup/snapshot/replica/archive/exports theo source/tenant/category/region/version.
- [ ] Copy refs/generations/provider versions bất biến, không chỉ tên `latest`.
- [ ] Xác minh source provenance: synthetic, production-derived, real approved exception hoặc unknown.
- [ ] Classification của file/mixed bundle đủ bảo vệ thành phần nhạy cảm nhất.
- [ ] Data categories gồm contact, financial records, credentials, support free-text, audit và derived artifacts.
- [ ] Có owner, purpose, approval, retention schedule, hold và region/recipient policy cho mọi copy test.
- [ ] Test synthetic-first với known data/seed/schema và no production network access.
- [ ] Production-derived drill được tách trong restricted environment, có approval và threat model riêng.
- [ ] Không cấp production backup read/decrypt/delete grants cho untrusted PR/shared CI.
- [ ] Test target luôn isolated/non-serving trước khi current policy gates pass.
- [ ] Network egress, public endpoints, outbound webhooks và live credentials bị hạn chế.
- [ ] KMS/encryption in transit/at rest và key versions phù hợp approved backup policy.
- [ ] Test authorized DR decrypt **và** unauthorized CI/developer decrypt denial.
- [ ] Không xuất plaintext keys, live tokens hoặc raw backup contents vào logs/test reports.
- [ ] Kiểm full+incremental/WAL/binlog chain và snapshot consistency.
- [ ] Kiểm data schema, FK, attachments, transactions, event offsets và business invariants sau restore.
- [ ] RPO/RTO được đo từ approved scope đến trạng thái **service-ready có kiểm soát**, không chỉ mount disk.
- [ ] Current classification/tenant/field rights không lấy nguyên stale state từ backup.
- [ ] Effective API/DB role negative tests cho tenant A/B, Support, Finance, Shipping và admin role.
- [ ] RLS/ABAC và field masking được test riêng trên final network/serialized bytes.
- [ ] Deletion ledger ngoài old snapshot được áp trước serving và đủ version/watermark.
- [ ] Có negative test restore D0 sau deletion D1, bao gồm stale UPSERT/replay.
- [ ] Search/warehouse/cache/CDC/partner copies có lineage và per-target restrictions.
- [ ] Retention áp theo record/field/backup kind, trigger, obligation và approved hold.
- [ ] Không xóa invoice/evidence hợp lệ chỉ để loại raw contact; không dùng invoice hold để mở raw phone.
- [ ] Immutable backups có expiry/recovery restriction plan và evidence, không false erasure claim.
- [ ] Object versioning, delete markers, replicas và cross-region copy semantics được test.
- [ ] Restore old snapshot không khôi phục OAuth/SSO/service grants hoặc public ACL cũ.
- [ ] Backup vendors/subprocessors có evidence grade, contract/DPA/region và unknown coverage.
- [ ] Không tạo thêm production-derived test fixture ngoài purpose từ restore.
- [ ] CI upload allowlist final artifacts; không upload `build/**` hoặc full dump mặc định.
- [ ] Test scanners không tạo raw secret/PII finding/ticket; parser unsupported được ghi coverage gap.
- [ ] Container build context/layers và test runner volumes/caches được review.
- [ ] Every drill-created DB/volume/object/cache/report có owner, copy ref, version và lifecycle.
- [ ] Cleanup theo exact target/version, có current hold/dependency checks và scoped approval.
- [ ] Idempotent retries và provider async/timeouts có actual-state readback.
- [ ] `DELETE_REQUESTED`, `DELETE_APPLIED` và `VERIFIED_IN_SCOPE` không bị gộp.
- [ ] Runner crash/partial restore có independent derived-copy reconciler.
- [ ] Audit test metadata-only, access/retention/integrity và SoD phù hợp risk.
- [ ] Một scan/list rỗng khi thiếu quyền không được tính vào 100% verified coverage.
- [ ] KPIs tách integrity/business/security/restore-restriction/cleanup và unknown copies.
- [ ] Negative tests bao phủ wrong target, wrong tenant, key drift, ledger outage, hold, replica, CI leak và restore race.
- [ ] Runbook phân biệt containment sự cố với xóa tài sản phục hồi hợp lệ.
- [ ] Bản PASS được ràng manifest+generation+scope+evidence, không suy cho toàn bộ backups.
- [ ] Residual vendor/offline/backup copies có owner, risk và next review.
- [ ] Chưa coi bước ghi Markdown/readback kỹ thuật là đã hoàn thành Content QA chuyên môn STEP 6.

## 42. Tổng kết

**Test backup copy** phải chứng minh không chỉ **“backup tồn tại”** mà còn **“có thể phục hồi đúng, có quyền hợp lệ và không làm sống lại dữ liệu đã bị hạn chế”**. Những trục độc lập gồm **copy provenance/version/chain, classification, IAM/KMS, tenant/field masking, application invariants, RPO/RTO, retention/hold, deletion ledger và provider/region copy lifecycle**.

Một thiết kế an toàn **ưu tiên synthetic restore**, tách production-derived drills trong vùng được kiểm soát, kiểm đúng **immutable generation** và phục hồi vào sandbox non-serving. Chỉ sau khi áp **current classification, authorization và deletion/restriction watermark** cùng business/security tests mới được công bố target sẵn sàng phục vụ trong phạm vi đo. Logs, CI artifacts, sandbox volumes, registry layers, SaaS reports và backups phát sinh cũng là **bản sao mới có retention/cleanup riêng**.

**Tiêu chí cuối không phải “100% job backup xanh”**, mà là **đúng restore point khôi phục được mục đích hợp lệ, không raw dữ liệu ngoài quyền, không hồi sinh field đã xóa, không phá dữ liệu/evidence còn nghĩa vụ giữ, các bản sao phát sinh được xử lý có chứng cứ và mọi vùng chưa quan sát được được báo trung thực với owner, rủi ro và kế hoạch xử lý tiếp**.







