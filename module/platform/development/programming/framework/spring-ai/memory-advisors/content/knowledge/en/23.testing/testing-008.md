# Kiểm thử streaming bằng StepVerifier với hoàn tất, lỗi và hủy

> **Chương:** Kiểm thử  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Mục tiêu:** Kiểm thử đường `ChatClient.stream()`, các chuỗi `Flux` trong Spring AI và phản ứng của bộ nhớ hội thoại (`ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`) khi stream kết thúc bình thường, thất bại hoặc bị hủy. Chú trọng tính nhất quán của lịch sử, quyền riêng tư, chi phí, timeout và khả năng tái lập test.

## 1. Bối cảnh: một câu trả lời có thể dừng theo ba cách

Một gia sư Spring AI phát câu trả lời từng phần khi người học hỏi:

> “Hãy giải thích MessageWindowChatMemory và cho ví dụ Java.”

Với chế độ streaming, `ChatClient` không chờ toàn bộ câu trả lời rồi mới gửi cho UI. Nó trả một `Flux<String>` hoặc `Flux<ChatResponse>`, và mỗi subscription có thể đi qua ba trạng thái kết thúc khác nhau:

1. **Hoàn tất:** các chunk được phát rồi nguồn gửi `onComplete`.
2. **Lỗi:** một số chunk có thể đã phát trước khi `onError` xảy ra.
3. **Hủy:** người dùng đóng tab, HTTP client ngắt kết nối, UI bấm Stop hoặc test tự gửi tín hiệu `cancel`. Không có bảo đảm nhận `onComplete` hay `onError` từ publisher sau khi đã hủy.

Trong ứng dụng có bộ nhớ, ba tình huống đặt ra câu hỏi nghiệp vụ: có lưu câu trả lời dở vào `ChatMemoryRepository` không? Có được coi một lời gọi bị hủy là một lượt hoàn chỉnh không? Một `VectorStore` có thể đã ghi ký ức chưa? Tool call hoặc yêu cầu embedding có thể vẫn đang chạy?

**`StepVerifier`** từ `reactor-test` kiểm tra chính xác chuỗi sự kiện Reactive Streams, thay vì chỉ đợi kết quả cuối hoặc dùng `Thread.sleep()`.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Dùng `StepVerifier` với `Flux<String>`, `Flux<ChatResponse>` và `ChatClient.stream()`.
2. Phân biệt `onNext`, `onComplete`, `onError` và hành động `cancel`.
3. Viết test hoàn tất bằng `verifyComplete()` hoặc `expectComplete().verify(...)`.
4. Viết test lỗi bằng `expectError()`, `expectErrorMatches()`, `expectErrorSatisfies()` và kiểm tra nguyên nhân.
5. Viết test hủy bằng `thenCancel()`, quan sát `doOnCancel` và `doFinally(SignalType.CANCEL)`.
6. Kiểm tra **không còn dữ liệu bị phát sau hủy**, timeout và backpressure ở mức publisher.
7. Dùng `StepVerifier.withVirtualTime` cho các pipeline sử dụng scheduler/time operator thích hợp.
8. Giả lập `ChatModel.stream(Prompt)` để test `ChatClient.stream().content()` mà không gọi provider.
9. Đánh giá ảnh hưởng của complete/error/cancel lên bộ nhớ và việc ghi ký ức ngữ nghĩa.
10. Biết giới hạn của unit test Reactor so với HTTP client disconnect, JDBC, Vector Store và side effects trong production.

## 2. Reactive Streams: thứ tự các tín hiệu quan trọng

Một `Publisher` có hợp đồng cơ bản:

~~~mermaid
stateDiagram-v2
    [*] --> SUBSCRIBED: onSubscribe
    SUBSCRIBED --> EMITTING: request(n), onNext
    EMITTING --> EMITTING: onNext (0..n)
    SUBSCRIBED --> COMPLETED: onComplete
    EMITTING --> COMPLETED: onComplete
    SUBSCRIBED --> FAILED: onError
    EMITTING --> FAILED: onError
    SUBSCRIBED --> CANCELLED: cancel
    EMITTING --> CANCELLED: cancel
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Có ba lưu ý nền tảng:

- **`onNext` không phải chunk bắt buộc có nghĩa hoàn chỉnh.** Một từ hoặc nửa câu vẫn có thể là một phần hợp lệ của stream.
- **`onComplete` và `onError` là các terminal signal từ publisher.** Một publisher chỉ gửi một terminal signal hợp lệ; `cancel` là thao tác của subscriber yêu cầu dừng subscription, **không phải terminal signal thứ ba do publisher gửi**.
- **`cancel` không chứng minh backend đã hủy xong tác vụ bên ngoài.** Provider có thể đã nhận prompt, tool đã có side effect, hoặc kết quả vẫn nằm trong một queue khác.

Ví dụ cùng một request có ba chuỗi hành vi:

~~~text
Thành công:
  onSubscribe -> request -> onNext("Chào") -> onNext(" bạn") -> onComplete

Lỗi:
  onSubscribe -> request -> onNext("Đang...") -> onError(ProviderException)

Hủy:
  onSubscribe -> request -> onNext("Đang...")
              -> subscriber.cancel()
  Không yêu cầu onComplete hoặc onError tiếp theo.
~~~

### 2.1. StepVerifier thực sự làm gì?

`StepVerifier` tạo subscriber kiểm thử, đăng ký với publisher, yêu cầu dữ liệu, so sánh các tín hiệu theo đúng thứ tự rồi báo assertion failure khi không khớp.

| API | Mục đích |
| --- | --- |
| `StepVerifier.create(flux)` | Tạo kịch bản cho Publisher đang có |
| `expectSubscription()` | Chờ `onSubscribe` |
| `expectNext("A")` | Phần tử kế tiếp đúng bằng giá trị đã cho |
| `expectNextMatches(predicate)` | Kiểm tra phần tử kế tiếp theo điều kiện |
| `assertNext(consumer)` | Viết assertion tùy ý với một phần tử |
| `expectNextCount(n)` | Đếm `n` phần tử tiếp theo |
| `expectComplete()` | Kỳ vọng publisher phát `onComplete` |
| `expectError(Class)` | Kỳ vọng publisher phát `onError` thuộc kiểu |
| `expectErrorMatches(predicate)` | Kiểm tra điều kiện lỗi |
| `thenCancel()` | Gửi hủy subscription sau các bước trước |
| `verify()` / `verify(Duration)` | Thực thi kịch bản và chặn cho tới khi kết thúc/timeout |
| `verifyComplete()` / `verifyError(...)` | Viết ngắn kịch bản kết thúc và verify |

**Luôn kết thúc một kịch bản bằng bước xác minh.** Chỉ xây chuỗi `StepVerifier.create(...).expectNext(...)` mà không gọi `verify...` sẽ không có nghĩa test đã chạy.

## 3. Dependencies và môi trường test

Dùng BOM Spring AI/Spring Boot đã thống nhất với phiên bản JDK của ứng dụng. Để viết unit test Reactor:

**Maven:**

~~~xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

**Gradle:**

~~~groovy
testImplementation 'io.projectreactor:reactor-test'
testImplementation 'org.springframework.boot:spring-boot-starter-test'
~~~

Trong một dự án Spring Boot có `spring-boot-dependencies`/BOM phù hợp, tránh tự gắn phiên bản Reactor khác với `reactor-core` hoặc ép các transitive dependency không tương thích.

Ví dụ trong bài dùng:

- JUnit Jupiter (`org.junit.jupiter.api.Test`).
- Reactor `Flux`, `Mono`, `SignalType`.
- `reactor.test.StepVerifier`.
- Mockito khi mock `ChatModel`.
- Các class Spring AI theo dòng API được tham chiếu trong tài liệu chính thức.

**Không cần key LLM, server vector hay database thật** cho những test cấp Flux và test ChatClient với fake model. Các test tích hợp riêng cần backend thử nghiệm và dữ liệu không nhạy cảm.

## 4. Test hoàn tất đơn giản nhất: verifyComplete

