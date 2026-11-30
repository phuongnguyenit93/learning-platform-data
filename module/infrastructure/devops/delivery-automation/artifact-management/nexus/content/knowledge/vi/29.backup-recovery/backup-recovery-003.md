# Bảo toàn thư mục dữ liệu, cấu hình, khóa và định danh node cần thiết

> **Chương:** Sao lưu và phục hồi
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Thiết kế backup/restore nhất quán cho Sonatype Nexus Repository, bao gồm database, blob stores, data/application directories, cấu hình tùy chỉnh, encryption secrets và node ID; kiểm tra khả năng phục hồi và chuẩn bị disaster recovery.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Giải thích vì sao database và blob store phải được backup tại các recovery point tương ứng.
2. Xác định dữ liệu cần bảo toàn trong `$data-dir`, `$install-dir`, PostgreSQL/H2 và object storage.
3. Lập inventory cấu hình, encryption secrets, certificates, service identity và node ID.
4. Phân biệt quy trình backup PostgreSQL với embedded H2.
5. Xây dựng RPO/RTO và lịch backup phù hợp workload.
6. Restore trong môi trường cô lập, xác minh metadata/blob consistency và khả năng tải artifact.
7. Dùng Data Repair Tasks đúng phiên bản khi database và blob storage lệch nhau.
8. Lập runbook phục hồi cùng evidence, approval, rollback và disaster recovery.

**Nguyên tắc cốt lõi:** Nexus lưu metadata/configuration trong database và bytes trong blob stores. Backup database mà thiếu blob store, hoặc restore hai phần từ thời điểm không tương ứng, có thể tạo component metadata trỏ tới blob không tồn tại hoặc blob không có metadata. Phải bảo vệ cả hai cùng các file định danh/cấu hình bắt buộc, rồi chứng minh bằng restore test.

## 2. Nexus lưu dữ liệu ở đâu?

### 2.1. Hai thư mục chính

| Thư mục | Nội dung | Vai trò với backup |
| --- | --- | --- |
| `$install-dir` | Application, Java libraries, startup scripts và file cấu hình của bản cài | Lưu version/build và cấu hình cần tái tạo; directory thường thay thế khi upgrade |
| `$data-dir` | Dữ liệu được Nexus quản lý, metadata, cấu hình runtime, keys, logs và các dữ liệu persistence | Thành phần chính cần bảo vệ và giữ qua upgrade/restore |

Data directory mặc định thường là `sonatype-work/nexus3` tương đối với installation directory, nhưng operator có thể thay đổi. Không suy đường dẫn thực tế từ ví dụ mặc định; xác minh runtime configuration và deployment manifest.

### 2.2. Thành phần quan trọng trong data directory

| Path tương đối | Nội dung | Cách xử lý |
| --- | --- | --- |
| `db/` | Embedded H2 database khi dùng H2 | Backup toàn bộ files cùng recovery point; không dùng khi external PostgreSQL |
| `blobs/` | File blob stores nếu cấu hình relative path mặc định | Backup riêng theo storage method; tránh duplicate nếu đã backup riêng |
| `etc/` | Runtime configuration và customizations | Bảo toàn, review secret/certificate trước khi lưu trữ |
| `keystores/` | Keys do Nexus tạo/quản lý, gồm node identity | Backup; đặc biệt giữ `keystores/node/` |
| `log/` | Active/archived logs và task logs | Retain theo policy điều tra/đối soát |
| `tmp/` | Temporary data | Thông thường không phải nguồn phục hồi chính; đánh giá theo phiên bản/use case |
| `health-check/` | Cached health reports | Có thể tái tạo tùy feature; xác minh yêu cầu |

Với external PostgreSQL, `$data-dir/db` không phải database chính. Database phải được backup bằng công cụ PostgreSQL hoặc dịch vụ managed database tương ứng.

### 2.3. Blob stores có thể nằm ngoài data directory

Nexus repositories được cấu hình trỏ tới một blob store hoặc blob store group. Storage có thể là:

- File system directory;
- Network/shared storage;
- Cloud object storage như S3 hoặc dịch vụ tương đương;
- Blob store group kết hợp nhiều vị trí/storage types.

Backup phải theo **vị trí thực tế của từng blob store**, không chỉ sao chép `$data-dir`. Sonatype khuyến nghị đặt blob store ngoài `sonatype-work` cho deployment resilient/HA; điều này cũng giúp quản lý backup và shared storage.

Không đổi tên, sửa hoặc xóa trực tiếp blob files trong storage để xử lý repository. Nexus obfuscate/đổi tên nội dung và quản lý metadata; thao tác filesystem ngoài Nexus có thể phá consistency.

## 3. Database và blob store phải khớp nhau

### 3.1. Quan hệ giữa metadata và binary

Mỗi artifact thường có ba lớp dữ liệu liên quan:

