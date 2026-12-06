# Context.current và cách xác định span hiện tại

Trong một ứng dụng Java/Spring Boot, một request thường đi qua nhiều lớp mã: bộ lọc HTTP, controller, service, repository và các thư viện gọi dịch vụ khác. Khi cần quan sát hành trình đó, mỗi lớp phải biết span nào đang đại diện cho công việc hiện tại để tạo span con, ghi thuộc tính hoặc liên kết log với trace. OpenTelemetry Java cung cấp **Context** để giữ ngữ cảnh trong tiến trình và **Span.current()** để truy cập span đang hoạt động.

Context giúp truyền thông tin xuyên qua các lời gọi lồng nhau mà không cần thêm tham số vào mọi phương thức. Context cũng có thể được mang qua ranh giới luồng khi ứng dụng chủ động truyền nó. Để dùng đúng, cần hiểu sự khác nhau giữa Context, SpanContext và Scope; biết khi nào một span trở thành current; và khôi phục ngữ cảnh trước đó sau khi công việc kết thúc.

## 1. Context là gì?

Context là một cấu trúc mang các giá trị gắn với luồng thực thi hiện tại. Trong OpenTelemetry, Context thường chứa span hiện tại, baggage và có thể chứa các giá trị ngữ cảnh khác do thư viện hoặc ứng dụng bổ sung.

Context có các đặc điểm chính:

- **Bất biến:** thêm hoặc thay đổi một giá trị sẽ tạo Context mới; Context cũ không bị sửa.
- **Có khóa và kiểu dữ liệu:** giá trị được truy cập qua ContextKey<T>.
- **Có thể trở thành current:** một Context được gắn vào execution scope để các lời gọi phía dưới truy cập qua Context.current().
- **Có thể được truyền qua ranh giới luồng:** ứng dụng có thể bọc Runnable, Callable hoặc Executor để khôi phục Context khi tác vụ chạy.
- **Không tự động là định dạng truyền qua mạng:** các giá trị trong Context chỉ được truyền qua HTTP hoặc message khi có propagator tương ứng.

Trong Java, Context API trừu tượng hóa cách lưu ngữ cảnh. Cơ chế lưu mặc định thường dùng ThreadLocal, nhưng ứng dụng nên tương tác qua Context.current() và Scope thay vì tự đọc hoặc sửa ThreadLocal.

### 1.1. Context và SpanContext khác nhau thế nào?

Hai khái niệm có tên gần giống nhưng có vai trò khác nhau:

| Khái niệm | Nội dung | Cách sử dụng |
|---|---|---|
| Context | Tập giá trị của execution hiện tại, có thể chứa Span, Baggage và dữ liệu khác | Truyền ngữ cảnh giữa các lời gọi trong tiến trình |
| SpanContext | Định danh và trạng thái nhận diện của một span: Trace ID, Span ID, trace flags và tracestate | Nhận diện span và liên kết trace qua các hệ thống |
| Scope | Tay nắm quản lý khoảng thời gian một Context được gắn làm current | Khôi phục Context trước đó khi đóng scope |

SpanContext không phải nơi lưu toàn bộ span. Nó không chứa tên span, thời gian, attributes hay events. Một SpanContext hợp lệ cho biết span có định danh trace/span có thể dùng để liên kết; nó không nhất thiết có nghĩa span đang được ghi hoặc đang là span hiện tại.

### 1.2. Context mang span hiện tại

Khi một span được đặt vào Context hiện tại, các lớp được gọi bên dưới có thể truy cập span đó mà không cần nhận nó qua tham số:

~~~text
HTTP request
    |
    v
Context.current()
    |
    +-- Span: HTTP server request
           |
           +-- Controller
           |     |
           |     +-- Service
           |           |
           |           +-- Repository
           |
           +-- Span con cho lời gọi database
~~~

Nếu instrumentation HTTP đã tạo server span và đặt nó vào Context, code trong controller hoặc service có thể gọi Span.current() để lấy span đó. Khi một service tạo span con và đưa span con thành current, các lời gọi tiếp theo sẽ thấy span con cho đến khi scope của nó được đóng.

## 2. Lấy Context và span hiện tại

### 2.1. Context.current()

