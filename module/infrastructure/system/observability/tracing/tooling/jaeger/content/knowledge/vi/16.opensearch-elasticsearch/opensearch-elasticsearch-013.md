# Theo dõi sức khỏe cụm, lỗi ghi, độ trễ truy vấn và dung lượng

## Mục tiêu và bối cảnh

Jaeger v2 có thể dùng Elasticsearch hoặc OpenSearch làm backend lưu trace. Khi lưu lượng tăng, sự cố không nhất thiết xuất hiện ngay ở Jaeger UI: cụm storage có thể chuyển sang trạng thái yellow/red, write thread pool bị từ chối, bulk request timeout, truy vấn search chậm hoặc dung lượng đĩa chạm watermark. Hệ quả là trace đến muộn, thiếu span, không tìm thấy trace mới hoặc thao tác tìm kiếm mất nhiều thời gian.

Theo dõi Jaeger storage cần nhìn cả hai phía. Jaeger cho biết ứng dụng gửi được bao nhiêu span, exporter có gửi thất bại hay không và query service có gặp lỗi khi gọi backend không. Elasticsearch/OpenSearch cho biết cluster health, shard allocation, disk, JVM, thread pool, indexing và search latency. Chỉ nhìn một phía sẽ khó xác định lỗi nằm ở ingest pipeline, storage hay query.

Bài học này thuộc chương **OpenSearch và Elasticsearch** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là xây dựng baseline, đọc cluster health, phát hiện lỗi ghi và độ trễ truy vấn, ước lượng dung lượng theo ingest rate và retention, rồi thiết lập runbook để chẩn đoán Jaeger storage trong vận hành.

## Luồng dữ liệu cần giám sát

Trong Jaeger v2, trace thường đi qua các thành phần sau:

```mermaid
flowchart LR
    APP[Ứng dụng OpenTelemetry] -->|OTLP gRPC/HTTP| RX[Jaeger receiver]
    RX --> PR[Processors]
    PR --> EX[Jaeger storage exporter]
    EX -->|Bulk/index requests| ES[(Elasticsearch / OpenSearch)]
    ES --> Q[Jaeger Query]
    Q --> UI[Jaeger UI / Query API]
    RX -.-> JM[Jaeger internal telemetry]
    EX -.-> JM
    Q -.-> JM
    ES -.-> BM[Cluster metrics and logs]
```

Các điểm giám sát:

1. **Ứng dụng và OTLP receiver:** số span gửi đi, số span receiver chấp nhận/từ chối.
2. **Processor:** số span bị drop, memory limiter, batch size và queue pressure.
3. **Storage exporter:** số span gửi thành công, lỗi gửi, retry, timeout và queue đầy.
4. **Elasticsearch/OpenSearch:** cluster health, node availability, shard state, disk, JVM, indexing pressure và thread pool.
5. **Jaeger Query:** request rate, query latency, backend error và số lần search bị từ chối.
6. **Jaeger UI/API:** khả năng tìm trace theo ID và theo service/time range.

Khi Trace Search không thấy trace, hãy lần theo luồng từ receiver đến storage. Khi trace đã được ghi nhưng UI phản hồi chậm, tập trung vào query service và search backend. Hai nhóm vấn đề có thể xảy ra đồng thời nếu cụm đang quá tải.

## Xây dựng baseline trước khi có sự cố

Một chỉ số riêng lẻ hiếm khi đủ để kết luận cụm có vấn đề. Hãy ghi baseline trong thời gian hệ thống hoạt động bình thường:

| Nhóm | Baseline cần lưu | Mục đích |
|---|---|---|
| Ingest | Span/giây, bytes/giây, accepted/refused, exporter failures | Biết lưu lượng bình thường và mức lỗi nền. |
| Cluster | Health, node count, primary/replica shards, relocating/unassigned shards | Phát hiện node mất hoặc shard allocation bất thường. |
| Write | Indexing rate, write/bulk queue, rejected count, indexing latency | Nhận ra áp lực ingest và backpressure. |
| Query | Search rate, search queue/rejections, query P50/P95/P99 | Phân biệt query chậm do backend hay do Jaeger. |
| JVM/host | Heap usage, GC pause, CPU, memory, disk I/O | Phát hiện node bị giới hạn tài nguyên. |
| Capacity | Disk used/free, index store size, growth per day | Dự báo thời điểm chạm watermark. |
| Lifecycle | Retention, rollover, delete/ISM/ILM job status | Xác nhận dữ liệu cũ được xử lý đúng chính sách. |

