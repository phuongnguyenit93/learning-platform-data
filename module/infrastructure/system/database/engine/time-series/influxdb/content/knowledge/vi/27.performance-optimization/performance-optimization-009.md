# Quản lý CPU, RAM, đĩa, băng thông và giới hạn truy vấn đồng thời

> **Chương:** Tối ưu hiệu năng  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Đo và phân bổ tài nguyên máy chủ InfluxDB; xác định bottleneck CPU, RAM, storage I/O và network; quản lý query concurrency, queue, timeout và memory budget. Bài phân biệt InfluxDB 1.x, 2.x TSM, 3 Core và 3 Enterprise, bao gồm khác biệt storage engine và version.

## 1. Vì sao phải quản lý tài nguyên theo workload?

InfluxDB thường nhận dữ liệu liên tục từ Telegraf, ứng dụng và cảm biến, trong khi dashboard, alert, API và truy vấn phân tích đọc dữ liệu cùng lúc. Một máy chủ có thể đáp ứng tốt lúc ingest thấp nhưng mất ổn định khi nhiều dashboard refresh, truy vấn lịch sử dài và compaction cùng chạy.

Hiệu năng không chỉ là số CPU hoặc RAM. Một hệ thống có thể gặp các tình huống:

- CPU tổng thể còn thấp nhưng một vài thread xử lý request hoặc query đã bão hòa.
- RAM còn trống theo số liệu host nhưng query execution pool hoặc cache đã chạm giới hạn.
- Disk còn dung lượng nhưng IOPS/latency không đủ cho WAL, compaction và read workload.
- Băng thông mạng còn thấp nhưng object store round-trip latency làm query chậm.
- Server có nhiều CPU nhưng hàng trăm query cùng chạy khiến mỗi query tranh chấp bộ nhớ và I/O.

Mục tiêu quản trị tài nguyên là giữ throughput và latency ổn định trong tải dự kiến, bảo vệ server khi có đột biến, đồng thời duy trì headroom cho compaction, recovery và tăng trưởng dữ liệu.

### 1.1. Phân biệt năng lực và giới hạn

| Khái niệm | Câu hỏi cần trả lời |
| --- | --- |
| Capacity | Máy chủ có bao nhiêu CPU, RAM, IOPS, dung lượng và băng thông? |
| Utilization | Tài nguyên hiện đang được sử dụng bao nhiêu? |
| Saturation | Có request/query phải chờ vì tài nguyên đã đầy không? |
| Admission control | Server cho phép bao nhiêu query/write hoạt động cùng lúc? |
| Timeout | Một request được phép giữ tài nguyên trong bao lâu? |
| Queue | Khi hết slot, request được chờ hay bị từ chối? |

Tăng capacity không thay thế admission control. Ngược lại, giảm concurrency quá thấp có thể làm tài nguyên nhàn rỗi và tăng thời gian chờ. Cần đo cả utilization lẫn saturation.

## 2. Xác định engine, edition và workload trước khi tune

Không dùng một cấu hình chung cho mọi thế hệ InfluxDB.

| Phiên bản | Storage và xử lý chính | Điểm cần theo dõi |
| --- | --- | --- |
| InfluxDB 1.x OSS/Enterprise | TSM, WAL, cache, shard và compaction | CPU của TSM/query, RAM index/cache, disk IOPS, InfluxQL/Flux query limits |
| InfluxDB 2.x OSS/Cloud TSM | TSM, WAL, cache, TSI tùy cấu hình; Flux query controller | Query concurrency, query memory, queue, shard cache và compaction |
| InfluxDB 3 Core | Parquet/object storage hoặc local object store; IO runtime và DataFusion | IO/DataFusion threads, execution memory pool, file cache, WAL và object-store latency |
| InfluxDB 3 Enterprise dùng Parquet engine | Kiến trúc cluster với IO/DataFusion runtimes và Parquet storage | IO thread allocation, DataFusion, execution memory, object-store connections và query concurrency |
| InfluxDB 3 Enterprise dùng upgraded storage engine | Engine nâng cấp, mặc định cho cluster mới từ 3.11+ | Licensed cores, cache hit rate, WAL/Gen0 files, compaction, replication và query admission |

Trước khi thay đổi tham số, ghi lại version chính xác, edition, storage engine, số core thực sự được cấp cho process/container, RAM limit, loại storage và topology. InfluxDB 3.11+ có tên và default của một số tùy chọn khác các bản trước; cluster đã nâng cấp từ Parquet engine có thể vẫn mang cấu hình thread cũ.

### 2.1. Phân loại workload

- **Write-heavy:** nhiều Telegraf agents, points/giây cao, batch liên tục; cần CPU cho parse, IO threads, WAL và storage write.
- **Query-heavy:** dashboard, analytics, truy vấn dài; cần DataFusion/CPU, RAM execution, cache và đọc storage.
- **Mixed:** ingest liên tục cùng dashboard/alert; cần phân bổ hợp lý và giới hạn query để writer vẫn có tài nguyên.
- **Burst:** tải tăng mạnh theo lịch hoặc sau outage; cần queue/backpressure, timeout và headroom.

Không tune theo số query hoặc points/giây riêng lẻ. Hai query cùng số dòng đầu vào có thể khác nhau nhiều về chi phí nếu một query lọc hẹp còn query kia group theo cardinality lớn hoặc đọc nhiều tháng dữ liệu.

## 3. Thiết lập baseline trước khi thay đổi cấu hình

Đo ít nhất một chu kỳ tải bình thường và một chu kỳ cao điểm. Ghi nhận cùng thời điểm giữa metrics host, InfluxDB và ứng dụng client.

