# Chọn phương án sao lưu H2 hoặc PostgreSQL theo tài liệu hiện hành

## Mục tiêu bài học

Nexus Repository lưu metadata và cấu hình trong database, còn nội dung package thực tế nằm trong Blob Store. Một bản backup chỉ có database hoặc chỉ có Blob Store đều không đủ để phục hồi một Nexus hoạt động đúng. Database có thể trỏ tới blob không còn tồn tại; ngược lại Blob Store có thể chứa artifact mà database không có metadata để tìm kiếm và phân phối. Cần bảo vệ database, Blob Store và các dữ liệu filesystem cần thiết tại những recovery point tương ứng, sau đó kiểm chứng bằng một lần restore thực tế.

Nexus Repository hỗ trợ hai lựa chọn database cho triển khai mới: embedded H2 và external PostgreSQL. Phương án backup khác nhau đáng kể. Với H2, có thể dừng Nexus rồi sao lưu toàn bộ database files hoặc dùng task **Admin - Backup H2 Database**; task này tạm đình chỉ database write trong lúc export. Với PostgreSQL, backup được thực hiện bằng công cụ native của PostgreSQL hoặc dịch vụ managed database bên ngoài Nexus; Nexus không cung cấp một task backup PostgreSQL tương đương H2. PostgreSQL là lựa chọn Sonatype khuyến nghị cho production. (Sonatype: https://help.sonatype.com/en/backup-and-restore.html; https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

Bài thuộc chương **Sao lưu và phục hồi** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối artifact trong build/release. Sau bài học, bạn có thể:

- Xác định database đang dùng và điều kiện hỗ trợ H2/PostgreSQL.
- So sánh backup H2 offline với Admin - Backup H2 Database task.
- Lập backup PostgreSQL bằng native tool hoặc managed database service.
- Phối hợp database backup với Blob Store backup/replication ở recovery point tương ứng.
- Xác định filesystem data cần bảo vệ, đặc biệt Node ID và cấu hình.
- Chọn RPO/RTO và lịch backup phù hợp với workload.
- Lập runbook restore riêng cho H2 và PostgreSQL.
- Nhận biết database/blob mismatch và dùng Recovery Mode/Data Repair Tasks đúng version.
- Kiểm chứng backup bằng restore drill, checksum và consumer smoke test.
- Bảo vệ backup khỏi mất mát, truy cập trái phép, ransomware và retention sai.
- Tách same-site restore, disaster recovery và high availability.
- Tránh những thao tác không được hỗ trợ như copy riêng một file H2 đang hoạt động hoặc chỉnh trực tiếp blob/database storage.

> **Phạm vi:** Nexus Repository 3.x Self-Hosted; H2 embedded và PostgreSQL external. Các menu, task name, database requirement, recovery task và API tùy version/edition. Ví dụ lệnh PostgreSQL cần được điều chỉnh theo phiên bản PostgreSQL và hệ thống backup thực tế. Bài không coi backup là thành công cho tới khi restore được kiểm chứng. Nexus Repository Cloud có mô hình backup do Sonatype quản lý và không áp dụng nguyên xi runbook Self-Hosted này.

## 1. Hiểu đúng dữ liệu phải backup

Một deployment Nexus chứa nhiều loại dữ liệu liên quan:

| Thành phần | Vai trò | Cần bảo vệ? | Vì sao |
|---|---|---|---|
| Database | Component/asset metadata, repository configuration, security và application state | Có | Nexus dùng metadata để tìm và phân phối artifact |
| File Blob Store | Binary artifact và metadata file trong blob layout | Có | Chứa nội dung thực tế của package |
| S3/object Blob Store | Binary artifact ngoài filesystem | Có | Cần backup/replication bằng cơ chế object storage |
| Node ID | Định danh instance | Có | Một số blob metrics/report phụ thuộc Node ID |
| Data directory filesystem | Configuration, keystore, certificates, các file cần cho deployment | Có chọn lọc | Phục hồi đúng identity/cấu hình |
| Installation directory | Nexus binaries và runtime files | Quản lý riêng | Có thể cài lại đúng version, nhưng phải pin version/config |
| Logs | Log điều tra và audit | Theo policy | Phục vụ incident, compliance và troubleshooting |
| External configuration/secrets | Service files, environment, secret manager references | Có kế hoạch riêng | Phải khôi phục endpoint, TLS, identity và quyền |

Sonatype nhấn mạnh database lưu pointer tới Blob Store chứa component/asset. Nếu database và blob không được backup cùng nhau, database có thể tham chiếu blob không tồn tại. Vì vậy backup phải bao gồm database và repository data được đưa tới một nơi mới theo recovery point tương ứng. (https://help.sonatype.com/en/prepare-a-backup.html)

### 1.1. Database và Blob Store là một tập dữ liệu logic

~~~mermaid
flowchart TD
    Client["Maven / npm / Docker clients"] --> Nexus["Nexus Repository"]
    Nexus --> DB["Database"]
    Nexus --> Blob["Blob Store(s)"]
    DB -->|Metadata and blob references| Blob
    Backup["Backup coordinator"] --> DBB["Database backup"]
    Backup --> BB["Blob Store backup / snapshot"]
    Backup --> FS["Filesystem data + Node ID"]
    DBB --> Recovery["Consistent recovery point"]
    BB --> Recovery
    FS --> Recovery
    Recovery --> Restore["Restore and validate"]
~~~

Ví dụ database ghi component Maven 2.7.1 và asset path tới blob B. Nếu database được backup lúc 02:00 nhưng blob store snapshot được tạo lúc 03:00, hai bản backup có thể phản ánh hai trạng thái khác nhau. Một artifact upload giữa hai thời điểm có thể chỉ xuất hiện trong một phía. Tùy chiều lệch, restore có thể tạo metadata thiếu blob hoặc blob mồ côi chưa có database row.

### 1.2. Dữ liệu cần bảo vệ ngoài database/blob

Tài liệu Sonatype yêu cầu backup Node ID trong:

~~~text
$data-dir/keystores/node/
~~~

Mỗi Nexus Repository instance có ID riêng. Khi restore hoặc chuyển sang server khác, Node ID cần được khôi phục đúng vị trí để blob storage metrics và một số Nexus Firewall reports hoạt động. Ngoài ra, xác định các cấu hình/certificate/keystore và file data directory cần thiết cho deployment cụ thể. (https://help.sonatype.com/en/prepare-a-backup.html)

### 1.3. Không backup installation directory như thể đó là toàn bộ Nexus data

Tách rõ:

- Installation directory: binary/runtime Nexus.
- Data directory: database H2 nếu dùng, cấu hình, keystore, logs và các dữ liệu do Nexus quản lý.
- Blob Store: có thể nằm bên trong hoặc ngoài data directory, trên filesystem hoặc object storage.
- PostgreSQL: dịch vụ database nằm ngoài instance Nexus.

Backup chỉ thư mục cài đặt không phục hồi repository components.

## 2. Chọn H2 hay PostgreSQL

### 2.1. So sánh nhanh

| Tiêu chí | Embedded H2 | External PostgreSQL |
|---|---|---|
| Vị trí database | Trong data directory của Nexus | Database service riêng |
| Cách backup DB | Offline file backup hoặc Admin - Backup H2 Database task | PostgreSQL native tools hoặc managed DB backup |
| Task backup trong Nexus | Có task chuyên dụng | Không có task backup PostgreSQL tương đương |
| Tác động backup | H2 backup task tạm đình chỉ database writes | Không có global read-only mode; muốn consistency mạnh nhất nên dừng Nexus trong backup window |
| Blob Store | Backup riêng, đồng bộ recovery point | Backup riêng, đồng bộ recovery point |
| Scale/production | Phù hợp thử nghiệm/quy mô nhỏ trong giới hạn được hỗ trợ | Phương án Sonatype khuyến nghị cho production |
| Container deployment | Không hỗ trợ H2 theo System Requirements hiện hành | PostgreSQL được dùng trong triển khai container theo hướng dẫn hỗ trợ |
| Restore | Khôi phục đúng bộ DB files + blob cùng thời điểm | Restore PostgreSQL + blob + filesystem data, sau đó validate/reconcile |
| Vận hành | Đơn giản ban đầu, nhưng cần dừng hoặc task có write pause | Cần DBA/managed DB operations và phối hợp Nexus/storage |

Sonatype hiện công bố H2 chỉ hỗ trợ workload tối đa 200.000 requests/ngày hoặc 100.000 components; workload vượt giới hạn này không được hỗ trợ và container-based deployments không được hỗ trợ với H2. Sonatype khuyến nghị external PostgreSQL cho tất cả deployment production. Xem System Requirements đúng version trước khi quyết định. (https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

### 2.2. Chọn theo deployment hiện tại, không chỉ theo mong muốn

Nếu instance đang chạy H2, không thể chỉ đổi file cấu hình rồi coi đó là PostgreSQL. Migration database là một dự án riêng, cần quy trình và công cụ được Sonatype hỗ trợ. Bài này chỉ chọn chiến lược backup/restore cho database hiện tại.

Nếu đang dùng PostgreSQL, phải xác định database endpoint, version, schema/owner, backup service, WAL/PITR policy và quyền restore. Backup Blob Store phải phối hợp với database recovery point.

### 2.3. Cây quyết định

~~~mermaid
flowchart TD
    Start["Identify Nexus database"] --> H2{"Embedded H2?"}
    H2 -->|Yes| H2Limit["Check H2 size, component/request limits, deployment type"]
    H2Limit --> H2Method{"Backup method"}
    H2Method -->|Maintenance window available| Offline["Stop Nexus + copy full DB directory"]
    H2Method -->|Use H2 task| Task["Admin - Backup H2 Database"]
    Offline --> Pair["Back up matching Blob Store + Node ID/filesystem"]
    Task --> Pair
    H2 -->|No| PG["External PostgreSQL"]
    PG --> PGMethod["PostgreSQL native or provider backup"]
    PGMethod --> Consistency["Coordinate DB and Blob Store recovery points"]
    Consistency --> PairPG["Include Node ID and required filesystem data"]
    Pair --> Validate["Restore drill + validate"]
    PairPG --> Validate
~~~

## 3. Chuẩn bị RPO, RTO và backup scope

### 3.1. RPO và RTO

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa tổ chức chấp nhận mất, thường tính bằng thời gian từ backup/recovery point gần nhất tới sự cố.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để Nexus trở lại cung cấp dịch vụ ở mức chấp nhận được.

Ví dụ:

| Profile | RPO ví dụ | RTO ví dụ | Hướng backup |
|---|---:|---:|---|
| Lab/dev nhỏ | 24 giờ | 1 ngày | Backup ngày, restore khi cần |
| Build platform team | 4 giờ | 4 giờ | DB snapshot/native backup + blob snapshot theo lịch |
| Production artifact service | 15 phút đến 1 giờ | 1–4 giờ | PostgreSQL PITR/WAL + blob replication/versioning và runbook đã thử |
| Multi-region critical | Theo business impact | Theo failover design | DR pattern có replication, standby và test định kỳ |

Đây là ví dụ hoạch định, không phải cam kết Sonatype. Chọn mục tiêu theo tác động khi mất artifact, tốc độ tạo lại, dependency upstream, release frequency và SLA.

### 3.2. Xác định backup scope

Lập inventory:

- Database engine/version và endpoint.
- Tên database/schema, role/owner và extension.
- Tất cả Blob Store, loại filesystem/object storage và vị trí.
- Nexus data directory.
- Node ID directory.
- Certificates/keystores và custom configuration cần thiết.
- Nexus version/build, Java version và deployment manifests.
- Reverse proxy/TLS/network configuration.
- CI/CD secrets và service account recovery process.
- Audit/log archive nếu policy yêu cầu.

Không lưu password database, token hoặc private key trong backup manifest không mã hóa. Backup encryption key phải có quy trình recovery độc lập.

### 3.3. Backup metadata manifest

Mỗi recovery point nên có manifest:

~~~yaml
backupId: nexus-prod-2026-11-30T020000Z
nexus:
  version: "3.x.y"
  edition: "self-hosted"
  deployment: "single-node"
database:
  engine: "PostgreSQL"
  version: "supported-version"
  backupType: "PITR/base-backup"
  recoveryPoint: "2026-11-30T02:00:00Z"
blobStores:
  - name: "default"
    type: "file"
    backupId: "snapshot-default-0205"
  - name: "docker"
    type: "s3"
    backupId: "replication-marker-0203"
filesystem:
  dataDirSnapshot: "nexus-data-snapshot-0204"
  nodeIdIncluded: true
validation:
  checksumManifest: "SHA256SUMS"
  restoreTest: "pending"
~~~

YAML chỉ là manifest nội bộ minh họa, không phải schema của Nexus API. Thời điểm database/blob/filesystem cần được ghi chính xác để operator biết các recovery point có tương thích hay không.

## 4. Backup chung cho cả H2 và PostgreSQL

### 4.1. Blob Store backup

Với file Blob Store, backup directory chứa blob. Cấu hình phổ biến đặt tại:

~~~text
$data-dir/blobs
~~~

Nếu Blob Store được cấu hình ở path riêng bên ngoài data directory, phải backup đúng path trong repository/blob store configuration. Nếu backup toàn bộ data directory đồng thời backup Blob Store riêng, loại trừ thư mục blob tương ứng khỏi bản data-directory archive để tránh duplicate lớn. (https://help.sonatype.com/en/prepare-a-backup.html)

Với cloud/object storage:

- Dùng cơ chế backup/snapshot/replication của cloud provider.
- Với S3 Blob Store, S3 replication có thể là một phần của backup/DR strategy.
- Kiểm tra versioning/immutability và khả năng phục hồi object đã xóa.
- Ghi bucket, region, prefix, lifecycle và encryption key reference.
- Xác minh replication lag và delete-marker behavior theo thiết kế.

Replication tăng khả năng sẵn sàng nhưng không tự động thay backup bất biến. Một thao tác xóa nhầm hoặc ransomware có thể được replicate sang destination nếu không có versioning/retention phù hợp.

### 4.2. Filesystem data

Backup các phần data directory được Sonatype yêu cầu hoặc cần cho deployment cụ thể:

- Node ID: $data-dir/keystores/node/
- Nexus configuration và properties cần thiết.
- Security keystore/certificate theo thiết kế instance.
- Custom configuration ngoài database.
- File metadata vận hành mà runbook phụ thuộc.

Không restore file config cũ đè lên cấu hình mới mà không đánh giá version compatibility. Giữ deployment configuration và secret references như một phần của infrastructure-as-code.

### 4.3. Database và Blob Store cùng recovery point

Một recovery point phải ghi:

1. Database snapshot/backup/PITR timestamp.
2. Blob Store snapshot/backup/replication marker cho từng store.
3. Data directory/filesystem snapshot.
4. Node ID.
5. Nexus version và deployment configuration.

Nếu không thể dừng Nexus, chấp nhận rằng backup có thể có chênh lệch giữa database và blob store. Khi đó phải có recovery/reconciliation procedure và test đã chứng minh có thể khôi phục. Với yêu cầu consistency mạnh nhất, dừng Nexus trong backup window theo hướng dẫn PostgreSQL-backed deployment. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

## 5. Phương án H2: offline backup

### 5.1. Khi nên dùng?

Offline backup là cách rõ ràng để tránh copy database files trong lúc H2 đang bị sửa. Sonatype khuyến nghị định kỳ backup database files khi Nexus đã dừng; backup khi Nexus đang chạy có thể lấy file tại thời điểm chúng đang thay đổi. (https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

### 5.2. Quy trình offline backup

1. Thông báo maintenance window và dừng publish/download nếu cần.
2. Kiểm tra task đang chạy và chờ task hoàn tất.
3. Stop Nexus Repository, xác nhận process đã dừng hoàn toàn.
4. Copy toàn bộ thư mục $data-dir/db; không chọn một file đơn lẻ.
5. Backup các Blob Store tương ứng ở cùng recovery window.
6. Backup Node ID và filesystem data cần thiết.
7. Tạo checksum cho các archive/snapshot.
8. Ghi version, timestamp, backup destination và operator.
9. Chuyển bản backup sang storage riêng, mã hóa và kiểm tra quyền.
10. Start Nexus và xác nhận health/smoke test.

Ví dụ shell Linux minh họa sau khi service đã stop:

~~~bash
BACKUP_ROOT="/mnt/backup/nexus"
DATA_DIR="/nexus-data"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

mkdir -p "$BACKUP_ROOT/$STAMP"
tar -czf "$BACKUP_ROOT/$STAMP/h2-db.tar.gz" \
  -C "$DATA_DIR" db
tar -czf "$BACKUP_ROOT/$STAMP/node-id.tar.gz" \
  -C "$DATA_DIR" keystores/node

sha256sum "$BACKUP_ROOT/$STAMP/"*.tar.gz \
  > "$BACKUP_ROOT/$STAMP/SHA256SUMS"
~~~

Ví dụ chỉ backup thư mục DB và Node ID để minh họa; runbook thực tế phải backup Blob Store cùng các file cấu hình cần thiết và giữ database/blob recovery point tương ứng. Không chạy ví dụ nếu chưa xác định đúng data directory, quyền filesystem, volume mount và service state.

### 5.3. Vì sao phải copy toàn bộ DB directory?

Database files là một tập nhất quán. Không chọn riêng một file, rename file hoặc copy khi process còn mở. Sonatype yêu cầu backup complete $data-dir/db directory khi offline. Khi restore, thay toàn bộ DB file cùng point-in-time; không ghép file từ nhiều timestamp. (https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

## 6. Phương án H2: Admin - Backup H2 Database task

### 6.1. Cách hoạt động

Nexus cung cấp task **Admin - Backup H2 Database**. Cấu hình field Location bằng relative path để Nexus lưu backup. Khi task chạy, Nexus export backup data và tạo ZIP chứa H2 database file nexus.mv.db. Database write access bị tạm đình chỉ trong quá trình task tạo backup; Sonatype khuyến nghị schedule task vào off-hours khi thích hợp. (https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

### 6.2. Thiết lập task

Trong Nexus UI:

1. Mở **System → Tasks** (menu có thể đổi theo UI/version).
2. Chọn **Create task**.
3. Chọn **Admin - Backup H2 Database**.
4. Đặt task name và relative Location.
5. Chọn schedule phù hợp; ưu tiên giờ tải thấp.
6. Save và chạy thử trong staging.
7. Theo dõi task state/log cho tới khi hoàn tất.
8. Xác nhận ZIP được tạo, kích thước hợp lý và checksum.
9. Copy backup ZIP ra storage độc lập; không chỉ giữ trên cùng volume Nexus.
10. Backup Blob Store và filesystem/Node ID theo cùng recovery point.

Không đặt backup directory trên cùng filesystem duy nhất mà Nexus đang dùng nếu sự cố disk có thể làm mất cả source lẫn backup.

### 6.3. Tác động của write suspension

Trong lúc task export, database writes tạm dừng. Các thao tác tạo/cập nhật metadata có thể chờ; do đó task nên chạy khi ít build/publish. Không kết luận task đã hoàn tất chỉ từ việc ZIP xuất hiện; kiểm task result/log và verify archive integrity.

### 6.4. Restore H2 task backup

1. Stop Nexus.
2. Tìm backup directory đã cấu hình và xác định ZIP timestamp cần phục hồi.
3. Extract ZIP.
4. Thay files trong $data-dir/db bằng database files từ backup package.
5. Restore corresponding Blob Store backup được tạo cùng thời điểm.
6. Restore Node ID và filesystem configuration cần thiết.
7. Start Nexus.
8. Kiểm startup log, repository/component browse và download artifact.
9. Nếu DB/blob recovery points lệch nhau, chạy quy trình reconciliation được hỗ trợ.

Không chỉ restore ZIP H2 mà bỏ qua Blob Store. Database backup phải đi với đúng Blob Store recovery point. (https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

## 7. Phương án PostgreSQL: backup bằng công cụ native/provider

### 7.1. Nguyên tắc

Với PostgreSQL-backed Nexus, backup database được quản lý bên ngoài Nexus bằng PostgreSQL-native tools hoặc backup capability của infrastructure provider. Không có task Nexus tương đương Admin - Backup H2 Database cho PostgreSQL.

Nexus Repository không hỗ trợ global read-only mode cho PostgreSQL deployments; hoạt động bình thường, kể cả một số download requests, vẫn có thể cập nhật metadata database. Nếu cần consistency mạnh nhất giữa PostgreSQL database và Blob Store, Sonatype khuyến nghị dừng Nexus trong backup window. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

### 7.2. Chọn phương thức PostgreSQL backup

| Phương thức | Mục đích | Cần lưu ý |
|---|---|---|
| pg_dump logical backup | Export database/schema thành file logical | Restore có thể lâu với database lớn; chọn format phù hợp |
| pg_basebackup physical backup | Backup toàn bộ PostgreSQL cluster/data directory | Cần tuân theo PostgreSQL version/replication requirements |
| Continuous archiving + WAL/PITR | Khôi phục tới point-in-time | Phải bảo vệ base backup và WAL liên tục, test replay |
| Managed database snapshots/PITR | Dùng backup service của cloud provider | Kiểm retention, region, encryption, cross-account và restore permissions |

Chọn công cụ theo quy mô, RPO/RTO, PostgreSQL version và provider. Backup custom-format từ pg_dump đã được nén; không gzip/unzip file custom-format thêm theo kiểu tùy tiện.

### 7.3. Ví dụ pg_dump

Ví dụ logical backup với custom format:

~~~bash
export PGHOST="postgres.example.org"
export PGPORT="5432"
export PGDATABASE="nexus"
export PGUSER="nexus_backup"

pg_dump --format=custom \
  --file="/mnt/backup/nexus/nexus-20261130.dump"
~~~

Dùng password file/secret manager theo policy PostgreSQL; không đặt password trực tiếp trong command line hoặc commit vào script. Đảm bảo backup role có privilege phù hợp và database/schema/extensions được bao gồm.

Lệnh là minh họa. Tên database, schema, user, TLS, network và options phải lấy từ deployment thực tế. Đọc pg_dump docs theo đúng PostgreSQL version.

### 7.4. Ví dụ pg_basebackup

Sonatype đưa ví dụ:

~~~bash
pg_basebackup \
  -h remote_server_ip \
  -U backup_user \
  -D /mnt/backups/pg_cluster_backup \
  -P -v -Xs -R
~~~

Trong đó -h là PostgreSQL host, -U là backup user, -D là thư mục backup; thư mục đích phải trống hoặc chưa tồn tại. Các option -P/-v hiển thị progress/verbose, -Xs stream WAL, -R tạo standby configuration trong những trường hợp phù hợp. Kiểm tra PostgreSQL documentation về replication privilege, WAL method và compatibility trước khi sử dụng. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

### 7.5. WAL và Point-in-Time Recovery

Nếu yêu cầu RPO nhỏ hơn khoảng cách giữa full backups, thiết kế continuous archiving/WAL hoặc managed PITR:

- Bảo vệ base backup và WAL liên tục.
- Theo dõi WAL archive lag/failure.
- Test restore tới timestamp/LSN mong muốn.
- Giữ database recovery point tương thích với Blob Store recovery point.
- Mã hóa và replicate WAL tới failure domain độc lập.
- Định kỳ test restore khi WAL thiếu hoặc archive gián đoạn để chứng minh alert hoạt động.

PITR chỉ phục hồi database tới thời điểm chọn. Nó không tự đưa Blob Store về cùng thời điểm; phải điều phối object/file snapshot hoặc dùng data repair sau restore khi cần.

### 7.6. Backup PostgreSQL khi Nexus vẫn chạy?

Về mặt PostgreSQL, công cụ online backup có thể tạo consistent database backup theo cơ chế của PostgreSQL. Tuy nhiên Nexus và Blob Store là hai hệ thống dữ liệu riêng. Nexus không có global read-only mode trong PostgreSQL deployment; request hoạt động có thể cập nhật metadata trong database. Để có consistency mạnh nhất giữa DB và blobs, dừng Nexus trong cửa sổ backup. Nếu business không chấp nhận downtime, cần thiết kế snapshot/replication + Recovery Mode/Data Repair, xác định RPO chấp nhận và thử restore nhiều tình huống; không tuyên bố đây là snapshot nguyên tử chỉ vì từng dịch vụ báo backup thành công. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

## 8. Restore PostgreSQL-backed Nexus

### 8.1. Thứ tự khôi phục

Runbook tổng quát của Sonatype:

1. Restore PostgreSQL bằng native/provider recovery tương ứng với backup method.
2. Restore Blob Store tương ứng.
3. Restore filesystem data cần thiết của Nexus.
4. Start/reconnect Nexus theo kế hoạch.
5. Validate environment.
6. Nếu database và Blob Store không đồng bộ, chạy quy trình reconcile được hỗ trợ.

Trước khi start production traffic, khôi phục version/configuration/Node ID phù hợp. Nếu restore vào server mới, bảo đảm Node ID từ backup được đặt vào đúng vị trí theo hướng dẫn Prepare a Backup. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html; https://help.sonatype.com/en/prepare-a-backup.html)

### 8.2. Restore logical dump (mẫu)

Ví dụ restore PostgreSQL custom dump trong database đã chuẩn bị:

~~~bash
pg_restore \
  --host="postgres.example.org" \
  --port="5432" \
  --username="nexus_restore" \
  --dbname="nexus" \
  --verbose \
  "/mnt/backup/nexus/nexus-20261130.dump"
~~~

Tùy schema, owner, extension, quyền và phương án restore, cần chuẩn bị database trống hoặc chạy đúng quy trình restore của DBA/provider. Không chạy đè lên database Nexus đang hoạt động. Với production, dùng change window, kiểm tra database target và snapshot trước khi restore.

### 8.3. Restore physical backup/PITR

Dùng PostgreSQL-native recovery tương ứng:

- Dừng Nexus để ngăn application writes.
- Khôi phục cluster/data directory hoặc tạo managed DB instance từ snapshot/PITR.
- Xác nhận PostgreSQL version, ownership, extension và connectivity.
- Kiểm tra thời điểm recovery point.
- Khôi phục Blob Store và filesystem tương ứng.
- Chỉ sau khi DB/storage pair được kiểm chứng mới cho Nexus khởi động.

Không trộn lệnh pg_restore cho logical backup với quy trình physical base backup; chúng là hai loại backup khác nhau.

## 9. Database và Blob Store không đồng bộ: Recovery Mode và Data Repair

### 9.1. Vì sao mismatch xảy ra?

Các thao tác thêm artifact bao gồm nhiều bước: binary được ghi vào storage, metadata file được ghi cùng artifact, và database row được tạo. Nếu DB backup và Blob Store snapshot diễn ra ở hai thời điểm khác nhau, có thể có khác biệt giữa ba nguồn dữ liệu:

- Database row tồn tại nhưng blob/metadata file không có.
- Blob và metadata file tồn tại nhưng database row thiếu.
- Metadata file và database row không nhất quán.
- Artifact bị xóa/restore tại một recovery point nhưng phần còn lại không theo cùng thời điểm.

Sonatype Data Repair Tasks được thiết kế để so sánh và reconcile những khác biệt này. (https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html)

### 9.2. Task name từ Nexus 3.84+

Trong Nexus Repository 3.84.0, tên task trên UI đã đổi:

| Tên cũ | Tên mới ở UI từ 3.84.0 |
|---|---|
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

Các task mới thay thế Reconcile Component Database From Blob Store cho các recovery scenario được tài liệu mô tả. Chúng cho phép chọn time range, Blob Store và repository ưu tiên. Tên API/task ID có thể khác UI label; xác minh trong instance. (https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html)

### 9.3. Quy trình repair an toàn

1. Giữ nguyên bản backup gốc, không ghi đè.
2. Dựng Nexus trong môi trường recovery/cô lập.
3. Xác định DB và Blob Store recovery point, vùng lệch và khoảng thời gian thiếu.
4. Bật Recovery Mode theo hướng dẫn Sonatype khi tình huống yêu cầu.
5. Chạy Repair - Data Repair Plan để xem dự kiến thay đổi.
6. Review plan, repository, Blob Store, time range và hướng reconcile.
7. Chỉ chạy Repair - Execute Data Repair Plan sau khi được phê duyệt.
8. Đọc task log và kết quả.
9. Verify component/asset browse, download sample và checksum.
10. Khi đã nhất quán, thực hiện post-recovery checks và mới mở traffic.

Không chạy execute repair mù quáng trên production khi chưa hiểu plan. Nếu DB row đang trỏ tới blob không tồn tại, repair có thể không tạo lại được binary; cần backup hoặc upstream/source artifact.

### 9.4. Không chỉnh database hoặc blob trực tiếp

Không dùng SQL DELETE/INSERT để sửa component metadata, không xóa/copy file trong blob directory bằng shell để “sửa” repository. Dùng Recovery Mode, Data Repair Tasks, support runbook và công cụ được Sonatype hỗ trợ. Thao tác trực tiếp có thể phá tham chiếu giữa database, metadata và blob.

## 10. Bảo vệ backup và chống mất bản backup cùng sự cố

### 10.1. Tách failure domain

Backup không nên chỉ nằm trên cùng disk, VM, account hoặc region với Nexus:

- File backup: copy sang storage khác, account khác hoặc immutable backup vault.
- Object storage: replication sang account/region khác, có versioning/object lock phù hợp.
- PostgreSQL: base backup + WAL/PITR ra storage độc lập.
- Secrets/encryption keys: giữ trong KMS/vault với recovery process riêng.
- Backup manifest/checksum: lưu cùng backup và hệ thống quản lý runbook.
- Access: tách người tạo backup, người xóa backup và người restore.

### 10.2. Encryption và quyền

- Mã hóa backup at rest và in transit.
- Dùng service identity chuyên biệt, quyền tối thiểu.
- Bật audit cho backup read/delete/restore.
- Chặn immutable backup khỏi credential production thông thường.
- Không lưu plaintext database password/private signing key trong archive không mã hóa.
- Quản lý key recovery; backup bị mã hóa nhưng mất key cũng tương đương mất backup.

### 10.3. Retention

Giữ nhiều recovery point:

- Daily/weekly snapshots theo RPO/RTO.
- Monthly/quarterly archive cho audit hoặc release recovery.
- PITR/WAL retention theo cửa sổ phục hồi.
- Immutable copy theo ransomware policy.
- Bản trước upgrade/migration quan trọng.

Retention phải bao phủ cả database và Blob Store. Giữ database backup 90 ngày nhưng chỉ giữ Blob Store 7 ngày có thể khiến recovery point cũ không còn dữ liệu tương ứng.

## 11. Kiểm thử backup và restore drill

### 11.1. Backup job xanh chưa chứng minh phục hồi được

Restore drill phải kiểm chứng:

1. File/archive được đọc, giải nén hoặc restore không lỗi.
2. PostgreSQL/H2 database mở được.
3. Nexus start và load repository configuration.
4. Component/asset metadata xuất hiện.
5. Artifact tải được từ repository endpoint.
6. Digest/size khớp manifest.
7. Security/users/roles và TLS hoạt động.
8. Node ID và blob metrics hợp lệ.
9. Proxy/hosted/group repository smoke test pass.
10. RTO/RPO đạt mục tiêu.

### 11.2. Lập test set đại diện

| Loại repository | Test cần thực hiện |
|---|---|
| Maven hosted | Download release JAR/POM và verify SHA-256 |
| Maven proxy | Resolve cached artifact; nếu test upstream, kiểm cache/reachability |
| npm hosted/proxy | Query package/version, download tarball và check integrity |
| Docker | Pull image theo tag/digest, verify manifest/layer |
| Raw | GET file, compare size/checksum |
| Security | Login bằng test user, xác minh role/privilege |
| Group | Resolve/download qua group URL |
| Task | Kiểm tra task list/log sau restore |

Không chỉ kiểm tra UI đăng nhập thành công; repository có thể hiển thị nhưng Blob Store hoặc database pointers vẫn lỗi.

### 11.3. Kiểm tra checksum backup

Sau khi tạo archive:

~~~bash
sha256sum nexus-backup-*.tar.gz > SHA256SUMS
sha256sum --check SHA256SUMS
~~~

Với object storage, dùng checksum/provider validation phù hợp; ETag không luôn là MD5 của object khi multipart upload/encryption được dùng. Giữ checksum manifest ngoài cùng failure domain với backup hoặc ký manifest.

### 11.4. Restore drill và báo cáo

Ghi:

- Backup ID/recovery timestamp.
- Database engine/version/method.
- Blob Store snapshots.
- Nexus version/Node ID.
- Start/end duration từng bước.
- Số component/asset trước và sau.
- Sample digest validation.
- RPO/RTO đạt hay không.
- Repair tasks đã chạy và kế hoạch follow-up.
- Người thực hiện/reviewer/approval.

## 12. Same-site restore, DR và HA không giống nhau

### 12.1. Same-site restore

Đây là pattern cơ bản nhất: backup Nexus định kỳ và restore tại cùng site khi có corruption hoặc data loss. Cần storage đủ lớn, RPO phù hợp và restore test. Sonatype xem đây là pattern nền tảng trước khi triển khai DR phức tạp hơn. (https://help.sonatype.com/en/backup-same-site-restore.html)

### 12.2. Disaster recovery site

DR cần bảo vệ database, Blob Store và filesystem tại một failure domain khác. Replication lag quyết định RPO; provisioning/startup/network/validation quyết định RTO. Cần diễn tập failover và failback, không chỉ tạo bản sao bucket/database.

### 12.3. High Availability

HA giữ service hoạt động khi một node gặp sự cố; backup bảo vệ khỏi xóa nhầm, corruption hoặc mất dữ liệu logic. Replica không tự thay thế backup vì deletion/corruption có thể lan tới mọi node/replica. Database HA/standby cũng cần backup/PITR và restore plan riêng.

Sonatype không hỗ trợ PostgreSQL active/active cluster trong yêu cầu hiện hành; mô hình hai node trong sizing tham chiếu là active writer và read node để failover/backup, không phải hai writer đồng thời. (https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

## 13. Nâng cấp và migration: backup trước khi thay đổi

Trước upgrade Nexus hoặc database migration:

1. Đọc upgrade path và compatibility matrix.
2. Xác định Nexus/Java/PostgreSQL versions.
3. Backup database, Blob Store và filesystem theo cùng recovery point.
4. Nếu PostgreSQL, bảo đảm backup hoặc PITR được cấu hình và kiểm chứng.
5. Ghi lại cấu hình và Node ID.
6. Thực hiện upgrade/migration trên staging hoặc theo runbook.
7. Validate repositories, downloads, uploads và task.
8. Chỉ mở traffic production sau smoke tests.

Sonatype yêu cầu trước upgrade phải có PostgreSQL database backup hoặc PITR đã được cấu hình và xác minh. Downgrade Nexus version không được hỗ trợ như thao tác đảo ngược đơn giản; khi cần rollback version phải restore instance từ backup theo hướng dẫn. (https://help.sonatype.com/en/upgrade-nexus-repository.html)

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| H2 backup task lâu | Database lớn hoặc task chạy lúc cao điểm | Xem task log, schedule off-hours, dung lượng destination |
| H2 backup ZIP tồn tại nhưng restore fail | Archive thiếu file, copy lỗi hoặc restore sai timestamp | Kiểm checksum, dùng toàn bộ package cùng timestamp |
| H2 DB restored nhưng component không tải | Blob Store không cùng recovery point | Restore matching Blob Store; chạy repair plan nếu cần |
| PostgreSQL restored nhưng Nexus lỗi schema/permission | Version, owner, extension hoặc schema sai | Kiểm PostgreSQL logs, owner/extension và Nexus version |
| Database có component nhưng blob missing | DB backup mới hơn Blob Store | Data Repair/recovery workflow; phục hồi binary từ backup/upstream |
| Blob có file nhưng không browse được | Blob snapshot mới hơn DB | Repair plan để recover metadata nếu khả thi |
| Restore vào server mới, metrics sai | Node ID không khôi phục đúng | Restore files từ keystores/node đúng location |
| WAL/PITR không tới thời điểm mong muốn | WAL archive gap hoặc retention thiếu | Kiểm archive status, base backup và WAL chain |
| Backup xanh nhưng checksum sai | Copy/storage corruption hoặc manifest không khớp | Cách ly backup, dùng recovery point khác, kiểm storage |
| Restore đạt nhưng RTO vượt mục tiêu | Blob volume lớn, restore network chậm hoặc DB recovery lâu | Tối ưu throughput, parallelism và test plan |
| H2 bị chọn cho container | H2 không được hỗ trợ container deployment | Chuyển sang PostgreSQL theo migration path hỗ trợ |
| Data repair task name không khớp UI | Nexus version từ 3.84 đổi tên | Dùng Repair - Data Repair Plan/Execute Plan theo phiên bản |

### 14.1. Khi nào cần dừng và gọi Sonatype Support?

- PostgreSQL database corruption hoặc không thể start.
- Recovery Mode/Data Repair báo lỗi không rõ.
- Blob Store/database lệch lớn và có nguy cơ mất metadata.
- Restore có thể làm mất artifact production hoặc ảnh hưởng nhiều repository.
- Migration/upgrade backup không tương thích.
- Không xác định được recovery point an toàn.

Giữ nguyên backup gốc, task logs, Nexus logs, PostgreSQL logs, manifest và timeline. Không thử nhiều thao tác sửa phá hủy lên bản restore duy nhất.

## 15. Bài tập thực hành

### Bài 1 — Xác định database và backup scope

Trên một Nexus staging, xác định H2 hay PostgreSQL, data directory, Blob Store types, Node ID và filesystem config. Tạo inventory, RPO/RTO, retention và người phụ trách.

### Bài 2 — H2 offline backup/restore

1. Dừng Nexus staging.
2. Backup toàn bộ data-dir/db, Blob Store và Node ID.
3. Tạo SHA256SUMS và copy ra storage độc lập.
4. Dựng môi trường restore riêng.
5. Khôi phục đúng toàn bộ DB files và Blob Store cùng recovery point.
6. Start Nexus, download Maven/Raw sample và verify checksum.

### Bài 3 — H2 Backup Task

Tạo Admin - Backup H2 Database task trong staging. Theo dõi write suspension và task result, kiểm tra ZIP, restore trên môi trường riêng cùng Blob Store backup và so số component trước/sau.

### Bài 4 — PostgreSQL native backup

Trong staging dùng PostgreSQL:

1. Xác định DB owner, version, schema, extension và backup role.
2. Tạo pg_dump custom hoặc pg_basebackup theo phương án DBA chọn.
3. Đồng bộ backup với Blob Store snapshot.
4. Ghi recovery point và checksum.
5. Restore DB + Blob Store + filesystem vào môi trường cô lập.
6. Chạy consumer smoke tests.

### Bài 5 — Mô phỏng DB/blob mismatch

Dùng bản staging disposable: tạo một recovery point DB và một Blob Store point có thời gian lệch, sau đó restore. Chạy Repair - Data Repair Plan, review plan rồi Execute Data Repair Plan. Xác minh artifact/metadata được reconcile và ghi rõ phần không thể phục hồi.

### Bài 6 — Kiểm thử RPO/RTO

Đo tổng thời gian backup, copy offsite, PostgreSQL restore, Blob Store restore, Nexus startup và validation. So với mục tiêu; điều chỉnh frequency, storage throughput và automation để đạt RPO/RTO.

### Bài 7 — Backup trước upgrade

Lập checklist pre-upgrade có PostgreSQL backup/PITR verification, Blob Store snapshot, Node ID, config, version inventory và restore test. Tạo quyết định go/no-go dựa trên bằng chứng.

## 16. Checklist nghiệm thu

- [ ] Đã xác định chính xác database engine/version và deployment topology.
- [ ] Đã đánh giá H2 theo request/component limit và container support.
- [ ] Có quyết định dùng H2 hay PostgreSQL phù hợp workload; production ưu tiên PostgreSQL theo khuyến nghị Sonatype.
- [ ] Database backup và Blob Store backup có recovery point tương ứng.
- [ ] Đã backup mọi Blob Store, gồm external file/object storage.
- [ ] Đã backup Node ID trong data-dir/keystores/node.
- [ ] Đã xác định filesystem config/certificate/keystore cần phục hồi.
- [ ] H2 offline backup dừng Nexus và copy toàn bộ data-dir/db.
- [ ] H2 Backup Task có schedule off-hours và kiểm tra write suspension.
- [ ] H2 restore dùng toàn bộ file cùng timestamp, không ghép file rời.
- [ ] PostgreSQL backup dùng native/provider tool, không tìm task backup H2 thay thế.
- [ ] PostgreSQL consistency plan tính tới việc Nexus không có global read-only mode.
- [ ] Nếu cần consistency mạnh, đã có backup window dừng Nexus.
- [ ] PITR/WAL chain được giám sát và thử restore nếu dùng.
- [ ] Backup được mã hóa, checksum, lưu ngoài failure domain và có immutable copy phù hợp.
- [ ] Encryption keys/secret recovery có owner và quy trình độc lập.
- [ ] Có RPO/RTO và retention được business/security phê duyệt.
- [ ] Có restore drill định kỳ, đo thời gian và validate artifact checksum.
- [ ] Đã biết Recovery Mode/Data Repair task naming theo Nexus version.
- [ ] Không chạy execute repair nếu chưa review plan và không có backup gốc.
- [ ] Không sửa trực tiếp SQL/database tables hoặc blob directories.
- [ ] Có backup trước upgrade/migration và restore path đã kiểm chứng.
- [ ] Same-site restore, DR và HA có runbook riêng.
- [ ] Có owner, approval, log, checksum manifest và chain of custody cho mỗi recovery point.

## Tài liệu tham khảo chính thức

1. [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): tổng quan chiến lược backup theo H2/PostgreSQL và Blob Store.
2. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): Blob Store, Node ID, filesystem và database backup scope.
3. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline H2 backup, Admin - Backup H2 Database và restore.
4. [Sonatype — Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): native/provider backup, consistency, restore và reconciliation.
5. [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): Recovery Mode, data repair plan/execute và tên task từ Nexus 3.84.0.
6. [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): H2 limits, PostgreSQL recommendation và database requirements.
7. [Sonatype — Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): pattern backup/restore cơ bản và RPO/RTO.
8. [Sonatype — Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database/blob consistency, recovery và HA considerations.
9. [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): backup/PITR prerequisite và post-upgrade validation.
