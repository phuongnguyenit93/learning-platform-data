# Nhận diện nút thắt ở collector, Kafka, storage hoặc query

Khi Jaeger v2 xử lý lượng trace lớn, triệu chứng như trace xuất hiện chậm, thiếu span, Search timeout hoặc Collector từ chối dữ liệu có thể bắt nguồn từ nhiều lớp khác nhau. Tăng replica của một thành phần bất kỳ không đảm bảo cải thiện toàn hệ thống: Collector có thể đang chờ Kafka, Kafka consumer có thể bị storage làm chậm, storage có thể quá tải vì indexing, còn Query có thể chậm do truy vấn quá rộng.

Muốn tìm đúng nút thắt, hãy đo tốc độ dữ liệu đi vào và đi ra ở từng chặng, theo dõi backlog, latency, lỗi và mức sử dụng tài nguyên. Nút thắt thường nằm ở nơi tốc độ xử lý bền vững thấp hơn tốc độ đầu vào trong một khoảng thời gian đủ dài. Bài viết này trình bày cách phân biệt bốn khu vực chính: Collector, Kafka (nếu có), trace storage và Jaeger Query.

## 1. Nhìn toàn bộ pipeline trước khi tối ưu

Một kiến trúc có Kafka làm buffer thường có luồng:

```text
Ứng dụng / OpenTelemetry SDK
             |
             | OTLP
             v
Collector ingest
  receiver -> processors -> Kafka exporter
             |
             v
          Kafka topic
             |
             v
Collector storage-writer
  Kafka receiver -> processors -> Jaeger storage exporter
             |
             v
        Trace storage
             |
             v
         Jaeger Query
             |
             v
        UI / API client
```

Không có Kafka thì Collector có thể export trực tiếp đến storage. Một số triển khai dùng Collector gateway hoặc Jaeger v2 chạy receiver, processor, storage exporter và Query trong cùng một tiến trình; khi đó vẫn cần phân biệt các pipeline và listener logic. Tên component, metric và cách scale phụ thuộc distribution cùng cấu hình Jaeger/Collector đang triển khai.

Mỗi chặng có một câu hỏi riêng:

| Chặng | Câu hỏi chẩn đoán | Dấu hiệu cần quan sát |
|---|---|---|
| SDK → Collector | Ứng dụng có gửi được trace không? | Export failures, retry, client queue, network errors |
| Collector ingest | Receiver có nhận và xử lý kịp không? | Accepted/refused spans, CPU, memory, batch, receiver latency |
| Collector → Kafka | Producer có ghi kịp không? | Export failures, producer latency, retries, bytes/records in |
| Kafka | Topic có hấp thụ backlog và giữ message đủ lâu không? | Consumer lag, partition health, disk, ISR, retention |
| Kafka → storage-writer | Consumer có đọc và chuyển tiếp kịp không? | Records consumed, consumer lag, rebalance, exporter queue |
| Storage | Backend có index và lưu span kịp không? | Write latency, rejection, queue, shard/compaction, disk/heap |
| Query | Người dùng có tìm và mở trace kịp không? | Search p95/p99, HTTP errors, Query CPU, storage read latency |

Không nên kết luận “Jaeger chậm” chỉ từ một biểu đồ CPU hoặc một trace link chưa mở được. Trước hết xác định dữ liệu bị chậm ở ingest, đang chờ trong buffer, đã ghi nhưng chưa truy vấn được, hay Query đang xử lý chậm.

## 2. Dùng bốn tín hiệu: traffic, latency, errors và saturation

Áp dụng bốn tín hiệu cho từng thành phần:

- **Traffic:** số span/record/request hoặc byte mỗi giây đi vào và đi ra.
- **Latency:** thời gian receiver, exporter, produce, consume, storage write/read và Query request hoàn tất.
- **Errors:** refused spans, failed exports, broker errors, storage rejections, HTTP 5xx và timeout.
- **Saturation:** CPU, memory, queue utilization, consumer lag, disk, connection pool và thread/worker queue.

Một thành phần có CPU thấp vẫn có thể là bottleneck nếu nó chờ network, broker hoặc storage. Ngược lại, CPU cao chưa chắc là nút thắt nếu throughput vẫn đáp ứng, latency ổn định và queue không tăng. Hãy kết hợp cả bốn tín hiệu cùng tốc độ đầu vào/đầu ra.

