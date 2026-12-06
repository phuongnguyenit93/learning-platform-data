# Truyền Context tường minh và kích hoạt ngầm

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích Context trong OpenTelemetry Java và vai trò của nó khi một thao tác đi qua nhiều lớp trong cùng tiến trình.
- Phân biệt việc truyền Context tường minh qua tham số với việc kích hoạt Context hiện hành để mã phía dưới truy cập ngầm.
- Sử dụng Context, Scope, Span.current() và ContextKey đúng vòng đời.
- Kết hợp truyền Context tường minh với Scope để các thư viện được instrument tiếp tục trace.
- Duy trì Context qua executor, thread pool và tác vụ bất đồng bộ.
- Nhận biết ranh giới giữa Context trong tiến trình và propagation qua HTTP hoặc message broker.
- Tránh rò rỉ Context giữa các request, thread và tác vụ trong ứng dụng Java/Spring Boot.

## 1. Context trong OpenTelemetry là gì?

Context là đối tượng mang ngữ cảnh thực thi đi cùng một thao tác. Trong OpenTelemetry Java, Context thường chứa span hiện hành và có thể chứa các giá trị ngữ cảnh khác mà thư viện hoặc ứng dụng cần chia sẻ trong một phạm vi xử lý.

Ví dụ, một request đi vào order-service. Trong quá trình xử lý, request gọi validation service, truy vấn cơ sở dữ liệu rồi gọi inventory-service. Các thành phần này cần biết span nào đang là span hiện hành để tạo span con đúng quan hệ, gắn log với trace và truyền trace context khi gọi dịch vụ khác.

Context giúp chia sẻ thông tin đó trong cùng tiến trình mà không phải truyền riêng từng giá trị qua mọi hàm. Tuy nhiên, Context cũng có thể được truyền tường minh như một tham số khi muốn thể hiện rõ phụ thuộc giữa các thành phần.

Trong OpenTelemetry Java:

- Context là một đối tượng bất biến chứa các cặp khóa-giá trị có kiểu.
- Context.current() trả về Context đang được kích hoạt tại vị trí thực thi hiện tại.
- Context.with(...) tạo một Context mới có thêm hoặc thay giá trị; Context ban đầu không bị sửa.
- Context.makeCurrent() kích hoạt Context và trả về một Scope.
- Scope.close() khôi phục Context trước đó.
- Span.current() lấy span đang được lưu trong Context hiện hành.

Context không phải một trace và cũng không phải dữ liệu được gửi thẳng đến backend. Nó là cơ chế truyền ngữ cảnh trong lúc chương trình đang thực thi. Một span được lưu trong Context có thể được xuất qua pipeline tracing; các giá trị Context tùy chỉnh không tự động trở thành span attributes hoặc được truyền qua mạng.

## 2. Hai cách sử dụng Context

Có hai cách phổ biến để đưa Context đến nơi cần dùng:

1. **Truyền tường minh (explicit propagation):** nhận Context qua tham số hoặc truyền nó giữa các thành phần. Quan hệ phụ thuộc xuất hiện rõ trong chữ ký hàm.
2. **Kích hoạt ngầm (implicit activation):** đặt Context thành Context hiện hành bằng makeCurrent(). Mã phía dưới có thể gọi Context.current() hoặc Span.current() mà không cần nhận Context trong từng chữ ký hàm.

Hai cách không loại trừ nhau. Một ứng dụng có thể truyền Context tường minh qua ranh giới giữa các lớp, sau đó kích hoạt nó trong một phạm vi ngắn để thư viện HTTP, JDBC hoặc instrumentation khác đọc được span hiện hành.

| Tiêu chí | Truyền tường minh | Kích hoạt ngầm |
|---|---|---|
| Cách truy cập | Nhận Context qua tham số | Đọc Context.current() |
| Quan hệ phụ thuộc | Hiển thị trong chữ ký phương thức | Nằm trong ngữ cảnh thực thi |
| Kiểm soát phạm vi | Người gọi quyết định Context nào được truyền | Scope quyết định Context nào đang hiện hành |
| Tác vụ bất đồng bộ | Có thể truyền Context trực tiếp cho tác vụ | Cần capture và kích hoạt Context tại thread thực thi |
| Tích hợp thư viện | Có thể truyền cho API nhận Context | Thuận tiện với instrumentation đọc Context hiện hành |
| Khả năng kiểm thử | Dễ đưa Context cụ thể vào lời gọi | Cần kiểm tra cả trạng thái Context hiện hành và việc khôi phục Scope |

