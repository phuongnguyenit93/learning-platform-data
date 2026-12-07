# Theo dõi WAL, cache, compaction và dung lượng đĩa trong TSM

> **Chương:** Giám sát vận hành  
> **Phạm vi:** Theo dõi sức khỏe storage engine TSM của InfluxDB 1.x và 2.x qua WAL, cache, snapshot, TSM file compaction và dung lượng filesystem. Bài tập trung vào cách đọc đúng metric, phát hiện backlog trước khi write bị từ chối và xây dựng giám sát bên ngoài để database không phải tự giám sát chính nó.
>
> **Kết quả cần đạt:** Mô tả được đường đi của write từ WAL/cache đến TSM; phân biệt cache snapshot với level compaction; truy vấn các measurement TSM trong _internal của v1; đọc Prometheus storage metrics của v2; theo dõi riêng data directory và WAL directory; dùng influx_inspect report-disk để phân tích dung lượng; và thiết kế cảnh báo dựa trên xu hướng thay vì một giá trị đơn lẻ.

## 1. Xác định đúng phạm vi TSM

TSM (Time-Structured Merge Tree) là storage engine của InfluxDB 1.x và InfluxDB 2.x. Dữ liệu được ghi vào WAL và cache trước, sau đó được snapshot thành TSM files. Các TSM files tiếp tục được compaction thành những file tối ưu hơn cho truy vấn.

Bài này áp dụng cho:
- InfluxDB OSS 1.x và Enterprise 1.x dùng TSM.
- InfluxDB OSS 2.x dùng TSM.
- Các triển khai self-hosted có quyền đọc metrics endpoint và filesystem.

Không áp dụng nguyên các metric TSM cho InfluxDB 3. InfluxDB 3 Core dùng Parquet storage engine; Enterprise còn có storage engine nâng cấp riêng. Nếu server đã là InfluxDB 3, cần dùng tài liệu storage engine và telemetry của đúng sản phẩm.

### 1.1. Bề mặt giám sát khác nhau giữa v1 và v2

| Phiên bản | Nguồn metric storage | Cách thu thập phù hợp |
| --- | --- | --- |
| InfluxDB 1.x | _internal, /debug/vars, SHOW STATS | Telegraf inputs.influxdb đọc /debug/vars; có thể truy vấn _internal khi cần điều tra |
| InfluxDB 2.x | /metrics định dạng Prometheus | Prometheus scrape hoặc Telegraf inputs.prometheus |
| InfluxDB 3.x | Storage telemetry riêng, không phải TSM metrics | Không dùng các truy vấn tsm1_* trong bài này |

Không nhầm endpoint:
- InfluxDB 1.x dùng /debug/vars để lấy các thống kê TSM được xuất qua expvar.
- InfluxDB 1.x cũng có /metrics cho Go runtime metrics; không coi endpoint này là nguồn đầy đủ của các measurement TSM trong /debug/vars.
- InfluxDB 2.x cung cấp /metrics với các metric storage Prometheus như storage_wal_size và storage_compactions_active.
- InfluxDB 2.x không dùng database _internal như cơ chế lưu internal metrics mặc định của v1.

### 1.2. Vì sao cần giám sát từ bên ngoài?

Một database không nên là nơi duy nhất lưu bằng chứng về việc chính nó đang hoạt động tốt. Nếu server dừng, filesystem đầy hoặc WAL không ghi được, dashboard lưu trên cùng instance cũng có thể biến mất.

~~~text
InfluxDB node (v1 / v2)        Host OS
       |                         |
       | /debug/vars or /metrics | disk, inode, CPU, memory, I/O
       +------------+------------+
                    |
                    v
            Telegraf / Prometheus
                    |
                    v
       External monitoring backend
                    |
                    v
        Dashboard + alerting + on-call
~~~

Giữ dữ liệu giám sát ở một hệ thống độc lập hoặc ít nhất ở một failure domain khác. Với v1, InfluxData khuyến nghị dùng Telegraf đọc /debug/vars để tránh overhead lưu toàn bộ internal metrics trong chính database production.

---

## 2. Hiểu write path: WAL, cache, snapshot và TSM

Bốn thành phần này liên kết với nhau nhưng đại diện cho các trạng thái khác nhau của dữ liệu.

~~~text
HTTP write request
       |
       v
Parse / validate Line Protocol
       |
       v
Append WAL segment + fsync
       |
       +------------------------------+
       |                              |
       v                              v
In-memory cache                 Durable WAL on disk
       |                              |
       +---------------+--------------+
                       |
                       v
               Cache snapshot
                       |
                       v
                  TSM Level 1
                       |
                       v
              Level 1 -> Level 2
                       |
                       v
              Level 2 -> Level 3
                       |
                       v
              Level 3 -> Level 4
                       |
                       v
          Full / index optimization compaction
~~~

### 2.1. WAL (Write-Ahead Log)

WAL là vùng ghi tuần tự giúp bảo vệ dữ liệu khi process hoặc máy chủ gặp sự cố.

Đường đi cơ bản:
1. InfluxDB nhận và kiểm tra write request.
2. Dữ liệu được append vào WAL segment.
3. Dữ liệu được fsync xuống disk.
4. Cache trong RAM được cập nhật.
5. Server trả kết quả thành công khi write đã được ghi bền vững theo quy trình của engine.

Trong InfluxDB 1.x, WAL được tổ chức thành các segment tuần tự; tài liệu storage engine mô tả segment 10 MB sẽ đóng và chuyển sang segment mới. Không dùng kích thước segment này làm ngưỡng cảnh báo cho tổng WAL: tổng dung lượng còn phụ thuộc số shard, tốc độ ingest và tiến độ snapshot.

WAL tăng trong thời gian ngắn là bình thường. WAL tăng liên tục trong khi cache không snapshot hoặc TSM files không được tạo là dấu hiệu cần điều tra.

### 2.2. Cache trong RAM

Cache là bản sao dữ liệu mới ghi, chưa được snapshot hoàn toàn thành TSM files. Cache giúp query đọc được dữ liệu mới mà không cần chờ compaction hoàn tất.

Điểm cần theo dõi:
- Dung lượng cache hiện tại.
- Tốc độ dữ liệu đi vào cache.
- Tốc độ cache được snapshot và giải phóng.
- Số snapshot đang hoạt động.
- Write errors hoặc writes dropped.
- Thời gian kể từ snapshot gần nhất.

Cache có giới hạn. Nếu cache đạt cache-max-memory-size mà snapshot không giải phóng kịp, engine có thể từ chối write mới để bảo vệ bộ nhớ.

