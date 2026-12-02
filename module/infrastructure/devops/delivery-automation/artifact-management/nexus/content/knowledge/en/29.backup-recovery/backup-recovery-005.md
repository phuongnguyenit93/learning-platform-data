# Giữ tính nhất quán khi sao lưu trong lúc hệ thống hoạt động

## 1. Mục tiêu và phạm vi

Nexus Repository lưu nội dung artifact trong blob store, đồng thời lưu metadata và cấu hình trong database. Một component có thể được database tham chiếu tới blob, metadata file và nhiều asset. Nếu backup database ở một thời điểm nhưng blob store ở một thời điểm khác, bản restore có thể chứa metadata trỏ tới blob chưa được sao lưu, hoặc có blob đã tồn tại nhưng database chưa có bản ghi tương ứng.

Bài học thuộc chương **Sao lưu và phục hồi**, tập trung **giữ tính nhất quán khi sao lưu trong lúc hệ thống hoạt động**. Nội dung hướng dẫn lập kế hoạch backup cho deployment đang phục vụ request, phân biệt transaction-consistent database backup với application-consistent backup, phối hợp database/blob store/filesystem, thiết kế cửa sổ quiesce ngắn, xử lý PostgreSQL và H2, snapshot file/object storage, kiểm tra backup và diễn tập restore.

Sau bài học, bạn có thể:

1. Giải thích vì sao database và blob store phải được phục hồi từ các recovery point tương ứng.
2. Phân biệt database backup nhất quán nội bộ với backup nhất quán toàn ứng dụng.
3. Thiết kế backup PostgreSQL, blob store và filesystem trong cùng cửa sổ thời gian.
4. Chọn cách backup khi Nexus vẫn online và hiểu giới hạn của từng phương án.
5. Dùng PostgreSQL-native backup, managed snapshot, pg_basebackup hoặc pg_dump phù hợp.
6. Chọn offline backup hoặc Admin - Backup H2 Database cho H2.
7. Bảo vệ node ID, cấu hình, certificates và dữ liệu cần thiết.
8. Phục hồi và đối chiếu metadata/blob bằng Data Repair tasks khi cần.
9. Đo RPO/RTO và chứng minh backup có thể restore.

> **Nguyên tắc quan trọng:** backup PostgreSQL có thể hoàn tất trong khi database vẫn nhận request, nhưng điều đó không đồng nghĩa snapshot database và blob store của Nexus là một snapshot ứng dụng nguyên tử. Sonatype ghi Nexus Repository không có global read-only mode cho deployment PostgreSQL; ngay cả một số download request cũng có thể cập nhật metadata database. Nếu cần consistency mạnh nhất giữa database và blob store, cần dừng Nexus trong backup window.

## 2. Vì sao backup online dễ mất tính nhất quán?

### 2.1. Cùng một artifact đi qua nhiều nơi lưu trữ

Quy trình ghi artifact về mặt khái niệm:

1. Binary được ghi vào blob storage.
2. Metadata mô tả binary được lưu cùng vùng chứa blob.
3. Một hoặc nhiều bản ghi về component/asset được lưu trong database.

Đây là các thao tác liên quan nhưng không nên giả định backup tool chụp cả database và blob store trong cùng một transaction.

~~~mermaid
flowchart LR
    R["Client upload"] --> A["Nexus application"]
    A --> B["Blob binary"]
    A --> M["Blob metadata"]
    A --> D["Database rows"]
    D --> C["Component / asset references"]
    B --> C
    M --> C
~~~

Database có thể chứa reference tới blob; blob store có thể đã có file nhưng database backup chưa ghi nhận component đó. Khi restore các mốc khác nhau, có thể phát sinh:

- Database row tham chiếu blob không tồn tại trong bản backup.
- Blob tồn tại nhưng database row chưa có.
- Metadata file và database row không khớp.
- Component hoặc asset chỉ phục hồi được một phần.
- Search/browse metadata không phản ánh đúng nội dung vật lý.

### 2.2. Ba mức consistency cần phân biệt

| Mức | Mô tả | Giới hạn |
|---|---|---|
| Database-consistent | Database backup tự nó hợp lệ tại một snapshot/transaction boundary | Không đảm bảo blob snapshot cùng mốc |
| Storage-consistent | File/object store snapshot có trạng thái hợp lệ theo storage provider | Không đảm bảo database cùng recovery point |
| Application-consistent | Database, blob stores, node ID và filesystem data tương ứng cùng một recovery point | Cần phối hợp/quiesce và restore test |