Một `Flux.just(...)` kết thúc bình thường sau khi phát hết phần tử.

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class SimpleCompletionTest {

    @Test
    void emitsTwoChunksThenCompletes() {

        Flux<String> chunks =
                Flux.just("Xin", " chào");

        StepVerifier.create(chunks)
                .expectNext("Xin")
                .expectNext(" chào")
                .verifyComplete();
    }
}
~~~

Kịch bản không chỉ kiểm tra hai chuỗi, mà còn kiểm tra publisher gửi **`onComplete`** sau đó. Nếu nguồn treo mãi sau “ chào”, test không thể coi là thành công.

### 4.1. Tại sao phải có timeout?

Theo API `StepVerifier`, `verify()` có thể đợi vô hạn nếu không được cấu hình timeout mặc định và publisher không phát terminal signal. Test CI không nên bị treo vì một nguồn `Flux.never()`.

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class BoundedCompletionTest {

    @Test
    void verifiesCompletionWithinLimit() {

        Flux<String> chunks =
                Flux.just("A", "B");

        StepVerifier.create(chunks)
                .expectNext("A", "B")
                .expectComplete()
                .verify(Duration.ofSeconds(2));
    }
}
~~~

`Duration.ofSeconds(2)` là **giới hạn thời gian test**, không phải SLA mặc định của ChatModel. Không dùng timeout rất nhỏ làm test flaky khi CI bận.

### 4.2. Kiểm tra dữ liệu mà không khóa chính xác chunk boundaries

Provider có thể chia “Xin chào” thành một chunk, hai chunk hoặc nhiều chunk khác nhau. Không nên đặt test tích hợp dựa vào ranh giới ký tự mà provider không cam kết.

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AggregatedContentTest {

    @Test
    void verifiesAssembledMeaningInsteadOfChunkCount() {

        Flux<String> chunks =
                Flux.just("Chat", "Memory", " là bộ nhớ.");

        StepVerifier.create(
                        chunks.reduce(new StringBuilder(),
                                        StringBuilder::append)
                                .map(StringBuilder::toString))
                .assertNext(text ->
                        assertEquals(
                                "ChatMemory là bộ nhớ.",
                                text))
                .verifyComplete();
    }
}
~~~

Với text thường, có thể dùng `collectList()` rồi `String.join(...)`; nhưng không dùng `reduce`/`collectList` trên một stream vô hạn hoặc output chưa được giới hạn dung lượng. Khi test hủy, hãy kiểm tra hủy trực tiếp, không gom toàn bộ stream trước rồi mới hủy.

### 4.3. Test không có kết quả vẫn hoàn tất

~~~java
@Test
void emptyStreamCompletesWithoutContent() {
    StepVerifier.create(Flux.<String>empty())
            .verifyComplete();
}
~~~

**`Flux.empty()` và `Flux.never()` khác nhau**: empty phát `onComplete` ngay; never không phát tín hiệu terminal nào. Đây là ca quan trọng khi backend không có dữ liệu hoặc model bị treo.

## 5. Test lỗi: onError không phải onComplete

Một nhà cung cấp LLM có thể trả lỗi sau khi đã stream một phần phản hồi, hoặc lỗi ngay lúc subscription.

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamErrorTest {

    @Test
    void propagatesFailureAfterPartialText() {

        Flux<String> chunks =
                Flux.concat(
                        Flux.just("Đang giải thích..."),
                        Flux.error(new IllegalStateException(
                                "provider unavailable")));

        StepVerifier.create(chunks)
                .expectNext("Đang giải thích...")
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && "provider unavailable".equals(
                                error.getMessage()))
                .verify(Duration.ofSeconds(2));
    }
}
~~~

Câu trả lời đã phát một phần nhưng **không hoàn tất**; ứng dụng không nên coi phần text trước lỗi là một assistant answer đã được xác minh đầy đủ, trừ khi nghiệp vụ có chính sách lưu partial riêng.

### 5.1. Phân biệt lỗi ở subscribe với lỗi sau onNext

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(
                Flux.<String>error(
                        new IllegalArgumentException("Invalid request")))
        .expectError(IllegalArgumentException.class)
        .verify();
~~~

Đây là lỗi ngay trước khi phát bất kỳ nội dung nào. Dù cùng `onError`, hành vi UI/memory có thể khác với trường hợp đã gửi 200 tokens rồi thất bại.

### 5.2. assert lỗi có cause và thông điệp mà không phụ thuộc stack trace

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

StepVerifier.create(
                Flux.<String>error(
                        new IllegalStateException("rate limited")))
        .expectErrorSatisfies(error -> {
            assertInstanceOf(
                    IllegalStateException.class, error);
            assertEquals("rate limited",
                    error.getMessage());
        })
        .verify();
~~~

Khi provider có exception hierarchy riêng hoặc wrapper `WebClientResponseException`, cần kiểm tra những thuộc tính **ổn định** như HTTP status/retryable code thay vì so khớp toàn bộ stack trace hoặc log message thay đổi giữa các phiên bản.

### 5.3. onErrorResume làm thay đổi hợp đồng

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> recovered =
        Flux.<String>error(new IllegalStateException("model error"))
                .onErrorResume(e ->
                        Flux.just("[Không thể trả lời lúc này]"));

StepVerifier.create(recovered)
        .expectNext("[Không thể trả lời lúc này]")
        .verifyComplete();
~~~

Publisher `recovered` **kết thúc thành công** vì lỗi đã được chuyển thành fallback text. Điều này có thể hợp lý nếu UI cần một thông báo, nhưng không được ghi fallback như một phản hồi mô hình bình thường hoặc che mất metric lỗi.

Với Memory Advisor, hãy kiểm tra fallback ở vị trí nào trong chuỗi: nếu fallback nằm **bên trong** Advisor có nhiệm vụ lưu, Advisor có thể thấy response hoàn tất và lưu thông báo fallback. Nếu fallback nằm ở **sau** toàn bộ ChatClient stream, quyết định lưu có thể khác. Không suy đoán từ việc final Flux đã complete.

## 6. Test hủy: thenCancel và các hook dọn dẹp

**`thenCancel()` là thao tác chủ động của test subscriber**. Nó không chờ publisher gửi `onComplete`. Để kiểm tra cancel, dùng nguồn không tự hoàn tất quá sớm:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamCancellationTest {

    @Test
    void cancellationReachesTheSource() {

        AtomicBoolean cancelled = new AtomicBoolean();

        Flux<String> chunks =
                Flux.concat(
                        Flux.just("Đầu tiên"),
                        Flux.<String>never())
                    .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(chunks)
                .expectNext("Đầu tiên")
                .thenCancel()
                .verify(Duration.ofSeconds(2));

        assertTrue(cancelled.get());
    }
}
~~~

Tại sao không dùng `Flux.just("Đầu tiên")` để test hủy? Nguồn hữu hạn có thể phát `onComplete` ngay sau `onNext`, trước khi test kịp gửi cancel, khiến bài test không kiểm tra trạng thái “còn đang chạy”.

### 6.1. doFinally phân biệt tín hiệu kết thúc

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class FinalSignalTest {

    @Test
    void seesCancellationInsteadOfCompletion() {
        AtomicReference<SignalType> signal =
                new AtomicReference<>();

        Flux<String> chunks =
                Flux.concat(
                        Flux.just("Đang trả lời"),
                        Flux.<String>never())
                    .doFinally(signal::set);

        StepVerifier.create(chunks)
                .expectNext("Đang trả lời")
                .thenCancel()
                .verify(Duration.ofSeconds(2));

        assertEquals(SignalType.CANCEL, signal.get());
    }
}
~~~

`doFinally` có thể được gọi sau khi terminal signal đi xuống downstream; trong hệ có thread/scheduler thật, quan sát hook có thể cần đồng bộ bằng latch/PublisherProbe, không chỉ đọc một biến ngay sau `verify` rồi giả định mọi side effect async đã xong. Ví dụ ở đây chạy đồng bộ để tránh race trong test.

### 6.2. Đừng nhầm doOnCancel với doOnComplete

