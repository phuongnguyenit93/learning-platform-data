# Kafka lag tăng, partition ngừng tiến và span lỗi lặp lại

Khi Jaeger v2 nhận trace qua Kafka, Kafka đóng vai trò buffer giữa tầng ingest và tầng ghi storage. Collector hoặc gateway publish record trace vào topic; các ingester trong cùng consumer group đọc partition rồi chuyển span vào Jaeger storage. Mô hình này hấp thụ burst và tách tốc độ nhận telemetry khỏi tốc độ ghi backend, nhưng cũng tạo thêm các điểm có thể nghẽn: producer, broker, partition assignment, consumer, retry, offset commit và storage.

Ba triệu chứng thường xuất hiện cùng nhau là consumer lag tăng, một hoặc nhiều partition không tiến offset, và một số span hoặc batch liên tục phát sinh lỗi. Chúng có thể liên quan nhưng không đồng nghĩa. Lag tăng cho biết consumer đang tụt lại so với log end offset; partition đứng yên cho biết consumer không tiến triển ở partition đó; span lỗi lặp lại có thể là lỗi tạm thời, lỗi dữ liệu cố định hoặc một poison pill đang chặn tiến trình.

Điều tra cần phân biệt tốc độ producer với tốc độ consumer, xác định partition cụ thể bị kẹt, tìm record/trace gây lỗi, rồi kiểm tra ranh giới ghi storage và commit offset. Không reset offset hoặc xóa topic trước khi biết record nào chưa được xử lý và khả năng replay còn lại.

## Kiến trúc ingest qua Kafka

Một topology phổ biến:

~~~mermaid
flowchart LR
    A["Ứng dụng / OTel SDK"] --> B["OTLP Collector gateway"]
    B -->|"Kafka exporter"| K[("Kafka topic: traces")]
    K --> P0["Partition 0"]
    K --> P1["Partition 1"]
    K --> P2["Partition 2"]
    P0 --> I1["Ingester A"]
    P1 --> I2["Ingester B"]
    P2 --> I3["Ingester C"]
    I1 --> S[("Jaeger storage")]
    I2 --> S
    I3 --> S
    S --> Q["Jaeger Query"]
~~~

Các vai trò:

- **Producer/gateway** nhận OTLP, xử lý processor rồi publish record vào topic.
- **Kafka broker** lưu record theo partition và replication policy.
- **Consumer group** chia partition cho các ingester.
- **Ingester** giải mã record, chuyển span sang storage exporter và commit offset.
- **Storage backend** lưu trace để Jaeger Query tìm kiếm.

Jaeger v2 dựa trên OpenTelemetry Collector. Kafka receiver/exporter thuộc hệ sinh thái Collector Contrib và không mặc nhiên có trong mọi Jaeger v2 binary. Cần xác nhận component catalog của image đang chạy. Một mô hình thường dùng là Collector Contrib riêng làm Kafka ingester rồi forward OTLP đến Jaeger v2 hoặc ghi qua storage component được hỗ trợ.

Kafka là buffer, không phải trace database. Jaeger Query thường đọc từ storage backend chứ không đọc trực tiếp Kafka. Vì vậy, consumer lag giảm về 0 chưa đủ chứng minh trace truy vấn được; cần xác nhận storage write và Query backend.

## Phân biệt producer throughput và consumer lag

### Producer throughput

Producer throughput là tốc độ dữ liệu được publish vào topic. Theo dõi ít nhất:

- Records in mỗi giây.
- Bytes in mỗi giây.
- Kích thước record và batch.
- Số lỗi gửi, retry và request latency.
- Phân bố record theo partition.

Một record Kafka có thể chứa một batch gồm nhiều span. Do đó, records/giây không bằng spans/giây. Nếu kích thước batch thay đổi, record rate ổn định vẫn có thể đi kèm byte rate và span rate tăng mạnh.

### Consumer throughput

Consumer throughput là tốc độ consumer đọc và xử lý record. Với Jaeger ingester, cần phân biệt:

1. Record được fetch khỏi Kafka.
2. Record được decode thành OTLP data.
3. Span được chuyển qua processor.
4. Storage exporter hoàn tất ghi dữ liệu.
5. Offset được commit.

Một consumer có thể fetch nhanh nhưng ghi storage chậm. Nếu chỉ nhìn fetch rate, ta có thể tưởng consumer đã theo kịp trong khi offset commit vẫn đứng yên.

### Consumer lag

Lag thường được tính theo record:

\[
\text{lag}_{p} = \text{log end offset}_{p} - \text{committed offset}_{p}
\]

