# Sử dụng StreamingChatModel cho kết quả theo luồng

Khi gọi model bằng `ChatModel.call(Prompt)`, ứng dụng chờ model hoàn thành rồi mới nhận `ChatResponse`. Với `StreamingChatModel`, model có thể trả kết quả thành nhiều phần qua `Flux`, giúp giao diện hiển thị nội dung dần dần và người dùng không phải chờ toàn bộ câu trả lời mới thấy phản hồi đầu tiên.

Trong Spring AI, `ChatModel` mở rộng `StreamingChatModel`, vì vậy một chat model có thể cung cấp cả lời gọi đồng bộ lẫn streaming. API streaming nhận `Prompt` và trả `Flux<ChatResponse>`; overload nhận `String` trả `Flux<String>` để dùng nhanh khi chỉ cần văn bản. Bài này sử dụng API Spring AI 2.1.0 và Reactor.

## 1. StreamingChatModel là gì?

`StreamingChatModel` là abstraction dành cho việc nhận phản hồi chat theo luồng. Thay vì trả một response hoàn chỉnh, phương thức `stream(...)` trả về một `Flux`, tức một publisher có thể phát ra nhiều phần tử theo thời gian.

Hai phương thức chính của hợp đồng API:

```java
Flux<String> stream(String message);
Flux<ChatResponse> stream(Prompt prompt);
```

Phương thức nhận `String` là overload tiện ích mặc định; phương thức nhận `Prompt` trả các đối tượng `ChatResponse` để ứng dụng đọc cả nội dung và metadata.

`ChatModel` kế thừa `StreamingChatModel` đồng thời cung cấp `call(Prompt)`. Vì thế, nếu ứng dụng đã inject một bean `ChatModel`, có thể gọi cả `call(...)` và `stream(...)` trên cùng abstraction.

### 1.1. So sánh call và stream

| Đặc điểm | `call(Prompt)` | `stream(Prompt)` |
|---|---|---|
| Kiểu trả về | `ChatResponse` | `Flux<ChatResponse>` |
| Cách nhận dữ liệu | Một response sau khi xử lý xong | Nhiều chunk theo thời gian |
| Trải nghiệm giao diện | Hiển thị sau khi có kết quả | Có thể hiển thị dần khi dữ liệu đến |
| Xử lý dữ liệu | Đọc một response | Tiêu thụ từng chunk và có thể tổng hợp lại |
| Phù hợp khi | Cần kết quả hoàn chỉnh để xử lý tiếp | Muốn phản hồi sớm hoặc chuyển tiếp nội dung trực tiếp |

Streaming không có nghĩa mỗi phần tử luôn tương ứng đúng một token. Một chunk có thể chứa một phần từ, một từ, nhiều từ hoặc metadata. Kích thước chunk phụ thuộc provider, model và giao thức streaming.

## 2. Luồng dữ liệu khi streaming

Ứng dụng tạo `Prompt`, gọi `StreamingChatModel.stream(prompt)`, rồi tiêu thụ các phần tử `ChatResponse` khi chúng được phát ra.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Controller
    participant S as Service
    participant M as StreamingChatModel
    participant P as Provider / Model
    U->>C: Gửi câu hỏi
    C->>S: streamAnswer(question)
    S->>M: stream(Prompt)
    M->>P: Gửi request streaming
    loop Mỗi chunk được tạo
        P-->>M: Phần response
        M-->>S: ChatResponse chunk
        S-->>C: Text delta
        C-->>U: Hiển thị nội dung mới
    end
    P-->>M: Kết thúc luồng
    M-->>S: Complete
```

Mỗi chunk thường chứa một `Generation` và `AssistantMessage` tương ứng. Trong luồng văn bản thông thường, có thể lấy phần text mới qua `response.getResult().getOutput().getText()`. Một số chunk có thể chỉ chứa metadata hoặc loại message part khác nên phần text có thể rỗng.

## 3. Gọi StreamingChatModel trực tiếp

### 3.1. Tạo service trả về Flux<String>

Ví dụ sau dùng `ChatModel` và trả các phần văn bản cho tầng gọi:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAnswerService {

    private final ChatModel chatModel;

    public StreamingAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public Flux<String> streamAnswer(String question) {
        Prompt prompt = new Prompt(question);

        return chatModel.stream(prompt)
            .map(response -> response.getResult()
                .getOutput()
                .getText())
            .filter(text -> !text.isEmpty());
    }
}
```

