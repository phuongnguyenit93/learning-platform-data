# Phân biệt subscription với thời điểm tác dụng phụ thực sự xảy ra

> **Chương:** WebFlux và reactive  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp để xác minh sự tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học liên hệ JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ kiểm thử ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **assembly** (xây dựng publisher), **subscription** (đăng ký tiêu thụ), **execution** (thực thi IO/tác dụng phụ), **terminal signal** và **commit**.
2. Giải thích vì sao một phương thức trả về `Mono`/`Flux` có thể **chưa hề ghi database, gọi HTTP hay publish Kafka**, và vì sao một số tác dụng phụ lại xảy ra **trước** khi subscription.
3. Dùng `Mono.defer`, `Mono.fromSupplier`, `flatMap`, `then` và các hook `doOn...` đúng mục đích; tránh dùng `subscribe()` bên trong business service/controller để “kích hoạt” công việc bị tách khỏi luồng.
4. Viết `StepVerifier` kiểm chứng giá trị, lỗi, hoàn tất và hủy subscription, không đánh đồng một hook được gọi với dữ liệu đã commit.
5. Viết integration test WebFlux với `WebTestClient`, PostgreSQL/R2DBC và Testcontainers, sau đó truy vấn **trạng thái đã lưu thực** theo business key.
6. Phân tích retry, double subscription, cancellation, timeout, backpressure và transaction reactive trong các tình huống có tác dụng phụ không thể lặp an toàn.
7. Tổ chức fixture, deadline, idempotency và cleanup để reactive integration test không flaky trong CI.

## 1. Câu hỏi trung tâm: “đã gọi method” hay “đã thực hiện tác dụng phụ”?

Giả sử ứng dụng Spring WebFlux nhận yêu cầu tạo đơn hàng:

```text
POST /orders
  -> OrderHandler/OrderController
  -> OrderService
  -> R2DBC OrderRepository
  -> PostgreSQL
  -> Outbox (để relay gửi Kafka)
```

Repository cung cấp method:

```java
Mono<Order> save(Order order);
```

Khi service thực hiện:

```java
Mono<Order> pending = orderRepository.save(order);
```

biến `pending` chỉ là một đối tượng mô tả luồng xử lý. Với một repository reactive **cold/lazy** thông thường, **chưa thể kết luận** câu `INSERT` đã được gửi đến PostgreSQL. Để dữ liệu có thể được ghi, cần có subscriber thực sự tiêu thụ publisher; sau đó IO, transaction, commit và quan sát kết quả mới diễn ra.

Tuy nhiên, nói “mọi tác dụng phụ reactive đều chờ subscription” cũng **sai**. Java đánh giá biểu thức ở thời điểm gọi method; một hàm có thể thực hiện IO hoặc tăng counter **ngay khi xây dựng publisher** nếu tác giả đặt hành động đó ngoài nguồn lazy.

Vì vậy cần trả lời **hai câu riêng**:

- **Publisher được tạo lúc nào?** Assembly có thể chứa code Java chạy ngay.
- **Tác dụng phụ cụ thể xảy ra lúc nào và đã thành công ở mức nào?** Có thể ở assembly, khi subscribe, khi nhận tín hiệu, khi database commit hoặc ở một consumer bất đồng bộ muộn hơn.

Không gộp năm mốc này thành một từ “reactive chạy rồi”.

## 2. Từ assembly đến commit: năm mốc thời gian

### 2.1. Một dòng thời gian điển hình

```mermaid
sequenceDiagram
    participant T as JUnit / WebTestClient
    participant P as Mono được tạo
    participant S as Subscriber
    participant DB as PostgreSQL / R2DBC
    participant C as Client HTTP
    T->>P: Gọi service.createOrder(request)
    Note over P: Assembly: xây dựng pipeline
    T->>S: subscribe() hoặc StepVerifier.verify()
    S->>P: Yêu cầu tín hiệu và dữ liệu
    P->>DB: Thực hiện SQL theo publisher
    DB-->>P: Kết quả INSERT/UPDATE
    P->>DB: COMMIT transaction (nếu có)
    DB-->>P: Commit thành công
    P-->>S: onNext(OrderResponse), onComplete
    S-->>C: HTTP response theo contract
```

Sơ đồ biểu diễn một **thiết kế đúng chủ đích**, trong đó thao tác database và commit được **compose vào chính publisher**. Một triển khai dùng `subscribe()` ngầm, queue hay publisher nóng có thể có thứ tự khác. Đặc biệt, một HTTP `202 Accepted` có thể được trả **trước** khi worker bất đồng bộ commit hoặc Kafka consumer cập nhật read model.

### 2.2. Bảng phân biệt tín hiệu và bằng chứng

| Mốc | Điều đã chắc chắn | Điều **chưa** được chứng minh |
| --- | --- | --- |
| **Assembly** | Code đã tạo/thu được một publisher | Subscription, truy vấn SQL hoặc HTTP request đã chạy |
| **`onSubscribe`** | Subscriber đã được gắn và có `Subscription` | Tác dụng phụ hoàn tất; transaction đã commit |
| **`onNext`** | Một giá trị đã được phát ra | Mọi side effect liên quan đã commit, trừ khi pipeline bảo đảm rõ |
| **`onComplete`** | Publisher hoàn tất bình thường | Side effect tách bằng `subscribe()` đã hoàn tất; Kafka consumer đã nhận |
| **`onError`** | Luồng kết thúc với lỗi | Không hề có side effect nào trước lỗi |
| **`cancel`** | Downstream yêu cầu hủy và upstream có thể ngừng | Giao dịch ngoài/process từ xa chắc chắn đã rollback |
| **Database COMMIT được xác nhận** | Transaction của database đã commit | External payment/Kafka downstream có cùng atomicity |
| **Read model hội tụ** | Projection đã có trạng thái mong đợi tại thời điểm quan sát | Mọi retry/duplicate/race tương lai đã được loại bỏ |

Một log “subscribed” là dấu hiệu bắt đầu vòng đời tiêu thụ, **không** thay thế assertion trên database.

## 3. Reactive publisher cold, hot và giá trị eager

### 3.1. Cold publisher — mỗi subscription có thể kích hoạt lại nguồn

Một nguồn cold phổ biến tạo một chuỗi xử lý **cho từng subscriber**:

```java
AtomicInteger executions = new AtomicInteger();

Mono<String> createOncePerSubscription = Mono.defer(() -> {
    executions.incrementAndGet();
    return Mono.just("CREATED");
});

assertThat(executions.get()).isZero(); // Chỉ assembly.

StepVerifier.create(createOncePerSubscription)
        .expectNext("CREATED")
        .verifyComplete();

assertThat(executions.get()).isEqualTo(1);

StepVerifier.create(createOncePerSubscription)
        .expectNext("CREATED")
        .verifyComplete();

assertThat(executions.get()).isEqualTo(2); // Subscription thứ hai.
```

Đoạn mã trên là **minh họa chạy trong JUnit method** với Reactor Test, AssertJ, `AtomicInteger` và `Mono` đã import. `StepVerifier.verifyComplete()` thực hiện subscription. Không phải vì biến publisher được khai báo mà counter tự tăng.

Nếu nguồn bên trong là `INSERT`, `HTTP POST` hay gửi Kafka event, subscribe hai lần có thể tạo tác dụng phụ hai lần. Cần thiết kế **idempotency** thay vì ngầm tin publisher luôn “chạy đúng một lần”.

### 3.2. Side effect ở assembly: Java vẫn chạy eager

Phản ví dụ:

```java
String result = remoteClient.chargeSynchronously(request); // ĐÃ gọi ngay.
Mono<String> publisher = Mono.just(result);                // Mới đóng gói.
```

Ngay cả khi không ai subscribe vào `publisher`, `chargeSynchronously` đã chạy. Phiên bản viết gọn sau cũng có hành vi tương tự:

```java
Mono<String> publisher =
        Mono.just(remoteClient.chargeSynchronously(request));
```

Để trì hoãn một hàm đồng bộ đến subscription:

```java
Mono<String> publisher =
        Mono.fromSupplier(() -> remoteClient.chargeSynchronously(request));
```

**Cảnh báo:** `fromSupplier` làm thao tác **lazy** nhưng không khiến thao tác **blocking trở thành non-blocking**. Nếu method gọi HTTP/JDBC đồng bộ, nó vẫn chặn thread thực thi subscription. Trong WebFlux, không được chặn Netty event loop; tốt hơn là dùng WebClient/R2DBC thật. Nếu phải tích hợp một API blocking, cần tách nó sang scheduler thích hợp (ví dụ `Schedulers.boundedElastic()`) và quản lý concurrency/timeouts.

### 3.3. `Mono.defer` cho publisher chỉ được xây dựng khi cần

Khi một hàm đã trả về `Mono`, có thể dùng `Mono.defer` để trì hoãn cả việc gọi hàm tạo publisher:

```java
Mono<Receipt> operation = Mono.defer(() ->
        paymentClient.authorize(request)); // authorize trả Mono<Receipt>.
```

Điều này có ích nếu `authorize(...)` có hành vi phụ trong lúc tạo publisher, hoặc các điều kiện/giá trị cần được lấy lại cho mỗi subscription.

Nhưng một phương thức reactive chuẩn, cold và không có tác dụng phụ lúc assembly có thể đã đủ lazy mà **không cần bọc thêm defer**. Không bọc `Mono.defer` khắp nơi như một nghi thức; hãy xác định chính xác **code nào cần chạy lúc subscribe**.

### 3.4. Hot publisher và nguồn chạy độc lập subscriber

Không phải mọi `Flux` đều cold. Nguồn hot như event stream dùng chung, `Sinks.Many` hoặc pipeline đã được kết nối/chia sẻ có thể phát tín hiệu **không phụ thuộc một subscriber mới**. Subscriber đến trễ có thể bỏ lỡ event, hoặc nhận lại dữ liệu tùy cấu hình replay.

`share()`, `publish().refCount(...)` hoặc `cache()` có semantics chia sẻ/caching khác nhau. Không kết luận “subscribe thêm lần nữa = chắc chắn chạy lại IO” nếu publisher đã được cache/shared/hot.

**Nguyên tắc cho bài test:** Xác định nguồn là cold hay hot, vòng đời của nó do ai quản lý và liệu subscriber mới có thực sự kích hoạt lại tác dụng phụ hay chỉ nhận giá trị đã cache.

## 4. Hiểu hook của Reactor theo tín hiệu thực tế

Các hook giúp quan sát pipeline, nhưng không nên dùng chúng để suy ra atomicity:

| Hook | Thời điểm | Có phải bằng chứng DB commit? |
| --- | --- | --- |
| `doOnSubscribe` | Subscriber đăng ký | **Không** |
| `doOnRequest` | Downstream yêu cầu số lượng dữ liệu | **Không** |
| `doOnNext` | Một `onNext` đi qua hook | **Không**, trừ khi có hợp đồng bổ sung |
| `doOnSuccess` của Mono | Mono hoàn tất thành công với giá trị hoặc rỗng (giá trị có thể là `null`) | **Không** mặc định |
| `doOnError` | Lỗi đi qua hook | **Không**; có thể đã ghi dữ liệu trước đó |
| `doOnCancel` | Nhận tín hiệu cancellation | **Không**; IO xa có thể không hủy kịp |
| `doFinally` | Chuỗi kết thúc bằng complete/error/cancel | Phản ánh loại terminal signal, không phản ánh trạng thái mọi dependency |

Ví dụ để quan sát thứ tự:

```java
Mono<String> operation = Mono.defer(() -> {
    log.info("A: source factory invoked");
    return Mono.just("ok");
})
.doOnSubscribe(s -> log.info("B: subscribed"))
.doOnNext(value -> log.info("C: emitted {}", value))
.doOnSuccess(value -> log.info("D: Mono success"))
.doFinally(signal -> log.info("E: finished with {}", signal));
```

Khi dựng biến `operation`, các hook chưa tự chạy. Khi subscribe, các callback được kích hoạt theo đường tín hiệu thực. **Thứ tự log chính xác giữa các hook phụ thuộc vị trí gắn operator**, vì các hook nằm tại từng điểm của chuỗi, không phải đồng hồ toàn cục.

### 4.1. Tác dụng phụ nghiệp vụ phải được compose

Sai lầm nghiêm trọng:

```java
return orderRepository.save(order)
        .doOnNext(saved -> {
            kafkaPublisher.publish(saved).subscribe(); // Fire-and-forget!
        })
        .map(this::toResponse);
```

