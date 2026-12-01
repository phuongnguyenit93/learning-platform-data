# Duy trì đường xuất dữ liệu và kế hoạch rời nền tảng khi cần

> **Chương:** Triển khai áp dụng  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. IDP kết hợp service catalog, templates, self-service APIs, guardrails, vận hành nền tảng và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Thiết kế đường xuất dữ liệu có thể kiểm chứng và kế hoạch rời nền tảng có kiểm soát; bảo đảm tổ chức giữ quyền truy cập dữ liệu, metadata, cấu hình, artifacts, lịch sử vận hành và khả năng chuyển workload sang môi trường thay thế khi có nhu cầu.  
> **Quy ước:** Tên hệ thống, format, thời hạn, RPO/RTO và số liệu trong bài là ví dụ minh họa. Phải thay bằng service contract, data classification, legal requirements và năng lực thực tế của tổ chức.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt data export, backup/restore, portability, migration và platform exit.
2. Xác định vì sao IDP cần duy trì đường xuất dữ liệu ngay cả khi chưa có kế hoạch rời nền tảng.
3. Lập inventory cho dữ liệu, metadata, cấu hình, artifacts, state, logs, metrics và audit records.
4. Phân loại dữ liệu theo ownership, sensitivity, retention, residency và criticality.
5. Thiết kế export contract có schema, version, pagination, snapshot, checksum và access control.
6. Chọn định dạng mở và API có thể dùng độc lập với platform implementation.
7. Xây export path định kỳ, incremental export và kiểm tra tính đầy đủ.
8. Xử lý secrets, encryption keys, credentials và infrastructure state an toàn.
9. Nhận diện proprietary dependencies và lock-in trong templates, APIs, workflows và provider services.
10. Xây mapping từ platform resources sang target environment.
11. Lập exit plan gồm trigger, scope, owner, timeline, cost và acceptance criteria.
12. Thiết kế migration runbook, data validation, reconciliation và cutover.
13. Xây rollback/fallback khi migration thất bại hoặc target chưa sẵn sàng.
14. Quản lý retention, deletion, audit, legal hold và provider contract khi kết thúc dịch vụ.
15. Diễn tập export/restore/exit và đo khả năng thực thi.
16. Áp dụng mô hình vào case study chuyển một nhóm workload khỏi IDP.
17. Xây checklist để chứng minh tổ chức có thể lấy lại dữ liệu và tiếp tục vận hành.

## 1. Vì sao cần duy trì đường xuất dữ liệu?

Internal Developer Platform có thể trở thành điểm điều phối quan trọng của vòng đời phần mềm: catalog lưu ownership và dependency; provisioning workflow tạo resources; template tạo source code; deployment system giữ release metadata; policy engine ghi quyết định; observability system lưu telemetry; support system lưu incident và lịch sử xử lý.

Nếu toàn bộ thông tin chỉ truy cập được qua một portal hoặc database độc quyền, tổ chức có thể mất khả năng vận hành khi:
- Thay đổi nhà cung cấp hoặc công nghệ nền tảng.
- Hợp nhất hai platform hoặc tách một domain.
- Chấm dứt hợp đồng với provider.
- Provider tăng giá hoặc ngừng hỗ trợ.
- Kiến trúc hiện tại không đáp ứng data residency hoặc regulatory requirements.
- Platform control plane gặp sự cố dài hạn.
- Cần khôi phục từ bản backup độc lập.
- Cần chuyển workload sang môi trường khác sau acquisition, divestiture hoặc organizational change.

### 1.1. Export là năng lực vận hành, không phải công việc cuối hợp đồng

Nếu chỉ bắt đầu thiết kế export khi chuẩn bị rời provider, tổ chức có thể phát hiện:
- API không cho lấy đủ records.
- Metadata chỉ tồn tại trong UI.
- Resource IDs không có mapping.
- Logs đã hết retention.
- Secrets không thể export hoặc không thể tái tạo.
- Workflow phụ thuộc proprietary runtime.
- Data schema không có documentation.
- Export volume vượt rate limit.
- Không có ai hiểu thứ tự dependency để dựng lại service.

Đường xuất phải được thiết kế, duy trì và test trong suốt vòng đời platform.

### 1.2. Exit readiness tạo ra quyền lựa chọn

Một exit plan có thể không bao giờ được kích hoạt. Tuy nhiên, việc duy trì khả năng exit giúp:
- Đàm phán hợp đồng tốt hơn.
- Giảm phụ thuộc vào một provider.
- Kiểm soát data lifecycle.
- Khôi phục nhanh hơn sau sự cố.
- Hỗ trợ audit và legal discovery.
- Chuyển workload theo từng domain.
- Giữ quyền quyết định kiến trúc trong tương lai.

### 1.3. Không phải mọi thứ đều có thể chuyển nguyên trạng

Một số assets có thể export trực tiếp như source code, metadata, database snapshots hoặc OCI images. Những thứ khác cần tái tạo hoặc chuyển đổi:
- Provider-managed identities.
- Cloud-specific IAM roles.
- Managed service configurations.
- Proprietary workflow definitions.
- Policy engine syntax.
- Runtime-specific resource objects.
- Encryption keys và HSM-backed material.

Exit plan phải phân biệt portable, convertible, reconstructable và non-transferable assets.

## 2. Phân biệt export, backup, portability, migration và exit

| Khái niệm | Mục đích | Câu hỏi chính |
| --- | --- | --- |
| Export | Lấy dữ liệu/tài sản ra khỏi hệ thống theo format/API | Có thể lấy được những gì? |
| Backup | Tạo bản sao để phục hồi sau mất mát/sự cố | Có thể restore về trạng thái nào? |
| Restore | Đưa bản backup trở lại môi trường có thể sử dụng | Dữ liệu và service có hoạt động không? |
| Portability | Khả năng sử dụng/chuyển dữ liệu và workload giữa môi trường | Có phụ thuộc format/runtime độc quyền không? |
| Migration | Chuyển data, config, workload và operations sang target | Làm thế nào chuyển mà giữ integrity? |
| Platform exit | Chấm dứt hoặc giảm phụ thuộc platform/provider có kiểm soát | Ai quyết định, thực hiện, nghiệm thu và đóng dịch vụ? |

### 2.1. Export không thay thế backup

Export có thể tạo JSON/CSV để phân tích hoặc migration, nhưng không nhất thiết bảo toàn transaction consistency, point-in-time recovery hay database engine state.

Backup cần đáp ứng recovery objectives. Export cần đáp ứng portability, access và usability. Một hệ thống có thể cần cả hai đường độc lập.

### 2.2. Backup không chứng minh portability

Backup của managed database có thể chỉ restore được vào cùng provider hoặc cùng engine version. Để chứng minh portability, cần test restore/import vào target độc lập hoặc format trung gian được hỗ trợ.

