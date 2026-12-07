# Sao lưu InfluxDB 3 theo bộ máy, sản phẩm và hướng dẫn được hỗ trợ

> **Chương:** Sao lưu và phục hồi  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Chọn và thực hiện quy trình backup/restore đúng với InfluxDB 3 Core, InfluxDB 3 Enterprise dùng Parquet engine hoặc upgraded storage engine. Bài tập trung vào cấu trúc object storage, thứ tự sao lưu/phục hồi, full/incremental backup, catalog, WAL, snapshot, compactor files, kiểm thử phục hồi và tương thích phiên bản.

## 1. Mục tiêu của backup và recovery

Backup tạo một tập dữ liệu có thể dùng để khôi phục sau lỗi phần cứng, xóa nhầm, hỏng object store, lỗi vận hành hoặc nâng cấp thất bại. Recovery là quy trình đưa dịch vụ và dữ liệu về một trạng thái nhất quán đã xác định. Một lệnh backup chạy xong chưa chứng minh hệ thống có thể phục hồi; chỉ một lần restore thử nghiệm có kiểm tra dữ liệu mới xác nhận được đường phục hồi.

Kế hoạch backup cần gắn với hai mục tiêu:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường tính bằng thời gian từ điểm phục hồi tới thời điểm sự cố.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ về mức có thể vận hành.

Ví dụ, RPO 15 phút có nghĩa tổ chức chấp nhận mất tối đa khoảng 15 phút dữ liệu; RTO 2 giờ có nghĩa mục tiêu là đưa dịch vụ trở lại trong vòng 2 giờ. Đây là mục tiêu nghiệp vụ, không phải bảo đảm mặc định của InfluxDB.

Không chọn chu kỳ backup chỉ theo dung lượng dữ liệu. Hãy tính thêm thời gian copy object, tốc độ thay đổi dữ liệu, retention, thời gian restore, số node, catalog size và khả năng object store.

## 2. Chọn đúng quy trình theo edition và storage engine

Đây là quyết định đầu tiên. InfluxDB 3 có các quy trình khác nhau; không dùng một lệnh hoặc một thứ tự copy chung cho tất cả triển khai.

| Sản phẩm / engine | Quy trình được hỗ trợ | Ghi chú |
| --- | --- | --- |
| InfluxDB 3 Core | Manual object-storage backup/restore | Core không có built-in backup/restore commands |
| InfluxDB 3 Enterprise — Parquet engine | Manual object-storage procedure | Dành cho cluster khởi tạo trên 3.10 trở về trước và chưa chạy storage engine upgrade |
| InfluxDB 3 Enterprise — upgraded storage engine | Built-in influxdb3 backup/restore CLI và API | Cần chạy trên node có compaction và xác thực admin |

Enterprise cluster mới mặc định dùng upgraded storage engine từ 3.11. Cluster cũ đã khởi tạo trên 3.10 hoặc trước đó tiếp tục dùng Parquet engine cho tới khi chạy storage engine upgrade bằng tùy chọn --upgrade-pacha-tree. Nâng binary lên bản mới không tự chuyển cluster cũ sang engine mới.

Trước khi sao lưu, ghi nhận version đầy đủ, edition, storage engine, node ID của từng node, cluster ID, node có vai trò compactor, object store provider, bucket/container, prefix và cơ chế credential dùng để đọc/ghi backup.

Nếu không xác định được engine, dừng trước khi chọn quy trình. Dùng sai thủ tục có thể bỏ sót catalog, node files hoặc compactor metadata.

## 3. Những gì cần được bảo vệ

### 3.1. Data files và metadata

InfluxDB 3 lưu dữ liệu và metadata vào object storage. Tùy engine, các thành phần quan trọng gồm:

| Thành phần | Vai trò | Vì sao cần backup |
| --- | --- | --- |
| Catalog checkpoint | Điểm checkpoint của metadata | Giúp dựng lại trạng thái catalog nhất quán |
| Catalog logs | Ghi các thay đổi metadata | Khôi phục database, table, schema và node state |
| WAL | Chứa write đã được ghi vào write-ahead log | Bảo toàn dữ liệu mới hơn snapshot |
| Snapshots | Metadata/tập hợp file đã persist | Xác định tập dữ liệu Parquet hoặc snapshot cần đọc |
| Database files | Parquet files hoặc file của upgraded engine | Chứa dữ liệu time-series |
| Compactor state | Compaction summary/detail, generation và run metadata | Cần cho Enterprise Parquet-engine cluster |
| License/config files | License và cấu hình Enterprise theo cấu trúc object store | Cần để dựng lại cluster đúng sản phẩm/quyền sử dụng |

### 3.2. Cấu trúc Core và Parquet engine

Trong Core, mỗi node có một prefix gốc:

~~~text
<node_id>/
  _catalog_checkpoint
  catalog/
  wal/
  snapshots/
  dbs/
    <database>/<table>/<date>/
      *.parquet
  table-snapshots/
~~~

Thư mục table-snapshots/ được tái tạo khi server restart và là phần tùy chọn trong backup. Tài liệu Core khuyến nghị bỏ qua thư mục này để giảm dung lượng backup. Các thành phần cốt lõi cần giữ là snapshots, dbs, wal, catalog và _catalog_checkpoint.

