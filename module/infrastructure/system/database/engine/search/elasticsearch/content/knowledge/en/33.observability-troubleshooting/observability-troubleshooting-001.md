# Cluster Stats, Nodes Stats, Index Stats và các chỉ số thiết yếu

## 1. Vì sao cần quan sát Elasticsearch bằng metrics?

Elasticsearch là hệ thống phân tán. Một request search có thể đi qua node nhận request, coordinating node, nhiều shard trên các data node, rồi quay về node điều phối để tổng hợp kết quả. Một request indexing cũng chịu ảnh hưởng của thread pool, translog, refresh, merge, disk và network.

Vì vậy, khi hệ thống chậm hoặc lỗi, chỉ nhìn một con số như CPU hay cluster health là chưa đủ. Cần biết:

- Cluster có đủ shard hoạt động và node hay không?
- Node nào đang dùng CPU, heap, disk hoặc network bất thường?
- Index nào đang tạo nhiều indexing/search load?
- Thread pool có hàng đợi hoặc request bị reject không?
- Search latency tăng do query, fetch, cache, merge hay resource pressure?
- Disk tăng do document, replica, segment merge hay translog?

Elasticsearch cung cấp ba nhóm Statistics API quan trọng:

1. **Cluster Stats API** (`_cluster/stats`): ảnh chụp tổng quan ở cấp cluster.
2. **Nodes Stats API** (`_nodes/stats`): metrics của từng node.
3. **Index Stats API** (`_stats`): metrics của từng index, shard và field/operation group.

Kết hợp chúng với Cluster Health API, CAT APIs, logs, slow logs và APM để tìm nguyên nhân thay vì chỉ quan sát một metric riêng lẻ.

Bài thuộc chương **Quan sát và xử lý lỗi** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module học cách lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Gọi Cluster Stats, Nodes Stats và Index Stats API.
2. Phân biệt metric tổng quan, metric từng node và metric từng index.
3. Đọc các chỉ số shard, document, segment, store và translog.
4. Theo dõi CPU, memory, JVM heap, GC, disk và network.
5. Phát hiện thread pool queue/rejection và circuit breaker.
6. Hiểu cache hit/miss, indexing/search counters và merge pressure.
7. Tính rate từ cumulative counter và tránh so sánh sai số tuyệt đối.
8. Xây dashboard, alert và quy trình chẩn đoán theo triệu chứng.

## 2. Ba lớp quan sát: cluster, node và index

| API | Phạm vi | Trả lời câu hỏi |
|---|---|---|
| `GET /_cluster/stats` | Toàn cluster | Cluster có bao nhiêu node, shard, document, dung lượng và mapping? |
| `GET /_nodes/stats` | Từng node | Node nào đang chịu CPU, heap, GC, disk, thread pool hoặc indexing/search load? |
| `GET /_stats` | Từng index/shard | Index nào có nhiều document, segment, merge, query hoặc indexing activity? |

Ba API bổ sung cho nhau:

- Cluster Stats cho biết quy mô và tổng quan.
- Nodes Stats giúp tìm node hotspot hoặc node mất cân bằng.
- Index Stats giúp quy workload về index/shard cụ thể.

Ví dụ: CPU toàn cluster tăng. Nodes Stats cho thấy một data node có CPU cao; Index Stats trên các shard của node đó cho thấy một index có search query rate tăng mạnh. Từ đó có thể điều tra query, shard distribution và workload của index thay vì tăng tài nguyên toàn cluster một cách mù quáng.

## 3. Cluster Stats API

Cluster Stats API trả một ảnh chụp thống kê tổng hợp về node và index trong cluster.

```http
GET /_cluster/stats?human=true&pretty=true
```

Một số nhóm thông tin quan trọng:

| Nhóm | Field thường gặp | Ý nghĩa |
|---|---|---|
| Nodes | `nodes.count`, `nodes.versions`, `nodes.roles` | Số node, phiên bản và phân bố role |
| JVM | `nodes.jvm` | Thông tin JVM tổng hợp của các node |
| Indices | `indices.count` | Số index |
| Documents | `indices.docs.count`, `indices.docs.deleted` | Số document live và deleted |
| Store | `indices.store.size_in_bytes` | Dung lượng index store |
| Shards | `indices.shards.total`, `indices.shards.primaries`, `indices.shards.replication` | Số shard và tỷ lệ replica |
| Segments | `indices.segments.count`, `indices.segments.memory_in_bytes` | Số segment và bộ nhớ liên quan |
| Mappings | `indices.mappings` | Độ phức tạp mapping, field count và metadata |

Tên và cấu trúc field có thể khác theo Elasticsearch version. Dùng response thực tế của cluster làm nguồn dữ liệu cho dashboard.

### 3.1. Kiểm tra quy mô cluster

Ví dụ đọc một số trường chính:

```json
{
  "nodes": {
    "count": {
      "total": 6,
      "data": 3,
      "master": 3
    }
  },
  "indices": {
    "count": 120,
    "docs": {
      "count": 8500000,
      "deleted": 12000
    },
    "store": {
      "size_in_bytes": 125000000000
    },
    "shards": {
      "total": 360,
      "primaries": 180,
      "replication": 1
    }
  }
}
```

Đây là response minh họa để giải thích cách đọc, không phải ngưỡng vận hành hay dữ liệu của một cluster thật.

### 3.2. Đọc shard count và replication

- `indices.shards.primaries`: tổng primary shard.
- `indices.shards.total`: tổng primary và replica shard.
- `indices.shards.replication`: thông tin tỷ lệ replica theo response.

Số shard lớn làm tăng metadata, file handle, heap overhead và công việc điều phối. Tuy nhiên, không thể kết luận cluster xấu chỉ từ shard count; cần so sánh kích thước shard, số node data, workload và thời gian recovery.

Nếu cluster có rất nhiều shard nhỏ, xem lại rollover, shard count và index lifecycle. Nếu shard quá lớn, recovery và relocation có thể kéo dài. Mục tiêu là shard sizing phù hợp workload và capacity.

### 3.3. Đọc document count và store size

`docs.count` biểu thị số document đang tồn tại theo thống kê Lucene; `docs.deleted` phản ánh document đã bị đánh dấu xóa nhưng có thể vẫn còn trong segment cho đến khi merge.

