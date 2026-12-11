# Chọn WebClient khi có nhu cầu reactive và quản lý chuyển đổi blocking

> **Chương:** Chuyển đổi client  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** Ra quyết định chọn Spring WebClient khi ứng dụng thật sự cần asynchronous/non-blocking và reactive composition; tổ chức chuyển đổi từ HTTP client blocking như RestTemplate, Apache HttpClient classic hoặc JDK synchronous send; quản lý ranh giới giữa reactive và blocking code trong ứng dụng đang vận hành. Ví dụ tham chiếu Java 17+, Spring Framework 6.x, Spring Boot 3.x, Reactor và Reactor Netty. API và cấu hình cụ thể cần đối chiếu phiên bản thực tế.

## 1. Tình huống mở đầu: đổi WebClient nhưng hệ thống không nhanh hơn

Một dịch vụ Spring MVC đang dùng RestTemplate để gọi ba đối tác. Khi tải tăng, số worker threads cao và nhiều request chờ response từ network. Nhóm kỹ thuật thay RestTemplate bằng WebClient, nhưng giữ nguyên controller imperative:

```java
OrderDto order = webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .block();
```

Ứng dụng vẫn phải chờ kết quả trên worker thread. Nếu `block()` được gọi trong Reactor event-loop, có thể gây lỗi hoặc làm nghẽn event-loop. Nếu được gọi trên servlet thread, WebClient không tự biến toàn bộ request lifecycle thành non-blocking.

Một migration khác thay controller sang WebFlux nhưng vẫn gọi JDBC/JPA blocking ngay trong reactive chain:

```java
return webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .map(order -> jpaRepository.save(toEntity(order)));
```

Nếu callback chạy trên event-loop, JDBC call có thể chặn event-loop và ảnh hưởng nhiều connections. **Thay thư viện HTTP không tự tạo ra kiến trúc reactive.** Giá trị của WebClient đến từ khả năng compose I/O bất đồng bộ, kiểm soát concurrency/backpressure và cancellation trong một luồng xử lý phù hợp.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt blocking, asynchronous và non-blocking I/O; hiểu WebClient cung cấp điều gì.
2. Chọn giữa RestClient, WebClient, JDK HttpClient, Apache HC5 và virtual threads theo workload/kiến trúc.
3. Xác định khi nào reactive mang lại lợi ích đủ lớn để chấp nhận độ phức tạp.
4. Chuyển đổi từng endpoint/client qua adapter/facade mà giữ contract ổn định.
5. Cô lập legacy blocking code khỏi Reactor event-loop.
6. Quản lý timeout, cancellation, retries, context, transaction và error mapping khi migration.
7. Thiết kế tests/metrics để so sánh hành vi trước và sau.
8. Rollout/rollback từng bước mà không tạo hai nguồn side effects hoặc mất dữ liệu.

## 2. Phân biệt blocking, async và non-blocking

### 2.1. Blocking I/O

Một lời gọi blocking thường giữ thread trong khi chờ network:

```java
OrderDto order = restTemplate.getForObject(
        "/v1/orders/{id}", OrderDto.class, id);
// Thread hiện tại chỉ tiếp tục sau khi response được xử lý.
```

Mô hình đơn giản:

```text
request arrives
  -> worker thread assigned
  -> send HTTP
  -> thread waits for socket/response
  -> decode response
  -> continue business logic
  -> release worker
```

Blocking không mặc định là xấu. Với traffic vừa phải, operation đơn giản và thread capacity đủ, nó dễ đọc, dễ debug, dễ tích hợp JDBC/JPA và thường có chi phí vận hành thấp.

### 2.2. Asynchronous I/O

Asynchronous API cho phép bắt đầu một operation rồi nhận kết quả sau qua callback/future:

```java
CompletableFuture<HttpResponse<String>> future =
        jdkHttpClient.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.thenApply(HttpResponse::body)
        .thenAccept(this::process);
```

Asynchronous không đồng nghĩa mọi code sau đó non-blocking. Callback có thể chạy trên executor và thực hiện blocking DB call; nếu gọi `future.get()`/`join()` ngay sau `sendAsync`, caller vẫn block.

### 2.3. Non-blocking I/O

Non-blocking I/O không giữ một application thread ngồi chờ mỗi socket operation; event loop hoặc runtime quản lý nhiều connections và báo khi có dữ liệu. Reactive streams thêm protocol truyền tín hiệu data/error/completion và demand.

```text
subscriber requests data
  -> transport performs I/O asynchronously
  -> response chunks arrive
  -> downstream consumes with demand
  -> request more when ready
```

Một pipeline reactive có thể non-blocking ở network nhưng lại blocking ở callback. Vì vậy cần kiểm tra **toàn bộ chain**, không chỉ tên class `WebClient`.

### 2.4. Bảng so sánh

| Mô hình | Thread khi chờ network | Composition | Phù hợp |
| --- | --- | --- | --- |
| RestClient/RestTemplate | Thường block caller | Imperative | Ứng dụng Spring MVC/JDBC, integration đơn giản |
| JDK HttpClient `send` | Block caller | Imperative | Java thuần, synchronous workflows |
| JDK HttpClient `sendAsync` | Caller không cần block | CompletableFuture | Async Java APIs không nhất thiết cần Reactor |
| WebClient + Reactor Netty | Non-blocking transport mặc định trong cấu hình phổ biến | Mono/Flux | Reactive composition, high concurrency I/O |
| WebClient + blocking calls trong chain | Transport non-blocking, callbacks có thể block | Reactive wrapper | **Sai nếu blocking chạy trên event-loop** |
| Virtual threads + blocking client | Virtual thread có thể park khi I/O block | Imperative | Nhiều concurrent blocking tasks với code đơn giản |

WebClient có thể dùng connector khác Reactor Netty; “WebClient” là Spring API, còn I/O behavior phụ thuộc connector được cấu hình. JDK HttpClient cũng có implementation async riêng; không phải mọi async API đều cần Reactor.

## 3. Quyết định có nên chọn WebClient

### 3.1. Chọn WebClient khi lợi ích reactive rõ ràng

WebClient thường phù hợp khi:

- Ứng dụng đã dùng Spring WebFlux/Reactor end-to-end.
- Có nhiều outbound calls có thể compose song song và giới hạn concurrency.
- Response cần streaming/chunk processing thay vì aggregate toàn bộ.
- Cần backpressure/cancellation truyền qua nhiều stage.
- Nhiều I/O waits đồng thời và platform thread-per-request đang là giới hạn đo được.
- API trả `Mono`/`Flux` phù hợp với reactive service/controller/repository.
- Có năng lực vận hành Reactor: context propagation, debugging, metrics và thread model.

### 3.2. Chọn RestClient khi ứng dụng vẫn imperative

Spring `RestClient` (Spring Framework 6.1+) là synchronous fluent HTTP client. Nó thường là lựa chọn tự nhiên cho ứng dụng Spring MVC đang dùng JDBC/JPA và service methods imperative. RestClient có thể dùng các request factories khác nhau như JDK HttpClient hoặc Apache HC5 tùy cấu hình.

Không cần chuyển sang WebClient chỉ vì RestTemplate đang ở chế độ maintenance trong định hướng phát triển Spring. `RestTemplate` vẫn có thể tồn tại và tiếp tục hoạt động trong các ứng dụng cũ; khi tạo client imperative mới trên Spring Framework 6.1+, `RestClient` là fluent API đồng bộ được giới thiệu cho mục đích đó. Kiểm tra tài liệu đúng Spring version thay vì giả định RestTemplate đã bị xóa hoặc mọi API cũ đều deprecated.

### 3.3. Chọn JDK HttpClient khi muốn ít framework coupling

JDK HttpClient phù hợp với:

- Java service/library không phụ thuộc Spring.
- Cần `send`/`sendAsync` với CompletableFuture.
- Muốn kiểm soát BodyHandlers, HTTP/2, executor và TLS ở JDK API.
- Tích hợp có số lượng operations vừa phải hoặc async composition không cần Reactor.

Nếu dùng `sendAsync` nhưng ngay lập tức `join()`, không thu được lợi ích async ở caller.

### 3.4. Cân nhắc virtual threads trước khi chuyển reactive toàn hệ thống

Với Java 21+, virtual threads có thể cho phép giữ code blocking dễ đọc trong workload nhiều I/O waits. Chúng không làm JDBC pool/provider quota/HTTP connections vô hạn, không giảm CPU work và không thay admission control. Nếu mục tiêu chính là giảm platform thread pressure trong MVC app, hãy benchmark virtual threads với RestClient/HTTP client phù hợp trước khi chấp nhận migration reactive rộng.

### 3.5. Decision matrix

| Câu hỏi | Nếu câu trả lời là “có” | Hướng ưu tiên |
| --- | --- | --- |
| Service đã dùng WebFlux và reactive repository? | Reactive end-to-end có thật | WebClient |
| Cần stream data lớn theo chunks với backpressure? | Có consumer reactive | WebClient |
| Nhiều outbound I/O cần compose/cancel? | Async pipeline là yêu cầu | WebClient hoặc JDK async |
| Ứng dụng MVC/JPA, ít fan-out, cần code đơn giản? | Imperative phù hợp | RestClient |
| Muốn Java thuần và CompletableFuture? | Không cần Reactor | JDK HttpClient |
| Chủ yếu chờ I/O, Java 21+, code imperative là lợi thế? | Virtual threads có thể phù hợp | Benchmark virtual threads + blocking client |
| Chỉ muốn “ít threads hơn” nhưng downstream vẫn JDBC blocking? | Chưa có reactive end-to-end | Đánh giá virtual threads hoặc isolate blocking |

### 3.6. Một câu hỏi quyết định quan trọng

Hãy hỏi: **Nếu chuyển HTTP call thành Mono/Flux, stage tiếp theo có thể tiếp tục async/non-blocking không?**

