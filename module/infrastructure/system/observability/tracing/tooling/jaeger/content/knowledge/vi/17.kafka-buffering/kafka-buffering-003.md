# Chọn định dạng dữ liệu và bảo đảm bên ghi, bên đọc tương thích

Kafka thường được đặt giữa tầng nhận trace và tầng xử lý/lưu trữ để hấp thụ burst, tách vòng đời của producer khỏi consumer và cho phép phát lại dữ liệu trong giới hạn retention. Tuy nhiên, Kafka chỉ lưu các byte trong record; broker không tự hiểu span, trace ID hay định dạng OTLP. Producer và consumer phải thống nhất cách mã hóa payload, topic, cách đóng gói message và các quy tắc metadata. Nếu bên ghi gửi OTLP Protobuf nhưng bên đọc giải mã như Jaeger Protobuf hoặc JSON tùy biến, consumer sẽ báo lỗi decode hoặc tạo ra dữ liệu không đúng.

Với Jaeger v2, lựa chọn thường phù hợp là dùng OpenTelemetry Protocol (OTLP) làm hợp đồng dữ liệu xuyên suốt: ứng dụng hoặc Collector xuất OTLP vào Kafka, một Collector/Jaeger v2 pipeline khác đọc cùng encoding rồi chuyển span tới storage. Các encoding khác chỉ nên dùng khi cả hai component thực sự hỗ trợ cùng định dạng và schema. Cần kiểm thử bằng payload thật trước khi chuyển traffic production.

## 1. Kafka không áp đặt schema cho payload

Một Kafka record có key, value, headers và timestamp. Broker lưu và phân phối record theo topic/partition; nó không tự xác thực rằng value chứa OTLP, Jaeger hay một cấu trúc JSON cụ thể.

~~~text
Producer
  |
  | serialize span/trace thành bytes
  v
Kafka record
  +-- topic
  +-- partition
  +-- key
  +-- value (payload bytes)
  +-- headers
  +-- timestamp
  |
  v
Consumer
  |
  | deserialize theo encoding đã cấu hình
  v
OTel traces data
  |
  v
Jaeger v2 pipeline / storage exporter
~~~

Broker có thể nhận record có value bất kỳ, miễn thỏa giới hạn kích thước và giao thức. Vì vậy, việc producer ghi thành công không chứng minh consumer có thể giải mã. Tương thích là trách nhiệm của hợp đồng giữa producer, topic và consumer.

Hợp đồng tối thiểu cần xác định:

- Định dạng payload và phiên bản schema.
- Cấu trúc message: một request telemetry, một batch hay một span/record.
- Topic và quy tắc routing.
- Key/partitioning và yêu cầu ordering.
- Headers cần thiết và semantics của chúng.
- Compression, giới hạn message size và batch behavior.
- Quy tắc schema evolution và thời gian hỗ trợ phiên bản cũ.

## 2. Các định dạng thường gặp

Trong hệ sinh thái OpenTelemetry Collector, Kafka exporter/receiver có thể hỗ trợ một số encoding tùy distribution và phiên bản component. Những lựa chọn thường gặp gồm OTLP Protobuf, OTLP JSON, Jaeger Protobuf, Zipkin Protobuf hoặc raw payload. Không phải mọi bản Jaeger v2 hay Collector đều đóng gói tất cả lựa chọn này; kiểm tra danh sách component và encoding được hỗ trợ trong đúng image.

| Encoding | Nội dung | Khi cân nhắc |
|---|---|---|
| otlp_proto | OTLP traces được serialize theo Protocol Buffers | Lựa chọn tự nhiên cho pipeline OpenTelemetry và Jaeger v2 |
| otlp_json | Biểu diễn OTLP theo quy tắc JSON mapping của Protobuf | Khi cần quan sát payload hoặc tích hợp yêu cầu JSON, nếu hai component hỗ trợ |
| jaeger_proto | Mô hình dữ liệu Jaeger được serialize bằng Protobuf | Khi tích hợp hệ thống cũ hoặc component Jaeger-specific hỗ trợ đúng encoding |
| zipkin_proto | Dữ liệu theo mô hình Zipkin Protobuf | Khi pipeline nguồn và đích cùng hỗ trợ Zipkin format |
| raw | Byte payload không được component diễn giải thành telemetry chuẩn | Chỉ phù hợp với hợp đồng riêng có codec tương ứng ở consumer |

