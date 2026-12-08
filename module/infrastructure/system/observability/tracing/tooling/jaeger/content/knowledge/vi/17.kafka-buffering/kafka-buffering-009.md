# Gom lô, số partition và các giới hạn thông lượng ingester

## Mục tiêu

Trong kiến trúc Jaeger v2 dùng Kafka làm bộ đệm, Collector nhận span từ ứng dụng rồi ghi chúng vào Kafka; Ingester đọc các record từ Kafka và ghi vào storage backend. Kafka tách tốc độ ingest khỏi tốc độ lưu trữ trong một khoảng thời gian, giúp hấp thụ burst và cho phép mở rộng hai vai trò độc lập. Tuy nhiên, Kafka không tự làm storage ghi nhanh hơn. Thông lượng cuối cùng phụ thuộc số partition, số ingester thực sự có partition được gán, cách gom lô, tốc độ ghi của storage và chính sách retry/offset commit.

Bài viết tập trung vào ba yếu tố thường bị nhầm lẫn:

- **Batching:** số span/record được gom thành một lần ghi storage.
- **Partition count:** mức song song tối đa của consumer group và giới hạn số record có thể cùng chờ trong batcher của ingester.
- **Ingester capacity:** khả năng đọc, decode, xử lý và ghi dữ liệu của các replica, bị giới hạn bởi partition assignment và storage backend.

Trong Jaeger v2.23, Kafka là persistent intermediary buffer giữa Collector và storage. Jaeger Collector dùng Kafka exporter; Jaeger Ingester dùng Kafka receiver và Jaeger storage exporter. Cả hai vai trò là các cấu hình khác nhau của Jaeger binary dựa trên OpenTelemetry Collector. Jaeger hỗ trợ Kafka 3.x theo tài liệu phiên bản này.

Sau bài học, bạn có thể:

- Mô tả đường đi Collector → Kafka → Ingester → Storage.
- Phân biệt batch ở Collector với batch trong storage exporter của Ingester.
- Giải thích vì sao số partition giới hạn song song và kích thước batch.
- Ước lượng số ingester hợp lý theo số partition.
- Điều chỉnh batch, queue, fetch và retry theo đúng tác động của từng setting.
- Nhận biết storage là nút thắt thông lượng qua consumer lag và write latency.
- Cấu hình delivery at-least-once và hiểu rủi ro duplicate/poison record.
- Tính toán, đo và cải thiện throughput mà không làm mất trace.

## Kiến trúc Collector – Kafka – Ingester

Khi Collector ghi thẳng vào storage, storage phải chịu cả lưu lượng trung bình lẫn peak. Queue trong bộ nhớ có thể hấp thụ spike ngắn, nhưng nếu tốc độ ingest cao hơn khả năng ghi trong thời gian dài, queue sẽ đầy và dữ liệu có thể bị drop. Kafka thêm một log bền vững ở giữa để hấp thụ chênh lệch tốc độ.

~~~mermaid
flowchart LR
    A[Ứng dụng OpenTelemetry] -->|OTLP| C[Jaeger Collector]
    C -->|Kafka exporter| K[(Kafka topic)]
    K -->|Kafka receiver| I[Jaeger Ingester]
    I -->|Jaeger storage exporter| S[(Trace storage)]
    K -.-> P[Pipeline hậu xử lý tùy chọn]
~~~

Collector và Ingester có trách nhiệm khác nhau:

| Vai trò | Đầu vào | Đầu ra | Công việc chính |
|---|---|---|---|
| Collector | OTLP hoặc giao thức ingest được cấu hình | Kafka topic | Nhận, xử lý sơ bộ và publish record |
| Kafka | Record từ Collector | Record cho consumer group | Lưu log theo partition và giữ record theo retention |
| Ingester | Kafka topic | Trace storage | Đọc record, decode và ghi span vào storage |
| Query | Trace storage | Jaeger UI/API | Tìm và hiển thị trace đã lưu |

Kafka cũng cho phép một consumer group khác đọc cùng topic để xây dựng pipeline hậu xử lý. Mỗi consumer group có offset riêng; một group khác không làm giảm record mà ingester group được nhận, nhưng vẫn dùng chung tài nguyên broker.

