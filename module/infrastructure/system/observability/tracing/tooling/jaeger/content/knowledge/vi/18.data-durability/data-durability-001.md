# Xác định thế nào là span đã được tiếp nhận, đã xếp hàng và đã lưu

Khi ứng dụng gửi trace đến Jaeger, một phản hồi OTLP thành công chưa nhất thiết có nghĩa span đã được ghi bền vững vào storage. Dữ liệu có thể mới được receiver tiếp nhận, đang nằm trong batch processor, đang chờ exporter gửi, đã được backend xác nhận ghi hoặc đã có thể truy vấn. Đây là các mốc khác nhau trong đường đi của một span.

Trong Jaeger v2, pipeline xử lý dựa trên OpenTelemetry Collector. Một span đi qua nhiều thành phần: SDK/exporter của ứng dụng, OTLP receiver, processors, exporter của Jaeger storage và backend lưu trữ. Nếu dùng queue, retry hoặc storage bất đồng bộ, thời điểm hệ thống xác nhận tiếp nhận có thể sớm hơn thời điểm dữ liệu được ghi vào backend.

Để đánh giá độ bền dữ liệu, cần phân biệt rõ bốn trạng thái:

1. **Đã tiếp nhận (accepted)**: receiver và pipeline đã nhận request/span theo ngữ nghĩa của thành phần nhận.
2. **Đã xếp hàng (queued)**: span đã được đặt vào batch hoặc queue chờ xử lý/gửi tiếp.
3. **Đã ghi (write acknowledged)**: exporter/backend đã xác nhận thao tác ghi theo giao thức của storage.
4. **Đã bền vững và có thể truy vấn (durable/searchable)**: dữ liệu đáp ứng cam kết durability của backend và đã xuất hiện trong đường truy vấn.

Không nên gộp các trạng thái này thành một khái niệm chung là “đã gửi”. Khi trace bị thiếu sau restart hoặc khi Jaeger không tìm thấy dữ liệu, việc biết span đã dừng ở mốc nào giúp xác định chính xác thành phần chịu trách nhiệm.

## Đường đi của span trong Jaeger v2

Một luồng đơn giản có thể biểu diễn như sau:

~~~mermaid
flowchart TD
    A["Ứng dụng tạo span"] --> B["SDK batch / exporter"]
    B --> C["OTLP receiver"]
    C --> D["Processors / batch"]
    D --> E["Exporter queue (nếu có)"]
    E --> F["Jaeger storage exporter"]
    F --> G[("Elasticsearch / OpenSearch / backend khác")]
    G --> H["Index / refresh / query"]
    H --> I["Jaeger Query và UI"]
~~~

Mỗi mũi tên là một ranh giới cần có bằng chứng. Nếu chỉ kiểm tra log ở ứng dụng hoặc mã HTTP response của OTLP, ta mới biết một phần đường đi.

| Mốc | Thành phần | Điều đã xảy ra | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| Span được tạo | Instrumentation / SDK | Ứng dụng đã tạo span trong process | Span đã được gửi khỏi process |
| Export từ SDK | OTLP exporter | SDK đã gửi request và nhận phản hồi | Storage đã ghi bền vững |
| Receiver accepted | OTLP receiver | Collector/Jaeger đã nhận dữ liệu theo pipeline | Exporter downstream đã ghi xong |
| Processor/batch | Collector processors | Span đã được xử lý hoặc gom vào batch | Batch đã được flush đến storage |
| Queue accepted | Exporter queue | Queue đã nhận item để gửi sau | Item không thể mất khi process/host lỗi |
| Backend write acknowledged | Storage exporter/backend | Backend đã xác nhận thao tác ghi | Document đã searchable hoặc có bản sao an toàn |
| Searchable | Index/query path | Jaeger Query có thể đọc dữ liệu | Dữ liệu sẽ tồn tại sau mọi sự cố |
| Durable | Storage durability policy | Dữ liệu đáp ứng cam kết lưu bền của backend | Dữ liệu được giữ vô thời hạn; retention vẫn áp dụng |