Trong đó p là partition. Một số công cụ hiển thị offset kế tiếp cần đọc, một số hiển thị offset cuối đã xử lý; hãy xác nhận quy ước của công cụ trước khi so sánh.

Lag là số record đang chậm, không phải số span bị mất. Lag tăng liên tục cho thấy tốc độ ingest vượt tốc độ xử lý hoặc consumer bị kẹt. Lag cao nhưng đang giảm có thể chỉ là backlog được drain sau một burst.

### So sánh tốc độ vào và ra

Nếu producer tạo 8.000 record/giây còn consumer group chỉ xử lý 6.000 record/giây, backlog tăng khoảng 2.000 record/giây trong điều kiện đơn giản. Nếu tốc độ xử lý chỉ bằng tốc độ producer, backlog hiện tại sẽ không giảm.

Để backlog giảm, tổng throughput xử lý sau khi sự cố được khắc phục phải cao hơn tốc độ ingest trong một khoảng thời gian. Cần đo cả records/s, bytes/s và spans/s vì payload không đồng nhất.

| Quan sát | Diễn giải có thể có |
| --- | --- |
| Producer rate tăng, consumer rate ổn định | Tải mới vượt năng lực xử lý |
| Producer rate ổn định, consumer rate giảm | Storage chậm, rebalance, lỗi decode hoặc retry |
| Fetch rate cao nhưng committed offset không tiến | Xử lý sau fetch hoặc commit đang bị chặn |
| Lag tăng ở một partition | Hot partition, poison pill hoặc consumer sở hữu partition bị kẹt |
| Lag tăng đồng đều mọi partition | Backend/storage hoặc toàn bộ consumer group thiếu capacity |
| Lag giảm nhưng trace không xuất hiện | Kiểm tra storage write, routing, tenant và Query |

## Partition assignment và consumer group

Trong một consumer group, một partition thường chỉ được gán cho tối đa một consumer tại một thời điểm. Một consumer có thể sở hữu nhiều partition. Số consumer có công việc song song hữu ích bị giới hạn bởi số partition đang hoạt động.

Ví dụ topic có 6 partition:

~~~mermaid
flowchart TD
    T["Topic traces: 6 partitions"] --> P0["P0"]
    T --> P1["P1"]
    T --> P2["P2"]
    T --> P3["P3"]
    T --> P4["P4"]
    T --> P5["P5"]
    subgraph G["Consumer group: jaeger-ingesters"]
      A["Ingester A: P0, P1"]
      B["Ingester B: P2, P3"]
      C["Ingester C: P4, P5"]
    end
    P0 --> A
    P1 --> A
    P2 --> B
    P3 --> B
    P4 --> C
    P5 --> C
~~~

Nếu tăng lên 8 ingester trong khi topic chỉ có 6 partition, ít nhất 2 consumer không nhận partition. Nếu chỉ có 2 partition, thêm nhiều consumer không tạo thêm mức song song cho group.

### Kiểm tra assignment

Khi một partition đứng yên, xác định:

- Consumer nào đang sở hữu partition?
- Consumer đó còn heartbeat và poll Kafka không?
- Process có bị restart, OOMKilled hoặc mất network không?
- Consumer có đang xử lý một record lâu bất thường không?
- Có rebalance đang diễn ra liên tục không?
- Offset fetched, processed và committed có khác nhau không?

Một consumer còn sống không có nghĩa partition đang tiến. Nó có thể đang mắc ở storage call, retry loop, deserialization hoặc chờ một record không thể xử lý.

### Rebalance và partition stall

Rebalance xảy ra khi consumer gia nhập/rời group, heartbeat timeout, partition count thay đổi hoặc membership không ổn định. Trong quá trình rebalance, partition được thu hồi và gán lại; việc xử lý có thể tạm dừng.

Các nguyên nhân phổ biến:

- Pod restart hoặc bị OOMKilled.
- Rollout làm nhiều ingester rời group cùng lúc.
- Xử lý batch quá lâu so với poll interval.
- Consumer bị block bởi storage timeout hoặc retry.
- Network chập chờn giữa consumer và broker.
- GC pause hoặc CPU throttling khiến heartbeat/poll trễ.

Rebalance lặp lại làm giảm thời gian xử lý hữu ích và có thể gây replay record nếu write đã thành công nhưng offset chưa commit. Kiểm tra group state, rebalance count/duration, logs và thời gian xử lý mỗi batch.