Ghi baseline theo từng môi trường và từng cluster. Một cụm test nhỏ không thể dùng làm chuẩn trực tiếp cho production. Khi lưu lượng có chu kỳ theo giờ/ngày, so sánh cùng khung giờ để tránh cảnh báo sai do traffic bình thường tăng theo lịch.

## Kiểm tra cluster health

Elasticsearch và OpenSearch cung cấp Cluster Health API. Ví dụ dùng biến môi trường cho endpoint và credentials:

```bash
export ES_URL="https://search.internal:9200"
export ES_USER="jaeger-monitor"
export ES_PASS="<inject-from-secret-store>"

curl --fail --silent --show-error \
  --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cluster/health?pretty"
```

Response có các trường quan trọng như `status`, `number_of_nodes`, `active_primary_shards`, `active_shards`, `relocating_shards`, `initializing_shards` và `unassigned_shards`.

| Trạng thái | Ý nghĩa | Cách đánh giá |
|---|---|---|
| `green` | Primary và replica shards đều được phân bổ | Cluster đang có đủ shard allocation theo cấu hình hiện tại. Vẫn cần kiểm tra latency, rejected writes và disk. |
| `yellow` | Primary shards đã được phân bổ nhưng một số replica chưa được phân bổ | Dữ liệu primary thường vẫn đọc/ghi được, nhưng redundancy suy giảm. Kiểm tra node count, allocation rules và replica settings. |
| `red` | Ít nhất một primary shard chưa được phân bổ | Một phần dữ liệu có thể không truy cập được; cần xử lý ưu tiên cao. |

`green` không có nghĩa là mọi thứ khỏe mạnh. Cluster có thể green nhưng search latency cao, write queue đầy hoặc disk gần watermark. Ngược lại, một cụm một node có replica được cấu hình có thể yellow chỉ vì không có node thứ hai để đặt replica; điều này vẫn có nghĩa không có redundancy.

### Kiểm tra node và shard

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/nodes?v&h=name,ip,node.role,heap.percent,ram.percent,cpu,load_1m,disk.used_percent"

curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/shards/jaeger-prod-*?v"
```

Lệnh đầu giúp phát hiện node có heap, CPU hoặc disk cao bất thường. Lệnh thứ hai hiển thị trạng thái shard của các index có prefix `jaeger-prod-` trong ví dụ. Thay prefix theo cấu hình Jaeger thực tế.

Nếu shard ở trạng thái `UNASSIGNED`, kiểm tra allocation explain API:

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  -X GET "${ES_URL}/_cluster/allocation/explain?pretty" \
  -H "Content-Type: application/json" \
  -d '{}'
```

Kết quả giải thích vì sao shard không thể được đặt, ví dụ thiếu node phù hợp, disk watermark, allocation awareness hoặc giới hạn số shard. Không giải quyết yellow bằng cách tắt replica hàng loạt nếu production cần khả năng chịu lỗi node.

## Theo dõi dung lượng đĩa và disk watermark

Storage backend có thể từ chối ghi hoặc chuyển index sang trạng thái read-only khi disk vượt ngưỡng bảo vệ. Elasticsearch/OpenSearch dùng các disk watermark để tránh node cạn dung lượng; ngưỡng và hành vi chính xác phụ thuộc phiên bản và cluster settings.

Kiểm tra allocation và dung lượng index:

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/allocation?v&h=node,disk.percent,disk.used,disk.avail,disk.total"

curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/indices/jaeger-prod-*?v&s=store.size:desc&h=health,status,index,pri,rep,docs.count,store.size,pri.store.size"
```

Quan sát:

- Disk usage theo từng node, không chỉ tổng dung lượng toàn cluster.
- Index tăng nhanh nhất và tốc độ tăng theo ngày.
- Chênh lệch giữa `pri.store.size` và `store.size`, phản ánh phần replica được tính vào dung lượng index.
- Shard có kích thước mất cân đối hoặc phân bố không đều giữa các node.
- Index bị block read-only sau khi chạm flood-stage watermark.

Khi disk watermark bị vượt:

1. Xác định node và filesystem đang cạn.
2. Kiểm tra index nào chiếm nhiều dung lượng và tốc độ tăng.
3. Kiểm tra rollover/retention job có chạy không.
4. Mở rộng disk hoặc node theo kế hoạch capacity nếu cần.
5. Xóa dữ liệu chỉ qua lifecycle policy đã được phê duyệt; không xóa index đang cần cho incident.
6. Sau khi disk xuống dưới ngưỡng, kiểm tra index block và allocation state theo hướng dẫn của phiên bản backend.

Không tắt disk watermark để ép Jaeger tiếp tục ghi. Điều đó có thể làm node mất khả năng hoạt động và tăng nguy cơ mất dữ liệu.

## Phát hiện lỗi ghi trace

Lỗi ghi có thể xuất hiện ở OTLP receiver, processor, Jaeger storage exporter hoặc backend. Hãy phân biệt số span được receiver chấp nhận với số span exporter gửi thành công.

### Theo dõi telemetry của Jaeger

Jaeger v2 dựa trên OpenTelemetry Collector components. Tùy phiên bản và mức telemetry được bật, các metric nội bộ thường gặp gồm:

| Metric | Ý nghĩa vận hành |
|---|---|
| `otelcol_receiver_accepted_spans` | Số span receiver chấp nhận. |
| `otelcol_receiver_refused_spans` | Số span receiver từ chối. |
| `otelcol_exporter_sent_spans` | Số span exporter gửi thành công. |
| `otelcol_exporter_send_failed_spans` | Số span exporter gửi thất bại. |
| `otelcol_exporter_enqueue_failed_spans` | Số span không enqueue được vào exporter queue, nếu component phát metric này. |
| `otelcol_processor_dropped_spans` | Số span bị processor drop, nếu processor phát metric này. |

Tên metric và label có thể thay đổi theo phiên bản Collector/component và cấu hình telemetry. Hãy kiểm tra endpoint metrics thực tế của Jaeger trước khi viết PromQL hoặc alert cố định.

Một dấu hiệu quan trọng là khoảng cách giữa accepted spans và sent spans. Nếu receiver accepted tăng nhưng exporter sent không tăng tương ứng, hãy kiểm tra processor drops, exporter queue, send failures và backend response. Không cộng trực tiếp các counter tích lũy để so sánh trong một thời điểm; dùng `rate()` hoặc `increase()` trên cửa sổ thời gian phù hợp.

Ví dụ PromQL nếu metric có sẵn:

```promql
sum(rate(otelcol_receiver_refused_spans[5m]))
```

```promql
sum(rate(otelcol_exporter_send_failed_spans[5m]))
```

```promql
sum(rate(otelcol_exporter_sent_spans[5m]))
```

### Các lỗi backend thường gặp

| Lỗi | Nguyên nhân có thể | Việc cần kiểm tra |
|---|---|---|
| HTTP `429` / rejected execution | Write/bulk thread pool hoặc indexing pressure quá tải | Write queue, rejected count, CPU, heap, bulk size và ingest rate. |
| HTTP `400` mapping/parsing error | Field có kiểu không tương thích hoặc mapping conflict | Error body, index template/mapping và phiên bản schema. |
| HTTP `401` / `403` | Credentials sai hoặc thiếu quyền ghi index | Secret, role, index privileges và auth proxy. |
| HTTP `5xx` | Cluster/node lỗi, shard unavailable hoặc backend quá tải | Cluster health, node logs, shard allocation và JVM. |
| Timeout / connection reset | Mạng, node quá tải, request lớn hoặc timeout quá ngắn | Network, exporter retry/queue, bulk request size và backend latency. |
| Disk watermark / read-only block | Disk vượt ngưỡng bảo vệ | Disk allocation, index size, lifecycle và block settings. |
| Circuit breaker exception | Request hoặc aggregation cần quá nhiều bộ nhớ | Query shape, heap, fielddata, shard count và concurrency. |

Không xử lý mọi lỗi bằng cách tăng timeout. Với `429`, tăng timeout không giải quyết write queue đầy; cần giảm áp lực, tăng năng lực xử lý hoặc điều chỉnh batching/queue có kiểm soát.

## Kiểm tra write thread pool và indexing pressure

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed"

curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_nodes/stats/thread_pool,fs,jvm,indices?pretty"
```