## 1. Span đã được tạo không đồng nghĩa đã được export

Instrumentation tạo span trong process ứng dụng. Span có thể nằm trong SDK memory buffer hoặc batch processor trước khi exporter gửi nó.

Các tình huống khiến span chưa rời ứng dụng:

- Sampler quyết định không giữ trace.
- SDK chưa được khởi tạo hoặc exporter không được đăng ký.
- Batch queue chưa đến ngưỡng gửi và chưa đến thời điểm flush.
- Endpoint, DNS, TLS hoặc authentication của OTLP bị lỗi.
- Ứng dụng kết thúc đột ngột trước khi SDK flush.
- Shutdown hook không được gọi hoặc process bị kill trước khi export hoàn tất.

Với OpenTelemetry SDK, cần phân biệt span đã kết thúc bằng `span.end()` với span đã được exporter chuyển đi. `span.end()` hoàn tất vòng đời span trong SDK; nó không tự xác nhận Collector đã nhận dữ liệu.

### Flush khi ứng dụng dừng

Với Java SDK, cần đóng `TracerProvider` hoặc gọi shutdown đúng lifecycle để BatchSpanProcessor có cơ hội flush các span còn trong hàng đợi. Trong Kubernetes, `terminationGracePeriodSeconds` phải đủ cho ứng dụng dừng nhận request, hoàn tất xử lý, flush telemetry và thoát.

Ví dụ minh họa:

~~~java
OpenTelemetrySdk openTelemetry = ...;

Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    openTelemetry.close();
}));
~~~

Đoạn mã trên chỉ minh họa việc đóng SDK khi JVM dừng. Ứng dụng thực tế nên quản lý SDK bằng lifecycle của framework, bảo đảm shutdown hook không bị bỏ qua và thời gian dừng container đủ dài. Không nên giả định một lời gọi close luôn thành công nếu process bị OOM kill, node mất điện hoặc bị SIGKILL.

## 2. Receiver accepted: OTLP đã được tiếp nhận

OTLP receiver tiếp nhận request qua gRPC hoặc HTTP/protobuf. Nếu request hợp lệ và pipeline nhận dữ liệu, receiver có thể trả phản hồi thành công cho exporter.

Phản hồi thành công là tín hiệu quan trọng: request đã vượt qua một ranh giới transport và được receiver xử lý theo hợp đồng của receiver. Tuy nhiên, ý nghĩa chính xác phụ thuộc cấu trúc pipeline và thành phần downstream.

Trong pipeline đồng bộ, receiver có thể chờ consumer trả kết quả và truyền lỗi downstream ngược về client. Nhưng khi có processor hoặc exporter xử lý bất đồng bộ, dữ liệu có thể đã được đưa vào buffer/queue và receiver trả phản hồi trước khi backend ghi xong.

### OTLP success và partial success

OTLP có thể trả trạng thái thành công hoặc phản hồi partial success. Partial success cho biết một phần dữ liệu bị từ chối; với traces, response có thể cung cấp số span bị từ chối và thông điệp mô tả. Vì vậy, không chỉ kiểm tra HTTP 200 hoặc gRPC OK mà bỏ qua phần response body.

Khi SDK hoặc gateway log được phản hồi partial success:

- Ghi nhận số span bị từ chối nếu có.
- Đọc thông điệp lỗi để xác định giới hạn kích thước, dữ liệu không hợp lệ hoặc lý do khác.
- Đối chiếu số span gửi với số span receiver chấp nhận.
- Kiểm tra log và telemetry của receiver để tìm nguyên nhân.

Một request OTLP chứa nhiều span có thể được xử lý một phần. Không nên kết luận mọi span trong request đều được tiếp nhận chỉ từ một response tổng thể.

### Receiver acceptance không phải storage commit

Ví dụ:

~~~text
10:00:00.000  SDK gửi OTLP Export request
10:00:00.010  Jaeger receiver nhận request
10:00:00.012  Batch processor nhận batch và trả quyền điều khiển
10:00:00.013  OTLP exporter nhận success response
10:00:01.000  Batch processor flush đến storage exporter
10:00:01.020  Backend xác nhận ghi
10:00:01.500  Search index cập nhật và trace xuất hiện trong query
~~~

Trong ví dụ, ứng dụng nhận success ở 10:00:00.013, trong khi backend chỉ xác nhận ghi ở 10:00:01.020. Khoảng chênh lệch này là bình thường khi pipeline có batch hoặc queue. Nếu Collector restart trong khoảng đó, kết quả phụ thuộc dữ liệu đang nằm trong memory queue hay persistent queue.

## 3. Span đã xếp hàng: batch và exporter queue

Collector có thể giữ span trong các buffer khác nhau:

- **Batch processor** gom span để giảm overhead và gửi theo batch.
- **Exporter sending queue** giữ request chờ exporter gửi đến backend hoặc endpoint tiếp theo, nếu exporter hỗ trợ cơ chế queue.
- **Persistent queue** lưu item vào storage trên đĩa để có thể phục hồi sau một số dạng restart.

Các cơ chế này có mục tiêu khác nhau. Batch processor tối ưu hiệu năng; sending queue tách tốc độ nhận khỏi tốc độ ghi; persistent queue tăng khả năng phục hồi khi process dừng.

### Batch processor không phải durable queue

Batch processor thường giữ dữ liệu trong bộ nhớ. Các tham số như `send_batch_size`, `send_batch_max_size` và `timeout` quyết định lúc batch được gửi và kích thước batch.

~~~yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 512
    send_batch_max_size: 1024
~~~

Ví dụ này gom dữ liệu theo các ngưỡng cấu hình và gửi batch khi timeout hoặc điều kiện kích thước phù hợp. Nó không ghi batch xuống đĩa. Nếu process bị kill trước khi batch được chuyển downstream, dữ liệu còn trong memory có thể mất.

### Exporter queue

Một số exporter của OpenTelemetry Collector hỗ trợ `sending_queue`. Queue giúp hấp thụ burst khi backend chậm hoặc tạm thời không truy cập được. Khi queue đầy, hành vi có thể là block, retry hoặc drop tùy cấu hình và khả năng của exporter.

Ví dụ minh họa cho exporter hỗ trợ exporter-helper queue:

~~~yaml
exporters:
  otlp/next_hop:
    endpoint: otel-gateway:4317
    sending_queue:
      enabled: true
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

Đây là ví dụ cho OTLP exporter có hỗ trợ các tùy chọn trên; không sao chép nguyên cấu hình sang mọi exporter. Cần kiểm tra tài liệu của exporter cụ thể đang dùng. Jaeger storage exporter có thể có cấu trúc và khả năng queue khác với OTLP exporter.

Queue trong memory chỉ bảo vệ dữ liệu khỏi chậm trễ ngắn khi process còn chạy. Nó không bảo đảm dữ liệu còn nguyên sau restart, crash hoặc mất node.

### Queue đầy và back-pressure

Khi backend ghi chậm hơn tốc độ span đến, queue tăng dần. Nếu queue đạt giới hạn:

- Exporter có thể chặn pipeline để tạo back-pressure.
- Request từ receiver có thể chậm hoặc thất bại.
- Retry có thể kéo dài và chiếm tài nguyên.
- Dữ liệu có thể bị drop nếu cấu hình hoặc thành phần không thể tiếp tục nhận.

Theo dõi queue size/capacity, enqueue failures, send failures, retry count và số item bị dropped. Tên metric cụ thể tùy phiên bản Collector và exporter; hãy kiểm tra telemetry nội bộ đang được expose trong deployment.

Tăng queue size chỉ trì hoãn thời điểm đầy. Nếu backend có throughput thấp hơn ingest trong thời gian dài, queue vẫn sẽ đầy và tiêu thụ thêm RAM hoặc disk. Cần xử lý bottleneck ở backend, tăng năng lực ghi hoặc giảm ingest có kiểm soát.

