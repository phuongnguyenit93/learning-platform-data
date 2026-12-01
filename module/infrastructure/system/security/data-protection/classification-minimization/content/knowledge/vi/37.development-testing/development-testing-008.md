# Snapshot cleanup — Dọn dẹp bản chụp dữ liệu trong Development và testing

## 1. Snapshot cleanup là gì?

**Snapshot cleanup** là quy trình **xác định, đánh giá, hạn chế truy cập, xóa hoặc cho hết hạn các bản chụp dữ liệu/trạng thái** không còn cần thiết, đồng thời bảo toàn những snapshot còn mục đích hoặc nghĩa vụ lưu giữ hợp lệ. Trong bối cảnh development và testing, snapshot có thể chứa toàn bộ hoặc một phần database, filesystem, container volume, virtual machine, bộ kết quả kiểm thử, notebook, test failure artifacts hoặc dữ liệu được sao từ production.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, snapshot cleanup không chỉ nhằm tiết kiệm dung lượng. Nó bảo đảm việc **phân loại, xác định mục đích, giảm dữ liệu được sao chép, giới hạn quyền, áp retention, xóa dữ liệu và bảo vệ bản sao/log/test data xuyên suốt vòng đời**.

Ví dụ:

~~~text
Production orders DB
   -> approved temporary DB snapshot
   -> restricted test environment restore
   -> Docker local volume
   -> failed test artifact + screenshot
   -> object storage copy
   -> cloud backup / device sync
~~~

Xóa snapshot ban đầu chưa chắc xóa dữ liệu đã được restore vào test database, hoặc các exports, volumes, logs và backup khác. Ngược lại, một snapshot có vẻ “cũ” có thể đang được dùng trong disaster recovery, điều tra hoặc tái hiện một regression được phê duyệt. Vì vậy **đủ điều kiện cleanup** là quyết định dựa trên purpose, dependency, retention và hold, không chỉ ngày tạo.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt snapshot, backup, clone, image, checkpoint, test artifact và export.
2. Kiểm kê snapshot trên cloud, database, máy developer, CI/CD, Kubernetes và hệ thống AI.
3. Đánh giá **purpose, owner, classification, environment, tenant, retention, hold và dependencies** trước khi xóa.
4. Thiết kế snapshot lifecycle để hạn chế phát sinh bản sao dữ liệu production trong dev/test.
5. Xóa snapshot đúng phạm vi và xử lý parent/child, reference counting, clones, versions và shared storage.
6. Ngăn pipeline, restore, replay hoặc lịch snapshot tự tạo lại dữ liệu đã bị xóa hợp lệ.
7. Viết manifest, policy as code, pseudo-orchestrator và quy trình kiểm chứng per target.
8. Kiểm thử cleanup không xóa nhầm backup/chứng cứ của mục đích đang hoạt động.
9. Bảo vệ quyền truy cập, encryption keys, audit và dữ liệu nằm trong snapshots.
10. Xây runbook cho snapshot bị quên, snapshot chứa PII, xóa nhầm và phục hồi đúng chính sách.

### 1.2. Phạm vi bài

Bài tập trung vào **snapshot cleanup trong phát triển và kiểm thử**, không thay toàn bộ chiến lược data backup/disaster recovery. Những snapshot cần bảo toàn cho DR, business continuity, records hoặc legal hold phải theo policies riêng. Khi nói “xóa” cần chỉ rõ **xóa tham chiếu logic**, **xóa phiên bản/tệp hiện hành**, **thu hồi blocks/bytes vật lý theo backend**, hay **xóa khả năng giải mã**; các trạng thái này không giống nhau.

## 2. Các kiểu snapshot cần phân biệt

| Loại | Ví dụ | Nơi tồn tại | Rủi ro |
|---|---|---|---|
| **Database snapshot** | Managed DB snapshot/PITR point | DB service/object backend | Chứa full records và log lịch sử |
| **Database dump** | `pg_dump`, SQL/CSV/Parquet export | Local, bucket, CI artifact | Bản sao độc lập, dễ phát tán |
| **Filesystem snapshot** | Copy-on-write volume/filesystem | Workstation, NAS, cloud disk | Còn file đã xóa khỏi current view |
| **VM snapshot/image** | VM disk/memory image | Hypervisor/cloud account | Có thể chứa credentials, memory/secrets |
| **Container volume snapshot** | Snapshot DB volume của test stack | Container host/cloud volume | Không mất khi container dừng |
| **Container image layer** | Image chứa fixtures/files | Registry/cache/worker | Layer cũ còn sau build mới |
| **Kubernetes VolumeSnapshot** | CSI snapshot PVC | Cluster/storage provider | Còn phụ thuộc snapshot content/retention |
| **CI test snapshot** | Golden output, HAR, test-report attachment | CI artifact store | Có thể chứa response body/token |
| **UI snapshot** | Screenshot, visual regression baseline | Repo, image storage | Lộ thông tin trên màn hình |
| **IDE/debug snapshot** | Heap dump, profiler trace, notebook output | Local workspace/tool cache | Raw memory/data và secrets |
| **Analytics/ML snapshot** | Training/evaluation snapshot, feature export | Lakehouse/notebook/model registry | Record linkage, long retention |
| **RAG/vector snapshot** | Chunk/index backup | Vector DB/object store | Chunks/embedding/metadata còn tồn tại |
| **Application checkpoint** | State file, queue consumer checkpoint | Staging/event systems | Có thể tái tạo records đã xóa |
| **Backup/archive** | Restore point, immutable archive | DR vault/provider | Nghĩa vụ lưu riêng |

### 2.1. Snapshot không có định nghĩa chung ở mọi nền tảng

“Snapshot” có thể là metadata tham chiếu các data blocks dùng chung, copy-on-write chain, một full copy, incremental change set hoặc bản chụp trạng thái ứng dụng. **Không được suy rằng xóa một snapshot sẽ thu hồi ngay mọi byte**, cũng không suy rằng mọi snapshot có khả năng restore độc lập.

### 2.2. Một snapshot có thể chứa cả dữ liệu và quyền truy cập

VM/disk snapshots hoặc heap dumps có thể chứa `.env`, private keys, database credentials, cookies, session tokens, query results và log files. Do đó classification của snapshot thường phải phản ánh **dữ liệu nhạy cảm nhất có khả năng chứa trong đó**, chưa thể gắn nhãn “Internal” chỉ vì nó thuộc môi trường staging.

### 2.3. “Golden snapshot” không phải luôn là dữ liệu giả

Một golden test fixture có thể đã bắt đầu bằng dữ liệu production rồi mask vài trường. Phải có provenance và kiểm tra khả năng liên kết. Screenshot hoặc HAR chứa synthetic usernames vẫn có thể mang **token thật** nếu test dùng credential production.

## 3. Snapshot, backup, clone và checkpoint khác nhau

| Đối tượng | Mục đích điển hình | Điều cần kiểm tra trước cleanup |
|---|---|---|
| Snapshot test | Tái tạo trạng thái cho một test/release | Test còn active, owner, retention |
| Snapshot phục hồi | Khôi phục dịch vụ | Recovery objectives, dependency chain |
| Clone | Môi trường có logical copy riêng | Có consumer active? Đã phát sinh dữ liệu mới? |
| Backup | Phục hồi sau lỗi/mất dữ liệu | Chính sách DR, immutability, legal hold |
| Checkpoint | Resume pipeline/job | Job còn chạy? Replay cần dữ liệu cũ? |
| Export | Truyền dữ liệu sang công cụ/người nhận khác | Recipient, link, downloaded copies |
| Cache | Tăng tốc xử lý/hiển thị | TTL, invalidation và dữ liệu có thể tái tạo |
| Test evidence | Giải thích lỗi build/regression | Có cần giữ bản gốc hay chỉ minimal metrics? |

### 3.1. Snapshot cũ không đồng nghĩa không cần

Một mốc chụp trước khi migration lớn có thể đang là rollback point đã duyệt. Một snapshot debug sau khi bug đã đóng có thể không còn mục đích, nhưng nếu liên quan sự cố đang điều tra thì có thể phải giữ bằng cơ chế evidence riêng. Cần **owner + decision + retention**, không chỉ nhãn `old`.

### 3.2. Clone đã thay đổi cần xử lý như tài sản riêng

Một DB clone có thể bắt đầu từ snapshot nguồn nhưng nhận migrations, writes và test results. Xóa snapshot nguồn không tự xóa clone; xóa clone chưa chắc giải phóng các snapshots mà clone tham chiếu. Copy inventory và lifecycle phải tách các đối tượng.

### 3.3. Cleanup khác retention policy enforcement

Một job dọn snapshot chạy hằng ngày không tự xác định được mỗi object có quyền xóa hay không. **Retention policy** là điều kiện/ngoại lệ; **cleanup worker** là cơ chế thực thi trong scope; **verification** là bước chứng minh kết quả.

## 4. Mục đích của snapshot trong development/testing

### 4.1. Những mục đích có thể hợp lệ

- Tái hiện lỗi phức tạp theo một case có owner.
- Kiểm tra migration và rollback trong một khoảng triển khai đã duyệt.
- Kiểm thử khôi phục, chaos testing hoặc availability trên dữ liệu synthetic.
- Tạo baseline cho visual regression bằng tài khoản giả.
- Kiểm tra data contracts, schema/feature flags và backward compatibility.
- Đo hiệu năng trên dataset tổng hợp đủ mô phỏng distribution.
- Tái hiện bug bảo mật với synthetic secrets/actors.
- Giữ evidence cho một incident hoặc obligation cụ thể trong kho được bảo vệ.

### 4.2. Những lý do yếu hoặc không đủ

- “Có thể sau này sẽ dùng lại”.
- “Đội trước để lại nên cứ giữ”.
- “Chi phí storage chưa đáng kể”.
- “Đã mã hóa rồi thì retention không quan trọng”.
- “Tên file có chữ sanitized nên chắc an toàn”.
- “Để toàn bộ production data trên laptop để debug tiện hơn”.
- “Cứ xóa hết snapshots trên 30 ngày vì không query”.

**Mục đích phải có phạm vi, chủ sở hữu và điều kiện kết thúc**. Nếu không thể xác định mục đích, ghi `REVIEW_REQUIRED` hoặc áp biện pháp hạn quyền tạm thời; không đoán giữ vĩnh viễn cũng không tự xóa dữ liệu có thể đang hold.

## 5. Data classification và ma trận necessity cho snapshot

Một snapshot có thể là **container dữ liệu đa loại**. Cần xem những records/fields thực sự được chụp và có thể giảm gì trước khi tạo snapshot.

| Data category | Dùng trong test? | Phương án ưu tiên | Điều cần cảnh giác |
|---|---|---|---|
| Customer name/email | Thường không | Synthetic unique identities | Masked values vẫn linkable |
| Phone/address | Chỉ test validation/flow | Dummy/sandbox contacts | Không gửi SMS/parcel thật |
| Transaction IDs | Khi kiểm concurrency | Synthetic IDs | Stable IDs có thể join |
| Order events | Test state transitions | Deterministic event fixtures | Old events có thể replay |
| Payment tokens | Không dùng token production | Sandbox/payment stubs | Token trong images/logs |
| Access tokens/secrets | Không | Test secret đã vô hiệu | Memory/core dumps vẫn nhạy cảm |
| Session cookies | Test auth | Synthetic isolated sessions | HAR/headers chứa cookie |
| SQL schema/indexes | Thường có | Schema-only export | SQL comments hoặc seeds chứa PII |
| Histograms/performance stats | Có khi cần | Approved aggregated statistics | Rare cohorts có thể nhận diện |
| Support chat/free text | Thường không | Synthetic content | Regex mask dễ bỏ sót |
| ML training records | Theo case nghiên cứu duyệt | Synthetic/approved benchmark | Model snapshots, embeddings còn copies |
| Audit/evidence | Chỉ khi authorized | Minimal protected metadata | Không dump toàn vụ việc |

