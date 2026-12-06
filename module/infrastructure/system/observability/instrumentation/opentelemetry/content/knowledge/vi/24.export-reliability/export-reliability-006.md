# Phân biệt bộ đệm trong bộ nhớ, lưu trữ bền vững và môi giới thông điệp

Đường xuất telemetry có thể gặp nhiều sự cố: backend tạm ngừng nhận dữ liệu, mạng chập chờn, Collector khởi động lại, pod bị thay thế hoặc lưu lượng tăng đột biến. Để giảm mất dữ liệu, hệ thống thường dùng buffer trong bộ nhớ, persistent queue trên đĩa hoặc một message broker làm tầng trung gian.

Ba cơ chế này giải quyết những phần khác nhau của bài toán. Buffer RAM hấp thụ burst và chờ retry trong thời gian ngắn nhưng mất dữ liệu khi tiến trình chết. Persistent queue giữ dữ liệu qua restart nếu storage còn nguyên vẹn và được mount đúng cách. Message broker tách producer khỏi consumer, cung cấp retention và khả năng replay khi được cấu hình bền vững. Không cơ chế nào tự bảo đảm “không mất dữ liệu” nếu acknowledgement, retry, capacity, replication và failure handling chưa được thiết kế end-to-end.

## 1. Đường đi của telemetry và các điểm có thể mất dữ liệu

Với ứng dụng Java/Spring Boot dùng OpenTelemetry, telemetry thường đi qua SDK hoặc Java agent, đến Collector, rồi mới tới backend. Ở mỗi chặng có thể có một hàng đợi hoặc buffer riêng:

```mermaid
flowchart LR
    A[Spring Boot / Java agent] --> B[SDK batch queue in memory]
    B --> C[OTLP exporter]
    C --> D[Collector receiver]
    D --> E[Collector sending queue]
    E --> F[Collector exporter]
    F --> G[Backend]
```

Nếu thêm persistent storage hoặc broker, có thể đặt chúng ở Collector tier hoặc giữa Collector và backend:

```mermaid
flowchart LR
    A[Application] --> B[Collector ingress]
    B --> C[Persistent queue hoặc broker]
    C --> D[Collector consumer / gateway]
    D --> E[Backend]
```

Điểm quan trọng là phân biệt **đã tạo telemetry**, **đã đưa vào queue**, **đã được receiver chấp nhận**, **đã được exporter gửi**, và **đã được backend lưu bền vững**. Những trạng thái này không đồng nghĩa. Một HTTP/gRPC response thành công ở một tầng thường chỉ xác nhận tầng đó đã nhận hoặc xử lý request theo contract của nó; không mặc nhiên chứng minh backend cuối đã commit dữ liệu.

## 2. Buffer trong bộ nhớ (in-memory queue)

In-memory queue giữ batch hoặc record trong RAM của tiến trình. Đây là cách đơn giản và có độ trễ thấp để hấp thụ burst, tách tốc độ ghi telemetry khỏi tốc độ export trong một khoảng thời gian.

Trong OpenTelemetry Java SDK, `BatchSpanProcessor` dùng queue trong bộ nhớ để gom spans trước khi gọi exporter. Các giá trị như queue size, batch size, schedule delay và export timeout có thể được cấu hình theo phiên bản SDK. Collector exporter cũng có thể dùng `sending_queue` trong bộ nhớ khi queue được bật và không chỉ định storage extension.

Ví dụ cấu hình BatchSpanProcessor trong Java:

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.export.SpanExporter;

import java.time.Duration;

SpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(8192)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(Duration.ofSeconds(5))
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();
```

Các con số chỉ minh họa. Hãy chọn queue/batch theo tốc độ tạo spans, kích thước span, latency export và giới hạn bộ nhớ. API builder và các cấu hình tương ứng có thể thay đổi theo phiên bản OpenTelemetry Java.

### Ưu điểm

- Nhanh, ít thành phần vận hành và không cần volume hoặc broker riêng.
- Hấp thụ burst ngắn khi exporter hoặc backend chậm.
- Dễ mở rộng cùng số instance ứng dụng hoặc Collector.
- Không tạo thêm I/O đĩa cho mỗi batch.

### Giới hạn

- Dữ liệu trong RAM mất khi process crash, container bị kill hoặc máy mất điện.
- Queue của Java BatchSpanProcessor có giới hạn; khi queue đầy, các span mới có thể bị drop. Collector queue có overflow behavior riêng tùy exporter/cấu hình.
- Khi backend lỗi lâu hơn retry window, dữ liệu có thể hết hạn hoặc bị loại.
- Tăng queue size chỉ trì hoãn lúc đầy và tiêu tốn thêm RAM; nó không tạo durability.
- Restart/rollout nhiều replica cùng lúc có thể làm mất buffer của nhiều instance.

In-memory queue phù hợp với telemetry có thể chấp nhận mất một phần nhỏ, hệ thống ưu tiên đơn giản và latency thấp, hoặc làm lớp đệm đầu tiên trước một tầng lưu trữ bền vững hơn.

## 3. Retry không đồng nghĩa với lưu trữ bền vững

Retry giúp gửi lại khi lỗi có khả năng tạm thời, ví dụ timeout, unavailable hoặc lỗi mạng. Tuy nhiên, retry chỉ có thể thử lại dữ liệu còn được giữ trong queue hoặc bộ nhớ của exporter.

Ví dụ:

1. Collector nhận một batch spans.
2. Exporter gọi backend nhưng backend tạm thời unavailable.
3. Exporter retry theo backoff.
4. Nếu backend phục hồi trong retry window và batch vẫn còn trong queue, dữ liệu có thể được gửi thành công.
5. Nếu retry window hết, queue đầy, process chết hoặc storage không còn, dữ liệu có thể bị drop.

Vì vậy cần phân biệt:

| Cơ chế | Giải quyết | Không tự giải quyết |
|---|---|---|
| Retry | Lỗi gửi tạm thời | Mất dữ liệu khi process chết hoặc queue bị xóa |
| In-memory queue | Burst và chênh lệch tốc độ ngắn hạn | Durability qua restart |
| Persistent queue | Giữ dữ liệu qua restart trong failure domain được bảo vệ | Mất disk/volume, hết dung lượng, lỗi filesystem hoặc backend không bao giờ phục hồi |
| Message broker | Tách producer/consumer, retention và replay | Exactly-once end-to-end hoặc routing/sampling đúng nếu thiết kế sai |

Retry và queue thường được dùng cùng nhau. Persistent queue cũng cần retry để gửi lại dữ liệu khi backend tạm ngừng. Nếu không có retry, queue có thể giữ dữ liệu nhưng exporter vẫn không tự khôi phục đường gửi.

## 4. Persistent queue trên đĩa

Persistent queue ghi dữ liệu chờ export vào storage bền vững thay vì chỉ giữ trong RAM. Với OpenTelemetry Collector, mô hình thường dùng `file_storage` extension làm storage backend cho exporter `sending_queue`.

Ví dụ cấu hình rút gọn:

```yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

Ví dụ minh họa cấu hình Collector có `file_storage` extension và exporter sending queue. Tên component, cách tham chiếu storage, các trường retry và queue phải được xác minh theo đúng Collector version/distribution. Cần kiểm tra component `file_storage` có trong binary và extension được bật trong `service.extensions`.

### Persistent queue hoạt động ra sao?

- Exporter đưa batch vào sending queue.
- Storage extension ghi queue data xuống thư mục được cấu hình.
- Khi exporter gửi thành công và xác nhận theo cơ chế của queue, phần tử tương ứng được đánh dấu hoàn tất/loại khỏi queue.
- Khi Collector restart, extension mở lại storage và phục hồi các phần tử chưa hoàn tất để tiếp tục gửi.

