# Lập lịch, mã hóa, lưu ngoài máy và kiểm tra tính toàn vẹn bản sao lưu

> **Chương:** Sao lưu và phục hồi  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Xây dựng chu trình backup tự động, mã hóa khi truyền và khi lưu, lưu bản sao độc lập ngoài máy chủ, quản lý retention, kiểm tra checksum và xác minh khả năng restore. Các ví dụ phân biệt InfluxDB 1.x, OSS 2.x, 3 Core và 3 Enterprise theo storage engine.

## 1. Một bản backup chỉ có giá trị khi có thể khôi phục

Backup là một chuỗi công việc gồm nhiều bước. Job tạo file thành công chưa chứng minh dữ liệu đã ra khỏi máy chủ, được mã hóa đúng, không bị thay đổi khi truyền hoặc có thể restore.

Một quy trình hoàn chỉnh cần có bằng chứng cho từng lớp:

1. **Tạo bản sao nhất quán:** công cụ hoặc thủ tục đúng phiên bản đã tạo đủ dữ liệu và metadata.
2. **Đóng gói và mã hóa:** dữ liệu nhạy cảm được bảo vệ trước khi rời vùng tin cậy.
3. **Chuyển ra ngoài máy:** bản sao nằm ở một failure domain khác với InfluxDB chính.
4. **Kiểm tra tính toàn vẹn:** kích thước, danh sách file, checksum và chữ ký được xác minh.
5. **Kiểm tra khả năng sử dụng:** có thể giải mã, đọc cấu trúc backup và restore thử vào môi trường cô lập.
6. **Giám sát và lưu giữ:** job thất bại, backup cũ, thiếu mắt xích hoặc sắp hết hạn đều được cảnh báo.

~~~mermaid
flowchart TD
    A["InfluxDB: backup nhất quán"] --> B["Staging có quyền truy cập hạn chế"]
    B --> C["Manifest + SHA-256"]
    C --> D["Đóng gói và mã hóa"]
    D --> E["Chuyển qua TLS"]
    E --> F["Kho ngoài máy / account / region"]
    F --> G["Immutable retention / versioning"]
    F --> H["Kiểm tra checksum và chữ ký"]
    H --> I["Giải mã trong môi trường phục hồi"]
    I --> J["Restore thử và kiểm tra query"]
    J --> K["Bằng chứng RPO/RTO và báo cáo"]
~~~

Không đánh đồng các kết quả:
- **Backup command succeeded:** lệnh không báo lỗi.
- **Offsite copy succeeded:** dữ liệu đã được chuyển sang kho độc lập.
- **Integrity verified:** checksum/chữ ký khớp.
- **Restore tested:** dữ liệu thực sự được đọc và phục hồi thành công.

Chỉ bước cuối mới chứng minh được quy trình có thể đưa dịch vụ trở lại hoạt động.

## 2. Xác định lịch backup từ RPO và tải hệ thống

Lịch backup phải đáp ứng RPO của workload. Nếu mục tiêu RPO là 15 phút, chạy backup mỗi 15 phút không tạo biên an toàn cho thời gian thực thi, retry hoặc sự cố của storage đích.

Một lịch minh họa:

| Loại dữ liệu | RPO mục tiêu | Lịch backup tham khảo | Ghi chú |
| --- | ---: | --- | --- |
| Sự kiện sản xuất không thể tái tạo | 5 phút | Backup thường xuyên theo khả năng engine | Phải đo thời gian hoàn thành và độ bền write |
| Telemetry cảm biến có buffer | 15 phút | 5–10 phút | Đối chiếu khả năng replay của thiết bị |
| Metrics hệ thống | 1 giờ | 30 phút | Có thể tái tạo một phần nhưng lịch sử vẫn hữu ích |
| Dữ liệu phân tích ít thay đổi | 24 giờ | Hằng ngày | Có thể dùng full định kỳ và incremental nếu hỗ trợ |

Đây là ví dụ thiết kế, không phải lịch cố định cho mọi cluster. Tần suất phải tính theo:
- Dung lượng dữ liệu và tốc độ tăng mỗi giờ.
- Thời gian backup p95 và thời gian upload.
- Cửa sổ compaction, snapshot và lưu lượng ingest.
- Chi phí storage, request và egress.
- Số lượng backup có thể chạy đồng thời.
- Thời gian còn lại trước khi vượt RPO nếu một job thất bại.

Theo dõi tuổi recovery point đã xác minh, không chỉ thời điểm job cuối chạy:

~~~text
recovery_point_age = now - newest_verified_recovery_point
backup_job_duration = completed_at - started_at
offsite_copy_age = now - newest_verified_offsite_copy
integrity_check_age = now - newest_successful_integrity_check
restore_drill_age = now - newest_successful_restore_test
~~~

Cảnh báo khi recovery point age gần chạm RPO, khi bản sao ngoài máy không cập nhật, hoặc khi lần kiểm tra restore đã quá hạn.

## 3. Chọn thời điểm chạy và tránh job chồng lấn

Backup có thể cạnh tranh disk I/O, CPU, network và object-store request với ingest/query. Chọn cửa sổ tải thấp nhưng vẫn quan sát workload thực tế; không mặc định ban đêm luôn ít tải.

Các quy tắc lập lịch:
- Chạy theo UTC hoặc ghi rõ timezone để tránh lệch giờ khi đổi daylight saving.
- Dùng lock để ngăn hai job cùng backup một nguồn hoặc ghi cùng staging directory.
- Có timeout, retry có giới hạn và backoff.
- Nếu job trước chưa hoàn tất, bỏ lượt mới hoặc đưa vào queue theo chính sách.
- Không xóa staging/backup cũ khi job mới chưa được xác minh.
- Ghi start time, finish time, version, scope, exit code và recovery point.
- Gửi cảnh báo khi thất bại liên tiếp, thiếu backup hoặc upload chậm.
- Không ghi token, password, private key hoặc URL chứa credential vào log.

