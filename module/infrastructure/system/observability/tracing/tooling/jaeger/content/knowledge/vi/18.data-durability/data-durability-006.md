# Gom lô tại exporter queue khi cần chờ kết quả ghi

## Mục tiêu và bối cảnh

Jaeger v2 nhận span qua OTLP, xử lý trong Collector pipeline rồi ghi vào storage thông qua `jaeger_storage_exporter`. Khi lưu lượng lớn, mỗi request export có thể chỉ chứa một số ít span. Nếu exporter thực hiện một lần ghi storage cho từng request nhỏ, backend phải xử lý nhiều bulk/write request với kích thước thấp, làm tăng overhead và giảm hiệu quả ghi.

Có thể gom nhiều request đồng thời thành một lần ghi lớn hơn ngay tại exporter queue. Nhưng khi cần bảo đảm bên gửi chỉ được xác nhận sau khi storage trả kết quả, cách gom lô phải giữ được quan hệ giữa từng request đầu vào và kết quả ghi cuối cùng. Jaeger v2 hỗ trợ cách này bằng `queue.batch` kết hợp `queue.wait_for_result: true` trên `jaeger_storage_exporter`.

Chủ đề này thuộc chương **Độ bền dữ liệu** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Trọng tâm là hiểu vì sao batch processor thông thường có thể che mất lỗi ghi, cách exporter queue gom nhiều request thành một storage write và trả kết quả cho từng caller, cách chọn kích thước/timeout, cũng như những điều kiện cần có ở backend để acknowledgement thực sự phản ánh kết quả lưu trữ.

## Hai kiểu batching có hành vi acknowledgement khác nhau

Trong Jaeger v2, cần phân biệt hai cách gom lô:

| Cơ chế | Nơi gom lô | Khi nào upstream nhận success? | Hệ quả khi storage ghi lỗi |
|---|---|---|---|
| OpenTelemetry `batch` processor | Giữa receiver và exporter | Processor có thể trả success ngay sau khi đưa batch sang goroutine nền | Lỗi export xảy ra sau đó không quay lại receiver; batch có thể bị log lỗi rồi mất. |
| `jaeger_storage_exporter.queue.batch` với `wait_for_result: true` | Bên trong exporter queue | Caller chờ đến khi batch được ghi và nhận kết quả export | Lỗi storage được trả về cho từng request đã tham gia batch. |

Batch processor tiêu chuẩn được thiết kế để tăng throughput theo kiểu bất đồng bộ. Nó nhận dữ liệu, gom lô và chuyển tiếp trong background. Khi pipeline cần phản hồi chính xác kết quả ghi storage, việc processor trả success trước khi exporter hoàn tất sẽ phá vỡ chuỗi acknowledgement.

Exporter queue batcher giải quyết một nhu cầu khác: nhiều caller cùng gửi request đến exporter; queue gom các request đó, thực hiện một storage write và chuyển cùng kết quả thành công/lỗi về từng caller. Như vậy vẫn có batching nhưng receiver không nhận success chỉ vì dữ liệu đã được xếp hàng.

## Luồng xử lý và acknowledgement

```mermaid
flowchart TD
    A[OTLP receiver: request A] --> Q[Exporter queue]
    B[OTLP receiver: request B] --> Q
    C[OTLP receiver: request C] --> Q
    Q -->|Gom theo min_size hoặc flush_timeout| BA[Batch chung]
    BA --> W[jaeger_storage_exporter]
    W --> S[(Storage backend ghi đồng bộ)]
    S -->|Kết quả ghi| W
    W -->|Cùng success/error| A
    W -->|Cùng success/error| B
    W -->|Cùng success/error| C
```

Giả sử ba request A, B và C đến gần nhau:

1. Exporter nhận từng request và đưa chúng vào queue.
2. `queue.batch` tích lũy dữ liệu cho đến khi đạt `min_size` hoặc hết `flush_timeout`.
3. Exporter gửi batch đã gộp thành một lần ghi storage.
4. Storage trả success hoặc error.
5. Với `wait_for_result: true`, từng caller đóng góp vào batch được đánh thức và nhận cùng kết quả ghi.

Điểm quan trọng là kết quả được trả về sau thao tác storage, không phải ngay khi request vừa được enqueue. Nếu batch thất bại, các caller tương ứng đều nhận lỗi và receiver có thể áp dụng cơ chế retry/backpressure của mình.

