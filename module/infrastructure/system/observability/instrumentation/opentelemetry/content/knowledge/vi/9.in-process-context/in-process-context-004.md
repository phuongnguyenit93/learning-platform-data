# Scope và cơ chế khôi phục ngữ cảnh trước đó

Trong ứng dụng Java/Spring Boot, OpenTelemetry dùng Context để mang ngữ cảnh hiện tại trong quá trình xử lý, chẳng hạn span đang active, trace context và baggage. Khi một đoạn mã cần làm cho một Context trở thành ngữ cảnh hiện tại, nó gọi makeCurrent() và nhận về một Scope. Scope xác định khoảng thời gian mà Context đó được áp dụng. Khi Scope được đóng, ngữ cảnh trước đó được khôi phục.

Cơ chế này đặc biệt quan trọng khi các span lồng nhau, khi một hàm gọi service khác, hoặc khi mã chạy trên thread pool có các thread được tái sử dụng. Nếu không đóng Scope đúng cách, context của request trước có thể rò rỉ sang công việc tiếp theo. Nếu đóng sai thứ tự, span cha có thể không còn là span hiện tại tại thời điểm mã cần nó.

Bài học thuộc module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, tập trung vào Scope và cách khôi phục ngữ cảnh trong cùng tiến trình Java. Nội dung giải thích Context.current(), makeCurrent(), quy tắc lồng Scope, xử lý exception, và cách truyền Context an toàn qua executor hoặc Spring asynchronous tasks.

## 1. Context và Scope giải quyết hai vấn đề khác nhau

OpenTelemetry Java phân tách dữ liệu ngữ cảnh với thao tác kích hoạt ngữ cảnh:

- **Context** là đối tượng mang các giá trị ngữ cảnh như Span hiện tại, baggage và các giá trị được instrumentation tích hợp. Context có tính bất biến: thêm một giá trị sẽ tạo Context mới thay vì sửa đối tượng cũ.
- **Scope** là handle đại diện cho khoảng thời gian một Context được gắn làm current trong execution flow hiện tại. Scope được trả về khi gọi Context.makeCurrent() hoặc Span.makeCurrent().
- **Context.current()** đọc Context đang được kích hoạt tại vị trí thực thi hiện tại.
- **Scope.close()** kết thúc khoảng kích hoạt và khôi phục Context đã current trước đó.

Có thể hình dung Context là nội dung cần mang theo, còn Scope là thao tác tạm thời đặt nội dung đó vào vị trí hiện tại. Context có thể được giữ và truyền sang một task khác; Scope phải được mở và đóng đúng trong đoạn thực thi mà nó quản lý.

~~~mermaid
flowchart TD
    A["Context C0 đang current"] --> B["C1.makeCurrent()"]
    B --> C["Scope S1 mở<br/>Context C1 current"]
    C --> D["C2.makeCurrent()"]
    D --> E["Scope S2 mở<br/>Context C2 current"]
    E --> F["S2.close()"]
    F --> G["Khôi phục C1"]
    G --> H["S1.close()"]
    H --> I["Khôi phục C0"]
~~~

Mô hình này là nền tảng của nested scopes. Mỗi lần kích hoạt tạo một Scope mới; khi Scope bên trong đóng, Context trước đó được phục hồi. Khi Scope bên ngoài đóng, Context ban đầu được phục hồi.

## 2. Context.current() và makeCurrent()

Context.current() trả về ngữ cảnh đang được kích hoạt cho luồng thực thi hiện tại. Nếu chưa có Scope nào được mở, giá trị thường là Context gốc của storage hiện tại. Việc đọc Context không tự tạo span và cũng không tự gửi telemetry.

Ví dụ lấy span hiện tại:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;

Context currentContext = Context.current();
Span currentSpan = Span.fromContext(currentContext);
~~~

