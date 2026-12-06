# Tạo span gốc và span con từ ngữ cảnh hiện tại

Một yêu cầu tạo đơn hàng trong ứng dụng Java/Spring Boot có thể đi qua nhiều bước: API nhận request, service kiểm tra đơn, service kho giữ hàng, client gọi cổng thanh toán và repository ghi dữ liệu. Để biết thời gian nằm ở bước nào, trace cần biểu diễn các bước đó thành những span có quan hệ cha-con.

OpenTelemetry Tracing API cho phép tạo span từ `Tracer`. Khi gọi `startSpan()`, span mới mặc định lấy parent từ `Context.current()`. Nếu một span đang active, span mới trở thành span con của nó. Sau khi tạo span, gọi `makeCurrent()` để đặt span đó vào context trong phạm vi xử lý; các span tiếp theo được tạo trong phạm vi này sẽ tiếp tục cây trace. Khi hoàn tất, phải đóng `Scope` để khôi phục context trước đó và gọi `span.end()` để kết thúc span.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, hiểu đúng cách tạo root span và child span giúp nối hành trình yêu cầu xuyên dịch vụ, giữ trace context trong xử lý đồng bộ và bất đồng bộ, và tránh vô tình tách một hành động nghiệp vụ thành nhiều trace không liên quan.

## 1. Trace, Span và Context

**Trace** là toàn bộ hành trình của một lần thực thi có liên quan. Trace gồm một hoặc nhiều span. **Span** mô tả một đơn vị công việc có thời điểm bắt đầu, thời điểm kết thúc, tên, loại, attributes, events và trạng thái. Span có thể có một parent span hoặc không có parent nếu đó là root span.

Mỗi span có `span_id` riêng. Các span trong cùng trace chia sẻ `trace_id`. Child span lưu quan hệ với parent thông qua parent span ID. Cấu trúc này giúp giao diện tracing thể hiện cây thực thi và tính thời lượng từng bước.

`Context` là đối tượng mang thông tin thực thi xuyên qua các lời gọi. Trong tracing, context thường chứa span hiện tại và có thể chứa baggage hoặc các giá trị context khác. `Context.current()` trả về context đang gắn với luồng thực thi hiện tại. `Span.current()` lấy span hiện tại từ context đó.

```mermaid
flowchart TD
    R[Root span: HTTP POST /orders] --> A[Child: order.create]
    A --> B[Child: inventory.reserve]
    A --> C[Child: payment.authorize]
    A --> D[Child: order.persist]
```

Trong ví dụ, tất cả span có cùng trace ID. Mỗi span có span ID riêng và parent span ID của nó trỏ tới span cha. Root span không có parent span ID.

## 2. Parent mặc định đến từ Context hiện tại

Khi gọi `tracer.spanBuilder("...").startSpan()`, OpenTelemetry mặc định dùng `Context.current()` làm parent context. Nếu context hiện tại chứa một span hợp lệ, span mới sẽ trở thành child span của span đó. Nếu không có span hiện tại, span mới là root span.

Ví dụ một service nghiệp vụ được gọi trong lúc server span đang active:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public OrderService(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public Order create(CreateOrderCommand command) {
        Span span = tracer.spanBuilder("order.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("app.order.channel", command.channel());
            return inventoryClient.reserveAndCreate(command);
        } finally {
            span.end();
        }
    }
}
```

Nếu `OrderService.create()` được gọi khi server span của HTTP request đang active, `order.create` tự động trở thành child span của server span. Khi `inventoryClient` tạo client span trong lúc `order.create` đang current, client span tiếp tục là child của `order.create`.

Điểm quan trọng là parent được xác định khi gọi `startSpan()`. `makeCurrent()` được gọi sau đó để đặt span vừa tạo làm context hiện tại cho các thao tác lồng bên trong. Chỉ gọi `makeCurrent()` mà quên `span.end()` sẽ để span chưa hoàn tất; chỉ gọi `span.end()` mà không đóng `Scope` có thể làm context bị rò sang phần xử lý tiếp theo.

## 3. Tạo root span có chủ đích

Root span đại diện cho điểm bắt đầu của một trace mới. Trong ứng dụng web, Java Agent hoặc framework instrumentation thường tạo server span và extract context từ request đến. Trong trường hợp đó, mã nghiệp vụ nên tạo child span theo context hiện tại.

Root span thủ công thường phù hợp với công việc độc lập không bắt đầu từ một request đang có trace, chẳng hạn:

- Một tác vụ reconciliation chạy theo lịch.
- Một tiến trình batch độc lập.
- Một command nội bộ được kích hoạt ngoài luồng request.
- Một công việc nền cần có trace riêng để điều tra.

Để tạo root span, dùng `setNoParent()`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class ReconciliationJob {
    private final Tracer tracer;

    public ReconciliationJob(Tracer tracer) {
        this.tracer = tracer;
    }

    public void run() {
        Span root = tracer.spanBuilder("inventory.reconciliation")
                .setNoParent()
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = root.makeCurrent()) {
            reconcileWarehouses();
        } catch (RuntimeException exception) {
            root.recordException(exception);
            root.setStatus(io.opentelemetry.api.trace.StatusCode.ERROR);
            throw exception;
        } finally {
            root.end();
        }
    }

    private void reconcileWarehouses() {
        // Thực hiện công việc nghiệp vụ.
    }
}
```

