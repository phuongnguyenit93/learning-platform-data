# StepVerifier để kiểm tra tín hiệu và kết quả bất đồng bộ

Một bài kiểm thử reactive có thể xanh dù luồng chưa chạy đúng. Ví dụ, `assertThat(service.createOrder(request)).isNotNull()` chỉ chứng minh method đã trả về một `Mono`; nó **không** chứng minh repository đã ghi dữ liệu, một HTTP call đã được gửi, hay event đã đi tới broker. Trong Reactor, nhiều publisher là *cold*: công việc được mô tả trước và chỉ bắt đầu khi có subscriber.

`StepVerifier` của thư viện **Reactor Test** cho phép một bài JUnit đóng vai subscriber có kiểm soát: đăng ký vào publisher, yêu cầu dữ liệu, kiểm từng `onNext`, lỗi `onError`, hoàn tất `onComplete`, thời điểm phát tín hiệu và cả hành vi hủy subscription. Đây là cách kiểm thử gần hơn với hợp đồng Reactive Streams so với việc chỉ xem object `Mono`/`Flux` có tồn tại.

Bài thuộc chương **WebFlux và reactive** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Học phần hướng tới kiểm thử tích hợp các tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, kết hợp JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI. Trong bài này, `StepVerifier` là **công cụ kiểm publisher**, còn WebTestClient, R2DBC, broker và container là các lớp cần bổ sung khi mục tiêu kiểm thử vượt ra khỏi pipeline trong JVM.

## 1. Đổi cách nghĩ: reactive publisher là một chuỗi tín hiệu

Theo hợp đồng Reactive Streams, một subscriber nhận quan hệ tín hiệu đại ý:

```text
onSubscribe(subscription)
    |
    +-- subscriber.request(n)
    |       |
    |       +-- onNext(item 1)
    |       +-- onNext(item 2)
    |       +-- ...
    |
    +-- onComplete()     // kết thúc thành công
    hoặc
    +-- onError(error)   // kết thúc bằng lỗi
```

Đối với một subscription hợp lệ, `onNext` xuất hiện 0 hoặc nhiều lần (theo lượng demand), sau đó có **tối đa một terminal signal** là `onComplete` hoặc `onError`. Sau terminal signal không được phát thêm `onNext` hợp lệ. `cancel()` là tín hiệu điều khiển từ subscriber để dừng nhận/tiếp tục xử lý, **không phải** `onComplete`.

| Loại publisher | Hành vi thông dụng | Cần kiểm gì? |
|---|---|---|
| `Mono<T>` có giá trị | `onNext(T) → onComplete` | Giá trị đúng và luồng hoàn tất |
| `Mono.empty()` | `onComplete` không có `onNext` | Không có item, nhưng **hoàn tất** |
| `Mono.error(e)` | `onError(e)` | Đúng loại lỗi/nội dung lỗi |
| `Flux<T>` hữu hạn | 0..N `onNext` rồi `onComplete` | Số lượng, thứ tự, dữ liệu, hoàn tất |
| `Flux.never()` | Không phát item hoặc terminal signal | Kiểm không có tín hiệu trong khoảng hữu hạn, rồi hủy |
| Luồng SSE/stream dài | Có thể liên tục phát `onNext` | Nhận được item cần thiết, sau đó `cancel` |
| Publisher kết nối database/broker | Phát tín hiệu theo I/O bất đồng bộ | Tín hiệu **và** side effect ở ranh giới cần kiểm |

### 1.1. Timeline của một `Mono` và một `Flux`

```mermaid
sequenceDiagram
    participant J as JUnit / StepVerifier
    participant P as Mono hoặc Flux
    J->>P: subscribe()
    P-->>J: onSubscribe()
    J->>P: request(n)
    P-->>J: onNext(order-1)
    opt Flux có nhiều item
        P-->>J: onNext(order-2)
    end
    alt Thành công
        P-->>J: onComplete()
    else Lỗi
        P-->>J: onError(exception)
    end
```

Đọc timeline này giúp tách ba dạng bug:

1. **Sai dữ liệu:** có item nhưng trường hoặc thứ tự sai.
2. **Sai terminal signal:** luồng trả dữ liệu rồi lỗi, hoặc mãi không kết thúc.
3. **Sai điều phối:** producer không tôn trọng demand, chậm bất thường, bị hủy mà vẫn giữ resource.

Test đúng cần khẳng định những tín hiệu mà **contract yêu cầu**, không chỉ khẳng định một giá trị thuận tiện.

## 2. Vì sao chỉ dùng `block()` hoặc `collectList()` là chưa đủ?

Ví dụ dễ gặp:

```java
Mono<Order> result = orderService.find(orderId);

assertThat(result).isNotNull(); // Chỉ kiểm publisher object tồn tại.
```

Đây gần như không phải assertion nghiệp vụ. `Mono` có thể tạo trễ và chỉ phát `onError` sau subscription.

Một cách khác:

```java
Order order = orderService.find(orderId).block();

assertThat(order.getStatus()).isEqualTo("CREATED");
```

`block()` làm một subscriber hoạt động và có thể hữu ích **trong test sync** ở một số trường hợp. Nhưng nó:

- Không mô tả trực tiếp chuỗi `onNext/onComplete` mà test mong đợi.
- Khó thể hiện demand/backpressure, cancellation và các giai đoạn tín hiệu.
- Có thể khiến test treo nếu publisher không bao giờ hoàn tất và không có timeout.
- Không nên được gọi trên non-blocking event-loop thread.
- Có thể che lỗi khi code kiểm giá trị nhưng không quan tâm terminal/cancel semantics.

`StepVerifier` cho phép viết rõ kỳ vọng theo thứ tự. Nó không làm luồng trở nên “integration” tự động: `StepVerifier.create(Mono.just("ok"))` chỉ kiểm publisher in-memory. Khi mục tiêu là API → service → database, phải sử dụng dependency thật thích hợp.

## 3. Chuẩn bị dependency và runner

Trong một dự án Java sử dụng Reactor/Spring WebFlux, `StepVerifier` thuộc artifact `reactor-test` và nên chỉ có mặt ở **test classpath**.

Ví dụ Gradle Kotlin DSL với Spring Boot dependency management phù hợp:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")

    // Nếu cần kiểm database reactive thật:
    // implementation("org.springframework.boot:spring-boot-starter-data-r2dbc")
    // runtimeOnly("org.postgresql:r2dbc-postgresql")
    // testImplementation("org.testcontainers:junit-jupiter")
    // testImplementation("org.testcontainers:postgresql")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Các phiên bản Spring Boot, Reactor Core, Reactor Test, R2DBC driver và Testcontainers phải **tương thích theo BOM/version của dự án**. Không tự ghép API của nhiều major version. Ví dụ Testcontainers theo dòng 1.x có artifact khác một số phiên bản 2.x; phải kiểm tọa độ thực tế của bộ dependency đang dùng.

