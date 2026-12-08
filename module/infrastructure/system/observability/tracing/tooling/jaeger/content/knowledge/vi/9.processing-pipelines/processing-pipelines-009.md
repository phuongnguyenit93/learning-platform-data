# Chia dữ liệu sang nhiều pipeline và đích xuất

Một hệ thống observability có thể cần lưu trace trong Jaeger để điều tra request, đồng thời gửi một bản sao tới Collector trung tâm, Kafka hoặc kho phân tích dài hạn. Có môi trường cần áp dụng chính sách khác nhau cho từng nhóm dữ liệu: trace giao dịch được giữ đầy đủ trong Jaeger, trace phục vụ phân tích được lọc thuộc tính nhạy cảm, còn trace có lỗi được chuyển sang pipeline ưu tiên. Jaeger v2 dựa trên OpenTelemetry Collector nên có thể tổ chức những luồng này bằng nhiều exporter, nhiều pipeline và connector.

Khi thiết kế, cần phân biệt ba cách chia dữ liệu:

1. **Nhiều exporter trong cùng một pipeline:** mọi span đã qua processor được gửi tới tất cả exporter được khai báo.
2. **Nhiều pipeline dùng chung receiver:** cùng dữ liệu đầu vào được đưa qua các chuỗi processor độc lập, sau đó có thể đi tới các đích khác nhau.
3. **Connector nối các pipeline:** dữ liệu được chuyển từ pipeline này sang pipeline khác; connector có thể forward hoặc định tuyến theo điều kiện tùy component.

Chọn đúng mô hình giúp tránh ghi trùng không chủ đích, giữ chính sách xử lý nhất quán và xác định rõ lỗi ở từng đích. Trong Jaeger v2, tên component và khả năng sử dụng phụ thuộc image/build cụ thể; cần xác minh receiver, processor, exporter và connector có trong bản phân phối đang chạy.

## 1. Phân biệt fan-out và routing

**Fan-out** tạo nhiều bản gửi từ cùng một luồng dữ liệu. Ví dụ, collector nhận một trace, chuẩn hóa resource, batch rồi gửi bản đó vào Jaeger storage và một OTLP gateway khác. Mỗi đích nhận cùng tập span sau xử lý.

**Routing** chọn pipeline hoặc đích dựa trên thuộc tính, ví dụ service name, environment, tenant hoặc trạng thái của span. Một trace có thể được gửi tới một nhánh cụ thể hoặc nhiều nhánh nếu quy tắc định tuyến cho phép. Routing cần có điều kiện rõ ràng và nhánh mặc định để xử lý dữ liệu không khớp.

| Nhu cầu | Mô hình phù hợp | Hành vi |
|---|---|---|
| Lưu mọi trace vào Jaeger và gửi bản sao sang OTLP gateway | Nhiều exporter trong một pipeline | Cùng dữ liệu được gửi tới từng exporter |
| Lưu trace vào Jaeger, đồng thời tạo bản đã loại dữ liệu nhạy cảm cho kho phân tích | Nhiều pipeline hoặc connector | Mỗi nhánh có processor và chính sách riêng |
| Gửi trace của từng nhóm dịch vụ tới backend khác nhau | Routing connector | Chọn nhánh dựa trên thuộc tính |
| Đưa trace lỗi vào pipeline ưu tiên và vẫn lưu bản đầy đủ | Fan-out hoặc routing nhiều nhánh | Có thể gửi cùng trace tới cả nhánh chung và nhánh ưu tiên |
| Chuyển dữ liệu qua một pipeline xử lý trung gian | Connector | Pipeline nguồn xuất qua connector, pipeline đích nhận từ connector |

Nhiều exporter không có nghĩa là một exporter dự phòng cho exporter còn lại. Nếu pipeline có hai exporter, cả hai đều là đích của dữ liệu. Một exporter lỗi không tự động khiến exporter kia thay thế nó; cách xử lý lỗi, retry và backpressure phụ thuộc component cùng phiên bản Collector.

