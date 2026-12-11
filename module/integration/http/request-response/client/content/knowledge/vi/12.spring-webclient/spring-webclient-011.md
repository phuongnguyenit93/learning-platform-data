# Cancellation, Reactor Context và truyền ngữ cảnh

## 1. Bối cảnh và kết quả cần đạt

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client tin cậy phải kiểm soát URI, header, method, phản hồi, xác thực, timeout, retry, kết nối và các tình huống mạng bất thường. Bài thuộc chương **Spring WebClient**, tập trung vào hai cơ chế đặc trưng của lập trình reactive: **cancellation** (hủy subscription) và **Reactor Context** (truyền metadata theo subscription thay vì theo thread).

Một API gateway WebFlux có thể nhận request từ người dùng, gọi dịch vụ Orders bằng WebClient và trả `Mono<OrderDto>`. Nếu người dùng ngắt kết nối hoặc deadline hết hạn, yêu cầu HTTP phía sau có thể không còn cần thiết. Đồng thời, correlation ID phải đi từ request inbound đến HTTP header outbound, kể cả khi Reactor chuyển thread.

Sau bài này, bạn có thể:

- Phân biệt `subscribe`, `onComplete`, `onError`, `cancel` và ý nghĩa của cancellation đối với HTTP.
- Dùng `doOnCancel`/`doFinally` để quan sát hủy, kết hợp `timeout` và `retryWhen` mà không tạo request mồ côi.
- Đặt metadata vào `Context` bằng `contextWrite`, đọc bằng `deferContextual` và hiểu vì sao `ThreadLocal`/MDC không tự truyền qua các scheduler.
- Tạo `ExchangeFilterFunction` đưa correlation ID ra header của WebClient mà không rò giữa các request.
- Hiểu giới hạn khi truyền security context/tracing, xử lý tài nguyên body và kiểm thử `StepVerifier` cùng HTTP server local.

**Phiên bản minh họa:** Java 17+, Spring Framework 6.x, Spring Boot 3.x, Reactor 3.x, `spring-boot-starter-webflux`; Reactor Netty là connector được dùng trong các ví dụ mạng. Các chi tiết về context-propagation tự động và quản lý kết nối phụ thuộc phiên bản/cấu hình, phải kiểm chứng trên dependency thực tế.

## 2. Subscription là ranh giới thực thi

`WebClient` là API HTTP reactive. Lời gọi:

```java
Mono<OrderDto> result = webClient.get()
        .uri("/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class);
```

thường tạo **cold publisher**: dựng pipeline chưa gửi request; một lần **subscribe** sẽ kích hoạt HTTP exchange, và subscribe lại có thể gửi **một request mới**. Khi trả publisher từ WebFlux controller/handler, framework là thành phần subscribe để tạo HTTP response cho người gọi.

```mermaid
sequenceDiagram
    participant U as WebFlux subscriber
    participant P as Reactor pipeline
    participant W as WebClient / connector
    participant S as HTTP upstream
    U->>P: subscribe
    P->>W: bắt đầu HTTP exchange
    W->>S: HTTP request
    S-->>W: headers và body
    W-->>P: onNext / onComplete hoặc onError
    P-->>U: kết quả / lỗi
    opt downstream ngừng cần dữ liệu
        U->>P: cancel()
        P->>W: hủy upstream
        W-->>S: cố gắng dừng trao đổi I/O
    end
```

| Tình huống | Tín hiệu | Ý nghĩa |
|---|---|---|
| Kết thúc thành công | `onComplete` (có thể sau `onNext`) | Publisher hoàn tất; `Mono.empty()` có thể không phát giá trị. |
| Kết thúc lỗi | `onError(Throwable)` | Subscriber nhận lỗi, ví dụ transport reset hoặc WebClient ánh xạ HTTP 503 thành exception. |
| Bị hủy | `Subscription.cancel()` | Yêu cầu upstream ngừng phát; **không phải** một `onError`/`onComplete` gửi về downstream. |

**Không tạo subscription lồng nhau trong request handler.**

```java
// Sai: HTTP call phía trong không còn thuộc lifecycle của response.
public Mono<String> wrong(String id) {
    webClient.get().uri("/orders/{id}", id)
            .retrieve().bodyToMono(String.class)
            .subscribe(value -> save(value));

    return Mono.just("ok");
}

// Đúng: compose và trả một publisher để WebFlux quản lý.
public Mono<String> right(String id) {
    return webClient.get().uri("/orders/{id}", id)
            .retrieve().bodyToMono(String.class)
            .map(value -> "order=" + value);
}
```

`save` là hàm minh họa. Nếu business thực sự cần xử lý background bền vững, hãy dùng queue/job riêng, correlation metadata, retry và trạng thái riêng; `subscribe()` fire-and-forget không tự là một job đáng tin cậy.

## 3. Cancellation: hủy việc không còn cần thiết

Cancellation xảy ra khi downstream chủ động `cancel`, khi `take(n)` đã nhận đủ phần tử, khi `timeout` hủy nguồn đang chờ hoặc khi một pipeline cấp cao bị hủy. WebFlux cũng có thể hủy request publisher khi kết nối phía người gọi kết thúc, nhưng thời điểm phát hiện disconnect tùy connector và trạng thái I/O: **không bảo đảm mọi disconnect được phát hiện ngay**.

