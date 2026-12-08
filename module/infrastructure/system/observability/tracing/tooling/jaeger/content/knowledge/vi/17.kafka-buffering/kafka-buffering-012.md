# Phân biệt Kafka làm bộ đệm với kho dùng để phục vụ truy vấn trace

Kafka thường xuất hiện giữa Jaeger Collector và storage trong kiến trúc tracing có lưu lượng lớn. Vai trò của Kafka là tiếp nhận và giữ tạm các record trace trong topic để tách tốc độ ingest khỏi tốc độ ghi database. Một Jaeger Ingester đọc các record đó rồi ghi span vào backend lưu trữ thực tế. Jaeger Query tiếp tục đọc trace từ backend này để phục vụ Search, Trace details và UI.

Vì vậy, Kafka buffer và trace storage là hai lớp khác nhau. Kafka giữ message theo partition, offset và retention của topic; nó không cung cấp giao diện Jaeger Query để tìm trace theo Trace ID, service, operation, tag hoặc thời gian. Trace chỉ xuất hiện trong Jaeger UI sau khi Ingester đọc record và ghi span vào storage mà Query đang sử dụng.

Bài học này trình bày luồng Collector → Kafka → Ingester → trace storage → Query, cách cấu hình Kafka exporter/receiver trong Jaeger v2, thiết kế topic và partition, scale Ingester, xử lý consumer lag, bảo mật broker và xây dựng at-least-once delivery. Bạn cũng sẽ phân biệt Kafka retention với trace retention, hiểu các điểm có thể mất dữ liệu và thực hành xác minh một Trace ID xuyên suốt toàn bộ pipeline.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích Kafka là persistent buffer trung gian, không phải trace storage của Jaeger Query.
- Phân biệt Collector, Ingester, Query và backend lưu trace.
- Mô tả đường đi của span từ OTLP đến Kafka và từ Kafka đến storage.
- Cấu hình Kafka exporter ở Collector và Kafka receiver ở Ingester.
- Hiểu topic, partition, offset, consumer group và retention.
- Chọn số partition theo throughput, batch size và số Ingester.
- Phân biệt Kafka acknowledgement, offset commit và storage acknowledgement.
- Cấu hình at-least-once delivery bằng message marking, retry và exporter queue.
- Xử lý lỗi backend, queue overflow, poison pill và dead-letter pipeline.
- Bảo vệ topic bằng TLS, authentication và broker ACL.
- Theo dõi consumer lag, partition bị dừng và thời gian từ ingest đến searchable.
- Chẩn đoán trace còn trong Kafka nhưng chưa xuất hiện trong Jaeger UI.

## 1. Kafka nằm ở đâu trong kiến trúc Jaeger?

Jaeger v2 có thể chạy theo nhiều vai trò. Trong mô hình có Kafka, ba vai trò chính được tách ra:

- **Collector:** nhận trace từ ứng dụng hoặc OpenTelemetry Collector, sau đó xuất dữ liệu vào Kafka.
- **Ingester:** đọc record từ Kafka và ghi span vào trace storage.
- **Query:** đọc trace storage và cung cấp API/UI để tìm kiếm, xem trace.

Luồng tổng thể:

```mermaid
flowchart LR
    A["Ứng dụng / OTel SDK"] -->|OTLP| C["Jaeger Collector"]
    C -->|Kafka exporter| K[("Kafka topic")]
    K -->|Kafka receiver| I["Jaeger Ingester"]
    I -->|Storage exporter| S[("Trace storage")]
    S --> Q["Jaeger Query"]
    Q --> U["Jaeger UI / API"]
```

Collector và Ingester có thể dùng cùng Jaeger binary nhưng chạy với cấu hình role khác nhau. Query thường chạy riêng để phục vụ traffic đọc và có thể scale độc lập với đường ingest.

Kafka tạo một ranh giới lưu đệm giữa Collector và database. Khi storage chậm hoặc tạm thời unavailable, Collector vẫn có thể ghi record vào Kafka nếu broker còn khả năng nhận và topic còn dung lượng. Ingester có thể tiếp tục đọc sau khi backend phục hồi.

### Kafka thay đổi điểm nghẽn như thế nào?

Khi ghi trực tiếp, Collector phụ thuộc vào khả năng nhận write của storage ngay tại thời điểm ingest. Nếu storage không theo kịp peak traffic, Collector có thể phải giữ queue trong bộ nhớ hoặc trả lỗi cho SDK.

Khi đi qua Kafka:

1. Collector ghi trace vào broker.
2. Broker lưu record trong topic theo replication và retention policy.
3. Ingester đọc record theo partition.
4. Ingester chuyển span sang storage.
5. Query đọc dữ liệu từ storage sau khi backend có thể phục vụ truy vấn.

Kafka giúp hấp thụ burst và tách hai tốc độ. Nó không làm storage có throughput vô hạn. Nếu Ingester liên tục chậm hơn tốc độ producer, consumer lag sẽ tăng; khi record hết retention trước khi được xử lý, trace vẫn có thể mất khỏi pipeline.

## 2. Kafka không phải nơi Jaeger Query tìm trace

Đây là ranh giới quan trọng nhất của bài học:

| Thành phần | Lưu loại dữ liệu nào? | Ai đọc? | Mục đích |
|---|---|---|---|
| Kafka topic | Message chứa batch/span telemetry | Jaeger Ingester, post-processing consumer | Buffer, replay trong thời hạn retention, phân phối stream |
| Trace storage | Span/trace theo schema backend Jaeger | Jaeger Query, dependency job | Tìm theo Trace ID, service, operation, tag và thời gian |
| Dependency storage | Quan hệ caller/callee đã tổng hợp | Jaeger Query / Dependencies UI | Hiển thị service graph |
| Metrics storage | RED time series nếu triển khai SPM | Jaeger Query / Monitor UI | Request rate, error rate, duration |

Jaeger Query không lấy trace trực tiếp từ Kafka topic. Nếu Kafka có record nhưng Ingester chưa ghi vào storage, Jaeger UI chưa thể tìm thấy trace đó.

Ví dụ, Collector đã publish một record vào topic `jaeger-spans`. Kafka broker xác nhận record được ghi, nhưng Ingester đang dừng. Khi người dùng tìm Trace ID trong Jaeger UI, kết quả vẫn rỗng vì backend trace chưa nhận span.

Để điều tra, cần kiểm tra hai trạng thái độc lập:

- Record có tồn tại trong Kafka topic và consumer group đã đọc đến đâu?
- Span có được ghi vào trace storage mà Query đang tham chiếu hay chưa?

Không dùng Kafka topic làm nơi truy vấn trace tương tác, và cũng không xem việc record còn trong Kafka là bằng chứng trace đã được lưu trong Jaeger.

## 3. Kafka buffer khác queue trong bộ nhớ

Collector có thể dùng queue trong exporter để làm mượt các peak ngắn. Queue trong bộ nhớ và Kafka khác nhau về vòng đời và phạm vi chịu lỗi.

| Đặc điểm | In-memory exporter queue | Kafka |
|---|---|---|
| Vị trí | RAM của tiến trình Collector | Broker cluster và log trên đĩa |
| Chịu restart Collector | Queue có thể mất nếu không persistent | Record vẫn còn trong retention nếu broker còn dữ liệu |
| Dung lượng | Giới hạn theo memory/queue size | Giới hạn theo disk, retention và quota |
| Replay | Không có khả năng replay độc lập sau khi process mất queue | Consumer có thể tiếp tục từ offset đã commit |
| Scale consumer | Không có partition assignment như Kafka | Consumer group phân phối partition |
| Tác dụng | Hấp thụ burst ngắn trước exporter | Tách Collector khỏi Ingester/storage trong thời gian dài hơn |

Một queue trong bộ nhớ vẫn có thể hữu ích ngay cả khi đã dùng Kafka, nhưng không thay thế broker. Ví dụ Collector có thể queue ngắn hạn khi Kafka tạm thời bận; nếu Collector bị restart trước khi queue được gửi, dữ liệu trong RAM có thể mất.

Kafka cũng không tự động bảo đảm không mất dữ liệu. Cần cấu hình producer acknowledgement, replication, broker durability, consumer offset và xử lý lỗi của pipeline. Mỗi lớp có một hợp đồng riêng.

## 4. Đường ghi: Collector xuất span vào Kafka

Jaeger v2 dùng Kafka exporter từ OpenTelemetry Collector Contrib. Exporter nhận telemetry từ traces pipeline và ghi record vào topic.

Ví dụ cấu hình Collector đơn giản:

```yaml
service:
  extensions: [healthcheckv2]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [kafka]

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  kafka:
    brokers:
      - kafka-1:9092
      - kafka-2:9092
      - kafka-3:9092
    traces:
      topic: jaeger-spans
      encoding: otlp_proto

extensions:
  healthcheckv2:
    use_v2: true
    http:
      endpoint: 0.0.0.0:13133
```

Đây là ví dụ minh họa. Tên broker, topic, protocol và các tùy chọn producer cần thay theo cluster. Jaeger v2.23 sử dụng Kafka exporter/receiver từ `opentelemetry-collector-contrib`; kiểm tra README và component list của đúng release khi cần các tùy chọn nâng cao.

### Encoding

Hai phía phải thống nhất encoding. Ví dụ trên dùng `otlp_proto`, tức payload OTLP Protobuf. Kafka receiver ở Ingester cũng phải đọc cùng encoding.

Kafka exporter/receiver hỗ trợ nhiều định dạng theo component và phiên bản, gồm OTLP, Jaeger và Zipkin. Không chọn encoding chỉ vì tên topic có chữ Jaeger; hãy cấu hình dựa trên định dạng record thực tế.

### Producer acknowledgement

Kafka producer có thể được cấu hình để chờ broker xác nhận record. Với Kafka exporter, cần xem các tùy chọn producer của phiên bản Contrib đang dùng, đặc biệt `required_acks`, retry và compression.

- Acknowledgement từ leader xác nhận leader đã nhận record.
- Acknowledgement từ tất cả in-sync replicas tăng mức xác nhận replication.
- Nếu producer không chờ broker xác nhận, Collector có thể báo export thành công khi record chưa được broker bảo đảm theo mức mong muốn.

Thiết lập producer phải phù hợp với `replication.factor` và `min.insync.replicas` của topic. Cấu hình `acks=all` không thể bù cho topic chỉ có một replica; ngược lại, yêu cầu tất cả replica nhưng không đủ in-sync replica có thể khiến producer nhận lỗi và cần retry.

Producer acknowledgement chỉ xác nhận lớp Kafka. Nó không xác nhận Ingester đã ghi span vào trace storage.

## 5. Topic, partition và offset

Kafka lưu record trong topic. Topic được chia thành các partition độc lập, mỗi partition là một log có thứ tự riêng.