| Nhóm | Chỉ số cần thu thập | Dấu hiệu đáng chú ý |
| --- | --- | --- |
| CPU | Utilization toàn host, từng core/thread, load average, CPU throttling | Một core 100%, throttling hoặc run queue tăng |
| RAM | Available memory, process RSS, cache, swap, OOM, query memory pool | Swap tăng, OOM, memory pool chạm trần |
| Disk | IOPS, throughput, await/latency, queue depth, disk usage, inode | I/O wait cao, disk queue tăng, volume gần đầy |
| Network | Bytes/s, packet drops/errors/retransmits, RTT, connection count | Retransmit, RTT cao, interface bão hòa |
| InfluxDB | Write points/s, query rate, p50/p95/p99, timeout/error, queue | Throughput đứng yên nhưng latency tăng |
| Storage engine | WAL size/count, compaction backlog, cache hit/miss, object-store latency | WAL/file count tăng liên tục hoặc cache miss cao |
| Client | Số agent, request đồng thời, retry, timeout, backlog | Retry storm hoặc producer gửi nhanh hơn server |

Không chỉ nhìn CPU tổng. Ví dụ host 32 core ở mức 20% CPU vẫn có thể nghẽn nếu hai IO threads đang bão hòa trong một cluster InfluxDB 3 dùng Parquet engine cũ.

### 3.1. Lệnh kiểm tra trên Linux

~~~bash
top
htop
mpstat -P ALL 1
top -H -p "$(pgrep -x influxd)"
ps -o pid,ppid,%cpu,%mem,rss,vsz,etime,cmd -C influxd
free -h
vmstat 1
df -h
df -i
iostat -xz 1
sar -n DEV 1
ss -s
~~~

Với InfluxDB 3, thay tên process trong lệnh theo binary thực tế, thường là influxdb3. Các lệnh mpstat, iostat và sar thuộc gói sysstat trên nhiều bản Linux.

### 3.2. Đọc kết quả đúng ngữ cảnh

- free hiển thị available hữu ích hơn chỉ nhìn free; Linux dùng RAM trống làm page cache.
- RSS là bộ nhớ process đang resident, không đồng nghĩa toàn bộ RAM riêng cho query.
- %iowait cao gợi ý CPU đang chờ I/O, nhưng cần đọc cùng disk latency và queue depth.
- Disk utilization 100% không tự chứng minh disk chậm; xem await, IOPS, throughput và queue.
- Network throughput thấp không loại trừ network bottleneck nếu RTT hoặc packet loss cao.

## 4. CPU: cân bằng ingest, query và background work

### 4.1. CPU bị tiêu thụ ở đâu?

CPU được dùng cho parse line protocol, index/series lookup, query planning, filter/aggregation, compression/encoding, compaction, snapshot, replication và xử lý plugin. Tỷ lệ thay đổi theo engine và workload.

Một dấu hiệu quan trọng là CPU phân bố không đều. Nếu một vài core luôn 100% trong khi phần còn lại nhàn rỗi, hãy kiểm tra thread pool hoặc giới hạn runtime trước khi chỉ tăng số core.

### 4.2. InfluxDB 1.x/2.x TSM

TSM dùng các goroutine để xử lý write, query, cache và compaction. CPU cao có thể đến từ cardinality lớn, nhiều series, regex filter, group-by rộng, compaction hoặc nhiều query chạy đồng thời.

Các hướng xử lý:

- Giảm query đọc quá nhiều series bằng predicate theo time và tag có chọn lọc.
- Tránh dashboard tạo nhiều truy vấn nặng cùng thời điểm.
- Kiểm tra cardinality và schema trước khi tăng CPU.
- Theo dõi compaction và write workload; không ép query concurrency quá cao khi ingest đang cao điểm.
- Dùng benchmark workload thực tế để quyết định tăng core hoặc tách node.

Tài liệu hardware sizing cũ của InfluxDB 1 OSS đưa ra các mức tham khảo: 2–4 core/2–4 GB RAM cho tải nhỏ; 4–6 core/8–32 GB cho tải trung bình; 8+ core/32+ GB cho tải cao. Đây là ước lượng lịch sử theo workload và moderate queries, không phải sizing chuẩn cho mọi phiên bản hoặc mọi schema hiện nay.

### 4.3. InfluxDB 3 Core

InfluxDB 3 Core dùng hai runtime chính:

- **IO runtime:** xử lý HTTP requests, parse line protocol và file operations.
- **DataFusion runtime:** xử lý query và các công việc engine liên quan.

Nếu không đặt `--num-io-threads` và `--num-datafusion-threads`, cả hai runtime mặc định dùng parallelism có sẵn cho process. Chỉ đặt thread count thấp hơn khi muốn giới hạn InfluxDB vì host còn chạy dịch vụ khác hoặc cần kiểm soát CPU quota. Đặt IO threads quá thấp có thể làm write parsing thành bottleneck.

Ví dụ giới hạn runtime trên host dùng chung:

~~~bash
influxdb3 serve --num-io-threads=4 --num-datafusion-threads=12 --node-id=node0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

Đây là ví dụ minh họa giới hạn thread, không phải cấu hình mặc định khuyến nghị. Không sao chép số thread nếu chưa biết CPU quota và tỷ lệ ingest/query.

### 4.4. InfluxDB 3 Enterprise: Parquet engine và upgraded engine

Với cluster dùng Parquet engine, IO thread mặc định thường là 1 trên node có tối đa 3 core và 2 trên node nhiều core hơn. Nhiều writer có thể bị nghẽn ở đây; query runtime dùng DataFusion threads.

Với upgraded storage engine, mặc định cho cluster mới từ 3.11+, IO và DataFusion runtimes mặc định theo số licensed cores. Nếu cấu hình thread count thấp cũ được giữ lại sau upgrade, ingest hoặc compaction có thể bị giới hạn không cần thiết. Tài liệu hiện hành khuyến nghị để cả `--num-io-threads` và `--num-datafusion-threads` unset trên upgraded engine, trừ khi có lý do đã đo được.

