# Phục hồi vào phiên bản và cấu hình tương thích

## 1. Vì sao phải khôi phục đúng phiên bản và cấu hình?

Một bản backup Nexus Repository không chỉ là một thư mục có thể chép sang máy khác. Một deployment gồm nhiều thành phần liên kết với nhau: binary/runtime Nexus, database metadata và cấu hình, blob stores chứa bytes artifact, dữ liệu cấu hình trên filesystem, keystore/node identity, secret, certificate và cấu hình kết nối database/storage.

Khi restore thiếu một thành phần hoặc dùng sai version, Nexus có thể không khởi động, không kết nối được database/blob store, không hiển thị artifact hoặc tạo ra trạng thái metadata và storage không nhất quán.

Một lỗi vận hành thường gặp là cài phiên bản Nexus mới hơn lên data directory cũ để thử khởi động, sau đó phát hiện lỗi và thay binary về phiên bản cũ. Quá trình startup/upgrade có thể đã thay đổi schema hoặc data directory; downgrade không được hỗ trợ. Đường phục hồi đúng là restore một bộ backup tương thích về database, blob stores và dữ liệu cấu hình, sau đó khởi chạy bằng phiên bản Nexus phù hợp với bộ backup đó.

Bài học thuộc chương **Sao lưu và phục hồi** của module vận hành Sonatype Nexus Repository. Mục tiêu là xây dựng quy trình khôi phục có kiểm soát vào phiên bản, database engine, Java runtime, cấu hình và storage tương thích.

Sau bài này, bạn có thể:

1. Xác định Nexus version/build và database engine của bộ backup.
2. Phân biệt install directory, data directory, database và blob stores.
3. Chọn đúng binary/runtime và database version cho restore.
4. Khôi phục PostgreSQL hoặc H2 theo phương pháp backup tương ứng.
5. Ghép database và blob stores từ recovery point tương ứng.
6. Khôi phục cấu hình, certificate, trust store, secret và node identity.
7. Xử lý khác biệt khi chuyển server hoặc storage path.
8. Nhận diện các mốc compatibility quan trọng như OrientDB, H2 và Java 21.
9. Chạy data repair/reconciliation khi database và blob storage lệch nhau.
10. Kiểm chứng repository, component, asset, checksum và client access sau restore.
11. Xác định khi nào cần restore backup thay vì cố downgrade.
12. Diễn tập RPO/RTO và lưu recovery evidence.

> **Nguyên tắc:** Khôi phục database, blob stores và cấu hình thuộc cùng một recovery point bằng phiên bản Nexus tương thích với dữ liệu đó. Nếu muốn nâng cấp hoặc đổi database/runtime, thực hiện như một migration có kế hoạch sau khi đã có backup và kiểm thử riêng.

## 2. Các thành phần phải tương thích

Một Nexus deployment có các thành phần sau:

| Thành phần | Chứa gì | Cần khôi phục/kiểm tra |
|---|---|---|
| Install directory | Nexus binaries, plugins, scripts, bundled Java và base config | Đúng Nexus version/build |
| Data directory | Metadata, runtime customization, logs, keystore và dữ liệu được quản lý | Cùng recovery point và quyền truy cập |
| Database | Repository config, component/asset metadata, security/config tùy deployment | Đúng engine/schema và point in time |
| Blob stores | Artifact bytes, package files, Docker layers | Cùng recovery point với database |
| Node identity | Node ID/keystore được Nexus tạo | Khôi phục đúng khi procedure yêu cầu |
| External secrets | DB password, proxy/LDAP/SAML secret, cloud credentials | Secret tương ứng với môi trường restore |
| External config | Reverse proxy, load balancer, TLS, DNS, firewall, service manifest | Cấu hình trỏ tới đúng target |
| Storage configuration | File path, bucket, region, endpoint và credentials | Không trỏ nhầm storage nguồn/production |

~~~mermaid
flowchart TD
  A["Nexus binary + runtime version"] --> N["Nexus Repository process"]
  B["Database snapshot"] --> N
  C["Blob store snapshot(s)"] --> N
  D["Data-dir configuration / keystore / node ID"] --> N
  E["Secrets / certificate / external config"] --> N
  N --> F["Repository metadata"]
  N --> G["Components và assets"]
  N --> H["Read / upload / search API"]
  F --- C
  G --- C
~~~

Database lưu metadata và pointer tới blob. Blob store chứa bytes. Hai phần này không thể restore độc lập rồi kỳ vọng dữ liệu tự khớp.

## 3. Chốt compatibility trước khi restore

Trước khi tạo target, lập compatibility record từ nguồn backup và môi trường đích.

| Câu hỏi | Bằng chứng cần thu |
|---|---|
| Backup được tạo từ Nexus version nào? | Startup log, deployment manifest, release inventory |
| Build/package nào? | Image digest, binary archive checksum hoặc package version |
| Database engine? | PostgreSQL hay H2; legacy OrientDB nếu còn |
| Database version/schema? | PostgreSQL server version, H2 generation, Nexus version |
| Java runtime? | Bundled Java hay external JVM, version và options |
| Blob store type? | File, S3/object storage hoặc backend được hỗ trợ |
| Blob store location? | Filesystem path, bucket, region, endpoint |
| Data directory? | Đường dẫn thực tế và danh sách dữ liệu cần giữ |
| External configuration? | Database URL, reverse proxy, keystore, trust store, identity provider |
| Backup recovery point? | Timestamp, PostgreSQL backup/PITR target, blob snapshot ID |
| Entitlement/plugin? | Edition/license và plugin version tương thích |

