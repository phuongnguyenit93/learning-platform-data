# CompletableFuture và các giai đoạn hoàn tất bất đồng bộ

Trong ứng dụng Java/Spring Boot, một request thường được xử lý qua nhiều giai đoạn bất đồng bộ: đọc dữ liệu, gọi dịch vụ khác, biến đổi kết quả, lưu dữ liệu và hoàn tất response. `CompletableFuture` cho phép biểu diễn các giai đoạn này thành một pipeline. Tuy nhiên, mỗi giai đoạn có thể chạy trên thread khác nhau, và callback có thể được thực thi bởi thread hoàn tất future trước đó hoặc một executor được chỉ định.

OpenTelemetry giữ Context hiện tại theo execution flow. Nếu chỉ dựa vào thread-local, trace context có thể bị mất khi pipeline chuyển thread. Để các span trong những giai đoạn `CompletableFuture` vẫn có quan hệ parent-child đúng, cần chụp Context tại thời điểm thích hợp và kích hoạt Context đó trong từng callback. Đồng thời, span cha phải có vòng đời phù hợp với thời gian thực tế của công việc bất đồng bộ.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, tập trung vào các giai đoạn hoàn tất của `CompletableFuture`, cách chọn executor, cách truyền OpenTelemetry Context qua callback và cách xử lý lỗi, cancellation, fan-in cùng tác vụ nền.

## 1. CompletableFuture biểu diễn pipeline bất đồng bộ

`CompletableFuture<T>` vừa đại diện cho một kết quả sẽ có trong tương lai, vừa cho phép đăng ký các hành động phụ thuộc vào kết quả đó. Mỗi phương thức stage tạo ra một future mới đại diện cho giai đoạn tiếp theo.

Các nhóm phương thức thường dùng:

| Nhóm | Phương thức tiêu biểu | Vai trò |
|---|---|---|
| Bắt đầu | `supplyAsync`, `runAsync` | Chạy tác vụ bất đồng bộ để tạo kết quả hoặc chỉ thực hiện hành động |
| Biến đổi | `thenApply`, `thenApplyAsync` | Chuyển kết quả hiện tại thành kết quả khác |
| Nối future | `thenCompose`, `thenComposeAsync` | Gọi tác vụ trả về một future khác và làm phẳng kết quả |
| Kết hợp | `thenCombine`, `thenCombineAsync` | Kết hợp kết quả từ hai future |
| Quan sát hoàn tất | `whenComplete`, `whenCompleteAsync` | Thực hiện side effect khi thành công hoặc thất bại |
| Xử lý kết quả/lỗi | `handle`, `handleAsync`, `exceptionally` | Biến đổi kết quả hoặc phục hồi từ lỗi |

Một pipeline đơn giản:

~~~mermaid
flowchart LR
    A["supplyAsync<br/>Load order"] --> B["thenApplyAsync<br/>Validate"]
    B --> C["thenComposeAsync<br/>Call inventory"]
    C --> D["thenApplyAsync<br/>Calculate"]
    D --> E["whenComplete<br/>Record outcome"]
~~~

Mỗi stage có thể được thực thi ở một thời điểm và thread khác nhau. Future hoàn tất không đồng nghĩa mọi callback đều chạy trên một thread cố định.

## 2. Thread thực thi của các stage

Điểm quan trọng khi instrument `CompletableFuture` là hiểu callback sẽ chạy ở đâu.

### 2.1 Các stage không có hậu tố Async

Các phương thức như `thenApply`, `thenCompose`, `thenAccept` và `whenComplete` không chỉ định executor. Callback có thể được chạy trên thread hoàn tất stage trước đó hoặc thread đăng ký callback nếu future đã hoàn tất. Vì vậy, không được giả định callback luôn chạy trên thread request.

~~~java
CompletableFuture<Order> future = loadOrderAsync();

future.thenApply(order -> {
    // Có thể chạy trên thread hoàn tất loadOrderAsync().
    return order.withValidated(true);
});
~~~

Nếu `loadOrderAsync()` hoàn tất trên worker thread, callback có thể chạy trên worker đó. Nếu future đã hoàn tất trước khi đăng ký callback, callback có thể chạy ngay trên thread đang đăng ký.

