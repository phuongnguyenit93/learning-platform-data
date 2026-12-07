# Khôi phục vào môi trường tách biệt và xử lý xung đột tài nguyên

> **Chương:** Sao lưu và phục hồi  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi phiên bản:** InfluxDB OSS 1.x (lệnh portable theo tài liệu 1.13), InfluxDB OSS 2.x (CLI influx backup/influx restore), và InfluxDB 3 Core (khôi phục thủ công từ object storage). Đây là hướng dẫn kiểm thử phục hồi vào một môi trường riêng, không phải quy trình chuyển đổi phiên bản hay cutover production.

## 1. Mục tiêu của một lần khôi phục tách biệt

Khôi phục backup vào một môi trường tách biệt (isolated restore) là cách chứng minh rằng bộ backup có thể được sử dụng để dựng lại dữ liệu và metadata mà không tác động tới hệ thống đang phục vụ ứng dụng. Môi trường này có thể là một VM, container, máy chủ thử nghiệm hoặc một object-storage namespace riêng.

Một lần restore thành công về mặt kỹ thuật chưa đủ để kết luận hệ thống đã sẵn sàng thay thế production. Cần kiểm tra cả dữ liệu, metadata, quyền truy cập, cấu hình, retention, truy vấn, dashboard và đường kết nối của các ứng dụng.

Mục tiêu của bài thực hành:

- Dựng một instance InfluxDB riêng, có data path, metadata path, port và thông tin xác thực được kiểm soát.
- Khôi phục backup vào instance đó hoặc vào một database/bucket mới có tên phân biệt.
- Phát hiện và xử lý xung đột database, retention policy, bucket, organization, token, metadata và object-storage state.
- Chứng minh dữ liệu có thể đọc được, timestamp và phạm vi thời gian đúng, query chạy được.
- Giữ cho Telegraf, ứng dụng và dashboard production không vô tình ghi hoặc đọc nhầm môi trường thử nghiệm.
- Ghi nhận giới hạn recovery point, thời gian restore và những cấu hình phải tái tạo thủ công.

Môi trường thử nghiệm phải có danh tính rõ ràng. Ví dụ:

| Thuộc tính | Production | Isolated restore |
|---|---|---|
| Host/service | influx-prod-01 | influx-restore-lab |
| HTTP port | 8086 hoặc 8181 | Port riêng, ví dụ 18086 hoặc 18181 |
| Database/bucket | telemetry | telemetry_drtest hoặc namespace riêng |
| Data path | Volume production | Volume riêng |
| Credentials | Secret production | Token thử nghiệm riêng hoặc token restore có kiểm soát |
| Client writes | Telegraf/ứng dụng thật | Chỉ generator/test client |
| Network | Mạng dịch vụ | Mạng quản trị/test, hạn chế egress |

Không chạy lệnh restore trên production chỉ vì muốn thử một bản backup. Một số kiểu restore thay thế metadata hoặc ghi đè toàn bộ object-storage state. Dùng tên mới không làm một thao tác destructive trở nên an toàn nếu lệnh vẫn trỏ tới đúng data directory hoặc bucket của production.

## 2. Các lớp cô lập cần thiết

### 2.1. Cô lập tiến trình và đường dẫn dữ liệu

Một máy có thể chạy nhiều instance InfluxDB nếu từng instance dùng port và data path riêng. Tuy nhiên, không được để hai tiến trình cùng mở một data directory hoặc cùng ghi vào một metadata directory.

Với InfluxDB 1.x, tách tối thiểu:

- HTTP bind address/port.
- RPC bind address/port phục vụ backup/restore.
- Data directory.
- Meta directory.
- Log/service identity.

Với InfluxDB 2.x, tách:

- HTTP endpoint.
- Engine path chứa TSM/WAL.
- Bolt path chứa metadata.
- CLI config path hoặc environment variables để tránh dùng nhầm token/host.
- Volume mount nếu chạy container.

Với InfluxDB 3 Core, tách:

- Local data directory hoặc object-storage bucket/container/prefix.
- Node ID namespace.
- Process/container và port.
- Credentials truy cập object storage.
- Cấu hình server và secrets.

Không mount cùng một volume production vào container thử nghiệm ở chế độ ghi. Nếu cần đọc bản snapshot ở storage cấp thấp, tạo bản sao độc lập hoặc snapshot clone theo cơ chế của storage provider.

### 2.2. Cô lập mạng và client

Restore test không nên nhận ghi dữ liệu thật. Trước khi start instance:

1. Dùng hostname hoặc IP riêng.
2. Chọn port chưa được production sử dụng.
3. Chỉ cho phép máy quản trị hoặc test runner truy cập.
4. Không đưa endpoint thử nghiệm vào DNS/service discovery production.
5. Không dùng lại cấu hình Telegraf đang chạy nếu output URL còn trỏ đến endpoint production hoặc lab.
6. Dùng token riêng, có quyền tối thiểu.
7. Đánh dấu rõ dashboard và datasource là RESTORE TEST.

Nếu dùng port khác nhưng vẫn cho Telegraf production truy cập, một cấu hình sai có thể khiến agent ghi vào dữ liệu thử nghiệm. Ngược lại, nếu dashboard production trỏ nhầm sang lab, người vận hành có thể đưa ra quyết định dựa trên dữ liệu cũ.

### 2.3. Đóng băng bằng chứng của backup

Trước restore, ghi nhận:

- Phiên bản InfluxDB nguồn và phiên bản CLI/restore tool.
- Thời điểm backup, định dạng và phạm vi database/bucket.
- Dung lượng, số file và checksum nếu quy trình backup có tạo checksum.
- Vị trí backup, quyền truy cập và encryption.
- Recovery point dự kiến (thời điểm mới nhất có thể khôi phục).
- Các cấu hình ngoài backup: TLS, systemd/container, environment variables, secret, plugin, proxy, DNS và firewall.

Không sửa trực tiếp bản backup gốc trong lúc thử nghiệm. Tạo một bản làm việc hoặc giữ bản gốc read-only để có thể lặp lại bài test.

## 3. Ma trận xung đột tài nguyên

Mỗi thế hệ InfluxDB có mô hình metadata và công cụ restore khác nhau. Hãy xác định resource nào được backup mang theo và resource nào tồn tại sẵn trên target.

| Thế hệ | Tài nguyên dễ xung đột | Hành vi/giới hạn quan trọng | Cách cô lập thường dùng |
|---|---|---|---|
| InfluxDB 1.x | Database, retention policy, shard metadata, tên database/RP | Restore portable online không ghi trực tiếp vào database đã tồn tại; có tùy chọn đổi tên database/RP | Target instance trống hoặc dùng -newdb/-newrp |
| InfluxDB 2.x | Bucket, bucket ID, organization, token, user, dashboard, task và KV metadata | Không restore đè bucket hiện hữu; --full thay thế time-series data và key-value metadata | --new-bucket cho restore một bucket; full restore chỉ trên server mới, có token đúng |
| InfluxDB 3 Core | Node ID namespace, catalog checkpoint/log, WAL, snapshots, Parquet files, object-store prefix | Restore thủ công ghi đè target state; cần khôi phục đúng cấu trúc và thứ tự | Object store/bucket/prefix riêng, node state riêng, node ID theo backup |
| Hạ tầng ngoài DB | Port, volume, service name, secrets, DNS, datasource, Telegraf output | Không nhất thiết nằm trong backup dữ liệu | Tái tạo riêng và xác minh trước khi kết nối client |

