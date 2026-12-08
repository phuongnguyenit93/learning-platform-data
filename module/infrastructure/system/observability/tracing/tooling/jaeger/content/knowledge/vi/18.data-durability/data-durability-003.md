# Truyền lỗi ghi ngược qua toàn pipeline đến bên gửi

Một pipeline tracing chỉ đáng tin cậy khi hệ thống có thể phân biệt rõ dữ liệu đã được lưu, đang chờ xử lý hay đã bị từ chối. Khi ứng dụng gửi span qua OTLP tới Jaeger v2, lỗi có thể phát sinh ở receiver, processor, exporter, storage backend hoặc một tầng trung gian như Kafka. Nếu lỗi không được truyền ngược đúng cách, ứng dụng có thể nhận phản hồi thành công dù span chưa được lưu bền vững. Ngược lại, nếu pipeline trả lỗi sau khi dữ liệu đã được ghi, ứng dụng có thể retry và tạo bản ghi trùng.

Truyền lỗi ngược (error propagation) là cơ chế đưa kết quả xử lý từ tầng cuối về phía gửi. Cơ chế này phụ thuộc vào việc từng bước xử lý đồng bộ hay bất đồng bộ, nơi dữ liệu được xác nhận, cách retry hoạt động và thời điểm consumer commit offset. Không thể chỉ bật retry ở SDK rồi mặc định toàn tuyến sẽ không mất trace.

Bài viết này phân tích đường đi của lỗi trong Jaeger v2 và OpenTelemetry Collector, phân biệt phản hồi OTLP với xác nhận của queue/broker, cách thiết kế backpressure và retry, cũng như cách kiểm thử để biết chính xác bên gửi đang được xác nhận điều gì.

## 1. Đường đi của một span và đường đi của lỗi

Trong đường truyền trực tiếp, ứng dụng gửi OTLP tới Jaeger v2. Receiver chuyển dữ liệu qua processor rồi exporter ghi vào storage. Nếu mỗi bước trả kết quả đồng bộ và không có buffer bất đồng bộ, lỗi từ tầng sau có thể được trả ngược về receiver và trở thành phản hồi cho ứng dụng.

~~~text
Ứng dụng / OTLP exporter
          |
          | 1. Export request
          v
     OTLP receiver
          |
          v
       Processor
          |
          v
   Jaeger storage exporter
          |
          v
     Storage backend

Lỗi ghi storage
     |
     v
Exporter trả lỗi
     |
     v
Processor/receiver trả lỗi
     |
     v
OTLP response tới ứng dụng
~~~

Sơ đồ là đường đi logic. Trong thực tế, processor hoặc exporter có thể đệm dữ liệu, gửi nền hoặc retry. Khi đó, receiver có thể trả thành công ngay sau khi dữ liệu được nhận vào buffer, trước khi storage hoàn tất ghi. Nếu lỗi chỉ xuất hiện sau thời điểm đó, không còn request đồng bộ để trả lỗi về ứng dụng.

Vì vậy, cần xác định rõ mỗi phản hồi thành công có nghĩa gì:

- Receiver đã nhận payload vào bộ nhớ.
- Collector đã đưa payload vào queue.
- Kafka broker đã xác nhận record theo cấu hình acknowledgement.
- Storage exporter đã ghi dữ liệu vào backend.
- Dữ liệu đã có thể được Query service đọc.

Đây là các mốc khác nhau. Một pipeline có thể hoàn thành mốc trước nhưng chưa hoàn thành mốc sau.

## 2. Error propagation trong đường OTLP đồng bộ

Với OTLP/gRPC hoặc OTLP/HTTP trực tiếp, client gửi một Export request và chờ response. Nếu receiver gọi downstream consumer đồng bộ và downstream trả lỗi trước khi receiver kết thúc, receiver có thể trả trạng thái lỗi cho client.

Ví dụ luồng:

1. SDK tạo batch span.
2. OTLP exporter gửi batch tới Jaeger v2.
3. OTLP receiver decode request.
4. Pipeline chuyển batch tới storage exporter.
5. Storage backend trả lỗi ghi.
6. Lỗi đi ngược qua pipeline nếu các component giữ nguyên lỗi.
7. Receiver trả response lỗi cho OTLP exporter.
8. SDK exporter quyết định retry, ghi log hoặc báo lỗi theo retry policy.

