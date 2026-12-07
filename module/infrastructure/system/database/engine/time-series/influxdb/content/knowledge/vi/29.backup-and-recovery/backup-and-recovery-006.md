# Tính nhất quán giữa WAL, catalog và dữ liệu trong object storage

## Mục tiêu và phạm vi

Trong InfluxDB 3, một backup chỉ khôi phục đúng khi các thành phần mô tả trạng thái database và các thành phần chứa dữ liệu cùng thuộc một trạng thái nhất quán. Sao chép riêng Parquet files, riêng WAL hoặc riêng catalog đều không tạo ra một backup đầy đủ.

Bài học tập trung vào ba thành phần:

- **WAL (Write-Ahead Log):** giữ các write gần nhất đã được flush nhưng chưa nhất thiết được chuyển thành dữ liệu lưu trữ dài hạn.
- **Catalog:** ghi nhận metadata và trạng thái cấu trúc của cluster, database, table, cùng các thay đổi catalog theo trình tự.
- **Object storage:** nơi InfluxDB 3 lưu WAL, snapshot/manifest, Parquet files và catalog; đây là nguồn dữ liệu bền vững mà node dùng khi khởi động và truy vấn.

Nội dung áp dụng cho InfluxDB 3 Core và Enterprise. InfluxDB 1.x/2.x dùng kiến trúc TSM và quy trình backup riêng; không áp dụng trực tiếp cấu trúc WAL/catalog/object storage trong bài này cho hai thế hệ đó.

Sau bài học, bạn có thể giải thích vì sao WAL, catalog và snapshot/Parquet phải được sao lưu cùng nhau; phân biệt dữ liệu đã flush vào WAL với dữ liệu đã snapshot/compact; chọn quy trình backup đúng cho Core, Enterprise Parquet engine và Enterprise upgraded storage engine; kiểm tra backup set và hiểu điểm phục hồi.

## 1. Vì sao cần nhất quán giữa ba thành phần?

Một backup InfluxDB 3 là tập hợp các đối tượng có quan hệ tham chiếu và trình tự:

- Catalog xác định database, table, schema, ID và trạng thái metadata.
- WAL chứa các write mới đã được ghi bền vững nhưng có thể chưa được snapshot.
- Snapshot/manifest mô tả trạng thái dữ liệu đã được persist và những file Parquet thuộc trạng thái đó.
- Parquet files chứa các bản ghi đã được tổ chức để lưu trữ và truy vấn lâu dài.

Catalog và snapshot/manifest giúp server xác định file nào thuộc trạng thái database có thể phục hồi. WAL bổ sung các write gần nhất chưa được snapshot. Backup phải giữ được mối quan hệ giữa catalog, watermark của WAL, snapshot và file dữ liệu.

### 1.1. Điều gì xảy ra nếu thiếu một thành phần?

| Thành phần bị thiếu hoặc lệch phiên bản | Hậu quả có thể xảy ra |
|---|---|
| Catalog quá cũ so với dữ liệu | Table/database hoặc metadata mới không xuất hiện; WAL/file có thể tham chiếu trạng thái mà catalog chưa biết |
| Catalog mới nhưng thiếu WAL | Các write gần đây chưa được snapshot có thể biến mất sau restore |
| Snapshot được sao chép nhưng thiếu Parquet mà snapshot tham chiếu | Metadata chỉ ra dữ liệu đã persist nhưng object chứa dữ liệu không còn |
| Có Parquet nhưng thiếu snapshot reference | File có thể không được đưa vào tập dữ liệu phục hồi; Core bỏ qua Parquet files không có snapshot reference |
| WAL bị cắt ngắn hoặc trộn từ thời điểm khác | Có thể mất write mới, replay sai watermark hoặc tạo trạng thái không tương ứng với catalog |
| Catalog checkpoint và catalog log không cùng một tập | Server có thể dựng lại metadata thiếu hoặc sai thứ tự thay đổi |

Một object store có thể chứa đủ byte của từng file nhưng backup vẫn không nhất quán nếu các file được lấy từ những thời điểm không tương thích. Tính toàn vẹn của từng object không đồng nghĩa tính nhất quán của toàn bộ backup set.

### 1.2. Ví dụ về một backup không nhất quán

Giả sử một ứng dụng tạo database `factory`, table `temperature`, ghi thêm dữ liệu và sau đó hệ thống tạo snapshot:

1. Catalog ghi nhận table `temperature`.
2. WAL nhận các write mới.
3. Snapshot được tạo và Parquet files được ghi vào object storage.
4. Quá trình sao chép lấy catalog trước thay đổi ở bước 1, nhưng lấy snapshot và Parquet sau bước 3.

Kết quả có thể là snapshot và file dữ liệu thuộc một trạng thái mà catalog trong backup chưa mô tả. Ngược lại, nếu catalog đã mới nhưng WAL/snapshot bị bỏ sót, database có thể phục hồi thiếu các write tương ứng.

Quy trình backup phải bảo toàn cả cấu trúc và quan hệ tham chiếu, không chỉ kiểm tra rằng thư mục đích có tồn tại.

## 2. Đường đi của một write trong InfluxDB 3

Hiểu luồng write giúp xác định dữ liệu nào đã an toàn để backup và dữ liệu nào vẫn còn trong bộ nhớ.

```mermaid
flowchart TD
    A["Client gửi write"] --> B["Validate và write buffer trong RAM"]
    B --> C["Flush WAL vào object storage"]
    C --> D["Queryable buffer"]
    D --> E["Snapshot / persistence"]
    E --> F["Parquet hoặc storage files"]
    G["Catalog: metadata và trạng thái"] --- C
    G --- E
    G --- F
    H["Backup set"] --> G
    H --> C
    H --> E
    H --> F
```

### 2.1. Write buffer trong bộ nhớ

