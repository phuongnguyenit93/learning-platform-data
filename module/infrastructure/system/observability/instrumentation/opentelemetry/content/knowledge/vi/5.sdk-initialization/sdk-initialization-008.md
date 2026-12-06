# Triển khai không làm gì (no-op) khi chưa cài SDK

OpenTelemetry tách API khỏi SDK để thư viện và mã ứng dụng có thể gọi cùng một hợp đồng ghi nhận telemetry trong nhiều môi trường triển khai. Một thư viện Java có thể phụ thuộc vào OpenTelemetry API và tạo spans, metrics hoặc log records mà không buộc ứng dụng sử dụng nó phải cài SDK. Khi không có SDK được đăng ký, API mặc định cung cấp implementation no-op: các thao tác ghi nhận được chấp nhận nhưng không tạo telemetry để xuất đi.

Cơ chế này giúp instrumentation không làm ứng dụng phụ thuộc vào backend quan sát cụ thể. Ứng dụng có thể chạy bình thường khi chưa bật telemetry, rồi cấu hình SDK, Java agent hoặc Spring Boot integration ở môi trường cần quan sát. Để sử dụng đúng cơ chế no-op, cần hiểu chính xác những lời gọi nào không làm gì, điều gì vẫn được thực thi trong mã nghiệp vụ và cách phân biệt no-op với sampling hoặc lỗi vận chuyển dữ liệu.

## 1. API vẫn dùng được khi không có SDK

OpenTelemetry API định nghĩa các giao diện mà mã gọi đến, chẳng hạn `Tracer`, `Span`, `Meter`, metric instruments, `Context` và Logs API. SDK cung cấp implementation có khả năng ghi nhận, xử lý và xuất telemetry. Nếu ứng dụng chỉ có API mà không cài hoặc không đăng ký SDK, global OpenTelemetry instance mặc định hoạt động theo chế độ no-op.

Sơ đồ đơn giản:

```mermaid
flowchart TD
    A[Ứng dụng hoặc thư viện] --> B[OpenTelemetry API]
    B --> C{SDK đã được đăng ký?}
    C -->|Chưa| D[No-op implementation]
    D --> E[Không tạo telemetry để xuất]
    C -->|Rồi| F[OpenTelemetry SDK]
    F --> G[Processors / Readers]
    G --> H[Exporters]
    H --> I[Collector hoặc backend]
```

Trong chế độ no-op:

- Lấy `Tracer`, tạo span và gọi các phương thức trên span vẫn hợp lệ về mặt API.
- Span no-op không ghi attributes, events, status hoặc exception vào dữ liệu telemetry.
- Các metric instruments no-op nhận lời gọi `add` hoặc `record` nhưng không lưu điểm đo.
- Logger của OpenTelemetry Logs API không tạo log records để xuất khi nó được nối với implementation no-op.
- Các lời gọi này không tự mở kết nối mạng, không tạo hàng đợi telemetry và không gửi dữ liệu đến Collector.

No-op là hành vi mặc định của API khi không có implementation SDK, không phải một SDK thu nhỏ đang thu thập dữ liệu ở chế độ tắt. Không có dữ liệu telemetry được giữ lại để gửi bù sau này.

## 2. Ví dụ: instrument thư viện chỉ phụ thuộc API

Một thư viện nên khai báo dependency vào `opentelemetry-api`. Nó không cần kéo SDK hoặc exporter vào chỉ để tạo span. Ví dụ Maven cho module thư viện:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
    <version>${otel.version}</version>
</dependency>
```

Mã thư viện có thể lấy tracer từ global instance và tạo span cho thao tác nghiệp vụ:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class CatalogLookup {
    private final Tracer tracer;
    private final ProductRepository repository;

    public CatalogLookup(ProductRepository repository, Tracer tracer) {
        this.repository = repository;
        this.tracer = tracer;
    }

    public Product findProduct(String productId) {
        Span span = tracer.spanBuilder("catalog.find_product").startSpan();
        try (Scope scope = span.makeCurrent()) {
            if (span.isRecording()) {
                span.setAttribute("catalog.lookup.type", "by_id");
            }

            // Logic nghiệp vụ vẫn chạy dù span đang là no-op.
            return repository.findById(productId);
        } catch (RuntimeException exception) {
            if (span.isRecording()) {
                span.recordException(exception);
            }
            throw exception;
        } finally {
            span.end();
        }
    }

}
```

