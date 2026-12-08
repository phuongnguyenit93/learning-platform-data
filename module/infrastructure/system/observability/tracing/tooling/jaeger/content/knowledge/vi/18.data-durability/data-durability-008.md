# Ngân sách thử lại phía gửi và phía ingester cho từng mô hình triển khai

## Mục tiêu

Khi Jaeger hoặc storage tạm thời không sẵn sàng, trace chỉ được bảo toàn nếu mỗi chặng trong đường truyền có cách giữ dữ liệu, thử lại và báo lỗi đúng thời điểm. Một cấu hình retry quá ngắn có thể bỏ dữ liệu trong một outage bình thường; retry vô hạn nhưng không có buffer bền vững có thể làm tiến trình hết bộ nhớ hoặc nghẽn toàn bộ pipeline. Retry ở client, Collector, Kafka producer và Ingester cũng có trách nhiệm khác nhau.

**Ngân sách thử lại (retry budget)** là khoảng thời gian, số lần thử hoặc lượng dữ liệu mà một thành phần có thể giữ trong khi đích chưa phục hồi. Ngân sách thực tế không chỉ nằm trong `max_elapsed_time`: nó còn phụ thuộc timeout của request, queue capacity, loại queue (memory hay persistent), Kafka retention, tốc độ ingest và khả năng drain backlog sau outage.

Với Jaeger v2, hai mô hình phổ biến có đặc tính khác nhau:

- **Direct ingest:** ứng dụng gửi OTLP trực tiếp tới Jaeger Collector; Collector ghi storage. Khi storage lỗi, Jaeger trả lỗi retryable về client để SDK/agent thử lại theo ngân sách của phía gửi.
- **Kafka buffering:** Collector ghi trace vào Kafka; Ingester đọc Kafka và ghi storage. Kafka giữ record trong thời gian Ingester hoặc storage gặp sự cố; Ingester phải giữ offset và retry cho tới khi write thành công hoặc record được xử lý theo chính sách poison-pill.

Sau bài học, bạn có thể:

- Xác định retry budget của từng chặng trong direct và Kafka deployment.
- Phân biệt retry timeout với queue capacity và thời gian lưu dữ liệu.
- Cấu hình direct ingest để storage error được trả về client.
- Cấu hình Kafka Ingester theo at-least-once delivery.
- Chọn retry hữu hạn, retry không giới hạn, drop hoặc dead-letter theo loại lỗi.
- Ước lượng thời gian outage mà queue/Kafka có thể hấp thụ.
- Chẩn đoán dữ liệu mất do retry hết hạn, queue overflow, offset commit sớm hoặc retention.

## Retry budget gồm những gì?

Một chặng truyền telemetry thường có bốn giới hạn độc lập:

1. **Request/export timeout:** thời gian một lần export được phép chạy trước khi caller hủy.
2. **Retry elapsed time:** tổng thời gian exporter tiếp tục thử lại sau lỗi tạm thời.
3. **Queue capacity:** lượng batch/byte có thể chờ trong khi retry hoặc chờ đích phục hồi.
4. **Persistence/retention:** dữ liệu còn tồn tại sau khi tiến trình restart hoặc trong thời gian consumer chưa xử lý.

Ngân sách hiệu dụng bị giới hạn bởi thành phần hết hạn trước. Ví dụ, exporter đặt retry 10 phút nhưng caller hủy request sau 30 giây thì lần export đó không thể tiếp tục đủ 10 phút. Tương tự, retry vô hạn không có nghĩa giữ dữ liệu vô hạn nếu queue đầy, pod bị xóa hoặc Kafka xóa record theo retention.

### Phân biệt timeout, retry và queue

| Cơ chế | Câu hỏi trả lời | Khi hết giới hạn |
|---|---|---|
| Request timeout | Một lần gọi được chờ bao lâu? | Lần gọi thất bại hoặc bị hủy |
| `retry_on_failure.max_elapsed_time` | Sau lỗi, exporter thử lại trong bao lâu? | Batch có thể bị bỏ và lỗi trả về caller |
| Sending queue | Có thể giữ bao nhiêu batch đang chờ? | Queue đầy: reject hoặc block tùy cấu hình |
| Persistent queue/WAL | Dữ liệu có sống qua restart không? | Hết dung lượng/ổ đĩa lỗi vẫn có thể mất dữ liệu |
| Kafka retention | Record còn trong log bao lâu? | Record cũ có thể bị xóa dù consumer chưa xử lý |