Chi tiết ghi/commit và mức độ bền phụ thuộc implementation, cấu hình và filesystem. Không nên giả định mỗi lần enqueue đã được fsync đồng bộ theo cách bảo đảm mọi kiểu mất điện; hãy đọc durability guarantees của phiên bản và storage backend cụ thể.

### Ưu điểm

- Queue có thể tồn tại qua Collector process restart.
- Hấp thụ outage dài hơn in-memory queue nếu còn dung lượng đĩa.
- Giảm nguy cơ mất batch khi pod/container được restart có kiểm soát.
- Không cần triển khai một message broker riêng cho mọi trường hợp.

### Giới hạn

- Disk có dung lượng hữu hạn; queue đầy vẫn cần chính sách overflow.
- Disk/volume hỏng, bị xóa hoặc không mount lại được thì dữ liệu có thể mất.
- I/O đĩa và compaction tạo overhead; cần giám sát latency và disk utilization.
- Persistent queue của từng Collector instance thường gắn với storage riêng; không chia sẻ cùng thư mục dữ liệu giữa replicas trừ khi component/documentation nêu rõ hỗ trợ.
- PVC bị xóa cùng pod hoặc thay đổi claim có thể làm mất dữ liệu dù cấu hình dùng file storage.
- Persistent queue không tự bảo đảm backend nhận dữ liệu đúng một lần.

## 5. Volume và vòng đời khi chạy Collector trong Kubernetes

Nếu Collector chạy trong pod, thư mục queue cần được mount vào persistent volume phù hợp. Nếu lưu trong container writable layer hoặc `emptyDir`, dữ liệu có thể mất khi pod bị thay thế hoặc node gặp sự cố.

Thiết kế cần xác định:

- StorageClass và loại volume có đáp ứng throughput/IOPS không.
- PVC có được giữ khi StatefulSet/Deployment rollout hoặc pod reschedule không.
- Mỗi replica có volume riêng để tránh hai Collector cùng ghi một queue directory không được hỗ trợ.
- Dung lượng PVC có đủ cho outage dự kiến và burst không.
- Có cảnh báo trước khi filesystem đầy không.
- Quy trình backup, recovery và xử lý queue cũ có phù hợp không.

Collector gateway có stateful queue thường cần cân nhắc StatefulSet hoặc cách gắn volume ổn định cho từng replica. Deployment với pod identity thay đổi vẫn có thể dùng PVC theo thiết kế phù hợp, nhưng cần xác minh mapping pod-volume. Không nên mount một thư mục file_storage dùng chung read/write cho nhiều Collector replica nếu storage extension không hỗ trợ multi-writer.

## 6. Message broker làm tầng trung gian

Message broker như Kafka có thể tách Collector producer khỏi Collector consumer hoặc hệ thống xử lý phía sau. Producer ghi telemetry vào topic; consumer đọc dữ liệu theo tốc độ riêng và chuyển tiếp đến backend hoặc pipeline tiếp theo.

```mermaid
flowchart LR
    A[Applications] --> B[Collector ingress]
    B --> C[Kafka exporter]
    C --> D[Replicated Kafka topic]
    D --> E[Kafka receiver / Collector consumer]
    E --> F[Batch / processors]
    F --> G[OTLP exporter]
    G --> H[Observability backend]
```

Kafka exporter/receiver thường thuộc Collector Contrib hoặc distribution có tích hợp Kafka. Encoding, topic, partitioning, consumer group và các trường cấu hình phụ thuộc phiên bản component. Ví dụ cấu hình khái niệm:

```yaml
exporters:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092, kafka-3:9092]
    topic: otel-traces
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [kafka]
```

Ở tầng consumer, Kafka receiver đọc topic tương ứng và chuyển OTLP payload vào pipeline. Phải cấu hình receiver, consumer group và encoding tương thích với exporter. Ví dụ trên chỉ minh họa hướng đi; xác nhận component có trong binary và schema đúng version trước khi triển khai.

### Ưu điểm

