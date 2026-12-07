# Diễn tập sao lưu, phục hồi và đối chiếu tính đầy đủ

> **Chương:** Thực hành tổng hợp. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài thực hành này mô phỏng một sự cố mất dữ liệu, tạo bản sao lưu theo đúng cơ chế của từng thế hệ InfluxDB, phục hồi vào môi trường cô lập, rồi chứng minh dữ liệu khôi phục khớp với một bộ kỳ vọng độc lập. Mục tiêu không dừng ở việc lệnh backup/restore trả mã thành công: hệ thống phải truy vấn được, đúng khoảng thời gian, đúng tag/field, đúng số lượng và đúng các giá trị tổng hợp.

Một bản backup chỉ có giá trị vận hành khi đội ngũ đã thử phục hồi nó. Một file tồn tại, một lệnh kết thúc thành công hoặc một replica đang đồng bộ không chứng minh rằng dữ liệu có thể phục hồi đầy đủ. Cuộc diễn tập phải kiểm tra cả chuỗi: xác định điểm khôi phục, bảo vệ artifact, dựng target tương thích, restore, xác minh dữ liệu, đo RPO/RTO và ghi lại bằng chứng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt backup, snapshot, replica, export và archive.
2. Thiết kế một cuộc diễn tập backup/restore có phạm vi, thời điểm và tiêu chí nghiệm thu rõ.
3. Xác định RPO, RTO và recovery point thực tế.
4. Tạo fixture chuỗi thời gian có expected values độc lập để kiểm tra sau phục hồi.
5. Sao lưu và phục hồi InfluxDB 1.x bằng portable backup format.
6. Sao lưu và phục hồi InfluxDB OSS 2.x bằng influx backup và influx restore.
7. Xử lý token hashing từ InfluxDB OSS 2.9.0 trở lên.
8. Phân biệt cơ chế restore của OSS với InfluxDB Cloud (TSM).
9. Thực hiện backup/restore InfluxDB 3 Core bằng object storage theo thứ tự nhất quán.
10. Phân biệt backup tích hợp của InfluxDB 3 Enterprise trên storage engine đã nâng cấp với quy trình thủ công của Parquet engine cũ.
11. Đối chiếu số lượng, time coverage, tag, field, kiểu dữ liệu, timestamp và aggregate.
12. Phát hiện mất point, mất field, sai retention, restore nhầm phiên bản hoặc sai điểm thời gian.
13. Thử một số tình huống lỗi có kiểm soát và diễn tập rollback.
14. Lập manifest, checksum, log, biên bản và lịch diễn tập định kỳ.

## 2. Phân biệt backup, replica, export và snapshot

### 2.1. Backup

Backup là bản sao có thể dùng để phục hồi dữ liệu và metadata về một điểm đã xác định. Backup tốt cần:
- Có thời điểm và phạm vi rõ.
- Có product/version/edition tương thích.
- Được lưu ngoài failure domain của nguồn.
- Có checksum hoặc kiểm tra tính toàn vẹn artifact.
- Có chính sách giữ bản full và incremental.
- Có quy trình restore đã thử nghiệm.

### 2.2. Replica không thay thế backup

Replication giúp duy trì bản sao gần thời gian thực. Tuy nhiên, nếu người vận hành xóa nhầm measurement, ghi dữ liệu sai hoặc tài khoản bị chiếm quyền, thay đổi đó có thể lan sang replica. Backup độc lập, có retention/immutability và quyền xóa riêng, mới cung cấp điểm quay lui.

### 2.3. Export không phải backup đầy đủ

Line protocol export hữu ích cho migration, debugging và khôi phục dữ liệu point theo measurement/time range. Nó không mặc nhiên mang theo:
- User, token và authorization.
- Organization, bucket/database metadata.
- Retention policy.
- Dashboard, task, alert và cấu hình server.
- Shard/WAL/catalog hoặc trạng thái storage engine.

Chỉ dùng export khi mục tiêu là chuyển point data hoặc khi đã thiết kế riêng phần metadata/configuration cần dựng lại.

### 2.4. Snapshot và consistency

Snapshot là ảnh chụp dữ liệu/storage state tại một thời điểm hoặc một ranh giới nhất định. Với hệ thống dùng WAL, Parquet và catalog, copy từng thư mục tùy ý trong khi server đang ghi có thể tạo một tập file không nhất quán.

Luôn dùng backup utility hoặc object-storage procedure được tài liệu đúng phiên bản quy định. Nếu sản phẩm yêu cầu downtime/quiesce, phải dừng hoặc ngừng ingest theo kế hoạch trước khi copy.

## 3. Kịch bản diễn tập và tiêu chí nghiệm thu

### 3.1. Tình huống giả định

Một cụm InfluxDB lưu metrics từ cảm biến nhà máy. Một sự cố vận hành làm mất database/bucket hoặc khiến storage không còn dùng được. Đội vận hành cần:
1. Xác định bản backup gần nhất đã hoàn tất.
2. Dựng môi trường recovery độc lập.
3. Khôi phục dữ liệu và metadata theo đúng phiên bản.
4. Xác minh dữ liệu trước khi chuyển ứng dụng.
5. Quyết định chấp nhận, thử lại hoặc rollback.

Bài lab sử dụng database/bucket thử nghiệm telemetry_drill, không thực hiện restore lên hệ thống production.

### 3.2. Phạm vi

Ghi rõ trước khi bắt đầu:
- Sản phẩm: InfluxDB 1 OSS, InfluxDB OSS 2, InfluxDB 3 Core hay InfluxDB 3 Enterprise.
- Version và build chính xác.
- Edition, storage engine và deployment mode.
- Database/bucket/retention cần bảo vệ.
- Node ID hoặc cluster ID nếu quy trình phụ thuộc.
- Nơi lưu backup và nơi restore.
- Người chịu trách nhiệm thao tác và người xác minh độc lập.

Không dùng một lệnh backup chung cho mọi thế hệ. Cơ chế của TSM, Core và Enterprise khác nhau đáng kể.

### 3.3. RPO và RTO

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa được phép mất, đo bằng thời gian giữa thời điểm sự cố và điểm dữ liệu cuối cùng phục hồi được.
- **RTO (Recovery Time Objective):** thời gian tối đa để dịch vụ trở lại trạng thái có thể phục vụ workload được chấp nhận.

