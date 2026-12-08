# Consumer lag và sức khỏe Kafka khi có tầng đệm

Khi đặt Kafka giữa pipeline tiếp nhận trace và thành phần ghi storage, Kafka hấp thụ burst và tách tốc độ producer khỏi tốc độ consumer. Lợi ích này chỉ tồn tại khi broker còn khỏe, topic còn dung lượng và consumer theo kịp dữ liệu đến. Nếu consumer lag tăng liên tục, trace có thể xuất hiện chậm trong Jaeger, backlog có thể chạm retention, và cuối cùng dữ liệu cũ có thể bị xóa trước khi ingester đọc được.

Vận hành pipeline Jaeger v2 có tầng đệm Kafka vì vậy cần theo dõi đồng thời ba lớp: **producer/collector**, **Kafka cluster và topic**, và **consumer/ingester cùng storage**. Kafka broker báo trạng thái tốt không chứng minh trace đã được ghi vào storage; consumer lag bằng không cũng không chứng minh ứng dụng đã export đủ span. Phải quan sát cả luồng từ lúc nhận OTLP đến lúc trace có thể truy vấn.

Jaeger v2 dùng kiến trúc component dựa trên OpenTelemetry Collector. Một triển khai có thể ghép receiver, processor, exporter hoặc thành phần trung gian Kafka để tạo pipeline ingest → buffer → consume → storage. Tên component, khả năng Kafka, cấu hình partitioning và metric phụ thuộc distribution cùng phiên bản được build. Không giả định mọi image Jaeger v2 đều chứa sẵn Kafka exporter/receiver hoặc dùng cùng một schema cấu hình. Bài này trình bày mô hình vận hành và cách kiểm tra; hãy xác minh component thực tế trước khi áp dụng cấu hình.

## 1. Kafka nằm ở đâu trong pipeline truy vết?

Một mô hình phổ biến có tầng đệm:

~~~text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP
          v
Collector / Jaeger ingest
          |
          | produce records
          v
       Kafka topic
          |
          | consume records
          v
Ingester / Collector pipeline
          |
          | storage writes
          v
   Jaeger trace storage
          |
          v
    Jaeger Query Service
          |
          v
        Jaeger UI
~~~

Producer ghi các record trace vào topic. Kafka giữ record theo replication và retention policy. Consumer group đọc partition, chuyển dữ liệu vào pipeline xử lý rồi ghi storage. Query Service đọc storage để trả kết quả cho UI hoặc API.

Kafka chỉ là tầng đệm message. Record đã được Kafka nhận chưa chắc đã được ingester xử lý; record đã được consumer đọc chưa chắc đã được storage ghi thành công; storage ghi thành công cũng chưa chắc UI lập tức hiển thị do index hoặc query delay.

### Trách nhiệm của từng lớp

| Lớp | Trách nhiệm | Tín hiệu cần quan sát |
|---|---|---|
| SDK/producer | Tạo và gửi span/record | Export errors, retry, produce latency |
| Collector | Nhận OTLP, xử lý và publish | Accepted/refused spans, queue, exporter errors |
| Kafka broker | Lưu và phục vụ record | Broker availability, ISR, disk, request latency |
| Topic/partition | Phân phối và giữ dữ liệu | Partition count, bytes/records, retention |
| Consumer group | Đọc partition và quản lý offset | Lag, offset progress, rebalance, processing rate |
| Ingester | Giải mã và xử lý trace | Decode errors, dropped records, write errors |
| Storage | Lưu trace để truy vấn | Write latency, rejected writes, indexing/visibility delay |
| Query Service | Đọc trace đã lưu | Query latency, error rate, trace availability |

## 2. Consumer group, offset và consumer lag

Kafka chia topic thành các partition có thứ tự riêng. Consumer group đọc các partition và lưu offset đã commit để xác định vị trí tiếp tục sau restart. Trong một partition, offset là vị trí của record trong log; consumer lag thường được tính bằng khoảng cách giữa log end offset và committed/current consumer offset.

Với một partition:

\[
\text{lag} = \text{log end offset} - \text{committed offset}
\]

Lag thường được biểu diễn bằng số record còn chưa được consumer group commit. Cách exporter tính lag có thể dùng committed offset, current offset hoặc offset quan sát được; phải đọc định nghĩa metric để hiểu chính xác.

Ví dụ:

~~~text
Partition 0:
  Log end offset = 120,000
  Committed offset = 112,500
  Lag = 7,500 records
~~~

Lag là chỉ số backlog, không phải số giây. 7.500 record có thể được xử lý trong vài giây nếu consumer nhanh, hoặc mất nhiều phút nếu record lớn và storage chậm.

### Lag theo partition quan trọng hơn tổng đơn lẻ

Tổng lag của consumer group cho biết quy mô backlog chung, nhưng có thể che giấu partition bị nghẽn. Ví dụ, một partition có lag rất lớn trong khi các partition khác gần bằng không có thể chỉ ra:

- Key phân vùng bị lệch (hot partition).
- Một consumer xử lý chậm hoặc bị treo.
- Một partition chứa record lớn hơn đáng kể.
- Storage write hoặc retry ảnh hưởng không đồng đều.
- Partition assignment hoặc rebalance bất thường.

Dashboard cần xem lag tổng và lag từng partition, đồng thời hiển thị partition owner/consumer khi exporter hỗ trợ.

## 3. Lag tăng có nghĩa gì?

Gọi:

- \(\lambda\): tốc độ producer ghi record vào Kafka, tính bằng record/giây.
- \(\mu\): tốc độ consumer xử lý record, tính bằng record/giây.
- \(L\): backlog hiện tại.