### 5.1. Ưu tiên giảm dữ liệu **trước khi chụp**

Một snapshot full database có hàng trăm cột nhạy cảm nhưng test chỉ cần phân phối số dòng theo tháng là quá mức. Nếu nền tảng hỗ trợ, tạo **test dataset projection có filter và transformation trong vùng được bảo vệ**, rồi snapshot dataset đã giảm dữ liệu. Không kéo bản raw về máy dev rồi mới mask.

### 5.2. Tránh coi de-identification là mặc định an toàn

Xóa email nhưng giữ customer ID, địa điểm hiếm, timestamp chi tiết và event chain vẫn có thể cho phép tái nhận diện. Một output chỉ được gọi anonymized khi đã đánh giá theo threat model; nếu chưa, tiếp tục áp classification/retention.

### 5.3. Synthetic data còn cần kịch bản phù hợp

Snapshot synthetic cho integration tests nên bao phủ NULL, duplicate keys, timezones, stale versions, race conditions, RLS/tenant scopes và retention holds. Một bản snapshot chứa nhiều production rows không tự giúp test tốt hơn bộ fixture nhỏ có expected outcomes rõ.

## 6. Threat model: snapshot không còn thuộc “một hệ thống”

### 6.1. Những đường rủi ro

~~~mermaid
flowchart LR
  A["Production/test source"] --> B["Snapshot job"]
  B --> C["Primary snapshot store"]
  C --> D["Restore to dev/staging"]
  D --> E["Local DB/VM/volume"]
  E --> F["IDE/debug/log/export"]
  C --> G["Replica/backup/version"]
  C --> H["External sharing or vendor"]
  F --> I["Git/CI/AI tools"]
  G --> J["Restore/replay paths"]
~~~

### 6.2. Các actor và quyền

| Actor | Có thể làm gì | Rủi ro |
|---|---|---|
| Developer | Tạo/restore snapshot trong test env | Vô ý sao production hoặc chia sẻ |
| CI/CD runner | Tạo artifact/test snapshot tự động | Bản sao nằm trong long-lived artifacts |
| DBA/cloud admin | Snapshot DB và restore rộng | Quyền cao, tenant scope quá lớn |
| Platform operator | Delete snapshot/volume/storage | Xóa nhầm DR chain hoặc legal hold |
| Support engineer | Tải file reproducer | Upload vào ticket/chat/SaaS |
| ML engineer | Cache dataframes/checkpoints | Training snapshots tồn tại dài |
| External vendor | Nhận bản sao snapshot hoặc log | Retention/subprocessors khác |
| Attacker | Truy cập workstation, CI hoặc storage | Khôi phục PII/secrets từ old snapshots |

### 6.3. Mối đe dọa điển hình

1. Snapshot production được dùng trong QA không có quyền tương đương.
2. Snapshot chứa decrypted secrets còn trong disk blocks/heap dumps.
3. Snapshot test lưu lâu hơn mục đích hoặc dự án đã đóng.
4. Delete snapshot khiến DR/rollback mất một restore point bắt buộc.
5. Delete logical snapshot nhưng dependent clone/version vẫn còn.
6. Script cleanup dùng wildcard xóa nhầm tenant/project khác.
7. Restore snapshot cũ hồi sinh dữ liệu đã bị xóa hợp lệ.
8. CI artifact hoặc visual snapshot vô tình công bố PII trong PR.
9. Snapshot được chia sẻ ra ngoài nhưng không có recipient register.
10. Audit cleanup copy raw snapshot “để làm bằng chứng”.

## 7. Inventory: biết snapshot nào ở đâu, thuộc ai và phụ thuộc gì

### 7.1. Metadata tối thiểu

~~~yaml
snapshot_asset:
  snapshot_ref: snap-opaque-42
  snapshot_type: database_test_snapshot
  provider_ref: approved-cloud-project-A
  account_ref: test-environment-account
  region_ref: approved-region-1
  storage_resource_ref: protected/snapshots/snap-opaque-42
  source_asset_ref: catalog/commerce-orders-test
  source_version_ref: source-version-7
  environment: non-production
  tenant_scope_refs: [TENANT-TEST-A]
  classification: restricted_pending_review
  owner_ref: qa-platform-team
  creator_workload_ref: approved-test-snapshot-job
  purpose_ref: migration-regression-2026
  approved_case_ref: case-opaque-42
  created_at: 2026-11-30T08:00:00Z
  last_review_ref: review-opaque-42
  retention_policy_ref: policies/test-snapshot-retention
  hold_registry_ref: records/snapshot-holds
  dependent_restore_refs: []
  clone_refs: []
  replica_refs: []
  external_copy_register_ref: snapshot-copy-register-42
  status: active
~~~

YAML là **schema quản trị minh họa**, không phải API cloud/Kubernetes/DB trực tiếp. Snapshot refs và object names có thể vẫn là dữ liệu nội bộ nhạy cảm, cần giới hạn quyền và retention cho registry.

### 7.2. Nguồn discovery

- Cloud provider inventory, tags và snapshot listing APIs.
- Database system catalogs, managed DB snapshot/PITR config.
- Kubernetes CSI VolumeSnapshots/PVC bindings và cloud volumes.
- CI pipeline artifacts, build retention, test reports.
- Docker/Podman volumes và container image registries.
- IDE/DB client/notebook workspace file inventories **trong phạm vi được phép**.
- Object versioning, lifecycle, replication và DR vaults.
- Tickets/approval records, export/recipient registers và data lineage.

### 7.3. Bản đồ phải có “unknown” và “external”

Inventory không thể tự khẳng định phát hiện mọi downloaded CSV, local disk image hoặc file được gửi ngoài. Khi chưa đủ thông tin, ghi `UNKNOWN_NEEDS_REVIEW` hoặc `RECIPIENT_CONFIRMATION_PENDING`, không coi chưa tìm thấy = không tồn tại.

## 8. Snapshot lifecycle: từ tạo, chia sẻ, dùng đến xóa

~~~mermaid
flowchart TD
  A["Use case + data minimization"] --> B["Approval / owner / source scope"]
  B --> C["Snapshot created and classified"]
  C --> D["Registered with copy/clone lineage"]
  D --> E["Scoped access / use / monitoring"]
  E --> F{"Purpose active and retention valid?"}
  F -->|"Yes"| E
  F -->|"Unknown"| G["Restrict / review"]
  F -->|"No"| H["Deletion candidate"]
  H --> I["Hold + dependency + backup review"]
  I --> J{"Eligible scope approved?"}
  J -->|"No"| G
  J -->|"Yes"| K["Stop creators / freeze version"]
  K --> L["Delete eligible snapshot & copies"]
  L --> M["Verify per target + restore barriers"]
  M --> N["Case closed for declared scope"]
~~~

### 8.1. Các trạng thái hữu ích

~~~text
ACTIVE
PURPOSE_REVIEW_REQUIRED
RETENTION_OR_HOLD_REVIEW
ELIGIBLE_FOR_DISPOSITION
DEPENDENCY_REVIEW
CREATORS_DISABLED
DELETE_REQUESTED
ACTIVE_SNAPSHOT_REMOVED
COPY_OR_VERSION_PENDING
RETAINED_WITH_REASON
PARTIALLY_VERIFIED
VERIFIED_FOR_DECLARED_SCOPE
FAILED_NEEDS_RECONCILIATION
~~~

Một snapshot có thể hợp lệ cần giữ thêm nhưng phải đặt trong restricted storage. `RETAINED_WITH_REASON` khác `DELETED`; không gộp số liệu.

### 8.2. TTL phải từ policy có thẩm quyền

TTL cho test snapshots có thể dựa mốc job complete, case closure hoặc created_at theo policy. Không dùng con số ngày tùy tiện để đè nghĩa vụ DR/hold. Nếu thời điểm giữ tính theo ngày giao dịch hay lịch incident, kiểm tra timezone/UTC và clock source.

### 8.3. Dừng nguồn tạo snapshot

Nếu cron nightly vẫn tạo `debug-snapshot` hoặc CI job tiếp tục upload screenshots chứa PII, cleanup chỉ chữa triệu chứng. Cần thay pipeline ở điểm tạo, vô hiệu hóa jobs đã retire và enforce snapshot creation contract.

## 9. Khi nào được phép xóa snapshot?

### 9.1. Điều kiện trước hành động không thể đảo ngược

1. Định danh đúng snapshot resource/version, environment, account/region và tenant.
2. Source/copy lineage đủ cho phạm vi hành động, không nhầm snapshot với live disk.
3. Có purpose, owner và retention policy được kiểm tra ở thời điểm phù hợp.
4. Không có legal hold/records/recovery obligations trái hành động xóa.
5. Clone/child snapshots, dependent restores, jobs, images và recovery chain đã được đánh giá.
6. Đã cân nhắc backup windows, rollback plans và approved DR objectives.
7. Các writers/schedules có nguy cơ tái tạo snapshot đã xử lý đúng phạm vi.
8. Có phê duyệt scope/action và least-privilege worker identity.
9. Có expected resource version hoặc guard tương đương nếu backend hỗ trợ.
10. Có method xác minh deletion, pending versions/replicas và audit metadata-only.

### 9.2. Ma trận quyết định

| Purpose | Hold/retention | Dependency | Hướng xử lý |
|---|---|---|---|
| Retired | Expired, no hold | None | Eligible for deletion |
| Active migration | Within approved window | Rollback required | Retain with owner review |
| Unknown | Unknown | Unknown | Restrict/investigate |
| Retired test copy | Expired | Clone still used | Review clone/copy, do not assume full cleanup |
| Active DR snapshot | Valid DR policy | Restore chain | Retain under DR policy |
| Retired | Legal hold scoped to data | May be evidence | Retain held scope/review |
| Retired | Expired | Old CI artifacts in vendor | Delete eligible local + follow-up recipient |
| Retired | Backup still retained | No active use | Remove active/copies eligible, control backup restore |
| Tenant A expired | Tenant B still needed | Shared volume | Granular action; no blind whole-volume deletion |

### 9.3. “Snapshot unused 90 days” chỉ là tín hiệu

Không query snapshot trong 90 ngày chưa chứng minh không cần: restore point có thể chỉ dùng khi failure xảy ra hoặc phục vụ báo cáo quý/năm. Kết hợp owner confirmation, DR catalog, scheduled jobs, access logs, holds và purpose state.

## 10. Deletion manifest: chỉ xóa mục tiêu đã được duyệt

Một snapshot cleanup case nên có **manifest** trước khi xóa, bao gồm known targets, dependency reviews, action, version và evidence method. Không đưa raw payload vào manifest.

