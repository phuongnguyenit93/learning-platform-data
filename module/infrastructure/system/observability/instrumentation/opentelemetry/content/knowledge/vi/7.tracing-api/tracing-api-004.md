# Kích hoạt span bằng makeCurrent và đóng Scope

OpenTelemetry Java dùng **Context** để giữ ngữ cảnh thực thi hiện tại, trong đó có span đang hoạt động. Khi tạo một span, gọi `span.makeCurrent()` để kích hoạt span đó trong luồng xử lý hiện tại. Lời gọi trả về một đối tượng `Scope`; khi đóng Scope, OpenTelemetry khôi phục Context trước đó.

Trong Java/Spring Boot, cách dùng phổ biến là đặt `makeCurrent()` trong khối `try-with-resources`. Cấu trúc này bảo đảm Scope được đóng kể cả khi nghiệp vụ trả về bình thường hay ném exception. Cần nhớ rằng **đóng Scope và kết thúc Span là hai thao tác riêng**: Scope quản lý Context hiện hành, còn `span.end()` kết thúc vòng đời span và cho phép SDK xử lý dữ liệu span đã hoàn tất.

## 1. Context hiện hành và span đang hoạt động

Một trace có thể chứa nhiều span. Khi xử lý request HTTP, instrumentation của server thường tạo span đại diện cho request và kích hoạt span đó trong Context hiện hành. Các thao tác được thực hiện bên trong request có thể tạo span con.

Context hiện hành là ngữ cảnh mà mã đang chạy có thể truy xuất thông qua `Context.current()`. Với tracing, `Span.current()` trả về span được gắn với Context hiện hành. Nếu không có span hợp lệ, API trả về một span không ghi nhận (invalid/no-op) thay vì yêu cầu mã ứng dụng tự kiểm tra null.

Ví dụ về quan hệ:

```mermaid
flowchart TD
    A[HTTP server span] --> B[Order processing span]
    B --> C[Inventory lookup span]
    B --> D[Payment client span]
```

Khi span cha được kích hoạt, các span mới được tạo trong Context hiện hành thường kế thừa quan hệ cha đó. Vì vậy, `makeCurrent()` không chỉ giúp truy xuất span hiện tại mà còn quyết định parent context mặc định cho các span được tạo tiếp theo.

## 2. Vai trò của makeCurrent()

`Span.makeCurrent()` thực hiện hai việc:

1. Tạo một Scope gắn span với Context hiện hành của luồng đang chạy.
2. Trả về Scope để mã ứng dụng có thể khôi phục Context trước đó khi hoàn tất vùng xử lý.

Ví dụ tối giản:

```java
Span span = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    Span current = Span.current();
    // current là span order.validate trong khối này.
    validateOrder();
} finally {
    span.end();
}
```

Trong khối `try`, `Span.current()` trả về span vừa kích hoạt. Khi rời khối, `Scope.close()` được gọi tự động và Context trước đó được khôi phục. Sau đó, khối `finally` gọi `span.end()` để kết thúc span.

Không nên hiểu `makeCurrent()` là thao tác bắt đầu span. Span đã được tạo bởi `startSpan()`; `makeCurrent()` chỉ kích hoạt span đó làm span hiện hành. Tương tự, `Scope.close()` không kết thúc span. Nếu quên gọi `span.end()`, span có thể không được xuất như mong đợi dù Context đã được khôi phục.

## 3. Vòng đời của Span và Scope

Span và Scope có vòng đời liên quan nhưng độc lập:

| Thao tác | Mục đích | Kết quả |
| --- | --- | --- |
| `startSpan()` | Tạo span mới | Span bắt đầu, có SpanContext |
| `makeCurrent()` | Kích hoạt span trong Context hiện hành | Trả về Scope |
| `Scope.close()` | Khôi phục Context trước đó | Span không còn là span hiện hành trong vùng đó |
| `span.end()` | Kết thúc span | Span được đánh dấu hoàn tất để processor/exporter xử lý |

Luồng xử lý chuẩn:

```mermaid
sequenceDiagram
    participant App as Application
    participant Span as Span
    participant Context as Current Context
    App->>Span: startSpan()
    App->>Context: span.makeCurrent()
    Note over Context: Span trở thành current
    App->>App: Thực thi nghiệp vụ
    App->>Context: Scope.close()
    Note over Context: Khôi phục context trước đó
    App->>Span: span.end()
    Note over Span: Span hoàn tất
```

