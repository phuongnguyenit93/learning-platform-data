# Nhận Flux<String> qua ChatClient

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa gọi mô hình đồng bộ và nhận nội dung theo luồng.
- Dùng `ChatClient.stream().content()` để nhận `Flux<String>`.
- Trả luồng văn bản đến client qua Spring WebFlux và Server-Sent Events (SSE).
- Hiểu subscription, backpressure, cancellation và cách kết thúc một luồng.
- Xử lý lỗi, timeout và trường hợp kết nối bị ngắt sau khi đã gửi một phần nội dung.
- Kiểm thử luồng reactive và quan sát hoạt động streaming trong ứng dụng Spring Boot.

## 1. Streaming là gì?

Với lời gọi đồng bộ, ứng dụng chờ mô hình hoàn tất rồi mới nhận toàn bộ câu trả lời. Cách này đơn giản nhưng người dùng phải đợi đến khi model sinh xong.

Streaming cho phép ứng dụng nhận các phần nội dung khi mô hình đang sinh. Thay vì đợi toàn bộ response, ứng dụng có thể chuyển từng phần đến giao diện để hiển thị dần. Cách này hữu ích với câu trả lời dài, trợ lý hội thoại hoặc giao diện cần phản hồi sớm.

Trong Spring AI, `ChatClient` cung cấp API streaming:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Giải thích Spring AI bằng các bước ngắn gọn.")
        .stream()
        .content();
```

`stream()` bắt đầu một request theo chế độ streaming và `content()` trả về `Flux<String>`. Mỗi phần tử là một đoạn nội dung được nhận từ luồng. Một phần tử không nhất thiết tương ứng với một từ hoặc một token hoàn chỉnh; ranh giới chunk phụ thuộc model, provider, adapter và cách truyền dữ liệu.

## 2. Flux<String> trong Reactor

`Flux<T>` là một publisher của Project Reactor có thể phát không, một hoặc nhiều phần tử rồi kết thúc bằng tín hiệu hoàn tất hoặc lỗi. Với `Flux<String>`, mỗi phần tử là một đoạn văn bản.

Ba loại tín hiệu chính:

- `onNext(value)`: có một chunk văn bản mới.
- `onComplete()`: luồng kết thúc bình thường.
- `onError(error)`: luồng kết thúc do lỗi.

Publisher là lazy theo cách dùng thông thường: việc tạo `Flux` chưa đồng nghĩa request đã được thực thi. Request bắt đầu khi có subscriber đăng ký, chẳng hạn khi WebFlux ghi response ra mạng hoặc khi một test dùng `StepVerifier` subscribe.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant W as WebFlux controller
    participant S as Streaming service
    participant M as Chat model/provider
    C->>W: Gửi yêu cầu
    W->>S: Gọi streamAnswer()
    S-->>W: Trả Flux<String>
    W->>M: Subscribe và gửi request streaming
    loop Khi model sinh nội dung
        M-->>W: Chunk văn bản
        W-->>C: Gửi chunk
    end
    M-->>W: Hoàn tất hoặc lỗi
    W-->>C: Kết thúc response stream
```

Vì `Flux` có thể phát nhiều phần tử theo thời gian, ứng dụng có thể xử lý từng chunk thay vì đợi một chuỗi hoàn chỉnh.

## 3. Tạo streaming service bằng ChatClient

Ví dụ service nhận một câu hỏi và trả về `Flux<String>`:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAssistant {

    private static final Logger log = LoggerFactory.getLogger(StreamingAssistant.class);

    private final ChatClient chatClient;

    public StreamingAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> streamAnswer(String question) {
        return chatClient.prompt()
                .system("""
                        Bạn là trợ lý kỹ thuật.
                        Trả lời bằng tiếng Việt, rõ ràng và theo từng ý.
                        Nếu không đủ dữ liệu, hãy nói rõ giới hạn.
                        """)
                .user(question)
                .stream()
                .content();
    }
}
```

Service không gọi `subscribe()` và không gom các chunk thành một chuỗi. Nó trả publisher cho tầng gọi phía trên quyết định cách tiêu thụ. Cách này giữ được tính reactive và cho phép framework quản lý subscription, cancellation cùng vòng đời response.

Không gọi `.block()` trong luồng xử lý WebFlux để chờ kết quả streaming. Việc block làm mất lợi ích reactive và có thể chiếm thread cần thiết để xử lý các tín hiệu khác.

## 4. Trả Flux<String> qua HTTP bằng WebFlux

Một controller WebFlux có thể trả `Flux<String>` với content type `text/event-stream` để gửi nội dung theo Server-Sent Events:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/assistant")
public class StreamingController {

    private final StreamingAssistant assistant;

    public StreamingController(StreamingAssistant assistant) {
        this.assistant = assistant;
    }

    @PostMapping(
            value = "/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@Valid @RequestBody QuestionRequest request) {
        return assistant.streamAnswer(request.question());
    }

    public record QuestionRequest(
            @NotBlank @Size(max = 4000) String question) {
    }
}
```

