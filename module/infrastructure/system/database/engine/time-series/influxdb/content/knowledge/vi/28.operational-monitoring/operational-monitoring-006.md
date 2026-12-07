# Theo dõi object storage, Parquet, cache và catalog trong InfluxDB 3

> **Chương:** Giám sát vận hành  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Theo dõi lớp lưu trữ và metadata của InfluxDB 3: object storage, Parquet files, file cache, catalog, WAL và compaction. Bài phân biệt InfluxDB 3 Core với Enterprise, Parquet storage engine với upgraded storage engine, đồng thời nêu khác biệt đáng chú ý từ 3.11, 3.12 và 3.12.3.

## 1. Vì sao phải giám sát storage và metadata riêng?

Trong InfluxDB 3, dữ liệu time-series và metadata không chỉ nằm trong một thư mục database duy nhất. Dữ liệu đi qua write buffer/WAL, sau đó được tổ chức thành file lưu trữ; query đọc file từ cache hoặc object storage. Catalog giữ thông tin về database, table, schema và node. Khi dùng Enterprise upgraded storage engine, còn có snapshot, Gen0 files, run sets, checkpoint và compaction indexes.

Một server vẫn có thể nhận write nhưng query lịch sử chậm nếu object storage phản hồi chậm, Parquet file quá nhỏ/nhiều, cache liên tục miss hoặc compactor không theo kịp. Một dashboard query chậm không nhất thiết do CPU; có thể do catalog lookup, file listing hoặc nhiều GET tới object store.

| Lớp | Vai trò | Dấu hiệu cần quan sát |
| --- | --- | --- |
| Object storage | Lưu dữ liệu bền vững và catalog state | GET/PUT/LIST latency, lỗi, throttling, bytes, request rate |
| Parquet / storage files | Chứa dữ liệu đã persist hoặc compact | File count, size, row count, time range, số file mỗi query |
| File cache | Giữ file thường truy cập trong RAM | Hit/miss rate, cache budget, eviction, query cache errors |
| Catalog | Metadata database, table, schema, node và trạng thái cluster | Node state, catalog sync, schema/table visibility, checkpoint/log health |
| WAL / snapshot / compaction | Đệm write và tổ chức file ở nền | WAL count/size, snapshot growth, Gen0 count, compaction lag |

Không gộp các lớp thành một chỉ số “storage usage”. Dung lượng bucket tăng có thể bình thường, nhưng số lượng file tăng nhanh hoặc catalog không đồng bộ có thể là dấu hiệu vận hành cần xử lý.

## 2. Xác định phiên bản và storage engine trước khi đọc metrics

InfluxDB 3 Core sử dụng Parquet storage engine. InfluxDB 3 Enterprise có thể chạy Parquet engine hoặc upgraded storage engine.

| Triển khai | Storage engine | Cách giám sát phù hợp |
| --- | --- | --- |
| InfluxDB 3 Core | Parquet | system.parquet_files, information_schema, file cache, object store và WAL |
| Enterprise cluster khởi tạo trên 3.10 trở về trước, chưa upgrade | Parquet | Parquet files, cache và object storage; không giả định có bảng system.pt_* |
| Enterprise cluster mới từ 3.11+ | Upgraded storage engine | system.pt_ingest_*, system.pt_compaction_*, system.pt_storage_* cùng cache/object store |
| Enterprise cluster cũ đã upgrade | Upgraded engine hoặc hybrid trong lúc migration | Đọc engine mode từ catalog và theo dõi migration/hybrid nếu còn áp dụng |

Nâng binary lên 3.11 không tự động chuyển mọi cluster Parquet cũ sang upgraded engine. Cluster mới mặc định dùng upgraded engine; cluster cũ giữ engine đã ghi trong catalog cho tới khi thực hiện migration bằng --upgrade-pacha-tree. Không chọn bảng giám sát chỉ dựa vào version của binary.

Trước mỗi lần điều tra, ghi lại version đầy đủ, edition Core/Enterprise, storage engine thực tế, object store đang dùng, node mode và database/table/time range đang quan sát.

## 3. Hiểu đường đi dữ liệu và metadata

### 3.1. Core và Parquet engine

~~~text
Write request
    |
    v
Validate + in-memory write buffer
    |
    v
WAL in object storage
    |
    v
Queryable recent-data buffer
    |
    v
Parquet persistence
    |
    v
Object storage (long-term files)
    |
    v
In-memory file cache
    |
    v
Query engine
~~~

Trong tài liệu hiện hành, WAL được flush theo chu kỳ mặc định 1 giây; dữ liệu cũ hơn được persist thành Parquet theo chu kỳ mặc định 10 phút. Các khoảng mặc định có thể thay đổi theo version/configuration. WAL là lớp durability trước khi dữ liệu được tổ chức vào file dài hạn; file cache là lớp tăng tốc query, không phải bản sao dữ liệu bền vững.

### 3.2. Enterprise upgraded storage engine

