# Truyền OpenTelemetry hoặc Tracer/Meter bằng phụ thuộc tường minh

Một thư viện Java có thể tạo spans và metrics để mô tả hoạt động bên trong mà ứng dụng sử dụng thư viện không cần biết chi tiết triển khai. Để làm được điều đó mà vẫn giữ quyền cấu hình telemetry ở ứng dụng chủ, thư viện nên nhận `OpenTelemetry`, `Tracer` hoặc `Meter` thông qua constructor hay factory. Cách truyền phụ thuộc tường minh giúp thư viện dùng đúng SDK, Resource, sampler và exporter mà ứng dụng đã cấu hình.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot có thể kết hợp instrumentation tự động với telemetry do thư viện tự phát. Bài này trình bày cách thiết kế API instrumentation cho thư viện, lựa chọn giữa nhận `OpenTelemetry` và nhận trực tiếp `Tracer`/`Meter`, cách dùng OpenTelemetry API mà không phụ thuộc SDK, tích hợp tại composition root của Spring Boot, kiểm thử và quản lý Context/lifecycle.

## 1. Vì sao thư viện nên nhận telemetry qua dependency?

Một thư viện thường được dùng trong nhiều ứng dụng và môi trường khác nhau. Ứng dụng chủ có thể chạy với Java agent, Spring Boot starter, SDK tự cấu hình hoặc chế độ không bật telemetry. Nếu thư viện tự khởi tạo SDK hoặc tự chọn exporter, nó sẽ chiếm quyền quyết định vốn thuộc về ứng dụng.

Truyền dependency tường minh tạo ra ranh giới rõ ràng:

- Ứng dụng quyết định SDK, Resource, sampling, processors và exporters.
- Thư viện chỉ nhận API cần thiết để tạo span, ghi measurement hoặc phát log.
- Cùng một SDK instance có thể nhận telemetry từ instrumentation tự động và instrumentation thủ công.
- Kiểm thử có thể thay dependency bằng implementation no-op hoặc SDK test trong phạm vi test.
- Thư viện có thể được tái sử dụng mà không cần biết Collector endpoint hay backend.

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Composition root]
    B --> C[OpenTelemetry instance]
    C --> D[Tracer and Meter]
    D --> E[Library instrumentation]
    E --> F[Business spans and measurements]
    C --> G[SDK configured by application]
    G --> H[Sampler / processors / exporters]
    H --> I[OpenTelemetry Collector]
```

Thư viện không nên quyết định gửi dữ liệu đến đâu. Nó chỉ mô tả hoạt động; SDK do ứng dụng sở hữu sẽ áp dụng chính sách chung cho toàn tiến trình.

## 2. Dùng OpenTelemetry API làm dependency của thư viện

Thư viện instrumentation thường chỉ cần `opentelemetry-api` để sử dụng `OpenTelemetry`, `Tracer`, `Meter`, `Span`, `Context` và các instrument types. Không cần đưa `opentelemetry-sdk` hoặc OTLP exporter vào dependency runtime của thư viện.

Ví dụ Maven:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

Ví dụ Gradle:

```kotlin
dependencies {
    api("io.opentelemetry:opentelemetry-api")
}
```

Nếu OpenTelemetry API xuất hiện trong public constructor hoặc public method signature của thư viện, khai báo dependency theo cách phù hợp với mô hình publication của dự án để consumer có thể biên dịch. Dùng BOM hoặc dependency constraints ở build của ứng dụng để giữ các phiên bản OpenTelemetry API tương thích giữa thư viện và ứng dụng.

Không thêm các dependency sau vào runtime của thư viện chỉ để phát telemetry:

- `opentelemetry-sdk` để tự tạo provider.
- OTLP exporter để tự gửi dữ liệu.
- SpanProcessor hoặc MetricReader để tự quản lý pipeline.
- Java agent artifact để thư viện tự cài agent vào JVM.

Các thành phần SDK/exporter có thể cần trong module kiểm thử, nhưng không nên trở thành yêu cầu runtime của thư viện chỉ vì nó có instrumentation API.

## 3. Lựa chọn dependency: OpenTelemetry hay Tracer/Meter?

Có hai cách thiết kế phổ biến. Chọn theo phạm vi trách nhiệm và độ rộng API mà component cần.

| Cách truyền | Khi phù hợp | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Truyền `OpenTelemetry` | Component cần cả traces, metrics, propagators hoặc nhiều API telemetry | Một dependency facade, dễ mở rộng khi component cần thêm tín hiệu | Component có quyền truy cập rộng hơn mức cần thiết |
| Truyền `Tracer` | Component chỉ tạo spans | API hẹp, thể hiện rõ component chỉ cần tracing | Caller phải tạo đúng Tracer và scope name |
| Truyền `Meter` | Component chỉ ghi metrics | API hẹp, dễ test và phân chia trách nhiệm | Caller phải tạo Meter với scope phù hợp |
| Truyền cả `Tracer` và `Meter` | Component cần traces và metrics nhưng không cần phần còn lại của OpenTelemetry | Chỉ cấp đúng capability cần thiết | Constructor có thêm tham số |

Một quy tắc thực tế: public instrumentation factory ở cấp thư viện có thể nhận `OpenTelemetry`, sau đó tạo `Tracer` và `Meter` nội bộ; các component nhỏ hơn có thể nhận trực tiếp `Tracer` hoặc `Meter`. Tránh truyền một facade rộng chỉ vì tiện nếu component chỉ cần một API nhỏ.

## 4. Nhận OpenTelemetry qua constructor

Ví dụ một thư viện catalog cần tạo span và metric khi tra cứu sản phẩm:

```java
public final class CatalogInstrumentation {
    private final Tracer tracer;
    private final LongCounter lookups;
    private final DoubleHistogram lookupDuration;

