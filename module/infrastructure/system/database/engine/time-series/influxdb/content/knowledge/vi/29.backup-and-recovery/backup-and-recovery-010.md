# Diễn tập mất máy chủ, mất đĩa và mất quyền truy cập object storage

> **Chương:** Sao lưu và phục hồi  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Thiết kế và thực hiện diễn tập disaster recovery cho ba failure domain: máy chủ InfluxDB không còn hoạt động, thiết bị lưu trữ bị hỏng và InfluxDB 3 Core mất quyền/kết nối tới object storage. Nội dung phân biệt InfluxDB OSS 1.13, OSS 2.x và InfluxDB 3 Core; không xem HA, snapshot hạ tầng hay object versioning là vật thay thế cho backup độc lập.

## 1. Vì sao phải diễn tập theo failure domain

Một kế hoạch backup chỉ chứng minh rằng có bản sao dữ liệu. Diễn tập disaster recovery (DR) phải chứng minh rằng đội vận hành có thể khôi phục dịch vụ trong giới hạn thời gian và mức mất dữ liệu đã cam kết.

Ba sự cố trong bài có điểm khởi phát khác nhau:

1. **Mất máy chủ:** tiến trình, hệ điều hành, VM hoặc host không còn sử dụng được. Data volume và object store có thể vẫn nguyên vẹn.
2. **Mất đĩa:** thiết bị chứa metadata, engine data, WAL hoặc local object store hỏng. Phải xác định chính xác thành phần nào mất và còn bản sao nào.
3. **Mất quyền truy cập object storage:** bucket/object vẫn tồn tại nhưng InfluxDB không thể đọc/ghi do credential, IAM, endpoint, DNS, TLS, KMS hoặc policy. Đây là lỗi đường truy cập, không tự động đồng nghĩa dữ liệu đã mất.

Phản ứng sai với failure domain có thể làm sự cố nặng hơn. Ví dụ, nếu S3 chỉ từ chối credential, restore một backup cũ vào bucket khác sẽ tạo thêm một nhánh dữ liệu và làm phức tạp cutover. Nếu ổ đĩa hỏng nhưng chỉ thay host rồi khởi động với data path rỗng, người vận hành có thể vô tình tạo instance mới không có dữ liệu và khiến ứng dụng ghi nhầm vào đó.

Mục tiêu của diễn tập:

- Xác định điểm lỗi và phạm vi dữ liệu bị ảnh hưởng.
- Chọn đúng đường khôi phục: tái sử dụng storage còn tốt, restore backup hay cấp lại quyền truy cập.
- Đo Recovery Point Objective (RPO) và Recovery Time Objective (RTO) thực tế.
- Khôi phục metadata, dữ liệu, quyền và luồng ingest/query.
- Chứng minh không có hai writer cùng điều khiển một state hoặc client production kết nối nhầm môi trường.
- Ghi lại bằng chứng, thiếu sót và hành động cải tiến.

## 2. RPO, RTO và tiêu chí hoàn thành

### 2.1. Hai chỉ tiêu cần đo

**RPO (Recovery Point Objective)** là khoảng dữ liệu tối đa có thể mất, tính từ thời điểm sự cố đến recovery point mới nhất có thể khôi phục.

**RTO (Recovery Time Objective)** là thời gian tối đa để dịch vụ trở lại trạng thái đáp ứng yêu cầu vận hành. Phải thống nhất điểm bắt đầu và điểm kết thúc của phép đo. Ví dụ, RTO có thể tính từ lúc incident được xác nhận đến khi query và ingest được kiểm tra thành công, không chỉ đến lúc process chuyển sang running.

Ví dụ mục tiêu nội bộ:

| Chỉ tiêu | Mục tiêu minh họa | Cách đo |
|---|---:|---|
| RPO telemetry quan trọng | 15 phút | Chênh lệch giữa event timestamp cuối cùng trước sự cố và recovery point cuối cùng sau khôi phục |
| RTO dịch vụ lab | 60 phút | Từ lúc bắt đầu diễn tập đến khi service, query, write và dashboard test đều đạt |
| RPO metadata | Theo lần backup metadata gần nhất | Kiểm tra bucket/database, task, user/token và cấu hình |
| RTO object-store access | 30 phút | Từ lúc access bị thu hồi đến khi canary read/write và query phục hồi |

Các con số trên chỉ là ví dụ để lập bài tập. Mỗi hệ thống phải chọn mục tiêu dựa trên tốc độ ingest, thời gian backup, dung lượng dữ liệu, yêu cầu nghiệp vụ và năng lực đội vận hành.

### 2.2. Không đánh đồng backup time với recovery point

Recovery point khác nhau theo thế hệ:

- **InfluxDB OSS 1.x:** lệnh backup bỏ qua WAL và dữ liệu còn trong in-memory cache. Điểm dữ liệu chưa được flush vào shard/TSM có thể không nằm trong backup.
- **InfluxDB OSS 2.x:** CLI backup sao chép time-series data và metadata thành một bộ file. Ghi nhận thời điểm backup hoàn tất và kiểm tra bằng một lần restore thực tế; không suy đoán RPO chỉ từ lịch cron.
- **InfluxDB 3 Core:** recovery thành công về một thời điểm nhất quán tương ứng với snapshot mới nhất trong backup. Dữ liệu được ghi sau snapshot có thể thiếu nếu WAL liên quan đã bị xóa sau đó.

Vì vậy, manifest backup phải ghi timestamp, version, loại backup, dung lượng, checksum nếu có và phạm vi resource. Đừng ghi RPO bằng chu kỳ lịch chạy mà không kiểm tra recovery point sau restore.

### 2.3. Tiêu chí PASS của một cuộc diễn tập

Một bài diễn tập chỉ PASS khi:

- Đúng failure domain đã được mô phỏng.
- Backup/storage còn lại được nhận diện và xác minh.
- Instance khôi phục chạy đúng version và cấu hình.
- Database/bucket, metadata, retention và quyền truy cập đúng.
- Query đại diện trả dữ liệu ở các mốc thời gian đã chọn.
- Write test thành công vào đúng môi trường.
- Telegraf/application/dashboard trỏ đúng endpoint.
- RPO và RTO đo được, có bằng chứng.
- Không còn hai writer hoặc hai endpoint cùng nhận traffic production.
- Có incident log, kết luận và action item.

## 3. Bản đồ thành phần theo thế hệ InfluxDB

### 3.1. InfluxDB OSS 1.x

Một cài đặt OSS 1.x thường có ba vùng dữ liệu cần bảo vệ:

| Thành phần | Vai trò | Cấu hình thường gặp |
|---|---|---|
| Meta directory | Database, retention policy, shard metadata và trạng thái metadata | `[meta].dir` |
| Data directory | TSM files và shard data đã flush | `[data].dir` |
| WAL directory | Write-ahead log của các write chưa được snapshot vào TSM | `[data].wal-dir` |

InfluxDB OSS 1.13 không hỗ trợ clustering. Nếu yêu cầu HA ở cấp cluster, tài liệu InfluxData hướng đến InfluxDB Enterprise. Với OSS, cần chuẩn bị backup, host thay thế và runbook restore.