### 2.3. Migration không đồng nghĩa exit hoàn tất

Data có thể đã copy nhưng:
- DNS vẫn trỏ về platform cũ.
- CI/CD vẫn deploy qua platform cũ.
- Secrets vẫn lấy từ provider cũ.
- Incident contacts vẫn thuộc team cũ.
- Audit records chưa được chuyển.
- Contract chưa chấm dứt.
- Data chưa được xóa theo policy.

Exit hoàn tất khi service, people, data, controls, contracts và operations đã chuyển hoặc được đóng đúng quy trình.

## 3. Nguyên tắc thiết kế data portability

### 3.1. Consumer-owned data

Xác định dữ liệu thuộc:
- Application/service owner.
- Platform product/capability owner.
- Infrastructure/provider owner.
- Security/data governance.
- Organization-wide operations.

Consumer phải có quyền truy cập và lấy lại dữ liệu thuộc trách nhiệm của họ theo policy.

### 3.2. Open formats and documented contracts

Ưu tiên format phổ biến và có schema:
- JSON/YAML cho metadata và configuration.
- CSV/Parquet cho tabular/analytics exports.
- SQL dump hoặc logical replication cho relational data.
- OCI image format cho container artifacts.
- Git repository/archive cho source và declarative config.
- OpenTelemetry-compatible formats hoặc documented telemetry export.
- OpenAPI/AsyncAPI/JSON Schema cho interface contracts.

Format mở không tự động bảo đảm semantic portability. Cần document field meanings, identifiers, relationships và version compatibility.

### 3.3. Complete enough for the use case

Export contract phải nói rõ:
- Included/excluded data.
- Time range.
- Snapshot consistency.
- Pagination/partitioning.
- Deleted/tombstoned records.
- Schema version.
- Redaction.
- Retention.
- Encryption.
- Maximum export size.
- Expected completion time.

### 3.4. Secure by default

- Encrypt in transit and at rest.
- Least-privilege export roles.
- Audit export requests.
- Separate approval for sensitive data.
- No secrets in general metadata bundles.
- Time-limited download links.
- Verify destination and recipient.
- Record checksum and manifest.

### 3.5. Repeatable and testable

Export cần có:
- Automation.
- Idempotent execution.
- Stable naming.
- Manifest and checksums.
- Retry/resume.
- Failure reporting.
- Restore/import tests.
- Named owner and support route.

## 4. Xác định phạm vi dữ liệu và tài sản cần export

Một exit inventory nên bao phủ nhiều hơn business database.

| Asset category | Nội dung | Ví dụ export |
| --- | --- | --- |
| Service catalog | Service, owner, tier, dependency, lifecycle | JSON/CSV |
| Resource inventory | Resource IDs, region, tags, status | JSON |
| Application source | Source repositories, branches, tags | Git mirror/archive |
| Platform templates | Template source, versions, metadata | Git archive/package |
| Infrastructure as code | Terraform, Pulumi, manifests | Source bundle |
| Infrastructure state | Resource mappings, state snapshots | Encrypted state export |
| Database data | Schema, tables, sequences, large objects | SQL/logical export |
| Object data | Files, objects, metadata | Object export/manifest |
| Event data | Topics, schemas, retention/config | Schema + event archive where required |
| Secrets metadata | Secret references, owners, rotation metadata | Metadata only |
| Identity/policy | Roles, groups, bindings, policy rules | Declarative export |
| CI/CD | Pipeline definitions, variables metadata, artifacts | YAML/API/archive |
| Container artifacts | Images, signatures, SBOMs | OCI registry copy |
| Observability | Dashboards, alerts, SLOs, telemetry | JSON/OpenTelemetry |
| Audit records | Access, changes, policy decisions | Immutable export |
| Incidents/support | Incident history, runbooks, knowledge | Structured export |
| Documentation | Guides, ADRs, migration records | Markdown/source archive |
| Contracts | Provider agreements, support terms, licenses | Approved records |

### 4.1. Metadata có thể quan trọng như payload

Một database dump không cho biết:
- Service nào sở hữu database.
- Environment/region nào.
- Data classification.
- Retention requirement.
- Dependencies.
- Consumer applications.
- Restore priority.
- Encryption key reference.

Export metadata cùng data để target có thể hiểu và vận hành resource.

### 4.2. Không export tất cả theo cùng một policy

Data có sensitivity, retention và legal basis khác nhau. Một bundle có thể chứa metadata công khai nội bộ, trong khi database payload hoặc audit records cần approval và restricted destination.

### 4.3. Xác định exclusions

Ghi rõ các phần không được export:
- Provider internal telemetry không thuộc customer contract.
- Secrets plaintext.
- Personal data ngoài mục đích được phép.
- Ephemeral caches có thể tái tạo.
- Temporary build artifacts đã hết retention.
- Provider proprietary internals không có export interface.

Mỗi exclusion cần rationale, owner và impact assessment. Không để exclusions mơ hồ đến mức consumer không biết mất gì.

## 5. Data classification, ownership và retention

### 5.1. Classification

| Class | Ví dụ | Export control |
| --- | --- | --- |
| Public/internal general | Docs đã duyệt, template examples | Standard access |
| Internal operational | Catalog, deployment metadata, resource inventory | Authenticated role |
| Confidential | Business data, incident details, internal topology | Restricted approval/encryption |
| Sensitive regulated | Personal data, payment/health/regulated records | Legal/data authority, residency controls |
| Secret material | Password, token, private key | Không export trong generic bundle; rotate/reissue theo quy trình |

### 5.2. Ownership questions

- Ai là data controller/owner?
- Ai được yêu cầu export?
- Ai phê duyệt?
- Ai chịu chi phí?
- Ai xác minh completeness?
- Ai quyết định retention/deletion?
- Ai xử lý data subject/legal requests?
- Ai giữ audit evidence?

Platform team có thể vận hành export mechanism nhưng không tự trở thành owner của mọi data payload.

### 5.3. Retention matrix

Với mỗi asset:
- Retention period.
- Legal hold behavior.
- Backup retention.
- Export retention.
- Deletion timeline.
- Residency constraints.
- Encryption/key lifecycle.
- Audit evidence.

Không giữ dữ liệu vô thời hạn chỉ vì việc xóa khó.

### 5.4. Data minimization

Chỉ export những gì cần cho use case:
- Migration.
- Recovery.
- Audit.
- Analytics.
- Legal requirement.

Giảm dữ liệu không cần thiết giúp giảm cost, exposure và thời gian chuyển.

## 6. Export architecture và đường dữ liệu độc lập

### 6.1. Các thành phần

- Export API/agent.
- Scheduler/event trigger.
- Snapshot or extraction coordinator.
- Transformation/normalization layer.
- Manifest generator.
- Encryption/signing service.
- Independent object storage/archive.
- Audit log.
- Validation/restore runner.
- Monitoring/alerting.