Ở đây, `chatModel.stream(prompt)` trả về `Flux<ChatResponse>`. Mỗi response được ánh xạ thành phần text mới. `.filter(...)` bỏ các chunk không có text, chẳng hạn chunk chỉ mang metadata.

Có thể inject trực tiếp interface `StreamingChatModel` nếu service chỉ cần streaming:

```java
import org.springframework.ai.chat.model.StreamingChatModel;
import reactor.core.publisher.Flux;

private final StreamingChatModel streamingChatModel;

public Flux<String> streamAnswer(String question) {
    return streamingChatModel.stream(question);
}
```

Overload `stream(String)` tiện cho trường hợp chỉ có một user message. Khi cần system message, lịch sử hội thoại hoặc request options, hãy tạo `Prompt` rồi gọi `stream(Prompt)`.

### 3.2. Nhận đầy đủ ChatResponse

Nếu cần metadata hoặc thông tin generation, giữ kiểu `Flux<ChatResponse>` thay vì ánh xạ ngay sang `String`:

```java
public Flux<ChatResponse> streamResponse(String question) {
    return chatModel.stream(new Prompt(question));
}
```

`ChatResponse` có thể chứa generation, metadata và thông tin kết thúc. Với một stream, không nên giả định chunk đầu tiên hoặc một chunk bất kỳ đã đại diện cho toàn bộ câu trả lời.

Trong API Spring AI 2.1.0, `AssistantMessage.getText()` trả phần text của các `TextPart`; nếu message có các part khác mà không có text part thì giá trị text là chuỗi rỗng. Khi cần xử lý reasoning, media hoặc tool call, hãy đọc `getParts()` và xử lý đúng loại part thay vì coi toàn bộ response là văn bản.

## 4. Dùng ChatClient để viết streaming ngắn gọn

`ChatClient` cung cấp API fluent để tạo prompt và chọn kiểu streaming. Khi chỉ cần chuỗi nội dung, có thể dùng `.stream().content()`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class AssistantStreamService {

    private final ChatClient chatClient;

    public AssistantStreamService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> ask(String question) {
        return chatClient.prompt()
            .user(question)
            .stream()
            .content();
    }
}
```

Nếu cần response và metadata, dùng `.stream().chatResponse()`:

```java
Flux<ChatResponse> responses = chatClient.prompt()
    .user("Giải thích cách hoạt động của Spring Bean.")
    .stream()
    .chatResponse();
```

Spring AI còn cung cấp `.chatClientResponse()` để nhận cả `ChatResponse` và execution context của ChatClient, hữu ích khi advisor cung cấp thêm dữ liệu như tài liệu được truy xuất trong RAG.

Phương thức `.stream()` chọn chế độ streaming; lời gọi model thực sự được kích hoạt khi ứng dụng tiêu thụ publisher, chẳng hạn thông qua `.content()` hoặc `.chatResponse()` và có subscription.

## 5. Trả streaming về HTTP client

Một ứng dụng web có thể chuyển `Flux<String>` thành Server-Sent Events (SSE). Với Spring WebFlux, controller có thể trả trực tiếp `Flux` và đặt content type là `text/event-stream`.

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/assistant")
public class AssistantController {

    private final StreamingAnswerService service;

    public AssistantController(StreamingAnswerService service) {
        this.service = service;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@RequestParam String question) {
        return service.streamAnswer(question);
    }
}
```

Client có thể mở kết nối SSE và nhận các event khi server phát ra dữ liệu. Ví dụ endpoint có thể được kiểm tra bằng curl:

```bash
curl -N --get "http://localhost:8080/api/assistant/stream" \
  --data-urlencode "question=Giải thích Spring AI trong ba ý."
```

Tùy ứng dụng, có thể trả `Flux<ServerSentEvent<String>>` để gắn id, event name hoặc metadata riêng cho từng event. Nếu dùng Spring MVC thay vì WebFlux, cần xác nhận cấu hình MVC và cách ghi response streaming phù hợp; ví dụ trên minh họa controller reactive.

### 5.1. SSE và WebSocket

| Cơ chế | Đặc điểm | Khi phù hợp |
|---|---|---|
| Server-Sent Events | Kênh một chiều từ server tới client qua HTTP | Hiển thị câu trả lời streaming |
| WebSocket | Kênh hai chiều, client và server đều có thể gửi dữ liệu | Hội thoại tương tác liên tục hoặc nhiều loại sự kiện hai chiều |