### 3.3. Cấu trúc Enterprise Parquet engine

Enterprise Parquet engine có thêm cluster-level metadata và thư mục của compactor node:

~~~text
<cluster_id>/
  _catalog_checkpoint
  catalog/
  enterprise
  commercial_license        # nếu có
  trial_or_home_license     # nếu có

<node_id>/
  snapshots/
  dbs/
  wal/

<compactor_node_id>/
  cs/                       # compaction summary
  cd/                       # compaction detail
  c/                        # generation detail và Parquet files
~~~

Backup Enterprise Parquet phải bao gồm các thư mục compactor (cs, cd, c), dữ liệu của tất cả node, cluster catalog/checkpoint và license files có tồn tại. Chỉ copy dbs/ là chưa đủ để phục hồi cluster.

### 3.4. Upgraded storage engine

Enterprise upgraded engine có thêm WAL, snapshots, Gen0, run sets, checkpoints và các file định dạng .pt. Built-in backup engine quản lý quan hệ giữa các file và checkpoint. Không tự viết script chỉ copy vài prefix .pt rồi xem đó là backup nhất quán; dùng CLI/API backup/restore được hỗ trợ.

## 4. Quy tắc nhất quán và thời điểm backup

Backup phải đại diện cho một trạng thái có thể đọc được. Với manual object-storage backup, copy từng prefix trong khi server liên tục ghi có thể tạo một tập file thuộc các thời điểm khác nhau.

Thực hành:

1. Lên lịch backup vào thời gian downtime hoặc tải thấp nếu có thể.
2. Với manual restore/backup cần nhất quán chặt, dùng cửa sổ bảo trì và dừng dịch vụ/cluster theo đúng procedure của engine.
3. Với Enterprise upgraded engine, dùng built-in backup trên compactor node; không thay bằng việc copy thủ công các file đang được compactor quản lý.
4. Giữ nguyên node ID, cluster ID và cấu trúc prefix trong bản sao.
5. Ghi lại thời điểm bắt đầu/kết thúc, engine, version, backup ID/name, object count và tổng bytes.

Object store dùng cho InfluxDB 3 cần đáp ứng consistency semantics mà sản phẩm dựa vào, gồm strong read-after-write, strong list-after-write và conditional PUT. Một bản sao ở backend không đáp ứng semantics này có thể thiếu object mới hoặc catalog không nhất quán.

## 5. InfluxDB 3 Core: manual backup

### 5.1. Các giới hạn cần biết

InfluxDB 3 Core không cung cấp lệnh backup/restore tích hợp. Backup được thực hiện bằng cách copy object-storage files theo thứ tự được tài liệu hóa. Quy trình áp dụng cho filesystem, S3/S3-compatible như MinIO, Azure Blob Storage và Google Cloud Storage; không áp dụng cho memory-based object store.

Tài liệu khuyến nghị thực hiện vào downtime hoặc thời điểm tải thấp để giảm nguy cơ tạo backup không nhất quán. Với Core, recovery sẽ về một consistent point tương ứng snapshot mới nhất có trong backup.

### 5.2. Thứ tự backup

Copy theo thứ tự sau:

1. node_id/snapshots/
2. node_id/dbs/
3. node_id/wal/
4. node_id/catalog/
5. node_id/_catalog_checkpoint

Thứ tự này là thứ tự backup, không phải thứ tự restore. Khi restore, thực hiện theo thứ tự ngược được nêu ở phần 6.

### 5.3. Backup từ filesystem

Ví dụ shell cho một node Core dùng local data directory:

~~~bash
NODE_ID="node0"
DATA_DIR="/var/lib/influxdb3"
BACKUP_DIR="/backup/influxdb3-core-20261207"

mkdir -p "$BACKUP_DIR/$NODE_ID"

# 1. Snapshots
cp -a "$DATA_DIR/$NODE_ID/snapshots" "$BACKUP_DIR/$NODE_ID/"

# 2. Parquet database files
cp -a "$DATA_DIR/$NODE_ID/dbs" "$BACKUP_DIR/$NODE_ID/"

# 3. WAL
cp -a "$DATA_DIR/$NODE_ID/wal" "$BACKUP_DIR/$NODE_ID/"

# 4. Catalog logs
cp -a "$DATA_DIR/$NODE_ID/catalog" "$BACKUP_DIR/$NODE_ID/"

# 5. Catalog checkpoint
cp -a "$DATA_DIR/$NODE_ID/_catalog_checkpoint" "$BACKUP_DIR/$NODE_ID/"
~~~

Thay NODE_ID, DATA_DIR và backup path bằng giá trị của deployment. Script minh họa không tự dừng service; người vận hành phải phối hợp cửa sổ bảo trì và dừng/đóng băng ghi theo quy trình triển khai trước khi copy nếu cần nhất quán chặt.

### 5.4. Backup từ S3

Ví dụ copy sang bucket backup riêng:

~~~bash
NODE_ID="node0"
SOURCE_BUCKET="influxdb-primary"
BACKUP_BUCKET="influxdb-backups"
BACKUP_PREFIX="core-20261207"

# 1. Snapshots
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/snapshots/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/snapshots/"