Nếu không có span hợp lệ trong Context, Span.current() trả về span mặc định không ghi nhận dữ liệu. Vì vậy, khi cần biết có span thực sự hay không, có thể kiểm tra Span.current().getSpanContext().isValid().

### 2.1 Kích hoạt một Span làm current

Span.makeCurrent() là cách tiện lợi để đưa span vào Context hiện tại. Ví dụ:

~~~java
Span span = tracer.spanBuilder("checkout.calculate-total")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    // Span.current() trả về span vừa tạo.
    checkoutService.calculateTotal();
} finally {
    span.end();
}
~~~

Trong thời gian Scope còn mở, các instrumentation được gọi bên trong có thể đọc span này làm parent mặc định. Khi Scope đóng, Context trước đó được phục hồi. Span vẫn là một đối tượng độc lập và cần được kết thúc bằng end(); đóng Scope không tự kết thúc span.

### 2.2 Kích hoạt một Context cụ thể

Nếu đã có Context chứa các giá trị cần dùng, có thể gọi makeCurrent() trực tiếp:

~~~java
import io.opentelemetry.context.ContextKey;

ContextKey<String> requestKey = ContextKey.named("request-category");
Context requestContext = Context.current().with(requestKey, "checkout");

try (Scope scope = requestContext.makeCurrent()) {
    requestHandler.handle();
}
~~~

Phương thức with() tạo Context mới chứa giá trị bổ sung. Nó không sửa Context ban đầu. Khi Scope đóng, Context ban đầu lại trở thành current.

Không nên giữ Scope trong field của singleton hoặc chia sẻ Scope giữa các request. Scope biểu diễn trạng thái kích hoạt tạm thời của execution flow, còn Context mới là đối tượng có thể truyền qua ranh giới task.

## 3. Cơ chế khôi phục Context trước đó

Điểm quan trọng của Scope là nó khôi phục đúng Context đã tồn tại trước khi Scope được mở, chứ không đơn giản đặt Context về rỗng. Điều này cho phép các hàm lồng nhau kích hoạt Context riêng mà không phá ngữ cảnh của caller.

Giả sử Context ban đầu là C0:

1. Mã gọi C1.makeCurrent(), current trở thành C1.
2. Bên trong C1, mã gọi C2.makeCurrent(), current trở thành C2.
3. Khi Scope của C2 đóng, current quay lại C1.
4. Khi Scope của C1 đóng, current quay lại C0.

Đây là lý do nên dùng try-with-resources. Cú pháp này bảo đảm close() được gọi ngay cả khi khối mã kết thúc bằng return hoặc ném exception.

### 3.1 Ví dụ nested scopes với hai span

~~~java
Span parent = tracer.spanBuilder("checkout.process")
    .startSpan();

try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("checkout.validate")
        .startSpan();

    try (Scope childScope = child.makeCurrent()) {
        // Span.current() là child.
        validationService.validate();
    } finally {
        child.end();
    }

    // Scope của child đã đóng nên Span.current() lại là parent.
    pricingService.calculate();
} finally {
    parent.end();
}
~~~

Khi childScope đóng, OpenTelemetry khôi phục Context của parent. Vì vậy, pricingService vẫn chạy trong parent span. Khi parentScope đóng, Context đã current trước khi bắt đầu checkout.process được khôi phục.

Nếu bỏ qua childScope.close(), các lời gọi tiếp theo có thể vẫn nhìn thấy child là span hiện tại. Nếu bỏ qua parentScope.close(), context của checkout.process có thể tồn tại ngoài phạm vi mong muốn.

### 3.2 Thứ tự đóng Scope

Các Scope lồng nhau phải được đóng theo thứ tự ngược với thứ tự mở. Scope gần nhất được mở phải đóng trước. Try-with-resources tự thực hiện quy tắc này khi tài nguyên được khai báo theo thứ tự.

~~~java
import io.opentelemetry.context.ContextKey;