Tên encoding, khả năng hỗ trợ và chi tiết payload thay đổi theo release. Không chọn jaeger_proto chỉ vì đích cuối là Jaeger: Jaeger v2 nhận OTLP trực tiếp, và một pipeline OTLP-native thường ít chuyển đổi mô hình hơn. Nếu phải dùng định dạng khác, xác nhận đầy đủ mapping của resource, span, status, events, links và attributes.

### OTLP Protobuf

OTLP Protobuf là định dạng nhị phân dựa trên schema OpenTelemetry. Nó giữ mô hình ResourceSpans, ScopeSpans và Span, gồm trace ID, span ID, parent span ID, timestamps, attributes, events, links, status và resource metadata.

Ưu điểm:

- Phù hợp với pipeline OpenTelemetry end-to-end.
- Payload nhị phân gọn hơn JSON trong nhiều workload.
- Schema có số field và kiểu dữ liệu rõ ràng.
- Hỗ trợ dữ liệu telemetry chuẩn mà Jaeger v2 có thể tiếp nhận qua OTLP.

Hạn chế:

- Khó đọc trực tiếp bằng công cụ xem Kafka message thông thường.
- Cần consumer dùng đúng Protobuf message/schema.
- Việc tương thích vẫn phụ thuộc phiên bản schema và cách component đóng gói request vào record.

### OTLP JSON

OTLP JSON dùng quy tắc JSON mapping của Protobuf, không phải một JSON tùy ý do ứng dụng tự định nghĩa. Một số trường bytes, enum và số nguyên 64-bit có quy tắc biểu diễn riêng. Consumer phải giải mã đúng OTLP JSON mapping; parse được JSON không đồng nghĩa parse được OTLP.

JSON dễ kiểm tra trong môi trường phát triển nhưng payload thường lớn hơn Protobuf và dễ bị biến đổi bởi middleware JSON không hiểu schema. Không tự đổi tên field, chuyển kiểu timestamp hoặc bỏ field lạ khi đưa message qua một dịch vụ trung gian.

### Jaeger và Zipkin encoding

Các định dạng Jaeger hoặc Zipkin có mô hình dữ liệu và semantics riêng. Khi chuyển từ OTLP sang định dạng khác, một số thông tin có thể được ánh xạ, chuyển đổi hoặc không biểu diễn giống hệt. Cần kiểm tra:

- Resource attributes có được chuyển thành process/service metadata đúng cách không.
- Span kind và status có giữ nguyên semantics không.
- Events, links và attributes có được giữ không.
- Timestamp và duration có giữ độ chính xác không.
- Trace ID, span ID và parent relationship có được bảo toàn không.

Nếu không có yêu cầu tương thích với hệ thống cũ, ưu tiên giữ OTLP xuyên suốt để giảm số bước chuyển đổi.

## 3. Producer và consumer phải thống nhất encoding

Ví dụ minh họa cấu hình Kafka exporter ghi OTLP Protobuf:

~~~yaml
exporters:
  kafka:
    brokers:
      - kafka-0.kafka.svc.cluster.local:9092
      - kafka-1.kafka.svc.cluster.local:9092
      - kafka-2.kafka.svc.cluster.local:9092
    topic: otlp-traces
    encoding: otlp_proto
    producer:
      max_message_bytes: 1000000
~~~

Ví dụ receiver đọc cùng topic và cùng encoding:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka-0.kafka.svc.cluster.local:9092
      - kafka-1.kafka.svc.cluster.local:9092
      - kafka-2.kafka.svc.cluster.local:9092
    topic: otlp-traces
    group_id: jaeger-v2-ingesters
    encoding: otlp_proto
~~~

