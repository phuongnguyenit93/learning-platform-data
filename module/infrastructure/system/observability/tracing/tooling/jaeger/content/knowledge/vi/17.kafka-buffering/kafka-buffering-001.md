# Khi nào thêm Kafka giữa collector và kho trace

Trong hệ thống Jaeger v2, ứng dụng gửi trace qua OTLP đến Collector, sau đó Collector chuyển span vào storage backend để Jaeger Query tìm kiếm. Khi lưu lượng tăng đột biến hoặc storage thường xuyên chậm hơn tốc độ tiếp nhận, Collector và storage bị ghép chặt về nhịp xử lý: backend chậm có thể làm queue tăng, gây backpressure và khiến dữ liệu bị từ chối hoặc mất khi bộ đệm đầy.

Thêm Apache Kafka giữa Collector và kho trace tạo một tầng đệm bền vững theo thời gian lưu của topic. Collector ghi telemetry vào Kafka; một nhóm consumer độc lập đọc lại và chuyển span đến Jaeger storage exporter. Cách này tách tốc độ nhận trace khỏi tốc độ ghi storage, hấp thụ burst, cho phép scale hai phía riêng và có thể tiếp tục xử lý sau khi storage tạm thời gián đoạn.

Kafka không phải thành phần bắt buộc của mọi triển khai Jaeger. Nó bổ sung broker, topic, partition, consumer group, vận hành dung lượng và thêm độ trễ. Chỉ nên đưa Kafka vào khi nhu cầu về buffering, cách ly lỗi, khả năng phát lại hoặc scale độc lập lớn hơn chi phí vận hành của một tầng trung gian.

## 1. Luồng dữ liệu khi có Kafka

Kiến trúc thường tách thành hai nhóm Collector:

```text
Ứng dụng / OpenTelemetry SDK
             |
             | OTLP
             v
Collector ingest
  OTLP receiver
  memory_limiter / batch
  Kafka exporter
             |
             | ghi record vào topic otel-traces
             v
        Apache Kafka
       [partitions]
             |
             | consumer group đọc record
             v
Collector storage-writer
  Kafka receiver
  batch / processors cần thiết
  Jaeger storage exporter
             |
             v
       Jaeger storage
             |
             v
     Jaeger Query / UI
```

Collector ingest chịu trách nhiệm tiếp nhận OTLP và ghi message vào Kafka. Collector storage-writer đọc message theo consumer group rồi ghi trace vào backend Jaeger. Jaeger Query tiếp tục đọc từ trace storage; UI không truy vấn trực tiếp Kafka.

Hai nhóm Collector có thể dùng cùng một loại binary nếu binary chứa đủ Kafka receiver/exporter và Jaeger storage exporter. Trong một số môi trường, nhóm ingest dùng OpenTelemetry Collector Contrib còn nhóm storage-writer dùng Jaeger v2. Cần xác minh các component có trong distribution và tương thích phiên bản trước khi triển khai; không phải mọi image Jaeger hoặc Collector tùy biến đều đóng gói cùng tập component.

## 2. Những vấn đề Kafka có thể giải quyết

Kafka hữu ích khi hệ thống gặp một hoặc nhiều tình huống sau:

| Tình huống | Vấn đề khi ghi trực tiếp | Vai trò của Kafka |
|---|---|---|
| Lưu lượng burst | Storage không kịp xử lý lượng span tăng đột ngột | Topic hấp thụ message trong thời gian consumer xử lý chậm hơn producer |
| Storage bảo trì hoặc gián đoạn ngắn | Collector không thể đẩy span đến backend | Consumer có thể tạm dừng; message còn trong retention để xử lý sau khi storage phục hồi |
| Cần scale ingest và storage độc lập | Tăng Collector đồng thời có thể làm storage quá tải | Tách nhóm producer và consumer, điều chỉnh số replica riêng |
| Nhiều nguồn telemetry | Nhiều ứng dụng/cluster cùng đẩy dữ liệu vào một điểm ghi | Topic và consumer group tạo ranh giới vận hành, giúp quản lý lưu lượng tập trung |
| Cần phát lại dữ liệu | Khi pipeline lỗi, dữ liệu đã đọc có thể khó tái xử lý | Có thể reset offset hoặc tạo consumer group mới để đọc lại trong thời gian retention |
| Cần cách ly sự cố downstream | Backend chậm lan ngược đến ứng dụng | Kafka tạo lớp đệm giữa ingestion và storage writer |