Exponential backoff có jitter giúp tránh nhiều client cùng retry một lúc sau outage. Tuy nhiên, backoff không tạo thêm capacity. Khi tốc độ đến lớn hơn tốc độ gửi/ghi, backlog tiếp tục tăng dù mỗi request vẫn retry đúng.

## Mô hình 1: ứng dụng gửi OTLP trực tiếp tới Jaeger

Trong mô hình direct, Jaeger Collector nhận OTLP và ghi thẳng vào storage. Không có Kafka ở giữa. Khi storage write thất bại, pipeline cần trả lỗi về OTLP receiver để client biết batch chưa được lưu.

```mermaid
flowchart LR
    A[Ứng dụng / OTel SDK] -->|OTLP| B[Jaeger Collector]
    B --> C[jaeger_storage_exporter]
    C --> D[(Storage)]
    D -. lỗi ghi .-> C
    C -. lỗi trả về .-> B
    B -. 503 / Unavailable .-> A
    A -. retry theo SDK budget .-> B
```

### Phía Jaeger: trả lỗi storage về client

Jaeger v2.23 khuyến nghị direct ingest có các đặc điểm:

- Storage phải trả kết quả ghi đồng bộ và trung thực.
- `jaeger_storage_exporter` dùng queue với `wait_for_result: true` nếu cần batch/queue; exporter chỉ trả thành công sau khi storage write hoàn tất.
- Không đặt Batch Processor trong traces pipeline vì processor này có thể xác nhận batch trước khi export hoàn tất.
- Không bật `retry_on_failure` ở Jaeger storage exporter cho direct ingest. Client đã có trách nhiệm retry; retry ở Collector sẽ giữ request mở trong suốt thời gian chờ và có thể nhân đôi ngân sách.
- Queue đầy nên trả lỗi về client thay vì chặn vô hạn; `block_on_overflow` mặc định false phù hợp với backpressure của direct ingest.

Khi storage lỗi, Jaeger OTLP receiver trả gRPC `Unavailable` hoặc HTTP `503`. Đây là các mã lỗi retryable theo OTLP. Client SDK hoặc agent quyết định có thể giữ batch bao lâu và retry bao nhiêu lần. Do đó, Jaeger có thể báo đúng rằng write thất bại, nhưng thời gian chịu outage thực tế do ngân sách phía gửi quyết định.

Ví dụ cấu hình phần traces pipeline và storage exporter:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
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

Đây là ví dụ cấu trúc; cần khai báo storage extension `primary` và receiver thực tế. Queue có `wait_for_result` nên request upstream chỉ được xác nhận khi storage ghi xong. Nếu bỏ queue hoàn toàn, exporter ghi đồng bộ một lần cho mỗi batch đầu vào; cách này vẫn có thể bảo toàn lỗi nhưng không gom các request thành storage batch lớn.

Với Elasticsearch/OpenSearch, cấu hình `write_mode: sync` để storage trả lỗi write về exporter. Chế độ async có thể trả success trước khi bulk flush hoàn tất; khi flush sau đó thất bại, lỗi không thể truyền ngược về OTLP client. Với Cassandra và ClickHouse, Jaeger storage implementation ghi đồng bộ và trả lỗi theo tài liệu durability của Jaeger.

### Phía ứng dụng: ngân sách hữu hạn

Ứng dụng giữ batch trong SDK processor/exporter buffer. Khi Jaeger trả `Unavailable` hoặc `503`, SDK retry theo backoff cho tới khi một trong các giới hạn hết:

- Export timeout/caller deadline.
- Retry elapsed time của OTLP exporter.
- Dung lượng buffer của SDK processor.
- Vòng đời tiến trình hoặc host.

Ngân sách phụ thuộc ngôn ngữ và phiên bản SDK. Jaeger v2.23 nêu ví dụ Go: Batch Span Processor cấp 30 giây cho một lần export và OTLP exporter có retry budget một phút. Deadline từ caller có thể giới hạn tổng thời gian thực tế; không nên coi một con số của Go SDK là mặc định cho Java, .NET, Python hoặc mọi phiên bản.