Đây là cấu hình khung để minh họa hợp đồng. Tên trường và schema của Kafka exporter/receiver phải được kiểm tra theo phiên bản OpenTelemetry Collector component được đóng gói. Cấu hình production còn cần TLS/SASL, xác thực, timeout, retry, queue, compression, consumer offset behavior và các giới hạn message/batch phù hợp. Cả hai phía cần dùng đúng broker, topic, encoding và mô hình record.

Nếu exporter gửi otlp_proto mà receiver khai báo jaeger_proto, consumer sẽ giải mã byte theo schema sai. Lỗi có thể xuất hiện ngay ở bước decode, hoặc tệ hơn là payload được parse một phần nhưng trường dữ liệu sai nghĩa. Đừng cố khắc phục bằng cách tăng retry; sửa encoding contract trước.

## 4. Xác định topic và cấu trúc message

Topic là kênh lưu record, còn encoding mô tả cách hiểu value. Một topic có thể chứa nhiều schema nếu producer ghi lẫn định dạng, nhưng đó thường là thiết kế khó vận hành vì consumer phải phân biệt schema trước khi decode.

Nên dùng một topic riêng cho mỗi hợp đồng telemetry chính, ví dụ:

| Topic | Contract | Consumer |
|---|---|---|
| otlp-traces | OTLP Protobuf traces | Jaeger v2 / OTel Collector |
| otlp-metrics | OTLP Protobuf metrics | Metrics pipeline |
| otlp-logs | OTLP Protobuf logs | Logs pipeline |

Không dùng một topic chung chứa traces, metrics, logs với payload khác loại nếu consumer không có cơ chế phân loại rõ ràng. Với OTLP, các tín hiệu có schema khác nhau; receiver phải biết loại dữ liệu để chọn đúng decoder.

Xác định message boundary. Một record có thể chứa một OTLP ExportTraceServiceRequest hoặc một batch đã được exporter gom theo cách triển khai. Không giả định một Kafka record tương ứng một span. Điều này ảnh hưởng message size, throughput, retry và cách debug.

## 5. Key, partition và trace affinity

Kafka chỉ bảo đảm thứ tự trong một partition. Nếu các span của cùng trace bị ghi vào nhiều partition, consumer có thể xử lý chúng ở những thời điểm hoặc replica khác nhau. Điều này đặc biệt quan trọng nếu consumer phía sau dùng tail sampling, vì tail sampler cần nhận các span cùng trace tại cùng một instance xử lý.

Với trace pipeline, có thể cấu hình exporter phân vùng theo trace ID nếu phiên bản Kafka exporter hỗ trợ tùy chọn tương ứng. Khi đó, key được tạo từ trace ID và các span của cùng trace có thể đi về cùng partition. Cần xác nhận semantics của component, cách xử lý batch nhiều trace và khả năng giữ affinity khi số partition thay đổi.

~~~text
Trace T1: spans A, B, C  ---- key(T1) ----> Partition 0
Trace T2: spans D, E     ---- key(T2) ----> Partition 1
Trace T3: spans F, G, H  ---- key(T3) ----> Partition 2

Consumer group:
Partition 0 -> Consumer 0
Partition 1 -> Consumer 1
Partition 2 -> Consumer 2
~~~

Sơ đồ là minh họa. Một partition được gán cho một consumer trong cùng consumer group tại một thời điểm; các consumer khác trong group không cùng đọc partition đó. Các group khác nhau có thể đọc độc lập cùng topic.

Nếu tail sampling là bước downstream:

- Dùng partition key theo trace ID khi exporter hỗ trợ.
- Giữ cùng topic và partitioning rule ở tất cả producer ghi vào topic.
- Tránh thay partition count trong lúc có trace đang được gửi mà chưa đánh giá tác động tới key mapping.
- Đảm bảo consumer group phân phối partition tới các sampler replica theo thiết kế.
- Không đặt một load balancer ngẫu nhiên sau Kafka làm phân tán span của cùng trace sang nhiều sampler.

