# Phụ thuộc API và hành vi khi người dùng không cài SDK

Một thư viện Java có thể tạo spans, ghi metrics hoặc bổ sung ngữ cảnh vào log để ứng dụng sử dụng OpenTelemetry. Tuy nhiên, thư viện không nên buộc mọi ứng dụng phải cài một SDK, chọn exporter hay gửi telemetry đến một Collector cụ thể. Cách thiết kế phù hợp là phụ thuộc vào **OpenTelemetry API**, còn ứng dụng chủ quản quyết định có cài và cấu hình SDK hay không.

Nếu ứng dụng không cài SDK hoặc không đăng ký một implementation có khả năng ghi nhận, OpenTelemetry API cung cấp các implementation no-op mặc định. Các lời gọi instrumentation vẫn an toàn và logic nghiệp vụ tiếp tục hoạt động, nhưng spans/metrics/logs không được ghi nhận và xuất đi. Đây là đặc tính quan trọng giúp một thư viện có thể được dùng trong nhiều môi trường: từ ứng dụng production có telemetry đến unit test hoặc ứng dụng nhỏ không cần observability.

## 1. Phân biệt API và SDK

OpenTelemetry tách giao diện instrumentation khỏi implementation thu thập dữ liệu:

| Thành phần | Trách nhiệm | Ai nên sở hữu? |
|---|---|---|
| OpenTelemetry API | Cung cấp `Tracer`, `Meter`, `Logger`, `Span`, `Context` và các interface để instrument mã | Thư viện và ứng dụng đều có thể phụ thuộc |
| OpenTelemetry SDK | Ghi nhận spans, tổng hợp metrics, xử lý logs, sampling và quản lý pipeline | Ứng dụng chủ quản hoặc runtime platform |
| Exporter | Chuyển telemetry sang OTLP hoặc đích khác | Ứng dụng/runtime cấu hình |
| OpenTelemetry Collector | Nhận, xử lý, lọc và định tuyến telemetry | Nền tảng observability vận hành |

Một thư viện client HTTP nội bộ có thể tạo span `catalog.lookup` thông qua API. Thư viện không cần biết ứng dụng dùng Java agent, Spring Boot starter, SDK thủ công hay không dùng SDK. Khi ứng dụng có SDK, span được ghi nhận theo cấu hình của ứng dụng. Khi không có SDK, các API mặc định hoạt động ở chế độ no-op.

```mermaid
flowchart TD
    L[Thư viện Java] --> A[OpenTelemetry API]
    A --> N{Ứng dụng có SDK được đăng ký?}
    N -->|Có| S[OpenTelemetry SDK]
    S --> E[Exporter]
    E --> C[Collector / Backend]
    N -->|Không| Z[No-op implementation]
    Z --> R[Logic nghiệp vụ vẫn chạy]
```

## 2. Dependency tối thiểu của một thư viện

Thư viện chỉ instrument qua API nên khai báo dependency `opentelemetry-api`. Không đưa `opentelemetry-sdk`, OTLP exporter hoặc SDK autoconfigure vào dependency bắt buộc của thư viện chỉ để tạo tracer.

Ví dụ Maven:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

Phiên bản có thể được quản lý bằng OpenTelemetry BOM ở `dependencyManagement` của dự án:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Với Gradle, khai báo API theo phạm vi phù hợp:

```kotlin
dependencies {
    api("io.opentelemetry:opentelemetry-api:$otelVersion")
}
```

Nếu các kiểu OpenTelemetry chỉ được dùng bên trong implementation và không xuất hiện trong public method signatures, có thể dùng `implementation(...)` thay cho `api(...)`. Nếu public API của thư viện nhận hoặc trả về `OpenTelemetry`, `Tracer`, `Span` hay kiểu OpenTelemetry khác, dependency cần được consumer nhìn thấy trên compile classpath; trong Gradle, `api(...)` thường là lựa chọn phù hợp.

Không đóng gói hoặc relocate các lớp `io.opentelemetry.*` vào JAR của thư viện. Việc shading API có thể tạo ra hai bản class khác nhau trong cùng JVM, khiến object từ SDK không tương thích với kiểu mà thư viện đã relocate. Hãy để dependency resolution của ứng dụng quản lý một tập phiên bản tương thích.