Không đoán Nexus version từ tên file ZIP hoặc chỉ nhìn ngày backup. Dùng log, deployment manifest và package checksum nếu còn.

### 3.1. Restore cùng version trước, upgrade sau

Khi mục tiêu là khôi phục hoạt động sau sự cố, lựa chọn an toàn là dùng cùng Nexus version/build với dữ liệu backup, hoặc đúng phiên bản được Sonatype quy định cho procedure restore cụ thể.

Nếu bản binary cũ không còn được hỗ trợ hoặc cần thay đổi version:
1. Khôi phục vào môi trường cô lập tương thích.
2. Xác minh database/blob consistency.
3. Tạo backup mới đã kiểm chứng.
4. Lập upgrade path theo release notes và upgrade guide.
5. Thực hiện migration trên môi trường test/clone.
6. Chỉ cutover sau khi validation pass.

Upgrade là thay đổi schema/runtime có chủ đích; không gộp nó với bước disaster recovery đầu tiên.

### 3.2. Downgrade không phải rollback binary

Sau khi Nexus version mới đã mở và cập nhật data directory/database, chạy binary version cũ với cùng data directory không phải phương pháp rollback được hỗ trợ. Tài liệu Sonatype nêu downgrade không được hỗ trợ và cần restore instance từ backup.

Nếu upgrade thất bại:
- Dừng instance đang dùng data đã nâng cấp.
- Không thử nhiều binary version trên cùng một data directory.
- Chọn backup/PITR trước thời điểm upgrade.
- Restore database, blob stores và dữ liệu cấu hình tương ứng.
- Khởi chạy bằng version tương thích với backup.
- Để việc upgrade lại thành một change riêng.

## 4. Install directory và data directory khác nhau

Nexus có hai vùng quan trọng:

**Install directory** chứa ứng dụng, libraries, scripts, bundled JDK và configuration mặc định. Khi upgrade, vùng này thường được thay bằng bộ cài mới.

**Data directory** chứa metadata/database nội bộ khi dùng H2, runtime customization, keystore, logs, cache và nhiều dữ liệu được Nexus quản lý. Data directory được giữ qua các lần upgrade theo quy trình sản phẩm.

Các file cần kiểm kê:
- install directory/bin và service scripts.
- install directory/etc và các file được chỉnh thủ công.
- install directory/jdk nếu version có bundled runtime.
- data directory/etc và override config.
- data directory/db nếu H2.
- data directory/keystores, bao gồm node identity.
- data directory/blobs nếu blob store dùng relative path bên trong data directory.
- File-based blob stores nằm ngoài data directory.
- External PostgreSQL backup và connection configuration.
- Certificate/truststore, proxy settings và secret bên ngoài.

Không copy đè toàn bộ install directory cũ lên bản mới theo thói quen. Base configuration có thể thay đổi giữa version; so sánh và áp dụng các custom override cần thiết vào bộ cài đích.

## 5. Đồng bộ recovery point giữa database và blob stores

### 5.1. Vì sao timestamp phải khớp?

Database có records trỏ tới blobs trong storage. Nếu database được restore tại thời điểm T1 nhưng blob store được khôi phục tại T2:

- Database mới hơn blob store: metadata có thể trỏ tới file chưa tồn tại trong blob snapshot.
- Blob store mới hơn database: bytes artifact có thể tồn tại nhưng component metadata không còn trong database.
- Blob store được đổi bucket/path: database có thể trỏ tới location không đúng.
- Chỉ restore một phần blob stores: một số repository/format có thể thiếu asset.

Tài liệu Sonatype yêu cầu backup database và repository data tại thời điểm xấp xỉ nhau để giảm khác biệt. Với yêu cầu consistency mạnh nhất trên PostgreSQL, Sonatype khuyến nghị dừng Nexus trong backup window vì hoạt động bình thường, kể cả một số download, vẫn có thể cập nhật metadata.

### 5.2. Backup manifest

~~~yaml
recoverySet:
  id: "nexus-prod-2026-11-30T0200Z"
  source:
    nexusVersion: "3.x.y"
    edition: "self-hosted"
    databaseEngine: "postgresql"
    databaseVersion: "MAJOR.MINOR"
    javaRuntime: "bundled-or-external"
  recoveryPoint:
    database: "2026-11-30T02:00:00Z"
    blobStores:
      - name: "default"
        snapshotId: "snapshot-default-001"
        location: "s3://backup-bucket/nexus/default/"
      - name: "docker"
        snapshotId: "snapshot-docker-001"
        location: "s3://backup-bucket/nexus/docker/"
    dataDirectory:
      snapshotId: "data-dir-001"
  configuration:
    nexusProperties: "config/nexus.properties"
    proxyAndTls: "config/network/"
    secretReferences: "secret-manager/nexus-prod"
  checks:
    databaseBackupVerified: true
    blobSnapshotsVerified: true
    restoreTestId: "restore-drill-2026-11-30"
