# SpanExporter, MetricExporter và LogRecordExporter

OpenTelemetry SDK tách việc tạo telemetry khỏi việc gửi telemetry. Instrumentation tạo span, metric measurement hoặc log record; SDK processor và reader thu thập, tổng hợp hoặc chuẩn bị dữ liệu; exporter chuyển dữ liệu đó sang định dạng và transport của hệ thống nhận. Trong Java, ba giao diện exporter chính tương ứng với ba tín hiệu là `SpanExporter`, `MetricExporter` và `LogRecordExporter`.

Với ứng dụng Java/Spring Boot, exporter thường được cấu hình để gửi OTLP tới OpenTelemetry Collector. Mỗi tín hiệu có vòng đời và cơ chế thu thập riêng: span được chuyển tới exporter thông qua `SpanProcessor`, metrics được thu thập bởi `MetricReader`, còn log records được chuyển qua `LogRecordProcessor`. Hiểu đúng các lớp này giúp tránh nhầm exporter với processor, tránh gửi dữ liệu hai lần và bảo đảm telemetry được flush trước khi ứng dụng dừng.

## 1. Exporter nằm ở đâu trong pipeline?

Exporter chịu trách nhiệm đưa dữ liệu đã được SDK chuẩn bị ra khỏi tiến trình. Nó không quyết định ứng dụng cần instrument thao tác nào, không tạo span nghiệp vụ và cũng không thay thế bước aggregation.

```mermaid
flowchart TD
    A[Application instrumentation] --> B[OpenTelemetry API]
    B --> C1[Span]
    B --> C2[Metric measurements]
    B --> C3[Log records]
    C1 --> D[SpanProcessor]
    C2 --> E[MetricReader and aggregation]
    C3 --> F[LogRecordProcessor]
    D --> G[SpanExporter]
    E --> H[MetricExporter]
    F --> I[LogRecordExporter]
    G --> J[OTLP transport]
    H --> J
    I --> J
    J --> K[OpenTelemetry Collector]
```

Ba giao diện exporter có trách nhiệm tương ứng:

| Giao diện | Dữ liệu đầu vào | Thành phần kết nối trong SDK | Vai trò |
|---|---|---|---|
| `SpanExporter` | `SpanData` | `SpanProcessor` | Gửi span đã kết thúc |
| `MetricExporter` | `MetricData` | `MetricReader` | Gửi metric data point đã được tổng hợp |
| `LogRecordExporter` | `LogRecordData` | `LogRecordProcessor` | Gửi log record đã được chuẩn bị |

Ứng dụng thường không gọi trực tiếp `export()` trong code nghiệp vụ. Thay vào đó, exporter được nối vào processor hoặc reader; SDK quản lý thời điểm gọi export, batch, flush và shutdown.

## 2. SpanExporter

`SpanExporter` là giao diện SDK xuất các span đã kết thúc. Dữ liệu truyền cho exporter là `SpanData`, chứa thông tin đã được ghi nhận như trace ID, span ID, parent span ID, tên span, kind, timestamps, attributes, events, links, status và Resource/instrumentation scope liên quan.

Trong Java SDK, exporter thường được gắn vào `SpanProcessor`. Processor nhận span khi span kết thúc và quyết định cách chuyển span tới exporter. Hai processor phổ biến:

- `BatchSpanProcessor`: xếp span vào hàng đợi và gửi theo batch hoặc theo chu kỳ. Đây thường là lựa chọn phù hợp cho production.
- `SimpleSpanProcessor`: chuyển từng span kết thúc trực tiếp tới exporter. Cách này hữu ích cho thử nghiệm hoặc chẩn đoán đơn giản; không nên mặc định dùng cho tải production vì có thể làm tăng chi phí trên đường xử lý request.

Ví dụ tạo OTLP gRPC span exporter và batch processor:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build())
    .build();