    public CatalogInstrumentation(OpenTelemetry openTelemetry) {
        Objects.requireNonNull(openTelemetry, "openTelemetry");

        this.tracer = openTelemetry.getTracer(
            "com.example.catalog.instrumentation",
            "1.4.0"
        );

        Meter meter = openTelemetry.getMeter(
            "com.example.catalog.instrumentation",
            "1.4.0"
        );

        this.lookups = meter.counterBuilder("catalog.lookups")
            .setDescription("Số lần tra cứu sản phẩm")
            .setUnit("{lookup}")
            .build();

        this.lookupDuration = meter.histogramBuilder("catalog.lookup.duration")
            .setDescription("Thời lượng tra cứu sản phẩm")
            .setUnit("s")
            .build();
    }
}
```

Constructor nhận facade `OpenTelemetry` do ứng dụng cung cấp. Thư viện tạo các API instrument một lần và giữ lại để tái sử dụng; không tạo Tracer, Meter hoặc instrument mới cho từng request.

### 4.1. Instrumentation scope

Tên `com.example.catalog.instrumentation` xác định instrumentation scope của thư viện. Version `1.4.0` mô tả phiên bản instrumentation/module đang phát telemetry, không phải `service.version` của ứng dụng sử dụng thư viện.

Scope name nên ổn định qua các lần gọi. Không tạo scope name từ request ID, tenant ID hoặc class instance. Nếu thư viện có các module instrumentation độc lập, mỗi module có thể dùng scope name riêng để người vận hành phân biệt nguồn tạo telemetry.

### 4.2. Không lưu OpenTelemetry theo request

`OpenTelemetry`, `Tracer`, `Meter` và các instruments thường là dependency dùng chung, có thể giữ trong singleton/service instance. Không lưu `Span`, `Scope` hoặc Context request-specific vào field dùng chung. Span và Scope thuộc một operation cụ thể và cần được đóng theo đúng vòng đời.

## 5. Nhận Tracer hoặc Meter trực tiếp

Nếu component chỉ cần tracing, truyền `Tracer` giúp thể hiện dependency hẹp:

```java
public final class CatalogLookup {
    private final Tracer tracer;

    public CatalogLookup(Tracer tracer) {
        this.tracer = Objects.requireNonNull(tracer, "tracer");
    }

    public Product find(String productCode) {
        Span span = tracer.spanBuilder("catalog.product.find").startSpan();
        try (Scope scope = span.makeCurrent()) {
            return loadProduct(productCode);
        } finally {
            span.end();
        }
    }