- Nếu có: WebClient có thể giảm thread occupancy và cải thiện composition.
- Nếu không, vì ngay sau đó phải gọi JDBC/JPA blocking hoặc legacy SDK, lợi ích có thể nhỏ; cần isolate blocking hoặc giữ imperative client.
- Nếu cần trả kết quả đồng bộ cho caller ngay lập tức, WebClient rồi `block()` có thể tăng complexity mà không giảm waiting thread.

### 3.7. Đừng chọn theo benchmark hello-world

Benchmark một GET nhỏ trên loopback không mô tả production. Cần so sánh với traffic mix, TLS/proxy, response sizes, JSON decode, DB persistence, retries, concurrency, CPU/memory limits và provider quotas. Chọn dựa trên SLO và chi phí vận hành thực tế.

## 4. WebClient là gì và không phải là gì?

### 4.1. API Spring, connector phía dưới

WebClient là fluent reactive HTTP client của Spring WebFlux. Request/response body có thể biểu diễn bằng `Mono<T>`/`Flux<T>`; I/O thực tế do `ClientHttpConnector` xử lý. Các connector có thể gồm Reactor Netty, Jetty hoặc những lựa chọn được Spring hỗ trợ theo version.

```java
WebClient client = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .build();

Mono<ItemDto> item = client.get()
        .uri("/v1/items/{id}", "item-42")
        .retrieve()
        .bodyToMono(ItemDto.class);
```

Đoạn code chỉ tạo **description** của một request reactive; HTTP call thường bắt đầu khi publisher được subscribe (ví dụ controller WebFlux trả publisher cho runtime, hoặc test dùng StepVerifier). Tạo Mono không đồng nghĩa request đã gửi.

### 4.2. Cold publisher và mỗi subscription

WebClient publisher thường là cold: mỗi subscription có thể tạo một HTTP exchange mới. Nếu code:

```java
Mono<ItemDto> result = client.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class);

result.subscribe(this::cache);
return result;
```

Có thể tạo **hai HTTP requests** vì có hai subscriptions. Nếu cần reuse kết quả trong một pipeline, compose publisher một lần; chỉ dùng caching/replay semantics khi có chủ ý và hiểu lifecycle. Không subscribe thủ công trong service rồi đồng thời trả publisher cho framework.

### 4.3. WebClient không tự làm mọi stage non-blocking

Các đoạn sau có thể block:

- JDBC/JPA.
- Filesystem calls.
- Legacy SDK.
- `block()`/`blockFirst()`/`blockLast()`.
- `Future.get()`/`join()`.
- Synchronous lock/wait hoặc CPU-heavy unbounded processing.

Reactive code cần kiểm soát scheduler và resource boundaries. Đặt WebClient ở một method không làm controller/repository trở thành reactive nếu các layer vẫn block.

### 4.4. WebClient không tự giải quyết capacity

Vẫn cần:

- HTTP connection/stream limits.
- Bulkhead và rate limiting.
- Bounded queues.
- Deadlines/timeouts.
- Retry budget/circuit breaker.
- Response body size limits.
- Observability và cancellation.

Non-blocking I/O cho phép quản lý nhiều in-flight I/O với ít threads hơn trong workload phù hợp; nó không làm remote service xử lý nhanh hơn hoặc quota tăng lên.

## 5. Kiến trúc reactive end-to-end

### 5.1. Luồng điển hình

```mermaid
flowchart LR
    A["WebFlux controller"] --> B["Reactive application service"]
    B --> C["WebClient"]
    C --> D["Remote API"]
    B --> E["Reactive repository"]
    E --> F["Reactive database driver"]
    B --> G["Mono/Flux response"]
```

Ở mô hình này, các I/O boundaries có thể trả reactive publisher và runtime điều phối. CPU-bound transforms vẫn cần giới hạn; blocking tasks phải offload.

### 5.2. Controller trả Mono thay vì block

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    Mono<OrderView> get(@PathVariable String id) {
        return service.findOrder(id);
    }
}
```

Spring WebFlux subscribe/consume publisher trong request lifecycle. Không gọi `subscribe()` thủ công trong controller; trả publisher để framework quản lý completion/error/cancellation.

### 5.3. Compose outbound call và reactive repository

```java
public Mono<OrderView> findOrder(String id) {
    return orderRepository.findById(id)
            .flatMap(order ->
                    inventoryClient.findItem(order.itemId())
                            .map(item -> toView(order, item)));
}
```

Giả định `orderRepository` là reactive repository (ví dụ R2DBC) và `inventoryClient` trả `Mono<ItemDto>`. Nếu repository thực tế là JPA, đây không còn là pipeline non-blocking; phải isolate JPA hoặc giữ service imperative.

## 6. Ranh giới giữa reactive và blocking code

### 6.1. Những việc không được chạy trên Reactor event-loop

Không thực hiện trực tiếp trên event-loop:

- JDBC/JPA synchronous calls.
- Legacy SOAP/HTTP SDK blocking.
- `Files.readAllBytes` hoặc filesystem I/O chậm.
- `Thread.sleep`, `Future.get`, `CompletableFuture.join`.
- Lock/wait lâu hoặc CPU-heavy loops không giới hạn.
- Synchronous calls tới message broker/database.

Event-loop phục vụ nhiều connections; một callback block 500 ms có thể trì hoãn nhiều requests khác. Thread name như `reactor-http-nio-*` là tín hiệu cần kiểm tra stack, không phải bằng chứng duy nhất về bottleneck.

### 6.2. Isolate một lời gọi blocking bằng bounded scheduler

Ví dụ dùng scheduler riêng cho legacy repository:

```java
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

Scheduler legacyDbScheduler =
        Schedulers.newBoundedElastic(
                16,       // max threads
                500,      // queued tasks cap per backing thread
                "legacy-db");

Mono<OrderEntity> findBlocking(String id) {
    return Mono.fromCallable(() ->
                    jpaRepository.findById(id)
                            .orElseThrow())
            .subscribeOn(legacyDbScheduler);
}
```

Giá trị 16/500 là ví dụ, phải sizing theo JDBC pool, query time, memory và workload. Queue capacity trong API có semantics theo Reactor version; xác minh đúng overload và cấu hình. Khi application shutdown, dispose scheduler:

```java
@PreDestroy
void stopSchedulers() {
    legacyDbScheduler.dispose();
}
```

Trong Spring, quản lý scheduler bằng bean lifecycle tốt hơn field static tùy tiện. Đặt `subscribeOn` gần source blocking để source được thực thi trên scheduler phù hợp. Không bọc toàn bộ reactive pipeline trong boundedElastic; chỉ isolate đúng boundary blocking.

### 6.3. `boundedElastic` không phải nơi để đẩy mọi thứ

`Schedulers.boundedElastic()` là lựa chọn chung để isolate một số blocking operations trong Reactor, nhưng có capacity/queue limits và behavior phụ thuộc version. Nếu tất cả traffic đều dồn vào shared scheduler, queue có thể lớn và tail latency tăng. Dùng scheduler riêng cho workload quan trọng khi cần isolation, đặt concurrency/queue cap và metric.

### 6.4. Không biến CPU-heavy code thành “blocking I/O”

Một phép tính CPU nặng không trở nên non-blocking chỉ vì chạy trong `Mono.fromCallable`. Nếu cần offload CPU work, chọn scheduler phù hợp (thường bounded parallelism) và giới hạn concurrency; không dùng boundedElastic như một thread pool vô hạn.

### 6.5. Servlet thread boundary: khi nào block có thể chấp nhận?

Một Spring MVC controller imperative có thể gọi WebClient rồi `block()` trên servlet worker. Điều đó không nhất thiết gây event-loop blocking, nhưng caller vẫn giữ servlet thread chờ kết quả. Nếu mục tiêu là giảm số servlet threads bị giữ, hãy trả publisher qua WebFlux hoặc giữ stack imperative và benchmark virtual threads/RestClient.

Không gọi `block()` trong WebFlux event-loop. Nếu API bắt buộc trả object đồng bộ, dùng RestClient/imperative abstraction ở boundary đó thay vì tạo reactive publisher rồi block ngay trong mọi method.

## 7. Giao dịch và thread-bound state khi migration

### 7.1. Imperative transaction không tự đi qua reactive thread switch

Spring imperative transaction management thường gắn transaction resources với thread. Reactive transaction management dùng Reactor Context và reactive transaction manager. Không giả định một `@Transactional` JPA method bao trùm asynchronous chain chỉ vì code nằm trong cùng method.

Phản mẫu:

```java
@Transactional
public Mono<OrderView> reserve(String id) {
    return webClient.post()
            .uri("/v1/reservations")
            .retrieve()
            .bodyToMono(Reservation.class)
            .map(this::saveWithJpa);
}
```

Transaction interceptor có thể mở/đóng transaction quanh lúc method trả publisher, trong khi publisher thực thi sau đó. Cấu hình cụ thể phụ thuộc proxy/transaction manager; không coi transaction imperative đã bao reactive subscription.

### 7.2. Giữ JPA transaction bên trong blocking boundary

```java
Mono<OrderView> saveWithJpa(Reservation reservation) {
    return Mono.fromCallable(() ->
                    transactionTemplate.execute(status -> {
                        OrderEntity entity =
                                jpaRepository.findById(
                                        reservation.orderId())
                                .orElseThrow();
                        entity.markReserved(reservation.id());
                        return toView(jpaRepository.save(entity));
                    }))
            .subscribeOn(legacyDbScheduler);
}
```

`TransactionTemplate` thực hiện transaction đồng bộ trên thread thực thi callable. Đây là ví dụ boundary; transaction phải ngắn, không bao network wait. Nếu cần atomicity giữa remote reservation và DB update, thiết kế saga/outbox/idempotency/reconciliation, không cố giữ local DB transaction mở xuyên HTTP.

### 7.3. Reactive transaction cần reactive resource manager

Với R2DBC:

```java
return transactionalOperator.transactional(
        orderRepository.findById(id)
                .flatMap(order ->
                        inventoryClient.reserve(order)
                                .flatMap(receipt ->
                                        orderRepository.save(
                                                order.withReceipt(receipt)))));
