# SDK: triển khai ghi nhận, xử lý và xuất dữ liệu

OpenTelemetry SDK là phần triển khai chạy bên trong tiến trình ứng dụng. SDK tiếp nhận dữ liệu do mã ứng dụng và các thư viện instrumentation tạo ra, bổ sung thông tin về dịch vụ, áp dụng chính sách xử lý rồi chuyển dữ liệu đến nơi nhận telemetry. Với ứng dụng Java/Spring Boot, cấu hình SDK đúng cách giúp traces, metrics và logs có cùng ngữ cảnh, đồng thời kiểm soát được chi phí thu thập và xuất dữ liệu.

Bài này tập trung vào vòng đời dữ liệu trong SDK: khởi tạo provider, tạo telemetry, xử lý bằng processor hoặc reader, cấu hình sampling và exporter, rồi quản lý việc đóng ứng dụng. Các ví dụ dùng OTLP để gửi dữ liệu đến OpenTelemetry Collector.

## 1. SDK nằm ở đâu trong kiến trúc OpenTelemetry?

OpenTelemetry tách giao diện tạo telemetry khỏi phần triển khai thu thập và xuất dữ liệu:

- **API** cung cấp các giao diện như `Tracer`, `Meter`, `Logger` và `Context`. Mã ứng dụng hoặc thư viện instrumentation gọi API để tạo spans, đo metrics và ghi log.
- **SDK** hiện thực các giao diện đó. SDK quản lý provider, resource, sampling, processor, reader và exporter.
- **Instrumentation** kết nối các hoạt động của framework hoặc thư viện với OpenTelemetry. Instrumentation tự động có thể tạo span cho request HTTP, truy vấn cơ sở dữ liệu hoặc lời gọi HTTP đi ra; instrumentation thủ công bổ sung ngữ cảnh nghiệp vụ.
- **Exporter** chuyển telemetry từ SDK sang giao thức hoặc đích nhận cụ thể. Trong kiến trúc phổ biến, exporter dùng OTLP để gửi đến Collector.
- **OpenTelemetry Collector** nhận, xử lý và định tuyến telemetry ở ngoài tiến trình ứng dụng, sau đó chuyển đến một hoặc nhiều backend.

```mermaid
flowchart LR
    A[Ứng dụng Java / Spring Boot] --> B[OpenTelemetry API]
    I[Instrumentation tự động và thủ công] --> B
    B --> C[SDK Providers]
    C --> D[Processors và Metric Readers]
    D --> E[OTLP Exporters]
    E --> F[OpenTelemetry Collector]
    F --> G[Backend traces]
    F --> H[Backend metrics]
    F --> J[Backend logs]
```

SDK thường có ba provider tương ứng với ba tín hiệu:

| Provider | Dữ liệu quản lý | Thành phần xử lý chính |
|---|---|---|
| `SdkTracerProvider` | Traces và spans | Sampler, `SpanProcessor`, span exporter |
| `SdkMeterProvider` | Metrics và measurements | `View`, aggregation, `MetricReader`, metric exporter |
| `SdkLoggerProvider` | Log records | `LogRecordProcessor`, log exporter |

Các provider dùng chung thông tin định danh dịch vụ (`Resource`) nhưng có vòng đời xử lý riêng. Việc cấu hình đủ một provider không tự động có nghĩa là hai tín hiệu còn lại cũng đã được xuất. Ví dụ, cấu hình trace exporter không tự tạo metric exporter hoặc log exporter.

## 2. Xác định danh tính của telemetry bằng Resource

`Resource` mô tả thực thể phát ra telemetry. Các thuộc tính của Resource được gắn vào dữ liệu do provider tạo ra, nhờ đó backend có thể phân biệt những dịch vụ, phiên bản và môi trường khác nhau.

