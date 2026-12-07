# Quản lý dữ liệu hết hạn trong bản sao lưu và object storage

## Mục tiêu: xóa đúng dữ liệu hết hạn mà vẫn giữ được khả năng phục hồi

Một database có retention 30 ngày không đồng nghĩa mọi bản sao của dữ liệu cũ tự biến mất sau 30 ngày. Retention của database điều khiển dữ liệu đang được InfluxDB phục vụ; backup là một tập bản sao được tạo tại một thời điểm; object storage có thể còn giữ file cũ, phiên bản object, file compaction hoặc bản backup độc lập. Mỗi lớp có vòng đời riêng.

Để quản lý dữ liệu hết hạn chính xác, cần phân biệt bốn việc:

1. **Hết hạn theo chính sách:** điểm dữ liệu vượt thời gian retention và không còn được query như dữ liệu hợp lệ.
2. **Thu hồi vật lý:** engine xóa shard/file hoặc compact để loại phần dữ liệu đã hết hạn khỏi storage đang hoạt động.
3. **Giữ bản sao lưu:** backup cũ vẫn có thể chứa dữ liệu đã hết hạn ở database gốc.
4. **Dọn object storage:** nhà cung cấp object storage có thể giữ object, object version, delete marker hoặc bản backup cho đến khi lifecycle policy xóa chúng.

Bài này thuộc chương **Lưu giữ và xóa** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Phạm vi bao gồm InfluxDB OSS 1.x/2.x dùng TSM và InfluxDB 3 Core/Enterprise dùng Parquet hoặc storage engine nâng cấp. Các lệnh, định dạng backup và cách enforcement khác nhau theo thế hệ; không dùng một quy trình chung cho mọi phiên bản.

Sau bài học, bạn có thể:

- Phân biệt retention trên database/bucket/table với thời hạn giữ backup.
- Hiểu vì sao dữ liệu đã hết hạn vẫn có thể tồn tại vật lý trong object storage.
- Lập lịch backup và lifecycle cho backup mà không làm hỏng dữ liệu đang hoạt động.
- Nhận diện khác biệt giữa Core, Enterprise Parquet và Enterprise storage engine nâng cấp.
- Xử lý backup full/incremental theo đúng quan hệ phụ thuộc.
- Phân biệt retention cleanup với orphaned-file cleanup và compaction.
- Kiểm tra khả năng khôi phục và xác minh dữ liệu hết hạn đã được xử lý qua từng lớp.

## 1. Bốn vòng đời không tự động đồng bộ

### 1.1. Dữ liệu sống và dữ liệu trong backup

Giả sử một cảm biến gửi dữ liệu liên tục, database giữ 30 ngày và hệ thống tạo backup mỗi đêm:

| Thời điểm | Database đang chạy | Backup |
|---|---|---|
| Ngày 1 | Có dữ liệu ngày 1 | Backup ngày 1 chứa dữ liệu ngày 1 |
| Ngày 31 | Dữ liệu ngày 1 đã vượt retention | Backup ngày 1 vẫn chứa dữ liệu ngày 1 |
| Ngày 60 | Dữ liệu cũ tiếp tục được thu hồi theo retention | Backup ngày 1 vẫn tồn tại nếu backup lifecycle chưa xóa |

Retention không sửa ngược các file backup đã tạo. Nếu backup ngày 1 còn nằm trong kho lưu trữ, nó vẫn có thể chứa điểm đã hết hạn ở database gốc.

### 1.2. Phân biệt trạng thái logic và vật lý

| Trạng thái | Có thể query từ database? | Có thể còn chiếm storage? |
|---|---|---|
| Còn trong retention | Có, nếu không bị filter khác loại | Có |
| Vượt retention, chưa cleanup vật lý | Không theo chính sách retention | Có |
| Đã cleanup khỏi storage đang hoạt động | Không | Không còn trong bản dữ liệu hoạt động, nhưng có thể còn trong backup/version/export |
| Chỉ còn trong backup cũ | Không trong database hiện tại; có thể xuất hiện sau restore nếu chính sách không lọc | Có |
| Object version cũ còn trong bucket versioned | Không được query như object hiện hành | Có, vẫn tính dung lượng |

Vì vậy, kiểm tra query không thấy dữ liệu không đủ để kết luận object đã bị xóa khỏi storage. Ngược lại, thấy object cũ trong bucket cũng chưa đủ để kết luận dữ liệu vẫn được query.

### 1.3. Ba chính sách cần đặt riêng

- **Database retention:** thời gian InfluxDB giữ dữ liệu đang hoạt động.
- **Backup retention:** thời gian giữ mỗi full/incremental backup và bản sao metadata đi kèm.
- **Object version/lifecycle retention:** thời gian giữ object hiện hành, object version cũ, delete marker hoặc object backup theo chính sách của nhà cung cấp.

Ba chính sách có thể có thời hạn khác nhau. Ví dụ, telemetry chi tiết giữ 30 ngày, backup hằng ngày giữ 14 ngày, backup tháng giữ 13 tháng và object version của bucket hoạt động chỉ giữ trong cửa sổ phục hồi ngắn.

## 2. InfluxDB 1.x và 2.x: retention theo shard group

### 2.1. InfluxDB 1.x dùng Retention Policy

Trong InfluxDB 1.x, mỗi database có một hoặc nhiều Retention Policy (RP). RP quy định thời gian giữ dữ liệu, replication factor và shard group duration. RP mặc định thường là `autogen` với retention vô hạn nếu không được thay đổi.

Ví dụ tạo RP 30 ngày:

```sql
CREATE RETENTION POLICY "rp_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d;
```

Đặt RP làm mặc định:

```sql
ALTER RETENTION POLICY "rp_30d"
ON "telemetry"
DEFAULT;
```

Kiểm tra RP và shard:

```sql
SHOW RETENTION POLICIES ON "telemetry";
SHOW SHARDS;
```

Retention service của InfluxDB 1.x kiểm tra định kỳ; mặc định là 30 phút và có thể cấu hình qua `[retention].check-interval`. Nếu service bị tắt bằng `[retention].enabled = false`, dữ liệu hết hạn không được tự động evict theo lịch.

