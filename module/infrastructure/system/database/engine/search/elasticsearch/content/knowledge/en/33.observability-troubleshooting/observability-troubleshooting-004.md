# Giám sát heap, GC, CPU, đĩa, shard và độ trễ

## 1. Vì sao phải giám sát nhiều lớp tài nguyên?

Một cluster Elasticsearch có thể vẫn trả lời request nhưng người dùng cảm thấy tìm kiếm chậm, indexing bị trễ hoặc ứng dụng nhận lỗi 429. Cùng một triệu chứng có thể xuất phát từ nhiều nguyên nhân: JVM heap thiếu chỗ, garbage collection chạy liên tục, CPU bão hòa, disk gần đầy, shard phân bố lệch, thread pool bị dồn hàng đợi hoặc một truy vấn tốn quá nhiều tài nguyên.

Giám sát hiệu quả cần kết hợp số liệu ở ba cấp:

- **Node và hệ điều hành**: CPU, RAM, swap, file descriptors, disk capacity và I/O.
- **Elasticsearch runtime**: JVM heap, GC, thread pools, circuit breakers, indexing pressure và shard allocation.
- **Request và ứng dụng**: search/indexing latency, timeout, rejected requests, throughput, lỗi và trải nghiệm phía client.

Không nên kết luận từ một ảnh chụp số liệu. Heap có thể tăng rồi giảm theo chu kỳ GC; CPU có thể cao ngắn hạn khi merge; disk có thể lệch giữa node do shard size khác nhau. Hãy quan sát xu hướng theo thời gian, so sánh giữa node cùng vai trò và đối chiếu với thời điểm workload thay đổi.

Bài học thuộc chương **Quan sát và xử lý lỗi** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Nội dung này cung cấp cách theo dõi các tài nguyên ảnh hưởng trực tiếp đến độ ổn định và độ trễ của cluster.

Sau bài học, bạn có thể thu thập node/index statistics, đọc heap pressure và GC, phát hiện CPU hotspot, theo dõi disk watermarks, kiểm tra shard health, đo độ trễ theo đúng phạm vi và lập quy trình chẩn đoán dựa trên dữ liệu.

## 2. Kiến trúc giám sát và công cụ

Elasticsearch cung cấp nhiều API để kiểm tra tức thời. Với việc theo dõi liên tục, có thể dùng AutoOps hoặc Stack Monitoring:

| Công cụ | Vai trò |
|---|---|
| AutoOps | Phân tích nhiều metric, phát hiện vấn đề và đưa ra hướng xử lý theo tình trạng cluster. |
| Kibana Stack Monitoring | Hiển thị sức khỏe, tài nguyên, indexing/search, shard recovery và log của Elastic Stack. |
| Nodes Stats / Indices Stats APIs | Lấy số liệu chi tiết ở node, index và shard để điều tra hoặc tích hợp monitoring. |
| CAT APIs | Xem nhanh trạng thái node, shard, allocation và thread pool trong Kibana Console hoặc command line. |
| Logs, APM và metrics phía ứng dụng | Đo request latency thực tế, timeout, retry và tương quan với hoạt động Elasticsearch. |

Với Stack Monitoring, dữ liệu metric/log được thu thập và lưu trong Elasticsearch để Kibana hiển thị và tạo alert. Trong production, nên giữ dữ liệu monitoring đủ lâu để xem được xu hướng trước khi sự cố xảy ra. Có thể dùng monitoring deployment riêng để giảm việc truy vấn dashboard gây thêm tải lên cluster đang được giám sát.

Tài liệu Elastic hiện khuyến nghị AutoOps hoặc Stack Monitoring dùng Elastic Agent/Metricbeat. Elasticsearch Monitoring plugin cũ đã bị deprecated và được lên kế hoạch loại bỏ ở 10.0; không nên bắt đầu triển khai mới dựa trên cơ chế cũ.

## 3. Phân biệt số liệu tức thời và số liệu tích lũy

Một số API trả giá trị tức thời, một số trả counter cộng dồn từ lúc node hoặc shard khởi động.

| Nhóm | Ví dụ | Cách đọc |
|---|---|---|
| Gauge tức thời | CPU percent, heap used, disk available, thread pool queue | Theo dõi chuỗi thời gian và thời gian vượt ngưỡng. |
| Counter tích lũy | GC collection count/time, search total/time, indexing total/time, rejected tasks | Lấy hai mẫu theo thời gian rồi tính delta. |
| Trạng thái | Shard STARTED/UNASSIGNED, cluster green/yellow/red, index write block | Kiểm tra thay đổi trạng thái và nguyên nhân. |
| Histogram/percentile | Latency p50/p95/p99 từ APM hoặc hệ thống metrics | So sánh phân phối độ trễ, không chỉ giá trị trung bình. |

Ví dụ counter search tăng từ 1.000 lên 1.400 trong một phút nghĩa là có 400 lần thực thi được ghi nhận trong khoảng đó. Không nên lấy trực tiếp con số 1.400 làm tốc độ hiện tại.

Với index hoặc shard được di chuyển sang node khác, một số shard-level statistics có thể được reset. Khi tính delta, cần xử lý counter reset và không xem giá trị âm là dữ liệu hợp lệ.

## 4. Thu thập node statistics

Nodes Stats API là điểm bắt đầu để quan sát runtime:

```http
GET /_nodes/stats/jvm,process,os,fs,thread_pool,breaker
```

Các nhóm metric chính:

- `jvm`: heap, non-heap, GC collector và uptime.
- `process`: CPU process, memory, file descriptors.
- `os`: CPU hệ điều hành, load average, RAM và swap.
- `fs`: dung lượng filesystem và thông tin disk.
- `thread_pool`: active threads, queue và rejected tasks.
- `breaker`: memory estimate, limit và số lần circuit breaker bị kích hoạt.

Có thể giới hạn vào một node khi cần điều tra hotspot:

```http
GET /_nodes/es-data-03/stats/jvm,process,os,fs,thread_pool,breaker
```

API này trả JSON chi tiết. Hãy giới hạn metric khi chỉ cần một nhóm dữ liệu, tránh lấy toàn bộ stats với tần suất quá dày vì bản thân việc thu thập cũng có chi phí.

Nodes Stats API cần cluster privilege `monitor` hoặc `manage`. Cấp quyền `monitor` cho tài khoản giám sát nếu đủ dùng; không cấp superuser chỉ để đọc metric.

## 5. JVM heap khác gì RAM của node?

Elasticsearch chạy trên JVM, nhưng heap chỉ là một phần bộ nhớ mà node cần.

| Loại bộ nhớ | Vai trò |
|---|---|
| JVM heap | Object Java, indexing buffers, query state, một số cache và metadata. |
| JVM non-heap | Metaspace, code cache và vùng quản lý runtime khác. |
| Off-heap/native | Buffer mạng, native allocations, memory-mapped files và cấu trúc ngoài heap. |
| Filesystem cache | Cache file segment của Lucene do hệ điều hành quản lý. |
| Bộ nhớ tiến trình khác | Agent, sidecar, monitoring và dịch vụ khác trên cùng host/container. |

Vì vậy, RAM của host có thể cao dù heap còn thấp. Elasticsearch tận dụng filesystem cache để đọc segment nhanh; cấp quá nhiều RAM cho heap có thể làm giảm bộ nhớ còn lại cho cache này.

Trong container, phải tính theo giới hạn memory của container, không lấy toàn bộ RAM vật lý của host. Nếu chạy nhiều node trên cùng host, tổng heap của các node cũng phải nằm trong ngân sách bộ nhớ chung.

## 6. Đọc heap usage và memory pressure

Có thể xem nhanh heap theo node:

```http
GET /_cat/nodes?v=true&s=heap.percent:desc&h=name,node.role,heap.current,heap.max,heap.percent
```

`heap.percent` là tỷ lệ heap đang dùng tại thời điểm lấy mẫu. Với G1GC, heap thường tăng dần rồi giảm sau GC, tạo thành đường răng cưa. Một giá trị heap cao tức thời chưa đủ để kết luận node đang quá tải.

Elastic khuyến nghị theo dõi **JVM memory pressure**, dựa trên old generation pool, vì nó phản ánh áp lực bộ nhớ dài hạn tốt hơn heap percentage tức thời.

Lấy old generation pool:

```http
GET /_nodes/stats?filter_path=nodes.*.name,nodes.*.jvm.mem.pools.old
```

Tính gần đúng cho từng node:

```text
memory_pressure_percent =
  100 * old.used_in_bytes / old.max_in_bytes
```

Đây là tỷ lệ sử dụng old generation pool theo cách tài liệu Elastic hướng dẫn. Theo dõi xu hướng qua nhiều lần lấy mẫu, không chỉ một giá trị.

Elastic khuyến nghị điều tra và giảm memory pressure nếu mức này duy trì trên 85%. Trên Elastic Cloud Hosted/Enterprise, chỉ báo giao diện có thể chuyển đỏ từ 75%; đó là ngưỡng cảnh báo giao diện của deployment, không phải ngưỡng phổ quát để kết luận mọi cluster đều gặp sự cố.

## 7. Nguyên nhân thường gặp của heap pressure cao

Các nguyên nhân thường gặp:

- Quá nhiều shard nhỏ trên một node, khiến heap phải giữ nhiều metadata và cấu trúc quản lý.
- Aggregation có cardinality cao hoặc tạo quá nhiều bucket.
- Query trả quá nhiều hits, dùng sort/fielddata tốn bộ nhớ hoặc xử lý tập candidate lớn.
- Fielddata được bật trên field `text`.
- Mapping có quá nhiều field hoặc nested structures phức tạp.
- Ingest pipeline, script hoặc workload đồng thời tạo nhiều object.
- Heap quá nhỏ so với vai trò và tải của node.

Không tăng heap ngay khi thấy áp lực cao. Trước tiên, kiểm tra shard count, query/aggregation, fielddata, mapping và workload. Nếu heap bị tăng vượt quá ngân sách, hệ điều hành có thể thiếu filesystem cache hoặc phải swap, làm hiệu năng giảm mạnh.

## 8. Heap sizing và những điều không nên chỉnh tùy tiện

Elasticsearch tự động chọn heap size dựa trên node roles và memory khả dụng; đây là cấu hình được khuyến nghị cho phần lớn production cluster.

Nếu thực sự cần override:

- `Xms` và `Xmx` phải bằng nhau.
- Heap không nên vượt quá 50% memory khả dụng cho node.
- Phần RAM còn lại cần cho filesystem cache, off-heap, JVM và tiến trình khác.
- Nên ở dưới ngưỡng compressed ordinary object pointers; 26 GB là mốc an toàn trên hầu hết hệ thống, nhưng ngưỡng thực tế phụ thuộc JVM và nền tảng.
- Trong container, dùng memory limit của container để tính.

Không chỉnh heap bằng cách sửa trực tiếp file gốc `jvm.options`. Nếu có lý do rõ ràng để override, dùng file riêng trong `jvm.options.d/` và lên kế hoạch restart node theo quy trình rolling phù hợp.