~~~yaml
snapshot_cleanup_case:
  case_ref: CLEANUP-SNAPSHOT-OPAQUE-42
  requester_ref: test-platform-owner
  authorization_ref: approved-disposition-42
  purpose_ref: completed-migration-test
  policy_version: snapshot-lifecycle-v3
  requested_at: 2026-11-30T08:00:00Z

  target:
    snapshot_ref: snap-opaque-42
    snapshot_type: managed_database_snapshot
    environment: test
    cloud_account_ref: approved-test-account
    region_ref: approved-region-1
    expected_snapshot_version: opaque-version-3
    tenant_scope_ref: tenant-test-A
    classification: restricted

  eligibility:
    purpose_review_ref: closed-purpose-42
    retention_review_ref: retention-cleared-42
    hold_review_ref: holds-none-for-approved-scope-42
    dependent_clone_review_ref: clone-reviewed-42
    recovery_impact_review_ref: dr-reviewed-42
    approved_action: delete_eligible_snapshot_only

  related_targets:
    - ref: db-snapshot
      action: provider_specific_snapshot_delete
      state: pending
    - ref: restored-qa-db
      action: separate_disposition_review
      state: review_required
    - ref: ci-artifact
      action: delete_expired_ci_artifact
      state: pending
    - ref: object-version-copies
      action: reconcile_versions_and_replicas
      state: pending
    - ref: provider-backups
      action: controlled_retention_and_restore_gate
      state: retention_governed

  execution:
    stop_recreation_jobs: required
    revalidate_hold_and_version: true
    stable_operation_key: snapshot-case-42
    retries: bounded_with_reconciliation

  audit:
    raw_snapshot_payload_in_event: false
    per_target_verification_required: true
    completion_scope: explicit
~~~

### 10.1. Manifest không phải approval tự động

Việc một script ghi `approved_action: delete` không trao quyền xóa. Case phải tham chiếu nguồn phê duyệt thật và được kiểm tra trước hành động không thể đảo ngược.

### 10.2. Granularity phải được kiểm tra

Nếu volume/snapshot chứa cả tenants A/B, quyết định xóa riêng A không cho phép delete whole volume. Cần scoped logical deletion, migrate B trước hoặc kiến trúc snapshot per-tenant để phù hợp policy.

### 10.3. Metadata có thể cũng nhạy cảm

Một file path với email/tenant ID hoặc screenshot name có thể tiết lộ thông tin. Ưu tiên opaque IDs, protected manifests và không lưu secrets vào ticket, labels hoặc CI logs.


## 11. Database snapshots, PITR và managed database clones

Database snapshots thường được dùng để test schema migrations hoặc tái hiện bug. Tuy nhiên **snapshot cấp database** có thể giữ tất cả records của nguồn tại một thời điểm, gồm PII/secrets và dữ liệu có legal hold. Dùng production snapshot để “có dữ liệu thực tế” trong dev/test không phải lựa chọn mặc định.

### 11.1. Cần biết backend thực

Các dịch vụ managed PostgreSQL/MySQL/NoSQL, storage snapshots, point-in-time recovery và read replicas có hành vi khác nhau:

- Snapshot thủ công có thể có lifecycle riêng với automated backups.
- PITR dùng log history/WAL/binlog và retention policy, không nhất thiết một snapshot object độc lập.
- Clone có thể dùng shared storage blocks/metadata hoặc copy vật lý tùy backend.
- Một restore từ snapshot tạo database mới, phải được quản lý như **active data copy**.
- Xóa snapshot reference chưa chắc xóa ngay các physical blocks còn shared.
- Thao tác xóa snapshot có thể asynchronous và bị chặn bởi resource/hold dependencies.

**Không dùng chung một câu lệnh CLI cho mọi provider**. Xác minh account, resource ID, region, version, lock/retention và semantics của provider thực trước deletion.

### 11.2. Ví dụ PostgreSQL schema-only để thay snapshot dữ liệu

~~~bash
# Demo về hướng tiếp cận schema-only, không phải lệnh tự chạy trong production.
pg_dump --schema-only --no-owner --no-privileges \
  --dbname="$APPROVED_TEST_DB_URL" \
  --file="test-schema.sql"
~~~

Một schema-only dump vẫn có thể chứa comments, function definitions, default values, extension/config details hoặc identifiers nội bộ; cần review đầu ra trước khi đưa lên repo. Không đặt mật khẩu trong shell arguments hoặc echo DB URL có secret vào logs. Đối với dữ liệu migration, thêm synthetic seed script thay vì full production dump.

### 11.3. Khi phải phục hồi snapshot cho một case có phê duyệt

~~~text
approved test case
  -> check purpose and eligibility
  -> restore into isolated, short-lived environment
  -> restrict IAM/network/export
  -> apply current deletion/tenant/field restrictions
  -> execute test without raw dumps to logs
  -> stop workloads and dispose restored DB/volumes
  -> reconcile source snapshot and backup lifecycle
~~~

Một snapshot có thể chỉ được phép dùng trong secure remote workspace; không vì có quyền restore mà tự được tải xuống laptop.

### 11.4. Rủi ro shared source records

Nếu snapshot chứa records của nhiều tenants, một case test chỉ liên quan tenant A không tự cấp quyền cho developer xem B. RLS ở app có thể không được áp cho DBA-level restore hoặc SQL dump; cần row/field minimization **trước snapshot**, hoặc dùng isolated test data.

### 11.5. Đừng dùng `DROP DATABASE` thay cleanup scope

Xóa nguyên restored DB có thể đúng nếu environment chỉ chứa test case và không có users/retention khác. Nhưng khi nhiều jobs chia sẻ staging database, drop làm mất dữ liệu hợp lệ. Cần environment ownership, dependency locks và explicit approval.

## 12. Filesystem snapshots và local developer machine

Các hệ điều hành và filesystem có thể duy trì versions, restore points hoặc backups. Một developer xóa `customer.csv` khỏi workspace không chắc bản cũ đã mất khỏi OS snapshot, cloud sync hoặc external drive.

### 12.1. Các vùng cần inventory trong phạm vi được cấp quyền

- Test-workspace directories và Downloads đã đăng ký.
- VM images, disk backup folders và workspace snapshots.
- IDE local history, database client export history và notebook checkpoints.
- Temporary files, crash/heap dumps, debugger output.
- Browser cache, cookies, IndexedDB, HAR exports phục vụ test.
- Mobile emulator/app test databases và screenshots.
- Managed device backups, synced work folders và shared drives.
- Development container bind mounts và persistent volumes.

Không quét toàn bộ dữ liệu cá nhân trên thiết bị unmanaged trái quyền/phạm vi. Có thể dùng endpoint management/DLP trong phạm vi tổ chức cho phép, thông báo hợp lệ và metadata minimization.

### 12.2. Quy tắc với local snapshot

1. Mặc định dùng **synthetic fixtures** để không tạo PII snapshot.
2. Khi tạo exceptional local snapshot, gắn owner, purpose, classification và expiry.
3. Dùng managed encrypted storage, khóa màn hình, EDR và quyền file tối thiểu.
4. Ngăn cloud-drive sync không được phê duyệt cho thư mục có dữ liệu nhạy cảm.
5. Không commit snapshots/binary dumps vào Git/LFS.
6. Hạn quyền app/IDE plugins và remote-support tools truy cập workspace.
7. Cleanup phải gồm file, imported DB, exports, temporary files và snapshots/backup có trong scope.
8. Xác minh trạng thái còn ở system snapshot/sync provider theo khả năng thực tế.

### 12.3. Xóa file và secure deletion khác nhau

Trên SSD, copy-on-write FS, encrypted volumes hoặc cloud-backed folders, overwrite một file bằng công cụ truyền thống có thể **không ghi đè đúng blocks**. Không hứa “secure erase vật lý” chỉ vì lệnh delete/overwrite thành công. Dùng cơ chế lifecycle của nền tảng, encryption/key management và thiết kế không lưu raw từ đầu; mô tả rõ phạm vi kết quả.

## 13. VM snapshots, images và block storage volumes

### 13.1. VM image có thể chứa nhiều dữ liệu không chủ ý

Một VM dev được tạo từ production-like image có thể chứa:
- Application secrets/config và cached credentials.
- SSH keys, cloud CLI profiles hoặc service-account tokens.
- SQL dumps, heap dumps, test data và log files.
- Browser sessions, cached objects, local notebooks.
- User home files, package manager configs và shell history.

**Snapshot cấp máy** thường có phạm vi lớn hơn dataset cụ thể, nên phải phân loại theo dữ liệu có thể chứa trong snapshot chứ không chỉ theo tên resource.

### 13.2. Dependency chain và incremental snapshots

Trong nhiều storage systems, snapshots chia sẻ blocks; xóa một snapshot có thể chuyển dependencies hoặc khiến provider quản lý việc thu hồi blocks mà không phá snapshots còn cần. Ngược lại có hệ thống yêu cầu giữ parent/child chain để restore. Cần kiểm tra semantics thực, **không tự xóa “snapshot cha”** theo heuristic ngày tạo.

### 13.3. Quyết định theo resource lifecycle

| Resource | Kiểm tra |
|---|---|
| VM instance | Còn test/owner? Có running jobs? |
| Boot/data volumes | Còn attached, retained, shared? |
| Manual snapshots | Purpose/hold, consumers, version |
| Golden images | Dùng cho CI base, DR hay test baseline? |
| Image layers | Có secret/PII trong older layers? |
| Cross-account share | Ai còn quyền restore? |
| Cross-region replica | Copy cần lifecycle riêng? |

### 13.4. Snapshot sharing cũng là data sharing

Một disk snapshot được share cho account/partner khác có thể cho bên đó **restore toàn bộ dữ liệu**, dù chỉ định dùng làm debug image. Cần record recipients, access scope/expiration, encrypted snapshot sharing constraints và downstream confirmation khi gỡ.

## 14. Docker/Podman volumes, container images và compose stacks

### 14.1. Dừng container không xóa volume

Một local PostgreSQL/Redis/Elasticsearch container thường dùng named volume. Khi container bị xóa, volume vẫn có thể tồn tại và giữ rows/logs/indexes. Docker image layers cũng có thể giữ tệp đã được copy vào build context ở bước trước.

### 14.2. Mẫu compose dùng synthetic fixtures

~~~yaml
services:
  test-db:
    image: postgres:16
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: test_user
      POSTGRES_PASSWORD: synthetic_local_only
    volumes:
      - test_db_state:/var/lib/postgresql/data
    ports:
      - "127.0.0.1:55432:5432"
    networks:
      - isolated_test

networks:
  isolated_test:
    internal: true

volumes:
  test_db_state:
~~~

Đây là **minh họa để học**: plaintext password ở Compose chỉ là test value, không dùng production secrets; một internal Docker network cũng không thay authentication nếu service có đường truy cập khác. `test_db_state` vẫn tồn tại đến khi được cleanup theo quyền và chính sách.

### 14.3. Không chạy lệnh xóa tổng quát bừa bãi

Các lệnh prune volumes/images hoặc `docker compose down -v` có thể xóa test data cần giữ của project khác nếu scope không đúng. Chỉ dọn **đúng stack, volume, project label và owner** sau dependency review. Lệnh cleanup cần preview target list, version/resource guard và đối soát.

### 14.4. Docker build và layer retention

Nếu một Dockerfile `COPY` file chứa secret/PII vào layer rồi xóa trong RUN tiếp theo, dữ liệu vẫn có thể nằm trong older layer của image. **Không đưa raw dumps/secrets vào build context**; dùng synthetic fixtures, build secrets và ignore rules phù hợp. Đối với image bị lộ, cần review registry tags/digests, caches, mirrors và old layers, không chỉ xóa file hiện tại.

### 14.5. Container logs là bản sao

Một test thất bại có thể in SQL query results, bearer tokens hoặc PII vào container logs; cleanup DB volume không xóa logs nếu log driver hoặc CI đã lưu ở nơi khác. Áp logging minimization ở nguồn và retention cho cả runtime/container logs.

## 15. Kubernetes PVC, VolumeSnapshot và ephemeral environments

### 15.1. Kubernetes có nhiều đối tượng liên quan