Ví dụ khái niệm cho OTLP exporter trong OpenTelemetry Collector ở vai trò gửi tới Jaeger:

```yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger-collector:4317
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
    sending_queue:
      enabled: true
      queue_size: 5000
```

Đây là cấu hình minh họa cho một Collector trung gian, không phải cấu hình storage exporter của Jaeger. Giá trị retry/queue phải dựa trên exporter version, request timeout, số batch/giây và dung lượng memory/disk. Nếu dùng persistent queue, cấu hình `file_storage` và volume bền vững; queue trong memory không sống qua restart.

### Khi nào direct ingest phù hợp?

Direct ingest đơn giản và có độ trễ thấp khi storage khỏe, client SDK có buffer đủ và outage ngắn. Nó phù hợp khi:

- Hệ thống chấp nhận retry budget hữu hạn của SDK.
- Số client không quá lớn hoặc storage có đủ năng lực.
- Có thể trả lỗi về ứng dụng/agent khi storage tạm thời không nhận dữ liệu.
- Không cần một log bền vững độc lập để hấp thụ outage dài.

Nếu storage outage dài hơn ngân sách SDK, batch chưa export có thể bị bỏ khi SDK hết retry hoặc tiến trình dừng. Tăng retry time mà không tăng buffer chỉ chuyển rủi ro sang memory pressure.

## Mô hình 2: ứng dụng → Collector → Kafka → Ingester → Storage

Kafka tạo một ranh giới bền vững giữa Collector và storage. Collector có thể xác nhận dữ liệu sau khi Kafka đã nhận record; Ingester có thể dừng hoặc retry storage trong khi record vẫn nằm trong Kafka.

```mermaid
flowchart LR
    A[Ứng dụng / SDK] -->|OTLP + sender retry| C[Jaeger Collector]
    C -->|Kafka producer retry| K[(Kafka topic)]
    K -->|consumer offset| I[Jaeger Ingester]
    I -->|storage retry| S[(Storage)]
    S -. write error .-> I
    I -. giữ offset / retry .-> K
```

Mô hình này có nhiều ngân sách riêng:

1. Ứng dụng hoặc agent thử lại khi không tới được Collector.
2. Collector thử lại khi Kafka broker chưa nhận record.
3. Kafka giữ record theo retention khi Ingester hoặc storage gặp sự cố.
4. Ingester thử lại storage write và chỉ commit offset sau khi record đã được xử lý bền vững.

Các ngân sách này bảo vệ những failure domain khác nhau. Retry ở ứng dụng không thay thế Kafka retention; Kafka retention không thay thế Ingester retry; Ingester retry vô hạn cũng không cứu được record nếu Kafka xóa record trước khi nó được tiêu thụ.

### Ngân sách phía gửi tới Collector

Chặng ứng dụng → Collector vẫn dùng retry budget của SDK hoặc agent. Nếu Collector không sẵn sàng, client cần giữ batch và thử lại. Nếu ứng dụng gửi tới local agent/sidecar, mạng nội bộ có thể ổn định hơn nhưng agent restart hoặc disk đầy vẫn là failure mode cần xem xét.

Nếu có OpenTelemetry Collector gateway ở giữa, exporter từ agent tới gateway có thể dùng sending queue và retry. Queue bền vững bằng `file_storage` giúp dữ liệu sống qua restart, nhưng phải giám sát disk usage và queue capacity. Khi queue đầy, exporter có thể block hoặc reject tùy cấu hình.

### Ngân sách Collector → Kafka

Kafka exporter là sender ở chặng này. Nó cần retry khi broker tạm thời không sẵn sàng và có queue phù hợp để hấp thụ burst. Jaeger Kafka exporter dựa trên OpenTelemetry Collector Contrib; tài liệu exporter khuyến nghị Batch Processor và queued retry để tăng throughput/resilience.

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092, kafka-3:9092]
    sending_queue:
      enabled: true
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 10m
    traces:
      topic: jaeger-spans
      encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [kafka]
