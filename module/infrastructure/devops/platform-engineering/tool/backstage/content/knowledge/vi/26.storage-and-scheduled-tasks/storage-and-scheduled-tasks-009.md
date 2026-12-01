# Sao lưu và thử phục hồi cơ sở dữ liệu hoặc nơi lưu tài liệu

## Mục tiêu học tập

Sau bài học thuộc chương **Lưu trữ và lịch tác vụ**, bạn có thể:

1. Xác định các nhóm dữ liệu Backstage cần sao lưu và nơi lưu trữ chính thức của từng nhóm.
2. Phân biệt backup logical và physical cho PostgreSQL.
3. Thiết kế backup cho các logical database riêng theo plugin của Backstage.
4. Chọn `pg_dump`, `pg_restore`, `pg_basebackup` và WAL archiving theo mục tiêu khôi phục.
5. Sao lưu TechDocs source và static site đã publish vào local filesystem, S3, GCS hoặc Azure Blob Storage.
6. Dùng versioning, soft delete, retention, replication và immutable storage để bảo vệ tài liệu.
7. Lập quy trình restore cho một database, một site TechDocs hoặc toàn bộ portal.
8. Đo RPO/RTO, kiểm tra tính toàn vẹn và tổ chức restore drill định kỳ.

Trong mô-đun **DEVOPS_BACKSTAGE**, Software Catalog, Scaffolder, Search, Auth và các backend plugin có thể lưu dữ liệu trong PostgreSQL; TechDocs tạo static site và publish tới nơi lưu trữ được cấu hình. Một chiến lược backup cần bảo vệ cả dữ liệu có thể dựng lại và dữ liệu không thể tái tạo dễ dàng, đồng thời phải chứng minh rằng bản backup có thể khôi phục được.

## 1. Xác định dữ liệu nào cần sao lưu

Backstage không lưu toàn bộ trạng thái portal trong một file hoặc một database duy nhất. Các plugin có logical database riêng, trong khi tài liệu TechDocs được lưu ở publisher storage. Source code và `catalog-info.yaml` thường nằm trong hệ thống SCM.

| Nhóm dữ liệu | Nơi lưu thường gặp | Có thể dựng lại không? | Chiến lược bảo vệ |
| --- | --- | --- | --- |
| Catalog database | PostgreSQL logical database theo plugin | Có thể ingest lại một phần từ source, nhưng trạng thái và quan hệ có thể cần thời gian tái tạo | Database backup và WAL/PITR |
| Scaffolder database | PostgreSQL logical database | Task history/log có thể không tái tạo được | Backup database theo retention phù hợp |
| Auth database | PostgreSQL logical database | Phụ thuộc provider và dữ liệu lưu trong plugin | Backup database, bảo vệ credentials và khóa mã hóa riêng |
| Search database | PostgreSQL logical database hoặc engine khác | Thường có thể rebuild từ collators, nhưng có thể mất thời gian và trạng thái index | Backup nếu cần RTO thấp; ghi nhận cấu hình rebuild |
| Database của custom plugins | PostgreSQL logical database | Phụ thuộc nghiệp vụ plugin | Backup theo phân loại dữ liệu |
| TechDocs source | GitHub, GitLab, Bitbucket hoặc SCM khác | Có thể phục hồi từ SCM nếu repo được bảo vệ | Backup SCM và branch/tag lịch sử |
| TechDocs generated sites | Local filesystem, S3, GCS, Azure Blob Storage | Có thể build lại nếu source, toolchain và pipeline còn nguyên | Object versioning/backup hoặc tái tạo từ source |
| App config và plugin configuration | GitOps repository, secret manager | Có thể tái triển khai nếu quản lý phiên bản tốt | Backup repo, cấu hình triển khai và secret manager |
| Backup metadata/runbook | Backup catalog, monitoring, repository vận hành | Không nên phụ thuộc duy nhất vào portal đang gặp sự cố | Lưu độc lập và giới hạn quyền sửa |