~~~text
Write buffer -> WAL -> Snapshot -> Gen0 files
                              |
                              v
                 Compaction / run sets / levels
                              |
                              v
              Published checkpoints and indexes
                              |
                              v
               Object storage + query file cache
~~~

Upgraded engine dùng snapshot và Gen0 trước khi compaction tạo file/run set ở các cấp cao hơn. Vì vậy, system.pt_* cung cấp góc nhìn vận hành mà system.parquet_files không thay thế được.

### 3.3. Catalog là metadata store

Catalog theo dõi database, table, schema và node. Catalog được persist trong object storage, độc lập với process/container/host. Khi node khởi động lại, catalog là nguồn để xác định node identity/state và metadata của cluster.

Dữ liệu Parquet/WAL và catalog có vai trò khác nhau. Bucket còn đầy Parquet files không có nghĩa catalog đang khỏe; catalog đọc được cũng không đảm bảo query nhanh nếu file store, cache hoặc compaction có vấn đề.

## 4. Object storage: kiểm tra tính sẵn sàng và consistency

### 4.1. Provider được hỗ trợ

InfluxDB 3 hỗ trợ local filesystem qua object store file, Amazon S3 và API tương thích S3 như MinIO, Google Cloud Storage và Azure Blob Storage. Với cloud object store, latency và request quota của provider trở thành một phần của query/write path.

### 4.2. Consistency semantics là yêu cầu bắt buộc

InfluxDB 3 Core và Enterprise dựa vào các semantics sau của object store, đặc biệt cho catalog:

1. **Strong read-after-write:** GET ngay sau PUT thành công phải thấy object mới.
2. **Strong list-after-write:** LIST ngay sau PUT thành công phải trả về key vừa tạo.
3. **Conditional PUT / PUT-if-not-exists:** các lần tạo đồng thời cùng key phải được serialize; một request thành công, request còn lại nhận AlreadyExists.

Backend không bảo đảm các semantics này có thể gây catalog split-brain, stale reads khi node startup hoặc node-state warnings. Không đánh giá object store chỉ bằng tốc độ tải file; cần xác nhận consistency contract của provider hoặc S3-compatible implementation.

### 4.3. Các chỉ số object store cần theo dõi

| Chỉ số | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| GET latency p50/p95/p99 | Thời gian đọc Parquet/WAL/catalog | Tăng cùng query latency hoặc replica catch-up |
| PUT latency và lỗi | Ghi WAL, Parquet, snapshot, catalog | Retry, timeout hoặc 5xx tăng |
| LIST latency | Liệt kê object khi startup/metadata scan | Startup chậm, catalog scan kéo dài |
| Request count | Khối lượng GET/PUT/LIST | Tăng bất thường theo table/file count |
| 4xx/5xx và throttling | Quyền truy cập, quota hoặc service errors | Retry, write/query errors tăng |
| Bytes in/out | Throughput dữ liệu | Network/region bandwidth bão hòa |
| Storage capacity/cost | Dung lượng và chi phí lưu trữ | Tăng nhanh hơn ingest/retention dự kiến |
| Connection utilization | Sử dụng connection pool | Request phải chờ hoặc pool liên tục đầy |

Với AWS, dùng CloudWatch/S3 request metrics và server-side request logs theo policy của bucket. Với GCS/Azure, dùng metrics/logs của bucket/container tương ứng. Các provider không nhất thiết cung cấp cùng tên metric; map chúng vào nhóm GET/PUT/LIST, latency, errors, throttling và bytes.

### 4.4. Cấu hình connection và retry

| Tùy chọn | Tác dụng | Default trong tài liệu hiện hành |
| --- | --- | --- |
| --object-store-connection-limit | Giới hạn connection tới network-based object store | 16 |
| --object-store-request-timeout | Timeout mỗi request object store | 30s |
| --object-store-max-retries | Số lần retry tối đa | Kiểm tra effective config theo version |
| --object-store-retry-timeout | Tổng thời gian cho phép retry | Kiểm tra effective config theo version |
| --object-store-http2-only | Ép dùng HTTP/2 với network object store | Tắt nếu không cấu hình |

Không tăng connection limit để xử lý mọi trường hợp chậm. Nếu provider throttling, tăng concurrency có thể làm tình hình xấu hơn. Đối chiếu request latency, 429/5xx, connection pool, retry và quota provider trước khi thay đổi.

Ví dụ option cho S3:

~~~bash
influxdb3 serve \
  --node-id=node0 \
  --object-store=s3 \
  --bucket=telemetry-archive \
  --aws-default-region=ap-southeast-1 \
  --object-store-connection-limit=32 \
  --object-store-request-timeout=30s
~~~

Đây là ví dụ option, không phải cấu hình production hoàn chỉnh. Dùng IAM role/credential mechanism phù hợp môi trường; không ghi access key vào script hoặc log.

## 5. Theo dõi Parquet files trong Core và Parquet engine

### 5.1. system.parquet_files

InfluxDB 3 Core và các triển khai dùng Parquet engine cung cấp system table system.parquet_files. Bảng này cho phép xem metadata file, bao gồm table name, size bytes và row count trong các phiên bản có các cột đó.