Ví dụ chia tải cho Parquet-engine cluster 32 core:

~~~bash
# Write-heavy: Parquet storage engine only
influxdb3 --num-io-threads=12 serve --num-datafusion-threads=20 --node-id=node0 --cluster-id=cluster0 --object-store=file --data-dir=/var/lib/influxdb3

# Query-heavy: Parquet storage engine only
influxdb3 --num-io-threads=4 serve --num-datafusion-threads=28 --node-id=node0 --cluster-id=cluster0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

Không dùng ví dụ Parquet engine trên cho upgraded engine 3.11+ nếu chưa kiểm tra tài liệu upgrade và licensed-core allocation. Với cluster có ingest/query/compaction nodes chuyên biệt, phân bổ theo mode và role node.

## 5. RAM: query memory, cache và write buffers

### 5.1. Phân loại bộ nhớ

RAM của server được chia sẻ giữa process, query execution, cache, write buffers/WAL metadata, index/catalog, compaction, plugin runtime, hệ điều hành và page cache. Tăng một pool có thể lấy RAM từ pool khác hoặc từ OS.

Khi đánh giá RAM, phân biệt:

- **Process memory/RSS:** bộ nhớ process đang chiếm.
- **Query execution memory:** bộ nhớ tạm cho operator, aggregation, sort, join và intermediate results.
- **Data cache/file cache:** giữ dữ liệu thường truy cập để giảm disk/object-store reads.
- **Write/cache buffers:** hấp thụ writes trước khi snapshot/flush.
- **OS page cache:** cache file system do kernel quản lý.

Không đặt execution pool bằng 100% RAM chỉ vì query chậm. Cần để lại chỗ cho OS, file cache, WAL, compaction và các dịch vụ khác.

### 5.2. InfluxDB 1.x/2.x TSM

TSM sử dụng WAL, in-memory cache, index và TSM files. Khi write cache đạt ngưỡng, engine snapshot cache ra TSM file để giải phóng bộ nhớ. Nếu RAM thiếu, write cache, index và query allocation có thể cạnh tranh.

Trong InfluxDB 2.x, `storage-cache-max-memory-size` là giới hạn tối đa cache của một shard trước khi shard bắt đầu từ chối writes; default được tài liệu cấu hình ghi là 1 GiB. Đây là giới hạn theo shard, không phải tổng RAM process. Khi có nhiều shard, không cộng số này rồi xem như RAM sẽ được cấp trước; hãy giám sát tổng memory thực tế và số shard active.

### 5.3. InfluxDB 2.x: giới hạn bộ nhớ query

InfluxDB OSS 2.x có các tùy chọn:

| Tùy chọn | Ý nghĩa | Default trong tài liệu |
| --- | --- | --- |
| `query-concurrency` | Số query được phép chạy đồng thời | `0` = không giới hạn |
| `query-memory-bytes` | Bộ nhớ tối đa cho một query | Không giới hạn |
| `query-initial-memory-bytes` | Bộ nhớ ban đầu cấp cho query | Bằng `query-memory-bytes` |
| `query-max-memory-bytes` | Tổng memory budget cho các query | `query-concurrency × query-memory-bytes` |
| `query-queue-size` | Số query chờ tối đa trước khi từ chối query mới | `0` = không giới hạn |

Các giá trị mặc định không có nghĩa là an toàn cho server production. Khi concurrency và memory đều không giới hạn, nhiều query nặng có thể làm process dùng hết RAM. Cần đặt giới hạn theo RAM thật và workload đo được.

Ví dụ TOML minh họa cho một instance Flux query:

~~~toml
query-concurrency = 8
query-initial-memory-bytes = 10485760
query-memory-bytes = 104857600
query-max-memory-bytes = 838860800
query-queue-size = 50
~~~

Ví dụ này đặt 8 query đồng thời, tối đa 100 MiB mỗi query và tổng pool query tối đa 800 MiB. Đây chỉ là cấu hình mẫu để minh họa quan hệ giữa các tham số; cần kiểm tra workload, memory của TSM cache, index, OS và container limit trước khi áp dụng.

Trong InfluxDB 1.x, Flux có nhóm `[flux-controller]` riêng với `query-concurrency`, `query-initial-memory-bytes`, `query-max-memory-bytes`, `total-max-memory-bytes` và `query-queue-size`. Không nhầm các giới hạn Flux với `[coordinator]` quản lý InfluxQL.

### 5.4. InfluxDB 3 Core/Enterprise: execution memory pool

InfluxDB 3 dùng `--exec-mem-pool-size` để điều khiển memory pool cho query processing và data operations. Default hiện hành là 20% RAM. Từ 3.11, tên này thay cho `--exec-mem-pool-bytes`; tên cũ vẫn được chấp nhận với deprecation warning.

Ví dụ:

~~~bash
influxdb3 serve --exec-mem-pool-size=70% --file-cache-size=4GB --node-id=node0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

Hướng dẫn tuning hiện hành đưa ra điểm khởi đầu theo workload: write-heavy khoảng 60–70% RAM để chừa OS cache; mixed khoảng 70%; query-heavy khoảng 80–90%. Đây là gợi ý theo benchmark/documentation, không phải quota bắt buộc. Nếu có OOM hoặc swap, giảm pool/cache và giảm tải query trước khi tăng RAM.

### 5.5. File cache và snapshot threshold

`--file-cache-size` giữ các data files thường truy cập trong memory để giảm reads từ disk/object store. Cache quá nhỏ gây cache miss; cache quá lớn lấy RAM của execution pool và OS.

`--force-snapshot-mem-size` điều khiển ngưỡng bộ nhớ nội bộ trước khi force snapshot. Tên cũ trước 3.11 là `--force-snapshot-mem-threshold`. Khi memory pressure tăng, có thể giảm ngưỡng snapshot hoặc cache theo tài liệu engine; thay đổi từng tham số và đo tác động.

