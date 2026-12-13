# Reactive Publisher và khi nào cần công cụ kiểm thử reactive chuyên dụng

## 1. Tại sao `verify(...)` của Mockito chưa đủ để kiểm thử reactive?

Trong ứng dụng Java dùng Reactor hoặc Spring WebFlux, một service thường không trả ngay một giá trị đã tính xong. Thay vào đó nó trả về **Publisher**: một mô tả nguồn dữ liệu và các tín hiệu sẽ xuất hiện khi có subscriber. Với Project Reactor, hai kiểu phổ biến là `Mono<T>` (tối đa một phần tử) và `Flux<T>` (từ không đến nhiều phần tử).

Ví dụ một cổng kiểm tra rủi ro:

```java
interface RiskScorePort {
    Mono<RiskScore> scoreFor(String requestId, long amountVnd);
}
```

Ta có thể stub cổng bằng Mockito:

```java
when(riskScorePort.scoreFor("REQ-7", 100_000L))
        .thenReturn(Mono.just(new RiskScore(20)));
```

Nhưng **stub này không chứng minh** publisher của service sẽ phát một kết quả đúng, phát lỗi đúng, hoàn tất hay bị hủy đúng cách. Và câu:

```java
verify(riskScorePort).scoreFor("REQ-7", 100_000L);
```

chỉ chứng minh đã có **lời gọi Java** trên mock, không chứng minh subscriber nhận được tín hiệu `onNext`, `onError` hay `onComplete`. Điều này đặc biệt quan trọng khi service dùng `map`, `flatMap`, `filter`, `timeout`, `retry` hoặc chạy trên scheduler khác.

**Cách kết hợp đúng hai công cụ:** Mockito dùng để **cô lập collaborator và điều khiển publisher mà collaborator trả về**; một công cụ reactive chuyên dụng như **Reactor Test `StepVerifier`** dùng để **đăng ký subscriber, điều khiển nhu cầu nhận dữ liệu và kiểm tra chuỗi tín hiệu** của publisher do SUT tạo ra.

Bài này thuộc chương **Bất đồng bộ và đa luồng** của module thực hành test double và Mockito. Mục tiêu không chỉ là cho một mock trả `Mono.just(...)`, mà còn phân biệt được *lời gọi phương thức* với *chuỗi tín hiệu bất đồng bộ* và chọn đúng cấp độ kiểm thử.

## 2. Hiểu hợp đồng của một reactive Publisher

Theo mô hình Reactive Streams, một publisher cung cấp dữ liệu thông qua subscriber và subscription. Các tín hiệu quan trọng:

| Tín hiệu/thao tác | Ý nghĩa | Câu hỏi test thường đặt ra |
| --- | --- | --- |
| `onSubscribe(subscription)` | Subscriber nhận quyền yêu cầu phần tử và hủy | Test đã thật sự subscribe chưa? |
| `request(n)` | Subscriber yêu cầu tối đa `n` phần tử bổ sung | Nguồn có tuân thủ backpressure không? |
| `onNext(value)` | Phát một giá trị, không được phát `null` | Giá trị và thứ tự có đúng không? |
| `onError(error)` | Kết thúc bằng lỗi | Loại/thông điệp lỗi có đúng không? |
| `onComplete()` | Kết thúc bình thường | Stream có hoàn tất đúng lúc không? |
| `cancel()` | Subscriber hủy subscription | Nguồn có dừng hoặc giải phóng tài nguyên khi hủy không? |

Một publisher hợp lệ không phát tiếp `onNext` sau tín hiệu kết thúc; `onError` và `onComplete` là hai kết thúc loại trừ nhau. `Mono<T>` có tối đa một `onNext`, trong khi `Flux<T>` có thể có nhiều phần tử.

```mermaid
flowchart TD
    A["Tạo Publisher: xây pipeline"] --> B["Subscriber đăng ký subscribe"]
    B --> C["onSubscribe + request(n)"]
    C --> D{"Nguồn phát tín hiệu"}
    D -->|0..n giá trị| E["onNext(value)"]
    E --> D
    D -->|Thành công| F["onComplete"]
    D -->|Thất bại| G["onError(error)"]
    C -->|Subscriber hủy| H["cancel"]
```

**Quan trọng:** Việc tạo biến `Mono<Decision> result = service.decide(...)` thường mới tạo pipeline; nó **chưa phải bằng chứng** pipeline đã chạy. Các publisher *cold* thường bắt đầu công việc khi có subscription. Ngược lại, publisher *hot* có thể phát dữ liệu không phụ thuộc vào từng subscriber.

### 2.1. Cold và hot không giống nhau