```

Exporter mã hóa và gửi các span tới OTLP receiver của Collector. `BatchSpanProcessor` quản lý queue và batch; exporter quản lý việc chuyển dữ liệu sang OTLP và thực hiện request tới endpoint.

### Khi nào exporter nhận được span?

Span thường chỉ được export sau khi `Span.end()` được gọi. Tạo span nhưng không kết thúc đúng cách sẽ khiến dữ liệu không được processor chuyển đi. Nếu sampler loại span ngay từ đầu, span có thể không được ghi nhận để export. Vì vậy, không có span ở backend có thể do instrumentation, sampling, lifecycle hoặc export; không phải lúc nào cũng do endpoint exporter.

## 3. MetricExporter

`MetricExporter` xuất các `MetricData` đã được SDK tổng hợp. Khác với span, metric thường được thu thập theo chu kỳ hoặc theo yêu cầu của `MetricReader`. Reader gọi aggregation và chuyển dữ liệu đã thu thập cho exporter.

Trong Java SDK, `PeriodicMetricReader` là cách phổ biến để xuất metrics theo chu kỳ. Reader gọi exporter với dữ liệu đã được tổng hợp theo instrument và View:

```java
OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(30, TimeUnit.SECONDS)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(metricReader)
    .build();
```

Trong ví dụ, chu kỳ 30 giây là cấu hình reader. Nó không có nghĩa mỗi lần `counter.add(1)` sẽ gửi một request riêng. Các measurement được aggregation trước; khi reader thu thập, exporter nhận metric data đã tổng hợp.

### MetricExporter và temporality

Metric exporter/reader tham gia vào lựa chọn aggregation temporality mà pipeline sử dụng. Với Sum, dữ liệu có thể được biểu diễn theo cumulative hoặc delta temporality. Cần bảo đảm backend và các bước chuyển đổi hiểu đúng dạng dữ liệu được xuất.

| Dạng | Ý nghĩa |
|---|---|
| Cumulative | Điểm dữ liệu thể hiện tổng từ start time của chuỗi tới thời điểm hiện tại |
| Delta | Điểm dữ liệu thể hiện phần thay đổi trong một khoảng thời gian |

Không cộng các điểm cumulative qua các lần collection như thể chúng là delta. Nếu backend mong đợi cumulative nhưng nhận delta, cần kiểm tra reader/exporter hoặc bước chuyển đổi ở Collector. Cũng không tự đổi `Counter` thành `Gauge` chỉ để phù hợp với query.

### Histogram và aggregation

Metric exporter nhận kết quả aggregation, không nhận từng lần `histogram.record()` như một record riêng. Với explicit histogram, dữ liệu có thể gồm count, sum, boundaries và bucket counts; với exponential histogram, dữ liệu gồm scale, zero region và các bucket dương/âm. Hãy xác minh exporter, Collector và backend hỗ trợ đúng kiểu histogram đang dùng.

## 4. LogRecordExporter

`LogRecordExporter` xuất các log record đã được SDK chuẩn bị. Log record của OpenTelemetry có thể chứa timestamp, observed timestamp, severity, body, attributes, Resource và trace context nếu log được ghi trong ngữ cảnh span.

Log record được chuyển tới exporter thông qua `LogRecordProcessor`. Processor có thể xử lý từng record hoặc gom batch trước khi xuất. Với production, batch processor thường giúp giảm số lần gửi và tránh đưa network I/O vào đường ghi log của ứng dụng.

```java
OtlpGrpcLogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(10, TimeUnit.SECONDS)
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build())
    .build();
```

Ví dụ tập trung vào SDK log pipeline. Để ứng dụng phát log qua OpenTelemetry Logs API, cần cấu hình logging instrumentation/bridge phù hợp hoặc gọi Logs API trực tiếp. Chỉ tạo `LogRecordExporter` không tự động thu mọi dòng Logback, Log4j hay `System.out`.

### Correlation và export là hai việc khác nhau

Log có `trace_id` và `span_id` chưa chắc đã được xuất bằng `LogRecordExporter`. Java Agent hoặc logging bridge có thể đưa trace context vào MDC để log file/stdout có correlation fields. Muốn log record đi qua OpenTelemetry Logs pipeline, cần appender/bridge hoặc instrumentation có khả năng chuyển log event thành OTel log record.

Nếu ứng dụng vừa export log trực tiếp qua OTLP appender vừa để Collector thu cùng log từ stdout/file, backend có thể nhận bản ghi trùng. Hãy chọn một đường export cho mỗi nguồn log hoặc thiết kế fan-out có chủ đích.

## 5. OTLP gRPC và OTLP HTTP Protobuf

Các exporter OTLP của Java SDK thường có hai lựa chọn transport: gRPC và HTTP Protobuf. Cả hai đều gửi OTLP nhưng dùng endpoint và cấu hình mạng khác nhau.

| Tín hiệu | gRPC exporter | HTTP Protobuf exporter |
|---|---|---|
| Traces | `OtlpGrpcSpanExporter` | `OtlpHttpSpanExporter` |
| Metrics | `OtlpGrpcMetricExporter` | `OtlpHttpMetricExporter` |
| Logs | `OtlpGrpcLogRecordExporter` | `OtlpHttpLogRecordExporter` |
| Collector port thường dùng | `4317` | `4318` |
| Endpoint | Base endpoint gRPC | Base URL hoặc endpoint riêng theo tín hiệu |

Ví dụ HTTP Protobuf cho traces:

```java
OtlpHttpSpanExporter spanExporter = OtlpHttpSpanExporter.builder()
    .setEndpoint("http://otel-collector:4318/v1/traces")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();