Các khái niệm:

- **Topic:** tên luồng dữ liệu, ví dụ `jaeger-spans`.
- **Partition:** đơn vị song song hóa và lưu thứ tự record.
- **Offset:** vị trí của record trong một partition.
- **Producer:** Collector gửi record vào topic.
- **Consumer:** Ingester đọc record.
- **Consumer group:** nhóm Ingester phối hợp chia partition và quản lý offset đã commit.
- **Retention:** thời gian hoặc dung lượng Kafka giữ record trước khi xóa theo policy.

```mermaid
flowchart TB
    T["Topic: jaeger-spans"]
    T --> P0["Partition 0: offset 0, 1, 2, ..."]
    T --> P1["Partition 1: offset 0, 1, 2, ..."]
    T --> P2["Partition 2: offset 0, 1, 2, ..."]
    P0 --> I0["Ingester A"]
    P1 --> I1["Ingester B"]
    P2 --> I0
```

Kafka bảo đảm thứ tự trong một partition, không bảo đảm thứ tự toàn cục giữa các partition. Tracing thường cần ghép span bằng Trace ID và quan hệ span ID; không nên giả định tất cả span của một trace luôn được xử lý theo thứ tự thời gian toàn cục.

Nếu thứ tự record theo Trace ID quan trọng với một pipeline hậu xử lý, hãy kiểm tra partition key của exporter và cách consumer xử lý. Không mặc định thứ tự ở Kafka tương đương thứ tự thực thi giữa các service.

### Tạo topic trước

Nếu Kafka cluster tắt auto topic creation, topic phải được tạo trước khi Collector publish. Trong production nên quản lý topic như tài nguyên hạ tầng, khai báo rõ:

- Partition count.
- Replication factor.
- `min.insync.replicas`.
- Retention theo thời gian/dung lượng.
- Cleanup policy.
- ACL cho producer và consumer.
- Giới hạn kích thước message.

Tên topic trong Collector và Ingester phải trùng nhau. Nếu Collector ghi `jaeger-spans-prod` nhưng Ingester đọc `jaeger-spans`, cả hai tiến trình có thể hoạt động bình thường mà không truyền được trace.

## 6. Cấu hình Ingester đọc Kafka và ghi trace storage

Ingester dùng Kafka receiver thay cho OTLP/Jaeger receiver. Sau khi đọc record, pipeline gửi span đến `jaeger_storage_exporter`, nơi ghi dữ liệu vào backend được khai báo trong Jaeger Storage extension.

Ví dụ cấu hình khái quát:

```yaml
service:
  extensions: [jaeger_storage, healthcheckv2]
  pipelines:
    traces:
      receivers: [kafka]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

receivers:
  kafka:
    brokers:
      - kafka-1:9092
      - kafka-2:9092
      - kafka-3:9092
    traces:
      topics:
        - jaeger-spans
      encoding: otlp_proto
      initial_offset: earliest

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store

extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
```

Các điểm cần lưu ý:

- `brokers` trỏ đến Kafka cluster.
- `traces.topics` phải khớp topic của Collector.
- `encoding` phải khớp encoding phía producer.
- `initial_offset: earliest` áp dụng khi consumer group chưa có committed offset; khi đã có offset, consumer tiếp tục theo trạng thái group.
- `trace_storage` tham chiếu key trong `jaeger_storage.backends`.
- `jaeger_storage_exporter` ghi span vào backend thực tế.

Ví dụ dùng Elasticsearch để minh họa. Có thể thay bằng OpenSearch, Cassandra hoặc backend khác được Jaeger v2 hỗ trợ. Với Elasticsearch/OpenSearch, nếu cần lỗi ghi được truyền về Ingester thì phải dùng `write_mode: sync` và cấu hình poison-pill handling hoặc dead-letter pipeline phù hợp.

Cấu hình mẫu đơn giản có thể dùng `batch` processor để tăng hiệu quả. Tuy nhiên, nếu mục tiêu là at-least-once delivery từ Kafka đến storage, phải áp dụng cấu hình durability chuyên biệt ở các phần tiếp theo; batch processor mặc định xác nhận sớm và làm mất ý nghĩa của offset acknowledgement sau khi storage ghi xong.

## 7. Query đọc backend nào?

Jaeger Query tham chiếu cùng trace storage mà Ingester ghi. Ví dụ:

```yaml
service:
  extensions: [jaeger_query, jaeger_storage]

extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

  jaeger_query:
    storage:
      traces: primary_store
    http:
      endpoint: 0.0.0.0:16686
```

Collector, Ingester và Query có thể chạy ở các deployment riêng. Điều quan trọng là Ingester ghi vào backend mà Query đọc. Nếu Ingester ghi vào cluster A nhưng Query trỏ cluster B, trace đã được lưu thành công nhưng UI không thể tìm thấy.

Kafka không cần được khai báo trong Query storage. Query không tiêu thụ topic để phục vụ tìm kiếm. Khi cần xem trace, Query đọc raw spans từ backend như Elasticsearch/OpenSearch/Cassandra hoặc storage adapter tương ứng.

### Kiểm tra Trace ID xuyên suốt

Một quy trình xác minh nên theo dõi cùng Trace ID ở từng lớp:

1. Ứng dụng tạo trace và gửi OTLP đến Collector.
2. Collector export record vào Kafka topic.
3. Consumer group của Ingester đọc partition chứa record.
4. Ingester export span vào trace storage.
5. Jaeger Query tìm trace theo Trace ID.
6. Jaeger UI hiển thị timeline và span.