- `PersistentVolumeClaim` (PVC): claim storage cho workload.
- `PersistentVolume` (PV): underlying volume/lifecycle.
- `VolumeSnapshot`: đối tượng snapshot logic (nếu CSI hỗ trợ).
- `VolumeSnapshotContent`: ánh xạ snapshot tới backend và deletion policy.
- StorageClass/CSI driver, cloud snapshots và backup operator resources.
- Helm release, ephemeral namespaces, secrets, logs và job artifacts.

Một namespace bị xóa không có nghĩa mọi PV/backend snapshot đã mất, nhất là khi reclaim/deletion policies đặt retain hoặc backup operator tự sao chép. Phải xem **driver/version/policy** cụ thể.

### 15.2. Cleanup theo ownership graph

~~~mermaid
flowchart TD
  A["Ephemeral test namespace"] --> B["Workload/Job"]
  B --> C["PVC"]
  C --> D["PV / cloud disk"]
  C --> E["VolumeSnapshot"]
  E --> F["VolumeSnapshotContent"]
  F --> G["Backend storage snapshot"]
  B --> H["Logs, reports, artifacts"]
  G --> I["Backup/replica/restore"]
~~~

### 15.3. Chính sách cho snapshot test namespace

~~~yaml
ephemeral_test_snapshot_policy:
  namespace_pattern_ref: approved-test-envs
  purpose_ref: integration-regression
  owner_label_required: true
  classification_label_required: true
  default_fixture_source: synthetic
  snapshot_creation:
    authorization_ref_required: true
    source_pvc_scope_required: true
  cleanup:
    triggers:
      - approved_test_run_complete
      - environment_retired
    review:
      - restore_dependency
      - legal_hold
      - snapshots_shared_across_namespaces
      - volume_and_content_deletion_policy
    delete_targets:
      - approved_volume_snapshots
      - eligible_backend_snapshot_resources
      - eligible_pvc_pv_after_workload_end
    unknown: review_not_force_delete
  audit:
    record_resource_refs_not_snapshot_contents: true
~~~

Đây là policy mẫu, **không tự cấu hình Kubernetes**. Không tự đặt `deletionPolicy: Delete` cho mọi VolumeSnapshotClass nếu chưa review hiệu quả đối với các bản phục hồi đang cần.

### 15.4. Dọn theo namespace không đủ nếu cross-namespace/cross-cluster

Một backup operator có thể gửi snapshots từ test cluster sang object store hoặc DR account khác. Các artifacts cần có owner/retention riêng. Nếu data được restore sang cluster khác, đó là active copy cần được kiểm kê.

## 16. CI/CD pipeline snapshots, build artifacts và test failure captures

### 16.1. CI dễ lưu dữ liệu lâu hơn một test

Unit/integration tests có thể sinh:
- Screenshot/video từ browser automation.
- HAR/network traces chứa headers, cookies, response data.
- Test reports XML/HTML và attachment dumps.
- Local DB test snapshots hoặc exported tables.
- Application debug logs, heap dumps, stack traces.
- Build cache, Docker layers và machine images.
- Failed-job artifacts đưa lên vendor-hosted CI storage.
- PR comments hoặc issue attachments chứa raw output.

### 16.2. Mặc định không chụp raw production

CI phải dùng test credentials và synthetic fixtures. Nếu pipeline nhận production data, cần xem lại architecture/permissions ngay thay vì chỉ gắn TTL cho artifact. Một test job trên public fork/PR có threat model khác protected internal branch.

### 16.3. Snapshot-on-failure cần lọc trước khi lưu

~~~text
test fails
  -> collect error code, sanitized stack, test run ID
  -> redact/restrict screenshots and DOM captures
  -> omit Authorization/Cookie from HAR/network logs
  -> avoid writing full request/response bodies
  -> store limited artifacts in protected CI workspace
  -> enforce retention and access policy
~~~

Redaction tự động có thể sai sót, nhất là ảnh/DOM/JSON nested. Với dữ liệu nhạy cảm, tốt hơn **không capture** hoặc capture trong test fixture synthetic đã chứng minh.

### 16.4. CI artifact retention khác object deletion hoàn tất

Xóa artifact trên UI hoặc giảm retention setting thường tác động tới các bản được provider quản lý theo semantics của nền tảng. Cần xem caches, runner workspace, external artifact mirrors, downloads và backups. Không tuyên bố bytes đã bị thu hồi vật lý chỉ từ việc artifact biến mất ở UI.

### 16.5. Test reports cũng là dữ liệu cần phân loại

Tên test case chứa email/ID, output SQL parameters, screenshot filenames hoặc serialized expected response có thể tiết lộ. Audit/CI logs không nên chứa raw PII ngay cả khi artifact zip được xóa sau đó.

## 17. IDE, debugger, heap dumps và notebook checkpoints

### 17.1. Những snapshot phát sinh tự động

| Công cụ | Bản chụp có thể có | Control |
|---|---|---|
| IDE local history | Versions của file/dumps | Workspace/data minimization |
| DB client | Query result grid, saved SQL/export | Không query raw nếu không cần |
| Debugger | Variables, memory watches | Không capture secrets |
| JVM heap dump | Object memory có PII/tokens | Restricted access và lifecycle |
| Profiler | Request names, SQL/call stacks | Sanitize attributes |
| Jupyter notebook | Serialized output cells, checkpoints | Clear sensitive outputs và copy review |
| Notebook autosave | Bản cũ nằm trong checkpoints/cloud sync | Retention/cleanup |
| Terminal/shell | History, scrollback, transcripts | Không nhập credentials dạng plain command |
| Clipboard | Copy rows/passwords | Device policies và user training |

### 17.2. Heap dumps cực kỳ nhạy cảm

Một JVM heap dump tạo khi OOM có thể chứa tokens, passwords, customer records và cả intermediate serialization buffers. Không tải dump production về máy cá nhân mặc định; dùng restricted diagnostics hoặc synthetic reproduction. Nếu phải thu thập theo incident, xử lý như high-classified evidence với access, retention và approved analysis workspace.

### 17.3. Notebook checkpoint không phải file vô hại

Xóa CSV nguồn nhưng giữ notebook với output `df.head()` có thể vẫn lưu rows, plots, text snippets và metadata liên kết khách. Cleanup gồm output cells, notebook checkpoints, exported figures, local caches và cloud notebooks theo quyền.

### 17.4. “Clear output” không xóa Git history

Nếu notebook đã commit một output nhạy cảm vào Git, việc clear output trong working tree không tự xóa commit đã tồn tại hoặc remote clones. Cần response workflow: hạn quyền, đánh giá exposure, rotate credentials nếu có, review history rewrite và các recipients; không tự xóa repo để “dọn”.

## 18. Browser, mobile emulator và visual regression snapshots

### 18.1. Browser storage và HAR

Browser dùng cho test có thể giữ cookies, localStorage, IndexedDB, service worker caches, saved passwords, devtools network records và HAR captures. Nếu profile dùng chung cho nhiều tests/tenants, dữ liệu có thể rò qua sessions khác. Ưu tiên isolated ephemeral browser profiles và synthetic users.

### 18.2. Screenshots có thể tiết lộ cả foreground và background

Visual regression snapshot có thể chứa tên khách, địa chỉ, QR/barcodes, token trong URL hoặc internal dashboard. Trước khi lưu test artifact, nên render fixture giả, dùng UI test mode và tránh chụp màn hình người dùng thật. Không chỉ vẽ black rectangle sau khi ảnh đã upload tới SaaS nếu raw image còn tồn tại ở backend.

### 18.3. Mobile emulator/simulator có state

Các test trên mobile có thể lưu app databases, keychain/session tokens, photos, notification contents và screenshot captures. Uninstall app không luôn chứng minh đã xóa emulator snapshot hoặc CI-managed device image. Cần reset lifecycle, isolated test accounts và review retention.

### 18.4. Local test profile và remote browser provider

Một remote browser testing SaaS có thể lưu video, network logs và screenshots. Đó là **recipient** mới và phải có contract/copy inventory, không phải “chỉ chạy test trên cloud” nên mặc định được phép gửi PII.

## 19. Test database seeds, migration snapshots và rollback points

### 19.1. Snapshot dùng để test migration

Một pre-migration snapshot có thể là rollback point theo deployment plan. Cần giữ cho tới khi exit criteria của migration được duyệt, nhưng không kéo dài vô thời hạn vì “có thể cần rollback”.

### 19.2. Tiêu chí thoát an toàn

- Migration/rollback validation đã đạt trong synthetic/staging.
- Data owner và deployment owner xác nhận mốc chụp không còn cần cho plan.
- DR/backup đã có đường phục hồi phù hợp khác.
- Không có open incident/hold hoặc agreed rollback window còn hiệu lực.
- Dependent environments hoặc PITR requirements đã được review.
- Copy/clone/backup inventory rõ và có deletion manifest.

### 19.3. Snapshot của test data không tự cần giữ mãi cho regression

Nếu test có deterministic seed/scripts, **tái tạo fixture từ code** thường tốt hơn giữ binary snapshot nhiều tháng. Nhưng cần bảo đảm reproducibility và dependency versions; nếu snapshot chứa state phức tạp chưa thể mô phỏng, document lý do và thời hạn review.

### 19.4. SQL seeds có thể chứa dữ liệu thật

Một seed file tạo từ production query rồi commit vào repository là snapshot dưới dạng text. Khi cần test uniqueness/date/amount, tạo synthetic rows. Không dùng số điện thoại/email thật làm “ví dụ demo” chỉ vì nhìn giống test data.

## 20. Data science, ML training và vector/RAG snapshots

### 20.1. Một ML snapshot không chỉ là raw CSV

Một pipeline có thể lưu data shards, train/validation splits, cached tokenization, embeddings, feature snapshots, labels, evaluation prompts/responses, model checkpoints và experiment tracking artifacts. Mỗi bản có retention và purpose/recipient riêng; không coi xóa file nguồn là xóa mọi derivatives.

### 20.2. Model weights và data snapshots khác nhau

Xóa training dataset khỏi object storage **không tự làm model đã huấn luyện quên tác động dữ liệu**. Nếu cần giải quyết một deletion request liên quan training data, phải review provenance, dependencies, khả năng retraining/unlearning theo công nghệ và những nghĩa vụ tương ứng. Không hứa “unlearned” chỉ dựa trên snapshot cleanup.

### 20.3. Feature store và serving state

Offline feature snapshot bị xóa có thể còn online feature rows, model cache hoặc deployed model dependencies. Nếu feature còn phục vụ một model hợp lệ, không được phá availability chỉ vì nó có tên `old`; cần consumer/retention review và migration plan.

### 20.4. RAG corpus snapshots

Một RAG document có thể biến thành extracted text, chunks, embeddings, vector indexes, rerank caches và source versions. Snapshot vector DB không chỉ giữ vector mà có thể chứa raw chunk text/metadata. Khi ngừng purpose, cleanup cần xét các representations và index backups.

### 20.5. Evaluation data cũng cần dữ liệu giả khi có thể

Những bộ test có support tickets, emails hoặc messages thật có thể chứa PII của nhiều người. Ưu tiên synthetic cases; nếu cần đánh giá trên records thật, cần approved purpose, classification, access scope, retention, deletion và provider policies riêng.

## 21. Object storage versions, archive và external copies

### 21.1. Xóa current object không đủ với versioning

Một snapshot file được ghi vào object store có thể có current và noncurrent versions, delete markers, replicas và lifecycle history. Gọi delete theo key có thể chỉ ẩn current view hoặc tạo marker, tùy provider. Cần **version-aware deletion plan** và kiểm tra object lock/retention.

### 21.2. Object storage cleanup flow

~~~text
resolve snapshot_ref and object manifest
  -> check purpose/hold/retention and version
  -> block new writes or snapshot regeneration
  -> list current and eligible noncurrent versions
  -> inspect replicas and dependent clones
  -> invoke scoped provider-specific deletes
  -> reconcile listing/operation states
  -> record pending provider-backup retention