```

Với builder HTTP được cấu hình trực tiếp, endpoint theo tín hiệu thường gồm path `/v1/traces`, `/v1/metrics` hoặc `/v1/logs`. Khi dùng cấu hình endpoint chung qua auto-configuration, exporter có thể tự thêm signal path. Không nối path hai lần.

Ví dụ endpoint gRPC:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();
```

Không dùng HTTP path `/v1/traces` cho endpoint gRPC. Collector cần bật receiver đúng protocol và cổng. Trong Docker/Kubernetes, hostname phải là địa chỉ Collector mà ứng dụng truy cập được; `localhost` thường chỉ trỏ về container hoặc pod hiện tại.

## 6. Cấu hình exporter bằng Java builders

Khi tự cấu hình SDK, có thể tạo exporter tường minh trong code. Ví dụ tạo cả ba OTLP gRPC exporter:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();

OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();

OtlpGrpcLogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(10, TimeUnit.SECONDS)
        .build();
```

Sau đó nối từng exporter vào thành phần đúng loại:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(
        PeriodicMetricReader.builder(metricExporter).build())
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build())
    .build();
```

Mỗi exporter chỉ nối vào pipeline tương ứng. Không dùng `SpanExporter` cho metric hoặc log; các kiểu dữ liệu và lifecycle của ba tín hiệu khác nhau.

## 7. Cấu hình bằng OpenTelemetry environment variables

Khi Java Agent hoặc Spring Boot starter/autoconfiguration sở hữu SDK, có thể cấu hình OTLP exporter qua environment variables thay vì tự tạo exporter builder trong code:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Hoặc HTTP Protobuf:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Có thể đặt endpoint riêng theo tín hiệu:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

Endpoint riêng cho HTTP Protobuf cần có signal path. Với gRPC, endpoint riêng vẫn là endpoint gRPC, không phải URL có `/v1/...`. Hãy kiểm tra tài liệu cấu hình của đúng phiên bản agent/starter vì khả năng bật từng tín hiệu và default exporter có thể khác nhau.

Điểm quan trọng: environment variables chỉ tự cấu hình exporter nếu SDK được khởi tạo qua cơ chế autoconfigure có đọc các thuộc tính đó. Nếu ứng dụng tự gọi `OtlpGrpcSpanExporter.builder()` và tự tạo provider, hãy truyền endpoint, headers, timeout và TLS vào builder theo cấu hình của ứng dụng; không giả định builder tự đọc mọi `OTEL_EXPORTER_OTLP_*`.

## 8. Headers, TLS và xác thực

Collector hoặc gateway có thể yêu cầu API key hay bearer token. OTLP exporter hỗ trợ cấu hình headers theo builder hoặc autoconfiguration. Ví dụ minh họa với builder:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("https://otel-gateway.example.internal:4317")
    .addHeader("Authorization", "Bearer " + token)
    .setTimeout(10, TimeUnit.SECONDS)
    .build();