Ví dụ: RPO mục tiêu 5 phút nghĩa là điểm dữ liệu cuối cùng khôi phục được không được cũ hơn thời điểm sự cố quá 5 phút. RTO mục tiêu 30 phút nghĩa là từ lúc kích hoạt recovery đến khi ứng dụng vượt qua smoke test không quá 30 phút.

Đo số thực tế trong diễn tập. Không suy ra RPO chỉ từ lịch backup; một backup đang chạy hoặc chưa hoàn tất không phải recovery point đã được nghiệm thu.

### 3.4. Tiêu chí nghiệm thu

Một lần diễn tập chỉ PASS khi:
- Backup có trạng thái hoàn tất hoặc artifact copy đầy đủ.
- Artifact được xác minh bằng checksum/manifest.
- Target chạy đúng product/version/edition cần restore.
- Restore hoàn tất, không còn lỗi nền.
- Fixture và expected values khớp.
- Time coverage và ranh giới thời gian khớp.
- Query nghiệp vụ hoạt động bằng credential của ứng dụng.
- RPO/RTO thực tế được ghi nhận.
- Có log, người thực hiện và người xác nhận.

## 4. Tạo fixture có expected values độc lập

Không thể kiểm tra tính đầy đủ chỉ bằng cách so sánh hai lần query trên cùng database nguồn. Cần có oracle độc lập: dữ liệu đầu vào đã biết và các giá trị kỳ vọng được tính trước.

### 4.1. Mô hình dữ liệu

Sử dụng measurement temperature với tags site, sensor và fields temp_c, vibration, quality.

Tất cả timestamp dùng UTC và nanoseconds. Fixture gồm 7 point:

~~~text
temperature,site=plant-01,sensor=s-01 temp_c=20.0,vibration=100i,quality=true 1767225600000000000
temperature,site=plant-01,sensor=s-01 temp_c=22.0,vibration=110i,quality=true 1767225660000000000
temperature,site=plant-01,sensor=s-01 temp_c=24.0,vibration=120i,quality=false 1767225720000000000
temperature,site=plant-01,sensor=s-02 temp_c=30.0,vibration=200i,quality=true 1767225600000000000
temperature,site=plant-01,sensor=s-02 temp_c=32.0,vibration=210i,quality=false 1767225660000000000
temperature,site=plant-01,sensor=s-02 temp_c=34.0,vibration=220i,quality=true 1767225720000000000
temperature,site=plant-01,sensor=s-01 temp_c=999.0,vibration=999i,quality=true 1767225780000000000
~~~

Point cuối là sentinel tại đúng ranh giới 2026-01-01T00:03:00Z. Nó giúp kiểm tra stop-exclusive của query window.

### 4.2. Tính expected values trước khi ghi

Khoảng nghiệp vụ được kiểm tra là:
- Start inclusive: 2026-01-01T00:00:00Z.
- Stop exclusive: 2026-01-01T00:03:00Z.

Vì sentinel nằm đúng thời điểm stop, khoảng này chỉ gồm 6 point.

| Chỉ số trong khoảng [00:00, 00:03) | Sensor s-01 | Sensor s-02 | Tổng |
| --- | ---: | ---: | ---: |
| Count temp_c | 3 | 3 | 6 |
| Sum temp_c | 66 | 96 | 162 |
| Mean temp_c | 22 | 32 | 27 |
| Min temp_c | 20 | 30 | 20 |
| Max temp_c | 24 | 34 | 34 |
| Sum vibration | 330 | 630 | 960 |

Các expected values được tính từ 6 dòng fixture, không lấy từ query nguồn sau backup.

Đối với toàn bộ fixture trong khoảng [00:00, 00:04), count là 7 và sum temp_c là 1.161. Nếu query khoảng nghiệp vụ mà trả count 7 hoặc max 999 thì điều kiện stop-exclusive không được áp dụng đúng.

### 4.3. Giữ fixture và oracle riêng biệt

Lưu line protocol fixture và bảng expected values trong test evidence hoặc artifact kiểm thử độc lập. Khi restore, không tạo lại fixture trên target để làm cho kết quả khớp giả tạo.

Nếu cần ghi lại fixture để tái lập bài lab, hãy ghi vào nguồn trước khi tạo backup, sau đó đóng băng nguồn và bắt đầu backup.

## 5. Preflight trước khi backup

### 5.1. Xác minh phiên bản và trạng thái

Thu thập:
- Version/build từ server.
- Edition và storage engine.
- Node ID/cluster ID.
- Data directory, WAL directory, object-store bucket/path.
- Database/bucket và retention.
- Trạng thái compactor, shard hoặc storage health.
- Thời điểm ingest gần nhất.
- Token/credential cần cho backup và restore.

Không dùng một backup tạo từ version không tương thích với target. Đối với diễn tập, ưu tiên khôi phục lên cùng patch version và cùng edition trước khi thử kịch bản nâng cấp.

### 5.2. Kiểm tra dung lượng và quyền

Đảm bảo:
- Nơi lưu backup có đủ dung lượng.
- Backup destination độc lập với ổ đĩa/object store đang được bảo vệ.
- Service account có quyền đọc nguồn và ghi backup.
- Recovery account có quyền tạo database, ghi file và khởi động service.
- File token, config và license được bảo vệ đúng mức.
- Có đủ dung lượng tạm cho restore và compaction sau phục hồi.

### 5.3. Ghi manifest

Một manifest tối thiểu:

~~~yaml
exercise_id: influxdb-drill-2026-01
source:
  product: InfluxDB OSS
  version: 2.x
  edition: OSS
  database_or_bucket: telemetry_drill
backup:
  type: full
  started_at_utc: "2026-01-01T01:00:00Z"
  completed_at_utc: "2026-01-01T01:04:30Z"
  location: "s3://example-backups/influxdb/drill-2026-01/"
  checksum_file: SHA256SUMS
recovery:
  target_version: "same as source"
  target_name: telemetry_recovered
validation:
  fixture_points: 7
  business_window_points: 6
  expected_temp_c_sum: 162
  expected_temp_c_mean: 27
~~~

Đây là mẫu ghi chép cho cuộc diễn tập, không phải file cấu hình InfluxDB. Không đưa token, password hoặc secret vào manifest.

### 5.4. Tính checksum và bảo vệ artifact

Sau khi backup hoàn tất, tính SHA-256 cho file hoặc archive đã đóng gói:

~~~bash
sha256sum backup-archive.tar.gz > SHA256SUMS
sha256sum --check SHA256SUMS
~~~

Nếu backup là thư mục nhiều file, tạo danh sách checksum theo đường dẫn tương đối và lưu cùng manifest. Sau khi copy sang nơi lưu độc lập, kiểm tra lại checksum ở đích.