```mermaid
flowchart TD
    A[Subscriber] --> B{Kết thúc kiểu gì?}
    B -->|Hoàn tất| C[onComplete]
    B -->|Lỗi| D[onError]
    B -->|Hủy| E[Subscription.cancel]
    E --> F[Operator truyền cancel lên nguồn]
    F --> G[WebClient / connector cố gắng hủy HTTP]
    G --> H[Giải phóng body / connection theo trạng thái]
    G --> I[Server có thể đã xử lý request]
```

**Điểm sống còn:** Hủy HTTP ở client không bảo đảm request chưa tới server, không rollback transaction và không ngăn side effect xảy ra trước đó. Một `POST /payments` có thể đã được xử lý khi caller timeout. Retry phải dựa vào **idempotency key được server hỗ trợ** hoặc cơ chế tra cứu/đối soát, không dựa trên việc client chưa nhận response.

### 3.1. Quan sát `cancel` và `doFinally`

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<Long> source = Flux.interval(Duration.ofMillis(100))
        .doOnCancel(() -> System.out.println("cancel requested"))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                System.out.println("subscription cancelled");
            } else {
                System.out.println("terminal signal: " + signal);
            }
        });

// Chỉ minh họa tại biên tự quản lý subscription.
var disposable = source.subscribe(System.out::println);
disposable.dispose();
```

`doOnCancel` báo khi subscription ở vị trí đó được hủy. `doFinally` có thể quan sát `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL` và rất phù hợp để ghi metric kết thúc. Không suy ra từ callback rằng socket chắc chắn đã đóng hoặc server đã hủy nghiệp vụ. Không thực hiện file I/O blocking/tác vụ nặng trong callback có thể chạy trên thread I/O.

### 3.2. `timeout`: nguồn thấy CANCEL, người gọi nhận lỗi

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<OrderDto> guarded = webClient.get()
        .uri("/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .doFinally(sig -> System.out.println("source: " + sig))
        .timeout(Duration.ofSeconds(2))
        .doFinally(sig -> System.out.println("caller: " + sig));
```

Nếu đã quá hai giây mà nguồn chưa hoàn tất, operator `timeout` **hủy upstream** và phát `java.util.concurrent.TimeoutException` xuống downstream. Do vị trí operator, `doFinally` trước `timeout` có thể thấy `CANCEL`, còn `doFinally` sau `timeout` có thể thấy `ON_ERROR`. Đây là hai điểm quan sát của cùng một sự kiện, không phải hai lỗi HTTP độc lập.

Lỗi timeout phải được phân loại riêng với HTTP 408/503: khi `retrieve()` nhận HTTP 503, có **status HTTP**; khi nguồn timeout trước lúc nhận response, có thể không có status. `onErrorResume(TimeoutException.class, e -> Mono.empty())` sẽ che lỗi thành kết quả rỗng — chỉ nên dùng nếu hợp đồng thực sự cho phép.

### 3.3. Cancel không đồng nghĩa `Thread.interrupt()`

`Subscription.cancel()` là giao thức Reactive Streams, không yêu cầu interrupt một Java thread cụ thể. Với Reactor Netty, hủy thông thường lan đến HTTP exchange nhưng hành vi socket/HTTP/2 stream phụ thuộc thời điểm và connector. Việc bọc một tác vụ blocking vào `Mono.fromCallable(...)` cũng không đảm bảo I/O bên trong ngắt tức thì khi cancel.

Giữ các khái niệm riêng: cancel reactive, timeout reactive, timeout socket, hủy task qua `Future.cancel(true)` và server-side cancellation không có cùng hợp đồng.

## 4. Reactor Context là gì?

Reactive pipeline có thể chuyển thread qua `publishOn`, `subscribeOn`, non-blocking event loop hoặc callback bất đồng bộ. Vì vậy một giá trị lưu trong Java `ThreadLocal` hoặc SLF4J MDC **không tự** theo đúng request từ đầu đến cuối.

**Reactor Context** là bộ key/value bất biến gắn với **subscription**, không gắn với thread. `ContextView` là giao diện chỉ đọc, `Context` cung cấp các phép tạo/cập nhật bất biến như `put`.

| API | Ý nghĩa |
|---|---|
| `Context.of(key, value)` | Tạo context chứa metadata. |
| `contextWrite(...)` | Đưa metadata vào context mà các operator **upstream** có thể đọc. |
| `Mono.deferContextual(ctx -> ...)` | Đọc context ở **thời điểm subscribe**, không phải lúc dựng publisher. |
| `ctx.get(...)` | Lấy giá trị bắt buộc; nếu key vắng có thể ném lỗi. |
| `ctx.getOrDefault(...)` | Đọc có giá trị mặc định khi metadata có thể vắng. |

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> flow = Mono.deferContextual(ctx ->
        Mono.just(ctx.<String>get("correlationId")))
        .contextWrite(Context.of("correlationId", "req-42"));