Một tên database hoặc bucket trùng không phải xung đột duy nhất. Có thể xảy ra trường hợp dữ liệu đã được restore nhưng token không còn hợp lệ, retention khác dự kiến, client ghi vào sai endpoint, hoặc metadata catalog không khớp với file dữ liệu.

### 3.1. Quyết định chiến lược restore trước khi chạy lệnh

| Mục tiêu | Cách chọn |
|---|---|
| Chỉ kiểm tra một database/bucket | Restore chọn lọc vào tên mới |
| Kiểm tra đầy đủ metadata và quyền | Full restore vào instance mới, tách biệt |
| So sánh dữ liệu backup với dữ liệu đang có | Restore sang database/bucket tạm, query đối chiếu |
| Khôi phục production bị hỏng | Dùng runbook disaster recovery riêng, có kiểm soát cutover |
| Chuyển sang thế hệ InfluxDB khác | Dùng quy trình migration/import/export tương ứng, không coi backup native là định dạng di trú |

Restore và migration là hai thao tác khác nhau. Backup native của một phiên bản không mặc nhiên có thể được khôi phục vào thế hệ khác. Nếu mục tiêu là InfluxDB 1.x sang 2.x hoặc 2.x sang 3, phải dùng quy trình nâng cấp/chuyển đổi dữ liệu được hỗ trợ cho phiên bản nguồn và đích.

## 4. InfluxDB 1.x: hiểu database, retention policy và backup format

### 4.1. Portable và legacy backup

InfluxDB OSS 1.13 có hai định dạng backup:

- **Portable format:** dùng cho InfluxDB OSS 1.5–1.13 và InfluxDB Enterprise tương thích. Đây là lựa chọn thông thường cho 1.5 trở lên.
- **Legacy format:** chủ yếu để tương thích với InfluxDB OSS 1.0–1.4.

Đừng thêm hoặc bỏ cờ -portable theo cảm tính. Restore tool phải đọc đúng định dạng backup đã tạo. Ghi lại version của influxd đã tạo backup và version target.

Tài liệu InfluxDB 1.x nêu source và target nên cùng version hoặc chỉ khác minor version, với ngoại lệ tương thích được ghi rõ cho một số trường hợp như 1.8 sang 1.11. Khi kiểm thử, ưu tiên cùng version cụ thể; nếu cần khác version, kiểm tra compatibility matrix/release notes trước.
Lưu ý về recovery point: tiện ích backup của InfluxDB 1.x bỏ qua WAL và dữ liệu còn trong in-memory cache. Vì vậy, các write chưa được flush thành shard data có thể không nằm trong backup. Với backup theo khoảng thời gian, nếu một shard có bất kỳ point nào nằm trong khoảng được chọn thì toàn bộ shard được đưa vào backup; kết quả restore có thể chứa dữ liệu ngoài biên thời gian yêu cầu.

### 4.2. Xung đột database

Restore utility của InfluxDB OSS 1.13 không restore portable backup trực tiếp vào database đã tồn tại. Nếu database đích trùng tên, lệnh có thể báo database metadata đã tồn tại.

Để giữ database hiện hữu, restore sang tên mới bằng -newdb. Ví dụ:

~~~bash
influxd restore -portable \
  -db production_metrics \
  -newdb drtest_production_metrics \
  /backups/influxdb1/2026-12-01/
~~~

Ở đây:

- -db là tên database trong backup.
- -newdb là tên database mới trên target.
- Đường dẫn cuối là thư mục backup portable.

Tên database thử nghiệm nên có prefix/suffix rõ ràng, ví dụ drtest_, restore_ hoặc ngày kiểm thử. Tránh dùng lại tên production nếu target chứa database khác hoặc được chia sẻ cho nhiều nhóm.

### 4.3. Xung đột retention policy

Trong InfluxDB 1.x, retention policy (RP) là một phần của database. Nếu retention policy cần restore đã tồn tại trên target, dùng -newrp để đổi tên RP đích.

Ví dụ:

~~~bash
influxd restore -portable \
  -db production_metrics \
  -newdb drtest_production_metrics \
  -rp autogen \
  -newrp drtest_autogen \
  /backups/influxdb1/2026-12-01/
~~~

Sau restore, kiểm tra RP:

~~~sql
SHOW RETENTION POLICIES ON "drtest_production_metrics";
SHOW SHARDS;
~~~

Cần xác minh:

- RP được restore có duration, replica và shard group duration phù hợp.
- Default RP có đúng không.
- Shard time range bao phủ khoảng thời gian mong đợi.
- Query có tham chiếu database/RP đúng tên mới.
- Continuous query hoặc Kapacitor task (nếu dùng) có được tái tạo/điều chỉnh riêng không.

Không đổi tên RP chỉ để lệnh restore chạy qua nếu dashboard hoặc query phụ thuộc vào tên cũ. Hãy cập nhật datasource/query trong môi trường lab theo namespace mới.

### 4.4. Restore vào database đã tồn tại bằng database tạm

Nếu mục tiêu là so sánh backup với database hiện có mà không ghi đè dữ liệu đích, restore sang database tạm rồi query/copy có chọn lọc.

~~~bash
influxd restore -portable \
  -db production_metrics \
  -newdb restore_tmp_metrics \
  /backups/influxdb1/2026-12-01/
~~~

Sau khi kiểm tra, có thể query database tạm bằng InfluxQL. Nếu cần merge dữ liệu vào database khác, thực hiện bằng quy trình copy dữ liệu được kiểm soát và kiểm tra duplicate point identity. Không xóa database tạm trước khi lưu bằng chứng kiểm thử.

Offline legacy restore có thể ghi đè dữ liệu trong database đích; đây là thao tác destructive. Chỉ dùng khi đã dừng đúng instance, xác định chính xác datadir và metadir, và đang thao tác trên target riêng.

### 4.5. Cô lập RPC và service InfluxDB 1.x

InfluxDB 1.x backup/restore utilities dùng TCP RPC, mặc định bind vào 127.0.0.1:8088. Khi chạy nhiều instance, không để RPC service của lab trùng với production hoặc mở RPC ra mạng không tin cậy.

Một cấu hình lab cần có:

- HTTP bind riêng, ví dụ 127.0.0.1:18086.
- RPC bind riêng, ví dụ 127.0.0.1:18088.
- Data directory riêng.
- Meta directory riêng.
- Service name/container name riêng.
- Log path riêng.

Ví dụ minh họa cấu hình server:

~~~toml
[meta]
  dir = "/var/lib/influxdb-restore-lab/meta"

[data]
  dir = "/var/lib/influxdb-restore-lab/data"
  wal-dir = "/var/lib/influxdb-restore-lab/wal"

[http]
  bind-address = "127.0.0.1:18086"

# Bind address của backup/restore RPC nằm ở root config.
bind-address = "127.0.0.1:18088"
~~~

Đây là cấu hình minh họa cho layout InfluxDB 1.x; xác nhận file config thực tế và section đúng theo bản phát hành đang chạy. Không copy nguyên cấu hình production rồi chỉ đổi HTTP port: các data/meta/RPC path vẫn có thể trỏ vào dữ liệu production.

## 5. InfluxDB 2.x: bucket và metadata key-value

### 5.1. Backup CLI và giới hạn phiên bản

InfluxDB OSS 2.x dùng CLI:

~~~bash
influx backup /backups/influxdb2/2026-12-01 \
  --host http://127.0.0.1:8086 \
  --token "$INFLUX_OPERATOR_TOKEN"
~~~

Lệnh backup cần token có quyền phù hợp, thường là operator/root authorization theo tài liệu. influx backup của CLI 2.10 không tương thích với server trước InfluxDB 2.0.0; không dùng lệnh này để backup InfluxDB 1.x. InfluxDB Cloud cũng không được backup bằng lệnh influx backup này.

Ghi lại version của server và CLI. Đảm bảo backup directory hoàn tất và được sao chép ra vị trí độc lập trước khi kiểm thử restore.

### 5.2. Xung đột bucket

influx restore không restore dữ liệu vào bucket đã tồn tại. Nếu bucket trùng tên, dùng --new-bucket để tạo bucket mới.

Ví dụ restore riêng bucket telemetry vào bucket thử nghiệm:

~~~bash
influx restore \
  --host http://127.0.0.1:18086 \
  --org operations \
  --token "$RESTORE_TOKEN" \
  --bucket telemetry \
  --new-bucket telemetry_drtest \
  /backups/influxdb2/2026-12-01/
~~~

Lệnh này giả định organization operations đã tồn tại trên target và CLI token có quyền cần thiết. Nếu organization hoặc bucket metadata chưa có, chuẩn bị target theo đúng quy trình CLI hoặc chọn full restore trên một server mới.

Sau khi restore, kiểm tra bucket:

~~~bash
influx bucket list \
  --host http://127.0.0.1:18086 \
  --org operations \
  --token "$RESTORE_TOKEN"
~~~

Xác nhận bucket đích có retention phù hợp, đúng organization và không ghi nhầm vào bucket production.

### 5.3. Full restore thay thế key-value metadata

Trong InfluxDB 2.x, influx restore --full khôi phục toàn bộ time-series data và key-value metadata của server, bao gồm các đối tượng như token, user và dashboard. Đây không phải thao tác merge metadata vào một server đang dùng chung.

Ví dụ full restore:

~~~bash
influx restore \
  --host http://127.0.0.1:18086 \
  --token "$SOURCE_ADMIN_TOKEN" \
  --full \
  /backups/influxdb2/2026-12-01/
~~~

Chỉ chạy trên một server mới được dựng riêng cho bài test. Trên server target đã có dữ liệu, full restore có thể thay thế metadata và làm thay đổi token/user/dashboard hiện tại.

### 5.4. Xung đột admin token khi full restore

Khi full restore lên server mới, admin token được dùng để bootstrap target cần khớp với admin token của source backup theo quy trình restore. Lý do là restore gồm nhiều request: bước đầu thay key-value store và có thể thay luôn token vừa dùng để xác thực; request sau cần token phù hợp để tiếp tục.

Nếu setup target bằng token tự sinh khác với token của source, restore có thể thất bại giữa chừng và các request tiếp theo không xác thực được.

Quy trình:

1. Lấy và bảo quản admin token cần thiết từ source theo chính sách secret.
2. Setup server lab mới với token phù hợp theo tài liệu restore.
3. Chạy full restore vào endpoint lab.
4. Xác minh token, user và dashboard sau restore.
5. Không đưa token source vào môi trường dùng chung; chỉ cấp quyền cho người thực hiện bài kiểm thử.

Ví dụ setup target:

~~~bash
influx setup \
  --host http://127.0.0.1:18086 \
  --username restore-admin \
  --password "$RESTORE_ADMIN_PASSWORD" \
  --org operations \
  --bucket bootstrap \
  --token "$SOURCE_ADMIN_TOKEN"
~~~

Sau đó chạy influx restore --full với host/token tương ứng. Các giá trị bí mật phải được inject từ secret store hoặc biến môi trường; không lưu token thật trong script, shell history chia sẻ hoặc tài liệu.

### 5.5. Token hashing từ InfluxDB OSS 2.9.0+

Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Backup tạo từ instance có token hashing có thể không chứa plaintext operator token. Với full restore, dùng --operator-token theo hướng dẫn và yêu cầu influx CLI v2.8.0+.

Ví dụ:

~~~bash
influx restore \
  --host http://127.0.0.1:18086 \
  --token "$SOURCE_ADMIN_TOKEN" \
  --full \
  --operator-token "$SOURCE_OPERATOR_TOKEN" \
  /backups/influxdb2/2026-12-01/
~~~

Phân biệt:

- --token: token dùng để kết nối/xác thực với server theo CLI.
- --operator-token: token operator cung cấp cho quá trình full restore backup có token đã hash.

Lưu token plaintext trước khi nâng cấp lên 2.9.0+ nếu quy trình restore cần dùng lại. Token đã được hash không thể khôi phục ngược thành plaintext từ bản lưu trữ.

### 5.6. Khi nào chọn bucket restore và khi nào chọn full restore?

| Nhu cầu | Lựa chọn |
|---|---|
| Chỉ xác minh dữ liệu một bucket | Restore bucket với --new-bucket |
| So sánh dữ liệu giữa hai bucket | Restore vào bucket thử nghiệm, query đối chiếu |
| Khôi phục user/token/dashboard cùng dữ liệu | --full trên server lab mới |
| Giữ nguyên metadata target hiện tại | Tránh --full; restore chọn lọc vào bucket mới |
| Thử quy trình xác thực sau DR | Full restore trên target mới và kiểm tra token đã hash |

Không dùng --full chỉ vì muốn đổi tên bucket. Full restore có phạm vi rộng hơn và thay thế key-value metadata của server.

## 6. InfluxDB 3 Core: object storage và node state

### 6.1. Khác biệt cơ bản

InfluxDB 3 Core lưu data và metadata trong object storage. Theo tài liệu hiện hành, Core không có lệnh backup/restore built-in tương tự CLI InfluxDB 2.x; backup/restore được thực hiện bằng quy trình sao chép thủ công các file object storage theo thứ tự quy định.

Các backend được hỗ trợ gồm:

- Filesystem/local directory.
- AWS S3 và S3-compatible storage như MinIO.
- Azure Blob Storage.
- Google Cloud Storage.