1. Binary được ghi vào blob storage.
2. Metadata file về artifact được lưu cùng vùng blob theo cơ chế Nexus.
3. Database lưu entry/metadata và tham chiếu tới blob.

Database có thể chứa pointer tới blob; blob store cũng có thể chứa artifact chưa có database record nếu backup/restore không cùng thời điểm.

### 3.2. Vì sao backup cùng recovery point?

Ví dụ:

| Thời điểm | Sự kiện | Kết quả khi backup lệch thời điểm |
| --- | --- | --- |
| 10:00 | Database snapshot | Chưa có metadata cho artifact A |
| 10:03 | CI publish artifact A, blob được ghi | Blob A tồn tại |
| 10:05 | Blob store snapshot | Có blob A nhưng DB snapshot không tham chiếu |
| Restore | Dùng DB 10:00 + blob 10:05 | Artifact A có thể bị orphan/unindexed |

Chiều ngược lại cũng có thể xảy ra: database backup đã tham chiếu component B nhưng blob backup cũ hơn chưa chứa binary B. Consumer thấy metadata nhưng không tải được file.

Sonatype yêu cầu lập kế hoạch database và repository data backup ở thời điểm xấp xỉ nhau để giảm sai lệch. Với PostgreSQL, không có global read-only mode của Nexus; một số download request vẫn cập nhật metadata. Nếu cần consistency mạnh nhất, dừng Nexus trong backup window.

### 3.3. Backup không chỉ là database dump

Một bản backup có thể giải mã/khôi phục được cần:

- Database snapshot phù hợp;
- Corresponding blob stores từ cùng/điểm tương ứng;
- File system data cần thiết;
- Node ID;
- Encryption secrets/key material và custom trust/config nếu sử dụng;
- Inventory của Nexus version, license/deployment settings và external dependencies.

Chỉ có một file SQL/ZIP database không đủ để tái tạo toàn bộ repository.

## 4. Bảo toàn configuration, secrets, encryption keys và node ID

### 4.1. Runtime configuration

Bảo vệ các cấu hình được duy trì dưới `$data-dir/etc` và cấu hình tùy chỉnh theo deployment:

- Repository/blob store configuration;
- PostgreSQL connection settings (không để lộ password trong backup index);
- JVM/runtime settings và service configuration cần tái tạo;
- Reverse proxy/ingress route và TLS settings;
- LDAP/SSO/SMTP/proxy/IQ integration endpoints;
- Custom properties, scripts/task definitions nếu vẫn được hỗ trợ;
- Certificate/truststore và private key mà Nexus cần sử dụng.

`$install-dir` chứa application/Java/config cơ bản và thường được thay khi nâng cấp. Giữ bản Nexus installer/image digest và deployment manifests; không mặc định restore installation directory cũ lên version khác mà không theo upgrade/recovery instructions.

### 4.2. Encryption secrets

Nexus có thể mã hóa secrets/credentials trong database. Nếu deployment sử dụng custom encryption key hoặc secrets file, phải bảo vệ và phục hồi đúng file, đường dẫn, quyền truy cập và version tương ứng.

- Lưu key trong secret manager/vault có access control và audit;
- Backup bản key cần thiết bằng kênh bảo mật độc lập;
- Giữ key ID, thời điểm active và lịch sử rotation;
- Không lưu plaintext key trong cùng bucket công khai với database dump;
- Xác minh key có sẵn trước khi khởi động instance phục hồi;
- Trong HA, tất cả nodes cần truy cập secrets file/key theo tài liệu.

Nếu mất encryption key, dữ liệu credential đã mã hóa có thể không giải mã được. Nếu key bị thay đổi sai thứ tự, Nexus có thể không đọc được encrypted values. Không thực hiện re-encryption trong lúc upgrade; tuân thủ quy trình key rotation riêng.

### 4.3. Re-encryption và rotation

Nếu cần đổi encryption key:

1. Xác định active key và previous key đang dùng.
2. Backup database, blob/config và secrets file trước thao tác.
3. Chuẩn bị file JSON secrets theo schema của release.
4. Với HA, đảm bảo tất cả nodes có file/keys trước khi kích hoạt key theo rolling procedure.
5. Thực hiện API/task re-encryption theo hướng dẫn Sonatype của đúng version.
6. Xác minh các secrets tích hợp đọc được.
7. Giữ previous key theo yêu cầu migration/rollback.
8. Chỉ gỡ key cũ khi đã xác nhận không còn dữ liệu cần nó.

Không tự sửa encrypted value trong database hoặc xóa key cũ chỉ vì key mới đã active.

### 4.4. Node ID

Mỗi Nexus Repository instance có một ID riêng. Sonatype yêu cầu backup các file lưu node ID tại:

```text
$data-dir/keystores/node/
```