Ví dụ file JVM options riêng:

```text
-Xms8g
-Xmx8g
```

Đây chỉ là ví dụ cho một node có đủ memory; không sao chép giá trị này cho mọi deployment. Không dùng heap lớn hơn như cách chữa mặc định cho oversharding hoặc query kém hiệu quả.

## 9. Theo dõi garbage collection (GC)

Elasticsearch dùng G1GC. GC thu hồi object không còn được sử dụng, nhưng khi tần suất hoặc thời gian GC tăng cao, CPU dành cho request sẽ giảm và latency có thể tăng.

Node Stats API cung cấp số lần và tổng thời gian collection:

```http
GET /_nodes/stats/jvm?filter_path=nodes.*.name,nodes.*.jvm.gc.collectors
```

Các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `collection_count` | Tổng số lần collector chạy kể từ khi JVM khởi động. |
| `collection_time_in_millis` | Tổng thời gian collector đã sử dụng. |
| Collector name | Thường phân biệt collector cho young generation và old generation. |

Lấy hai mẫu và tính delta:

```text
GC_count_rate = delta(collection_count) / elapsed_seconds
GC_time_ratio = delta(collection_time_ms) / (elapsed_seconds * 1000)
```

Ví dụ GC time tăng 8 giây trong 60 giây thì collector đã dùng khoảng 13,3% thời gian trong cửa sổ đó. Đây là tổng thời gian collector ghi nhận, không phải pause time của từng request.

## 10. Đọc GC logs

GC logs được bật mặc định trong cấu hình Elasticsearch. Chúng thường nằm cùng vị trí với Elasticsearch logs và được rotate theo cấu hình mặc định.

Một log có dạng:

```text
[INFO ][o.e.m.j.JvmGcMonitorService] [es-data-03]
[gc][12345] overhead, spent [21s] collecting in the last [40s]
```

Ví dụ trên cho thấy node đã dành 21 giây trong 40 giây gần nhất cho GC. Khi gặp log tương tự lặp lại, hãy đối chiếu timestamp với heap pressure, CPU và latency.

Elastic đưa ra hướng dẫn tham khảo cho GC:

| Collector | Thời gian hoàn tất | Tần suất tham khảo |
|---|---:|---:|
| Young GC | dưới 50 ms | khoảng một lần mỗi 10 giây |
| Old GC | dưới 1 giây | không quá một lần mỗi 10 phút |

Đây là hướng dẫn vận hành tham khảo, không phải SLA cố định cho mọi workload/JVM. Nếu cần điều tra sâu, thu thập GC logs và heap dump trong khoảng thời gian heap pressure cao. Heap dump có thể chứa dữ liệu nhạy cảm; phải kiểm soát quyền truy cập và nơi lưu.

## 11. Theo dõi CPU và load average

Xem CPU theo node bằng CAT Nodes API:

```http
GET /_cat/nodes?v=true&s=cpu:desc&h=name,node.role,master,cpu,load_1m,load_5m,load_15m,available_processors
```

Các cột:

- `cpu`: phần trăm CPU hệ thống gần thời điểm lấy mẫu.
- `load_1m`, `load_5m`, `load_15m`: load average trong các khoảng thời gian tương ứng.
- `available_processors`: số processor mà JVM có thể sử dụng.
- `node.role`: vai trò node để so sánh các node cùng tier.
- `master`: node hiện giữ vai trò elected master.

CPU duy trì trên 95% trong một khoảng thời gian dài là tín hiệu nên điều tra theo hướng dẫn Elastic, nhưng ngưỡng alert thực tế phải dựa trên workload và SLO của hệ thống.

Load average không phải phần trăm CPU. Nó phản ánh mức tải của tiến trình runnable và một số tiến trình chờ I/O tùy hệ điều hành. Hãy so sánh load với số processor và response latency; load cao một mình không đủ chứng minh CPU là nút thắt.

CAT APIs được thiết kế để con người đọc trong Kibana Console hoặc command line, không dùng làm API tích hợp cho ứng dụng.

## 12. Dùng hot threads để tìm CPU hotspot

Khi một node có CPU cao, lấy stack trace của các thread đang hoạt động:

```http
GET /_nodes/es-data-03/hot_threads?type=cpu&interval=500ms&snapshots=10&threads=5
```

Hot Threads API lấy nhiều mẫu stack trace trong một khoảng thời gian. Các stack thường gặp:

| Dấu hiệu trong stack | Hướng điều tra |
|---|---|
| `org.elasticsearch.search` | Query nặng, scoring, fetch hoặc aggregation. |
| `org.elasticsearch.index` | Indexing, refresh, merge hoặc segment work. |
| `org.elasticsearch.ingest` | Ingest pipeline hoặc processor tốn CPU. |
| `GlobalOrdinalsBuilder` | Xây dựng global ordinals cho aggregation/sort. |
| `org.elasticsearch.xpack.esql` | ES|QL query đang xử lý. |
| Stack có GC/JVM | Đối chiếu heap pressure và GC logs. |

Hot threads là ảnh chụp các thread trong khoảng thời gian lấy mẫu, không ánh xạ chính xác một thread với một task cụ thể. Hãy lấy mẫu nhiều lần và kết hợp với Tasks API, thread pool và log.

Có thể đổi `type` thành `wait` hoặc `block` để quan sát thread đang chờ hoặc bị block, khi CPU không cao nhưng request vẫn chậm.

## 13. Thread pool, queue và rejected requests

Elasticsearch dùng thread pools để điều phối các loại công việc như search, write, get và management. Khi thread pool bận, request có thể xếp hàng. Khi queue đầy, Elasticsearch từ chối thêm request và thường trả HTTP 429.

