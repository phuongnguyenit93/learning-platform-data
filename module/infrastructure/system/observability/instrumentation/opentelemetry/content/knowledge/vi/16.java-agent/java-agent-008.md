# Bổ sung span nghiệp vụ bằng API khi agent đã quản lý SDK

OpenTelemetry Java agent có thể tự instrument các ranh giới kỹ thuật như HTTP server/client, JDBC, messaging và một số framework phổ biến. Tuy nhiên, agent không thể tự hiểu mọi bước nghiệp vụ riêng của ứng dụng, chẳng hạn kiểm tra đơn hàng, tính chiết khấu hoặc quyết định hạn mức. Ứng dụng có thể bổ sung các span này bằng OpenTelemetry Tracing API trong khi để agent tiếp tục sở hữu SDK, exporter và vòng đời telemetry.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, cách làm này giúp trace thể hiện cả đường đi kỹ thuật lẫn các bước nghiệp vụ trong ứng dụng Java/Spring Boot. Bài này trình bày dependency cần thiết, cách lấy `OpenTelemetry` instance do agent cài đặt, tích hợp với Spring, tạo span nghiệp vụ đúng parent/context, xử lý exception và tác vụ bất đồng bộ, đồng thời tránh khởi tạo SDK thứ hai hoặc tạo span trùng với instrumentation tự động.

## 1. Phân chia trách nhiệm giữa Java agent và mã ứng dụng

Khi chạy với OpenTelemetry Java agent, agent được gắn vào JVM bằng `-javaagent` trước khi ứng dụng khởi động. Agent cấu hình SDK, Resource, sampler, propagators, processors và exporters theo các thuộc tính được hỗ trợ. Nó cũng instrument các thư viện mà agent có integration tương ứng.

Mã ứng dụng có thể dùng OpenTelemetry API để bổ sung span nghiệp vụ. API tạo span qua `Tracer`; SDK do agent quản lý tiếp nhận span, áp dụng sampler và đưa span qua processor/exporter.

```mermaid
flowchart TD
    A[JVM starts with -javaagent] --> B[OpenTelemetry Java agent]
    B --> C[Configure SDK, Resource, sampler, exporters]
    B --> D[Automatic instrumentation]
    C --> E[Global OpenTelemetry instance]
    E --> F[Application uses Tracing API]
    D --> G[HTTP / JDBC / messaging spans]
    F --> H[Business spans]
    G --> I[Same SDK pipeline]
    H --> I
    I --> J[OTLP exporter]
    J --> K[OpenTelemetry Collector]
```

Các trách nhiệm nên được phân định:

| Thành phần | Trách nhiệm |
|---|---|
| Java agent | Cài đặt và cấu hình SDK, tự instrument thư viện được hỗ trợ |
| OpenTelemetry API trong ứng dụng | Tạo span nghiệp vụ, thêm attributes/events và ghi nhận lỗi |
| SDK do agent quản lý | Sampling, ContextStorage, SpanProcessor và Metric/Log pipeline đã cấu hình |
| Exporter do agent quản lý | Gửi telemetry đến Collector hoặc backend theo cấu hình |

Ứng dụng không cần tạo `SdkTracerProvider`, `SdkMeterProvider`, exporter hoặc processor riêng chỉ để thêm business spans. Nếu tự tạo một SDK thứ hai, dữ liệu có thể đi qua pipeline khác, dùng Resource/sampler khác hoặc tạo hai global instances cạnh tranh.

## 2. Dependency: dùng OpenTelemetry API

Để biên dịch mã tạo span, ứng dụng cần `opentelemetry-api`. Phiên bản API nên được quản lý nhất quán với phiên bản OpenTelemetry Java agent đang triển khai.

Ví dụ Maven dependency khi đã dùng BOM:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

Với Gradle:

```kotlin
dependencies {
    implementation("io.opentelemetry:opentelemetry-api")
}
```

