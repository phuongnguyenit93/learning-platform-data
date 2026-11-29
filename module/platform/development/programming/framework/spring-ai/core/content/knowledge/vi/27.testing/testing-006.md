# Kiểm thử streaming với phần dữ liệu rỗng, lỗi và hủy luồng

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả các tín hiệu `onNext`, `onComplete`, `onError` và cancellation của `Flux<String>`.
- Phân biệt publisher rỗng với chunk là chuỗi rỗng hoặc chỉ có khoảng trắng.
- Dùng Reactor `StepVerifier` để kiểm thử dữ liệu, thứ tự chunk, hoàn tất, lỗi, timeout và backpressure.
- Xác minh cancellation được truyền từ consumer đến nguồn streaming.
- Kiểm thử service Spring AI qua một gateway có thể thay thế bằng fake hoặc mock.
- Kiểm tra endpoint SSE bằng `WebTestClient` và kiểm thử provider adapter bằng HTTP server giả lập.
- Tránh các test phụ thuộc vào nội dung sinh không tất định hoặc bị treo vô thời hạn.

## 1. Vì sao cần kiểm thử các trường hợp biên của streaming?

Trong Spring AI, `ChatClient.stream().content()` trả về `Flux<String>`. Ứng dụng nhận từng chunk khi model sinh nội dung, sau đó stream kết thúc bình thường hoặc bằng lỗi. Ngoài luồng dữ liệu bình thường, ứng dụng phải xử lý publisher không phát chunk nào, chunk rỗng, lỗi trước hoặc sau khi đã nhận một phần nội dung, timeout và việc client hủy kết nối.

Các trường hợp này ảnh hưởng trực tiếp đến trải nghiệm người dùng và tài nguyên hệ thống. Ví dụ, nếu client đóng tab nhưng subscription vẫn tiếp tục, request đến provider có thể vẫn tiêu tốn quota và kết nối. Nếu provider lỗi sau vài chunk mà ứng dụng tự động retry rồi nối nội dung mới vào nội dung cũ, người dùng có thể nhận câu trả lời bị lặp hoặc sai thứ tự.

Kiểm thử streaming cần xác nhận cả dữ liệu lẫn vòng đời publisher: nó phát gì, phát theo thứ tự nào, kết thúc ra sao và có dừng khi consumer không còn cần dữ liệu hay không.

## 2. Nhắc lại các tín hiệu của Flux

Một `Flux<T>` có thể phát ba loại tín hiệu chính:

| Tín hiệu | Ý nghĩa | Điều cần kiểm tra |
| --- | --- | --- |
| `onNext(value)` | Publisher phát một phần tử. | Nội dung, thứ tự và số lượng chunk. |
| `onComplete()` | Publisher kết thúc bình thường. | Luồng hoàn tất đúng lúc và không phát thêm dữ liệu. |
| `onError(error)` | Publisher kết thúc do lỗi. | Loại lỗi, thời điểm lỗi và hành vi xử lý của service/controller. |
| `cancel()` | Subscriber không còn yêu cầu dữ liệu. | Nguồn upstream nhận cancellation và giải phóng tài nguyên. |

Cancellation không phải tín hiệu terminal thứ tư được gửi từ publisher như `onComplete` hoặc `onError`; đó là hành động của subscriber thông qua `Subscription`. Vì vậy, một test kiểm tra cancellation phải chủ động hủy subscription rồi xác minh nguồn đã nhận hành động đó.

`Flux` thường lazy: chỉ tạo publisher chưa có nghĩa request đến model đã bắt đầu. Request bắt đầu khi có subscriber. `StepVerifier` tạo subscription trong test và cho phép điều khiển demand cũng như cancellation.

## 3. Phân biệt stream rỗng và chunk rỗng

Hai trường hợp sau khác nhau:

```java
Flux<String> noChunks = Flux.empty();
Flux<String> oneEmptyChunk = Flux.just("");
Flux<String> whitespaceChunk = Flux.just("   ");
```

- `Flux.empty()` không phát phần tử nào rồi hoàn tất.
- `Flux.just("")` phát một phần tử có giá trị là chuỗi rỗng rồi hoàn tất.
- `Flux.just("   ")` phát một chunk chứa khoảng trắng.

