# Sử dụng stream để nhận kết quả theo luồng

Với một lời gọi chat thông thường, ứng dụng chờ mô hình tạo xong câu trả lời rồi mới nhận kết quả. Khi dùng streaming, ứng dụng nhận các phần nội dung trong lúc mô hình đang sinh. Người dùng có thể bắt đầu đọc sớm hơn, đặc biệt với câu trả lời dài hoặc tác vụ cần thời gian xử lý.

Spring AI cung cấp API streaming qua `ChatClient`. Thay vì dùng `call()`, ứng dụng dùng `stream()` và chọn nhận các phần văn bản bằng `content()` hoặc các phản hồi có cấu trúc bằng `chatResponse()`. Các API này trả về `Flux`, phù hợp với cách xử lý bất đồng bộ của Reactor và Spring WebFlux.

Bài học này hướng dẫn tạo luồng nội dung, trả kết quả qua HTTP Server-Sent Events (SSE), xử lý lỗi và hủy luồng, tích lũy các phần phản hồi khi cần lưu, đồng thời kiểm thử hành vi streaming.

Sau bài học, bạn có thể:

- Phân biệt lời gọi hoàn chỉnh bằng `call()` và lời gọi streaming bằng `stream()`.
- Nhận các phần văn bản qua `Flux<String>`.
- Nhận phản hồi có cấu trúc qua `Flux<ChatResponse>`.
- Trả nội dung tăng dần cho client bằng WebFlux và SSE.
- Xử lý lỗi, timeout, hủy luồng và áp lực ngược (backpressure).
- Phân biệt chunk trung gian với câu trả lời hoàn chỉnh.
- Kiểm thử luồng streaming mà không phụ thuộc nội dung sinh cố định.

## 1. Streaming hoạt động như thế nào?

Trong chế độ không streaming, ứng dụng gửi prompt và chờ response hoàn chỉnh. Trong chế độ streaming, provider phát các phần kết quả theo thời gian; Spring AI chuyển chúng thành các phần tử trong `Flux`.

~~~text
Không streaming:
Ứng dụng -> gửi prompt -> chờ model -> nhận toàn bộ response

Streaming:
Ứng dụng -> gửi prompt -> nhận chunk 1 -> chunk 2 -> chunk 3 -> ...
                                         -> luồng hoàn tất hoặc lỗi
~~~

Một chunk không nhất thiết tương ứng với đúng một token. Provider có thể gộp nhiều token thành một phần dữ liệu, hoặc chia nội dung theo cách riêng. Vì vậy, nên gọi chúng là chunk/phần nội dung thay vì giả định mỗi event là một token.

Luồng tổng quát:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Spring Boot
    participant S as Spring AI ChatClient
    participant P as Provider / Model
    C->>A: HTTP request
    A->>S: prompt().stream()
    S->>P: Gửi prompt dạng streaming
    P-->>S: Chunk 1
    S-->>A: Flux item 1
    A-->>C: SSE event 1
    P-->>S: Chunk 2
    S-->>A: Flux item 2
    A-->>C: SSE event 2
    P-->>S: Chunk cuối
    S-->>A: Flux item cuối
    A-->>C: SSE event cuối
    P-->>S: Hoàn tất
    S-->>A: Complete signal
    A-->>C: Kết thúc response
~~~

Streaming giúp giảm thời gian chờ trước khi người dùng thấy nội dung đầu tiên. Nó không nhất thiết làm tổng thời gian sinh ngắn hơn; model vẫn cần thời gian để tạo toàn bộ câu trả lời.

## 2. Phân biệt `call()` và `stream()`

Hai cách gọi phục vụ hai trải nghiệm khác nhau:

| API | Kiểu kết quả phổ biến | Khi phù hợp |
|---|---|---|
| `call().content()` | `String` | Chỉ cần nội dung văn bản hoàn chỉnh. |
| `call().chatResponse()` | `ChatResponse` | Cần generation và metadata sau khi model hoàn tất. |
| `stream().content()` | `Flux<String>` | Muốn nhận văn bản tăng dần. |
| `stream().chatResponse()` | `Flux<ChatResponse>` | Muốn xử lý các phần phản hồi có cấu trúc và metadata có sẵn trong từng event. |

Ví dụ gọi thông thường:

~~~java
String answer = chatClient.prompt()
    .user("Giải thích Spring AI ChatClient.")
    .call()
    .content();