| Hook | Được gọi khi nào? | Không thể suy ra |
| --- | --- | --- |
| `doOnComplete` | Nguồn phát `onComplete` | User chưa hủy |
| `doOnError` | Nguồn phát `onError` | Đã rollback mọi side effect |
| `doOnCancel` | Subscription bị cancel qua tầng hook | Provider đã dừng tính tiền |
| `doFinally(SignalType.COMPLETE)` | Kết thúc do hoàn tất | Dữ liệu đã commit ở database |
| `doFinally(SignalType.ON_ERROR)` | Kết thúc do lỗi | UI chưa nhận chunk nào |
| `doFinally(SignalType.CANCEL)` | Kết thúc do hủy | Hạ tầng ngoài đã đóng xong |

`doOnCancel` thường phù hợp cho metrics và giải phóng resource. **Tính nhất quán của bộ nhớ** vẫn phải được bảo vệ bằng commit policy độc lập: hook cancel có thể không chạy nếu tiến trình crash hoặc mất kết nối ngoài tầm Reactor.

## 7. Backpressure: request(n) khác cancel

Reactive Streams cho subscriber **yêu cầu số lượng phần tử**. `StepVerifier.create(publisher, initialRequest)` kiểm tra được `request(n)`, nhưng không đồng nghĩa với số token mô hình sẽ sinh.

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.atomic.AtomicLong;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class BackpressureTest {

    @Test
    void requestsChunksInTwoBatches() {
        AtomicLong requested = new AtomicLong();

        Flux<Integer> source =
                Flux.range(1, 3)
                        .doOnRequest(requested::addAndGet);

        StepVerifier.create(source, 0)
                .expectSubscription()
                .thenRequest(1)
                .expectNext(1)
                .thenRequest(2)
                .expectNext(2, 3)
                .verifyComplete();

        assertTrue(requested.get() >= 3);
    }
}
~~~

Từ `request(1)` ở downstream **không thể suy ra** SDK/HTTP provider chỉ tạo đúng một token: các tầng có thể buffer, provider có thể tiếp tục xử lý hoặc không hỗ trợ backpressure ở tầng sinh.

### 7.1. take(1) có thể đánh lừa test completion

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<String> upstream =
        Flux.concat(Flux.just("Phần đầu"),
                    Flux.<String>never());

StepVerifier.create(upstream.take(1))
        .expectNext("Phần đầu")
        .verifyComplete();
~~~

Test **đạt** nhưng `upstream` không hề phát `onComplete`. `take(1)` lấy một phần tử, hủy upstream, **rồi tự hoàn tất downstream**. Nếu dùng `take(1)` để kiểm tra “ChatModel đã hoàn tất” hoặc “Memory Advisor đã ghi final response”, kết luận là sai.

### 7.2. PublisherProbe xác nhận nguồn bị cancel

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

class ProbeCancelTest {

    @Test
    void propagatesCancellationToPendingSource() {
        PublisherProbe<String> pending =
                PublisherProbe.of(Flux.<String>never());

        Flux<String> source = Flux.concat(
                Flux.just("Đang giải thích"),
                pending.flux());

        StepVerifier.create(source)
                .expectNext("Đang giải thích")
                .thenCancel()
                .verify(Duration.ofSeconds(2));

        pending.assertWasSubscribed();
        pending.assertWasCancelled();
    }
}
~~~

`PublisherProbe` chứng minh subscription ở nguồn giả đã bị hủy, không chứng minh provider thật đã dừng tính tiền hoặc tool đã được rollback.

## 8. Dùng virtual time để test thời gian

`StepVerifier.withVirtualTime` thay scheduler của những operator Reactor có hỗ trợ, nên không cần chờ đồng hồ thật với `interval` hoặc `delay`.

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class VirtualTimeChunksTest {

    @Test
    void receivesThreeScheduledChunks() {
        StepVerifier.withVirtualTime(() ->
                        Flux.interval(Duration.ofSeconds(5))
                                .take(3)
                                .map(n -> "chunk-" + n))
                .expectSubscription()
                .thenAwait(Duration.ofSeconds(15))
                .expectNext("chunk-0", "chunk-1", "chunk-2")
                .verifyComplete();
    }
}
~~~

Tạo nguồn `Flux.interval` **bên trong lambda**; nếu tạo bên ngoài, scheduler thật có thể đã được giữ và test không còn dùng virtual time đúng cách.

### 8.1. expectNoEvent phải đến sau expectSubscription

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
                Mono.delay(Duration.ofSeconds(3)))
        .expectSubscription()
        .expectNoEvent(Duration.ofSeconds(2))
        .thenAwait(Duration.ofSeconds(1))
        .expectNext(0L)
        .verifyComplete();
~~~

Nếu bỏ `expectSubscription()`, `expectNoEvent` có thể thất bại vì nhận sự kiện subscription trước khi delay kết thúc.

### 8.2. Timeout operator khác timeout của StepVerifier

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
                Flux.<String>never()
                        .timeout(Duration.ofSeconds(3)))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(3))
        .expectError(TimeoutException.class)
        .verify();
~~~

`timeout(Duration)` **biến nguồn chậm thành `onError(TimeoutException)`**, còn `verify(Duration)` chỉ đặt giới hạn thời gian chờ của test; timeout test không phải tín hiệu lỗi đến từ publisher.

Virtual time **không tăng tốc** HTTP call LLM thật, JDBC, Vector Store, những tác vụ tự dùng `Thread.sleep()` hoặc các scheduler riêng không được thay thế. Với tích hợp thật, dùng fake model, latch hoặc test môi trường riêng.

## 9. Kiểm thử ChatClient.stream() với ChatModel giả

`ChatModel.stream(Prompt)` trả `Flux<ChatResponse>`. `ChatClient.prompt().stream().content()` cung cấp `Flux<String>`. Ta có thể dùng Mockito mock model thay cho một provider có token bill.

### 9.1. Fixture response chunk

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

public final class ChatResponseFixtures {

    private ChatResponseFixtures() {
    }

    public static ChatResponse textChunk(String text) {
        return new ChatResponse(List.of(
                new Generation(new AssistantMessage(text))));
    }
}
~~~

Response giả lập chứa text delta, chưa có usage hoặc finish reason. Với provider thật, từng `ChatResponse` còn có thể mang tool-call deltas, reasoning hoặc metadata.

### 9.2. Test ChatClient hoàn tất

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ChatClientStreamSuccessTest {

    @Test
    void returnsTwoTextChunksAndCompletes() {
        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(Flux.just(
                        ChatResponseFixtures.textChunk("Xin"),
                        ChatResponseFixtures.textChunk(" chào")));

        ChatClient client = ChatClient.builder(model).build();

        StepVerifier.create(
                        client.prompt()
                                .user("Chào")
                                .stream()
                                .content())
                .expectNext("Xin", " chào")
                .expectComplete()
                .verify(Duration.ofSeconds(3));
    }
}
~~~

Đây là **unit test ChatClient không có Memory Advisor**, vì vậy không chứng minh việc ghi/xóa memory.

### 9.3. Test ChatClient nhận lỗi giữa stream

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ChatClientStreamFailureTest {

    @Test
    void propagatesErrorAfterPartialContent() {
        ChatModel model = mock(ChatModel.class);
        RuntimeException failure =
                new IllegalStateException("provider disconnected");

        when(model.stream(any(Prompt.class)))
                .thenReturn(Flux.concat(
                        Flux.just(ChatResponseFixtures
                                .textChunk("Phần đầu")),
                        Flux.error(failure)));

        ChatClient client = ChatClient.builder(model).build();

        StepVerifier.create(
                        client.prompt()
                                .user("Giải thích bộ nhớ")
                                .stream()
                                .content())
                .expectNext("Phần đầu")
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && "provider disconnected".equals(
                                error.getMessage()))
                .verify(Duration.ofSeconds(3));
    }
}
~~~

Một số Advisor/provider có thể wrap exception. Trong test tích hợp, nên kiểm tra error category/outcome đáng tin hơn là so toàn bộ thông điệp của SDK.

### 9.4. Test ChatClient chuyển hủy đến model Flux

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ChatClientStreamCancelTest {

    @Test
    void cancellingClientCancelsFakeModel() {
        AtomicBoolean cancelled = new AtomicBoolean();
        ChatModel model = mock(ChatModel.class);

        Flux<ChatResponse> modelStream =
                Flux.concat(
                        Flux.just(ChatResponseFixtures
                                .textChunk("Đang trả lời")),
                        Flux.<ChatResponse>never())
                    .doOnCancel(() -> cancelled.set(true));

        when(model.stream(any(Prompt.class)))
                .thenReturn(modelStream);

        ChatClient client = ChatClient.builder(model).build();

        StepVerifier.create(
                        client.prompt()
                                .user("Kiểm tra stream")
                                .stream()
                                .content())
                .expectNext("Đang trả lời")
                .thenCancel()
                .verify(Duration.ofSeconds(3));

        assertTrue(cancelled.get());
    }
}
~~~

