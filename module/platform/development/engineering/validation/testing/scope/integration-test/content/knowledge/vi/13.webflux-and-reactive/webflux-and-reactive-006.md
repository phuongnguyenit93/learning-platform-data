# Reactor context và lan truyền thông tin qua các thành phần

## 1. Vì sao Reactor Context quan trọng trong integration test?

Một ứng dụng Spring WebFlux thường xử lý nhiều HTTP request đồng thời trên một số lượng nhỏ thread. Một request có thể đi từ `WebFilter` qua controller, service, repository R2DBC, `WebClient` rồi tới một phụ thuộc HTTP bên ngoài. Trong khi đó, nhiều phép xử lý được thực thi bất đồng bộ hoặc chuyển sang scheduler khác.

Nếu lưu `requestId` bằng `ThreadLocal` như trong chương trình servlet truyền thống rồi kỳ vọng các bước sau luôn đọc được cùng giá trị, kết quả có thể sai. Một operator có thể tiếp tục trên thread khác; ngược lại, nhiều request có thể lần lượt chạy trên cùng thread. Điều cần bảo toàn là **ngữ cảnh của từng luồng subscription**, không phải dữ liệu gắn cứng với thread.

Ví dụ, client gửi:

~~~http
GET /orders/ORD-123 HTTP/1.1
X-Request-ID: it-abc-123
~~~

Ứng dụng cần dùng `it-abc-123` để liên kết log, thêm header vào lời gọi HTTP đến Fulfillment API và ghi dấu tương quan trong thông điệp Kafka. Nếu test chỉ xác nhận response HTTP `200` mà không kiểm tra việc chuyển `requestId` qua các ranh giới, lỗi mất correlation ID vẫn có thể lọt qua CI.

Bài **“Reactor context và lan truyền thông tin qua các thành phần”** thuộc chương **WebFlux và reactive** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi mô-đun bao gồm kiểm thử tích hợp API, service, database, messaging và phụ thuộc bên ngoài với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

Sau bài học, bạn có thể:

1. Giải thích `Context`/`ContextView` của Reactor, tính bất biến và phạm vi gắn với subscription.
2. Đặt và đọc correlation ID qua `contextWrite` và `deferContextual` trong một pipeline.
3. Thiết kế `WebFilter` đưa ngữ cảnh vào luồng WebFlux và `WebClient` đưa correlation ID ra HTTP header.
4. Phân biệt Reactor Context, `ServerWebExchange`, Spring Security reactive context, MDC/`ThreadLocal` và metadata Kafka.
5. Kiểm tra context qua scheduler, error, cancellation, reactive transaction và ranh giới subscription mới.
6. Viết JUnit với `StepVerifier`, `WebTestClient` và stub HTTP; kết hợp R2DBC/PostgreSQL hoặc Kafka Testcontainers khi mục tiêu cần dependency thật.

## 2. Reactor Context là gì và không phải là gì?

`reactor.util.context.Context` là tập khóa–giá trị bất biến về mặt logic, gắn với **subscriber/subscription** trong chuỗi Reactor. Khi bạn viết `context.put(key, value)`, Reactor tạo một phiên bản context mới chứa giá trị; nó không sửa một bản global map dùng chung.

`ContextView` là giao diện chỉ đọc, phù hợp cho code cần lấy ngữ cảnh mà không chỉnh sửa nó. Trong Reactor hiện đại, có thể đọc bằng `Mono.deferContextual(contextView -> ...)` hoặc `Flux.deferContextual(...)`. Đây là cách tường minh để truy cập metadata ở thời điểm subscription.

| Cơ chế | Vòng đời | Dùng cho | Không tự làm được |
| --- | --- | --- | --- |
| Reactor `Context` | Theo subscription | Correlation ID, tracing metadata, reactive transaction/security context | Tự truyền ra HTTP/Kafka message khác |
| Java `ThreadLocal` | Theo thread | Tích hợp thư viện imperative, legacy MDC | Giữ đúng qua mọi scheduler/reactive boundary |
| `ServerWebExchange.getAttributes()` | Theo HTTP exchange | Dữ liệu gắn với request WebFlux | Tự trở thành Reactor Context cho mọi pipeline |
| HTTP header | Theo request/response trên mạng | Truyền metadata qua service boundary | Bảo vệ dữ liệu khỏi giả mạo nếu không có chính sách tin cậy |
| Kafka record header | Theo message | Truyền correlation/trace giữa producer và consumer | Giữ nguyên subscription context qua broker |
| Spring `ApplicationContext` | Theo application/test context | Bean, configuration, dependency injection | Lưu metadata riêng cho từng request an toàn |

**Không đưa dữ liệu nghiệp vụ lớn hoặc mutable fixture vào Reactor Context.** Nó phù hợp với thông tin phụ trợ nhỏ, ổn định: `requestId`, trace context, tenant đã được xác thực và metadata kiểm soát được. Việc nhét một đối tượng `ArrayList` có thể sửa vào context vẫn tạo nguy cơ rò trạng thái; tính bất biến của container không biến object được tham chiếu thành bất biến.

Cũng không dùng Reactor Context làm nơi thay thế cơ chế authorization. Một `X-User-ID` do client gửi không phải bằng chứng đã xác thực. Nếu cần security context, sử dụng Spring Security Reactive và cơ chế xác thực tin cậy của ứng dụng.

## 3. Điểm mấu chốt: Context đi cùng subscriber, không đi cùng thread

Reactor `Context` chủ yếu được truyền từ **subscriber phía downstream về phía upstream tại thời điểm subscribe**. Vì vậy, vị trí của `contextWrite` so với operator cần đọc context ảnh hưởng kết quả.

Ví dụ cơ bản:

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

static final String REQUEST_ID = "requestId";

Mono<String> requestIdMono =
    Mono.deferContextual(context ->
        Mono.just(context.getOrDefault(REQUEST_ID, "missing"))
    )
    .contextWrite(Context.of(REQUEST_ID, "it-123"));

// Khi subscribe: requestIdMono phát "it-123".
~~~

Ở đây:

- `Mono.deferContextual` trì hoãn việc đọc đến lúc subscription thực sự diễn ra.
- `contextWrite(...)` tạo context mà các operator **upstream** có thể nhìn thấy.
- Giá trị không phải biến static, không gắn với thread và không buộc phải được truyền thủ công qua mọi method signature.

### 3.1. Vị trí contextWrite không thể đặt tùy ý

~~~java
Mono<String> seen = Mono.just("ignored")
    .contextWrite(Context.of(REQUEST_ID, "only-upstream"))
    .flatMap(value ->
        Mono.deferContextual(ctx ->
            Mono.just(ctx.getOrDefault(REQUEST_ID, "missing"))
        )
    );

// flatMap ở phía downstream không đương nhiên thấy "only-upstream".
// Kết quả ở ví dụ này là "missing" nếu subscriber cuối không cấp context.
~~~

`contextWrite` tác động đến phần upstream của chính đoạn pipeline. Cách an toàn nhất là đặt nó tại **ranh giới đăng ký luồng**, ví dụ ở cuối chuỗi return của `WebFilter` hoặc ở ngoài phần xử lý event được tạo mới, rồi kiểm chứng bằng test thay vì suy luận theo thứ tự dòng code.

### 3.2. Đọc context tại thời điểm subscription

Không nên cố đọc ngữ cảnh bằng một biến global trong constructor của singleton service. Một singleton Spring có thể phục vụ hàng nghìn request. Thay vào đó:

~~~java
public Mono<String> currentRequestId() {
    return Mono.deferContextual(ctx ->
        Mono.just(ctx.getOrDefault(REQUEST_ID, "no-request-id"))
    );
}
~~~

Mỗi lần subscribe có thể thấy một context khác. Hai `StepVerifier` đăng ký cùng publisher với hai initial contexts khác nhau cần cho hai kết quả độc lập.

## 4. Minh họa hành trình correlation ID trong WebFlux

Giả sử service xử lý truy vấn đơn hàng bằng R2DBC và gọi HTTP Fulfillment API để biết trạng thái giao hàng. Sau đó một nghiệp vụ khác có thể phát sự kiện qua Kafka. Mục tiêu là correlation ID đi từ request đến đúng các thành phần liên quan.

~~~mermaid
sequenceDiagram
    actor Client
    participant F as WebFilter
    participant C as WebFlux Controller
    participant S as Reactive Service
    participant DB as PostgreSQL / R2DBC
    participant W as WebClient
    participant API as Fulfillment stub
    Client->>F: GET /orders/123, X-Request-ID=it-123
    F->>F: Kiểm tra / sinh requestId
    Note over F,S: Context[requestId]=it-123 trong cùng reactive subscription
    F->>C: Tiếp tục filter chain
    C->>S: findOrder(123)
    S->>DB: findById(123)
    DB-->>S: Order row
    S->>W: fetchDeliveryStatus(123)
    W->>API: HTTP GET, X-Request-ID=it-123
    API-->>W: JSON response
    W-->>S: delivery status
    S-->>C: OrderView
    C-->>Client: 200 + X-Request-ID=it-123
~~~

Quan sát sự khác biệt:

- Từ `WebFilter` sang service và `WebClient` **trong cùng chuỗi Reactor**, có thể dùng Reactor Context.
- Từ `WebClient` sang Fulfillment API **qua HTTP**, phải chủ động chuyển context thành header. Reactor Context không tự “bay” qua network.
- Từ producer sang Kafka hoặc từ broker đến consumer, phải chuyển thành **message header** và khôi phục context khi khởi tạo luồng xử lý mới.
- PostgreSQL không tự lưu request ID. Nếu audit record cần correlation ID, ứng dụng phải đưa nó vào trường dữ liệu hoặc cơ chế audit được thiết kế rõ.

## 5. WebFilter: chuẩn hóa và đặt request ID vào Reactor Context

`WebFilter` là điểm thích hợp để xử lý metadata xuất hiện tại web boundary. Ví dụ dưới đây dùng `X-Request-ID`, chỉ chấp nhận ký tự ASCII chữ/số, dấu chấm, gạch dưới và gạch ngang với độ dài tối đa 64, rồi tạo UUID nếu thiếu hoặc không hợp lệ.

~~~java
import java.util.UUID;

import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;

import reactor.core.publisher.Mono;

final class RequestContextKeys {
    static final String REQUEST_ID = "requestId";
    private RequestContextKeys() {}
}

@Component
public class RequestIdWebFilter implements WebFilter {

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        String inbound = exchange.getRequest()
            .getHeaders()
            .getFirst("X-Request-ID");

        String requestId =
            inbound != null
                && inbound.matches("[A-Za-z0-9._-]{1,64}")
                ? inbound
                : UUID.randomUUID().toString();

        exchange.getResponse()
            .getHeaders()
            .set("X-Request-ID", requestId);

        return chain.filter(exchange)
            .contextWrite(context ->
                context.put(RequestContextKeys.REQUEST_ID, requestId)
            );
    }
}
~~~

**Giải thích:**

1. `requestId` là biến local trong lời gọi `filter(...)`, không phải field mutable của singleton bean.
2. `contextWrite` được đặt trên publisher trả về bởi `chain.filter(exchange)`, để các operator upstream thuộc chuỗi xử lý request có thể truy cập giá trị.
3. Response header hỗ trợ client và log liên hệ cùng request; không chứng minh WebClient outbound đã chuyển header.
4. Regex chỉ giới hạn định dạng và độ dài. **Nó không biến ID do client cung cấp thành thông tin đáng tin cậy về danh tính hoặc quyền truy cập**. Hạ tầng có thể chọn luôn sinh ID nội bộ rồi lưu inbound ID như metadata phụ khi cần.
5. Nếu client có quyền gửi ID, hai client có thể cố tình dùng cùng ID. Correlation ID giúp truy vết chứ không thay thế mã định danh giao dịch duy nhất hoặc cơ chế chống request trùng.

### Vì sao không đặt vào ThreadLocal trong WebFilter?

~~~java
// Không đủ để bảo đảm truy cập xuyên cả chuỗi reactive:
static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

REQUEST_ID.set(requestId);
return chain.filter(exchange);
~~~

