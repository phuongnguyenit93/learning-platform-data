# Đầy đĩa, WAL tăng, compaction chậm và lỗi object storage

> **Chương:** Xử lý sự cố  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Chẩn đoán áp lực dung lượng, WAL backlog, compaction backlog và lỗi lưu trữ ở InfluxDB 1.x/2.x dùng TSM, InfluxDB 3 Core và InfluxDB 3 Enterprise dùng Parquet engine hoặc upgraded storage engine.

## 1. Nhận diện bốn nhóm sự cố

Các cảnh báo đầy đĩa, WAL tăng, compaction chậm và object storage lỗi thường xuất hiện cùng nhau. Chúng có thể là nguyên nhân hoặc hệ quả của nhau, nhưng không đồng nghĩa:

| Triệu chứng | Ý nghĩa | Rủi ro trực tiếp |
| --- | --- | --- |
| Filesystem đầy hoặc gần đầy | Không còn đủ block hoặc inode cho file mới, snapshot, temporary output hay log | Write/flush/compaction thất bại; process có thể không khởi động lại được |
| WAL tăng liên tục | Dữ liệu ghi mới tích lũy nhanh hơn khả năng snapshot/flush hoặc WAL chưa thể được dọn theo quy tắc engine | Tốn dung lượng, cache/replay lớn, tăng độ trễ và nguy cơ backpressure |
| Compaction chậm | Công việc hợp nhất dữ liệu được tạo ra nhanh hơn tốc độ xử lý | Số file nhỏ/backlog tăng, query tốn I/O hơn, dung lượng tạm thời tăng |
| Object storage lỗi | InfluxDB không đọc/ghi/list/delete được object theo yêu cầu | WAL flush, catalog, snapshot, query hoặc compaction có thể bị trì hoãn |

Một chuỗi nguyên nhân thường gặp:

~~~text
Object store chậm hoặc từ chối PUT
          |
          v
WAL flush / snapshot không hoàn tất
          |
          v
WAL và dữ liệu chưa compact tích lũy
          |
          v
Dung lượng hoặc backlog tăng
          |
          v
Write bị chậm, timeout hoặc bị từ chối
~~~

Với InfluxDB 1.x/2.x, WAL nằm trên filesystem cùng cache và TSM. Với InfluxDB 3 dùng remote object store, WAL/catalog/data objects được persist qua object storage. Phải xác định đúng engine và storage backend trước khi kết luận ổ đĩa nào đang đầy.

## 2. Nguyên tắc an toàn khi xử lý

1. Ghi nhận version, edition, storage engine, node, mount/bucket và biểu hiện client trước khi thay đổi.
2. Xác định filesystem/object store thực sự đầy; không giả định log, WAL và data nằm trên cùng volume.
3. Kiểm tra block, inode, quota, dung lượng bucket và giới hạn request của provider.
4. Nếu có thể, giảm tốc độ ingest ở producer hoặc điều chỉnh batch/retry để tránh tạo thêm backlog.
5. Bảo toàn WAL, TSM, Parquet, .pt, catalog và object được catalog tham chiếu.
6. Dùng retention policy, mở rộng volume hoặc công cụ quản trị được hỗ trợ để giải phóng dung lượng.
7. Thay đổi một tham số mỗi lần và quan sát tốc độ backlog trước/sau.

**Không xóa thủ công WAL segment, TSM file, Parquet file, .pt file, snapshot, catalog log hoặc object trong bucket để lấy lại chỗ.** Những file này tham gia vào trạng thái nhất quán của engine. Xóa file đang được catalog hoặc manifest tham chiếu có thể biến sự cố đầy đĩa thành mất dữ liệu hoặc lỗi khởi động.

Không dùng kill -9, xóa WAL hoặc khởi động đồng thời một process khác trên cùng data directory để “làm sạch” backlog. Nếu filesystem đã 100%, ưu tiên bổ sung dung lượng hoặc giải phóng log/temporary files bên ngoài data path theo quy trình quản trị host.

## 3. Xác định storage engine trước khi điều tra

| Phiên bản/engine | WAL và dữ liệu ở đâu? | Cách nhìn backlog |
| --- | --- | --- |
| InfluxDB 1.x OSS | WAL, cache snapshot và TSM trên filesystem; mỗi shard có vùng lưu trữ riêng | Kích thước WAL directory, snapshot/cache và TSM files |
| InfluxDB 2.x OSS | engine/wal, engine/data và state files trên filesystem | /metrics: WAL size, compactions queued/active/failed, shard bytes |
| InfluxDB 3 Core với object-store=file | Object files và catalog dưới --data-dir trên filesystem | Dung lượng filesystem của data-dir, log flush/snapshot và file count |
| InfluxDB 3 Core với S3/GCS/Azure | WAL, catalog và Parquet objects được persist trong remote object storage | Lỗi provider, latency, request failures, WAL/snapshot progress |
| InfluxDB 3 Enterprise Parquet engine | Object storage; cluster cũ chưa upgrade tiếp tục dùng engine Parquet bốn level | Compaction logs, compactor state, object-store latency và node health |
| InfluxDB 3 Enterprise upgraded storage engine | WAL, snapshots, Gen0/run sets và catalog trong object storage | system.pt_ingest_wal, Gen0 file count và compactor metrics/logs |

