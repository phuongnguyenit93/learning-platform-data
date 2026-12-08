# Cấu hình Kafka exporter ở collector và Kafka receiver ở ingester

Kafka có thể đứng giữa collector tiếp nhận telemetry và Jaeger ingester để hấp thụ burst, tách tốc độ ghi của ứng dụng khỏi tốc độ xử lý của storage, đồng thời cho phép consumer đọc lại message khi cần phục hồi. Trong mô hình này, collector dùng Kafka exporter để gửi trace vào topic; ingester dùng Kafka receiver để đọc topic theo consumer group rồi chuyển span qua traces pipeline đến storage exporter.

Kafka là lớp truyền đệm và phân phối message, không tự thay thế trace storage của Jaeger. Jaeger Query Service vẫn cần backend lưu trace để tìm theo trace ID, service, operation và các điều kiện truy vấn khác. Vì vậy, phải thiết kế cả đường ghi vào Kafka, đường đọc từ Kafka, khả năng xử lý lại message và đường ghi cuối cùng vào storage.

Jaeger v2 sử dụng cấu hình theo mô hình OpenTelemetry Collector. Kafka exporter/receiver chỉ dùng được nếu distribution hoặc custom Collector build đang triển khai có đóng gói các component tương ứng. Tên component, field cấu hình và tính năng có thể thay đổi theo phiên bản; các ví dụ dưới đây minh họa cách kết nối và cần được xác minh với schema của image thực tế.

## 1. Kiến trúc collector → Kafka → ingester

Luồng cơ bản:

~~~text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP
          v
Collector gateway
  OTLP receiver
  processors
  Kafka exporter
          |
          | produce OTLP protobuf messages
          v
      Kafka topic
  partitions + replicas
          |
          | consume theo consumer group
          v
Jaeger v2 ingester
  Kafka receiver
  processors
  Jaeger storage exporter
          |
          v
    Trace storage
          |
          v
Jaeger Query Service / UI
~~~

Mỗi thành phần có trách nhiệm riêng:

- **Collector gateway:** nhận OTLP từ ứng dụng, xử lý các processor cần thiết và xuất trace vào Kafka.
- **Kafka exporter:** serialize trace theo encoding đã chọn và publish message vào topic.
- **Kafka:** lưu message trong thời gian retention của topic, phân phối theo partition và duy trì offset của consumer group.
- **Jaeger v2 ingester:** đọc message, giải mã thành telemetry data, áp dụng processor và gửi trace đến storage exporter.
- **Trace storage:** lưu dữ liệu theo mô hình backend đã cấu hình để Query Service có thể đọc.

Có thể chạy collector và ingester thành các deployment riêng, scale độc lập. Một collector gateway có thể gửi vào Kafka dùng chung; nhiều ingester trong cùng consumer group chia nhau partition. Query Service có thể chạy cùng Jaeger v2 deployment hoặc tách riêng tùy kiến trúc, nhưng phải đọc đúng storage mà ingester ghi.

## 2. Vì sao đặt Kafka giữa collector và ingester?

Nếu collector ghi trực tiếp vào storage, tốc độ ingest phụ thuộc khả năng xử lý của storage và exporter. Khi storage chậm hoặc có burst, queue trong collector có thể đầy, exporter retry kéo dài hoặc span bị từ chối.

Kafka tạo một lớp đệm bền vững hơn queue chỉ nằm trong RAM:

- **Hấp thụ burst:** producer có thể ghi message nhanh vào broker trong khi ingester xử lý dần.
- **Tách vòng đời:** collector và ingester có thể nâng cấp, scale hoặc khởi động lại độc lập.
- **Replay:** consumer group có thể đọc lại message trong retention nếu offset được đặt lại phù hợp.
- **Nhiều consumer group:** các hệ thống khác nhau có thể đọc cùng topic cho các mục đích độc lập, nếu thiết kế dữ liệu và quyền cho phép.
- **Backpressure rõ hơn:** consumer lag cho biết tốc độ xử lý đang chậm hơn tốc độ publish.