```

Đây chỉ minh họa composition với reactive repository và reactive transaction operator; transaction giữ resource qua network wait có thể kéo dài, tăng connection hold và tạo distributed consistency issues. Không đưa outbound HTTP call vào reactive DB transaction dài nếu có thể tách workflow thành intent → remote action → finalize.

### 7.4. ThreadLocal, MDC, SecurityContext và tracing

Blocking code thường dựa vào ThreadLocal/MDC/SecurityContextHolder. Reactive pipeline có thể đổi threads giữa operators; không giả định ThreadLocal được giữ tự động.

- Dùng Reactor Context cho reactive request-scoped metadata.
- Dùng Spring Security reactive context integration khi chạy WebFlux.
- Bật Micrometer Context Propagation/Observation theo Spring Boot version khi cần bridge sang ThreadLocal APIs.
- Đảm bảo tracing context được propagate qua outbound WebClient và blocking scheduler.
- Không đặt access token, PII hoặc payload lớn vào MDC/Context.

Kiểm thử correlation IDs, security principal và tenant context sau scheduler switch; context leak giữa requests là lỗi correctness/security.

## 8. Adapter để chuyển đổi không làm lan reactive type khắp codebase

### 8.1. Giữ business port ổn định

Nếu service hiện tại imperative, định nghĩa interface theo business contract:

```java
public interface InventoryGateway {
    Reservation reserve(ReserveCommand command);
    InventoryItem findItem(String itemId);
}
```

Implementation blocking dùng RestClient:

```java
public final class RestInventoryGateway
        implements InventoryGateway {
    private final RestClient client;

    public RestInventoryGateway(RestClient client) {
        this.client = client;
    }

    @Override
    public InventoryItem findItem(String itemId) {
        return client.get()
                .uri("/v1/items/{id}", itemId)
                .retrieve()
                .body(InventoryItem.class);
    }

    @Override
    public Reservation reserve(ReserveCommand command) {
        return client.post()
                .uri("/v1/reservations")
                .body(command)
                .retrieve()
                .body(Reservation.class);
    }
}
```

Reactive implementation nên có port reactive riêng nếu callers thực sự reactive:

```java
public interface ReactiveInventoryGateway {
    Mono<InventoryItem> findItem(String itemId);
    Mono<Reservation> reserve(ReserveCommand command);
}
```

Đừng tạo interface generic trả `Object` hoặc dùng raw `Publisher` để che khác biệt semantics. Blocking contract và reactive contract có cancellation, error timing và transaction boundaries khác nhau; tên interface/type rõ giúp caller chọn đúng.

### 8.2. Không cố implement blocking interface bằng `block()` ở mọi method

Một adapter:

```java
public final class BlockingFacade {
    private final ReactiveInventoryGateway reactive;

    public InventoryItem findItem(String id) {
        return reactive.findItem(id).block();
    }
}
```

Có thể dùng ở **imperative boundary** trên servlet/platform/virtual thread nếu có timeout/deadline và caller không phải event-loop; nhưng nó vẫn block. Không expose facade này vào reactive service hoặc gọi từ event-loop.

### 8.3. Chọn một trong hai ranh giới rõ ràng

**Mô hình A — imperative service:**

```text
MVC Controller
  -> InventoryGateway (blocking)
      -> RestClient / blocking SDK
  -> JPA transaction
```

**Mô hình B — reactive service:**

```text
WebFlux Controller
  -> ReactiveInventoryGateway (Mono/Flux)
      -> WebClient
  -> R2DBC / reactive dependencies
```

**Mô hình C — hybrid có boundary:**

```text
WebFlux Controller
  -> Reactive service
      -> WebClient (non-blocking)
      -> bounded scheduler -> legacy JPA/SDK
```

Mô hình C có thể hữu ích trong migration, nhưng cần metrics riêng cho blocking scheduler queue, thread capacity và transaction duration. Nếu phần lớn workload vẫn block, cân nhắc giữ MVC/imperative stack thay vì xây hybrid phức tạp.

### 8.4. Facade không nên nuốt cancellation

Nếu reactive caller cancel, pipeline WebClient có thể cancel network exchange; nhưng một blocking JDBC call đã chạy trên worker có thể không dừng ngay. Adapter phải xác định cancellation semantics, query timeout và cleanup. Không tuyên bố end-to-end cancellation chỉ vì return type là Mono.

## 9. Chuyển đổi theo từng giai đoạn

### 9.1. Strangler migration

```mermaid
flowchart TD
    A["Business service"] --> B["Inventory port"]
    B --> C{"Implementation selected"}
    C --> D["Existing blocking client"]
    C --> E["New WebClient adapter"]
    D --> F["Partner API"]
    E --> F
    G["Metrics / contract tests"] --> B
    H["Feature flag / traffic routing"] --> C
```

Giữ một business port và chuyển implementation từng endpoint/traffic class. Không thay toàn bộ module cùng lúc nếu chưa có baseline, test coverage và rollback path.

### 9.2. Giai đoạn 0 — Inventory hiện trạng

Lập danh sách:

- Client/library và version.
- Endpoints, method, request/response sizes.
- Call rate, concurrency, p95/p99, error/timeout/retry.
- Auth, TLS, proxy, cookie và redirect policies.
- Connection pools, executor, timeouts.
- Body handling: aggregate, stream, multipart.
- Callers: MVC, batch, scheduler, event consumer, WebFlux.
- Downstream dependencies: JPA/JDBC, R2DBC, blocking SDK.

Ghi cả behavior ngầm của interceptor/error handlers và connector. Không chỉ grep class RestTemplate; một wrapper có thể che transport thật.

### 9.3. Giai đoạn 1 — Chốt mục tiêu và quyết định

Ví dụ mục tiêu:

```text
Current:
  1,000 concurrent requests
  1,000 servlet worker threads near saturation
  70% time waiting for inventory HTTP response

Target:
  reduce platform thread occupancy
  preserve p99 and business correctness
  bounded outbound concurrency
  no increase in provider 429/503
```

Đây là ví dụ mục tiêu, không phải hứa hẹn WebClient sẽ đạt kết quả đó. Nếu bottleneck thực là DB locks, provider quota hoặc CPU decode, chuyển HTTP API có thể không giải quyết.

### 9.4. Giai đoạn 2 — Xây client cấu hình tập trung

Tạo một WebClient bean theo provider/service alias với:

- Base URL cố định và URI construction an toàn.
- TLS/trust, proxy, authentication theo service.
- Connection provider/pool có lifecycle.
- Connect/response/deadline settings.
- Codec max memory và response body size policy.
- Observation/metrics/tracing.
- Redirect/retry policy explicit.

Không dựng WebClient mới cho mỗi request. Nếu cần traffic class khác, tạo client riêng với resource budgets rõ.

### 9.5. Giai đoạn 3 — Migrate một endpoint read-only

Bắt đầu từ GET idempotent, response nhỏ và contract ổn định. So:

- URI, headers, auth/cookies.
- Status/error mapping.
- JSON/null/empty semantics.
- Timeout/cancellation.
- Retry/redirect behavior.
- Metrics/trace spans.

Không bắt đầu bằng payment/upload/streaming POST phức tạp nếu chưa có test side effects.

### 9.6. Giai đoạn 4 — Migrate writes có kiểm soát

Với POST/PUT:

- Stable idempotency key theo logical operation.
- Request body repeatability/streaming semantics.
- Response parse và outcome-unknown handling.
- Không retry mù khi timeout sau khi gửi body.
- Reconciliation/status lookup nếu provider hỗ trợ.

Giữ side-effect semantics tương đương trước/sau; một HTTP 200 ở client mới không chứng minh business result giống client cũ.

### 9.7. Giai đoạn 5 — Migrate callers

Chuyển controller/service layer sang reactive chỉ khi các dependencies downstream có cách xử lý phù hợp. Nếu caller imperative, có thể giữ blocking gateway và RestClient. Nếu cần WebClient trong một MVC app, đánh giá liệu có lợi ích thật khi cuối cùng vẫn block servlet thread.

### 9.8. Giai đoạn 6 — Rollout theo traffic

Dùng feature flag/route config để chuyển từng traffic class hoặc một phần instances. Không dual-send write requests đến hai clients để so kết quả; có thể tạo duplicate side effects. Shadowing chỉ phù hợp với read-only/idempotent requests đã được provider cho phép, và phải loại bỏ sensitive data/extra load.

### 9.9. Giai đoạn 7 — Remove legacy path sau khi ổn định

Chỉ xóa implementation cũ sau khi:

- Traffic đã chuyển hết.
- Metrics/error semantics ổn định.
- Rollback window kết thúc.
- Không còn hidden callers.
- Operational runbook cập nhật.
- Contract/security/performance tests pass.

Giữ adapter cũ lâu dài cũng có thể hợp lý nếu có một số callers imperative và một số callers reactive; tránh ép một abstraction duy nhất làm cả hai mà che blocking behavior.

## 10. Cấu hình WebClient có kiểm soát

### 10.1. Tái sử dụng WebClient

```java
@Configuration
class InventoryHttpConfiguration {
    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .defaultHeader("Accept", "application/json")
                .build();
    }
}
```

Trong Spring Boot, inject builder đã được auto-configure giúp giữ customizers/Observation tùy version. Nếu tự gọi `WebClient.builder()`, bạn có thể bỏ qua customizers, codecs, observations hoặc connector configuration mà ứng dụng kỳ vọng. Đừng assume mọi builder có cùng behavior; kiểm bean thực tế.

### 10.2. Connector và connection pool

Nếu dùng Reactor Netty, có thể cấu hình `ConnectionProvider`/`HttpClient`:

```java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider pool = ConnectionProvider.builder("inventory")
        .maxConnections(64)
        .pendingAcquireMaxCount(128)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient netty = HttpClient.create(pool)
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(3));

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