Một lệnh pg_dump có thể tạo backup database nhất quán khi database đang hoạt động. Tuy nhiên, snapshot PostgreSQL và snapshot blob store vẫn là hai thao tác riêng. Chỉ gọi cả hai lệnh trong cùng một script chưa chứng minh chúng tạo ra một application-consistent point.

### 2.3. Cửa sổ thời gian và sai lệch

Ví dụ:

| Thời điểm | Sự kiện |
|---|---|
| 01:00:00 | PostgreSQL backup bắt đầu |
| 01:01:00 | Nexus upload component A |
| 01:02:00 | Blob snapshot bắt đầu |
| 01:03:00 | Database backup hoàn tất |
| 01:04:00 | Blob snapshot hoàn tất |

Database có thể ghi nhận component A trong khi blob snapshot không chứa binary của nó, tùy snapshot semantics. Chiều ngược lại cũng có thể xảy ra. Vì thế cần giảm hoạt động ghi và đồng bộ điểm backup, hoặc giữ Nexus dừng trong giai đoạn snapshot cần tính nhất quán mạnh.

## 3. Phân biệt database backup với Nexus application backup

Một bộ backup Nexus đầy đủ cần xem xét ít nhất bốn nhóm:

| Thành phần | Chứa gì | Cách bảo vệ |
|---|---|---|
| Database | Component/asset metadata, repository/config references, application state | PostgreSQL-native hoặc H2 backup task/offline |
| Blob stores | JAR, Docker layers, npm packages, raw files và blob metadata | Filesystem backup/snapshot hoặc cloud storage backup |
| Nexus filesystem data | Config, keystore, node identity và data cần thiết khác | Backup các directory được Sonatype chỉ định |
| Application/install data | Nexus binaries, runtime/configuration cần cho deployment | Versioned install image/package và config backup theo deployment |

Database chứa pointer đến blob store. Nếu chỉ backup database, component có thể tham chiếu nội dung không tồn tại. Nếu chỉ backup blob store, Nexus có thể không có metadata để hiển thị hoặc tải asset.

### 3.1. File và directory cần inventory

Trước khi lên lịch backup, ghi inventory thật của instance:

- Install directory: thường được gọi là install-dir, chứa application và thành phần runtime.
- Data directory: thường được gọi là data-dir; mặc định self-hosted thường nằm dưới sonatype-work/nexus3.
- File blob store: thường ở data-dir/blobs nếu dùng đường dẫn mặc định.
- Blob store custom: có thể nằm ngoài data directory.
- PostgreSQL: có thể là managed database hoặc host riêng.
- Node ID: nằm dưới data-dir/keystores/node/.
- Custom configuration, TLS certificates, trust material và secret references.
- Cloud storage bucket/container, encryption key và versioning/replication settings nếu có.

Nếu backup blob stores riêng, tránh backup trùng data-dir/blobs trong một bản data-directory backup khác. Tuy nhiên, không bỏ sót blob store nằm ngoài data directory. Đối chiếu cấu hình blob store từ Nexus UI/database inventory với backup jobs.

### 3.2. Node ID

Mỗi Nexus Repository instance có một node ID riêng. Sonatype khuyến nghị backup node ID để blob storage metrics và Nexus Firewall reports hoạt động khi restore hoặc chuyển server.

Giữ nguyên các file từ:

~~~text
$data-dir/keystores/node/
~~~

Đặt lại đúng vị trí trước khi start instance sau restore. Với nhiều node/HA, lưu inventory ID và filesystem/config riêng của từng node theo kiến trúc triển khai; không tự sao chép một node identity sang mọi node.

## 4. Lập RPO, RTO và backup consistency target

Không chọn lịch backup chỉ vì có thể chạy mỗi đêm. Bắt đầu bằng yêu cầu phục hồi:

- **RPO (Recovery Point Objective):** lượng thay đổi tối đa có thể mất, thường đo bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa để đưa dịch vụ trở lại mức chấp nhận được.
- **Consistency target:** chỉ cần database snapshot nhất quán hay cần điểm phục hồi ứng dụng mạnh nhất giữa DB/blob.
- **Availability target:** thời gian dừng Nexus chấp nhận được cho backup quiesce.
- **Data growth:** tốc độ tăng DB/blob để ước tính thời gian snapshot/restore.
- **Recovery scope:** một repository, một blob store, toàn instance, toàn site hay disaster recovery.