Thông thường, Scope được đóng trước khi span kết thúc. Nếu kết thúc span khi nó vẫn đang là span hiện hành, các lời gọi tiếp theo trong cùng vùng có thể nhìn thấy một span đã kết thúc cho đến khi Scope được đóng. Điều này làm ranh giới ngữ cảnh khó hiểu và dễ tạo instrumentation sai.

## 4. Dùng try-with-resources để đóng Scope

Java cung cấp `try-with-resources` để tự động gọi `close()` trên tài nguyên triển khai `AutoCloseable`. `Scope` được thiết kế để dùng theo cách này.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Scope;

Span span = tracer.spanBuilder("order.calculate-total").startSpan();

try (Scope scope = span.makeCurrent()) {
    calculateTotal();
} finally {
    span.end();
}
```

Cấu trúc này có ba ưu điểm:

- Scope luôn được đóng khi khối try kết thúc.
- Context trước đó được khôi phục kể cả khi phương thức nghiệp vụ ném exception.
- Việc kết thúc span được đặt trong `finally`, nên không phụ thuộc nhánh return hoặc exception.

Tránh viết:

```java
Scope scope = span.makeCurrent();
doWork();
scope.close();
span.end();
```

Nếu `doWork()` ném exception, `scope.close()` và `span.end()` có thể không được gọi. Với thread pool, Scope bị bỏ quên còn có thể khiến tác vụ tiếp theo trên cùng thread nhận nhầm Context của request trước.

## 5. Ví dụ đầy đủ trong service Spring Boot

Giả sử một service cần giữ hàng trong kho. Agent có thể đã tạo span HTTP server; service tạo thêm span nghiệp vụ `inventory.reserve`. Span này sẽ là span con của span hiện hành nếu Context được truyền đúng.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    private final Tracer tracer;
    private final InventoryRepository repository;

    public InventoryService(
            OpenTelemetry openTelemetry,
            InventoryRepository repository) {
        this.tracer = openTelemetry.getTracer(
            "com.example.inventory",
            "1.0.0"
        );
        this.repository = repository;
    }

    public Reservation reserve(String sku, int quantity) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.sku", sku);
            span.setAttribute("inventory.quantity", quantity);

            Reservation result = repository.reserve(sku, quantity);
            span.setAttribute("inventory.reservation.result", "success");
            return result;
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

Các điểm cần chú ý:

- `Tracer` được tạo một lần từ OpenTelemetry đã được cấu hình và inject vào service.
- Span được tạo trước khối `try`.
- `makeCurrent()` kích hoạt span trong thời gian thực hiện nghiệp vụ.
- Các thuộc tính mô tả thao tác được gắn vào span.
- Nếu xảy ra lỗi, exception được ghi lại và status được đặt thành `ERROR`.
- Scope được đóng trước khi khối `finally` kết thúc span.

Trong ứng dụng thực tế, nên dùng tên span ổn định như `inventory.reserve`. Không đưa SKU hoặc order ID vào tên span vì tên có cardinality cao; các giá trị phù hợp có thể được gắn làm attributes nếu không vi phạm chính sách dữ liệu.

## 6. Tạo span con khi span cha đang current

Khi một span đang được kích hoạt, gọi `startSpan()` từ tracer thường dùng Context hiện hành làm parent mặc định. Không cần truyền trace ID hoặc span ID bằng tay.

```java
Span parent = tracer.spanBuilder("order.process").startSpan();

