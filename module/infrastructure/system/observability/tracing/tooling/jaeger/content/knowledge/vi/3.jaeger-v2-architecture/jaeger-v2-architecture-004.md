# Vai trò ingester khi dữ liệu đi qua Kafka

Trong một hệ thống truy vết phân tán, ứng dụng tạo span liên tục trong khi backend lưu trữ có thể cần xử lý theo nhịp riêng. Nếu mọi collector đều ghi trực tiếp vào storage, một đợt tăng tải hoặc sự cố storage có thể nhanh chóng tạo áp lực ngược lên các ứng dụng. Kafka giúp tách khâu tiếp nhận trace khỏi khâu ghi dữ liệu: producer gửi span vào topic, còn một thành phần tiêu thụ đọc các message rồi ghi span vào storage. Thành phần đảm nhiệm phần tiêu thụ và ghi này thường được gọi là **ingester**.

Trong kiến trúc Jaeger, cần hiểu vai trò ingester theo phiên bản đang triển khai. Ở kiến trúc Jaeger thế hệ trước, Ingester là một service riêng đọc dữ liệu từ Kafka rồi ghi vào backend lưu trữ. Jaeger v2 dựa trên OpenTelemetry Collector và tổ chức chức năng bằng receiver, processor, exporter cùng extension. Vì vậy, vai trò ingester trong Jaeger v2 có thể được triển khai bằng một pipeline Collector nhận dữ liệu từ Kafka và xuất trace qua Jaeger storage exporter. Điều quan trọng là luồng dữ liệu và trách nhiệm của thành phần, không phải tên của một tiến trình độc lập.

## 1. Vì sao cần một ingester?

Trong luồng không dùng Kafka, ứng dụng hoặc OpenTelemetry Collector gửi OTLP trực tiếp đến Jaeger. Thành phần tiếp nhận xử lý span rồi chuyển đến storage. Mô hình này đơn giản và phù hợp với nhiều triển khai, nhưng khâu tiếp nhận và khâu ghi storage gắn với nhau hơn: khi storage chậm, hàng đợi trong collector có thể tăng, retry kéo dài hoặc dữ liệu bị loại bỏ nếu bộ đệm đầy.

Khi đưa Kafka vào giữa, producer có thể xác nhận đã ghi message vào broker trước khi ingester xử lý và ghi storage. Kafka trở thành vùng đệm bền vững trong khoảng retention được cấu hình. Nhờ đó:

- Producer và ingester có thể mở rộng độc lập theo tải.
- Một đợt tăng lưu lượng ngắn có thể được hấp thụ bởi lượng dữ liệu đang chờ trong topic.
- Ingester có thể tạm dừng hoặc khởi động lại trong khi Kafka vẫn giữ message chưa hết hạn.
- Có thể vận hành nhiều consumer trong cùng consumer group để chia tải.
- Việc theo dõi consumer lag giúp phát hiện sớm khi tốc độ ghi storage không theo kịp tốc độ tiếp nhận.

Kafka không tự thay thế storage truy vấn trace. Kafka giữ message để truyền, đệm và phục hồi trong một khoảng thời gian; storage của Jaeger giữ dữ liệu theo mô hình truy vấn và retention riêng. Jaeger Query và UI thường đọc trace từ storage, không dùng topic Kafka như một kho trace để người dùng truy vấn trực tiếp.

## 2. Luồng dữ liệu qua Kafka

Một luồng điển hình gồm ứng dụng, collector tiếp nhận, Kafka, ingester và storage:

```mermaid
flowchart LR
    A[Ứng dụng và OpenTelemetry SDK] -->|OTLP| B[Collector tiếp nhận]
    B --> C[Kafka exporter]
    C --> D[(Kafka topic)]
    D --> E[Kafka receiver trong ingester pipeline]
    E --> F[Processors]
    F --> G[Jaeger storage exporter]
    G --> H[(Jaeger trace storage)]
    H --> I[Jaeger Query và UI]
```

Mỗi phần có trách nhiệm riêng:

| Thành phần | Vai trò | Điểm cần theo dõi |
|---|---|---|
| Ứng dụng / OpenTelemetry SDK | Tạo span và gửi OTLP | Số span được tạo, lỗi export, sampling và context propagation |
| Collector tiếp nhận | Nhận OTLP, xử lý ban đầu và gửi message đến Kafka | Receiver throughput, queue, retry, lỗi Kafka exporter |
| Kafka producer/exporter | Đóng gói trace data và ghi vào topic | Lỗi publish, thời gian xác nhận, retry và partition distribution |
| Kafka broker/topic | Lưu message trong thời hạn cấu hình, phân phối cho consumer | Disk, replication, partition, request latency và retention |
| Ingester / Kafka consumer | Đọc message, giải mã, xử lý và gửi span đến storage | Consumer lag, tốc độ consume, lỗi decode và lỗi export storage |
| Jaeger storage | Lưu trace để truy vấn | Dung lượng, latency ghi/đọc, lỗi backend và retention |
| Jaeger Query/UI | Tìm kiếm và hiển thị trace | Query latency, lỗi truy vấn và độ mới của dữ liệu |

Kafka tạo ra một ranh giới bất đồng bộ. Producer có thể đã ghi thành công message trong khi trace chưa xuất hiện trong Jaeger UI vì ingester còn đang xử lý hoặc storage chưa ghi xong. Khi điều tra độ trễ hiển thị, cần xem cả thời gian chờ trong Kafka và thời gian ghi storage.

## 3. Phân biệt Collector, Ingester và Query

Các thành phần có thể cùng chạy trong một cụm nhưng có mục đích khác nhau:

- **Collector tiếp nhận** nhận telemetry từ ứng dụng. Trong mô hình Kafka, collector thường có OTLP receiver và Kafka exporter.
- **Ingester** tiêu thụ dữ liệu từ Kafka, giải mã payload, áp dụng processor cần thiết và ghi trace vào storage. Trong Jaeger v2, vai trò này có thể là một Collector instance với Kafka receiver và Jaeger storage exporter.
- **Query service** phục vụ tìm kiếm trace trong storage và cung cấp dữ liệu cho Jaeger UI. Query không có nhiệm vụ tiêu thụ topic để ghi trace.
- **Storage** là nơi lưu dữ liệu phục vụ truy vấn. Kafka và trace storage có mục đích, định dạng truy cập và chính sách retention khác nhau.

Ở kiến trúc Jaeger cũ, `jaeger-ingester` là tên một service chuyên biệt trong mô hình Kafka. Khi chuyển sang Jaeger v2, hãy kiểm tra cấu hình và các component có trong bản phân phối Collector đang dùng. Không nên giả định rằng mọi bản dựng Jaeger v2 đều cung cấp cùng một lệnh chạy ingester độc lập như kiến trúc cũ. Thay vào đó, xác định rõ pipeline nào nhận Kafka và pipeline nào xuất sang storage.

## 4. Cấu hình pipeline minh họa

Ví dụ dưới đây minh họa cấu hình theo mô hình OpenTelemetry Collector: collector phía trước gửi trace đến Kafka; một pipeline khác tiêu thụ Kafka và ghi vào Jaeger storage. Tên component, encoding, các trường cấu hình và khả năng hỗ trợ cần được đối chiếu với phiên bản Collector/Jaeger v2 và bản phân phối thực tế đang triển khai.

