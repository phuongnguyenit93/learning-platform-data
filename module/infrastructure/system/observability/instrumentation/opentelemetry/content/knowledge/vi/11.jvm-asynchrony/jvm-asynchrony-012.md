# Phối hợp truyền ngữ cảnh thủ công với cơ chế tự động có sẵn

Trong ứng dụng Java/Spring Boot, context OpenTelemetry cần đi theo công việc khi request chuyển qua executor, `CompletableFuture`, `@Async`, Reactor hoặc message broker. Có thể truyền context bằng code, chẳng hạn `Context.wrap()`, `Context.taskWrapping()` hay Spring `TaskDecorator`. Java Agent và một số instrumentation library cũng có thể tự truyền context qua những executor/framework được hỗ trợ.

Khi một hệ thống đã có cơ chế tự động, việc thêm wrapper thủ công ở mọi nơi có thể tạo nhiều tầng propagation và khiến khó xác định context được capture ở đâu. Ngược lại, chỉ dựa vào cơ chế tự động khi executor tùy chỉnh chưa được hỗ trợ sẽ làm trace bị đứt. Cách phối hợp hiệu quả là xác định từng ranh giới bất đồng bộ, kiểm tra cơ chế hiện có trên đúng phiên bản đang chạy, rồi bổ sung thủ công ở những ranh giới còn thiếu.

## 1. Phân biệt khởi tạo SDK với instrumentation tự động

Một ứng dụng có thể khởi tạo OpenTelemetry SDK bằng Java Agent, Spring Boot starter/autoconfiguration hoặc code tự cấu hình. Việc có SDK không đồng nghĩa mọi lời gọi bất đồng bộ đều đã được instrument và truyền context.

- **SDK/autoconfiguration** tạo các provider, sampler, processor, reader, exporter, Resource và propagator.
- **Instrumentation tự động** quan sát framework/thư viện được hỗ trợ và có thể tạo span, inject/extract context hoặc truyền context qua executor.
- **Propagation thủ công** dùng API OpenTelemetry hoặc extension point của framework để chuyển context qua ranh giới chưa được tự động hỗ trợ.

Java Agent dùng bytecode instrumentation để hỗ trợ nhiều thư viện và executor phổ biến. Phạm vi hỗ trợ phụ thuộc phiên bản agent, phiên bản thư viện, loại executor và cấu hình. Một Spring Boot starter có thể tự cấu hình SDK và một số instrumentation tích hợp; không nên suy ra rằng chỉ cần starter là mọi executor hoặc callback tùy chỉnh đều tự truyền context.

Vì vậy, trước khi thêm code, hãy xác định ứng dụng đang dùng Java Agent, starter, SDK tự cấu hình hay kết hợp các thành phần nào. Sau đó kiểm tra danh sách instrumentation và phiên bản thực tế để biết ranh giới nào đã được xử lý.

## 2. Một ranh giới bất đồng bộ cần một cơ chế truyền context rõ ràng

Context propagation trong cùng JVM có nhiệm vụ capture context ở thread gửi và khôi phục nó trong lúc task chạy trên worker. Cơ chế tự động có thể thực hiện thao tác này khi executor được hỗ trợ. Nếu không, ứng dụng có thể bọc task bằng `Context.wrap()` hoặc dùng wrapper executor.

```mermaid
flowchart TD
    A[Request thread: span hiện tại] --> B{Executor đã được auto-instrument?}
    B -->|Có| C[Instrumentation tự capture và restore Context]
    B -->|Không| D[Code ứng dụng capture Context]
    D --> E[Context.wrap hoặc TaskDecorator]
    C --> F[Worker thread chạy task trong Context]
    E --> F
    F --> G[Span con và logs giữ trace context]
```

Mục tiêu là worker nhìn thấy context đúng tại thời điểm task được gửi. Việc propagation tự nó không tạo span mới; span chỉ xuất hiện nếu instrumentation tự động hoặc code ứng dụng tạo span. Wrapper cũng không gửi context qua mạng: HTTP và messaging cần inject/extract qua carrier.

## 3. Kiểm tra cơ chế tự động trước khi thêm wrapper

