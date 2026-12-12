# Kiểm tra complete, error, cancellation và timeout

## 1. Vì sao cần kiểm tra cả vòng đời reactive stream?

Trong ứng dụng Spring WebFlux, một API có thể trả `Mono<OrderView>` hoặc `Flux<OrderEvent>`. Assertion chỉ kiểm tra phần tử đầu tiên chưa đủ: stream có thể phát thêm dữ liệu ngoài dự kiến, không bao giờ hoàn tất, kết thúc bằng lỗi sau khi đã phát vài phần tử, hoặc tiếp tục giữ tài nguyên dù phía client đã ngừng đọc. Khi gọi database, Kafka hoặc dịch vụ HTTP bên ngoài, những tình huống này có thể làm kết nối bị giữ lâu, transaction không được kết thúc đúng hoặc tác vụ retry chạy sau khi test đã kết thúc.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, người học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc bên ngoài**. Bài thuộc chương **WebFlux và reactive**, sử dụng **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** nhằm xây dựng bộ test ổn định trong CI. Chủ đề trực tiếp là **kiểm tra complete, error, cancellation và timeout** ở những ranh giới reactive.

Sau bài học, bạn có thể:

- Phân biệt chính xác `onComplete`, `onError`, `cancel()` và `timeout`; xác định tín hiệu nào phát về downstream, tín hiệu nào đi ngược về upstream.
- Viết `StepVerifier` kiểm tra giá trị, thứ tự, kết thúc thành công, lỗi và hủy subscription.
- Dùng virtual time khi kiểm thử những operator dựa trên scheduler mà **không có I/O thật**.
- Kiểm tra Spring WebFlux qua `WebTestClient`, phân biệt application-context binding với HTTP server có cổng thật.
- Xử lý `WebClient` lỗi HTTP 4xx/5xx, lỗi kết nối, read timeout và cancellation theo đúng contract.
- Kiểm tra reactive database transaction với PostgreSQL/R2DBC Testcontainers và quan sát trạng thái đã commit.
- Tránh test treo, mất sự kiện, rò connection và rò fixture khi chạy song song trong CI.

**Nguyên tắc cốt lõi:** test một reactive publisher phải phát biểu rõ **giá trị nào xuất hiện, kết thúc ra sao, mất bao lâu và hệ thống còn tác vụ/tài nguyên gì sau khi kết thúc hoặc bị hủy**.

## 2. Mô hình Reactive Streams: tín hiệu và quyền điều khiển

`Publisher` phát dữ liệu cho `Subscriber` qua `Subscription`. Với Reactor, `Mono<T>` biểu diễn nguồn có **0 hoặc 1 phần tử**; `Flux<T>` có **0 đến nhiều phần tử**. Subscriber yêu cầu số lượng phần tử thông qua `request(n)` và có thể hủy thông qua `cancel()`.

Các tín hiệu quan trọng:

| Sự kiện | Hướng | Nghĩa | Tính chất |
| --- | --- | --- | --- |
| `onSubscribe(subscription)` | Publisher → subscriber | Bắt đầu tương tác | Subscriber nhận quyền `request/cancel` |
| `request(n)` | Subscriber → upstream | Yêu cầu tối đa n phần tử tại bước này | Cơ chế backpressure |
| `onNext(value)` | Publisher → subscriber | Có một phần tử | Không được phát sau tín hiệu kết thúc |
| `onComplete()` | Publisher → subscriber | Hoàn tất thành công | Tín hiệu terminal; không có `onNext` tiếp |
| `onError(throwable)` | Publisher → subscriber | Hoàn tất do lỗi | Tín hiệu terminal, thay thế `onComplete` |
| `cancel()` | Subscriber → upstream | Subscriber không còn muốn nhận dữ liệu | **Không phải** một `onComplete` hoặc `onError` downstream |

```mermaid
sequenceDiagram
    participant S as Subscriber / StepVerifier
    participant P as Reactor Publisher
    P->>S: onSubscribe(subscription)
    S->>P: request(1)
    P->>S: onNext(order)
    alt Thành công
        P->>S: onComplete()
    else Lỗi
        P->>S: onError(cause)
    else Client dừng
        S->>P: cancel()
        Note over S,P: Không có terminal signal downstream bắt buộc
    end
```

**Không có chuyện một subscription hợp lệ vừa `onComplete` vừa `onError`.** Từ góc nhìn subscriber, chúng là hai cách kết thúc loại trừ nhau. Cancellation là hành động ngược chiều từ consumer; đó không phải một lỗi mà server “trả về” như HTTP 500.

### 2.1. Terminal signal và cleanup callback khác nhau

Reactor có các hook phục vụ quan sát:

- `doOnComplete(...)`: được gọi với `Flux` khi upstream hoàn thành bình thường.
- `doOnSuccess(...)`: dùng với `Mono` khi thành công; với `Mono.empty()`, tham số thành công là `null`.
- `doOnError(...)`: quan sát lỗi, không tự chuyển lỗi thành thành công.
- `doOnCancel(...)`: quan sát việc cancel, không đồng nghĩa đã rollback mọi side effect.
- `doFinally(signalType -> ...)`: quan sát kết thúc do `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL` **ở vị trí hook được đặt trong chuỗi operator**.

`doFinally` thuận tiện để giải phóng tài nguyên/ghi telemetry, nhưng khi cleanup bất đồng bộ hoặc có thể phát sinh lỗi, nên dùng cơ chế quản lý tài nguyên có hợp đồng rõ như `usingWhen` để xử lý cả complete, error và cancel thay vì tự gọi tác vụ async “fire-and-forget” trong hook.

### 2.2. Timeout không phải tín hiệu gốc của Reactive Streams

`timeout(Duration)` là một **operator**: khi không nhận được signal theo thời hạn mà operator kiểm soát, nó thường **hủy upstream** rồi phát `onError(TimeoutException)` về downstream. Do vậy cùng một timeout có thể tạo:

```text
Upstream thấy: cancel
Downstream thấy: onError(TimeoutException)
```

Nếu cấu hình fallback (ví dụ `timeout(duration, fallbackPublisher)`), downstream có thể nhận dữ liệu từ fallback rồi `onComplete` thay vì `onError`. Test phải kiểm tra **policy cụ thể của ứng dụng**, không mặc định timeout luôn trả lỗi HTTP 504.

## 3. Cold publisher, subscription và deferred execution

Nhiều publisher của Reactor là **cold**: công việc có thể chưa chạy khi bạn chỉ xây pipeline. Nó được kích hoạt khi có subscriber. Đây là nguồn của nhiều test sai:

```java
Mono<Order> saved = orderRepository.save(order);
// Nếu chưa có subscription, lời gọi reactive DB có thể chưa thực thi.

StepVerifier.create(saved)
    .assertNext(value ->
        assertThat(value.getExternalId()).isEqualTo(order.getExternalId()))
    .verifyComplete();
```

Test này vừa tạo subscriber vừa kiểm tra `onNext` và `onComplete`. Việc chỉ gọi `save()` rồi assert database đã thay đổi là không đủ trong hệ thống R2DBC thực.

`Flux`/ `Mono` cũng có các nguồn **hot** hoặc multicasting (ví dụ `Sinks.Many`, `share()`). Với nguồn hot, dữ liệu có thể xuất hiện trước lúc subscriber được gắn, và test bỏ lỡ event nếu subscribe quá muộn.

| Loại nguồn | Đặc điểm thường gặp | Hệ quả với test |
| --- | --- | --- |
| Cold `Mono.fromCallable(...)` | Thực thi cho mỗi subscription theo operator | Subscribe bằng `StepVerifier` để kích hoạt |
| Cold DB R2DBC query | Query diễn ra khi subscribe | Mỗi subscription có thể tạo thêm một DB call |
| `Flux.interval(...)` | Phát theo scheduler sau subscription | Có thể dùng virtual time nếu dựng pipeline trong supplier |
| Hot shared publisher | Có thể phát trước khi test subscribe | Sắp xếp subscribe/readiness trước hành động |
| Kafka listener / HTTP SSE | Có lifecycle ngoài subscriber của test | Cần readiness, correlation ID và cleanup theo ranh giới |

**Bẫy:** một test subscribe hai lần cùng cold `Mono` có side effect có thể kích hoạt **hai lần** tạo order/HTTP call. Nếu muốn assert cùng một kết quả và tránh thực thi lặp, thiết kế lại fixture hoặc sử dụng caching có chủ đích; đừng thêm `cache()` vào production chỉ để test thuận tiện.

## 4. StepVerifier: kiểm tra complete có chủ đích

`StepVerifier` của `reactor-test` là công cụ nền tảng để kiểm chứng chuỗi tín hiệu. Ví dụ đầy đủ về `Mono` có một giá trị:

```java
@Test
void givenExistingOrder_whenLoading_thenEmitsOneValueAndCompletes() {
    Mono<OrderView> result =
        Mono.just(new OrderView("order-1", "PENDING"));

    StepVerifier.create(result)
        .assertNext(order -> {
            assertThat(order.orderId()).isEqualTo("order-1");
            assertThat(order.status()).isEqualTo("PENDING");
        })
        .expectComplete()
        .verify(Duration.ofSeconds(3));
}
```