Đây là ví dụ Reactor Netty API; overloads và default values phụ thuộc Reactor Netty version. `maxConnections` không đồng nghĩa max concurrent HTTP/2 streams; pending acquire là hàng chờ cần bounded. Phải tính capacity theo tổng replicas, provider quota và bulkhead. Khi application shutdown, dispose connection provider nếu lifecycle không được Spring quản lý tự động.

### 10.3. Không tune pool chỉ theo số threads

Pool size không cần bằng event-loop count hoặc servlet threads. Sizing dựa vào remote latency, provider quota, response body lifetime, HTTP/2 multiplexing và số replicas. Một pool lớn có thể tạo quá nhiều concurrent calls và làm upstream overload.

### 10.4. Codec và body limits

WebClient codec config:

```java
WebClient smallJsonClient = WebClient.builder()
        .codecs(codecs -> codecs.defaultCodecs()
                .maxInMemorySize(512 * 1024))
        .build();
```

`maxInMemorySize` giới hạn một số codec aggregation paths, không phải universal hard cap cho mọi bytes trên network hay decoded body. Nếu migration làm đổi auto-decompression/body handler, phải test encoded/decoded size budgets và streaming resource cleanup.

### 10.5. Redirect và auth

Đặt redirect policy explicit ở connector. Với authenticated partner API, thường bắt đầu bằng redirect disabled rồi chỉ cho phép documented destinations. Không giả định Spring WebClient facade tự loại bỏ mọi custom auth headers khi redirect. Token, cookies, tenant headers và custom API keys phải scoped theo destination.

## 11. Error mapping khi chuyển từ RestTemplate sang WebClient

### 11.1. Khác biệt giữa exception models

RestTemplate/RestClient thường throw exception trong synchronous call path; WebClient trả publisher và error xuất hiện khi subscribe. Do đó:

- `try/catch` quanh lúc tạo Mono không bắt lỗi xảy ra khi subscription.
- `retrieve()` mặc định ánh xạ 4xx/5xx thành WebClient response exception theo Spring behavior.
- `onStatus` cho phép map response statuses thành domain errors.
- Transport errors (DNS, connect, TLS, timeout) là nhóm khác HTTP status.
- Cancellation không nhất thiết là error signal.

### 11.2. Map status thành domain exception

```java
Mono<InventoryItem> findItem(String id) {
    return webClient.get()
            .uri("/v1/items/{id}", id)
            .retrieve()
            .onStatus(status -> status.value() == 404,
                    response -> Mono.error(
                            new ItemNotFoundException(id)))
            .onStatus(status -> status.is5xxServerError(),
                    response -> response.createException()
                            .map(InventoryUnavailableException::new))
            .bodyToMono(InventoryItem.class);
}
```

Ví dụ cho thấy mapping theo status; production cần giới hạn error-body size, không log body nguyên vẹn, phân biệt 429/503/504 và không map mọi 5xx thành cùng một retryable error nếu contract khác nhau.

### 11.3. `exchangeToMono` khi cần status/body control

```java
Mono<InventoryItem> findItem(String id) {
    return webClient.get()
            .uri("/v1/items/{id}", id)
            .exchangeToMono(response -> {
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToMono(InventoryItem.class);
                }
                if (response.statusCode().value() == 404) {
                    return response.releaseBody()
                            .then(Mono.error(
                                    new ItemNotFoundException(id)));
                }
                return response.createException()
                        .flatMap(Mono::error);
            });
}
```

Đoạn code minh họa status branches; error body vẫn phải có budget/contract phù hợp. `exchangeToMono` quản lý body release theo lifecycle của returned publisher trong Spring API; nếu tự consume raw DataBuffer/stream, trách nhiệm ownership khác. Không trả `ClientResponse` ra ngoài rồi giữ body sau khi callback kết thúc.

### 11.4. Transport error không có HTTP status

Ví dụ:

| Failure | HTTP status có không? | Mapping gợi ý |
| --- | --- | --- |
| DNS resolution | Không | DependencyConnectFailure |
| TCP connect refused/timeout | Không | DependencyConnectFailure |
| TLS certificate/handshake | Không | DependencyTlsFailure |
| Pool acquire timeout | Không | LocalCapacityFailure |
| Response timeout | Có thể chưa có headers | DependencyTimeout |
| HTTP 429/503 | Có | RateLimited/DependencyUnavailable |
| JSON decode error | Có thể 2xx | DependencyContractFailure |
| Body size limit | Có thể 2xx | DependencyResponseTooLarge |
| Cancel | Không nhất thiết | Propagate cancellation |

Không biến local pool acquire timeout thành “provider trả 503”. Status và error origin cần chính xác để metrics, retries và incident runbook đúng.

### 11.5. Không catch lỗi ở thời điểm tạo publisher

Phản mẫu:

```java
try {
    return webClient.get().uri("/v1/items/42")
            .retrieve().bodyToMono(InventoryItem.class);
} catch (RuntimeException ex) {
    return Mono.error(new InventoryUnavailableException(ex));
}
```

Nhiều transport/decoding errors xảy ra sau khi subscribe nên không nằm trong try/catch này. Dùng `onErrorMap`/`onErrorResume` đúng loại error trong pipeline, hoặc xử lý ở controller/global reactive exception handler. Không catch mọi Throwable rồi đổi thành empty response.

### 11.6. Giữ semantics null/empty

Blocking client có thể trả `null` khi 204/no body tùy API; reactive client thường biểu diễn absence bằng `Mono.empty()` hoặc response status semantics. `Mono<Void>` completion cũng khác empty DTO. Migration phải quy định:

- 204 có phải success không?
- 404 có phải empty result hay domain not-found?
- Empty body trong 200 có hợp lệ không?
- JSON `null` khác body không tồn tại như thế nào?
- Empty Flux là empty collection hay not-found?

Viết contract tests cho các trường hợp này; không để migration đổi business behavior âm thầm.

## 12. Timeout, deadline và cancellation

### 12.1. Một timeout duy nhất không bao phủ mọi stage

Xác định rõ:

- Queue/admission wait.
- Connection pool acquire.
- TCP connect/TLS.
- Response headers.
- Body idle/read.
- Decode/process.
- Overall business deadline.

Các timeouts ở connector khác nhau có semantics khác nhau; không gọi `responseTimeout` là total request deadline nếu nó chỉ đo khoảng chờ response hoặc read inactivity theo implementation.

### 12.2. Reactor timeout cho một Mono

```java
Mono<ItemDto> item = webClient.get()
        .uri("/v1/items/{id}", id)
        .retrieve()
        .bodyToMono(ItemDto.class)
        .timeout(Duration.ofSeconds(3));
```

Đây là timeout ở reactive publisher boundary. Với Mono, timeout có thể giới hạn tổng thời gian đến khi publisher phát terminal signal; với Flux, `timeout(Duration)` mặc định thường giới hạn khoảng cách giữa signals chứ không nhất thiết là tổng duration. Nếu cần deadline tuyệt đối cho stream, tạo deadline rõ và test.

### 12.3. Timeout không chứng minh remote chưa xử lý

Client cancel/timeout sau khi POST body đã gửi có thể xảy ra sau khi provider đã commit side effect. Migration không được đổi sang retry tự động vô điều kiện. Giữ idempotency key, operation ID, status lookup và reconciliation theo contract.

### 12.4. Cancellation propagate tới transport

Khi caller hủy subscription:

- WebClient có thể cancel underlying exchange theo connector semantics.
- Response body/DataBuffers cần được release.
- Pool/stream capacity phải được trả về.
- Blocking task đã bắt đầu có thể không dừng ngay.
- Remote server có thể vẫn xử lý request đã nhận.

Test cancellation ở wire-level; đừng chỉ assert Reactor subscriber nhận cancel signal.

### 12.5. Không dùng `block(Duration)` thay cho overall deadline của business workflow

`block(Duration)` giới hạn caller wait tại boundary, nhưng underlying operation/cancellation/resource semantics phải được kiểm chứng. Nếu có nhiều retries/fan-out/DB writes, tổng business operation có thể dài hơn. Truyền remaining deadline xuyên stages thay vì reset full timeout ở mỗi call.

## 13. Concurrency, fan-out và backpressure

### 13.1. Parallel calls không miễn phí

Giả sử một order cần gọi 10 partner endpoints:

```java
Mono<List<ItemDto>> items = Flux.fromIterable(itemIds)
        .flatMap(this::findItem)
        .collectList();
```

`flatMap` có thể subscribe nhiều inner publishers đồng thời. Overload mặc định và semantics tùy operator; không mặc định đây là concurrency an toàn cho provider. Đặt giới hạn rõ:

```java
Mono<List<ItemDto>> items = Flux.fromIterable(itemIds)
        .flatMap(this::findItem, 8)
        .collectList();
```

Concurrency 8 là ví dụ. Cần thêm max item count, deadline và cancellation. `collectList()` vẫn giữ toàn bộ kết quả trong heap; nếu list có thể lớn, xử lý theo stream/batch.

### 13.2. `flatMap`, `concatMap` và `flatMapSequential`

| Operator | Behavior | Khi dùng |
| --- | --- | --- |
| `flatMap` | Inner publishers có thể chạy song song; output theo thứ tự hoàn tất | Independent calls, không yêu cầu thứ tự |
| `concatMap` | Subscribe inner publisher lần lượt | Cần ordering/serialize side effects |
| `flatMapSequential` | Có concurrency nhưng phát kết quả theo thứ tự nguồn | Muốn parallel work nhưng giữ output order |

Giữ thứ tự output không đồng nghĩa side effects remote được serialize. Với writes, idempotency và provider ordering semantics vẫn cần thiết.

