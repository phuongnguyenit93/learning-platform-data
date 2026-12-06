# Đặc tả, API, SDK và các dự án triển khai

OpenTelemetry (OTel) cung cấp một kiến trúc mở để ứng dụng phát ra traces, metrics và logs theo các quy ước thống nhất. Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, mục tiêu là tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập ba tín hiệu có ngữ cảnh chung, thiết kế spans, truyền context, sampling và xuất telemetry qua Collector nhằm chẩn đoán luồng yêu cầu xuyên dịch vụ.

Để triển khai đúng, cần phân biệt bốn khái niệm thường bị gộp làm một: **đặc tả** định nghĩa hợp đồng; **API** là bề mặt mà mã ứng dụng và thư viện instrumentation gọi; **SDK** thực thi API và xử lý dữ liệu telemetry; còn **các dự án triển khai** cung cấp hiện thực cho từng ngôn ngữ, tự động instrumentation, Collector và tích hợp với hệ thống quan sát.

## 1. Kiến trúc tổng thể

Một luồng OpenTelemetry điển hình trong ứng dụng Spring Boot có các lớp sau:

1. Ứng dụng và thư viện tạo telemetry thông qua instrumentation tự động hoặc instrumentation thủ công.
2. OpenTelemetry API cung cấp các kiểu và thao tác độc lập với nhà cung cấp backend.
3. OpenTelemetry SDK nhận dữ liệu, gắn Resource, áp dụng sampling hoặc aggregation, chạy processor và chuyển dữ liệu đến exporter.
4. Exporter gửi telemetry bằng OTLP hoặc giao thức phù hợp đến OpenTelemetry Collector hay trực tiếp đến một backend.
5. Collector tiếp nhận, xử lý và định tuyến telemetry đến một hoặc nhiều hệ thống lưu trữ, phân tích.

Luồng thường dùng trong môi trường production:

```mermaid
flowchart LR
    A[Spring Boot application] --> B[Instrumentation]
    B --> C[OpenTelemetry API]
    C --> D[OpenTelemetry SDK]
    D -->|OTLP| E[OpenTelemetry Collector]
    E --> F[Trace backend]
    E --> G[Metrics backend]
    E --> H[Log backend]
```

Các lớp có ranh giới rõ ràng. Ứng dụng không cần phụ thuộc vào API riêng của từng backend. SDK có thể thay đổi cấu hình exporter mà không buộc mã nghiệp vụ phải thay đổi. Collector có thể tiếp nhận dữ liệu từ nhiều ứng dụng, áp dụng chính sách tập trung rồi gửi đến nhiều đích.

OTel không phải cơ sở dữ liệu, giao diện dashboard hay một backend quan sát duy nhất. Nó chuẩn hóa cách tạo, biểu diễn, truyền và xử lý telemetry để các thành phần khác nhau có thể phối hợp.

## 2. Đặc tả OpenTelemetry định nghĩa điều gì?

Đặc tả (specification) là bộ hợp đồng kỹ thuật chung của hệ sinh thái. Đặc tả mô tả hành vi và cấu trúc dữ liệu mà các API, SDK, instrumentation, exporter và Collector cần tuân theo. Nó giúp một thư viện instrumentation có thể phát telemetry tương thích với nhiều SDK và backend.

Các phần quan trọng gồm:

| Thành phần đặc tả | Vai trò |
| --- | --- |
| Trace API và trace data model | Mô tả cách tạo span, quan hệ cha-con, sự kiện, liên kết và trạng thái của trace |
| Metrics API và metrics data model | Mô tả instrument, phép đo, aggregation, temporality và cách biểu diễn metric |
| Logs data model và Logs API | Mô tả log record, mức độ nghiêm trọng, body, thuộc tính và liên hệ với trace |
| Context propagation | Quy định cách truyền trace context và baggage qua ranh giới tiến trình |
| Resource và instrumentation scope | Mô tả thực thể phát telemetry và thư viện đã tạo ra telemetry |
| Semantic conventions | Chuẩn hóa tên thuộc tính, tên span, metric và giá trị thuộc tính theo miền nghiệp vụ hoặc công nghệ |
| OTLP | Quy định giao thức truyền telemetry giữa SDK, Collector và các thành phần hỗ trợ |

Đặc tả không buộc mọi ngôn ngữ phải có cùng cách viết mã. Java, Go hay Python có thể có kiểu dữ liệu và cú pháp khác nhau, nhưng hành vi và mô hình dữ liệu phải tương thích với hợp đồng chung.