- **Cold publisher:** Mỗi subscriber thường nhận một lần thực thi/chuỗi dữ liệu riêng. Ví dụ `Mono.defer(...)` hoặc `Flux.fromIterable(...)`; đăng ký hai lần có thể kích hoạt công việc hai lần.
- **Hot publisher:** Dòng dữ liệu có thể được chia sẻ giữa nhiều subscriber; người đăng ký muộn có thể bỏ lỡ tín hiệu tùy loại source, cấu hình replay/buffer và thời điểm đăng ký.
- **Không phải mọi `Mono` đều lazy theo cùng một cách:** `Mono.just(value)` nắm giá trị đã được tạo **ngay lúc assembly**, còn `Mono.defer(supplier)` chỉ chạy supplier khi subscriber đăng ký.

Vì thế test phải xác định *khi nào* SUT gọi collaborator. Nếu SUT gọi `port.fetch()` trước khi tạo `Mono.defer(...)`, lời gọi có thể xảy ra ngay lúc assembly; nếu đặt nó **bên trong** `defer` thì lời gọi dời đến subscription. Đừng suy luận từ kiểu trả về `Mono` rằng mọi thao tác Java bên trong method đều luôn bất đồng bộ/lazy.

## 3. Ranh giới của Mockito so với Reactor Test

| Điều muốn kiểm tra | Mockito | Reactor Test `StepVerifier` |
| --- | --- | --- |
| Cổng được hỏi với đúng request ID và số tiền | `verify(port).scoreFor(id, amount)` | Không phải nhiệm vụ chính |
| Giả lập cổng trả kết quả | `when(...).thenReturn(Mono.just(...))` | Không cần nếu đang kiểm thử SUT |
| Giả lập cổng trả lỗi | `thenReturn(Mono.error(...))` | Đọc tín hiệu lỗi của pipeline |
| Publisher phát đúng giá trị | Một `verify(...)` đơn lẻ **không đủ** | `expectNext(...)`, `assertNext(...)` |
| Publisher kết thúc bình thường | Không tự xác minh | `verifyComplete()` |
| Publisher kết thúc bằng lỗi | Không tự xác minh | `expectError(...)` / `expectErrorMatches(...)` |
| Thứ tự nhiều `onNext` | `InOrder` chỉ kiểm tra lời gọi mock, không phải tín hiệu | `expectNext(...)` theo thứ tự |
| Backpressure/demand | Không kiểm tra đầy đủ qua mock đơn giản | `thenRequest(...)`, initial request bằng 0 |
| Hủy subscription | `verify(...)` không thay cho cancellation test | `thenCancel()`, kết hợp `doOnCancel(...)` |
| Thời gian ảo | `Mockito.timeout(...)` không tăng tốc scheduler | `StepVerifier.withVirtualTime(...)` |

**Quy tắc chọn công cụ:** Mockito trả lời “collaborator được gọi thế nào?”, còn công cụ reactive trả lời “subscriber thật sự quan sát được chuỗi tín hiệu gì?”. Khi cả hai đều là một phần hợp đồng, hãy dùng **cả hai**, nhưng tránh verify mọi implementation detail.

## 4. Chuẩn bị dependencies cho ví dụ

Ví dụ minh họa dùng **Java 17, JUnit Jupiter, Mockito 5 và Project Reactor 3.x**:

```text
Production:
  io.projectreactor:reactor-core

Test:
  io.projectreactor:reactor-test
  org.junit.jupiter:junit-jupiter
  org.mockito:mockito-core
  org.mockito:mockito-junit-jupiter
```

Nếu dùng Spring WebFlux, `reactor-core` thường đã được đưa vào qua starter; nhưng `reactor-test` vẫn cần nằm trên test classpath. Dự án nên quản lý phiên bản tương thích qua BOM/dependency management; không tùy ý kết hợp các version Reactor và Spring không tương thích.

Trong JUnit Jupiter, `@ExtendWith(MockitoExtension.class)` quản lý trường `@Mock`. `StepVerifier` đến từ `reactor.test.StepVerifier`, không phải từ Mockito.

## 5. Ví dụ nghiệp vụ: quyết định duyệt dựa trên điểm rủi ro

Giả sử hệ thống có quy tắc minh họa:

- `requestId` phải có nội dung; `amountVnd` phải dương.
- Cổng `RiskScorePort` trả về publisher chứa `RiskScore` trong khoảng 0–100.
- Điểm 0–30: `APPROVED`; 31–70: `MANUAL_REVIEW`; 71–100: `REJECTED`.
- Cổng phát `Mono.empty()` được coi là thiếu dữ liệu và trở thành lỗi `IllegalStateException`.
- Nếu cổng phát `onError`, service truyền lỗi đến subscriber thay vì âm thầm trả quyết định duyệt.
- **Chỉ khi có subscriber**, service mới kiểm tra đầu vào và gọi cổng. Đây là lựa chọn thiết kế có chủ đích để bài học quan sát tính lazy.