## Cấu hình exporter queue có chờ kết quả

Ví dụ cấu hình Jaeger v2 với Elasticsearch, sử dụng queue theo byte và gom các request thành batch khoảng 1–4 MiB:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors: []

exporters:
  jaeger_storage_exporter:
    trace_storage: some_storage
    queue:
      wait_for_result: true
      sizer: bytes
      num_consumers: 4
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304

extensions:
  jaeger_storage:
    backends:
      some_storage:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]
```

Các giá trị trong ví dụ:

- `wait_for_result: true`: caller chờ kết quả export/storage.
- `sizer: bytes`: đo queue capacity theo kích thước dữ liệu thay vì số request.
- `queue_size: 104857600`: giới hạn khoảng 100 MiB dữ liệu đang chờ theo sizer của queue.
- `num_consumers: 4`: cho phép tối đa bốn consumer xử lý các batch từ queue song song.
- `batch.sizer: bytes`: đo kích thước batch theo byte.
- `min_size: 1048576`: mục tiêu tối thiểu 1 MiB trước khi gửi batch khi đủ dữ liệu.
- `max_size: 4194304`: giới hạn batch ở 4 MiB; batch lớn hơn cần được chia theo cơ chế của batcher.
- `flush_timeout: 200ms`: nếu lưu lượng thấp không đạt min size, batch vẫn được gửi sau tối đa khoảng thời gian này.
- `write_mode: sync`: backend chỉ trả kết quả sau khi thao tác ghi đồng bộ hoàn tất theo semantics của storage.

Đây là cấu hình minh họa. Cần đối chiếu schema của đúng bản Jaeger v2 đang triển khai và backend storage thực tế. Không sao chép nguyên các giá trị kích thước vào production mà chưa đo kích thước span, tốc độ ingest và giới hạn bulk của backend.

## Vì sao phải bỏ `batch` processor trong pipeline cần chờ kết quả?

Ví dụ cấu hình sau không phù hợp với mục tiêu chờ kết quả ghi:

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 8192

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Batch processor chuyển batch sang background goroutine và trả success cho upstream. Nếu exporter/storage thất bại sau đó, lỗi không còn được truyền về receiver của request ban đầu. Dù `jaeger_storage_exporter.queue.wait_for_result` được bật, batch processor đứng trước exporter vẫn có thể xác nhận dữ liệu quá sớm.

Vì vậy, khi cần chuỗi acknowledgement đồng bộ từ receiver đến storage:

- Không đặt `batch` processor trong traces pipeline.
- Đặt cấu hình gom lô tại `jaeger_storage_exporter.queue.batch`.
- Bật `queue.wait_for_result: true`.
- Bảo đảm storage backend trả lỗi khi ghi thất bại thay vì báo success trước.

Nếu mục tiêu chỉ là throughput và chấp nhận xử lý bất đồng bộ, batch processor có thể phù hợp. Nhưng không nên đồng thời tuyên bố pipeline có bảo đảm chờ storage chỉ vì exporter queue có `wait_for_result`.

## Ý nghĩa các tham số batch và queue

### `min_size`

`min_size` xác định kích thước tối thiểu mà batcher hướng đến trước khi gửi. Giá trị phải dương nếu muốn thực sự gom nhiều request. Nếu đặt bằng 0, batcher có thể flush mỗi request ngay khi đến và không còn lợi ích gộp lô.

Khi chọn min size:

- Giá trị quá thấp: batch nhỏ, nhiều storage write và ít giảm overhead.
- Giá trị quá cao: dữ liệu phải chờ lâu hơn mới đủ batch, tăng latency và memory pressure.
- Lưu lượng thấp: thường flush do timeout trước khi đạt min size.
- Lưu lượng cao: batch thường đạt min size nhanh hơn.

### `max_size`

`max_size` giới hạn kích thước tối đa của batch. Nó giúp tránh một storage request quá lớn gây tăng memory, vượt giới hạn HTTP hoặc làm backend xử lý lâu. Chọn max size theo kích thước payload thực tế và giới hạn của storage writer.

Với Elasticsearch/OpenSearch, `queue.batch.max_size` đo kích thước dữ liệu OTLP/protobuf, trong khi `bulk_processing.max_bytes` được áp dụng cho nội dung `_bulk` đã encode. Nội dung `_bulk` thường lớn hơn dữ liệu OTLP gốc. Vì vậy, giữ `queue.batch.max_size` thấp hơn đáng kể so với `bulk_processing.max_bytes`; không đặt hai giới hạn bằng nhau rồi giả định request sẽ luôn nằm trong một bulk.

Đồng thời bảo đảm kích thước bulk cuối cùng nằm dưới giới hạn `http.max_content_length` của Elasticsearch/OpenSearch. Nếu batch quá lớn, storage writer có thể phải chia thành nhiều bulk request hoặc backend từ chối request.

### `flush_timeout`

`flush_timeout` là giới hạn thời gian batcher chờ thêm dữ liệu trước khi gửi batch hiện tại. Nó đặc biệt quan trọng khi traffic thấp.

- Timeout ngắn: giảm độ trễ do batching nhưng batch thường nhỏ.
- Timeout dài: có thể tạo batch lớn hơn nhưng tăng thời gian chờ trước khi storage nhận dữ liệu.
- Timeout phải dương; không dùng timeout quá dài để cố đạt batch size khi lưu lượng không đủ.

Ví dụ `200ms` giới hạn phần chờ do batching ở mức xấp xỉ 200 ms trong điều kiện batch chưa đạt min size. Tổng thời gian end-to-end còn gồm queue wait, storage write, retry và network.

### `sizer`

Queue và batch có thể đo theo request, item hoặc byte tùy cấu hình hỗ trợ của phiên bản. Với trace, `items` thường tương ứng số span; `bytes` phù hợp khi kích thước span chênh lệch đáng kể.

| Sizer | Ưu điểm | Hạn chế |
|---|---|---|
| `requests` | Ít overhead đo đạc, dễ giới hạn số request đang chờ | Một request nhỏ và một request rất lớn được tính như nhau. |
| `items` | Giới hạn theo số span, dễ hiểu với trace | Không phản ánh chính xác kích thước payload khi span có nhiều attributes/events. |
| `bytes` | Kiểm soát gần hơn với bộ nhớ và giới hạn payload | Cần đo kích thước serialize, có thêm chi phí tính toán. |

Nếu dùng `bytes`, nên đặt cùng đơn vị cho queue và batch để dễ tính capacity. Nếu hai sizer khác nhau, hãy tính riêng `queue_size`, `min_size` và `max_size` theo đúng đơn vị mà mỗi cấu hình sử dụng.

### `queue_size` và `num_consumers`

`queue_size` giới hạn dữ liệu có thể chờ trong queue. Queue đầy có thể khiến request bị từ chối hoặc phải chờ tùy `block_on_overflow` và semantics của receiver. Tăng queue size chỉ hấp thụ được burst lâu hơn; nó không làm backend xử lý nhanh hơn.

`num_consumers` quyết định số worker lấy batch ra ghi đồng thời. Tăng giá trị có thể tăng throughput nếu backend còn năng lực, nhưng cũng tăng concurrent writes, memory in-flight và áp lực lên storage. Nếu backend đã có write rejection hoặc CPU/heap cao, tăng consumer có thể làm sự cố nặng hơn.

## `wait_for_result` không đồng nghĩa với queue không giới hạn

`wait_for_result: true` điều khiển acknowledgement, không loại bỏ giới hạn capacity. Queue vẫn có thể đầy. Khi đó, `block_on_overflow` quyết định hành vi khi không còn chỗ:

- Với direct OTLP ingest, mặc định không block khi overflow thường phù hợp: receiver có thể trả lỗi retryable cho client để client backoff và thử lại.
- Với Kafka ingester, record đã được receiver đọc từ durable broker buffer; `block_on_overflow: true` có thể phù hợp để chờ queue có chỗ thay vì từ chối ngay record và làm partition bị pause.

Không bật `block_on_overflow` một cách máy móc cho mọi topology. Chờ queue có chỗ làm tăng thời gian xử lý request và có thể tạo backpressure ngược lên receiver. Hãy thiết kế theo cơ chế retry/offset của nguồn dữ liệu.

Queue trong cấu hình này cũng không nên bị hiểu nhầm là một durable log độc lập. Nó là cơ chế queue/batching trong exporter. Muốn chịu được Jaeger process restart hoặc outage dài, cần xem xét khả năng buffer/retry của nguồn (SDK, agent hoặc Kafka), storage backend, và các cơ chế persistence được hỗ trợ trong đúng topology. Không suy ra tính bền vững qua restart chỉ từ `wait_for_result: true`.

## Backend phải trả kết quả ghi trung thực

Pipeline chỉ có thể truyền lỗi về receiver nếu storage exporter nhận được lỗi từ backend. Nếu backend báo success trước khi dữ liệu thực sự được ghi, `wait_for_result` chỉ chờ một acknowledgement không đủ ý nghĩa.

### Elasticsearch và OpenSearch

Với Elasticsearch/OpenSearch, Jaeger có chế độ ghi bất đồng bộ và đồng bộ. Chế độ `async` có thể buffer span trong client-side bulk writer rồi trả success trước khi bulk được flush; lỗi flush xảy ra sau đó không thể quay lại caller đã được xác nhận. Khi cần chờ kết quả ghi, cấu hình `write_mode: sync`.

Để acknowledgement của Elasticsearch phản ánh độ bền theo request, index cần giữ `index.translog.durability: request` theo cấu hình phù hợp. Nếu thay đổi durability thành `async`, backend có thể xác nhận trước khi translog được fsync theo semantics của request, làm giảm mức bảo đảm khi node/crash.

### Cassandra và ClickHouse

Theo mô hình storage Jaeger được hỗ trợ, Cassandra và ClickHouse thực hiện ghi đồng bộ và trả lỗi khi thao tác ghi thất bại. Vẫn cần kiểm tra cấu hình cluster, replication, consistency/durability và cách backend xác nhận ghi; không coi việc API trả success là bảo đảm mọi loại lỗi hạ tầng đều không thể mất dữ liệu.

## Cấu hình direct OTLP ingest

Với ứng dụng gửi trực tiếp đến Jaeger qua OTLP, khi storage write thất bại, OTLP receiver có thể trả gRPC `Unavailable` hoặc HTTP `503` để client nhận biết và retry. Cấu hình tham khảo:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]

exporters:
  jaeger_storage_exporter:
    trace_storage: some_storage
    queue:
      wait_for_result: true
      sizer: bytes
      num_consumers: 4
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
```