Lệnh `influxd backup` không sao chép WAL files và dữ liệu còn trong in-memory cache. Vì thế, backup portable không phải bản sao byte-for-byte của toàn bộ trạng thái ghi đang hoạt động. Hãy kiểm tra cấu hình riêng của meta/data/WAL và khả năng phục hồi từ backup theo RPO đã cam kết.

### 3.2. InfluxDB OSS 2.x

Một cài đặt OSS 2.x thường có:

| Thành phần | Vai trò |
|---|---|
| Engine path / data | TSM files và dữ liệu time-series |
| Engine path / wal | WAL files |
| Bolt path | Metadata store |
| SQLite path | Metadata/configuration store ở các bản tương ứng |
| Configs | CLI/server configuration |
| Secrets ngoài server | Token plaintext, TLS, environment variables, service config |

Trên Linux package, các path thường nằm dưới `/var/lib/influxdb` và `/etc/influxdb`; container và Windows có layout khác. Luôn đọc cấu hình instance thật trước khi thay ổ hoặc dựng host mới.

Dùng `influx backup` và `influx restore` để bảo vệ dữ liệu cùng metadata. Không ghép engine path của một thời điểm với Bolt/SQLite metadata của thời điểm khác. Với full restore, metadata key-value như token, user và dashboard được thay thế theo backup.

Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Token plaintext đã hash không thể lấy ngược từ file backup; cần lưu token/operator token ngoài máy chủ theo chính sách secret. Full restore backup có hashed token cần `--operator-token` và influx CLI v2.8.0+.

### 3.3. InfluxDB 3 Core

InfluxDB 3 Core lưu dữ liệu và metadata trong object storage. Các thành phần node state quan trọng gồm:

| Object path tương đối theo NODE_ID | Vai trò |
|---|---|
| `_catalog_checkpoint` | Checkpoint trạng thái catalog |
| `catalog/` | Catalog log |
| `wal/` | WAL chứa dữ liệu ghi |
| `dbs/` | Parquet files theo database/table/time |
| `snapshots/` | Snapshot/manifest liên kết với Parquet files |
| `table-snapshots/` | Snapshot tạm theo table, được tái tạo khi restart và không bắt buộc cho backup thường lệ |

InfluxDB 3 Core không có lệnh backup/restore built-in tương tự CLI 2.x. Backup/restore dùng công cụ object storage hoặc file system để sao chép các object theo thứ tự đã tài liệu hóa.

Thứ tự backup khuyến nghị: snapshots → dbs → wal → catalog → _catalog_checkpoint.

Thứ tự restore: _catalog_checkpoint → catalog → wal → dbs → snapshots.

Restore Core ghi đè target state. Dừng node trước khi khôi phục và chỉ thao tác trên target object store/prefix đã xác nhận. Không chạy hai process độc lập cùng dùng một NODE_ID và cùng namespace state.

### 3.4. Phân biệt mất host với mất storage

| Tình huống | Dữ liệu có thể còn ở đâu? | Hướng xử lý đầu tiên |
|---|---|---|
| Host 1.x/2.x hỏng, data volume còn | Data/meta/WAL volume | Dựng host mới và gắn volume đúng, hoặc restore theo runbook |
| Host 1.x/2.x hỏng cùng ổ dữ liệu | Backup độc lập | Restore sang host và storage mới |
| Host Core hỏng, S3/Blob/GCS còn | Object store chứa node state | Dựng host mới, dùng đúng NODE_ID và cấu hình object store |
| Host Core hỏng, object store là local file trên ổ đó | Không còn nguồn dữ liệu độc lập nếu không có backup | Restore từ bản backup ở storage khác |
| Core không truy cập được S3 nhưng object còn nguyên | Primary object store | Khôi phục quyền/network/endpoint, không restore ngay |
| Core object store bị xóa hoặc compromise | Backup độc lập/versioned object | Khôi phục sang target bucket/prefix sạch |

## 4. Chuẩn bị trước khi diễn tập

### 4.1. Lập inventory và dependency map

Ghi lại trước ngày diễn tập:

- InfluxDB edition và version đầy đủ.
- Hệ điều hành, service/container name và cách start/stop.
- Hostname, IP, port, DNS và load balancer.
- Meta/data/WAL/engine paths hoặc object-store provider, bucket, region và NODE_ID.
- Backup schedule, backup destination, encryption và checksum.
- Credentials, IAM role/policy, KMS key và người có quyền khôi phục.
- Telegraf outputs, ứng dụng ghi, dashboard datasource và alert routes.
- Query/measurement/table quan trọng cùng timestamp kiểm chứng.
- RPO/RTO đã phê duyệt và người ra quyết định cutover.

Không đưa token, access key hay secret vào manifest. Ghi tên secret reference hoặc vault path, không ghi giá trị bí mật.

### 4.2. Chuẩn bị recovery kit

Recovery kit nên được lưu ngoài host có thể gặp sự cố:

1. Bản backup đã xác minh và checksum/manifest.
2. Bản cài đặt hoặc image đúng version.
3. File cấu hình đã loại bỏ secret, kèm hướng dẫn inject secret.
4. Systemd unit, Docker Compose hoặc deployment manifest.
5. Hướng dẫn mount data volume và permission.
6. Tên DNS, port và thông tin endpoint.
7. Token/admin credential được lưu trong secret manager.
8. Script query kiểm chứng và dữ liệu test đã biết.
9. Runbook xử lý lỗi và danh sách liên hệ escalation.

Đối với Core dùng S3, chuẩn bị quyền IAM/role và cách kiểm tra bucket độc lập với host. Ưu tiên IAM role hoặc workload identity thay vì access key dài hạn nếu nền tảng hỗ trợ.

### 4.3. Baseline trước sự cố

Lấy mẫu trước khi bắt đầu:

- Timestamp mới nhất của một số measurement/table quan trọng.
- Số database/bucket, retention và resource metadata.
- Một số query đại diện cùng kết quả mong đợi.
- Tốc độ ingest trung bình và peak.
- Kích thước data/WAL hoặc object-store usage.
- Backup gần nhất và thời gian hoàn tất.
- Trạng thái service, readiness và lỗi gần nhất.

Baseline giúp phân biệt dữ liệu bị mất do sự cố với dữ liệu vốn không được ingest.

## 5. Kịch bản A — Mất máy chủ InfluxDB

### 5.1. Tình huống và tín hiệu

Ví dụ host vật lý hoặc VM không khởi động được, nhưng storage ngoài host còn nguyên.

Tín hiệu thường gặp:

- Health endpoint không phản hồi.
- Service monitor báo host unreachable.
- Dashboard không có điểm mới từ mọi nguồn.
- Telegraf output buffer hoặc retry tăng.
- DNS/port có thể vẫn trỏ về IP cũ.

Phải xác định host mất hoàn toàn hay chỉ service không chạy. Nếu chỉ service lỗi, khôi phục service có thể nhanh hơn restore backup.

### 5.2. Runbook chung