Cũng cần phân biệt **đặc tả** với **hiện thực**. Ví dụ, đặc tả mô tả API tạo span; dự án OpenTelemetry Java cung cấp các interface và lớp Java tương ứng. Đặc tả mô tả OTLP; SDK hoặc Collector cung cấp thành phần thực sự mã hóa, gửi và nhận dữ liệu.

Mỗi thành phần của hệ sinh thái có thể có mức độ ổn định và hỗ trợ khác nhau theo phiên bản. Khi chọn thư viện hoặc tính năng cho production, cần kiểm tra trạng thái hỗ trợ của đúng phiên bản đang dùng thay vì giả định mọi tín hiệu và mọi integration đều có cùng mức trưởng thành.

## 3. OpenTelemetry API: hợp đồng mà mã ứng dụng sử dụng

API là lớp giao tiếp giữa mã ứng dụng, thư viện và hệ sinh thái instrumentation. Mã nghiệp vụ sử dụng API để tạo span, ghi phép đo hoặc phát log có cấu trúc mà không cần biết telemetry sẽ được gửi đến backend nào.

Trong Java, các nhóm API chính gồm:

- **Trace API:** `TracerProvider`, `Tracer`, `SpanBuilder`, `Span` và các kiểu liên quan đến context.
- **Metrics API:** `MeterProvider`, `Meter`, các instrument như Counter, UpDownCounter, Histogram và Gauge.
- **Logs API:** các kiểu tạo log record và kết nối log với context hiện hành.
- **Context API:** giữ và truy xuất context hiện hành, hỗ trợ truyền ngữ cảnh qua các thao tác đồng bộ và bất đồng bộ.

Ứng dụng thường lấy một `Tracer` hoặc `Meter` từ đối tượng `OpenTelemetry`. Tên và phiên bản của thư viện instrumentation được truyền khi lấy đối tượng này để tạo **instrumentation scope**. Scope giúp người phân tích biết telemetry được tạo bởi thư viện nào và phiên bản nào.

Ví dụ, một thư viện xử lý đơn hàng có thể tạo tracer với tên `com.example.orders`. Span được tạo từ tracer đó mang thông tin scope tương ứng. Scope này khác với Resource: scope mô tả bộ instrumentation, còn Resource mô tả dịch vụ hoặc tiến trình phát telemetry.

Một đặc điểm quan trọng là API có thể tồn tại mà không có SDK hoạt động. Trong trường hợp không cài hoặc không bật SDK, hiện thực no-op có thể làm cho các lời gọi instrumentation không phát dữ liệu. Nhờ đó, thư viện có thể tích hợp OpenTelemetry API mà không bắt buộc mọi ứng dụng sử dụng thư viện đó phải cấu hình một backend telemetry.

API nên được dùng ở ranh giới có ý nghĩa quan sát. Không nên tạo span cho mọi hàm nhỏ hoặc ghi metric với nhãn có giá trị thay đổi liên tục. Instrumentation cần giúp giải thích hành vi hệ thống với chi phí hợp lý.

## 4. OpenTelemetry SDK: nơi xử lý và xuất telemetry

SDK là hiện thực chạy thực tế của API. SDK nhận dữ liệu được tạo ra, áp dụng cấu hình, xử lý vòng đời telemetry và chuyển dữ liệu đến exporter. Trong Java, ứng dụng có thể cấu hình SDK trực tiếp, dùng Spring Boot starter hoặc để Java agent cấu hình SDK theo cơ chế tự động.

Các provider thường được cấu hình riêng cho từng tín hiệu:

- `TracerProvider` quản lý việc tạo tracer và cấu hình trace pipeline.
- `MeterProvider` quản lý meter, reader, view và aggregation cho metrics.
- `LoggerProvider` quản lý việc tạo log record và xử lý logs.

### 4.1 Trace pipeline

Một trace pipeline thường có các thành phần:

- **Sampler:** quyết định span hoặc trace nào được ghi nhận theo chính sách sampling.
- **SpanProcessor:** nhận span khi span bắt đầu hoặc kết thúc, sau đó chuyển span đã kết thúc đến exporter hoặc hàng đợi.
- **SpanExporter:** chuyển span ra ngoài tiến trình, thường qua OTLP.
- **Resource:** gắn thông tin về dịch vụ, phiên bản, môi trường và thực thể chạy ứng dụng.