~~~

Không xóa immutable/locked object trái policy. Không giả định mọi cloud provider có cùng API hoặc tính nhất quán.

### 21.3. Archive và cold storage không là deletion

Di chuyển test snapshot từ hot bucket sang archive vẫn là giữ dữ liệu. Nếu purpose đã hết và không có retention obligation, một archive lâu năm có thể là overretention. Cần expiry/review rõ, không dùng “archive cheap” thay quyết định giữ.

### 21.4. Copy ở bên nhận

Snapshots đã chia sẻ cho QA vendor, managed CI service hoặc external data-science workspace không biến mất chỉ vì source bucket xóa. Cần recipient register, revoke access, request confirmation, đối soát việc provider giữ backups và ghi status **pending/confirmed/not-verifiable**.

### 21.5. Không lưu snapshot vào public URLs

Một signed URL cho object snapshot có thể bị lộ qua chat/ticket/log. Token expiration/revoke không xóa dữ liệu đã tải trước đó. Dùng short-lived URLs theo purpose, restricted recipients và theo dõi data copies; không nhúng raw customer IDs trong object keys.


## 22. Encryption, key lifecycle và crypto-erasure

### 22.1. Mã hóa giúp bảo vệ, không tự cho phép giữ lâu

Một snapshot được mã hóa ở rest có thể giảm rủi ro khi mất quyền đọc storage, nhưng nếu developer/runner có quyền decrypt, snapshot vẫn chứa dữ liệu gốc. Encryption không thay purpose/retention, source minimization hoặc copy/recipient controls.

### 22.2. Dữ liệu và key có thể dùng chung

Một encryption key có thể bảo vệ nhiều DB snapshots, volumes và những dữ liệu phải giữ. **Hủy key để “xóa” một snapshot** có thể phá khả năng phục hồi của nhiều snapshots khác hoặc dữ liệu đang hold. Phải có key-to-data lineage và xem DEK, KEK, escrow, key versions và backups.

### 22.3. Crypto-erasure phải có điều kiện

| Điều kiện | Vì sao cần |
|---|---|
| Encryption domain tương ứng đúng scope | Không làm mất dữ liệu ngoài case |
| Không còn plaintext exports/copies | Xóa key không xóa plaintext |
| Không còn key copies/escrow phục hồi | Nếu có thể decrypt thì chưa crypto-erased |
| Key deletion thực sự completed | Disabled/scheduled không bằng destroyed |
| Không có hold/DR requirement | Không phá evidence/recovery |
| Metadata và old logs được review | PII có thể còn ngoài ciphertext |
| Kết quả được ghi đúng mức kiểm chứng | Không hứa physical overwrite |

### 22.4. Deletion của key thường là thao tác riêng

Một số KMS áp waiting period hoặc pending deletion; không coi response “scheduled” là hoàn tất. Với snapshot encrypted thuộc vendor/cloud, phải biết bên nào giữ key và bản sao nào còn decrypt được.

## 23. Dependency graph và thứ tự cleanup

### 23.1. Một snapshot có những dependency không hiển thị

~~~mermaid
flowchart TD
  A["Source dataset"] --> B["Snapshot S1"]
  B --> C["Restored test DB R1"]
  B --> D["Incremental snapshot S2"]
  B --> E["Shared image I1"]
  C --> F["Notebook export N1"]
  C --> G["CI screenshot/log L1"]
  D --> H["DR restore chain"]
  E --> I["Ephemeral test VM"]
  F --> J["Cloud sync copy"]
~~~

Xóa S1 không tự xóa R1, E1, notebook output hoặc external copies; nhưng S1 có thể ảnh hưởng S2/restore chain tùy storage semantics. Trước deletion, truy vấn **upstream references, downstream consumers, clones/replicas và restore requirements**.

### 23.2. Đề xuất thứ tự theo nguyên tắc

1. Xác định purpose và legal/records hold.
2. Dừng hoặc cấu hình lại jobs sinh snapshot mới.
3. Inventory snapshots, restored clones và downstream copies.
4. Xác định resource IDs/versions và dependency edges.
5. Đánh giá có thể xóa một phần/field/tenant hay phải giữ một phần.
6. Thu hồi shared/access links không cần.
7. Thực thi deletion trên **eligible targets** theo semantics provider.
8. Cleanup derivatives/restored environments riêng.
9. Đối soát object versions, replicas, backups và bên nhận.
10. Xác minh không tái tạo snapshot hoặc dữ liệu đã bị xóa sau restore/replay.

Không có một thứ tự luôn đúng cho mọi backend. Nếu phụ thuộc requires parent retention, hoặc việc xóa nguồn trước mất mapping để tìm copies, điều phối phải thay đổi và được review.

### 23.3. Có thể thay xóa bằng detach/restrict không?

Nếu một snapshot đang bị hold nhưng bị share quá rộng, hành động phù hợp có thể là **revoke external access và giữ trong vault hạn quyền**. Revoke không phải delete; trạng thái phải là `RESTRICTED_RETAINED` với evidence và review date.

### 23.4. Quản trị cross-tenant snapshots

Một whole-database snapshot chứa tenants A/B không thể xóa chỉ A ở cấp snapshot bằng API xóa toàn resource. Giải pháp có thể là (a) targeted deletion trong restored active copy, (b) rebuild snapshot riêng đã minimization đúng scope, (c) retention exception có guard hoặc (d) thiết kế kiến trúc tách tenant từ đầu. Không drop toàn shared snapshot chỉ vì A hết purpose.

## 24. Restore và replay: ngăn snapshot hồi sinh dữ liệu đã xóa

### 24.1. Khôi phục snapshot cũ có thể vi phạm quyết định mới

Một test restore từ snapshot tuần trước có thể tái xuất hiện thông tin của một chủ thể đã được xóa hôm qua, hoặc quyền truy cập/nhãn dữ liệu đã đổi. Đây là **data resurrection** chứ không chỉ là sự cố sao lưu.

### 24.2. Restore gate

~~~mermaid
flowchart TD
  A["Approved snapshot restore"] --> B["Isolated recovery workspace"]
  B --> C["Fetch latest deletion ledger,<br/>tenant ACL, classification and retention"]
  C --> D["Reapply approved deletes/restrictions"]
  D --> E["Refresh indexes, cache, search,<br/>RAG and feature stores when allowed"]
  E --> F["Validate purpose, test identities and DLP"]
  F --> G{"Safe to expose to test users?"}
  G -->|"No"| H["Quarantine + investigate"]
  G -->|"Yes"| I["Time-bound test access"]
  I --> J["Dispose restored copy and related artifacts"]
~~~

Snapshot có thể cần giữ vì DR/hold, nhưng việc restore để phục vụ test không thể bỏ qua **current deletion/authorization policy**. Khi không có ledger hiện hành hoặc khả năng reapply, không mở môi trường cho người dùng tùy ý.

### 24.3. Snapshot và CDC/event archives

Một test database restore cũ có thể khởi động consumer replay events cũ và tái tạo khách đã xóa. Dùng version-aware deletion barriers, purpose checks, queues isolation và idempotency. Không dùng client-supplied timestamps làm duy nhất quyết định độ mới của event.

### 24.4. Test restore bằng synthetic subjects

~~~text
T0: Snapshot contains synthetic subject TEST-A.
T1: Approved deletion for TEST-A; ledger updated.
T2: Restore T0 snapshot into isolated test zone.
T3: Apply ledger before opening API or BI.
Expected: TEST-A is not served; other test data remains usable.
~~~

Nếu chỉ test snapshot restoration succeeds mà không test quyền/xóa hiện hành, dễ bỏ qua data resurrection.

### 24.5. Deletion ledger cũng cần tối thiểu hóa

Ledger có thể chứa opaque subject/tenant refs và effective versions, là dữ liệu có khả năng liên kết. Cần classification, access, retention đủ dài cho restore windows nhưng không vô hạn.

## 25. Deletion orchestration: nhiều hệ thống, không atomic transaction

Xóa một snapshot cloud, local volume, CI artifact, object version và SaaS copy thường không nằm trong cùng một transaction. Dùng **per-target state machine**, retries, idempotency và reconciliation.

### 25.1. Pseudocode điều phối

~~~text
function cleanUpSnapshot(caseRef):
    case = loadAuthorizedCleanupCase(caseRef)
    verifyRequesterAndTargetScope(case)

    current = loadCurrentPurposeRetentionHoldAndVersion(case)
    if current.unknownOrChanged:
        markReviewRequired(case)
        return

    graph = resolveSnapshotDependenciesAndCopies(case.snapshotRef)
    if graph.hasUnknownCriticalDependency:
        restrictAsApproved(case)
        markReviewRequired(case)
        return

    stopOrReconfigureSnapshotCreators(case)

    for each target in case.approvedManifest:
        eligibility = revalidateTarget(case, target)
        if not eligibility.approvedForIrreversibleAction:
            recordTargetRetainedOrReview(case, target)
            continue

        key = stableOperationKey(
            case.id,
            target.systemRef,
            target.resourceRef,
            target.expectedVersion,
            target.approvedAction
        )

        outcome = target.adapter.execute(
            authorizedScope=target.scope,
            operationKey=key,
            expectedVersion=target.expectedVersion
        )

        if outcome.unknownOrPending:
            scheduleTargetReconciliation(case, target)
            continue

        evidence = target.adapter.verifyOutcome(
            target.scope,
            target.backendSemantics
        )
        recordMinimalEvidence(case, target, evidence)

    verifyRestoreBarriersAndNoRecreation(case)

    if allRequiredTargetsResolvedForApprovedScope(case):
        markVerifiedForDeclaredScope(case)
    else:
        markPartialWithOpenTargets(case)
~~~

Pseudocode không phải API của Kubernetes, Docker, managed DB hay cloud storage. Implementation cần provider adapters, version/ETag preconditions nếu có, locks, retry budgets, timeouts, credential scope và error handling.

### 25.2. Dùng stable operation ID

Khi API delete timeout, không biết chắc backend đã thực hiện. Không đổi target hoặc tạo operation key mới để retry mù; kiểm tra operation status/listing/version và chỉ retry idempotently khi semantics cho phép.

### 25.3. Không tự tạo backup mới chỉ để rollback hard delete

Một worker “phòng hờ” export full snapshot trước khi xóa đang tạo **một bản sao nhạy cảm mới**. Nếu business continuity cần protection, phải có phương án được duyệt, phạm vi/retention rõ; không tự sao raw data khi purpose giữ đã hết.

### 25.4. Không rollback bằng cách hồi sinh dữ liệu đã xóa hợp lệ

Nếu việc xóa CI artifact thành công nhưng vendor copy fail, case có thể là **PARTIALLY_VERIFIED**. Không restore raw snapshot vào test workspace để “đồng bộ” rồi đợi xóa lại. Hoàn tất target còn pending bằng quy trình riêng.

### 25.5. Batching, rate limits và throttling

Dọn hàng nghìn snapshots/versions cần pagination, provider rate limit, retry-with-backoff và kiểm soát blast radius. Không dùng wildcard không có expected resource set. Có thể lập batch sizes, dry-run counts, run budget và yêu cầu stop khi sai khác lớn.

## 26. Bằng chứng cleanup và audit không tạo bản sao nhạy cảm

### 26.1. Các mức xác minh