Enterprise cluster mới mặc định dùng upgraded storage engine từ 3.11. Cluster khởi tạo trên 3.10 hoặc cũ hơn vẫn dùng Parquet engine nếu chưa chạy storage engine upgrade. Nâng binary không tự chuyển engine cũ sang engine mới. Các chỉ báo compaction và tham số tuning của hai engine không thể thay thế cho nhau.

## 4. Chẩn đoán filesystem đầy hoặc sắp đầy

### 4.1. Kiểm tra block, inode và mount

Trên Linux:

~~~bash
df -hT
df -i
findmnt
lsblk -f
~~~

df -h cho biết block đã dùng; df -i cho biết inode. Filesystem còn dung lượng theo GB nhưng hết inode vẫn không tạo được file mới. Kiểm tra riêng từng mount chứa data, WAL, log, temporary directory và Docker volume.

Tìm thư mục lớn mà không đi xuyên sang filesystem khác:

~~~bash
sudo du -xhd1 /var/lib 2>/dev/null | sort -h
sudo du -xhd1 /var/log 2>/dev/null | sort -h
sudo du -xhd1 /srv 2>/dev/null | sort -h
~~~

Thay path bằng mount thực tế. Không chạy du trên object mount hoặc NFS diện rộng trong giờ cao điểm nếu thao tác tạo thêm tải đáng kể.

### 4.2. Kiểm tra file đã xóa nhưng process vẫn mở

Trên Linux, file log đã unlink vẫn chiếm block nếu process còn giữ file descriptor:

~~~bash
sudo lsof +L1
~~~

Nếu tìm thấy file log đã xóa nhưng còn mở, dùng log rotation/reopen hoặc restart graceful đúng service để giải phóng file descriptor. Không giết process đột ngột chỉ để giải phóng chỗ.

### 4.3. Tìm nguyên nhân dung lượng tăng

Các nguyên nhân thường gặp:

- Retention không giới hạn hoặc dài hơn nhu cầu lưu trữ.
- Dữ liệu log/event được giữ ở độ phân giải cao vô thời hạn.
- Ingest rate tăng nhưng volume không được mở rộng.
- Cardinality tăng làm index và metadata lớn hơn.
- Shard/file count tăng do dữ liệu phân tán theo thời gian và tag.
- Compaction bị chậm hoặc lỗi nên file cũ chưa được hợp nhất/thu hồi.
- Snapshot/temporary output cần thêm dung lượng trong lúc compaction.
- WAL tăng vì snapshot/flush chưa thành công.
- Log, core dump, container image hoặc file backup đặt chung filesystem với data.

Không mặc định mọi dung lượng tăng đều do WAL. So sánh tốc độ tăng của data, wal, meta/catalog, log và filesystem theo thời gian để tìm thành phần tăng nhanh nhất.

### 4.4. Cách lấy lại dung lượng an toàn

Thứ tự ưu tiên:

1. Mở rộng filesystem/volume hoặc cấp thêm capacity cho bucket theo kế hoạch.
2. Xóa/rotate log đã hết retention bằng logrotate hoặc cơ chế quản lý log của nền tảng; chỉ thao tác ngoài data directory.
3. Chuyển file backup cũ sang kho backup riêng sau khi xác minh bản sao và retention.
4. Giảm ingest tạm thời để engine bắt kịp.
5. Rà soát retention policy/bucket retention và downsampling để giảm dữ liệu tương lai.
6. Dùng API/CLI được hỗ trợ để xóa dữ liệu đã hết hạn hoặc không còn cần thiết.

Không đặt retention ngắn đột ngột để chữa cháy khi chưa xác định tác động nghiệp vụ. Retention enforcement có thể xóa shard/data theo policy; hãy xác nhận khoảng thời gian được phép giữ trước khi thay đổi.

## 5. WAL tăng trong InfluxDB 1.x và 2.x (TSM)

### 5.1. Cơ chế WAL và cache snapshot

Trong TSM engine, write được append vào WAL và đưa vào cache trong bộ nhớ. Khi cache vượt ngưỡng snapshot, engine ghi cache thành TSM files. Chỉ sau khi snapshot TSM được ghi thành công và được cài vào FileStore, các WAL segment tương ứng mới có thể được dọn.

Vì vậy, WAL tăng kéo dài thường cho thấy một trong các điều kiện:

- Cache snapshot không chạy hoặc không hoàn tất.
- TSM compaction/snapshot bị lỗi I/O, thiếu dung lượng hoặc thiếu quyền.
- Disk latency quá cao khiến snapshot chậm hơn tốc độ ghi.
- Ingest rate duy trì cao hơn khả năng persist.
- Cache đạt giới hạn và bắt đầu áp backpressure lên write.

Khi cache đạt cache-max-memory-size, InfluxDB 1.x có thể từ chối write mới để tránh cache tiếp tục tăng. Tăng giới hạn cache không sửa được filesystem đầy hoặc snapshot lỗi; nó chỉ có thể trì hoãn thời điểm backpressure và tăng nhu cầu RAM.

### 5.2. Kiểm tra WAL và cache trên filesystem

Kiểm tra data/WAL path trong cấu hình thực tế. Với package Linux, thường nằm dưới /var/lib/influxdb/ ở v1 và /var/lib/influxdb/engine/ ở v2; đường dẫn có thể thay đổi theo cấu hình và image.

~~~bash
sudo du -sh /var/lib/influxdb/wal
sudo find /var/lib/influxdb/wal -type f | wc -l

# InfluxDB 2.x example
sudo du -sh /var/lib/influxdb/engine/wal
sudo find /var/lib/influxdb/engine/wal -type f | wc -l
~~~

Không dùng các ví dụ path nếu server đã cấu hình wal-dir/engine-path khác. Xem log cùng thời điểm để tìm snapshot, compaction, no space left on device, input/output error, permission hoặc timeout.

### 5.3. Metrics InfluxDB 1.x

InfluxDB 1.x có database _internal và các measurement theo dõi engine. tsm1_cache cung cấp thông tin cache, snapshot và WAL compaction; tsm1_engine cung cấp số liệu compaction và lỗi engine.

Ví dụ xem các measurement gần đây:

~~~sql
SHOW MEASUREMENTS ON "_internal" WITH MEASUREMENT =~ /tsm1_/
~~~

Các field thường dùng trong monitor.tsm1_cache gồm cachedBytes, diskBytes, cacheAgeMs, snapshotCount, WALCompactionTimeMs, writeDropped và writeErr. Tên field/measurement phải được xác nhận trên version đang chạy.

~~~sql
SELECT
  max(cacheAgeMs) / 1000 AS cache_age_seconds,
  max(cachedBytes) AS cached_bytes,
  max(diskBytes) AS snapshot_disk_bytes,
  max(snapshotCount) AS active_snapshots,
  max(writeDropped) AS writes_dropped,
  max(writeErr) AS write_errors
FROM "_internal"."monitor"."tsm1_cache"
WHERE time > now() - 15m
GROUP BY time(1m)
~~~

Nếu cacheAgeMs tăng, snapshot gần nhất ngày càng cũ hoặc snapshotCount tăng dai dẳng, đối chiếu log và disk I/O. Một snapshot đang chạy trong thời gian ngắn có thể bình thường; xu hướng tăng liên tục mới đáng lo.

### 5.4. Metrics InfluxDB 2.x

InfluxDB 2.x OSS cung cấp Prometheus metrics tại:

~~~bash
curl -sS http://127.0.0.1:8086/metrics \
  | grep -E 'storage_wal_size|storage_compactions_(queued|active|failed)|storage_tsm_files_disk_bytes|storage_cache_inuse_bytes'
~~~

| Metric | Ý nghĩa | Cách đọc |
| --- | --- | --- |
| storage_wal_size | Dung lượng WAL theo shard | Tăng kéo dài là dấu hiệu cần điều tra snapshot/persistence |
| storage_compactions_queued | Compaction đang chờ theo level | Queue tăng dai dẳng cho thấy engine không bắt kịp |
| storage_compactions_active | Compaction đang chạy | Bằng 0 trong khoảng ngắn không phải lỗi; kết hợp queue và log |
| storage_compactions_failed | Số compaction thất bại | Theo dõi delta, không chỉ giá trị tổng |
| storage_tsm_files_disk_bytes | Bytes TSM trên disk theo shard | Giúp xác định shard chiếm dung lượng |
| storage_cache_inuse_bytes | Bộ nhớ cache đang dùng | Tăng sát giới hạn có thể dẫn tới write pressure |

Metric counter như storage_compactions_failed cần xem tốc độ tăng qua rate()/increase() trong Prometheus, không cảnh báo chỉ vì giá trị tổng khác 0 từ trước.

## 6. Compaction chậm trong TSM 1.x/2.x

### 6.1. Dấu hiệu và nguyên nhân

- storage_compactions_queued tăng liên tục trong khi storage_compactions_active thấp hoặc không thay đổi.
- storage_compactions_failed tăng.
- TSM file count tăng nhanh, disk I/O utilization cao và write latency tăng.
- WAL/cache snapshot cũ hơn bình thường.

