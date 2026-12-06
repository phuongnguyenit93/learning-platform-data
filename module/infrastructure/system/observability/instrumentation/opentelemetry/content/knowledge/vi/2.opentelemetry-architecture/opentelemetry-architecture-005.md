# Exporter: chuyển dữ liệu từ SDK tới điểm nhận

Trong một ứng dụng Java/Spring Boot có OpenTelemetry, instrumentation tạo ra spans, measurements và log records. SDK tiếp nhận các dữ liệu này, áp dụng cấu hình xử lý, rồi chuyển chúng tới nơi lưu trữ hoặc phân tích. Thành phần đảm nhiệm việc chuyển dữ liệu ra khỏi SDK được gọi là **exporter**.

Exporter là mắt xích nối hoạt động quan sát bên trong ứng dụng với hệ thống nhận telemetry bên ngoài. Nó quyết định cách mã hóa dữ liệu, giao thức truyền và đích nhận. Một ứng dụng có thể xuất trực tiếp tới backend, nhưng trong hệ thống nhiều dịch vụ, cách phổ biến là gửi telemetry qua OpenTelemetry Collector để tập trung xử lý, định tuyến và quản lý kết nối tới các backend.

## 1. Exporter nằm ở đâu trong kiến trúc?

Luồng tổng quát của telemetry gồm các bước:

1. Instrumentation trong ứng dụng tạo dữ liệu quan sát, ví dụ span cho HTTP request, measurement cho thời gian xử lý hoặc log record cho lỗi nghiệp vụ.
2. OpenTelemetry SDK tiếp nhận dữ liệu, gắn Resource và các thuộc tính cần thiết, rồi áp dụng processor hoặc reader tương ứng với từng tín hiệu.
3. Exporter chuyển dữ liệu đã được SDK chuẩn bị thành định dạng và giao thức mà điểm nhận hỗ trợ.
4. Collector hoặc backend nhận telemetry, xử lý tiếp và lưu trữ để truy vấn, hiển thị hoặc cảnh báo.

```mermaid
flowchart LR
    A[Instrumentation trong ứng dụng] --> B[OpenTelemetry SDK]
    B --> C[Span / Log processors<br/>Metric reader]
    C --> D[SDK Exporter]
    D --> E[Collector receiver]
    E --> F[Collector processors]
    F --> G[Collector exporter]
    G --> H[Backend traces / metrics / logs]
```

Trong sơ đồ, có hai vị trí mang tên exporter. **SDK exporter** chạy trong tiến trình ứng dụng và gửi dữ liệu ra ngoài. **Collector exporter** chạy trong Collector và gửi dữ liệu đã nhận tới backend. Hai thành phần này có thể dùng cùng giao thức OTLP nhưng thuộc hai pipeline khác nhau, có cấu hình và trách nhiệm khác nhau.

Exporter không tạo span, không quyết định span nào được lấy mẫu và không truyền context giữa các dịch vụ. Instrumentation tạo telemetry; sampler quyết định việc ghi nhận trace theo chính sách; propagator truyền trace context qua request hoặc message; exporter vận chuyển telemetry đã được SDK chuẩn bị tới điểm nhận. Phân biệt các vai trò này giúp khoanh vùng lỗi đúng chỗ.

## 2. SDK tổ chức xuất dữ liệu theo từng tín hiệu

OpenTelemetry có các pipeline riêng cho traces, metrics và logs. Chúng cùng dùng Resource và có thể cùng xuất qua OTLP, nhưng cơ chế xử lý và thời điểm xuất khác nhau.

| Tín hiệu | Thành phần điều phối trong SDK | Vai trò của exporter |
|---|---|---|
| Traces | `SpanProcessor` trong `TracerProvider` | Nhận các span đã kết thúc và gửi chúng tới điểm nhận |
| Metrics | `MetricReader` trong `MeterProvider` | Đọc dữ liệu metric theo chu kỳ hoặc theo cơ chế reader rồi xuất dữ liệu |
| Logs | `LogRecordProcessor` trong `LoggerProvider` | Nhận log records và chuyển chúng tới điểm nhận |

Không phải mọi exporter đều dùng chung một lớp processor. Với traces, exporter thường được gắn với `SpanProcessor`. Với metrics, exporter được sử dụng thông qua một `MetricReader`, ví dụ `PeriodicMetricReader`. Với logs, exporter được gắn với `LogRecordProcessor`. Mỗi pipeline có vòng đời và cấu hình riêng.

### Traces: SpanExporter và SpanProcessor

