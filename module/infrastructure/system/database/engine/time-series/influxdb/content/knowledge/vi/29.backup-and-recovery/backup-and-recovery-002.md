# Phân biệt sao lưu dữ liệu, metadata, cấu hình và thông tin xác thực

> **Chương:** Sao lưu và phục hồi. **Phạm vi:** nhận diện bốn lớp cần bảo vệ khi vận hành InfluxDB: dữ liệu chuỗi thời gian, metadata/catalog, cấu hình triển khai và thông tin xác thực. Bài học giải thích nội dung thường có trong backup theo InfluxDB 1.x, 2.x và 3.x, những thành phần phải quản lý riêng, cùng cách lập kế hoạch và kiểm chứng khả năng phục hồi.

Một bản backup có thể chứa hàng terabyte point nhưng vẫn không đủ để dựng lại dịch vụ. Nếu thiếu database/bucket metadata, cấu hình object storage, chứng thư TLS hoặc token quản trị, dữ liệu có thể còn nguyên mà ứng dụng không thể kết nối hoặc không thể khôi phục đúng quyền truy cập.

Ngược lại, sao lưu riêng file cấu hình và token cũng không thay thế được dữ liệu time-series. Vì vậy, trước khi thiết kế lịch backup, cần xác định rõ bốn lớp tài sản:

1. **Data:** point và các file lưu trữ chứa giá trị đo, event, timestamp.
2. **Metadata:** cấu trúc logic giúp InfluxDB hiểu dữ liệu, chẳng hạn database, retention policy, bucket, organization, table/catalog, shard hoặc thông tin người dùng tùy phiên bản.
3. **Configuration:** cách triển khai và vận hành node/cluster, gồm file cấu hình, tham số khởi động, environment variables, service/container manifests, network và storage settings.
4. **Credentials và secrets:** token, mật khẩu, khóa TLS, khóa mã hóa, thông tin xác thực object storage, IAM/service-account credentials và các bí mật cho hệ thống phụ thuộc.

Bốn lớp có thể nằm ở các vị trí backup khác nhau. Không được giả định một lệnh backup của InfluxDB sẽ tự động thu thập toàn bộ bốn lớp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt data, metadata, configuration và credentials.
2. Xác định thành phần nào được công cụ backup của từng phiên bản InfluxDB thu thập.
3. Nhận biết metadata cần thiết để diễn giải và truy cập dữ liệu sau restore.
4. Lập danh mục cấu hình và secrets nằm ngoài data backup.
5. Phân biệt backup của InfluxDB OSS, Enterprise và dịch vụ Cloud/managed.
6. Hiểu các giới hạn backup/restore riêng của TSM 1.x/2.x và InfluxDB 3.
7. Thiết kế backup manifest, lịch bảo vệ và phân quyền truy cập.
8. Xác định RPO/RTO theo từng lớp tài sản.
9. Thực hiện restore drill và xác minh dữ liệu, metadata, cấu hình, credentials.
10. Tránh để backup chứa secret bị lộ hoặc không thể giải mã khi cần khôi phục.

## 2. Bốn lớp tài sản cần bảo vệ

### 2.1 Data — dữ liệu chuỗi thời gian

Data là nội dung mà ứng dụng thu thập và truy vấn: measurement/table, tag set, field values, timestamp và các event. Tùy engine, data có thể nằm trong shard/TSM files, WAL, snapshot, Parquet files hoặc object storage.

Ví dụ một dòng telemetry:

```text
environment,site=hcm,device_id=ahu-17 temperature_c=27.4,humidity_pct=63.2 1796083200000000000
```

Trong ví dụ, measurement là environment, tags là site và device_id, fields là các giá trị nhiệt độ/độ ẩm, timestamp xác định thời điểm đo. Data backup phải giữ nguyên các giá trị và timestamp này để query sau restore cho cùng kết quả.

Data thường là phần lớn nhất của backup. Tuy nhiên, chỉ giữ các file data thô mà bỏ metadata có thể khiến database không thể nhận diện đúng shard, table hoặc snapshot tương ứng.

### 2.2 Metadata — cấu trúc và catalog

Metadata mô tả dữ liệu được tổ chức và quản lý như thế nào. Tùy phiên bản, nó có thể gồm:

- InfluxDB 1.x: database, retention policy, shard group, shard metadata và metadata quản trị liên quan.
- InfluxDB 2.x: organization, bucket, retention duration, bucket IDs, users, tokens, dashboards và các key-value resources tùy phạm vi backup.
- InfluxDB 3.x: catalog checkpoint/log, database/table definitions và metadata nội bộ cần để diễn giải WAL, snapshots, Parquet files; Enterprise còn có metadata cluster và file cấu hình/giấy phép theo product.

Metadata không đồng nghĩa với data. Ví dụ bucket tên telemetry-prod có thể tồn tại trong metadata nhưng nếu shard/Parquet data bị mất thì bucket vẫn rỗng. Ngược lại, một tập file data không có catalog tương thích có thể không được engine nhận diện như trạng thái hợp lệ.

### 2.3 Configuration — cách dịch vụ được triển khai

Configuration xác định cách tiến trình InfluxDB chạy và kết nối với hạ tầng:

- File cấu hình như `influxdb.conf` hoặc TOML config theo product.
- Command-line flags và environment variables.
- systemd unit, drop-in overrides, Docker Compose, Kubernetes Deployment/StatefulSet và volume mounts.
- Đường dẫn data directory, node ID, cluster ID và object-store backend.
- TLS listener, bind address, port, proxy, load balancer, firewall và DNS.
- Retention, resource limits, query settings, logging, monitoring và backup schedule.
- Cấu hình Telegraf, Grafana, Kapacitor hoặc ứng dụng ghi/đọc dữ liệu.

Configuration thường nằm ngoài backup data. Một số phiên bản Enterprise 3 có file cấu hình cluster trong object storage backup, nhưng vẫn cần giữ manifest triển khai, systemd/container orchestration và cấu hình hạ tầng bên ngoài.

### 2.4 Credentials và secrets