Trace affinity ở Kafka partition không tự bảo đảm affinity xuyên mọi tầng. Nếu một consumer đọc partition rồi gửi span qua load balancer round-robin tới sampler khác nhau, trace vẫn có thể bị chia. Kiểm tra toàn bộ đường đi từ producer tới tail-sampling processor.

## 6. Headers và trace context không thay thế payload

Kafka record headers là metadata key/value gắn với record. Chúng có thể dùng cho thông tin routing, content type hoặc metadata phục vụ middleware nếu producer/consumer có quy ước chung. Tuy nhiên, headers không thay thế OTLP payload và không tự biến một record thành trace hợp lệ.

Cần phân biệt:

- **Trace context của span:** trace ID, span ID, parent span ID và các trường liên quan nằm trong OTLP span data.
- **Context propagation qua message:** W3C traceparent/tracestate hoặc propagator khác có thể được truyền qua Kafka message headers để consumer tạo span tiếp nối đúng trace.
- **Kafka record headers:** vùng metadata của record, cần producer/consumer thống nhất tên và cách mã hóa.
- **Encoding payload:** cách decode bytes trong value thành OTLP/Jaeger/Zipkin data.

Một message có header traceparent hợp lệ vẫn không thể decode nếu value chứa Protobuf nhưng consumer dùng JSON decoder. Ngược lại, OTLP payload có trace ID đầy đủ không tự bảo đảm consumer instrumentation tạo đúng quan hệ producer/consumer nếu context propagation qua message bị mất.

## 7. Schema evolution và tương thích phiên bản

Producer và consumer có thể được nâng cấp ở các thời điểm khác nhau. Kafka giữ record trong retention, vì vậy consumer mới có thể đọc message được tạo bởi producer cũ, hoặc consumer cũ có thể gặp message mới sau rollout. Cần có chính sách schema evolution.

Với Protobuf, các nguyên tắc tương thích thường gồm:

- Thêm field mới với field number mới thường tương thích với reader cũ nếu field là optional/không bắt buộc theo semantics.
- Không đổi kiểu dữ liệu của field đang dùng.
- Không tái sử dụng field number đã xóa; đánh dấu reserved trong schema do tổ chức quản lý.
- Không đổi ý nghĩa của field mà vẫn giữ cùng field number.
- Reader cũ có thể bỏ qua field chưa biết; khi deserialize rồi serialize lại, field unknown có thể không được giữ tùy runtime và cách component xử lý.

Với JSON mapping, thay đổi tên field, kiểu số, enum hoặc cấu trúc nested có thể phá consumer dù JSON parser vẫn thành công. Không thêm lớp transform tùy tiện làm mất field mà Jaeger cần.

Nếu dùng Schema Registry hoặc envelope riêng, cần xác định rõ framing, schema ID và codec. Kafka exporter/receiver cấu hình OTLP Protobuf không mặc nhiên có nghĩa nó tự thêm Confluent wire-format header hoặc tự tra Schema Registry. Chỉ bật registry khi producer và consumer component thực sự hỗ trợ cùng integration hoặc có serializer/deserializer tương ứng.

## 8. Rolling upgrade producer và consumer

Một rollout an toàn cần tránh tình trạng hai phiên bản không hiểu payload của nhau:

1. Xác định schema/encoding hiện tại và phiên bản producer/consumer đang chạy.
2. Xác nhận phiên bản mới đọc được dữ liệu do producer cũ tạo.
3. Kiểm thử consumer mới với record cũ còn trong Kafka retention.
4. Nếu producer mới thêm field hoặc thay đổi encoding, kiểm thử consumer hiện tại trước khi phát hành.
5. Triển khai consumer hỗ trợ cả dữ liệu cũ và mới nếu có giai đoạn chuyển tiếp.
6. Chuyển producer sang encoding/topic mới theo kế hoạch.
7. Theo dõi decode errors, consumer lag và số span được export.
8. Chỉ ngừng đọc topic/encoding cũ sau khi backlog đã xử lý và retention cũ hết hạn theo kế hoạch.