### 2.2. InfluxDB 2.x dùng bucket retention

InfluxDB 2.x dùng bucket làm đơn vị lưu trữ và retention. Mỗi bucket có retention period; retention enforcement service mặc định kiểm tra mỗi 30 phút, có thể điều chỉnh bằng `storage-retention-check-interval`.

Có thể kiểm tra cấu hình bucket trong UI hoặc CLI:

```bash
influx bucket list --org "factory"
```

Khi thay đổi retention, không kỳ vọng mọi dữ liệu cũ biến mất ngay lập tức. InfluxDB 2.x xóa **toàn bộ shard group**, không cắt từng point khỏi một shard group. Điểm cũ hơn retention vẫn có thể query được cho đến khi retention enforcement xóa shard group chứa nó.

### 2.3. Vì sao dữ liệu có thể tồn tại lâu hơn thời hạn RP?

Shard group có khoảng thời gian riêng. Mặc định, InfluxDB chọn shard group duration theo retention:

| Retention period | Shard group duration mặc định |
|---|---|
| Dưới 2 ngày | 1 giờ |
| Từ 2 ngày đến 6 tháng | 1 ngày |
| Trên 6 tháng | 7 ngày |

Ví dụ, bucket giữ 30 ngày nhưng shard group duration là 1 ngày. Service chỉ xóa group khi **điểm đầu của toàn group** cũng đã nằm ngoài cửa sổ retention; do đó dữ liệu có thể tồn tại từ thời điểm retention cutoff đến tối đa khoảng một shard group duration cộng với lần kiểm tra enforcement kế tiếp.

Nếu giảm retention từ 90 ngày xuống 7 ngày nhưng shard group đang ghi có duration 7 ngày hoặc dài hơn, group cũ không thể bị cắt thành một phần. Nó phải chờ toàn bộ khoảng của group hết hạn rồi mới được xóa.

### 2.4. Backfill có thể làm shard chưa được xóa

InfluxDB 2.x chỉ xóa cold shard group. Nếu ứng dụng backfill dữ liệu có timestamp cũ vào một shard group đã vượt retention, shard group có thể trở thành active/hot và chưa được xóa. Sau khi shard trở lại cold state, retention service mới xóa group ở lần kiểm tra tiếp theo.

Khi thấy disk không giảm sau khi rút ngắn retention, kiểm tra:

- Retention enforcement service có bật và chạy không?
- Đã qua chu kỳ kiểm tra tiếp theo chưa?
- Shard group duration hiện tại là bao lâu?
- Có backfill hoặc late write vào shard cũ không?
- Shard group đã chuyển sang cold state chưa?

### 2.5. Backup của InfluxDB 1.x/2.x là tập file riêng

InfluxDB 1.x dùng `influxd backup`; InfluxDB 2.x dùng `influx backup`. Các lệnh này tạo tập file backup ở một thư mục đích. Retention của database không xóa file backup đã tạo ở thư mục khác hoặc bucket backup.

Một số điểm cần nhớ với InfluxDB 1.x:

- `influxd backup` không sao lưu WAL và dữ liệu cache trong RAM.
- Portable backup phù hợp InfluxDB 1.5–1.13 và có khả năng tương thích theo tài liệu phiên bản.
- Backup có `-start`/`-end` chọn shard, không chọn từng point. Nếu shard có bất kỳ point nào trong khoảng yêu cầu, toàn shard có thể được đưa vào backup.
- Vì backup theo shard, restore có thể khôi phục thêm dữ liệu nằm ngoài time range đã chỉ định.

Ví dụ:

```bash
influxd backup -portable \
  -db telemetry \
  -rp rp_30d \
  /backup/telemetry-20261207
```

Với InfluxDB 2.x:

```bash
influx backup /backup/telemetry-20261207 \
  -t "$INFLUX_TOKEN"
```

Kiểm tra cú pháp theo phiên bản CLI đang cài; các phiên bản CLI 2.x có thể khác nhau về flag và lựa chọn backup.

Sau khi retention xóa shard/bucket data ở nguồn, bản backup cũ vẫn còn nguyên. Nếu restore backup cũ, dữ liệu cũ có thể xuất hiện lại trong bucket/retention policy đích. Hãy xác nhận retention của đích và chạy kiểm tra sau restore thay vì mặc định rằng backup đã được “làm sạch” theo retention mới.

## 3. InfluxDB 3 Core: retention database và object storage

### 3.1. Core lọc dữ liệu hết hạn ngay tại query time

InfluxDB 3 Core áp dụng database retention period khi xử lý query. Điểm có timestamp vượt retention bị loại khỏi kết quả, ngay cả khi Parquet object tương ứng vẫn còn trong object storage.

Điểm khác biệt so với 1.x/2.x:

- Core dùng retention ở cấp database.
- Retention được đặt khi tạo database và **không thể cập nhật sau khi tạo**.
- Nếu cần thời hạn khác, phải tạo database mới với retention mong muốn và migrate dữ liệu.
- Core không có table-level retention.
- Dùng `none` để retention vô hạn.

Ví dụ tạo database giữ 30 ngày:

```bash
influxdb3 create database --retention-period 30d telemetry
```

Tạo database không hết hạn:

```bash
influxdb3 create database --retention-period none audit
```

### 3.2. Duration của InfluxDB 3 khác InfluxDB 1.x/2.x

InfluxDB 3 Core hỗ trợ các đơn vị:

| Đơn vị | Ý nghĩa |
|---|---|
| `h` | Giờ |
| `d` | Ngày |
| `w` | Tuần |
| `mo` | Tháng quy ước 30 ngày |
| `y` | Năm quy ước 365 ngày |

Không hỗ trợ phút (`m`) hoặc giây (`s`) cho retention period. Thời hạn thực tế tối thiểu là `1h`.

`0d` hoặc `0h` có nghĩa dữ liệu bị đánh dấu hết hạn ngay tại query time. Đây là khác biệt quan trọng: trong InfluxDB 1.x/2.x, `0d` thường biểu thị retention vô hạn. Không sao chép giá trị zero retention giữa các thế hệ.