Với Java Agent, hãy xác nhận executor hoặc framework cụ thể nằm trong phạm vi instrumentation của phiên bản đang chạy. Các loại phổ biến có thể được hỗ trợ gồm một số implementation của `Executor`, `ExecutorService`, scheduled executor, `CompletableFuture` và framework bất đồng bộ. Không giả định mọi implementation tùy chỉnh, thư viện nội bộ hoặc callback tự viết đều được nhận diện.

Với Spring Boot, cần xác định chính xác executor mà `@Async` đang dùng. Ứng dụng có thể có nhiều bean `TaskExecutor`, executor mặc định của Spring, executor do thư viện tạo và executor khai báo riêng. Cấu hình một bean không có nghĩa mọi tác vụ đều chạy qua bean đó.

Một quy trình kiểm tra ngắn:

1. Ghi nhận agent/starter/SDK và phiên bản đang chạy.
2. Xác định executor thực tế tại từng call site: `ExecutorService`, `ThreadPoolTaskExecutor`, common pool hay executor tùy chỉnh.
3. Tạo request có span cha, submit một task và kiểm tra span trong worker có cùng trace ID, parent span ID đúng không.
4. Lặp lại với `CompletableFuture`, `@Async` và đường code tùy chỉnh nếu ứng dụng sử dụng chúng.
5. Kiểm tra cả baggage và log correlation nếu các thành phần đó phụ thuộc context.

Nếu kiểm tra cho thấy cơ chế tự động đã truyền đúng context, không cần thêm wrapper thủ công cho cùng ranh giới. Nếu context bị mất, xác định đúng executor hoặc callback chưa được hỗ trợ rồi bổ sung ở vị trí đó.

## 4. Khi nào dùng propagation tự động?

Ưu tiên instrumentation tự động khi thư viện và phiên bản đang dùng được hỗ trợ đầy đủ. Cách này giúp giảm code adapter trong ứng dụng, nhất quán giữa nhiều call site và thường xử lý cả các chi tiết nội bộ của framework mà code nghiệp vụ không nhìn thấy.

Các tình huống thường phù hợp:

- Java Agent đã instrument executor đang sử dụng và test xác nhận context được truyền.
- HTTP client/server hoặc messaging client đã được instrument và tự inject/extract context.
- Framework reactive có instrumentation tương thích để liên kết Reactor Context với OpenTelemetry Context.
- Thư viện được nâng cấp theo phiên bản đã có instrumentation hỗ trợ.

Không nên thêm `Context.wrap()` chỉ vì nhìn thấy code chạy trên thread khác. Trước hết xác nhận context có thực sự mất hay không. Một wrapper không cần thiết làm tăng độ phức tạp và có thể capture một context khác với context mà instrumentation tự động đã quản lý.

## 5. Khi nào cần propagation thủ công?

Propagation thủ công phù hợp khi ứng dụng có một ranh giới mà instrumentation tự động không hỗ trợ hoặc không thể cấu hình:

- Executor nội bộ hoặc executor tùy chỉnh do ứng dụng tự xây dựng.
- Callback được lưu rồi gọi lại ở một thời điểm khác.
- API bất đồng bộ của thư viện chưa có instrumentation tương ứng.
- Tác vụ được chuyển qua một abstraction nội bộ mà agent không nhận diện.
- Ứng dụng không dùng Java Agent và cần tự truyền context qua thread pool.

Với các trường hợp này, hãy đặt wrapper ở nơi task được submit hoặc tại extension point chính thức của framework. Không rải `Context.current()` vào mọi method nghiệp vụ; context cần được capture tại ranh giới chuyển thực thi, khi span cha còn current.

## 6. Context.wrap() cho một task cụ thể

`Context.wrap(Runnable)` và `Context.wrap(Callable)` bọc một task bằng context đã có. Cách này rõ ràng khi chỉ một vài call site cần propagation thủ công:

```java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    processOrder(orderId);
}));
```

Với `Callable`, kết quả và exception vẫn được giữ theo hợp đồng của callable:

```java
Context captured = Context.current();

Future<Invoice> future = executorService.submit(
    captured.wrap(() -> invoiceService.generate(orderId)));
```

Context được capture khi gọi `wrap()`. Vì vậy, phải thực hiện việc này trên thread gửi khi context mong muốn còn current. Nếu gọi `Context.current()` bên trong runnable sau khi worker bắt đầu, code chỉ đọc context của worker và không khôi phục context của request ban đầu.

Khi task tạo span thủ công, hãy đặt toàn bộ thao tác tạo span bên trong runnable đã wrap:

```java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span span = tracer.spanBuilder("order.rebuild_projection")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        projectionService.rebuild(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}));
```

Wrapper đặt context cha thành current; `startSpan()` dùng context đó làm parent mặc định; `makeCurrent()` đặt span mới thành current cho các lời gọi con và logs bên trong task. Hai phạm vi cần được khôi phục đúng thứ tự.

## 7. Bọc executor thay vì từng task

Nếu nhiều call site dùng cùng một executor chưa được tự động instrument, có thể tạo một executor wrapper. `Context.taskWrapping()` cung cấp cách bọc `Executor`, `ExecutorService` hoặc `ScheduledExecutorService` để capture context hiện tại cho mỗi lần submit task:

```java
Executor contextAwareExecutor = Context.taskWrapping(delegateExecutor);
```

Với `ExecutorService`:

```java
ExecutorService contextAwareService =
    Context.taskWrapping(delegateExecutorService);
```

Khác với việc capture một `Context` cố định rồi dùng lại cho mọi task, wrapper executor capture context ở mỗi lần task được gửi. Điều này quan trọng khi cùng một pool xử lý request A, request B và công việc không gắn với request.

Chỉ bọc executor một lần tại composition root hoặc nơi cấu hình dependency. Không bọc lại executor đã được agent hoặc framework tự truyền context nếu không có lý do và kiểm thử cụ thể. Khi thay thế executor bằng wrapper, cần giữ nguyên cấu hình pool, shutdown ownership, rejection policy và metric vận hành của executor gốc.

## 8. Spring TaskDecorator khi executor do Spring quản lý

Với `ThreadPoolTaskExecutor`, `TaskDecorator` là extension point để bọc runnable trước khi executor thực thi. Có thể dùng nó khi executor chưa được Java Agent tự truyền context:

```java
@Bean
public TaskDecorator openTelemetryTaskDecorator() {
    return task -> Context.current().wrap(task);
}

@Bean(name = "applicationTaskExecutor")
public ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryTaskDecorator) {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(500);
    executor.setTaskDecorator(openTelemetryTaskDecorator);
    return executor;
}
```

Khi Spring gọi decorator trong lúc chuẩn bị task, `Context.current()` được đọc trên thread submit. Wrapper sẽ khôi phục context đó trên worker. Cần xác nhận method `@Async` hoặc thành phần sử dụng thực sự được nối với bean `applicationTaskExecutor`; nếu Spring chọn executor khác, decorator này không có tác dụng với task đó.

Nếu ứng dụng đã dùng `TaskDecorator` cho MDC hoặc một context khác, hãy kết hợp các decorator theo thứ tự rõ ràng. Mỗi decorator phải capture trạng thái trên thread gửi và khôi phục trạng thái cũ sau khi task kết thúc. Không ghi đè decorator đang có mà không kiểm tra chức năng của nó.

## 9. Phối hợp khi Java Agent và wrapper thủ công cùng tồn tại

Java Agent và wrapper thủ công có thể cùng xuất hiện trong một ứng dụng, nhưng cần có chủ đích. Ví dụ, agent tự truyền context qua `ThreadPoolExecutor` chuẩn, còn một executor tùy chỉnh khác được bọc thủ công. Đây là cách phối hợp theo từng ranh giới và thường dễ kiểm soát.

Nếu cả agent lẫn `TaskDecorator` cùng bọc một task, có thể hình thành hai tầng wrapper. Bản thân việc bọc lặp không nhất thiết tạo span trùng vì wrapper chỉ thiết lập context; tuy nhiên, nó thường dư thừa và có thể làm khó hiểu thời điểm capture/restore, đặc biệt khi các lớp wrapper chụp context ở các thời điểm khác nhau hoặc có thêm logic context khác.

Áp dụng các nguyên tắc sau:

- Xác định một cơ chế chịu trách nhiệm propagation cho từng executor boundary.
- Chỉ thêm wrapper thủ công khi test cho thấy auto instrumentation chưa truyền context hoặc có yêu cầu rõ ràng.
- Không tạo span mới trong decorator chỉ để “bù” cho propagation; decorator chỉ nên quản lý context.
- Không tự inject/extract HTTP headers nếu HTTP client/server instrumentation đã làm việc đó.
- Nếu bắt buộc giữ cả auto và manual wrapper, kiểm tra trace ID, parent span ID, baggage và việc khôi phục context sau exception.
- Ghi lại lý do tồn tại của wrapper thủ công để tránh giữ nó sau khi nâng cấp agent đã hỗ trợ cùng boundary.