Kết luận giới hạn ở fake model và pipeline không Advisor. Nếu gắn StreamAdvisor, tool calling hoặc memory, đường cancel cần test lại. Không suy ra HTTP provider thực sự đã ngừng tạo token.

### 9.5. Content, ChatResponse và ChatClientResponse

~~~java
import reactor.core.publisher.Flux;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.model.ChatResponse;

Flux<String> content = client.prompt()
        .user("Câu hỏi").stream().content();

Flux<ChatResponse> responses = client.prompt()
        .user("Câu hỏi").stream().chatResponse();

Flux<ChatClientResponse> advised = client.prompt()
        .user("Câu hỏi").stream().chatClientResponse();
~~~

Ba biến là **ba prompt riêng**, không phải ba view miễn phí của cùng một request đã chạy. Subscribe vào cả ba có thể phát sinh nhiều model calls.

- `content()` thích hợp khi chỉ kiểm tra text chunks.
- `chatResponse()` cần thiết nếu muốn kiểm tra metadata/generation/finish reasons.
- `chatClientResponse()` chứa cả advisor context khi có, phù hợp kiểm thử thông tin được Advisor chuyển tiếp.

Đừng giả định usage hoặc finish reason luôn có ở mọi chunk; một stream bị hủy có thể không bao giờ nhận metadata cuối.

## 10. Cảnh giác với nhiều subscription

Một `Flux` lạnh có thể chạy lại publisher ở mỗi lần subscribe:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ColdPublisherTest {

    @Test
    void newSubscriptionStartsNewSourceRun() {
        AtomicInteger invocations = new AtomicInteger();

        Flux<String> source = Flux.defer(() -> {
            invocations.incrementAndGet();
            return Flux.just("Hoàn tất");
        });

        StepVerifier.create(source)
                .expectNext("Hoàn tất")
                .verifyComplete();

        StepVerifier.create(source)
                .expectNext("Hoàn tất")
                .verifyComplete();

        assertEquals(2, invocations.get());
    }
}
~~~

Không gọi `subscribe()` riêng chỉ để log rồi trả nguyên Flux cho HTTP: hành vi đó có thể tạo **hai model calls**, tăng hóa đơn và ghi memory hai lần. Dùng `doOnNext`/`doFinally` trong cùng pipeline, có redact và labels an toàn. `cache()`/`share()` đổi semantics và có nguy cơ chia sẻ dữ liệu giữa user, nên cần quyết định scope/TTL rõ ràng.

## 11. Bộ nhớ hội thoại và ba trạng thái kết thúc stream

Trong module `SPRING_AI_MEMORY_ADVISORS`, test Flux thuần là chưa đủ. Cần biết chuyện gì xảy ra với:

- `MessageChatMemoryAdvisor` và `ChatMemoryRepository` khi model stream complete/error/cancel.
- `VectorStoreChatMemoryAdvisor` khi retrieval hoàn tất nhưng bước ghi memory chưa chắc đã thành công.
- `Session Memory` khi log sự kiện được append theo nhiều thời điểm.
- `ChatClient` có nhiều Advisor hoặc tool loop thực hiện công việc bổ sung.

### 11.1. Không suy từ signal thành trạng thái DB

| Tín hiệu ở subscriber | Điều biết chắc | Điều **chưa** biết |
| --- | --- | --- |
| `onComplete` | Publisher này kết thúc bình thường | Memory đã commit, tool chạy xong, log đã durable |
| `onError` | Publisher này thất bại | User chưa nhận chunk nào, memory chắc chắn chưa ghi |
| `cancel` | Subscriber đã gửi yêu cầu hủy | Provider/Advisor/DB/tool thực sự đã dừng |
| `doFinally(CANCEL)` | Chuỗi Reactor tới hook vì cancel | Tất cả nguồn ngoài Reactor đều hủy thành công |
| `timeout` chuyển thành `onError` | Operator timeout đã phát lỗi | Các side effects ngoài pipeline đã rollback |

Nếu chính sách nghiệp vụ là “chỉ lưu câu trả lời hoàn chỉnh”, cần định nghĩa điểm commit riêng. Đừng dùng một dòng `doOnNext(chunk -> chatMemory.add(...))` để lưu mỗi chunk như assistant message: lúc error/cancel, một phần câu trả lời có thể bị xem nhầm là phản hồi hoàn tất và cửa sổ memory có thể bị phình hoặc mất ranh giới lượt.

### 11.2. Ma trận chính sách lưu đề xuất

| Nhánh | Ghi user message? | Ghi assistant final? | Event log nghiệp vụ |
| --- | --- | --- | --- |
| Complete + commit được xác nhận | Theo chính sách app | **Có**, nếu còn quyền | `COMPLETED` |
| Error trước chunk đầu | Tùy yêu cầu lưu attempt | Không lưu final giả | `FAILED` |
| Error sau chunk | Tùy app; không coi partial là final | **Không**, trừ khi có loại partial rõ | `PARTIAL/FAILED` |
| Cancel sau chunk | Tùy app; không coi cancel là success | **Không**, trừ khi explicit policy | `CANCELLED` |
| Delete giữa stream | Chặn ghi theo tombstone/epoch | Không nếu quyền đã thu hồi | `DELETION_REJECTED` hoặc audit tối thiểu |
| Tool side effect đã commit | Ghi trạng thái sự kiện bên ngoài | Không suy từ kết thúc Flux | Event riêng cho tool |

Đây là **chính sách ứng dụng gợi ý**, không phải đảm bảo mà mọi bản `MessageChatMemoryAdvisor` tự thực thi. Trong Spring AI 2.1.0, các API `ChatMemory`/`ChatMemoryRepository`/`MessageChatMemoryAdvisor` đã deprecated, và tài liệu hướng sang Session Memory (append-only log + prompt view). Ở cả hai kiến trúc, test phải kiểm tra những dữ liệu **thật sự được lưu**, không chỉ nhìn Flux.

### 11.3. Một lần gọi không phải toàn bộ lịch sử

`MessageChatMemoryAdvisor` lấy các message của `conversationId`; `MessageWindowChatMemory` thường giữ tối đa N messages theo chính sách cửa sổ, không phải N token. Kết quả một lượt streaming hoàn tất có thể thay đổi snapshot repository.

Nếu ứng dụng cần xem toàn bộ lịch sử, thực hiện audit hoặc ghi nhận partial state, nên có kho lịch sử/event log riêng thay vì coi `MessageWindowChatMemory` là kho sự kiện đầy đủ.

## 12. Thiết kế một writer chỉ commit khi upstream hoàn tất

Để minh họa kiểm thử persistence mà không phụ thuộc hành vi nội bộ của Advisor, ta tạo một **chính sách tự quản**: gom text cho mục đích ghi nhưng vẫn trả chunk ngay; chỉ thử commit khi nguồn phát `onComplete`.

Đầu tiên là contract do ứng dụng sở hữu:

~~~java
public interface CompletedTurnStore {

    // Phải kiểm tra quyền với conversationId,
    // version/epoch và idempotency khi commit.
    void commitComplete(
            String verifiedConversationId,
            String question,
            String completeAnswer);
}
~~~

### 12.1. Cài pipeline Flux

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class CompleteOnlyStreamWriter {

    private final CompletedTurnStore store;

    public CompleteOnlyStreamWriter(
            CompletedTurnStore store) {
        this.store = store;
    }

    public Flux<String> attach(
            String verifiedConversationId,
            String question,
            Flux<String> source) {

        return Flux.defer(() -> {
            StringBuilder answer = new StringBuilder();

            return source
                    .doOnNext(answer::append)
                    .concatWith(Mono.defer(() -> {
                        store.commitComplete(
                                verifiedConversationId,
                                question,
                                answer.toString());

                        return Mono.<String>empty();
                    }));
        });
    }
}
~~~