Kafka không loại bỏ mọi dạng mất dữ liệu. Nếu producer không retry hoặc message không được broker xác nhận, dữ liệu có thể không đến topic. Nếu topic hết retention trước khi ingester xử lý, message có thể bị xóa. Nếu consumer commit offset trước khi ghi storage thành công, lỗi ở bước sau có thể làm message không được đọc lại. Cần thiết kế delivery semantics và kiểm chứng theo phiên bản component.

## 3. Chọn topic và partition

Topic là nơi lưu các message trace. Tên topic nên ổn định, dễ nhận biết và phân biệt môi trường hoặc loại telemetry khi cần.

Ví dụ:

~~~text
observability-traces-prod
observability-traces-staging
observability-traces-dev
~~~

Không nên tạo một topic cho mỗi service nếu không có nhu cầu cách ly, quota hoặc lifecycle riêng. Quá nhiều topic/partition làm tăng overhead metadata và vận hành. Tách theo môi trường thường hữu ích hơn khi production cần retention, quyền truy cập và failure domain riêng.

### Partition ảnh hưởng đến throughput và thứ tự

Kafka chia topic thành partition để consumer có thể xử lý song song. Trong một consumer group, mỗi partition tại một thời điểm được gán cho tối đa một consumer. Vì vậy:

- Số partition giới hạn mức song song đọc trong một consumer group.
- Thêm ingester replica chỉ tăng throughput khi còn partition để phân phối.
- Số partition quá lớn làm tăng chi phí metadata, file handle và rebalance.
- Thứ tự message chỉ được bảo đảm trong cùng partition, không phải toàn topic.

Với trace phân tán, việc các span của cùng trace đi đến cùng partition có thể giúp giữ locality và hỗ trợ xử lý theo trace. Một số Kafka exporter hỗ trợ tùy chọn phân partition theo trace ID, nhưng phải xác minh component/version có hỗ trợ và hiểu rõ semantics. Nếu không, span của một trace có thể nằm ở các partition khác nhau; tail sampling hoặc xử lý cần toàn trace sẽ cần cơ chế routing khác.

### Ước lượng partition

Không chọn partition chỉ theo số replica ingester. Hãy đo:

- Số message mỗi giây và kích thước message.
- Throughput đọc/ghi của broker và network.
- Khả năng xử lý mỗi ingester replica.
- Số consumer group cần dùng.
- Giới hạn rebalance và thời gian phục hồi khi consumer dừng.

Ví dụ, nếu một ingester xử lý ổn định 5.000 message/s và peak topic là 20.000 message/s, cần tối thiểu khoảng bốn partition để có đủ mức song song lý thuyết cho bốn consumer. Thực tế cần headroom vì message size, storage latency, batch và rebalance ảnh hưởng throughput. Đây chỉ là ước lượng; benchmark mới xác định được con số phù hợp.

## 4. Cấu hình Kafka exporter ở collector

Kafka exporter nhận trace từ traces pipeline của collector và publish vào topic. Với mô hình Jaeger/OTel end-to-end, hai phía cần thống nhất encoding. `otlp_proto` là lựa chọn thường dùng để truyền dữ liệu theo định dạng OTLP protobuf, nếu exporter và receiver của bản build hỗ trợ.

Ví dụ cấu hình minh họa cho collector:

~~~yaml
exporters:
  kafka/traces:
    brokers:
      - kafka-0.kafka.svc:9092
      - kafka-1.kafka.svc:9092
      - kafka-2.kafka.svc:9092
    topic: observability-traces-prod
    encoding: otlp_proto
    producer:
      compression: snappy
      max_message_bytes: 1000000

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka/traces]
~~~

Đây là ví dụ cấu trúc; tên field producer, compression, message size và cách khai báo queue/retry phải đối chiếu với Kafka exporter version trong distribution. Nếu component không nhận một field, collector có thể từ chối cấu hình khi khởi động.