~~~

Ví dụ streaming:

~~~java
Flux<String> chunks = chatClient.prompt()
    .user("Giải thích Spring AI ChatClient.")
    .stream()
    .content();
~~~

Điểm khác biệt chính là kiểu dữ liệu và thời điểm ứng dụng nhận nội dung. `call()` phù hợp khi cần xử lý kết quả như một đơn vị hoàn chỉnh. `stream()` phù hợp khi muốn chuyển từng phần đến giao diện hoặc xử lý luồng theo thời gian.

## 3. Nhận nội dung qua `stream().content()`

`content()` là lựa chọn đơn giản khi ứng dụng chỉ cần văn bản:

~~~java
public Flux<String> streamAnswer(
        ChatClient chatClient,
        String question) {

    return chatClient.prompt()
        .system("""
            Bạn là trợ lý kỹ thuật.
            Trả lời bằng tiếng Việt, rõ ràng và theo từng ý.
            """)
        .user(question)
        .stream()
        .content();
}
~~~

Phương thức trả về `Flux<String>`. Mỗi phần tử chứa một phần nội dung nhận được từ luồng. Client có thể hiển thị các phần này nối tiếp nhau để tạo hiệu ứng văn bản xuất hiện dần.

Không nên gọi `subscribe()` bên trong service chỉ để bắt đầu luồng rồi trả về một kết quả khác. Hãy trả `Flux` cho tầng gọi để framework quản lý subscription, tín hiệu hoàn tất, lỗi và hủy luồng. Cũng không gọi `block()` trong luồng xử lý WebFlux vì thao tác này biến lời gọi bất đồng bộ thành chờ đồng bộ.

### 3.1. Tích lũy các chunk thành một chuỗi

Đôi khi ứng dụng vẫn cần toàn bộ nội dung, chẳng hạn để lưu câu trả lời sau khi sinh xong. Có thể thu thập các chunk:

~~~java
Mono<String> completeAnswer = chatClient.prompt()
    .user("Viết hướng dẫn ngắn về Spring AI.")
    .stream()
    .content()
    .collectList()
    .map(chunks -> String.join("", chunks));
~~~

Cách này vẫn nhận dữ liệu từ API streaming nhưng chỉ phát ra một chuỗi sau khi luồng hoàn tất. Nó hữu ích khi cần lưu bản hoàn chỉnh, nhưng không còn truyền nội dung tăng dần đến người dùng ở bước cuối.

Nếu cần vừa hiển thị từng chunk vừa lưu toàn bộ, có thể dùng các toán tử Reactor phù hợp để quan sát và tích lũy dữ liệu trong cùng pipeline. Hãy tránh chia sẻ một mutable `StringBuilder` giữa nhiều request; mỗi subscription cần trạng thái riêng.

## 4. Nhận `ChatResponse` theo luồng

Khi cần nhiều hơn văn bản, dùng `stream().chatResponse()`:

~~~java
Flux<ChatResponse> responses = chatClient.prompt()
    .user("Giải thích cách hoạt động của ChatModel.")
    .stream()
    .chatResponse();
~~~

Mỗi phần tử là một `ChatResponse` tương ứng với một event/phần phản hồi. Tùy provider, generation có thể chứa một phần text, metadata hoặc dữ liệu khác. Có thể lấy text nếu generation và output tồn tại:

~~~java
Flux<String> chunks = responses
    .mapNotNull(response -> {
        Generation generation = response.getResult();
        if (generation == null || generation.getOutput() == null) {
            return null;
        }
        return generation.getOutput().getText();
    })
    .filter(text -> !text.isBlank());
~~~

Ví dụ trên minh họa cách lấy phần text và bỏ event không có text. Trong ứng dụng thực tế, không nên vứt bỏ metadata cần thiết; hãy xử lý riêng usage, finish reason hoặc thông tin provider nếu chúng có mặt. Một số metadata chỉ xuất hiện ở event cuối hoặc không được provider hỗ trợ trong streaming.

Chọn `content()` khi chỉ cần chuỗi văn bản. Chọn `chatResponse()` khi cần giữ cấu trúc phản hồi, quan sát generation hoặc metadata. Đừng giả định mọi event đều chứa đầy đủ thông tin như response cuối cùng của chế độ `call()`.

## 5. Trả streaming qua HTTP bằng Server-Sent Events