Những ngưỡng điểm này chỉ là dữ liệu giả định phục vụ bài học, không phải chính sách quyết định tín dụng/thanh toán thực tế.

### 5.1. Record điểm rủi ro

Đặt file `src/main/java/com/example/risk/RiskScore.java`:

```java
package com.example.risk;

public record RiskScore(int value) {
    public RiskScore {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Risk score must be 0..100");
        }
    }
}
```

### 5.2. Port và kết quả miền

Mỗi khai báo `public` nằm trong một file Java cùng tên thuộc package `com.example.risk`.

```java
// RiskScorePort.java
package com.example.risk;

import reactor.core.publisher.Mono;

public interface RiskScorePort {
    Mono<RiskScore> scoreFor(String requestId, long amountVnd);
}
```

```java
// ReviewDecision.java
package com.example.risk;

public enum ReviewDecision {
    APPROVED,
    MANUAL_REVIEW,
    REJECTED
}
```

Port trả về `Mono<RiskScore>` thay vì object đồng bộ. Adapter thực của cổng có thể dùng HTTP/WebClient, gRPC wrapper hoặc nguồn sự kiện khác; unit test không cần mở những kết nối đó.

### 5.3. SUT thực thi logic bằng Reactor operators

Đặt `src/main/java/com/example/risk/ReviewDecisionService.java`:

```java
package com.example.risk;

import java.util.Objects;

import reactor.core.publisher.Mono;

public final class ReviewDecisionService {
    private final RiskScorePort riskScorePort;

    public ReviewDecisionService(RiskScorePort riskScorePort) {
        this.riskScorePort =
                Objects.requireNonNull(riskScorePort, "riskScorePort");
    }

    public Mono<ReviewDecision> decide(String requestId, long amountVnd) {
        // defer: gọi port và kiểm tra dữ liệu tại thời điểm subscription.
        return Mono.defer(() -> {
            if (requestId == null || requestId.isBlank()
                    || amountVnd <= 0) {
                return Mono.error(
                        new IllegalArgumentException("Invalid risk request"));
            }

            return riskScorePort.scoreFor(requestId, amountVnd)
                    .switchIfEmpty(Mono.error(
                            new IllegalStateException("Risk score is missing")))
                    .map(score -> {
                        if (score.value() <= 30) {
                            return ReviewDecision.APPROVED;
                        }
                        if (score.value() <= 70) {
                            return ReviewDecision.MANUAL_REVIEW;
                        }
                        return ReviewDecision.REJECTED;
                    });
        });
    }
}
```

Phân tích từng operator:

| API | Vai trò trong SUT | Điều test cần kiểm tra |
| --- | --- | --- |
| `Mono.defer(...)` | Hoãn chạy supplier tới lúc subscription | Không gọi port chỉ vì tạo publisher |
| `Mono.error(...)` | Biến đầu vào sai thành **error signal** | `expectError(IllegalArgumentException.class)` |
| `riskScorePort.scoreFor(...)` | Lấy Publisher từ collaborator | Mockito stub dữ liệu, verify lời gọi nếu cần |
| `switchIfEmpty(...)` | Không chấp nhận stream rỗng | `Mono.empty()` phải thành lỗi được mô tả |
| `map(...)` | Chuyển `RiskScore` thành `ReviewDecision` | `expectNext(...)` với quyết định đúng |

Chú ý: `Mono.error(...)` **không giống** ném exception đồng bộ từ `decide(...)`. Người gọi nhận một `Mono`, rồi subscriber mới thấy `onError`. Một `assertThrows(() -> service.decide(...))` thường không kiểm tra đúng hành vi này vì method có thể trả Publisher bình thường mà chưa subscribe.

## 6. Unit test hoàn chỉnh: Mockito và `StepVerifier`

Tạo file `src/test/java/com/example/risk/ReviewDecisionServiceTest.java`:

```java
package com.example.risk;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReviewDecisionServiceTest {
    @Mock RiskScorePort riskScorePort;

    private ReviewDecisionService service;

    @BeforeEach
    void setUp() {
        service = new ReviewDecisionService(riskScorePort);
    }

    @ParameterizedTest(name = "[{index}] score={0} -> {1}")
    @CsvSource({
            "0,APPROVED",
            "30,APPROVED",
            "31,MANUAL_REVIEW",
            "70,MANUAL_REVIEW",
            "71,REJECTED",
            "100,REJECTED"
    })
    void mapsRiskScoreToDecision(
            int score,
            ReviewDecision expected) {

        // Arrange: port trả publisher có đúng dữ liệu kịch bản.
        when(riskScorePort.scoreFor("REQ-7", 100_000L))
                .thenReturn(Mono.just(new RiskScore(score)));

        // Act + Assert: StepVerifier subscribe và kiểm tra từng tín hiệu.
        StepVerifier.create(service.decide("REQ-7", 100_000L))
                .expectNext(expected)
                .verifyComplete();

        // Verification của mock diễn ra SAU khi pipeline kết thúc.
        verify(riskScorePort).scoreFor("REQ-7", 100_000L);
    }

    @Test
    void assemblingPublisherAloneDoesNotCallPort() {
        // Không stub, vì chủ ý KHÔNG subscribe.
        Mono<ReviewDecision> pipeline =
                service.decide("REQ-7", 100_000L);

        verifyNoInteractions(riskScorePort);
        // Việc giữ biến pipeline không làm nó thực thi.
    }

    @Test
    void emptyRiskPublisherBecomesErrorSignal() {
        when(riskScorePort.scoreFor("REQ-8", 200_000L))
                .thenReturn(Mono.empty());

        StepVerifier.create(service.decide("REQ-8", 200_000L))
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && "Risk score is missing".equals(error.getMessage()))
                .verify();
    }

    @Test
    void providerErrorPropagatesAsOnError() {
        when(riskScorePort.scoreFor("REQ-9", 250_000L))
                .thenReturn(Mono.error(
                        new IllegalStateException("Provider offline")));

        StepVerifier.create(service.decide("REQ-9", 250_000L))
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && "Provider offline".equals(error.getMessage()))
                .verify();
    }

    @Test
    void invalidInputFailsOnSubscriptionWithoutCallingPort() {
        StepVerifier.create(service.decide(" ", 100_000L))
                .expectError(IllegalArgumentException.class)
                .verify();

        verifyNoInteractions(riskScorePort);
    }

    @Test
    void resubscribingColdPipelineCallsPortAgain() {
        when(riskScorePort.scoreFor("REQ-10", 100_000L))
                .thenReturn(Mono.just(new RiskScore(20)));

        Mono<ReviewDecision> pipeline =
                service.decide("REQ-10", 100_000L);

        StepVerifier.create(pipeline)
                .expectNext(ReviewDecision.APPROVED)
                .verifyComplete();
        StepVerifier.create(pipeline)
                .expectNext(ReviewDecision.APPROVED)
                .verifyComplete();

        verify(riskScorePort, org.mockito.Mockito.times(2))
                .scoreFor("REQ-10", 100_000L);
    }
}
```

Giải thích kết quả:

1. Mỗi lượt `@ParameterizedTest` tự cấu hình mock theo điểm đầu vào; `MockitoExtension` quản lý các mock cho từng lượt.
2. `StepVerifier.create(...)` **subscribe**, nên `Mono.defer(...)` trong SUT mới chạy, gọi port và biến đổi dữ liệu.
3. `expectNext(expected)` kiểm tra giá trị tới subscriber, còn `verifyComplete()` yêu cầu publisher **kết thúc bình thường** và không phát thêm giá trị.
4. `verify(riskScorePort)` chỉ kiểm tra port nhận đúng request ID/số tiền; nó không thay thế các assertion về signal.
5. Test `Mono.empty()` và `Mono.error(...)` kiểm tra **hai nhánh kết thúc lỗi** khác nhau. Cả hai cần `StepVerifier` thay vì chỉ `assertThrows` ở thời điểm tạo pipeline.
6. Test không subscribe xác nhận chính thiết kế `Mono.defer` của SUT. Không stub mock cho test đó, nếu không strict stubs có thể coi cấu hình không được sử dụng là thừa.
7. Test subscribe hai lần cho thấy **publisher cold của ví dụ** chạy supplier hai lần. Đây không phải quy luật áp dụng cho mọi source hot hoặc publisher đã `cache()`.

## 7. Tại sao `assertThrows` và `block()` không phải luôn đủ?

So sánh:

```java
// Thường SAI với API trả Mono: chưa subscribe.
assertThrows(IllegalArgumentException.class,
        () -> service.decide(" ", 100_000L));
```

Ở ví dụ SUT dùng `Mono.defer`, lời gọi method chỉ trả publisher; lỗi phát ra **khi subscribe**. Kiểm tra đúng:

```java
StepVerifier.create(service.decide(" ", 100_000L))
        .expectError(IllegalArgumentException.class)
        .verify();
```

Có thể dùng `block(Duration.ofSeconds(...))` trong một số unit test hoặc điểm biên blocking để đợi `Mono`, nhưng:

- `block()` không mô tả rõ tín hiệu kết thúc hay các bước trung gian.
- Với `Flux` có nhiều phần tử, `blockFirst()`/`blockLast()` có thể bỏ sót phần tử sai hoặc lỗi trong luồng.
- Blocking trong code reactive production hoặc trên non-blocking event-loop có thể gây lỗi/giảm thông lượng.
- Một test chỉ kiểm tra một kết quả bằng `block()` không chứng minh backpressure, cancellation hoặc hành vi dựa trên thời gian.

Vì vậy, khi muốn kiểm tra **hợp đồng chuỗi tín hiệu**, `StepVerifier` diễn đạt ý định rõ và có khả năng bao phủ tình huống phong phú hơn.

## 8. Kiểm thử thời gian với `withVirtualTime` thay vì `Thread.sleep`

Một publisher có thể trì hoãn kết quả, retry sau khoảng chờ hoặc timeout. Test kiểu:

```java
Thread.sleep(2_000);  // Tránh: chậm, dễ flaky, không đồng bộ hóa tín hiệu.
```

không chứng minh chắc chắn sự kiện đã hoàn thành. Đối với operator dùng scheduler Reactor có thể thay thế, `StepVerifier.withVirtualTime(...)` giúp chạy **thời gian ảo** mà không chờ thực tế hàng giờ.

### 8.1. Ví dụ với `Mono.delay`

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofHours(2)).thenReturn("READY"))
    .expectSubscription()
    .expectNoEvent(Duration.ofMinutes(119))
    .thenAwait(Duration.ofMinutes(1))
    .expectNext("READY")
    .verifyComplete();
```

Ý nghĩa: sau subscription, publisher không được phát giá trị trong 119 phút đầu; sau thêm 1 phút thời gian ảo, phải phát `"READY"` rồi hoàn tất. Không ngủ hai giờ thật.

### 8.2. Kiểm thử thời gian ảo khi dependency là Mockito mock

Ta có thể cấu hình Answer trả một publisher tạo **khi mock thực sự được gọi**:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

when(riskScorePort.scoreFor("REQ-SLOW", 100_000L))
        .thenAnswer(invocation ->
                Mono.delay(Duration.ofHours(2))
                    .map(tick -> new RiskScore(20)));

StepVerifier.withVirtualTime(() ->
        service.decide("REQ-SLOW", 100_000L))
    .expectSubscription()
    .thenAwait(Duration.ofHours(2))
    .expectNext(ReviewDecision.APPROVED)
    .verifyComplete();

verify(riskScorePort).scoreFor("REQ-SLOW", 100_000L);
```

Đây là **đoạn mở rộng để đặt bên trong class test ở mục 6**, sau khi thêm các import. Vì service dùng `Mono.defer`, khi virtual-time verifier subscribe, nó mới gọi `riskScorePort.scoreFor(...)`. Answer lúc đó mới tạo `Mono.delay(...)`, nên timer dùng scheduler đã được thời gian ảo quản lý.

**Bẫy phổ biến:** Nếu tạo sẵn publisher có timer **trước** lời gọi `withVirtualTime` rồi chỉ trả nó trong supplier, scheduler có thể đã được chốt quá sớm. Hãy để publisher có operator thời gian được tạo **bên trong supplier của `withVirtualTime`** hoặc tại lúc subscription phù hợp.

Thời gian ảo không có nghĩa mọi mã bất đồng bộ đều được tua nhanh: nó chủ yếu tác động đến các scheduler Reactor được thay thế. HTTP thật, `Thread.sleep`, executor riêng, đồng hồ hệ điều hành hay scheduler của thư viện khác không tự động tuân theo thời gian ảo.

## 9. Backpressure: khi cần kiểm tra số lượng phần tử được yêu cầu

Với `Flux` hoặc một `Publisher` phát nhiều phần tử, giá trị cuối đúng chưa chắc nói lên cách dữ liệu được điều tiết. Nếu hợp đồng yêu cầu phát dữ liệu theo demand của subscriber, dùng `thenRequest(...)`:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.just("A", "B", "C"), 0)
        .expectSubscription()
        .thenRequest(1)
        .expectNext("A")
        .thenRequest(2)
        .expectNext("B", "C")
        .verifyComplete();