Context.current() trả về Context đang gắn với execution hiện tại. Nếu chưa có Context nào được gắn, API trả về Context gốc (root context).

Ví dụ:

~~~java
import io.opentelemetry.context.Context;

public class RequestDiagnostics {
    public void inspect() {
        Context currentContext = Context.current();

        // Có thể truyền currentContext cho một API cần ngữ cảnh.
        inspectContext(currentContext);
    }

    private void inspectContext(Context context) {
        // Xử lý ngữ cảnh theo nhu cầu của ứng dụng.
    }
}
~~~

Context được lấy tại thời điểm gọi. Nếu một tác vụ bất đồng bộ được lên lịch, cần giữ lại Context phù hợp trước khi rời luồng hiện tại và truyền nó cho tác vụ. Gọi Context.current() sau khi đã chuyển sang một thread khác có thể trả về Context của thread đó, không phải Context của request ban đầu.

### 2.2. Span.current()

Span.current() là cách thuận tiện để lấy span đang gắn trong Context hiện tại. Nếu Context hiện tại không chứa span hợp lệ, phương thức trả về span không hợp lệ (span mặc định không ghi dữ liệu).

Ví dụ kiểm tra:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

public class CurrentSpanInspector {
    public void inspect() {
        Span span = Span.current();
        SpanContext spanContext = span.getSpanContext();

        if (spanContext.isValid()) {
            String traceId = spanContext.getTraceId();
            String spanId = spanContext.getSpanId();

            System.out.println("traceId=" + traceId);
            System.out.println("spanId=" + spanId);
        } else {
            System.out.println("No valid span in the current context");
        }
    }
}
~~~

Span.current() không tìm span gần nhất trong toàn bộ tiến trình. Nó chỉ đọc span từ Context hiện tại của execution đang chạy. Nếu Context chưa được thiết lập hoặc bị mất khi qua ranh giới luồng, kết quả có thể là span không hợp lệ dù request ban đầu đã có trace.

### 2.3. Phân biệt isValid() và isRecording()

Hai phép kiểm tra thường bị nhầm lẫn:

- SpanContext.isValid() cho biết span có Trace ID và Span ID hợp lệ hay không.
- Span.isRecording() cho biết span hiện có ghi nhận attributes, events và status hay không.

Một span có thể có SpanContext hợp lệ nhưng không recording, ví dụ khi sampling quyết định không ghi span. Trong trường hợp đó, trace context vẫn có thể được truyền tiếp để giữ liên kết xuyên dịch vụ. Vì vậy, không dùng isRecording() làm điều kiện duy nhất để kết luận có hay không có trace hiện tại.

Nếu cần kiểm tra có span được liên kết với execution hiện tại hay không, hãy kiểm tra SpanContext. Nếu cần biết có thể bổ sung dữ liệu vào span hay không, hãy xem trạng thái recording.

## 3. Đưa một span thành current bằng Scope

Tạo span bằng spanBuilder(...).startSpan() chưa tự động đặt span đó thành current. Để các lời gọi bên dưới nhận span làm parent mặc định và để Span.current() trả về span vừa tạo, cần gắn span vào Context bằng makeCurrent().

### 3.1. Dùng try-with-resources để đóng Scope

Ví dụ tạo span cho bước xác thực đơn hàng:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderValidator {
    private final Tracer tracer;

    public OrderValidator(Tracer tracer) {
        this.tracer = tracer;
    }

    public void validate(String channel) {
        Span span = tracer.spanBuilder("order.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", channel);

            Span current = Span.current();
            validateRules();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Order validation failed");
            throw error;
        } finally {
            span.end();
        }
    }

    private void validateRules() {
        // Logic kiểm tra đơn hàng.
    }
}
~~~

Trình tự trong ví dụ:

1. Tạo span mới.
2. Gọi span.makeCurrent() để gắn span vào Context hiện tại.
3. Thực hiện công việc trong khối try.
4. Khi rời khối, Scope.close() khôi phục Context trước đó.
5. Gọi span.end() để kết thúc span.

Scope phải được đóng ngay cả khi có exception. Cấu trúc try-with-resources đảm bảo close() được gọi tự động. span.end() cũng phải được gọi trong finally để kết thúc vòng đời span.

### 3.2. Vì sao phải khôi phục Context trước đó?