Khi restore hoặc di chuyển instance sang server khác, đặt các file node ID trở lại **đúng vị trí này trước khi start Nexus**. Node ID cần thiết để blob storage metrics (size/count) và Nexus Firewall reports hoạt động đúng.

Không khởi động instance mới tạo node ID khác trước rồi mới chép node ID backup nếu có thể tránh; thực hiện theo đúng thứ tự của recovery procedure.

### 4.5. Certificate và external identity

Ngoài Nexus data directory, inventory các thành phần external:

- TLS server certificate/private key tại reverse proxy/load balancer;
- CA nội bộ trong Nexus/Java truststore và runner clients;
- LDAP/SSO service account/metadata;
- SMTP/outbound proxy credential;
- IQ Server connection token/service identity;
- Cloud storage IAM role/access policy;
- PostgreSQL credentials và network allowlist;
- DNS records, firewall routes và load balancer configuration.

Backup không nhất thiết phải sao chép mọi external secret vào Nexus archive. Hãy giữ reference/restore procedure và bảo đảm secret manager còn khả năng cấp lại.

## 5. Xác định RPO và RTO

### 5.1. RPO

Recovery Point Objective (RPO) là lượng dữ liệu tối đa tổ chức chấp nhận mất, tính theo thời gian trước sự cố.

Ví dụ:

| RPO mục tiêu | Cách hiểu | Hệ quả backup |
| --- | --- | --- |
| 24 giờ | Chấp nhận mất tối đa gần một ngày thay đổi | Backup định kỳ có thể đủ với workload thấp |
| 4 giờ | Giới hạn cửa sổ mất dữ liệu nhỏ hơn | Tăng tần suất snapshot/replication và kiểm tra consistency |
| 15 phút | RPO nghiêm ngặt | Cần PostgreSQL WAL/PITR và blob storage replication/backup tương ứng |

RPO database và blob store phải phối hợp. WAL/PITR database một mình không phục hồi binary đã mất khỏi blob store.

### 5.2. RTO

Recovery Time Objective (RTO) là thời gian mục tiêu từ lúc dịch vụ gián đoạn tới khi consumer có thể dùng lại repository.

RTO phải tính cả:

- Provision host/container/network;
- Restore database;
- Restore/attach blob stores;
- Restore config/keys/node ID;
- Start Nexus và warm-up/index/cache nếu cần;
- Data Repair/reconciliation nếu snapshot không khớp;
- Smoke tests Maven/npm/Docker;
- DNS/load balancer cutover và thông báo consumer.

### 5.3. Ví dụ service tier

| Tier | RPO ví dụ | RTO ví dụ | Pattern có thể phù hợp |
| --- | --- | --- | --- |
| Dev/test | 24 giờ | 1 ngày làm việc | Scheduled backup và restore test |
| Team shared | 4 giờ | 4–8 giờ | Coordinated DB/blob snapshots, automation |
| Release-critical | 15–60 phút | 1–4 giờ | PostgreSQL PITR/WAL + blob replication/DR runbook |

Các con số chỉ để thảo luận. Owner dịch vụ phải phê duyệt mục tiêu theo business impact và ngân sách.

## 6. Chuẩn bị backup plan

### 6.1. Inventory trước khi chạy

| Thành phần | Câu hỏi | Evidence |
| --- | --- | --- |
| Nexus version | Exact version/build? | Version inventory |
| Deployment | Single node, HA, Docker, Kubernetes? | Architecture/runbook |
| Database | H2, PostgreSQL, legacy OrientDB? | Connection/config inventory |
| Blob stores | File, NFS/shared, S3/object, group? | Repository/storage map |
| Data directory | Path/volume? | Runtime configuration |
| Node ID | File có tồn tại và backup? | `$data-dir/keystores/node/` inventory |
| Encryption | Default/custom key, secrets file? | Key ID/secret manager reference |
| External config | Proxy, DNS, TLS, IdP, IQ? | Config backup/reference |
| Backup destination | Separate site/account? | Storage policy |
| Restore owner | Ai thực hiện? | On-call/DR roster |

### 6.2. Backup destinations

Chọn nơi backup:

- Khác host và khác failure domain với Nexus;
- Tách credentials và quyền delete khỏi service publisher/admin;
- Encryption at rest và in transit;
- Immutable/object lock hoặc write-once policy nếu có;
- Versioning và retention policy;
- Access logging và alert cho deletion/overwrite;
- Cross-region/cross-account copy theo DR objective;
- Định kỳ kiểm tra integrity/checksum.

Không đặt backup duy nhất trên cùng filesystem/blob volume của Nexus; ransomware, storage failure hoặc thao tác nhầm có thể xóa cả production và backup.

### 6.3. Lịch backup

Ví dụ:

| Thành phần | Tần suất tham khảo | Ghi chú |
| --- | --- | --- |
| PostgreSQL | Daily full + WAL/PITR theo RPO | Dùng PostgreSQL-native/provider tooling |
| Blob store | Snapshot/replication liên tục hoặc theo lịch | Phải khớp database recovery points |
| `$data-dir/etc` và required files | Khi thay đổi + định kỳ | Include config/secrets references |
| Node ID | Mỗi lần tạo/backup và sau thay đổi identity | Bắt buộc giữ cùng deployment |
| `$install-dir`/image | Mỗi release/upgrade | Ghi exact version/digest |
| External proxy/TLS/IdP config | Theo change + định kỳ | Quản lý tại hệ thống cấu hình tương ứng |

Backup tần suất cao nhưng không restore được vẫn không đáp ứng RPO/RTO. Đặt lịch restore test và kiểm tra log từng backup job.

## 7. Backup với PostgreSQL

PostgreSQL là database được Sonatype khuyến nghị cho production. Backup PostgreSQL được quản lý **bên ngoài Nexus Repository** bằng native PostgreSQL tools hoặc managed database provider.

### 7.1. Yêu cầu consistency

- Backup PostgreSQL và corresponding blob stores tại các recovery point gần nhau;
- Backup file-system data cần thiết và node ID;
- Nexus không có global read-only mode cho PostgreSQL deployments;
- Một số download requests vẫn cập nhật metadata;
- Nếu cần consistency mạnh nhất, stop Nexus trong backup window;
- Nếu không dừng Nexus, phải hiểu snapshot consistency và có plan validate/reconcile sau restore.

### 7.2. Ví dụ pg_dump

PostgreSQL `pg_dump` có thể tạo custom-format backup trong khi database vẫn nhận read/write:

```bash
pg_dump \
  -h <database-host> \
  -U <backup-user> \
  -d <database-name> \
  -Fc \
  -f <backup-file.dump>
```

Ví dụ cần sửa placeholder theo môi trường. Custom format đã nén; Sonatype lưu ý không gzip/unzip file này. Bảo vệ `PGPASSWORD`/credential bằng secret manager hoặc `.pgpass` có permission chặt; tránh gõ password trong command line.

### 7.3. Ví dụ pg_basebackup

Với physical backup và WAL, có thể dùng `pg_basebackup` theo PostgreSQL version/replication design:

```bash
pg_basebackup \
  -h <database-host> \
  -U <backup-user> \
  -D <empty-backup-directory> \
  -P -v -Xs -R
```

Flags, replication role, WAL mode và recovery configuration phụ thuộc PostgreSQL version. Dùng tài liệu PostgreSQL hiện hành và DBA runbook; đây không phải lệnh phổ quát cho mọi managed service.

### 7.4. Point-in-time recovery

Nếu RPO yêu cầu nhỏ, cấu hình base backup cùng WAL archiving/PITR theo PostgreSQL/provider documentation. Chọn recovery timestamp sao cho blob store backup/replication có trạng thái tương ứng.

Không restore database tới một thời điểm mới hơn blob store mà không đánh giá binary availability; cũng không chọn blob snapshot quá cũ mà thiếu artifact được DB tham chiếu.

### 7.5. Restore PostgreSQL

Quy trình tổng quát:

1. Provision PostgreSQL version/parameter/network phù hợp.
2. Restore database từ backup/PITR point đã chọn.
3. Restore corresponding blob stores.
4. Restore required Nexus file-system data/config/keys/node ID.
5. Giữ Nexus chưa phục vụ traffic trong khi kiểm tra.
6. Khởi động Nexus theo recovery runbook.
7. Xác minh database, repository list, blob access và logs.
8. Nếu không đồng bộ, dùng Recovery Mode/Data Repair Tasks theo hướng dẫn.

Thứ tự cụ thể cần theo PostgreSQL backup method và topology; không dùng lệnh `pg_restore` cho base backup physical hoặc ngược lại.

## 8. Backup với embedded H2

### 8.1. Backup offline

Sonatype khuyến nghị định kỳ offline backup H2 khi Nexus đã dừng vì sao chép database files trong lúc chúng đang thay đổi có thể tạo bản backup không nhất quán.

Quy trình:

1. Dừng Nexus và xác nhận process đã dừng hoàn toàn.
2. Backup toàn bộ `$data-dir/db`.
3. Backup custom configuration và corresponding blob stores.
4. Backup node ID, required keys/secrets và file-system data.
5. Lưu các phần trong một backup set có timestamp/recovery ID.
6. Khởi động Nexus sau khi copy hoàn tất.

Không chỉ copy riêng `nexus.mv.db` nếu database directory có các file đi kèm cần thiết cho cùng snapshot.

### 8.2. Admin - Backup H2 Database task

Nexus cung cấp task `Admin - Backup H2 Database` cho H2 deployments:

- Cấu hình Location là relative path nơi task lưu backup;
- Task tạo ZIP chứa H2 database export (ví dụ `nexus.mv.db`);
- Database write access bị tạm đình chỉ khi task tạo backup;
- Sonatype khuyến nghị chạy trong off-hours phù hợp;
- Vẫn phải backup blob stores và required file-system data cùng thời điểm tương ứng.

Task H2 không thay thế backup blob store, node ID, secrets và custom configuration.

### 8.3. Restore H2

Với offline backup:

1. Stop Nexus.
2. Restore **toàn bộ** database files cùng thời điểm vào `$data-dir/db`.
3. Restore corresponding blob store backups.
4. Restore node ID vào `$data-dir/keystores/node/`.
5. Restore required configuration/keys.
6. Start Nexus và verify.

Với backup task ZIP:

1. Stop Nexus.
2. Extract ZIP từ backup directory đã cấu hình.
3. Thay database files trong `$data-dir/db` bằng files cùng timestamp được export.
4. Restore blob stores tương ứng lúc task chạy.
5. Restore node ID/config/keys.
6. Start và validate.

Không restore database và blob store từ các thời điểm khác nhau mà không có reconciliation plan. Không restore từng file database riêng lẻ.

## 9. Backup blob stores

### 9.1. File blob store

Với filesystem blob store:

- Xác định path từ repository/blob store configuration;
- Nếu dùng default relative path, có thể nằm dưới `$data-dir/blobs`;
- Snapshot/copy bằng công cụ filesystem/storage có consistency guarantees;
- Ghi filesystem, mount, owner, ACL, capacity và snapshot ID;
- Nếu backup `$data-dir` và blobs riêng, exclude `$data-dir/blobs` khỏi bản backup data dir để không tạo duplicate;
- Restore đúng path/permissions trước khi Nexus start.

### 9.2. Network/shared storage

Với NFS/shared storage:

- Xác minh snapshot semantics và write quiescence;
- Kiểm tra mount options, ownership, UID/GID và network path;
- Ghi storage export/path và capacity/latency;
- Không mount read-write cùng blob store đồng thời cho nhiều deployment ngoài supported HA topology;
- Restore từ snapshot đúng với database recovery point.

### 9.3. S3/object storage

Với S3 blob store:

- Dùng backup/replication capability của cloud provider;
- S3 replication có thể hỗ trợ backup/DR;
- Sonatype nêu cả source và destination buckets phải bật versioning để dùng S3 replication;
- Bảo vệ IAM role/policy và bucket access;
- Ghi region, account, bucket, prefix, versioning và replication lag;
- Xác minh object count/permissions sau restore.

Với provider khác, dùng tài liệu chính thức và kiểm tra consistency/immutability/versioning. Không tự đồng bộ object bằng tool không hiểu semantics của version/delete markers.

### 9.4. Tránh sửa blob trực tiếp

Nexus đổi tên/obfuscate blob path và lưu metadata trong database/metadata files. Không:

- Rename blob files;
- Xóa file để reclaim disk;
- Sửa nội dung metadata file;
- Copy một phần ngẫu nhiên giữa hai blob stores;
- Đưa blob store của instance khác vào production mà không qua recovery/reconciliation plan.

Dùng Nexus cleanup, repair và storage administration tasks được tài liệu hóa.

## 10. Backup data directory, application và configuration

### 10.1. Data directory

Backup các phần cần giữ trong `$data-dir`, gồm `etc`, node keystore, H2 `db` nếu dùng và các required files khác. Nếu blob store được backup riêng, exclude `blobs` để tránh copy hai lần.

### 10.2. Application directory

`$install-dir` chứa application, Java libraries và config cơ bản; nó thường được thay thế khi upgrade. Ghi lại exact Nexus version, package/image digest, JVM options và custom modifications cần tái tạo.

Ưu tiên configuration-as-code/override files được Sonatype khuyến nghị hơn là chỉnh trực tiếp file trong installation directory rồi quên backup.

### 10.3. Runtime/deployment configuration

Giữ bản cấu hình:

- Docker Compose/Kubernetes Helm values/manifests;
- systemd/Windows service definition;
- Nexus environment variables/JVM arguments;
- Reverse proxy/load balancer config;
- Firewall/DNS/TLS certificate references;
- PostgreSQL connection settings;
- Blob store mount/endpoint và IAM configuration;
- Monitoring/logging and backup scheduler.

Review backup archive để tránh ghi credential plaintext. Dùng encrypted archive hoặc lưu secret reference và restore secret từ Vault/secret manager.

## 11. Restore test và kiểm chứng dữ liệu

### 11.1. Restore vào môi trường cô lập

Không thử restore đè production để kiểm tra backup. Dựng isolated recovery environment với:

- Network không nhận developer/CI traffic;
- Hostname private/test;
- Credentials test và disable outbound publish nếu cần;
- Storage clone/snapshot;
- Không trùng identity/registration với production theo cách gây xung đột;
- Nexus version/edition đúng với backup hoặc đường upgrade/restore được hỗ trợ.