Credentials là dữ liệu bí mật cho phép một người hoặc dịch vụ xác thực. Ví dụ:

- InfluxDB API token, operator/admin token và token dùng bởi Telegraf/Grafana.
- Username/password của InfluxDB 1.x Enterprise hoặc tài khoản tích hợp.
- Private key và certificate cho TLS/mTLS.
- AWS access key, session token, Azure storage key, Google service-account key.
- KMS key, encryption key hoặc secret dùng để giải mã backup.
- Password của backup repository, object-store replication hoặc external vault.

Credentials phải được quản lý như secrets. Không ghi plaintext token, password hoặc private key vào README, manifest backup, ticket hay log. Manifest chỉ nên ghi tên secret, hệ thống lưu trữ, phiên bản/rotation reference và người chịu trách nhiệm.

## 3. Ma trận: backup nào bảo vệ lớp nào?

| Lớp tài sản | Ví dụ nội dung | Có thể nằm trong database backup? | Cần kế hoạch riêng? |
|---|---|---|---|
| Data | Point, field, timestamp, shard, WAL, Parquet | Có, tùy engine và trạng thái persistence | Có: kiểm tra RPO, phạm vi và tính toàn vẹn |
| Metadata | Database/bucket/catalog, retention, org, user/token metadata | Có, tùy lệnh và phiên bản | Có: xác minh phạm vi restore |
| Configuration | influxdb.conf, environment, systemd, container, TLS listener | Thường không đầy đủ | Có |
| Credentials | Token, password, private key, cloud storage key | Không được mặc định coi là có | Có, qua secret manager/vault |
| Hạ tầng phụ thuộc | DNS, IAM policy, KMS, object-store lifecycle, firewall | Không | Có |
| Công cụ và phiên bản | InfluxDB binary/image, CLI, Telegraf, plugins | Không | Có |

Một lệnh backup có thể bao gồm metadata nhưng không chứa cấu hình máy chủ. Cũng có trường hợp metadata backup chứa thông tin nhạy cảm. Do đó cần đọc tài liệu đúng product/version, xem manifest backup và thử restore để biết nội dung thực tế.

## 4. Quan hệ giữa data, metadata, configuration và credentials

Có thể hình dung quy trình khôi phục như bốn phụ thuộc:

```mermaid
flowchart TD
    A[Data: points, WAL, shards, Parquet] --> E[InfluxDB hoạt động sau restore]
    B[Metadata: database, bucket, catalog] --> E
    C[Configuration: node, storage, network, runtime] --> E
    D[Credentials: tokens, passwords, keys] --> E
    F[External dependencies: DNS, IAM, KMS, TLS CA] --> E
```

- Data cung cấp nội dung cần truy vấn.
- Metadata cho engine biết dữ liệu thuộc database/table/bucket nào.
- Configuration chỉ ra nơi lưu trữ, node identity, listener và cách chạy.
- Credentials cho phép tiến trình, người vận hành và client xác thực.
- External dependencies cho phép kết nối object storage, giải mã dữ liệu và xác minh TLS.

Nếu một lớp không thể phục hồi, dịch vụ có thể khởi động nhưng không sẵn sàng cho ứng dụng. Ví dụ: restore data thành công nhưng mất token của Telegraf sẽ làm ingest ngừng; restore token nhưng thiếu CA certificate có thể khiến client từ chối kết nối TLS.

## 5. Xác định phạm vi backup bằng inventory

Trước khi chọn công cụ, lập inventory theo từng instance/cluster:

| Nhóm | Câu hỏi cần trả lời | Bằng chứng nên lưu |
|---|---|---|
| Data | Database/bucket/table nào cần bảo vệ? Dung lượng và retention bao nhiêu? | Danh sách namespace, size, point count |
| Metadata | Database/RP, org/bucket, catalog, user và dashboard nào cần phục hồi? | Export/listing hoặc backup manifest |
| Configuration | File, flag, environment và deployment manifest nằm ở đâu? | Config inventory, version control commit |
| Credentials | Token/secret nào cần để khởi động, backup và client reconnect? | Secret reference, owner, rotation record |
| Storage | Data nằm ở local disk, S3, Azure, GCS hay backend khác? | Endpoint, bucket/container, IAM reference |
| External services | Có KMS, DNS, TLS CA, proxy, monitoring, alerting không? | Dependency map và recovery contact |

Đừng ghi secret value vào inventory. Hãy ghi tên tham chiếu, ví dụ `vault://production/influxdb/operator-token`, phiên bản secret và quy trình cấp lại. Kiểm tra người trực sự cố có quyền truy cập vault trong tình huống disaster recovery.

## 6. InfluxDB 1.x: tách shard data và metadata

### 6.1 InfluxDB OSS 1.x

Công cụ `influxd backup` tạo backup cho time-series data và metadata. Portable format thường là lựa chọn phù hợp từ InfluxDB 1.5 trở lên; nó tạo các thành phần:

| Thành phần | Ý nghĩa |
|---|---|
| File `.meta` | InfluxDB metadata |
| Các file `.sNN.tar.gz` | Time-series data của shard |
| File `.manifest` | Mô tả những thành phần được thu thập |

Legacy format chỉ dùng với InfluxDB OSS 1.x. Portable format tương thích giữa InfluxDB 1.5–1.13 và InfluxDB Enterprise. Phải kiểm tra format và phiên bản nguồn/đích trước khi restore; không dùng lệnh backup v2 để xử lý instance 1.x.

Ví dụ tạo portable backup:

```bash
influxd backup -portable /backup/influxdb-v1/2026-12-07
```

Một chi tiết quan trọng: backup utility của InfluxDB OSS 1.x bỏ qua WAL files và dữ liệu còn trong memory cache. Nếu yêu cầu RPO thấp, phải hiểu write/flush behavior của phiên bản đang chạy và kiểm tra shard backup có bao phủ mốc dữ liệu cần bảo vệ hay không. Không sao chép riêng thư mục data đang hoạt động rồi mặc định coi đó là backup nhất quán.