### 6.2. Tách export destination khỏi failure domain

Nếu export bucket, credentials và key management đều nằm trong cùng platform/provider account, một sự cố account-level có thể làm mất cả nguồn và bản export.

Cân nhắc:
- Destination account/subscription riêng.
- Organization-controlled storage.
- Separate credentials/roles.
- Independent key ownership.
- Cross-region/cross-provider copy theo policy.
- Immutable retention cho audit/backup khi cần.

### 6.3. Export flow

~~~mermaid
flowchart TD
    A["Export schedule or approved request"] --> B["Resolve owner, scope and classification"]
    B --> C["Authorize and create export job"]
    C --> D["Capture consistent snapshot or change window"]
    D --> E["Extract data, metadata and configuration"]
    E --> F["Normalize, redact and package"]
    F --> G["Generate manifest, checksums and signature"]
    G --> H["Encrypt and transfer to independent destination"]
    H --> I["Verify object count, checksums and schema"]
    I --> J["Record audit evidence and export status"]
    J --> K["Run restore/import validation"]
~~~

### 6.4. Export path health

Theo dõi:
- Last successful export.
- Data freshness.
- Export lag.
- Failed partitions.
- Checksum failures.
- Destination capacity.
- Key expiry.
- Permission failures.
- Restore test result.
- Export cost.

Export job thành công về mặt API nhưng thiếu partitions hoặc không thể decrypt vẫn là failure.

## 7. Export contracts, APIs và formats

### 7.1. API contract

Export API cần định nghĩa:
- Authentication/authorization.
- Scope and filters.
- Snapshot token.
- Pagination/cursor.
- Schema version.
- Async job status.
- Retry/resume.
- Rate limits.
- Error codes.
- Expiration.
- Download destination.
- Audit fields.

### 7.2. Async export

Với dataset lớn, dùng asynchronous job:
1. Consumer tạo export request.
2. API trả export job ID.
3. Job tạo snapshot và partition.
4. Consumer poll hoặc nhận event.
5. Khi hoàn tất, trả manifest và time-limited access.
6. Consumer verify checksum/signature.
7. Job metadata được lưu audit.

Không giữ HTTP request mở trong thời gian export hàng giờ.

### 7.3. Pagination and partitioning

- Stable ordering key.
- Cursor/token opaque.
- Page size limits.
- Snapshot consistency.
- Partition boundaries.
- Retry-safe downloads.
- Duplicate detection.
- Deleted record/tombstone handling.

Nếu dùng offset pagination trên dataset thay đổi liên tục, records có thể bị bỏ sót hoặc lặp.

### 7.4. Schema evolution

- Schema ID/version.
- Field types and semantics.
- Required/optional fields.
- Default behavior.
- Unknown field handling.
- Backward/forward compatibility.
- Migration notes.
- Deprecation timeline.

Consumer không nên phải suy đoán meaning từ tên field.

### 7.5. Export manifest mẫu

~~~yaml
apiVersion: platform.example.org/v1
kind: ExportManifest
metadata:
  exportId: exp-2026-12-01-001
  createdAt: "2026-12-01T02:00:00Z"
spec:
  source:
    platform: internal-developer-platform
    tenant: product-domain-a
  scope:
    services:
      - orders-api
      - payments-api
    categories:
      - catalog
      - configuration
      - artifacts
  schemaVersion: "2"
  snapshot:
    consistency: point-in-time
    capturedAt: "2026-12-01T02:00:00Z"
  destination:
    storageRef: organization-controlled-export
  encryption:
    mode: envelope-encryption
    keyRef: org-export-key-v3
  objects:
    - path: catalog/services.json
      format: json
      records: 42
      sha256: "example-checksum"
    - path: config/policies.yaml
      format: yaml
      records: 12
      sha256: "example-checksum"
  validation:
    status: pending
~~~

Đây là cấu trúc minh họa. Checksum phải là giá trị tính từ bytes thực; không dùng placeholder khi nghiệm thu production export.

## 8. Point-in-time consistency và incremental export

### 8.1. Vấn đề consistency

Nếu catalog export lúc 10:00, database snapshot lúc 10:15 và IAM metadata lúc 10:45, bundle có thể mô tả các trạng thái không đồng nhất:
- Service đã đổi owner nhưng database metadata vẫn cũ.
- Resource đã bị xóa nhưng catalog còn reference.
- Secret binding đã rotate nhưng config export chứa version trước.
- Deployment metadata tham chiếu artifact không có trong bundle.

### 8.2. Consistency strategies

- Point-in-time snapshot.
- Quiesce/freeze writes trong cutover window.
- Database transaction snapshot.
- Change data capture (CDC).
- Event sequence/watermark.
- Versioned object manifests.
- Cross-system reconciliation.

Không phải hệ thống nào cũng hỗ trợ global transaction. Ghi rõ consistency level và known gaps.

### 8.3. Full export và incremental export

- Full export tạo baseline đầy đủ.
- Incremental export ghi thay đổi kể từ watermark/checkpoint.
- Periodic full snapshot giúp kiểm tra drift và đơn giản hóa recovery.
- Incremental stream cần có ordering, deduplication và replay semantics.

### 8.4. Watermark

Mỗi incremental export cần ghi:
- Start/end cursor.
- Source transaction/time boundary.
- Event sequence.
- Schema version.
- Partition status.
- Retry checkpoint.
- Last committed watermark.

Chỉ advance watermark sau khi mọi partition bắt buộc đã được xác nhận và manifest được commit.

### 8.5. Delete/tombstone semantics

Export cần biểu diễn:
- Record mới.
- Record cập nhật.
- Record bị xóa.
- Soft delete.
- Retention expiry.
- Resource decommission.
- Relationship removed.

Nếu chỉ export records hiện còn, target có thể giữ lại dữ liệu đã bị xóa ở source.

## 9. Export catalog, resource metadata và dependency graph

### 9.1. Service catalog export

Cần bao gồm:
- Service ID/name.
- Description/domain.
- Owner/team/contact.
- Lifecycle state.
- Environment/region.
- Criticality/support tier.
- SLO/SLI references.
- API and template versions.
- Data classification.
- Dependencies/dependents.
- Resource references.
- Repository links.
- Runbook/docs links.

### 9.2. Resource inventory

Mỗi resource cần:
- Stable source ID.
- Provider/resource type.
- Region/account/project.
- Environment.
- Tags/labels.
- Owner/service ID.
- Created/updated timestamps.
- Lifecycle status.
- Dependencies.
- Configuration reference.
- Exportability/portability status.

### 9.3. Dependency graph

Thứ tự migration thường phụ thuộc graph:
- Identity/secrets.
- Network/DNS.
- Shared data services.
- Runtime/cluster.
- Platform APIs/workflows.
- Applications.
- Observability/support.