Kafka là bộ đệm bền vững giữa Collector và storage, không phải storage truy vấn của Jaeger. Người dùng vẫn tìm trace qua Jaeger Query và backend storage. Nếu Ingester dừng, record có thể tiếp tục tích lũy trong Kafka cho tới khi retention hoặc dung lượng broker bị chạm.

## Topic, partition và consumer group

### Partition là đơn vị lưu trữ và song song

Kafka topic được chia thành các partition. Mỗi partition là một log có thứ tự riêng, record có offset tăng dần. Kafka bảo đảm thứ tự trong từng partition; không có một thứ tự toàn cục giữa nhiều partition.

Partition vừa phân phối dữ liệu lên broker vừa là đơn vị song song cho consumer group. Trong cùng một consumer group, mỗi partition tại một thời điểm được gán cho tối đa một consumer instance. Một consumer có thể sở hữu nhiều partition, nhưng hai consumer cùng group không đồng thời xử lý cùng một partition.

Ví dụ topic có 6 partition:

~~~text
Topic jaeger-spans

P0 ──> Ingester A
P1 ──> Ingester A
P2 ──> Ingester B
P3 ──> Ingester B
P4 ──> Ingester C
P5 ──> Ingester C
~~~

Với 6 partition, một consumer group có thể phân phối tối đa 6 luồng partition độc lập. Nếu chạy 10 ingester replica, ít nhất 4 replica không có partition để đọc. Tăng replica vượt số partition không tạo thêm song song ở Kafka receiver.

### Số partition giới hạn số ingester hoạt động

Số consumer hoạt động tối đa trong một group bị giới hạn bởi số partition được subscribe và có thể gán. Có thể bắt đầu bằng một replica mỗi vài partition, sau đó tăng dần theo CPU, network và storage throughput. Không cần mặc định một replica cho mỗi partition nếu một replica đủ sức xử lý nhiều partition.

| Số partition | Số ingester replica | Hệ quả thường gặp |
|---:|---:|---|
| 3 | 1 | Một ingester đọc cả 3 partition |
| 3 | 3 | Có thể có 3 ingester hoạt động, mỗi replica một partition |
| 3 | 6 | Tối đa 3 replica có partition; số còn lại idle |
| 12 | 3 | Mỗi replica có thể sở hữu nhiều partition |
| 12 | 12 | Có thể đạt song song cao hơn, nhưng storage/broker vẫn là giới hạn |

Khi tăng partition, Kafka có thể phân phối thêm tải giữa broker và consumer. Tuy nhiên, tăng partition cũng làm tăng metadata, file segment, số luồng xử lý và áp lực lên storage. Hãy đo trước và sau khi thay đổi.

### Chọn partition key và ordering

Partitioner quyết định record đi vào partition nào, thường dựa trên key hoặc chiến lược phân phối của producer. Record cùng key thường đi vào cùng partition theo partitioner tương ứng, nhưng thứ tự chỉ được bảo đảm trong partition đó.

Với trace, không nên tự giả định mọi span cùng Trace ID luôn nằm trong cùng partition. Điều này phụ thuộc key và partitioning strategy của Kafka exporter. Nếu một pipeline downstream cần xử lý toàn bộ trace theo thứ tự hoặc cùng worker, hãy xác minh exporter có hỗ trợ key phù hợp và thử với dữ liệu thực. Mô hình Collector–Kafka–Ingester tiêu chuẩn không yêu cầu mọi span của một trace phải được đọc liên tiếp để lưu từng span.

Nếu cluster không bật auto topic creation, phải tạo topic trước khi Collector publish. Cần định nghĩa partition count, replication factor, retention, ACL và cấu hình broker trước khi đưa traffic production vào.

## Batching diễn ra ở những đâu?

Từ “batch” xuất hiện ở nhiều tầng, nhưng các tầng này không có cùng tác động.

| Tầng | Component/setting | Tác dụng |
|---|---|---|
| Collector | Batch processor | Gom span trước khi Kafka exporter gửi record |
| Kafka producer | Producer batching/config của client | Gom request ghi broker theo cơ chế client/broker |
| Kafka receiver | Fetch settings | Điều khiển lượng byte broker trả về và thời gian chờ fetch |
| Ingester exporter queue | Queue batcher | Gom dữ liệu trước khi gọi storage exporter |
| Storage backend | Bulk write | Ghi nhiều document/span trong một request backend |