Giả định `OrderView` là Java record mẫu. Nếu phần tử không đến, sai giá trị, có thêm phần tử hoặc publisher báo lỗi thay vì complete, `StepVerifier` phải fail. `verify(Duration)` giúp giới hạn thời gian thực thi phép kiểm tra, thay vì để job CI chờ mãi.

### 4.1. Mono.empty() là thành công không có phần tử

```java
@Test
void givenUnknownId_whenFinding_thenCompletesWithoutValue() {
    Mono<OrderView> result = Mono.empty();

    StepVerifier.create(result)
        .expectComplete()
        .verify(Duration.ofSeconds(3));
}
```

`Mono.empty()` không giống `Mono.error(new NotFoundException(...))`. Nếu service contract nói “unknown ID = empty” rồi controller ánh xạ thành HTTP 404, có thể test riêng service bằng `verifyComplete()` và test controller bằng `WebTestClient` assert 404. Không viết một assertion chung cho cả hai ranh giới rồi bỏ qua sự khác biệt.

### 4.2. Flux có nhiều phần tử và thứ tự xác định

```java
@Test
void givenTwoEvents_whenReadingHistory_thenEmitsBothAndCompletes() {
    Flux<String> events = Flux.just("CREATED", "CONFIRMED");

    StepVerifier.create(events)
        .expectNext("CREATED")
        .expectNext("CONFIRMED")
        .expectComplete()
        .verify(Duration.ofSeconds(3));
}
```

Nếu nguồn có thể emit phần tử không theo thứ tự (chẳng hạn `flatMap` trên các IO concurrent), đừng assert thứ tự giả định. Khi ordering là contract, dùng operator hoặc thiết kế cho phép ordering và giữ assertion mạnh. Khi ordering **không** là contract, cân nhắc `recordWith`, `expectNextMatches` hoặc các phép kiểm tra tập kết quả phù hợp.

### 4.3. Flux.empty khác Flux.never

```java
StepVerifier.create(Flux.<String>empty())
    .verifyComplete();
```

`Flux.empty()` kết thúc ngay. Trái lại, `Flux.never()` **không phát `onNext`, `onError` hay `onComplete`**: một test gọi `verifyComplete()` lên nguồn đó không có timeout có thể treo. Nếu muốn kiểm tra một stream chưa phát gì trong một khoảng thời gian, thiết lập timeout hoặc virtual time và **chủ động cancel**.

## 5. Kiểm tra error: lỗi phải kết thúc stream theo contract

Trong Reactor, lỗi là `onError` terminal, không phải một “giá trị lỗi” trộn trong `onNext` trừ khi domain định nghĩa wrapper riêng. Một error signal có thể xuất hiện trước hoặc sau vài phần tử.

### 5.1. Lỗi ngay trước giá trị đầu tiên

```java
@Test
void givenDuplicateExternalId_whenSaving_thenFailsWithConflict() {
    Mono<OrderView> result =
        Mono.error(new DuplicateOrderException("externalId exists"));

    StepVerifier.create(result)
        .expectErrorMatches(error ->
            error instanceof DuplicateOrderException
                && error.getMessage().contains("externalId"))
        .verify(Duration.ofSeconds(3));
}
```

Đây là test signal cho ví dụ domain; nếu muốn chứng minh PostgreSQL unique constraint thật, dùng Testcontainers và repository R2DBC thật, tạo duplicate fixture với transaction rõ ràng. Test `Mono.error(...)` tự tạo không chứng minh DB.

### 5.2. Lỗi sau một phần dữ liệu

```java
@Test
void givenStreamFailsAfterOneEvent_thenSubscriberSeesPartialDataAndError() {
    Flux<String> result = Flux.concat(
        Flux.just("CREATED"),
        Flux.error(new IllegalStateException("stream unavailable"))
    );

    StepVerifier.create(result)
        .expectNext("CREATED")
        .expectErrorMatches(error ->
            error instanceof IllegalStateException
                && error.getMessage().contains("unavailable"))
        .verify(Duration.ofSeconds(3));
}
```

Điều này đặc biệt quan trọng với **Server-Sent Events (SSE)**: HTTP headers/status có thể đã được gửi trước khi publisher lỗi. Khi response đã commit một phần, server không thể tùy ý đổi HTTP status thành 500 và phát lại một JSON error body tiêu chuẩn. Cần contract cho lỗi giữa stream: đóng stream, event lỗi có cấu trúc hoặc cơ chế reconnect/replay.

### 5.3. onErrorResume có thể làm test xanh giả

```java
Mono<OrderView> result = repository.findById(orderId)
    .onErrorResume(error -> Mono.empty());
```

Đoạn mã này biến **mọi lỗi repository** thành `Mono.empty()`, có thể làm hỏng dữ liệu, timeout hoặc mất DB bị nhầm với “không tìm thấy”. Với business contract nghiêm ngặt, chỉ fallback cho lỗi có chủ đích:

```java
Mono<OrderView> result = repository.findById(orderId)
    .onErrorResume(
        InventoryTemporarilyUnavailable.class,
        error -> cachedOrderView(orderId)
    );
```

`cachedOrderView` chỉ là helper minh họa, và fallback phù hợp hay không phụ thuộc API. Test phải chứng minh **lỗi nào được fallback, lỗi nào vẫn báo error**, tránh `onErrorReturn` hoặc `onErrorComplete` che toàn bộ lỗi infrastructure.

### 5.4. Một lỗi Java exception khác response HTTP 4xx/5xx

`WebClient.retrieve()` thường ánh xạ HTTP 4xx/5xx thành `WebClientResponseException` nếu không cấu hình xử lý status khác. Nếu bạn dùng `exchangeToMono`, response status/body mapping phải được thực hiện có chủ đích. Connection refused, DNS failure và TLS handshake không có HTTP response hợp lệ; chúng thường đi qua các exception khác như `WebClientRequestException`.

**Bài test cần kiểm tra cả HTTP status của server, error signal của client và trạng thái nghiệp vụ**, không đánh đồng cả ba.

## 6. Cancellation: subscriber dừng chứ publisher không “thành công”

Cancellation có thể xảy ra khi client đóng kết nối SSE, rời trang, hủy một HTTP request in-flight, hoặc một operator như `take(n)` đã nhận đủ phần tử. `cancel()` là lệnh từ downstream sang upstream, không phải `onComplete` được gửi ngược lên.

### 6.1. StepVerifier kiểm chứng lệnh cancel

```java
@Test
void givenContinuousEvents_whenClientCancels_thenUpstreamIsCancelled() {
    AtomicBoolean cancelled = new AtomicBoolean(false);

    StepVerifier.withVirtualTime(() ->
            Flux.interval(Duration.ofSeconds(1))
                .doOnCancel(() -> cancelled.set(true))
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectNext(0L, 1L)
        .thenCancel()
        .verify();

    assertThat(cancelled).isTrue();
}
```

Điều test trên chứng minh: khi subscriber là `StepVerifier` chủ động hủy, hook `doOnCancel` trong publisher thấy lệnh đó. Nó **chưa chứng minh** HTTP server ở process khác đã nhận TCP disconnect hoặc database query đã dừng. Muốn chứng minh propagation qua HTTP, cần test tích hợp có network thật và quan sát phía server.

### 6.2. Cẩn thận với doFinally và vị trí đặt hook

```java
AtomicReference<SignalType> finalSignal = new AtomicReference<>();

Flux<Long> stream = Flux.interval(Duration.ofMillis(100))
    .doFinally(finalSignal::set);

StepVerifier.create(stream)
    .expectNext(0L)
    .thenCancel()
    .verify(Duration.ofSeconds(5));

assertThat(finalSignal).hasValue(SignalType.CANCEL);
```

Mẫu này cho thấy `doFinally` có thể quan sát `CANCEL`. Với những publisher/operator chạy trên scheduler khác, callback cleanup và assertion trên biến quan sát có thể chịu race: dùng tín hiệu đồng bộ thích hợp hoặc Awaitility có giới hạn thay vì một phép đọc tức thì không ổn định. `doOnTerminate` không thay thế `doFinally` cho case cancellation vì termination callback đó không bao gồm cancel.

### 6.3. take(n) làm gì?

```java
Flux<Long> limited = Flux.interval(Duration.ofMillis(100))
    .take(3);

StepVerifier.create(limited)
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
```

Đối với subscriber, `take(3)` có thể phát `onComplete` sau ba phần tử; với một upstream vô hạn, nó **hủy upstream** để ngừng nhận thêm. Vì vậy cùng một workflow có thể quan sát **downstream complete** và **upstream cancel** tùy vị trí hook. Test không được xem hai từ đó đồng nghĩa hoặc mâu thuẫn.

### 6.4. Cancellation không thu hồi side effect đã commit

Một client cancel sau khi server đã commit order trong PostgreSQL **không tự đảo ngược transaction đã commit**. Cancel có thể giải phóng subscription/connection hoặc cố ngắt công việc chưa hoàn tất; nhưng side effect bên ngoài như Kafka event đã publish, HTTP request tới Inventory hay transaction đã commit có thể vẫn còn.

Với API tạo order, cần idempotency key và cơ chế đối soát để client retry an toàn sau timeout/cancellation. Không viết test `clientCancels_thenDatabaseMustBeEmpty` trừ khi đó thực sự là hợp đồng và kiến trúc bảo đảm transaction chưa commit khi cancel.