Nếu bước 2 thành công nhưng bước 3 chưa diễn ra, kiểm tra consumer group và lag. Nếu bước 3 đã đọc nhưng bước 4 lỗi, kiểm tra exporter/storage logs. Nếu bước 4 thành công nhưng bước 5 chưa thấy, kiểm tra index/refresh, Query storage reference và thời gian dữ liệu trở nên searchable.

## 8. Offset commit và at-least-once delivery

Offset là vị trí Kafka consumer group đã xác nhận xử lý. Khi offset được commit, Kafka xem record trước vị trí đó đã hoàn tất đối với group. Nếu commit quá sớm, một record có thể bị xem là đã xử lý dù storage chưa ghi span.

Trong cấu hình Ingester mặc định, Kafka receiver commit offset khi pipeline chấp nhận record. Nhưng nếu pipeline đã trả success trước khi storage write hoàn tất, backend outage có thể làm mất span mà Kafka không gửi lại.

### Cấu hình at-least-once

Để chỉ commit offset sau khi span được lưu bền vững, cần phối hợp cả receiver, pipeline, exporter và storage:

1. Kafka receiver đánh dấu record sau khi pipeline xử lý thành công.
2. Pipeline không dùng `batch` processor xác nhận sớm.
3. Exporter queue dùng `wait_for_result: true`.
4. Queue block khi đầy để không từ chối record đã được Kafka giao.
5. Exporter retry lỗi storage không giới hạn thời gian hoặc theo chính sách rõ ràng.
6. Storage phải trả lỗi trung thực khi write thất bại.
7. Với Elasticsearch/OpenSearch, dùng sync write mode.
8. Xử lý poison pill để một document lỗi vĩnh viễn không chặn partition mãi mãi.

Cấu hình trọng tâm:

```yaml
receivers:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092]
    traces:
      topics: [jaeger-spans]
      encoding: otlp_proto
    message_marking:
      after: true
      on_error: false

processors: []

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store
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

Ý nghĩa:

- `message_marking.after: true`: chỉ mark/commit offset sau khi pipeline đã xử lý record.
- `on_error: false`: không skip record khi xử lý lỗi.
- `processors: []`: tránh batch processor trả success trước storage.
- `retry_on_failure.max_elapsed_time: 0`: tiếp tục retry không giới hạn theo cấu hình này.
- `wait_for_result: true`: exporter queue chỉ trả kết quả sau khi storage write hoàn tất.
- `block_on_overflow: true`: queue đầy thì chờ chỗ trống thay vì trả lỗi ngay cho record Kafka đã giao.
- Batcher nằm trong exporter queue, cho phép gom nhiều record trước một storage write mà vẫn trả kết quả cho từng caller.

Đây là cấu hình at-least-once, không phải exactly-once. Nếu Ingester ghi span thành công nhưng process chết trước khi offset commit, Kafka có thể gửi record lại. Backend có thể nhận lần ghi lặp. Cần dựa vào khả năng ghi idempotent của storage và chấp nhận retry/replay trong thiết kế.

## 9. Tại sao phải bỏ batch processor?

Batch processor thường gom span rồi chuyển batch sang goroutine nền. Nó có thể trả success cho receiver ngay sau khi nhận batch, trong khi storage exporter vẫn chưa ghi xong. Nếu storage thất bại sau đó, lỗi không truyền ngược về Kafka receiver để giữ offset.

Với mục tiêu at-least-once, batching nên đặt trong exporter queue có `wait_for_result: true`, không đặt ở traces pipeline theo cách xác nhận sớm.

| Cách batching | Khi nào caller nhận success? | Phù hợp at-least-once? |
|---|---|---|
| Batch processor trong pipeline | Khi batch được nhận vào xử lý nền | Không, storage failure có thể không quay lại receiver |
| Exporter queue không wait | Khi record được enqueue | Không |
| Exporter queue với wait_for_result | Sau khi batch được storage ghi và trả kết quả | Có, nếu các lớp còn lại cũng được cấu hình đúng |
| Không queue, sync exporter | Sau khi storage write hoàn tất | Có, nhưng mỗi request có thể tạo một storage write riêng |

Exporter queue có batcher giúp gom request từ nhiều partition/client thành storage write lớn hơn, nhưng caller vẫn chờ kết quả cuối. Đặt `batch.min_size` lớn hơn 0; nếu bằng 0, batcher có thể flush mỗi request ngay khi đến và không gom được batch như mong muốn.

## 10. Storage phải trả lỗi đúng lúc

At-least-once chỉ hoạt động nếu storage exporter biết write thất bại và trả lỗi về pipeline.

### Cassandra và ClickHouse

Theo tài liệu Jaeger v2.23, Cassandra và ClickHouse trả lỗi đồng bộ khi write thất bại. Ingester có thể nhận lỗi và retry theo cấu hình.

### Elasticsearch và OpenSearch

Hai backend này mặc định có thể dùng `write_mode: async`, tức Jaeger giữ span trong client-side buffer và trả success trước khi bulk request thực sự hoàn tất. Với Kafka Ingester cần delivery guarantee, cấu hình:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop
```

OpenSearch dùng cấu trúc tương tự dưới key `opensearch`.

Sync mode chờ Bulk API và truyền lỗi item-level về pipeline. Nếu một document bị từ chối vĩnh viễn vì mapping conflict, `poison_pill_handling: fail` có thể khiến offset không tiến lên và partition bị chặn. Có hai hướng:

- `drop`: loại span bị từ chối vĩnh viễn, ghi log/metric và tiếp tục. Đây là lựa chọn chấp nhận mất các span malformed.
- Dead-letter pipeline: chuyển các span bị từ chối sang sink riêng để kiểm tra hoặc xử lý lại.

Không dùng `drop` mà không có chính sách chấp nhận. Nếu yêu cầu giữ span lỗi, hãy thiết kế dead-letter sink đồng bộ và giám sát số span bị chuyển.

## 11. Dead-letter pipeline cho span bị storage từ chối

Dead-letter pipeline giúp phân biệt lỗi tạm thời với document không thể ghi do mapping/schema. Thay vì drop span lỗi, Jaeger Storage Exporter có thể được khai báo dưới dạng connector để phát lại các span bị từ chối sang một pipeline khác.

Luồng:

```mermaid
flowchart TB
    A["Kafka receiver"] --> B["Jaeger storage exporter connector"]
    B --> C["Primary trace storage"]
    B -->|Rejected spans| D["Dead-letter pipeline"]
    D --> E["Kafka dead-letter topic / file / OTLP sink"]
    C --> F["Jaeger Query"]
```

Các điểm cần chú ý:

- Storage writer chạy sync và trả thông tin span bị từ chối.
- Connector giữ `poison_pill_handling: fail` để nhận diện rejection thay vì drop.
- Dead-letter sink phải xác nhận đồng bộ; không dùng sending queue acknowledge ngay khi enqueue.
- Retry của sink phải được cấu hình; khi sink không nhận dữ liệu, connector không nên báo hoàn tất.
- Nếu sink là Kafka, giới hạn kích thước message phải đủ cho batch span bị từ chối.
- Span trong dead-letter nên có metadata lý do, ví dụ `jaeger.storage.rejection_reason`.

Dead-letter topic là nơi giữ span bị từ chối để điều tra, không phải trace storage chính. Query thông thường không tự tìm kiếm dữ liệu ở dead-letter topic.

## 12. Partition quyết định khả năng song song hóa và batch size

Kafka receiver xử lý tuần tự record trong từng partition, nhưng có thể xử lý các partition khác nhau song song. Vì vậy:

- Một partition chỉ được một consumer trong cùng group xử lý tại một thời điểm.
- Một Ingester có thể sở hữu nhiều partition.
- Nhiều Ingester trong cùng group chia partition cho nhau.
- Số partition giới hạn mức song song của consumer group.
- Với cấu hình wait-for-result, mỗi partition có tối đa một record đang chờ exporter batcher tại một thời điểm.

Điểm cuối cùng ảnh hưởng batch size. Nếu topic chỉ có hai partition, batcher không thể gom số record đang chờ lớn hơn nhiều chỉ bằng cách tăng `queue.batch.max_size`. Muốn tạo storage batch lớn hơn, cần đủ partition và lưu lượng phù hợp.

### Ví dụ chọn partition

Giả sử topic có 12 partition:

- Một Ingester có thể đọc tối đa 12 partition.
- Ba Ingester trong cùng group có thể chia khoảng bốn partition mỗi replica.
- Mười lăm Ingester không thể tạo 15 luồng đọc độc lập từ 12 partition; một số replica sẽ không có partition được gán.

Đây chỉ là minh họa phân bổ; Kafka assignment strategy, consumer group rebalance và số partition thực tế quyết định mapping.

### Thêm partition hay thêm Ingester?

| Thay đổi | Tác động |
|---|---|
| Tăng partition | Tăng mức song song có thể có và số record có thể cùng chờ exporter batcher |
| Tăng Ingester replica | Tăng năng lực xử lý đến giới hạn một replica cho mỗi partition |
| Tăng queue batch max size | Chỉ tăng trần batch; không tạo thêm record đang chờ nếu partition không đủ |
| Tăng fetch size | Tăng lượng dữ liệu broker trả trong một fetch, không trực tiếp tăng số record pipeline gọi exporter cùng lúc |

Không tăng partition tùy tiện. Partition count ảnh hưởng phân bố key, ordering, consumer rebalance và metadata broker. Hãy dự báo throughput, số Ingester, khả năng mở rộng trong tương lai và kích thước batch storage trước khi tạo topic.

## 13. Tuning fetch, batch và storage bulk

Kafka receiver có các tham số fetch như:

- `max_fetch_size`
- `max_partition_fetch_size`
- `min_fetch_size`
- `max_fetch_wait`

Chúng điều khiển lượng byte broker trả về và thời gian chờ tích lũy dữ liệu trong fetch. Chúng không trực tiếp quyết định số record được chuyển vào exporter batcher cùng lúc; receiver vẫn gọi pipeline theo từng record.

Với exporter queue có batcher, các tham số quan trọng gồm:

- `queue_size`: dung lượng queue.
- `num_consumers`: số worker xử lý queue.
- `queue.batch.min_size`: kích thước tối thiểu để gom.
- `queue.batch.max_size`: kích thước batch tối đa.
- `queue.batch.flush_timeout`: thời gian chờ trước khi flush batch.
- `queue.sizer`: cách tính dung lượng queue, ví dụ bytes.

