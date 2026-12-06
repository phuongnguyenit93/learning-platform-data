# GlobalOpenTelemetry, truyền phụ thuộc và quyền sở hữu SDK

Một ứng dụng Java/Spring Boot có thể tạo telemetry bằng nhiều thành phần: Java Agent instrument HTTP và JDBC, thư viện nghiệp vụ tạo span thủ công, Micrometer ghi metrics, còn logging framework ghi các sự kiện vận hành. Để những thành phần này cùng dùng một cấu hình OpenTelemetry, ứng dụng cần một điểm khởi tạo rõ ràng và một cách cung cấp API quan sát nhất quán.

OpenTelemetry Java cung cấp `GlobalOpenTelemetry` để truy cập một đối tượng OpenTelemetry dùng chung trong phạm vi tiến trình/classloader. Đây là lựa chọn tiện lợi cho thư viện hoặc instrumentation cần tìm API toàn cục mà không nhận tham số từ ứng dụng. Với mã ứng dụng, **dependency injection (DI)** thường giúp thể hiện rõ thành phần nào phụ thuộc vào telemetry, đồng thời làm rõ ai khởi tạo và ai đóng SDK.

Quyền sở hữu SDK là quyết định kiến trúc quan trọng. Một thành phần phải chịu trách nhiệm tạo cấu hình, đăng ký SDK, cung cấp nó cho các thành phần khác và đóng nó khi ứng dụng dừng. Nếu Java Agent hoặc Spring Boot autoconfiguration đã quản lý SDK, ứng dụng nên sử dụng instance được cung cấp. Nếu ứng dụng tự cấu hình SDK, composition root của ứng dụng phải giữ quyền sở hữu vòng đời đó.

## 1. Phân biệt API, SDK và đối tượng toàn cục

OpenTelemetry Java tách API khỏi SDK:

- **OpenTelemetry API** cung cấp các interface mà mã ứng dụng và thư viện sử dụng, chẳng hạn `OpenTelemetry`, `Tracer`, `Meter` và API context.
- **OpenTelemetry SDK** triển khai các API đó, quản lý provider, sampler, processor, reader, exporter và Resource.
- **GlobalOpenTelemetry** cung cấp điểm truy cập tĩnh tới một đối tượng `OpenTelemetry` được đăng ký dùng chung.

Mã nghiệp vụ thường chỉ cần API. Ví dụ, một service cần `Tracer` để tạo span, nhưng không cần biết span được gửi qua OTLP/gRPC, sampler đang dùng là gì hoặc Collector nằm ở đâu. Những quyết định đó thuộc cấu hình SDK tại tầng khởi tạo ứng dụng.

```mermaid
flowchart TD
    A[Application composition root] --> B[OpenTelemetry SDK]
    B --> C[TracerProvider]
    B --> D[MeterProvider]
    B --> E[LoggerProvider nếu dùng OTel Logs]
    C --> F[Span processors / sampler]
    D --> G[Metric readers]
    E --> H[Log processors]
    F --> I[Exporters]
    G --> I
    H --> I
    B --> J[OpenTelemetry API]
    J --> K[Application services / libraries]
```

Sơ đồ thể hiện ứng dụng khởi tạo SDK một lần, sau đó cung cấp API cho các thành phần sử dụng. Mỗi tín hiệu có provider và pipeline riêng, nhưng có thể dùng chung Resource, propagators và cấu hình endpoint.

## 2. GlobalOpenTelemetry là gì?

`GlobalOpenTelemetry` là registry tĩnh trong OpenTelemetry API. Khi SDK hoặc một thành phần tích hợp đăng ký instance toàn cục, mã có thể gọi:

```java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer("com.example.orders");
```

Các thư viện instrumentation có thể dùng cách này để lấy API mà không buộc mọi lời gọi phải truyền đối tượng `OpenTelemetry` qua constructor. Java Agent cũng có thể cung cấp OpenTelemetry instance đã được cấu hình để instrumentation và ứng dụng truy cập.

Nếu chưa có instance thực được đăng ký, API toàn cục có thể cung cấp implementation no-op. Khi đó, lời gọi tạo span hoặc metric vẫn có thể chạy nhưng không tạo dữ liệu được xuất. Vì vậy, thứ tự khởi tạo rất quan trọng: SDK hoặc agent phải sẵn sàng trước khi thành phần ứng dụng lấy và giữ tham chiếu toàn cục.