## 7. Timeout trong Reactor: những policy khác nhau

Khái niệm “timeout” có nhiều tầng:

| Loại | Điểm áp dụng | Triệu chứng | Có thể dùng virtual time? |
| --- | --- | --- | --- |
| `Mono.timeout(Duration)` hoặc `Flux.timeout(...)` | Reactor operator | Upstream bị cancel, downstream lỗi `TimeoutException` nếu không có fallback | Có, với scheduler được virtual hóa |
| `StepVerifier.verify(Duration)` | Hạn mức đợi của test | Test thất bại nếu chưa xác minh xong | Không thay timeout operator của ứng dụng |
| TCP connect timeout | HTTP client kết nối socket | Connection chưa thiết lập đúng hạn | Không: cần networking thật |
| HTTP response/read timeout | HTTP client/transport | Socket đã mở nhưng không có dữ liệu đúng hạn | Không: cần I/O/scheduler thực |
| Gateway/server request timeout | Proxy/gateway/web server | HTTP response lỗi hoặc kết nối đóng theo policy | Cần test HTTP thật |
| Workflow deadline | Nghiệp vụ async qua Kafka/DB | Order vẫn `PENDING` quá SLA | Dùng polling/clock test theo contract |

Đừng kiểm thử read timeout bằng cách chỉ gọi `Mono.never().timeout(...)`; đó là **operator test**, chưa chứng minh WebClient/Netty đọc socket đúng timeout.

### 7.1. Operator timeout phát lỗi

```java
@Test
void givenNeverCompletingPublisher_whenTimedOut_thenEmitsTimeoutError() {
    Mono<String> result = Mono.<String>never()
        .timeout(Duration.ofSeconds(5));

    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(Duration.ofSeconds(5))
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(5))
        .expectError(TimeoutException.class)
        .verify();
}
```

Biến `result` ở đầu là hình minh họa của pipeline thực; chính `Supplier` bên trong `withVirtualTime` **tạo lại publisher và operator** để scheduler có thể được điều khiển bằng virtual time. Trong test thực chỉ nên giữ một pipeline cần verify, tránh dựng một publisher bỏ đi.

### 7.2. Timeout có fallback

```java
@Test
void givenSlowDependency_whenTimedOut_thenReturnsCachedFallback() {
    Mono<String> result = Mono.<String>never()
        .timeout(
            Duration.ofSeconds(3),
            Mono.just("CACHED")
        );

    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(Duration.ofSeconds(3), Mono.just("CACHED"))
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(3))
        .expectNext("CACHED")
        .verifyComplete();
}
```

Với fallback, downstream thành công không có nghĩa dependency thật đã thành công. Nếu fallback được phép dùng cache, test còn phải kiểm tra freshness, status/response marker và chính sách cho dữ liệu stale. Nếu timeout không được phép fallback, test phải yêu cầu error signal và không tạo một order `CONFIRMED` sai.

### 7.3. Timeout giữa các phần tử

`Flux.timeout(Duration)` không chỉ áp dụng cho phần tử đầu tiên: nó có thể áp giới hạn thời gian chờ **tín hiệu tiếp theo**, tùy overload/operator. Một stream đã phát `CREATED` rồi im lặng quá lâu có thể phát `onError(TimeoutException)`. Với một stream SSE theo thiết kế có khoảng im lặng dài, timeout phải phù hợp heartbeat/application contract; không tự cắt stream bình thường.

## 8. VirtualTimeScheduler: tăng tốc test của operator, không giả lập socket

`StepVerifier.withVirtualTime(...)` sử dụng virtual scheduling cho những operator Reactor được tạo **trong supplier** và dùng scheduler bị thay thế. Nhờ đó một `delayElements(Duration.ofHours(1))` có thể được kiểm tra theo logic thời gian mà không đợi một giờ thật.

```java
@Test
void givenDelayedEvent_whenVirtualTimeAdvances_thenEmitsAndCompletes() {
    StepVerifier.withVirtualTime(() ->
            Mono.just("READY")
                .delayElement(Duration.ofMinutes(10))
        )
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(9))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("READY")
        .verifyComplete();
}
```

**Chi tiết:** `expectSubscription()` đặt trước `expectNoEvent`, vì tín hiệu subscription cũng được tính là một sự kiện trong quy trình kỳ vọng. Dựng publisher trước khi gọi `withVirtualTime` có thể làm operator lấy scheduler thật quá sớm, khiến virtual time không hiệu quả.

Virtual time **không điều khiển được** JDBC/R2DBC socket, Netty HTTP response, Docker startup, Kafka broker, OS DNS hoặc những scheduler tùy biến không nằm dưới cơ chế virtual-time của Reactor. Đối với integration test, ưu tiên timeout ngắn hợp lý và readiness/polling có giới hạn; giữ virtual time cho logic thuần reactive hoặc code injection `Clock/Scheduler` có khả năng kiểm soát.

### 8.1. Tránh kết hợp virtual time với blocking

Không `Thread.sleep(...)` trong pipeline virtual-time rồi cho rằng thời gian đã được đẩy nhanh. Không gọi `block()` trên Reactor Netty event-loop thread; thao tác blocking có thể gây lỗi hoặc làm nghẽn event loop. Nếu tích hợp thư viện blocking như JDBC/JPA, cần thiết kế adapter/scheduler phù hợp và biết transaction boundary; việc `subscribeOn(boundedElastic())` không tự biến JPA thành R2DBC hoặc bảo đảm reactive transaction context.

### 8.2. Giới hạn thời gian test

Một số `StepVerifier` dùng overload `verify(Duration)`; với các shortcut như `verifyComplete()`, có thể dùng timeout mặc định được cấu hình theo phiên bản reactor-test hoặc chuyển sang `expectComplete().verify(Duration)`. Trong suite CI, chọn timeout được kiểm soát thay vì để một `Flux.never()` treo vô hạn.

## 9. Backpressure, request(n) và giới hạn phần tử nhận

Reactive Streams cho phép subscriber chủ động yêu cầu lượng phần tử được phát. Nếu kiểm tra luồng dài hoặc xử lý chậm, test nên phân biệt **không có demand** với **publisher bị treo**.

```java
@Test
void givenTenItems_whenRequestingTwo_thenOnlyTwoAreRequiredBeforeCancel() {
    Flux<Integer> source = Flux.range(1, 10);

    StepVerifier.create(
            source,
            StepVerifierOptions.create().initialRequest(0)
        )
        .expectSubscription()
        .thenRequest(2)
        .expectNext(1, 2)
        .thenCancel()
        .verify(Duration.ofSeconds(3));
}
```

`initialRequest(0)` giúp test chủ động kiểm soát demand; `thenRequest(2)` yêu cầu hai phần tử rồi `thenCancel` dừng. Test này xác minh đúng chuỗi signal ở phía test subscriber. Trong pipeline thực với `publishOn`, `flatMap` hoặc prefetch, lượng demand tới upstream có thể khác 2 do operator, vì vậy không tự suy luận “DB chỉ đọc đúng 2 row” nếu chưa có instrumentation chứng minh điều đó.

### 9.1. take, limitRate và backpressure không phải cleanup

`take(2)` giới hạn dữ liệu downstream; `limitRate` điều chỉnh cách request được truyền, còn cancellation yêu cầu dừng upstream. Các operator này giúp tối ưu áp lực nhưng **không bảo đảm** đã hủy được tác vụ blocking, transaction đã commit hoặc message Kafka đã được xử lý. Nếu subscriber cancel sau khi nhận hai event, cần kiểm tra resource/side effect tùy boundary.

### 9.2. Khi Flux là một dòng vô hạn

Streaming API có thể là SSE, price updates, progress events. Một test không nên `collectList()` trên Flux vô hạn hoặc gọi `blockLast()` khi không có terminal signal. Thay vào đó:

- Chỉ đọc N sự kiện cần kiểm tra.
- Dùng `StepVerifier.expectNextMatches(...)` với các expected values.
- Chủ động `thenCancel()` và xác minh resource được đóng theo contract.
- Đặt timeout để không treo CI khi event không đến.

## 10. WebFlux controller: complete/error trở thành HTTP thế nào?

Giả sử ứng dụng có controller reactive:

```java
@RestController
@RequestMapping("/orders")
final class OrderController {

    private final ReactiveOrderService orders;

    OrderController(ReactiveOrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    Mono<OrderView> findOne(@PathVariable UUID id) {
        return orders.findById(id)
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Order not found"
                )
            ));
    }

    @PostMapping
    Mono<ResponseEntity<CreateOrderResponse>> create(
            @Valid @RequestBody Mono<CreateOrderRequest> request) {
        return request
            .flatMap(orders::create)
            .map(created ->
                ResponseEntity.accepted().body(
                    new CreateOrderResponse(created.orderId())
                )
            );
    }
}
```

Các domain classes và `ReactiveOrderService` là API minh họa. Chú ý `@RequestBody Mono<CreateOrderRequest>` được bind theo cơ chế WebFlux, còn `flatMap` làm việc với kết quả bất đồng bộ. Nếu không khai báo `@Valid` đúng cách theo phiên bản/framework, validation của DTO có thể không chạy như mong đợi; test phải gửi request sai và assert HTTP 400 thật sự.

### 10.1. Mono.empty có thể ánh xạ HTTP 200 rỗng nếu không xử lý