```

Ở đây `0` là demand ban đầu: subscriber chưa yêu cầu phần tử. Test yêu cầu 1 rồi thêm 2, xác minh thứ tự dữ liệu và việc hoàn tất. Đây là ví dụ đơn giản về semantics Reactive Streams. Với nguồn tùy biến, một bug phát `onNext` vượt demand có thể cần test sâu hơn bằng `TestSubscriber`/`StepVerifier` và công cụ kiểm tra tuân thủ Reactive Streams, tùy Reactor version và yêu cầu.

**Không dùng Mockito `verify(publisher).subscribe(...)` như phép thay thế.** Một lời gọi `subscribe` không tự chứng minh source tôn trọng `request(n)` hoặc không vi phạm quy tắc tín hiệu.

## 10. Cancellation: test ngừng đăng ký thay vì chờ mãi

Một publisher có thể không bao giờ hoàn tất, hoặc người dùng chỉ cần vài phần tử đầu. Khi đó kết thúc test bằng `verifyComplete()` sẽ bị treo hoặc timeout. `StepVerifier` có API `thenCancel()`:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofHours(1))
            .doOnCancel(() -> cancelled.set(true)))
    .expectSubscription()
    .thenAwait(Duration.ofHours(1))
    .expectNext(0L)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
```

`assertTrue` trong đoạn này cần import `org.junit.jupiter.api.Assertions.assertTrue` khi đặt vào test class. Test xác minh subscriber chủ động hủy sau phần tử đầu tiên và callback hủy của pipeline được thực thi; không bắt một luồng vô hạn phải tự `onComplete`.

Một số trường hợp cancellation cần kiểm tra adapter có thực sự đóng kết nối hoặc giải phóng resource; điều đó không được đảm bảo chỉ bằng `doOnCancel(...)` trên một Flux giả. Khi tài nguyên thật liên quan, cần integration test đúng tầng.

## 11. Khi nào dùng `TestPublisher` và công cụ reactive chuyên dụng khác?

`StepVerifier` phù hợp để kiểm tra **dữ liệu đi ra** của publisher. Khi bài test cần điều khiển chính xác **thời điểm dữ liệu đi vào** pipeline, Reactor Test còn có `TestPublisher`.

Ví dụ giả sử SUT nhận một `Flux<String>` từ upstream và chuyển chữ hoa:

```java
import reactor.test.publisher.TestPublisher;
import reactor.test.StepVerifier;

TestPublisher<String> upstream = TestPublisher.create();

StepVerifier.create(upstream.flux().map(String::toUpperCase))
        .then(() -> upstream.next("a", "b").complete())
        .expectNext("A", "B")
        .verifyComplete();
```

Trong ví dụ, `then(...)` chạy sau khi verifier đã subscribe; test chủ động phát hai giá trị rồi hoàn tất nguồn. Dùng `TestPublisher` khi cần thử nhiều lượt phát, lỗi giữa chừng, hoàn tất đột ngột hoặc kiểm soát việc phát dữ liệu trước/sau subscription. Reactor cũng cung cấp chế độ `TestPublisher` để chủ động thử các nguồn không tuân thủ một số quy tắc; chỉ dùng các khả năng đó khi đang kiểm tra khả năng phòng vệ trước publisher bị lỗi, không coi nó là hành vi nguồn hợp lệ mặc định.

Các công cụ nên chọn theo tầng và thư viện:

| Nhu cầu | Công cụ ưu tiên | Lưu ý |
| --- | --- | --- |
| Stub collaborator trả `Mono/Flux` | Mockito `thenReturn(Mono/Flux)` hoặc `thenAnswer` | Tạo đầu vào gián tiếp; không assert tín hiệu |
| Assert `onNext`/`onError`/`onComplete` của Reactor | `StepVerifier` | Subscriber kiểm thử thực sự |
| Test timer, retry/backoff dùng Reactor schedulers | `StepVerifier.withVirtualTime` | Tạo operator có timer trong supplier phù hợp |
| Kiểm tra demand và cancellation | `StepVerifier.thenRequest/thenCancel` | Không được suy luận chỉ từ `verify(mock)` |
| Chủ động đẩy tín hiệu vào upstream | `reactor.test.publisher.TestPublisher` | Điều khiển emission khi test đã subscribe |
| Kiểm tra HTTP routing, status, JSON của Spring WebFlux | `WebTestClient` | Test tầng HTTP; không thay unit test operator |
| Kiểm tra WebClient adapter với server giả lập | MockWebServer/WireMock hoặc mock server tương thích | Test cấu trúc HTTP/transport, tránh gọi API thật |
| Thư viện reactive khác Reactor | Công cụ test của thư viện đó hoặc bridge tương thích | Không giả định mọi `Publisher` đều là `Mono/Flux` |

`StepVerifier.create(...)` nhận `org.reactivestreams.Publisher` tương thích. `java.util.concurrent.Flow.Publisher` của JDK là một interface khác; cần adapter phù hợp nếu muốn dùng với Reactor Test. `RxJava`, Mutiny và các thư viện khác có công cụ test riêng, dù cùng chia sẻ một số khái niệm reactive.

## 12. Lưu ý đa luồng: lúc nào verify là an toàn?