Import thường gặp:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import java.time.Duration;
```

Một bài test `StepVerifier` không cần `@SpringBootTest` nếu đang kiểm operator thuần. Chỉ khởi động Spring TestContext khi cần dependency injection, cấu hình client, database hoặc messaging nằm trong mục tiêu test.

## 4. Cú pháp nền tảng: `create → expect → verify`

Ví dụ kiểm `Mono` trả một order:

```java
@Test
void emitsOneOrderAndCompletes() {
    Mono<String> source = Mono.just("order-101");

    StepVerifier.create(source)
        .expectNext("order-101")
        .verifyComplete();
}
```

Câu trên khẳng định:

- Có một item mang giá trị `order-101`.
- Publisher kết thúc bằng `onComplete`.
- Không có item bất ngờ trước terminal signal.

`verifyComplete()` là cú pháp tiện lợi tương ứng với việc kỳ vọng hoàn tất rồi verify. Nếu publisher phát `onError` hoặc thêm item, test sẽ fail.

Với `Flux`:

```java
@Test
void emitsItemsInOrderAndCompletes() {
    Flux<String> source =
        Flux.just("CREATED", "PAID", "SHIPPED");

    StepVerifier.create(source)
        .expectNext("CREATED", "PAID", "SHIPPED")
        .verifyComplete();
}
```

**Thứ tự quan trọng**: Reactive Streams không quy định mọi pipeline có thứ tự nghiệp vụ như nhau; thứ tự cụ thể phụ thuộc nguồn/operator. Nếu API cam kết thứ tự sự kiện, hãy assert đúng thứ tự. Nếu không, nên sử dụng assertion phù hợp với contract, chẳng hạn gom tập kết quả **có giới hạn** rồi kiểm nội dung mà không buộc thứ tự.

### 4.1. Không có dữ liệu nhưng hoàn tất khác với bị treo

```java
@Test
void emptyMonoCompletesWithoutValue() {
    StepVerifier.create(Mono.empty())
        .verifyComplete();
}
```

Ngược lại:

```java
@Test
void neverPublisherDoesNotComplete() {
    StepVerifier.create(Flux.never())
        .expectSubscription()
        .expectNoEvent(Duration.ofMillis(100))
        .thenCancel()
        .verify(Duration.ofSeconds(2));
}
```

Trong ví dụ thứ hai, `expectNoEvent` kiểm **không có tín hiệu trong một khoảng thời gian**, rồi test **chủ động cancel**. Nó không chứng minh publisher “không bao giờ” phát trong tương lai vô hạn. `expectNoEvent` cũng tính `onSubscribe` là sự kiện, vì vậy cần `expectSubscription()` trước đó nếu test muốn chờ im lặng sau lúc đăng ký.

## 5. Các thao tác kỳ vọng quan trọng

| API | Ý nghĩa | Khi nên dùng |
|---|---|---|
| `expectSubscription()` | Kỳ vọng subscription trước các item | Test điều phối/demand và `expectNoEvent` |
| `expectNext(value)` | Item tiếp theo phải bằng giá trị đã cho | Kiểm exact value |
| `expectNext(v1, v2)` | Các item phải xuất hiện đúng thứ tự | Event sequence/order |
| `expectNextCount(n)` | Có đúng n item tiếp theo nhưng không xét nội dung | Khi chỉ cần cardinality trung gian |
| `expectNextMatches(predicate)` | Kiểm item tiếp theo thỏa predicate | Kiểm ID, field hoặc điều kiện |
| `assertNext(consumer)` | Chạy assertion trực tiếp lên item | Dùng AssertJ để mô tả nhiều field |
| `consumeNextWith(consumer)` | Tiêu thụ item và chạy callback kiểm tra | Tương tự, chọn API theo version/nhu cầu |
| `expectComplete()` | Kỳ vọng terminal success | Kết hợp `verify()` hoặc `verify(Duration)` |
| `expectError(type)` | Kỳ vọng terminal error theo class | Error contract |
| `expectErrorMatches(predicate)` | Kỳ vọng error thỏa điều kiện | Kiểm code/message/causes phù hợp |
| `thenRequest(n)` | Tăng demand sau các expectation trước | Kiểm backpressure |
| `thenAwait(duration)` | Chờ theo scheduler/time mechanism của verifier | Delay hoặc virtual time |
| `expectNoEvent(duration)` | Không có tín hiệu trong khoảng xác định | Silence/debounce hoặc liveness |
| `thenCancel()` | Cancel subscription | Luồng vô hạn, SSE, giải phóng resource |
| `verify(...)` | Bắt đầu/hoàn tất quá trình xác minh | Giới hạn thời gian test |

Một số API yêu cầu đúng loại bước trong fluent chain; nếu IDE báo không có `verifyComplete` sau một operator nào đó, kiểm lại chain type và Reactor version đang dùng.

### 5.1. `assertNext` làm assertion rõ hơn

Giả sử `OrderResponse` là record:

```java
record OrderResponse(
    String id,
    String customerId,
    int quantity,
    String status
) {}

@Test
void checksOrderFields() {
    Mono<OrderResponse> source = Mono.just(
        new OrderResponse("o-1", "c-1", 2, "CREATED")
    );

    StepVerifier.create(source)
        .assertNext(order -> {
            assertThat(order.id()).isEqualTo("o-1");
            assertThat(order.customerId()).isEqualTo("c-1");
            assertThat(order.quantity()).isEqualTo(2);
            assertThat(order.status()).isEqualTo("CREATED");
        })
        .verifyComplete();
}
```

Đây là test dữ liệu của một publisher. Nếu `source` được tạo từ repository thật, assertion sẽ có giá trị integration lớn hơn; nếu chỉ `Mono.just(...)`, nó vẫn chỉ kiểm in-memory behavior.

### 5.2. Đừng chỉ `expectNextCount(1)` khi nghiệp vụ cần nội dung

Một bài test:

```java
StepVerifier.create(orderService.find(orderId))
    .expectNextCount(1)
    .verifyComplete();
```

chỉ chứng minh publisher phát một item và hoàn tất. Nó có thể xanh dù trả **nhầm order**. Khi kiểm phân quyền theo tenant, trạng thái, số lượng hoặc ID, dùng `assertNext` hoặc `expectNextMatches` để kiểm đúng field.

### 5.3. Đừng lạm dụng `collectList()` trên luồng vô hạn

`collectList()` chỉ hoàn tất khi upstream hoàn tất. Nếu dùng trên SSE hoặc broker subscription không có điểm kết thúc, test sẽ không nhận list để assert. Với stream vô hạn, hãy kiểm một số item đầu và hủy:

```java
StepVerifier.create(Flux.interval(Duration.ofMillis(50)))
    .expectNext(0L, 1L, 2L)
    .thenCancel()
    .verify(Duration.ofSeconds(3));
```

Tuy nhiên, interval thực phụ thuộc scheduler/timing máy; để kiểm operator theo thời gian nhanh và ổn định, dùng `withVirtualTime` ở mục riêng.

## 6. Kiểm terminal error: lỗi là một tín hiệu, không chỉ exception Java

Nếu một `Mono` trả `Mono.error(...)`, việc **tạo** publisher không ném exception ngay:

```java
Mono<String> source =
    Mono.error(new IllegalArgumentException("invalid customer"));

StepVerifier.create(source)
    .expectErrorMatches(error ->
        error instanceof IllegalArgumentException
            && error.getMessage().contains("invalid customer")
    )
    .verify(Duration.ofSeconds(2));
```

Nhầm lẫn thường gặp:

```java
// Không đúng mục tiêu nếu error chỉ được phát khi subscribe:
assertThatThrownBy(() -> service.find("invalid"))
    .isInstanceOf(IllegalArgumentException.class);
```

Nếu service trả `Mono.error(...)` sau khi subscribe, method `service.find` **không throw đồng bộ**. StepVerifier mới quan sát được terminal error.

### 6.1. Kiểm loại lỗi, không buộc thông điệp nội bộ khi không cần

```java
@Test
void mapsMissingOrderToDomainError() {
    Mono<OrderResponse> source =
        Mono.error(new OrderNotFoundException("o-missing"));

    StepVerifier.create(source)
        .expectError(OrderNotFoundException.class)
        .verify(Duration.ofSeconds(2));
}
```

Ví dụ giả định `OrderNotFoundException` là class domain của ứng dụng. Với API public contract, error code/status có thể quan trọng hơn `getMessage()`; dùng `WebTestClient` để kiểm HTTP response khi mục tiêu là lỗi đã được chuyển qua WebFlux exception handling.

### 6.2. `onErrorResume` có thể làm test xanh giả

Giả sử pipeline:

```java
Mono<OrderResponse> source = repository.findById(orderId)
    .map(mapper::toResponse)
    .onErrorResume(error -> Mono.empty());