Nếu controller chỉ `return orders.findById(id)` và service phát `Mono.empty()`, response sẽ không tự nhiên trở thành HTTP 404 trong mọi kiểu handler. Ví dụ trên chủ động `switchIfEmpty(Mono.error(new ResponseStatusException(...)))` để xác định contract **unknown ID = 404**.

Phân biệt ba ranh giới:

| Kết quả service | Cách controller xử lý | Kỳ vọng HTTP |
| --- | --- | --- |
| `Mono.just(order)` rồi complete | Serialize OrderView | 200 + JSON |
| `Mono.empty()` | `switchIfEmpty` thành Not Found | 404 |
| `Mono.error(DomainException)` | Exception handler theo contract | 4xx hoặc 5xx phù hợp |
| Publisher chậm/vô hạn | Timeout/fallback theo policy | Có thể 503/504 hoặc hủy kết nối; tùy thời điểm response commit |

HTTP status không phải bản sao trực tiếp của Reactor signal. `onError` của `WebClient` khi **đọc một HTTP 503** khác với `onError` của publisher **phục vụ một HTTP response** cho client bên ngoài.

## 11. @WebFluxTest và WebTestClient: slice không mở cổng thật

`@WebFluxTest` là một Spring Boot test slice dành cho WebFlux controller/handler components, có thể dùng `WebTestClient` để kiểm tra routing, validation, JSON và error mapping trong **mock application context**, không cần lắng nghe port TCP.

```java
@WebFluxTest(controllers = OrderController.class)
class OrderControllerWebFluxTest {

    @Autowired WebTestClient webTestClient;

    @MockitoBean ReactiveOrderService orders;

    @Test
    void givenUnknownOrder_whenGetting_thenReturns404() {
        UUID id = UUID.randomUUID();

        when(orders.findById(id)).thenReturn(Mono.empty());

        webTestClient.get()
            .uri("/orders/{id}", id)
            .exchange()
            .expectStatus().isNotFound();
    }
}
```

`@MockitoBean` được hỗ trợ trong những phiên bản Spring Framework mới; các dự án Spring Boot cũ có thể dùng `@MockBean`. Chọn annotation khớp phiên bản build. Khi test controller chỉ có `ReactiveOrderService` mock, bài test **không chứng minh** R2DBC/Kafka hoặc network socket đã hoạt động.

### 11.1. WebTestClient có hai cách bind với ý nghĩa rất khác

| Cách setup | Có HTTP socket thật? | Điều được kiểm tra |
| --- | --- | --- |
| `WebTestClient.bindToController(controller)` | Không | Controller đơn lẻ qua mock request |
| `WebTestClient.bindToApplicationContext(context)` | Không | WebFlux stack trong context, không cần server listener |
| `@WebFluxTest` + `WebTestClient` | Thường không | WebFlux slice với test bindings |
| `WebTestClient.bindToServer().baseUrl(url)` | **Có** | HTTP client thật tới server đang chạy |
| `@SpringBootTest(RANDOM_PORT)` + client bind tới server | **Có** | Embedded server, HTTP stack và Spring context thực |

Một test gọi `webTestClient.exchange()` **không tự chứng minh** socket thật: phải xem client được bind bằng cách nào. Nếu tiêu chí là DNS, TCP, TLS hoặc connection pool, cần `bindToServer()` hoặc setup tương đương.

### 11.2. Kiểm tra lỗi WebFlux bằng WebTestClient

```java
@Test
void givenInvalidBody_whenPosting_thenReturns400() {
    webTestClient.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(Map.of("sku", "BOOK-1", "quantity", 0))
        .exchange()
        .expectStatus().isBadRequest();
}
```

Mã trên giả định DTO có Bean Validation constraint buộc quantity dương và các trường bắt buộc. Không chỉ test status khi contract có error body: thêm `expectHeader().contentTypeCompatibleWith(...)` và `expectBody().jsonPath(...)` theo response schema thực. Phải kiểm tra không phát sinh DB write nếu persistence nằm trong phạm vi bài test.

## 12. WebTestClient kết nối HTTP server thật

Để kiểm chứng Spring Boot WebFlux server chạy trên cổng thật, dùng `@SpringBootTest` với `RANDOM_PORT`, sau đó bind client tới port đã cấp:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class OrderReactiveHttpIT {

    @LocalServerPort
    int port;

    WebTestClient http;

    @BeforeEach
    void connectToRealServer() {
        http = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(10))
            .build();
    }

    @Test
    void givenMissingOrder_whenGettingViaHttp_thenReturns404() {
        http.get()
            .uri("/orders/{id}", UUID.randomUUID())
            .exchange()
            .expectStatus().isNotFound();
    }
}
```

`@LocalServerPort` có nghĩa khi embedded server thực sự chạy. `localhost` phù hợp vì JUnit và embedded server cùng host JVM trong ví dụ này; nếu app chạy trong Docker container khác hoặc dùng remote Docker runtime, phải lấy endpoint có thể truy cập từ nơi client chạy.

**Lưu ý web stack:** nếu cả `spring-boot-starter-web` và `spring-boot-starter-webflux` có mặt, Spring Boot thường ưu tiên MVC servlet application type. Đừng gọi test là WebFlux server test chỉ vì có `WebTestClient`; kiểm tra ứng dụng production thật sự chạy reactive stack và giữ web application type tương ứng. Có thể cấu hình loại ứng dụng có chủ đích khi thiết kế một integration test, nhưng không thay kiến trúc đang được kiểm chứng chỉ để assertions xanh.

### 12.1. WebTestClient dùng kiểu synchronous test API

`WebTestClient` cung cấp fluent test assertions, ví dụ `exchange().expectStatus().isOk()`. Lời gọi test API thường **chờ một response** để thực hiện assertion nhưng không có nghĩa application flow nội bộ đã trở thành blocking. Với SSE/streaming response vô hạn, cần lấy response body `Flux` để subscribe/consume/cancel đúng cách, không chờ toàn bộ body hoàn tất.

### 12.2. Phân biệt response timeout của WebTestClient

`responseTimeout(Duration)` là timeout ở phía test client/chờ response, không phải bằng chứng `Mono.timeout` hay timeout policy của server. Nếu request timeout trước lúc nhận response, test có thể không có HTTP status để assert. Để kiểm tra chính sách timeout server, phải xác minh cả **status/body hoặc error signal** mà server trả theo contract.

## 13. Kiểm thử SSE: nhận dữ liệu, hủy và kiểm chứng server cleanup

SSE là tình huống điển hình của `Flux` có thể kéo dài liên tục:

```java
@GetMapping(
    value = "/orders/events",
    produces = MediaType.TEXT_EVENT_STREAM_VALUE
)
Flux<ServerSentEvent<String>> events() {
    return Flux.interval(Duration.ofMillis(100))
        .map(sequence ->
            ServerSentEvent.<String>builder()
                .event("order-progress")
                .data("event-" + sequence)
                .build()
        )
        .doFinally(signalType ->
            streamLifecycle.recordTermination(signalType)
        );
}
```

`streamLifecycle` là một dependency/recorder minh họa để quan sát lifecycle phía server; cần bổ sung bean có scope phù hợp trong code thực. Test qua server thật:

```java
@Test
void givenOpenSseStream_whenClientConsumesTwoEvents_thenCancels() {
    FluxExchangeResult<ServerSentEvent<String>> response =
        http.get()
            .uri("/orders/events")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM)
            .returnResult(
                new ParameterizedTypeReference<ServerSentEvent<String>>() {}
            );

    StepVerifier.create(response.getResponseBody())
        .assertNext(event ->
            assertThat(event.data()).isEqualTo("event-0"))
        .assertNext(event ->
            assertThat(event.data()).isEqualTo("event-1"))
        .thenCancel()
        .verify(Duration.ofSeconds(5));
}
```

Phương thức và kiểu `FluxExchangeResult`, `ServerSentEvent`, `ParameterizedTypeReference` thuộc bộ WebFlux/WebTestClient phù hợp; event serialization/decoding và tốc độ phát cần điều chỉnh theo API thật.

**Quan trọng:** `StepVerifier.thenCancel()` trước tiên chỉ chứng minh **HTTP client response body subscription đã bị hủy**. Để kết luận **server đã thấy disconnect và cleanup**, cần có một observable server-side signal như `doFinally(CANCEL)`, metric số subscription còn hoạt động hoặc tài nguyên thật được đóng. Vì TCP disconnect/cancel propagation có thể có độ trễ, dùng Awaitility hoặc một cơ chế đồng bộ có giới hạn để xác minh server-side termination; không assert tức thì trên một biến trong JVM và cho rằng mọi nền tảng đều đồng bộ.

### 13.1. Kiểm thử lỗi sau khi SSE bắt đầu phát

Nếu một `Flux` đã phát vài SSE event và response HTTP headers đã commit, lỗi tiếp theo có thể kết thúc connection hoặc được diễn đạt bằng **event lỗi chuyên biệt** nếu protocol contract có định nghĩa. Không kỳ vọng response status tự chuyển từ 200 sang 500 sau khi client đã nhận headers 200.

Các lựa chọn hợp đồng:

1. Đóng stream, client reconnect có `Last-Event-ID` hoặc resume token nếu ứng dụng hỗ trợ.
2. Phát một SSE event kiểu `error` trước khi kết thúc (đây là **dữ liệu**, không phải `onError` ở tầng client).
3. Với lỗi trước khi headers được commit, trả HTTP error response bình thường.

Test cần ghi rõ cách chọn: lỗi stream, lỗi HTTP status và SSE event `error` là ba thứ khác nhau.

## 14. WebClient outbound: response lỗi, request lỗi và timeout

Giả sử `OrderService` gọi Inventory qua `WebClient`. Adapter phải xử lý đúng HTTP 503, malformed JSON, timeout, retry và cancellation.

```java
final class InventoryClient {
    private final WebClient client;