- Tách biệt khả năng nhận telemetry với tốc độ backend xử lý.
- Có retention để consumer phục hồi sau outage và đọc lại dữ liệu trong thời hạn lưu.
- Có thể scale producer/consumer độc lập.
- Replication và partitioning giúp tăng khả năng chịu lỗi và throughput khi cấu hình đúng.
- Có thể replay dữ liệu để xử lý lại sau sự cố downstream hoặc thay đổi pipeline.

### Giới hạn

- Thêm hạ tầng, vận hành cluster, broker, topic, ACL, quota và monitoring.
- Cần chọn partition key, số partition và consumer group phù hợp.
- Message ordering thường chỉ được đảm bảo trong một partition.
- Consumer retry/replay có thể tạo bản ghi trùng ở backend.
- Retention hữu hạn; dữ liệu quá hạn sẽ không còn để replay.
- Broker có thể trở thành điểm nghẽn hoặc nguồn lỗi mới nếu không được sizing và giám sát.
- Chuyển telemetry qua broker không tự đảm bảo trace spans đến cùng tail-sampling Collector; cần partition/routing key phù hợp nếu xử lý phía sau cần trace locality.

## 7. So sánh ba cơ chế

| Tiêu chí | Buffer RAM | Persistent queue | Message broker |
|---|---|---|---|
| Nơi giữ dữ liệu | RAM của process | Disk/volume của Collector | Topic/log của broker |
| Qua process restart | Không bảo đảm | Có thể, nếu volume còn và storage phục hồi | Có, trong retention và replication đã cấu hình |
| Hấp thụ burst | Tốt trong thời gian ngắn | Tốt hơn nếu còn disk | Tốt với throughput/partition phù hợp |
| Replay | Hạn chế hoặc không có | Phụ thuộc queue/storage và trạng thái commit | Có thể đọc lại offset trong retention |
| Độ trễ | Thấp | Thấp đến trung bình, phụ thuộc I/O | Thường cao hơn do thêm hop và batching |
| Độ phức tạp vận hành | Thấp | Trung bình | Cao hơn |
| Failure domain | Process/host | Volume/filesystem/host | Broker cluster, replica, network và retention |
| Scale producer/consumer độc lập | Hạn chế | Hạn chế theo Collector topology | Có |
| Nguy cơ mất dữ liệu | Process chết, queue overflow | Disk/volume loss, overflow, corruption | Replication/ack sai, retention hết, broker failure |
| Nguy cơ duplicate | Retry/ambiguous acknowledgement | Replay sau crash hoặc ack ambiguity | Consumer retry/rebalance/replay |

Không có lựa chọn “mạnh nhất” trong mọi trường hợp. Persistent queue phù hợp khi cần chống restart và outage backend mà không muốn vận hành broker. Broker phù hợp khi cần decoupling, retention, replay và scale độc lập. RAM queue phù hợp khi chi phí đơn giản quan trọng hơn durability cao.

## 8. Acknowledgement và delivery semantics

Muốn đánh giá độ tin cậy phải xác định khi nào producer được xem là đã giao dữ liệu và khi nào consumer được xem là đã xử lý xong.

- **At-most-once:** dữ liệu có thể bị mất nhưng không được gửi lại sau một số lỗi; duplicate thấp hơn.
- **At-least-once:** dữ liệu được retry/replay cho đến khi được xác nhận hoặc hết retention/retry policy; có thể xuất hiện duplicate.
- **Exactly-once:** bảo đảm hiệu ứng đúng một lần trên toàn bộ đường đi là rất khó; broker có thể cung cấp transactional semantics trong phạm vi nhất định, nhưng điều đó không tự làm exporter, Collector processor và backend cùng tham gia một transaction duy nhất.

Trong pipeline telemetry, thường nên thiết kế theo hướng at-least-once khi cần giảm mất dữ liệu và chấp nhận xử lý duplicate ở downstream. Không nên tuyên bố exactly-once end-to-end chỉ vì Kafka producer dùng `acks=all` hoặc persistent queue được bật.