Time-based backup với `-start` hoặc `-stop` cũng không cắt chính xác từng point theo thời gian. InfluxDB chọn các shard có chứa dữ liệu thuộc khoảng yêu cầu; toàn bộ shard được đưa vào backup. Khi restore, có thể xuất hiện point nằm ngoài time range được chỉ định.

Restore portable backup:

```bash
influxd restore -portable /backup/influxdb-v1/2026-12-07
```

Nguồn và đích cần cùng phiên bản hoặc chỉ khác minor version trong phạm vi được tài liệu hỗ trợ. InfluxDB OSS 1.13 không hỗ trợ incremental backup và không restore trực tiếp vào database đã tồn tại theo quy trình online thông thường. Nếu cần giữ database hiện hữu, restore vào database tạm rồi chuyển dữ liệu theo kế hoạch có kiểm chứng.

### 6.2 InfluxDB 1 Enterprise

InfluxDB 1 Enterprise có cluster metastore và shard data. Backup utility tạo bản sao của cả hai phần ở thời điểm backup:

- **Metastore:** thông tin cấu trúc và quản trị cluster.
- **Shard archives:** dữ liệu time-series.
- **Manifest:** mô tả nội dung backup và thời điểm tạo.

Tài liệu Enterprise nêu metastore backup `.meta` bao gồm usernames và passwords. Vì vậy, metadata backup của Enterprise phải được phân loại là dữ liệu nhạy cảm, mã hóa khi lưu trữ và giới hạn quyền đọc.

Enterprise hỗ trợ các kiểu:

| Kiểu backup | Nội dung |
|---|---|
| Full | Metastore và shard data |
| Incremental | Metastore và shard data thay đổi kể từ backup trước |
| Metastore-only | Chỉ metadata của cluster |

Incremental là mặc định trong một số workflow Enterprise. Giữ full, incremental và metastore-only backups ở các thư mục riêng để tránh nhầm chuỗi restore. Cần bảo vệ metastore ngay cả khi shard data được sao lưu thường xuyên hơn, bởi thiếu metastore có thể làm cluster không khôi phục được cấu trúc quản trị.

### 6.3 Những gì vẫn cần sao lưu riêng ở v1

Ngay cả khi portable/Enterprise backup chứa metadata, vẫn phải quản lý riêng:

- File `influxdb.conf` và environment variables.
- systemd service, init script, container definition và volume mount.
- TLS certificate/private key, CA chain và listener settings.
- Firewall, DNS, load balancer, RPC bind address và network policy.
- Telegraf/Grafana/Kapacitor config và token/password dùng bởi client.
- Bản binary/package, version, plugin và quy trình cài đặt.
- Backup encryption key và quyền truy cập kho backup.

Đặc biệt với Enterprise, backup metastore có thể chứa username/password; không gửi file `.meta` qua kênh hỗ trợ hoặc chia sẻ như một file dữ liệu thông thường.

## 7. InfluxDB 2.x: data backup và key-value metadata

### 7.1 Nội dung backup

InfluxDB OSS 2.x dùng lệnh `influx backup` để sao lưu time-series data và metadata vào một tập file trong thư mục đích. Lệnh yêu cầu đường dẫn backup và root authorization token để xác thực.

Ví dụ:

```bash
influx backup /backup/influxdb-v2/2026-12-07 -t "$INFLUX_OPERATOR_TOKEN"
```

Không đưa token trực tiếp vào shell history hoặc log. Lấy token từ secret manager hoặc biến môi trường được bảo vệ; bảo đảm output của pipeline không in giá trị bí mật.

Lệnh `influx restore` có thể restore một bucket cụ thể hoặc dùng `--full` để thay thế toàn bộ time-series data và key-value data của InfluxDB, chẳng hạn tokens, users và dashboards. Đây là khác biệt quan trọng giữa restore chọn lọc và full restore.

### 7.2 Restore chọn lọc và full restore

Ví dụ restore một bucket sang tên mới:

```bash
influx restore \
  --bucket telemetry \
  --new-bucket telemetry-recovered \
  /backup/influxdb-v2/2026-12-07
```

CLI không restore trực tiếp vào bucket đã tồn tại. Nếu muốn giữ tên bucket, phải lập kế hoạch xử lý bucket đích theo hướng dẫn phiên bản, bao gồm việc xóa bucket cũ nếu chọn thay thế. Đây là thao tác có ảnh hưởng dữ liệu; kiểm tra đúng organization, bucket ID và backup trước khi thực hiện.

Full restore:

```bash
influx restore --full /backup/influxdb-v2/2026-12-07
```

`--full` thay thế toàn bộ dữ liệu và key-value resources trên server. Không chạy trên production chỉ để thử nghiệm một bucket. Dùng instance phục hồi riêng hoặc change plan có kiểm soát.
### 7.3 Token hashing từ InfluxDB OSS 2.9

Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Token được lưu dưới dạng hash; backup tạo từ instance 2.9+ theo mặc định không chứa plaintext operator token có thể lấy lại. Khi restore full backup loại này, CLI cần operator token riêng qua `--operator-token` và phiên bản CLI hỗ trợ (2.8.0+). Lưu token khôi phục trước lần khởi động đầu tiên khi nâng cấp lên 2.9.0; token đã hash không thể lấy lại plaintext bằng cách đọc file database hoặc backup.

Ví dụ:

```bash
influx restore --full --operator-token "$INFLUX_RESTORE_OPERATOR_TOKEN" /backup/influxdb-v2/2026-12-07
```

Token dùng để khôi phục là một secret riêng. Backup metadata có thể giữ đối tượng token/user, nhưng không có nghĩa plaintext token cũ được khôi phục để client tiếp tục dùng. Chuẩn bị quy trình cấp lại/rotate token và cập nhật Telegraf, Grafana, ứng dụng, automation sau restore.
### 7.4 CLI config không phải server backup

Influx CLI có thể lưu host, organization và token trong cấu hình local của người vận hành. Đây là cấu hình client, không phải thay thế cho backup server. Quản lý riêng:

- CLI config path và version.
- Host/organization mặc định.
- Token reference hoặc cách lấy token từ vault.
- TLS CA/certificate cần để kết nối.
- Quyền của tài khoản dùng cho backup/restore.

InfluxDB Cloud TSM không được backup bằng lệnh `influx backup` của OSS v2. Với dịch vụ managed, sử dụng cơ chế export/backup được nhà cung cấp hỗ trợ và kiểm tra điều khoản retention/restore của dịch vụ.
## 8. InfluxDB 3 Core: backup thủ công ở object storage

### 8.1 Vì sao Core cần quy trình riêng?

InfluxDB 3 Core lưu data và metadata trong object storage. Phiên bản Core hiện không cung cấp lệnh backup/restore tích hợp như CLI của một số product khác; cần sao chép object-store state theo thứ tự được tài liệu hướng dẫn để giữ tính nhất quán.

Các backend được hỗ trợ gồm local filesystem, AWS S3 và S3-compatible storage như MinIO, Azure Blob Storage và Google Cloud Storage. Quy trình này không áp dụng cho memory-based object store vì dữ liệu trong bộ nhớ không phải kho lưu trữ bền vững có thể sao chép như object files.

### 8.2 Những thành phần trong node state

| Đường dẫn tương đối | Vai trò |
|---|---|
| `<node_id>/_catalog_checkpoint` | Checkpoint trạng thái catalog |
| `<node_id>/catalog/` | Catalog log, ghi các thay đổi metadata |
| `<node_id>/wal/` | Write-ahead log chứa dữ liệu đã ghi |
| `<node_id>/snapshots/` | Snapshot mô tả các Parquet files đã persist |
| `<node_id>/dbs/<db>/<table>/<date>/` | Parquet files theo database, table và thời gian |
| `<node_id>/table-snapshots/` | Table snapshots có thể được tái tạo khi restart; tài liệu đánh dấu optional cho backup |

Những thành phần này liên kết với nhau. Chỉ copy thư mục dbs/ sẽ không tạo thành backup đầy đủ vì catalog, snapshot và WAL cũng tham gia xác định trạng thái có thể phục hồi.

### 8.3 Thứ tự sao lưu và phục hồi

Thứ tự copy backup được khuyến nghị:

1. snapshots/
2. dbs/
3. wal/
4. catalog/
5. _catalog_checkpoint

Khi restore, thứ tự được đảo ngược:

1. _catalog_checkpoint
2. catalog/
3. wal/
4. dbs/
5. snapshots/

Thực hiện lúc downtime hoặc tải thấp nếu có thể. Nếu object store tiếp tục thay đổi trong lúc copy, các file được sao chép có thể đại diện cho những thời điểm khác nhau. Không tự thay đổi thứ tự hoặc chỉ copy các folder có vẻ chứa nhiều dữ liệu.

### 8.4 Recovery point và giới hạn

Recovery thành công về một thời điểm nhất quán gắn với snapshot mới nhất có trong backup. Dữ liệu được ghi sau snapshot có thể không xuất hiện nếu WAL tương ứng đã bị xóa sau khi quá trình backup lấy bản sao. Các Parquet files không có snapshot reference sẽ bị bỏ qua.

Restore ghi đè trạng thái hiện có; quy trình thủ công yêu cầu dừng InfluxDB, khôi phục đúng node state và bảo đảm owner/permissions đúng trước khi khởi động. Thực hiện trên target data directory đã xác nhận và luôn kiểm tra backup trước khi thao tác có thể ghi đè.

### 8.5 Object-store versioning không thay thế backup

Versioning hoặc soft delete của nhà cung cấp có thể giúp phục hồi object bị xóa/ghi nhầm trong một cửa sổ ngắn. Tuy nhiên, nó không thay thế bản backup định kỳ ở bucket/account khác:

- Lỗi hoặc compromise của primary object store có thể ảnh hưởng cả dữ liệu và các version.
- Dữ liệu sai được ghi vào primary store có thể được nhân bản sang replica.
- Compaction tạo thêm Parquet files và làm chi phí versioning tăng.
- Khôi phục hàng loạt bằng cách chọn từng object version có thể không thực tế.

Dùng versioning như lớp bảo vệ ngắn hạn bổ sung; giữ backup độc lập, có manifest và có restore drill.
## 9. InfluxDB 3 Enterprise: phân biệt storage engine trước khi backup

### 9.1 Enterprise trên upgraded storage engine

InfluxDB 3 Enterprise có built-in backup/restore CLI khi cluster sử dụng upgraded storage engine (Pacha tree). Đây là mặc định của cluster mới hoặc cluster cũ đã chạy bước storage engine upgrade. Các cluster dùng Parquet engine cũ, ví dụ cluster khởi tạo trên 3.10 trở về trước và chưa nâng cấp, vẫn dùng thủ tục manual object-storage copy.

Vì vậy, trước khi chạy lệnh backup, phải xác minh engine của cluster. Endpoint backup chỉ hoạt động khi backup engine có trên node thực hiện compaction. Query-only node hoặc ingest-only node không phải vị trí chạy backup. Lệnh cần admin token hoặc admin user.

### 9.2 Backup full và incremental

Ví dụ tạo full backup:

```bash
influxdb3 create backup --name base
influxdb3 status backup --name base
```

Backup chạy bất đồng bộ. Lệnh tạo backup có thể trả về khi job mới bắt đầu; phải chờ trạng thái completed trước khi dùng backup đó làm parent cho incremental tiếp theo.

Ví dụ incremental chain:

```bash
influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1
influxdb3 create backup --name inc-2 --incremental --parent inc-1
influxdb3 status backup --name inc-2
```

Restore từ incremental cuối sẽ lần theo parent chain tới full backup nền; không cần tự restore từng mắt xích. Nhưng nếu xóa một incremental backup có child, toàn bộ backup phụ thuộc vào nó có thể bị xóa theo. Bảo vệ backup chain như một tập hợp có quan hệ, không xóa một file hoặc một tên backup mà chưa kiểm tra dependency.

### 9.3 Những gì Enterprise backup chứa

