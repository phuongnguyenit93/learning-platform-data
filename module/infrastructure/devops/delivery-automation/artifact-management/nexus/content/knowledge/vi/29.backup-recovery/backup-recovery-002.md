# Sao lưu cơ sở dữ liệu cùng blob store tương ứng

> **Chương:** Sao lưu và phục hồi  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Lập kế hoạch và thực hiện backup nhất quán cho database, blob store và dữ liệu file system của Sonatype Nexus Repository; phân biệt PostgreSQL và H2; xác định RPO/RTO; kiểm tra backup; restore đúng recovery point; xác minh và repair consistency sau phục hồi.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích database và blob store lưu hai phần dữ liệu liên kết với nhau như thế nào.
2. Xác định các thành phần bắt buộc trong một backup set có thể restore.
3. Phối hợp thời điểm backup database và các blob store tương ứng.
4. Chọn quy trình backup phù hợp cho PostgreSQL-backed hoặc H2-backed deployment.
5. Bảo vệ Node ID, application configuration, data directory, keystore và external storage.
6. Phân biệt snapshot, logical backup, physical backup, replication và export task.
7. Restore database và blob store từ cùng recovery point.
8. Nhận diện rủi ro khi database và blob store được restore ở các thời điểm khác nhau.
9. Dùng Data Repair Tasks/Recovery Mode đúng quy trình khi metadata và storage lệch nhau.
10. Kiểm thử restore, đo RPO/RTO và lưu evidence để chứng minh backup có thể sử dụng.

**Nguyên tắc quan trọng:** database chứa metadata và tham chiếu tới blob; blob store giữ nội dung artifact. Backup database mà không backup blob store tương ứng, hoặc backup blob store ở thời điểm lệch quá xa, có thể tạo trạng thái không nhất quán sau restore. Hãy coi database, blob stores và dữ liệu file system cần thiết là một backup set có cùng recovery point. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

## 2. Nexus lưu dữ liệu ở đâu?

Một Nexus Repository deployment có nhiều thành phần dữ liệu:

| Thành phần | Nội dung | Vai trò trong restore |
|---|---|---|
| Database | Component/asset metadata, repository configuration, security/configuration records và tham chiếu | Giúp Nexus biết artifact tồn tại ở đâu và cách phục vụ |
| Blob store | Binary content của artifact, manifest và blob theo repository format | Cung cấp bytes thực tế cho Maven/npm/Docker/Raw... |
| Data directory | Cấu hình, task state, keystore/node identity và dữ liệu runtime | Khôi phục danh tính và cấu hình instance |
| Application/install directory | Nexus binaries, libraries và cấu hình triển khai | Cần version tương thích khi khởi động |
| External services | PostgreSQL, S3/object storage, shared filesystem, secret manager, load balancer | Phải có backup/restore riêng theo kiến trúc |

Ví dụ data directory mặc định thường gặp:

```text
../sonatype-work/nexus3
```

Blob store dạng file thường nằm dưới data directory, tại thư mục blobs. Đây chỉ là layout mặc định. Triển khai thực tế có thể cấu hình nhiều blob store ở path riêng, object storage hoặc database bên ngoài. Phải inventory cấu hình và repository-to-blob-store mapping trước khi backup. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 2.1. Database không chứa toàn bộ artifact bytes

Database giữ metadata và tham chiếu; blob store giữ nội dung file. Ví dụ một Maven component có coordinates và asset records trong database, trong khi POM/JAR bytes nằm ở blob store.

Nếu restore database mới hơn blob store:
- Database có thể tham chiếu tới asset chưa có bytes tương ứng.
- Download có thể lỗi hoặc asset bị thiếu.

Nếu restore blob store mới hơn database:
- Blob/metadata tồn tại ở storage nhưng database không có record tương ứng.
- Có thể xuất hiện dữ liệu mồ côi hoặc artifact không hiển thị trong Browse/Search.

Không coi hai phần này là các backup độc lập có thể ghép tùy ý.

### 2.2. Sơ đồ consistency boundary

```mermaid
flowchart LR
  C["Maven / npm / Docker / CI client"] --> N["Nexus Repository"]
  N --> DB[("Database: component, asset metadata")]
  N --> BS[("Blob store: artifact bytes")]
  N --> FS[("Data directory: config, keystore, node ID")]
  DB -. "References blob records" .-> BS
  DB -. "Instance metadata and config" .-> FS
```