Tập trung vào:

- `write` hoặc `bulk` thread pool tùy phiên bản: active threads, queue và rejected.
- Search thread pool: queue và rejected khi truy vấn tăng.
- Indexing rate và indexing latency theo node/index.
- JVM heap, garbage collection và memory pressure.
- CPU, filesystem I/O và network throughput.

Nếu `rejected` tăng liên tục, backend đang không xử lý kịp tốc độ ghi. Có thể giảm ingest bằng sampling có chủ đích, kiểm tra retry storm, tăng năng lực node, tối ưu shard layout hoặc điều chỉnh batch size. Mỗi thay đổi phải được đo lại vì batch quá lớn cũng có thể tăng memory pressure và thời gian request.

### Kiểm tra từ phía Jaeger

Khi exporter gửi thất bại:

1. Xem log Jaeger storage exporter để lấy status code và response body.
2. Kiểm tra accepted/refused spans ở receiver.
3. Kiểm tra processor drop và exporter queue.
4. Đối chiếu timestamp lỗi với backend rejected count và cluster health.
5. Xác nhận storage exporter đang dùng đúng backend name, URL và credentials.
6. Kiểm tra retry có làm queue tăng hoặc phát lại dữ liệu quá lâu không.

Nếu receiver không accepted span, vấn đề có thể nằm ở OTLP endpoint, protocol, payload hoặc network giữa ứng dụng và Jaeger. Nếu accepted tăng nhưng storage exporter không gửi được, tập trung vào exporter và backend.

## Theo dõi độ trễ truy vấn

Query latency có thể tăng ở Jaeger Query, network hoặc Elasticsearch/OpenSearch. Hãy đo từ cả hai phía:

- Jaeger Query latency: thời gian người dùng/API chờ kết quả.
- Backend search latency: thời gian Elasticsearch/OpenSearch xử lý search request.
- Queue wait: thời gian request chờ search thread pool.
- Network latency: thời gian truyền giữa Jaeger Query và backend.
- Storage I/O: thời gian đọc segment/page từ disk hoặc cache.

Kiểm tra search thread pool:

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed"
```

Nếu search queue/rejections tăng cùng lúc với Jaeger query latency, backend có thể đang quá tải hoặc query concurrency quá cao. Nếu backend search latency thấp nhưng Jaeger Query chậm, kiểm tra network, query service CPU, serialization, storage adapter và thời gian chờ ở phía Jaeger.

### Dùng slow logs và query profiling

Elasticsearch/OpenSearch hỗ trợ search slow logs theo index. Khi latency tăng, kiểm tra slow log để tìm query có thời gian xử lý cao, shard fan-out lớn hoặc aggregation tốn kém. Có thể dùng Profile API trong môi trường điều tra để xem thành phần query tốn thời gian, nhưng profiling làm tăng overhead và không nên bật rộng trong production kéo dài.

Các nguyên nhân phổ biến:

- Lookback period quá rộng, khiến query quét nhiều index hoặc shard.
- Quá nhiều shard nhỏ, làm tăng fan-out và overhead phối hợp.
- Aggregation trên field có cardinality cao hoặc field không phù hợp.
- Node heap/GC pressure hoặc filesystem cache thấp.
- Search thread pool queue đầy do nhiều người dùng/dashboard query đồng thời.
- Một node hoặc shard hot nhận phần lớn traffic.
- Index lifecycle tạo nhiều index còn active hơn dự kiến.

Khi query trace theo ID chậm, kiểm tra cả index/shard chứa span và query path của Jaeger. Khi tìm theo service/time range chậm, số shard và phạm vi thời gian thường có ảnh hưởng lớn hơn.

### Phân biệt query chậm với trace chưa được ghi

Nếu Jaeger UI quay lâu rồi trả kết quả rỗng, có thể query đã timeout hoặc backend trả lỗi; điều đó khác với trace không tồn tại. Kiểm tra Query API status, Jaeger Query logs, backend search rejections và storage response trước khi kết luận dữ liệu bị mất.

## Ước lượng capacity và tốc độ tăng dữ liệu

Dung lượng cần thiết phụ thuộc số span/giây, kích thước span lưu trữ trung bình, retention, replica và overhead của backend. Một ước lượng sơ bộ cho dung lượng primary:

\[
PrimaryStorage \approx SpansPerSecond \times AvgStoredBytesPerSpan \times 86400 \times RetentionDays
\]

Dung lượng vật lý gần đúng khi có replica:

\[
TotalStorage \approx PrimaryStorage \times (1 + ReplicaCount) + Headroom
\]

`AvgStoredBytesPerSpan` nên được đo từ dữ liệu thực tế, bao gồm overhead index theo cách bạn định nghĩa phép đo. Nếu dùng kích thước JSON payload trước indexing, phải cộng thêm index overhead và điều chỉnh compression; không áp dụng cùng một hệ số cho mọi backend.

Ví dụ, ingest trung bình 1.500 span/giây, mỗi span chiếm khoảng 2 KiB ở primary storage, retention 14 ngày:

\[
1500 \times 2048 \times 86400 \times 14 \approx 3.7\;TB
\]

Đây là khoảng 3,7 TB primary data theo đơn vị thập phân, chưa tính replica và headroom. Nếu có một replica, dung lượng lưu trữ thô xấp xỉ gấp đôi trước khi tính các chi phí khác.

### Những yếu tố làm tăng dung lượng

- Sampling rate tăng hoặc lưu toàn bộ trace.
- Span có nhiều attributes, events, links hoặc stack trace dài.
- High-cardinality attributes như user ID, request ID hoặc URL chứa ID động.
- Replica count tăng để cải thiện khả năng chịu lỗi.
- Index overhead, mapping và segment metadata.
- Retention dài hơn hoặc lifecycle job không xóa dữ liệu đúng hạn.
- Nhiều môi trường ghi nhầm vào cùng cluster/index prefix.

Đo dung lượng theo ngày và tính tốc độ tăng:

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/indices/jaeger-prod-*?v&h=index,docs.count,pri.store.size,store.size"
```