try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("inventory.lookup").startSpan();

    try (Scope childScope = child.makeCurrent()) {
        inventoryRepository.findAvailableItems();
    } finally {
        child.end();
    }

    paymentClient.authorize();
} finally {
    parent.end();
}
```

Trong ví dụ này:

1. Span `order.process` được kích hoạt.
2. Span `inventory.lookup` được tạo trong Context của parent nên trở thành span con.
3. Scope của child đóng và khôi phục Context của parent.
4. Lời gọi `paymentClient.authorize()` tiếp tục chạy trong Context của parent.
5. Parent Scope đóng và Context trước đó được khôi phục.
6. Parent span kết thúc.

Các Scope lồng nhau cần được đóng theo thứ tự ngược với thứ tự mở (LIFO). Cấu trúc `try-with-resources` lồng nhau giúp duy trì thứ tự này. Không lưu Scope vào field của singleton Spring service hoặc dùng lại Scope cho request khác.

## 7. Context được khôi phục như thế nào?

Mỗi lần gọi `makeCurrent()`, OpenTelemetry lưu lại Context hiện hành trước đó và thiết lập Context mới. Khi Scope đóng, Context đã lưu được khôi phục.

Ví dụ:

```java
Span first = tracer.spanBuilder("first").startSpan();
Span second = tracer.spanBuilder("second").startSpan();

try (Scope firstScope = first.makeCurrent()) {
    // Span.current() là first.

    try (Scope secondScope = second.makeCurrent()) {
        // Span.current() là second.
    }

    // Scope của second đã đóng, Span.current() lại là first.
} finally {
    first.end();
    second.end();
}
```

Ví dụ trên minh họa việc khôi phục Context, nhưng span `second` được tạo trước khi `first` được kích hoạt nên không phải span con của `first`. Nếu muốn `second` là span con, hãy tạo nó sau khi `first` đã current.

Điểm này cho thấy thứ tự tạo span và thứ tự kích hoạt span có ý nghĩa khác nhau. Parent mặc định được xác định từ Context tại thời điểm `startSpan()`, không phải từ Scope được mở sau đó.

## 8. Đọc span hiện hành bằng Span.current()

Mã nghiệp vụ hoặc helper có thể truy cập span hiện hành mà không cần nhận Span qua mọi chữ ký phương thức:

```java
Span currentSpan = Span.current();