Checksum chứng minh byte không đổi trong quá trình copy; nó không chứng minh database có thể restore. Chỉ restore thử mới xác minh được tính sử dụng của backup.

## 6. InfluxDB 1.x: portable backup và restore

### 6.1. Chọn portable format

InfluxDB OSS 1.13 có hai định dạng backup:
- Legacy: chỉ dùng với InfluxDB OSS 1.x.
- Portable: dùng giữa InfluxDB 1.5–1.13 và InfluxDB Enterprise theo ma trận tương thích được tài liệu hóa.

Với InfluxDB 1.5 trở lên, dùng portable format trừ khi có yêu cầu tương thích với 1.4 hoặc cũ hơn.

### 6.2. Backup database

Ví dụ backup database telemetry_drill:

~~~bash
influxd backup \
  -portable \
  -db telemetry_drill \
  /srv/backups/influxdb/telemetry-drill-2026-01-01
~~~

Nếu cần tất cả database, bỏ -db:

~~~bash
influxd backup -portable /srv/backups/influxdb/full-2026-01-01
~~~

influxd backup yêu cầu service đang chạy. Backup utility bỏ qua WAL files và dữ liệu đang nằm trong in-memory cache. Vì vậy, phải hiểu rõ điểm dữ liệu nào đã được flush vào shard trước thời điểm backup; nếu yêu cầu RPO thấp, phối hợp lịch backup, write behavior và xác minh point mới nhất đã được đưa vào backup.

### 6.3. Backup theo time range không phải cắt chính xác từng point

Các tùy chọn -start và -stop làm backup theo shard. Nếu shard có bất kỳ point nào nằm trong khoảng yêu cầu, toàn shard được đưa vào backup. Khi restore, có thể thấy point nằm ngoài khoảng thời gian đã chỉ định.

Không dùng time-based backup để chứng minh một khoảng dữ liệu chính xác đến từng point. Nếu bài kiểm tra cần ranh giới tuyệt đối, hãy restore rồi query bằng điều kiện thời gian, hoặc export/import line protocol theo quy trình riêng.

### 6.4. Restore vào database mới để kiểm tra

Không restore chồng lên database đang tồn tại. InfluxDB OSS 1.13 không cho restore portable backup vào database đã có; dùng -newdb để tạo database phục hồi riêng:

~~~bash
influxd restore \
  -portable \
  -db telemetry_drill \
  -newdb telemetry_recovered \
  /srv/backups/influxdb/telemetry-drill-2026-01-01
~~~

Nếu target là instance trống và cần restore tất cả database:

~~~bash
influxd restore -portable /srv/backups/influxdb/full-2026-01-01
~~~

Restore cần target version tương thích; tài liệu v1 nêu source và target nên cùng version hoặc khác minor version trong ma trận hỗ trợ. Để diễn tập, dùng cùng patch version sẽ giảm biến số.

### 6.5. Kiểm tra sau restore

- SHOW DATABASES có telemetry_recovered.
- SHOW RETENTION POLICIES ON telemetry_recovered trả đúng policy.
- Measurement và series tồn tại.
- Query fixture trong time window cho count và aggregate đúng.
- Timestamp sentinel nằm ở đúng điểm biên.
- Client ứng dụng có thể kết nối bằng credential dự kiến.

Portable backup giữ metadata và shard data theo định dạng backup. Nếu chỉ export line protocol, không mặc định có database metadata hoặc retention policy.

## 7. InfluxDB OSS 2.x: backup và restore

### 7.1. Backup bằng influx CLI

InfluxDB OSS 2.x dùng influx backup để sao lưu dữ liệu và metadata vào một thư mục local:

~~~bash
influx backup \
  /srv/backups/influxdb/oss2-2026-01-01 \
  -t "$INFLUX_OPERATOR_TOKEN"
~~~

Lệnh backup cần root authorization token. InfluxDB Cloud (TSM) không được hỗ trợ bởi lệnh influx backup; không dùng quy trình OSS này cho dịch vụ Cloud.

### 7.2. Restore một bucket vào tên mới

Lệnh restore không ghi trực tiếp vào bucket đã tồn tại. Có thể restore bucket vào tên khác để diễn tập:

~~~bash
influx restore \
  /srv/backups/influxdb/oss2-2026-01-01 \
  --bucket telemetry_drill \
  --new-bucket telemetry_recovered
~~~

Cách này phù hợp kiểm tra data bucket trong môi trường có tổ chức/authorization đã chuẩn bị. Nếu cần restore toàn bộ time series và key-value metadata như tokens, users, dashboards, dùng full restore trên target được dựng riêng.

### 7.3. Full restore trên server mới

Khi restore full backup sang server mới, admin token của server mới phải khớp token admin nguồn. Nếu token khác, bước restore key-value store có thể thay thế token tự sinh, khiến request tiếp theo không còn xác thực được.

Quy trình khái quát:
1. Dựng InfluxDB OSS 2.x tương thích.
2. Dùng admin token nguồn làm token admin của target.
3. Restore full backup.
4. Kiểm tra token, user, organization, bucket và dashboard.
5. Chạy test read/write bằng service credential.

Ví dụ khởi tạo target bằng token nguồn (các thông tin user/org/bucket còn lại được nhập theo setup của môi trường):

~~~bash
influx setup --token "$SOURCE_ADMIN_TOKEN"
~~~

Lệnh restore full:

~~~bash
influx restore \
  /srv/backups/influxdb/oss2-2026-01-01 \
  --full
~~~

--full thay thế time-series data và key-value data trên target. Chỉ chạy trên target recovery đã chuẩn bị, không chạy tùy tiện trên instance đang phục vụ.

### 7.4. Token hashing từ OSS 2.9.0

Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Token được lưu dưới dạng hash; chuỗi plaintext không thể lấy lại sau khi đã hash.

Nếu backup được tạo từ instance 2.9.0 trở lên, full restore cần cung cấp operator token:

~~~bash
influx restore \
  --full \
  --operator-token "$INFLUX_OPERATOR_TOKEN" \
  /srv/backups/influxdb/oss2-2026-01-01
~~~

Tùy chọn --operator-token cần influx CLI v2.8.0 trở lên. Lưu token restore cần thiết trong secret manager trước khi nâng cấp server lên 2.9.0; không trông chờ trích xuất token plaintext từ backup sau đó.

### 7.5. Kiểm tra sau restore