`setNoParent()` chủ động bỏ qua context hiện tại để bắt đầu trace mới. Không dùng nó theo thói quen cho mọi service method: nếu request đã có server span, tạo root mới sẽ làm đứt quan hệ với trace của request và khiến việc điều tra xuyên dịch vụ khó khăn.

Một message consumer cũng không mặc định phải tạo root span. Nếu message mang trace context từ producer, consumer cần extract context đó và tạo span theo parent hoặc link phù hợp. Chỉ tạo root độc lập khi nghiệp vụ thực sự bắt đầu một trace mới.

## 4. Chỉ định parent context tường minh

Thông thường, parent mặc định từ `Context.current()` là đủ. Khi cần tạo span trong một luồng điều khiển mà context không còn current, có thể truyền parent rõ ràng bằng `setParent(Context)`.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context parentContext = Context.current();

Span child = tracer.spanBuilder("payment.authorize")
        .setParent(parentContext)
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

try (Scope scope = child.makeCurrent()) {
    paymentGateway.authorize();
} finally {
    child.end();
}
```

`setParent(parentContext)` yêu cầu span mới kế thừa parent từ context được cung cấp, bất kể context nào đang current tại thời điểm tạo. Context đó có thể đến từ một request, một message đã extract hoặc một công việc được capture trước đó.

Không truyền một context rỗng hoặc context không chứa span hợp lệ nếu mục tiêu là nối span vào trace đang có. Nếu chủ đích là root span, dùng `setNoParent()` để thể hiện ý định rõ ràng.

## 5. Scope là phạm vi kích hoạt span hiện tại

`Span.makeCurrent()` trả về một `Scope`. Khi scope còn mở, span tương ứng là span hiện tại trong context của luồng thực thi. Khi đóng scope, context trước đó được khôi phục.

```java
Span child = tracer.spanBuilder("order.validate").startSpan();
try (Scope scope = child.makeCurrent()) {
    validateAddress();
    validateInventory();
} finally {
    child.end();
}
```

`Scope` và `Span` có hai vòng đời riêng:

- Đóng `Scope` kết thúc phạm vi span đang current và khôi phục context trước đó.
- Gọi `Span.end()` đánh dấu span đã hoàn tất và cho phép processor/exporter xử lý span.

Thông thường nên dùng `try-with-resources` cho Scope và `finally` cho `span.end()`. Cách này bảo đảm context được khôi phục và span được kết thúc cả khi có exception hoặc return sớm.

Không giữ một Scope mở qua thời gian chờ dài, qua nhiều thread hoặc sau khi request kết thúc. Với công việc bất đồng bộ, capture context và activate lại trong thread thực thi thay vì mang nguyên Scope sang thread khác.

## 6. Phân biệt root, child và SpanKind

Quan hệ parent-child mô tả cấu trúc của trace; `SpanKind` mô tả vai trò của span trong tương tác. Các loại thường dùng:

| SpanKind | Khi sử dụng | Ví dụ |
|---|---|---|
| `INTERNAL` | Công việc nội bộ trong một tiến trình | `order.create`, `inventory.reconcile` |
| `SERVER` | Nhận và xử lý request từ bên ngoài | HTTP server request |
| `CLIENT` | Gọi một dịch vụ hoặc hệ thống bên ngoài | HTTP client, database client |
| `PRODUCER` | Phát message hoặc công việc sang hệ thống khác | Gửi Kafka message |
| `CONSUMER` | Nhận và xử lý message | Kafka consumer handler |

Root span có thể là `SERVER`, `CONSUMER` hoặc `INTERNAL` tùy điểm bắt đầu. Child span cũng có thể là `CLIENT`, `INTERNAL` hoặc loại khác phù hợp. Không nên đồng nhất “root” với `SERVER` hay “child” với `INTERNAL`; hai khái niệm này trả lời các câu hỏi khác nhau.

Nếu Java Agent đã tạo server span, mã nghiệp vụ thường chỉ cần thêm span `INTERNAL`. Nếu mã thủ công thực hiện lời gọi ra ngoài mà không có instrumentation tự động, span cho lời gọi đó thường có `CLIENT` hoặc `PRODUCER` phù hợp.

## 7. Ghi attributes, events và trạng thái lỗi

Span có thể mang attributes để mô tả thao tác, events để ghi mốc quan trọng và status để thể hiện kết quả. Hãy ưu tiên thuộc tính theo semantic conventions khi có quy ước tương ứng; thuộc tính nghiệp vụ riêng nên có namespace rõ ràng.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;

Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.payment.method", paymentMethod);
    span.addEvent("payment.request.sent");
    gateway.authorize();
    span.addEvent("payment.authorization.completed");
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

`recordException()` ghi exception event với thông tin lỗi theo quy ước. `setStatus(StatusCode.ERROR)` đánh dấu span thất bại. Không ghi password, token, thông tin thẻ, nội dung request nhạy cảm hoặc dữ liệu cá nhân vào attributes/events. Tránh dùng giá trị có cardinality cao nếu backend phải lập chỉ mục hoặc nhóm dữ liệu theo thuộc tính đó.

Nếu một span không được sample hoặc SDK dùng no-op implementation, `isRecording()` có thể trả về false. Với thao tác bổ sung tốn kém như tạo payload debug hoặc serialize dữ liệu lớn, kiểm tra `span.isRecording()` trước khi thực hiện. Không dùng điều kiện này để bỏ qua logic nghiệp vụ.

## 8. Context propagation qua tác vụ bất đồng bộ

Context hiện tại thường được gắn với thread thực thi. Khi chuyển công việc sang executor hoặc thread pool, context không tự động được bảo đảm truyền qua mọi API bất đồng bộ. Nếu tạo child span trong thread khác mà không capture context, span có thể trở thành root ngoài ý muốn.

Có thể capture context trước khi submit task và bọc Runnable bằng `Context.wrap()`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.Context;

public void notifyCustomerAsync() {
    Context capturedContext = Context.current();

    executor.execute(capturedContext.wrap(() -> {
        Span child = tracer.spanBuilder("order.notify_customer")
                .startSpan();

        try (Scope scope = child.makeCurrent()) {
            notificationClient.sendConfirmation();
        } catch (RuntimeException exception) {
            child.recordException(exception);
            child.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            child.end();
        }
    }));
}
```