```

Token phải lấy từ secret store hoặc cơ chế cấp phát bí mật của nền tảng. Không hard-code token trong source, Dockerfile hoặc log. Khi dùng HTTP, header xác thực được gửi theo HTTP request; với gRPC, header được truyền dưới dạng metadata.

Trong production, dùng TLS khi telemetry đi qua mạng không tin cậy. Với CA riêng hoặc mutual TLS, cấu hình trust material và client certificate theo khả năng exporter/version đang dùng. Không tắt xác minh chứng thư chỉ để vượt qua lỗi handshake; cần sửa CA chain, hostname hoặc certificate.

## 9. Batch processor, metric reader và cấu hình queue

Exporter không tự quyết định toàn bộ lịch gửi. Thành phần kết nối phía SDK quyết định cách dữ liệu được gom và khi nào exporter được gọi.

| Tín hiệu | Thành phần điều phối | Hành vi |
|---|---|---|
| Traces | `BatchSpanProcessor` | Gom span vào queue và export theo batch/chu kỳ |
| Metrics | `PeriodicMetricReader` | Thu thập aggregation theo interval rồi export |
| Logs | `BatchLogRecordProcessor` | Gom log records vào queue và export theo batch/chu kỳ |

Các batch processor thường có cấu hình về queue size, batch size, schedule delay và export timeout. Cần cân bằng giữa độ trễ xuất, bộ nhớ và khả năng chịu tải. Queue quá nhỏ có thể làm drop telemetry khi backend chậm; queue quá lớn có thể giữ nhiều dữ liệu trong heap và tăng áp lực bộ nhớ.

Ví dụ cấu hình span batch:

```java
BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(spanExporter)
    .setScheduleDelay(5, TimeUnit.SECONDS)
    .setMaxQueueSize(2048)
    .setMaxExportBatchSize(512)
    .setExporterTimeout(10, TimeUnit.SECONDS)
    .build();
```

Các giá trị chỉ là ví dụ ban đầu. Hãy kiểm tra tên API của phiên bản SDK đang dùng, đo lượng span/giây, kích thước span, thời gian phản hồi của Collector và tỷ lệ dropped telemetry trước khi điều chỉnh production.

Không dùng batch processor để che một endpoint không thể truy cập. Queue chỉ hấp thụ gián đoạn ngắn; khi Collector ngừng lâu hoặc exporter liên tục lỗi, queue sẽ đầy và telemetry có thể bị mất.

## 10. Retry, timeout và backpressure

Exporter OTLP thực hiện gửi dữ liệu qua mạng nên có thể gặp lỗi DNS, connection refused, timeout, HTTP/gRPC status lỗi, lỗi xác thực hoặc giới hạn payload. Cần phân biệt lỗi tạm thời với lỗi cấu hình:

- Lỗi kết nối tạm thời có thể được xử lý bằng retry theo chính sách exporter/transport và retry semantics của OTLP.
- Lỗi endpoint, protocol, TLS hoặc credentials cần sửa cấu hình; retry liên tục không giải quyết nguyên nhân.
- Collector/backend quá tải có thể làm thời gian export tăng và queue của processor đầy.
- Batch quá lớn có thể vượt giới hạn payload hoặc giới hạn ingest của receiver.
- Khi queue đầy, SDK có thể drop dữ liệu thay vì chặn vô hạn thread ứng dụng.

Theo dõi exporter/processor logs, số span hoặc log record bị drop, số lần export thất bại, thời gian export và tình trạng Collector. Không giả định mọi lỗi export đều được retry vô hạn hoặc dữ liệu được giữ bền vững trong queue bộ nhớ.

## 11. Force flush và shutdown

Ứng dụng có thể dừng khi batch processor vẫn còn dữ liệu trong queue. Khi shutdown, cần cho các provider cơ hội flush và đóng pipeline một cách có kiểm soát.

Ví dụ với SDK do ứng dụng sở hữu:

```java
tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
meterProvider.forceFlush().join(10, TimeUnit.SECONDS);
loggerProvider.forceFlush().join(10, TimeUnit.SECONDS);

tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
meterProvider.shutdown().join(10, TimeUnit.SECONDS);
loggerProvider.shutdown().join(10, TimeUnit.SECONDS);
```

Đoạn mã minh họa flush trước rồi shutdown từng provider. Trong ứng dụng Spring Boot, nên gắn lifecycle vào bean/container shutdown hoặc một thành phần quản lý duy nhất; không gọi shutdown từ mỗi service. Nếu agent hoặc starter sở hữu SDK, để cơ chế đó quản lý lifecycle và không tự đóng provider mà ứng dụng không sở hữu.

Khi provider shutdown, processor hoặc reader quản lý exporter đã gắn với nó và thực hiện đóng exporter theo lifecycle SDK. Không tự gọi `shutdown()` exporter ở nhiều nơi hoặc đóng exporter trước khi provider hoàn tất flush; điều đó có thể làm mất dữ liệu đang chờ hoặc khiến lần export cuối thất bại.

`forceFlush()` không bảo đảm backend đã lưu bền vững dữ liệu; nó yêu cầu pipeline hoàn tất việc export trong giới hạn timeout. Nếu Collector hoặc backend không sẵn sàng, flush có thể thất bại hoặc timeout. Ghi nhận kết quả và chọn timeout shutdown phù hợp với nền tảng.

## 12. Một SDK pipeline cho ba tín hiệu

Khi tự cấu hình SDK, có thể tạo các provider dùng chung Resource rồi đưa vào một `OpenTelemetrySdk`:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "order-service")));

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(
        PeriodicMetricReader.builder(metricExporter).build())
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build())
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .build();
```

Ví dụ cho thấy ba provider có chung Resource identity nhưng vẫn dùng exporter và processor/reader riêng. Ứng dụng cần quản lý các provider đã tạo và đóng chúng theo lifecycle. Nếu dùng Java Agent hoặc Spring Boot starter, không sao chép đoạn khởi tạo này để tạo một SDK thứ hai; hãy cấu hình exporter bằng cơ chế mà SDK owner đang sử dụng.

## 13. Collector nhận ba tín hiệu qua OTLP

Collector cần bật OTLP receiver và các pipeline tương ứng. Ví dụ cấu hình tối giản cho ba tín hiệu:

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

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Đây là pipeline kiểm tra để xác nhận Collector nhận dữ liệu; debug exporter không phải backend lưu trữ production. Khi triển khai thật, thay exporter bằng thành phần phù hợp và cấu hình TLS/authentication cho receiver/exporter theo topology.

Không phải mọi bản phân phối Collector đều có cùng component. Xác nhận receiver, processor và exporter có mặt trong distribution đang chạy. Nếu Collector nhận traces nhưng không nhận metrics/logs, kiểm tra pipeline của tín hiệu đó thay vì chỉ kiểm tra receiver chung.

## 14. Kiểm tra exporter hoạt động

Một quy trình kiểm tra theo từng tín hiệu:

1. Xác nhận provider/SDK đang hoạt động và không bị tạo hai lần.
2. Tạo một span thử nghiệm, kết thúc span và xác nhận `SpanProcessor` chuyển nó tới exporter.
3. Ghi một Counter và một Histogram, đợi reader collection rồi kiểm tra metric data point.
4. Phát một log record qua OpenTelemetry Logs API hoặc logging bridge đã cấu hình.
5. Kiểm tra endpoint, protocol, cổng và path OTLP.
6. Kiểm tra Collector logs hoặc debug exporter cho từng pipeline.
7. Xác nhận Resource, instrumentation scope, unit, timestamps, attributes và trace context.
8. Tạm ngắt Collector trong môi trường thử nghiệm để quan sát retry, queue và drop behavior.
9. Gọi `forceFlush()` rồi shutdown trong test để kiểm tra dữ liệu cuối được gửi.
10. Khởi động lại ứng dụng và xác nhận lifecycle không tạo exporter/provider trùng.

Khi test metrics, nhớ reader hoạt động theo chu kỳ. Cần chờ collection hoặc gọi collection/flush theo khả năng API test thay vì kỳ vọng dữ liệu xuất ngay sau `counter.add(1)`. Với span, xác nhận span đã end; với log, xác nhận bridge/appender thực sự tạo OTel log record.