Object storage layout của Enterprise có cả cluster files và node files:

| Phạm vi | Thành phần |
|---|---|
| Cluster | Catalog checkpoint/log, Enterprise config, commercial/trial license file nếu có |
| Node | WAL, snapshots, Parquet data files, table snapshots |
| Compactor node | Compaction summary/detail và generation/Parquet files |

Backup captures dữ liệu đã persist lên object storage. Các write vẫn chỉ nằm trong memory buffer và chưa flush vào WAL không được bao gồm. Để giảm khoảng dữ liệu chưa persist trước backup, tài liệu khuyến nghị giữ write behavior mặc định no_sync=false, tức chỉ acknowledge sau khi WAL persistence hoàn tất.

### 9.4 Restore là point-in-time rollback

Ví dụ bắt đầu restore:

```bash
influxdb3 create restore --backup base
influxdb3 status restore
```

Restore chạy bất đồng bộ và chỉ một restore có thể chạy trên toàn cluster tại một thời điểm. Restore là rollback về backup point-in-time, không phải additive merge vào trạng thái hiện tại. Catalog được khôi phục và WAL bị cắt về watermark của backup để node restart không replay lại các write đã rollback.

Vì restore thay đổi trạng thái cluster, phải ghi lại backup name, restore ID/status, thời điểm bắt đầu/kết thúc và người chịu trách nhiệm. Kiểm tra kỹ target cluster và backup chain trước khi bắt đầu.

### 9.5 Những gì vẫn cần giữ riêng

Dù object storage backup của Enterprise có thể chứa Enterprise config và license files, vẫn cần quản lý riêng:

- Deployment manifests, service manager, container orchestration và volume/network definitions.
- Object-store account, IAM policies, credentials, endpoint và region.
- Admin token hoặc admin identity dùng để chạy backup/restore.
- TLS certificates, private keys, CA bundle và secrets của client.
- KMS/encryption keys, monitoring, DNS, load balancer và backup destination access.
- Version/build, storage-engine upgrade state và node/cluster identity.

Không giả định cluster config file hoặc license file thay thế được các secrets và tài nguyên hạ tầng này.
## 10. Cấu hình và credentials phải được quản lý riêng

### 10.1 Backup configuration có kiểm soát

Configuration nên được quản lý theo phiên bản để biết thay đổi nào tạo ra trạng thái dịch vụ. Có thể lưu:

- File cấu hình server đã loại secret hoặc đã thay secret value bằng reference.
- systemd unit và drop-in, Docker Compose, Kubernetes manifests.
- Command-line flags, environment variable names và giá trị không nhạy cảm.
- Data directory, node ID, cluster ID, object-store type và endpoint.
- TLS listener, port, bind address, proxy và network rules.
- Retention, resource limits, logging, monitoring và backup schedule.
- Phiên bản InfluxDB, CLI, Telegraf, plugin và container image digest.

Không commit plaintext token/password/private key vào Git. Dùng secret reference hoặc secret injection khi deploy. Một bản cấu hình đã lưu nhưng thiếu secret reference hoặc không có quy trình lấy secret sẽ không đủ để khởi động hệ thống.

### 10.2 Chú ý cấu hình InfluxDB 3 Core

InfluxDB 3 Core nhận cấu hình qua command-line options hoặc environment variables; CLI flags có độ ưu tiên cao hơn environment variables. Với DEB/RPM install, file TOML thường nằm ở `/etc/influxdb3/influxdb3-core.conf`; systemd launcher đọc file và chuyển từng option thành environment variable `INFLUXDB3_*` trước khi chạy `influxdb3 serve`. Bản thân `influxdb3 serve` hiện không đọc TOML trực tiếp theo cơ chế đó.

Khi backup cấu hình, lưu cả file TOML, systemd launcher/override, environment names và flags thực tế. Nếu chỉ copy TOML mà triển khai đích không dùng systemd launcher tương ứng, cấu hình có thể không được áp dụng. Ghi rõ phiên bản và cách service khởi động.

### 10.3 Credentials không phải configuration thông thường

Tách secret values khỏi cấu hình. Ví dụ:

| Secret | Mục đích | Nơi quản lý |
|---|---|---|
| Operator/admin token | Backup, restore, quản trị | Secret manager |
| Telegraf write token | Ingest metrics | Secret manager/agent secret store |
| Grafana read token | Query dashboard | Secret manager |
| TLS private key | Xác thực server/client | PKI/secret manager |
| Object-store access key | Đọc/ghi S3/Azure/GCS | IAM role hoặc secret manager |
| KMS key reference/material | Giải mã backup | KMS/escrow theo chính sách |
| Backup repository credential | Đọc/ghi kho backup | Secret manager |

Ưu tiên IAM role, workload identity hoặc short-lived credentials thay cho access key dài hạn nếu nền tảng hỗ trợ. Cấp quyền riêng cho backup writer, restore operator và người đọc backup. Quyền backup có thể cho phép đọc toàn bộ dữ liệu và metadata nên phải được xem là quyền nhạy cảm.

### 10.4 Kế hoạch token sau restore

Sau restore, không giả định mọi client token vẫn hợp lệ. Kiểm tra:

1. Token hoặc user nào được phục hồi theo đúng loại backup.
2. Token plaintext nào cần được cấp lại vì chỉ hash được lưu.
3. Token nào đã hết hạn, bị thu hồi hoặc đã rotate.
4. Client nào cần nhận secret mới: Telegraf, Grafana, application, scheduled jobs.
5. Audit log và quyền tối thiểu sau khi cấp lại.

Nếu không thể khôi phục một token cũ, cấp token mới với quyền tương đương tối thiểu và cập nhật client theo thứ tự có thể kiểm soát.

## 11. Backup manifest: ghi những gì đã bảo vệ

Mỗi backup set nên có manifest đi cùng, độc lập với dữ liệu được backup. Manifest giúp người trực sự cố biết backup thuộc hệ thống nào, gồm những lớp nào và phải dùng quy trình restore nào.

### 11.1 Trường manifest đề xuất