Đoạn này có nguy cơ sai vì các operator không nhất thiết chạy trên cùng thread; còn nếu không cleanup ThreadLocal chính xác, thông tin từ request trước có thể bị đọc bởi request sau trên thread tái sử dụng. Trong ứng dụng có Micrometer tracing và MDC, cần dùng tích hợp context propagation của thư viện, không tự gán `ThreadLocal` và giả định mọi scheduler sẽ bảo toàn nó.

## 6. Controller và service đọc Context đúng cách

Controller có thể trả `Mono<OrderView>`; service truy cập metadata bằng `deferContextual`. Không cần bắt controller nhận `requestId` qua tham số nghiệp vụ nếu chỉ dùng nó cho tracing, nhưng vẫn có trường hợp nên truyền một `CorrelationMetadata` tường minh khi phạm vi code phức tạp hoặc phải đi qua API không tương thích Reactor.

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/orders")
class OrderQueryController {

    private final OrderQueryService service;

    OrderQueryController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    Mono<ResponseEntity<OrderView>> get(
            @PathVariable String orderId) {

        return service.find(orderId)
            .map(ResponseEntity::ok);
    }
}
~~~

Service minh họa:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Mono;

@Service
class OrderQueryService {

    private static final Logger log =
        LoggerFactory.getLogger(OrderQueryService.class);

    private final ReactiveOrderRepository repository;
    private final FulfillmentClient fulfillment;

    OrderQueryService(
            ReactiveOrderRepository repository,
            FulfillmentClient fulfillment) {
        this.repository = repository;
        this.fulfillment = fulfillment;
    }

    Mono<OrderView> find(String orderId) {
        return Mono.deferContextual(contextView -> {
            String requestId = contextView.getOrDefault(
                RequestContextKeys.REQUEST_ID,
                "missing"
            );

            return repository.findById(orderId)
                .switchIfEmpty(Mono.error(
                    new OrderNotFoundException(orderId)
                ))
                .flatMap(order ->
                    fulfillment.deliveryStatus(orderId)
                        .map(status -> new OrderView(
                            order.id(), status
                        ))
                )
                .doOnNext(view ->
                    log.info("requestId={} orderId={} status={}",
                        requestId, orderId, view.deliveryStatus())
                );
        });
    }
}
~~~

Các interface/record `ReactiveOrderRepository`, `FulfillmentClient`, `OrderView` và exception trong ví dụ là kiểu **giả định** của ứng dụng, cần được định nghĩa cùng contract thực. Repository dự kiến trả `Mono<Order>`; client trả `Mono<String>`. Nếu ứng dụng có quy tắc “không tìm thấy trả 404”, phải có error handler phù hợp cho `OrderNotFoundException`.

**Điểm quan trọng:** `repository.findById` và `fulfillment.deliveryStatus` cần được compose trong publisher trả về. Không gọi `subscribe()` thủ công trong service để “kích hoạt” lời gọi rồi trả kết quả khác; điều đó tạo một subscription mới, có thể làm mất thứ tự, context, error và cancellation của request.

## 7. WebClient: chuyển Reactor Context thành HTTP header outbound

Reactor Context tự lan truyền trong chuỗi Reactor, **nhưng dịch vụ từ xa không nhận được Context object**. Muốn chuyển correlation ID sang HTTP service khác, cần đặt một header hoặc dùng cơ chế trace propagation tương thích.

Ví dụ dùng `ExchangeFilterFunction` của `WebClient`. Endpoint Fulfillment được trỏ đến HTTP stub/preview environment qua `clients.fulfillment.base-url`:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@Configuration
class FulfillmentWebClientConfig {

    @Bean
    WebClient fulfillmentWebClient(
            WebClient.Builder builder,
            @Value("${clients.fulfillment.base-url}") String baseUrl) {

        return builder
            .baseUrl(baseUrl)
            .filter((request, next) ->
                Mono.deferContextual(context -> {
                    String requestId = context.getOrDefault(
                        RequestContextKeys.REQUEST_ID,
                        ""
                    );

                    ClientRequest.Builder forwarded =
                        ClientRequest.from(request);

                    if (!requestId.isBlank()) {
                        forwarded.headers(headers ->
                            headers.set("X-Request-ID", requestId)
                        );
                    }

                    return next.exchange(forwarded.build());
                })
            )
            .build();
    }
}
~~~

Một adapter dùng client này:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@Component
class HttpFulfillmentClient implements FulfillmentClient {

    private final WebClient webClient;

    HttpFulfillmentClient(
            @Qualifier("fulfillmentWebClient") WebClient webClient) {
        this.webClient = webClient;
    }

    @Override
    public Mono<String> deliveryStatus(String orderId) {
        return webClient.get()
            .uri("/deliveries/{id}/status", orderId)
            .retrieve()
            .bodyToMono(DeliveryStatusResponse.class)
            .map(DeliveryStatusResponse::status);
    }
}
~~~

`DeliveryStatusResponse` là DTO giả định tương ứng JSON từ Fulfillment API. Trong ứng dụng thật cần cấu hình timeout, HTTP error mapping và retry theo hợp đồng.

**Vì sao dùng `Mono.deferContextual` ngay trong filter?** Vì filter được gắn vào pipeline của **từng lần subscribe**, không đọc một biến toàn cục lúc bean `WebClient` được tạo. Cùng một `WebClient` singleton có thể thực hiện hai request đồng thời với hai `requestId` khác nhau.

Sử dụng `headers.set(...)` thay vì liên tiếp `header(...)` khi mục tiêu là **một giá trị cuối cùng**, để tránh lặp header khi request ban đầu đã có `X-Request-ID`. Cần quyết định rõ tính ưu tiên giữa request caller và giá trị do web boundary xác lập.

### Tránh “forward tất cả context”

Chỉ gửi header được phép. Reactor Context có thể chứa security/transaction objects hay token dành riêng cho runtime; không serialize toàn bộ context sang JSON, header hoặc log. Để trace xuyên service, cân nhắc chuẩn W3C `traceparent`/`tracestate` do hệ observability quản lý, còn `X-Request-ID` có thể là correlation ID nghiệp vụ bổ sung.