Nếu đường truyền thực sự đồng bộ, đây là cách gần nhất để ứng dụng biết việc ghi thất bại. Tuy nhiên, vẫn cần xác minh behavior của từng component: một processor có thể giữ batch trong buffer; exporter có thể queue request; một adapter có thể biến lỗi thành partial success hoặc một response khác.

Không phải mọi lỗi nội bộ đều được trả nguyên văn về client. Receiver có thể ánh xạ lỗi sang gRPC status hoặc HTTP status. Client thường chỉ nhận được mã trạng thái và thông tin lỗi đã được giao thức biểu diễn, không nhất thiết nhận stack trace của storage backend.

### Cấu hình pipeline trực tiếp minh họa

Ví dụ dưới đây cho thấy receiver, processor và Jaeger storage exporter nằm trong cùng traces pipeline:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: primary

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
    spike_limit_mib: 128

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [jaeger_storage_exporter]
~~~

Backend memory chỉ phù hợp cho ví dụ hoặc thử nghiệm; dữ liệu mất khi tiến trình dừng và không thể dùng để chứng minh durability production. Với backend thật, cấu hình storage extension theo release Jaeger v2 và driver tương ứng. Ví dụ cũng không bật batch processor hoặc exporter queue để làm rõ đường xử lý trực tiếp. Việc một lỗi cụ thể có được trả về OTLP hay không vẫn phải kiểm chứng với image và component đang triển khai.

## 3. Khi nào lỗi không thể truyền ngược?

Một ranh giới bất đồng bộ xuất hiện khi tầng nhận xác nhận dữ liệu trước khi tầng sau hoàn tất công việc. Sau ranh giới này, lỗi phát sinh muộn không thể được gắn vào response của request ban đầu.

Các ví dụ thường gặp:

- Batch processor gom span rồi gửi ở background.
- Exporter sending queue nhận request và trả thành công trước khi export hoàn tất.
- Kafka exporter nhận acknowledgement từ broker rồi consumer mới xử lý.
- Message broker giữ record trong retention để consumer xử lý sau.
- Một dịch vụ trung gian nhận request rồi chuyển tiếp bằng job nền.

Ví dụ với Kafka:

~~~text
Ứng dụng
   |
   | OTLP
   v
Collector producer
   |
   | produce record
   v
Kafka broker
   |
   | consumer đọc sau
   v
Jaeger v2 consumer pipeline
   |
   v
Storage backend

Ứng dụng nhận xác nhận từ Collector/Kafka path.
Storage error xảy ra sau đó không thể quay về request OTLP đã kết thúc.
~~~

Nếu Kafka đã xác nhận record, producer biết broker đã nhận record theo acknowledgement policy. Điều đó không chứng minh Jaeger consumer đã đọc hoặc storage đã ghi. Muốn theo dõi tới storage cần metrics, logs, consumer offset/lag, retry và một cơ chế đối soát riêng.

## 4. Phân biệt lỗi tức thời và lỗi xảy ra sau khi xác nhận

| Tình huống | Có thể trả lỗi cho bên gửi? | Cách xử lý |
|---|---|---|
| Receiver không decode được request | Có, trong response hiện tại | Client sửa payload hoặc cấu hình |
| Processor từ chối đồng bộ | Có thể, nếu lỗi được trả trước khi receiver kết thúc | Kiểm tra status và nguyên nhân |
| Storage exporter trả lỗi đồng bộ | Có thể, nếu pipeline không đệm bất đồng bộ | Client retry nếu lỗi tạm thời |
| Batch processor đã nhận batch rồi mới export lỗi | Thường không thể trả về request đã hoàn tất | Theo dõi exporter error và queue |
| Exporter queue đã nhận request rồi storage lỗi | Không thể trả lỗi muộn vào response cũ | Retry trong Collector, alert khi hết retry |
| Kafka broker từ chối produce trước acknowledgement | Có thể truyền lỗi về producer | Retry theo chính sách producer |
| Kafka đã ack nhưng consumer không ghi storage | Không thể trả về ứng dụng gốc | Consumer retry, lag monitoring và replay |
| Query chưa thấy trace ngay sau response thành công | Không nhất thiết là lỗi ghi | Kiểm tra eventual visibility, index và ingest delay |