- Kiểm tra bucket list, bucket retention và organization.
- Kiểm tra record count theo fixture.
- Query Flux cùng time window.
- Kiểm tra task, dashboard và token nếu đã dùng full restore.
- Xác minh ứng dụng có thể write/read với token đúng scope.
- Kiểm tra log server và lỗi restore.

Nếu restore chỉ một bucket vào tên mới, cập nhật query bucket trong test để đọc telemetry_recovered. Không so sánh nhầm nguồn bucket với bucket vừa restore.

## 8. InfluxDB 3 Core: backup object storage thủ công

### 8.1. Hiểu cơ chế Core

InfluxDB 3 Core lưu dữ liệu và metadata trong object storage. Core hiện không cung cấp built-in backup/restore commands; quy trình backup là sao chép object-storage files theo thứ tự tài liệu quy định.

Các backend được hỗ trợ gồm filesystem, AWS S3/S3-compatible như MinIO, Azure Blob Storage và Google Cloud Storage. Quy trình không áp dụng cho memory object store.

### 8.2. Cấu trúc dữ liệu cần bảo vệ

Trong thư mục node:
- <node_id>/snapshots/: snapshot files tổng hợp trạng thái Parquet.
- <node_id>/dbs/: Parquet files theo database/table/date.
- <node_id>/wal/: write-ahead log.
- <node_id>/catalog/: catalog log.
- <node_id>/_catalog_checkpoint: catalog checkpoint.
- <node_id>/table-snapshots/: file snapshot theo table, tự tái tạo khi restart và không cần đưa vào backup.

### 8.3. Thứ tự backup

Tài liệu Core khuyến nghị copy theo thứ tự:
1. snapshots
2. dbs
3. wal
4. catalog
5. _catalog_checkpoint

Thực hiện trong downtime hoặc thời điểm tải thấp nhất có thể. Copy khi database đang ghi có thể tạo backup không nhất quán; cần phối hợp cửa sổ dừng ingest/stop service hoặc snapshot storage theo thiết kế đã kiểm chứng.

Ví dụ backup trên filesystem, giả sử server đã được quiesce theo kế hoạch:

~~~bash
NODE_ID="it-node"
DATA_DIR="/var/lib/influxdb3"
BACKUP_DIR="/srv/backups/influxdb3/2026-01-01"

mkdir -p "$BACKUP_DIR"

cp -a "$DATA_DIR/$NODE_ID/snapshots" "$BACKUP_DIR/"
cp -a "$DATA_DIR/$NODE_ID/dbs" "$BACKUP_DIR/"
cp -a "$DATA_DIR/$NODE_ID/wal" "$BACKUP_DIR/"
cp -a "$DATA_DIR/$NODE_ID/catalog" "$BACKUP_DIR/"
cp -a "$DATA_DIR/$NODE_ID/_catalog_checkpoint" "$BACKUP_DIR/"
~~~

Giữ nguyên tên node ID và cấu trúc thư mục. Với S3, dùng công cụ storage provider nhưng giữ đúng prefix/path và thứ tự copy.

### 8.4. Restore theo thứ tự ngược

Restore Core ghi đè dữ liệu hiện có. Thực hiện trên data directory sạch của target recovery và dừng server trước khi copy.

Thứ tự restore:
1. _catalog_checkpoint
2. catalog
3. wal
4. dbs
5. snapshots

Ví dụ:

~~~bash
NODE_ID="it-node"
DATA_DIR="/var/lib/influxdb3-recovery"
BACKUP_DIR="/srv/backups/influxdb3/2026-01-01"

mkdir -p "$DATA_DIR/$NODE_ID"

cp "$BACKUP_DIR/_catalog_checkpoint" "$DATA_DIR/$NODE_ID/"
cp -a "$BACKUP_DIR/catalog" "$DATA_DIR/$NODE_ID/"
cp -a "$BACKUP_DIR/wal" "$DATA_DIR/$NODE_ID/"
cp -a "$BACKUP_DIR/dbs" "$DATA_DIR/$NODE_ID/"
cp -a "$BACKUP_DIR/snapshots" "$DATA_DIR/$NODE_ID/"
~~~

Cấp quyền filesystem cho user chạy InfluxDB trước khi khởi động. Không xóa hoặc ghi đè data directory nguồn trong bài lab; target phải là bản recovery riêng.

### 8.5. Hiểu recovery point thực tế

Recovery thành công đưa hệ thống về một điểm nhất quán gắn với snapshot mới nhất có trong backup. Dữ liệu ghi sau snapshot có thể không còn nếu WAL tương ứng đã bị xóa sau thời điểm backup. Parquet files không được snapshot tham chiếu sẽ bị bỏ qua.

Vì vậy:
- Ghi thời điểm backup và thời điểm snapshot/flush được bao phủ.
- Không khẳng định mọi write gần nhất đã được phục hồi chỉ vì thư mục WAL tồn tại.
- Kiểm tra fixture và watermark thực tế sau restore.
- Dùng object versioning/soft delete như lớp bảo vệ ngắn hạn nếu phù hợp, nhưng vẫn duy trì backup định kỳ ở storage/account độc lập.

## 9. InfluxDB 3 Enterprise: chọn đúng storage engine

### 9.1. Upgraded storage engine

InfluxDB 3 Enterprise trên storage engine đã nâng cấp (mặc định với cluster mới hoặc sau khi nâng cấp storage engine) có built-in backup/restore qua influxdb3 CLI.

Điều kiện:
- Cluster dùng upgraded storage engine.
- Lệnh chạy trên node có vai trò compactor, bao gồm node mode=all.
- Người gọi có admin token hoặc admin user.
- Không chạy từ query-only hoặc ingest-only node.

Nếu endpoint không có backup engine, có thể nhận 404 hoặc 503 tùy node role/storage engine. Không suy ra backup feature bị hỏng trước khi kiểm tra đúng node và storage engine.

### 9.2. Tạo full backup

~~~bash
influxdb3 create backup --name base
influxdb3 status backup --name base
~~~

Lệnh create backup trả về khi backup bắt đầu, không phải khi hoàn tất. Chỉ coi backup sẵn sàng làm parent khi status backup báo completed.

Backup chỉ chứa dữ liệu đã persist vào object storage. Write còn nằm trong memory và chưa flush vào WAL chưa được capture. Default no_sync=false xác nhận write sau khi WAL persistence hoàn tất, giúp thu hẹp khoảng dữ liệu chưa persist trước backup.

### 9.3. Tạo incremental backup