### 3.1. Linux: cron hoặc systemd timer

Cron phù hợp với tác vụ đơn giản. Ví dụ chạy script mỗi ngày lúc 01:30 theo timezone của máy:

~~~cron
30 1 * * * /usr/local/sbin/influxdb-backup.sh
~~~

Cron dùng timezone cấu hình của hệ thống. Nếu cần lịch UTC, hãy thiết lập timezone rõ ràng hoặc dùng systemd timer có khai báo timezone.

Ví dụ systemd service:

~~~ini
[Unit]
Description=Create and verify InfluxDB backup

[Service]
Type=oneshot
User=influx-backup
Group=influx-backup
ExecStart=/usr/local/sbin/influxdb-backup.sh
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
~~~

Ví dụ timer chạy hằng ngày lúc 01:30 UTC:

~~~ini
[Unit]
Description=Daily InfluxDB backup schedule

[Timer]
OnCalendar=*-*-* 01:30:00 UTC
Persistent=true
RandomizedDelaySec=5m

[Install]
WantedBy=timers.target
~~~

Persistent=true cho phép timer bắt lại một lượt đã bỏ lỡ khi máy tắt. Nếu dùng cron, cần tự thiết kế cách phát hiện lượt bị bỏ lỡ.

### 3.2. Windows: Task Scheduler

Trên Windows, có thể dùng Task Scheduler để chạy PowerShell hoặc wrapper script theo lịch:

- Chạy bằng service account riêng có quyền đọc backup source và ghi backup destination.
- Chọn **Run whether user is logged on or not** nếu tác vụ cần chạy nền.
- Đặt trigger theo lịch và xác định timezone của máy.
- Bật **Do not start a new instance** khi tác vụ đang chạy.
- Đặt thời gian giới hạn và hành động khi task thất bại.
- Lưu log vào thư mục chỉ backup service account và nhóm vận hành đọc được.
- Không nhúng token vào trường Arguments hoặc file script đã commit; cấp secret qua secret manager hoặc protected environment.

Ví dụ tạo task hằng ngày lúc 01:30:

~~~powershell
$action = New-ScheduledTaskAction -Execute "PowerShell.exe" -Argument "-NoProfile -File D:\BackupJobs\InfluxBackup.ps1"
$trigger = New-ScheduledTaskTrigger -Daily -At 1:30AM
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 3)
Register-ScheduledTask -TaskName "InfluxDB-Backup" -Action $action -Trigger $trigger -Settings $settings -User "DOMAIN\svc-influx-backup"
~~~

Cần cấu hình credential cho service account theo chính sách Windows của tổ chức. Không dùng tài khoản quản trị cá nhân cho tác vụ định kỳ.

## 4. Quy trình backup theo phiên bản InfluxDB

Không áp dụng một script duy nhất cho mọi thế hệ. Xác định version, edition và storage engine trước khi lập lịch.

| Phiên bản | Cách tạo backup | Điểm phải kiểm tra trước khi đánh dấu thành công |
| --- | --- | --- |
| InfluxDB 1.5–1.13 | `influxd backup -portable` | File metadata, shard `.tar.gz`, manifest; đúng version tương thích |
| InfluxDB OSS 2.x | `influx backup <path> -t <root-token>` | File set đã tạo đầy đủ; token được cấp an toàn; OSS CLI không backup InfluxDB Cloud |
| InfluxDB 3 Core | Sao chép object-store state theo thứ tự tài liệu | Copy đủ snapshots, dbs, wal, catalog, checkpoint và giữ đúng node structure |
| InfluxDB 3 Enterprise, upgraded storage engine | `influxdb3 create backup` | Backup status phải `completed`; lệnh chỉ chạy trên node có compactor role |
| InfluxDB 3 Enterprise, Parquet engine cũ | Manual object-storage copy | Sao chép compactor files, node data, catalog/checkpoint và license đúng thứ tự |

### 4.1. InfluxDB 1.x: portable backup và file manifest

Với InfluxDB 1.5–1.13, portable format thường được khuyến nghị trừ khi cần restore về InfluxDB 1.4 hoặc cũ hơn.

Ví dụ:

~~~bash
umask 077
BACKUP_DIR="/var/backups/influxdb/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"

influxd backup -portable "$BACKUP_DIR"
~~~

Portable backup thường chứa:
- File .meta chứa metadata.
- Các file shard dạng .sNN.tar.gz.
- File .manifest mô tả backup.

Shard đã được đóng gói gzip. Không giả định thêm một lớp gzip sẽ giảm đáng kể kích thước. Hãy đo trước khi quyết định đóng gói toàn bộ thư mục lần nữa.

Sau backup:
- Kiểm tra exit code của influxd backup.
- Kiểm tra manifest và số shard mong đợi.
- Kiểm tra file không có kích thước 0.
- Tạo SHA-256 manifest bên ngoài.
- Chuyển toàn bộ thư mục backup cùng cấu trúc tới kho ngoài máy.

Không đổi tên hoặc xóa file bên trong portable backup sau khi manifest đã được tạo. Khi restore, dùng đúng định dạng và phiên bản được hỗ trợ; không dùng portable backup 1.x như định dạng migration trực tiếp sang 2.x/3.x.

### 4.2. InfluxDB OSS 2.x: backup file set

OSS 2.x dùng influx backup để sao lưu dữ liệu và metadata:

~~~bash
umask 077
BACKUP_DIR="/var/backups/influxdb2/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"

influx backup "$BACKUP_DIR" -t "$INFLUX_ROOT_TOKEN"
~~~

Token root phải được cấp cho tiến trình qua secret manager hoặc protected environment. Không ghi token vào shell history, command log hoặc script.

Sau lệnh:
- Kiểm tra exit code.
- Kiểm tra toàn bộ file set, kích thước và thời điểm tạo.
- Ghi version của InfluxDB và CLI.
- Tạo checksum manifest.
- Đóng gói/mã hóa hoặc dùng encryption at rest ở backup destination.
- Upload toàn bộ directory/file set, không bỏ sót metadata.