Lấy thống kê:

```http
GET /_nodes/stats/thread_pool
```

Các trường quan trọng:

- `active`: số thread đang xử lý.
- `queue`: số task đang chờ.
- `rejected`: tổng số task bị từ chối.
- `completed`: tổng số task đã hoàn tất.

Hoặc xem nhanh:

```http
GET /_cat/thread_pool?v=true&s=queue:desc
```

Counter `rejected` là tích lũy. Nếu nó tăng liên tục trong lúc queue luôn cao, node đang không theo kịp tốc độ nhận việc. Tăng queue size một cách tùy tiện chỉ làm request chờ lâu hơn và có thể giữ thêm memory; hãy giảm tải, tối ưu query/bulk, cân bằng shard hoặc tăng capacity.

## 14. Theo dõi dung lượng và I/O của đĩa

Disk là nơi lưu shard data, translog, segment và các file vận hành. Disk đầy có thể ngăn allocation, làm recovery thất bại hoặc chặn indexing.

Xem dung lượng theo node:

```http
GET /_cat/nodes?v=true&h=name,node.role,disk.total,disk.used,disk.avail,disk.used_percent
```

Xem shard count và dung lượng allocation:

```http
GET /_cat/allocation?v
```

Xem filesystem details qua Nodes Stats:

```http
GET /_nodes/stats/fs
```

Các trường có thể theo dõi gồm tổng dung lượng, dung lượng còn trống, disk reads/writes và thông tin mount path. Tùy hệ điều hành và storage driver, một số metric I/O có thể không được hỗ trợ hoặc không phản ánh latency vật lý đầy đủ.

Không cố cân bằng disk usage thành các phần bằng nhau nếu điều đó làm placement tệ hơn. Shard size, write load, data tier, replica và workload của từng index đều ảnh hưởng đến mức sử dụng tài nguyên.

## 15. Disk watermarks và phản ứng của Elasticsearch

Elasticsearch dùng disk watermarks để bảo vệ node khỏi hết dung lượng. Các giá trị mặc định theo phần trăm dung lượng đã sử dụng:

| Watermark | Mặc định | Hành vi |
|---|---:|---|
| Low | 85% | Hạn chế cấp shard mới lên node vượt ngưỡng; có ngoại lệ cho primary của index mới. |
| High | 90% | Elasticsearch cố gắng relocate shard khỏi node vượt ngưỡng. |
| Flood stage | 95% | Đặt write block `index.blocks.read_only_allow_delete` lên index có shard nằm trên node vượt ngưỡng. |

Khi disk usage giảm xuống dưới high watermark, Elasticsearch tự động gỡ write block do flood stage áp dụng.

Các watermark cũng có thể được đặt bằng giá trị byte còn trống thay vì phần trăm đã dùng. Không trộn kiểu phần trăm và byte giữa low, high và flood-stage settings. Max headroom có thể giới hạn lượng free space cần thiết trên disk rất lớn; hãy đọc cả watermark và headroom khi phân tích.

Kiểm tra settings hiện tại:

```http
GET /_cluster/settings?include_defaults=true&filter_path=*.cluster.routing.allocation.disk.*
```

Không nâng watermark để che giấu disk sắp đầy. Việc đó có thể khiến Elasticsearch tiếp tục ghi cho đến khi filesystem cạn dung lượng. Hãy tăng capacity, xóa dữ liệu hết hạn theo retention, sửa ILM, giảm ingest hoặc di chuyển shard theo kế hoạch.

## 16. Theo dõi sức khỏe cluster và shard

Cluster Health API cung cấp trạng thái tổng thể:

```http
GET /_cluster/health
```

Có ba trạng thái chính:

| Trạng thái | Ý nghĩa |
|---|---|
| `green` | Tất cả primary và replica shard đều được phân bổ. |
| `yellow` | Tất cả primary đã active, nhưng ít nhất một replica chưa được phân bổ. |
| `red` | Ít nhất một primary shard chưa được phân bổ; một phần dữ liệu có thể không truy cập được. |

Một cluster yellow không có nghĩa dữ liệu primary đã mất, nhưng khả năng dự phòng giảm. Cluster red có thể làm một phần dữ liệu không khả dụng.