# 2. Database files
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/dbs/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/dbs/"

# 3. WAL
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/wal/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/wal/"

# 4. Catalog
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/catalog/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/catalog/"

# 5. Catalog checkpoint
aws s3 cp "s3://$SOURCE_BUCKET/$NODE_ID/_catalog_checkpoint" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/_catalog_checkpoint"
~~~

Không dùng --delete trong lệnh đồng bộ backup thông thường. Mỗi lần backup nên có prefix riêng, quyền ghi hạn chế và retention rõ ràng để tránh một lần chạy nhầm xóa bản backup cũ.

### 5.5. Kiểm tra bản sao

Sau khi copy:

- Xác nhận năm thành phần đã có trong prefix backup.
- So sánh số object và tổng bytes theo từng thư mục.
- Ghi lại thời điểm, node ID, backup prefix và log lỗi của provider.
- Kiểm tra quyền đọc backup từ principal phục hồi, không chỉ quyền ghi của job backup.
- Thực hiện restore thử trên bucket/data directory riêng.

Số object và tổng bytes giống nguồn là kiểm tra sơ bộ, không thay thế restore test.

## 6. InfluxDB 3 Core: manual restore

### 6.1. Thứ tự restore

Restore theo thứ tự sau, ngược với backup:

1. _catalog_checkpoint
2. catalog/
3. wal/
4. dbs/
5. snapshots/

### 6.2. Quy trình filesystem

Restore ghi đè dữ liệu hiện tại. Luôn xác nhận đúng backup và target trước khi thao tác.

1. Dừng InfluxDB 3 Core bằng systemd, Docker hoặc orchestration đang sử dụng.
2. Xác nhận node ID và data directory đúng.
3. Chuẩn bị target trống hoặc vùng dữ liệu đã được xử lý theo kế hoạch restore.
4. Copy file theo thứ tự checkpoint, catalog, WAL, dbs, snapshots.
5. Khôi phục ownership/permission cho user chạy InfluxDB.
6. Khởi động lại Core và kiểm tra health, database/table và query.

Ví dụ copy vào target filesystem riêng:

~~~bash
NODE_ID="node0"
BACKUP_DIR="/backup/influxdb3-core-20261207/$NODE_ID"
DATA_DIR="/srv/restore/influxdb3"
TARGET="$DATA_DIR/$NODE_ID"

mkdir -p "$TARGET"

# 1. Catalog checkpoint
cp -a "$BACKUP_DIR/_catalog_checkpoint" "$TARGET/"

# 2. Catalog
cp -a "$BACKUP_DIR/catalog" "$TARGET/"

# 3. WAL
cp -a "$BACKUP_DIR/wal" "$TARGET/"

# 4. Database files
cp -a "$BACKUP_DIR/dbs" "$TARGET/"

# 5. Snapshots
cp -a "$BACKUP_DIR/snapshots" "$TARGET/"

# Set owner to the service account used by this deployment
chown -R influxdb:influxdb "$TARGET"
~~~

Đây là ví dụ copy vào vùng target riêng. Việc thay thế data directory production phải do runbook triển khai quy định; không chạy rm -rf hoặc xóa prefix object store nếu chưa xác minh target và có kế hoạch phục hồi.

### 6.3. Restore vào object store

Khi restore từ S3, copy backup vào target bucket/prefix đã chuẩn bị, giữ nguyên node ID và cấu trúc thư mục. Dừng Core trước khi thay object. Nếu target là bucket đang chứa dữ liệu hiện tại, cần xử lý dữ liệu cũ theo runbook riêng; không trộn file của backup với object mới hơn mà không hiểu semantics.

### 6.4. Recovery point và dữ liệu có thể mất

Recovery thành công tới một consistent point tương ứng snapshot mới nhất có trong backup. Dữ liệu được ghi sau snapshot có thể không còn nếu WAL tương ứng đã bị xóa sau thời điểm backup. Parquet files không được snapshot tham chiếu sẽ bị bỏ qua khi phục hồi.

Vì vậy, backup Core không đồng nghĩa mọi write vừa được ACK đều chắc chắn có trong bản sao thủ công. Cần kiểm tra persistence/WAL timing và chọn backup window phù hợp RPO.

### 6.5. Table snapshots và object versioning

Thư mục table-snapshots/ được tái tạo sau restart, không bắt buộc backup. Bỏ qua thư mục này giúp giảm bytes và thời gian copy.

Object versioning hoặc soft delete có thể giúp phục hồi object bị xóa nhầm trong thời gian ngắn, nhưng không thay thế backup định kỳ sang bucket/account riêng. Versioning có thể tăng chi phí khi compaction tạo Parquet files mới; đặt retention ngắn theo mục tiêu recovery.

## 7. InfluxDB 3 Enterprise trên Parquet engine: manual backup

### 7.1. Khi nào dùng?

Dùng manual procedure khi Enterprise cluster khởi tạo trên 3.10 hoặc cũ hơn và chưa chạy storage engine upgrade bằng --upgrade-pacha-tree. Cluster đó vẫn dùng Parquet engine ngay cả khi binary đã được nâng lên version mới hơn.