### Các thiết lập cần hiểu

| Thiết lập | Vai trò | Câu hỏi khi cấu hình |
|---|---|---|
| `brokers` | Danh sách bootstrap broker | DNS/service và port có truy cập được từ collector không? |
| `topic` | Topic nhận trace | Topic đã tồn tại hoặc producer có quyền tạo chưa? |
| `encoding` | Định dạng message | Ingester receiver có cùng encoding không? |
| `compression` | Nén message trước khi gửi | CPU nén có đáng đổi lấy network/storage giảm không? |
| `max_message_bytes` | Giới hạn kích thước message | Có tương thích giới hạn broker/topic không? |
| producer acknowledgements | Mức broker xác nhận publish | Có cần xác nhận từ leader hay replica theo durability policy? |
| sending queue | Buffer trước khi exporter gửi | Dung lượng RAM và hành vi khi đầy ra sao? |
| retry on failure | Thử gửi lại khi lỗi tạm thời | Thời gian retry có nhỏ hơn thời gian message được giữ ở queue không? |

Không dùng một giá trị message size hoặc queue size theo ví dụ mà chưa đo. Trace lớn có nhiều span, events và attributes có thể tạo message vượt giới hạn broker. Cần thống nhất giới hạn ở exporter, broker, topic và receiver.

### Batch và queue

Batch processor có thể gom span thành các batch trước khi exporter gửi. Batch lớn giảm số lần publish nhưng tăng kích thước message và thời gian chờ. Batch nhỏ giảm độ trễ nhưng có thể tăng overhead request và số message.

Sending queue của exporter thường nằm trong bộ nhớ process, trừ khi component được cấu hình persistent queue. Kafka là buffer phía sau khi message đã publish thành công. Nếu collector restart trước khi message trong sending queue được publish, message chưa đến Kafka có thể mất khi queue không persistent.

Hãy phân biệt:

- Queue trong collector: đệm trước Kafka.
- Kafka topic: lưu message sau khi broker nhận.
- Queue/batch trong ingester: đệm sau khi Kafka receiver đọc.
- Storage write queue: đệm trước khi dữ liệu được ghi bền vững vào backend.

## 5. Cấu hình Kafka receiver ở Jaeger v2 ingester

Kafka receiver đọc topic bằng consumer group, giải mã message và tạo trace data cho traces pipeline. Consumer group ID phải ổn định giữa các replica thuộc cùng một nhóm ingester để Kafka phân phối partition và lưu offset chung.

Ví dụ receiver:

~~~yaml
receivers:
  kafka/traces:
    brokers:
      - kafka-0.kafka.svc:9092
      - kafka-1.kafka.svc:9092
      - kafka-2.kafka.svc:9092
    topic: observability-traces-prod
    group_id: jaeger-ingesters-prod
    client_id: jaeger-ingester
    encoding: otlp_proto
    initial_offset: earliest
~~~

Các field và giá trị hợp lệ phụ thuộc phiên bản Kafka receiver. `initial_offset` thường điều khiển vị trí bắt đầu khi consumer group chưa có committed offset; nó không có nghĩa mọi lần restart đều đọc lại từ đầu. Khi group đã có offset, hành vi tiếp tục phụ thuộc committed offset và cấu hình auto-commit/commit của receiver.

### Nối receiver vào traces pipeline

Ví dụ pipeline phía ingester:

~~~yaml
receivers:
  kafka/traces:
    brokers: [kafka-0.kafka.svc:9092]
    topic: observability-traces-prod
    group_id: jaeger-ingesters-prod
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
  batch:
    timeout: 2s
    send_batch_size: 2048

service:
  pipelines:
    traces:
      receivers: [kafka/traces]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Exporter `jaeger_storage_exporter` và cấu hình storage extension không được trình bày đầy đủ ở đây vì phụ thuộc backend cùng Jaeger v2 distribution. Cần khai báo storage backend theo schema được hỗ trợ và xác nhận ingester ghi vào đúng storage mà Query Service đọc.