### 3.3. Hết hạn logic không đồng nghĩa object bị xóa tức thì

Retention service của Core thu hồi dữ liệu vật lý sau khi dữ liệu đã hết hạn. Trong khoảng thời gian chờ cleanup:

- Query đã loại các điểm hết hạn.
- Parquet file có thể vẫn tồn tại trong object storage.
- Dung lượng bucket chưa chắc giảm ngay tại thời điểm retention cutoff.
- Backup được tạo trong thời gian này có thể vẫn sao chép file còn tồn tại, tùy snapshot và quy trình backup.

Vì vậy, cần đo riêng dung lượng object storage và số liệu query. Không dùng việc query trả rỗng làm bằng chứng xóa vật lý hoàn tất.

### 3.4. Core không có lệnh backup/restore tích hợp

Theo tài liệu Core hiện hành, Core không cung cấp built-in backup/restore command. Backup được thực hiện bằng cách sao chép object storage theo cấu trúc và thứ tự được tài liệu hướng dẫn.

Các thư mục/object quan trọng:

| Đường dẫn | Vai trò |
|---|---|
| `<node_id>/_catalog_checkpoint` | Checkpoint trạng thái catalog |
| `<node_id>/catalog/` | Catalog log |
| `<node_id>/wal/` | Write-ahead log |
| `<node_id>/snapshots/` | Snapshot mô tả Parquet đã persist |
| `<node_id>/dbs/<db>/<table>/<date>/` | Parquet data files |
| `<node_id>/table-snapshots/` | Snapshot bảng được tạo lại khi restart; tùy chọn trong backup |

Thứ tự backup được khuyến nghị:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

Backup nên chạy trong thời gian downtime hoặc tải thấp. Sao chép object khi database đang hoạt động có thể tạo backup không nhất quán nếu không tuân thủ đúng thứ tự. Recovery point là trạng thái nhất quán mới nhất được snapshot trong backup; dữ liệu ghi sau snapshot có thể thiếu nếu WAL tương ứng đã bị xóa sau thời điểm copy.

Các file trong `table-snapshots/` có thể bỏ qua theo hướng dẫn Core vì chúng được ghi đè định kỳ và tự tạo lại khi restart.

### 3.5. Khôi phục backup Core

Restore thủ công **ghi đè dữ liệu hiện có**. Dừng Core trước khi copy và xác minh backup đúng node ID/bucket. Thứ tự restore ngược với thứ tự backup:

1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

Sau khi copy, khởi động lại server và kiểm tra log, catalog, database/table, query cutoff cùng object references. Parquet file không có snapshot reference có thể bị engine bỏ qua; do đó không thể coi việc copy được mọi object là đủ để chứng minh restore nhất quán.

### 3.6. Ví dụ sao chép backup Core lên bucket riêng

Ví dụ minh họa AWS CLI; thay tên bucket, node ID và prefix theo môi trường:

```bash
NODE_ID="core-node-01"
SOURCE_BUCKET="influxdb-live"
BACKUP_BUCKET="influxdb-backups"
BACKUP_PREFIX="backup-2026-12-07"

aws s3 sync \
  "s3://$SOURCE_BUCKET/$NODE_ID/snapshots" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/snapshots/"

aws s3 sync \
  "s3://$SOURCE_BUCKET/$NODE_ID/dbs" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/dbs/"

aws s3 sync \
  "s3://$SOURCE_BUCKET/$NODE_ID/wal" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/wal/"

aws s3 sync \
  "s3://$SOURCE_BUCKET/$NODE_ID/catalog" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/catalog/"

aws s3 cp \
  "s3://$SOURCE_BUCKET/$NODE_ID/_catalog_checkpoint" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/_catalog_checkpoint"
```

Đây là ví dụ cấu trúc lệnh theo tài liệu, không phải script có khả năng tạo snapshot nguyên tử khi database đang ingest. Phải giữ nguyên thứ tự, kiểm tra exit code, xác minh object count/size và kiểm tra khả năng restore trên môi trường thử nghiệm.

## 4. InfluxDB 3 Enterprise: retention database và table

### 4.1. Database retention là mặc định cho các table

Enterprise hỗ trợ retention ở hai cấp:

- Database retention là mặc định cho các table trong database.
- Table retention ghi đè database retention cho table đó.

Ví dụ database giữ 90 ngày nhưng bảng metrics giữ 7 ngày:

```bash
influxdb3 create database --retention-period 90d factory

influxdb3 create table \
  --tags sensor_id,location \
  --retention-period 7d \
  --database factory \
  metrics
```

Bảng `metrics` hết hạn sau 7 ngày; các table khác trong `factory` kế thừa 90 ngày.

Ngược lại, table có thể giữ lâu hơn database:

```bash
influxdb3 create database --retention-period 30d factory

influxdb3 create table \
  --tags device_id \
  --retention-period 1y \
  --database factory \
  audit_logs
```

`audit_logs` giữ một năm; các table khác kế thừa 30 ngày.

### 4.2. Cập nhật retention

Enterprise cho phép cập nhật database retention:

```bash
influxdb3 update database \
  --retention-period 60d \
  factory
```

Có thể đặt `none` để xóa thời hạn và giữ vô hạn:

```bash
influxdb3 update database \
  --retention-period none \
  factory
```

Lưu ý theo tài liệu hiện hành:

- Database retention có thể được cập nhật sau khi tạo.
- Table retention hiện không thể cập nhật sau khi tạo table; chỉ đặt lúc tạo.
- Khi cả hai cùng tồn tại, table retention luôn được ưu tiên cho table đó.
- Thay đổi database retention không làm thay đổi table có retention riêng.

### 4.3. Kiểm tra retention hiệu lực

Với CLI có hỗ trợ lệnh hiển thị retention, dùng:

```bash
influxdb3 show retention
```

Kết quả thể hiện database, table, retention hiệu lực và nguồn của giá trị (table, database hoặc infinite). Đây là cách kiểm tra tốt hơn việc chỉ đọc lệnh tạo database cũ vì table có thể có override.

### 4.4. Cleanup vật lý trong Enterprise

