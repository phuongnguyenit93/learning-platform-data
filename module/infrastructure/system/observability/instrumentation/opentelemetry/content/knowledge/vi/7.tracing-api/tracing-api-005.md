# Phân biệt thoát Scope với kết thúc Span

Trong OpenTelemetry Java, `Scope` và `Span` thường xuất hiện cạnh nhau trong cùng một khối `try` nhưng chúng quản lý hai vòng đời khác nhau. `Scope.close()` khôi phục `Context` trước đó của luồng thực thi. `Span.end()` kết thúc hoạt động được đo và hoàn tất vòng đời span trong tracing SDK. Đóng Scope không kết thúc Span; kết thúc Span cũng không tự đóng Scope.

Phân biệt đúng hai thao tác giúp trace có quan hệ cha-con chính xác, tránh context rò sang request tiếp theo khi dùng thread pool và bảo đảm span được kết thúc kể cả khi mã nghiệp vụ phát sinh exception. Trong ứng dụng Java/Spring Boot, quy tắc này áp dụng cho instrumentation thủ công cũng như các đoạn mã bổ sung context quanh tác vụ bất đồng bộ.

## 1. Span và Scope giải quyết hai vấn đề khác nhau

**Span** biểu diễn một thao tác có thời điểm bắt đầu và kết thúc. Nó có tên, SpanContext, quan hệ parent/child hoặc links, attributes, events và trạng thái. Mã tạo span bằng `tracer.spanBuilder(...).startSpan()` và phải gọi `span.end()` khi thao tác được biểu diễn đã hoàn tất.

**Scope** biểu diễn khoảng thời gian một `Context` được đặt làm context hiện hành trong luồng thực thi. Khi gọi `span.makeCurrent()`, OpenTelemetry tạo context mới chứa span đó và trả về một `Scope`. Khi gọi `scope.close()`, context hiện hành trước đó được khôi phục.

| Thao tác | Tác dụng | Không thực hiện |
|---|---|---|
| `span.makeCurrent()` | Đặt span vào context hiện hành và trả về Scope quản lý việc khôi phục | Không kết thúc span |
| `scope.close()` | Khôi phục context đã hiện hành trước khi Scope được mở | Không gọi `span.end()` và không xuất span |
| `span.end()` | Kết thúc span; SDK có thể chuyển span đã hoàn tất đến SpanProcessor | Không đóng Scope hoặc tự khôi phục context |

`startSpan()` tự nó không đặt span thành current. Nếu muốn các span được tạo bên trong tự động nhận span này làm parent, cần gọi `makeCurrent()` và giữ Scope trong đúng phạm vi xử lý. Nếu chỉ cần tạo span độc lập hoặc truyền context một cách tường minh, có thể không đặt nó thành current, nhưng vẫn phải quản lý `end()`.

## 2. Mẫu cơ bản: đóng Scope trong try-with-resources, kết thúc Span trong finally