Một recovery point hợp lệ phải giữ quan hệ của database records với blob content và cấu hình tương ứng.

## 3. Backup set đầy đủ cần những gì?

### 3.1. Database

- PostgreSQL: database backup/snapshot theo công cụ PostgreSQL hoặc managed database provider.
- H2: offline copy toàn bộ database directory khi Nexus đã dừng, hoặc task Admin - Backup H2 Database được hỗ trợ.
- Không dùng task export H2 thay thế cho backup PostgreSQL.
- Không khôi phục riêng lẻ một file database từ tập backup nhiều file; dùng đầy đủ files thuộc cùng timestamp/recovery point.

### 3.2. Blob stores

- File blob store: backup directory chứa blobs.
- S3/object blob store: dùng cơ chế backup/replication của cloud provider, bảo đảm IAM, encryption, versioning và retention.
- Nhiều blob store: backup tất cả store mà repository đang tham chiếu.
- Ghi lại tên blob store, bucket/path, region, encryption key và mapping repository.

Với S3 replication, Sonatype lưu ý cả source và destination bucket cần bật versioning. Replication không tự bao gồm database; vẫn phải phối hợp database backup. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 3.3. Node ID

Mỗi Nexus instance có ID riêng. Cần backup các file trong:

```text
$data-dir/keystores/node/
```

Khi restore hoặc chuyển sang server khác, đưa lại các file Node ID vào đúng vị trí trước khi start Nexus. Sonatype nêu Node ID cần thiết để blob storage metrics (size/count) và Nexus Firewall reports hoạt động đúng sau restore/move. Không để mất hoặc tự tạo ID mới nếu mục tiêu là phục hồi cùng instance identity. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 3.4. Application và data configuration

Backup/ghi lại:
- Application directory và Nexus version/build.
- Data directory, loại trừ blobs nếu đã backup riêng để tránh trùng dữ liệu.
- nexus.properties và custom JVM/launcher/service settings.
- Custom keystore/truststore, certificate chain và cấu hình TLS.
- Script, scheduled task configuration và integration settings do tổ chức quản lý.
- Reverse proxy/load balancer config, DNS và firewall ở kho cấu hình hạ tầng.
- Thông tin external database, object store và encryption/KMS key reference.

Không ghi password, private key hoặc secret plaintext vào inventory. Dùng secret manager và lưu reference, owner, rotation instructions.

### 3.5. Manifest của backup set

Mỗi backup set nên có manifest:

```yaml
backupSet:
  id: nexus-prod-2026-11-30T020000Z
  nexusVersion: "3.x.y"
  edition: "licensed-edition"
  database:
    type: postgresql
    recoveryPoint: "2026-11-30T02:00:00Z"
    backupReference: "vault://nexus/db/prod/backup-20261130"
  blobStores:
    - name: default
      type: file
      backupReference: "vault://nexus/blob/default/backup-20261130"
    - name: docker
      type: s3
      backupReference: "s3://dr-backup/nexus/docker/versioned-prefix"
  nodeIdBackup: "vault://nexus/node-id/prod"
  configBackup: "vault://nexus/config/prod/backup-20261130"
  encryptionKeyReference: "kms://platform/nexus-backup"
  validated: false
```

Đây là ví dụ record nội bộ, không phải schema Nexus. Không đưa credential, secret hoặc private key trực tiếp vào manifest. recoveryPoint phải phản ánh thời điểm thực tế của từng backup object và mức chênh lệch giữa chúng.

## 4. RPO, RTO và consistency window

Trước khi chọn lịch backup, thống nhất hai mục tiêu:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa tổ chức chấp nhận mất, tính từ thời điểm sự cố về recovery point cuối.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ về mức hoạt động được chấp nhận.

Ví dụ:
- RPO 1 giờ: tổ chức chấp nhận tối đa khoảng 1 giờ publish/metadata mới có thể mất.
- RTO 4 giờ: mục tiêu khôi phục khả năng resolve/publish cần thiết trong 4 giờ.

Đây là mục tiêu ví dụ, phải được phê duyệt theo criticality và chi phí.

### 4.1. Vì sao backup gần cùng thời điểm?

Database ghi metadata và trỏ tới blob; upload artifact có thể tác động cả hai. Nếu database snapshot lúc 02:00 nhưng blob store snapshot lúc 04:00, artifact được upload trong khoảng đó có thể có blob nhưng không có metadata sau restore database 02:00. Ngược lại nếu database mới hơn blob backup, database có thể trỏ tới bytes chưa được khôi phục.