Quy trình này không áp dụng cho memory-based object store. Khi thử restore, dùng một target object store riêng; không đồng bộ backup trở lại bucket/prefix production.

### 6.2. Các thành phần trong node state

| Đường dẫn | Vai trò | Lưu ý khi restore |
|---|---|---|
| NODE_ID/_catalog_checkpoint | Checkpoint của catalog | Phải khớp với catalog log và dữ liệu |
| NODE_ID/catalog/ | Catalog log, theo dõi thay đổi metadata | Không bỏ qua |
| NODE_ID/wal/ | Write-ahead log chứa dữ liệu đã ghi | Có thể chứa dữ liệu chưa thành Parquet snapshot |
| NODE_ID/snapshots/ | Snapshot mô tả/điểm tham chiếu đến Parquet files | Cần restore cùng dữ liệu Parquet |
| NODE_ID/dbs/DB/TABLE/DATE/ | Parquet files theo database/table/thời gian | Phải giữ cấu trúc thư mục |
| NODE_ID/table-snapshots/ | Table snapshots được tạo lại khi restart | Có thể bỏ khỏi backup; tự sinh lại |

node_id là một phần của namespace node state. Khi dựng môi trường restore, giữ node ID tương ứng với backup nhưng đặt dưới một object store/bucket/prefix và data directory riêng. Không để node lab và production cùng ghi vào cùng namespace.

### 6.3. Thứ tự backup và restore

Thứ tự sao chép khi backup:

1. snapshots/
2. dbs/
3. wal/
4. catalog/
5. _catalog_checkpoint

Thứ tự khôi phục là ngược lại:

1. _catalog_checkpoint
2. catalog/
3. wal/
4. dbs/
5. snapshots/

Thứ tự này nhằm giữ tính nhất quán giữa catalog, WAL, snapshot và Parquet data. Thực hiện trong downtime hoặc thời điểm tải thấp; sao chép trong lúc hệ thống hoạt động có thể tạo bản backup không nhất quán. Nếu có filesystem/storage snapshot nhất quán, có thể dùng theo quy trình đã kiểm chứng.

### 6.4. Khôi phục vào local filesystem riêng

Ví dụ dưới đây minh họa trình tự; thay NODE_ID, đường dẫn backup và target directory bằng giá trị đã xác minh. Không chạy trên data directory production.

~~~bash
NODE_ID="node-a"
BACKUP_DIR="/backup/influx3/2026-12-01/node-a"
DATA_DIR="/srv/influx3-restore-lab"

# Dừng đúng tiến trình lab.
systemctl stop influxdb3-core-restore-lab

# Target phải là data directory riêng đã xác nhận.
mkdir -p "$DATA_DIR/$NODE_ID"

# Khôi phục theo thứ tự catalog -> WAL -> Parquet -> snapshots.
cp "$BACKUP_DIR/_catalog_checkpoint" "$DATA_DIR/$NODE_ID/"
cp -r "$BACKUP_DIR/catalog" "$DATA_DIR/$NODE_ID/"
cp -r "$BACKUP_DIR/wal" "$DATA_DIR/$NODE_ID/"
cp -r "$BACKUP_DIR/dbs" "$DATA_DIR/$NODE_ID/"
cp -r "$BACKUP_DIR/snapshots" "$DATA_DIR/$NODE_ID/"

# Đặt quyền theo user chạy InfluxDB Core trên lab.
chown -R influxdb:influxdb "$DATA_DIR/$NODE_ID"

# Khởi động đúng service lab.
systemctl start influxdb3-core-restore-lab
~~~

Ví dụ này không bao gồm bước xóa dữ liệu cũ. Cách an toàn là dùng một target directory mới, rỗng, sau khi đã xác nhận đường dẫn. Tài liệu Core có ví dụ clear target trước restore, nhưng thao tác xóa đệ quy chỉ được phép trên namespace test đã được kiểm tra độc lập; không biến một biến shell sai thành lệnh xóa dữ liệu production.

Với Docker, dùng volume mount riêng cho data và backup. Đảm bảo container user đọc được file đã restore và giữ đúng mount path khi khởi động lại.

### 6.5. Khôi phục vào S3 hoặc object storage tương thích

Khi dùng S3, tạo bucket/prefix restore riêng, ví dụ:

- Source production: s3://influx-prod/node-a/
- Backup archive: s3://influx-backups/restore-point-2026-12-01/node-a/
- Target lab: s3://influx-restore-lab/node-a/

Khôi phục từ backup archive vào target lab theo thứ tự đã nêu. Không dùng --delete hoặc thao tác đồng bộ ngược về bucket production. Kiểm tra account, bucket, region, encryption, IAM role và endpoint MinIO trước khi chạy.

Với Core, object store là nguồn dữ liệu và catalog state. Backend phải cung cấp strong read-after-write, strong list-after-write và conditional PUT semantics theo yêu cầu của Core. Một object store không đáp ứng semantics này có thể gây catalog split-brain, stale reads hoặc cảnh báo node state.

### 6.6. Recovery point và dữ liệu sau snapshot

InfluxDB 3 Core khôi phục về một thời điểm nhất quán tương ứng với snapshot mới nhất có trong backup. Dữ liệu được ghi sau snapshot có thể không xuất hiện nếu WAL liên quan đã bị xóa sau đó. Parquet file không còn snapshot reference sẽ bị bỏ qua.

Vì vậy, khi nghiệm thu cần xác định:

- Timestamp mới nhất thực sự có thể query sau restore.
- Snapshot mới nhất trong backup.
- WAL có nằm trong bản backup hay không.
- Có khoảng dữ liệu nào sau snapshot không được khôi phục.
- Các Parquet file được catalog tham chiếu có tồn tại đầy đủ không.

Không diễn giải “copy xong tất cả file” thành “không mất dữ liệu đến thời điểm hiện tại”. Recovery point phụ thuộc snapshot/WAL và thời điểm backup.

### 6.7. Các file không cần sao chép

table-snapshots/ được tài liệu Core đánh dấu là không cần đưa vào backup thông thường vì file bị ghi đè định kỳ và được tái tạo khi server restart. Bỏ thư mục này giúp giảm dung lượng backup. Không tự ý bỏ snapshots/, catalog/, wal/, dbs/ hoặc _catalog_checkpoint.

## 7. Xử lý xung đột theo từng loại tài nguyên

### 7.1. Xung đột tên database/bucket

Triệu chứng:

- InfluxDB 1.x báo database metadata đã tồn tại.
- InfluxDB 2.x báo không thể restore vào bucket hiện hữu.
- InfluxDB 3 Core khởi động với catalog/database state cũ hoặc target object storage chứa dữ liệu trước đó.

Cách xử lý:

1. Xác định resource trong backup.
2. Kiểm tra target có resource cùng tên hay không.
3. Nếu muốn giữ target, dùng tên mới theo khả năng của phiên bản (-newdb, --new-bucket).
4. Nếu cần giữ nguyên tên, dùng target instance/namespace sạch thay vì xóa resource đang được ứng dụng dùng.
5. Ghi lại mapping tên cũ → tên mới để điều chỉnh query và dashboard.