Ví dụ:

| Tier | RPO mục tiêu | RTO mục tiêu | Chiến lược tham khảo |
|---|---:|---:|---|
| Dev/test | 24 giờ | 8 giờ | Backup hàng ngày, restore định kỳ |
| Internal production | 4 giờ | 4 giờ | DB PITR/snapshot + blob backup đồng bộ |
| Critical artifact service | 15 phút | 1 giờ | HA/replication + frequent DB recovery points + storage protection |

Đây là ví dụ thiết kế nội bộ, không phải SLA do Sonatype bảo đảm. RPO của database PITR nhỏ hơn không có nghĩa RPO của Nexus artifact cũng nhỏ tương ứng nếu blob store không có recovery point cùng thời điểm.

## 5. Chiến lược backup khi Nexus đang hoạt động

### 5.1. Hiểu rõ giới hạn online

Đối với PostgreSQL-backed deployment:

- Nexus không hỗ trợ global read-only mode để đóng băng mọi hoạt động ghi.
- Một số download request bình thường cũng có thể cập nhật database metadata.
- PostgreSQL backup tool có thể tạo database snapshot nhất quán theo cơ chế của PostgreSQL.
- Blob store snapshot vẫn là hệ thống lưu trữ riêng.
- Sonatype khuyến nghị backup database và repository data vào khoảng cùng thời điểm.
- Nếu cần consistency mạnh nhất giữa PostgreSQL và blob stores, dừng Nexus trong backup window.

Không dùng việc tắt publish endpoint, chặn upload tại reverse proxy hoặc chỉ ngăn CI deploy như một cách chứng minh read-only toàn cục; request khác có thể vẫn ghi metadata.

### 5.2. Mô hình warm copy + final quiesce

Với file blob store rất lớn, có thể tổ chức hai pha để giảm thời gian dừng, nếu backup tool và filesystem snapshot hỗ trợ quy trình này:

1. Trong lúc Nexus online, thực hiện initial copy của dữ liệu blob để giảm lượng phải sao chép ở cửa sổ bảo trì.
2. Đặt maintenance window, dừng traffic và chờ request đang xử lý kết thúc.
3. Stop tất cả Nexus node theo đúng deployment procedure.
4. Thực hiện final incremental sync hoặc snapshot blob store.
5. Backup PostgreSQL và filesystem data ở recovery point tương ứng.
6. Ghi manifest chứa timestamp/backup ID dùng chung cho mọi thành phần.
7. Kiểm tra backup job hoàn tất, checksum và storage snapshot status.
8. Start Nexus, kiểm tra health và mở traffic.

Pha initial copy online chỉ là bản warm copy. Chỉ final sync/snapshot sau khi application đã dừng mới được coi là phần dữ liệu ứng với database recovery point trong mô hình strongest consistency. Công cụ copy phải có semantics snapshot/atomic phù hợp; không tự suy ra rằng rsync một lượt trong khi Nexus chạy sẽ tạo application-consistent backup.

### 5.3. Snapshot đồng bộ qua storage orchestration

Một số nền tảng hỗ trợ chụp nhiều volume/database ở cùng thời điểm hoặc orchestrate pre/post hooks. Cần xác minh:

- Snapshot có cùng consistency group hay chỉ cùng thời gian bắt đầu?
- Database có được quiesce/checkpoint theo hướng dẫn provider không?
- Filesystem/application đã flush pending writes chưa?
- Object store versioning/replication có bảo đảm recovery point đã hoàn tất không?
- Có restore được tất cả volume/bucket cùng một backup identifier không?

Snapshot nhanh không đồng nghĩa snapshot nhất quán. Nếu không chứng minh được cơ chế atomic/quiesce, dùng maintenance window dừng Nexus để có consistency mạnh hơn.

## 6. Backup PostgreSQL-backed deployment

Với PostgreSQL, database backup được quản lý bên ngoài Nexus bằng PostgreSQL-native tools hoặc dịch vụ backup của hạ tầng/cloud provider.

### 6.1. Phương án vật lý: pg_basebackup

pg_basebackup tạo physical backup của PostgreSQL cluster; phù hợp các phương án backup vật lý, standby và phục hồi cluster. Lệnh minh họa theo tài liệu Sonatype:

~~~bash
pg_basebackup \
  -h postgres.internal \
  -U nexus_backup \
  -D /backups/nexus/pg-cluster \
  -P -v -Xs