## 8. Context đi qua scheduler; ThreadLocal thì không mặc định

Ví dụ dùng `publishOn` để đổi scheduler:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.context.Context;

Mono<String> pipeline =
    Mono.deferContextual(ctx ->
        Mono.just(ctx.<String>get(RequestContextKeys.REQUEST_ID))
    )
    .publishOn(Schedulers.boundedElastic())
    .map(value -> value + "-done")
    .contextWrite(Context.of(
        RequestContextKeys.REQUEST_ID, "it-456"
    ));

// Kết quả: "it-456-done".
~~~

Reactor Context được truyền theo subscription nên `publishOn`/`subscribeOn` trong **cùng Reactor pipeline** không có nghĩa context bị mất. Nhưng `ThreadLocal` trong một thư viện imperative không tự xuất hiện ở mọi worker thread.

### 8.1. Context propagation và Micrometer

Trong hệ Spring Boot/WebFlux hiện đại, observability có thể sử dụng Micrometer Context Propagation để kết nối một số `ThreadLocal` với Reactor Context. Tùy phiên bản Reactor và dependency, có cơ chế như `Hooks.enableAutomaticContextPropagation()` và `contextCapture()`.

Cần hiểu giới hạn:

- Chỉ có hiệu lực theo **cơ chế/phiên bản và ThreadLocalAccessor đã đăng ký**; bật hook không đồng nghĩa mọi `ThreadLocal` đều tự được chuyển.
- `contextCapture()` lấy các giá trị ThreadLocal đã được bridge tại thời điểm phù hợp để đưa vào Reactor Context; không phải công cụ mang tự động mọi dữ liệu qua HTTP hoặc Kafka.
- Automatic context propagation nhằm hỗ trợ tracing/logging; nó **không thay thế** thiết kế khóa context, subscription scope và ownership.
- Việc bật hook toàn cục trong một test có thể ảnh hưởng suite dùng chung JVM. Ưu tiên cấu hình ứng dụng hoặc test harness thống nhất, không để từng test bật/tắt ngẫu nhiên khi chạy song song.

Với thông tin nghiệp vụ quan trọng, nếu có thể, sử dụng `deferContextual` tường minh hoặc truyền một value object rõ ràng thay vì dựa vào MDC side effect.

### 8.2. Logging: không lấy MDC làm nguồn chân lý

Nếu chỉ cần gắn `requestId` vào log, mã trong service ở phần 6 log trực tiếp giá trị đã đọc từ `ContextView`. Nếu muốn hệ thống logging tự động thêm trace ID vào mọi dòng, hãy cấu hình observability/context propagation đúng cách và kiểm tra bằng test riêng. Không suy ra context đã mất chỉ vì MDC trống; cũng không suy ra context đã đúng chỉ vì thread name không đổi.

## 9. Khi nào Context bị mất hoặc không được chuyển?

Các trường hợp cần kiểm soát:

| Tình huống | Điều có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| Gọi `subscribe()` trong service | Tạo subscription độc lập, tách khỏi error/cancellation/context của request | Return và compose publisher; nếu cần detached task, truyền metadata tường minh |
| `CompletableFuture`/callback của thư viện khác | Callback ngoài Reactor có thể không giữ subscriber context | Chuyển metadata thành tham số/cấu trúc riêng hoặc bridge có chủ đích |
| Chạy `ExecutorService.submit(...)` | ThreadLocal không tự được sao chép; Reactor Context không tự tới runnable | Truyền correlation ID hoặc adapter propagation được kiểm chứng |
| `Sinks.Many` phát event được xử lý bởi subscriber khác | Consumer có subscription/context của riêng nó | Gói correlation ID trong event hoặc tạo context tại subscriber đích |
| Kafka/HTTP network | Context chỉ tồn tại trong process reactive hiện tại | Ghi header, kiểm chứng outbound rồi tái tạo context inbound |
| Dùng `cache()`/`share()` với nguồn phụ thuộc context | Work/response có thể được chia sẻ vượt request tùy operator/lifetime | Tránh cache dữ liệu phụ thuộc request nếu key không đủ cô lập |
| Lấy `ContextView` rồi lưu trong static field | Lộ metadata giữa các request | Giữ dữ liệu trong scope subscription |
| Đổi `System.setProperty`/MDC ở test song song | State toàn JVM/thread bị lẫn | Dùng context riêng và test isolation |

### Ví dụ anti-pattern: subscribe tách khỏi luồng request

~~~java
Mono<Void> process(String orderId) {
    auditService.writeAudit(orderId).subscribe(); // Sai cho luồng cần bảo đảm.
    return repository.markProcessed(orderId);
}
~~~

Vấn đề không chỉ là “có thể mất context”: lỗi audit không đi qua response/test, cancellation không quản lý audit task, transaction và thứ tự có thể không đúng. Tốt hơn:

~~~java
Mono<Void> process(String orderId) {
    return auditService.writeAudit(orderId)
        .then(repository.markProcessed(orderId));
}
~~~

Nếu thật sự muốn fire-and-forget, cần một cơ chế queue/outbox có lifecycle và retry rõ; đừng gọi `subscribe()` rồi coi như bảo đảm delivery.

## 10. Reactor Context và reactive transaction của Spring

Reactive transaction trong Spring thường sử dụng Reactor Context để gắn trạng thái transaction với subscription. Đây là khác biệt đáng kể với mô hình imperative thường dùng `ThreadLocal`.

| Hệ | Công nghệ | Ngữ cảnh transaction | Điều kiện kiểm thử |
| --- | --- | --- | --- |
| JDBC/JPA imperative | `DataSourceTransactionManager`/JPA transaction manager | Thường gắn với thread | Test theo thread/transaction đúng; không gọi JDBC blocking trong event loop |
| R2DBC reactive | `R2dbcTransactionManager`/reactive transaction manager | Gắn qua Reactor Context | Pipeline được subscribe, không tách nhánh, dùng driver reactive |
| MongoDB reactive hoặc resource reactive khác | Reactive transaction manager phù hợp | Theo reactive context/provider | Kiểm tra hỗ trợ transaction thực của provider |
| Kafka broker + HTTP outbound | Không tự thuộc cùng DB transaction | Header/metadata qua message | Cần outbox, idempotency, retry thay vì giả định rollback phân tán |