Đối với Elasticsearch/OpenSearch, cần để `queue.batch.max_size` thấp hơn đáng kể `bulk_processing.max_bytes`. Collector tính batch theo kích thước OTLP Protobuf, trong khi storage tính body `_bulk` đã encode và lớn hơn. Nếu hai ngưỡng đặt bằng nhau, một batch có thể bị chia thành nhiều bulk request. Cả hai cũng phải nằm dưới giới hạn `http.max_content_length` của backend.

### Lưu ý khi scale Ingester

Thêm Ingester replica làm tăng số worker xử lý partition, nhưng không tự làm batch lớn hơn. Vì các replica chia cùng partition, mỗi replica sở hữu ít partition hơn và batcher có ít record đồng thời hơn. Nếu mục tiêu là tăng batch size cho storage, cần đánh giá partition count cùng số replica thay vì chỉ tăng queue batch max.

## 14. Kafka retention khác trace retention

Kafka giữ record trong topic theo retention policy của broker/topic. Trace storage giữ span theo TTL, index lifecycle hoặc chính sách cleanup của backend. Hai thời gian này phục vụ mục đích khác nhau.

| Loại retention | Dữ liệu giữ | Rủi ro nếu quá ngắn |
|---|---|---|
| Kafka topic retention | Record chưa hoặc đã được consumer đọc, theo chính sách log retention | Ingester lag lâu có thể khiến record hết hạn trước khi được ghi vào trace storage |
| Trace storage retention | Span đã được Ingester ghi vào backend | Trace cũ không còn tìm thấy trong Jaeger UI |
| Dead-letter retention | Span bị storage từ chối | Mất cơ hội điều tra/sửa dữ liệu lỗi nếu xóa quá sớm |

Kafka retention phải đủ dài để chịu outage và backlog dự kiến. Ví dụ nếu storage có thể unavailable trong vài giờ và Ingester cần thêm thời gian để xử lý backlog, retention cần lớn hơn tổng thời gian outage + recovery + catch-up, kèm biên an toàn.

Không đặt retention chỉ theo thời gian người dùng muốn xem trace. Kafka là buffer; trace retention thuộc backend Jaeger. Nếu Kafka giữ bảy ngày nhưng trace storage chỉ giữ hai ngày, record được ingest sau nhiều ngày có thể ghi thành công rồi nhanh chóng bị cleanup khỏi Query.

### Consumer lag và nguy cơ hết retention

Consumer lag là khoảng cách giữa vị trí producer đã ghi và offset consumer group đã xử lý/commit. Khi lag tăng:

- Ingester chưa ghi hết trace vào storage.
- Kafka disk usage tăng.
- Thời gian từ ingest đến khi trace xuất hiện trong UI tăng.
- Record có nguy cơ hết retention trước khi consumer bắt kịp.

Cần theo dõi lag theo partition, không chỉ tổng lag. Một partition bị kẹt vì poison pill có thể dừng offset trong khi các partition khác vẫn tiếp tục. Tổng throughput có thể trông bình thường nhưng một phần trace vẫn bị tồn đọng.

## 15. Theo dõi và chẩn đoán pipeline

Cần giám sát cả broker, Collector, Ingester và storage.

### Kafka broker

Theo dõi:

- Consumer group lag theo topic/partition.
- Under-replicated partitions.
- Offline partitions.
- Disk usage và retention cleanup.
- Produce/Fetch request latency.
- Request errors, throttling và quota.
- ISR shrink/expand và broker availability.

### Collector

Theo dõi:

- OTLP accepted/refused spans.
- Kafka exporter send errors và retry.
- Producer request latency.
- Queue size và queue capacity.
- Batch size, message size và compression ratio.
- Healthcheck và restart.

### Ingester

Theo dõi:

- Consumer group lag.
- Partition assignment/rebalance.
- Kafka receiver offset lag metric.
- Storage exporter write errors.
- Retry count và queue saturation.
- Partition pause/stall.
- Dead-letter span count.

Một partition bị pause vì lỗi xử lý có thể ngừng phát metric `otelcol_kafka_receiver_offset_lag` trong một số tình huống; vì vậy cần kiểm tra consumer-group lag trực tiếp trên broker và đọc log Ingester có topic, partition, offset.

### Trace storage và Query

Theo dõi:

- Bulk request latency và item-level rejection.
- Indexing pressure, shard health và storage errors.
- Search latency và refresh delay.
- Jaeger Query errors.
- Số span ghi thành công so với record đã tiêu thụ.

### Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Collector không publish được | Broker unavailable, TLS/ACL sai, topic chưa tồn tại | Kiểm tra broker, topic, producer auth và log Kafka exporter |
| Kafka có record nhưng UI không có trace | Ingester chưa chạy hoặc đọc topic khác | Kiểm tra consumer group, topic, encoding và lag |
| Consumer lag tăng liên tục | Storage chậm hoặc số Ingester/partition không đủ | Kiểm tra write latency, partition assignment và backend capacity |
| Một partition không tiến offset | Poison pill hoặc write lỗi lặp lại | Kiểm tra log topic/partition/offset, retry và dead-letter |
| Offset commit trước khi storage ghi | message marking mặc định hoặc pipeline ack sớm | Bật after, bỏ batch processor, queue wait_for_result |
| Queue đầy và record bị từ chối | Exporter chậm hơn Kafka receiver | Dùng block_on_overflow cho Kafka, tune queue và storage |
| Trace có trong Kafka nhưng hết retention | Consumer lag vượt retention | Tăng retention, phục hồi Ingester và capacity catch-up |
| Trace được ghi nhưng chưa tìm thấy | Backend refresh/index delay | Chờ refresh, kiểm tra index/alias và Query storage |
| Nhiều span lặp | Record được phát lại sau lỗi trước commit | Kiểm tra retry/rebalance và khả năng ghi idempotent |
| Một số service mất trace | Collector route, sampling hoặc record malformed | Kiểm tra trace ID, exporter, consumer offset và storage item errors |