### 2.3. Cache snapshot không phải level compaction

Snapshot chuyển dữ liệu từ cache/WAL sang TSM file đầu tiên. Khi snapshot được ghi thành công và file được cài đặt, WAL segment tương ứng có thể được giải phóng.

Level compaction xử lý các TSM files đã tồn tại:
- Level 1 compaction hợp nhất các file nhỏ.
- Các level tiếp theo hợp nhất dữ liệu thành file lớn hơn và tối ưu hơn.
- Full compaction và index optimization có thể chạy khi shard đủ điều kiện hoặc đã ngừng ghi một thời gian.

Do đó, hai tình huống cần chẩn đoán khác nhau:

| Triệu chứng | Khu vực cần kiểm tra trước |
| --- | --- |
| WAL tăng, cache tăng, snapshot không tiến triển | WAL/cache snapshot path |
| WAL ổn định nhưng số TSM file và compaction queue tăng | Level compaction |
| TSM file count tăng nhưng queue không tăng và shard vẫn đang ingest | Có thể là hoạt động bình thường; cần xem xu hướng và file size |
| Disk gần đầy, compaction lỗi | Filesystem capacity, temp space và compaction throughput |
| Write bị từ chối vì cache maximum memory size | Cache per-shard limit, snapshot throughput và tốc độ ingest |

### 2.4. TSM file store

TSM files là định dạng lưu trữ đọc tối ưu, nén theo series và time order. FileStore quản lý việc cài đặt file mới và loại bỏ file cũ sau compaction.

Một shard có thể chứa nhiều TSM files. Số file cao không tự động có nghĩa hệ thống lỗi; điều quan trọng là:
- Số file có tiếp tục tăng nhanh không.
- Compaction queue có giảm được không.
- File size có phân bố bất thường không.
- Query latency và disk I/O có xấu đi không.
- Có lỗi compaction hoặc disk-full không.

---

## 3. Bộ metric cần theo dõi

Không cần đưa mọi field vào dashboard chính. Hãy bắt đầu từ những metric phản ánh trực tiếp khả năng ghi, snapshot, compaction và sức chứa đĩa.

| Khu vực | Metric v1 | Metric v2 | Ý nghĩa |
| --- | --- | --- | --- |
| WAL size | tsm1_wal.currentSegmentDiskBytes, oldSegmentsDiskBytes | storage_wal_size | Dữ liệu còn trong WAL |
| WAL errors | tsm1_wal.writeErr | storage_wal_writes_err | Lỗi ghi WAL |
| Cache memory | tsm1_cache.memBytes | storage_cache_inuse_bytes | RAM cache đang dùng |
| Snapshot | tsm1_cache.snapshotCount, cacheAgeMs, cachedBytes | storage_cache_latest_snapshot, storage_cache_disk_bytes | Hoạt động snapshot |
| Cache write errors | tsm1_cache.writeErr, writeDropped | storage_cache_writes_err, storage_cache_writes_dropped | Write thất bại hoặc bị loại |
| Compaction queue | tsm1_engine.*CompactionQueue | storage_compactions_queued | Công việc đang chờ |
| Compaction active | tsm1_engine.*CompactionsActive | storage_compactions_active | Compaction đang chạy |
| Compaction errors | tsm1_engine.*CompactionErr | storage_compactions_failed | Compaction thất bại |
| TSM file count | tsm1_filestore.numFiles | storage_tsm_files_total | Số TSM files |
| TSM bytes | tsm1_filestore.diskBytes | storage_tsm_files_disk_bytes | Dung lượng TSM files |
| Shard bytes | shard.diskBytes | storage_shard_disk_size | Dung lượng theo shard |
| Filesystem free | Host OS / Telegraf disk | Host OS / node exporter | Dung lượng và inode còn trống |

Các counter thường tăng dần từ khi process khởi động. Khi tính tốc độ lỗi hoặc throughput, lấy delta/rate theo khoảng thời gian; không cảnh báo chỉ vì counter có giá trị khác 0 từ nhiều ngày trước.

---

## 4. InfluxDB 1.x: đọc internal metrics

### 4.1. Các measurement TSM trong _internal

InfluxDB 1.x mặc định ghi internal runtime/performance metrics vào database _internal. Retention policy DEFAULT của _internal mặc định là 7 ngày; monitor store interval mặc định là 10 giây.

Các measurement chính:

| Measurement | Field quan trọng | Diễn giải |
| --- | --- | --- |
| tsm1_cache | memBytes, diskBytes, cachedBytes, cacheAgeMs, snapshotCount, WALCompactionTimeMs, writeDropped, writeErr, writeOk | Cache RAM, snapshot, throughput và lỗi |
| tsm1_wal | currentSegmentDiskBytes, oldSegmentsDiskBytes, writeErr, writeOk | Dung lượng và lỗi WAL |
| tsm1_filestore | diskBytes, numFiles | TSM file store |
| tsm1_engine | tsmLevel1/2/3CompactionQueue, tsmFullCompactionQueue, tsmOptimizeCompactionQueue, Active, Err, Duration | Hàng đợi, hoạt động, lỗi và thời gian compaction |
| shard | diskBytes, path, walPath, database, retentionPolicy, id | Dung lượng data + WAL theo shard |

Series chỉ xuất hiện sau khi subsystem tương ứng đã chạy ít nhất một lần. Vì vậy, một measurement chưa có dữ liệu không nhất thiết có nghĩa là metric bằng 0 hoặc engine không hoạt động.

### 4.2. Kiểm tra cache và snapshot

Ví dụ InfluxQL:

~~~sql
SELECT
  last(memBytes) AS cache_mem_bytes,
  last(diskBytes) AS snapshot_disk_bytes,
  last(cacheAgeMs) AS cache_age_ms,
  last(snapshotCount) AS snapshot_count,
  last(writeDropped) AS writes_dropped,
  last(writeErr) AS write_errors,
  last(writeOk) AS writes_ok
FROM _internal.monitor.tsm1_cache
WHERE time > now() - 15m
GROUP BY host, path
~~~

Cách đọc:
- memBytes: lượng RAM cache tại thời điểm đo.
- diskBytes: dung lượng các snapshot trên đĩa, không phải tổng TSM file store.
- cachedBytes: bộ đếm tổng số byte đã được ghi vào snapshot.
- cacheAgeMs: thời gian tính bằng millisecond kể từ lần snapshot gần nhất tại thời điểm lấy mẫu.
- snapshotCount: số snapshot đang hoạt động; tài liệu mô tả hệ thống khỏe thường ở khoảng 0–1.
- writeDropped: số write bị loại do timeout.
- writeErr: số write thất bại.
- writeOk: số write thành công.