Xem chi tiết shard:

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,docs,store,node,unassigned.reason
```

Đối chiếu số primary/replica, shard state, node placement, document count và store size. Tìm các shard UNASSIGNED, INITIALIZING hoặc RELOCATING kéo dài bất thường.

## 17. Chẩn đoán shard unassigned và mất cân bằng

Nếu một shard chưa được phân bổ, dùng Allocation Explain API:

```http
POST /_cluster/allocation/explain
{
  "index": "orders-2026",
  "shard": 0,
  "primary": false
}
```

API giải thích vì sao shard unassigned hoặc vì sao shard vẫn ở node hiện tại. Đọc các trường:

- `current_state`: trạng thái hiện tại.
- `unassigned_info`: lý do shard bị unassigned.
- `can_allocate`: kết luận có thể phân bổ hay không.
- `node_allocation_decisions`: quyết định theo từng node.
- `deciders`: các quyết định YES, NO hoặc THROTTLE.

Nguyên nhân phổ biến:

- Không đủ node đủ điều kiện để chứa replica.
- Disk watermark hoặc data tier không cho phép allocation.
- Allocation filtering hoặc awareness rule loại node.
- Shard limit đã đạt.
- Recovery bị throttle hoặc allocation retry đã thất bại nhiều lần.
- Không còn shard copy hợp lệ để phục hồi.

Không dùng reroute thủ công trước khi hiểu decider. Nếu không còn bản sao dữ liệu hợp lệ, cần đánh giá khả năng phục hồi từ snapshot thay vì cố ép shard lên một node.

## 18. Nhận biết oversharding và shard hotspot

Mỗi shard cần heap, file handles, metadata, thread và chi phí quản lý. Quá nhiều shard nhỏ có thể làm tăng overhead, GC và CPU ngay cả khi lượng document không lớn.

Dấu hiệu cần kiểm tra:

- Shard count tăng nhanh hơn dữ liệu.
- Nhiều shard có kích thước rất nhỏ.
- Master node dùng heap cao hoặc xử lý cluster state chậm.
- Một số node có shard count hoặc disk cao hơn hẳn peer cùng tier.
- Query latency tăng khi fan-out đến nhiều shard.
- Recovery và rebalancing thường xuyên tiêu tốn I/O.

Không có một con số shard count tối ưu cho mọi cluster. Hãy xét heap/node, số index, kích thước shard, ingest rate, query pattern, replica và data tier. Hợp nhất index/shard nhỏ, dùng ILM rollover phù hợp và xóa dữ liệu hết retention là các cách giảm oversharding.

Một shard hotspot cũng có thể do tenant hoặc routing key tạo tải không đều. Khi đó tổng shard count toàn cluster có vẻ cân bằng nhưng một shard vẫn xử lý phần lớn request.

## 19. Phân biệt các loại độ trễ

Khi nói search chậm, cần xác định đang đo lớp nào:

| Số liệu | Phạm vi |
|---|---|
| Client round-trip latency | Thời gian ứng dụng thực sự chờ, gồm mạng, retry, load balancer và xử lý phía client. |
| Search response `took` | Thời gian Elasticsearch báo cho quá trình xử lý search request; không bao gồm toàn bộ thời gian client quan sát. |
| Query logging duration | Thời gian toàn request do Elasticsearch đo ở coordinating node, có thêm query context và outcome. |
| Search slow log | Thời gian thực thi query/fetch ở cấp shard. |
| Indexing slow log | Thời gian indexing operation ở cấp index/shard. |
| Index Stats time | Counter tích lũy cho search/indexing, dùng để quan sát xu hướng và tính delta. |

Không so sánh trực tiếp các giá trị này như cùng một loại latency. Ví dụ, slow log query phase thấp nhưng client round-trip cao có thể chỉ ra network delay, queueing hoặc coordinating/reduce overhead.

Để đánh giá trải nghiệm người dùng, dùng APM hoặc metrics ở client và theo dõi p50/p95/p99. `took` và slow log giúp xác định phần thời gian do Elasticsearch thực hiện.

## 20. Query logging và slow logs

### Query logging

Theo tài liệu hiện hành, Query logging là tính năng Stack Preview từ Elasticsearch 9.4 trở lên và không khả dụng trên Serverless. Nó ghi duration của toàn request tìm kiếm theo cách Elasticsearch đo, query type, index, outcome, shard counts và thông tin truy vết.

Bật có ngưỡng trong các môi trường hỗ trợ:

```http
PUT /_cluster/settings
{
  "persistent": {
    "elasticsearch.querylog.enabled": true,
    "elasticsearch.querylog.threshold": "500ms"
  }
}
```

Query logging hỗ trợ Query DSL, ES|QL, EQL và SQL. Log được ghi ở coordinating node và có cơ chế bất đồng bộ; nếu lưu lượng log vượt khả năng ghi, một số entry có thể bị drop. Query body và thông tin user có thể nhạy cảm, vì vậy hãy kiểm soát quyền đọc log, ngưỡng và thời gian bật.

Sau khi kết thúc điều tra, tắt tính năng nếu không còn nhu cầu:

```http
PUT /_cluster/settings
{
  "persistent": {
    "elasticsearch.querylog.enabled": false
  }
}
```

### Search và indexing slow logs

Slow logs ghi những thao tác vượt ngưỡng được cấu hình. Search slow logs ghi riêng query phase và fetch phase ở cấp shard; indexing slow log ghi các thao tác indexing chậm.

Ví dụ cấu hình tạm cho một nhóm index:

```http
PUT /orders-*/_settings
{
  "index.search.slowlog.threshold.query.warn": "2s",
  "index.search.slowlog.threshold.fetch.warn": "1s",
  "index.indexing.slowlog.threshold.index.warn": "2s"
}
```

Slow logs có thể tăng tải log và disk. Chỉ bật trên index liên quan, đặt threshold phù hợp và tắt sau khi điều tra. Search query logging là lựa chọn thống nhất hơn khi môi trường hỗ trợ; slow logs vẫn hữu ích cho shard-level search phase và là cách ghi nhận indexing operations chậm.

## 21. Đọc Index Stats để phân tích xu hướng

Lấy statistics của một index:

```http
GET /orders-2026/_stats/search,indexing,store,merge?level=shards
```

Các trường thường cần theo dõi:

- Search: `query_total`, `query_time_in_millis`, `fetch_total`, `fetch_time_in_millis`.
- Indexing: `index_total`, `index_time_in_millis`, `index_failed`, `is_throttled`, `throttle_time_in_millis`.
- Store: dung lượng index và shard.
- Merge: số merge đang chạy, tổng merge time và throttle time.

Index Stats mặc định trả `primaries` và `total`. `primaries` chỉ tính primary shards; `total` cộng primary và replica. Khi so sánh, phải dùng cùng một phạm vi.

Ví dụ tính average shard query execution time trong một cửa sổ:

```text
average_query_ms =
  delta(query_time_in_millis) / delta(query_total)