InfluxDB kiểm tra dữ liệu đầu vào rồi đưa write vào buffer trong RAM. Ở giai đoạn này, dữ liệu chưa được đảm bảo tồn tại trong object storage. Nếu process hoặc host gặp sự cố trước khi buffer được flush, write chưa được persist có thể bị mất.

Không được coi một write đã được chấp nhận ở tầng ứng dụng là bằng chứng rằng nó đã có mặt trong backup. Cần biết cấu hình acknowledgement và trạng thái flush của server.

### 2.2. WAL persistence

Theo cấu hình mặc định được tài liệu InfluxDB 3 mô tả, write buffer được flush vào WAL khoảng mỗi giây. WAL được ghi vào object storage để dữ liệu gần đây có thể tồn tại qua restart. Sau khi WAL persistence hoàn tất, dữ liệu mới chuyển sang queryable buffer.

Với `no_sync=false` (mặc định), server chỉ xác nhận write sau khi WAL đã được persist. Với `no_sync=true`, server có thể trả lời trước khi WAL persistence hoàn tất. Cách thứ hai giảm độ trễ ghi nhưng mở rộng cửa sổ mất dữ liệu khi process/host gặp sự cố.

Ví dụ gọi write API với hành vi mặc định:

```bash
curl --fail --show-error \
  "http://localhost:8181/api/v3/write_lp?db=sensors&no_sync=false" \
  --data-raw "temperature,site=plant-a value=26.4"
```

Ví dụ này minh họa việc yêu cầu acknowledgement sau WAL persistence. Trong production, dùng HTTPS, token phù hợp và endpoint đúng với deployment.

Nếu ưu tiên độ bền dữ liệu, giữ `no_sync=false` cho write quan trọng. Chỉ dùng `no_sync=true` khi ứng dụng chấp nhận rõ ràng rủi ro mất các write chưa flush.

### 2.3. Snapshot và dữ liệu lưu trữ dài hạn

WAL là vùng chứa write mới. Snapshot/persistence đưa dữ liệu ra khỏi WAL theo cơ chế của storage engine:

- Trên Parquet engine, dữ liệu cũ trong queryable buffer được persist thành Parquet files; snapshot mô tả tập file đã persist.
- Trên Enterprise upgraded storage engine, WAL được chuyển qua snapshot và các thế hệ file của engine nâng cấp, sau đó compactor tổ chức dữ liệu theo các run set.

WAL tail là phần dữ liệu mới nhất vẫn còn ở WAL và chưa được persist vượt ra khỏi WAL. Vì thế, một write có thể đã bền vững trong WAL nhưng chưa xuất hiện trong tập Parquet/compact data.

| Trạng thái | Ý nghĩa |
|---|---|
| Đã nhận vào RAM | Mới được validate và buffer; chưa chắc đã bền vững |
| Đã flush WAL | Đã có bản ghi WAL trong object storage; vẫn cần giữ WAL nếu muốn phục hồi write chưa được snapshot |
| Đã snapshot/compact | Dữ liệu đã được đưa vào trạng thái lưu trữ tương ứng với snapshot/manifest và các file dữ liệu |

## 3. Vai trò của catalog

Catalog là metadata có tính quyết định đối với việc dựng lại database. Nó chứa thông tin cấu trúc và trạng thái mà server cần để hiểu các object dữ liệu thuộc database/table nào, node nào và thứ tự thay đổi catalog ra sao.

Các thành phần catalog thường gặp:

- **Catalog log:** các bản ghi thay đổi catalog được ghi theo trình tự.
- **Catalog snapshot/checkpoint:** trạng thái catalog đã được tổng hợp đến một sequence nhất định, giúp khởi động nhanh hơn.
- **Cluster ID và node ID:** định danh phạm vi lưu trữ và từng node; đường dẫn object thường được tổ chức theo các ID này.

Khi phục hồi, không thể tùy ý lấy checkpoint của một thời điểm rồi ghép với log hoặc WAL của thời điểm khác. Checkpoint và log phải tạo thành một lịch sử có thể replay hợp lệ. Metadata phải khớp với snapshot/manifest và các file mà metadata tham chiếu.

### 3.1. Catalog là nguồn sự thật của metadata

InfluxDB 3 Core và Enterprise dùng object storage làm nguồn sự thật cho catalog state. Catalog write path dùng conditional PUT (PUT-if-not-exists) để tuần tự hóa các lần ghi catalog log. Các node cần nhìn thấy ngay những object được node khác ghi.

Điều này có hai hệ quả vận hành:

1. Không dùng một object store chỉ có eventual consistency nếu nó không đáp ứng các semantics mà InfluxDB yêu cầu.
2. Không tự ý đổi prefix, cluster ID, node ID hoặc cấu trúc catalog trong quá trình copy/restore.

### 3.2. Catalog path thay đổi theo phiên bản

Đường dẫn catalog không nên được hard-code theo một bài hướng dẫn cũ. InfluxDB 3 đã thay đổi định dạng catalog qua các phiên bản:

| Dòng phiên bản | Đường dẫn/định dạng cần chú ý |
|---|---|
| Trước 3.4 | Catalog cũ dùng `catalogs/` và `_catalog_checkpoint` |
| 3.4 đến 3.9 | Catalog v2 dùng `catalog/v2/logs/` và `catalog/v2/snapshot` |
| 3.10 trở đi | Catalog được nâng cấp sang v3; log/snapshot nằm dưới `catalog/v3/` trong prefix `catalog/` |

Trước khi nâng cấp, cần backup đúng catalog format của phiên bản đang chạy. Ví dụ:

- Nâng từ 3.9.x lên 3.10: lưu `catalogs/` và `_catalog_checkpoint` nếu nguồn là định dạng catalog cũ, hoặc `catalog/v2/logs/` và `catalog/v2/snapshot` nếu nguồn đã dùng catalog v2.
- Nâng lên 3.12 từ 3.11.x: backup toàn bộ `{prefix}/catalog/`, bao gồm snapshot catalog và log trong `catalog/v3/`. Đây là dữ liệu cần để rollback về 3.11.x.