### 2.2 Các stage có hậu tố Async

Các phương thức như `thenApplyAsync` và `thenComposeAsync` lên lịch callback thông qua executor. Nếu không truyền executor, chúng thường sử dụng default asynchronous execution facility, thường là `ForkJoinPool.commonPool()`.

~~~java
CompletableFuture<Order> future =
    CompletableFuture.supplyAsync(() -> orderRepository.load(orderId))
        .thenApplyAsync(order -> order.withValidated(true));
~~~

Để kiểm soát tài nguyên và khả năng quan sát, ứng dụng server thường nên truyền executor riêng phù hợp với loại công việc:

~~~java
CompletableFuture<Order> future =
    CompletableFuture.supplyAsync(
        () -> orderRepository.load(orderId),
        ioExecutor
    ).thenApplyAsync(
        order -> order.withValidated(true),
        cpuExecutor
    );
~~~

Tác vụ chờ I/O và tác vụ tính toán CPU có đặc điểm sử dụng thread khác nhau. Tách executor có thể giúp giới hạn số thread và tránh một loại công việc chiếm hết tài nguyên của loại khác. Việc chọn pool size, queue và rejection policy cần dựa trên tải thực tế.

### 2.3 Không đồng nhất thread với trace context

Một trace có thể đi qua nhiều thread. Thread ID không phải định danh trace, và việc callback đổi thread không có nghĩa phải tạo trace mới. Điều cần giữ là OpenTelemetry Context tương ứng với thao tác đang được tiếp tục.

Ngược lại, hai callback chạy cùng một thread cũng không mặc nhiên thuộc cùng trace. Context phải được quản lý theo task và scope, không suy ra từ tên thread.

## 3. Vì sao Context có thể bị mất giữa các stage?

OpenTelemetry Java thường lưu Context hiện tại trong ContextStorage gắn với thread. Khi gọi `Context.current()`, API đọc context đang active trên thread hiện tại. Cơ chế này hoạt động tự nhiên trong lời gọi đồng bộ, nhưng `CompletableFuture` có thể chuyển callback sang thread khác.

Ví dụ:

~~~java
Span span = tracer.spanBuilder("orders.process").startSpan();

try (Scope scope = span.makeCurrent()) {
    return CompletableFuture.supplyAsync(
        () -> orderService.load(orderId),
        ioExecutor
    );
} finally {
    span.end();
}
~~~

Đoạn code này có hai vấn đề:

1. `supplyAsync` có thể chạy trên thread khác và không tự nhận Context của thread gọi.
2. Scope đóng và span kết thúc ngay khi phương thức trả về future, trong khi công việc bất đồng bộ vẫn đang chạy.

Kết quả có thể là span của công việc không có parent như mong đợi, hoặc span cha kết thúc trước khi các thao tác con hoàn tất.

Cách giải quyết gồm hai phần: capture Context trước khi rời execution flow hiện tại, rồi wrap callback để Context được kích hoạt khi callback thực thi; đồng thời quản lý span lifecycle theo completion của pipeline.

## 4. Capture và wrap Context cho từng callback

OpenTelemetry Context cung cấp các phương thức wrap cho callback như `Runnable`, `Supplier`, `Function`, `BiFunction`, `Consumer` và `BiConsumer`. Wrapper kích hoạt Context đã chụp khi callback chạy và khôi phục Context trước đó sau khi callback kết thúc.

### 4.1 Capture Context tại điểm tạo pipeline

Khi request đang có span active, lấy Context hiện tại trước khi đăng ký các stage:

~~~java
Context captured = Context.current();
~~~

Đây là Context cần mang theo trong pipeline. Nếu gọi `Context.current()` bên trong callback sau khi đã chuyển sang worker thread, có thể nhận Context của worker thay vì Context của request nguồn.

### 4.2 Wrap Supplier và Function

Ví dụ với hai stage:

~~~java
Context captured = Context.current();

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        captured.wrap(() -> orderService.load(orderId)),
        ioExecutor
    ).thenApplyAsync(
        captured.wrap(order -> order.withValidated(true)),
        cpuExecutor
    );
~~~