Nếu phải đổi encoding, cách đơn giản và dễ kiểm soát thường là tạo topic mới, ví dụ otlp-traces-v2, thay vì ghi lẫn hai format trong cùng topic. Consumer mới có thể chạy song song để xác minh dữ liệu trước khi chuyển producer. Cần tính chi phí lưu trữ và khả năng duplicate khi dual-write.

## 9. Compression, batch và giới hạn kích thước

OTLP Protobuf thường nén tốt, nhưng một batch trace lớn vẫn có thể vượt giới hạn message của producer, broker hoặc consumer. Giới hạn cần thống nhất:

- Producer max message bytes.
- Broker/topic message size.
- Consumer fetch/message size.
- Collector receiver/exporter batch size.
- Compression codec mà Kafka client/broker hỗ trợ.

Nếu producer được phép gửi message lớn hơn consumer có thể fetch, record có thể nằm trong partition nhưng consumer không đọc được. Nếu broker giới hạn thấp hơn producer, produce request bị từ chối. Tăng giới hạn đồng loạt không phải lúc nào cũng đúng: message lớn làm tăng memory pressure và độ trễ khi retry.

Compression như gzip, snappy, lz4 hoặc zstd phụ thuộc Kafka client/broker và cấu hình component. Producer và broker phải hỗ trợ codec đã chọn; consumer thường nhận dữ liệu sau khi broker/client giải nén. Kiểm tra compression thực tế, CPU và throughput bằng workload đại diện.

Batch quá nhỏ tăng số request và overhead broker; batch quá lớn tăng latency, memory và rủi ro vượt message limit. Điều chỉnh batch timeout, queue và compression cùng nhau, sau đó đo p95/p99 ingest delay.

## 10. Reliability: acknowledgements, replication và consumer offset

Định dạng đúng chỉ bảo đảm đọc được payload; nó không bảo đảm record không bị mất. Độ bền phụ thuộc replication factor, producer acknowledgement, min.insync.replicas, ISR, retry, idempotence và chính sách commit offset của consumer.

Các điểm cần thống nhất:

- Topic replication factor phù hợp số broker và yêu cầu chịu lỗi.
- min.insync.replicas không mâu thuẫn với producer acknowledgement policy.
- Producer retry có giới hạn và xử lý lỗi xác định.
- Idempotent producer nếu cần giảm duplicate do retry và component/client hỗ trợ.
- Consumer chỉ commit offset sau khi dữ liệu đã được xử lý theo semantics mong muốn.
- Retry hoặc replay có thể tạo duplicate nếu sink không idempotent.

Không giả định exactly-once chỉ vì bật idempotent producer. Kafka-to-storage pipeline còn có bước xử lý và ghi Jaeger backend; transaction semantics không tự lan sang storage exporter. Hãy thiết kế chấp nhận at-least-once khi phù hợp, đồng thời theo dõi duplicate và có khả năng replay có kiểm soát.

## 11. Topic retention và khả năng phát lại

Kafka retention quyết định record có thể được đọc lại trong bao lâu. Với trace buffering, retention cần đủ dài để xử lý sự cố consumer hoặc storage outage, nhưng cũng phải tính dung lượng.

Ước lượng sơ bộ:

\[
\text{Storage} \approx
\text{ingest bytes/sec} \times
\text{retention seconds}
\]

Sau đó tính replication factor, compression, segment overhead và khoảng trống dự phòng. Đo kích thước record sau compression trên dữ liệu thật.

Retention theo thời gian và retention theo dung lượng có thể tác động khác nhau. Nếu consumer lag kéo dài hơn retention, record cũ có thể bị xóa trước khi consumer xử lý. Cần cảnh báo consumer lag theo thời gian còn lại trước khi mất dữ liệu, không chỉ theo số record.

Nếu dùng compaction policy thay vì delete retention, semantics thay đổi: Kafka giữ record cuối theo key chứ không giữ mọi event. Không dùng compacted topic cho trace stream nếu chưa có thiết kế key và semantics phù hợp; trace span là event cần được giữ riêng, không phải trạng thái cập nhật mới nhất của một entity.