Quy trình khác Core vì cluster có cluster ID, nhiều data nodes, compactor node, compactor files và license/config files.

### 7.2. Thứ tự backup

Theo tài liệu Enterprise, copy theo thứ tự:

1. Thư mục compactor node: cs/, cd/, c/.
2. Tất cả node directories: snapshots/, dbs/, wal/.
3. Cluster catalog và _catalog_checkpoint, kèm file enterprise.
4. License files nếu tồn tại: commercial_license, trial_or_home_license.

Không bỏ sót compactor node trong danh sách node cần backup; node này vừa có dữ liệu node vừa có thư mục compactor riêng.

### 7.3. Ma trận file cần sao lưu

| Prefix | File/directory | Phạm vi |
| --- | --- | --- |
| compactor_node_id/ | cs/, cd/, c/ | Chỉ compactor node |
| node_id/ | snapshots/, dbs/, wal/ | Tất cả data nodes và compactor node |
| cluster_id/ | catalog/, _catalog_checkpoint, enterprise | Cluster metadata/config |
| cluster_id/ | commercial_license, trial_or_home_license | Nếu file tồn tại |

### 7.4. Ví dụ copy từ S3

Ví dụ dùng biến đại diện cho cluster, compactor và data nodes:

~~~bash
CLUSTER_ID="cluster-a"
COMPACTOR_NODE="compactor-01"
SOURCE_BUCKET="influxdb-enterprise"
BACKUP_BUCKET="influxdb-backups"
BACKUP_PREFIX="enterprise-parquet-20261207"

# 1. Compactor directories
for DIR in cs cd c; do
  aws s3 sync "s3://$SOURCE_BUCKET/$COMPACTOR_NODE/$DIR/" \
    "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$COMPACTOR_NODE/$DIR/"
done

# 2. Snapshots, dbs, wal for every data node and compactor
for NODE_ID in ingest-01 query-01 query-02 "$COMPACTOR_NODE"; do
  for DIR in snapshots dbs wal; do
    aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/$DIR/" \
      "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/$DIR/"
  done
done

# 3. Cluster catalog and enterprise configuration
aws s3 sync "s3://$SOURCE_BUCKET/$CLUSTER_ID/catalog/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/catalog/"
aws s3 cp "s3://$SOURCE_BUCKET/$CLUSTER_ID/_catalog_checkpoint" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/_catalog_checkpoint"
aws s3 cp "s3://$SOURCE_BUCKET/$CLUSTER_ID/enterprise" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/enterprise"

# 4. Copy license files if present in the source
# Run each command only when the corresponding source object exists.
aws s3 cp "s3://$SOURCE_BUCKET/$CLUSTER_ID/commercial_license" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/"
aws s3 cp "s3://$SOURCE_BUCKET/$CLUSTER_ID/trial_or_home_license" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/"
~~~

Điều chỉnh node list theo cluster thật. Hai lệnh copy license là tùy chọn; chỉ chạy từng lệnh nếu object tương ứng tồn tại. Không thêm cơ chế bỏ qua mọi lỗi vì có thể che permission error. Ví dụ trên không thay thế quy trình dừng/đóng băng writes và kiểm tra trạng thái cluster; thực hiện trong downtime hoặc tải thấp theo hướng dẫn.

## 8. Enterprise Parquet engine: manual restore

### 8.1. Thứ tự restore

Manual restore ghi đè dữ liệu hiện tại. Thứ tự được tài liệu hóa:

1. Cluster catalog và checkpoint.
2. License files.
3. snapshots/, dbs/, wal/ của tất cả node.
4. cs/, cd/, c/ của compactor node.

### 8.2. Trình tự vận hành

1. Dừng tất cả Enterprise nodes theo orchestration; xác nhận không còn node chạy.
2. Xác định đúng cluster ID, compactor node ID, danh sách node và backup prefix.
3. Chuẩn bị target object store/prefix sạch hoặc data directory target theo runbook.
4. Restore catalog checkpoint, catalog và enterprise config.
5. Restore license files nếu có.
6. Restore snapshots, dbs và wal cho tất cả node.
7. Restore compactor directories cs, cd, c.
8. Khởi động data nodes trước, sau đó khởi động compactor node theo thứ tự hướng dẫn.
9. Kiểm tra node state, database/table visibility, query và ingest.

Không khởi động cluster khi chỉ mới restore một phần node. Metadata cluster và data node files phải thuộc cùng một backup point.

### 8.3. Lưu ý target và node identity

Giữ nguyên cluster ID và node IDs từ bản backup. Nếu chuyển sang object store mới, dùng bucket/prefix đích được chuẩn bị riêng và giữ đúng layout. Không đổi node identity trong lúc restore thủ công; việc đổi identity là một thao tác migration riêng, không phải bước thông thường của backup/restore.

## 9. Enterprise upgraded storage engine: built-in backup

### 9.1. Điều kiện sử dụng

Built-in CLI backup/restore chỉ khả dụng khi cluster dùng upgraded storage engine. Các cluster mới mặc định có engine này; cluster cũ phải chạy storage engine upgrade trước.

Lệnh phải chạy trên node có vai trò compactor, bao gồm node mode=all. Query-only node trả 503 Service Unavailable; ingest-only node trả 404. Cần admin token hoặc admin user.