OSS 2.x CLI không backup dữ liệu InfluxDB Cloud. Backup/restore cho dịch vụ Cloud phải theo chức năng và chính sách riêng của dịch vụ.

Từ OSS 2.9.0, token hashing bật mặc định. Full restore backup tạo từ instance này cần operator token qua --operator-token; phải lưu token phục hồi trước lần khởi động 2.9.0 đầu tiên. Bảo vệ bản sao của operator token độc lập với backup data.

### 4.3. InfluxDB 3 Core: backup object storage thủ công

InfluxDB 3 Core không có lệnh backup/restore tích hợp. Backup là sao chép các object theo thứ tự được tài liệu hóa, thường thực hiện trong downtime hoặc thời gian tải thấp để giảm nguy cơ trạng thái không nhất quán.

Thứ tự copy:
1. node_id/snapshots/
2. node_id/dbs/
3. node_id/wal/
4. node_id/catalog/
5. node_id/_catalog_checkpoint

Giữ nguyên node ID, đường dẫn và cấu trúc thư mục. Thư mục table-snapshots có thể được tạo lại khi restart và được tài liệu Core cho phép loại khỏi backup.

Khi chuyển sang backup bucket:
- Copy theo thứ tự trên vào prefix riêng có timestamp.
- Giữ nguyên các object và tên key.
- Bảo vệ bucket bằng encryption at rest, IAM và versioning.
- Dùng account hoặc project độc lập nếu yêu cầu disaster recovery.
- Lưu inventory gồm source bucket, destination bucket, node ID, prefix, thời điểm copy và kết quả kiểm tra.

Recovery point nhất quán của Core là snapshot mới nhất có trong bản sao. Dữ liệu ghi sau snapshot có thể không hiện diện nếu WAL tương ứng đã bị xóa. Vì vậy, không coi thời điểm hoàn tất sync là timestamp dữ liệu mới nhất được bảo vệ.

### 4.4. InfluxDB 3 Enterprise: upgraded storage engine

Với cluster đã nâng cấp storage engine, dùng lệnh backup tích hợp:

~~~bash
influxdb3 create backup --name daily-20261207
influxdb3 status backup --name daily-20261207
~~~

create backup trả về khi tác vụ bắt đầu, không phải khi backup hoàn tất. Scheduler phải kiểm tra trạng thái tới khi completed hoặc failed.

Incremental chỉ được tạo khi parent đã completed:

~~~bash
influxdb3 create backup --name base-20261207

influxdb3 status backup --name base-20261207

influxdb3 create backup \
  --name inc-20261207-0130 \
  --incremental \
  --parent base-20261207

influxdb3 status backup --name inc-20261207-0130
~~~

Restore từ incremental sẽ đi theo parent chain về full backup. Không xóa parent tùy tiện vì xóa incremental parent có thể xóa cả các backup con phụ thuộc.

Lưu ý:
- Backup chỉ bao gồm dữ liệu đã persist vào object storage; write còn trong memory và chưa flush vào WAL không nằm trong backup.
- Hành vi write mặc định no_sync=false giúp giảm cửa sổ write chưa persist.
- Lệnh backup cần chạy trên node có vai trò compactor và dùng admin token/user.
- Từ Enterprise 3.12.3, compactor tạm dừng xóa file trong lúc backup đang chạy để file cần copy không bị xóa giữa chừng. Vẫn phải chờ completed và giám sát lỗi hold.
- Backup tích hợp nằm trong object storage của cluster; cần thêm bước bảo vệ/replicate sang failure domain khác nếu yêu cầu offsite.

### 4.5. InfluxDB 3 Enterprise: Parquet engine cũ

Cluster khởi chạy trên 3.10 hoặc cũ hơn và chưa nâng cấp storage engine dùng manual object-storage procedure. Không gọi lệnh backup tích hợp như thể engine đã được nâng cấp.

Thứ tự backup:
1. Các thư mục compactor node: cs, cd, c.
2. snapshots, dbs, wal của tất cả node.
3. Catalog và checkpoint ở cấp cluster.
4. License files và cấu hình Enterprise liên quan.

Lập danh sách đầy đủ cluster ID, node ID và compactor node. Backup thiếu một node hoặc thiếu license/configuration có thể không dựng lại được cluster. Dùng runbook chính thức tương ứng với engine này; không dùng thứ tự Core để thay thế.

## 5. Mã hóa khi truyền và khi lưu

Backup thường chứa dữ liệu vận hành nhạy cảm, topology nội bộ, tên thiết bị, tag, field, metadata, user và token tùy phiên bản. Bảo vệ backup như dữ liệu production.

### 5.1. Mã hóa khi truyền

- Dùng HTTPS/TLS giữa InfluxDB client, backup agent và API.
- Dùng TLS cho kết nối tới object storage hoặc backup server.
- Kiểm tra certificate và hostname; không tắt xác minh TLS để sửa lỗi kết nối.
- Dùng private endpoint/VPN hoặc network policy nếu phù hợp.
- Không truyền backup qua HTTP không mã hóa, FTP hoặc share công cộng.
- Không ghi credential vào URL, query string hoặc log.

Mã hóa đường truyền bảo vệ dữ liệu khi di chuyển, nhưng không bảo vệ file sau khi nó được lưu tại đích.

### 5.2. Mã hóa khi lưu

Có hai lớp phổ biến:

**Server-side encryption (SSE):** storage provider mã hóa object khi ghi và giải mã khi client đọc với quyền phù hợp. Ví dụ S3 SSE-KMS, Azure Storage encryption hoặc cơ chế tương đương ở GCS.

**Client-side encryption:** backup agent mã hóa file trước khi upload. Storage provider chỉ nhìn thấy ciphertext. Cách này hữu ích khi muốn giảm niềm tin vào account storage hoặc cần một lớp mã hóa độc lập với provider.