Không tăng timeout một cách mù quáng. Trước hết xác định consumer chậm vì CPU, GC, storage hay một record lỗi cố định.

## Poison pill: record làm partition không thể tiến

Poison pill là record mà consumer liên tục không thể xử lý. Trong pipeline trace, nguyên nhân có thể gồm:

- Encoding không khớp, ví dụ producer ghi OTLP protobuf nhưng consumer cấu hình JSON.
- Payload bị cắt, hỏng hoặc không phải protobuf hợp lệ.
- Schema hoặc envelope thay đổi mà consumer chưa hỗ trợ.
- Record quá lớn vượt giới hạn consumer/broker hoặc giới hạn decode.
- Attribute/value có kiểu không hợp lệ theo processor hoặc exporter.
- Một batch chứa dữ liệu gây lỗi ở storage mapping.
- Phiên bản producer và consumer không tương thích.

Nếu consumer chỉ commit offset sau khi xử lý thành công, một record lỗi có thể khiến cùng partition đọc lại record đó nhiều lần. Các record sau trong partition không thể vượt qua record đang chặn nếu consumer xử lý tuần tự theo offset.

### Dấu hiệu poison pill

- Cùng partition lặp lại cùng offset trong log.
- Cùng lỗi decode hoặc storage xuất hiện theo chu kỳ retry.
- Consumer fetch được record nhưng processed/committed offset không tiến.
- Các partition khác vẫn tiến bình thường.
- Restart ingester không giải quyết; lỗi xuất hiện lại khi consumer quay về offset đó.

Hãy ghi lại topic, partition, offset, timestamp, consumer group, error class và kích thước record. Không log toàn bộ payload span nếu nó có thể chứa dữ liệu nhạy cảm.

## Deserialization và schema errors

Producer và consumer phải thống nhất encoding và cấu trúc record. Với OTLP protobuf, cả hai phía phải dùng đúng encoding `otlp_proto` hoặc cấu hình tương đương được component hỗ trợ. Nếu producer gửi JSON hoặc envelope riêng, consumer phải biết cách giải mã.

### Kiểm tra mismatch

1. Xác định exporter/producer component và phiên bản.
2. Xác định receiver/consumer component và phiên bản.
3. Kiểm tra topic và encoding cấu hình ở cả hai phía.
4. Kiểm tra record headers hoặc envelope nếu producer có dùng.
5. Xác minh producer có publish payload OTLP hợp lệ.
6. So sánh một record lỗi với một record tốt trong môi trường test.

Không dùng `kafka-console-consumer` để đọc payload protobuf rồi kết luận nội dung bị hỏng chỉ vì output không phải text. Công cụ console hiển thị bytes không giải mã OTLP protobuf nếu không có formatter/schema phù hợp.

### Lỗi schema và tương thích phiên bản

Nếu dùng schema registry hoặc envelope tùy chỉnh, kiểm tra subject/version, serializer và compatibility policy. Nếu không dùng schema registry, vẫn cần versioning rõ ràng cho format record và quy trình rollout producer/consumer tương thích.

Tránh thay đổi encoding hoặc envelope trên topic đang có backlog mà không xác minh consumer cũ có thể đọc các record đã tồn tại. Có thể cần topic mới và chuyển traffic theo giai đoạn.

## Retry loop và tác động đến partition

Retry cần phân biệt lỗi tạm thời và lỗi cố định:

| Loại lỗi | Ví dụ | Hành vi phù hợp |
| --- | --- | --- |
| Tạm thời | Storage timeout, broker/network chập chờn | Retry có backoff và jitter |
| Quá tải | HTTP 429, bulk rejection, queue đầy | Backpressure, giảm tốc độ, retry có giới hạn |
| Cố định theo record | Decode error, schema không hỗ trợ | Cách ly record, DLQ hoặc sửa dữ liệu |
| Cấu hình | Sai endpoint, sai credentials | Sửa cấu hình, tránh retry vô hạn |
| Payload/storage mapping | Một attribute gây lỗi mapping | Điều tra record, transform hoặc mapping policy |

Nếu retry vô hạn một record lỗi cố định, consumer có thể giữ partition tại offset đó. Retry đồng bộ trong cùng luồng xử lý còn làm các record tốt phía sau phải chờ.

### Exponential backoff và jitter

Với lỗi tạm thời, dùng backoff tăng dần, có giới hạn tối đa và jitter để tránh mọi consumer retry cùng lúc. Giới hạn số lần hoặc tổng thời gian retry cho mỗi record. Khi vượt ngưỡng, chuyển record sang luồng quarantine/DLQ nếu quy trình hỗ trợ.