Với dịch vụ Spring Boot, nên xác định ít nhất:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `service.name` | Tên ổn định của dịch vụ | `order-api` |
| `service.namespace` | Nhóm hoặc miền chứa dịch vụ | `commerce` |
| `service.version` | Phiên bản ứng dụng đang chạy | `2.4.1` |
| `deployment.environment.name` | Môi trường triển khai | `production` |

Tên dịch vụ cần ổn định giữa các replica của cùng một service. Không nên dùng hostname, pod ID hoặc request ID làm `service.name`, vì những giá trị đó khiến một dịch vụ bị chia thành nhiều thực thể trong hệ thống quan sát.

Resource khác với thuộc tính của span hoặc metric. Resource mô tả **ai phát ra dữ liệu**; thuộc tính span mô tả **hoạt động cụ thể đang diễn ra**; thuộc tính measurement mô tả **nhóm phép đo**. Chẳng hạn, `service.name=order-api` thuộc Resource, `http.request.method=POST` có thể là thuộc tính của span hoặc metric, còn `order.id` chỉ phù hợp với span hoặc log khi cần điều tra một đơn hàng cụ thể. Không đưa ID đơn hàng vào nhãn metric vì số lượng giá trị khác nhau có thể tăng không giới hạn.

## 3. Khởi tạo SDK trong ứng dụng Java/Spring Boot

Trước khi cấu hình, cần chọn một cách quản lý OpenTelemetry cho tiến trình:

1. **Java agent** phù hợp khi muốn tự động instrument nhiều thư viện mà ít sửa mã nguồn. Agent khởi tạo SDK và đọc cấu hình từ thuộc tính hệ thống hoặc biến môi trường.
2. **Spring Boot starter** phù hợp khi muốn tích hợp theo cơ chế cấu hình và vòng đời của Spring Boot. Starter có thể tự cấu hình SDK và instrumentation tương thích.
3. **Khởi tạo SDK thủ công** phù hợp khi ứng dụng cần kiểm soát rõ provider, processor, sampler hoặc exporter. Cách này đòi hỏi ứng dụng chịu trách nhiệm khởi tạo và đóng các thành phần.

Chọn một nơi làm chủ việc khởi tạo SDK cho mỗi tiến trình. Khi Java agent hoặc starter đã đăng ký SDK toàn cục, không tạo thêm một bộ provider thủ công song song. Nhiều SDK hoặc nhiều exporter cùng instrument một request có thể tạo span trùng lặp, gửi dữ liệu hai lần và làm sai lệch số liệu.

### 3.1. Khai báo các thành phần cần thiết

Với cấu hình thủ công, ứng dụng thường cần OpenTelemetry API, SDK và OTLP exporter. Các dependency phải dùng những phiên bản tương thích; nên quản lý phiên bản tập trung bằng BOM của OpenTelemetry thay vì tự chọn phiên bản riêng cho từng artifact.

Ví dụ sau minh họa cấu hình SDK cho traces, metrics và logs. Đây là cấu hình nền để giải thích quan hệ giữa các thành phần; trong ứng dụng thực tế, cần bổ sung dependency tương ứng với phiên bản OpenTelemetry đang dùng và tích hợp việc tạo bean với vòng đời Spring.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;

import java.time.Duration;