Đoạn mã minh họa ranh giới API: thư viện không tự khởi tạo SDK, không chọn exporter và không biết Collector ở đâu. Khi API đang dùng no-op implementation, `span.isRecording()` trả về `false`; các lời gọi telemetry không ghi dữ liệu, còn `repository.findById` vẫn thực hiện công việc bình thường.

Ví dụ nhận `Tracer` qua constructor để tránh cache một tracer no-op quá sớm và giúp kiểm thử dễ hơn. Ứng dụng có thể lấy tracer từ `OpenTelemetry` instance đã được cấu hình rồi truyền vào thư viện. Điểm quan trọng là thư viện chỉ yêu cầu API.

## 3. Hành vi no-op với từng tín hiệu

### Traces

Khi không có SDK, tracer mặc định trả về span no-op. Các thao tác như `setAttribute`, `addEvent`, `setStatus`, `recordException` và `end` không tạo bản ghi span có thể xuất. `Span.current()` cũng trả về span không hoạt động nếu context hiện hành không chứa span hợp lệ.

Mã instrument vẫn nên đặt `span.end()` trong `finally` hoặc dùng cấu trúc `try/finally` tương đương. Điều này giữ vòng đời span đúng khi SDK được bật trong môi trường khác và tránh phải viết hai nhánh mã nghiệp vụ cho hai chế độ.

`Span.isRecording()` cho biết span hiện tại có đang ghi dữ liệu hay không. Có thể dùng kiểm tra này để tránh tính toán đắt tiền chỉ phục vụ telemetry, ví dụ tạo bản tóm tắt payload hoặc chuyển object thành chuỗi. Không dùng kết quả đó để quyết định hành vi nghiệp vụ, quyền truy cập hoặc kết quả xử lý.

```java
if (span.isRecording()) {
    // Chỉ tính phần bổ sung tốn kém khi span thực sự ghi nhận.
    span.setAttribute("request.summary", buildExpensiveSummary(request));
}
```

Lưu ý rằng Java đánh giá đối số trước khi gọi phương thức. Nếu viết `span.setAttribute("request.summary", buildExpensiveSummary(request))` mà không kiểm tra trước, `buildExpensiveSummary` vẫn chạy dù span no-op. Các biểu thức có side effect hoặc có chi phí lớn cần được đặt sau điều kiện phù hợp.

### Metrics

Khi MeterProvider đang là no-op, meter và các instruments được tạo từ nó cũng hoạt động no-op. Lệnh `counter.add(1)`, `histogram.record(value)` hoặc các phép đo observable không tạo data point để reader thu thập. Mã gọi instrument vẫn chạy, vì vậy nên giữ phần tính toán metric nhẹ và không đặt logic nghiệp vụ vào callback chỉ phục vụ phép đo.

Ví dụ:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

Meter meter = GlobalOpenTelemetry.get().getMeter("com.acme.catalog", "1.0.0");
LongCounter lookups = meter.counterBuilder("catalog.lookups")
        .setUnit("{lookup}")
        .build();

// Nếu MeterProvider là no-op, lời gọi này không tạo metric data point.
lookups.add(1);
```

Không cần tự kiểm tra một cờ cấu hình riêng ở mỗi nơi ghi metric để biết SDK có bật hay không. Giữ instrumentation đơn giản, tránh tính toán thừa và để implementation API/SDK xử lý khác biệt.

### Logs

Nếu ứng dụng sử dụng OpenTelemetry Logs API, logger mặc định no-op khi không có SDK triển khai log pipeline. Lời gọi tạo log record không gửi dữ liệu đi đâu. Điều này không tự tắt logging framework thông thường của ứng dụng: log phát qua SLF4J, Logback hoặc Log4j vẫn tuân theo cấu hình riêng của các framework đó.

Ví dụ khái niệm với Logs API:

```java
Logger logger = GlobalOpenTelemetry.get()
        .getLogsBridge()
        .get("com.acme.catalog");