Nguyên nhân có thể là disk chậm, filesystem gần đầy, compaction throughput bị giới hạn, CPU thiếu, nhiều write đồng thời, shard/file count lớn hoặc workload ghi vượt năng lực phần cứng.

### 6.2. Kiểm tra tài nguyên host

~~~bash
iostat -xz 1
vmstat 1
free -h
top
~~~

Theo dõi %util, await, queue depth, CPU iowait, memory và swap. Nếu ổ đĩa gần bão hòa, tăng concurrency có thể làm write/query tệ hơn thay vì nhanh hơn.

### 6.3. Điều chỉnh compaction throughput InfluxDB 2.x

InfluxDB 2.x có storage-compact-throughput và storage-compact-throughput-burst. Trong 2.10 trở lên, burst limit độc lập với sustained limit; ở bản cũ hơn, burst cũng ảnh hưởng sustained throughput.

Giá trị mặc định của storage-compact-throughput-burst là 50,331,648 bytes/second (xấp xỉ 48 MiB/s). Nếu máy và storage đã được nâng cấp, có thể tăng từng bước sau khi đo I/O headroom. Ví dụ cấu hình:

~~~toml
[storage]
  # Example only: 96 MiB/s burst limit
  storage-compact-throughput-burst = 100663296
~~~

Không sao chép giá trị này vào mọi hệ thống. Nếu tăng quá cao, compaction cạnh tranh I/O với write và query; nếu đặt quá thấp, queue tăng. Đánh giá bằng compactions_queued, compactions_active, disk utilization và latency trước/sau.

### 6.4. Giảm áp lực dữ liệu

- Dùng retention hữu hạn cho log/event có vòng đời rõ ràng.
- Downsample dữ liệu cũ trước khi hết hạn nếu cần giữ xu hướng dài hạn.
- Tránh tag cardinality tăng không kiểm soát, đặc biệt ID ngẫu nhiên hoặc giá trị thay đổi theo từng event.
- Gửi write theo batch hợp lý, tránh hàng triệu request rất nhỏ.
- Chọn volume có IOPS/throughput phù hợp và chừa headroom cho snapshot/compaction.

Không xóa TSM files thủ công để giảm queue. Hãy để engine hoàn tất compaction và retention theo cơ chế của nó.

## 7. WAL và snapshot trong InfluxDB 3 Core

### 7.1. WAL của Core khác WAL TSM

InfluxDB 3 Core ghi dữ liệu qua write buffer, sau đó flush WAL lên object store. Mặc định WAL flush mỗi giây; khi no_sync=false (mặc định), server chỉ acknowledge write sau khi WAL persistence hoàn tất. Sau đó dữ liệu có thể được snapshot và persist thành Parquet theo chu kỳ engine.

Điều này có nghĩa:

- Với object-store=file, dung lượng data directory trên local filesystem có thể là nguyên nhân trực tiếp của lỗi WAL/snapshot.
- Với S3/GCS/Azure, kiểm tra object store, network, credential và quota; filesystem host không phải nơi chứa toàn bộ Parquet data.
- WAL objects được giữ lại theo chính sách snapshot/WAL retention; không xóa object chỉ vì tên có vẻ cũ.
- Nếu object storage không đáp ứng request, flush chậm có thể làm WAL/buffer backlog và write latency tăng.

### 7.2. Các cấu hình WAL cần biết

| Tùy chọn | Mặc định/ý nghĩa | Lưu ý |
| --- | --- | --- |
| --wal-flush-interval | 1s; khoảng flush buffer vào WAL | Giảm interval tăng tần suất I/O; tăng interval có thể giảm số lần flush nhưng làm write chờ lâu hơn |
| --wal-files-per-snapshot | 600; số WAL files thử gom vào một snapshot | Tên trước 3.11 là --wal-snapshot-size |
| --wal-max-buffered-writes | 100000; giới hạn write requests chờ WAL flush | Được enforce trong 3.12+; chạm ngưỡng sẽ trả HTTP 429 |
| --snapshotted-wal-files-to-keep | 300; số WAL files đã snapshot được giữ trong object store | WAL đã flush không bị xóa ngay; giữ theo snapshot retention |
| --force-snapshot-max-age | 1h; giới hạn tuổi dữ liệu WAL chưa được snapshot | Giúp tránh dữ liệu ít write nằm lâu trong WAL |

Trong 3.12+, nếu buffer đạt --wal-max-buffered-writes, write mới có thể nhận 429 Too Many Requests với thông báo wal buffer is full; writes are temporarily rejected, retry shortly. Đây là backpressure có chủ đích; kiểm tra flush và object store trước khi tăng buffer cap.

### 7.3. Chẩn đoán WAL backlog