Một dấu hiệu mạnh của bottleneck là backlog tăng liên tục trong khi đầu vào ổn định. Ví dụ, Collector ghi 50.000 span/s vào Kafka nhưng storage-writer chỉ đọc và ghi thành công 35.000 span/s. Nếu chênh lệch kéo dài, consumer lag sẽ tăng khoảng 15.000 span/s theo đơn vị span tương đương (thực tế Kafka lag thường đo theo record/offset, không phải span). Tăng replica Collector ingest không giải quyết được tốc độ storage-writer hoặc backend.

## 3. Xác lập baseline và xác định phạm vi sự cố

Trước khi thay đổi cấu hình, ghi lại baseline trong giờ tải bình thường và giờ cao điểm:

1. Span rate theo service/environment và tổng byte rate.
2. Receiver accepted/refused spans ở từng Collector.
3. Exporter sent/failed spans, queue size/capacity và export latency.
4. Kafka records/bytes in, consumer lag và tuổi message cũ nhất chưa xử lý.
5. Storage write/read latency, rejection, indexing/compaction và dung lượng.
6. Query request rate, Search/trace-detail p95/p99 và HTTP errors.
7. CPU, memory, throttling, restart và số replica Ready.

Xác định phạm vi: tất cả service hay chỉ một service; toàn bộ trace hay một loại attribute; tất cả Query hay một replica; chỉ giờ cao điểm hay liên tục; trace mới bị chậm hay trace cũ cũng không mở được. Phạm vi giúp thu hẹp thành phần nghi ngờ và tránh scale sai lớp.

Giữ một vài Trace ID thử nghiệm và timestamp gửi. Nếu có thể, tạo trace canary qua đúng OTLP endpoint và kiểm tra nó ở Jaeger Query. Canary cho biết đường đi end-to-end có hoạt động hay không; metrics từng hop cho biết nó đang dừng ở đâu.

## 4. Phát hiện bottleneck ở Collector ingest

Collector ingest thường là điểm đầu tiên nhận burst từ SDK. Các dấu hiệu cần kiểm tra:

- Receiver accepted spans tăng nhưng exporter sent spans thấp hơn kéo dài.
- Receiver refused spans hoặc exporter send failures tăng.
- CPU throttling, memory working set cao, OOMKilled hoặc Pod restart.
- Batch flush chậm, queue gần đầy hoặc queue utilization tăng.
- Network connection đến Kafka/storage không ổn định.
- Một số Collector replica nhận tải lệch đáng kể.

Các metric thường gặp trong OpenTelemetry Collector có thể gồm `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, cùng metric queue và processor. Tên, label và trạng thái deprecated thay đổi theo phiên bản Collector; kiểm tra endpoint telemetry thực tế thay vì giả định mọi metric đều có mặt.

### So sánh tốc độ nhận và tốc độ export

Ví dụ PromQL minh họa nếu các metric tương ứng được expose:

```promql
# Tốc độ span receiver chấp nhận
sum by (receiver) (
  rate(otelcol_receiver_accepted_spans[5m])
)

# Tốc độ span exporter gửi thành công
sum by (exporter) (
  rate(otelcol_exporter_sent_spans[5m])
)

# Tốc độ span receiver từ chối
sum by (receiver) (
  rate(otelcol_receiver_refused_spans[5m])
)

