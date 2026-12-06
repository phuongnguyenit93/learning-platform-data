# Thời điểm dựng chuỗi, đăng ký và hoàn tất xử lý phản ứng

Trong ứng dụng Java/Spring Boot dùng Reactor hoặc Spring WebFlux, một chuỗi `Mono`/`Flux` thường được dựng trước khi công việc thực sự chạy. Mã gọi `map`, `flatMap` hoặc `retryWhen` chủ yếu mô tả cách xử lý; publisher chỉ bắt đầu thực thi khi có subscriber. Sau đó dữ liệu đi qua các signal như `onNext`, `onError`, `onComplete`, hoặc bị dừng bằng cancellation.

Vòng đời này ảnh hưởng trực tiếp đến OpenTelemetry. Nếu tạo span ngay lúc dựng chuỗi, span có thể được dùng chung cho nhiều lần subscribe hoặc kết thúc trước khi dữ liệu được xử lý. Nếu mở `Scope` rồi giữ nó trong suốt một chuỗi bất đồng bộ, scope có thể đi qua nhiều thread và làm rò rỉ context. Cần tạo span ở thời điểm subscription phù hợp, truyền context qua ranh giới scheduler và kết thúc span khi publisher hoàn tất, lỗi hoặc bị hủy.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, bài học này kết nối vòng đời reactive của JVM với vòng đời span. Ta sẽ xem thời điểm dựng chuỗi, đăng ký, phát signal và kết thúc; cách xử lý nhiều lần subscribe, retry, cancellation và chuyển thread; đồng thời phân biệt context của Reactor với OpenTelemetry Context.

## 1. Bốn thời điểm trong vòng đời reactive

Một publisher reactive thường trải qua các giai đoạn sau:

| Giai đoạn | Điều xảy ra | Tác động tới tracing |
|---|---|---|
| Assembly (dựng chuỗi) | Ứng dụng gọi `map`, `flatMap`, `filter`, `retryWhen` để mô tả pipeline | Chưa chắc có công việc nghiệp vụ nào chạy; không nên mặc định bắt đầu span tại đây |
| Subscription (đăng ký) | Subscriber đăng ký và kích hoạt quá trình xử lý | Thời điểm phù hợp để tạo span cho mỗi lần thực thi publisher |
| Signal processing (xử lý signal) | `onNext`, `onError`, `onComplete` đi qua các operator; có thể đổi thread | Callback cần context đúng tại nơi thực thi |
| Termination (kết thúc) | Publisher hoàn tất, lỗi hoặc bị cancel | Kết thúc span đúng một lần và ghi nhận kết quả tương ứng |

Sơ đồ một chuỗi `Mono`:

```mermaid
sequenceDiagram
    participant App as Spring service
    participant P as Mono publisher
    participant S as Subscriber
    participant O as OpenTelemetry span
    App->>P: Dựng pipeline (assembly)
    Note over App,P: Chưa chạy công việc nghiệp vụ
    App->>S: subscribe()
    S->>O: Tạo span cho lần thực thi
    S->>P: Yêu cầu dữ liệu
    P-->>S: onNext / onComplete
    P-->>S: hoặc onError
    S->>O: Ghi kết quả và kết thúc span
```

Với publisher lạnh (cold publisher), mỗi lần subscribe thường tạo một lần thực thi mới. Với publisher nóng (hot publisher), nhiều subscriber có thể cùng quan sát một nguồn đang phát dữ liệu. Vì vậy, ranh giới span phải phản ánh đúng thứ cần đo: một lần subscribe, một request, một lần thử hay một luồng nguồn dùng chung.

## 2. Vì sao không tạo span ngay lúc dựng chuỗi?

Đoạn mã sau tạo span khi phương thức được gọi:

```java
public Mono<Order> createOrder(CreateOrderCommand command) {
    Span span = tracer.spanBuilder("order.create").startSpan();

    return orderRepository.save(Order.from(command))
            .doFinally(signal -> span.end());
}
```

