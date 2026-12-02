# Kiểm thử lỗi, hủy và hoàn tất khi xử lý dữ liệu theo luồng

## 1. Một pipeline trả đúng dữ liệu chưa chắc đã đúng

Ứng dụng Java dùng reactive API để đọc MongoDB, Redis Streams, Neo4j hoặc chuyển dữ liệu Cassandra sang một luồng `Flux<T>`. Unit test chỉ kiểm tra ba bản ghi đầu có đúng thường bỏ qua những lỗi quan trọng hơn:

- Kho dữ liệu lỗi sau khi đã phát 20 bản ghi: hệ có **phát `onError`** hay âm thầm báo thành công?
- Client hủy HTTP request khi đang quét hàng nghìn bản ghi: subscription có được **cancel** và tài nguyên được đóng không?
- Nguồn hoàn tất bình thường: pipeline có **`onComplete` đúng một lần** và flush/checkpoint đúng thời điểm không?
- Query bị timeout sau khi lệnh ghi đã được gửi: ứng dụng có phân biệt **unknown commit outcome** với “chưa ghi” không?
- Retry có mở lại cursor từ đầu làm tăng số lần ghi hoặc lặp event không?
- Consumer chỉ xin 1 bản ghi: adapter có tuân thủ **backpressure/demand** hay tạo queue vô hạn?
- Reactive transaction bị hủy: có đóng session và rollback/abort theo đúng contract không, hay vẫn để side effect bên ngoài chạy?

Nếu không kiểm thử **terminal signals**, **cancel path**, **resource lifecycle** và **side effects**, pipeline có thể qua test “happy path” nhưng rò connection, nhân bản lệnh ghi và trả kết quả thiếu khi production lỗi.

Bài **“Kiểm thử lỗi, hủy và hoàn tất khi xử lý dữ liệu theo luồng”** thuộc chương **Bất đồng bộ và phản ứng** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Phạm vi module là Java truy cập các kho NoSQL kiểu document, key–value, wide-column và graph—MongoDB, Redis, Cassandra, Neo4j—đồng thời đánh giá consistency, transactions, mở rộng, truy vấn và xử lý lỗi. Bài này tập trung vào **chứng minh hành vi bằng kiểm thử** thay vì chỉ nối operator cho chạy được.

Mục tiêu học tập:

1. Đọc đúng chuỗi Reactive Streams: `onSubscribe`, `request(n)`, `onNext`, `onError`, `onComplete`, `cancel`.
2. Viết test xác nhận **success, error, timeout, cancellation, retry và cleanup** bằng Reactor `StepVerifier`.
3. Dùng **virtual time** để kiểm tra timeout/backoff không đợi thật.
4. Dùng `TestPublisher` và `PublisherProbe` để kiểm soát và quan sát nguồn/fallback.
5. Test **backpressure**, giới hạn bộ nhớ và concurrency khi truy vấn nhiều bản ghi.
6. Phân biệt hủy subscription với rollback database, error của read với kết quả commit chưa rõ của write.
7. Kiểm thử dòng dữ liệu thực qua MongoDB, Redis, Neo4j, Cassandra async adapter theo khả năng mỗi driver.
8. Thiết kế integration/fault-injection tests và checklist bảo đảm tính đúng đắn trước production.

## 2. Ngữ nghĩa Reactive Streams: tín hiệu nào là terminal?

Một `Publisher<T>` mô tả nguồn phát dữ liệu; `Subscriber<T>` nhận subscription và yêu cầu dữ liệu qua `request(n)`.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item1)
    P-->>S: onNext(item2)
    S->>P: request(1)
    P-->>S: onNext(item3)
    P-->>S: onComplete()
```

Các quy tắc cốt lõi:

- `onSubscribe` cung cấp một `Subscription` hợp lệ trước `onNext`.
- `request(n)` với `n > 0` là nhu cầu downstream; publisher tuân thủ demand không phát tùy tiện vượt nhu cầu của một subscriber.
- `onNext` phát giá trị; trong Reactor, giá trị `null` không được phát như một item hợp lệ.
- `onComplete` báo nguồn **hoàn tất thành công** và không phát thêm item.
- `onError(Throwable)` báo **terminal failure** và không được theo sau bằng `onNext`/`onComplete` cho cùng subscription.
- `Subscription.cancel()` là tín hiệu **đi từ subscriber lên upstream** để dừng nhận thêm, **không phải** một `onCancel` terminal event đối xứng với `onError`/`onComplete` ở subscriber.

### 2.1. Ba kết thúc có ý nghĩa khác nhau

| Tình huống | Subscriber nhìn thấy | Điều cần kiểm thử |
| --- | --- | --- |
| Hoàn tất bình thường | `onComplete` | Dữ liệu đã phát đủ, cleanup success |
| Lỗi | `onError` | Không báo complete, error classification, cleanup error |
| Hủy | `cancel()` từ downstream | Upstream nhận hủy/cleanup cancel; không giả định có completion |

Với Reactor, `doFinally(SignalType)` có thể quan sát `ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL` khi chuỗi xử lý đi qua operator đó. Tuy nhiên cancellation là **best effort** đối với công việc bất đồng bộ đã gửi sang database hoặc network.

### 2.2. Không lấy `onComplete` làm bằng chứng database đã commit mọi write

Trong một read-only Flux, `onComplete` thường có nghĩa nguồn dữ liệu theo contract đã kết thúc thành công. Trong một workflow ghi nhiều item, complete chỉ bảo đảm các publishers đã hoàn thành theo contract; nếu dùng `onErrorContinue`, nuốt lỗi hoặc external side effect, vẫn có thể mất records/partial outcome.

Muốn bảo đảm một batch có transaction: phải có boundary transaction thực tế, commit acknowledgment, check counters/response và idempotency/reconciliation.

### 2.3. Dòng vô hạn có thể không có `onComplete`

Redis Streams, change streams và một số subscriptions phục vụ liên tục. Một `Flux` như vậy có thể không complete trong hoạt động bình thường. Với stream dài hạn, **cancel, timeout, stop/shutdown, checkpoint và cleanup** mới là những kết thúc vận hành cần kiểm tra.

Không viết integration test `verifyComplete()` cho một nguồn intentionally never-ending rồi chờ vô hạn.

## 3. Reactor Mono, Flux và subscription lifecycle

- `Mono<T>` phát tối đa một item rồi complete, hoặc empty complete, hoặc error.
- `Flux<T>` phát 0..N items, có thể complete, error hoặc chạy lâu.
- Phần lớn publishers từ ReactiveMongoTemplate, ReactiveRedisTemplate và Reactor operators là **cold**: công việc bắt đầu khi có subscriber (có ngoại lệ hot/shared publisher).
- Mỗi lần **subscribe** vào cold publisher có thể tái thực hiện I/O/database command.
- `block()`, `blockFirst()` và `blockLast()` thường tạo subscription và block thread; sử dụng sai có thể làm nghẽn event loop hoặc chạy I/O lại.

Ví dụ:

```java
Mono<Long> count = reactiveMongoTemplate
    .count(query, ProductDocument.class);

// Chưa có subscriber: thông thường chưa gửi query.
count.subscribe(System.out::println);

// Subscribing lần nữa có thể gửi query lần nữa.
count.subscribe(System.out::println);
```

### 3.1. Cold không có nghĩa an toàn replay write

```java
Mono<UpdateResult> update = reactiveMongoTemplate.updateFirst(
    query, updateDefinition, ProductDocument.class
);

update.subscribe();
update.subscribe();
```

Hai subscriptions có thể thực hiện **hai lần update**. Nếu mutation là `$inc` hoặc lưu dấu thời gian mới, effect có thể lặp. Không thiết kế write API dựa vào giả định “Mono chỉ có tối đa một item nên chỉ update một lần trên toàn hệ”.

### 3.2. Subscription context và thread khác nhau

Một subscription có thể chạy trên thread hiện tại, event-loop hoặc scheduler. `publishOn` và `subscribeOn` thay vị trí thực thi theo quy tắc Reactor, **không tự** biến một JDBC/driver blocking call thành không chặn.

Không thực hiện `Thread.sleep`, filesystem blocking hoặc `client.syncOperation()` trực tiếp trên Netty event-loop. Nếu buộc bridge với blocking API, phải cô lập bằng `Schedulers.boundedElastic()`, đặt concurrency cap và hiểu rằng đó vẫn là blocking work.

## 4. Phần nào thực sự cần kiểm thử trong một pipeline NoSQL?

Một pipeline ví dụ:

```java
Flux<ProductView> stream =
    repository.findAllByTenantId(tenantId)
        .map(this::toView)
        .timeout(Duration.ofSeconds(5))
        .doFinally(this::recordTermination);
```

Không chỉ kiểm:

```text
Expected: ProductView[1], ProductView[2]
```

mà phải kiểm cả những hành vi:

| Khía cạnh | Điều cần chứng minh |
| --- | --- |
| Dữ liệu | Mapping, thứ tự, tenant filter đúng |
| Empty | Không có row thì complete, khác error |
| Error | Đúng exception/loại lỗi, không nuốt |
| Completion | Đủ items, không duplicate terminal |
| Cancellation | Upstream nhận cancel, resources cleanup |
| Backpressure | Demand giới hạn, không request vô hạn ngoài ý định |
| Timeout | Hết deadline thì error/cancel upstream theo contract |
| Retry | Chỉ retry lỗi thích hợp, attempts bounded, no double effect |
| Side effects | Idempotent khi publisher được resubscribe |
| Context | Trace/tenant/auth không rơi khi đổi scheduler |
| Transaction | Commit/rollback/close đúng boundary |
| Cursor/stream | Không ack/checkpoint trước downstream durable success |
| Observability | Nhận biết COMPLETE/ERROR/CANCEL, không coi cancel=error |

### 4.1. Đơn vị test theo mục đích

Một unit test trên `Flux.just` có thể chứng minh operator chain, nhưng không chứng minh MongoDB cursor bị kill trên server khi cancel. Một integration test trên MongoDB thật có thể chứng minh kết nối/cursor behavior, nhưng không đủ để chứng minh HTTP cancel lan truyền qua proxy.

Cần kết hợp:

1. **Unit test operators** bằng Reactor Test.
2. **Adapter/contract tests** với fake publisher có probe.
3. **Integration tests** với kho dữ liệu thực và network/connection fault.
4. **End-to-end tests** kiểm tra HTTP disconnect, message redelivery và side effect.

## 5. `StepVerifier`: mô tả chuỗi tín hiệu mong đợi

Để test Reactor, dùng dependency `io.projectreactor:reactor-test` với scope test, trong Spring Boot thường do BOM quản lý phiên bản.

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FluxContractTest {

    @Test
    void completesAfterThreeValues() {
        Flux<String> ids = Flux.just("P-101", "P-102", "P-103");

        StepVerifier.create(ids)
            .expectNext("P-101", "P-102", "P-103")
            .verifyComplete();
    }

    @Test
    void emptyMonoCompletesWithoutValue() {
        StepVerifier.create(
                reactor.core.publisher.Mono.<String>empty()
            )
            .verifyComplete();
    }

    @Test
    void errorIsNotSuccessfulCompletion() {
        Flux<String> failed = Flux.concat(
            Flux.just("P-101"),
            Flux.error(new IllegalStateException("fetch failed"))
        );

        StepVerifier.create(failed)
            .expectNext("P-101")
            .expectErrorMatches(error ->
                error instanceof IllegalStateException &&
                error.getMessage().equals("fetch failed")
            )
            .verify();
    }
}
```

Test trên kiểm tra ngữ nghĩa chính xác:

- Không có chuyện `onComplete` sau `onError`.
- Một stream có thể phát dữ liệu hợp lệ **trước khi** phát lỗi.
- `Mono.empty()` hoàn tất bình thường, không phải exception.

### 5.1. Khi nào dùng `assertNext` và `expectNextMatches`?

```java
StepVerifier.create(productService.findProducts("tenant-A"))
    .assertNext(product -> {
        assertEquals("tenant-A", product.tenantId());
        assertTrue(product.priceMinor() >= 0);
    })
    .expectNextMatches(product ->
        product.productId().startsWith("P-")
    )
    .verifyComplete();
```

`ProductView` ở đây là DTO do application định nghĩa. Chọn `assertNext` để viết assertions nhiều trường, `expectNextMatches` khi predicate gọn.

### 5.2. Phải có một terminal expectation

```java
StepVerifier.create(source)
    .expectNextCount(5)
    .verifyComplete();
```

Khẳng định cụ thể rằng có đúng 5 items rồi complete. Nếu nguồn có item thứ sáu, test phải thất bại; nếu nguồn treo không complete, test sẽ chờ theo cấu hình timeout.

Không chỉ gọi `expectNextCount(5).verify()` mà thiếu terminal/cancel expectation: kịch bản không hoàn chỉnh, có thể không phản ánh ý định.