## 3. Không kéo SDK vào thư viện chỉ để tạo tracer

Một thư viện không nên tự tạo `SdkTracerProvider`, `SdkMeterProvider`, `SdkLoggerProvider`, exporter hoặc Collector endpoint. Những quyết định đó thuộc về ứng dụng vì chúng ảnh hưởng toàn bộ tiến trình:

- Sampling quyết định trace nào được giữ.
- Resource xác định `service.name`, version và môi trường.
- Exporter quyết định dữ liệu đi đâu, qua giao thức nào và dùng thông tin xác thực gì.
- MetricReader/SpanProcessor quản lý collection, batch, timeout và shutdown.
- Collector/backend thuộc kiến trúc vận hành của tổ chức.

Nếu một thư viện tự thêm SDK hoặc tự đăng ký global provider, ứng dụng có thể nhận thêm dependency ngoài dự kiến, có nhiều SDK trong cùng tiến trình hoặc xuất dữ liệu đến endpoint mà người dùng không lựa chọn. Một library instrumentation tốt chỉ phát ra measurements qua API; ứng dụng chủ quản quyết định xử lý chúng như thế nào.

## 4. Constructor injection là cách nhận OpenTelemetry rõ ràng

Với thư viện có đối tượng được tạo bởi ứng dụng, nhận `OpenTelemetry` qua constructor giúp dependency hiển thị rõ, dễ kiểm thử và không phụ thuộc vào global singleton.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class CatalogClient {
    private final Tracer tracer;

    public CatalogClient(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
                "com.acme.catalog-client", "2.1.0");
    }

    public Product findProduct(String productCode) {
        // Tạo span cho thao tác thư viện ở ví dụ phía dưới.
        return performLookup(productCode);
    }

    private Product performLookup(String productCode) {
        // Gọi dịch vụ catalog.
        return new Product(productCode);
    }
}
```

Trong ví dụ này, ứng dụng truyền instance `OpenTelemetry` do nó sở hữu. Thư viện lấy `Tracer` với instrumentation scope name ổn định, thường là tên package hoặc artifact, và version của thư viện. Không dùng `service.name` làm instrumentation scope name: service name mô tả ứng dụng phát telemetry, còn scope name mô tả thành phần instrumentation tạo telemetry.

Khi thư viện được dùng trong Spring Boot, ứng dụng có thể inject bean `OpenTelemetry` vào cấu hình tạo `CatalogClient`. Thư viện không cần phụ thuộc trực tiếp Spring nếu muốn tái sử dụng trong ứng dụng Java không dùng Spring.

## 5. Instrumentation chạy an toàn khi không có SDK

Ví dụ đầy đủ hơn cho một thao tác trong thư viện:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Product findProduct(String productCode) {
    Span span = tracer.spanBuilder("catalog.lookup")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("catalog.operation", "lookup");
        return performLookup(productCode);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

Khi có SDK, span có thể được ghi nhận, sampling và chuyển đến exporter. Khi dùng no-op implementation, `startSpan()`, `makeCurrent()`, `setAttribute()`, `recordException()` và `end()` vẫn an toàn; chúng không tạo telemetry được lưu. Khối `try/finally` vẫn cần thiết vì nó quản lý đúng lifecycle trong cả hai chế độ.

Không để hoạt động nghiệp vụ phụ thuộc vào việc span có recording hay không. Ví dụ, không bỏ qua một lời gọi database chỉ vì `span.isRecording()` trả về `false`. `isRecording()` chỉ phù hợp để tránh tính toán attribute tốn kém khi dữ liệu sẽ không được ghi:

```java
if (span.isRecording()) {
    span.setAttribute("catalog.result.size", calculateExpensiveSize(result));
}
```

Phần tính toán `calculateExpensiveSize` ở đây chỉ phục vụ telemetry; kết quả nghiệp vụ không được phụ thuộc vào việc attribute có được tạo hay không.

## 6. Hành vi no-op khi không cài SDK

Khi chỉ có OpenTelemetry API và không có SDK/implementation được đăng ký, global API mặc định cung cấp các implementation no-op. Hành vi quan sát được thường gồm:

| API | Hành vi khi dùng no-op implementation |
|---|---|
| `OpenTelemetry.getTracer(...)` | Trả về tracer no-op |
| `Tracer.spanBuilder(...).startSpan()` | Tạo span no-op, không ghi dữ liệu span |
| `Span.current()` | Trả về span hiện hành; SpanContext không hợp lệ nếu Context hiện hành không chứa một span hợp lệ |
| `span.setAttribute(...)`, `addEvent(...)`, `recordException(...)` | Không lưu attributes, events hoặc exception vào telemetry |
| `span.end()` | An toàn, không xuất span |
| `Meter` và instruments | Các phép ghi no-op, không có metric data được export |
| Logs API | Các lời gọi log qua implementation no-op không tạo log telemetry được export |
| Propagators mặc định | Không tạo pipeline propagation có ý nghĩa nếu không có propagator thực sự được cấu hình |

Điều này không làm ứng dụng lỗi chỉ vì không cài SDK. Thư viện vẫn thực hiện logic nghiệp vụ, trả kết quả và ném exception theo contract bình thường. Chỉ phần telemetry không được ghi nhận.

Không nên hứa với người dùng rằng log/span sẽ xuất hiện ở backend chỉ vì họ thêm `opentelemetry-api`. Muốn thu thập và export, ứng dụng cần một SDK hoặc runtime như Java agent/starter có cấu hình phù hợp, cùng exporter và đích nhận dữ liệu.

## 7. GlobalOpenTelemetry và thời điểm đăng ký SDK

`GlobalOpenTelemetry` cung cấp điểm truy cập global cho các thành phần không nhận `OpenTelemetry` qua constructor. Khi ứng dụng khởi tạo SDK, integration có thể đăng ký instance toàn cục để các thư viện lấy cùng implementation.

Ví dụ một thư viện dùng global instance khi không thể inject:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer("com.acme.legacy-client", "1.0.0");
```