Dùng CLI để xem một số file:

~~~bash
influxdb3 show system \
  --database telemetry \
  table parquet_files
~~~

Chỉ lấy các cột cần thiết:

~~~bash
influxdb3 show system \
  --database telemetry \
  table \
  --select table_name,size_bytes,row_count \
  parquet_files
~~~

Có thể sắp xếp theo kích thước và số dòng:

~~~bash
influxdb3 show system \
  --database telemetry \
  table \
  --order-by size_bytes,row_count \
  parquet_files
~~~

### 5.2. Tổng hợp file theo table

Trong Core/Parquet engine, có thể dùng SQL để tìm table có nhiều file hoặc chiếm nhiều dung lượng:

~~~sql
SELECT
  table_name,
  COUNT(*) AS file_count,
  SUM(size_bytes) AS total_bytes,
  SUM(row_count) AS total_rows
FROM system.parquet_files
GROUP BY table_name
ORDER BY total_bytes DESC;
~~~

Nếu một version không có cột được query, kiểm tra schema trước khi sửa dashboard:

~~~sql
SELECT column_name, data_type, ordinal_position
FROM information_schema.columns
WHERE table_schema = 'system'
  AND table_name = 'parquet_files'
ORDER BY ordinal_position;
~~~

Không hard-code toàn bộ cột system.parquet_files cho mọi release. Tài liệu CLI hiện hành minh họa table_name, size_bytes, row_count; introspection qua information_schema.columns là cách an toàn khi nâng version.

### 5.3. Đọc các chỉ số file

- **File count:** nhiều file nhỏ làm tăng metadata, planning, GET requests và chi phí compaction.
- **Total bytes:** phản ánh dung lượng Parquet đang được quan sát; đối chiếu với provider bucket size.
- **Rows per file:** file có ít rows có thể cho thấy ingest phân mảnh hoặc compaction chưa gom đủ.
- **Size distribution:** file rất nhỏ xen kẽ file lớn có thể gây query fan-out hoặc cache pressure.
- **Time range:** xác định file có nằm trong khoảng dữ liệu mà dashboard/query thường đọc không.

File count tăng sau ingest là bình thường. Cần cảnh báo khi file count tăng liên tục nhưng compaction không giảm backlog, query phải mở quá nhiều file hoặc object-store GET rate tăng bất thường.

### 5.4. Query file limit trong Core

InfluxDB 3 Core có --query-file-limit; default được tài liệu hiện hành ghi là 432. Với --gen1-duration=10m mặc định, con số này tương đương khoảng 72 giờ file windows trong trường hợp thuận lợi, nhưng thực tế có thể ít hơn tùy thời điểm dữ liệu được ingest vào từng block.

Tăng query-file-limit cho phép query đọc nhiều Parquet files hơn, nhưng có thể làm query chậm, tăng RAM và số object-store GET requests (tài liệu cảnh báo có thể tới hai GET mỗi file), đồng thời tăng nguy cơ process bị OOM.

Giữ default và thu hẹp time range nếu có thể. Enterprise Parquet engine có compaction để tổ chức lại file phục vụ query lịch sử dài.

## 6. Enterprise upgraded engine: theo dõi WAL, Gen0 và compaction

Các bảng system.pt_* được cung cấp cho upgraded storage engine, mặc định ở cluster Enterprise mới từ 3.11+. Không dùng chúng để kết luận tình trạng cluster vẫn đang chạy Parquet engine.

### 6.1. WAL files

system.pt_ingest_wal hiển thị WAL files và shard:

| Cột | Ý nghĩa |
| --- | --- |
| wal_file_id | ID WAL file |
| node_id, node_name | Ingest node sở hữu file |
| shard_start_time, shard_duration_seconds | Cửa sổ shard |
| min_time, max_time | Phạm vi timestamp |
| row_count, size_bytes | Số dòng và dung lượng |
| is_merged | WAL file đã được merge hay chưa |

Ví dụ tìm WAL chưa merge:

~~~sql
SELECT
  node_id,
  COUNT(*) AS unmerged_files,
  SUM(size_bytes) AS unmerged_bytes,
  SUM(row_count) AS unmerged_rows
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id
ORDER BY unmerged_bytes DESC;
~~~

WAL chưa merge tăng liên tục có thể báo compaction/snapshot pipeline không theo kịp ingest. Đối chiếu với compaction lag và deferred snapshots trước khi tăng flush concurrency.

### 6.2. Gen0 files

system.pt_ingest_files cung cấp metadata Gen0: file_id, node_id, node_name, generation, min_time, max_time, row_count, size_bytes và has_bloom_filter.

~~~sql
SELECT
  node_id,
  generation,
  COUNT(*) AS file_count,
  SUM(size_bytes) AS total_bytes,
  SUM(row_count) AS total_rows
FROM system.pt_ingest_files
GROUP BY node_id, generation
ORDER BY node_id, generation;
~~~