Định nghĩa thành công phải gắn với một mốc xác nhận cụ thể. Nếu sản phẩm yêu cầu ứng dụng chỉ coi span đã lưu khi storage hoàn tất, cần đường xử lý đồng bộ hoặc một protocol xác nhận end-to-end riêng. Nếu chấp nhận queue-based buffering, ứng dụng cần hiểu rằng phản hồi thành công chỉ xác nhận đã tiếp nhận vào tầng trung gian.

## 5. Phân loại lỗi trước khi retry

Không phải lỗi nào cũng nên retry. Có thể chia thành ba nhóm:

### Lỗi tạm thời

Ví dụ:

- Storage timeout do tải tăng đột biến.
- Backend tạm unavailable khi restart hoặc failover.
- Network connection reset.
- Kafka broker tạm mất kết nối.
- Rate limit có thể phục hồi sau một khoảng chờ.

Những lỗi này có thể retry với exponential backoff và jitter, trong một khoảng thời gian hữu hạn.

### Lỗi cấu hình hoặc vĩnh viễn

Ví dụ:

- Endpoint hoặc protocol sai.
- Authentication/authorization thất bại.
- Schema hoặc encoding không tương thích.
- Payload không hợp lệ.
- Storage schema chưa được tạo hoặc migration không tương thích.
- Một field hoặc dữ liệu bị policy từ chối.

Retry liên tục không sửa được lỗi cấu hình. Cần báo lỗi rõ ràng, giữ bằng chứng và xử lý cấu hình hoặc dữ liệu.

### Lỗi một phần

Một request có thể được chấp nhận một phần. OTLP có cơ chế partial success để thông báo số span bị từ chối và thông tin liên quan. Client phải phân biệt response partial success với lỗi transport thông thường. Không giả định toàn bộ batch đã được lưu chỉ vì RPC không trả gRPC error; cũng không tự retry nguyên batch một cách mù quáng vì có thể gửi lại các span đã được chấp nhận.

Hãy ghi nhận số span bị từ chối, message đi kèm và phiên bản client/receiver. Nếu cần phục hồi phần bị từ chối, cần một quy trình xác định dữ liệu nào còn giữ được và cách gửi lại mà không gây duplicate ngoài ý muốn.

## 6. Retry ở SDK và retry ở Collector

Có thể có nhiều tầng retry:

- SDK/OTLP exporter retry request tới Collector.
- Collector exporter retry khi ghi storage hoặc gửi tới backend tiếp theo.
- Kafka producer retry khi ghi broker.
- Kafka consumer retry khi xử lý record hoặc export storage.
- Storage driver retry thao tác đọc/ghi theo behavior riêng.

Retry nhiều tầng có thể tăng xác suất phục hồi lỗi tạm thời, nhưng cũng làm khuếch đại tải khi backend đã quá tải. Nếu mỗi tầng retry trong thời gian dài, request có thể tồn tại lâu, queue tăng và latency lan rộng.

Thiết kế retry cần xác định:

1. Loại lỗi nào retry được.
2. Số lần hoặc tổng thời gian retry tối đa.
3. Initial interval, maximum interval và backoff.
4. Jitter để nhiều producer không retry cùng lúc.
5. Deadline của request và timeout của từng tầng.
6. Hành vi khi hết retry budget.
7. Cách báo lỗi hoặc lưu record để điều tra.

Retry policy của OTLP client và exporter helper không nhất thiết giống nhau. Dùng cấu hình và semantics của đúng component. Không giả định một giá trị retry ở SDK điều khiển retry ở Collector hoặc Kafka consumer.

## 7. Backpressure: làm chậm bên gửi khi pipeline đầy

Backpressure là cách báo cho upstream rằng downstream không thể nhận thêm dữ liệu ở tốc độ hiện tại. Nếu storage chậm, exporter queue đầy; khi đó Collector cần từ chối hoặc làm chậm việc nhận thêm thay vì tiếp tục tích lũy vô hạn trong RAM.

Một chuỗi backpressure có thể là:

~~~text
Storage latency tăng
       |
       v
Exporter xử lý chậm
       |
       v
Sending queue tăng
       |
       v
Queue đạt giới hạn
       |
       v
Collector không nhận thêm
       |
       v