Khi tốc độ đến lớn hơn tốc độ xử lý:

\[
\frac{dL}{dt} = \lambda - \mu \quad \text{khi } \lambda > \mu
\]

Nếu tốc độ ổn định, backlog tăng xấp xỉ:

\[
\text{lag growth} = \max(0,\lambda-\mu)
\]

Ví dụ producer ghi 18.000 record/s, consumer chỉ xử lý 14.000 record/s:

~~~text
lag_growth = 18,000 - 14,000
           = 4,000 records/second
~~~

Nếu tình trạng kéo dài 5 phút, backlog tăng khoảng 1,2 triệu record. Đây là dấu hiệu năng lực consumer hoặc storage phía sau không đủ cho tải hiện tại.

### Ước lượng thời gian xả lag

Khi consumer xử lý nhanh hơn tốc độ producer, backlog mới giảm. Nếu consumer có thể xử lý 24.000 record/s trong khi producer tiếp tục ghi 18.000 record/s:

\[
\text{net drain rate} = 24.000 - 18.000 = 6.000
\]

Với lag 3,6 triệu record:

\[
\text{drain time} = \frac{3.600.000}{6.000}=600\text{ giây}
\]

Tức khoảng 10 phút trong điều kiện tốc độ ổn định. Nếu \(\mu \leq \lambda\), backlog không tự giảm. Các phép tính này chỉ là ước lượng; record size, compression, batching, partition skew và retry làm throughput thực tế thay đổi.

## 4. Lag theo record, byte và thời gian

Một dashboard vận hành tốt không chỉ có một con số lag:

| Góc nhìn | Ý nghĩa | Hạn chế |
|---|---|---|
| Records lag | Số record chưa được commit/consume theo định nghĩa metric | Không phản ánh kích thước record |
| Bytes backlog | Lượng dữ liệu đang chờ | Cần metric/exporter hỗ trợ và quy đổi chính xác |
| Lag age | Tuổi của record cũ nhất chưa xử lý | Cần timestamp/offset sampling đáng tin cậy |
| Drain time | Thời gian ước lượng để xả backlog | Phụ thuộc tốc độ đến và tốc độ xử lý |
| End-to-end visibility delay | Thời gian từ lúc span được tạo đến lúc truy vấn thấy trace | Bao gồm nhiều chặng ngoài Kafka |

Record lag có thể thấp nhưng byte backlog cao nếu payload chứa nhiều span/attributes. Ngược lại, record lag lớn có thể nhỏ về byte nếu mỗi record rất gọn. Khi đánh giá rủi ro retention, lag age và tốc độ ingest thường hữu ích hơn một con số record đứng riêng.

Không suy ra lag age bằng cách nhân record lag với một thời gian cố định nếu tốc độ producer thay đổi. Hãy đo timestamp của record cũ nhất chưa xử lý hoặc dùng metric phù hợp với Kafka consumer.

## 5. Các nguyên nhân phổ biến làm consumer lag tăng

### Consumer không đủ năng lực

Số consumer, CPU, memory hoặc concurrency không đáp ứng tốc độ dữ liệu đến. Một consumer có thể xử lý nhiều partition tuần tự, khiến một nhóm partition bị chậm.

### Storage ghi chậm

Ingester đã consume record nhưng mất nhiều thời gian ghi storage. Nếu commit offset sau khi xử lý, tốc độ commit giảm và lag tăng. Kiểm tra write latency, bulk rejection, disk pressure và connection pool của storage.

### Rebalance lặp lại

Consumer rời group hoặc partition assignment thay đổi liên tục do restart, timeout, network flap hoặc xử lý vượt max poll interval. Trong thời gian rebalance, tiến độ consume có thể chậm hoặc tạm dừng.

### Partition skew

Một key hoặc một nhóm key chiếm phần lớn traffic vào một partition. Thêm consumer không giải quyết được partition nóng nếu chỉ có một consumer được gán partition đó tại một thời điểm trong group.

### Record lớn hoặc xử lý tốn kém

Trace batch lớn, nhiều span/attribute hoặc giải mã/biến đổi phức tạp có thể khiến thời gian xử lý mỗi record tăng. Producer rate theo record có thể không đổi nhưng byte rate và processing cost tăng.

### Broker hoặc network có vấn đề

Broker quá tải, disk chậm, replica thiếu, request queue tăng hoặc network lỗi khiến fetch chậm. Khi đó consumer có thể khỏe về CPU nhưng vẫn không lấy được dữ liệu đủ nhanh.

### Lỗi dữ liệu hoặc retry

Một record lỗi có thể bị retry, cách ly hoặc làm consumer dừng tùy implementation. Retry vô hạn một payload không hợp lệ có thể giữ partition progress và làm lag tăng.

## 6. Theo dõi sức khỏe Kafka cluster

Consumer lag chỉ mô tả quan hệ producer-consumer. Cần theo dõi broker để xác định Kafka có khả năng nhận, lưu và phục vụ record ổn định hay không.