Lưu ý từ v3.12.1: sau restart, system.pt_ingest_files liệt kê file thuộc snapshot manifest mới nhất của node cộng với snapshot tạo từ khi node khởi động. Nó không nhất thiết liệt kê mọi file thuộc manifest cũ. Không coi bảng này là inventory lịch sử đầy đủ sau restart.

### 6.3. Compaction state

| System table | Nội dung | Dấu hiệu cần chú ý |
| --- | --- | --- |
| system.pt_compaction_active_jobs | Job đang chạy, plan, state, shard và số slice hoàn thành | Job đứng lâu, completed slices không tăng |
| system.pt_compaction_ingest_nodes | Compaction lag theo ingest node | compaction_lag tăng hoặc deferred_snapshot_count khác 0 |
| system.pt_compaction_nodes | Trạng thái compactor nodes | Node không hoạt động hoặc mất khỏi cluster |
| system.pt_compaction_run_sets | Công việc compaction đang chờ theo time window/shard | Run set count tăng liên tục |
| system.pt_compaction_deferred_snapshots | Snapshot chưa compact được | Danh sách tăng; xem error_message |
| system.pt_shards | Time-window shards và trạng thái active | Shard không active ngoài dự kiến |
| system.pt_compaction_files | Metadata file sau compaction | level, size_bytes, row_count |
| system.pt_storage_snapshots | Snapshot lấy từ WAL | gen0_file_count, total_size_bytes tăng kéo dài |
| system.pt_storage_checkpoints | Durable checkpoint metadata | is_latest, window_count |
| system.pt_storage_run_set_indexes | Index files của run set | size_bytes, last_modified bất thường |

Ví dụ kiểm tra ingest nodes có deferred snapshots:

~~~sql
SELECT node_id, compaction_lag, seen_lag, deferred_snapshot_count
FROM system.pt_compaction_ingest_nodes
WHERE deferred_snapshot_count > 0
ORDER BY compaction_lag DESC;
~~~

Ví dụ xem snapshot metadata:

~~~sql
SELECT gen0_file_count, total_size_bytes
FROM system.pt_storage_snapshots
ORDER BY total_size_bytes DESC
LIMIT 20;
~~~

Khi không chắc schema của một system table theo version, bắt đầu bằng SELECT * ... LIMIT 20 hoặc introspect information_schema.columns. Các bảng mới có thể được bổ sung qua release notes.

## 7. File cache: hit rate, budget và eviction

### 7.1. Cache làm gì?

File cache giữ data files thường được query trong memory, giúp giảm object-store reads và query latency. Cache không phải bản lưu dữ liệu bền vững và không thay thế object store. Cache miss không có nghĩa dữ liệu bị mất; query sẽ phải đọc file từ storage backend.

Phân biệt:

- **File cache:** cache data files như Parquet hoặc file của upgraded engine.
- **Table index cache:** cache metadata/index phục vụ tìm table/column.
- **Last-value cache (LVC):** tăng tốc query lấy giá trị gần nhất.
- **Distinct-value cache (DVC):** tăng tốc truy vấn distinct/tag values.

Các cache này có mục đích và eviction riêng; không gộp hit rate hoặc memory budget của chúng thành một metric duy nhất.

### 7.2. Theo dõi cache hit/miss

Với upgraded storage engine, tài liệu Enterprise dùng các ngưỡng tham khảo:

| Metric | Tốt | Cảnh báo | Hướng xử lý |
| --- | ---: | ---: | --- |
| File cache hit rate | Trên 80% | Dưới 60% | Kiểm tra working set, cache size và recency |
| Cache miss rate trong cache_stats | Dưới khoảng 40% | Trên 40% | Xem query truy cập ngẫu nhiên hoặc cache quá nhỏ |
| Rows read / rows returned | Dưới 100:1 | Trên 1000:1 | Tăng predicate selectivity, xem query range |

cache_stats xuất hiện trong query telemetry endpoint của Enterprise. Khi xây dashboard, xác nhận tên field và endpoint theo version đang chạy; không giả định mọi bản Core/Enterprise có cùng telemetry payload.

### 7.3. Các tùy chọn file cache

| Tùy chọn | Ý nghĩa |
| --- | --- |
| --file-cache-size | Tổng budget cache dữ liệu |
| --file-cache-recency | Chỉ cache file có data trong cửa sổ thời gian gần đây |
| --file-cache-preload | Cách preload file gần đây trên node không compaction |
| --file-cache-evict-after | Evict file không được đọc trong khoảng thời gian |
| --disable-file-cache | Tắt cache data files |

Các khác biệt version đáng chú ý:

- InfluxDB 3 Core Parquet engine: --file-cache-size mặc định 20% RAM theo config reference hiện hành; --file-cache-recency mặc định 5 giờ.
- Enterprise Parquet engine: file cache cũng dùng budget Parquet cache; kiểm tra config theo bản cài.
- Enterprise upgraded engine: từ 3.12.3+, default --file-cache-size phụ thuộc RAM node (30–60%); trước đó là 20%. Trong hybrid query, budget có thể chia 50/50 giữa Parquet cache và upgraded-engine file cache.
- Từ 3.11.6, upgraded engine áp dụng hard cache limit; budget tính cả cached files và files đang mở bởi query.
- --file-cache-recency mặc định 3 ngày trong upgraded-engine reference hiện hành; --file-cache-evict-after mặc định 24 giờ.
- --file-cache-preload=recent preload file mới ở startup và sau mỗi compaction checkpoint; skip-startup cho node phục vụ query sớm hơn nhưng query ban đầu có thể đọc object storage chậm hơn. Tùy chọn preload này có từ 3.12.3.

### 7.4. Cache budget exhausted

Khi hard cache budget không đủ:

- Query có thể lỗi file access cache budget exhausted.
- Query có thể lỗi file larger than the file access cache budget.
- Flight/gRPC client nhận RESOURCE_EXHAUSTED.
- Với HTTP CSV/JSON/JSONL, trước 3.12.1 response có thể trả HTTP 200 rồi kết thúc sớm; từ 3.12.1, lỗi trước row đầu tiên trả HTTP 429, còn lỗi sau khi stream đã bắt đầu vẫn có thể kết thúc response sớm.

Đây là lỗi budget cache, không phải bằng chứng object store bị mất file. Đối chiếu file size, query concurrency, compaction backlog và cache allocation.

### 7.5. Ingest node và query node

Dedicated ingest node không cần cache data files nếu không phục vụ query. Tài liệu khuyến nghị đặt rõ --file-cache-size=0b hoặc --disable-file-cache; chế độ --mode=ingest không tự động tắt cache.

Query node cần cache phù hợp working set và số query đồng thời. Không tăng file cache vô hạn: trong upgraded engine, file cache, execution memory pool và replica buffer cùng chia sẻ RAM. Nếu tăng cache, đánh giá giảm pool khác hoặc tăng RAM node.

Ví dụ:

~~~bash
# Dedicated ingest node
influxdb3 serve \
  --mode=ingest \
  --file-cache-size=0b \
  --node-id=ingest-01 \
  --object-store=s3 \
  --bucket=telemetry-archive

# Query node example
influxdb3 serve \
  --mode=query \
  --file-cache-size=8GB \
  --file-cache-recency=24h \
  --node-id=query-01 \
  --object-store=s3 \
  --bucket=telemetry-archive
~~~

Đây là ví dụ option cho Enterprise cluster, cần các tham số cluster/authentication/network khác theo deployment.

## 8. Table index, Last Value Cache và Distinct Value Cache

InfluxDB 3 có các system tables system.last_caches và system.distinct_caches để kiểm tra cache definitions/metadata. Chúng không phải cùng một thứ với system.parquet_files.

Các tùy chọn thường cần biết:

- --table-index-cache-max-entries: giới hạn entry của table index cache; default 1000.
- --table-index-cache-concurrency-limit: giới hạn concurrency cho thao tác table index cache; default 8.
- --last-cache-eviction-interval: chu kỳ loại bỏ entry Last-N-Value hết hạn; default 10 giây.
- --distinct-cache-eviction-interval: chu kỳ eviction distinct-value cache; default 10 giây.
- --last-value-cache-disable-from-history và --distinct-value-cache-disable-from-history: kiểm soát việc populate cache từ dữ liệu lịch sử; dữ liệu WAL vẫn có thể populate cache.

Khi query last() hoặc distinct values chậm, kiểm tra cache tương ứng, định nghĩa cache, freshness và eviction trước khi tăng file cache. File cache chỉ giữ data files; nó không tự tạo Last Value Cache hoặc Distinct Value Cache.

~~~sql
SELECT * FROM system.last_caches LIMIT 20;

SELECT * FROM system.distinct_caches LIMIT 20;
~~~

Tên cột và khả năng truy vấn có thể thay đổi theo version; introspect schema trước khi đưa query vào dashboard dài hạn.

## 9. Catalog và schema: kiểm tra metadata có nhất quán không

### 9.1. Các schema trong system catalog

Khi chạy SHOW TABLES, kết quả có thể chứa:

| table_schema | Nội dung |
| --- | --- |
| iox | Table do người dùng tạo |
| system | System tables của server; một số bảng là trạng thái ephemeral trong memory |
| information_schema | View mô tả schema như tables, columns, schemata và DataFusion settings |

Ví dụ liệt kê table:

~~~sql
SHOW TABLES;
~~~

Ví dụ xem schema:

~~~sql
SELECT table_schema, table_name, column_name, data_type, ordinal_position
FROM information_schema.columns
WHERE table_schema IN ('iox', 'system')
ORDER BY table_schema, table_name, ordinal_position;
~~~

system.queries phản ánh query history/ephemeral state; không coi đây là catalog backup hoặc lịch sử lâu dài. Dùng information_schema để kiểm tra table/column hiện đang được server nhận diện.

### 9.2. Enterprise node catalog

Trong Enterprise, mỗi server process đăng ký node vào catalog. Có thể xem trạng thái bằng:

~~~bash
influxdb3 show nodes
~~~

Hoặc query _internal:

~~~sql
SELECT node_id, mode, state, updated_at
FROM system.nodes
ORDER BY node_id;
~~~

Các trạng thái thường gặp gồm running, stopping, stopped và removing. Node mới khởi động đăng ký catalog; node dừng graceful có thể cần hoàn tất final snapshot trước khi ở trạng thái stopped. Đối chiếu state với service health, node mode và thời điểm restart.

### 9.3. Catalog sync

Enterprise có --catalog-sync-interval; default trong config reference hiện hành là 1 giây. Nếu node khác vừa thay đổi state, cho phép qua một chu kỳ sync trước khi kết luận metadata không đồng bộ. Nếu state vẫn khác nhau, kiểm tra object store consistency, lỗi catalog read/write và log node.

### 9.4. Vì sao table count là một chỉ số vận hành?

Nhiều table có thể giúp query engine xác định file liên quan nhanh hơn khi mỗi table chứa nhóm tags/fields tập trung. Nhưng nhiều table cũng tạo thêm PUT vào object storage khi persist, thêm file và thêm việc cho compactor. Theo dõi số database/table, tốc độ tạo table mới, columns/table, Parquet/Gen0 files, object-store PUT rate và compaction backlog.

Đừng tạo một table cho từng device nếu một table với tags/dimensions phù hợp đã đáp ứng truy vấn. InfluxDB 3 Enterprise hiện nêu mức 500 columns/table là giới hạn an toàn được xác định để duy trì performance/stability; schema rộng vượt ngưỡng có thể làm tăng tài nguyên và giảm hiệu năng.

## 10. Catalog files và backup/upgrade safety

Catalog là metadata có giá trị vận hành cao; không xóa thủ công object trong catalog prefix để “dọn rác”.

Trong Core, object store giữ node state, catalog checkpoint/log, WAL, snapshots và Parquet files. Backup thủ công phải giữ thứ tự nhất quán; tài liệu Core khuyến nghị copy snapshots, dbs, WAL, catalog, rồi catalog checkpoint. Core không có built-in backup/restore command trong hướng dẫn hiện hành.

Trong Enterprise:

- Cluster dùng upgraded storage engine có built-in backup/restore qua influxdb3 CLI, thực hiện trên node có compaction.
- Cluster còn Parquet engine cần theo manual object-storage backup procedure.
- Trước upgrade lên 3.12, backup catalog. Catalog record mới của 3.12 không đọc được bởi 3.11.x; rollback về 3.11.x cần restore catalog backup.

Backup monitoring nên kiểm tra snapshot/catalog/WAL/Parquet objects đã được copy đầy đủ và có thể restore theo đúng procedure. Một bản sao bucket không được xác nhận consistency chưa phải là backup có thể phục hồi.

## 11. Các chỉ số và ngưỡng cảnh báo cho upgraded storage engine

Tài liệu Enterprise đưa ra các ngưỡng tham khảo cho cluster dùng upgraded storage engine:

| Chỉ số | Tốt | Cảnh báo | Điều tra |
| --- | ---: | ---: | --- |
| File cache hit rate | >80% | <60% | file-cache-size, recency, working set |
| Rows read / rows returned | <100:1 | >1000:1 | Predicate, time range, query shape |
| WAL file count | <50 | >100 | WAL flush concurrency, ingest/compaction |
| Gen0 file count | <100 | >200 | Compactor input budget, write rate, snapshot size |

Các ngưỡng này dành cho upgraded storage engine, không áp dụng máy móc cho Core Parquet engine hoặc Enterprise cluster vẫn ở Parquet mode. Dùng baseline theo node, workload và retention của chính hệ thống.

Ngoài ra nên cảnh báo object store GET/PUT/LIST p95 tăng hoặc 5xx/throttling xuất hiện; system.pt_compaction_ingest_nodes.deferred_snapshot_count lớn hơn 0 kéo dài; system.pt_compaction_deferred_snapshots tăng; system.pt_compaction_run_sets tăng liên tục; file cache budget errors; node catalog state không phải running ngoài kế hoạch; Parquet file count/size tăng nhanh hơn compaction và retention dự kiến.

## 12. Truy vấn mẫu để vận hành

### 12.1. Kiểm tra table/schema

~~~sql
SHOW TABLES;

SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'system'
ORDER BY table_name, ordinal_position;
~~~

### 12.2. Kiểm tra Parquet inventory

~~~sql
SELECT
  table_name,
  COUNT(*) AS file_count,
  SUM(size_bytes) AS total_bytes,
  SUM(row_count) AS total_rows
FROM system.parquet_files
GROUP BY table_name
ORDER BY total_bytes DESC;
~~~

Chỉ dùng query này cho engine/version có các cột trên; xác nhận qua information_schema.columns trước khi triển khai.

### 12.3. Kiểm tra upgraded engine WAL và Gen0