Ví dụ tình huống duplicate:

1. Collector gửi batch đến backend.
2. Backend lưu batch thành công.
3. Response bị mất trên mạng trước khi Collector nhận được acknowledgement.
4. Exporter không biết backend đã commit nên retry.
5. Backend có thể nhận cùng batch lần nữa.

Đây là acknowledgement ambiguity. Nếu backend không hỗ trợ deduplication hoặc idempotent ingestion theo định danh phù hợp, duplicate có thể xuất hiện. Telemetry backend thường có cơ chế xử lý riêng, nhưng không nên dựa vào giả định chung rằng duplicate luôn được loại bỏ.

## 9. Capacity planning cho queue và retention

Queue cần đủ lớn để hấp thụ outage mục tiêu, nhưng không thể lớn vô hạn. Có thể ước lượng dung lượng tối thiểu ban đầu:

\[
\text{Queue bytes} \approx \text{ingest bytes/sec} \times \text{outage seconds} \times \text{safety factor}
\]

Ví dụ Collector nhận trung bình 4 MB/s và cần giữ dữ liệu trong 20 phút outage. Dung lượng dữ liệu thô ước tính:

\[
4\ \text{MB/s} \times 1200\ \text{s} = 4800\ \text{MB}
\]

Sau đó cần cộng overhead của encoding, metadata, index/WAL, compaction, filesystem và headroom cho burst. Đây chỉ là ước lượng khởi đầu; đo kích thước batch và tốc độ ingest thực tế trong môi trường của bạn.

Với broker, cần tính thêm replication factor, retention bytes/time, partition count và tốc độ consumer. Với file_storage, cần đo disk write rate, queue growth, compaction và thời gian drain sau outage.

## 10. Backpressure và hành vi khi queue đầy

Khi backend chậm hơn tốc độ ingest, queue tăng dần. Nếu không có giới hạn, RAM hoặc disk có thể cạn và làm ảnh hưởng cả Collector. Nếu giới hạn quá thấp, telemetry bị drop sớm.

Các lựa chọn khi queue đầy phụ thuộc component:

- Từ chối enqueue và ghi nhận send/enqueue failure.
- Block hoặc tạo backpressure lên pipeline/receiver nếu component hỗ trợ.
- Drop dữ liệu theo policy.
- Tạm dừng consumer để broker giữ dữ liệu trong retention.
- Tăng consumer/Collector capacity nếu backend và partition cho phép.

Không phải mọi queue đều có cùng overflow behavior. Kiểm tra đúng exporter, storage extension hoặc broker receiver version. Nếu chọn block để tránh drop, hãy đánh giá nguy cơ làm chậm OTLP receiver và ảnh hưởng ứng dụng upstream.

## 11. Retry, timeout và shutdown

Retry cần có backoff để tránh tạo retry storm khi backend phục hồi chậm. `max_elapsed_time` hoặc giới hạn tương đương xác định khoảng thời gian exporter tiếp tục retry một phần tử. Khi hết thời hạn, dữ liệu có thể bị loại khỏi queue tùy implementation.

Timeout quá ngắn tạo lỗi giả khi backend tải cao; timeout quá dài làm queue bị giữ và tiêu tốn tài nguyên. Cần điều chỉnh cùng với batch size, queue capacity và thời gian outage mục tiêu.

Khi ứng dụng Java/Spring Boot shutdown:

- Dừng nhận công việc mới theo lifecycle ứng dụng.
- Gọi `forceFlush()`/shutdown trên provider do ứng dụng sở hữu nếu SDK hỗ trợ.
- Chờ exporter hoàn tất trong shutdown grace period.
- Không giả định in-memory SDK queue sẽ sống qua process restart.
- Nếu dùng Java agent hoặc starter, theo lifecycle được integration quản lý; không tự đóng global provider tùy tiện.