Có thể kết hợp cả hai. Với backup directory cần restore bằng InfluxDB, hãy mã hóa bản sao backup ở lớp storage hoặc tạo một artifact backup mã hóa bên ngoài. Không mã hóa trực tiếp các file đang nằm trong data directory mà InfluxDB đang sử dụng.

### 5.3. Ví dụ mã hóa artifact bằng age

Ví dụ trên Linux dùng age với recipient public key:

~~~bash
tar -czf influxdb-backup.tar.gz -C /var/backups/influxdb daily-backup

age -r age1RECIPIENTPUBLICKEY \
  -o influxdb-backup.tar.gz.age \
  influxdb-backup.tar.gz

sha256sum influxdb-backup.tar.gz.age \
  > influxdb-backup.tar.gz.age.sha256
~~~

Để giải mã trong môi trường phục hồi:

~~~bash
sha256sum -c influxdb-backup.tar.gz.age.sha256

age -d -i /secure/recovery/age-identity.txt \
  -o influxdb-backup.tar.gz \
  influxdb-backup.tar.gz.age

tar -tzf influxdb-backup.tar.gz
~~~

Các chuỗi key trong ví dụ là placeholder, không phải key có thể sử dụng. Public recipient có thể nằm ở backup job; private identity chỉ được lưu trong secret manager hoặc kho recovery độc lập, có kiểm soát truy cập và quy trình khôi phục.

Không lưu private key duy nhất trên cùng máy chủ chứa bản backup. Nếu máy chủ và key cùng bị xóa hoặc mã hóa bởi ransomware, backup không thể giải mã. Cần có quy trình key escrow/recovery, nhiều người kiểm soát khi cần và kiểm tra định kỳ khả năng lấy key.

### 5.4. Không nhầm encryption với checksum

- Encryption bảo vệ tính bí mật; một số chế độ authenticated encryption còn phát hiện ciphertext bị sửa.
- Checksum phát hiện nội dung file khác với nội dung đã ghi nhận.
- Chữ ký số xác minh manifest/checksum đến từ nguồn đáng tin cậy.
- Restore test xác minh file thực sự có thể sử dụng.

Một file được mã hóa thành công vẫn có thể chứa backup thiếu shard hoặc thiếu object. Một checksum đúng vẫn có thể mô tả một backup logic không nhất quán.

## 6. Lưu ngoài máy và tách failure domain

Bản backup nằm trên cùng volume, cùng máy chủ hoặc cùng account quản trị với InfluxDB chính vẫn có thể bị mất trong một sự cố duy nhất.

~~~mermaid
flowchart LR
    A["InfluxDB node / object store chính"] --> B["Backup job identity"]
    B --> C["Staging mã hóa trên máy backup riêng"]
    C --> D["TLS transfer"]
    D --> E["Backup account / bucket độc lập"]
    E --> F["Object Lock / immutable retention"]
    E --> G["Cross-region copy"]
    H["Recovery identity + KMS/age key"] --> I["Recovery environment"]
    E --> I
    I --> J["Restore test"]
~~~

Mục tiêu của offsite là giảm khả năng cùng một sự cố phá hủy cả nguồn và bản sao.

### 6.1. Tách theo lớp

- **Khác thiết bị:** không lưu bản duy nhất trên cùng disk/volume.
- **Khác máy:** backup server hoặc storage node riêng.
- **Khác account/project:** quyền quản trị backup không dùng chung với account vận hành database.
- **Khác region/site:** giảm ảnh hưởng do sự cố khu vực hoặc trung tâm dữ liệu.
- **Khác danh tính:** backup writer chỉ được ghi vào prefix được giao; không có quyền xóa backup cũ hoặc thay đổi retention lock.
- **Khác khóa:** key encryption được quản lý độc lập và có bản recovery.

Nếu dùng S3-compatible storage, Azure Blob hoặc GCS, bật server-side encryption và policy giới hạn truy cập. Dùng versioning/soft delete để phục hồi object bị ghi đè hoặc xóa nhầm trong cửa sổ ngắn. Với dữ liệu quan trọng, cân nhắc Object Lock/WORM hoặc immutable retention.

### 6.2. Tách quyền ghi và quyền xóa

Một mẫu quyền:
- Backup job: chỉ được tạo object trong prefix backup và đọc nguồn cần thiết.
- Retention manager: quyền xóa chỉ chạy ở tài khoản riêng, theo policy.
- Recovery operator: quyền đọc/giải mã/restore, được cấp theo quy trình.
- Security administrator: quản lý KMS key, object lock và audit.

Không cấp quyền xóa retention hoặc xóa bucket cho credential chạy hằng ngày. Nếu attacker chiếm được credential của backup job, họ không nên xóa được các recovery point cũ.

### 6.3. Versioning và immutable retention

Versioning hữu ích khi một object bị ghi đè hoặc xóa nhầm. Immutable retention bảo vệ object trong một thời hạn không thể rút ngắn bởi người vận hành thông thường.

Đối với InfluxDB 3 Core, tài liệu gợi ý short-term object versioning khoảng 1–2 ngày tùy chi phí và yêu cầu. Versioning là lớp bảo vệ ngắn hạn; nó không thay thế periodic backup sang storage/account độc lập. Compaction tạo Parquet object mới theo thời gian, vì vậy versioning có thể làm tăng chi phí.

Với backup full/incremental, retention phải bảo vệ cả chuỗi phụ thuộc. Không xóa full backup hoặc incremental parent khi còn incremental child cần nó để restore.

## 7. Đóng gói, nén và mã hóa theo đúng thứ tự

Một chuỗi xử lý thường dùng:

1. Hoàn tất backup ở staging.
2. Kiểm tra file set và metadata.
3. Tạo manifest gồm path, size, mtime, version và checksum.
4. Đóng gói.
5. Nén nếu có lợi.
6. Mã hóa artifact.
7. Tạo checksum cho ciphertext và ký manifest.
8. Upload qua TLS.
9. Kiểm tra checksum ở đích và xác minh object metadata.
10. Chỉ sau khi xác minh mới đánh dấu offsite backup thành công.