Không dùng influxdb3 create backup cho Core hoặc Enterprise vẫn dùng Parquet engine. Với Parquet engine, dùng manual object-storage procedure ở phần trước.

### 9.2. Tạo full backup

~~~bash
influxdb3 create backup --name base-20261207
~~~

Nếu bỏ --name, Enterprise tự tạo tên theo UTC timestamp. Lệnh trả về khi backup bắt đầu, không có nghĩa backup đã hoàn tất. Tên backup đã tồn tại sẽ không bị ghi đè trừ khi truyền --force.

Kiểm tra trạng thái:

~~~bash
influxdb3 status backup --name base-20261207
influxdb3 show backups
~~~

Chỉ đánh dấu backup sẵn sàng khi status là completed. Nếu status là in_progress, tiếp tục theo dõi; nếu failed, đọc lỗi và xử lý trước khi tạo incremental backup phụ thuộc vào bản đó.

### 9.3. Tạo incremental backup

Incremental backup chỉ lưu thay đổi kể từ backup cha, giúp giảm thời gian và dung lượng so với full backup:

~~~bash
# Create a full backup first
influxdb3 create backup --name base
influxdb3 status backup --name base

# Create incremental only after parent is completed
influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1

# Continue a chain after each parent is completed
influxdb3 create backup --name inc-2 --incremental --parent inc-1
influxdb3 status backup --name inc-2
~~~

Khi restore từ inc-2, CLI tự đi ngược chuỗi parent về full backup và tạo một restore hoàn chỉnh; không cần tự restore từng link riêng lẻ.

### 9.4. Quản lý backup

| Lệnh | Mục đích |
| --- | --- |
| influxdb3 show backups | Liệt kê backup |
| influxdb3 status backup --name NAME | Xem trạng thái backup |
| influxdb3 cancel backup --name NAME | Hủy backup đang chạy |
| influxdb3 delete backup --name NAME | Xóa backup |
| influxdb3 delete backup --name NAME --incremental | Xóa incremental và mọi incremental con phụ thuộc |

Rất thận trọng với --incremental khi delete: xóa một mắt xích có thể xóa toàn bộ các backup con trong chain. Chính sách retention phải hiểu quan hệ parent/child và giữ lại full backup cần thiết.

### 9.5. Dữ liệu nào được bao gồm?

Built-in backup ghi nhận dữ liệu đã persist vào object storage. Write vẫn còn trong memory và chưa flush vào WAL chưa được đưa vào backup.

Để giảm khoảng dữ liệu chưa được bảo vệ:

- Giữ write behavior mặc định no_sync=false, trong đó server chỉ acknowledge sau khi WAL persistence hoàn tất.
- Không bật no_sync=true cho dữ liệu cần bảo đảm phục hồi nếu chưa đánh giá durability trade-off.
- Đối chiếu ingest rate và WAL/persistence trước khi bắt đầu backup.

Từ 3.12.3, compactor tạm dừng xóa file trong khi backup chạy để tránh xóa file mà backup còn cần copy. Nếu backup dừng không hoàn tất, việc xóa được tiếp tục sau khoảng 5 phút. Nếu không gia hạn được backup hold trong object storage trong 4 phút, backup dừng và báo backup hold lapsed. Metric influxdb3_compactor_backup_deletes_held có giá trị 1 trong lúc file deletion đang được giữ.

## 10. Enterprise upgraded engine: restore và rollback

### 10.1. Bắt đầu restore

~~~bash
influxdb3 create restore --backup base-20261207
influxdb3 status restore
influxdb3 show restores
~~~

Nếu restore từ incremental backup, truyền tên incremental cuối cùng; hệ thống tự đi qua parent chain:

~~~bash
influxdb3 create restore --backup inc-2
influxdb3 status restore
~~~

Restore chạy bất đồng bộ trên live cluster, không cần restart. Chỉ một restore được phép chạy tại một thời điểm trên toàn cluster; request restore đồng thời khác sẽ nhận conflict 409. Theo dõi tới khi status hoàn tất hoặc thất bại.

### 10.2. Restore là point-in-time rollback

Restore không phải merge dữ liệu backup vào dữ liệu hiện tại. Nó đưa catalog và dữ liệu về backup point:

- Catalog được khôi phục và file của backup được copy lại.
- WAL bị truncate về watermark của backup để restart sau đó không replay các write đã bị rollback.
- Các transient/pre-compaction artifacts mới hơn như PachaTree snapshots, Gen0 files, PachaTree WAL và compactor checkpoints mới hơn được loại bỏ.
- Các run-set files đã compaction sau backup và index của chúng có thể vẫn còn trong object storage nhưng không được catalog khôi phục tham chiếu; chúng chờ garbage collection thay vì bị xóa ngay.
- Compactor delete queue mới hơn checkpoint phục hồi bị loại bỏ để tránh cleanup cũ xóa file mà trạng thái đã phục hồi vẫn cần.

Vì vậy, restore có thể làm dữ liệu mới hơn backup point biến mất khỏi trạng thái logic của database, nhưng không có nghĩa mọi object mới hơn đều bị xóa ngay khỏi bucket.

### 10.3. Giới hạn row-delete state