## 6. Disk: dung lượng, IOPS và latency

### 6.1. Dung lượng không phải hiệu năng

Disk còn 80% dung lượng nhưng có thể vẫn là bottleneck nếu latency hoặc queue depth cao. Theo dõi riêng:

- Dung lượng và inode còn lại.
- Read/write IOPS và throughput MB/s.
- Average await/latency và queue depth.
- I/O wait của CPU.
- WAL growth, compaction backlog, file count và thời gian recovery.

InfluxDB 1 OSS khuyến nghị SSD gắn trực tiếp cho production. Hardware sizing guide cũ đề xuất tối thiểu khoảng 1.000 IOPS để hỗ trợ recovery/availability và khoảng 2.000 IOPS để phục hồi cluster node nhanh hơn. Đây là baseline lịch sử, cần kiểm tra bằng workload và storage class hiện tại.

### 6.2. InfluxDB 1.x/2.x: WAL, data và compaction

TSM ghi vào WAL/cache rồi snapshot thành TSM files; compaction gộp file và cải thiện layout. Khi write load biến động mạnh, WAL và data directory cùng dùng một device có thể tranh chấp I/O.

Tài liệu hardware sizing InfluxDB 1 OSS khuyến nghị đặt `wal` và `data` trên các storage device riêng trong production khi write load biến động đáng kể. Nếu write load khá ổn định, lợi ích có thể nhỏ hơn. Chỉ tách volume khi có đủ thiết bị/IOPS và đo được contention.

Với InfluxDB 2.x TSM, theo dõi shard cache, TSM compaction và disk latency. Không đặt cache quá cao khiến process memory bị áp lực; cũng không giảm compaction throughput tùy tiện vì TSM files có thể tích tụ.

### 6.3. InfluxDB 3 Core: local disk và object storage

InfluxDB 3 Core hỗ trợ object storage hoặc local disk theo cấu hình triển khai. WAL và file/cache local vẫn cần dung lượng và I/O phù hợp; khi dùng object store, latency, request rate và throughput của object store trở thành một phần của query/write path.

Không coi object storage là một ổ đĩa local có latency giống nhau. Đo thời gian GET/PUT, throughput, retry, connection pool và network RTT. Với local object store, kiểm tra disk IOPS và filesystem; với cloud object store, kiểm tra quota, region và network path.

### 6.4. InfluxDB 3 Enterprise: compaction và upgraded storage engine

Với upgraded storage engine (mặc định cho cluster mới từ 3.11+), các chỉ số tham khảo trong tài liệu Enterprise:

| Metric | Tốt | Cảnh báo | Hướng kiểm tra |
| --- | ---: | ---: | --- |
| Cache hit rate | Trên 80% | Dưới 60% | Working set, `--file-cache-size`, cache recency |
| Rows read / rows returned | Dưới 100:1 | Trên 1000:1 | Predicate/time range và số dòng đọc thừa |
| WAL file count | Dưới 50 | Trên 100 | WAL flush concurrency và khả năng compaction |
| Gen0 file count | Dưới 100 | Trên 200 | Compaction input budget, write rate và snapshot size |

Các ngưỡng này áp dụng cho upgraded storage engine, không dùng như SLO chung cho Parquet engine, InfluxDB 1.x/2.x hoặc mọi deployment. Khi WAL/Gen0 file count tăng liên tục, kiểm tra compaction có theo kịp ingest không trước khi chỉ tăng disk.

## 7. Băng thông và network latency

### 7.1. Những đường mạng cần đo

- Telegraf/app tới InfluxDB write endpoint.
- Dashboard/API client tới query endpoint.
- Các node trong cluster trao đổi metadata, replication hoặc query traffic.
- InfluxDB tới object storage.
- Backup/restore và monitoring collector.

Một server có NIC 10 Gb/s vẫn có thể chậm nếu RTT tới object store cao, packet retransmit nhiều hoặc connection pool bị giới hạn. Đo throughput, RTT, packet loss, retransmit, số connection và response latency.

### 7.2. Ước lượng băng thông ingest

Ước lượng sơ bộ:

\[
Bandwidth_{raw} \approx PointsPerSecond \times AverageBytesPerPoint
\]

Sau đó cộng overhead của HTTP/TLS, tag/field encoding, protocol headers, retry và replication. Nếu dùng compression, đo byte thực truyền trên wire; không lấy kích thước line protocol trước nén làm băng thông thực tế.

Ví dụ: 100.000 points/s với trung bình 100 byte/point tạo khoảng 10 MB/s payload thô trước overhead. Đây chỉ là phép ước lượng để lập capacity plan; average bytes/point phải đo từ dữ liệu thật.

### 7.3. InfluxDB 3 và object-store connection pool

InfluxDB 3 có tùy chọn `--object-store-connection-limit` để điều khiển số connection tới object store. Pool quá thấp có thể làm nhiều reads/writes chờ; quá cao có thể vượt giới hạn dịch vụ hoặc tạo quá nhiều request đồng thời.

Ví dụ cấu hình cho một workload có object-store traffic lớn:

~~~bash
influxdb3 serve --object-store-connection-limit=200 --node-id=node0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

Giá trị 200 chỉ minh họa option, không phải khuyến nghị mặc định. Đo object-store latency, request concurrency, retry và provider limits trước khi thay đổi. Khi dùng local file object store, không nhất thiết tăng connection pool như khi truy cập object storage từ xa.

### 7.4. Network bottleneck và biện pháp