Mã này có thể gây ra một số vấn đề:

- Nếu publisher được subscribe nhiều lần, các lần thực thi dùng chung một span.
- Span bắt đầu trước khi subscriber thực sự chạy pipeline, nên thời lượng có thể bao gồm khoảng chờ không thuộc công việc cần đo.
- Nếu publisher không bao giờ được subscribe, span có thể không bao giờ kết thúc.
- Nếu publisher được cache hoặc share, một span có thể không còn đại diện cho một request cụ thể.

Với công việc cần đo theo từng lần subscribe, dùng `Mono.defer` hoặc `Flux.defer` để tạo span khi có subscription:

```java
public Mono<Order> createOrder(CreateOrderCommand command) {
    return Mono.defer(() -> {
        Span span = tracer.spanBuilder("order.create").startSpan();

        return orderRepository.save(Order.from(command))
                .doFinally(signal -> span.end());
    });
}
```

Mỗi subscription vào publisher này gọi supplier của `defer`, do đó có thể tạo span riêng. Trong ứng dụng thực tế, cần bổ sung parent context, ghi exception/status và bảo đảm context được khôi phục trong callback như các phần tiếp theo.

## 3. Capture parent context tại ranh giới đúng

Khi một request HTTP đi vào WebFlux, server instrumentation có thể đã extract `traceparent` và kích hoạt server span. Nếu service method được gọi trong context đó, có thể capture parent context trước khi trả publisher:

```java
public Mono<Order> createOrder(CreateOrderCommand command) {
    Context parentContext = Context.current();

    return Mono.defer(() -> {
        Span span = tracer.spanBuilder("order.create")
                .setParent(parentContext)
                .startSpan();

        Context spanContext = parentContext.with(span);
        // Xây dựng publisher và gắn vòng đời span ở các bước tiếp theo.
        return buildOrderPipeline(command, span, spanContext);
    });
}
```

Việc capture ở đây chỉ đúng khi service method được gọi tại ranh giới mà OpenTelemetry Context của request đang được kích hoạt. Nếu ứng dụng dùng Reactor context bridge, parent có thể được cung cấp qua Reactor `Context` thay vì ThreadLocal hiện tại. Không lấy `Context.current()` ở một thread tùy ý sau khi pipeline đã chuyển scheduler rồi giả định đó vẫn là context của request ban đầu.

`setParent(parentContext)` làm rõ parent của span. `parentContext.with(span)` tạo một OpenTelemetry Context mới chứa span vừa tạo. Context này có thể được kích hoạt trong callback đồng bộ hoặc lưu trong Reactor Context để các operator cần dùng.

## 4. Scope chỉ bao quanh callback đồng bộ

`Span.makeCurrent()` trả về một `Scope` dựa trên thread hiện tại. Scope phải được đóng trên đúng thread và trong phạm vi ngắn. Không mở Scope trước khi trả về `Mono` rồi giữ Scope trong suốt thời gian publisher chạy; pipeline có thể tiếp tục trên thread khác hoặc nhiều scheduler.

Mẫu phù hợp cho một callback đồng bộ:

```java
private void recordOrderEvent(Context spanContext, Span span) {
    try (Scope scope = spanContext.makeCurrent()) {
        span.addEvent("order.persisted");
        logger.info("Order persisted");
    }
}
```

Khi callback kết thúc, Scope khôi phục context trước đó trên thread đó. Nếu signal tiếp theo chạy ở thread khác, callback đó cần context được truyền và kích hoạt riêng. Việc một callback đã có Scope không có nghĩa mọi callback trong chuỗi đều tự động có cùng ThreadLocal context.

## 5. Ví dụ quản lý span theo subscription và signal