Trong direct ingest, client SDK/agent là bên giữ buffer và retry request bị từ chối. Vì vậy, exporter-side `retry_on_failure` thường không nên tự bật một cách tùy tiện: retry kéo dài trong Jaeger sẽ giữ request của client mở lâu, trong khi client đã có cơ chế retry riêng. Hãy thống nhất timeout và retry budget giữa client, proxy và Jaeger.

Storage error được trả về client giúp tránh báo success giả. Nhưng client retry budget vẫn hữu hạn; nếu outage vượt quá khả năng buffer/retry của SDK, dữ liệu vẫn có thể mất ở phía client. Đây là lý do cần kiểm tra end-to-end, không chỉ cấu hình exporter queue.

## Cấu hình khi nguồn là Kafka ingester

Kafka có durable log làm buffer trung gian. Để không commit offset trước khi storage ghi xong, cần phối hợp receiver và exporter:

```yaml
receivers:
  kafka:
    brokers: [kafka:9092]
    topic: jaeger-spans
    group_id: jaeger-ingester
    message_marking:
      after: true
      on_error: false

service:
  pipelines:
    traces:
      receivers: [kafka]
      processors: []
      exporters: [jaeger_storage_exporter]

exporters:
  jaeger_storage_exporter:
    trace_storage: some_storage
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
      sizer: bytes
      num_consumers: 1
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
```