Nén trước khi mã hóa vì ciphertext gần như không nén được. Các file .tar.gz của InfluxDB 1.x và Parquet thường đã được nén hiệu quả; hãy đo tỷ lệ giảm trước khi thêm bước nén để tránh tăng CPU và thời gian backup mà không tiết kiệm storage.

Đặt artifact theo timestamp UTC và tên không chứa secret:

~~~text
influxdb/
  production/
    influxdb-2/
      2026-12-07T013000Z/
        backup.tar.gz.age
        backup.tar.gz.age.sha256
        manifest.json.age
        manifest.sig
~~~

Không dùng tên file có token, hostname chứa thông tin nhạy cảm hoặc dữ liệu khách hàng.

## 8. Tạo manifest và kiểm tra SHA-256

Manifest mô tả nội dung backup tại thời điểm tạo. Với backup dạng directory, có thể tạo checksum cho từng file để phát hiện file bị thiếu hoặc thay đổi.

Ví dụ trên Linux:

~~~bash
cd /var/backups/influxdb/daily-backup

find . -type f -print0 \
  | sort -z \
  | xargs -0 sha256sum \
  > SHA256SUMS

sha256sum -c SHA256SUMS
~~~

Ví dụ manifest JSON do quy trình backup tự quản lý:

~~~json
{
  "backup_id": "influxdb-prod-20261207T013000Z",
  "product": "InfluxDB OSS 2.x",
  "product_version": "2.10.x",
  "backup_tool_version": "influx-cli 2.x",
  "created_at": "2026-12-07T01:30:00Z",
  "scope": {
    "organization": "factory-ops",
    "bucket": "telemetry"
  },
  "files": [
    {
      "path": "20261207T013000Z.manifest",
      "size_bytes": 2048,
      "sha256": "REPLACE_WITH_REAL_SHA256"
    }
  ],
  "encryption": {
    "method": "age",
    "key_reference": "backup-key-prod-2026"
  },
  "offsite": {
    "provider": "object-storage",
    "bucket_reference": "dr-backups",
    "verified": true
  }
}
~~~

Đây là schema minh họa, không phải file manifest chính thức của InfluxDB. Không điền token, password hoặc private key vào manifest. Tránh ghi danh sách object nhạy cảm vào metadata công khai nếu tên database/table cũng cần được bảo mật.

### 8.1. Kiểm tra checksum ở cả hai đầu

Quy trình tối thiểu:
- Tính checksum tại staging.
- Upload artifact và manifest.
- Tính lại checksum từ object tải về hoặc dùng checksum feature của storage provider đã được xác minh.
- So sánh giá trị.
- Nếu khác, đánh dấu backup không hợp lệ, giữ log và upload lại từ staging.
- Không ghi đè bản backup tốt bằng artifact chưa được kiểm tra.

Với file artifact mã hóa, kiểm tra checksum của ciphertext trước khi giải mã. Sau giải mã, kiểm tra checksum từng file bên trong backup. Như vậy có thể phân biệt lỗi truyền artifact với lỗi trong file set.

### 8.2. Không dùng S3 ETag như SHA-256 phổ quát

ETag của object storage không phải lúc nào cũng là MD5 của toàn bộ nội dung. Multipart upload, encryption và cách triển khai provider có thể làm ETag không còn đại diện cho checksum toàn file. Dùng checksum SHA-256 do quy trình tạo ra hoặc checksum algorithm chính thức của provider; xác minh cách provider tính và trả kết quả.

### 8.3. Ký manifest

Checksum không chứng minh ai tạo ra manifest. Nếu attacker có thể sửa cả backup lẫn file checksum, họ có thể thay dữ liệu và tính lại hash.

Ký manifest bằng khóa ký được quản lý riêng. Trong bước kiểm tra:
1. Xác minh chữ ký bằng public key tin cậy.
2. Xác minh checksum của artifact.
3. Giải mã artifact.
4. Xác minh checksum từng file.
5. Kiểm tra cấu trúc và restore thử.

Private signing key không đặt cùng backup artifact. Lưu public verification key và key ID trong tài liệu recovery độc lập.

## 9. Kiểm tra cấu trúc trước khi chuyển bản sao sang trạng thái hợp lệ

Checksum khớp chưa đủ. Kiểm tra cấu trúc theo từng thế hệ:

| Phiên bản | Kiểm tra cấu trúc tối thiểu |
| --- | --- |
| InfluxDB 1.x portable | Có .meta, .manifest, shard .tar.gz khi database có dữ liệu; tar archive đọc được |
| InfluxDB 2.x | Backup directory có file set được CLI tạo; log cho biết backup hoàn tất; version/organization/bucket được ghi lại |
| InfluxDB 3 Core | Có đủ node ID, snapshots, dbs, wal, catalog và checkpoint theo phạm vi; thứ tự copy đã tuân thủ |
| InfluxDB 3 Enterprise upgraded | Backup status là completed; parent chain còn đủ; backup được tạo từ compactor node |
| InfluxDB 3 Enterprise Parquet cũ | Có compactor directories, data directories của tất cả node, catalog/checkpoint và license/config liên quan |

Ví dụ kiểm tra file portable InfluxDB 1.x:

~~~bash
find /backup/influxdb -type f \
  \( -name '*.meta' -o -name '*.manifest' -o -name '*.s*.tar.gz' \)

tar -tzf /backup/influxdb/20261207T013000Z.s00.tar.gz
~~~

Các đường dẫn trên chỉ là ví dụ. Với InfluxDB 3 Core, không chỉ đếm file. Cần kiểm tra mỗi nhóm object được copy đủ, giữ nguyên prefix và node ID; đối chiếu với inventory trước khi đánh dấu hoàn tất.

