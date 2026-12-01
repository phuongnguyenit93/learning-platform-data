# Sao lưu và phục hồi cấu hình, metadata, quyền và trạng thái thực thi

Một thay đổi policy sai được phát hành cho toàn bộ Internal Developer Platform (IDP), khiến một số team mất quyền tạo service và một số service bị gán nhầm owner. Cùng lúc đó, một thao tác quản trị xóa nhầm template registry và workflow database được khôi phục từ snapshot cũ. Portal vẫn chạy, Kubernetes workloads hiện tại vẫn phục vụ, nhưng nền tảng không còn đủ thông tin để biết service nào thuộc team nào, workflow nào đã cấp resource và policy version nào đã được áp dụng. Nếu chỉ restore database mà bỏ qua cấu hình, quyền, key mã hóa, template và audit, IDP có thể khởi động nhưng không thể vận hành an toàn.

IDP lưu nhiều loại dữ liệu điều khiển có quan hệ với nhau. Configuration mô tả cách nền tảng hoạt động; metadata mô tả service, owner, dependency và resource; permission/policy quyết định ai được phép làm gì; execution state ghi nhận những thay đổi đã bắt đầu, đang chạy hoặc đã hoàn tất. Các dữ liệu này cần được backup và phục hồi theo một kế hoạch nhất quán. Một catalog record không có owner mapping, một workflow record không có provider resource reference, hoặc một encrypted backup không còn key giải mã đều có thể khiến quá trình phục hồi thất bại.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Service catalog, templates, policy bundles, role bindings, approval records, workflow checkpoints, provider references và audit history là tài sản điều khiển quan trọng. Bài học này trình bày cách phân loại dữ liệu, xác định backup scope, tạo recovery point, bảo vệ backup, phục hồi cấu hình/metadata/quyền/trạng thái thực thi, xử lý consistency và dependency ordering, kiểm tra tính toàn vẹn, tổ chức restore drills và đo khả năng khôi phục.

Các chu kỳ backup, retention, RPO/RTO và cấu hình trong bài là ví dụ thiết kế, không phải ngưỡng mặc định. Hãy chọn theo mức criticality, tốc độ thay đổi, khả năng tái tạo, yêu cầu compliance, provider capabilities và chi phí. Backup chỉ có giá trị khi có thể giải mã, restore, kiểm tra quan hệ dữ liệu và đưa ứng dụng về trạng thái hoạt động đúng.

## 1. Vì sao IDP cần backup nhiều hơn database

Một IDP có thể dùng nhiều datastore và control services:
- Git hoặc configuration repository.
- Service catalog database và search projections.
- Template/artifact registry.
- Policy engine và role/permission store.
- Identity provider integration metadata.
- Approval/change records.
- Workflow orchestration database.
- Queue, outbox/inbox và execution history.
- Resource inventory/provider mappings.
- Secret manager/KMS metadata.
- Audit log và operational configuration.
- Deployment manifests, controller settings và scheduler definitions.

Mỗi nguồn có lifecycle, retention và consistency semantics khác nhau. Backup riêng từng database không bảo đảm các tham chiếu giữa chúng vẫn đúng.

### 1.1. Các lớp dữ liệu cần bảo vệ

| Data class | Ví dụ | Mất dữ liệu có thể gây | Cách khôi phục |
|---|---|---|---|
| Platform configuration | Feature flags, endpoint, quota, routing | Control services chạy sai | Versioned source + backup |
| Service metadata | Service ID, owner, lifecycle, dependencies | Mất ownership và catalog relationships | DB/PITR + event history |
| Resource metadata | Provider IDs, region, tags, bindings | Không đối soát được tài nguyên | Inventory backup + provider discovery |
| Templates/artifacts | Golden path, scaffolding, image references | Không tái tạo được service theo chuẩn | Immutable versioned artifact |
| Policy/RBAC | Roles, bindings, policy bundle, exceptions | Sai quyền hoặc không thể thao tác | Signed version + access-controlled backup |
| Approval records | Actor, decision, scope, policy version | Mất evidence về thay đổi được duyệt | Durable audit/approval store |
| Execution state | Workflow steps, attempts, checkpoints | Retry sai hoặc bỏ sót side effect | Transactional state backup + reconciliation |
| Secrets/keys | Key metadata, references, rotation state | Không giải mã backup hoặc cấp credential | KMS recovery/escrow procedure |
| Audit history | Actor, action, before/after, timestamp | Mất khả năng điều tra | Immutable/isolated archive |
| Derived projections | Search index, dashboard views | UI stale hoặc không truy vấn được | Rebuild from authoritative sources |

### 1.2. Backup không phải một file duy nhất

Một recovery point cho IDP có thể gồm:
- Database snapshot và transaction logs.
- Git commit/tag và release manifest.
- Object storage version IDs.
- Policy/template bundle digest.
- Role bindings và ownership mapping.
- Workflow state plus queue/outbox checkpoints.
- KMS key references và recovery metadata.
- Audit sequence watermark.
- Schema/application versions.

Hãy quản lý chúng như một **recovery set** có manifest và timestamp. Không thể gọi một snapshot database là “IDP backup” nếu những dependency quan trọng khác không nằm trong scope.

## 2. Phân biệt source of truth, configuration và projection

Trước khi thiết kế backup, cần xác định dữ liệu nào là authority.

| Dữ liệu | Source of truth có thể là | Projection/consumer |
|---|---|---|
| Platform configuration | GitOps repository/config registry | Runtime config cache |
| Template definition | Immutable template repository/registry | Portal template catalog |
| Policy bundle | Signed policy repository | Local policy cache |
| Role assignment | IAM/authorization store | Token claims/cache |
| Service ownership | Service catalog primary DB | Search index/portal view |
| Resource inventory | Catalog + provider actual state | Cost/observability projection |
| Workflow state | Workflow database | Status API projection |
| Queue messages | Durable broker hoặc transactional outbox tùy contract | Worker consumer |
| Audit | Append-only audit store | Search/reporting index |

Một projection có thể được rebuild từ source of truth, nhưng chỉ khi source, schema, event history và transformation version còn đầy đủ.

### 2.1. Configuration-as-code

Configuration-as-code giúp:
- Version history và review.
- Pull request approval.
- Reproducible promotion giữa environment.
- Rollback về commit đã biết.
- Diff và audit thay đổi.
- Automated validation.

Tuy nhiên, Git repository không tự backup mọi thứ. Cần bảo vệ repository access, branch protection, signing keys, release artifacts, external secrets và metadata liên kết với runtime deployment.

### 2.2. Runtime configuration khác desired configuration