Khi `publish(...)` trả `Mono<Void>` rồi tự `subscribe()`:

- Publication chạy ở một **subscription khác** và có thể chưa hoàn tất khi API trả success.
- Lỗi gửi event có thể không tới downstream của request.
- Không có atomicity giữa transaction database và Kafka.
- Test `StepVerifier` của outer Mono có thể pass dù Kafka thất bại.

Nếu mục tiêu nghiệp vụ yêu cầu chờ publish hoàn tất (không mặc nhiên bảo đảm atomicity), compose nó:

```java
return orderRepository.save(order)
        .flatMap(saved ->
                kafkaPublisher.publish(saved)
                        .thenReturn(saved))
        .map(this::toResponse);
```

Nhưng với bài toán cần **atomicity giữa trạng thái đơn hàng và ý định phát event**, transactional outbox thường phù hợp hơn: lưu `orders` và `outbox_events` trong cùng transaction DB; một relay riêng phát Kafka, có idempotency/deduplication ở downstream.

### 4.2. `then` bỏ giá trị, không bỏ tác dụng phụ của upstream

Ví dụ:

```java
Mono<Order> result = repository.save(order)
        .then(Mono.defer(() -> repository.findById(order.id())));
```

`then(...)` **đợi upstream complete** trước khi subscribe vào publisher tiếp theo, nhưng **bỏ qua giá trị** mà upstream phát ra. Nó không làm upstream “không chạy”. Nếu `save` lỗi, pipeline cũng không chạy tiếp `findById` một cách bình thường.

Trong code nghiệp vụ, các toán tử `flatMap`, `then`, `thenReturn` và `zip` phải được chọn theo thứ tự/quan hệ phụ thuộc. Ví dụ, `zip` chỉ phù hợp khi cần kết hợp các nguồn và semantics completion/empty của chúng đã được hiểu rõ; đừng dùng nó để ép các tác dụng phụ bắt buộc chạy nếu một nguồn có thể complete rỗng và làm các nguồn khác bị cancel.

## 5. Subscription không tương đương một HTTP request thành công

Spring WebFlux cho phép controller/handler trả `Mono<ResponseEntity<...>>`. Framework sẽ điều khiển subscription phù hợp với request/response lifecycle. Controller không cần tự `subscribe()`:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    Mono<ResponseEntity<OrderResponse>> create(
            @RequestBody Mono<CreateOrderRequest> requestBody) {
        return requestBody
                .flatMap(orderService::create)
                .map(result -> ResponseEntity
                        .created(URI.create("/orders/" + result.orderId()))
                        .body(result));
    }
}
```

**Giả định:** `CreateOrderRequest`/`OrderResponse` là DTO/record của ứng dụng; `orderService.create(...)` trả publisher chứa kết quả sau khi mọi bước cần đồng bộ đã hoàn tất. Những thành phần này cần được hiện thực trong dự án; code là mẫu minh họa phần WebFlux controller.

### 5.1. Anti-pattern: gọi `subscribe()` rồi trả 201

```java
@PostMapping("/unsafe")
Mono<ResponseEntity<Void>> createWrong(
        @RequestBody CreateOrderRequest request) {
    orderService.create(request).subscribe(); // Mất quản lý lỗi/lifecycle!
    return Mono.just(ResponseEntity.status(201).build());
}
```

Nếu database chưa ghi xong, controller vẫn có thể phát 201. Nếu request bị cancel, tác vụ bị detach vẫn có thể chạy. Nếu DB lỗi, API ngoài cùng có thể không phản ánh lỗi đó.

Dạng đúng là **trả về publisher đã compose**, để WebFlux xử lý subscription và error propagation:

```java
@PostMapping("/safe")
Mono<ResponseEntity<OrderResponse>> createSafely(
        @RequestBody CreateOrderRequest request) {
    return orderService.create(request)
            .map(saved -> ResponseEntity
                    .status(201)
                    .body(saved));
}
```

Khi workflow thực sự bất đồng bộ và API chủ đích chỉ nhận việc, có thể trả `202 Accepted` với tracking ID **sau khi ý định thực hiện đã được lưu bền vững theo hợp đồng** (ví dụ hàng đợi/outbox). Không dùng fire-and-forget memory subscription rồi coi như đã bảo đảm độ bền.

### 5.2. WebTestClient `exchange()` có ý nghĩa gì?

Với một bài test:

```java
webTestClient.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(request)
        .exchange()
        .expectStatus().isCreated();