**Vì sao dùng `Flux.defer`?** Mỗi subscription được cấp một `StringBuilder` riêng, không dùng chung state giữa hai request. `concatWith` chỉ subscribe vào `Mono.defer` khi nguồn trước **onComplete**. Nếu upstream `onError`, đoạn commit không được chạy; nếu subscriber cancel trước nguồn hoàn tất, đoạn commit không được subscribe.

**Giới hạn quan trọng:**

- Code này chỉ xử lý **text stream** và có thể tiêu thụ nhiều RAM nếu câu trả lời dài. Cần giới hạn kích thước output hoặc dùng buffer có quota.
- `commitComplete` là thao tác đồng bộ. Trong WebFlux production không nên chặn event-loop bằng JDBC; có thể chuyển việc commit sang scheduler thích hợp và giữ thứ tự hoàn tất, nhưng phải kiểm thử kỹ cancellation/transaction.
- `concatWith` không phải hàng rào nguyên tử chống DELETE hoặc crash. `commitComplete` phải tự kiểm tra conversation còn `ACTIVE` và epoch/revision hợp lệ **tại transaction commit**; nếu không, một lượt bị hủy/xóa vẫn có thể ghi khi race xảy ra.
- Nếu có Memory Advisor khác cũng tự ghi, contract “complete-only” này **không chặn writer đó**. Hãy dùng một đường ghi có chủ sở hữu duy nhất hoặc decorate repository để bảo vệ tất cả writer.
- Khi upstream error/cancel, một tool hoặc Vector Store có thể vẫn đã nhận dữ liệu; không suy ra “không có side effect ở mọi nơi”.

### 12.2. JUnit: complete mới gọi commit

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class CompleteOnlyWriterSuccessTest {

    @Test
    void commitsOnlyAfterAllChunks() {
        CompletedTurnStore store =
                mock(CompletedTurnStore.class);

        CompleteOnlyStreamWriter writer =
                new CompleteOnlyStreamWriter(store);

        Flux<String> output = writer.attach(
                "verified-C1",
                "Giải thích memory",
                Flux.just("Bộ ", "nhớ ", "hội thoại"));

        StepVerifier.create(output)
                .expectNext("Bộ ", "nhớ ", "hội thoại")
                .expectComplete()
                .verify(Duration.ofSeconds(2));

        verify(store).commitComplete(
                "verified-C1",
                "Giải thích memory",
                "Bộ nhớ hội thoại");
    }
}
~~~

### 12.3. JUnit: onError không commit final

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class CompleteOnlyWriterErrorTest {

    @Test
    void doesNotCommitOnError() {
        CompletedTurnStore store =
                mock(CompletedTurnStore.class);

        Flux<String> source = Flux.concat(
                Flux.just("Đang trả lời..."),
                Flux.error(new IllegalStateException(
                        "provider failed")));

        Flux<String> result =
                new CompleteOnlyStreamWriter(store)
                        .attach(
                                "verified-C1",
                                "Câu hỏi",
                                source);

        StepVerifier.create(result)
                .expectNext("Đang trả lời...")
                .expectError(IllegalStateException.class)
                .verify(Duration.ofSeconds(2));

        verify(store, never()).commitComplete(
                anyString(), anyString(), anyString());
    }
}
~~~

### 12.4. JUnit: cancel không commit final

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class CompleteOnlyWriterCancelTest {

    @Test
    void doesNotCommitWhenSubscriberCancels() {
        CompletedTurnStore store =
                mock(CompletedTurnStore.class);

        Flux<String> source = Flux.concat(
                Flux.just("Một phần câu trả lời"),
                Flux.<String>never());

        Flux<String> result =
                new CompleteOnlyStreamWriter(store)
                        .attach(
                                "verified-C1",
                                "Câu hỏi",
                                source);

        StepVerifier.create(result)
                .expectNext("Một phần câu trả lời")
                .thenCancel()
                .verify(Duration.ofSeconds(2));

        verify(store, never()).commitComplete(
                anyString(), anyString(), anyString());
    }
}
~~~

Bộ ba test trên phát hiện một lỗi nghiệp vụ cụ thể: `commitComplete` chỉ được gọi khi source thực sự hoàn tất. Chúng **không** xác minh tính nguyên tử của repository, không tự kiểm tra quyền và không chứng minh callback bị hủy chưa gây side effect bên ngoài.

### 12.5. JUnit: thất bại ở thời điểm commit

Nếu DB từ chối ghi vì conversation đã bị xóa, pipeline **không được phát onComplete như thành công**.

~~~java
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class CommitFailureTest {

    @Test
    void convertsCommitFailureToStreamError() {
        CompletedTurnStore store =
                mock(CompletedTurnStore.class);

        doThrow(new IllegalStateException(
                "conversation deleted"))
                .when(store)
                .commitComplete(
                        "verified-C1",
                        "Câu hỏi",
                        "Đã trả lời");

        Flux<String> result =
                new CompleteOnlyStreamWriter(store).attach(
                        "verified-C1",
                        "Câu hỏi",
                        Flux.just("Đã trả lời"));

        StepVerifier.create(result)
                .expectNext("Đã trả lời")
                .expectErrorMatches(e ->
                        e instanceof IllegalStateException
                        && "conversation deleted".equals(
                                e.getMessage()))
                .verify(Duration.ofSeconds(2));
    }
}
~~~

Tín hiệu lỗi đến **sau khi text đã phát**: với streaming UI, người dùng có thể đã thấy câu trả lời. Đó là lý do phải phân biệt **đã stream text** với **đã commit history**. Nếu sản phẩm yêu cầu không bao giờ hiển thị câu trả lời trước khi commit, phải buffer toàn bộ rồi commit, sau đó mới trả; đổi lại UX không còn streaming realtime.

## 13. Cách test MessageChatMemoryAdvisor và repository thật

Các test `CompleteOnlyStreamWriter` minh họa một policy **tự thiết kế**, còn `MessageChatMemoryAdvisor` có implementation và scheduling riêng. Khi thêm Advisor, hãy viết **characterization tests** cho chính phiên bản Spring AI/BOM đang dùng.

Một cấu hình kiểm thử:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
        .maxMessages(12)
        .build();

ChatClient clientWithMemory = ChatClient.builder(fakeModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor
                        .builder(memory).build())
        .build();
~~~

`fakeModel` là mock/fake `ChatModel` được cấu hình phát `Flux<ChatResponse>` đã biết. Trên mỗi nhánh:

1. Dùng **một conversation ID độc lập** và đã được test service cho phép.
2. Đọc `memory.get(id)` trước subscription.
3. Subscribe `clientWithMemory.prompt().user(...).advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, id)).stream().content()` bằng StepVerifier.
4. Đợi mọi tác vụ của Advisor/repository hoàn tất theo hợp đồng, không `Thread.sleep` mù.
5. Đọc `memory.get(id)` và kiểm tra các message thực sự tồn tại, vai trò, thứ tự và text.
6. Lặp lại với nguồn complete, error, cancel và conversation khác để kiểm tra cách ly.

Trong Spring AI 2.1, `MessageChatMemoryAdvisor` và Session Advisors có thể thực hiện xử lý qua scheduler. Test nên dùng mock repository ghi nhận call, `CountDownLatch` hoặc giả lập repository có hook báo commit, tránh đọc ngay khi chỉ mới thấy một chunk.

**Đừng viết test giả định “cancel luôn xóa sạch user message” hoặc “error không lưu gì” nếu không có chính sách ứng dụng hoặc hợp đồng phiên bản bảo đảm điều đó.** Test nên ghi nhận semantics hiện hành và tách rõ yêu cầu nghiệp vụ; nếu hành vi hiện hành không phù hợp, bổ sung lớp kiểm soát/ghi có transaction riêng.

### 13.1. StreamAdvisor cũng cần test ba nhánh

`StreamAdvisor.adviseStream(ChatClientRequest, StreamAdvisorChain)` trả `Flux<ChatClientResponse>`. Nó có thể:

- Chèn ngữ cảnh trước khi gọi model.
- Quan sát từng chunk hoặc tổng hợp thành một response.
- Tạo metrics/timing.
- Thực hiện ghi vào bộ nhớ, Vector Store hoặc hệ thống khác.