### 11.2. Kiểm tra sau khi start

| Lớp | Kiểm tra |
| --- | --- |
| Runtime | Startup hoàn tất, không có DB/blob/encryption errors |
| Identity | Node ID đúng, encryption secrets được đọc |
| Database | Repository/component metadata và configuration truy vấn được |
| Blob store | Từng blob store online, path/permissions đúng |
| Repository | Hosted/proxy/group được liệt kê đúng |
| Security | Users/roles/realms và service identities hoạt động |
| Integration | LDAP/SSO, outbound proxy, IQ, certificates theo kế hoạch |
| Artifact read | Tải Maven/npm/Docker test component thành công |
| Artifact write | Publish vào repository test nếu test plan cho phép |
| Jobs | Scheduled tasks và cleanup/backup tasks đúng trạng thái |
| Metrics | Storage metrics/node reports hoạt động |

Không mở traffic production trước khi restore validation và owner approval hoàn tất.

### 11.3. Kiểm chứng integrity

- So component/asset inventory với backup manifest;
- Kiểm tra checksum của backup files và artifact test;
- So repository count với baseline hợp lý;
- Verify readback bằng consumer identity;
- Kiểm tra sample artifact ở nhiều blob stores/formats;
- Đối chiếu node ID và storage metrics;
- Đảm bảo không có credentials giải mã lỗi hoặc realm disabled ngoài dự kiến.

### 11.4. Recovery report

Lưu:

- Backup ID/recovery point;
- Nexus version, DB version, storage topology;
- RPO/RTO đạt thực tế;
- Restore start/end timestamp;
- Database/blob/config/node ID evidence;
- Component sample/digest results;
- Data repair tasks đã chạy (nếu có);
- Known data gaps và remediation;
- Approver và người thực hiện.

## 12. Data Repair và reconciliation sau restore

### 12.1. Khi nào cần?

Database và blob storage có thể lệch nhau khi:

- Backup DB và blob store khác thời điểm;
- Failover sang region/site khác;
- Restore database cũ hơn blob storage;
- Restore blob storage cũ hơn database;
- Artifact được publish trong lúc snapshot không đồng bộ.

### 12.2. Data Repair Tasks

Sonatype đổi tên các task tại Nexus Repository 3.84.0:

| Tên cũ | Tên mới từ 3.84.0 |
| --- | --- |
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |
| Reconcile Component Database From Blob Store | Được thay thế cho các recovery scenarios bởi quy trình data repair mới |

Data Repair Plan so sánh ba data sources:

1. Database row;
2. Blob metadata file;
3. Artifact binary.

Task có thể tạo plan theo khoảng thời gian, blob stores và repositories ưu tiên. Chỉ execute sau khi review plan và backup hiện trạng.

### 12.3. Quy trình repair

1. Giữ Nexus ở chế độ cô lập/maintenance theo recovery plan.
2. Kiểm tra database và blob storage đã restore từ đâu.
3. Xác định time range nghi thiếu hoặc có lệch.
4. Tạo Data Repair Plan trên đúng blob stores/repositories.
5. Review report: missing DB rows, metadata, binary hoặc orphaned records.
6. Backup trạng thái hiện tại trước khi thực hiện corrective action.
7. Chỉ Execute Plan theo hướng dẫn và khi có approval.
8. Chạy verification lại và đối chiếu artifact inventory.
9. Liên hệ Sonatype Support nếu database corruption hoặc plan có tác động không rõ.

Không chạy repair task không hiểu trên production hoặc dùng trực tiếp SQL/blob manipulation để sửa consistency.

## 13. Disaster recovery và failover

### 13.1. Same-site restore

Đây là pattern cơ bản: backup đầy đủ instance để phục hồi tại cùng site khi data loss/corruption. Cần storage đủ lớn, RPO rõ, restore test và runbook. Sau khi same-site restore ổn định, mới mở rộng sang DR phức tạp hơn.

### 13.2. Cross-region recovery

DR site cần:

- PostgreSQL backup/PITR/replication phù hợp;
- Blob store replication/snapshot có versioning;
- Required data/config/secrets và node ID theo topology;
- Network/DNS/TLS/identity/proxy setup;
- Nexus image/package đúng version;
- Capacity, security và monitoring tương đương;
- Runbook failover/cutback được thử.

Database failover và blob storage failover cần được phối hợp. Hai phần ở region khác nhau hoặc replication lag khác nhau có thể tạo inconsistency.

### 13.3. HA không thay thế backup

HA giúp tiếp tục phục vụ khi một node hỏng nhưng không bảo vệ khỏi:

- Xóa nhầm component;
- Malicious/compromised credential;
- Database corruption được replicate;
- Blob corruption/deletion được replicate;
- Region/site outage;
- Lỗi cấu hình hoặc upgrade.