Tài liệu hiện hành lưu ý backup chưa lấy được row-delete state files trong object storage. Vì vậy, một số row delete có thể vẫn tồn tại sau restore. Khi yêu cầu phục hồi chính xác trạng thái xóa dữ liệu, phải kiểm tra caveat này theo version và thử restore với workload có delete trước khi đưa runbook vào production.

### 10.4. Hủy và theo dõi

~~~bash
influxdb3 status restore
influxdb3 show restores
~~~

CLI có lệnh cancel restore để hủy một restore đang chạy. Xem trợ giúp của đúng phiên bản CLI để xác định tham số định danh restore. Chỉ hủy sau khi đã đánh giá trạng thái cluster và hậu quả; không tự động hủy chỉ vì restore chạy lâu. Kiểm tra tiến độ, object-store throughput, compactor health và log trước.

## 11. Enterprise API cho automation

Backup/restore CLI là lựa chọn đơn giản cho vận hành thủ công. Khi cần automation, Enterprise cung cấp API:

| Hành động | Endpoint |
| --- | --- |
| Liệt kê backup | GET /api/v3/enterprise/backup |
| Bắt đầu full backup | POST /api/v3/enterprise/backup |
| Xem một backup | GET /api/v3/enterprise/backup/:name |
| Bắt đầu restore | POST /api/v3/enterprise/restore |
| Liệt kê restore | GET /api/v3/enterprise/restore |
| Xem restore theo ID | GET /api/v3/enterprise/restore/:id |
| Hủy restore | DELETE /api/v3/enterprise/restore/:id |

API yêu cầu admin/operator token hoặc admin user và upgraded storage engine trên compactor node. Bắt đầu backup/restore trả về acknowledgement bất đồng bộ; automation phải poll trạng thái tới completed hoặc failed, không coi HTTP 202 Accepted là hoàn tất.

API backup hiện hỗ trợ full backup. Incremental chain được quản lý qua CLI theo tài liệu hiện hành. CLI status output là human-readable; nếu cần JSON automation, dùng API và poll response schema.

## 12. Disaster recovery sang object store mới

Enterprise upgraded engine hỗ trợ disaster recovery bằng cách copy backup directory cluster_id/backups/name/ sang một object store trống, dùng cùng cluster ID và node IDs với deployment gốc, sau đó restart node(s) theo hướng dẫn.

Các điểm cần giữ:

- Dùng đúng cluster ID và node IDs.
- Destination object store phải được chuẩn bị riêng, tránh trộn với data cũ.
- Copy đúng backup directory và cấu trúc bên trong.
- Bảo đảm credentials, endpoint, region và network policy cho cluster mới.
- Sau khi khởi động, xác nhận node state, license, catalog, database/table và query.

Không xem đây là thao tác chuyển cluster identity. Đổi cluster ID/node ID hoặc thay topology cần quy trình migration khác.

**Lưu ý license Enterprise:** license được ràng buộc với toàn bộ cấu hình object store và cluster ID, không chỉ tên bucket. Với S3, ràng buộc có thể gồm endpoint, bucket, region và cluster ID; với Azure là storage account, container và cluster ID; với GCS là base URL, bucket và cluster ID; với filesystem là đường dẫn chính xác và cluster ID. Khôi phục sang bucket, account, endpoint hoặc cluster khác có thể làm license hiện tại không hợp lệ. Hãy xin/cấp sẵn DR license cho cấu hình đích và liên hệ InfluxData Support khi cần migration sang storage account hoặc cluster khác.

## 13. Tương thích phiên bản và backup trước upgrade

### 13.1. Nâng lên 3.10

Lần khởi động đầu tiên với InfluxDB 3.10 tự nâng catalog format từ v2 lên v3. Binary 3.9.x trở về trước không đọc được catalog mới. Trước upgrade, backup catalog prefix và _catalog_checkpoint; restore chúng là con đường rollback catalog về 3.9.x.

Nếu cluster dùng upgraded storage engine, các file .pt mới cũng không đọc được bởi 3.9.x. Không chỉ backup catalog rồi giả định data file mới tương thích ngược.

### 13.2. Nâng lên 3.12

InfluxDB 3.12 thêm catalog record mà binary 3.11.x không đọc được. Khi feature level mới được commit vào catalog, cluster không thể rollback bằng cách chỉ chạy lại binary 3.11.x.

Trước khi upgrade:

1. Backup toàn bộ catalog/ prefix, bao gồm catalog snapshot và logs trong catalog/v3/.
2. Giữ bản backup đến khi xác nhận không còn nhu cầu rollback.
3. Ghi version, engine, node list và backup ID.
4. Kiểm tra restore catalog backup trên môi trường thử nghiệm nếu rollback là yêu cầu bắt buộc.

Điểm này áp dụng cho cả Core và Enterprise.

### 13.3. Storage engine upgrade

Enterprise cluster Parquet cũ khi chạy --upgrade-pacha-tree chuyển sang upgraded storage engine. Trước migration, tạo backup theo đúng Parquet manual procedure và kiểm tra khả năng restore. Sau khi engine thay đổi, không áp dụng lại Parquet manual backup procedure cho trạng thái upgraded engine; dùng built-in backup/restore.