Ví dụ này dành cho ứng dụng Spring WebFlux, có dependency WebFlux và Bean Validation phù hợp. Request là JSON `POST`, response là luồng SSE. Nếu dự án đang dùng Spring MVC, cần xác nhận stack web và cơ chế streaming của MVC; không nên giả định chỉ cần đổi return type là mọi cấu hình MVC sẽ hoạt động giống WebFlux.

Framework mã hóa từng phần tử `String` thành dữ liệu SSE. Client nhận các event liên tiếp cho đến khi luồng hoàn tất hoặc kết nối đóng. Với client trình duyệt, `EventSource` nguyên bản chỉ hỗ trợ GET; nếu cần POST kèm JSON body, có thể dùng `fetch()` với `ReadableStream` hoặc một thư viện SSE hỗ trợ POST.

## 5. Streaming khác với trả một chuỗi hoàn chỉnh

Hai cách gọi thường gặp:

```java
// Chờ kết quả hoàn chỉnh
String answer = chatClient.prompt()
        .user(question)
        .call()
        .content();

// Nhận các đoạn nội dung khi chúng được sinh
Flux<String> answerStream = chatClient.prompt()
        .user(question)
        .stream()
        .content();
```

| Tiêu chí | `call().content()` | `stream().content()` |
| --- | --- | --- |
| Kiểu kết quả | `String` | `Flux<String>` |
| Thời điểm nhận nội dung | Sau khi model hoàn tất response | Trong khi model đang sinh |
| Xử lý | Dễ dùng khi cần toàn bộ nội dung | Xử lý từng chunk theo thời gian |
| Hủy giữa chừng | Không có publisher để cancel ở tầng gọi | Subscriber có thể cancel subscription |
| Giao diện HTTP | Thường trả response hoàn chỉnh | Có thể phát SSE hoặc stream body |

Streaming không nhất thiết làm tổng thời gian model sinh xong ngắn hơn. Lợi ích chính là giảm thời gian chờ đến chunk đầu tiên và cho phép giao diện hiển thị tiến độ nội dung.

## 6. Ghép các chunk thành một chuỗi khi cần

Có lúc ứng dụng muốn nhận stream nhưng một bước xử lý tiếp theo vẫn cần toàn bộ nội dung. Có thể gom các phần tử bằng Reactor:

```java
import reactor.core.publisher.Mono;

Mono<String> completeAnswer = assistant.streamAnswer(question)
        .collect(StringBuilder::new, StringBuilder::append)
        .map(StringBuilder::toString);
```

`collect(...)` chỉ phát kết quả sau khi luồng hoàn tất. Vì vậy, cách này không còn cung cấp lợi ích hiển thị từng chunk cho bước tiêu thụ cuối cùng. Nó hữu ích khi cần lưu bản hoàn chỉnh, chạy validation sau sinh hoặc chuyển kết quả sang API chỉ nhận chuỗi.

Nếu cần cả hiển thị dần và lưu nội dung hoàn chỉnh, hãy thiết kế một pipeline có chủ đích để quan sát từng chunk và tích lũy nội dung trong giới hạn bộ nhớ. Không nên mặc định lưu toàn bộ câu trả lời dài vô hạn.

## 7. Subscription, backpressure và cancellation

Reactor dùng subscription để điều khiển việc tiêu thụ publisher. Subscriber có thể yêu cầu số phần tử cần nhận thông qua demand. Đây là cơ chế backpressure giúp phối hợp tốc độ phát và tốc độ tiêu thụ.

Trong WebFlux, framework quản lý subscription khi ghi response. Ứng dụng thường không cần tự gọi `request(n)` hoặc `subscribe()`.

Nếu client đóng tab hoặc ngắt kết nối, subscription có thể bị hủy. Cancellation nên được truyền ngược qua pipeline để adapter dừng đọc response và giải phóng tài nguyên mạng khi được hỗ trợ. Mức độ dừng request phía provider phụ thuộc adapter, HTTP client và dịch vụ; không nên giả định model đã ngừng xử lý ngay lập tức.