Với code chạy trên scheduler khác, thời điểm test gọi `Mockito.verify(...)` là quan trọng:

```java
Mono<ReviewDecision> pipeline = service.decide("REQ-7", 100_000L);
// Verify ngay ở đây có thể thất bại vì chưa có subscription.
```

Hoặc:

```java
pipeline.subscribe();     // Có thể trả về trước khi tác vụ async hoàn thành.
verify(riskScorePort).scoreFor("REQ-7", 100_000L);
```

Đoạn thứ hai cũng có thể có race nếu lời gọi port diễn ra trên thread khác sau subscription. Dùng test subscriber/verifier để đồng bộ hóa với tín hiệu đã hoàn tất:

```java
StepVerifier.create(pipeline)
        .expectNext(ReviewDecision.APPROVED)
        .verifyComplete();

verify(riskScorePort).scoreFor("REQ-7", 100_000L);
```

Mẫu này giả định pipeline có **một** đường subscription và cần stub cổng trước đó. Việc chờ publisher kết thúc loại bỏ race cơ bản giữa test và tín hiệu terminal của publisher. Tuy nhiên, nếu SUT cố tình tạo một side effect fire-and-forget không thuộc luồng đã chờ, sự hoàn tất của publisher chính **không tự chứng minh** tác vụ ngoài luồng đã xong. Thiết kế nên nối các side effect cần thiết vào chính pipeline hoặc cung cấp cơ chế đồng bộ hóa quan sát được.

Không nên thao tác stubbing hoặc verification trên **cùng một mock từ nhiều thread không được đồng bộ hóa**. Mockito có hỗ trợ invocation của mock phát sinh ở luồng khác trong nhiều kịch bản, nhưng đừng mặc định mọi thao tác cấu hình mock đang chạy song song đều an toàn. Chuẩn bị stub trước khi Act; verify khi các tác vụ liên quan đã hoàn tất.

### 12.1. Tránh `Thread.sleep(...)` và `Mockito.timeout(...)` bị lạm dụng

- `Thread.sleep(...)` đoán thời gian tác vụ cần chạy, dễ bị flaky trên CI.
- `verify(mock, timeout(1000)).method(...)` chỉ **đợi invocation**, không chứng minh emitter đã phát đúng chuỗi tín hiệu hay đã hoàn tất.
- `StepVerifier` kiểm tra contract tín hiệu; khi cần giới hạn thời gian thực, có thể dùng `expectComplete().verify(Duration.ofSeconds(3))`.
- Nếu phụ thuộc không phản hồi hoặc publisher không bao giờ kết thúc, cân nhắc `thenCancel()` hoặc cấu hình timeout rõ, không để test treo vô hạn.

Ví dụ:

```java
StepVerifier.create(service.decide("REQ-7", 100_000L))
        .expectNext(ReviewDecision.APPROVED)
        .expectComplete()
        .verify(Duration.ofSeconds(3));
```

Phần mở rộng này cần `import java.time.Duration;` và một stub phù hợp trước khi gọi service. Mốc ba giây là **giới hạn an toàn cho test**, không phải mô phỏng chính sách SLA của hệ thống.

## 13. Các lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân | Cách kiểm tra/sửa |
| --- | --- | --- |
| Test chỉ tạo `Mono` rồi kết luận đã chạy | Publisher chưa subscribe | Dùng `StepVerifier.create(...)` |
| `verify(port)` pass nhưng subscriber không nhận gì | Mockito chỉ thấy lời gọi; publisher có thể rỗng hoặc treo | Kiểm tra `expectNext` và terminal signal |
| `assertThrows(() -> service.decide(...))` không bắt lỗi | Lỗi nằm trong `onError`, không ném đồng bộ | `expectError(...)` |
| Test trả `Mono.empty()` nhưng mong `onNext` | Không có dữ liệu từ port | Kiểm tra fallback và hợp đồng empty |
| Tạo `Mono.just(null)` | Reactive Streams không cho `null` trong `onNext` | Dùng `Mono.empty()` hoặc `Mono.error(...)` |
| `verify(...)` thất bại ngẫu nhiên sau `subscribe()` | Tác vụ trên thread khác chưa hoàn thành | Chờ completion qua verifier trước khi verify |
| Test `retry` mất nhiều phút | Dùng thời gian thật | `withVirtualTime` khi scheduler hỗ trợ |
| `withVirtualTime` không tua nhanh | Operator/scheduler tạo quá sớm hoặc dùng executor bên ngoài | Tạo publisher trong supplier; kiểm tra scheduler |
| `verifyComplete()` treo với nguồn vô hạn | Stream không có kết thúc | `thenCancel()` hoặc operator giới hạn hợp đồng |
| Dùng `verifyNoMoreInteractions(...)` khắp nơi | Ràng buộc test vào chi tiết của operator/service | Chỉ verify tương tác thuộc hợp đồng |
| Mock publisher trực tiếp rồi verify `subscribe` | Test không kiểm tra các tín hiệu thật | Để mock cổng trả Publisher thật, dùng `StepVerifier` |
| Subscribe hai lần tạo hai lời gọi port | Pipeline cold với `defer` thực thi lại | Hiểu semantics subscription, tránh double subscription ngoài ý muốn |
| Cấu hình `when(...).thenReturn(...)` mà không subscribe | Stub không được dùng, có thể bị strict stubs báo lỗi | Xóa stub khỏi test chỉ kiểm tra assembly |