OTLP receiver trả lỗi / từ chối
       |
       v
SDK giảm tốc độ hoặc retry theo policy
~~~

Backpressure chỉ có thể truyền tới ứng dụng nếu các tầng phía trước giữ liên kết đồng bộ hoặc queue từ chối trước khi xác nhận. Nếu một tầng đã nhận và trả thành công, lỗi ở phía sau cần được xử lý nội bộ.

Không đặt queue vô hạn. Queue lớn chỉ trì hoãn thời điểm đầy và có thể làm tăng memory usage, thời gian chờ, thời gian phục hồi và lượng dữ liệu mất khi tiến trình gặp sự cố. Chọn queue capacity dựa trên throughput, outage budget và tài nguyên.

## 8. Batch processor và exporter queue thay đổi semantics

Batch processor gom span theo kích thước hoặc thời gian để giảm số lần gọi exporter. Nó cải thiện hiệu năng nhưng thêm trạng thái buffer trong pipeline. Khi batch processor nhận dữ liệu và trả về trước lúc export, request OTLP ban đầu có thể đã được xác nhận. Nếu export sau đó lỗi, lỗi được ghi nhận ở tầng Collector và không thể quay về client cũ.

Exporter sending queue cũng có semantics tương tự: khi enqueue thành công, producer upstream có thể tiếp tục. Queue có thể nằm trong RAM hoặc dùng persistent storage extension nếu component hỗ trợ. Persistent queue tăng khả năng sống sót qua restart, nhưng không tự bảo đảm dữ liệu đã được ghi vào Jaeger storage.

Trước khi bật queue, xác minh:

- Exporter có hỗ trợ sending queue hay không.
- Queue được đặt trước hay sau retry theo semantics component.
- Queue size đo theo request, batch hay đơn vị khác.
- Queue nằm trong RAM hay persistent storage.
- Disk queue có đủ dung lượng và quyền ghi.
- Khi queue đầy, upstream nhận lỗi hay request bị drop.
- Khi retry hết thời gian, record được drop, báo lỗi hay chuyển DLQ.

Không gán cấu hình queue của một exporter khác cho Jaeger storage exporter nếu component không hỗ trợ schema đó. Kiểm tra cấu hình của đúng Jaeger v2 image và exporter.

## 9. Kafka acknowledgement không phải storage acknowledgement

Khi dùng Kafka làm buffer, cần tách ba mốc:

1. **Producer acknowledgement:** broker đã nhận record theo cấu hình acks và replication.
2. **Consumer processing:** consumer đã đọc và xử lý record.
3. **Storage acknowledgement:** Jaeger storage exporter đã ghi span vào backend.

Producer nhận acknowledgement ở mốc 1. Nếu storage lỗi ở mốc 3, ứng dụng gốc không thể nhận response lỗi cho request đã kết thúc. Consumer phải retry hoặc giữ offset để xử lý lại.

Consumer commit offset quá sớm có thể làm mất dữ liệu: nếu offset được commit trước khi storage ghi bền vững và tiến trình dừng, Kafka sẽ không phát lại record đó cho consumer group. Nếu commit sau khi storage ghi, consumer crash giữa hai bước có thể khiến record được xử lý lại và tạo duplicate. Đây là đánh đổi at-least-once thường gặp.

Không tuyên bố exactly-once end-to-end chỉ vì Kafka producer idempotence hoặc transaction được bật. Giao dịch Kafka không tự bao phủ thao tác ghi vào storage Jaeger trừ khi có cơ chế phối hợp riêng.

## 10. Timeout và deadline

Timeout giới hạn thời gian một tầng chờ phản hồi. Deadline là mốc thời gian cuối cùng mà toàn bộ request phải hoàn tất. Nếu timeout giữa các tầng không nhất quán, có thể xảy ra:

- SDK hết deadline trước khi Collector hoàn tất.
- Collector vẫn đang ghi storage sau khi client đã ngắt kết nối.
- Client retry trong khi request cũ vẫn có thể ghi thành công.
- Nhiều tầng cùng timeout và retry, làm tăng tải.
- Queue giữ request lâu hơn thời gian caller sẵn sàng chờ.