Trong mô hình agent sở hữu SDK, ứng dụng thường chỉ cần API để instrument thủ công. Không thêm `opentelemetry-sdk`, OTLP exporter hoặc tự dựng `SdkTracerProvider` chỉ để tạo span nghiệp vụ. Agent đã mang implementation và pipeline cần thiết.

Nếu dùng annotation instrumentation như `@WithSpan`, cần thêm artifact annotations tương thích và xác nhận agent đã bật instrumentation tương ứng. Annotation là một lựa chọn khác cho một số method; không bọc cùng một method bằng cả `@WithSpan` và span thủ công nếu chúng đại diện cho cùng operation.

## 3. Lấy OpenTelemetry instance do agent cung cấp

Java agent đăng ký `OpenTelemetry` instance vào global registry của API. Mã ứng dụng có thể lấy instance đó bằng `GlobalOpenTelemetry.get()`:

```java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer(
    "com.example.checkout",
    "2.8.0"
);
```

`GlobalOpenTelemetry.get()` trả về instance đã được cài đặt trong JVM. Khi Java agent được khởi tạo đúng, instance đó kết nối với SDK và pipeline do agent quản lý. Không gọi `GlobalOpenTelemetry.set(...)` để thay thế instance của agent.

Tên `com.example.checkout` là instrumentation scope name; `2.8.0` trong ví dụ là phiên bản của module instrumentation. Nó khác `service.version` trong Resource, vốn mô tả phiên bản service được triển khai.

### 3.1. Đưa OpenTelemetry vào Spring bằng dependency injection

Có thể đăng ký một bean facade tham chiếu đến global instance để các service nhận qua constructor:

```java
@Configuration
class OpenTelemetryApiConfiguration {
    @Bean
    OpenTelemetry openTelemetry() {
        return GlobalOpenTelemetry.get();
    }
}
```

Sau đó inject `OpenTelemetry` vào service:

```java
@Service
class CheckoutService {
    private final Tracer tracer;

    CheckoutService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.checkout");
    }
}
```

Bean trên chỉ cung cấp API facade; nó không tạo SDK hoặc exporter. Java agent được nạp trước khi `main()` của ứng dụng chạy nên global instance được cài đặt trong quá trình khởi tạo agent. Nếu ứng dụng chạy không có agent và không có SDK khác đăng ký, API có thể hoạt động ở chế độ no-op và không export spans.

### 3.2. Không tạo global instance thứ hai

Tránh các thao tác sau trong ứng dụng khi agent đã sở hữu SDK:

- Tạo `OpenTelemetrySdk.builder()` và đăng ký provider riêng cho cùng ứng dụng.
- Gọi `GlobalOpenTelemetry.set(...)` để thay thế instance do agent cài đặt.
- Tạo exporter và processor thủ công cho cùng tín hiệu chỉ để business spans được gửi.
- Shutdown provider hoặc SDK toàn cục từ một Spring bean do ứng dụng tự quản lý.

Agent quản lý vòng đời SDK theo vòng đời JVM. Ứng dụng tạo span qua API và kết thúc span; việc flush/shutdown pipeline thuộc về cơ chế quản lý của agent.

## 4. Chọn đúng ranh giới cho business span

Agent thường đã tạo span tại các ranh giới kỹ thuật. Ví dụ:

- HTTP server span cho request vào controller.
- HTTP client span cho request gọi service khác.
- JDBC span cho truy vấn database.
- Messaging producer/consumer span cho publish và xử lý message.

Ứng dụng nên bổ sung span ở ranh giới nghiệp vụ có ý nghĩa, chẳng hạn `checkout.validate`, `order.calculate-total`, `inventory.reserve` hoặc `payment.authorize`.

```mermaid
flowchart TD
    A[HTTP SERVER span from agent] --> B[checkout.validate business span]
    B --> C[order.calculate-total business span]
    C --> D[HTTP CLIENT span from agent]
    D --> E[Inventory service]
    C --> F[JDBC span from agent]
    F --> G[Database]
```