public final class TelemetryConfiguration {
    public static OpenTelemetrySdk create() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "order-api",
                AttributeKey.stringKey("service.version"), "2.4.1",
                AttributeKey.stringKey("deployment.environment.name"), "production"
            ))
        );

        var spanExporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();
        var metricExporter = OtlpGrpcMetricExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();
        var logExporter = OtlpGrpcLogRecordExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();

        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
            .setResource(resource)
            .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
            .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
            .build();

        SdkMeterProvider meterProvider = SdkMeterProvider.builder()
            .setResource(resource)
            .registerMetricReader(
                PeriodicMetricReader.builder(metricExporter)
                    .setInterval(Duration.ofSeconds(30))
                    .build()
            )
            .build();

        SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
            .setResource(resource)
            .addLogRecordProcessor(BatchLogRecordProcessor.builder(logExporter).build())
            .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setMeterProvider(meterProvider)
            .setLoggerProvider(loggerProvider)
            .setPropagators(ContextPropagators.create(
                io.opentelemetry.context.propagation.TextMapPropagator.composite(
                    W3CTraceContextPropagator.getInstance(),
                    W3CBaggagePropagator.getInstance()
                )
            ))
            .build();
    }
}
```

Ví dụ dùng OTLP/gRPC với Collector ở `otel-collector:4317`. Tỉ lệ `0.10` trong sampler chỉ là giá trị minh họa; tỷ lệ thực tế phải dựa trên lưu lượng, khả năng lưu trữ và yêu cầu điều tra. Cấu hình exporter, Resource và sampler có thể được chuyển sang biến môi trường hoặc cấu hình triển khai để tránh gắn cứng endpoint, phiên bản và môi trường vào mã nguồn.

Trong Spring Boot, có thể đăng ký kết quả `create()` thành một bean dùng chung, sau đó cung cấp `OpenTelemetry` cho các thành phần cần instrumentation. Khi ứng dụng dừng, gọi `shutdown()` trên các provider để chúng flush dữ liệu còn trong hàng đợi và kết thúc exporter. Nên giới hạn thời gian chờ shutdown để quá trình dừng không bị treo vô hạn. Nếu dùng starter hoặc Java agent, hãy để thành phần đó quản lý vòng đời SDK.

### 3.2. Cấu hình bằng biến môi trường

Khi dùng Java agent hoặc cơ chế autoconfigure hỗ trợ cấu hình chuẩn của OpenTelemetry, có thể khai báo các giá trị phổ biến trong môi trường triển khai:

```bash
OTEL_SERVICE_NAME=order-api
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Tên biến môi trường ở trên là cấu hình phổ biến của OpenTelemetry SDK/autoconfigure. Khả năng hỗ trợ cụ thể phụ thuộc cách đóng gói SDK, agent hoặc starter và phiên bản đang sử dụng. Với OTLP/gRPC, cổng mặc định thường là `4317`; với OTLP/HTTP protobuf, cổng mặc định thường là `4318`. Cần bảo đảm protocol và endpoint khớp với receiver đang bật trên Collector.

## 4. Ghi nhận dữ liệu: từ API đến SDK

### 4.1. Traces và vòng đời của span

Instrumentation tạo span khi một hoạt động bắt đầu. Span có tên, thời điểm bắt đầu và kết thúc, trạng thái, thuộc tính, sự kiện và quan hệ cha-con. SDK nhận span qua `Tracer` và chuyển span đã kết thúc đến các `SpanProcessor`.

Với Spring Boot, instrumentation tự động có thể tạo span cho request đến, lời gọi HTTP đi ra và thao tác thư viện được hỗ trợ. Mã nghiệp vụ nên bổ sung span cho những bước có ý nghĩa như tính phí, giữ hàng hoặc xác nhận đơn hàng. Tránh tạo span cho mọi hàm nhỏ; một trace dễ đọc cần thể hiện ranh giới hoạt động có ý nghĩa.

Ví dụ tạo span thủ công:

```java
Tracer tracer = openTelemetry.getTracer("com.example.inventory");
Span span = tracer.spanBuilder("inventory.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("inventory.warehouse", warehouseCode);
    reserveItems(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Không thể giữ hàng");
    throw error;
} finally {
    span.end();
}
```

`makeCurrent()` đặt span vào `Context` hiện tại trong phạm vi `Scope`. Các instrumentation chạy bên trong phạm vi đó có thể lấy span hiện tại để tạo quan hệ cha-con. Luôn đóng `Scope` và gọi `end()` kể cả khi hoạt động phát sinh lỗi; nếu không, ngữ cảnh có thể bị rò rỉ sang công việc kế tiếp hoặc span không được hoàn tất.

