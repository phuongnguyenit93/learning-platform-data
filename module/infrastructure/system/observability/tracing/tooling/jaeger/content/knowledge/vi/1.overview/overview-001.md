# Jaeger là gì và giải quyết bài toán quan sát hệ thống phân tán như thế nào

Jaeger là nền tảng mã nguồn mở dùng để thu thập, lưu trữ, tìm kiếm và trực quan hóa **distributed trace**. Một trace ghi lại đường đi của một yêu cầu xuyên qua nhiều thành phần, chẳng hạn API gateway, các microservice, hàng đợi thông điệp và cơ sở dữ liệu. Nhờ đó, nhóm vận hành có thể xác định yêu cầu chậm ở đâu, lỗi bắt đầu từ dịch vụ nào và những thành phần nào tham gia vào một giao dịch.

Jaeger v2 tiếp tục đảm nhiệm vai trò backend truy vết, đồng thời được xây dựng trên framework OpenTelemetry Collector. Bản phân phối Jaeger v2 kết hợp các receiver, processor, exporter và connector của OpenTelemetry với các thành phần riêng của Jaeger để ghi trace vào storage và cung cấp API cùng giao diện truy vấn. Ứng dụng thường được instrument bằng OpenTelemetry SDK rồi gửi dữ liệu đến Jaeger qua OTLP.

Jaeger tập trung vào **trace**. Nó không thay thế hệ thống thu thập log hoặc metric. Khi kết hợp trace với log và metric, mỗi loại dữ liệu trả lời một phần khác nhau của câu hỏi vận hành: metric cho biết điều gì đang bất thường trên diện rộng, log cung cấp sự kiện và thông điệp chi tiết, còn trace cho thấy một yêu cầu cụ thể đã đi qua hệ thống như thế nào.

## Bài toán quan sát trong hệ thống phân tán

Trong một ứng dụng đơn khối, một yêu cầu thường chạy qua một tiến trình nên việc xem log hoặc đo thời gian xử lý ở một nơi có thể đã đủ để tìm nguyên nhân. Trong kiến trúc microservice, cùng một yêu cầu có thể đi qua nhiều dịch vụ độc lập. Mỗi dịch vụ có log, metric, vòng đời triển khai và đôi khi cả nhóm phụ trách riêng.

Ví dụ, người dùng đặt hàng và hệ thống xử lý theo chuỗi:

1. **api-gateway** nhận HTTP request.
2. **order-service** kiểm tra đơn hàng và tạo bản ghi.
3. **inventory-service** giữ hàng trong kho.
4. **payment-service** gọi cổng thanh toán.
5. **notification-service** gửi thông báo qua hàng đợi.

Nếu trang đặt hàng mất 2 giây, metric tổng hợp có thể cho thấy độ trễ tăng nhưng chưa trả lời được lời gọi nào gây ra độ trễ đó. Log của từng dịch vụ cũng có thể khó ghép nối nếu không có mã tương quan chung. Distributed tracing giải quyết vấn đề này bằng cách gắn các thao tác liên quan vào cùng một trace ID và ghi nhận thời gian, quan hệ nhân quả cùng kết quả của từng thao tác.

Trong Jaeger, người vận hành có thể mở trace của một request, xem các span theo dòng thời gian, nhận biết lời gọi nào kéo dài, span nào báo lỗi và dịch vụ nào gọi dịch vụ nào. Điều này rút ngắn quá trình chuyển từ triệu chứng ở cấp hệ thống sang nguyên nhân ở cấp thao tác.

## Mô hình dữ liệu: trace và span