Với xử lý bất đồng bộ, BatchSpanProcessor gom nhiều span vào các lô trước khi xuất. Cách này giảm số lần gửi và hạn chế tác động đến luồng nghiệp vụ. SimpleSpanProcessor có thể hữu ích khi thử nghiệm hoặc chẩn đoán đơn giản, nhưng thường không phải lựa chọn phù hợp cho tải production lớn.

Sampling cần được xem là chính sách ở cấp trace. Với parent-based sampling, quyết định của span cha được kế thừa để các dịch vụ trong cùng một trace giữ được tính nhất quán. Head sampling quyết định sớm khi span được tạo. Tail sampling có thể quyết định sau khi Collector nhận đủ các span của trace, ví dụ giữ lại trace có lỗi hoặc độ trễ cao. Tail sampling cần định tuyến các span của cùng trace đến cùng một Collector instance có processor tương ứng; nếu phân tán tùy ý, Collector có thể không có đủ dữ liệu để đưa ra quyết định chính xác.

### 4.2 Metrics pipeline

Metrics SDK nhận các phép đo từ instrument, áp dụng view và aggregation, rồi dùng MetricReader để thu thập và xuất dữ liệu theo chu kỳ hoặc cơ chế phù hợp. Các instrument phổ biến:

| Instrument | Cách dùng điển hình |
| --- | --- |
| Counter | Đếm số sự kiện chỉ tăng, ví dụ số đơn hàng được xử lý |
| UpDownCounter | Theo dõi giá trị có thể tăng hoặc giảm, ví dụ số tác vụ đang chờ |
| Histogram | Ghi phân phối, ví dụ thời gian xử lý hoặc kích thước payload |
| Gauge | Quan sát giá trị tại thời điểm đo, ví dụ mức sử dụng tài nguyên |

View cho phép điều chỉnh cách một instrument được tổng hợp hoặc những thuộc tính nào được giữ lại. Đây là một cơ chế quan trọng để kiểm soát cardinality. Nếu metric có thuộc tính `user.id`, `request.id` hoặc URL chứa mã định danh, số chuỗi thời gian có thể tăng rất nhanh và làm tăng chi phí lưu trữ, truy vấn.

### 4.3 Logs pipeline

Logs SDK xử lý log record, có thể kết hợp với các bridge hoặc appender để đưa log từ framework logging vào mô hình OpenTelemetry. Log record có thể mang timestamp, observed timestamp, severity, body, attributes và trace context.

Không nên mặc định rằng bật trace exporter sẽ tự động thu thập mọi log của ứng dụng. Việc tích hợp phụ thuộc vào Java agent, starter, bridge, appender và phiên bản thư viện logging. Cần xác định rõ log đi theo pipeline OpenTelemetry hay tiếp tục được thu thập bởi agent logging hiện có để tránh gửi trùng hoặc mất log.

### 4.4 Resource và cấu hình SDK

Resource là tập thuộc tính mô tả thực thể tạo telemetry. Với dịch vụ Spring Boot, các thuộc tính thường dùng gồm:

- `service.name`: tên logic của dịch vụ, ví dụ `order-service`.
- `service.version`: phiên bản ứng dụng.
- `service.instance.id`: định danh của một instance cụ thể.
- `deployment.environment.name`: môi trường triển khai như staging hoặc production.
- Các thuộc tính nền tảng khác khi cần mô tả container, Kubernetes hoặc máy chủ.

Resource nên được gắn nhất quán cho mọi tín hiệu của cùng một dịch vụ. Không dùng Resource để lưu dữ liệu riêng của từng request; dữ liệu đó thuộc span attribute, log attribute hoặc metric attribute tùy mục đích.

SDK cũng cần được đóng đúng vòng đời. Khi ứng dụng dừng, cần cho các processor và exporter cơ hội flush dữ liệu còn trong hàng đợi trước khi tiến trình kết thúc. Nếu đóng SDK quá sớm hoặc không chờ flush, telemetry cuối cùng có thể bị mất.

## 5. Mô hình dữ liệu và ngữ cảnh dùng chung

OpenTelemetry định nghĩa các mô hình dữ liệu để traces, metrics và logs có thể liên kết và được phân tích cùng nhau.

### 5.1 Traces và spans

Trace mô tả hành trình của một yêu cầu hoặc một công việc xuyên qua nhiều thành phần. Trace gồm một hoặc nhiều span. Mỗi span đại diện cho một thao tác có thời gian bắt đầu, kết thúc và ngữ cảnh riêng.