    InventoryClient(WebClient.Builder builder, String baseUrl) {
        client = builder.baseUrl(baseUrl).build();
    }

    Mono<Reservation> reserve(ReservationRequest request) {
        return client.post()
            .uri("/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(request)
            .retrieve()
            .onStatus(
                status -> status.value() == 503,
                response -> Mono.just(
                    new InventoryTemporarilyUnavailable("Inventory 503")
                )
            )
            .bodyToMono(Reservation.class)
            .timeout(Duration.ofSeconds(2));
    }
}
```

`InventoryTemporarilyUnavailable` là exception domain minh họa (thường extends `RuntimeException`); DTO/request/imports cần có trong dự án. `timeout(2s)` là **Reactor operator timeout** trên kết quả; nếu cần test TCP connect/read timeout của Reactor Netty, còn phải cấu hình `HttpClient`/connector theo policy thực.

### 14.1. Dùng HTTP stub trên socket thật cho integration test

Để kiểm tra HTTP request/response thật của `WebClient`, khởi động WireMock/MockWebServer trên một port động (có thể qua Testcontainers), tạo `InventoryClient` trỏ tới `http://<host>:<mapped-port>`, cấu hình response 503 và kiểm tra `StepVerifier`:

```java
@Test
void givenInventory503_whenReserving_thenEmitsRetryableError() {
    inventoryStubReturns503ForReservations();

    Mono<Reservation> result = inventoryClient.reserve(
        new ReservationRequest("order-1", "BOOK-1", 2)
    );

    StepVerifier.create(result)
        .expectError(InventoryTemporarilyUnavailable.class)
        .verify(Duration.ofSeconds(5));

    verifyInventoryStubReceivedReservation("order-1");
}
```

Hai helper minh họa cần được hiện thực bằng HTTP stub request journal. Test này có thể chứng minh mapping HTTP 503 sang exception domain và request thực được gửi tới stub. Không tự kết luận consumer Kafka đã retry hoặc PostgreSQL đã rollback nếu bài test chưa bật/kiểm tra chúng.

### 14.2. Status 503 khác connection refused

| Điều kiện | Response HTTP có tồn tại? | Reactive error thường gặp | Ý nghĩa |
| --- | --- | --- | --- |
| Inventory trả 503 | Có | `WebClientResponseException` hoặc domain error theo `onStatus` | Server đã nhận request và trả status |
| Inventory trả JSON sai | Có, có thể 200 | Decoding/serialization exception | Contract body sai |
| DNS không phân giải | Không | `WebClientRequestException` và cause liên quan DNS | Không tới HTTP handler |
| Kết nối TCP bị từ chối | Không | `WebClientRequestException` với connect cause | Không có listener phù hợp |
| TLS handshake thất bại | Không có response HTTP hợp lệ | SSL/TLS cause | Trust chain, hostname, protocol hoặc client certificate |
| Response read timeout | Chưa có response hoàn chỉnh | Transport timeout hoặc `TimeoutException` nếu operator timeout | Phải phân biệt tầng client/operator |
| Client hủy request | Có thể đã gửi được request | Upstream `cancel`, không nhất thiết onError downstream | Side effect có thể vẫn tồn tại |

**Cảnh báo:** exact exception class/cause chain thay đổi theo WebClient connector, Reactor Netty và phiên bản thư viện. Đừng assert toàn bộ stack trace/message. Nên map các lỗi cần phân loại thành domain exception ổn định, và trong integration test kiểm tra nguyên nhân đủ để biết mình gây lỗi tại đúng tầng.

### 14.3. onErrorResume và retry policy

Một code kiểu:

```java
return client.reserve(request)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .filter(InventoryTemporarilyUnavailable.class::isInstance)
    );
```

chỉ retry những lỗi được filter chọn. Test cần:

- Stub trả 503 rồi 200: assert thành công và số HTTP requests theo policy.
- Stub luôn trả 503: assert error cuối và không xác nhận order sai.
- Stub trả 400 validation: assert **không retry** khi 400 không phải transient.
- Request timeout sau khi Inventory đã giữ hàng: assert idempotency key giữ nguyên giữa các lần thử.
- Client cancel giữa retry backoff: assert không phát thêm HTTP request ngoài ý muốn theo cancellation policy.

Không `retry()` vô hạn vì có thể làm CI treo và tạo duplicate side effects. Với lỗi có thể đã được provider xử lý trước khi connection đứt, retry chỉ an toàn khi có idempotency hoặc reconciliation.

## 15. Reactive transaction và PostgreSQL Testcontainers

Với Spring WebFlux có database truy cập reactive, một kiến trúc phổ biến dùng **R2DBC** và `R2dbcTransactionManager`/ `TransactionalOperator`. Một datasource JDBC/Hibernate thông thường không tự trở thành non-blocking chỉ vì controller trả `Mono`.

### 15.1. Nối PostgreSQL Testcontainer vào R2DBC

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ReactiveOrderDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void r2dbcProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.r2dbc.url",
            () -> "r2dbc:postgresql://" + POSTGRES.getHost()
                + ":" + POSTGRES.getMappedPort(5432)
                + "/" + POSTGRES.getDatabaseName()
        );
        registry.add("spring.r2dbc.username", POSTGRES::getUsername);
        registry.add("spring.r2dbc.password", POSTGRES::getPassword);
    }
}
```

Đoạn này dùng JDBC-capable `PostgreSQLContainer` để chạy PostgreSQL thật nhưng đăng ký URL **R2DBC** cho reactive connection factory. `POSTGRES.getJdbcUrl()` có dạng `jdbc:postgresql://...`; **không** đưa thẳng giá trị JDBC URL vào `spring.r2dbc.url`. Cần bổ sung R2DBC PostgreSQL driver, Spring Data R2DBC, schema/migration setup và dependency version phù hợp.

Flyway/Liquibase có thể cần kết nối JDBC riêng cho migration; không giả định cấu hình R2DBC URL tự khiến migration chạy. Nếu muốn kiểm thử migration production, thiết lập một nguồn kết nối/migration chính xác và xác minh schema trên database sạch.

### 15.2. TransactionalOperator và Reactor context

```java
Mono<Order> createOrder(CreateOrder command) {
    Order pending = Order.pending(
        command.externalOrderId(),
        command.sku(),
        command.quantity()
    );

    return orders.save(pending)
        .flatMap(saved ->
            outbox.save(OutboxEvent.created(saved))
                .thenReturn(saved)
        )
        .as(transactionalOperator::transactional);
}
```

`orders`, `outbox` và `transactionalOperator` là collaborators minh họa: cần cùng reactive transaction manager/connection factory phù hợp để transaction bao phủ cả hai DB operations. Reactive transaction context được truyền qua **Reactor Context**, không dựa thuần vào Java `ThreadLocal` như nhiều giao dịch imperative truyền thống.

Test atomicity:

```java
@Test
void givenOutboxWriteFailure_whenCreatingOrder_thenNoOrderIsCommitted() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeOutboxWriteFailsFor(externalId);

    StepVerifier.create(
            orderService.createOrder(
                new CreateOrder(externalId, "BOOK-1", 2)
            )
        )
        .expectErrorMatches(error ->
            error instanceof OutboxWriteFailedException)
        .verify(Duration.ofSeconds(10));

    StepVerifier.create(
            orders.findByExternalOrderId(externalId)
        )
        .verifyComplete();
}
```

`arrangeOutboxWriteFailsFor` là helper giả định phải gây **lỗi trong DB operation thuộc cùng transaction**, ví dụ constraint vi phạm có chủ đích ở outbox, chứ không phải một fake service bỏ qua persistence. Query kiểm tra phải chạy **sau khi** publisher lỗi/transaction đã hoàn tất rollback, với subscription độc lập. Đây là test tích hợp cần PostgreSQL thật và schema chuẩn.

### 15.3. Cancellation và reactive transaction

Khi subscriber cancel trong lúc reactive transaction còn hoạt động, Spring transaction infrastructure có thể kích hoạt rollback như một phần cancellation semantics, nhưng không nên đoán kết quả từ một boolean `doOnCancel`. Hãy kiểm tra:

1. Transaction đã bắt đầu/chưa, đã commit/chưa?
2. Cancellation xảy ra ở vị trí nào trong pipeline?
3. Resource/connection được trả về pool chưa?
4. Dữ liệu cuối trong PostgreSQL còn tồn tại không?
5. HTTP call/Kafka publish có tạo side effect không thể rollback không?

Đặc biệt, nếu pipeline đã commit trước khi downstream cancel, cancel không “đảo ngược” commit. Nếu một HTTP outbound request đã tới Inventory, dữ liệu provider cũng có thể tồn tại sau cancel. Điều này yêu cầu idempotency key và reconciliation cho workflow thật.