Nếu chưa có SDK được đăng ký, `GlobalOpenTelemetry.get()` trả về implementation mặc định no-op. Việc lấy global instance quá sớm rồi cache tracer có thể khiến thư viện tiếp tục giữ tracer no-op ngay cả khi ứng dụng cố đăng ký SDK sau đó. Vì vậy:

- Ứng dụng nên khởi tạo/đăng ký SDK trước khi thư viện bắt đầu tạo instrumentation.
- Thư viện nên ưu tiên constructor injection khi có thể.
- Tránh gọi `GlobalOpenTelemetry.set(...)` từ thư viện.
- Không gọi `buildAndRegisterGlobal()` trong code khởi tạo của thư viện.
- Nếu dùng global access, tài liệu hóa rằng SDK phải được cấu hình trước khi khởi tạo thành phần thư viện.

Global singleton có thể bị giới hạn chỉ đăng ký một lần trong JVM. Đây là một lý do nữa để thư viện không tự chiếm quyền đăng ký global instance. Ứng dụng hoặc runtime integration phải sở hữu thao tác đó.

## 8. Constructor injection và global access: chọn cách nào?

| Tiêu chí | Constructor injection | `GlobalOpenTelemetry.get()` |
|---|---|---|
| Dependency có hiển thị không? | Có, qua constructor | Không, là dependency ẩn |
| Unit test | Dễ truyền no-op hoặc SDK test riêng | Cần kiểm soát global state |
| Nhiều instance cấu hình khác nhau trong một JVM | Hỗ trợ tốt hơn | Bị giới hạn bởi singleton global |
| Tương thích với thư viện cũ không có điểm inject | Cần thay đổi API tạo object | Có thể thuận tiện |
| Thời điểm khởi tạo | Khi ứng dụng tạo object | Phụ thuộc global registration và thời điểm lấy instance |

Ưu tiên injection cho API mới của thư viện. Global access có thể là lựa chọn thực tế cho thư viện legacy hoặc instrumentation được thiết kế để tích hợp runtime toàn cục, nhưng thư viện không được tự đăng ký SDK hay làm thay đổi global state của ứng dụng.