## 12. Cấu hình Jaeger v2 đọc từ Kafka

Một pipeline Jaeger v2/Collector có thể dùng Kafka receiver để nhận OTLP Protobuf rồi export sang Jaeger storage. Ví dụ khung:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka-0.kafka.svc.cluster.local:9092
      - kafka-1.kafka.svc.cluster.local:9092
      - kafka-2.kafka.svc.cluster.local:9092
    topic: otlp-traces
    group_id: jaeger-v2-ingesters
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512
  batch:
    send_batch_size: 1024
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [kafka]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Đây là ví dụ minh họa đường đi, cần bổ sung storage extension primary và query extension theo backend Jaeger v2 thực tế. Kafka receiver phải có trong image/build. Xác nhận chính xác schema của receiver, offset handling, authentication và TLS theo phiên bản component. Topic, group ID và encoding phải khớp producer.

Mỗi consumer group có offset riêng. Nếu chạy nhiều replica cùng group_id, Kafka phân phối partition giữa chúng. Nếu chạy một consumer group khác, group đó nhận bản đọc độc lập từ topic và có thể phục vụ pipeline khác. Không dùng chung group ID giữa hai hệ thống cần nhận toàn bộ dữ liệu độc lập, vì chúng sẽ chia partition với nhau thay vì mỗi hệ thống nhận một bản.

## 13. Kiểm thử hợp đồng writer-reader

Trước khi phát hành, tạo bộ dữ liệu mẫu có:

- Một trace đơn giản gồm root và child span.
- Một trace nhiều service có CLIENT/SERVER span.
- Span có status ERROR.
- Span có attributes, events và links.
- Resource attributes như service.name, service.version và deployment environment.
- Timestamp có độ chính xác cao.
- Một trace có nhiều span để kiểm tra batching và partitioning.

Kiểm thử theo ma trận:

| Kiểm thử | Producer | Consumer | Kết quả mong đợi |
|---|---|---|---|
| Encoding chuẩn | OTLP Protobuf | OTLP Protobuf | Decode thành công, giữ span fields |
| Encoding không khớp | OTLP Protobuf | Jaeger/JSON decoder | Bị từ chối rõ ràng; không silently corrupt |
| Schema cũ | Producer version cũ | Consumer mới | Đọc được dữ liệu còn trong retention |
| Schema mới | Producer mới | Consumer hiện tại | Tương thích hoặc lỗi được phát hiện trước rollout |
| Batch lớn | OTLP Protobuf batch nhiều span | Consumer cùng encoding | Đọc được trong giới hạn message |
| Trace affinity | Key theo trace ID nếu hỗ trợ | Nhiều consumer | Span cùng trace vào cùng partition |
| Replay | Đọc lại offset cũ | Jaeger storage | Hành vi duplicate được hiểu và kiểm soát |
| Record lỗi | Payload hỏng hoặc encoding sai | Consumer | Error được ghi nhận và có chính sách xử lý |

Sau khi consumer ghi vào Jaeger, mở trace ID và so sánh:

- Số span.
- Trace ID, span ID và parent span ID.
- service.name và resource attributes.
- Span kind, status, events, links.
- Start/end timestamp và duration.

Chỉ kiểm tra consumer không báo lỗi là chưa đủ. Một số transform có thể làm mất attribute hoặc đổi semantics mà không làm decode thất bại.

## 14. Dead-letter topic và xử lý poison message

Một record không giải mã được có thể làm consumer lặp lại cùng lỗi. Tùy receiver, lỗi có thể được trả về và offset không được commit; partition đó có thể bị kẹt hoặc tiến trình liên tục retry. Cần có chính sách xử lý record độc hại (poison message).

Các lựa chọn:

- Dừng consumer và giữ offset để điều tra, phù hợp khi không được phép bỏ dữ liệu.
- Ghi record lỗi sang dead-letter topic (DLQ) nếu pipeline/component có cơ chế hỗ trợ.
- Dùng một consumer kiểm tra riêng để xác định encoding, schema và nguồn phát.
- Bỏ qua record chỉ khi có chính sách chấp nhận mất dữ liệu, có audit và cảnh báo rõ.