~~~

Đây là schema minh họa do tổ chức tự quản lý, không phải file format nội bộ của Nexus. Không ghi plaintext password, token, private key hoặc cloud secret vào manifest.

## 6. Khôi phục deployment dùng PostgreSQL

PostgreSQL là database external. Nexus không cung cấp task backup database chung cho PostgreSQL; dùng công cụ native PostgreSQL hoặc managed backup/PITR của nhà cung cấp hạ tầng.

Quy trình high-level:
1. Chặn traffic ghi và dừng Nexus theo maintenance plan.
2. Xác định recovery point database và blob snapshots tương ứng.
3. Restore PostgreSQL bằng phương pháp backup đã dùng.
4. Restore tất cả blob stores tương ứng.
5. Restore data-directory files/config/keystore cần thiết.
6. Cấu hình Nexus target kết nối đúng PostgreSQL.
7. Kiểm tra quyền DB, schema và network.
8. Khởi động Nexus đúng version tương thích.
9. Xác minh logs, repository và component metadata.
10. Chạy data repair/reconciliation nếu được yêu cầu.
11. Chạy smoke test và mở traffic sau approval.

### 6.1. Các phương pháp backup PostgreSQL

Ví dụ physical backup:

~~~bash
pg_basebackup \
  -h postgres.example.org \
  -U nexus_backup \
  -D /backups/nexus/pg-cluster \
  -P -v -Xs -R
~~~

Ví dụ logical database dump:

~~~bash
pg_dump \
  -h postgres.example.org \
  -U nexus_backup \
  -d nexus \
  -Fc \
  -f /backups/nexus/nexus.dump
~~~

Đây là ví dụ công cụ PostgreSQL, không phải lệnh chạy trực tiếp trong mọi deployment. pg_basebackup backup cluster theo quy trình physical/WAL; pg_dump -Fc tạo custom-format cho một database. Chọn restore tương ứng bằng công cụ PostgreSQL như pg_restore hoặc quy trình recovery của managed database.

Không gzip/ungzip custom-format dump tùy tiện; định dạng custom đã được nén theo cơ chế PostgreSQL. Tham khảo version PostgreSQL và quyền backup/restore của DBA.

### 6.2. Restore PostgreSQL

Ví dụ restore một custom-format dump vào database đã được chuẩn bị:

~~~bash
pg_restore \
  -h postgres-restore.example.org \
  -U nexus_restore \
  -d nexus \
  --clean --if-exists \
  /backups/nexus/nexus.dump
~~~

Chỉ chạy sau khi đã xác định đúng database đích, owner, extension, schema và quyền; option clean có thể xóa object đang tồn tại. Trong disaster recovery, restore thường vào database target sạch/được chuẩn bị theo runbook DBA. Không thực thi lệnh phá hủy trên production hiện hữu chỉ để thử.

Nếu dùng PITR, phối hợp timestamp database với snapshot/replication point blob store; một mốc PITR database không tự đưa blob store về cùng thời điểm.

### 6.3. Consistency khi backup PostgreSQL

Nexus không có global read-only mode cho PostgreSQL-backed deployments. Normal activity, gồm một số download, có thể cập nhật metadata. Nếu cần consistency mạnh nhất giữa PostgreSQL và blob store, dừng Nexus trong backup window theo hướng dẫn Sonatype.

Nếu dùng online backup/PITR, phải thiết kế cơ chế đồng bộ recovery point cho object storage/filesystem và kiểm thử restore/reconciliation. Không mặc định một snapshot độc lập của database là complete Nexus backup.

## 7. Khôi phục deployment dùng H2

H2 database nằm trong data directory, thường ở:

~~~text
<data-dir>/db
~~~

Có hai cách backup H2 phổ biến:
- Offline backup khi Nexus đã dừng; Sonatype khuyến nghị định kỳ backup toàn bộ thư mục db trong trạng thái offline.
- Admin - Backup H2 Database task; task tạo ZIP chứa database export. Task tạm suspend database write trong lúc backup và nên được schedule ngoài giờ cao điểm.

### 7.1. Restore offline H2 backup

1. Dừng Nexus hoàn toàn.
2. Backup riêng data directory hiện tại để bảo toàn trạng thái trước restore.
3. Restore toàn bộ file database H2 từ cùng backup set vào data-dir/db.
4. Không ghép các file DB từ những timestamp khác nhau.
5. Restore blob stores được backup tương ứng thời điểm.
6. Khôi phục node ID nếu chuyển server/restore theo procedure yêu cầu, từ data-dir/keystores/node/.
7. Khôi phục config/secret/permission phù hợp.
8. Khởi động đúng Nexus version tương thích.
9. Kiểm tra log và repository.

Không chỉ lấy riêng một file database nếu backup set có nhiều file cùng timestamp. Dữ liệu DB và blob phải khớp.

### 7.2. Restore từ Admin - Backup H2 Database task