| Nhóm | Chỉ số/tín hiệu | Ý nghĩa |
|---|---|---|
| Broker availability | Broker online, controller/leader health | Cluster có đủ broker phục vụ không |
| Partition health | Offline partitions, leader availability | Partition có leader hoạt động không |
| Replication | Under-replicated partitions, ISR shrink | Replication có theo kịp không |
| Disk | Disk usage, free bytes, I/O latency | Broker có nguy cơ hết dung lượng hoặc nghẽn I/O không |
| Network | Bytes in/out, connection errors, request queue | Producer/consumer có trao đổi được không |
| Produce | Request rate, latency, errors, throttling | Producer có publish ổn định không |
| Fetch | Fetch rate, latency, errors, throttling | Consumer có lấy dữ liệu được không |
| Controller | Active controller, election, metadata update | Điều phối cluster có ổn định không |
| Log/retention | Segment count, retention deletion, log size | Dữ liệu có còn trong thời gian consumer cần không |

Tên metric phụ thuộc Kafka version và exporter. Ví dụ exporter dùng JMX có thể đặt tên khác với Kafka Exporter hoặc metric native của broker. Ghi rõ nguồn metric và label khi xây dashboard, tránh copy PromQL từ một exporter khác.

### Broker availability

Kiểm tra số broker đang hoạt động so với số broker mong đợi. Một broker mất kết nối có thể làm leader election, replica reassignment hoặc giảm throughput. Nếu cluster chỉ còn vừa đủ broker để phục vụ partition, một lỗi tiếp theo có thể làm partition unavailable.

### Partition và leader

Partition không có leader sẽ không phục vụ produce/fetch bình thường. Theo dõi offline partitions và tình trạng leader assignment. Một topic có thể tồn tại nhưng một số partition của nó không hoạt động, khiến chỉ một phần trace bị chậm hoặc không ghi được.

### Replication và ISR

ISR (in-sync replicas) là các replica đang theo kịp leader theo tiêu chí Kafka. Under-replicated partitions cho thấy replica chưa theo kịp. Nếu ISR giảm dưới mức yêu cầu, producer dùng acks=all có thể bị từ chối hoặc chờ tùy min.insync.replicas và cluster state.

Không giảm min.insync.replicas hoặc đổi acks chỉ để làm producer hết lỗi khi chưa đánh giá durability. Thay đổi đó có thể làm tăng nguy cơ mất dữ liệu khi broker gặp sự cố.

## 7. Theo dõi topic và partition

Mỗi topic trace cần có thông tin vận hành:

- Số partition.
- Replication factor.
- min.insync.replicas.
- Retention theo thời gian và/hoặc dung lượng.
- Compression type.
- Kích thước record tối đa.
- Producer/consumer quotas nếu có.
- Partition key và phân bố traffic.
- Consumer groups sử dụng topic.

### Số partition ảnh hưởng concurrency

Trong một consumer group, một partition tại một thời điểm chỉ được gán cho một consumer member. Nếu topic có 12 partition và group có 4 consumer, mỗi consumer có thể nhận khoảng 3 partition. Nếu group có 20 consumer, ít nhất 8 consumer sẽ không có partition được gán trong trạng thái ổn định.

Thêm partition có thể tăng concurrency, nhưng cũng thay đổi partitioning và có thể ảnh hưởng key-to-partition mapping khi partition count thay đổi. Đánh giá consumer throughput, storage capacity và partition distribution trước khi mở rộng.

### Partition key và hot partition

Nếu producer dùng trace ID làm key, các record của cùng trace có thể được định tuyến về cùng partition theo partitioner. Điều này có thể hữu ích cho một số xử lý cần tập hợp dữ liệu theo trace, nhưng phải xác minh exporter và consumer thực tế có dùng key đó. Một số trace có lưu lượng cực lớn có thể tạo hot partition.

Nếu không có key phù hợp, record có thể được phân phối đều hơn nhưng các span của cùng trace có thể nằm ở nhiều partition. Điều này có thể ảnh hưởng tail sampling hoặc xử lý cần trace affinity. Không tự đổi key trong production nếu chưa hiểu semantics của downstream.

## 8. Retention và nguy cơ mất trace

Kafka giữ record trong khoảng retention cấu hình, không giữ vô thời hạn cho đến khi consumer xác nhận. Nếu consumer lag kéo dài và record cũ vượt retention, broker có thể xóa segment theo policy dù consumer chưa đọc xong.

Các điều kiện cần so sánh:

- Tuổi của record cũ nhất chưa consume.
- Thời gian retention theo topic.
- Tốc độ producer và consumer.
- Dung lượng disk còn lại.
- Chính sách retention theo byte.
- Khả năng consumer phục hồi trước khi dữ liệu bị xóa.

Một topic có retention theo thời gian dài vẫn có thể bị giới hạn bởi retention theo byte hoặc disk pressure. Kiểm tra cả hai cấu hình cùng hành vi thực tế của broker.

### Ước lượng thời gian chạm retention

Nếu lag age hiện tại là 35 phút và topic retention là 6 giờ, thời gian còn lại trước khi record cũ nhất chạm giới hạn chỉ xấp xỉ 5 giờ 25 phút, giả định timestamp và retention policy đơn giản. Nếu broker đang xóa do giới hạn dung lượng, thời gian thực tế có thể ngắn hơn.

Đặt cảnh báo theo tỷ lệ thời gian retention đã sử dụng và dự báo tốc độ tăng lag. Đừng đợi lag bằng retention mới xử lý.

### Kafka durable không đồng nghĩa trace đã bền vững end-to-end

Kafka replication bảo vệ record trong cluster theo cấu hình. Nhưng record có thể mất trước khi vào Kafka do SDK/collector drop; có thể hết retention trước khi consumer đọc; có thể bị lỗi decode; hoặc consumer có thể commit offset trước khi storage ghi thành công tùy implementation. Hãy kiểm tra semantics ACK, retry và offset commit của cả producer lẫn consumer.