cacheAgeMs lớn một mình không chứng minh snapshot bị treo; nó có thể đơn giản là shard ít có write. Chỉ coi là bất thường khi kết hợp với memBytes tăng, WAL tăng, snapshotCount kéo dài bất thường hoặc write errors.

cachedBytes là counter tích lũy được cập nhật khi snapshot được tạo. Lấy chênh lệch cachedBytes giữa hai mẫu rồi chia cho số giây giữa hai mẫu để ước lượng snapshot throughput. Đối chiếu tốc độ này với tốc độ dữ liệu đi vào cache: nếu ingest liên tục nhanh hơn tốc độ snapshot trong thời gian dài, cache/WAL backlog sẽ có xu hướng tăng.

### 4.3. Kiểm tra WAL

~~~sql
SELECT
  last(currentSegmentDiskBytes) AS current_wal_bytes,
  last(oldSegmentsDiskBytes) AS old_wal_bytes,
  last(writeErr) AS wal_write_errors,
  last(writeOk) AS wal_write_ok
FROM _internal.monitor.tsm1_wal
WHERE time > now() - 15m
GROUP BY host, path
~~~

currentSegmentDiskBytes là dung lượng segment đang mở; oldSegmentsDiskBytes là dung lượng các segment cũ. Hai giá trị này giúp theo dõi WAL theo shard path.

Không cộng dữ liệu của nhiều host nếu dashboard đang hiển thị cùng một cluster và metric đã được thu thập từ mọi node; hãy phân biệt node, shard và path trước khi tổng hợp.

### 4.4. Kiểm tra TSM file store

~~~sql
SELECT
  last(diskBytes) AS tsm_disk_bytes,
  last(numFiles) AS tsm_file_count
FROM _internal.monitor.tsm1_filestore
WHERE time > now() - 15m
GROUP BY host, path
~~~

diskBytes là dung lượng TSM file store. numFiles là tổng số TSM files trong file store tương ứng.

Nếu numFiles tăng liên tục, hãy đối chiếu compaction queue. Nếu numFiles giảm sau một đợt compaction lớn, đây có thể là hành vi bình thường.

### 4.5. Kiểm tra compaction queue và lỗi

~~~sql
SELECT
  last(tsmLevel1CompactionQueue) AS level1_queue,
  last(tsmLevel1CompactionsActive) AS level1_active,
  last(tsmLevel1CompactionErr) AS level1_errors,
  last(tsmLevel2CompactionQueue) AS level2_queue,
  last(tsmLevel2CompactionsActive) AS level2_active,
  last(tsmLevel2CompactionErr) AS level2_errors,
  last(tsmLevel3CompactionQueue) AS level3_queue,
  last(tsmLevel3CompactionsActive) AS level3_active,
  last(tsmLevel3CompactionErr) AS level3_errors,
  last(tsmFullCompactionQueue) AS full_queue,
  last(tsmFullCompactionsActive) AS full_active,
  last(tsmFullCompactionErr) AS full_errors,
  last(tsmOptimizeCompactionQueue) AS optimize_queue,
  last(tsmOptimizeCompactionsActive) AS optimize_active,
  last(tsmOptimizeCompactionErr) AS optimize_errors
FROM _internal.monitor.tsm1_engine
WHERE time > now() - 15m
GROUP BY host, path
~~~

Queue fields là số compaction đang chờ; Active fields là số compaction đang chạy; Err fields là bộ đếm lỗi tích lũy.

Duration fields của tsm1_engine được ghi theo nanosecond và là thời gian wall-clock đã tiêu tốn cho loại compaction tương ứng. Để đánh giá xu hướng, so sánh delta giữa hai thời điểm thay vì coi tổng duration là độ trễ của một compaction đang chạy.

### 4.6. Dung lượng theo shard

Measurement shard có field diskBytes. Theo tài liệu InfluxDB, dung lượng này bao gồm data directory và WAL directory của shard.

~~~sql
SELECT last(diskBytes) AS shard_disk_bytes
FROM _internal.monitor.shard
WHERE time > now() - 15m
GROUP BY host, database, retentionPolicy, id, path, walPath
~~~

Không cộng shard.diskBytes với tsm1_filestore.diskBytes và WAL bytes rồi gọi đó là tổng dung lượng; shard.diskBytes đã bao gồm data và WAL, trong khi hai measurement còn lại là góc nhìn chi tiết cho từng phần.

### 4.7. _internal có overhead

InfluxData không khuyến nghị dùng database _internal làm nơi lưu metrics lâu dài trong production cluster có tải cao vì nó tạo thêm write và overhead trên chính cluster đang được theo dõi.

Mặc định v1:
- monitor.store-enabled = true.
- monitor.store-database = _internal.
- monitor.store-interval = 10s.
- Retention policy DEFAULT của _internal là 7 ngày.

Trong production, ưu tiên Telegraf thu thập /debug/vars và gửi tới monitoring backend độc lập. Có thể tắt store-enabled sau khi đã triển khai và xác minh đường thu thập bên ngoài. Đừng tắt _internal trước khi hệ thống external monitoring đã hoạt động và lưu được dữ liệu.

---

## 5. InfluxDB 2.x: đọc Prometheus storage metrics

InfluxDB OSS 2.x dùng TSM storage engine và cung cấp endpoint:

~~~text
http://localhost:8086/metrics
~~~

Endpoint trả về Prometheus text exposition format. Các metric có thể gắn labels như bucket, engine, shard id, path và walPath. Tên metric và labels phải được kiểm tra từ chính server đang chạy; không hard-code ID bucket/shard lấy từ ví dụ tài liệu.

### 5.1. WAL metrics

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| storage_wal_size | Gauge | Dung lượng WAL theo shard |
| storage_wal_writes | Counter | Tổng số lần thử ghi WAL |
| storage_wal_writes_err | Counter | Tổng số lần ghi WAL thất bại |

PromQL ví dụ:

~~~promql
sum by (bucket, id) (storage_wal_size)
~~~

Tốc độ lỗi ghi WAL trong 5 phút:

~~~promql
increase(storage_wal_writes_err[5m])
~~~

Nếu WAL size tăng kéo dài, hãy đối chiếu cache snapshots, compaction và write throughput. WAL size không nên được diễn giải độc lập: một đợt ingest tăng đột biến có thể làm WAL tăng tạm thời trước khi snapshot hoàn tất.