Một commit có thể đã merge nhưng chưa được tất cả control service áp dụng. Lưu:
- Desired config version.
- Validated version.
- Approved version.
- Released version.
- Applied version theo service/region.
- Last successful reconcile.
- Rollback target.

Khi restore, không chỉ lấy commit mới nhất; cần biết version nào đã được áp dụng ở thời điểm incident.

## 3. Thiết kế backup inventory và ownership

Mỗi dataset cần có một record trong backup catalog.

~~~yaml
backupInventory:
  dataset: service-catalog-primary
  owner: team-developer-platform
  sourceOfTruth: postgres/catalog-db
  classification: internal-critical
  backupMethod: snapshot-plus-wal
  frequency: hourly
  retention: 35d
  immutableCopy: true
  crossAccountCopy: true
  encryptionKeyRef: kms://recovery/catalog
  targetRpoMinutes: 5
  targetRtoMinutes: 30
  restoreRunbook: runbook://idp/catalog-restore
  validation: schema-integrity-and-reference-check
~~~

Đây là pseudo-schema. Backup catalog cần được validate tự động; owner hoặc runbook bị thiếu phải tạo finding trước production.

### 3.1. Các trường inventory bắt buộc

- Dataset/service identifier.
- Owner team và escalation.
- Source of truth.
- Data classification.
- Backup method và schedule.
- Retention/legal hold.
- Encryption key reference.
- Immutability/access boundary.
- Recovery region/account.
- RPO/RTO target.
- Restore dependency/order.
- Schema/version compatibility.
- Last successful backup/restore test.
- Integrity validation.
- Runbook reference.

### 3.2. Backup coverage

Tính coverage theo criticality:
- Critical datasets có backup và restore test.
- Datasets có key recovery path.
- Datasets có cross-account/region copy.
- Datasets có owner/runbook.
- Datasets có retention đúng policy.
- Datasets có consistency relationship được ghi nhận.

Không tính backup job thành công là coverage đầy đủ nếu restore test chưa chạy hoặc key không thể truy cập.

## 4. Xác định RPO, RTO và retention theo data class

**Recovery Point Objective (RPO)** là lượng dữ liệu tối đa chấp nhận mất; **Recovery Time Objective (RTO)** là thời gian mục tiêu để khôi phục capability. Retention xác định thời gian có thể truy xuất recovery point.

| Dataset | RPO minh họa | RTO minh họa | Retention minh họa | Lý do |
|---|---:|---:|---:|---|
| Platform config/release manifest | Theo commit/release | 30 phút | 1 năm hoặc theo policy | Cần biết chính xác version đã áp dụng |
| Service catalog metadata | 5 phút | 30 phút | 90 ngày PITR + archive | Owner/dependency/resource mapping |
| Role bindings/authorization | 5 phút | 30 phút | Theo audit/security policy | Quyền sai có thể gây rủi ro lớn |
| Policy bundles | Theo từng release | 15 phút | Tất cả approved versions | Rollback/reproduce decisions |
| Templates/artifacts | Không mất version đã phát hành | 1 giờ | Theo lifecycle/retention | Reproducibility |
| Workflow execution state | 0–1 phút hoặc durable commit | 15–30 phút | Theo workflow/audit lifecycle | Tránh lặp side effect |
| Queue/outbox/inbox | Theo durable ack contract | Theo workflow deadline | Theo replay horizon | Không mất hoặc nhân đôi work |
| Audit records | Theo compliance contract | Theo incident requirement | Theo legal retention | Điều tra và accountability |
| KMS/secret metadata | Theo KMS recovery contract | Theo security tier | Theo key lifecycle | Giải mã và rotate an toàn |
| Search projection | Có thể rebuild | 2 giờ | Có thể không cần snapshot dài | Derived data |

Các giá trị là ví dụ. RPO=0 cần định nghĩa commit/ack durability, replication và failure scope; không chỉ ghi “zero data loss” trong tài liệu. Retention phải xét legal hold, privacy deletion, data minimization và chi phí.

### 4.1. RPO không đồng nghĩa backup frequency

Nếu snapshot mỗi giờ nhưng WAL archive mỗi phút, PITR có thể đạt RPO thấp hơn snapshot interval. Nếu transaction logs không được archive liên tục hoặc bị đứt chain, RPO thực tế có thể lớn hơn nhiều.

### 4.2. RTO là toàn bộ restore path

\[
T_{\text{restore}} =
T_{\text{detect}} +
T_{\text{select}} +
T_{\text{access}} +
T_{\text{restore}} +
T_{\text{validate}} +
T_{\text{reconcile}} +
T_{\text{enable}}
\]

Bao gồm thời gian lấy quyền recovery, giải mã, restore, schema migration, kiểm tra tham chiếu, khôi phục identity, chạy reconciliation và mở traffic. Đo bằng drill thay vì ước lượng từ thời gian tạo snapshot.

## 5. Backup method theo loại dữ liệu

| Method | Phù hợp | Giới hạn |
|---|---|---|
| Git commit/tag | Config, policy, template definitions | Không chứa runtime DB state hoặc external secrets |
| Database snapshot | Catalog, workflow, IAM metadata | Chỉ là point-in-time; cần log chain cho PITR |
| WAL/binlog archive | Database point-in-time recovery | Phụ thuộc continuity và base backup |
| Object versioning | Artifacts, manifests, exports | Versioning không chống mọi kiểu xóa nếu quyền quản trị chung |
| Immutable/WORM archive | Audit, compliance, backup copies | Cần lifecycle/legal hold rõ |
| API export | SaaS configuration/role assignments | Export có thể thiếu hidden/system metadata |
| Provider inventory snapshot | Resource references and observed state | Không thay thế provider actual state |
| Event log archive | Approval/audit/workflow events | Schema evolution và replay semantics |
| Secret/KMS recovery | Key metadata and encrypted material | Cần key custody và restore authority |

### 5.1. Export qua API cần kiểm chứng completeness

Với SaaS provider hoặc identity system, export API có thể không bao gồm:
- System-managed roles.
- Nested groups/indirect membership.
- Conditional access rules.
- Service principals/credentials.
- Webhooks/integration settings.
- Audit sequence metadata.
- Provider-specific immutable IDs.

So sánh export với API inventory và thực hiện restore vào sandbox. Không giả định export JSON là bản sao đầy đủ.

### 5.2. Không backup secret plaintext tùy tiện

Secrets có thể được backup dưới dạng encrypted payload hoặc được phục hồi từ secret manager/KMS theo quy trình được kiểm soát. Cần phân biệt:
- Secret value.
- Secret metadata/version.
- Key encryption key.
- Key-encryption-key recovery.
- Reference/rotation state.
- Access policy và audit.