Export graph với stable IDs và relationship types. Không chỉ export một danh sách phẳng.

### 9.4. Detect orphaned assets

Trước exit:
- Resource không có owner.
- Service không có repository.
- Secret không có consumer.
- DNS record không có workload.
- Storage object không có retention owner.
- Alert không có contact.
- Artifact không có release reference.

Orphaned assets cần owner xác nhận migrate, archive hoặc delete.

## 10. Export source code, templates, configuration và artifacts

### 10.1. Source repositories

- Mirror repositories theo policy.
- Giữ branches, tags và commit history nếu cần.
- Preserve submodules/LFS.
- Ghi repository permissions/memberships dưới dạng metadata.
- Export issue/PR history nếu cần audit.
- Verify signed commits/tags khi áp dụng.

### 10.2. Templates and scaffolding

- Template source.
- Template version and metadata.
- Input schema.
- Hooks/actions.
- Generated project examples.
- Dependency versions.
- License/ownership.
- Compatibility matrix.
- Migration notes.

### 10.3. Configuration and policy

Export:
- Declarative manifests.
- Environment configuration.
- Policy source and version.
- Admission rules.
- Quota definitions.
- Network intent.
- Deployment configuration.
- Feature flag metadata.

Không export secret values cùng config bundle.

### 10.4. Build artifacts

- Container images.
- Package artifacts.
- SBOM.
- Signatures/attestations.
- Build provenance.
- Artifact digest.
- Registry metadata.
- Retention labels.

Giữ digest và signature để xác minh artifact không bị thay đổi khi copy registry.

### 10.5. Toolchain portability

Ghi rõ:
- Required CLI/tool versions.
- Build runner assumptions.
- Registry protocol.
- Plugin dependencies.
- Proprietary actions.
- License constraints.
- Runtime assumptions.

Source code có thể portable nhưng pipeline vẫn bị khóa vào runner hoặc marketplace action độc quyền.

## 11. Database, object và event data export

### 11.1. Relational databases

Các lựa chọn:
- Logical SQL dump.
- Native backup.
- Snapshot.
- CDC/replication.
- Table-level export.
- Schema-only export.

Cần xác minh:
- Engine/version compatibility.
- Extensions.
- Collation/encoding.
- Sequences.
- Large objects.
- Stored procedures.
- Roles/grants.
- Partitioning.
- Transaction consistency.
- Referential integrity.

### 11.2. Object storage

Export:
- Object bytes.
- Key/path.
- Version ID.
- Metadata/tags.
- Content type.
- Retention/legal hold.
- Encryption metadata.
- Checksums.
- Multipart/large object information.

Cần xử lý object versioning, delete markers, lifecycle rules và access control.

### 11.3. Event streams

Export có thể bao gồm:
- Topic/stream definitions.
- Partition count.
- Retention settings.
- Schema registry records.
- Consumer group metadata.
- Offsets/checkpoints.
- Event payloads nếu retention và privacy cho phép.
- Ordering/partition key semantics.

Không giả định event stream có thể replay vô hạn. Xác định retention, ordering và idempotency requirements.

### 11.4. Data validation

- Record counts.
- Checksums.
- Schema validation.
- Referential integrity.
- Aggregate totals.
- Sampling.
- Business invariants.
- Duplicate/missing records.
- CDC lag.
- Consumer replay tests.

Business owner phải xác nhận semantic correctness, không chỉ infrastructure owner.

## 12. Secrets, identity và encryption keys

### 12.1. Secrets không phải dữ liệu export thông thường

Generic export bundle không nên chứa plaintext:
- Passwords.
- API tokens.
- Private keys.
- Client secrets.
- Database credentials.
- Signing keys.
- Recovery codes.

Export metadata:
- Secret reference/ID.
- Owning service.
- Purpose.
- Rotation policy.
- Expiry.
- Consumer identity.
- Key version/reference.
- Reissue/recreation procedure.

### 12.2. Reissue/rotate thay vì copy secret

Khi chuyển platform:
1. Tạo identity/secret store ở target.
2. Cấp credential mới.
3. Cập nhật workload bindings.
4. Test access.
5. Cutover.
6. Revoke credential cũ.
7. Audit rotation.

Nếu key material phải chuyển theo legal/technical requirement, dùng approved key migration process và HSM/KMS controls.

### 12.3. Identity mapping

Cloud IAM roles, service accounts, workload identity và group memberships thường không tương thích nguyên trạng giữa providers. Tạo mapping:
- Source principal.
- Target principal.
- Permissions needed.
- Resource scope.
- Owner/approver.
- Expiry.
- Validation test.

Không chuyển quyền rộng chỉ để làm migration dễ hơn.

### 12.4. Key management

Xác định:
- Ai kiểm soát encryption keys?
- Key có exportable không?
- Có HSM-backed/non-exportable key?
- Có key escrow/recovery?
- Rotation và revocation process?
- Data có thể decrypt sau contract termination không?
- Target có hỗ trợ algorithm/key size không?

Không hứa portability của encrypted data nếu tổ chức không thể truy cập key cần thiết.

## 13. Infrastructure state và resource reconstruction

### 13.1. IaC source khác state

- IaC source mô tả desired resources.
- State ánh xạ resource addresses với provider objects.
- Provider IDs có thể không hợp lệ ở target.
- State có thể chứa sensitive values.

Cần export cả source và state theo quyền hạn phù hợp, nhưng không đưa state file vào public bundle.

### 13.2. State export controls

- Encrypt at rest/in transit.
- Restrict access.
- Record state version/serial.
- Lock state during snapshot.
- Verify checksum.
- Keep recovery copy.
- Test import/migration in isolated workspace.
- Remove stale provider references only through controlled migration.

### 13.3. Reconstruct instead of copy

Một số resources nên tạo mới:
- Network topology.
- Managed identities.
- Cluster objects.
- Provider-managed databases.
- Certificates.
- Load balancers.
- Cloud-specific policy.

Dùng declarative source và mapping để dựng target tương đương, sau đó migrate data/workload.

### 13.4. Resource mapping matrix

| Source resource | Target equivalent | Transfer approach | Validation |
| --- | --- | --- | --- |
| Managed Kubernetes | Target Kubernetes | Recreate cluster, redeploy workloads | Runtime conformance |
| Managed PostgreSQL | Target PostgreSQL | Logical/native migration | Counts, constraints, app tests |
| Cloud IAM role | Target workload identity | Recreate least-privilege mapping | AuthZ tests |
| Object storage bucket | Target object store | Bulk copy + delta sync | Checksums, metadata |
| Provider secrets | Target secret manager | Reissue/rotate | Workload access |
| Managed queue | Target broker | Recreate topology, replay required events | Ordering/consumer tests |
| Provider monitoring | Portable telemetry stack | Export rules/dashboards, reconfigure agents | Alert and SLO tests |