Scope lưu trạng thái cần thiết để khôi phục Context trước khi nó được mở. Điều này quan trọng khi các span lồng nhau:

~~~text
Context trước request
       |
       v
Scope A: span HTTP request
       |
       v
Scope B: span order.validate
       |
       v
Scope C: span inventory.check
       |
       v
Đóng Scope C -> trở lại span order.validate
       |
       v
Đóng Scope B -> trở lại span HTTP request
       |
       v
Đóng Scope A -> trở lại Context trước request
~~~

Nếu không đóng Scope, thread có thể tiếp tục giữ Context cũ sau khi công việc đã kết thúc. Trong server dùng thread pool, thread đó có thể được tái sử dụng cho request khác, khiến telemetry của request sau bị gắn nhầm parent hoặc mang theo baggage/giá trị ngữ cảnh không liên quan.

Không lưu Scope để đóng tùy tiện ở một thread khác. Scope đại diện cho việc gắn Context trong execution hiện tại và cần được đóng đúng nơi, đúng thứ tự lồng nhau.

### 3.3. Không nhầm thời điểm end span với thời điểm đóng Scope

Scope.close() khôi phục Context; nó không kết thúc span. Span.end() kết thúc span; nó không thay thế việc đóng Scope.

Trong mẫu thông dụng, mở Scope trước khi chạy logic và đóng Scope khi logic rời khỏi khối; sau đó kết thúc span trong finally. Nhờ đó, các lời gọi con trong logic nhìn thấy span hiện tại, còn Context trước đó được phục hồi trước khi luồng tiếp tục xử lý phần việc bên ngoài.

## 4. Tạo span con từ Context hiện tại

Mặc định, khi tạo span mới mà không chỉ định parent hoặc không yêu cầu root, SpanBuilder dùng Context hiện tại làm parent. Vì vậy, đặt span cha thành current trước khi tạo span con là cách tự nhiên để duy trì cây trace.

Ví dụ:

~~~java
public void submitOrder() {
    Span parent = tracer.spanBuilder("order.submit").startSpan();

    try (Scope parentScope = parent.makeCurrent()) {
        checkInventory();
        chargePayment();
    } finally {
        parent.end();
    }
}

private void checkInventory() {
    Span child = tracer.spanBuilder("inventory.check").startSpan();

    try (Scope childScope = child.makeCurrent()) {
        inventoryClient.check();
    } finally {
        child.end();
    }
}
~~~

Khi checkInventory() được gọi, span order.submit đang là current. Do đó inventory.check được tạo với span cha là order.submit. Khi scope của span con đóng, Context quay lại span cha.

Có thể chỉ định parent rõ ràng bằng SpanBuilder.setParent(context) khi cần tạo span từ một Context đã lưu. Nếu muốn tạo trace root độc lập, dùng setNoParent() có chủ đích. Không nên dùng setNoParent() trong luồng request thông thường vì thao tác đó tách span khỏi trace hiện tại.

### 4.1. Lấy Context để dùng sau

Có thể lưu Context hiện tại trước khi bắt đầu một bước bất đồng bộ:

~~~java
Context parentContext = Context.current();
~~~

Sau đó dùng Context này để tạo span với parent rõ ràng:

~~~java
Span child = tracer.spanBuilder("inventory.lookup")
    .setParent(parentContext)
    .startSpan();
~~~

Việc lưu Context không làm span tự động trở thành current. Nếu logic bên trong span cần Span.current() trả về span con, vẫn phải mở Scope:

~~~java
try (Scope scope = child.makeCurrent()) {
    inventoryClient.lookup();
} finally {
    child.end();
}
~~~

## 5. Truyền Context qua ranh giới thread

Trong Java, thread pool tái sử dụng thread cho nhiều tác vụ. Context được gắn trên một thread không tự động đi theo tác vụ khi nó được chuyển sang thread khác. Nếu chỉ gọi Context.current() trong worker, worker có thể thấy Context rỗng hoặc Context còn lại của thread worker, thay vì Context của request đã gửi tác vụ.

### 5.1. Bọc Runnable bằng Context.wrap()

OpenTelemetry Context cung cấp wrap(Runnable) để chạy tác vụ với Context đã chụp tại thời điểm bọc:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;

import java.util.concurrent.Executor;