Mẫu thường dùng trong mã Java là:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderService {
    private final Tracer tracer;

    public OrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    public Order createOrder(CreateOrderCommand command) {
        Span span = tracer.spanBuilder("orders.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", command.channel());
            return persistOrder(command);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private Order persistOrder(CreateOrderCommand command) {
        // Logic lưu đơn hàng.
        return new Order();
    }
}
```

Trình tự khi chạy bình thường:

1. `startSpan()` tạo span và ghi nhận thời điểm bắt đầu.
2. `makeCurrent()` đặt span vào context hiện hành và trả về Scope.
3. Mã nghiệp vụ chạy trong khi span là `Span.current()`.
4. Khi rời khối `try`, try-with-resources gọi `scope.close()` và khôi phục context trước đó.
5. Khối `finally` gọi `span.end()` để kết thúc span.

Nếu mã nghiệp vụ ném `RuntimeException`, Java vẫn đóng Scope trước khi chạy `catch`; sau đó exception được ghi nhận trên span và trạng thái được đặt thành `ERROR`. Cuối cùng, `finally` vẫn kết thúc span. `span.end()` vì vậy không bị bỏ sót khi có lỗi.

`Scope` triển khai `AutoCloseable`, nên try-with-resources là cách quản lý được khuyến nghị. Không nên dựa vào garbage collection để đóng Scope hoặc kết thúc Span.

## 3. Đóng Scope không đồng nghĩa kết thúc Span

Một span có thể tiếp tục tồn tại sau khi Scope đã đóng. Ví dụ, mã có thể tạm đặt span thành current trong lúc chuẩn bị request, đóng Scope để trả context cho caller, rồi kết thúc span sau khi một phần công việc khác hoàn tất. Scope chỉ điều khiển context hiện hành; Span quản lý thời lượng của thao tác.

Ngược lại, gọi `span.end()` trong khi Scope vẫn đang mở cũng không tự khôi phục context. Span đã kết thúc vẫn có thể còn được tham chiếu bởi context hiện hành cho đến khi Scope được đóng. Vì vậy, mã tiếp theo trong cùng Scope có thể vẫn thấy span đó qua `Span.current()`, dù span đã kết thúc. Đây thường là dấu hiệu quản lý vòng đời chưa đúng: hãy đóng Scope khi kết thúc phạm vi context và gọi `end()` khi thao tác đo lường thực sự hoàn tất.

Hai trường hợp cần nhớ:

- **Scope đóng trước, Span kết thúc sau**: hợp lệ khi phạm vi context kết thúc trước thời điểm công việc đo lường hoàn tất, chẳng hạn span bao trùm một tác vụ bất đồng bộ.
- **Span kết thúc trước, Scope đóng sau**: có thể xảy ra về mặt API nhưng dễ khiến context hiện hành tiếp tục trỏ đến span đã kết thúc. Nên tránh và không dùng `end()` như cách đóng Scope.

## 4. Scope lồng nhau khôi phục context theo thứ tự ngược

Khi một span con được tạo trong lúc span cha là current, span con sẽ lấy context hiện hành làm parent. Mỗi lần `makeCurrent()` tạo một Scope riêng. Đóng Scope bên trong sẽ khôi phục context của Scope bên ngoài; đóng Scope ngoài cùng sẽ khôi phục context ban đầu.

```java
Span parent = tracer.spanBuilder("orders.create").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("inventory.reserve").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        reserveInventory();
    } catch (RuntimeException exception) {
        child.recordException(exception);
        child.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        child.end();
    }

    // Sau khi childScope đóng, parent lại là Span.current().
    continueOrderWorkflow();
} catch (RuntimeException exception) {
    parent.recordException(exception);
    parent.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    parent.end();
}
```

Thứ tự đóng Scope tuân theo cấu trúc lồng nhau: child trước, parent sau. Việc kết thúc span cũng được quản lý riêng: span con kết thúc khi thao tác con xong; span cha kết thúc khi toàn bộ thao tác cha xong. Không dùng một Scope chung để đại diện cho nhiều span.

## 5. Vì sao phải khôi phục Context?

OpenTelemetry Java cung cấp `Context.current()` để lấy context hiện hành và `Span.current()` để lấy span từ context đó. Trong ứng dụng server, mỗi request có thể chạy trên thread được tái sử dụng. Nếu Scope không được đóng, context của request trước có thể tiếp tục hiện hành khi thread xử lý request sau.

Hậu quả có thể gồm:

- Span của request mới bị gắn nhầm parent từ request cũ.
- Log correlation lấy nhầm trace ID hoặc span ID.
- Các span được tạo trong tác vụ tiếp theo xuất hiện ở vị trí sai trong trace.
- Context hoặc baggage của một request vô tình xuất hiện trong một request khác.

Đóng Scope khôi phục context đã có trước khi mở Scope, kể cả khi khối xử lý thoát bằng exception. Đây là lý do quan trọng để dùng try-with-resources thay vì gọi `makeCurrent()` rồi quên `close()`.

`Scope.close()` cần được gọi trong cùng phạm vi thực thi đã mở nó. Không lưu Scope vào biến dùng chung, không chuyển Scope sang thread khác và không đóng Scope của request này trong callback của request khác. Với thread pool, hãy mở và đóng Scope bên trong chính tác vụ được thực thi.

## 6. Context propagation trong tác vụ bất đồng bộ

Scope thường có phạm vi ngắn quanh một đoạn xử lý đồng bộ. Khi chuyển công việc sang executor hoặc callback, context cần được truyền sang tác vụ mới. Không nên giữ một Scope đang mở xuyên qua nhiều thread hoặc đợi một future trong khi Scope vẫn chiếm context của thread xử lý request.

Có thể chụp context chứa span rồi bọc tác vụ bằng `Context.wrap(...)`:

```java
Span span = tracer.spanBuilder("orders.enrich").startSpan();
Context taskContext = Context.current().with(span);

