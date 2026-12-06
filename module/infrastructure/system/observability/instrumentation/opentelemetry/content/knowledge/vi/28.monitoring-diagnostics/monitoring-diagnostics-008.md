# Scope sai, trace bị tách và thiếu ngữ cảnh bất đồng bộ

Trong ứng dụng Java/Spring Boot, trace có thể bị tách hoặc thiếu span khi Context hiện hành không được giữ đúng qua ranh giới xử lý. Lỗi thường xuất hiện khi mở/đóng \`Scope\` sai cách, chuyển công việc sang thread pool, dùng \`CompletableFuture\`, \`@Async\`, Reactor hoặc tự tạo thread mà không truyền Context. Ở ranh giới HTTP hoặc messaging, trace cũng có thể bị tách nếu trace context không được inject/extract đúng.

Cần phân biệt hai khái niệm cùng có từ “scope”:

- **Context Scope** là phạm vi trong đó một OpenTelemetry Context được đặt làm current trên luồng thực thi. Nó quyết định \`Span.current()\` và Context mà instrumentation lồng bên trong nhìn thấy.
- **Instrumentation Scope** nhận diện thư viện hoặc thành phần đã tạo telemetry, thường gồm tên, phiên bản và schema URL. Nó giúp phân loại nguồn instrumentation, không quyết định quan hệ parent-child của span.

Bài này tập trung chẩn đoán Context Scope và context propagation, đồng thời làm rõ Instrumentation Scope để tránh nhầm hai khái niệm.

## 1. Nhận biết một trace bị tách

Một trace hoàn chỉnh thường có một Trace ID chung và các span nối với nhau bằng parent Span ID. Khi Context bị mất, các triệu chứng thường gặp:

- Một service con tạo Trace ID mới thay vì tiếp tục trace từ service gọi.
- Một span nội bộ trở thành root span dù nó được tạo trong lúc request đang xử lý.
- Log trong cùng request không có Trace ID/Span ID hoặc mang ID của request khác.
- Span trong callback bất đồng bộ không có parent mong đợi.
- Trace có span đầu và cuối nhưng thiếu các thao tác nằm trong thread pool.
- Một số spans có cùng Trace ID nhưng quan hệ parent-child không đúng.
- Trace có đầy đủ spans trong ứng dụng nhưng backend thiếu một phần do sampling hoặc export failure.

Cần phân biệt trace bị tách với trace bị thiếu dữ liệu. Nếu Trace ID thay đổi tại ranh giới service, nghi ngờ propagation. Nếu Trace ID vẫn giống nhưng thiếu span, kiểm tra Context Scope, sampling, instrumentation và exporter.

## 2. Context, Span và Scope liên hệ với nhau thế nào?

OpenTelemetry Context là nơi lưu các giá trị cần truyền xuyên các thao tác, trong đó có span hiện hành. Khi gọi \`span.makeCurrent()\`, span được gắn vào Context và Context đó trở thành current trong phạm vi Scope.

Trình tự thường dùng:

1. Lấy Context hiện hành.
2. Tạo span con từ Context đó.
3. Đặt span mới làm current bằng \`makeCurrent()\`.
4. Thực hiện thao tác và các lời gọi lồng nhau.
5. Đóng Scope để khôi phục Context trước đó.
6. Kết thúc span bằng \`end()\`.

~~~mermaid
flowchart TD
    A[Current Context: parent span] --> B[Start child span]
    B --> C[span.makeCurrent]
    C --> D[Child Context becomes current]
    D --> E[Nested instrumentation reads Span.current]
    E --> F[Close Scope]
    F --> G[Restore previous Context]
    G --> H[End child span]
~~~

Scope quản lý việc đặt Context làm current; nó không thay thế vòng đời của span. Đóng Scope không tự kết thúc span, và gọi \`span.end()\` không thay thế việc khôi phục Context.

## 3. Mở Scope nhưng không đóng gây lỗi gì?

Nếu một Scope không được đóng, Context có thể còn tồn tại trên thread lâu hơn dự kiến. Các thao tác tiếp theo chạy trên cùng thread có thể nhìn thấy span cũ và trở thành con của request trước.

Trong thread pool, điều này đặc biệt nguy hiểm vì thread được tái sử dụng cho nhiều request. Một span bị rò rỉ có thể khiến log hoặc span của request B mang Trace ID của request A.

Cách an toàn là luôn dùng try-with-resources:

~~~java
Span span = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
    callInventory();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Khi rời khỏi khối try, Scope được đóng tự động; finally kết thúc span. Điều này bảo đảm Context trước đó được khôi phục ngay cả khi thao tác ném exception.

Không giữ Scope mở xuyên qua thời gian chờ bất đồng bộ hoặc trả callback cho thread khác. Scope thuộc phạm vi thực thi hiện tại; hãy capture Context rồi mở Scope riêng trong tác vụ được dispatch.

## 4. Bắt đầu span nhưng quên makeCurrent

Một lỗi khác là tạo span nhưng không đặt nó làm current:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
callPaymentProvider();
span.end();
~~~

Span được tạo và có thể được export, nhưng các instrumentation lồng trong \`callPaymentProvider()\` không nhất thiết xem span này là parent vì Context hiện hành chưa được cập nhật.

Sửa bằng cách đặt span làm current trong phạm vi thao tác:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();

try (Scope scope = span.makeCurrent()) {
    callPaymentProvider();
} finally {
    span.end();
}
~~~

Khi dùng Java Agent, nhiều framework span đã được tạo và đặt current tự động. Không cần bọc lại mọi method bằng custom span nếu auto-instrumentation đã tạo đúng ranh giới. Chỉ thêm span thủ công khi cần một operation nghiệp vụ có ý nghĩa.

## 5. Không dùng Context.root() để tạo span con

Một span thường được tạo từ Context hiện hành. Nếu code chủ động dùng root Context hoặc gọi \`setNoParent()\`, span mới sẽ không kế thừa parent.

Ví dụ tạo root có chủ đích:

~~~java
Span root = tracer.spanBuilder("scheduled.reconciliation")
    .setNoParent()
    .startSpan();
~~~

Điều này có thể hợp lý cho một tác vụ độc lập không thuộc request nào. Nhưng nếu code chạy bên trong request và mong muốn span con, \`setNoParent()\` sẽ cố ý tách trace.

Khi điều tra trace bị tách, tìm các chỗ dùng \`setNoParent()\`, \`Context.root()\` hoặc API tạo span từ Context tự chọn. Chỉ dùng chúng khi quan hệ độc lập là chủ đích và được biểu diễn phù hợp, ví dụ bằng Span Link.

## 6. Vì sao thread pool làm mất Context?

Context mặc định trong Java thường được lưu theo cơ chế gắn với thread. Khi code chạy trên thread hiện tại, \`Span.current()\` đọc được span đang active. Nhưng \`ExecutorService\` có thể chạy task trên một worker thread khác, nơi Context của thread gửi task không tự xuất hiện.

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant P as Thread pool
    participant W as Worker thread
    R->>R: Current span = order.handle
    R->>P: submit(task)
    P->>W: execute(task)
    W->>W: Context may be empty
    W->>W: New span becomes a root
~~~

Đừng giả định thread pool tự truyền ThreadLocal hoặc OpenTelemetry Context. Thread pool tái sử dụng thread và không kế thừa Context của từng lần submit theo cách ứng dụng mong muốn.

Cần capture Context tại thời điểm dispatch và khôi phục nó khi task chạy. Không dùng một biến static hoặc ThreadLocal tự quản lý để lưu Trace ID rồi gán lại thủ công; cách đó dễ sai khi có nested task, cancellation hoặc thread reuse.

## 7. Truyền Context qua Executor

OpenTelemetry Java Context API cung cấp wrapper cho Executor. Ví dụ:

~~~java
Executor contextAwareExecutor =
    Context.taskWrapping(applicationExecutor);

CompletableFuture.supplyAsync(
    () -> inventoryService.lookup(sku),
    contextAwareExecutor
);
~~~

Wrapper capture Context hiện hành khi task được submit và đặt Context đó làm current trong lúc task thực thi. Sau khi task kết thúc, Context của worker thread được khôi phục.

Có thể wrap một Runnable cụ thể:

~~~java
Context parentContext = Context.current();

applicationExecutor.execute(
    parentContext.wrap(() -> {
        Span span = tracer.spanBuilder("inventory.lookup").startSpan();
        try (Scope scope = span.makeCurrent()) {
            inventoryService.lookup(sku);
        } finally {
            span.end();
        }
    })
);
~~~

Capture Context trước khi rời request thread. Nếu lấy \`Context.current()\` bên trong worker sau khi task đã chuyển thread, Context cần truyền có thể đã mất.

## 8. CompletableFuture và các callback chain

Với \`CompletableFuture\`, callback có thể chạy trên thread gọi, thread hoàn tất future hoặc common ForkJoinPool tùy method và executor. Không dựa vào việc callback luôn chạy cùng thread với request.

Ví dụ dùng executor đã wrap:

~~~java
Executor contextAwareExecutor =
    Context.taskWrapping(applicationExecutor);

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        () -> orderService.load(orderId),
        contextAwareExecutor
    );

CompletableFuture<Payment> paymentFuture =
    orderFuture.thenApplyAsync(
        order -> paymentService.authorize(order),
        contextAwareExecutor
    );
~~~

Cần bảo đảm từng bước async chạy bằng executor có propagation. Nếu một callback dùng \`thenApplyAsync(...)\` không truyền executor, nó có thể chạy trên common pool và mất Context nếu runtime instrumentation không tự hỗ trợ.

Các method không có hậu tố Async thường chạy trên thread hoàn tất stage trước hoặc thread đăng ký callback. Dù vậy, không nên dựa vào chi tiết scheduling để làm cơ chế propagation; hãy dùng wrapper hoặc instrumentation đã được xác nhận.

## 9. Spring @Async và TaskDecorator

Spring \`@Async\` thường dispatch method sang TaskExecutor. Nếu executor không truyền OpenTelemetry Context, span trong method async có thể trở thành root hoặc log không có Trace ID.

Có thể cấu hình TaskDecorator để capture Context tại lúc task được submit:

~~~java
@Bean
TaskDecorator openTelemetryContextDecorator() {
    return task -> Context.current().wrap(task);
}
~~~

Gắn decorator vào executor được dùng bởi \`@Async\`:

~~~java
@Bean
ThreadPoolTaskExecutor applicationTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(500);
    executor.setTaskDecorator(openTelemetryContextDecorator());
    executor.setThreadNamePrefix("app-async-");
    executor.initialize();
    return executor;
}
~~~

Ví dụ minh họa; cần bảo đảm bean executor này thật sự được Spring chọn cho \`@Async\`. Nếu Java Agent hoặc framework integration đã instrument executor để propagate Context, không thêm decorator thứ hai nếu không cần. Chọn một cơ chế rõ ràng và kiểm thử nested async tasks.

## 10. Reactor và Spring WebFlux

Reactor có thể chuyển execution giữa nhiều scheduler và thread. Reactive chain không tương đương một luồng đồng bộ duy nhất; Context không nên được quản lý bằng cách giả định một ThreadLocal cố định.

Khi dùng Spring WebFlux:

- Kiểm tra Java Agent có instrumentation tương thích với Reactor/Spring WebFlux hay không.
- Dùng phiên bản instrumentation và Reactor đã được kiểm thử cùng nhau.
- Giữ nguyên reactive chain thay vì tự gọi \`subscribe()\` bên trong service để tạo một luồng rời.
- Tránh chuyển sang executor tự tạo mà không có Context propagation.
- Nếu tự instrument, dùng cơ chế bridge Context phù hợp với Reactor và OpenTelemetry phiên bản đang chạy.
- Kiểm tra Context ở cả operator trước và sau \`publishOn\`/\`subscribeOn\`.

Trong reactive pipeline, Reactor Context và OpenTelemetry Context là hai khái niệm khác nhau. Một integration có thể bridge chúng, nhưng không nên giả định dữ liệu trong Reactor Context tự động xuất hiện trong \`Context.current()\` nếu không có instrumentation hoặc bridge.

## 11. Không dùng subscribe() lồng nhau để tách luồng xử lý

Một anti-pattern trong WebFlux là gọi \`subscribe()\` bên trong một service method rồi trả về ngay. Tác vụ mới có thể chạy ngoài lifecycle của request, không còn cancellation/backpressure và có thể mất trace context.

Thay vì:

~~~java
public Mono<Order> createOrder(Command command) {
    paymentService.authorize(command).subscribe();
    return orderRepository.save(toOrder(command));
}
~~~

Hãy compose reactive publisher:

~~~java
public Mono<Order> createOrder(Command command) {
    return paymentService.authorize(command)
        .then(orderRepository.save(toOrder(command)));
}
~~~

Composition giữ luồng xử lý trong cùng reactive chain để instrumentation có thể nối Context và xử lý cancellation/error theo semantics của Reactor.

Nếu thật sự cần fire-and-forget, hãy tạo một background task có lifecycle, Context propagation và error handling rõ ràng thay vì gọi \`subscribe()\` tùy tiện.

## 12. HTTP client/server: trace bị tách qua ranh giới service

Ngay cả khi Context trong JVM đúng, trace vẫn có thể bị tách khi gọi service khác nếu trace context không được truyền qua HTTP.

Với W3C Trace Context, request thường mang header:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
~~~

HTTP client instrumentation inject trace context vào outbound request. HTTP server instrumentation extract context và tạo server span làm con của client span.

Nếu service B tạo Trace ID mới, kiểm tra:

- Client instrumentation có được bật không?
- Server instrumentation có extract header không?
- Proxy/API gateway có xóa hoặc thay header \`traceparent\` không?
- Các service có dùng propagator tương thích không?
- Request có đi qua một client library không được instrument không?
- Có custom interceptor ghi đè trace headers không?

Không tự tạo Trace ID mới cho mỗi outbound call nếu mục tiêu là tiếp tục trace hiện tại.

## 13. Propagator không khớp giữa các service

Một service có thể inject W3C Trace Context trong khi service khác chỉ extract B3 hoặc một định dạng riêng. Khi không có định dạng chung, parent context có thể không được nhận.

Java Agent cho phép cấu hình propagators qua property tương ứng, ví dụ:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Đảm bảo tất cả service và gateway ở giữa hỗ trợ định dạng được chọn. Nếu hệ thống cần tương thích B3, cấu hình propagator tương ứng theo tài liệu Java Agent/SDK và kiểm tra cả chiều inject lẫn extract.

Không bật nhiều propagator chỉ để “phòng hờ” nếu chưa xác định thứ tự ưu tiên và hành vi khi nhiều header cùng tồn tại. Một hệ thống nên có quy ước propagation rõ ràng.

## 14. Baggage không thay thế Span Context

Baggage mang metadata key-value qua các ranh giới service. Nó không thay Trace ID, Span ID hoặc parent-child relationship.

Ví dụ:

- Trace Context nối span trong một trace.
- Baggage có thể mang một key như \`tenant.tier=gold\` nếu policy cho phép.
- Span attributes ghi dữ liệu mô tả thao tác hiện tại.

Không dùng baggage để tự xây correlation ID hoặc lưu dữ liệu nhạy cảm. Baggage có thể được propagate rộng qua các service và có thể bị ghi vào telemetry tùy instrumentation.

Nếu Trace ID bị tách, kiểm tra trace context propagation; việc baggage có mặt không chứng minh parent span đã được nối.

## 15. Async messaging và queue consumer

Với messaging, producer có thể inject trace context vào message headers. Consumer extract context và tạo span xử lý liên quan.

Luồng cơ bản:

~~~mermaid
sequenceDiagram
    participant P as order-service
    participant Q as Message broker
    participant C as inventory-worker
    P->>P: PRODUCER span
    P->>Q: Publish + trace context
    Q->>C: Deliver message
    C->>C: Extract context
    C->>C: CONSUMER span
~~~

Nếu broker hoặc custom serializer không giữ trace headers, consumer có thể tạo trace mới. Kiểm tra instrumentation producer/consumer, header mapping, message batching và context extraction.

Với một consumer xử lý batch gồm nhiều message thuộc nhiều trace, không thể chọn một parent duy nhất cho tất cả nguồn. Span xử lý batch có thể dùng Span Links tới các SpanContext nguồn theo semantics phù hợp.

## 16. Span Links cho tác vụ độc lập hoặc fan-in

Không phải mọi quan hệ bất đồng bộ đều nên là parent-child. Nếu một job được lên lịch độc lập nhưng có liên quan đến request trước, hoặc một batch gộp nhiều message, Span Link có thể biểu diễn quan hệ mà không ép chúng vào cùng một cây.

Ví dụ khái niệm:

~~~java
Span processingSpan = tracer.spanBuilder("batch.process")
    .addLink(messageSpanContext)
    .startSpan();

try (Scope scope = processingSpan.makeCurrent()) {
    processBatch();
} finally {
    processingSpan.end();
}
~~~

Span Link không tự khôi phục Context và không thay thế propagation. Nó chỉ mô tả quan hệ giữa span mới và một SpanContext khác. Backend cần hỗ trợ hiển thị links để người điều tra nhìn thấy mối liên hệ.

Nếu tác vụ thực sự là phần tiếp nối trực tiếp của một request và chỉ có một parent hợp lý, tiếp tục Context bằng parent-child thường phù hợp hơn.

## 17. Phân biệt Context Scope với Instrumentation Scope

Instrumentation Scope mô tả nguồn instrumentation đã tạo telemetry, thường gồm tên và version. Ví dụ:

~~~java
Tracer tracer = openTelemetry.getTracer(
    "com.example.orders",
    "1.4.0"
);
~~~

Scope này giúp backend phân biệt spans do thư viện hoặc module nào tạo. Nó không lưu parent span hiện hành và không quyết định Trace ID.

| Khái niệm | Trả lời câu hỏi | Ảnh hưởng |
| --- | --- | --- |
| Context Scope | Context/span nào đang current trên thread hoặc execution context? | Parent-child, log correlation |
| Instrumentation Scope | Thư viện/module nào tạo telemetry? | Attribution, grouping và schema metadata |
| Resource | Service/instance nào phát telemetry? | Service identity và grouping |
| Trace ID | Các spans thuộc cùng trace nào? | Liên kết một request/workflow |
| Span ID | Span cụ thể nào? | Parent-child và log correlation |

Nếu spans có Instrumentation Scope khác nhau nhưng cùng Trace ID và parent relationship hợp lệ, trace vẫn có thể đúng. Nếu Instrumentation Scope giống nhau nhưng Context bị mất, trace vẫn có thể bị tách.

## 18. Sampling có thể làm trace trông như bị tách

Nếu một trace có Trace ID giống nhau nhưng một số span không xuất hiện, có thể do sampling hoặc export failure thay vì Context propagation.

Kiểm tra:

- Parent-based sampler có giữ quyết định của parent không?
- Child span có bị tạo trong Context chứa parent sampled flag không?
- Java Agent và SDK có cấu hình sampler khác nhau giữa service không?
- Collector tail sampling có loại một phần trace hoặc giữ không đủ spans không?
- Exporter có send failure hoặc queue drop không?

Với W3C Trace Context, sampled flag được truyền trong traceparent. Service downstream thường cần tôn trọng quyết định sampling theo policy đã chọn. Không sửa propagation để chữa một vấn đề thực chất do sampling hoặc export.

## 19. Chẩn đoán theo Trace ID, Parent Span ID và Span Kind

Khi mở một trace bị tách, kiểm tra từng span:

| Dấu hiệu | Diễn giải có thể | Hướng kiểm tra |
| --- | --- | --- |
| Trace ID đổi tại service boundary | Remote context không được extract hoặc không được inject | Header traceparent, propagator, proxy |
| Trace ID giống nhưng parent ID rỗng | Span là root hoặc được tạo không có parent | setNoParent, Context.current, scope lifecycle |
| Parent ID trỏ tới span không tồn tại | Parent bị sampling/drop/export failure hoặc trace không đầy đủ | Sampling, exporter, Collector |
| Span async có service Resource đúng nhưng trace mới | Resource không liên quan tới parent context | Executor/TaskDecorator/Reactor propagation |
| Log có Trace ID khác span đang xử lý | Scope rò rỉ hoặc log chạy trên thread không có Context đúng | Scope close, async context capture |
| CLIENT có nhưng SERVER không có | Request không tới server, server instrumentation thiếu hoặc server export lỗi | Network, agent, inbound instrumentation |
| SERVER có nhưng CLIENT không có | Client instrumentation/export lỗi hoặc client span bị drop | Outbound client config và sampling |

Span Kind giúp xác định vai trò của span: SERVER, CLIENT, PRODUCER, CONSUMER hoặc INTERNAL. Dùng nó để hiểu luồng thay vì chỉ dựa vào span name.

## 20. Checklist điều tra Context bị mất

- [ ] Xác nhận Trace ID trước và sau ranh giới async/service.
- [ ] Kiểm tra parent Span ID của span nghi ngờ bị tách.
- [ ] Xác nhận span được tạo từ Context hiện hành.
- [ ] Kiểm tra mọi \`makeCurrent()\` có Scope được đóng.
- [ ] Dùng try-with-resources cho Scope.
- [ ] Không giữ Scope mở xuyên qua thread hop hoặc async wait.
- [ ] Không dùng \`setNoParent()\` hoặc \`Context.root()\` ngoài chủ đích.
- [ ] Wrap Executor/ExecutorService hoặc dùng instrumentation hỗ trợ propagation.
- [ ] Kiểm tra từng callback trong CompletableFuture chain.
- [ ] Xác nhận @Async dùng đúng TaskExecutor và TaskDecorator nếu cần.
- [ ] Kiểm tra Reactor Context bridge và các scheduler transitions.
- [ ] Tránh subscribe() lồng nhau tạo tác vụ rời reactive chain.
- [ ] Xác nhận HTTP client inject và server extract traceparent.
- [ ] Kiểm tra propagator tương thích giữa các service và gateway.
- [ ] Kiểm tra message headers và consumer extraction.
- [ ] Dùng Span Links cho fan-in/batch khi parent-child không phù hợp.
- [ ] Phân biệt Context Scope với Instrumentation Scope.
- [ ] Kiểm tra sampling, exporter queue và Collector send failures.
- [ ] Xác nhận log TraceId/SpanId khớp span hiện hành.

## 21. Kịch bản kiểm thử propagation

Tạo một endpoint Spring Boot thực hiện ba bước: xử lý đồng bộ, dispatch một task qua Executor và gọi một service HTTP khác.

Kịch bản:

1. Gửi request vào \`order-service\`.
2. Xác nhận server span có Trace ID T.
3. Tạo span nội bộ \`order.validate\`; xác nhận parent-child đúng.
4. Dispatch \`inventory.lookup\` qua context-aware executor; xác nhận Trace ID vẫn là T.
5. Gọi \`payment-service\`; xác nhận request có traceparent.
6. Kiểm tra server span tại payment có Trace ID T và parent là client span của order.
7. Phát log trong mỗi span; xác nhận TraceId/SpanId đúng.
8. Thử bỏ wrapper executor để xác nhận test phát hiện trace bị tách.
9. Thử bỏ traceparent ở gateway để xác nhận test phát hiện remote root.
10. Kiểm tra không có Scope rò rỉ sang request tiếp theo trên cùng thread.

Test nên chạy với nhiều request song song để phát hiện lỗi thread reuse. Một test đơn luồng có thể không bộc lộ Context leakage hoặc race condition.

## 22. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Span con trở thành root | Context không current hoặc dùng setNoParent | makeCurrent và kiểm tra parent Context |
| Request tiếp theo mang Trace ID cũ | Scope không được đóng | try-with-resources và kiểm tra exception path |
| CompletableFuture tạo trace mới | Callback chạy trên executor không propagate Context | Dùng Context.taskWrapping hoặc agent instrumentation |
| @Async mất Trace ID | TaskExecutor không có Context propagation | Cấu hình TaskDecorator hoặc instrumentation |
| WebFlux mất context sau publishOn | Reactor/OTel Context bridge thiếu hoặc version không tương thích | Kiểm tra Reactor instrumentation và context bridge |
| Service downstream tạo Trace ID mới | traceparent không được inject/extract | Kiểm tra HTTP instrumentation, proxy và propagator |
| Messaging consumer không nối producer | Trace headers bị mất hoặc không extract | Kiểm tra producer/consumer instrumentation |
| Trace có cùng ID nhưng thiếu span | Sampling, queue drop hoặc exporter failure | Kiểm tra sampler và exporter/Collector counters |
| Log gắn nhầm span | Context rò rỉ hoặc log async không capture Context | Kiểm tra scope và logging integration |
| Span Link bị hiểu là parent | Nhầm links với parent-child | Kiểm tra trace model và backend visualization |

## 23. Checklist production

- [ ] Dùng một cơ chế Context propagation rõ ràng cho mỗi loại executor.
- [ ] Kiểm tra auto-instrumentation trước khi thêm wrapper thủ công.
- [ ] Không tạo nhiều root span cho cùng một request ngoài chủ đích.
- [ ] Đóng Scope trong mọi nhánh thành công và lỗi.
- [ ] Bảo đảm Context được capture tại thời điểm submit task.
- [ ] Cấu hình đúng executor được dùng bởi Spring @Async.
- [ ] Xác nhận Reactor integration cho WebFlux.
- [ ] Bật propagator tương thích giữa HTTP/messaging services.
- [ ] Không tin ThreadLocal tự truyền qua thread pool.
- [ ] Không dùng baggage thay Trace Context.
- [ ] Dùng Span Links cho fan-in hoặc quan hệ async độc lập phù hợp.
- [ ] Phân biệt Instrumentation Scope, Context Scope và Resource.
- [ ] Theo dõi sampling/export failure để không nhầm với propagation.
- [ ] Kiểm thử nhiều request song song và thread reuse.
- [ ] Xác nhận logs giữ đúng TraceId/SpanId.

Trace bị tách và thiếu ngữ cảnh bất đồng bộ thường xuất phát từ việc Context không đi theo tác vụ qua thread hoặc ranh giới service. Context Scope phải được mở và đóng đúng phạm vi; executor, CompletableFuture, Spring @Async và Reactor cần cơ chế propagation tương thích; HTTP/messaging phải inject và extract trace context. Khi phân biệt đúng Context Scope với Instrumentation Scope, kiểm tra Trace ID/Parent Span ID và loại trừ sampling/export failures, có thể tìm đúng tầng làm đứt quan hệ mà không tạo thêm span root hoặc correlation giả.

## Tài liệu tham khảo

- [OpenTelemetry Context specification](https://opentelemetry.io/docs/specs/otel/context/)
- [OpenTelemetry Java Context API](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/Context.html)
- [OpenTelemetry Java instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [OpenTelemetry trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