Trong streaming, khoảng trắng có thể là một phần hợp lệ của nội dung vì chunk có thể bị cắt giữa từ hoặc giữa câu. Không tự động `trim()` từng chunk rồi ghép lại, vì thao tác đó có thể làm mất dấu cách giữa các từ. Nếu cần chuẩn hóa, hãy thực hiện sau khi tích lũy nội dung hoặc theo một hợp đồng token/chunk rõ ràng.

Ứng dụng cần quyết định publisher không phát chunk nào có được xem là kết quả rỗng hợp lệ hay là lỗi. Ví dụ dưới đây chọn cách coi stream rỗng là lỗi nghiệp vụ:

```java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

public interface StreamingGateway {
    Flux<String> stream(String prompt);
}

public final class EmptyModelStreamException extends RuntimeException {
    public EmptyModelStreamException() {
        super("Model completed without emitting content");
    }
}

@Service
public class StreamingAssistantService {

    private final StreamingGateway gateway;

    public StreamingAssistantService(StreamingGateway gateway) {
        this.gateway = gateway;
    }

    public Flux<String> stream(String prompt) {
        return gateway.stream(prompt)
                .switchIfEmpty(Flux.error(new EmptyModelStreamException()));
    }
}
```

Trong mã nguồn thực tế, đặt `StreamingGateway`, `EmptyModelStreamException` và `StreamingAssistantService` ở các file Java riêng nếu chúng là kiểu `public`; code block trên gom chúng để trình bày mối quan hệ.

`switchIfEmpty` chỉ kích hoạt khi publisher hoàn tất mà không phát phần tử nào. Nó không kích hoạt với `Flux.just("")` hoặc một chunk toàn khoảng trắng. Nếu sản phẩm muốn chấp nhận stream rỗng, có thể bỏ bước chuyển thành lỗi và kiểm thử hành vi đó một cách tường minh.

## 4. Tách ChatClient khỏi logic cần kiểm thử

Để unit test không phải mock toàn bộ fluent API của `ChatClient`, có thể đặt một interface nhỏ giữa service và Spring AI:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;

@Component
public class ChatClientStreamingGateway implements StreamingGateway {

    private final ChatClient chatClient;