Nếu chỉ backup ciphertext nhưng mất key, dữ liệu không thể phục hồi. Nếu backup key cùng production credentials trong một account có quyền giống nhau, attacker có thể lấy cả hai.

## 6. Consistency group: backup các dữ liệu có quan hệ cùng nhau

Một service catalog record có thể tham chiếu owner group, template version, policy decision và workflow ID. Restore các nguồn này ở các thời điểm khác nhau có thể tạo tham chiếu không hợp lệ.

### 6.1. Consistency group

Một recovery set có thể nhóm:
- Catalog DB + event/outbox watermark.
- Workflow DB + execution history + inbox/dedup records.
- Queue offsets + outbox/inbox state.
- Config commit + release manifest + applied-version inventory.
- Policy bundle + signature + approval record.
- IAM role bindings + group membership snapshot + identity mapping.
- Secret metadata + KMS key references + rotation version.
- Resource ledger + provider inventory snapshot + catalog references.
- Audit stream + sequence/checkpoint metadata.

### 6.2. Cách tạo consistency point

Tùy hệ thống:
- Database transaction-consistent snapshot.
- Quiesce writes trong một khoảng ngắn.
- Record high-watermark/sequence number.
- Capture queue offsets và consumer checkpoints.
- Ghi manifest các component versions.
- Dùng distributed snapshot protocol nếu thật sự cần.
- Lưu timestamp và clock assumptions.

Không phải lúc nào cũng cần dừng toàn bộ IDP. Có thể dùng logical watermark và event sourcing để đối soát. Nhưng phải xác định consistency guarantee thay vì gọi nhiều backup gần thời điểm nhau là atomic.

### 6.3. Recovery manifest

~~~yaml
recoverySet:
  id: idp-control-2026-12-01T1000Z
  capturedAt: "2026-12-01T10:00:00Z"
  components:
    configCommit: "git-sha-abc123"
    releaseManifest: "release-2026.12.01.4"
    catalogSnapshot: "catalog-snap-8821"
    catalogEventWatermark: 918201
    workflowSnapshot: "workflow-snap-7731"
    workflowEventWatermark: 551204
    queueOffsets:
      provisioning: 781100
      deployment: 330912
    policyBundle: "policy-v42"
    policySignature: "sha256:..."
    iamSnapshot: "iam-export-209"
    templateRegistry: "template-index-2026.12.01"
    resourceInventory: "provider-inventory-1000"
    auditWatermark: 992010
    keyRecoverySet: "kms-recovery-18"
~~~

Manifest là bản mô tả recovery point, không phải secret bundle. Không đưa key material, token hoặc private key vào manifest.

## 7. Backup configuration và release history

Configuration của IDP có thể gồm:
- API endpoint, routing và provider adapter settings.
- Feature flags và capability gates.
- Quota/rate limits/concurrency.
- Queue topics, retention và consumer configuration.
- Scheduler definitions.
- Worker pool sizes.
- SLO/alert policies.
- Network/DNS/TLS configuration.
- Environment and region mappings.
- Schema and migration versions.

### 7.1. Version hóa và promotion

Dùng một chuỗi rõ:
1. Draft.
2. Validated.
3. Reviewed/approved.
4. Released.
5. Applied.
6. Verified.

Mỗi release nên có:
- Immutable commit/artifact digest.
- Author/reviewer/approver.
- Change ticket.
- Environment/region scope.
- Policy validation result.
- Rollout status.
- Rollback target.
- Applied version evidence.

### 7.2. Backup config và runtime state cùng nhau

Nếu config version 42 được áp dụng cùng workflow schema version 8, nhưng restore config version 39 với schema version 7, có thể gây incompatibility. Recovery manifest cần nêu compatibility matrix và migration/rollback path.

### 7.3. Rollback khác restore

Rollback là quay về một version config/release đã biết; restore là khôi phục dữ liệu từ recovery point. Rollback config không tự khôi phục catalog/approval/workflow data đã bị thay đổi. Restore database không tự chọn config version phù hợp.

## 8. Backup service catalog và metadata relationships

Service catalog chứa nhiều hơn tên service:
- Stable service ID.
- Owner/team/group mapping.
- Lifecycle/environment.
- Repository and artifact references.
- Runtime/deployment locations.
- Dependencies and consumers.
- Resource inventory.
- SLO/on-call metadata.
- Compliance classification.
- Links to workflow/change records.

### 8.1. Referential integrity

Restore cần xác minh:
- Mỗi service có owner hợp lệ hoặc trạng thái owner-missing rõ.
- Dependency references trỏ tới service ID hợp lệ.
- Resource mapping không trỏ tới provider resource sai tenant/region.
- Repository/artifact references còn tồn tại hoặc được đánh dấu unavailable.
- Lifecycle state phù hợp với execution state.
- SLO/on-call metadata có owner.
- Deleted/retired records giữ tombstone theo policy.

### 8.2. Stable IDs và tombstones

Không tái sử dụng service ID sau restore hoặc import. Tombstone giúp phân biệt:
- Resource/service chưa từng tồn tại.
- Đã retired/deleted hợp lệ.
- Bị mất record do restore point cũ.
- Đang chờ reconciliation.

Nếu chỉ restore snapshot cũ, những record được tạo sau snapshot có thể biến mất. Event log hoặc provider inventory cần giúp phát hiện chúng và phục hồi theo policy.

### 8.3. Rebuild search projection

Search index thường là derived data:
1. Restore primary catalog.
2. Verify schema and referential integrity.
3. Chọn event watermark.
4. Rebuild index từ source of truth.
5. Apply events sau watermark theo thứ tự.
6. Kiểm tra document count, tenant scope và freshness.
7. Chuyển traffic sau validation.

Không dùng search index cũ để ghi ngược vào primary DB nếu chưa chứng minh đó là authoritative source.

## 9. Backup templates, artifacts và golden paths

Template có thể tạo ra repository, pipeline, manifests và resource defaults. Mất version đã phát hành làm giảm khả năng tái tạo service.

Bảo vệ:
- Template source repository.
- Immutable release tags.
- Rendered artifact digests.
- Dependency lockfiles.
- Container/build artifacts nếu cần reproducibility.
- Schema/version của template inputs.
- Validation/test results.
- Deprecation and compatibility metadata.
- Signing keys/certificate references.

### 9.1. Không chỉ backup template source

Một template release có thể phụ thuộc vào remote actions, generator image, package versions hoặc policy bundle. Recovery set nên lưu:
- Exact template commit.
- Generator/tool version.
- Dependency versions.
- Output manifest.
- Artifact digest.
- Policy version used at creation.
- Required secret references (không phải secret value).