Ví dụ sau tạo một span cho mỗi subscription, giữ `spanContext` để callback có thể kích hoạt đúng context, ghi lỗi khi có `onError` và kết thúc span ở `doFinally`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public Mono<Order> createOrder(CreateOrderCommand command) {
    Context parentContext = Context.current();

    return Mono.defer(() -> {
        Span span = tracer.spanBuilder("order.create")
                .setParent(parentContext)
                .startSpan();
        Context spanContext = parentContext.with(span);

        Mono<Order> work;
        try (Scope scope = spanContext.makeCurrent()) {
            work = orderRepository.save(Order.from(command));
        }

        return work
                .doOnEach(signal -> {
                    if (signal.isOnNext()) {
                        try (Scope scope = spanContext.makeCurrent()) {
                            span.addEvent("order.persisted");
                        }
                    } else if (signal.isOnError()) {
                        try (Scope scope = spanContext.makeCurrent()) {
                            span.recordException(signal.getThrowable());
                            span.setStatus(StatusCode.ERROR);
                        }
                    }
                })
                .doFinally(signalType -> {
                    try (Scope scope = spanContext.makeCurrent()) {
                        if (signalType == SignalType.CANCEL) {
                            span.addEvent("order.processing.cancelled");
                        }
                    } finally {
                        span.end();
                    }
                });
    });
}
```

Đây là mẫu minh họa cho callback nghiệp vụ. Trong production, nếu repository hoặc driver reactive được auto-instrument, cần dùng integration/context propagation được hỗ trợ để span của driver trở thành child đúng cách khi publisher thực sự subscribe. Việc gọi `repository.save()` trong Scope chỉ kích hoạt context trong lúc lấy publisher; nó không tự giữ ThreadLocal qua toàn bộ quá trình bất đồng bộ.

Nếu ứng dụng đã dùng OpenTelemetry Java Agent với Reactor instrumentation, agent có thể truyền OpenTelemetry Context qua các operator được hỗ trợ. Khi đó tránh thêm bridge thủ công trùng lặp. Nếu tự quản lý propagation, lưu context trong Reactor Context và kích hoạt lại ở các callback cần tương tác với API dựa trên ThreadLocal.

## 6. Reactor Context và OpenTelemetry Context là hai cơ chế khác nhau

Reactor `Context` là metadata bất biến gắn với subscription. Nó được truyền dọc pipeline và có thể đọc trong các operator hỗ trợ `deferContextual` hoặc `Signal.getContextView()`. OpenTelemetry `Context` là context của OpenTelemetry, thường được kích hoạt trên thread hiện tại qua `Context.makeCurrent()`.

Hai context có thể được nối với nhau, nhưng không tự động đồng nhất trong mọi cấu hình. Một bridge hoặc instrumentation có thể lưu OpenTelemetry Context vào Reactor Context và khôi phục nó trong callback. Nếu không có bridge, `Context.current()` có thể trả về context của thread hiện tại chứ không phải context gắn với subscription.

Ví dụ lưu context rõ ràng trong Reactor Context:

```java
private static final String OTEL_CONTEXT_KEY = "otel-context";

