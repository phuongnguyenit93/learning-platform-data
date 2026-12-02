# Lưu ảnh triển khai, bản sao dữ liệu và kế hoạch quay lại đã kiểm chứng

> **Chương:** Nâng cấp  
> **Học phần:** DEVOPS_BACKSTAGE — xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn.

## Mục tiêu

Nâng cấp Backstage không chỉ là thay container image. Một portal có thể lưu trạng thái ở nhiều nơi: cơ sở dữ liệu của Catalog và plugin, object storage của TechDocs, cấu hình runtime, identity provider, Git repositories, template sources, search index và các hệ thống DevOps tích hợp. Nếu chỉ lưu image cũ mà không bảo vệ dữ liệu và cấu hình, việc quay lại phiên bản trước có thể không khôi phục được trải nghiệm trước nâng cấp.

Bài học này hướng dẫn thiết kế một release package có thể tái tạo, backup có điểm nhất quán, restore đã diễn tập và kế hoạch rollback/roll-forward có thể thực hiện.

Sau khi hoàn thành, người học có thể:

1. Xác định mọi thành phần stateful và external dependency của Backstage.
2. Lưu image/artifact theo digest, commit, dependency lockfile và cấu hình revision.
3. Phân loại dữ liệu cần backup, dữ liệu có thể tái tạo và dữ liệu cần giữ từ hệ thống nguồn.
4. Thiết kế backup nhất quán cho PostgreSQL, object storage, cấu hình, secrets và Kubernetes resources.
5. Xác định RPO, RTO, retention, encryption và quyền truy cập backup.
6. Kiểm tra schema migration và compatibility trước khi nâng cấp plugin/backend.
7. Restore vào môi trường cô lập và xác minh Catalog, Scaffolder, TechDocs, identity và integrations.
8. Phân biệt rollback image, rollback config, restore dữ liệu và forward fix.
9. Tạo runbook có trigger, owner, thứ tự thao tác, điểm quyết định và tiêu chí hoàn tất.
10. Lưu evidence để chứng minh kế hoạch quay lại đã hoạt động trong một lần rehearsal.

## 1. Bối cảnh: Backstage cần bảo vệ những gì?

Một Backstage Developer Portal thường gồm frontend app, backend và các plugin. Backend có thể dùng PostgreSQL để lưu dữ liệu Catalog, Scaffolder và trạng thái của plugin; TechDocs có thể lưu tài liệu đã build ở object storage; source metadata có thể nằm trong Git; authentication phụ thuộc identity provider và secret; plugin tích hợp có thể đọc dữ liệu từ CI/CD, Kubernetes, Git provider hoặc hệ thống nội bộ.

Vì vậy, recovery cần bảo vệ cả **artifact triển khai**, **state của portal**, **nguồn dữ liệu gốc** và **cấu hình để kết nối lại các dependency**.

### 1.1. Kịch bản nâng cấp mẫu

Portal hiện chạy release **portal-2026.11** và chuẩn bị nâng cấp lên **portal-2026.12**.

Thay đổi dự kiến:
- Nâng phiên bản Backstage packages.
- Nâng một số backend plugin và custom plugin.
- Có thể chạy database migrations.
- Thay đổi cấu hình một số integration.
- Cập nhật Software Template.
- Cập nhật pipeline build TechDocs.
- Điều chỉnh policy hoặc permission rule.

Trong quá trình nâng cấp, cần giữ khả năng:
- Khôi phục image và config trước đó.
- Khôi phục database về recovery point đã chọn nếu có sự cố dữ liệu.
- Khôi phục TechDocs artifacts và các object cần thiết.
- Nạp lại Catalog từ nguồn Git đáng tin cậy nếu cần.
- Xác minh User/Group identity mapping.
- Xử lý Scaffolder task đang chạy và các repository đã được publish.
- Kết nối lại integrations mà không lộ hoặc mất credentials.

### 1.2. Mục tiêu phục hồi

Định nghĩa mục tiêu trước khi chọn công cụ:

| Mục tiêu | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| RPO | Mức mất dữ liệu tối đa chấp nhận được | 15 phút |
| RTO | Thời gian tối đa để khôi phục dịch vụ | 60 phút |
| Backup frequency | Khoảng cách giữa các recovery point | Snapshot mỗi giờ + PITR |
| Retention | Thời gian giữ bản sao | 30 ngày |
| Restore test | Tần suất diễn tập | Hàng quý và trước migration lớn |
| Integrity | Bằng chứng dữ liệu khôi phục đúng | Row counts, checksums, entity checks |
| Availability | Phạm vi chức năng phải hoạt động | Login, Catalog read, Scaffolder, TechDocs |

Các con số chỉ là ví dụ. Platform owner và business owner phải phê duyệt RPO/RTO theo mức quan trọng của portal. Một hệ thống yêu cầu RPO gần bằng 0 cần replication/PITR phù hợp; một portal staging có thể chấp nhận recovery point thưa hơn.

## 2. Lập inventory state và dependency

Trước khi backup, lập danh sách nơi lưu state và xác định nguồn sự thật của từng loại dữ liệu.

### 2.1. Backup inventory