    private Product loadProduct(String productCode) {
        // Logic truy xuất sản phẩm.
        return null;
    }
}
```

Caller chịu trách nhiệm tạo Tracer với instrumentation scope name/version phù hợp:

```java
Tracer tracer = openTelemetry.getTracer(
    "com.example.catalog.instrumentation",
    "1.4.0"
);
CatalogLookup lookup = new CatalogLookup(tracer);
```

Nếu component chỉ cần metrics, có thể truyền `Meter` tương tự:

```java
public final class QueueMetrics {
    private final LongUpDownCounter inFlight;

    public QueueMetrics(Meter meter) {
        this.inFlight = meter.upDownCounterBuilder("catalog.queue.in_flight")
            .setDescription("Số tác vụ đang được xử lý")
            .setUnit("{task}")
            .build();
    }

    public void taskStarted() {
        inFlight.add(1);
    }

    public void taskFinished() {
        inFlight.add(-1);
    }
}
```

Không để caller và thư viện cùng tạo hai instruments cho một phép đo mà không có lý do. Xác định một nơi sở hữu định nghĩa metric name, description, unit và attributes.

## 6. Không dùng GlobalOpenTelemetry làm dependency ngầm trong thư viện

`GlobalOpenTelemetry.get()` có thể hữu ích ở composition root của một ứng dụng legacy hoặc một điểm tích hợp không thể nhận dependency. Tuy nhiên, một thư viện reusable không nên tự gọi global registry ở nhiều nơi.

Những vấn đề khi dùng global lookup bên trong thư viện:

- Dependency bị ẩn khỏi constructor và public API.
- Khó kiểm thử vì test phải thay đổi global state.
- Thứ tự khởi tạo ảnh hưởng kết quả nếu thư viện được tạo trước khi SDK cài global instance.
- Hai thư viện có thể phụ thuộc vào global configuration khác nhau nhưng không thể kiểm soát độc lập.
- Khó chạy nhiều telemetry pipeline hoặc nhiều instance OpenTelemetry trong cùng JVM khi use case yêu cầu.

Thiết kế ưu tiên:

```java
public CatalogClient(Tracer tracer, Meter meter) {
    this.tracer = tracer;
    this.meter = meter;
}
```

Ứng dụng quyết định cách lấy các dependency rồi truyền vào constructor. Nếu cần hỗ trợ legacy, có thể cung cấp một adapter/factory ở module tích hợp ứng dụng, nơi global lookup được thực hiện một lần và chuyển thành dependency tường minh. Không đặt global lookup rải rác trong mọi class của thư viện.

## 7. Gắn business span với Context hiện hành

Khi thư viện được gọi bên trong request đã được instrument, Context hiện hành thường chứa span cha. Span do thư viện tạo sẽ tự nhận Context hiện hành làm parent nếu không chỉ định parent khác.

```java
Span span = tracer.spanBuilder("catalog.product.find")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    return repository.find(productCode);
} finally {
    span.end();
}
```

`startSpan()` tạo span nhưng không tự đặt nó thành current. `makeCurrent()` mở Scope để các instrumentation con, chẳng hạn JDBC hoặc HTTP client instrumentation, nhìn thấy span nghiệp vụ mới. Đóng Scope khôi phục Context trước đó; `end()` kết thúc span.

Không giữ Scope qua nhiều request hoặc đóng Scope trên thread khác với thread đã mở nó. Dùng try-with-resources để đảm bảo khôi phục Context khi có exception.

## 8. Ví dụ đầy đủ: thư viện tạo span và metric

Một method có thể ghi số lần tra cứu, đo thời lượng và tạo span cho operation. Attributes cần có cardinality thấp; không đưa product code vào metric attributes nếu mỗi mã sản phẩm gần như duy nhất.

```java
public final class CatalogInstrumentation {
    private static final Attributes LOOKUP_ATTRIBUTES = Attributes.of(
        AttributeKey.stringKey("catalog.source"), "primary"
    );

    private final Tracer tracer;
    private final LongCounter lookups;
    private final DoubleHistogram duration;