public Mono<Order> loadOrder(String orderId) {
    return Mono.defer(() -> {
        Context parent = Context.current();
        Span span = tracer.spanBuilder("order.load")
                .setParent(parent)
                .startSpan();
        Context spanContext = parent.with(span);

        return orderRepository.findById(orderId)
                .doOnEach(signal -> {
                    Context signalContext = signal.getContextView()
                            .getOrDefault(OTEL_CONTEXT_KEY, spanContext);
                    try (Scope scope = signalContext.makeCurrent()) {
                        if (signal.isOnError()) {
                            span.recordException(signal.getThrowable());
                            span.setStatus(StatusCode.ERROR);
                        }
                    }
                })
                .doFinally(signal -> span.end())
                .contextWrite(context -> context.put(
                        OTEL_CONTEXT_KEY, spanContext));
    });
}
```

Đoạn mã này minh họa việc đưa OpenTelemetry Context vào Reactor Context và khôi phục nó trong `doOnEach`. Việc tạo span nằm trong `Mono.defer`, vì vậy mỗi subscription có span riêng. `Context.current()` ở đây cần được gọi tại thời điểm subscription trên thread mà parent context đã được khôi phục; nếu ranh giới WebFlux chưa có bridge, hãy lấy parent từ Reactor Context do lớp vào request cung cấp. Trong ứng dụng dùng Java Agent hoặc Micrometer Context Propagation, ưu tiên cơ chế tích hợp chính thức và xác minh phiên bản Reactor/Spring Boot được hỗ trợ.

`contextWrite` ảnh hưởng context mà các operator phía upstream nhìn thấy khi subscription chạy. Đặt nó ở vị trí phù hợp trong chuỗi; operator downstream của nó không đọc được thay đổi được thêm vào upstream theo cách trực giác của một biến mutable. Khi dùng `deferContextual`, hãy kiểm tra thứ tự operator và vị trí `contextWrite` bằng một bài test nhỏ.

## 7. `defer`, `deferContextual` và `doOnSubscribe`

Các operator có thời điểm thực thi khác nhau:

| Operator | Thời điểm chạy | Công dụng phù hợp |
|---|---|---|
| `Mono.just(value)` | Giá trị được tính khi dựng chuỗi | Phát một giá trị đã có sẵn |
| `Mono.defer(supplier)` | Gọi supplier cho mỗi subscription | Tạo span hoặc tài nguyên riêng theo lần thực thi |
| `Mono.deferContextual(fn)` | Khi subscribe, với Reactor Context của subscriber | Đọc metadata gắn với subscription |
| `doOnSubscribe` | Khi subscriber đăng ký vào publisher tại vị trí operator | Quan sát việc đăng ký, không thay thế việc tạo pipeline lazy |
| `doOnNext` | Khi có giá trị | Side effect đồng bộ cho signal `onNext` |
| `doOnError` | Khi có lỗi | Ghi nhận lỗi đồng bộ; không xử lý lỗi thay cho `onErrorResume` |
| `doFinally` | Khi complete, error hoặc cancel | Cleanup tài nguyên và kết thúc span |

`doOnSubscribe` hữu ích để đo số lần đăng ký hoặc gắn log, nhưng không phải lúc nào cũng là nơi tốt nhất để tạo span. `defer` thể hiện rõ việc tạo một lần thực thi mới cho mỗi subscription. `deferContextual` phù hợp khi logic cần đọc Reactor Context tại thời điểm subscription.

Không dùng `Mono.just(expensiveCall())` nếu muốn trì hoãn `expensiveCall()` tới subscription; Java sẽ đánh giá đối số trước khi gọi `Mono.just`. Dùng `Mono.fromCallable(...)` hoặc `Mono.defer(...)` để trì hoãn việc thực thi.

## 8. Kết thúc span khi complete, error hoặc cancel

Reactive publisher có ba kết quả kết thúc thường gặp:

- `onComplete`: publisher hoàn tất bình thường.
- `onError`: publisher kết thúc bằng lỗi.
- `cancel`: subscriber không còn yêu cầu kết quả và hủy subscription.

`doFinally` nhận `SignalType` cho cả ba trường hợp. Đây là vị trí phù hợp để giải phóng tài nguyên hoặc gọi `span.end()` đúng một lần. Nếu cần ghi exception, hãy làm ở `doOnError` hoặc `doOnEach` trước khi `doFinally` kết thúc span.

Cancellation không nhất thiết là lỗi. Nó có thể xảy ra khi client ngắt kết nối, timeout ở tầng gọi, hoặc operator không còn cần dữ liệu. Có thể ghi event `cancelled` hoặc attribute phù hợp, nhưng không tự động gán `StatusCode.ERROR` cho mọi cancellation. Hãy quyết định theo ngữ nghĩa nghiệp vụ và chính sách quan sát của ứng dụng.

Nếu có nhiều nhánh `doFinally` hoặc nhiều lớp wrapper cùng sở hữu span, tránh gọi `end()` nhiều lần. Chọn một nơi sở hữu vòng đời span và để các lớp khác chỉ ghi event/attributes.

## 9. Retry tạo nhiều subscription

`retry` và `retryWhen` hoạt động bằng cách subscribe lại vào publisher nguồn khi có lỗi phù hợp. Vì vậy, vị trí tạo span quyết định span đại diện cho toàn bộ thao tác hay cho từng lần thử.

- Span tạo bên ngoài publisher retry có thể đại diện cho toàn bộ thao tác, bao gồm mọi lần thử.
- Span tạo bên trong `Mono.defer` ở nguồn được retry có thể được tạo lại cho từng attempt.
- Có thể dùng cả hai cấp: một span nghiệp vụ bao quanh và một child span cho từng attempt.

Ví dụ khung cấu trúc:

```java
public Mono<PartnerResult> callPartner(Request request) {
    Context parent = Context.current();

    return Mono.defer(() -> {
        Span operation = tracer.spanBuilder("partner.call")
                .setParent(parent)
                .startSpan();
        Context operationContext = parent.with(operation);

        Mono<PartnerResult> attempts = Mono.defer(() -> {
            Span attempt = tracer.spanBuilder("partner.call.attempt")
                    .setParent(operationContext)
                    .startSpan();
            Context attemptContext = operationContext.with(attempt);

            return partnerClient.call(request)
                    .doOnError(error -> {
                        try (Scope scope = attemptContext.makeCurrent()) {
                            attempt.recordException(error);
                            attempt.setStatus(StatusCode.ERROR);
                        }
                    })
                    .doFinally(signal -> attempt.end());
        }).retryWhen(retryPolicy);

        return attempts
                .doOnError(error -> {
                    try (Scope scope = operationContext.makeCurrent()) {
                        operation.setAttribute("app.operation.outcome", "failure");
                        operation.setStatus(StatusCode.ERROR);
                    }
                })
                .doOnSuccess(result -> {
                    try (Scope scope = operationContext.makeCurrent()) {
                        operation.setAttribute("app.operation.outcome", "success");
                    }
                })
                .doFinally(signal -> operation.end());
    });
}
```

Đây là cấu trúc minh họa: `operation` được tạo một lần cho mỗi subscription bên ngoài; `attempt` được tạo lại mỗi lần `retryWhen` resubscribe vào publisher bên trong. Cần bổ sung xử lý context cho client instrumentation theo framework và phiên bản thực tế. Nếu `partnerClient` đã auto-instrument, xác định xem client span tự động đã đại diện cho từng attempt hay chưa để tránh tạo span trùng.

Khi mọi attempt thất bại, span attempt ghi lỗi của lần gọi và span nghiệp vụ có thể ghi outcome cuối cùng. Nếu một attempt thất bại nhưng lần sau thành công, attempt lỗi vẫn giữ `ERROR`; span nghiệp vụ có thể kết thúc bình thường và ghi event phục hồi.

## 10. Cold, hot, cache và share ảnh hưởng tới span

Không phải publisher nào cũng có một subscription tương ứng với một lần thực thi nghiệp vụ độc lập:

| Loại publisher | Hành vi | Lưu ý khi tracing |
|---|---|---|
| Cold publisher | Mỗi subscriber kích hoạt một lần thực thi | `defer` có thể tạo span riêng cho mỗi subscription |
| Hot publisher | Phát dữ liệu độc lập với một subscriber cụ thể | Span có thể mô tả nguồn phát hoặc từng subscriber, cần chọn ranh giới rõ |
| `cache()` | Lưu tín hiệu để subscriber sau nhận lại mà không chạy lại nguồn | Không tạo span mới cho một lần gọi nguồn đã cache nếu công việc không chạy lại |
| `share()`/`publish().refCount()` | Nhiều subscriber có thể chia sẻ một lần subscribe upstream | Một span upstream có thể đại diện nguồn dùng chung, không phải từng subscriber |

Nếu tạo span ở assembly rồi gắn vào publisher đã `cache()`, các subscriber sau có thể cùng quan sát một span đã kết thúc hoặc dùng chung một span không phản ánh đúng request. Hãy xác định muốn đo lần gọi nguồn, từng subscriber hay mỗi request trước khi chọn vị trí tạo span.

## 11. Chuyển scheduler và các callback

Các operator như `publishOn` và `subscribeOn` có thể thay đổi thread thực thi. Context ThreadLocal không tự động theo thread mới nếu không có instrumentation hoặc context propagation bridge.

Trong ứng dụng Spring Boot:

- OpenTelemetry Java Agent có thể instrument Reactor và các thư viện concurrency được hỗ trợ.
- Micrometer Context Propagation có thể nối ThreadLocal values với Reactor Context khi được cấu hình phù hợp.
- Callback thủ công có thể capture `io.opentelemetry.context.Context` và kích hoạt bằng `makeCurrent()` trong phạm vi callback.
- Không giữ `Scope` mở qua `publishOn`, `subscribeOn` hoặc một publisher chưa hoàn tất.

Ví dụ minh họa một callback đồng bộ sau scheduler switch:

```java
Context captured = Context.current();