1. Xác nhận Core version và object store type.
2. Nếu dùng file, kiểm tra df -h, df -i, du trên --data-dir.
3. Nếu dùng remote store, kiểm tra object-store latency, errors, quota, permissions và network.
4. Đọc server log để phân biệt flush failure, snapshot failure, permission error và throttling.
5. Theo dõi write latency và tỷ lệ HTTP 429/5xx.
6. Kiểm tra --wal-flush-interval, --wal-files-per-snapshot và --wal-max-buffered-writes đang dùng đúng tên theo version.

Không tăng --wal-max-buffered-writes để che lỗi storage kéo dài. Điều đó có thể làm backlog lớn hơn, tốn RAM và kéo dài recovery.

## 8. WAL và compaction trong InfluxDB 3 Enterprise

### 8.1. Phân biệt Parquet engine và upgraded storage engine

Enterprise Parquet engine (cluster cũ chưa upgrade) tổ chức compaction theo bốn level L1-L4; dữ liệu đi từ WAL/snapshot vào Parquet files và compactor hợp nhất file theo thời gian. Upgraded storage engine (mặc định cho cluster mới từ 3.11) có WAL, snapshots, Gen0 và run sets; compaction mặc định theo layout hai level time-disjoint.

Không dùng số lượng TSM file hoặc metric TSM để đánh giá backlog Enterprise. Cũng không coi L1 run sets có khoảng thời gian chồng lấn tạm thời dưới tải trong upgraded engine là corruption; đây có thể là trạng thái query-safe trong khi compactor đang reconcile.

### 8.2. High WAL file count trong upgraded engine

Tài liệu Enterprise dùng system.pt_ingest_wal để quan sát các WAL files tích lũy. Số lượng WAL tăng có thể do:

- Merge operations không theo kịp write rate.
- Flush concurrency không đủ.
- Object storage latency cao hoặc request thất bại.

Các ngưỡng giám sát khởi đầu trong tài liệu performance tuning cho upgraded engine:

| Chỉ báo | Tốt | Cảnh báo |
| --- | ---: | ---: |
| WAL file count | Dưới 50 | Trên 100 |
| Gen0 file count | Dưới 100 | Trên 200 |

Đây là ngưỡng tham khảo, không phải giới hạn cứng hoặc bảo đảm cho mọi cluster. Xem xu hướng, ingest rate, kích thước file, compactor capacity và object-store latency.

### 8.3. Kiểm tra WAL flush và tuning

Các tùy chọn upgraded engine hiện hành:

~~~bash
influxdb3 serve \
  --wal-flush-concurrency=8 \
  --wal-flush-interval=5s \
  --wal-buffer-size=30MB
~~~

Đây là ví dụ tuning cần benchmark, không phải cấu hình mặc định nên áp dụng ngay. Tăng concurrency có thể giúp flush song song nhưng cũng làm tăng request tới object store. Interval/buffer lớn tạo file lớn hơn và ít file hơn nhưng tăng memory usage và có thể tăng thời gian chờ xác nhận write. Thử từng thay đổi và theo dõi WAL count, write latency, memory, object-store throttling.

### 8.4. Compaction chậm và Gen0 tăng

Trong upgraded engine, Gen0 file count tăng liên tục là dấu hiệu compaction chưa theo kịp. Các nguyên nhân thường gặp:

- --compactor-input-size-budget quá thấp so với write volume.
- Ingest rate vượt khả năng merge.
- Snapshot size quá lớn tạo Gen0 files quá lớn hoặc khó xử lý.
- Compactor thiếu memory/CPU/I/O hoặc object-store latency cao.

Các hướng xử lý được tài liệu Enterprise gợi ý:

~~~bash
influxdb3 serve \
  --compactor-input-size-budget=12GB \
  --snapshot-size=125MB
~~~

Trong deployment phân tán, có thể bổ sung dedicated compactor node bằng --mode=compact nếu topology và license phù hợp. Chỉ tăng budget khi host còn memory headroom; compaction budget là giới hạn input của các job đang hoạt động, không phải dung lượng ổ đĩa cần cấp.

### 8.5. Legacy Parquet engine

Với cluster Enterprise Parquet engine chưa upgrade:

- Kiểm tra compactor node, compaction logs và object-store errors.
- Kiểm tra file backlog theo table/time window và các cycle không hoàn tất.
- Xác nhận compactor node còn chạy, có quyền đọc/ghi object store và có tài nguyên phù hợp.
- Không áp dụng system.pt_ingest_wal/Gen0 thresholds của upgraded engine cho cluster legacy.

Với các bản Enterprise mới, compaction logs có thể ghi cycle duration, số plans planned/succeeded/failed và số file input/output. Nếu backlog không tăng mà table đã ngừng nhận write, đó có thể là backlog ổn định; ưu tiên tốc độ tăng backlog và tuổi công việc thay vì chỉ đếm file.

## 9. Lỗi object storage trong InfluxDB 3

### 9.1. Phân biệt local file store và remote object store