### 7.2. Xung đột retention policy và retention duration

InfluxDB 1.x có retention policy trong database. Restore RP vào database có RP cùng tên cần xử lý bằng -newrp hoặc target database mới.

InfluxDB 2.x gắn retention duration với bucket. Khi restore sang --new-bucket, kiểm tra retention duration của bucket mới; đừng mặc định nó đã đúng như production chỉ vì dữ liệu đã được khôi phục.

InfluxDB 3 Core không dùng cùng mô hình retention policy của InfluxDB 1.x. Quản trị database/table và lifecycle data phụ thuộc phiên bản/triển khai Core; không mang nguyên lệnh CREATE RETENTION POLICY sang Core.

### 7.3. Xung đột organization và bucket ID trong InfluxDB 2.x

Tên organization có thể giống nhau nhưng ID trên hai instance không nhất thiết giống. Bucket cũng có cả name và ID. Khi restore chọn lọc, xác định organization đích trong CLI và bucket được ánh xạ sang tên mới.

Không copy bucket ID từ backup rồi tạo resource thủ công với ID trùng. Dùng CLI restore để tạo resource theo metadata backup và các cờ mapping được hỗ trợ. Nếu target cần full restore, dựng server mới và khôi phục toàn bộ key-value metadata theo đúng token flow.

### 7.4. Xung đột token và user

Trong InfluxDB 2.x, full restore thay thế key-value store chứa token, user và các metadata khác. Các token hiện tại của target có thể không còn hoạt động sau restore.

Trước khi full restore vào lab:

- Không dùng chung token của production client nếu không cần.
- Ghi lại token quản trị cần thiết theo chính sách secret.
- Xác định token hashing version.
- Chuẩn bị quy trình đăng nhập/CLI sau restore.
- Tạo token thử nghiệm mới sau khi restore nếu cần.
- Không để agent production dùng token/host của lab.

Đối với InfluxDB 1.x, user/privilege và auth config cần được kiểm tra theo backup format và metadata thực tế. Đừng giả định một portable data backup đồng nghĩa mọi cấu hình service, TLS và secret ngoài DB cũng đã được khôi phục.

### 7.5. Xung đột metadata ngoài dữ liệu

Những đối tượng sau có thể cần kiểm tra hoặc tái tạo ngoài dữ liệu time-series:

- Dashboard và datasource.
- Task, notification rule và check.
- Continuous query, Kapacitor task và subscription ở hệ 1.x.
- Telegraf config, environment variables và secret.
- TLS certificate, reverse proxy, DNS và firewall.
- Systemd unit, Docker Compose, Kubernetes Secret/ConfigMap và volume mount.
- Script export/import, cron job và backup schedule.

Full restore InfluxDB 2.x có thể khôi phục một số metadata nội bộ như dashboard/task/token, nhưng không thay thế việc phục hồi toàn bộ hạ tầng bên ngoài server.

## 8. Kiểm tra tính nhất quán trước và sau restore

### 8.1. Trước restore

Tạo một manifest cho lần test:

| Trường | Giá trị cần ghi |
|---|---|
| Backup ID | Tên thư mục hoặc object prefix |
| Source version | Phiên bản chính xác |
| Target version | Phiên bản chính xác |
| Backup format | Legacy/portable, OSS 2.x CLI, Core object-store copy |
| Source resource | Database/RP hoặc organization/bucket hoặc node ID |
| Target resource | Tên mới hoặc namespace riêng |
| Backup time | Thời điểm hoàn tất backup |
| Expected recovery point | Mốc dữ liệu mới nhất dự kiến |
| Backup size | Dung lượng và số file |
| Checksum | Thuật toán và kết quả nếu có |
| Restore operator | Người chạy và thời gian |

Kiểm tra version tương thích trước khi chạy. Nếu target không đáp ứng yêu cầu version, dừng và chuyển sang quy trình upgrade/migration đã hỗ trợ.

### 8.2. Sau restore: kiểm tra server và metadata

Kiểm tra:

- Service/process đã khởi động.
- Health/readiness endpoint trả trạng thái sẵn sàng.
- Log không có lỗi catalog, shard, WAL, permission hoặc schema.
- Data directory và object storage có đúng quyền.
- Database/bucket/organization/table xuất hiện.
- Retention duration và policy đúng.
- Query endpoint và authentication hoạt động.
- Token dùng để restore không bị nhầm với token của client production.

Với InfluxDB 1.x, có thể dùng InfluxQL:

~~~sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "drtest_production_metrics";
SHOW SHARDS;
~~~

Với InfluxDB 2.x, kiểm tra organization và bucket bằng CLI:

~~~bash
influx org list \
  --host http://127.0.0.1:18086 \
  --token "$RESTORE_TOKEN"

influx bucket list \
  --host http://127.0.0.1:18086 \
  --org operations \
  --token "$RESTORE_TOKEN"
~~~

Với InfluxDB 3 Core, dùng SQL/API tương ứng với bản phát hành đang chạy để liệt kê database/table và truy vấn dữ liệu. Không giả định InfluxQL SHOW RETENTION POLICIES áp dụng cho Core.

### 8.3. Sau restore: kiểm tra dữ liệu

Chọn một tập metric đại diện:

- Metric có ingest liên tục.
- Metric ít được ghi nhưng quan trọng.
- Một measurement/table có tag cardinality cao.
- Một series có dữ liệu cũ và mới.
- Một nguồn có dữ liệu đến trễ hoặc backfill.
- Một khoảng thời gian có thể đối chiếu với log nghiệp vụ.

Đối chiếu:

1. Timestamp đầu tiên và cuối cùng.
2. Số series/tag set hoặc số bảng liên quan.
3. Giá trị min/max/mean trên cùng khoảng thời gian.
4. Điểm dữ liệu ở các mốc được chọn.
5. Field type và tag value.
6. Query latency và lỗi query.
7. Dữ liệu trước/sau recovery point.

Không chỉ kiểm tra một query SELECT * LIMIT 10; truy vấn đó không chứng minh dữ liệu của toàn bộ khoảng thời gian đã được khôi phục.

### 8.4. Kiểm tra query và ứng dụng

- Chạy các query dashboard quan trọng.
- Kiểm tra Flux task hoặc InfluxQL query có tham chiếu đúng database/bucket mới.
- Xác minh time zone, timestamp precision và khoảng thời gian.
- Chạy một Telegraf test agent riêng nếu cần xác nhận write path.
- Không mở route production đến lab chỉ để “thử xem client có chạy không”.
- Xác nhận token có đúng quyền đọc/ghi và scope.

## 9. Runbook khôi phục tách biệt

### Bước 1 — Khai báo phạm vi

- Xác định phiên bản nguồn và target.
- Chọn restore toàn bộ hay một database/bucket.
- Chọn recovery point.
- Ghi resource names và mapping dự kiến.
- Xác định người chịu trách nhiệm kiểm tra dữ liệu.