```

Ví dụ minh họa; kiểm tra schema Kafka exporter đúng phiên bản Contrib được build trong Jaeger. Nếu retry budget hoặc sending queue của Collector hết trước khi broker phục hồi, exporter có thể trả lỗi và dữ liệu có thể bị mất nếu không còn buffer upstream. Cấu hình producer acknowledgements, replication factor và min in-sync replicas của Kafka để mức xác nhận ghi phù hợp với durability mong muốn.

Một broker trả success không đồng nghĩa dữ liệu đã được sao chép tới mọi replica nếu producer dùng acknowledgement yếu. Nếu cần mức bền vững cao hơn, đánh giá `required_acks=all`, replication factor, `min.insync.replicas`, leader election và tình trạng ISR theo phiên bản Kafka.

### Ngân sách Kafka retention

Kafka là buffer bền vững, nhưng thời gian lưu record là hữu hạn. Để tính thời gian outage Ingester có thể chịu:

```text
Dung lượng backlog (byte) = ingress_rate (byte/s) × outage_duration (s)

Thời gian buffer xấp xỉ = dung lượng Kafka khả dụng / ingress_rate

Điều kiện drain backlog: ingest_rate_ingester > ingress_rate_collector
```

Nếu Ingester ngừng 6 giờ, topic cần đủ dung lượng và retention để giữ dữ liệu tồn đọng cộng thêm thời gian khôi phục và drain. Nếu retention chỉ còn 4 giờ, record cũ có thể bị xóa trước khi Ingester quay lại dù offset chưa tiến. Hãy chừa headroom cho burst, replication overhead và kích thước record thực tế.

Retention theo thời gian và retention theo dung lượng đều cần được tính. Khi dùng `retention.bytes` theo partition, tổng dung lượng khả dụng phụ thuộc số partition; khi dùng `retention.ms`, record vẫn có thể bị xóa khi hết tuổi ngay cả khi consumer lag còn cao.

## Ngân sách phía Ingester → Storage

Đây là điểm quyết định at-least-once delivery trong Kafka deployment. Kafka receiver có durable log phía sau, nên nếu storage write lỗi, Ingester có thể giữ offset chưa commit để record được gửi lại.

Jaeger v2.23 yêu cầu phối hợp receiver và exporter:

- Kafka receiver: `message_marking.after: true` để đánh dấu offset sau khi pipeline xử lý; `on_error: false` để không bỏ qua record lỗi.
- Storage exporter: `retry_on_failure.max_elapsed_time: 0` để không dừng retry theo thời gian.
- Exporter queue: `wait_for_result: true` để chờ storage write; `block_on_overflow: true` để queue đầy thì chờ thay vì reject record Kafka đã giao.
- Ingester pipeline: không đặt Batch Processor, vì processor có thể acknowledge trước khi storage write hoàn tất.
- Storage: trả lỗi khi write thất bại; Elasticsearch/OpenSearch cần `write_mode: sync`.

Ví dụ cấu hình cốt lõi:

```yaml
receivers:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092, kafka-3:9092]
    traces:
      topics: [jaeger-spans]
      encoding: otlp_proto
      initial_offset: earliest
    message_marking:
      after: true
      on_error: false

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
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

service:
  pipelines:
    traces:
      receivers: [kafka]
      exporters: [jaeger_storage_exporter]