Đường dẫn trên là ví dụ theo mốc phiên bản được tài liệu nâng cấp mô tả. Luôn kiểm tra release notes và cấu trúc thực tế của object store trước khi lập script.

### 3.3. Vì sao catalog backup cần được bảo vệ riêng?

Một lần nâng cấp có thể thay đổi catalog feature level hoặc format. Binary cũ có thể không đọc được catalog mới, dù Parquet và WAL vẫn còn nguyên. Khi đó, việc giữ catalog trước nâng cấp là điều kiện để rollback.

Catalog backup phục vụ rollback định dạng/feature level không thay thế full backup dữ liệu. Ngược lại, full backup dữ liệu cũng không loại bỏ yêu cầu lưu một bản catalog rollback riêng trước những lần nâng cấp một chiều.

## 4. Snapshot, WAL và Parquet files tham chiếu lẫn nhau như thế nào?

Trên Parquet engine, snapshot files tổng hợp trạng thái các Parquet files đã persist. Dữ liệu nằm dưới cấu trúc thư mục theo node, database, table và ngày:

```text
<node_id>/
  _catalog_checkpoint
  catalog/
  wal/
  snapshots/
  dbs/
    <db>/
      <table>/
        <date>/
          *.parquet
  table-snapshots/
```

| Thành phần | Vai trò trong phục hồi |
|---|---|
| `wal/` | Các write đã flush vào write-ahead log |
| `snapshots/` | Snapshot/manifest mô tả trạng thái dữ liệu đã persist |
| `dbs/` | Parquet files được snapshot tham chiếu |
| `catalog/` và checkpoint | Metadata và lịch sử catalog cần để dựng lại cấu trúc database |
| `table-snapshots/` | Snapshot theo table có thể được tái tạo khi server restart; không phải thành phần bắt buộc của backup Core |

### 4.1. Snapshot reference quan trọng hơn việc chỉ thấy file Parquet

Khi restore, server dùng snapshot reference để xác định Parquet files thuộc trạng thái được phục hồi. Parquet file không có snapshot reference có thể bị bỏ qua. Vì vậy:

- Không chỉ copy `dbs/` mà bỏ `snapshots/`.
- Không chỉ copy `snapshots/` mà bỏ các Parquet files được tham chiếu.
- Không xóa WAL chỉ vì thấy đã có Parquet files mới hơn; hãy để engine và quy trình backup xác định watermark.
- Không suy ra một thư mục Parquet đầy đủ chỉ từ số lượng file hoặc timestamp của file.

### 4.2. WAL retention và recovery point

WAL có thể được giữ lại trong object storage sau khi flush. Khi dữ liệu đã được snapshot, engine có thể dọn các WAL cũ theo chính sách retention của WAL. Vì vậy, nếu backup snapshot cũ nhưng WAL liên quan đã bị xóa khỏi source trước khi được copy, dữ liệu giữa snapshot đó và trạng thái hiện tại có thể không còn trong backup.

Tài liệu backup của Core và Enterprise mô tả recovery thành công tại một điểm nhất quán tương ứng với snapshot mới nhất có trong backup. Các write sau snapshot đó có thể không hiện diện nếu WAL của chúng đã bị xóa. Parquet files không có snapshot reference cũng bị bỏ qua.

Đây là lý do phải sao lưu snapshot, Parquet và WAL theo cùng một bộ, đồng thời theo dõi độ trễ giữa write, WAL flush và snapshot/compaction.

## 5. Object storage phải đáp ứng consistency semantics

InfluxDB 3 hỗ trợ các backend object storage như filesystem/local directory, Amazon S3 và S3-compatible storage (ví dụ MinIO), Azure Blob Storage và Google Cloud Storage. Quy trình backup object storage không áp dụng cho memory-based object store. Một object store tương thích API S3 chưa chắc đã tương thích về consistency semantics.

### 5.1. Ba yêu cầu tối thiểu

| Semantics | Yêu cầu | Tại sao quan trọng |
|---|---|---|
| Strong read-after-write | `GET` ngay sau một `PUT` thành công phải trả object mới | Node không được đọc catalog/WAL phiên bản cũ sau khi write đã thành công |
| Strong list-after-write | `LIST` ngay sau một `PUT` thành công phải thấy key mới | Node phải phát hiện object mới khi duyệt catalog log hoặc WAL |
| Conditional PUT | PUT-if-not-exists phải serialize các lần tạo cùng key; chỉ một request thành công, request còn lại nhận `AlreadyExists` | Ngăn hai writer cùng tạo catalog log entry cho cùng vị trí |

Nếu backend vi phạm các semantics này, có thể xuất hiện catalog split-brain, stale reads khi node khởi động hoặc cảnh báo trạng thái node bất thường.

### 5.2. Kiểm tra object store trước khi đưa vào production

Trước khi chạy InfluxDB trên S3-compatible storage hoặc MinIO:

1. Xác nhận nhà cung cấp hỗ trợ strong read-after-write và strong list-after-write.
2. Xác nhận conditional PUT có semantics tương ứng với PUT-if-not-exists.
3. Kiểm tra cấu hình endpoint, region, bucket/container và credential.
4. Thử nghiệm khi có nhiều node cùng truy cập catalog.
5. Quan sát log startup, catalog write và các lỗi AlreadyExists, stale state hoặc node-state warning.

Không đánh giá chỉ bằng cách upload một file rồi download lại từ cùng một client. Bài kiểm tra đó chưa chứng minh được conditional PUT và list consistency giữa nhiều node.

### 5.3. Phân biệt object store chính và backup destination