Khi span kết thúc, `SpanProcessor` nhận thông báo về span đó. `SimpleSpanProcessor` chuyển từng span tới exporter ngay khi span kết thúc, phù hợp cho thử nghiệm hoặc môi trường phát triển có lưu lượng thấp. Trong ứng dụng chạy thực tế, `BatchSpanProcessor` thường được dùng để gom nhiều span thành batch và gửi bất đồng bộ.

Batch processing giảm số lần gửi mạng và tránh để luồng xử lý request phải chờ exporter hoàn tất mỗi span. Đổi lại, dữ liệu có thể nằm trong hàng đợi một khoảng thời gian trước khi được gửi. Vì vậy cần cấu hình giới hạn hàng đợi, kích thước batch, thời gian chờ và chính sách khi hàng đợi đầy.

### Metrics: MetricReader và MetricExporter

Metrics thường được tổng hợp trước khi xuất. `MetricReader` yêu cầu `MeterProvider` thu thập dữ liệu tại thời điểm đọc; `PeriodicMetricReader` thực hiện việc này theo chu kỳ rồi gọi exporter. Chu kỳ quá ngắn làm tăng số lần gửi và tải backend; chu kỳ quá dài làm dashboard cập nhật chậm hơn.

Exporter metrics cũng phải phù hợp với kiểu dữ liệu và temporality mà backend hỗ trợ. Một số pipeline xuất dữ liệu theo cumulative temporality, một số hệ thống hỗ trợ delta temporality. Cần giữ cấu hình nhất quán giữa SDK, Collector và backend để phép tính rate, sum hoặc histogram có ý nghĩa. Không nên giả định mọi exporter đều hỗ trợ mọi kiểu aggregation và temporality.

### Logs: LogRecordProcessor và LogRecordExporter

Logging instrumentation chuyển sự kiện log của ứng dụng thành log records trong OpenTelemetry. `LogRecordProcessor` tiếp nhận record và chuyển tới exporter. Tương tự traces, có thể dùng processor đơn giản hoặc processor gom batch. Khi liên kết logs với traces, log record có thể mang trace ID và span ID của context hiện tại; exporter phải giữ các trường này khi mã hóa và gửi dữ liệu.

## 3. OTLP là giao thức xuất telemetry phổ biến

OpenTelemetry Protocol (OTLP) là giao thức chuẩn để truyền traces, metrics và logs giữa SDK, Collector và các hệ thống tương thích. OTLP định nghĩa cấu trúc dữ liệu và cách truyền qua các transport được hỗ trợ. Khi cả ứng dụng và Collector dùng OTLP, ứng dụng không cần biết backend cuối cùng sử dụng công nghệ lưu trữ nào.

Hai lựa chọn transport thường gặp là:

- **OTLP/gRPC:** dùng gRPC để gửi telemetry, thường kết nối tới cổng `4317` theo cấu hình mặc định phổ biến của Collector.
- **OTLP/HTTP với Protobuf:** gửi dữ liệu Protobuf qua HTTP, thường dùng cổng `4318`; các đường dẫn tín hiệu phổ biến là `/v1/traces`, `/v1/metrics` và `/v1/logs`.

Các cổng và endpoint trên là giá trị mặc định thường gặp, không phải yêu cầu cố định. Cấu hình Collector, proxy, service mesh hoặc nền tảng triển khai có thể thay đổi chúng. SDK và receiver phải thống nhất transport, địa chỉ, TLS và xác thực.

OTLP giúp giữ cấu trúc telemetry và các thuộc tính như Resource, span attributes, events, metric data points, log body và trace context. Khi cần chuyển tới backend có giao thức riêng, Collector có thể nhận OTLP rồi dùng exporter phù hợp để gửi tiếp.

## 4. Cấu hình exporter trong ứng dụng Java/Spring Boot

Trong môi trường Spring Boot, nên ưu tiên cơ chế tích hợp OpenTelemetry đã được dự án lựa chọn, chẳng hạn Java Agent hoặc starter tương thích. Cơ chế này thường có thể cấu hình endpoint và protocol bằng biến môi trường, đồng thời tự động instrument các thư viện được hỗ trợ. Cần kiểm tra tài liệu đúng phiên bản agent hoặc starter đang dùng vì tên thuộc tính và mức hỗ trợ có thể thay đổi theo phiên bản.

Ví dụ cấu hình phổ biến khi ứng dụng gửi OTLP tới Collector:

```properties
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Nếu dùng OTLP/HTTP, hãy cấu hình protocol tương ứng và endpoint đúng với receiver HTTP. Khi dùng một endpoint chung cho HTTP, SDK thường xây dựng đường dẫn theo từng tín hiệu; nếu đặt endpoint riêng cho một tín hiệu, cần kiểm tra đường dẫn có khớp với receiver hay không. Không sao chép endpoint gRPC sang cấu hình HTTP mà không đổi transport và cổng.

Các biến môi trường chỉ có tác dụng khi cơ chế khởi tạo OpenTelemetry mà ứng dụng đang dùng đọc chúng. Nếu ứng dụng tự khởi tạo SDK bằng code, cần cấu hình exporter trực tiếp hoặc chủ động nạp cấu hình tương ứng. Tránh đồng thời để Java Agent và code ứng dụng khởi tạo hai SDK độc lập cho cùng một instrumentation vì có thể gây span trùng, dữ liệu xuất hai lần hoặc context không nhất quán.

### Ví dụ cấu hình BatchSpanProcessor với OTLP/gRPC

Khi tự cấu hình SDK, có thể tạo exporter rồi gắn vào processor. Ví dụ sau tập trung vào traces:

```java
OtlpGrpcSpanExporter spanExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build())
    .setResource(Resource.getDefault().merge(
        Resource.create(Attributes.of(
            AttributeKey.stringKey("service.name"), "order-service"))))
    .build();