Ví dụ service dùng reactive repository và `TransactionalOperator`:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;

import reactor.core.publisher.Mono;

@Service
class ReactiveOrderCommandService {

    private final ReactiveOrderRepository orders;
    private final ReactiveOutboxRepository outbox;
    private final TransactionalOperator tx;

    ReactiveOrderCommandService(
            ReactiveOrderRepository orders,
            ReactiveOutboxRepository outbox,
            TransactionalOperator tx) {
        this.orders = orders;
        this.outbox = outbox;
        this.tx = tx;
    }

    Mono<Order> create(Order draft) {
        return orders.save(draft)
            .flatMap(saved ->
                outbox.save(OutboxEvent.forOrder(saved))
                    .thenReturn(saved)
            )
            .as(tx::transactional);
    }
}
~~~

Ví dụ là khung thiết kế, cần định nghĩa `Order`, repository, entity và cấu hình R2DBC tương ứng. Cả hai thao tác phải dùng cùng reactive transaction manager và resource/connection phù hợp để hưởng cùng transaction; `TransactionalOperator` không làm mọi database hoặc broker tham gia một distributed transaction.

**Không làm những việc sau:**

- Bọc pipeline reactive bằng một `@Transactional` imperative/JPA transaction manager rồi kỳ vọng kết nối R2DBC sẽ tự tham gia.
- Chèn `block()` vào WebFlux event-loop thread để đợi JDBC/HTTP response; điều này có thể gây nghẽn hoặc lỗi do blocking.
- Tách nhánh bằng `subscribe()` bên trong transaction rồi nghĩ transaction bao trùm cả nhánh đó.
- Đọc `requestId` từ Reactor Context rồi mặc định nó sẽ được lưu vào DB audit: ứng dụng phải ghi nó tường minh nếu contract yêu cầu.

Để kiểm chứng commit/rollback thật, dùng PostgreSQL Testcontainers với R2DBC configuration phù hợp và đọc trạng thái từ một reactive connection sau khi publisher hoàn tất. Với đường Kafka, một outbox lưu cùng DB transaction rồi publisher riêng thường dễ bảo đảm hơn việc coi `repository.save()` và `KafkaSender.send()` là một giao dịch duy nhất.

## 11. Truyền correlation ID qua Kafka và khôi phục Context

Một subscription xử lý HTTP request không tồn tại xuyên Kafka broker. Kafka lưu **record bytes và headers**, không lưu Reactor `Context` nội bộ. Khi producer gửi event cần gắn correlation ID vào metadata được phép. Khi consumer nhận record, nó tạo **subscription xử lý mới** và có thể đặt lại context từ header đã kiểm tra.

Sơ đồ:

~~~mermaid
flowchart LR
    A["HTTP Request Context: it-789"] --> B["OrderService"]
    B --> C["Outbox chứa correlationId"]
    C --> D["Kafka Producer: header X-Request-ID"]
    D --> E[("Kafka Topic")]
    E --> F["Consumer đọc header"]
    F --> G["New Reactor Context: it-789"]
    G --> H["Reactive handler / WebClient"]
~~~

Ví dụ pseudocode Reactor Kafka:

~~~java
Flux<Void> processRecords(KafkaReceiver<String, OrderEvent> receiver) {
    return receiver.receive()
        .concatMap(record -> {
            String requestId = readAndValidateRequestId(
                record.headers()
            );

            return handler.process(record.value())
                .contextWrite(ctx -> ctx.put(
                    RequestContextKeys.REQUEST_ID, requestId
                ))
                .doOnSuccess(ignored ->
                    record.receiverOffset().acknowledge()
                );
        });
}
~~~

Đây là **mã ý tưởng cần bổ sung type/import, exception policy và cấu hình consumer**; API thực tế có thể có cách cấu hình acknowledgment khác. `KafkaReceiver.receive()` trả về `Flux` các record, nhưng method ở đây trả về `Flux<Void>` chỉ để biểu diễn xử lý tuần tự. Đừng chuyển nguyên `headers()` sang Context rồi tưởng đó là dữ liệu đáng tin cậy: cần parse, giới hạn độ dài và kiểm tra nguồn metadata.

**Vấn đề cần thiết kế riêng:** có nên ack khi xử lý thất bại? Nếu ack quá sớm, message có thể mất; nếu không ack nhưng retry vô hạn, pipeline kẹt. Policy retry/DLQ, offset commit, idempotency và ordering phải được định nghĩa theo nghiệp vụ và được kiểm tra trên Kafka broker thật khi đó là phạm vi test.

Nếu event được tạo bằng test producer và gửi vào Kafka Testcontainers, bản thân record đầu vào là fixture; việc consumer ghi DB hoặc gọi HTTP stub là **output** cần assert. Không dùng context của thread test làm bằng chứng consumer đã nhận ID; kiểm tra chính header và xử lý downstream.

## 12. Kiểm tra trực tiếp bằng StepVerifier

`reactor-test` cung cấp `StepVerifier` để xác minh publisher, bao gồm cả Reactor Context. Đây là lớp test nhanh trước khi phải khởi động Spring, Docker hoặc broker.

### 12.1. Context được đặt bằng contextWrite

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class RequestContextOperatorTest {

    @Test
    void readsRequestIdEvenAfterSchedulerSwitch() {
        Mono<String> value =
            Mono.deferContextual(ctx ->
                Mono.just(ctx.<String>get(
                    RequestContextKeys.REQUEST_ID
                ))
            )
            .publishOn(Schedulers.boundedElastic())
            .map(requestId -> requestId + "-ok")
            .contextWrite(Context.of(
                RequestContextKeys.REQUEST_ID, "it-001"
            ));

        StepVerifier.create(value)
            .expectNext("it-001-ok")
            .verifyComplete();
    }

    @Test
    void differentSubscriptionsCanUseDifferentContext() {
        Mono<String> source = Mono.deferContextual(ctx ->
            Mono.just(ctx.getOrDefault(
                RequestContextKeys.REQUEST_ID, "missing"
            ))
        );

        StepVerifier.create(
            source.contextWrite(Context.of(
                RequestContextKeys.REQUEST_ID, "request-A"
            ))
        ).expectNext("request-A").verifyComplete();

        StepVerifier.create(
            source.contextWrite(Context.of(
                RequestContextKeys.REQUEST_ID, "request-B"
            ))
        ).expectNext("request-B").verifyComplete();
    }
}
~~~