## 4. Persistent queue: dữ liệu đã xếp hàng trên đĩa

Một số exporter hỗ trợ lưu sending queue bằng storage extension như `file_storage`. Khi queue được cấu hình dùng storage trên đĩa, item đã ghi vào persistent queue có thể được phục hồi sau khi Collector process khởi động lại.

Ví dụ minh họa với OTLP exporter:

~~~yaml
extensions:
  file_storage/trace_queue:
    directory: /var/lib/otelcol/trace-queue

exporters:
  otlp/next_hop:
    endpoint: jaeger-collector:4317
    sending_queue:
      enabled: true
      storage: file_storage/trace_queue
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage/trace_queue]
~~~

Đây là cấu hình khung; cần hoàn thiện TLS, authentication, retry, queue capacity và pipeline theo phiên bản Collector. Exporter phải hỗ trợ persistent sending queue và storage extension phải được khai báo trong `service.extensions`.

Persistent queue chỉ tăng độ bền cho item đã được ghi thành công vào queue. Nó không cứu được span còn nằm trong SDK buffer, batch processor hoặc memory queue trước đó. Nó cũng không tự bảo vệ khỏi mất ổ đĩa, xóa volume, filesystem corruption hoặc node failure nếu volume không có độ bền tương ứng.

### Dùng volume bền vững trong Kubernetes

Nếu Collector chạy trong Kubernetes, thư mục persistent queue cần nằm trên volume có vòng đời phù hợp:

- Dùng PersistentVolumeClaim nếu queue phải tồn tại qua việc Pod được tạo lại.
- Bảo đảm quyền ghi của container vào thư mục.
- Dự trù dung lượng cho burst và thời gian backend mất kết nối.
- Theo dõi disk usage và cảnh báo trước khi volume đầy.
- Không dùng `emptyDir` nếu yêu cầu là giữ queue qua việc Pod bị thay thế; `emptyDir` gắn với vòng đời Pod.
- Kiểm tra access mode và chiến lược gắn volume khi chạy nhiều replica.

Không chia sẻ cùng một thư mục queue giữa nhiều Collector process trừ khi storage extension và backend filesystem được thiết kế hỗ trợ mô hình đó. Thông thường, mỗi replica cần queue directory riêng.

## 5. Exporter đã ghi: backend write acknowledgement

Sau khi processor và queue chuyển span đến exporter, exporter gọi storage backend. Với Jaeger v2, storage exporter ghi trace vào backend được cấu hình trong Jaeger Storage Extension, ví dụ memory, Elasticsearch hoặc OpenSearch.

Khi exporter báo thành công, điều đó thường có nghĩa backend đã chấp nhận thao tác ghi theo giao thức mà exporter sử dụng. Mức cam kết durability sau acknowledgement phụ thuộc backend và cấu hình của nó.

### Elasticsearch/OpenSearch bulk response

Backend thường nhận nhiều document qua bulk request. Một bulk HTTP response có thể thành công ở cấp request nhưng chứa lỗi ở từng item. Cần kiểm tra kết quả item-level, số document thành công/thất bại và lỗi mapping hoặc rejection.

Các tình huống thường gặp:

- Backend từ chối ghi vì cluster đang quá tải hoặc queue thread pool đầy.
- Index read-only do disk watermark.
- Mapping conflict hoặc document không hợp lệ.
- Authentication/authorization không cho phép ghi.
- Shard unavailable hoặc replica không hoạt động.
- Timeout khiến client không biết chắc request đã được commit hay chưa.

Không chỉ kiểm tra status HTTP của bulk request. Hãy đọc response body, exporter logs và backend logs để biết từng document có được ghi hay không.

### Write acknowledged chưa chắc đã searchable

Elasticsearch/OpenSearch có thể nhận document nhưng document chưa xuất hiện trong search ngay lập tức vì index refresh chạy theo chu kỳ. Đây là độ trễ giữa write và search visibility, không nhất thiết là mất dữ liệu.