Không đặt OTLP receiver trực tiếp cùng Kafka receiver trong một traces pipeline nếu điều đó làm dữ liệu đi vào storage theo hai đường ngoài ý muốn. Nếu ingester cần nhận nhiều nguồn, hãy quyết định rõ mỗi receiver có dùng chung processors/exporters hay cần pipeline riêng.

## 6. Đồng bộ encoding và schema giữa hai đầu

Collector exporter và ingester receiver phải hiểu cùng định dạng message. Nếu exporter ghi OTLP protobuf nhưng receiver được cấu hình giải mã Jaeger protobuf hoặc Zipkin JSON, message có thể bị từ chối hoặc giải mã lỗi.

Checklist encoding:

- Xác nhận exporter hỗ trợ encoding đã chọn.
- Xác nhận receiver hỗ trợ đúng encoding đó.
- Giữ cùng topic và schema trong suốt giai đoạn rollout.
- Kiểm tra version compatibility khi nâng Collector hoặc Jaeger.
- Thử trace có resource attributes, span events, links và status để bảo đảm không mất trường.

Kafka chỉ vận chuyển byte/message; nó không tự chuyển đổi semantic conventions hoặc chuẩn hóa span. Nếu cần đổi schema, dùng processor/transform ở một phía với kế hoạch tương thích rõ ràng. Tránh nâng producer và consumer không đồng bộ khi thay encoding hoặc format.

## 7. Consumer group, offset và scale ingester

Kafka consumer group cho phép nhiều ingester replica chia nhau đọc partition của topic. Tất cả replica trong cùng một logical ingester group phải dùng chung `group_id`. Nếu mỗi replica dùng một group ID khác nhau, mỗi replica có thể đọc toàn bộ topic, gây nhân bản dữ liệu vào storage.

Ví dụ:

~~~text
Topic: observability-traces-prod
Partitions: 0, 1, 2, 3

Consumer group: jaeger-ingesters-prod
  ingester-0 -> partition 0
  ingester-1 -> partition 1
  ingester-2 -> partition 2
  ingester-3 -> partition 3
~~~

Nếu chạy sáu ingester với bốn partition, hai consumer sẽ không được gán partition trong thời điểm đó. Tăng replica không làm tăng throughput khi partition là giới hạn. Ngược lại, nếu chỉ có một consumer nhưng nhiều partition, một process phải xử lý tất cả và có thể trở thành bottleneck.

### Offset và xử lý lại

Offset biểu thị vị trí consumer đã đọc trong partition. Khi consumer group khởi động lần đầu, `initial_offset` có thể chọn đọc từ đầu topic (`earliest`) hoặc chỉ đọc message mới (`latest`), tùy receiver hỗ trợ. Sau đó, committed offset quyết định vị trí tiếp tục.

Khi cần replay:

1. Xác định topic, partition và consumer group.
2. Ghi lại offset hiện tại và thời gian cần phục hồi.
3. Kiểm tra message vẫn còn trong retention.
4. Dùng consumer group replay riêng hoặc reset offset theo quy trình đã phê duyệt.
5. Đánh giá nguy cơ ghi duplicate trace vào storage.
6. Theo dõi consumer lag và storage write rate trong lúc replay.

Không reset offset của consumer group production tùy tiện. Việc này có thể làm đọc lại lượng lớn dữ liệu, tăng tải storage và tạo duplicate. Dùng group riêng để kiểm thử replay nếu mục tiêu là xác minh dữ liệu.

## 8. Delivery semantics và nguy cơ duplicate

Trong pipeline Kafka → storage, cần hiểu thời điểm consumer commit offset so với thời điểm storage exporter ghi thành công.