return source
        .publishOn(Schedulers.boundedElastic())
        .doOnNext(value -> {
            try (Scope scope = captured.makeCurrent()) {
                logger.info("Processed value");
                recordValue(value);
            }
        });
```

Đoạn mã này chỉ khôi phục context trong callback `doOnNext`; nó không tự instrument mọi operator hoặc thư viện được gọi bên trong publisher. Nếu agent/bridge đã tự khôi phục context, không bọc thêm cùng callback trừ khi có lý do cụ thể. Kiểm tra trace và log sau khi đổi scheduler để xác nhận context đúng.

## 12. Spring WebFlux và ranh giới HTTP

Trong Spring WebFlux, server instrumentation thường tạo server span và kết nối context request với reactive pipeline. Khi handler trả `Mono` hoặc `Flux`, xử lý có thể tiếp tục sau khi phương thức handler đã trả về. Do đó:

1. Không kết thúc span request chỉ vì phương thức handler đã trả publisher.
2. Để WebFlux/Java Agent integration sở hữu vòng đời server span nếu đã được cấu hình.
3. Span nghiệp vụ tự tạo nên kết thúc theo terminal signal của publisher đại diện cho thao tác đó.
4. Với client call bằng `WebClient`, xác nhận client instrumentation và context propagation qua Reactor.
5. Với client disconnect hoặc timeout, kiểm tra cancellation signal và cách framework biểu diễn kết quả HTTP.

Không tạo một server span thủ công khác cho cùng request nếu agent đã instrument WebFlux. Có thể tạo span `order.create` hoặc `payment.authorize` ở lớp nghiệp vụ để bổ sung ngữ nghĩa.

## 13. Kiểm thử vòng đời bằng StepVerifier

`StepVerifier` của Reactor Test giúp kiểm tra publisher hoàn tất, lỗi hoặc bị hủy. Có thể dùng nó để xác nhận span được kết thúc ở đúng terminal path và context được truyền qua scheduler.

Ví dụ cấu trúc kiểm thử:

```java
StepVerifier.create(service.createOrder(command))
        .expectNextMatches(order -> order.id() != null)
        .verifyComplete();