### 9.2. Reproducibility

Một service đã tạo cần biết template version nào đã dùng. Không tự động regenerate service cũ từ template “latest” khi restore; điều đó có thể thay đổi cấu hình ngoài ý muốn. Giữ immutable provenance.

## 10. Backup policy, role bindings và quyền truy cập

Permission data là dữ liệu critical. Restore sai có thể mở quyền quá mức hoặc khóa đội vận hành khỏi recovery.

### 10.1. Các loại quyền cần bảo vệ

- User/group/service principal identity mapping.
- Role definitions.
- Role bindings và scope.
- Tenant/team ownership.
- Resource-level permissions.
- Policy bundles/constraints.
- Exceptions/waivers và expiry.
- Approval rules.
- Break-glass identities.
- Service-to-service credentials metadata.
- Revocation/disable state.

### 10.2. Phân biệt desired access và effective access

Desired role binding trong repository không nhất thiết là quyền đang có hiệu lực. Effective access có thể phụ thuộc:
- Group membership.
- Nested group resolution.
- Identity provider claims.
- Conditional access.
- Token/session expiry.
- Resource policy.
- Emergency deny/revocation.

Recovery phải kiểm tra cả source config và effective access bằng test identity/scoped canary.

### 10.3. Restore quyền theo least privilege

Không restore mọi binding ngay lập tức. Một thứ tự an toàn:
1. Khôi phục emergency recovery identities.
2. Khôi phục security/admin owners có approval.
3. Khôi phục platform service identities tối thiểu cần thiết.
4. Khôi phục tenant/team ownership.
5. Khôi phục application/service roles.
6. Khôi phục delegated roles và temporary grants.
7. Reapply exceptions/waivers sau validation.
8. Revoke stale/expired grants.
9. Verify effective access và audit.

Nếu restore permission snapshot cũ, các grant bị revoke sau snapshot có thể xuất hiện lại. Cần merge với revocation events/tombstones sau recovery point.

### 10.4. Deny/revocation precedence

Trong một số security model, deny/revocation cần có precedence cao hơn allow snapshot. Lưu revocation watermark hoặc event stream để tránh restore một quyền đã bị thu hồi. Khi không xác minh được revocation state, giữ action nhạy cảm ở fail-safe mode.

## 11. Backup approval và change history

Approval không chỉ là một cột boolean. Cần giữ:
- Requester/actor identity.
- Reviewer/approver identity.
- Decision và timestamp.
- Scope/resource/environment.
- Policy version.
- Change diff/hash.
- Expiry/conditions.
- Evidence và ticket reference.
- Revocation/supersession events.

Khi restore một change record, không được tự động coi approval cũ là phê duyệt cho config mới. Approval phải gắn với exact payload/version và scope.

### 11.1. Approval replay

- Giữ decision history.
- Không tái sử dụng approval cho payload khác.
- Xác minh approver còn hợp lệ tại thời điểm action.
- Kiểm tra approval đã bị revoke/supersede chưa.
- Re-evaluate policy nếu recovery làm thay đổi context.
- Audit mọi quyết định manual trong quá trình restore.

## 12. Backup execution state và workflow checkpoints

Execution state thường là dữ liệu khó phục hồi nhất vì nó liên kết với external side effects.

Một workflow record nên giữ:
- Workflow/request ID.
- Step graph/version.
- Current state/step.
- Desired input digest.
- Idempotency key reference.
- Attempt history.
- Provider operation/resource IDs.
- Checkpoint and state version.
- Started/completed timestamps.
- Deadline/expiry.
- Retry budget.
- Approval references.
- Outbox/inbox IDs.
- Last verified evidence.
- Compensation state.
- Owner/tenant/environment.

### 12.1. Snapshot execution state

Backup execution state cần consistency với:
- Queue offsets và messages.
- Outbox/inbox/dedup records.
- Resource ledger.
- Provider operation references.
- Worker schema/version.
- Policy/config version đã dùng.

Nếu workflow DB được restore về trước side effect, không khởi động worker ngay. Reconcile provider state và event history trước.

### 12.2. Event sourcing và snapshot

Nếu workflow engine dùng event log:
- Backup event stream và schema registry.
- Giữ event sequence/watermark.
- Backup snapshots kèm aggregate version.
- Test replay với code/schema version tương thích.
- Giữ upcaster/migration logic.
- Không bỏ qua event sau snapshot watermark.

Nếu dùng state machine DB, backup state history/transition audit và checkpoint. Không chỉ export current state nếu cần giải thích side effect.

## 13. Backup queue, outbox, inbox và audit checkpoints

Queue có thể là transport hoặc source of truth tùy kiến trúc. Xác định rõ:
- Message durability/ack semantics.
- Retention/expiry.
- Consumer offsets.
- Outbox delivery state.
- Inbox/dedup state.
- DLQ.
- Ordering/partition keys.
- Schema version.
- Replay authorization.

### 13.1. Queue và workflow state cần được phục hồi cùng logic

Nếu restore queue offset mới hơn workflow DB, worker có thể bỏ qua job mà DB vẫn QUEUED. Nếu restore offset cũ hơn DB, worker có thể nhận lại message đã hoàn tất. Cần reconcile message IDs với workflow state và dedup records.

### 13.2. Audit watermark

Audit stream có thể append liên tục. Recovery manifest cần watermark/sequence và integrity proof. Sau restore, xác định khoảng event có thể bị mất hoặc duplicated; không ghép hai stream bằng timestamp đơn thuần nếu clock skew hoặc ordering khác nhau.

## 14. Backup secrets, certificates và encryption keys

Đây là nhóm có rủi ro cao vì backup không thể sử dụng nếu mất key, nhưng key recovery cũng có thể mở quyền truy cập vào nhiều dữ liệu nhạy cảm.

### 14.1. Phân biệt key material và key metadata

- Key material/managed key.
- Key ID/version.
- Key policy and grants.
- Rotation state.
- Recovery/escrow procedure.
- HSM/KMS configuration.
- Certificate chain/trust anchors.
- Secret references/version/lease metadata.

Không export key material nếu KMS/HSM có cơ chế recovery an toàn được tổ chức phê duyệt. Nếu cần escrow, tách custody và yêu cầu dual control.

### 14.2. Recovery dependency

Encrypted backup cần key. Key service cần identity/network. Identity recovery có thể cần emergency credentials. Hãy thiết kế vòng phụ thuộc:
- Offline/independent recovery identity.
- Key recovery procedure.
- Dual authorization.
- Break-glass audit.
- Network path tới KMS/HSM.
- Test decrypt sample trong restore drill.