Truyền tường minh phù hợp khi Context là một phần rõ ràng của hợp đồng xử lý. Kích hoạt ngầm phù hợp khi nhiều thư viện cần truy cập span hiện hành mà không thay đổi chữ ký API của chúng.

## 3. Truyền Context tường minh qua các lớp

Với cách truyền tường minh, phương thức nhận Context và dùng nó làm parent khi tạo span mới. Context con được tạo từ Context cha bằng cách thêm span vừa tạo.

Ví dụ:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public class OrderWorkflow {
    private final Tracer tracer;
    private final InventoryWorkflow inventoryWorkflow;

    public OrderWorkflow(
            Tracer tracer,
            InventoryWorkflow inventoryWorkflow) {
        this.tracer = tracer;
        this.inventoryWorkflow = inventoryWorkflow;
    }

    public void process(Context parentContext, String orderId) {
        Span span = tracer.spanBuilder("order.process")
            .setParent(parentContext)
            .startSpan();

        Context orderContext = parentContext.with(span);

        try (Scope scope = orderContext.makeCurrent()) {
            validate(orderContext, orderId);
            inventoryWorkflow.reserve(orderContext, orderId);
        } finally {
            span.end();
        }
    }

    private void validate(Context context, String orderId) {
        Span span = tracer.spanBuilder("order.validate")
            .setParent(context)
            .startSpan();
        Context validationContext = context.with(span);
        try (Scope scope = validationContext.makeCurrent()) {
            // Kiểm tra dữ liệu và quy tắc đơn hàng.
        } finally {
            span.end();
        }
    }
}
~~~

InventoryWorkflow trong ví dụ nhận Context theo cùng nguyên tắc. setParent(parentContext) chỉ rõ span mới thuộc ngữ cảnh cha nào. parentContext.with(span) tạo Context mới có span vừa tạo; Context cha vẫn giữ nguyên.

Ví dụ này kết hợp hai cách: Context được truyền tường minh giữa các phương thức, đồng thời orderContext.makeCurrent() kích hoạt nó trong phạm vi xử lý. Việc kích hoạt giúp các thư viện được instrument bên trong workflow có thể đọc span hiện hành.

### 3.1. Khi nào nên truyền Context tường minh?

- Khi một API nội bộ cần tạo span con từ một Context cụ thể.
- Khi chuyển công việc sang executor hoặc hàng đợi nội bộ và muốn giữ rõ Context của công việc.
- Khi có nhiều luồng xử lý đồng thời, mỗi luồng cần giữ Context riêng.
- Khi viết thư viện hoặc thành phần nghiệp vụ muốn tránh phụ thuộc ngầm vào thread-local.
- Khi kiểm thử cần đưa một Context cụ thể vào phương thức.

Không nhất thiết truyền Context qua mọi phương thức nhỏ. Nếu một lớp không tạo telemetry, không gọi API cần Context và không vượt qua ranh giới thực thi, việc thêm Context vào tất cả chữ ký có thể làm API nội bộ phức tạp mà không đem lại lợi ích.

## 4. Kích hoạt Context ngầm bằng Scope

Kích hoạt ngầm cho phép mã phía dưới truy cập Context hiện hành. Khi một span được tạo, gọi makeCurrent() để đặt span vào Context hiện hành trong một phạm vi có giới hạn.

Ví dụ:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public OrderService(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public void createOrder(String orderId) {
        Span span = tracer.spanBuilder("order.create").startSpan();

        try (Scope scope = span.makeCurrent()) {
            validateOrder(orderId);
            inventoryClient.reserve(orderId);
        } finally {
            span.end();
        }
    }

    private void validateOrder(String orderId) {
        Span currentSpan = Span.current();
        // Các thao tác xác thực có thể tạo span con hoặc ghi event.
    }
}
~~~