## 2. Fan-out tới nhiều exporter trong cùng pipeline

Đây là cách đơn giản nhất khi tất cả đích cần cùng một tập dữ liệu và cùng chính sách xử lý. Pipeline nhận OTLP, chạy các processor chung rồi gửi kết quả tới Jaeger storage và một OTLP endpoint khác.

Ví dụ minh họa:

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
    limit_mib: 1024
    spike_limit_mib: 256
  batch:
    send_batch_size: 1024
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
  otlp/secondary:
    endpoint: otel-gateway.example:4317
    tls:
      insecure: false

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, otlp/secondary]
~~~

Trong ví dụ:

- OTLP receiver tiếp nhận trace từ ứng dụng.
- memory_limiter bảo vệ bộ nhớ Collector.
- batch gom span trước khi gửi.
- jaeger_storage_exporter ghi vào backend mà Jaeger Query sử dụng.
- otlp/secondary gửi một bản sao tới OTLP gateway thứ hai.

Đây là cấu hình minh họa về cấu trúc. Memory storage chỉ phù hợp với thử nghiệm và mất dữ liệu khi tiến trình dừng. Component OTLP exporter và Jaeger storage exporter phải có trong image/build; backend production cần cấu hình lưu trữ bền vững, xác thực, TLS, retention và tài nguyên. Endpoint đích cần được thay bằng địa chỉ có thể truy cập từ collector.

Fan-out trong cùng pipeline phù hợp khi hai đích cần cùng một dữ liệu đã xử lý. Nếu một đích cần loại bỏ thông tin nhạy cảm còn Jaeger cần giữ dữ liệu phục vụ điều tra theo chính sách khác, không nên áp dụng một processor xóa dữ liệu trước fan-out rồi kỳ vọng Jaeger vẫn nhận được bản gốc. Hãy tách nhánh xử lý để mỗi đích nhận đúng dữ liệu được phép.

## 3. Dùng chung receiver cho nhiều pipeline

OpenTelemetry Collector cho phép một receiver được tham chiếu trong nhiều pipeline. Khi receiver nhận telemetry, dữ liệu được đưa vào từng pipeline đã đăng ký receiver đó. Mỗi pipeline có thể có processor và exporter riêng.

Ví dụ, cùng OTLP đầu vào được ghi vào Jaeger storage và chuyển sang một kho phân tích sau khi loại bỏ thuộc tính không được phép chia sẻ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc: {}
      http: {}

processors:
  memory_limiter/jaeger:
    check_interval: 1s
    limit_mib: 1024
  batch/jaeger:
    send_batch_size: 1024
  attributes/archive:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
  batch/archive:
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
  otlp/archive:
    endpoint: archive-gateway.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces/jaeger:
      receivers: [otlp]
      processors: [memory_limiter/jaeger, batch/jaeger]
      exporters: [jaeger_storage_exporter]
    traces/archive:
      receivers: [otlp]
      processors: [attributes/archive, batch/archive]
      exporters: [otlp/archive]
~~~

Ví dụ chỉ minh họa cách tách chính sách theo pipeline. Cần khai báo và cấu hình storage extension cho primary, query extension nếu cần UI/API, đồng thời xác nhận component attributes và OTLP exporter có trong image. Tên và schema processor có thể thay đổi theo phiên bản component.

Trong mô hình này, cùng receiver được sử dụng ở hai pipeline nhưng các processor thuộc mỗi nhánh hoạt động độc lập. Nhánh Jaeger giữ tập dữ liệu theo chính sách của Jaeger; nhánh archive xóa hai thuộc tính được nêu trước khi export. Không nên dùng cùng một processor instance ở nhiều nhánh nếu cấu hình hoặc trạng thái của nó cần tách biệt; đặt tên instance riêng giúp người vận hành đọc pipeline rõ ràng.