### Collector tiếp nhận và ghi vào Kafka

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  kafka:
    brokers: ["kafka-0.kafka:9092", "kafka-1.kafka:9092"]
    topic: otel-traces
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka]
```

Collector này nhận OTLP qua gRPC hoặc HTTP, gom batch rồi gửi dữ liệu trace đã mã hóa theo encoding được chọn vào topic `otel-traces`. Producer và consumer phải thống nhất topic, encoding và cấu trúc payload. Nếu đổi encoding ở một phía mà không đổi phía còn lại, ingester có thể không giải mã được message.

### Pipeline đảm nhiệm vai trò ingester trong Jaeger v2

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Khai báo backend storage phù hợp với môi trường triển khai.

receivers:
  kafka:
    brokers: ["kafka-0.kafka:9092", "kafka-1.kafka:9092"]
    topic: otel-traces
    group_id: jaeger-v2-ingesters
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [kafka]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Đây là cấu hình khung để giải thích vai trò, không phải file triển khai hoàn chỉnh cho mọi backend. Phần khai báo storage phải được thay bằng cấu hình backend được hỗ trợ; bản dựng phải có Kafka receiver và Jaeger storage exporter; thông số Kafka như TLS, SASL, consumer group, offset và các giới hạn message phải phù hợp với cụm thực tế. Nếu Jaeger Query được chạy trong cùng bản dựng, cần cấu hình extension/query storage trỏ đến đúng backend đã khai báo.

Không nên sao chép nguyên cấu hình mẫu vào production mà chưa xác minh component và schema của phiên bản đang dùng. Các component Collector có thể khác nhau giữa bản dựng core, contrib và bản dựng Jaeger v2 tùy cách đóng gói.

## 5. Ingester xử lý message như thế nào?

Về mặt logic, ingester thực hiện một chuỗi công việc:

1. Tham gia consumer group và nhận assignment các partition của topic.
2. Đọc message theo offset của từng partition.
3. Giải mã payload theo encoding đã thống nhất với producer.
4. Chuyển dữ liệu thành trace data trong pipeline Collector.
5. Áp dụng processor được cấu hình, chẳng hạn memory limiter hoặc batch.
6. Gửi batch span đến Jaeger storage exporter.
7. Xác nhận tiến độ tiêu thụ theo cơ chế commit offset của receiver/client.

Việc ghi storage và commit offset cần được hiểu cùng nhau. Nếu consumer commit offset trước khi dữ liệu được ghi bền vững, một lỗi xảy ra sau đó có thể khiến message không được đọc lại. Nếu consumer chỉ commit sau khi ghi storage thành công, lỗi giữa lúc ghi và lúc commit có thể khiến message được đọc lại và ghi trùng. Vì vậy, không nên mặc định luồng Kafka-to-storage cung cấp exactly-once end-to-end. Cần hiểu semantics của receiver, client, exporter và storage; thiết kế chấp nhận retry và khả năng trùng lặp.

Trong thực tế, nhiều pipeline telemetry hoạt động theo hướng at-least-once hoặc có thể phát sinh duplicate khi phục hồi. Storage và quy trình xử lý cần chịu được việc một span được gửi lại. Nếu backend hoặc ứng dụng downstream không có cơ chế chống trùng phù hợp, duplicate có thể làm kết quả truy vấn khó diễn giải hoặc làm tăng tài nguyên sử dụng.

## 6. Partition, consumer group và khả năng mở rộng

Kafka chia topic thành các partition. Trong một consumer group, mỗi partition tại một thời điểm được gán cho tối đa một consumer trong group. Vì vậy, số consumer xử lý song song hiệu quả thường bị giới hạn bởi số partition đang có dữ liệu.

Ví dụ topic có 12 partition và ingester group có 4 replica, mỗi replica có thể được gán khoảng 3 partition khi phân phối cân bằng. Nếu tăng lên 16 replica nhưng topic vẫn chỉ có 12 partition, ít nhất một số replica sẽ không có partition để xử lý. Tăng replica không tự động tăng throughput nếu số partition, tốc độ broker hoặc storage là nút thắt.

Với trace, cần cân nhắc cách phân phối message. Một trace có thể chứa nhiều span được xuất trong nhiều batch. Nếu các span cùng trace bị phân tán ngẫu nhiên trên nhiều partition và consumer, một processor cần quan sát toàn bộ trace có thể chỉ nhìn thấy một phần dữ liệu. Điều này đặc biệt quan trọng với tail sampling hoặc xử lý cần nhóm span theo trace.

Khi yêu cầu các span cùng trace được xử lý cùng một nơi, hãy thiết kế partition key hoặc routing dựa trên trace ID nếu exporter và hạ tầng cho phép. Cần kiểm tra cách component Kafka thực sự chọn partition; không nên giả định rằng mọi exporter mặc định dùng trace ID làm key. Kafka chỉ bảo đảm thứ tự trong từng partition, không bảo đảm thứ tự toàn cục giữa các partition.

Với tail sampling, các span của cùng trace phải được gom về cùng sampler trong thời gian chờ. Có thể cần routing theo trace ID trước processor tail sampling hoặc một lớp collector chuyên trách. Nếu triển khai nhiều ingester replica mà mỗi replica chỉ nhận một phần span của trace, sampler có thể quyết định dựa trên dữ liệu thiếu. Hãy kiểm thử phân phối tải và hành vi khi scale hoặc rebalance.

## 7. Backpressure, retry và phục hồi

Kafka tạo bộ đệm nhưng không loại bỏ backpressure. Nếu ingester ghi storage chậm hơn tốc độ producer, consumer lag sẽ tăng. Khi lag tiếp tục tăng, topic có thể tích lũy dữ liệu đến giới hạn dung lượng hoặc retention. Nếu storage mất kết nối, consumer có thể retry hoặc tạm dừng; cách xử lý cụ thể phụ thuộc cấu hình và component.

Một số nguyên tắc vận hành:

- Theo dõi tốc độ publish và consume, consumer lag theo partition, tuổi của message cũ nhất và dung lượng còn lại của broker.
- Cấu hình retry có giới hạn và backoff phù hợp; tránh retry dồn dập làm tăng tải lên storage đang lỗi.
- Cấp bộ nhớ cho ingester dựa trên kích thước batch, tốc độ dữ liệu và thời gian storage bị chậm. Dùng memory limiter để giảm nguy cơ tiến trình bị OOM.
- Đặt batch size và timeout cân bằng giữa throughput, độ trễ hiển thị và kích thước message.
- Xác định rõ hành vi khi một message không giải mã được hoặc một batch ghi thất bại; cần log, metric và quy trình xử lý lỗi có thể quan sát.
- Cân nhắc dead-letter topic hoặc vùng cách ly nếu pipeline và hạ tầng hỗ trợ, để một message lỗi không làm tắc toàn bộ luồng.
- Đặt retention Kafka đủ dài để chịu được thời gian bảo trì hoặc sự cố storage dự kiến, nhưng không xem retention là bản sao lưu dài hạn.

Nếu ingester bị dừng trong lúc storage bảo trì, Kafka có thể giữ dữ liệu chưa hết hạn. Khi ingester hoạt động trở lại, nó tiếp tục đọc theo offset. Tuy nhiên, nếu thời gian gián đoạn vượt retention, message cũ có thể bị xóa trước khi được tiêu thụ. Cần lập kế hoạch phục hồi dựa trên tốc độ tiêu thụ thực tế và khoảng thời gian lưu message.

## 8. Sampling và dữ liệu bị mất

Sampling có thể diễn ra trước Kafka hoặc trong pipeline phía ingester. Head sampling ở SDK hoặc collector tiếp nhận quyết định sớm trace nào được gửi. Những trace không được chọn sẽ không xuất hiện trong topic; ingester không thể khôi phục span chưa từng được publish.

Tail sampling cần quan sát đủ span trước khi quyết định. Nếu tail sampling đặt ở phía ingester, phải bảo đảm các span của cùng trace đến đúng sampler và nằm trong khoảng decision wait. Nếu span bị phân tán giữa các consumer, bị trễ quá lâu hoặc đến sau khi sampler đã đưa ra quyết định, trace có thể thiếu span hoặc quyết định sampling không chính xác.

Khi người dùng không tìm thấy trace, hãy phân biệt các điểm có thể làm dữ liệu biến mất:

1. SDK không tạo span, không export hoặc head sampling loại bỏ trace.
2. Collector tiếp nhận không ghi được message vào Kafka.
3. Message hết retention hoặc topic bị cấu hình sai.
4. Ingester không đọc được partition, consumer group mất quyền hoặc offset không đúng.
5. Payload sai encoding hoặc message bị loại bỏ trong processor.
6. Jaeger storage exporter lỗi, storage từ chối ghi hoặc dữ liệu chưa được ghi bền vững.
7. Query đang đọc backend khác, sai khoảng thời gian hoặc trace đã hết retention trong storage.

Không nên kết luận “Kafka đã nhận message nên trace chắc chắn có trong Jaeger”. Cần kiểm tra lần lượt producer acknowledgement, topic/partition, consumer lag, log lỗi ingester, exporter và trạng thái storage.

## 9. Bảo mật và độ tin cậy của Kafka

Trace có thể chứa attributes và events nhạy cảm. Kafka trở thành một nơi lưu telemetry bổ sung, vì vậy cần áp dụng kiểm soát truy cập và bảo mật tương ứng:

- Dùng TLS cho kết nối giữa producer, broker và consumer khi môi trường yêu cầu.
- Dùng SASL hoặc cơ chế xác thực được tổ chức hỗ trợ; cấp quyền tối thiểu cho producer ghi đúng topic và consumer đọc đúng topic/group.
- Bảo vệ dữ liệu trên đĩa và bản sao lưu theo chính sách của nền tảng.
- Đặt retention, replication factor và cấu hình replica phù hợp với mục tiêu phục hồi.
- Theo dõi tình trạng broker, ISR, dung lượng, lỗi xác thực và quyền truy cập.
- Không đưa mật khẩu, token hoặc dữ liệu cá nhân không cần thiết vào span attributes, baggage hay log lỗi.

Kafka replication giúp tăng khả năng sẵn sàng của message trong cụm, nhưng không thay thế backup và không bảo đảm dữ liệu còn tồn tại sau khi hết retention. Cần xem xét đồng thời độ bền của Kafka và độ bền của trace storage.

## 10. Vận hành trên Kubernetes

Trong Kubernetes, producer collector, Kafka broker, ingester và Jaeger storage có thể được triển khai thành các workload riêng. Mỗi thành phần nên được scale theo chỉ số phản ánh đúng nút thắt.

| Thành phần | Cách scale thường dùng | Chỉ số tham khảo |
|---|---|---|
| Collector tiếp nhận | Tăng replica theo lưu lượng OTLP | Request rate, exporter queue, CPU và memory |
| Kafka broker | Mở rộng broker và partition theo kế hoạch cụm | Disk, network, partition load, request latency |
| Ingester | Tăng replica trong cùng consumer group, trong giới hạn partition | Consumer lag, consume rate, CPU/memory, storage write latency |
| Trace storage | Mở rộng theo dung lượng và tốc độ ghi/đọc | Write latency, query latency, disk, rejection và compaction |
| Query/UI | Tăng replica theo tải truy vấn | Query latency, request rate và lỗi backend |

Các điểm cần chú ý khi triển khai:

- Dùng Kubernetes Service và DNS ổn định cho Kafka bootstrap và storage endpoint; không cấu hình ứng dụng phụ thuộc vào IP Pod cố định.
- Cấu hình readiness/liveness phù hợp. Readiness của ingester nên phản ánh khả năng tham gia xử lý; không nên restart liên tục chỉ vì storage tạm thời chậm nếu retry và backpressure đã được thiết kế.
- Đặt resource requests/limits và memory limiter cho collector/ingester dựa trên tải thực tế.
- Bảo đảm secret, certificate và quyền truy cập Kafka được cấp an toàn; xoay vòng credential có kế hoạch.
- Khi rolling update ingester, theo dõi consumer group rebalance và lag; tránh cập nhật đồng loạt khiến toàn bộ consumer ngừng xử lý lâu.
- Dùng autoscaling có cân nhắc partition count và storage capacity; tăng replica vượt số partition không tạo thêm mức song song hữu ích.
- Kiểm thử mất broker, mất storage, restart Pod và rebalance để xác minh message được tiếp tục xử lý trong retention.

## 11. Chẩn đoán sự cố theo từng chặng

| Triệu chứng | Vùng cần kiểm tra | Hướng xử lý |
|---|---|---|
| Ứng dụng gửi trace nhưng topic không có message | OTLP receiver và Kafka exporter | Kiểm tra endpoint OTLP, lỗi export, broker address, TLS/SASL và quyền ghi |
| Topic có message nhưng Jaeger không có trace mới | Kafka consumer/ingester | Kiểm tra group ID, partition assignment, offset, encoding và consumer lag |
| Consumer lag tăng liên tục | Ingester hoặc storage | So sánh consume rate với write latency; kiểm tra CPU, memory, batch và lỗi exporter |
| Ingester báo lỗi decode | Tương thích payload | Đối chiếu encoding, schema và phiên bản producer/consumer |
| Một partition lag cao hơn hẳn | Phân phối partition hoặc một consumer chậm | Kiểm tra key, kích thước message, assignment và tải storage |
| Trace có nhưng thiếu span | Sampling, routing hoặc lỗi xử lý | Kiểm tra head/tail sampling, partition key, span đến muộn và dropped spans |
| Trace xuất hiện trễ | Kafka backlog hoặc storage chậm | Đo tuổi message, consumer lag và thời gian ghi storage |
| Trace biến mất sau thời gian gián đoạn | Kafka retention hoặc storage retention | Kiểm tra offset, thời điểm message hết hạn và retention của từng backend |
| Trace có thể bị ghi trùng | Retry sau khi ghi thành công nhưng trước khi commit offset | Xem semantics commit và khả năng xử lý duplicate của storage/pipeline |

Một trình tự điều tra hữu ích là:

1. Tạo một trace thử nghiệm có trace ID đã biết và xác nhận ứng dụng gửi OTLP.
2. Kiểm tra collector tiếp nhận có publish thành công vào đúng topic hay không.
3. Tìm message trong topic hoặc dùng công cụ giám sát Kafka để xác nhận partition có dữ liệu mới.
4. Kiểm tra consumer group của ingester, partition assignment, offset và lag.
5. Đọc log ingester để tìm lỗi giải mã, processor, retry hoặc Jaeger storage exporter.
6. Kiểm tra storage có nhận và lưu trace; sau đó truy vấn trace ID trong đúng Jaeger Query/UI.
7. Nếu trace thiếu span, kiểm tra sampling và routing theo trace ID giữa các partition/consumer.

Khi có thể, đối chiếu timestamp và trace ID ở nhiều chặng. Điều này giúp xác định dữ liệu dừng ở producer, Kafka, ingester hay storage, thay vì chỉ nhìn một trạng thái “healthy” tổng quát.

## 12. Thực hành tốt

- Chỉ thêm Kafka khi cần tách tải, đệm dữ liệu, phục hồi hoặc mở rộng độc lập; với hệ thống nhỏ, đường OTLP trực tiếp có thể dễ vận hành hơn.
- Định nghĩa rõ topic, encoding, schema, consumer group và chính sách offset; đồng bộ cấu hình producer với consumer.
- Theo dõi consumer lag, tuổi message, tốc độ ghi storage và dropped spans như các chỉ số vận hành cốt lõi.
- Chọn partition count theo throughput dự kiến và mức song song cần thiết; cân nhắc partition key theo trace ID khi cần giữ các span cùng trace gần nhau.
- Kiểm thử tail sampling trong môi trường nhiều consumer; xác nhận một sampler có đủ span của trace trước khi ra quyết định.
- Đặt batch, memory limiter, retry và timeout phù hợp; tránh để bộ đệm trong bộ nhớ trở thành nơi giữ dữ liệu duy nhất.
- Thiết kế phục hồi với khả năng duplicate và giới hạn retention; không tuyên bố exactly-once nếu toàn bộ chuỗi không bảo đảm semantics đó.
- Dùng TLS, xác thực, ACL và secret management; giới hạn dữ liệu nhạy cảm trong telemetry.
- Kiểm thử broker outage, storage outage, rebalance, rolling update và khôi phục sau lag lớn.
- Giữ cấu hình Jaeger v2, Collector components và storage backend tương thích; xác minh component thực sự có trong bản dựng trước khi triển khai.

## 13. Tóm tắt

Ingester là vai trò tiêu thụ trace từ Kafka và ghi chúng vào Jaeger storage. Kafka tách producer khỏi storage writer, hấp thụ đợt tăng tải và cho phép consumer phục hồi trong thời hạn retention. Kafka không phải trace storage để Jaeger Query truy vấn trực tiếp; trace vẫn cần được ghi vào backend lưu trữ của Jaeger.

Trong kiến trúc Jaeger cũ, Ingester là service riêng. Trong Jaeger v2, vai trò tương đương có thể được xây dựng bằng pipeline OpenTelemetry Collector với Kafka receiver, processor và Jaeger storage exporter. Khi vận hành, cần chú ý encoding, offset, consumer group, partition, backpressure, retry, duplicate, sampling và retention. Theo dõi từng chặng từ OTLP đến Kafka, ingester, storage và query giúp xác định chính xác nơi trace bị chậm, thiếu hoặc mất.