`store.size_in_bytes` là dung lượng index store theo cách API tổng hợp. Khi so sánh với disk filesystem, cần nhớ còn có translog, metadata, logs, temporary files và overhead của hệ điều hành.

Không cộng `docs.deleted` vào `docs.count` để tính số document ứng dụng. Cũng không dùng store size làm đại diện duy nhất cho dung lượng còn trống của node.

### 3.4. Khi nào dùng Cluster Stats?

- Báo cáo quy mô cluster hằng ngày.
- Theo dõi số node, index, shard, document và dung lượng.
- Phát hiện shard/segment growth bất thường.
- So sánh cluster trước và sau thay đổi kiến trúc.
- Cung cấp overview cho dashboard vận hành.

Cluster Stats không thay thế Cluster Health. Để biết primary/replica shard đang active, initializing, relocating hay unassigned, gọi:

```http
GET /_cluster/health?pretty=true
```

## 4. Nodes Stats API

Nodes Stats API trả thống kê chi tiết của từng node. Có thể lấy toàn bộ metric hoặc chỉ chọn nhóm cần thiết.

Lấy tất cả nhóm:

```http
GET /_nodes/stats?human=true
```

Chỉ lấy các nhóm thường dùng:

```http
GET /_nodes/stats/os,process,jvm,fs,thread_pool,indices,breaker,transport,http
```

Lấy một node cụ thể:

```http
GET /_nodes/node-01/stats/jvm,process,os,fs,thread_pool
```

Tên node có thể là node ID hoặc tên được API hỗ trợ. Trong automation, ưu tiên node ID hoặc lọc bằng node attributes thay vì giả định tên node không đổi.

## 5. CPU, load average và memory của node

Các metric hệ điều hành giúp phát hiện node bị quá tải.

### 5.1. CPU

Nhóm `os.cpu` thường cung cấp CPU percent và load average. Nhóm `process.cpu` phản ánh CPU time/percent của tiến trình Elasticsearch.

Phân biệt:

- **OS CPU:** mức sử dụng CPU của toàn hệ điều hành trên node.
- **Process CPU:** CPU được tiến trình Elasticsearch sử dụng.
- **Load average:** số lượng công việc runnable hoặc đang chờ tài nguyên CPU theo khoảng thời gian của OS; cách diễn giải phụ thuộc nền tảng.

Nếu OS CPU cao nhưng Elasticsearch process CPU thấp, cần xem process khác, kernel, IO wait hoặc container/host contention. Nếu process CPU cao, xem indexing, search, merge, aggregation, script và GC.

### 5.2. Memory và swap

Nhóm `os.mem` và `os.swap` giúp quan sát bộ nhớ hệ điều hành. Elasticsearch cũng có `process.mem` và JVM heap.

Không đồng nhất:

- Tổng RAM của máy.
- RAM process đang dùng.
- JVM heap đã dùng.
- Page cache của filesystem.

Elasticsearch dựa vào filesystem cache để phục vụ Lucene segments. Dành toàn bộ RAM cho heap có thể làm giảm page cache và khiến search IO chậm.

Swap activity kéo dài có thể gây latency cao. Với node Elasticsearch, cần thiết kế memory/OS để tránh swapping trong vận hành bình thường.

### 5.3. API và metric cần xem

```http
GET /_nodes/stats/os,process
```

| Metric | Diễn giải |
|---|---|
| `os.cpu.percent` | CPU của hệ điều hành |
| `os.cpu.load_average` | Load average |
| `os.mem.used_percent` | Tỷ lệ memory đã dùng theo OS |
| `os.swap` | Swap usage |
| `process.cpu.percent` | CPU của Elasticsearch process |
| `process.mem.resident_in_bytes` | Resident memory của process |
| `process.open_file_descriptors` | File descriptor đang mở |

Một số metric có thể không có trên mọi OS hoặc bị giới hạn trong container. Đối chiếu với host/container metrics khi số liệu không phản ánh đúng thực tế.

## 6. JVM heap và garbage collection

JVM heap chứa object runtime của Elasticsearch, cluster metadata, query structures, aggregation state, caches và nhiều cấu trúc nội bộ khác.

Lấy JVM stats:

```http
GET /_nodes/stats/jvm
```

Các metric quan trọng:

- `jvm.mem.heap_used_in_bytes`
- `jvm.mem.heap_max_in_bytes`
- `jvm.mem.heap_used_percent`
- `jvm.gc.collectors.young.collection_count`
- `jvm.gc.collectors.young.collection_time_in_millis`
- `jvm.gc.collectors.old.collection_count`
- `jvm.gc.collectors.old.collection_time_in_millis`
- `jvm.uptime_in_millis`

### 6.1. Heap used percent

Heap usage tại một thời điểm:

\[
\text{Heap Used \%} =
\frac{\text{heap\_used}}{\text{heap\_max}} \times 100
\]

Ví dụ heap max 16 GB, heap used 12 GB:

\[
\frac{12}{16}\times100=75\%
\]

Một mẫu đơn lẻ chưa nói lên vấn đề. Theo dõi chuỗi thời gian:

- Heap tăng dần rồi có giảm sau GC không?
- Sau old GC, heap có trở về mức ổn định không?
- Old GC có xảy ra thường xuyên không?
- GC time có chiếm tỷ lệ lớn trong thời gian node hoạt động không?

### 6.2. GC count và GC time

`collection_count` và `collection_time_in_millis` thường là counter tích lũy từ lúc JVM khởi động. Tính tốc độ bằng delta giữa hai lần scrape:

\[
\text{GC time rate} =
\frac{\Delta\text{collection time (ms)}}{\Delta\text{wall time (s)}}
\]

Có thể quy đổi thành phần trăm thời gian:

\[
\text{GC time \%} =
\frac{\Delta\text{GC time (ms)}}{\Delta\text{wall time (ms)}}\times100
\]

Đây là tỷ lệ gần đúng từ counter được quan sát; cách collector báo thời gian có thể khác theo JVM. Dùng thêm JVM logs/APM để điều tra pause duration thực tế.

### 6.3. Dấu hiệu heap/GC bất thường