Lưu snapshot định kỳ để tính growth/day. Dùng dữ liệu đã đo để dự báo thời điểm node chạm low/high/flood-stage watermark, có tính đến thời gian cần mở rộng cluster.

## Quản lý shard và index lifecycle

Quá nhiều shard nhỏ làm tăng heap, metadata và chi phí search fan-out. Quá ít shard lớn có thể làm một shard trở thành bottleneck hoặc khó phân bổ đều. Hãy theo dõi:

- Số primary và replica shards theo index.
- Kích thước shard và số document.
- Shard phân bổ trên từng node.
- Thời gian rollover và số index đang active.
- Search/write latency theo index.

Jaeger có thể tạo các nhóm index theo loại dữ liệu và thời gian, tùy storage backend, phiên bản và cấu hình. Không giả định mọi index có cùng prefix hoặc lịch rollover. Hãy xác định index pattern thực tế của deployment trước khi áp dụng lifecycle policy.

Elasticsearch có thể dùng Index Lifecycle Management (ILM); OpenSearch có Index State Management (ISM). Dùng policy để rollover, chuyển tier hoặc xóa dữ liệu cũ theo retention đã phê duyệt. Tránh viết cron `delete_by_query` tùy tiện trên production vì có thể tạo tải lớn và xóa nhầm dữ liệu đang phục vụ điều tra.

Trước khi áp dụng policy:

1. Xác định chính xác index pattern của Jaeger.
2. Kiểm tra alias/rollover behavior của storage backend và Jaeger version.
3. Xác định retention theo yêu cầu incident response và compliance.
4. Kiểm tra policy chỉ áp dụng vào index Jaeger thuộc môi trường tương ứng.
5. Chạy thử trên môi trường thấp hoặc index mẫu.
6. Theo dõi delete/rollover execution và disk usage sau thay đổi.

## Cấu hình storage và tên index theo môi trường