## 10. Spring Boot starter không đồng nghĩa với Java Agent

Spring Boot starter và Java Agent có cách tích hợp khác nhau. Starter thường dùng Spring auto-configuration để tạo SDK và bean phù hợp với ứng dụng. Java Agent dùng instrumentation lúc chạy để quan sát nhiều thư viện mà không cần khai báo bean cho từng loại.

Một ứng dụng có thể dùng starter cho SDK và một số instrumentation tích hợp, nhưng executor propagation cụ thể còn phụ thuộc module hỗ trợ. Nếu starter không instrument executor đang dùng, `TaskDecorator` hoặc `Context.taskWrapping()` có thể là phần bổ sung phù hợp. Nếu dùng Java Agent và executor đã được agent hỗ trợ, decorator thủ công có thể không cần thiết.

Đừng quyết định dựa trên việc ứng dụng “đã có OpenTelemetry dependency”. Hãy kiểm tra loại tích hợp, danh sách module instrumentation, phiên bản Spring/agent và trace thực tế của một task chạy bất đồng bộ.

## 11. Reactor và các mô hình context không dựa trên thread cố định

Trong Spring WebFlux/Reactor, một request có thể đi qua nhiều thread trong quá trình xử lý. Reactor có `Context` riêng, còn OpenTelemetry có `io.opentelemetry.context.Context`. Đây là hai loại context khác nhau.

Với pipeline reactive, ưu tiên instrumentation tương thích với Reactor và cơ chế bridge context được thư viện hỗ trợ. Không giả định `ThreadLocal` hoặc một `TaskDecorator` trên executor bất kỳ sẽ giải quyết mọi ranh giới reactive. Nếu phải tích hợp thủ công, xác định rõ lúc chuyển giữa Reactor Context và OpenTelemetry Context, đồng thời tránh ghi một span hiện tại vào ThreadLocal ngoài lifecycle của signal.

Khi Java Agent đã instrument Reactor, kiểm tra propagation trên các operator và scheduler thực tế trước khi thêm `Context` wrapper thủ công. Với pipeline tùy chỉnh hoặc scheduler không được hỗ trợ, cần dùng cơ chế tích hợp phù hợp phiên bản Reactor/OpenTelemetry đang triển khai.

## 12. Kết hợp OpenTelemetry Context với SecurityContext và MDC

`Context.wrap()` chỉ truyền OpenTelemetry Context. Nó không tự động sao chép mọi ThreadLocal hoặc trạng thái framework. Một task có thể giữ trace context nhưng vẫn mất Spring Security `SecurityContext`, MDC tùy chỉnh, locale hoặc transaction context.

Nếu task cần nhiều loại context, hãy phối hợp các cơ chế riêng:

| Trạng thái | Cơ chế cần xem xét |
|---|---|
| OpenTelemetry span và baggage | `Context.wrap()`, `Context.taskWrapping()` hoặc auto instrumentation |
| Spring Security | `DelegatingSecurityContextExecutor`, `DelegatingSecurityContextRunnable` hoặc cơ chế Security của Spring |
| MDC của logging framework | Logging instrumentation hoặc decorator capture/restore MDC |
| Reactor Context | Reactor instrumentation/context propagation tương thích |
| Transaction context | Cơ chế transaction propagation của framework và giới hạn transaction thực tế |

Khi cần kết hợp nhiều decorator, đảm bảo mỗi decorator khôi phục trạng thái cũ trong `finally` hoặc wrapper tương đương. Không dùng baggage để thay thế SecurityContext, không truyền token hoặc thông tin xác thực qua trace metadata.

## 13. HTTP và messaging: tránh inject/extract hai lần

Ranh giới thread trong JVM dùng `Context.wrap()` hoặc executor decorator. Ranh giới tiến trình dùng propagator trên carrier của giao thức. Với HTTP, instrumentation client inject `traceparent`/`tracestate` và instrumentation server extract chúng. Với messaging, producer/consumer instrumentation có thể truyền context qua message headers.