- Heap thường xuyên gần mức tối đa.
- Old GC liên tục và thời gian GC tăng.
- Heap sau GC không giảm như trước.
- Search/indexing latency tăng cùng lúc với GC.
- Circuit breaker hoặc `OutOfMemoryError` xuất hiện.

Không áp dụng một ngưỡng heap cố định cho mọi cluster. Ngưỡng cảnh báo cần xét heap size, workload, collector, GC pause, thời gian duy trì và hành vi sau GC.

## 7. Filesystem và disk

Disk là tài nguyên quan trọng với Elasticsearch vì Lucene segment, translog, snapshot và merge đều tạo IO.

Lấy filesystem stats:

```http
GET /_nodes/stats/fs
```

Các field thường dùng:

- `fs.total.total_in_bytes`
- `fs.total.free_in_bytes`
- `fs.total.available_in_bytes`
- `fs.io_stats.devices[].operations`
- `fs.io_stats.devices[].read_kilobytes`
- `fs.io_stats.devices[].write_kilobytes`

### 7.1. Tính dung lượng còn khả dụng

\[
\text{Disk Available \%} =
\frac{\text{available\_in\_bytes}}{\text{total\_in\_bytes}}\times100
\]

Ưu tiên `available_in_bytes` khi đánh giá dung lượng mà Elasticsearch có thể sử dụng; `free_in_bytes` và `available_in_bytes` có thể khác do filesystem reserved space.

### 7.2. Disk watermark

Elasticsearch dùng disk allocation watermark để tránh phân bổ shard lên node gần hết dung lượng. Kiểm tra:

```http
GET /_cluster/settings?include_defaults=true&filter_path=**.disk.watermark*
GET /_cat/allocation?v
```

Nếu node vượt watermark, shard allocation và relocation có thể thay đổi. Điều tra:

- Disk tăng do index growth hay merge tạm thời?
- Có node nào mất cân bằng shard?
- Snapshot repository có nằm nhầm trên cùng volume?
- Retention/ILM có hoạt động?
- Có file log hoặc core dump chiếm dung lượng?

Không xóa trực tiếp file shard hoặc file segment để giải phóng disk. Dùng API quản lý index/snapshot và quy trình vận hành phù hợp.

## 8. Thread pool, queue và rejected requests

Elasticsearch dùng thread pool để xử lý các công việc như search, write, get, management và các tác vụ nội bộ. Khi request đến nhanh hơn khả năng xử lý, queue có thể tăng; khi queue đầy, request bị reject.

Lấy thread pool stats:

```http
GET /_nodes/stats/thread_pool
```

Các field thường thấy trong một pool:

- `active`: số thread đang hoạt động.
- `queue`: số task đang chờ.
- `rejected`: tổng request bị từ chối.
- `completed`: tổng task đã hoàn tất.
- `largest`: số thread hoạt động lớn nhất từng ghi nhận.

Tên pool và loại pool phụ thuộc version/workload. Các pool phổ biến gồm `search`, `write`, `get`, `management` và `search_coordination` ở các phiên bản hỗ trợ.

### 8.1. Phân biệt queue và rejection

| Quan sát | Ý nghĩa có thể | Việc cần làm |
|---|---|---|
| Queue tăng tạm thời | Burst traffic hoặc tác vụ nền | Kiểm tra thời điểm, concurrency và workload |
| Queue duy trì cao | Node không xử lý kịp tốc độ request | Tìm CPU/IO/GC bottleneck và giảm tải |
| Rejected tăng | Queue đã đầy hoặc pool từ chối công việc | Tính rejection rate, tìm request gây tải |
| Một node reject nhiều hơn | Workload/shard mất cân bằng hoặc node yếu | So sánh node stats, shard placement và routing |

`rejected` là counter tích lũy. Giá trị khác 0 không có nghĩa node đang reject ngay lúc này. Theo dõi delta trong một khoảng thời gian.

### 8.2. Tính rejection rate

\[
\text{Rejection rate} =
\frac{\Delta\text{rejected}}{\Delta t}
\]

Ví dụ rejected tăng 120 trong 60 giây:

\[
120/60=2\text{ rejects/second}
\]

Phải xác định pool nào reject: search rejection thường liên quan search concurrency/CPU/IO; write rejection có thể liên quan bulk ingestion, indexing pressure hoặc disk/CPU bottleneck.

Không tăng queue size một cách tùy tiện. Queue lớn có thể làm request chờ lâu hơn và tăng memory usage mà không tăng throughput.

## 9. Index Stats API

Index Stats API cung cấp metrics ở cấp index và shard. Đây là API quan trọng để tìm index tạo nhiều load hoặc có segment/cache/dung lượng bất thường.

Lấy stats toàn cluster:

```http
GET /_stats?level=indices&human=true
```

Lấy stats một index:

```http
GET /products/_stats?level=shards&human=true
```

Chỉ chọn một số nhóm metric:

```http
GET /products/_stats/docs,store,indexing,search,merges,refresh,flush,segments,translog,query_cache,request_cache,fielddata
```

Tham số `level` quyết định độ chi tiết:

| Level | Nội dung |
|---|---|
| `cluster` | Thống kê tổng hợp |
| `indices` | Thống kê theo index |
| `shards` | Chi tiết từng shard |

### 9.1. Primaries và total

Index Stats thường trả cả `primaries` và `total`:

- `primaries`: số liệu từ primary shards.
- `total`: số liệu cộng từ primary và replica shards.

Khi so sánh dung lượng logic của dữ liệu primary, dùng `primaries.store`. Khi đánh giá tổng lượng store Elasticsearch đang quản lý trên node, xem `total.store` và đối chiếu filesystem.

Không cộng `primaries` và `total` với nhau vì `total` đã bao gồm primary. Với indexing/search counters, replica shard cũng có thể đóng góp vào một số thống kê; đọc đúng phạm vi trước khi so sánh.

### 9.2. Documents và store

Các trường thường dùng:

- `primaries.docs.count`
- `primaries.docs.deleted`
- `primaries.store.size_in_bytes`
- `total.store.size_in_bytes`

Theo dõi tốc độ tăng document và store size theo thời gian. Nếu store tăng nhanh hơn document count, điều tra replica count, mapping, doc values, stored fields, index overhead và segment merge.