Retention được áp dụng tại query time để dữ liệu hết hạn không xuất hiện trong kết quả. Retention enforcement service chạy định kỳ để thu hồi storage:

- File Parquet chỉ chứa dữ liệu hết hạn có thể bị xóa.
- File chứa cả dữ liệu hết hạn và dữ liệu còn hạn có thể được compact/ghi lại để loại phần hết hạn.
- Thời điểm dung lượng vật lý giảm phụ thuộc lịch retention, chiến lược compaction và tỷ lệ dữ liệu hết hạn trong file.

Với storage engine nâng cấp, retention sweep do compactor phối hợp với run set/compaction để loại dữ liệu cũ. Tài liệu Enterprise có tùy chọn `--enable-retention` (mặc định bật) cho retention enforcement. Khi điều tra cleanup không chạy, xác nhận option này và trạng thái compactor.

Không kết luận rằng mọi file .pt được xóa ngay tại thời điểm cutoff. Query-time filter và compactor cleanup là hai bước riêng. Các release notes cũng có sửa lỗi liên quan retention sweep và file index/generation detail; nên đối chiếu release đang triển khai trước khi đánh giá một object còn tồn tại là rò rỉ dữ liệu.

## 5. Backup của InfluxDB 3 Enterprise

### 5.1. Quy trình phụ thuộc storage engine

| Trạng thái Enterprise | Quy trình backup |
|---|---|
| Storage engine nâng cấp (.pt) | Dùng built-in `influxdb3` backup/restore |
| Parquet engine, cluster khởi tạo từ 3.10 trở xuống và chưa upgrade | Manual object-storage backup theo thứ tự tài liệu |

Không dùng backup command của engine nâng cấp trên cluster Parquet cũ. Endpoint backup/restore của engine nâng cấp không có trên Parquet engine; có thể trả lỗi 404 hoặc service unavailable tùy endpoint/node.

### 5.2. Backup trên engine nâng cấp

Các lệnh backup/restore cần:

- Cluster đã dùng storage engine nâng cấp.
- Gọi lệnh trên node chạy compaction, bao gồm node `mode=all`.
- Admin token hoặc admin user.

Tạo full backup:

```bash
influxdb3 create backup --name base
influxdb3 status backup --name base
```

Backup chạy bất đồng bộ. Chỉ tạo backup con khi backup cha có trạng thái `completed`.

Tạo incremental chain:

```bash
influxdb3 create backup --name base
influxdb3 status backup --name base

influxdb3 create backup \
  --name inc-1 \
  --incremental \
  --parent base
influxdb3 status backup --name inc-1

influxdb3 create backup \
  --name inc-2 \
  --incremental \
  --parent inc-1
```

Khi restore `inc-2`, InfluxDB đi theo parent chain về full backup và dựng một bản restore hoàn chỉnh. Không cần chạy restore từng mắt xích riêng lẻ.

### 5.3. Backup không nhất thiết chứa write mới nhất

Backup engine nâng cấp chụp dữ liệu đã persist vào object storage. Write còn nằm trong memory và chưa flush vào WAL sẽ không có trong backup. Để giảm cửa sổ dữ liệu chưa persist, giữ hành vi write mặc định `no_sync=false`, tức server xác nhận write sau khi WAL persistence hoàn tất.

Trong InfluxDB 3.12.3 trở lên, compactor tạm dừng file delete khi backup đang chạy để không xóa file mà backup vẫn cần copy. Nếu backup không hoàn tất, delete được tiếp tục sau khoảng 5 phút. Nếu backup không gia hạn được hold trong object storage, job có thể fail với `backup hold lapsed`. Có metric `influxdb3_compactor_backup_deletes_held` để quan sát trạng thái hold.

Đây là bảo vệ ở cấp compactor của phiên bản tương ứng; không thay thế việc theo dõi trạng thái backup và kiểm tra backup hoàn tất.

### 5.4. Xóa backup và quan hệ phụ thuộc incremental

Liệt kê backup:

```bash
influxdb3 show backups
```

Kiểm tra trạng thái:

```bash
influxdb3 status backup --name inc-2
```

Xóa backup:

```bash
influxdb3 delete backup --name base
```

Với incremental backup, nếu xóa một incremental parent kèm flag `--incremental`, các incremental backup con phụ thuộc vào nó cũng bị xóa:

```bash
influxdb3 delete backup \
  --name inc-1 \
  --incremental
```

Lệnh trên có thể xóa cả `inc-1` và `inc-2` trong ví dụ. Trước khi xóa, lập sơ đồ backup chain và xác định mọi restore point còn cần thiết. Không áp dụng lifecycle expiration theo ngày một cách độc lập lên từng thư mục incremental nếu chưa xét parent/child dependency.

### 5.5. Restore là point-in-time rollback

Restore từ full hoặc incremental:

```bash
influxdb3 create restore --backup base

# Hoặc restore từ incremental; parent chain được xử lý tự động
influxdb3 create restore --backup inc-2

influxdb3 status restore
```

Restore là rollback về trạng thái tại backup, không phải merge cộng thêm dữ liệu cũ vào trạng thái hiện tại. Restore cập nhật catalog, file và WAL watermark để tránh restart replay các write đã bị rollback.

Restore không nhất thiết dọn ngay mọi object được tạo sau backup:

- Snapshot, Gen0, WAL PachaTree và checkpoint mới hơn có thể bị loại trong quy trình restore.
- Một số file run-set đã compact sau backup có thể còn trong object storage nhưng không còn được catalog sau restore.
- Các object không còn tham chiếu có thể được thu hồi bởi garbage collection/orphan sweep sau đó.

Tài liệu hiện hành cảnh báo backup chưa bao gồm row-delete state files trong object storage và row-delete state có thể tồn tại qua một lần restore. Đây là chi tiết phụ thuộc phiên bản và storage engine; hãy kiểm tra release notes và thử restore trên bản sao dữ liệu đại diện. Nếu yêu cầu xóa dữ liệu vì pháp lý hoặc quyền riêng tư, không coi backup/restore là bằng chứng dữ liệu đã bị xóa vĩnh viễn.

## 6. Enterprise Parquet engine: backup thủ công