~~~

Thư mục đích phải rỗng hoặc chưa tồn tại. Option -Xs bao gồm WAL cần thiết theo cách gọi minh họa; option, replication permissions, slot/WAL retention và phiên bản PostgreSQL phải theo tài liệu PostgreSQL hiện hành của môi trường. Không copy nguyên câu lệnh mẫu vào production mà không thiết kế credential, TLS, retention và capacity.

### 6.2. Phương án logical: pg_dump

pg_dump tạo một snapshot nhất quán của một database trong khi PostgreSQL vẫn phục vụ đọc/ghi; nó không block các user khác theo cách backup file thô. Ví dụ custom format:

~~~bash
pg_dump \
  -h postgres.internal \
  -U nexus_backup \
  -d nexus \
  -Fc \
  -f /backups/nexus/nexus.dump
~~~

Khôi phục custom format bằng pg_restore theo procedure đã thử. Với database lớn hoặc yêu cầu PITR/cluster-level recovery, đánh giá physical backup/WAL hoặc managed backup phù hợp hơn.

**Giới hạn cần nhớ:** pg_dump consistency chỉ áp dụng cho database snapshot. Nó không khóa blob store và không đồng bộ thời điểm giữa database với object storage. Nếu Nexus vẫn online trong lúc blob snapshot được tạo, các hoạt động metadata/blob có thể nằm ở hai recovery point khác nhau.

### 6.3. PITR và WAL

Point-in-time recovery (PITR) có thể khôi phục PostgreSQL tới timestamp/transaction tương ứng nếu base backup và WAL archive còn đầy đủ. Nhưng Nexus cần blob store recovery point tương ứng. Không khôi phục database tới một thời điểm tùy ý nếu blob store chỉ có snapshot muộn hơn hoặc sớm hơn mà không có quy trình reconcile đã được thiết kế.

Ghi rõ:

- Base backup ID.
- WAL archive range và target recovery timestamp.
- Blob snapshot/version ID.
- Filesystem snapshot ID.
- Nexus maintenance window và start/stop time.
- Mapping của chúng trong một backup manifest.

## 7. Backup H2 deployment

H2 là embedded database và cách backup khác PostgreSQL. Sonatype hỗ trợ offline backup và task Admin - Backup H2 Database.

### 7.1. Offline backup

Sonatype khuyến nghị regular offline backup của H2 khi Nexus đã dừng:

1. Stop Nexus Repository.
2. Backup toàn bộ data-dir/db, không chỉ chọn một file.
3. Backup custom configurations và blob stores tương ứng.
4. Backup các filesystem data cần thiết khác.
5. Lưu database, configuration và blob backups cùng một backup set.
6. Start Nexus sau khi copy hoàn tất.

Backup file H2 trong lúc Nexus đang sửa file có thể chụp trạng thái không nhất quán.

### 7.2. Admin - Backup H2 Database task

Task Admin - Backup H2 Database xuất database thành ZIP chứa file database. Database write access bị tạm dừng trong thời gian task chạy, do đó nên lên lịch off-peak.

Backup task chỉ xử lý database; vẫn phải backup blob store tương ứng và filesystem data cần thiết tại recovery point tương thích. Lưu ZIP backup và blob backup dưới cùng backup ID/time reference.

### 7.3. Restore H2

1. Stop Nexus.
2. Restore toàn bộ database files từ cùng một backup point; không restore từng file riêng lẻ.
3. Restore corresponding blob stores đã backup cùng thời điểm.
4. Restore node ID vào data-dir/keystores/node/ trước khi start nếu cần.
5. Start Nexus và xác minh.
6. Nếu DB và blob khác recovery point, áp dụng quy trình Data Repair phù hợp.

## 8. Backup blob store và filesystem

### 8.1. File blob store

Với file blob store, backup directory chứa blob. Cấu hình mặc định thường nằm dưới data-dir/blobs nhưng custom location có thể ở ngoài.

Nếu blob store backup riêng:

- Bao gồm tất cả configured blob stores.
- Giữ đường dẫn/identity tương ứng trong backup manifest.
- Tránh duplicate data-dir/blobs trong backup data-dir khác.
- Không sửa, xóa, rename hoặc di chuyển blob files khi Nexus đang chạy.
- Dùng snapshot/copy tool có cơ chế nhất quán và kiểm tra hoàn tất.

### 8.2. Cloud object storage