1. Dừng Nexus.
2. Xác định backup directory cấu hình trong task.
3. Chọn ZIP có timestamp đúng.
4. Extract backup vào vùng tạm.
5. Thay toàn bộ files cần thiết trong data-dir/db bằng các file cùng backup timestamp.
6. Restore blob stores được backup tại thời điểm task chạy.
7. Kiểm tra node identity/configuration khi procedure cần.
8. Khởi động Nexus và kiểm tra.

Task backup H2 không tự backup toàn bộ blob stores. Không dùng ZIP H2 cùng blob snapshot của một thời điểm khác mà chưa có kế hoạch reconcile.

### 7.3. Lưu ý dung lượng và H2 upgrade

Quá trình nâng cấp H2 qua một số Nexus version yêu cầu export/import sang major version mới. Đây là upgrade procedure cụ thể, không phải thao tác copy file H2 giữa hai runtime bất kỳ.

Làm theo tài liệu upgrade path của đúng version. Không tự thay H2 JAR hoặc mở data file mới bằng bộ cài cũ để thử phục hồi.

## 8. Khác biệt OrientDB, PostgreSQL và các mốc version

Legacy OrientDB đã hết vòng đời hỗ trợ chính thức trong các Nexus version sau 3.70.x. Nexus 3.71.0 trở đi không còn hỗ trợ OrientDB; deployment chưa migrate cần ở dòng 3.70.x cho tới khi thực hiện migration.

| Mốc | Thay đổi | Hệ quả recovery/compatibility |
|---|---|---|
| 3.70.x | Dòng cuối hỗ trợ OrientDB | Không dùng binary mới hơn để mở dữ liệu OrientDB |
| 3.71.0+ | OrientDB không còn hỗ trợ; database path chuyển sang H2/PostgreSQL | Cần migration database trước khi nâng |
| 3.77.2 | PostgreSQL được hỗ trợ cho Community Edition theo tài liệu hiện hành | Xác minh edition và database mode |
| 3.81.0 | Các thay đổi parser/endpoint và kiến trúc khác | Kiểm tra upgrade notes và integration |
| 3.87.0+ | Bundled Java 21 runtime | Truststore Java cũ không tự được tái sử dụng |

Bảng chỉ nêu các mốc ảnh hưởng trực tiếp đến recovery/configuration; luôn kiểm tra Upgrade Paths và release notes cho toàn bộ dải version giữa nguồn và đích.

### 8.1. OrientDB không tương đương H2/PostgreSQL backup

OrientDB, H2 và PostgreSQL có định dạng, schema và công cụ backup khác nhau. Không chép thư mục OrientDB vào deployment PostgreSQL rồi kỳ vọng Nexus đọc được.

Khi chuyển từ OrientDB:
- Dùng migration guide/Database Migrator dành cho nguồn và đích.
- Sao lưu database, blob stores và data directory.
- Kiểm tra plugin/repository format tương thích PostgreSQL.
- Kiểm tra security/config migration.
- Chạy validation trên clone trước cutover.
- Giữ backup pre-migration đủ lâu để rollback bằng restore, không phải downgrade binary.

Tài liệu Sonatype cảnh báo một số tính năng/legacy format/plugin không tương thích PostgreSQL. Kiểm kê trước khi migration.

## 9. Java runtime và trust store compatibility

Nexus 3.87.0 trở lên sử dụng bundled Java 21 runtime theo upgrade documentation. Nếu deployment trước đó dựa vào external JVM hoặc certificate được thêm vào Java truststore cũ, các cấu hình ấy không tự được kế thừa.

Sau restore/upgrade version có đổi runtime:
- Xác nhận Nexus đang chạy bundled hay external JVM.
- Xác minh JAVA_HOME/JVM override nếu có.
- Kiểm tra truststore path và password references.
- Import/khai báo lại CA cho outbound proxy, LDAP, SAML và HTTPS endpoint khi cần.
- Kiểm tra keystore server-side và private key permissions.
- Kiểm tra cipher/protocol support theo môi trường.
- Chạy test repository proxy, LDAP/SAML login và client HTTPS.

Không copy nguyên truststore cũ vào runtime mới mà không kiểm tra CA, expiry, path và policy. Tách trust anchor công khai, CA nội bộ và server keystore.

## 10. Khôi phục file cấu hình và external dependencies

Nexus configuration có thể nằm trong database, data directory hoặc external deployment layer.

### 10.1. Config cần kiểm kê

| Nhóm | Ví dụ | Phục hồi |
|---|---|---|
| Database connection | JDBC URL, user/password | Secret manager và connection config |
| Runtime | JVM memory, temp dir, system properties | Đối chiếu với version mới |
| Network | Base URL, reverse proxy, forwarded headers | DNS/proxy/firewall config |
| TLS | HTTPS keystore, CA trust | Khôi phục certificate/chain/private key an toàn |
| Proxy | HTTP/HTTPS proxy, excluded hosts | Endpoint và credential đúng môi trường |
| Identity | LDAP/SAML/SSO config | URL, CA, bind credential, metadata |
| Blob store | File path, bucket, region, endpoint | Đúng snapshot và location |
| Service/container | systemd, Kubernetes manifest, env | Đúng image/version, volume, permissions |
| Plugins | External plugin JAR/config | Compatibility matrix/version |
| License | Entitlement/license file hoặc integration | Hợp lệ cho target environment |