## 10. Kiểm tra khả năng giải mã và restore

Một quy trình kiểm tra theo tầng:

**Tầng A — Transport integrity**
- Download được artifact.
- Checksum ciphertext khớp.
- Chữ ký manifest hợp lệ.

**Tầng B — Cryptographic integrity**
- Key reference đúng.
- Giải mã thành công.
- Authenticated encryption không báo lỗi.
- Private key/credential được lấy từ recovery secret store.

**Tầng C — Archive integrity**
- Archive list được.
- Không có path traversal hoặc đường dẫn ngoài staging.
- File count và tổng byte phù hợp manifest.
- Checksum nội bộ khớp.

**Tầng D — Product restore**
- Dùng đúng phiên bản/edition và thủ tục restore.
- Restore vào host/namespace cô lập.
- InfluxDB khởi động và catalog/metadata hợp lệ.
- Query các measurement/table đại diện thành công.
- Kiểm tra timestamp sớm nhất/mới nhất và số điểm.
- Kiểm tra Telegraf/SDK có thể ghi vào môi trường test nếu cần.
- Ghi thời gian giải mã, transfer, restore và validation.

Không chạy thử restore trên database production hoặc ghi đè source. Restore test cần môi trường tách biệt, quyền riêng và dữ liệu được xử lý theo chính sách bảo mật.

## 11. Lập lịch kiểm tra tính toàn vẹn

Các loại kiểm tra khác nhau phát hiện lỗi khác nhau:

| Kiểm tra | Tần suất tham khảo | Mục đích |
| --- | --- | --- |
| Exit code và trạng thái job | Mỗi lần backup | Phát hiện lệnh thất bại |
| File count/size | Mỗi lần backup | Phát hiện thiếu file hoặc file rỗng |
| SHA-256 và chữ ký | Mỗi lần upload | Phát hiện thay đổi và giả mạo manifest |
| Kiểm tra object tại đích | Mỗi lần offsite copy | Xác nhận bản sao thực sự tồn tại |
| Giải mã và archive listing | Hằng ngày hoặc theo policy | Kiểm tra key và cấu trúc artifact |
| Restore thử toàn bộ | Hằng tháng hoặc theo tier rủi ro | Kiểm tra khả năng phục hồi thực tế |
| Kiểm tra incremental chain | Trước khi hết hạn parent và trong restore drill | Bảo đảm chain còn đủ |
| Kiểm tra key recovery | Theo lịch kiểm soát khóa | Bảo đảm có thể giải mã khi máy chính mất |

Tần suất là gợi ý. Workload quan trọng hoặc yêu cầu tuân thủ cao cần restore drill thường xuyên hơn. Một bản backup được checksum hằng ngày nhưng chưa từng restore vẫn có rủi ro không tương thích, thiếu metadata hoặc sai version.

## 12. Giữ nhiều thế hệ và quản lý retention

Retention backup phải đáp ứng nhu cầu khôi phục và kiểm toán. Một mẫu GFS (Grandfather-Father-Son):

| Loại bản sao | Số lượng/tuổi minh họa | Mục đích |
| --- | --- | --- |
| Hourly | 24 giờ gần nhất | Phục hồi sự cố gần thời điểm hiện tại |
| Daily | 30 ngày | Khôi phục lỗi phát hiện muộn |
| Weekly | 8–12 tuần | Khôi phục theo chu kỳ nghiệp vụ |
| Monthly | 12 tháng hoặc theo policy | Kiểm toán và phân tích dài hạn |

Không dùng bảng này thay cho retention policy của InfluxDB. Đây là thời gian giữ backup copies.

Với incremental backup:
- Giữ full backup gốc và mọi incremental child cần thiết.
- Xóa theo dependency graph, không chỉ theo ngày tạo.
- Kiểm tra khả năng restore từ điểm mới nhất trước khi xóa chain cũ.
- Tạo full backup mới theo chu kỳ để giới hạn chiều dài chain.
- Không xóa parent khi còn incremental phụ thuộc.

Với object lock:
- Chọn retention period theo quy định và RPO/RTO.
- Bảo đảm backup job có thể ghi object mới nhưng không thể rút ngắn retention.
- Quy trình xóa phải qua role riêng và audit.
- Kiểm tra chi phí storage/versioning và thời gian retrieval.

## 13. Bảo vệ key và credential phục hồi

Backup mã hóa chỉ hữu ích khi tổ chức có thể lấy key trong tình huống khẩn cấp.

Thiết kế key management:
- Tách encryption key khỏi backup data và máy chủ InfluxDB.
- Dùng KMS/HSM hoặc secret manager có audit nếu phù hợp.
- Lưu key reference, algorithm, key version và owner trong inventory.
- Duy trì recovery access độc lập với identity provider có thể bị mất trong sự cố.
- Thiết lập quy trình break-glass có phê duyệt và log.
- Có ít nhất hai người được đào tạo để thực hiện key recovery.
- Kiểm tra rotation: backup cũ vẫn phải giải mã được bằng key version cũ trong suốt retention.
- Không xóa key version khi còn backup phụ thuộc vào nó.

Nếu dùng KMS, backup account/region cần quyền decrypt và key policy phù hợp. Việc copy ciphertext sang account khác mà không cấp quyền decrypt sẽ tạo bản sao không thể sử dụng.

## 14. Ví dụ pipeline backup cho InfluxDB OSS 2.x

Ví dụ dưới đây minh họa một pipeline đơn giản trên Linux. Nó tạo backup local, kiểm tra file set, tạo checksum, đóng gói, mã hóa và chuyển sang remote. Đây là khung tham khảo; cần bổ sung lock, logging, alert, secret injection và retention phù hợp với môi trường.

~~~bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ROOT="/var/backups/influxdb2"
STAGE="$ROOT/$STAMP"
ARCHIVE="$ROOT/influxdb2-$STAMP.tar.gz"
ENCRYPTED="$ARCHIVE.age"
REMOTE="s3://company-dr-backups/influxdb2/$STAMP"