Jaeger v2 dùng Kafka exporter và receiver từ OpenTelemetry Collector Contrib. Kafka exporter hiện dùng producer đồng bộ và không tự gom nhiều message thành batch; tài liệu exporter khuyến nghị dùng Batch Processor và queued retry để tăng throughput và resilience. Vì vậy, Collector thường có batch processor trước Kafka exporter.

Ingester có một quy tắc riêng khi cần at-least-once delivery: không đặt Batch Processor trong traces pipeline của Ingester; thay vào đó dùng batcher trong queue của Jaeger storage exporter với wait_for_result. Đây là khác biệt quan trọng. Batch processor tiêu chuẩn có thể xác nhận record đã qua pipeline trước khi storage ghi xong, làm offset commit sớm hơn durability mong muốn.

## Batch ở Collector trước Kafka

Collector có thể gom nhiều span thành một batch trước khi publish:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  kafka:
    brokers:
      - kafka:9092
    traces:
      topic: jaeger-spans
      encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [kafka]
~~~

Đây là ví dụ tối giản về cấu trúc Collector. Tên topic, broker, protocol và các producer settings cần khớp với cluster. Batch processor gom span theo ngưỡng kích hoạt hoặc timeout. Tăng batch có thể giảm số lần publish và overhead, nhưng làm tăng bộ nhớ, thời gian chờ và kích thước message.

send_batch_size là ngưỡng kích hoạt gửi batch, không nhất thiết là giới hạn cứng. send_batch_max_size mới giới hạn số item tối đa nếu được cấu hình. Hãy phân biệt kích thước theo số span với kích thước byte; span có nhiều attributes/events có thể lớn hơn đáng kể span đơn giản.

Kafka exporter cũng có queue/retry settings riêng. Batch processor không thay thế queue bền vững của Kafka; nó chỉ gom dữ liệu trước khi exporter gửi. Nếu Collector bị restart trước khi record được broker xác nhận, khả năng khôi phục còn phụ thuộc retry, queue và producer acknowledgement được cấu hình.

## Batch trong Ingester và giới hạn do partition

Trong Jaeger v2.23, khi bật queue wait_for_result để chỉ hoàn tất record sau khi storage ghi bền vững, Kafka receiver xử lý mỗi partition tuần tự và xử lý các partition đồng thời. Vì vậy, tại một thời điểm chỉ có tối đa một record trên mỗi partition đang chờ trong exporter batcher.

Điều này dẫn đến một giới hạn quan trọng:

**Kích thước batch tối đa thực tế bị chặn bởi số partition mà ingester đang consume.**

Nếu topic có 4 partition, một ingester group có tối đa 4 record đồng thời chờ trong batcher theo mô hình xử lý này. Nếu record nhỏ, batch ghi storage có thể nhỏ dù queue.batch.max_size đặt rất lớn. Tăng queue.batch.max_size đơn thuần không tạo thêm record đồng thời và không tăng kích thước batch thực tế.

Ví dụ:

| Partition đang được consume | Ingester replica | Record đồng thời có thể chờ batcher tối đa theo mô hình này |
|---:|---:|---:|
| 4 | 1 | 4 |
| 4 | 2 | 4 tổng cộng, khoảng 2 partition mỗi replica |
| 4 | 4 | 4 tổng cộng, khoảng 1 partition mỗi replica |
| 12 | 3 | 12 tổng cộng, khoảng 4 partition mỗi replica |

Thêm ingester replica làm tăng năng lực xử lý song song các partition, tối đa tới một replica cho mỗi partition. Nhưng các replica chia nhau cùng tập partition nên mỗi replica sở hữu ít partition hơn; điều đó không làm batch lớn hơn. Nếu mục tiêu là tăng kích thước storage write, thêm partition thường có tác dụng trực tiếp hơn việc chỉ tăng replica hoặc queue.batch.max_size.

Đây là hành vi được tài liệu Jaeger mô tả trong cấu hình wait_for_result. Nếu thay đổi delivery mode hoặc phiên bản receiver, hãy kiểm tra lại semantics và đo thực tế thay vì áp dụng kết luận này cho mọi consumer implementation.

## Cấu hình Ingester có at-least-once delivery