```

Một test chỉ `verifyComplete()` có thể xanh dù database lỗi thật, vì error bị chuyển thành empty completion. Để phát hiện:

- Nếu contract bắt buộc trả một order, assert `expectNextMatches(...)` rồi `verifyComplete()`.
- Nếu phải propagate lỗi, assert đúng `onError`.
- Nếu ứng dụng cố tình fallback, kiểm cả giá trị fallback và side effect/log/metric theo contract.
- Không dùng `onErrorResume(e -> Mono.empty())` như cách “chữa flakiness” nếu lỗi là rủi ro cần phát hiện.

**Ý chính:** kiểm terminal signal phải đi kèm **cardinality và nội dung** mà nghiệp vụ kỳ vọng.

## 7. Test bất đồng bộ theo thời gian mà không dựa vào sleep

Một publisher có thể trả item sau delay:

```java
@Test
void waitsForDelayedValue() {
    Mono<String> delayed =
        Mono.just("READY")
            .delayElement(Duration.ofMillis(120));

    StepVerifier.create(delayed)
        .expectNext("READY")
        .verifyComplete();
}
```

Bài test trên thực sự chờ scheduler; nếu cần độ trễ chính xác hay thời gian lớn, sẽ chậm và chịu nhiễu từ CI load. `Thread.sleep` trước khi subscribe cũng không giải quyết: với *cold publisher*, công việc chưa được kích hoạt.

### 7.1. `expectNoEvent` khác gì `thenAwait`?

- `expectNoEvent(Duration)` khẳng định **không có tín hiệu** trong khoảng thời gian đó.
- `thenAwait(Duration)` chỉ tiến thời gian/chờ mà không khẳng định upstream phải im lặng trong khoảng đó; nó dùng cho tình huống tín hiệu có thể đến sau bước chờ.
- `expectSubscription()` nên đứng trước `expectNoEvent` nếu không muốn subscription tính là event bất ngờ.

Ví dụ:

```java
@Test
void valueShouldNotAppearTooEarly() {
    Mono<String> source =
        Mono.delay(Duration.ofMillis(250))
            .map(ignored -> "READY");

    StepVerifier.create(source)
        .expectSubscription()
        .expectNoEvent(Duration.ofMillis(80))
        .expectNext("READY")
        .verifyComplete();
}
```

Đây là test **timing thực** nên có rủi ro chậm/nhiễu khi CI quá tải. Nếu logic là retry/backoff/debounce thuần, virtual time tốt hơn. Nếu đang đo độ trễ hạ tầng thật, đặt giới hạn rộng dựa trên SLO và dữ liệu đo đạc, không dùng timing quá sát gây flaky.

### 7.2. Verify timeout: tránh để CI treo

Ví dụ:

```java
StepVerifier.create(repository.findById(orderId))
    .assertNext(order -> assertThat(order.id()).isEqualTo(orderId))
    .expectComplete()
    .verify(Duration.ofSeconds(5));
```

`verify(Duration)` giới hạn thời gian xác minh; khi quá hạn nó fail. Không mặc định mọi overload convenience method đã có timeout do dự án quy định. Có thể dùng cấu hình timeout mặc định của StepVerifier trong test suite phù hợp, nhưng test quan trọng nên chỉ rõ timeout hữu hạn.

Không chọn timeout quá nhỏ vì máy local nhanh; CI có thể cần container startup, connection pool và scheduling. Timeout quá lớn cũng làm kéo dài điều tra khi dependency treo. Chọn theo ranh giới và đo đạc thực tế.

## 8. Virtual time: kiểm operator thời gian nhanh và có tính tái lập

Reactor Test hỗ trợ `StepVerifier.withVirtualTime(...)`. Nó thay scheduler có thể được sử dụng trong pipeline bằng virtual scheduler trong phạm vi test phù hợp, giúp mô phỏng phút/giờ delay mà không thật sự chờ lâu.

Ví dụ `Flux.interval` phát mỗi một giờ:

```java
@Test
void verifiesThreeHourlyTicksWithoutWaitingThreeHours() {
    StepVerifier.withVirtualTime(() ->
            Flux.interval(Duration.ofHours(1))
                .take(3)
        )
        .expectSubscription()
        .thenAwait(Duration.ofHours(3))
        .expectNext(0L, 1L, 2L)
        .verifyComplete();
}
```

**Điểm bắt buộc:** truyền **supplier `() -> publisher`** để publisher và operator sử dụng scheduler được tạo **sau khi virtual scheduler đã được thiết lập**. Nếu tạo `Flux.interval(...)` ở ngoài rồi truyền object vào, operator có thể giữ scheduler thật và test không hoạt động như kỳ vọng.

### 8.1. Mô hình virtual time

```mermaid
sequenceDiagram
    participant J as StepVerifier
    participant VT as VirtualTimeScheduler
    participant F as Flux.interval
    J->>VT: Thiết lập virtual scheduler
    J->>F: Supplier tạo Flux
    J->>F: subscribe + request
    J->>VT: thenAwait(3 giờ)
    VT-->>F: Tick 1 giờ
    F-->>J: onNext(0)
    VT-->>F: Tick 2 giờ
    F-->>J: onNext(1)
    VT-->>F: Tick 3 giờ
    F-->>J: onNext(2), onComplete
    J-->>J: PASS
```

### 8.2. Dùng `expectNoEvent` cùng virtual time

```java
@Test
void verifiesDelayedEmissionBoundary() {
    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofMinutes(10))
                .map(ignored -> "AVAILABLE")
        )
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(9))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("AVAILABLE")
        .verifyComplete();
}
```

Không tự giả định điều kiện đúng tuyệt đối ở một ranh giới thời gian nếu scheduler hoặc operator khác có hành vi ordering/tie-break đặc biệt; với kiểm nghiệm deadline phức tạp, cần thiết kế biên thời gian rõ và tránh phụ thuộc vào thứ tự task cùng timestamp nếu contract không yêu cầu.

### 8.3. Vì sao virtual time không thay thế integration test với I/O thật?

`withVirtualTime` rất hữu ích với `delay`, `timeout`, `interval`, `retryWhen` hoặc logic dựa vào scheduler **mà Reactor virtual scheduler điều khiển được**. Nó **không** làm tăng tốc:

- PostgreSQL query qua network.
- Kafka producer/consumer thật.
- HTTP request tới server khác.
- Docker/container startup.
- Thread sleep hoặc timer không sử dụng scheduler được virtualize.
- Tác vụ lấy thời gian từ clock ngoài cơ chế virtual scheduler.

Nếu trộn virtual time với I/O thật mà test giả định database sẽ trả kết quả “ngay lập tức theo thời gian ảo”, test có thể không hoạt động hoặc trở nên khó đoán. Hãy tách **operator timing test** khỏi **test kết nối thật** và dùng timeout hữu hạn cho integration test.

## 9. Kiểm retry và backoff bằng StepVerifier

Giả sử service gọi một dependency tạm thời lỗi hai lần, sau đó thành công. Ta muốn kiểm rằng retry policy không bỏ cuộc quá sớm và không thử vô hạn.

Ví dụ kiểm **operator-level behavior**, không gọi HTTP/database thật:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.util.retry.Retry;

@Test
void retriesTwiceThenSucceeds() {
    AtomicInteger attempts = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Mono.defer(() -> {
                int attempt = attempts.incrementAndGet();
                if (attempt < 3) {
                    return Mono.<String>error(
                        new IllegalStateException("temporary")
                    );
                }
                return Mono.just("OK");
            })
            .retryWhen(
                Retry.backoff(2, Duration.ofSeconds(1))
                    .jitter(0d)
            )
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(5))
        .expectNext("OK")
        .verifyComplete();

    assertThat(attempts.get()).isEqualTo(3);
}
```