Một span nghiệp vụ nên giúp trả lời câu hỏi cụ thể: bước nào chậm, bước nào thất bại, quyết định nào được đưa ra hoặc dependency nào được gọi. Không tạo span cho mọi method nhỏ hoặc getter/setter; quá nhiều spans làm trace khó đọc và tăng chi phí telemetry.

### 4.1. Khi nào nên bổ sung span?

Nên tạo business span khi:

- Một bước nghiệp vụ có thời lượng hoặc kết quả cần quan sát riêng.
- Cần phân biệt nhiều giai đoạn bên trong một request.
- Một operation gọi nhiều dependency và cần nhóm các bước thành một đơn vị dễ đọc.
- Có một tác vụ nội bộ quan trọng mà agent không thể suy ra từ thư viện.

Không tạo span thủ công để lặp lại span HTTP, JDBC hoặc messaging mà agent đã tự tạo. Nếu cần thêm thông tin cho span kỹ thuật hiện có, có thể cân nhắc thêm attributes vào span hiện hành khi phù hợp và API/integration cho phép, thay vì tạo một span thứ hai cho cùng operation.

## 5. Tạo business span bằng Tracing API

Lấy `Tracer` một lần và tái sử dụng. Tạo span bằng `spanBuilder()`, đặt kind phù hợp và bắt đầu bằng `startSpan()`:

```java
Span span = tracer.spanBuilder("checkout.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateCheckout(command);
} finally {
    span.end();
}
```

Khi method chạy bên trong HTTP server span do agent tạo, `SpanBuilder` mặc định lấy Context hiện hành làm parent. Vì vậy `checkout.validate` trở thành span con của server span mà không cần truyền parent thủ công.

`startSpan()` tạo span nhưng không tự đặt nó thành current. `makeCurrent()` mở một Scope để các instrumentation con và các span tiếp theo nhìn thấy span mới. `Scope.close()` khôi phục context trước đó; `span.end()` kết thúc span và nên được gọi đúng một lần trong mọi đường thực thi.

### 5.1. Tên span ổn định

Tên span mô tả operation, không phải một lần gọi riêng lẻ. Dùng `payment.authorize`, không dùng `payment.authorize.order-93842`. Các giá trị thay đổi nên được cân nhắc làm attributes nếu cần và được phép.

```java
Span span = tracer.spanBuilder("payment.authorize")
    .setAttribute("payment.method", command.method())
    .setAttribute("payment.provider", "gateway-a")
    .startSpan();
```

Không đưa token, dữ liệu thẻ thanh toán, email hoặc payload vào span name/attributes. Ưu tiên semantic conventions cho HTTP, database và messaging; span nghiệp vụ dùng namespace rõ ràng và tên nhất quán.

### 5.2. Span kind

Với bước nghiệp vụ nội bộ, `SpanKind.INTERNAL` thường phù hợp. Các span HTTP client/server hoặc producer/consumer thường đã do agent tạo và cần giữ kind theo semantic conventions. Không đổi tất cả span thành `INTERNAL` hoặc tự tạo client span trùng với instrumentation tự động.

## 6. Ví dụ Spring Boot: bổ sung span cho quy trình checkout

Ví dụ sau tạo span nghiệp vụ cho bước xác thực checkout. HTTP server span và database/client spans vẫn do agent instrument:

```java
@Service
class CheckoutService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;
    private final OrderRepository orderRepository;

    CheckoutService(
        OpenTelemetry openTelemetry,
        InventoryClient inventoryClient,
        OrderRepository orderRepository
    ) {
        this.tracer = openTelemetry.getTracer("com.example.checkout", "2.8.0");
        this.inventoryClient = inventoryClient;
        this.orderRepository = orderRepository;
    }

    Order submit(CheckoutCommand command) {
        Span span = tracer.spanBuilder("checkout.submit")
            .setSpanKind(SpanKind.INTERNAL)
            .setAttribute("checkout.channel", command.channel())
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            validate(command);
            inventoryClient.reserve(command.items());
            return orderRepository.save(Order.from(command));
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Checkout submission failed");
            throw error;
        } finally {
            span.end();
        }
    }

    private void validate(CheckoutCommand command) {
        // Kiểm tra quy tắc nghiệp vụ.
    }
}
```