try {
    executor.execute(taskContext.wrap(() -> {
        // Context được kích hoạt trong thời gian task chạy.
        // Span.current() ở đây là span orders.enrich.
        enrichOrder();
    }));
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    span.end();
    throw exception;
}

// Chỉ kết thúc span sau khi công việc bất đồng bộ và các phần việc
// thuộc span này đã hoàn tất; ví dụ gọi end trong completion callback.
```

`Context.wrap(Runnable)` kích hoạt context đã chụp trong thời gian Runnable chạy và khôi phục context của thread executor khi Runnable kết thúc. Không cần chuyển Scope đã mở ở thread gửi sang thread nhận. Trong mã thực tế, cần gắn `span.end()` vào điểm hoàn tất của future/callback và xử lý cả trường hợp submit thất bại, tác vụ bị hủy hoặc ném exception để span không bị bỏ quên.

Nếu dùng Spring `@Async`, `CompletableFuture`, Reactor hoặc framework bất đồng bộ khác, hãy dùng instrumentation và context-propagation integration tương thích với phiên bản đang triển khai. Đối với Reactor, context của reactive pipeline có quy tắc riêng; không giả định thread-local Scope được giữ nguyên qua mọi operator hoặc scheduler switch.

## 7. Span kết thúc khi nào?

Span nên kết thúc khi thao tác mà nó mô tả đã hoàn tất, bao gồm kết quả thành công hoặc thất bại. Không kết thúc span chỉ vì một khối Scope đã đóng, và không kéo dài span chỉ để giữ context current khi mã không còn cần context đó.

| Tình huống | Thời điểm đóng Scope | Thời điểm gọi `Span.end()` |
|---|---|---|
| Xử lý đồng bộ trong một method | Khi rời khối xử lý | Ngay sau khi method hoàn tất hoặc thất bại |
| Span cha chứa span con đồng bộ | Đóng Scope con trước, rồi Scope cha | Kết thúc span con sau thao tác con; kết thúc span cha sau toàn bộ workflow |
| Tác vụ được gửi sang executor | Scope của task đóng khi task kết thúc | Khi toàn bộ công việc thuộc span đã hoàn tất |
| Không gọi `makeCurrent()` | Không có Scope do span này tạo | Vẫn gọi `end()` khi thao tác kết thúc |
| Span no-op hoặc không recording | Scope có thể là no-op và vẫn dùng try-with-resources | Vẫn gọi `end()` theo cùng quy tắc vòng đời |

`Span.end()` hoàn tất span trong SDK và có thể kích hoạt `SpanProcessor.onEnd`. Với `BatchSpanProcessor`, dữ liệu thường được đưa vào hàng đợi để xuất theo lô. Do đó, `end()` không có nghĩa backend đã nhận span và cũng không thay thế thao tác flush/shutdown SDK khi ứng dụng dừng.

## 8. Những lỗi thường gặp

- **Chỉ gọi `scope.close()`**: context được khôi phục nhưng span chưa kết thúc; span có thể không được gửi đến processor và tài nguyên liên quan có thể bị giữ lâu hơn cần thiết.
- **Chỉ gọi `span.end()`**: span kết thúc nhưng context hiện hành chưa được khôi phục; mã sau đó có thể vẫn thấy span đã kết thúc là current.
- **Không đóng Scope khi exception xảy ra**: context có thể rò sang xử lý khác trên cùng thread. Dùng try-with-resources.
- **Đóng Scope ở thread khác**: việc khôi phục context không diễn ra đúng phạm vi thread đã mở Scope. Hãy wrap tác vụ để mỗi thread tự kích hoạt và khôi phục context của nó.
- **Kết thúc span cha quá sớm**: span con hoặc phần việc bất đồng bộ có thể vẫn đang chạy, làm thời lượng và quan hệ trace không phản ánh đúng workflow.
- **Tạo span nhưng không làm current**: các span tạo sau đó không tự động trở thành con của span này nếu không truyền context một cách tường minh.
- **Nhầm `end()` với export hoàn tất**: exporter batch có thể vẫn đang giữ dữ liệu chờ gửi; cần quản lý vòng đời SDK riêng.
- **Instrument thủ công trùng với auto instrumentation**: tạo span lồng nhau không cần thiết hoặc đo cùng một thao tác hai lần. Kiểm tra span do Java agent hoặc Spring instrumentation đã tạo trước khi bổ sung span thủ công.

## 9. Kiểm thử Scope và Span lifecycle

Có thể kiểm thử hai trách nhiệm độc lập:

1. **Kiểm tra Scope**: đặt một span làm current, xác nhận `Span.current()` trả về span đó trong khối; sau khi Scope đóng, xác nhận context trước đó được khôi phục.
2. **Kiểm tra Span**: dùng SDK test hoặc in-memory exporter, tạo span, đóng Scope, gọi `end()` và xác nhận span đã hoàn tất được nhận bởi exporter.
3. **Kiểm tra exception**: cho mã nghiệp vụ ném exception và xác nhận Scope vẫn đóng, span vẫn được kết thúc và exception được ghi nhận theo chính sách.
4. **Kiểm tra lồng nhau**: xác nhận span con là current bên trong Scope con, span cha trở lại current sau khi Scope con đóng và context ban đầu trở lại sau khi Scope cha đóng.
5. **Kiểm tra async**: xác nhận tác vụ executor nhìn thấy context đã truyền, context của thread executor được khôi phục sau tác vụ và span chỉ kết thúc khi công việc hoàn tất.

Không cần Collector hoặc backend production cho unit test lifecycle. In-memory exporter đủ để kiểm tra span được kết thúc và chuyển qua processor; kiểm thử tích hợp riêng mới xác nhận dữ liệu thực sự đi qua exporter và Collector.

## Checklist sử dụng

- [ ] Gọi `startSpan()` để tạo span và gọi `makeCurrent()` chỉ khi cần đặt span thành current.
- [ ] Dùng try-with-resources để đóng Scope tự động.
- [ ] Hiểu `Scope.close()` chỉ khôi phục Context trước đó.
- [ ] Gọi `Span.end()` khi thao tác được đo hoàn tất, kể cả khi có exception.
- [ ] Đóng Scope con trước Scope cha; kết thúc mỗi span theo thời điểm hoàn tất riêng.
- [ ] Không giữ hoặc đóng Scope qua thread khác.
- [ ] Truyền Context qua executor/callback bằng cơ chế propagation phù hợp.
- [ ] Không nhầm `Span.end()` với việc exporter đã gửi xong dữ liệu.
- [ ] Kiểm tra auto instrumentation trước khi tạo span thủ công trùng lặp.

Scope quản lý nơi context hiện hành có hiệu lực; Span quản lý thời lượng của thao tác được quan sát. Đóng Scope đúng lúc giữ cho context của request được cô lập và khôi phục chính xác. Kết thúc Span đúng lúc giúp SDK nhận được span hoàn chỉnh với thời lượng và trạng thái đúng. Hai thao tác thường nằm cạnh nhau trong mã Java, nhưng phải được quản lý như hai trách nhiệm độc lập.