```

`exchange()` thực sự khởi động tương tác HTTP với client/test server (hoặc mock request pipeline nếu WebTestClient được bind in-process). Nó không phải chỉ tạo một `Mono` rồi bỏ đó. Nhưng việc nhận 201 **không tự xác minh** mọi downstream đã hoàn tất. Cần biết response được tạo **sau** transaction/side effect bắt buộc hay trước tác vụ fire-and-forget.

**Phân biệt cách bind:**

| WebTestClient được bind | Có socket HTTP thật? | Điều có thể chứng minh |
| --- | --- | --- |
| `bindToController(...)` / `bindToApplicationContext(...)` phù hợp WebFlux | Không | Routing, codec, handler/filter trong JVM và bean thật đã nạp |
| `bindToServer().baseUrl(...)` hoặc auto-config vào `RANDOM_PORT` | Có | HTTP client ↔ live server và các bean/dependency thực theo setup |

Chỉ nhìn biến tên `WebTestClient` không đủ để khẳng định đã có HTTP socket.

## 6. Khi nào IO và transaction reactive thực sự xảy ra?

### 6.1. R2DBC không giống JDBC gọi đồng bộ

- `JdbcTemplate` và JPA truyền thống là API blocking; một call trực tiếp thường làm IO trong lời gọi đó.
- `DatabaseClient` của Spring R2DBC và reactive repository thường trả `Mono`/`Flux` mô tả câu SQL. Câu SQL được thực thi khi subscription tiến triển đến thao tác driver.
- Một publisher được subscribe không đồng nghĩa transaction đã commit; cần phân biệt **đã gửi SQL**, **driver xác nhận tác vụ**, **transaction commit** và **downstream nhận tín hiệu hoàn tất**.

Trong Spring WebFlux, sử dụng R2DBC cho đường database reactive tránh chặn event loop. Nếu service dùng JDBC blocking, cần quản lý scheduler thích hợp hoặc xem lại kiến trúc; gắn kiểu trả về `Mono` lên một phương thức JDBC không tự chuyển nó thành non-blocking.

### 6.2. Reactive transaction sử dụng Reactor Context

Spring hỗ trợ reactive transaction khi có `ReactiveTransactionManager` và resource tương thích, ví dụ `R2dbcTransactionManager`. Transaction được truyền qua **Reactor Context**, không dựa trên cùng mô hình ThreadLocal của JDBC transaction imperative.

Ví dụ ý tưởng tạo order và outbox trong cùng transaction:

```java
Mono<OrderResponse> create(CreateOrderRequest request) {
    return Mono.defer(() -> {
        Order newOrder = Order.from(request);

        return orderRepository.save(newOrder)
                .flatMap(saved ->
                        outboxRepository.save(
                                OutboxEvent.orderCreated(saved))
                            .thenReturn(saved));
    })
    .as(transactionalOperator::transactional)
    .map(saved -> new OrderResponse(
            saved.id(), saved.requestId(), "CREATED"));
}
```

**Giả định của mẫu:** `orderRepository` và `outboxRepository` thực sự dùng **cùng R2DBC connection/transaction manager**; `transactionalOperator` là bean `TransactionalOperator` hợp lệ; schema và DTO đã tồn tại. Method này chỉ minh họa cấu trúc, không chứa đầy đủ class/import/application logic.

**Các điểm phải đúng:**

1. `Mono.defer` tránh gọi code xây dựng order sớm nếu cần tạo dữ liệu cho từng subscription.
2. `flatMap` và `thenReturn` buộc lưu outbox nằm trong cùng pipeline, không mở subscription thứ hai.
3. `TransactionalOperator` bao bên ngoài **phần chứa cả hai thao tác** để cùng tham gia một reactive transaction.
4. Nếu một thao tác trong transaction lỗi và manager rollback thành công, test không được thấy chỉ một phần dữ liệu.
5. Commit của transaction phải hoàn tất trước khi chuỗi transactional phát tín hiệu hoàn tất như được thiết kế; không tự suy ra atomicity đối với Kafka hoặc payment provider nằm ngoài DB.

Một outbox row được commit **chưa** đồng nghĩa Kafka đã nhận: relay/consumer là ranh giới bất đồng bộ tiếp theo.

### 6.3. `@Transactional` không phải phép màu cho tác dụng phụ bên ngoài

`@Transactional` trên reactive method có thể áp dụng khi Spring AOP nhận diện method và cấu hình reactive transaction đúng, nhưng:

- Các side effect làm **ngoài publisher** hoặc ở một subscription detached không được bao tự động vào transaction.
- HTTP provider/Kafka không chia sẻ JDBC/R2DBC transaction nếu không có cơ chế phối hợp được thiết kế.
- Subscription bị hủy, retry, timeout và lifecycle request phải được kiểm tra theo semantics driver/transaction manager; không coi mọi cancellation đều rollback được payment đã gửi.

Với integration test gửi HTTP qua `RANDOM_PORT`, `@Transactional` trên **JUnit test method** cũng không tự rollback dữ liệu đã được server xử lý và commit. Hãy cleanup explicit hoặc cấp database/schema test riêng.

## 7. Test đơn vị về *thời điểm*: StepVerifier không chỉ assert giá trị

### 7.1. Xác minh chưa thực thi ở thời điểm assembly

```java
@Test
void deferredSideEffectStartsOnSubscription() {
    AtomicInteger calls = new AtomicInteger();

    Mono<String> work = Mono.defer(() -> {
        calls.incrementAndGet();
        return Mono.just("ok");
    });

    assertThat(calls.get()).isZero();

    StepVerifier.create(work)
            .expectNext("ok")
            .verifyComplete();

    assertThat(calls.get()).isEqualTo(1);
}
```

Đoạn này phân biệt **lúc tạo publisher** với **lúc StepVerifier subscribe**. Nhưng đây mới là side effect **trong bộ nhớ**; nó không thay cho integration test DB/HTTP/Kafka.

### 7.2. Test hoàn tất và lỗi

```java
@Test
void failingPublisherTerminatesWithError() {
    Mono<String> work = Mono.error(
            new IllegalStateException("database unavailable"));

    StepVerifier.create(work)
            .expectErrorMatches(error ->
                    error instanceof IllegalStateException
                    && error.getMessage().contains("database unavailable"))
            .verify();
}
```

`expectErrorMatches` xác minh loại lỗi và đặc tính của exception. Trong integration test production-like, không nên phụ thuộc nguyên văn error message của driver khi nó không thuộc hợp đồng API; hãy assert status hoặc domain error ổn định.

### 7.3. Test cancellation nhưng đừng tự suy diễn “không có side effect”

```java
@Test
void cancellationSignalsDoFinally() {
    AtomicReference<SignalType> termination = new AtomicReference<>();

    Flux<Long> source = Flux.<Long>never()
            .doFinally(termination::set);

    StepVerifier.create(source)
            .expectSubscription()
            .thenCancel()
            .verify();

    assertThat(termination.get()).isEqualTo(SignalType.CANCEL);
}
```

Test trên chứng minh **tín hiệu hủy tới luồng này** và hook quan sát được CANCEL. Nó không chứng minh một SQL đã commit hay một HTTP request đến provider được hoàn tác. Với IO bất đồng bộ thực, cancellation có thể đua với thời điểm commit/call hoàn tất.

### 7.4. Test với thời gian ảo khi thích hợp

`StepVerifier.withVirtualTime(...)` giúp kiểm tra operator dựa trên scheduler/time (delay, interval, timeout) mà không phải ngủ lâu theo thời gian thực:

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofMinutes(5)))
    .expectSubscription()
    .thenAwait(Duration.ofMinutes(5))
    .expectNext(0L)
    .verifyComplete();
```

Virtual time có hiệu lực với các scheduler/operator được cấu hình phù hợp **và publisher nên được tạo trong supplier**. Nó **không** biến PostgreSQL, Kafka, network hoặc payment provider thật thành hệ thống chạy bằng thời gian ảo. Integration test với IO thật vẫn cần deadline và tài nguyên thực sẵn sàng.