- Nếu offset được commit trước khi storage write thành công, message có thể không được đọc lại sau lỗi, gây mất dữ liệu.
- Nếu storage write thành công nhưng offset chưa commit, consumer restart có thể đọc lại message và tạo duplicate.
- Retry ở producer hoặc consumer cũng có thể tạo duplicate tùy cơ chế xác nhận và lỗi mạng.

Vì vậy, không mặc định toàn pipeline là exactly-once chỉ vì Kafka có replication hoặc consumer group. Thực tế thường cần chấp nhận at-least-once hoặc semantics theo receiver/exporter cụ thể, rồi thiết kế để duplicate không gây ảnh hưởng ngoài dự kiến.

Kiểm tra tài liệu component về:

- Khi nào offset được commit.
- Auto-commit hay commit sau khi downstream xử lý.
- Batch được xác nhận theo từng message hay theo partition offset.
- Hành vi khi một batch có message lỗi.
- Retry có thể lặp lại write hay không.
- Storage có cơ chế xử lý duplicate theo trace/span ID hay không.

Jaeger storage backend có thể không loại bỏ duplicate theo cùng cách giữa các loại storage. Không coi trace ID là bảo đảm idempotency cho mọi thao tác ghi.

## 9. Bảo mật kết nối Kafka

Kafka topic chứa trace có thể mang tên service, URL, exception, SQL metadata và thuộc tính nghiệp vụ. Cần bảo vệ dữ liệu khi truyền và khi lưu.

Các cấu hình bảo mật thường gồm:

- TLS để mã hóa kết nối collector/ingester đến broker.
- SASL/SCRAM hoặc cơ chế xác thực được Kafka cluster hỗ trợ.
- ACL giới hạn producer chỉ ghi topic được cấp.
- ACL giới hạn consumer chỉ đọc topic và group được cấp.
- Secret riêng theo môi trường.
- NetworkPolicy giới hạn Pod nào có thể kết nối broker.
- Rotation credential và kiểm tra certificate expiry.

Ví dụ minh họa phần auth, cần thay bằng schema của Kafka exporter/receiver đang dùng:

~~~yaml
auth:
  tls:
    ca_file: /etc/kafka/tls/ca.crt
    cert_file: /etc/kafka/tls/client.crt
    key_file: /etc/kafka/tls/client.key
  sasl:
    mechanism: SCRAM-SHA-512
    username: KAFKA_USERNAME
    password: KAFKA_PASSWORD
~~~

Không commit credential thật vào YAML hoặc log. Dùng Kubernetes Secret/secret manager, mount với quyền đọc tối thiểu và tránh in giá trị secret khi debug cấu hình.

## 10. Retention Kafka và retention trace storage là hai chính sách khác nhau

Kafka retention quyết định message còn trong topic bao lâu. Trace storage retention quyết định trace đã được ingester ghi vào backend còn truy vấn được trong bao lâu.

| Chính sách | Áp dụng ở | Mục đích |
|---|---|---|
| Kafka topic retention | Broker/topic | Giữ message đủ lâu để consumer xử lý hoặc replay |
| Trace storage retention | Elasticsearch/OpenSearch/Cassandra hoặc backend khác | Giữ trace để Jaeger Query Service tìm kiếm |
| Collector sending queue | Collector process hoặc persistent queue | Chờ gửi message vào Kafka khi broker tạm thời lỗi |

Kafka retention phải dài hơn khoảng gián đoạn consumer dự kiến cộng thời gian phát hiện và phục hồi, có thêm headroom. Nếu ingester dừng lâu hơn retention, message cũ có thể bị xóa trước khi consumer đọc.

Trace storage retention có thể dài hơn hoặc ngắn hơn Kafka retention tùy mục tiêu. Sau khi ingester đã ghi trace thành công, message Kafka có thể hết hạn mà trace vẫn còn trong storage. Ngược lại, nếu consumer chưa xử lý message trước khi Kafka xóa, trace chưa bao giờ xuất hiện trong storage.

## 11. Sizing topic và broker

Dung lượng Kafka cần dựa trên byte rate thực tế, retention topic và replication factor.