Với cloud-based persistent storage, dùng backup capability được cloud provider hỗ trợ. Với S3 blob store, S3 replication có thể là một phần của backup/DR; Sonatype yêu cầu bật versioning trên cả source và destination bucket để dùng replication.

Kiểm tra replication status và lag; versioning/lifecycle policy; encryption/KMS key availability; access policy của backup identity; object count/size; restore được object versions và metadata theo yêu cầu.

Replication không mặc nhiên là backup bất biến: xóa nhầm, compromise credential hoặc lifecycle rule sai có thể lan sang bản sao tùy cấu hình. Kết hợp versioning, retention/object lock khi phù hợp, quyền tách biệt và restore test.

### 8.3. Filesystem và cấu hình

Backup theo inventory:

- Install directory và version/build đang chạy.
- Data directory, trừ phần blob stores đã backup riêng.
- Node ID và keystore cần thiết.
- Custom configuration, TLS certificate/truststore và file integration.
- Repository/blob store mapping và database connection configuration.
- External configuration/secrets reference, không nhất thiết export secret plaintext.
- Các file deployment/container manifest và infrastructure-as-code cần để dựng lại node.

Giữ checksum, owner, permission, timestamp, path và version metadata. Tránh lưu secrets plaintext trong cùng nơi backup có quyền truy cập rộng; mã hóa và kiểm soát khóa.

## 9. Tổ chức backup manifest và backup set

Mỗi backup run cần một manifest thể hiện tất cả thành phần thuộc cùng recovery point:

~~~yaml
backup:
  id: nexus-prod-2026-11-30T010000Z
  instance: nexus-prod
  version: "3.x-build"
  database:
    type: postgresql
    method: pg_basebackup
    backup_id: pg-cluster-20261130-0100
    wal_archive: "wal-range-reference"
  blob_stores:
    - name: default
      type: file
      snapshot_id: blob-default-20261130-0102
    - name: docker
      type: s3
      bucket: nexus-docker-backup
      replication_marker: "version-id-or-marker"
  filesystem:
    data_snapshot: nexus-data-20261130-0102
    node_id_included: true
    config_revision: "prod-config-42"
  consistency:
    nexus_stopped: true
    window_start: "2026-11-30T00:55:00Z"
    window_end: "2026-11-30T01:10:00Z"
  validation:
    backup_jobs_passed: true
    restore_test_id: "restore-drill-2026-11"
~~~

Đây là manifest mẫu do tổ chức định nghĩa, không phải schema bắt buộc của Nexus. Thay placeholder bằng ID/timestamp/checksum thực tế. Không đánh dấu backup thành công khi một blob store hoặc database backup job chưa hoàn tất.

Manifest cần trả lời được:

- Backup của database nào và dùng method gì?
- Blob store nào, snapshot/version ID gì?
- Data directory, node ID và config revision nào?
- Nexus có dừng không; thời điểm nào?
- Các thành phần có cùng recovery point không?
- Backup có checksum/immutability/encryption không?
- Restore test gần nhất đạt hay chưa?

## 10. Lập lịch backup trong production

### 10.1. Ví dụ cửa sổ backup mạnh consistency

~~~mermaid
sequenceDiagram
    participant Ops as Operator
    participant Nexus
    participant DB as PostgreSQL
    participant Blob as Blob storage
    Ops->>Nexus: Enable maintenance / stop ingress
    Ops->>Nexus: Stop all Nexus nodes
    Nexus-->>Ops: All nodes stopped
    Ops->>DB: Create coordinated DB backup
    Ops->>Blob: Snapshot/copy all blob stores
    Ops->>Nexus: Backup data-dir, node ID and config
    DB-->>Ops: Backup ID and WAL/reference
    Blob-->>Ops: Snapshot IDs
    Ops->>Ops: Write backup manifest + checksums
    Ops->>Nexus: Start Nexus nodes
    Ops->>Nexus: Health and read/write verification
    Ops->>Ops: Close maintenance window
~~~

Thứ tự cụ thể giữa database và storage phải theo backup tool/provider đã chọn; điều quan trọng là application không tiếp tục mutation trong cửa sổ tạo recovery point và mọi snapshot được ghi cùng manifest. Không áp dụng thứ tự này một cách máy móc cho HA, managed database hoặc object store có semantics riêng.

### 10.2. Lịch kết hợp

