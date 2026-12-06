# Rò rỉ ngữ cảnh giữa các yêu cầu dùng chung luồng

Một ứng dụng Spring Boot thường xử lý nhiều request trên cùng một nhóm thread. Request A có thể đặt span của nó làm context hiện tại, sau đó kết thúc và trả thread về pool để request B sử dụng. Nếu phạm vi context của A không được đóng đúng cách, thread có thể tiếp tục mang span cũ. Khi B tạo span mới, OpenTelemetry có thể coi span đó là con của A dù hai request hoàn toàn độc lập.

Trong OpenTelemetry Java, `Context.current()` thường được lưu bằng cơ chế gắn context với thread hiện tại. `Span.makeCurrent()` kích hoạt span trong context đó và trả về một `Scope`. Đóng `Scope` khôi phục context trước đó. Vì thread pool tái sử dụng thread, việc không đóng Scope, đóng sai thứ tự hoặc để MDC sót lại có thể gây rò rỉ ngữ cảnh giữa các request.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, cần hiểu vòng đời context trong cùng tiến trình để traces, logs và các tác vụ bất đồng bộ giữ đúng quan hệ mà không nối nhầm hai request độc lập.

## 1. Context hiện tại và thread dùng chung

`Context` là đối tượng mang dữ liệu gắn với luồng thực thi, trong đó có thể chứa span hiện tại và baggage. `Context.current()` trả về context đang được kích hoạt trên thread hiện tại. `Span.current()` lấy span từ context đó.

Khi tạo span bằng `startSpan()`, OpenTelemetry mặc định dùng context hiện tại làm parent. Vì vậy, context cần phản ánh đúng request hoặc tác vụ đang chạy tại thời điểm tạo span.

Một thread pool có thể được dùng tuần tự như sau:

```mermaid
sequenceDiagram
    participant A as Request A
    participant T as Worker thread
    participant B as Request B
    A->>T: Kích hoạt span A
    T->>T: Xử lý A
    A-->>T: Hoàn tất request A
    Note over T: Scope phải được đóng và context cũ được khôi phục
    B->>T: Xử lý request B
    T->>T: Span B phải có parent đúng của B hoặc là root
```

Nếu Scope của A bị bỏ quên, thread có thể vẫn giữ context A khi B bắt đầu. Khi đó span của B có thể kế thừa trace ID của A. Đây là lỗi nghiêm trọng vì trace hiển thị quan hệ giữa hai request không liên quan, log correlation cũng có thể gắn sai trace ID.

## 2. Vì sao thread pool làm lỗi context khó phát hiện?

Với thread tạo mới cho mỗi tác vụ, một số lỗi ThreadLocal có thể biến mất khi thread kết thúc. Thread pool giữ thread sống lâu và tái sử dụng chúng cho nhiều request. Giá trị ThreadLocal tồn tại cho tới khi được thay đổi hoặc xóa.

Các nguyên nhân thường gặp:

- Gọi `span.makeCurrent()` nhưng không đóng `Scope` khi có exception hoặc return sớm.
- Đóng Scope không theo thứ tự lồng nhau hoặc đóng trên thread khác.
- Chuyển tác vụ sang executor nhưng không capture context của thread gửi.
- Capture context tại thời điểm worker chạy thay vì tại thời điểm submit task.
- Giữ `Span`, `Scope` hoặc context request trong field static/singleton rồi tái sử dụng cho request khác.
- Đưa trace ID và span ID vào MDC nhưng không dọn các key sau khi task kết thúc.
- Tạo một executor wrapper ở lúc khởi động ứng dụng và vô tình capture một context gốc dùng chung cho mọi request.

Lỗi thường chỉ xuất hiện khi hai request được chạy tuần tự trên cùng worker, khi một request ném exception hoặc khi callback chạy ở thread khác. Vì vậy, kiểm tra một request đơn lẻ có thể không phát hiện được.

## 3. Luôn đóng Scope trong mọi đường thực thi