### 5.2. Cache metrics

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| storage_cache_inuse_bytes | Gauge | RAM hiện dùng cho cache |
| storage_cache_disk_bytes | Gauge | Dung lượng snapshot gần nhất |
| storage_cache_latest_snapshot | Gauge | Unix timestamp của snapshot gần nhất |
| storage_cache_writes_dropped | Counter | Số write có point bị loại |
| storage_cache_writes_err | Counter | Số write cache thất bại, bao gồm write có point bị loại |
| storage_cache_writes_total | Counter | Tổng write vào cache |

PromQL ví dụ:

~~~promql
storage_cache_inuse_bytes
~~~

Write bị loại trong 5 phút:

~~~promql
increase(storage_cache_writes_dropped[5m])
~~~

Write lỗi trong 5 phút:

~~~promql
increase(storage_cache_writes_err[5m])
~~~

storage_cache_inuse_bytes là mức dùng RAM hiện tại theo shard. Không so sánh tổng của tất cả shard với cache-max-memory-size như thể đó là một giới hạn toàn instance; trong cấu hình TSM v1/v2, cache-max-memory-size là giới hạn cho từng shard cache.

### 5.3. Compaction metrics

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| storage_compactions_active | Gauge | Compaction đang chạy theo level |
| storage_compactions_queued | Gauge | Compaction đang chờ theo level |
| storage_compactions_duration_seconds | Histogram | Phân phối thời lượng của các compaction được ghi nhận kể từ khi process khởi động |
| storage_compactions_failed | Counter | Số compaction thất bại theo level |

PromQL ví dụ:

~~~promql
sum by (bucket, id, level) (storage_compactions_active)
~~~

~~~promql
sum by (bucket, id, level) (storage_compactions_queued)
~~~

~~~promql
increase(storage_compactions_failed[15m])
~~~

Queue khác với active:
- Queue tăng kéo dài: công việc được lên lịch nhiều hơn tốc độ xử lý.
- Active bằng 0 trong lúc queue vẫn tăng: compactor có thể bị giới hạn tài nguyên, bị lỗi hoặc không có worker phù hợp.
- Active cao không tự động là lỗi; compaction đang làm việc có thể là trạng thái bình thường.
- Failed tăng là tín hiệu cần kiểm tra logs, disk capacity và I/O.

### 5.4. TSM file và shard metrics

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| storage_tsm_files_disk_bytes | Gauge | Dung lượng TSM files theo shard |
| storage_tsm_files_total | Gauge | Số TSM files theo shard |
| storage_shard_disk_size | Gauge | Dung lượng shard |
| storage_shard_write_count | Counter | Số write requests vào shard |
| storage_shard_write_dropped_sum | Counter | Số point bị drop |
| storage_shard_write_err_count | Counter | Số write requests có lỗi |
| storage_shard_write_err_sum | Counter | Số point thuộc write requests có lỗi |

PromQL:

~~~promql
sum by (bucket, id) (storage_tsm_files_disk_bytes)
~~~

~~~promql
sum by (bucket, id) (storage_tsm_files_total)
~~~

~~~promql
increase(storage_shard_write_dropped_sum[5m])
~~~

storage_tsm_files_disk_bytes không bao gồm toàn bộ dung lượng filesystem như log, backup hoặc file tạm. Hãy theo dõi filesystem riêng trên host.

### 5.5. Thu thập InfluxDB 2 metrics bằng Telegraf

Telegraf dùng inputs.prometheus để scrape endpoint /metrics:

~~~toml
[[inputs.prometheus]]
  urls = ["http://127.0.0.1:8086/metrics"]
  metric_version = 1
~~~

Có thể thêm tag nhận diện node:

~~~toml
[global_tags]
  service = "influxdb"
  environment = "production"
  node_role = "database"
~~~

Cấu hình output trỏ tới monitoring backend độc lập. Bảo vệ endpoint /metrics bằng network policy, firewall và cơ chế authentication phù hợp với phiên bản; không mở endpoint debug/metrics ra Internet công cộng.

---

## 6. Theo dõi filesystem: data directory, WAL directory và inode

Metric trong InfluxDB cho biết dung lượng của shard và file store. Nó không thay thế kiểm tra dung lượng filesystem thực tế.

### 6.1. Xác định đúng mount point

InfluxDB 1.x mặc định:
- Data directory: /var/lib/influxdb/data.
- WAL directory: /var/lib/influxdb/wal.

InfluxDB 2.x có layout engine riêng dưới thư mục cấu hình data và WAL của instance. Không giả định mọi cài đặt dùng cùng đường dẫn; kiểm tra cấu hình thực tế hoặc labels path/walPath trong metrics.

Nếu data và WAL nằm trên hai filesystem:
- Theo dõi free bytes riêng từng mount.
- Theo dõi inode riêng từng mount.
- Đảm bảo cả hai filesystem còn đủ headroom.
- Cảnh báo WAL mount đầy ngay cả khi data mount còn nhiều dung lượng.

Với InfluxDB Enterprise, hinted handoff (HH) có thể dùng một thư mục/queue đĩa riêng ngoài data và WAL của shard. Nếu cluster có HH, đưa cả HH queue path vào capacity monitoring; các measurement Enterprise như hh_node, hh_database và hh_processor có queueTotalSize hoặc queueBytes để theo dõi. Không cộng nhầm HH bytes vào tsm1_filestore hoặc tsm1_wal.

### 6.2. Kiểm tra bằng công cụ hệ điều hành

Linux:

~~~bash
df -h /var/lib/influxdb/data
df -h /var/lib/influxdb/wal
df -i /var/lib/influxdb/data
df -i /var/lib/influxdb/wal
~~~

Dung lượng thư mục:

~~~bash
du -sh /var/lib/influxdb/data
du -sh /var/lib/influxdb/wal
~~~

Các lệnh này giúp phân biệt:
- Filesystem hết byte.
- Filesystem hết inode.
- Data directory tăng nhanh.
- WAL directory phình bất thường.

Không dùng tổng size của thư mục thay cho free bytes của filesystem. Filesystem có thể còn ít dung lượng dù data directory chưa lớn nếu log, backup hoặc ứng dụng khác cùng dùng mount.

### 6.3. Dùng influx_inspect report-disk

InfluxDB 1.x cung cấp influx_inspect để phân tích TSM files. report-disk thống kê:
- Tổng dung lượng TSM.
- Số shard.
- Số TSM files.
- Dung lượng và số file theo shard.
- Với -detailed: dung lượng theo database, retention policy và measurement.

Ví dụ:

~~~bash
influx_inspect report-disk /var/lib/influxdb/data
~~~

Chi tiết theo measurement:

~~~bash
influx_inspect report-disk -detailed /var/lib/influxdb/data
~~~