Cần backup độc lập và restore test ngay cả khi đang dùng HA.

### 13.4. Failover/cutback

1. Declare incident và freeze writes nếu cần.
2. Chọn recovery point được phê duyệt.
3. Restore/promote database theo PostgreSQL/provider procedure.
4. Attach/restore corresponding blob stores.
5. Mount data/config/secrets/node ID đúng vị trí.
6. Start Nexus cô lập và validate.
7. Thực hiện repair/reconcile nếu required.
8. Smoke test Maven/npm/Docker clients.
9. Chuyển DNS/load balancer và mở traffic.
10. Theo dõi lỗi, request latency, upload/download và storage.
11. Sau khi site chính hồi phục, lập kế hoạch cutback; không đảo chiều replication mù.

## 14. Bảo mật bản backup

Backup chứa artifact độc quyền, metadata nội bộ, user/role configuration và có thể chứa secrets. Cần:

- Encryption at rest và TLS khi truyền;
- Separate backup identity với quyền tối thiểu;
- MFA/approval cho delete/restore;
- Immutable retention/object lock khi phù hợp;
- Access logs và alert cho download/delete;
- Key management tách khỏi archive;
- Không gửi backup qua email/chat hoặc public share;
- Mask secrets trong log và recovery report;
- Retention/deletion theo legal/compliance;
- Thử restore từ backup đã mã hóa để xác minh key khả dụng.

Backup encryption key mất hoặc key bị xóa có thể khiến backup không dùng được; bảo vệ key recovery process là một phần của DR.

## 15. Bài thực hành: backup và restore một Nexus instance

### Điều kiện lab

- Nexus Repository self-hosted lab;
- Một Maven hosted, proxy và group;
- Một số artifact test với version/digest đã ghi;
- Database H2 hoặc PostgreSQL;
- File/blob store hoặc object store lab;
- Backup destination riêng;
- Secrets/node ID/config inventory;
- Host recovery cô lập và có quyền restore.

Không chạy restore/repair/compact trên production trong bài thực hành.

### Bước A — Chụp inventory

1. Ghi Nexus version/build, DB type và deployment model.
2. Xác định `$install-dir`, `$data-dir` và blob store paths.
3. Lưu repository/component inventory.
4. Export cấu hình qua UI/config API nếu bản hỗ trợ.
5. Ghi node ID file inventory.
6. Ghi encryption key ID/secrets reference và certificate references.

### Bước B — Tạo backup set

**Nếu PostgreSQL:**

1. Chọn recovery point.
2. Dùng `pg_dump`, `pg_basebackup`/WAL hoặc provider backup theo DBA runbook.
3. Snapshot blob stores cùng thời điểm tương ứng.
4. Backup `$data-dir/etc`, keystores/node, custom config và required files.
5. Lưu Nexus image/package version và external config references.

**Nếu H2:**

1. Chọn offline backup hoặc `Admin - Backup H2 Database` task.
2. Nếu offline, stop Nexus rồi copy toàn bộ `$data-dir/db`.
3. Nếu task, schedule off-hours vì write access tạm suspend.
4. Backup corresponding blob stores, node ID, keys và config.
5. Lưu mọi file thuộc cùng timestamp/recovery set.

### Bước C — Kiểm tra backup

1. Tính checksum cho backup files.
2. Xác nhận kích thước và object count.
3. Xác nhận destination tách failure domain.
4. Xác nhận key/secrets có thể truy cập bằng recovery identity.
5. Đọc backup manifest và xác định exact restore sequence.

### Bước D — Restore isolated environment

1. Provision host/container và database tương thích.
2. Restore PostgreSQL hoặc H2 database.
3. Restore corresponding blob store data.
4. Restore required data directory/config.
5. Restore custom encryption secrets/key material.
6. Restore node ID vào `$data-dir/keystores/node/` trước khi start.
7. Giữ service không nhận traffic production rồi start Nexus.

### Bước E — Validate

1. Kiểm tra startup logs và DB connectivity.
2. Kiểm tra repository list/config/security.
3. Tải artifact mẫu từ Maven/npm/Docker repository.
4. So checksum/digest với baseline.
5. Kiểm tra node ID và storage metrics.
6. Nếu DB/blob mismatch, tạo Data Repair Plan và review trước khi execute.
7. Đo thời gian phục hồi và xác định RPO/RTO thực tế.

### Bước F — Báo cáo và dọn lab

1. Ghi pass/fail từng thành phần.
2. Liệt kê data gaps và repair actions.
3. Cập nhật backup frequency nếu RPO chưa đạt.
4. Cập nhật restore runbook nếu RTO chưa đạt.
5. Xóa lab/backup test theo retention policy sau khi có approval.

### Phiếu nghiệm thu