Kafka đặc biệt có giá trị khi storage có thời gian gián đoạn dự kiến hoặc tốc độ ghi biến động, còn yêu cầu giữ trace cho phép trì hoãn việc xuất hiện trên Jaeger UI. Nếu hệ thống cần trace xuất hiện gần như tức thì và storage đã đáp ứng ổn định, thêm Kafka có thể chỉ làm tăng độ trễ và điểm cần vận hành.

## 3. Khi nào chưa cần thêm Kafka?

Không nên thêm broker chỉ vì kiến trúc có nhiều service hoặc vì Kafka đã được dùng cho nghiệp vụ khác. Ghi trực tiếp từ Collector đến Jaeger storage thường phù hợp khi:

- Lưu lượng nhỏ hoặc ổn định, storage đáp ứng throughput và latency mục tiêu.
- `batch`, retry và sending queue của exporter đã xử lý được burst ngắn.
- Không cần phát lại trace sau khi downstream gặp lỗi.
- Đội vận hành chưa có năng lực theo dõi partition, consumer lag, retention và broker availability.
- Mục tiêu là giảm độ trễ end-to-end và giảm số thành phần cần bảo trì.

Trước khi đưa Kafka vào, đo receiver accepted/refused spans, exporter sent/failed spans, queue utilization, storage write latency và thời gian phục hồi khi backend chậm. Nếu chỉ thiếu một ít năng lực ghi, mở rộng storage hoặc điều chỉnh batch/queue có thể đơn giản và ít rủi ro hơn.

Một sending queue trong Collector cũng có thể làm phẳng burst ngắn. Nếu queue hỗ trợ persistent storage và được cấu hình phù hợp, nó còn có thể giữ dữ liệu qua một số lần restart. Tuy nhiên, queue cục bộ gắn với Collector không cung cấp cùng khả năng chia sẻ, retention và phát lại độc lập như Kafka. Chọn cơ chế theo thời gian đệm, phạm vi lỗi và nhu cầu replay thực tế.

## 4. Kafka là buffer, không phải trace storage

Kafka giữ message trong topic theo retention policy. Sau khi consumer đọc và chuyển span đến Jaeger storage, trace vẫn cần được ghi vào backend mà Jaeger Query hỗ trợ. Kafka không tự cung cấp Search UI, service dependency view hoặc trace query như Jaeger.

Phân biệt các lớp:

| Lớp | Nhiệm vụ | Dữ liệu được giữ |
|---|---|---|
| Collector ingest | Nhận OTLP, xử lý ban đầu và gửi Kafka | Bộ đệm/queue ngắn hạn trong tiến trình |
| Kafka | Đệm message, phân phối cho consumer và giữ theo retention | Record OTLP đã serialize trong topic |
| Collector storage-writer | Đọc message, xử lý tiếp và export | Buffer/queue của consumer pipeline |
| Jaeger storage | Lưu trace để truy vấn | Span và index/metadata theo backend |
| Jaeger Query/UI | Tìm trace, xem span và phân tích | Không dùng Kafka làm nguồn Search trực tiếp |

Khi Kafka hoạt động nhưng storage-writer dừng, trace chưa được chuyển vào Jaeger storage nên chưa xuất hiện trong Search. Khi consumer bắt kịp, trace mới được ghi và xuất hiện theo độ trễ xử lý. Đây là eventual visibility, không phải mất dữ liệu nếu message vẫn còn trong topic và consumer tiếp tục đọc thành công.

## 5. Mẫu cấu hình Collector ingest với Kafka exporter