    public ChatClientStreamingGateway(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public Flux<String> stream(String prompt) {
        return chatClient.prompt()
                .user(prompt)
                .stream()
                .content();
    }
}
```

`StreamingAssistantService` chỉ phụ thuộc `StreamingGateway`. Trong production, Spring inject `ChatClientStreamingGateway`; trong unit test, test inject fake hoặc mock trả về publisher có tín hiệu đã biết.

Interface này không thay thế `ChatClient`; nó tạo một ranh giới kiểm thử và giúp service không phụ thuộc chi tiết provider. Cần giữ gateway mỏng, không nhân bản logic xử lý prompt hoặc retry ở nhiều tầng.

## 5. Dùng StepVerifier để kiểm tra luồng bình thường

`StepVerifier` thuộc module `reactor-test`. Thêm dependency test phù hợp với dependency management của dự án, sau đó mô tả chuỗi tín hiệu mong đợi:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingFluxTest {

    @Test
    void emitsChunksInOrderAndCompletes() {
        Flux<String> source = Flux.just("Spring ", "AI ", "streaming");

        StepVerifier.create(source)
                .expectNext("Spring ")
                .expectNext("AI ")
                .expectNext("streaming")
                .verifyComplete();
    }

    @Test
    void completesWithoutAnyChunk() {
        StepVerifier.create(Flux.<String>empty())
                .verifyComplete();
    }

    @Test
    void preservesAnEmptyStringChunk() {
        StepVerifier.create(Flux.just(""))
                .expectNext("")
                .verifyComplete();
    }

    @Test
    void preservesWhitespaceBetweenChunks() {
        StepVerifier.create(Flux.just("Xin ", "chào"))
                .expectNext("Xin ", "chào")
                .verifyComplete();
    }
}
```

Các test này xác nhận publisher phát đúng phần tử và hoàn tất. Test `completesWithoutAnyChunk` chỉ kiểm tra hành vi của `Flux.empty()`; nó không kiểm tra policy `switchIfEmpty` của service. Hai loại test cần được tách riêng.

Luôn đặt giới hạn thời gian cho test có khả năng chờ tín hiệu bất đồng bộ. `verifyComplete()` có thể chờ vô hạn nếu publisher không kết thúc; với test tích hợp hoặc nguồn có thể treo, dùng `verify(Duration)` để test thất bại thay vì giữ test suite mãi mãi.

## 6. Kiểm thử policy khi stream không có dữ liệu

Với service ở phần trên, có thể kiểm tra publisher rỗng được chuyển thành lỗi:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class EmptyStreamPolicyTest {

    @Test
    void convertsEmptyPublisherToDomainError() {
        Flux<String> result = Flux.<String>empty()
                .switchIfEmpty(Flux.error(new EmptyModelStreamException()));

        StepVerifier.create(result)
                .expectError(EmptyModelStreamException.class)
                .verify(Duration.ofSeconds(1));
    }
}
```

Trong test service thật, mock `StreamingGateway` trả `Flux.empty()` rồi gọi `StreamingAssistantService.stream(...)`. Như vậy test kiểm tra cả việc service áp dụng policy, thay vì chỉ lặp lại một pipeline giống implementation trong test.

Nếu nghiệp vụ cho phép nội dung rỗng, kiểm tra service hoàn tất bình thường và controller trả trạng thái hoàn tất phù hợp. Không để behavior phụ thuộc vào việc frontend tình cờ nhận được một chunk hay không.

## 7. Kiểm thử lỗi trước khi có chunk

Lỗi có thể xuất hiện trước khi provider phát dữ liệu, ví dụ lỗi xác thực, lỗi kết nối hoặc model không tồn tại. Test cần xác nhận lỗi được truyền hoặc chuyển đổi theo policy:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import java.time.Duration;

class StreamErrorTest {

    @Test
    void propagatesFailureBeforeFirstChunk() {
        Flux<String> source = Flux.error(
                new IllegalStateException("provider unavailable"));

        StepVerifier.create(source)
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                                && error.getMessage().equals("provider unavailable"))
                .verify(Duration.ofSeconds(1));
    }
}
```

Trong test production, không nên phụ thuộc vào thông điệp exception tùy ý từ provider. Hãy kiểm tra loại lỗi nội bộ hoặc mã lỗi ổn định mà adapter/service tạo ra. Ví dụ trên dùng `IllegalStateException` đơn giản để minh họa tín hiệu `onError`.

## 8. Kiểm thử lỗi sau khi đã phát một phần nội dung

Đây là trường hợp quan trọng của streaming: consumer đã nhận một số chunk nhưng publisher kết thúc bằng lỗi.

```java
@Test
void emitsPartialContentThenFails() {
    Flux<String> source = Flux.concat(
            Flux.just("Phần đầu ", "phần tiếp theo"),
            Flux.error(new IllegalStateException("connection lost")));

    StepVerifier.create(source)
            .expectNext("Phần đầu ")
            .expectNext("phần tiếp theo")
            .expectErrorMatches(error ->
                    error instanceof IllegalStateException
                            && error.getMessage().equals("connection lost"))
            .verify(Duration.ofSeconds(1));
}
```

Không kỳ vọng `onComplete` sau `onError`: đây là hai terminal signal loại trừ nhau. Nếu ứng dụng dùng `onErrorResume` để chuyển lỗi thành một event nghiệp vụ, hãy kiểm thử event lỗi và xác nhận không phát event `completed`.

Khi lỗi xảy ra sau khi HTTP response đã gửi một phần body, server thường không thể thay status code ban đầu. API SSE có thể định nghĩa event `error` với mã an toàn để client nhận biết; nếu không có event contract, client có thể chỉ thấy kết nối bị đóng. Không đưa stack trace hoặc nội dung exception thô vào event gửi cho người dùng.

## 9. Kiểm thử timeout và publisher không phát tín hiệu

Publisher có thể không phát chunk và cũng không hoàn tất, ví dụ kết nối upstream bị treo. Đây khác với `Flux.empty()`, vốn hoàn tất ngay mà không phát phần tử.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamTimeoutTest {

    @Test
    void timesOutWhenNoSignalArrives() {
        StepVerifier.withVirtualTime(() ->
                        Flux.<String>never().timeout(Duration.ofSeconds(5)))
                .thenAwait(Duration.ofSeconds(5))
                .expectError(TimeoutException.class)
                .verify(Duration.ofSeconds(1));
    }
}
```

`withVirtualTime` phù hợp khi operator dùng scheduler ảo được Reactor hỗ trợ; tạo publisher bên trong supplier để operator nhận scheduler đã được thay thế. Không dùng `Thread.sleep()` để chờ timeout trong unit test.

`timeout(Duration)` trên Flux thường giới hạn khoảng thời gian chờ tín hiệu kế tiếp; mỗi chunk mới có thể bắt đầu lại khoảng chờ. Nó phù hợp để phát hiện stream im lặng. Deadline tổng của request cần được quản lý riêng, vì một stream liên tục phát chunk nhỏ có thể không bao giờ vi phạm idle timeout.

## 10. Kiểm thử cancellation

Khi subscriber hủy subscription, nguồn có thể dừng việc phát dữ liệu và giải phóng tài nguyên. Có thể dùng `Flux.create` để quan sát cancellation trong unit test:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamCancellationTest {

    @Test
    void propagatesCancellationToSource() {
        AtomicBoolean cancelled = new AtomicBoolean(false);

        Flux<String> source = Flux.create(sink -> {
            sink.onCancel(() -> cancelled.set(true));
            sink.next("Một phần nội dung");
        });

        StepVerifier.create(source)
                .expectNext("Một phần nội dung")
                .thenCancel()
                .verify(Duration.ofSeconds(1));

        assertTrue(cancelled.get());
    }
}
```

Test xác minh consumer đã hủy subscription và nguồn nhận được callback cancellation. Trong adapter thật, cần kiểm tra việc hủy được truyền đến HTTP response body hoặc SDK provider và tài nguyên được giải phóng. Một fake publisher chỉ chứng minh logic Reactor ở tầng test, không chứng minh provider đã dừng xử lý request.

Không xem cancellation là lỗi provider. Người dùng đóng trang hoặc chủ động bấm nút dừng là hành vi hợp lệ; metrics nên phân biệt cancellation với lỗi kết nối.

## 11. Kiểm thử backpressure

Backpressure cho phép subscriber yêu cầu số phần tử cần nhận. Có thể kiểm tra demand theo từng bước:

```java
@Test
void emitsOnlyWhenSubscriberRequestsMore() {
    Flux<String> source = Flux.just("one", "two", "three");

    StepVerifier.create(source, 0)
            .thenRequest(1)
            .expectNext("one")
            .thenRequest(1)
            .expectNext("two")
            .thenCancel()
            .verify(Duration.ofSeconds(1));
}
```

Test này xác minh publisher tuân theo demand trong ví dụ Reactor. Adapter HTTP/provider có thể có buffering riêng; backpressure trong ứng dụng không nhất thiết làm model ngừng sinh token ngay lập tức. Cần kiểm thử tích hợp để quan sát hành vi transport và cancellation thực tế.

## 12. Kiểm thử service bằng gateway giả lập

Một unit test có thể mock `StreamingGateway` và kiểm tra service truyền nguyên vẹn các chunk, chuyển stream rỗng thành lỗi và truyền lỗi upstream:

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import java.time.Duration;

@ExtendWith(MockitoExtension.class)
class StreamingAssistantServiceTest {