| Loại backup | Tần suất tham khảo | Mục tiêu |
|---|---|---|
| PostgreSQL PITR/WAL | Liên tục hoặc theo policy DB | Giảm RPO database |
| Database base backup | Hàng ngày/tuần tùy dung lượng | Recovery cluster |
| Blob store snapshot/replication | Phối hợp DB recovery point | Artifact bytes |
| Filesystem/config/node identity | Cùng backup set và khi config đổi | Dựng lại Nexus |
| Full application-consistent backup | Theo RPO và maintenance window | Restore point có thể chứng minh |
| Restore drill | Hàng tháng/quý theo criticality | Chứng minh khả năng phục hồi |

Tần suất thực tế phải cân bằng RPO, thời gian stop, dung lượng, tốc độ tăng blob và khả năng restore.

## 11. HA, multi-node và disaster recovery

Trong HA hoặc multi-node, cần xem Nexus như một deployment chung với external database, shared/replicated blob storage và node-specific filesystem/configuration.

- Xác định node nào nhận traffic và cách drain toàn bộ node.
- Đồng bộ stop/start theo HA procedure.
- Backup external PostgreSQL và shared blob storage ở recovery point tương ứng.
- Backup cấu hình, certificates, node identity của từng node cần dựng lại.
- Bảo vệ load balancer/DNS/secret manager/volume mapping.
- Ghi replication lag và storage recovery point.
- Restore vào isolated environment trước khi chuyển traffic.

Replica không tự chứng minh database và blob cùng một transaction point. Nếu database backup được PITR nhưng blob replica chậm, hai thành phần có thể không tương thích.

Với DR site, xác định site nào authoritative, database promotion/failover process và blob object recovery. Đặt RPO cho database và blob store riêng rồi kiểm tra chênh lệch. Đừng tuyên bố zero data loss chỉ vì PostgreSQL có synchronous replication nếu blob store replication vẫn asynchronous.

## 12. Restore và xác minh tính nhất quán

Restore cần dùng các thành phần có cùng backup ID/recovery point:

1. Dựng hạ tầng/storage đích với quyền và encryption key cần thiết.
2. Khôi phục PostgreSQL hoặc H2 theo phương pháp backup đã dùng.
3. Khôi phục tất cả blob stores tương ứng.
4. Khôi phục filesystem/config/node ID đúng vị trí.
5. Kiểm tra Nexus version/Java/runtime compatibility.
6. Start Nexus trong môi trường isolated hoặc maintenance mode.
7. Kiểm tra startup logs, database connectivity, blob store availability.
8. Kiểm tra repository/component/asset và download một tập mẫu.
9. Chạy Data Repair khi có inconsistency theo tài liệu/version.
10. Chạy health, read/write, Maven/npm/Docker smoke tests.
11. Chỉ chuyển traffic sau khi owner xác nhận.

### 12.1. Data Repair tasks từ Nexus 3.84

Sonatype đổi tên các task data repair trong 3.84.0:

| Tên cũ | Tên UI mới |
|---|---|
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

Hai bước này thay task cũ Reconcile Component Database From Blob Store cho các recovery scenario được mô tả trong tài liệu.

Quy trình:

1. Chọn target blob store.
2. Ưu tiên repository cần phục hồi trước nếu blob store rất lớn.
3. Đặt time range bao phủ thời điểm có thể phát sinh chênh lệch.
4. Chạy Repair - Data Repair Plan để tạo plan ở trạng thái PLANNED.
5. Review plan/results/logs bằng REST API và xác nhận tác động.
6. Chạy Repair - Execute Data Repair Plan để thực thi plan đã duyệt.
7. Kiểm tra plan hoàn tất và verify asset/component sau repair.

Chạy hai task có thể tốn thời gian. Sonatype cảnh báo plan cũ có thể stale nếu database/blob store thay đổi từ lúc tạo plan; phải regenerate hoặc đánh giá lại trước execution. Không chạy task repair như một tác vụ cleanup thường ngày; dùng cho recovery/inconsistency theo runbook.

## 13. Kiểm tra backup có thể khôi phục

Backup job báo success chỉ xác nhận thao tác copy/export đã hoàn tất theo công cụ. Restore drill mới kiểm chứng backup usable.

### 13.1. Validation cấp backup

- Job status của PostgreSQL/H2, blob stores và filesystem đều thành công.
- Có đủ blob store snapshots, kể cả custom paths.
- Database backup và blob backup được gắn chung recovery-point manifest.
- WAL/archive hoặc snapshot IDs được lưu.
- Node ID/config revision được bảo toàn.
- Checksum/size/object count hợp lý và encryption key khả dụng.
- Backup được copy sang failure domain khác theo policy.
- Quyền restore không phụ thuộc tài khoản production đã bị compromise.