## 14. Nhận diện lock-in và mức độ portability

### 14.1. Lock-in dimensions

- Data format/API.
- Managed service semantics.
- Proprietary workflow engine.
- IAM and policy syntax.
- Networking.
- Observability backend.
- CI/CD runner/actions.
- Artifact registry.
- Billing/quota model.
- Provider support and contracts.
- Operational skills.

### 14.2. Portability classification

| Level | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| P0 — Exportable | Có thể lấy ra ở documented format | Markdown, JSON, Git source |
| P1 — Portable | Có thể dùng trên nhiều target với ít thay đổi | OCI image, OpenAPI, Terraform modules |
| P2 — Convertible | Cần transform/mapping | IAM policies, managed database config |
| P3 — Reconstructable | Tạo lại từ source/config, không copy nguyên trạng | Cluster, network, managed identity |
| P4 — Provider-bound | Phụ thuộc provider-specific feature hoặc non-exportable key | Proprietary service behavior, HSM key |

### 14.3. Portability register

Mỗi capability cần:
- Portability level.
- Export interface.
- Export frequency.
- Target alternatives.
- Conversion effort.
- Non-portable dependencies.
- Key/identity constraints.
- Estimated migration time/cost.
- Owner.
- Last test date.

### 14.4. Đừng loại bỏ mọi provider-specific feature

Provider-specific service có thể mang lại reliability, security hoặc cost benefit. Mục tiêu không phải tránh mọi lock-in; mục tiêu là hiểu lock-in, có data access, có phương án thay thế và chấp nhận trade-off có chủ đích.

## 15. Exit triggers và decision governance

### 15.1. Trigger có thể kích hoạt exit assessment

- Provider contract/price thay đổi đáng kể.
- Service end-of-life hoặc support quality giảm.
- Data residency/compliance không còn đáp ứng.
- Reliability/SLO không đạt kéo dài.
- Strategic architecture thay đổi.
- M&A hoặc tổ chức tách domain.
- Security risk không thể giảm.
- Platform capability không còn phù hợp workload.
- Vendor lock-in vượt risk appetite.
- Internal platform được thay thế.

### 15.2. Exit decision không chỉ là quyết định kỹ thuật

Cần:
- Executive/business sponsor.
- Platform product owner.
- Service/data owners.
- Security/privacy/legal.
- Infrastructure/FinOps.
- Procurement/vendor management.
- Application consumer representatives.
- Operations/support owners.

### 15.3. Exit assessment

Đánh giá:
- Scope/workloads.
- Data volume/sensitivity.
- Dependencies.
- Portability level.
- Target readiness.
- Migration effort.
- Dual-run cost.
- Contract termination notice.
- Support overlap.
- Regulatory obligations.
- Rollback/fallback.
- Data deletion evidence.

### 15.4. Decision record

Ghi:
- Exit reason.
- Alternatives considered.
- Approved scope.
- Target environment.
- Decision owner.
- Risk acceptance.
- Budget/capacity.
- Timeline.
- Success criteria.
- Stop/rollback conditions.
- Contract/data deletion obligations.

## 16. Exit plan lifecycle và các giai đoạn

~~~mermaid
flowchart TD
    A["Trigger or scheduled exit review"] --> B["Assess scope, risks and portability"]
    B --> C["Approve target, budget and decision owners"]
    C --> D["Inventory and baseline source data"]
    D --> E["Build and test export path"]
    E --> F["Prepare target platform and mappings"]
    F --> G["Bulk export and initial migration"]
    G --> H["Incremental sync and reconciliation"]
    H --> I["Cutover readiness decision"]
    I --> J{"Acceptance criteria pass?"}
    J -->|No| H
    J -->|Yes| K["Cut over traffic and operations"]
    K --> L["Observe target and retain rollback window"]
    L --> M["Decommission source and verify deletion"]
    M --> N["Close contracts and archive evidence"]
~~~

### 16.1. Phase 0 — Readiness

- Exit inventory.
- Portability register.
- Data classification.
- Export contracts.
- Independent destination.
- Target platform options.
- Exit owner and decision rights.

### 16.2. Phase 1 — Target preparation

- Network/DNS.
- Identity and access.
- Runtime/cluster.
- Databases/storage.
- CI/CD and registry.
- Secrets and keys.
- Monitoring/logging.
- Support/on-call.
- Runbooks and catalog.

### 16.3. Phase 2 — Initial export/migration

- Freeze schema/config versions.
- Capture consistent baseline.
- Export source data.
- Transfer artifacts.
- Transform incompatible formats.
- Load target.
- Validate checksums and semantic invariants.

### 16.4. Phase 3 — Delta sync

- Enable CDC/event replication if applicable.
- Track lag/watermarks.
- Reconcile updates/deletes.
- Validate target continuously.
- Keep source as authoritative until cutover.
- Test rollback.

### 16.5. Phase 4 — Cutover

- Announce maintenance/change window.
- Freeze or restrict writes if needed.
- Capture final delta.
- Apply final changes.
- Validate critical journeys.
- Switch DNS/routing/credentials.
- Confirm target observability and on-call.
- Declare source read-only or stop writes.

### 16.6. Phase 5 — Stabilization and exit

- Observe SLO and error rates.
- Keep rollback window.
- Resolve defects.
- Verify consumer acceptance.
- Decommission old integrations.
- Revoke credentials.
- Retain required records.
- Delete data according to contract/policy.
- Close provider agreement and archive evidence.

## 17. Migration runbook và RACI

### 17.1. Roles

| Role | Responsibility |
| --- | --- |
| Executive sponsor | Business decision, funding and risk |
| Exit/migration lead | End-to-end plan, dependencies and status |
| Platform owner | Source platform exports and shutdown |
| Data owner | Data scope, integrity and retention approval |
| Application owner | Workload readiness and business validation |
| Infrastructure owner | Target resources, network and runtime |
| Security authority | Identity, keys, threat and control approval |
| Legal/procurement | Contract, residency and deletion clauses |
| FinOps | Cost, dual-run and termination |
| Operations/incident commander | Cutover, support and rollback coordination |
| Consumer representative | Developer workflow acceptance |

### 17.2. RACI mẫu

| Activity | Exit lead | Platform | Data/App owner | Infra | Security/Legal |
| --- | --- | --- | --- | --- | --- |
| Define exit scope | A/R | C | C | C | C |
| Inventory platform assets | C | A/R | R | R | C |
| Approve data scope | C | C | A/R | I | C |
| Build export path | C | A/R | R | C | C |
| Prepare target | C | C | C | A/R | C |
| Validate business data | C | C | A/R | C | C |
| Approve security controls | I | C | C | C | A/R |
| Execute cutover | A | R | R | R | C |
| Approve final acceptance | A | C | R | C | C |
| Verify deletion/contract closure | C | R | C | I | A/R |