Giải thích:

- `Mono.defer` tạo lại hành động mỗi subscription/retry.
- `Retry.backoff(2, ...)` cho phép tối đa hai lần retry sau subscription đầu, theo cấu hình minh họa.
- `jitter(0d)` giúp lịch backoff có tính xác định khi test operator.
- `thenAwait` tiến virtual time đủ để các retry hoàn thành.
- `attempts.get() == 3` chứng minh không bỏ qua retry và không retry thừa.

**Giới hạn:** bài này không chứng minh HTTP client đã gửi ba request hoặc một payment provider thật đáp ứng retry header/idempotency đúng. Muốn kiểm ranh giới HTTP, dùng WebClient thật với HTTP stub và assert số request nhận được; `StepVerifier` kiểm tín hiệu của pipeline client.

### 9.1. Test trường hợp retry hết giới hạn

```java
@Test
void exhaustedRetriesBecomeTerminalError() {
    StepVerifier.withVirtualTime(() ->
            Mono.<String>error(
                new IllegalStateException("dependency unavailable")
            )
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100))
                    .jitter(0d)
            )
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(1))
        .expectError()
        .verify();
}
```

Ở đây test cố ý chỉ kiểm có terminal error. Trong project thật, nên assert loại lỗi và nội dung/wrapping theo contract. Một số operator retry của Reactor bọc lỗi sau khi hết lượt; không mặc định terminal exception là chính object ban đầu.

## 10. Backpressure: kiểm subscriber yêu cầu bao nhiêu item

Một lợi ích của `StepVerifier` so với `block()` là điều khiển **demand**.

Ví dụ giới hạn initial request bằng 0:

```java
@Test
void emitsOnlyAfterDemand() {
    StepVerifier.create(Flux.range(1, 3), 0)
        .expectSubscription()
        .thenRequest(1)
        .expectNext(1)
        .thenRequest(2)
        .expectNext(2, 3)
        .verifyComplete();
}
```

- `StepVerifier.create(publisher, 0)` không yêu cầu item ngay lập tức.
- `thenRequest(1)` gửi demand cho một item.
- `thenRequest(2)` cho phép hai item tiếp.
- Test khẳng định thứ tự và hoàn tất sau khi nhận đủ ba item.

Đây là một bài kiểm **cơ chế demand** ở pipeline trong JVM. Nó không có nghĩa HTTP consumer/broker trên mạng luôn điều phối demand một-một với message upstream; buffering, prefetch và giao thức bên ngoài có thể tạo những ranh giới khác.

### 10.1. Backpressure và prefetch

Các operator như `flatMap`, `publishOn` hoặc nguồn dựa trên network có thể yêu cầu dữ liệu upstream sớm để buffering. Vì vậy, khi kiểm operator phức tạp, cần hiểu prefetch và ranh giới nơi demand được quan sát. Test downstream `thenRequest(1)` không bảo đảm **upstream I/O** chỉ thực hiện đúng một request.

Nếu mục tiêu là chống memory growth, cần thêm test tải/metric/backpressure thực tế; StepVerifier phù hợp để kiểm tín hiệu và demand semantics nhưng không tự đo heap/RSS.

### 10.2. Cancel và cleanup tài nguyên

Đối với stream dài hoặc liên tục:

```java
@Test
void cancelsUnboundedStreamAfterTwoItems() {
    StepVerifier.create(Flux.interval(Duration.ofMillis(40)))
        .expectNext(0L, 1L)
        .thenCancel()
        .verify(Duration.ofSeconds(3));
}
```

`thenCancel()` mô phỏng subscriber hủy subscription. Nếu publisher giữ connection hoặc listener, có thể cần một bài riêng kiểm cleanup thực tế: hủy subscription xong thì server có ngừng gửi, connection có được giải phóng và listener có rời group không. Việc `thenCancel` trả PASS **chưa chứng minh** mọi tài nguyên ngoài JVM đã được thu hồi.

## 11. Kiểm đường đi của publisher bằng `PublisherProbe`

Một pipeline có fallback thường cần kiểm không chỉ *giá trị trả về*, mà cả **nhánh publisher nào thực sự được subscribe**.

Ví dụ cache miss:

```java
import reactor.test.publisher.PublisherProbe;

@Test
void subscribesFallbackWhenPrimaryIsEmpty() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("loaded-from-db"));

    Mono<String> result =
        Mono.<String>empty()
            .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectNext("loaded-from-db")
        .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
    fallback.assertWasNotCancelled();
}
```

`PublisherProbe` giúp xác minh các thao tác subscribe/request/cancel trong nhánh được chọn. Tuy nhiên, ví dụ trên **không kết nối database thật**; nếu fallback là adapter đọc PostgreSQL thì cần bài integration riêng để xác minh query và dữ liệu.

**Một bẫy thường gặp:** dùng `switchIfEmpty(expensiveCall())` với một phương thức tạo publisher có side effect ngay khi được gọi. Nếu muốn chỉ thực hiện thao tác đó lúc fallback được subscribe, hãy kiểm tính lazy bằng `Mono.defer(...)` hoặc supplier thích hợp, thay vì mặc định mọi biểu thức truyền vào đều lazy.

## 12. Dùng `TestPublisher` để điều khiển event phát vào pipeline

`TestPublisher` là publisher điều khiển bằng test; hữu ích khi một operator đang được kiểm xử lý một nguồn phát tín hiệu vào thời điểm xác định.

```java
import reactor.test.publisher.TestPublisher;

@Test
void transformsEventsAsTheyArrive() {
    TestPublisher<String> source = TestPublisher.create();

    Flux<String> result =
        source.flux()
            .map(String::toUpperCase);

    StepVerifier.create(result)
        .then(() -> source.next("created"))
        .expectNext("CREATED")
        .then(() -> source.next("paid"))
        .expectNext("PAID")
        .then(() -> source.complete())
        .verifyComplete();
}
```

Cách này kiểm được xử lý tín hiệu khi dữ liệu đến từng đợt, khác với nguồn `Flux.just(...)` phát tức thì.

### 12.1. Khi nào dùng `TestPublisher`?

| Mục tiêu | TestPublisher có phù hợp? | Thay thế khi cần integration thật |
|---|---|---|
| Kiểm operator map/filter/merge xử lý emission | Có | Không cần broker |
| Kiểm error path khi upstream phát `onError` | Có | HTTP stub/broker nếu lỗi thuộc network |
| Kiểm cancel/demand semantics | Có, nếu setup phù hợp | Broker/server thực cho cleanup/offset |
| Kiểm Kafka serializer/schema/consumer group | Không đủ | Broker Testcontainers |
| Kiểm R2DBC driver/SQL/migration | Không đủ | PostgreSQL + R2DBC driver thật |

`TestPublisher` còn có các biến thể cho tín hiệu vi phạm protocol nhằm kiểm mức độ phòng vệ; chỉ sử dụng khi **đang kiểm operator/adapter xử lý publisher sai chuẩn**. Trong test tích hợp nghiệp vụ, nên mô phỏng nguồn tuân thủ Reactive Streams thay vì tạo dữ liệu bất hợp lệ không phản ánh production.

## 13. Kiểm WebFlux controller bằng WebTestClient và StepVerifier

`WebTestClient` là công cụ test HTTP client cho WebFlux, có thể bind vào controller/application context **không cần socket** hoặc kết nối tới server đang chạy. Nó thích hợp để kiểm:

- Routing, HTTP method/path/query/header.
- JSON binding/validation và error response.
- HTTP status, headers, content type.
- Reactive response body, kể cả `Flux` streaming.

`StepVerifier` có thể được dùng **sau WebTestClient** để kiểm các tín hiệu từ response body publisher, nhất là SSE hoặc streaming.

### 13.1. Ví dụ một controller phát streaming event