### 5.3. Luôn có verify timeout cho nguồn không tin cậy

```java
StepVerifier.create(source)
    .expectNextCount(3)
    .expectComplete()
    .verify(Duration.ofSeconds(3));
```

Thời hạn kiểm thử cần đủ cho môi trường CI, nhưng không để test kẹt vô hạn nếu driver/server không hoàn tất. Với các bài test sử dụng virtual time, không phụ thuộc vào wall-clock chờ dài.

## 6. Thử nghiệm hủy bằng `thenCancel()`

Một luồng vô hạn:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void subscriberCanCancelInfiniteSource() {
    Flux<Long> events = Flux.interval(Duration.ofMillis(10));

    StepVerifier.create(events)
        .expectNext(0L, 1L, 2L)
        .thenCancel()
        .verify(Duration.ofSeconds(3));
}
```

`thenCancel()` làm subscriber hủy subscription sau khi nhận các items mong đợi. Không mong đợi `verifyComplete()` vì `Flux.interval` không tự complete.

### 6.1. Kiểm tra upstream đã thực sự nhận cancel

```java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;

@Test
void cancellationIsPropagatedUpstream() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Flux<Long> source = Flux.<Long>never()
        .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(source)
        .thenCancel()
        .verify();

    assertTrue(cancelled.get());
}
```

`Flux.never()` không phát item hoặc terminal signal; do đó `thenCancel` là cách chủ động kết thúc test.

### 6.2. Cancel không đồng nghĩa undo I/O đã gửi

Khi HTTP client disconnect, Reactor có thể cancel reactive Mongo query, giải phóng cursor hay ngừng nhận records theo khả năng driver. Nhưng với một write request đã được server nhận, **cancel không là bằng chứng rollback**.

```text
T0: Java subscribe vào write publisher
T1: Driver gửi lệnh ghi tới database
T2: Client cancel HTTP request
T3: Server commit thao tác ghi
T4: Java không còn subscriber nhận ACK
```

Ứng dụng phải dùng operationId/idempotency/đối soát nếu đây là mutation không thể phát lại mù.

## 7. Quan sát `doOnCancel`, `doOnComplete` và `doFinally`

`doOnCancel` quan sát hủy; `doOnComplete` quan sát hoàn tất thành công của `Flux`; `doOnError` quan sát lỗi; `doFinally` chạy tại kết thúc subscription với SignalType.

```java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

@Test
void distinguishesThreeTerminationPaths() {
    AtomicReference<SignalType> completed = new AtomicReference<>();
    AtomicReference<SignalType> failed = new AtomicReference<>();
    AtomicReference<SignalType> cancelled = new AtomicReference<>();

    StepVerifier.create(
        Flux.just(1, 2)
            .doFinally(completed::set)
    )
        .expectNext(1, 2)
        .verifyComplete();

    StepVerifier.create(
        Flux.<Integer>error(new IllegalArgumentException("bad"))
            .doFinally(failed::set)
    )
        .expectError(IllegalArgumentException.class)
        .verify();

    StepVerifier.create(
        Flux.<Integer>never()
            .doFinally(cancelled::set)
    )
        .thenCancel()
        .verify();

    assertEquals(SignalType.ON_COMPLETE, completed.get());
    assertEquals(SignalType.ON_ERROR, failed.get());
    assertEquals(SignalType.CANCEL, cancelled.get());
}
```

Trong trường hợp callback `doFinally` ở vị trí downstream, hành vi callback có thể thực thi sau signal terminal được chuyển xuống `StepVerifier`; để tránh **race trong assertion ngoài test**, có thể kiểm tra bằng cơ chế đồng bộ hoặc chủ động dùng `then(...)`, `PublisherProbe`, polling bounded khi cần. Code trên minh họa ba outcome, và `doFinally` được kỳ vọng được gọi trong chu trình terminal/cancel. Test production nên không dựa vào scheduling không được kiểm soát.

### 7.1. `doOnTerminate` không thay `doFinally`

`doOnTerminate` quan sát termination do complete/error, không có semantics đầy đủ cho cancel. Nếu metrics chỉ đo `doOnTerminate`, các HTTP disconnect có thể không được ghi nhận.

`doFinally` nhận `SignalType.CANCEL` và phù hợp để ghi counters duration/cleanup theo outcome.

### 7.2. Sự khác biệt giữa error và cancel ở API

Một HTTP client đóng kết nối có thể làm server cancel subscription, không nhất thiết phát exception tới code business theo kiểu `onError`. Nếu application log mọi cancel thành “database failed”, cảnh báo sẽ nhiễu. Cần phân biệt do user disconnect, deadline, shutdown hay nguồn upstream error theo context.

### 7.3. `doOnError` không phải error recovery

```java
source.doOnError(error -> metrics.incrementFailure());
```

Đây là **side effect quan sát**, không tiêu thụ exception. Error vẫn chảy downstream. Để phục hồi dùng `onErrorResume` hoặc operator recovery phù hợp và ghi rõ semantics.

## 8. Thử nghiệm `request(n)` và backpressure

Trong Reactive Streams, subscriber có quyền quyết định nhu cầu tiêu thụ. `StepVerifier.create(publisher, 0)` khởi đầu **không yêu cầu item**.

```java
@Test
void emitsOnlyWhenRequested() {
    Flux<Integer> source = Flux.range(1, 5);

    StepVerifier.create(source, 0)
        .expectSubscription()
        .thenRequest(1)
        .expectNext(1)
        .thenRequest(2)
        .expectNext(2, 3)
        .thenRequest(2)
        .expectNext(4, 5)
        .verifyComplete();
}
```

Test này kiểm tra logic demand ở ranh giới publisher, không chứng minh một driver ngoài đời luôn giữ tối đa đúng N rows trong network buffers. Drivers có thể có **fetch/batch/prefetch** riêng dù downstream mới request 1 item.

### 8.1. Backpressure không tự giới hạn mọi buffer

`flatMap` có concurrency và prefetch; `publishOn` có queue; driver có server-side cursor/buffer/round trips. Một producer hot không tuân thủ demand có thể làm data drop/buffer/overflow theo adapter/operator policy.

Test cần đo:

- Requested demand.
- Số source requests đang in-flight.
- Queue depth/buffer count.
- Bộ nhớ tăng theo tải.
- Tổng kết quả được xử lý khi downstream chậm.
- Hành vi khi cancellation/timeout xảy ra giữa batch.

### 8.2. `limitRate` và `concatMap` không thay storage correctness

`limitRate(32)` điều chỉnh demand upstream ở Reactor; `concatMap` tuần tự hóa các inner publishers theo emission. Cả hai có ích để kiểm soát tải, **không tự** đảm bảo transaction hoặc idempotency khi ghi dữ liệu.

### 8.3. `flatMap` có thể làm thay thứ tự

```java
Flux<String> processed =
    source.flatMap(id -> asyncRead(id), 8);
```

Đây là concurrency cap=8, nhưng kết quả có thể về khác input order. Nếu nghiệp vụ cần giữ thứ tự theo partition/source revision, dùng `concatMap` hoặc `flatMapSequential` phù hợp, và vẫn kiểm chứng **ordering across retries/processes**. Một logical stream có thể bị partition ở broker; Reactor ordering trong một JVM không tạo global ordering liên vùng.

## 9. Kiểm thử lỗi giữa luồng: partial values + terminal error

Một stream có thể phát 2 items rồi lỗi ở item thứ ba:

```java
import java.io.IOException;

@Test
void errorAfterPartialReadsIsVisible() {
    Flux<String> source = Flux.concat(
        Flux.just("A", "B"),
        Flux.error(new IOException("network broken"))
    );

    StepVerifier.create(source)
        .expectNext("A", "B")
        .expectErrorMatches(error ->
            error instanceof IOException &&
            error.getMessage().contains("network")
        )
        .verify();
}
```

Điểm cần hiểu: Subscriber đã nhận `A`, `B` **không thể thu hồi** hai giá trị đó chỉ vì sau đó phát `onError`. Nếu downstream đã ghi A/B sang Redis hoặc gửi email, lỗi cuối stream không tự rollback những side effects trước.

### 9.1. Một luồng đọc dùng cho export cần trạng thái INCOMPLETE

Nếu một job xuất 1 triệu records và lỗi sau record 900.000, không báo `COMPLETED` vì đã nhận 900.000 values. Trả outcome `PARTIAL/FAILED` và giữ checkpoint để retry/resume theo semantics cursor/CDC của source.

### 9.2. Không tự `onErrorResume(Mono.empty())` cho mọi lỗi

```java
// Anti-pattern: lỗi mạng giả thành “không có kết quả”.
Mono<Product> product = repository.findById(id)
    .onErrorResume(error -> Mono.empty());
```

Ở đây cả timeout, denied access, codec failure đều biến thành `Mono.empty()`. API có thể trả 404 dù database không khả dụng. Chỉ fallback khi **policy cho phép một loại lỗi cụ thể**, và không biến unknown write commit thành “chưa ghi”.

## 10. `onErrorResume`, `onErrorMap`, `onErrorReturn`: chọn recovery có chủ ý

| Operator | Tác dụng | Rủi ro khi dùng sai |
| --- | --- | --- |
| `onErrorMap` | Đổi loại exception | Mất nguyên nhân gốc nếu không giữ cause |
| `onErrorResume` | Thay lỗi bằng publisher khác | Có thể che mất dữ liệu thiếu/error nghiêm trọng |
| `onErrorReturn` | Trả một giá trị fallback và complete | Biến failure thành kết quả “hợp lệ” giả |
| `doOnError` | Quan sát, metrics/log | Không phục hồi |
| `retryWhen` | Resubscribe theo policy | Lặp I/O/write, có thể khuếch đại lỗi |
| `onErrorComplete` | Đổi lỗi thành complete | Nguy hiểm cho export/audit |
| `onErrorContinue` | Bỏ qua một số operator errors theo semantics cụ thể | Khó kiểm soát downstream; dễ mất record |

### 10.1. Ánh xạ lỗi adapter theo nhóm

Ví dụ:

```java
public sealed interface DataAccessFailure
        permits ReadUnavailable, InvalidRequest, UncertainWrite {}

public record ReadUnavailable(Throwable cause)
        implements DataAccessFailure {}

public record InvalidRequest(String reason)
        implements DataAccessFailure {}

public record UncertainWrite(String operationId, Throwable cause)
        implements DataAccessFailure {}
```

Một sealed interface kiểu domain failure có thể được dùng trong `Result<T, Failure>`, nhưng **không trực tiếp** là Throwable để ném vào `onError`. Nếu cần Reactor error signal, dùng exception class extends RuntimeException và giữ cause/idempotency metadata.

### 10.2. Test mapping theo exception class, không match log message

```java
@Test
void validationErrorIsNotRetriedOrHidden() {
    Mono<String> source = Mono.error(
        new IllegalArgumentException("invalid identifier")
    );

    StepVerifier.create(
        source.onErrorMap(
            IllegalArgumentException.class,
            error -> new DomainValidationException(
                "INVALID_ID", error
            )
        )
    )
        .expectErrorMatches(error ->
            error instanceof DomainValidationException &&
            error.getCause() instanceof IllegalArgumentException
        )
        .verify();
}
```

`DomainValidationException` là exception do project định nghĩa. Error mapping cần giữ cause và error code ổn định; không phụ thuộc thông điệp có thể thay theo driver/locale.

## 11. Kiểm thử hủy: side effects sau cancel không được mặc định biến mất

Một subscription bị cancel sau khi nhận 2 records:

```mermaid
sequenceDiagram
    participant HTTP as HTTP client
    participant API as Reactive API
    participant DB as NoSQL Driver
    HTTP->>API: GET /events/stream
    API->>DB: Subscribe/read cursor
    DB-->>API: event1, event2
    API-->>HTTP: event1, event2
    HTTP--xAPI: Disconnect
    API->>DB: Cancel subscription
    Note over DB: Driver cố gắng dừng fetch/đóng cursor
    Note over API: Không có onComplete thông thường
```

Với luồng **chỉ đọc**, cancel thường nhằm giải phóng cursor/connection/resources. Với luồng **ghi**, cancel chỉ là yêu cầu dừng tiếp tục; những writes đã được gửi hoặc committed cần cơ chế xác minh riêng.

### 11.1. `take(n)` có thể dẫn đến cancel upstream nhưng downstream complete

```java
Flux<Integer> firstTwo = Flux.range(1, 100).take(2);

StepVerifier.create(firstTwo)
    .expectNext(1, 2)
    .verifyComplete();