### 13.2. Restore drill

1. Chọn một backup set đã ghi manifest.
2. Restore vào isolated network/namespace.
3. Xác minh database và blob stores cùng recovery point.
4. Khởi động Nexus và kiểm tra logs.
5. Query repositories/components và tải artifact mẫu theo format.
6. Kiểm tra checksum với release manifest.
7. Chạy health/writable và client smoke tests.
8. Đo RTO thực tế, ghi dữ liệu mất so với RPO.
9. Hủy môi trường test theo quy trình và bảo vệ test data.

### 13.3. Chỉ số cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| Backup duration | Cửa sổ cần thiết để tạo backup |
| Nexus downtime | Ảnh hưởng tới consumer trong quiesce |
| Last successful consistent backup | Thời điểm gần nhất có đủ DB/blob/filesystem |
| WAL retention gap | Có thể PITR tới đâu |
| Blob snapshot/replication lag | Độ lệch của storage recovery point |
| Backup bytes and growth | Capacity và chi phí |
| Restore duration | RTO thực tế |
| Missing/mismatched asset count | Dấu hiệu inconsistency |
| Restore test pass rate | Chất lượng backup |

## 14. Các lỗi consistency thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Component hiện trong DB nhưng download lỗi | Blob thiếu hoặc snapshot sớm hơn DB | Kiểm tra blob recovery point và Data Repair/support workflow |
| Blob còn nhưng component không xuất hiện | Database snapshot cũ hơn blob | Repair - Data Repair Plan rồi review/execute plan |
| Search/browse không đầy đủ sau restore | Metadata/index chưa đồng bộ | Xác minh DB/blob trước; sau đó rebuild index theo hướng dẫn nếu cần |
| Restore chỉ có một phần repository | Bỏ sót custom blob store | Đối chiếu blob store inventory và manifest |
| H2 database corrupt sau backup | Copy DB files lúc Nexus đang hoạt động | Dùng offline backup hoặc Backup H2 Database task |
| Database khớp nhưng Node metrics/Firewall report mất | Thiếu node ID | Restore data-dir/keystores/node/ đúng vị trí |
| PostgreSQL PITR thành công nhưng asset lỗi | Blob snapshot không trùng recovery time | Chọn blob point tương ứng hoặc chạy repair theo hướng dẫn |
| Replica có file nhưng primary DB không ghi nhận | Replication lag hoặc DB/storage point khác nhau | Kiểm tra replication marker và recovery sequence |
| Backup storage thành công nhưng thiếu config | Chỉ backup blob/database | Bổ sung filesystem/config/install inventory |
| Restore test quá lâu | Backup quá ít hoặc blob quá lớn | Tối ưu snapshot, bandwidth, recovery tier và rehearsal |

## 15. Bài thực hành: backup online với cửa sổ quiesce ngắn

**Bối cảnh:** Nexus production dùng PostgreSQL external, một file blob store và một S3 blob store. Hệ thống phục vụ Maven, npm và Docker. Mục tiêu là RPO 4 giờ, RTO 4 giờ, thời gian dừng theo lịch dưới 15 phút nếu kỹ thuật backup cho phép.

### Nhiệm vụ A — inventory

1. Ghi PostgreSQL endpoint/version/backup method.
2. Liệt kê tất cả blob stores, loại backend, bucket/path và dung lượng.
3. Ghi data-dir/install-dir, custom config, node ID và certificate.
4. Xác định RPO/RTO cùng người phê duyệt maintenance window.
5. Chọn backup ID chung cho DB, blob và filesystem.

### Nhiệm vụ B — thiết kế online backup

1. Thử initial warm copy cho file blob store trong thời gian Nexus online.
2. Đo số bytes và thời gian final delta.
3. Lên lịch drain traffic và stop Nexus.
4. Trong cửa sổ dừng, tạo final blob snapshot/sync, DB recovery point và filesystem snapshot tương ứng.
5. Với S3, lưu versioning/replication marker và xác nhận đã replicate.
6. Ghi maintenance start/end, snapshot IDs và WAL range vào manifest.
7. Start Nexus và kiểm tra read/write/status.