Giả sử có:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class OrderEventController {

    private final Flux<OrderEvent> events;

    OrderEventController(Flux<OrderEvent> events) {
        this.events = events;
    }

    @GetMapping(
        path = "/api/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<OrderEvent> stream() {
        return events;
    }
}

record OrderEvent(String orderId, String status) {}
```

Trong ứng dụng thật, publisher có thể lấy từ event broker, sink hoặc service. Đối với ví dụ minh họa, ta inject `Flux` có dữ liệu định sẵn:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class OrderEventWebFluxTest {

    @Test
    void streamsEventsThroughReactiveHttpMapping() {
        Flux<OrderEvent> events = Flux.just(
            new OrderEvent("o-1", "CREATED"),
            new OrderEvent("o-1", "PAID")
        );

        WebTestClient client = WebTestClient
            .bindToController(new OrderEventController(events))
            .build();

        Flux<OrderEvent> body = client.get()
            .uri("/api/events")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .exchange()
            .expectStatus().isOk()
            .returnResult(OrderEvent.class)
            .getResponseBody();

        StepVerifier.create(body)
            .assertNext(event -> {
                assertThat(event.orderId()).isEqualTo("o-1");
                assertThat(event.status()).isEqualTo("CREATED");
            })
            .assertNext(event ->
                assertThat(event.status()).isEqualTo("PAID")
            )
            .verifyComplete();
    }
}
```

Trong test này, `WebTestClient.bindToController(...)` sử dụng HTTP layer mô phỏng, không có network server thật. Test đi qua mapping và message conversion phù hợp, nhưng **không** chứng minh Kafka, database hoặc socket TCP đã hoạt động.

### 13.2. Test một luồng SSE không kết thúc

Với publisher dài hạn, không thể gọi `verifyComplete()` nếu API được thiết kế để stream mãi. Kiểm một số item rồi hủy:

```java
StepVerifier.create(streamingResponseBody)
    .expectNextMatches(event -> event.status().equals("CREATED"))
    .expectNextMatches(event -> event.status().equals("PAID"))
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

Nếu test server thực đang chạy và luồng đến từ broker, cần chú ý vấn đề race: **đăng ký subscriber trước khi publish event** hoặc dùng chiến lược replay/cursor được contract hỗ trợ. Publish trước subscribe có thể làm mất event trên hot stream; StepVerifier không tự lưu lại tín hiệu đã phát.

### 13.3. Kiểm body một response hữu hạn bằng WebTestClient hay StepVerifier?

| Phạm vi | Cách kiểm nên cân nhắc |
|---|---|
| JSON object đơn, HTTP 200 và field cụ thể | `WebTestClient.expectBody(OrderResponse.class)` hoặc JSONPath |
| Response JSON array hữu hạn | WebTestClient body assertion hoặc return `Flux` rồi StepVerifier |
| SSE/NDJSON streaming | WebTestClient `returnResult(...)` + StepVerifier |
| Backpressure, cancel và terminal signal | StepVerifier |
| Kiểm request đi tới controller/filters | WebTestClient với binding phù hợp hoặc server thật |
| HTTP TLS/proxy/ingress | Test deploy/network; WebTestClient bound in-memory không đủ |

Không nên xây cả một stream test chỉ để kiểm field JSON thông thường. Sử dụng cách ngắn nhất nhưng vẫn chứng minh được ranh giới cần bảo vệ.

## 14. Test reactive service thật với R2DBC và PostgreSQL Testcontainers

Nếu mục tiêu là kiểm một service reactive lưu và đọc dữ liệu thật, không chỉ tạo `Mono.just(...)`. Có thể dùng Spring Data R2DBC và PostgreSQL Testcontainers để kiểm query/transaction của driver.

**R2DBC khác JDBC/JPA:** R2DBC có API non-blocking, không dùng `EntityManager`/JPA persistence context. Những quy tắc `flush/clear` của JPA **không áp dụng trực tiếp** cho Spring Data R2DBC. Reactive transaction thường được gắn với Reactor context và subscriber, không chỉ với thread-local transaction kiểu imperative.

Giả sử project có `OrderEntity` với các field `id`, `externalRef`, `status` và repository:

```java
import java.util.UUID;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

interface OrderRepository
        extends ReactiveCrudRepository<OrderEntity, UUID> {

    Mono<OrderEntity> findByExternalRef(String externalRef);
}
```

### 14.1. Những dependency cần có

Trong dự án Spring Boot đã quản lý version:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-r2dbc")
    runtimeOnly("org.postgresql:r2dbc-postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
    testImplementation("org.testcontainers:junit-jupiter")

    // Module minh họa theo Testcontainers Java 1.x:
    testImplementation("org.testcontainers:postgresql")

    // Khi migration dùng Flyway JDBC, cấu hình thêm driver/JDBC
    // và datasource migration theo cơ chế của dự án.
}
```

**Chú ý migration:** R2DBC connection không đồng nghĩa Flyway/JDBC migration sẽ tự động có connection factory tương thích. Nếu dự án dùng Flyway/Liquibase với PostgreSQL, cần cấu hình schema setup qua JDBC hoặc cơ chế migration tương ứng. Bài test chỉ đúng khi schema thật được tạo trước khi repository chạy.

### 14.2. Cấu hình R2DBC URL bằng mapped port của Testcontainers

Không dùng `postgres.getJdbcUrl()` làm `spring.r2dbc.url` vì URL JDBC bắt đầu bằng `jdbc:postgresql://...`, còn R2DBC dùng cú pháp `r2dbc:postgresql://...`.

Ví dụ:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import reactor.test.StepVerifier;