### Đăng ký SDK toàn cục

Khi ứng dụng tự sở hữu SDK và thực sự cần global API, có thể đăng ký SDK trong composition root:

```java
OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setPropagators(
        ContextPropagators.create(W3CTraceContextPropagator.getInstance()))
    .buildAndRegisterGlobal();
```

Đây là ví dụ rút gọn; `tracerProvider` và `meterProvider` phải được cấu hình với Resource, sampler, processor/reader và exporter phù hợp. Logger provider có thể được bổ sung nếu ứng dụng dùng OpenTelemetry Logs SDK và phiên bản thư viện đang hỗ trợ API đó.

`buildAndRegisterGlobal()` vừa tạo SDK vừa đăng ký nó làm instance toàn cục. Việc đăng ký global được thiết kế cho một lần khởi tạo. Nếu một agent, starter hoặc đoạn mã khác đã đăng ký instance, cố gắng đăng ký thêm có thể gây lỗi hoặc tạo xung đột về quyền sở hữu. Không dùng cách này như một thao tác thay thế SDK đang chạy.

### Thời điểm gọi GlobalOpenTelemetry.get()

Không nên gọi `GlobalOpenTelemetry.get()` trong static initializer của class được nạp rất sớm nếu chưa chắc SDK đã được đăng ký. Một số thư viện có thể giữ lại tham chiếu no-op lấy được trước khi agent hoặc cấu hình ứng dụng hoàn tất. Cách an toàn là để tầng khởi tạo quyết định thời điểm tạo SDK, sau đó mới khởi động các thành phần phụ thuộc vào telemetry.

Không nên để từng thư viện tự đăng ký global SDK. Thư viện chỉ nên sử dụng API được ứng dụng cung cấp hoặc truy cập global API theo quy ước tích hợp của nó. Việc chọn sampler, endpoint, exporter, Resource và shutdown phải thuộc về ứng dụng hoặc nền tảng chịu trách nhiệm vận hành tiến trình.

## 3. Truyền phụ thuộc bằng dependency injection

Dependency injection làm rõ quan hệ giữa thành phần nghiệp vụ và OpenTelemetry. Thay vì gọi static global ở bất kỳ đâu, lớp nhận `OpenTelemetry`, `Tracer`, `Meter` hoặc một abstraction nhỏ qua constructor. Khi đó, dependency có thể được nhìn thấy ngay trong cấu trúc lớp, thay thế bằng implementation thử nghiệm và quản lý tập trung.

Ví dụ, một service nhận `Tracer` qua constructor:

```java
public final class OrderService {
    private final Tracer tracer;

    public OrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    public Order createOrder(OrderRequest request) {
        Span span = tracer.spanBuilder("order.create").startSpan();
        try (Scope scope = span.makeCurrent()) {
            return persistOrder(request);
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

`OrderService` không biết SDK được tạo bởi Java Agent, Spring Boot starter hay cấu hình thủ công. Nó chỉ phụ thuộc vào `Tracer`. Điều này giúp lớp nghiệp vụ dễ kiểm thử và tránh phụ thuộc trực tiếp vào chi tiết xuất telemetry.

Nếu lớp cần tạo nhiều loại telemetry, có thể nhận các API tương ứng:

```java
public final class CheckoutTelemetry {
    private final Tracer tracer;
    private final LongCounter checkoutCounter;
    private final LongHistogram checkoutDuration;

    public CheckoutTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.checkout");