```

Ví dụ chỉ thể hiện phần retry/durability; cần khai báo storage extension và backend `primary`. `max_elapsed_time: 0` nghĩa là exporter không tự bỏ batch sau một khoảng retry hữu hạn. Đây là lựa chọn phù hợp khi Kafka còn giữ record và offset chưa commit. Nó không có nghĩa hệ thống có thể retry vô hạn mà không cần capacity, retention hoặc xử lý poison pill.

### Retry phía exporter hay error_backoff phía receiver?

Kafka receiver có `error_backoff` để retry record lỗi ngay tại receiver. Jaeger tài liệu hóa đây là phương án thay thế cho `retry_on_failure` ở storage exporter:

- Exporter retry giữ retry gần component gặp lỗi và có thể gửi lại storage batch đã gom.
- Receiver `error_backoff` thử lại record tại chỗ; khi hết budget, nó rewind partition về record lỗi thay vì pause partition.

Chọn một chiến lược theo hướng dẫn phiên bản đang chạy. Không bật nhiều tầng retry vô hạn một cách tùy tiện vì có thể kéo dài thời gian xử lý, làm khó dự đoán timeout và che khuất nguyên nhân lỗi.

Nếu dùng exporter retry, Jaeger v2.23 lưu ý Kafka receiver mặc định có thể pause partition khi pipeline trả lỗi; một consumer group rebalance mới có thể gán partition lại. Với một ingester replica duy nhất, không có rebalance để khởi động lại partition, nên retry vô hạn ở exporter là cần thiết để tránh partition bị kẹt vĩnh viễn.

## Poison pill: lỗi không thể giải quyết bằng retry

Không phải mọi lỗi storage đều tạm thời. Một document bị từ chối vĩnh viễn do mapping, payload không hợp lệ hoặc giới hạn backend có thể thất bại ở mọi lần thử. Đây là poison pill.

Nếu Ingester retry vô hạn mà không có chính sách poison pill, một record lỗi có thể giữ offset của partition mãi mãi. Có hai cách xử lý:

1. **Drop:** cấu hình storage `poison_pill_handling: drop` khi chính sách cho phép bỏ span không thể ghi. Phải giám sát số span bị drop và nguyên nhân.
2. **Dead-letter pipeline:** chuyển span bị storage từ chối sang Kafka topic hoặc sink riêng để kiểm tra, sửa và replay sau.

Với Elasticsearch/OpenSearch, Jaeger cần `write_mode: sync` để phát hiện lỗi ghi. Dead-letter pipeline có thể dùng `poison_pill_handling: fail` để exporter báo lỗi cho connector; connector chuyển các span bị từ chối sang pipeline riêng. Sink của dead-letter cần xác nhận đồng bộ; sending queue của sink phải tắt để connector chỉ acknowledge khi sink thực sự nhận dữ liệu.

Không coi `max_elapsed_time: 0` là chính sách xử lý mọi lỗi. Nó phù hợp với lỗi tạm thời; lỗi vĩnh viễn cần drop có kiểm soát hoặc dead-letter.

## Ngân sách khác nhau theo mô hình triển khai

| Mô hình | Phía gửi | Phía trung gian | Phía storage/ingester | Nguồn chịu outage chính |
|---|---|---|---|---|
| App → Jaeger → Storage | SDK/agent retry hữu hạn | Jaeger trả 503/Unavailable; không retry storage exporter | Ghi đồng bộ, `wait_for_result` | SDK buffer/retry budget |
| App → OTel Agent → Jaeger → Storage | SDK retry tới agent; agent exporter retry/queue tới Jaeger | Jaeger trả lỗi khi storage write thất bại | Ghi đồng bộ | Agent queue/WAL và SDK buffer |
| App → Jaeger Collector → Kafka → Ingester → Storage | SDK retry tới Collector | Kafka exporter queue/retry và Kafka durability/retention | Ingester retry không giới hạn, offset giữ tới khi xử lý | Kafka retention và ingester retry |
| App → OTel Gateway → Jaeger Collector → Kafka → Ingester | SDK/agent và gateway exporter có budget riêng | Kafka producer retry | Ingester retry + Kafka retention | Persistent queue từng hop và Kafka |

Mỗi chặng cần có owner và ngân sách được ghi rõ. Không cộng đơn giản các timeout thành một con số end-to-end: các chặng có thể hoạt động đồng thời, buffer khác đơn vị và failure mode khác nhau. Với outage storage trong Kafka mode, Collector vẫn có thể publish vào Kafka nên retry phía gửi không cần chờ storage phục hồi; thời gian chịu outage chủ yếu phụ thuộc Kafka retention và Ingester/storage recovery.

## Tính toán ngân sách theo lưu lượng

### Queue trong memory hoặc disk

Nếu queue có capacity Q byte và tốc độ dữ liệu đến R byte/giây, thời gian hấp thụ outage xấp xỉ:

```text
T_queue = Q / R
```

Ví dụ queue 20 GiB, ingest 2 MiB/s có thể giữ khoảng 2,9 giờ nếu không tính overhead và queue đã trống lúc bắt đầu. Nếu queue đã dùng 50%, thời gian còn lại gần một nửa. Với queue theo số request/batch, cần dùng throughput batch/giây thay cho byte/giây.

### Kafka retention

Với Kafka, tính dung lượng theo replication:

```text
Dung lượng vật lý ≈ ingress_bytes_per_second
                    × retention_seconds
                    × replication_factor
                    + headroom