import java.time.Duration;
import java.util.UUID;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class OrderRepositoryR2dbcIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void r2dbcConnection(DynamicPropertyRegistry registry) {
        registry.add("spring.r2dbc.url", () ->
            "r2dbc:postgresql://" + postgres.getHost() + ":"
                + postgres.getMappedPort(5432) + "/"
                + postgres.getDatabaseName()
        );
        registry.add("spring.r2dbc.username", postgres::getUsername);
        registry.add("spring.r2dbc.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @Test
    void savesAndFindsOrderThroughRealPostgres() {
        String ref = "it-" + UUID.randomUUID();
        OrderEntity entity =
            new OrderEntity(UUID.randomUUID(), ref, "CREATED");

        Mono<OrderEntity> operation = orders.save(entity)
            .flatMap(saved ->
                orders.findByExternalRef(ref)
            );

        StepVerifier.create(operation)
            .assertNext(reloaded -> {
                assertThat(reloaded.getExternalRef()).isEqualTo(ref);
                assertThat(reloaded.getStatus()).isEqualTo("CREATED");
            })
            .expectComplete()
            .verify(Duration.ofSeconds(10));
    }
}
```

Đây là **khung minh họa**, không phải class độc lập chạy được nếu thiếu `OrderEntity`, schema, repository, imports, R2DBC driver và container runtime. `OrderEntity` phải có Spring Data R2DBC mapping và ID generation phù hợp; ví dụ tạo UUID trước để tránh phụ thuộc vào cơ chế ID của database. Nếu ứng dụng dùng pool/connection options đặc biệt, cần cung cấp đầy đủ theo cấu hình thực.

**Điều test này chứng minh:** một subscription thực sự gọi R2DBC driver, ghi record và có thể query lại qua PostgreSQL. Nó chưa chứng minh:

- HTTP routing/serialization của WebFlux.
- Event đã được gửi đến Kafka.
- Một reactive transaction nhiều statement đã commit nguyên tử.
- Dữ liệu cleanup an toàn khi nhiều worker cùng chạy.

Với database dùng chung, cần cleanup theo `ref`/ID hoặc tạo resource riêng; không dùng `TRUNCATE` trên database mà worker khác đang sử dụng. Một test repository có thể gọi `deleteById` sau assertion, nhưng nên đặt cleanup vào lifecycle bảo đảm chạy cả khi assertion lỗi hoặc dùng database riêng cho test suite.

### 14.3. Kiểm committed state trong reactive transaction

Nếu một service reactive có `@Transactional` và `ReactiveTransactionManager` phù hợp, transaction của reactive method được quản lý trong quá trình **subscribe và hoàn tất publisher**. Tránh suy luận “đã commit” chỉ vì method đã **trả về object `Mono`**.

Một test hợp lý:

```java
@Test
void observesCommittedResultAfterServiceCompletes() {
    String ref = "it-" + UUID.randomUUID();

    Mono<OrderEntity> workflow =
        service.createOrder(ref)
            .then(orders.findByExternalRef(ref));

    StepVerifier.create(workflow)
        .assertNext(order ->
            assertThat(order.getExternalRef()).isEqualTo(ref)
        )
        .verifyComplete();
}
```

Ví dụ giả định `service.createOrder(ref)` trả một publisher có transaction boundary rõ, được gọi qua Spring-managed proxy và **commit thành công trước khi publisher chuyển sang trạng thái hoàn tất** theo reactive transaction manager. `then(...)` chỉ subscribe truy vấn tiếp theo sau khi publisher create hoàn tất; nó không tự tạo một transaction database mới nếu upstream/controller còn giữ ngữ cảnh transaction tùy thiết kế. Với mục tiêu kiểm commit độc lập, cần xác nhận cách transaction được mở/đóng và đọc qua subscription/connection phù hợp; có thể thiết kế test tách pha gọi và pha query hoặc dùng TransactionalOperator theo contract.

**Quan trọng:** `@Transactional` trên một test method kiểu imperative không phải cách đáng tin để bao phủ/rollback mọi xử lý bất đồng bộ Reactor. Reactive transaction dựa trên Reactor context và việc subscribe, nên hãy kiểm rõ ranh giới transaction của service và dùng fixture/cleanup riêng.

## 15. Kiểm lỗi và rollback trong một reactive transaction

Một tình huống đáng kiểm:

1. Tạo order.
2. Ghi outbox event trong cùng reactive transaction.
3. Nếu ghi outbox lỗi, rollback order.
4. Nếu cả hai thành công, commit.
5. Publisher/broker xử lý event sau commit theo kiến trúc đã thiết kế.

Sơ đồ:

```mermaid
sequenceDiagram
    participant T as StepVerifier
    participant S as Reactive OrderService
    participant TX as ReactiveTransactionManager
    participant DB as PostgreSQL
    T->>S: subscribe(createOrder)
    S->>TX: Begin transaction
    S->>DB: INSERT order
    S->>DB: INSERT outbox
    alt Lỗi ghi outbox
        DB-->>S: onError
        TX->>DB: ROLLBACK
        S-->>T: onError
    else Thành công
        TX->>DB: COMMIT
        S-->>T: onNext(Order), onComplete
    end
```

Đối với luồng lỗi, test phải assert **cả terminal error lẫn absence of committed state**. Chỉ `expectError()` là chưa đủ: service có thể đã commit order trước khi publisher thất bại ở outbox.

Ý tưởng test:

```java
String ref = "it-" + UUID.randomUUID();

StepVerifier.create(service.createOrderWithFailingOutbox(ref))
    .expectErrorMatches(error ->
        error instanceof OutboxWriteException
    )
    .verify(Duration.ofSeconds(10));

StepVerifier.create(orders.findByExternalRef(ref))
    .verifyComplete(); // Không có row đã commit, nếu contract rollback đúng.
```

Đây là pseudocode định hướng; test thực phải có cách tạo lỗi outbox có kiểm soát, và xác minh transaction manager/migration/schema tương ứng. `verifyComplete()` ở truy vấn thứ hai đúng nếu repository trả `Mono.empty()` khi không tìm thấy. Cần đọc trạng thái từ kết nối/transaction **không còn nằm trong transaction đã lỗi**, đồng thời dùng ref duy nhất để không đọc nhầm dữ liệu worker khác.

### 15.1. Vì sao `onErrorResume` có thể phá ý nghĩa rollback?

Giả sử bên trong transaction:

```java
orders.save(order)
    .then(outbox.save(event))
    .onErrorResume(error -> Mono.just(fallbackEvent));
```

Nếu operator nuốt lỗi trước khi transaction manager quan sát terminal signal, transaction có thể bị xem là đã hoàn tất thành công theo cách service được viết. Điều đó **có thể làm sai kỳ vọng rollback**. Không mặc định một `onErrorResume` là harmless: phải xác định nó nằm ở trong hay ngoài transaction boundary, fallback có thay nghĩa nghiệp vụ hay không và lỗi nào được phép hấp thụ.

## 16. Nối StepVerifier với reactive HTTP client thực

Nếu mục tiêu là kiểm WebClient gọi external HTTP service, nên giữ HTTP stack của client thật và dùng HTTP stub có cổng động. Sau đó StepVerifier kiểm `Mono` mà client trả về.

Ví dụ ý tưởng:

```java
Mono<PaymentResponse> response = paymentClient.charge(request);

StepVerifier.create(response)
    .assertNext(payment -> {
        assertThat(payment.status()).isEqualTo("APPROVED");
        assertThat(payment.id()).isNotBlank();
    })
    .verifyComplete();
```

Tuy nhiên, để gọi đây là integration test của HTTP boundary, phải:

- Khởi động HTTP stub (WireMock/MockWebServer hoặc cơ chế tương đương).
- Đưa base URL động vào cấu hình WebClient của application.
- Stub status, headers và JSON body theo tình huống.
- Xác minh số request, body và idempotency header phía stub.
- Test timeout, connection failure, 429/503, invalid JSON và retry có kiểm soát khi contract yêu cầu.

Chỉ dùng `Mono.just(new PaymentResponse(...))` và StepVerifier thì không kiểm HTTP serialization hoặc network. Với real network, dùng **verify timeout hữu hạn**; không dùng virtual time để giả lập network đã trả data.

## 17. Kiểm messaging: producer, broker và consumer bất đồng bộ

Reactive code có thể tích hợp Kafka/RabbitMQ qua reactive client hoặc bridge từ API callback thành `Flux`. Khi test broker thật, cần phân biệt ít nhất ba mốc:

| Mốc | Điều đã xảy ra | Assertion |
|---|---|---|
| Publisher phát request/event | Producer pipeline được subscribe | StepVerifier kiểm source publisher |
| Broker chấp nhận message | Gửi thành công theo API client/broker ack | Kiểm ack/metadata được publisher cung cấp |
| Consumer xử lý xong | Business side effect downstream có trạng thái cuối | Query repository/observable theo event ID và await |

Ví dụ một case tiêu thụ event:

```java
UUID eventId = UUID.randomUUID();
String ref = "it-" + UUID.randomUUID();

// Publish thực qua client của broker:
StepVerifier.create(eventProducer.publish(eventId, ref))
    .verifyComplete();

// Chờ side effect async bằng truy vấn reactive lặp có giới hạn:
StepVerifier.create(
    Mono.defer(() -> reservations.existsByEventId(eventId))
        .repeatWhenEmpty(repeats ->
            repeats.delayElements(Duration.ofMillis(100))
        )
        .filter(Boolean::booleanValue)
        .timeout(Duration.ofSeconds(10))
)
.expectNext(true)
.verifyComplete();
```

Đoạn trên nhằm mô tả ý tưởng, nhưng **cần cẩn trọng với semantics của `Mono<Boolean>`**: `existsByEventId` thường phát `false`, không phải `Mono.empty()`. Nếu muốn lặp cho tới khi true, phải **lọc false thành empty trước khi repeat**. Cách viết ở trên đặt `repeatWhenEmpty` trước `filter` nên sẽ không lặp khi nhận false. Đây là một anti-pattern đáng lưu ý; dưới đây là phiên bản phù hợp hơn:

```java
Mono<Boolean> reservationAppears =
    Mono.defer(() -> reservations.existsByEventId(eventId))
        .filter(Boolean::booleanValue)
        .repeatWhenEmpty(repeats ->
            repeats.delayElements(Duration.ofMillis(100))
        )
        .timeout(Duration.ofSeconds(10));

StepVerifier.create(reservationAppears)
    .expectNext(true)
    .verifyComplete();
```

Với đoạn này, mỗi lần kiểm trả `false` sẽ bị filter thành empty; `repeatWhenEmpty` tạo lại subscription cho phép retry tới khi `true`, còn `timeout` giới hạn tổng thời gian chờ tín hiệu. Đối với phiên bản Reactor hoặc overload không hỗ trợ như minh họa, có thể dùng `Flux.interval(...).concatMap(tick -> reservations.existsByEventId(eventId)).filter(Boolean::booleanValue).next().timeout(...)`, đồng thời xác minh semantics và giới hạn resource trong dự án.

**Quan trọng:** StepVerifier chỉ là subscriber. Test broker thật cần Testcontainers/CI runtime, serializer/deserializer, topic/queue và consumer thực tế, cùng chính sách cô lập `eventId`/`correlationId`. Nếu test publish xong lập tức query một lần thấy false rồi fail, có thể đó là **race timing của test**, không phải lỗi ứng dụng.

### 17.1. Kiểm duplicate delivery với đúng event ID

Một case duplicate cần gửi **cùng logical event** hai lần. Nếu mỗi lần tạo event ID mới, test không kiểm idempotency của consumer.

```java
UUID eventId = UUID.randomUUID();

StepVerifier.create(eventProducer.publish(eventId, ref))
    .verifyComplete();

StepVerifier.create(eventProducer.publish(eventId, ref))
    .verifyComplete();

// Kiểm downstream chỉ có một reservation theo eventId.
```

Giữa những bài test hoặc worker khác nhau, event ID phải khác. Nhưng trong cùng case duplicate, cố ý dùng lại event ID.

## 18. Những ca StepVerifier dễ tạo false positive

| Anti-pattern | Vì sao sai | Cách khắc phục |
|---|---|---|
| `assertThat(mono).isNotNull()` | Chưa subscribe, chưa kiểm tín hiệu | StepVerifier subscribe và assert terminal/data |
| Chỉ `verifyComplete()` cho kết quả phải có dữ liệu | `Mono.empty()` vẫn pass | `expectNextMatches`/`assertNext` trước terminal |
| Chỉ `expectNextCount(1)` | Không biết đúng order/tenant không | Assert ID/các field quan trọng |
| Dùng `block()` không timeout | Có thể treo CI | StepVerifier với timeout hữu hạn |
| Dùng `Thread.sleep` trước khi subscribe | Cold publisher chưa chạy | Subscribe/verify đúng thời điểm |
| Dùng `expectNoEvent` trước `expectSubscription` | `onSubscribe` cũng là event | Kỳ vọng subscription trước |
| `withVirtualTime` nhận publisher tạo sẵn | Scheduler có thể đã được capture | Đưa publisher vào supplier lazy |
| Virtual time cho HTTP/DB thật | Network không chạy theo clock ảo | Timeout thực, Testcontainers/stub thật |
| `thenCancel` rồi tuyên bố upstream hoàn tất | Cancel khác onComplete | Chỉ assert cancel; kiểm cleanup riêng |
| Assert publisher method nhưng không kiểm server/broker | Không chứng minh I/O thật | WebTestClient/broker + side-effect assertions |
| Coi `Mono.error` là exception throw ngay | Error chỉ phát khi subscribe | `expectError...` |
| Test bị `onErrorResume` nuốt lỗi | Có thể complete rỗng | Assert cardinality, error/fallback contract |
| Tạo dữ liệu cố định cho nhiều worker | Có thể đọc/xóa nhầm bản ghi | Fixture ID/correlation độc lập |
| Poll `existsById` một lần ngay sau publish | Consumer chưa kịp xử lý | Bounded polling sau mốc publish |
| `collectList()` trên stream không kết thúc | Không bao giờ emit list | `take(n)`/cancel hoặc StepVerifier streaming |
| Test reactive transaction bằng `@Transactional` của test imperative | Transaction có thể không bao phủ async operation | Kiểm transaction của service theo Reactor context |
| Bỏ cleanup sau test commit | Làm bẩn database/broker chung | Cleanup theo ownership hoặc resource riêng |

## 19. Chiến lược timeout và chẩn đoán trong CI

Một test reactive thiếu timeout có thể treo lâu vì upstream không complete. Test quá khắt khe về millisecond có thể fail khi runner tải cao dù nghiệp vụ đúng.

Nên phân tầng thời gian:

| Loại test | Cách điều khiển thời gian | Gợi ý |
|---|---|---|
| Operator thuần đồng bộ | Verify nhanh, timeout ngắn | Không cần database/network |
| Retry/delay/backoff thuần | `withVirtualTime` | Không phụ thuộc wall clock |
| Reactive HTTP với stub | Timeout hữu hạn dựa trên runner | Ghi request journal và error state |
| R2DBC PostgreSQL Testcontainers | Timeout hữu hạn cho query/test | Chờ container readiness trước khi test |
| Broker/consumer async | Poll trạng thái cuối theo correlation ID, tổng timeout | Không dùng sleep fixed |
| SSE/stream lâu dài | Nhận n item, `thenCancel` | Xác nhận cancellation/resource cleanup nếu thuộc contract |

### 19.1. Test báo lỗi rõ bằng description

`StepVerifier` hỗ trợ gắn mô tả cho bước hoặc toàn scenario ở những phiên bản thích hợp. Ví dụ:

```java
import reactor.test.StepVerifierOptions;

StepVerifier.create(
        service.find(orderId),
        StepVerifierOptions.create()
            .scenarioName("find order by ID")
    )
    .expectNextMatches(order -> order.id().equals(orderId))
    .as("order ID matches request")
    .verifyComplete();
```

Mục đích là khiến CI log chỉ ra bước nào không đạt. Không đổ toàn bộ request body chứa token, PII hay dữ liệu nhạy cảm vào assertion description.

### 19.2. Khi nào nhìn stack trace thôi chưa đủ?

Một lỗi như `StepVerifier timed out` chỉ cho biết publisher không phát tín hiệu mong đợi trong hạn. Cần lấy thêm:

- `orderId`, `eventId` hoặc `correlationId` của invocation.
- Trace/log Spring WebFlux và adapter (không lộ secret).
- PostgreSQL container log, migration và connection pool state.
- Broker topic/group, offset, publisher acknowledgements khi có messaging.
- Số lần retry và terminal error có bị `onErrorResume` che không.
- Subscription đã được tạo chưa, có backpressure demand/cancel không.
- Có consumer khác cùng worker/topic lấy message hay không.
- Nếu test dùng virtual time, publisher có được xây dựng trong supplier phù hợp không.

Đừng chỉ tăng timeout khi chưa xác định delay do CI, deadlock, backpressure, missing subscription hay bug logic.

## 20. Thực hành: ba cấp kiểm cùng một đơn hàng

**Bối cảnh:** ứng dụng WebFlux nhận `POST /api/orders`, gọi reactive `OrderService`, lưu `orders` qua R2DBC/PostgreSQL và phát `OrderCreated` qua broker. Nhóm muốn bảo vệ kết quả mà vẫn có phản hồi nhanh trên CI.

### Cấp A — Operator/service unit test

Cho `OrderService.validate(input)` trả `Mono<ValidatedOrder>`:

- `quantity = 0` phát `onError(IllegalArgumentException)`.
- Request hợp lệ phát một `ValidatedOrder` rồi `onComplete`.
- Thử ba loại ca: value, empty, error.
- Dùng StepVerifier để kiểm tín hiệu.
- Nếu có retry/backoff, dùng `withVirtualTime` và đếm attempts.

### Cấp B — WebFlux routing và binding

Dùng `WebTestClient` bound vào controller hoặc `@WebFluxTest` theo cấu hình của dự án:

- `POST /api/orders` với JSON hợp lệ trả 201 và DTO đúng.
- JSON thiếu `quantity` hoặc sai kiểu trả lỗi theo API contract.
- `Content-Type`/`Accept` sai được xử lý theo route.
- Khi response là `Flux` streaming, dùng `returnResult(...).getResponseBody()` và StepVerifier.
- Không tuyên bố đã kiểm PostgreSQL nếu repository là mock.

### Cấp C — API → PostgreSQL → broker

Dùng `@SpringBootTest`, R2DBC PostgreSQL Testcontainers và broker thật khi cần:

- Gửi request bằng WebTestClient bound vào server/context tương ứng.
- Assert response HTTP và field quan trọng.
- Query committed data qua reactive repository bằng StepVerifier.
- Publish/consume event thực với `eventId` riêng và chờ trạng thái cuối.
- Cleanup theo ID test hoặc dùng database/broker namespace riêng.
- Không dùng virtual time để giả lập network hoặc transaction thực.

| Cấp | Ranh giới | Công cụ chủ lực | Điều chưa chứng minh |
|---|---|---|---|
| A | Reactor operator/business rule | `StepVerifier`, `TestPublisher`, virtual time | HTTP, SQL, broker thật |
| B | HTTP routing/binding/response | `WebTestClient` + StepVerifier khi cần stream | Database và messaging nếu mock |
| C | WebFlux → R2DBC → broker | `WebTestClient`, `StepVerifier`, Testcontainers | TLS/ingress/deployed network nếu chỉ chạy embedded stack |

### 20.1. Ma trận test gợi ý

| Mã | Tình huống | Tín hiệu/side effect mong đợi |
|---|---|---|
| R01 | `Mono.just(order)` | Một `onNext` đúng order rồi `onComplete` |
| R02 | `Mono.empty()` | `onComplete` không có item |
| R03 | `Mono.error(domainError)` | `onError` đúng type |
| R04 | `Flux` ba event | Ba `onNext` đúng thứ tự rồi `onComplete` |
| R05 | Stream vô hạn | Hai item rồi `cancel` |
| R06 | Delay 10 phút virtual | Không có event trước hạn; phát đúng khi tiến clock |
| R07 | Retry hai lần rồi thành công | `onNext("OK")`, 3 attempts, complete |
| R08 | Retry vượt giới hạn | Terminal error, không treo |
| R09 | Backpressure request 0→1→2 | Không phát vượt demand được kiểm |
| R10 | JSON POST hợp lệ | HTTP 201, body/headers đúng |
| R11 | JSON sai kiểu | HTTP 4xx theo contract; service không ghi DB |
| R12 | R2DBC save/query | Row được đọc lại theo ref riêng |
| R13 | Reactive transaction lỗi ở outbox | Error và không có order/outbox đã commit |
| R14 | Broker consumer nhận event | Reservation cuối cùng đúng eventId |
| R15 | Duplicate event | Một side effect theo contract |
| R16 | Hai CI worker chạy cùng test | Không trùng ref, key, event/consumer state |

### 20.2. Câu hỏi tự kiểm tra

1. Vì sao `assertThat(mono).isNotNull()` không chứng minh HTTP request hoặc SQL đã chạy?
2. `onComplete` và `onError` có thể xuất hiện cùng nhau trong một subscription chuẩn không?
3. `expectNoEvent` vì sao nên đi sau `expectSubscription`?
4. `thenCancel` có chứng minh publisher hoàn tất thành công không?
5. Vì sao `Mono.empty()` vẫn pass với `verifyComplete()`?
6. Khi nào dùng `assertNext` thay `expectNextCount(1)`?
7. Tạo `Flux.interval` ở ngoài supplier có thể làm test virtual time gặp vấn đề gì?
8. Vì sao không dùng `withVirtualTime` để “tăng tốc” PostgreSQL Testcontainers?
9. R2DBC reactive transaction khác gì JPA persistence context/flush?
10. Nếu HTTP publish trả complete nhưng consumer chưa ghi reservation, cần assertion gì?
11. Vì sao một kết quả `false` từ `existsById` không kích hoạt `repeatWhenEmpty` nếu chưa lọc thành empty?
12. Khi nhiều worker dùng cùng topic, StepVerifier có tự cô lập event của từng test không?

## 21. Checklist trước khi đưa StepVerifier test vào CI

- [ ] Test dùng `StepVerifier.create(...)` để **subscribe** publisher cần kiểm.
- [ ] Có assert item, thứ tự và số lượng theo đúng contract, không chỉ verify publisher object tồn tại.
- [ ] Phân biệt `Mono.empty`, terminal error và publisher không bao giờ complete.
- [ ] Những bài test cần liveness đều có timeout hữu hạn.
- [ ] Khi dùng `expectNoEvent` đã xử lý subscription event phù hợp.
- [ ] Với stream vô hạn, xác định khi nào `thenCancel` thay cho `verifyComplete`.
- [ ] Virtual time chỉ dùng với publisher/scheduler có thể mô phỏng, và publisher được tạo trong supplier.
- [ ] Retry/backoff được kiểm số attempts, trạng thái cuối và error path.
- [ ] Khi kiểm demand, biết ranh giới prefetch/buffering và không suy rộng sang I/O.
- [ ] Khi kiểm WebFlux HTTP, WebTestClient đã cấu hình đúng binding/server và assert status/body.
- [ ] Khi kiểm R2DBC, có driver, database/schema thật và subscription thực, không chỉ trả `Mono.just`.
- [ ] Cấu hình transaction reactive và điểm commit/rollback được xác minh bằng dữ liệu ngoài transaction.
- [ ] Message consumer được quan sát bằng trạng thái cuối theo event/correlation ID.
- [ ] Dữ liệu test riêng cho mỗi invocation/worker, retry giữ nguyên ID khi cần.
- [ ] Không có `block()` hoặc `Thread.sleep` trên event-loop thread, không dùng sleep cố định để chờ async.
- [ ] Test không nuốt lỗi bằng `onErrorResume` mà thiếu assertion về hành vi fallback.
- [ ] Container, connection pool và broker được cleanup theo ownership/vòng đời rõ.
- [ ] Có thông tin log/tracing đủ để phân biệt timeout, missing subscription, backpressure và network failure.
- [ ] Những bài operator nhanh và integration hạ tầng nặng được phân tầng trong CI.
- [ ] Tên test và phần mô tả nêu đúng ranh giới đã kiểm, không tuyên bố quá mức.

## Kết luận

`StepVerifier` biến một publisher reactive thành một **kịch bản tín hiệu có thể kiểm chứng**: đăng ký, kiểm `onNext`, nhận `onError` hoặc `onComplete`, quản lý demand, mô phỏng thời gian và hủy subscription. Nó giải quyết các lỗ hổng của việc chỉ kiểm object `Mono`/`Flux` hoặc chặn đồng bộ bằng `block()`, nhưng **không tự tạo bằng chứng về hạ tầng thật**.

Với WebFlux, hãy kết hợp `WebTestClient` để kiểm HTTP contract; với R2DBC, dùng PostgreSQL Testcontainers và truy vấn reactive để kiểm dữ liệu thật; với messaging, kiểm publisher acknowledgements và trạng thái consumer cuối cùng theo event ID. Khi đảm bảo subscription thực sự xảy ra, transaction/commit đúng phạm vi, fixture độc lập và timeout có giới hạn, những bài test bất đồng bộ sẽ đáng tin cậy và ít flaky hơn khi chạy song song trong CI.