Jaeger v2 sử dụng mô hình dữ liệu trace của OpenTelemetry. Các khái niệm chính gồm:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Trace** | Toàn bộ đường đi hoặc đồ thị thực thi của một yêu cầu xuyên qua hệ thống. Trace có một trace ID chung. |
| **Span** | Một đơn vị công việc có tên thao tác, thời điểm bắt đầu, thời lượng và trạng thái. Một trace gồm nhiều span. |
| **Span context** | Thông tin nhận diện span và trace, bao gồm trace ID, span ID và cờ truy vết cần truyền sang dịch vụ tiếp theo. |
| **Parent-child** | Quan hệ nhân quả giữa span gọi và span được gọi. Span con thường mô tả thao tác ở dịch vụ phía sau. |
| **Attribute** | Các cặp khóa-giá trị có kiểu, mô tả request, dịch vụ, tài nguyên hoặc kết quả của span. |
| **Event** | Sự kiện xảy ra tại một thời điểm trong vòng đời span, ví dụ một lần retry hoặc một mốc nghiệp vụ. |
| **Link** | Liên kết span với một span khác mà không nhất thiết tạo quan hệ cha-con, hữu ích cho xử lý bất đồng bộ và fan-in/fan-out. |
| **Resource** | Mô tả thực thể tạo ra telemetry, thường gồm **service.name**, phiên bản dịch vụ, môi trường hoặc thông tin workload. |
| **Status** | Kết quả của span, thường thể hiện thao tác thành công hay lỗi; thông tin này giúp lọc và phân tích trace lỗi. |

Trace ID giúp ghép các span thuộc cùng một luồng xử lý. Span ID nhận diện từng span. Khi một dịch vụ gọi dịch vụ khác, OpenTelemetry SDK truyền span context qua giao thức truyền tải. Với HTTP, cách phổ biến là W3C Trace Context qua header **traceparent** và có thể kèm **tracestate**. Dịch vụ nhận request tiếp tục trace hiện tại bằng cách tạo span con thay vì bắt đầu một trace không liên quan.

Trace có thể được xem như cây span trong luồng gọi đơn giản, nhưng mô hình đầy đủ là đồ thị có hướng không chu trình vì span link có thể biểu diễn quan hệ giữa các công việc bất đồng bộ. Thời lượng của các span con cũng có thể chồng lấp; không nên cộng tất cả thời lượng span để suy ra thời gian của request cha.

Ví dụ một trace của thao tác thanh toán:

~~~text
Trace: POST /checkout
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
|
+-- api-gateway: POST /checkout             220 ms
    |
    +-- order-service: create-order         205 ms
        |
        +-- inventory-service: reserve      120 ms
        |
        +-- payment-service: charge          80 ms  ERROR
        |
        +-- database: INSERT orders          15 ms
~~~

Trong giao diện Jaeger, trace thường được hiển thị như biểu đồ thời gian dạng Gantt. Người xem có thể chọn span để đọc attribute, event, trạng thái lỗi, thời gian bắt đầu và thời lượng. Nếu span **payment-service: charge** báo lỗi, người vận hành có thể đi sâu vào attribute như mã HTTP, loại lỗi, tên peer hoặc mã giao dịch đã được làm sạch để xác định nguyên nhân.

## Kiến trúc và luồng xử lý của Jaeger v2

Jaeger v2 có thể chạy bằng một binary nhưng được cấu hình theo vai trò. Điểm khác biệt kiến trúc quan trọng là Jaeger v2 dựa trên OpenTelemetry Collector: pipeline tiếp nhận và xử lý telemetry tuân theo cấu trúc receiver → processor → exporter, đồng thời có thể dùng connector để nối các pipeline.

~~~mermaid
flowchart LR
    A["Ứng dụng + OpenTelemetry SDK"] -->|"OTLP gRPC :4317 hoặc HTTP :4318"| B["Receiver"]
    B --> C["Processor"]
    C --> D["Jaeger Storage Exporter"]
    D --> E[("Trace storage")]
    E --> F["Jaeger Query Extension"]
    F --> G["Jaeger UI và Query API"]
    C -. "Tùy chọn: Kafka exporter" .-> H[("Kafka")]
    H --> I["Ingester"]
    I --> E
~~~

### Thành phần trong pipeline