1. Xác nhận host/service và phạm vi ảnh hưởng.
2. Fencing host cũ: bảo đảm không có process cũ tiếp tục ghi nếu đang dựng host thay thế.
3. Kiểm tra data volume hoặc object store còn truy cập được.
4. Chọn dựng host mới dùng storage hiện hữu hay restore backup.
5. Cài đúng version và cấu hình đường dẫn/endpoint.
6. Khôi phục quyền, secret, TLS và service configuration.
7. Khởi động instance duy nhất được phép ghi.
8. Chạy health, query và write test.
9. Chuyển DNS/load balancer/client sau khi xác minh.
10. Đo RPO/RTO và lưu incident evidence.

Không đổi DNS hoặc bật lại Telegraf production trước khi chắc chắn endpoint mới không phải instance rỗng.

### 5.3. InfluxDB OSS 1.13

Nếu meta/data/WAL volume còn nguyên:

- Cấp host mới và cài đúng InfluxDB version.
- Dừng service trước khi gắn volume.
- Gắn đúng meta, data và WAL directories.
- Kiểm tra owner/permission và filesystem mount.
- Khôi phục cấu hình bind address, authentication và logging.
- Khởi động service, kiểm tra log và InfluxQL.

Nếu host và disk dữ liệu cùng mất, restore portable backup:

~~~bash
# Chạy trên host phục hồi với đúng InfluxDB 1.x version.
influxd restore -portable /backup/influxdb1/2026-12-07/
~~~

Portable restore là thao tác online: target `influxd` phải đang chạy và target nên cùng version với source hoặc nằm trong dải tương thích được tài liệu hóa. Kiểm tra RPC bind address/port và không chạy restore khi target đang dùng data/meta path production.

Nếu chỉ restore một database sang tên mới để kiểm chứng:

~~~bash
influxd restore -portable \
  -db production_metrics \
  -newdb drtest_production_metrics \
  /backup/influxdb1/2026-12-07/
~~~

Portable restore yêu cầu target database chưa tồn tại, hoặc phải dùng tên mới. Nếu retention policy xung đột, xử lý bằng `-newrp` theo hướng dẫn restore. Không dùng offline legacy restore như một thao tác thử nghiệm vô hại: offline legacy restore có thể ghi đè dữ liệu đích.

Kiểm tra metadata và dữ liệu:

~~~sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "production_metrics";
SHOW SHARDS;
SELECT COUNT("value") FROM "cpu" WHERE time > now() - 1h;
~~~

Lưu ý RPO: InfluxDB 1.13 backup bỏ qua WAL và in-memory cache. Ghi nhận thời điểm cuối cùng có thể query sau restore; không giả định tất cả write vừa nhận trước khi host mất điện đều có trong backup.

### 5.4. InfluxDB OSS 2.x

Nếu engine/Bolt/SQLite volumes còn nguyên:

- Dựng host mới cùng version.
- Dừng service trước khi mount volume.
- Gắn đúng engine path, Bolt path và SQLite path.
- Khôi phục config, TLS, service unit và secret reference.
- Kiểm tra quyền và dung lượng filesystem.
- Khởi động một instance duy nhất và kiểm tra log/readiness.

Nếu storage mất, dùng bộ backup CLI:

~~~bash
# Backup thường lệ trên nguồn, với token operator/root được bảo vệ.
influx backup /backup/influxdb2/2026-12-07 \
  --host http://127.0.0.1:8086 \
  --token "$INFLUX_OPERATOR_TOKEN"
~~~

Trên server mới đã setup theo đúng quy trình full restore:

~~~bash
influx setup \
  --host http://127.0.0.1:8086 \
  --username restore-admin \
  --password "$RESTORE_ADMIN_PASSWORD" \
  --org operations \
  --bucket bootstrap \
  --token "$SOURCE_ADMIN_TOKEN"
~~~


~~~bash
influx restore \
  --host http://127.0.0.1:8086 \
  --token "$SOURCE_ADMIN_TOKEN" \
  --full \
  /backup/influxdb2/2026-12-07/
~~~

Full restore thay thế time-series data và key-value metadata như token, user, dashboard. Với backup từ OSS 2.9.0+ có token hashing, cung cấp operator token bằng `--operator-token` và dùng influx CLI v2.8.0+:

~~~bash
influx restore \
  --host http://127.0.0.1:8086 \
  --token "$SOURCE_ADMIN_TOKEN" \
  --full \
  --operator-token "$SOURCE_OPERATOR_TOKEN" \
  /backup/influxdb2/2026-12-07/
~~~

Giữ admin/operator token ngoài host. Nếu token duy nhất chỉ tồn tại trên máy chủ đã mất, có thể không đủ thông tin để hoàn tất full restore. Sau restore, xác minh token, user, organization, bucket, retention, task và dashboard.

Nếu restore thất bại, InfluxDB 2.x có thể giữ dữ liệu cũ trong thư mục `tmp` dưới engine path để phục hồi. Đọc đúng hướng dẫn recover from failed restore; không xóa hoặc đổi tên các file tạm tùy tiện.

### 5.5. InfluxDB 3 Core với object storage từ xa

Nếu host compute mất nhưng S3/MinIO/Azure/GCS còn nguyên, dữ liệu và metadata vẫn ở object storage. Thường không cần copy lại toàn bộ Parquet/WAL chỉ vì host bị thay thế.

Quy trình:

1. Fencing host cũ để không còn process ghi.
2. Cấp host mới và cài đúng InfluxDB 3 Core version.
3. Khôi phục cấu hình object store, region/endpoint và quyền IAM.
4. Dùng đúng NODE_ID đã gắn với state trong object store.
5. Kiểm tra bucket và prefix tồn tại, đọc được.
6. Khởi động một process mới duy nhất với node identity đó.
7. Kiểm tra log startup, catalog, WAL replay, database/table và query.
8. Chạy write test vào database kiểm thử nếu chính sách cho phép.
9. Chuyển client sau khi xác minh.

Ví dụ dùng environment variables, tránh ghi access key trực tiếp vào command line:

~~~bash
export INFLUXDB3_NODE_ID="node-a"
export INFLUXDB3_OBJECT_STORE="s3"
export INFLUXDB3_BUCKET="influxdb3-prod"
export AWS_DEFAULT_REGION="ap-southeast-1"

# Credential nên đến từ IAM role/workload identity.
influxdb3 serve
~~~

Không tự tạo NODE_ID mới để né lỗi startup nếu mục tiêu là khôi phục node state cũ. Node ID là namespace của catalog/WAL/snapshot; đổi ID có thể làm instance nhìn thấy một state rỗng hoặc state khác.

Nếu Core dùng object store kiểu local file và ổ chứa thư mục đó bị mất, đây là mất storage thực sự chứ không chỉ mất host compute. Chuyển sang runbook restore từ backup object store độc lập ở mục 7.

## 6. Kịch bản B — Mất đĩa hoặc filesystem

### 6.1. Phân loại trước khi thay đĩa

Không phải mọi lỗi disk đều yêu cầu restore toàn bộ database. Phân biệt:

- Ổ hệ điều hành hỏng nhưng data volume còn.
- Data/engine disk hỏng.
- WAL disk hỏng.
- Metadata disk hỏng.
- Filesystem read-only hoặc mount sai.
- Disk còn online nhưng có lỗi I/O/corruption.
- Local object-store disk của InfluxDB 3 Core hỏng.