ContextKey<String> outerKey = ContextKey.named("outer-value");
ContextKey<String> innerKey = ContextKey.named("inner-value");

Context outer = Context.current().with(outerKey, "outer");
try (Scope outerScope = outer.makeCurrent()) {
    Context inner = Context.current().with(innerKey, "inner");
    try (Scope innerScope = inner.makeCurrent()) {
        performInnerWork();
    }

    performOuterWork();
}
~~~

Sau innerScope.close(), innerValue không còn là giá trị current; Context outer được phục hồi. Sau outerScope.close(), Context ban đầu được phục hồi.

Không đóng Scope bên ngoài trước Scope bên trong. Việc đóng sai thứ tự làm hỏng ngăn xếp Context mà đoạn mã lồng nhau đang dựa vào, và có thể khiến việc khôi phục không đúng như mong muốn.

## 4. Dùng try-with-resources để bảo đảm Scope được đóng

Scope là tài nguyên có vòng đời rõ ràng. Cách dễ đọc và an toàn nhất là dùng try-with-resources:

~~~java
import io.opentelemetry.api.trace.StatusCode;

Span span = tracer.spanBuilder("orders.persist")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    orderRepository.save(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Java đóng Scope khi rời khỏi khối try-with-resources, trước khi chuyển sang catch hoặc finally. Sau đó finally kết thúc span. Điều này bảo đảm exception handler bên ngoài không vô tình chạy trong Scope của span đã kết thúc.

Một mẫu khác dùng Context trực tiếp:

~~~java
Context context = Context.current().with(span);

try (Scope scope = context.makeCurrent()) {
    orderRepository.save(order);
} finally {
    span.end();
}
~~~

Hai cách có cùng mục tiêu kích hoạt span trong Context hiện tại. Span.makeCurrent() thường ngắn gọn hơn và thể hiện rõ ý định.

### 4.1 Vì sao không nên tự quản lý close bằng nhiều nhánh?

Ví dụ dễ lỗi:

~~~java
Scope scope = span.makeCurrent();

if (invalidOrder) {
    return;
}

repository.save(order);
scope.close();
~~~

Nếu hàm return sớm, Scope không được đóng. Nếu repository ném exception, Scope cũng không được đóng. Một thread trong pool có thể tiếp tục chạy với Context của request cũ.

Hãy thay bằng:

~~~java
try (Scope scope = span.makeCurrent()) {
    if (invalidOrder) {
        return;
    }

    repository.save(order);
}
~~~

Try-with-resources xử lý cả return, exception và đường đi bình thường. Không cần viết nhiều lời gọi close() cho từng nhánh.

## 5. Context storage và thread-local trong cùng tiến trình

OpenTelemetry Java thường dùng ContextStorage dựa trên thread-local để xác định Context.current() của thread hiện tại. Khi một Scope được mở, Context được kích hoạt trong thread đó. Khi Scope đóng, giá trị thread-local trước đó được khôi phục.

Cơ chế này phù hợp với mã đồng bộ: controller gọi service, service gọi repository, các lời gọi nằm trên cùng thread và cùng chia sẻ Context hiện tại. Nhưng thread-local không tự động biến Context thành dữ liệu gắn với một task khi task được chuyển sang thread khác.

Thread pool tái sử dụng worker thread. Nếu một task mở Scope rồi không đóng, task kế tiếp trên cùng worker có thể nhìn thấy Context không thuộc request của nó. Đây là một dạng context leak có thể làm trace bị gắn nhầm parent hoặc log mang Trace ID của request khác.

Các nguyên tắc:

- Mở Scope ở đúng nơi cần Context.
- Đóng Scope trong cùng cấu trúc điều khiển, kể cả khi có exception.
- Không lưu Scope trong biến static, singleton hoặc object dùng chung giữa request.
- Không truyền Scope sang thread khác để đóng ở đó.
- Truyền Context qua task boundary, rồi mở Scope mới bên trong task nhận.
- Kiểm tra Context.current() sau các khối lồng nhau trong unit test nếu logic phụ thuộc vào việc phục hồi.

## 6. Truyền Context qua Executor và thread pool

Khi submit một Runnable sang Executor, Context hiện tại của thread gửi không mặc nhiên được mang sang worker thread. Cần chụp Context tại thời điểm submit và bọc task bằng Context.wrap().

~~~java
Context capturedContext = Context.current();

executor.execute(capturedContext.wrap(() -> {
    Span span = tracer.spanBuilder("orders.async-enrich")
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        enrichmentService.enrich(order);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
~~~

Context.wrap(Runnable) tạo một Runnable sẽ kích hoạt Context đã chụp trong lúc task chạy. Khi Runnable kết thúc, Scope do wrapper quản lý được đóng và Context trước đó của worker thread được phục hồi. Scope của span bên trong lại khôi phục Context đã chụp.

Không chụp Context quá muộn. Hãy gọi Context.current() ở thread gửi tại thời điểm tạo hoặc submit task. Nếu task được đưa vào queue rồi mới lấy Context từ worker, Context nhận được có thể là Context của một công việc hoàn toàn khác.

### 6.1 Callable và CompletableFuture

Với Callable, có thể dùng Context.wrap(Callable) để mang Context qua executor:

~~~java
Context captured = Context.current();

Future<Result> future = executor.submit(
    captured.wrap(() -> calculationService.calculate())
);
~~~

Với CompletableFuture, cần chú ý executor được dùng cho từng continuation. Một callback chạy bằng executor khác vẫn cần Context được chụp và bọc phù hợp:

~~~java
Context captured = Context.current();

CompletableFuture.supplyAsync(
    captured.wrap(() -> orderService.load(orderId)),
    executor
).thenApplyAsync(
    captured.wrap(order -> pricingService.price(order)),
    executor
);
~~~

Ví dụ dùng cùng Context chụp cho hai giai đoạn. Nếu continuation cần Context của span mới được tạo trong giai đoạn trước, hãy thiết kế rõ thời điểm chụp Context và span lifecycle. Không giả định mọi callback của CompletableFuture luôn chạy trên cùng thread hoặc tự động kế thừa thread-local.

### 6.2 Phân biệt Context.wrap và Scope

Context.wrap() bọc task để tự động kích hoạt rồi khôi phục Context khi task chạy xong. Scope là handle của một lần kích hoạt cụ thể. Khi dùng Context.wrap(), thường không cần tự tạo Scope bên ngoài task chỉ để truyền context qua executor.

Bên trong task, khi tạo span mới, vẫn cần mở Scope của span đó nếu muốn các lời gọi lồng nhau thấy span mới là current. Hai cơ chế bổ sung cho nhau: wrap truyền Context qua ranh giới task; Scope quản lý Context trong một đoạn thực thi.

## 7. Tích hợp với Spring asynchronous execution

Trong Spring Boot, các phương thức @Async thường chạy trên TaskExecutor. Nếu không có instrumentation tự động hoặc cấu hình context propagation phù hợp, Context của caller có thể không được truyền đến thread xử lý.

Spring cung cấp TaskDecorator để bọc Runnable trước khi executor thực thi. Có thể dùng Context.current().wrap(runnable) tại thời điểm decorate để chụp Context của caller:

~~~java
import io.opentelemetry.context.Context;
import org.springframework.core.task.TaskDecorator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncContextConfiguration {
    @Bean
    TaskDecorator openTelemetryContextTaskDecorator() {
        return task -> Context.current().wrap(task);
    }
}
~~~

Đăng ký TaskDecorator với TaskExecutor mà ứng dụng sử dụng cho @Async. Cách cấu hình executor cụ thể tùy phiên bản Spring Boot và loại executor. Nếu Java agent hoặc integration của framework đã truyền Context, tránh bọc lặp lại mà không có chủ đích; hãy xác minh behavior trước khi thêm decorator.

### 7.1 Ví dụ executor có TaskDecorator

~~~java
@Bean
ThreadPoolTaskExecutor applicationTaskExecutor(
    TaskDecorator openTelemetryContextTaskDecorator
) {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(16);
    executor.setQueueCapacity(200);
    executor.setThreadNamePrefix("app-async-");
    executor.setTaskDecorator(openTelemetryContextTaskDecorator);
    return executor;
}
~~~

TaskDecorator không tự tạo span cho công việc nền. Nó chỉ bảo đảm Context hiện tại của caller được kích hoạt trong task. Nếu cần span riêng cho công việc nền, hãy tạo span trong phương thức async và dùng try-with-resources để đóng Scope.

### 7.2 Ranh giới giữa request và background job

Có hai cách thiết kế tùy ý nghĩa của công việc:

- Nếu công việc async là phần tiếp tục trực tiếp của request và cần cùng trace, truyền Context hiện tại sang task. Span bên trong task trở thành con của span đã được chụp.
- Nếu công việc được tách thành một workflow độc lập, có thể bắt đầu trace mới và dùng span link để tham chiếu đến request đã tạo job. Bài toán này khác với việc chỉ khôi phục Scope trong cùng thread.

Không giữ Scope của request mở cho đến khi background job hoàn tất nếu request và job có vòng đời độc lập. Request có thể kết thúc trước; giữ Scope lâu làm kéo dài ngữ cảnh và có thể khiến thread request bị chiếm dụng.

## 8. Context với span cha-con và thao tác không có parent

Khi tạo span mới trong lúc Context hiện tại chứa một span hợp lệ, SpanBuilder mặc định dùng span đó làm parent. Điều này khiến Scope ảnh hưởng trực tiếp đến cấu trúc trace.

~~~java
Span outer = tracer.spanBuilder("checkout.submit").startSpan();

try (Scope outerScope = outer.makeCurrent()) {
    Span inner = tracer.spanBuilder("checkout.reserve-stock").startSpan();

    try (Scope innerScope = inner.makeCurrent()) {
        inventoryService.reserve();
    } finally {
        inner.end();
    }
} finally {
    outer.end();
}
~~~

Span checkout.reserve-stock là con của checkout.submit vì outerScope đang mở tại thời điểm inner span được tạo.

Nếu cần tạo root span độc lập, có thể dùng setNoParent() hoặc đặt parent là Context.root() trên SpanBuilder. Điều này phải là quyết định có chủ đích, vì bỏ parent có thể làm mất quan hệ trace mà người vận hành mong đợi.

~~~java
Span independent = tracer.spanBuilder("scheduled.reconcile")
    .setNoParent()
    .startSpan();

try (Scope scope = independent.makeCurrent()) {
    reconciliationService.run();
} finally {
    independent.end();
}
~~~

Scope vẫn hoạt động theo cùng nguyên tắc: khi đóng, nó khôi phục Context trước đó dù span mới không có parent.

## 9. Kiểm thử cơ chế khôi phục Context

Có thể kiểm tra Scope bằng unit test mà không cần backend telemetry thật. Test tạo Context hoặc span, mở Scope, xác minh giá trị current, rồi xác minh Context cũ được phục hồi sau khi đóng.

~~~java
import io.opentelemetry.context.ContextKey;

ContextKey<String> testKey = ContextKey.named("test-key");
Context before = Context.current();
Context marker = before.with(testKey, "inside");

try (Scope scope = marker.makeCurrent()) {
    assertThat(Context.current().get(testKey)).isEqualTo("inside");
}

assertThat(Context.current()).isSameAs(before);
~~~

Nếu test dùng OpenTelemetry SDK in-memory, có thể tạo span và kiểm tra Span.current() trong từng vùng Scope. Với nested scopes, kiểm tra cả ba trạng thái: Context ban đầu, Context cha, Context con, rồi xác nhận lần lượt khôi phục con về cha và cha về ban đầu.

Một test cần bao gồm đường exception:

~~~java
Context before = Context.current();

assertThatThrownBy(() -> {
    try (Scope scope = contextToActivate.makeCurrent()) {
        throw new IllegalStateException("test failure");
    }
}).isInstanceOf(IllegalStateException.class);

assertThat(Context.current()).isSameAs(before);
~~~

Test này xác nhận try-with-resources đóng Scope ngay cả khi exception thoát khỏi khối. Trong test thực tế, dùng key/value và Context phù hợp với API đang dùng; ví dụ minh họa hành vi phục hồi.

## 10. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span con có parent sai | Context của thao tác trước vẫn current | Đóng Scope trong finally/try-with-resources và kiểm tra nested scopes |
| Log có Trace ID của request trước | Scope không được đóng trên worker thread | Dùng Context.wrap() và bảo đảm task kết thúc trong wrapper |
| Span.current() không có span | Context chưa được kích hoạt hoặc span không hợp lệ | Gọi makeCurrent() trong đúng đoạn thực thi |
| Context bị mất qua Executor | Chỉ dựa vào thread-local của caller | Chụp Context và bọc Runnable/Callable |
| Context bị mất trong @Async | TaskExecutor không có propagation integration | Cấu hình TaskDecorator hoặc dùng integration tương thích |
| Scope đóng sai thứ tự | Scope bên ngoài đóng trước Scope bên trong | Dùng try-with-resources lồng nhau |
| Scope bị đóng ở thread khác | Chuyển Scope giữa các thread | Chuyển Context, mở Scope mới trong thread nhận |
| Span kết thúc nhưng vẫn là current | Scope chưa đóng hoặc code quản lý hai vòng đời riêng | Đóng Scope rồi kết thúc span theo cấu trúc rõ ràng |
| Context rò rỉ sau exception | Có nhánh lỗi bỏ qua close() | Dùng try-with-resources |

Các nguyên tắc cần giữ:

- Context là dữ liệu bất biến có thể truyền giữa các thành phần.
- Scope là khoảng kích hoạt Context và phải được đóng.
- Scope lồng nhau phải đóng theo thứ tự ngược với thứ tự mở.
- Try-with-resources là cách mặc định để bảo đảm khôi phục Context.
- Không truyền Scope sang thread khác.
- Thread pool cần context propagation tường minh hoặc integration tương đương.
- Đóng Scope và kết thúc Span là hai thao tác khác nhau.
- Không để việc quan sát làm thay đổi kết quả nghiệp vụ.

## 11. Quy trình sử dụng Scope trong một service Spring Boot

Khi thêm manual instrumentation vào service, có thể áp dụng trình tự sau:

1. Lấy Tracer từ OpenTelemetry được inject vào service.
2. Tạo span cho đơn vị công việc cần quan sát.
3. Gọi makeCurrent() và giữ Scope trong try-with-resources.
4. Thực hiện các lời gọi service/repository bên trong Scope.
5. Ghi exception và status khi thao tác thất bại.
6. Để try-with-resources đóng Scope và khôi phục Context trước đó.
7. Kết thúc span trong finally.
8. Nếu chuyển task sang executor hoặc @Async, chụp và truyền Context tại thời điểm submit.
9. Kiểm thử nested scopes, exception path và context propagation trên thread pool.

Scope là cơ chế giúp OpenTelemetry Java kích hoạt Context tạm thời và khôi phục chính xác ngữ cảnh trước đó. Khi quản lý Scope đúng vòng đời, span cha-con được tạo đúng, log correlation giữ đúng Trace ID và thread pool không mang context của request cũ sang task mới. Đây là nền tảng để traces, metrics và logs trong ứng dụng Java/Spring Boot duy trì ngữ cảnh nhất quán trong cùng tiến trình.