## 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span không được export | Span chưa end, sampler drop hoặc processor không gắn exporter | Kiểm tra span lifecycle, sampler và `SpanProcessor` |
| Metric chỉ xuất theo chu kỳ | `PeriodicMetricReader` chưa tới interval | Kiểm tra interval hoặc kích hoạt collection trong test |
| Log correlation có nhưng backend không có log | MDC được thêm nhưng chưa có LogRecordProcessor/appender export | Kiểm tra logging bridge và log pipeline |
| Collector trả 404 | HTTP path sai hoặc bị nối lặp | Kiểm tra endpoint chung và endpoint riêng theo tín hiệu |
| gRPC không kết nối | Sai cổng, receiver chưa bật hoặc HTTP/2 bị proxy chặn | Kiểm tra endpoint 4317, receiver và network |
| Export timeout | Collector/backend chậm hoặc batch/payload quá lớn | Đo export latency, giảm batch hoặc tăng capacity có kiểm soát |
| Queue đầy và mất span/log | Exporter không theo kịp tốc độ tạo telemetry | Điều chỉnh queue/batch, giảm telemetry không cần thiết hoặc tăng năng lực nhận |
| Metric rate sai | Delta/cumulative temporality bị diễn giải sai | Kiểm tra reader/exporter và conversion ở Collector/backend |
| Logs/traces/metrics có Resource khác nhau | Provider dùng Resource cấu hình khác nhau | Dùng chung Resource hoặc đồng bộ detector/configuration |
| Dữ liệu bị nhân đôi | Hai SDK/exporter hoặc hai đường thu cùng dữ liệu | Xác định SDK owner và export path cho từng tín hiệu |
| Shutdown mất dữ liệu cuối | Không flush hoặc timeout quá ngắn | Flush provider và dành shutdown grace period phù hợp |

## 16. Chọn exporter theo tín hiệu và môi trường

| Nhu cầu | Cách triển khai thường phù hợp |
|---|---|
| Traces từ ứng dụng Java | `SpanExporter` OTLP gắn với `BatchSpanProcessor` |
| Metrics định kỳ | `MetricExporter` OTLP gắn với `PeriodicMetricReader` |
| Logs qua OpenTelemetry Logs pipeline | `LogRecordExporter` OTLP gắn với `BatchLogRecordProcessor` |
| Thử nghiệm tại chỗ | Console/debug exporter hoặc Collector debug exporter theo mục tiêu test |
| Production | OTLP exporter, batch/periodic collection, TLS/authentication, timeout và lifecycle rõ ràng |

Không nên chọn một exporter chỉ vì nó có cùng giao thức. Mỗi tín hiệu có data model và pipeline riêng. Một Collector có thể nhận cả ba qua OTLP, nhưng ứng dụng vẫn cần provider/processor/reader phù hợp cho từng tín hiệu.

## 17. Checklist trước production

- [ ] Mỗi tín hiệu có đúng exporter interface và pipeline tương ứng.
- [ ] SpanExporter được gắn với SpanProcessor.
- [ ] MetricExporter được gắn với MetricReader và aggregation đúng.
- [ ] LogRecordExporter được gắn với LogRecordProcessor và log bridge/appender phù hợp.
- [ ] OTLP protocol, endpoint, port và HTTP signal path khớp receiver.
- [ ] Resource và instrumentation scope nhất quán giữa ba tín hiệu.
- [ ] TLS, headers và secret được quản lý an toàn.
- [ ] Batch queue, export timeout và metric collection interval phù hợp tải.
- [ ] Có theo dõi export failure, dropped data và queue pressure.
- [ ] `forceFlush()` và shutdown do đúng SDK owner quản lý.
- [ ] Không có exporter hoặc SDK thứ hai gửi trùng dữ liệu.
- [ ] Đã kiểm thử Collector receiver, processors, exporter và backend cuối.

## 18. Nguyên tắc thiết kế

`SpanExporter`, `MetricExporter` và `LogRecordExporter` là ba giao diện xuất dữ liệu riêng cho traces, metrics và logs. Span exporter nhận span data qua SpanProcessor; metric exporter nhận aggregation qua MetricReader; log exporter nhận log records qua LogRecordProcessor. OTLP cung cấp transport chung, nhưng không làm ba pipeline trở thành một loại dữ liệu duy nhất.

Với Java/Spring Boot, dùng batch span/log processors và periodic metric reader cho pipeline phù hợp, cấu hình OTLP gRPC hoặc HTTP Protobuf theo endpoint của Collector, bảo vệ headers/TLS và quản lý flush/shutdown theo SDK owner. Kiểm tra dữ liệu tại Collector và backend cho từng tín hiệu để phát hiện lỗi protocol, temporality, log bridge, queue hoặc export duplication. Khi trách nhiệm của exporter và processor/reader được phân định rõ, ứng dụng có thể gửi traces, metrics và logs có ngữ cảnh thống nhất mà vẫn kiểm soát được tải và vòng đời telemetry.