Một span có thể chứa:

- Tên thao tác, thời điểm bắt đầu và thời lượng.
- Span context gồm trace ID, span ID và cờ trace.
- Quan hệ cha-con với span khác.
- Span kind như internal, server, client, producer hoặc consumer.
- Attributes mô tả thao tác, ví dụ phương thức HTTP, tên database hoặc trạng thái nghiệp vụ.
- Events ghi nhận mốc quan trọng trong vòng đời span.
- Links liên kết span với các span context khác mà không nhất thiết tạo quan hệ cha-con.
- Status thể hiện kết quả, đặc biệt khi thao tác thất bại.

Span cha và span con giúp phân rã thời gian xử lý. Ví dụ, một yêu cầu HTTP đến dịch vụ đơn hàng có thể chứa span xử lý controller, span truy vấn cơ sở dữ liệu và span gọi dịch vụ thanh toán. Khi xem trace, người vận hành có thể xác định thời gian bị tiêu tốn ở đâu và lỗi xuất hiện tại ranh giới nào.

### 5.2 Metrics

Metrics biểu diễn phép đo được tổng hợp theo thời gian. Chúng phù hợp để theo dõi xu hướng, tải, độ trễ và tỷ lệ lỗi trên quy mô lớn. Histogram thường được dùng để theo dõi phân phối độ trễ, từ đó tính các phân vị khi backend hỗ trợ.

Metrics không thay thế traces. Một metric như số yêu cầu lỗi tăng cao cho biết vấn đề đang xảy ra trên diện rộng; trace giúp điều tra một yêu cầu cụ thể và xác định đường đi gây lỗi. Khi cần liên kết hai loại dữ liệu, có thể sử dụng exemplars nếu pipeline và backend hỗ trợ.

### 5.3 Logs

Logs ghi lại sự kiện chi tiết, thường có body và thuộc tính mô tả ngữ cảnh. Log record có thể mang trace ID và span ID để người vận hành mở từ một log sang trace tương ứng. Nếu log được phát ra trong context của span hiện hành và bridge giữ đúng context, việc tương quan này sẽ đáng tin cậy hơn.

### 5.4 Context, Resource và instrumentation scope

Ba loại thông tin này giải quyết các câu hỏi khác nhau:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Context | Dữ liệu đang thuộc trace/span nào và được truyền đi ra sao? | Trace ID, span ID, baggage |
| Resource | Thực thể nào đã phát telemetry? | `service.name=order-service`, phiên bản, instance |
| Instrumentation scope | Thư viện hoặc instrumentation nào tạo telemetry? | `com.example.orders`, phiên bản thư viện |

Không nên đặt tất cả thông tin vào span attributes. Resource và scope giúp mô tả nguồn phát ở phạm vi ổn định; Context mang ngữ cảnh của thao tác đang thực hiện; span attributes mô tả chi tiết của một span.

## 6. Context propagation xuyên dịch vụ

Context propagation truyền ngữ cảnh quan sát qua ranh giới giữa thread, tiến trình và dịch vụ. Khi một dịch vụ nhận HTTP request, instrumentation đọc trace context từ header, tạo span server có liên hệ với trace hiện tại, rồi truyền context đó trong các lời gọi HTTP hoặc messaging tiếp theo.

OpenTelemetry thường sử dụng W3C Trace Context cho trace propagation. Header `traceparent` mang thông tin định danh trace, span cha và cờ trace. W3C Baggage cho phép truyền các cặp key-value bổ sung qua dịch vụ. Baggage cần được dùng thận trọng vì có thể lan truyền qua nhiều hệ thống và làm lộ dữ liệu không nên chia sẻ.

Trong ứng dụng Java, context hiện hành thường được lưu và truy xuất qua cơ chế context storage của SDK. Với xử lý đồng bộ, scope được mở khi thao tác bắt đầu và đóng khi kết thúc. Với tác vụ bất đồng bộ, thread pool, callback hoặc message listener, context phải được truyền sang tác vụ mới. Nếu context bị mất ở một ranh giới bất đồng bộ, trace có thể bị tách thành các đoạn không liên kết.

Các điểm cần kiểm tra khi triển khai propagation:

- HTTP client và server phải dùng instrumentation tương thích và cùng hiểu propagation format.
- Message producer và consumer cần truyền context qua metadata của message.
- Khi gọi executor hoặc tạo tác vụ bất đồng bộ, cần bảo đảm context được capture và restore đúng.
- Không đưa thông tin bí mật, token truy cập hoặc dữ liệu cá nhân vào baggage.
- Nếu nhận context từ nguồn không tin cậy, cần đánh giá ranh giới tin cậy và chính sách tiếp nhận trước khi dùng nó để quyết định sampling hoặc phân quyền.

## 7. Semantic conventions: tên thuộc tính nhất quán

Semantic conventions chuẩn hóa cách đặt tên span, metric và attribute cho các công nghệ hoặc miền nghiệp vụ. Nhờ đó, dashboard và truy vấn có thể dùng chung quy ước giữa các dịch vụ.

Ví dụ, instrumentation HTTP nên sử dụng các thuộc tính theo semantic conventions tương ứng cho phương thức, route, trạng thái và đích gọi. Instrumentation database nên mô tả hệ quản trị, thao tác và thông tin truy vấn theo quy ước phù hợp. Các thuộc tính dịch vụ như `service.name` và `service.version` cũng cần được dùng nhất quán.

Khi tự định nghĩa thuộc tính nghiệp vụ, nên:

1. Chọn tên có namespace rõ ràng, ví dụ `order.payment.method`.
2. Giữ kiểu dữ liệu ổn định giữa các lần phát.
3. Chỉ ghi những giá trị cần thiết để chẩn đoán hoặc phân tích.
4. Tránh dùng mã định danh có độ phân biệt cao làm nhãn metric.
5. Không ghi password, access token, session cookie hoặc payload nhạy cảm.

Semantic conventions có thể thay đổi theo phiên bản đặc tả. Khi nâng cấp instrumentation, cần kiểm tra thay đổi về tên thuộc tính và schema URL để truy vấn, dashboard và cảnh báo không bị sai lệch.

## 8. OTLP và OpenTelemetry Collector

OTLP (OpenTelemetry Protocol) là giao thức chuẩn để truyền traces, metrics và logs. OTLP hỗ trợ các cách truyền như gRPC và HTTP với Protobuf. Cần cấu hình giao thức và endpoint tương ứng giữa exporter của ứng dụng và receiver của Collector.

Collector là tiến trình độc lập có thể tiếp nhận telemetry, xử lý rồi xuất đến backend. Collector thường được triển khai theo hai mô hình:

- **Agent:** chạy gần ứng dụng, chẳng hạn sidecar hoặc daemon trên node, để nhận telemetry tại chỗ.
- **Gateway:** chạy như một tầng tập trung, nhận dữ liệu từ nhiều agent hoặc ứng dụng rồi định tuyến đến backend.

Một pipeline Collector gồm các nhóm thành phần:

| Thành phần | Nhiệm vụ |
| --- | --- |
| Receiver | Tiếp nhận dữ liệu từ OTLP hoặc nguồn khác |
| Processor | Biến đổi, lọc, lấy mẫu, giới hạn bộ nhớ hoặc gom lô |
| Exporter | Gửi dữ liệu đến backend hoặc hệ thống tiếp theo |
| Connector | Nối hai pipeline, có thể chuyển đổi hoặc tạo dữ liệu cho pipeline khác |
| Extension | Bổ sung chức năng vận hành như health check hoặc xác thực |

Ví dụ cấu hình minh họa dưới đây nhận cả ba tín hiệu qua OTLP, giới hạn bộ nhớ, gom lô rồi chuyển tiếp bằng OTLP đến một backend:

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

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Đây là cấu hình rút gọn để minh họa cấu trúc pipeline. `insecure: true` chỉ phù hợp với môi trường thử nghiệm được kiểm soát; môi trường production cần cấu hình TLS, xác thực và chính sách mạng phù hợp. Tên và cấu hình component phải khớp với distribution Collector đang triển khai vì không phải bản phân phối nào cũng đóng gói cùng một tập receiver, processor và exporter.

Collector giúp tách cấu hình định tuyến và xử lý khỏi ứng dụng. Tuy vậy, Collector cũng là một thành phần vận hành cần theo dõi: phải giám sát hàng đợi, retry, lỗi exporter, bộ nhớ, CPU và khả năng tiếp nhận khi backend gián đoạn.

## 9. Các dự án triển khai trong hệ sinh thái OpenTelemetry