// Chỉ trong ví dụ chạy tại biên imperative, không block event-loop WebFlux:
String correlationId = flow.block(); // req-42
```

**Chiều lan truyền dễ nhầm:** Context được chuyển theo hướng *subscription từ downstream lên upstream*. `contextWrite` không phải lệnh gán biến global hay `ThreadLocal` cho các dòng Java đứng phía sau nó.

```mermaid
flowchart BT
    A[Subscriber] --> B[contextWrite: put correlationId]
    B --> C[Publisher upstream]
    C --> D[deferContextual: đọc correlationId]
```

### 4.1. Context vẫn đi theo subscription khi chuyển scheduler

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.context.Context;

Mono<String> flow = Mono.just("work")
        .publishOn(Schedulers.boundedElastic())
        .flatMap(ignored -> Mono.deferContextual(ctx ->
                Mono.just(ctx.<String>get("correlationId"))))
        .contextWrite(Context.of("correlationId", "req-42"));
```

`deferContextual` vẫn đọc được `req-42`, vì đây là metadata của subscription, không phải thread. Hai requests có thể chia cùng event-loop thread nhưng vẫn có context độc lập. Ngược lại, nếu bạn gọi `subscribe()` để tạo một subscription riêng hoặc gửi công việc ra queue/CompletableFuture độc lập, context không tự bước qua ranh giới đó.

### 4.2. Đừng coi Context là kho dữ liệu toàn cục

- `Context` bất biến theo các thao tác tạo mới: `put` trả context mới.
- Context nên chứa **metadata nhỏ**, ví dụ correlation ID, tenant identifier đã được đánh giá, hoặc object chuyên biệt phục vụ reactive chain. Không đặt response body lớn hay secret nhạy cảm vào Context một cách tùy tiện.
- Khi nhiều `contextWrite` sửa cùng một key, thứ tự operator quyết định giá trị mà nguồn nhìn thấy. Nên có một điểm thiết lập metadata request rõ ràng.
- Context không tự trở thành HTTP header. Cần bước chuyển đổi có kiểm soát trước khi gọi downstream.

## 5. Truyền correlation ID từ WebFlux qua WebClient

Ví dụ API gateway nhận `GET /orders/{id}` với `X-Correlation-ID` và cần truyền ID đó cho **Orders API được cho phép**. Thiết kế có ba bước: kiểm tra header inbound, gắn Context, đọc Context trong filter ở lần subscribe.

### 5.1. Định nghĩa key dùng thống nhất

```java
public final class ReactiveKeys {
    private ReactiveKeys() {}

    public static final String CORRELATION_ID = "correlationId";
}
```

Dùng cùng key trong handler và filter. Có thể chọn object key/type riêng nếu nhiều thư viện dùng Context và nguy cơ trùng key.

### 5.2. ExchangeFilterFunction đọc context lúc subscribe

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
public class PartnerWebClientConfig {

    @Bean
    WebClient partnerWebClient(WebClient.Builder builder) {
        ExchangeFilterFunction correlationFilter = (request, next) ->
                Mono.deferContextual(ctx -> {
                    String cid = ctx.getOrDefault(
                            ReactiveKeys.CORRELATION_ID, "");

                    ClientRequest.Builder outgoing =
                            ClientRequest.from(request);
                    if (!cid.isBlank()) {
                        outgoing.headers(headers ->
                                headers.set("X-Correlation-ID", cid));
                    }
                    return next.exchange(outgoing.build());
                });

        return builder
                .baseUrl("https://partner.example.com")
                .filter(correlationFilter)
                .build();
    }
}
```

**Vì sao `Mono.deferContextual`?** Nếu cố đọc `ThreadLocal` hoặc context ngay khi tạo bean, bạn không có Context riêng của subscription đang được thực thi. Lời gọi `next.exchange(...)` giữ HTTP exchange trong pipeline hiện tại; **không gọi `subscribe()` trong filter**.

`ClientRequest.from(...)` tạo builder mới, không sửa request bất biến ban đầu. `headers.set(...)` đặt một giá trị header, tránh tích lũy ID qua nhiều interceptor.

**Bảo mật:** Filter này chỉ nên được áp dụng trên client có base URL/host được allowlist. Không lấy mọi key trong Context rồi xuất hết thành headers, đặc biệt access token, cookie hay security object. Correlation ID inbound không đáng tin tuyệt đối; kiểm tra ký tự/chiều dài để tránh injection vào log/headers.

### 5.3. Gateway trả publisher và handler gắn Context

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
public final class OrderGateway {
    private final WebClient client;

    public record OrderDto(String id, String state) {}

    public OrderGateway(@Qualifier("partnerWebClient") WebClient client) {
        this.client = client;
    }

    public Mono<OrderDto> getOrder(String id) {
        return client.get()
                .uri("/orders/{id}", id)
                .retrieve()
                .bodyToMono(OrderDto.class);
    }
}
```

```java
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.server.ServerRequest;
import org.springframework.web.reactive.function.server.ServerResponse;
import reactor.core.publisher.Mono;

public final class OrderHandler {
    private final OrderGateway gateway;

    public OrderHandler(OrderGateway gateway) {
        this.gateway = gateway;
    }

    public Mono<ServerResponse> getOrder(ServerRequest request) {
        String incoming =
                request.headers().firstHeader("X-Correlation-ID");

        String cid = incoming != null
                && incoming.matches("[A-Za-z0-9_-]{1,64}")
                ? incoming : UUID.randomUUID().toString();

        return gateway.getOrder(request.pathVariable("id"))
                .flatMap(order -> ServerResponse.ok()
                        .contentType(MediaType.APPLICATION_JSON)
                        .bodyValue(order))
                .contextWrite(ctx -> ctx.put(
                        ReactiveKeys.CORRELATION_ID, cid));
    }
}
```