Server-Sent Events (SSE) là cách phổ biến để server gửi các event một chiều đến trình duyệt qua HTTP. Với Spring WebFlux, controller có thể trả về `Flux` và khai báo media type `text/event-stream`.

Ví dụ controller dưới đây giả định ứng dụng chạy với Spring WebFlux, thường thông qua `spring-boot-starter-webflux`.

Ví dụ controller tối giản:

~~~java
@RestController
@RequestMapping("/api/chat")
public class ChatStreamController {

    private final ChatClient chatClient;

    public ChatStreamController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping(
        value = "/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(@RequestParam String message) {
        return chatClient.prompt()
            .user(message)
            .stream()
            .content();
    }
}
~~~

Controller trả `Flux` trực tiếp để WebFlux chuyển các phần tử thành dữ liệu streaming. Không tự tạo thread rồi ghi từng phần vào response nếu framework đã quản lý luồng reactive.

Nếu cần phân biệt event nội dung với event lỗi, có thể trả `ServerSentEvent<String>`:

~~~java
@GetMapping(
    value = "/stream-events",
    produces = MediaType.TEXT_EVENT_STREAM_VALUE
)
public Flux<ServerSentEvent<String>> streamEvents(
        @RequestParam String message) {

    return chatClient.prompt()
        .user(message)
        .stream()
        .content()
        .map(chunk -> ServerSentEvent.builder(chunk)
            .event("chunk")
            .build())
        .onErrorResume(error -> {
            log.warn("Chat stream failed", error);
            return Flux.just(
                ServerSentEvent.builder(
                    "Không thể hoàn tất câu trả lời. Vui lòng thử lại."
                ).event("stream-error").build()
            );
        });
}
~~~

Ví dụ trên gửi một event `stream-error` an toàn khi luồng gặp lỗi. Trong production, cần quyết định rõ liệu response có nên kết thúc sau event lỗi hay dùng một định dạng event riêng có mã lỗi và request ID. Không gửi stack trace, API key hoặc thông tin nhạy cảm về client.

SSE là luồng một chiều từ server đến client. Nếu giao diện cần gửi message mới hoặc thao tác hai chiều liên tục, client có thể gửi HTTP request riêng cho mỗi lượt; WebSocket là lựa chọn khác khi ứng dụng thực sự cần giao tiếp hai chiều liên tục.

## 6. Nhận SSE ở phía trình duyệt

Với endpoint GET đơn giản, trình duyệt có thể dùng `EventSource`:

~~~javascript
const source = new EventSource("/api/chat/stream?message=" +
  encodeURIComponent("Giải thích Spring AI"));

source.onmessage = (event) => {
  appendText(event.data);
};

source.onerror = () => {
  source.close();
};
~~~

Nếu server đặt tên event như `chunk` và `stream-error`, client có thể đăng ký theo tên. Tên `stream-error` giúp phân biệt lỗi nghiệp vụ của luồng với event `error` mà EventSource dùng để báo trạng thái kết nối:

~~~javascript
source.addEventListener("chunk", (event) => {
  appendText(event.data);
});

source.addEventListener("stream-error", (event) => {
  showStreamError(event.data);
  source.close();
});
~~~

Đoạn code minh họa phía trình duyệt. Với yêu cầu gửi prompt trong POST body hoặc truyền thông tin xác thực tùy chỉnh, `EventSource` mặc định có giới hạn về method và header; có thể dùng `fetch()` đọc response stream hoặc một thư viện SSE hỗ trợ cấu hình request. Không đặt API key của provider trong JavaScript phía client.

## 7. Xử lý lỗi trong quá trình streaming

Lỗi có thể xảy ra trước chunk đầu tiên hoặc sau khi client đã nhận một phần nội dung. Các nguyên nhân thường gặp:

- Credential không hợp lệ hoặc hết hạn.
- Provider giới hạn tốc độ, quota hoặc số request đồng thời.
- Timeout, lỗi mạng hoặc kết nối bị đóng.
- Model không hỗ trợ tính năng hoặc tham số được yêu cầu.
- Client ngắt kết nối trước khi model hoàn tất.
- Lỗi chuyển đổi response hoặc lỗi trong pipeline Reactor.

Có thể xử lý lỗi bằng toán tử Reactor:

~~~java
public Flux<String> streamWithErrorHandling(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .onErrorMap(error ->
            new ChatStreamException("Không thể tạo câu trả lời", error)
        );
}
~~~