Ví dụ rút gọn về cách Jaeger v2 tham chiếu Elasticsearch backend:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_backend:
        elasticsearch:
          server_urls:
            - ${env:ES_URL}
          auth:
            basic:
              username: ${env:ES_USERNAME}
              password: ${env:ES_PASSWORD}
          indices:
            index_prefix: ${env:ES_INDEX_PREFIX}

  jaeger_query:
    storage:
      traces: traces_backend

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_backend
```

Trong production, `ES_URL`, credentials và `ES_INDEX_PREFIX` cần được inject từ secret/config management. Ví dụ prefix `jaeger-prod` giúp phân biệt index production với test/dev, nhưng prefix không thay thế quyền truy cập index. Tài khoản Jaeger chỉ nên có quyền trên vùng index cần thiết.

Nếu exporter ghi thành công nhưng Jaeger Query không thấy trace, xác nhận exporter và query cùng tham chiếu backend `traces_backend`, đồng thời endpoint/credentials của backend đúng. Nếu nhiều Jaeger deployment dùng chung cluster, cần bảo đảm index prefix và ACL tách biệt.

## Cảnh báo vận hành nên có

Alert cần gắn với hành động rõ ràng và có ngưỡng dựa trên baseline. Một bộ cảnh báo khởi đầu:

| Tín hiệu | Điều kiện cảnh báo gợi ý | Hành động đầu tiên |
|---|---|---|
| Cluster health red | Bất kỳ primary shard nào unassigned trong thời gian ngắn đã định | Kiểm tra shard allocation và node failure. |
| Cluster health yellow kéo dài | Replica unassigned vượt thời gian cho phép | Kiểm tra node count, disk và allocation awareness. |
| Disk watermark | Node disk tiến gần high/flood-stage watermark | Kiểm tra growth, lifecycle và mở rộng capacity. |
| Write rejections | Write/bulk rejected tăng liên tục | Giảm áp lực ingest, kiểm tra queue, CPU và indexing pressure. |
| Exporter failures | `send_failed_spans` tăng trên cửa sổ liên tục | Kiểm tra Jaeger exporter logs và backend response. |
| Search rejections | Search queue/rejected tăng | Kiểm tra query concurrency, shard count và slow logs. |
| Query P95/P99 | Vượt baseline/SLO trong nhiều cửa sổ | Tách Jaeger query latency và backend search latency. |
| Storage growth | Dự báo chạm watermark trước thời gian mở rộng | Điều chỉnh retention, sampling hoặc capacity. |
| Lifecycle failure | Rollover/retention job thất bại | Kiểm tra policy, index pattern và quyền backend. |

Không dùng một ngưỡng CPU hoặc heap duy nhất làm cảnh báo storage. Cần kết hợp queue/rejection, latency, disk và user-facing symptom. Một node CPU cao trong vài giây có thể là tải bình thường; rejected writes hoặc primary shard unavailable thường là tín hiệu trực tiếp hơn.

## Runbook: Jaeger không ghi được trace mới

1. Lấy một trace ID thử nghiệm và xác nhận ứng dụng đã export OTLP.
2. Kiểm tra receiver accepted/refused spans trên Jaeger.
3. Kiểm tra processor drop, memory limiter và batch.
4. Kiểm tra storage exporter sent/failed spans và log response.
5. Gọi `/_cluster/health` và xem node/shard state.
6. Kiểm tra write thread pool queue/rejected và indexing pressure.
7. Kiểm tra disk watermark, index block và backend credentials.
8. Khắc phục nguyên nhân, chờ retry/queue drain theo thiết kế.
9. Gửi trace mới và query lại bằng trace ID.
10. Ghi nhận khoảng thời gian mất dữ liệu tiềm năng; không giả định span bị từ chối sẽ tự động được replay nếu exporter queue đã hết hạn hoặc process restart.

## Runbook: Jaeger Query chậm hoặc timeout

1. Ghi lại endpoint, loại query, time range và trace/service được tìm.
2. Đo Jaeger Query latency và kiểm tra log lỗi storage.
3. Kiểm tra search thread pool active/queue/rejected.
4. Xem node heap/GC, CPU, disk I/O và shard distribution.
5. Kiểm tra index/shard count và slow search logs.
6. Thử query trực tiếp ở backend với phạm vi tương đương nếu được phép.
7. Giảm time range hoặc concurrency để xác định query fan-out.
8. Tối ưu shard/index lifecycle hoặc tăng năng lực backend theo dữ liệu đo.
9. Xác nhận Query API và Jaeger UI phục hồi bằng trace ID đã biết.

## Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Nơi xác minh |
|---|---|---|
| Cluster `red` | Primary shard unassigned, node mất hoặc corruption | `/_cluster/health`, `/_cat/shards`, allocation explain và node logs. |
| Cluster `yellow` kéo dài | Replica không được phân bổ, thiếu node hoặc disk pressure | Health API, allocation explain và disk allocation. |
| Trace mới không xuất hiện | Exporter failures, 429, auth, mapping hoặc disk block | Jaeger exporter logs, receiver/exporter metrics và backend write logs. |
| Write queue tăng | Ingest vượt khả năng indexing | Thread pool stats, CPU, heap và bulk pressure. |
| Query latency tăng | Search queue, shard fan-out, slow query hoặc storage I/O | Jaeger Query metrics, search thread pool và slow logs. |
| Search 403 | Tài khoản query thiếu quyền | Backend role, index privileges và Jaeger credentials. |
| Disk gần đầy | Retention không chạy, ingest tăng hoặc shard/replica quá lớn | Cat allocation/indices, lifecycle policy và growth/day. |
| UI báo không tìm thấy trace nhưng query timeout | Backend chậm hoặc query lỗi | Query API status, Jaeger logs và backend search response. |
| Một node hot | Shard skew hoặc routing không đều | Cat allocation, node stats và shard sizes. |
| Dữ liệu cũ mất sớm | ILM/ISM policy sai hoặc prefix match quá rộng | Lifecycle explain/status và index pattern. |

## Checklist vận hành

- [ ] Có baseline ingest rate, write/query latency và storage growth theo môi trường.
- [ ] Cluster health, node count và shard allocation được giám sát.
- [ ] Disk usage và watermark được cảnh báo trước khi chạm flood stage.
- [ ] Jaeger receiver accepted/refused và exporter sent/failed spans được theo dõi.
- [ ] Write/bulk queue và rejected count có dashboard/alert.
- [ ] Search queue, rejected count và query P95/P99 được theo dõi.
- [ ] JVM heap, GC, CPU, filesystem và I/O được giám sát theo node.
- [ ] Index prefix và quyền truy cập được tách theo môi trường.
- [ ] Retention, rollover, ILM/ISM và backup/restore được kiểm chứng.
- [ ] Có runbook cho write failure, query timeout, red/yellow cluster và disk pressure.
- [ ] Đã kiểm tra bằng trace ID thử nghiệm từ OTLP ingest đến Jaeger Query.
- [ ] Không dùng index prefix thay cho backend authorization.

## Ghi nhớ

Giám sát Jaeger storage cần kết hợp telemetry của Jaeger với metrics và API của Elasticsearch/OpenSearch. Cluster health cho biết trạng thái shard; write thread pool, exporter failures và indexing pressure cho biết khả năng ingest; search queue, slow logs và query latency cho biết khả năng truy vấn; disk, index size và retention cho biết sức chứa.

Khi trace không được ghi, lần theo receiver → processor → storage exporter → backend. Khi truy vấn chậm, lần theo Jaeger Query → search thread pool → shard/node → disk/JVM. Ước lượng capacity bằng spans/giây, kích thước span lưu trữ, retention và replica; quản lý lifecycle theo index pattern thực tế. `green` không bảo đảm query nhanh, `yellow` không nhất thiết làm mất primary data nhưng giảm redundancy, còn `red` có thể khiến một phần dữ liệu không truy cập được.

## Tài liệu tham khảo

- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): cấu hình và vận hành backend lưu trace.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): `jaeger_storage`, storage exporter, query và pipeline.
- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): internal telemetry và metrics của Jaeger.
- [Elasticsearch – Cluster health API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cluster-health.html): trạng thái green/yellow/red và shard health.
- [Elasticsearch – CAT APIs](https://www.elastic.co/guide/en/elasticsearch/reference/current/cat.html): kiểm tra nodes, shards, allocation, indices và thread pools.
- [Elasticsearch – Index lifecycle management](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html): rollover, retention và quản lý vòng đời index.
- [OpenSearch – Cluster health](https://docs.opensearch.org/latest/api-reference/cluster-api/cluster-health/): cluster health và shard allocation.
- [OpenSearch – Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/): tự động hóa rollover và retention.
- [OpenTelemetry Collector – Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): metrics và logs dùng để theo dõi Collector pipeline.