### 10.2. Không copy toàn bộ install config một cách mù quáng

Install directory được thay khi upgrade và base configuration có thể đổi. Data directory tồn tại qua upgrade. So sánh file config cũ/mới:
1. Ghi lại custom changes trước restore.
2. Dùng base config của đúng Nexus version target.
3. Chỉ áp dụng custom override còn cần.
4. Chuyển secret qua secret manager.
5. Kiểm tra path có tồn tại và quyền đọc.
6. Kiểm tra JVM/Jetty/TLS config theo version.
7. Test startup trên môi trường cô lập.

Các file chỉnh sửa thủ công dưới install-dir/etc có thể cần được áp dụng lại vào bộ cài mới theo hướng dẫn version. Ưu tiên override files ở data directory khi sản phẩm khuyến nghị.

### 10.3. Node ID và keystore

Nexus tạo node identity dưới data directory keystores. Một số restore, relocation và H2 restore procedure yêu cầu giữ node ID files đúng vị trí. Khi thay server:
- Theo đúng procedure restore/move của deployment type.
- Khôi phục node identity trong trường hợp tài liệu yêu cầu.
- Không sao chép tùy tiện node ID giữa các active nodes trong cluster.
- Kiểm tra cluster identity và blob-store metrics/report sau startup.

## 11. Khôi phục blob store và đường dẫn storage

### 11.1. File-based blob store

File blob store thường nằm dưới data-dir/blobs khi dùng relative path, nhưng có thể nằm ở mount riêng. Khôi phục:
1. Xác minh path cấu hình trong Nexus.
2. Mount đúng filesystem/snapshot.
3. Restore đúng nội dung blob store.
4. Giữ ownership/permissions phù hợp service account.
5. Đảm bảo filesystem mount trước khi Nexus start.
6. Kiểm tra free space và inode.
7. Không cho Nexus ghi vào thư mục rỗng nếu dự kiến chứa dữ liệu cũ.

Nếu đổi location, database blob-store configuration phải trỏ tới path đích đúng. Đây là thay đổi cấu hình có thể ảnh hưởng tất cả repository dùng blob store đó.

### 11.2. Object storage

Với S3/object storage:
- Khôi phục bucket/prefix từ snapshot hoặc replication đã xác định.
- Giữ region, endpoint, encryption, versioning và lifecycle settings phù hợp.
- Khôi phục IAM/service credentials qua secret manager.
- Xác minh Nexus process có quyền list/read/write theo yêu cầu.
- Kiểm tra bucket không bị lifecycle rule xóa object đang được tham chiếu.
- Đợi provider restore/replication đủ hoàn tất trước khi bật traffic.

Không giả định S3 replication tự phục hồi database metadata. Database và bucket phải được phục hồi về recovery point có thể đối chiếu.

### 11.3. Relocation khác restore

Khi chuyển sang path/bucket mới, không chỉ copy blobs rồi đổi hostname. Cần cập nhật blob-store configuration hoặc dùng task/vendor-supported migration. Tài liệu Sonatype khuyến nghị dùng công cụ cloud vendor cho migration khối lượng lớn và backup trước khi di chuyển.

Không thay đổi trực tiếp filesystem path của blob store sau khi khởi tạo mà không làm theo procedure; Nexus database còn lưu mapping blob store.

## 12. Khôi phục khi database và blob store lệch nhau

Một số tình huống có thể tạo inconsistency:
- Restore database và blob snapshots khác thời điểm.
- Region failover với replication lag.
- Database backup mới hơn artifact storage.
- Storage restore bỏ sót object/prefix.
- Copy file-based blob store không hoàn tất.
- Blob metadata bị lỗi/corruption.

Nexus có Data Repair Tasks để phục hồi metadata bị thiếu khi artifact vẫn tồn tại trong storage.

### 12.1. Task theo version

Tài liệu Sonatype ghi nhận từ Nexus 3.84.0 các task được đổi tên:
- Verify and Repair Data Consistency → Repair - Data Repair Plan.
- Execute Plan Data Repair → Repair - Execute Data Repair Plan.

Các task mới thay thế Reconcile Component Database From Blob Store cho các recovery scenario; cho phép giới hạn time range, chọn blob stores và repositories ưu tiên.

### 12.2. Nguyên tắc repair

1. Không chạy repair trước khi xác nhận backup và blob store đúng target.
2. Giữ Nexus ở trạng thái cô lập/maintenance khi cần.
3. Đọc task logs và version-specific instructions.
4. Tạo Data Repair Plan với khoảng thời gian và blob stores phù hợp.
5. Review plan trước khi execute.
6. Execute theo scope đã phê duyệt.
7. Kiểm tra component/asset được khôi phục và duplicate/conflict.
8. Kiểm tra search/index và checksum.
9. Lưu báo cáo plan và execution.
10. Nếu mất metadata hoặc database corruption nghiêm trọng, liên hệ Sonatype Support theo hướng dẫn resiliency.