if (currentSpan.getSpanContext().isValid()) {
    currentSpan.setAttribute("order.validation", "passed");
}
```

Cách này tiện cho helper ở sâu trong call stack, nhưng cần dùng có chủ đích:

- Không giả định lúc nào cũng có span hợp lệ. Một tác vụ nền có thể chạy ngoài request.
- Kiểm tra `SpanContext.isValid()` khi cần biết có trace context hợp lệ.
- Không dùng `Span.current()` làm nơi lưu trạng thái nghiệp vụ dài hạn.
- Không giữ một span hiện hành trong field hoặc static variable để dùng cho request sau.

Nếu một phương thức cần tạo span mới, hãy dùng Tracer được inject và để Context hiện hành xác định parent mặc định.

## 9. Đóng Scope khi có exception hoặc return sớm

`try-with-resources` đóng Scope khi:

- Khối xử lý kết thúc bình thường.
- Có lệnh `return` trong khối.
- Exception được ném ra khỏi khối.
- Một khối try lồng nhau kết thúc.

Ví dụ có return sớm:

```java
Span span = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    if (order == null) {
        span.setAttribute("order.validation", "missing");
        return ValidationResult.invalid();
    }

    return validate(order);
} finally {
    span.end();
}
```

Dù có return sớm, Java vẫn đóng Scope trước khi thực thi phần `finally`. Do đó Context được khôi phục và span được kết thúc.

Nếu xử lý nhiều loại exception, có thể ghi exception vào span rồi ném lại để tầng trên xử lý. Tránh nuốt exception chỉ để span có status thành công. Trạng thái telemetry phải phản ánh kết quả nghiệp vụ thực tế.

## 10. Scope trong tác vụ bất đồng bộ

Context của OpenTelemetry gắn với luồng thực thi hiện hành theo context storage của runtime. Khi mã chuyển sang thread khác, Context không tự động được đảm bảo truyền trong mọi trường hợp.

Với executor hoặc callback tùy chỉnh, có thể capture Context khi span đang current rồi bọc tác vụ bằng `Context.wrap`:

```java
try (Scope scope = span.makeCurrent()) {
    Context taskContext = Context.current();

    executor.execute(taskContext.wrap(() -> {
        Span child = tracer.spanBuilder("inventory.async-check").startSpan();

        try (Scope childScope = child.makeCurrent()) {
            inventoryRepository.checkAvailability();
        } finally {
            child.end();
        }
    }));
}
```

`taskContext.wrap(...)` thiết lập Context đã capture trong thời gian Runnable chạy và khôi phục Context của thread worker khi Runnable kết thúc. Scope của span con tiếp tục quản lý vòng đời Context bên trong tác vụ.

Ví dụ này minh họa truyền Context, nhưng cần quản lý vòng đời parent span. Nếu parent kết thúc trước khi tác vụ bất đồng bộ hoàn tất, trace có thể chứa span con hoàn tất sau span cha. Hãy giữ parent span mở cho đến khi công việc thuộc phạm vi của nó hoàn tất, hoặc thiết kế quan hệ bằng Link nếu công việc độc lập và không nên là span con.

Với CompletableFuture, reactive pipeline hoặc framework đã có instrumentation, hãy ưu tiên cơ chế context propagation được framework và OpenTelemetry integration hỗ trợ. Không tự bọc mọi callback nếu agent/starter đã làm việc đó, vì có thể tạo hành vi lồng Context khó dự đoán.

## 11. Không để Scope rò rỉ qua thread pool

Thread pool tái sử dụng worker thread cho nhiều tác vụ. Nếu một tác vụ mở Scope rồi không đóng, Context có thể tồn tại trên thread sau khi tác vụ kết thúc. Tác vụ tiếp theo có thể bị gắn vào trace sai.

Các nguyên tắc:

- Luôn dùng try-with-resources cho Scope.
- Không lưu Scope vào biến instance của Spring singleton.
- Không mở Scope ở một thread rồi đóng Scope ở thread khác.
- Không chuyển Scope qua callback hoặc message.
- Truyền Context đã capture bằng cơ chế wrap phù hợp.
- Kiểm tra Context được khôi phục khi tác vụ hoàn tất hoặc lỗi.

Scope đại diện cho một vùng kích hoạt Context trong luồng thực thi, không phải đối tượng đại diện cho request hoặc span có thể chia sẻ tùy ý giữa các thread.

## 12. Scope và Span không phải một

Hai lỗi phổ biến là đóng Scope nhưng quên kết thúc span, hoặc kết thúc span nhưng quên đóng Scope.

| Trường hợp | Hệ quả |
| --- | --- |
| Đóng Scope, không gọi `span.end()` | Context được khôi phục nhưng span có thể không hoàn tất và không được export |
| Gọi `span.end()`, không đóng Scope | Span hoàn tất nhưng Context hiện hành có thể vẫn tham chiếu span đó |
| Không làm cả hai | Span không hoàn tất và Context có thể bị rò rỉ |
| Đóng Scope rồi gọi `span.end()` | Context được khôi phục và span kết thúc đúng vòng đời |

Mẫu chuẩn:

```java
Span span = tracer.spanBuilder("operation").startSpan();

try (Scope scope = span.makeCurrent()) {
    performOperation();
} finally {
    span.end();
}
```

Khi có exception:

```java
Span span = tracer.spanBuilder("operation").startSpan();