Hai subscription cùng dùng `source` nhưng nhận hai context khác nhau. Đây là bằng chứng có ích chống lại thiết kế lưu `requestId` trong biến mutable static/singleton.

### 12.2. Initial context từ StepVerifierOptions

Nếu muốn kiểm tra publisher nhận ngữ cảnh từ subscriber mà không thêm `contextWrite` ngay trong code cần test:

~~~java
import reactor.test.StepVerifier;
import reactor.test.StepVerifierOptions;
import reactor.util.context.Context;

Mono<String> source = Mono.deferContextual(ctx ->
    Mono.just(ctx.get(RequestContextKeys.REQUEST_ID))
);

StepVerifier.create(
    source,
    StepVerifierOptions.create()
        .withInitialContext(Context.of(
            RequestContextKeys.REQUEST_ID, "it-from-test"
        ))
)
.expectNext("it-from-test")
.verifyComplete();
~~~

Điều này phù hợp với unit/component-level test của một method reactive cần Reactor Context. Nhưng nó **không chứng minh** WebFilter có thực sự đặt ID hay WebClient có thực sự gửi header qua HTTP. Các ranh giới ấy cần test ở tầng phù hợp.

### 12.3. Kiểm tra đường lỗi và cancellation

~~~java
StepVerifier.create(
    Mono.deferContextual(ctx ->
        Mono.error(new IllegalStateException(
            "request=" + ctx.get(RequestContextKeys.REQUEST_ID)
        ))
    ).contextWrite(Context.of(
        RequestContextKeys.REQUEST_ID, "it-error"
    ))
)
.expectErrorMatches(error ->
    error instanceof IllegalStateException
    && error.getMessage().contains("it-error")
)
.verify();
~~~

Trong ứng dụng thật, **không đưa request ID hoặc thông tin nhạy cảm vào error message public một cách tùy tiện**. Ví dụ chỉ giúp quan sát rằng error signal vẫn phát sinh trong pipeline chứa context.

Cancellation cũng là một tín hiệu kết thúc hợp lệ. Dùng `doFinally(signalType -> ...)` để theo dõi `CANCEL`, `ON_ERROR` và `ON_COMPLETE` khi cần cleanup hoặc logging, nhưng không kỳ vọng JUnit teardown chạy nếu cả JVM bị kill.

## 13. WebTestClient: xác minh context ở web boundary

`WebTestClient` có thể gửi request tới WebFlux handler/controller được bind trong test hoặc qua HTTP server thật, tùy setup. Khi dùng `@WebFluxTest`, nó thường kiểm tra WebFlux slice mà **không phải mở một TCP port cho SUT**.

Ví dụ một endpoint chỉ phục vụ kiểm chứng `RequestIdWebFilter` có gắn context:

~~~java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ContextProbeController {

    @GetMapping("/context-probe")
    Mono<Map<String, String>> contextProbe() {
        return Mono.deferContextual(ctx ->
            Mono.just(Map.of(
                "requestId",
                ctx.getOrDefault(
                    RequestContextKeys.REQUEST_ID, "missing"
                )
            ))
        );
    }
}
~~~

WebFlux slice test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(controllers = ContextProbeController.class)
@Import(RequestIdWebFilter.class)
class RequestIdWebFilterTest {

    @Autowired WebTestClient client;

    @Test
    void forwardsRequestHeaderIntoReactorContext() {
        client.get()
            .uri("/context-probe")
            .header("X-Request-ID", "it-web-123")
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .valueEquals("X-Request-ID", "it-web-123")
            .expectBody()
            .jsonPath("$.requestId")
                .isEqualTo("it-web-123");
    }
}
~~~

`@Import(RequestIdWebFilter.class)` nói rõ filter cần kiểm tra. Nếu test context có Spring Security, request còn phải thỏa authentication/authorization policy. Nếu filter có nhiều bản được đăng ký do scan/import, cần tránh đăng ký trùng trong cấu hình thực tế.

**Phạm vi test:** có bằng chứng request header đi qua WebFilter và tới Reactor Context mà controller nhìn thấy. Chưa chứng minh HTTP outbound header, truy vấn R2DBC hay Kafka headers. Đối với các ranh giới ấy, cần giữ adapter thật và dùng stub/container kiểm tra kết quả.

## 14. Test WebClient outbound với HTTP stub

Để kiểm tra correlation ID thực sự đi ra HTTP, hãy chạy `HttpFulfillmentClient` thật cùng `WebClient` có filter ở phần 7, rồi trỏ `clients.fulfillment.base-url` tới một HTTP stub có cổng động. Không thay chính `FulfillmentClient` bằng Mockito trong bài test này, vì như vậy sẽ bỏ qua filter/serialization.

Một phương án sử dụng WireMock:

~~~java
// Pseudocode: stub được start trước khi Spring context dùng baseUrl.
stub.stubFor(get(urlEqualTo("/deliveries/ORD-123/status"))
    .willReturn(okJson("""
        {"status":"READY"}
        """)));

// Khi gọi client trong một Reactor subscription có context:
Mono<String> status = fulfillmentClient
    .deliveryStatus("ORD-123")
    .contextWrite(Context.of(
        RequestContextKeys.REQUEST_ID, "it-http-123"
    ));

StepVerifier.create(status)
    .expectNext("READY")
    .verifyComplete();

// Assert phía HTTP stub:
stub.verify(1, getRequestedFor(
    urlEqualTo("/deliveries/ORD-123/status")
).withHeader("X-Request-ID", equalTo("it-http-123")));
~~~