Ví dụ, SDK chờ tối đa 5 giây, Collector có thể retry storage trong 30 giây. SDK có thể nhận lỗi timeout ở giây thứ 5 và gửi lại, trong khi Collector vẫn tiếp tục xử lý request đầu. Hai lần xử lý có thể cùng ghi dữ liệu.

Thiết kế timeout theo tổng latency budget. Timeout của mỗi tầng cần phù hợp với deadline upstream và chính sách retry. Không để retry nội bộ kéo dài vô hạn sau khi caller đã bỏ cuộc nếu không có queue bền vững và semantics rõ ràng.

## 11. Duplicate và idempotency khi retry

Retry có thể tạo duplicate nếu request đầu đã được ghi nhưng response bị mất trên mạng. Client không biết storage đã thành công hay chưa nên gửi lại cùng batch.

Các nguồn duplicate:

- Storage ghi thành công nhưng OTLP response bị timeout.
- Collector exporter retry sau lỗi không rõ trạng thái commit.
- Kafka consumer xử lý xong nhưng chưa commit offset.
- Replay từ offset cũ.
- Dual-write sang hai topic hoặc hai pipeline trong giai đoạn migration.

Trace ID và span ID có thể giúp nhận diện cùng span, nhưng không nên tự giả định mọi storage backend hoặc Jaeger extension sẽ loại duplicate theo cách giống nhau. Kiểm tra semantics của backend và phiên bản. Nếu hệ thống yêu cầu chống duplicate, cần cơ chế idempotency hoặc deduplication được hỗ trợ và có kiểm thử.

Trong vận hành, ghi lại trace ID, span ID, topic/partition/offset hoặc request ID để phân biệt duplicate do retry với hai span hợp lệ có nội dung giống nhau.

## 12. Persistent queue và giới hạn durability

Persistent queue có thể lưu request vào đĩa trước khi exporter xử lý. So với queue chỉ ở RAM, nó giúp giữ dữ liệu qua một số trường hợp restart hoặc process crash. Tuy nhiên, mức đảm bảo phụ thuộc cách queue ghi, flush, fsync, filesystem, volume và failure mode của node.

Persistent queue không bảo vệ khỏi mọi tình huống:

- Volume bị mất hoặc hỏng.
- Disk đầy.
- Node và storage cùng failure domain bị mất.
- Queue record không tương thích với phiên bản mới.
- Dữ liệu bị hết retry budget và bị drop.
- Lỗi xảy ra trước khi request được ghi vào queue.
- Operator xóa volume hoặc thay pod không giữ persistent volume.

Nếu dùng queue trên Kubernetes, xác định PVC, access mode, storage class, quota, backup và behavior khi reschedule pod. Một queue nằm trên ephemeral filesystem không trở thành durable chỉ vì được gọi là disk queue.

## 13. Lỗi ở Jaeger storage và phản hồi upstream

Jaeger v2 có thể ghi trace vào backend thông qua storage extension/exporter. Lỗi có thể đến từ:

- Backend không khả dụng.
- Authentication hoặc TLS thất bại.
- Schema/index chưa được tạo hoặc không tương thích.
- Rate limit, write timeout hoặc connection pool cạn.
- Disk đầy hoặc backend từ chối ghi.
- Query/storage extension trỏ sai backend hoặc keyspace/index.

Trong đường đồng bộ, exporter có thể trả lỗi về pipeline và receiver có thể phản hồi lỗi cho OTLP client. Trong đường bất đồng bộ, lỗi thường được xử lý bởi retry/queue và xuất hiện trong logs/metrics của Collector. Không mặc định mọi storage extension có cùng khả năng retry hoặc trả lỗi; xác minh implementation và cấu hình của release.

Nếu storage write thành công nhưng Query chưa thấy trace, đó có thể là độ trễ index hoặc eventual visibility. Phản hồi export thành công không nhất thiết bảo đảm trace lập tức xuất hiện trong mọi truy vấn search. Cần phân biệt write acknowledgement với query visibility.

## 14. Partial success trong OTLP

OTLP có thể phản hồi một request bằng partial success, cho biết một phần span bị từ chối. Đây khác với một lỗi transport toàn request. Ứng dụng cần ghi nhận trường rejected spans và thông điệp đi kèm.

Điểm cần lưu ý:

- Không coi status thành công thông thường là bằng chứng mọi span trong batch đã được nhận.
- Kiểm tra partial_success trong response nếu client SDK expose thông tin này.
- Không retry toàn bộ batch một cách mù quáng khi response đã báo partial success.
- Ghi nhận số span bị từ chối và tìm nguyên nhân ở processor, validation hoặc backend.
- Đảm bảo telemetry của chính Collector có thể cảnh báo rejected spans.

Partial success thường không cung cấp danh sách đầy đủ span ID bị từ chối để client chỉ gửi lại phần lỗi. Vì vậy, chiến lược phục hồi cần dựa trên semantics giao thức và component, không tự suy đoán span nào đã lưu.

## 15. Quan sát error propagation

Để biết lỗi dừng ở tầng nào, theo dõi các tín hiệu:

| Tầng | Tín hiệu cần theo dõi | Câu hỏi |
|---|---|---|
| SDK/exporter | Export failures, retry count, timeout | Ứng dụng có nhận lỗi không? |
| OTLP receiver | Accepted/refused spans, request errors | Collector có nhận payload không? |
| Processor | Dropped/refused spans, queue/batch state | Có processor nào loại hoặc giữ dữ liệu không? |
| Exporter | Send failures, retry attempts, queue size | Storage exporter có ghi được không? |
| Kafka | Produce errors, acks, consumer lag, offset | Record đã tới broker và consumer chưa? |
| Storage | Write latency, timeout, rejected writes | Backend có xác nhận ghi không? |
| Query | Trace lookup và indexing delay | Trace đã truy vấn được chưa? |

Tên metric cụ thể phụ thuộc phiên bản Collector, Jaeger và exporter. Trước khi viết alert, kiểm tra metric endpoint thực tế và xác nhận label/unit.

Các cảnh báo quan trọng:

- Exporter failures tăng.
- Sending queue gần đầy hoặc enqueue failures.
- OTLP receiver refused spans tăng.
- Kafka consumer lag vượt thời gian outage budget.
- Storage write latency/timeout tăng.
- Persistent queue disk usage gần đầy.
- Partial success/rejected spans xuất hiện.
- Trace ingest giảm bất thường trong khi ứng dụng vẫn có traffic.

## 16. Quy trình điều tra khi ứng dụng nhận thành công nhưng trace không xuất hiện

1. Ghi trace ID và thời điểm request.
2. Xác định response OTLP là success đầy đủ hay partial success.
3. Xác định Collector trả success sau khi ghi storage hay sau khi enqueue.
4. Kiểm tra batch processor và exporter sending queue.
5. Nếu có Kafka, kiểm tra record, partition, offset và consumer group.
6. Kiểm tra consumer lag, decode errors và retry.
7. Kiểm tra storage exporter errors và backend write result.
8. Kiểm tra query/index visibility và time range.
9. Đối chiếu accepted/refused spans với số span ứng dụng đã export.
10. Ghi lại mốc xác nhận cuối cùng đã đạt được.

Nếu ứng dụng nhận thành công ngay khi Kafka ack, lỗi storage downstream không phải lỗi đã bị mất trên đường trả về; nó nằm sau ranh giới acknowledgement và cần xử lý ở consumer. Nếu ứng dụng nhận success từ một đường đồng bộ trực tiếp nhưng storage không có dữ liệu, kiểm tra xem component có buffer hoặc chuyển partial success hay không.

## 17. Thiết kế retry không khuếch đại sự cố

Khi storage quá tải, retry từ SDK, Collector và consumer có thể đồng thời tăng tải. Một số nguyên tắc:

- Dùng exponential backoff với jitter.
- Đặt giới hạn tổng thời gian retry.
- Phân biệt lỗi retryable và permanent.
- Giới hạn queue và có cảnh báo queue pressure.
- Không retry payload không hợp lệ vô hạn.
- Điều chỉnh concurrency theo năng lực storage.
- Tránh nhiều tầng retry với budget không phối hợp.
- Có circuit breaking hoặc admission control nếu component hỗ trợ.
- Khi hết retry, ghi lỗi và chuyển sang quy trình phục hồi đã xác định.

Không tăng retry duration mà không kiểm tra retention và capacity. Queue có thể giữ dữ liệu lâu hơn thời gian Kafka retention hoặc lâu hơn thời gian backend còn đủ dung lượng. Lập một outage budget end-to-end cho từng tầng.