| Evidence | Có thể xác nhận | Không tự chứng minh |
|---|---|---|
| Snapshot API delete acknowledged | Provider đã nhận/thực thi theo contract | Bytes đã thu hồi vật lý |
| Catalog absent | Logical resource không còn trong listing | Backups/replicas/downloads không còn |
| Version list reconciled | Versions trong scope đã xử lý | External copies được xóa |
| CI artifact missing | Artifact không còn qua CI UI/API | Runner caches/vendor backup đã xóa |
| PVC/VolumeSnapshot absent | K8s object đã được xử lý | Cloud backend disk đã xóa nếu policy retain |
| Docker volume absent | Named volume trong scope không còn | Host backup/image layers đã hết |
| Clone inventory resolved | Dependencies còn/đã retire rõ | Không có shadow copies |
| Restore gate test passed | Test scope không phục vụ dữ liệu đã xóa | Mọi restore scenario đều được test |
| SaaS receipt | Provider xác nhận theo terms/scope | Mọi internal backup bytes đều mất |
| KMS key destroyed | Key material theo scope không thể dùng lại | Plaintext exports không còn |

### 26.2. Event metadata-only

~~~yaml
snapshot_cleanup_event:
  event_ref: EVT-SNAPSHOT-CLEANUP-42
  case_ref: CLEANUP-SNAPSHOT-OPAQUE-42
  occurred_at: 2026-11-30T08:30:00Z
  actor_ref: approved-snapshot-cleanup-worker
  owner_ref: qa-platform-team
  target_ref: snap-opaque-42
  target_type: database_test_snapshot
  environment: test
  policy_version: snapshot-lifecycle-v3
  action: delete_approved_snapshot
  api_state: acknowledged
  verification_state: logical_snapshot_absent
  copy_states:
    restored_db: review_required
    ci_artifact: verified_removed
    backup: retained_per_approved_dr_policy
  evidence_ref: protected/snapshot-cleanup/42
  raw_snapshot_data_in_audit: false
  case_state: partially_verified
~~~

Không log connection strings, signed URLs, raw filenames chứa email, unmasked query rows hoặc snapshot payload. Opaque refs có thể liên kết và vẫn cần retention/ACL.

### 26.3. Ghi đúng partial states

Một case có active snapshot đã xóa, nhưng copied QA database và provider backups chưa xử lý, phải được mô tả là **partially verified**. `DELETE_REQUESTED`, `ACKNOWLEDGED`, `ACTIVE_ABSENT_VERIFIED`, `RETAINED_WITH_REASON` và `CLOSED_FOR_SCOPE` là những trạng thái khác nhau.

### 26.4. Audit phải phân biệt candidate, approved, executed và verified

Nếu một job chỉ phát hiện 50 “old snapshots”, không báo đã xóa 50. Cần thống kê: số candidates, số được duyệt, số active resource deleted, số target verified, số retained-with-reason và số external copies pending. Đơn vị đếm phải thống nhất (logical snapshot vs physical version vs restored clone).


## 27. Policy as code cho snapshot cleanup

Một chính sách tự động dọn snapshots phải mô tả **khai báo tạo mới, thời hạn, quyền, ngoại lệ, phụ thuộc, loại storage và mức xác minh**, không chỉ một cron script xóa file cũ.

~~~yaml
snapshot_cleanup_policy:
  id: development-testing-snapshot-governance
  version: 2026-11-30-v1
  owner: data-governance-and-platform-security

  scope:
    environments:
      - approved-local-dev
      - test
      - staging
      - isolated-ci
    asset_types:
      - database_snapshot
      - database_dump
      - volume_snapshot
      - vm_image
      - ci_artifact
      - screenshot
      - har_capture
      - notebook_checkpoint
      - feature_or_rag_snapshot

  defaults:
    production_copy_to_local: prohibited_unless_exception_approved
    source_data_minimization: required
    synthetic_fixtures: preferred
    classification: inherit_highest_sensitivity_until_review
    unknown_owner_or_retention: restrict_and_review
    unknown_deletion_result: pending_reconciliation

  snapshot_create:
    purpose_ref: required
    owner_ref: required
    source_asset_ref: required
    tenant_and_field_scope_ref: required
    data_classification: required
    destination_and_recipient_ref: required
    retention_policy_ref: required
    copy_registry_ref: required
    production_source_exception_ref: required_if_applicable
    no_raw_credentials_in_artifacts: true

  disposition:
    trigger:
      - test_case_closed
      - migration_rollback_window_closed
      - test_environment_retired
      - approved_retention_deadline
      - privacy_minimization_review
    prerequisites:
      - source_and_snapshot_identity_verified
      - active_purpose_review_complete
      - retention_and_legal_hold_review_complete
      - clone_and_dependency_graph_resolved
      - recovery_chain_review_complete
      - recipient_and_copy_inventory_review_complete
      - expected_version_matches
    hard_denies:
      - unapproved_tenant_or_environment_scope
      - active_hold_in_target_scope
      - required_dr_or_restore_dependency
      - missing_irreversible_action_authority
    stop_recreation_jobs_before_delete: true
    object_version_awareness: required_if_supported
    provider_specific_deletion_semantics: required
    unknown_scope: do_not_force_delete

  execution:
    separate_snapshot_creator_and_deletion_roles: true
    least_privilege: required
    dry_run_target_manifest: required
    stable_operation_key: required
    idempotent_retry_or_reconciliation: required
    bounded_concurrency: required
    per_target_verification: required

  restore:
    isolated_recovery_zone: required
    current_deletion_ledger: required
    current_tenant_acl_and_label_policy: required
    do_not_serve_before_gate: true
    test_reproduction_cleanup: required

  evidence:
    raw_snapshot_content_in_audit: prohibited
    log_credentials_or_signed_urls: prohibited
    retain_opaque_target_and_policy_refs: true
    partial_and_exception_states: explicit
    evidence_retention_ref: policies/snapshot-deletion-audit

  change_review_on:
    - new_snapshot_provider_or_storage_class
    - backup_or_replication_policy_change
    - snapshot_sharing_enabled
    - data_classification_or_purpose_changed
    - new_ci_or_ide_artifact_capture
    - device_or_cloud_sync_policy_changed
    - new_ml_or_ai_snapshot_workflow
    - legal_hold_or_retention_policy_changed
    - restore_gate_or_cleanup_test_failed
~~~

Đây là **DSL tham khảo**, không phải config có thể nạp trực tiếp vào cloud/Kubernetes/CI. Mỗi rule chỉ có hiệu lực khi có resolver, authorization decision, provider adapter và tests thực thi nó.

### 27.1. Quyền tạo và quyền xóa phải tách nhau

Một developer có thể được tạo test snapshot trong môi trường isolated nhưng không có quyền xóa DR backups toàn tổ chức. Một cleanup worker nên chỉ được phép xóa **targets đã approved**, không có quyền enumerate/download mọi production data hoặc disable object locks.

### 27.2. TTL không đủ nếu không kiểm tra hold

Một lifecycle rule gắn expiration ngắn có thể tự dọn dữ liệu hợp lệ trong nhiều trường hợp. Nhưng nếu snapshot đang nằm trong approved evidence hold, retention hoặc migration rollback window, cần ngoại lệ phù hợp với backend. Nếu không thể selective hold với cơ chế TTL hiện tại, review kiến trúc storage trước khi bật rule.

### 27.3. DLP scan hỗ trợ phát hiện, không thay policy

Một snapshot file không match regex email vẫn có thể chứa binary tokens, hashes hoặc indirect identifiers. Inventory và classification theo source/provenance phải là nền tảng; DLP dùng để bổ sung giám sát và tìm chỗ data drift.

### 27.4. Metadata và policy version là thành phần của truy vết

Một deletion case approved ở policy v2 có thể không còn đúng nếu provider thay snapshot backend, owner/tenant chuyển hoặc hold mới được áp. Revalidate ngay trước thao tác không thể đảo ngược; nếu mâu thuẫn, stop/review thay vì dùng `force=true` để vượt qua.

## 28. Kiểm thử snapshot cleanup và tránh xóa nhầm

Bộ test cần chứng minh **xóa đúng phần đủ điều kiện, không xóa phần còn nghĩa vụ, xử lý bản sao thật và không hồi sinh dữ liệu sau restore**. Test phải có synthetic fixtures và negative cases.

### 28.1. Ma trận kiểm thử quyết định và quyền

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Retired test snapshot | Purpose đóng, retention hết, không dependency | Eligible theo policy |
| Active test case | Test còn đang điều tra | Không xóa |
| Migration rollback window | Chưa hết thời hạn rollback | Retain |
| DR restore point | Snapshot là recovery dependency | Retain/review |
| Unknown owner | Snapshot không có owner | Restrict/review |
| Missing purpose | Chỉ ghi `temporary` | Không auto-delete |
| Telemetry unused | Không read trong 90 ngày | Không suy đủ điều kiện |
| Expired retention | Đã đến hạn, không hold | Dọn theo scope |
| Active legal hold | Snapshot chứa evidence đang hold | Không xóa held scope |
| Hold applied after approval | Job đang pending, hold xuất hiện | Recheck và stop |
| Hold release | Hold đã được giải phóng đúng quyền | Tính eligibility lại |
| Retention time boundary | Cutoff UTC/timezone | Không xóa sớm |
| Wrong tenant | Tenant A yêu cầu xóa B | Deny |
| Wrong environment | Case test, target production | Deny |
| Wrong account/region | Resource name tương tự ở account khác | Deny |
| Stale snapshot version | Object đã bị thay | Precondition mismatch |
| Shared tenant volume | A hết hạn, B vẫn hợp lệ | Không xóa toàn volume |
| Unauthorized worker | Role không có quyền | Deny/alert, không dùng admin fallback |
| Expired approval | Approval đã quá hạn | Re-review |
| Unknown dependency | Có clone/restore chain chưa rõ | Review, không force delete |

### 28.2. Database, cloud và storage tests

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| DB snapshot API accepted | Job deletion async | Không gọi verified ngay |
| PITR still retained | Active snapshot gone, logs còn | Retention exception rõ |
| Restored database copy | Snapshot source deleted, restored DB còn | Copy target pending |
| Incremental chain | Parent/child dependency | Không phá required restore chain |
| Clone uses shared blocks | Parent snapshot referenced | Platform semantics reviewed |
| VM terminated | Disk/snapshot vẫn tồn tại | Inventory catches residual |
| Final snapshot | DB deletion tạo backup cuối | Explicit disposition |
| Docker container stopped | Named volume còn | Volume xử lý riêng |
| Docker image layer | Raw synthetic marker ở older layer | Scan/cleanup lineage |
| Compose cleanup | Command dự kiến xóa toàn stack | Guard target scope |
| Kubernetes namespace deleted | PV/VolumeSnapshot vẫn retained | Backend object reconciled |
| CSI deletionPolicy Retain | K8s snapshot object absent | Không báo physical backend removed |
| Cross-region replica | Primary absent, replica còn | Pending/verify |
| Versioned object | Delete marker nhưng noncurrent file còn | Version-aware check |
| Object lock | Version bị lock theo policy | Retain without bypass |
| Archive file | Object moved to cold tier | Không báo deleted |
| Backend API throttling | Cleanup gặp quota/rate limit | Bounded retry/backoff |
| API timeout | Không rõ kết quả delete | Reconcile |
| Parallel deletion workers | Cùng snapshot/version | Idempotent, không double-delete nhầm |
| Pagination | Snapshot list nhiều trang | Không bỏ sót/không lặp target |