Đoạn mã giả định `openTelemetry` đã được khởi tạo và `reserveItems(order)` là thao tác nghiệp vụ của ứng dụng. Trong lớp Java hoàn chỉnh, khai báo thêm các kiểu `Tracer`, `Span`, `StatusCode` và `Scope` từ OpenTelemetry API/context.

Không ghi token, mật khẩu, dữ liệu thanh toán hoặc thông tin cá nhân nhạy cảm vào thuộc tính span. Với thuộc tính có thể chứa ID hoặc dữ liệu do người dùng cung cấp, cần cân nhắc quyền truy cập, thời hạn lưu và khả năng tạo dữ liệu có độ nhạy cao.

### 4.2. Context propagation giữa các dịch vụ

Một trace chỉ nối được các span thuộc nhiều tiến trình khi ngữ cảnh được truyền qua ranh giới giao tiếp. W3C Trace Context dùng header như `traceparent` để truyền định danh trace, span cha và cờ trace; W3C Baggage truyền các cặp key-value bổ sung khi được cấu hình.

Với HTTP client/server đã được instrument, thư viện thường tự inject context vào request đi ra và extract context từ request đi vào. Với hàng đợi hoặc giao thức riêng, ứng dụng cần dùng propagator để inject context vào metadata/header của message và extract ở consumer. Không tự tạo trace ID mới ở mỗi service nếu mục tiêu là theo dõi một request xuyên suốt hệ thống.

Baggage có thể đi qua nhiều dịch vụ, do đó không nên đưa dữ liệu bí mật, giá trị lớn hoặc thông tin có thể làm lộ danh tính vào baggage. Chỉ truyền các thuộc tính thật sự cần cho xử lý xuyên dịch vụ.

### 4.3. Metrics và phép đo

Metrics biểu diễn hành vi tổng hợp theo thời gian. SDK cung cấp các loại instrument phổ biến:

- **Counter** đếm số lần xảy ra, ví dụ số lần xử lý đơn hàng thành công.
- **UpDownCounter** theo dõi đại lượng có thể tăng hoặc giảm, ví dụ số tác vụ đang chờ.
- **Histogram** ghi nhận phân bố, ví dụ thời gian xử lý request hoặc kích thước payload.
- **ObservableGauge** lấy giá trị hiện tại từ một nguồn quan sát, ví dụ dung lượng hàng đợi.

Ví dụ ghi số lần xử lý theo loại thao tác và kết quả:

```java
Meter meter = openTelemetry.getMeter("com.example.orders");
LongCounter processedOrders = meter.counterBuilder("app.orders.processed")
    .setDescription("Số đơn hàng đã được xử lý")
    .setUnit("{order}")
    .build();

processedOrders.add(1, Attributes.of(
    AttributeKey.stringKey("operation"), "checkout",
    AttributeKey.stringKey("outcome"), "success"
));
```

Đoạn mã giả định `openTelemetry` là instance SDK dùng chung và các kiểu `Meter`, `LongCounter` đã được import từ OpenTelemetry API.

Các thuộc tính metric cần có tập giá trị hữu hạn. Không dùng `user.id`, `order.id`, `request.id`, URL chứa tham số động hoặc nội dung exception làm dimension metric. Mỗi tổ hợp thuộc tính có thể tạo một chuỗi thời gian riêng; cardinality tăng quá cao sẽ làm tăng bộ nhớ, dung lượng lưu trữ và chi phí truy vấn. Những ID cần điều tra một request cụ thể thường phù hợp hơn với traces hoặc logs.

### 4.4. Logs có liên kết với traces

Log record mô tả sự kiện ở mức ứng dụng. Khi log được tạo trong một context đang có span hiện hành, hệ thống tích hợp phù hợp có thể gắn `trace_id` và `span_id` vào log. Người vận hành từ một log lỗi có thể mở trace tương ứng để xem các bước trước và sau lỗi.