`captured.wrap(...)` tạo callback có khả năng kích hoạt Context đã chụp trong lúc thực thi. Khi callback kết thúc, wrapper khôi phục Context vốn có của thread worker. Điều này quan trọng vì thread pool tái sử dụng thread cho nhiều request.

### 4.3 Wrap callback hoàn tất

Có thể dùng `whenCompleteAsync` để ghi nhận kết quả và lỗi trong cùng Context:

~~~java
CompletableFuture<Order> observed =
    orderFuture.whenCompleteAsync(
        captured.wrap((order, error) -> {
            if (error == null) {
                logger.info("Order processing completed");
            } else {
                logger.error("Order processing failed", error);
            }
        }),
        cpuExecutor
    );
~~~

Nếu logging integration có trace correlation, log trong callback có thể mang Trace ID và Span ID của Context đã chụp. Không cần tự nối ID vào chuỗi log khi integration đã cung cấp trường tương ứng.

### 4.4 Wrap cả stage đồng bộ khi cần Context

Một stage không có hậu tố Async vẫn có thể chạy ở thread hoàn tất future trước đó. Nếu callback cần Context, hãy wrap nó dù stage đó không chỉ định executor:

~~~java
CompletableFuture<Order> validated =
    orderFuture.thenApply(
        captured.wrap(order -> validationService.validate(order))
    );
~~~

Nếu callback được chạy trên thread đã có một Context khác, wrapper tạm thời kích hoạt Context đã chụp và khôi phục Context cũ sau khi callback hoàn tất.

## 5. Chọn giữa thenApply, thenCompose và thenCombine

Chọn đúng stage giúp pipeline rõ ràng và tránh tạo các future lồng nhau.

### 5.1 thenApply: biến đổi một kết quả

Dùng `thenApply` khi hàm nhận kết quả T và trả về một giá trị U:

~~~java
CompletableFuture<OrderSummary> summary =
    orderFuture.thenApply(
        captured.wrap(order -> mapper.toSummary(order))
    );
~~~

Kiểu kết quả là `CompletableFuture<OrderSummary>`.

### 5.2 thenCompose: nối một future tiếp theo

Dùng `thenCompose` khi hàm trả về một `CompletableFuture<U>`. Nó làm phẳng kết quả thay vì tạo `CompletableFuture<CompletableFuture<U>>`.

~~~java
CompletableFuture<InventoryResult> inventoryFuture =
    orderFuture.thenComposeAsync(
        captured.wrap(order ->
            inventoryClient.reserveAsync(order.items())
        ),
        ioExecutor
    );
~~~

Wrapper đảm bảo Context được active khi gọi `reserveAsync`. Nếu client đã được OpenTelemetry instrument, span client có thể kế thừa context hiện tại trong lúc lời gọi được tạo. Callback ở stage tiếp theo vẫn cần được wrap riêng nếu nó cần Context.

Không cho rằng một lần wrap ở hàm `thenCompose` tự động truyền Context vào mọi callback nội bộ của future được trả về. Mỗi ranh giới callback hoặc executor cần có cơ chế propagation tương ứng.

### 5.3 thenCombine: kết hợp hai nhánh

Khi hai tác vụ độc lập cần chạy song song, `thenCombine` kết hợp kết quả của chúng:

~~~java
CompletableFuture<Customer> customerFuture =
    CompletableFuture.supplyAsync(
        captured.wrap(() -> customerService.load(customerId)),
        ioExecutor
    );

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        captured.wrap(() -> orderService.load(orderId)),
        ioExecutor
    );

CompletableFuture<CheckoutView> viewFuture =
    customerFuture.thenCombineAsync(
        orderFuture,
        captured.wrap((customer, order) ->
            checkoutMapper.toView(customer, order)
        ),
        cpuExecutor
    );
~~~

Cả hai nhánh được tạo từ cùng Context chụp và callback kết hợp cũng được wrap. Nếu hai nhánh thực sự thuộc cùng một request, chúng có thể tạo các span con trong cùng trace. Nếu chúng đến từ các workflow độc lập, cần xem xét quan hệ trace và có thể dùng span links thay vì ép một nhánh thành parent của nhánh kia.