Sonatype khuyến nghị backup database và repository data ở khoảng thời gian gần nhau để giảm state drift. Với PostgreSQL-backed deployment, Nexus không có global read-only mode; một số download request cũng có thể cập nhật metadata. Nếu cần mức consistency mạnh nhất giữa PostgreSQL và blob store, Sonatype hướng dẫn dừng Nexus trong backup window. [Sonatype — PostgreSQL Backup and Restore](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

### 4.2. Chọn phương án nhất quán

| Phương án | Mức consistency | Tác động vận hành |
|---|---|---|
| Stop Nexus, backup DB và blobs | Mạnh, dễ lý giải recovery point | Downtime trong backup window |
| Database snapshot + coordinated blob snapshot | Có thể đạt tốt nếu storage/provider hỗ trợ orchestration | Cần orchestration, timestamp và test kỹ |
| Backup độc lập không phối hợp | Drift cao, rủi ro thiếu/mồ côi artifact | Tránh dùng làm production strategy |

Không giả định snapshot database và object store có transaction chung. Thiết kế thứ tự freeze/write quiescence hoặc provider orchestration phù hợp; ghi rõ consistency guarantee trong runbook.

## 5. Backup deployment dùng PostgreSQL

PostgreSQL là database được Sonatype khuyến nghị cho production deployments. Database backup cần được thực hiện bên ngoài Nexus bằng PostgreSQL-native tooling hoặc managed database backup của infrastructure provider. Không có Nexus task tương đương Admin - Backup H2 Database cho PostgreSQL. [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html)

### 5.1. Chuẩn bị

1. Xác định PostgreSQL host/cluster, database name, version và backup owner.
2. Chọn backup method: physical/base backup, WAL/PITR hoặc managed snapshot theo tiêu chuẩn PostgreSQL/provider.
3. Inventory toàn bộ blob store và storage class.
4. Xác định RPO/RTO và retention.
5. Chọn backup window; nếu yêu cầu consistency mạnh nhất, đưa Nexus vào maintenance/stop theo runbook.
6. Xác minh database backup và blob snapshots có thể liên kết cùng recovery point.
7. Backup data directory cần thiết, Node ID, configuration và encryption references.
8. Bảo đảm backup mã hóa, access-controlled và off-site/independent failure domain phù hợp.

### 5.2. Ví dụ PostgreSQL physical backup

Lệnh sau là ví dụ công cụ PostgreSQL; phải điều chỉnh theo version, authentication, replication role và backup architecture:

```bash
pg_basebackup \
  --host=postgres.example.internal \
  --port=5432 \
  --username=nexus_backup \
  --pgdata=/backup/nexus/postgres/base \
  --format=plain \
  --wal-method=stream \
  --checkpoint=fast \
  --progress
```

Lưu ý:
- Không đưa password literal vào command line hoặc shell history.
- Dùng credential file được bảo vệ hoặc secret injection theo policy.
- Bảo đảm backup role và replication permissions đã được cấu hình.
- Lưu WAL/archive đầy đủ nếu cần PITR.
- Không gzip/ungzip output PostgreSQL custom format tùy tiện; tuân thủ format của công cụ backup.
- Kiểm tra exit code, backup manifest, WAL availability và log.
- pg_basebackup là một phương án; không phải bắt buộc duy nhất. Có thể sử dụng backup managed của cloud provider.

### 5.3. Phối hợp với blob store

Nếu blob store là file-based:
- Snapshot/backup directory chứa blobs.
- Ghi timestamp và source volume/snapshot ID.
- Nếu dùng incremental file backup, thực hiện initial sync và final sync/freeze theo hướng dẫn storage tool; không giả định một bản rsync duy nhất khi Nexus vẫn ghi liên tục tạo snapshot nhất quán.

Nếu blob store là S3:
- Dùng backup/replication khả dụng của AWS.
- Bật versioning ở source và destination nếu dựa vào S3 replication.
- Bảo vệ bucket policy, KMS key, object lock/retention khi cần.
- Ghi bucket, prefix, region, replication lag và recovery permission.
- Xác minh object versions đọc được từ DR account/region.

### 5.4. Không có global read-only mode cho PostgreSQL

Với PostgreSQL-backed deployment, Nexus không hỗ trợ global read-only mode. Một số download có thể ghi metadata trong DB. Nếu cần consistency mạnh nhất giữa database và blob store, hướng dẫn Sonatype khuyến nghị stop Nexus trong quá trình backup. Nếu dùng snapshot online, hiểu và chấp nhận consistency model của database/provider và storage, sau đó test restore. [Sonatype — PostgreSQL Backup and Restore](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

## 6. Backup deployment dùng H2

H2-backed deployment có hai phương án trong tài liệu Sonatype: offline backup database directory khi Nexus dừng, hoặc task Admin - Backup H2 Database.

### 6.1. Offline H2 backup

Đây là phương án dễ hiểu về consistency:

1. Đưa Nexus vào maintenance window.
2. Stop Nexus theo service manager/operating system.
3. Xác nhận process đã dừng.
4. Backup toàn bộ thư mục data directory/db.
5. Backup tất cả blob store tương ứng tại cùng recovery point.
6. Backup Node ID và custom configuration/data files.
7. Ghi version, timestamps, backup tool và checksum.
8. Start Nexus và kiểm tra service.

Sonatype khuyến nghị backup offline định kỳ vì copy database files trong khi Nexus đang chạy có thể bắt phải file đang được sửa. Không sao chép vài file được chọn; backup trọn directory và phục hồi toàn bộ files từ cùng thời điểm. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

### 6.2. Backup H2 bằng scheduled task

Nexus có task **Admin - Backup H2 Database**:
- Cấu hình Location là relative path nơi Nexus lưu backup.
- Khi chạy, task tạo ZIP chứa H2 database, ví dụ file nexus.mv.db.
- Write access tạm thời bị suspend trong khi task tạo backup.
- Sonatype khuyến nghị schedule vào off-hours khi phù hợp.
- Blob stores chứa components phải được backup tại cùng thời điểm task chạy.

Task tạo backup database; không coi ZIP này là toàn bộ Nexus deployment. Vẫn cần blob stores, Node ID và các dữ liệu file system khác theo Prepare a Backup. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

### 6.3. Restore H2

1. Stop Nexus.
2. Với offline backup, thay toàn bộ files trong data directory/db bằng database files từ backup cùng thời điểm.
3. Với task backup, giải nén ZIP và thay database files theo package/timestamp.
4. Restore blob stores tương ứng với đúng recovery point đó.
5. Restore Node ID files vào data directory/keystores/node.
6. Restore cấu hình/data files cần thiết.
7. Kiểm tra ownership/permissions.
8. Start Nexus và xem startup logs.
9. Kiểm tra component/asset consistency, repositories và canary download.

Không restore từng database file riêng lẻ từ một backup set nhiều file. Không ghép H2 database từ timestamp này với blob store timestamp khác nếu chưa có kế hoạch reconciliation phù hợp.

## 7. Backup blob store

### 7.1. File blob store

Với file blob store:
- Xác định đường dẫn thực tế trong repository configuration.
- Backup directory đầy đủ theo cùng recovery point database.
- Giữ directory layout và file metadata.
- Bảo toàn permissions, owner, timestamps nếu backup tooling hỗ trợ.
- Mã hóa backup at rest và kiểm soát quyền đọc.
- Kiểm tra snapshot/backup hoàn tất, không chỉ job được schedule.

Nếu backup data directory cùng lúc backup blobs riêng, loại trừ thư mục data directory/blobs khỏi backup data-directory thứ hai để tránh duplicate dữ liệu và chi phí.

### 7.2. S3/object blob store

Với object store:
- Dùng native backup/replication theo provider.
- Bảo vệ bucket, versioning, region, replication rule, KMS key và IAM.
- Đảm bảo Nexus DR identity có thể đọc object ở destination.
- Ghi lại bucket/version/prefix và replication status.
- Kiểm thử khôi phục object sample và lượng dữ liệu đại diện.
- Không chỉ backup database và cho rằng object references tự được phục hồi.

Sonatype nêu S3 replication có thể được dùng trong backup/DR strategy; cả source và destination bucket phải bật versioning. Với storage provider khác, theo dõi tài liệu provider về supported backup/recovery. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 7.3. Nhiều blob store

Nếu instance dùng nhiều blob store:
1. Inventory mọi blob store.
2. Lập repository-to-blob-store mapping.
3. Backup từng store được repository tham chiếu.
4. Ghi timestamp và snapshot/reference riêng.
5. Kiểm tra encryption key và DR access.
6. Không bỏ sót store dành riêng cho Docker, Raw hoặc repository mới tạo.
7. Phối hợp mọi snapshot với database recovery point.

### 7.4. Node ID và storage metrics

Khôi phục Node ID từ backup vào đúng path trước khi khởi động. Sau restore, xác minh:
- Node identity được giữ đúng.
- Blob store metrics size/count có số liệu hợp lệ.
- Nexus Firewall reports nếu dùng tính năng này có thể hoạt động.
- Node không đăng ký nhầm identity của instance khác.

## 8. Backup application directory và cấu hình

Nên lưu:
- Nexus installation directory/version/build.
- Data directory metadata và cấu hình.
- nexus.properties, JVM args, service unit/container configuration.
- Custom certificate/keystore/truststore.
- Reverse proxy/ingress/load balancer config.
- Repository export/inventory, Blob Store mapping và task configuration.
- Secret reference, encryption key ID, owner và rotation runbook.
- License/entitlement reference theo quy trình bảo mật nội bộ.

Application binaries có thể được cài lại từ package/container image tương ứng, nhưng phải biết chính xác version và deployment configuration. Không khôi phục install version khác rồi kết nối data directory nếu chưa kiểm tra compatibility và upgrade path. Không trộn backup config của một version với database/blob snapshot thuộc trạng thái schema khác.

## 9. Encryption, access control và off-site copy

Backup chứa binary, metadata, repository names, user/configuration state và đôi khi dữ liệu nhạy cảm. Bảo vệ:
- Encryption in transit và at rest.
- KMS/encryption key backup hoặc quy trình recover key.
- IAM/ACL tách biệt với production admin.
- MFA/approval cho thao tác delete/restore backup.
- Immutable retention/object lock nếu policy yêu cầu chống ransomware.
- Off-site hoặc cross-account/cross-region copy.
- Audit download/restore/delete backup.
- Secret không được ghi vào manifest hoặc job logs.

Không đặt database dump, blob snapshot hoặc encryption key chung trong một bucket/account mà một compromised Nexus credential có thể xóa toàn bộ. Tách blast radius giữa production, backup operator và DR operator.

## 10. Kiểm tra backup có thể phục hồi

Backup job thành công chỉ chứng minh công cụ tạo output; không chứng minh output khôi phục được.

### 10.1. Automated verification

Sau mỗi lần backup:
- Kiểm tra exit code và job status.
- Xác nhận file/snapshot/object tồn tại.
- Ghi dung lượng, checksum/manifest và timestamp.
- Xác nhận database backup completion marker/manifest.
- Xác nhận blob snapshot/versioning/replication status.
- Xác nhận Node ID/config backup.
- Đối chiếu backup set ID và recovery point drift.
- Gửi alert nếu một thành phần thiếu hoặc quá hạn.

### 10.2. Restore drill

Định kỳ restore sang môi trường isolated:
1. Provision database/storage tương đương.
2. Restore database.
3. Restore blob store snapshot cùng recovery point.
4. Restore Node ID và cấu hình phù hợp.
5. Khởi động Nexus theo version đã ghi trong manifest.
6. Kiểm tra startup, health, repository list và Blob Store mapping.
7. Search component mẫu.
8. Download artifact mẫu và so SHA-256.
9. Test nhiều format đại diện.
10. Chạy read-only CI canary hoặc pipeline test.
11. Ghi thời gian restore và lỗi gặp phải.
12. Xóa/giữ môi trường drill theo security policy.

Không test restore trực tiếp đè production. Dùng isolated network/hostname để tránh client hoặc pipeline vô tình publish vào môi trường DR test.

### 10.3. Kiểm tra nhiều lớp

| Lớp | Bằng chứng |
|---|---|
| Backup artifact | Database dump/snapshot và blob objects tồn tại |
| Integrity | Checksum/manifest đọc lại được |
| Consistency | Database và blob store cùng recovery point |
| Application | Nexus khởi động, không có startup corruption |
| Repository | Hosted/proxy/group configuration hiển thị đúng |
| Artifact | Search và download đúng bytes/digest |
| Pipeline | Consumer đọc được artifact theo endpoint |
| Operations | Metrics, logs, auth và alert hoạt động |

## 11. Restore database và blob store

### 11.1. Nguyên tắc chung

Trước restore:
- Mở incident/change record.
- Chọn backup set đã được validate.
- Xác định target RPO/RTO.
- Dừng/isolated Nexus để tránh ghi vào storage trong lúc thay dữ liệu.
- Xác nhận database, blob store và config là cùng recovery point.
- Bảo vệ bản hiện trạng bị lỗi để phục vụ forensic nếu cần.
- Kiểm tra version/schema compatibility.
- Chỉ định operator database, storage và Nexus.

### 11.2. Thứ tự restore tổng quát

```mermaid
flowchart TD
  A["Declare recovery and freeze writes"] --> B["Select validated backup set"]
  B --> C["Restore PostgreSQL/H2 database"]
  C --> D["Restore corresponding blob stores"]
  D --> E["Restore Node ID and required config"]
  E --> F["Start Nexus in isolated/controlled mode"]
  F --> G["Verify health and data consistency"]
  G --> H{"DB/blob consistent?"}
  H -->|Yes| I["Run read/write canaries"]
  H -->|No| J["Recovery Mode / Data Repair Tasks"]
  J --> K["Verify repair results"]
  K --> I
  I --> L["Return traffic and monitor"]
```

Trong thực tế, thứ tự DB/blob/config chi tiết phải theo phương thức backup và storage provider; sơ đồ là luồng kiểm soát tổng quát. Không start Nexus với database mới và blob store cũ đang được production khác ghi vào.

### 11.3. Restore PostgreSQL

1. Restore PostgreSQL bằng phương thức tương ứng đã dùng khi backup (native PostgreSQL hoặc cloud provider).
2. Restore blob store ở recovery point tương ứng.
3. Restore required Nexus file system data, gồm Node ID/config.
4. Kiểm tra database role/connection, schema và permissions.
5. Khởi động Nexus có kiểm soát.
6. Kiểm tra log và health.
7. Nếu DB/blob lệch nhau, thực hiện Data Repair workflow được tài liệu hỗ trợ; với self-hosted deployment, Recovery Mode và Data Repair Tasks được dùng để reconcile.

Sonatype lưu ý PostgreSQL backup/restore phải do PostgreSQL-native hoặc provider tooling thực hiện ngoài Nexus; restore database và blob storage phải được điều phối. [Sonatype — PostgreSQL Backup and Restore](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

### 11.4. Restore H2

1. Stop Nexus.
2. Restore toàn bộ database files từ offline backup hoặc task backup cùng timestamp.
3. Restore blob store đã backup cùng thời điểm.
4. Restore Node ID vào đúng vị trí.
5. Restore custom config và kiểm tra quyền file.
6. Start Nexus.
7. Xem startup log, health/status và repository.
8. Test search/download và digest.

Nếu database và blob store được tạo ở thời điểm khác nhau, Sonatype hướng dẫn chạy reconciliation phù hợp để sửa khác biệt. Không tự sửa records bằng SQL hoặc xóa blob thủ công.

## 12. Data Repair khi database và blob store lệch nhau

### 12.1. Vì sao mismatch xảy ra?

Một artifact có ba phần dữ liệu liên quan:
1. Binary file được ghi vào storage.
2. Metadata file được lưu cùng directory với binary.
3. Database entry được ghi để Nexus quản lý component/asset.

Restore database và blob từ thời điểm khác nhau có thể khiến một trong ba phần không đồng nhất.

Ví dụ:
- Database backup cũ hơn blob: blob/metadata có thể tồn tại nhưng database row thiếu.
- Database backup mới hơn blob: database row tham chiếu binary không có.
- Restore nhầm một blob store: chỉ một nhóm repository/format gặp lỗi.
- Replication lag: destination bucket chưa có đầy đủ object tại recovery point mong muốn.

### 12.2. Task mới từ Nexus 3.84.0

Sonatype đổi tên Data Repair Tasks trong Nexus Repository 3.84.0:
- **Verify and Repair Data Consistency** đổi thành **Repair - Data Repair Plan**.
- **Execute Plan Data Repair** đổi thành **Repair - Execute Data Repair Plan**.

Các task mới thay thế **Reconcile Component Database From Blob Store** cho các recovery scenario, nhanh và linh hoạt hơn; có thể giới hạn time range và ưu tiên blob store/repository. [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html)

### 12.3. Repair an toàn

1. Giữ Nexus ở recovery/maintenance mode theo tài liệu và support guidance.
2. Chọn đúng database và blob store snapshot.
3. Chạy bước verify/plan để xác định discrepancy.
4. Review plan và tác động trước khi execute.
5. Chỉ repair phạm vi được hiểu rõ; lưu report/plan output.
6. Theo dõi task logs.
7. Chạy verify consistency sau repair.
8. Kiểm tra component search, asset download và checksum.
9. Nếu mismatch nghiêm trọng hoặc không hiểu kết quả, liên hệ Sonatype Support trước khi chạy destructive repair.

Không chạy task repair lặp lại theo kiểu thử-sai. Không xóa database row hoặc blob bằng SQL/filesystem thủ công. Repair là thao tác thay đổi trạng thái; giữ forensic copy và backup hiện trạng trước đó.

## 13. Sai lầm backup/restore thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Chỉ backup database | Metadata trỏ tới blob không tồn tại | Backup DB cùng blob stores |
| Chỉ backup blob store | Artifact bytes tồn tại nhưng metadata/config thiếu | Bao gồm database và data files |
| Snapshot database và blob lệch thời gian | Missing/orphan components/assets | Coordinate recovery point |
| Copy H2 khi Nexus đang ghi | Database backup có thể inconsistent | Offline backup hoặc H2 backup task |
| Restore một file H2 riêng lẻ | Database không đầy đủ | Restore toàn bộ files cùng timestamp |
| Dùng H2 backup task cho PostgreSQL | Sai cơ chế backup | PostgreSQL-native/provider tooling |
| Quên Node ID | Blob metrics/Firewall reporting sai sau restore/move | Backup và restore node directory |
| Quên custom config/keystore | TLS, proxy, auth hoặc integration không hoạt động | Inventory config và secrets |
| Backup không giữ KMS key | Có dữ liệu nhưng không decrypt được | Backup key/DR access theo policy |
| Chưa từng restore drill | Không biết backup có dùng được không | Test restore định kỳ |
| Nhầm blob replication với DB backup | DR site thiếu metadata hoặc object version | Protect database và object store song song |
| Tự sửa DB/blob bằng tay | Hỏng thêm reference/index/metadata | Dùng supported restore/Data Repair flow |

## 14. Thiết kế lịch backup và retention

Một kế hoạch phải dựa RPO/RTO và mức thay đổi của artifact:

| Nhóm | Ví dụ chính sách | Lưu ý |
|---|---|---|
| PostgreSQL | Continuous/WAL archive + periodic base backup hoặc managed snapshots | Test PITR và DB restore |
| H2 | Offline backup hoặc scheduled H2 backup task | Write access bị suspend trong backup task |
| File blob store | Coordinated volume snapshots/incremental backup | Timestamp khớp DB |
| S3 blob store | Versioning + replication/backup | Cần source/destination versioning nếu dùng replication |
| Node ID/config | Backup sau mỗi thay đổi và cùng backup set | Giữ identity/config |
| Full restore drill | Định kỳ theo criticality và sau thay đổi kiến trúc | Đo RTO thực tế |

Retention cần có:
- Backup gần nhất đủ đáp ứng RPO.
- Daily/weekly/monthly points theo policy.
- Off-site/cross-account copy.
- Immutable retention nếu cần chống ransomware.
- Legal/compliance retention phù hợp.
- Quy trình hết hạn/xóa backup có approval và audit.

Không giữ vô hạn mọi backup nếu chi phí/secret exposure tăng; cũng không xóa backup cuối cùng đã được restore-test trong recovery chain. Kiểm tra chuỗi WAL/PITR còn đủ để đạt recovery point mong muốn.

## 15. Lab: tạo backup set và restore isolated

**Bối cảnh:** một Nexus lab có Maven hosted, npm proxy, Docker hosted và hai blob store. Database là PostgreSQL hoặc H2 tùy lab.

### Phần A — inventory

1. Ghi Nexus version/edition và database type.
2. Ghi application directory và data directory.
3. Liệt kê repositories và Blob Store mapping.
4. Ghi file/object-store path, bucket, region và encryption key reference.
5. Backup Node ID, custom config và keystore/truststore.
6. Xác định RPO, RTO và recovery point target.

### Phần B — backup

Với PostgreSQL:
1. Chọn PostgreSQL-native/provider backup method.
2. Chọn backup window; nếu cần consistency mạnh nhất, stop Nexus.
3. Backup database và blob stores ở khoảng thời gian tương ứng.
4. Backup Node ID/config.
5. Ghi manifest, timestamps, checksum và exit status.

Với H2:
1. Chọn offline backup hoặc Admin - Backup H2 Database task.
2. Nếu offline, stop Nexus và backup full database directory.
3. Backup blob stores cùng recovery point.
4. Backup Node ID/config.
5. Nếu dùng task, ghi vị trí ZIP và xác nhận write suspension window.

### Phần C — restore drill

1. Tạo isolated host/VM/container và database/storage tương ứng.
2. Restore DB.
3. Restore blob stores cùng recovery point.
4. Restore Node ID/config.
5. Start Nexus và xem logs.
6. Verify consistency/Data Repair plan nếu cần.
7. Search một Maven component và tải POM/JAR.
8. Tải npm package, Docker image manifest/layer và Raw artifact đại diện.
9. So SHA-256 với release manifest.
10. Chạy read canary và xác nhận client trust/authorization.
11. Đo RTO và dữ liệu mất so với recovery point để tính RPO.
12. Ghi lỗi, owner và action cải tiến.

### Bảng kết quả lab

```text
Nexus version / edition: _________________________________
Database type/version: ___________________________________
Application directory: ___________________________________
Data directory: __________________________________________
Blob store inventory/mapping: ____________________________
Backup set ID: ___________________________________________
Database backup method/reference: _________________________
Blob backup references: __________________________________
Database recovery point: _________________________________
Blob recovery point(s): __________________________________
Maximum recovery-point drift: ____________________________
Node ID/config backup verified: ___________________________
Encryption key/DR access verified: _______________________
Backup integrity/checksum: ________________________________
Isolated restore start/end: _______________________________
Restore duration (RTO): ___________________________________
Data loss window (RPO): __________________________________
Consistency check/Data Repair result: _____________________
Artifact readback/digest verification: ____________________
Pipeline canary result: ___________________________________
Follow-up / owner / review date: __________________________
```

## 16. Câu hỏi tự kiểm tra

1. Vì sao database và blob store phải được backup tương ứng?
2. Database lưu thông tin gì và blob store lưu thông tin gì?
3. Một backup set của Nexus cần các thành phần nào ngoài database?
4. Node ID được lưu ở đâu và vì sao phải restore?
5. RPO khác RTO thế nào?
6. Vì sao snapshot database và S3 blob store không mặc nhiên atomic?
7. PostgreSQL backup được thực hiện bằng công cụ nào?
8. Vì sao Nexus không có global read-only mode cho PostgreSQL?
9. Khi nào nên stop Nexus để đạt consistency mạnh nhất?
10. H2 offline backup khác Admin - Backup H2 Database task thế nào?
11. Vì sao H2 write access bị suspend khi task chạy?
12. Vì sao không restore từng file database riêng lẻ?
13. Source và destination S3 bucket cần điều kiện gì nếu dùng replication?
14. Data directory/blobs cần xử lý thế nào nếu backup riêng?
15. Vì sao backup thành công chưa chứng minh restore thành công?
16. Data Repair Tasks đổi tên như thế nào từ Nexus 3.84.0?
17. Khi nào cần Recovery Mode hoặc liên hệ Sonatype Support?
18. Vì sao không tự sửa database/blob trực tiếp?
19. Một restore drill cần kiểm tra artifact và pipeline ra sao?
20. Backup retention cần cân bằng những yếu tố nào?

## 17. Tài liệu tham khảo chính thức

1. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — backup database, blob stores, Node ID, install/data directories và consistency.
2. [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — phân nhánh quy trình H2/PostgreSQL và DR.
3. [Sonatype — Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html) — PostgreSQL-native/provider backup, consistency và restore.
4. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html) — offline H2 backup, scheduled task và restore.
5. [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html) — repair plan/execute plan và consistency reconciliation từ 3.84.0.
6. [Sonatype — Database Options](https://help.sonatype.com/en/database-options.html) — lựa chọn database và tình trạng legacy OrientDB.
7. [Sonatype — Backup and Restore in Amazon Web Services](https://help.sonatype.com/en/backup-and-restore-in-amazon-web-services.html) — database snapshots, object storage và RPO/RTO.
8. [Sonatype — Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html) — database/storage failure và recovery.
9. [PostgreSQL — pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html) — physical base backup tool.

> **Tiêu chí hoàn thành:** backup set có database, mọi blob store tương ứng, Node ID và required config với recovery point được ghi rõ; quy trình PostgreSQL/H2 phù hợp database type; backup mã hóa và có off-site protection; restore drill hoàn tất trong isolated environment; artifact readback/digest và pipeline canary đạt; RPO/RTO đo được; mismatch được xử lý bằng supported Recovery Mode/Data Repair workflow, không sửa DB/blob thủ công.