```

Downstream nhận `onComplete` sau 2 items, nhưng `take(2)` có thể **cancel upstream** để ngừng nguồn dài hơn. Vì vậy metrics ở tầng source và tầng API có thể khác outcome:

- Inner source: cancel.
- Outer publisher sau `take`: complete.

Điều này không mâu thuẫn; cần test `doFinally` ở đúng vị trí pipeline.

### 11.2. Ngừng fetch khác đã giải phóng mọi tài nguyên

Một driver có thể buffer/fetch trước, cleanup bất đồng bộ hoặc giữ connection pool chung. Cancel không có nghĩa socket/connection phải lập tức đóng; **connection pool vẫn sống** là đúng. Test nên assert resource lease được release và active cursor không rò, không assert số TCP sockets về 0.

## 12. `StepVerifier.withVirtualTime`: kiểm tra timeout và backoff không chờ thật

Một pipeline chờ 30 giây mới phát item sẽ khiến test chạy chậm và dễ bị flake nếu dùng thời gian thật:

```java
Mono<Long> delayed = Mono.delay(Duration.ofSeconds(30));
```

Reactor Test hỗ trợ **virtual time**: thay scheduler thời gian bằng clock điều khiển trong test.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void virtualTimeAdvancesWithoutWaitingThirtySeconds() {
    StepVerifier.withVirtualTime(
            () -> Mono.delay(Duration.ofSeconds(30))
        )
        .expectSubscription()
        .expectNoEvent(Duration.ofSeconds(29))
        .thenAwait(Duration.ofSeconds(1))
        .expectNext(0L)
        .verifyComplete();
}
```

### 12.1. Vì sao publisher phải tạo trong lambda?

`withVirtualTime` thiết lập virtual scheduler **trước khi** gọi supplier. Nếu publisher/time-based operator đã được tạo hoặc đã capture một scheduler thật bên ngoài lambda, clock ảo không nhất thiết điều khiển được nó.

```java
// DỄ SAI nếu delay/scheduler được capture trước khi bật virtual time:
Mono<Long> source = Mono.delay(Duration.ofSeconds(30));
StepVerifier.withVirtualTime(() -> source);

// NÊN: tạo time-based publisher lazily trong supplier:
StepVerifier.withVirtualTime(
    () -> Mono.delay(Duration.ofSeconds(30))
);
```

### 12.2. Virtual time không tua nhanh database thật

Nó có thể điều khiển `delay`, `timeout`, `retryWhen(Retry.backoff(...))` và các scheduling operators dùng Reactor Scheduler phù hợp. Nó **không tua nhanh** MongoDB server, Redis network socket hoặc external embedding API đã chạy trên đồng hồ thật.

Nếu muốn test database timeout deterministically, tạo fake publisher có điều khiển hoặc fault injection ở adapter; integration test thực thì sử dụng timeout thực với deadline và resource cleanup riêng.

### 12.3. Test phải tránh deadlock do chưa tiến virtual clock

```java
StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
```

Nếu test `expectNext` trước `thenAwait` khi dữ liệu chỉ có thể xuất hiện sau 3 giây ảo, verifier có thể chờ mà clock không tiến. Lỗi sắp xếp expectation, không phải lỗi Reactor.

## 13. Test timeout: nó là lỗi hay sự hủy ngầm?

Operator `timeout` có thể phát `TimeoutException` khi nguồn không phát tín hiệu đúng thời hạn và **hủy subscription upstream** khi chuyển sang timeout/fallback.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void timeoutCancelsUnresponsiveSource() {
    AtomicBoolean cancelled = new AtomicBoolean();

    StepVerifier.withVirtualTime(() -> {
        Mono<String> never = Mono.<String>never()
            .doOnCancel(() -> cancelled.set(true));

        return never.timeout(Duration.ofSeconds(10));
    })
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(10))
        .expectError(TimeoutException.class)
        .verify();

    assertTrue(cancelled.get());
}
```

**Quan sát hai phía**:

- Downstream: `onError(TimeoutException)`.
- Upstream: nhận `cancel` vì timeout operator từ bỏ nguồn cũ.

Không kết luận rằng database đã rollback chỉ vì upstream subscription bị cancel.

### 13.1. `timeout` reset theo tín hiệu hay deadline tổng?

Trên `Flux`, timeout dạng Duration có thể đo khoảng chờ giữa các tín hiệu, không tự là **deadline chung cho mọi page/job**. Một stream phát item mỗi 9 giây có thể không timeout với ngưỡng 10 giây mà vẫn chạy vô hạn.

Nếu nghiệp vụ yêu cầu tổng deadline 30 giây cho export, phải xây timeout/deadline ở ranh giới tương ứng, có thể dùng elapsed time, absolute deadline, cancellation token, hoặc supervisor logic. Không nhầm **idle timeout** với **end-to-end deadline**.

### 13.2. HTTP timeout không phải storage command timeout

Có thể:

```text
Client HTTP timeout = 5s
Reactor service timeout = 4s
Driver socket timeout = 10s
Server operation timeout = 30s
```

Nếu app hủy ở giây 4 nhưng server vẫn commit write ở giây 7, outcome phía client chưa rõ. Phải có idempotency/reconciliation khi retry command, không coi timeout là bằng chứng lệnh chưa thực thi.

## 14. Test retry: đếm subscription, không chỉ số item thành công

`retryWhen` resubscribe vào upstream khi error phù hợp. Vì vậy source cold có thể chạy lại toàn bộ I/O.

```java
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;
import reactor.test.StepVerifier;

@Test
void retriesTwiceThenSucceedsUsingVirtualTime() {
    AtomicInteger subscriptions = new AtomicInteger();

    StepVerifier.withVirtualTime(() -> {
        Mono<String> flaky = Mono.defer(() -> {
            int attempt = subscriptions.incrementAndGet();
            if (attempt < 3) {
                return Mono.error(
                    new IOException("temporary failure")
                );
            }
            return Mono.just("ready");
        });

        return flaky.retryWhen(
            Retry.fixedDelay(2, Duration.ofSeconds(5))
                .filter(IOException.class::isInstance)
        );
    })
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(10))
        .expectNext("ready")
        .verifyComplete();

    assertEquals(3, subscriptions.get());
}
```

Hai lần **retry** sau lần thử ban đầu nghĩa là tối đa ba subscriptions nếu retry policy được thực hiện đủ. Đừng ghi “max retries=3” rồi hiểu nhầm rằng có đúng ba attempts tổng cộng.

### 14.1. Test lỗi không retry được

```java
@Test
void validationFailureIsNotRetried() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        attempts.incrementAndGet();
        return Mono.error(
            new IllegalArgumentException("bad id")
        );
    });

    StepVerifier.create(
        source.retryWhen(
            Retry.max(5).filter(
                java.io.IOException.class::isInstance
            )
        )
    )
        .expectError(IllegalArgumentException.class)
        .verify();

    assertEquals(1, attempts.get());
}
```

Không retry validation, permission, schema mapping, duplicate-key condition conflict như thể là lỗi mạng.

### 14.2. Test exhaustion riêng

Một source luôn lỗi với `Retry.max(2)` có thể phát exception “retries exhausted” được wrapper theo Reactor version. Nếu cần trả đúng original cause, dùng `onRetryExhaustedThrow` hoặc kiểm tra root cause; không viết test gắn cứng message có thể thay giữa các phiên bản.

### 14.3. Retry lỗi đọc khác retry lệnh ghi

Một `findById` idempotent theo query có thể retry trên transient connection error nếu consistency/deadline cho phép. Một `INCR Redis`, `$inc MongoDB`, Cassandra counter update hoặc Neo4j `CREATE` có business side effects, không được retry mù khi ACK có thể mất.

**Test retry phải xác minh trạng thái storage cuối cùng và operation ID**, không chỉ một Mono cuối cùng phát đúng giá trị.

## 15. Lỗi đến sau khi đã phát dữ liệu: retry có thể phát lại phần đã đọc

Một luồng:

```java
Flux<String> source = Flux.concat(
    Flux.just("A", "B"),
    Flux.error(new IOException("connection lost"))
);
```

Nếu dùng `source.retry(1)`, một subscriber có thể thấy:

```text
A, B, A, B, onError
```

Bởi vì retry subscribe lại **từ đầu**, không tự biết downstream đã xử lý A/B. Cơ chế này quan trọng khi đọc nhiều bản ghi hoặc source cursor được cấp lại.

### 15.1. Ví dụ test duplicate emissions

```java
@Test
void retryingPartialFluxReplaysItsPrefix() {
    Flux<String> source = Flux.concat(
        Flux.just("A", "B"),
        Flux.error(new IOException("broken"))
    );

    StepVerifier.create(source.retry(1))
        .expectNext("A", "B", "A", "B")
        .expectError(IOException.class)
        .verify();
}
```

### 15.2. Không dùng `distinct()` như giải pháp tổng quát

`distinct()` có thể giữ tập keys đã thấy trong memory cho cả stream; với hàng triệu records làm tăng bộ nhớ không giới hạn. Nó cũng không giải quyết side effect đã được commit ở external sink trước khi replay.

Muốn resume export:

- Lưu **cursor/checkpoint** đúng semantics source.
- Consumer idempotent theo business key+revision.
- Persist checkpoint **sau** durable sink acknowledgment.
- Đối soát khi source không có snapshot stable.
- Cấu hình max in-flight/backpressure.

### 15.3. Luồng nhiều item khác một transaction duy nhất

Một Flux gồm 1 triệu writes không có transaction chỉ vì được nối bằng `concatMap`. Nếu item thứ 900.001 lỗi, 900.000 writes đã hoàn tất trước đó không tự rollback.

## 16. `TestPublisher`: điều khiển thời điểm phát dữ liệu, lỗi và hoàn tất

`TestPublisher<T>` (thuộc `reactor-test`) giúp tạo nguồn test có thể phát `next`, `error` và `complete` theo ý muốn.

```java
import reactor.test.publisher.TestPublisher;
import reactor.test.StepVerifier;
import reactor.core.publisher.Flux;

@Test
void handlesLateErrorAfterTwoItems() {
    TestPublisher<String> publisher = TestPublisher.create();
    Flux<String> source = publisher.flux();

    StepVerifier.create(source)
        .then(() -> publisher.next("E-1"))
        .expectNext("E-1")
        .then(() -> publisher.next("E-2"))
        .expectNext("E-2")
        .then(() -> publisher.error(
            new IllegalStateException("driver failed")
        ))
        .expectError(IllegalStateException.class)
        .verify();
}
```

Đây là test deterministic về **signal sequence**. Nó không yêu cầu thực sự khởi động Redis hoặc MongoDB; backend fault-injection test vẫn cần riêng.

### 16.1. Test completion cũng phải có

```java
@Test
void handlesNormalCompletion() {
    TestPublisher<String> publisher = TestPublisher.create();

    StepVerifier.create(publisher.flux())
        .then(() -> publisher.next("A", "B"))
        .expectNext("A", "B")
        .then(publisher::complete)
        .verifyComplete();
}
```

### 16.2. `TestPublisher.createNoncompliant` dành cho lỗi protocol chủ đích

Một số tests có thể tạo Publisher không tuân thủ, ví dụ phát quá demand hay null. Không dùng publisher noncompliant làm fake driver bình thường rồi đổ lỗi operator production khi nhận chuỗi vi phạm contract.

Nếu chủ đích test resilience trước upstream sai Reactive Streams, phải ghi rõ violation type và expectation.

### 16.3. Hot events trước subscription có thể không được quan sát

Không phát test events trước khi `StepVerifier` subscribe rồi kỳ vọng cold subscriber nhận lại nếu TestPublisher hot không replay. Dùng `then(...)` để chắc chắn đã subscribe trước khi phát.

## 17. `PublisherProbe`: chứng minh fallback hoặc cleanup branch có được subscribe

`PublisherProbe` là công cụ quan sát subscription/request/cancel mà không cần tự tạo nhiều AtomicBoolean.

```java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