Object store chính là nơi InfluxDB đang vận hành. Backup destination là nơi lưu bản sao độc lập. Có thể dùng cùng nhà cung cấp nhưng nên tách bucket/container/account hoặc vùng quản trị để giảm nguy cơ một thao tác xóa hoặc credential bị lộ ảnh hưởng cả dữ liệu chính lẫn backup.

Khi copy backup, phải giữ nguyên hierarchy của cluster/node và các prefix. Không flatten file, đổi tên node hoặc gộp hai node vào cùng một thư mục.

## 6. Chọn quy trình backup theo Core, Enterprise và storage engine

Không có một quy trình duy nhất áp dụng cho mọi InfluxDB 3 deployment.

| Sản phẩm/engine | Cơ chế backup phù hợp |
|---|---|
| InfluxDB 3 Core | Không có built-in backup/restore CLI; dùng quy trình copy object storage thủ công |
| InfluxDB 3 Enterprise, Parquet engine | Dùng quy trình copy thủ công cho mọi node, compactor và cluster catalog |
| InfluxDB 3 Enterprise, upgraded storage engine | Dùng `influxdb3 create backup` và `influxdb3 create restore` |

InfluxDB 3 Core hiện vẫn sử dụng Parquet engine. Với Enterprise, cluster mới từ 3.11 dùng upgraded storage engine theo mặc định; cluster cũ bắt đầu trên 3.10 hoặc sớm hơn tiếp tục dùng Parquet engine sau khi nâng binary, trừ khi đã chạy storage engine upgrade.

Không quyết định engine chỉ dựa trên số phiên bản của binary. Hãy kiểm tra storage mode được ghi trong catalog và lịch sử upgrade của cluster.

## 7. Backup InfluxDB 3 Core: copy object storage theo thứ tự

InfluxDB 3 Core không có built-in backup/restore commands. Dùng quy trình manual object-storage procedure do InfluxData công bố.

### 7.1. Cấu trúc file cần sao lưu

Với Core, các vị trí được tài liệu backup mô tả gồm:

| Đường dẫn tương đối | Nội dung |
|---|---|
| `<node_id>/_catalog_checkpoint` | Catalog checkpoint |
| `<node_id>/catalog/` | Catalog log |
| `<node_id>/wal/` | WAL files |
| `<node_id>/snapshots/` | Snapshot files |
| `<node_id>/dbs/` | Parquet files |
| `<node_id>/table-snapshots/` | Table snapshots có thể tái tạo; được loại khỏi backup để giảm dung lượng |

Đối chiếu thêm catalog format theo phiên bản ở mục 3.2. Nếu version đang chạy dùng path catalog khác, phải backup đúng path đang có và đúng path được release notes chỉ định.

### 7.2. Thứ tự backup được khuyến nghị

Copy lần lượt:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

Thứ tự này giúp giảm nguy cơ backup set có catalog/checkpoint tham chiếu đến dữ liệu chưa được copy. Thực hiện trong downtime hoặc thời điểm tải thấp; sao chép khi database đang hoạt động có thể tạo ra tập file không nhất quán.

Ví dụ backup local filesystem:

```bash
NODE_ID="node0"
DATA_DIR="/var/lib/influxdb3"
BACKUP_DIR="/backup/influxdb3-20261207"
SOURCE="$DATA_DIR/$NODE_ID"
DEST="$BACKUP_DIR/$NODE_ID"

mkdir -p "$DEST"

# 1. Snapshot metadata
cp -a "$SOURCE/snapshots" "$DEST/"

# 2. Parquet data
cp -a "$SOURCE/dbs" "$DEST/"

# 3. WAL
cp -a "$SOURCE/wal" "$DEST/"

# 4. Catalog log
cp -a "$SOURCE/catalog" "$DEST/"

# 5. Catalog checkpoint cuối cùng
cp -a "$SOURCE/_catalog_checkpoint" "$DEST/"
```

Đây là ví dụ cấu trúc lệnh cho local filesystem, không phải script tự phát hiện version. Thay `NODE_ID`, `DATA_DIR` và `BACKUP_DIR` theo deployment; xác nhận catalog path thực tế trước khi chạy. Đối với S3, dùng lệnh copy/sync của provider nhưng giữ đúng prefix và thứ tự tương tự.

### 7.3. Restore Core theo thứ tự ngược

Khi restore vào một data directory sạch hoặc một object store đích đã chuẩn bị:

1. Dừng InfluxDB 3 Core.
2. Khôi phục catalog checkpoint.
3. Khôi phục catalog directory/log.
4. Khôi phục WAL.
5. Khôi phục database/Parquet files.
6. Khôi phục snapshots.
7. Kiểm tra owner/permissions, node ID và mount.
8. Khởi động lại server và xác minh database/table/query.

Thứ tự restore là ngược với thứ tự backup:

```text
Backup: snapshots -> dbs -> wal -> catalog -> checkpoint
Restore: checkpoint -> catalog -> wal -> dbs -> snapshots
```

Restore ghi đè trạng thái đích. Không chạy copy chồng lên một data directory đang hoạt động. Nếu cần giữ trạng thái hiện tại để điều tra, snapshot/clone destination trước khi phục hồi.

### 7.4. Vì sao bỏ table-snapshots?

Tài liệu Core nêu `table-snapshots/` được ghi đè định kỳ và tự sinh lại khi server restart. Có thể loại khỏi backup để giảm dung lượng; việc đưa chúng vào không làm hỏng backup nhưng thường không cần thiết.

## 8. Backup InfluxDB 3 Enterprise trên Parquet engine

Quy trình thủ công áp dụng cho các cluster Enterprise bắt đầu trên 3.10 hoặc cũ hơn và chưa chạy storage engine upgrade.

### 8.1. Backup phải bao gồm tất cả node và compactor

Ngoài catalog, WAL, snapshots và Parquet files trên từng data node, Parquet engine của Enterprise còn có trạng thái compactor:

| Thành phần | Vai trò |
|---|---|
| `cs` | Compaction summary files |
| `cd` | Compaction detail files |
| `c` | Generation detail và Parquet files của compactor |
| `<cluster_id>/catalog/` | Catalog log của cluster |
| `<cluster_id>/_catalog_checkpoint` | Catalog checkpoint |
| `<cluster_id>/enterprise` | Enterprise configuration |
| License files | Commercial/trial/home license nếu có |

Không chỉ backup một node ingest rồi xem đó là backup của cluster. Phải liệt kê đầy đủ data node IDs và compactor node ID.

### 8.2. Thứ tự backup cho Parquet engine

Theo hướng dẫn Enterprise:

1. Backup các thư mục compactor `cs`, `cd`, `c`.
2. Với tất cả node (kể cả compactor), backup `snapshots/`, `dbs/`, `wal/`.
3. Backup cluster catalog và checkpoint.
4. Backup file `enterprise` và license files nếu tồn tại.

Thực hiện trong downtime hoặc thời điểm tải thấp. Đảm bảo mọi node và compactor thuộc cùng một backup window; không trộn thư mục từ nhiều lần backup.

Ví dụ logic copy ở mức khái quát:

```text
BACKUP_PREFIX = backup timestamp

1. Copy compactor-node/cs
2. Copy compactor-node/cd
3. Copy compactor-node/c
4. For each data node and compactor node:
     copy node/snapshots
     copy node/dbs
     copy node/wal
5. Copy cluster/catalog
6. Copy cluster/_catalog_checkpoint
7. Copy cluster/enterprise
8. Copy cluster license files when present
```

Đây là checklist thứ tự, không phải lệnh có thể chạy nguyên trạng. Khi triển khai, lấy danh sách node IDs từ deployment inventory và đối chiếu với tài liệu đúng release.

### 8.3. Restore Enterprise Parquet engine

Quy trình restore thủ công:

1. Dừng tất cả Enterprise nodes.
2. Khôi phục cluster catalog và checkpoint trước.
3. Khôi phục Enterprise configuration và license files.
4. Khôi phục `snapshots/`, `dbs/`, `wal/` của tất cả node.
5. Khôi phục compactor `cs`, `cd`, `c`.
6. Đặt lại quyền sở hữu file cho user chạy InfluxDB.
7. Khởi động data nodes trước, compactor sau.
8. Kiểm tra trạng thái node và dữ liệu.

Thứ tự restore theo tài liệu Enterprise:

```text
catalog + checkpoint
    -> license/configuration
    -> all nodes: snapshots + dbs + wal
    -> compactor: cs + cd + c
    -> start data nodes
    -> start compactor
```

Khi restore sang object store khác, chú ý license Enterprise có thể bị ràng buộc với object-store configuration và cluster ID. Thay bucket/container/account hoặc đường dẫn file có thể yêu cầu license mới; cần xử lý điều kiện license trước khi chuyển môi trường.

## 9. Backup InfluxDB 3 Enterprise trên upgraded storage engine

Với upgraded storage engine, Enterprise cung cấp backup/restore tích hợp qua `influxdb3` CLI và HTTP API.

### 9.1. Điều kiện sử dụng

- Cluster đã bật upgraded storage engine; cluster mới dùng engine này theo mặc định từ Enterprise 3.11.
- Cluster cũ phải chạy storage engine upgrade trước.
- Chạy backup/restore trên node có vai trò compactor, bao gồm node `mode=all`.
- Xác thực bằng admin token hoặc admin user.
- Query-only node không thực hiện backup; ingest-only node cũng không có endpoint backup phù hợp.

Trên Parquet engine, các backup endpoint tích hợp trả `404`. Nếu gặp lỗi này, kiểm tra storage mode trước khi kết luận CLI bị hỏng.

### 9.2. Tạo full backup

Ví dụ:

```bash
influxdb3 create backup --name base

# Kiểm tra tiến trình
influxdb3 status backup --name base

# Liệt kê các backup hiện có
influxdb3 show backups
```

`create backup` trả về khi công việc bắt đầu, không phải khi backup hoàn tất. Chỉ coi backup dùng được làm parent hoặc recovery point sau khi `status backup` báo `completed`. Nếu báo `failed`, xử lý lỗi và tạo lại backup.

### 9.3. Dữ liệu nào được đưa vào backup?

Backup tích hợp ghi nhận dữ liệu đã persist vào object storage. Write vẫn còn trong memory buffer và chưa flush sang WAL không được đưa vào backup.

Để giảm cửa sổ write chưa được backup:

- Giữ `no_sync=false` cho các write cần durability.
- Xác nhận write acknowledgement xảy ra sau WAL persistence.
- Theo dõi snapshot/compaction progress và trạng thái backup.
- Không coi dữ liệu chỉ nằm trong RAM là dữ liệu đã được bảo vệ.

Ở Enterprise 3.12.3 trở lên, compactor tạm dừng xóa file trong khi backup chạy để không xóa object mà backup còn cần copy. Nếu backup dừng không hoàn tất, việc xóa được tiếp tục sau khoảng năm phút. Nếu backup không thể gia hạn hold trong object storage trong bốn phút, backup thất bại với lỗi `backup hold lapsed`. Metric `influxdb3_compactor_backup_deletes_held` có giá trị `1` trong thời gian giữ xóa.

### 9.4. Incremental backup

Incremental backup chỉ lưu thay đổi kể từ backup cha. Mỗi incremental phải chỉ rõ `--parent`:

```bash
# Full backup làm mốc
influxdb3 create backup --name base
influxdb3 status backup --name base

# Chỉ tạo incremental sau khi base completed
influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1

# Tạo chuỗi tiếp theo khi inc-1 completed
influxdb3 create backup --name inc-2 --incremental --parent inc-1
influxdb3 status backup --name inc-2
```