| Thành phần | Dữ liệu/state | Cách bảo vệ | Có thể tái tạo? |
|---|---|---|---|
| Container image | Binary runtime đã build | Registry immutable, digest, retention | Có thể rebuild, nhưng cần giữ artifact đã duyệt |
| Source repository | Code, plugin, Dockerfile, lockfile | Git protection, mirror/backup theo policy | Có thể clone từ remote nếu remote còn |
| Release manifest | Commit, image digest, config revision | Version control hoặc release store | Có thể tái tạo một phần |
| Runtime config | URL, plugin config, feature settings | Git versioning, encrypted config store | Có thể khôi phục từ revision |
| Secrets | OAuth secret, Git token, DB credentials, signing keys | Secret manager backup/replication, rotation records | Không thể tái tạo giá trị cũ; có thể rotate |
| PostgreSQL | Catalog/plugin/task state và metadata lưu trong DB | Managed snapshot, PITR, logical export | Một phần có thể re-ingest, không nên giả định tất cả |
| TechDocs object storage | Tài liệu đã build, index và artifact | Versioning, replication, backup | Có thể rebuild từ Git nếu source còn và pipeline hoạt động |
| Catalog source | catalog-info.yaml, locations, providers | Git repository và provider config | Thường có thể re-ingest từ nguồn |
| Scaffolder | Task state, task logs/metadata tùy backend | DB backup và task lifecycle policy | Task đang chạy có thể cần xử lý riêng |
| Search index | Chỉ mục tìm kiếm | Snapshot nếu cần hoặc rebuild từ nguồn | Thường có thể rebuild |
| Kubernetes resources | Deployment, Service, Ingress, RBAC, ConfigMap refs | GitOps/IaC và manifest versioned | Có thể tái tạo từ IaC |
| TLS/DNS | Certificate reference, hostname, DNS records | Certificate manager, DNS IaC, renewal process | Có thể cấp lại, nhưng cần thời gian |
| Identity provider | OAuth/OIDC app config, redirect URI, group mapping | Export/config backup và owner records | External system; cần lưu cấu hình và quy trình |
| Plugin integrations | Endpoint, project mapping, scopes | Config versioning, secret reference, provider records | Có thể tái tạo nếu còn owner và credentials |
| Audit/release records | Ai triển khai, khi nào, artifact nào | Central audit store | Cần retention riêng |

### 2.2. Phân loại dữ liệu

Chia dữ liệu thành bốn nhóm:

1. **Authoritative source:** dữ liệu gốc nằm ngoài portal, ví dụ Git repository chứa catalog-info.yaml, source code và MkDocs docs.
2. **Operational state:** dữ liệu portal tạo ra trong quá trình hoạt động, ví dụ database rows, task state, plugin state và metadata đã xử lý.
3. **Derived/cache state:** dữ liệu được tạo từ nguồn khác, ví dụ search index hoặc Catalog processing cache.
4. **Configuration/credential:** cách portal hoạt động và xác thực tới hệ thống khác.

Không phải mọi dữ liệu đều cần backup cùng cách. Search index có thể rebuild; database chứa task history có thể cần restore; secret thường cần được giữ trong secret manager hoặc rotate lại theo quy trình; Catalog có thể re-ingest từ Git nhưng cần giữ source locations và provider configuration.

### 2.3. Xác định database ownership

Backstage có thể dùng một database chung hoặc database riêng cho backend/plugin tùy cấu hình. Không giả định chỉ có một PostgreSQL database.

Lập bảng:
- Database name/instance.
- Plugin/module sử dụng.
- Schema/table ownership.
- Migration mechanism.
- Backup policy.
- Data retention.
- Restore order.
- Compatibility với phiên bản trước/sau.

Nếu plugin tự tạo database riêng hoặc dùng external store, đưa nó vào inventory. Hãy xác minh qua cấu hình triển khai và tài liệu đúng phiên bản plugin đang dùng.

## 3. Chốt release artifact trước khi nâng cấp

Muốn quay lại, phải biết chính xác bản nào đang chạy và artifact nào đã được kiểm thử.

### 3.1. Release identity

Lưu:
- Backstage framework/package versions.
- Custom plugin versions.
- Git commit SHA.
- Lockfile checksum.
- Node.js và package manager version.
- Build pipeline ID.
- Container image digest.
- SBOM và vulnerability scan result.
- Signature/provenance nếu tổ chức dùng.
- Config revision.
- Secret references/version IDs, không lưu secret value.
- Database schema/migration revision.
- TechDocs build pipeline revision.
- Kubernetes manifest/Helm chart/GitOps revision.

Tag **latest** hoặc **staging** không đủ làm release identity vì tag có thể trỏ sang image khác. Dùng immutable digest trong deployment manifest.

### 3.2. Release manifest mẫu

```yaml
release:
  application: backstage
  environment: production
  release_id: portal-2026.12.0
  source:
    repository: platform/backstage-portal
    commit: "<git-commit-sha>"
    lockfile_sha256: "<lockfile-checksum>"
  runtime:
    node_version: "<node-version>"
    package_manager: "<package-manager-version>"
    backstage_version: "<framework-version>"
  image:
    reference: "registry.example.internal/platform/backstage@sha256:<image-digest>"
    sbom: "artifacts/sbom-portal-2026.12.0.json"
    signature_verified: true
  configuration:
    revision: "portal-config-2026.12.0"
    secret_refs:
      - "secret://backstage/db-credentials/current"
      - "secret://backstage/github-app/current"
  data:
    postgres_schema_revision: "<migration-revision>"
    techdocs_build_revision: "<docs-pipeline-revision>"
  deployment:
    manifest_revision: "gitops/portal/production@<commit>"
    deployed_at: "<UTC timestamp>"
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Release manifest không chứa mật khẩu, token hoặc private key. Chỉ lưu reference/version của secret.

### 3.3. Giữ cả bản đang chạy và bản mục tiêu

Trước rollout, lưu:
- Image digest hiện tại.
- Config revision hiện tại.
- Helm chart/manifests hiện tại.
- Plugin list và version.
- Database schema revision hiện tại.
- Các feature flag quan trọng.
- TechDocs publisher settings.
- Integration endpoint và secret reference.
- Số replica/resource settings.

Sau khi build candidate, lưu cùng bộ thông tin cho bản mới. Điều này giúp phân biệt lỗi do code, config, migration hay dependency.

## 4. Thiết kế backup nhất quán

### 4.1. Backup database

Với PostgreSQL managed, các lựa chọn thường gặp:
- Automated backup và point-in-time recovery (PITR).
- Snapshot do nhà cung cấp quản lý.
- Logical backup như pg_dump cho export/portability.
- Replication hoặc backup copy sang account/region khác theo yêu cầu disaster recovery.

Chọn theo RPO/RTO, dung lượng, khả năng restore và giới hạn dịch vụ. Snapshot không tự chứng minh restore được; cần rehearsal.

Ví dụ logical backup trong môi trường lab:

```bash
pg_dump \
  --format=custom \
  --no-owner \
  --file=backups/backstage-pre-upgrade.dump \
  "$BACKSTAGE_DATABASE_URL"