@Test
void usesFallbackWhenPrimaryIsEmpty() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("cache-miss-fallback"));

    Mono<String> result = Mono.<String>empty()
        .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectNext("cache-miss-fallback")
        .verifyComplete();

    fallback.assertWasSubscribed();
    fallback.assertWasRequested();
    fallback.assertWasNotCancelled();
}
```

### 17.1. Phân biệt empty với error

`switchIfEmpty` chỉ chạy khi upstream **hoàn tất rỗng**, không tự cứu lỗi. Nếu primary emit `onError`, fallback không được subscribe trừ khi có `onErrorResume` riêng.

```java
@Test
void doesNotTreatFailureAsCacheMiss() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("fake value"));

    Mono<String> result = Mono.<String>error(
        new IllegalStateException("database down")
    ).switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectError(IllegalStateException.class)
        .verify();

    fallback.assertWasNotSubscribed();
}
```

Nếu business dùng MongoDB làm source truth và Redis làm cache, không map MongoDB timeout thành cache miss rồi trả stale fallback khi API yêu cầu dữ liệu mới nhất mà không có policy.

### 17.2. Probe có thể giúp test cancel branch

`PublisherProbe.of(Flux.never())` với `probe.flux()`, kết hợp `StepVerifier.thenCancel`, có thể xác minh `assertWasCancelled()`. Tuy nhiên nếu pipeline có `take(n)`/operator cắt nguồn, test phải đặt probe đúng phía muốn quan sát.

## 18. `Flux.usingWhen` và `Mono.usingWhen`: resource lifecycle bất đồng bộ

Một query stream có thể giữ:

- MongoDB client session/driver cursor.
- Neo4j reactive session/transaction.
- Redis stream subscription/connection lease.
- File/socket handle.
- Temporary staging resource.
- Transaction resource trong Spring.

Nếu cleanup là **async** (trả Publisher), `try-with-resources` thông thường quanh việc **tạo** Flux là quá sớm hoặc không đúng thời điểm: publisher chỉ thực sự chạy khi subscribe.

`usingWhen` gắn vòng đời resource vào subscription:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class CursorLease {
    final AtomicBoolean closed = new AtomicBoolean();

    Mono<Void> closeAsync() {
        return Mono.fromRunnable(
            () -> closed.set(true)
        );
    }
}

Flux<String> withManagedLease(CursorLease lease) {
    return Flux.usingWhen(
        Mono.just(lease),                // resource supplier
        cursor -> Flux.just("A", "B"),   // work publisher
        CursorLease::closeAsync         // async complete cleanup
    );
}
```

### 18.1. Ba đường cleanup khác nhau

Overload đầy đủ:

```java
Flux.usingWhen(
    resourcePublisher,
    resource -> queryPublisher(resource),
    resource -> closeAfterComplete(resource),
    (resource, error) -> closeAfterError(resource, error),
    resource -> closeAfterCancel(resource)
);
```

Đây là **pseudocode** vì các hàm resource/query/cleanup phải do project định nghĩa, nhưng ý nghĩa là rõ:

- `asyncComplete`: cleanup khi work complete.
- `asyncError`: cleanup khi work error.
- `asyncCancel`: cleanup khi downstream cancel.

Không chỉ cung cấp cleanup thành công rồi quên xử lý hủy/lỗi trong resource phức tạp. Overload ngắn có thể dùng cùng cleanup cho các trường hợp tùy contract; với transaction cần phân biệt commit, abort và cancel.

### 18.2. Test cleanup khi complete

```java
@Test
void closesLeaseAfterSuccessfulFlux() {
    CursorLease lease = new CursorLease();

    StepVerifier.create(withManagedLease(lease))
        .expectNext("A", "B")
        .verifyComplete();

    assertTrue(lease.closed.get());
}
```

Trong `usingWhen`, cleanup async completion là một phần lifecycle; nếu cleanup bị lỗi, terminal behavior có thể khác, nên test cả lỗi cleanup.

### 18.3. Test cancel cleanup

```java
@Test
void closesLeaseOnCancel() {
    CursorLease lease = new CursorLease();

    Flux<String> stream = Flux.usingWhen(
        Mono.just(lease),
        cursor -> Flux.<String>never(),
        CursorLease::closeAsync,
        (cursor, error) -> cursor.closeAsync(),
        CursorLease::closeAsync
    );

    StepVerifier.create(stream)
        .thenCancel()
        .verify();

    assertTrue(lease.closed.get());
}
```

Nếu cleanup là async thực sự ở scheduler/thread khác, assertion có thể cần cơ chế đồng bộ/bounded await, không phụ thuộc thời điểm callback tùy ý. Mục tiêu là chứng minh **cleanup path được subscribe và hoàn tất**, không chỉ gọi method tạo Mono mà không subscribe.

### 18.4. Đối với transaction, cleanup không phải lúc nào là close()

Transaction cần quy tắc:

- Work completes successfully → commit.
- Work errors → rollback/abort.
- Downstream cancels → abort/close theo contract được hỗ trợ.
- Lỗi commit/rollback → phân loại outcome, không nuốt lỗi.
- Session close → giải phóng lease, không tự chứng minh business write chưa commit.

Không dùng cùng `closeAsync` cho ba đường nếu domain yêu cầu commit/abort riêng.

## 19. Test lỗi trong cleanup: không che nguyên nhân quan trọng

Một resource query phát lỗi `IOException("read failed")`, sau đó close cũng lỗi. Khi dùng `usingWhen`, Reactor có quy tắc về cách lan truyền exception từ cleanup và có thể gắn lỗi gốc ở cause/suppressed tùy tình huống/phiên bản.

Test cần:

1. Giữ thông tin root failure khi có thể.
2. Phân biệt lỗi đọc và lỗi release resource.
3. Đảm bảo telemetry không coi cleanup failure là dữ liệu nguồn đã hoàn tất.
4. Không nuốt `abort/commit` failure làm API trả success.
5. Đo resource leaks khi cleanup thất bại.

Ví dụ domain output:

```java
public enum StreamOutcome {
    COMPLETED,
    ERRORED,
    CANCELLED,
    UNKNOWN_COMMIT
}
```

`UNKNOWN_COMMIT` là trạng thái nghiệp vụ đặc biệt cho write khi không có acknowledgment cuối, **không phải một Reactive Streams signal thứ tư**. Nó có thể được biểu diễn bằng exception, result record hoặc operation status API ở application layer.

## 20. Dùng `doOnDiscard` khi operators loại bỏ dữ liệu có tài nguyên

Một số pipelines chứa objects cần release (ví dụ Netty `ByteBuf` hoặc resource-backed payload). `filter`, `take`, prefetch/cancel có thể **discard** phần tử. Reactor có `doOnDiscard(Class, Consumer)` để hỗ trợ cleanup cho operators có cơ chế discard.

```java
Flux<BufferHolder> filtered = source
    .filter(holder -> holder.isRelevant())
    .doOnDiscard(
        BufferHolder.class,
        BufferHolder::release
    );
```

`BufferHolder` là type của project, có `release()`. Không dùng `doOnDiscard` như giải pháp tổng quát cho **mọi** side effect rollback hay resource close: operator support phải được kiểm tra, và cleanup function phải an toàn/idempotent cho objects.

### 20.1. Không gọi release hai lần

Một object có thể vừa được discard vừa được downstream xử lý, tùy cách implement/reference counting. Nếu resource sử dụng reference counting, cần biết ownership và chỉ release bởi owner tương ứng. Test memory/leak bằng adapter và môi trường thực, không chỉ assert counter.

### 20.2. Data object thường không cần discard cleanup

Một `String`, DTO immutable hoặc domain record bình thường không cần `doOnDiscard` để “giải phóng bộ nhớ”; GC sẽ xử lý. Operator này dành cho dữ liệu nắm **tài nguyên ngoài heap hoặc cần đóng**.

## 21. Khi một nguồn phát nhanh hơn consumer: test bounded concurrency

Giả sử mỗi event trigger một write vào MongoDB:

```java
Flux<Void> writes = events.flatMap(
    event -> writeOne(event),
    8 // concurrency cap
);
```

`flatMap` cho phép xử lý song song tối đa mức cấu hình ở nhánh inner subscription, nhưng tổng memory vẫn phụ thuộc prefetch, kích thước event, driver buffers và source behavior.

### 21.1. Test số writes in-flight

Ví dụ ý tưởng với fake async writer:

```text
Given: 100 events
When: flatMap(writeOne, concurrency=4)
And: mỗi writeOne chỉ hoàn tất khi test trigger

Assert:
  active writes <= 4
  khi một write hoàn tất, event tiếp mới bắt đầu
  cancel làm upstream ngừng yêu cầu/giải phóng pending resources
```

Unit test có thể dùng `Sinks.One<Void>` per write và AtomicInteger để giữ kiểm soát. Không dùng `Thread.sleep` rồi so thời điểm thực khi có thể điều khiển publisher deterministically.

### 21.2. `flatMap` không giữ order

Nếu bắt buộc xử lý writes của **cùng aggregate ID** theo source revision, chọn partition-by-key/serial processing hoặc `concatMap`/`groupBy` có kiểm soát; groupBy có rủi ro nhiều groups/queues nếu keys vô hạn. Nếu không có revision guard ở sink, song song hóa có thể khiến event rev42 đến sau rev43 và ghi lùi dữ liệu.

### 21.3. Backpressure không chống hot key

Một database item/key bị hàng nghìn writes/giây tranh chấp vẫn là hot key dù Java giới hạn concurrency=8. Cần data model/sharding/CAS/serialization phù hợp, đo P99 và retry budget.

## 22. Context propagation: trace, tenant và reactive transaction context

Trong reactive code, không nên giả định `ThreadLocal` chứa tenant, trace ID hoặc transaction context vẫn đúng khi pipeline chuyển scheduler/thread.

Reactor hỗ trợ `Context` gắn với **subscription**, và Spring có các cơ chế tích hợp cho security/transaction context.

```java
import reactor.core.publisher.Mono;

Mono<String> currentTenant = Mono.deferContextual(ctx ->
    Mono.just(ctx.get("tenantId"))
);

StepVerifier.create(
    currentTenant.contextWrite(ctx ->
        ctx.put("tenantId", "tenant-A")
    )
)
    .expectNext("tenant-A")
    .verifyComplete();
```

### 22.1. Không lấy tenant từ global mutable field

```java
// Anti-pattern:
static String currentTenant;
```

Hai subscribers concurrent có thể chia sai tenant và đọc dữ liệu của nhau. Identity/tenant nên lấy từ request principal/reactive context đáng tin cậy rồi đưa tường minh vào query filters.

### 22.2. Context không biến pipeline thành transaction

`Context` mang metadata theo subscription; nó **không tự commit/rollback database**. Reactive transaction cần `ReactiveTransactionManager`/`TransactionalOperator` hoặc driver-managed transaction boundary tương ứng.

### 22.3. Test tenant propagation qua operator

```java
@Test
void keepsTenantAcrossReactiveOperators() {
    Mono<String> route = Mono.deferContextual(ctx ->
        Mono.just(ctx.get("tenantId"))
    ).flatMap(tenant ->
        Mono.just("route:" + tenant)
    );

    StepVerifier.create(
        route.contextWrite(c -> c.put("tenantId", "tenant-A"))
    )
        .expectNext("route:tenant-A")
        .verifyComplete();
}
```

Một test tương ứng với `publishOn` có thể phát hiện code đang đọc ThreadLocal sai, nhưng phải đánh giá context propagation theo Reactor/Spring version thực tế.

## 23. Spring Data MongoDB Reactive: test cursor, lỗi và hủy

Spring Data MongoDB có `ReactiveMongoTemplate` và các reactive repositories. Một luồng đọc điển hình:

```java
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import reactor.core.publisher.Flux;

public final class MongoProductReader {
    private final ReactiveMongoTemplate template;

    public MongoProductReader(ReactiveMongoTemplate template) {
        this.template = template;
    }

    public Flux<ProductDocument> byTenant(String tenantId) {
        Query query = Query.query(
            Criteria.where("tenantId").is(tenantId)
        );

        return template.find(
            query,
            ProductDocument.class
        );
    }
}
```

`ProductDocument` là entity của dự án. Test contract nên xác nhận filter tenant thật sự đi vào query và dữ liệu ở tenant B không được phát cho tenant A.

### 23.1. Test lỗi sau khi đã phát một số documents

Một fake Mongo adapter có thể trả:

```java
Flux<ProductDocument> fake = Flux.concat(
    Flux.just(doc1, doc2),
    Flux.error(new TransientMongoReadException("cursor lost"))
);
```

`TransientMongoReadException` là exception của fake test, không phải khẳng định đó là tên class chính thức của MongoDB driver. Kiểm:

- Doc1/doc2 đã được phát đúng.
- `onError` được giữ, không hoàn tất thành công.
- Không ghi checkpoint page3 trước khi downstream xử lý xong.
- Nếu có retry, source revision/keyset cursor logic chống phát lặp side effects.

### 23.2. Test hủy query thật trên integration test

Khi chạy MongoDB replica set trong môi trường thử nghiệm:

1. Seed đủ nhiều documents để cần nhiều batches/cursor fetches.
2. Tạo `Flux` từ `ReactiveMongoTemplate.find` với query/filter xác định.
3. Subscribe, request một số items, rồi cancel.
4. Theo dõi driver command monitoring, session/cursor lifecycle và số active cursors theo khả năng phiên bản.
5. Xác minh không còn một query/cursor bị giữ **ngoài thời gian cleanup hợp lý**.
6. Đo memory/connection-pool, không đòi tất cả sockets đóng vì pool được giữ sống.

Test phải tránh giả định "hủy client chắc chắn giết query trên server trong đúng 1 ms". Cancellation của database driver/network có tính bất đồng bộ và giới hạn nhất định.

### 23.3. Reactive MongoDB cursor không phải snapshot toàn kho

Một `Flux` có thể duyệt nhiều batches trong thời gian nguồn đang được ghi. Theo read concern và query strategy, kết quả có thể bị ảnh hưởng bởi concurrent changes; cursor/Reactive Streams không tự mang transaction snapshot toàn database.