Có thể quan sát cancellation mà không ghi nội dung nhạy cảm:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .doOnCancel(() -> log.info("Streaming request was cancelled"));
}
```

`doOnCancel` là hook quan sát, không phải nơi để thực hiện công việc blocking. Nếu cần cleanup tài nguyên riêng, dùng các operator lifecycle phù hợp và bảo đảm cleanup không chặn event loop.

## 8. Xử lý lỗi trong một luồng streaming

Lỗi có thể xảy ra trước chunk đầu tiên hoặc sau khi một phần nội dung đã được gửi. Ví dụ:

- API key sai hoặc model không có quyền truy cập.
- Provider trả rate limit hoặc lỗi máy chủ.
- Kết nối mạng bị ngắt giữa chừng.
- Provider trả chunk sai định dạng.
- Client đóng kết nối khi model vẫn đang sinh.
- Request vượt timeout hoặc giới hạn dịch vụ.

Có thể quan sát lỗi ở cuối publisher:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .doOnError(error -> log.warn(
                    "Streaming model request failed: {}",
                    error.getClass().getSimpleName()));
}
```

Không ghi toàn bộ prompt, response, API key hoặc header xác thực vào log. Dùng correlation ID, provider/model ID, loại lỗi và thời điểm để điều tra.

### Lỗi sau khi đã gửi một phần nội dung

Khi response HTTP đã bắt đầu và một số chunk đã đến client, server thường không thể đổi status code thành một lỗi HTTP mới như lúc chưa gửi body. Nếu publisher kết thúc bằng `onError`, client có thể chỉ thấy stream bị ngắt sau một phần câu trả lời.

Nếu client cần phân biệt hoàn tất, lỗi và dữ liệu, nên định nghĩa giao thức event rõ ràng, ví dụ các loại `delta`, `completed` và `error`, thay vì trộn thông báo lỗi vào cùng chuỗi văn bản. Có thể dùng `Flux<ServerSentEvent<StreamEvent>>` cho một API SSE có kiểu dữ liệu riêng. Cần thống nhất schema event giữa server và client.

Không tự động retry toàn bộ stream sau khi đã phát một phần nội dung nếu điều đó có thể khiến người dùng nhận hai bản trả lời nối vào nhau. Nếu retry được cho phép, cần phát một định danh attempt mới hoặc reset nội dung ở client theo giao thức đã thiết kế.

## 9. Timeout và giới hạn luồng

Streaming cần có giới hạn vận hành rõ ràng:

- Timeout kết nối và timeout đọc response ở HTTP client/provider.
- Giới hạn thời gian không có chunk mới.
- Giới hạn output token và kích thước prompt.
- Giới hạn số request streaming đồng thời theo người dùng hoặc tenant.
- Giới hạn tổng thời gian của phiên stream theo yêu cầu sản phẩm.
- Chính sách cleanup khi client ngắt kết nối.

Ví dụ dùng Reactor `timeout` để kết thúc nếu không có tín hiệu trong khoảng thời gian cấu hình:

```java
import java.time.Duration;

return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(30));
```

Trong ví dụ này, `timeout(Duration)` áp dụng giới hạn thời gian chờ tín hiệu theo semantics của Reactor; nó thường được dùng để phát hiện stream im lặng quá lâu. Nó không thay thế timeout kết nối hoặc timeout tổng của provider. Cấu hình HTTP client và giới hạn nghiệp vụ cần được thiết lập riêng.

Timeout phải phù hợp với độ dài tác vụ và thời gian phản hồi của provider. Một giá trị quá ngắn sẽ ngắt các câu trả lời dài hợp lệ; giá trị quá lớn có thể giữ tài nguyên lâu khi provider gặp sự cố.

## 10. Kiểm thử Flux bằng StepVerifier