- RTT cao: đặt InfluxDB và object store/client gần nhau theo region/network topology.
- Retransmit/drop: kiểm tra NIC, MTU, firewall, overlay network và congestion.
- Throughput chạm trần: cân nhắc NIC/instance bandwidth cao hơn hoặc phân phối ingest/query.
- Connection churn: dùng keep-alive/pool đúng cấu hình và tránh tạo client mới liên tục.
- Object-store throttling: giảm burst, retry có backoff/jitter và theo dõi provider quota.

## 8. Giới hạn truy vấn đồng thời: khái niệm và mục tiêu

### 8.1. Concurrency khác với parallelism

- **Query concurrency:** số query được phép chạy cùng lúc.
- **Query parallelism:** số thread/partition mà một query có thể dùng.
- **Queue size:** số query được phép chờ khi hết slot.
- **Query timeout:** thời gian tối đa query được chạy.
- **Memory budget:** lượng RAM query được phép sử dụng.

Một query có thể dùng nhiều thread DataFusion; 20 query đồng thời không có nghĩa chỉ cần 20 CPU core. Ngược lại, giới hạn concurrency quá cao có thể khiến nhiều query cạnh tranh cùng lúc. Admission control bảo vệ server bằng cách giới hạn số query đang chiếm tài nguyên và điều tiết hàng đợi.

### 8.2. Chọn giới hạn theo ngân sách

Xem xét:

1. Số core và query parallelism khả dụng.
2. Bộ nhớ thực sự còn lại sau OS, cache, WAL và background tasks.
3. Chi phí trung bình và tail của query nặng nhất.
4. Số dashboard/user đồng thời và refresh interval.
5. Tải ingest cần ưu tiên.
6. Mức queue latency mà ứng dụng chấp nhận.

Nếu một query nặng có thể sử dụng vài GB RAM, không thể suy ra concurrency an toàn chỉ bằng số core. Hãy dùng load test để đo peak memory/query, p95/p99 và queue wait.

## 9. InfluxDB 1.x: giới hạn InfluxQL và Flux riêng biệt

### 9.1. InfluxQL coordinator

Trong InfluxDB 1.x, `[coordinator]` quản lý query InfluxQL:

| Tùy chọn | Chức năng | Default |
| --- | --- | --- |
| `max-concurrent-queries` | Số query đang chạy tối đa | `0` = không giới hạn |
| `query-timeout` | Thời gian tối đa trước khi query bị hủy | `0s` = không giới hạn |
| `log-queries-after` | Ngưỡng ghi log slow query | `0s` = không log theo thời gian |
| `max-select-point` | Số points tối đa query SELECT xử lý | `0` = không giới hạn |
| `max-select-series` | Số series tối đa query SELECT xử lý | `0` = không giới hạn |
| `max-select-buckets` | Số time buckets tối đa trong GROUP BY time | `0` = không giới hạn |

Ví dụ `influxdb.conf`:

~~~toml
[coordinator]
  max-concurrent-queries = 10
  query-timeout = "30s"
  log-queries-after = "5s"
  max-select-point = 1000000
  max-select-series = 100000
  max-select-buckets = 10000
~~~

Các số trên chỉ là ví dụ minh họa. Giới hạn points/series/buckets quá thấp có thể làm query hợp lệ bị hủy; để tất cả bằng 0 lại cho phép query không giới hạn. Chọn theo workload và quan sát lỗi sau khi áp dụng.

### 9.2. Quản lý query đang chạy

InfluxQL cung cấp `SHOW QUERIES` để xem query ID, nội dung, database, duration, status và user. Dùng `KILL QUERY` để dừng query đang làm quá tải:

~~~sql
SHOW QUERIES
KILL QUERY 36
~~~

Không kill query chỉ vì nó chạy lâu hơn một ngưỡng tùy ý. Xác định query có đọc phạm vi dữ liệu lớn, có cần hoàn tất cho tác vụ vận hành hay không và có thể thay bằng query tổng hợp hay không.

### 9.3. Flux controller

Nếu dùng Flux trong InfluxDB 1.x, các tùy chọn nằm trong `[flux-controller]`, tách khỏi coordinator:

~~~toml
[flux-controller]
  query-concurrency = 8
  query-initial-memory-bytes = 10485760
  query-max-memory-bytes = 104857600
  total-max-memory-bytes = 838860800
  query-queue-size = 50
~~~

Flux controller quản lý số query Flux đồng thời, bộ nhớ ban đầu/tối đa mỗi query, tổng bộ nhớ và queue. Giá trị 0 trong nhiều tùy chọn nghĩa là không giới hạn. `total-max-memory-bytes` phải đủ cho tổng nhu cầu ban đầu của các query đang chạy; đừng đặt thấp hơn tích số concurrency và initial memory.

### 9.4. Giới hạn HTTP connection/write

InfluxDB 1.x còn có giới hạn ở `[http]`, độc lập với query concurrency:

- `max-connection-limit`: số connection mở tối đa.
- `max-concurrent-write-limit`: số write request xử lý đồng thời.
- `max-enqueued-write-limit`: số write request được xếp hàng.
- `enqueued-write-timeout`: thời gian write chờ trong queue.
- `max-body-size`: giới hạn request body; vượt giới hạn trả HTTP 413.

Không nhầm connection limit với query limit. Khi client bị từ chối kết nối, kiểm tra HTTP layer trước khi thay đổi coordinator query settings.

## 10. InfluxDB 2.x: query concurrency, memory và queue

### 10.1. Query controls

InfluxDB OSS 2.x có các cấu hình:

| Tùy chọn | Chức năng |
| --- | --- |
| `query-concurrency` | Số query được phép chạy đồng thời; `0` là không giới hạn |
| `query-initial-memory-bytes` | Bộ nhớ ban đầu cho query |
| `query-memory-bytes` | Bộ nhớ tối đa cho một query; default không giới hạn |
| `query-max-memory-bytes` | Tổng memory budget cho query; default bằng concurrency × query memory |
| `query-queue-size` | Số query chờ tối đa; `0` là không giới hạn |