Kết quả có thể chỉ ra database/retention policy/measurement chiếm phần lớn TSM storage. Đây là dữ liệu hữu ích cho capacity planning.

Lưu ý:
- report-disk phân tích TSM files trong data directory; nó không thay thế việc đo WAL directory.
- Với instance mới hoặc rất ít dữ liệu, kết quả có thể chưa có dung lượng TSM cho đến khi dữ liệu được flush từ WAL sang TSM.
- Dùng phiên bản influx_inspect tương thích với phiên bản InfluxDB và quyền đọc phù hợp.
- Không chỉnh sửa/xóa raw TSM files bằng thao tác filesystem để giải phóng dung lượng.

### 6.4. Tính thời gian còn lại trước khi đầy

Một ước lượng đơn giản:

~~~text
runway_days =
  free_bytes / average_daily_growth_bytes
~~~

Ví dụ:
- Filesystem còn trống 600 GB.
- Dung lượng tăng trung bình 30 GB/ngày.
- Runway xấp xỉ 20 ngày.

Đây chỉ là ước lượng tuyến tính. Khi lập kế hoạch, tính thêm:
- Peak ingest và mùa vụ.
- Compaction cần không gian tạm để ghi file mới trước khi file cũ được xóa.
- Retention cleanup không nhất thiết giải phóng dung lượng ngay tại thời điểm dữ liệu hết hạn.
- WAL backlog khi snapshot chậm.
- Backup, log và các workload khác trên cùng mount.
- Inode growth khi có nhiều file nhỏ.

Đặt cảnh báo theo runway và thời gian cần để mở rộng volume, không chỉ theo một phần trăm dung lượng cố định.

---

## 7. Các tham số TSM ảnh hưởng WAL, cache và compaction

Các giá trị sau là default được tài liệu InfluxDB OSS v1 hiện hành công bố. Xác nhận lại với version và cấu hình của node trước khi thay đổi.

| Tham số | Default | Tác động |
| --- | --- | --- |
| cache-max-memory-size | 1g | Giới hạn RAM cache cho mỗi shard trước khi từ chối write |
| cache-snapshot-memory-size | 25m | Ngưỡng memory để snapshot cache thành TSM |
| cache-snapshot-write-cold-duration | 10m | Snapshot cache khi shard không có write/delete trong khoảng thời gian này |
| compact-full-write-cold-duration | 4h | Full compaction shard khi không có write/delete đủ lâu |
| max-concurrent-compactions | 0 | 0 dùng 50% CPU cores tại runtime cho full/level compactions |
| compact-throughput | 48m | Giới hạn bytes/second ghi ra disk bởi TSM compactions |
| compact-throughput-burst | 48m | Giới hạn burst throughput trong thời gian ngắn |
| wal-fsync-delay | 0s | Thời gian gom nhiều fsync; tài liệu khuyến nghị 0–100ms cho non-SSD disks |

### 7.1. Cache memory limit

cache-max-memory-size là giới hạn theo shard cache. Nếu tăng từ 1g lên 2g:
- Một shard có thể giữ cache lớn hơn trước khi từ chối write.
- Tổng memory tiềm năng có thể tăng theo số shard đang hoạt động.
- Nếu snapshot vẫn chậm, chỉ tăng giới hạn có thể trì hoãn lỗi thay vì giải quyết nguyên nhân.
- Node có thể thiếu RAM cho query, index và các subsystem khác.

Chỉ tăng khi đã chứng minh snapshot throughput đáp ứng được và RAM còn headroom.

### 7.2. Snapshot threshold và cold duration

cache-snapshot-memory-size điều khiển ngưỡng memory để tạo snapshot. Giảm ngưỡng có thể snapshot thường xuyên hơn và giảm cache memory, nhưng tăng số lần ghi TSM và I/O.

cache-snapshot-write-cold-duration cho phép snapshot khi shard không nhận write/delete trong khoảng thời gian nhất định. Nó hữu ích cho shard ngừng ghi nhưng vẫn còn dữ liệu trong cache.

Không chỉnh hai giá trị này chỉ dựa trên một snapshotCount sample. Hãy theo dõi memBytes, cachedBytes, diskBytes, WAL size và write rate theo thời gian.

### 7.3. Compaction concurrency và throughput

max-concurrent-compactions điều khiển số full/level compactions chạy đồng thời. Giá trị 0 dùng 50% CPU cores theo cấu hình runtime; tham số này không áp dụng cho cache snapshotting.

compact-throughput và compact-throughput-burst giới hạn tốc độ ghi của compaction xuống disk.

Tăng concurrency hoặc throughput có thể:
- Rút ngắn compaction backlog.
- Tăng CPU và disk write pressure.
- Cạnh tranh I/O với query và ingest.
- Làm latency của các workload khác tăng.

Giảm concurrency có thể bảo vệ query/ingest trong giờ cao điểm nhưng làm backlog kéo dài. Chọn theo benchmark và disk I/O profile, không dùng một con số chung cho mọi node.

### 7.4. WAL fsync delay

wal-fsync-delay cho phép gom nhiều fsync calls. Tài liệu InfluxData khuyến nghị 0–100ms cho non-SSD disks khi gặp contention WAL.

Tăng delay có thể tăng throughput trên disk chậm nhưng thêm độ trễ trước khi write được fsync. Không thay đổi trên SSD chỉ để thử; đo write latency và durability expectations trước.

---

## 8. Phân tích tương quan để tìm bottleneck

Không chẩn đoán một thành phần riêng lẻ. Ghép ít nhất hai hoặc ba tín hiệu có quan hệ với nhau.

| Quan sát đồng thời | Khả năng | Hướng điều tra |
| --- | --- | --- |
| WAL tăng + cache memBytes tăng + snapshotCount kéo dài | Snapshot không giải phóng cache/WAL kịp | Disk latency, snapshot errors, write pressure |
| WAL tăng + writeErr tăng | WAL disk hoặc filesystem gặp lỗi | Disk free/inode, permissions, I/O errors, logs |
| Cache writeDropped tăng | Cache đạt giới hạn hoặc write timeout | Cache per-shard limit, snapshot throughput |
| Compaction queue tăng + active cao + CPU/disk busy | Compaction không theo kịp ingest | Throughput, concurrency, storage IOPS |
| Compaction queue tăng + active bằng 0 | Compactor không chạy được hoặc có lỗi | Error counters, process logs, disk full |
| TSM numFiles tăng + queue tăng | File accumulation vượt tốc độ compaction | Compactor health, disk capacity, ingest rate |
| TSM bytes tăng nhưng WAL ổn định | Dữ liệu đã được snapshot; tăng trưởng có thể là ingest bình thường | Retention, compression, shard growth |
| Disk free giảm nhưng shard diskBytes ổn định | Dung lượng bị dùng bởi log, backup, temp hoặc process khác | OS-level du, mount usage |
| CacheAgeMs cao nhưng cache nhỏ và WAL ổn định | Shard ít write, có thể bình thường | Kiểm tra write rate trước khi alert |
| Compaction errors tăng + disk free thấp | Compaction thiếu không gian hoặc I/O lỗi | Giải phóng dung lượng an toàn, kiểm tra filesystem |