`StepVerifier` của Reactor Test cho phép kiểm tra các tín hiệu của publisher mà không cần chạy server thật:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingContractTest {

    @Test
    void emitsChunksInOrderAndCompletes() {
        Flux<String> chunks = Flux.just("Spring ", "AI ", "streaming");

        StepVerifier.create(chunks)
                .expectNext("Spring ")
                .expectNext("AI ")
                .expectNext("streaming")
                .verifyComplete();
    }

    @Test
    void propagatesStreamError() {
        Flux<String> chunks = Flux.concat(
                Flux.just("Một phần nội dung"),
                Flux.error(new IllegalStateException("provider failure")));

        StepVerifier.create(chunks)
                .expectNext("Một phần nội dung")
                .expectError(IllegalStateException.class)
                .verify();
    }
}
```

Hai test này kiểm tra hợp đồng Reactor: thứ tự chunk, tín hiệu hoàn tất và tín hiệu lỗi. Chúng chưa chứng minh Spring AI adapter hoặc provider thật đang phát stream đúng.

Với integration test, dùng endpoint stub hoặc môi trường provider test để xác minh request có bật streaming, chunk được giải mã đúng, response kết thúc và cancellation được xử lý. Có thể dùng `WebTestClient` để kiểm tra content type SSE và body của endpoint WebFlux.

## 11. Những điều cần chú ý khi hiển thị nội dung streaming

Chunk có thể kết thúc ở giữa từ, câu hoặc ký tự hiển thị tùy cách mã hóa và phân đoạn. Client nên nối các phần tử theo đúng thứ tự thay vì giả định mỗi chunk là một câu hoàn chỉnh.

Một số lưu ý giao diện:

- Giữ đúng thứ tự chunk khi cập nhật nội dung.
- Hiển thị trạng thái đang sinh và trạng thái hoàn tất riêng biệt.
- Cho phép người dùng hủy request khi không còn cần câu trả lời.
- Xử lý kết nối bị ngắt và cho phép bắt đầu request mới theo chính sách.
- Không diễn giải chunk cuối cùng là kết luận đã được xác minh.
- Tránh render HTML tùy ý từ nội dung model; encode hoặc sanitize theo ngữ cảnh.

Streaming cũng có giới hạn về kiểm duyệt và validation: nội dung đã gửi đến client không thể thu hồi dễ dàng. Nếu tác vụ cần kiểm tra toàn bộ câu trả lời trước khi hiển thị, hãy buffer, validate rồi mới trả response hoàn chỉnh thay vì stream trực tiếp.

## 12. Bảo mật và quyền riêng tư

Một stream có thể mang dữ liệu nội bộ trong thời gian dài. Cần:

- Xác thực và phân quyền trước khi gọi model.
- Giới hạn kích thước câu hỏi và dữ liệu context.
- Không gửi dữ liệu không cần thiết đến provider.
- Không ghi API key, token xác thực hoặc nội dung nhạy cảm vào log.
- Áp dụng quota và concurrency limit để tránh một người dùng mở quá nhiều stream.
- Cấu hình CORS, TLS và chính sách truy cập endpoint phù hợp.
- Đóng subscription và giải phóng tài nguyên khi client hủy kết nối.

Nếu dùng reverse proxy hoặc API gateway, kiểm tra cấu hình buffering, idle timeout và giới hạn response. Proxy buffer có thể khiến client nhận tất cả nội dung cùng lúc, làm mất lợi ích streaming.

## 13. Ghi nhớ

`ChatClient.stream().content()` trả về `Flux<String>` chứa các chunk văn bản trong khi mô hình sinh nội dung. Publisher chỉ thực thi khi được subscribe; WebFlux có thể quản lý subscription và chuyển các chunk thành SSE cho HTTP client.

Không block hoặc tự subscribe trong service. Hãy để cancellation và backpressure đi qua pipeline, đặt timeout và giới hạn tài nguyên phù hợp, xử lý rõ lỗi xảy ra sau khi đã gửi một phần response. Kiểm thử bằng `StepVerifier` cho hợp đồng reactive và integration test cho adapter/provider. Streaming cải thiện thời điểm người dùng nhận được nội dung, nhưng không tự bảo đảm câu trả lời đúng hoặc an toàn để hiển thị trước khi kiểm tra.

## Câu hỏi tự kiểm tra

1. `ChatClient.stream().content()` trả về kiểu dữ liệu nào và mỗi phần tử biểu diễn điều gì?
2. Vì sao tạo `Flux` chưa có nghĩa request đến provider đã bắt đầu?
3. WebFlux dùng `text/event-stream` để truyền nội dung đến client như thế nào?
4. Backpressure và cancellation có vai trò gì trong streaming?
5. Vì sao lỗi xảy ra sau chunk đầu tiên khó chuyển thành một HTTP status lỗi mới?
6. `StepVerifier` kiểm tra được những tín hiệu nào và cần loại integration test nào để xác minh provider thật?