Khi span.makeCurrent() được gọi, Span.current() trong cùng phạm vi sẽ trả về span đó. HTTP client instrumentation hoặc thư viện khác có hỗ trợ OpenTelemetry Context cũng có thể lấy Context hiện hành để tạo span con hoặc inject trace context.

Scope là cơ chế quản lý thời gian kích hoạt. Khối try-with-resources bảo đảm Scope được đóng cả khi có exception. Sau khi Scope đóng, Context trước đó được khôi phục.

### 4.1. Scope lồng nhau

Khi tạo nhiều span lồng nhau, mỗi Scope phải được đóng theo thứ tự ngược với thứ tự mở:

~~~java
Span parent = tracer.spanBuilder("order.process").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("order.validate").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        // Span.current() là child.
        validateOrder();
    } finally {
        child.end();
    }

    // Scope của child đã đóng; Span.current() trở lại parent.
    reserveInventory();
} finally {
    parent.end();
}
~~~

Trong ví dụ, Scope của span con đóng trước Scope của span cha. Context cha được khôi phục trước khi workflow tiếp tục. Khi Scope cha đóng, Context ban đầu của caller được khôi phục.

Không giữ Scope mở lâu hơn phạm vi công việc cần instrument. Không chuyển Scope sang thread khác để đóng ở đó; Scope cần được đóng trong phạm vi thực thi nơi nó được mở và theo thứ tự lồng nhau.

### 4.2. Vì sao phải đóng Scope?

Nếu quên đóng Scope, Context hiện hành có thể tiếp tục trỏ đến span của thao tác đã kết thúc. Những thao tác tiếp theo trên cùng thread có thể tạo span con sai, gắn log vào trace không liên quan hoặc truyền trace context của request trước.

Đây là lỗi đặc biệt nguy hiểm trong thread pool của server. Một thread có thể được tái sử dụng cho nhiều request; Context không được khôi phục có thể làm rò rỉ ngữ cảnh giữa các request.

Luôn ưu tiên try-with-resources cho Scope. Nếu phải quản lý thủ công, bảo đảm close() nằm trong finally.

## 5. Context và Span.current()

Span.current() là cách thuận tiện để lấy span hiện hành. Nó đọc span được lưu trong Context hiện hành.

Ví dụ:

~~~java
Span current = Span.current();
if (current.getSpanContext().isValid()) {
    current.addEvent("order.validation.started");
}
~~~

Nếu không có span hợp lệ trong Context hiện hành, Span.current() trả về một span không ghi nhận (non-recording/invalid) theo API. Mã thư viện nên xử lý trường hợp này an toàn, không giả định mọi lời gọi đều nằm trong một trace.

Một số nguyên tắc:

- Không dùng Span.current() như một nơi lưu trạng thái nghiệp vụ tùy ý.
- Không giả định span hiện hành luôn tồn tại trong unit test, tác vụ nền hoặc startup.
- Khi cần tạo span con từ Context cụ thể, dùng SpanBuilder.setParent(context) thay vì dựa vào thread-local ngoài ý muốn.
- Chỉ kích hoạt span trong khoảng thời gian mà thao tác thực sự diễn ra.

## 6. Lưu giá trị tùy chỉnh bằng ContextKey

Context có thể lưu thêm giá trị ngoài span. OpenTelemetry Java cung cấp ContextKey<T> để truy cập giá trị theo kiểu.

Ví dụ:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.ContextKey;
import io.opentelemetry.context.Scope;

public class RequestClassification {
    private static final ContextKey<String> REQUEST_CLASS =
        ContextKey.named("com.example.request-class");

    public void handle() {
        Context context = Context.current()
            .with(REQUEST_CLASS, "priority");

        try (Scope scope = context.makeCurrent()) {
            String requestClass = Context.current().get(REQUEST_CLASS);
            process(requestClass);
        }
    }

    private void process(String requestClass) {
        // Xử lý theo phân loại đã được truyền trong Context.
    }
}
~~~

ContextKey nên được khai báo ổn định và có tên đủ riêng biệt để tránh xung đột giữa các thư viện. Giá trị lưu trong Context nên nhỏ, bất biến và có vòng đời phù hợp với thao tác.