Kafka lưu record bền vững, nhưng điều đó chưa tự động bảo đảm span không mất. Với cấu hình mặc định, Kafka receiver có thể commit offset ngay khi pipeline chấp nhận record. Pipeline chấp nhận record trước khi storage write hoàn tất. Nếu storage đang outage, Kafka có thể coi record đã được consume trong khi span chưa được lưu.

Để cấu hình at-least-once theo hướng dẫn Jaeger v2.23:

- Kafka receiver đánh dấu offset sau khi pipeline xử lý record.
- Record lỗi không bị bỏ qua.
- Không dùng Batch Processor trong Ingester pipeline.
- Storage exporter retry không giới hạn thời gian đã cấu hình.
- Exporter queue chờ kết quả ghi bền vững trước khi trả thành công.
- Queue đầy phải block để tạo backpressure thay vì trả lỗi làm record bị đánh dấu sai.

Ví dụ cấu hình phần pipeline và exporter:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka:9092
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
~~~

Ví dụ trên minh họa các setting durability trong tài liệu Jaeger. Cần ghép với khai báo jaeger_storage extension và backend primary thực tế. Các con số queue/batch là giá trị mẫu, không phải sizing mặc định cho mọi cluster.

### Ý nghĩa các setting

| Setting | Ý nghĩa |
|---|---|
| message_marking.after: true | Chỉ đánh dấu record sau khi pipeline đã xử lý record |
| message_marking.on_error: false | Không bỏ qua record nếu xử lý thất bại |
| retry_on_failure.max_elapsed_time: 0 | Không tự dừng retry theo thời gian; lỗi kéo dài có thể giữ partition lại |
| queue.wait_for_result: true | Chờ kết quả exporter/storage trước khi pipeline báo hoàn tất |
| queue.block_on_overflow: true | Queue đầy thì chờ thay vì từ chối record |
| queue.sizer: bytes | Giới hạn queue theo byte thay vì số request |
| queue.num_consumers: 1 | Một consumer xử lý queue theo cấu hình mẫu |
| queue.batch.flush_timeout | Gửi batch khi đã chờ đủ thời gian |
| queue.batch.min_size/max_size | Ngưỡng byte để gom và flush storage write |

### Điều kiện ở storage backend

Storage phải trả lỗi khi write thất bại. Với Elasticsearch và OpenSearch, Jaeger yêu cầu write_mode: sync để exporter biết write có thành công hay không. Cần cấu hình poison pill handling là drop hoặc dùng dead-letter pipeline để document bị backend từ chối vĩnh viễn không chặn offset mãi mãi.

At-least-once có nghĩa record có thể được gửi lại nếu storage đã commit nhưng offset chưa được commit trước khi tiến trình hoặc kết nối gặp sự cố. Backend cần xử lý duplicate một cách an toàn. Không nên gọi đây là exactly-once delivery.

## Số partition, số replica và thông lượng

### Công thức giới hạn song song

Gọi:

- P là số partition của topic được consumer group subscribe.
- R là số ingester replica.
- A là số partition trung bình được gán cho mỗi replica.

Số consumer hoạt động tối đa không vượt quá min(P, R). Số partition mỗi replica nhận phụ thuộc partition assignment. Nếu R lớn hơn P, có replica idle. Nếu R nhỏ hơn P, mỗi replica đọc nhiều partition.

Số partition không phải throughput tuyệt đối. Mỗi partition có thể được xử lý nhanh hay chậm tùy record size, broker, CPU, network và storage. Nhưng số partition xác định mức song song và trong chế độ wait_for_result còn ảnh hưởng trực tiếp tới lượng record có thể cùng được gom vào batcher.

### Ước lượng backlog và thời gian drain

Nếu Kafka đang có backlog B record, ingester group xử lý ổn định ở tốc độ C record/giây và hệ thống tiếp tục nhận thêm với tốc độ I record/giây:

~~~text
Tốc độ giảm backlog = C - I
Thời gian drain xấp xỉ = B / (C - I), khi C > I
~~~

Nếu C nhỏ hơn hoặc bằng I, backlog không giảm bền vững. Tăng retention chỉ giúp có thêm thời gian xử lý; nó không giải quyết thiếu capacity. Khi tính toán thực tế, dùng byte/giây hoặc kích thước span tương đương thay vì chỉ đếm record, vì kích thước record có thể khác nhau.