Collector cũng cần shutdown grace period phù hợp để flush queue và đóng storage an toàn. Persistent queue giúp phục hồi sau restart, nhưng không thay thế shutdown có kiểm soát.

## 12. Chọn cơ chế theo yêu cầu

| Yêu cầu | Cơ chế nên xem xét |
|---|---|
| Hấp thụ burst vài giây, chấp nhận mất khi process chết | In-memory queue |
| Chống Collector restart và outage backend trong vài phút/giờ | Persistent queue trên volume bền vững |
| Cần replay dữ liệu trong retention, scale producer/consumer độc lập | Message broker |
| Cần đường đi đơn giản, ít vận hành | RAM queue hoặc persistent queue tùy durability cần thiết |
| Nhiều hệ thống downstream tiêu thụ cùng telemetry | Message broker hoặc Collector fan-out có kiểm soát |
| Tail sampling ở nhiều gateway | Trace-aware routing đến gateway stateful; broker partitioning phải giữ cùng Trace ID nếu dùng làm tầng trung gian |

Một kiến trúc có thể kết hợp các lớp: SDK batch queue trong RAM để giảm overhead, Collector persistent queue để chống restart, rồi broker để decouple nhiều consumer. Mỗi lớp cần có capacity và acknowledgement rõ ràng; thêm nhiều queue mà không đo lường có thể chỉ làm tăng latency và khó xác định dữ liệu đang nằm ở đâu.

## 13. Quan sát độ tin cậy của đường xuất

Theo dõi cả trạng thái queue và kết quả export, không chỉ backend ingestion:

- Queue size, queue capacity và tỷ lệ queue utilization.
- Số enqueue failures, dropped items và send failures.
- Retry count, retry duration và exporter request latency.
- Disk usage, I/O latency, storage compaction và file_storage errors.
- Broker topic lag, consumer lag, partition skew, under-replicated partitions và retention headroom.
- Collector memory, CPU, restarts và receiver accepted/refused data.
- Thời gian từ event timestamp đến thời điểm backend ingest.

Tên internal metrics thay đổi theo Collector version và exporter. Dùng telemetry của đúng binary để xác nhận tên metric và labels, sau đó đặt alert trước khi queue đạt 100% hoặc volume cạn.

## 14. Bảo mật dữ liệu trong queue và broker

Queue chứa telemetry trước khi dữ liệu được gửi đến backend. Do đó, queue file, persistent volume và broker topic đều là nơi lưu dữ liệu nhạy cảm tiềm tàng.

- Mã hóa volume hoặc filesystem theo policy của nền tảng.
- Dùng TLS/mTLS cho OTLP và kết nối broker.
- Dùng ACL/topic permissions và secret manager cho broker credentials.
- Giới hạn quyền đọc thư mục file_storage; không mount volume cho workload không liên quan.
- Đặt retention phù hợp; xóa dữ liệu hết hạn theo policy.
- Không ghi token, password hoặc payload nhạy cảm vào telemetry trước khi đưa vào queue.
- Bảo vệ backup, snapshot và persistent volume vì chúng có thể chứa bản sao telemetry cũ.

Redaction ở backend không xóa dữ liệu nhạy cảm đã nằm trong queue hoặc broker. Hãy sanitize trước khi enqueue và kiểm tra các bản sao lưu/retention khi xử lý sự cố rò rỉ.

## 15. Kiểm thử khả năng phục hồi

Một pipeline chỉ được coi là có durability khi đã thử nghiệm các failure mode quan trọng:

1. Tạm dừng backend trong thời gian ngắn, xác nhận retry và queue tăng.
2. Tắt Collector khi persistent queue có dữ liệu, restart cùng volume và xác nhận queue phục hồi.
3. Thay pod nhưng giữ PVC, xác nhận dữ liệu vẫn còn.
4. Mô phỏng disk gần đầy và xác nhận alert/overflow behavior.
5. Làm broker consumer dừng, xác nhận lag tăng và consumer có thể đọc tiếp trong retention.
6. Restart broker/replica theo kế hoạch và xác nhận replication/ack semantics.
7. Làm mất response sau khi backend commit để kiểm tra duplicate handling.
8. Tạo burst lớn hơn capacity để quan sát backpressure/drop behavior.
9. Shutdown ứng dụng có kiểm soát để kiểm tra force flush và thời gian chờ.
10. Xác minh trace/metric/log không bị duplicate hoặc mất ngoài mức chấp nhận.