### 9.3. Shard-level diagnosis

Khi `level=shards`, có thể xác định shard nào tạo nhiều indexing/search activity hoặc có kích thước bất thường. Kết hợp với:

```http
GET /_cat/shards/products?v
GET /_cat/segments/products?v
GET /_cat/indices/products?v&bytes=gb
```

CAT APIs dễ đọc cho con người. Statistics API phù hợp hơn cho automation vì response có cấu trúc JSON.

## 10. Indexing metrics

Nhóm `indexing` cho biết hoạt động ghi vào index:

- `index_total`: tổng số index operations.
- `index_time_in_millis`: tổng thời gian index operations.
- `index_current`: số operation đang thực hiện.
- `index_failed`: số operation index thất bại.
- `delete_total`: số delete operations.
- `delete_time_in_millis`: tổng thời gian delete.
- `throttle_time_in_millis`: thời gian bị throttling nếu áp dụng.

Lấy riêng indexing stats:

```http
GET /products/_stats/indexing
```

### 10.1. Tính indexing rate

Counter `index_total` tăng dần. Tính throughput bằng delta:

\[
\text{Indexing ops/sec} =
\frac{\Delta\text{index\_total}}{\Delta t}
\]

Ví dụ counter tăng 30.000 trong 60 giây:

\[
30.000/60=500\text{ operations/sec}
\]

Đây là tốc độ operation được thống kê ở phạm vi shard/index, không nhất thiết bằng số HTTP request hoặc số document ứng dụng gửi. Bulk request có thể chứa nhiều document; replica và shard fan-out cũng ảnh hưởng cách hiểu.

### 10.2. Average indexing time

\[
\text{Average index time} =
\frac{\Delta\text{index\_time\_in\_millis}}
{\Delta\text{index\_total}}
\]

Đây là average thời gian operation trong khoảng quan sát, không phải p95/p99 end-to-end latency của API. Dùng application metrics/APM để đo latency của request bulk/indexing.

### 10.3. Dấu hiệu indexing bottleneck

- `index_current` duy trì cao.
- Indexing throughput giảm trong khi incoming rate không giảm.
- `index_failed` tăng.
- Write thread pool queue/rejected tăng.
- `throttle_time_in_millis` tăng.
- Disk IO hoặc merge pressure tăng.
- JVM heap/GC tăng cùng indexing pressure.

Điều tra bulk size, concurrency, refresh interval, shard count, mapping complexity, ingest pipeline và capacity. Không tăng bulk concurrency vô hạn vì có thể làm queue, heap và disk pressure nặng hơn.

## 11. Search metrics

Nhóm `search` cho biết hoạt động query và fetch:

- `query_total`: số query phase operations.
- `query_time_in_millis`: tổng thời gian query phase.
- `query_current`: số query phase đang chạy.
- `fetch_total`: số fetch phase operations.
- `fetch_time_in_millis`: tổng thời gian fetch phase.
- `fetch_current`: số fetch phase đang chạy.
- `scroll_total`, `scroll_time_in_millis`: hoạt động scroll nếu dùng.

Lấy search stats:

```http
GET /products/_stats/search
```

### 11.1. Query phase và fetch phase

Search thường có hai phần chính:

- **Query phase:** shard thực thi query, tìm và xếp hạng document candidate.
- **Fetch phase:** lấy nội dung document cần trả về cho các hit được chọn.

Nếu query time tăng, xem query complexity, số shard, aggregation, scripts, wildcard, field expansion và CPU/heap. Nếu fetch time tăng, xem `_source` size, stored fields, doc values, số hit trả về, disk/cache và network.

### 11.2. Average query/fetch time

\[
\text{Average query time} =
\frac{\Delta\text{query\_time\_in\_millis}}
{\Delta\text{query\_total}}
\]

\[
\text{Average fetch time} =
\frac{\Delta\text{fetch\_time\_in\_millis}}
{\Delta\text{fetch\_total}}
\]

Đây là average ở phạm vi shard operations. Một search request có thể fan out tới nhiều shard nên `query_total` không tương đương số request của client. Không dùng average này để thay p95/p99 API latency.

### 11.3. Search load tăng

Khi query rate tăng, kiểm tra:

- Search thread pool active/queue/rejected.
- Query time và fetch time.
- CPU, heap, GC và filesystem cache.
- Số shard mỗi request phải truy vấn.
- Query cache/request cache hit/miss/evictions.
- Aggregation bucket count và cardinality.
- Deep pagination, wildcard hoặc script query.

Giảm số shard tham gia mỗi request, giới hạn aggregation và source, dùng filter context đúng chỗ và cache phù hợp với workload.

## 12. Merge, refresh, flush và translog

Các hoạt động nền ảnh hưởng đến write throughput, disk IO và search visibility.

### 12.1. Merge stats

Nhóm `merges` thường gồm:

- `current`: số merge đang chạy.
- `current_docs`: document đang được merge.
- `current_size_in_bytes`: dung lượng đang merge.
- `total`: số merge đã hoàn thành.
- `total_time_in_millis`: tổng thời gian merge.
- `total_size_in_bytes`: tổng dung lượng segment được merge.
- `total_throttled_time_in_millis`: thời gian merge bị throttle.

```http
GET /products/_stats/merges
```

Merge tạo segment mới và xóa segment cũ sau khi không còn được tham chiếu. Merge có thể tiêu thụ CPU và disk IO; quá nhiều merge có thể làm search/indexing latency tăng.

Không tắt merge chỉ để làm giảm CPU. Cần tìm nguyên nhân segment quá nhiều, shard nhỏ, indexing pattern hoặc disk pressure.

### 12.2. Refresh stats

Refresh làm document mới được tìm kiếm. Các field như:

- `refresh.total`
- `refresh.total_time_in_millis`
- `refresh.external_total`
- `refresh.listeners`

```http
GET /products/_stats/refresh
```

Refresh interval quá ngắn có thể tạo nhiều small segments và tăng merge overhead. Nếu workload chấp nhận độ trễ hiển thị lớn hơn, điều chỉnh refresh interval theo use case và đo tác động. Với index bulk load, có thể cân nhắc tạm điều chỉnh refresh/replica theo quy trình có kiểm soát rồi khôi phục cấu hình.