Nếu cần consistency snapshot, phải chọn MongoDB session/read concern/transaction phù hợp với deployment và giới hạn transaction lifecycle. Không dùng Reactor `cache()` hoặc `collectList()` làm bảo đảm snapshot nguồn.

## 24. MongoDB reactive transaction: complete, error và cancel khác nhau

Một transaction MongoDB reactive dùng `ReactiveMongoTransactionManager` và Spring `TransactionalOperator` khi đã cấu hình phù hợp.

Ví dụ khái niệm:

```java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<OrderResult> createOrder(
    OrderCommand cmd,
    TransactionalOperator txOperator
) {
    Mono<OrderResult> work = orderRepository
        .save(toOrderDocument(cmd))
        .flatMap(saved ->
            auditRepository.save(toAudit(saved))
                .thenReturn(toResult(saved))
        );

    return txOperator.transactional(work);
}
```

`OrderResult`, repositories, mapper là các dependency do project định nghĩa. Hai writes được chain **tuần tự** bằng `flatMap` sau khi Mono đầu phát kết quả, khác với chạy chúng song song một cách độc lập. Có transaction thật hay không còn phụ thuộc ReactiveMongoTransactionManager, replica set/sharded deployment, transaction support và cấu hình context.

### 24.1. Không dùng `flatMap` concurrent cho nhiều statements trong cùng Mongo transaction

Tài liệu Spring Data MongoDB lưu ý driver yêu cầu **thao tác trong một transaction được tuần tự hóa**. Nếu một `Flux` của 100 mutations dùng:

```java
events.flatMap(event -> writeInSameTransaction(event), 16)
```

có thể tạo race trên client session/transaction. Nếu thực sự phải dùng cùng Mongo transaction, dùng `concatMap` hoặc composition tuần tự đáp ứng contract, và giới hạn độ dài/số writes do transaction resource budget.

```java
events.concatMap(event ->
    mongoTemplate.insert(toAudit(event))
);
```

Đây chỉ là phần operator; cần bọc **toàn bộ** flow trong `TransactionalOperator` hoặc transaction scope chính xác, không mặc nhiên tạo transaction bằng việc dùng `concatMap`.

### 24.2. Test rollback trên error với database thật

```text
1. Start MongoDB replica set test environment
2. Within one reactive transaction:
   - insert Order ORD-701
   - insert Audit with deliberately invalid unique key
3. Expect onError (domain or duplicate key)
4. Query outside transaction:
   - Order ORD-701 must not exist
   - Audit duplicate must not be inserted
5. Verify session/resource cleanup
```

Không chỉ mock `TransactionalOperator` để tuyên bố storage rollback; phải xác minh state cuối ở replica set phù hợp.

### 24.3. Test cancel trong transaction

```text
Given: transaction work publisher starts a write
When: downstream cancels before transaction is committed
Then: transaction manager/driver should follow configured
      cancellation cleanup/abort semantics
And: no application code should claim the write is committed
But: if commit was sent before cancellation,
     client may have UNKNOWN outcome
```

Cần fault-inject tại các điểm: trước RUN, sau RUN, trước COMMIT, sau COMMIT trước ACK. Một test cancel ở trước khi subscribe hoàn toàn **không chứng minh** outcome cho lệnh đã gửi.

### 24.4. @Transactional cần reactive transaction manager

Một annotation `@Transactional` trên method trả `Mono` có thể hoạt động thông qua Spring reactive transaction mechanism khi manager tương ứng hiện diện; không lấy một `PlatformTransactionManager` synchronous hoặc local thread-bound transaction context làm bảo đảm cho toàn reactive chain.

Đặc biệt, **transaction MongoDB không bao Redis, Cassandra hoặc Neo4j** dù các calls được nối trong một `flatMap`.

## 25. MongoDB change streams: hủy luồng chưa phải ACK xử lý event

MongoDB change streams cung cấp một luồng thay đổi có resume tokens trong deployment phù hợp. Một ứng dụng có thể:

```text
MongoDB source -> change stream -> Flux -> projection updater -> vector index
```

Nếu subscription bị cancel sau khi đọc event E but trước khi ghi projection/ACK checkpoint, ứng dụng có thể phải xử lý E lại khi restart. Đó là **at-least-once processing** ở mức workflow, không phải bug.

### 25.1. Checkpoint sai gây mất dữ liệu

Anti-pattern:

```text
Read event E42
Save resumeToken(E42)
Write projection(E42)  <-- fails
Restart from after E42
E42 bị bỏ qua
```

Đúng hướng:

```text
Read E42
Apply projection with operationId/revision
Wait for durable acknowledgment
Persist resumeToken(E42)
```

Nếu projection thành công nhưng checkpoint fail, retry có thể phát lại E42; sink phải idempotent.

### 25.2. Test insert/update/delete/redelivery

- Chạy change stream từ mốc có token.
- Insert tài liệu và kiểm tra event.
- Update tài liệu và kiểm tra source revision.
- Delete tài liệu và kiểm tra tombstone được propagate.
- Ngắt connection/cancel trước checkpoint.
- Restart từ last durable resume token.
- Xác minh không mất events, không resurrect tài liệu đã delete và không ghi lùi revision cũ.

### 25.3. Stream retention làm resume có thể thất bại

Resume token có giới hạn phụ thuộc oplog/change stream retention và server behavior. Nếu job dừng quá lâu, token có thể không còn dùng được. Test runbook phải xử lý **rebuild/reconciliation** thay vì tự bắt đầu stream từ “now” rồi tuyên bố đã xử lý đủ.

## 26. Redis reactive: thao tác cache và stream có failure models khác

Redis có thể được dùng làm cache, rate limiter, counter hoặc Redis Streams. API reactive ở Java có thể đến từ:

- Spring Data Redis `ReactiveRedisTemplate`.
- Lettuce async/reactive APIs.
- Một adapter tự bridge từ Java `CompletionStage`/publisher, nếu đã kiểm soát semantics.

### 26.1. Cache GET: empty khác unavailable

```java
Mono<String> cached = reactiveRedisTemplate.opsForValue()
    .get("product:P-101");
```

Nếu key không tồn tại, một số APIs tương ứng trả empty publisher. Khi Redis down hoặc timeout, downstream phải nhận lỗi theo contract, **không mặc định là cache miss**.

Test:

| Redis result | Kỳ vọng ứng dụng |
| --- | --- |
| Key có value | Trả value |
| Key vắng mặt | `Mono.empty()`/fallback phù hợp |
| Socket timeout | Error/fallback được phép và metric |
| Codec decode lỗi | Data corruption/adapter error |
| Cancel request | Upstream/ngữ cảnh cleanup |
| Concurrent SET/DEL | Không giả định read atomic với writer ở store khác |

### 26.2. Reactive Redis INCR không retry mù

```text
INCR rate:user-701
Server tăng counter
Client timeout trước ACK
Application retry INCR
Counter có thể tăng hai lần
```

Bọc `INCR` trong `Mono` không làm nó idempotent. Nếu một event ID phải được đếm đúng một lần, thiết kế dedupe key/Lua script/transaction command theo semantics Redis phù hợp, có retention window và bounded retries.

### 26.3. Redis Streams: READ không đồng nghĩa processed

Một consumer group thường có các bước:

```mermaid
sequenceDiagram
    participant R as Redis Stream
    participant C as Java Reactive Consumer
    participant D as Downstream DB
    R-->>C: XREADGROUP message E42
    C->>D: Apply E42
    D-->>C: Durable success
    C->>R: XACK E42
```

`XACK` nên xảy ra **sau khi** side effect downstream bền vững, trừ khi nghiệp vụ đã thiết kế khác. Nếu cancel sau nhận E42 nhưng trước xử lý, message có thể ở pending entries list; cần recovery claim/retry theo Redis Streams contract.

### 26.4. Test cancel và pending messages

```text
Given Redis stream and group with E42
When consumer receives E42 and blocks before sink commit
And subscription is cancelled / pod stops
Then E42 must not be treated as acknowledged
When recovery consumer claims pending E42
Then E42 is processed idempotently and acknowledged
```

Nếu test chỉ xem Flux `doFinally(CANCEL)` mà không kiểm tra Redis pending/ACK state, nó chưa chứng minh workflow đúng.

### 26.5. Redis Pub/Sub không bền như Redis Streams

Pub/Sub thường mang semantics fire-and-forget cho subscribers đang online, không phải event log có khả năng replay. Một reactive Pub/Sub Flux có thể bị cancel và mất messages trong khoảng không có subscriber; không tự có recovery như Stream consumer group.

Không xây pipeline assurance từ `subscribe(channel)` rồi hứa no-loss nếu message là bắt buộc xử lý.

## 27. Neo4j Java Driver reactive: transaction callback có thể phát lại values

Neo4j Java Driver hiện đại có hai hướng reactive cần phân biệt:

- Package `org.neo4j.driver.reactivestreams` dùng `org.reactivestreams.Publisher`, dễ kết hợp Reactor.
- Package `org.neo4j.driver.reactive` dùng Java `Flow.Publisher`.

Đừng trộn trực tiếp cả hai kiểu publisher vào `Flux.from(...)` nếu thiếu adapter phù hợp. Kiểm tra **driver version**; những API cũ như `RxSession` đã được thay đổi/xóa ở các thế hệ mới.

### 27.1. Ví dụ Reactive Streams và session cleanup

Theo cách tổ chức API của Neo4j Java Driver hiện đại:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.reactivestreams.ReactiveSession;
import org.neo4j.driver.reactivestreams.ReactiveResult;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<String> followedProducts(
    Driver driver,
    String userId
) {
    return Flux.usingWhen(
        Mono.fromSupplier(() ->
            driver.session(
                ReactiveSession.class,
                SessionConfig.forDatabase("neo4j")
            )
        ),
        session -> Flux.from(
            session.executeRead(tx ->
                Mono.fromDirect(tx.run(
                    """
                    MATCH (u:User {userId: $id})-[:FOLLOWS]->(p:Product)
                    RETURN p.productId AS id
                    """,
                    java.util.Map.of("id", userId)
                )).flatMapMany(ReactiveResult::records)
            )
        ).map(record -> record.get("id").asString()),
        ReactiveSession::close
    );
}
```

**Quan trọng:** đây là code khung API/typing để minh họa session lifecycle. Neo4j reactive transaction có overload và return types theo version; việc chuyển từ `executeRead(... Publisher<T>)` sang Reactor `Mono/Flux` phải kiểm chứng bằng build test với dependency thực. Với use case này, có thể đơn giản hóa bằng cách để transaction callback trả `Flux<Record>` và `Flux.from(session.executeRead(...))` theo driver contract; không để `ReactiveResult` lazy thoát khỏi phạm vi transaction.

### 27.2. Managed retry có thể phát trùng những records đã stream

Tài liệu Neo4j Java Driver cho biết khi managed reactive transaction cần retry callback, publisher kết quả có thể phát lại **những values đã phát trước lỗi**. Ví dụ:

```text
Attempt #1:
  onNext(A), onNext(B), transient failure

Attempt #2:
  onNext(A), onNext(B), onNext(C), onComplete

Subscriber có thể quan sát:
  A, B, A, B, C, complete
```

Đây là kịch bản quan trọng với pipeline export/projection. Đừng mặc định transaction callback retry chỉ tạo output sau commit mà không có duplicate emissions. Cần kiểm thử theo driver/engine và dedupe/idempotent sink nếu kết quả được xử lý thành side effects.

### 27.3. Test Neo4j query read + cancel

- Dùng cluster/instance test phù hợp.
- Mở reactive session, chạy `executeRead` và sinh đủ nhiều records.
- Request một phần, rồi cancel.
- Kiểm tra session cleanup và số active transactions/connections.
- Không giữ `ReactiveResult` sau khi transaction/session đã close.
- Không dùng cùng session cho các transactions concurrent.
- Kiểm tra read routing/bookmarks nếu chạy cluster và yêu cầu causal read.

### 27.4. Test Neo4j write + error/UNKNOWN

Một `executeWrite` có thể retry transient failures. Callback không được publish Kafka/send email ngoài Neo4j nếu việc đó không idempotent. Nếu mất connection trước commit ACK, client không tự biết outcome; cần operationId/constraint/ledger và reconciliation.

## 28. Cassandra: Async API không tự là Reactive Streams

Cassandra Java Driver 4.x chủ yếu cung cấp synchronous/asynchronous APIs, ví dụ `CqlSession.executeAsync(BoundStatement)` trả `CompletionStage<AsyncResultSet>`. Nó không tự trở thành một demand-aware Reactive Streams publisher chỉ vì Java bọc nó trong `Mono`.

Ví dụ bridge một async query:

```java
import reactor.core.publisher.Mono;