Ở tầng HTTP, có thể ánh xạ lỗi sang event hoặc mã trạng thái phù hợp. Nếu lỗi xảy ra trước khi response streaming bắt đầu, server có thể trả HTTP error bình thường. Nếu response đã gửi header và chunk đầu tiên, không thể đổi status HTTP ban đầu; khi đó cần giao thức event để báo lỗi và kết thúc luồng.

Không nên tự động retry mọi lỗi. Nếu đã phát một phần nội dung rồi retry toàn bộ request, người dùng có thể nhận nội dung lặp hoặc hai câu trả lời khác nhau nối vào nhau. Chỉ retry khi có thể xác định request chưa phát dữ liệu hoặc client có cơ chế nhận diện attempt và thay thế phần cũ.

## 8. Hủy luồng và xử lý client disconnect

Người dùng có thể đóng trang, chuyển cuộc hội thoại hoặc bấm dừng khi model đang sinh. Khi subscription bị cancel, Reactor truyền tín hiệu hủy ngược qua pipeline; khả năng dừng request ở provider còn phụ thuộc integration và giao thức cụ thể.

Ứng dụng nên:

- Không giữ tài nguyên hoặc subscription sau khi client đã ngắt kết nối.
- Không tiếp tục ghi dữ liệu vào response đã đóng.
- Ghi nhận trạng thái cancelled riêng với completed và failed.
- Giải phóng semaphore, slot đồng thời hoặc tài nguyên theo request.
- Kiểm tra hành vi hủy của provider đang dùng thay vì giả định model luôn dừng ngay lập tức.

Ở phía client, việc gọi `EventSource.close()` hoặc hủy reader của fetch sẽ dừng việc nhận dữ liệu. Server/framework sẽ xử lý disconnect; service không nên tạo một subscription độc lập nằm ngoài vòng đời request.

## 9. Backpressure, timeout và giới hạn đồng thời

`Flux` hỗ trợ mô hình backpressure của Reactor: subscriber có thể điều tiết số phần tử yêu cầu. Tuy nhiên, tốc độ phát dữ liệu của provider, adapter và transport có thể khác nhau; một số lớp có thể buffer dữ liệu. Cần đo hành vi thực tế khi tải tăng.

Các điểm vận hành:

1. Giới hạn số stream đồng thời theo quota và năng lực provider.
2. Đặt timeout kết nối và timeout tổng phù hợp với tác vụ.
3. Giới hạn độ dài prompt và output token để tránh stream kéo dài bất thường.
4. Theo dõi thời gian đến chunk đầu tiên, thời gian giữa các chunk và tổng thời gian.
5. Áp dụng giới hạn tốc độ theo người dùng hoặc tenant.
6. Giải phóng tài nguyên khi hoàn tất, lỗi hoặc bị hủy.
7. Kiểm tra proxy/load balancer có buffering hoặc timeout làm mất tính streaming không.

Không nên dùng `publishOn` hoặc buffer lớn một cách tùy tiện chỉ để che vấn đề tốc độ tiêu thụ. Các toán tử đó có thể thay đổi cách phân phối dữ liệu và mức sử dụng bộ nhớ. Chỉ điều chỉnh sau khi quan sát pipeline và xác định nút thắt.

## 10. Lưu câu trả lời sau khi stream hoàn tất

Nếu cần lưu nội dung hội thoại, chỉ nên đánh dấu câu trả lời là hoàn chỉnh sau khi luồng phát tín hiệu complete. Một luồng lỗi sau vài chunk không phải một câu trả lời thành công.

Ví dụ tích lũy và lưu sau khi hoàn tất:

~~~java
public Mono<String> generateAndStore(
        String conversationId,
        String question) {

    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .collectList()
        .map(chunks -> String.join("", chunks))
        .flatMap(answer ->
            conversationStore.appendAssistantMessage(
                conversationId, answer
            ).thenReturn(answer)
        );
}
~~~

`conversationStore` là service lưu trữ do ứng dụng định nghĩa. Ví dụ này đợi stream hoàn tất rồi mới ghi một assistant message. Trong hệ thống thực tế, cần xác thực quyền sở hữu conversation trước khi lưu, xử lý trường hợp câu trả lời rỗng và đảm bảo không ghi hai lần nếu client retry.