Không retry mọi lỗi như thể đều tạm thời. Decode error không tự biến mất sau vài giây; retry liên tục chỉ tạo log, CPU và lag.

## Offset commit và ranh giới acknowledgement

Một trong những quyết định quan trọng nhất của ingester là thời điểm commit offset. Cần phân biệt acknowledgement của Kafka producer, acknowledgement của Kafka consumer và kết quả ghi Jaeger storage.

### Producer acknowledgement

Producer gửi record đến Kafka và nhận acknowledgement theo cấu hình acks, replication và ISR. acks=all có thể chờ các replica đang nằm trong ISR xác nhận theo chính sách broker/topic. Đây là xác nhận Kafka đã nhận record theo durability policy; nó không có nghĩa Jaeger storage đã ghi span.

### Consumer offset commit

Offset commit ghi nhận vị trí consumer group sẽ tiếp tục đọc. Nó không tự chứng minh record đã được ghi thành công vào storage. Consumer cần chọn thứ tự write/commit phù hợp với failure model.

| Thứ tự | Tình huống crash | Hệ quả |
| --- | --- | --- |
| Commit offset trước, rồi ghi storage | Crash sau commit nhưng trước write | Record có thể bị bỏ qua: nguy cơ mất span |
| Ghi storage trước, rồi commit offset | Crash sau write nhưng trước commit | Record có thể được đọc lại: nguy cơ duplicate |

Nhiều pipeline chọn write storage trước rồi commit offset để ưu tiên tránh mất dữ liệu. Đây thường là at-least-once khi Kafka và storage không tham gia một transaction chung.

Kafka transaction không tự bao trùm thao tác ghi Elasticsearch/OpenSearch hoặc backend Jaeger. Không khẳng định exactly-once end-to-end nếu không có cơ chế transaction/idempotency xuyên suốt mọi hệ thống.

### Auto commit

Auto commit có thể commit offset theo chu kỳ độc lập với thời điểm storage write hoàn tất. Nếu consumer bật auto commit nhưng xử lý bất đồng bộ hoặc batch kéo dài, offset có thể tiến trước khi dữ liệu được lưu. Kiểm tra semantics của Kafka client/receiver đang dùng và chỉ bật auto commit khi component bảo đảm hành vi phù hợp.

Nếu commit thủ công, chỉ commit offset cao nhất liên tục đã xử lý thành công trong từng partition. Không commit vượt qua một record đang lỗi nếu chưa có quyết định rõ ràng về cách xử lý record đó.

## Backpressure và queue saturation

Khi storage chậm hơn tốc độ ingest, queue trong Collector/ingester tăng. Khi queue đầy, pipeline có thể block, retry, từ chối hoặc drop dữ liệu tùy cấu hình.

~~~mermaid
flowchart LR
    P["Kafka producer"] --> K[("Kafka topic")]
    K --> C["Kafka consumer"]
    C --> Q["Batch / sending queue"]
    Q --> W["Storage writer"]
    W --> S[("Jaeger storage")]
    S -. "chậm hoặc từ chối write" .-> W
    W -. "backpressure" .-> Q
    Q -. "consumer giảm tốc" .-> C
    C -. "lag tăng" .-> K
~~~

Các dấu hiệu:

- Queue utilization gần 100%.
- Exporter send latency tăng.
- Storage trả 429, 5xx, timeout hoặc bulk rejection.
- Consumer processed rate thấp hơn fetch rate.
- Kafka lag tăng đồng thời với storage latency.
- Memory/RSS tăng do batch hoặc queue giữ nhiều span.
- Refused/dropped spans tăng khi memory limiter hoặc queue chạm giới hạn.

Backpressure là tín hiệu bảo vệ hệ thống, không nên loại bỏ bằng cách tăng queue vô hạn. Queue lớn hơn chỉ trì hoãn thời điểm đầy và tăng memory/disk cần thiết.

### Xác định bottleneck ở storage

Kiểm tra backend:

- Indexing/write throughput và bulk latency.
- Rejected requests, thread pool queue và retry.
- Shard/partition health, disk watermark và compaction.
- Mapping errors hoặc field type conflicts.
- Connection pool và network latency.
- CPU, heap, GC và disk I/O.

Nếu storage từ chối một nhóm span vì mapping cố định, tăng số ingester không giải quyết được. Cần sửa mapping hoặc cách transform dữ liệu trước khi replay.

## Ingester và storage rejection