Một Advisor gọi `ChatClientMessageAggregator.aggregateChatClientResponse(...)` để xử lý response tổng hợp có thể nhận callback **khác nhau giữa complete, error và cancel**. Không giả định aggregator sẽ tạo full assistant message khi stream bị hủy hoặc nhà cung cấp thất bại giữa chừng.

Với một StreamAdvisor custom, test:

- Success: đúng thứ tự chunk, callback hoàn tất chạy một lần.
- Error: onError được truyền, không tạo final answer giả.
- Cancel: subscription hủy upstream, callback final không được coi là success.
- Concurrent subscriptions: không dùng `StringBuilder`/context dùng chung giữa conversation.
- Advisor order: không làm RAG/memory ghi lặp.
- Timeout: sau lỗi timeout, không có write trễ không được bảo vệ.

## 14. Kiểm thử HTTP streaming và sự kiện hủy thực

StepVerifier ở tầng service chưa chứng minh một client đóng kết nối HTTP sẽ hủy được model Flux. Đối với ứng dụng WebFlux, kiểm thử **WebTestClient** và quan sát hủy ở service.

Một controller minh họa:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
public class DemoStreamController {

    @GetMapping(
            value = "/demo-stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream() {
        return Flux.just("A", "B", "C");
    }
}
~~~

Test response body theo dạng stream:

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DemoStreamHttpTest {

    @Test
    void returnsAllEvents() {
        WebTestClient client = WebTestClient
                .bindToController(new DemoStreamController())
                .build();

        Flux<String> body = client.get()
                .uri("/demo-stream")
                .exchange()
                .expectStatus().isOk()
                .returnResult(String.class)
                .getResponseBody();

        StepVerifier.create(body)
                .expectNext("A", "B", "C")
                .expectComplete()
                .verify(Duration.ofSeconds(3));
    }
}
~~~

Đây là **test slice HTTP với controller giả**, không gọi LLM hoặc Memory Advisor. Với framework/codec/transport cụ thể, việc mã hóa SSE có thể thay đổi; cần kiểm tra raw wire format hoặc `ServerSentEvent<String>` khi contract API yêu cầu event ID/type.

Để test hủy thực tế, dùng nguồn chưa hoàn tất có `doOnCancel` và một `CountDownLatch`:

1. Kết nối client và đọc chunk đầu.
2. Hủy subscription `getResponseBody()`.
3. Xác nhận server/service thấy cancel, với timeout giới hạn.
4. Kiểm tra không có write final response vào memory và không có task trễ bypass hàng rào.
5. Test cùng đường production có load balancer/gateway nếu họ có timeout/buffering khác.

**Hủy HTTP, hủy Reactor và hủy công việc ở provider là ba ranh giới khác nhau**: cần test từng ranh giới và mô tả mức bảo đảm thực tế.

## 15. Kiểm thử xung đột giữa complete và xóa hội thoại

Một race condition điển hình:

~~~text
T0: Stream C1 bắt đầu với epoch=4
T1: Model phát một chunk
T2: Người dùng DELETE C1, epoch=5
T3: Model phát onComplete
T4: Memory writer cố commit với epoch=4
=> Commit bị từ chối, dù nguồn đã complete.
~~~

Chỉ kiểm tra `conversation.isActive()` lúc bắt đầu stream là chưa đủ. Nếu ứng dụng yêu cầu không ghi sau DELETE, cần transaction/epoch fence **tại thời điểm commit**.

### 15.1. Fake store để kiểm tra tình huống

~~~java
import java.util.ArrayList;
import java.util.List;

public final class FencedCompletedTurnStore
        implements CompletedTurnStore {

    private boolean active = true;
    private final List<String> answers =
            new ArrayList<>();

    @Override
    public synchronized void commitComplete(
            String conversationId,
            String question,
            String answer) {

        if (!active) {
            throw new IllegalStateException(
                    "conversation deleted");
        }
        answers.add(answer);
    }

    public synchronized void delete() {
        active = false;
        answers.clear();
    }

    public synchronized int answerCount() {
        return answers.size();
    }
}
~~~

Fake này chỉ an toàn **trong một JVM**. Trong hệ đa instance, cần trạng thái/epoch trong database chung, transaction CAS hoặc cơ chế fencing được tất cả writers tuân thủ.

### 15.2. Test DELETE trước khi nguồn complete

`Sinks.Many` cho test chủ động phát chunk và terminal signal, không cần `Thread.sleep()`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

class StreamDeletionRaceTest {

    @Test
    void deletionBeforeCompleteRejectsCommit() {
        FencedCompletedTurnStore store =
                new FencedCompletedTurnStore();

        Sinks.Many<String> sink = Sinks.many()
                .unicast()
                .onBackpressureBuffer();

        Flux<String> source =
                new CompleteOnlyStreamWriter(store)
                        .attach(
                                "verified-C1",
                                "Câu hỏi",
                                sink.asFlux());

        StepVerifier.create(source)
                .then(() -> assertEquals(
                        Sinks.EmitResult.OK,
                        sink.tryEmitNext("Một phần")))
                .expectNext("Một phần")
                .then(store::delete)
                .then(() -> assertEquals(
                        Sinks.EmitResult.OK,
                        sink.tryEmitComplete()))
                .expectError(IllegalStateException.class)
                .verify(Duration.ofSeconds(3));

        assertEquals(0, store.answerCount());
    }
}
~~~

Test tạo được thứ tự **chunk → delete → complete → commit thất bại**. Khi chuyển sang JDBC, thay fake bằng repository có transaction và kiểm tra cả request chạy ở node khác.

### 15.3. Trường hợp commit trước DELETE

- Cho model stream complete và writer commit thành công.
- Gọi DELETE sau commit; xác minh data đã ghi được purge.
- Retry POST của turn cũ phải bị từ chối nếu conversation không còn active.
- Không tái sử dụng conversation ID đã xóa.
- Test cả job vector index đến muộn: không được ghi lại memory sau purge.

**Cancel không thay thế deletion fence**: một tác vụ trong queue hoặc model callback có thể hoàn tất dù HTTP connection đã đóng.

## 16. Kiểm thử cách ly conversation, RAG và tool

`MemoryAdvisor.CONVERSATION_ID` là khóa tìm history; nó **không phải quyền truy cập**. Backend phải kiểm tra owner/tenant trước khi đưa ID vào ChatClient hoặc gọi Vector Store.

| Ca thử | Điều phải xảy ra |
| --- | --- |
| U1/C1 stream thành công | Chỉ C1 có message tương ứng |
| U1/C2 stream thành công | Không tự lấy history C1 |
| U2 đoán đúng ID C1 | Không được đọc/ghi/xóa C1 |
| C1 bị lỗi sau vài chunk | Không lưu partial như final của C2 |
| C1 bị hủy | Không ghi một assistant final không hoàn chỉnh |
| C1 bị xóa giữa stream | Không hồi sinh history hoặc memory vector |
| RAG có Document tenant khác nhưng rất gần nghĩa | Không bao giờ đưa vào prompt |
| Hai subscription dùng chung state mutable | Không trộn output của hai user |

Với `QuestionAnswerAdvisor` hoặc `VectorStoreChatMemoryAdvisor`, query embedding/vector search có thể đã phát sinh chi phí **trước khi** user cancel. Việc index memory có thể được thực hiện tại thời điểm khác; cần chính sách retention, tombstone, epoch và idempotency của ứng dụng.

### 16.1. Hủy stream không hoàn tác tool

Một tool có thể đã gửi email, ghi đơn hàng hoặc cập nhật tiến độ trước khi subscriber cancel. `StepVerifier.thenCancel()` chỉ kiểm tra propagation của cancel trong Reactor. Muốn kiểm thử tool side effect:

1. Dùng fake tool có counter/idempotency key.
2. Chặn tại ranh giới dispatch và tạo cancel theo thứ tự rõ.
3. Xác nhận tool chưa dispatch thì không được chạy.
4. Nếu tool đã commit, kiểm tra trạng thái thực tế thay vì khẳng định tự rollback.
5. Với workflow hỗ trợ, kiểm tra compensation riêng.
6. Không coi `ChatMemory.clear` là thao tác thu hồi side effect.