### Quy trình sizing

1. Đo ingest rate trung bình và peak ở Collector.
2. Đo kích thước record trung bình/p95 và tổng byte/giây ghi vào Kafka.
3. Đo storage write latency, bulk throughput và mức sử dụng CPU/IO.
4. Chọn partition count đủ cho mức song song mong muốn và số replica dự kiến.
5. Chạy một replica để có baseline throughput và batch size.
6. Tăng partition trong staging, sau đó tăng ingester replica để đo mức cải thiện.
7. Quan sát consumer lag, storage write latency, batch size và queue occupancy.
8. Dừng tăng replica khi storage hoặc broker đã bão hòa, hoặc khi throughput không còn cải thiện.

Không dùng một con số partition cố định cho mọi hệ thống. Partition count cần dựa trên kích thước cluster, record rate, storage capacity, yêu cầu ordering và kế hoạch scale.

## Fetch settings không đồng nghĩa với batch size

Kafka receiver có các setting fetch như:

- max_fetch_size
- max_partition_fetch_size
- min_fetch_size
- max_fetch_wait

Các setting này điều khiển số byte broker trả về trong một fetch và thời gian broker chờ gom dữ liệu. Chúng ảnh hưởng network round trip, lượng dữ liệu tạm trong receiver và độ trễ nhận record.

Chúng không quyết định số record được chuyển vào một lần storage write. Kafka receiver gọi pipeline một lần cho mỗi record đã fetch. Vì vậy, tăng max_fetch_size có thể làm receiver giữ nhiều byte hơn trong buffer, nhưng không tự làm exporter batch lớn hơn.

Phân biệt:

| Muốn thay đổi | Điều chỉnh cần xem |
|---|---|
| Broker trả nhiều byte hơn mỗi fetch | Kafka receiver fetch settings |
| Collector publish ít message hơn với nhiều span mỗi message | Batch processor trước Kafka exporter |
| Ingester có nhiều luồng partition song song hơn | Partition count và consumer group |
| Ingester tạo storage batch lớn hơn trong wait_for_result | Số partition được consume và exporter queue batcher |
| Storage nhận ít request hơn nhưng mỗi request lớn hơn | Exporter queue batch và khả năng bulk của storage |
| Chịu outage storage mà không commit sớm | message_marking, wait_for_result, retry và write durability |

## Giới hạn khi ghi Elasticsearch và OpenSearch

Khi storage backend là Elasticsearch hoặc OpenSearch, queue.batch.max_size phải thấp hơn đáng kể so với bulk_processing.max_bytes của Jaeger storage. Collector đo batch theo byte của OTLP protobuf; storage đo body _bulk đã encode, thường lớn hơn. Nếu đặt hai ngưỡng bằng nhau, một batch có thể bị tách thành nhiều bulk request.

Cả bulk_processing.max_bytes và batch max size phải nằm dưới http.max_content_length của Elasticsearch/OpenSearch. Elasticsearch mặc định có giới hạn request body 100 MB, nhưng cluster có thể cấu hình khác. Không dùng 100 MB làm mục tiêu batch mặc định: batch quá lớn làm tăng memory, latency và chi phí retry khi một bulk request thất bại.

Hãy:

- Đo kích thước span thực tế, đặc biệt attributes và events.
- Bắt đầu với batch vừa phải và tăng dần trong staging.
- Theo dõi bulk request size, write latency và rejection.
- Giữ batch.max_size thấp hơn bulk_processing.max_bytes với khoảng đệm.
- Đảm bảo cả hai thấp hơn http.max_content_length.
- Kiểm tra storage shard/replica và ingest pipeline trước khi tăng batch.

Nếu batch quá nhỏ, storage tạo nhiều request và overhead cao. Nếu batch quá lớn, request có thể bị chia, timeout hoặc từ chối, làm retry và lag tăng. Tối ưu theo throughput ổn định và p95 latency, không chỉ theo số record trong một batch.

## Đọc các dấu hiệu nghẽn thông lượng