Ingester có thể đọc record hợp lệ nhưng storage exporter vẫn thất bại. Ví dụ backend quá tải, index read-only, mapping conflict, credential hết hạn hoặc request payload vượt giới hạn.

Phân biệt:

1. Kafka fetch thành công.
2. Deserialization thành công.
3. Processor chấp nhận span.
4. Storage exporter gửi request.
5. Storage backend chấp nhận từng item hoặc bulk request.
6. Ingester commit offset.

Một HTTP 200 từ bulk endpoint không nhất thiết có nghĩa mọi item trong bulk thành công; cần đọc item-level errors. Nếu exporter chỉ ghi log lỗi rồi vẫn commit offset, span lỗi có thể bị mất. Nếu exporter không commit khi có item lỗi, cùng record/batch có thể được gửi lại.

Kiểm tra log chi tiết nhưng tránh ghi payload nhạy cảm. Lưu trace ID/span ID, topic/partition/offset, error code, backend index và request correlation ID đủ để điều tra.

## Span lỗi lặp lại và duplicate

Một span có thể xuất hiện nhiều lần trong log vì consumer retry cùng record, nhưng điều đó không nhất thiết có nghĩa Jaeger storage chứa nhiều bản sao. Ngược lại, một record có thể chứa nhiều span và cả batch bị retry.

### Nhận diện duplicate

So sánh:

- Trace ID và span ID.
- Topic, partition và offset.
- Số lần exporter gửi lại record/batch.
- Storage document ID hoặc write key nếu backend exporter sử dụng.
- Thời điểm ingest và số lần ghi.

Nếu cùng trace ID/span ID xuất hiện từ cùng offset nhiều lần, khả năng cao là replay/retry. Nếu span ID khác nhau, có thể ứng dụng tạo span mới cho mỗi lần retry nghiệp vụ; đây không phải duplicate Kafka đơn thuần.

### Idempotency

Giải pháp giảm duplicate phụ thuộc storage exporter:

- Giữ nguyên trace ID và span ID khi replay.
- Dùng document ID ổn định nếu exporter/backend hỗ trợ.
- Xác minh backend overwrite cùng ID hay tạo record mới.
- Không tạo trace/span ID mới khi chỉ replay record cũ.
- Theo dõi duplicate rate và số lần retry.

Không giả định mọi Jaeger storage backend hoặc exporter đều idempotent. Kiểm tra implementation và write semantics của phiên bản thực tế.

## Metrics, logs và tín hiệu cần đối chiếu

### Kafka broker và topic

Theo dõi:

- Bytes in/out và records in/out theo topic.
- Log end offset theo partition.
- Under-replicated partitions và ISR changes.
- Request latency, produce/fetch errors.
- Disk usage, segment retention và broker availability.
- Partition leader changes và offline partitions.

### Consumer group và ingester

Theo dõi:

- Lag theo group và partition.
- Committed offset và log end offset.
- Records consumed/processed mỗi giây.
- Consumer assignment và số partition mỗi consumer.
- Rebalance count/duration.
- Decode failures, processing failures và retries.
- Storage write latency, failures và item-level rejection.
- Queue utilization và dropped/refused spans.

### Collector/Jaeger pipeline

Theo dõi receiver accepted/refused spans, exporter sent/failed spans, sending queue size/capacity, batch size và request duration, memory/CPU throttling/GC/goroutine, storage extension errors và Query trace availability sau ingest.

Tên metric phụ thuộc Kafka client, Collector distribution và phiên bản Jaeger. Các metric như consumer records lag, records consumed rate hoặc Collector accepted/sent spans có thể mang tên khác nhau. Xác minh metrics endpoint và labels thực tế trước khi tạo alert.

### Log cần giữ để điều tra

Một log lỗi hữu ích nên có consumer group ID, topic, partition và offset, consumer/Pod name, trace ID/span ID nếu record đã decode được, error class và backend status, retry attempt/backoff, processing duration và commit success/failure.

Không log toàn bộ OTLP payload mặc định; span attributes có thể chứa dữ liệu cá nhân hoặc thông tin nhạy cảm.

## Chẩn đoán bằng Kafka CLI

Các lệnh dưới đây dùng Kafka distribution có script tương ứng. Nếu cluster bật SASL/TLS, truyền client properties từ file được bảo vệ, không đưa password trực tiếp vào command line.

### Xem partition và leader của topic

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --topic otel-traces-prod
~~~

Kiểm tra partition count, leader, replicas và ISR. Partition không có leader hoặc ISR suy giảm có thể làm producer/consumer lỗi hoặc chậm.