### Bước 2 — Dựng target rỗng

- Cấp VM/container hoặc object-storage namespace riêng.
- Tạo volume/data path riêng.
- Chọn port và service name riêng.
- Cấu hình TLS/secret test.
- Chặn client production.
- Kiểm tra target chưa có dữ liệu quan trọng.

### Bước 3 — Xác minh backup

- Kiểm tra backup directory/prefix.
- Xác minh checksum nếu có.
- Kiểm tra quyền đọc.
- Đọc manifest phiên bản và backup format.
- Xác nhận dung lượng trống cho restore và hoạt động sau restore.

### Bước 4 — Chọn chiến lược xử lý xung đột

- InfluxDB 1.x: target DB mới hoặc -newdb; nếu RP xung đột, dùng -newrp.
- InfluxDB 2.x: bucket mới với --new-bucket; full restore chỉ vào server mới và chuẩn bị token đúng.
- InfluxDB 3 Core: target object store/prefix mới, node ID theo backup, target node state riêng.

### Bước 5 — Chạy restore và lưu log

- Chạy lệnh bằng account có quyền phù hợp.
- Ghi command, thời gian bắt đầu/kết thúc và exit status.
- Giữ log/response body.
- Không chạy lại lệnh destructive chỉ vì output terminal bị cắt; xác minh trạng thái trước.
- Nếu restore lỗi, dừng và theo đúng hướng dẫn recovery của phiên bản; không xóa thư mục tạm hoặc WAL tùy tiện.

### Bước 6 — Kiểm tra sau restore

- Service ready.
- Metadata và resource names đúng.
- Query đại diện thành công.
- Timestamp/recovery point đúng.
- Dashboard và task cần thiết hoạt động.
- Không có client production kết nối nhầm.

### Bước 7 — Ghi kết quả

Ghi lại:

- Backup được dùng.
- Target version và cấu hình.
- Resource mapping.
- Thời gian restore.
- Recovery point thực tế.
- Các lỗi hoặc thao tác thủ công.
- Dữ liệu/metadata thiếu.
- Thời gian để query và ứng dụng lab sẵn sàng.
- Các bước còn cần nếu thực hiện DR production.

## 10. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| InfluxDB 1.x báo database đã tồn tại | Target có database cùng tên | Dùng target trống hoặc -newdb |
| InfluxDB 1.x báo retention policy tồn tại | RP cùng tên đã có | Restore RP bằng -newrp hoặc target DB mới |
| InfluxDB 1.x restore lỗi format | Dùng sai portable/legacy | Xác định backup format và dùng đúng cờ |
| InfluxDB 1.x target version không tương thích | Khác version ngoài compatibility được hỗ trợ | Dựng target version tương thích hoặc dùng migration path |
| InfluxDB 2.x báo bucket tồn tại | Restore vào bucket hiện hữu | Dùng --new-bucket hoặc target sạch |
| InfluxDB 2.x full restore thất bại ở bước auth sau | Admin token target khác token source | Setup target bằng token đúng theo restore docs |
| InfluxDB 2.x backup 2.9+ không có plaintext operator token | Token hashing | Dùng --operator-token và CLI đủ version |
| InfluxDB 2.x token hiện tại không còn hoạt động | Full restore thay key-value metadata | Dùng token sau restore, tạo token lab mới khi cần |
| InfluxDB 3 Core báo catalog inconsistency | Thiếu/mismatch checkpoint, catalog, WAL, snapshots hoặc Parquet | Kiểm tra lại backup set và thứ tự restore |
| InfluxDB 3 Core không thấy dữ liệu mới nhất | WAL/snapshot recovery point không bao phủ write mới nhất | Xác định snapshot/WAL backup và RPO thực tế |
| InfluxDB 3 Core target có dữ liệu lạ | Dùng object store/prefix không rỗng | Tạo target namespace sạch; tránh trộn object state |
| Container không đọc file restore | Owner/permission hoặc volume mount sai | Sửa quyền theo user container và kiểm tra mount |
| Query trả dữ liệu nhưng sai khoảng thời gian | Timestamp precision, time zone hoặc recovery point | Đối chiếu timestamp nguồn và precision |
| Dashboard lab hiển thị production data | Datasource/URL bị trỏ nhầm | Đổi endpoint và đánh dấu datasource rõ ràng |
| Telegraf production ghi vào lab | Output URL/token bị dùng nhầm | Chặn network, tách secret và cấu hình agent |

## 11. Không nhầm restore, clone và migration

| Thao tác | Mục đích | Điều cần lưu ý |
|---|---|---|
| Restore | Khôi phục state từ backup | Có thể thay thế hoặc tạo resource theo quy tắc version |
| Clone | Tạo bản sao độc lập để test/điều tra | Cần tách data path/object store, identity, network và credentials |
| Migration | Chuyển dữ liệu/schema giữa các thế hệ hoặc hệ thống | Cần chuyển đổi line protocol, query language, metadata và semantics |
| Replication | Duy trì bản sao cập nhật liên tục | Không thay thế backup độc lập; có thể sao chép cả dữ liệu lỗi/xóa nhầm |

Một bản clone được tạo bằng cách copy trực tiếp data directory khi server đang chạy có thể không nhất quán. Dùng backup/restore hoặc snapshot có cơ chế consistency rõ ràng. Không gắn cùng object store namespace cho hai InfluxDB 3 Core node độc lập để tạo “bản clone”.

## 12. Bài thực hành: phục hồi một bucket InfluxDB 2.x vào lab

### 12.1. Kịch bản

Production có InfluxDB OSS 2.x với:

- Organization operations.
- Bucket plant_telemetry.
- Dashboard giám sát nhiệt độ và áp suất.
- Token quản trị được giữ trong secret store.

Mục tiêu là khôi phục dữ liệu bucket sang plant_telemetry_drtest trên một InfluxDB lab mới ở port 18086, không thay đổi bucket production.

### 12.2. Dựng server lab

Cấp VM/container riêng và mount engine path riêng. Khởi động InfluxDB lab trên 127.0.0.1:18086, kiểm tra /health và /ready, rồi setup organization/bucket bootstrap theo phiên bản server.

Không mount production engine path. Không mở port lab ra mạng client production.

### 12.3. Restore bucket sang tên mới

~~~bash
influx restore \
  --host http://127.0.0.1:18086 \
  --org operations \
  --token "$RESTORE_TOKEN" \
  --bucket plant_telemetry \
  --new-bucket plant_telemetry_drtest \
  /backups/influxdb2/2026-12-01/
~~~

Nếu organization chưa tồn tại, tạo organization lab trước theo CLI. Không dùng --full trong bài thực hành này vì mục tiêu chỉ là kiểm tra một bucket và giữ metadata target riêng.

### 12.4. Nghiệm thu