Sau khi full backup base hoàn tất:

~~~bash
influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1

influxdb3 create backup --name inc-2 --incremental --parent inc-1
influxdb3 status backup --name inc-2
~~~

Incremental backup chỉ chứa thay đổi kể từ parent. Khi restore inc-2, hệ thống tự đi ngược parent chain tới full backup; không cần chạy restore từng mắt xích.

Xóa một incremental backup bằng --incremental có thể xóa cả các incremental backup con phụ thuộc vào nó. Không xóa parent trước khi đánh giá toàn bộ backup chain và retention policy.

### 9.4. Restore Enterprise là point-in-time rollback

Khởi chạy restore:

~~~bash
influxdb3 create restore --backup inc-2
influxdb3 show restores
~~~

Restore chạy bất đồng bộ trên live cluster và không cần restart; chỉ một restore được chạy tại một thời điểm trên toàn cluster. Dùng danh sách restore để lấy restore ID và trạng thái. Khi tự động hóa, POST /api/v3/enterprise/restore trả restore_id; poll GET /api/v3/enterprise/restore/{id} đến khi status completed hoặc failed. Restore là point-in-time rollback, không phải additive merge. WAL được truncate về watermark của backup để restart không replay lại các write đã bị rollback.

Khi cần disaster recovery sang object store mới, copy thư mục backup của cluster vào object store rỗng giữ cùng cluster ID và node ID với deployment gốc, sau đó restart các node theo runbook Enterprise.

Một số row-delete state files chưa được backup trong cơ chế hiện tại có thể vẫn ảnh hưởng sau restore. Khi diễn tập các tình huống xóa row, kiểm tra riêng trạng thái này và không coi backup/restore là cách hoàn tác mọi thao tác delete.

### 9.5. Legacy Parquet engine

Các cluster Enterprise bắt đầu từ 3.10 trở về trước và chưa chạy storage engine upgrade có thể vẫn dùng Parquet engine cũ. Với nhóm này, built-in backup/restore commands không phải đường mặc định; dùng manual object-storage procedure.

Backup thủ công Enterprise có thứ tự khác Core:
1. Thư mục compactor node cs, cd, c.
2. snapshots, dbs, wal của tất cả node.
3. Cluster catalog và _catalog_checkpoint.
4. License files nếu có.

Restore thủ công theo thứ tự:
1. Cluster catalog và checkpoint.
2. License files.
3. snapshots, dbs, wal của tất cả node.
4. Thư mục compactor cs, cd, c.

Dừng tất cả node trước khi restore. Giữ cluster ID, node ID và cấu trúc object store đúng với deployment cần phục hồi.

## 10. Đối chiếu tính đầy đủ sau phục hồi

### 10.1. Đối chiếu metadata trước

Kiểm tra:
- Database/bucket có đúng tên và trạng thái.
- Retention duration và policy.
- Measurement/table.
- Tag keys, field keys và kiểu field.
- Organization, user, token, authorization nếu thuộc phạm vi restore.
- Node ID/cluster ID và storage engine nếu v3.
- Task, dashboard, alert hoặc config được bảo vệ riêng.

Line protocol export không tự khôi phục metadata này. Với backup full, vẫn phải kiểm tra chúng thay vì giả định metadata đã được khôi phục đúng.

Ngoài dữ liệu database, kiểm kê riêng file cấu hình service, token/secret, TLS certificate, license, Telegraf config, dashboard/alert và lịch tác vụ. Chỉ coi các thành phần này được bảo vệ nếu định dạng backup của edition đó nói rõ chúng nằm trong backup; nếu không, backup theo quy trình cấu hình riêng.

### 10.2. Đối chiếu time coverage

Đối với mỗi measurement/table:
- Timestamp sớm nhất.
- Timestamp muộn nhất.
- Số record trong từng khoảng thời gian.
- Số record theo sensor/site/host.
- Khoảng trống giữa các bucket thời gian.
- Watermark cuối cùng trước và sau backup.

Không chỉ so sánh first/last timestamp. Một khoảng giữa có thể bị mất dù điểm đầu và cuối vẫn tồn tại.

### 10.3. Đối chiếu fixture bằng InfluxQL

Với InfluxDB 1.x hoặc v2 InfluxQL compatibility, query trong khoảng nghiệp vụ:

~~~sql
SELECT
  COUNT("temp_c"),
  SUM("temp_c"),
  MEAN("temp_c"),
  MIN("temp_c"),
  MAX("temp_c")
FROM "temperature"
WHERE time >= '2026-01-01T00:00:00Z'
  AND time < '2026-01-01T00:03:00Z'
GROUP BY "sensor"
~~~

Kỳ vọng:
- s-01: count 3, sum 66, mean 22, min 20, max 24.
- s-02: count 3, sum 96, mean 32, min 30, max 34.

### 10.4. Đối chiếu fixture bằng Flux

Với InfluxDB OSS 2.x, lọc field temp_c, group theo sensor và tính aggregate. Ví dụ tính sum:

~~~flux
from(bucket: "telemetry_recovered")
    |> range(
        start: 2026-01-01T00:00:00Z,
        stop: 2026-01-01T00:03:00Z,
    )
    |> filter(fn: (r) => r._measurement == "temperature")
    |> filter(fn: (r) => r._field == "temp_c")
    |> group(columns: ["sensor"])
    |> sum()
~~~

Chạy count(), mean(), min() và max() trên cùng tập đã lọc để đối chiếu toàn bộ bảng expected values. Giữ range() start-inclusive/stop-exclusive để sentinel tại đúng stop không lọt vào kết quả.

### 10.5. Đối chiếu fixture bằng SQL trong InfluxDB 3

Ví dụ query trên database telemetry_recovered:

~~~sql
SELECT
  sensor,
  COUNT(temp_c) AS n,
  SUM(temp_c) AS total,
  AVG(temp_c) AS mean,
  MIN(temp_c) AS min_value,
  MAX(temp_c) AS max_value
FROM temperature
WHERE time >= '2026-01-01T00:00:00Z'
  AND time < '2026-01-01T00:03:00Z'
GROUP BY sensor
ORDER BY sensor
~~~

COUNT(temp_c) đếm giá trị không null của field; COUNT(*) đếm row. Khi đối chiếu với TSM COUNT(field), dùng cùng ý nghĩa đếm field values. Nếu field có thể null/không tồn tại, không thay COUNT(temp_c) bằng COUNT(*) mà không điều chỉnh expected result.