logger.logRecordBuilder()
        .setSeverity(Severity.INFO)
        .setBody("Product lookup completed")
        .emit();
```

Khi cần log ứng dụng luôn xuất hiện trên console hoặc file, tiếp tục dùng logging framework hiện có. OpenTelemetry Logs API và bridge tích hợp logging framework là một đường telemetry riêng; việc API no-op không có nghĩa toàn bộ log của ứng dụng bị loại bỏ.

## 4. No-op không phải là sampling hoặc lỗi export

Ba tình huống sau có biểu hiện bề ngoài giống nhau — không thấy span ở backend — nhưng nguyên nhân và cách chẩn đoán khác nhau:

| Tình huống | Điều xảy ra trong ứng dụng | Có context trace hợp lệ? | Dữ liệu có thể được xuất? |
|---|---|---|---|
| Chưa có SDK, API dùng no-op | Span và instruments không ghi dữ liệu | Thường không có SpanContext hợp lệ từ span no-op | Không; không có dữ liệu được tạo để xuất |
| SDK có sampler loại span | SDK có tạo span không ghi nhận; quyết định sampling đã loại span | Có thể có SpanContext hợp lệ với sampled flag không bật | Span đó không được xuất như span được sample; context vẫn có thể được truyền tiếp |
| Exporter hoặc Collector gặp lỗi | SDK có thể đã ghi nhận dữ liệu nhưng không vận chuyển thành công | Có, nếu trace được tạo | Có thể retry, bị drop hoặc bị mất tùy processor, exporter và chính sách hàng đợi |

Một số dấu hiệu giúp phân biệt:

- Nếu `Span.current().getSpanContext().isValid()` là `false` và `isRecording()` là `false`, có thể đang dùng span no-op hoặc không có context trace hợp lệ.
- Nếu span context hợp lệ nhưng sampled flag không được bật, kiểm tra sampler và parent context.
- Nếu SDK có span được ghi nhận nhưng backend không thấy dữ liệu, kiểm tra span processor, exporter, endpoint, xác thực, TLS và Collector pipeline.

Các dấu hiệu trên là gợi ý chẩn đoán, không thay thế việc kiểm tra cấu hình runtime. Một ứng dụng có thể có SDK nhưng không cấu hình exporter; khi đó span vẫn có thể được ghi trong SDK nhưng không đi đến backend. Ngược lại, exporter có thể hoạt động bình thường nhưng sampler loại span trước khi span đến exporter.

## 5. Ứng dụng có thể bật SDK ở môi trường khác nhau

Mô hình API-only cho thư viện cho phép ứng dụng quyết định có bật telemetry hay không. Có một số cách triển khai phổ biến:

| Môi trường | Cách cung cấp SDK | Hành vi |
|---|---|---|
| Unit test nhẹ cho thư viện | Chỉ có OpenTelemetry API | Lời gọi telemetry chạy no-op; tập trung kiểm tra logic nghiệp vụ |
| Ứng dụng local chưa cần telemetry | Không cài hoặc không đăng ký SDK | Không tạo telemetry để xuất |
| Staging/production dùng SDK thủ công | Ứng dụng thêm SDK và exporter, cấu hình provider | API được nối với pipeline telemetry đã cấu hình |
| Ứng dụng dùng Java agent | Agent khởi tạo SDK và instrumentation trong runtime | Dù artifact ứng dụng không khai báo SDK trực tiếp, runtime vẫn có thể có SDK |
| Ứng dụng dùng Spring Boot starter/autoconfiguration | Integration khởi tạo provider theo cấu hình | API nhận implementation từ integration đó |

Vì vậy, “không khai báo dependency SDK trong `pom.xml`” không luôn đồng nghĩa “runtime không có SDK”. Java agent có thể cung cấp SDK và instrumentation từ bên ngoài classpath ứng dụng. Khi điều tra hành vi no-op, cần kiểm tra toàn bộ runtime: dependency, agent JVM, starter và cách đăng ký global provider.

## 6. Thời điểm khởi tạo SDK và global instance

Trong ứng dụng tự cấu hình SDK, ứng dụng cần đăng ký `OpenTelemetry` instance trước khi các thành phần lấy và cache tracer, meter hoặc logger. Với Java agent, quá trình khởi tạo thường diễn ra trước khi ứng dụng bắt đầu chạy. Với Spring Boot starter, hãy dùng cơ chế auto-configuration được hỗ trợ để provider sẵn sàng trước các bean cần instrument.

`GlobalOpenTelemetry.set(...)` dành cho ứng dụng hoặc integration sở hữu việc đăng ký global instance; không nên gọi từ thư viện dùng chung. Global instance chỉ được đăng ký theo quy tắc một lần của API. Nếu một lớp đã lấy và cache tracer từ no-op instance trước khi SDK được đăng ký, tracer đã lấy không tự biến thành tracer được SDK quản lý. Do đó, tránh khởi tạo instrumentation quá sớm trong static initializer khi ứng dụng dùng cách đăng ký SDK thủ công.

Với mã ứng dụng cần kiểm soát chặt, có thể truyền `OpenTelemetry`, `Tracer` hoặc `Meter` qua constructor/dependency injection. Cách này làm rõ thành phần sở hữu SDK và giúp kiểm thử bằng implementation phù hợp. Dù chọn global hay injection, trách nhiệm khởi tạo và đóng SDK thuộc về ứng dụng.

## 7. Giữ cho no-op không ảnh hưởng hành vi nghiệp vụ

No-op chỉ áp dụng cho phần triển khai OpenTelemetry. Nó không tự động vô hiệu hóa mã Java chạy trước hoặc sau lời gọi API. Vì vậy:

- Không đặt lệnh ghi dữ liệu vào database, gọi mạng hoặc thay đổi trạng thái nghiệp vụ bên trong biểu thức dùng làm attribute.
- Không giả định `span.isRecording()` cho biết request có thành công hay người dùng có quyền thực hiện thao tác.
- Không dùng sự tồn tại của metric để điều khiển luồng xử lý nghiệp vụ.
- Tránh tạo payload lớn hoặc thực hiện truy vấn bổ sung chỉ để gắn telemetry khi span không ghi nhận.
- Đảm bảo `try/finally`, đóng `Scope` và giải phóng tài nguyên vẫn đúng trong cả hai chế độ.

Ví dụ không nên viết:

```java
// Không tốt: truy vấn phụ có thể chạy ngay cả khi span no-op.
span.setAttribute("customer.segment", customerService.loadSegment(customerId));
```

Có thể viết:

```java
if (span.isRecording()) {
    span.setAttribute("customer.segment", customerService.loadSegment(customerId));
}
```

Ngay cả ví dụ thứ hai cũng chỉ phù hợp nếu việc đọc segment thực sự cần thiết cho chẩn đoán và không vi phạm chính sách dữ liệu. `isRecording()` là tối ưu hóa chi phí instrumentation, không phải cơ chế bảo mật hoặc quyền truy cập.

## 8. Kiểm thử hai chế độ

Một thư viện được instrument tốt cần chạy đúng khi không có SDK và tạo telemetry đúng khi ứng dụng bật SDK.

**Kiểm thử API-only/no-op:**

1. Chạy test với dependency API và không đăng ký SDK.
2. Gọi các phương thức nghiệp vụ có instrumentation.
3. Xác nhận kết quả nghiệp vụ, exception và side effects vẫn đúng.
4. Xác nhận test không cần Collector hoặc backend để chạy.
5. Kiểm tra các phép tính telemetry đắt tiền không bị thực hiện khi span không ghi nhận.

**Kiểm thử với SDK:**

1. Cấu hình SDK test hoặc exporter trong bộ nhớ.
2. Gọi cùng phương thức nghiệp vụ.
3. Xác nhận span name, attributes, events, status và quan hệ parent-child.
4. Xác nhận metric instrument ghi đúng giá trị, đơn vị và attributes.
5. Nếu kiểm thử log, xác nhận log record có severity, body và context theo mong đợi.

Không cần dùng backend production trong unit test. Có thể dùng exporter trong bộ nhớ và SDK test để kiểm tra dữ liệu trước khi thử nghiệm tích hợp với Collector ở tầng cao hơn. Khi test dùng global instance, cần quản lý trạng thái giữa các test vì global registration chỉ được thực hiện theo quy tắc một lần; injection thường giúp cô lập test dễ hơn.

## 9. Các lỗi thường gặp

- **Thư viện phụ thuộc trực tiếp SDK**: ứng dụng bị buộc phải chọn cách cấu hình telemetry ngay cả khi chỉ muốn dùng logic nghiệp vụ. Thư viện thông thường chỉ nên phụ thuộc API.
- **Thư viện tự đăng ký global SDK**: có thể xung đột với agent, starter hoặc cấu hình của ứng dụng chủ quản.
- **Nhầm API-only với agent đã bật**: artifact không có SDK trực tiếp nhưng Java agent có thể thêm SDK trong runtime.
- **Mong dữ liệu no-op được gửi bù**: no-op không lưu hoặc buffer telemetry; chỉ các thao tác sau khi SDK hoạt động mới có thể được ghi nhận.
- **Dùng `isRecording()` cho logic nghiệp vụ**: sampling hoặc no-op có thể làm điều kiện này sai; nó chỉ phục vụ tối ưu instrumentation.
- **Tính toán attributes đắt tiền trước lời gọi API**: đối số Java vẫn được tính ngay cả khi phương thức telemetry là no-op.
- **Kết luận Collector lỗi khi thực ra chưa có SDK**: kiểm tra từ API/SDK trước, rồi mới đến exporter và Collector.
- **Cho rằng logging framework bị tắt**: no-op của OpenTelemetry Logs API không tự thay đổi SLF4J, Logback hoặc Log4j.

## Checklist triển khai

- [ ] Thư viện dùng OpenTelemetry API và không tự khởi tạo SDK hoặc exporter.
- [ ] Ứng dụng hoặc integration chịu trách nhiệm đăng ký SDK và cấu hình pipeline.
- [ ] SDK được khởi tạo trước khi mã instrument lấy và cache tracer/meter/logger.
- [ ] Mã nghiệp vụ không phụ thuộc vào `isRecording()` hoặc kết quả ghi telemetry.
- [ ] Các phép tính attributes tốn kém chỉ chạy khi thực sự cần ghi nhận.
- [ ] No-op được hiểu là không tạo telemetry và không có cơ chế replay dữ liệu cũ.
- [ ] Sampling, exporter failure và Collector failure được chẩn đoán riêng với no-op.
- [ ] Unit test chạy được khi không có SDK; test tích hợp xác minh telemetry khi có SDK.
- [ ] Logs API được phân biệt với logging framework thông thường.

No-op cho phép thư viện instrument giữ nguyên hợp đồng API mà không áp đặt hạ tầng quan sát lên ứng dụng sử dụng nó. Ứng dụng có thể bật SDK bằng cấu hình riêng khi cần thu thập traces, metrics và logs. Khi không có SDK, logic nghiệp vụ vẫn chạy, còn telemetry không được tạo, lưu hoặc gửi đi; hiểu đúng ranh giới này giúp thiết kế thư viện độc lập và chẩn đoán chính xác khi bật quan sát trong Java/Spring Boot.