Cluster Enterprise khởi tạo từ 3.10 trở xuống và chưa chạy storage engine upgrade vẫn dùng Parquet engine. Với cluster này, backup thủ công phải bảo toàn cả cluster catalog, node data và compactor metadata.

Thứ tự được tài liệu hướng dẫn:

1. Thư mục compactor node: `cs`, `cd`, `c`.
2. `snapshots`, `dbs`, `wal` của tất cả node.
3. Cluster catalog, `_catalog_checkpoint` và enterprise configuration file.
4. License files nếu có.

Thực hiện trong downtime hoặc tải thấp để giảm nguy cơ tạo bản sao không nhất quán. Không chỉ sao chép riêng thư mục `dbs`; snapshot, WAL, catalog và compactor metadata có quan hệ với nhau.

Sau khi copy, ghi nhận:

- Cluster ID và toàn bộ node ID.
- Engine là Parquet và version chính xác.
- Thời điểm bắt đầu/kết thúc backup.
- Object count và tổng dung lượng của từng prefix.
- Kết quả kiểm tra manifest/checksum nếu công cụ lưu trữ hỗ trợ.
- Kết quả restore thử trên môi trường tách biệt.

Khi restore Parquet engine, dừng toàn bộ node và khôi phục theo thứ tự riêng:

1. Cluster catalog và checkpoint.
2. Enterprise configuration cùng license files.
3. Thư mục snapshots, dbs và wal của tất cả node.
4. Các thư mục compactor cs, cd và c.

Sau đó khởi động data nodes trước, compactor node sau. Restore ghi đè trạng thái hiện tại; không dùng bucket đích đang chứa dữ liệu cần giữ.

## 7. Quản lý object storage an toàn

### 7.1. Không áp dụng lifecycle expiration lên prefix dữ liệu đang hoạt động

InfluxDB quản lý vòng đời file dữ liệu, WAL, snapshot, catalog và compaction. Nếu đặt object lifecycle rule xóa object sau 30 ngày trên toàn bộ bucket live, provider có thể xóa file mà InfluxDB vẫn tham chiếu.

Các prefix cần được bảo vệ theo cấu trúc engine:

| Prefix / loại object | Chủ thể quản lý vòng đời |
|---|---|
| `node_id/wal/` | InfluxDB WAL/recovery |
| `node_id/snapshots/` | InfluxDB snapshot/persistence |
| `node_id/dbs/` | InfluxDB data files và retention/compaction |
| `cluster_id/catalog/`, checkpoint | InfluxDB catalog |
| Compactor run sets, indexes, generation details | InfluxDB compactor |
| Backup prefix ở bucket/prefix riêng | Backup retention policy của tổ chức |
| Object versions của bucket live | Object-store versioning policy, phải tương thích nhu cầu recovery |

Không để lifecycle rule của cloud provider xóa object hiện hành trong prefix live chỉ vì `LastModified` đã cũ. File dữ liệu có thể là immutable nhưng vẫn đang được catalog/checkpoint tham chiếu.

### 7.2. Tách bucket hoặc prefix backup

Thiết kế đơn giản và dễ kiểm soát:

```text
Bucket: influxdb-live
  └── <cluster-or-node-id>/...
      ├── catalog/
      ├── wal/
      ├── snapshots/
      ├── dbs/
      └── compactor files

Bucket: influxdb-backup
  └── <cluster-id>/backups/
      ├── daily-full-2026-12-01/
      ├── daily-full-2026-12-02/
      ├── monthly-full-2026-12/
      └── incremental-chains/
```

Bucket backup nên có quyền ghi riêng, quyền xóa hạn chế, audit log và lifecycle policy độc lập. Tốt hơn nữa là dùng account/project khác với object store live để một lỗi credential hoặc lệnh xóa nhầm không xóa cả nguồn lẫn backup.

### 7.3. Lifecycle của backup phải hiểu dependency

Ví dụ retention backup:

| Loại backup | Chính sách minh họa | Ghi chú |
|---|---|---|
| Full hằng ngày | Giữ 14 ngày | Có thể xóa khi hết hạn nếu không có incremental con cần giữ |
| Full hằng tuần | Giữ 8 tuần | Phục vụ phục hồi theo tuần |
| Full hằng tháng | Giữ 13 tháng | Phục vụ audit/đối chiếu dài hạn |
| Incremental | Giữ đến khi hết hạn cả chain | Không xóa parent khi child vẫn cần |
| Object version | 1–2 ngày hoặc theo nhu cầu | Cửa sổ khôi phục sự cố ngắn, không thay backup |

Đây là ví dụ chính sách, không phải giá trị mặc định InfluxDB. Chọn theo RPO, RTO, yêu cầu pháp lý, chi phí và khả năng restore thực tế.

Nếu dùng incremental backup chain:

- Ghi lại full backup gốc và toàn bộ quan hệ parent/child.
- Chỉ xóa chain khi tất cả restore point trong chain đã hết thời hạn giữ.
- Không để lifecycle xóa một parent trong khi incremental backup còn cần parent đó.
- Ưu tiên lệnh xóa backup của InfluxDB Enterprise để cập nhật manifest/metadata chain đúng cách.
- Nếu dùng object lifecycle ngoài, cần xác minh cơ chế backup catalog có được cập nhật tương ứng hay không; không xóa file trực tiếp chỉ dựa trên ngày tạo.

### 7.4. Object versioning, soft delete và backup

Object versioning/soft delete có thể giúp khôi phục object bị ghi đè hoặc xóa nhầm. Tài liệu Core/Enterprise gợi ý cửa sổ versioning ngắn, thường 1–2 ngày, như một lớp bảo vệ phụ.

Nhưng versioning không phải backup:

- Nó vẫn nằm trong cùng hệ thống object storage và có thể chịu cùng sự cố account/bucket.
- Compaction tạo object mới theo thời gian; version count và chi phí có thể tăng.
- Xóa object hiện hành có thể để lại noncurrent versions vẫn tính dung lượng.
- Khi có rất nhiều object bị xóa, phục hồi từng version có thể không thực tế.