Trong Java/Spring Boot, logs thường được tạo qua SLF4J với Logback hoặc Log4j. Có thể dùng bridge/appender tương thích để đưa log vào OpenTelemetry Logs SDK, hoặc thu log từ stdout qua Collector tùy kiến trúc. Cần chọn một đường xuất log rõ ràng để tránh cùng một bản ghi vừa được gửi trực tiếp từ SDK vừa được Collector thu lại từ stdout.

Log có cấu trúc nên giữ mức độ (`severity`), nội dung, thời điểm, tên logger và các thuộc tính cần thiết. Việc có `trace_id` và `span_id` giúp liên kết; bản thân log vẫn cần nội dung đủ rõ để giải thích sự kiện. Không ghi bí mật hoặc dữ liệu cá nhân chỉ vì log đã được đưa vào hệ thống telemetry.

## 5. Xử lý dữ liệu bên trong SDK

SDK không nhất thiết gửi từng bản ghi ngay khi API tạo ra. Các thành phần xử lý giúp cân bằng độ trễ, tài nguyên ứng dụng và khả năng giao nhận dữ liệu.

### 5.1. SpanProcessor

`SpanProcessor` nhận thông báo khi span bắt đầu và khi span kết thúc. Processor có thể bỏ qua, xử lý hoặc chuyển span đã kết thúc đến exporter.

- `SimpleSpanProcessor` gửi span ngay khi span kết thúc. Cách này hữu ích cho thử nghiệm hoặc chẩn đoán đơn giản, nhưng việc export đồng bộ có thể tăng độ trễ của request.
- `BatchSpanProcessor` gom span vào hàng đợi và gửi theo lô ở nền. Đây thường là lựa chọn phù hợp cho môi trường production.

Batch processor có các giới hạn như kích thước hàng đợi, kích thước batch, chu kỳ gửi và thời gian chờ exporter. Nếu ứng dụng tạo span nhanh hơn tốc độ xuất trong thời gian dài, hàng đợi có thể đầy và một phần dữ liệu sẽ bị loại bỏ. Vì vậy cần theo dõi lỗi export, số lượng dữ liệu bị drop và tải của Collector/backend; tăng hàng đợi chỉ trì hoãn vấn đề nếu downstream vẫn không theo kịp.

### 5.2. MetricReader, aggregation và View

Metric SDK thu nhận các phép đo rồi tổng hợp chúng trước khi reader thu thập để xuất. `PeriodicMetricReader` đọc và export metrics theo chu kỳ. Chu kỳ ngắn giúp dữ liệu cập nhật nhanh hơn nhưng làm tăng tần suất export và tải hệ thống; chu kỳ dài giảm tải nhưng làm dashboard chậm cập nhật.

`View` cho phép điều chỉnh cách SDK xử lý một instrument, chẳng hạn chọn aggregation hoặc giới hạn tập thuộc tính được giữ lại. Đây là công cụ quan trọng để kiểm soát cardinality và dung lượng dữ liệu. Nên xác định trước những dimension cần thiết cho câu hỏi vận hành thay vì xuất mọi thuộc tính có thể thu thập.

### 5.3. LogRecordProcessor

Log processor xử lý log record trước khi exporter gửi đi. `BatchLogRecordProcessor` gom nhiều record thành batch để giảm chi phí gọi mạng. Cần cấu hình hàng đợi và chu kỳ phù hợp với lưu lượng log; khi shutdown, ứng dụng nên cho processor cơ hội flush phần log đang chờ.

### 5.4. Sampling cho traces

Sampling quyết định trace hoặc span nào được giữ lại. Sampling ở SDK thường diễn ra khi span bắt đầu, trước khi toàn bộ trace hoàn tất:

- `always_on` giữ tất cả trace; dễ điều tra nhưng có thể tạo lượng dữ liệu và chi phí lớn.
- `always_off` bỏ toàn bộ trace; phù hợp với tình huống không thu trace, nhưng không đáp ứng nhu cầu điều tra request.
- `traceidratio` giữ một tỷ lệ dựa trên trace ID.
- `parentbased` tôn trọng quyết định sampling từ span cha; có thể kết hợp với sampler tỷ lệ cho trace gốc.