## 9. Không thay đổi logic nghiệp vụ khi telemetry tắt

No-op behavior chỉ có ý nghĩa nếu việc instrument không làm thay đổi contract của thư viện. Hãy tránh:

- Ném exception khi không có SDK.
- Bắt buộc người dùng cung cấp Collector endpoint để gọi được chức năng nghiệp vụ.
- Bỏ qua thao tác nghiệp vụ khi span không recording.
- Dùng span ID hoặc trace ID làm khóa giao dịch hoặc định danh nghiệp vụ.
- Dùng metric recording làm điều kiện để cập nhật trạng thái nghiệp vụ.
- Đưa side effect vào hàm tính attributes hoặc callback observable.

Nếu telemetry được bật, lỗi exporter hoặc Collector cũng không nên làm hỏng request nghiệp vụ trong trường hợp thư viện chỉ ghi instrumentation. Pipeline observability cần được cấu hình để xử lý lỗi độc lập, theo chính sách SDK/exporter và runtime.

## 10. Dependency hygiene và tương thích phiên bản

Thư viện được tái sử dụng bởi nhiều ứng dụng có thể gặp các phiên bản OpenTelemetry API khác nhau. Để giảm xung đột:

- Dùng BOM hoặc dependency management để kiểm soát các module OpenTelemetry trong cùng một build.
- Không cố đóng đinh phiên bản SDK/exporter trong thư viện nếu không thực sự cần.
- Không đóng gói lại OpenTelemetry API trong JAR.
- Tránh phụ thuộc API thử nghiệm/incubator nếu không có lý do và cam kết tương thích rõ.
- Kiểm tra binary compatibility khi nâng phiên bản API.
- Không yêu cầu ứng dụng phải dùng cùng một exporter hoặc backend với thư viện.

Nếu public API của thư viện phơi bày các kiểu OpenTelemetry, phiên bản API trở thành một phần của dependency contract. Ghi rõ phiên bản tối thiểu tương thích và kiểm thử với các phiên bản được hỗ trợ. Nếu OpenTelemetry chỉ là implementation detail, giữ nó trong dependency scope nội bộ để giảm ràng buộc compile cho consumer.

## 11. Tích hợp API trong thư viện metrics và logs

Nguyên tắc tương tự áp dụng cho các signal khác.

Ví dụ Counter:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class CatalogMetrics {
    private final LongCounter lookups;

    public CatalogMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.acme.catalog-client", "2.1.0");
        this.lookups = meter.counterBuilder("catalog.lookups")
                .setDescription("Tổng số lần tra cứu catalog")
                .setUnit("{lookup}")
                .build();
    }

    public void recordLookup() {
        lookups.add(1);
    }
}
```

Khi không có SDK, lời gọi `add(1)` vẫn an toàn nhưng không tạo metric được xuất. Không dùng kết quả ghi metric để quyết định một lần tra cứu có thành công hay không.

Với logs, thư viện có thể cung cấp log qua SLF4J theo convention của ứng dụng hoặc dùng OpenTelemetry Logs API nếu đó là yêu cầu rõ ràng. Không nên phát cùng một log hai lần qua SLF4J bridge và OTel Logs API mà không có thiết kế chống trùng. Nếu người dùng không cài Logs SDK hoặc bridge phù hợp, log telemetry no-op không thay thế logging framework thông thường.

## 12. Kiểm thử thư viện ở cả hai chế độ

Một thư viện tốt cần hoạt động đúng khi telemetry không được cấu hình và khi có SDK.

### Kiểm thử không có SDK

- Chỉ đưa OpenTelemetry API vào classpath test hoặc dùng `OpenTelemetry.noop()` để cấp implementation no-op tường minh.
- Tạo đối tượng thư viện và gọi các chức năng nghiệp vụ.
- Xác nhận kết quả và exception vẫn theo contract.
- Xác nhận không có yêu cầu mạng đến Collector và không có dependency SDK bắt buộc.
- Xác nhận instrumentation không làm thay đổi kết quả khi `Span.isRecording()` là false.

Ví dụ:

```java
CatalogClient client = new CatalogClient(OpenTelemetry.noop());

Product product = client.findProduct("SKU-42");