try (Scope scope = span.makeCurrent()) {
    performOperation();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Nếu chữ ký phương thức không cho phép ném lại một checked exception, cần xử lý hoặc chuyển đổi exception theo hợp đồng của ứng dụng. Không nên thay đổi lỗi nghiệp vụ chỉ để phù hợp ví dụ tracing.

## 13. Tương tác với Java agent và Spring Boot

Khi dùng OpenTelemetry Java agent, instrumentation HTTP server có thể tạo span và kích hoạt nó trước khi gọi controller. Mã controller và service chạy trong Context đó. Khi mã nghiệp vụ tạo span thủ công và gọi `makeCurrent()`, span mới thường trở thành con của span server.

Với Spring Boot starter hoặc SDK tự quản lý, cần xác nhận cơ chế tích hợp có thiết lập Context hiện hành cho request hay không. Nếu không có instrumentation ở ranh giới HTTP, span thủ công có thể trở thành root span thay vì span con của request.

Một số điểm cần kiểm tra:

- Chỉ có một cơ chế quản lý SDK và global OpenTelemetry instance.
- Agent/starter có instrument server framework đang dùng.
- Custom span được tạo trong đúng Context của request.
- Scope đóng trước khi request thread được trả về pool.
- Context được truyền qua executor, scheduler và message listener.
- Không tạo span thủ công trùng với span do agent đã tạo.

Nếu agent đã tạo span cho HTTP client, không cần tạo thêm span thủ công bao quanh cùng lời gọi chỉ để đo thời gian. Có thể tạo span nghiệp vụ bao quanh cả quy trình nếu nó thể hiện một thao tác có ý nghĩa khác.

## 14. Đặt tên và attributes cho span đang current

Khi span được kích hoạt, có thể thêm attributes, events và status trong suốt thời gian thao tác:

```java
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.type", "express");
    span.addEvent("inventory.reservation.started");

    Reservation reservation = reserveInventory();

    span.setAttribute("inventory.reservation.result", "success");
    span.addEvent("inventory.reservation.completed");
}
```

Nên đặt tên span theo thao tác ổn định, chẳng hạn `inventory.reserve` hoặc `payment.authorize`. Không đưa ID request, user ID hoặc order ID vào tên span. Những giá trị cần thiết có thể được gắn thành attributes sau khi đánh giá cardinality và quyền riêng tư.

Không ghi toàn bộ payload, credential hoặc dữ liệu cá nhân vào span. Attributes cần tuân thủ semantic conventions khi có quy ước tương ứng; thuộc tính nghiệp vụ riêng nên dùng namespace rõ ràng.

## 15. Lỗi thường gặp khi dùng makeCurrent và Scope

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Span con trở thành root | Tạo span khi parent chưa current hoặc Context bị mất | Kích hoạt parent trước khi tạo child |
| Request sau gắn nhầm span | Scope trước không được đóng | Dùng try-with-resources và kiểm tra mọi nhánh |
| Không thấy span ở backend | Quên gọi `span.end()` hoặc exporter không hoạt động | Kết thúc span trong finally, kiểm tra pipeline |
| Span đã end nhưng current vẫn trỏ tới nó | Gọi end nhưng quên Scope.close | Đóng Scope trước khi end |
| Trace đứt ở executor | Context không được truyền sang thread worker | Capture và wrap Context hoặc dùng integration hỗ trợ |
| Span con hoàn tất sau parent | Parent kết thúc trước tác vụ async | Quản lý lifecycle hoặc dùng Span Link phù hợp |
| Có span trùng | Agent và custom instrumentation cùng đo thao tác | Xác định ranh giới trách nhiệm của từng instrumentation |
| Scope đóng sai thứ tự | Scope lồng nhau không theo LIFO | Dùng try-with-resources lồng nhau |

Khi điều tra, có thể ghi nhận Trace ID và Span ID của `Span.current()` trong môi trường thử nghiệm. Tránh ghi dữ liệu nhạy cảm hoặc tạo log quá nhiều trong production chỉ để kiểm tra Context.

## 16. Checklist triển khai

- [ ] Tạo span bằng `tracer.spanBuilder(...).startSpan()`.
- [ ] Kích hoạt span bằng `span.makeCurrent()` trong vùng xử lý phù hợp.
- [ ] Dùng `try-with-resources` để Scope luôn được đóng.
- [ ] Gọi `span.end()` trong `finally`.
- [ ] Ghi exception và đặt status lỗi khi thao tác thất bại.
- [ ] Tạo span con sau khi parent đã current.
- [ ] Đóng Scope lồng nhau theo thứ tự LIFO.
- [ ] Không lưu Scope hoặc span hiện hành trong field dùng chung.
- [ ] Capture và truyền Context qua các ranh giới bất đồng bộ.
- [ ] Quản lý thời gian sống của parent span so với tác vụ con.
- [ ] Kiểm tra Context được khôi phục khi request kết thúc.
- [ ] Tránh span trùng với instrumentation tự động.
- [ ] Dùng tên span và attributes ổn định, không chứa dữ liệu nhạy cảm.

`makeCurrent()` và `Scope` là cặp cơ chế cốt lõi để quản lý Context trong OpenTelemetry Java. Kích hoạt span đúng thời điểm giúp span con kế thừa parent và log có thể liên kết với trace hiện hành; đóng Scope đúng cách khôi phục Context cho phần xử lý tiếp theo. Khi luôn đóng Scope bằng try-with-resources và kết thúc span riêng trong `finally`, ứng dụng Spring Boot giữ được ranh giới trace rõ ràng ngay cả khi có exception, return sớm hoặc chuyển sang tác vụ bất đồng bộ.
