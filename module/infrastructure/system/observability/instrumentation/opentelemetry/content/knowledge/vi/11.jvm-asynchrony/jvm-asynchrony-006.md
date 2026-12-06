# Spring @Async và lịch chạy tác vụ nền

Trong ứng dụng Java/Spring Boot, một request HTTP có thể khởi tạo công việc chạy ở thread khác để trả response sớm hơn. Các tác vụ như gửi email, tạo báo cáo, đồng bộ dữ liệu hoặc xử lý định kỳ thường được chạy qua `@Async`, `TaskExecutor` hoặc `@Scheduled`. Khi luồng xử lý chuyển thread, thông tin context của OpenTelemetry (OTel) cần được truyền đúng để trace vẫn thể hiện được mối liên hệ giữa request ban đầu và công việc nền.

Hai vấn đề cần giải quyết riêng biệt là **context propagation** và **span lifecycle**. Context propagation giữ trace context và baggage khi tác vụ chạy trên thread khác. Span lifecycle xác định thao tác nền bắt đầu, kết thúc và ghi nhận lỗi ở đâu. Với tác vụ định kỳ không xuất phát từ request, thường cần tạo một trace mới cho mỗi lần chạy thay vì kế thừa context còn sót trên scheduler thread.

## Vì sao @Async và scheduler cần xử lý context?

OpenTelemetry Java lưu context hiện hành theo cơ chế gắn với execution context của thread. Khi mã đồng bộ gọi một hàm con trên cùng thread, hàm đó có thể đọc span hiện hành. Nhưng khi công việc được submit sang một executor, thread thực thi có thể khác thread gửi tác vụ. `ThreadLocal` hoặc context của thread gọi không tự động trở thành context của thread worker nếu executor không có cơ chế truyền context.

Ví dụ luồng xử lý:

```text
HTTP request thread
  └── SERVER span: POST /orders
       └── submit @Async task
             |
             v
       Executor worker thread
         └── INTERNAL span: order.send-confirmation
```

Nếu context không được truyền, span của `order.send-confirmation` có thể trở thành trace gốc độc lập hoặc không có parent như mong muốn. Nếu context được truyền đúng, span có thể tiếp tục trace của request ban đầu. Baggage trong context cũng có thể đi theo, nếu propagator và cơ chế truyền context được cấu hình.

Spring `@Async` chỉ yêu cầu Spring thực thi phương thức thông qua một executor. Annotation này tự nó không phải cam kết rằng mọi thông tin OpenTelemetry sẽ được truyền qua mọi cấu hình executor. Hành vi thực tế phụ thuộc Java agent, instrumentation của executor và cách ứng dụng cấu hình Spring.

## Cấu hình @EnableAsync và TaskExecutor

Spring cần bật async processing và có executor để chạy tác vụ. Có thể cấu hình `ThreadPoolTaskExecutor` với pool riêng cho công việc nền:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;

@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean(name = "applicationTaskExecutor")
    public Executor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("app-async-");
        executor.initialize();
        return executor;
    }
}
```

Các con số trong ví dụ chỉ là cấu hình minh họa. Kích thước pool và queue cần dựa trên thời gian xử lý, tải, giới hạn tài nguyên và chính sách từ chối tác vụ. Queue không giới hạn có thể làm bộ nhớ tăng liên tục khi tốc độ submit lớn hơn tốc độ xử lý.

Khai báo executor tường minh giúp xác định thread pool nào chạy công việc. Khi có nhiều nhóm tác vụ, có thể dùng executor riêng với tên qualifier để kiểm soát tải và quan sát từng nhóm. Cần bảo đảm phương thức `@Async` được gọi qua Spring proxy; self-invocation trong cùng bean thường không đi qua proxy nên có thể không chạy bất đồng bộ như dự kiến.

## Truyền OpenTelemetry Context bằng TaskDecorator

Spring `TaskDecorator` cho phép bọc `Runnable` trước khi executor thực thi. Có thể capture context hiện tại lúc tác vụ được submit và khôi phục nó khi worker thread chạy:

```java
import io.opentelemetry.context.Context;
import org.springframework.core.task.TaskDecorator;