Trong Spring AI 2.1, `MessageChatMemoryAdvisor` mặc định ở **ngoài** tool loop nên thường chỉ lưu user/final assistant, không lưu mọi tool call/result. Khi cần transcript công cụ đầy đủ, đánh giá Session Memory/event log có kiểm thử riêng.

## 17. Timeout, retry và việc che khuất lỗi

### 17.1. Retry là một subscription khác

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamRetryTest {

    @Test
    void retryResubscribesToPublisher() {
        AtomicInteger attempts = new AtomicInteger();

        Flux<String> source = Flux.defer(() -> {
            if (attempts.incrementAndGet() == 1) {
                return Flux.error(
                        new IllegalStateException("temporary"));
            }
            return Flux.just("Đã xử lý");
        });

        StepVerifier.create(source.retry(1))
                .expectNext("Đã xử lý")
                .verifyComplete();

        assertEquals(2, attempts.get());
    }
}
~~~

Test cố tình lỗi **trước khi có chunk**. Nếu lỗi sau partial output, tự `retry(1)` có thể phát lại chunk cũ, làm UI thấy nội dung trùng và tốn thêm model/tool calls. Hãy thiết kế retry/resume riêng, không giả định một LLM stream có thể replay an toàn.

### 17.2. Phân biệt kết thúc và metric

| Kết quả | Nhãn metric ứng dụng gợi ý | Không suy ra |
| --- | --- | --- |
| onComplete + commit thành công | `outcome=complete` | Provider không tính phí |
| onError của provider | `outcome=error` | Không chunk nào đã phát |
| Subscriber cancel | `outcome=cancel` | Tool đã rollback |
| Timeout operator gửi onError | `outcome=timeout` | Đó chỉ là timeout của test |
| DB từ chối commit | `outcome=commit_failure` | Câu trả lời được lưu |
| DELETE trong stream | `outcome=deleted` | Các bytes đã stream được thu hồi |

Các metric này là **do ứng dụng thiết kế**, không phải tất cả đã có sẵn trong Spring AI. Không đưa raw prompt, conversation ID hoặc user ID vào nhãn metric cardinality cao. Usage/chi phí phải được đối soát với provider vì một lượt cancel có thể đã tiêu tốn tokens.

## 18. Lỗi kiểm thử thường gặp

| Triệu chứng | Nguyên nhân | Khắc phục |
| --- | --- | --- |
| StepVerifier treo mãi | `Flux.never()` và không có deadline | `verify(Duration)` |
| `expectNoEvent` thất bại ngay | Chưa chờ `onSubscribe` | Thêm `expectSubscription()` |
| Test complete xanh giả | Dùng `take(1)` hoặc fallback | Kiểm tra upstream signal |
| Test đôi lúc fail | `Thread.sleep` hoặc race scheduler | Virtual time/latch/PublisherProbe |
| Hủy không xảy ra | Nguồn đã complete trước | Ghép `Flux.never()` sau chunk |
| Chunk từ provider không cố định | Test khớp chunk boundary quá chặt | Kiểm tra aggregate content |
| `expectError` không thấy lỗi | `onErrorResume` đã chuyển thành value | Kiểm tra trước và sau fallback |
| ChatModel chạy hai lần | Hai subscriptions của cold Flux | Chỉ một subscription có kiểm soát |
| `doFinally` flag chưa được ghi | Hook chạy trên scheduler khác | Dùng latch hoặc PublisherProbe |
| Complete nhưng memory chưa có final | Commit async/transaction riêng | Test signal commit thực tế |
| Cancel nhưng DB có partial | Đang ghi từng chunk | Không coi partial là final |
| Tool vẫn chạy sau hủy | Side effect ngoài Reactor | Idempotency/authorization |
| Vector memory hiện lại sau DELETE | Worker index đến muộn | Epoch fence và reconciliation |
| Test HTTP khác test Flux | SSE codec/proxy/connection khác | WebTestClient và integration thật |
| Retry gây double answer | Retry sau khi đã phát partial | Thiết kế resume có turn ID |
| Test từ user này làm bẩn user khác | Dùng chung conversation ID/state | Test data cách ly |

## 19. Ma trận kiểm thử cho một hệ Spring AI thật

| Tầng | Complete | Error | Cancel |
| --- | --- | --- | --- |
| `Flux<String>` | `verifyComplete` | `expectError` | `thenCancel` |
| Fake `ChatModel.stream` | Text delta đúng | Error sau partial | Model Flux nhận cancel |
| `ChatClient.stream().content()` | Tổng text và terminal | Lỗi đi qua chain | Hủy đi tới upstream |
| Custom `StreamAdvisor` | Callback hoàn tất một lần | Không lưu final giả | Không gọi success callback |
| `MessageChatMemoryAdvisor` | Kiểm tra repository thực | Kiểm tra partial/failed state | Không nhầm partial với final |
| `VectorStoreChatMemoryAdvisor` | Retrieval + write có scope | Đo retry/error của vector DB | Không late index trái quyền |
| `Session Memory` | Log/view hợp lệ | Lỗi và partial là trạng thái rõ | Không ghi completed giả |
| WebFlux/SSE | Response body đúng | HTTP/error contract | Client disconnect propagate |
| DELETE trong stream | Commit trước DELETE được purge | Không ghi lại sau xóa | Không late write |
| Tool calling | Thứ tự tool và final đúng | Side effect được ghi nhận | Không double-execute tool |
| Metrics | Complete, latency, usage | Error count | Cancel count và token billing |

Đây là kế hoạch kiểm thử **nhiều lớp**. Một unit test trên Flux không chứng minh JDBC, HTTP proxy, Vector Store hay provider có cùng cancellation behavior. Tránh gọi dịch vụ LLM thật trong mọi unit test; giữ một bộ integration test nhỏ, có quota và dữ liệu giả.

### 19.1. Sắp xếp bộ test theo chi phí vận hành

~~~mermaid
flowchart TD
    U["Unit test Reactor/StepVerifier"]
    C["ChatClient + fake ChatModel"]
    A["Advisor + fake memory repository"]
    D["JDBC/Vector Store integration"]
    H["WebTestClient/HTTP disconnect"]
    P["Provider canary với quota và dữ liệu thử"]
    U --> C --> A --> D --> H --> P
~~~

- **Unit tests:** chạy nhanh ở mỗi commit, không cần mạng/provider.
- **Component tests:** dùng fake model và memory in-memory, kiểm tra contract nội bộ.
- **Integration tests:** dùng repository thật và cấu hình Spring Boot tương ứng, kiểm tra commit/rollback, lifecycle.
- **HTTP tests:** quan sát status/stream behavior khi client ngắt.
- **Provider canary:** ít test hơn, có token/chi phí giới hạn, không dùng dữ liệu cá nhân.

### 19.2. Tiêu chí chất lượng của test

Một bộ test có giá trị cần:

1. Kỳ vọng rõ từng signal: value, complete, error hoặc cancel.
2. Có timeout thực thi phù hợp để không treo CI.
3. Không phụ thuộc chunk boundaries thực từ provider khi API không cam kết.
4. Dùng virtual time khi áp dụng được, tránh `Thread.sleep`.
5. Dùng fake model/repository ở lớp unit và mô tả phạm vi bảo đảm.
6. Kiểm tra quyền conversation và metadata filter cho retrieval.
7. Có negative tests: error sau chunk, cancel, restart, DELETE và concurrent request.
8. Kiểm tra state thực của memory/session/event log, không chỉ content Flux.
9. Không log prompt, token nhạy cảm hoặc raw tool result để debug test.
10. Khi nâng version Spring AI, cập nhật characterization tests thay vì giả định implementation không đổi.

## 20. Bài thực hành tổng hợp

**Bối cảnh:** triển khai trợ lý học Java dùng Spring AI, có streaming, bộ nhớ hội thoại, RAG và nút “Dừng sinh” hoặc “Xóa hội thoại”.

**Yêu cầu thực hiện:**