Lưu ý: xóa user.email hoặc authorization header chỉ là ví dụ minh họa. Cần kiểm kê mọi vị trí có thể chứa dữ liệu nhạy cảm, bao gồm resource attributes, span attributes, events, links, exception message và baggage. Một thuộc tính có thể được ghi dưới tên khác hoặc lặp lại ở nhiều span. Chính sách redaction phải được kiểm thử trên dữ liệu thật đã được phép sử dụng.

## 4. Khi nào cần connector?

Connector là component có thể đóng vai trò exporter ở pipeline nguồn và receiver ở pipeline đích. Nhờ vậy, một pipeline có thể chuyển dữ liệu sang pipeline khác mà không cần gửi qua một endpoint mạng bên ngoài.

Connector hữu ích khi:

- Muốn chia dữ liệu theo điều kiện thay vì gửi tất cả bản sao tới mọi đích.
- Cần một pipeline trung gian chuẩn hóa hoặc phân loại dữ liệu.
- Cần chuyển đổi một tín hiệu thành luồng xử lý khác nếu connector hỗ trợ.
- Muốn tách pipeline ingest chung khỏi các pipeline chuyên biệt theo nhóm dịch vụ hoặc chính sách.

Ví dụ khái niệm:

~~~text
OTLP receiver
     |
     v
Pipeline ingest
     |
     v
Routing connector
     |--------------------|
     v                    v
Pipeline payments     Pipeline default
     |                    |
     v                    v
Jaeger storage         OTLP archive
~~~

Connector phải được khai báo trong khối connectors. Pipeline nguồn tham chiếu connector trong danh sách exporters; pipeline đích tham chiếu cùng connector trong danh sách receivers. Connector không tự hoạt động chỉ vì được khai báo; cả hai đầu phải được nối vào service.pipelines.

## 5. Định tuyến theo thuộc tính

Routing connector có thể chuyển span tới pipeline phù hợp dựa trên điều kiện. Ví dụ, nhóm payment được gửi tới pipeline chuyên biệt; dữ liệu còn lại đi tới pipeline mặc định. Cấu trúc dưới đây minh họa cách kết nối routing connector; cú pháp statement, context OTTL và tên trường phải được xác minh theo phiên bản routing connector trong image.

~~~yaml
connectors:
  routing:
    table:
      - statement: route() where resource.attributes["service.name"] == "payments"
        pipelines: [traces/payments]
    default_pipelines: [traces/default]

receivers:
  otlp:
    protocols:
      grpc: {}

processors:
  batch/payments:
    send_batch_size: 512
  batch/default:
    send_batch_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
  otlp/default:
    endpoint: archive-gateway.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces/ingest:
      receivers: [otlp]
      exporters: [routing]
    traces/payments:
      receivers: [routing]
      processors: [batch/payments]
      exporters: [jaeger_storage_exporter]
    traces/default:
      receivers: [routing]
      processors: [batch/default]
      exporters: [otlp/default]
~~~

Trong ví dụ, routing connector đọc resource attribute service.name. Resource attribute mô tả dịch vụ tạo span; nếu muốn định tuyến theo span attribute, phải dùng đúng context và biểu thức của connector. Không dùng attributes["service.name"] một cách máy móc khi service.name nằm trong resource.

Routing theo service name chỉ phù hợp khi giá trị này đáng tin cậy và được chuẩn hóa. Nếu ứng dụng gửi service name tùy ý, tenant có thể giả mạo tên để đẩy dữ liệu sang nhánh khác. Với hệ thống nhiều tenant, cần xác thực danh tính nguồn và gắn tenant/resource attribute tại ranh giới tin cậy, thay vì tin hoàn toàn metadata do client tự gửi.

Nếu một route cần gửi cùng dữ liệu tới nhiều pipeline, kiểm tra khả năng khai báo nhiều pipeline trong một route của đúng connector release. Cũng phải xác định hành vi khi không route nào khớp: dùng nhánh mặc định, từ chối hay ghi log/metric. Không để dữ liệu không khớp biến mất âm thầm.

## 6. Đặt processor trước hay sau điểm chia nhánh?