Trước khi sửa filesystem hoặc chạy repair tool, giữ nguyên bằng chứng và snapshot/clone thiết bị còn đọc được nếu có thể. Tránh chạy lệnh xóa, format hoặc restore đè lên volume chưa xác định.

### 6.2. InfluxDB 1.x: data, meta và WAL

InfluxDB 1.x cho phép cấu hình data và WAL directory riêng. Kiểm tra file config đang dùng thay vì dựa vào path mặc định.

| Disk bị mất | Ảnh hưởng | Phản ứng |
|---|---|---|
| OS disk | Binary/config/service có thể mất, data disks còn | Cài lại đúng version, mount lại meta/data/WAL và phục hồi config |
| Data disk | TSM/shard data mất hoặc không đầy đủ | Restore backup vào target sạch; không tự tạo database rỗng cùng tên rồi chạy tiếp |
| Meta disk | Metadata database/RP/shard mất | Phục hồi metadata và data từ cùng bộ backup; không ghép tùy tiện meta cũ với data mới |
| WAL disk | Write chưa flush có thể bị ảnh hưởng | Dừng service, giữ nguyên data/meta còn lại và đánh giá từ backup; không tự xóa WAL lỗi rồi coi dữ liệu đã đầy đủ |

Backup 1.x không bao gồm WAL và in-memory cache. Nếu WAL disk mất ngay trước khi backup/flush, một phần write gần nhất có thể không phục hồi được. RPO phải phản ánh giới hạn này.

Ví dụ cấu hình tách đường dẫn:

~~~toml
[meta]
  dir = "/var/lib/influxdb/meta"

[data]
  dir = "/var/lib/influxdb/data"
  wal-dir = "/var/lib/influxdb/wal"
~~~

Sau khi thay ổ:

- Kiểm tra mount point đúng với config.
- Kiểm tra filesystem và owner.
- Không để service tự khởi tạo data path rỗng vì mount chưa sẵn sàng.
- Khởi động và kiểm tra `SHOW DATABASES`, `SHOW SHARDS` cùng query đại diện.
- Nếu data/metadata không nhất quán, dùng backup/restore được hỗ trợ thay vì ghép file thủ công.

### 6.3. InfluxDB 2.x: engine path và metadata files

Trong OSS 2.x, engine path thường chứa TSM data và WAL; Bolt/SQLite metadata files có path riêng. Mất một phần các path có thể khiến dữ liệu và metadata không còn tương ứng.

Nếu chỉ mất ổ hệ điều hành và các volume dữ liệu còn:

1. Dựng lại cùng version.
2. Dừng service.
3. Gắn engine path, Bolt path và SQLite path từ đúng snapshot/backup point.
4. Khôi phục config và secrets.
5. Kiểm tra quyền, mount và log.
6. Khởi động một instance.
7. Query bucket đại diện và kiểm tra token/user.

Nếu engine disk hoặc metadata disk mất/corrupt, ưu tiên restore từ bộ `influx backup` đầy đủ lên target sạch. Không tự ghép engine data của ngày hôm trước với Bolt/SQLite file mới hơn. Một bộ backup đồng bộ có ý nghĩa hơn các file rời lấy từ nhiều thời điểm.

Lệnh full restore:

~~~bash
influx restore \
  --host http://127.0.0.1:8086 \
  --token "$SOURCE_ADMIN_TOKEN" \
  --full \
  /backup/influxdb2/2026-12-07/
~~~

Nếu restore thất bại, bảo toàn thư mục tmp mà InfluxDB tạo trong engine path và làm theo hướng dẫn recovery. Không xóa thư mục tmp trước khi xác định restore có thể tiếp tục hay cần quay lại state trước đó.

### 6.4. InfluxDB 3 Core: mất disk cục bộ hay mất object store?

Cần phân biệt loại object store:

- **S3/MinIO/Azure/GCS:** object store từ xa là nơi lưu state. Nếu chỉ disk của host compute mất, có thể dựng host mới và kết nối lại cùng object store bằng NODE_ID cũ.
- **File object store:** dữ liệu nằm trong local directory. Nếu disk đó mất và không có bản backup độc lập, dữ liệu không còn nguồn để đọc.
- **Memory object store:** không persist qua shutdown; phù hợp thử nghiệm, không phải lựa chọn bảo vệ dữ liệu production.

Nếu disk chứa cache hoặc volume phụ hỏng nhưng object store từ xa còn nguyên, đừng restore backup cũ ngay. Xác minh cấu hình và log; thay host/volume theo deployment, kết nối lại object store và kiểm tra node state.

Nếu object store là local disk bị hỏng:

1. Dừng node.
2. Tạo filesystem/target mới.
3. Xác định backup object-store độc lập mới nhất.
4. Khôi phục theo đúng thứ tự catalog checkpoint → catalog → WAL → dbs → snapshots.
5. Kiểm tra quyền user/container.
6. Khởi động đúng NODE_ID.
7. Xác minh recovery point và query.

Không trộn một phần WAL từ backup A với catalog checkpoint từ backup B. Các object này phải thuộc cùng một bộ backup nhất quán.

## 7. Kịch bản C — Mất quyền truy cập object storage

### 7.1. Phân biệt access outage với data loss

InfluxDB 3 Core dùng object storage làm nguồn dữ liệu và metadata. Mất quyền truy cập có thể do:

- Access key bị rotate/revoke hoặc hết hạn.
- IAM role/service account bị tháo policy.
- Bucket policy hoặc organization policy đổi.
- Sai region hoặc endpoint.
- DNS, routing, proxy hoặc TLS certificate lỗi.
- KMS key policy không cho phép giải mã object được mã hóa.
- S3-compatible endpoint không đáp ứng semantics cần thiết.
- Bucket bị xóa, object bị xóa hoặc object store bị compromise.

Nếu bucket và object vẫn còn, việc đầu tiên là phục hồi access. Không tạo bucket mới rồi start node bằng NODE_ID mới; làm vậy có thể khiến node khởi động với catalog rỗng, trong khi state thật vẫn nằm ở bucket cũ.

### 7.2. Các semantics object storage bắt buộc

InfluxDB 3 Core yêu cầu object store có:

1. **Strong read-after-write:** GET ngay sau PUT thành công phải đọc được object mới.
2. **Strong list-after-write:** LIST ngay sau PUT phải thấy key vừa tạo.
3. **Conditional PUT (PUT-if-not-exists):** các create đồng thời cùng key phải được tuần tự hóa, chỉ một lần thành công.

S3 là implementation tham chiếu mà Core được xây dựng và kiểm thử. Với MinIO hoặc backend S3-compatible, phải xác minh các semantics này theo tài liệu provider và phiên bản triển khai. Backend không đáp ứng có thể gây stale read, cảnh báo node state hoặc catalog split-brain.

### 7.3. Kiểm tra quyền S3

Tài liệu cấu hình S3 của InfluxDB 3 Core đưa ra các quyền ví dụ:

| Action | Resource | Mục đích |
|---|---|---|
| `s3:GetBucketLocation` | Bucket ARN | Xác định region |
| `s3:ListBucket` | Bucket ARN | Liệt kê key/object |
| `s3:PutObject` | Bucket object ARN | Ghi object |
| `s3:GetObject` | Bucket object ARN | Đọc object |
| `s3:DeleteObject` | Bucket object ARN | Xóa object theo lifecycle/cleanup |

Policy minh họa:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetBucketLocation", "s3:ListBucket"],
      "Resource": ["arn:aws:s3:::influxdb3-prod"]
    },
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": ["arn:aws:s3:::influxdb3-prod/*"]
    }
  ]
}
~~~

Đây là policy mẫu cần điều chỉnh theo bucket, prefix, role và chính sách bảo mật thực tế. Nếu bucket dùng SSE-KMS, kiểm tra thêm quyền với KMS key. Trong production, ưu tiên IAM role/instance profile/workload identity thay vì access key dài hạn.

### 7.4. Chẩn đoán theo thứ tự

Khi Core báo lỗi object storage:

1. Xác nhận service có còn chạy và log hiển thị lỗi nào.
2. Kiểm tra danh tính cloud thực tế của process/container.
3. Kiểm tra credential còn hạn và role assumption.
4. Kiểm tra region, bucket name, endpoint và path-style/virtual-host setting nếu dùng S3-compatible.
5. Kiểm tra DNS, routing, proxy, firewall và TLS chain.
6. Kiểm tra bucket policy, IAM policy và KMS permission.
7. Kiểm tra read/list/write trên một prefix canary riêng nếu cần xác nhận quyền.
8. Xác minh bucket production và node namespace vẫn tồn tại.
9. Khôi phục access trên cùng bucket/namespace và cùng NODE_ID.
10. Theo dõi log, WAL flush, query và write sau khi access phục hồi.

Không thử quyền DeleteObject bằng cách xóa một Parquet, WAL hoặc catalog object thật. Nếu cần kiểm tra quyền xóa, tạo canary object trong prefix test riêng và chỉ xóa object canary đó.

Ví dụ kiểm tra danh tính và khả năng liệt kê bucket bằng AWS CLI:

~~~bash
aws sts get-caller-identity
aws s3api head-bucket --bucket influxdb3-prod
aws s3 ls s3://influxdb3-prod/NODE_ID/
~~~

Các lệnh này chỉ kiểm tra một phần access; chúng không chứng minh conditional PUT và consistency semantics. Đừng xem kết quả aws s3 ls thành kiểm thử đầy đủ cho Core.

### 7.5. WAL buffer và write backpressure trong Core

Mặc định, Core flush write buffer vào WAL mỗi giây; write chờ xác nhận WAL sẽ đợi persistence. `no_sync=true` cho phép phản hồi sớm hơn mà không chờ WAL flush, nhưng tăng nguy cơ mất dữ liệu nếu process/host gặp sự cố trước khi dữ liệu được persist. Không dùng chế độ này để né object-store outage.

Từ InfluxDB 3.12, giới hạn WAL buffered writes được thực thi. Khi buffer đạt giới hạn, Core có thể trả HTTP `429` với thông báo WAL buffer đầy và yêu cầu retry sau một khoảng ngắn. Tên option hiện hành là `--wal-max-buffered-writes`; trước 3.11 tên cũ là `--wal-max-write-buffer-size`.

Trong lúc object storage mất truy cập:

- Theo dõi write errors, WAL flush và log object-store.
- Theo dõi `429` và client retry.
- Không tăng buffer vô hạn để che lỗi access.
- Không bật `no_sync` nhằm bỏ qua lỗi persistence.
- Giảm hoặc tạm dừng producer theo chính sách nếu backlog đe dọa memory/capacity.
- Sau khi access phục hồi, xác minh WAL flush và queryability trước khi tăng tải trở lại.

### 7.6. Khi nào phải restore object storage?

Chỉ chuyển sang restore khi đã xác định object state thực sự bị mất, bị xóa hoặc hỏng; không restore chỉ vì credential tạm thời bị từ chối.

InfluxDB 3 Core hỗ trợ object-store versioning như một lớp bảo vệ ngắn hạn. Tài liệu khuyến nghị cân nhắc cửa sổ ngắn, thường 1–2 ngày, để phục hồi một số object bị xóa/ghi nhầm. Versioning không thay thế backup định kỳ sang object store riêng, đặc biệt khi primary store bị compromise hoặc nhiều object bị xóa.

Nếu phải restore:

1. Dừng Core.
2. Chọn backup độc lập và xác minh manifest/checksum.
3. Tạo target bucket/prefix sạch hoặc đã được phê duyệt để thay thế.
4. Khôi phục theo thứ tự checkpoint → catalog → WAL → dbs → snapshots.
5. Giữ nguyên cấu trúc NODE_ID.
6. Khởi động đúng node và kiểm tra recovery point.
7. Không để primary cũ và target mới cùng nhận write.

Ví dụ restore từ backup S3 sang một bucket đích mới. Node phải dừng; bucket đích/prefix phải rỗng và đã được xác minh. Không dùng `--delete` để dọn bucket production:

~~~bash
NODE_ID="node-a"
BACKUP_BUCKET="influxdb3-backups"
BACKUP_PREFIX="drill-2026-12-07"
RESTORE_BUCKET="influxdb3-dr-restore"

 # 1. Khôi phục catalog checkpoint trước
aws s3 cp s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/_catalog_checkpoint s3://$RESTORE_BUCKET/$NODE_ID/_catalog_checkpoint

 # 2. Khôi phục các phần còn lại theo đúng thứ tự
aws s3 sync s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/catalog/ s3://$RESTORE_BUCKET/$NODE_ID/catalog/
aws s3 sync s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/wal/ s3://$RESTORE_BUCKET/$NODE_ID/wal/
aws s3 sync s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/dbs/ s3://$RESTORE_BUCKET/$NODE_ID/dbs/
aws s3 sync s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/snapshots/ s3://$RESTORE_BUCKET/$NODE_ID/snapshots/
~~~

Khởi động Core với cùng NODE_ID nhưng cấu hình bucket đích đã được phê duyệt; kiểm tra catalog, WAL replay và recovery point trước khi cho client ghi. Lệnh trên minh họa S3; với Azure Blob, GCS, MinIO hoặc local file, dùng công cụ provider tương ứng nhưng giữ nguyên cấu trúc và thứ tự restore.

## 8. Bài tập diễn tập ba sự cố

### 8.1. Kịch bản A — Host compute mất nhưng storage còn

**Chuẩn bị:** Một môi trường lab có backup đã kiểm tra và volume/object store tách biệt.

**Tiêm lỗi:** Dừng VM hoặc service lab và giả lập host không thể khởi động. Với Core dùng S3, giữ bucket hoạt động. Với 1.x/2.x, giữ các volume dữ liệu nếu bài tập là mất compute-only.

**Thực hiện:**

- Ghi nhận thời điểm phát hiện.
- Fencing host cũ.
- Dựng host mới cùng version.
- Gắn lại volume hoặc cấu hình Core kết nối object store cũ.
- Khởi động đúng một instance.
- Chạy health, query và write test.
- Đo thời gian đến khi client test hoạt động.

**PASS khi:** dữ liệu cũ đọc được, ingest test thành công, metadata đúng và RPO/RTO nằm trong mục tiêu.

### 8.2. Kịch bản B — Data disk mất

**Chuẩn bị:** Một VM lab có data volume riêng; xác minh backup lưu trên storage khác.

**Tiêm lỗi:** Detach volume lab hoặc mount một bản volume test không đọc được. Không rút ổ vật lý hay detach volume production.

**Thực hiện:**

- Xác định meta/data/WAL hoặc engine/Bolt/SQLite path bị ảnh hưởng.
- Dừng service.
- Bảo toàn volume còn đọc được.
- Cấp volume mới.
- Restore backup phù hợp với version.
- Kiểm tra metadata và dữ liệu.
- Ghi nhận dữ liệu thiếu so với baseline.

**PASS khi:** instance chạy trên storage mới, query và write test thành công, không dùng nhầm file state từ các thời điểm khác nhau.

### 8.3. Kịch bản C — Object storage access bị thu hồi

**Chuẩn bị:** InfluxDB 3 Core lab dùng bucket test và IAM role riêng.

**Tiêm lỗi:** Tạm thời thu hồi một quyền cần thiết hoặc áp dụng deny policy trên role test. Không sửa policy production.

**Thực hiện:**

- Xác nhận lỗi access trong log.
- Kiểm tra danh tính role, endpoint, region, network và bucket policy.
- Khôi phục quyền.
- Kiểm tra read/list/write bằng canary và kiểm tra semantics provider.
- Xác nhận Core đọc catalog, flush WAL và query được.
- Kiểm tra không có node khác dùng cùng NODE_ID.

**PASS khi:** cùng bucket và NODE_ID cũ hoạt động trở lại, không restore thừa, dữ liệu trước sự cố vẫn query được và write mới được xác nhận bền vững.

## 9. Ma trận quyết định phục hồi

| Sự cố | Storage chính còn không? | Hành động ưu tiên | Khi nào restore backup? |
|---|---|---|---|
| 1.x/2.x server mất, volume còn | Có | Dựng host mới, mount đúng volume, phục hồi config | Volume không dùng được hoặc cần dựng lại từ backup |
| 1.x/2.x server và data disk mất | Không | Restore CLI/portable backup lên host sạch | Ngay khi xác minh backup/version |
| Core compute host mất, S3 còn | Có | Dựng host mới, cùng NODE_ID và object-store config | Chỉ khi object state bị hỏng/mất |
| Core local file store disk mất | Không | Restore từ object-store/file backup độc lập | Khi xác định không còn bản local có thể dùng |
| Core credential/network lỗi | Có, nhưng không truy cập được | Khôi phục credential/role/network trên cùng namespace | Không restore nếu object còn nguyên |
| Core object bị xóa/compromise | Không đáng tin cậy | Dùng versioning hoặc backup riêng sang target sạch | Khi không thể phục hồi chính xác object state từ primary |

## 10. Kiểm chứng sau phục hồi

### 10.1. Kiểm tra service và storage

- Service/process chạy đúng version.
- Health/readiness đạt.
- Log không còn lỗi WAL, shard, catalog, permission hoặc object storage.
- Data/meta/WAL paths được mount đúng.
- Object-store bucket, region, prefix và NODE_ID đúng.
- Disk còn đủ dung lượng; object store có quyền và consistency semantics phù hợp.
- Không có process cũ tiếp tục ghi.

### 10.2. Kiểm tra dữ liệu và metadata

Chọn ít nhất ba measurement/table quan trọng:

1. Một metric có ingest liên tục.
2. Một metric lịch sử có dữ liệu từ lâu.
3. Một metric có tag cardinality hoặc schema quan trọng.

Kiểm tra:

- Timestamp đầu/cuối.
- Dữ liệu ngay trước và sau recovery point.
- Giá trị mẫu có thể đối chiếu với log nguồn.
- Database/bucket, retention và schema.
- User/token/authorization.
- Task, dashboard, alert và datasource quan trọng.

Với InfluxDB 1.x, dùng InfluxQL và `SHOW SHARDS`. Với InfluxDB 2.x, dùng CLI/API kiểm tra organization/bucket và query Flux/InfluxQL theo cấu hình. Với InfluxDB 3 Core, dùng SQL/API tương ứng phiên bản đang chạy.

### 10.3. Kiểm tra ingest và client

- Chạy một write test có measurement/database riêng.
- Query lại point vừa ghi.
- Xác minh timestamp precision và tag/field.
- Khởi động Telegraf test agent với token và URL đúng.
- Kiểm tra retry/buffer của agent giảm về mức bình thường.
- Chỉ chuyển client production sau khi xác minh endpoint, quyền và dữ liệu.

### 10.4. Cutover và kết thúc incident

Khi chuyển sang host mới:

1. Xác nhận host cũ đã bị fencing.
2. Chọn một endpoint chuẩn.
3. Cập nhật DNS/load balancer hoặc service discovery.
4. Cập nhật secret/config client nếu cần.
5. Kiểm tra ingest và query từ một client thật có kiểm soát.
6. Theo dõi lỗi, latency, WAL/buffer và disk/object-store usage.
7. Ghi lại RPO/RTO thực tế và thời điểm incident kết thúc.

Không mở lại host cũ cùng NODE_ID/volume hoặc cùng production endpoint sau khi cutover nếu chưa có kế hoạch rejoin rõ ràng.

## 11. Runbook tóm tắt cho người trực

### Khi mất máy chủ

- [ ] Xác nhận service/host down.
- [ ] Fencing host cũ.
- [ ] Xác định volume/object store còn nguyên.
- [ ] Chọn mount lại storage hoặc restore backup.
- [ ] Dựng đúng version/config/credentials.
- [ ] Query và write test.
- [ ] Cutover client và đo RTO/RPO.

### Khi mất đĩa

- [ ] Dừng service.
- [ ] Ghi nhận disk/path bị mất.
- [ ] Giữ nguyên bằng chứng và volume còn tốt.
- [ ] Xác định metadata, engine, WAL và object store.
- [ ] Restore đồng bộ từ backup phù hợp.
- [ ] Kiểm tra timestamp và dữ liệu trước/sau recovery point.
- [ ] Không ghép state từ nhiều backup timestamp.

### Khi mất object storage access

- [ ] Không tạo bucket/NODE_ID mới.
- [ ] Kiểm tra IAM role, credential, region, endpoint, DNS, TLS và KMS.
- [ ] Kiểm tra List/Get/Put/Delete theo policy được phê duyệt.
- [ ] Khôi phục access trên cùng bucket/prefix.
- [ ] Theo dõi WAL flush và HTTP 429 nếu Core 3.12+.
- [ ] Query dữ liệu cũ và xác minh write mới.
- [ ] Chỉ restore nếu object state thực sự mất/hỏng.

## 12. Bằng chứng và báo cáo sau diễn tập

Mỗi lần diễn tập phải lưu một report có cấu trúc:

| Trường | Nội dung |
|---|---|
| Drill ID | Mã diễn tập |
| Scenario | Server loss / disk loss / object access loss |
| InfluxDB version | Edition và version chính xác |
| Start time | Thời điểm bắt đầu mô phỏng |
| Detection time | Thời điểm phát hiện |
| Recovery start/end | Thời gian bắt đầu và kết thúc restore/failover |
| Backup ID | Backup đã dùng |
| Recovery point | Timestamp cuối cùng có thể khôi phục |
| RPO actual | Khoảng mất dữ liệu thực tế |
| RTO actual | Thời gian khôi phục thực tế |
| Validation | Query, write, metadata, permissions |
| Evidence | Log, query output, checksum, screenshot |
| Result | PASS/FAIL/PARTIAL |
| Action items | Owner, due date, priority |

Nếu RPO/RTO vượt mục tiêu, tạo action item cụ thể: tăng tần suất backup, tách WAL/data disk, thêm storage replication ở lớp hạ tầng, tự động hóa provisioning, lưu token ngoài host, hoặc rút ngắn thời gian cấp IAM role.

## 13. Lỗi thường gặp trong diễn tập

| Lỗi | Vì sao nguy hiểm | Cách tránh |
|---|---|---|
| Dựng host mới nhưng không fencing host cũ | Hai writer có thể cùng ghi | Fencing trước khi start target |
| Gắn nhầm data volume | Có thể mở sai database hoặc ghi đè | Xác minh volume ID, filesystem UUID và mount |
| 1.x restore nhưng quên WAL/cache caveat | RPO thực tế lớn hơn dự kiến | Đo recovery point sau restore |
| 2.x full restore thiếu source admin/operator token | Restore có thể lỗi authentication giữa chừng | Lưu secret ngoài server và kiểm tra token hashing |
| Core dùng NODE_ID mới | Có thể thấy state rỗng thay vì dữ liệu cũ | Giữ node identity đúng với object namespace |
| Core restore khi node đang chạy | State có thể bị ghi đè hoặc không nhất quán | Dừng node trước khi copy object |
| Core credential lỗi nhưng lại restore backup | Tạo state cũ và tăng rủi ro mất write mới | Sửa quyền truy cập trước nếu object còn nguyên |
| Chỉ kiểm tra process running | Không chứng minh query/ingest hoạt động | Chạy query và write test |
| Chỉ bật object versioning | Không bảo vệ đủ khi primary bị compromise hoặc nhiều object bị xóa | Backup định kỳ sang bucket/account khác |
| Không kiểm tra KMS/DNS/region | Credential có thể đúng nhưng vẫn không đọc được object | Kiểm tra toàn bộ dependency path |

## 14. Bài tập và lời giải

### Bài 1 — Host chết, disk còn

Host InfluxDB 2.x không khởi động được nhưng engine, Bolt và SQLite volumes vẫn đọc được. Hành động đầu tiên là gì?

**Đáp án:** Fencing host cũ, dựng host mới cùng version, dừng service và gắn đúng các volume cùng config. Chỉ restore backup nếu volume không thể sử dụng hoặc state không nhất quán.

### Bài 2 — Mất disk chứa TSM

InfluxDB 1.13 mất data disk nhưng meta disk còn. Có nên tạo thư mục data rỗng rồi khởi động để giữ metadata không?

**Đáp án:** Không nên coi đó là khôi phục. Bảo toàn meta disk và restore dữ liệu từ backup theo quy trình nhất quán; xác minh database/shard sau restore.

### Bài 3 — WAL disk mất

Một node 1.x tách WAL ra disk riêng và disk này bị hỏng. Có thể tuyên bố không mất dữ liệu vì data TSM vẫn còn không?

**Đáp án:** Không. WAL có thể chứa write chưa được flush vào TSM. Backup 1.x cũng bỏ qua WAL/cache, nên cần đo recovery point và ghi nhận phần dữ liệu có thể mất.

### Bài 4 — Backup 1.x không có dữ liệu mới nhất

Backup portable tạo xong nhưng thiếu một số write cuối trước khi host mất điện. Nguyên nhân phù hợp nhất?

**Đáp án:** Backup utility bỏ qua WAL và in-memory cache. Những write chưa được flush vào shard data có thể không nằm trong backup.

### Bài 5 — InfluxDB 2.x token hashing

Full restore từ backup OSS 2.9+ không có plaintext operator token. Cần chuẩn bị gì?

**Đáp án:** Giữ operator token trong secret manager trước khi nâng cấp/backup; dùng influx CLI v2.8.0+ và cờ `--operator-token`.

### Bài 6 — Core host mất, S3 còn

Một node Core chạy trên VM bị xóa, nhưng S3 bucket và object vẫn nguyên. Có phải copy toàn bộ backup vào bucket mới không?

**Đáp án:** Không nhất thiết. Dựng host mới, dùng đúng NODE_ID, bucket, region và credentials để kết nối lại object store hiện hữu; chỉ restore backup nếu object state bị mất/hỏng.

### Bài 7 — Core local file object store

Core dùng object store `file` trên chính ổ data của host. Ổ đó mất hoàn toàn. Có thể áp dụng quy trình host-only recovery không?

**Đáp án:** Không. Nguồn dữ liệu đã mất cùng ổ. Cần restore từ bản backup độc lập ở storage khác.

### Bài 8 — Credential bị revoke

Core log báo AccessDenied nhưng bucket vẫn liệt kê được bằng tài khoản quản trị. Hành động ưu tiên?

**Đáp án:** Kiểm tra IAM role/credential mà process Core thực sự sử dụng, bucket policy và quyền object-level. Khôi phục quyền trên cùng bucket/prefix; chưa cần restore backup.

### Bài 9 — Sai region

S3 access key đúng nhưng Core không đọc được bucket ở region khác. Cần kiểm tra gì?

**Đáp án:** Kiểm tra `AWS_DEFAULT_REGION`/`--aws-default-region`, bucket name và endpoint. Region mặc định không phù hợp có thể gây redirect hoặc request lỗi.

### Bài 10 — WAL buffer đầy ở Core 3.12

Object storage mất truy cập kéo dài và Core trả HTTP 429. Ý nghĩa?

**Đáp án:** Từ 3.12, giới hạn WAL buffered writes được thực thi; buffer đạt cap thì write tạm thời bị từ chối cho đến khi flush giải phóng capacity. Khôi phục object access và retry có kiểm soát.

### Bài 11 — Restore Core khi node còn chạy

Operator copy catalog/WAL/Parquet vào object store khi Core vẫn chạy. Rủi ro?

**Đáp án:** Restore ghi đè state trong khi process vẫn đọc/ghi có thể tạo catalog/WAL/snapshot không nhất quán. Dừng đúng node trước khi restore.

### Bài 12 — Dùng versioning thay backup

Primary S3 bật versioning 1 ngày nên đội vận hành bỏ backup định kỳ. Có hợp lý không?

**Đáp án:** Không. Versioning là lớp bảo vệ ngắn hạn cho một số accidental update/delete; không thay thế backup độc lập khi primary bị compromise, corruption hoặc xóa nhiều object.

### Bài 13 — RPO tính từ cron

Backup chạy mỗi 15 phút. Có thể kết luận RPO luôn là 15 phút không?

**Đáp án:** Không. Cần xác minh lần backup thành công gần nhất, recovery point thực tế và giới hạn WAL/cache/snapshot của từng thế hệ.

### Bài 14 — Process running nhưng query lỗi

Sau restore, service báo running nhưng query dashboard thất bại. Bài test đã PASS chưa?

**Đáp án:** Chưa. Cần kiểm tra readiness, catalog, quyền, datasource, database/bucket, query language và dữ liệu trong time range.

### Bài 15 — Hai node cùng NODE_ID

Một host cũ chưa bị fencing và host mới được khởi động với cùng NODE_ID trên Core. Rủi ro?

**Đáp án:** Hai process có thể cùng thao tác trên node namespace; phải fencing host cũ và chỉ duy trì một writer cho node identity đó.

### Câu hỏi tự kiểm tra

1. **RPO là gì?** Khoảng dữ liệu tối đa có thể mất.
2. **RTO là gì?** Thời gian tối đa để khôi phục dịch vụ theo tiêu chí đã định.
3. **Ba failure domain của bài này là gì?** Mất host, mất disk và mất quyền truy cập object storage.
4. **Mất host có đồng nghĩa mất dữ liệu không?** Không; volume/object store có thể còn.
5. **InfluxDB OSS 1.13 có hỗ trợ clustering không?** Không; HA cluster cần InfluxDB Enterprise.
6. **Ba path quan trọng của InfluxDB 1.x là gì?** Meta, data và WAL.
7. **Backup 1.x có sao chép WAL/cache không?** Không.
8. **Vì sao mất WAL có thể mất write gần nhất?** Write chưa flush vào TSM có thể còn trong WAL.
9. **InfluxDB 2.x engine path chứa gì?** TSM data và WAL.
10. **Metadata files quan trọng của 2.x là gì?** Bolt và SQLite files cùng cấu hình liên quan.
11. **Lệnh backup OSS 2.x là gì?** `influx backup`.
12. **Full restore 2.x khôi phục gì?** Time-series data và key-value metadata như token, user, dashboard.
13. **Token hashing mặc định có từ version nào?** OSS 2.9.0.
14. **Full restore backup hashed token cần gì?** influx CLI v2.8.0+ và `--operator-token`.
15. **InfluxDB 3 Core lưu dữ liệu và metadata ở đâu?** Object storage.
16. **Core có built-in backup/restore CLI giống 2.x không?** Không; dùng quy trình object-storage thủ công.
17. **Thứ tự backup Core là gì?** snapshots, dbs, wal, catalog, catalog checkpoint.
18. **Thứ tự restore Core là gì?** catalog checkpoint, catalog, WAL, dbs, snapshots.
19. **NODE_ID có vai trò gì?** Namespace node state trong object storage.
20. **Host Core mất nhưng S3 còn thì khôi phục thế nào?** Dựng host mới và kết nối lại cùng bucket/NODE_ID.
21. **Core dùng file object store trên disk bị mất thì sao?** Restore từ backup độc lập.
22. **Ba semantics object store bắt buộc là gì?** Strong read-after-write, strong list-after-write và conditional PUT.
23. **Vì sao sai IAM policy gây lỗi dù bucket còn tồn tại?** Process không đủ quyền list/get/put/delete object cần thiết.
24. **Vì sao cần kiểm tra region và endpoint?** Request có thể đi sai vùng hoặc sai S3-compatible endpoint.
25. **IAM role có lợi gì so với access key dài hạn?** Giảm secret tĩnh và hỗ trợ credential rotation theo nền tảng.
26. **Object versioning có thay backup không?** Không.
27. **Core 3.12 trả 429 trong trường hợp nào?** WAL buffered-write limit đạt cap và write tạm thời bị từ chối.
28. **Có nên bật no_sync để vượt object-store outage?** Không; nó bỏ chờ persistence và tăng nguy cơ mất dữ liệu.
29. **Vì sao không tạo NODE_ID mới khi credential lỗi?** Có thể khiến node nhìn thấy state rỗng thay vì namespace dữ liệu cũ.
30. **Khi nào cần restore object storage?** Khi object state thật sự mất, bị xóa hoặc hỏng, không chỉ vì credential tạm thời bị từ chối.
31. **Điều kiện trước khi restore Core là gì?** Dừng node, xác minh backup và target namespace, giữ cấu trúc object.
32. **Tại sao không ghép catalog từ backup A và WAL từ backup B?** Các thành phần cần nhất quán theo cùng recovery point.
33. **Tại sao phải fencing host cũ?** Ngăn hai writer cùng ghi sau failover.
34. **Một query LIMIT 10 có đủ để xác minh restore không?** Không; cần time range, metadata, schema và query đại diện.
35. **Khi nào chuyển DNS/client?** Sau khi query, write, metadata và endpoint được xác minh.
36. **RPO phải đo từ đâu?** Từ timestamp dữ liệu mới nhất thực sự có thể khôi phục.
37. **RTO kết thúc khi nào?** Khi dịch vụ đáp ứng tiêu chí query/ingest đã định, không chỉ khi process chạy.
38. **Mất object-store access có luôn là data loss không?** Không; object có thể còn nguyên và chỉ thiếu quyền/kết nối.
39. **Vì sao cần backup sang account/bucket riêng?** Bảo vệ trước compromise hoặc xóa nhầm ở primary.
40. **Một drill PASS cần bằng chứng gì?** Backup ID, recovery point, query/write tests, log, RPO/RTO và xác nhận isolation/cutover.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB OSS 1.x — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/).
- [InfluxDB OSS 1.x — High availability](https://docs.influxdata.com/influxdb/v1/high_availability/).
- [InfluxDB OSS 1.x — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/).
- [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/).
- [InfluxDB OSS 2.x — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/).
- [InfluxDB OSS 2.x — Token hashing](https://docs.influxdata.com/influxdb/v2/admin/tokens/token-hashing/).
- [InfluxDB 3 Core — Back up and restore data](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/).
- [InfluxDB 3 Core — Use Amazon S3 for object storage](https://docs.influxdata.com/influxdb3/core/object-storage/s3/).
- [InfluxDB 3 Core — Object storage requirements](https://docs.influxdata.com/influxdb3/core/object-storage/).
- [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Core — Write and WAL durability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
- [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/).

**Ghi nhớ:** Mất host, mất disk và mất object-store access là ba tình huống khác nhau. Nếu storage còn nguyên, ưu tiên khôi phục host/volume/credential trên cùng state; chỉ restore khi dữ liệu thực sự mất hoặc hỏng. Với 1.x, backup bỏ qua WAL/cache; với 2.x, bảo vệ cả engine và metadata bằng CLI backup; với 3 Core, object storage là nguồn dữ liệu chính và phải giữ đúng NODE_ID, cấu trúc catalog/WAL/Parquet/snapshot. Chỉ kết thúc diễn tập khi query, ingest, metadata, RPO và RTO đều có bằng chứng.