Ví dụ cấu hình TOML:

~~~toml
query-concurrency = 8
query-initial-memory-bytes = 10485760
query-memory-bytes = 104857600
query-max-memory-bytes = 838860800
query-queue-size = 50
~~~

Đây là ví dụ để minh họa cách đặt quota, không phải sizing áp dụng cho mọi instance. Đặt giới hạn memory/concurrency có thể khiến query lớn bị từ chối hoặc bị dừng; kiểm tra query error và queue wait sau khi triển khai.

### 10.2. Giám sát Flux query

Có thể bật `flux-log-enabled` để ghi thông tin chi tiết về query như response size, compile duration, execute duration, max allocated memory và total allocated memory. Mặc định tùy chọn này tắt. Chỉ bật trong thời gian điều tra hoặc theo chính sách log vì query text và log volume có thể nhạy cảm/tăng nhanh.

### 10.3. TSM shard cache

`storage-cache-max-memory-size` giới hạn cache mỗi shard; khi đạt ngưỡng, shard bắt đầu từ chối writes cho tới khi cache được snapshot/giải phóng. Theo dõi write rejection cùng cache snapshot và compaction. Không tăng cache per-shard chỉ để tránh write rejection nếu tổng RAM không đủ.

## 11. InfluxDB 3 Core và Enterprise: query admission và resource limits

### 11.1. Query concurrency từ InfluxDB 3.12

Từ InfluxDB 3.12, `--max-concurrent-queries` có default hữu hạn thay cho hành vi gần như không giới hạn trước đó. Query vượt giới hạn được đưa vào queue và chờ slot, thay vì tất cả cùng bắt đầu chạy.

Default được tính theo:

\[
Limit = \max(50,\ 4 \times P)
\]

Trong đó `P` là effective query parallelism: giá trị nhỏ hơn giữa CPU cores khả dụng (với Enterprise là licensed core count) và `--num-datafusion-threads`.

Nếu đặt limit thấp hơn `max(16, P)`, server ghi startup warning; limit thấp như vậy chủ yếu phù hợp kiểm thử, không phải cấu hình production thông thường. Kiểm tra tài liệu release/version trước khi nâng cấp vì hành vi mặc định đã thay đổi ở 3.12.

### 11.2. Cấu hình khởi động

Có thể đặt `--max-concurrent-queries` hoặc biến môi trường `INFLUXDB3_MAX_CONCURRENT_QUERIES`. Ví dụ:

~~~bash
influxdb3 serve --max-concurrent-queries=64 --node-id=node0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

Chỉ dùng giá trị 64 nếu benchmark cho thấy RAM, DataFusion parallelism và storage đủ sức. Một số query analytics nặng có thể tiêu thụ memory/CPU nhiều hơn hàng chục query dashboard nhỏ.

### 11.3. Runtime API trong Enterprise

InfluxDB 3 Enterprise cung cấp endpoint runtime để đọc, đổi hoặc reset query concurrency:

~~~bash
# Read current limit
curl --request GET "https://influx.example.internal/api/v3/configure/query_concurrency_limit" --header "Authorization: Bearer $INFLUX_TOKEN"

# Set a runtime limit
curl --request PUT "https://influx.example.internal/api/v3/configure/query_concurrency_limit" --header "Authorization: Bearer $INFLUX_TOKEN" --header "Content-Type: application/json" --data '{"max_concurrent_queries":32}'

# Restore startup configuration
curl --request DELETE "https://influx.example.internal/api/v3/configure/query_concurrency_limit" --header "Authorization: Bearer $INFLUX_TOKEN"
~~~

Endpoint này chỉ có trong Enterprise, không giả định Core có API runtime tương tự. Giá trị nhỏ hơn 16 cần `force=true`; giá trị 0 không hợp lệ. Thay đổi runtime phải có giám sát queue và query latency để tránh chỉ chuyển bottleneck từ CPU sang queue wait.

### 11.4. Memory pool và cache

`--exec-mem-pool-size` điều khiển pool cho query execution/data operations; `--file-cache-size` dành cho data files thường truy cập. Hai tham số phục vụ mục đích khác nhau. Nếu query pool quá thấp, query có thể chậm hoặc thất bại do thiếu memory; nếu cache quá lớn, OS và execution pool thiếu RAM.

### 11.5. Phân biệt Core và Enterprise

| Khả năng | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- |
| `--max-concurrent-queries` | Có, theo version | Có, theo version |
| Queue query vượt limit từ 3.12 | Có theo resource limit | Có theo resource limit |
| Runtime query concurrency API | Không giả định có | Có `/api/v3/configure/query_concurrency_limit` |
| Licensed core allocation | Không theo license Enterprise | Có; thread count bị giới hạn theo license |
| Specialized cluster node modes | Giới hạn theo edition | Có ingest/query/compactor mode và khả năng scale theo role |

## 12. Thiết kế query để giảm CPU, RAM và I/O

Giới hạn concurrency bảo vệ server, nhưng query hiệu quả giúp giảm nhu cầu tài nguyên ngay từ đầu.

- Luôn giới hạn time range theo câu hỏi; tránh đọc toàn bộ lịch sử nếu chỉ cần 15 phút gần nhất.
- Chọn field/column cần thiết thay vì `SELECT *`.
- Dùng predicate có chọn lọc trên time và tag/column phù hợp.
- Tổng hợp/downsample dữ liệu cho dashboard lịch sử dài.
- Tránh regex rộng, group-by trên cardinality cao và join không cần thiết.
- Giới hạn số series và số hàng trả về; dùng pagination/chunking cho kết quả lớn.
- Tránh nhiều panel chạy query gần giống nhau với refresh interval quá ngắn.
- Với query lặp lại, cân nhắc materialized/rollup dataset hoặc task phù hợp thế hệ InfluxDB.