| Dấu hiệu | Khả năng nghẽn | Hướng kiểm tra |
|---|---|---|
| Kafka consumer lag tăng liên tục | Ingester không theo kịp producer | So sánh ingest rate, consume rate và storage write latency |
| Consumer lag cao nhưng CPU ingester thấp | Ít partition, partition assignment không cân bằng hoặc storage đang chờ | Kiểm tra group assignment, partition count và exporter wait |
| Storage bulk request nhỏ dù max_size lớn | Ít partition được consume trong wait_for_result | Tăng partition trong kế hoạch có kiểm soát |
| Thêm ingester replica nhưng throughput gần như không đổi | Partition không đủ hoặc storage đã bão hòa | Kiểm tra replica idle và storage saturation |
| Queue exporter đầy | Storage chậm hoặc mất kết nối | Kiểm tra write latency, errors, retry và backpressure |
| Broker fetch bytes tăng nhưng bulk size không đổi | Fetch buffer lớn hơn nhưng mỗi record vẫn đi qua pipeline riêng | Kiểm tra queue batcher và số partition |
| Một partition không tiến offset | Record lỗi/poison pill hoặc partition bị pause | Kiểm tra ingester log, topic/partition/offset và broker group lag |
| Throughput tăng nhưng storage bắt đầu reject | Batch/parallelism vượt capacity backend | Giảm tốc độ hoặc scale storage; kiểm tra bulk limits |

Jaeger Kafka receiver có metric offset lag như otelcol_kafka_receiver_offset_lag. Tuy nhiên, khi partition bị pause do record lỗi, receiver có thể ngừng báo metric này cho partition đó. Vì vậy, cần giám sát consumer-group lag trực tiếp ở Kafka broker, không dựa duy nhất vào metric receiver.

Log của ingester khi bị chặn thường nêu topic, partition và offset. Ghi lại chính xác ba thông tin này trước khi xử lý.

## Poison pill và partition bị kẹt

Poison pill là record mà backend từ chối lặp lại, ví dụ document không hợp lệ hoặc vượt giới hạn mapping. Với at-least-once, receiver không commit offset khi record thất bại. Điều này bảo vệ dữ liệu nhưng có thể khiến partition dừng tại record đó; các partition khác vẫn có thể tiếp tục.

Khởi động lại ingester không nhất thiết giải quyết vấn đề. Consumer sẽ đọc lại từ offset đã commit và gặp lại record lỗi. Nếu một replica duy nhất sở hữu partition đó, partition có thể bị kẹt cho tới khi lỗi được xử lý hoặc offset được thay đổi.

Các lựa chọn:

- Sửa nguyên nhân ở backend để record có thể ghi thành công rồi cho consumer retry.
- Dùng dead-letter pipeline để lưu record lỗi vào nơi riêng, điều tra sau và cho partition tiếp tục.
- Cấu hình poison_pill_handling: drop khi chính sách chấp nhận bỏ record không thể ghi; cần ghi nhận số span bị bỏ.
- Reset offset bằng công cụ Kafka chỉ khi đã đánh giá hậu quả và chấp nhận bỏ qua các record từ offset đó.

Reset offset có thể làm mất các span chưa được ghi. Dừng toàn bộ ingester trong consumer group trước khi thao tác reset để tránh consumer khác tiếp tục xử lý và commit trong lúc thay đổi. Không dùng reset offset như biện pháp chữa lỗi đầu tiên.

## Thực hành: đo tác động của partition và batch

### Chuẩn bị

- Một Kafka 3.x cluster trong môi trường test.
- Một topic jaeger-spans có thể thay đổi partition count.
- Jaeger Collector cấu hình OTLP receiver và Kafka exporter.
- Một hoặc nhiều Jaeger Ingester dùng Kafka receiver và storage exporter.
- Storage backend có metrics về bulk/write latency.
- Dashboard theo dõi consumer-group lag và ingester queue.

### Bài 1: tạo baseline

1. Tạo topic với một số partition nhỏ, ví dụ 3.
2. Chạy một Collector và một Ingester.
3. Gửi trace có lưu lượng ổn định trong một khoảng thời gian.
4. Ghi lại record/byte mỗi giây, consumer lag, storage write latency và batch size.
5. Xác nhận trace có thể tìm trong Jaeger Query.

### Bài 2: tăng ingester replica

1. Giữ nguyên topic và partition count.
2. Tăng số replica ingester lên bằng số partition.
3. Quan sát số replica thực sự được gán partition.
4. So sánh throughput, batch size và storage latency với baseline.
5. Tăng replica vượt partition count để xác nhận có replica idle.