## 9. Consumer offset và delivery semantics

Offset commit quyết định consumer group tiếp tục đọc từ đâu sau restart. Thời điểm commit có ảnh hưởng đến duplicate và data loss:

- **Commit sau xử lý thành công:** giảm nguy cơ bỏ qua record chưa xử lý, nhưng restart giữa lúc ghi storage và commit có thể khiến record được xử lý lại.
- **Commit trước xử lý:** có thể tránh duplicate trong một số luồng, nhưng crash sau commit và trước khi ghi storage có thể làm record bị bỏ qua.
- **Auto commit:** đơn giản hơn nhưng cần hiểu chu kỳ commit và quan hệ với xử lý thực tế.
- **Manual commit:** cho phép gắn commit với kết quả xử lý, nhưng logic lỗi/retry phức tạp hơn.

Không mặc định pipeline Kafka → Jaeger cung cấp exactly-once end-to-end. Kafka producer idempotence hoặc transaction không tự biến toàn bộ pipeline ghi storage thành exactly-once. Storage có thể nhận duplicate khi consumer replay sau crash.

### Cần xác minh trong implementation

1. Consumer commit offset tự động hay thủ công?
2. Commit trước hay sau khi exporter/storage xác nhận?
3. Khi ghi storage thất bại, record được retry, pause, dead-letter hay bỏ?
4. Khi process restart, consumer bắt đầu từ committed offset nào?
5. Storage có cơ chế chống duplicate hoặc upsert theo trace/span ID không?
6. Có metric riêng cho decode failure, dropped records và retry exhaustion không?

Đây là các câu hỏi cần trả lời từ component cụ thể. Không suy luận commit behavior từ tên Jaeger ingester hoặc từ Kafka consumer mặc định.

## 10. Các metric consumer cần quan sát

Một dashboard consumer nên có:

- Lag tổng theo group.
- Lag theo topic và partition.
- Current/committed offset và log end offset.
- Records consumed per second.
- Bytes consumed per second.
- Fetch request rate, latency và errors.
- Processing time mỗi batch/record.
- Storage write latency và failure.
- Commit rate và commit errors.
- Rebalance count/duration.
- Consumer group state và số member.
- Retry, decode error và dropped record.

Các metric như records-lag-max, records-consumed-rate, fetch-latency-avg hoặc commit-latency-avg thường xuất hiện trong hệ metric consumer, nhưng tên chính xác và cách expose phụ thuộc client library, Kafka version và exporter. Không giả định mọi Jaeger v2 image tự expose những metric này.

### Lag không phải metric duy nhất của sức khỏe consumer

Lag có thể bằng không khi producer ngừng gửi hoàn toàn, dù consumer vẫn hoạt động bình thường hoặc thậm chí đang lỗi. Vì vậy, hiển thị producer input rate và consumer output rate cùng lag. Nếu cả producer và consumer rate đều bằng không, cần biết đây là trạng thái yên tĩnh hợp lệ hay pipeline bị ngừng.

Consumer processing rate cao cũng không đủ nếu storage write failure tăng. Một consumer có thể đọc record nhanh, commit offset nhanh nhưng exporter phía sau thất bại nếu pipeline xử lý không gắn commit với write result. Theo dõi end-to-end trace visibility.

## 11. Metric sức khỏe broker và Prometheus

Kafka có thể được quan sát qua JMX, Kafka Exporter, broker metrics hoặc hệ monitoring của nền tảng. Không có một tên metric chuẩn duy nhất cho mọi exporter.

Các nhóm metric cần có:

| Nhóm | Metric khái niệm | Đơn vị/góc nhìn |
|---|---|---|
| Consumer group | consumer_group_lag | Record theo group/topic/partition |
| Consumer progress | consumer_committed_offset, partition_log_end_offset | Offset |
| Producer | produce_request_rate, produce_request_latency | Request/s, thời gian |
| Fetch | fetch_request_rate, fetch_latency | Request/s, thời gian |
| Replication | under_replicated_partitions | Partition |
| Availability | offline_partitions, active_controller_count | Partition/broker |
| Disk | log_dir_bytes, disk_free_bytes | Byte |
| Network | bytes_in, bytes_out, request_queue_size | Byte/s, request |
| Consumer runtime | rebalance_total, processing_duration | Count, thời gian |

Tên trong bảng là tên khái niệm minh họa, không phải metric name đảm bảo có sẵn. Khi triển khai Prometheus, map chúng sang metric thực tế và label của exporter.

### PromQL minh họa

Nếu exporter cung cấp metric lag với tên và label tương ứng, có thể xây query dạng:

~~~promql
sum by (consumergroup, topic) (
  kafka_consumergroup_lag
)
~~~

Đây là ví dụ cho một exporter phổ biến; metric name và label có thể khác. Không copy query nếu scrape target của bạn không expose đúng metric đó.

Tỷ lệ partition under-replicated có thể được biểu diễn theo metric broker tương ứng:

~~~promql
sum(kafka_server_replicamanager_underreplicatedpartitions)
~~~

Metric này thường đến từ JMX exporter với naming convention cụ thể. Kiểm tra endpoint metrics trước khi dùng. Nếu metric là gauge theo broker, tránh cộng lặp dữ liệu do scrape cùng broker qua nhiều target.

### Tính tốc độ tăng lag

Với gauge lag theo group/topic, có thể dùng deriv() hoặc so sánh các điểm theo cửa sổ thời gian để ước lượng xu hướng. Ví dụ khái niệm:

~~~promql
deriv(kafka_consumergroup_lag[10m])
~~~