## 16. Quản lý resource theo complete, error và cancel

Các ứng dụng reactive có thể giữ database connection, file stream, subscription, HTTP response body hoặc một handle tới resource cần đóng. Một nguồn rò rỉ phổ biến là cleanup chỉ được thực hiện trong path thành công.

| Kết quả | Rủi ro nếu không cleanup | Cách quan sát |
| --- | --- | --- |
| Complete | Connection/file handle chưa đóng sau thành công | Active resources trở về baseline |
| Error | Lỗi bỏ qua `finally`/cleanup chain | Resource giải phóng dù exception khác nhau |
| Cancel | Client đóng stream, upstream còn giữ resource | `doFinally(CANCEL)`, pool metrics/cleanup signal |
| Timeout | Operator cancel upstream nhưng downstream thấy error | Quan sát cả upstream cancel và downstream error |

### 16.1. usingWhen cho cleanup async

Với resource có thao tác close bất đồng bộ, Reactor có `usingWhen`:

```java
Flux<OrderEvent> events = Flux.usingWhen(
    openEventStreamResource(),
    resource -> resource.readEvents(),
    resource -> resource.closeAsync(),
    (resource, error) -> resource.closeAsync(),
    resource -> resource.closeAsync()
);
```

Các phương thức `openEventStreamResource`, `readEvents`, `closeAsync` là API minh họa (giả định trả `Publisher` phù hợp). Ba cleanup functions lần lượt xử lý **complete, error và cancel** theo hợp đồng `usingWhen`. Thực tế có thể cần rollback trên error/cancel và commit khi complete, chứ không chỉ gọi cùng `closeAsync`.

Không triển khai thủ công resource management quanh `ConnectionFactory` nếu Spring R2DBC transaction manager đã sở hữu connection lifecycle; ví dụ trên giải thích operator dành cho tài nguyên async do application tự quản.

### 16.2. Kiểm tra cleanup bằng state thay vì chờ tùy ý

Giả sử adapter có một `AtomicInteger activeSubscriptions`/meter. Khi subscribe tăng, khi `doFinally` hoặc cleanup terminal hoàn tất giảm. Test các path success, error, cancel/timeout và xác minh số subscription trở về baseline.

Với cleanup chạy async sau terminal, không assert bằng `Thread.sleep` cố định. Dùng Awaitility hoặc completion `Publisher`/latch được giới hạn thời gian và do chính resource cung cấp. Không để một test bị treo nếu lỗi dọn tài nguyên xảy ra.

## 17. Reactor Context, thread hop và tracing

Reactive flow có thể chuyển execution giữa nhiều threads/schedulers. Thông tin như security principal, transaction, correlation ID hoặc trace context không được tự động coi là Java `ThreadLocal` từ đầu đến cuối.

```java
Mono<String> pipeline = Mono.deferContextual(context -> {
    String correlationId = context.get("correlationId");
    return Mono.just("handled:" + correlationId);
}).contextWrite(Context.of("correlationId", "it-123"));

StepVerifier.create(pipeline)
    .expectNext("handled:it-123")
    .verifyComplete();
```

Đây là ví dụ Reactor Context thuần. Trong Spring Security WebFlux, authentication context và tracing propagation có các API riêng; không tự kết luận `Context.of("correlationId", ...)` đã kiểm chứng bảo mật/trace end-to-end. Với integration test HTTP, gửi correlation header qua socket và kiểm tra log/response/side effect theo policy mới chứng minh propagation giữa boundaries.

**Không sử dụng `ThreadLocal` trong reactive pipeline làm cách duy nhất truyền transaction/correlation** khi có `publishOn`, `subscribeOn` và async callbacks. Ngược lại, cũng không mặc định mọi context được propagate qua Kafka broker: event headers/payload phải chứa metadata theo hợp đồng.

## 18. Kịch bản tích hợp: WebFlux → PostgreSQL → Kafka → Inventory

Ta trở lại luồng Order:

1. Client gửi `POST /orders` đến Spring WebFlux server thật.
2. Service dùng R2DBC ghi `orders` và `outbox_events` cùng một reactive transaction.
3. Publisher phát `order.created` vào Kafka.
4. Consumer xử lý event và gọi Inventory bằng WebClient.
5. Khi Inventory chấp nhận, service cập nhật trạng thái `CONFIRMED`.

```mermaid
flowchart LR
    CLIENT["WebTestClient qua HTTP thật"] --> API["WebFlux Order API"]
    API --> R2["Reactive OrderService"]
    R2 --> DB[("PostgreSQL R2DBC")]
    DB --> OUT["Outbox publisher"]
    OUT --> K[("Kafka Testcontainer")]
    K --> CON["Consumer"]
    CON --> WC["WebClient"]
    WC --> INV["Inventory WireMock"]
    CON --> DB
```

**Reactive không tự lan truyền qua mọi boundary.** WebFlux/WebClient có Reactor publisher và R2DBC là reactive database API. Nhưng một consumer Kafka viết bằng `@KafkaListener` của Spring Kafka có thể là imperative; Reactor Kafka là lựa chọn khác nếu dự án dùng. Test phải nắm rõ thread/transaction của từng thành phần, không giả định `Mono` bao trùm toàn bộ Kafka và remote HTTP transaction.

### 18.1. Thiết kế bộ test theo nhiều mức

| Mức | Setup | Test điều gì? | Điều chưa chứng minh |
| --- | --- | --- | --- |
| Reactor operator test | `StepVerifier`, publisher thuần | Signal complete/error/cancel/timeout | HTTP socket, DB/Kafka |
| `@WebFluxTest` | Controller + mock service | Mapping, validation, HTTP error shape | Server TCP, R2DBC |
| WebClient adapter IT | HTTP stub port thật + WebClient | HTTP status/body/timeout mapping | Order transaction |
| R2DBC persistence IT | PostgreSQL Testcontainers | Query, constraint, transaction | Kafka delivery |
| Reactive HTTP IT | `RANDOM_PORT`, R2DBC/PostgreSQL | HTTP → service → committed state | Consumer nếu bị tắt |
| Full-flow IT | HTTP + R2DBC + Kafka + Inventory stub | End-to-end trạng thái cuối, retry, idempotency | Tương tác production provider thật nếu chỉ dùng stub |

Sắp xếp các test theo ranh giới giúp failure diagnosis dễ hơn. Nếu WebFlux HTTP test fail do JSON validation, không cần chờ Kafka; nếu Kafka flow fail, đã có lower-level tests cho WebClient và PostgreSQL để khoanh vùng.

### 18.2. Chờ kết quả cuối khi HTTP trả 202

Giả sử API trả `202 Accepted` khi đã nhận đơn nhưng consumer còn đang giữ hàng. Test qua HTTP thật:

```java
@Test
void givenInventoryAccepts_whenPosting_thenEventuallyConfirmsOrder() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeInventoryReturnsReserved(externalId);

    CreateOrderResponse created = http.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new CreateOrderRequest(
            externalId, "BOOK-1", 2
        ))
        .exchange()
        .expectStatus().isAccepted()
        .expectBody(CreateOrderResponse.class)
        .returnResult()
        .getResponseBody();

    assertThat(created).isNotNull();

    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
            http.get()
                .uri("/orders/{id}", created.orderId())
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.status")
                .isEqualTo("CONFIRMED")
        );
}
```

`http` trong ví dụ là `WebTestClient` đã bind tới **server socket thật**; helper `arrangeInventoryReturnsReserved` và DTO là thành phần minh họa của dự án. Để là full-flow test, phải cấu hình PostgreSQL/Kafka Testcontainers, Inventory HTTP stub, publisher/consumer **thật**, migration và readiness. `Awaitility` chờ một kết quả nghiệp vụ có thể quan sát, không dùng `Thread.sleep` cố định.

**Hai mốc khác nhau:** HTTP 202 không tự chứng minh Kafka đã nhận hay xử lý event; và `getResponseBody()` trả Order ID không tự chứng minh DB đã commit nếu contract cho phép xử lý deferred. Khi cần atomicity, test đọc committed database state và đối chiếu outbox/event.

### 18.3. Retry/cancel với idempotency key

Nếu request tới Inventory timeout **sau khi server đã giữ hàng**, client retry có thể gửi lại cùng operation. Các ca kiểm tra cần:

- Cùng `externalOrderId`/`idempotencyKey` cho mọi attempt của **một operation**.
- Hai attempts không tạo hai reservation nghiệp vụ.
- Timeout có thể khiến upstream bị cancel nhưng external provider vẫn đã xử lý request.
- Khi Kafka redelivery, consumer không ghi đè trạng thái sai hoặc tạo side effect trùng.
- Error/cancellation ở client không tự rollback HTTP request đã đến provider hay event đã publish.

Không dùng `StepVerifier.thenCancel()` đơn lẻ để tuyên bố hệ thống distributed đã hủy một transaction xuyên Kafka và HTTP. Hợp đồng phân tán cần idempotency, outbox và trạng thái để đối soát.

## 19. Fixture và isolation của reactive test

Reactive tests dễ bị ảnh hưởng bởi các publisher còn sống sau khi JUnit method kết thúc. Dù database được reset, một retry pipeline hoặc SSE subscription cũ vẫn có thể tiếp tục gửi request.