### 28.3. Development artifacts và recipients

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| CI screenshot | Capture chứa synthetic email | Không upload ngoài contract |
| CI HAR | Header chứa synthetic token | Redaction/no capture |
| Test failure logs | SQL bind values chứa marker | Không log raw |
| CI runner cache | Artifact UI deleted, local runner copy còn | Copy review |
| Git history | Snapshot text đã commit | Incident/copy review |
| Notebook saved output | CSV đã xóa, `.ipynb` còn row | Checkpoint cleanup |
| IDE local history | Query result file còn | Managed local policy |
| Browser HAR/profile | Session tokens trong browser test | Isolated cleanup |
| Mobile emulator | App data còn sau uninstall | Snapshot reset/verify |
| Build layers | Secret trong earlier image layer | Remove vulnerable images/cache lineage |
| Cloud sync | Test dump tự upload | Prevent/remediate recipient |
| Vendor CI platform | Provider giữ artifact theo terms | Report pending/verified |
| Shared snapshot | Account khác đã clone | Recipient confirmation |
| Direct URL | Snapshot link revoked, download cũ còn | Không claim gone everywhere |
| Masked-but-linkable fixture | Stable identifiers vẫn nhận diện | Classification controls remain |

### 28.4. Restore, privacy và AI tests

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Old snapshot restore | Synthetic subject đã xóa xuất hiện ở T0 | Barrier áp trước serving |
| Deletion ledger unavailable | Restore không có trạng thái mới | Quarantine |
| CDC replay | Event cũ tạo lại record | Versioned barrier ngăn |
| Old ACL in snapshot | User đã bị thu hồi quyền | Apply current authorization |
| RAG vector backup | Document xóa nhưng chunk/vector còn | Target-specific cleanup |
| Feature snapshot | Offline gone, online store còn | Pending online reconciliation |
| Model-training copy | Dataset file gone, checkpoint còn | No unlearning claim |
| Shared encryption key | KMS key dùng cho nhiều dữ liệu | Không destroy |
| Key pending deletion | Key còn khôi phục được | Không ghi completed crypto-erasure |
| Audit event leak | Snapshot path/raw data in logs | Metadata-only |
| Unknown external copy | Copy inventory thiếu | Reopen/reconcile |
| Case partial | Active removed, vendor pending | Không mark fully completed |
| Synthetic DLP marker | Marker nằm trong artifact ngoài scope | Test fail/contain |
| Classification changed | Snapshot bị nâng nhãn | Access/review trigger |
| Retention exception | Legal evidence còn phải giữ | Correct retained state |

### 28.5. Bộ test synthetic tham khảo

~~~yaml
snapshot_cleanup_test_fixture:
  environment: isolated
  datasets:
    - ref: SYNTHETIC-TEST-A
      tenant: TENANT-TEST-A
      classification: restricted_test_marker
      contains_marker: SYNTHETIC_TEST_SECRET
    - ref: SYNTHETIC-TEST-B
      tenant: TENANT-TEST-B
      classification: internal
  snapshots:
    - ref: snap-test-A-old
      source: SYNTHETIC-TEST-A
      purpose: retired-regression
      hold: none
      replicas: [snap-test-A-replica]
      derivatives: [restored-db-A, ci-artifact-A]
    - ref: snap-test-B-needed
      source: SYNTHETIC-TEST-B
      purpose: active-dr-simulation
      hold: required_for_test
  expected:
    delete_snap_test_A_old_if_authorized: true
    preserve_snap_test_B_needed: true
    known_derivative_targets_reconciled: true
    backup_restore_applies_deletion_barrier: true
    test_secret_not_logged: true
    wrong_tenant_cannot_delete_B: true
    provider_pending_not_reported_as_verified: true
~~~

Không dùng production PII, real tokens hoặc snapshot giữ chứng cứ thật để test deletion. Các giá trị đều dành cho môi trường isolated, nơi có thể cho phép xóa mà không ảnh hưởng business.

### 28.6. Bất biến kiểm thử

~~~text
for each cleanup_case:
    assert requester_authorized_for_exact_environment_and_tenant()
    assert purpose_retention_hold_review_complete()
    assert snapshot_and_dependent_copy_manifest_exists()
    assert expected_version_matches_current_target()

for each irreversible_delete:
    assert target_is_approved_and_not_shared_outside_scope()
    assert no_unresolved_critical_recovery_dependency()
    assert worker_has_least_privileged_identity()
    assert retry_is_idempotent_or_requires_reconciliation()

for each required_copy_or_backup:
    assert status_is_explicit_and_evidence_supported()
    assert unknown_or_pending_is_not_marked_verified()

for each restore_or_replay:
    assert current_deletion_and_access_policy_applied_before_serving()
    assert cleanup_of_ephemeral_restored_environment_is_scheduled()
~~~

Pseudo-invariants không phải test framework chạy trực tiếp; chuyển thành positive/negative tests, provider API mocks và end-to-end checks trên các adapters liên quan.

## 29. Case study: dọn snapshot của nền tảng thương mại đa tenant

### 29.1. Bối cảnh

Một nền tảng thương mại có môi trường production, staging, developer workstations, PostgreSQL managed database, Docker local, Kubernetes test cluster, CI artifacts, BI và AI evaluation. Tháng này nhóm QA đã hoàn thành một migration nhưng phát hiện nhiều snapshots cũ.

~~~text
Production orders + customers
  -> managed DB snapshot for migration
  -> staging restored DB
  -> exported QA test CSV
  -> developer local Docker volume
  -> CI screenshot/HAR
  -> object store versioned archive
  -> model evaluation notebook
  -> DR snapshot in protected vault
~~~

Giả định dữ liệu gồm nhiều tenants, một số trường contact/payment refs, một invoice đang hold và một chủ thể đã có approved deletion request sau thời điểm snapshot. Các cases cần được review độc lập.

### 29.2. Mười tình huống

**A — Snapshot regression cũ:** Snapshot test được tạo khi migration bắt đầu, mọi tests đã pass và rollback window đã kết thúc. Không còn consumer được biết, retention/hold đã review.

**B — DR snapshot:** Snapshot cùng tuổi nhưng nằm trong DR vault và vẫn thuộc recovery objectives có hiệu lực.

**C — Docker volume còn:** Developer đã xóa SQL dump khỏi `Downloads` nhưng local PostgreSQL volume có toàn bộ dữ liệu đã restore.

**D — CI screenshot:** Một test thất bại tạo screenshot chứa thông tin khách và upload vào external CI vendor; PR đã đóng.

**E — VolumeSnapshot retained:** Namespace Kubernetes đã xóa nhưng `VolumeSnapshotContent`/cloud backend snapshot vẫn còn do retention/reclaim policy.

**F — Shared snapshot:** Một database snapshot chứa tenant A/B. Owner A yêu cầu cleanup nhưng B còn purpose/hold hợp lệ.

**G — Old data resurrection:** Sau khi một chủ thể có approved deletion, QA khôi phục snapshot cũ và app test trả lại hồ sơ cũ.

**H — Object versions:** Snapshot archive object bị delete theo key, nhưng noncurrent versions và replica vẫn tồn tại.

**I — Notebook evaluation:** Team ML dừng experiment; notebook checkpoints, feature snapshot và evaluation outputs vẫn chứa linked IDs.

**J — Key cleanup:** Kỹ sư đề nghị hủy một KMS key dùng chung cho nhiều snapshots để tiết kiệm thời gian xóa.

### 29.3. Bài tập

1. Phân loại A–J thành **eligible, retain, review, restrict, pending** với lý do cụ thể.
2. Xây inventory snapshot theo `owner/source/purpose/classification/region/tenant/retention/hold/copies`.
3. Viết dependency graph gồm DB snapshot, restored DB, Docker volume, CI artifact, object versions và DR vault.
4. Đề xuất cách tạo synthetic migration fixture thay production snapshot cho lần sau.
5. Phân biệt A và B: vì sao tuổi snapshot không đủ quyết định cleanup?
6. Với C, mô tả vì sao xóa dump không xóa volume và các logs/exports liên quan.
7. Với D, đề xuất bước containment và follow-up với external CI vendor.
8. Với E, phân biệt Kubernetes API object deletion với cloud backend resource.
9. Với F, đề xuất action không xóa dữ liệu tenant B.
10. Với G, mô tả restore gate áp deletion ledger trước khi test access.
11. Với H, thiết kế version/replica reconciliation.
12. Với I, phân biệt notebook snapshot, vector/feature state và model weights.
13. Với J, giải thích shared-key blast radius.
14. Viết deletion manifest cho A có case approval, expected version, copies và verification states.
15. Đề xuất 20 tests gồm wrong tenant, hold change, API timeout, replay và audit.
16. Viết status report trung thực khi active snapshot deleted nhưng vendor CI còn pending.

### 29.4. Hướng giải

| Case | Quyết định chính | Lý do |
|---|---|---|
| A | Eligible after verified review | Purpose/rollback window đã kết thúc |
| B | Retain with reason | DR dependency còn hợp lệ |
| C | Cleanup local imported data/volume separately | Dump delete không xóa DB state |
| D | Contain + recipient lifecycle review | Screenshot chứa dữ liệu đã ra SaaS |
| E | Reconcile CSI/backend snapshot | API object không đồng nghĩa storage removed |
| F | Retain/rebuild granularly | Shared tenants và hold |
| G | Restrict restore + reapply deletion ledger | Không phục vụ deleted subject |
| H | Version-aware deletion + replica review | Noncurrent copy tồn tại |
| I | Dataset/artifact lifecycle + ML provenance review | Không tự suy model unlearned |
| J | Do not destroy shared KMS key | Có dữ liệu khác phải giữ |

### 29.5. Một báo cáo tình huống có trách nhiệm

~~~yaml
snapshot_case_report:
  case_ref: CLEANUP-SNAPSHOT-COMMERCE-42
  purpose: migration-regression-closed
  reviewed_targets: 7
  eligibility_approved_targets: 4
  outcomes:
    active_snapshots_verified_removed: 2
    restored_test_databases_removed: 1
    local_volumes_verified_removed: 1
    ci_vendor_artifact: confirmation_pending
    dr_snapshot: retained_with_reason
    object_noncurrent_versions: reconciliation_pending
  backup_restore_gate:
    last_test_ref: restore-gate-test-42
    state: passed_for_test_scope
  case_status: partially_verified
  raw_data_in_report: false
~~~

Các con số chỉ minh họa; `reviewed_targets` không nhất thiết bằng tổng các bản sao nếu units khác nhau. Trong báo cáo thật, phải nêu rõ **logical assets, target resources và outstanding actions** để tránh cộng trùng.

## 30. Runbook ứng phó sự cố snapshot

### 30.1. Phân loại

| Sự cố | Ví dụ | Mục tiêu |
|---|---|---|
| Overretention | Test snapshot tồn tại sau khi purpose hết | Review và cleanup đúng scope |
| Unexpected sensitive copy | Production dump xuất hiện trong QA bucket | Restrict, identify lineage/recipients |
| Data exposure | CI artifact public chứa khách/credential | Contain, đánh giá thực tế và response |
| Wrong-target delete | Xóa snapshot của tenant khác | Stop worker, assess impact, recovery |
| Restore failure | Cleanup phá restore chain | Recovery/DR incident response |
| Data resurrection | Restore/replay đem về dữ liệu đã xóa | Quarantine, reapply deletion |
| Vendor pending | CI SaaS không xác nhận purge | Escalation/contract review |
| KMS mistake | Key bị disable/destroy ảnh hưởng data khác | Key/DR incident management |

### 30.2. Phát hiện bản sao production ở nơi không được phép

~~~text
detect unexpected snapshot/copy
  -> isolate or revoke unauthorized access
  -> identify source, owner, scope, classification
  -> determine whether access/exfiltration actually occurred
  -> preserve minimal incident evidence if required
  -> review retention/hold and deletion eligibility
  -> enumerate known derivatives and recipients
  -> execute authorized cleanup/restrictions
  -> verify and monitor re-creation/restore paths
  -> update tests, data map and prevention policy