## 16. Bảo mật topic và luồng dữ liệu

Ingester ghi mọi span mà nó đọc được từ topic vào trace storage. Vì vậy, quyền produce vào topic tương đương quyền đưa dữ liệu tùy ý vào trace storage thông qua pipeline.

Nên giới hạn quyền:

- Collector principal chỉ có quyền produce vào span topic cần thiết.
- Ingester principal chỉ có quyền consume topic đó và consumer group tương ứng.
- Không cho ứng dụng hoặc người dùng không tin cậy produce trực tiếp vào topic.
- Post-processing consumer dùng principal riêng và quyền tối thiểu.
- Bật broker authorizer/ACL và xác minh quyền trên từng topic.
- Dùng TLS/mTLS hoặc cơ chế authentication được hỗ trợ.
- Quản lý credential qua Secret hoặc secret provider; không commit vào YAML.

Jaeger v2.23 hỗ trợ Kafka TLS với nhiều cơ chế xác thực như mTLS, Kerberos hoặc plaintext tùy cấu hình. Plaintext chỉ phù hợp mạng được kiểm soát theo chính sách; production nên dùng TLS và ACL.

Kafka receiver dùng consumer group mặc định `otel-collector` nếu không đặt `group_id`. Khi chạy nhiều Ingester deployment hoặc nhiều pipeline, hãy đặt group ID rõ ràng để tránh vô tình chia sẻ consumer group giữa các hệ thống độc lập.

## 17. Triển khai với Kubernetes

Trong Kubernetes, thường triển khai các thành phần riêng:

- Collector Deployment nhận OTLP và publish Kafka.
- Kafka cluster do operator hoặc nền tảng dữ liệu quản lý.
- Ingester Deployment consume topic và ghi storage.
- Query Deployment đọc storage và phục vụ UI/API.
- Storage cluster vận hành độc lập.

Luồng service:

```mermaid
flowchart TB
    subgraph AppNS["Namespace ứng dụng"]
      A["Applications"] --> C["Collector Service"]
    end
    subgraph ObsNS["Namespace observability"]
      C --> K["Kafka cluster"]
      K --> I["Ingester Deployment"]
      I --> S["Trace storage"]
      S --> Q["Query Deployment"]
      Q --> U["Jaeger UI"]
    end
```

### Network policy

Cho phép các kết nối tối thiểu:

- Ứng dụng → Collector OTLP receiver.
- Collector → Kafka broker.
- Ingester → Kafka broker.
- Ingester → trace storage.
- Query → trace storage.
- Prometheus → metrics endpoints của Collector/Ingester/Jaeger nếu cần giám sát.

Không cần mở Kafka cho browser hoặc Jaeger UI. UI chỉ cần Query service; Query đọc storage.

### Scale và rollout

- Scale Collector theo request rate và khả năng produce.
- Scale Ingester theo partition count và storage write capacity.
- Scale Query theo số người dùng và truy vấn đọc.
- Khi nâng cấp Jaeger có thay đổi protocol, tài liệu Jaeger khuyến nghị thứ tự an toàn bắt đầu từ Query, sau đó Ingester nếu có Kafka, rồi Collector.
- Đảm bảo cấu hình topic, encoding, group ID và storage schema tương thích giữa các phiên bản.

Trong rollout Ingester, theo dõi consumer rebalance và partition assignment. Restart đồng loạt mọi Ingester có thể tạo khoảng dừng xử lý; Kafka vẫn giữ record trong retention, nhưng lag sẽ tăng và cần thời gian catch-up sau rollout.

## 18. Post-processing data pipeline

Kafka còn hữu ích khi cần xử lý trace trước hoặc song song với Jaeger storage. Có thể thêm consumer riêng để:

- Chuẩn hóa attributes.
- Phân loại hoặc lọc dữ liệu theo chính sách.
- Chuyển dữ liệu sang data lake.
- Tính chỉ số nghiệp vụ.
- Tạo bản sao phục vụ analytics.
- Chuyển đổi định dạng telemetry.

Tuy nhiên, nhiều consumer group đọc cùng topic sẽ có offset và tiến độ riêng. Post-processing pipeline không tự động đồng bộ với Jaeger Ingester. Nếu một consumer chậm hoặc lỗi, nó không nhất thiết làm Ingester dừng; ngược lại, nếu dùng chung consumer group, các consumer sẽ chia partition và có thể khiến một số record không đến đúng pipeline mong muốn.

Mỗi luồng xử lý cần topic/group ID riêng, retention đủ dài và quyền broker riêng. Nếu post-processing cần sửa đổi trace trước khi Jaeger lưu, hãy xác định rõ pipeline nào là đường ghi chính và tránh để cả consumer trực tiếp lẫn consumer đã xử lý cùng ghi vào storage gây duplicate.

## 19. Bài thực hành: dựng Collector → Kafka → Ingester → Query

Mục tiêu: gửi một trace qua Kafka và xác minh nó xuất hiện trong Jaeger sau khi Ingester ghi storage.

### Bước 1 — Chuẩn bị Kafka

Tạo topic `jaeger-spans` với partition count phù hợp lab, replication factor và retention rõ ràng. Trong môi trường một broker, replication factor phải phù hợp số broker thực tế; không sao chép cấu hình production vào lab một node.