public Mono<AsyncResultSet> readPage(
    CqlSession session,
    BoundStatement statement
) {
    return Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(statement)
        )
    );
}
```

Ở đây `AsyncResultSet`, `BoundStatement` và `CqlSession` lấy từ package `com.datastax.oss.driver.api.core...` của Java Driver 4.x. Dùng `Mono.defer` để mỗi subscription tạo một async call theo chủ ý, và ghi rõ retry/resubscription policy.

### 28.1. Từ CompletionStage sang Mono không có backpressure server-side

Một `Mono` chỉ trả **một kết quả page/response**. Driver đã có thể gửi request và nhận một page theo paging/fetch config, bất kể downstream chưa xử lý mọi row. Muốn đọc nhiều pages với demand-aware behavior cần adapter tạo Flux theo từng page, giới hạn in-flight và chỉ gọi `fetchNextPage()` khi cần.

### 28.2. Không gọi fetchNextPage vô hạn rồi collectList

```java
// Anti-pattern pseudocode:
while (hasMore) {
    pages.add(fetchNextPageAsync());
}
return Flux.fromIterable(pages).flatMap(Mono::fromFuture);
```

Dễ tạo quá nhiều requests và memory. Nên chain fetch page tuần tự hoặc bounded, xử lý rows rồi mới fetch tiếp theo khi downstream/sink sẵn sàng.

### 28.3. Kiểm thử paging cancellation

```text
Given a Cassandra query with 100 pages
And adapter fetches one page at a time

When subscriber requests 10 rows then cancels:
  - adapter must not eagerly fetch all 100 pages
  - no new fetchNextPage after cancellation
  - existing in-flight fetch may still complete
  - session/pool remains healthy/reusable
```

Không assert “server chắc chắn rollback SELECT” vì SELECT không phải write transaction kiểu SQL; cancellation là kiểm soát tải và client resources.

### 28.4. Cassandra write result không có cùng semantics transaction Mongo

CQL `UPDATE` thông thường có upsert semantics, LWT dùng `[applied]` và consistency level; một async write có thể timeout sau khi mutation đã được áp dụng. Bridge sang Reactor phải bảo toàn outcome `APPLIED / NOT_APPLIED / UNKNOWN`, không biến mọi exceptional completion thành `Mono.empty()`.

## 29. Error classification theo kho: test một contract chung nhưng khác bằng chứng

| Kho/thao tác | Lỗi có bằng chứng rõ | Tình huống unknown | Phương án |
| --- | --- | --- | --- |
| MongoDB read | Codec/validation/permission error | Network read timeout | Không giả Not Found |
| MongoDB `$inc` | Duplicate key có thể rõ | ACK mất sau update | OperationId/transaction/outbox |
| Redis GET | Key absent vs Redis error | Socket timeout khi đọc | Retry read có budget |
| Redis INCR | Script trả giá trị hợp lệ | ACK mất sau increment | Dedupe/atomic script theo ID |
| Redis Streams | Event pending/ACK state | Processed nhưng XACK mất | Idempotent consumer |
| Cassandra LWT | `[applied]=false` | CAS commit ACK mất | Ledger/read reconcile |
| Cassandra counter | Invalid statement | Lost ACK sau counter increment | Không retry mù |
| Neo4j read | Cypher invalid/forbidden | Connection/routing timeout | Managed retry phù hợp |
| Neo4j write | Constraint conflict có bằng chứng | Commit ACK mất | Business key/operationId |
| Search vector/index writes | Version/schema reject | Upsert ACK mất | Idempotent point IDs/revision fences |

Không có một `onErrorResume -> retry 3 lần` đúng cho mọi driver. Source metadata, idempotency và business invariant quyết định policy.

### 29.1. Test adapter chuyển exception có giữ source information không?

```text
Input: driver timeout after send
Output: UncertainWrite(operationId, sourceCause)

Không được:
  -> NotFound
  -> Applied=false có vẻ chắc chắn
  -> Success mặc dù chưa có ACK
```

### 29.2. Error classifier phải kiểm chứng theo version

Neo4j có error codes/GQL status, MongoDB có labels/driver exceptions, Redis Lettuce có những timeout/connection errors, Cassandra có timeout/unavailable exception types. Không dựa vào so sánh chuỗi thông báo không ổn định; test trên version driver thật và cập nhật khi nâng cấp dependency.

## 30. Kiểm thử stream ghi: cancel, retry và operation ID

Một workflow chuyển events sang MongoDB:

```java
Flux<WriteReceipt> results = events.concatMap(
    event -> writeIdempotently(event)
);
```

`writeIdempotently` phải bảo đảm stable operation ID và semantics phù hợp với storage. `concatMap` giữ thứ tự trong một subscription, nhưng không tự giải quyết exactly-once trên nhiều pods hay sau crash.

### 30.1. Bốn kịch bản cần test riêng

1. **Cancel trước khi subscribe:** không có database command.
2. **Cancel sau khi gửi nhưng trước ACK:** có thể UNKNOWN, phải reconcile.
3. **Error sau ACK nhưng trước checkpoint:** retry duplicate event, sink không double-apply.
4. **Error trước khi gửi:** retry an toàn khi có bằng chứng chưa effect và budget.

### 30.2. Test fault injection sau commit

```text
Client sends op-701
Database applies write op-701
Proxy drops response
Publisher emits timeout
Application checks operation ledger
Application returns ALREADY_APPLIED/APPLIED after evidence
Final business state reflects exactly one intent
```

Không chỉ mock `Mono.error(...)` ngay từ đầu, vì test đó chưa kiểm tra tình trạng server đã commit.

### 30.3. Idempotency và cold publisher

`Mono.defer(() -> write(opId))` tạo lại write khi retry/subscribe. Điều này là chủ đích nếu command có idempotency; nếu không, nó có thể gây double-write. Không giấu `UUID.randomUUID()` **bên trong** defer/retry callback khi ID phải đại diện một intent ổn định.

## 31. Subscription sharing, hot publishers và `cache()/share()`

Một test có thể chạy một publisher **hai lần** để chứng minh cold subscription tạo hai I/O. Nhưng khi dùng `cache()`, `share()` hoặc `publish().refCount()`, ngữ nghĩa đổi:

- `cache()` có thể replay data/terminal signal từ subscription trước, giữ chúng trong memory theo cấu hình.
- `share()` biến source thành hot/shared theo semantics operator và thời điểm subscribe.
- `refCount` connect/disconnect upstream dựa vào số subscribers.
- Hủy một subscriber của một hot/shared source **không nhất thiết hủy** upstream nếu subscriber khác vẫn còn.

### 31.1. Không dùng cache() để làm idempotency cho write

```java
Mono<Receipt> writeMono = createOrder().cache();
```

Trong cùng JVM với cùng object Mono, cache có thể chia sẻ/replay kết quả; nhưng:

- Pod restart mất cache.
- Các instance khác không chia sẻ cache.
- Network timeout/unknown commit không được giải quyết.
- Cached error có thể được replay tùy operator semantics.
- Không có operation ledger durable.

Do đó cache Reactor là performance/sharing mechanism, **không phải exactly-once distributed transaction**.

### 31.2. Test hủy khi có hai subscribers

```text
Subscriber A subscribed
Subscriber B subscribed
A cancels
B still active

Expected:
  A stops receiving
  shared upstream may stay alive for B
  resource cleanup occurs when the sharing policy releases it
```

Đừng viết test “A cancel phải đóng Mongo driver singleton” rồi coi driver leak vì B vẫn dùng connection pool.

## 32. Thử nghiệm WebFlux/SSE: client disconnect khác complete

Một HTTP endpoint có thể trả:

```java
@GetMapping(
    path = "/events",
    produces = MediaType.TEXT_EVENT_STREAM_VALUE
)
public Flux<ServerSentEvent<EventView>> events(
    Authentication authentication
) {
    String tenantId = verifiedTenant(authentication);

    return eventService.tail(tenantId)
        .map(event ->
            ServerSentEvent.<EventView>builder()
                .id(event.eventId())
                .data(event)
                .build()
        );
}
```

`EventView`, `eventService` và `verifiedTenant` thuộc ứng dụng. Hãy test:

- HTTP streaming gửi đúng event IDs và tenant.
- Response có thể kéo dài, không mong chờ onComplete.
- Client disconnect gây cancellation tới subscription theo WebFlux/server contract.
- Kết nối Redis/Mongo/Neo4j không rò.
- Event ID/resume semantics theo nguồn; không tự dùng last SSE event ID như checkpoint database nếu chưa mapping rõ.
- Khi storage lỗi sau nhiều SSE events, kết nối đóng/error rõ; client retry theo protocol.
- Không ghi ACK cho message chỉ vì đã serialize SSE event nếu business yêu cầu người dùng thực sự xử lý/nhận; SSE delivery không phải durable delivery guarantee.

### 32.1. Test ở tầng HTTP không thay unit StepVerifier

`WebTestClient` có thể kiểm thử reactive WebFlux endpoints và stream. Với disconnect thực qua network, một integration test có thể mở HTTP connection, nhận N events rồi đóng để quan sát upstream cancel. Cần kiểm tra proxy/load balancer behavior, không chỉ gọi `thenCancel` trong unit test và tuyên bố tất cả HTTP infrastructure truyền cancel đúng.

### 32.2. HTTP timeout + retry có thể tạo hai subscriptions

Nếu browser/gateway retry GET SSE, nguồn có thể nhận một subscription mới. Nếu endpoint trigger write side effect trong `doOnSubscribe`, side effect đó có thể chạy hai lần. SSE endpoint nên phân biệt read subscription với command intent, không biến một GET retry thành mutation không idempotent.

## 33. Kiến trúc kiểm thử: bốn tầng bằng chứng

Nên có một chiến lược khác nhau cho các cấp:

| Tầng | Môi trường | Được phép kết luận |
| --- | --- | --- |
| **Operator unit** | `Flux.just/error/never`, fake services, `StepVerifier` | Signals/order/timeout/retry logic trong Java |
| **Adapter contract** | `TestPublisher`, `PublisherProbe`, fake driver publisher, local resource counters | Request/cancel/cleanup đúng giao diện adapter |
| **Database integration** | MongoDB/Redis/Neo4j/Cassandra thật trong test environment | Transaction/cursor/ACK/driver behavior và cuối cùng của dữ liệu |
| **End-to-end/chaos** | WebFlux HTTP, proxy/network fault, app restart, multi-instance | Propagation của cancel, unknown commit, redelivery, checkpoint, replay |

Điểm nguy hiểm là dùng một test ở tầng đầu để khẳng định tính đúng đắn của tầng cuối.

### 33.1. Testcontainers hoặc môi trường tương đương

Tùy khả năng project, có thể chạy:

- MongoDB replica set để test transaction/change streams.
- Redis phù hợp với Streams/consumer groups.
- Neo4j instance hoặc cluster test tùy mục tiêu read routing/failover.
- Cassandra node/cluster test cho paging, LWT và consistency.
- Test network proxy (ví dụ Toxiproxy) để drop/delay responses tại điểm phù hợp.
- Một fake HTTP consumer/WebFlux client để thực hiện disconnect.

Không phải tất cả tests phải chạy trước mỗi commit. Có thể chia fast unit tests, integration nightly và chaos/staging; nhưng **một tính chất cần storage evidence** không thể được tuyên bố đã xác minh nếu test chỉ dùng mocks.

### 33.2. Docker test chưa mô phỏng mọi production failure

Một container MongoDB một node không chứng minh leader election/transaction failover; Redis standalone không mô phỏng Sentinel/Cluster; Neo4j single instance không chứng minh routing; Cassandra one-node không chứng minh consistency across replicas.

Định nghĩa test theo **topology**, không chỉ theo tên database engine.

### 33.3. Test phải có cleanup và isolation

- Keyspace/database/test tenant riêng.
- Unique IDs per test.
- Không reuse mutable shared state giữa parallel tests ngoài chủ đích.
- Clear/cleanup data sau test.
- Đóng clients/driver/resources ở cuối test fixture.
- Không chạy destructive fault injection lên production.

## 34. Ma trận kiểm thử signals và lifecycle

| ID | Kịch bản | Expected signals | Bằng chứng thêm |
| --- | --- | --- | --- |
| S01 | 3 items rồi thành công | `onNext×3 → onComplete` | Count=3 |
| S02 | Empty Mono | `onComplete` | Không giả NotFound cho error |
| S03 | Error ngay | `onError` | Không complete |
| S04 | 2 items rồi error | `onNext×2 → onError` | Không checkpoint đủ |
| S05 | Source never-ending | Không terminal tự nhiên | Hủy chủ động |
| S06 | Client cancel trước item | `cancel` upstream | Resource released |
| S07 | Client cancel sau N items | `cancel` upstream | Không fetch quá mức |
| S08 | `take(N)` trên infinite source | Downstream complete | Upstream có thể cancel |
| S09 | Timeout idle | Error downstream, cancel upstream | Deadline classification |
| S10 | Retry transient read | Resubscribe bounded | Attempts và duplicates đo được |
| S11 | Validation error | Error, không retry | Attempts=1 |
| S12 | Retry exhaustion | Error sau budget | Không retry loop vô hạn |
| S13 | Backpressure request 1/2 | Chỉ phát theo demand | Không buffer vô hạn |
| S14 | Source hot quá nhanh | Drop/buffer/error theo policy | Không silent data loss |
| S15 | resource success cleanup | Complete sau cleanup | Resource closed |
| S16 | resource error cleanup | Error + cleanup error path | Root cause còn |
| S17 | resource cancel cleanup | Cancel + async cleanup | Leak=0 theo timeout |
| S18 | Cleanup itself fails | Error/telemetry rõ | Không giả success |
| S19 | Hai subscribers vào cold write | Hai subscriptions | Dữ liệu idempotency đúng |
| S20 | Một subscriber cancel shared source | B còn nhận dữ liệu | Ownership đúng |
| S21 | Auth context đổi scheduler | Tenant không lẫn | Cross-tenant test |
| S22 | HTTP disconnect | Server cancel subscription | Driver cleanup measured |
| S23 | Driver server commit rồi ACK mất | UNKNOWN | Ledger/reconcile |
| S24 | CDC redelivery | Duplicate event | Idempotent sink |
| S25 | Export fail sau partial page | Error/partial | Checkpoint không tiến sớm |
| S26 | Shutdown trong transaction | Cancel/abort theo policy | Không báo commit giả |

### 34.1. Một test chỉ thấy `verifyComplete` chưa đủ

Nếu `onErrorResume(e -> Flux.empty())` che mọi lỗi, `verifyComplete()` vẫn thành công. Test cần inject từng loại failure và assert **đúng contract**: lỗi nào không được phục hồi, fallback nào được phép, metrics nào phải tăng.

### 34.2. Cần test duration và timeout của chính test

Một test lấy một stream vô hạn qua `verifyComplete` có thể treo. Sử dụng `verify(Duration.ofSeconds(N))`, `StepVerifier.setDefaultTimeout(...)` trong test harness hoặc test-framework timeout phù hợp, với N đủ ổn định trên CI.

Không dùng timeout cực nhỏ gây flake, cũng không vô hiệu hóa mọi deadline.

## 35. Fault injection: đặt lỗi tại đúng pha I/O

Một fake luôn ném exception trước khi gọi database chỉ mô phỏng một pha. Để đánh giá correctness khi có khả năng side effect, cần phân biệt:

```mermaid
flowchart TD
    START["Java creates Publisher"] --> SUB["Subscribed"]
    SUB --> SEND["Request sent to DB"]
    SEND --> APPLY["Server applies mutation"]
    APPLY --> COMMIT["Server commit/ack decision"]
    COMMIT --> DELIVER["Response delivered"]
    DELIVER --> PROCESS["Downstream processes result"]
    PROCESS --> CHECK["Checkpoint/ACK persisted"]
    SUB -. "Fault A" .-> FA["Before send"]
    APPLY -. "Fault B" .-> FB["After apply / before ack"]
    COMMIT -. "Fault C" .-> FC["After commit / lost response"]
    PROCESS -. "Fault D" .-> FD["After downstream success / before checkpoint"]