### 8.1. Snapshot backlog và compaction backlog không giống nhau

Ví dụ A — snapshot backlog:
- currentSegmentDiskBytes và oldSegmentsDiskBytes tăng.
- memBytes tăng.
- snapshotCount duy trì cao.
- cachedBytes không tăng tương ứng.
- writeDropped bắt đầu tăng.

Hãy kiểm tra cache snapshot path và disk write errors trước.

Ví dụ B — level compaction backlog:
- WAL không tăng bất thường.
- TSM numFiles tăng.
- tsmLevel1/2/3CompactionQueue tăng.
- Compaction active có thể cao.
- Disk write throughput và CPU tăng.

Hãy kiểm tra compaction throughput/concurrency và disk I/O. Không tăng cache-max-memory-size để chữa một level compaction backlog.

### 8.2. Phân biệt counter và gauge

| Loại | Ví dụ | Cách đọc |
| --- | --- | --- |
| Gauge | memBytes, diskBytes, snapshotCount, compaction queue, active | Giá trị hiện tại tại thời điểm đo |
| Counter | writeErr, writeOk, compactions, compaction errors, WAL writes | Tăng tích lũy; dùng delta/rate |
| Histogram | storage_compactions_duration_seconds | Phân phối thời gian qua các bucket |

Không cảnh báo chỉ vì counter writeErr đang là 1000; đó có thể là tổng từ nhiều ngày trước. Cảnh báo khi counter tăng trong khoảng thời gian ngắn hoặc rate vượt ngưỡng vận hành.

---

## 9. Xây dashboard vận hành

Một dashboard hiệu quả nên có bốn nhóm, dùng cùng time range và có bộ lọc host/node/shard.

### 9.1. Panel WAL

Hiển thị:
- WAL bytes theo shard.
- Current và old segment bytes với v1.
- WAL write errors.
- Tốc độ tăng WAL.
- Filesystem free bytes của WAL mount.

Đường biểu diễn WAL nên đi cùng write throughput. WAL tăng trong lúc ingest tăng không nhất thiết bất thường; WAL tăng kéo dài sau khi ingest giảm mới là dấu hiệu đáng chú ý.

### 9.2. Panel cache/snapshot

Hiển thị:
- Cache memory bytes.
- Snapshot disk bytes.
- Cache age.
- Snapshot count.
- Cache write errors/dropped writes.
- Timestamp của snapshot gần nhất với v2.

Với v1, cacheAgeMs là millisecond. Với v2, storage_cache_latest_snapshot là Unix timestamp; dashboard cần chuyển sang thời gian dễ đọc.

### 9.3. Panel compaction

Hiển thị:
- Queue theo level.
- Active compactions theo level.
- Compaction errors.
- Compaction duration histogram.
- TSM file count.
- TSM disk bytes.
- CPU và disk write latency.

Không gộp tất cả level vào một đường nếu cần tìm level nào đang backlog. Giữ label level trong dashboard.

### 9.4. Panel capacity

Hiển thị:
- Free bytes trên data mount.
- Free bytes trên WAL mount.
- Free inodes.
- TSM bytes.
- WAL bytes.
- Shard bytes.
- Tốc độ tăng dung lượng theo ngày.
- Runway ước lượng.

Panel capacity nên có cảnh báo độc lập với InfluxDB metrics. Nếu database dừng, node exporter/Telegraf trên host vẫn có thể báo filesystem đầy.

---

## 10. Cấu hình thu thập bằng Telegraf

### 10.1. InfluxDB 1.x: inputs.influxdb

Telegraf inputs.influxdb đọc JSON từ /debug/vars:

~~~toml
[[inputs.influxdb]]
  urls = ["http://127.0.0.1:8086/debug/vars"]
  timeout = "5s"
~~~

Plugin phát ra các measurement có prefix influxdb_, ví dụ:
- influxdb_tsm1_cache.
- influxdb_tsm1_wal.
- influxdb_tsm1_filestore.
- influxdb_tsm1_engine.
- influxdb_shard.

Các field tương ứng giữ tên metric của /debug/vars. Dùng telegraf --test để kiểm tra plugin có thu được dữ liệu trước khi chạy service.

### 10.2. InfluxDB 2.x: inputs.prometheus

~~~toml
[[inputs.prometheus]]
  urls = ["http://127.0.0.1:8086/metrics"]
  metric_version = 1
~~~

Có thể thêm tag nhận diện node:

~~~toml
[global_tags]
  service = "influxdb"
  environment = "production"
  node_role = "database"
~~~

Cấu hình output trỏ tới monitoring backend độc lập. Bảo vệ endpoint /metrics bằng network policy, firewall và cơ chế authentication phù hợp với phiên bản; không mở endpoint debug/metrics ra Internet công cộng.

### 10.3. Thu thập filesystem riêng

Ví dụ Telegraf:

~~~toml
[[inputs.disk]]
  mount_points = [
    "/var/lib/influxdb/data",
    "/var/lib/influxdb/wal"
  ]
  ignore_fs = ["tmpfs", "devtmpfs", "overlay"]

[[inputs.diskio]]
  devices = ["sda", "nvme0n1"]
~~~

Tên device chỉ là ví dụ. Xác định đúng thiết bị block trên host trước khi cấu hình. Disk input thu thập dung lượng filesystem; diskio giúp theo dõi throughput và I/O time của thiết bị.

### 10.4. Gửi về monitoring backend độc lập

Cấu hình output của Telegraf nên trỏ tới một monitoring backend khác với InfluxDB đang được giám sát. Nếu dùng InfluxDB làm backend, database đó phải nằm ở node/cluster hoặc failure domain độc lập.

Đảm bảo:
- TLS và authentication được cấu hình.
- Token chỉ có quyền write vào monitoring database/bucket.
- Telegraf không ghi metrics giám sát ngược vào cùng instance đang đo nếu điều đó làm tăng tải đáng kể.
- Có cảnh báo riêng khi Telegraf agent hoặc đường truyền metrics ngừng hoạt động.

---

## 11. Cảnh báo vận hành