Lưu ý: nếu warm copy tool không thể xác định final delta/snapshot an toàn, chọn full snapshot khi Nexus đã dừng thay vì giả định bản copy online là nhất quán.

### Nhiệm vụ C — restore thử

1. Dựng PostgreSQL và blob store trên isolated environment.
2. Restore đúng backup ID cho database, file blob và S3.
3. Restore node ID và config.
4. Khởi động Nexus.
5. Kiểm tra repository, component và asset của Maven/npm/Docker.
6. Chạy checksum và client smoke tests.
7. Nếu có mismatch, dùng Data Repair plan phù hợp rồi review trước khi execute.
8. Đo RTO và số lượng asset thiếu/mismatch.

### Kết quả cần nộp

| Bằng chứng | Yêu cầu |
|---|---|
| Backup inventory | DB/blob/filesystem/node ID đầy đủ |
| Backup architecture | Warm copy, quiesce và final snapshot boundary |
| Backup manifest | Recovery-point IDs, WAL, snapshot markers |
| Downtime report | Stop/start timestamp và thời gian thực |
| Backup validation | Job status, checksums, capacity |
| Restore evidence | Nexus start, repositories và assets |
| Consistency report | Missing/mismatched item và repair result |
| RPO/RTO report | Kết quả đo thực tế so với mục tiêu |

**Tiêu chí đạt:** database, blob stores và filesystem data được backup với recovery point có thể truy nguyên; nếu Nexus giữ online trong initial copy, final consistent capture được thực hiện ở cửa sổ quiesce theo thiết kế; restore test chạy thành công; RPO/RTO đo được và có owner chấp nhận.

## 16. Checklist production

- [ ] Đã xác định database type, version và backup method được hỗ trợ.
- [ ] Đã xác định tất cả blob stores và custom locations.
- [ ] Đã inventory install-dir, data-dir, node ID, config và certificates.
- [ ] RPO/RTO và consistency target được phê duyệt.
- [ ] Database và blob backup được gắn cùng recovery-point manifest.
- [ ] Đã hiểu Nexus PostgreSQL không hỗ trợ global read-only mode.
- [ ] Nếu cần strongest consistency, đã có kế hoạch dừng Nexus trong backup window.
- [ ] Online warm copy chỉ được coi là initial copy; final snapshot/delta có boundary rõ.
- [ ] pg_dump consistency không bị nhầm với application-wide consistency.
- [ ] H2 dùng offline backup hoặc Admin - Backup H2 Database đúng cách.
- [ ] Blob store backup tránh thiếu custom location và duplicate data-dir/blobs.
- [ ] S3 replication bật versioning ở source và destination nếu dùng cơ chế này.
- [ ] Node ID được restore ở data-dir/keystores/node/ trước khi start.
- [ ] Backup có encryption, access control, retention và failure-domain separation.
- [ ] Restore test vào isolated environment đã pass.
- [ ] Data Repair task đúng version được xác định và plan được review.
- [ ] Không execute repair plan cũ nếu data state đã thay đổi.
- [ ] Health, read/write, download/upload và format smoke tests đạt.
- [ ] Restore duration và data loss nằm trong RTO/RPO.
- [ ] Có người chịu trách nhiệm, lịch backup và diễn tập restore định kỳ.

## 17. Tài liệu tham khảo chính thức

1. [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): tổng quan backup theo database và storage deployment.
2. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): blob stores, node ID, filesystem và database scope.
3. [Sonatype — Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): pg_basebackup, pg_dump, backup consistency và restore sequence.
4. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline H2 backup, Admin - Backup H2 Database và restore.
5. [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): Repair - Data Repair Plan và Repair - Execute Data Repair Plan.
6. [Sonatype — Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database failure, backup restore và reconciliation.
7. [Sonatype — Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): same-site restore pattern, RPO/RTO và restore test.
8. [PostgreSQL — pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html): physical base backup.
9. [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html): logical database backup.

**Ghi nhớ:** database backup nhất quán không tự làm cho blob store snapshot cùng thời điểm. Nexus PostgreSQL không có global read-only mode; nếu cần mức consistency mạnh nhất, dừng Nexus trong backup window và tạo database, blob store, filesystem backup có recovery point tương ứng. H2 có offline backup hoặc task riêng tạm dừng ghi. Luôn lưu node ID, cấu hình và toàn bộ blob store; restore thử trong môi trường isolated; dùng Data Repair đúng version khi database và blob không đồng bộ; đo RPO/RTO thực tế trước khi tin vào backup.