## 8. Ví dụ integration test WebFlux + PostgreSQL R2DBC Testcontainers

### 8.1. Hợp đồng giả định và môi trường

Giả sử một ứng dụng Spring Boot WebFlux có:

- `POST /orders` nhận `requestId` (UUID dạng chuỗi), `sku` và `quantity`.
- Controller trả về `Mono<ResponseEntity<OrderResponse>>`, **không** tự gọi `subscribe()`.
- Service dùng R2DBC để ghi `orders(request_id UUID, sku VARCHAR, quantity INTEGER, status VARCHAR)`.
- Với input hợp lệ, việc ghi transaction đã hoàn tất trước khi API trả `201` và body có `requestId`/`status=CREATED`.
- Database được tạo mới bằng PostgreSQL Testcontainers; schema được migration/khởi tạo bằng cơ chế được ứng dụng quản lý **trước khi test chạy**.
- Không có outbox relay/Kafka chạy trong phạm vi ví dụ này. Nếu có, cần kiểm soát background worker và cleanup thêm những bảng liên quan.

**Phụ thuộc mẫu:** Spring Boot hỗ trợ WebFlux, Spring Data R2DBC, PostgreSQL R2DBC driver, Spring Boot Testcontainers integration, JUnit Jupiter, Reactor Test. Một cơ chế JDBC/Flyway hoặc Liquibase có thể cần cấu hình riêng cho schema migration tùy dự án. Không dùng `spring.jpa.hibernate.ddl-auto` như giải pháp khởi tạo schema cho R2DBC.

### 8.2. Kiểm tra HTTP response rồi đọc DB thực

```java
import java.time.Duration;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ReactiveOrderHttpIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired WebTestClient web;
    @Autowired DatabaseClient database;

    @Test
    void httpSuccessMatchesACommittedDatabaseRow() {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-" + UUID.randomUUID();

        try {
            web.post()
                .uri("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of(
                        "requestId", requestId.toString(),
                        "sku", sku,
                        "quantity", 2))
                .exchange()
                .expectStatus().isCreated()
                .expectHeader().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON)
                .expectBody()
                .jsonPath("$.requestId")
                    .isEqualTo(requestId.toString())
                .jsonPath("$.status")
                    .isEqualTo("CREATED");

            // Đây là subscription KHÁC: kiểm tra trạng thái thật của DB.
            StepVerifier.create(database.sql("""
                    SELECT COUNT(*) AS total
                    FROM orders
                    WHERE request_id = :requestId
                      AND sku = :sku
                      AND quantity = 2
                      AND status = 'CREATED'
                    """)
                    .bind("requestId", requestId)
                    .bind("sku", sku)
                    .map((row, metadata) ->
                            row.get("total", Long.class))
                    .one())
                .expectNext(1L)
                .verifyComplete();
        } finally {
            // Chỉ block trong thread điều khiển JUnit, KHÔNG trong event loop.
            database.sql("""
                    DELETE FROM orders WHERE request_id = :requestId
                    """)
                .bind("requestId", requestId)
                .fetch().rowsUpdated()
                .block(Duration.ofSeconds(5));
        }
    }
}
```

**Giới hạn của mẫu:**

- Đây là code **mẫu cho hợp đồng/schema giả định**, không phải class có thể đưa vào mọi repository rồi tự chạy. Cần bảo đảm DTO, handler, migration, transaction, quyền truy cập và driver phù hợp.
- `@ServiceConnection` phụ thuộc Spring Boot/loại container/driver được hỗ trợ. Ví dụ cần Spring Boot 3.1+ và setup hỗ trợ `R2dbcConnectionDetails`. Nếu kết nối R2DBC không tự được cấp, phải đăng ký `spring.r2dbc.*` phù hợp qua `@DynamicPropertySource` và kiểm tra URL/port runtime. Không kết hợp hai nguồn cấu hình trùng nhau một cách mơ hồ.
- Nếu dùng Flyway trên cùng PostgreSQL, Flyway thường cần JDBC datasource/driver riêng; phải bảo đảm JDBC migration và R2DBC repository dùng **cùng database/schema**.
- `@AutoConfigureWebTestClient` với `RANDOM_PORT` cần được cấu hình đúng để client nói chuyện với **live HTTP server**, không phải một mock controller.
- `StepVerifier` ở đây không tạo order; nó subscribe vào **một truy vấn mới** để kiểm tra dữ liệu đã có. Vì vậy HTTP assertion và DB assertion là **hai bằng chứng khác nhau**.
- Cleanup dùng `block(Duration)` **chỉ ở mã test điều khiển**, không đưa `block()` vào controller/service chạy trên Reactor event loop. Nếu có outbox/FK, phải dọn thêm các bảng liên quan theo ownership.
- Nếu API chỉ trả `202` hoặc tạo row bất đồng bộ sau response, `expectNext(1L)` ngay lập tức không phải assertion phù hợp; cần polling/await với deadline và xác định rõ trạng thái cuối.

### 8.3. Vì sao chỉ `StepVerifier.create(service.create(req))` chưa đủ?

Một test gọi thẳng service và verifyComplete có thể chứng minh service publisher chạy và trả đúng giá trị. Nó **chưa** kiểm chứng HTTP binding, codec, filter/security, response status/headers và server socket. Ngược lại, một bài HTTP response test có thể pass dù detached side effect còn chạy nền. Phải chọn kiểm thử đúng ranh giới:

| Mục tiêu | Điểm vào | Bằng chứng tối thiểu |
| --- | --- | --- |
| Reactor operator/chuỗi nguồn | `StepVerifier` vào `Mono`/`Flux` | onNext/onError/onComplete/cancel đúng |
| Service ↔ R2DBC transaction | `StepVerifier` vào service + PostgreSQL thật | Publisher hoàn tất và DB state/constraint đúng |
| WebFlux HTTP contract | `WebTestClient` vào mock context hoặc server | Status, headers, body, codec/security |
| HTTP → DB sau commit | `WebTestClient` live + R2DBC DB thật | Response đúng và row đã commit |
| HTTP → outbox → Kafka → consumer | HTTP + DB/broker/consumer thật | Outbox, publication và downstream state sau hội tụ |

## 9. Retry và resubscription: “thử lại” có thể làm lại tác dụng phụ

### 9.1. `retry` thường resubscribe vào source