Không lưu break-glass credential trong chính backup mà nó dùng để giải mã.

### 14.3. Secret value và rotation

Có thể không cần restore secret cũ nếu rotation an toàn hơn. Cần biết:
- Secret version nào đã được workload dùng.
- Credential nào còn valid.
- Revocation nào xảy ra sau backup.
- Có thể issue credential mới không.
- Workload rollout cần thời gian bao lâu.
- Audit mapping tới consumer/service.

Sau recovery, cân nhắc rotate credentials nếu incident có khả năng lộ key hoặc restore point không đáng tin.

## 15. Bảo vệ backup khỏi xóa nhầm và compromise

Backup phải nằm ngoài blast radius của production administrator và workload identity.

Các biện pháp:
- Separate account/project/subscription.
- Separate backup operator role.
- Immutable retention/WORM.
- Object lock/legal hold khi phù hợp.
- Cross-region/cross-account copy.
- Encryption với key custody riêng.
- MFA/dual approval cho retention changes.
- Audit mọi restore/delete/export.
- Alert backup policy changes.
- Test backup account isolation.
- Restrict production workload write access.
- Malware/ransomware scanning cho artifacts khi phù hợp.

### 15.1. Immutable không có nghĩa không cần kiểm tra

Immutability bảo vệ khỏi một số thao tác sửa/xóa, nhưng không bảo đảm:
- Backup chứa dữ liệu sạch.
- Backup đầy đủ.
- Key có thể truy cập.
- Schema tương thích.
- Restore path còn hoạt động.
- Backup account không bị mất quyền.
- Retention phù hợp legal/privacy requirements.

Cần restore và validate định kỳ.

### 15.2. Backup deletion và retention controls

Thay đổi retention, object lock hoặc backup vault policy cần:
- Change request.
- Approval độc lập.
- Audit.
- Minimum retention guard.
- Alert khi giảm coverage.
- Legal hold precedence.
- Recovery copy độc lập.

## 16. Cross-account và cross-region recovery copies

Cross-region copy giúp phục hồi khi region chính mất; cross-account giúp cô lập quyền. Hai mục tiêu này bổ sung nhau.

| Pattern | Lợi ích | Cần xác minh |
|---|---|---|
| Same account, multi-AZ | Chịu lỗi zone | Không chống account compromise |
| Cross-region, same account | Chịu lỗi region | Account-level deletion vẫn ảnh hưởng |
| Same region, cross-account | Cô lập quyền | Không chống region outage |
| Cross-region + cross-account | Tách hai failure domains | Key, network, identity và restore access |
| Offline/immutable archive | Chống một số destructive attacks | Retrieval time và key custody |

Không copy backup sang account khác rồi cấp production administrator quyền delete ở cả hai account. Recovery account cần access policy riêng.

## 17. Restore order và dependency graph

Restore các component sai thứ tự có thể làm hỏng permission, replay workflow hoặc khởi động worker trước khi state sẵn sàng.

Một thứ tự tham khảo:
1. Recovery identity, network, DNS/time và KMS/key access.
2. Backup catalog/manifest và integrity verification.
3. Platform configuration cần thiết để khởi động recovery services.
4. IAM/role baseline và emergency access.
5. Policy bundle/signature và approval metadata.
6. Primary catalog/resource metadata.
7. Workflow database/execution state.
8. Queue/outbox/inbox/offset checkpoints.
9. Resource ledger và provider inventory.
10. Templates/artifacts và release manifests.
11. Audit archive/watermarks.
12. Rebuild search/status projections.
13. Start control services in read-only/recovery mode.
14. Reconcile external resources and workflow side effects.
15. Resume workers by cohort.
16. Re-enable write/admission gradually.

~~~mermaid
flowchart TD
    A[Recovery identity and key access] --> B[Backup manifest and integrity]
    B --> C[Config and IAM baseline]
    C --> D[Policy and approval metadata]
    D --> E[Catalog and resource metadata]
    E --> F[Workflow state and queue checkpoints]
    F --> G[Resource ledger and provider inventory]
    G --> H[Rebuild projections]
    H --> I[Read-only control services]
    I --> J[Reconcile external side effects]
    J --> K[Resume workers by cohort]
    K --> L[Gradually enable writes]
~~~

Thứ tự có thể khác theo kiến trúc. Ví dụ workflow DB có thể cần trước catalog projection; policy service cần đủ sớm để bảo vệ restore actions. Hãy xác định dependency graph thực tế và diễn tập.

### 17.1. Restore quyền không quá sớm hoặc quá muộn

Nếu khôi phục application roles trước emergency admin, không ai có thể hoàn tất recovery. Nếu khôi phục tất cả broad admin roles trước khi xác minh policy, blast radius tăng. Bắt đầu bằng recovery identities tối thiểu, sau đó mở rộng có kiểm soát.

### 17.2. Restore workers cuối cùng

Worker có thể tạo/xóa resource. Chỉ resume khi:
- State stores consistent.
- Idempotency/dedup data sẵn sàng.
- Provider credentials hợp lệ.
- Policy/config version đúng.
- Lease/fencing hoạt động.
- Reconciliation đã phân loại unknown outcomes.
- Admission/concurrency limits được cấu hình.

## 18. Quy trình restore có kiểm soát

Một restore runbook nên chia thành phases.

### Phase 1 — Declare and preserve

- Mở incident và chỉ định incident commander.
- Pause destructive automation nếu cần.
- Ghi lại recovery scope và target timestamp.
- Preserve current state/logs để điều tra.
- Xác định người phê duyệt restore.

### Phase 2 — Select recovery point

- Chọn backup set phù hợp RPO.
- Kiểm tra backup age và integrity.
- Xác minh log chain/PITR.
- Xác minh key recovery.
- Kiểm tra component versions/schema compatibility.
- Xác định data loss window.

### Phase 3 — Restore isolated

- Restore vào isolated account/namespace/network.
- Giữ nguyên production hiện tại để đối chiếu khi có thể.
- Kiểm tra schema, counts, constraints, checksums.
- Kiểm tra identity, owner, references và policy.
- Kiểm tra event/queue watermarks.

### Phase 4 — Reconcile

- Compare catalog với provider inventory.
- Compare workflow state với provider operation/resource state.
- Merge revocation/approval events sau recovery point nếu có.
- Phát hiện duplicate/orphan/unknown.
- Tạo recovery cohort và manual review tasks.

### Phase 5 — Cutover and verify