- **Receiver** tiếp nhận trace từ ứng dụng hoặc từ một hệ thống trung gian. OTLP là giao thức được khuyến nghị khi instrument bằng OpenTelemetry. Jaeger v2 cũng có thể bao gồm receiver cho định dạng Jaeger cũ, Zipkin hoặc Kafka tùy bản phân phối và cấu hình.
- **Processor** xử lý span trước khi ghi. **batch** gom dữ liệu để giảm số lần ghi; **memory_limiter** giúp tạo back-pressure khi collector thiếu bộ nhớ; **attributes** có thể bổ sung, đổi tên hoặc xóa thuộc tính; **filter** loại bỏ dữ liệu theo điều kiện và có thể làm trace thiếu span; **tail_sampling** quyết định giữ trace sau khi đã quan sát các span của trace.
- **Exporter** chuyển dữ liệu ra đích. **jaeger_storage_exporter** ghi span vào backend đã đăng ký trong Jaeger Storage Extension. Các exporter khác, chẳng hạn Kafka hoặc OTLP, có thể được dùng trong pipeline mở rộng.
- **Connector** nối pipeline với nhau. Ví dụ **spanmetrics** tạo metric từ span để phục vụ Service Performance Monitoring.
- **Jaeger Storage Extension** khai báo các backend lưu trace và cung cấp cấu hình storage dùng chung cho các thành phần ghi và đọc.
- **Jaeger Query Extension** chạy API truy vấn và giao diện Jaeger UI. Nó tham chiếu đúng backend trace đã khai báo trong storage extension.

Jaeger v2 dùng file cấu hình YAML theo định dạng OpenTelemetry Collector. Có thể khởi chạy binary với **jaeger --config config.yaml**. Các biến môi trường có thể được tham chiếu trong YAML, nhưng Jaeger v2 không đọc cấu hình môi trường theo cách tương thích trực tiếp với cơ chế biến môi trường của Jaeger v1. Những biến **OTEL_*** vẫn có thể điều khiển hành vi của OpenTelemetry SDK trong ứng dụng.

### Các vai trò triển khai

| Vai trò | Nhiệm vụ |
| --- | --- |
| **collector** | Nhận trace từ ứng dụng, chạy pipeline và ghi span vào storage. |
| **query** | Cung cấp API và Jaeger UI để tìm kiếm, đọc và trực quan hóa trace. |
| **ingester** | Đọc span từ Kafka rồi ghi vào storage; thường dùng trong kiến trúc collector–Kafka–ingester. |
| **all-in-one** | Chạy collector và query trong cùng một tiến trình, thường dùng để phát triển hoặc thử nghiệm. |
| **agent** | Chuyển tiếp dữ liệu từ máy chủ hoặc sidecar. Jaeger có thể cấu hình vai trò này, nhưng OpenTelemetry Collector tiêu chuẩn thường phù hợp hơn nếu cần thu thập thêm log và metric. |

Với storage bên ngoài có khả năng mở rộng, có thể chạy collector và query thành các nhóm riêng để tăng số bản sao độc lập, tách tải ghi khỏi tải đọc và áp dụng chính sách mạng hoặc bảo mật khác nhau. Cấu hình all-in-one dùng bộ nhớ trong phù hợp cho demo; dữ liệu sẽ mất khi tiến trình khởi động lại. Backend Badger có thể phục vụ quy mô vừa và nhỏ trên một instance, nhưng không có khả năng mở rộng ngang như một backend phân tán.

### Lưu trực tiếp hoặc qua Kafka

Ở mô hình trực tiếp, collector ghi trace vào storage. Mô hình này ít thành phần và dễ vận hành, nhưng storage phải chịu được cả lưu lượng trung bình lẫn đỉnh. Hàng đợi trong bộ nhớ chỉ làm phẳng được đột biến ngắn; nếu storage liên tục ghi chậm hơn tốc độ nhận, collector có thể đầy hàng đợi và làm mất dữ liệu.

Ở mô hình có Kafka, collector xuất span vào Kafka, sau đó ingester đọc từ Kafka và ghi vào storage. Kafka tạo vùng đệm bền vững, giúp tách thời điểm tiếp nhận khỏi thời điểm ghi storage và cho phép tăng số ingester. Cấu hình consumer offset, retry, queue và xử lý bản ghi lỗi vẫn phải được thiết kế đúng để đạt mức bảo đảm dữ liệu mong muốn.

## Ví dụ cấu hình Jaeger v2 cho môi trường thử nghiệm

Ví dụ dưới đây minh họa pipeline OTLP đơn giản, dùng storage trong bộ nhớ để thử nghiệm. Nó giúp nhìn thấy mối liên hệ giữa receiver, exporter, storage extension và query extension:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_mem:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: traces_mem
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_mem

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Trong cấu hình này, ứng dụng gửi trace qua OTLP; receiver tiếp nhận span; processor chuẩn bị dữ liệu; exporter ghi vào backend **traces_mem**; query extension đọc cùng backend và phục vụ UI. Các cổng thường dùng là **4317** cho OTLP gRPC, **4318** cho OTLP HTTP, **16685** cho query gRPC và **16686** cho query HTTP/UI. Cổng có thể thay đổi theo cấu hình và môi trường triển khai.