Restore từ `inc-2` sẽ đi ngược chuỗi parent về full backup và tạo ra trạng thái phục hồi đầy đủ. Không cần tự tay restore từng incremental theo thứ tự.

Lưu ý quan trọng: xóa một incremental với `--incremental` sẽ xóa cả các incremental con phụ thuộc vào nó. Xóa backup cha có thể làm mất cả chuỗi recovery point.

### 9.5. Restore tích hợp là point-in-time rollback

Ví dụ:

```bash
influxdb3 create restore --backup base
influxdb3 status restore

# Hoặc restore từ một incremental backup
influxdb3 create restore --backup inc-2
```

Restore chạy bất đồng bộ và áp dụng tại chỗ trên cluster đang chạy; không cần restart theo quy trình upgraded storage engine hiện hành. Chỉ một restore được phép chạy tại một thời điểm trên toàn cluster.

Restore là rollback về một điểm thời gian, không phải merge dữ liệu cũ vào dữ liệu mới:

- Catalog được khôi phục theo backup.
- Các file của backup được đưa trở lại trạng thái được tham chiếu.
- WAL bị truncate về watermark của backup.
- Các write sau watermark không được replay trở lại sau restart.
- Một số object đã compact sau backup có thể còn tồn tại trong object storage nhưng không còn được catalog tham chiếu; chúng chờ garbage collection thay vì bị xóa ngay.

Tài liệu hiện hành cũng lưu ý row-delete state files chưa được backup đầy đủ; một số row delete có thể vẫn còn hiệu lực sau restore. Khi thiết kế quy trình DR, cần kiểm thử hành vi này trên release đang chạy.

### 9.6. Disaster recovery sang object store mới

Với backup tích hợp Enterprise, quy trình disaster recovery sang object store mới yêu cầu:

1. Tạo object store đích trống.
2. Copy backup directory `{cluster_id}/backups/{name}/` vào object store đích.
3. Giữ nguyên cluster ID và node IDs như deployment gốc.
4. Xác minh license phù hợp với object-store configuration mới.
5. Khởi động node(s) theo quy trình của deployment.
6. Kiểm tra catalog, table, dữ liệu và query.

Không copy backup vào một prefix đang chứa dữ liệu production rồi giả định restore sẽ tự hợp nhất hai trạng thái.

## 10. Backup trong lúc server đang chạy: giới hạn của bản copy thủ công

Một lệnh `sync` trên object storage không tự tạo transaction snapshot của cả catalog, WAL, snapshot và Parquet. Trong khi copy, compaction, snapshot và WAL flush vẫn có thể thay đổi tập object.

Vì vậy:

- Với quy trình manual Core hoặc Enterprise Parquet engine, ưu tiên downtime hoặc cửa sổ tải thấp.
- Nếu buộc phải backup khi server hoạt động, phải tuân thủ đúng thứ tự copy và kiểm thử restore; không tự coi bản copy là point-in-time atomic.
- Với Enterprise upgraded engine, dùng backup command tích hợp để engine phối hợp backup với compactor và file deletion hold.
- Không chạy hai job backup manual song song trên cùng prefix nếu chúng có thể trộn file hoặc ghi đè kết quả.

Một backup job chỉ hoàn tất về mặt truyền file khi mọi file cần thiết đã được copy thành công; backup chỉ đáng tin sau khi kiểm tra cấu trúc, tính đầy đủ và restore test.

## 11. Versioning, soft delete và backup độc lập

Object storage provider có thể hỗ trợ versioning, soft delete hoặc point-in-time recovery. Những tính năng này hữu ích khi vô tình xóa hoặc ghi đè một object, nhưng không thay thế backup độc lập.

InfluxDB 3 chủ yếu tạo Parquet files bất biến và ít cập nhật object cũ. Versioning vì vậy hữu ích nhất khi cần khôi phục một vài file bị xóa nhầm. Nếu nhiều file bị ảnh hưởng, phục hồi từng version sẽ phức tạp và khó bảo đảm toàn vẹn tham chiếu.

Khuyến nghị:

- Duy trì backup định kỳ ở bucket/container/account riêng.
- Dùng versioning ngắn hạn nếu chi phí và chính sách lưu trữ cho phép.
- Chọn retention versioning ngắn nhất đáp ứng nhu cầu; compaction tạo thêm Parquet files và có thể làm số phiên bản object tăng nhanh.
- Hạn chế quyền xóa backup; tách credential backup khỏi credential ghi dữ liệu chính.
- Mã hóa dữ liệu backup và kiểm soát quyền truy cập catalog, WAL, Parquet files.

Versioning giúp cứu object riêng lẻ; backup định kỳ giúp dựng lại một tập trạng thái nhất quán. Hai cơ chế giải quyết các loại sự cố khác nhau.

## 12. Kiểm tra tính nhất quán sau backup

Sau mỗi lần backup, ghi nhận metadata của lần chạy và kiểm tra:

1. Backup ID/name, timestamp UTC, InfluxDB version và storage engine.
2. Cluster ID và danh sách node IDs.
3. Backup command status là `completed` (đối với built-in Enterprise).
4. Có catalog checkpoint và catalog logs phù hợp với version.
5. Có WAL, snapshots và data files cần thiết cho từng node.
6. Có compactor metadata nếu là Enterprise Parquet engine.
7. Có file license/configuration cần thiết nếu restore Enterprise.
8. Không có lỗi copy, object permission, checksum hoặc thiếu file.
9. Backup được lưu trong destination độc lập và có quyền đọc khi cần restore.

### 12.1. Đối chiếu manifest và object

Đối với Parquet engine:

- Kiểm tra snapshot references tới Parquet files.
- Kiểm tra các file được tham chiếu có tồn tại trong backup.
- Giữ WAL tương ứng với recovery point.
- Giữ catalog/checkpoint tương ứng với node và cluster.