## 6. Quản lý vòng đời span cha theo completion

Một lỗi phổ biến là tạo span cha, mở Scope, khởi chạy future rồi kết thúc span ngay khi phương thức trả về. Span cha cần sống đủ lâu để mô tả thao tác mà nó đại diện.

Ví dụ service trả về future và kết thúc span khi pipeline hoàn tất:

~~~java
public CompletableFuture<Order> processAsync(String orderId) {
    Span span = tracer.spanBuilder("orders.process")
        .startSpan();

    Context parentContext;
    try (Scope scope = span.makeCurrent()) {
        parentContext = Context.current();
    }

    CompletableFuture<Order> pipeline =
        CompletableFuture.supplyAsync(
            parentContext.wrap(() -> orderService.load(orderId)),
            ioExecutor
        ).thenApplyAsync(
            parentContext.wrap(order -> validationService.validate(order)),
            cpuExecutor
        );

    return pipeline.whenComplete((order, error) -> {
        if (error != null) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
        }
        span.end();
    });
}
~~~

Trong ví dụ:

1. Span được tạo một lần cho thao tác `orders.process`.
2. Scope chỉ mở trong đoạn cần capture Context.
3. Context được giữ lại sau khi Scope đóng.
4. Mỗi callback dùng wrapper để kích hoạt Context trên thread thực thi.
5. Future trả về chỉ hoàn tất sau callback `whenComplete`, nơi span được kết thúc.

Trong mã production, cần bảo đảm mọi đường đi kết thúc span đúng một lần, kể cả exception và cancellation. Không gọi `span.end()` ngay sau khi tạo pipeline nếu công việc vẫn đang chạy.

### 6.1 Khi request HTTP đã kết thúc trước background job

Có một khác biệt quan trọng giữa asynchronous response và fire-and-forget job.

Nếu future là một phần của response bất đồng bộ mà framework hỗ trợ, instrumentation của HTTP server có thể giữ server span đến khi response thực sự hoàn tất. Không tự kết thúc hoặc kéo dài server span do agent quản lý; hãy để integration của framework quản lý lifecycle và chỉ thêm span nghiệp vụ khi cần.

Nếu request chỉ enqueue một background job rồi trả response ngay, job có thể sống lâu hơn request. Không nên giữ Scope của request mở trên thread request cho đến khi job xong. Có thể tạo một trace mới cho job và thêm link đến SpanContext của request đã enqueue job. Link giữ quan hệ tham chiếu mà không làm job trở thành child của một span đã kết thúc từ lâu.

## 7. Xử lý exception trong các completion stages

Exception trong một stage thường làm future tương ứng hoàn tất ở trạng thái exceptional. Các stage tiếp theo có thể bỏ qua callback thành công cho đến khi có bước xử lý lỗi.

Các phương thức thường dùng:

- `exceptionally`: nhận lỗi và trả về giá trị phục hồi.
- `handle`: nhận cả kết quả và lỗi, rồi tạo kết quả mới.
- `whenComplete`: quan sát kết quả/lỗi mà không chủ đích biến đổi kết quả.
- `whenCompleteAsync`: tương tự nhưng chạy callback qua executor.

Ví dụ phục hồi lỗi:

~~~java
CompletableFuture<Order> recovered =
    pipeline.exceptionally(
        captured.wrap(error -> {
            logger.warn("Using fallback order", error);
            return Order.empty();
        })
    );
~~~

Ví dụ ghi nhận lỗi mà vẫn giữ kết quả của pipeline:

~~~java
CompletableFuture<Order> observed =
    pipeline.whenCompleteAsync(
        captured.wrap((order, error) -> {
            if (error != null) {
                logger.error("Pipeline failed", error);
            }
        }),
        cpuExecutor
    );
~~~

Nếu cần ghi lỗi vào span, hãy bảo đảm callback chạy trong Context có span tương ứng hoặc giữ tham chiếu đến span đúng lifecycle. `CompletionException` có thể bọc exception gốc; khi cần phân loại lỗi, kiểm tra cause thay vì chỉ so sánh lớp exception ngoài cùng.

### 7.1 Đặt span status ở đúng nơi