Xác nhận topic tồn tại và Collector principal có quyền produce, Ingester principal có quyền consume.

### Bước 2 — Chạy trace storage và Query

Khởi tạo một backend được Jaeger hỗ trợ, ví dụ Elasticsearch hoặc OpenSearch. Cấu hình Jaeger Query tham chiếu đúng key storage. Xác nhận UI hoạt động và có thể truy vấn trace test trực tiếp khi có dữ liệu.

### Bước 3 — Cấu hình Collector

Cấu hình OTLP receiver và Kafka exporter với topic `jaeger-spans`, encoding `otlp_proto`. Khởi động Collector và kiểm tra health/log.

### Bước 4 — Cấu hình Ingester

Cấu hình Kafka receiver đọc đúng topic và encoding. Cấu hình Jaeger storage exporter ghi đúng backend mà Query sử dụng. Dùng cùng consumer group cho các replica của một Ingester deployment.

### Bước 5 — Gửi trace có Trace ID biết trước

Dùng ứng dụng demo hoặc OTLP generator tạo trace với service name riêng, ví dụ `kafka-buffer-lab`. Lưu Trace ID và thời điểm gửi UTC.

### Bước 6 — Xác nhận record trong Kafka

Dùng Kafka consumer/group tooling để xác nhận topic có record và producer không có lỗi. Không đưa dữ liệu trace nhạy cảm ra terminal hoặc log công khai.

### Bước 7 — Xác nhận Ingester tiêu thụ

Kiểm tra consumer group, partition assignment, committed offset và lag. Đợi Ingester ghi storage thành công.

### Bước 8 — Tìm Trace ID trong Jaeger UI

Mở Search, chọn service `kafka-buffer-lab` hoặc tìm trực tiếp Trace ID. Nếu chưa thấy, phân biệt record chưa được tiêu thụ, storage write chưa thành công và search visibility delay.

### Bước 9 — Thử backend outage trong lab

Tạm thời làm storage unavailable trong môi trường thử nghiệm. Quan sát consumer lag tăng, retry và offset. Khi backend phục hồi, xác nhận Ingester tiếp tục và trace xuất hiện.

### Bước 10 — Thử lỗi document vĩnh viễn

Tạo một fixture có kiểu attribute không tương thích mapping trong lab. Quan sát poison-pill handling hoặc dead-letter. Xác nhận partition không bị dừng vô hạn và span lỗi được xử lý theo chính sách.

Kết quả mong đợi: bạn chứng minh được Kafka chỉ là buffer; trace chỉ tìm kiếm được sau khi Ingester ghi vào storage mà Query sử dụng.

## 20. Checklist production

- [ ] Collector và Ingester dùng đúng topic và encoding.
- [ ] Topic được tạo trước hoặc auto-create được kiểm soát.
- [ ] Partition count phù hợp throughput và số Ingester.
- [ ] Replication factor và `min.insync.replicas` phù hợp yêu cầu durability.
- [ ] Producer acknowledgement và retry được cấu hình có chủ đích.
- [ ] Kafka retention dài hơn outage và catch-up window dự kiến.
- [ ] Consumer group ID được đặt rõ ràng.
- [ ] Ingester có đủ replica nhưng không vượt số partition hữu ích.
- [ ] Storage backend của Ingester trùng với backend Query đọc.
- [ ] At-least-once path bật `message_marking.after: true`.
- [ ] `on_error: false` để record lỗi không bị skip ngoài ý muốn.
- [ ] Không dùng batch processor trong pipeline yêu cầu acknowledgement sau storage write.
- [ ] Exporter queue bật `wait_for_result: true` và `block_on_overflow: true`.
- [ ] Retry được cấu hình để không bỏ batch ngoài ý muốn.
- [ ] Elasticsearch/OpenSearch dùng `write_mode: sync` nếu cần storage error propagation.
- [ ] Poison pill có chính sách drop hoặc dead-letter được phê duyệt.
- [ ] Theo dõi consumer lag theo partition và broker disk usage.
- [ ] Có cảnh báo khi partition dừng hoặc lag tiến gần retention.
- [ ] ACL giới hạn producer/consumer theo principal.
- [ ] TLS và secret management được cấu hình.
- [ ] Có bài kiểm tra end-to-end từ OTLP đến Trace ID trong UI.
- [ ] Có quy trình phục hồi offset, chạy lại hoặc xử lý dead-letter.

## Kết luận

Kafka trong Jaeger v2 là persistent buffer nằm giữa Collector và trace storage. Collector publish span vào topic; Ingester consume record và ghi vào backend; Jaeger Query chỉ đọc backend đó để phục vụ tìm kiếm. Kafka giúp hấp thụ burst, tách ingest khỏi storage và hỗ trợ post-processing, nhưng không thay thế trace database. Để có at-least-once delivery, cần commit offset sau khi pipeline xử lý thành công, chờ storage write qua exporter queue, retry lỗi và cấu hình storage trả lỗi trung thực. Partition count, retention, consumer lag, poison pill và ACL là các yếu tố quyết định độ tin cậy của toàn bộ pipeline.

## Tài liệu tham khảo

- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Architecture and Roles](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Jaeger v2.23 — Kafka Collector Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-collector.yaml)
- [Jaeger v2.23 — Kafka Ingester Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester.yaml)
- [OpenTelemetry Collector Contrib — Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector Contrib — Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