| Hạng mục | Kết quả | Evidence |
| --- | --- | --- |
| Database backup | PASS/FAIL | Backup ID/checksum |
| Blob store backup | PASS/FAIL | Snapshot/object version |
| File-system/config backup | PASS/FAIL | Archive/manifest |
| Encryption secrets | PASS/FAIL | Key ID/secret reference |
| Node ID | PASS/FAIL | File inventory/restore path |
| Restore database | PASS/FAIL | DB logs |
| Restore blob store | PASS/FAIL | Storage verification |
| Nexus startup | PASS/FAIL | Startup/health logs |
| Artifact readback | PASS/FAIL | Coordinate/digest |
| Data repair | PASS/FAIL/NOT NEEDED | Plan/report |
| RPO/RTO | PASS/FAIL | Actual timestamps |

**Tiêu chí đạt:** database, corresponding blob stores, configuration/secrets và node ID được phục hồi; Nexus khởi động ổn định; artifacts sample đọc lại đúng digest; mọi inconsistency được giải quyết bằng quy trình hỗ trợ; RPO/RTO thực tế được ghi nhận.

## 16. Checklist backup/restore production

- [ ] Nexus version, DB type, deployment và storage topology được ghi.
- [ ] RPO/RTO được owner phê duyệt.
- [ ] Database backup method đúng H2/PostgreSQL.
- [ ] Database và blob store recovery points tương ứng.
- [ ] File blob stores/object storage được backup riêng theo topology.
- [ ] `$data-dir/etc` và required file-system data được bảo toàn.
- [ ] `$data-dir/keystores/node/` được backup và restore đúng vị trí.
- [ ] Encryption secrets/custom keys được bảo vệ độc lập.
- [ ] `$install-dir`/Nexus image version được ghi để tái tạo.
- [ ] External proxy/TLS/LDAP/SSO/SMTP/IQ/network config có restore procedure.
- [ ] Backup destination khác failure domain và có encryption/immutability.
- [ ] Backup files có checksum/manifest và retention.
- [ ] Restore test định kỳ được thực hiện trên môi trường cô lập.
- [ ] Startup, repository, component, asset và checksum được verify.
- [ ] Data Repair Tasks được dùng đúng version nếu cần.
- [ ] PostgreSQL/H2 và blob store procedures không bị trộn lẫn.
- [ ] Recovery runbook phân công owner, approver và on-call.
- [ ] HA/DR failover/cutback được thử riêng; HA không thay backup.
- [ ] Backup restore key material đã được kiểm chứng.
- [ ] Bản backup không lộ ra public storage hoặc log.

## 17. Tài liệu tham khảo

Đối chiếu tài liệu Sonatype theo phiên bản và topology thực tế:

1. [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): tổng quan database, blob store, file-system data và recovery patterns.
2. [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): danh sách data cần giữ, blob stores, node ID và timing.
3. [Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): PostgreSQL-native/provider backup, consistency và restore.
4. [Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline backup và Admin - Backup H2 Database task.
5. [Directories](https://help.sonatype.com/en/directories.html): `$install-dir`, `$data-dir`, `db`, `etc`, `blobs`, `keystores` và log paths.
6. [Storage Guide](https://help.sonatype.com/en/storage-guide.html): blob stores và quan hệ repository/storage.
7. [Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): reconcile DB row, metadata file và binary; task names từ 3.84.0.
8. [Re-encryption in Nexus Repository](https://help.sonatype.com/en/re-encryption-in-nexus-repository.html): custom encryption keys, secrets file và HA.
9. [Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): backup, HA, DR và restore testing.
10. [Nexus Repository Database Options](https://help.sonatype.com/en/database-options.html): H2, PostgreSQL và legacy database considerations.

## 18. Tổng kết

Backup Nexus Repository phải bảo toàn database, corresponding blob stores, file-system configuration, encryption keys/secrets và node ID. Database giữ metadata/pointers còn blob store giữ binary; hai phần backup ở recovery points không tương ứng có thể dẫn đến component mất file hoặc blob không được index. Với PostgreSQL, dùng native/provider backup và phối hợp blob snapshots; nếu cần consistency mạnh nhất, dừng Nexus vì không có global read-only mode. Với H2, ưu tiên offline backup hoặc task được hỗ trợ và nhớ write access bị tạm suspend khi task chạy.

Khi restore, đưa database, blob stores, configuration/secrets và node ID về đúng vị trí trước khi phục vụ traffic. Nếu dữ liệu lệch nhau, dùng Data Repair Plan/Execute Plan đúng phiên bản và review trước khi sửa. RPO/RTO chỉ có ý nghĩa khi restore test chứng minh được: Nexus khởi động, repositories hoạt động, artifact tải lại đúng checksum và key material đọc được. HA/replication hỗ trợ availability nhưng không thay thế backup độc lập, immutable và được thử phục hồi.