OpenTelemetry Collector Contrib cung cấp Kafka exporter. Pipeline ingest có thể nhận OTLP, áp dụng processor rồi ghi trace vào topic ở định dạng OTLP Protobuf:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  kafka:
    brokers: [kafka-0:9092, kafka-1:9092, kafka-2:9092]
    topic: otel-traces
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka]
```

Đây là cấu hình minh họa cho Collector có Kafka exporter. Endpoint broker, TLS, SASL, topic, producer settings và batch size phải được đặt theo cluster thực tế. Với production, không dùng plaintext broker hoặc bỏ xác thực chỉ để giữ cấu hình ngắn.

`encoding: otlp_proto` cho phép Kafka receiver tương ứng giải mã dữ liệu theo định dạng OTLP Protobuf. Hai đầu producer/consumer phải thống nhất topic và encoding. Nếu dùng encoding khác, kiểm tra khả năng tương thích của cả exporter và receiver trước khi triển khai.

## 6. Mẫu cấu hình storage-writer với Kafka receiver

Nhóm storage-writer dùng Kafka receiver để đọc topic và chuyển telemetry vào Jaeger storage exporter:

```yaml
receivers:
  kafka:
    brokers: [kafka-0:9092, kafka-1:9092, kafka-2:9092]
    topic: otel-traces
    group_id: jaeger-storage-writers
    encoding: otlp_proto

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

extensions:
  jaeger_storage:
    backends:
      primary:
        # Khai báo backend trace storage thực tế tại đây.
        # Ví dụ: Elasticsearch, OpenSearch hoặc backend được hỗ trợ.
        some_backend: {}

  jaeger_query:
    storage:
      traces: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [kafka]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Phần `some_backend` là placeholder để chỉ vị trí cấu hình storage; phải thay bằng cấu hình backend hợp lệ của Jaeger release đang dùng. Trong mô hình tách vai trò, chỉ bật Query extension ở nhóm cần phục vụ truy vấn; storage-writer thuần túy có thể chỉ cần storage extension và exporter. Kafka receiver phải có trong binary của nhóm consumer. Nếu Jaeger distribution không chứa component Kafka receiver, cần dùng distribution phù hợp hoặc build custom bằng OCB.

Không đặt `localhost:9092` trong cấu hình Pod Kubernetes trừ khi broker thực sự chạy trong cùng network namespace. Dùng DNS Service hoặc địa chỉ broker được cluster cung cấp. Cấu hình TLS/SASL cần thống nhất với broker và secret nên được mount hoặc inject từ hệ thống quản lý bí mật.

## 7. Topic, partition và consumer group

Topic là luồng message được chia thành các partition. Kafka đảm bảo thứ tự trong từng partition, không đảm bảo thứ tự toàn cục giữa mọi partition. Trong một consumer group, mỗi partition tại một thời điểm được gán cho tối đa một consumer đang hoạt động.

Các quyết định thiết kế quan trọng:

- **Topic:** tách trace khỏi log/metric nếu cần chính sách retention, quyền truy cập hoặc throughput riêng.
- **Partition count:** quyết định mức song song tối đa của một consumer group và ảnh hưởng phân bố tải.
- **Replication factor:** quyết định số bản sao partition trên các broker; tăng replication cải thiện khả năng chịu lỗi nhưng tăng dung lượng và traffic nội bộ.
- **Consumer group:** xác định nhóm storage-writer cùng chia sẻ việc đọc topic.
- **Retention:** giới hạn thời gian hoặc dung lượng message được giữ, kể cả message đã được consumer đọc.
- **Key/partitioning:** ảnh hưởng việc message cùng trace có được đưa về cùng partition hay không.

Không đặt số partition chỉ theo số Pod dự kiến. Đo throughput mỗi partition, kích thước message, số consumer, khả năng ghi của storage và chi phí rebalance. Tăng consumer vượt số partition không làm tăng song song đọc trong cùng group; consumer dư sẽ không được gán partition.

### Định tuyến theo trace ID khi cần xử lý theo trace

Nếu pipeline phía sau Kafka có tail sampling hoặc processor cần giữ trạng thái trên toàn bộ trace, các span thuộc cùng trace phải đến cùng consumer/instance trong cửa sổ xử lý. Có thể dùng partition key dựa trên trace ID nếu Kafka exporter hỗ trợ cấu hình partition traces by ID trong phiên bản đang triển khai. Hãy xác minh cấu hình và test thực tế; nếu mỗi message chứa nhiều trace hoặc exporter không partition theo trace ID, không được giả định các span cùng trace sẽ luôn nằm cùng partition.