    public CatalogInstrumentation(OpenTelemetry openTelemetry) {
        String scopeName = "com.example.catalog.instrumentation";
        String scopeVersion = "1.4.0";

        this.tracer = openTelemetry.getTracer(scopeName, scopeVersion);
        Meter meter = openTelemetry.getMeter(scopeName, scopeVersion);

        this.lookups = meter.counterBuilder("catalog.lookups")
            .setDescription("Số lần tra cứu sản phẩm")
            .setUnit("{lookup}")
            .build();

        this.duration = meter.histogramBuilder("catalog.lookup.duration")
            .setDescription("Thời lượng tra cứu sản phẩm")
            .setUnit("s")
            .build();
    }

    public Product find(String productCode, ProductRepository repository) {
        Span span = tracer.spanBuilder("catalog.product.find")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();
        long startedAt = System.nanoTime();

        lookups.add(1, LOOKUP_ATTRIBUTES);
        try (Scope scope = span.makeCurrent()) {
            Product product = repository.find(productCode);
            span.setAttribute("catalog.result", product == null ? "miss" : "hit");
            return product;
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Catalog lookup failed");
            throw error;
        } finally {
            duration.record(
                (System.nanoTime() - startedAt) / 1_000_000_000.0,
                LOOKUP_ATTRIBUTES
            );
            span.end();
        }
    }
}
```

Ví dụ dùng `System.nanoTime()` để đo thời lượng đơn điệu, không dùng wall-clock timestamp cho phép tính duration. `catalog.result` có hai giá trị `hit` và `miss`, nên cardinality được giới hạn. `productCode` không được đưa vào metric attributes hoặc span name.

Nếu `repository.find()` đã được JDBC instrumentation tự động tạo client/database span, span nghiệp vụ `catalog.product.find` sẽ làm parent để nhóm bước tra cứu. Không tạo thêm một span database thủ công trùng với span mà agent đã tạo.

## 9. Composition root trong Spring Boot

Composition root là nơi ứng dụng tạo và kết nối các object. Đây là vị trí thích hợp để lấy OpenTelemetry từ starter/agent hoặc cấu hình SDK của ứng dụng, rồi truyền dependency vào thư viện.

Ví dụ nếu ứng dụng có `OpenTelemetry` bean do integration cung cấp:

```java
@Configuration
class CatalogConfiguration {
    @Bean
    CatalogInstrumentation catalogInstrumentation(OpenTelemetry openTelemetry) {
        return new CatalogInstrumentation(openTelemetry);
    }
}
```

Nếu component chỉ cần Tracer và Meter, composition root có thể truyền các API hẹp:

```java
@Configuration
class CatalogConfiguration {
    @Bean
    CatalogLookup catalogLookup(OpenTelemetry openTelemetry) {
        Tracer tracer = openTelemetry.getTracer(
            "com.example.catalog.instrumentation", "1.4.0"
        );
        return new CatalogLookup(tracer);
    }
}
```

Khả năng starter cung cấp bean `OpenTelemetry` trực tiếp phụ thuộc integration/version. Nếu không có bean, ứng dụng cần cung cấp adapter tại composition root dựa trên cơ chế sở hữu SDK hiện tại. Với Java agent, điểm tích hợp ở ứng dụng có thể lấy global instance một lần rồi truyền vào bean; thư viện vẫn không cần biết global registry tồn tại.

Không tạo SDK hoặc exporter mới trong `@Bean` factory nếu starter/agent đã sở hữu pipeline. Spring bean chỉ kết nối các API facade và instrumentation object.

## 10. Kiểm thử thư viện mà không cần Collector

Truyền dependency tường minh làm cho kiểm thử đơn giản hơn. Thư viện có thể nhận implementation no-op khi test không cần kiểm tra telemetry, hoặc dùng OpenTelemetry SDK test dependency để xác minh spans và metrics được tạo đúng.

Các nguyên tắc:

- `opentelemetry-sdk` và exporter in-memory chỉ nằm trong test scope.
- Không cần khởi động Collector thật cho unit test kiểm tra span name, attributes hoặc status.
- Kiểm thử rằng span được kết thúc khi operation thành công và khi ném exception.
- Kiểm thử instrumentation scope name/version nếu đó là contract cần duy trì.
- Kiểm thử metric name, unit, description và attribute cardinality.
- Không thay global singleton trong test nếu class nhận dependency qua constructor.

Ví dụ về cấu trúc test với `InMemorySpanExporter`:

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();
SdkTracerProvider provider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(provider)
    .build();

CatalogInstrumentation instrumentation = new CatalogInstrumentation(openTelemetry);
// Gọi operation cần kiểm thử.
// Sau đó kiểm tra exporter.getFinishedSpanItems().
```