Trong hệ thống nhiều dịch vụ, sampler dựa trên parent giúp các service tuân theo cùng quyết định được truyền qua context. Nếu service con tự quyết định độc lập, một trace có thể bị thiếu các đoạn ở một số dịch vụ.

Sampling ở SDK là head sampling: quyết định được đưa ra sớm. Collector có thể thực hiện tail sampling sau khi nhận các span của trace, ví dụ giữ trace có lỗi hoặc có độ trễ cao. Tail sampling cần Collector giữ trạng thái và chờ đủ dữ liệu trong một khoảng thời gian; nó không thể khôi phục các span đã bị SDK loại bỏ trước khi gửi. Do đó, nếu muốn dùng tail sampling để chọn trace theo kết quả cuối cùng, cần cấu hình head sampler ở SDK đủ rộng để gửi các span cần thiết đến Collector.

## 6. Xuất dữ liệu qua OTLP và Collector

Exporter chịu trách nhiệm chuyển dữ liệu từ SDK sang đích nhận. OTLP là giao thức chuẩn của OpenTelemetry, hỗ trợ truyền traces, metrics và logs. Với OTLP/gRPC, Collector thường mở cổng `4317`; với OTLP/HTTP protobuf, thường dùng cổng `4318`.

Trong production, ứng dụng thường gửi đến Collector gần ứng dụng hoặc Collector gateway. Collector nhận OTLP, áp dụng các processor như memory limiter và batch, rồi định tuyến đến backend tương ứng. Mô hình này cho phép thay đổi backend, thêm bộ lọc hoặc định tuyến mà không phải sửa mã ứng dụng.

Ví dụ cấu hình tối giản cho Collector nhận cả ba tín hiệu qua OTLP và chuyển tiếp bằng OTLP exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true # Chỉ dùng cho môi trường thử nghiệm trong mạng tin cậy

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

Đây là ví dụ minh họa cấu trúc pipeline; endpoint, giới hạn bộ nhớ, TLS và exporter phải được điều chỉnh theo môi trường. Không bật `insecure` khi gửi dữ liệu qua mạng không tin cậy. Trong production, cấu hình chứng chỉ, xác thực và chính sách mạng theo yêu cầu của nền tảng.

SDK và Collector có trách nhiệm khác nhau. SDK nên làm những việc cần biết context trong tiến trình như tạo span, gắn Resource, sampling ban đầu và batch export. Collector phù hợp với xử lý tập trung như giới hạn bộ nhớ, batch, lọc, định tuyến và tail sampling. Tránh đặt cùng một chính sách ở cả hai nơi nếu không hiểu rõ thứ tự tác động.

## 7. Quản lý vòng đời và độ tin cậy

Telemetry là một phần của ứng dụng, nhưng không nên khiến ứng dụng mất khả năng phục vụ khi backend quan sát tạm thời gặp sự cố. Cấu hình SDK cần tính đến các tình huống sau:

1. **Khởi tạo một lần:** tạo provider trước khi các instrumentation cần dùng chúng. Tránh thay đổi global provider sau khi thư viện đã giữ tham chiếu đến provider cũ.
2. **Export bất đồng bộ:** dùng batch processor để giảm ảnh hưởng đến request. Đặt giới hạn queue và timeout có chủ đích.
3. **Graceful shutdown:** khi Spring context đóng, gọi `shutdown()` trên tracer, meter và logger provider trong thời gian chờ hữu hạn để flush dữ liệu còn lại.
4. **Lỗi downstream:** kiểm tra log và metric nội bộ của SDK/Collector để biết exporter có lỗi, queue có đầy hoặc Collector có từ chối dữ liệu hay không.
5. **Bảo mật:** bảo vệ endpoint, thông tin xác thực và TLS; lọc dữ liệu nhạy cảm trước khi xuất.
6. **Tài nguyên:** theo dõi CPU, bộ nhớ và lượng dữ liệu phát sinh do instrumentation. Instrumentation quá chi tiết có thể làm tăng chi phí đáng kể ở lưu lượng cao.