Ví dụ InfluxQL có time range và predicate rõ ràng:

~~~sql
SELECT mean("temperature_c")
FROM "sensor_readings"
WHERE time >= now() - 1h
  AND "site" = 'plant-a'
GROUP BY time(1m), "device"
FILL(none)
~~~

Ví dụ Flux trong InfluxDB 2.x:

~~~flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "sensor_readings")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "plant-a")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
~~~

Ví dụ SQL trong InfluxDB 3:

~~~sql
SELECT
  date_bin(INTERVAL '1 minute', time) AS minute,
  device,
  AVG(temperature_c) AS temperature_mean
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'plant-a'
GROUP BY minute, device
ORDER BY minute
~~~

Các ví dụ chỉ minh họa cách thu hẹp phạm vi và tổng hợp. Tên measurement/table, tag/column và cú pháp cần khớp schema/query language của server thực tế.

## 13. Theo dõi query đang chạy và xác định nguồn tiêu thụ

### 13.1. InfluxDB 1.x

`SHOW QUERIES` hiển thị query đang chạy; `KILL QUERY <qid>` dừng một query cụ thể. Kết hợp `log-queries-after` để ghi slow query và các giới hạn coordinator để ngăn query không kiểm soát.

### 13.2. InfluxDB 2.x

Bật Flux query logging khi cần điều tra. Đọc server configuration bằng `influx server-config` hoặc API `/api/v2/config` với operator token để xác nhận giá trị runtime; không chỉ kiểm tra file TOML vì flag/environment variable có thể ghi đè cấu hình file.

### 13.3. InfluxDB 3 Enterprise

Enterprise có system tables để xem thông tin server và query. Ví dụ truy vấn lịch sử gần đây:

~~~sql
SELECT
  id,
  query_text,
  execute_duration,
  end2end_duration,
  max_memory,
  running,
  cancelled
FROM system.queries
ORDER BY issue_time DESC
LIMIT 20
~~~

Có thể kiểm tra thread sử dụng CPU cao:

~~~sql
SELECT *
FROM system.threads
WHERE cpu_usage > 90
ORDER BY cpu_usage DESC
~~~

`system.queries` có thể chứa trạng thái query gần đây và thông tin thời gian thực thi/bộ nhớ; `system.threads` giúp phát hiện thread bão hòa. Quyền truy cập system tables và cột có sẵn phụ thuộc edition/version.

### 13.4. Cảnh báo theo xu hướng

Theo dõi queue wait, số query đang chạy, p95/p99 query latency, query memory peak, OOM, swap, CPU per-thread, disk await, object-store latency, WAL/file count và error/retry. Một giá trị đơn lẻ hiếm khi đủ để kết luận bottleneck; hãy đối chiếu các chỉ số cùng thời điểm.

## 14. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| CPU 100% trên một vài core | Thread pool bị giới hạn, query/parse tập trung | Xem CPU per-thread, runtime thread allocation và query pattern |
| CPU toàn host cao | Query concurrency cao, aggregation nặng, compaction | Giảm query admission tạm thời, xác định query top resource |
| RAM tăng và swap | Query memory không giới hạn, cache/pool quá lớn | Xem query memory, execution pool, cache và container limit |
| OOM kill | Process vượt RAM/cgroup limit | Đối chiếu RSS, peak query memory, kernel OOM log |
| Disk I/O wait cao | WAL/compaction/read cùng tranh chấp | Xem IOPS/await/queue, tách WAL/data nếu phù hợp |
| Disk gần đầy | WAL/TSM/Parquet/Gen0 hoặc log tăng | Kiểm tra retention, compaction, WAL và storage growth |
| Query chờ queue lâu | Concurrency limit thấp hoặc query chạy quá lâu | Xem running queries, queue wait và query plan |
| Query timeout | Query range rộng, scan lớn, memory thiếu | Thu hẹp time range, filter sớm, tăng pool chỉ sau đo |
| Write timeout khi query tăng | Query chiếm CPU/IO dùng chung với ingest | Hạ query concurrency, tách ingest/query node nếu có |
| Object store latency cao | Network RTT, throttling, pool hoặc provider limit | Đo GET/PUT latency, connection pool và retry |
| HTTP 429 ở InfluxDB 3 | Backpressure/WAL buffer hoặc giới hạn admission theo version | Retry có backoff, giảm burst, xem WAL và server metrics |
| Nhiều query giống nhau | Dashboard refresh hoặc ứng dụng gửi trùng | Tăng refresh interval, gom request, cache kết quả ở app |

## 15. Quy trình tuning có kiểm soát

1. Chụp baseline trong tải bình thường và tải cao điểm.
2. Phân loại bottleneck: CPU, RAM, disk, network, query concurrency hay storage engine.
3. Xác định phiên bản/edition và tham số đúng với engine đó.
4. Chọn một thay đổi nhỏ: ví dụ giảm concurrency, đặt query timeout hoặc tăng một cache.
5. Chạy workload đại diện đủ lâu để bao gồm ingest, dashboard và background compaction.
6. So sánh throughput, p95/p99, queue wait, error, CPU/RAM/I/O và dropped data.
7. Giữ thay đổi chỉ khi cải thiện KPI mà không làm xấu durability hoặc ingest SLA.
8. Ghi lại cấu hình cũ/mới và phương án rollback.

Không thay đồng thời CPU threads, memory pool, cache, query concurrency và timeout. Khi nhiều tham số đổi cùng lúc, rất khó biết thay đổi nào tạo ra kết quả.

## 16. Bài lab: giới hạn tài nguyên và query concurrency

Lab dùng instance thử nghiệm, dữ liệu giả lập và dashboard test. Không đặt giới hạn mới trực tiếp trên production khi chưa có kế hoạch rollback.

### Bước 1 — Chuẩn bị workload