Ngưỡng cảnh báo phải dựa trên baseline và tốc độ tăng trưởng của node. Các điều kiện sau là mẫu logic; cần hiệu chỉnh theo dung lượng, retention, ingest rate và SLA.

### 11.1. WAL backlog

Cảnh báo khi:
- WAL bytes tăng liên tục trong nhiều chu kỳ.
- Cache memory cũng tăng.
- Snapshot timestamp không cập nhật hoặc snapshotCount cao kéo dài.
- Write errors/dropped writes xuất hiện.

Một điều kiện đơn lẻ như WAL > 1 GB không phù hợp với mọi shard. Một shard ingest lớn có thể cần nhiều WAL hơn shard nhỏ; ưu tiên tốc độ tăng, runway và sự tương quan với snapshot.

### 11.2. Cache pressure

Cảnh báo khi:
- Cache memory tiến sát per-shard cache limit.
- writeDropped hoặc writeErr tăng trong 5 phút.
- Cache tăng nhưng snapshot throughput không theo kịp.
- Snapshot count kéo dài bất thường.

writeDropped tăng là tín hiệu cần xử lý ngay vì point đã bị loại. Không chờ disk đầy mới điều tra.

### 11.3. Compaction backlog

Cảnh báo khi:
- Queue theo một level tăng liên tục.
- Queue không giảm dù compaction active đang chạy.
- Compaction errors tăng.
- TSM file count tăng nhanh cùng với disk usage và query latency.

Compaction queue có thể tăng tạm thời trong ingest burst. Dùng thời gian duy trì và xu hướng thay vì báo động ngay khi queue khác 0.

### 11.4. Disk capacity

Đặt cảnh báo theo:
- Free bytes.
- Free inode.
- Runway days.
- Tốc độ tăng dung lượng.
- Headroom cần cho compaction và backup.

Ví dụ phân mức:
- WARN khi runway thấp hơn thời gian mở rộng volume và xử lý sự cố.
- CRIT khi filesystem sắp hết byte/inode hoặc write path bắt đầu lỗi.

Không sử dụng 80%/90% như ngưỡng bắt buộc cho mọi volume. Một volume nhỏ tăng rất nhanh có thể cần cảnh báo sớm hơn; volume lớn với tăng trưởng chậm có thể có runway dài dù tỷ lệ sử dụng cao.

---

## 12. Runbook xử lý sự cố

### 12.1. WAL tăng liên tục

1. Kiểm tra WAL bytes theo từng shard/path.
2. Kiểm tra cache memBytes, cacheAgeMs và snapshotCount.
3. Kiểm tra tsm1_cache.writeErr/writeDropped hoặc metric v2 tương ứng.
4. Kiểm tra disk free, inode và I/O latency trên WAL mount.
5. Kiểm tra log của InfluxDB để tìm snapshot/fsync errors.
6. So sánh ingest rate với snapshot throughput.
7. Nếu snapshot không tiến triển, xử lý nguyên nhân disk/permission/I/O trước khi tăng cache limit.

Không xóa WAL files thủ công để giảm dung lượng. WAL chứa dữ liệu cần phục hồi; xóa file có thể gây mất dữ liệu hoặc làm shard không khởi động đúng.

### 12.2. Cache chạm giới hạn và write bị từ chối

1. Xác định shard nào có cache tăng cao.
2. Kiểm tra cache snapshot đang chạy hay bị lỗi.
3. Kiểm tra disk write latency và dung lượng còn trống.
4. Kiểm tra ingest rate có tăng đột biến không.
5. Xem cache-snapshot-memory-size và cache-snapshot-write-cold-duration.
6. Chỉ xem xét tăng cache-max-memory-size sau khi xác nhận RAM tổng còn đủ và snapshot path hoạt động.

Tăng cache limit không giải quyết được disk đầy hoặc snapshot bị lỗi. Nó có thể chỉ trì hoãn thời điểm write bị từ chối.

### 12.3. Compaction queue không giảm

1. Kiểm tra queue/active/error theo từng level.
2. Kiểm tra CPU và disk I/O.
3. Kiểm tra free bytes để compaction tạo file mới.
4. Kiểm tra log compaction errors.
5. So sánh ingest rate với compaction throughput.
6. Nếu cần, điều chỉnh max-concurrent-compactions hoặc compact-throughput trong staging.
7. Theo dõi query latency và ingest latency sau thay đổi.

Không chạy nhiều lệnh compaction thủ công hoặc xóa file TSM để làm queue giảm nếu chưa có runbook đúng version.

### 12.4. Filesystem gần đầy

1. Xác định mount nào đầy: data hay WAL.
2. Kiểm tra byte và inode.
3. Kiểm tra TSM usage bằng influx_inspect report-disk.
4. Kiểm tra WAL usage qua metrics và OS du.
5. Kiểm tra log, backup và temporary files.
6. Xác định retention policy/shard nào chiếm nhiều dung lượng.
7. Mở rộng volume hoặc xử lý file ngoài database theo quy trình quản trị.
8. Kiểm tra compaction/snapshot đã phục hồi và write error không còn tăng.

Không xóa trực tiếp file .tsm, .wal, tombstone hoặc thư mục shard để giải phóng dung lượng. Dùng API, retention policy và công cụ InfluxDB được hỗ trợ.

---

## 13. Bài thực hành: xây dashboard WAL/cache/compaction/disk

Giả sử node InfluxDB OSS 1.x:
- Data directory ở /var/lib/influxdb/data.
- WAL directory ở /var/lib/influxdb/wal.
- Telegraf chạy cùng host.
- Monitoring backend nằm trên node khác.

### Bước 1 — Thu thập /debug/vars

~~~toml
[[inputs.influxdb]]
  urls = ["http://127.0.0.1:8086/debug/vars"]
  timeout = "5s"
~~~

Chạy test input và xác nhận có các measurement influxdb_tsm1_cache, influxdb_tsm1_wal, influxdb_tsm1_filestore và influxdb_tsm1_engine.

### Bước 2 — Thu thập filesystem

~~~toml
[[inputs.disk]]
  mount_points = [
    "/var/lib/influxdb/data",
    "/var/lib/influxdb/wal"
  ]
~~~

Xác nhận metrics có mountpoint, free bytes, used percent và inode theo filesystem.

### Bước 3 — Tạo panel cache

Query dữ liệu monitoring đã nhận để hiển thị:
- memBytes.
- diskBytes.
- cacheAgeMs.
- snapshotCount.
- writeDropped.
- writeErr.

Đặt filter theo host và path để không trộn shard.

### Bước 4 — Tạo panel WAL và file store