```

Đây là ước lượng thô; compression, segment overhead, phân bố partition và retention policy làm thay đổi dung lượng thực tế. Dùng số byte đã ghi broker và replication factor thật để sizing.

### Thời gian drain sau outage

Nếu backlog là B byte, Ingester có thể ghi storage ở tốc độ C byte/giây và Collector tiếp tục tạo dữ liệu ở tốc độ I byte/giây:

```text
T_drain = B / (C - I), với C > I
```

Nếu C ≤ I, backlog không giảm. Trong thời gian drain, cần giữ đủ Kafka retention để record cũ không hết hạn trước khi được đọc. Storage phải có capacity vượt ingest rate bình thường để vừa nhận dữ liệu mới vừa xử lý backlog.

## Theo dõi retry budget trong production

Không thể quản lý retry chỉ bằng cách xem log lỗi. Cần quan sát từng lớp:

| Lớp | Tín hiệu cần theo dõi | Dấu hiệu ngân sách sắp cạn |
|---|---|---|
| SDK/agent | Export failures, retry attempts, dropped spans, queue occupancy | Buffer gần đầy, export timeout hoặc dropped spans tăng |
| OTel Collector | `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity`, send failures, enqueue failures | Queue gần capacity, retry kéo dài, enqueue fail |
| Kafka producer/broker | Produce errors, request latency, under-replicated partitions, disk usage | Producer retry tăng, ISR thiếu, broker disk gần đầy |
| Kafka consumer/Ingester | Consumer-group lag, offset progress, receiver errors, paused partitions | Lag tăng liên tục hoặc offset đứng yên |
| Storage exporter | Queue occupancy, write latency, retry errors, dead-letter/drop counts | Queue đầy, retry liên tục, poison pill tăng |
| Storage backend | Bulk rejections, write errors, disk watermark, shard health | Backend reject write hoặc không còn capacity |

Metric names thay đổi theo component và phiên bản; kiểm tra telemetry nội bộ được bật trong deployment. Đối chiếu cả log topic/partition/offset khi Ingester bị kẹt. Consumer lag trực tiếp từ Kafka broker là tín hiệu quan trọng, không chỉ dựa vào metric receiver.

## Quy trình chọn retry budget

1. Xác định outage nào cần chịu: client-to-collector, collector-to-Kafka hay ingester-to-storage.
2. Chọn thời gian outage mục tiêu theo SLO và lịch sử sự cố.
3. Đo ingest rate theo byte/giây và kích thước batch p95.
4. Tính queue/Kafka capacity cần thiết, có headroom cho burst và drain.
5. Chọn request timeout và retry elapsed time sao cho caller còn thời gian xử lý lỗi.
6. Chọn persistent queue nếu dữ liệu phải sống qua restart; xác minh volume/disk bền vững.
7. Với Kafka Ingester, cấu hình offset marking, exporter wait/retry và poison-pill policy cùng nhau.
8. Kiểm thử outage storage và phục hồi trong staging.
9. Xác nhận không mất trace, hiểu duplicate semantics và đo thời gian drain.
10. Đặt alert trước khi queue hoặc retention chạm ngưỡng nguy hiểm.

## Thực hành: so sánh direct ingest và Kafka buffering

### Bài 1: direct ingest với storage outage

1. Chạy Jaeger Collector với OTLP receiver và storage exporter cấu hình `wait_for_result: true`.
2. Bảo đảm không có Batch Processor trong traces pipeline và storage trả lỗi đồng bộ.
3. Gửi trace từ SDK có retry budget đã biết.
4. Tạm thời làm storage từ chối write trong môi trường test.
5. Quan sát Jaeger trả `Unavailable`/`503` và SDK retry.
6. Khôi phục storage trước khi SDK hết budget.
7. Xác nhận trace được ghi; lặp lại với outage dài hơn budget để quan sát dropped/export failure.

### Bài 2: Kafka Ingester với storage outage

1. Chạy Collector publish vào Kafka topic.
2. Chạy Ingester với `message_marking.after: true`, `on_error: false`, `wait_for_result: true`, `block_on_overflow: true` và retry không giới hạn.
3. Tạm thời làm storage từ chối write.
4. Quan sát Kafka consumer lag tăng và offset không tiến qua record chưa ghi.
5. Khôi phục storage trước khi Kafka retention hết hạn.
6. Xác nhận Ingester retry, ghi trace và drain backlog.
7. So sánh thời gian outage được chịu với direct ingest.

### Bài 3: kiểm tra poison pill

1. Trong môi trường test, tạo một span/document bị backend từ chối vĩnh viễn.
2. Chạy với `poison_pill_handling: fail` và quan sát partition bị giữ.
3. Chuyển sang drop hoặc dead-letter theo chính sách.
4. Xác nhận partition tiếp tục và record lỗi được đếm/lưu riêng.
5. Xác nhận các trace hợp lệ phía sau không bị kẹt.

Không dừng storage, thay offset hoặc tạo poison pill trên production để làm bài tập.

## Checklist review cấu hình

- [ ] Đã vẽ rõ các hop: SDK, agent/gateway, Jaeger Collector, Kafka, Ingester và storage.
- [ ] Mỗi hop có retry budget, timeout và queue capacity riêng.
- [ ] Direct ingest trả storage failure về OTLP client.
- [ ] Direct ingest không retry storage exporter để giữ request mở quá lâu.
- [ ] Direct ingest dùng storage write đồng bộ và không có Batch Processor acknowledge sớm.
- [ ] Client retry budget phù hợp với outage mục tiêu và SDK buffer.
- [ ] Queue quan trọng có persistent storage nếu cần sống qua restart.
- [ ] Kafka producer retry, acknowledgements, replication và retention được sizing.
- [ ] Ingester chỉ commit offset sau khi pipeline/storage xử lý thành công.
- [ ] Ingester exporter dùng `wait_for_result` và retry phù hợp.
- [ ] Queue overflow ở Ingester tạo backpressure.
- [ ] Không dùng Batch Processor trong Ingester pipeline theo cấu hình at-least-once.
- [ ] Storage trả lỗi thật; Elasticsearch/OpenSearch dùng `write_mode: sync`.
- [ ] Poison pill có chính sách drop hoặc dead-letter.
- [ ] Consumer lag, queue occupancy, retry errors và storage rejections có alert.
- [ ] Đã kiểm thử outage dài hơn và ngắn hơn retry budget trong staging.
- [ ] Đã đo drain time và xác nhận Kafka retention đủ dài.

## Nguyên tắc ghi nhớ

Ở direct ingest, Jaeger trả `Unavailable`/`503` khi storage write lỗi và để SDK/agent retry theo ngân sách hữu hạn của phía gửi; storage exporter không retry ở tầng Jaeger. Ở Kafka deployment, Collector retry tới broker, Kafka giữ record theo retention và Ingester retry storage cho tới khi thành công, đồng thời chỉ commit offset sau khi pipeline đã xử lý. Retry vô hạn cần buffer bền vững và poison-pill policy; retry hữu hạn cần queue đủ lớn cho outage mục tiêu. Hãy thiết kế ngân sách cho từng hop, đo tốc độ dữ liệu và kiểm thử outage/restore thay vì chỉ tăng số lần retry.

## Tài liệu tham khảo

- [Jaeger v2 Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/) — direct OTLP retry, storage acknowledgement, Kafka Ingester offset, retry và dead-letter.
- [Jaeger v2 Kafka Storage](https://www.jaegertracing.io/docs/2.23/storage/kafka/) — Collector/Kafka/Ingester, at-least-once delivery, partition và retention.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — storage exporter queue, `wait_for_result` và pipeline configuration.
- [OpenTelemetry Collector Resiliency](https://opentelemetry.io/docs/collector/resiliency/) — sending queue, retry, persistent queue và data loss scenarios.
- [OpenTelemetry Collector Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/) — exporter queue, retry và chẩn đoán mất dữ liệu.
- [OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — transient errors và exponential backoff retry.