Một số lỗi thường gặp và hướng kiểm tra:

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy trace | Chưa khởi tạo SDK/exporter, sampler loại trace hoặc endpoint sai | Kiểm tra provider, sampler, biến môi trường và log export |
| Trace bị tách giữa các service | Context không được inject/extract hoặc propagator không tương thích | Kiểm tra `traceparent`, HTTP instrumentation và cấu hình propagator |
| Có span trùng lặp | Java agent, starter và instrumentation thủ công cùng tạo span | Xác định thành phần nào đang instrument cùng thư viện |
| Metrics xuất chậm | Chu kỳ `MetricReader` dài hoặc Collector/backend xử lý chậm | Kiểm tra interval và thời gian xử lý downstream |
| Mất span/log khi dừng | Provider chưa shutdown hoặc thời gian chờ quá ngắn | Kiểm tra hook đóng ứng dụng và kết quả flush |
| Bộ nhớ tăng hoặc metric quá nhiều chuỗi thời gian | Queue không theo kịp hoặc cardinality cao | Kiểm tra queue, thuộc tính metric và cấu hình View |

## 8. Quy trình triển khai thực tế

Khi đưa SDK vào một ứng dụng Spring Boot, có thể triển khai theo trình tự sau:

1. Chọn Java agent, Spring Boot starter hoặc cấu hình thủ công; ghi rõ thành phần nào chịu trách nhiệm tạo SDK.
2. Khai báo Resource nhất quán cho `service.name`, phiên bản và môi trường.
3. Bật instrumentation cho HTTP server/client, database và messaging mà ứng dụng thực sự sử dụng.
4. Bổ sung span nghiệp vụ ở các ranh giới cần điều tra; dùng semantic conventions cho thuộc tính chuẩn và tên có namespace rõ ràng cho thuộc tính riêng.
5. Cấu hình propagator để context đi qua HTTP hoặc message broker.
6. Chọn sampler theo lưu lượng và mục tiêu điều tra; phối hợp với tail sampling nếu Collector cần quyết định dựa trên toàn trace.
7. Cấu hình metric reader, log processor và batch span processor với giới hạn tài nguyên phù hợp.
8. Gửi OTLP đến Collector, xác minh cả ba pipeline traces, metrics và logs đã nhận dữ liệu.
9. Kiểm tra shutdown, lỗi exporter, queue, cardinality và dữ liệu nhạy cảm trước khi triển khai rộng.

Một lần kiểm tra end-to-end có thể bắt đầu bằng một request thử nghiệm: xác nhận trace xuất hiện ở backend, span cha-con nối qua các service, metric tăng đúng một đơn vị, log có `trace_id`/`span_id` khi được cấu hình liên kết và Collector không báo lỗi export. Sau đó thử một request lỗi để kiểm tra trạng thái span, exception event và log tương ứng.

## 9. Những điểm cần ghi nhớ

- API là bề mặt tạo telemetry; SDK hiện thực việc quản lý, xử lý và xuất dữ liệu.
- Resource định danh dịch vụ; span attributes, metric attributes và log attributes mô tả hoạt động ở các mức khác nhau.
- Batch processor giúp giảm chi phí export nhưng cần queue, timeout và shutdown được cấu hình phù hợp.
- Propagation nối context giữa các tiến trình; sampling quyết định lượng trace được giữ lại.
- Metrics cần kiểm soát cardinality; traces và logs phù hợp hơn để điều tra từng request hoặc thực thể cụ thể.
- OTLP giúp ứng dụng gửi telemetry đến Collector, nơi có thể xử lý và định tuyến đến backend.
- Trong một tiến trình, cần có một cơ chế nhất quán quản lý SDK và vòng đời của nó.