Đối với upgraded storage engine:

- Dùng backup/restore status của engine.
- Giữ manifest chain đầy đủ cho incremental backup.
- Không xóa parent incremental khi còn cần các child.
- Theo dõi backup hold và lỗi `backup hold lapsed`.

Không chỉ dựa vào số lượng object hoặc tổng dung lượng để xác nhận backup. Một backup thiếu catalog hoặc snapshot có thể vẫn có dung lượng lớn nhưng không thể dựng lại đúng database.

## 13. Kiểm thử restore và xác định RPO/RTO

Backup chưa được kiểm thử restore chỉ là một giả định. Nên có môi trường recovery riêng để định kỳ phục hồi và kiểm tra:

- Server khởi động được với đúng catalog format.
- Catalog nhận diện đúng database, table và schema.
- WAL replay hoàn tất và không có lỗi không được xử lý.
- Snapshot references trỏ đến object có thật.
- Query đọc được dữ liệu trước và sau recovery point.
- Các write gần nhất có mặt đúng theo kỳ vọng RPO.
- Enterprise node roles và compactor hoạt động bình thường.

**RPO (Recovery Point Objective)** là lượng dữ liệu tối đa tổ chức chấp nhận mất. Với InfluxDB 3, RPO phụ thuộc write acknowledgement (`no_sync`), WAL persistence, snapshot/compaction, thời điểm backup và WAL retention.

**RTO (Recovery Time Objective)** là thời gian tối đa cho phép để khôi phục dịch vụ. RTO phụ thuộc dung lượng object storage, số lượng Parquet files/snapshots, catalog size, WAL replay, số node và network throughput.

Đo RPO/RTO bằng restore test thực tế. Không suy ra RTO chỉ từ thời gian chạy lệnh copy hoặc thời gian tạo backup.

## 14. Nâng cấp InfluxDB 3 và catalog rollback

Backup trước nâng cấp cần quan tâm đến catalog format, không chỉ dữ liệu:

| Mốc nâng cấp | Việc cần làm trước khi nâng |
|---|---|
| Lên 3.10 từ catalog cũ | Backup đúng catalog source: legacy `catalogs/` + `_catalog_checkpoint`, hoặc catalog v2 `catalog/v2/logs/` + `catalog/v2/snapshot` |
| Lên 3.12 từ 3.11.x | Backup toàn bộ `{prefix}/catalog/`, gồm snapshot và logs dưới `catalog/v3/` |
| Enterprise Parquet sang upgraded engine | Dùng quy trình storage engine upgrade; giữ backup và catalog rollback trước khi migration |

### 14.1. Vì sao 3.10 và 3.12 cần lưu ý?

InfluxDB 3.10 tự động nâng catalog format từ v2 lên v3 ở lần startup đầu tiên. Sau migration, binary 3.9.x và cũ hơn không đọc được catalog mới. Catalog backup trước nâng cấp là đường rollback được tài liệu chỉ định.

InfluxDB 3.12 bổ sung catalog record mà binary 3.11.x không đọc được. Khi feature level mới đã được commit vào catalog, 3.11.x từ chối load catalog. Điều này áp dụng cả Core và Enterprise, kể cả khi cluster không dùng tính năng mới.

Do đó, catalog backup phải được hoàn thành và xác minh trước khi khởi động binary nâng cấp lần đầu. Đừng đợi sau khi upgrade thất bại mới tìm cách trích catalog từ object store.

## 15. Ma trận sự cố và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Node khởi động nhưng thiếu database/table mới | Catalog backup cũ hoặc thiếu catalog log | Đối chiếu checkpoint/log sequence và catalog path theo version |
| Query thiếu các write gần nhất | WAL chưa được copy, `no_sync=true`, hoặc WAL đã bị retention xóa | Kiểm tra write acknowledgement, WAL objects và snapshot watermark |
| Parquet files tồn tại nhưng query không thấy | Snapshot không tham chiếu file hoặc catalog không nhận diện trạng thái | Đối chiếu snapshot/manifest và catalog; không tự thêm file vào đường dẫn |
| Node báo catalog stale hoặc split-brain | Object store không đáp ứng read-after-write/list-after-write/conditional PUT | Kiểm tra semantics của backend và log catalog |
| Backup Core có folder nhưng restore không hoàn chỉnh | Bỏ sót một trong snapshots/dbs/wal/catalog/checkpoint | Đối chiếu đủ bộ file và copy order |
| Enterprise backup command trả 404 | Cluster đang dùng Parquet engine | Xác nhận storage mode; dùng manual backup hoặc thực hiện storage engine upgrade theo kế hoạch |
| Enterprise backup command trả 503 | Chạy lệnh trên query-only node | Chạy trên node có vai trò compactor |
| Incremental backup không tạo được | Parent backup chưa `completed` hoặc tên parent sai | Kiểm tra `status backup`, sau đó chỉ định đúng `--parent` |
| Restore xong restart thấy write mới xuất hiện lại | Restore cũ không truncate WAL theo watermark hoặc manual restore trộn WAL mới | Xác minh cơ chế restore/version; dùng restore point-in-time đúng engine |
| Backup dừng với `backup hold lapsed` | Compactor không gia hạn được file-delete hold trong object storage | Kiểm tra object store availability/permissions và chạy lại backup |
| Enterprise license không hợp lệ sau DR | Đổi bucket/container/account/path hoặc cluster ID | Kiểm tra license binding và yêu cầu license phù hợp |
| Backup có dung lượng lớn nhưng không phục hồi được | Chỉ copy data files, không giữ catalog/snapshot/WAL tương ứng | Kiểm tra backup set theo cấu trúc và restore test |

## 16. Bài thực hành

### Bài A — Xác định thành phần còn thiếu

Một backup Core có `dbs/` và `wal/`, nhưng không có `snapshots/`. Vì sao không thể coi đây là backup hợp lệ?