        Meter meter = openTelemetry.getMeter("com.example.checkout");
        this.checkoutCounter = meter.counterBuilder("checkout.completed")
            .setDescription("Completed checkout operations")
            .build();
        this.checkoutDuration = meter.histogramBuilder("checkout.duration")
            .ofLongs()
            .setUnit("ms")
            .build();
    }
}
```

Đoạn mã minh họa API metrics và tracing trong cùng một đối tượng. Trong code thực tế, cần chọn kiểu instrument, đơn vị và semantic attributes theo mục đích đo; không ghi các giá trị định danh request thành metric attributes có cardinality cao.

### Truyền OpenTelemetry hay truyền Tracer/Meter?

Có hai lựa chọn phổ biến:

- Truyền `OpenTelemetry` khi thành phần cần tạo nhiều loại instrument hoặc cần lấy tracer/meter theo tên instrumentation scope.
- Truyền `Tracer`, `Meter` hoặc một facade hẹp khi thành phần chỉ cần một năng lực cụ thể.

Truyền interface hẹp giúp lớp nghiệp vụ ít phụ thuộc hơn. Truyền `OpenTelemetry` giúp giảm số dependency và phù hợp với factory hoặc thành phần tạo nhiều instrument. Không nên truyền `OpenTelemetrySdk` vào mọi lớp nghiệp vụ vì lớp đó không cần quyền cấu hình hay đóng provider.

## 4. Composition root là nơi sở hữu SDK

Composition root là điểm tập trung khởi tạo và kết nối các thành phần của ứng dụng. Trong ứng dụng Spring Boot, Spring application context và các cấu hình `@Configuration` thường đảm nhiệm vai trò này. Trong ứng dụng Java thuần, đó có thể là lớp `main`, factory khởi động hoặc module bootstrap.

Composition root nên chịu trách nhiệm:

1. Chọn nguồn SDK: Java Agent, starter/autoconfiguration hay tự cấu hình.
2. Thiết lập Resource, sampler, propagators và pipeline traces/metrics/logs.
3. Tạo một instance OpenTelemetry dùng chung cho ứng dụng.
4. Cung cấp `OpenTelemetry`, `Tracer` hoặc `Meter` cho các thành phần qua DI.
5. Đóng hoặc shutdown SDK khi tiến trình dừng, sau khi các thành phần ứng dụng đã ngừng tạo telemetry.

Các thư viện nghiệp vụ không nên tự tạo `SdkTracerProvider`, `SdkMeterProvider` hoặc exporter riêng cho mỗi lớp. Làm như vậy khiến cấu hình phân tán, Resource không nhất quán, số lượng exporter tăng và việc shutdown khó kiểm soát.

## 5. Cấu hình OpenTelemetry như một bean trong Spring Boot

Nếu ứng dụng tự quản lý SDK, có thể đăng ký một bean `OpenTelemetrySdk` hoặc `OpenTelemetry` trong Spring context rồi inject vào các thành phần khác. Ví dụ dưới đây minh họa cấu trúc, với các provider đã được tạo bởi factory cấu hình tương ứng:

```java
@Configuration
public class ObservabilityConfiguration {

    @Bean(destroyMethod = "close")
    public OpenTelemetrySdk openTelemetrySdk() {
        SdkTracerProvider tracerProvider = createTracerProvider();
        SdkMeterProvider meterProvider = createMeterProvider();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setMeterProvider(meterProvider)
            .setPropagators(
                ContextPropagators.create(
                    W3CTraceContextPropagator.getInstance()))
            .build();
    }