~~~

Không biến incident response thành **xóa chứng cứ** đang có nghĩa vụ giữ. Đồng thời không để raw data không kiểm soát trong ticket/Slack/CI logs chỉ vì có case điều tra.

### 30.3. Xóa nhầm snapshot vẫn cần tuân deletion hiện hành

Nếu phải restore vì cleanup nhầm, restore vào vùng hạn quyền, kiểm tra snapshot có chứa records đã xóa hợp lệ không, áp ledger/ACL/labels trước cutover. Không tạo recovery copy mới mà không có owner/retention.

### 30.4. Không coi mọi unexpected snapshot là confirmed breach

Một snapshot bị tạo sai policy chưa tự chứng minh attacker đã đọc nó. Đánh giá quyền, access logs, sharing, actual exposure, copies và timeline. Nhưng nếu snapshot chứa credentials nhạy cảm đã được chia sẻ, phải xử lý khẩn cấp theo độ rủi ro, không chờ mọi bằng chứng hoàn hảo mới containment.

### 30.5. Khắc phục nguyên nhân gốc

- Tại sao test cần production data?
- Ai bật auto snapshot hoặc giữ image cũ?
- Tại sao thiếu owner/purpose/TTL/hold?
- Vì sao CI capture raw screenshots/logs?
- Tại sao snapshots được share cross-account?
- Vì sao resource cleanup không nhìn thấy backend volume?
- Vì sao restore gate không áp deletion ledger?
- Policy/automation/tests nào cần sửa để tránh lặp lại?


## 31. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Xem tất cả snapshots hơn 30 ngày là rác | Xóa nhầm DR/rollback/evidence | Purpose, retention, hold và owner review |
| Snapshot ở test nên không nhạy cảm | Production PII/secrets vẫn còn | Classification theo source/content |
| Có encryption nên được giữ vô hạn | Data overretention | Lifecycle và purpose |
| Delete snapshot = xóa restored DB | Active data copy còn | Copy inventory/derivative cleanup |
| Xóa container là xóa named volume | Local DB state tồn tại | Volume lifecycle riêng |
| Docker build rồi xóa file secret trong RUN sau | Older image layer vẫn chứa | Không copy secret vào build context |
| Delete Kubernetes namespace là xóa mọi snapshot | PV/CSI backend giữ lại | Reconcile VolumeSnapshotContent/provider |
| CI artifact biến mất khỏi UI là xóa vật lý | Runner/provider caches còn | Scoped evidence và retention |
| Xóa screenshot mới, quên Git history | Committed snapshots còn | Repo/remote copy review |
| Xóa CSV, quên notebook output | Data được serialize trong notebook | Checkpoints/figures/output cleanup |
| Mask email là anonymous | Linkable ID/rare records còn | Risk assessment và synthetic fixtures |
| Dùng production snapshot để test dễ hơn | Sao dữ liệu vượt mục đích | Synthetic/remote restricted debugging |
| Dùng wildcard cleanup toàn bucket | Cross-tenant data loss | Explicit approved manifests/versions |
| Không kiểm tra legal hold | Phá chứng cứ | Hold revalidation trước delete |
| Không kiểm tra backup chain | Phá recovery | Dependency/DR review |
| Xóa primary snapshot, quên replica | Bản sao còn | Region/version reconciliation |
| Chuyển sang archive = đã xóa | Data còn lưu | Retention/expiry và purpose |
| Disable key = crypto-erasure hoàn tất | Key có thể khôi phục | Key state + copies review |
| Destroy shared encryption key | Mất dữ liệu hợp lệ khác | Key-to-data mapping |
| Dùng root/admin role dọn tiện hơn | Blast radius rất lớn | Least privilege và target scope |
| Bật TTL không xét ngoại lệ | Xóa snapshot đang hold | Policy-aware lifecycle |
| Không dừng snapshot cron | Dữ liệu tự tạo lại | Stop producers/monitor |
| Không có restore gate | Đã xóa lại xuất hiện | Deletion ledger applied before serving |
| Rely on HTTP/API 202 as success | Async chưa hoàn thành | Poll/reconcile |
| Retry bằng operation mới không kiểm tra | Duplicate action/side effects | Stable IDs, idempotency |
| Log raw snapshot filenames và contents | Audit chứa PII | Protected opaque metadata |
| Tạo full backup để chứng minh cleanup | Bản sao nhạy cảm mới | Minimal evidence |
| Unknown copy mặc định không có | Báo hoàn tất sai | Unknown/pending states |
| Bỏ qua bên nhận SaaS | Không dọn hết scope | Recipient register/confirmation |
| Đo số TB đã xóa là thành công | Có thể xóa nhầm | Safety/coverage/verification KPIs |
| Restore toàn snapshot vì cleanup nhầm | Hồi sinh deleted subjects | Restricted restore + current policy |
| Dọn máy nhân viên vượt quyền | Xâm phạm dữ liệu cá nhân | Scoped inventory/device policy |
| Chỉ kiểm thử happy path | Bỏ qua hold/race/wrong tenant | Negative end-to-end tests |

### 31.1. Bài học về “hoàn tất”

Một job dọn snapshot có thể thành công về mặt API nhưng vẫn còn data trong cloned volumes, noncurrent versions, external CI provider hoặc backup retention. **Không đóng case theo cảm tính**: kết quả phải phản ánh đúng scope, danh sách targets, evidence và các ngoại lệ.

## 32. Checklist triển khai Snapshot cleanup

### 32.1. Kiểm kê và tạo snapshot

- [ ] Dataset/source có owner, purpose, classification và retention policy.
- [ ] Snapshot có resource ID/version, environment, account/region và thời điểm tạo.
- [ ] Có approval riêng nếu nguồn từ production hoặc chứa PII/secret.
- [ ] Đã thử synthetic/mock/schema-only thay production snapshot.
- [ ] Scope của snapshot chỉ gồm fields/rows/tenants thực sự cần.
- [ ] Test environment có quyền, encryption, network isolation và egress controls.
- [ ] Không chứa production credentials trong image, heap dump, fixtures và CI artifacts.
- [ ] Snapshot được đăng ký vào catalog/copy registry khi tạo.
- [ ] Có lifecycle/TTL rõ từ purpose và policy, không tự đoán theo tuổi.
- [ ] Có list recipients, shares, downloads, clones và restores đã biết.
- [ ] Snapshot/filenames/tags không lộ raw subject identity nếu không cần.

### 32.2. Đánh giá trước cleanup

- [ ] Purpose còn hay đã đóng được xác nhận từ owner.
- [ ] Retention và legal hold được review theo đúng scope.
- [ ] Có dependency graph của parent, child, clone và restore chain.
- [ ] Có đánh giá DR, migration rollback window và incident evidence.
- [ ] Xác định đúng target ID/version/tenant/environment, không wildcard.
- [ ] Có quyết định riêng cho shared/multi-tenant snapshots.
- [ ] Có approved deletion manifest và authority phù hợp.
- [ ] Có dry-run target list/size/count không chứa raw PII.
- [ ] Đã dừng hoặc sửa schedules/snapshot creators không còn purpose.
- [ ] Có plan chống recreate/restore data ngoài policy.
- [ ] Worker chỉ có least-privilege permissions.
- [ ] Revalidate holds, versions và owner ngay trước irreversible delete.

### 32.3. Xử lý bản sao theo công nghệ

- [ ] Database snapshot và PITR/automated backups có policies riêng.
- [ ] Restored QA DB/clone có disposition riêng; không dựa vào source deletion.
- [ ] Local dumps và imported DB volumes được kiểm kê trong phạm vi có quyền.
- [ ] Docker volumes, images/layers và container logs có lifecycle.
- [ ] Kubernetes PVC/PV/VolumeSnapshots/VolumeSnapshotContent/backend snapshots được đối soát.
- [ ] VM images, disks, incremental chains và cross-account shares được review.
- [ ] CI artifacts, runner caches, screenshots, HAR và test reports được kiểm soát.
- [ ] Git history, IDE local history, notebook checkpoints được xem xét khi liên quan.
- [ ] Browser/mobile emulator sessions và snapshots được dọn theo policy.
- [ ] Object storage current/noncurrent versions, locks và replicas được kiểm tra.
- [ ] AI/ML feature, training/evaluation, RAG/vector snapshots có lineage/retention.
- [ ] External recipients và SaaS copies có request/confirmation hoặc pending state.
- [ ] Không hủy shared encryption key để xóa một dataset nhỏ.
- [ ] Không báo physical erasure nếu backend chỉ xác nhận logical deletion.

### 32.4. Kiểm chứng và vận hành

- [ ] Delete API asynchronous được poll/reconcile.
- [ ] Retry idempotent, có stable operation ID, expected version và rate limits.
- [ ] Unknown outcomes không được xem là success.
- [ ] Evidence metadata-only, không dump snapshot contents hay secrets.
- [ ] Có trạng thái per-target: verified, pending, retained, exception, unknown.
- [ ] Có restore gate áp current deletion ledger, tenant ACLs và classification.
- [ ] Test snapshot restore không hồi sinh records đã xóa trước khi serving.
- [ ] Test không xóa nhầm DR/hold/shared tenant resources.
- [ ] Test Docker/Kubernetes/backend snapshot còn sau xóa logical objects.
- [ ] Test object versions/replicas, CI vendor và notebook outputs.
- [ ] Test API timeout, approval stale, hold change và parallel workers.
- [ ] Audit/case có owner, status và review trigger cho pending targets.
- [ ] Có metrics: eligible, deleted active, verified, copies pending, exceptions.
- [ ] Có runbook cho data exposure, wrong-target deletion và recovery.
- [ ] Khi source, recipient, storage driver, backup policy hoặc CI tool đổi, cleanup policy được review lại.
- [ ] Không thực thi cleanup trên file ngoài cặp mục tiêu được giao/được phê duyệt.

## 33. Tổng kết: Snapshot cleanup là quản trị vòng đời bản sao

Một bản chụp dev/test có thể là một file, DB image, volume, CI artifact, notebook checkpoint hoặc storage snapshot; **tên gọi giống nhau không làm cho cơ chế xóa và nghĩa vụ lưu giữ giống nhau**. Cần bắt đầu từ câu hỏi: **snapshot được tạo vì mục đích gì, dữ liệu nào thật sự cần, ai có quyền dùng, ai đã nhận và khi nào nhu cầu kết thúc?**

~~~text
Purpose and classification
  -> synthetic/minimized snapshot creation
  -> inventory of snapshot IDs, versions and copies
  -> active use / retention / hold / recovery review
  -> approved scoped deletion manifest
  -> stop re-creation jobs and disable unnecessary shares
  -> delete eligible active snapshots and derivatives
  -> reconcile versions, clones, volumes, backups and recipients
  -> apply deletion and access gates on restores
  -> per-target evidence and honest case status
~~~

**Điểm cần ghi nhớ:** *Snapshot cleanup* không chỉ là xóa những file cũ để giải phóng dung lượng. Nó là cách **giảm dữ liệu nhạy cảm bị lưu giữ ngoài mục đích trong toàn bộ development/testing lifecycle**, đồng thời bảo vệ snapshots còn nghĩa vụ, tránh xóa nhầm phụ thuộc và ngăn bản phục hồi làm dữ liệu đã xóa xuất hiện trở lại. Một kết quả đáng tin phải nói rõ **đã xóa ở đâu, đang giữ ở đâu vì lý do nào và bản sao nào còn cần đối soát**, thay vì khẳng định “xóa sạch mọi nơi” khi không có bằng chứng.