```

Đây là trung bình thời gian thực thi query ở các shard được thống kê, không phải p95 hoặc client latency. Nếu query chạy song song trên nhiều shard, tổng shard time có thể lớn hơn wall-clock time.

Counter là tích lũy; lấy hai mẫu cùng scope, xử lý reset do restart/relocation và tính delta. Không dùng một counter đơn lẻ để kết luận hiệu năng hiện tại.

## 22. Correlate heap, GC, CPU, disk, shard và latency

Các tín hiệu thường xuất hiện cùng nhau:

| Quan sát | Nguyên nhân có thể | Kiểm tra tiếp |
|---|---|---|
| Heap pressure cao, old GC thường xuyên, search latency tăng | Aggregation nặng, fielddata, oversharding hoặc heap thiếu | Old pool, GC logs, breakers, fielddata, shard count và query logs. |
| CPU cao, queue tăng, rejected tăng | Node quá tải, query/ingest nặng hoặc hotspot | Hot threads, thread pool, task list, shard placement. |
| Disk gần flood stage, indexing lỗi | Disk tăng nhanh, ILM/retention sai hoặc shard lệch | CAT allocation, FS stats, watermarks, shard sizes và ILM. |
| Cluster yellow kéo dài | Replica unassigned hoặc node/zone thiếu | CAT shards, allocation explain, node roles và awareness. |
| Cluster red | Primary unassigned hoặc mất shard copy | Allocation explain, logs, recovery và snapshot availability. |
| Client latency cao nhưng shard slow logs thấp | Network, queue, coordinating node, reduce phase hoặc client retry | APM, query logs, thread pool queue và network metrics. |
| Chỉ một node CPU/heap cao | Hotspot theo shard, routing hoặc node size khác biệt | So sánh node cùng tier, CAT shards và hot threads. |
| Indexing chậm, merge throttle cao | Segment merge hoặc disk I/O bị giới hạn | Index Stats merge, disk metrics, bulk size và refresh interval. |

Tương quan không chứng minh quan hệ nhân quả. Ví dụ GC và CPU cùng tăng có thể do một aggregation nặng tạo heap pressure; cần đối chiếu log và query cụ thể để xác nhận.

## 23. Quy trình điều tra một sự cố hiệu năng

Dùng trình tự sau để tránh thay đổi nhiều yếu tố cùng lúc:

1. **Xác định phạm vi**: toàn cluster, một data tier, một node, một index hay một loại request.
2. **Xác định thời gian**: thời điểm bắt đầu, thời lượng, workload tăng hay deployment/configuration change gần nhất.
3. **Đo trải nghiệm client**: lấy p50/p95/p99, timeout, retry và lỗi ứng dụng.
4. **Kiểm tra cluster health**: green/yellow/red, unassigned, initializing, relocating và pending tasks.
5. **So sánh node**: CPU, heap pressure, GC, disk, thread pool queue/rejections.
6. **Tìm workload gây tải**: query logs, slow logs, hot threads, tasks và index stats.
7. **Đặt một giả thuyết**: ví dụ shard hotspot, GC overhead, disk watermark hoặc queue saturation.
8. **Thay đổi có kiểm soát**: giảm query fan-out, tối ưu aggregation, tăng capacity hoặc sửa allocation.
9. **Đo lại trong cùng điều kiện**: so sánh latency, throughput, errors và resource metrics.
10. **Ghi lại nguyên nhân và cách xử lý**: lưu timestamp, node, index, query/task, metric trước/sau và hành động đã thực hiện.

Không xóa cache, tăng breaker limit, tăng watermark hoặc thay thread pool chỉ để làm biểu đồ đẹp hơn. Mọi thay đổi phải giải quyết nguyên nhân và giữ được biên an toàn cho node.

## 24. Các kịch bản troubleshooting

### Kịch bản A: Heap pressure cao và GC liên tục

- Xem old generation memory pressure theo node.
- Kiểm tra GC logs để xác định young/old collection frequency và duration.
- Xem breaker stats, fielddata và segment counts.
- Tìm aggregation/query lớn hoặc nhiều shard nhỏ.
- Giảm tải, tối ưu query/mapping, giảm oversharding hoặc tăng capacity nếu workload thực sự cần.

### Kịch bản B: CPU cao nhưng heap bình thường

- Xem CPU và load theo node role.
- Gọi Hot Threads API nhiều lần để nhận diện stack lặp lại.
- Kiểm tra thread pool active/queue/rejected và Tasks API.
- Xác định search, ingest, merge, script hay background task đang dùng CPU.
- Cân bằng shard, giới hạn concurrency hoặc scale tier nếu cần.

### Kịch bản C: Disk watermark và write block

- Xem disk available và shard allocation trên từng node.
- Kiểm tra low/high/flood-stage watermark và max headroom.
- Xác định index/shard chiếm dung lượng lớn, retention và ingest rate.
- Tăng disk/capacity, xóa dữ liệu hết hạn theo chính sách hoặc di chuyển shard có kiểm soát.
- Chỉ xác minh write block đã được tự gỡ sau khi disk giảm dưới high watermark; không xóa block khi filesystem vẫn thiếu chỗ.

### Kịch bản D: Cluster yellow hoặc red

- Xem `_cluster/health` và `_cat/shards`.
- Chọn một shard unassigned và gọi Allocation Explain.
- Kiểm tra node mất kết nối, disk, awareness, allocation filters và shard limits.
- Với primary không có bản sao hợp lệ, đánh giá restore từ snapshot.
- Theo dõi recovery đến khi shard đạt STARTED và health trở lại mục tiêu.

### Kịch bản E: Latency tăng nhưng CPU/heap bình thường

- So sánh client round-trip với `took`, query logs và shard slow logs.
- Kiểm tra thread pool queue và pending tasks.
- Xem adaptive replica selection và node response times nếu nhiều replica.
- Kiểm tra coordinating node, network, load balancer, client retries và aggregation reduce.
- Dùng Profile API cho một query đại diện sau khi đã xác định request chậm; profile có overhead và không thay thế đo latency end-to-end.

## 25. Alerting và dashboard

Alert nên dựa trên thời gian duy trì, xu hướng và mức ảnh hưởng nghiệp vụ.

| Alert | Điều kiện khởi đầu để đánh giá | Phản ứng |
|---|---|---|
| JVM memory pressure | Duy trì trên 85% | Điều tra old GC, shard count, query/aggregation và breaker. |
| GC overhead | Old GC thường xuyên hoặc collection time tăng mạnh | Đối chiếu heap pressure và workload. |
| CPU saturation | CPU trên 95% kéo dài cùng latency/queue tăng | Kiểm tra hot threads, task và node hotspot. |
| Disk low/high/flood | Watermark bị chạm hoặc disk free giảm nhanh | Tăng capacity, retention và shard placement. |
| Unassigned primary | Bất kỳ primary shard nào unassigned | Alert mức nghiêm trọng; điều tra ngay. |
| Yellow health | Replica unassigned kéo dài hơn thời gian recovery dự kiến | Kiểm tra node, awareness và allocation. |
| Thread pool rejected | Counter rejected tăng trong cửa sổ đo | Giảm tải, tối ưu hoặc scale. |
| Search/index latency | p95/p99 vượt SLO trong nhiều cửa sổ | Tách client, coordinating, shard và query latency. |
| Indexing failures | `index_failed` tăng hoặc bulk item errors tăng | Kiểm tra mapping, rejection và ingest pipeline. |

Các con số trên là điểm khởi đầu để thiết kế alert, không phải ngưỡng bắt buộc cho mọi hệ thống. Hãy thiết lập baseline theo giờ cao điểm, loại workload, data tier và SLO.

Dashboard nên có:

- Cluster health, node count, shard state và pending tasks.
- Heap pressure, GC count/time, CPU và load average theo node.
- Disk used/available, watermark và shard store size.
- Thread pool active/queue/rejected.
- Search/indexing throughput, p50/p95/p99 và error rate.
- Query/slow log volume, top indices và top nodes.
- Recovery, relocation và unassigned shards.

## 26. Thực hành giám sát trên cluster lab

Chạy các request sau trong Kibana Dev Tools hoặc API client với quyền giám sát phù hợp:

**Bước 1 — Chụp sức khỏe cluster**

```http
GET /_cluster/health
GET /_cluster/health?level=indices
```

**Bước 2 — So sánh node**

```http
GET /_cat/nodes?v=true&h=name,node.role,master,cpu,load_1m,heap.percent,disk.used_percent
GET /_nodes/stats/jvm,process,os,fs,thread_pool,breaker
```

**Bước 3 — Kiểm tra shard và disk**

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,docs,store,node
GET /_cat/allocation?v
```