### Xem lag của consumer group

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --group jaeger-ingesters-prod
~~~

Đọc từng dòng partition để xác định CURRENT-OFFSET, LOG-END-OFFSET và LAG. Nếu chỉ một partition lag lớn, tập trung vào consumer đang sở hữu partition đó và record tại offset chưa tiến.

### Xem trạng thái group

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --group jaeger-ingesters-prod \
  --state
~~~

Lệnh và tùy chọn có thể khác theo phiên bản Kafka. Có thể dùng --members hoặc --verbose nếu bản CLI hỗ trợ để xem consumer membership và assignment.

### Đối chiếu offset theo partition

So sánh committed offset với log end offset cho partition bị kẹt. Ghi lại offset trước khi remediation. Không reset offset chỉ vì lag cao.

### Xem record lỗi

Nếu payload là protobuf nhị phân, không đọc bằng console consumer rồi coi chuỗi bytes khó đọc là record hỏng. Dùng decoder/consumer test hiểu đúng encoding và chỉ đọc một bản sao hoặc môi trường staging. Tránh tạo consumer group mới đọc từ earliest trên topic production nếu thao tác đó có thể gây tải lớn hoặc lộ dữ liệu.

## Xử lý an toàn khi partition bị kẹt

### 1. Giữ bằng chứng trước khi thay đổi

Ghi lại topic, partition, consumer group và offset hiện tại, log end offset và lag, consumer đang sở hữu partition, error class/stack trace/retry count, trace ID/span ID nếu decode được, storage health/exporter latency và retention còn lại của topic.

Lưu log và metrics theo timestamp để có thể so sánh sau khi sửa.

### 2. Phân loại lỗi

- Nếu là lỗi tạm thời của storage/broker: khôi phục backend hoặc network, giữ retry có backoff.
- Nếu là poison pill: cách ly record và sửa decoder/schema/transform.
- Nếu là payload quá lớn: kiểm tra producer batch, broker limits, consumer limits và exporter payload limits.
- Nếu là rebalance: sửa nguyên nhân membership, timeout hoặc xử lý quá lâu.
- Nếu là storage rejection: sửa mapping, quota, index health hoặc credentials trước khi replay.

### 3. Cách ly poison pill

Ưu tiên một quy trình DLQ/quarantine có audit:

1. Xác định record cụ thể bằng topic/partition/offset.
2. Ghi metadata và nguyên nhân lỗi.
3. Chuyển payload gốc sang topic quarantine có quyền truy cập hạn chế nếu có thể làm an toàn.
4. Xác nhận record đã được lưu bền ở quarantine.
5. Chỉ sau đó mới cho consumer bỏ qua/commit qua offset lỗi theo quy trình được phê duyệt.
6. Sửa dữ liệu hoặc consumer rồi replay từ quarantine.

Không commit bỏ qua poison pill trước khi có bản sao record cần điều tra. Nếu không có DLQ, dừng consumer group và lập kế hoạch phục hồi riêng thay vì xóa offset.

### 4. Khôi phục consumer và partition assignment

Sau khi lỗi gốc được sửa, khởi động lại hoặc rollout từng ingester có kiểm soát; xác nhận group ổn định và partition được gán; quan sát processed rate và committed offset; theo dõi retry, queue và storage write errors; chỉ scale thêm consumer nếu topic có đủ partition và storage còn capacity.

Restart không sửa được record poison pill; consumer có thể quay lại đúng offset và lặp lỗi. Chỉ restart sau khi đã có hướng xử lý lỗi.

## Offset reset và replay

Reset offset là thao tác có rủi ro vì thay đổi vị trí consumer group sẽ đọc. Trước khi thực hiện, cần biết mục tiêu là replay dữ liệu hay bỏ qua record.

### Quy tắc an toàn

- Dừng consumer group hoặc bảo đảm không còn consumer active theo yêu cầu CLI.
- Ghi lại offset hiện tại và tạo bản sao/backup record cần replay.
- Xác nhận retention chưa xóa dữ liệu.
- Ước lượng dung lượng và tốc độ replay.
- Dùng --dry-run nếu Kafka CLI hỗ trợ.
- Chỉ chạy --execute sau khi xác nhận topic, partition, group và offset.
- Theo dõi duplicate và storage capacity trong lúc replay.

Ví dụ xem trước reset về earliest:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --group jaeger-ingesters-prod \
  --topic otel-traces-prod \
  --reset-offsets \
  --to-earliest \
  --dry-run
~~~