Context tùy chỉnh là cơ chế chia sẻ trong tiến trình. Giá trị requestClass trong ví dụ không tự động xuất hiện trong backend, cũng không tự động được gửi sang dịch vụ khác. Nếu cần hiển thị trong backend, hãy ghi attribute phù hợp vào span hoặc log. Nếu cần truyền qua ranh giới dịch vụ, hãy dùng cơ chế propagation được thiết kế cho dữ liệu đó và đánh giá kỹ bảo mật.

Không lưu đối tượng request/response lớn, connection, transaction, mutable map hoặc secret trong Context. Context có thể được giữ lại trong tác vụ bất đồng bộ; giữ tham chiếu đến đối tượng lớn có thể kéo dài thời gian sống của dữ liệu và gây rò rỉ bộ nhớ.

## 7. Context trong tác vụ bất đồng bộ và thread pool

Trong Java, Context hiện hành thường được lưu bằng cơ chế gắn với thread. Khi một thread gọi Context.current(), nó nhận Context đã được kích hoạt trên thread đó. Khi công việc chuyển sang thread khác, Context không tự động đi theo mọi executor hoặc callback.

Ví dụ, request thread tạo một tác vụ rồi gửi vào thread pool:

~~~text
Request thread
  |
  | Context.current() = request context
  |
  +---- submit task --------------------+
                                        |
                                        v
                                  Worker thread
                                  Context riêng
~~~

Nếu task chạy trên worker thread mà không mang Context từ thời điểm submit, span được tạo bên trong task có thể trở thành root span hoặc gắn với một Context không liên quan.

### 7.1. Capture và wrap Runnable

OpenTelemetry Context cung cấp wrap(Runnable) để bọc tác vụ bằng Context tại thời điểm gọi wrap. Khi Runnable chạy, Context được kích hoạt trong lúc thực thi và được khôi phục sau đó.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.api.trace.Span;
import java.util.concurrent.Executor;

public class OrderAsyncService {
    private final Executor executor;

    public OrderAsyncService(Executor executor) {
        this.executor = executor;
    }

    public void submit() {
        Context capturedContext = Context.current();

        executor.execute(capturedContext.wrap(() -> {
            processInBackground();
        }));
    }

    private void processInBackground() {
        // Context được capture sẽ là Context hiện hành trong tác vụ.
        Span current = Span.current();
        processOrder();
    }
}
~~~

Điểm quan trọng là capture Context ở thread gửi công việc. Không gọi Context.current() bên trong Runnable rồi mong nhận được Context của request thread; khi đó lời gọi xảy ra trên worker thread.

### 7.2. Kích hoạt thủ công trong tác vụ

Nếu cần kiểm soát trực tiếp, có thể capture Context rồi dùng Scope trong task:

~~~java
Context capturedContext = Context.current();

executor.execute(() -> {
    try (Scope scope = capturedContext.makeCurrent()) {
        processInBackground();
    }
});
~~~

Cách này tương đương về mục tiêu với capturedContext.wrap(...): Context được kích hoạt trong lúc task chạy và được khôi phục khi kết thúc. Không bọc cùng một task nhiều lần nếu instrumentation của executor hoặc framework đã đảm nhiệm propagation, trừ khi có lý do và đã kiểm tra kết quả.

### 7.3. Callable và tác vụ trả kết quả

Với tác vụ dùng Callable, có thể bọc callable bằng Context đã capture:

~~~java
Context capturedContext = Context.current();
Future<Result> future = executorService.submit(
    capturedContext.wrap(() -> calculateResult())
);
~~~

Việc bọc giữ Context trong lúc callable thực thi. Nếu dùng CompletableFuture, callback có thể chạy trên nhiều executor khác nhau; hãy capture và kích hoạt Context cho từng callback cần tiếp tục trace, hoặc dùng integration hỗ trợ propagation cho thư viện đang sử dụng.

Không giả định một Context được kích hoạt trên thread gọi thenApply sẽ luôn tự động có mặt trong mọi callback tiếp theo. Hãy kiểm tra executor thực tế và cách thư viện lập lịch callback.