Phân biệt:

- **Write acknowledgement**: backend đã xác nhận thao tác ghi.
- **Refresh/search visibility**: document đã xuất hiện trong kết quả tìm kiếm.
- **Durability**: dữ liệu đáp ứng chính sách translog, filesystem, replica và cơ chế phục hồi của backend.

Không nên buộc refresh sau mỗi span chỉ để trace xuất hiện tức thì; điều đó có thể làm giảm throughput đáng kể. Hãy dùng refresh interval phù hợp và chấp nhận một khoảng trễ tìm kiếm có kiểm soát.

## 6. Khi nào có thể gọi span là durable?

Không có một tín hiệu duy nhất từ OTLP chứng minh span đã bền vững ở mọi backend. Để gọi span là durable, cần biết backend đã xác nhận ghi theo cấu hình durability được chọn và dữ liệu có thể phục hồi theo failure model đã định nghĩa.

### Với memory storage

Memory storage chỉ giữ dữ liệu trong RAM của Jaeger process. Khi process restart, crash hoặc Pod bị thay thế, trace có thể mất. Việc exporter ghi thành công vào memory storage không tạo ra persistence trên đĩa.

### Với Elasticsearch/OpenSearch

Durability phụ thuộc các yếu tố như:

- Translog durability và chính sách fsync.
- Số replica và trạng thái shard khi ghi.
- Điều kiện acknowledgement mà write request yêu cầu.
- Filesystem và storage volume bên dưới.
- Khả năng phục hồi node/cluster và snapshot.

Một write acknowledgement không đồng nghĩa dữ liệu đã được snapshot. Replica cũng không thay thế backup: xóa nhầm index hoặc lỗi logic có thể được nhân bản sang các replica.

### Với backend khác

Mỗi backend có semantics về write acknowledgement, replication, flush và recovery riêng. Hãy dùng tài liệu chính thức của backend để xác định điều kiện dữ liệu được xem là bền vững. Không áp dụng mặc định Elasticsearch translog semantics cho Cassandra, Kafka hoặc memory storage.

## Span đã lưu không đồng nghĩa trace đã đầy đủ

Một trace gồm nhiều span có thể được gửi từ nhiều service và nhiều process. Một span đã được lưu thành công chỉ chứng minh span đó đã đi đến storage. Trace tổng thể vẫn có thể thiếu span khác vì:

- Service downstream chưa gửi span.
- Một service dùng sampler khác hoặc quyết định drop trace.
- Context propagation bị đứt và downstream tạo trace ID mới.
- Một phần OTLP request bị partial success.
- Processor filter hoặc tail sampling loại một số span/trace.
- Queue hoặc exporter của một service bị lỗi.
- Span đến muộn sau khi người vận hành đã truy vấn trace.

Jaeger Query có thể hiển thị trace với các span đã lưu đến thời điểm truy vấn. Không có một tín hiệu chung nói rằng mọi service đã hoàn tất gửi toàn bộ span cho trace đó. Muốn đánh giá trace completeness, cần đối chiếu instrumentation, propagation, sampling và trạng thái export của các service liên quan.

## Theo dõi các mốc tiếp nhận, queue và ghi dữ liệu

Một dashboard vận hành nên theo dõi các tín hiệu ở từng tầng:

| Tầng | Tín hiệu cần theo dõi | Dấu hiệu sự cố |
| --- | --- | --- |
| SDK | Export success/failure, dropped spans, queue/flush | Export timeout, shutdown mất span |
| OTLP receiver | Request count, accepted/rejected spans, receiver errors | Partial success, payload rejection |
| Processor | Batch size, memory limiter refusal, processor errors | Buffer tăng, drop hoặc back-pressure |
| Exporter queue | Queue size/capacity, enqueue failure, retry | Queue gần đầy hoặc đầy |
| Exporter | Send success/failure, request latency, retry count | Backend timeout, rejected write |
| Storage backend | Bulk item errors, shard health, disk watermark, write latency | Index read-only, shard unavailable |
| Query/index | Refresh lag, query latency, search failures | Đã ghi nhưng chưa tìm thấy |
| Process/container | RSS, heap, disk, restart, OOMKilled | Memory queue hoặc persistent volume mất dữ liệu |