StepVerifier.create(service.createOrder(invalidCommand))
        .expectError(ValidationException.class)
        .verify();

StepVerifier.create(service.longRunningOperation())
        .thenCancel()
        .verify();
```

Trong test thực tế, dùng in-memory exporter hoặc test span processor để kiểm tra:

- Một subscription tạo đúng số span dự kiến.
- Hai subscription độc lập tạo hai span nếu đó là yêu cầu thiết kế.
- Parent span ID và trace ID đúng qua `publishOn`/`subscribeOn`.
- `onError` ghi exception và status trước khi span kết thúc.
- `onComplete` kết thúc span bình thường.
- Cancellation kết thúc span và không để Scope rò sang tác vụ kế tiếp.
- Retry tạo đúng một span nghiệp vụ và số span attempt theo chính sách.

Không chỉ kiểm tra log thông báo. Hãy kiểm tra dữ liệu span đã export, bao gồm parent, status, events và thời điểm kết thúc.

## 14. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Tạo span ở assembly time | Nhiều subscription dùng chung span hoặc span không được kết thúc | Tạo span trong `defer` theo ranh giới thực thi |
| Kết thúc span khi handler trả `Mono` | Span kết thúc trước khi reactive work hoàn tất | Kết thúc ở terminal signal bằng `doFinally` hoặc integration |
| Giữ Scope qua toàn bộ pipeline | Scope có thể đi qua nhiều thread | Chỉ kích hoạt Scope trong callback đồng bộ |
| Giả định Reactor Context là OTel Context | `Context.current()` có thể mất parent sau scheduler switch | Dùng agent/bridge hoặc truyền context rõ ràng |
| Tạo span bên ngoài `retryWhen` nhưng muốn đo từng attempt | Không thấy thời gian/lỗi từng lần thử | Tạo span attempt bên trong publisher được resubscribe |
| Tạo span bên trong retry nhưng muốn đo toàn bộ thao tác | Không có span tổng kết cho cả chuỗi retry | Thêm span nghiệp vụ bao quanh retry |
| Không xử lý cancellation | Span hoặc tài nguyên có thể không được kết thúc | Dùng `doFinally` và phân biệt CANCEL với ERROR |
| Tạo span trùng với Java Agent | Trace tree bị nhân đôi | Xác định ranh giới do agent sở hữu và phần nghiệp vụ cần thêm |
| Không hiểu cache/share | Span không khớp số lần xử lý nguồn | Chọn span cho source, subscriber hoặc request theo mục tiêu |

## 15. Quy trình thiết kế reactive tracing cho Spring Boot

1. Xác định publisher là cold, hot, cached hay shared và chọn đơn vị cần đo.
2. Xác định ranh giới span: request, thao tác nghiệp vụ, attempt hay nguồn phát dùng chung.
3. Capture parent context tại ranh giới request hoặc lấy từ Reactor Context đã được bridge.
4. Tạo span trong `defer`/`deferContextual` nếu cần một span cho mỗi subscription.
5. Không giữ Scope qua thời gian bất đồng bộ; kích hoạt context riêng trong callback cần thiết.
6. Bảo đảm Reactor/Java Agent/Micrometer integration truyền context qua scheduler và thư viện được dùng.
7. Ghi exception/status ở `onError`, event hoặc outcome khi cần và kết thúc span ở `doFinally`.
8. Phân biệt cancellation với lỗi nghiệp vụ; kết thúc span trong mọi terminal path.
9. Với retry, đặt span nghiệp vụ ngoài và span attempt bên trong publisher được resubscribe.
10. Kiểm thử complete, error, cancel, nhiều subscription và scheduler switch bằng StepVerifier cùng exporter kiểm thử.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, điểm cốt lõi là gắn vòng đời span với vòng đời thực thi reactive. Assembly mô tả công việc; subscription bắt đầu một lần thực thi; signal chạy qua các callback có thể đổi thread; complete, error hoặc cancel kết thúc publisher. Tạo span ở đúng subscription, truyền OpenTelemetry Context qua các ranh giới được hỗ trợ và kết thúc span tại terminal signal giúp traces phản ánh chính xác xử lý bất đồng bộ của ứng dụng Java/Spring Boot.