## 14. Thiết kế chính sách backup

Một chính sách thực tế kết hợp full backup, incremental backup (nếu dùng Enterprise upgraded engine), retention và bản sao tách biệt:

| Thành phần | Quyết định cần ghi rõ |
| --- | --- |
| Backup cadence | Hàng ngày, hàng tuần hoặc theo RPO |
| Full backup | Mốc nền để incremental chain phụ thuộc |
| Incremental cadence | Tần suất thay đổi giữa các full backup |
| Retention | Số ngày/tuần/tháng giữ bản backup |
| Offsite copy | Bucket/account/region riêng |
| Immutability | Object lock hoặc quyền chống xóa nếu provider hỗ trợ |
| Encryption | Mã hóa khi truyền và khi lưu; quản lý key riêng |
| Access | Tách quyền tạo backup, đọc backup và xóa backup |
| Verification | Kiểm tra trạng thái, object count/bytes và checksum nếu có |
| Restore drill | Lịch diễn tập restore và đo RTO thực tế |

Object versioning, soft delete, replication và provider point-in-time recovery là lớp bảo vệ bổ sung. Chúng không thay thế backup độc lập: replication có thể sao chép cả dữ liệu hỏng hoặc lệnh xóa nhầm.

## 15. Kiểm chứng backup và diễn tập restore

### 15.1. Backup validation

Sau mỗi lần chạy:

- Backup job có trạng thái completed, không chỉ started/in_progress.
- Có backup name/ID, thời gian bắt đầu và hoàn tất, engine/version, backup point và cluster/node IDs.
- Số file, tổng bytes và object listing phù hợp với kết quả job.
- Backup principal và restore principal đều có quyền cần thiết.
- Bản sao nằm ở bucket/account tách biệt theo thiết kế.
- Incremental backup có parent tồn tại và parent đã hoàn tất.
- Backup chain chưa bị xóa một mắt xích có các incremental con phụ thuộc.

### 15.2. Restore validation

Diễn tập trên môi trường cô lập:

1. Chọn backup theo mốc RPO.
2. Chuẩn bị target đúng engine/version và object-store type.
3. Restore theo procedure Core, Enterprise Parquet hoặc Enterprise upgraded engine tương ứng.
4. Kiểm tra service health và node state.
5. Kiểm tra database/table/schema và query theo các khoảng thời gian đại diện.
6. So sánh số dòng/points hoặc aggregate với dữ liệu kỳ vọng.
7. Ghi nhận dữ liệu mới nhất nhìn thấy được và phần dữ liệu bị mất so với thời điểm sự cố.
8. Đo thời gian từ lúc bắt đầu restore tới lúc ứng dụng query/write hoạt động.
9. Ghi lại lỗi, thời gian, thao tác thủ công và cập nhật runbook.

### 15.3. Chỉ số RPO/RTO thực tế

RPO thực tế được đo bằng chênh lệch giữa thời điểm dữ liệu mới nhất có thể truy vấn sau restore và thời điểm sự cố. RTO thực tế tính từ lúc kích hoạt recovery tới khi ứng dụng xác nhận database sẵn sàng.

Không dùng thời lượng copy backup làm RTO. RTO còn gồm quyết định incident, cấp quyền, dựng object store/cluster, copy/restore, catalog recovery, startup, validation và chuyển traffic.

## 16. Runbook xử lý sự cố

### 16.1. Backup failed

1. Đọc lỗi từ CLI/API và server log.
2. Kiểm tra đúng engine và node có compactor role nếu dùng built-in Enterprise backup.
3. Kiểm tra admin token/user, object-store permissions, quota và network.
4. Với Enterprise 3.12.3+, kiểm tra backup hold; lỗi backup hold lapsed cho biết không gia hạn được hold trong thời gian yêu cầu.
5. Không đánh dấu backup thành công; sửa nguyên nhân và chạy lại với tên/prefix phù hợp.

### 16.2. Restore không thấy database/table

1. Xác nhận cluster ID, node IDs và backup name.
2. Kiểm tra catalog checkpoint/catalog có thuộc cùng backup không.
3. Kiểm tra đúng restore order của engine.
4. Kiểm tra object-store consistency và quyền đọc.
5. Kiểm tra version tương thích với catalog feature level.
6. Xem log startup/restore trước khi copy lại hoặc xóa object.

### 16.3. Dữ liệu mới nhất bị thiếu

Đối chiếu snapshot timestamp, WAL watermark và backup completion. Với Enterprise built-in backup, write còn trong memory chưa flush vào WAL không nằm trong backup. Với Core manual backup, dữ liệu sau snapshot có thể mất nếu WAL tương ứng không còn trong bản sao.

Không tự ghép WAL từ backup khác vào catalog/snapshot cũ. Các thành phần phải thuộc cùng một recovery point.

### 16.4. Không downgrade được sau upgrade

Kiểm tra catalog feature level. Với 3.12, rollback về 3.11.x yêu cầu restore catalog backup trước upgrade. Với 3.10, catalog v3 không tương thích binary 3.9.x trở về trước. Không chỉ thay binary rồi khởi động lại trên catalog mới.

## 17. Bài lab: tạo backup và phục hồi có kiểm chứng