**Đây là cấu hình demo, không phải cấu hình production.** Storage trong bộ nhớ không tồn tại qua lần restart. Khi triển khai thật, cần chọn backend phù hợp với lưu lượng, dung lượng, khả năng tìm kiếm, chính sách retention và yêu cầu khôi phục. Đồng thời phải xem xét ngữ nghĩa xác nhận ghi của exporter và storage: một pipeline chỉ có thể bảo đảm span đã được lưu khi backend báo kết quả ghi trung thực và các thành phần trung gian không xác nhận thành công trước khi kết quả đó được biết. Ví dụ, **batch** processor tiêu chuẩn có thể xác nhận dữ liệu trước khi thao tác ghi phía sau hoàn tất. Với yêu cầu durability nghiêm ngặt, không đặt processor này trong traces pipeline; hãy dùng cấu hình hàng đợi của **jaeger_storage_exporter** với **wait_for_result: true**, chế độ ghi đồng bộ phù hợp của backend và cơ chế batching bên trong queue exporter theo mẫu cấu hình durability của phiên bản đang chạy.

## Jaeger giúp phân tích trace và quan hệ dịch vụ

### Tìm điểm nghẽn và nguyên nhân lỗi

Khi có trace, người vận hành có thể:

1. Lọc theo service, operation, thời gian, thời lượng, trạng thái lỗi hoặc attribute đã được lập chỉ mục.
2. Mở trace chậm hoặc lỗi và xem thứ tự các span.
3. Xác định span nằm trên đường găng, span chờ dịch vụ phía sau hoặc span có thời lượng bất thường.
4. So sánh trace bình thường với trace lỗi để tìm khác biệt về dependency, trạng thái HTTP/RPC, retry hoặc truy vấn cơ sở dữ liệu.
5. Dùng trace ID để đối chiếu log của các dịch vụ, nếu ứng dụng ghi trace ID vào log.

Trace chỉ cho biết dữ liệu đã được instrument và thu thập. Nếu một dịch vụ không tạo span, không truyền context hoặc đã loại trace bởi sampling thì Jaeger không thể tự dựng lại phần thông tin bị thiếu.

### Hiểu quan hệ giữa các dịch vụ

Các span client/server và context được truyền xuyên dịch vụ cho biết dịch vụ nào gọi dịch vụ nào. Jaeger UI có thể trình bày quan hệ này dưới dạng đồ thị dependency. Đồ thị giúp nhận ra một dịch vụ được nhiều thành phần gọi, một dependency dùng chung hoặc một chuỗi lời gọi có thể gây ảnh hưởng lan truyền.

Không nên hiểu đồ thị dependency là toàn bộ kiến trúc hay bằng chứng rằng mọi cạnh đều xuất hiện trong cùng một request. Đồ thị hệ thống cổ điển biểu diễn các quan hệ một bước quan sát được giữa dịch vụ; nó không nhất thiết biểu diễn một chuỗi phụ thuộc bắc cầu duy nhất. Với storage trong bộ nhớ, Jaeger có thể tính đồ thị từ trace đang lưu. Với storage phân tán như Elasticsearch hoặc OpenSearch, cần cơ chế/job phân tích dependency phù hợp để tạo dữ liệu đồ thị; trang Dependencies có thể trống nếu bước này chưa được thiết lập.

### Theo dõi hiệu năng dịch vụ

Jaeger Service Performance Monitoring (SPM), hiển thị trong tab **Monitor**, tổng hợp span thành các chỉ số RED:

- **Request rate**: số request theo thời gian.
- **Error rate**: tỷ lệ hoặc số request lỗi.
- **Duration**: phân bố độ trễ, thường xem các phân vị như P50, P75 và P95.

SPM giúp phát hiện service hoặc operation có lưu lượng, lỗi hay độ trễ bất thường trước khi người vận hành biết chính xác trace nào cần mở. Tùy backend, SPM có thể dùng Span Metrics Connector để tạo metric và gửi đến kho metric tương thích PromQL, hoặc truy vấn trực tiếp dữ liệu từ Elasticsearch/OpenSearch theo cấu hình được hỗ trợ. SPM cần được cấu hình; chỉ bật Jaeger UI không tự động tạo đầy đủ dữ liệu metric.