### 13.3. Backpressure chỉ hiệu quả nếu downstream tôn trọng demand

Reactive Streams truyền demand từ downstream upstream; một operator như `onBackpressureBuffer` có thể tạo queue. Nếu buffer không bounded, backpressure biến thành memory growth. Nếu downstream ghi DB blocking, event-loop có thể bị chặn. Nếu downstream quá chậm, stream có thể giữ HTTP connection lâu hơn.

### 13.4. Giới hạn in-flight operations

Ngoài `flatMap(concurrency)`, có thể cần:

- Bulkhead permits theo provider/traffic class.
- Shared rate limiter theo API key/quota.
- Max active downloads/uploads.
- Bounded queue + explicit rejection/defer.
- Overall deadline.

`flatMap(concurrency)` giới hạn concurrency trong một subscription, không nhất thiết là **global concurrency** giữa hàng trăm incoming requests. Cần shared bulkhead/rate limiter cho provider-wide cap.

### 13.5. Little's Law để suy concurrency ban đầu

Trong hệ thống ổn định:

\[
L = \lambda W
\]

Nếu provider nhận 200 calls/s, mean service time 100 ms:

\[
L = 200 \times 0.1 = 20
\]

Khoảng 20 requests in-flight trung bình. Đây không phải max pool sizing; cần headroom, tail latency, burst, retries, per-pod replicas và provider limits. Dùng load tests để xác định cap.

### 13.6. Streaming và downstream demand

Một `Flux<DataBuffer>` có thể giảm aggregate heap nếu consumer ghi/parse theo chunks. Nhưng nếu consumer chậm, connection/stream có thể bị giữ lâu; nếu code `collectList()` hoặc buffer unbounded, memory benefit mất. Theo dõi active stream count, bytes/s, buffer queue và body completion.

## 14. Retry, redirect và idempotency khi migration

### 14.1. Không tự thêm retry vì reactive có `retryWhen`

Một retry operator resubscribe upstream; với WebClient cold publisher, điều đó thường tạo HTTP request mới. Nếu method POST và provider đã xử lý request đầu, retry có thể tạo duplicate side effect.

### 14.2. Retry có điều kiện

Chỉ retry khi:

- Failure class retryable theo contract (ví dụ connect error/503).
- Method/operation idempotent hoặc provider hỗ trợ idempotency key.
- Remaining deadline và retry budget còn.
- Có exponential backoff + jitter hoặc `Retry-After`.
- Không retry local policy/security errors, invalid payload hoặc 403.

### 14.3. Ví dụ retry có giới hạn cho GET

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<ItemDto> findItem(String id) {
    return webClient.get()
            .uri("/v1/items/{id}", id)
            .retrieve()
            .bodyToMono(ItemDto.class)
            .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                    .maxBackoff(Duration.ofSeconds(1))
                    .jitter(0.5)
                    .filter(this::isRetryable));
}
```

Đây là ví dụ minh họa cho GET idempotent. `isRetryable` phải loại trừ auth/codec/size/contract/security errors; retries còn phải tuân quota và global budget. `Retry.backoff(2, ...)` nghĩa là tối đa hai retries sau lần đầu theo Reactor Retry API, không phải hai total attempts.

### 14.4. Redirect không phải retry

Redirect là follow-up theo response Location; retry là gửi lại operation do lỗi/response retryable. Migration cần kiểm tra cả hai:

- Redirect auto-follow disabled/enabled và credential stripping.
- 301/302/303/307/308 method/body semantics.
- Retry attempts và total deadline.
- Request body repeatability.
- Cross-origin authorization/token audience.

Không đặt retry operator bên ngoài một client auto-follow mà không hiểu số network hops thực tế.

### 14.5. POST với idempotency key

```java
Mono<Reservation> reserve(ReserveCommand command, String key) {
    return webClient.post()
            .uri("/v1/reservations")
            .header("Idempotency-Key", key)
            .bodyValue(command)
            .retrieve()
            .bodyToMono(Reservation.class);
}
```

Key phải đại diện một logical operation ổn định qua retries/restarts; không sinh key mới mỗi subscription. Nếu publisher có thể được subscribe hai lần, cùng body/key có thể gửi hai requests; đảm bảo single subscription hoặc idempotency contract rõ.

### 14.6. Tránh retry ở nhiều tầng cùng lúc

Nếu WebClient retry 3 lần, gateway retry 2 lần và caller retry 3 lần, worst-case network attempts có thể nhân lên. Ghi retry ownership, total budget và attempts per logical operation; chỉ một layer nên sở hữu retry chính hoặc các budgets phải phối hợp.

## 15. Request/response body semantics trong migration

### 15.1. Aggregation vs streaming

RestClient có thể trả DTO/byte[] đồng bộ; WebClient có thể trả Mono DTO hoặc Flux stream. Khi chuyển, kiểm:

- Response body được aggregate ở đâu?
- Có decoded size limits không?
- Charset/Content-Encoding/Content-Type xử lý giống nhau không?
- Error bodies có được consume/release?
- Streaming response lifetime ai sở hữu?
- Cancellation có đóng stream và trả pool capacity không?

### 15.2. Không đổi response thành Flux mà vẫn aggregate

Phản mẫu:

```java
Mono<List<ItemDto>> all = webClient.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToFlux(ItemDto.class)
        .collectList();
```

Đây vẫn giữ tất cả items trong memory. Nếu endpoint trả một JSON array lớn, khả năng streaming phụ thuộc codec/format và token boundaries; một JSON array có thể được decode thành stream elements với codec phù hợp, nhưng tổng record count/bytes vẫn cần cap. Pagination/NDJSON thường tạo boundary rõ hơn.

### 15.3. Request body repeatability

`bodyValue(dto)` thường serialize từ object khi request được tạo/subscribed; body publishers có thể có semantics replayability khác nhau. Với `InputStream`, file stream hoặc custom `BodyInserter`, xác định có thể đọc lại khi retry/redirect hay không. Không giả định reactive body luôn replay được.

### 15.4. Multipart và upload

WebClient multipart có thể dùng `BodyInserters.fromMultipartData(...)`, nhưng file part nên stream từ resource có lifecycle rõ. Giới hạn per-file/total bytes, upload concurrency và temp disk. Không load file lớn vào byte[] chỉ để dùng reactive API.

### 15.5. Error body và DataBuffer

Khi dùng `onStatus`/`exchangeToMono`, error response cũng cần bounded parsing. Không đọc error body vô hạn hoặc bỏ qua body mà không release theo API contract. Nếu dùng raw DataBuffer, reference-counted buffers cần release đúng.

## 16. Authentication, headers và context

### 16.1. Token provider có thể imperative

Nếu token retrieval dùng blocking SDK/secret store, không gọi trực tiếp trên event-loop. Có thể isolate trong bounded scheduler hoặc dùng reactive token provider; cache/refresh phải có single-flight và audience/scope đúng.

### 16.2. Không copy incoming Authorization một cách mù quáng

Inbound user token không mặc định là outbound partner token. Dùng token exchange/client credentials theo service policy. Redirect không được tự chuyển token sang host mới; custom filters cần check approved service alias/origin.

### 16.3. Headers theo từng request

WebClient có `defaultHeader` cho headers thật sự mặc định và an toàn. Headers thay đổi theo tenant/user/request nên set trong request builder/filter với scope rõ, không giữ mutable global headers giữa concurrent requests. Không đặt PII/token vào default header bean dùng chung.

### 16.4. Reactor Context thay ThreadLocal assumptions

```java
Mono<OrderView> pipeline =
        Mono.deferContextual(context -> {
            String correlationId =
                    context.getOrDefault("correlationId", "unknown");
            return inventoryClient.findItem("item-42")
                    .map(item -> enrich(item, correlationId));
        });

return pipeline.contextWrite(context ->
        context.put("correlationId", correlationId));