Không tự sửa database SQL, thay blob metadata hoặc xóa file orphan bằng shell. Blob metadata và storage reference được Nexus quản lý; thao tác ngoài ứng dụng có thể làm inconsistency nặng hơn.

## 13. Quy trình restore end-to-end

### Giai đoạn A — Chuẩn bị

1. Chọn incident commander và recovery operator.
2. Xác định RPO/RTO, recovery point và phạm vi repositories.
3. Chặn write/publish và thông báo consumer maintenance.
4. Ghi Nexus version/build, database engine, Java runtime và plugin list nguồn.
5. Xác định backup ID, database point, blob snapshot IDs và config snapshot.
6. Xác minh checksum/manifest backup và quyền truy cập.
7. Chuẩn bị host/cluster/storage trống và network isolation.
8. Xác nhận secret/certificate/identity provider cần thiết.

### Giai đoạn B — Phục hồi dữ liệu

1. Cài đúng Nexus version/build phù hợp backup.
2. Khôi phục database bằng native/managed restore.
3. Khôi phục toàn bộ blob stores tương ứng.
4. Khôi phục data directory configuration và keystore theo procedure.
5. Cấu hình JDBC/storage secrets.
6. Chỉnh path/permission/mount để service account truy cập.
7. Kiểm tra network, DNS, TLS và DB connection.
8. Xác nhận không mount nhầm production data.

### Giai đoạn C — Khởi động có kiểm soát

1. Start Nexus trên network cô lập.
2. Theo dõi startup log và database connection.
3. Xác minh repository list và blob store state.
4. Kiểm tra task/status và cảnh báo.
5. Xác minh user/admin login và auth provider.
6. Kiểm tra component/asset search.
7. Nếu có mismatch, chạy data repair workflow đúng version.
8. Không mở client traffic khi chưa qua validation.

### Giai đoạn D — Validation trước cutover

- Repository config/format/type đúng.
- Component sample theo từng format hiển thị.
- Asset sample tải được và checksum khớp.
- Maven/npm/Docker/Raw clients hoạt động qua endpoint thật.
- Upload vào lab/temporary hosted repository thành công.
- LDAP/SAML/service account và RBAC đúng.
- TLS certificate, proxy và outbound proxy hoạt động.
- Blob store capacity và metrics hợp lệ.
- Không có task cleanup/retention bất ngờ.
- Backup mới được tạo từ deployment đã phục hồi.

### Giai đoạn E — Cutover và quan sát

1. Phê duyệt cutover.
2. Chuyển DNS/load balancer/client endpoint theo kế hoạch.
3. Bật traffic theo từng bước.
4. Theo dõi error rate, latency, repository access và storage.
5. Giữ recovery source/snapshot theo retention.
6. Ghi thời điểm hoàn tất và RPO/RTO thực tế.
7. Đóng incident sau khi consumer owners xác nhận.

## 14. Kiểm tra tương thích trước khi start

| Nhóm | PASS condition |
|---|---|
| Nexus binary | Version/build được support cho recovery point |
| Database engine | Backup và target engine tương thích |
| Database schema | Không mở schema mới bằng binary cũ |
| Java runtime | Phiên bản phù hợp, bundled/external được xác định |
| Blob stores | Tất cả store/prefix/path tương ứng đã restore |
| Data directory | Đúng cấu trúc và permission |
| Node identity | Khôi phục theo procedure cần thiết |
| TLS trust | CA/keystore tương thích runtime |
| Secrets | Database/proxy/cloud/LDAP credentials hợp lệ |
| Plugins | Bản plugin tương thích Nexus/database |
| License | Entitlement hợp lệ |
| Network | DB/blob/proxy/identity endpoints reachable |
| Backup set | Database và blob recovery point được đối chiếu |
| Restore validation | Có test restore gần đây và evidence |

## 15. Troubleshooting sau restore

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Nexus không start sau downgrade | Data directory/database đã được version mới cập nhật | Dừng thử binary cũ; restore backup trước upgrade |
| Database connection refused | JDBC URL/secret/network/DB service sai | Kiểm tra config và DB logs |
| Schema version mismatch | Nexus binary không tương thích database | Chọn version đúng backup hoặc chạy upgrade path riêng |
| Component có metadata nhưng download 404/500 | Blob store thiếu hoặc recovery point lệch | Xác minh blob snapshots và data repair |
| Blob tồn tại nhưng Search không thấy | Database metadata thiếu | Data Repair Plan/Execute theo version |
| H2 database không mở | File set khác timestamp hoặc H2 version không phù hợp | Restore toàn bộ file set tương ứng |
| Node metrics/report sai sau move | Node ID chưa restore theo procedure | Kiểm tra data-dir/keystores/node |
| LDAP/proxy TLS lỗi sau lên 3.87+ | Java 21 truststore mới không có CA cũ | Cài CA vào trust configuration runtime mới |
| Repository list thiếu | Database snapshot sai hoặc restore nhầm DB | Kiểm tra database recovery ID |
| Docker image thiếu layer | Blob store/prefix/snapshot chưa đủ | Đối chiếu manifest/layer và storage |
| Permission denied trên blob | Ownership/ACL/path mount sai | Sửa quyền storage theo service account |
| URL redirect sai | Reverse proxy/base URL config không được khôi phục | Kiểm tra Host/X-Forwarded headers/base URL |
| Repair task báo conflict | Data mismatch phức tạp hoặc scope sai | Dừng và nhờ support/DBA review |
| Search trả kết quả không đầy đủ | Index chưa rebuild hoặc upgrade task chưa chạy | Kiểm tra upgrade path và repair/rebuild task |