OpenTelemetry là một hệ sinh thái gồm đặc tả, thư viện ngôn ngữ, instrumentation và thành phần thu thập. Những dự án sau thường liên quan trực tiếp đến một hệ thống Java/Spring Boot:

| Dự án | Phạm vi |
| --- | --- |
| OpenTelemetry Specification | Định nghĩa API, SDK, mô hình dữ liệu, propagation, semantic conventions và OTLP |
| OpenTelemetry Java | Cung cấp API, SDK và các module liên quan cho ứng dụng Java |
| OpenTelemetry Java Instrumentation | Cung cấp Java agent, instrumentation cho thư viện/framework và tích hợp dành cho ứng dụng Java |
| OpenTelemetry Collector | Cung cấp tiến trình nhận, xử lý và xuất telemetry |
| OpenTelemetry Collector Contrib | Tập hợp thêm receiver, processor, exporter và thành phần mở rộng do cộng đồng đóng góp |
| OpenTelemetry Operator | Hỗ trợ triển khai và cấu hình OpenTelemetry trong Kubernetes |
| Semantic Conventions | Duy trì quy ước tên và cấu trúc thuộc tính cho công nghệ, giao thức và miền nghiệp vụ |

Các dự án có thể phát hành độc lập và có chu kỳ phiên bản riêng. Khi chọn phiên bản Java agent, SDK, starter và Collector, cần kiểm tra ma trận tương thích cũng như trạng thái hỗ trợ của từng integration. Không nên chỉ nâng một thành phần mà bỏ qua thay đổi giao thức, cấu hình hoặc semantic conventions ở các thành phần còn lại.

### 9.1 Java SDK và Java instrumentation

OpenTelemetry Java cung cấp API và SDK để ứng dụng hoặc thư viện Java tạo telemetry. OpenTelemetry Java Instrumentation bổ sung các cách instrument thư viện phổ biến và framework. Java agent có thể gắn vào tiến trình JVM để tự động instrument các thành phần được hỗ trợ, ví dụ server HTTP, HTTP client, JDBC và messaging.

Tự động instrumentation giảm lượng mã phải sửa và tạo span ở các ranh giới kỹ thuật. Tuy nhiên, agent không thể tự suy ra mọi ý nghĩa nghiệp vụ. Những thao tác như tính giá, áp dụng chính sách giảm giá hoặc xác nhận đơn hàng có thể cần custom span và metric do nhóm phát triển bổ sung.

Spring Boot starter có thể tích hợp cấu hình và instrumentation theo cách phù hợp với vòng đời Spring. Cần chọn một phương án cấu hình nhất quán, đọc tài liệu đúng phiên bản và kiểm tra xem agent cùng starter có tạo instrumentation trùng nhau hay không.

### 9.2 Collector và các bản phân phối

Collector có thể được đóng gói thành bản phân phối với tập component khác nhau. Bản Collector lõi và bản Contrib không nhất thiết có cùng danh sách exporter hoặc processor. Một tổ chức cũng có thể xây dựng distribution riêng để chỉ chứa các component được phê duyệt.

Khi triển khai, nên chọn component theo nhu cầu thực tế, kiểm tra cấu hình trên đúng binary và ghim phiên bản. Cấu hình tham chiếu của một distribution không tự động bảo đảm chạy được trên distribution khác.

## 10. Tích hợp vào ứng dụng Java/Spring Boot

Có ba cách thường gặp để đưa OpenTelemetry vào ứng dụng:

1. **Java agent:** thêm agent vào JVM để tự động instrument các thư viện được hỗ trợ. Phù hợp khi muốn có telemetry nhanh trên nhiều ranh giới kỹ thuật mà ít sửa mã.
2. **Spring Boot starter hoặc cơ chế auto-configuration:** để Spring quản lý cấu hình và tích hợp instrumentation theo phiên bản starter.
3. **Instrumentation thủ công bằng API:** tạo span hoặc metric cho nghiệp vụ riêng mà instrumentation tự động không hiểu.

Các cách này có thể phối hợp, nhưng phải kiểm soát phạm vi để tránh span hoặc metric trùng lặp. Ví dụ, nếu agent đã tạo span cho HTTP server và JDBC, mã ứng dụng thường chỉ cần bổ sung span cho bước nghiệp vụ quan trọng ở giữa.

### 10.1 Tạo span nghiệp vụ