```

Đây là ví dụ context propagation trong một reactive pipeline. Reactor Context gắn với subscription, không phải một global map; không lưu mutable per-request state dùng chung. Context propagation sang ThreadLocal-based logging/security libraries cần integration/config phù hợp.

### 16.5. Cookies và tenant isolation

Cookie jar là stateful resource. Nếu WebClient dùng cookie handler/shared connector, kiểm scope/domain/path/secure và partition theo principal/tenant nếu business yêu cầu. Với service-to-service bearer auth, có thể không cần cookies. Migration không được vô tình đổi cookie persistence semantics.

### 16.6. Tracing và observation

Dùng Spring Observation/Micrometer instrumentation tương thích với Spring Boot builder/connector. Kiểm trace propagation qua WebClient và blocking scheduler; không tạo span thủ công trùng lặp. Metric tags low-cardinality, không dùng full URL, user ID, token hay order ID.

## 17. Configuration parity: giữ behavior trước/sau

### 17.1. Lập bảng mapping

| Concern | Blocking client cũ | WebClient mới | Bằng chứng |
| --- | --- | --- | --- |
| Base URL/URI templates | RestTemplate URI builder | `uri(...)` builder | Contract test encoded query/path |
| Headers/defaults | Interceptor | default headers/filter | Wire assertions |
| Authentication | Authenticator/interceptor | ExchangeFilterFunction/token provider | Audience/challenge tests |
| TLS/trust | Request factory/SSL context | connector SSL config | TLS/mTLS tests |
| Proxy | JVM/client proxy config | connector proxy config | Proxy fixture |
| Redirect | Client-specific defaults | Connector followRedirect policy | A/B redirect tests |
| Connect timeout | Request factory | Reactor Netty/JDK connector | Delayed connect test |
| Response timeout | Blocking client config | Connector/operator deadline | Slow header/body tests |
| Error mapping | ResponseErrorHandler/exception | `onStatus`/`exchangeToMono` | 4xx/5xx contract tests |
| Body limits | Message converter/body handler | codecs/stream counters | Large body tests |
| Retry | Interceptor/service policy | `retryWhen`/resilience layer | Attempts/idempotency tests |
| Pool | Connection manager | ConnectionProvider/connector | Pending/acquire metrics |
| Metrics/tracing | Interceptors/Observation | Observation/connector | Trace/metrics parity |

### 17.2. URI encoding có thể khác

Path variables/query parameters có thể được encode khác giữa RestTemplate/RestClient/WebClient URI builders. Test:

- Space, plus, slash, percent-encoded values.
- Unicode/IDN.
- Repeated query params.
- Empty/null values.
- Reserved characters.
- Base URL path prefix.

Không concatenate strings vào URL; dùng URI builder và contract tests ở wire level.

### 17.3. Default headers và content negotiation

Kiểm Accept, Content-Type, Accept-Encoding, User-Agent, correlation/tracing headers. Client cũ có thể tự thêm gzip, WebClient connector mới có thể khác. Thay đổi content negotiation có thể làm server trả payload lớn hơn hoặc media type khác.

### 17.4. Connection pool semantics

Pool cũ và Reactor Netty pool không có cùng khái niệm max/per-route/idle/leased. Đặc biệt HTTP/2 streams khác socket connections. Không copy số `maxConnections` trực tiếp; benchmark và tính toàn fleet.

### 17.5. TLS/proxy parity

Không chỉ chuyển trust store file. Kiểm hostname verification, client certificate alias, SNI, proxy CONNECT, trust chain, TLS protocols/ciphers và certificate rotation. Test trên đúng connector; WebClient không tự dùng mọi JVM global properties giống request factory cũ trong mọi cấu hình.

## 18. Testing: chứng minh hai implementations tương đương

### 18.1. Contract tests ở business port

Nếu có blocking và reactive implementations, viết cùng bộ contract scenarios cho:

- URL/path/query encoding.
- Headers/authentication.
- 2xx, 204, 400, 401, 403, 404, 429, 5xx.
- Empty body, JSON null, malformed JSON, wrong Content-Type.
- Timeout, DNS/connect/TLS errors.
- Redirect statuses và credential behavior.
- Body size/stream/cancellation.
- Retry count/idempotency semantics.

Contract test không nên chỉ assert DTO happy path; migration dễ làm đổi error mapping, null semantics và request headers.

### 18.2. MockWebServer với WebClient thật

Ví dụ dùng MockWebServer 4.x và Reactor Netty:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class InventoryWebClientTest {
    @Test
    void sendsExpectedRequestAndDecodesResponse()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"item-42\",\"available\":true}"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<InventoryItem> result = client.get()
                    .uri("/v1/items/{id}", "item-42")
                    .header("X-Client", "inventory-adapter")
                    .retrieve()
                    .bodyToMono(InventoryItem.class);

            StepVerifier.create(result)
                    .assertNext(item -> {
                        assertEquals("item-42", item.id());
                        assertTrue(item.available());
                    })
                    .verifyComplete();

            RecordedRequest request =
                    server.takeRequest(1, java.util.concurrent.TimeUnit.SECONDS);
            assertNotNull(request);
            assertEquals("GET", request.getMethod());
            assertEquals("/v1/items/item-42", request.getPath());
            assertEquals("inventory-adapter",
                    request.getHeader("X-Client"));
        }
    }
}
```

Đây là connector-level test; dependencies phải tương thích với MockWebServer version và Spring/Reactor version. Với production custom connector/TLS/proxy/pool, cấu hình fixture tương ứng; test trên builder mặc định không chứng minh custom production connector.

### 18.3. Test không có request trước subscription

```java
Mono<InventoryItem> publisher = client.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(InventoryItem.class);

assertEquals(0, server.getRequestCount());

StepVerifier.create(publisher)
        .expectNextCount(1)
        .verifyComplete();

assertEquals(1, server.getRequestCount());
```

Đây là test giúp nhận diện cold publisher và tránh subscribe thừa. Không gọi `subscribe()` trong service chỉ để “bắt đầu request” rồi trả publisher lần nữa.

### 18.4. Test error mapping

Enqueue 404/429/503/500:

- 404 map đúng domain not-found.
- 429 giữ Retry-After và không retry trước thời gian được phép.
- 503 retry chỉ khi operation/policy cho phép.
- 500 body quá lớn bị giới hạn, không aggregate vô hạn.
- Malformed JSON 200 là contract error, không empty success.

Assert số requests bằng `server.getRequestCount()` để phát hiện retries/duplicate subscriptions.

### 18.5. Test cancellation và response body lifecycle

Mock server trả slow body; subscribe rồi cancel. Verify:

- Downstream nhận cancellation.
- Active streams/in-flight metrics trở về baseline.
- DataBuffers được release.
- Không có background processing/duplicate request tiếp tục ngoài ý muốn.
- Một request nhỏ sau đó có thể sử dụng client/pool bình thường.

Không assert socket count phải bằng 0 vì keep-alive idle connections có thể vẫn được pool giữ lại bình thường.

### 18.6. Test blocking isolation

Đặt một fake blocking dependency chờ latch có kiểm soát. Xác minh:

- Nó chạy trên scheduler/thread pool được chỉ định.
- Không chạy trên `reactor-http-nio-*` event-loop.
- Scheduler active/queue/rejection có giới hạn.
- Khi scheduler đầy, behavior là reject/fail/defer rõ, không tạo threads vô hạn.

### 18.7. Test transaction boundaries

Kiểm tra JPA transaction chỉ mở trong callable/imperative service boundary; không giữ connection/row lock khi WebClient chờ remote. Với R2DBC, kiểm transaction lifecycle và connection hold time; tránh outbound HTTP chậm trong reactive DB transaction dài.

### 18.8. Load test A/B

So sánh client cũ và mới dưới cùng:

- Arrival rate/concurrency model.
- Payload distribution.
- TLS/proxy/provider endpoint.
- CPU/memory/container limits.
- Response latency distribution.
- Retry/redirect/error rates.
- DB and other dependencies.

Metrics so sánh: business goodput, p50/p95/p99, platform threads, CPU, heap/GC, direct memory, pool pending, provider 429/503, attempts per operation. Không kết luận WebClient thắng chỉ vì số threads giảm.

## 19. Observability cho migration

### 19.1. Đo logical operation và HTTP attempt riêng

```text
integration.operation.duration
integration.http.client.attempt.duration
integration.http.client.attempts
integration.http.client.retry.count
integration.http.client.cancelled
integration.http.client.pool.pending
integration.blocking.scheduler.active
integration.blocking.scheduler.queued
integration.blocking.scheduler.rejected
```

Đây là metric names gợi ý, không phải tất cả đều là meter mặc định. Giữ tags low-cardinality: provider alias, operation class, method, status class, outcome và client implementation. Không tag raw URL, order ID, user ID hoặc token.

### 19.2. Thread model dashboard

Theo dõi:

- Servlet worker active/max/queue nếu MVC.
- Reactor Netty event-loop threads/lag.
- Bounded scheduler active/queued/rejected.
- Virtual thread count/parking khi dùng Java 21+.
- CPU/throttling và GC pauses.
- HTTP connection pool active/idle/pending.

Một số event-loop metrics không có sẵn ở mọi version/connector; nếu không có, dùng JFR/thread dumps và custom instrumentation phù hợp.

### 19.3. Trace propagation

Mỗi outbound HTTP attempt nên có client span với peer/service alias, method, URI template, status/error class và timing. Khi retries, mỗi attempt cần được nhận diện đúng; không tạo một span giả bao tất cả nếu cần thấy từng attempt. Redact sensitive headers/query/body.

### 19.4. Error origin

Phân biệt:

- Local bulkhead/queue rejection.
- Local connection pool acquire timeout.
- DNS/connect/TLS failure.
- Upstream HTTP 4xx/5xx.
- Codec/deserialize/body size failure.
- Cancellation/client deadline.
- Business validation/persistence failure.

Không map tất cả thành “provider unavailable”; nếu migration thay error classes, dashboard và alert cũ có thể sai.

### 19.5. Compare old/new traffic

Có thể gắn tag implementation `rest-client`/`web-client` trên internal metrics. Không gửi cùng side-effecting request tới cả hai implementations để so sánh. Với read-only traffic, shadow requests cần được provider cho phép và có rate cap để không tạo tải gấp đôi.

## 20. Rollout, rollback và data correctness

### 20.1. Canary theo operation

Bắt đầu với một endpoint read-only:

```text
week 0: baseline old client
canary 1%: compare response/error/latency
canary 5%: inspect pool/thread/CPU/GC
canary 25%: verify provider quota and p99
canary 50%: verify fleet capacity
100%: only after rollback window and SLO stable
```

Tỷ lệ và thời gian tùy risk/traffic. Với provider sandbox hoặc nội bộ, có thể chạy nhanh hơn; với partner quota thấp, canary nhỏ hơn. Tính tổng load của cả old + new clients.

### 20.2. Rollback phải là configuration switch đã test

Feature flag có thể chọn implementation cho business port. Kiểm tra trước:

- Flag có thể đổi an toàn khi đang có in-flight operations?
- Pool/client cũ còn sống trong rollback window?
- Có duplicate scheduled jobs hoặc listeners không?
- Idempotency keys/checkpoints có dùng chung không?
- Config/TLS/auth của hai clients có cùng policy không?

Không xóa implementation cũ trước khi rollback window đóng.

### 20.3. Không dual-write để so sánh

Gửi cùng POST đến cả RestClient và WebClient có thể tạo hai reservations/payments. Chỉ shadow những reads/idempotent operations mà provider cho phép; với writes, dùng test sandbox hoặc synthetic contract tests.

### 20.4. Checkpoint và partial results

Nếu một reactive pipeline xử lý 1000 records và bị cancel sau record 600, cần lưu checkpoint/reconciliation rõ. Không coi publisher cancellation là “không có record nào xử lý”. Side effects đã phát ra trước cancellation có thể đã commit.