Vị trí processor quyết định chính sách nào được áp dụng cho tất cả dữ liệu và chính sách nào chỉ áp dụng cho một nhánh.

| Vị trí | Tác dụng | Ví dụ |
|---|---|---|
| Trước fan-out/routing | Áp dụng chung cho mọi nhánh | Memory limiter, chuẩn hóa resource, loại secret bắt buộc |
| Sau khi chia pipeline | Chính sách riêng cho từng đích | Redaction cho archive, batch size khác nhau, sampling riêng |
| Trước tail sampling | Chuẩn hóa thuộc tính dùng trong quyết định | Gắn environment hoặc sửa service metadata |
| Sau tail sampling | Xử lý dữ liệu đã được chọn | Batch và export tới storage |

Những quy tắc bảo vệ dữ liệu bắt buộc nên được đặt ở ranh giới tin cậy trước khi dữ liệu đi tới bất kỳ đích nào không được phép nhận dữ liệu gốc. Nếu một nhánh được phép giữ trường chi tiết còn nhánh khác phải redaction, hãy phân quyền và kiểm thử cả hai đường đi để tránh gửi nhầm bản chưa làm sạch.

Memory limiter thường được đặt sớm trong từng pipeline có tải riêng. Batch thường đặt gần exporter để mỗi nhánh có thể dùng batch size và timeout khác nhau. Nếu đặt batch trước khi chia nhánh, các nhánh có thể nhận batch đã được tạo ở upstream; lợi ích và giới hạn cụ thể phụ thuộc cơ chế connector/fan-out.

## 7. Sampling và nhiều đích xuất

Sampling trước điểm chia nhánh ảnh hưởng tới tất cả đích. Ví dụ, nếu Collector loại 90% trace trước khi fan-out, cả Jaeger và archive chỉ nhận phần còn lại. Nếu một đích cần trace đầy đủ còn đích kia chỉ cần sample, đặt sampling riêng ở nhánh sau khi chia dữ liệu.

Head sampling ở SDK xảy ra trước Collector. Trace đã bị SDK loại sẽ không xuất hiện ở bất kỳ pipeline nào phía sau. Không thể khôi phục trace đó bằng cách thêm exporter hoặc pipeline.

Tail sampling cần đủ span của cùng trace để đưa ra quyết định. Nếu routing theo service name khiến span của một trace bị chia sang các pipeline khác nhau, mỗi nhánh có thể chỉ nhìn thấy một phần trace. Nếu tail sampling là yêu cầu, phải thiết kế routing theo trace ID và giữ các span của cùng trace trong cùng phạm vi xử lý. Xem xét span đến muộn, decision wait time, memory limit, số replica và rebalance.

Một chính sách có thể là:

- Jaeger lưu toàn bộ trace đã được SDK gửi, trong giới hạn tài nguyên và chính sách lưu trữ.
- Archive chỉ nhận trace được sampling theo tỷ lệ hoặc điều kiện riêng.
- Nhánh lỗi nhận bản sao của trace có status ERROR để phục vụ điều tra ưu tiên.

Để triển khai chính sách này, phải xác định điểm quyết định sampling và cách fan-out dữ liệu. Nếu muốn giữ trace lỗi ở nhánh ưu tiên nhưng vẫn áp dụng sampling ở nhánh archive, cần đặt logic sau điểm chia nhánh hoặc dùng connector có khả năng route/fan-out theo điều kiện. Kiểm tra semantics của processor để bảo đảm trace lỗi không bị loại trước khi tới nhánh ưu tiên.

## 8. Fan-out và tác động đến dữ liệu trùng

Khi cùng một span được gửi tới nhiều exporter, mỗi backend có thể lưu một bản. Đây là bản sao có chủ đích giữa các hệ thống. Tuy nhiên, retry, replay hoặc nhiều đường ingest đồng thời có thể tạo duplicate trong cùng một backend.

Các trường hợp cần phân biệt:

- **Bản sao giữa các đích:** một span có mặt trong Jaeger và archive theo thiết kế.
- **Duplicate trong cùng đích:** cùng span được gửi lại do retry, replay hoặc hai pipeline cùng ghi một storage.
- **Trace bị chia nhánh:** các span của một trace đi tới các pipeline khác nhau; đây không phải duplicate nhưng có thể làm trace thiếu ở mỗi backend.
- **Trace lặp do ứng dụng:** instrumentation tạo hai span cho cùng thao tác vì auto-instrumentation và instrumentation thủ công cùng hoạt động.

Nếu hai pipeline cùng ghi vào một Jaeger storage backend, phải xác định rõ mục đích. Cùng một receiver dùng chung cho hai pipeline có thể khiến mỗi span được ghi hai lần nếu cả hai nhánh đều xuất tới cùng storage. Không dùng hai nhánh như cơ chế HA nếu chưa có semantics deduplication được xác nhận.

Ghi lại trace ID và span ID để so sánh. Khi backend không hỗ trợ deduplicate theo span ID, cần ngăn duplicate ở nguồn hoặc thiết kế chỉ một nhánh có quyền ghi vào backend chính.

## 9. Backpressure và lỗi độc lập giữa các đích

Nhiều exporter làm tăng số kết nối, lưu lượng mạng và tài nguyên. Mỗi exporter có thể có queue, retry, timeout và sending rate riêng. Một đích chậm có thể làm tăng bộ nhớ hoặc ảnh hưởng pipeline tùy cơ chế fan-out của Collector version và cách exporter được cấu hình.

Không mặc định rằng lỗi của một exporter sẽ không ảnh hưởng exporter khác. Hãy kiểm tra:

- Fan-out consumer xử lý lỗi từ nhiều downstream như thế nào.
- Exporter queue có tách riêng theo component instance không.
- Retry có giới hạn thời gian và số lần không.
- Queue đầy sẽ block, drop hay trả lỗi về upstream.
- Memory limiter có đủ bảo vệ tiến trình khi một đích chậm.
- Backend có thể tiếp nhận lưu lượng tăng thêm từ fan-out không.

Nếu cần cách ly lỗi mạnh, có thể tách tầng bằng Kafka hoặc một Collector gateway riêng. Collector đầu vào publish một lần tới broker; các consumer/pipeline riêng đọc topic và ghi vào từng backend. Mô hình này tăng độ phức tạp, cần quản lý partition, consumer group, retention, offset và duplicate khi replay. Chỉ thêm broker khi yêu cầu về buffer, cách ly hoặc replay đủ lớn để biện minh cho chi phí vận hành.

## 10. Bảo mật và phân quyền theo đích

Mỗi đích có thể có chính sách truy cập và thời gian lưu khác nhau. Jaeger phục vụ điều tra vận hành có thể chỉ cho SRE truy cập; archive có thể được dùng cho phân tích tập trung với retention dài hơn; gateway ngoài cụm cần TLS và xác thực.

Thiết kế tối thiểu:

- Dùng TLS và credentials riêng cho từng exporter khi endpoint yêu cầu.
- Không lưu secret trong ConfigMap hoặc file cấu hình được commit.
- Cấp quyền ghi/đọc tối thiểu ở từng backend.
- Redact dữ liệu nhạy cảm trước khi gửi tới đích không được phép nhận.
- Kiểm soát ai có quyền thay đổi routing table và pipeline config.
- Giới hạn tenant/service được phép chọn nhánh bằng metadata do hệ thống tin cậy gắn.
- Theo dõi lỗi xác thực và request bị từ chối ở từng exporter.

Nếu cùng một pipeline gửi trace tới nhiều tổ chức hoặc môi trường, cần xác minh quy tắc data residency, retention và quyền truy cập trước khi bật fan-out. Một bản sao dữ liệu có thể tồn tại lâu hơn bản chính nếu archive có retention khác; chính sách xóa và xử lý yêu cầu dữ liệu phải áp dụng cho mọi đích.