~~~sql
SELECT node_id, COUNT(*) AS unmerged_wal_files, SUM(size_bytes) AS unmerged_bytes
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id
ORDER BY unmerged_bytes DESC;

SELECT generation, COUNT(*) AS file_count, SUM(size_bytes) AS total_bytes
FROM system.pt_ingest_files
GROUP BY generation
ORDER BY generation;
~~~

### 12.4. Kiểm tra compaction lag

~~~sql
SELECT node_id, compaction_lag, seen_lag, deferred_snapshot_count
FROM system.pt_compaction_ingest_nodes
ORDER BY compaction_lag DESC;

SELECT *
FROM system.pt_compaction_deferred_snapshots
LIMIT 20;
~~~

### 12.5. Kiểm tra node và catalog state

~~~sql
SELECT node_id, mode, state, updated_at
FROM system.nodes
ORDER BY node_id;
~~~

system.nodes là ví dụ cho Enterprise _internal database. Core single-node không có cùng cluster node inventory; dùng thông tin process/health và information_schema tương ứng.

## 13. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Query lịch sử chậm, GET tăng | Query phải mở nhiều Parquet files | system.parquet_files, query range, file count, compaction |
| File count tăng không giảm | Compactor chậm hoặc nhiều table/file nhỏ | pt_compaction_run_sets, active jobs, deferred snapshots |
| Gen0 tăng liên tục | Ingest vượt khả năng snapshot/compaction | pt_ingest_wal, snapshot size/duration, compactor budget |
| Cache miss cao | Cache nhỏ, recency hẹp hoặc truy cập dữ liệu ngẫu nhiên | cache_stats, file-cache-size, recency, query pattern |
| Cache budget exhausted | Budget hard limit nhỏ hơn files đang mở/cached | File size, query concurrency, compaction backlog, cache budget |
| Node thấy schema/table cũ | Catalog sync hoặc object store consistency có vấn đề | system.nodes, catalog sync, GET/LIST/conditional PUT |
| Node startup chậm | Catalog/log/checkpoint hoặc object listing chậm | Object-store LIST latency, catalog state, provider errors |
| Catalog split-brain/stale state | Backend không đáp ứng strong consistency/conditional PUT | Object store contract, request logs, node state |
| Storage cost tăng nhanh | PUT/GET tăng, nhiều table hoặc file nhỏ | Table count, file count, bytes, request metrics và retention |
| Query 429/RESOURCE_EXHAUSTED | Cache budget hoặc resource admission bị chạm | Đọc response/error cụ thể, file cache và query concurrency |
| Query node trả dữ liệu stale | WAL replication/catch-up bị chậm | replication interval, replica concurrency/queue, object-store latency |

Không xóa Parquet/WAL/catalog objects thủ công để xử lý file count. Dùng compaction, retention, backup/restore và lệnh quản trị được tài liệu hóa.

## 14. Quy trình điều tra storage incident

1. Ghi version, edition, engine mode, node mode và object store provider.
2. Xác định triệu chứng: write, query, startup, cache, catalog hay compaction.
3. Kiểm tra object-store GET/PUT/LIST latency, errors, throttling và network path.
4. Kiểm tra catalog/node state và information_schema để xác nhận metadata đang nhìn thấy.
5. Với Parquet engine, kiểm tra system.parquet_files, file count/size/rows và query-file-limit.
6. Với upgraded engine, kiểm tra WAL, Gen0, snapshot, run set, deferred snapshot và compactor state qua system.pt_*.
7. Kiểm tra cache hit/miss, budget errors, recency và working set.
8. So sánh với ingest rate, query workload, table count và thời điểm deploy/upgrade.
9. Chỉ thay một tham số sau khi xác định bottleneck; ghi lại giá trị cũ và phương án rollback.
10. Sau thay đổi, xác nhận object requests, cache hit rate, file count, compaction lag và query latency trở lại baseline.

## 15. Bài lab: quan sát object storage, Parquet, cache và catalog

Lab dùng InfluxDB 3 Core hoặc Enterprise trong môi trường thử nghiệm, object store riêng và token có quyền đọc system data. Không xóa object hoặc thay storage engine trên production.

### Bước 1 — Xác định engine

Ghi server version, edition, object store và engine mode. Nếu dùng Enterprise, xác định cluster mới trên upgraded engine hay cluster Parquet cũ chưa upgrade.

### Bước 2 — Tạo dữ liệu thử

Ghi telemetry vào một database/table trong vài khoảng thời gian. Tạo đủ data để sinh nhiều Parquet files hoặc Gen0 files; không tạo hàng nghìn table không cần thiết.

### Bước 3 — Xem catalog/schema

Chạy SHOW TABLES, query information_schema.tables và information_schema.columns. Ghi lại table count, column count, schema changes và node state nếu Enterprise.

### Bước 4 — Xem Parquet files

Trên Core/Parquet engine, dùng influxdb3 show system --database telemetry table parquet_files; thống kê file count, size và rows theo table. Đối chiếu với object-store bucket size/request metrics.

### Bước 5 — Xem upgraded storage tables