Chỉ dùng khi metric có label và semantics phù hợp. Lag có thể giảm đột ngột khi rebalance hoặc exporter đổi cách tính; alert nên kết hợp thời gian duy trì và consumer throughput.

## 12. Dashboard Kafka cho pipeline Jaeger

Dashboard nên chia thành các hàng theo luồng:

### Producer và collector

- OTLP accepted/refused spans.
- Producer records/bytes per second.
- Produce errors và retry.
- Exporter queue depth nếu có.
- Collector CPU, memory và restart.

### Kafka cluster

- Broker online count.
- Offline partitions.
- Under-replicated partitions.
- Active controller.
- Disk free và log directory usage.
- Produce/fetch latency và error rate.
- Network bytes in/out và request queue.

### Consumer group

- Total lag và per-partition lag.
- Lag age hoặc oldest unprocessed record.
- Consumed records/bytes per second.
- Rebalance count và duration.
- Consumer member count.
- Commit errors và processing latency.

### Ingester và storage

- Records decoded/processed.
- Decode failures và dropped records.
- Storage writes/success/failure.
- Storage write latency.
- Storage rejected writes và disk pressure.
- End-to-end trace visibility delay.

### Query path

- Trace query success/error.
- Query latency.
- Trace ID test availability.

Giữ label cluster, topic, consumer_group, partition, broker và environment nhất quán. Không thêm label có cardinality cao như trace ID vào metric time series.

## 13. Alerting: phát hiện lag trước khi mất dữ liệu

Không đặt một ngưỡng lag duy nhất cho mọi topic. Ngưỡng phù hợp phụ thuộc record rate, kích thước trace, retention, SLA truy vấn và khả năng drain.

Các cảnh báo nên gồm:

| Alert | Điều kiện gợi ý | Ý nghĩa |
|---|---|---|
| Consumer lag sustained | Lag vượt baseline/ngưỡng trong nhiều cửa sổ | Consumer không theo kịp |
| Lag growth positive | Lag tăng liên tục | Backlog đang tích lũy |
| Retention risk | Lag age tiến gần retention | Record cũ có thể bị xóa trước khi consume |
| Offline partition | Có partition không có leader | Một phần dữ liệu không sẵn sàng |
| Under-replicated partitions | Số partition under-replicated kéo dài | Durability/availability suy giảm |
| Broker disk pressure | Disk free xuống thấp hoặc tăng nhanh | Nguy cơ broker ngừng ghi |
| Consumer rebalance storm | Rebalance tăng bất thường | Consumer group thiếu ổn định |
| Storage write failure | Ingester write errors tăng | Record đã đọc nhưng trace chưa chắc được lưu |
| Visibility delay | Trace test xuất hiện chậm hơn mục tiêu | End-to-end pipeline bị trễ |

Alert nên có severity theo mức độ. Ví dụ lag tăng 30 giây có thể chỉ là burst; lag age tăng đến gần retention là nguy cơ mất dữ liệu cao. Đặt ngưỡng dựa trên SLO và dữ liệu đo thực tế, không dùng số minh họa trong tài liệu làm mặc định production.

### Cảnh báo theo thời gian còn lại

Ước lượng:

\[
\text{retention headroom} =
\text{topic retention} - \text{oldest unconsumed record age}
\]

Nếu headroom nhỏ hơn thời gian drain dự kiến cộng với thời gian ứng phó, cần nâng mức cảnh báo. Khi tính, xem cả retention theo byte và disk capacity vì record có thể bị xóa sớm hơn mốc thời gian.

## 14. Kiểm tra Kafka bằng command line

Các lệnh Kafka CLI hữu ích để xem consumer group và topic. Cần dùng đúng bootstrap server, security config và quyền truy cập của môi trường.

### Xem lag của consumer group

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1.example.internal:9092 \
  --describe \
  --group jaeger-ingester
~~~

Kết quả thường cho biết topic, partition, current/committed offset, log end offset và lag. Tên cột thay đổi theo Kafka version. Nếu dùng SASL/TLS, thêm tùy chọn command-config trỏ đến file cấu hình bảo mật đã được cấp quyền; không đưa password vào command line.

### Xem trạng thái consumer group

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1.example.internal:9092 \
  --describe \
  --group jaeger-ingester \
  --state
~~~

Tùy Kafka version, có thể xem thêm members và assignments bằng các tùy chọn được hỗ trợ. Nếu lệnh không nhận flag, kiểm tra help của đúng bản CLI thay vì suy ra từ ví dụ phiên bản khác.

### Xem topic và partition

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-1.example.internal:9092 \
  --describe \
  --topic jaeger-traces
~~~

Kiểm tra partition count, leader, replicas và ISR. Lệnh mô tả topic không thay thế metric thời gian thực về produce/fetch latency hoặc disk.

### Kiểm tra cấu hình topic

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1.example.internal:9092 \
  --entity-type topics \
  --entity-name jaeger-traces \
  --describe
~~~

Đọc retention, cleanup policy và các override đang áp dụng. Không thay đổi config khi chỉ đang điều tra; việc thay đổi retention/replication cần quy trình vận hành riêng.

## 15. Phân tích lag theo từng tình huống

### Tình huống A: lag tăng, broker khỏe, storage chậm

Dấu hiệu:

- Broker online và partition có leader.
- Under-replicated partitions bằng không hoặc ổn định.
- Consumer fetch rate có thể bình thường.
- Storage write latency hoặc rejected writes tăng.
- Lag tăng cùng thời điểm storage gặp vấn đề.