public class AsyncOrderService {
    private final Executor executor;

    public AsyncOrderService(Executor executor) {
        this.executor = executor;
    }

    public void scheduleInventoryCheck() {
        Context captured = Context.current();

        executor.execute(captured.wrap(() -> {
            // Context được khôi phục trong lúc Runnable chạy.
            Span current = Span.current();
            checkInventory();
        }));
    }

    private void checkInventory() {
        // Công việc chạy trên worker thread.
    }
}
~~~

Context.wrap() tạo một tác vụ có khả năng gắn Context đã chụp khi chạy và khôi phục Context trước đó khi tác vụ kết thúc. Điều này giúp tránh để Context của request trước rò rỉ sang tác vụ tiếp theo trên cùng worker thread.

### 5.2. Bọc Callable cho tác vụ trả kết quả

Với tác vụ trả về kết quả, có thể bọc Callable:

~~~java
import io.opentelemetry.context.Context;

import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

public Future<String> loadCustomer(ExecutorService executor) {
    Context captured = Context.current();

    Callable<String> task = captured.wrap(() -> customerRepository.load());
    return executor.submit(task);
}
~~~

Context được gắn trong lúc Callable thực thi. Kết quả trả về không mang theo Context một cách tự động; nếu một bước xử lý tiếp theo cần cùng ngữ cảnh, cần tiếp tục truyền hoặc bọc Context cho bước đó.

### 5.3. Bọc Executor khi nhiều tác vụ dùng chung

Nếu nhiều tác vụ được gửi qua cùng một executor và đều cần kế thừa Context của nơi gửi, có thể dùng tiện ích Context.taskWrapping(executor) của OpenTelemetry Context API:

~~~java
import io.opentelemetry.context.Context;

Executor contextAwareExecutor = Context.taskWrapping(delegateExecutor);
~~~

Executor được bọc sẽ chụp Context hiện tại tại thời điểm tác vụ được gửi và gắn Context đó khi tác vụ chạy. Cần tạo và sử dụng wrapper đúng nơi để tránh bọc lặp nhiều lớp hoặc vô tình thay đổi phạm vi Context.

### 5.4. Không truyền Scope qua thread

Context có thể được truyền qua thread; Scope không nên được dùng như một đối tượng mang sang thread khác. Scope gắn một Context vào execution hiện tại và chịu trách nhiệm khôi phục trạng thái trước đó. Ở thread đích, hãy bọc tác vụ bằng Context hoặc gắn Context đã chụp bằng makeCurrent() trong một Scope mới.

## 6. Context trong ứng dụng Spring Boot

Trong ứng dụng Spring MVC, Java agent hoặc instrumentation tương ứng có thể tạo server span quanh request và gắn span đó làm current trong quá trình xử lý. Controller, service và repository được gọi đồng bộ trong cùng execution có thể dùng Span.current() để truy cập span đang hoạt động.

Ví dụ service lấy span hiện tại để bổ sung thuộc tính:

~~~java
import io.opentelemetry.api.trace.Span;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    public void checkout(String channel) {
        Span.current().setAttribute("checkout.channel", channel);
        validate();
    }

    private void validate() {
        Span current = Span.current();
        // Các thao tác kiểm tra nghiệp vụ.
    }
}
~~~

Đoạn code giả định request đã được instrumentation tạo span và đặt Context đúng cách. Nếu gọi service ngoài request, chẳng hạn từ một scheduled job không được instrument, Span.current() có thể là span không hợp lệ. Khi đó, hãy tạo span cho tác vụ nền hoặc kiểm tra SpanContext trước khi ghi thuộc tính.

### 6.1. Với @Async và executor tùy chỉnh

Khi Spring chuyển một phương thức @Async sang executor khác, Context không nên được giả định là tự truyền qua mọi cấu hình. Có thể dùng executor được OpenTelemetry bọc, hoặc cấu hình TaskDecorator để chụp Context lúc tác vụ được gửi và gắn lại lúc chạy.

Cần xác định ai sở hữu executor và instrumentation hiện tại có tự động truyền Context qua executor đó hay chưa. Java agent có thể instrument một số thư viện và executor phổ biến, nhưng phạm vi hỗ trợ phụ thuộc phiên bản và loại executor. Nếu vừa có automatic instrumentation vừa tự bọc executor, hãy kiểm tra để tránh tạo span hoặc context propagation trùng lặp.