### 10.6. Kiểm tra sentinel và toàn bộ fixture

Chạy thêm hai query:
- Khoảng [00:00, 00:03): count 6, sum 162, mean 27, min 20, max 34.
- Khoảng [00:00, 00:04): count 7, sum 1.161, có sentinel 999.

Nếu query đầu có 7 record, điều kiện stop-exclusive hoặc timestamp đã bị hiểu sai. Nếu query thứ hai chỉ có 6 record, sentinel có thể chưa được backup, bị retention loại bỏ hoặc không được restore.

### 10.7. Đối chiếu checksum và file evidence

Với backup dạng file:
- Kiểm tra checksum trước và sau khi copy.
- Kiểm tra số file và tổng byte.
- Kiểm tra manifest.
- Kiểm tra log backup/restore.
- Lưu version/build và timestamp.

Với object storage:
- Kiểm tra prefix, object count và object size.
- Kiểm tra versioning/immutability nếu đã bật.
- Xác minh cluster/node path.
- Kiểm tra snapshot, WAL, catalog và checkpoint theo đúng thứ tự của product.

Checksum đúng không chứng minh dữ liệu logic đầy đủ; query oracle đúng không chứng minh backup artifact bất biến. Cần cả hai lớp kiểm tra.

## 11. Đánh giá RPO và RTO thực tế

### 11.1. Tính RPO

Ghi:
- T_incident: thời điểm giả lập sự cố.
- T_last_recovered: timestamp mới nhất được xác minh trên target.
- RPO_actual = T_incident - T_last_recovered.

Nếu dữ liệu có timestamp out-of-order, hãy xác định watermark dựa trên ingestion contract và manifest, không chỉ lấy timestamp lớn nhất. Một point timestamp tương lai không chứng minh ingest đã bắt kịp.

### 11.2. Tính RTO

Đo:
- Thời gian phát hiện và quyết định restore.
- Thời gian chuẩn bị target.
- Thời gian copy/restore.
- Thời gian kiểm tra dữ liệu.
- Thời gian kiểm tra auth và ứng dụng.
- Thời gian chuyển traffic hoặc mở lại ingest.

RTO_actual là tổng thời gian từ khi kích hoạt recovery đến khi dịch vụ được nghiệm thu để phục vụ workload. Chỉ đo thời gian lệnh restore sẽ đánh giá thiếu RTO thực tế.

### 11.3. Ghi rõ kết quả

Ví dụ:
- RPO mục tiêu: 5 phút.
- RPO thực tế: 2 phút 40 giây.
- RTO mục tiêu: 30 phút.
- RTO thực tế: 18 phút.
- Validation: 7/7 fixture point, 2/2 sensor aggregates, 100% checksum.
- Kết luận: PASS theo tiêu chí diễn tập đã đặt.

Không dùng số ví dụ này làm cam kết SLA. Mỗi môi trường phải đo bằng workload, dung lượng và hạ tầng thật.

## 12. Thử lỗi có kiểm soát

Chỉ thực hiện trên môi trường lab hoặc recovery test riêng.

### 12.1. Artifact bị thay đổi

Thay đổi một byte trong bản copy test hoặc cố tình dùng checksum sai. Kỳ vọng:
- Checksum validation fail.
- Restore không được bắt đầu.
- Bản backup gốc vẫn nguyên vẹn.
- Sự cố được ghi vào report.

### 12.2. Thiếu một thành phần

Tạo bản copy test thiếu catalog/checkpoint/WAL theo cơ chế sản phẩm. Kỳ vọng:
- Restore fail hoặc dữ liệu không đạt validation.
- Không đánh dấu backup là hợp lệ.
- Có log chỉ ra file/object thiếu.
- Quay lại artifact gốc và phục hồi thành công.

Không cố tình làm hỏng backup duy nhất của hệ thống.

### 12.3. Sai version hoặc storage engine

Dùng target khác patch/edition/storage engine trong lab. Ghi nhận:
- Restore có được hỗ trợ hay không.
- Có cảnh báo hoặc lỗi compatibility nào.
- Có cần nâng cấp engine hoặc dùng export/import không.

Không thử restore backup vào production để khám phá compatibility.

### 12.4. Token sai hoặc thiếu quyền

Thử restore bằng token không có quyền operator/admin. Kỳ vọng lệnh bị từ chối và không làm thay đổi target. Sau đó dùng token hợp lệ để hoàn thành bài.

### 12.5. Restore bị gián đoạn

Với quy trình hỗ trợ cancel/status, thử dừng restore ở lab. Kiểm tra trạng thái sau khi cancel, log và khả năng chạy lại. Với restore có tính destructive hoặc point-in-time rollback, phải đọc rõ semantics trước khi thử.

## 13. Cutover, rollback và bảo vệ dữ liệu mới

### 13.1. Không chuyển traffic ngay khi restore báo completed

Trước cutover:
- Chạy query oracle.
- Kiểm tra service credential.
- Chạy smoke test đọc/ghi.
- Kiểm tra Telegraf/collector.
- Kiểm tra dashboard/alert quan trọng.
- Xác nhận retention và policy.
- Kiểm tra log error và background compaction.

### 13.2. Bảo toàn write phát sinh trong lúc recovery

Nếu nguồn vẫn nhận write sau thời điểm backup, target có thể thiếu phần delta. Lập kế hoạch:
- Dừng producer trong maintenance window; hoặc
- Dual-write có kiểm soát; hoặc
- Export/replay delta theo watermark.

Không chuyển ứng dụng về target mà chưa biết dữ liệu nào phát sinh sau recovery point.

### 13.3. Rollback

Giữ source/backup cũ trong thời gian được phê duyệt. Nếu target sau restore có lỗi:
1. Dừng cutover hoặc chuyển traffic về source theo runbook.
2. Xác định write chỉ tồn tại ở target.
3. Replay/đối chiếu dữ liệu phát sinh trong cửa sổ recovery.
4. Lưu log và nguyên nhân.
5. Chỉ xóa môi trường lab sau khi evidence đã được lưu.

Restore là thao tác phục hồi trạng thái; không tự động giải quyết conflict giữa write cũ và write mới.

## 14. Bài lab tổng hợp: backup, restore và nghiệm thu

### 14.1. Chuẩn bị

- Một InfluxDB instance đúng phiên bản đã chọn.
- Database/bucket telemetry_drill với retention đủ dài cho fixture.
- Bộ fixture 7 dòng tại mục 4.
- Một backup destination độc lập.
- Một target recovery trống, cùng version/edition/storage engine.
- Manifest, checksum tool và expected values.
- Credential riêng cho backup, restore và ứng dụng.