assertEquals("SKU-42", product.code());
```

Ví dụ giả định constructor của `CatalogClient` nhận `OpenTelemetry` và logic tra cứu được stub/mock phù hợp cho test. Mục tiêu là xác minh no-op telemetry không cản trở nghiệp vụ.

### Kiểm thử có SDK

- Dùng SDK test hoặc in-memory exporter để xác nhận span được tạo với tên và kind đúng.
- Kiểm tra attributes, events, status và parent context.
- Kiểm tra instrument name, unit và attributes của metrics.
- Kiểm tra exception không làm mất `span.end()`.
- Kiểm tra thư viện không tự tạo global SDK và không tự gửi dữ liệu ra endpoint ngoài ý muốn.

Không cần chạy Collector production cho mọi unit test. Kiểm thử tích hợp riêng có thể xác minh exporter và Collector khi cần.

## 13. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Thư viện phụ thuộc `opentelemetry-sdk` | Áp đặt implementation và tăng dependency cho mọi consumer | Chỉ phụ thuộc API nếu thư viện chỉ instrument |
| Thư viện tự tạo exporter/Collector endpoint | Ứng dụng mất quyền kiểm soát pipeline và credentials | Để ứng dụng chủ quản cấu hình export |
| Thư viện đăng ký global SDK | Xung đột với agent/starter hoặc SDK của ứng dụng | Không set global trong thư viện |
| Lấy global tracer trước khi SDK được đăng ký | Có thể cache no-op tracer | Khởi tạo SDK sớm hoặc dùng constructor injection |
| Cho rằng API dependency tự xuất telemetry | Không có dữ liệu ở backend | Ứng dụng cần SDK/runtime và exporter |
| Logic nghiệp vụ phụ thuộc `isRecording()` | Chức năng thay đổi khi telemetry tắt | Chỉ dùng trạng thái recording để tối ưu telemetry |
| Dùng trace ID làm ID nghiệp vụ | Hành vi sai khi no-op hoặc trace không được lấy mẫu | Dùng định danh nghiệp vụ riêng |
| Shading/relocating OpenTelemetry API | Không tương thích kiểu giữa thư viện và SDK | Dùng dependency thông thường, không đóng gói lại API |
| Thư viện và ứng dụng dùng phiên bản API xung đột | Lỗi runtime hoặc binary incompatibility | Dùng BOM và kiểm tra dependency convergence |

## Checklist cho tác giả thư viện

- [ ] Chỉ phụ thuộc `opentelemetry-api` khi cần instrument.
- [ ] Không kéo SDK, exporter hoặc Collector config vào dependency bắt buộc.
- [ ] Ưu tiên nhận `OpenTelemetry` qua constructor hoặc factory.
- [ ] Nếu dùng global instance, không tự đăng ký hoặc thay đổi global SDK.
- [ ] Dùng instrumentation scope name và version ổn định.
- [ ] Logic nghiệp vụ vẫn chạy khi mọi instrument là no-op.
- [ ] Không dùng trace/span IDs làm dữ liệu nghiệp vụ hoặc khóa giao dịch.
- [ ] Chỉ kiểm tra `isRecording()` để tránh tính toán telemetry tốn kém.
- [ ] Dùng try/finally hoặc try-with-resources để quản lý span và Scope.
- [ ] Không shade/relocate các lớp OpenTelemetry API.
- [ ] Quản lý phiên bản API và kiểm thử binary compatibility.
- [ ] Kiểm thử cả chế độ no-op lẫn chế độ có SDK.

Thư viện nên phụ thuộc vào OpenTelemetry API để cung cấp instrumentation mà không áp đặt cách ứng dụng thu thập hoặc xuất dữ liệu. Khi người dùng không cài SDK, implementation no-op cho phép thư viện tiếp tục hoạt động bình thường mà không tạo telemetry. Khi người dùng bật Java agent, Spring Boot starter hoặc SDK riêng, cùng các lời gọi API đó có thể được ghi nhận theo cấu hình của ứng dụng. Ranh giới API/SDK rõ ràng giúp thư viện dễ tái sử dụng, dễ kiểm thử và không chiếm quyền quản lý observability của consumer.