Nếu consumer chỉ ghi span độc lập vào storage và không chạy tail sampling, yêu cầu cùng trace trên một consumer có thể không bắt buộc. Jaeger Query có thể ghép các span theo trace ID từ storage, miễn là các span được ghi đầy đủ và backend hỗ trợ truy vấn nhất quán.

## 8. Tính dung lượng buffer và retention

Kafka chỉ bảo vệ dữ liệu trong giới hạn dung lượng và retention. Cần tính theo tốc độ byte thực tế, không chỉ theo số span.

Ước lượng dung lượng topic:

\[
\text{Dung lượng logic} \approx \text{ingest bytes/second} \times \text{retention seconds}
\]

Dung lượng vật lý còn phụ thuộc replication factor, compression, segment/index overhead và headroom vận hành.

Ví dụ, hệ thống ghi trung bình 60 MB/s và muốn giữ 30 phút dữ liệu:

\[
60\text{ MB/s} \times 1800\text{ s} = 108\text{ GB}
\]

Với replication factor 3, dung lượng dữ liệu nhân bản xấp xỉ 324 GB trước khi tính compression, index/segment overhead và vùng trống an toàn. Đây là ước lượng; hãy dùng byte rate đo được từ producer/broker và test compression bằng payload trace thật.

Retention cần bao phủ thời gian storage có thể gián đoạn cộng thời gian consumer bắt kịp backlog. Nếu backend ngừng 20 phút và consumer cần thêm 25 phút để xử lý backlog, retention phải đủ lớn để message cũ nhất chưa được xử lý không hết hạn trong khoảng thời gian đó. Tăng retention mà không tăng dung lượng broker có thể khiến disk đầy; cần tính cả hai cùng lúc.

## 9. Độ bền và ngữ nghĩa giao nhận

Kafka có thể giữ message bền vững khi producer và broker được cấu hình phù hợp. Tuy nhiên, “đã gửi thành công vào Kafka” và “đã lưu thành công vào Jaeger storage” là hai mốc khác nhau.

Để tăng độ bền của Kafka:

- Chọn replication factor phù hợp với số broker và yêu cầu chịu lỗi.
- Cấu hình `min.insync.replicas` để broker từ chối ghi khi không đủ replica đồng bộ theo chính sách.
- Producer dùng acknowledgment mạnh, thường là `acks=all`, nếu exporter hỗ trợ cấu hình đó.
- Bật TLS/SASL và ACL giới hạn quyền ghi/đọc topic.
- Theo dõi under-replicated partitions, offline partitions và disk capacity.
- Kiểm thử broker restart/failure để xác nhận hành vi thực tế.

Ở đầu consumer, offset commit và việc chuyển tiếp đến storage phải được hiểu theo semantics của Kafka receiver phiên bản đang dùng. Nếu offset được commit trước khi storage ghi thành công, sự cố giữa hai bước có thể làm mất dữ liệu. Nếu offset chỉ được commit sau khi chuyển tiếp, crash hoặc retry có thể khiến message được xử lý lại và tạo bản ghi trùng. Vì vậy, không mặc định pipeline Kafka → Jaeger có exactly-once end-to-end; hãy thiết kế để chấp nhận khả năng duplicate và xác minh retry/commit behavior của component.

Idempotent producer giúp hạn chế duplicate do retry ở phía Kafka producer trong phạm vi Kafka protocol, nhưng không tự tạo exactly-once cho toàn bộ chuỗi consumer → Jaeger storage. Backend trace và exporter cần được đánh giá riêng về xử lý ghi lặp.

## 10. Kafka không khôi phục span đã bị sampling hoặc mất trước producer

Kafka chỉ lưu telemetry mà producer gửi thành công. Nếu SDK head-sampling loại trace trước khi export, Kafka không thể khôi phục trace đó. Nếu Collector ingest filter hoặc drop span trước Kafka exporter, message cũng không xuất hiện trong topic.