Không đánh dấu ERROR cho mọi exception đã được phục hồi nếu thao tác nghiệp vụ tổng thể cuối cùng thành công theo chính sách của hệ thống. Có thể ghi nhận lỗi của một stage cụ thể trên span stage đó, còn span cha phản ánh kết quả tổng thể. Phân biệt lỗi kỹ thuật, lỗi nghiệp vụ hợp lệ và fallback thành công.

### 7.2 Cancellation

`CompletableFuture.cancel(...)` làm future được gọi cancel hoàn tất với trạng thái cancellation, nhưng không bảo đảm tác vụ bên dưới hoặc lời gọi I/O thực sự dừng nếu API thực thi không hỗ trợ hủy. Khi future gốc được hủy, completion handler gắn trực tiếp với future đó có thể xử lý cleanup span. Việc hủy một future phụ thuộc không tự động bảo đảm hủy toàn bộ các stage upstream; nếu API của service cho phép caller hủy, cần định nghĩa rõ cách truyền cancellation về pipeline gốc và bảo đảm span được kết thúc đúng một lần. Với tài nguyên bên ngoài, dùng timeout, cancellation token hoặc cơ chế hủy của client phù hợp thay vì chỉ dựa vào trạng thái CompletableFuture.

## 8. Executor và Context.taskWrapping

Có thể wrap từng callback bằng Context đã chụp, hoặc wrap executor để mọi task được submit qua executor đó kích hoạt Context tại thời điểm submit.

~~~java
Executor contextualExecutor =
    Context.taskWrapping(ioExecutor);

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        () -> orderService.load(orderId),
        contextualExecutor
    );
~~~

`Context.taskWrapping(executor)` tạo executor wrapper thực hiện context propagation cho task được gửi qua nó. Cách này hữu ích khi nhiều tác vụ dùng chung executor. Cần xác định rõ Context được capture tại thời điểm task được submit; không giữ một Context cố định của request cũ trong singleton executor.

Hai cách tiếp cận:

| Cách | Ưu điểm | Lưu ý |
|---|---|---|
| Wrap từng callback bằng `captured.wrap(...)` | Rõ Context nào được dùng cho từng stage | Cần wrap mọi callback có phụ thuộc Context |
| Wrap executor bằng `Context.taskWrapping(...)` | Bao phủ các task được submit qua executor | Phải bảo đảm executor wrapper được dùng đúng chỗ |
| Dùng cả hai | Có thể hữu ích trong pipeline phức tạp | Tránh bọc lặp không cần thiết; kiểm tra context thực tế |

Không wrap executor nhiều lần nếu không có chủ đích. Dùng một chiến lược nhất quán trong một pipeline để tránh khó hiểu về thời điểm capture và Context nào đang được kích hoạt.

## 9. Ví dụ pipeline Spring Boot hoàn chỉnh

Một service Spring có thể nhận `Tracer`, `Executor` và các client qua constructor injection. Ví dụ dưới đây minh họa pipeline tải đơn hàng, kiểm tra tồn kho và tạo kết quả checkout:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

@Service
public class CheckoutService {
    private final Tracer tracer;
    private final Executor ioExecutor;
    private final Executor cpuExecutor;
    private final OrderClient orderClient;
    private final InventoryClient inventoryClient;

    public CheckoutService(
        OpenTelemetry openTelemetry,
        @Qualifier("ioExecutor") Executor ioExecutor,
        @Qualifier("cpuExecutor") Executor cpuExecutor,
        OrderClient orderClient,
        InventoryClient inventoryClient
    ) {
        this.tracer = openTelemetry.getTracer("com.example.checkout");
        this.ioExecutor = ioExecutor;
        this.cpuExecutor = cpuExecutor;
        this.orderClient = orderClient;
        this.inventoryClient = inventoryClient;
    }