Với trường hợp server chỉ cần đẩy từng phần câu trả lời tới trình duyệt, SSE thường đơn giản hơn. WebSocket phù hợp khi client cần gửi sự kiện trong lúc luồng đang chạy hoặc ứng dụng cần giao thức hai chiều.

## 6. Tích lũy các chunk thành câu trả lời hoàn chỉnh

Streaming cho phép hiển thị từng phần, nhưng một số nghiệp vụ vẫn cần chuỗi hoàn chỉnh để lưu lịch sử, phân tích hoặc chuyển sang bước tiếp theo. Có thể tổng hợp text bằng Reactor sau khi stream kết thúc:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Mono<String> collectAnswer(String question) {
    return chatModel.stream(new Prompt(question))
        .map(response -> response.getResult()
            .getOutput()
            .getText())
        .filter(text -> !text.isEmpty())
        .collectList()
        .map(chunks -> String.join("", chunks));
}
```

`collectList()` giữ các chunk trong bộ nhớ và chỉ phát kết quả sau khi stream hoàn tất. Cách này hữu ích khi cần kết quả cuối, nhưng không phù hợp với câu trả lời rất dài hoặc khi mục tiêu chính là chuyển tiếp nội dung ngay lập tức. Nếu cần hiển thị trực tiếp, hãy trả `Flux` cho tầng HTTP; nếu cần lưu, có thể kết hợp ghi nhận từng chunk và hoàn tất bản ghi khi luồng kết thúc.

Không lấy riêng phần tử đầu tiên bằng `next()` hoặc `take(1)` nếu mục tiêu là toàn bộ câu trả lời. Các chunk sau thường chứa phần nội dung tiếp nối.

## 7. Backpressure, subscription và cancellation

`Flux` tuân theo mô hình reactive streams. Subscriber có thể yêu cầu số lượng phần tử theo nhu cầu (demand), và các operator Reactor cho phép điều tiết cách dữ liệu đi qua pipeline.

Một số điểm cần chú ý:

- **Backpressure**: tránh tích lũy vô hạn chunk trong bộ nhớ. `onBackpressureBuffer()` có thể làm tăng bộ nhớ nếu producer phát nhanh hơn consumer; chỉ dùng buffer có giới hạn và chính sách xử lý khi đầy nếu thật sự cần.
- **Subscription**: publisher chỉ được tiêu thụ khi có subscriber. Trong controller WebFlux, framework quản lý subscription; trong mã imperative, cần chủ động subscribe hoặc chuyển publisher cho một thành phần reactive.
- **Nhiều subscription**: một publisher streaming thường có thể kích hoạt một lần gọi model cho mỗi subscription. Tránh subscribe nhiều lần chỉ để vừa log vừa trả dữ liệu; hãy dùng các operator như `doOnNext` trong cùng pipeline.
- **Cancellation**: khi client ngắt kết nối hoặc subscriber hủy subscription, cancellation có thể truyền ngược tới provider. Việc model dừng sinh ngay hay còn tiếp tục trong thời gian ngắn phụ thuộc implementation và provider.
- **Không block event loop**: tránh gọi `.block()` trong luồng xử lý WebFlux. Giữ pipeline reactive để không chiếm thread phục vụ các request khác.

Reactive backpressure giúp điều phối việc tiêu thụ dữ liệu, nhưng không bảo đảm mọi provider có thể tạm dừng quá trình sinh token theo đúng demand của subscriber. Một số adapter hoặc network client có thể buffer dữ liệu ở tầng dưới.

## 8. Xử lý lỗi và kết thúc luồng

Một stream có thể kết thúc bình thường, bị hủy hoặc kết thúc bằng lỗi. Lỗi có thể phát sinh từ timeout, mất kết nối, xác thực provider, giới hạn tốc độ hoặc lỗi chuyển đổi response.

Có thể gắn các operator để quan sát và ánh xạ lỗi:

```java
import reactor.core.publisher.Flux;