- Liệt kê bucket và xác nhận plant_telemetry_drtest.
- Query một measurement có dữ liệu mới và một measurement có dữ liệu lịch sử.
- So sánh timestamp min/max với manifest backup.
- Kiểm tra tag/field type và số series đại diện.
- Mở dashboard lab bằng datasource lab.
- Xác nhận dashboard production vẫn trỏ đúng production.
- Ghi lại thời gian restore và khoảng thời gian dữ liệu có thể query.

Nếu dữ liệu đúng, ghi nhận bài test thành công. Nếu sai, giữ lại log, backup ID và target để điều tra; không xóa bằng chứng trước khi xác định nguyên nhân.

## 13. Checklist trước khi tuyên bố restore test thành công

### Isolation

- [ ] Host/service/port của lab riêng biệt.
- [ ] Data/meta path hoặc object store/prefix riêng.
- [ ] Node ID và namespace đúng theo backup.
- [ ] Client production không thể ghi vào lab.
- [ ] Token/secret và CLI config không bị trộn.
- [ ] Dashboard/datasource được đánh dấu rõ là lab.

### Compatibility

- [ ] Server version và backup format tương thích.
- [ ] CLI version đáp ứng yêu cầu của server/backup.
- [ ] Không nhầm InfluxDB 1.x portable với CLI backup 2.x.
- [ ] Không dùng native backup restore như một lệnh migration giữa major versions.
- [ ] Đã đọc release notes cho version cụ thể.

### Resource conflicts

- [ ] Database/bucket đã kiểm tra tên tồn tại.
- [ ] Retention policy/duration đã đối chiếu.
- [ ] Organization và bucket ID đã được xử lý đúng.
- [ ] Full restore 2.x chỉ chạy trên server lab mới.
- [ ] Admin/operator token đã chuẩn bị theo token hashing.
- [ ] Core object storage target không chứa production state.

### Data integrity

- [ ] Catalog/metadata đọc được.
- [ ] Timestamp đầu/cuối khớp recovery point.
- [ ] Query đại diện chạy thành công.
- [ ] Tag/field type đúng.
- [ ] Có dữ liệu ở các khoảng thời gian quan trọng.
- [ ] WAL/snapshot và giới hạn RPO được ghi nhận.

### Operational readiness

- [ ] Service health/readiness bình thường.
- [ ] Log không có lỗi restore/corruption/permission.
- [ ] Token và quyền query/write đã xác minh.
- [ ] Dashboard/task quan trọng được kiểm tra.
- [ ] Có log lệnh và thời gian restore.
- [ ] Có kết luận pass/fail và danh sách thiếu sót.

## 14. Bài tập và lời giải

### Bài 1 — InfluxDB 1.x database name collision

Target InfluxDB 1.13 đã có database metrics. Backup cũng chứa database metrics. Muốn giữ database hiện tại và kiểm tra bản backup, làm thế nào?

**Đáp án:** Restore sang tên mới bằng -newdb, ví dụ -db metrics -newdb metrics_drtest. Không dùng offline legacy restore vào database đang có dữ liệu vì offline restore có thể ghi đè.

### Bài 2 — Retention policy collision

Database đích đã có RP autogen, backup cũng chứa RP đó. Cần dùng tùy chọn nào?

**Đáp án:** Dùng -newrp để đặt tên RP đích khác, hoặc restore vào database mới chưa có RP trùng tên.

### Bài 3 — Sai backup format

Backup InfluxDB 1.x được tạo portable nhưng lệnh restore không có -portable. Rủi ro là gì?

**Đáp án:** Restore tool có thể diễn giải sai định dạng. Xác minh format và dùng đúng cờ -portable cho backup portable.

### Bài 4 — InfluxDB 2.x bucket collision

Target đã có bucket plant_telemetry. influx restore không thể restore đè vào bucket này. Cách xử lý an toàn?

**Đáp án:** Dùng --new-bucket plant_telemetry_drtest hoặc target instance trống. Không xóa bucket production đang sử dụng chỉ để chạy test.

### Bài 5 — Full restore và token

Full restore lên server lab mới nhưng token target tự sinh khác token admin source. Restore có thể gặp vấn đề gì?

**Đáp án:** Restore key-value store có thể thay token dùng cho request tiếp theo, khiến request tiếp theo không xác thực được. Setup target bằng admin token phù hợp với source theo hướng dẫn restore.

### Bài 6 — Token hashing

Backup được tạo từ InfluxDB OSS 2.9.0+ và không có plaintext operator token. Cần điều kiện gì?

**Đáp án:** Dùng influx CLI v2.8.0+ và cung cấp --operator-token cho full restore theo tài liệu.

### Bài 7 — Full restore có phù hợp cho một bucket?

Mục tiêu chỉ là kiểm tra một bucket nhưng operator định dùng --full. Có nên không?

**Đáp án:** Không cần. Restore bucket sang tên mới bằng --new-bucket; --full thay cả time-series data và key-value metadata như token, user, dashboard.

### Bài 8 — InfluxDB 3 Core cùng object store

Một node lab được cấu hình trỏ vào cùng object-store prefix với production. Đây có phải môi trường isolated không?

**Đáp án:** Không. Cả hai node có thể đọc/ghi cùng node state/catalog. Tạo bucket hoặc prefix riêng, giữ cấu trúc backup và node ID tương ứng trong namespace riêng.

### Bài 9 — Thứ tự restore Core

Trong Core, vì sao phải restore checkpoint/catalog/WAL/dbs/snapshots theo thứ tự quy định?

**Đáp án:** Các thành phần phải nhất quán với nhau. Catalog mô tả trạng thái và tham chiếu dữ liệu; WAL, Parquet và snapshots phải tương ứng với checkpoint/catalog.

### Bài 10 — Dữ liệu mới nhất bị thiếu

Core restore thành công nhưng thiếu một số write sau snapshot. Có thể giải thích thế nào?

**Đáp án:** Recovery point là thời điểm nhất quán của snapshot mới nhất trong backup. Dữ liệu sau snapshot có thể vắng mặt nếu WAL liên quan đã bị xóa sau khi backup.

### Bài 11 — Restore khác migration

Có thể lấy backup native InfluxDB 1.x và chạy thẳng lệnh restore vào InfluxDB 3 Core không?

**Đáp án:** Không. Backup native theo thế hệ không phải định dạng migration chung. Dùng quy trình export/import hoặc migration được hỗ trợ cho source/target.

### Bài 12 — Datasource trỏ nhầm

Dữ liệu lab đã restore đúng nhưng dashboard production hiển thị dữ liệu cũ. Cần kiểm tra gì?

**Đáp án:** Kiểm tra URL, organization, bucket, token và datasource của dashboard. Đặt tên datasource lab rõ ràng và không thay datasource production.

### Bài 13 — Restore directory khi container chạy

Một operator copy file vào data directory trong lúc InfluxDB Core đang chạy. Vì sao có rủi ro?

**Đáp án:** Sao chép khi database hoạt động có thể tạo backup/restore state không nhất quán. Dừng đúng target instance hoặc dùng storage snapshot nhất quán theo quy trình.