```java
Mono<Order> create = orderService.create(request)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100)));
```

Nếu source là cold, một lỗi có thể khiến `retryWhen` **subscribe lại**, dẫn tới thực thi lại phần nguồn. Nếu lần đầu đã thực hiện side effect nhưng lỗi xảy ra khi nhận acknowledgment, lần retry có nguy cơ:

- Tạo thêm order nếu không có unique/idempotency constraint.
- Gửi payment charge lần thứ hai.
- Publish Kafka event trùng.
- Chạy lại SQL insert/outbox một phần.

**Đừng nhầm “resubscribe” với “toàn bộ giao dịch trước đó chắc chắn rollback”.** Lỗi có thể đến sau khi một thao tác ngoài DB đã thành công.

### 9.2. Chống lặp bằng hợp đồng nghiệp vụ

Với Order API:

- Client gửi `Idempotency-Key` hoặc `requestId` duy nhất theo ý định nghiệp vụ.
- Database có unique constraint tương ứng.
- Service phân biệt replay cùng payload với key dùng lại cho payload khác.
- Kafka consumer dùng event ID để xử lý idempotent khi broker có thể giao lại.
- Payment request dùng idempotency key của provider nếu provider hỗ trợ.

Một integration test hữu ích phải tạo trường hợp:

```text
POST cùng requestId lần 1 -> HTTP thành công hoặc timeout ở client
POST cùng requestId lần 2 -> kết quả theo replay contract
DB order rows theo requestId -> đúng 1
Outbox rows cho business event -> không phát sinh duplicate effect
```

Không cần tin vào `Mono.cache()` để giải quyết idempotency xuyên request/pod/process: cache theo một đối tượng publisher **không phải** cơ chế duy trì uniqueness khi ứng dụng restart, chạy nhiều instance hoặc nhận request mới.

## 10. Cancellation, timeout và tác dụng phụ không thể đảo ngược

### 10.1. Vì sao client disconnect không đồng nghĩa rollback?

Trong WebFlux, client có thể hủy yêu cầu hoặc một timeout operator phát cancellation. Hệ thống upstream **có thể** nhận tín hiệu hủy và ngừng xử lý, nhưng:

- Một SQL transaction đã commit không thể “uncommit” chỉ vì client mất kết nối.
- Một HTTP call tới payment provider có thể đã được provider xử lý trước khi kết nối đóng.
- Một Kafka event có thể đã được broker xác nhận.
- Tác dụng phụ trong worker/background subscription không nhất thiết dừng cùng request.

Do đó một bài test chỉ assert `doFinally(CANCEL)` là **chưa đủ** để khẳng định dữ liệu không bị ghi.

### 10.2. Kiểm thử cancellation có kiểm soát

Đối với một luồng test có dependency giả được kiểm soát, có thể yêu cầu cancellation và quan sát hook như ở mục 7.3. Nhưng để kiểm tra HTTP cancellation thật, cần một thiết kế chuyên biệt gồm:

1. Dependency có thể trì hoãn được theo cách xác định.
2. Test gửi request, sau đó hủy client connection/subscription ở thời điểm quan sát được.
3. Ghi lại event/timestamp/correlation ID theo ranh giới.
4. Đợi các tác vụ đang chạy tới trạng thái cuối có deadline.
5. Truy vấn DB/provider stub/broker để xác minh kết quả đúng với **chính sách nghiệp vụ đã thống nhất**, ví dụ “may complete despite disconnect” hoặc “must rollback before commit”.

Không dùng `Thread.sleep` cố định rồi đoán cancellation xảy ra trước commit; đây là nguồn flaky phổ biến trên CI.

### 10.3. `timeout` không thay cho deadline của test

`publisher.timeout(Duration.ofSeconds(2))` có thể phát lỗi timeout và cancel upstream theo Reactor semantics, nhưng không bảo đảm hủy được IO đã commit từ xa. Cần timeout cho client và deadline của kiểm thử, đồng thời định nghĩa hành vi khi kết quả không chắc chắn (`UNKNOWN`, reconciliation, idempotent retry).

## 11. Tác dụng phụ ở các điểm khác nhau trong hành trình bất đồng bộ

```mermaid
flowchart LR
    A["WebTestClient / client"] --> B["WebFlux handler"]
    B --> C["Reactive OrderService"]
    C --> D[("R2DBC PostgreSQL")]
    C --> O["Ghi outbox trong DB"]
    O --> D
    D --> E["Relay polling/CDC"]
    E --> F["Kafka broker"]
    F --> G["Consumer"]
    G --> H[("Read model")]
    B --> I["HTTP 201 / 202"]
    D --> J["DB commit assertion"]
    H --> K["Eventually-consistent assertion"]
```

Với một hệ thống dùng transactional outbox:

| Ranh giới | Lúc nào side effect thật sự được xác nhận? | Cách test |
| --- | --- | --- |
| Reactive service publisher | Sau khi có subscriber và operator nguồn chạy | `StepVerifier` giá trị/tín hiệu/lỗi |
| Ghi `orders` + `outbox_events` | Khi R2DBC transaction commit | Query database thật sau completion |
| HTTP response | Khi client nhận status/headers/body | `WebTestClient.exchange()` và assertions |
| Kafka publication | Khi broker xác nhận publish theo API/acks | Producer/relay integration test |
| Consumer projection | Khi read model thay đổi đúng sau xử lý | Poll downstream với deadline |

**Quan hệ nhân quả cần kiểm chứng:** “DB có outbox row” không đồng nghĩa “Kafka đã nhận”; “Kafka đã nhận” không đồng nghĩa “consumer đã cập nhật projection”. Cả ba là những điểm quan sát riêng trong integration testing.

### 11.1. Polling bất đồng bộ đúng cách

```java
// Minh họa ở thread điều khiển test; query cần chống lỗi missing row.
await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            Long rows = database.sql("""
                    SELECT COUNT(*) AS total
                    FROM order_read_model
                    WHERE request_id = :requestId
                      AND status = 'CREATED'
                    """)
                .bind("requestId", requestId)
                .map((row, metadata) ->
                        row.get("total", Long.class))
                .one()
                .block(Duration.ofSeconds(2));

            assertThat(rows).isEqualTo(1L);
        });
```