public Flux<String> streamSafely(String question) {
    return chatModel.stream(new Prompt(question))
        .map(response -> response.getResult()
            .getOutput()
            .getText())
        .filter(text -> !text.isEmpty())
        .doOnError(error -> log.warn("Chat streaming failed", error))
        .doFinally(signal -> log.debug("Chat stream finished: {}", signal));
}
```

`doOnError` dùng để quan sát lỗi; nó không tự phục hồi stream. Có thể dùng `onErrorMap` để chuyển lỗi provider thành exception của tầng ứng dụng, hoặc `onErrorResume` để trả một luồng fallback đã được thiết kế rõ ràng.

Ví dụ giả định service đã khai báo logger tên `log`.

Nếu đặt timeout bằng Reactor, hãy hiểu rõ timeout đang áp dụng cho thời gian chờ giữa các tín hiệu hay toàn bộ request. Ngoài timeout của pipeline, cần cấu hình connect/read/request timeout phù hợp trong provider client. Không retry vô hạn một stream đã phát một phần nội dung vì retry có thể tạo một câu trả lời mới và khiến client nhận nội dung lặp hoặc không nhất quán.

Khi kết thúc stream, hãy phân biệt:

- `onComplete`: provider kết thúc luồng bình thường.
- `onError`: luồng kết thúc do lỗi; có thể đã có một phần nội dung được gửi trước đó.
- `cancel`: subscriber chủ động dừng tiêu thụ, ví dụ người dùng đóng trang hoặc nhấn nút dừng.

Giao diện nên có trạng thái phù hợp cho từng trường hợp. Nếu stream lỗi giữa chừng, hãy thông báo câu trả lời chưa hoàn tất thay vì trình bày nội dung một phần như kết quả cuối cùng.

## 9. Xử lý ChatResponse chunk và MessagePart

Trong Spring AI 2.1.0, nội dung message có thể gồm nhiều `MessagePart`, ví dụ `TextPart`, `ReasoningPart`, `ToolCallPart`, `ToolResultPart`, `MediaPart` hoặc `UnknownPart`. Với streaming, các chunk có thể mang part một phần cùng thông tin chỉ mục và cờ `partial`.

Nếu chỉ hiển thị văn bản, `AssistantMessage.getText()` là cách tiện lợi để lấy các text part. Nếu ứng dụng xử lý tool call hoặc dữ liệu đa phương thức, cần đọc cấu trúc part và phân biệt phần đang truyền với nội dung hoàn chỉnh.

Đặc biệt, một `ToolCallPart` đang ở trạng thái partial chỉ là phần delta của tham số tool. Không được thực thi tool từ phần tham số chưa hoàn chỉnh. Khi tự xây dựng vòng lặp tool calling với `StreamingChatModel`, hãy tổng hợp các chunk bằng `MessageAggregator` trước khi kiểm tra tool call hoàn chỉnh. `ChatClient` và các advisor sử dụng cơ chế tổng hợp message để dựng lại nội dung đầy đủ.

Nếu ứng dụng cần metadata hoặc finish reason, không nên chỉ chuyển toàn bộ response thành text rồi bỏ metadata. Hãy giữ `Flux<ChatResponse>` và xử lý generation/metadata theo nhu cầu.

## 10. Structured output và streaming

Streaming JSON hoặc structured output cần cẩn trọng hơn streaming văn bản. Một chunk có thể chỉ chứa một phần chuỗi JSON, chưa đủ để parse thành object hợp lệ.

Quy trình an toàn thường là:

1. Nhận và tích lũy các chunk theo đúng thứ tự.
2. Chờ stream kết thúc bình thường.
3. Parse nội dung hoàn chỉnh bằng converter phù hợp.
4. Validate schema và quy tắc nghiệp vụ.
5. Chỉ sử dụng hoặc lưu object sau khi validation thành công.

`ChatClient.stream()` không cung cấp `.entity()` giống API blocking. Nếu cần Java object, có thể tổng hợp chuỗi streaming rồi chuyển đổi bằng `StructuredOutputConverter` sau khi hoàn tất. Không parse từng chunk như một JSON độc lập trừ khi giao thức đầu ra được thiết kế thành các record độc lập.

## 11. Kiểm thử StreamingChatModel

Có thể kiểm thử pipeline reactive mà không cần gọi provider thật. Một số tiêu chí nên kiểm tra:

- Publisher phát ra nhiều chunk theo đúng thứ tự.
- Nội dung tích lũy khớp với câu trả lời tổng hợp dự kiến.
- Chunk rỗng hoặc metadata-only không làm hỏng pipeline text.
- Lỗi giữa stream được chuyển hoặc quan sát đúng.
- Cancellation kết thúc việc tiêu thụ theo thiết kế.
- Endpoint HTTP trả content type streaming và không đợi toàn bộ nội dung mới phát event.

Ví dụ kiểm thử với Reactor Test:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import java.util.List;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingAnswerServiceTest {

    @Test
    void emitsTextChunksInOrder() {
        ChatModel model = mock(ChatModel.class);
        when(model.stream(any(Prompt.class)))
            .thenReturn(Flux.just(chunk("Xin "), chunk("chào!")));

        StreamingAnswerService service = new StreamingAnswerService(model);

        StepVerifier.create(service.streamAnswer("Xin chào"))
            .expectNext("Xin ")
            .expectNext("chào!")
            .verifyComplete();
    }

    private static ChatResponse chunk(String text) {
        return new ChatResponse(List.of(
            new Generation(new AssistantMessage(text))));
    }
}
```