Mỗi activity cần một accountable owner. Điều chỉnh bảng theo organizational authority thực tế.

### 17.3. Migration runbook fields

- Change/exit ID.
- Source/target environment.
- Scope and exclusions.
- Data classification.
- Owners and contacts.
- Preconditions.
- Export snapshot ID.
- Schema versions.
- Transfer method.
- Validation evidence.
- Cutover timeline.
- Stop conditions.
- Rollback steps.
- Communication plan.
- Support coverage.
- Final acceptance.
- Deletion/retention evidence.

### 17.4. Handoff giữa các teams

Receiving team phải nhận:
- Data manifest.
- Resource mapping.
- Dependencies.
- Access and key ownership.
- Runbooks.
- SLO/support profile.
- Known issues.
- Incident history.
- Backup/restore evidence.
- Open risks.
- Contact routes.

Chỉ chuyển ticket hoặc ownership metadata không đồng nghĩa migration handoff đã hoàn tất.

## 18. Validation, reconciliation và acceptance criteria

### 18.1. Technical validation

- Export job complete.
- All partitions present.
- Checksums match.
- Schema valid.
- Object counts match.
- Referential integrity passes.
- Artifacts digest/signatures verified.
- Resource mappings resolved.
- Secrets reissued and access tested.
- Audit evidence preserved.

### 18.2. Business validation

- Application reads/writes expected data.
- Transaction totals reconcile.
- User journeys pass.
- Event consumers resume correctly.
- No unexpected duplicate/lost records.
- Data classification/retention preserved.
- Service owners approve results.

### 18.3. Operational validation

- Alerts route to target owners.
- On-call schedule active.
- Runbooks current.
- Backup/restore works.
- SLO dashboards available.
- Support contacts correct.
- Incident process tested.
- Cost/quota monitored.

### 18.4. Acceptance matrix

| Area | Example acceptance criteria | Evidence |
| --- | --- | --- |
| Data completeness | Required record/object counts reconcile | Export/load reports |
| Integrity | Checksums and business invariants pass | Validation report |
| Configuration | Critical config mapped and reviewed | Config diff |
| Identity | Workload access least-privilege tests pass | Auth test/audit |
| Runtime | Workload healthy under expected load | Smoke/load tests |
| Observability | Alerts and dashboards functional | Test event |
| Operations | On-call and runbooks accepted | Handoff record |
| Compliance | Retention/residency controls preserved | Approval/evidence |
| Cost | Target cost within approved range | FinOps forecast |
| Consumer experience | Critical developer journeys pass | Acceptance sign-off |

### 18.5. Reconciliation

- Compare counts and aggregates.
- Compare changed records after watermark.
- Detect orphaned references.
- Validate deletes/tombstones.
- Resolve conflicts.
- Record exceptions.
- Obtain data owner sign-off.

Không chỉ so sánh tổng row count nếu data transformations có thể làm thay đổi representation. Kiểm tra business invariants.

## 19. Cutover, rollback và fallback

### 19.1. Cutover readiness gate

Trước khi switch:
- Target capacity and quota ready.
- Export lag within threshold.
- Final snapshot verified.
- Identity/secrets tested.
- DNS/routing plan ready.
- Application smoke tests pass.
- Support/on-call staffed.
- Rollback path tested.
- Consumers informed.
- Decision authority available.

### 19.2. Cutover patterns

- Big bang: chuyển trong maintenance window.
- Blue/green: source và target cùng tồn tại, chuyển traffic.
- Canary: chuyển một phần consumer/workload.
- Domain-by-domain: chuyển theo service group.
- Read replica/CDC: đồng bộ data trước rồi promote target.
- Strangler: chuyển từng capability khỏi platform cũ.

Chọn pattern theo consistency, write behavior, dependency và rollback feasibility.

### 19.3. Rollback criteria

- Data validation fail.
- Critical user journey fail.
- Error rate/SLO vượt threshold.
- Identity/permission incorrect.
- Data replication lag quá mức.
- Target capacity/performance không đạt.
- On-call/support không sẵn sàng.
- Security/compliance gate fail.

### 19.4. Rollback không phải luôn là đổi DNS

Nếu target đã nhận writes, source có thể stale. Cần xác định:
- Write authority tại mỗi stage.
- Reverse replication có hỗ trợ không.
- Conflict resolution.
- Data loss window.
- Read-only mode.
- Reconciliation trước khi quay lại.
- Decision owner cho rollback.

### 19.5. Fallback khi không thể quay lại

Nếu source đã bị decommission hoặc provider không hỗ trợ reverse sync:
- Có recovery environment độc lập?
- Có snapshot cuối cùng?
- Có export delta?
- Có thể phục hồi read-only service?
- Business continuity plan nào áp dụng?
- Ai chấp nhận data loss/RTO deviation?

Ghi rõ giới hạn này trước cutover.

~~~mermaid
sequenceDiagram
    participant Lead as Migration lead
    participant Source as Source platform
    participant Target as Target platform
    participant Owners as Data and service owners
    Lead->>Source: Freeze or restrict writes
    Source-->>Lead: Confirm final snapshot and watermark
    Lead->>Target: Apply final delta and reconcile
    Target-->>Owners: Run technical and business validation
    alt Acceptance criteria pass
        Owners-->>Lead: Approve cutover
        Lead->>Target: Enable writes and production traffic
        Lead->>Source: Keep read-only during rollback window
    else Acceptance criteria fail
        Owners-->>Lead: Reject cutover with evidence
        Lead->>Source: Restore source write authority
        Lead->>Target: Stop writes and preserve evidence
    end
~~~

## 20. Retention, deletion và contract closure

### 20.1. Data retention after exit

Xác định:
- Records cần giữ vì audit.
- Records có legal hold.
- Backup expiration.
- Logs/telemetry retention.
- Support/incident history.
- Personal data deletion.
- Provider residual copies.
- Encryption key destruction.
- Evidence of deletion.

### 20.2. Deletion process

1. Inventory data còn ở source.
2. Phân loại retention/legal hold.
3. Nhận approval data/legal owner.
4. Xác nhận export/restore acceptance.
5. Revoke access and credentials.
6. Delete active data.
7. Expire backups theo policy/contract.
8. Yêu cầu provider deletion evidence khi có.
9. Archive audit record.
10. Verify no active integrations remain.

### 20.3. Cryptographic erasure

Trong một số hệ thống, hủy encryption key có thể làm dữ liệu không thể truy cập. Chỉ dùng khi:
- Key scope được hiểu rõ.
- Không ảnh hưởng dữ liệu khác.
- Legal hold/retention đã được xử lý.
- Backup/key copies đã được đánh giá.
- Approval đúng authority.
- Evidence được ghi.

### 20.4. Contract closure