| Tài nguyên | Fixture cần tạo | Trạng thái có thể tồn dư | Cô lập |
| --- | --- | --- | --- |
| R2DBC PostgreSQL | Order, outbox, unique key, schema | Committed rows, active transactions/connections | ID riêng, schema/database riêng hoặc cleanup theo ownership |
| Kafka | Topic, group, event payload | Message cũ, offset, retry/DLQ state | Topic/group/event ID theo scope và readiness |
| WireMock | Stub 200/503/delay, scenario state | Stub mapping, request journal, scenario phase | Per-test server hoặc reset có kiểm soát |
| WebClient | Connection pool, timeout config | In-flight request, pooled sockets | Client/context lifecycle phù hợp |
| SSE/event stream | Subscriptions, heartbeat, replay cursor | Subscriber đang sống, buffer, active resources | Cancel và quan sát termination |
| Scheduler/retry | Backoff, retry count, pending task | Tác vụ chạy sau teardown | Clock/scheduler test hoặc đợi quiescent |
| Reactive Context | Correlation ID, security context | Metadata không được propagate | Context/header rõ theo boundary |

### 19.1. Tạo dữ liệu theo test, không dùng global ORDER-001

```java
String externalId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String operationKey = "reserve:" + externalId;
```

Trong integration test dùng database/broker thật, mỗi test nên có business key riêng để query đúng kết quả của mình. Không `TRUNCATE` bảng chung trong `@AfterEach` nếu suite đang chạy song song, không reset WireMock global khi test khác đang dùng cùng server.

### 19.2. Cleanup sau khi stream thật sự kết thúc

Thứ tự an toàn thường là:

1. Tạo fixture và resource với ownership rõ.
2. Subscribe/chạy request, đợi signal hoặc kết quả cuối theo contract.
3. Nếu phải cancel, gửi `cancel` và quan sát upstream cleanup theo scope.
4. Đảm bảo không còn background worker/consumer đang cập nhật dữ liệu của test.
5. Xóa đúng hàng/key/topic/stub state thuộc test, hoặc hủy disposable database/container.

Việc một test `StepVerifier` hoàn thành không bảo đảm mọi tác vụ fire-and-forget do ứng dụng khởi chạy cũng hoàn tất. Tìm những đoạn `subscribe()` bị gọi bên trong service mà không trả publisher cho caller: chúng tách lifecycle khỏi request, gây khó kiểm soát rollback, cancellation và lỗi.

### 19.3. Đừng trông chờ @Transactional trên JUnit test method

Reactive transaction sử dụng Reactor Context và cần được subscription thực thi; Spring TestContext test-managed transaction có behavior riêng, không bao trùm HTTP request chạy qua socket hoặc consumer thread. Nếu một `@SpringBootTest(RANDOM_PORT)` POST đã commit order, rollback của test method không tự đảo ngược commit đó.

Hãy assert committed state bằng một truy vấn/subscription độc lập sau response/workflow, rồi dọn dữ liệu đã commit theo scope. Không đọc entity cache của một lần subscribe trước rồi gọi là bằng chứng kết quả cuối.

## 20. Ma trận kiểm thử complete, error, cancellation và timeout

| Mã | Kịch bản | Tool/fixture | PASS phải chứng minh |
| --- | --- | --- | --- |
| `REACT01` | `Mono.just(order)` | StepVerifier | Một value, sau đó complete |
| `REACT02` | `Mono.empty()` | StepVerifier | Không value, complete |
| `REACT03` | Flux nhiều sự kiện | StepVerifier | Đúng values/order nếu ordering là contract, complete |
| `REACT04` | Publisher phát lỗi | StepVerifier | `onError` đúng type, không `onComplete` |
| `REACT05` | Flux emit rồi lỗi | StepVerifier | Partial values rồi error |
| `REACT06` | Cancel stream vô hạn | Virtual time + StepVerifier | Hủy được subscription, upstream thấy cancel |
| `REACT07` | `take(n)` trên upstream vô hạn | StepVerifier + hook | Downstream complete; upstream dừng/cancel |
| `REACT08` | `Mono.never().timeout` | Virtual time | Downstream TimeoutException; upstream cancel |
| `REACT09` | Timeout dùng fallback | Virtual time + probe | Fallback được subscribe và complete theo policy |
| `REACT10` | Request chỉ n=2 | StepVerifier initial request | Không yêu cầu vượt phạm vi test; cancel |
| `WEB01` | WebFlux unknown ID | `@WebFluxTest` | Service empty → HTTP 404 |
| `WEB02` | JSON validation lỗi | `@WebFluxTest` | HTTP 400, error contract, service không gọi |
| `WEB03` | Server chạy port thật | `@SpringBootTest(RANDOM_PORT)` | WebTestClient bindToServer gọi qua TCP |
| `WEB04` | SSE nhận 2 events rồi cancel | HTTP server thật, WebTestClient | Client cancel, server eventually cleanup |
| `WEB05` | SSE lỗi sau dữ liệu đầu | HTTP SSE + fault | Stream chấm dứt theo contract, không tự đổi status đã commit |
| `HTTP01` | Inventory HTTP 503 | WireMock + WebClient | Domain error/response status được map đúng |
| `HTTP02` | Inventory trả JSON invalid | WireMock | Decode error, không xác nhận success |
| `HTTP03` | Inventory read timeout | Stub delay + client timeout | Lỗi đúng loại, không treo CI |
| `HTTP04` | Cancel in-flight HTTP call | Client + request journal | Subscription dừng, side effect được đối soát |
| `DB01` | Order/outbox thành công | R2DBC PostgreSQL | Cả hai được commit theo contract |
| `DB02` | Outbox save lỗi | R2DBC + TransactionalOperator | Không commit một nửa transaction |
| `DB03` | Cancel giữa transaction | Controlled publisher + PostgreSQL | Trạng thái committed và connection cleanup đúng |
| `FLOW01` | POST 202 rồi Inventory success | HTTP + DB + Kafka + stub | Order eventually CONFIRMED |
| `FLOW02` | Inventory 503 rồi retry thành công | HTTP + DB + Kafka + stub | Số attempts/hậu trạng thái đúng, không duplicate |
| `CI01` | Chạy suite lặp/đổi thứ tự | Testcontainers + fixture ID riêng | Không phụ thuộc state còn lại |

Mỗi dòng là **một ý tưởng test với setup phù hợp**, không phải yêu cầu mọi test phải khởi động cả hệ thống. Một test Reactor thuần có thể chạy nhanh và cô lập; một test distributed full-flow cần nhiều resource và thời gian hơn, nhưng lại chứng minh ranh giới khác.

## 21. Chẩn đoán test reactive thất bại theo tín hiệu

```mermaid
flowchart TD
    A["Reactive test lỗi hoặc treo"] --> B{"Có subscribe chưa?"}
    B -->|Chưa| C["Kiểm tra cold publisher, deferred execution"]
    B -->|Có| D{"Signal cuối là gì?"}
    D -->|onComplete| E["Kiểm tra số lượng/giá trị và side effect"]
    D -->|onError| F["Kiểm tra exception/cause và operator mapping"]
    D -->|cancel| G["Kiểm tra ai cancel, upstream cleanup"]
    D -->|Chưa terminal| H["Kiểm tra demand, scheduler, timeout, readiness"]
    E --> I["Xác minh DB/Kafka/HTTP contract"]
    F --> I
    G --> I
    H --> I
```

### Tình huống A: test treo ở verifyComplete

Nguyên nhân có thể:

- Test subscribe vào `Flux.never()` hoặc một SSE stream vô hạn.
- Flux chờ một signal không bao giờ đến vì database/Kafka/HTTP chưa ready.
- Publisher không có demand và không emit; `StepVerifier` cấu hình `initialRequest=0` nhưng quên `thenRequest`.
- Có blocking call trên Netty event loop gây deadlock hoặc starvation.

Hành động: xem pipeline có thực sự kết thúc không, demand/scheduler, và đặt `verify(Duration)` có giới hạn; với stream vô hạn, chỉ kiểm tra vài events rồi cancel. Không “chữa” bằng tăng timeout không giới hạn.

### Tình huống B: timeout khi CI chạy chậm nhưng local xanh

Phân biệt **test timeout** của `StepVerifier`, **Reactor operator timeout**, **HTTP response/read timeout**, **database connection timeout** và **workflow deadline**. Kiểm tra log/cause, nơi callback được kích hoạt và readiness. Không biến lỗi network bằng cách sửa operator timeout ở tầng business nếu nguyên nhân là Docker mapped port sai.

Nếu dùng virtual time, xác nhận publisher/operator được dựng trong supplier và không có I/O thật hoặc custom scheduler làm test phụ thuộc thời gian đồng hồ.

### Tình huống C: WebTestClient nhìn thấy 200 nhưng consumer chưa xử lý

HTTP 200/202 có thể chỉ là kết quả API đồng bộ. Với Kafka/Inventory, đợi trạng thái nghiệp vụ cuối từ DB/GET và xem publisher/consumer group assignment. Nếu response stream đã bắt đầu, status 200 không có nghĩa các event sau đó sẽ không lỗi.

### Tình huống D: client cancel nhưng server vẫn ghi order