| Trường | Ví dụ hoặc ý nghĩa |
|---|---|
| backup_id | Tên duy nhất và timestamp UTC |
| product/edition/version | InfluxDB OSS 2.9.1 hoặc InfluxDB 3 Core build |
| storage_engine | TSM, Parquet, upgraded engine |
| source_cluster/node | Cluster ID, node ID, environment |
| backup_type | Full, incremental, metadata-only, object-store copy |
| data_scope | Database/bucket/table, shard/time range |
| metadata_scope | Catalog, org, bucket, users/tokens metadata |
| config_reference | Git commit hoặc artifact version |
| credential_reference | Tên secret/vault reference; không có plaintext |
| object_store | Backend, account/bucket reference, region |
| consistency_point | Snapshot/checkpoint/WAL watermark hoặc thời điểm backup |
| encryption | Algorithm/key reference và key version |
| checksum | SHA-256 hoặc provider checksum |
| restore_compatibility | Phiên bản/edition đích đã kiểm tra |
| status | Started, completed, failed và completion time |
| owner | Team hoặc người chịu trách nhiệm |
| restore_test | Ngày test gần nhất, kết quả và thời gian phục hồi |

### 11.2 Ví dụ manifest không chứa secret

```yaml
backup:
  id: influx-prod-2026-12-07T010000Z
  product: influxdb-oss
  edition: v2
  version: 2.9.1
  backup_type: full
  completed_at: "2026-12-07T01:18:42Z"

scope:
  data: all-buckets
  metadata: full-key-value
  config_reference: git://ops/influxdb-config@a31c9d2
  credential_reference:
    operator_token: vault://prod/influxdb/operator
    telegraf_token: vault://prod/telegraf/influx-write

security:
  encryption: provider-managed-kms
  key_reference: kms://backup-prod/influxdb
  checksum_file: SHA256SUMS

recovery:
  rpo_target: 1h
  rto_target: 2h
  restore_test: "2026-11-30"
```

Manifest chỉ chứa reference và metadata vận hành. Không ghi token thật, password, private key hoặc nội dung file secret vào manifest hay log backup.
### 11.3 Kiểm tra backup hoàn tất

Một job trả về trạng thái bắt đầu không có nghĩa backup đã hoàn thành. Với job bất đồng bộ, poll status đến `completed`; ghi nhận `failed` và giữ log lỗi nếu không thành công. Kiểm tra số file, tổng dung lượng, checksum và khả năng đọc từ backup destination. Không tạo incremental child dựa trên full/incremental backup đang `in_progress`.

## 12. Đặt RPO/RTO cho từng lớp tài sản

### 12.1 Phân biệt RPO và RTO

- **RPO (Recovery Point Objective):** lượng dữ liệu hoặc trạng thái tối đa có thể chấp nhận mất, tính ngược từ thời điểm sự cố tới recovery point gần nhất có thể khôi phục.
- **RTO (Recovery Time Objective):** thời gian tối đa để đưa dịch vụ trở lại mức hoạt động đã cam kết.

RPO không phải thời điểm bắt đầu job backup. Với InfluxDB 3 Enterprise, backup chỉ chứa dữ liệu đã persist lên object storage; với InfluxDB 3 Core, recovery point phụ thuộc snapshot/WAL state. Với InfluxDB OSS 1.x, backup utility bỏ qua WAL và memory cache. Vì vậy, cần đo khoảng cách giữa dữ liệu đã được acknowledge, dữ liệu đã được persistence và trạng thái thực sự có trong backup.

### 12.2 Ví dụ mục tiêu theo lớp

| Lớp | RPO minh họa | RTO minh họa | Cách kiểm tra |
|---|---:|---:|---|
| Data telemetry | 15 phút | 2 giờ | Query timestamp mới nhất và count theo window |
| Metadata/catalog | 1 giờ | 1 giờ | So sánh database/bucket/table, retention và catalog |
| Configuration | Sau mỗi thay đổi | 30–60 phút | Deploy lại từ artifact/version control |
| Credentials | Theo rotation event | 30 phút | Lấy secret đúng version và xác thực client |
| External dependencies | Theo thay đổi | Theo dependency | Kết nối IAM, KMS, DNS, TLS, object store |

Các con số chỉ minh họa. Hệ thống production phải xác định RPO/RTO dựa trên hậu quả mất dữ liệu, chu kỳ ingest, yêu cầu dashboard/alert và thời gian cấp lại credentials.

### 12.3 Lịch bảo vệ không giống nhau cho mọi lớp

- Data lớn và thay đổi liên tục: full backup định kỳ kết hợp incremental hoặc object-store copy theo khả năng của engine.
- Metadata/catalog: backup cùng recovery point với data; bổ sung metadata-only backup khi product hỗ trợ và khi có thay đổi cấu trúc.
- Configuration: lưu sau mỗi thay đổi đã duyệt, có version history và kiểm tra deploy.
- Credentials: lưu trong secret manager có versioning/rotation và cơ chế emergency access.
- KMS/encryption keys: duy trì khả năng giải mã trong suốt retention của backup; nếu mất key thì file backup có thể không còn giá trị.

Không coi retention policy là backup. Retention tự xóa dữ liệu theo thiết kế; nó không cung cấp bản sao phục hồi khi thao tác xóa nhầm hoặc storage hỏng. Replication cũng không thay thế backup độc lập vì dữ liệu lỗi hoặc lệnh xóa có thể lan sang replica.

## 13. Bảo vệ backup và secret

### 13.1 Mã hóa và phân tách quyền

Bảo vệ backup ở cả hai trạng thái:

- **In transit:** TLS hoặc kênh truyền được mã hóa khi copy tới backup destination.
- **At rest:** mã hóa filesystem/object storage hoặc backup archive bằng KMS/key phù hợp.
- **Access control:** chỉ backup service và restore operators có quyền cần thiết.
- **Isolation:** backup destination ở account/project/bucket riêng với production khi có thể.
- **Immutability:** dùng object lock/retention lock hoặc quyền xóa tách biệt nếu yêu cầu chống ransomware.