```

### 35.1. Fault A: trước gửi

Nếu có bằng chứng request chưa rời client, retry có thể an toàn hơn, nhưng classifier phải thực sự biết điểm lỗi. Một generic timeout không chứng minh lỗi xảy ra tại Fault A.

### 35.2. Fault B/C: mutation có thể đã commit

Nếu network mất trước response, client nhận error/cancel. Test phải xác minh:

- Operation ID không đổi khi retry.
- Không gửi mutation mới có business ID random.
- Có cơ chế query ledger/conditional state để quyết định ALREADY_APPLIED.
- Không trả “chắc chắn rollback” chỉ vì request không nhận ACK.

### 35.3. Fault D: downstream đã xử lý nhưng checkpoint chưa

Job crash sau khi sink commit nhưng trước checkpoint. Khi restart, event bị phát lại; consumer idempotent phải không tạo effect lần hai.

Không thể loại bỏ mọi duplicate bằng một `StepVerifier` test, vì checkpoint nằm ở kho khác và crash xuyên process. Cần integration test/chaos test có trạng thái bền.

### 35.4. Drop request và drop response khác nhau

Nếu proxy **drop request trước server**, write chưa được áp dụng. Nếu proxy **drop response sau server commit**, write đã áp dụng. Cả hai có thể tạo exception tương tự phía client. Bài test chỉ inject một trong hai sẽ chưa cover failure mode còn lại.

## 36. Cách test không dựa vào `Thread.sleep`

Một test reactive chạy `Thread.sleep(1000)` rồi kiểm tra boolean có thể qua trên máy nhanh và fail trên CI.

Các công cụ tốt hơn:

- `StepVerifier.withVirtualTime` cho timer operators.
- `TestPublisher` để chủ động phát item/error/complete.
- `PublisherProbe` để assert subscription/request/cancel.
- `Sinks.One`/`Sinks.Many` để điều khiển completion có chủ đích.
- `CountDownLatch`, `CompletableFuture` với deadline để đồng bộ callback ngoài Reactor.
- Testcontainers/Toxiproxy hoặc fault proxy để kiểm soát network.
- Awaitility/condition polling bounded khi quan sát cleanup bất đồng bộ trên server.
- Clock injection cho business expiration/deadlines.

### 36.1. Ví dụ chủ động complete một tác vụ

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

@Test
void waitsForDurableSinkBeforeEmittingReceipt() {
    Sinks.One<String> sinkAcknowledgment = Sinks.one();

    Mono<String> receipt = sinkAcknowledgment.asMono()
        .map(result -> "processed:" + result);

    StepVerifier.create(receipt)
        .expectSubscription()
        .then(() ->
            sinkAcknowledgment.tryEmitValue("E-701")
        )
        .expectNext("processed:E-701")
        .verifyComplete();
}
```

Test này chứng minh pipeline chờ acknowledgment được giả lập. **Nó không chứng minh acknowledgment là durable**, vì `Sinks.One` chỉ là in-memory signal; cần integration test của sink.

### 36.2. Không trộn virtual scheduler với test network thật

Nếu operator dùng Reactor virtual time nhưng driver chạy real network IO, verifier có thể tiến clock ảo quá nhanh và timeout trước khi server thực hiện xong. Chọn unit test virtual riêng, integration test real-time riêng, không ép mọi IO external nằm dưới virtual time.

## 37. Bài thực hành tổng hợp: stream order events sang read model

Giả sử:

```text
Source of truth: MongoDB Orders
Event transport: Redis Streams / durable outbox
Read model: Neo4j order graph hoặc Cassandra events_by_account
HTTP: Spring WebFlux SSE status updates
Business operation ID: orderEventId
```

Một luồng worker:

```mermaid
flowchart LR
    S[("Orders + outbox")] --> E["Event receiver"]
    E --> V["Validate ID/version"]
    V --> W["Idempotent write projection"]
    W --> C["Durable checkpoint / ACK"]
    C --> N["Optional notify UI"]
```

### 37.1. Test 1: happy path

- Emit E1, E2, E3.
- Source completes nếu đây là bounded batch.
- Projection chứa E1, E2, E3 đúng version.
- Checkpoint ở E3.
- `StepVerifier` thấy đúng outcomes và complete.
- Không còn active cursor/session lease.

### 37.2. Test 2: lỗi sau E2

- Source emits E1, E2; E3 gây I/O error.
- Downstream không báo toàn batch success.
- Checkpoint tối đa ở event đã được áp dụng bền.
- Restart phải xử lý E3 và không double-apply E1/E2.

### 37.3. Test 3: cancel giữa E2 và ACK

- E2 đã được nhận nhưng downstream write chưa ACK.
- HTTP/worker cancel.
- Không tự XACK/checkpoint E2.
- Recovery consumer tìm thấy pending E2.
- Replay E2 với cùng operation ID.
- Final read model có đúng một logical effect.

### 37.4. Test 4: response của projection bị drop

- Store commit E2.
- ACK bị drop, Reactor nhận error.
- Adapter trả UNKNOWN hoặc phát error có metadata operation ID.
- Worker đối soát state/ledger.
- Không lặp một command không idempotent.

### 37.5. Test 5: nguồn gửi sai thứ tự

```text
E3 revision=43 đến trước E2 revision=42
```

Sử dụng revision guard/serialize per aggregate để E2 không overwrite E3. `concatMap` chỉ giữ thứ tự **nhận tại một subscription**, không sửa ordering trong event transport hay nhiều pods.

### 37.6. Test 6: client SSE disconnect

- Browser nhận E1, E2.
- Browser đóng connection.
- Subscription SSE cleanup.
- Worker durable xử lý source events **tiếp tục nếu đã tách độc lập** và không phụ thuộc browser subscriber.
- Không mất nghiệp vụ vì client UI ngừng nghe.

Đây là một quyết định kiến trúc quan trọng: **đừng chạy durable business pipeline chỉ vì có một HTTP/SSE subscriber** nếu sự sống của nó không được phép phụ thuộc client.

## 38. Dấu hiệu quan sát và metrics cho ba kiểu kết thúc

Một ứng dụng nên biết ba outcome theo subscription và một outcome business đặc biệt cho write:

| Metric/event | Nội dung |
| --- | --- |
| `stream_started_total` | Số subscriptions |
| `stream_completed_total` | Hoàn tất bình thường |
| `stream_failed_total` | Lỗi terminal theo category |
| `stream_cancelled_total` | Cancel do client/downstream |
| `stream_duration_seconds` | Thời gian mỗi subscription |
| `stream_requested_total` | Demand do downstream |
| `stream_in_flight` | Fetch/write requests đang xử lý |
| `stream_queue_depth` | Buffer/queue hiện hành |
| `resource_cleanup_failure_total` | Lỗi close/abort |
| `retry_attempts_total` | Retry per source/operation |
| `write_unknown_total` | Write results chưa xác minh |
| `event_redelivery_total` | Message phát lại |
| `checkpoint_lag` | Source offset vs durable sink offset |
| `driver_cursor_active` | Cursor/session leases theo driver |
| `tenant_access_denied_total` | Request/cursor trái quyền |

### 38.1. Vị trí `doFinally` quyết định metrics

```java
Flux<T> source = underlying
    .doFinally(signal -> sourceMetrics.record(signal));

Flux<T> response = source.take(10)
    .doFinally(signal -> apiMetrics.record(signal));
```

Trong kịch bản `take(10)`, API có thể complete nhưng underlying bị cancel. Không gộp hai metrics và kết luận “driver có lỗi” chỉ vì thấy cancel.

### 38.2. Không dùng per-user IDs làm metric label

User ID, operation ID, document key, Redis stream ID thường có cardinality lớn và có thể nhạy cảm. Đặt chúng trong structured logs/traces có kiểm soát quyền, còn metrics aggregate theo operation type, store, outcome/error class, tenant tier.

### 38.3. Metrics không thay correctness test

Zero error rate không chứng minh không mất dữ liệu nếu `onErrorContinue` đang drop mọi item lỗi. Cần reconciliation metrics và business invariants, chẳng hạn source event count vs processed distinct IDs, orphan records, duplicate side effects.

## 39. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Test chỉ `expectNext` mà không terminal | Không biết complete/error/treo | `verifyComplete`/`expectError`/`thenCancel` |
| Dùng `verifyComplete` cho infinite stream | Test treo | Assert N items rồi `thenCancel` |
| `Thread.sleep` để chờ retry | CI flake/chạy chậm | Virtual time/TestPublisher |
| Tạo timed publisher trước virtual time supplier | Scheduler thật bị capture | Tạo publisher trong lambda |
| Timeout = rollback | Double-write sau retry | OperationId/UNKNOWN/reconcile |
| `onErrorResume(e -> empty())` mọi lỗi | Timeout giả thành NotFound | Filter theo loại lỗi và policy |
| Retry `$inc`/`INCR`/counter vô điều kiện | Double effects | Idempotency protocol |
| Resubscribe cold write không chủ ý | Mutation chạy lại | Tách command intent/caching có contract |
| `retry` Flux đã phát partial items | Duplicate onNext | Cursor/checkpoint/idempotent consumer |
| Dùng `flatMap` parallel trong Mongo tx | Client session races | Serialize transaction operations |
| Gọi `subscribe()` nội bộ rồi trả empty | Transaction/context/cleanup tách khỏi caller | Return composed publisher |
| `block()` trên event-loop | Thread starvation/deadlock | Reactive composition hoặc boundedElastic cho blocking |
| Dùng `collectList()` cho hàng triệu rows | OOM | Bounded batch/backpressure |
| `doOnComplete` để cleanup mọi trường hợp | Leak khi error/cancel | `usingWhen`/`doFinally` phù hợp |
| Close resource ngay sau tạo Flux | Đóng trước subscribe | Defer/usingWhen |
| Cho rằng cancel đóng pool singleton | Phá các requests khác | Release lease/session, giữ pool |
| `doOnError` mà tưởng recover | Error vẫn propagated | Recovery operator rõ |
| `onErrorContinue` để “chạy hết” | Mất records khó nhìn thấy | Quarantine/batch outcome rõ |
| Test fake error trước khi gửi write | Không cover lost ACK | Fault injection sau commit |
| Acknowledge Redis Stream trước sink commit | Message loss khi crash | Durable sink rồi XACK |
| Dùng Redis Pub/Sub như durable event log | Mất events khi offline | Redis Streams/outbox đúng contract |
| Bridge Cassandra CompletionStage rồi hứa demand-aware | Fetch quá nhiều pages | Chỉ fetch page theo nhu cầu/budget |
| Trộn Java Flow.Publisher và Reactive Streams | Type/API mismatch | Adapter/correct driver namespace |
| Retry Neo4j callback có external side effect | Email/Kafka gửi trùng | Outbox/idempotent dispatch |
| Ngầm dùng ThreadLocal tenant | Cross-tenant leak | Reactor Context/auth principal |
| HTTP subscriber sở hữu durable worker | User disconnect làm mất nghiệp vụ | Worker độc lập/queue durable |

