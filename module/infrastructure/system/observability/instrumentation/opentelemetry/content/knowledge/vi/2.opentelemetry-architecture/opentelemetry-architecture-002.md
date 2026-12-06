# API: hợp đồng để mã ứng dụng và thư viện ghi nhận dữ liệu

Trong một ứng dụng Java/Spring Boot, mã nghiệp vụ và các thư viện cần một cách thống nhất để mô tả điều gì đang xảy ra: một yêu cầu HTTP đi qua những bước nào, một thao tác mất bao lâu, có bao nhiêu đơn hàng được tạo và lỗi nào vừa xuất hiện. OpenTelemetry API cung cấp hợp đồng lập trình để ghi nhận những thông tin đó dưới dạng traces, metrics và logs.

API là bề mặt mà mã ứng dụng và thư viện gọi đến. Nó định nghĩa các khái niệm, kiểu dữ liệu và thao tác ghi nhận; phần triển khai phía sau quyết định dữ liệu được xử lý, lấy mẫu và xuất đi đâu. Nhờ ranh giới này, một thư viện có thể được tích hợp telemetry mà không phải phụ thuộc vào backend quan sát cụ thể của ứng dụng sử dụng nó.

## API nằm ở đâu trong kiến trúc OpenTelemetry?

Một luồng triển khai điển hình có các lớp sau:

```mermaid
flowchart LR
    A[Ứng dụng Java / Spring Boot] --> B[OpenTelemetry API]
    L[Thư viện được instrument] --> B
    B --> C[OpenTelemetry SDK]
    C --> D[Processors và Readers]
    D --> E[OTLP Exporters]
    E --> F[OpenTelemetry Collector]
    F --> G[Backend traces / metrics / logs]
```

| Thành phần | Trách nhiệm |
|---|---|
| **API** | Cung cấp `Tracer`, `Meter`, API ghi log, `Context`, các kiểu span, metric instrument và thuộc tính để mã tạo telemetry. |
| **SDK** | Cung cấp triển khai thực tế cho API; quản lý span processor, metric reader, log processor, sampler, resource và vòng đời. |
| **Exporter** | Chuyển dữ liệu từ SDK sang giao thức hoặc đích nhận, thường là OTLP. |
| **Collector** | Nhận, xử lý, lọc, lấy mẫu ở giai đoạn phù hợp và định tuyến telemetry đến một hoặc nhiều backend. |

API không tự mở kết nối đến Collector, không chứa địa chỉ backend, không quyết định chính sách sampling và không lưu trữ dữ liệu lâu dài. Những việc đó thuộc cấu hình SDK, exporter và Collector. Vì vậy, lời gọi API trong mã nghiệp vụ có thể giữ nguyên khi đội vận hành thay đổi Collector hoặc backend.

## Hợp đồng giữa ứng dụng và thư viện

OpenTelemetry thiết kế API để tách nơi phát sinh telemetry khỏi nơi triển khai telemetry.

- **Thư viện** chỉ cần phụ thuộc vào OpenTelemetry API. Thư viện lấy tracer hoặc meter theo tên instrumentation scope, rồi ghi nhận các thao tác có ý nghĩa trong phạm vi của nó. Thư viện không tự tạo SDK, cấu hình exporter hay chiếm quyền cấu hình telemetry toàn tiến trình.
- **Ứng dụng** chịu trách nhiệm khởi tạo và cấu hình SDK. Ứng dụng quyết định resource, sampler, exporter, metric reader, log processor, propagator và cách kết nối đến Collector.
- **Môi trường chưa bật SDK** vẫn có thể chạy thư viện đã instrument. API mặc định có thể cung cấp triển khai no-op, nên các lời gọi ghi nhận không làm thay đổi hành vi nghiệp vụ. Khi ứng dụng cấu hình SDK, cùng các lời gọi đó bắt đầu tạo telemetry thực tế.