### 12.3. Flush và translog

Flush tạo Lucene commit và xử lý translog theo cơ chế Elasticsearch. Các field hữu ích:

- `flush.total`
- `flush.total_time_in_millis`
- `translog.operations`
- `translog.size_in_bytes`
- `translog.uncommitted_operations`
- `translog.uncommitted_size_in_bytes`

```http
GET /products/_stats/flush,translog
```

Translog hỗ trợ durability/recovery cho các operation chưa được commit vào Lucene. Translog lớn kéo dài có thể cần điều tra flush/commit, indexing load và disk. Không xóa file translog thủ công.

## 13. Segment và cache statistics

Index Stats cho biết segment count và các cache ở cấp shard/index.

### 13.1. Segment stats

Lấy segment stats:

```http
GET /products/_stats/segments
```

Các metric hữu ích:

- `segments.count`: số Lucene segment.
- `segments.memory_in_bytes`: tổng memory được segment sử dụng theo thống kê.
- `segments.terms_memory_in_bytes`: memory cho term dictionary/postings structures.
- `segments.stored_fields_memory_in_bytes`: memory liên quan stored fields.
- `segments.doc_values_memory_in_bytes`: memory liên quan doc values.
- `segments.index_writer_memory_in_bytes`: memory của index writer.
- `segments.version_map_memory_in_bytes`: memory của version map.

Segment count cao có thể làm tăng overhead và search work. Nhưng số segment hợp lý phụ thuộc shard size, indexing rate, refresh interval và merge policy. So sánh trend và segment count trên từng shard, không đặt một con số cố định cho mọi index.

### 13.2. Query cache

Query cache lưu kết quả của một số filter-context query theo cơ chế cache của Elasticsearch/Lucene. Các field thường thấy:

- `query_cache.hit_count`
- `query_cache.miss_count`
- `query_cache.cache_size`
- `query_cache.cache_count`
- `query_cache.evictions`
- `query_cache.memory_size_in_bytes`

Lấy stats:

```http
GET /products/_stats/query_cache
```

Cache hit tăng có thể giảm công việc lặp lại, nhưng hit rate cao không tự động đồng nghĩa query nhanh nếu phần còn lại là bottleneck. Eviction tăng nhanh có thể phản ánh cache churn hoặc workload không tái sử dụng tốt.

### 13.3. Request cache

Request cache lưu kết quả search request ở cấp shard, thường hữu ích với aggregation/dashboard request lặp lại và không trả hits. Các field:

- `request_cache.hit_count`
- `request_cache.miss_count`
- `request_cache.evictions`
- `request_cache.memory_size_in_bytes`

```http
GET /products/_stats/request_cache
```

Request cache khác query cache. Dữ liệu shard thay đổi có thể invalidated request cache; request động như `now` thường ít có cơ hội tái sử dụng.

### 13.4. Fielddata

Fielddata có thể tiêu thụ heap, đặc biệt khi dùng trên text field. Theo dõi:

- `fielddata.memory_size_in_bytes`
- `fielddata.evictions`

```http
GET /products/_stats/fielddata
```

Nếu fielddata tăng bất thường, tìm aggregation/sort trên text field. Với exact values, thường dùng keyword subfield có doc values. Không bật fielddata cho text chỉ để tránh sửa query/mapping mà chưa đánh giá heap cost.

## 14. Circuit breakers và indexing pressure

Circuit breaker bảo vệ node khỏi cấp phát memory vượt khả năng an toàn. Khi breaker trip, Elasticsearch có thể từ chối request thay vì để JVM hết heap.

Lấy breaker stats:

```http
GET /_nodes/stats/breaker
```

Các field thường gặp:

- `estimated_size_in_bytes`: memory ước tính đang được dùng.
- `limit_size_in_bytes`: giới hạn breaker.
- `tripped`: số lần breaker đã kích hoạt.

Các breaker quan trọng có thể gồm parent, fielddata, request, in-flight requests và accounting tùy version.

### 14.1. Hiểu breaker tripped

`tripped` là counter tích lũy. Giá trị tăng giữa hai lần scrape cho biết có sự kiện breaker mới. Kiểm tra log để biết breaker nào và request nào gây trip.

Không nâng breaker limit như giải pháp đầu tiên. Tăng limit có thể cho phép request dùng nhiều heap hơn và làm tăng nguy cơ node mất ổn định. Trước hết giảm aggregation cardinality, request concurrency, payload và query memory footprint.

### 14.2. Indexing pressure

Indexing pressure theo dõi memory dùng cho indexing request ở các giai đoạn coordinating, primary và replica. Lấy stats nếu phiên bản hỗ trợ:

```http
GET /_nodes/stats/indexing_pressure
```

Theo dõi memory current/total/rejections ở các stage. Nếu rejection tăng, kiểm tra bulk request size, indexing concurrency, network và tốc độ xử lý của primary/replica.

Indexing pressure khác write thread pool queue: một request có thể bị từ chối do memory pressure ngay cả khi chỉ nhìn queue không thấy đầy.

## 15. Network và transport

Nodes Stats có thể cung cấp thông tin HTTP và transport:

```http
GET /_nodes/stats/http,transport
```

Một số metric:

- `http.current_open`: số HTTP connection đang mở.
- `http.total_opened`: tổng connection đã mở từ khi node chạy.
- `transport.rx_count`, `transport.rx_size_in_bytes`: số lượng và dung lượng message nhận.
- `transport.tx_count`, `transport.tx_size_in_bytes`: số lượng và dung lượng message gửi.

Các counter transport có thể giúp phát hiện network traffic tăng hoặc node giao tiếp shard nhiều hơn. Kết hợp host network metrics, packet loss, retransmission và latency từ nền tảng hạ tầng.

Nếu HTTP connection mở mới liên tục, kiểm tra connection pooling và client behavior. Nếu transport traffic tăng mạnh, xem shard relocation, cross-node search fan-out, replication và cluster topology.

## 16. Counter, gauge và cách đọc chuỗi thời gian

Một sai lầm phổ biến là nhìn số counter tuyệt đối rồi kết luận hệ thống đang có vấn đề.