Không giả định Kafka receiver tự động gửi message lỗi sang DLQ. Nếu cần DLQ, xác minh component có hỗ trợ hoặc xây tầng xử lý riêng có thể lưu raw bytes, topic, partition, offset, headers và lỗi decode. Hạn chế quyền truy cập DLQ vì payload trace có thể chứa dữ liệu nhạy cảm.

## 15. Quan sát producer, broker và consumer

Theo dõi ba tầng riêng:

| Tầng | Chỉ số | Câu hỏi |
|---|---|---|
| Producer | Export success/failure, queue size, retry, batch size | Collector có ghi record thành công không? |
| Broker | Bytes in/out, under-replicated partitions, ISR, disk, request latency | Kafka có nhận và giữ dữ liệu ổn định không? |
| Consumer | Lag, records consumed, decode errors, processing latency, commit failures | Jaeger pipeline có đọc và xử lý kịp không? |
| Jaeger storage | Export failures, write latency, query visibility | Span đã được lưu và truy vấn được chưa? |

Consumer lag cần được theo dõi theo partition và quy đổi ra thời gian backlog nếu có thể. Một partition lag lớn có thể chỉ ra hot key, consumer xử lý chậm hoặc partition assignment không cân bằng.

Để tìm một trace bị mất:

1. Lấy trace ID và xác nhận SDK đã export span.
2. Kiểm tra producer queue và export result.
3. Xác nhận record có trong đúng topic/partition và đúng offset.
4. Kiểm tra consumer group có đọc offset đó không.
5. Kiểm tra decode error và encoding cấu hình.
6. Kiểm tra processor/filter sau receiver.
7. Kiểm tra storage exporter và truy vấn Jaeger theo trace ID.

Nếu record vẫn còn trong Kafka nhưng consumer không tiến offset, tập trung vào decode, poison message, auth hoặc lỗi xử lý. Nếu consumer đã đọc và commit nhưng Jaeger không có trace, kiểm tra exporter/storage và semantics commit offset.

## 16. Bảo mật và quyền truy cập

Trace có thể chứa URL, user identifier, exception, SQL attributes hoặc metadata nội bộ. Kafka topic cần được bảo vệ như một kho dữ liệu nhạy cảm.

- Bật TLS giữa producer/consumer và broker.
- Dùng SASL hoặc cơ chế authentication được Kafka cluster hỗ trợ.
- Cấp ACL tối thiểu: producer chỉ write topic cần thiết; consumer chỉ read topic và group của nó.
- Không lưu credentials trong file cấu hình được commit.
- Giới hạn quyền đọc topic và DLQ.
- Mã hóa đĩa và backup theo chính sách dữ liệu.
- Áp dụng redaction trước Kafka nếu broker hoặc consumer không được phép tiếp cận dữ liệu gốc.
- Theo dõi authentication failures và ACL denials.

Nếu nhiều tenant dùng chung Kafka, xác định tenant boundary ở topic, ACL hoặc metadata đã được hệ thống tin cậy gắn. Không tin một header tùy ý do client gửi để cấp quyền truy cập dữ liệu.