Với tail sampling, phải đặt processor ở nơi có thể quan sát đủ span của cùng trace. Nếu tail sampling chạy sau Kafka, partitioning theo trace ID và định tuyến consumer là yếu tố quan trọng để các span không bị tách sang nhiều instance. Nếu tail sampling chạy trước Kafka, Collector cần giữ đủ trạng thái và nhận đủ span trước khi quyết định; điều này có thể yêu cầu routing và capacity riêng.

Kafka cũng không tự sửa trace context propagation. Nếu ứng dụng downstream tạo trace ID mới vì mất `traceparent` hoặc B3, broker chỉ lưu các span rời rạc như producer gửi. Kiểm tra propagation ở ứng dụng/gateway độc lập với việc thêm buffer.

## 11. Backpressure và consumer lag

Consumer lag là số message hoặc offset mà consumer group còn chậm so với đầu topic. Khi storage chậm, consumer đọc ít hơn producer ghi; lag tăng. Kafka giữ backlog trong retention, nhưng nếu tốc độ tiêu thụ lâu dài thấp hơn tốc độ ingest thì lag sẽ tiếp tục tăng đến khi chạm giới hạn retention hoặc disk.

Ví dụ:

- Producer ghi 40.000 span/s.
- Storage-writer xử lý 25.000 span/s.
- Backlog tăng khoảng 15.000 span/s nếu các tốc độ này giữ ổn định.

Khi storage phục hồi, consumer cần có throughput cao hơn producer trong một khoảng thời gian để vừa xử lý dữ liệu mới vừa giảm backlog. Nếu consumer chỉ xử lý đúng bằng tốc độ producer, lag sẽ không giảm.

Các biện pháp xử lý:

1. Xác định storage là nút nghẽn hay consumer bị giới hạn CPU/memory/network.
2. Kiểm tra số partition và consumer; chỉ scale consumer khi còn partition chưa được khai thác.
3. Tối ưu batch và exporter theo khả năng storage.
4. Mở rộng storage hoặc tăng năng lực ghi nếu backend là giới hạn thực sự.
5. Tạm giảm ingest hoặc sampling có chủ đích nếu backlog vượt khả năng phục hồi.
6. Tăng retention/dung lượng chỉ khi broker còn headroom và đã tính lại capacity.

Không xóa offset hoặc reset consumer group để “làm lag về 0” trong production nếu chưa có quyết định rõ về việc bỏ dữ liệu. Hành động đó có thể bỏ qua message chưa được ghi vào Jaeger.

## 12. Vận hành và quan sát Kafka buffer

Khi có Kafka, cần quan sát cả hai phía của broker và Collector:

| Lớp | Metric/log cần theo dõi | Ý nghĩa |
|---|---|---|
| Collector ingest | Receiver accepted/refused spans, exporter send errors, queue size, send latency | Có nhận đủ span và ghi Kafka thành công không? |
| Kafka producer | Record send rate, request latency, retry, error, bytes out | Producer có gửi nhanh và ổn định không? |
| Kafka broker | Disk usage, bytes in/out, under-replicated/offline partitions, request latency | Broker có đủ tài nguyên và replica khỏe không? |
| Kafka consumer | Consumer lag, records consumed, rebalance, commit errors | Consumer có bắt kịp và duy trì tiến độ không? |
| Storage-writer | Receiver accepted/refused, exporter sent/failed, queue, memory, CPU | Consumer pipeline có chuyển dữ liệu xuống storage thành công không? |
| Jaeger storage | Write latency, rejected writes, disk/heap, index errors | Backend có ghi span và phục vụ Query được không? |

Metric name phụ thuộc Kafka exporter/receiver, broker exporter và phiên bản Collector. Dùng metric thực tế được expose trong môi trường, đặt dashboard cho producer rate, consumer lag và storage write latency trên cùng trục thời gian.

Một cảnh báo quan trọng là consumer lag tăng liên tục hoặc thời gian ước lượng bắt kịp vượt quá retention còn lại. Cảnh báo khác gồm offline partition, under-replicated partition kéo dài, broker disk gần đầy, exporter send errors và storage rejected writes.