Đo cả số record đầu vào, số record đầu ra, số bị drop và số duplicate. Một test chỉ thấy exporter retry thành công không chứng minh dữ liệu đã được lưu bền vững qua process/host failure.

## 16. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mất telemetry sau Collector restart | Chỉ dùng in-memory sending queue | Dùng persistent storage và volume bền vững nếu yêu cầu cần thiết |
| Persistent queue không phục hồi sau pod replacement | Dữ liệu nằm trong container layer/emptyDir hoặc PVC bị thay | Kiểm tra volume lifecycle và mount path |
| Queue tăng liên tục | Backend ingest chậm hơn tốc độ export | Tăng capacity có kiểm soát, scale backend/consumer hoặc giảm ingest |
| Disk đầy | Queue outage kéo dài hoặc sizing thấp | Alert sớm, capacity plan và overflow policy |
| Duplicate telemetry sau retry/replay | Acknowledgement bị mất hoặc consumer xử lý lại | Thiết kế at-least-once và kiểm tra idempotency/dedup downstream |
| Broker lag tăng | Consumer thiếu capacity, partition skew hoặc backend chậm | Scale consumer trong giới hạn partition và tối ưu downstream |
| Một số trace thiếu span sau broker | Partition key không giữ cùng trace hoặc routing sai | Dùng key theo Trace ID khi downstream cần trace locality |
| Ứng dụng chậm khi telemetry backend lỗi | Queue block hoặc export timeout ảnh hưởng request path | Điều chỉnh queue/backpressure và tách export khỏi thread nghiệp vụ |
| Retry liên tục nhưng không phục hồi | Endpoint/auth/TLS sai hoặc retry window hết | Kiểm tra lỗi gốc, credentials, endpoint và retry policy |

## Checklist thiết kế

- [ ] Xác định mức mất dữ liệu có thể chấp nhận và outage cần chịu đựng.
- [ ] Phân biệt SDK batch queue, Collector sending queue và broker queue.
- [ ] Không nhầm retry với durability.
- [ ] Chọn RAM, persistent queue hoặc broker theo failure domain.
- [ ] Nếu dùng file_storage, mount volume bền vững và riêng cho từng replica.
- [ ] Nếu dùng broker, cấu hình replication, acknowledgement, retention, partition key và ACL.
- [ ] Xác định at-most-once/at-least-once và chấp nhận khả năng duplicate.
- [ ] Sizing queue/volume/topic theo ingest rate, outage window và safety headroom.
- [ ] Cấu hình retry, timeout, backoff và shutdown grace period.
- [ ] Theo dõi queue utilization, dropped items, retries, disk usage và broker lag.
- [ ] Sanitize telemetry trước khi đưa vào queue hoặc broker.
- [ ] Kiểm thử restart, disk full, broker outage, backend outage và ambiguous acknowledgement.

Buffer trong RAM giúp hấp thụ burst nhưng không sống qua process failure; persistent queue giúp phục hồi sau restart khi volume còn nguyên; message broker bổ sung decoupling, retention và replay nhưng tăng độ phức tạp vận hành. Retry là cơ chế gửi lại, không phải nơi lưu dữ liệu. Để xây dựng đường xuất OpenTelemetry đáng tin cậy cho Java/Spring Boot, cần xác định rõ failure domain, acknowledgement semantics, capacity, overflow policy và cách xử lý duplicate ở từng tầng, rồi kiểm thử bằng các sự cố thực tế trước khi dựa vào cam kết durability.