Đoạn mã dùng SDK và exporter in-memory cho test, không phải cấu hình runtime của thư viện. Khi test hoàn tất, đóng provider và giải phóng exporter theo lifecycle của test fixture.

## 11. No-op và ứng dụng không bật telemetry

Một thư viện reusable nên hoạt động đúng ngay cả khi telemetry không được bật. OpenTelemetry API có các implementation no-op để lời gọi instrumentation không làm thay đổi kết quả nghiệp vụ khi không có SDK recording.

Ứng dụng có thể cung cấp API no-op cho test hoặc môi trường không cần telemetry. Nếu thư viện nhận dependency bắt buộc qua constructor, caller phải truyền một instance hợp lệ; tránh nhận `null` rồi kiểm tra null ở mọi lần ghi span.

Không viết logic nghiệp vụ phụ thuộc vào `span.isRecording()` hoặc kết quả export. Sampling có thể khiến span không recording; ứng dụng vẫn phải thực hiện operation bình thường.

## 12. Truyền Context khi thư viện chạy bất đồng bộ

Context hiện hành thường được lưu theo thread trong Java. Nếu thư viện chuyển công việc sang executor, Context không tự động theo task trong mọi trường hợp. Có thể capture Context tại thời điểm submit và bọc Runnable:

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> {
    libraryWorker.process(item);
}));
```

Nếu component cần parent context tường minh, có thể nhận `Context` như một tham số của operation async hoặc capture trong API gọi. Context được capture cần đúng với operation đã tạo task. Không lưu Context của request vào field dùng chung để tái sử dụng cho request sau.

Với `CompletableFuture`, Spring `@Async` hoặc Reactor, kiểm tra executor và integration hiện có. Nếu Java agent/starter đã truyền Context cho executor đó, tránh bọc thêm một lần mà không cần thiết. Với Reactor, dùng bridge tương thích với Reactor Context thay vì giả định ThreadLocal luôn đúng khi scheduler đổi thread.

## 13. Quản lý exception, attributes và span lifecycle

Thư viện nên ghi nhận lỗi tại ranh giới operation mà nó sở hữu. Nếu operation ném exception và thất bại, có thể gọi `recordException()` và đặt status `ERROR`. `recordException()` không tự đặt status và cũng không kết thúc span.

```java
Span span = tracer.spanBuilder("catalog.refresh").startSpan();
try (Scope scope = span.makeCurrent()) {
    refreshCatalog();
} catch (CatalogException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Catalog refresh failed");
    throw error;
} finally {
    span.end();
}
```

Nếu exception được xử lý và operation tổng thể vẫn thành công, không nhất thiết đặt span tổng thể là `ERROR`. Tránh ghi cùng throwable nhiều lần trên cùng span nếu instrumentation khác đã ghi nhận.

Attributes nên mô tả operation bằng các giá trị có kiểm soát. Không đưa token, mật khẩu, payload, PII hoặc ID có cardinality cao vào span/metric attributes. Tên span phải ổn định và không chứa giá trị của một lần gọi cụ thể.

## 14. Tương thích phiên bản và ranh giới API

Thư viện công khai OpenTelemetry API trong public signatures nên quản lý phiên bản có chủ đích. Nếu thư viện và ứng dụng kéo về các phiên bản API khác nhau, dependency resolution có thể chọn một phiên bản duy nhất nhưng hành vi tương thích còn phụ thuộc binary/API changes.

Thực hành tốt:

1. Chọn phiên bản OpenTelemetry API tối thiểu mà thư viện cần.
2. Dùng BOM hoặc dependency constraints để đồng bộ các artifact OpenTelemetry trong ứng dụng.
3. Tránh buộc consumer phải dùng một SDK/exporter cụ thể.
4. Không expose các class thuộc `opentelemetry-sdk` trong public API của thư viện.
5. Ghi rõ instrumentation scope version là version thư viện/module, không phải service version.
6. Kiểm thử với các phiên bản Spring Boot/Java và agent mà dự án tuyên bố hỗ trợ.

Nếu thư viện cần hỗ trợ nhiều telemetry API hoặc hệ thống observability, giữ interface công khai hẹp để giảm coupling. Không tạo wrapper riêng quanh mọi class OpenTelemetry nếu wrapper không thêm abstraction hoặc contract hữu ích.

## 15. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Thư viện không phát telemetry | Caller không truyền API instance có SDK hoặc đang dùng no-op | Kiểm tra composition root và SDK ownership |
| Span của thư viện thành root span | Context hiện hành không có parent hoặc Scope chưa được mở | Kiểm tra caller context và `makeCurrent()` |
| Resource của thư viện khác ứng dụng | Thư viện tự tạo SDK/provider riêng | Nhận OpenTelemetry/Tracer/Meter từ ứng dụng |
| Không thể unit test độc lập | Class gọi global singleton hoặc tự khởi tạo exporter | Truyền dependency qua constructor và dùng test SDK |
| Có nhiều instrumentation scope không cần thiết | Tạo Tracer/Meter theo request hoặc ID | Tạo một lần với scope name/version ổn định |
| Span bị kết thúc trước async work | `end()` ngay sau khi submit task | Giữ span đến khi operation thực sự hoàn tất |
| Trace đứt khi executor đổi thread | Context không được capture/restore | Wrap task hoặc dùng integration tương thích |
| Có spans trùng với Java agent | Thư viện tạo span cho HTTP/JDBC operation đã auto-instrument | Chỉ tạo span cho ranh giới nghiệp vụ riêng |
| Ứng dụng bị kéo thêm SDK/exporter ngoài ý muốn | Thư viện khai báo SDK/exporter runtime | Chỉ phụ thuộc API ở runtime của thư viện |

## 16. Quy trình áp dụng cho thư viện Java

1. Xác định telemetry cần thiết: tracing, metrics hoặc cả hai.
2. Thêm `opentelemetry-api` làm dependency, quản lý phiên bản qua BOM/constraints.
3. Thiết kế constructor/factory nhận `OpenTelemetry`, `Tracer` hoặc `Meter` tường minh.
4. Tạo Tracer/Meter/instruments một lần với instrumentation scope name/version ổn định.
5. Chọn operation nghiệp vụ có giá trị chẩn đoán và tạo span đúng ranh giới.
6. Dùng Context hiện hành làm parent; mở và đóng Scope trong đúng execution path.
7. Ghi metrics với attributes có cardinality thấp và unit/description rõ ràng.
8. Capture/restore Context khi chuyển sang executor hoặc async boundary.
9. Để ứng dụng sở hữu SDK, Resource, sampler, processors và exporters.
10. Kiểm thử bằng no-op hoặc in-memory SDK; không yêu cầu Collector cho unit test.
11. Kiểm tra trace thực tế trong ứng dụng Spring Boot để tránh span trùng với agent.

## 17. Những điểm cần ghi nhớ

- Thư viện nên nhận `OpenTelemetry`, `Tracer` hoặc `Meter` qua constructor/factory thay vì tự tìm SDK toàn cục.
- `opentelemetry-api` thường là dependency runtime cần thiết; SDK và exporter thuộc quyền sở hữu của ứng dụng.
- Truyền `OpenTelemetry` khi component cần nhiều API; truyền `Tracer`/`Meter` khi muốn dependency hẹp.
- Tạo Tracer, Meter và instruments một lần với instrumentation scope name/version ổn định.
- Composition root của Spring Boot chịu trách nhiệm nối SDK instance với thư viện.
- Không tạo SDK/provider/exporter thứ hai hoặc gọi global lookup rải rác trong thư viện.
- Dùng Context hiện hành và Scope để business spans nối đúng parent; capture Context qua async boundaries.
- Kiểm thử bằng no-op hoặc in-memory SDK, không cần Collector cho unit test.
- Không tạo spans trùng với instrumentation tự động và không đưa dữ liệu nhạy cảm/cardinality cao vào attributes.