1. Chuẩn bị JUnit 5, `reactor-test`, Mockito và Spring AI BOM phù hợp.
2. Tạo nguồn `Flux.just("Xin", " chào")`, dùng `verifyComplete()`.
3. Tạo nguồn phát một chunk rồi `onError`, dùng `expectErrorMatches(...)`.
4. Tạo nguồn phát một chunk rồi `Flux.never()`, dùng `thenCancel()`.
5. Dùng `doFinally` xác nhận lần lượt `COMPLETE`, `ON_ERROR` và `CANCEL`.
6. Thêm `PublisherProbe` để xác minh cancel lan tới nguồn.
7. Test `StepVerifier.create(source, 0)` với `thenRequest`.
8. Viết test `withVirtualTime` cho một pipeline có `Flux.interval` hoặc `Mono.delay`.
9. Mock `ChatModel.stream(Prompt)` trả nhiều `ChatResponseFixtures.textChunk(...)`.
10. Kiểm thử `ChatClient.stream().content()` ở cả ba tình huống.
11. So sánh `content()` với `chatResponse()` khi cần metadata hoặc finish reason.
12. Tạo `CompleteOnlyStreamWriter` và chạy test success/error/cancel trên store giả.
13. Dùng `Sinks.Many` để chèn DELETE giữa chunk đầu và onComplete; commit phải bị từ chối.
14. Gắn `MessageChatMemoryAdvisor` với `MessageWindowChatMemory`; quan sát behavior thực ở repository.
15. Nếu cần full tool event log, thử Session Memory với session repository phù hợp.
16. Thêm RAG/tài liệu từ Vector Store, kiểm tra ACL không truy xuất document sai tenant.
17. Tạo controller WebFlux streaming và test response bằng WebTestClient.
18. Hủy subscription client; kiểm tra service thấy cancel với timeout giới hạn.
19. Tạo fake tool có idempotency key; kiểm tra hủy stream không tự tuyên bố rollback tool.
20. Đo metric `outcome=complete/error/cancel`, số model invocations, lượng data đã stream và token usage nếu provider hỗ trợ.
21. Đánh giá một cold Flux bị subscribe hai lần có thực hiện hai model calls không.
22. Viết báo cáo test: cái gì đã chứng minh ở Flux, ChatClient, DB, HTTP và provider; cái gì vẫn là hạn chế.

**Tiêu chí đạt:** cả ba kết thúc được test tách biệt, CI không bị treo, không có assertion xanh giả do `take(1)` hoặc `onErrorResume`, history không bị ghi partial như final trái policy, có kiểm soát quyền, xóa và retry.

## 21. Câu hỏi tự kiểm tra

**1. `thenCancel()` có nhận `onComplete` từ nguồn không?**

Không. Nó chủ động gửi `cancel` của subscriber. Không được diễn giải thành publisher đã hoàn tất.

**2. Vì sao `Flux.just("A")` không thích hợp để kiểm tra hủy?**

Nguồn có thể `onComplete` ngay sau A. Dùng `Flux.concat(Flux.just("A"), Flux.never())` để bảo đảm còn phần pending khi cancel.

**3. `verify(Duration)` có làm publisher gửi TimeoutException không?**

Không. Đây là giới hạn đợi của test. Operator `timeout(Duration)` mới có thể phát `onError(TimeoutException)`.

**4. Vì sao `take(1).verifyComplete()` không chứng minh model kết thúc?**

Vì `take(1)` có thể hủy upstream sau một phần tử, rồi phát complete ở downstream.

**5. `onErrorResume` có ảnh hưởng gì tới test lỗi?**

Nó có thể thay error bằng fallback value rồi complete; test downstream không còn thấy `onError` gốc.

**6. Có thể kiểm thử ChatClient mà không dùng API key thật không?**

Có. Mock `ChatModel.stream(Prompt)` trả `Flux<ChatResponse>` định trước và kiểm thử `ChatClient.stream()`.

**7. Tại sao không kiểm tra đúng từng chunk của provider thật?**

Ranh giới chunk thay đổi theo model, SDK, mạng và format. Với provider thật, ưu tiên kiểm tra nội dung tổng và metadata có hợp đồng rõ.

**8. Cancel có chắc provider ngừng tính tiền không?**

Không. Reactor cancel không bảo đảm provider đã dừng xử lý hoặc các thao tác ngoài Reactor được hoàn tác.

**9. `onComplete` có đồng nghĩa ChatMemoryRepository đã commit không?**

Không trong mọi pipeline. Cần test riêng trạng thái repository và đồng bộ với lifecycle Advisor/transaction.

**10. Vì sao `conversationId` phải được backend kiểm tra?**

Nó chỉ là khóa chọn memory, không phải bằng chứng quyền truy cập. Phải kiểm tra owner/tenant trước retrieval và write.

**11. Vì sao không dùng `doOnNext` lưu mỗi chunk như một assistant message?**

Khi error/cancel, message partial có thể bị nhầm là final, làm sai mạch hội thoại và tăng token context.

**12. Điều gì ngăn late write khi user xóa giữa stream?**

Fencing tại ranh giới ghi dựa trên trạng thái/epoch/version bền vững, không phải chỉ hủy subscription.

**13. Vì sao hai subscription có thể tăng gấp đôi số lời gọi model?**

Một cold publisher có thể thực thi pipeline lại cho mỗi subscriber, dẫn tới nhiều request và có thể ghi memory trùng.

**14. `PublisherProbe` kiểm tra điều gì?**

Nguồn thử đã được subscribe, request/cancel theo kỳ vọng; không chứng minh một provider bên ngoài đã hoàn toàn rollback.

**15. Khi nào dùng `withVirtualTime`?**

Khi pipeline dùng Reactor scheduler/timer được tạo trong lambda, như `interval` hoặc `delay`, không phải thời gian mạng/provider thật.

**16. Có nên tự động retry khi streaming đã phát nhiều chunk?**

Không mặc định. Retry có thể phát nội dung trùng, tốn thêm chi phí hoặc thực hiện tool lần nữa. Cần contract resume/idempotency.

**17. Khi test memory với StreamAdvisor, chỉ nhìn final text đủ chưa?**

Chưa. Phải kiểm tra repository/session log, scope, thứ tự message và trạng thái complete/error/cancel thực tế.

## 22. Kết luận và tài liệu tham khảo

Kiểm thử streaming không chỉ xác nhận “bot trả đúng lời giải”. Với Spring AI gắn bộ nhớ, **cách publisher kết thúc quyết định trạng thái và các nghĩa vụ vận hành**:

- **Complete:** nguồn đã kết thúc; kiểm tra chunk/text và commit memory thực tế.
- **Error:** có thể đã stream một phần; không coi partial là final, phải quan sát nguyên nhân và retry policy.
- **Cancel:** subscriber chủ động dừng; kiểm tra cancel propagation nhưng không đánh đồng với rollback/provider đã dừng.
- **Memory:** `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, Session Memory và Vector Store có lifecycle khác nhau; phải xác minh từng kho.
- **Bảo mật, chi phí và tính nhất quán:** mỗi subscription, retry, tool loop, vector retrieval có thể tốn tài nguyên; cần ACL, idempotency và deletion fence.

Một workflow đáng tin là: **Flux unit tests → ChatClient fake model → Memory/StreamAdvisor tests → repository/HTTP integration → provider canary và race tests**. Mỗi cấp có phạm vi bảo đảm rõ, không dùng một test StepVerifier xanh để kết luận toàn hệ thống đã an toàn.

### Nguồn chính thức

- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, virtual time và publisher probe.
- [Project Reactor — StepVerifier Javadoc](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): `create`, `thenCancel`, `expectError`, `verify`.
- [Project Reactor — StepVerifier.Step Javadoc](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.Step.html): `expectNext`, `thenRequest`, `thenAwait`, `expectNoEvent`.
- [Project Reactor — PublisherProbe](https://projectreactor.io/docs/test/release/api/reactor/test/publisher/PublisherProbe.html): xác minh subscribe/cancel.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient.stream().content()/chatResponse()/chatClientResponse()`.
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatModel.stream(Prompt)`, `ChatResponse` và `Generation`.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `StreamAdvisor`, streaming chain và response aggregation.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): Memory Advisor, conversation ID, ChatMemoryRepository và API migration.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only events và view.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): session advisor lifecycle và scheduler.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loop, MessageChatMemoryAdvisor và vị trí Advisor.