Không dùng cùng một admin token cho ứng dụng ghi dữ liệu, dashboard đọc dữ liệu và hệ thống backup. Tách identity và quyền để một credential bị lộ không làm lộ toàn bộ lớp tài sản.

### 13.2 Bảo vệ key có thể giải mã backup

Nếu backup được mã hóa bằng KMS hoặc customer-managed key, phải bảo vệ cả key và policy cho phép restore. Giữ key trong cùng storage account duy nhất với backup tạo ra rủi ro mất cả hai trong một sự cố.

Quy trình disaster recovery phải chỉ rõ:

- Key ID/alias và version cần dùng.
- KMS region/account hoặc HSM location.
- Ai có quyền cấp quyền giải mã trong tình huống khẩn cấp.
- Cách khôi phục IAM policy/service identity.
- Kiểm thử decrypt từ môi trường phục hồi.

Không lưu plaintext encryption key cạnh file backup. Giữ reference, version và quy trình truy cập an toàn.

### 13.3 Phân loại backup theo độ nhạy

| Thành phần | Mức nhạy cảm thường gặp | Lý do |
|---|---|---|
| Shard/Parquet data | Cao | Có thể chứa telemetry, event và dữ liệu nghiệp vụ |
| Catalog/metadata | Trung bình đến cao | Lộ cấu trúc hệ thống, namespace, quyền |
| Enterprise v1 metastore | Rất cao | Tài liệu xác nhận có username/password |
| InfluxDB 2.x full backup | Cao | Có thể chứa key-value resources như users/tokens/dashboards |
| Config files | Trung bình đến rất cao | Có thể vô tình chứa endpoint và secret |
| Token/private key/KMS key | Rất cao | Cho phép xác thực, truy cập hoặc giải mã |

Áp dụng retention, audit và access logging theo mức nhạy cảm cao nhất trong backup set. Một backup chứa cả data và metadata không nên được phân quyền như một file log thông thường.
## 14. Restore drill: chứng minh có thể phục hồi đủ bốn lớp

### 14.1 Vì sao phải thử restore?

Job backup báo thành công chỉ chứng minh công cụ đã tạo artifact theo logic của nó. Nó không chứng minh rằng:

- File không bị hỏng và có thể đọc/giải mã.
- Backup chứa đủ data, metadata và recovery point cần thiết.
- Cấu hình đích tương thích với version/edition của backup.
- Credentials còn hiệu lực và có quyền truy cập.
- Client có thể kết nối và query/ingest sau khi khôi phục.

Restore drill phải chạy định kỳ trên môi trường cô lập hoặc target có kiểm soát. Không dùng production làm nơi thử nghiệm full restore.

### 14.2 Quy trình kiểm thử

1. Chọn một backup set đã đánh dấu completed và xác định manifest/checksum.
2. Chuẩn bị máy hoặc cluster phục hồi, storage và network tương đương yêu cầu.
3. Lấy đúng InfluxDB product, edition, version/build và CLI tương thích.
4. Khôi phục configuration, node/cluster identity và object-store access theo đúng hướng dẫn phiên bản.
5. Lấy credentials từ secret manager; xác minh operator/admin identity có quyền thực hiện restore.
6. Restore data và metadata bằng đúng công cụ, đúng thứ tự và đúng loại backup.
7. Chờ job bất đồng bộ hoàn thành nếu product sử dụng async backup/restore.
8. Khởi động hoặc kiểm tra cluster theo quy trình product.
9. Xác minh database/bucket/table, retention, organization, user và catalog.
10. Query các khoảng thời gian đại diện; kiểm tra point count, timestamp mới nhất, min/max và aggregate mẫu.
11. Xác minh Telegraf/Grafana/application kết nối bằng token đã cấp hoặc đã rotate.
12. Chạy một write thử có kiểm soát, query lại và kiểm tra audit/monitoring.
13. Đo thời gian hoàn thành để xác nhận RTO; ghi recovery point để xác nhận RPO.
14. Ghi lỗi, khoảng trống inventory và hành động sửa trước lần kiểm thử tiếp theo.

### 14.3 Ma trận kiểm tra sau restore

| Kiểm tra | Bằng chứng PASS |
|---|---|
| Data | Count theo database/bucket/table và time window khớp kỳ vọng |
| Timestamp | Min/max timestamp và độ chính xác đúng |
| Query | Query mẫu trả đúng kết quả và không thiếu field |
| Metadata | Database/RP, org/bucket, catalog và retention tồn tại |
| Configuration | Node khởi động với đúng storage, network, TLS và resource settings |
| Credentials | Admin/backup identity hoạt động; client token có quyền tối thiểu |
| External dependencies | KMS giải mã được; object store, DNS và TLS kết nối được |
| Application | Telegraf ingest và Grafana/API query hoạt động |
| Monitoring | Health, logs, alerts và backup schedule hoạt động trở lại |

Không chỉ kiểm tra server process đã chạy. Một instance có thể trả health OK nhưng bucket chưa restore, token hết hạn hoặc Telegraf vẫn ghi vào endpoint cũ.

### 14.4 Restore không phải migration

Backup/restore chủ yếu phục hồi trong phạm vi version/product mà tài liệu hỗ trợ. Di chuyển giữa major versions, giữa TSM và InfluxDB 3, hoặc giữa OSS và Cloud/Enterprise có thể cần quy trình migration/export/import riêng.

Không nâng cấp version giữa lúc restore drill rồi kết luận backup gốc không tương thích. Trước tiên khôi phục đúng product/version tương thích, xác minh dữ liệu; sau đó chạy migration như một bài kiểm thử riêng.
## 15. Quy trình vận hành từ backup đến phục hồi

### 15.1 Trước khi backup

- Xác định product, edition, exact version và storage engine.
- Chọn phạm vi data và metadata cần bảo vệ.
- Xác nhận write/flush/persistence state theo engine.
- Kiểm tra backup destination, quota, object-store permissions và encryption key.
- Kiểm tra operator/admin identity và quyền của backup job.
- Ghi manifest, start time, consistency point và backup type.
- Đảm bảo cấu hình/secret reference đã được cập nhật sau thay đổi gần nhất.