InfluxDB 3 hỗ trợ local filesystem (file), S3/S3-compatible như MinIO, Google Cloud Storage và Azure Blob Storage. memory/memory-throttled không persist dữ liệu qua shutdown và chỉ dành cho test/development.

Với file, kiểm tra filesystem chứa --data-dir. Với remote store, điều tra provider/network/API. Không nhầm cache local với nơi chứa dữ liệu nguồn.

### 9.2. Ma trận lỗi thường gặp

| Dấu hiệu/log | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| AccessDenied, HTTP 403 | IAM/service account thiếu quyền hoặc policy deny | Quyền đọc/ghi/list/delete object, bucket policy, credential process đang dùng |
| NoSuchBucket, HTTP 404 | Sai bucket/container, region, endpoint hoặc prefix | Bucket name, region, endpoint và cấu hình path |
| HTTP 429, SlowDown, throttling | Request rate/concurrency vượt giới hạn provider | Provider metrics/quota, retry rate, concurrency và connection pool |
| HTTP 500/502/503/504 | Provider/service/network tạm thời lỗi hoặc timeout | Provider status, DNS, route, proxy, latency và request timeout |
| TLS handshake/certificate error | CA, certificate, hostname hoặc clock không đúng | Trust chain, endpoint hostname, SNI, CA config và NTP |
| Signature mismatch | Credential, region, endpoint hoặc request signing sai | Secret/access key, region, endpoint, clock và proxy |
| Object PUT thành công nhưng GET/LIST không thấy ngay | Backend không đáp ứng consistency semantics cần thiết | Strong read-after-write, strong list-after-write và conditional PUT |
| Catalog/node state bất thường sau object errors | Catalog writes không nhất quán hoặc object bị xóa/mất | Bảo toàn bucket, kiểm tra catalog và object references, dùng quy trình recovery |

### 9.3. Yêu cầu consistency của object store

InfluxDB 3 dùng object store làm nguồn sự thật cho catalog state. Backend cần hỗ trợ:

- **Strong read-after-write:** GET ngay sau PUT thành công phải đọc được object vừa tạo.
- **Strong list-after-write:** LIST ngay sau PUT phải nhìn thấy key mới.
- **Conditional PUT:** các lần tạo cùng key phải được serialize; một request thành công, request cạnh tranh nhận AlreadyExists.

Backend không đáp ứng các semantics này có thể gây catalog split-brain, stale reads khi node startup và node-state warnings. Không dùng một object store S3-compatible chỉ vì API tương thích; xác minh semantics và cấu hình deployment thực tế.

### 9.4. Kiểm tra credential, quota và kết nối

Đối với S3/S3-compatible:

- Xác nhận bucket, region, endpoint và access role/key.
- Kiểm tra policy cho các thao tác InfluxDB cần dùng; quyền chỉ đọc không đủ cho ingest/compaction.
- Kiểm tra quota, request rate, object count và provider throttling.
- Kiểm tra proxy/firewall/DNS từ chính host/container InfluxDB.

Đối với GCS/Azure, kiểm tra service account/storage account, credential mount, container/bucket, endpoint và quyền tương ứng. Không dán secret vào terminal transcript, log hoặc báo cáo incident.

### 9.5. Retry và connection limit

InfluxDB 3 Enterprise có các tùy chọn object-store như --object-store-connection-limit, --object-store-request-timeout, --object-store-max-retries và --object-store-retry-timeout. Chúng kiểm soát concurrency, timeout và retry; không thay thế việc sửa IAM, bucket policy, DNS hoặc provider outage.

Nếu provider đang throttling, tăng retry/concurrency không giới hạn có thể làm tình trạng xấu hơn. Kiểm tra lỗi theo thời gian, latency, retry count và quota; điều chỉnh một tham số ở mức có kiểm soát và phối hợp với giới hạn của provider.

## 10. Cây quyết định xử lý nhanh

~~~text
Disk usage hoặc WAL tăng?
        |
        +-- Filesystem 100% / inode 100%?
        |       |
        |       +-- Có --> Xác định mount, tìm file lớn/log/deleted-open,
        |       |          mở rộng volume hoặc dọn ngoài data path an toàn.
        |       |
        |       +-- Không --> Kiểm tra WAL/compaction backlog và object store.
        |
        +-- InfluxDB 1.x/2.x TSM?
        |       |
        |       +-- WAL tăng + cache snapshot cũ --> xem tsm1_cache,
        |       |   storage_wal_size, compaction queue/failures, disk I/O.
        |       |
        |       +-- Queue compaction tăng --> kiểm tra disk/CPU/throughput,
        |           tăng throughput có kiểm soát nếu còn I/O headroom.
        |
        +-- InfluxDB 3?
                |
                +-- object-store=file --> kiểm tra data-dir filesystem.
                |
                +-- remote store --> kiểm tra PUT/GET/LIST, IAM, quota,
                |   latency, throttling, TLS và consistency.
                |
                +-- Enterprise upgraded engine --> xem pt_ingest_wal,
                    Gen0 count, compactor health và WAL flush concurrency.