Nếu cần lưu tiến độ từng phần, hãy dùng trạng thái riêng như `IN_PROGRESS`, `COMPLETED`, `FAILED` hoặc `CANCELLED`. Khi lỗi hoặc hủy, giữ dấu hiệu cho biết nội dung chỉ là partial để các lượt sau không hiểu nhầm nó là câu trả lời đầy đủ.

## 11. Tool calling và structured output khi streaming

Streaming văn bản phù hợp để hiển thị nội dung tăng dần. Nhưng không phải mọi loại output đều nên xử lý như chuỗi văn bản:

- Tool call có thể được phát qua các phần metadata hoặc cấu trúc riêng; không thực thi chỉ vì một đoạn text trông giống JSON.
- Structured output có thể chưa hợp lệ cho đến khi toàn bộ response được nhận.
- JSON đang được sinh dở có thể thiếu dấu ngoặc hoặc trường bắt buộc.
- Nội dung đa phương thức có thể có kiểu dữ liệu khác text chunk.

Nếu model tạo tool call, ứng dụng cần chờ và xử lý cấu trúc tool call theo API của Spring AI/provider, xác thực tên tool, tham số và quyền rồi mới thực thi. Không kích hoạt thao tác nhạy cảm dựa trên một chunk chưa hoàn chỉnh.

Với JSON hoặc DTO, thường nên tích lũy response hoàn chỉnh rồi mới parse và validate. Nếu muốn hiển thị tiến độ trong lúc sinh, có thể phát event trạng thái riêng nhưng vẫn giữ bước xác nhận cấu trúc ở cuối.

## 12. Bảo mật nội dung streaming

Nội dung được hiển thị dần vẫn cần được xử lý như dữ liệu không đáng tin cậy:

- Escape nội dung khi đưa vào DOM; không gắn trực tiếp chunk vào `innerHTML`.
- Không thực thi code, SQL hoặc command do model sinh.
- Không gửi credential hoặc dữ liệu nhạy cảm trong prompt nếu không cần.
- Áp dụng kiểm duyệt/validation phù hợp với tác vụ trước hoặc trong khi phát nội dung.
- Xem xét việc buffer một phần nội dung nếu cần kiểm tra trước khi hiển thị.
- Không log toàn bộ stream nếu nội dung có thể chứa dữ liệu cá nhân.

Moderation sau khi nhận toàn bộ câu trả lời không thể ngăn người dùng nhìn thấy các chunk đầu tiên. Với tác vụ có yêu cầu kiểm soát nội dung cao, cần thiết kế cách kiểm tra từng phần hoặc trì hoãn hiển thị đến khi đủ nội dung để kiểm duyệt.

## 13. Kiểm thử streaming

Unit test nên tập trung vào hành vi của pipeline:

- Chunk được phát theo đúng thứ tự.
- Luồng hoàn tất thì nội dung được tích lũy đúng.
- Lỗi giữa chừng được truyền hoặc ánh xạ đúng.
- Client cancellation được xử lý và tài nguyên được giải phóng.
- Luồng rỗng không làm service lưu một câu trả lời giả.
- Lỗi không bị biến thành nội dung thành công.

Ví dụ dùng `StepVerifier` để kiểm tra một Flux do service tạo ra:

~~~java
StepVerifier.create(service.streamAnswer("Xin chào"))
    .expectNext("Xin ")
    .expectNext("chào")
    .verifyComplete();
~~~

Test trên giả định service được cấu hình để phát hai chunk cố định từ mock hoặc fake ChatClient. Không gọi model thật trong unit test này.

Kiểm tra lỗi:

~~~java
StepVerifier.create(service.streamWithErrorHandling("Câu hỏi"))
    .expectError(ChatStreamException.class)
    .verify();
~~~

Integration test có thể dùng provider thật để xác nhận cấu hình streaming và HTTP SSE hoạt động. Vì nội dung không tất định và chunk boundary có thể thay đổi, không nên yêu cầu model luôn phát đúng một số chunk hoặc một chuỗi chia đoạn cố định. Hãy kiểm tra response có dữ liệu, luồng kết thúc hợp lệ, lỗi được thể hiện đúng và nội dung cuối đáp ứng tiêu chí nghiệp vụ.

## 14. Quan sát và chẩn đoán luồng