Trong trace, `checkout.submit` là span nghiệp vụ. Lời gọi `inventoryClient` có thể tạo HTTP client span tự động; thao tác repository có thể tạo JDBC span. Các span kỹ thuật đó trở thành con của business span khi Context được truyền đúng.

Nếu `command.channel()` là dữ liệu tự do, cần chuẩn hóa thành tập giá trị hữu hạn trước khi đưa vào attribute. Không thêm order ID hoặc customer ID làm metric attributes; nếu ID cần cho điều tra trace, phải đánh giá chính sách dữ liệu và retention trước.

## 7. Xử lý exception và status

`recordException()` ghi exception event; nó không tự đặt span status thành `ERROR`. Khi operation do span đại diện thất bại, ghi cả exception và status:

```java
try (Scope scope = span.makeCurrent()) {
    performBusinessOperation();
} catch (PaymentException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Payment operation failed");
    throw error;
} finally {
    span.end();
}
```

Đánh giá status theo kết quả cuối của operation. Nếu một bước phụ ném exception nhưng được phục hồi thành công, có thể ghi event để điều tra mà không nhất thiết đánh dấu span tổng thể là `ERROR`. Với lỗi không có exception, có thể đặt `ERROR` và ghi event/attribute giải thích an toàn.

Không ghi lại cùng một exception nhiều lần trên cùng span nếu agent hoặc instrumentation thư viện đã ghi nó. Ví dụ, HTTP client instrumentation có thể ghi lỗi trên client span; business span cha có thể chỉ cần status phù hợp với operation nghiệp vụ.

## 8. Truyền Context qua tác vụ bất đồng bộ

Khi business operation chuyển sang executor hoặc `CompletableFuture`, Context hiện hành không tự đi theo mọi thread. Capture Context chứa span nghiệp vụ và đặt nó thành current trong task:

```java
Span span = tracer.spanBuilder("report.generate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

Context spanContext = span.storeInContext(Context.current());

CompletableFuture<Report> future;
try {
    future = CompletableFuture.supplyAsync(() -> {
        try (Scope scope = spanContext.makeCurrent()) {
            return reportService.generate();
        }
    }, executor);
} catch (RuntimeException submitError) {
    span.recordException(submitError);
    span.setStatus(StatusCode.ERROR, "Report task submission failed");
    span.end();
    throw submitError;
}

return future.whenComplete((report, error) -> {
    if (error != null) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Report generation failed");
    }
    span.end();
});
```

Span được kết thúc khi future hoàn tất, thay vì kết thúc ngay sau lúc submit. Nếu dùng `Context.wrap(...)` hoặc Spring `TaskDecorator`, hãy bảo đảm wrapper bao phủ đúng executor thực sự chạy task. Với cancellation, `CompletableFuture` có thể chuyển sang trạng thái canceled trước khi mã đang chạy dừng hẳn; chọn thời điểm `span.end()` theo semantics của operation cần đo và tránh kết thúc span trong khi công việc thực tế vẫn đang chạy.

Với Reactor/WebFlux, dùng instrumentation hoặc bridge Context tương thích với Reactor Context. Không giả định ThreadLocal tự theo reactive pipeline khi scheduler đổi thread.

## 9. Kết hợp với annotation instrumentation

Một số ứng dụng dùng OpenTelemetry instrumentation annotations như `@WithSpan` để tạo span cho method. Cách này có thể đơn giản hóa các operation rõ ràng, nhưng cần xác nhận agent đã bật annotation instrumentation và artifact annotations tương thích.

Ví dụ minh họa:

```java
@WithSpan("pricing.calculate")
public Price calculate(@SpanAttribute("pricing.currency") String currency) {
    return pricingEngine.calculate(currency);
}
```