Hàm `chunk(...)` dựng một `ChatResponse` chứa một generation có nội dung text. Test dùng mock `ChatModel` để kiểm tra service ánh xạ và phát các chunk đúng thứ tự, không cần gọi provider thật.

Không nên kiểm thử model thật bằng cách yêu cầu câu trả lời phải giống hệt từng từ. Đầu ra có thể không tất định; hãy kiểm tra thứ tự chunk, trạng thái kết thúc, khả năng xử lý lỗi và các thuộc tính nội dung quan trọng.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chỉ nhận được phần đầu câu trả lời | Chỉ lấy phần tử đầu hoặc dùng `take(1)` | Tiêu thụ toàn bộ Flux hoặc tích lũy tất cả chunk |
| Không có dữ liệu hiển thị | Chưa có subscription hoặc controller không trả kiểu streaming | Đảm bảo framework tiêu thụ publisher và dùng content type phù hợp |
| Giao diện nhận cả đoạn văn sau một khoảng chờ | Proxy hoặc server đang buffer response | Kiểm tra reverse proxy, compression và cấu hình streaming |
| Lỗi xuất hiện sau khi đã nhận một phần text | Provider/network gặp lỗi giữa luồng | Hiển thị trạng thái chưa hoàn tất và ghi nhận lỗi |
| JSON parse thất bại | Parse từng chunk thay vì nội dung đã tổng hợp | Chờ stream hoàn tất rồi parse và validate |
| Tool chạy với tham số sai hoặc thiếu | Thực thi tool call từ delta partial | Tổng hợp message và chỉ xử lý tool call hoàn chỉnh |
| Server tốn nhiều bộ nhớ | Buffer không giới hạn hoặc giữ toàn bộ stream quá dài | Giới hạn kích thước, số chunk và thời gian xử lý |
| Model vẫn chạy sau khi client rời trang | Cancellation không được truyền hoặc provider không dừng ngay | Kiểm tra subscription lifecycle và hỗ trợ cancellation của adapter |

## 13. Tự kiểm tra kiến thức

1. `StreamingChatModel.stream(Prompt)` trả về kiểu dữ liệu nào và mỗi phần tử đại diện cho điều gì?
2. Vì sao không nên xem mỗi chunk là một token hoặc một câu hoàn chỉnh?
3. `ChatModel` và `StreamingChatModel` có quan hệ kế thừa như thế nào trong Spring AI?
4. Khi nào nên dùng `Flux<String>` và khi nào cần giữ `Flux<ChatResponse>`?
5. Backpressure, cancellation và subscription ảnh hưởng tới một luồng streaming ra sao?
6. Vì sao phải tổng hợp chunk trước khi parse structured output hoặc thực thi tool call?
7. Khi stream phát lỗi sau một phần nội dung, ứng dụng nên thông báo và xử lý như thế nào?

## Kết luận

`StreamingChatModel` cho phép nhận phản hồi AI theo luồng bằng `Flux<ChatResponse>`, còn overload `stream(String)` và `ChatClient.stream().content()` thuận tiện khi chỉ cần text. Ứng dụng cần tiêu thụ mọi chunk theo thứ tự, phân biệt text với metadata hoặc part khác, quản lý subscription, backpressure, cancellation và lỗi. Khi cần kết quả hoàn chỉnh, hãy tổng hợp sau khi stream kết thúc; với JSON hoặc tool calling, chỉ parse hay thực thi sau khi dữ liệu đã được dựng lại và xác thực.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1.0 – ChatClient Responses and Streaming](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 – Streaming Tool Call Arguments](https://docs.spring.io/spring-ai/reference/api/tools.html#streaming-tool-call-arguments)
- [Project Reactor – Flux](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [Spring Framework – Reactive Web](https://docs.spring.io/spring-framework/reference/web/webflux.html)