Hướng xử lý:

1. Kiểm tra storage capacity, disk, shard/index và connection pool.
2. Xem ingester có retry write hay bị block.
3. Xác định commit offset xảy ra trước hay sau write.
4. Không tăng consumer concurrency nếu storage đã quá tải.
5. Khôi phục storage và theo dõi drain rate.

### Tình huống B: lag tăng ở một partition

Dấu hiệu:

- Lag partition lệch lớn so với phần còn lại.
- Tổng producer rate không tăng bất thường.
- Consumer group vẫn có member hoạt động.

Hướng xử lý:

1. Xác định consumer được gán partition nóng.
2. Kiểm tra key distribution và record size.
3. Tìm producer/key tạo nhiều record vào partition.
4. Kiểm tra consumer processing time của partition.
5. Xem có thể cân bằng key hoặc tăng partition trong một thay đổi có kiểm soát hay không.

Thêm consumer không thể chia một partition cho hai consumer trong cùng group ở cùng thời điểm. Phải xử lý nguyên nhân skew hoặc thay đổi partitioning.

### Tình huống C: lag tăng cùng rebalance

Dấu hiệu:

- Rebalance count tăng.
- Consumer member join/leave liên tục.
- Lag tăng theo từng đợt.
- Log có timeout, heartbeat hoặc poll interval warnings.

Hướng xử lý:

1. Kiểm tra Pod restart, OOMKilled và deployment rollout.
2. Kiểm tra network giữa consumer và broker.
3. Đo thời gian xử lý mỗi poll/batch.
4. Đối chiếu max poll interval, heartbeat/session timeout và batch size.
5. Kiểm tra partition assignment strategy.
6. Giảm rebalance do rollout đồng thời nếu có thể.

Không tăng timeout một cách mù quáng. Nếu xử lý một batch thực sự quá lâu, cần tối ưu batch/processing hoặc tách công việc.

### Tình huống D: broker disk gần đầy

Dấu hiệu:

- Disk usage tăng nhanh.
- Produce latency hoặc error tăng.
- Log retention cleanup không giải phóng đủ dung lượng.
- Broker có thể mất khả năng ghi hoặc replica tụt.

Hướng xử lý:

1. Xác định topic/partition chiếm disk.
2. Kiểm tra retention time/bytes và segment size.
3. Xác minh record có còn cần để consumer phục hồi không.
4. Mở rộng disk hoặc capacity theo quy trình broker.
5. Không giảm retention khi chưa đánh giá nguy cơ xóa record chưa consume.
6. Theo dõi ISR và broker health sau khi giải phóng/mở rộng.

### Tình huống E: lag bằng không nhưng trace không xuất hiện

Lag bằng không không đủ chứng minh pipeline tốt. Có thể:

- Producer không gửi record.
- Consumer group đọc nhầm topic hoặc group.
- Consumer commit offset nhưng storage write thất bại.
- Record bị filter/drop.
- Query Service trỏ storage khác.
- Sampling loại trace trước khi publish.
- Trace chưa được index hoặc query path đang lỗi.

Kiểm tra producer rate, consumer records processed, storage writes, trace ID test và Query Service. Dùng một trace tổng hợp có trace ID đã biết để kiểm tra end-to-end.

## 16. Runbook khi consumer lag tăng

Thực hiện theo thứ tự để tìm bottleneck:

1. Xác định cluster, topic, consumer group và thời điểm bắt đầu.
2. Xem lag tổng, lag theo partition và lag age.
3. So sánh producer records/bytes rate với consumer records/bytes rate.
4. Kiểm tra broker availability, offline partitions và ISR.
5. Kiểm tra disk, network, produce/fetch latency và throttling.
6. Kiểm tra consumer member count, assignment và rebalance.
7. Đo processing latency và storage write latency.
8. Kiểm tra retry, decode errors, dropped records và commit errors.
9. Ước lượng tốc độ tăng lag, thời gian drain và retention headroom.
10. Chọn hành động dựa trên bottleneck đã xác định.
11. Sau phục hồi, theo dõi lag giảm ổn định và trace ID test xuất hiện trong Jaeger.
12. Ghi lại thời gian backlog bắt đầu/kết thúc, số liệu peak và nguyên nhân.

### Hành động theo bottleneck

| Bottleneck | Hành động có thể cân nhắc |
|---|---|
| Producer/collector | Kiểm tra OTLP errors, exporter queue, retry và resource limit |
| Broker | Khôi phục broker, disk, network hoặc partition availability |
| Partition skew | Điều tra key distribution; thay partition strategy có kiểm thử |
| Consumer CPU | Tăng resource hoặc tối ưu decode/process nếu storage còn capacity |
| Consumer count | Tăng consumer đến giới hạn partition và downstream capacity |
| Storage | Khôi phục backend, điều chỉnh write throughput hoặc capacity |
| Rebalance | Ổn định rollout, network và consumer poll/heartbeat |
| Retention risk | Ưu tiên phục hồi consumer/storage; đánh giá retention/disk có kiểm soát |

Không xóa consumer group hoặc reset offset để làm lag về zero trong sự cố. Reset offset có thể bỏ qua dữ liệu chưa xử lý hoặc phát lại lượng lớn record, gây mất trace hoặc duplicate.

## 17. Tăng consumer và scale ingester

Tăng số consumer có thể tăng throughput nếu:

- Topic có đủ partition.
- Partition được phân phối hợp lý.
- Consumer có CPU/memory và network capacity.
- Storage chịu được write concurrency tăng.
- Không bị bottleneck ở broker fetch hoặc downstream.