Annotation phù hợp khi method là một operation có ý nghĩa và metadata cần gắn có thể khai báo rõ. Span thủ công phù hợp khi cần điều khiển lifecycle, thêm events, links, status hoặc xử lý bất đồng bộ phức tạp.

Không dùng đồng thời `@WithSpan` và `tracer.spanBuilder(...)` để tạo hai span cho cùng một operation chỉ vì cả hai đều tiện. Nếu method đã được annotation tạo span, span thủ công bên trong nên đại diện cho một bước nghiệp vụ con khác biệt.

## 10. Sampling và exporter vẫn do agent quản lý

Business spans được tạo qua API sẽ đi vào SDK mà agent đã cấu hình. Chúng chịu ảnh hưởng của sampler hiện hành. Nếu head sampler loại trace, span nghiệp vụ có thể không được recording/export dù code đã gọi `startSpan()`.

Không giả định việc thêm business span sẽ vượt qua sampling policy. Nếu dùng tail sampling tại Collector để chọn trace theo lỗi hoặc latency, SDK phải export đủ spans cần thiết đến Collector; agent cần được cấu hình phù hợp với chiến lược sampling đó.

Các thuộc tính cấu hình như service name, OTLP endpoint, protocol và sampler thường được đặt qua environment variables hoặc system properties mà Java agent hỗ trợ. Ví dụ:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
```

Tên và khả năng hỗ trợ của thuộc tính phụ thuộc phiên bản agent. Ứng dụng chỉ bổ sung span bằng API; không cấu hình exporter riêng trong service bean.

## 11. Tránh span trùng với agent

Agent có thể tạo spans cho framework và thư viện. Trước khi thêm span thủ công, kiểm tra trace hiện tại để biết ranh giới nào đã được instrument.

| Tình huống | Cách xử lý |
|---|---|
| HTTP server span đã được agent tạo | Thêm span nghiệp vụ con trong controller/service nếu cần |
| HTTP client span đã được agent tạo | Không tạo client span thủ công quanh cùng request; thêm business span ở cấp operation nếu có ý nghĩa |
| JDBC span đã được agent tạo | Không bọc cùng câu truy vấn bằng span database thứ hai |
| Messaging producer/consumer span đã được agent tạo | Dùng span nghiệp vụ riêng cho xử lý domain, không lặp span messaging |
| Method đã dùng `@WithSpan` | Không tạo thêm span thủ công cho cùng operation |
| Một method chỉ gọi helper nhỏ | Không tạo span cho từng helper nếu không có giá trị chẩn đoán |

Span trùng thường có cùng thời gian và cùng operation, làm trace sâu hơn nhưng không cung cấp thông tin mới. Nếu cần thêm ngữ cảnh cho span hiện hành, có thể thêm attribute hoặc event vào span đó khi phù hợp thay vì tạo span lồng nhau không cần thiết.

## 12. Bảo mật và chất lượng dữ liệu

Business spans có thể chứa dữ liệu nghiệp vụ. Chỉ thêm attributes thực sự cần cho điều tra và tuân thủ chính sách dữ liệu:

- Không đưa token, mật khẩu, số thẻ hoặc payload nhạy cảm vào span.
- Không dùng ID người dùng hoặc đơn hàng làm span name.
- Giữ tên span ổn định để backend nhóm được cùng operation.
- Dùng semantic conventions cho thuộc tính chuẩn.
- Tránh attributes có cardinality cao nếu không có lý do rõ ràng.
- Ghi status và exception đúng với kết quả cuối của operation.
- Kết thúc span và đóng Scope trong mọi đường thực thi.

Resource do agent cấu hình nên dùng chung cho traces, metrics và logs. Business spans không tự tạo Resource mới; chúng thừa hưởng Resource của SDK đang quản lý.

## 13. Kiểm tra khi chạy ứng dụng

Một quy trình kiểm tra thực tế:

1. Xác nhận JVM được khởi chạy với đúng Java agent JAR và agent version dự kiến.
2. Xác nhận `OTEL_SERVICE_NAME`, endpoint, protocol và sampler được agent nhận.
3. Gửi request vào service và tìm server span do agent tạo.
4. Kiểm tra business span xuất hiện bên dưới server span với parent đúng.
5. Kiểm tra HTTP client/JDBC/messaging spans vẫn do agent tạo và là con của business span phù hợp.
6. Tạo request lỗi để xác nhận exception event và status được ghi nhận đúng.
7. Thử async task để xác nhận trace ID và parent context được truyền qua executor.
8. Kiểm tra không có span trùng hoặc hai bộ Resource/provider.
9. Xác nhận Collector/backend nhận spans theo sampling policy.

## 14. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Business span không xuất hiện | Agent không cài global instance, API ở chế độ no-op hoặc sampler drop trace | Kiểm tra agent startup, API version và sampling |
| Business span là root span | Context hiện hành không chứa server/parent span | Kiểm tra instrumentation HTTP và `makeCurrent()` |
| Span không được gửi đến Collector | Agent exporter/endpoint/protocol sai hoặc trace bị sample out | Kiểm tra cấu hình agent và exporter logs |
| Có hai span cho cùng HTTP/DB operation | Agent và code thủ công cùng instrument | Bỏ span thủ công trùng, giữ business span ở cấp phù hợp |
| Resource của business span khác traces tự động | Ứng dụng tạo SDK/provider thứ hai | Dùng global instance của agent, bỏ SDK riêng |
| Async span bị đứt | Context không được capture/restore qua executor | Dùng Context wrapper hoặc integration tương thích |
| Span kết thúc quá sớm | Gọi `end()` ngay sau khi submit async task | Kết thúc khi operation thực sự hoàn tất |
| Exception event bị lặp | Nhiều tầng cùng ghi cùng throwable | Chọn đúng span chịu trách nhiệm ghi nhận |

## 15. Quy trình triển khai trong Spring Boot

1. Cài OpenTelemetry Java agent ở JVM startup và cấu hình agent làm chủ SDK.
2. Thêm `opentelemetry-api` với phiên bản tương thích; không tự thêm SDK/exporter cho cùng pipeline.
3. Lấy instance qua `GlobalOpenTelemetry.get()` và cung cấp cho Spring qua bean nếu cần dependency injection.
4. Tạo `Tracer` một lần với instrumentation scope name/version ổn định.
5. Chọn operation nghiệp vụ có giá trị chẩn đoán và tạo span với tên ổn định.
6. Dùng Context hiện hành làm parent; gọi `makeCurrent()` khi instrumentation con cần thấy span mới.
7. Ghi attributes/events/status và exception phù hợp; luôn đóng Scope và kết thúc span.
8. Capture/restore Context và giữ span mở đúng vòng đời với tác vụ async.
9. Tránh tạo span trùng với HTTP/JDBC/messaging instrumentation hoặc `@WithSpan`.
10. Kiểm tra trace thực tế, Resource, sampling và OTLP export tại Collector/backend.

## 16. Những điểm cần ghi nhớ

- Java agent sở hữu SDK, Resource, sampler, processors và exporters; ứng dụng dùng API để bổ sung business spans.
- Dùng `opentelemetry-api` và `GlobalOpenTelemetry.get()` để lấy instance do agent cài đặt.
- Không tạo `SdkTracerProvider`, exporter hoặc global instance thứ hai khi agent đã quản lý pipeline.
- Business spans nên mô tả ranh giới nghiệp vụ mà instrumentation tự động không thể hiểu.
- Parent context hiện hành giúp business span trở thành con của HTTP/server span do agent tạo.
- `startSpan()` không tự đặt span thành current; dùng `makeCurrent()` và đóng Scope.
- Ghi exception/status theo kết quả cuối của operation và gọi `end()` đúng một lần.
- Capture Context và giữ span mở đến khi async operation thực sự hoàn tất.
- Tránh lặp spans mà agent hoặc `@WithSpan` đã tạo cho cùng operation.
- Sampling và export vẫn theo cấu hình của agent; business spans không có pipeline riêng.