mkdir -p "$STAGE"

# Secret được inject từ secret manager vào runtime environment.
test -n "$INFLUX_ROOT_TOKEN"

# 1. Backup data và metadata.
influx backup "$STAGE" -t "$INFLUX_ROOT_TOKEN"

# 2. Kiểm tra file set không rỗng.
test -n "$(find "$STAGE" -type f -print -quit)"

# 3. Manifest checksum của file gốc.
(
  cd "$STAGE"
  find . -type f ! -name SHA256SUMS -print0 \
    | sort -z \
    | xargs -0 sha256sum > SHA256SUMS
  sha256sum -c SHA256SUMS
)

# 4. Đóng gói và mã hóa.
tar -czf "$ARCHIVE" -C "$ROOT" "$STAMP"
age -r "$AGE_RECIPIENT" -o "$ENCRYPTED" "$ARCHIVE"

# 5. Checksum ciphertext trước khi upload.
sha256sum "$ENCRYPTED" > "$ENCRYPTED.sha256"

# 6. Upload qua TLS; bật server-side encryption theo policy của bucket.
aws s3 cp "$ENCRYPTED" "$REMOTE/" --sse aws:kms \
  --sse-kms-key-id "$BACKUP_KMS_KEY_ID"
aws s3 cp "$ENCRYPTED.sha256" "$REMOTE/" --sse aws:kms \
  --sse-kms-key-id "$BACKUP_KMS_KEY_ID"

# 7. Xác minh object metadata/size/checksum bằng API storage provider.
aws s3api head-object \
  --bucket company-dr-backups \
  --key "influxdb2/$STAMP/$(basename "$ENCRYPTED")"

# Chỉ xóa staging sau khi offsite verification đã thành công
# và log/manifest đã được ghi vào hệ thống kiểm soát.
~~~

Các biến AGE_RECIPIENT và BACKUP_KMS_KEY_ID phải được cấp an toàn. Script khung chưa tự thực hiện download, verify chữ ký và restore test; không coi exit code upload hoặc head-object đơn lẻ là restore verification. Trong production, thêm lock chống chạy chồng lấn, timeout, retry có backoff, log có redaction và cảnh báo.

## 15. Kiểm tra và xử lý lỗi

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Backup command trả lỗi | Token, permission, disk đầy hoặc server unavailable | Ghi exit code, kiểm tra log đã redaction, retry có giới hạn |
| Backup directory thiếu shard/file | Job bị gián đoạn hoặc phạm vi backup sai | Đánh dấu failed, tạo lại từ đầu trong staging mới |
| Incremental status vẫn in_progress | Tác vụ chưa hoàn tất | Không tạo child; tiếp tục polling và cảnh báo theo timeout |
| Upload hoàn tất nhưng checksum khác | Lỗi truyền, file thay đổi hoặc checksum sai | Giữ artifact lỗi để điều tra, upload lại từ nguồn đã xác minh |
| Giải mã thất bại | Sai key, key version bị mất hoặc ciphertext hỏng | Kiểm tra key reference và chữ ký; không thử thay đổi artifact gốc |
| Archive list thất bại | Artifact bị truncate hoặc đóng gói lỗi | Đánh dấu corrupt và tạo lại |
| Restore thất bại do version | Backup/CLI/server không tương thích | Khôi phục bằng version được hỗ trợ, sau đó lập kế hoạch migration riêng |
| Restore xong nhưng thiếu dữ liệu mới | Recovery point cũ hơn thời điểm backup job hoàn tất | Xác minh snapshot/WAL semantics và actual recovery point |
| Offsite copy không cập nhật | IAM, network, quota hoặc lifecycle policy | Cảnh báo RPO, sửa permission và chạy lại từ staging |
| Không thể giải mã khi DR | KMS/key nằm cùng failure domain hoặc thiếu quyền | Kích hoạt key recovery và kiểm tra quy trình break-glass |

Không ghi đè backup tốt bằng bản sao mới chưa xác minh. Mỗi lần chạy nên tạo prefix bất biến mới; chỉ cập nhật trạng thái inventory sau khi đủ kiểm tra.

## 16. Những lỗi thiết kế thường gặp

1. Lưu backup trên cùng volume với InfluxDB và coi đó là offsite.
2. Dùng replication hoặc object versioning thay cho periodic backup độc lập.
3. Mã hóa file nhưng giữ private key duy nhất trên máy chủ nguồn.
4. Dùng một credential vừa ghi backup vừa xóa bucket và retention lock.
5. Chỉ kiểm tra exit code mà không kiểm tra file set.
6. Tin ETag luôn là MD5 của toàn object.
7. Chỉ checksum ciphertext mà không kiểm tra archive sau giải mã.
8. Có checksum nhưng không ký manifest, cho phép attacker sửa cả hai.
9. Xóa incremental parent trước khi hết hạn các child.
10. Đánh dấu Enterprise backup thành công ngay sau lệnh create mà chưa chờ completed.
11. Dùng cùng một backup procedure cho Core và Enterprise Parquet engine cũ.
12. Restore test vào production hoặc không kiểm tra dữ liệu sau restore.
13. Không ghi version, edition, node ID, cluster ID hoặc storage engine trong inventory.
14. Không tính thời gian tải dữ liệu từ offsite và giải mã vào RTO.

## 17. Bài thực hành có đáp án

**Bài 1 — Lịch backup.** Workload có RPO 20 phút, mỗi job mất 6 phút và upload mất 4 phút. Lịch chạy mỗi 20 phút có đủ an toàn không?

**Đáp án:** Không thể kết luận đạt. Tổng thời gian tạo và upload đã là 10 phút, chưa tính retry hoặc job lỗi. Cần chu kỳ ngắn hơn, đo recovery point thực tế và cảnh báo khi tuổi bản sao gần RPO.