## 8. Context trong Spring Boot

Spring Boot thường xử lý request trên thread của servlet container, sau đó có thể chuyển công việc sang @Async, executor, scheduler hoặc reactive pipeline. Mỗi ranh giới thực thi có thể cần cơ chế propagation riêng.

### 8.1. Request đồng bộ

Với servlet request đồng bộ, OpenTelemetry Java agent hoặc instrumentation tương thích có thể tạo server span và kích hoạt Context trong lúc xử lý request. Các lời gọi HTTP client, JDBC hoặc thư viện được instrument có thể dùng Context hiện hành để tạo span con.

Trong trường hợp này, mã nghiệp vụ có thể tạo span thủ công:

~~~java
Span span = tracer.spanBuilder("order.calculate").startSpan();
try (Scope scope = span.makeCurrent()) {
    return calculateOrder();
} finally {
    span.end();
}
~~~

Scope bảo đảm span thủ công là span hiện hành trong lúc calculateOrder() chạy. Các lời gọi thư viện bên trong có thể nối tiếp trace nếu instrumentation của chúng hỗ trợ Context.

### 8.2. @Async và executor do ứng dụng quản lý

Với @Async hoặc executor tùy chỉnh, propagation phụ thuộc vào cách executor được cấu hình và instrumentation đang dùng. Java agent có thể hỗ trợ một số executor phổ biến; Spring integration hoặc context propagation mechanism cũng có thể cung cấp cách chuyển Context.

Trước khi thêm wrapper thủ công, hãy kiểm tra:

- Executor có được Java agent hoặc integration instrument không?
- Context được capture tại thời điểm submit hay tại thời điểm task chạy?
- Có nhiều lớp wrapper cùng kích hoạt Context không?
- Scope có được đóng sau khi task hoàn tất hoặc ném exception không?

Nếu framework hỗ trợ TaskDecorator hoặc cơ chế propagation riêng, hãy cấu hình tại executor dùng chung để mọi tác vụ đi qua cùng quy tắc. Không giả định mọi @Async implementation đều tự động truyền OpenTelemetry Context.

### 8.3. Reactive pipeline

Reactor có mô hình Context riêng, được gắn với subscription thay vì chỉ dựa vào thread-local. Một pipeline có thể chuyển thread qua scheduler, nên đọc Context.current() tùy tiện ở mọi callback có thể không trả về Context mong đợi nếu chưa có cơ chế bridge.

Với Spring WebFlux hoặc Reactor, hãy dùng phiên bản OpenTelemetry instrumentation và cơ chế context propagation tương thích. Không tự coi Reactor Context và OpenTelemetry Context là cùng một đối tượng; integration phải chuyển hoặc khôi phục ngữ cảnh giữa hai mô hình.

Khi debug, kiểm tra trace qua các operator và scheduler boundary. Nếu span bị tách hoặc log thiếu trace ID sau khi publishOn/subscribeOn, hãy xem lại instrumentation, context bridge và phiên bản thư viện trước khi thêm ThreadLocal thủ công.

## 9. Context trong tiến trình và propagation xuyên dịch vụ

Context trong tiến trình chỉ tồn tại trong một JVM. Khi ứng dụng gọi dịch vụ khác qua HTTP hoặc gửi message qua broker, Context không tự đi qua mạng chỉ vì nó đang là Context.current().

Ở ranh giới truyền thông, OpenTelemetry dùng propagator để inject thông tin cần truyền vào carrier và extract thông tin đó ở phía nhận. Với HTTP, W3C Trace Context thường dùng các header như traceparent và tracestate; Baggage có thể mang thêm một số giá trị được phép truyền.

~~~text
Trong order-service
Context.current()
  |
  | HTTP client instrumentation inject
  v
HTTP headers: traceparent / tracestate
  |
  | mạng
  v
inventory-service
  |
  | HTTP server instrumentation extract
  v
Context mới trong inventory-service
~~~

Đây là hai lớp liên quan nhưng khác nhau:

- In-process context giữ span và giá trị ngữ cảnh trong một tiến trình.
- Distributed context propagation chuyển một phần ngữ cảnh qua giao thức hoặc message metadata để tiến trình khác tiếp tục trace.

Nếu dùng HTTP client/server instrumentation được hỗ trợ, việc inject và extract thường được thực hiện tự động. Với giao thức hoặc message broker tùy chỉnh, ứng dụng có thể cần dùng TextMapPropagator để inject/extract. Chỉ truyền những trường được phép; không dùng Baggage để mang token, mật khẩu hoặc dữ liệu cá nhân nhạy cảm.

## 10. Ranh giới và thời điểm capture Context

Context cần được capture tại đúng thời điểm tạo công việc. Thời điểm này quyết định span cha mà tác vụ bất đồng bộ sẽ nối vào.

Ví dụ, một request tạo hai tác vụ nền. Cả hai task cần tiếp tục trace của request đó, nên capture Context trước khi submit từng task:

~~~java
Context requestContext = Context.current();

executor.execute(requestContext.wrap(this::updateSearchIndex));
executor.execute(requestContext.wrap(this::sendOrderNotification));
~~~

Nếu task thứ hai được tạo trong một Context con khác, hãy capture Context con đó để phản ánh quan hệ đúng. Không dùng một Context toàn cục chung cho mọi task, vì các request đồng thời phải giữ trace context riêng.

Đối với tác vụ chạy định kỳ không bắt nguồn từ request, có thể dùng Context gốc hoặc tạo span gốc mới cho mỗi lần chạy. Không giữ Context của request trước trong một scheduler dùng chung.

Khi một task được xếp hàng và chạy rất lâu sau đó, cần cân nhắc liệu giữ toàn bộ Context ban đầu có phù hợp hay không. Có thể chỉ truyền thông tin cần thiết hoặc tạo trace mới với liên kết (link) đến ngữ cảnh trước, tùy semantics của công việc. Việc giữ Context không nên vô tình kéo dài vòng đời của request hoặc dữ liệu lớn.

## 11. Các lỗi thường gặp khi dùng Context

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Quên đóng Scope | Context của thao tác cũ rò sang thao tác tiếp theo trên cùng thread | Dùng try-with-resources và đóng Scope đúng thứ tự |
| Gọi Context.current() bên trong task mà không capture trước | Task nhận Context của worker thread hoặc Context gốc | Capture ở thread submit và wrap task |
| Giữ Scope qua nhiều thread | Context bị kích hoạt/khôi phục sai thread hoặc sai thứ tự | Mỗi thread kích hoạt Context riêng trong phạm vi task |
| Tạo span con mà không đặt parent đúng | Trace bị tách hoặc quan hệ cha-con sai | Truyền Context tường minh hoặc kích hoạt Context đúng lúc |
| Dùng Context tùy chỉnh như dữ liệu tự động xuất | Không thấy giá trị trong backend | Ghi attribute/event phù hợp hoặc dùng propagator khi cần |
| Lưu object lớn hoặc mutable trong Context | Giữ tham chiếu lâu, khó kiểm soát thay đổi | Chỉ lưu giá trị nhỏ, bất biến và cần thiết |
| Dùng một Context chung cho nhiều request | Dữ liệu trace có thể bị gắn chéo | Capture Context riêng cho từng request/task |
| Giả định Reactor Context giống ThreadLocal Context | Mất ngữ cảnh khi đổi scheduler | Dùng instrumentation hoặc bridge tương thích |
| Truyền secret qua Baggage | Secret có thể lan đến dịch vụ và backend khác | Không đưa thông tin xác thực vào Context có thể propagate |
| Wrap lặp nhiều lần khi agent đã instrument executor | Khó dự đoán phạm vi và có thể tạo hành vi dư thừa | Xác minh propagation hiện có trước khi thêm wrapper |

## 12. Kiểm tra Context propagation

Sau khi triển khai, hãy kiểm tra theo từng ranh giới thực thi thay vì chỉ xác nhận request đầu tiên có trace.

Một quy trình kiểm tra:

1. Gửi một HTTP request vào Spring Boot và xác nhận server span được tạo.
2. Trong một phương thức nghiệp vụ, tạo span con và xác nhận trace ID giống span cha.
3. Gọi HTTP client hoặc truy vấn database; xác nhận span instrumentation nằm dưới đúng span nghiệp vụ.
4. Submit một Runnable vào executor; xác nhận span được tạo trong task tiếp tục trace đã capture.
5. Chạy hai request đồng thời; xác nhận span và log của chúng không bị trộn Context.
6. Cho task ném exception; xác nhận Scope vẫn đóng và request tiếp theo trên worker thread không nhận Context cũ.
7. Kiểm tra một request đi sang dịch vụ khác; xác nhận trace context được inject/extract qua header hoặc message metadata.
8. Kiểm tra ContextKey tùy chỉnh không tự xuất hiện trong backend nếu chưa được chuyển thành telemetry attribute.

Trong unit test, có thể kiểm tra Span.current() trong và ngoài Scope, đồng thời dùng exporter kiểm thử để xác nhận quan hệ span. Trong integration test, nên dùng executor thật và mô phỏng nhiều request để phát hiện rò rỉ Context do thread reuse.

Một kiểm tra quan trọng là trạng thái sau Scope:

~~~java
Context before = Context.current();
Span span = tracer.spanBuilder("scope.check").startSpan();

try (Scope scope = span.makeCurrent()) {
    assert Span.current() == span;
} finally {
    span.end();
}

assert Context.current() == before;
~~~

Đây là mã minh họa assertion; trong test thực tế nên dùng thư viện assertion của dự án. Điều cần xác nhận là Context trước đó được khôi phục sau khi Scope đóng.

## 13. Nguyên tắc lựa chọn giữa explicit và implicit

Truyền Context tường minh giúp ranh giới phụ thuộc rõ ràng, nhất là khi chuyển qua các lớp nghiệp vụ, executor hoặc API nội bộ. Kích hoạt ngầm giúp các thư viện instrument và mã cần span hiện hành hoạt động thuận tiện mà không buộc thay đổi chữ ký phương thức.

Một thiết kế cân bằng thường làm như sau:

- Truyền Context tường minh tại ranh giới mà luồng xử lý cần giữ rõ quan hệ.
- Kích hoạt Context trong phạm vi ngắn quanh lời gọi cần dùng Context hiện hành.
- Dùng Scope để bảo đảm Context được khôi phục, kể cả khi có exception.
- Capture Context tại thời điểm submit công việc bất đồng bộ.
- Dùng integration được hỗ trợ cho executor và reactive framework.
- Dùng propagator ở ranh giới mạng hoặc message, không nhầm với Context trong tiến trình.
- Chỉ lưu metadata nhỏ, bất biến và không nhạy cảm trong Context tùy chỉnh.

Với ứng dụng Java/Spring Boot, hãy xác định rõ các ranh giới: request thread, service method, executor, scheduler, reactive pipeline và lời gọi xuyên dịch vụ. Khi mỗi ranh giới có cách truyền Context phù hợp, spans, metrics và logs có thể giữ ngữ cảnh thống nhất mà không gắn nhầm request hoặc làm rò rỉ trạng thái giữa các tác vụ.

## Tài liệu tham khảo

- [OpenTelemetry Context API](https://opentelemetry.io/docs/specs/otel/context/)
- [OpenTelemetry Java API — Context](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/Context.html)
- [OpenTelemetry Java API — Scope](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/Scope.html)
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)

## Kết luận

Context giữ ngữ cảnh thực thi trong tiến trình để các lớp và thư viện có thể tiếp tục cùng trace. Truyền tường minh đưa Context qua tham số và làm rõ phụ thuộc; kích hoạt ngầm dùng makeCurrent() cùng Scope để mã phía dưới đọc Context.current() hoặc Span.current(). Hai cách có thể phối hợp, nhưng Scope phải được đóng đúng thứ tự và Context phải được capture khi chuyển sang executor hoặc tác vụ bất đồng bộ. Context trong JVM không tự truyền qua mạng; HTTP và message propagation cần propagator riêng. Thiết kế đúng các ranh giới này giúp ứng dụng Java/Spring Boot giữ trace context chính xác giữa request, thread và dịch vụ.