Tạo telemetry với nhiều site/device, thời gian ingest liên tục và một số query dashboard ngắn. Tạo thêm query phân tích dài để mô phỏng workload nặng.

### Bước 2 — Ghi baseline

Ghi CPU per-core, RAM available/RSS, swap, disk IOPS/await, network bytes/RTT, write points/s, query p95/p99 và số query đồng thời. Lưu cùng timestamp để đối chiếu.

### Bước 3 — Tạo tải CPU

Chạy đồng thời nhiều query group/aggregate trên time range dài. Quan sát CPU per-thread và query latency. Thu hẹp time range hoặc filter sớm để so sánh mức CPU và thời gian chạy.

### Bước 4 — Tạo áp lực RAM

Chạy query trả nhiều series/intermediate rows trong môi trường lab. Quan sát memory pool, RSS, swap và OOM. Với 2.x, thử giới hạn `query-memory-bytes`; với 3.x, thử execution pool thấp hơn rồi khôi phục cấu hình baseline.

### Bước 5 — Kiểm tra disk

Theo dõi disk latency trong lúc ingest và compaction. Với TSM, quan sát WAL/TSM và cache snapshot; với InfluxDB 3, quan sát WAL, file cache và object-store latency tùy deployment.

### Bước 6 — Giới hạn query concurrency

Trong InfluxDB 1.x/2.x lab, đặt giới hạn query và queue hữu hạn. Trong InfluxDB 3.12+, đặt `--max-concurrent-queries` hoặc dùng runtime API Enterprise. Gửi nhiều query hơn limit, quan sát queue wait, response và tác động lên ingest.

### Bước 7 — Thử timeout và hủy query

Đặt timeout phù hợp cho query lab; thử query vượt timeout và ghi nhận cách server/client phản hồi. Với InfluxDB 1.x, dùng `SHOW QUERIES` và `KILL QUERY` để dừng query thử nghiệm.

### Bước 8 — Thử network/object store

Trong môi trường giả lập, tạo RTT hoặc giới hạn băng thông tới object store. Quan sát query latency, retries và connection pool. Không gây mất kết nối hoặc throttling trên hệ thống production.

### Bước 9 — Báo cáo

Lập bảng trước/sau: version/engine, CPU, RAM, disk latency, network, concurrency, queue wait, query p95/p99, ingest throughput, errors và cấu hình thay đổi. Ghi rõ cấu hình nào được giữ và vì sao.

## 17. Checklist production

- [ ] Đã xác định version, edition và storage engine chính xác.
- [ ] Đã đo CPU per-core/thread thay vì chỉ xem CPU tổng.
- [ ] Đã theo dõi RAM available, process RSS, execution pool, cache, swap và OOM.
- [ ] Đã đo disk IOPS, latency/await, queue depth, dung lượng và inode.
- [ ] Đã theo dõi network throughput, RTT, retransmit và object-store latency.
- [ ] Đã phân loại workload write-heavy, query-heavy, mixed hoặc burst.
- [ ] Query time range, predicate, projection và aggregation được tối ưu.
- [ ] InfluxDB 1.x có giới hạn InfluxQL và Flux riêng khi cần.
- [ ] InfluxDB 2.x có query concurrency, per-query memory, total memory và queue phù hợp.
- [ ] InfluxDB 3.12+ có query concurrency limit và queue được kiểm tra theo version.
- [ ] Enterprise runtime query concurrency API chỉ dùng trên Enterprise.
- [ ] Execution memory pool và file cache có headroom cho OS/WAL/background tasks.
- [ ] IO/DataFusion threads phù hợp storage engine và licensed core count.
- [ ] WAL/TSM/Parquet/object storage và compaction backlog được theo dõi.
- [ ] Timeout, queue và admission limit phù hợp SLA; không để mặc định unlimited mà không đánh giá.
- [ ] Dashboard không tạo quá nhiều query trùng hoặc refresh quá nhanh.
- [ ] Có benchmark đại diện và thay một tham số mỗi lần.
- [ ] Có phương án rollback và người chịu trách nhiệm khi áp dụng thay đổi.

## 18. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 1 OSS — Hardware sizing guidelines](https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/): CPU/RAM/IOPS, query complexity, SSD và tách WAL/data.
2. [InfluxDB 1 OSS — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/): coordinator, Flux controller, HTTP connection/write limits và timeout.
3. [InfluxDB 1 OSS — InfluxQL query management](https://docs.influxdata.com/influxdb/v1/troubleshooting/query_management/): SHOW QUERIES, KILL QUERY và giới hạn query.
4. [InfluxDB OSS 2.x — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): query concurrency, memory, queue, storage cache và Flux logging.
5. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/): CPU threads, execution memory, cache, WAL và resource monitoring.
6. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): max concurrent queries, memory pool, HTTP và resource limits.
7. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): thread allocation, memory, cache, storage engine và workload modes.
8. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): query concurrency, memory pool và thread settings.
9. [InfluxDB 3 Enterprise — Server information API](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/): đọc/đổi/reset query concurrency limit lúc runtime.
10. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/performance-preview/monitor/): system tables và query history.
11. [InfluxDB 3 Enterprise — Configure cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/): ingest/query nodes và scale cluster.
12. [InfluxDB 3 Core — System Metrics plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/system-metrics/): thu thập CPU, RAM, disk và network metrics.

**Ghi nhớ:** CPU cần được nhìn theo từng thread; RAM phải chia ngân sách giữa query, cache, WAL và OS; disk cần đo IOPS/latency chứ không chỉ dung lượng; network phải theo dõi RTT và object-store latency; query concurrency phải được đặt cùng memory budget và queue. Cấu hình đúng phụ thuộc phiên bản, edition, storage engine và workload. Đo trước, đổi từng tham số, kiểm chứng lại và giữ headroom cho ingest, query, compaction và recovery.