**Bài 2 — Offsite.** Bản backup được ghi vào thư mục khác trên cùng máy InfluxDB. Đã là offsite chưa?

**Đáp án:** Chưa. Máy, disk hoặc account bị xâm nhập có thể làm mất cả nguồn và bản sao. Cần chuyển sang máy/account/region hoặc object store độc lập.

**Bài 3 — Mã hóa.** Có nên lưu private key age cạnh file .age để tiện restore không?

**Đáp án:** Không. Key phải được bảo vệ độc lập và có recovery procedure. Nếu attacker lấy được cả ciphertext và private key, mã hóa không còn tác dụng.

**Bài 4 — Checksum.** SHA-256 của archive khớp có chứng minh backup có thể restore không?

**Đáp án:** Không. Nó chỉ chứng minh nội dung khớp với giá trị hash đã ghi nhận. Cần giải mã, kiểm tra cấu trúc và restore thử.

**Bài 5 — ETag.** Vì sao không nên mặc định ETag của S3 là MD5 toàn file?

**Đáp án:** Multipart upload và một số cơ chế mã hóa/provider có thể làm ETag không còn là MD5 toàn bộ object. Dùng checksum SHA-256 hoặc checksum chính thức của provider.

**Bài 6 — InfluxDB 1.x.** Vì sao portable backup cần kiểm tra .manifest và shard .tar.gz?

**Đáp án:** Metadata, manifest và shard files tạo thành backup set. Thiếu một phần có thể làm restore không đầy đủ dù một số file vẫn mở được.

**Bài 7 — InfluxDB 2.x.** Backup OSS 2.9+ cần chuẩn bị credential nào cho full restore?

**Đáp án:** Operator token phải được giữ trước khi token hashing diễn ra; full restore dùng --operator-token với CLI hỗ trợ.

**Bài 8 — InfluxDB 3 Core.** Có thể chạy influx backup để sao lưu Core không?

**Đáp án:** Không. Core dùng manual object-storage copy theo đúng thứ tự snapshots, dbs, wal, catalog, checkpoint.

**Bài 9 — Enterprise incremental.** create backup trả về ngay. Có thể tạo incremental child ngay lập tức không?

**Đáp án:** Không. Phải kiểm tra influxdb3 status backup tới khi parent có trạng thái completed.

**Bài 10 — Restore drill.** Một bản backup đã được checksum hằng ngày nhưng chưa từng giải mã/restore. Có đủ bằng chứng DR không?

**Đáp án:** Chưa. Cần kiểm tra key recovery, giải mã, archive, restore trong môi trường cô lập và query dữ liệu đại diện.

## 18. Checklist production

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Version | Đã xác định InfluxDB version, edition và storage engine? | Chọn đúng backup procedure |
| Schedule | Lịch backup có đáp ứng RPO sau khi tính thời gian chạy/upload? | Có margin và cảnh báo |
| Concurrency | Có lock và chính sách khi job chồng lấn? | Không ghi đè staging hoặc backup |
| Consistency | Backup point có nhất quán theo engine? | Có recovery point rõ |
| Completion | Đã kiểm tra trạng thái cuối cùng? | Enterprise async phải completed |
| Encryption in transit | Upload có TLS và certificate validation? | Không có HTTP plaintext |
| Encryption at rest | Storage hoặc artifact có mã hóa? | Có policy và key reference |
| Key recovery | Có thể lấy key khi máy chính mất? | Đã diễn tập break-glass |
| Offsite | Backup có nằm ngoài failure domain? | Account/region/máy độc lập |
| IAM | Backup writer có quyền xóa retention không? | Quyền tối thiểu |
| Immutability | Có versioning/lock phù hợp? | Không bị xóa ngoài ý muốn |
| Manifest | Có file list, size, version và timestamp? | Inventory đầy đủ |
| Checksum | SHA-256 được kiểm tra ở nguồn và đích? | Kết quả khớp |
| Signature | Manifest có chữ ký? | Verify bằng public key tin cậy |
| Archive | Có thể list/extract artifact? | Không corrupt |
| Incremental chain | Parent và child còn đủ? | Có thể restore chain |
| Retention | Có daily/weekly/monthly và dependency-aware deletion? | Không xóa parent sớm |
| Restore drill | Có giải mã và restore test định kỳ? | Có bằng chứng service usable |
| Monitoring | Có cảnh báo backup cũ, upload lỗi và verify lỗi? | RPO không bị vượt âm thầm |
| Audit | Có log ai tạo, đọc, xóa, giải mã backup? | Có thể truy vết |

## 19. Tài liệu chính thức để tra cứu

1. [InfluxDB 1.x — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/) — portable/legacy format, manifest, shard archive và yêu cầu tương thích.
2. [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — influx backup, file set, root token và giới hạn với InfluxDB Cloud.
3. [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/) — full restore, bucket restore và token hashing từ 2.9.0.
4. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/) — object-store copy order, recovery expectations, versioning và periodic offsite backup.
5. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/) — upgraded storage engine, incremental backup status, backup retention và Parquet engine cũ.
6. [InfluxDB 3 Enterprise — Object storage](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/) — yêu cầu consistency của object storage và các semantics cần có.
7. [GNU Coreutils — sha256sum](https://www.gnu.org/software/coreutils/manual/html_node/sha2-utilities.html) — tạo và kiểm tra SHA-256 checksum.
8. [age — File encryption tool](https://age-encryption.org/) — mã hóa file bằng public recipient và giải mã bằng identity riêng.

> **Nguyên tắc vận hành:** backup đúng phiên bản, kiểm tra job hoàn tất, mã hóa trước khi rời vùng tin cậy, chuyển tới failure domain độc lập, xác minh chữ ký/checksum ở đích và định kỳ giải mã/restore thử. Một bản sao chỉ được coi là recovery copy đáng tin khi tổ chức có thể đọc và phục hồi nó bằng key, version, metadata và runbook đang được bảo vệ.