Tên metric có thể khác nhau theo phiên bản Collector, exporter và Jaeger distribution. Hãy kiểm tra endpoint telemetry của Collector, metric catalog của backend và log component trước khi viết alert theo một tên metric cụ thể.

### Đối chiếu số lượng ở hai đầu

Khi điều tra mất span, so sánh số liệu cùng một khoảng thời gian và cùng đơn vị:

1. Số span được SDK tạo hoặc export.
2. Số span receiver chấp nhận và số bị từ chối.
3. Số span bị processor filter hoặc sampling loại.
4. Số item được đưa vào queue và số item được gửi khỏi queue.
5. Số document backend xác nhận ghi và số item lỗi.
6. Số trace/span query tìm thấy sau khi refresh.

Không so sánh request count của ứng dụng với span count của backend mà không tính sampling, span kind, retry và số span trên mỗi request. Một request có thể tạo nhiều span, còn sampling có thể loại một phần trace.

## Quy trình điều tra: OTLP trả success nhưng trace không xuất hiện

Giả sử ứng dụng gửi OTLP và log `Export succeeded`, nhưng Jaeger UI không tìm thấy trace.

1. Ghi trace ID, span ID, service name và timestamp từ log ứng dụng.
2. Kiểm tra SDK sampler có giữ trace và SDK có export span tương ứng hay không.
3. Kiểm tra OTLP response, bao gồm partial success và rejected spans.
4. Kiểm tra log/metrics receiver để xác nhận request đã đến đúng Collector.
5. Kiểm tra batch processor và memory limiter; xác định span có thể còn trong buffer hay bị drop.
6. Kiểm tra exporter queue, retry và queue overflow.
7. Kiểm tra storage exporter có báo write success hay backend có từ chối bulk item.
8. Kiểm tra index đã refresh và Query Extension đang đọc đúng backend/alias.
9. Truy vấn trực tiếp theo trace ID và đối chiếu timestamp span với time range.
10. Nếu dữ liệu từng tồn tại nhưng biến mất, kiểm tra retention, ILM/ISM hoặc index cleaner.

~~~mermaid
flowchart TD
    A["OTLP export trả success"] --> B{"Receiver đã nhận span?"}
    B -->|"Không"| C["Kiểm tra endpoint, network, TLS và client"]
    B -->|"Có"| D{"Processor/queue còn giữ hoặc drop span?"}
    D -->|"Có"| E["Kiểm tra batch, memory limiter, queue và retry"]
    D -->|"Không"| F{"Storage exporter ghi thành công?"}
    F -->|"Không"| G["Kiểm tra backend rejection, auth, shard và disk"]
    F -->|"Có"| H{"Trace đã searchable?"}
    H -->|"Chưa"| I["Kiểm tra refresh, alias, query backend và time range"]
    H -->|"Có"| J["Đối chiếu trace ID và các span còn thiếu"]
~~~

Nếu queue là persistent, kiểm tra thêm file storage có tồn tại trên volume sau restart, quyền truy cập, disk capacity và log phục hồi queue. Nếu queue là memory, restart trong lúc queue còn item có thể làm mất dữ liệu.

## Ví dụ cấu hình pipeline và cách diễn giải acknowledgement

Một pipeline Jaeger v2 đơn giản có thể nhận OTLP và ghi trực tiếp vào memory backend trong môi trường thử nghiệm:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

extensions:
  jaeger_storage:
    backends:
      traces_local:
        memory:
          max_traces: 10000

  jaeger_query:
    storage:
      traces: traces_local

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_local

processors:
  batch:
    timeout: 2s

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Trong cấu hình minh họa:

- OTLP receiver nhận span.
- Batch processor có thể giữ span trong bộ nhớ đến khi flush.
- Jaeger storage exporter ghi span vào memory backend.
- Query Extension đọc cùng backend để phục vụ Jaeger UI/API.

Nếu client nhận OTLP success trong khi span còn ở batch processor, dữ liệu chưa được ghi vào memory storage. Khi storage exporter hoàn tất ghi, trace có thể truy vấn được. Tuy nhiên, do backend là memory, trace vẫn mất khi process restart. Đây là ví dụ rõ ràng về sự khác nhau giữa accepted, queued, written và durable.

Trong production, thay memory bằng backend bền vững, cấu hình bảo mật, giới hạn tài nguyên, retry/queue theo khả năng exporter và giám sát write acknowledgement. Không coi cấu hình ví dụ này là cấu hình production hoàn chỉnh.

## Thiết kế mục tiêu độ bền dữ liệu

Để chọn mức bảo vệ phù hợp, xác định failure model trước:

| Sự cố cần chịu được | Cơ chế cần xem xét | Giới hạn còn lại |
| --- | --- | --- |
| Backend chậm vài giây | Batch và bounded sending queue | Buffer có thể đầy nếu sự cố kéo dài |
| Collector restart | Persistent queue trên volume bền vững | Span chưa vào persistent queue vẫn có thể mất |
| Pod bị thay thế | PVC hoặc storage queue ngoài Pod | Mất node/volume vẫn cần replication/backup |
| Backend node lỗi | Backend replication và shard allocation | Phụ thuộc acknowledgement và trạng thái replica |
| Xóa nhầm index | Snapshot/backup và quy trình restore | Snapshot có độ trễ và cần kiểm thử restore |
| Mất cả cluster | Backup/snapshot ở failure domain khác | Cần kế hoạch DR và RPO/RTO |
| Ứng dụng bị kill đột ngột | SDK shutdown/flush và thời gian termination phù hợp | Không bảo vệ được SIGKILL/OOM hoặc mất node tức thời |

RPO (Recovery Point Objective) cho biết lượng dữ liệu tối đa có thể chấp nhận mất; RTO (Recovery Time Objective) là thời gian mục tiêu để phục hồi dịch vụ. Queue, replication và snapshot giải quyết các failure mode khác nhau; không cơ chế nào tự thay thế toàn bộ các cơ chế còn lại.

## Thực hành tốt

- Ghi trace ID và span ID trong log để theo dõi cùng một span qua các tầng.
- Phân biệt span đã kết thúc ở SDK với span đã export thành công.
- Đọc OTLP response body và partial success, không chỉ nhìn mã HTTP/gRPC.
- Xem batch processor là buffer tối ưu hiệu năng, không phải durable queue.
- Chỉ bật exporter sending queue nếu exporter cụ thể hỗ trợ; kiểm tra hành vi khi queue đầy.
- Dùng persistent queue trên volume bền vững nếu cần phục hồi item đã enqueue qua restart.
- Đặt giới hạn queue, retry và disk để tránh queue tăng vô hạn.
- Theo dõi enqueue failure, dropped spans, exporter errors, backend rejection và queue utilization.
- Đối chiếu bulk item errors thay vì chỉ kiểm tra HTTP status tổng thể.
- Phân biệt write acknowledgement với search visibility sau refresh.
- Xác định durability theo semantics của backend và failure model, không suy ra từ OTLP success.
- Dùng replication và snapshot/backup cho các lớp bảo vệ khác nhau.
- Kiểm thử restart, queue recovery, backend outage và restore trong môi trường staging.
- Phân biệt một span đã lưu với một trace đã đầy đủ tất cả span từ mọi service.
- Đặt timeout/shutdown budget phù hợp để SDK và Collector có thời gian flush dữ liệu.
- Không ghi payload, token, mật khẩu hoặc dữ liệu cá nhân vào span/log khi điều tra.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Storage](https://www.jaegertracing.io/docs/2.23/storage/)
- [OpenTelemetry – Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Protocol – OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry – SDK trace concepts](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Kubernetes – Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