### 14.2. Tạo fixture và xác minh nguồn

Ghi 7 dòng line protocol vào nguồn với precision nanoseconds. Query:
- Full window [00:00, 00:04): count 7, sum 1.161.
- Business window [00:00, 00:03): count 6, sum 162, mean 27.
- Per sensor: s-01 (3, 66, 22), s-02 (3, 96, 32).

Chỉ tạo backup sau khi nguồn đã được xác minh.

### 14.3. Tạo backup theo product

Chọn đúng một nhánh:
- v1: influxd backup -portable.
- v2 OSS: influx backup.
- v3 Core: copy object storage theo thứ tự Core.
- v3 Enterprise upgraded engine: influxdb3 create backup, poll status backup.
- v3 Enterprise Parquet engine cũ: manual object-storage backup theo thứ tự Enterprise.

Không chạy chéo lệnh của một nhánh sang sản phẩm khác.

### 14.4. Kiểm tra artifact

- Tính checksum.
- Lưu manifest.
- Copy sang backup location độc lập.
- Xác minh checksum ở đích.
- Xác nhận trạng thái backup hoàn tất.
- Ghi thời điểm backup và recovery point.

### 14.5. Phục hồi vào target độc lập

Dựng target đúng product/version/edition/storage engine. Restore vào target mới hoặc database/bucket tên mới theo giới hạn sản phẩm. Không ghi đè nguồn.

Sau khi restore:
- Chờ server sẵn sàng.
- Kiểm tra log.
- Kiểm tra metadata.
- Query fixture.
- Lưu kết quả và thời gian.

### 14.6. Nghiệm thu

**Điều kiện PASS**
- 7/7 point có mặt trong full window.
- 6/6 point có mặt trong business window.
- Sentinel bị loại khỏi business window và có mặt trong full window.
- Sum/mean/min/max khớp oracle.
- Tag site và sensor khớp.
- Field types khớp.
- Metadata/retention đúng.
- Checksum và manifest hợp lệ.
- RPO/RTO nằm trong mục tiêu.

Nếu một tiêu chí fail, kết quả diễn tập là FAIL dù lệnh backup/restore đã kết thúc thành công.

## 15. Tự động hóa và lịch diễn tập

### 15.1. Lịch kiểm tra

Một lịch tham khảo:
- Mỗi ngày: kiểm tra backup job và trạng thái hoàn tất.
- Mỗi tuần: xác minh checksum, object count và backup retention.
- Mỗi tháng: restore một backup gần đây vào môi trường cô lập và chạy oracle.
- Mỗi quý: diễn tập mất node/storage, đo RPO/RTO và kiểm tra rollback.
- Sau upgrade lớn: chạy lại restore test trên đúng version/engine mới.

Tần suất phải phù hợp RPO/RTO và quy định tổ chức; không có lịch chung cho mọi hệ thống.

### 15.2. Tự động hóa evidence

Pipeline có thể tạo:
- Backup manifest.
- Checksum file.
- Product/version/build metadata.
- Backup/restore status.
- Fixture query result.
- Expected-vs-actual comparison.
- RPO/RTO measurements.
- Log bundle và report.

Không ghi token/password vào report. Lưu artifact theo quyền truy cập và retention policy của tổ chức.

### 15.3. Không để cleanup xóa mất bằng chứng

Chỉ cleanup container, volume hoặc target lab sau khi:
- Restore validation đã hoàn tất.
- Log/report đã được lưu.
- Người xác nhận đã duyệt kết quả.
- Backup gốc vẫn còn trong retention.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| v1 restore từ chối database đã tồn tại | Portable restore không ghi vào DB hiện hữu | Dùng target trống hoặc -newdb |
| v1 restore thiếu các write mới nhất | Backup bỏ qua WAL và in-memory cache | Kiểm tra flush/write window và recovery point |
| v1 restore có dữ liệu ngoài time range | Backup theo shard, không theo từng point | Query theo time window khi xác minh |
| v2 restore báo bucket đã tồn tại | CLI không restore trực tiếp vào bucket hiện hữu | Dùng --new-bucket hoặc chuẩn bị target trống |
| v2 full restore không xác thực sau bước đầu | Admin token target không khớp nguồn | Setup target bằng source admin token theo hướng dẫn |
| v2 restore không có operator token | Backup từ OSS 2.9+ đã hash token | Dùng --operator-token và CLI tương thích |
| v2 Cloud không chạy backup utility | influx backup/restore không hỗ trợ Cloud TSM | Dùng phương án export/migration được dịch vụ hỗ trợ |
| v3 Core không có lệnh backup | Core dùng manual object-storage procedure | Copy đúng cấu trúc và thứ tự |
| v3 Core backup từ memory store không dùng được | Memory object store không hỗ trợ backup procedure | Dùng filesystem/S3/Azure/GCS persistent store |
| v3 Core restore thiếu dữ liệu gần nhất | Snapshot/WAL recovery point không bao phủ write mới | Đối chiếu snapshot, WAL và RPO thực tế |
| v3 Enterprise trả 404/503 | Sai storage engine hoặc node role | Kiểm tra upgraded engine và compactor node |
| v3 Enterprise incremental chain lỗi | Parent backup chưa completed hoặc bị xóa | Poll status và giữ đầy đủ parent chain |
| Restore v3 Enterprise chạy nhưng dữ liệu bị lùi | Restore là point-in-time rollback | Xác nhận thời điểm backup và delta sau backup |
| Count đúng nhưng aggregate sai | Field bị thiếu, type/overwrite hoặc tag mapping sai | So sánh theo sensor, field và sample point |
| Checksum đúng nhưng query thiếu dữ liệu | Artifact nguyên vẹn nhưng backup không nhất quán/không đủ scope | Restore thử và kiểm tra manifest/recovery point |
| RPO vượt mục tiêu | Lịch backup hoặc persist lag quá dài | Điều chỉnh tần suất, write durability và quy trình delta |
| RTO vượt mục tiêu | Dựng hạ tầng, copy, restore hoặc validation quá lâu | Tối ưu dung lượng, automation và tài nguyên recovery |

## 17. Checklist vận hành

### Trước backup