## Sampling: kiểm soát lượng trace cần lưu

Một hệ thống có lưu lượng lớn có thể tạo ra hàng triệu span mỗi phút. Lưu mọi trace làm tăng chi phí CPU, mạng, bộ nhớ và storage. Sampling quyết định trace nào được ghi nhận đầy đủ.

### Head-based sampling

Head-based sampling đưa ra quyết định ở đầu trace, thường trong OpenTelemetry SDK. Ví dụ sampler xác suất **0.1** sẽ giữ xấp xỉ 10% trace. Jaeger hỗ trợ remote sampling: SDK lấy chính sách tập trung từ Jaeger, trong đó có thể cấu hình xác suất hoặc giới hạn số trace theo giây cho từng service và operation. Chính sách tập trung giúp thay đổi tỷ lệ sampling mà không phải phát hành lại từng ứng dụng.

Ưu điểm của head sampling là giảm chi phí ngay tại ứng dụng và trên đường truyền. Nhược điểm là quyết định được đưa ra trước khi biết trace có lỗi hoặc chậm hay không. Nếu trace bị loại ở đầu, backend không thể khôi phục các span của trace đó.

### Tail-based sampling

Tail-based sampling chờ đến khi đã nhận đủ các span của trace rồi mới quyết định giữ hay loại. Processor **tail_sampling** trong pipeline có thể ưu tiên trace có span lỗi, thời lượng cao hoặc thuộc service cần quan sát kỹ.

Cách này phù hợp khi muốn giữ gần như toàn bộ trace lỗi nhưng giảm số trace bình thường. Đổi lại, collector phải nhận và lưu tạm dữ liệu trước khi quyết định, nên tốn thêm bộ nhớ và năng lực xử lý. Các span của cùng trace phải được định tuyến đến cùng một collector/nhóm xử lý tail sampling; triển khai phân tán thường cần định tuyến dựa trên trace ID. Nếu SDK đã loại trace bằng head sampling, tail sampling không thể nhìn thấy trace đó.

### Chọn chính sách

| Nhu cầu | Cách tiếp cận thường dùng |
| --- | --- |
| Giảm tải ngay tại ứng dụng | Head sampling với xác suất phù hợp. |
| Quản lý tỷ lệ tập trung theo service/operation | Remote sampling. |
| Ưu tiên trace lỗi hoặc trace chậm | Tail sampling. |
| Điều chỉnh xác suất theo lưu lượng để đạt mục tiêu số trace/giây | Adaptive sampling, khi đã cấu hình sampling store và các thành phần cần thiết. |

Không có một tỷ lệ sampling phù hợp cho mọi dịch vụ. Có thể dùng tỷ lệ thấp hơn cho endpoint sức khỏe hoặc request khối lượng lớn, đồng thời giữ tỷ lệ cao hơn cho luồng nghiệp vụ quan trọng. Khi điều tra sự cố, có thể tăng sampling có kiểm soát trong một khoảng thời gian ngắn, nhưng cần theo dõi tải collector và storage.

## Triển khai Jaeger v2 trên Kubernetes

Một mô hình triển khai phổ biến có các lớp sau:

1. **Ứng dụng trong Pod** được instrument bằng OpenTelemetry SDK. SDK đặt **service.name**, tạo span cho inbound/outbound request và truyền W3C trace context qua các lời gọi.
2. **OpenTelemetry Collector** chạy dạng DaemonSet, sidecar hoặc gateway Deployment để tiếp nhận OTLP, bổ sung metadata Kubernetes, xử lý sampling và chuyển trace đi. Collector tiêu chuẩn đặc biệt hữu ích khi cùng một agent cần thu thập trace, metric và log.
3. **Jaeger collector** nhận trace qua OTLP, chạy pipeline Jaeger v2 và ghi vào storage. Với hệ thống cần vùng đệm bền vững, có thể thêm Kafka và ingester.
4. **Jaeger query** đọc cùng backend storage và cung cấp API/UI cho người vận hành. Collector và query có thể scale độc lập khi dùng storage bên ngoài phù hợp.
5. **Trace storage** được triển khai và vận hành theo yêu cầu về dung lượng, hiệu năng tìm kiếm, retention, backup và khôi phục.