~~~text
topic_bytes_per_day =
  measured_kafka_bytes_per_second × 86.400

topic_capacity =
  topic_bytes_per_day × retention_days × replication_factor
~~~

Đây là ước lượng cơ bản. Cần cộng overhead segment/index, filesystem reserve, compaction nếu dùng, và headroom cho rebalance/replay. Dùng byte rate đo tại broker hoặc producer, không lấy số span nhân với kích thước trung bình chưa tính serialization/compression.

Ví dụ, nếu producer gửi trung bình 8 MB/s và topic giữ 2 ngày:

~~~text
8 MB/s × 86.400 × 2 ≈ 1.382.400 MB
                       ≈ 1,38 TB trước replication
~~~

Với replication factor 3, dung lượng bản sao thô xấp xỉ 4,15 TB trước overhead và headroom. Peak traffic có thể cao hơn nhiều so với trung bình, nên cần đo và dự phòng theo burst.

Ngoài disk, theo dõi network throughput, broker CPU, request handler idle, partition leadership, under-replicated partitions và disk latency. Broker còn đủ disk nhưng network hoặc controller quá tải vẫn có thể làm producer/consumer timeout.

## 12. Theo dõi consumer lag và sức khỏe pipeline

Consumer lag là khoảng cách giữa offset mới nhất của partition và offset consumer group đã xử lý/commit. Lag tăng liên tục cho biết consumer không theo kịp tốc độ producer hoặc consumer đang lỗi.

Theo dõi:

- Records/bytes in per second theo topic.
- Records/bytes out per second theo consumer group.
- Consumer lag theo partition và tổng lag.
- Rebalance count và thời gian rebalance.
- Fetch/request latency, commit failures và decode errors.
- Broker disk usage, under-replicated partitions và ISR changes.
- Collector exporter queue size, send failures và retry.
- Ingester receiver accepted/refused spans.
- Storage exporter failures, queue size và write latency.
- Trace availability delay từ lúc request đến lúc query được.

Không chỉ xem tổng lag. Một partition có lag rất cao trong khi partition khác gần bằng không có thể là dấu hiệu phân bố key không đều hoặc consumer bị kẹt trên một partition.

Tên metric cụ thể phụ thuộc Kafka broker, exporter/receiver và telemetry endpoint. Xác minh metric có trong bản đang chạy; không giả định tên metric giống nhau giữa các version.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Collector không publish được | Broker DNS/network, TLS/SASL, ACL hoặc topic sai | Xem exporter log, kết nối broker và quyền producer |
| Kafka có message nhưng Jaeger không thấy trace | Receiver sai topic/group/encoding hoặc Query đọc storage khác | Kiểm tra consumer, decode log và storage/query config |
| Consumer lag tăng liên tục | Ingester chậm, storage chậm, ít partition hoặc rebalance | Đo throughput theo partition, CPU và storage write latency |
| Ingester báo decode error | Encoding không khớp hoặc message không phải OTLP trace | So sánh exporter/receiver encoding và kiểm tra payload mẫu |
| Message hết hạn trước khi xử lý | Kafka retention ngắn hơn outage/lag | Tăng retention sau khi tính dung lượng và phục hồi consumer |
| Trace bị duplicate | Offset commit/retry và storage write không đồng bộ | Kiểm tra commit timing, replay và backend behavior |
| Một số trace thiếu span | Partition routing, sampling, export lỗi hoặc context propagation | Kiểm tra trace ID, partition key và span ở từng service |
| Tăng ingester replica không giảm lag | Partition ít hơn replica hoặc storage là bottleneck | So sánh số partition, consumer assignment và storage metrics |
| Producer timeout khi broker vẫn sống | Broker overload, network, request size hoặc replica ack chậm | Kiểm tra broker request latency, disk/network và message size |
| Replay làm storage tăng tải | Đọc lại lượng lớn message trong giờ cao điểm | Dùng group riêng, giới hạn replay rate và theo dõi backend |