### 6.2. Với Spring WebFlux và reactive pipeline

Reactive pipeline có thể chuyển execution qua nhiều thread và scheduler. ThreadLocal đơn thuần không đại diện đầy đủ cho logical execution trong reactive flow. Vì vậy, việc gọi Context.current() ở một callback bất kỳ có thể không trả về Context của request nếu tích hợp context propagation chưa hoạt động.

Với WebFlux, dùng phiên bản instrumentation hỗ trợ Reactor và kiểm tra cách Context được nối với Reactor Context. Không tự giữ Scope mở qua nhiều callback bất đồng bộ hoặc qua nhiều thread. Scope cần được mở và đóng trong từng đoạn thực thi phù hợp; instrumentation reactive chịu trách nhiệm khôi phục ngữ cảnh cho các callback được hỗ trợ.

### 6.3. Khi nào cần tạo span thủ công?

Nếu server/client instrumentation đã tạo span cho HTTP request và lời gọi dependency, không cần tạo một span thủ công trùng cùng thao tác. Hãy thêm span thủ công cho bước nghiệp vụ có ý nghĩa mà instrumentation tự động không hiểu, chẳng hạn tính giá, kiểm tra hạn mức hoặc quyết định phân tuyến.

Span thủ công cần được đặt thành current trong thời gian thực hiện công việc để span con, log correlation và các API truy cập Context nhìn thấy đúng span.

## 7. Context key cho dữ liệu nội bộ của ứng dụng

Context có thể mang dữ liệu nội bộ qua các lớp mà không cần mở rộng chữ ký của mọi phương thức. Dùng ContextKey<T> để khai báo khóa có kiểu:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.ContextKey;
import io.opentelemetry.context.Scope;

public final class RequestClassification {
    private static final ContextKey<String> REQUEST_CLASS =
        ContextKey.named("request-class");

    public void handle() {
        Context enriched = Context.current().with(REQUEST_CLASS, "interactive");

        try (Scope scope = enriched.makeCurrent()) {
            process();
        }
    }

    private void process() {
        String requestClass = REQUEST_CLASS.get(Context.current());
        // Sử dụng giá trị nội bộ trong phạm vi xử lý.
    }
}
~~~

Context là bất biến nên with() trả về Context mới. Giá trị chỉ có hiệu lực khi Context mới được gắn current trong Scope. Khi Scope đóng, Context trước đó được khôi phục và giá trị bổ sung không còn hiện diện trong execution bên ngoài.

Chỉ nên lưu dữ liệu nhỏ, bất biến và có vòng đời phù hợp. Tránh lưu object lớn, đối tượng mutable dùng chung, request/response body, credential hoặc dữ liệu cá nhân không cần thiết. Context có thể được giữ qua nhiều tầng và qua các tác vụ bất đồng bộ; lưu đối tượng lớn hoặc nhạy cảm sẽ làm tăng bộ nhớ và rủi ro rò rỉ dữ liệu.

### 7.1. Context key không tự được truyền qua mạng

Một ContextKey tùy chỉnh chỉ có ý nghĩa trong tiến trình trừ khi ứng dụng định nghĩa cơ chế propagation riêng. Khi gửi HTTP hoặc message sang dịch vụ khác, OpenTelemetry dùng TextMapPropagator để inject và extract các trường được hỗ trợ.

Nếu cần truyền thông tin phân loại xuyên dịch vụ, hãy cân nhắc Baggage hoặc header nghiệp vụ có quy ước rõ ràng. Không giả định giá trị được thêm bằng Context.with() sẽ tự xuất hiện ở service đích. Cũng không đưa bí mật hoặc dữ liệu cá nhân vào Baggage vì nó có thể được truyền và ghi nhận ở nhiều thành phần.

## 8. Context và log correlation

Khi logging bridge hoặc instrumentation hỗ trợ, Trace ID và Span ID của Context hiện tại có thể được đưa vào MDC hoặc trường cấu trúc của log. Nhờ vậy, một log được ghi trong service có thể liên kết với trace tương ứng.

Điều kiện để correlation chính xác:

- Span cần được đặt thành current trong lúc ghi log.
- Context phải được truyền đúng qua executor hoặc callback bất đồng bộ.
- Logging bridge phải đọc đúng Context và ánh xạ Trace ID/Span ID.
- Các trường correlation cần được xuất cùng log record đến backend.

Nếu log được ghi trên worker thread mà Context không được truyền, log có thể thiếu Trace ID hoặc mang Context khác. Khi đó, hãy kiểm tra ranh giới async và logging integration trước khi kết luận trace bị mất ở backend.

Không cần sao chép Trace ID vào Context key tùy chỉnh. Span hiện tại đã cung cấp SpanContext; dùng Span.current().getSpanContext() để đọc Trace ID và Span ID khi thật sự cần.

## 9. Những lỗi thường gặp khi dùng Context

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span.current() không hợp lệ trong service | Không có span được gắn current hoặc instrumentation chưa tạo span | Kiểm tra server instrumentation và phạm vi Scope |
| Span con trở thành root ngoài ý muốn | Span cha chưa được đặt current khi tạo span con | Gọi makeCurrent() trên span cha trước khi tạo span con |
| Request sau có trace cha sai | Scope không được đóng hoặc đóng sai thứ tự | Dùng try-with-resources và giữ Scope trong phạm vi ngắn |
| Async task mất Trace ID | Context không được truyền qua thread boundary | Chụp Context và dùng Context.wrap() hoặc executor wrapper |
| Log thiếu trace correlation | Log được ghi ngoài Context hoặc bridge chưa tích hợp | Kiểm tra Context propagation và logging bridge |
| Span hợp lệ nhưng không recording | Sampling hoặc span implementation không ghi dữ liệu | Phân biệt SpanContext.isValid() với Span.isRecording() |
| Context key không xuất hiện ở service khác | Context key nội bộ không có propagator | Dùng Baggage hoặc TextMapPropagator phù hợp |
| WebFlux callback thấy Context khác | Reactive scheduler chuyển thread mà propagation chưa được tích hợp | Kiểm tra Reactor instrumentation và context bridge |

Khi chẩn đoán, hãy xác định lỗi xuất hiện ở đâu: trong cùng lời gọi đồng bộ, khi mở/đóng Scope, khi chuyển thread, hay khi đi qua ranh giới mạng. Mỗi ranh giới cần cách truyền Context tương ứng.

## 10. Checklist sử dụng Context trong production

- [ ] Dùng Context.current() để lấy Context của execution hiện tại.
- [ ] Dùng Span.current() để lấy span đang hoạt động.
- [ ] Kiểm tra SpanContext.isValid() khi cần biết span có định danh hợp lệ.
- [ ] Dùng Span.isRecording() khi cần biết span có ghi nhận dữ liệu hay không.
- [ ] Gọi makeCurrent() trong phạm vi công việc cần span làm current.
- [ ] Đóng Scope bằng try-with-resources và giữ đúng thứ tự lồng nhau.
- [ ] Kết thúc span bằng end() trong finally.
- [ ] Chụp và truyền Context khi gửi Runnable hoặc Callable sang executor khác.
- [ ] Không mang Scope qua thread hoặc giữ Scope mở qua callback bất đồng bộ.
- [ ] Xác minh instrumentation cho executor, Spring @Async và Reactor trước khi tự thêm wrapper.
- [ ] Không đưa object lớn, mutable hoặc dữ liệu nhạy cảm vào Context.
- [ ] Dùng propagator hoặc Baggage có kiểm soát khi cần truyền thông tin qua mạng.
- [ ] Kiểm tra Trace ID/Span ID trong log sau một request đồng bộ và một tác vụ bất đồng bộ.

## Kết luận

Context.current() trả về ngữ cảnh của execution đang chạy; Span.current() lấy span được gắn trong Context đó. Một span chỉ trở thành current sau khi được đặt vào Context, thường qua makeCurrent(), và Scope phải được đóng để khôi phục ngữ cảnh trước đó. Khi công việc chuyển sang thread khác, cần truyền Context một cách rõ ràng; khi đi qua mạng, cần propagator phù hợp. Hiểu đúng các ranh giới này giúp span con, log correlation và telemetry trong ứng dụng Java/Spring Boot giữ được mối liên hệ chính xác.