~~~

## 11. Quy trình incident có kiểm soát

1. **Ghi nhận trạng thái:** edition/version, storage engine, node mode, object-store type, data/WAL path hoặc bucket, thời điểm bắt đầu và write rate.
2. **Xác định phạm vi đầy:** đo block/inode ở từng mount; kiểm tra quota và provider capacity.
3. **Xác định backlog:** TSM xem WAL directory, cache snapshot age, queued/active/failed compactions; Core xem WAL flush/snapshot logs và object-store errors; Enterprise upgraded xem system.pt_ingest_wal, Gen0 và compactor metrics; Enterprise Parquet xem compactor cycle/backlog của engine legacy.
4. **Giảm tải nếu cần:** giảm Telegraf polling rate, batch rate hoặc tạm pause producer; dùng retry với exponential backoff và jitter.
5. **Sửa storage bottleneck:** mở rộng disk/bucket, xử lý quota/credential/network/provider, khôi phục compactor/flush hoặc điều chỉnh throughput/concurrency.
6. **Chờ backlog giảm:** theo dõi WAL file count/bytes, compaction queue, Gen0 count, disk free và write latency.
7. **Xác minh dữ liệu:** kiểm tra write mới thành công, query được time range gần nhất và dữ liệu cũ vẫn đọc được.
8. **Lưu post-incident:** ghi nguyên nhân gốc, khoảng thời gian ingest bị ảnh hưởng, dữ liệu có thể thiếu, thay đổi cấu hình và thời gian backlog về baseline.

## 12. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Ưu tiên kiểm tra | Hành động an toàn |
| --- | --- | --- |
| no space left on device khi write | Mount chứa WAL/data, inode, quota | Bổ sung dung lượng hoặc dọn log ngoài data path; sau đó kiểm tra WAL/compaction |
| WAL directory tăng, TSM compaction queue cao | Cache snapshot, failed compaction, disk I/O | Sửa disk/permission, giảm ingest tạm thời, điều chỉnh throughput sau benchmark |
| storage_compactions_failed tăng | Log error của shard/level, filesystem, permission | Sửa nguyên nhân I/O; không xóa TSM file |
| Core trả 429 wal buffer is full | WAL flush và object-store latency | Khôi phục object store/flush throughput; retry client có backoff |
| Enterprise system.pt_ingest_wal tăng | Flush concurrency, merge rate, object-store latency | Đo tải, tuning flush concurrency/interval/buffer có kiểm soát |
| Gen0 count tăng liên tục | Compaction budget, snapshot size, compactor capacity | Tuning budget/snapshot size, bổ sung compactor nếu kiến trúc cho phép |
| S3/MinIO trả 403 | IAM, bucket policy, secret rotation | Sửa đúng permission/credential, không cấp quyền admin rộng hơn cần thiết |
| S3 trả 429/503 | Quota/throttling/provider status | Giảm concurrency hoặc write burst, kiểm tra provider và retry policy |
| Startup/query báo missing object | Object bị xóa, sai prefix/region hoặc consistency | Dừng cleanup, giữ bucket và catalog, dùng integrity/restore procedure |
| Disk trống nhưng write vẫn lỗi | Inode, read-only mount, permission, quota, I/O error | Kiểm tra df -i, mount flags, ACL, kernel log và filesystem health |

## 13. Những thao tác không được dùng để chữa cháy

- Không rm WAL segment để giảm dung lượng.
- Không xóa TSM/Parquet/.pt object theo tuổi file hoặc tên file.
- Không xóa catalog, checkpoint, snapshot manifest hay compactor metadata.
- Không tắt compaction dài hạn chỉ để write tạm thời dễ hơn mà không có kế hoạch capacity.
- Không tăng WAL buffer/cache/budget vô hạn để che bottleneck I/O.
- Không đổi bucket/prefix/region hoặc node identity giữa incident nếu chưa có migration/recovery plan.
- Không chạy cleanup/orphan deletion khi chưa xác minh object references và backup.
- Không restart đồng thời toàn bộ cluster để reset backlog.

Nếu nghi có object bị mất hoặc hỏng, giữ nguyên phần còn lại của object store và log. Dùng công cụ kiểm tra reference/backup-restore của đúng edition/engine, hoặc chuyển incident cho người phụ trách storage trước khi chạy cleanup.

## 14. Bài lab: mô phỏng WAL backlog và object-store failure

Lab dùng môi trường thử nghiệm. Không làm đầy filesystem production, không xóa WAL/object thật và không thay đổi bucket đang phục vụ người dùng.

### Bước 1 — Xác định engine

Ghi version, edition, storage engine, WAL path hoặc object-store provider. Nếu dùng InfluxDB 3 Enterprise, xác định Parquet engine hay upgraded storage engine.