Ví dụ biến môi trường của ứng dụng khi gửi OTLP gRPC đến OpenTelemetry Collector trong namespace **observability**:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc.cluster.local:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Nếu dùng OTLP HTTP/protobuf, endpoint thường trỏ đến cổng **4318** và protocol là **http/protobuf**. Hãy bảo đảm receiver tương ứng đã bật và Service Kubernetes trỏ đến đúng Pod/port. Khi gửi trực tiếp đến Jaeger, thay hostname collector bằng Service của Jaeger collector.

Các điểm cần chú ý khi vận hành:

- Đưa file YAML của Jaeger v2 vào ConfigMap hoặc cơ chế quản lý cấu hình phù hợp; đưa thông tin xác thực và chứng thư vào Secret.
- Mở đúng cổng OTLP giữa ứng dụng/collector và Jaeger; giới hạn quyền truy cập query UI bằng Ingress, reverse proxy hoặc lớp xác thực phù hợp.
- Cấu hình readiness/liveness probe, resource requests/limits, autoscaling và anti-affinity theo tải thực tế.
- Dùng backend lưu trữ bền vững cho production; không dựa vào in-memory storage của all-in-one để giữ trace qua restart.
- Theo dõi queue, retry, số span bị từ chối, lỗi exporter, Kafka consumer lag và độ trễ ghi storage.
- Bảo đảm header **traceparent** được giữ qua ingress, service mesh, gateway và các lời gọi HTTP/RPC. Với hàng đợi hoặc tác vụ bất đồng bộ, truyền context trong message metadata và dùng span link khi quan hệ không phải cha-con trực tiếp.
- Dùng processor Kubernetes Attributes khi cần gắn namespace, Pod, node hoặc metadata workload vào resource/span; kiểm soát quyền RBAC của collector.

Jaeger v2 có thể được quản lý trên Kubernetes bằng OpenTelemetry Operator hoặc Helm chart dành cho Jaeger v2. Cần kiểm tra phiên bản chart/operator và cấu hình tương thích với bản Jaeger đang triển khai.

## Chẩn đoán khi trace bị thiếu hoặc không đầy đủ

Khi không tìm thấy trace trong Jaeger, hãy kiểm tra tuần tự toàn bộ đường đi của dữ liệu thay vì chỉ nhìn giao diện:

| Triệu chứng | Những điểm cần kiểm tra |
| --- | --- |
| Không có trace của một service | SDK có được khởi tạo không; **service.name** có đúng không; sampler có loại trace không; exporter có được cấu hình và flush khi shutdown không; endpoint, DNS, cổng, TLS và xác thực có đúng không. |
| Có trace nhưng mỗi service thành một trace riêng | Kiểm tra W3C **traceparent** hoặc cơ chế propagation tương ứng; xác nhận gateway, proxy và client không xóa header; kiểm tra mã instrument có tiếp tục context hiện tại không. |
| Trace chỉ có một phần span | Kiểm tra SDK sampler, filter processor, tail sampling, lỗi exporter, queue đầy, memory limiter và việc định tuyến span theo trace ID. Kiểm tra cả các dịch vụ có instrument hay chưa. |
| Collector nhận dữ liệu nhưng storage không có trace | Đọc log collector và lỗi exporter; kiểm tra quyền ghi, dung lượng, giới hạn backend, retry, queue và tình trạng storage. Với pipeline yêu cầu durability, kiểm tra thành phần nào xác nhận trước khi storage hoàn tất ghi. |
| Trace đã lưu nhưng không tìm thấy trên UI | Kiểm tra khoảng thời gian tìm kiếm, tên service/operation, attribute filter, retention/index, cấu hình storage của query extension và việc query có trỏ đúng backend mà collector đang ghi hay không. |
| Tab Dependencies trống | Kiểm tra trace có đủ service/span relationship; xác định backend có hỗ trợ tính đồ thị trực tiếp hay cần chạy job Spark/Flink tạo dependency data. |
| Span có thứ tự thời gian khó hiểu | Kiểm tra đồng bộ đồng hồ giữa các node/container. Jaeger query có thể điều chỉnh clock skew dựa trên quan hệ span, nhưng việc điều chỉnh có thể làm thay đổi vị trí hiển thị và được đánh dấu trong UI. |