Số consumer active trong một group không thể vượt số partition được gán. Consumer dư có thể ở trạng thái idle. Nếu storage đang chậm, tăng consumer có thể làm nhiều write request đồng thời hơn và khiến backend quá tải.

### Scale trong Kubernetes

Khi scale ingester deployment:

- Theo dõi consumer group rebalance và thời gian ổn định sau scale.
- Không scale lên/xuống liên tục theo metric lag nhiễu.
- Đặt resource requests/limits dựa trên tải thực tế.
- Kiểm tra Pod disruption và rollout strategy.
- Dùng PodDisruptionBudget phù hợp.
- Đảm bảo mỗi replica có config/credential giống nhau nhưng identity phù hợp.
- Kiểm tra shutdown behavior và offset commit khi Pod kết thúc.

Horizontal Pod Autoscaler chỉ dựa CPU có thể bỏ lỡ bottleneck ở storage hoặc broker. Nếu dùng lag để scale, cần smoothing, cooldown và giới hạn replica để tránh scale oscillation.

## 18. Kafka durability và cấu hình liên quan

Các cấu hình ảnh hưởng độ bền và khả năng phục hồi:

| Cấu hình | Vai trò | Lưu ý |
|---|---|---|
| Replication factor | Số replica của partition | Phải phù hợp số broker và mục tiêu availability |
| min.insync.replicas | Số replica in-sync tối thiểu cho produce với acks=all | Cân bằng availability và durability |
| Producer acks | Mức xác nhận từ broker | acks=all đợi ISR theo cấu hình |
| Idempotent producer | Giảm duplicate do retry ở producer protocol | Không bảo đảm exactly-once end-to-end |
| Retention | Thời gian/dung lượng giữ record | Phải đủ cho outage và drain window |
| Compression | Giảm network/disk bytes | Có trade-off CPU |
| Max message/batch size | Giới hạn record/batch | Phải tương thích producer, broker và consumer |
| Consumer offset policy | Vị trí bắt đầu khi không có offset hợp lệ | Cần hiểu nguy cơ replay hoặc bỏ qua dữ liệu |

Không áp dụng giá trị cấu hình mẫu cho mọi cluster. Đánh giá failure model, RPO/RTO, số broker, disk, throughput và quy trình restore. Replication factor cao không thay thế backup/DR cho mọi tình huống.

## 19. Retention, capacity và kế hoạch outage

Dung lượng topic cần dựa trên byte rate, retention window và replication factor. Ước lượng sơ bộ:

\[
\text{logical topic bytes} \approx
\text{ingest bytes per second} \times \text{retention seconds}
\]

Dung lượng vật lý toàn cluster còn phụ thuộc replication, compression, segment/index overhead và phân bố partition:

\[
\text{physical bytes} \approx
\text{logical bytes} \times \text{replication factor}
\]

Đây là ước lượng planning, không thay thế capacity test. Producer byte rate có thể thay đổi theo số span, attribute và compression ratio.

Khi chọn retention, cộng thời gian phát hiện sự cố, thời gian sửa broker/storage, thời gian khởi động consumer và thời gian drain backlog. Nếu thời gian phục hồi vượt retention headroom, record cũ có thể mất trước khi xử lý.

Không tăng retention mà không kiểm tra disk budget. Topic retention dài hơn có thể làm broker hết dung lượng nếu throughput tăng hoặc consumer ngừng lâu.

## 20. Trace completeness và end-to-end visibility

Consumer lag là một phần của khả năng quan sát. Để xác minh trace thực sự đi hết pipeline:

1. Tạo request test có trace ID xác định.
2. Xác nhận ứng dụng/SDK tạo span.
3. Kiểm tra collector accepted/exported spans.
4. Xác nhận producer publish record vào topic.
5. Xác nhận consumer group đọc và xử lý record.
6. Xác nhận storage ghi thành công.
7. Truy vấn trace ID qua Query Service.
8. Đo thời gian từ span creation đến khi query thấy trace.

Một canary trace định kỳ có thể phát hiện pipeline ngừng dù traffic production thấp. Dùng service/test environment riêng và tránh đưa dữ liệu nghiệp vụ nhạy cảm vào canary.

### Đo visibility delay

Ghi timestamp lúc tạo span hoặc phát canary và timestamp lúc truy vấn thành công. Chênh lệch này gồm SDK batching, collector, Kafka queue, consumer, storage/indexing và query delay. Không gán toàn bộ delay cho Kafka chỉ vì consumer lag đang hiện trên dashboard.

## 21. Bảo vệ Kafka và dữ liệu trace

Trace có thể chứa URL, exception, identifiers và attributes nhạy cảm. Kafka topic cần được bảo vệ như dữ liệu quan sát có thể tiết lộ thông tin nội bộ:

- Dùng TLS cho producer, consumer và broker.
- Dùng SASL hoặc cơ chế identity phù hợp với cluster.
- Áp dụng ACL theo topic và consumer group.
- Producer chỉ được ghi topic cần thiết.
- Ingester chỉ được đọc topic và quản lý offset group của mình.
- Giới hạn quyền tạo/xóa topic và thay đổi config.
- Bảo vệ credential bằng secret manager/Kubernetes Secret.
- Bật audit cho thay đổi ACL, topic và consumer group.
- Kiểm soát retention và quyền đọc dữ liệu ngoại tuyến.

Không dùng một SASL credential quản trị cho mọi collector và ingester. Credential riêng giúp thu hồi một workload mà không ảnh hưởng các thành phần khác.