Ví dụ sau minh họa một span cho thao tác giữ hàng trong kho. Trong ứng dụng thực tế, `Tracer` nên được tạo từ đối tượng OpenTelemetry đã cấu hình và được inject theo cơ chế quản lý dependency của ứng dụng.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class InventoryTelemetry {
    private final Tracer tracer;

    public InventoryTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry
            .getTracer("com.example.inventory", "1.0.0");
    }

    public void reserve(String sku, Runnable operation) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.sku", sku);
            operation.run();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Khi một span hiện hành đã tồn tại, span mới thường trở thành span con của nó. Vì vậy, khi phương thức `reserve` được gọi trong quá trình xử lý request đã được instrument, trace sẽ giữ được quan hệ giữa request, nghiệp vụ giữ hàng và các thao tác kỹ thuật bên dưới.

Scope bảo đảm context của span được đặt làm context hiện hành trong khối xử lý và được khôi phục khi khối kết thúc. Việc gọi `end()` trong `finally` bảo đảm span được kết thúc cả khi nghiệp vụ phát sinh lỗi. Không nên giữ scope mở qua một ranh giới bất đồng bộ nếu không có cơ chế capture và restore context rõ ràng.

### 10.2 Tạo metric cho nghiệp vụ

Counter có thể dùng để đếm số đơn hàng đã xử lý. Ví dụ khái niệm:

```java
Meter meter = openTelemetry.getMeter("com.example.orders");

Counter processedOrders = meter
    .counterBuilder("orders.processed")
    .setDescription("Number of orders processed")
    .setUnit("{order}")
    .build();

processedOrders.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order.channel"),
        channel
    )
);
```

Thuộc tính `order.channel` phù hợp nếu số giá trị có giới hạn và được kiểm soát. Không nên thêm `order.id` vào metric vì mỗi đơn hàng có thể tạo một chuỗi thời gian riêng. Nếu cần tìm một đơn hàng cụ thể, trace hoặc log có ngữ cảnh thường phù hợp hơn.

### 10.3 Cấu hình qua biến môi trường

Khi dùng Java agent hoặc SDK hỗ trợ cấu hình chuẩn, có thể khai báo các giá trị như sau:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Các biến trên minh họa một cấu hình gửi ba tín hiệu qua OTLP và lấy mẫu trace theo tỷ lệ 10% với sampler parent-based. Cần xác minh biến nào được hỗ trợ bởi đúng SDK hoặc agent đang sử dụng. Endpoint, protocol và cổng phải khớp với receiver của Collector. Với production, cần cấu hình bảo mật cho đường truyền và đánh giá tỷ lệ sampling dựa trên tải, chi phí và yêu cầu điều tra sự cố.

## 11. Lựa chọn cách instrumentation

| Tiêu chí | Java agent | Spring Boot starter | API thủ công |
| --- | --- | --- | --- |
| Phạm vi chính | Thư viện và framework được hỗ trợ | Tích hợp theo hệ sinh thái Spring | Logic nghiệp vụ do nhóm định nghĩa |
| Thay đổi mã nguồn | Thường ít | Có thể cần dependency và cấu hình | Cần thêm mã instrumentation |
| Ưu điểm | Bao phủ nhanh các ranh giới kỹ thuật | Gắn với cấu hình và vòng đời ứng dụng | Diễn đạt chính xác ý nghĩa nghiệp vụ |
| Điểm cần kiểm tra | Tương thích JVM/thư viện, overhead, trùng instrumentation | Phiên bản starter, cấu hình SDK, xung đột với agent | Vòng đời span, context, cardinality và chi phí |

Một triển khai thực tế thường bắt đầu bằng agent hoặc starter để có trace cho HTTP, database và messaging. Sau đó nhóm bổ sung instrumentation thủ công cho các bước nghiệp vụ quan trọng. Metrics nên tập trung vào số lượng, tỷ lệ, độ trễ và trạng thái có ý nghĩa vận hành. Logs cần có cấu trúc và context để liên kết với trace.

## 12. Kiểm tra và vận hành

Sau khi tích hợp, cần kiểm tra luồng dữ liệu từ ứng dụng đến backend:

1. Xác nhận Resource có `service.name`, phiên bản và môi trường đúng.
2. Gửi một request thử và kiểm tra span server được tạo.
3. Kiểm tra span client hoặc database có quan hệ cha-con đúng.
4. Gọi qua một dịch vụ khác và xác nhận trace context được truyền qua HTTP hoặc messaging.
5. Tạo một lỗi có kiểm soát và kiểm tra exception, span status và log liên quan.
6. Tạo phép đo metric và xác nhận tên, kiểu, thuộc tính và aggregation.
7. Kiểm tra Collector nhận dữ liệu, xử lý batch và xuất thành công.
8. Dừng ứng dụng có kiểm soát để xác minh dữ liệu trong hàng đợi được flush.