    @Bean
    public Tracer orderTracer(OpenTelemetry openTelemetry) {
        return openTelemetry.getTracer("com.example.orders", "1.0.0");
    }
}
```

Đây là khung cấu hình; `createTracerProvider()` và `createMeterProvider()` đại diện cho factory của dự án, không phải method có sẵn của OpenTelemetry. Spring quản lý bean và gọi `close()` khi context đóng nếu SDK được tạo và sở hữu tại bean đó. Cần bảo đảm provider được tạo trong factory thuộc về SDK này và không bị đóng bởi một bean khác.

Nếu ứng dụng dùng starter hoặc autoconfiguration đã cung cấp bean `OpenTelemetry`, hãy inject bean đó thay vì khai báo thêm một SDK mới. Tránh tạo hai bean cạnh tranh cùng loại hoặc vừa để starter quản lý SDK vừa tự đăng ký global SDK. Cấu hình cụ thể của starter phụ thuộc phiên bản và cách tích hợp được dự án lựa chọn.

## 6. Quyền sở hữu SDK khi dùng Java Agent

OpenTelemetry Java Agent là một lựa chọn phổ biến để instrument ứng dụng mà không sửa nhiều mã nguồn. Agent khởi tạo và quản lý SDK, thiết lập instrumentation, Resource, sampler, propagators và exporters theo cấu hình lúc chạy. Trong mô hình này, agent là chủ sở hữu SDK.

Ứng dụng có thể dùng API toàn cục do agent cung cấp hoặc nhận API qua cơ chế tích hợp của framework. Nếu dùng DI, cấu hình ứng dụng có thể lấy OpenTelemetry instance đã được agent đăng ký rồi cung cấp nó như một dependency. Cần bảo đảm không tạo SDK thứ hai chỉ để lấy một `Tracer` hoặc thêm một exporter.

Khi agent đã quản lý SDK:

- Cấu hình endpoint, protocol, Resource và sampling theo cơ chế của agent.
- Dùng `GlobalOpenTelemetry.get()` sau khi agent đã khởi tạo nếu cần global API.
- Không gọi `buildAndRegisterGlobal()` để thay thế instance của agent.
- Không tự đóng provider hoặc global instance do agent sở hữu.
- Nếu cần instrumentation thủ công, lấy `Tracer` từ instance hiện có và tạo span bổ sung.

Nếu cần tùy biến sâu mà agent không hỗ trợ, hãy kiểm tra extension hoặc cơ chế cấu hình chính thức trước khi cân nhắc thay đổi kiến trúc. Hai SDK cùng instrument một thư viện có thể tạo span trùng, hai trace không liên kết hoặc telemetry bị xuất hai lần.

## 7. Quyền sở hữu SDK khi dùng Spring Boot starter hoặc autoconfiguration

Một starter hoặc module autoconfiguration có thể tạo các bean provider và exporter dựa trên cấu hình ứng dụng. Khi đó, Spring context quản lý các bean được cấu hình, còn module tích hợp chịu trách nhiệm wiring các thành phần cần thiết.

Trong mô hình này, cần xác định rõ bean nào là nguồn OpenTelemetry chính. Các service nên inject `OpenTelemetry` hoặc API hẹp do cấu hình cung cấp. Không nên tự tạo `SdkTracerProvider` mới trong từng `@Configuration` chỉ vì cần một tracer riêng; hãy gọi `getTracer()` trên instance được quản lý.

Khi thay đổi cấu hình, kiểm tra thứ tự khởi tạo bean và điều kiện auto-configuration. Một bean tùy chỉnh có thể làm auto-configuration lùi lại hoặc tạo hai registry nếu điều kiện không khớp. Dùng đúng extension point của starter và xác minh các provider cùng Resource được chia sẻ theo thiết kế.

## 8. Vòng đời, flush và shutdown

SDK có các thành phần giữ dữ liệu tạm thời, chẳng hạn batch span processor hoặc periodic metric reader. Khi ứng dụng dừng, cần ngừng nhận công việc mới, cho các request đang xử lý kết thúc, flush dữ liệu còn trong hàng đợi và shutdown các provider.

Với SDK do ứng dụng tự sở hữu, chủ sở hữu cần gọi `forceFlush()` khi cần bảo đảm dữ liệu đang chờ được đẩy đi và gọi `close()`/`shutdown()` theo API của phiên bản SDK. `OpenTelemetrySdk.close()` đóng các thành phần SDK mà instance sở hữu; nếu quản lý provider riêng, phải hiểu rõ quan hệ sở hữu để không đóng hai lần hoặc bỏ sót provider.

Một trình tự shutdown phù hợp thường là:

1. Ngừng nhận request hoặc công việc mới.
2. Chờ các request và tác vụ đang chạy kết thúc trong giới hạn thời gian cho phép.
3. Flush traces, metrics và logs nếu pipeline đang giữ dữ liệu chờ gửi.
4. Đóng SDK/provider và giải phóng exporter, scheduler hoặc tài nguyên mạng.
5. Kết thúc tiến trình trước khi hết termination grace period của nền tảng.

Trong Spring Boot, bean lifecycle và `destroyMethod` có thể quản lý bước đóng SDK. Không để từng service bean tự gọi shutdown vì các service chỉ là consumer của API. Nếu dùng Java Agent hoặc starter sở hữu SDK, để thành phần đó quản lý shutdown; ứng dụng không nên đóng instance toàn cục.

Flush không bảo đảm giao nhận tuyệt đối. Nếu Collector hoặc backend không thể nhận dữ liệu, timeout và giới hạn hàng đợi vẫn có thể khiến telemetry bị loại. Cần đặt thời gian shutdown phù hợp và quan sát lỗi export để hiểu giới hạn thực tế.

## 9. Kiểm thử khi dùng global API và DI

Global state có thể làm các bài kiểm thử ảnh hưởng lẫn nhau. Một test đăng ký global SDK có thể khiến test khác nhận nhầm instance, hoặc một test giữ tham chiếu tới no-op API được lấy trước khi SDK được thiết lập. Vì vậy, unit test thường nên truyền `Tracer`/`OpenTelemetry` vào đối tượng cần kiểm thử thay vì phụ thuộc `GlobalOpenTelemetry`.

Một số cách tổ chức kiểm thử:

- **Unit test nghiệp vụ:** truyền API no-op hoặc một implementation kiểm thử phù hợp qua constructor; tập trung kiểm tra kết quả nghiệp vụ.
- **Test tạo span:** dùng SDK test/in-memory exporter hoặc exporter kiểm thử để kiểm tra tên span, attributes, status và quan hệ cha-con.
- **Test Spring context:** khởi tạo application context và xác nhận chỉ có một nguồn `OpenTelemetry` chính, các bean nhận cùng instance.
- **Integration test:** gửi telemetry tới Collector thử nghiệm hoặc endpoint giả lập để kiểm tra Resource, propagation và export.
- **Test shutdown:** xác nhận provider được flush/đóng theo vòng đời context và không còn thread/exporter chạy ngoài ý muốn.

Nếu một test bắt buộc đăng ký global SDK, hãy cô lập nó, kiểm soát thứ tự khởi tạo và dùng cơ chế reset dành riêng cho test nếu phiên bản API cung cấp. Không dùng reset global trong ứng dụng production. Cách tốt hơn cho phần lớn mã nghiệp vụ vẫn là DI vì test có thể tạo đối tượng với dependency riêng mà không thay đổi trạng thái toàn cục.

## 10. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Gọi `GlobalOpenTelemetry.get()` quá sớm | Thành phần có thể giữ API no-op trước khi SDK sẵn sàng | Khởi tạo SDK/agent trước khi tạo thành phần phụ thuộc; ưu tiên DI |
| Nhiều nơi gọi `buildAndRegisterGlobal()` | Xung đột đăng ký hoặc nhiều cấu hình SDK cạnh tranh | Chỉ composition root hoặc nền tảng được chọn sở hữu đăng ký global |
| Java Agent và ứng dụng cùng tạo SDK | Span trùng, trace rời rạc hoặc dữ liệu xuất hai lần | Chọn một chủ sở hữu SDK và dùng lại instance của nó |
| Thư viện tự tạo exporter/provider | Cấu hình phân tán, Resource không thống nhất, khó shutdown | Để ứng dụng cấu hình SDK; thư viện nhận API qua DI hoặc global theo hợp đồng |
| Truyền `OpenTelemetrySdk` khắp mã nghiệp vụ | Các lớp phụ thuộc chi tiết cấu hình và có thể can thiệp lifecycle | Truyền `OpenTelemetry`, `Tracer`, `Meter` hoặc facade hẹp |
| Consumer tự đóng SDK | Các thành phần khác mất telemetry hoặc exporter bị đóng sớm | Chỉ chủ sở hữu SDK được shutdown |
| Test thay đổi global state | Test phụ thuộc thứ tự và khó chạy song song | Dùng DI và SDK kiểm thử riêng; cô lập test cần global |
| Khởi tạo SDK theo từng request | Tốn tài nguyên, tạo nhiều pipeline và mất tính nhất quán | Khởi tạo một lần theo vòng đời ứng dụng |

Một vấn đề khác là nhầm lẫn giữa DI và context propagation. Inject cùng một `Tracer` vào các service không tự động truyền span hiện tại qua HTTP, message broker hoặc thread pool. Propagation cần instrumentation inject/extract metadata; tác vụ bất đồng bộ cần context được truyền đúng cách. DI cung cấp đối tượng API, còn context xác định span nào đang có hiệu lực tại thời điểm thao tác.

## 11. Chọn mô hình sở hữu cho ứng dụng Java/Spring Boot

Có thể dùng các câu hỏi sau để xác định mô hình phù hợp:

| Tình huống | Chủ sở hữu SDK | Cách ứng dụng lấy API |
|---|---|---|
| Chạy với OpenTelemetry Java Agent | Java Agent | Global API hoặc bean/facade được tích hợp |
| Dùng starter/autoconfiguration quản lý provider | Starter/application context theo hợp đồng tích hợp | Inject bean `OpenTelemetry`, `Tracer` hoặc `Meter` |
| Tự cấu hình SDK trong Spring Boot | Bean cấu hình tại composition root | Constructor injection |
| Ứng dụng Java thuần | Bootstrap/main module | Truyền dependency khi tạo object graph |
| Thư viện dùng chung nhiều ứng dụng | Ứng dụng tích hợp sở hữu SDK | Nhận API từ ứng dụng; không tự đăng ký global |

Đối với một dịch vụ Spring Boot mới, DI thường là lựa chọn rõ ràng: cấu hình OpenTelemetry ở application context, cung cấp `Tracer` hoặc `OpenTelemetry` cho service, rồi để context đóng SDK khi ứng dụng dừng. Nếu triển khai bằng Java Agent, agent là chủ sở hữu và ứng dụng chỉ dùng instance được cung cấp. Global API phù hợp khi cần tương thích với thư viện hoặc instrumentation không thể nhận dependency qua constructor.

## 12. Quy trình xác minh quyền sở hữu SDK

Trước khi đưa cấu hình vào production, hãy xác minh các điểm sau:

1. Xác định SDK được tạo bởi Java Agent, starter/autoconfiguration hay code ứng dụng.
2. Tìm nơi duy nhất đăng ký `GlobalOpenTelemetry` nếu hệ thống sử dụng global API.
3. Xác nhận các service nhận cùng instance OpenTelemetry hoặc các API con được tạo từ cùng provider.
4. Kiểm tra `Tracer`, `Meter` và logger instrumentation scope có tên ổn định, phù hợp với module tạo telemetry.
5. Tạo request thử nghiệm và xác nhận span, metrics hoặc logs đi tới đúng exporter/Collector.
6. Kiểm tra Resource và propagators được cấu hình trên cùng SDK mà các thành phần đang dùng.
7. Dừng application context hoặc tiến trình và xác nhận chỉ chủ sở hữu SDK thực hiện flush/shutdown.
8. Chạy test song song để phát hiện phụ thuộc vào global state hoặc thứ tự khởi tạo.

Nếu telemetry không xuất hiện, kiểm tra xem thành phần đang dùng API của SDK thật hay no-op instance, sau đó kiểm tra provider, sampler, processor/reader và exporter. Nếu telemetry xuất hiện hai lần, rà soát các điểm khởi tạo SDK, Java Agent, starter và registry exporter. Nếu trace bị tách khi chuyển thread hoặc qua dịch vụ, kiểm tra context propagation riêng; thay đổi cách inject `Tracer` không tự giải quyết lỗi propagation.

## 13. Nguyên tắc thiết kế

Một tiến trình nên có một chủ sở hữu rõ ràng cho SDK và vòng đời của nó. Ứng dụng quyết định SDK được tạo thủ công hay do agent/starter quản lý; các thành phần nghiệp vụ nhận API cần thiết qua DI; thư viện không tự cấu hình exporter hoặc đóng SDK của ứng dụng. Chỉ dùng `GlobalOpenTelemetry` khi cần điểm truy cập dùng chung hoặc tương thích với thư viện, và bảo đảm đăng ký xảy ra trước khi consumer lấy tham chiếu.

Khi quyền sở hữu, khởi tạo và shutdown được tập trung, cấu hình Resource, sampler, propagators và exporters có thể nhất quán trên toàn ứng dụng. Mã nghiệp vụ vẫn tập trung vào thao tác cần quan sát, còn tầng bootstrap chịu trách nhiệm kết nối telemetry với OpenTelemetry Collector để phục vụ chẩn đoán xuyên dịch vụ.