- Fence old writers.
- Enable read-only/status endpoints.
- Resume critical control services.
- Run canary workflow.
- Resume workers by cohort and bounded concurrency.
- Enable write traffic gradually.
- Verify user journeys, audit, security and SLI/SLO.
- Record actual RPO/RTO and residual gaps.

## 19. Validation: backup đã restore được và dữ liệu còn đúng?

Restore thành công về mặt kỹ thuật chưa đủ. Cần validation theo data class.

| Dataset | Validation |
|---|---|
| Configuration | Commit/signature, schema validation, applied-version inventory |
| Catalog | Primary key uniqueness, foreign keys, owner/dependency references |
| Resource metadata | Provider ID/tag/tenant/region matching |
| Templates | Digest/signature, generator version, reproducible render |
| Policy | Signature, version, policy test suite, deny/allow canary |
| IAM/RBAC | Group mapping, role bindings, effective-access tests, revocation check |
| Approvals | Actor, exact payload hash, scope, expiry and supersession |
| Workflow | State transition invariants, checkpoints, provider references |
| Queue | Offset/message consistency, dedup/inbox/outbox, DLQ |
| Secrets/KMS | Decrypt test, key policy, rotation/version status |
| Audit | Sequence continuity, integrity proof, retention |
| Projections | Rebuild count, freshness, tenant isolation and query correctness |

### 19.1. Referential integrity

Các kiểm tra:
- Mọi owner/team reference tồn tại hoặc được đánh dấu unresolved.
- Role binding trỏ tới principal/resource hợp lệ.
- Workflow step tham chiếu đúng template/policy version.
- Resource ledger trỏ tới provider ID đúng tenant/region.
- Approval gắn với exact config hash.
- Outbox event có workflow state tương ứng.
- Audit watermark không bị lùi hoặc duplicate.
- Secret reference trỏ tới version có thể phục hồi.

### 19.2. Effective permission tests

Dùng test identities cho:
- Platform admin recovery.
- Service owner.
- Tenant developer.
- Read-only auditor.
- Automation worker.
- Break-glass identity.

Kiểm tra positive và negative access. Một restore có thể khiến mọi người đều admin hoặc không ai có quyền; cả hai đều là lỗi.

### 19.3. Config drift validation

So sánh:
- Desired config commit.
- Released manifest.
- Runtime applied version.
- Actual feature flags/quotas.
- Provider adapter config.
- Region/tenant overrides.
- Policy version.

Không overwrite runtime config chỉ vì repository khác. Phân loại drift, xác định authority và apply theo change control.

## 20. Backup monitoring và alerting

Theo dõi:
- Last successful backup timestamp.
- Backup age so với RPO.
- Snapshot/WAL chain continuity.
- Cross-account/region copy lag.
- Encryption/decryption validation.
- Immutable retention policy.
- Backup storage capacity.
- Restore test age/result.
- Dataset inventory coverage.
- Missing owner/runbook.
- Key/certificate expiry.
- Audit watermark lag.
- Schema compatibility.

| Alert | Trigger gợi ý | Owner |
|---|---|---|
| Backup stale | Age vượt RPO budget | Dataset owner |
| Backup job failed | Job failure hoặc retry exhausted | Backup platform |
| WAL/log gap | Archive chain bị đứt | Database owner |
| Cross-region copy lag | Replication vượt RPO | DR owner |
| Key recovery failure | Không decrypt được sample | Security/KMS owner |
| Immutable policy changed | Retention/lock bị giảm | Security/backup owner |
| Restore drill failed | Integrity hoặc RTO không đạt | Dataset owner |
| IAM export incomplete | Missing roles/groups/service principals | Identity owner |
| Catalog reference drift | Owner/dependency/resource references invalid | Catalog owner |
| Workflow checkpoint mismatch | Queue/state/provider không khớp | Workflow owner |
| Audit watermark gap | Sequence discontinuity | Audit/security owner |
| Backup coverage gap | Critical dataset thiếu owner/backup | Platform governance |

Không page mỗi backup retry nếu job vẫn hoàn thành trong RPO. Page khi recovery objective có nguy cơ bị vi phạm hoặc restore path không còn đáng tin.

### 20.1. SLI cho backup và restore

Có thể định nghĩa một số chỉ số vận hành:

\[
\text{Backup coverage} =
\frac{\text{Critical datasets có backup hợp lệ và restore test đạt}}
{\text{Tổng critical datasets trong inventory}}
\]

\[
\text{Restore success rate} =
\frac{\text{Restore drills đạt integrity và application validation}}
{\text{Tổng restore drills đã thực hiện}}
\]

Ngoài tỷ lệ thành công, theo dõi backup age so với RPO, restore duration so với RTO, tỷ lệ consistency groups được khôi phục đầy đủ, số lần decrypt validation thất bại và số critical datasets thiếu owner/runbook. Không tính một dataset là covered chỉ vì snapshot job trả exit code 0; cần backup hợp lệ, key recovery và restore evidence.

### 20.2. No-data và failed validation

Nếu backup monitor hoặc restore evaluator không có dữ liệu, trạng thái phải là UNKNOWN/NO DATA thay vì healthy. Nếu backup mới nhất có checksum nhưng không thể giải mã, nó không đạt backup readiness. Nếu database restore thành công nhưng IAM effective-access test thất bại, consistency group chưa được coi là restored.

## 21. Runbook: khôi phục config và policy

1. Xác định incident scope và config/policy version bị ảnh hưởng.
2. Freeze promotion/apply pipeline cho phạm vi liên quan.
3. Preserve current config, applied-version inventory và audit.
4. Chọn approved release trước thay đổi gây lỗi.
5. Verify commit/artifact digest và signature.
6. Restore repository/registry metadata nếu bị mất.
7. Validate schema, dependencies và policy tests.
8. Khôi phục emergency identities và least-privilege access.
9. Promote config/policy vào staging hoặc canary scope.
10. So sánh desired/applied version.
11. Rollout từng region/service.
12. Verify effective access và user journeys.
13. Mở lại promotion sau approval.
14. Ghi actual recovery time và audit.

Không rollback policy bằng cách copy file cũ mà bỏ qua revocation/deny events mới hơn.

## 22. Runbook: khôi phục catalog, quyền và workflow metadata

1. Chọn recovery set và timestamp.
2. Restore database vào isolated target.
3. Validate schema, keys, foreign references và event watermark.
4. Khôi phục owner/team/group mappings.
5. Khôi phục role bindings theo least privilege.
6. Merge revocation/tombstone events sau snapshot.
7. Restore workflow state, attempts, checkpoints và approval references.
8. Restore resource ledger và provider mappings.
9. Compare provider inventory với restored records.
10. Phân loại missing/duplicate/orphan/unknown.
11. Rebuild search/status projections.
12. Chạy effective permission và workflow canary.
13. Resume workers theo cohort.
14. Mở write traffic và theo dõi drift.
15. Ghi audit, RPO/RTO và unresolved findings.