`contextWrite` nằm ở **downstream** của gateway, nên filter nằm ở upstream có thể đọc ID khi WebFlux subscribe vào publisher trả về. Ở ứng dụng lớn, có thể đưa việc tạo/kiểm tra ID vào `WebFilter` hoặc instrumentation chung; ví dụ chỉ rõ vị trí truyền Context.

Khi thực hiện nhiều HTTP call qua `Mono.zip(...)`/`flatMap(...)` trong cùng chain, chúng có thể nhận cùng correlation ID qua Context nếu được compose đúng. Không tự subscribe riêng từng call rồi mong context tự lan truyền.

## 6. MDC, tracing và Reactor Context không giống nhau

| Cơ chế | Phạm vi | Ghi chú |
|---|---|---|
| Reactor Context | Theo subscription | Metadata theo request giữa các Reactor operators. |
| MDC / `ThreadLocal` | Theo thread hiện tại | Để thêm thông tin vào log đang chạy trên thread đó. |
| Distributed tracing (W3C `traceparent`) | Liên tiến trình | Trace/span ID và context được truyền qua HTTP headers theo công cụ instrumentation. |

**Không coi X-Correlation-ID là thay thế hoàn chỉnh cho tracing.** Khi hệ thống đã có Spring Boot Micrometer Observation/Tracing, ưu tiên builder/instrumentation do Boot cung cấp và kiểm tra trace headers thật. Correlation header tùy biến chỉ bổ sung theo hợp đồng giữa các dịch vụ.

Ví dụ đưa giá trị từ signal context vào MDC **chỉ trong một câu log**, không rò sang callback khác trên event loop:

```java
import org.slf4j.MDC;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import reactor.core.publisher.Mono;

public final class ContextLogger {
    private static final Logger LOG =
            LoggerFactory.getLogger(ContextLogger.class);

    public static <T> Mono<T> attachLog(Mono<T> source) {
        return source.doOnEach(signal -> {
            if (signal.isOnNext() || signal.isOnError()) {
                String cid = signal.getContextView()
                        .getOrDefault(ReactiveKeys.CORRELATION_ID, "unknown");

                try (MDC.MDCCloseable ignored =
                             MDC.putCloseable("correlationId", cid)) {
                    LOG.info("Reactive signal: {}", signal.getType());
                }
            }
        });
    }
}
```

`try`-with-resources dọn MDC sau lệnh log. Không đặt `MDC.put(...)` trong `doOnSubscribe` rồi hy vọng giữ nguyên qua `publishOn`. Micrometer Context Propagation và các hooks automatic propagation của Reactor có thể giúp khi đăng ký đúng `ThreadLocalAccessor` và bật/cấu hình cho phiên bản đang dùng; **không mặc định mọi ThreadLocal sẽ được truyền tự động**.

Nếu cần thông tin xác thực, dùng Spring Security reactive APIs (như `ReactiveSecurityContextHolder`) phù hợp. Không tự gửi authentication object/credentials trong Context sang downstream không được phép. Với queue, callback `CompletableFuture` hoặc tác vụ chạy ở executor độc lập, hãy truyền context tối thiểu theo tham số/message headers hay bridge đã cấu hình.


## 7. Timeout, retry và cancellation phải dùng chung một ngân sách

Một pipeline HTTP có thể được tạo lại bởi `retryWhen`. Với một WebClient request thông thường, **resubscribe có thể tạo HTTP exchange mới**. Do đó, retry không chỉ là “thử đọc kết quả lần nữa”; nó có thể làm upstream thực hiện nghiệp vụ lần nữa.

| Tình huống | Có nên retry? | Điều kiện |
|---|---|---|
| GET nhận HTTP 503 hoặc 429 | Có thể | Có giới hạn attempt, backoff/jitter, tôn trọng `Retry-After` khi phù hợp, còn deadline. |
| GET gặp lỗi kết nối tạm thời | Có thể | Đánh giá nguyên nhân, hạn mức và khả năng upstream phục hồi. |
| HTTP 400, 401, 403 | Thông thường không | Sửa input, token/scope; tránh retry vô hạn. |
| TLS certificate không tin cậy | Không retry mù quáng | Sửa truststore/chứng chỉ/hostname verification. |
| POST tạo giao dịch mất response | Không theo mặc định | Chỉ khi upstream hỗ trợ idempotency/reconciliation và body có thể phát lại. |
| Downstream đã hủy subscription | Không | Tôn trọng cancellation, không tạo subscription độc lập để tiếp tục. |