Lệnh trên chỉ là ví dụ xem trước. Reset toàn topic về earliest có thể phát lại lượng dữ liệu rất lớn và tạo duplicate. Trong xử lý sự cố, ưu tiên reset đúng partition/offset đã xác định, không reset cả group theo thói quen.

Nếu cần replay một khoảng offset:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --group jaeger-ingesters-prod \
  --topic otel-traces-prod:2 \
  --reset-offsets \
  --to-offset 120000 \
  --dry-run
~~~

Kiểm tra cú pháp --to-offset và yêu cầu dừng group theo phiên bản Kafka đang dùng. Không chạy lệnh thực thi trước khi kiểm tra output dry-run và xác nhận offset nằm trong log start/end offset còn tồn tại.

### Replay qua consumer group riêng

Trong một số kiến trúc, có thể replay dữ liệu sang một storage/index đích riêng bằng consumer group mới. Cách này giúp kiểm chứng và tránh làm thay đổi offset production, nhưng cần đảm bảo không ghi đè dữ liệu production ngoài ý muốn. Cấu hình group, topic, storage namespace và quyền ghi phải tách biệt rõ.

## Capacity, retention và khả năng drain backlog

Kafka retention cần đủ dài để chứa dữ liệu trong thời gian storage/ingester gián đoạn và thời gian phục hồi. Nếu retention hết trước khi backlog được xử lý, record cũ có thể bị xóa và không còn replay được.

### Ước lượng dung lượng backlog

Ước lượng đơn giản:

\[
\text{Backlog bytes} \approx \text{producer bytes/s} \times \text{outage seconds}
\]

Dung lượng topic cần tính thêm replication factor, overhead segment/index, biến động payload và headroom. Với dữ liệu trace, nên đo byte rate thực tế thay vì suy ra từ span count trung bình.

### Thời gian drain backlog

Nếu consumer xử lý được C bytes/s và producer tiếp tục ghi P bytes/s, tốc độ giảm backlog là:

\[
\text{drain rate} = C - P
\]

Chỉ khi C lớn hơn P, backlog mới giảm. Thời gian drain gần đúng:

\[
\text{drain time} \approx \frac{\text{backlog bytes}}{C-P}
\]

Đây là ước lượng đơn giản; thực tế còn phụ thuộc partition skew, record size, storage latency, retries và rebalance.

### Retention phải dài hơn recovery window

Thiết kế retention dựa trên outage dự kiến, thời gian phát hiện, thời gian sửa lỗi, thời gian drain backlog và khoảng dự phòng. Nếu có poison pill hoặc storage outage kéo dài, cần có kế hoạch quarantine/DLQ và archive phù hợp.

Không tăng retention mà không kiểm tra disk capacity và replication. Kafka broker có thể đầy disk trước khi retention policy giải phóng segment.

## Staging incident lab

Thực hành trong staging với topic, consumer group và storage riêng. Không inject poison pill vào topic production.

### Chuẩn bị

- Kafka cluster test có topic `otel-traces-lab`.
- OpenTelemetry Collector Contrib producer cấu hình OTLP protobuf.
- Ingester/Collector Contrib consumer group riêng.
- Jaeger v2 test endpoint và storage namespace riêng.
- Dashboard hiển thị producer rate, consumer lag, per-partition offsets, exporter failures và storage latency.

### Lab A: consumer capacity thấp hơn producer

1. Tạo tải trace ổn định.
2. Giới hạn CPU hoặc giảm số ingester để consumer rate thấp hơn producer rate.
3. Quan sát lag tăng theo thời gian.
4. Tăng consumer replicas trong giới hạn partition count.
5. Xác nhận throughput tăng và lag giảm khi storage còn capacity.
6. Khôi phục resource sau thử nghiệm.

Mục tiêu là phân biệt thiếu consumer capacity với storage bottleneck. Nếu storage đã bão hòa, thêm ingester có thể làm backend tệ hơn.

### Lab B: partition stall do poison pill

1. Dùng producer test tạo một record có encoding/schema không tương thích trong topic lab.
2. Xác định partition và offset xuất hiện lỗi.
3. Quan sát log lặp lại, committed offset đứng yên và lag tăng ở partition đó.
4. Xác nhận partition khác vẫn tiến.
5. Dừng consumer group theo quy trình.
6. Sao lưu/cách ly record lỗi sang quarantine.
7. Sửa encoding hoặc decoder rồi khởi động consumer.
8. Xác nhận partition tiến qua offset và record tốt phía sau được xử lý.

### Lab C: storage rejection và retry