## 23. Runbook: phục hồi execution state và queue checkpoints

- Pause affected consumers.
- Preserve current offsets, outbox/inbox và DLQ.
- Chọn consistent recovery point cho workflow DB và queue.
- Kiểm tra schema/event compatibility.
- Restore execution state và dedup history.
- Reconcile provider side effects.
- Loại message already-applied/expired/superseded.
- Chạy canary replay.
- Ramp consumer concurrency theo quota.
- Verify terminal states và resource ledger.
- Giữ manual review cho unknown outcomes.
- Chỉ đóng recovery khi queue và workflow state consistent.

Không restore execution DB rồi khởi động tất cả worker trước khi reconcile actual provider state.

## 24. Restore drills và kiểm thử

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Config rollback | Release config sai | Restore exact approved version, verify applied state |
| Config repo loss | Git/config registry unavailable | Restore mirror/export and signing metadata |
| Catalog PITR | Xóa nhầm owner/service record | Restore point, recover later events, references valid |
| IAM restore | Role/group mapping mất | Least-privilege access phục hồi |
| Revocation after snapshot | Grant bị revoke sau recovery point | Revocation không bị resurrect |
| Policy signature | Bundle bị sửa | Signature validation fail |
| Template recovery | Registry bị xóa | Restore immutable versions and render test |
| Workflow DB rollback | State cũ hơn provider | Reconcile before worker resume |
| Queue offset mismatch | Offset và workflow state lệch | Dedup/replay plan đúng |
| Outbox restore | Event chưa publish | Relay publish without losing intent |
| Inbox restore | Consumer đã xử lý event | Duplicate không tạo side effect |
| KMS recovery | Primary KMS unavailable | Decrypt sample via approved recovery path |
| Secret rotation | Restore metadata cũ | Revoked/expired credential không được bật lại |
| Audit integrity | Archive bị thay đổi | Integrity verification phát hiện |
| Cross-account restore | Production account unavailable | Recovery account restore thành công |
| Cross-region DR | Primary region mất | RPO/RTO thực tế được đo |
| Partial backup set | Một component thiếu | Restore bị chặn hoặc degraded có kiểm soát |
| Schema incompatibility | Backup cũ hơn application | Migration/upcaster path được test |
| Search rebuild | Projection mất | Rebuild từ source và watermark |
| Resource ledger validation | Provider IDs không match | UNKNOWN/manual review, không adopt nhầm |
| Approval recovery | Approval record bị restore | Exact payload/scope/expiry verified |
| Break-glass access | Normal identity unavailable | Dual control, audit, time-bound access |
| Restore drill timing | Full control-plane restore | RTO được đo end-to-end |
| Backup deletion attack | Production role thử xóa backup | Immutable/separate-account control ngăn chặn |

### 24.1. Kiểm thử restore theo lớp

- **File/artifact level:** có thể retrieve và verify digest.
- **Database level:** schema, constraints và data integrity.
- **Application level:** service khởi động và query/write đúng.
- **Control-plane level:** catalog, policy, IAM, workflow phối hợp.
- **Journey level:** developer tạo service trong sandbox.
- **Security level:** tenant isolation, revocation và audit đúng.
- **Operational level:** on-call thực hiện runbook trong RTO.

### 24.2. Restore drill cadence

Tần suất tùy criticality và change rate. Một lịch tham khảo:
- Hàng ngày: backup job/age/integrity signals.
- Hàng tuần: sample restore hoặc decrypt validation cho critical datasets.
- Hàng tháng: restore một consistency group vào isolated environment.
- Hàng quý: full control-plane recovery exercise.
- Sau thay đổi lớn: test lại backup schema/key/permission dependencies.

Đây là ví dụ; compliance và risk appetite có thể yêu cầu cadence khác.

## 25. Governance, ownership và change control

| Hoạt động | Owner chính | Phối hợp |
|---|---|---|
| Backup inventory | Platform reliability | Data owners |
| Config repository/release | Platform engineering | Service owners |
| Catalog backup/restore | Catalog owner | Developer platform |
| IAM/RBAC backup | Identity/security owner | Platform admin |
| Policy bundle/signature | Policy owner | Security |
| Template/artifact backup | Golden path owner | Build platform |
| Workflow state/queue | Orchestration owner | Messaging platform |
| KMS/key recovery | Security/key custodians | Backup/DR |
| Audit archive | Security/compliance | Platform |
| Restore drill | Dataset owner/DR lead | Incident command |
| RPO/RTO exceptions | Service owner/risk owner | Engineering leadership |

Mỗi dataset cần primary và fallback owner. Restore quyền và policy cần dual control theo risk. Thay đổi backup retention, key policy, cross-account access hoặc recovery region cần review độc lập.

### 25.1. Change management cho backup contract

Khi schema, service, role model hoặc workflow engine thay đổi:
- Cập nhật backup inventory.
- Kiểm tra migration/upcaster.
- Cập nhật restore ordering.
- Test backward/forward compatibility phù hợp.
- Cập nhật RPO/RTO nếu behavior thay đổi.
- Diễn tập trước khi bỏ support cho version cũ.

### 25.2. Không dùng backup để lưu dữ liệu vô thời hạn

Retention phải phù hợp data classification, privacy, legal hold và deletion policy. Một backup có thể giữ dữ liệu đã bị xóa ở primary cho đến hết retention; cần xác định cách xử lý yêu cầu deletion và legal exceptions. Tránh lưu secret/PII lâu hơn cần thiết.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ backup database | Thiếu config, role, keys, queue và audit | Backup inventory toàn control plane |
| Backup từng component không có manifest | Restore sai thời điểm/version | Consistency group và recovery manifest |
| Git được coi là backup duy nhất | Mất runtime metadata và external state | Git + DB + audit + provider references |
| Không backup revocation events | Quyền đã thu hồi xuất hiện lại | Tombstone/revocation watermark |
| Restore toàn bộ admin roles | Privilege escalation | Least-privilege staged restore |
| Backup ciphertext nhưng mất key | Không giải mã được | KMS recovery và decrypt drill |
| Restore approval cũ cho payload mới | Change không được duyệt | Approval gắn exact hash/scope |
| Workflow DB restore không reconcile provider | Duplicate hoặc orphan resources | Provider inventory reconciliation |
| Queue offset không đồng bộ workflow state | Skip/replay sai | Restore consistency group |
| Snapshot được coi là restore proof | Ứng dụng không chạy sau restore | Application/journey validation |
| Config rollback bị coi là data restore | Metadata vẫn sai | Phân biệt rollback và restore |
| Export SaaS thiếu hidden objects | IAM/policy không đầy đủ | Completeness test với API inventory |
| Immutable backup không có restore test | Backup không dùng được | Restore drill định kỳ |
| Recovery account dùng chung quyền production | Attacker xóa cả hai | Separate account/role |
| Không giữ schema versions | Backup cũ không tương thích | Versioned schema/upcasters |
| Projection được coi là source of truth | Rebuild sai dữ liệu | Authority map |
| Restore worker quá sớm | Side effect lặp | Restore state, reconcile, rồi resume |
| Retention không xét privacy | Giữ dữ liệu quá hạn | Data lifecycle/legal policy |
| Không có owner/runbook | Backup fail không ai xử lý | Catalog ownership validation |
| Chỉ đo backup success | Không biết RTO thực tế | Restore validation and drills |