Các số liệu hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Time to first chunk | Thời gian từ lúc nhận request đến chunk đầu tiên. |
| Inter-chunk delay | Khoảng thời gian giữa các chunk. |
| Stream duration | Tổng thời gian của luồng. |
| Chunks received | Số phần nội dung đã nhận. |
| Completion/cancellation/error count | Số luồng hoàn tất, bị hủy hoặc lỗi. |
| Token usage | Usage do provider báo cáo, nếu có. |
| Concurrent streams | Số luồng đang hoạt động cùng lúc. |

Nên gắn request ID và model/provider vào log để truy vết. Không ghi API key, access token hoặc toàn bộ nội dung người dùng nếu không có nhu cầu và biện pháp bảo vệ phù hợp.

Khi stream chậm, kiểm tra thời gian kết nối provider, thời gian đến chunk đầu, khoảng cách chunk, buffering ở proxy và tốc độ tiêu thụ của client. Khi stream mất giữa chừng, kiểm tra timeout, disconnect, giới hạn provider và lỗi trong Reactor pipeline.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Client chỉ nhận dữ liệu khi model hoàn tất | Dùng `call()`, `collectList()` hoặc proxy đang buffer response. | Dùng `stream()` và kiểm tra cấu hình transport/proxy. |
| Controller trả về một chuỗi thay vì luồng | Đã gọi `block()` hoặc tích lũy kết quả trước khi trả. | Trả `Flux` trực tiếp từ endpoint WebFlux. |
| Stream kết thúc mà không có câu trả lời | Model/provider trả nội dung rỗng hoặc lỗi trước chunk đầu. | Kiểm tra response, log lỗi và nhánh rỗng. |
| Nội dung bị lặp sau retry | Retry toàn bộ request sau khi đã phát một phần. | Không retry mù; quản lý attempt ID và trạng thái partial. |
| Lưu câu trả lời chưa hoàn chỉnh | Ghi từng chunk nhưng không theo dõi trạng thái kết thúc. | Chỉ đánh dấu COMPLETED khi Flux complete. |
| Client đóng nhưng request vẫn chạy | Cancellation không truyền tới provider hoặc có subscription độc lập. | Kiểm tra cancellation chain và hành vi integration. |
| SSE không phân biệt chunk với lỗi | Chỉ phát text event mặc định. | Dùng event name hoặc payload có type rõ ràng. |

## 16. Bài tập thực hành

Xây dựng endpoint chat streaming bằng Spring Boot:

1. Tạo `ChatClient` từ `ChatClient.Builder`.
2. Viết service trả về `Flux<String>` bằng `stream().content()`.
3. Tạo WebFlux endpoint có `produces = text/event-stream`.
4. Viết client nhận SSE và nối các chunk vào vùng hiển thị đã escape.
5. Thêm event lỗi riêng và không gửi stack trace về trình duyệt.
6. Thử đóng kết nối giữa chừng và quan sát cancellation.
7. Thêm chức năng tích lũy chunk, chỉ lưu assistant message sau khi stream complete.
8. Kiểm thử thứ tự chunk, lỗi và hoàn tất bằng `StepVerifier`.
9. Ghi nhận time to first chunk, tổng thời gian và số luồng đồng thời.

So sánh trải nghiệm `call().content()` với `stream().content()` trên cùng một câu hỏi. Ghi lại thời gian đến nội dung đầu tiên, tổng thời gian và hành vi khi client ngắt kết nối.

## 17. Những điểm cần nhớ

- `call()` trả kết quả sau khi hoàn tất; `stream()` phát kết quả tăng dần qua `Flux`.
- `stream().content()` phù hợp khi chỉ cần các phần văn bản.
- `stream().chatResponse()` phù hợp khi cần cấu trúc phản hồi và metadata.
- Một chunk không nhất thiết là một token hoặc một câu hoàn chỉnh.
- WebFlux có thể trả `Flux` trực tiếp qua SSE với `text/event-stream`.
- Không gọi `block()` hoặc tự `subscribe()` trong service của request streaming.
- Xử lý lỗi, timeout, cancellation và backpressure như các trạng thái riêng.
- Chỉ lưu câu trả lời hoàn chỉnh khi luồng phát tín hiệu complete; đánh dấu partial khi lỗi hoặc bị hủy.
- Không thực thi tool call hoặc parse structured output từ nội dung chưa hoàn chỉnh.
- Kiểm thử hành vi luồng và trạng thái thay vì phụ thuộc số chunk hay câu trả lời cố định.