**Giả định:** Awaitility đã được khai báo, `DatabaseClient` và table read model tồn tại; đoạn code chạy trong test thread, không trong WebFlux event loop. Không dùng mẫu blocking này trong handler production. Nếu query có khả năng lỗi do schema/connection, cần phân loại lỗi đó thay vì tăng deadline vô hạn.

Có thể dùng các cách polling thuần reactive khi phù hợp; điều quan trọng là **deadline xác định + condition dựa trên trạng thái thật**, không chỉ “đã đợi một số giây”.

## 12. Những bẫy thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Gọi `service.create(req)` rồi không subscribe | Cold publisher không thực thi luồng | Dùng StepVerifier, HTTP request hoặc subscriber thực |
| Cho rằng mọi code trong method trả Mono đều lazy | Java có thể chạy side effect lúc assembly | Dùng `defer`/`fromSupplier` khi cần; tách code eager |
| `Mono.just(blockingCall())` | Blocking call chạy ngay, ngay cả khi không subscribe | Dùng reactive client hoặc defer + scheduler phù hợp |
| `doOnSubscribe` = ghi DB thành công | Chỉ phản ánh bắt đầu subscription | Query DB sau commit |
| `doOnNext` gọi Kafka rồi `subscribe()` | Fire-and-forget, lỗi không được ghép vào kết quả | Compose `flatMap`/`then` hoặc transactional outbox |
| `StepVerifier.create(publisher)` nhưng không `verify` | Chưa chạy kiểm tra/subscription | Gọi terminal verification method |
| Subscribe hai lần cùng cold publisher | Có thể chạy lại side effect | Idempotency/constraint; thiết kế test rõ mỗi subscription |
| Dùng `retryWhen` bừa bãi cho write | Resubscribe có thể tạo duplicate | Idempotency key, error classification, retry policy |
| Dùng `Mono.cache()` thay DB uniqueness | Cache không bảo đảm xuyên process/restart | Unique constraint và hợp đồng replay |
| Dùng `block()` trong WebFlux event loop | Chặn thread, giảm throughput hoặc gây lỗi | Compose reactive; chỉ block ở test thread khi cần |
| `@Transactional` trên JUnit nên HTTP request rollback | Server transaction độc lập với test thread | Cleanup explicit, DB riêng |
| HTTP 202 nghĩa là worker đã commit | Accepted có thể chỉ là xếp hàng | Tracking + polling trạng thái cuối |
| `doFinally(CANCEL)` nghĩa là provider rollback | Cancellation có thể tới sau side effect | Quan sát provider/DB thực |
| `Thread.sleep` để đợi projection | Flaky trên CI | Await/polling với deadline |
| Dùng cùng key/topic giữa các test | Dữ liệu hoặc event bị trộn | UUID/namespace và cleanup có phạm vi |

## 13. Tổ chức JUnit, Spring TestContext và CI

### 13.1. Dependencies minh họa với Gradle