**Bước 4 — Xem index stats**

```http
GET /orders-2026/_stats/search,indexing,store,merge?level=shards
```

**Bước 5 — Chẩn đoán CPU hoặc allocation**

```http
GET /_nodes/hot_threads?type=cpu&threads=5
POST /_cluster/allocation/explain
{
  "index": "orders-2026",
  "shard": 0,
  "primary": false
}
```

Lưu response và timestamp. Chờ một khoảng thời gian có workload đại diện rồi lấy mẫu lần hai. Tính delta cho GC, rejected, search và indexing counters; so sánh với latency ở client.

Không chủ động làm đầy disk, gây OOM hoặc dừng node production để thử các kịch bản. Nếu cần mô phỏng watermark hoặc shard failure, hãy dùng cluster lab/staging có dữ liệu kiểm thử.

## 27. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `heap.percent` cao trong một mẫu | Heap đang ở đoạn trước GC của chu kỳ sawtooth. | Theo dõi old generation memory pressure và GC trend. |
| Heap thấp nhưng RAM host cao | Filesystem cache, off-heap, swap hoặc process khác. | Xem OS/process memory và container limit. |
| GC count tăng nhưng latency không đổi | GC có thể ngắn và không gây nghẽn. | Theo dõi collection time, pause và request latency. |
| CPU cao chỉ trên một node | Hotspot theo shard, routing hoặc workload. | So sánh shard placement và hot threads. |
| Queue tăng nhưng CPU không cao | Thread bị block, I/O chậm hoặc concurrency bị giới hạn. | Dùng hot threads type wait/block, disk và network metrics. |
| Disk usage không cân bằng | Shard size/write load khác nhau hoặc tier placement. | Xem allocation và shard size; không ép cân bằng chỉ theo phần trăm disk. |
| Cluster yellow kéo dài | Replica không đủ node hoặc bị allocation decider từ chối. | Dùng Allocation Explain, kiểm tra awareness/filter/disk. |
| Cluster red | Primary shard unassigned. | Xác định shard và bản sao hợp lệ; đánh giá snapshot restore. |
| 429 rejected tăng | Thread pool queue hoặc breaker chạm giới hạn. | Xác định pool/breaker, giảm tải và scale. |
| Slow log thấp nhưng client latency cao | Slow log chỉ đo shard-level operation. | Kiểm tra client/APM, queue, network và coordinating node. |
| Query logging không xuất hiện | Tính năng không được hỗ trợ hoặc chưa bật. | Xác nhận Stack Preview 9.4+, không phải Serverless, kiểm tra threshold. |
| Stats giảm đột ngột | Node restart, shard relocation hoặc counter reset. | Dùng timestamp, node identity và tính delta an toàn. |