    @Mock
    StreamingGateway gateway;

    @InjectMocks
    StreamingAssistantService service;

    @Test
    void returnsChunksFromGateway() {
        when(gateway.stream("hello"))
                .thenReturn(Flux.just("Xin ", "chào"));

        StepVerifier.create(service.stream("hello"))
                .expectNext("Xin ", "chào")
                .verifyComplete();

        verify(gateway).stream("hello");
    }

    @Test
    void convertsEmptyGatewayStreamToDomainError() {
        when(gateway.stream("empty"))
                .thenReturn(Flux.empty());

        StepVerifier.create(service.stream("empty"))
                .expectError(EmptyModelStreamException.class)
                .verify(Duration.ofSeconds(1));
    }

    @Test
    void propagatesGatewayError() {
        when(gateway.stream("failure"))
                .thenReturn(Flux.error(new IllegalStateException("upstream failed")));

        StepVerifier.create(service.stream("failure"))
                .expectError(IllegalStateException.class)
                .verify(Duration.ofSeconds(1));
    }
}
```

Các test này không gọi model thật nên chạy nhanh và lặp lại được. Có thể bổ sung test cho chunk rỗng, chunk khoảng trắng, lỗi sau chunk đầu tiên, timeout và cancellation bằng cách cấu hình publisher tương ứng.

## 13. Kiểm thử SSE endpoint bằng WebTestClient

Nếu controller chuyển `Flux<String>` thành Server-Sent Events, cần kiểm tra cả HTTP contract và event sequence. Một hợp đồng có thể dùng các event `delta`, `completed` và `error`:

```java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
public class StreamingController {