## 18. Kiểm thử lỗi có chủ đích

Một pipeline chỉ được xem là hiểu rõ error propagation sau khi thử nghiệm failure mode. Dùng môi trường staging và dữ liệu trace mẫu; không gây lỗi trên production chỉ để kiểm tra.

| Thử nghiệm | Cách tạo lỗi | Kết quả cần xác nhận |
|---|---|---|
| Receiver không sẵn sàng | Dừng endpoint OTLP | SDK nhận lỗi và retry theo policy |
| Storage unavailable đồng bộ | Chặn kết nối backend trong test | Xác định lỗi có quay về OTLP response không |
| Storage lỗi sau queue | Làm backend từ chối sau khi queue nhận dữ liệu | Queue retry, metrics/logs báo lỗi; sender đã được xác nhận ở mốc enqueue |
| Queue đầy | Giảm capacity hoặc ngừng consumer | Enqueue failure/backpressure được quan sát |
| Kafka unavailable | Tạm dừng broker trong test | Producer nhận lỗi nếu chưa có ack |
| Consumer dừng | Scale consumer về 0 | Lag tăng, record còn trong retention |
| Poison message | Gửi payload không đúng encoding | Consumer không kẹt vô hạn hoặc có runbook rõ |
| Timeout response | Làm chậm storage vượt deadline | Kiểm tra duplicate do retry và request cũ |
| Partial success | Gửi batch có phần tử bị từ chối theo điều kiện test | Client ghi nhận rejected count |
| Restart Collector | Restart khi queue có dữ liệu | Xác minh dữ liệu còn lại theo loại queue/volume |

Với mỗi thử nghiệm, ghi:

- Trace ID/span ID mẫu.
- Thời điểm gửi và response nhận được.
- Tầng cuối cùng xác nhận thành công.
- Số retry, queue depth và lag.
- Dữ liệu cuối cùng có trong Jaeger hay không.
- Có duplicate hoặc span bị mất không.

## 19. Checklist thiết kế end-to-end

Trước production, xác nhận:

- Đã định nghĩa success acknowledgement ở từng ranh giới.
- Biết đường nào đồng bộ và đường nào bất đồng bộ.
- OTLP partial success được phân biệt với lỗi transport.
- Lỗi storage đồng bộ có được truyền về receiver như mong muốn.
- Retry chỉ áp dụng cho lỗi tạm thời và có giới hạn.
- Deadline giữa SDK, Collector và backend không mâu thuẫn.
- Batch/exporter queue có capacity và behavior khi đầy rõ ràng.
- Persistent queue dùng storage bền vững đã kiểm thử.
- Kafka ack được phân biệt với storage acknowledgement.
- Consumer commit offset sau mốc xử lý đã xác định.
- Duplicate/replay được chấp nhận hoặc kiểm soát.
- Có alert cho rejected spans, exporter errors, queue pressure và consumer lag.
- Có DLQ hoặc quy trình xử lý poison message nếu cần.
- Có kiểm thử restart, timeout, backend outage và queue full.
- Runbook ghi rõ dữ liệu nào có thể phục hồi và dữ liệu nào có thể mất.

## 20. Kết luận

Truyền lỗi ghi ngược tới bên gửi chỉ khả thi khi lỗi xảy ra trong lúc request đồng bộ còn mở và mọi component trên đường đi trả lỗi thay vì xác nhận trước. Batch processor, exporter queue và Kafka tạo ranh giới bất đồng bộ: bên gửi có thể nhận thành công khi dữ liệu mới được đệm hoặc broker xác nhận, còn lỗi storage xảy ra sau đó phải được xử lý bằng retry, queue, offset, replay và cảnh báo nội bộ.

Với Jaeger v2, hãy xác định chính xác ý nghĩa của từng acknowledgement từ OTLP receiver tới storage. Phân loại lỗi, đặt retry budget và backpressure, kiểm soát queue/consumer offset, xử lý partial success và đo khả năng truy vấn sau ghi. Chỉ khi kiểm thử failure mode qua toàn tuyến, nhóm vận hành mới biết dữ liệu đã được nhận ở đâu, lỗi được truyền tới ai và cách phục hồi khi backend không thể ghi trace.