Một quy trình kiểm tra thực tế:

1. Tạo một request thử có trace ID xác định và xác nhận SDK tạo span tại dịch vụ đầu tiên.
2. Kiểm tra header **traceparent** ở từng chặng; so sánh trace ID trước và sau gateway hoặc message broker.
3. Kiểm tra receiver của collector có nhận span không, rồi xem log và metric nội bộ để tìm số request lỗi, số span bị drop, queue đầy hoặc retry tăng.
4. Tạm dùng debug exporter hoặc môi trường thử nghiệm với sampling cao để xác nhận span có đi qua processor hay bị filter/sampling loại.
5. Kiểm tra exporter, storage write errors, Kafka lag nếu có, và cấu hình storage mà query extension sử dụng.
6. Dùng trace ID để tìm trực tiếp trên Jaeger UI/API, đồng thời kiểm tra khoảng thời gian và retention.

Đặc biệt, tăng số replica collector không tự giải quyết được mất dữ liệu nếu nguyên nhân là storage không ghi kịp. Cần tìm bottleneck ở nơi thực sự làm hàng đợi tăng hoặc từ chối ghi. Với yêu cầu không mất span, phải thiết kế bảo đảm end-to-end: storage báo lỗi ghi, pipeline chờ kết quả đó, receiver trả lỗi có thể retry và client có retry/buffer đủ lâu. Kafka có thể cung cấp vùng đệm bền vững, nhưng offset, retry và xử lý bản ghi lỗi vẫn cần cấu hình đúng.

## Thực hành tốt khi instrument và vận hành

- Đặt **service.name** ổn định, có ý nghĩa và nhất quán giữa các phiên bản triển khai. Dùng resource attribute để phân biệt môi trường, namespace và phiên bản.
- Instrument cả inbound request lẫn outbound call, database và message consumer/producer để trace thể hiện đầy đủ các chặng quan trọng.
- Chuẩn hóa tên operation theo route template, ví dụ **/orders/{orderId}**, thay vì ghi URL chứa ID riêng của từng người dùng.
- Chọn attribute có giá trị chẩn đoán như HTTP/RPC status, database system, peer service và loại lỗi. Tránh đưa mật khẩu, token, dữ liệu cá nhân hoặc payload nhạy cảm vào span.
- Hạn chế attribute có cardinality rất cao như user ID, session ID hoặc URL đầy đủ; chúng làm tăng chi phí index và truy vấn.
- Truyền trace context xuyên qua HTTP/RPC và message broker. Với công việc bất đồng bộ, dùng link khi cần liên kết nhiều trace hoặc nhiều producer với một consumer.
- Thiết kế sampling theo mức độ quan trọng của dịch vụ, lưu lượng và mục tiêu điều tra. Theo dõi tác động của sampling lên khả năng quan sát.
- Đặt retention và giới hạn storage theo yêu cầu điều tra, quy định dữ liệu và ngân sách. Bảo vệ Jaeger UI/API bằng mạng nội bộ, TLS và cơ chế xác thực ở query server hoặc reverse proxy.
- Kết hợp trace với log và metric. Ghi trace ID/span ID vào log để chuyển từ span sang log; dùng metric để cảnh báo xu hướng và trace để phân tích request cụ thể.

## Khi nào nên dùng Jaeger

Jaeger phù hợp khi cần quan sát đường đi của request qua microservice, xác định độ trễ theo từng dependency, điều tra lỗi phân tán, xem quan hệ gọi giữa các dịch vụ và quản lý chi phí trace bằng sampling. Jaeger v2 đặc biệt phù hợp với hệ sinh thái OpenTelemetry vì ứng dụng có thể instrument bằng SDK chuẩn và gửi trace bằng OTLP.

Jaeger không tự instrument ứng dụng và không tự khôi phục context đã mất. Chất lượng kết quả phụ thuộc vào cách tạo span, propagation, sampling, pipeline, storage và retention. Nó cũng không thay thế hệ thống log/metric; các nguồn dữ liệu này cần được liên kết trong quy trình quan sát tổng thể.

## Tài liệu tham khảo

- [Jaeger v2 – Introduction](https://www.jaegertracing.io/docs/2.23/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [Jaeger v2 – Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/)
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [OpenTelemetry – Trace API and SDK](https://opentelemetry.io/docs/)