Backstage Database Service cấp database theo phạm vi plugin; mặc định SQLite in-memory sẽ mất dữ liệu khi backend restart, nên không phù hợp với dữ liệu production. PostgreSQL là lựa chọn production được ưu tiên trong tài liệu kiến trúc Backstage. Xem [Database Service](https://backstage.io/docs/backend-system/core-services/database/) và [Architecture Overview](https://backstage.io/docs/overview/architecture-overview/).

### Phân biệt dữ liệu gốc và dữ liệu dẫn xuất

Một số dữ liệu trong Backstage là bản sao hoặc chỉ mục có thể dựng lại:

- Catalog entities được ingest từ `catalog-info.yaml`, SCM providers và entity providers.
- Search documents được tạo bởi collators từ Catalog, TechDocs và nguồn khác.
- TechDocs generated site được tạo từ Markdown source và MkDocs toolchain.

Khả năng dựng lại không có nghĩa là không cần backup. Rebuild có thể mất nhiều giờ, phụ thuộc source system, rate limit, plugin version và pipeline. Hãy đặt RPO/RTO cho từng nhóm dữ liệu thay vì mặc định tất cả đều có thể tái tạo tức thì.

## 2. Đặt mục tiêu RPO và RTO

Trước khi chọn công cụ, xác định mức mất dữ liệu và thời gian gián đoạn mà tổ chức chấp nhận.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, thường đo bằng thời gian giữa điểm khôi phục và thời điểm sự cố.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ về trạng thái sử dụng được.

Ví dụ mục tiêu minh họa:

| Dữ liệu | RPO mục tiêu | RTO mục tiêu | Lý do |
| --- | --- | --- | --- |
| Scaffolder task history | 24 giờ | 4 giờ | Lịch sử tác vụ hữu ích cho audit và điều tra |
| Custom plugin release records | 15 phút | 2 giờ | Trạng thái release ảnh hưởng vận hành |
| Catalog database | 1 giờ | 2 giờ | Entity có thể ingest lại nhưng portal cần sẵn sàng nhanh |
| Search index | 24 giờ | 4 giờ | Có thể rebuild từ collators nếu cần |
| TechDocs published site | 24 giờ | 4 giờ | Có thể publish lại từ source khi pipeline còn hoạt động |
| App config và runbook | Theo mỗi lần thay đổi | 1 giờ | Cần thiết để dựng lại backend và quyền truy cập |

Đây chỉ là ví dụ. Nhóm Platform cần thống nhất RPO/RTO với chủ sở hữu nghiệp vụ, đo thời gian restore thực tế và điều chỉnh lịch backup tương ứng.

## 3. Chọn phương pháp backup PostgreSQL

PostgreSQL có hai nhóm phương pháp chính:

| Phương pháp | Công cụ/khả năng | Phạm vi | Phù hợp khi |
| --- | --- | --- | --- |
| Logical backup | `pg_dump`, `pg_dumpall`, `pg_restore` | Database, schema, table hoặc object logic | Cần restore chọn lọc, di chuyển dữ liệu hoặc backup từng plugin database |
| Physical backup | `pg_basebackup`, snapshot nhất quán của storage/database service | Toàn bộ PostgreSQL cluster/data directory | Database lớn, restore nhanh, standby hoặc PITR |
| Continuous archiving | Base backup kết hợp WAL archive | Khôi phục cluster tới thời điểm cụ thể | RPO thấp, cần phục hồi trước một thao tác xóa hoặc lỗi dữ liệu |
| Managed database backup | Snapshot/PITR do cloud database service quản lý | Theo khả năng của nhà cung cấp | Muốn giảm vận hành backup engine, vẫn cần thử restore |

### Logical backup bằng pg_dump

`pg_dump` xuất một database tại một thời điểm nhất quán trong khi các phiên khác vẫn có thể đọc/ghi. Công cụ này chỉ dump một database; các global objects như role và tablespace cần được xử lý riêng bằng `pg_dumpall` hoặc quy trình provisioning. Archive format `custom` (`-Fc`) và `directory` (`-Fd`) hỗ trợ chọn object khi restore; `directory` hỗ trợ parallel dump. Xem [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html).

Ví dụ dump database của Catalog:

```bash
pg_dump \
  --format=custom \
  --file=/backup/backstage_plugin_catalog_2026-11-30.dump \
  --dbname="${CATALOG_DATABASE_URL}"
```

Ví dụ dump database của Release plugin:

```bash
pg_dump \
  --format=custom \
  --file=/backup/backstage_plugin_release_2026-11-30.dump \
  --dbname="${RELEASE_DATABASE_URL}"
```

Dump custom format có thể được xem cấu trúc bằng `pg_restore --list` và restore bằng `pg_restore`. Không ghi mật khẩu trực tiếp vào command line hoặc file script được commit; dùng secret injection, `.pgpass` được bảo vệ hoặc cơ chế credential của môi trường.

Nếu cần dump các role/global objects:

```bash
pg_dumpall --globals-only --file=/backup/postgres_globals.sql
```

Global dump có thể chứa role definitions và thông tin nhạy cảm. Mã hóa file, giới hạn quyền đọc và không lưu chung với artifact công khai.

### Restore logical backup

Restore vào database mới giúp xác minh backup mà không ghi đè dữ liệu production:

```bash
createdb backstage_plugin_catalog_restore_test

pg_restore \
  --exit-on-error \
  --dbname=backstage_plugin_catalog_restore_test \
  /backup/backstage_plugin_catalog_2026-11-30.dump

psql \
  --dbname=backstage_plugin_catalog_restore_test \
  --command="SELECT COUNT(*) FROM entities;"
```

Tên bảng trong ví dụ phụ thuộc plugin/version và schema thực tế; dùng truy vấn kiểm tra phù hợp với database đang backup. Với database khác, thay `entities` bằng bảng/đối tượng nghiệp vụ tương ứng.

Một số lưu ý:

- `pg_restore` cần database đích đã tồn tại, trừ khi dùng tùy chọn `--create` với quyền phù hợp.
- Có thể dùng `--jobs` để restore song song đối với archive format hỗ trợ.
- `--clean` có thể xóa object đích trước khi tạo lại; chỉ dùng trong database test hoặc sau khi xác nhận phạm vi ghi đè.
- Kiểm tra warnings và exit code; file dump tồn tại không có nghĩa dump hoàn tất.
- Dump từ nguồn không đáng tin cậy có thể chứa SQL thực thi khi restore; chỉ restore artifact từ nguồn được kiểm soát.

### Logical backup không thay thế PITR

`pg_dump` là snapshot logic của một database tại thời điểm dump. Nếu cần khôi phục tới 10:42:15 trước khi một lệnh xóa chạy lúc 10:45, cần một phương pháp PITR dựa trên base backup và WAL archive hoặc tính năng PITR của managed database.

## 4. Physical backup và Point-in-Time Recovery

Physical backup sao lưu data directory của PostgreSQL cùng các tablespace. `pg_basebackup` tạo base backup từ server đang chạy và có thể stream WAL trong lúc backup. Với `-X stream`, công cụ mở thêm kết nối replication để thu WAL song song; hãy tính số replication connections và dung lượng archive. Xem [pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html).

Ví dụ base backup có WAL:

```bash
pg_basebackup \
  --host="${PGHOST}" \
  --username="${PGUSER}" \
  --pgdata=/backup/base/2026-11-30 \
  --format=plain \
  --wal-method=stream \
  --progress
```

Ví dụ là lệnh vận hành trên máy có PostgreSQL client và quyền replication phù hợp. Với production, nên dùng script/backup tooling được kiểm soát, lưu log, xác minh manifest/checksum và đẩy backup ra vùng lưu trữ độc lập.

### WAL archiving

WAL (Write-Ahead Log) ghi lại thay đổi cần thiết để PostgreSQL phục hồi dữ liệu. Kết hợp một base backup hợp lệ với chuỗi WAL liên tục, PostgreSQL có thể replay thay đổi đến một thời điểm khôi phục.

Các thiết lập thường gặp trong `postgresql.conf`:

```ini
wal_level = replica
archive_mode = on
archive_command = 'test ! -f /secure-wal-archive/%f && cp %p /secure-wal-archive/%f'
```

Đây là ví dụ đơn giản trên một máy Unix. Production nên dùng archive script hoặc công cụ backup phù hợp để upload WAL tới storage riêng, xác minh checksum và cảnh báo khi archive bị trễ. `archive_command` chỉ được xem là thành công khi trả exit code 0; nếu thất bại PostgreSQL sẽ thử lại. WAL archive chứa gần như mọi thay đổi database, vì vậy phải được bảo vệ như dữ liệu production.

### PITR tới một thời điểm

Khi restore base backup, PostgreSQL replay WAL cho đến recovery target đã cấu hình. Ví dụ cấu hình minh họa trong `postgresql.conf` của instance phục hồi:

```ini
restore_command = 'cp /secure-wal-archive/%f %p'
recovery_target_time = '2026-11-30 10:42:15+07'
recovery_target_action = 'promote'
```

Với PostgreSQL 12 trở lên, tạo file `recovery.signal` trong data directory của instance phục hồi để yêu cầu server chạy archive recovery. Ví dụ trên chỉ minh họa cấu hình; cần chuẩn bị `restore_command` trỏ tới WAL archive đầy đủ, đặt đúng `recovery.signal`, xác nhận `recovery_target_time` theo timezone mong muốn và khởi động instance từ base backup đã khôi phục. Không thêm `standby.signal` cho quy trình PITR độc lập.

Tùy chọn `--write-recovery-conf` của `pg_basebackup` tạo cấu hình để chạy standby/streaming replication. Nó không phải bước kích hoạt PITR tới một thời điểm; chỉ dùng khi mục tiêu là dựng standby theo hướng dẫn replication.

Tùy phiên bản PostgreSQL, các tham số recovery được đặt trong cấu hình phục hồi và instance phải khởi động ở chế độ recovery theo quy trình của phiên bản đó. Không chép nguyên cấu hình này vào primary production đang chạy. Tham khảo [Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html).

PITR hữu ích khi:

- Một migration làm hỏng dữ liệu sau thời điểm backup.
- Người vận hành vô tình xóa hoặc cập nhật nhầm records.
- Một plugin ghi dữ liệu sai hàng loạt.
- Cần dựng một môi trường điều tra tại thời điểm trước sự cố.

Nếu WAL archive thiếu một segment bắt buộc hoặc bị hỏng, quá trình recovery có thể dừng trước target. Cần giám sát khoảng trống WAL, archive lag và khả năng đọc các segment.

## 5. Backup nhiều logical database theo plugin

Backstage mặc định có logical database riêng theo `pluginId`, ví dụ `backstage_plugin_catalog`, `backstage_plugin_search` và `backstage_plugin_scaffolder`. Chúng có thể cùng nằm trên một PostgreSQL cluster, nhưng schema và migration thuộc từng plugin. Xem [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/).

Khi backup theo từng database:

1. Lập danh sách `pluginId`, tên database thực tế và owner.
2. Ghi lại PostgreSQL major version, extensions, roles và tablespaces cần thiết.
3. Backup từng database theo lịch của nhóm dữ liệu.
4. Backup globals/roles và cấu hình kết nối riêng.
5. Lưu manifest gồm tên database, timestamp, phiên bản, kích thước, checksum và kết quả.
6. Restore các database liên quan về một mốc thời gian nhất quán khi cần phục hồi toàn portal.

### Tính nhất quán giữa nhiều database

Mỗi lần chạy `pg_dump` trên một database là một snapshot nhất quán của database đó. Nếu dump `catalog` lúc 01:00 và `release` lúc 01:20, hai file có thể phản ánh hai thời điểm khác nhau. Với kiến trúc Backstage đúng ranh giới plugin, database plugin không nên phụ thuộc trực tiếp vào schema database khác; tuy nhiên, dữ liệu tham chiếu giữa các plugin vẫn có thể tạm thời không khớp sau restore.

Nếu cần phục hồi toàn bộ Backstage về một mốc chung:

- Ưu tiên physical backup/PITR cấp cluster để các database được replay theo cùng WAL timeline.
- Nếu dùng logical dump riêng lẻ, lập cửa sổ backup có kiểm soát, ghi timestamp rõ ràng và chấp nhận/giải quyết sai lệch bằng reconciliation.
- Sau restore, chạy các quy trình ingest/reconciliation của Catalog, Search và plugin liên quan.

Không coi việc restore thành công từng file dump là bằng chứng toàn bộ portal đã nhất quán.

## 6. Sao lưu TechDocs source và generated site

TechDocs có hai loại nội dung cần phân biệt:

1. **Source documentation:** Markdown, `mkdocs.yml`, hình ảnh và cấu hình docs nằm trong repository SCM.
2. **Generated documentation site:** static HTML/CSS/JS/assets do TechDocs build và publish.

TechDocs hỗ trợ publisher local filesystem, Google Cloud Storage, AWS S3 và Azure Blob Storage. Với cấu hình `builder: external`, TechDocs backend chỉ fetch site đã được CI/CD build và publish; đây là mô hình được khuyến nghị trong tài liệu TechDocs. Với `builder: local`, backend build và publish khi trang docs được mở. Xem [TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/) và [Getting Started](https://backstage.io/docs/features/techdocs/getting-started/).

```mermaid
flowchart LR
  SCM["SCM repository<br/>docs/ + mkdocs.yml"]
  CI["CI/CD<br/>TechDocs build"]
  PUB["Publisher storage<br/>Local / S3 / GCS / Azure"]
  BE["TechDocs backend"]
  FE["TechDocs frontend"]
  SCM --> CI
  CI -->|"publish static site"| PUB
  FE --> BE
  BE -->|"fetch generated files"| PUB
```

### Source trong SCM

Source docs nên được bảo vệ như source code:

- Bật branch protection và yêu cầu review cho thay đổi quan trọng.
- Bảo vệ release tag và commit history.
- Dùng SCM backup/replication hoặc mirror theo chính sách tổ chức.
- Giữ lại assets, plugin MkDocs và dependency lockfile.
- Lưu phiên bản `techdocs-container`, Python/MkDocs và pipeline build để có thể tái tạo site.

Nếu source repository còn nguyên, generated site có thể được dựng lại. Tuy nhiên, build có thể thay đổi theo phiên bản toolchain, plugin hoặc dependency. Giữ lại artifact đã publish giúp khôi phục đúng nội dung đã hiển thị tại thời điểm sự cố.

### Local publisher

Local publisher lưu site trên filesystem của TechDocs backend, mặc định dưới thư mục `static` của plugin hoặc path được cấu hình bằng `techdocs.publisher.local.publishDirectory`. Trong production nhiều backend replicas, local disk của một replica không tự động đồng bộ với replica khác. Cần persistent volume dùng chung hoặc backup/restore volume theo đúng topology.

Ví dụ cấu hình:

```yaml
techdocs:
  builder: external
  publisher:
    type: local
    local:
      publishDirectory: /var/lib/backstage/techdocs
```

Backup directory này bằng snapshot filesystem hoặc backup agent phù hợp. Khi restore, giữ quyền sở hữu file, permissions, dung lượng và mount path giống cấu hình runtime.

### AWS S3 publisher

Ví dụ cấu hình:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
      sse: aws:kms
```

Với S3:

- Bật bucket versioning để có thể khôi phục object bị ghi đè hoặc xóa nhầm.
- Dùng lifecycle policy để quản lý noncurrent versions và chi phí.
- Cân nhắc Object Lock/retention khi cần bảo vệ backup khỏi thao tác xóa hoặc ransomware.
- Dùng IAM role tối thiểu cần thiết cho TechDocs publisher; tách quyền đọc, ghi, backup và quản trị bucket.
- Có thể dùng replication sang account/region khác theo yêu cầu DR.

S3 Versioning lưu các version của object; khi xóa object, delete marker có thể trở thành version hiện tại, còn version cũ vẫn có thể phục hồi. Versioning không thay thế backup bucket/account và không tự bảo vệ trước mọi hành động xóa bucket. Xem [S3 Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html) và [S3 Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html).

### Google Cloud Storage publisher

Ví dụ cấu hình:

```yaml
techdocs:
  builder: external
  publisher:
    type: googleGcs
    googleGcs:
      bucketName: backstage-techdocs
      bucketRootPath: /docs
```

Với GCS, đánh giá soft delete, Object Versioning, retention policy/bucket lock và Object Lifecycle Management. Object Versioning giữ noncurrent versions khi object bị thay thế hoặc xóa; soft delete bảo vệ object bị xóa trong retention period. Cần có lifecycle policy để kiểm soát chi phí lưu nhiều phiên bản. Xem [Cloud Storage Object Versioning](https://cloud.google.com/storage/docs/object-versioning) và [Data Protection, Backup, and Recovery](https://cloud.google.com/storage/docs/protection-backup-recovery-overview).

### Azure Blob Storage publisher

Ví dụ cấu hình:

```yaml
techdocs:
  builder: external
  publisher:
    type: azureBlobStorage
    azureBlobStorage:
      containerName: backstage-techdocs
```

Với Azure Blob Storage, cân nhắc blob versioning, blob soft delete, container soft delete và point-in-time restore. PITR cho block blobs yêu cầu bật versioning, soft delete và change feed; có giới hạn theo loại storage account, tier và hierarchical namespace. Kiểm tra đúng giới hạn của account trước khi dựa vào PITR trong runbook. Xem [Point-in-time restore for block blobs](https://learn.microsoft.com/en-us/azure/storage/blobs/point-in-time-restore-overview) và [Soft delete for blobs](https://learn.microsoft.com/en-us/azure/storage/blobs/soft-delete-blob-overview).

## 7. Chính sách retention và bảo vệ backup

Một bản backup chỉ hữu ích khi tồn tại đủ lâu, có thể truy cập khi cần và không bị thay đổi cùng lúc với dữ liệu production.

Một chính sách minh họa:

| Loại bản backup | Lịch | Retention ví dụ | Vị trí |
| --- | --- | --- | --- |
| PostgreSQL logical dump | Mỗi ngày | 30 ngày | Backup object storage |
| PostgreSQL physical base backup | Mỗi tuần | 8 tuần | Storage tách biệt khỏi cluster |
| WAL archive | Liên tục | 14–35 ngày hoặc theo PITR target | Storage riêng, có lifecycle |
| TechDocs site snapshot | Mỗi ngày hoặc sau release | 30–90 ngày | Bucket có versioning |
| SCM mirror | Theo lịch và sau release | Theo chính sách source code | Account/region độc lập |
| App config/runbook | Mỗi lần merge | Theo retention của Git | Repository có bảo vệ branch |

Các khoảng thời gian chỉ là ví dụ để thảo luận; retention thực tế phải dựa trên RPO/RTO, quy định lưu trữ, dung lượng và chi phí.

### Bảo vệ bản backup

- Mã hóa khi truyền và khi lưu.
- Quản lý encryption key độc lập với dữ liệu backup; kiểm thử khả năng lấy lại key khi DR.
- Dùng IAM/ACL least privilege và tách quyền xóa khỏi quyền tạo backup.
- Dùng immutable retention hoặc Object Lock khi có yêu cầu chống xóa.
- Giữ ít nhất một bản sao ở account, project hoặc region khác nếu mô hình đe dọa yêu cầu.
- Giám sát backup job, WAL lag, object replication lag, dung lượng và lỗi lifecycle.
- Không đặt bản backup duy nhất trên cùng disk hoặc cùng account quản trị với dữ liệu production.
- Không ghi credentials hoặc secret vào tên file, manifest công khai hay log.

Versioning và replication có thể sao chép cả dữ liệu bị xóa hoặc mã hóa sai nếu không có retention/immutability phù hợp. Vì vậy, phải thử kịch bản xóa nhầm, overwrite và mất quyền truy cập, không chỉ kiểm tra object có xuất hiện ở vùng thứ hai.

## 8. Quy trình restore PostgreSQL

Khôi phục database production là thao tác có ảnh hưởng lớn. Thực hiện trong cửa sổ thay đổi được phê duyệt, dùng môi trường đích cô lập trước và kiểm tra backup trước khi chuyển traffic.

### Restore một logical database

1. Xác định plugin ID, database name và thời điểm backup.
2. Kiểm tra checksum, manifest và log của backup job.
3. Tạo database đích mới bằng đúng encoding, locale, owner và extension cần thiết.
4. Restore vào database mới bằng `pg_restore`.
5. Chạy kiểm tra row count, schema, index và truy vấn nghiệp vụ.
6. Chạy plugin version tương thích với schema đã restore.
7. Kiểm tra log, migration state và API.
8. Chỉ chuyển traffic sau khi owner dữ liệu xác nhận.

Không chạy `pg_restore --clean` vào database production đang có dữ liệu nếu chưa xác định chính xác object bị xóa và tác động của việc ghi đè.

### Restore toàn PostgreSQL cluster từ physical backup

1. Dừng hoặc cô lập instance đích.
2. Khôi phục base backup vào data directory mới, đảm bảo owner/permissions và tablespace mapping đúng.
3. Cung cấp đầy đủ WAL archive cùng `restore_command`.
4. Cấu hình recovery target time/timeline nếu cần PITR.
5. Khởi động instance trong recovery mode và theo dõi log cho đến khi recovery hoàn tất.
6. Xác minh database, roles, extensions, tablespaces và các plugin database.
7. Chạy kiểm tra ứng dụng trước khi mở traffic.

Luôn giữ nguyên bản backup gốc và khôi phục vào thư mục mới. Không thử recovery bằng cách ghi đè lên data directory duy nhất còn lại.

## 9. Quy trình restore TechDocs

### Khôi phục từ object version

Với S3/GCS/Azure, xác định object path và version/generation cần khôi phục. Copy/promote phiên bản đúng thành object hiện tại theo quy trình của nhà cung cấp. Kiểm tra:

- Đúng bucket/container và root path.
- Đúng entity namespace/name hoặc đường dẫn site.
- Các file `index.html`, assets, search index và metadata liên quan có cùng release.
- IAM permission cho TechDocs backend có thể đọc các object được phục hồi.
- Không trộn file từ nhiều lần publish khác nhau thành một site không nhất quán.

### Khôi phục local publisher

1. Tạm dừng publish hoặc cô lập TechDocs backend để tránh ghi đè trong lúc restore.
2. Restore snapshot/backup vào một directory staging.
3. Kiểm tra số lượng file, dung lượng, permissions và các site cần thiết.
4. Đổi mount/symlink hoặc publish directory theo quy trình triển khai đã kiểm thử.
5. Khởi động lại backend và kiểm tra trang TechDocs bằng entity mẫu.

### Rebuild từ source

Nếu generated site không có backup nhưng SCM source còn nguyên:

1. Xác định commit/tag cuối cùng đã publish thành công.
2. Checkout đúng source và `mkdocs.yml`.
3. Dùng đúng `techdocs-container`, Python/MkDocs và plugin versions đã được kiểm thử.
4. Chạy build trong CI/CD.
5. Publish vào staging prefix/bucket path.
6. Kiểm tra site và chỉ promote khi smoke test đạt.

Không build trực tiếp đè lên site đang phục vụ nếu chưa có rollback path.

## 10. Khôi phục toàn bộ Backstage portal

Một DR runbook cho toàn portal nên phục hồi theo thứ tự phụ thuộc:

1. **Hạ tầng:** PostgreSQL, object storage, network, DNS, secret manager, identity provider và key management.
2. **Cấu hình:** Backstage app config, plugin packages, backend deployment manifests và version tương ứng với backup.
3. **Database:** restore PostgreSQL cluster hoặc logical databases cùng mốc thời gian.
4. **TechDocs:** khôi phục publisher storage hoặc rebuild từ SCM source.
5. **Backend services:** khởi động backend plugin, kiểm tra database migration và external integration.
6. **Catalog:** kiểm tra entity ingestion, owner, relations và location processing.
7. **Search:** kiểm tra index; rebuild nếu index thiếu hoặc không nhất quán.
8. **Frontend:** kiểm tra Catalog page, TechDocs, Scaffolder và các plugin tích hợp.
9. **Traffic:** mở traffic dần sau khi smoke test và owner nghiệp vụ xác nhận.

Nếu restore database từ một thời điểm cũ nhưng TechDocs bucket giữ site mới hơn, portal có thể hiển thị Catalog entity cũ cùng tài liệu mới. Quyết định restore object storage về cùng mốc hay giữ site mới hơn phải dựa trên yêu cầu nhất quán nghiệp vụ.

## 11. Kiểm tra tính toàn vẹn và restore drill

Backup job thành công chỉ chứng minh công cụ đã tạo artifact. Restore drill mới chứng minh artifact có thể sử dụng.

### Kiểm tra mỗi lần backup

- Exit code của command/job.
- Backup size và thay đổi bất thường so với baseline.
- Checksum hoặc manifest verification.
- Database/plugin ID và timestamp.
- WAL archive continuity và archive lag.
- Object count, size và replication status.
- Encryption và access policy.
- Retention/lifecycle không xóa nhầm bản cần giữ.

### Kiểm tra khi restore

| Nhóm kiểm tra | Ví dụ xác nhận |
| --- | --- |
| PostgreSQL | Database mở được, migration state đúng, bảng/index tồn tại |
| Catalog | Entity count hợp lý, owner và relations có thể truy vấn |
| Scaffolder | Task history cần giữ được truy cập |
| Custom plugin | Truy vấn release/deployment theo entity reference đúng |
| TechDocs | Entity có docs mở được, assets và navigation tải đủ |
| Security | Credentials, key và quyền truy cập hoạt động đúng |
| Performance | API latency và thời gian tải docs nằm trong ngưỡng |
| RPO/RTO | Điểm dữ liệu và thời gian phục hồi đạt mục tiêu |

### Lịch restore drill

- Hàng tháng: restore một logical database vào môi trường test.
- Hàng quý: phục hồi physical backup/PITR và một site TechDocs.
- Mỗi lần đổi backup tooling hoặc encryption key: chạy test restore trước khi rollout.
- Ít nhất mỗi năm hoặc theo yêu cầu DR: diễn tập phục hồi toàn portal trên hạ tầng thay thế.

Ghi lại thời điểm bắt đầu, thời điểm sẵn sàng, điểm dữ liệu cuối cùng, lỗi gặp phải, bước thủ công và người xác nhận. Cập nhật runbook sau mỗi lần diễn tập.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `pg_dump` thành công nhưng database thiếu dữ liệu khác | Chỉ dump một database trong cluster | Kiểm tra danh sách plugin database và globals |
| `pg_restore` báo thiếu role | Chưa restore globals hoặc role chưa được tạo | Restore roles/provisioning trước database |
| Restore báo extension không tồn tại | Database đích thiếu extension/package tương ứng | Cài extension tương thích và tạo trước khi restore |
| PITR dừng trước target | Thiếu WAL segment hoặc archive command thất bại | Kiểm tra WAL continuity, archive log và timeline |
| Base backup không khởi động được | Sai data directory permissions, tablespace path hoặc WAL | Kiểm tra PostgreSQL log và manifest |
| Backup file nhỏ bất thường | Dump bị lỗi, filter sai hoặc dữ liệu nguồn thay đổi | So sánh object list, row counts và exit code |
| TechDocs site trả 404 sau restore | Sai bucket path, object prefix hoặc quyền đọc | Kiểm tra publisher config và entity TechDocs ref |
| S3/GCS/Azure có object cũ nhưng portal hiển thị mới | Khôi phục sai version/generation hoặc cache | Kiểm tra object version, publisher path và cache |
| Local TechDocs mất sau restart | Dữ liệu nằm trên ephemeral filesystem | Dùng persistent volume và backup volume |
| Site chỉ có HTML nhưng thiếu ảnh/CSS | Chỉ restore một phần object | So sánh object inventory với manifest của lần publish |
| Replication có đủ object nhưng không khôi phục được | Xóa/ghi đè đã replicate hoặc version không được giữ | Kiểm tra versioning, retention và immutable policy |
| Backup có nhưng không giải mã được | Encryption key bị mất hoặc quyền KMS sai | Kiểm tra key backup, grants và quy trình key recovery |
| Restore vượt RTO | Dữ liệu lớn, thiếu automation hoặc restore throughput thấp | Đo từng bước, tăng song song hợp lý và tối ưu runbook |

## 13. Checklist backup và DR production

- [ ] Có inventory cho tất cả plugin databases và TechDocs publishers.
- [ ] Có RPO/RTO được owner nghiệp vụ phê duyệt cho từng nhóm dữ liệu.
- [ ] PostgreSQL có logical dump hoặc physical backup phù hợp với kích thước/tải.
- [ ] Nếu cần PITR, có base backup và WAL archive liên tục.
- [ ] Có backup roles, extensions, tablespaces, config và secret recovery plan.
- [ ] Backup được mã hóa, checksum và lưu ngoài hạ tầng production.
- [ ] TechDocs source SCM được bảo vệ và có lịch sử version.
- [ ] TechDocs generated site có object versioning/backup hoặc rebuild pipeline đã kiểm thử.
- [ ] Local publisher dùng persistent storage nếu cần dữ liệu bền vững.
- [ ] Bucket/container có retention, lifecycle và quyền xóa tách biệt.
- [ ] Có bản sao khác account/project/region khi yêu cầu DR.
- [ ] Có runbook restore database, restore site và restore toàn portal.
- [ ] Restore drill định kỳ và lưu bằng chứng kết quả.
- [ ] Monitoring cảnh báo backup thất bại, WAL lag, replication lag và dung lượng.
- [ ] Có người chịu trách nhiệm xác nhận dữ liệu và quyết định mở lại traffic.

## 14. Bài thực hành

**Bối cảnh:** Backstage production dùng PostgreSQL cho Catalog, Scaffolder và custom Release plugin. TechDocs publisher dùng S3. Một thao tác migration lỗi làm mất một phần release records; cùng lúc một bản publish TechDocs ghi đè site của Component quan trọng.

**Yêu cầu:**

1. Lập inventory các database và TechDocs bucket/path.
2. Đề xuất RPO/RTO riêng cho Catalog, Scaffolder, Release và TechDocs.
3. Tạo logical backup bằng `pg_dump -Fc` cho từng database; backup globals riêng.
4. Thiết kế physical backup/WAL archiving nếu yêu cầu PITR thấp hơn lịch logical dump.
5. Bật S3 Versioning và chính sách retention phù hợp; mô tả cách phục hồi object version cũ.
6. Restore Release database vào database test và xác minh release records theo entity reference.
7. Restore TechDocs site từ object version vào staging prefix.
8. Kiểm tra Catalog entity, owner, Search result và TechDocs links sau restore.
9. Đo thời gian phục hồi và điểm dữ liệu cuối cùng; so sánh với RPO/RTO.
10. Viết runbook cho trường hợp chỉ mất một database, chỉ mất một site và mất toàn bộ portal.
11. Mô phỏng mất quyền truy cập encryption key hoặc thiếu WAL segment; ghi nhận cách phát hiện và phương án xử lý.

**Tiêu chí hoàn thành:** backup artifact có checksum/manifest; database restore được vào môi trường cô lập; TechDocs site phục hồi đúng version và đủ assets; quyền truy cập hoạt động; RPO/RTO được đo; runbook có thứ tự phụ thuộc và người xác nhận.

## 15. Câu hỏi tự kiểm tra

1. Vì sao cần phân biệt PostgreSQL logical backup và physical backup?
2. `pg_dump` backup được bao nhiêu database trong một lần chạy?
3. Khi nào cần backup global objects ngoài từng database?
4. Vì sao `pg_dump` không thay thế PITR?
5. Base backup và WAL archive phối hợp với nhau như thế nào?
6. Vì sao phải backup các plugin database theo inventory và mốc thời gian rõ ràng?
7. TechDocs source khác generated site ở điểm nào?
8. `builder: external` thay đổi trách nhiệm build/publish của TechDocs backend như thế nào?
9. S3 Versioning bảo vệ được trường hợp nào và không thay thế loại bảo vệ nào?
10. Vì sao restore drill quan trọng hơn chỉ kiểm tra backup job exit code?

**Gợi ý:** logical backup lưu object database và có thể restore chọn lọc; physical backup lưu cluster/data files; `pg_dump` chỉ một database; roles/tablespaces là global objects; PITR cần base backup và WAL; mỗi plugin có logical database riêng; TechDocs source ở SCM, generated site ở publisher; external builder dùng CI/CD build/publish; S3 Versioning giữ object versions nhưng không thay thế backup bucket/account; restore drill chứng minh artifact dùng được và đo RTO/RPO thực tế.

## Tài liệu tham khảo

- [Backstage – Database Service](https://backstage.io/docs/backend-system/core-services/database/) — database scope theo plugin, Knex client và migration.
- [Backstage – Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/) — database mặc định và cấu hình riêng theo plugin.
- [Backstage – TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/) — builder và publisher configuration cho local, GCS, S3, Azure.
- [Backstage – TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/) — basic/external build strategy và local publisher.
- [PostgreSQL – pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html) — logical backup của một database.
- [PostgreSQL – pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html) — restore archive và selective/parallel restore.
- [PostgreSQL – pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html) — physical base backup và WAL collection.
- [PostgreSQL – Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html) — WAL archive và PITR.
- [AWS S3 – Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html) — khôi phục object bị overwrite hoặc delete.
- [AWS S3 – Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html) — retention và legal hold cho object versions.
- [Google Cloud Storage – Object Versioning](https://cloud.google.com/storage/docs/object-versioning) — noncurrent object versions và restore.
- [Azure Blob Storage – Point-in-time restore](https://learn.microsoft.com/en-us/azure/storage/blobs/point-in-time-restore-overview) — điều kiện và giới hạn PITR.

Các lệnh PostgreSQL và cấu hình publisher trong bài là ví dụ để xây dựng runbook; cần điều chỉnh theo PostgreSQL major version, loại managed database, quyền thực tế và TechDocs release đang dùng. Backup chỉ được xem là đạt khi restore test thành công và dữ liệu phục hồi đáp ứng RPO/RTO đã thống nhất.