### 15.2 Sau khi backup

- Chờ job hoàn tất; với Enterprise 3, kiểm tra status `completed`.
- Xác minh file count, size, manifest và checksum.
- Sao chép backup tới vị trí độc lập theo chính sách retention.
- Ghi nhận backup chain nếu dùng incremental.
- Kiểm tra quyền đọc/giải mã từ tài khoản phục hồi.
- Không xóa backup parent khi incremental còn phụ thuộc.
- Cập nhật ngày restore test và RPO/RTO đo được.

### 15.3 Khi disaster recovery

1. Khôi phục hạ tầng và quyền truy cập secret/KMS cần thiết.
2. Dựng đúng product/version và storage engine tương thích.
3. Khôi phục configuration và kết nối storage/network.
4. Khôi phục metadata/data theo thứ tự được tài liệu product yêu cầu.
5. Xác minh catalog, namespace, data và timestamp.
6. Cấp hoặc rotate credentials cho người vận hành và clients.
7. Kết nối lại Telegraf, Grafana, applications và automation.
8. Kiểm tra monitoring, alerting, backup schedule và audit.
9. Ghi lại recovery point, thời gian phục hồi, dữ liệu thiếu và nguyên nhân.

Thứ tự chi tiết khác nhau theo engine. Ví dụ, InfluxDB 3 Core yêu cầu copy catalog checkpoint/log, WAL, Parquet và snapshots theo thứ tự riêng; InfluxDB 2.x có thể restore time-series data riêng hoặc full key-value metadata; InfluxDB 1.x dùng metadata/shard backup. Luôn theo đúng tài liệu của product/version đích.
## 16. Checklist phân biệt bốn lớp

- [ ] Đã xác định chính xác InfluxDB product, edition, version và storage engine.
- [ ] Đã liệt kê database, bucket, table, measurement và retention cần bảo vệ.
- [ ] Đã xác định data nằm ở shard/TSM, WAL, snapshots, Parquet hay object storage.
- [ ] Đã xác định metadata cần thiết: database/RP, org/bucket, catalog và user resources.
- [ ] Đã kiểm tra backup utility có bao gồm metadata nào.
- [ ] Đã kiểm tra backup có bỏ qua WAL hoặc memory cache không.
- [ ] Đã ghi rõ backup type: full, incremental, metadata-only hay manual object copy.
- [ ] Đã lưu config file, CLI flags, environment names và service manifests.
- [ ] Đã lưu node ID, cluster ID, data directory và object-store settings.
- [ ] Đã lưu TLS certificate, CA chain và private key qua kho secrets phù hợp.
- [ ] Đã lập inventory API tokens, operator/admin tokens và client tokens.
- [ ] Đã ghi secret reference, owner và rotation process thay vì plaintext secret.
- [ ] Đã kiểm tra InfluxDB 2.9+ token hashing và giữ operator token phục hồi riêng.
- [ ] Đã kiểm tra InfluxDB 1 Enterprise metastore backup có chứa username/password.
- [ ] Đã kiểm tra InfluxDB 3 Core object-store copy order và restore order.
- [ ] Đã kiểm tra InfluxDB 3 Enterprise storage engine và node role hỗ trợ backup.
- [ ] Đã xác định RPO/RTO riêng cho data, metadata, config và credentials.
- [ ] Backup được mã hóa khi truyền và khi lưu.
- [ ] Backup destination được tách quyền và tách failure domain khỏi production.
- [ ] KMS/encryption keys có quy trình truy cập khi disaster recovery.
- [ ] Manifest ghi backup ID, scope, consistency point, checksum và version.
- [ ] Job backup đã hoàn tất và artifact có thể đọc/giải mã.
- [ ] Restore drill đã xác minh data, metadata, config, credentials và external dependencies.
- [ ] Telegraf, Grafana và ứng dụng đã được kiểm tra kết nối sau restore.
- [ ] Kết quả RPO/RTO và các lỗi restore drill đã được ghi nhận.
## 17. Kết luận

Sao lưu InfluxDB cần bảo vệ bốn lớp tài sản riêng biệt: data chứa point và timestamp; metadata mô tả database, bucket, catalog và quyền; configuration định nghĩa cách node/cluster kết nối với storage và network; credentials cho phép xác thực, truy cập object store và giải mã backup. Một lệnh backup có thể bao gồm data và metadata nhưng không mặc nhiên chứa file triển khai, secrets, TLS private key hay hạ tầng phụ thuộc.
Cách bảo vệ thay đổi theo thế hệ. InfluxDB 1.x OSS portable backup chứa metadata và shard archives nhưng bỏ qua WAL/cache; InfluxDB 1 Enterprise có metastore riêng và tài liệu xác nhận metastore chứa username/password. InfluxDB 2.x `--full` có thể phục hồi cả key-value metadata như users, tokens và dashboards, nhưng token hashing từ 2.9 yêu cầu giữ operator token riêng. InfluxDB 3 Core cần backup object-store state thủ công theo thứ tự; InfluxDB 3 Enterprise chỉ dùng built-in backup/restore khi cluster đã bật upgraded storage engine.
Hãy duy trì manifest không chứa secret, tách backup khỏi production, bảo vệ key giải mã và thử restore định kỳ. Chỉ khi phục hồi được data, metadata, configuration, credentials và các dependency bên ngoài trong RPO/RTO đã đặt, tổ chức mới có bằng chứng rằng backup thực sự dùng được.
### Tài liệu tham khảo chính thức

- [InfluxDB OSS 1.x — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/).
- [InfluxDB Enterprise 1.x — Back up and restore](https://docs.influxdata.com/enterprise_influxdb/v1/administration/backup-and-restore/).
- [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/).
- [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/).
- [InfluxDB OSS 2.x — Restore CLI reference](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/restore/).
- [InfluxDB 3 Core — Back up and restore data](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/).
- [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Enterprise — Back up and restore data](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/).
- [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/).