### 7.1. Ví dụ retry có điều kiện cho GET

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class ReadOnlyItemClient {
    private final WebClient client;

    public ReadOnlyItemClient(WebClient client) {
        this.client = client;
    }

    public Mono<String> fetch(String id) {
        return client.get()
                .uri("/items/{id}", id)
                .retrieve()
                .bodyToMono(String.class)
                .retryWhen(Retry.backoff(2, Duration.ofMillis(150))
                        .filter(ReadOnlyItemClient::isTemporaryStatus))
                .timeout(Duration.ofSeconds(4));
    }

    private static boolean isTemporaryStatus(Throwable error) {
        if (error instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 429 || status == 503;
        }
        return false;
    }
}
```

`Retry.backoff(2, ...)` cho phép **tối đa hai lần retry sau lần đầu**, tức tối đa **ba HTTP attempts**. `timeout(4s)` đặt **ngoài** `retryWhen` tạo thời gian chờ tối đa cho toàn bộ chain, kể cả attempt/backoff, kể từ khi subscribe. Nếu đặt timeout bên trong retry, nó có thể tạo deadline riêng **cho mỗi attempt**, làm tổng thời gian dài hơn dự kiến.

Đây là ví dụ học thuật có chủ đích: chưa đọc `Retry-After`, chưa áp dụng jitter/giới hạn rate chung cho cả cụm instance và chưa phân biệt lỗi mạng từng loại. Trong production, phải có deadline nghiệp vụ, backoff có giới hạn, chính sách cân nhắc `Retry-After` và concurrency/bulkhead.

**Hủy khi đang backoff:** Nếu chain đang chờ retry mà downstream hủy nó, Reactor sẽ hủy subscription và lịch backoff tương ứng theo cơ chế operator thông thường. Không tự tạo retry bằng `subscribe()` hoặc timer rời rạc vì những attempt này không còn chịu sự hủy của request ban đầu.

### 7.2. `timeout` và fallback có thể làm mất ý nghĩa lỗi

```java
Mono<OrderGateway.OrderDto> flow = gateway.getOrder("42")
        .timeout(Duration.ofSeconds(2))
        .onErrorResume(java.util.concurrent.TimeoutException.class,
                error -> Mono.empty());
```

Đoạn này sẽ biến timeout thành **kết quả rỗng**. Nếu hợp đồng API phân biệt “order không tồn tại” (404) với “không gọi được upstream” (timeout), fallback rỗng là không phù hợp. Thay vào đó, ánh xạ thành lỗi có metadata an toàn, ghi metric timeout và trả status cho caller theo hợp đồng, không báo thành công giả.

### 7.3. Cancellation không thay thế request timeout của transport

- **Connect timeout** bảo vệ việc mở kết nối mới.
- **Response/read timeout** bảo vệ thao tác phản hồi/I/O theo semantics của connector.
- **Reactive `timeout(Duration)`** giới hạn thời gian một đoạn publisher tại vị trí operator.
- **Deadline nghiệp vụ** tính cả chờ pool, connect/TLS, gửi body, nhận body, parsing, retry và các bước công việc khác.

Ví dụ một upstream gửi mỗi giây một chunk rất nhỏ có thể không vi phạm một read-timeout tính cho từng giai đoạn I/O, nhưng một download 100 MiB có thể kéo dài quá lâu. Cần deadline end-to-end và chính sách xử lý body/concurrency để tránh giữ tài nguyên vô hạn.

## 8. Transport, connection pool và hủy HTTP thực tế

`WebClient` dùng `ClientHttpConnector`. Reactor Netty là một lựa chọn phổ biến trong Spring WebFlux; không sử dụng `HttpComponentsClientHttpRequestFactory` của `RestClient`/`RestTemplate` blocking để cấu hình `WebClient`.

Một ví dụ tường minh với Reactor Netty:

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class PartnerTransportConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider partnerPool() {
        return ConnectionProvider.builder("partner-pool")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .build();
    }

    @Bean
    WebClient partnerNetworkClient(
            WebClient.Builder bootBuilder, ConnectionProvider partnerPool) {

        HttpClient httpClient = HttpClient.create(partnerPool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
                .responseTimeout(Duration.ofSeconds(5));

        return bootBuilder
                .baseUrl("https://partner.example.com")
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .build();
    }
}
```

| Thiết lập | Ý nghĩa | Không bảo đảm |
|---|---|---|
| `maxConnections(40)` | Giới hạn connection trong pool này | Không tự giới hạn mọi công việc đang chờ ở tầng service. |
| `pendingAcquireTimeout(1s)` | Giới hạn chờ mượn connection khi pool bận | Không phải thời gian server xử lý request. |
| `CONNECT_TIMEOUT_MILLIS` | Giới hạn TCP connect cho kết nối mới | Không bao trùm mọi giai đoạn DNS/TLS/body/retry. |
| `responseTimeout(5s)` | Timeout phản hồi/I/O theo Reactor Netty | Không phải deadline tổng cho retry và toàn bộ pipeline. |
| Reactor `timeout(...)` | Giới hạn thời gian publisher tại vị trí đặt operator | Không rollback thao tác phía upstream. |

**Vòng đời:** Pool do ứng dụng tạo cần được dispose khi shutdown; không đóng sau mỗi request. Khi bạn cung cấp `clientConnector` tường minh, nó có thể **thay thế connector do Spring Boot quản lý**, nên phải chủ động kiểm tra TLS, proxy, mTLS, observation và resource sharing mà hệ thống đang cần. Dùng `WebClient.Builder` do Boot cung cấp vẫn giúp giữ những customizer tương thích, nhưng không có nghĩa connector tự kế thừa toàn bộ cấu hình đã bị ghi đè.