### 15.1. Không dùng các thao tác này để “cứu nhanh”

- Không chép database file đang chạy.
- Không ghép H2 files từ các timestamp khác nhau.
- Không khởi chạy binary cũ trên data directory đã upgrade.
- Không xóa blob trực tiếp khỏi filesystem/bucket.
- Không sửa SQL table trực tiếp khi chưa có procedure hỗ trợ.
- Không trỏ production Nexus vào bucket restore đang thử nghiệm.
- Không bỏ qua checksum/backup manifest.
- Không mở traffic khi data repair vẫn đang chạy.
- Không xóa backup trước khi recovery test và acceptance hoàn tất.

## 16. RPO, RTO và diễn tập phục hồi

RPO (Recovery Point Objective) là mức mất dữ liệu tối đa chấp nhận được tính theo thời gian. RTO (Recovery Time Objective) là thời gian mục tiêu để dịch vụ khôi phục.

Ví dụ:
- RPO 15 phút: database/blob replication hoặc backup cadence phải đáp ứng mức dữ liệu mất tối đa này.
- RTO 4 giờ: restore data, database và validation phải hoàn thành trong 4 giờ.

Đây là ví dụ mục tiêu. Tính RPO/RTO theo từng workload và chi phí storage/replication.

### 16.1. Đo RPO thực tế

1. Chọn backup database và blob snapshot.
2. Ghi recovery point từng thành phần.
3. Tính chênh lệch giữa thời điểm sự cố và recovery point.
4. Đo số upload/download/metadata change có thể mất.
5. Ghi lại nếu database/blob point lệch nhau.
6. Xác định worst-case trong kỳ.

### 16.2. Đo RTO thực tế

Tách thời gian:
- Provision host/database/storage.
- Download/install compatible binary.
- Restore PostgreSQL/H2.
- Restore blob stores.
- Restore config/secrets.
- Startup and repair.
- Smoke test/approval.
- DNS/load balancer cutover.

Nếu restore blob store nhiều TB mất nhiều giờ, tăng tần suất backup database một mình không giải quyết được RTO. Cần snapshot/replication và phương án storage-aware.

### 16.3. Diễn tập

1. Dùng backup đã mã hóa tại vùng test.
2. Restore vào môi trường cô lập.
3. Xác minh version/database/runtime.
4. Chạy representative client tests.
5. Kiểm tra component count/sample checksum.
6. Thử login, permissions và proxy.
7. Đo RPO/RTO.
8. Lưu bằng chứng và gap.
9. Sửa runbook rồi diễn tập lại.

Một bản backup chưa từng restore thử không phải bằng chứng đầy đủ rằng có thể phục hồi.

## 17. Bài thực hành: phục hồi vào phiên bản và cấu hình tương thích

### Bài A — Lập recovery inventory

1. Ghi Nexus version/build từ deployment lab.
2. Ghi database engine/version.
3. Inventory blob stores, type và path/bucket.
4. Ghi data directory, install directory, Java runtime.
5. Inventory plugin, truststore, keystore, secret references và reverse proxy.
6. Tạo backup manifest với timestamp/recovery IDs.

**Kết quả:** compatibility map có thể dùng để provision target.

### Bài B — Restore H2 cùng version

1. Tạo backup H2 theo offline hoặc task.
2. Backup blob stores tại cùng recovery point.
3. Tạo target lab sạch với version tương ứng.
4. Dừng target.
5. Restore toàn bộ H2 file set và blob stores.
6. Khôi phục node identity/config theo procedure.
7. Start và xác minh repository/component/assets.

**Kết quả:** H2 database và blob bytes cùng recovery point hoạt động.

### Bài C — Restore PostgreSQL

1. Tạo pg_dump hoặc physical backup/PITR lab.
2. Tạo blob-store snapshot cùng cửa sổ.
3. Restore database vào PostgreSQL target sạch.
4. Restore blob stores và required data directory.
5. Cấu hình Nexus trỏ database target.
6. Start trên network cô lập.
7. Xác minh DB, component và blob state.

**Kết quả:** deployment PostgreSQL được phục hồi mà không dùng H2 task thay thế.

### Bài D — Kiểm tra version/runtime compatibility

1. Tạo restore test trên version backup.
2. Ghi baseline plugin/config/truststore.
3. Clone môi trường và thử upgrade theo official path.
4. Kiểm tra Java runtime, database migration và trust CA.
5. Chạy validation sau upgrade.
6. Thử rollback chỉ trong lab bằng restore pre-upgrade backup.
7. Ghi rõ vì sao thay binary cũ trên upgraded data directory không phải downgrade hợp lệ.

**Kết quả:** phân biệt được restore version cũ với migration/upgrade sang version mới.