## 28. Bài tập thực hành

**Bài 1 — Heap và RAM.** Vì sao heap 40% vẫn có thể đi kèm RAM host 95%?

*Đáp án:* Elasticsearch còn dùng filesystem cache, off-heap/native memory và các tiến trình khác. Heap không đại diện toàn bộ RAM.

**Bài 2 — Heap pressure.** Vì sao nên theo dõi old generation pool thay cho một mẫu `heap.percent`?

*Đáp án:* Heap usage dao động theo chu kỳ G1GC; old generation pressure là rolling indicator phản ánh áp lực bộ nhớ dài hạn tốt hơn.

**Bài 3 — GC.** Node dành 12 giây trong 60 giây cho GC. GC time ratio xấp xỉ bao nhiêu?

*Đáp án:* 20% trong cửa sổ đó; cần đối chiếu với latency và GC event duration.

**Bài 4 — CPU.** CPU 98% trong một mẫu 500 ms có đủ để scale node không?

*Đáp án:* Chưa. Cần xem xu hướng, load, node peers, queue, latency và hot threads.

**Bài 5 — Thread pool.** Vì sao `rejected` tăng là tín hiệu quan trọng?

*Đáp án:* Nó cho biết task bị từ chối do thread pool quá tải hoặc queue đã bão hòa; counter phải được kiểm tra theo delta.

**Bài 6 — Disk watermark.** Điều gì xảy ra khi node chạm flood-stage mặc định?

*Đáp án:* Elasticsearch đặt write block `index.blocks.read_only_allow_delete` lên các index có shard nằm trên node đó để ngăn disk cạn.

**Bài 7 — Shard health.** Cluster yellow khác red như thế nào?

*Đáp án:* Yellow có tất cả primary active nhưng thiếu replica; red có ít nhất một primary unassigned và dữ liệu có thể không truy cập được.

**Bài 8 — Allocation Explain.** API nào giải thích vì sao replica unassigned?

*Đáp án:* `POST /_cluster/allocation/explain` với index, shard và `primary: false`.

**Bài 9 — Latency.** Vì sao shard slow log thấp không chứng minh client latency thấp?

*Đáp án:* Slow log đo shard execution, không bao gồm toàn bộ network, queue và client-side overhead.

**Bài 10 — Counter.** `query_time_in_millis` tăng từ 5.000 lên 8.000 và `query_total` tăng từ 100 lên 160. Average shard query time trong cửa sổ là bao nhiêu?

*Đáp án:* 3.000 / 60 = 50 ms mỗi query được thống kê; đây không phải p95 hay end-to-end latency.

**Bài 11 — Query logging.** Query logging có khả dụng trên Elasticsearch Serverless theo tài liệu hiện hành không?

*Đáp án:* Không. Tính năng này hiện được ghi là Stack Preview 9.4+ và Serverless Unavailable.

**Bài 12 — Chẩn đoán.** Client latency tăng, heap và CPU ổn định, shard slow log thấp. Cần kiểm tra gì tiếp?

*Đáp án:* APM/client round-trip, thread pool queue, coordinating node, network, retry và reduce phase.

## 29. Tài liệu tham khảo

- [Elastic — High JVM memory pressure](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-jvm-memory-pressure): memory pressure, old generation, GC logs và hướng xử lý heap.
- [Elastic — JVM settings](https://www.elastic.co/docs/reference/elasticsearch/jvm-settings): heap sizing, JVM options và GC logging.
- [Elastic — Circuit breaker errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors): breaker, HTTP 429 và giới hạn bảo vệ heap.
- [Elastic — Symptom: High CPU usage](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-cpu-usage): CPU, load, hot threads, oversharding và thread pools.
- [Elastic — Watermark errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors): low/high/flood-stage và xử lý write block.
- [Elastic — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings): disk allocation, watermark, rebalancing và shard allocation.
- [Elastic — Get node statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): JVM, OS, process, filesystem, thread pool và breaker metrics.
- [Elastic — Get index statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats): search, indexing, store, merge và shard-level statistics.
- [Elastic — Get cluster health API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health): trạng thái green/yellow/red và shard counts.
- [Elastic — Explain shard allocations API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain): giải thích allocation decisions và shard unassigned.
- [Elastic — Get hot threads API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-hot-threads): CPU, wait, block và memory thread sampling.
- [Elastic — Slow query and index logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs): query/fetch slow logs và indexing slow logs.
- [Elastic — Query logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/query-logs): duration, query context, outcome và giới hạn deployment.
- [Elastic — Stack monitoring](https://www.elastic.co/docs/deploy-manage/monitor/stack-monitoring): thu thập metrics/logs và hiển thị trong Kibana.
- [Elastic — Monitoring](https://www.elastic.co/docs/deploy-manage/monitor): AutoOps, Stack Monitoring và các lựa chọn theo deployment.

**Ghi nhớ:** Giám sát Elasticsearch cần đọc đồng thời heap pressure/GC, CPU/thread pools, disk watermarks, shard health và latency. Dùng Node/Index Stats để tìm xu hướng, CAT APIs để kiểm tra nhanh, logs/APM để xác định request gây tải và Allocation Explain để tìm nguyên nhân shard. Luôn so sánh theo thời gian và theo node cùng vai trò; một giá trị tức thời hiếm khi đủ để kết luận nguyên nhân.