Vì vậy, dùng versioning cho cửa sổ khôi phục ngắn và backup định kỳ sang bucket/account riêng cho khả năng phục hồi dài hạn.

### 7.5. Phân biệt retention cleanup với orphaned-file cleanup

Trong InfluxDB 3 Enterprise 3.12 với storage engine nâng cấp, có cơ chế orphaned-file cleanup (orphan sweep):

- Chỉ chạy trên primary compactor.
- Tìm compacted output file không còn được published checkpoint hoặc công việc đang chạy tham chiếu.
- Không coi WAL, catalog, ingest snapshot, import staging, compactor lease hoặc checkpoint là ứng viên xóa.
- Mặc định chạy mỗi 7 ngày.
- Grace period mặc định 24 giờ, giá trị dưới 6 giờ được nâng lên 6 giờ.
- `dry-run` chỉ ghi ứng viên vào audit trail; `armed` đưa ứng viên đã xác nhận vào delete queue.
- Audit trail mặc định giữ 7 ngày.
- Sweep tạm dừng trong khi restore đang chạy.

Ví dụ cấu hình chỉ báo cáo ứng viên:

```bash
influxdb3 serve \
  --compactor-sweep-mode dry-run
```

Kiểm tra các lần sweep:

```bash
influxdb3 debug sweep list
influxdb3 debug sweep report
influxdb3 debug verify-references
```

`verify-references` kiểm tra object được checkpoint mới nhất tham chiếu có còn tồn tại hay không. Đây là bước hữu ích sau sự cố, migration hoặc thao tác cleanup.

Orphan sweep **khác retention**:

- Retention xóa dữ liệu đã vượt thời hạn nghiệp vụ.
- Orphan sweep xóa file compaction không còn được trạng thái đã publish tham chiếu.
- Backup lifecycle xóa bản backup đã hết thời gian lưu.

Không tăng quyền hoặc mở rộng prefix của orphan sweep để thay thế lifecycle backup. Cũng không tự xóa object bị nghi là orphan nếu chưa xác minh bằng công cụ InfluxDB.

## 8. Dữ liệu hết hạn trong backup: điều gì xảy ra khi restore?

### 8.1. Backup cũ có thể làm dữ liệu hết hạn xuất hiện lại

Ví dụ:

1. Ngày 1 tạo backup `base`, chứa dữ liệu từ ngày 1.
2. Database có retention 30 ngày.
3. Ngày 45, dữ liệu ngày 1 đã hết hạn và bị lọc khỏi query.
4. Backup `base` vẫn chứa dữ liệu ngày 1.
5. Nếu restore `base` vào môi trường không có retention tương ứng, dữ liệu ngày 1 có thể xuất hiện lại.

Trước khi restore backup cũ:

- Xác nhận retention period của database/table đích.
- Kiểm tra retention có được lưu trong metadata backup hay cần cấu hình lại.
- Với InfluxDB 3 Core, tạo database đích với retention phù hợp vì Core không cho sửa retention sau khi tạo.
- Với Enterprise, kiểm tra database retention và table override.
- Với InfluxDB 1.x/2.x, xác nhận RP/bucket retention và shard group duration.
- Sau restore, query kiểm tra cutoff và theo dõi retention enforcement/physical cleanup.

### 8.2. Backup không phải bản sao đã được làm sạch theo retention mới

Nếu retention được rút ngắn từ 90 ngày xuống 30 ngày, các backup đã tạo trước khi thay đổi vẫn có thể chứa 90 ngày dữ liệu. Muốn backup tuân thủ thời hạn mới, cần:

1. Chờ database retention áp dụng và cleanup ở nguồn theo engine.
2. Tạo backup mới từ trạng thái đã được xác minh.
3. Xác minh backup mới bằng restore thử và query cutoff.
4. Giữ backup cũ theo policy đã phê duyệt, sau đó xóa bằng công cụ phù hợp khi hết thời hạn.

Không sửa trực tiếp backup file hoặc xóa một số Parquet/TSM object bên trong backup để “lọc” dữ liệu. Cách làm này có thể làm sai manifest, checkpoint, shard metadata hoặc cấu trúc phục hồi.

### 8.3. Yêu cầu xóa dữ liệu và khả năng khôi phục là hai mục tiêu khác nhau

Trong một số quy trình, yêu cầu không chỉ là dữ liệu không còn query được mà là phải xóa khỏi mọi bản sao sau một khoảng thời gian. Khi đó, phải kiểm soát:

- Database đang chạy.
- Full và incremental backups.
- Bản backup copy ở bucket/account khác.
- Object versions và soft-delete retention.
- Export Parquet/CSV, bản sao dùng cho analytics hoặc staging.
- Restore test environment và bản sao DR.

Nếu backup còn trong thời hạn pháp lý phải giữ, cần kiểm soát truy cập, mã hóa và quy trình restore để không vô tình đưa dữ liệu đã xóa trở lại hệ thống đang hoạt động. Khi hết thời hạn lưu backup, xóa cả chain/phiên bản liên quan theo quy trình được phê duyệt.

## 9. Playbook quản lý dữ liệu hết hạn

### Bước 1 — Nhận diện thế hệ và storage engine

Ghi lại:

- InfluxDB 1.x, 2.x hay 3.x.
- Core hay Enterprise.
- InfluxDB 3 Enterprise đang dùng Parquet hay upgraded storage engine.
- Phiên bản chính xác của server và CLI.
- Object storage provider, bucket, prefix và node/cluster ID.

Không chạy lệnh backup/cleanup của engine nâng cấp trên Enterprise Parquet cũ.

### Bước 2 — Xác định retention hiệu lực

| Phiên bản | Kiểm tra |
|---|---|
| 1.x | SHOW RETENTION POLICIES, SHOW SHARDS, cấu hình retention service |
| 2.x | Bucket retention và storage-retention-check-interval; kiểm tra shard group |
| 3 Core | Database retention lúc tạo; Core không cho cập nhật sau đó |
| 3 Enterprise | Database retention, table override, retention enforcement và engine state |

Đừng chỉ đọc thời hạn trong tài liệu thiết kế cũ; kiểm tra cấu hình thực tế của database/bucket/table.