## 13. Bảo mật và dữ liệu nhạy cảm

Trace có thể chứa URL, SQL, user attributes, exception message hoặc metadata nhạy cảm. Kafka tạo thêm một nơi lưu dữ liệu này và thêm principal có quyền truy cập.

- Bật TLS giữa Collector và broker.
- Dùng SASL hoặc cơ chế xác thực được nền tảng hỗ trợ.
- Cấp ACL chỉ cho ingest producer ghi topic cần thiết và storage-writer consumer đọc topic/commit group tương ứng.
- Bảo vệ Kafka UI, broker admin API và log consumer.
- Đặt retention phù hợp với chính sách dữ liệu và yêu cầu xóa.
- Redact dữ liệu nhạy cảm trước Kafka exporter nếu không muốn dữ liệu xuất hiện trong topic.
- Quản lý certificate, password và SASL secret qua Secret/secret manager.

Nếu cần xóa trace theo yêu cầu, cần xem xét cả bản đã ghi vào Jaeger storage, bản còn trong Kafka retention, backup và bản sao broker. Xóa trace khỏi storage không tự xóa message đã được Kafka giữ trước đó.

## 14. Các lỗi thường gặp khi thêm Kafka

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Collector ingest không gửi được Kafka | DNS/port sai, TLS/SASL sai, ACL thiếu hoặc broker unavailable | Kiểm tra exporter log, broker endpoint, certificate và ACL |
| Kafka có message nhưng Jaeger không thấy trace | Storage-writer chưa chạy, group ID sai, receiver không đọc topic hoặc exporter/storage lỗi | Kiểm tra consumer group, lag, receiver logs và Jaeger storage exporter |
| Consumer lag tăng mãi | Storage chậm, ít partition, consumer thiếu tài nguyên hoặc lỗi retry | So sánh producer/consumer rate, storage latency và partition assignment |
| Một trace thiếu span | Head/tail sampling, filter, propagation hoặc message chưa tiêu thụ hết | Kiểm tra SDK, pipeline, partition key và trace ID |
| Trace xuất hiện trễ | Consumer lag, batch timeout hoặc storage indexing delay | Theo dõi thời gian từ Kafka produce đến consume và Search visibility |
| Có trace/span trùng | Message được đọc lại sau retry/rebalance hoặc producer gửi lặp | Kiểm tra offset/commit, retry semantics và đường gửi kép |
| Message hết hạn trước khi consume | Retention ngắn hoặc backlog kéo dài | So sánh oldest unconsumed message age với retention và tăng capacity có kế hoạch |
| Broker disk đầy | Retention/replication lớn hơn capacity hoặc ingest vượt dự kiến | Kiểm tra bytes in, disk, replication factor và retention policy |
| Consumer rebalances liên tục | Consumer restart, timeout, tải xử lý quá lâu hoặc group config không phù hợp | Kiểm tra pod restarts, poll/processing time và group events |

## 15. Quy trình quyết định và triển khai từng bước

Trước khi thêm Kafka, ghi rõ yêu cầu cần giải quyết: burst bao lâu, storage có thể gián đoạn bao lâu, cần replay đến mức nào, độ trễ trace tối đa và ai chịu trách nhiệm vận hành broker.

Quy trình triển khai:

1. Đo throughput span/byte, burst peak, storage write latency và queue hiện tại.
2. Xác định thời gian buffer cần thiết và tính retention/disk theo replication factor.
3. Chọn topic, partition, consumer group, key strategy và encoding.
4. Xác minh Kafka exporter/receiver có trong Collector/Jaeger binary; bổ sung component bằng custom distribution nếu cần.
5. Cấu hình TLS/SASL, ACL, producer acknowledgment và broker replication.
6. Triển khai ingest Collector ghi topic; xác nhận message được produce.
7. Triển khai storage-writer consumer đọc topic và ghi Jaeger storage.
8. Kiểm tra trace ID mẫu trong Jaeger Search và đối chiếu với message/consumer metrics.
9. Tạo thử tình huống storage chậm hoặc dừng ngắn trong staging; xác nhận lag tăng nhưng message còn trong retention.
10. Khôi phục storage, xác nhận consumer bắt kịp và trace xuất hiện đầy đủ.
11. Kiểm tra restart/rebalance, duplicate, retention expiry và broker failure theo kịch bản đã duyệt.
12. Thiết lập dashboard/cảnh báo và runbook cho producer, broker, consumer và storage.