| Loại metric | Ví dụ | Cách đọc |
|---|---|---|
| Counter | `index_total`, `query_total`, `rejected`, `gc.collection_count` | Tăng theo thời gian; dùng delta/rate |
| Gauge | `heap_used_percent`, `queue`, `active`, `available_in_bytes` | Giá trị tại thời điểm scrape; xem trend/min/max |
| Cumulative time | `query_time_in_millis`, `merge_time` | Dùng delta để tính average/rate |
| High-water mark | `largest` trong thread pool | Giá trị cực đại đã ghi nhận kể từ khi reset |

### 16.1. Công thức delta/rate

Với counter `C` được lấy tại hai thời điểm:

\[
\text{Rate}=\frac{C_{t_2}-C_{t_1}}{t_2-t_1}
\]

Ví dụ `query_total` từ 10.000 lên 16.000 trong 60 giây:

\[
\frac{16.000-10.000}{60}=100\text{ query operations/sec}
\]

### 16.2. Reset counter

Counter có thể reset khi:

- Node restart.
- JVM restart.
- Shard/index được xóa rồi tạo lại.
- Shard relocation hoặc thay đổi phạm vi thống kê.
- Một số lifecycle event làm object thống kê được khởi tạo lại.

Nếu counter mới nhỏ hơn counter cũ, không tính rate âm. Xem đó là reset hoặc thay đổi identity; bắt đầu một chu kỳ đo mới.

Trong monitoring system, gắn label ổn định cho cluster/node/index và xử lý counter reset đúng cách. Tránh dùng node ID/index name có vòng đời rất ngắn làm label không giới hạn vì có thể gây high cardinality trong metrics backend.

### 16.3. Average không phải percentile

`time_in_millis / operation_count` là average. Một số request rất chậm có thể bị che bởi nhiều request nhanh. Để đo p95/p99:

- Dùng APM/tracing ở phía ứng dụng.
- Thu thập latency histogram từ client hoặc proxy.
- Dùng slow log để tìm request vượt ngưỡng.
- Dùng Profile API khi cần phân rã query execution.

Không suy ra p95/p99 chỉ từ counter tổng hợp của Index Stats.

## 17. Cluster health và shard availability

Statistics API cho biết tải và tài nguyên; Cluster Health API cho biết trạng thái phân bổ shard.

```http
GET /_cluster/health?pretty=true
```

Các field quan trọng:

- `status`: `green`, `yellow` hoặc `red`.
- `number_of_nodes`: số node trong cluster.
- `number_of_data_nodes`: số data node.
- `active_primary_shards`: số primary shard đang active.
- `active_shards`: tổng shard active.
- `relocating_shards`: shard đang relocation.
- `initializing_shards`: shard đang khởi tạo.
- `unassigned_shards`: shard chưa được phân bổ.
- `pending_tasks`: số cluster-state task đang chờ.
- `task_max_waiting_in_queue_millis`: thời gian chờ lớn nhất của task trong queue.

### 17.1. Green, yellow và red

| Status | Ý nghĩa | Hướng điều tra |
|---|---|---|
| `green` | Primary và replica shard đều được phân bổ | Vẫn cần theo dõi latency, capacity và resource |
| `yellow` | Primary shard active, có replica chưa được phân bổ | Kiểm tra node count, allocation rules, disk và shard placement |
| `red` | Có primary shard chưa active | Xác định index/shard mất primary, allocation failure và khả năng phục hồi |

`green` không có nghĩa cluster khỏe về hiệu năng. Cluster có thể green nhưng heap gần đầy, search rejected tăng hoặc disk sắp hết.

### 17.2. Tìm shard chưa phân bổ

```http
GET /_cat/shards?v&h=index,shard,prirep,state,unassigned.reason,node
GET /_cluster/allocation/explain
```

Allocation Explain API giải thích vì sao shard được hoặc không được phân bổ. Kết hợp với Nodes Stats để biết node nào thiếu disk, role hoặc capacity.

### 17.3. Pending tasks

```http
GET /_cluster/pending_tasks
```

Pending tasks kéo dài có thể cho thấy master node quá tải hoặc cluster-state update bị chậm. Kiểm tra master CPU/heap, cluster metadata, node join/leave và các thao tác tạo/xóa index hàng loạt.

## 18. Từ API metrics đến dashboard

Trong production, không nên gọi mọi Statistics API thủ công mỗi khi có sự cố. Thu thập định kỳ và lưu chuỗi thời gian để so sánh baseline.

Các lựa chọn thường dùng:

- **Kibana Stack Monitoring:** quan sát cluster, node, index, shard, JVM và thread pool theo giao diện của Elastic Stack.
- **Elastic Agent hoặc Metricbeat:** thu thập metrics Elasticsearch và host theo integration/module phù hợp.
- **Prometheus-compatible monitoring:** dùng exporter hoặc pipeline metrics được tổ chức hỗ trợ; kiểm tra tính tương thích với phiên bản Elasticsearch và mô hình bảo mật.
- **APM/tracing:** theo dõi latency request từ ứng dụng, phân biệt thời gian client, network và Elasticsearch.

Không để monitoring phụ thuộc duy nhất vào chính cluster đang được giám sát. Nếu cluster chính ngừng hoạt động, hệ thống monitoring vẫn phải gửi alert được.

### 18.1. Dashboard cấp cluster

Nên hiển thị:

| Nhóm | Metrics |
|---|---|
| Availability | Cluster health, node count, active/unassigned shard |
| Capacity | Index count, primary shard count, document count, store size |
| Resource | CPU, heap, GC time, disk available |
| Workload | Indexing ops/sec, search query/fetch ops/sec |
| Saturation | Thread pool queue/rejected, breaker tripped, indexing pressure |
| Storage engine | Segment count, merge time, translog size |

### 18.2. Dashboard cấp node

So sánh các node trên cùng một biểu đồ:

- CPU OS và process.
- Heap used/max và GC time.
- Disk available và IO throughput.
- Thread pool active/queue/rejected.
- Indexing/search operations.
- Transport bytes và connection count.

Node outlier thường quan trọng hơn average toàn cluster. Một node bị hotspot có thể làm request chậm dù tổng CPU cluster vẫn thấp.