Đây là **mã minh họa** cần bổ sung WireMock imports, setup/teardown server và bean configuration theo version thực. Khi kiểm tra chính sách retry, stub có thể trả `503` rồi `200` theo scenario; assert số request và timeout. Không dùng `Thread.sleep(...)` cố định để đoán asynchronous call đã hoàn tất: `StepVerifier.verifyComplete()` đợi publisher hoàn tất theo hợp đồng, còn test nên có timeout để tránh treo vô hạn.

### Cấu hình động trong Spring TestContext

~~~java
@DynamicPropertySource
static void fulfillmentUrl(DynamicPropertyRegistry registry) {
    registry.add(
        "clients.fulfillment.base-url",
        fulfillmentStub::baseUrl
    );
}
~~~

`fulfillmentStub` phải được khởi động **trước** khi Spring khởi tạo outbound client cần URL; thời điểm lifecycle của JUnit extension, `@BeforeAll` và context loading cần được thiết kế nhất quán. Nếu stub dùng chung giữa nhiều method/class, reset request journal theo scope phù hợp, không reset toàn bộ server trong khi các test song song còn đang dùng.

Khi dùng `@SpringBootTest(RANDOM_PORT)`, `WebTestClient` có thể gọi HTTP server thật; với `@WebFluxTest`, bạn thường kiểm tra handler in-process. Chọn cách setup dựa trên điều muốn chứng minh.

## 15. Cơ sở dữ liệu, Kafka và các ranh giới trong CI

Trong mô-đun integration test, Reactor Context chỉ là **một phần** của chất lượng đường đi end-to-end. Cần thiết kế cả fixture, transaction và cô lập môi trường.

### 15.1. PostgreSQL và R2DBC Testcontainers

Nếu service dùng reactive repository R2DBC, hãy cấu hình R2DBC connection đến PostgreSQL Testcontainers phù hợp. Không nghĩ `spring.datasource.url` của JDBC tự động cấu hình `spring.r2dbc.url`; chúng là hai đường kết nối khác nhau. Các cơ chế service connection và dependency/test configuration cụ thể phụ thuộc phiên bản Spring Boot và Testcontainers.

Khi test transaction:

1. Tạo fixture có customer/order ID riêng, đã commit và nhìn thấy được từ reactive connection.
2. Gọi HTTP WebFlux thật hoặc service bean reactive thật, bảo đảm publisher được subscribe.
3. Xác minh row đã commit/rollback và outbox bằng truy vấn phù hợp.
4. Chỉ cleanup row do test sở hữu hoặc hủy DB/schema riêng.
5. Không dùng reactive transaction rollback ở JUnit method để trông chờ hoàn tác transaction HTTP server đang xử lý subscription khác.

### 15.2. Kafka không chia sẻ Reactor Context với consumer

Với Kafka Testcontainers, xác minh cả producer headers, topic/key/payload và việc consumer tạo context cho luồng mới. Dùng `eventId` riêng cho mỗi test, consumer group ID riêng và chính sách offset rõ. `requestId` giúp quan sát, không đủ đảm bảo idempotency hay duy nhất event.

### 15.3. Parallel và cleanup

| Resource | Cô lập đề xuất | Không nên |
| --- | --- | --- |
| HTTP request context | ID riêng theo request/subscription | Static mutable field trên singleton service |
| WebClient request | Header được tạo từ context của subscription | Đọc `ThreadLocal` rồi giả định đúng trên mọi scheduler |
| R2DBC fixture | Request key/schema/DB riêng | `DELETE`/`TRUNCATE` dữ liệu test khác |
| Kafka event | `eventId`, group/topic hoặc namespace riêng | Dùng group/offset cũ và đọc nhầm record |
| WireMock journal | Stub riêng hoặc lọc header correlation | `resetAll()` trên shared stub đang dùng song song |
| Reactive background work | Compose publisher hoặc queue/outbox có lifecycle | `subscribe()` fire-and-forget không theo dõi lỗi |
| CI job resource | `runId` và cleanup fallback/TTL | Chỉ tin rằng `@AfterEach` luôn chạy sau khi runner bị kill |

## 16. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Phép kiểm chứng hữu ích |
| --- | --- | --- |
| `requestId=missing` trong service | `contextWrite` đặt sai phía hoặc chưa được áp dụng vào subscription | `StepVerifier` với `withInitialContext`, kiểm tra operator order |
| WebFlux response có ID nhưng WebClient không gửi header | Chỉ đặt response header, chưa có outbound filter | WireMock xác minh request header thực |
| Context hoạt động khi chạy riêng nhưng lẫn khi song song | Lưu ID trong static field/`ThreadLocal` dùng sai | Hai request đồng thời với ID khác nhau |
| Không thấy ID sau `publishOn` trong MDC | MDC/ThreadLocal không được bridge | Đọc bằng `deferContextual` để phân biệt Context và MDC |
| Error bị nuốt mất khi gọi external API | `subscribe()` tách nhánh, không compose | StepVerifier kiểm tra error terminal |
| WebClient không gọi stub | Sai endpoint, bean khác được inject, subscription chưa chạy | Kiểm tra bean config; verify stub; StepVerifier |
| DB query không chạy | Mono/Flux được tạo nhưng không subscribe | Subscribe qua StepVerifier/WebTestClient, không `block()` trong production |
| Transaction commit một phần | Nhánh tách subscription hoặc không dùng reactive transaction manager | Testcontainers PostgreSQL, gây lỗi giữa hai lệnh ghi |
| Kafka consumer thiếu correlation ID | Không ghi/đọc Kafka header hoặc quên `contextWrite` mới | Verify producer headers và consumer handler output |
| Test flaky khi suite chạy song song | Shared stub journal/fixture/context cache | ID riêng, resource scope và cleanup rõ |
| Cấu hình trace ID trống ở log | Context propagation/ThreadLocalAccessor chưa setup | So sánh log tường minh từ `ContextView` với MDC |
| Bị treo khi test publisher | Infinite stream hoặc thiếu timeout/cancellation | Dùng `StepVerifier.thenCancel()`, timeout và lifecycle cleanup |

### Phương pháp chẩn đoán từng ranh giới