Lab dùng môi trường thử nghiệm, object store riêng và dữ liệu giả lập. Không thực hiện restore ghi đè lên production.

### Bước 1 — Xác định deployment

Ghi edition, version, storage engine, object-store provider, cluster ID, node IDs và compactor node. Chọn đúng một trong ba quy trình: Core manual, Enterprise Parquet manual hoặc Enterprise upgraded CLI.

### Bước 2 — Tạo dataset thử

Ghi telemetry vào một database/table với time range đã biết. Chạy query tổng hợp để lưu baseline row count/min/max timestamp.

### Bước 3 — Tạo backup

- Core: copy snapshots, dbs, wal, catalog, checkpoint theo đúng thứ tự.
- Enterprise Parquet: copy compactor dirs, mọi node dirs, cluster catalog/checkpoint và license files.
- Enterprise upgraded: tạo full backup bằng CLI, poll status đến completed; sau đó tạo một incremental backup và xác nhận parent chain.

### Bước 4 — Xác minh bản backup

Ghi backup name/prefix, object count, total bytes, thời gian hoàn tất và version. Thử đọc backup bằng principal dành cho restore.

### Bước 5 — Chuẩn bị target riêng

Tạo target filesystem hoặc object store trống, dùng node/cluster identity đúng theo procedure. Không dùng bucket đang chạy production làm lab target.

### Bước 6 — Restore

Thực hiện đúng restore order manual hoặc dùng influxdb3 create restore --backup NAME trên Enterprise upgraded engine. Theo dõi status đến khi hoàn tất.

### Bước 7 — Kiểm tra dữ liệu

Xác nhận database/table xuất hiện, query được time range đã ghi baseline, timestamp mới nhất phù hợp recovery point và ứng dụng đọc dữ liệu bình thường.

### Bước 8 — Đo RPO/RTO

Ghi thời điểm backup, thời điểm restore bắt đầu, thời điểm query sẵn sàng và timestamp dữ liệu mới nhất sau restore. Tính RPO/RTO thực tế.

### Bước 9 — Báo cáo

Lập bảng gồm edition/engine, backup method, backup size, duration, restore duration, RPO, RTO, dữ liệu thiếu, lỗi gặp phải và cải tiến runbook.

## 18. Checklist production

- [ ] Đã xác định đúng InfluxDB 3 Core hay Enterprise.
- [ ] Enterprise đã xác định Parquet engine hay upgraded storage engine.
- [ ] Đã xác nhận version, cluster ID, node IDs và compactor node.
- [ ] Không dùng built-in Enterprise backup cho Core hoặc Parquet engine.
- [ ] Core manual backup copy đúng thứ tự snapshots, dbs, wal, catalog, checkpoint.
- [ ] Core restore copy đúng thứ tự checkpoint, catalog, wal, dbs, snapshots.
- [ ] Enterprise Parquet backup có cs, cd, c; mọi node snapshots/dbs/wal; cluster catalog/checkpoint; license files.
- [ ] Enterprise Parquet restore dừng tất cả node và dùng đúng restore order.
- [ ] Enterprise upgraded backup chạy trên compactor node với admin authentication.
- [ ] Full backup hoàn tất trước khi tạo incremental child.
- [ ] Incremental chain được giữ đầy đủ; xóa chain có đánh giá parent/child.
- [ ] Đã hiểu backup chỉ bao gồm dữ liệu persisted; write chưa flush vào WAL có thể chưa nằm trong backup.
- [ ] Write durability behavior no_sync=false được đánh giá.
- [ ] Với 3.12.3+, đã theo dõi backup hold và metric liên quan.
- [ ] Đã backup catalog trước upgrade 3.10/3.12 theo yêu cầu rollback.
- [ ] Backup nằm ở bucket/account tách biệt và có retention/access control.
- [ ] Không coi versioning/replication là thay thế backup độc lập.
- [ ] Có restore drill định kỳ trên target riêng.
- [ ] RPO/RTO được đo bằng restore thực tế.
- [ ] Có owner và runbook cho backup failure, restore failure và rollback.

## 19. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): cấu trúc object, manual backup/restore order, recovery expectations và object versioning.
2. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): lựa chọn procedure theo engine, CLI backup/restore, incremental chain và manual Parquet procedure.
3. [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/): endpoint automation, asynchronous status và quyền truy cập.
4. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/): upgraded storage engine và Parquet engine.
5. [InfluxDB 3 Enterprise — Upgrade](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/): catalog compatibility, upgrade và rollback caveats.
6. [InfluxDB 3 Core — Upgrade](https://docs.influxdata.com/influxdb3/core/admin/upgrade/): catalog format changes và backup trước upgrade.
7. [InfluxDB 3 Enterprise — Durability internals](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/): write acknowledgement, WAL và persistence.

**Ghi nhớ:** Chọn backup procedure theo edition và storage engine thực tế. Core dùng manual object-storage copy; Enterprise Parquet dùng manual procedure có thêm compactor và cluster files; Enterprise upgraded engine dùng built-in CLI/API. Backup chỉ có giá trị khi hoàn tất, giữ đúng catalog/data relationship và đã được restore thử trên môi trường riêng.