### Trình tự điều tra trace không xuất hiện

1. Ghi trace ID, service, environment và thời điểm request.
2. Kiểm tra ứng dụng có export OTLP đến collector không.
3. Kiểm tra collector receiver nhận span và Kafka exporter publish thành công.
4. Xác nhận message nằm trong đúng topic và partition.
5. Kiểm tra consumer group của ingester có assignment và lag giảm không.
6. Kiểm tra receiver encoding/decode và accepted/refused telemetry.
7. Kiểm tra storage exporter có ghi thành công.
8. Xác nhận Query Service đọc đúng storage và trace còn trong retention.

Trace ID có trong log ứng dụng chưa chứng minh message đã được publish vào Kafka. Kafka có message chưa chứng minh ingester đã ghi vào storage. Phải xác nhận từng chặng để khoanh vùng chính xác.

## 14. Thực hành local: publish và consume trace

Một bài thử local nên bắt đầu với topic riêng, consumer group riêng và storage không chứa dữ liệu production.

### Bước 1: chuẩn bị topic

Tạo topic thử nghiệm, ví dụ `jaeger-traces-lab`, với số partition nhỏ và replication phù hợp môi trường. Xác nhận collector có quyền produce và ingester có quyền consume.

### Bước 2: cấu hình collector

Đặt OTLP receiver để nhận trace từ ứng dụng và Kafka exporter để publish vào topic. Dùng encoding được receiver hỗ trợ, thường là OTLP protobuf. Gửi một request thử và kiểm tra producer metrics/log.

### Bước 3: cấu hình ingester

Đặt Kafka receiver đọc cùng broker, topic, encoding và consumer group. Nối receiver vào traces pipeline có storage exporter đã cấu hình. Xác nhận component Kafka receiver thực sự có trong Jaeger v2 image.

### Bước 4: kiểm tra message và consumer

Kiểm tra topic có message, consumer group có partition assignment và lag giảm sau khi ingester xử lý. Tránh dump payload trace thật vào terminal nếu có dữ liệu nhạy cảm.

### Bước 5: xác minh trong Jaeger

Tìm trace bằng trace ID hoặc service/operation. Mở trace và xác nhận resource attributes, span events, links và status được giữ sau quá trình serialize/deserialize.

### Bước 6: thử tình huống phục hồi

Trong môi trường lab:

- Dừng ingester tạm thời trong khi collector vẫn publish.
- Quan sát lag tăng.
- Khởi động lại ingester và quan sát lag giảm.
- Xác nhận trace được ghi vào storage.
- Thử consumer group riêng để replay một phần dữ liệu.
- Quan sát duplicate và cách backend hiển thị.

Không thử reset offset hoặc dừng broker trên production chỉ để học. Bài thử nên dùng topic, group và storage tách biệt.

## 15. Triển khai trên Kubernetes

Trong Kubernetes, collector gateway, Kafka broker và Jaeger v2 ingester thường được triển khai thành các workload riêng. Ví dụ bố trí logic:

~~~text
Namespace observability
  Deployment: otel-collector-gateway
      |
      v
  StatefulSet/managed Kafka
      |
      v
  Deployment: jaeger-ingester
      |
      v
  Storage Service

  Deployment: jaeger-query
      |
      v
  Ingress / Jaeger UI
~~~

Các điểm cần cấu hình:

- Service DNS của broker và port nội bộ.
- Secret TLS/SASL cho collector và ingester.
- ACL topic và consumer group.
- Resource requests/limits cho collector và ingester.
- Pod disruption budget và rolling update strategy.
- Readiness/liveness probe phù hợp.
- Persistent volume và replication cho Kafka nếu tự vận hành broker.
- NetworkPolicy chỉ cho phép workload cần thiết kết nối.
- Autoscaling dựa trên consumer lag và throughput, không chỉ CPU.