Ý nghĩa các phần Kafka-specific:

- `message_marking.after: true`: receiver chỉ đánh dấu offset sau khi pipeline xử lý xong record.
- `on_error: false`: khi xử lý lỗi, record không bị bỏ qua; receiver giữ tiến độ để có thể xử lý lại theo cơ chế của nó.
- `retry_on_failure.max_elapsed_time: 0`: exporter tiếp tục retry không giới hạn thời gian cho lỗi retryable; cần giám sát để tránh một lỗi vĩnh viễn giữ batch quá lâu.
- `block_on_overflow: true`: khi queue đầy, receiver chờ có chỗ thay vì nhận lỗi enqueue ngay.
- `wait_for_result: true`: Kafka receiver chỉ nhận success sau khi storage trả kết quả.

Nếu thiếu `message_marking.after: true`, Kafka có thể commit offset trước khi storage ghi xong dù exporter queue đang chờ. Nếu thiếu exporter retry hoặc cấu hình xử lý lỗi phù hợp, partition có thể bị pause/stall khi storage gặp lỗi. Cần đọc thêm tài liệu Kafka ingester của Jaeger để thiết kế đầy đủ cho số replica, partition, retry và poison message.

## Xử lý poison span và lỗi vĩnh viễn

Không phải mọi lỗi ghi đều tạm thời. Ví dụ mapping conflict hoặc document không hợp lệ có thể bị backend từ chối ở mọi lần retry. Nếu pipeline retry vô hạn một poison span, các request khác trong cùng batch có thể bị giữ lại.