**Tách nguồn lực:** Stream download chậm không nên chiếm hết connection/pending requests dành cho endpoint giao dịch nhạy thời gian. Cân nhắc client/pool riêng theo upstream và **giới hạn số call đồng thời** ở tầng ứng dụng, không chỉ tăng max connections.

### 8.1. Sau cancel, connection có được trả về pool?

Reactor Netty sẽ xử lý việc kết thúc HTTP exchange/response theo trạng thái thực tế. Tùy vị trí cancel, HTTP version và body đã nhận, connection có thể được trả lại pool, bị đóng, hoặc HTTP/2 stream có thể bị reset. **Không áp đặt kỳ vọng rằng cancel luôn làm socket đóng ngay**. Cần quan sát leased/idle/pending, connection reuse và server disconnect trong integration test.

Nếu ứng dụng tự xử lý `ClientResponse` hoặc `DataBuffer`, đảm bảo body được tiêu thụ/giải phóng đúng hợp đồng. `exchangeToMono`/`exchangeToFlux` hữu ích khi cần status-dependent body handling; tránh giữ response body không tiêu thụ hoặc đưa pooled buffer sang một vòng đời không được quản lý. Với xử lý `DataBuffer` thủ công, chú ý `DataBufferUtils.release` khi bạn sở hữu buffer, kể cả khi chain bị cancel hoặc lỗi.

## 9. Truyền context an toàn khi có stream, job ngoài Reactor và tracing

### 9.1. Gắn context cho nhiều HTTP call song song

```java
Mono<String> combined = Mono.zip(
                inventoryClient.fetch("item-1"),
                pricingClient.fetch("item-1"))
        .map(tuple -> "inventory=" + tuple.getT1()
                + ", price=" + tuple.getT2())
        .contextWrite(ctx -> ctx.put(
                ReactiveKeys.CORRELATION_ID, "req-42"));
```

Khi các client trả publisher và đều đọc Context trong cùng chain, metadata đặt ở downstream có thể đi tới các nhánh thuộc `zip`. Điều kiện là **không gọi `subscribe()` riêng** cho một nhánh hoặc khởi chạy task ngoài chain. Các biến `inventoryClient`/`pricingClient` biểu thị gateway ví dụ có method `fetch` trả `Mono<String>`.

### 9.2. Bắt đầu một subscription mới không tự kế thừa Context cũ

```java
// Sai: tạo một HTTP call phụ bên trong onNext.
return gateway.getOrder("42")
        .doOnNext(order ->
                auditClient.send(order).subscribe())
        .then();
```

Nếu audit là **bước nghiệp vụ phải kết thúc trước khi trả response**, hãy compose:

```java
return gateway.getOrder("42")
        .flatMap(order -> auditClient.send(order))
        .then();
```

Ở đây giả định `auditClient.send(order)` trả `Mono<?>`. Khi dùng `flatMap`, subscription cùng chuỗi quản lý lỗi, cancellation và Reactor Context xuyên suốt. Nếu audit phải chạy bất chấp request bị hủy, cần kiến trúc job/queue bền vững riêng, metadata và retry riêng, không dùng `subscribe()` tùy tiện trong handler.

### 9.3. Tách trace metadata và dữ liệu nhạy cảm

- Correlation ID chỉ là metadata của request, không phải bằng chứng xác thực.
- SecurityContext và Bearer token không nên được sao chép vào mọi outgoing header. Chỉ dùng token được cho phép đối với host đích và phạm vi quyền phù hợp.
- Nếu hệ thống đã bật Micrometer tracing, hãy kiểm chứng traceparent/baggage qua HTTP thật thay vì tự định nghĩa một bộ trace headers có thể mâu thuẫn.
- MDC trên event-loop thread có thể lẫn dữ liệu giữa các request nếu không được dọn sau callback; không sử dụng `MDC.put` đơn thuần trên một pipeline nhiều scheduler rồi hy vọng giá trị tồn tại đúng suốt request.
- Khi gửi công việc ra message broker hoặc callback ngoài Reactor, quyết định **metadata nào được phép chuyển qua** và truyền tường minh qua message/request thay vì đưa cả `Context` vào cấu trúc dữ liệu bên ngoài.

## 10. Kiểm thử bằng StepVerifier

Thư viện `reactor-test` cung cấp `StepVerifier` để kiểm tra reactive signals. Những test này tập trung vào semantics của Reactor, không tự xác minh socket hay TLS.