Mẫu an toàn là tạo span, kích hoạt span trong một khối `try-with-resources`, rồi kết thúc span trong `finally`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Order createOrder(CreateOrderCommand command) {
    Span span = tracer.spanBuilder("order.create")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        return orderRepository.save(Order.from(command));
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

Khi rời khối `try`, Java tự đóng Scope, kể cả khi có exception hoặc return. Sau đó `finally` kết thúc span. Hai thao tác có vai trò khác nhau:

- `scope.close()` khôi phục context đã tồn tại trước khi span được kích hoạt.
- `span.end()` đánh dấu span hoàn tất và cho phép SDK xử lý dữ liệu span.

Không thay việc đóng Scope bằng `span.end()`. Kết thúc span không tự khôi phục context hiện tại. Cũng không đóng Scope quá sớm trước khi các lời gọi con cần kế thừa span cha được thực hiện.

## 4. Scope lồng nhau phải được đóng theo thứ tự ngược

Trong một luồng gọi lồng nhau, mỗi lần `makeCurrent()` tạo một phạm vi mới. Khi đóng phạm vi trong cùng thread, context trước đó được khôi phục. Vì vậy, hãy dùng cấu trúc stack: Scope mở sau cùng phải đóng trước.

```java
Span parent = tracer.spanBuilder("order.submit").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    validateOrder();

    Span child = tracer.spanBuilder("order.validate").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        validateAddress();
    } finally {
        child.end();
    }

    reserveInventory();
} finally {
    parent.end();
}
```

Khi `childScope` đóng, context của `parent` lại là current; khi `parentScope` đóng, context trước `parent` được khôi phục. Tránh lưu Scope vào field hoặc đóng nó từ callback chạy trên thread khác. Scope gắn với thread nơi nó được tạo và phải được đóng đúng phạm vi thực thi.

## 5. Truyền Context qua Executor

Context không tự động đi qua mọi ranh giới thread. Khi submit tác vụ sang executor, hãy capture context ở thread gửi rồi activate context đó trong worker.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void notifyCustomerAsync(Order order) {
    Context captured = Context.current();

    executor.execute(captured.wrap(() -> {
        Span span = tracer.spanBuilder("order.notify_customer")
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            notificationClient.sendConfirmation(order);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }));
}
```

`captured.wrap()` giữ context tại thời điểm submit và kích hoạt nó khi Runnable chạy. Span `order.notify_customer` được tạo trong worker sẽ kế thừa parent từ request đã submit task. Khi Runnable kết thúc, wrapper khôi phục context trước đó của worker thread.

Điểm quan trọng là capture context trước khi gọi `executor.execute()`. Nếu gọi `Context.current()` bên trong Runnable, ta chỉ đọc context đang có trên worker; đó có thể là context rỗng hoặc context còn sót từ một task trước.

Không truyền một đối tượng `Scope` sang executor. Hãy truyền `Context`, sau đó tạo và đóng Scope ngay trong thread thực thi.

## 6. CompletableFuture và callback bất đồng bộ

`CompletableFuture` có thể thực thi callback trên thread của caller hoặc trên một executor khác tùy overload. Với `thenApplyAsync`, `thenComposeAsync` hoặc `supplyAsync`, hãy bảo đảm context được capture và kích hoạt trong callback.

Ví dụ dùng `Context.makeCurrent()` rõ ràng:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;

public CompletableFuture<NotificationResult> sendAsync(Order order) {
    Context captured = Context.current();

    return CompletableFuture.supplyAsync(() -> {
        try (Scope scope = captured.makeCurrent()) {
            return notificationClient.send(order);
        }
    }, executor);
}
```

Nếu callback tiếp theo cũng chạy async trên executor khác, cần truyền context vào callback đó nữa:

```java
Context captured = Context.current();

return loadOrderAsync(orderId)
        .thenApplyAsync(captured.wrapFunction(order -> enrich(order)), executor);
```

Một số instrumentation của OpenTelemetry Java Agent có thể tự động truyền context qua các thư viện concurrency phổ biến. Hãy xác định thư viện và phiên bản thực tế đã được instrument; nếu propagation đã tự động, không cần bọc thủ công thêm lần nữa. Việc bọc trùng thường không cần thiết và có thể làm luồng context khó hiểu hơn.

## 7. Tích hợp với Spring `@Async` và TaskExecutor

Spring `@Async` chuyển phương thức sang một executor. Khả năng truyền OpenTelemetry Context phụ thuộc executor, instrumentation agent và cấu hình Spring đang dùng.

Nếu chưa có propagation tự động, có thể dùng `TaskDecorator` để capture context tại thời điểm task được submit:

```java
import io.opentelemetry.context.Context;
import org.springframework.core.task.TaskDecorator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncConfiguration {
    @Bean
    public TaskDecorator otelContextTaskDecorator() {
        return task -> Context.current().wrap(task);
    }
}
```

Gắn decorator vào `ThreadPoolTaskExecutor` được ứng dụng dùng cho `@Async`. Khi task được submit, decorator lấy context của caller và bọc Runnable để kích hoạt context đó trong worker.

Ví dụ trên chỉ minh họa decorator; cấu hình bean executor cụ thể còn cần thiết lập core/max pool size, queue capacity, thread name prefix và shutdown policy theo tải ứng dụng. Nếu Java Agent hoặc integration hiện tại đã instrument executor, hãy xác minh trước khi thêm decorator thủ công.

Không dùng một `Context` được capture lúc tạo bean rồi dùng cho mọi task. Context phải được capture theo từng lần submit để mỗi tác vụ nhận đúng parent của request đã khởi tạo nó.

## 8. Reactive pipeline và chuyển thread

Spring WebFlux và Project Reactor có thể chuyển việc xử lý giữa nhiều thread qua `publishOn`, `subscribeOn` hoặc scheduler. Reactor có `Context` riêng gắn với subscription; OpenTelemetry `Context` là một cơ chế khác. Việc đổi thread có thể khiến `ThreadLocal` không còn phản ánh context của subscription nếu thiếu cầu nối.

Với reactive stack:

- Dùng instrumentation tương thích với phiên bản Reactor/Spring WebFlux để tạo server/client span và truyền context.
- Bật hoặc cấu hình context propagation integration được hỗ trợ cho runtime đang dùng.
- Nếu dùng Micrometer Context Propagation hoặc Reactor context bridge, xác nhận cách bridge map giá trị OpenTelemetry Context vào và ra khỏi Reactor Context.
- Không giả định `Context.current()` trong mọi operator luôn trả về span của subscription nếu pipeline chưa được instrument hoặc bridge.
- Tránh tự tạo root span trong mỗi operator; đặt span ở ranh giới công việc có ý nghĩa và để context propagation duy trì quan hệ cha-con.

Kiểm thử một pipeline có cả `publishOn` và `subscribeOn`, sau đó xác nhận trace ID và parent span ID giữ đúng qua các bước. Nếu trace bị tách sau khi chuyển scheduler, kiểm tra instrumentation Reactor và cấu hình context propagation trước khi thêm ThreadLocal thủ công.

## 9. MDC cũng có thể rò rỉ giữa các request

Một số logging integration đưa `trace_id` và `span_id` vào SLF4J MDC để log có thể tìm theo trace. MDC thường dựa trên ThreadLocal, nên có rủi ro tương tự khi thread pool được tái sử dụng.

Nếu Java Agent hoặc logging appender đã tự quản lý MDC, hãy để integration đó thực hiện việc thiết lập và dọn dẹp. Nếu ứng dụng tự thêm các key MDC, phải dọn đúng các key do mình sở hữu tại ranh giới task hoặc request, kể cả khi có exception.

Ví dụ quản lý thủ công tại một ranh giới task:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.MDC;

public void logWithTraceContext(Runnable work) {
    SpanContext spanContext = Span.current().getSpanContext();
    try {
        if (spanContext.isValid()) {
            MDC.put("trace_id", spanContext.getTraceId());
            MDC.put("span_id", spanContext.getSpanId());
        } else {
            MDC.remove("trace_id");
            MDC.remove("span_id");
        }

        work.run();
    } finally {
        MDC.remove("trace_id");
        MDC.remove("span_id");
    }
}
```

Ví dụ giả định phương thức sở hữu hai key MDC này trong suốt task. Nếu ứng dụng có MDC scope lồng nhau, hãy lưu và khôi phục giá trị trước đó theo đúng quy tắc của scope thay vì xóa key của thành phần khác. Không xóa toàn bộ MDC nếu ứng dụng còn dùng các key khác như request ID hoặc tenant đã được quản lý riêng.

MDC không thay thế OpenTelemetry Context. Có `trace_id` trong MDC không đồng nghĩa `Span.current()` đã được khôi phục; hai cơ chế cần được quản lý và kiểm tra riêng.

## 10. Những anti-pattern gây rò rỉ context

| Anti-pattern | Hệ quả | Cách xử lý |
|---|---|---|
| Không đóng Scope | Request sau có thể kế thừa span cũ | Dùng try-with-resources |
| Chỉ gọi `span.end()` | Context current không được khôi phục | Đóng Scope và kết thúc span riêng biệt |
| Đóng Scope trên thread khác | Context của worker có thể sai hoặc không được khôi phục | Tạo/đóng Scope trong cùng thread |
| Capture context bên trong Runnable | Lấy context của worker thay vì caller | Capture trước khi submit task |
| Dùng một context capture lúc startup cho mọi request | Nhiều task có thể dùng chung parent sai | Capture theo từng lần submit |
| Chuyển `Span` hoặc `Scope` qua thread pool | Vòng đời và parent context khó kiểm soát | Truyền `Context`, activate Scope ở worker |
| Không dọn MDC | Log request sau có thể mang trace ID cũ | Dọn các key do ứng dụng quản lý trong `finally` |
| Giả định Reactor Context và OTel Context là một | Mất context khi đổi scheduler | Dùng bridge/instrumentation tương thích và kiểm thử |
| Bọc propagation thủ công trùng với agent | Cấu hình phức tạp và khó chẩn đoán | Xác định một cơ chế propagation cho từng ranh giới |

## 11. Kiểm tra rò rỉ bằng thread pool một worker

Một bài kiểm tra hữu ích là dùng executor chỉ có một worker để bảo đảm hai tác vụ chạy trên cùng thread. Tác vụ đầu tiên kích hoạt span rồi kết thúc; tác vụ thứ hai xác nhận không còn span của tác vụ trước.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService singleWorker = Executors.newSingleThreadExecutor();

try {
    singleWorker.submit(() -> {
        Span span = tracer.spanBuilder("test.request_a").startSpan();
        try (Scope scope = span.makeCurrent()) {
            assertTrue(Span.current().getSpanContext().isValid());
        } finally {
            span.end();
        }
    }).get();

    singleWorker.submit(() -> {
        assertFalse(Span.current().getSpanContext().isValid());
    }).get();
} finally {
    singleWorker.shutdown();
}
```

Ví dụ giả định `tracer` đã được cung cấp từ test fixture và không có parent context được truyền vào worker trước tác vụ thứ hai. Nếu có instrumentation tự động tạo context cho từng task, hãy kiểm tra điều kiện tương ứng của test.

Có thể mở rộng bài test bằng cách cho tác vụ A ném exception giữa chừng. Tác vụ B vẫn phải thấy context trước đó của worker, không phải span A. Đây là cách kiểm tra hiệu quả cho lỗi chỉ xuất hiện trên exception path.

## 12. Quy trình điều tra khi trace bị nối nhầm

Khi phát hiện hai request không liên quan xuất hiện trong cùng trace, hãy kiểm tra theo thứ tự:

1. Xác định request đầu tiên và request tiếp theo có chạy trên cùng worker thread hay không.
2. Kiểm tra mọi lời gọi `makeCurrent()` có Scope tương ứng được đóng trong `try-with-resources`.
3. Kiểm tra `finally` có kết thúc span và exception path có bỏ qua thao tác cleanup không.
4. Kiểm tra Scope có bị đóng sai thứ tự hoặc trên thread khác không.
5. Với executor, xác nhận context được capture ở caller trước khi submit và được activate trong worker.
6. Với `CompletableFuture` hoặc `@Async`, xác định agent/integration đã tự propagate chưa.
7. Với Reactor/WebFlux, kiểm tra bridge giữa Reactor Context và OpenTelemetry Context qua scheduler.
8. Kiểm tra MDC có còn `trace_id` hoặc `span_id` từ task trước không.
9. Lặp lại bằng thread pool một worker và test có exception để xác nhận cleanup.

Đừng chỉ xóa trace ID khỏi log để che triệu chứng. Cần tìm đúng ranh giới nơi context hoặc MDC không được khôi phục, vì lỗi đó có thể làm sai parent-child relationship của spans chứ không chỉ ảnh hưởng log.

## 13. Checklist trước khi triển khai

- Mọi `Span.makeCurrent()` đều có Scope được đóng trên cùng thread.
- Scope được đóng theo thứ tự lồng nhau ngược lại.
- `span.end()` luôn được gọi trên mọi đường thực thi.
- Không giữ Scope hoặc Span request trong field dùng chung giữa các request.
- Context được capture tại thời điểm submit tác vụ bất đồng bộ.
- Worker kích hoạt Context trong phạm vi task và khôi phục context sau khi hoàn tất.
- `CompletableFuture`, Spring `@Async` và executor dùng propagation đã được xác minh.
- Reactive pipeline có bridge phù hợp và đã kiểm tra qua scheduler switch.
- MDC trace keys được dọn đúng phạm vi; không xóa key thuộc thành phần khác.
- Test dùng một worker và exception path không phát hiện context của request trước.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, context trong tiến trình cần được xem như trạng thái có phạm vi và vòng đời rõ ràng. Đóng Scope khôi phục context trên thread hiện tại; capture Context chuyển đúng parent qua executor; bridge reactive nối context qua scheduler; cleanup MDC ngăn log mang định danh cũ. Khi các ranh giới này được quản lý nhất quán, thread pool có thể tái sử dụng an toàn mà không nối nhầm traces của các request độc lập.