    private final StreamingAssistantService service;

    public StreamingController(StreamingAssistantService service) {
        this.service = service;
    }

    @GetMapping(value = "/api/assistant/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<StreamEvent>> stream(@RequestParam String prompt) {
        return service.stream(prompt)
                .map(chunk -> event("delta", chunk, null))
                .concatWithValues(event("completed", null, null))
                .onErrorResume(error -> Flux.just(
                        event("error", null, safeErrorCode(error))));
    }

    private ServerSentEvent<StreamEvent> event(
            String type, String text, String code) {
        return ServerSentEvent.builder(new StreamEvent(type, text, code))
                .event(type)
                .build();
    }

    private String safeErrorCode(Throwable error) {
        if (error instanceof EmptyModelStreamException) {
            return "EMPTY_STREAM";
        }
        return "STREAM_FAILED";
    }

    public record StreamEvent(String type, String text, String code) {
    }
}
```

Trong ví dụ, event `completed` chỉ được nối khi nguồn hoàn tất bình thường. Nếu nguồn lỗi, `concatWithValues` không phát event hoàn tất và `onErrorResume` phát event `error`. `safeErrorCode` chỉ trả mã được allowlist; không đưa exception message hoặc stack trace vào SSE.

Test với `WebTestClient` có thể kiểm tra status, content type và event:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.FluxExchangeResult;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@WebFluxTest(StreamingController.class)
class StreamingControllerTest {

    @Autowired
    WebTestClient webTestClient;

    @MockBean
    StreamingAssistantService service;

    @Test
    void streamsDeltaThenCompletedEvent() {
        when(service.stream("hello"))
                .thenReturn(Flux.just("Xin ", "chào"));

        var type = new ParameterizedTypeReference<ServerSentEvent<
                StreamingController.StreamEvent>>() {};

        FluxExchangeResult<ServerSentEvent<StreamingController.StreamEvent>> result =
                webTestClient.get()
                        .uri(uriBuilder -> uriBuilder
                                .path("/api/assistant/stream")
                                .queryParam("prompt", "hello")
                                .build())
                        .exchange()
                        .expectStatus().isOk()
                        .expectHeader().contentTypeCompatibleWith(
                                MediaType.TEXT_EVENT_STREAM)
                        .returnResult(type);

        StepVerifier.create(result.getResponseBody())
                .assertNext(event -> assertEquals("delta", event.data().type()))
                .assertNext(event -> assertEquals("delta", event.data().type()))
                .assertNext(event -> assertEquals("completed", event.data().type()))
                .verifyComplete();
    }
}
```

Đây là ví dụ cho ứng dụng WebFlux và phiên bản Spring Boot có hỗ trợ test slice tương ứng. Tùy phiên bản, annotation mock bean có thể được thay bằng cơ chế bean override mới hơn. Nếu endpoint dùng Spring MVC, cấu hình và cách test streaming có thể khác.

## 14. Kiểm thử lỗi và stream rỗng ở tầng controller

Với event contract ở phần trước, có thể kiểm tra lỗi sau một phần dữ liệu:

```java
@Test
void mapsPartialFailureToErrorEvent() {
    when(service.stream("partial"))
            .thenReturn(Flux.concat(
                    Flux.just("đã nhận một phần"),
                    Flux.error(new IllegalStateException("provider failed"))));

    var type = new ParameterizedTypeReference<ServerSentEvent<
            StreamingController.StreamEvent>>() {};
    var result = webTestClient.get()
            .uri(uriBuilder -> uriBuilder.path("/api/assistant/stream")
                    .queryParam("prompt", "partial").build())
            .exchange()
            .expectStatus().isOk()
            .returnResult(type);

    StepVerifier.create(result.getResponseBody())
            .assertNext(event -> assertEquals("delta", event.data().type()))
            .assertNext(event -> {
                assertEquals("error", event.data().type());
                assertEquals("STREAM_FAILED", event.data().code());
            })
            .verifyComplete();
}
```

Với stream rỗng, service chuyển `Flux.empty()` thành `EmptyModelStreamException`, do đó controller phát event `error` có code `EMPTY_STREAM`. Test cần xác nhận không có event `completed` trong trường hợp này.

Trong test thật, mỗi test nên tự cấu hình mock trước khi gọi endpoint và lấy `FluxExchangeResult` riêng. Đoạn trên minh họa phần assertion sau khi response đã được tạo; không dùng lại result của test khác.

## 15. Kiểm thử cancellation qua HTTP

Unit test với `Flux.create` chứng minh Reactor cancellation. Để kiểm tra cả endpoint, cấu hình gateway fake phát một chunk rồi chờ consumer:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingCancellationHttpTest {

    @Test
    void clientCancellationReachesStreamingGateway() {
        AtomicBoolean upstreamCancelled = new AtomicBoolean(false);
        StreamingGateway gateway = prompt -> Flux.create(sink -> {
            sink.onCancel(() -> upstreamCancelled.set(true));
            sink.next("chunk đầu");
        });

        var service = new StreamingAssistantService(gateway);
        var controller = new StreamingController(service);
        WebTestClient client = WebTestClient.bindToController(controller).build();
        var type = new ParameterizedTypeReference<ServerSentEvent<
                StreamingController.StreamEvent>>() {};

        var result = client.get()
                .uri("/api/assistant/stream?prompt=cancel")
                .exchange()
                .expectStatus().isOk()
                .returnResult(type);

        StepVerifier.create(result.getResponseBody())
                .expectNextCount(1)
                .thenCancel()
                .verify(Duration.ofSeconds(1));

        assertTrue(upstreamCancelled.get());
    }
}
```

Test dùng `WebTestClient.bindToController` để xác minh cancellation ở ranh giới WebFlux trong cùng tiến trình. Dùng một server WebFlux thực trong integration test khi cần xác minh việc client ngắt socket thực sự làm subscription phía server bị hủy; test in-process không chứng minh mọi proxy hoặc network layer đều truyền disconnect tức thời.

## 16. Kiểm thử adapter với HTTP server giả lập

Unit test gateway fake không kiểm tra cách Spring AI provider adapter giải mã giao thức streaming. Để kiểm tra adapter, dùng HTTP server giả lập như MockWebServer hoặc WireMock và trả về response theo đúng giao thức của provider đang dùng.

Các kịch bản nên mô phỏng:

- SSE hợp lệ với nhiều event/chunk và event kết thúc.
- Response stream không có content event.
- Chunk chứa chuỗi rỗng hoặc khoảng trắng.
- Provider trả lỗi HTTP trước khi bắt đầu stream.
- Kết nối đóng đột ngột sau một vài event.
- Event payload sai JSON hoặc thiếu field bắt buộc.
- Client cancel khi response vẫn đang mở.
- Header hoặc content type không đúng hợp đồng.

Định dạng SSE của provider không giống nhau. Hãy dùng fixture đúng với adapter/model integration đang kiểm tra; không tự giả định một frame chung cho mọi nhà cung cấp. Không cần gọi API provider thật cho từng nhánh lỗi.

## 17. Không retry mù quáng sau partial output

Nếu stream lỗi trước chunk đầu tiên, policy có thể cho phép retry khi lỗi tạm thời và còn deadline. Nếu stream đã phát một phần nội dung, retry rồi nối dữ liệu mới có thể tạo câu trả lời trùng lặp hoặc không nhất quán.

Test cần xác minh policy cụ thể:

- Lỗi retryable trước chunk đầu có thể tạo attempt mới theo số lần giới hạn.
- Lỗi sau chunk đầu không tự động nối stream mới vào nội dung cũ.
- Nếu sản phẩm cho phép retry sau partial output, client phải nhận attempt ID mới hoặc event reset để xóa phần cũ trước khi hiển thị kết quả mới.
- Cancellation của người dùng không kích hoạt retry.
- Lỗi validation hoặc lỗi không retryable không tạo attempt mới.

Không chỉ kiểm tra số lần gọi mock; cần kiểm tra chuỗi event đến client để chắc chắn không có nội dung từ hai attempt bị trộn.

## 18. Kiểm thử tính không tất định của model

Model có thể tạo nội dung khác nhau giữa các lần chạy dù prompt giống nhau. Unit test cho logic streaming không nên phụ thuộc vào một câu trả lời chính xác của model thật.

Nên kiểm tra các thuộc tính ổn định:

- Publisher phát dữ liệu theo đúng contract.
- Chunk được giữ đúng thứ tự và ghép không mất dấu cách.
- Stream kết thúc bằng complete hoặc error theo policy.
- Empty, blank chunk, timeout và cancellation được phân biệt.
- Event SSE có loại và schema đúng.
- Không phát nội dung sau cancellation.

Với evaluation test dùng model thật, đánh giá tiêu chí ở mức nội dung như độ liên quan, độ đầy đủ, độ an toàn hoặc cấu trúc; không so sánh chuỗi output tuyệt đối trừ khi bài toán có kết quả xác định. Ghi model/version, prompt version và điều kiện chạy để có thể so sánh.

## 19. Các lỗi thường gặp trong test streaming

| Lỗi test | Vì sao không tốt | Cách cải thiện |
| --- | --- | --- |
| Dùng `Thread.sleep()` để chờ chunk | Test chậm và dễ flaky. | Dùng `StepVerifier`, virtual time hoặc tín hiệu đồng bộ. |
| Không đặt timeout cho `verify()` | Test có thể treo vô hạn. | Dùng `verify(Duration)` ở test bất đồng bộ. |
| Chỉ test `Flux.just(...)` | Bỏ qua empty, error, timeout và cancellation. | Tạo test riêng cho từng terminal behavior. |
| Coi `Flux.empty()` giống `Flux.just("")` | Bỏ sót khác biệt giữa không có phần tử và chunk rỗng. | Kiểm thử hai trường hợp độc lập. |
| Chỉ test lỗi trước chunk đầu | Không phát hiện lỗi sau partial output. | Dùng `Flux.concat(data, Flux.error(...))`. |
| Chỉ kiểm tra controller trả 200 | Không xác nhận event sequence hoặc error contract. | Đọc response body bằng `StepVerifier`. |
| Mock toàn bộ ChatClient fluent chain ở mọi test | Test dễ phụ thuộc implementation và khó bảo trì. | Tách gateway interface, mock ở ranh giới service. |
| Không xác minh cancellation upstream | Có thể tiếp tục tiêu tốn tài nguyên sau khi client rời đi. | Gắn hook cancellation và kiểm thử integration. |
| Assert nội dung model thật tuyệt đối | Test phụ thuộc đầu ra không tất định. | Dùng fake cho contract test và evaluation cho chất lượng. |

## 20. Checklist kiểm thử streaming

- Có test cho stream phát nhiều chunk và hoàn tất bình thường.
- Có test cho `Flux.empty()` và chunk `""` riêng biệt.
- Có test cho chunk chỉ chứa khoảng trắng để bảo toàn ranh giới nội dung.
- Có test lỗi trước chunk đầu tiên.
- Có test lỗi sau một hoặc nhiều chunk.
- Có test timeout khi stream im lặng.
- Có test cancellation và xác minh upstream nhận cancellation.
- Có test backpressure nếu ứng dụng dựa vào demand.
- Có test SSE status, content type, event order và event error.
- Có integration test với HTTP server giả lập cho provider adapter.
- Có giới hạn thời gian cho mọi test có thể chờ.
- Không retry cancellation hoặc nối partial output với attempt mới ngoài policy.
- Không dùng output cố định của model thật làm oracle cho unit test.

## Ghi nhớ

Streaming là một chuỗi tín hiệu reactive, không chỉ là một chuỗi text được chia nhỏ. `StepVerifier` giúp kiểm tra thứ tự chunk, hoàn tất, lỗi, timeout, demand và cancellation. Cần phân biệt `Flux.empty()` với chunk rỗng hoặc chunk khoảng trắng; mỗi trường hợp có ý nghĩa riêng và phải theo policy ứng dụng.

Tách `ChatClient` sau một gateway để unit test service bằng publisher giả lập. Dùng `WebTestClient` kiểm tra HTTP/SSE contract và HTTP server giả lập kiểm tra provider adapter. Đặc biệt xác minh cancellation được truyền upstream và lỗi sau partial output không làm trộn các attempt. Test contract nên xác nhận tín hiệu và cấu trúc ổn định, còn chất lượng văn bản sinh được đánh giá bằng evaluation phù hợp với tính không tất định của model.

## Câu hỏi tự kiểm tra

1. Phân biệt `Flux.empty()`, `Flux.just("")` và `Flux.just("   ")`.
2. `StepVerifier` có thể kiểm tra những tín hiệu nào của một `Flux`?
3. Vì sao cần test riêng lỗi trước chunk đầu và lỗi sau partial output?
4. Làm thế nào xác minh cancellation được truyền đến nguồn upstream?
5. Vì sao `timeout(Duration)` trên Flux thường không thay thế deadline tổng của request?
6. Nên kiểm tra điều gì bằng unit test, WebTestClient và HTTP server giả lập?