# Tốc độ export thất bại
sum by (exporter) (
  rate(otelcol_exporter_send_failed_spans[5m])
)
```

Các metric có thể có label khác nhau hoặc không tồn tại ở Jaeger v2 distribution cụ thể. Chỉ so sánh những metric cùng đơn vị và cùng phạm vi pipeline. Receiver accepted và exporter sent có thể lệch tạm thời do batch/queue; điều cần chú ý là khoảng cách kéo dài cùng queue growth hoặc refused spans.

### Kiểm tra processor, batch và memory limiter

Batch processor gom span trong RAM; nó không làm tăng năng lực xử lý của exporter. Batch quá lớn có thể tăng memory và thời gian chờ; batch quá nhỏ có thể tạo nhiều request downstream. `memory_limiter` bảo vệ tiến trình khỏi vượt giới hạn bộ nhớ nhưng có thể từ chối telemetry khi áp lực cao.

Kiểm tra:

- `send_batch_size`, `send_batch_max_size` và `timeout` có phù hợp với kích thước trace và tốc độ đến không.
- Có processor filter/drop nào loại span theo policy không.
- Memory limiter có refused data hay không.
- Batch/exporter queue có tăng trong thời gian backend chậm không.
- CPU limit có gây throttling không.
- Một Collector có quá nhiều receiver/exporter pipeline hoặc nhận tải lệch không.

Đừng tăng batch size để chữa exporter chậm nếu queue phía sau đã đầy. Điều đó có thể làm tăng bộ nhớ và failure window mà không tăng throughput cuối cùng.

## 5. Phân biệt Collector CPU-bound, memory-bound và downstream-bound

| Dấu hiệu | Khả năng | Cách xác minh |
|---|---|---|
| CPU cao, throttling cao, queue tăng | Collector CPU-bound | So sánh CPU usage/limit, processor cost và throughput mỗi replica |
| Memory tăng, GC/restart/OOM | Memory-bound hoặc batch/queue quá lớn | Kiểm tra heap/working set, batch, queue capacity và kích thước span |
| CPU thấp, export latency cao, queue tăng | Downstream/network-bound | Kiểm tra broker/storage latency, DNS, TLS, connection và exporter logs |
| Một replica nhận nhiều hơn các replica khác | Routing/load balancing không đều | So sánh per-pod accepted spans, connection reuse và endpoint distribution |
| Refused spans tăng khi downstream chậm | Backpressure lan ngược | Xem memory limiter, queue full và retry behavior |

Scale Collector ingest theo chiều ngang có ích khi mỗi replica bị giới hạn CPU/network hoặc cần phân tán kết nối. Nhưng nếu downstream không thể tiêu thụ nhanh hơn, thêm Collector có thể chỉ đẩy backlog sang Kafka hoặc storage nhanh hơn và làm tăng chi phí.

## 6. Phát hiện bottleneck ở Kafka

Kafka chỉ xuất hiện trong kiến trúc có tầng buffer. Nó giúp tách ingest khỏi storage-writer, nhưng broker và consumer cũng có giới hạn. Các tín hiệu quan trọng:

- Producer record/byte rate và request latency.
- Producer retries, errors và batch/request size.
- Consumer records consumed và consumer lag theo partition.
- Tuổi message cũ nhất chưa xử lý so với retention còn lại.
- Under-replicated/offline partitions, ISR changes và broker request latency.
- Broker disk usage, network throughput và controller/broker availability.
- Partition assignment và rebalance frequency của consumer group.

Consumer lag thường đo khoảng cách offset giữa log end và consumer committed/current offset. Nó không đồng nghĩa chính xác với số span: một record có thể chứa nhiều span hoặc batch telemetry. Vì vậy, dùng lag để theo dõi xu hướng backlog và kết hợp records consumed/bytes cùng Collector metrics để hiểu lượng dữ liệu.

### Producer và consumer có theo kịp nhau không?

Ví dụ:

- Collector ingest produce 8.000 record/s.
- Storage-writer consume 6.000 record/s.
- Lag tăng xấp xỉ 2.000 record/s nếu các tốc độ ổn định.

Trong trường hợp này, Kafka đang hấp thụ chênh lệch nhưng không loại bỏ bottleneck. Cần kiểm tra consumer và storage. Nếu producer không gửi được record và exporter errors tăng, điều tra broker, ACL, TLS, partition leader hoặc network.

### Partition giới hạn mức song song

Trong một consumer group, một partition tại một thời điểm được gán cho tối đa một consumer đang hoạt động. Nếu topic có 6 partition và group có 12 consumer, tối đa 6 consumer có thể đọc partition song song; consumer dư không làm tăng throughput.

Tăng partition có thể tăng song song, nhưng cần cân nhắc:

- Throughput thực tế mỗi partition và broker.
- Storage có thể xử lý thêm consumer hay không.
- Key/partitioning có giữ các span cùng trace ở cùng partition nếu tail sampling cần điều đó không.
- Chi phí file handle, replication, rebalance và metadata.
- Retention và dung lượng broker.

Không tăng partition chỉ vì lag cao. Nếu storage writer hoặc backend đã bão hòa, tăng consumer/partition có thể làm storage bị quá tải hơn.

## 7. Xác định bottleneck nằm ở consumer hay storage

Consumer lag tăng có thể do consumer không đọc Kafka đủ nhanh, nhưng nguyên nhân thường là exporter phía sau đang chờ storage. Hãy kết hợp:

| Consumer/Kafka | Storage exporter/backend | Diễn giải có thể |
|---|---|---|
| Lag tăng, records consumed thấp, exporter latency thấp | Storage bình thường | Consumer thiếu replica, partition ít, CPU/network hoặc rebalance |
| Lag tăng, exporter queue tăng, storage write latency cao | Backend chậm | Storage là bottleneck; consumer đang bị downstream backpressure |
| Lag thấp, producer errors tăng | Broker/producer path | Kafka ingest đang lỗi nhưng consumer vẫn bắt kịp phần đã ghi |
| Lag tăng, broker disk/network bão hòa | Kafka cluster | Broker có thể là bottleneck hoặc retention/replication tạo áp lực |
| Lag giảm nhưng trace chưa tìm thấy | Storage indexing/Query visibility | Consumer đã đọc nhưng cần kiểm tra exporter success, storage refresh và Query |

Một consumer có thể commit offset theo semantics riêng của receiver/exporter. Nếu offset được commit trước khi storage write hoàn tất, sự cố có thể gây mất dữ liệu; nếu commit sau write, retry/rebalance có thể tạo duplicate. Không dùng lag bằng 0 làm bằng chứng duy nhất rằng mọi span đã được ghi bền vững.

## 8. Phát hiện bottleneck ở trace storage

Storage thường là giới hạn lớn nhất khi throughput tăng, vì nó phải index, lưu và phục vụ Search. Với Elasticsearch/OpenSearch, theo dõi:

- Indexing latency, bulk rejection và write thread-pool queue.
- Search latency, search thread-pool queue/rejection.
- CPU, heap, garbage collection và old-generation pressure.
- Disk throughput, IOPS, disk watermarks và segment/merge activity.
- Shard count, shard size, replica health và cluster state.
- Refresh/indexing pressure, mapping explosion và high-cardinality fields.
- Network giữa storage nodes, Collector writer và Query.

Với Cassandra hoặc backend khác, tín hiệu tương ứng có thể là write/read latency, pending compactions, dropped mutations, tombstones, disk pressure, consistency errors và replica health. Không áp dụng dashboard Elasticsearch cho Cassandra; chọn metric theo storage plugin thực tế.

### Dấu hiệu storage write-bound

- Exporter gửi thất bại hoặc queue tăng trong khi Collector/Kafka còn khỏe.
- Bulk request latency tăng và backend trả 429/rejection hoặc timeout.
- Write thread pool queue tăng, CPU/heap/disk cùng chịu áp lực.
- Kafka lag tăng đồng thời storage write latency tăng.
- Trace mới xuất hiện trễ, nhưng trace cũ vẫn mở được.

### Dấu hiệu storage read-bound

- Ingestion và exporter sent ổn định, consumer lag thấp.
- Search p95/p99 tăng, storage search latency và queue tăng.
- Query CPU có thể thấp trong khi backend CPU/heap cao.
- Một số query time range rộng hoặc tag cardinality cao làm thời gian đọc tăng mạnh.
- Trace detail theo ID chậm khi trace chứa rất nhiều span hoặc response lớn.

Read-bound và write-bound có thể xảy ra cùng lúc. Tách metric ingest/write với Query/read giúp tránh scale nhầm Query khi backend indexing đang quá tải.

## 9. Kiểm tra Elasticsearch/OpenSearch khi storage là nghi phạm

Một số API hữu ích trong cluster thử nghiệm hoặc theo quyền vận hành:

```http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices/jaeger-*?v
GET /_cat/shards/jaeger-*?v
GET /_cat/thread_pool/write,search?v
GET /_nodes/stats/jvm,process,fs,thread_pool,indices
```

Tên index phụ thuộc cấu hình Jaeger storage và index prefix. API `_cat` và node stats có thể khác giữa phiên bản Elasticsearch/OpenSearch; xác minh API tương thích và quyền truy cập. Không cấp quyền admin cho Query hoặc Collector chỉ để đọc các API quản trị này; dùng identity monitoring riêng.

Kiểm tra các dấu hiệu:

- Cluster health vàng/đỏ kéo dài hoặc shard unassigned.
- Write/search queue và rejected count tăng.
- Heap pressure/GC kéo dài.
- Disk watermark hoặc I/O latency cao.
- Quá nhiều shard nhỏ, mapping field tăng nhanh hoặc index rollover không hợp lý.
- Replica/primary phân bố lệch trên node.

Nếu storage write-bound, xem lại shard/index strategy, bulk sizing, refresh/replica policy và năng lực node theo hướng dẫn backend. Không tắt replica hoặc giảm durability trong production chỉ để tăng benchmark mà chưa đánh giá rủi ro dữ liệu.

## 10. Phát hiện bottleneck ở Jaeger Query

Query là đường đọc. Khi người dùng báo UI chậm hoặc Search timeout, đo:

- Request rate theo route: Search, trace detail, services, operations, dependencies.
- p50/p95/p99 latency theo route.
- HTTP 4xx, 5xx, 429 và timeout.
- Request concurrency, response bytes và số span mỗi trace.
- Query CPU, memory, GC nếu có, restart và CPU throttling.
- Storage read latency và connection pool saturation.
- Gateway upstream latency, authentication time và 502/504.

Nếu Query CPU cao, nhiều request đồng thời và storage latency bình thường, Query có thể là bottleneck. Nếu Query CPU thấp nhưng request chờ lâu, kiểm tra storage, network, connection pool và gateway. Nếu API trả nhanh nhưng UI vẫn chậm, browser có thể đang parse/render trace rất lớn hoặc tải static assets chậm.

Tách Search với trace detail:

| Thao tác | Tải thường gặp | Hướng điều tra |
|---|---|---|
| Search theo service/time range | Query index và filter nhiều document | Time range, tag mapping, storage search latency, result limit |
| Trace detail theo ID | Đọc các span của một trace | Span count, event count, response bytes, storage lookup |
| Service/operation listing | Metadata/index query | Cache behavior, storage metadata và request rate |
| Dependency query | Aggregation hoặc dữ liệu dependency | Khoảng thời gian, dữ liệu dependency và storage aggregation |

Thêm Query replica chỉ giúp khi Query compute/concurrency là giới hạn và storage còn dư năng lực. Nếu storage đã bão hòa, thêm Query replica có thể tăng số request đọc đồng thời và làm backend chậm hơn.

## 11. Dùng trace canary để xác định vị trí dữ liệu bị chậm

Tạo trace canary định kỳ qua cùng đường ingest production (hoặc staging tương đương) và ghi nhận:

1. Thời điểm SDK gửi.
2. Thời điểm Collector receiver chấp nhận.
3. Thời điểm producer ghi record vào Kafka nếu có.
4. Thời điểm consumer đọc record.
5. Thời điểm storage exporter xác nhận ghi.
6. Thời điểm Query API tìm thấy trace.
7. Thời điểm UI hiển thị waterfall usable.

Các mốc này giúp chia latency end-to-end thành từng đoạn. Ví dụ, produce nhanh nhưng consume chậm gợi ý Kafka consumer/storage-writer; consume nhanh nhưng storage write chậm gợi ý backend; storage write thành công nhưng Query Search chậm gợi ý indexing/read path; API nhanh nhưng browser chậm gợi ý frontend/render.

Canary cần sampling policy cho phép giữ lại, dùng service/operation riêng và payload nhỏ, không chứa dữ liệu thật. Nếu có multi-tenant hoặc nhiều cluster, chạy canary riêng theo từng luồng quan trọng. Một canary thành công không chứng minh mọi service đều gửi đúng context hoặc không bị filter.

## 12. Cây quyết định tìm bottleneck

```text
Trace canary có xuất hiện trong Jaeger không?
              |
       +------+------+
       |             |
      Không          Có nhưng chậm
       |             |
       v             v