public class OpenTelemetryTaskDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable runnable) {
        Context capturedContext = Context.current();
        return capturedContext.wrap(runnable);
    }
}
```

Gắn decorator vào executor:

```java
@Bean(name = "applicationTaskExecutor")
public ThreadPoolTaskExecutor applicationTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(12);
    executor.setQueueCapacity(200);
    executor.setThreadNamePrefix("app-async-");
    executor.setTaskDecorator(new OpenTelemetryTaskDecorator());
    executor.initialize();
    return executor;
}
```

`Context.current()` được gọi trong lúc Spring áp dụng decorator cho task, khi tác vụ vẫn đang được submit từ thread gọi. `Context.wrap(runnable)` tạo wrapper để context đã capture trở thành current trong lúc runnable chạy và được khôi phục sau đó. Cách này truyền context, không tự tạo span mới cho phương thức `@Async`.

Trước khi thêm decorator thủ công, hãy kiểm tra Java agent hoặc instrumentation đang dùng có tự động propagate context qua executor đó chưa. Nếu đã có cơ chế tự động, thêm một decorator thứ hai có thể không cần thiết hoặc làm hành vi khó hiểu. Chỉ chọn một cơ chế propagation cho mỗi executor sau khi kiểm chứng.

## Tạo span cho phương thức @Async

Context được truyền đúng không có nghĩa phương thức async tự động có một span riêng. Nếu muốn đo thời lượng và kết quả của công việc nền, hãy tạo span ở ranh giới phương thức đó.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class NotificationService {
    private final Tracer tracer;

    public NotificationService(Tracer tracer) {
        this.tracer = tracer;
    }

    @Async("applicationTaskExecutor")
    public void sendOrderConfirmation(String orderType) {
        Span span = tracer.spanBuilder("order.send-confirmation")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.type", orderType);
            sendNotification();
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void sendNotification() {
        // Gửi thông báo qua provider đã cấu hình.
    }
}
```

Khi được gọi từ một request đang có span hiện hành và executor đã propagate context, span `order.send-confirmation` sẽ trở thành span con của request. `try-with-resources` giới hạn scope trên worker thread; `finally` kết thúc span cả khi gửi thông báo thất bại.

Trong thực tế, lỗi của phương thức `@Async` trả về `void` không thể được caller nhận qua một `Future`. Cần cấu hình `AsyncUncaughtExceptionHandler` hoặc cơ chế xử lý lỗi phù hợp nếu caller cần biết lỗi. Với phương thức trả `CompletableFuture`, lỗi có thể được quan sát qua future; span vẫn phải kết thúc ở thời điểm công việc thực sự hoàn tất.

## @Async trả về CompletableFuture

Khi phương thức async trả về `CompletableFuture`, không kết thúc span ngay sau khi tạo future. Span cần bao trùm thời gian thực thi thực tế. Một cách đơn giản là tạo span bên trong phương thức async và kết thúc nó khi phần tính toán hoàn tất:

```java
@Async("applicationTaskExecutor")
public CompletableFuture<ReportResult> buildReport(String reportType) {
    Span span = tracer.spanBuilder("report.build")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        ReportResult result = generateReport(reportType);
        return CompletableFuture.completedFuture(result);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        return CompletableFuture.failedFuture(exception);
    } finally {
        span.end();
    }
}
```

Ví dụ này thực hiện công việc đồng bộ bên trong worker thread rồi trả về một future đã hoàn tất; span kết thúc sau khi `generateReport` hoàn tất. Nếu công việc tiếp tục bất đồng bộ qua callback hoặc một future khác, phải giữ context và span cho tới khi chuỗi công việc đó thực sự hoàn tất. Không đóng scope trên thread gọi rồi kỳ vọng nó vẫn còn current trong callback chạy ở thread khác.

Với chuỗi `thenApply`, `thenCompose` hoặc `whenComplete`, dùng cơ chế context propagation được thư viện OTel/framework hỗ trợ hoặc capture context và khôi phục trong callback. Không tự bọc nhiều lớp nếu Java agent đã instrument `CompletableFuture` và truyền context cho đúng phiên bản/runtime.

## Tác vụ @Scheduled có context riêng

`@Scheduled` chạy theo lịch và thường không bắt nguồn từ HTTP request. Vì không có request context để kế thừa, mỗi lần chạy thường nên có một span gốc riêng mô tả lần thực thi đó. Không nên để scheduler thread vô tình kế thừa context cũ từ tác vụ trước.