Đây có thể là hành vi đúng nếu commit xảy ra trước cancel hoặc công việc đã tới provider. Phải đặt ranh giới transaction và idempotency vào phân tích; kiểm tra server-side cleanup/DB state. Đừng suy ra request chưa được xử lý vì client không thấy HTTP response.

### Tình huống E: gọi WebClient nhận WebClientRequestException thay vì 503

HTTP 503 yêu cầu server **trả HTTP status**. Nếu client không kết nối được, DNS/TLS fail hoặc socket bị reset, nó không có response 503. Kiểm tra WireMock container ready, URL effective, mapped port, proxy, TLS và fault injection có tạo đúng lỗi dự kiến không.

### Tình huống F: Flux complete rồi active subscriptions chưa về 0

`doFinally` hoặc cleanup async có thể được thực hiện ở thời điểm khác so với assertion downstream. Dùng observable completion/metrics và chờ có giới hạn. Nếu resource không trở về baseline, kiểm tra callback cleanup có handle cả complete/error/cancel và các task nội bộ `subscribe()` fire-and-forget.

### Tình huống G: transaction reactive báo rollback nhưng DB vẫn có row

Kiểm tra row có được commit từ **transaction khác** hay không, cách tạo `TransactionalOperator`, có `block()`/imperative JDBC xen trong pipeline hay không, và publisher có được compose vào transaction hay bị subscribe riêng. Nếu row được commit trước cancel, rollback sau đó không thu hồi được. Đừng dùng cùng một database có state từ test trước mà không có unique ID.

### Tình huống H: StepVerifier error match sai exception type

Lỗi có thể bị `onErrorMap`, `onErrorResume`, `retryWhen` hoặc Spring HTTP adapter biến đổi. Định nghĩa rõ boundary test: nếu test service, assert domain error; nếu test WebClient transport, kiểm tra status/cause và mapping; nếu test HTTP controller, assert HTTP status/error body. Không assert toàn bộ exception stack trace dễ thay đổi giữa versions.

## 22. Bài tập thực hành theo ba cấp độ

### 22.1. Cấp A — Reactive signals thuần

Tạo những publisher và viết `StepVerifier` cho mỗi trường hợp:

1. `Mono.just("READY")` phát đúng một phần tử rồi complete.
2. `Mono.empty()` complete mà không phát phần tử.
3. `Flux.concat(Flux.just("CREATED"), Flux.error(...))` phát một phần tử rồi error.
4. `Flux.interval(...)` phát ba phần tử rồi subscriber cancel; kiểm tra `doFinally(CANCEL)` ở vị trí upstream.
5. `Mono.never().timeout(5s)` dùng virtual time, không đợi năm giây thật.
6. `Mono.never().timeout(5s, Mono.just("FALLBACK"))` trả fallback rồi complete.

Giải thích **tín hiệu downstream và upstream khác nhau** khi timeout hoặc `take(n)` cancel upstream.

### 22.2. Cấp B — WebFlux HTTP thật và Inventory HTTP stub

Dùng `@SpringBootTest(RANDOM_PORT)` với WebFlux server đang chạy và `WebTestClient.bindToServer()`:

- GET order tồn tại: 200 + JSON đúng fields.
- GET ID không tồn tại: 404, sau `Mono.empty()` được controller map thành Not Found.
- POST request invalid: 400, không tạo row.
- Inventory HTTP stub trả 503: WebClient phát đúng domain error và retry đúng policy.
- Inventory delay lớn hơn timeout: lỗi timeout không khiến test treo và không tự confirm order.
- SSE `/orders/events`: nhận hai events, cancel, quan sát server-side cleanup có giới hạn.

Đừng chỉ assert `StepVerifier` với một publisher giả lập rồi gọi đó là test HTTP socket. Để kiểm tra transport, request phải đi tới server thật.

### 22.3. Cấp C — PostgreSQL R2DBC, Kafka và side effects

Khởi động PostgreSQL và Kafka bằng Testcontainers, Inventory bằng HTTP stub:

1. Dùng R2DBC URL động, chạy schema/migration thật.
2. POST tạo order qua WebFlux server, kiểm tra HTTP 202 và committed order/outbox.
3. Kafka publisher/consumer xử lý event; Inventory trả reserved.
4. Poll GET/DB để kiểm tra trạng thái cuối `CONFIRMED`.
5. Gây lỗi outbox insert: cả order/outbox không commit một nửa.
6. Gây lỗi Inventory timeout sau khi stub ghi nhận request: retry với cùng operation key; assert chỉ có một reservation nghiệp vụ nếu contract hỗ trợ.
7. Hủy một stream hoặc request in-flight, xác minh resource cleanup và phân biệt committed state trước/sau cancellation.
8. Chạy lặp/đổi thứ tự để tìm trạng thái tồn dư giữa các ca.

### 22.4. Câu hỏi tự kiểm tra

1. `Mono.empty()` khác `Mono.never()` về signal nào?
2. Vì sao `cancel()` không phải một `onError` hoặc `onComplete` downstream?
3. Khi `timeout(Duration)` hết hạn, upstream và downstream thường quan sát điều gì?
4. Vì sao tạo `Flux.interval(...)` trước `withVirtualTime` có thể làm test không chạy theo virtual clock?
5. Một `WebTestClient` được bind vào ApplicationContext có chứng minh HTTP TCP listener hoạt động không?
6. Làm sao kiểm chứng client hủy SSE và **server thực sự nhận việc hủy**?
7. `WebClientResponseException` và `WebClientRequestException` khác nhau ở boundary nào?
8. Vì sao `@Transactional` trên test thread không tự rollback HTTP request đã commit?
9. Tại sao `POST` timeout không chứng minh Inventory chưa giữ hàng?
10. Khi nào nên dùng `StepVerifier` thay vì Awaitility để chờ kết quả? Khi nào cần cả hai?
11. Vì sao `Flux.take(3)` có thể làm downstream complete và upstream cancel?
12. R2DBC URL dùng với PostgreSQL Testcontainer khác JDBC URL ở điểm nào?

## 23. Checklist trước khi merge kiểm thử reactive

- [ ] Test xác định rõ có bao nhiêu `onNext`, kết thúc `onComplete` hay `onError`, hay chủ động cancel.
- [ ] `Mono.empty` không bị nhầm với `Mono.never` hoặc domain Not Found.
- [ ] `StepVerifier` có deadline phù hợp và không chờ vô hạn.
- [ ] Kiểm thử `onError` không dùng `onErrorResume` quá rộng để nuốt lỗi hạ tầng.
- [ ] Khi dùng virtual time, publisher/operator được tạo trong supplier; không có I/O thật bị “giả” thời gian.
- [ ] Cancellation được kiểm tra ở upstream nếu mục tiêu bao gồm cleanup, không chỉ có `thenCancel`.
- [ ] Timeout operator được phân biệt với TCP connect/read timeout và workflow deadline.
- [ ] Backpressure test kiểm soát `request(n)` theo hợp đồng; không suy ra số I/O từ demand downstream một cách máy móc.
- [ ] `@WebFluxTest` chỉ tuyên bố scope WebFlux slice; test HTTP thật dùng server socket và client binding tương ứng.
- [ ] Spring Boot web application type là reactive khi test tuyên bố kiểm tra WebFlux runtime.
- [ ] SSE stream được đọc giới hạn/cancel, không collect vô hạn hoặc blockLast vô hạn.
- [ ] WebClient error mapping phân biệt HTTP 4xx/5xx với DNS/TCP/TLS faults.
- [ ] Retry có giới hạn, filter lỗi phù hợp và idempotency key ổn định.
- [ ] PostgreSQL R2DBC dùng URL/driver/transaction manager đúng; migration/schema được kiểm chứng.
- [ ] Test đọc trạng thái DB đã commit bằng một subscription/transaction độc lập sau workflow.
- [ ] Không trông cậy vào rollback của JUnit method để dọn commit từ HTTP server/Kafka worker.
- [ ] Cleanup bao phủ complete/error/cancel và không còn resource hoặc in-flight task sau teardown.
- [ ] Kafka topic/group, WireMock scenario, order ID, retry state được cô lập theo scope.
- [ ] CI dùng dynamic ports/Testcontainers và không kết nối nhầm production hoặc staging.
- [ ] Khi fail, logs có error type, signal location, correlation ID, HTTP status, event ID và resource state đã sanitize.
- [ ] Tên test phản ánh đúng boundary: publisher unit test, HTTP/WebClient IT hoặc full-flow integration IT.

## 24. Tổng kết

Trong Reactor và Spring WebFlux, **complete, error, cancellation và timeout không phải bốn biến thể của cùng một kết quả**. `onComplete` và `onError` là hai tín hiệu terminal downstream; `cancel` là yêu cầu từ subscriber đi ngược upstream; `timeout` là policy có thể hủy upstream và biến thành lỗi hoặc fallback ở downstream. `StepVerifier` cùng virtual time giúp xác minh chính xác các signal và scheduler thuần reactive, còn `WebTestClient`, `WebClient`, PostgreSQL R2DBC Testcontainers và HTTP stub cho phép kiểm tra những ranh giới mạng, transaction và dữ liệu thật. Khi các thành phần bất đồng bộ kéo dài qua nhiều subscription, một test đáng tin còn phải chứng minh **side effect cuối cùng, idempotency, resource cleanup và tính độc lập khi chạy lại trên CI**.