## 11. Quan sát hoạt động của từng nhánh

Không chỉ theo dõi số span ở receiver. Cần quan sát riêng số liệu ở từng pipeline và exporter:

| Thành phần | Số liệu cần theo dõi | Câu hỏi |
|---|---|---|
| Receiver dùng chung | Accepted/refused spans, request errors | Dữ liệu có vào hệ thống không? |
| Pipeline xử lý chung | Processor errors, dropped spans, memory usage | Có bước xử lý chung nào loại dữ liệu? |
| Pipeline Jaeger | Export success/failure, storage write latency | Trace có được lưu ở Jaeger không? |
| Pipeline archive | Export success/failure, queue size, retry | Bản sao có tới archive không? |
| Routing connector | Số record theo route, default route, routing errors | Dữ liệu có đi đúng nhánh không? |
| Query | Trace lookup và index latency | Dữ liệu đã lưu có thể truy vấn không? |

Tên metric cụ thể phụ thuộc phiên bản Collector và component. Dùng telemetry nội bộ của bản phân phối đang chạy, đồng thời gắn nhãn pipeline/exporter phù hợp nếu component hỗ trợ. Tránh tạo cardinality quá cao bằng cách gắn trace ID hoặc user ID làm label metric.

Khi một trace không xuất hiện ở một đích:

1. Lấy trace ID và xác nhận receiver đã nhận span.
2. Xác định pipeline nào được chọn hoặc pipeline nào dùng chung receiver.
3. Kiểm tra processor có filter, sampling hoặc transform làm dữ liệu đổi/biến mất không.
4. Kiểm tra exporter tương ứng có gửi thành công, retry hoặc queue đầy không.
5. Kiểm tra backend và truy vấn theo trace ID.
6. So sánh kết quả giữa các đích để xác định nhánh nào bị lỗi.

## 12. Kiểm thử fan-out và routing

Trước khi đưa nhiều pipeline vào production, tạo một bộ trace mẫu có service name và thuộc tính phân loại rõ ràng. Kiểm thử từng trường hợp:

| Trường hợp | Dữ liệu đầu vào | Kết quả mong đợi |
|---|---|---|
| Fan-out cơ bản | Một trace từ service A | Trace có mặt ở cả Jaeger và đích thứ hai |
| Route khớp | Trace có resource service.name = payments | Đi tới pipeline payments |
| Route mặc định | Trace không khớp điều kiện nào | Đi tới pipeline default hoặc hành vi fallback đã định |
| Redaction | Span có thuộc tính cần xóa | Nhánh archive không còn thuộc tính đó; nhánh khác theo chính sách riêng |
| Sampling riêng | Hai nhánh có tỷ lệ sampling khác nhau | Số trace mỗi đích phù hợp chính sách |
| Exporter lỗi | Một đích tạm thời unavailable | Lỗi được ghi nhận; hành vi của đích còn lại đúng với semantics đã xác minh |
| Retry/replay | Gửi lại cùng trace ID | Không tạo duplicate ngoài dự kiến trong từng backend |
| Trace nhiều span | Span cha và con đến từ nhiều service | Quan hệ trace được giữ ở các đích cần đầy đủ |

Với mỗi lần thử, lưu image digest, config hash, trace ID, service name, thời gian, số span ở từng đích, status exporter và queue metrics. Không chỉ kiểm tra một trace xuất hiện trong UI; cần xác minh cả nhánh route mặc định và trường hợp lỗi.

### Quy trình triển khai từng bước

1. Bắt đầu bằng một pipeline OTLP tới Jaeger storage và xác nhận ingest/query.
2. Thêm exporter thứ hai, giữ nguyên processor; xác nhận cả hai đích nhận cùng trace.
3. Nếu cần chính sách riêng, tạo pipeline riêng và kiểm thử receiver dùng chung.
4. Nếu cần điều kiện route, thêm connector và nhánh default.
5. Thêm redaction, filter hoặc sampling từng bước; so sánh dữ liệu trước/sau.
6. Thử một exporter unavailable và theo dõi ảnh hưởng tới nhánh còn lại.
7. Kiểm tra duplicate, trace completeness, resource usage và chi phí lưu trữ.
8. Lưu cấu hình hoạt động tốt, rollout có kiểm soát và giữ khả năng rollback.