`capturedContext.wrap()` kích hoạt context đã capture trong lúc Runnable chạy và khôi phục context của thread worker sau khi task kết thúc. Khi `order.notify_customer` được tạo, nó kế thừa parent từ context được khôi phục.

Với `CompletableFuture`, scheduler reactive hoặc framework messaging, ưu tiên instrumentation/context propagation integration được hỗ trợ cho framework đó. Không giả định mọi callback đều tự truyền context. Hãy kiểm tra trace thực tế qua một lần chuyển thread hoặc scheduler để xác nhận parent span vẫn đúng.

## 9. Span links khi một công việc có nhiều nguồn

Parent-child phù hợp khi một span có một parent rõ ràng. Một số công việc tổng hợp dữ liệu từ nhiều trace nguồn, chẳng hạn batch xử lý nhiều message hoặc job gom kết quả từ nhiều request. Chọn tùy tiện một parent sẽ làm sai ý nghĩa quan hệ.

Trong trường hợp đó, có thể tạo span độc lập và thêm **links** tới các span nguồn. Link thể hiện quan hệ với một hoặc nhiều span context mà không ép chúng thành một cây cha-con duy nhất.

```java
import io.opentelemetry.api.trace.Span;

Span batchSpan = tracer.spanBuilder("orders.batch_process")
        .setNoParent()
        .addLink(Span.fromContext(messageOneContext).getSpanContext())
        .addLink(Span.fromContext(messageTwoContext).getSpanContext())
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();
```

Ví dụ minh họa một batch span liên kết tới hai context nguồn. Trong triển khai thật, số link có thể lớn; hãy áp dụng giới hạn và chính sách phù hợp. Link hữu ích cho fan-in, batch hoặc quan hệ bất đồng bộ mà parent-child không diễn tả chính xác.

## 10. Root span từ request HTTP và message

Với request HTTP, instrumentation ở server thường extract W3C Trace Context từ header `traceparent`, tạo server span và đặt nó làm current trong quá trình xử lý. Service method tạo span nghiệp vụ sẽ kế thừa server span này. Khi service gọi downstream, client instrumentation inject context hiện tại vào header của request tiếp theo.