### 10.1. Context sống qua `publishOn`

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class ContextPropagationTest {

    @Test
    void contextSurvivesThreadSwitch() {
        Mono<String> flow = Mono.just("work")
                .publishOn(Schedulers.boundedElastic())
                .flatMap(ignored -> Mono.deferContextual(ctx ->
                        Mono.just(ctx.<String>get("correlationId"))))
                .contextWrite(Context.of("correlationId", "req-42"));

        StepVerifier.create(flow)
                .expectNext("req-42")
                .verifyComplete();
    }
}
```

Có thể biến thể test thành hai subscription với ID khác nhau để chứng minh không dùng static mutable state làm nguồn metadata. Nếu key vắng, `ctx.get(...)` có thể báo lỗi; muốn có fallback thì dùng `getOrDefault(...)`.

### 10.2. Kiểm chứng cancel đến được nguồn

```java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CancellationTest {

    @Test
    void cancelPropagatesUpstream() {
        AtomicReference<SignalType> observed = new AtomicReference<>();

        Flux<String> source = Flux.<String>never()
                .doFinally(observed::set);

        StepVerifier.create(source)
                .thenCancel()
                .verify();

        assertEquals(SignalType.CANCEL, observed.get());
    }
}
```

`Flux.never()` không tự phát tín hiệu kết thúc, nên test chủ động cancel mà không phải dùng `Thread.sleep` hoặc đợi một server chậm. Test này xác nhận **Reactor cancellation tại nguồn**; nó chưa chứng minh network connector giải phóng connection, vì không có HTTP request nào được tạo.

### 10.3. Kiểm thử WebClient filter và context header

Dùng một fake `ExchangeFunction` (không thực hiện mạng) hoặc local HTTP server để kiểm tra filter `Mono.deferContextual`:

1. Gắn filter từ mục 5 vào WebClient.
2. Trả một `Mono` từ `retrieve().bodyToMono(...)`; đặt `contextWrite(Context.of(CORRELATION_ID, "req-42"))` ở cuối chain.
3. Kiểm tra request outbound có đúng **một** `X-Correlation-ID: req-42`.
4. Subscribe thêm lần nữa với ID `req-43` và xác nhận không bị rò `req-42`.
5. Thử trường hợp không có key hoặc correlation ID không hợp lệ ở inbound, đảm bảo filter chỉ gửi dữ liệu đã được kiểm tra.

Fake exchange kiểm chứng logic Context/header. Nhưng không thể đo connection pooling, TLS hoặc socket cancellation; cần test qua network thật.

## 11. Integration test: hủy khi HTTP body đang streaming

Tạo HTTP server local bằng WireMock, MockWebServer hoặc Reactor Netty server để điều khiển response. Endpoint test phát headers `200` và từng phần body mỗi 200 ms; một endpoint khác chỉ trả lỗi sau vài giây.

| Kịch bản | Kỳ vọng |
|---|---|
| GET JSON trả 200 | Body đúng, `ON_COMPLETE` và correlation ID đi đúng tới server. |
| Server trả 404/503 | `WebClientResponseException` có status; không nhầm với lỗi DNS/TLS. |
| Server không trả headers | Timeout tạo lỗi phù hợp; upstream bị cancel theo chain. |
| SSE/body nhiều phần, downstream chỉ cần phần tử đầu | `take(1)` hoặc cancel không còn nhận dữ liệu mới; transport xử lý dừng đúng vòng đời. |
| Server ngắt kết nối giữa body | Lỗi đọc/decoder được quan sát; không công bố dữ liệu tải dở là thành công. |
| Caller hủy POST sau khi server đã commit | Không retry mù quáng; có idempotency/reconciliation. |
| Hai request đồng thời khác correlation ID | Không lẫn ID giữa context/MDC/log hoặc header. |
| Hủy khi đang chờ retry/backoff | Không có attempt mới sau khi cancel. |
| 100 request với pool giới hạn | Đo pending, timeout acquire, connections, thread/event-loop pressure. |
| SSL handshake thất bại | Lỗi TLS được phân loại riêng, không giả HTTP 503. |
| Hủy download rồi gọi API khác ngay | Pool không bị giữ connection/buffer vô hạn. |

**Lưu ý:** Nếu WebFlux handler phụ thuộc việc phát hiện client disconnect, đừng viết test phụ thuộc vào việc TCP teardown luôn lập tức chuyển thành cancellation. Thời điểm phát hiện phụ thuộc connector, response streaming và trạng thái socket. Đo state/metric theo khoảng thời gian được thiết kế và đảm bảo cleanup hợp đồng.

### 11.1. Gợi ý một bài test thực tế

- Dùng HTTP test server phát một body lớn theo chunk.
- WebClient trả `Flux<String>` hoặc `Flux<DataBuffer>`; nếu dùng `DataBuffer` trực tiếp, quản lý release đúng.
- Chỉ lấy một số phần tử đầu qua `take(n)` rồi kết thúc subscription.
- Kiểm tra `doFinally`, active connections, pending-acquire, và một request mới vẫn có thể được phục vụ.
- Lặp lại khi server chậm headers, ngắt socket, trả 503; kiểm tra số attempts và timeout.
- Nếu triển khai cơ chế download ra file, đảm bảo file `.part` bị dọn sau cancel.

## 12. Quan sát và bảo mật

Một HTTP client reactive tin cậy cần ghi nhận nhiều loại kết thúc, không coi cancellation là lỗi server.

| Metric/trace | Giá trị |
|---|---|
| `upstream`, HTTP method, route template | Phân loại theo dịch vụ; không dùng raw user ID làm metric label. |
| HTTP status 2xx/4xx/429/5xx | Tách server trả lỗi với lỗi mạng/timeout. |
| `onComplete`, `onError`, `cancel` | Thấy tỷ lệ kết thúc, lỗi và hủy thực tế. |
| Timeout của pipeline, response timeout, connection acquire timeout | Định vị giai đoạn chậm. |
| Retry attempts, reason, deadline remaining | Phát hiện retry storm hoặc request bị lặp. |
| Pool active/idle/pending, bytes sent/received | Phát hiện rò resource hoặc stream quá dài. |
| Correlation ID, trace/span ID | Ghép inbound với outbound, tránh log token/PII. |

Không log Authorization, cookie, passwords, nội dung response nhạy cảm hay raw query chứa secret. Correlation header do client truyền vào phải giới hạn độ dài/ký tự để tránh log injection. Khi ghi metric theo endpoint, dùng **route template** thay vì path chứa ID riêng lẻ.

## 13. Bài tập thực hành

**Bối cảnh:** Một gateway WebFlux xử lý `GET /orders/{id}`, gọi Orders API và trả JSON. Thời gian đáp ứng toàn tác vụ tối đa **2 giây**. Caller đôi khi ngắt kết nối, Orders API có thể trả 503 hoặc stream chậm. Gateway cũng gọi `POST /payments`, trong đó không thể rollback chỉ nhờ cancel.

**Yêu cầu:**

1. Dùng `WebClient.Builder` do Spring Boot cung cấp tạo client theo upstream; filter đọc Context tại subscribe và gửi `X-Correlation-ID` tới host được allowlist.
2. Tạo `WebFilter`/handler đọc, validate hoặc generate correlation ID, dùng `contextWrite` đặt Context cho toàn bộ chain.
3. Gateway trả `Mono<OrderDto>`, **không tự `subscribe()` hoặc `block()` trong WebFlux handler**.
4. Có tổng timeout 2 giây, giới hạn pool/concurrency và retry GET có điều kiện; đặt ngưỡng attempts và backoff phù hợp.
5. Giải thích `doFinally(CANCEL)` trước timeout khác `doFinally(ON_ERROR)` sau timeout trong cùng trường hợp như thế nào.
6. Với payment POST, thiết kế idempotency key được server hỗ trợ hoặc đối soát; không retry chỉ vì caller hủy.
7. Viết `StepVerifier` test Context qua `publishOn` và cancel tại nguồn; test filter với hai correlation ID không rò nhau.
8. Viết local network test cho body chunked, slow headers, 503, disconnect và pool saturation; quan sát cleanup các connection và buffer.

**Tiêu chí đạt:** Context đúng subscription, header đúng host, không có HTTP job mồ côi, cancellation không bị hiểu là rollback, timeout/retry có ngân sách, telemetry phân biệt cancel/lỗi/timeout và test thực tế chứng minh tài nguyên được giải phóng.

## 14. Các sai lầm cần tránh và tổng kết

- **Gọi `subscribe()` trong controller hoặc filter:** Tạo subscription khác, có thể mất liên hệ cancellation/context.
- **Dùng một `ThreadLocal` làm ngữ cảnh request duy nhất:** Reactive chain có thể đổi thread.
- **Hiểu `contextWrite` lan từ trên xuống dưới:** Context được cấp theo hướng subscribe từ downstream lên upstream.
- **Đọc Context khi build bean:** Context riêng của request chưa tồn tại; phải `deferContextual` khi subscribe.
- **Coi cancel là exception trả downstream:** `cancel` không tự gửi `onError`; `timeout` mới vừa cancel upstream vừa phát lỗi.
- **Coi hủy POST là rollback:** Server có thể đã thực hiện tác dụng phụ; phải có idempotency/đối soát.
- **Retry không giới hạn hoặc retry sau khi downstream đã cancel:** Tăng tải và tạo side effect trùng.
- **Chỉ đặt timeout mỗi attempt:** Nhiều attempt/backoff có thể vượt tổng deadline.
- **Đẩy toàn bộ Context ra HTTP headers:** Lộ token/metadata không được phép.
- **Không giải phóng buffer khi cancel:** Có nguy cơ leak pooled memory trong code streaming tùy biến.
- **Dùng test Reactor để kết luận socket đã đóng:** Cần integration test HTTP network thật.
- **Block event loop bằng `block()` hoặc I/O đồng bộ:** Tăng latency và gây nghẽn các request khác.

**Ghi nhớ:** `WebClient` thực thi request trong một reactive subscription. Cancellation được truyền lên nguồn để ngừng công việc không còn cần thiết, nhưng **không bảo đảm upstream chưa xử lý**. `Reactor Context` gắn theo subscription và nên được đọc bằng `deferContextual`; filter là nơi chuyển metadata được phép ra HTTP headers. Timeout, retry, pool, quản lý body và kiểm thử mạng bất thường quyết định client có thực sự tin cậy hay không.

**Tự kiểm tra:** Vì sao `Context` vẫn truy cập được qua `publishOn` nhưng MDC có thể mất? `timeout` khiến operator phía upstream và downstream quan sát tín hiệu gì? Vì sao resubscribe do `retryWhen` có thể tạo HTTP request thứ hai? Khi hủy `POST /payments` lúc đang chờ response, hệ thống dựa vào cơ chế nào để ngăn trừ tiền hai lần? Vì sao `StepVerifier` cancel test chưa đủ chứng minh không rò connection?