Một số lỗi thường gặp:

- **Không có trace:** SDK chưa được khởi tạo, exporter bị tắt, endpoint sai hoặc agent không được nạp vào JVM.
- **Trace bị chia đoạn:** context không được truyền qua HTTP, message hoặc executor.
- **Span trùng lặp:** agent, starter và instrumentation thủ công cùng instrument một thao tác.
- **Metric có quá nhiều chuỗi thời gian:** thuộc tính có giá trị thay đổi liên tục được dùng làm dimension.
- **Mất telemetry khi shutdown:** processor chưa flush hoặc timeout đóng ứng dụng quá ngắn.
- **Collector nhận nhưng không xuất được:** exporter thiếu cấu hình, backend không truy cập được hoặc TLS/authentication không khớp.
- **Log không liên kết được với trace:** log được phát ngoài context hiện hành hoặc logging bridge không giữ trace context.

Nên theo dõi chính Collector và exporter bằng health check, log vận hành, metric về hàng đợi và lỗi gửi. Khi backend chậm hoặc gián đoạn, hàng đợi có thể tăng và dữ liệu có thể bị loại bỏ nếu vượt giới hạn bộ nhớ hoặc thời gian retry. Cần xác định trước mức mất dữ liệu có thể chấp nhận và cách cảnh báo.

## 13. Bảo mật và chi phí telemetry

Telemetry có thể chứa thông tin nhạy cảm. Span attributes, log body, baggage và Resource đều có thể bị lưu trữ hoặc chuyển qua nhiều hệ thống. Vì vậy:

- Không ghi token, mật khẩu, cookie, khóa bí mật hoặc payload nhạy cảm.
- Lọc hoặc che dữ liệu cá nhân trước khi gửi đến backend.
- Giới hạn quyền truy cập Collector và backend; dùng TLS và xác thực khi truyền qua mạng không tin cậy.
- Kiểm soát cardinality của metric và kích thước attributes.
- Chọn sampling phù hợp, đồng thời giữ đủ dữ liệu cho các tình huống điều tra lỗi.
- Đặt giới hạn bộ nhớ, batch, retry và queue cho Collector theo tải thực tế.
- Kiểm tra chính sách lưu trữ và quyền truy cập dữ liệu telemetry như với dữ liệu vận hành khác.

Sampling giảm lượng trace được lưu, nhưng không thay thế kiểm soát dữ liệu nhạy cảm. Dữ liệu không nên được phát ra ngay từ đầu nếu không có mục đích hợp lệ.

## 14. Checklist thiết kế trước khi đưa vào production

- [ ] Chọn phiên bản Java agent, SDK hoặc Spring Boot starter tương thích với ứng dụng.
- [ ] Xác định rõ thành phần nào chịu trách nhiệm instrumentation HTTP, database, messaging và nghiệp vụ.
- [ ] Đặt Resource nhất quán cho service name, service version, instance và môi trường.
- [ ] Chọn propagation format và kiểm tra context qua mọi ranh giới đồng bộ, bất đồng bộ.
- [ ] Xây dựng quy ước span, metric và attributes theo semantic conventions khi có thể.
- [ ] Chọn sampler và tỷ lệ sampling phù hợp với yêu cầu điều tra, tải và chi phí.
- [ ] Cấu hình OTLP endpoint, protocol, TLS và xác thực.
- [ ] Cấu hình Collector pipeline, memory limiter, batch và exporter cần thiết.
- [ ] Kiểm soát cardinality, dữ liệu nhạy cảm, retry và shutdown flush.
- [ ] Kiểm tra traces, metrics và logs trong backend bằng một luồng request thực tế.

Khi nắm được ranh giới giữa đặc tả, API, SDK và các dự án triển khai, nhóm phát triển có thể thay đổi cách thu thập hoặc backend mà vẫn giữ được instrumentation nhất quán. Với Java/Spring Boot, cách tiếp cận hiệu quả là dùng instrumentation tự động cho hạ tầng phổ biến, bổ sung API thủ công cho nghiệp vụ, chuẩn hóa Resource và semantic conventions, rồi chuyển telemetry qua Collector để áp dụng chính sách vận hành tập trung.