Nếu agent hoặc thư viện client đã tự inject/extract, không thêm `TextMapPropagator.inject()` hoặc `extract()` lần nữa trên cùng carrier nếu không có yêu cầu riêng. Hai lần inject có thể ghi đè metadata hoặc tạo header khó đoán; hai lần extract có thể dẫn tới việc tạo span với parent không như mong muốn.

Với transport tùy chỉnh chưa được instrument, dùng `TextMapPropagator` cùng `TextMapSetter` và `TextMapGetter`. Xác định rõ carrier, chuẩn propagation và nơi tạo span phía nhận. Với batch message từ nhiều trace, extract context của từng message rồi dùng span links khi một span xử lý batch có nhiều nguồn.

## 14. Tránh tạo span trùng khi bổ sung thủ công

Propagation và span creation là hai việc khác nhau. Một executor wrapper không tạo span; nó chỉ giúp span được tạo trong task có parent context đúng. Nếu Java Agent đã tự tạo span cho lời gọi HTTP, JDBC hoặc framework, code thủ công không nên tạo thêm span bao quanh cùng một thao tác trừ khi có thêm ý nghĩa nghiệp vụ.

Khi bổ sung instrumentation thủ công:

- Tạo span cho bước nghiệp vụ chưa được agent mô tả, ví dụ `order.validate`.
- Để instrumentation tự động quản lý span HTTP server/client hoặc JDBC nếu đã được hỗ trợ.
- Kiểm tra span tree trước khi thêm span mới.
- Dùng `SpanKind` phù hợp với vai trò; không tạo span `SERVER`/`CLIENT` giả chỉ để truyền context.
- Kết thúc span trong `finally` và đóng `Scope` bằng try-with-resources.

Nếu trace có hai span gần giống nhau cho cùng một HTTP request hoặc cùng một executor task, kiểm tra cả agent instrumentation và code thủ công trước khi sửa exporter hoặc Collector.

## 15. Kiểm thử để xác nhận cơ chế nào đang hoạt động

Một test tốt cần kiểm tra parent context trong worker, không chỉ xác nhận task hoàn thành. Dùng SDK test hoặc in-memory exporter để thu span, rồi chạy cùng một workflow trong các cấu hình cần hỗ trợ.

Các tình huống nên kiểm tra:

1. Không có Java Agent, task dùng wrapper thủ công và span con giữ đúng trace ID/parent span ID.
2. Có Java Agent, executor được hỗ trợ tự truyền context mà không cần decorator thủ công.
3. Executor tùy chỉnh chưa được hỗ trợ dùng wrapper thủ công.
4. `CompletableFuture` chạy qua các stage async và executor đã chọn.
5. Spring `@Async` dùng đúng `TaskExecutor` và `TaskDecorator`.
6. Task ném exception; context trên worker vẫn được khôi phục.
7. Hai request khác nhau dùng chung pool; task của request B không nhận context của request A.
8. Baggage và log correlation còn đúng trong phạm vi task.
9. Nếu ứng dụng dùng Reactor, context giữ đúng qua scheduler/operator cần hỗ trợ.
10. Nếu task gọi HTTP hoặc publish message, propagation qua carrier chỉ diễn ra một lần và downstream có parent phù hợp.

Kiểm tra các trường cụ thể:

- `trace_id` của span trong worker phải khớp trace của context được capture.
- `parent_span_id` phải là span hiện tại ở thời điểm submit, trừ khi ứng dụng chủ động chọn parent khác.
- Span trong worker phải có tên và kind phù hợp; wrapper không được tạo span phụ.
- Sau khi task hoàn tất, `Span.current()` trên worker phải trở về context trước đó.
- Logs bên trong task chỉ có trace fields khi logging integration được cấu hình và span/context đang current.