Kết quả cần thấy: số replica vượt số partition không tăng số consumer partition hoạt động. Với wait_for_result, thêm replica cũng không tự tăng batch size vì các partition bị chia cho nhiều replica hơn.

### Bài 3: tăng partition

1. Tăng partition count trong môi trường thử nghiệm.
2. Giữ số ingester replica hoặc tăng theo nhu cầu.
3. Gửi cùng loại traffic và so sánh batch size cùng storage write throughput.
4. Quan sát broker CPU, disk/network và consumer lag.
5. Kiểm tra ordering assumptions nếu producer dùng key.

Kết quả cần thấy: thêm partition có thể tăng mức song song và số record đồng thời chờ batcher; throughput thực tế vẫn bị giới hạn bởi broker và storage.

### Bài 4: kiểm chứng durability

1. Cấu hình ingester với message_marking.after, wait_for_result và retry.
2. Gửi trace test và xác nhận storage nhận span.
3. Tạm dừng storage trong môi trường test.
4. Quan sát offset không tiến qua record chưa ghi bền vững và lag tăng.
5. Khôi phục storage, xác nhận retry tiếp tục và trace được ghi.
6. Kiểm tra duplicate behavior nếu có tình huống storage commit nhưng offset chưa commit.

Không gây outage hoặc thay đổi offset trong production để làm bài tập.

## Checklist sizing và vận hành

- [ ] Topic được tạo trước nếu broker không bật auto topic creation.
- [ ] Partition count phù hợp với ingest rate và mức song song mong muốn.
- [ ] Ingester replicas không vượt quá số partition nếu mục tiêu là thêm consumer concurrency.
- [ ] Đã đo record size, byte rate, storage write latency và consumer lag.
- [ ] Batch processor được đặt ở Collector khi cần gom span trước Kafka exporter.
- [ ] Ingester dùng đúng pipeline cho delivery guarantee đã chọn.
- [ ] Nếu bật wait_for_result, không thêm Batch Processor vào ingester pipeline.
- [ ] Queue batch size được sizing theo số partition thực sự được consume.
- [ ] Fetch settings không bị nhầm với storage batch size.
- [ ] Elasticsearch/OpenSearch bulk limits và http.max_content_length được tôn trọng.
- [ ] Retry, offset marking và storage sync write được cấu hình đúng yêu cầu.
- [ ] Có dead-letter hoặc poison pill policy rõ ràng.
- [ ] Theo dõi consumer-group lag ở broker và log topic/partition/offset.
- [ ] Đã kiểm tra duplicate handling và retention của Kafka topic.
- [ ] Đã xác minh trace sau khi tăng partition, replica hoặc batch.

## Nguyên tắc ghi nhớ

Kafka partition là đơn vị song song của ingester consumer group. Khi bật wait_for_result, receiver xử lý từng partition tuần tự và các partition đồng thời; vì vậy số partition được consume giới hạn số record cùng chờ exporter batcher. Tăng queue.batch.max_size hoặc thêm ingester replica không tự làm batch lớn hơn. Collector có thể dùng Batch Processor trước Kafka exporter; ingester cần cấu hình khác nếu muốn offset chỉ commit sau durable storage write. Hãy đo consumer lag, storage write latency, batch size và broker capacity cùng lúc để tìm đúng nút thắt.

## Tài liệu tham khảo

- [Jaeger v2 Kafka Storage](https://www.jaegertracing.io/docs/2.23/storage/kafka/) — collector/ingester, topic, partition, at-least-once delivery và sizing.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — vai trò collector, ingester và kiến trúc Kafka buffer.
- [Jaeger v2 Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/) — offset commit, retry, wait_for_result và durability.
- [Jaeger Kafka Collector Configuration](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-collector.yaml) — cấu hình Collector dùng Kafka exporter.
- [Jaeger Kafka Ingester Configuration](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester.yaml) — cấu hình Ingester dùng Kafka receiver và storage exporter.
- [OpenTelemetry Collector Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter) — producer, encoding và exporter settings.
- [OpenTelemetry Collector Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver) — consumer, fetch và receiver settings.
- [Apache Kafka Introduction](https://kafka.apache.org/40/getting-started/introduction/) — topic, partition, offset và consumer group.