### 18.3. Dashboard cấp index

Theo dõi top index theo:

- Primary store size và document count.
- Indexing rate và failed operations.
- Query/fetch rate và average time.
- Segment count và merge time.
- Refresh/flush rate.
- Query/request cache hit, miss và eviction.
- Fielddata memory.

Dashboard cần hỗ trợ drill-down từ cluster sang node, index rồi shard. Đảm bảo filter theo cluster/environment và khoảng thời gian.

## 19. Alert thiết yếu và cách đặt ngưỡng

Alert phải phản ánh triệu chứng có thể hành động. Kết hợp threshold, thời gian duy trì, rate và baseline; tránh cảnh báo từ một lần scrape đơn lẻ.

| Alert | Điều kiện gợi ý | Hành động ban đầu |
|---|---|---|
| Cluster red | Có primary shard unassigned | Kiểm tra health, cat shards và allocation explain |
| Cluster yellow kéo dài | Replica unassigned quá thời gian kỳ vọng | Kiểm tra node capacity, tier, awareness và disk |
| Node biến mất | Node count giảm hoặc node disconnect | Kiểm tra node logs, network, process và host |
| Disk low | Available disk tiến gần watermark | Xác định index growth, allocation và retention |
| Heap pressure | Heap cao kéo dài hoặc không hồi phục sau GC | Kiểm tra GC, breaker, fielddata và aggregation |
| GC overhead | GC time rate/pause tăng kéo dài | Kiểm tra heap allocation và workload |
| Thread pool rejection | Delta rejected tăng trong cửa sổ | Xác định pool và node gây reject |
| Breaker trip | Delta `tripped` tăng | Đọc log breaker và giảm request memory |
| Indexing pressure | Rejection/memory pressure tăng | Điều chỉnh bulk size/concurrency và kiểm tra primary/replica |
| Search latency | p95/p99 vượt SLO | Tách query/fetch, xem slow log/APM/Profile |
| Snapshot/backup | Không có snapshot thành công theo lịch | Kiểm tra repository, SLM và shard failures |

Ngưỡng heap, disk, GC và queue phải được thiết lập theo capacity, SLO và workload. Ví dụ disk watermark của Elasticsearch là cơ chế allocation riêng; alert của tổ chức nên kích hoạt sớm hơn để có thời gian xử lý. Không sao chép một con số threshold từ cluster khác mà không đo baseline.

### 19.1. Alert theo rate thay vì counter tuyệt đối

Không alert chỉ vì `rejected > 0` hoặc `gc.collection_count > 1000`. Những counter này tích lũy từ lúc process chạy. Alert khi delta/rate tăng bất thường hoặc khi gauge liên quan duy trì ở trạng thái xấu.

### 19.2. Alert có thời gian duy trì

Dùng `for`/pending duration trong hệ thống alerting để phân biệt burst ngắn với sự cố kéo dài. Ví dụ:

- Queue tăng trong vài giây có thể là burst bình thường.
- Queue duy trì cùng rejection tăng trong vài phút là tín hiệu mạnh hơn.
- Heap cao sau một batch lớn nhưng giảm sau GC có thể khác heap cao liên tục không hồi phục.

## 20. Quy trình chẩn đoán theo triệu chứng

### 20.1. Search chậm

1. Xác nhận latency p95/p99 ở client/APM.
2. Kiểm tra `query_time_in_millis` và `fetch_time_in_millis` trong Index Stats.
3. So sánh node CPU, heap, GC và search thread pool.
4. Xác định index/shard nóng bằng Index Stats và CAT APIs.
5. Kiểm tra slow log; dùng Profile API cho query đại diện.
6. Xem số shard mỗi request, aggregation, wildcard, scripts, pagination và `_source`.
7. Thay đổi một yếu tố rồi benchmark lại.

### 20.2. Indexing chậm hoặc bulk bị reject

1. Kiểm tra indexing rate và `index_current`.
2. Xem write thread pool queue/rejected theo từng node.
3. Kiểm tra indexing pressure, CPU, heap và GC.
4. Xem merge/refresh/flush và disk IO.
5. Kiểm tra shard count, replica count, ingest pipeline và mapping.
6. Điều chỉnh bulk size/concurrency từng bước; quan sát throughput và rejection.

### 20.3. Disk tăng nhanh

1. Xem filesystem available trên từng node.
2. Kiểm tra `_cat/allocation` và `_cat/indices`.
3. So sánh `primaries.store` với `total.store`.
4. Xem document count, deleted docs, segment count và translog size.
5. Xác định index tăng nhanh, replica, retention và snapshot repository.
6. Kiểm tra merge và disk watermark; dùng lifecycle/API để quản lý dữ liệu.

### 20.4. Heap cao hoặc breaker trip

1. Xem heap used/max theo node và xu hướng sau GC.
2. Đọc old GC count/time delta và JVM logs.
3. Kiểm tra breaker `estimated_size`, `limit_size` và `tripped`.
4. Xem fielddata memory, request/aggregation patterns và query concurrency.
5. Kiểm tra mapping explosion, shard count và cluster metadata.
6. Giảm workload gây áp lực trước khi cân nhắc thay đổi heap hoặc breaker setting.

### 20.5. Cluster yellow/red

1. Gọi Cluster Health API.
2. Liệt kê unassigned shard bằng CAT Shards.
3. Gọi Allocation Explain cho shard đại diện.
4. Kiểm tra node roles, disk watermark, awareness và allocation filters.
5. Xem recovery, node logs và cluster pending tasks.
6. Khôi phục capacity hoặc điều chỉnh allocation theo kiến trúc; xác nhận shard active trở lại.

## 21. Tần suất thu thập và giới hạn Statistics API

Statistics API hữu ích nhưng response có thể lớn trên cluster nhiều node/index/shard. Gọi quá thường xuyên hoặc lấy mọi metric có thể tạo thêm load và dữ liệu monitoring quá nhiều.

Khuyến nghị:

- Chọn metric selector cần thiết thay vì lấy toàn bộ stats cho mọi lần scrape.
- Dùng `_cluster/stats` cho overview với tần suất thấp hơn node/index metrics nếu workload cần.
- Dùng `_nodes/stats` và `_stats` có chọn lọc cho dashboard và alert.
- Chỉ dùng `level=shards` khi cần drill-down vì response có thể rất lớn.
- Dùng `filter_path` để giảm payload khi chỉ cần một vài field.
- Không chạy Profile API liên tục như metrics collector.
- Lưu timestamp, cluster identity, node identity và index identity để xử lý reset/relocation.

Ví dụ lấy một phần field:

```http
GET /_nodes/stats/jvm,thread_pool,fs?filter_path=nodes.*.name,nodes.*.jvm.mem,nodes.*.thread_pool.search,nodes.*.fs.total
```

Ví dụ lấy một phần Index Stats:

```http
GET /_stats/indexing,search,store?level=indices&filter_path=indices.*.primaries.indexing,indices.*.primaries.search,indices.*.primaries.store
```

Điều chỉnh scrape interval theo quy mô cluster và mục tiêu phát hiện sự cố. Đo overhead của chính monitoring pipeline, tránh để collector tạo thêm tải lớn lên cluster đang bận.

## 22. Checklist vận hành

**Cluster**

- Cluster health có green/yellow/red?
- Node count có thay đổi ngoài dự kiến?
- Active primary/replica và unassigned shard có ổn?
- Pending tasks có tăng hoặc chờ lâu?
- Index/shard/document/store/segment growth có đúng baseline?

**Node**

- CPU OS và process có bất thường?
- Heap có hồi phục sau GC?
- Old GC time rate có tăng?
- Disk available có tiến gần watermark?
- Thread pool queue/rejected có tăng?
- Breaker/indexing pressure có trip/reject?
- Network/transport có outlier?

**Index**

- Indexing/search throughput và time có đổi bất thường?
- Merge/refresh/flush/translog có tăng?
- Segment count và memory có hợp lý?
- Query/request cache hit/miss/eviction có thay đổi?
- Fielddata có tiêu thụ heap lớn?
- Primary và total stats có được phân biệt?

**Monitoring**

- Counter được chuyển thành delta/rate đúng cách?
- Có xử lý reset khi node restart/shard relocate?
- Có dashboard drill-down cluster → node → index → shard?
- Alert có thời gian duy trì và hướng dẫn hành động?
- Có APM/slow log để đo latency percentile?
- Monitoring vẫn hoạt động khi Elasticsearch cluster bị down?

## 23. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Đọc Cluster Stats

Gọi `GET /_cluster/stats`, ghi lại node count, index count, docs count, store size, primary/total shard và segment count. Tính tỷ lệ replica và giải thích giới hạn của các con số tổng hợp.

### Bài tập 2 — So sánh Nodes Stats

Gọi `GET /_nodes/stats/os,process,jvm,fs,thread_pool`. So sánh hai data node về CPU, heap, GC, disk available và search/write queue. Tìm một node outlier và đề xuất hướng điều tra.

### Bài tập 3 — Phân tích Index Stats

Tạo index có dữ liệu, chạy indexing và search workload. Gọi `GET /<index>/_stats?level=shards`, theo dõi indexing/search/merge/refresh/segments/cache. So sánh primary và total.

### Bài tập 4 — Tính rate

Thu thập `index_total`, `query_total`, `rejected` và `gc.collection_time_in_millis` ở hai thời điểm cách nhau 60 giây. Tính rate và giải thích vì sao không dùng counter tuyệt đối.

### Bài tập 5 — Tạo dashboard

Thiết kế dashboard có cluster overview, node resource, index workload và alert cho unassigned primary, disk, heap, rejection và search latency. Ghi rõ metric source và đơn vị.

### Bài tập 6 — Incident drill

Giả lập search chậm bằng workload lab. Dùng stats API xác định node/index chịu tải, dùng slow log hoặc Profile API tìm query gây chậm, sau đó thay đổi một yếu tố và benchmark lại.

### Câu hỏi

1. Cluster Stats, Nodes Stats và Index Stats khác nhau ở phạm vi nào?
2. Vì sao Cluster Health green không bảo đảm hiệu năng tốt?
3. `primaries` và `total` trong Index Stats khác nhau thế nào?
4. Vì sao `query_total` không bằng số request từ client?
5. Khi nào nên dùng delta/rate thay vì counter tuyệt đối?
6. Heap used percent cần được đọc cùng metric GC nào?
7. Queue và rejected trong thread pool nói lên điều gì?
8. Vì sao không nên tăng queue size ngay khi thấy rejection?
9. Merge và refresh ảnh hưởng indexing/search như thế nào?
10. Query cache khác request cache ra sao?
11. Circuit breaker bảo vệ cluster khỏi điều gì?
12. Vì sao average query time không đại diện p95/p99?
13. Khi nào cần `level=shards`?
14. Vì sao không nên scrape toàn bộ stats với tần suất quá cao?

## 24. Tài liệu tham khảo chính thức

- [Cluster stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-stats): thống kê tổng quan cluster.
- [Nodes stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): thống kê theo node.
- [Index stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats): thống kê theo index và shard.
- [Cluster health API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health): trạng thái shard và node.
- [CAT APIs](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-cat): bảng trạng thái dành cho người vận hành.
- [Thread pools](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings): thread pool và queue.
- [Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings): cơ chế bảo vệ memory.
- [Indexing pressure](https://www.elastic.co/docs/reference/elasticsearch/indexing-pressure): theo dõi áp lực indexing.
- [Monitoring Elasticsearch](https://www.elastic.co/docs/monitoring): thu thập và hiển thị metrics.
- [JVM settings and performance](https://www.elastic.co/docs/reference/elasticsearch/jvm-settings): cấu hình JVM và heap.

**Ghi nhớ:** Cluster Stats cho biết bức tranh tổng thể, Nodes Stats giúp tìm node hotspot và Index Stats giúp xác định index/shard tạo workload. Theo dõi đồng thời shard availability, CPU, heap/GC, disk, thread pool, indexing/search, merge, cache và breaker. Counter cần được chuyển thành delta/rate; gauge cần được đọc theo chuỗi thời gian. Kết hợp metrics với logs, APM và Profile API để xác định nguyên nhân, rồi xác nhận hiệu quả bằng benchmark.