Trong Java, `GlobalOpenTelemetry.get()` là lối truy cập thuận tiện đến instance toàn cục. Mã thư viện không nên tự gọi `GlobalOpenTelemetry.set(...)` hoặc cài SDK toàn cục, vì ứng dụng chủ quản cần kiểm soát cấu hình và vòng đời. Với mã ứng dụng có thể kiểm thử độc lập, truyền đối tượng `OpenTelemetry` qua constructor hoặc dependency injection thường giúp kiểm soát phụ thuộc tốt hơn việc gọi global ở khắp nơi.

Mỗi tracer, meter hoặc logger được lấy theo một **instrumentation scope**. Scope thường mang tên package hoặc thành phần tạo instrumentation và có thể kèm phiên bản. Scope cho biết telemetry được tạo bởi thành phần nào; nó khác với `service.name`, vốn nhận diện dịch vụ đang chạy. Ví dụ, `com.acme.orders` có thể là scope của thư viện xử lý đơn hàng, còn `service.name=checkout-api` nhận diện tiến trình ứng dụng sử dụng thư viện đó.

## Traces API: mô tả đường đi của một yêu cầu

Trace biểu diễn một hoạt động xuyên qua nhiều thành phần. Trace gồm các span có quan hệ cha-con hoặc liên kết với nhau. Một span thường đại diện cho một thao tác có ranh giới rõ ràng, chẳng hạn nhận HTTP request, kiểm tra đơn hàng, gọi cơ sở dữ liệu hoặc gửi thông điệp.

Một span có thể chứa:

- **Tên và loại span**: tên mô tả thao tác; `SpanKind` cho biết vai trò như `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER` hoặc `INTERNAL`.
- **Context và quan hệ**: trace ID, span ID, span cha và các liên kết (`links`) đến span khác.
- **Attributes**: các cặp khóa-giá trị có cấu trúc, ví dụ `order.channel` hoặc `http.request.method`.
- **Events**: mốc sự kiện xảy ra trong vòng đời span, có thể kèm attributes.
- **Status và exception**: thể hiện kết quả của thao tác và thông tin lỗi khi cần chẩn đoán.