### Bước 2 — Thu thập baseline

Ghi disk usage, inode, WAL bytes/file count, compaction queued/active/failed hoặc WAL/Gen0 count tương ứng engine. Ghi ingest rate và disk/object-store latency.

### Bước 3 — Mô phỏng TSM pressure

Trong lab v1/v2, tăng write rate có kiểm soát hoặc dùng volume nhỏ riêng. Theo dõi WAL/cache/compaction metrics và log. Không cố làm filesystem về 100%; dừng thử nghiệm trước ngưỡng an toàn.

### Bước 4 — Mô phỏng object-store failure

Trong bucket/MinIO lab riêng, dùng credential test thiếu quyền hoặc endpoint test tạm thời không truy cập được. Quan sát log và WAL flush/write latency. Khôi phục credential/endpoint sau thử nghiệm.

### Bước 5 — Kiểm tra recovery

Khôi phục kết nối/quyền, giảm ingest rate và theo dõi backlog giảm. Xác minh query dữ liệu cũ và write mới.

### Bước 6 — Thử tuning có kiểm soát

Thay một tham số flush concurrency, interval hoặc compaction budget trong môi trường test. Ghi lại trước/sau: WAL count, Gen0 count, write latency, memory, CPU và object-store requests.

### Bước 7 — Báo cáo

Nêu rõ symptom, engine, metric/log bằng chứng, root cause, thay đổi, thời gian backlog hồi phục và điều kiện dừng thử nghiệm.

## 15. Checklist production

- [ ] Đã xác định chính xác version, edition và storage engine.
- [ ] Đã phân biệt data/WAL/meta mount với remote object storage.
- [ ] Đã kiểm tra block, inode, quota, mount flags và disk I/O.
- [ ] Đã kiểm tra tốc độ tăng data, WAL, log và file count theo thời gian.
- [ ] Với TSM, đã theo dõi cache snapshot age, WAL size và compaction queue/failures.
- [ ] Với InfluxDB 2.x, đã scrape storage_wal_size, storage_compactions_queued, storage_compactions_active, storage_compactions_failed và shard bytes.
- [ ] Với Core, đã xác định file object store hay remote object store và theo dõi WAL flush/snapshot errors.
- [ ] Với Enterprise upgraded engine, đã theo dõi system.pt_ingest_wal, Gen0 count và compactor health.
- [ ] Với Enterprise Parquet engine, đã kiểm tra compactor cycle/backlog đúng engine legacy.
- [ ] Đã kiểm tra IAM/service account, bucket/container, region, endpoint, quota, TLS và provider status.
- [ ] Object store đáp ứng strong read-after-write, strong list-after-write và conditional PUT.
- [ ] Đã giảm ingest hoặc áp dụng client backoff khi cần.
- [ ] Không xóa thủ công WAL, TSM, Parquet, .pt, catalog hoặc object được tham chiếu.
- [ ] Retention/downsampling được thay đổi theo yêu cầu nghiệp vụ và có kiểm tra tác động.
- [ ] Mọi tuning được thay từng tham số và benchmark với tải đại diện.
- [ ] Backlog đã giảm về baseline; write/query và dữ liệu cũ đã được xác minh.
- [ ] Có backup độc lập và runbook phục hồi phù hợp edition/engine.

## 16. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 1 OSS — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL, cache, snapshot, TSM files và compactor.
2. [InfluxDB 1 OSS — Internal monitoring measurements](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/): tsm1_cache, tsm1_engine và write/compaction statistics.
3. [InfluxDB 2 OSS — Metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/): WAL size, cache, TSM file bytes và compaction queue/active/failed.
4. [InfluxDB 2 OSS — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): compaction throughput và burst limits.
5. [InfluxDB 3 Core — Durability internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/): write buffer, WAL persistence, snapshot và Parquet storage.
6. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): WAL flush, snapshot, WAL retention và buffered write limit.
7. [InfluxDB 3 Core — Object storage requirements](https://docs.influxdata.com/influxdb3/core/object-storage/): provider semantics và consistency requirements.
8. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): WAL/Gen0 thresholds, slow compaction và tuning.
9. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/): WAL flush, snapshots, compactor budget và object-store options.
10. [InfluxDB 3 Enterprise — Backup and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): backup/restore đúng engine khi cần phục hồi object state.

**Ghi nhớ:** TSM 1.x/2.x dọn WAL sau khi snapshot thành TSM thành công; InfluxDB 3 persist WAL/catalog/data qua object store và cần được chẩn đoán theo backend; Enterprise upgraded engine dùng WAL/Gen0/compactor backlog riêng. Khi disk đầy hoặc object storage lỗi, bảo toàn file và object, sửa bottleneck gốc, rồi chờ backlog giảm trước khi đưa ingest trở lại bình thường.