Kiểm tra:
- Notice period.
- Data export rights.
- Exit assistance.
- Egress/transfer fees.
- Data deletion certification.
- Support during transition.
- License termination.
- Subprocessor obligations.
- Audit rights.
- Final invoice/usage.
- Access revocation.

Không ký xác nhận xóa dữ liệu trước khi kiểm chứng retention và legal obligations.

## 21. Security và governance của export path

### 21.1. Export authorization

- Scope-based permissions.
- Separation of duties.
- Approval for sensitive export.
- Time-bound credentials.
- Destination allowlist.
- Audit every export.
- Rate limits/abuse controls.
- Dual control for key operations.

### 21.2. Integrity and authenticity

- Checksums.
- Digital signatures.
- Manifest.
- Timestamp.
- Source identity.
- Schema version.
- Export job ID.
- Immutable audit trail.

### 21.3. Supply-chain integrity

Với source/artifacts:
- Preserve commit hashes.
- Verify signatures.
- Preserve SBOM/provenance.
- Copy registry digests.
- Validate package checksums.
- Record build origin.
- Re-scan artifacts at target.

### 21.4. Data leakage prevention

- Mask/redact where appropriate.
- Separate restricted data.
- Verify destination owner.
- Use private transfer channels.
- Expire temporary links.
- Avoid email attachments for large sensitive exports.
- Monitor unexpected export volume.
- Alert on unusual access.

### 21.5. Provider exit assistance

Hợp đồng nên quy định:
- Export API/format.
- Assistance duration.
- Data access during transition.
- Rate limits.
- Egress charges.
- Schema documentation.
- Deletion certificate.
- Audit cooperation.
- Subprocessor handling.
- Support contacts.

## 22. Diễn tập export và exit readiness

### 22.1. Không chờ đến lúc exit thật

Diễn tập có thể:
- Export một service catalog domain.
- Restore database vào sandbox.
- Rebuild workload từ Git/IaC.
- Copy OCI artifacts sang registry khác.
- Recreate IAM bindings.
- Validate docs/support contacts.
- Simulate provider API unavailable.
- Test independent storage access.

### 22.2. Exercise levels

| Level | Exercise | Cadence tham chiếu |
| --- | --- | --- |
| L0 | Metadata/API export test | Hàng tháng |
| L1 | Restore sample dataset | Hàng quý |
| L2 | Rebuild representative workload | 6 tháng |
| L3 | Domain migration/cutover simulation | Hàng năm hoặc theo risk |
| L4 | Full provider exit rehearsal | Theo criticality/contract |

Cadence là gợi ý; điều chỉnh theo risk, data volume và contract.

### 22.3. Exit drill scenario

- Provider API không còn truy cập.
- Export destination vẫn hoạt động.
- Team dựng target resource từ IaC.
- Database được restore/replay.
- Identity được reissue.
- Application được deploy.
- DNS cutover giả lập.
- SLO và support route được test.
- Data reconciliation hoàn tất.

### 22.4. Drill outputs

- Actual export duration.
- Missing assets.
- Data loss/lag.
- Restore success.
- Manual steps.
- Required skills.
- Cost.
- RTO/RPO achieved.
- Contract gaps.
- Corrective actions/owners.

### 22.5. Exit readiness scorecard

Không dùng điểm tổng để che giấu một critical gap. Báo riêng:
- Export completeness.
- Restore success.
- Portability level.
- Dependency coverage.
- Key access/reissue readiness.
- Target platform readiness.
- Operational handoff.
- Contract/legal readiness.
- Data deletion evidence.

## 23. Metrics và economics của portability

### 23.1. Export metrics

- Export success rate.
- Export freshness/lag.
- Export duration.
- Data volume/throughput.
- Checksum/schema failures.
- Missing partition rate.
- Restore/import success.
- Cost per export/GB.
- Failed job recovery time.

### 23.2. Portability metrics

- Percentage critical assets with documented export.
- Percentage data schemas documented.
- Percentage workloads rebuildable from source/IaC.
- Percentage artifacts mirrored.
- Number of provider-bound dependencies.
- Estimated migration effort by capability.
- Exit drill pass rate.
- Time to restore target workload.

### 23.3. Exit readiness metrics

- Inventory completeness.
- Named data/resource owners.
- Tested target mappings.
- Key/identity migration readiness.
- Contract exit clause coverage.
- RPO/RTO achieved in drill.
- Unresolved critical blockers.
- Data deletion evidence completeness.

### 23.4. Cost metrics

- Data egress/transfer cost.
- Dual-run cost.
- Target platform cost.
- Migration engineering effort.
- Provider exit assistance cost.
- Archive/retention cost.
- License overlap.
- Decommission savings.

### 23.5. Không tối ưu portability bằng mọi giá

Abstraction quá mức có thể:
- Làm mất provider-specific benefits.
- Tăng operational complexity.
- Giảm performance.
- Tạo lowest-common-denominator platform.
- Tăng maintenance burden.

Chấp nhận provider-specific capabilities khi lợi ích rõ, nhưng ghi portability level, alternatives, exit cost và owner.

## 24. Case study: rời một managed IDP capability

**Bối cảnh giả định:** Công ty Hải Đăng có 20 application teams sử dụng IDP. Platform dùng managed PostgreSQL, managed Kubernetes, provider IAM, proprietary workflow engine và cloud registry. Tổ chức quyết định chuyển một domain sang infrastructure account mới vì thay đổi data residency và cost model.

### 24.1. Scope

- 12 production services.
- 18 PostgreSQL databases.
- 6 object storage buckets.
- 30 container images.
- Service catalog metadata.
- Deployment manifests and pipeline definitions.
- IAM/secret bindings.
- Runbooks, SLOs và support contacts.

### 24.2. Portability assessment

| Asset | Portability | Action |
| --- | --- | --- |
| Git source | P1 | Mirror repositories |
| Container images | P1 | Copy OCI digest/signatures |
| Service catalog | P0 | Export JSON and validate relationships |
| Database data | P2 | Logical replication/restore |
| IAM roles | P2 | Recreate least-privilege mappings |
| Managed Kubernetes | P3 | Rebuild target cluster |
| Proprietary workflows | P2/P3 | Rewrite to target orchestrator |
| Secrets | P2 | Reissue and rotate |
| Provider monitoring | P2 | Recreate dashboards/alerts |

### 24.3. Migration plan

1. Assign exit lead and domain owners.
2. Inventory all services, resources and dependencies.
3. Confirm target region/data residency.
4. Build export path to organization-controlled storage.
5. Mirror source and artifacts.
6. Provision target network/runtime/identity.
7. Restore database baseline.
8. Enable CDC and incremental sync.
9. Rebuild deployment workflows.
10. Validate service catalog, SLO and support profiles.
11. Run representative workload rehearsal.
12. Freeze writes in cutover window.
13. Apply final delta and reconcile.
14. Switch traffic and verify business journeys.
15. Observe through rollback window.
16. Decommission old resources and verify deletion.