Nếu Kafka chạy ngoài cluster, kiểm tra DNS, TLS hostname verification, route và firewall từ Pod. Không dùng localhost trong cấu hình Pod để trỏ đến Kafka broker ở Pod khác.

### Scale collector và ingester độc lập

Collector gateway có thể scale theo OTLP ingest rate và Kafka producer throughput. Ingester scale theo partition count, consumer lag và storage capacity. Nếu ingester scale quá nhanh, rebalance có thể làm lag tăng tạm thời; nếu storage đã là bottleneck, thêm consumer chỉ tăng queue ở phía sau.

Khi cập nhật Deployment, giữ consumer group ID ổn định để các replica tiếp tục cùng một group. Thay group ID có thể khiến consumer đọc lại theo initial offset và tạo một luồng đọc mới.

## 16. Những quyết định cần ghi lại trước production

| Quyết định | Giá trị cần xác định |
|---|---|
| Topic naming | Tên theo environment và loại telemetry |
| Partition count | Theo throughput, consumer parallelism và rebalance |
| Replication factor | Theo durability và số broker/failure domain |
| Producer acknowledgement | Mức xác nhận cần thiết cho durability |
| Encoding | Cùng format giữa exporter và receiver |
| Compression | Cân bằng CPU và network/disk |
| Message size | Tương thích exporter, broker, topic và consumer |
| Consumer group | Ổn định cho một logical ingester deployment |
| Initial offset | Hành vi khi group chưa có committed offset |
| Offset commit | Thời điểm commit so với storage write |
| Topic retention | Đủ dài cho outage và replay |
| Storage retention | Theo nhu cầu tìm kiếm trace |
| Authentication/ACL | Producer và consumer quyền tối thiểu |
| Monitoring | Lag, throughput, retry, decode và storage failures |
| Recovery | Replay, duplicate handling và runbook |

Ghi rõ owner cho topic, ACL, retention, broker, collector và ingester. Nếu không có người chịu trách nhiệm cho consumer lag hoặc dung lượng topic, Kafka buffer có thể âm thầm đầy trước khi nhóm ứng dụng nhận ra trace không còn xuất hiện trong Jaeger.

## 17. Nguyên tắc cần nhớ

- Kafka exporter ở collector publish trace; Kafka receiver ở ingester consume trace và chuyển vào storage pipeline.
- Kafka là buffer/transport, không phải trace storage mà Jaeger Query Service truy vấn.
- Exporter và receiver phải thống nhất topic, encoding và schema.
- Consumer replicas cùng một logical ingester phải dùng chung consumer group ID; mỗi group khác có thể đọc lại toàn bộ topic.
- Partition quyết định mức song song của consumer group; tăng replica vượt số partition không tăng throughput.
- Kafka retention và trace storage retention là hai chính sách riêng.
- Offset commit, retry và storage write quyết định nguy cơ mất hoặc duplicate message.
- Theo dõi consumer lag theo partition, exporter queue, receiver errors và storage write failures.
- TLS, SASL, ACL và Secret riêng bảo vệ dữ liệu trace trên đường truyền và trong broker.
- Xác minh Kafka components có trong Jaeger v2 distribution hoặc custom build trước khi triển khai.
- Thử replay, outage và scale trong môi trường lab; không reset offset production tùy tiện.

Mô hình collector → Kafka → Jaeger v2 ingester giúp hấp thụ burst và tách tốc độ tiếp nhận khỏi tốc độ lưu trace. Để vận hành đáng tin cậy, cần cấu hình exporter/receiver tương thích, chọn partition và consumer group đúng, đặt retention đủ cho thời gian phục hồi, kiểm soát offset/duplicate và giám sát lag đến tận storage. Khi từng chặng được xác minh bằng metric và trace thử, Kafka trở thành lớp đệm hữu ích mà không che khuất điểm nghẽn hoặc tạo cảm giác sai rằng message đã vào broker đồng nghĩa trace đã có thể truy vấn trong Jaeger.