### Bước 3 — Xác định dữ liệu nào đã hết hạn logic

Chọn khoảng thời gian cutoff theo UTC và tính từ timestamp của point. So sánh:

- Dữ liệu mới nhất còn được query.
- Điểm cũ nhất còn được query.
- Query ở khoảng đã vượt retention.
- Số lượng object/file có time range tương ứng.

Trong InfluxDB 3, retention query-time filtering phải được tính đến ngay cả khi object chưa bị xóa.

### Bước 4 — Đợi hoặc kiểm tra physical cleanup

Với 1.x/2.x, kiểm tra retention service và shard group cold state. Với 3.x, kiểm tra retention enforcement, compactor và trạng thái cleanup phù hợp engine. Đối chiếu object storage usage theo nhiều lần đo, không kết luận từ một lần listing.

Với Enterprise upgraded engine 3.12, dùng orphan sweep tools chỉ để xác minh file không còn tham chiếu; không nhầm nó với việc xác nhận retention đã thu hồi toàn bộ dữ liệu hết hạn.

### Bước 5 — Lập danh mục backup

Tạo inventory tối thiểu:

| Trường | Ví dụ |
|---|---|
| Backup name | `daily-20261207` |
| Type | Full / Incremental |
| Parent | `daily-20261206` |
| Created/completed | UTC timestamp |
| Cluster/version | `prod-cluster`, version |
| Storage engine | Parquet / upgraded |
| Retention end date | Ngày được phép xóa |
| Restore test | Pass/Fail và ngày kiểm tra |

Với incremental, phải lưu parent graph. Với manual object-store backup, ghi rõ cluster/node ID, prefix và thứ tự file.

### Bước 6 — Xóa backup bằng công cụ phù hợp

- Enterprise upgraded engine: dùng `influxdb3 delete backup`; với incremental, kiểm tra child chain.
- Core: quản lý backup prefix riêng do quy trình copy tạo ra; chỉ xóa cả bản backup sau khi xác định đúng thư mục/prefix và đã hết retention.
- Enterprise Parquet cũ: quản lý bản sao manual object storage theo backup set đầy đủ.
- InfluxDB 1.x/2.x: quản lý thư mục backup file set bên ngoài server bằng chính sách backup storage.

Không xóa file trong bucket live để làm sạch backup. Không xóa một phần file trong một backup set.

### Bước 7 — Xác minh sau cleanup

- Backup còn lại phải có manifest/parent chain đầy đủ.
- Object backup đã hết hạn không còn ở backup bucket hoặc đã chuyển sang trạng thái archive theo policy.
- Object versions/noncurrent versions được xử lý theo thời hạn đã định.
- Live object prefix vẫn có đủ object được catalog/checkpoint tham chiếu.
- Có thể restore một backup đại diện vào môi trường cô lập.
- Sau restore, retention cutoff và quyền truy cập vẫn đúng.

## 10. Ma trận sự cố thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Query không thấy dữ liệu nhưng bucket vẫn lớn | Retention lọc ở query time; physical cleanup chưa hoàn tất | Theo dõi retention service/compactor và file cleanup |
| Đã giảm retention nhưng dữ liệu cũ chưa biến mất ở 1.x/2.x | Enforcement chạy theo chu kỳ; shard group phải hết toàn khoảng | Kiểm tra check interval, shard group duration và trạng thái cold |
| Backfill dữ liệu cũ làm shard chưa bị xóa | Shard group chuyển thành active/hot | Đợi shard cold rồi kiểm tra enforcement cycle |
| Backup cũ vẫn chứa điểm hết hạn | Backup là bản sao độc lập, không được rewrite theo RP mới | Đặt backup lifecycle riêng |
| Restore làm dữ liệu cũ xuất hiện lại | Backup được tạo trước cutoff hoặc đích không có retention tương ứng | Kiểm tra và áp dụng retention đúng trước/sau restore |
| Bucket live giảm dung lượng bất thường | Lifecycle rule xóa object InfluxDB còn tham chiếu | Dừng rule xóa, kiểm tra checkpoint/manifest, phục hồi từ backup |
| Backup incremental không restore được | Parent hoặc child chain bị xóa ngoài thứ tự | Kiểm tra graph và dùng lệnh delete backup có hiểu chain |
| Xóa parent làm mất nhiều backup hơn dự kiến | Lệnh xóa incremental kèm --incremental xóa cả descendants | Inventory chain trước khi xóa |
| Backup Enterprise không chạy | Đang dùng Parquet engine hoặc gọi trên query-only/ingest-only node | Xác nhận engine nâng cấp và gọi compactor node |
| Backup thiếu write mới nhất | Write chưa persist vào object storage/WAL khi backup bắt đầu | Kiểm tra no_sync, trạng thái backup và write durability |
| Restore để lại nhiều object trong bucket | Object đã compact sau backup không còn được catalog tham chiếu, chờ garbage collection | Kiểm tra restore state và orphan sweep; không xóa thủ công |
| File mồ côi vẫn chiếm dung lượng | Compaction job thất bại hoặc chưa chạy orphan sweep | Dùng debug sweep report và verify-references |
| Orphan sweep báo ứng viên không mong đợi | Grace/capture window hoặc trạng thái object store cần kiểm tra | Chạy dry-run, xem audit trail trước khi armed |
| Versioned bucket không giảm dung lượng sau delete | Noncurrent object versions vẫn được giữ | Kiểm tra version lifecycle riêng |
| Backup copy không nhất quán | Copy object khi server đang hoạt động hoặc sai thứ tự | Làm theo backup order chính thức, ưu tiên downtime/low load |
| Không restore được backup 1.x theo time range mong muốn | Backup chọn shard nguyên vẹn, không cắt từng point | Kiểm tra shard interval và dữ liệu ngoài range có thể được khôi phục |

## 11. Bài thực hành và đáp án

### Bài A — Phân biệt ba thời điểm

Database có retention 30 ngày. Backup full được tạo ngày 1 và vẫn còn ở bucket backup ngày 45. Dữ liệu ngày 1 có còn trong backup không?

**Đáp án:** Có thể còn. Retention database không sửa backup đã tạo. Phải áp dụng backup lifecycle riêng và kiểm tra nội dung backup khi cần.