- [ ] Ghi product/version/edition/storage engine.
- [ ] Xác nhận database/bucket và retention.
- [ ] Xác định RPO/RTO mục tiêu.
- [ ] Xác nhận backup destination độc lập.
- [ ] Kiểm tra token/quyền và dung lượng.
- [ ] Chọn đúng utility/procedure theo product.
- [ ] Chuẩn bị fixture và expected values độc lập.

### Sau backup

- [ ] Backup status completed.
- [ ] Manifest được tạo.
- [ ] Checksum được xác minh.
- [ ] Artifact đã được copy sang nơi độc lập.
- [ ] Backup chain/parent được giữ đầy đủ.
- [ ] Ghi recovery point và thời điểm.

### Sau restore

- [ ] Target đúng version/edition/storage engine.
- [ ] Metadata, retention và auth đúng.
- [ ] Time coverage và count đúng.
- [ ] Aggregate và sample point đúng.
- [ ] Sentinel/boundary test đúng.
- [ ] Ứng dụng/Telegraf/query hoạt động.
- [ ] RPO/RTO được đo và ghi lại.
- [ ] Log/evidence đã lưu.
- [ ] Có xác nhận của người thực hiện và người kiểm tra.

## 18. Bài tập tự kiểm tra

### Bài 1 — Backup hay replica?

Vì sao một replica đang đồng bộ không thay thế backup độc lập?

**Đáp án:** Thay đổi sai hoặc xóa nhầm có thể lan sang replica. Backup có retention và quyền xóa độc lập cung cấp điểm quay lui.

### Bài 2 — RPO và RTO

RPO 5 phút khác RTO 30 phút như thế nào?

**Đáp án:** RPO giới hạn lượng dữ liệu được phép mất theo thời gian; RTO giới hạn thời gian dịch vụ trở lại hoạt động.

### Bài 3 — InfluxDB 1.x

Vì sao nên dùng portable backup format cho InfluxDB 1.5 trở lên?

**Đáp án:** Portable format hỗ trợ restore giữa InfluxDB 1.5–1.13 và Enterprise theo ma trận tài liệu; legacy chỉ dùng trong OSS 1.x.

### Bài 4 — WAL của v1

Tại sao backup v1 có thể thiếu write gần nhất?

**Đáp án:** influxd backup bỏ qua WAL và in-memory cache; cần hiểu thời điểm dữ liệu được flush vào shard.

### Bài 5 — Time-based backup v1

Backup với -start và -stop có đảm bảo chỉ chứa đúng point trong khoảng không?

**Đáp án:** Không. Backup theo shard; một shard có point nằm trong khoảng sẽ được đưa toàn bộ vào backup.

### Bài 6 — v1 restore

Tại sao restore portable backup vào database đang tồn tại bị từ chối?

**Đáp án:** InfluxDB OSS 1.13 không cho portable restore ghi vào DB hiện hữu; dùng database mới với -newdb hoặc target trống.

### Bài 7 — v2 full restore

Tại sao target server mới cần dùng source admin token khi setup trước full restore?

**Đáp án:** Restore thay thế key-value store, gồm cả token; nếu token target khác nguồn, request restore tiếp theo có thể mất quyền xác thực.

### Bài 8 — Token hashing

Backup từ InfluxDB OSS 2.9+ cần lưu ý gì?

**Đáp án:** Token đã hash; full restore cần --operator-token với influx CLI tương thích. Capture plaintext token trước khi nâng cấp.

### Bài 9 — InfluxDB 3 Core

Core có built-in backup command không?

**Đáp án:** Không. Core dùng quy trình copy object storage theo thứ tự snapshots, dbs, wal, catalog và catalog checkpoint.

### Bài 10 — InfluxDB 3 Enterprise

Khi nào dùng built-in influxdb3 create backup?

**Đáp án:** Khi Enterprise chạy upgraded storage engine và lệnh được thực hiện trên compactor node với quyền admin.

### Bài 11 — Fixture boundary

Vì sao business window [00:00, 00:03) chỉ có 6 point dù fixture có 7 point?

**Đáp án:** Point thứ bảy có timestamp đúng 00:03; stop là exclusive nên bị loại khỏi khoảng nghiệp vụ.

### Bài 12 — Completeness

Vì sao checksum đúng chưa đủ để nghiệm thu backup?

**Đáp án:** Checksum chỉ chứng minh byte không đổi; nó không chứng minh backup có thể restore hoặc chứa đủ dữ liệu. Cần restore và đối chiếu oracle độc lập.

## 19. Ghi nhớ

- Backup phải được restore thử; file tồn tại và job thành công không đủ chứng minh khả năng phục hồi.
- Replica không thay thế backup độc lập.
- RPO đo mức dữ liệu có thể mất; RTO đo thời gian dịch vụ trở lại hoạt động.
- InfluxDB 1.x dùng portable backup format; backup bỏ qua WAL/cache và time-based backup có độ hạt shard.
- InfluxDB OSS 2.x dùng influx backup/influx restore; Cloud TSM không hỗ trợ các lệnh restore này.
- InfluxDB OSS 2.9+ có token hashing; full restore cần operator token phù hợp.
- InfluxDB 3 Core dùng manual object-storage copy; không áp dụng cho memory object store.
- InfluxDB 3 Enterprise upgraded engine có full/incremental backup và asynchronous restore; Parquet engine cũ dùng manual procedure.
- Restore Enterprise là point-in-time rollback, không phải merge dữ liệu mới.
- Đối chiếu metadata, time coverage, count, aggregate, tag/field, timestamp và sentinel.
- Dùng expected values độc lập, manifest, checksum, log và RPO/RTO thực tế để nghiệm thu.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS 1.13 — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/)
2. [InfluxDB OSS 1.13 — Portable and legacy backup formats](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/)
3. [InfluxDB OSS v2 — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/)
4. [InfluxDB OSS v2 — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/)
5. [InfluxDB OSS v2 — Backup and restore overview](https://docs.influxdata.com/influxdb/v2/backup-restore/)
6. [InfluxDB 3 Core — Back up and restore data](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/)
7. [InfluxDB 3 Enterprise — Back up and restore data](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/)
8. [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/)
9. [InfluxDB 3 Enterprise — Storage engine upgrade](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade-storage-engine/)
10. [InfluxDB 3 Core — Write-ahead log and durability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/)

*Các quy trình backup/restore phụ thuộc chính xác version, edition và storage engine. InfluxDB 3 Core không có built-in backup/restore commands; InfluxDB 3 Enterprise chỉ dùng lệnh backup tích hợp trên upgraded storage engine và compactor node. InfluxDB OSS v2 restore không hỗ trợ Cloud TSM. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