```

Đoạn mã minh họa cách ghép exporter với processor. Trong ứng dụng hoàn chỉnh, cần quản lý `SdkTracerProvider` trong vòng đời ứng dụng, dùng cấu hình endpoint và TLS theo môi trường, đồng thời đóng provider khi ứng dụng dừng. Nếu đã dùng starter hoặc Java Agent quản lý SDK, không tạo thêm provider toàn cục chỉ để bổ sung exporter.

Metrics và logs cần exporter cùng reader/processor riêng. Không thể dùng `SpanExporter` để xuất metric hoặc log record. Khi bật nhiều tín hiệu, cần xác nhận cả ba pipeline đã được cấu hình và có điểm nhận tương ứng.

## 5. Collector làm điểm nhận và định tuyến telemetry

OpenTelemetry Collector thường được đặt giữa các ứng dụng và backend. Ứng dụng gửi OTLP đến receiver của Collector; Collector tiếp nhận từng tín hiệu, áp dụng processor rồi chuyển tới exporter của chính Collector.

Một cấu hình minh họa tối giản có thể nhận cả ba tín hiệu qua OTLP/gRPC và OTLP/HTTP, batch dữ liệu rồi xuất tiếp qua OTLP tới một backend tương thích:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: observability-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

Đây là cấu hình minh họa cho môi trường thử nghiệm. Địa chỉ backend phải được thay bằng địa chỉ thật; `insecure: true` tắt xác minh TLS và chỉ phù hợp trong mạng thử nghiệm được kiểm soát. Khi triển khai thực tế, cần cấu hình TLS, chứng thư và xác thực theo yêu cầu của backend. Một Collector cũng cần các processor và giới hạn tài nguyên phù hợp với tải thực tế; cấu hình tối giản trên chưa phải cấu hình vận hành hoàn chỉnh.

Collector có thể định tuyến từng tín hiệu tới các backend khác nhau. Ví dụ traces đi tới hệ thống tracing, metrics đi tới hệ thống time-series và logs đi tới nền tảng log. Điều quan trọng là giữ Resource attributes và trường tương quan cần thiết để người vận hành vẫn tìm được trace từ log, hoặc từ exemplar của metric.

## 6. Các thuộc tính cần giữ khi xuất

Exporter không chỉ gửi payload; nó còn ảnh hưởng đến việc các thuộc tính quan sát có đến được backend hay không. Khi kiểm tra dữ liệu sau xuất, cần chú ý:

- **Resource attributes:** như `service.name`, `service.version` và `deployment.environment.name` giúp xác định dịch vụ, phiên bản và môi trường phát telemetry.
- **Span context:** `trace_id`, `span_id`, quan hệ cha-con, trạng thái và trace flags giúp ghép các span trong cùng một trace.
- **Span attributes và events:** mô tả thao tác, lỗi hoặc sự kiện trong quá trình xử lý; nên tuân theo semantic conventions tương ứng.
- **Metric attributes và temporality:** quyết định cách nhóm, tổng hợp và diễn giải số liệu; cần tránh thuộc tính có cardinality không kiểm soát.
- **Log body và attributes:** giữ nội dung sự kiện, severity, timestamp và các trường tương quan như trace ID/span ID khi có.
- **Exemplars:** nếu pipeline metrics hỗ trợ, giữ thông tin tham chiếu trace để có thể đi từ phép đo tới ví dụ request cụ thể.

Không phải backend nào cũng hỗ trợ mọi trường hoặc tính năng. Một exporter có thể gửi dữ liệu thành công nhưng backend vẫn bỏ qua một số thuộc tính hoặc không hiển thị exemplar. Do đó, kiểm tra thành công ở phía SDK chưa đủ để kết luận dữ liệu đã sử dụng được ở giao diện truy vấn.

## 7. Hiệu năng, độ tin cậy và vòng đời exporter

Xuất telemetry là hoạt động I/O bên ngoài luồng nghiệp vụ. Nếu cấu hình không phù hợp, exporter có thể làm tăng độ trễ, sử dụng nhiều bộ nhớ hoặc làm mất dữ liệu khi ứng dụng dừng đột ngột.

### Batch, queue và backpressure

Batch processor gom nhiều bản ghi rồi gửi theo lô, giảm overhead mạng và số request tới Collector. Hàng đợi có giới hạn để tránh tăng bộ nhớ vô hạn khi Collector hoặc backend chậm. Khi hàng đợi đầy, dữ liệu mới có thể bị loại bỏ. Cần theo dõi số span/log bị dropped, số lần export thất bại và độ trễ export để phát hiện tình trạng này.

Kích thước batch quá nhỏ làm tăng số lần gửi; batch quá lớn làm tăng bộ nhớ và có thể vượt giới hạn payload của điểm nhận. Hàng đợi quá nhỏ dễ mất dữ liệu khi backend tạm thời chậm; hàng đợi quá lớn có thể tiêu thụ nhiều heap mà vẫn không xử lý được tình trạng backend ngừng hoạt động. Nên điều chỉnh dựa trên lưu lượng, giới hạn tài nguyên và năng lực tiếp nhận thực tế.

### Timeout và retry

Exporter cần timeout để một lần gửi không chờ vô hạn. Retry có thể giúp vượt qua lỗi mạng tạm thời, nhưng phải có giới hạn và backoff phù hợp. Nếu retry kéo dài trong lúc backend mất kết nối, hàng đợi có thể đầy. Không nên coi retry là bảo đảm giao nhận tuyệt đối: dữ liệu vẫn có thể mất khi vượt quá giới hạn hàng đợi, hết thời gian chờ hoặc tiến trình bị dừng.

Khi Collector có thể tiếp nhận nhanh hơn backend cuối cùng, nó tạo một lớp đệm và tách ứng dụng khỏi một số biến động của backend. Tuy vậy, Collector cũng có giới hạn bộ nhớ, hàng đợi và khả năng xuất. Cần quan sát cả phía ứng dụng lẫn Collector để xác định nơi dữ liệu bị chậm hoặc rơi rụng.

### Shutdown và flush

Khi ứng dụng dừng, các processor cần cơ hội flush dữ liệu còn trong hàng đợi. Với SDK tự cấu hình, gọi `forceFlush()` khi cần chủ động đẩy dữ liệu đang chờ và gọi `close()` hoặc đóng provider theo vòng đời ứng dụng để giải phóng tài nguyên. Cần dành đủ thời gian shutdown trong Spring Boot hoặc môi trường container để quá trình flush hoàn tất trước khi tiến trình bị kết thúc.

Nếu ứng dụng bị kill ngay lập tức, mất điện hoặc hết thời gian termination grace period, batch chưa gửi có thể bị mất. Vì vậy, thời gian shutdown, chu kỳ metric và batch timeout cần được cân nhắc cùng chính sách dừng của nền tảng triển khai.

### Bảo mật đường xuất

Telemetry có thể chứa thông tin nội bộ về dịch vụ, endpoint, lỗi và dữ liệu nghiệp vụ. Khi gửi qua mạng, cần dùng TLS và cơ chế xác thực mà Collector hoặc backend yêu cầu. Quản lý credential qua secret store hoặc cơ chế cấu hình an toàn; tránh ghi token vào source code, log hoặc baggage. Chỉ mở receiver trên các mạng cần thiết và giới hạn quyền gửi dữ liệu theo workload.

Không đưa dữ liệu nhạy cảm vào span attributes, log attributes hoặc metric labels chỉ vì exporter có thể gửi chúng. Hãy áp dụng chính sách lọc và che dữ liệu ở nơi phù hợp, đồng thời kiểm tra processor của Collector không vô tình loại bỏ các trường cần cho chẩn đoán.

## 8. Phân biệt lỗi exporter với lỗi instrumentation và propagation

Một trace không xuất hiện trong backend có thể do nhiều nguyên nhân. Việc xác định đúng tầng sẽ tránh thay đổi cấu hình không cần thiết.

| Hiện tượng | Tầng cần kiểm tra trước | Hướng kiểm tra |
|---|---|---|
| Ứng dụng không tạo span | Instrumentation hoặc sampler | Xác nhận thư viện được instrument, span được kết thúc và sampling policy cho phép ghi nhận |
| Span có trong ứng dụng nhưng không tới Collector | SDK exporter hoặc mạng | Kiểm tra endpoint, protocol, TLS, timeout, retry và lỗi export |
| Collector nhận được nhưng không tới backend | Collector processor/exporter | Kiểm tra pipeline, exporter endpoint, xác thực và trạng thái gửi |
| Trace bị chia thành nhiều phần | Propagation | Kiểm tra inject/extract context ở HTTP client, server hoặc message headers |
| Log không liên kết với trace | Logging instrumentation hoặc context | Kiểm tra log record có trace ID/span ID và context có hiệu lực tại thời điểm ghi log |
| Metric không có liên kết tới trace | Metric reader/exporter/backend | Kiểm tra exemplar được tạo, giữ qua pipeline và backend có hỗ trợ hay không |

Một quy trình chẩn đoán thực tế:

1. Tạo một request thử nghiệm có thể nhận diện và xác nhận ứng dụng tạo span.
2. Kiểm tra log lỗi export của SDK, endpoint và protocol mà ứng dụng đang sử dụng.
3. Kiểm tra Collector có nhận telemetry ở receiver và pipeline đúng tín hiệu có chạy hay không.
4. Kiểm tra exporter của Collector có gửi thành công tới backend, bao gồm TLS và xác thực.
5. Tìm dữ liệu bằng `service.name`, khoảng thời gian và trace ID; xác nhận backend giữ các trường tương quan cần thiết.
6. Nếu trace bị đứt giữa dịch vụ, kiểm tra propagation riêng biệt thay vì chỉ thay exporter.

Khi ứng dụng gửi OTLP tới Collector, có thể quan sát lỗi ở cả hai đầu: log hoặc metric nội bộ của ứng dụng về export failure, và telemetry/log vận hành của Collector về receiver, processor, exporter hoặc hàng đợi. Nếu Collector không nhận được dữ liệu, hãy xử lý phía ứng dụng và kết nối trước. Nếu Collector đã nhận nhưng backend không có dữ liệu, tập trung vào pipeline xuất của Collector.

## 9. Chọn chiến lược xuất phù hợp

Xuất trực tiếp từ ứng dụng tới backend có thể đơn giản trong thử nghiệm nhỏ, nhưng mỗi dịch vụ phải giữ cấu hình backend, credential và chính sách retry riêng. Khi số lượng dịch vụ tăng, thay đổi backend hoặc điều chỉnh định tuyến sẽ đòi hỏi cập nhật nhiều ứng dụng.

Gửi OTLP từ ứng dụng tới Collector thường phù hợp hơn cho hệ thống nhiều dịch vụ. Ứng dụng chỉ cần biết endpoint Collector và giao thức thống nhất; Collector đảm nhận xử lý, lọc, định tuyến và xuất tới backend. Mô hình này cũng giúp tập trung quản lý credential backend và giảm sự phụ thuộc trực tiếp của ứng dụng vào công nghệ lưu trữ.

Khi chọn cấu hình, hãy dựa trên các yếu tố: số lượng dịch vụ, lưu lượng telemetry, yêu cầu bảo mật, năng lực vận hành Collector, độ trễ chấp nhận được và yêu cầu giữ dữ liệu. Dù chọn xuất trực tiếp hay qua Collector, cần có Resource nhất quán, endpoint đúng, protocol tương thích, timeout hợp lý và cơ chế shutdown có flush.

Exporter hoàn thành vai trò khi dữ liệu từ SDK được chuyển tới đúng điểm nhận với cấu trúc và thuộc tính cần thiết. Khi kết hợp exporter với Collector, instrumentation, propagation và semantic conventions nhất quán, đội vận hành có thể theo dõi đường đi của request xuyên dịch vụ, chuyển từ trace sang log liên quan và dùng metrics để nhận biết xu hướng bất thường.