Với Elasticsearch/OpenSearch sync mode, cần quyết định cách xử lý span bị backend từ chối:

- `poison_pill_handling: drop`: loại span không thể ghi, ghi log/metric để điều tra và cho phép batch hoàn tất.
- Dead-letter pipeline: chuyển span bị từ chối sang một đích riêng để sửa hoặc lưu bằng chứng.
- `fail`: trả lỗi cho caller; phù hợp khi yêu cầu không được phép bỏ span, nhưng có thể giữ offset hoặc batch cho đến khi có can thiệp.

Đối với direct OTLP, Jaeger khuyến nghị phối hợp sync write với `drop` hoặc dead-letter pipeline để client không retry vô hạn một span bị từ chối vĩnh viễn. Với Kafka ingester, có thể dùng dead-letter pipeline hoặc chính sách drop được phê duyệt; nếu chọn fail, cần runbook xử lý partition bị giữ ở poison record.

## Cách chọn kích thước batch

Không có một cấu hình tối ưu cho mọi hệ thống. Hãy bắt đầu bằng số liệu:

1. Đo số span/giây và kích thước request OTLP thực tế.
2. Đo kích thước trung bình và P95/P99 của span/batch sau serialize.
3. Xác định giới hạn bulk của Elasticsearch/OpenSearch hoặc giới hạn request của storage khác.
4. Đặt `min_size` đủ lớn để giảm write overhead nhưng không làm latency tăng quá mức.
5. Đặt `max_size` thấp hơn giới hạn backend với headroom cho encoding overhead.
6. Đặt `flush_timeout` theo ngân sách latency khi traffic thấp.
7. Đặt `queue_size` theo burst cần hấp thụ và RAM có thể cấp.
8. Tăng `num_consumers` từng bước và đo write throughput, rejection, CPU, heap và latency.

Ví dụ cấu hình 1–4 MiB chỉ là điểm bắt đầu. Nếu span có stack trace hoặc nhiều attributes, cùng một số span có thể có kích thước byte lớn hơn nhiều. Nếu traffic thấp, min size cao có thể hiếm khi đạt được và batch sẽ thường xuyên flush theo timeout.

### Ước lượng queue capacity

Với queue sizer theo byte, một ước lượng thô cho thời gian buffer là:

\[
BufferTimeSeconds \approx \frac{QueueCapacityBytes}{IncomingBytesPerSecond}
\]

Ví dụ queue 100 MiB và lưu lượng đến 10 MiB/giây cho thời gian hấp thụ burst lý tưởng khoảng 10 giây nếu không có dữ liệu được drain. Trong thực tế, queue đồng thời được exporter consumers rút ra và ghi storage; thời gian chịu outage phụ thuộc retry, batcher, concurrency và tốc độ đến.

Queue lớn hơn làm tăng memory cần thiết và có thể trì hoãn việc phản ánh backpressure. Đừng chọn queue size chỉ để che một backend thường xuyên chậm; hãy xử lý bottleneck storage và thiết kế nguồn retry phù hợp.

## Quan sát queue và kết quả ghi

Theo dõi các nhóm tín hiệu sau, tùy metrics mà exporter/Jaeger version đang expose:

| Tín hiệu | Điều cần quan sát |
|---|---|
| Queue size và capacity | Queue có tăng liên tục hoặc thường xuyên gần đầy không? |
| Enqueue failures | Có request không vào được queue vì hết capacity hoặc lỗi storage queue không? |
| Exporter send failures | Storage write có thất bại hoặc retry tăng không? |
| Export duration/latency | Một bulk write mất bao lâu và có tăng theo batch size không? |
| Batch size | Batch thường flush do đạt min size hay do timeout? |
| Storage rejections | Backend trả 429, mapping error, timeout hoặc disk error? |
| Receiver errors | OTLP trả 503/Unavailable hoặc Kafka record bị retry/partition pause? |

Trong OpenTelemetry Collector, các metric queue phổ biến có thể gồm `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity` và các metric enqueue/send failure. Tên và trạng thái metric phụ thuộc phiên bản Collector và exporter helper được Jaeger v2 đóng gói; kiểm tra endpoint internal telemetry thực tế trước khi viết alert.

Một số dấu hiệu:

- Queue size tăng nhưng send rate không tăng: storage hoặc exporter consumers không drain kịp.
- Queue chạm capacity và enqueue failures tăng: cần xử lý backpressure/capacity; request có thể bị từ chối trước khi retry logic của exporter chạy.
- Send failures tăng cùng backend 429: write thread pool hoặc indexing pressure quá tải.
- Batch size nhỏ và flush theo timeout liên tục: min size có thể quá cao so với traffic hoặc nhiều queue/consumer chia nhỏ luồng dữ liệu.
- Storage write success tăng nhưng query không thấy trace: kiểm tra query backend, index/retention và backend mapping thay vì chỉ queue.

## Các lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng `batch` processor rồi bật `wait_for_result` ở exporter | Processor đã ack sớm, lỗi storage không quay lại receiver | Bỏ batch processor và dùng `queue.batch`. |
| Có `queue` nhưng thiếu `wait_for_result: true` | Exporter ack ngay khi enqueue | Bật wait_for_result nếu cần chờ storage result. |
| Storage dùng Elasticsearch/OpenSearch `write_mode: async` | Backend có thể báo success trước bulk flush | Dùng `write_mode: sync` khi cần kết quả ghi trung thực. |
| `batch.min_size: 0` | Batch có thể flush ngay từng request, không gom hiệu quả | Đặt min size dương. |
| `batch.max_size` vượt giới hạn bulk backend | Storage phải split hoặc backend từ chối request | Đo encoded bulk size và giữ max size có headroom. |
| `flush_timeout` quá dài | Tăng latency khi traffic thấp | Đặt timeout theo latency budget. |
| `queue_size` quá nhỏ | Queue đầy và enqueue bị từ chối thường xuyên | Điều chỉnh capacity sau khi đo memory và throughput. |
| `queue_size` quá lớn | Tăng memory và che backpressure | Đặt giới hạn phù hợp với burst và tài nguyên. |
| Tăng `num_consumers` quá nhanh | Tăng concurrent writes, heap và backend pressure | Tăng từng bước và theo dõi rejection/latency. |
| Kafka `message_marking.after` vẫn false | Offset có thể commit trước khi storage ghi | Chỉ commit sau khi pipeline trả success. |
| Kafka queue overflow không block khi topology cần chờ | Record bị từ chối trước khi vào exporter queue | Xem xét `block_on_overflow: true` theo Kafka ingester design. |
| Retry vô hạn với poison span | Batch/partition có thể bị giữ mãi | Chọn drop hoặc dead-letter theo yêu cầu dữ liệu. |

## Quy trình kiểm chứng end-to-end

1. Gửi trace thử nghiệm có trace ID đã biết qua OTLP hoặc nguồn Kafka.
2. Xác nhận receiver đã nhận request/record.
3. Xác nhận traces pipeline không dùng batch processor bất đồng bộ nếu đang kiểm chứng durability.
4. Kiểm tra exporter queue đã bật `wait_for_result` và batch size/timeout đúng dự kiến.
5. Tạm thời mô phỏng storage write error trong môi trường test, nếu có cách fault injection được phê duyệt.
6. Với direct OTLP, xác nhận client nhận 503/Unavailable hoặc lỗi retryable khi storage thất bại.
7. Với Kafka, xác nhận offset chưa tiến khi write thất bại và record được xử lý lại theo cấu hình receiver/retry.
8. Khôi phục storage và xác nhận batch được ghi thành công.
9. Query lại trace bằng trace ID để xác minh dữ liệu xuất hiện trong backend.
10. Kiểm tra log/metrics để bảo đảm không có enqueue failure hoặc send failure chưa xử lý.
11. Thử một payload bị storage từ chối vĩnh viễn để xác nhận poison policy (drop/dead-letter/fail) đúng như thiết kế.