**Đáp án:** Snapshot mô tả trạng thái các Parquet files đã persist và xác định file nào thuộc recovery point. Thiếu snapshot có thể làm server không nhận diện đúng Parquet data; có đủ file vật lý không có nghĩa dữ liệu được tham chiếu.

### Bài B — Write đã được xác nhận nhưng chưa snapshot

Một write dùng `no_sync=false` đã nhận acknowledgement. Chưa có Parquet snapshot mới. Write đó có thể được phục hồi không?

**Đáp án:** Nếu WAL persistence đã hoàn tất, write có bản ghi bền vững trong WAL và có thể được replay/khôi phục dù chưa chuyển thành Parquet. Backup phải giữ WAL tương ứng và catalog cần thiết. `no_sync=false` không có nghĩa write đã được snapshot thành Parquet.

### Bài C — Chọn backup method cho Enterprise

Một cluster Enterprise được tạo mới trên 3.11 và chưa có lịch sử Parquet engine. Nên dùng manual object copy hay backup CLI?

**Đáp án:** Cluster mới dùng upgraded storage engine theo mặc định; dùng `influxdb3 create backup` trên node có vai trò compactor và xác thực admin.

### Bài D — Incremental backup chain

Đã tạo `base`, `inc-1`, `inc-2`. Có thể xóa `inc-1` mà vẫn giữ `inc-2` làm recovery point độc lập không?

**Đáp án:** Không. Xóa incremental backup với `--incremental` sẽ xóa cả các incremental con phụ thuộc. `inc-2` cần chuỗi parent để restore; không được xóa mắt xích khi vẫn cần recovery point đó.

### Bài E — Object store eventual consistency

Một S3-compatible service cho phép upload và download file bình thường nhưng không bảo đảm `LIST` thấy object ngay sau `PUT`. Có phù hợp làm object store InfluxDB 3 không?

**Đáp án:** Không thể mặc định coi là phù hợp. InfluxDB 3 yêu cầu strong list-after-write, strong read-after-write và conditional PUT semantics. Thiếu một trong các yêu cầu có thể gây stale catalog, split-brain hoặc lỗi node state.

## 17. Checklist triển khai backup nhất quán

- [ ] Đã xác định đúng InfluxDB version, edition và storage engine.
- [ ] Đã xác định cluster ID, node IDs và compactor node.
- [ ] Đã đọc catalog layout phù hợp release; không dùng path của phiên bản khác.
- [ ] Đã xác nhận object store đáp ứng strong read-after-write.
- [ ] Đã xác nhận object store đáp ứng strong list-after-write.
- [ ] Đã xác nhận conditional PUT/PUT-if-not-exists.
- [ ] Đã xác định write path dùng `no_sync=false` cho dữ liệu cần durability.
- [ ] Đã giữ WAL, snapshot/manifest, Parquet files và catalog trong cùng backup set.
- [ ] Đã dùng đúng thứ tự copy cho Core hoặc Enterprise Parquet engine.
- [ ] Đã dùng built-in backup CLI cho Enterprise upgraded storage engine.
- [ ] Đã đợi backup status `completed` trước khi tạo incremental child.
- [ ] Đã bảo vệ parent incremental khỏi thao tác xóa nhầm.
- [ ] Đã backup compactor files, Enterprise config và license khi quy trình yêu cầu.
- [ ] Đã copy backup sang object store/account độc lập.
- [ ] Đã kiểm tra đầy đủ object và quyền đọc backup destination.
- [ ] Đã ghi lại backup ID, timestamp, version, engine và recovery point.
- [ ] Đã thực hiện restore test định kỳ.
- [ ] Đã đo RPO/RTO từ kết quả phục hồi thực tế.
- [ ] Đã backup catalog trước các nâng cấp có thay đổi catalog format/feature level.

## 18. Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/) — cấu trúc object storage, thứ tự copy/restore, recovery expectations và file bị loại khỏi backup.
2. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/) — phân biệt Parquet engine và upgraded storage engine, built-in backup/restore, incremental backup và manual multi-node backup.
3. [InfluxDB 3 Core — Durability internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — write buffer, WAL persistence, query availability, Parquet persistence và WAL tail.
4. [InfluxDB 3 Enterprise — Durability internals](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/) — WAL, Parquet engine, upgraded storage engine và compaction.
5. [InfluxDB 3 Core — Configure object storage](https://docs.influxdata.com/influxdb3/core/object-storage/) — strong read-after-write, list-after-write và conditional PUT.
6. [InfluxDB 3 Enterprise — Configure object storage](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/) — object-store semantics mà Enterprise yêu cầu.
7. [InfluxDB 3 Core — Upgrade guide](https://docs.influxdata.com/influxdb3/core/admin/upgrade/) — catalog migration 3.10 và yêu cầu backup catalog trước khi nâng lên 3.12.
8. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — storage engine upgrade, incremental backup và point-in-time restore.
9. [InfluxDB 3 Enterprise — Write API](https://docs.influxdata.com/influxdb3/enterprise/write-data/http-api/v3-write-lp/) — `no_sync`, WAL persistence và write acknowledgement.
10. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — WAL flush, snapshot, retention và các option đổi tên giữa các release.

**Ghi nhớ:** Catalog cho biết InfluxDB cần hiểu dữ liệu nào và trạng thái cấu trúc ra sao; WAL giữ write gần đây; snapshot/manifest xác định trạng thái dữ liệu đã persist; Parquet hoặc storage files chứa dữ liệu thực. Backup chỉ nhất quán khi các thành phần này được giữ cùng một recovery point và object store đáp ứng consistency semantics mà InfluxDB yêu cầu. Luôn chọn đúng quy trình theo storage engine, giữ nguyên cấu trúc ID/prefix và kiểm thử restore trước khi dựa vào backup trong sự cố thật.