### 24.4. Acceptance criteria

- Database records and business totals reconcile.
- All required images verified by digest.
- Workload identity least-privilege tests pass.
- Critical service journeys meet SLO.
- Incident route reaches target on-call.
- Runbooks and docs reflect target architecture.
- No unresolved critical dependency on old platform.
- Data owner and application owners approve.
- Deletion/retention evidence is recorded.

### 24.5. Lessons

- Export path được xây trước khi exit decision.
- Resource inventory và dependency graph giúp xác định thứ tự migration.
- Secrets được reissue thay vì copy plaintext.
- Proprietary workflow cần rewrite và test, không thể chỉ export file.
- Data owner xác nhận business integrity.
- Operations/support phải chuyển cùng workload.
- Source chỉ được decommission sau acceptance và rollback decision.

## 25. Bài tập thực hành: thiết kế export path và exit plan

**Bối cảnh giả định:** Một tổ chức dùng IDP cho 35 application teams. Nền tảng cung cấp:
- Service catalog.
- Git templates.
- Provisioning API.
- Managed PostgreSQL.
- Kubernetes deployment.
- Secrets manager.
- CI/CD runner.
- Observability.
- Policy-as-code.

Provider thông báo sẽ ngừng một managed workflow service sau 9 tháng. Một số dữ liệu có retention 7 năm và một số workload cần 24x7.

### 25.1. Nhiệm vụ

1. Xây data/resource inventory.
2. Phân loại sensitivity, ownership, retention và residency.
3. Xác định export scope và exclusions.
4. Thiết kế export API/manifest/schema.
5. Chọn full/incremental snapshot strategy.
6. Thiết kế independent destination và encryption.
7. Xác định cách xử lý secrets, IAM và state.
8. Lập portability register cho từng capability.
9. Map source resources sang target.
10. Xác định exit triggers, sponsor và decision authority.
11. Lập phased migration plan và RACI.
12. Viết validation/reconciliation criteria.
13. Thiết kế cutover/rollback/fallback.
14. Xác định contract/deletion/legal requirements.
15. Lập exit drill và metrics.
16. Ước tính migration, dual-run và egress costs.
17. Lập 9-month timeline với milestones và risk gates.

### 25.2. Gợi ý hướng giải

- Bắt đầu bằng provider deprecation inventory và dependency graph.
- Ưu tiên data export và workflow replacement sớm vì có deadline 9 tháng.
- Chạy full export baseline, sau đó incremental sync.
- Tạo target workflow và test với representative services.
- Reissue secrets, recreate IAM và verify access.
- Đưa retention 7 năm vào archive plan có legal/data owner.
- Không decommission source trước khi target acceptance đạt.
- Giữ rollback window và xác định write authority.
- Đưa egress, dual-run và support overlap vào budget.
- Diễn tập ít nhất một service critical trước production cutover.

## 26. Checklist duy trì export path và exit readiness

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Export purpose và scope rõ? | Export contract |
| Data/resource inventory đầy đủ? | Inventory registry |
| Owner của từng dataset/resource? | Ownership metadata |
| Classification/retention/residency rõ? | Data governance record |
| Export format/schema versioned? | Schema registry/docs |
| API hỗ trợ snapshot/pagination/retry? | Contract tests |
| Full và incremental export được test? | Export job evidence |
| Deletes/tombstones được biểu diễn? | CDC/reconciliation tests |
| Manifest/checksum/signature có? | Export manifest |
| Destination độc lập failure domain? | Storage/security architecture |
| Encryption/access controls đạt? | Security review |
| Secrets được reissue/rotate an toàn? | Identity migration plan |
| Infrastructure state được bảo vệ? | State export procedure |
| Artifacts/source/config có thể lấy lại? | Mirror and digest evidence |
| Dependency graph được export? | Catalog/dependency bundle |
| Provider lock-in được phân loại? | Portability register |
| Target mapping có owner? | Migration mapping |
| Exit trigger/decision authority rõ? | Exit decision record |
| RACI và migration lead có? | Approved plan |
| Target readiness được kiểm chứng? | Readiness report |
| Data integrity/business invariants pass? | Reconciliation report |
| Cutover và rollback có điều kiện? | Tested runbook |
| Support/on-call chuyển cùng workload? | Accepted handoff |
| Legal/contract exit terms rõ? | Contract review |
| Retention/deletion evidence có? | Deletion certificate/audit |
| Exit drill được diễn tập? | Exercise report |
| RPO/RTO đạt trong drill? | Recovery evidence |
| Egress/dual-run cost được dự báo? | FinOps plan |
| Critical gaps có owner/deadline? | Risk/action register |
| Consumer được thông báo? | Migration communication |
| Post-exit review được lên lịch? | Closure plan |

## 27. Ghi nhớ

- Đường xuất dữ liệu phải được duy trì trong suốt vòng đời platform, không đợi đến lúc provider exit.
- Export, backup/restore, portability, migration và exit là các năng lực liên quan nhưng khác mục tiêu.
- Inventory cần bao gồm payload, metadata, resource relationships, source, IaC, state, artifacts, logs, policies, identity và audit records.
- Mỗi export contract cần scope, format, schema version, snapshot consistency, pagination, checksum, encryption, access control và audit.
- Export destination nên độc lập với failure domain của platform/provider; định kỳ test restore/import.
- Full snapshot và incremental export cần watermark, retry, deduplication và delete/tombstone semantics.
- Secrets không được đưa vào generic export bundle dưới dạng plaintext; ưu tiên reissue/rotate identity và credentials.
- Provider-specific resources cần được phân loại portable, convertible, reconstructable hoặc provider-bound; ghi rõ cost và migration path.
- Exit plan phải có trigger, sponsor, owner, inventory, target mapping, budget, timeline, acceptance criteria và contract obligations.
- Migration cần validation kỹ thuật, business invariants và operational readiness; record count đơn thuần không đủ.
- Cutover phải xác định write authority, rollback criteria, reverse-sync limits và fallback trước khi thực hiện.
- Chỉ decommission source sau khi consumer acceptance, retention/legal obligations và deletion evidence được xử lý.
- Diễn tập export/restore/exit giúp biến portability thành năng lực có bằng chứng, giảm rủi ro và giữ quyền lựa chọn cho tổ chức.

**Câu hỏi tự kiểm tra:** Provider thông báo ngừng một managed workflow service trong 9 tháng. IDP đang lưu catalog, provisioning state, database data, secrets references, pipeline definitions và incident history. Bạn sẽ xác định export scope, thiết kế snapshot/incremental path, xử lý secrets/state, chọn target mapping, đặt acceptance/rollback criteria và chứng minh exit readiness như thế nào?