Ví dụ Gradle Kotlin DSL cho ứng dụng reactive dùng R2DBC và PostgreSQL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-data-r2dbc")
    runtimeOnly("org.postgresql:r2dbc-postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Các version cần được quản lý đồng bộ bằng Spring Boot BOM hoặc cấu hình tương thích của dự án. Cấu hình migration và JDBC driver nếu dùng Flyway/Liquibase là trách nhiệm riêng; chỉ thêm R2DBC driver không bảo đảm bảng `orders` được tạo.

### 13.2. Cô lập resource

- **Database:** Testcontainers cấp PostgreSQL thật. Container có thể được share qua test class, nhưng fixture không được share ngẫu nhiên; sinh `requestId`/SKU riêng.
- **Spring context:** Cache context theo cấu hình. Nếu `static @Container` có vòng đời theo class và container dừng khi class kết thúc, `@DirtiesContext(AFTER_CLASS)` có thể tránh tái sử dụng context trỏ tới DB đã dừng, đổi lại thời gian startup.
- **Messaging:** Topic, consumer group và event ID cần namespace phù hợp; một subscriber khác có thể đến trước/sau message.
- **Cleanup:** Sau HTTP server thật, không trông chờ transaction JUnit rollback dữ liệu do server commit. Dọn theo business key hoặc schema riêng, kể cả outbox khi có.
- **Readiness:** Đợi database migration, broker topic/consumer và HTTP server trước hành động. Đợi dữ liệu hội tụ theo điều kiện, không chờ mù.
- **Secret:** Không in connection password, access token hoặc thông tin cá nhân khi test lỗi.

### 13.3. Đọc báo cáo test cho đúng

Nếu một `StepVerifier` pass, có thể kết luận publisher đưa ra chuỗi tín hiệu đúng **cho subscription mà test đã tạo**. Nếu một live `WebTestClient` pass, có bằng chứng HTTP request/response đúng. Nếu DB query và broker/consumer assertions pass, mới có bằng chứng tương ứng cho các side effect đó.

Đừng gộp các mức chứng cứ này thành câu “Reactive test đã pass nghĩa là tất cả side effect đã hoàn tất”.

## 14. Bài tập: phát hiện lỗi fire-and-forget trong Enrollment API

**Bối cảnh:** `POST /enrollments` được viết bằng WebFlux và R2DBC. Khi học viên đăng ký khóa học, ứng dụng cần lưu enrollment và outbox row `EnrollmentCreated` trong cùng transaction, rồi trả `201 Created`. Relay phát event tới Kafka, consumer cập nhật read model bất đồng bộ.

Code ban đầu:

```java
Mono<EnrollmentResponse> enroll(EnrollmentRequest request) {
    Mono<Enrollment> stored = enrollmentRepository.save(
            Enrollment.from(request));

    stored.subscribe(); // Bắt đầu tác dụng phụ độc lập!

    return Mono.just(new EnrollmentResponse(
            request.requestId(), "ENROLLED"));
}
```

### Yêu cầu

1. Chỉ ra thời điểm gọi repository, subscription và khi response có thể được phát.
2. Giải thích vì sao method trên có thể trả success dù SQL chưa commit hoặc đã thất bại.
3. Viết lại logic để lưu enrollment và outbox trong **một reactive transaction**.
4. Xây một `StepVerifier` test chứng minh assembly chưa tự ghi dữ liệu với publisher cold.
5. Xây một WebTestClient integration test trả 201 và truy vấn PostgreSQL sau commit.
6. Tạo một scenario retry/replay với cùng request ID, xác minh không có duplicate enrollment/outbox.
7. Giải thích vì sao DB commit thành công vẫn **không** chứng minh Kafka consumer đã cập nhật read model.

### Hướng giải mẫu

```java
Mono<EnrollmentResponse> enroll(EnrollmentRequest request) {
    return Mono.defer(() ->
            enrollmentRepository.save(Enrollment.from(request))
                    .flatMap(saved ->
                            outboxRepository.save(
                                    OutboxEvent.enrollmentCreated(saved))
                                .thenReturn(saved))
        )
        .as(transactionalOperator::transactional)
        .map(saved -> new EnrollmentResponse(
                saved.requestId(), "ENROLLED"));
}
```

Lời giải giả định hai repository dùng cùng R2DBC transaction manager. Với idempotency, cần constraint phù hợp (ví dụ unique `request_id`) và logic trả kết quả cũ khi replay theo contract, không chỉ bọc source trong `cache()`.

### Ma trận bằng chứng

| Scenario | Hành động | Điều phải assert |
| --- | --- | --- |
| Chỉ assembly | Gọi `enroll(req)` và giữ Mono, chưa subscribe | Không có enrollment/outbox mới (qua DB query độc lập) |
| Một subscription | `StepVerifier.verifyComplete()` hoặc live HTTP request | Enrollment + outbox được commit đúng |
| Replay cùng key | Gửi lại yêu cầu theo hợp đồng | Không phát sinh duplicate effect |
| Outbox insert lỗi | Ép constraint/lỗi tại bước ghi outbox | Enrollment không còn sau rollback, khi transaction đúng |
| Client hủy/timeout | Hủy subscription trước/sát thao tác IO | Quan sát DB state cuối theo policy; không suy từ tín hiệu cancel |
| Relay gửi Kafka | Chạy relay + broker thật | Event đúng key/payload tới broker |
| Consumer xử lý | Nhận event vào consumer thật | Read model hội tụ, chịu được duplicate theo policy |

### Câu hỏi tự đánh giá

1. **Gọi `Mono<Order> pending = repository.save(order)` có chắc đã INSERT không?** Không, với repository reactive cold/lazy thông thường chưa có subscription thực thi.
2. **Có phải mọi side effect đều chờ subscription?** Không; code Java đặt ngoài supplier có thể chạy ở assembly, nguồn hot có thể chạy độc lập subscriber.
3. **`doOnSubscribe` có chứng minh commit chưa?** Chưa, nó chỉ quan sát subscription.
4. **`StepVerifier.verifyComplete()` luôn chứng minh Kafka consumer đã xong?** Không, trừ khi toàn bộ bước đó thực sự được compose vào publisher và có assertion tương ứng.
5. **Vì sao `retryWhen` có thể tạo duplicate?** Vì nó có thể resubscribe vào nguồn cold khiến các side effect chạy lại.
6. **Vì sao không gọi `subscribe()` trong controller?** Vì công việc bị tách khỏi error propagation/request lifecycle; response có thể được gửi trước khi tác dụng phụ hoàn tất.
7. **Có nên dùng `block()` trong WebFlux handler?** Không, vì có thể chặn event-loop thread; ở JUnit thread có thể block có giới hạn nếu phù hợp.
8. **Đối với HTTP 202, khi nào phải chờ DB/projection?** Khi bài test tuyên bố kiểm chứng cả trạng thái cuối của workflow; bản thân 202 chỉ nói yêu cầu được chấp nhận.

## 15. Checklist kiểm tra thời điểm side effect

- [ ] Tôi xác định code nào chạy lúc **assembly** và code nào chỉ chạy khi **subscription**.
- [ ] Tôi biết publisher đang là cold, hot, shared hay cached; không giả định subscribe lần hai luôn như lần đầu.
- [ ] Các thao tác bắt buộc đã được compose bằng `flatMap`/`then`, không dùng `subscribe()` fire-and-forget.
- [ ] `StepVerifier` đã thực sự gọi terminal verify method; assertion bao phủ onNext/onError/onComplete/cancel theo mục tiêu.
- [ ] Tôi không coi `doOnSubscribe`/`doOnNext` là bằng chứng database commit.
- [ ] Với R2DBC, transaction reactive bao phủ đủ thao tác và dùng cùng transaction manager/resource.
- [ ] Không dùng blocking JDBC/HTTP trực tiếp trong Reactor event loop.
- [ ] Retry/replay có idempotency key và unique constraint/deduplication phù hợp.
- [ ] Timeout/cancellation được kiểm tra bằng trạng thái cuối của dependency, không chỉ hook cancel.
- [ ] WebTestClient được bind đúng mock context hoặc live server theo ranh giới cần chứng minh.
- [ ] Response 201/202 được hiểu đúng với thời điểm công việc đã hoàn tất hay mới accepted.
- [ ] Bài HTTP → DB có assertion SQL/R2DBC sau commit, không chỉ kiểm tra JSON response.
- [ ] Bài outbox → Kafka → consumer có assertions riêng cho publication và projection.
- [ ] Database/schema đã được migration và fixture dùng business ID riêng cho mỗi test.
- [ ] Cleanup không dựa vào rollback của JUnit HTTP test và không xóa tài nguyên chia sẻ.
- [ ] CI dùng readiness/await có deadline, không dùng sleep cố định hoặc thời gian chờ vô hạn.
- [ ] Không đưa token/credential vào logs hoặc response khi test thất bại.

## Ghi nhớ

Trong WebFlux, **tạo publisher không đồng nghĩa chạy tác vụ**, **subscribe không đồng nghĩa tác dụng phụ hoàn tất**, và **publisher complete không bảo đảm những việc đã bị tách bằng fire-and-forget cũng complete**. Tuy vậy, không phải mọi thao tác đều lazy: code Java có thể tạo side effect ngay ở assembly, còn hot publisher có vòng đời riêng. Test tốt phải chỉ rõ subscription nào kích hoạt công việc, transaction nào đã commit và ranh giới nào được quan sát. Kết hợp `StepVerifier`, `WebTestClient`, Spring TestContext, R2DBC/PostgreSQL Testcontainers, idempotency và polling có deadline giúp chứng minh **thời điểm lẫn kết quả** của tác dụng phụ một cách ổn định trong CI.