1. Xác minh HTTP input có `X-Request-ID` hợp lệ hoặc filter sinh ID mới.
2. Ở `WebFilter`, kiểm tra response header và đặt `contextWrite` lên đúng publisher.
3. Trong controller/service, dùng `Mono.deferContextual` và test chứng minh cùng ID.
4. Ở `WebClient`, verify request header tại HTTP stub.
5. Với DB, đọc kết quả persisted từ connection khác sau commit nếu cần.
6. Với Kafka, assert record header thực, rồi tạo một subscription xử lý message mang context được tái lập.
7. Dùng test parallel với hai ID khác nhau để tìm rò rỉ giữa request.
8. Đọc error/timeout/cancellation report; đừng bắt rồi bỏ qua tất cả exception để làm CI xanh.

## 17. Bài tập thực hành: theo dấu một đơn hàng qua WebFlux

Một ứng dụng nhận `POST /orders`, dùng R2DBC/PostgreSQL ghi order và outbox, gọi Fulfillment API bằng `WebClient`, publisher phát `OrderCreated` lên Kafka, consumer khác ghi trạng thái giao hàng. Đề bài yêu cầu mỗi request có `X-Request-ID` và mọi cuộc gọi ngoài/event liên quan đều truy vết được.

**Yêu cầu:**

1. Viết `WebFilter` kiểm tra/sinh correlation ID, đặt vào Reactor Context và trả response header.
2. Viết service dùng `Mono.deferContextual` để log ID của request và kết hợp `repository.save` với `WebClient` **không gọi subscribe thủ công**.
3. Viết `ExchangeFilterFunction` thêm ID vào outbound HTTP header, không forward toàn bộ Context.
4. Viết test `StepVerifier` xác minh ID khi có `publishOn` và khi mỗi subscription dùng ID riêng.
5. Viết `@WebFluxTest`/`WebTestClient` xác minh header đến controller qua Context.
6. Viết HTTP stub integration test xác minh outbound `X-Request-ID` thực.
7. Với Kafka Testcontainers, mô tả cách ghi correlation ID vào record header và khôi phục Context trong consumer subscription mới.
8. Chứng minh transaction ghi order/outbox có commit/rollback đúng qua R2DBC PostgreSQL, đồng thời không khẳng định DB transaction có thể rollback Kafka record đã gửi.
9. Cho hai request chạy song song, mỗi request có ID khác nhau, rồi assert không lẫn ID ở HTTP stub hoặc Kafka headers.

### Gợi ý đáp án

| Bước | Thiết kế kỳ vọng |
| --- | --- |
| Web boundary | Local `requestId`, validate/normalize, `chain.filter(exchange).contextWrite(...)` |
| Service | `Mono.deferContextual`, compose publisher và propagate error |
| HTTP outbound | `WebClient` filter `Mono.deferContextual` → `ClientRequest.headers.set(...)` |
| Test operator | `StepVerifier`, hai context khác nhau, không dùng global mutable state |
| Test web | `WebTestClient` xác minh response header và body có ID |
| Test HTTP | WireMock/HTTP stub verify header/path và behavior retry |
| Messaging | Producer record header; consumer parse rồi `contextWrite` cho pipeline mới |
| DB transaction | Reactive transaction manager/`TransactionalOperator`, PostgreSQL Testcontainers |
| CI | Fixture ID riêng, Kafka group ID riêng, timeout và cleanup đúng scope |

**Câu hỏi suy luận:** test `StepVerifier` chứng minh `Mono.deferContextual` đọc được `requestId` có đủ để kết luận hệ thống Fulfillment nhận HTTP header tương ứng chưa? **Chưa.** Phép kiểm tra outbound chỉ đúng khi adapter thật đã đặt header và HTTP stub xác minh request qua network.

## 18. Checklist review Reactor Context trong integration test

- [ ] Phân biệt Reactor Context với `ThreadLocal`, MDC, `ServerWebExchange` và HTTP/Kafka headers.
- [ ] Metadata nhỏ, có scope và không chứa secret/fixture mutable ngoài chủ đích.
- [ ] `contextWrite` đặt đúng phía để operator upstream đọc được.
- [ ] Đọc bằng `deferContextual` tại thời điểm subscription, không dùng global mutable state.
- [ ] `WebFilter` chuẩn hóa request ID và kiểm tra dữ liệu do client gửi.
- [ ] Service/controller return và compose `Mono`/`Flux`; không `subscribe()` fire-and-forget vô kiểm soát.
- [ ] `WebClient` có filter chuyển đúng metadata được phép thành HTTP header.
- [ ] Không giả định Context tự lan truyền qua network, Kafka hoặc subscription độc lập.
- [ ] Consumer Kafka tái tạo Context sau khi validate record headers.
- [ ] Nếu dùng Spring Security reactive, không lấy client header làm bằng chứng quyền truy cập.
- [ ] Nếu dùng reactive transaction, dependency dùng transaction manager/driver reactive tương thích.
- [ ] Không `block()` trên WebFlux event loop để “đợi cho chắc”.
- [ ] `StepVerifier` kiểm tra context, error, scheduler và cancellation khi phù hợp.
- [ ] `WebTestClient` xác minh WebFilter/controller; HTTP stub xác minh WebClient outbound.
- [ ] PostgreSQL/Kafka Testcontainers được dùng cho những ranh giới cần tương tác thật.
- [ ] Hai request song song không lẫn ID, fixture hoặc stub journal.
- [ ] Có timeout, cleanup và chiến lược hủy resource khi CI gặp lỗi.

**Nguyên tắc cốt lõi:** Reactor Context là metadata **theo subscription** và giúp giữ thông tin qua chuỗi reactive, kể cả khi scheduler thay đổi. Nhưng nó không phải header mạng, không phải cơ chế xác thực và không tự chuyển qua một subscription mới. Muốn integration test đáng tin cậy, hãy chứng minh lần lượt: context được đặt tại web boundary, được đọc trong pipeline, được chuyển có chủ đích ra HTTP/Kafka và được tái lập ở phía nhận — đồng thời xác minh database, transaction, fixture và side effect ở đúng ranh giới thực.