## 13. Lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Một exporter không nhận dữ liệu | Exporter khai báo nhưng không được tham chiếu trong pipeline | Kiểm tra service.pipelines và tên component |
| Tất cả đích đều thiếu cùng span | Receiver, processor chung hoặc sampling trước điểm chia nhánh | Kiểm tra pipeline nguồn và processor chung |
| Một nhánh thiếu thuộc tính | Processor redaction/transform ở nhánh đó | Kiểm tra thứ tự processor và dữ liệu sau biến đổi |
| Route không khớp | Sai OTTL context, sai tên attribute hoặc resource/span nhầm lẫn | Kiểm tra resource.attributes và span attributes |
| Dữ liệu không khớp rơi mất | Không cấu hình default route hoặc fallback | Xác định và kiểm thử nhánh mặc định |
| Cùng span xuất hiện hai lần trong Jaeger | Hai pipeline cùng ghi một storage hoặc retry/replay | Chỉ định một đường ghi chính và kiểm tra dedup semantics |
| Một exporter chậm làm tăng queue | Backpressure hoặc queue/retry không đủ | Kiểm tra exporter metrics, tăng capacity có kiểm soát hoặc tách tầng |
| Component connector không khởi động | Image không chứa connector hoặc schema sai | Xác minh build và cấu hình đúng release |
| Trace bị thiếu span sau routing | Các span cùng trace đi sang nhánh khác nhau | Định tuyến theo trace ID khi cần trace affinity |
| Chi phí lưu trữ tăng mạnh | Fan-out tới nhiều backend hoặc retention dài | Rà soát mục đích, sampling, retention và dung lượng |

## 14. Checklist thiết kế

Trước khi bật nhiều pipeline hoặc đích xuất, xác nhận:

- Mục tiêu là fan-out toàn bộ, chia pipeline theo chính sách hay routing theo điều kiện.
- Mọi receiver, processor, exporter và connector có trong Jaeger v2 image/build đã pin.
- Pipeline nguồn và đích được nối đúng trong service.pipelines.
- Nhiều exporter trong một pipeline chỉ được dùng khi mọi đích cần cùng dữ liệu đã xử lý.
- Processor redaction và bảo vệ dữ liệu được đặt trước mọi đích không được phép nhận dữ liệu gốc.
- Resource attribute dùng cho routing được chuẩn hóa và đến từ nguồn tin cậy.
- Có nhánh mặc định cho dữ liệu không khớp điều kiện.
- Sampling/tail sampling không làm mất trace cần giữ và có trace affinity phù hợp.
- Không có hai pipeline ngoài ý muốn cùng ghi vào một storage backend.
- Retry, queue, timeout, backpressure và hành vi khi một exporter lỗi đã được thử nghiệm.
- TLS, authentication, ACL, secret và retention phù hợp với từng đích.
- Dashboard theo dõi riêng receiver, processor, connector, exporter và backend.
- Có bộ trace mẫu xác minh fan-out, route, redaction, fallback, duplicate và rollback.

Chia dữ liệu sang nhiều pipeline và đích xuất giúp Jaeger v2 phục vụ nhiều nhu cầu quan sát mà vẫn giữ chính sách xử lý riêng cho từng luồng. Dùng nhiều exporter khi cần bản sao giống nhau; dùng pipeline riêng khi cần xử lý khác nhau; dùng connector khi cần nối hoặc định tuyến giữa các pipeline. Hãy xác minh component theo đúng image, theo dõi từng nhánh và kiểm thử cả trường hợp lỗi để bảo đảm trace đến đúng nơi mà không bị lọc, ghi trùng hoặc thất lạc ngoài dự kiến.