## 17. Lỗi tương thích thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Consumer báo decode error | Encoding writer và reader khác nhau | Đồng bộ encoding và kiểm thử payload |
| JSON parser thành công nhưng không có span | JSON không theo OTLP mapping hoặc thiếu envelope | Kiểm tra schema, field names và cấu trúc request |
| Consumer đọc được nhưng thiếu attributes | Transform, mapping hoặc phiên bản cũ bỏ field | So sánh payload trước/sau decode và nâng cấp tương thích |
| Jaeger nhận record nhưng không lưu trace | Processor/filter hoặc storage exporter lỗi | Kiểm tra pipeline sau Kafka receiver |
| Một trace bị chia qua nhiều sampler | Key không dựa trên trace ID hoặc partition topology thay đổi | Kiểm tra partitioning và downstream routing |
| Consumer group không nhận toàn bộ topic | Dùng chung group ID giữa các ứng dụng độc lập | Tạo group ID riêng cho mỗi hệ thống cần bản đọc riêng |
| Consumer lag tăng liên tục | Storage chậm, partition ít hoặc consumer thiếu năng lực | Đo processing latency, tăng capacity có kiểm soát |
| Record lớn bị từ chối | Producer/broker/consumer message limit không đồng nhất | Đồng bộ giới hạn và điều chỉnh batch |
| Consumer kẹt tại một offset | Poison message hoặc decode error lặp lại | Điều tra record và áp dụng DLQ/runbook |
| Sau rollout mất trace cũ | Consumer mới không đọc được encoding/schema cũ | Kiểm thử dữ liệu trong retention trước upgrade |

## 18. Quy trình triển khai

1. Chọn một encoding làm contract chính, ưu tiên OTLP Protobuf nếu toàn pipeline dùng OpenTelemetry.
2. Pin phiên bản exporter, receiver và Jaeger v2 image.
3. Ghi rõ topic, encoding, record envelope, key, headers và partition strategy.
4. Tạo topic với partition count, replication factor và retention phù hợp.
5. Cấu hình TLS/SASL, ACL, producer acknowledgement và consumer group.
6. Kiểm thử payload mẫu qua broker và xác minh trace fields sau decode.
7. Kiểm thử batch lớn, retry, replay và poison message.
8. Nếu tail sampling, xác nhận trace ID affinity từ producer qua partition tới sampler.
9. Triển khai consumer trước hoặc theo thứ tự tương thích đã kiểm thử.
10. Chuyển producer theo rollout có giám sát; theo dõi lag, decode errors và Jaeger storage.
11. Chỉ ngừng topic/encoding cũ sau khi backlog được xử lý và kế hoạch rollback hết hiệu lực.

## 19. Checklist

Trước khi đưa Kafka buffering vào production, xác nhận:

- Producer và consumer dùng cùng encoding và schema contract.
- Định dạng payload được hỗ trợ trong đúng Collector/Jaeger image.
- Topic chỉ chứa loại payload đã xác định hoặc có cơ chế phân loại rõ.
- Message boundary và batch behavior đã được hiểu.
- Key/partitioning đáp ứng yêu cầu ordering và trace affinity.
- Partition count không thay đổi tùy tiện khi đang tail sample.
- Headers được định nghĩa riêng, không nhầm với payload OTLP.
- Schema evolution tương thích giữa producer/consumer trong giai đoạn rollout.
- Message size, compression và batch limits đồng nhất.
- Replication, acknowledgements, retries và offset commit được cấu hình có chủ đích.
- Retention đủ cho thời gian khôi phục consumer.
- DLQ/poison-message behavior được xác định.
- TLS, authentication, ACL và redaction phù hợp.
- Dashboard theo dõi producer, broker, consumer, lag và storage exporter.
- Trace mẫu được kiểm tra đầy đủ sau khi đi qua Kafka và vào Jaeger.

## 20. Kết luận

Kafka chỉ vận chuyển và lưu byte record; producer và consumer phải thống nhất encoding, schema, message boundary, key, headers và phiên bản. Với Jaeger v2, OTLP Protobuf thường là hợp đồng phù hợp cho pipeline OpenTelemetry-native. Những định dạng Jaeger, Zipkin hoặc JSON chỉ nên dùng khi component ở cả hai đầu hỗ trợ và đã kiểm thử mapping.

Định dạng đúng vẫn chưa đủ để bảo đảm trace đầy đủ. Partitioning theo trace ID có thể cần thiết cho tail sampling; schema evolution phải tương thích với record còn trong retention; producer acknowledgement, broker replication, consumer offset và Jaeger storage quyết định độ bền end-to-end. Hãy kiểm thử payload qua toàn tuyến, theo dõi lag/decode errors và xác minh trace ID cùng span fields trong Jaeger trước khi chuyển toàn bộ traffic.