```

Connection string phải được cung cấp an toàn từ secret manager/environment; không ghi vào shell history hoặc log. Tùy chính sách, có thể cần pg_dumpall --globals-only để lưu role/grant metadata, nhưng cần review thông tin nhạy cảm trước khi lưu.

### 4.2. Transaction consistency và write quiescence

Nếu portal tiếp tục ghi trong khi backup nhiều thành phần, các bản sao có thể không cùng một thời điểm:
- Database snapshot được tạo lúc T1.
- TechDocs object được cập nhật lúc T2.
- Catalog source/config được đổi lúc T3.
- Scaffolder task tiếp tục publish repository lúc T4.

Để có recovery point nhất quán:
1. Chọn một release cut-off.
2. Dừng hoặc hạn chế các tác vụ có side effect trong thời gian cần thiết.
3. Chờ Scaffolder task đang chạy kết thúc hoặc đưa vào trạng thái an toàn.
4. Ghi lại database recovery point/PITR timestamp.
5. Chốt object storage version marker hoặc inventory timestamp.
6. Ghi Git/config revision.
7. Lưu manifest liên kết tất cả mốc thời gian.

Nếu database provider hỗ trợ snapshot/PITR có consistency guarantees, dùng cơ chế đó theo tài liệu nhà cung cấp. Nếu nhiều database hoặc storage độc lập, cần kế hoạch đồng bộ cut-off và xác minh sau restore.

### 4.3. Backup TechDocs object storage

Nếu TechDocs publisher lưu vào S3-compatible object storage:
- Bật versioning nếu phù hợp.
- Thiết lập replication hoặc backup copy theo RPO.
- Bảo vệ bucket policy và encryption key.
- Lưu bucket name, prefix, region/account và versioning state.
- Kiểm tra quyền đọc/ghi của portal và CI publisher.
- Có inventory hoặc object version manifest tại thời điểm backup.
- Thử restore một entity docs cụ thể và xác minh portal đọc được.

Nếu TechDocs có thể rebuild từ Git, vẫn cần đảm bảo Git source, MkDocs config, plugin dependencies và builder image còn tồn tại. Rebuild có thể không tái tạo được chính xác artifact cũ nếu dependency hoặc toolchain đã thay đổi.

### 4.4. Backup cấu hình và secrets

Cấu hình:
- Lưu app-config và deployment config trong Git/IaC.
- Ghi revision, không copy tùy tiện thành nhiều bản không kiểm soát.
- Tách staging và production.
- Kiểm tra schema/validation trước deploy.
- Ghi lại feature flags và permission policy revision.

Secrets:
- Lưu trong secret manager có backup/replication phù hợp.
- Không đưa secret value vào release manifest.
- Ghi secret version/reference, owner, expiry và rotation policy.
- Kiểm tra có thể cấp lại hoặc rotate sau recovery.
- Bảo đảm key mã hóa backup vẫn còn khả dụng trong disaster recovery.

Nếu secret không thể restore vì key đã mất, portal có thể không kết nối được database hoặc identity provider dù image và database đã phục hồi.

### 4.5. Backup Kubernetes và GitOps state

Ưu tiên GitOps/IaC làm nguồn tái tạo:
- Deployment, Service, Ingress.
- ConfigMap references.
- ServiceAccount, Role, RoleBinding.
- NetworkPolicy.
- HPA/PDB.
- Secret references/ExternalSecret definitions.
- PersistentVolumeClaim nếu plugin thực sự lưu state trên volume.
- Helm chart values và release revision.

Không commit raw Kubernetes Secret manifest chứa base64-encoded secret vào repository không được bảo vệ. Base64 không phải encryption.

### 4.6. Dữ liệu không nhất thiết backup

Có thể không cần backup trực tiếp nếu có thể tái tạo đáng tin cậy:
- Search index.
- Cache.
- Catalog processing cache.
- Ephemeral build workspace.
- Temporary scaffolder working directory sau khi task hoàn tất.

Tuy nhiên, phải xác minh:
- Nguồn gốc vẫn còn.
- Rebuild được trong RTO.
- Credentials và permissions đủ.
- Rebuild không gây side effect không mong muốn.
- Có thể chấp nhận mất cache/index trong thời gian phục hồi.

Không gọi dữ liệu là disposable chỉ vì nó có tên cache. Nếu plugin dùng cache làm nơi lưu state duy nhất, phải xử lý như stateful data.

## 5. Xác định RPO, RTO và retention

### 5.1. RPO

RPO (Recovery Point Objective) là mức dữ liệu tối đa có thể mất, tính theo thời gian trước sự cố.

Ví dụ RPO 15 phút nghĩa là tổ chức chấp nhận phục hồi dữ liệu về recovery point không cũ hơn 15 phút so với thời điểm sự cố, theo cách đo đã định nghĩa.

RPO khác nhau theo thành phần:
- PostgreSQL catalog/task data.
- TechDocs artifact.
- Git source.
- Audit/release record.
- Plugin-specific state.

Có thể có RPO bằng 0 cho Git source nếu remote repository được bảo vệ và replication đồng bộ, nhưng không nên mặc định mọi external system có cùng RPO.

### 5.2. RTO

RTO (Recovery Time Objective) là thời gian tối đa để khôi phục dịch vụ ở mức được định nghĩa.

Phải chỉ rõ "service restored" nghĩa là gì:
- Portal trả HTTP 200?
- Login hoạt động?
- Catalog đọc được?
- Scaffolder chạy được?
- TechDocs truy cập được?
- Plugin tích hợp hoạt động?
- Developer hoàn thành được một task end-to-end?

Một portal lên trang chủ nhưng Catalog/Scaffolder đều lỗi chưa chắc đạt RTO. Định nghĩa service tiers:
- Tier 1: portal login và catalog read.
- Tier 2: self-service templates và TechDocs.
- Tier 3: plugin integrations và search nâng cao.

### 5.3. Retention và immutability

Backup policy cần nêu:
- Frequency.
- Daily/weekly/monthly retention.
- Cross-account/cross-region copy.
- Encryption at rest/in transit.
- Immutable/WORM retention nếu cần.
- Access control và audit.
- Key management.
- Restore permissions.
- Expiration/deletion process.

Backup phải được bảo vệ khỏi cùng credential hoặc cùng failure domain với production. Nếu attacker có thể xóa cả production lẫn backup bằng một quyền, backup chưa tạo được khả năng phục hồi đáng tin cậy.

## 6. Đánh giá migration và compatibility trước upgrade

### 6.1. Dependency compatibility

Trước khi nâng cấp:
- Đọc release notes/migration notes của Backstage packages và plugin.
- Kiểm tra Node.js/package manager support.
- Kiểm tra peer dependencies và package version alignment.
- Kiểm tra custom plugin API changes.
- Kiểm tra backend system migration.
- Kiểm tra app-config schema changes.
- Kiểm tra authentication/permission API changes.
- Kiểm tra database driver và PostgreSQL version compatibility.
- Kiểm tra TechDocs builder/publisher compatibility.

Không giả định upgrade từng package độc lập luôn an toàn. Một số package cần được nâng theo cùng release line.

### 6.2. Database migrations

Backend/plugin có thể chạy migration khi khởi động hoặc theo cơ chế riêng. Trước production:
1. Xác định migration nào sẽ chạy.
2. Đọc SQL/schema diff và lock behavior.
3. Xác định migration có destructive hay không.
4. Đo thời gian chạy trên dữ liệu gần production.
5. Kiểm tra lock duration và ảnh hưởng traffic.
6. Xác định migration có thể rollback hay cần forward fix.
7. Xác minh phiên bản cũ có thể chạy với schema mới hay không.

**Không chạy downgrade image tự động sau khi schema đã đổi nếu chưa xác minh backward compatibility.** Image cũ có thể không hiểu schema mới hoặc migration đã xóa dữ liệu cần thiết.

### 6.3. Expand-contract

Nếu migration thay đổi schema mà cần hỗ trợ old/new version cùng tồn tại:

1. **Expand:** thêm cột/bảng/index tương thích ngược.
2. Deploy code có thể đọc schema cũ và mới.
3. Backfill dữ liệu theo batch có checkpoint.
4. Chuyển read/write sang field mới.
5. Xác minh invariant và số lượng dữ liệu.
6. Giữ compatibility trong rollback window.
7. **Contract:** chỉ xóa field cũ sau khi không còn version/plugin phụ thuộc và đã có phê duyệt.

Mô hình này giúp giảm rủi ro khi rollback image. Không phải migration nào cũng có thể đảo ngược bằng lệnh down.

### 6.4. External state compatibility

Kiểm tra thêm:
- Software Template action name/input/output thay đổi.
- Catalog entity schema và processor changes.
- Entity provider/location configuration.
- TechDocs builder, MkDocs plugin và artifact format.
- Permission policy behavior.
- Auth resolver và User/Group mapping.
- Search index schema.
- Plugin-specific DB schema.
- Kubernetes API/resource version nếu plugin đọc cluster.

Ghi kết quả vào compatibility matrix:

| Thành phần | Version trước | Version mới | Tương thích ngược? | Hành động |
|---|---|---|---|---|
| Backend packages | | | | |
| Custom plugins | | | | |
| PostgreSQL schema | | | | |
| Catalog entity processors | | | | |
| Scaffolder actions | | | | |
| TechDocs artifacts | | | | |
| Permission policy | | | | |
| Auth resolver | | | | |
| Search index | | | | |
| Kubernetes plugin | | | | |

## 7. Quy trình backup trước khi nâng cấp

### 7.1. Pre-upgrade checklist

- [ ] Có release owner và người phê duyệt.
- [ ] Chốt release ID, commit và image digest hiện tại.
- [ ] Chốt image digest candidate đã qua kiểm thử.
- [ ] Chốt config, secret reference và permission policy revision.
- [ ] Chốt database schema/migration revision.
- [ ] Kiểm tra database backup/PITR status.
- [ ] Tạo snapshot/logical export theo policy.
- [ ] Xác minh backup hoàn tất và có checksum/metadata.
- [ ] Backup/verify TechDocs object storage version.
- [ ] Kiểm tra Git source và template repository vẫn truy cập được.
- [ ] Lưu Kubernetes/GitOps revision.
- [ ] Tạm dừng task có side effect nếu cần.
- [ ] Ghi recovery point và UTC timestamp.
- [ ] Xác minh restore credentials và encryption key có sẵn.

### 7.2. Backup manifest

```yaml
backup:
  id: backstage-preupgrade-2026-12-01-01
  release_before: portal-2026.11
  created_at: "2026-12-01T02:00:00Z"
  database:
    provider: managed-postgresql
    instance: backstage-production
    snapshot_id: "snapshot-portal-001"
    pitr_recovery_time: "2026-12-01T01:58:00Z"
    schema_revision: "catalog-schema-42"
  techdocs:
    bucket: backstage-techdocs
    prefix: production/
    versioning: enabled
    inventory_id: "techdocs-inventory-001"
  source:
    git_commit: "<commit-sha>"
    config_revision: "portal-config-2026.11"
    gitops_revision: "<gitops-commit>"
  artifacts:
    image_digest: "sha256:<previous-image-digest>"
  secrets:
    secret_version_refs:
      - "secret://backstage/db/current#version-12"
      - "secret://backstage/github-app/current#version-4"
  verification:
    backup_job: "backup-run-001"
    checksum_manifest: "checksums-001.txt"
    status: verified