### 20.5. Operational readiness

Trước 100% rollout:

- Runbook xử lý event-loop blocking và scheduler saturation.
- Dashboards cho HTTP pool, event-loop, blocking scheduler và logical latency.
- Alerts cho cancellation/timeout/retry amplification.
- Debug procedure cho Reactor stack traces và context.
- Owner hiểu reactive semantics và cancellation.
- Capacity model tính cả old/new implementations trong giai đoạn overlap.

## 21. Các phản mẫu khi chuyển từ blocking sang WebClient

### 21.1. Thay RestTemplate bằng WebClient rồi gọi `block()` ở mọi nơi

**Vấn đề:** Giữ thread chờ như cũ nhưng thêm reactive complexity.  
**Cách xử lý:** Dùng RestClient cho imperative app hoặc migrate end-to-end khi có lợi ích.

### 21.2. Gọi `block()` trên event-loop

**Vấn đề:** Event-loop bị chặn, nhiều requests cùng chậm.  
**Cách xử lý:** Compose publisher; nếu cần blocking, offload bounded scheduler hoặc dùng imperative boundary.

### 21.3. Gọi JPA trực tiếp trong `map`

**Vấn đề:** JDBC blocking chạy trên event-loop.  
**Cách xử lý:** Isolate bằng bounded scheduler hoặc giữ service imperative.

### 21.4. Subscribe thủ công rồi return cùng publisher

**Vấn đề:** Hai subscriptions có thể gửi hai HTTP requests.  
**Cách xử lý:** Compose một pipeline, để framework subscribe.

### 21.5. Dùng `collectList()` cho stream không giới hạn

**Vấn đề:** Aggregate tất cả data trên heap.  
**Cách xử lý:** Streaming consumer, pagination và total size/record limits.

### 21.6. Dùng `flatMap` không giới hạn cho fan-out

**Vấn đề:** Quá nhiều in-flight requests làm provider 429/503.  
**Cách xử lý:** Per-subscription concurrency + global bulkhead/rate limiter.

### 21.7. Nghĩ `boundedElastic` là vô hạn

**Vấn đề:** Queue/thread capacity vẫn hữu hạn; overload chỉ chuyển vào scheduler.  
**Cách xử lý:** Dedicated bounded scheduler, queue/reject metrics và admission.

### 21.8. Giữ transaction JPA quanh reactive publisher

**Vấn đề:** Imperative transaction thread-bound không tự theo subscription.  
**Cách xử lý:** TransactionTemplate trong blocking boundary hoặc reactive transaction manager với reactive resources.

### 21.9. Dùng ThreadLocal làm per-request context

**Vấn đề:** Thread switch gây mất context hoặc leak giữa requests.  
**Cách xử lý:** Reactor Context và context propagation integration.

### 21.10. Retry mọi error

**Vấn đề:** Retry codec/4xx/POST side effects và nhân tải.  
**Cách xử lý:** Filter lỗi retryable, idempotency, backoff, jitter, deadline.

### 21.11. Không test body/cancellation

**Vấn đề:** Response stream bị giữ, pooled DataBuffers leak.  
**Cách xử lý:** Wire-level cancellation/slow-body tests và pool metrics.

### 21.12. Không so sánh error semantics

**Vấn đề:** 404/204/empty/malformed JSON đổi thành empty success.  
**Cách xử lý:** Contract tests và domain error mapping.

### 21.13. Tạo WebClient mới mỗi request

**Vấn đề:** Pool/client lifecycle và connection reuse không ổn định.  
**Cách xử lý:** Reuse singleton client beans theo provider/traffic class.

### 21.14. Tăng maxConnections để “tận dụng non-blocking”

**Vấn đề:** Provider overload, quota tăng và tail latency xấu hơn.  
**Cách xử lý:** Capacity planning toàn fleet, bulkhead và load test.

### 21.15. Coi WebClient là thay thế trực tiếp của mọi feature RestTemplate

**Vấn đề:** Redirect/auth/cookie/proxy/URI encoding/codec defaults có thể khác.  
**Cách xử lý:** Configuration parity matrix và integration tests trên connector thật.

### 21.16. Dùng `onErrorResume` trả empty object cho mọi lỗi

**Vấn đề:** Che outage/contract failure, job báo completed sai.  
**Cách xử lý:** Map typed errors và propagate failure phù hợp domain.

### 21.17. Đo chỉ HTTP attempt, bỏ logical operation

**Vấn đề:** Retries có vẻ nhiều success trong khi business goodput thấp.  
**Cách xử lý:** Đo operation success/failure, attempts và reconciliation.

### 21.18. Dual-send POST trong canary

**Vấn đề:** Duplicate side effects.  
**Cách xử lý:** Canary một implementation cho một request; shadow reads có kiểm soát.

### 21.19. Không có rollback path

**Vấn đề:** Khi event-loop/scheduler/pool gặp sự cố, không quay lại client cũ an toàn.  
**Cách xử lý:** Feature flag, giữ old adapter trong rollback window và kiểm test switch.

### 21.20. Chọn reactive chỉ vì “mới hơn”

**Vấn đề:** Tăng cognitive/operational cost mà không cải thiện bottleneck thật.  
**Cách xử lý:** Chọn theo workload, architecture, SLO, team skills và measured benefit.

## 22. Bài tập tình huống kèm hướng giải

### A — Ứng dụng MVC/JPA, mỗi request gọi một partner

Team muốn thay RestClient bằng WebClient vì nghe nói non-blocking nhanh hơn.

**Đáp án:** Trước tiên đo servlet thread occupancy, outbound latency, concurrency và CPU. Nếu cuối cùng vẫn block để gọi JPA, RestClient có thể đơn giản hơn; cân nhắc Java 21 virtual threads nếu thread pressure là vấn đề. WebClient có ý nghĩa hơn nếu request path có thể trả publisher và dependencies downstream cũng async.

### B — WebFlux controller nhưng JPA blocking

Controller trả Mono, trong `map` gọi repository JPA.

**Đáp án:** Đưa JPA vào dedicated bounded scheduler/imperative service boundary hoặc chuyển sang reactive persistence nếu phù hợp. Đo scheduler queue và JDBC pool; không chạy blocking trên event-loop.

### C — `block()` ném lỗi trên reactor-http-nio

Một developer gọi WebClient từ WebFlux service rồi block.

**Đáp án:** Compose publisher bằng flatMap/map và trả Mono/Flux tới framework. Nếu phải gọi blocking API, isolate source bằng scheduler bounded; không block event-loop.

### D — WebClient tạo hai POSTs

Code gọi `subscribe()` để ghi log, rồi return cùng Mono cho controller.

**Đáp án:** Hai subscriptions có thể phát hai HTTP requests. Đưa logging vào `doOnNext/doOnError/doFinally` phù hợp và để framework subscribe một lần; dùng idempotency làm lớp bảo vệ bổ sung.

### E — CPU thấp, boundedElastic queue tăng

JPA calls được offload nhưng pool có 8 workers và query mất 3 giây.

**Đáp án:** Blocking scheduler là bottleneck, có thể do DB/query/connection pool. Kiểm Hikari pending, query/lock và scheduler queue; không chỉ tăng scheduler threads vì DB capacity vẫn hữu hạn.

### F — HTTP pool pending tăng sau chuyển WebClient

Code dùng `collectList()` và downstream xử lý chậm.

**Đáp án:** Body/streams có thể giữ connection lâu, hoặc nhiều requests in-flight. Đo body completion/active streams/pending acquire, stream/page và giới hạn concurrency.

### G — WebClient migration giảm thread count nhưng p99 tăng

Event-loop CPU thấp nhưng một callback chạy blocking file I/O.

**Đáp án:** Thread count không đủ đo hiệu năng. Dùng JFR/thread dumps/event-loop lag; offload blocking I/O bounded, đo goodput và tail latency.

### H — 401 refresh chạy nhiều lần

Filter token được đặt global và mỗi retry subscription gọi refresh provider.

**Đáp án:** Single-flight token refresh theo audience/client registration, bounded retry, tránh per-subscription refresh storm; kiểm wire requests và token scopes.

### I — 404 trước đây trả null, giờ trả exception

RestTemplate cũ dùng custom error handler, WebClient mới dùng retrieve default.

**Đáp án:** Chốt domain contract: 404 là not-found, empty result hay error. Viết onStatus mapping và contract tests; không để null/empty/error đổi âm thầm.

### J — 204 khiến bodyToMono DTO trả empty

Business code gọi `block()` rồi dereference null.

**Đáp án:** `Mono` empty có thể trả null ở blocking boundary; reactive path cần switchIfEmpty/defaultIfEmpty hoặc explicit no-content semantics. Không tạo DTO rỗng để che lỗi nếu 204 không hợp lệ.

### K — POST timeout rồi retry tạo duplicate reservation

Client migration đổi timeout nhưng giữ retry tự động.

**Đáp án:** Timeout không chứng minh provider chưa commit. Dùng stable idempotency key, status lookup/reconciliation và retry chỉ theo contract.

### L — Fan-out 1000 item dùng flatMap

Một subscription gửi hàng nghìn requests đồng thời.

**Đáp án:** Set per-subscription concurrency, global bulkhead/rate limiter, max item count và deadline; đánh giá provider-wide quota qua toàn fleet.

### M — MVC service dùng WebClient rồi block

Team kỳ vọng giảm servlet worker threads nhưng số worker vẫn max.

**Đáp án:** `block()` giữ servlet thread. Hoặc giữ RestClient/imperative design, hoặc chuyển endpoint/controller sang WebFlux end-to-end; so sánh virtual threads nếu mục tiêu là giảm platform-thread cost.

### N — Context correlation ID mất sau scheduler switch

MDC chỉ set trong ThreadLocal ở controller.

**Đáp án:** Dùng Reactor Context, Spring/Micrometer context propagation và bridge MDC theo integration. Test trace/correlation xuyên WebClient và blocking scheduler; không dùng static mutable ThreadLocal.