Ví dụ tạo một span mới cho mỗi lần chạy đồng bộ:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class InventoryReconciliationJob {
    private final Tracer tracer;

    public InventoryReconciliationJob(Tracer tracer) {
        this.tracer = tracer;
    }

    @Scheduled(fixedDelayString = "${jobs.inventory.delay:60000}")
    public void reconcile() {
        Span span = tracer.spanBuilder("inventory.reconcile")
                .setSpanKind(SpanKind.INTERNAL)
                .setNoParent()
                .startSpan();

        try (Scope scope = span.storeInContext(Context.root()).makeCurrent()) {
            reconcileInventory();
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void reconcileInventory() {
        // Đối soát dữ liệu tồn kho.
    }
}
```

`setNoParent()` tạo span không kế thừa span hiện hành. Scope được mở với context gốc chứa span mới, giúp các thao tác instrument bên trong có thể trở thành span con của job. Nếu job được kích hoạt bởi một message hoặc request cụ thể và cần liên kết với nguồn kích hoạt, hãy thiết kế parent hoặc span link theo ngữ nghĩa đó thay vì luôn tạo root độc lập.

Với job chạy lâu hoặc xử lý nhiều nhóm dữ liệu, có thể tạo span con cho từng batch có ý nghĩa. Không tạo span cho từng record nếu số lượng quá lớn; dùng metrics để tổng hợp số record và event để đánh dấu một số mốc quan trọng.

## Scheduler và executor riêng

Spring có thể dùng scheduler riêng cho `@Scheduled` và executor riêng cho `@Async`. Khi tùy chỉnh thread pool, hãy đặt tên thread rõ ràng và cấu hình giới hạn queue/concurrency phù hợp. Với scheduler, tránh cấu hình quá nhiều thread nếu job có thể truy cập cùng tài nguyên hoặc chạy chồng lấn.

Nếu scheduled job được chạy bất đồng bộ bên trong một scheduler method, xác định rõ span nào đại diện cho lần kích hoạt và span nào đại diện cho công việc thực thi. Có thể tạo span `inventory.reconcile.trigger` cho lần kích hoạt và span `inventory.reconcile` trong worker, nối chúng bằng parent-child nếu context được truyền hoặc bằng link nếu công việc có vòng đời độc lập.

Không dùng một span duy nhất sống xuyên suốt toàn bộ vòng đời ứng dụng cho một scheduled job chạy lặp. Mỗi lần chạy là một lần thực thi riêng, cần span mới để thời lượng, trạng thái và lỗi được phân biệt.

## Kiểm tra context propagation trong @Async

Một bài kiểm tra hữu ích bắt đầu từ một request có trace context, gọi một bean khác qua proxy `@Async`, rồi xác minh span của công việc nền có cùng Trace ID và parent span phù hợp.

Các bước kiểm tra:

1. Gửi request tới endpoint được Java agent hoặc Spring instrumentation tạo server span.
2. Request gọi một bean khác có phương thức `@Async` dùng executor đã cấu hình.
3. Phương thức async tạo span `order.send-confirmation`.
4. Quan sát trace ở Collector/backend và kiểm tra Trace ID, parent span ID, tên span và thời gian.
5. Thử bỏ TaskDecorator trong môi trường test để xác định liệu agent/framework đã propagate context tự động hay chưa.
6. Gây lỗi trong tác vụ và xác minh span vẫn kết thúc với exception/status phù hợp.

Không chỉ kiểm tra log có cùng Trace ID; cần kiểm tra quan hệ parent-child. Hai span có thể cùng Trace ID nhưng không có quan hệ cha-con trực tiếp nếu chúng được nối bằng link hoặc có parent khác.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Span async trở thành trace mới | Context không được propagate qua executor. | Kiểm tra agent instrumentation hoặc thêm TaskDecorator capture/restore. |
| Span async không xuất hiện | Phương thức không được gọi qua Spring proxy, SDK không hoạt động hoặc span chưa được tạo. | Kiểm tra `@EnableAsync`, bean boundary, executor và provider. |
| Span kết thúc ngay khi future mới được tạo | Span được đóng trước khi công việc bất đồng bộ hoàn tất. | Kết thúc span trong callback/final completion của future. |
| Context rò sang task kế tiếp | Scope không được đóng đúng cách hoặc tự quản lý ThreadLocal sai. | Dùng `try-with-resources` và context wrapper. |
| Scheduled job có parent lạ | Scheduler thread còn context không mong muốn hoặc code không tạo root rõ ràng. | Dùng `setNoParent()` cho job độc lập và mở scope với context của span mới. |
| Có span trùng quanh executor | Agent và TaskDecorator/custom instrumentation cùng can thiệp không cần thiết. | Xác định một cơ chế propagation chính và tránh tạo span trùng. |
| Lỗi async không được caller quan sát | Phương thức trả `void` hoặc không cấu hình handler. | Dùng `CompletableFuture` hoặc `AsyncUncaughtExceptionHandler` phù hợp. |

## Nguyên tắc vận hành

- Dùng executor có giới hạn và tên rõ ràng cho từng nhóm công việc nền.
- Kiểm tra Java agent có tự động propagate context qua executor/framework đang dùng trước khi thêm TaskDecorator.
- Capture context khi submit task và khôi phục context trong worker; không giữ Scope xuyên thread.
- Tạo span tại ranh giới công việc nền nếu cần đo thời lượng và kết quả.
- Kết thúc span sau khi công việc thực sự hoàn tất, kể cả exception, cancellation hoặc lỗi submit.
- Với `@Scheduled` độc lập, tạo root span mới cho mỗi lần chạy; không kế thừa context cũ ngoài ý muốn.
- Giữ tên span ổn định, attributes có chọn lọc và tránh dữ liệu nhạy cảm.
- Theo dõi queue depth, task rejection, thời gian chạy job, lỗi và telemetry bị drop.

Spring `@Async` và `@Scheduled` giúp ứng dụng Java/Spring Boot xử lý công việc ngoài request thread, nhưng muốn trace phản ánh đúng luồng thực thi thì phải quản lý context và vòng đời span theo thread thực tế. Hãy xác minh cơ chế propagation của executor, dùng TaskDecorator khi cần, tạo span cho từng tác vụ có ý nghĩa và kết thúc span khi công việc hoàn tất. Với lịch chạy độc lập, tạo trace mới cho mỗi lần thực thi để telemetry không mang nhầm ngữ cảnh từ tác vụ khác.