1. Tạo tình huống storage trả lỗi có kiểm soát, ví dụ giảm capacity hoặc dùng index test không nhận mapping.
2. Quan sát exporter failure, retry và queue utilization.
3. Xác nhận Kafka lag tăng nếu consumer không thể hoàn tất record.
4. Khôi phục storage/mapping.
5. Theo dõi exporter sent spans, committed offset và Query trace.
6. Kiểm tra duplicate behavior nếu crash xảy ra sau storage write nhưng trước offset commit.

### Tiêu chí hoàn tất lab

- Xác định được partition có lag và consumer sở hữu partition.
- Phân biệt producer rate, fetch rate, processed rate và commit rate.
- Tìm được record/offset gây lỗi.
- Giải thích được acknowledgement và offset commit boundary.
- Cách ly hoặc replay an toàn mà không mất bằng chứng.
- Xác nhận storage ghi thành công và trace truy vấn được.
- Xác nhận lag giảm sau khi throughput consumer cao hơn producer.

## Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Hành động điều tra |
| --- | --- | --- |
| Lag tăng đều trên mọi partition | Consumer group thiếu capacity hoặc storage chậm | So sánh producer/consumer rate và storage latency |
| Chỉ một partition lag tăng | Hot key, poison pill hoặc consumer bị kẹt | Xác định owner, offset và lỗi lặp |
| Committed offset đứng yên nhưng fetch offset tăng | Xử lý sau fetch hoặc commit bị chặn | Kiểm tra exporter/write/commit logs |
| Cùng offset lỗi lặp sau restart | Poison pill hoặc schema/encoding mismatch | Decode record trong môi trường cô lập |
| Rebalance liên tục | Pod restart, timeout, xử lý quá lâu | Kiểm tra group state, heartbeat, poll và resources |
| Consumer rate giảm khi storage latency tăng | Backpressure từ backend | Kiểm tra rejection, bulk queue, disk và mapping |
| Queue gần đầy, memory tăng | Storage không theo kịp hoặc queue quá lớn | Khôi phục backend, bounded queue và backpressure |
| Span lỗi lặp nhưng offset tiến | Retry ở exporter hoặc application tạo span mới | So sánh trace/span ID và Kafka offset |
| Lag giảm nhưng trace thiếu | Record bị commit sớm, filter/drop hoặc storage write lỗi | Đối chiếu commit boundary và exporter results |
| Duplicate trace sau replay | At-least-once hoặc reset offset | Kiểm tra idempotency và stable span IDs |
| Không thể replay offset cũ | Retention đã xóa segment | Kiểm tra log start offset và archive |

## Thực hành tốt

- Theo dõi producer throughput, consumer processed rate và lag theo từng partition.
- Không coi fetch rate là storage write success hoặc committed progress.
- Dùng cùng group ID cho các ingester cùng chia tải một topic.
- Bảo đảm partition count đủ cho mức song song cần thiết; không scale consumer vượt partition với kỳ vọng throughput tăng.
- Kiểm tra rebalance, consumer ownership và poll/processing time khi partition đứng.
- Phân loại lỗi tạm thời và lỗi cố định; không retry poison pill vô hạn.
- Ghi topic/partition/offset và error class để xác định record gây kẹt.
- Thống nhất encoding/schema giữa Kafka producer và receiver.
- Chỉ commit offset sau ranh giới xử lý đã chọn; hiểu rõ nguy cơ loss và duplicate.
- Không giả định Kafka transaction bao trùm Jaeger storage.
- Dùng DLQ/quarantine có audit trước khi bỏ qua record lỗi.
- Giữ trace ID/span ID ổn định khi replay và xác minh storage idempotency.
- Theo dõi storage rejection, queue saturation, memory và exporter latency.
- Tính retention theo outage và recovery window; theo dõi broker disk/replication.
- Chỉ reset offset sau khi ghi lại trạng thái, kiểm tra dry-run và xác nhận partition/offset.
- Kiểm thử replay, rebalance, poison pill và storage outage trong staging.
- Xác nhận trace truy vấn được trong Jaeger sau khi lag đã giảm.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry Collector Contrib – Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
- [OpenTelemetry Collector Contrib – Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [Apache Kafka – Consumer Groups](https://kafka.apache.org/documentation/#intro_consumers)
- [Apache Kafka – Topic configuration](https://kafka.apache.org/documentation/#topicconfigs)
- [Apache Kafka – Consumer configuration](https://kafka.apache.org/documentation/#consumerconfigs)
- [Apache Kafka – Operations](https://kafka.apache.org/documentation/#operations)