## 22. Troubleshooting nhanh

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| Lag tăng trên mọi partition | Consumer thiếu capacity hoặc storage chậm | So sánh produce/consume rate và storage latency |
| Một partition lag cao | Hot key, record lớn hoặc consumer xử lý chậm | Xem per-partition lag và key distribution |
| Lag nhảy theo từng đợt | Rebalance, restart hoặc broker flap | Xem group state, Pod events và broker logs |
| Produce errors tăng | ISR thiếu, broker/disk/network lỗi hoặc quota | Kiểm tra broker health, ISR và throttling |
| Fetch latency cao | Broker/network/storage log chậm | Kiểm tra fetch metrics và disk I/O |
| Under-replicated partitions kéo dài | Replica không theo kịp leader | Kiểm tra broker load, network và replica placement |
| Lag bằng zero nhưng không có trace | Producer không gửi, commit sai timing, storage/query lỗi | Theo trace ID canary qua từng chặng |
| Lag tiến gần retention | Consumer outage kéo dài | Ước lượng headroom và ưu tiên phục hồi |
| Consumer restart liên tục | OOM, liveness probe hoặc config lỗi | Kiểm tra Pod status, logs và resource |
| Storage write errors nhưng lag không tăng | Offset có thể commit độc lập với storage write | Xác minh commit semantics và dropped/error metrics |

## 23. Bài thực hành: tạo backlog và quan sát phục hồi

Thực hiện trong môi trường lab, không gây quá tải production:

1. Khởi chạy pipeline collector → Kafka → ingester → storage với trace tổng hợp.
2. Ghi lại baseline producer rate, consumer rate, lag và trace visibility delay.
3. Giảm tốc hoặc tạm dừng consumer theo cách an toàn của lab.
4. Tiếp tục gửi trace với rate giới hạn và quan sát lag tăng.
5. Xem lag theo từng partition, broker health và topic disk usage.
6. Khởi động lại consumer và đo net drain rate.
7. Xác minh lag giảm, offset tiến và trace ID test truy vấn được.
8. Restart consumer trong khi có backlog để quan sát rebalance/offset behavior.
9. So sánh số trace gửi với số trace truy vấn được và điều tra duplicate/missing.
10. Ghi lại retention headroom và thời gian phục hồi.

Không dùng thao tác reset offset hoặc xóa topic để tạo lab trừ khi môi trường đã được cô lập và dữ liệu có thể bỏ. Mục tiêu là hiểu hành vi backlog, commit và recovery.

## 24. Checklist vận hành

Trước và trong production, xác nhận:

- Đã biết rõ Kafka component nào nằm giữa Jaeger ingest và storage.
- Đã ghi topic, partition, replication factor và consumer group.
- Lag tổng và lag theo partition được thu thập.
- Có producer rate, consumer rate, bytes rate và lag age.
- Có broker availability, offline partitions và under-replicated partitions.
- Có disk, network, produce/fetch latency và throttling.
- Có consumer member count, rebalance, processing latency và commit errors.
- Storage write success/failure được theo dõi riêng.
- Retention headroom lớn hơn thời gian phát hiện và phục hồi mục tiêu.
- Topic byte capacity đã tính đến replication và compression.
- Offset commit semantics và retry/drop behavior đã được xác minh.
- Credential producer/consumer tách riêng và ACL theo least privilege.
- Dashboard có trace ID canary và end-to-end visibility delay.
- Runbook chỉ rõ cách scale consumer, xử lý partition skew và phục hồi storage.
- Không reset offset/xóa topic khi chưa đánh giá tác động dữ liệu.

## 25. Nguyên tắc cần nhớ

- Consumer lag là khoảng cách offset giữa dữ liệu có sẵn và tiến độ consumer theo định nghĩa metric.
- Xem lag tổng cùng lag từng partition; một partition nóng có thể bị che bởi số tổng.
- Lag tính bằng record không tự cho biết thời gian chờ hoặc byte backlog.
- Khi tốc độ producer lớn hơn consumer, backlog tăng; muốn drain phải có tốc độ xử lý lớn hơn tốc độ đến.
- Broker khỏe không chứng minh ingester đã ghi trace vào storage.
- Theo dõi broker availability, leader, ISR, disk, network, produce/fetch và consumer group.
- Partition count giới hạn số consumer active trong một group; thêm consumer không tự chia một partition.
- Retention phải đủ cho thời gian phát hiện, phục hồi và drain; retention theo byte cũng có thể xóa dữ liệu sớm.
- Offset commit timing quyết định rủi ro duplicate hoặc bỏ qua record; không mặc định exactly-once end-to-end.
- Storage write errors, dropped records và trace visibility delay phải được theo dõi ngoài Kafka lag.
- Không reset offset hoặc xóa topic chỉ để đưa dashboard về trạng thái xanh.
- Bảo vệ topic, credential, ACL và trace payload theo cùng mức nhạy cảm của dữ liệu quan sát.

Kafka giúp pipeline Jaeger v2 hấp thụ burst và tách ingest khỏi storage, nhưng consumer lag là tín hiệu cần xử lý trước khi backlog chạm retention. Hãy quan sát tốc độ vào/ra, lag theo partition, sức khỏe broker, ISR, disk, rebalance và storage write cùng nhau. Khi biết rõ offset commit ở thời điểm nào và trace ID canary có thể đi hết pipeline, nhóm vận hành sẽ dự báo được thời gian phục hồi và giảm nguy cơ trace bị mất hoặc xuất hiện quá muộn.