```

ID và timestamp chỉ là ví dụ. Backup manifest phải trỏ tới artifact thật và được lưu trong nơi có audit. Không để manifest nói verified nếu chưa kiểm tra job result và restore evidence.

### 7.3. Xác minh backup

Backup job báo success chưa đủ. Kiểm tra:
- Snapshot ID có tồn tại và ở trạng thái hoàn tất.
- Logical dump có kích thước hợp lý, checksum tạo được.
- PITR window bao phủ recovery point cần thiết.
- Object versioning/inventory có dữ liệu.
- Config revision có thể checkout.
- Secret reference còn hiệu lực và có quyền truy cập.
- Image digest cũ vẫn tồn tại trong registry.
- Restore role có quyền dùng backup.
- Backup copy không nằm cùng failure domain duy nhất với production.

## 8. Restore rehearsal trong môi trường cô lập

Một bản backup chỉ được coi là hữu ích khi có thể restore. Rehearsal phải chạy trong namespace/account/project cô lập, không ghi đè production.

### 8.1. Chuẩn bị recovery environment

- Namespace/cluster hoặc account riêng.
- DNS nội bộ hoặc hostname tạm.
- Database instance restore riêng.
- Object storage bucket/prefix recovery.
- Secret references staging/recovery.
- Image digest được chọn.
- Config revision tương ứng.
- Identity provider test hoặc callback riêng.
- Egress policy chặn side effect tới production systems.
- Test users và synthetic catalog entities.

Không để portal recovery publish repository, gửi notification hoặc deploy vào production do config trỏ nhầm.

### 8.2. Thứ tự restore tham khảo

1. Khởi tạo database từ snapshot/PITR point đã chọn.
2. Khôi phục roles/extensions cần thiết theo provider procedure.
3. Khôi phục object storage/TechDocs version hoặc prefix.
4. Checkout source/config/GitOps revision.
5. Cấp secrets hoặc credentials recovery riêng.
6. Deploy image digest tương ứng với schema.
7. Xác minh backend startup và database migration state.
8. Khởi tạo/refresh Catalog providers và locations.
9. Xác minh TechDocs read path.
10. Kiểm tra auth, permission, Scaffolder và plugin integrations.
11. Chạy synthetic task không có side effect production.
12. Ghi thời gian và evidence cho từng bước.

Nếu image cũ không tương thích với database recovery point, dùng đúng cặp image/schema đã được xác minh. Không tùy tiện restore database mới hơn rồi chạy image cũ.

### 8.3. Kiểm tra tính toàn vẹn

Các kiểm tra nên gồm:
- Database schema revision đúng.
- Row counts cho các bảng quan trọng, nếu schema được phép kiểm tra.
- Một số entity reference đã biết có thể đọc.
- Owner/User/Group relationships hợp lệ.
- Catalog source locations tồn tại.
- Scaffolder task history/metadata có thể truy cập theo retention policy.
- TechDocs artifact đọc được cho các Component được chọn.
- Search index rebuild hoàn tất nếu index không restore.
- Plugin configuration và permissions đúng.
- Login và một task end-to-end hoạt động.

Không chỉ so sánh tổng row count; có thể có cùng số dòng nhưng nội dung bị sai. Kết hợp checksums, invariants và functional tests.

### 8.4. Restore report

| Bước | Expected | Actual | Evidence | Result |
|---|---|---|---|---|
| Database restore | Snapshot/PITR đúng | | | |
| Schema check | Revision tương thích | | | |
| Catalog read | Entity mẫu đọc được | | | |
| Ownership | Owner resolve | | | |
| TechDocs | Trang mẫu mở được | | | |
| Authentication | Test user login | | | |
| Scaffolder | Task test hoàn tất | | | |
| Plugin | Dependency staging hoạt động | | | |
| RTO | Trong mục tiêu | | | |
| RPO | Trong mục tiêu | | | |

## 9. Phân biệt rollback image, config và data

Rollback là một tập quyết định, không phải một lệnh duy nhất.

| Thành phần | Hành động quay lại | Rủi ro cần xem xét |
|---|---|---|
| Container image | Deploy digest trước | Code cũ có tương thích schema mới không? |
| Runtime config | Checkout revision trước | Secret reference có còn hợp lệ không? |
| Plugin registration | Khôi phục package/module list | DB migration của plugin có tương thích không? |
| Database | Restore snapshot/PITR hoặc forward repair | Có mất dữ liệu phát sinh sau recovery point không? |
| TechDocs | Restore object version hoặc rebuild | Artifact mới có bị mất không? |
| Catalog | Re-ingest từ Git/provider | Có source location và credentials không? |
| Search | Rebuild index | Thời gian rebuild có nằm trong RTO không? |
| Secrets | Restore reference hoặc rotate | Credential cũ có bị revoke/compromise không? |
| Kubernetes | Apply GitOps revision trước | External side effects có được xử lý không? |

### 9.1. Rollback image không đồng nghĩa rollback database

Ví dụ:
- Release mới chạy migration thêm cột nullable. Image cũ vẫn hoạt động: rollback image có thể an toàn nếu đã test.
- Release mới đổi kiểu dữ liệu và xóa cột cũ. Image cũ cần cột đã bị xóa: rollback image có thể làm portal không khởi động.
- Release mới tạo dữ liệu theo format mới mà plugin cũ không hiểu: rollback image không sửa các row đã ghi.
- Release mới thay permission schema: image cũ có thể đọc sai policy hoặc fail startup.

Vì vậy, kiểm tra migration và data compatibility trước rollout. Nếu schema không backward-compatible, cần plan forward fix hoặc restore database có đánh giá data loss.

### 9.2. Khi nào restore database?

Restore database có thể cần khi:
- Dữ liệu bị corrupt.
- Migration làm mất hoặc biến đổi dữ liệu không thể sửa tại chỗ.
- Có lỗi ghi dữ liệu diện rộng.
- Recovery point được chọn là trạng thái hợp lệ trước sự cố.

Trước restore:
- Chốt thời điểm dừng writes.
- Xác định writes sau recovery point sẽ mất.
- Kiểm tra audit và external side effects.
- Đánh giá cách replay/reconcile.
- Có phê duyệt của data owner.
- Đảm bảo image/config tương thích với schema sau restore.

Không restore snapshot cũ chỉ để đưa code về bản trước nếu dữ liệu mới vẫn hợp lệ và có thể xử lý bằng forward fix.

### 9.3. Forward fix

Forward fix phù hợp khi:
- Schema migration đã commit và không thể downgrade an toàn.
- Candidate đã ghi state mới nhưng có thể sửa code để đọc/repair.
- Restore sẽ làm mất task hoặc catalog changes hợp lệ.
- External side effect đã xảy ra và không thể undo toàn bộ.

Forward fix cần:
- Image sửa lỗi mới.
- Migration bổ sung tương thích.
- Data repair/backfill có checkpoint.
- Validation trước/sau.
- Kế hoạch dừng nếu repair làm tăng lỗi.
- Audit record và owner.

## 10. Runbook nâng cấp và quay lại

### 10.1. Gate trước deploy

Chỉ bắt đầu khi:
- Candidate image đã qua test/security scan.
- Release manifest đầy đủ.
- Backup database và object storage verified.
- Restore rehearsal gần nhất đạt tiêu chí.
- Migration compatibility đã review.
- RPO/RTO và rollback owner được xác nhận.
- Dashboard/alerts sẵn sàng.
- Change window và communication path được phê duyệt.

### 10.2. Triển khai candidate

1. Chốt maintenance/release window.
2. Pause hoặc drain Scaffolder tasks có side effect theo policy.
3. Tạo recovery point và ghi backup manifest.
4. Apply migration theo trình tự đã duyệt.
5. Deploy image digest candidate.
6. Apply config revision candidate.
7. Chờ health/readiness và kiểm tra logs.
8. Chạy smoke tests cho login, Catalog, TechDocs và plugin.
9. Mở lại task submissions.
10. Theo dõi metrics và business outcomes.

### 10.3. Trigger dừng hoặc rollback

Định nghĩa ngưỡng trước release:
- Backend không Ready trong thời gian cho phép.
- Database migration lỗi hoặc lock quá ngưỡng.
- Authentication/identity resolution lỗi.
- Catalog không đọc được entity trọng yếu.
- Scaffolder task failure tăng bất thường.
- TechDocs không đọc/publish được theo yêu cầu.
- Permission policy cho phép vượt quyền.
- Error rate/latency vượt SLO.
- Data integrity check fail.
- External integration trỏ sai môi trường.

Security breach hoặc permission bypass là hard stop; dừng exposure và xử lý credential/policy ngay.

### 10.4. Rollback sequence

1. Dừng rollout và ngăn task mới có side effect nếu cần.
2. Ghi release ID, current image digest, config revision và migration revision.
3. Xác định sự cố thuộc code, config, schema, data hay dependency.
4. Chọn rollback image/config nếu compatibility đã được xác minh.
5. Nếu data corruption/migration irreversible, kích hoạt data recovery plan đã phê duyệt.
6. Khôi phục TechDocs object version nếu cần.
7. Khôi phục/reconcile Catalog source locations và providers.
8. Kiểm tra authentication, permissions và integrations.
9. Chạy smoke test và outcome test.
10. Xác nhận RPO/RTO, mở lại task submissions khi an toàn.
11. Ghi incident timeline và lessons learned.

### 10.5. Checklist quyết định nhanh

| Tình huống | Hành động ưu tiên |
|---|---|
| Candidate image lỗi, schema backward-compatible | Quay lại image digest trước |
| Config sai, secret vẫn hợp lệ | Khôi phục config revision |
| Secret bị lộ | Revoke/rotate, deploy config reference mới |
| Migration additive, data còn hợp lệ | Có thể rollback image sau compatibility test |
| Migration destructive | Không downgrade mù; forward fix hoặc restore có phê duyệt |
| Catalog entity thiếu nhưng Git source còn | Sửa provider/location và re-ingest |
| TechDocs artifact mất, source docs còn | Rebuild/publish từ toolchain đã pin |
| Search index lỗi | Rebuild index nếu RTO cho phép |
| Scaffolder task đang chạy | Xác định idempotency/side effect trước retry |
| Plugin external service outage | Disable/hold integration theo policy, giữ portal core hoạt động |

## 11. Xử lý Scaffolder task và external side effects

Scaffolder task có thể tạo repository, mở pull request, cấp tài nguyên hoặc gọi CI/CD. Restore database không thể tự undo những side effect đã xảy ra bên ngoài.

Trước upgrade:
- Xác định task nào đang chạy.
- Dừng nhận task mới trong cửa sổ cần thiết.
- Chờ task an toàn hoàn tất hoặc đánh dấu task cần reconcile.
- Lưu task ID, step state và external resource ID.
- Xác minh action có idempotency hoặc duplicate protection.
- Không tự động retry task chưa rõ đã publish repository hay chưa.

Sau restore:
- Đối chiếu task state với Git provider/CI.
- Xác định repository đã tạo.
- Kiểm tra task có thể resume/retry an toàn không.
- Đăng ký lại catalog entity nếu publish thành công nhưng register thất bại.
- Không xóa repository đã được team nhận ownership nếu chưa có phê duyệt.

Đây là lý do backup database đơn thuần chưa đủ cho recovery của portal tự phục vụ.

## 12. Bảo vệ và kiểm tra bản sao lưu

### 12.1. Encryption và access

- Mã hóa backup khi truyền và khi lưu.
- Dùng key management có kế hoạch recovery.
- Tách quyền backup writer và restore operator.
- Yêu cầu MFA/approval cho thao tác restore production.
- Audit download/export.
- Không chia sẻ dump database qua kênh không bảo mật.
- Giới hạn thời gian truy cập backup.
- Kiểm tra backup không chứa secret thô ngoài policy.

### 12.2. Integrity và tamper detection

Lưu checksum hoặc manifest:
- File size.
- SHA-256.
- Backup job ID.
- Snapshot ID.
- Creation timestamp.
- Source instance.
- Encryption key reference.
- Retention/immutability status.

Checksum chứng minh file không đổi so với lúc tính checksum; nó không chứng minh nội dung logic chính xác. Cần restore và functional validation.

### 12.3. Restore permissions

Backup cần được khôi phục ngay cả khi production identity provider hoặc secret manager gặp sự cố. Chuẩn bị:
- Break-glass role được phê duyệt.
- Credential recovery được bảo vệ riêng.
- Key access trong DR account/region.
- Runbook không phụ thuộc vào portal đang hỏng.
- Người có quyền và người phê duyệt rõ ràng.

Không lưu recovery password trong cùng nơi với backup mà không có kiểm soát độc lập.

## 13. Restore rehearsal và diễn tập định kỳ

Một rehearsal nên kiểm tra ít nhất ba kịch bản:

### Kịch bản A — Mất application image

- Deploy image trước từ immutable digest.
- Khôi phục config revision.
- Xác minh backend/frontend.
- Đo thời gian tới portal core healthy.

### Kịch bản B — Database migration gây lỗi

- Restore snapshot/PITR vào database cô lập.
- Deploy đúng image/schema pair.
- Kiểm tra Catalog, Scaffolder và plugin state.
- Đối chiếu các external side effects phát sinh sau recovery point.
- Đo data loss so với RPO và thời gian phục hồi.

### Kịch bản C — TechDocs object bị xóa hoặc lỗi

- Restore object version hoặc rebuild từ source.
- Xác minh publisher credentials và path.
- Mở tài liệu từ Component.
- Kiểm tra revision và quyền truy cập.

Trong mỗi lần diễn tập:
- Ghi người thực hiện và observer.
- Ghi start/end time.
- Ghi recovery point.
- Lưu command/output và test evidence.
- Ghi lỗi của runbook.
- Tạo action item có owner/deadline.
- Rehearse lại sau khi sửa lỗi nghiêm trọng.

### 13.1. Rehearsal scorecard

| Tiêu chí | Mục tiêu | Kết quả |
|---|---|---|
| Image identity | Digest trước restore đúng | |
| Database restore | Snapshot/PITR đúng | |
| Schema compatibility | Backend khởi động đúng schema | |
| Catalog | Entity và owner hợp lệ | |
| Scaffolder | Task state/side effect reconciled | |
| TechDocs | Artifact đọc được | |
| Authentication | User test login | |
| Authorization | Quyền đúng, không mở rộng | |
| Integrations | Đúng endpoint và scope | |
| RPO | Không vượt mục tiêu | |
| RTO | Không vượt mục tiêu | |
| Evidence | Có thể audit và tái hiện | |

## 14. Ví dụ timeline nâng cấp

Một kế hoạch minh họa cho portal có RTO 60 phút:

| Thời điểm | Hoạt động | Gate |
|---|---|---|
| T-60 phút | Freeze release/config và kiểm tra artifact | Digest/config đã chốt |
| T-45 phút | Pause task có side effect, tạo backup | Backup verified |
| T-30 phút | Kiểm tra migration plan và recovery point | Data owner xác nhận |
| T+00 | Chạy migration đã duyệt | Migration hoàn tất |
| T+10 | Deploy image/config candidate | Pods Ready |
| T+20 | Smoke test auth/catalog/TechDocs | Core flows pass |
| T+30 | Mở lại Scaffolder, quan sát | Error/latency trong ngưỡng |
| T+45 | Kiểm tra business outcomes | Owner và task tests pass |
| T+60 | Đóng change window hoặc kích hoạt recovery | RTO được giữ |

Đây là timeline giả lập. Mỗi bước cần thời lượng từ rehearsal thực tế. Nếu migration có thể mất 40 phút, không thể giữ nguyên timeline này.

## 15. Deliverables và tiêu chí nghiệm thu

Nộp một Recovery Readiness Bundle gồm:

| Deliverable | Nội dung tối thiểu |
|---|---|
| D1. State inventory | Database, object storage, Git, secrets, config, plugin state |
| D2. Release manifest | Commit, lockfile, package versions, image digest, config revision |
| D3. Backup policy | Frequency, RPO, retention, encryption, access |
| D4. Backup manifest | Snapshot/PITR ID, timestamp, checksum, object inventory |
| D5. Compatibility matrix | Image/plugin/schema/config compatibility |
| D6. Migration plan | Migration order, lock risk, expand-contract, forward/rollback path |
| D7. Restore runbook | Cô lập environment, thứ tự restore, validation |
| D8. Rollback runbook | Trigger, decision tree, owner và hành động |
| D9. Rehearsal report | RPO/RTO thực tế, test evidence, defects |
| D10. Reconciliation plan | Scaffolder, Git, CI/CD và external side effects |
| D11. Security evidence | Encryption, key access, RBAC, audit và retention |
| D12. Follow-up register | Rủi ro còn lại, owner, deadline |

### 15.1. Điều kiện nghiệm thu

Recovery readiness đạt khi:
- Artifact cũ và mới được xác định bằng digest/commit.
- Config và secret references có thể khôi phục hoặc rotate.
- Tất cả stateful dependencies đã có backup policy.
- Backup có metadata, checksum và retention.
- Database restore đã được thực hiện trong môi trường cô lập.
- TechDocs object restore hoặc rebuild đã được xác minh.
- Catalog/owner relationships được kiểm tra.
- Scaffolder task và external side effects có kế hoạch reconcile.
- Migration compatibility được review.
- Rollback image không được giả định tương đương rollback database.
- RPO/RTO được đo trong rehearsal.
- Runbook có owner, trigger và evidence.

Nếu chưa restore được backup, không đánh dấu backup là verified chỉ vì job báo thành công.

## 16. Những sai lầm thường gặp

1. **Chỉ lưu container image.** Portal còn database, object storage và config; backup phải bao phủ state và dependency.
2. **Dùng tag mutable làm rollback artifact.** Tag có thể trỏ sang image khác; pin digest.
3. **Backup database nhưng bỏ TechDocs.** Docs artifact có thể không còn hoặc rebuild không tái tạo đúng; versioning/backup object store.
4. **Coi Catalog là toàn bộ dữ liệu portal.** Scaffolder/plugin state và external integrations cũng có state; lập inventory theo từng thành phần.
5. **Cho rằng mọi Catalog data đều mất khi DB hỏng.** Nhiều entity có thể re-ingest từ Git/provider; xác định authoritative source và test re-ingestion.
6. **Cho rằng mọi Catalog data đều tái tạo được.** Location, provider config, processing state hoặc plugin-specific metadata có thể cần backup; xác minh cụ thể.
7. **Không lưu config revision.** Image đúng nhưng portal không khởi động do URL/provider/policy khác; version hóa config.
8. **Đưa secret vào release manifest.** Tạo rủi ro lộ credential; chỉ lưu secret reference/version.
9. **Coi base64 là encryption.** Kubernetes Secret manifest vẫn có thể lộ dữ liệu; dùng secret manager và encryption.
10. **Backup nhiều hệ thống ở các thời điểm không đồng bộ.** Restore có thể trộn database và object state; xác định cut-off/recovery point.
11. **Không test restore.** Backup có thể hỏng hoặc thiếu key; diễn tập thường xuyên.
12. **Downgrade image ngay sau migration.** Code cũ có thể không hiểu schema mới; kiểm tra backward compatibility.
13. **Giả định migration luôn có down migration an toàn.** Dữ liệu có thể mất không đảo ngược; thiết kế forward recovery.
14. **Restore database cũ mà không tính writes mới.** Mất repository/task/metadata hợp lệ; lập data reconciliation.
15. **Bỏ qua Scaffolder task đang chạy.** Task có thể publish repository hoặc deploy external resource; drain và reconcile side effect.
16. **Không giữ Git source và lockfile.** Không thể rebuild artifact tương ứng; bảo vệ source, commit và dependencies.
17. **Quên identity provider và secret rotation.** Portal lên nhưng không đăng nhập hoặc integration lỗi; có recovery procedure.
18. **Coi search index là authoritative.** Index thường có thể rebuild nhưng cần đo thời gian; phân loại derived state.
19. **Chỉ đo RTO tới HTTP 200.** Portal core có thể lên nhưng self-service hỏng; định nghĩa service recovery theo outcome.
20. **Không bảo vệ backup khỏi cùng failure domain.** Một credential có thể xóa cả production và backup; tách account/role và immutable retention.
21. **Không lưu evidence của rehearsal.** Không chứng minh được kế hoạch đã hoạt động; lưu report, timestamp và test results.
22. **Không có owner cho recovery.** Runbook không được thực thi khi sự cố xảy ra; chỉ định người quyết định và người thực hiện.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao backup image không đủ để phục hồi Backstage?

*Gợi ý trả lời:* Image chỉ chứa ứng dụng. Portal còn database, TechDocs object, config, secrets, source locations, plugin state và external dependencies.

**Câu 2.** Phân biệt RPO và RTO?

*Gợi ý trả lời:* RPO giới hạn mức dữ liệu có thể mất theo thời gian; RTO giới hạn thời gian để khôi phục dịch vụ ở mức đã định nghĩa.

**Câu 3.** Vì sao cần backup hoặc versioning TechDocs object storage nếu docs source nằm trong Git?

*Gợi ý trả lời:* Rebuild phụ thuộc toolchain và dependencies, có thể không tái tạo đúng artifact cũ hoặc không đạt RTO. Versioned object cho phép khôi phục nhanh và đối chiếu.

**Câu 4.** Có thể rollback image cũ sau khi database migration chạy không?

*Gợi ý trả lời:* Chỉ khi schema/data vẫn tương thích với image cũ và đã được kiểm thử. Migration destructive có thể buộc forward fix hoặc restore dữ liệu.

**Câu 5.** Vì sao phải xử lý Scaffolder task đang chạy trước backup cut-off?

*Gợi ý trả lời:* Task có thể tạo repository, pull request hoặc external resource. Database snapshot và external side effect không tự đồng bộ với nhau.

**Câu 6.** Khi nào Catalog có thể được re-ingest thay vì restore nguyên trạng?

*Gợi ý trả lời:* Khi source locations/providers và Git metadata là authoritative, còn truy cập được và đã test ingestion; cần xác minh owner relationships cùng entity references sau khi nạp lại.

**Câu 7.** Checksum backup có chứng minh restore thành công không?

*Gợi ý trả lời:* Không. Checksum chỉ phát hiện thay đổi file so với checksum đã tạo. Cần restore và functional/integrity checks.

**Câu 8.** Tại sao phải diễn tập trong môi trường cô lập?

*Gợi ý trả lời:* Tránh recovery test ghi đè production, gửi notification hoặc tạo repository/deployment thật; đồng thời đo RPO/RTO mà không gây ảnh hưởng dịch vụ đang chạy.

**Câu 9.** Khi nào forward fix an toàn hơn restore database cũ?

*Gợi ý trả lời:* Khi state mới vẫn hợp lệ, migration không thể downgrade và restore sẽ làm mất writes hợp lệ sau recovery point. Forward fix cần migration/data repair có kiểm soát.

**Câu 10.** Bằng chứng tối thiểu để gọi một kế hoạch rollback là đã kiểm chứng?

*Gợi ý trả lời:* Có rehearsal thực tế với image/config/schema tương ứng, backup được restore, các luồng quan trọng hoạt động, RPO/RTO đo được và report có evidence/owner.

## Kết luận

Một kế hoạch quay lại Backstage đáng tin phải bắt đầu từ inventory state, release identity và mục tiêu RPO/RTO. Lưu image bằng digest, version hóa cấu hình, bảo vệ secrets, backup database có recovery point rõ ràng, giữ TechDocs object và authoritative Git sources, đồng thời xác định dữ liệu nào có thể rebuild.

Trước khi nâng cấp, kiểm tra migration và compatibility giữa image cũ/mới với schema và plugin state. Diễn tập restore trong môi trường cô lập, xác minh Catalog, owner, Scaffolder, TechDocs, authentication và integrations. Khi có sự cố, chọn rollback image/config, restore data hoặc forward fix dựa trên bằng chứng về compatibility và side effects. Chỉ gọi kế hoạch đã kiểm chứng khi restore thực sự chạy được, RPO/RTO được đo và runbook có thể được người khác thực hiện.