### O — JPA transaction không bao reactive request

`@Transactional` method trả Mono và DB write chạy sau subscription.

**Đáp án:** Transaction imperative có thể kết thúc khi method trả publisher. Dùng TransactionTemplate bên trong blocking callable hoặc reactive transaction manager với reactive resource; không giữ DB transaction qua HTTP wait.

### P — Canary gửi cùng POST bằng hai clients

Team muốn so response RestClient/WebClient bằng cách gọi cả hai.

**Đáp án:** Có thể tạo duplicate side effects. Shadow reads chỉ khi provider cho phép và quota đủ; writes chạy một implementation cho mỗi logical operation, dùng sandbox/contract tests.

### Q — URI query khác sau migration

Giá trị chứa space, plus và slash được encode khác.

**Đáp án:** Dùng URI builder và wire-level contract tests cho reserved characters, repeated params, Unicode và base path; không nối string URL.

### R — Response 500 body lớn gây OOM

WebClient error handler đọc toàn bộ body để tạo exception.

**Đáp án:** Bounded error body preview/codec limits, không log raw body, classify status; response body cần cleanup.

### S — Redirect cross-origin gửi API key

Connector mới auto-follow và custom filter gắn key cho mọi request.

**Đáp án:** Explicit redirect policy, exact origin allowlist, credential-scoped clients/filter, A/B MockWebServer test; không forward custom secret.

### T — Virtual threads so với WebClient

App MVC/JPA có 5.000 concurrent I/O waits nhưng business code blocking.

**Đáp án:** Benchmark virtual threads + RestClient với WebFlux/WebClient end-to-end; đo platform/virtual thread behavior, DB pool, HTTP pool, memory, p99 và team operational cost. Không chọn theo số threads đơn lẻ.

### U — Migration pass unit tests nhưng fail production TLS

Mock server tests chỉ dùng HTTP loopback; production dùng mTLS/proxy.

**Đáp án:** Thêm HTTPS test CA/mTLS/proxy CONNECT tests, verify hostname/SNI/cert selection/trust chain; không dùng TrustAll để làm tests xanh.

### V — Reactor retry khiến số requests tăng gấp ba

Client cũ retry một lần ở service layer; mới retry hai lần trong WebClient và caller vẫn retry.

**Đáp án:** Lập retry ownership map, tính worst-case attempts, chỉ định một retry layer chính hoặc budgets phối hợp; metric attempts per logical operation.

### W — Blocking scheduler queue không giới hạn

Legacy SDK chậm, hàng nghìn tasks chờ trong boundedElastic/custom pool.

**Đáp án:** Bounded queue/rejection, admission control, timeout và durable defer. Không queue unbounded; expose queue age/rejected metrics.

### X — Reactive pipeline bị cancel sau remote write

Caller disconnect, nhưng provider đã nhận POST.

**Đáp án:** Cancellation không rollback remote side effect. Persist operation intent/idempotency key trước call, reconcile trạng thái sau cancel/timeout; không coi cancel là “chưa làm”.

### Y — Chọn WebClient chỉ để streaming file

Một MVC service tải file và ghi thẳng vào disk.

**Đáp án:** WebClient streaming có thể phù hợp nếu downstream xử lý reactive/backpressure. Nhưng JDK HttpClient/OkHttp/RestClient response stream cũng có thể stream; chọn API dễ quản lý file quota, cancellation, deadline và team skill, không phải vì nhãn reactive.

### Z — Team không đọc được Reactor stack traces

Incident khó debug hơn sau migration.

**Đáp án:** Bổ sung training, checkpoint/log correlation, Reactor debugging tools khi cần, JFR/thread dump runbook, metrics theo stage và ownership. Complexity vận hành là một phần của quyết định kỹ thuật.

## 23. Checklist trước khi chọn WebClient

### Nhu cầu reactive

- [ ] Có workload/concurrency evidence cho thấy blocking thread occupancy là bottleneck?
- [ ] Có nhiều outbound I/O hoặc streaming/backpressure/cancellation cần compose?
- [ ] Caller có thể trả/compose Mono/Flux thay vì block ngay?
- [ ] Các downstream dependencies có reactive APIs hoặc blocking isolation plan?
- [ ] Team có khả năng debug Reactor, scheduler, context và cancellation?
- [ ] Đã so sánh với RestClient/JDK async/virtual threads?

### Blocking boundaries

- [ ] Không có JDBC/JPA/legacy SDK blocking trên event-loop.
- [ ] Blocking work được isolate trên bounded scheduler/executor.
- [ ] Scheduler queue/rejection/active threads có metrics và cap.
- [ ] Imperative transaction nằm trong đúng thread boundary.
- [ ] ThreadLocal/MDC/SecurityContext được propagate an toàn.
- [ ] Không gọi `block()` trên Reactor event-loop.

### HTTP reliability

- [ ] Reuse WebClient/connector/pool theo service/traffic class.
- [ ] Connection/stream limits và provider-wide bulkhead đã sizing.
- [ ] Timeout/deadline bao pool, connect, headers, body và retries.
- [ ] Redirect/auth/cookies/TLS/proxy behavior explicit.
- [ ] Retry budget/idempotency/body repeatability được kiểm tra.
- [ ] Codec/decoded body limits và streaming cleanup đúng.
- [ ] Error/empty/204/404 semantics tương đương client cũ.

### Migration

- [ ] Inventory mọi callers, endpoints và implicit interceptors/config.
- [ ] Có business port/adapter và không lan reactive types không cần thiết.
- [ ] Có config parity matrix.
- [ ] Bắt đầu với read-only/low-risk endpoint.
- [ ] Contract tests chạy trên actual connector.
- [ ] Load tests so goodput/p95/p99/CPU/memory/pool/provider quota.
- [ ] Canary/feature flag và rollback path đã test.
- [ ] Không dual-send side-effecting writes.
- [ ] Old implementation chỉ xóa sau rollback window.

## 24. Lưu đồ lựa chọn và chuyển đổi

```mermaid
flowchart TD
    A["Need an outbound HTTP client"] --> B{"Application already reactive end-to-end?"}
    B -- "Yes" --> C["Use WebClient with connector/pool policy"]
    B -- "No" --> D{"Need async composition, streaming or cancellation?"}
    D -- "No" --> E["Use RestClient / blocking client"]
    D -- "Yes" --> F{"Can downstream stay non-blocking?"}
    F -- "Yes" --> C
    F -- "No" --> G{"Can blocking boundary be isolated safely?"}
    G -- "Yes" --> H["Hybrid WebClient + bounded scheduler"]
    G -- "No" --> I["Keep imperative flow; consider virtual threads / JDK async"]
    C --> J["Parity + contract tests"]
    H --> J
    E --> J
    I --> J
    J --> K["Canary one low-risk operation"]
    K --> L{"SLO and correctness stable?"}
    L -- "No" --> M["Rollback and investigate"]
    L -- "Yes" --> N["Expand rollout by traffic class"]
    N --> O["Remove old path after rollback window"]
```

Lưu đồ là khung ra quyết định, không phải quy tắc cứng. Một ứng dụng hybrid có thể hợp lý nếu blocking boundary nhỏ và được kiểm soát; nếu hầu hết pipeline vẫn block, imperative stack thường dễ vận hành hơn.

### 24.1. Câu hỏi trong code review

1. **WebClient có được subscribe đúng một lần cho mỗi logical operation không?**
2. **Có bất kỳ blocking call nào chạy trên Reactor event-loop không?**
3. **Ai sở hữu timeout, retries, redirect, body lifecycle và cancellation?**
4. **Imperative transaction và ThreadLocal context có vượt qua thread switch sai cách không?**
5. **Behavior của URI, headers, status, null/empty, auth, TLS và pool có parity với client cũ không?**
6. **Canary/rollback có thể chuyển implementation mà không duplicate side effects không?**
7. **Có bằng chứng SLO/goodput cải thiện đủ để trả chi phí complexity không?**

## 25. Kết luận

**Chọn WebClient khi có nhu cầu reactive và quản lý chuyển đổi blocking** là một quyết định kiến trúc, không phải thay tên HTTP library. WebClient phù hợp khi ứng dụng có reactive composition thực sự, cần nhiều outbound I/O đồng thời, streaming/backpressure/cancellation và các dependencies có thể tiếp tục non-blocking. Với ứng dụng Spring MVC/JDBC/JPA imperative, RestClient hoặc blocking client vẫn là lựa chọn đơn giản; Java 21 virtual threads cũng đáng benchmark khi mục tiêu là giảm platform-thread pressure mà vẫn giữ code imperative.

Khi migration, giữ business port ổn định và chuyển từng endpoint theo hướng strangler. Xác định rõ blocking boundaries; không chạy JDBC/JPA, file I/O, `Future.get()` hoặc `block()` trên Reactor event-loop. Nếu phải giữ legacy blocking code, isolate bằng bounded scheduler/executor, đặt queue/concurrency limits, quản lý transaction trên đúng thread và test cancellation/context propagation.

WebClient không thay thế các nguyên tắc HTTP reliability: pool/stream capacity, deadlines, size limits, redirect/auth/TLS, retry/idempotency và observability vẫn phải explicit. So sánh implementations bằng contract tests và load tests trên connector thực; rollout qua canary/feature flag, không dual-send writes, giữ rollback path cho tới khi behavior ổn định.

**Nguyên tắc cuối:** chọn mô hình phù hợp với toàn bộ call path. Nếu reactive có thể đi xuyên controller, service, HTTP và persistence, WebClient có thể đem lại lợi ích rõ. Nếu pipeline vẫn phải block ở hầu hết các bước, hãy giữ imperative design hoặc isolate blocking có giới hạn. Migration chỉ thành công khi business correctness, goodput, tail latency và khả năng vận hành đều được giữ hoặc cải thiện.