Trên Enterprise upgraded engine, query system.pt_ingest_wal, system.pt_ingest_files, system.pt_storage_snapshots, system.pt_compaction_run_sets và system.pt_compaction_ingest_nodes. Ghi số WAL chưa merge, Gen0 count, snapshot size và compaction lag.

### Bước 6 — Đo file cache

Chạy query lặp lại trên cùng time range để tạo working set cache. Đo cache hit/miss qua query telemetry endpoint nếu version hỗ trợ. Thay file-cache-recency trong môi trường lab và so sánh; không đổi cache budget khi chưa ghi baseline.

### Bước 7 — Tạo cache pressure

Chạy nhiều query mở các file lớn trong lab để quan sát cache budget. Ghi error response nếu budget bị vượt; xác nhận query concurrency và compaction backlog có ảnh hưởng tới budget hay không.

### Bước 8 — Kiểm tra object store

Theo dõi GET/PUT/LIST, latency, retry và error metrics trên provider. Trong môi trường giả lập, tăng RTT hoặc throttling có kiểm soát để xem query/compaction phản ứng ra sao; không làm trên hệ thống thật.

### Bước 9 — Kiểm tra catalog lifecycle

Trong Enterprise, xem influxdb3 show nodes và system.nodes; quan sát state khi restart một node lab theo quy trình graceful. Không xóa node hoặc catalog entry nếu chưa hiểu lifecycle.

### Bước 10 — Báo cáo

Lập bảng trước/sau gồm version/engine, object-store latency/errors, Parquet/Gen0 file count/size, cache hit/miss, catalog/node state, compaction lag và query latency. Đưa ra một thay đổi được chứng minh bằng số liệu và cách rollback.

## 16. Checklist vận hành production

- [ ] Đã xác định chính xác Core/Enterprise, version và storage engine đang hoạt động.
- [ ] Object store đáp ứng strong read-after-write, list-after-write và conditional PUT.
- [ ] Theo dõi GET/PUT/LIST latency, request rate, errors, throttling, bytes và provider quota.
- [ ] Theo dõi object-store connection pool, request timeout và retry.
- [ ] Có inventory Parquet file count/size/row count theo database/table.
- [ ] query-file-limit và query time range phù hợp số file thực tế.
- [ ] Theo dõi cache hit/miss, budget errors, recency và eviction.
- [ ] Dedicated ingest nodes tắt file cache khi không query.
- [ ] Cache budget có headroom cho query đồng thời và file đang mở.
- [ ] Enterprise upgraded engine theo dõi WAL, Gen0, snapshots, checkpoints và run sets qua system.pt_*.
- [ ] Compaction lag/deferred snapshots được cảnh báo.
- [ ] Catalog/table/schema được kiểm tra qua SHOW TABLES và information_schema.
- [ ] Enterprise theo dõi node state và catalog sync.
- [ ] Không dùng system.pt_* để giám sát cluster vẫn ở Parquet engine.
- [ ] Đã kiểm tra version caveat của system.pt_ingest_files từ 3.12.1.
- [ ] Catalog backup được thực hiện trước upgrade quan trọng; có quy trình restore đúng engine.
- [ ] Không xóa object Parquet/WAL/catalog thủ công.
- [ ] Có dashboard và owner xử lý cảnh báo object store, cache, file growth, compaction và catalog.

## 17. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 3 Core — Configure object storage](https://docs.influxdata.com/influxdb3/core/object-storage/): provider và consistency semantics của object store.
2. [InfluxDB 3 Enterprise — Configure object storage](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/): object storage providers và catalog consistency.
3. [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/): system.parquet_files, system.queries và information_schema.
4. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/): system tables, WAL, Gen0, compaction, snapshot và checkpoint.
5. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): object-store, query-file-limit, cache và connection settings.
6. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/): file cache, WAL, snapshot, Gen0, replication và compactor.
7. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): cache hit-rate, rows-read ratio, WAL/Gen0 thresholds và storage troubleshooting.
8. [InfluxDB 3 Enterprise — Storage engine internals](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/): WAL, Parquet persistence, in-memory cache và upgraded-engine compaction.
9. [InfluxDB 3 Enterprise — Manage node lifecycle](https://docs.influxdata.com/influxdb3/enterprise/admin/node-lifecycle/): catalog node state và lifecycle.
10. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): object layout và backup order.
11. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): backup theo Parquet engine hoặc upgraded engine.
12. [InfluxDB 3 Enterprise — Manage databases](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/): table count, columns và tác động vận hành.

**Ghi nhớ:** Object storage là nơi lưu dữ liệu và catalog state; Parquet file inventory cho biết dữ liệu đã tổ chức ra sao; file cache quyết định bao nhiêu lần query phải quay lại storage; catalog quyết định node/database/table/schema có được nhìn thấy nhất quán hay không. Core và Enterprise có các bảng/engine khác nhau. Luôn xác định đúng engine/version, dùng system tables và provider metrics để tìm bottleneck, rồi mới điều chỉnh cache, compaction hoặc connection settings.