Với message broker, producer instrumentation có thể inject context vào message headers. Consumer instrumentation extract context và tạo consumer span theo quan hệ được cấu hình. Một consumer xử lý batch hoặc nhận nhiều message có thể cần links thay vì một parent duy nhất.

Vì vậy, trước khi tạo root span thủ công, hãy xác định liệu request hoặc message đã có context được extract chưa. Nếu có, tiếp tục trace hiện tại bằng child span hoặc link phù hợp. `setNoParent()` chỉ nên dùng khi chủ đích bắt đầu trace độc lập.

## 11. Các lỗi thường gặp khi tạo span

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Gọi `setNoParent()` trong mọi service method | Trace bị tách thành nhiều trace nhỏ | Dùng parent mặc định từ `Context.current()` |
| Tạo span khi chưa đặt parent context đúng | Child span thành root ngoài ý muốn | Capture context hoặc dùng `setParent()` tường minh |
| Gọi `makeCurrent()` nhưng quên đóng Scope | Context rò sang công việc khác trên thread | Dùng try-with-resources |
| Đóng Scope nhưng quên `span.end()` | Span không hoàn tất | Kết thúc span trong `finally` |
| Mang Scope sang thread khác | Context có thể bị lồng hoặc khôi phục sai | Capture `Context` và dùng `Context.wrap()` |
| Tạo span trùng với auto-instrumentation | Trace tree nhiễu, thời lượng hoặc metric bị đếm trùng | Kiểm tra ranh giới span của Java Agent và mã thủ công |
| Dùng một parent tùy tiện cho batch nhiều nguồn | Quan hệ trace không phản ánh đúng luồng dữ liệu | Dùng span links tới các context nguồn |
| Ghi dữ liệu nhạy cảm vào span | Telemetry làm lộ thông tin | Lọc attributes/events và áp dụng semantic conventions |

## 12. Quy trình kiểm tra quan hệ cha-con

Với endpoint `POST /orders`, hãy gửi một request thử và kiểm tra trace theo thứ tự:

1. Server span xuất hiện ở đầu trace và có `SpanKind.SERVER`.
2. Span `order.create` có cùng trace ID và parent span ID trỏ tới server span.
3. Span `inventory.reserve` có parent là `order.create` nếu lời gọi được thực hiện trong scope của span nghiệp vụ.
4. Các span có thời gian bắt đầu/kết thúc hợp lý và không còn span bị treo do thiếu `end()`.
5. Nếu công việc chuyển sang executor, child span trong task vẫn có cùng trace ID và quan hệ parent đúng.
6. Nếu batch gom nhiều nguồn, trace thể hiện links thay vì một parent giả định.
7. Khi request lỗi, span phù hợp ghi exception và trạng thái `ERROR`.

Nếu span con xuất hiện thành root, kiểm tra context tại thời điểm gọi `startSpan()`, việc đóng Scope quá sớm, ranh giới thread và cấu hình propagation. Nếu trace bị chia giữa hai dịch vụ, kiểm tra thêm server/client instrumentation và header `traceparent`.

## 13. Checklist trước khi đưa tracing vào vận hành

- Root span chỉ được tạo tại điểm bắt đầu trace độc lập hoặc khi instrumentation server/consumer chịu trách nhiệm tạo nó.
- Child span dùng parent mặc định từ context hiện tại hoặc `setParent()` khi cần truyền context tường minh.
- `setNoParent()` chỉ được dùng khi chủ đích tách một trace mới.
- Tên span ổn định và mô tả thao tác, không chứa ID động.
- SpanKind phản ánh vai trò của thao tác, độc lập với quan hệ root/child.
- Scope được đóng và span được kết thúc trên mọi đường thực thi.
- Context được capture/restore khi chuyển executor, scheduler hoặc callback bất đồng bộ.
- Links được dùng khi một công việc có nhiều nguồn context thay vì chọn một parent không đại diện.
- Exception, status và events được ghi có chọn lọc; dữ liệu nhạy cảm không bị xuất.
- Trace thực tế được kiểm tra qua HTTP, messaging và các ranh giới bất đồng bộ quan trọng.

Khi span được tạo từ context hiện tại, mỗi bước nghiệp vụ có thể nối vào đúng trace của request. Root span đánh dấu điểm bắt đầu độc lập; child span mô tả các bước tiếp theo; links thể hiện quan hệ nhiều nguồn. Kết hợp với propagation và vòng đời Scope rõ ràng, Tracing API giúp ứng dụng Java/Spring Boot biểu diễn luồng thực thi xuyên dịch vụ một cách chính xác và dễ điều tra.