Hiển thị:
- currentSegmentDiskBytes.
- oldSegmentsDiskBytes.
- tsm1_filestore.diskBytes.
- tsm1_filestore.numFiles.
- shard.diskBytes.

Không cộng các metric trùng phạm vi; dùng panel riêng cho WAL, TSM và tổng shard.

### Bước 5 — Tạo panel compaction

Hiển thị queue, active và error của level 1, 2, 3, full và optimize. Dùng time series để quan sát queue có giảm sau khi active compaction chạy hay không.

### Bước 6 — Chạy report-disk

~~~bash
influx_inspect report-disk -detailed /var/lib/influxdb/data
~~~

Đối chiếu kết quả theo database, retention policy và measurement với dashboard TSM file store.

### Bước 7 — Kiểm thử cảnh báo

Trong môi trường test:
- Tạo ingest burst để quan sát cache/WAL tăng tạm thời.
- Dừng monitoring agent để xác nhận có cảnh báo telemetry gap.
- Tạo query tải lớn để quan sát ảnh hưởng CPU/I/O.
- Xác nhận dashboard phân biệt snapshot backlog với level compaction backlog.
- Kiểm tra alert disk theo free bytes và inode.

Không cố tình làm đầy production disk hoặc xóa WAL/TSM files để thử cảnh báo.

### Tiêu chí hoàn thành

- [ ] Phân biệt WAL, cache, snapshot và TSM file store.
- [ ] Phân biệt cache snapshot với level compaction.
- [ ] Biết metric tsm1_cache, tsm1_wal, tsm1_filestore và tsm1_engine.
- [ ] Biết shard.diskBytes bao gồm data và WAL.
- [ ] Biết _internal v1 có retention mặc định 7 ngày và store interval 10 giây.
- [ ] Biết dùng Telegraf inputs.influxdb cho v1 /debug/vars.
- [ ] Biết dùng Prometheus /metrics cho v2.
- [ ] Biết đọc storage_wal_size và storage_wal_writes_err.
- [ ] Biết đọc cache, compaction và TSM file metrics.
- [ ] Kiểm tra free bytes và inode cho cả data/WAL mount.
- [ ] Dùng influx_inspect report-disk -detailed đúng thư mục data.
- [ ] Không nhầm counter với gauge.
- [ ] Có cảnh báo cho WAL backlog, cache write drops, compaction errors và disk runway.
- [ ] Không áp dụng metric TSM cho InfluxDB 3.

---

## 14. Checklist production

### WAL và write path

- [ ] WAL directory được xác định rõ.
- [ ] Theo dõi current/old WAL bytes theo shard.
- [ ] Theo dõi WAL write errors.
- [ ] Có alert khi WAL tăng liên tục và snapshot không tiến triển.
- [ ] Không xóa WAL files thủ công.
- [ ] WAL mount có free bytes và inode headroom.

### Cache và snapshot

- [ ] Theo dõi cache memory theo shard.
- [ ] Theo dõi snapshot count và thời gian snapshot gần nhất.
- [ ] Theo dõi writeDropped/writeErr.
- [ ] Hiểu cache-max-memory-size là giới hạn per-shard.
- [ ] Snapshot threshold và cold duration được thay đổi dựa trên metrics.
- [ ] Không tăng cache limit khi snapshot/disk đang lỗi.

### Compaction và TSM files

- [ ] Theo dõi queue, active, duration và errors theo level.
- [ ] Theo dõi TSM file count và disk bytes.
- [ ] Đối chiếu queue với CPU/disk I/O.
- [ ] Compaction có đủ disk headroom.
- [ ] max-concurrent-compactions và compact-throughput không bị chỉnh tùy tiện.
- [ ] Có quy trình điều tra compaction backlog.

### Disk và capacity

- [ ] Theo dõi riêng data directory và WAL directory.
- [ ] Theo dõi free bytes và free inode.
- [ ] Có runway estimate theo tốc độ tăng dung lượng.
- [ ] Chạy report-disk định kỳ khi cần phân tích dung lượng theo shard/measurement.
- [ ] Tính đến dung lượng tạm cho compaction và backup.
- [ ] Không xóa raw TSM/WAL/shard files.

### Monitoring architecture

- [ ] V1 được thu thập qua /debug/vars hoặc external monitor.
- [ ] V2 được scrape qua /metrics Prometheus.
- [ ] Không phụ thuộc duy nhất vào _internal trong production.
- [ ] Monitoring backend ở failure domain độc lập.
- [ ] Có alert khi Telegraf/Prometheus scrape bị gián đoạn.
- [ ] Dashboard giữ label host, path, shard, bucket và level cần thiết.
- [ ] Counter được dùng theo delta/rate; gauge được đọc như giá trị hiện tại.
- [ ] Tài liệu hóa version và cấu hình thực tế của từng node.

**Ghi nhớ:** WAL cho biết dữ liệu mới đang chờ được snapshot; cache cho biết bộ nhớ của shard đang giữ bao nhiêu dữ liệu; compaction cho biết TSM files có được hợp nhất kịp không; disk metrics cho biết node còn đủ không gian để tiếp tục ghi và compaction. Hãy ghép các tín hiệu này theo shard và filesystem, giám sát từ bên ngoài, và chỉ thay đổi tham số sau khi đã xác định đúng bottleneck.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS v1 — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL, cache, FileStore, TSM files và compaction levels.
2. [InfluxDB OSS v1 — _internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/) — tsm1_cache, tsm1_wal, tsm1_filestore, tsm1_engine và shard metrics.
3. [InfluxDB OSS v1 — Monitor InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/monitor/) — SHOW STATS, SHOW DIAGNOSTICS, internal/external monitoring.
4. [InfluxDB OSS v1 — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/) — data dir, wal-dir, cache limits, snapshot, compaction throughput và monitor settings.
5. [InfluxDB OSS v1 — Influx Inspect](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/) — report-disk, disk usage by shard/database/retention policy/measurement.
6. [InfluxDB OSS v1 — Watcher of watchers](https://docs.influxdata.com/influxdb/v1/administration/monitor/external-monitor-setup/) — Telegraf thu thập /debug/vars và gửi tới external monitor.
7. [Telegraf — InfluxDB input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/influxdb/) — thu thập InfluxDB v1 /debug/vars.
8. [InfluxDB OSS v2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — WAL, cache, TSM và write path trong v2.
9. [InfluxDB OSS v2 — Metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — /metrics, storage_wal_size, cache, compaction, shard và TSM metrics.
10. [Telegraf — Prometheus input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) — scrape InfluxDB v2 /metrics.