    public CompletableFuture<CheckoutResult> checkout(String orderId) {
        Span span = tracer.spanBuilder("checkout.process")
            .startSpan();

        CompletableFuture<Order> orderFuture;
        Context captured;
        try (Scope scope = span.makeCurrent()) {
            captured = Context.current();
            orderFuture = orderClient.load(orderId);
        }

        CompletableFuture<CheckoutResult> pipeline =
            orderFuture.thenComposeAsync(
                captured.wrap(order ->
                    inventoryClient.reserve(order.items())
                ),
                ioExecutor
            ).thenApplyAsync(
                captured.wrap(reservation ->
                    CheckoutResult.from(reservation)
                ),
                cpuExecutor
            );

        return pipeline.whenComplete((result, error) -> {
            try {
                if (error != null) {
                    span.recordException(error);
                    span.setStatus(StatusCode.ERROR);
                }
            } finally {
                span.end();
            }
        });
    }
}
~~~

Các client trong ví dụ đại diện cho API bất đồng bộ trả về `CompletableFuture`. Nếu HTTP client đã được instrument, lời gọi outbound có thể tạo client span khi được gọi trong callback đang có Context. Nếu client tự thực hiện propagation, kiểm tra nó dùng đúng OpenTelemetry Context và propagator.

Trong ví dụ, span cha kết thúc khi pipeline hoàn tất. Với endpoint HTTP bất đồng bộ, cần kiểm tra framework integration có quản lý server span riêng hay không; tránh tạo thêm một span cha bao trùm cùng request nếu nó trùng vai trò với span server do agent tạo.

## 10. Fan-in, retry và tác vụ nền tách rời

### 10.1 Fan-in từ nhiều future

Khi nhiều future cùng đóng góp vào một kết quả, `thenCombine` hoặc `allOf` có thể điều phối việc tổng hợp. Các callback cần Context phù hợp. Nếu các nhánh đến từ cùng request, dùng cùng parent context là hợp lý. Nếu mỗi nhánh đại diện cho một trace độc lập, không chọn ngẫu nhiên một nhánh làm parent cho toàn bộ thao tác tổng hợp; hãy tạo span riêng và thêm link đến các source SpanContext nếu cần biểu diễn quan hệ.

### 10.2 Retry

Mỗi lần retry có thể là một lần thử riêng cần quan sát. Có thể tạo span con cho từng attempt dưới span nghiệp vụ tổng thể. Đặt Context đúng cho callback retry và tránh dùng Context của thread scheduler hoặc timer ngoài ý muốn.

~~~java
Context captured = Context.current();

CompletableFuture<Response> attempt =
    CompletableFuture.supplyAsync(
        captured.wrap(() -> remoteClient.call()),
        ioExecutor
    );
~~~

Nếu retry được lên lịch sau một khoảng delay, callback timer cũng cần được wrap hoặc executor scheduler cần được cấu hình context propagation. Không giữ Scope mở trong lúc chờ timer; capture Context rồi mở Scope trong callback khi task thực sự chạy.

### 10.3 Fire-and-forget

Nếu caller không chờ future hoàn tất, cần xác định ai sở hữu vòng đời span. Không để span cha kết thúc trong khi các span con còn tiếp tục nếu chúng được mô hình hóa như cùng một thao tác. Với công việc tách rời, tạo root span cho job và dùng link đến context request ban đầu. Điều này giúp trace thể hiện mối liên hệ mà không giữ parent span sống giả tạo.

## 11. Kiểm thử context propagation trong CompletableFuture

Unit test có thể kiểm tra callback nhìn thấy đúng SpanContext và Context trước đó được khôi phục sau khi callback kết thúc. Dùng executor riêng trong test để chủ động tạo chuyển thread.

~~~java
Span parent = tracer.spanBuilder("test.parent").startSpan();
Context captured;
try (Scope scope = parent.makeCurrent()) {
    captured = Context.current();
}

CompletableFuture<String> result = CompletableFuture.supplyAsync(
    captured.wrap(() -> {
        SpanContext context = Span.current().getSpanContext();
        assertThat(context.isValid()).isTrue();
        assertThat(context.getTraceId())
            .isEqualTo(parent.getSpanContext().getTraceId());
        return "loaded";
    }),
    testExecutor
);

try {
    assertThat(result.join()).isEqualTo("loaded");
} finally {
    parent.end();
}
~~~

Nên kiểm tra thêm:

- Stage không Async có được wrap khi cần Context hay không.
- Stage Async dùng đúng executor.
- Callback exception vẫn khôi phục Context của worker.
- Nested stage giữ đúng parent span.
- Cancellation và timeout vẫn kết thúc span.
- Span cha chỉ kết thúc sau khi pipeline hoàn tất.
- Mỗi request có Context riêng khi nhiều pipeline chạy đồng thời trên cùng pool.

Một bài test concurrency hữu ích chạy hai pipeline song song với hai Context khác nhau trên cùng executor, rồi xác nhận callback của mỗi pipeline nhìn thấy đúng Trace ID. Điều này phát hiện lỗi lưu Context vào static field hoặc giữ Scope qua task boundary.

## 12. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Stage async không có parent span | Context không được capture/wrap | Capture trước pipeline và wrap callback |
| Trace ID của request khác xuất hiện | Context của worker thread bị rò rỉ hoặc dùng chung biến mutable | Dùng Context bất biến riêng cho từng pipeline và đóng Scope |
| Span cha kết thúc quá sớm | Gọi end() ngay sau khi tạo future | Kết thúc span trong completion stage cuối |
| Callback chạy trên thread không dự kiến | Dùng stage không Async hoặc default executor | Chọn stage Async và truyền executor rõ ràng |
| thenCompose tạo future lồng nhau | Dùng thenApply với hàm trả về future | Dùng thenCompose |
| Lỗi bị mất hoặc bị bọc | Không xử lý exceptional completion hoặc bỏ qua cause | Dùng handle/exceptionally/whenComplete phù hợp |
| Retry không có context | Scheduler callback không được wrap | Capture Context và wrap callback retry |
| Fire-and-forget kéo dài request span | Dùng parent-child cho job độc lập | Tạo trace mới và link đến request |
| Span không kết thúc khi cancel | Cleanup không nằm ở completion path | Dùng completion handler và kiểm thử cancellation |
| Log thiếu Trace ID | Logging callback chạy ngoài Context | Wrap callback hoặc cấu hình integration tương thích |

Các nguyên tắc thực hành:

- Capture Context ở thread có ngữ cảnh đúng, trước khi tạo task bất đồng bộ.
- Wrap mọi callback cần truy cập Context, kể cả stage không Async.
- Chỉ định executor rõ ràng cho công việc cần kiểm soát tài nguyên.
- Không giả định CompletableFuture tự truyền ThreadLocal.
- Giữ span cha đến khi thao tác mà span đại diện thực sự hoàn tất.
- Không giữ Scope mở qua thời gian chờ future hoặc trên nhiều thread.
- Xử lý lỗi, cancellation và timeout trong completion path.
- Dùng span links cho công việc nền độc lập có quan hệ tham chiếu với request.
- Kiểm thử nhiều pipeline đồng thời trên cùng thread pool.

## 13. Quy trình thiết kế một pipeline có tracing

Khi instrument một pipeline CompletableFuture trong Java/Spring Boot:

1. Xác định span nào đại diện cho toàn bộ thao tác và span nào đại diện cho từng stage.
2. Xác định request có chờ pipeline hoàn tất hay chỉ enqueue công việc nền.
3. Capture Context khi span cha đang active.
4. Chọn executor cho I/O, CPU và scheduler theo đặc điểm công việc.
5. Wrap từng callback hoặc dùng contextual executor theo một chiến lược nhất quán.
6. Dùng thenApply cho biến đổi đồng bộ, thenCompose cho future tiếp theo và thenCombine cho fan-in.
7. Xử lý exception, fallback, cancellation và timeout.
8. Kết thúc span đúng khi future hoàn tất; bảo đảm end() chỉ được gọi một lần.
9. Kiểm tra Trace ID, parent-child và log correlation trong các callback.
10. Kiểm thử song song nhiều pipeline để phát hiện context leak.

`CompletableFuture` cho phép một request được xử lý qua nhiều stage và nhiều thread. OpenTelemetry Context cần được capture và kích hoạt ở từng callback có liên quan để giữ quan hệ trace chính xác. Khi chọn đúng stage, executor và vòng đời span, ứng dụng Java/Spring Boot có thể theo dõi toàn bộ pipeline bất đồng bộ, phân biệt lỗi ở từng giai đoạn và tránh để context của một request rò rỉ sang request khác.