## 40. Bài tập tự luyện

### A. Phân biệt complete, error và cancel

Viết ba `Flux`:

1. `Flux.just("A", "B")`.
2. `Flux.concat(Flux.just("A"), Flux.error(...))`.
3. `Flux.never()`.

Dùng `StepVerifier` xác nhận kết thúc từng loại, đồng thời dùng `doFinally` ghi `SignalType`.

**Gợi ý:** Complete/Error là terminal downstream; Cancel là lệnh subscriber gửi upstream.

### B. Kiểm tra backpressure với request(0) ban đầu

Viết `Flux.range(1, 5)` và `StepVerifier.create(source, 0)`, lần lượt request 1, 2 và 2 items. Chứng minh không phát item trước demand.

**Gợi ý:** `thenRequest` và `expectNext`.

### C. Test retry hai lần bằng virtual time

Tạo `Mono.defer` lỗi IOException hai lần đầu, lần ba trả “ready”; dùng `Retry.fixedDelay` 5 giây và virtual time.

**Gợi ý:** Test cần 3 subscriptions, nhưng không chờ 10 giây thật. Không retry IllegalArgumentException.

### D. Stream phát một phần rồi lỗi

`Flux` phát A, B rồi IOException. Bọc `retry(1)` và ghi dữ liệu subscriber nhận được.

**Gợi ý:** A, B có thể bị phát lại; soạn một idempotent sink/offset strategy thay vì dùng `distinct` unbounded.

### E. Kiểm tra cleanup của cursor

Viết một fake `CursorLease` có `closeAsync`; tạo `Flux.usingWhen`, test complete, error, cancel.

**Gợi ý:** Mỗi đường phải release resource; cleanup failure cần test riêng.

### F. Redis Streams message đã nhận nhưng chưa XACK

Khi subscriber cancel ở giữa việc ghi projection, E42 nằm ở pending. Thiết kế consumer recovery và integration test.

**Gợi ý:** Đừng XACK trước durable sink ACK; dùng idempotency key E42.

### G. MongoDB transaction chạy đồng thời

Một service dùng `events.flatMap(writeMongo, 16)` trong cùng client session transaction; xảy ra race.

**Gợi ý:** Serialize operations trong cùng transaction; test trên Mongo replica set và xác minh commit/rollback.

### H. Neo4j managed reactive retry trùng records

Lần đầu emit A,B rồi transient failure; lần sau emit A,B,C. Thiết kế export sink không double count.

**Gợi ý:** Không giả định callback retry vô hình đối với downstream values; dùng source ID/revision.

### I. Cassandra async paging và cancel

Adapter tự động `fetchNextPage` trước khi subscriber cần. Dữ liệu có 1 triệu rows, subscriber chỉ lấy 10.

**Gợi ý:** Test số fetchPage requests, giới hạn in-flight và stopped-on-cancel, không chỉ kiểm tra 10 rows đúng.

### J. Timeout sau commit

MongoDB `$inc` hoặc Redis `INCR` đã commit, client thấy timeout. Viết trạng thái domain nào phù hợp và làm sao không double effect.

**Gợi ý:** UNKNOWN, operation ID, ledger/protocol idempotency; không trả NotApplied.

### K. SSE disconnect

User đóng trình duyệt khi đang nhận event. Luồng hiển thị bị cancel nhưng durable projector không được dừng.

**Gợi ý:** Tách worker bền khỏi subscription của HTTP client, test qua network thật.

### L. Context tenant qua scheduler

Hai users tenant-A/tenant-B đồng thời gọi API; code dùng mutable static ThreadLocal/field.

**Gợi ý:** Dùng auth principal + Reactor Context và đưa tenant vào storage query, test chéo tenant.

### M. Graceful shutdown của consumer

Worker nhận SIGTERM khi còn 30 messages in-flight.

**Gợi ý:** Ngừng nhận mới, drain bounded theo deadline, checkpoint đã commit, release session/connection, redeliver unfinished operations idempotently.

### N. Lỗi cleanup che mất lỗi xử lý

Flux thất bại vì network, close resource lại lỗi. API chỉ báo “close failed”.

**Gợi ý:** Giữ root cause/suppressed theo policy và ghi metrics cho cả work failure và cleanup failure.

## 41. Checklist review test reactive NoSQL

### 41.1. Signals và backpressure

- [ ] Test có kỳ vọng terminal hoặc cancel rõ ràng?
- [ ] Có test empty complete khác error?
- [ ] Có test error sau khi đã phát dữ liệu?
- [ ] Có test cancel trước item, sau N items?
- [ ] Có phân biệt upstream cancel với downstream complete của `take(n)`?
- [ ] Có test `request(n)`, demand thấp và prefetch thực?
- [ ] Có giới hạn concurrency, page/batch size và queue?
- [ ] Có tránh collectList trên dữ liệu không giới hạn?
- [ ] Có kiểm soát thứ tự khi dùng flatMap/concatMap?

### 41.2. Test tools và timing

- [ ] Có dùng `StepVerifier` cho operator contract?
- [ ] Có dùng `withVirtualTime` cho timeout/retry timers?
- [ ] Publisher thời gian được tạo **bên trong supplier**?
- [ ] Có dùng `TestPublisher` cho lỗi/complete chủ động?
- [ ] Có dùng `PublisherProbe` khi cần assert fallback/cancel path?
- [ ] Có timeout bounded cho tests không complete tự nhiên?
- [ ] Có hạn chế `Thread.sleep`/flaky timing?
- [ ] Có test hot/shared publisher cùng nhiều subscribers?

### 41.3. Error, timeout, retry và side effects

- [ ] Phân loại đúng invalid input/permission/timeout/unknown commit?
- [ ] Có giữ cause và operation ID trong error mapping?
- [ ] Không dùng empty fallback vô điều kiện khi source lỗi?
- [ ] Có bounded retry/backoff/jitter/deadline và một retry owner?
- [ ] Có test retry exhaustion và non-retryable errors?
- [ ] Có kiểm tra số subscriptions/attempts, không chỉ cuối cùng success?
- [ ] Có bảo vệ `$inc`/`INCR`/counter và create bằng idempotency?
- [ ] Có fault injection **sau khi commit nhưng trước ACK**?
- [ ] Có test partial emissions bị replay sau retry?
- [ ] Checkpoint/ACK chỉ tiến sau durable side effect?
- [ ] Có đối soát UNKNOWN sau cancel/timeout?

### 41.4. Cleanup, transactions và source-specific behavior

- [ ] Resource/session được mở khi subscribe và đóng ở completion/error/cancel?
- [ ] Có test async cleanup failure?
- [ ] Đóng lease chứ không đóng driver pool chung cho mọi request?
- [ ] MongoDB transaction có manager đúng và operations serialized?
- [ ] MongoDB change stream resume tokens được checkpoint đúng?
- [ ] Redis Streams có pending/XACK/redelivery tests?
- [ ] Redis Pub/Sub không được hứa replay/durability?
- [ ] Neo4j reactive namespace/API đúng driver version?
- [ ] Neo4j managed retry có thể phát lại values/callback?
- [ ] Cassandra async paging không bị hiểu nhầm là native backpressure?
- [ ] Reactive transaction không bị nhầm là transaction xuyên mọi NoSQL?
- [ ] HTTP disconnect thực có propagation/cancellation test?
- [ ] Có test shutdown, restart, lease expiry và database failover?

### 41.5. Security, observability và vận hành

- [ ] Tenant/auth được lấy từ principal/context đáng tin?
- [ ] Không lưu mutable tenant trong global ThreadLocal/field?
- [ ] Query/filter truy cập đúng tenant ở mọi page/retry?
- [ ] Metrics phân biệt COMPLETED/ERRORED/CANCELLED?
- [ ] Có metrics in-flight, requested demand, cleanup failure, redelivery?
- [ ] Không ghi PII/operation IDs làm metric labels?
- [ ] Có test dữ liệu bị xóa/revoked khi stream đang chạy?
- [ ] Có test trên topology thực với lỗi network/replica failures?
- [ ] Có báo cáo test nào chỉ unit, test nào đã kiểm chứng storage?

## 42. Ghi nhớ và nguồn tham khảo

**Ghi nhớ:**

- **`onComplete`, `onError` và `cancel` có nghĩa khác nhau.** Cancel không phải tín hiệu terminal downstream đối xứng với hai tín hiệu kia.
- **Dữ liệu đã emit trước lỗi không tự bị thu hồi.** Retry/resubscribe có thể phát lại prefix của stream và gây duplicate side effects.
- **StepVerifier giúp kiểm tra tín hiệu, demand và hủy**, TestPublisher chủ động phát events, PublisherProbe kiểm tra nhánh subscription và virtual time kiểm tra timer không đợi thật.
- **Timeout ở Reactor thường cancel upstream**, nhưng **cancel không chứng minh database đã rollback** lệnh ghi đã gửi.
- **Resource lifecycle phải gắn với subscription**, thường bằng `usingWhen` cho async resource/transaction cleanup.
- **Backpressure là hợp đồng downstream demand**, không tự giới hạn mọi driver prefetch, network buffer hoặc hot source.
- **Retry phải phù hợp idempotency của command**; một Mono nhỏ không có nghĩa write đã chỉ chạy một lần.
- **MongoDB reactive transaction cần transaction manager và thao tác tuần tự**, Redis Streams cần ACK sau durable work, Neo4j managed reactive retry có thể phát lại records, Cassandra async bridge cần paging/backpressure adapter.
- **Checkpoint/resume token không được đi trước durable sink ACK**; khi retry, dedupe business effect bằng operation IDs/revision.
- **Reactive transaction không phải transaction phân tán giữa MongoDB, Redis, Cassandra và Neo4j.**
- **Không đồng nhất successful StepVerifier unit test với đảm bảo production.** Phải có integration/chaos tests ở đúng topology, đặc biệt lỗi sau commit, cancellation và consumer restart.

**Tài liệu đối chiếu:**

- [Project Reactor — Reference: Testing with StepVerifier, virtual time, TestPublisher và PublisherProbe](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Project Reactor — Reference: Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
- [Project Reactor — Reference: Programmatically creating a sequence / cancellation](https://projectreactor.io/docs/core/release/reference/coreFeatures/programmatically-creating-sequence.html)
- [Project Reactor — Reference: Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)
- [Project Reactor — Flux API: usingWhen, doFinally](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [Spring Data MongoDB — Sessions and Transactions (Reactive)](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html)
- [Spring Data MongoDB — ReactiveMongoTemplate](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-api.html)
- [Spring Data Redis — Reactive Redis Support](https://docs.spring.io/spring-data/redis/reference/redis/reactive.html)
- [Spring Data Redis — Redis Streams](https://docs.spring.io/spring-data/redis/reference/redis/redis-streams.html)
- [Neo4j Java Driver — Reactive Streams](https://neo4j.com/docs/java-manual/current/reactive/)
- [Neo4j Java Driver — ReactiveSession API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/reactivestreams/ReactiveSession.html)
- [Apache Cassandra Java Driver 4.x — Async API and paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Reactive Streams JVM Specification](https://www.reactive-streams.org/)

Đối với các API Java có overload hoặc package thay đổi theo phiên bản, cần kiểm chứng code snippets với **dependency BOM, driver và database version đang triển khai**. Việc chạy unit/integration tests thực tế, đảm bảo transaction semantics và Content QA chuyên sâu thuộc các giai đoạn kiểm chứng tiếp theo, không được suy diễn là đã hoàn tất chỉ từ bước viết Knowledge.