## 27. Checklist backup và restore cho IDP

Trước khi đưa control-plane dataset vào production, hãy xác nhận:

1. **Inventory:** config, metadata, permissions, execution state, audit, secrets và projections đã được liệt kê?
2. **Authority:** source of truth và derived projection có rõ?
3. **Owner:** dataset có primary/fallback owner và runbook?
4. **RPO/RTO:** mục tiêu theo data class đã được phê duyệt và đo?
5. **Method:** Git, snapshot, PITR, object versioning, API export hay event archive phù hợp?
6. **Consistency:** recovery set có manifest, watermark và component versions?
7. **Retention:** phù hợp compliance, privacy, legal hold và replay horizon?
8. **Integrity:** checksum, signature, schema và reference validation?
9. **Encryption:** key recovery, dual control và decrypt test?
10. **Isolation:** backup account/region tách khỏi production permissions?
11. **Immutability:** deletion/retention changes có guardrail?
12. **Config:** desired/released/applied versions và rollback target?
13. **Catalog:** owner, dependency, resource references và tombstones?
14. **IAM:** group membership, role bindings, deny/revocation và effective access?
15. **Approval:** exact payload hash, actor, scope, expiry và supersession?
16. **Templates:** immutable version, generator, dependency và artifact digest?
17. **Workflow:** checkpoint, attempts, provider IDs, idempotency và schema version?
18. **Queue:** offsets, outbox/inbox, dedup, DLQ và replay semantics?
19. **Secrets:** secret metadata, KMS/HSM, certificates và rotation state?
20. **Audit:** sequence watermark, integrity, retention và access?
21. **Restore order:** identity/KMS, config, IAM, policy, catalog, workflow, queue, projections, workers?
22. **Validation:** effective permissions, provider reconciliation và end-to-end journey?
23. **Drills:** sample restore, consistency-group restore và full DR exercise?
24. **Evidence:** actual RPO/RTO, restore result và unresolved gaps được ghi?

### Bài tập thực hành: phục hồi control plane sau khi mất catalog, policy và workflow metadata

IDP phục vụ 40 đội phát triển và có các thành phần:
- Config-as-code repository chứa feature flags, quota và provider settings.
- Service catalog PostgreSQL chứa service owner, dependency và resource mapping.
- Policy registry chứa signed policy bundles và exception records.
- IAM store chứa groups, roles và resource bindings.
- Template registry chứa golden paths đã phát hành.
- Workflow database và message broker lưu execution state.
- KMS/secret manager quản lý encryption keys và credential versions.
- Audit store lưu approvals, actor và administrative changes.

Một thao tác quản trị sai làm mất một phần catalog records và role bindings. Cùng thời điểm, workflow database được restore từ snapshot trước incident 45 phút. Một policy release mới đã được áp dụng cho hai region; template version mới tạo repository cho một số service; cloud provider có thể đã tạo database sau snapshot. Search projection vẫn còn nhưng có thể stale. Backup account ở region khác vẫn hoạt động.

Hãy thiết kế:

**A — Backup inventory:** phân loại từng dataset, source of truth, owner, backup method, retention, encryption key, RPO/RTO và restore runbook.

**B — Recovery set:** tạo manifest gồm config commit/release, catalog snapshot/WAL, policy signature/version, IAM export, template digests, workflow checkpoint, queue offsets, audit watermark, KMS recovery reference.

**C — Consistency:** xác định component nào phải restore cùng nhau; xử lý 45 phút workflow rollback và các provider side effects phát sinh sau snapshot.

**D — Permission recovery:** khôi phục emergency identities trước; restore roles/groups theo least privilege; merge revocation events để không resurrect grants đã bị thu hồi.

**E — Policy/config:** xác định policy release nào đã áp dụng ở từng region; verify signature, approval và applied version; rollback có chọn lọc nếu cần.

**F — Catalog/resource metadata:** phục hồi owner/dependency/resource references; đối soát provider inventory; xử lý missing, duplicate, orphan và tombstones.

**G — Execution state:** restore workflow checkpoints, outbox/inbox và offsets; reconcile provider operations trước khi resume workers.

**H — Key/secret recovery:** xác minh decrypt path, key policy, certificate/secret versions và rotation state; xác định khi nào cần rotate.

**I — Restore order:** xây dependency graph và thứ tự cutover; mở read-only trước, worker sau, write admission theo cohort.

**J — Validation:** lập ít nhất mười lăm test cho PITR, config rollback, policy signature, IAM effective access, revocation, approval hash, template digest, KMS decrypt, queue offset, workflow/provider mismatch, catalog references, audit integrity, cross-account restore và full journey.

Đầu ra cần có backup inventory, RPO/RTO matrix, recovery manifest, consistency map, permission restore plan, config/policy release map, restore runbook, validation matrix, alert policy và drill schedule. Đánh giá thành công khi IDP có thể khôi phục **cấu hình đúng version, metadata có quan hệ hợp lệ, quyền đúng và execution state phản ánh side effects thực tế**, đồng thời giữ audit và không mở lại quyền đã bị thu hồi.

**Backup và restore cho IDP là một bài toán phục hồi control-plane state có quan hệ, không phải thao tác chép lại một database.** Khi configuration, catalog, permissions, approvals, templates, execution checkpoints, queue metadata, secrets và audit được inventory, version hóa, bảo vệ bằng recovery copies độc lập và restore theo consistency group, nền tảng có thể khôi phục đúng cách vận hành cũng như lịch sử thay đổi mà developer và operator cần tin cậy.