## 16. Bài thực hành: hấp thụ một đợt storage outage ngắn

Thực hiện trong môi trường staging có Kafka và Jaeger v2:

1. Cấu hình Collector ingest nhận OTLP và xuất `otlp_proto` vào topic `otel-traces`.
2. Cấu hình storage-writer dùng Kafka receiver với consumer group `jaeger-storage-writers` và Jaeger storage exporter.
3. Gửi một tập trace có trace ID đã ghi lại; xác nhận producer rate và consumer lag gần 0.
4. Tạm dừng storage-writer hoặc mô phỏng storage không nhận ghi trong thời gian ngắn theo kế hoạch thử nghiệm.
5. Tiếp tục gửi trace; xác nhận message tiếp tục được ghi vào Kafka và consumer lag tăng.
6. Theo dõi broker disk, oldest message age và retention còn lại.
7. Khôi phục storage-writer/backend; quan sát consumer lag giảm.
8. Tìm các trace ID đã gửi trong Jaeger UI sau khi consumer xử lý xong.
9. Kiểm tra log exporter, số span accepted/sent/failed và khả năng có duplicate.

Kết quả đạt yêu cầu khi trace đã được producer xác nhận ghi vào Kafka vẫn được storage-writer chuyển đến Jaeger sau khi backend phục hồi, lag giảm về mức ổn định và các trace ID mẫu tìm thấy trong Jaeger. Bài thực hành cũng cần ghi nhận độ trễ tăng thêm và dung lượng buffer đã tiêu thụ.

## 17. Checklist trước khi đưa Kafka vào production

- [ ] Có số liệu chứng minh cần buffer, replay hoặc tách scale ingest/storage.
- [ ] Đã so sánh với batch, retry và persistent sending queue của Collector.
- [ ] Kafka exporter/receiver tương thích và có trong distribution được triển khai.
- [ ] Producer và consumer dùng cùng topic, encoding và schema.
- [ ] Partition count đủ cho throughput và mức song song của consumer group.
- [ ] Đã quyết định partition key; nếu tail sampling, đã xác minh span cùng trace được định tuyến cùng consumer.
- [ ] Replication factor, `min.insync.replicas`, producer acknowledgment và retry phù hợp mục tiêu độ bền.
- [ ] Retention/dung lượng đủ cho outage dự kiến cộng thời gian catch-up.
- [ ] Có cảnh báo consumer lag, oldest message age, broker disk và partition health.
- [ ] Có TLS/SASL, ACL và quản lý secret.
- [ ] Đã hiểu offset commit, retry và khả năng duplicate; không giả định exactly-once end-to-end.
- [ ] Đã thử storage outage, consumer restart, rebalance và broker failure ở staging.
- [ ] Jaeger Search xác nhận trace xuất hiện sau khi consumer ghi storage.
- [ ] Có runbook replay, reset offset và xử lý retention expiry được phê duyệt.

Thêm Kafka giữa Collector và kho trace khi cần một lớp đệm bền vững có thể hấp thụ burst, cách ly sự cố storage, scale ingest và storage độc lập hoặc phát lại message trong retention. Để kiến trúc có ích, cần thiết kế topic/partition, consumer group, durability, retention và giám sát lag cùng nhau. Kafka không thay thế Jaeger storage, không khôi phục trace đã bị sampling trước producer và không tự bảo đảm exactly-once; lợi ích của nó chỉ đạt được khi nhóm vận hành có khả năng quản lý broker và xử lý backlog.

## Tài liệu tham khảo

- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry Collector Contrib - Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector Contrib - Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
- [Apache Kafka - Design](https://kafka.apache.org/documentation/#design)
- [Apache Kafka - Consumer Configurations](https://kafka.apache.org/documentation/#consumerconfigs)