Một lần gửi OTLP trả success chỉ chứng minh receiver/pipeline trả success theo semantics đang cấu hình. Để xác nhận storage, cần query lại dữ liệu hoặc dùng bằng chứng write/flush tương ứng. Khi kiểm tra at-least-once qua Kafka, phải xác nhận cả receiver offset marking lẫn storage acknowledgement; chỉ một phía là chưa đủ.

## Checklist triển khai

- [ ] Đã xác định mục tiêu: throughput, chờ kết quả ghi hay at-least-once qua Kafka.
- [ ] Traces pipeline không có `batch` processor bất đồng bộ khi cần storage result.
- [ ] `jaeger_storage_exporter.queue.wait_for_result` được bật.
- [ ] `queue.batch` có `min_size` dương và `flush_timeout` phù hợp.
- [ ] `max_size` thấp hơn giới hạn bulk/request của storage với headroom.
- [ ] Queue sizer và batch sizer được chọn theo kích thước request thực tế.
- [ ] `queue_size` và `num_consumers` phù hợp với burst, RAM và năng lực backend.
- [ ] Elasticsearch/OpenSearch dùng `write_mode: sync` khi cần acknowledgement sau ghi.
- [ ] Direct OTLP có retry budget phía client và hành vi backpressure rõ ràng.
- [ ] Kafka ingester đánh dấu offset sau khi pipeline thành công và xử lý lỗi không skip record.
- [ ] Queue overflow behavior phù hợp với receiver topology.
- [ ] Poison span có chính sách drop/dead-letter/fail rõ ràng.
- [ ] Queue, enqueue failure, send failure và storage latency được giám sát.
- [ ] Đã kiểm thử storage error, queue full và query xác minh trace sau khi ghi.

## Ghi nhớ

Khi cần gom lô mà vẫn chờ kết quả ghi, dùng `jaeger_storage_exporter.queue.batch` cùng `queue.wait_for_result: true`. Exporter gộp các request đồng thời thành một storage write rồi trả cùng kết quả cho từng caller. `batch.min_size` phải dương; `flush_timeout` giới hạn thời gian chờ khi traffic thấp; `max_size` và `queue_size` cần được tính theo đơn vị sizer và giới hạn backend.

Không dùng `batch` processor fire-and-forget trong pipeline cần truyền lỗi storage về receiver. Bật `wait_for_result` cũng chưa đủ nếu Elasticsearch/OpenSearch vẫn ở `write_mode: async`, hoặc nguồn đã commit/ack trước khi pipeline hoàn tất. Độ bền là thuộc tính end-to-end: storage phải trả kết quả ghi trung thực, exporter phải chờ kết quả, receiver phải chỉ xác nhận sau success và nguồn phải có retry/buffer phù hợp. Theo dõi queue, write failures, backpressure và query lại trace để kiểm chứng.

## Tài liệu tham khảo

- [Jaeger v2 – Delivery Guarantees](https://www.jaegertracing.io/docs/2.22/deployment/delivery-guarantees/): vai trò của storage sync write, exporter queue `wait_for_result`, batching và receiver acknowledgement.
- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): cấu hình at-least-once cho Kafka ingester, `message_marking.after`, exporter queue batching và sizing.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu trúc Collector pipeline và cấu hình `jaeger_storage_exporter`.
- [OpenTelemetry Collector – Batch Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor): batching theo size/timeout và vị trí của processor trong pipeline.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queue, retry, persistent buffering và các metric theo dõi exporter.
- [Jaeger – Synchronous Elasticsearch Writes RFC](https://github.com/jaegertracing/jaeger/blob/main/docs/rfc/0007-synchronous-elasticsearch-writes.md): lý do cần sync write và blocking coalescing batcher để giữ acknowledgement.