## 16. Chẩn đoán lỗi phối hợp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Task worker không có parent | Executor chưa được auto instrument và chưa có wrapper thủ công | Xác minh agent support, sau đó thêm `Context.wrap()` hoặc decorator |
| Span trong worker có parent cũ | Context được capture ở thời điểm sai hoặc executor wrapper giữ context cố định | Capture tại mỗi lần submit khi request span còn current |
| Span xuất hiện hai lần | Agent và code ứng dụng cùng instrument thao tác | Kiểm tra span tree và loại bỏ instrumentation trùng |
| Có nhiều tầng wrapper nhưng trace vẫn đúng | Auto instrumentation và decorator cùng bọc task | Chọn một cơ chế cho boundary sau khi xác minh, trừ khi có lý do giữ cả hai |
| `@Async` không dùng decorator | Method chạy trên executor bean khác | Kiểm tra qualifier, tên bean và executor thực tế |
| Trace đúng nhưng SecurityContext mất | Chỉ OpenTelemetry Context được truyền | Thêm cơ chế propagation riêng của Spring Security |
| Trace đúng nhưng MDC tùy chỉnh mất | Logging context không được truyền | Kiểm tra logging instrumentation hoặc MDC decorator |
| Reactor chain mất context | Dùng ThreadLocal wrapper ở ranh giới không phù hợp | Dùng Reactor/OpenTelemetry context integration tương thích |
| Downstream có trace riêng | HTTP/message propagation thiếu hoặc bị inject/extract hai lần | Kiểm tra instrumentation và carrier qua từng hop |
| Baggage mất nhưng span còn đúng | Baggage propagator hoặc context values chưa được cấu hình | Kiểm tra baggage trong Context và propagator đang dùng |

Khi lỗi chỉ xảy ra ở một executor, không thay đổi toàn bộ cấu hình SDK. Hãy cô lập boundary đó, kiểm tra auto instrumentation trên đúng phiên bản và bổ sung wrapper tại điểm submit nếu cần. Khi nâng cấp agent hoặc framework, chạy lại test propagation để phát hiện cơ chế tự động mới đã bao phủ executor trước đây phải xử lý thủ công.

## 17. Quy trình triển khai theo từng ranh giới

Có thể áp dụng trình tự sau cho một ứng dụng Spring Boot:

1. **Lập danh sách executor:** `ThreadPoolTaskExecutor`, `ExecutorService`, `ScheduledExecutorService`, `CompletableFuture`, Reactor scheduler và executor do thư viện tạo.
2. **Xác định auto instrumentation:** ghi lại agent/starter, version và những boundary được hỗ trợ.
3. **Kiểm thử trước khi sửa:** tạo request span cha, chạy task và quan sát parent span trong worker.
4. **Bổ sung đúng chỗ thiếu:** dùng `Context.wrap()` cho task đơn, `Context.taskWrapping()` cho executor hoặc `TaskDecorator` cho Spring executor.
5. **Kết hợp context khác:** xử lý SecurityContext, MDC hoặc Reactor Context bằng cơ chế riêng nếu task cần.
6. **Kiểm tra span trùng:** xác nhận wrapper chỉ truyền context và không tạo thêm span; giữ instrumentation tự động cho các thao tác đã được hỗ trợ.
7. **Kiểm tra downstream:** xác nhận HTTP/message inject/extract đúng và không bị lặp.
8. **Theo dõi production:** quan sát trace bị tách, span trùng, log correlation và lỗi export sau triển khai.

Khi agent hoặc framework được nâng cấp, xem lại các wrapper thủ công. Nếu cơ chế tự động mới đã truyền context đúng, có thể bỏ wrapper dư sau khi test xác nhận. Nếu boundary vẫn là custom hoặc chưa được hỗ trợ, giữ adapter có kiểm thử và ghi rõ nơi sở hữu propagation.

## 18. Nguyên tắc thiết kế

Hãy chọn cơ chế truyền context theo từng ranh giới bất đồng bộ. Dùng auto instrumentation khi đúng executor/framework và phiên bản được hỗ trợ; dùng `Context.wrap()`, `Context.taskWrapping()` hoặc Spring `TaskDecorator` cho ranh giới còn thiếu. Không mặc định rằng có SDK hoặc starter đồng nghĩa mọi task đã được truyền context, cũng không thêm wrapper thủ công trước khi kiểm tra hành vi tự động.

Giữ một nơi chịu trách nhiệm propagation cho mỗi boundary, capture context tại thời điểm submit, khôi phục context trong phạm vi task và kiểm tra context được dọn sau exception. Phối hợp riêng với SecurityContext, MDC và Reactor Context; để HTTP/message instrumentation quản lý inject/extract khi đã được hỗ trợ. Cách này giúp ứng dụng Java/Spring Boot tận dụng instrumentation sẵn có mà vẫn bổ sung được các executor tùy chỉnh, giữ trace liên tục và tránh span trùng hoặc context leakage.