## 14. Bài tập thực hành

1. **Phân biệt assembly và subscription.** Với SUT dùng `Mono.defer`, gọi `decide(...)` nhưng không subscribe. Kiểm tra `verifyNoInteractions(riskScorePort)`. Sau đó dùng `StepVerifier` để nhận quyết định và verify port đã được gọi.
2. **Boundary score.** Viết `@ParameterizedTest` với các điểm 30, 31, 70 và 71; stub `Mono.just(new RiskScore(score))` và assert từng `ReviewDecision` bằng `expectNext(...).verifyComplete()`.
3. **Empty khác error.** Stub một lượt `Mono.empty()`, một lượt `Mono.error(new IllegalStateException("offline"))`. Viết hai assertion `StepVerifier` và giải thích vì sao loại exception có thể giống nhưng nguyên nhân khác.
4. **Publisher cold.** Subscribe cùng `Mono` của `service.decide(...)` hai lần, kiểm tra port bị gọi hai lần. Thảo luận điều gì thay đổi nếu pipeline dùng `cache()` hoặc nguồn hot.
5. **Thời gian ảo.** Dùng `Mono.delay(Duration.ofHours(2))` và `StepVerifier.withVirtualTime(...)` để kiểm tra giá trị xuất hiện sau hai giờ ảo mà không sử dụng `Thread.sleep`.
6. **Backpressure.** Với `Flux.just("A", "B", "C")` và initial request 0, yêu cầu 1 rồi 2 phần tử bằng `thenRequest(...)`, assert đúng thứ tự.
7. **Hủy nguồn vô hạn.** Dùng `Flux.interval(...)` và `thenCancel()`; kiểm tra callback `doOnCancel(...)` được gọi. Vì sao không dùng `verifyComplete()`?
8. **Tách test theo tầng.** Nếu một Spring WebFlux controller trả `Mono<ResponseEntity<...>>`, chọn test bằng `StepVerifier` cho logic chuyển đổi và `WebTestClient` cho HTTP status/JSON. Giải thích vì sao chỉ `verify(repository).find...` không đủ.

### Checklist tự đánh giá

- [ ] Tôi hiểu Publisher là luồng tín hiệu có subscription, không chỉ là giá trị trả về đồng bộ.
- [ ] Tôi biết khác nhau giữa việc **tạo pipeline** và **subscribe**.
- [ ] Tôi phân biệt cold/hot publisher, không mặc định mọi `Mono` đều lazy như nhau.
- [ ] Tôi dùng Mockito để stub cổng và chỉ verify tương tác có ý nghĩa.
- [ ] Tôi dùng `StepVerifier` để assert `onNext`, `onError` và `onComplete`.
- [ ] Tôi kiểm tra empty và error signal đúng semantics của SUT.
- [ ] Tôi biết dùng `withVirtualTime` cho operator dựa trên scheduler Reactor.
- [ ] Tôi biết kiểm tra backpressure/cancellation khi hợp đồng yêu cầu.
- [ ] Tôi không dựa vào `Thread.sleep` để đồng bộ hóa test bất đồng bộ.
- [ ] Tôi hiểu khi nào cần `TestPublisher`, `WebTestClient` hoặc HTTP mock server thay vì chỉ Mockito.

**Ghi nhớ:** Mockito có thể giả lập cổng trả `Mono` hoặc `Flux` và xác minh **lời gọi phương thức**, nhưng bản thân điều đó không kiểm chứng **dòng tín hiệu** mà subscriber quan sát. Với logic reactive, dùng `StepVerifier` để điều khiển subscription và assert giá trị, lỗi, hoàn tất; bổ sung `withVirtualTime`, `thenRequest`, `thenCancel` hoặc `TestPublisher` khi thời gian, backpressure và việc phát tín hiệu là một phần hợp đồng. Kết hợp đúng công cụ giúp unit test ổn định, không phụ thuộc vào `Thread.sleep` và không dễ vỡ khi refactor.