### Bài 14 — Xác nhận dữ liệu

Một query LIMIT 10 trả dữ liệu sau restore. Có đủ để kết luận backup hoàn chỉnh không?

**Đáp án:** Không. Cần kiểm tra timestamp đầu/cuối, các khoảng thời gian, series/measurement/table đại diện, metadata, field type và query quan trọng.

### Bài 15 — Xung đột RPC InfluxDB 1.x

Hai instance InfluxDB 1.x cùng dùng RPC port mặc định 8088. Hậu quả có thể là gì?

**Đáp án:** Port conflict hoặc restore tool kết nối nhầm instance. Cô lập RPC bind address/port, thường giới hạn loopback và dùng port riêng cho lab.

### Câu hỏi tự kiểm tra

1. **Mục đích của isolated restore là gì?** Chứng minh backup có thể khôi phục mà không tác động production.
2. **Vì sao cần data path riêng?** Tránh hai tiến trình đọc/ghi cùng storage state.
3. **Ba loại xung đột phổ biến là gì?** Resource name, metadata/identity và hạ tầng/network/storage.
4. **InfluxDB 1.x portable backup phù hợp với dải nào theo tài liệu 1.13?** InfluxDB OSS 1.5–1.13 và Enterprise tương thích.
5. **InfluxDB 1.x legacy format dùng khi nào?** Khi cần tương thích các bản OSS 1.0–1.4.
6. **Cờ đổi tên database khi restore 1.x là gì?** -newdb.
7. **Cờ đổi tên retention policy khi restore 1.x là gì?** -newrp.
8. **Portable restore 1.x có ghi đè database đang tồn tại không?** Restore utility không restore trực tiếp vào database đã tồn tại.
9. **Offline legacy restore 1.x có destructive không?** Có, có thể ghi đè dữ liệu database đích.
10. **RPC backup/restore 1.x mặc định dùng port nào?** TCP 127.0.0.1:8088.
11. **InfluxDB 2.x backup dùng CLI nào?** influx backup.
12. **InfluxDB 2.x restore vào bucket đã tồn tại được không?** Không; dùng --new-bucket hoặc target phù hợp.
13. **Cờ full restore 2.x là gì?** --full.
14. **Full restore 2.x thay thế những loại metadata nào?** Key-value metadata như token, user và dashboard cùng time-series data.
15. **Vì sao admin token target cần khớp source trong full restore?** Restore thay key-value store và token giữa các request.
16. **Token hashing mặc định có từ phiên bản nào?** InfluxDB OSS 2.9.0.
17. **CLI tối thiểu cho --operator-token theo tài liệu là gì?** Influx CLI v2.8.0+.
18. **Backup CLI 2.10 có dùng được với InfluxDB 1.x không?** Không; không tương thích server trước 2.0.0.
19. **InfluxDB 3 Core có built-in backup/restore CLI theo tài liệu hiện hành không?** Không; dùng quy trình object-storage thủ công.
20. **Core hỗ trợ các loại object storage nào?** Local filesystem, S3/S3-compatible, Azure Blob và Google Cloud Storage.
21. **Thành phần nào chứa catalog checkpoint?** NODE_ID/_catalog_checkpoint.
22. **Thư mục nào chứa WAL?** NODE_ID/wal/.
23. **Thư mục nào chứa Parquet files?** NODE_ID/dbs/DB/TABLE/DATE/.
24. **Thứ tự backup Core là gì?** snapshots, dbs, wal, catalog, catalog checkpoint.
25. **Thứ tự restore Core là gì?** catalog checkpoint, catalog, WAL, dbs, snapshots.
26. **Có thể bỏ table-snapshots/ khỏi backup Core không?** Có; chúng được tái tạo khi restart và không bắt buộc cho backup thông thường.
27. **Core restore khôi phục về mốc nào?** Mốc nhất quán của snapshot mới nhất có trong backup.
28. **Tại sao node lab cần object store/prefix riêng?** Tránh chia sẻ catalog và node state với production.
29. **Restore và migration khác nhau thế nào?** Restore phục hồi cùng mô hình/version; migration chuyển đổi dữ liệu/semantics sang hệ khác.
30. **Một query LIMIT 10 có chứng minh restore hoàn chỉnh không?** Không; cần kiểm tra time range, dữ liệu đại diện và metadata.
31. **Vì sao cần kiểm tra token sau full restore 2.x?** Token/user metadata có thể đã được thay thế.
32. **Bucket mới sau restore cần kiểm tra gì?** Organization, retention, quyền, tên và query mapping.
33. **Vì sao không nên mở lab cho Telegraf production?** Agent có thể ghi dữ liệu thật vào môi trường thử nghiệm.
34. **Một backup Core thiếu WAL có thể gây hậu quả gì?** Một số write sau snapshot có thể không xuất hiện.
35. **Vì sao cần checksum/manifest?** Xác nhận đúng bộ backup, phát hiện hỏng hoặc thiếu file.
36. **Khi nào nên dừng restore?** Version không tương thích, backup thiếu file, target không được cô lập hoặc resource mapping chưa rõ.
37. **Full restore 2.x có phù hợp với target đang dùng chung không?** Không; nó thay thế key-value metadata.
38. **Cần ghi nhận những gì sau test?** Recovery point, thời gian restore, resource mapping, lỗi và kết quả query.
39. **Versioning object storage có thay thế backup Core không?** Không; nó chỉ là lớp bảo vệ bổ sung.
40. **Khi nào được tuyên bố restore test PASS?** Khi isolation, metadata, dữ liệu, query, quyền và recovery point đều được kiểm tra và ghi nhận.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB OSS 1.x — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/).
- [InfluxDB OSS 1.x — Restore data to an existing database](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/#restore-data-to-an-existing-database).
- [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/).
- [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/).
- [InfluxDB OSS 2.x — influx restore CLI reference](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/restore/).
- [InfluxDB OSS 2.x — Token hashing](https://docs.influxdata.com/influxdb/v2/admin/tokens/token-hashing/).
- [InfluxDB 3 Core — Back up and restore data](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/).
- [InfluxDB 3 Core — Configure object storage](https://docs.influxdata.com/influxdb3/core/object-storage/).
- [InfluxDB 3 Core — Object storage requirements](https://docs.influxdata.com/influxdb3/core/object-storage/).
- [InfluxDB 3 Core — Administer node lifecycle](https://docs.influxdata.com/influxdb3/core/admin/).

**Ghi nhớ:** Restore test phải có host, port, data path hoặc object-storage namespace riêng. Với InfluxDB 1.x, xử lý database/RP trùng bằng -newdb/-newrp; với InfluxDB 2.x, dùng --new-bucket cho bucket restore và chỉ dùng --full trên server mới với token đúng; với InfluxDB 3 Core, khôi phục object-store state theo đúng thứ tự và không chia sẻ node namespace với production. Kết quả chỉ được xem là đạt khi dữ liệu, metadata, quyền, query và recovery point đã được xác minh.