### Bài B — Vì sao dung lượng chưa giảm?

InfluxDB 2.x bucket retention giảm từ 90 ngày xuống 7 ngày nhưng disk vẫn chứa dữ liệu cũ.

**Đáp án:** Retention service mặc định chạy mỗi 30 phút; nó xóa shard group nguyên vẹn chứ không cắt point. Shard group cũ có thể còn time range chưa hết hoặc đang hot do backfill. Kiểm tra service, shard group duration và cold state.

### Bài C — Chọn cấu hình InfluxDB 3

Một database Core được tạo với retention `30d`. Sau hai tuần, nhóm vận hành muốn đổi thành `7d`.

**Đáp án:** Core không cho cập nhật retention sau khi tạo database. Cần tạo database mới với `7d` và migrate dữ liệu theo kế hoạch.

### Bài D — Xóa incremental backup

Backup chain là `base → inc-1 → inc-2 → inc-3`. Muốn xóa `inc-1` và mọi backup con phụ thuộc vào nó.

**Đáp án:**

```bash
influxdb3 delete backup \
  --name inc-1 \
  --incremental
```

Lệnh này xóa `inc-1` cùng `inc-2`, `inc-3`. Chỉ chạy sau khi xác nhận các restore point đó không còn cần giữ.

### Bài E — Chọn object lifecycle

Một bucket đang dùng cho InfluxDB 3 Core chứa `wal/`, `snapshots/`, `catalog/` và `dbs/`. Có nên đặt rule xóa mọi object sau 30 ngày?

**Đáp án:** Không. Các object này thuộc vòng đời storage engine; xóa theo tuổi object có thể làm database mất dữ liệu hoặc không khởi động/khôi phục được. Tạo bucket/prefix backup riêng và chỉ áp dụng lifecycle lên backup set đã được kiểm tra.

### Bài F — Orphan sweep và retention

Một file `.pt` không còn được checkpoint tham chiếu. Một file khác vẫn được tham chiếu nhưng chứa point đã vượt retention. Hai file có được xử lý bởi cùng một cơ chế không?

**Đáp án:** Không nhất thiết. Orphan sweep xử lý file compaction không còn được tham chiếu; retention enforcement/compaction xử lý dữ liệu hết hạn theo chính sách. Cần kiểm tra từng trạng thái qua công cụ đúng của engine.

## 12. Checklist production

- [ ] Đã ghi rõ InfluxDB version, edition và storage engine.
- [ ] Đã xác định retention hiệu lực của từng database/bucket/table.
- [ ] Đã hiểu retention 1.x/2.x xóa shard group, không xóa từng point.
- [ ] Đã tính đến backfill/hot shard và enforcement interval.
- [ ] Đã phân biệt retention query-time với physical deletion trong InfluxDB 3.
- [ ] Core database retention được đặt đúng khi tạo vì không thể sửa sau đó.
- [ ] Enterprise table retention override đã được kiểm tra.
- [ ] Backup policy có thời hạn riêng và không phụ thuộc retention database.
- [ ] Full/incremental backup chain có inventory và parent graph.
- [ ] Backup chỉ được xóa sau khi hết thời hạn và không còn child phụ thuộc.
- [ ] Core backup dùng thứ tự object copy chính thức.
- [ ] Enterprise Parquet backup có đủ compactor, node data, catalog và checkpoint.
- [ ] Enterprise upgraded backup được tạo trên compactor node và trạng thái là completed.
- [ ] Đã kiểm tra backup có bao gồm write mới nhất cần thiết hay không.
- [ ] Object lifecycle không xóa prefix live của InfluxDB.
- [ ] Object versioning/soft delete có thời hạn và ngân sách riêng.
- [ ] Orphan sweep dùng dry-run để rà trước khi bật armed nếu cần.
- [ ] Đã phân biệt orphan cleanup với retention và backup deletion.
- [ ] Restore thử đã xác minh cutoff, metadata và khả năng query.
- [ ] Có quy trình xử lý dữ liệu hết hạn trong backup khi yêu cầu xóa có tính pháp lý.

## 13. Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — database retention, duration, none, zero-duration và giới hạn không cập nhật retention sau tạo.
2. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/) — cấu trúc object, thứ tự copy/restore, recovery expectations, versioning và periodic backup.
3. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — database/table retention, precedence và physical deletion.
4. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/) — full/incremental backup, restore, dependency chain, Parquet manual backup và object storage.
5. [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/) — list/delete backup, asynchronous jobs và trạng thái.
6. [InfluxDB 3 Enterprise — Orphaned file cleanup](https://docs.influxdata.com/influxdb3/enterprise/admin/orphaned-file-cleanup/) — orphan sweep, grace period, dry-run, audit và verify references.
7. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — enable-retention, compactor và orphan-sweep options.
8. [InfluxDB OSS v2 — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — retention enforcement service và interval.
9. [InfluxDB OSS v2 — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/) — shard-group deletion, cold shard và backfill.
10. [InfluxDB OSS v2 — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — influx backup và backup file set.
11. [InfluxDB 1 OSS — Back up and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/) — portable/legacy backup, time-range backup theo shard và giới hạn WAL/cache.
12. [InfluxDB 1 OSS — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently_encountered_issues/) — shard group duration và thời điểm retention enforcement.
13. [InfluxDB OSS v2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — cấu hình `storage-retention-check-interval`, mặc định 30 phút.
14. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — các sửa lỗi liên quan retention sweep, file index cleanup, backup/restore và compactor.

**Ghi nhớ:** retention của database không tự xóa backup đã tạo. InfluxDB 1.x/2.x thu hồi shard group theo RP/bucket; InfluxDB 3 lọc dữ liệu hết hạn tại query time rồi mới thu hồi vật lý qua retention/compaction. Backup và object version có vòng đời riêng. Không áp dụng lifecycle expiration lên prefix live của InfluxDB; dùng bucket backup riêng, quản lý incremental chain có thứ tự, và xác minh restore cùng cleanup trước khi kết luận dữ liệu đã hết hạn được xóa hoàn toàn.