Ví dụ sau minh họa cách một thành phần nghiệp vụ tạo span cho bước xác thực đơn hàng. Tên tracer và phiên bản xác định instrumentation scope; span mang tên thao tác có ý nghĩa trong miền nghiệp vụ.

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderValidator {
    private static final Tracer TRACER = GlobalOpenTelemetry.get()
            .getTracer("com.acme.orders", "1.0.0");

    public void validate(String channel) {
        Span span = TRACER.spanBuilder("orders.validate")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", channel);
            // Thực hiện kiểm tra nghiệp vụ tại đây.
            span.addEvent("order.validation.completed");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

Khi bắt đầu span, API mặc định lấy context hiện hành làm cha nếu context đó có span hợp lệ. `makeCurrent()` đặt span mới vào context của luồng thực thi hiện tại; `Scope` trong khối `try` giúp khôi phục context trước đó khi thoát khối. `span.end()` phải được gọi trên mọi đường đi, kể cả khi thao tác ném exception. Nếu cần tạo một trace gốc độc lập, có thể chủ động chọn không có span cha; chỉ làm vậy khi ranh giới nghiệp vụ thực sự yêu cầu một trace mới.

Không phải exception nào cũng có nghĩa là span thất bại. Hãy ghi nhận exception và đặt trạng thái `ERROR` khi lỗi phản ánh kết quả thất bại cần chẩn đoán. Với kết quả từ chối hợp lệ của nghiệp vụ, chẳng hạn người dùng nhập sai mã khuyến mại, việc đánh dấu toàn bộ span là lỗi có thể làm sai tín hiệu vận hành.

### Context và propagation

`Context` mang thông tin đi cùng luồng thực thi, trong đó có span hiện hành và baggage. Context giúp span ở tầng sâu hơn trở thành con của thao tác đang xử lý, thay vì tạo các trace rời rạc. Với xử lý đồng bộ, `makeCurrent()` thường đủ để thiết lập context trong phạm vi một khối mã.

Với xử lý bất đồng bộ, executor hoặc callback, context cần được truyền sang tác vụ mới. Nếu không, span được tạo trong tác vụ nền có thể mất quan hệ với yêu cầu ban đầu. Java Context API cung cấp các cách bọc tác vụ như `Context.wrap(...)`; framework instrumentation cũng có thể đảm nhiệm việc truyền context cho các executor và framework được hỗ trợ.

Khi yêu cầu đi qua ranh giới dịch vụ, propagator inject context vào metadata truyền tải và phía nhận extract context để tiếp tục trace. Với HTTP, W3C Trace Context thường dùng các header `traceparent` và `tracestate`; baggage có thể truyền thêm metadata xuyên dịch vụ. Không nên tự ghép hoặc phân tích các header này bằng chuỗi trong mã nghiệp vụ. Hãy cấu hình propagator và dùng instrumentation hoặc API propagation tương ứng. Baggage không phải nơi chứa mật khẩu, token, dữ liệu cá nhân hay thông tin nhạy cảm.

## Metrics API: đo xu hướng và phân bố

Metrics biểu diễn các phép đo được tổng hợp theo thời gian. API cung cấp `Meter` và các instrument để mã ghi nhận giá trị. Chọn instrument dựa trên ý nghĩa của phép đo:

| Instrument | Dùng khi | Ví dụ |
|---|---|---|
| Counter | Giá trị chỉ tăng hoặc cộng dồn | Số đơn hàng được tạo, số lần retry |
| UpDownCounter | Giá trị có thể tăng và giảm | Số yêu cầu đang xử lý |
| Histogram | Cần xem phân bố của nhiều lần đo | Độ trễ xử lý, kích thước payload |
| Gauge hoặc observable instrument | Cần quan sát giá trị hiện tại | Dung lượng hàng đợi, số kết nối đang mở |

Ví dụ dưới đây ghi tổng số đơn hàng và phân bố thời gian xử lý. Thuộc tính `order.channel` có tập giá trị giới hạn, nên phù hợp làm chiều phân tích metric.

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final Meter METER = GlobalOpenTelemetry.get()
            .getMeter("com.acme.orders", "1.0.0");

    private static final LongCounter CREATED = METER.counterBuilder("orders.created")
            .setDescription("Tổng số đơn hàng được tạo")
            .setUnit("{order}")
            .build();

    private static final DoubleHistogram PROCESSING_DURATION =
            METER.histogramBuilder("orders.processing.duration")
                    .setDescription("Thời gian xử lý đơn hàng")
                    .setUnit("s")
                    .build();

    public static void recordCreated(String channel, double elapsedSeconds) {
        Attributes attributes = Attributes.of(
                AttributeKey.stringKey("order.channel"), channel);

        CREATED.add(1, attributes);
        PROCESSING_DURATION.record(elapsedSeconds, attributes);
    }
}
```

Metric có thể được tổng hợp trên lượng lớn yêu cầu, vì vậy mỗi tổ hợp attributes tạo thêm một chuỗi thời gian hoặc một nhóm dữ liệu cần lưu trữ. Tránh đưa `order.id`, email, URL có query động hoặc trace ID vào attributes của metric. Các giá trị này có cardinality cao và có thể làm tăng mạnh chi phí lưu trữ, truy vấn. Nếu cần điều tra một yêu cầu riêng lẻ, dùng trace hoặc log có ngữ cảnh; metric nên tập trung vào các chiều ổn định như phương thức HTTP, loại thao tác, vùng triển khai hoặc kênh bán hàng có tập giá trị hữu hạn.

Tên metric, mô tả, đơn vị và attributes nên nhất quán với semantic conventions của OpenTelemetry khi đã có quy ước phù hợp. Đơn vị cần phản ánh đúng giá trị đo, ví dụ giây (`s`) cho thời gian; không đổi đơn vị ngầm giữa các lần ghi nhận.

## Logs API: ghi sự kiện có cấu trúc và ngữ cảnh

Log mô tả sự kiện cụ thể, thường hữu ích khi cần biết một thao tác đã xảy ra điều gì. OpenTelemetry Logs API cung cấp logger và log record builder để ghi body, severity và attributes. Ví dụ minh họa cách phát một log record:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;

Logger logger = GlobalOpenTelemetry.get()
        .getLogsBridge()
        .get("com.acme.orders");

logger.logRecordBuilder()
        .setSeverity(Severity.INFO)
        .setBody("Order accepted")
        .setAttribute(AttributeKey.stringKey("order.channel"), "web")
        .emit();
```

Trong ứng dụng Spring Boot, log thường đã được phát qua SLF4J với Logback hoặc Log4j. Có thể tích hợp logging framework bằng bridge hoặc appender OpenTelemetry để chuyển log record sang pipeline telemetry. Cần kiểm tra phiên bản OpenTelemetry Java đang dùng vì API log và cách tích hợp framework có thể khác nhau giữa các phiên bản. Không nên phát cùng một sự kiện qua cả logger ứng dụng và Logs API nếu pipeline đã thu nhận logger đó, vì có thể tạo log trùng.

Để liên kết log với trace, pipeline cần giữ trace ID và span ID của context hiện hành. Bridge hoặc instrumentation phù hợp có thể đưa các trường này vào log record hoặc MDC. Chỉ ghi chuỗi trace ID bằng tay khi có lý do cụ thể và đã xác định cách lấy context; nếu tự tạo giá trị, log có thể không khớp trace thực tế. Severity, body và attributes nên có cấu trúc ổn định để backend lọc và truy vấn được.

## Semantic conventions và resource

API cho phép đặt tên và attributes, nhưng một hệ thống quan sát chỉ có thể so sánh dữ liệu giữa dịch vụ khi các thành phần dùng chung quy ước. Semantic conventions định nghĩa tên thuộc tính, ý nghĩa và kiểu dữ liệu cho những miền phổ biến như HTTP, database, messaging, RPC và runtime.

Khi instrument một lời gọi HTTP hoặc database, ưu tiên semantic convention tương ứng thay vì tự đặt các khóa gần giống. Với thuộc tính riêng của miền nghiệp vụ, dùng namespace rõ ràng, ví dụ `order.channel` hoặc `payment.method`. Giữ kiểu dữ liệu nhất quán và tránh thay đổi ý nghĩa của một khóa giữa các phiên bản.

Resource mô tả thực thể tạo telemetry, thường là tiến trình hoặc dịch vụ. Trong ứng dụng, các thuộc tính như `service.name`, `service.version` và thông tin môi trường triển khai giúp phân biệt các nguồn dữ liệu. Resource được cấu hình ở SDK khi khởi tạo; nó không nên được lặp lại như attributes trên mọi span hoặc metric nếu đã được gắn ở cấp resource.

## Ai cấu hình API trong ứng dụng Java/Spring Boot?

Ứng dụng khởi tạo SDK một lần trong giai đoạn bootstrap, trước khi các thành phần bắt đầu ghi nhận telemetry. Cấu hình thường bao gồm:

1. **Resource**: đặt tên dịch vụ và các thuộc tính nhận diện phiên bản, môi trường.
2. **Tracing**: chọn sampler, span processor và OTLP span exporter.
3. **Metrics**: cấu hình metric reader, chu kỳ thu thập và OTLP metric exporter.
4. **Logs**: cấu hình log processor, exporter hoặc bridge từ logging framework.
5. **Propagation**: chọn propagator tương thích với các dịch vụ trong hệ thống, thường gồm W3C Trace Context và Baggage.
6. **Vòng đời**: đóng SDK đúng lúc ứng dụng dừng để flush dữ liệu còn trong buffer.

Trong Spring Boot, có thể dùng Java agent, starter hoặc các instrumentation library để tự động instrument HTTP server/client, JDBC, messaging và framework được hỗ trợ. API thủ công phù hợp để bổ sung span hoặc metric cho logic nghiệp vụ mà auto instrumentation không thể hiểu. Trước khi tạo span thủ công quanh một thao tác đã được instrument tự động, hãy kiểm tra xem thao tác đó đã có span hay chưa; instrument trùng có thể tạo cây span khó đọc và đếm metric hai lần.

Sampling, batch processing và xuất dữ liệu là trách nhiệm của SDK hoặc Collector. Mã nghiệp vụ nên luôn mô tả đúng thao tác, không tự bỏ qua việc ghi nhận chỉ vì giả định rằng yêu cầu sẽ bị sampling. Chính sách sampling có thể thay đổi theo môi trường mà không cần sửa mã instrument.

## Kiểm thử và các lỗi thiết kế thường gặp

Có thể kiểm thử instrumentation bằng một SDK cấu hình trong bộ nhớ, rồi kiểm tra span, attributes, events, status và metric đã phát ra. Với code thư viện, kiểm thử cả trường hợp không có SDK để bảo đảm thư viện vẫn chạy bình thường. Với ứng dụng, kiểm tra quan hệ cha-con qua các ranh giới đồng bộ và bất đồng bộ, cũng như trace context được truyền qua HTTP hoặc messaging.

Một số lỗi thường gặp cần tránh:

- **Thư viện tự khởi tạo SDK hoặc exporter**: làm ứng dụng mất quyền kiểm soát cấu hình và có thể tạo nhiều pipeline trong cùng tiến trình.
- **Không kết thúc span**: làm sai thời lượng và giữ tài nguyên không cần thiết. Đặt `end()` trong `finally`.
- **Không khôi phục context**: khiến span của yêu cầu khác bị gắn nhầm quan hệ cha-con khi dùng thread pool hoặc callback.
- **Tạo span cho mọi dòng lệnh**: sinh quá nhiều dữ liệu và làm trace khó đọc. Chọn ranh giới thao tác có giá trị chẩn đoán.
- **Dùng metric cho định danh từng bản ghi**: tạo cardinality cao. Để định danh chi tiết trong trace hoặc log có kiểm soát.
- **Đặt tên tùy tiện**: làm dashboard và truy vấn giữa các dịch vụ không thể dùng chung. Ưu tiên semantic conventions và quy ước nghiệp vụ thống nhất.
- **Ghi dữ liệu nhạy cảm**: attributes, baggage và log có thể được truyền qua nhiều hệ thống. Chỉ ghi dữ liệu cần thiết, có chính sách lọc và quyền truy cập phù hợp.
- **Instrument trùng**: auto instrumentation và instrumentation thủ công cùng mô tả một thao tác có thể tạo span hoặc phép đo lặp.

Khi chẩn đoán dữ liệu không xuất hiện, kiểm tra theo ranh giới: mã đã gọi API chưa; instance API có được nối với SDK hay đang chạy no-op; SDK có processor hoặc reader phù hợp không; exporter có gửi đến đúng Collector không; Collector có nhận và định tuyến tín hiệu đó không. Cách kiểm tra này giúp xác định lớp chịu trách nhiệm mà không phải thay đổi mã nghiệp vụ một cách ngẫu nhiên.

## Checklist thiết kế instrumentation

- [ ] Mỗi thư viện chỉ phụ thuộc API và để ứng dụng cấu hình SDK.
- [ ] Instrumentation scope có tên và phiên bản ổn định.
- [ ] Span thể hiện ranh giới thao tác, có tên, kind, attributes và vòng đời hợp lý.
- [ ] Context được duy trì qua các tác vụ bất đồng bộ và ranh giới dịch vụ.
- [ ] Metric dùng instrument, đơn vị và attributes phù hợp; cardinality được kiểm soát.
- [ ] Log có severity, body, attributes và được liên kết với context khi có thể.
- [ ] Resource và semantic conventions nhất quán giữa các dịch vụ.
- [ ] SDK, exporter, propagator và Collector được cấu hình ở tầng ứng dụng hoặc nền tảng.
- [ ] Instrumentation được kiểm thử cả khi có SDK và khi API chạy no-op.

Khi giữ đúng ranh giới API, ứng dụng và thư viện có thể cùng tạo telemetry theo một hợp đồng thống nhất. Mã instrument tập trung mô tả thao tác; SDK và Collector đảm nhiệm việc xử lý và vận chuyển. Điều này giúp đội phát triển thay đổi cấu hình quan sát theo môi trường mà không phải viết lại logic nghiệp vụ.