Receiver accepted?  UI/API chậm?
  |         |         |
 Không     Có        +----------------+
  |         |         |                |
  v         v        Search chậm    Render chậm
SDK/network Collector  |                |
           queue      v                v
             |     Query metrics    Browser/assets/
             v     và storage read  response size
       Kafka produce?
          |      |
        Không    Có
          |      |
          v      v
      Broker   Consumer lag?
      /exporter   |       |
                 Có      Không
                  |        |
                  v        v
             Storage write? Storage read /
               |       |    Query path
             Chậm    Bình thường
               |       |
               v       v
           Storage   Consumer/offset/
           backend   indexing visibility
```

Cây quyết định là hướng dẫn khoanh vùng, không thay thế metrics. Nếu không có Kafka, bỏ nhánh Kafka và kiểm tra trực tiếp Collector exporter/queue đến storage. Nếu Query và storage chạy chung tiến trình, dùng metric/log theo component và thời gian request để phân biệt phần đọc với phần ghi.

## 13. Bảng triệu chứng và thành phần nghi ngờ

| Triệu chứng | Thành phần nghi ngờ đầu tiên | Bằng chứng cần tìm |
|---|---|---|
| Receiver refused spans tăng | Collector ingest | Memory limiter, CPU throttling, queue full, receiver errors |
| Receiver accepted cao, exporter sent thấp | Collector exporter/downstream | Export latency, send failures, queue utilization |
| Kafka produce latency/errors tăng | Broker hoặc producer config/network | Broker request latency, ACL/TLS, partition leader, retries |
| Consumer lag tăng cùng storage write latency | Storage | Bulk/write rejection, queue, heap/disk/compaction |
| Consumer lag tăng nhưng storage bình thường | Consumer capacity/Kafka partition | Consumer CPU, rebalance, partition count, poll/processing time |
| Ingestion khỏe nhưng Search p95 tăng | Storage read hoặc Query | Search thread pool, Query route latency, index health |
| Chỉ trace lớn mở chậm | Storage read, serialization hoặc browser | Span count, response bytes, render time |
| Query p95 tốt nhưng UI chậm | Gateway/frontend | Static assets, auth latency, browser network/render |
| Trace thiếu span trong khi canary đủ | SDK propagation, sampling hoặc processor filter | Parent/child IDs, sampling decision, filter/drop metrics |
| Trace mới chậm, trace cũ bình thường | Ingestion/write/indexing | Collector queue, Kafka lag, storage write/refresh |

## 14. Tránh những biện pháp scale sai lớp

Một số phản ứng dễ làm hệ thống tốn kém hơn mà không giải quyết nguyên nhân:

- **Tăng Collector khi storage đã quá tải:** làm tốc độ produce tăng và backlog phình nhanh hơn.
- **Tăng Kafka partition khi consumer bị storage block:** tăng song song nhưng không tăng write capacity của backend.
- **Tăng consumer vượt số partition:** consumer dư không nhận partition và không tăng throughput.
- **Tăng Query replica khi storage read đã bão hòa:** tăng concurrency và áp lực lên storage.
- **Tăng batch size khi memory đã cao:** làm tăng buffer RAM và nguy cơ OOM.
- **Tăng timeout khi backend từ chối ghi:** kéo dài request và queue mà không tăng khả năng phục hồi.
- **Giảm sampling để giảm tải mà không đo tác động:** có thể làm mất khả năng điều tra các lỗi hiếm; cần policy có chủ đích.
- **Tắt replica/độ bền storage để tăng throughput:** có thể làm tăng nguy cơ mất dữ liệu khi node lỗi.

Trước khi scale, xác định service rate của lớp đang nghẽn, queue/backlog và headroom của lớp kế tiếp. Thay đổi một biến mỗi lần trong staging hoặc theo rollout có kiểm soát để biết tác động.

## 15. Quy trình chẩn đoán có hệ thống

1. Ghi nhận triệu chứng và thời điểm bắt đầu; lấy Trace ID mẫu nếu có.
2. Xác định trace thiếu, trace đến chậm, Search chậm hay UI render chậm.
3. Kiểm tra receiver accepted/refused và exporter sent/failed trên từng Collector replica.
4. Nếu có Kafka, so sánh producer rate, consumer rate, lag theo partition và broker health.
5. Kiểm tra storage write latency/rejection nếu dữ liệu đang ingest chậm.
6. Kiểm tra storage read latency và Query route p95/p99 nếu trace đã ghi nhưng Search chậm.
7. Đối chiếu CPU, memory, throttling, disk, network và queue với thời điểm latency tăng.
8. Kiểm tra log lỗi theo request/trace ID; tránh log payload nhạy cảm.
9. Chọn một giả thuyết và thay đổi một yếu tố có thể đảo ngược.
10. Đo lại throughput, backlog, latency và errors; xác nhận nút thắt đã dịch chuyển hay được giải quyết.
11. Ghi lại baseline, thay đổi, kết quả và ngưỡng cảnh báo mới.

Sau khi xử lý một bottleneck, nút thắt có thể chuyển sang lớp kế tiếp. Ví dụ mở rộng storage writer làm Kafka lag giảm nhưng storage write latency tăng; điều đó cho thấy storage đang trở thành giới hạn mới. Tiếp tục theo dõi toàn pipeline sau mỗi lần scale.

## 16. Bài thực hành: tạo tải và tìm nút thắt trong staging

Thực hiện trên môi trường staging có thể kiểm soát tải:

1. Gửi một lượng trace nền ổn định qua OTLP và ghi lại Trace ID canary.
2. Thu thập baseline receiver accepted/refused, exporter sent/failed, Kafka lag (nếu có), storage write/read latency và Query p95/p99.
3. Tăng tải theo từng bước nhỏ, giữ nguyên cấu hình để quan sát điểm queue bắt đầu tăng.
4. Nếu Collector CPU/throttling hoặc refused spans tăng trước, kiểm tra processor, batch, memory limiter và replica distribution.
5. Nếu Kafka producer lỗi hoặc broker bão hòa, kiểm tra partition leader, replication, network và producer settings.
6. Nếu consumer lag tăng cùng storage write latency/rejections, kiểm tra backend write path.
7. Nếu ingestion ổn định nhưng Search chậm, tạo các truy vấn có time range/filters khác nhau và đo Query cùng storage read path.
8. Mở một trace nhỏ và một trace lớn để so sánh API latency, response bytes và browser render time.
9. Thay đổi một yếu tố tại một thời điểm (ví dụ thêm một Collector replica, tăng consumer trong giới hạn partition hoặc điều chỉnh storage capacity) rồi đo lại.
10. Khôi phục tải nền, kiểm tra backlog đã giảm và trace canary vẫn tìm thấy đầy đủ.
11. Ghi kết luận: bottleneck ban đầu, metric chứng minh, thay đổi đã thử và giới hạn mới nếu bottleneck dịch chuyển.

Không thực hiện stress test hoặc cố ý làm đầy disk/queue trên production. Chọn giới hạn tải, thời gian chạy và tiêu chí dừng rõ ràng; bảo đảm staging có dữ liệu giả và có thể phục hồi.

## 17. Checklist vận hành và capacity review

- [ ] Có sơ đồ pipeline thực tế từ SDK đến Query, ghi rõ Kafka có/không.
- [ ] Mỗi hop có traffic, latency, errors và saturation metrics.
- [ ] Receiver accepted/refused và exporter sent/failed được theo dõi theo Collector replica.
- [ ] Queue utilization, capacity và persistent storage state được giám sát.
- [ ] Kafka producer/consumer rate, lag, partition health, retention và broker disk được theo dõi.
- [ ] Consumer concurrency không vượt quá giới hạn partition hữu ích.
- [ ] Storage write/read latency, rejection, queue, disk/heap/shard hoặc compaction được theo dõi.
- [ ] Query Search và trace detail có latency/error metrics riêng.
- [ ] Có trace canary qua đúng ingest, storage và Query path.
- [ ] Metric labels tránh Trace ID, span ID, user ID và URL động.
- [ ] Dashboard phân biệt ingestion delay, indexing delay và query latency.
- [ ] Có ngưỡng backlog/oldest-message-age trước khi chạm retention.
- [ ] Mỗi thay đổi scale được kiểm chứng bằng throughput và latency end-to-end.
- [ ] Có runbook cho Collector overload, Kafka lag, storage rejection và Query timeout.
- [ ] Đã thử tải tăng dần và failure scenarios trong staging.

Nhận diện đúng nút thắt đòi hỏi đo cả tốc độ dữ liệu và backlog tại từng chặng. Collector bottleneck thường thể hiện qua refused spans, CPU/memory pressure hoặc exporter queue; Kafka bottleneck qua producer errors, broker saturation hoặc consumer lag; storage bottleneck qua write/read latency, rejection và tài nguyên backend; Query bottleneck qua Search/trace-detail latency và lỗi API. Kết hợp các tín hiệu này với trace canary và trải nghiệm mở trace giúp xác định nơi dữ liệu đang bị giữ hoặc truy vấn đang bị chậm. Chỉ scale thành phần đã được chứng minh là giới hạn, rồi đo lại toàn pipeline vì bottleneck có thể chuyển sang lớp kế tiếp.

## Tài liệu tham khảo

- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 - Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [OpenTelemetry Collector - Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry Collector - Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Apache Kafka - Monitoring](https://kafka.apache.org/documentation/#monitoring)
- [Elasticsearch - Cluster health API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cluster-health.html)
- [OpenSearch - Cluster health](https://docs.opensearch.org/latest/api-reference/cluster-api/cluster-health/)
- [Prometheus - Histograms](https://prometheus.io/docs/practices/histograms/)