### Bài E — Data repair sau restore lệch

1. Tạo lab backup database/blob ở hai point khác nhau.
2. Restore vào network cô lập.
3. Xác định metadata thiếu hoặc blob orphaned.
4. Chọn Data Repair Plan theo time range/blob store/repository.
5. Review plan.
6. Execute theo procedure của version lab.
7. Kiểm tra component/asset và checksum.
8. Lưu repair report.

**Kết quả:** hiểu cách reconcile có kiểm soát, không sửa storage/database trực tiếp.

### Tiêu chí PASS

| Tiêu chí | PASS khi... |
|---|---|
| Compatibility inventory | Có Nexus version, DB engine/schema, Java và plugin |
| Backup coherence | DB và blob stores có recovery point phù hợp |
| Configuration | JDBC, path, TLS, secret và identity được phục hồi |
| H2/PostgreSQL | Dùng đúng procedure theo database |
| Restore | Nexus start trên version tương thích |
| Consistency | Component metadata và blob assets khớp |
| Repair | Chỉ chạy data repair sau khi review plan |
| Validation | Repository, search, download, upload và client tests đạt |
| RPO/RTO | Đo thực tế và so với mục tiêu |
| Evidence | Manifest, checksums, logs và restore test lưu lại |

## 18. Câu hỏi tự kiểm tra

1. **Vì sao cần restore database và blob store cùng recovery point?** Database chứa pointer/metadata tới blob; lệch thời điểm có thể tạo missing data hoặc orphan blob.
2. **Restore H2 có thể chỉ lấy một file DB không?** Không; dùng toàn bộ file set tương ứng timestamp/backup procedure.
3. **H2 backup task có backup blob stores không?** Không; blob store cần backup riêng tại cùng thời điểm.
4. **PostgreSQL backup có task tương tự H2 trong Nexus không?** Không; dùng PostgreSQL-native hoặc infrastructure-provider backup.
5. **Nexus PostgreSQL có global read-only mode cho backup không?** Không; hoạt động bình thường có thể thay đổi metadata.
6. **Vì sao không downgrade bằng binary cũ?** Data directory/schema có thể đã được version mới cập nhật; downgrade không được hỗ trợ.
7. **OrientDB còn được hỗ trợ sau 3.70.x không?** Không; version sau 3.70.x yêu cầu migrate sang H2 hoặc PostgreSQL.
8. **Nexus 3.87+ thay Java gì?** Dùng bundled Java 21 runtime theo tài liệu upgrade.
9. **Truststore Java cũ có tự dùng lại không?** Không nhất thiết; CA cần được cấu hình cho runtime mới.
10. **Khi database thiếu metadata nhưng blob còn thì sao?** Dùng Data Repair Plan/Execute theo version và review scope.
11. **Task data repair đổi tên ở version nào?** 3.84.0 theo tài liệu Sonatype.
12. **Restore sang server khác cần chú ý gì?** Data directory, node ID/keystore, paths, external DB và credentials.
13. **Blob store file-based chuyển path thế nào?** Dùng procedure đổi mapping/location, không chỉ di chuyển file và bỏ qua database config.
14. **Một backup ZIP H2 có thể dùng để chuyển deployment bất kỳ không?** Không; backup task có mục đích và phạm vi restore cụ thể.
15. **Làm sao biết backup usable?** Restore thử, kiểm tra metadata/blob consistency và chạy client smoke tests.

## Tài liệu tham khảo chính thức

- [Sonatype – Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): tổng quan database, blob store và data recovery.
- [Sonatype – Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): thành phần backup và recovery-point coordination.
- [Sonatype – Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): native PostgreSQL backup/restore và consistency.
- [Sonatype – Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline H2, backup task và restore file set.
- [Sonatype – Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): pre-upgrade backup, downgrade không được hỗ trợ và Java runtime.
- [Sonatype – Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): các mốc migration/version đặc biệt.
- [Sonatype – Nexus Repository Database](https://help.sonatype.com/en/database-options.html): OrientDB, H2 và PostgreSQL compatibility.
- [Sonatype – Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): repair plan và reconcile database/blob stores; đổi tên task ở 3.84.0.
- [Sonatype – Directories](https://help.sonatype.com/en/directories.html): install directory và data directory.
- [Sonatype – Storage Guide](https://help.sonatype.com/en/storage-guide.html): blob stores và storage layout.
- [Sonatype – Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): RPO/RTO và restore testing.
- [Sonatype Support – Moving a Nexus Repository 3 Instance to a New Location](https://support.sonatype.com/hc/en-us/articles/360010352014-Moving-a-Nexus-Repository-3-Instance-to-a-New-Location): node/data/blob/database khi relocation.
- [Sonatype – Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database failure, restore và support guidance.

*Restore commands và file paths trong bài là ví dụ, cần điều chỉnh theo operating system, database, deployment và Nexus version. Không chạy restore trên production nếu chưa xác minh target, recovery point, permissions và backup integrity. Đây là runbook thiết kế; procedure chính thức của đúng version và hướng dẫn DBA/Sonatype Support có quyền ưu tiên khi xử lý dữ liệu production.*
