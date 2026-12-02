# Khác biệt giữa phản hồi đầy đủ và phản hồi theo luồng

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt lời gọi đồng bộ trả về một `ChatResponse` hoàn chỉnh với lời gọi streaming trả về dữ liệu theo thời gian.
- Sử dụng `ChatClient.call()` và `ChatClient.stream()` trong Spring AI.
- Hiểu vai trò của `Flux<String>` và `Flux<ChatResponse>` trong luồng phản hồi.
- Thiết kế endpoint HTTP để gửi nội dung tăng dần đến client.
- Xử lý hoàn tất, lỗi giữa luồng, hủy kết nối, backpressure và việc lưu kết quả cuối.
- Chọn chế độ phù hợp với trải nghiệm người dùng, metadata cần thu thập và yêu cầu vận hành.

## Hai cách nhận phản hồi từ mô hình

Khi ứng dụng gửi một prompt đến chat model, có hai cách phổ biến để nhận kết quả.

**Phản hồi đầy đủ (blocking/full response):** ứng dụng chờ lời gọi hoàn tất rồi nhận một `ChatResponse`. Khi đó có thể đọc generation, assistant message, nội dung text và metadata mà provider trả về. Cách này phù hợp khi nghiệp vụ cần toàn bộ kết quả trước khi xử lý hoặc trả response HTTP.

**Phản hồi theo luồng (streaming):** ứng dụng nhận các phần nội dung khi model đang sinh câu trả lời. Spring AI biểu diễn luồng bằng API reactive, thường là `Flux`. Client có thể hiển thị từng phần ngay khi nhận được thay vì đợi model hoàn tất.

Hai cách có thể dùng cùng một `ChatModel` và cùng một prompt. Khác biệt chính nằm ở cách dữ liệu được phát ra và cách ứng dụng xử lý vòng đời phản hồi.

## Phản hồi đầy đủ với `call()`

Với `ChatModel`, lời gọi `call(Prompt)` trả về `ChatResponse` sau khi request hoàn tất:

```java
Prompt prompt = new Prompt(
    new UserMessage("Giải thích ngắn gọn Spring AI là gì.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Với `ChatClient`, có thể lấy nội dung trực tiếp:

```java
String answer = chatClient.prompt()
    .user("Giải thích ngắn gọn Spring AI là gì.")
    .call()
    .content();
```

Nếu cần metadata hoặc danh sách generation, lấy `ChatResponse` đầy đủ:

```java
ChatResponse response = chatClient.prompt()
    .user("Nêu ba lợi ích của Spring AI.")
    .call()
    .chatResponse();
```

Trong chế độ này, service thường xử lý kết quả sau khi model kết thúc lượt sinh. Ví dụ, ứng dụng có thể validate structured output, lưu bản tóm tắt hoặc tạo response DTO trước khi trả về client.

### Luồng xử lý phản hồi đầy đủ

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as Spring Boot Service
    participant S as Spring AI
    participant M as Chat Model
    C->>A: Gửi câu hỏi
    A->>S: call(prompt)
    S->>M: Gửi prompt
    Note over M: Model sinh toàn bộ nội dung
    M-->>S: Kết quả hoàn chỉnh
    S-->>A: ChatResponse
    A->>A: Kiểm tra và tạo DTO
    A-->>C: Trả response hoàn chỉnh
```

Ưu điểm của cách này là dễ xử lý như một đơn vị dữ liệu: ứng dụng có thể kiểm tra response, đọc usage và finish metadata, sau đó mới quyết định có trả kết quả hay không. Đổi lại, người dùng phải chờ đến khi model hoàn tất mới nhìn thấy câu trả lời.

## Streaming với `stream()`

`ChatClient` cung cấp `stream()` để nhận dữ liệu theo thời gian. Khi chỉ cần các phần text, dùng `.content()`:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Giải thích Spring AI và đưa ra một ví dụ sử dụng ChatClient.")
    .stream()
    .content();
```

`Flux<String>` là một publisher của Project Reactor có thể phát ra nhiều chuỗi theo thời gian. Mỗi phần tử là một đoạn nội dung mà adapter chuyển tiếp từ luồng phản hồi. Một chunk không nhất thiết tương ứng với một từ, một câu hoặc đúng một token của model. Ranh giới chunk phụ thuộc provider, giao thức truyền tải và adapter.

Nếu cần các đối tượng phản hồi thay vì chỉ text, dùng `.chatResponse()`:

```java
Flux<ChatResponse> responseEvents = chatClient.prompt()
    .user("Nêu các bước tích hợp Spring AI vào ứng dụng.")
    .stream()
    .chatResponse();
```

Luồng `ChatResponse` có thể chứa generation và metadata tăng dần theo cách provider cung cấp. Không giả định mỗi phần tử trong `Flux<ChatResponse>` là một response hoàn chỉnh độc lập giống như kết quả của `call()`.

Với API cấp thấp, `StreamingChatModel` cũng cung cấp phương thức `stream(Prompt)` trả về luồng `ChatResponse` trong các phiên bản Spring AI hỗ trợ API này. Hãy dùng đúng abstraction và package của release dự án.

## So sánh hai chế độ

| Tiêu chí | Phản hồi đầy đủ | Streaming |
|---|---|---|
| API `ChatClient` | `.call()` | `.stream()` |
| Kết quả thường dùng | `ChatResponse` hoặc `String` qua `.content()` | `Flux<ChatResponse>` hoặc `Flux<String>` |
| Thời điểm nhận nội dung | Sau khi lượt sinh hoàn tất | Nhận từng phần khi dữ liệu đến |
| Trải nghiệm người dùng | Chờ rồi nhận câu trả lời | Có thể hiển thị nội dung dần dần |
| Xử lý nghiệp vụ | Dễ validate toàn bộ trước khi trả kết quả | Cần xử lý cả phần đã gửi và lỗi có thể xảy ra sau đó |
| Metadata | Thường đọc từ response cuối | Có thể đến ở event cuối hoặc phụ thuộc provider |
| Hủy request | Hủy lời gọi đang chờ theo cơ chế client/runtime | Có thể hủy subscription và yêu cầu dừng luồng nguồn nếu adapter hỗ trợ |
| Tích hợp HTTP | Response JSON thông thường | Thường dùng Server-Sent Events hoặc cơ chế streaming tương đương |
| Phù hợp | Phân loại, trích xuất, tác vụ cần object hoàn chỉnh | Chat tương tác, giải thích dài, nội dung cần hiển thị sớm |

Streaming không tự làm model sinh nhanh hơn. Nó giúp người dùng nhận được phần đầu tiên sớm hơn khi provider hỗ trợ phát dữ liệu tăng dần. Tổng thời gian model hoàn tất vẫn phụ thuộc model, prompt, mạng và giới hạn provider.

## Streaming cần được hỗ trợ ở các lớp liên quan

Để streaming hoạt động đầu cuối, nhiều thành phần phải phối hợp:

1. Model/runtime phải có khả năng phát nội dung tăng dần.
2. Provider API phải cung cấp endpoint hoặc giao thức streaming cho request đó.
3. Spring AI adapter phải hỗ trợ ánh xạ giao thức thành luồng reactive.
4. Service phải trả hoặc chuyển tiếp `Flux` thay vì chờ gom toàn bộ nội dung.
5. HTTP server và client phải hỗ trợ kiểu truyền dữ liệu tăng dần.

Chỉ gọi `.stream()` không thể bổ sung streaming cho model hoặc endpoint không hỗ trợ. Trước khi triển khai, cần xác minh model, provider, adapter và phiên bản Spring AI có hỗ trợ streaming cho loại request đang dùng hay không.

## Hiển thị streaming qua REST API

Một service có thể trả `Flux<String>` trực tiếp:

```java
@Service
public class AiChatService {

    private final ChatClient chatClient;

    public AiChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public Flux<String> streamAnswer(String question) {
        return chatClient.prompt()
            .user(question)
            .stream()
            .content();
    }
}
```

Controller có thể công bố luồng dưới dạng Server-Sent Events (SSE):

```java
@RestController
@RequestMapping("/api/ai")
public class AiChatController {

    private final AiChatService aiChatService;

    public AiChatController(AiChatService aiChatService) {
        this.aiChatService = aiChatService;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@RequestParam String question) {
        return aiChatService.streamAnswer(question);
    }
}
```

Với SSE, server gửi các event liên tiếp trên cùng một kết nối HTTP. Client có thể đọc từng event và nối nội dung để hiển thị. Nếu cần event có kiểu rõ ràng, có thể trả `Flux<ServerSentEvent<String>>` và gắn event name hoặc ID theo hợp đồng API.

Đối với câu hỏi dài hoặc chứa dữ liệu nhạy cảm, cân nhắc dùng `POST` thay vì đặt toàn bộ prompt trong query string. Query string có thể xuất hiện trong access log, lịch sử trình duyệt hoặc hệ thống proxy.

## Phân biệt chunk, token và câu hoàn chỉnh

Một chunk streaming là đơn vị dữ liệu được adapter phát ra. Nó có thể chứa một phần từ, nhiều từ hoặc phần văn bản dài hơn. Không nên dựa vào ranh giới chunk để:

- Tách câu hoặc đoạn văn.
- Giả định một chunk luôn là một token.
- Parse JSON ngay khi chunk đầu tiên đến.
- Thực thi lệnh hoặc cập nhật trạng thái theo nội dung chưa hoàn chỉnh.

Nếu ứng dụng cần một object JSON cuối cùng, hãy tích lũy nội dung và chỉ parse sau khi luồng hoàn tất, hoặc dùng cơ chế streaming có cấu trúc được hỗ trợ rõ ràng. Trong suốt luồng, UI có thể hiển thị text tạm thời nhưng không nên xem đó là dữ liệu đã được xác thực.

## Tích lũy nội dung khi cần lưu kết quả cuối

Một số ứng dụng muốn hiển thị từng chunk nhưng vẫn cần lưu toàn bộ câu trả lời sau khi hoàn tất. Khi đó, có thể tích lũy các phần text trong phạm vi subscription rồi lưu khi luồng hoàn tất.

Ví dụ minh họa với repository reactive:

```java
public Flux<String> streamAndStore(String conversationId, String question) {
    return Flux.defer(() -> {
        StringBuilder completeText = new StringBuilder();

        Flux<String> chunks = chatClient.prompt()
            .user(question)
            .stream()
            .content();

        return chunks
            .doOnNext(completeText::append)
            .concatWith(Flux.defer(() ->
                conversationRepository
                    .saveAssistantMessage(conversationId, completeText.toString())
                    .thenMany(Flux.<String>empty())
            ));
    });
}
```

Ví dụ giả định `conversationRepository.saveAssistantMessage(...)` trả về `Mono<Void>` và chỉ lưu khi luồng hoàn tất bình thường. `Flux.defer(...)` tạo bộ đệm riêng cho mỗi subscription, tránh dùng chung một `StringBuilder` giữa nhiều request. Nếu luồng lỗi hoặc bị hủy, đoạn lưu cuối không chạy như một lần hoàn tất thành công.

Trong ứng dụng thật, cần quyết định cách ghi nhận luồng bị gián đoạn: có thể lưu trạng thái `INCOMPLETE` cùng request ID hoặc bỏ phần text dở dang. Không lưu nội dung một phần như câu trả lời hoàn chỉnh. Nếu repository là blocking, không gọi trực tiếp trên event loop; hãy dùng adapter hoặc scheduler phù hợp.

## Metadata trong streaming

Nếu chỉ dùng `.content()`, ứng dụng nhận các đoạn text và không giữ toàn bộ thông tin response. Khi cần metadata, hãy dùng `.chatResponse()` và kiểm tra những event mà adapter phát ra.

Một số thông tin như usage token hoặc finish reason có thể chỉ có ở event cuối, có thể vắng mặt hoặc được ánh xạ khác nhau giữa các provider. Không cộng usage từ từng chunk một cách tùy tiện; hãy dùng metadata được provider định nghĩa và tránh đếm trùng.

Nếu ứng dụng cần ghi nhận cả nội dung và metadata cuối, hãy thiết kế bộ xử lý stream để phân biệt event chứa text với event chứa thông tin kết thúc. Cấu trúc cụ thể phụ thuộc phiên bản Spring AI và provider. Integration test cần xác minh hành vi thực tế trước khi dựa vào metadata trong luồng.

## Hủy kết nối và cancellation

Người dùng có thể đóng tab, chuyển trang hoặc nhấn nút dừng khi model vẫn đang sinh nội dung. Khi đó, subscription của client có thể bị hủy.

Ứng dụng nên:

- Cho phép cancellation lan từ HTTP client đến subscription reactive.
- Giải phóng tài nguyên và dừng công việc nguồn nếu adapter/provider hỗ trợ.
- Không tiếp tục lưu câu trả lời như một kết quả hoàn chỉnh sau khi client hủy.
- Ghi nhận trạng thái bị hủy nếu nghiệp vụ cần theo dõi.
- Không giữ các buffer lớn hoặc trạng thái request trong bean singleton.

Khả năng hủy request phía provider phụ thuộc adapter và giao thức. Việc client ngắt kết nối không bảo đảm provider dừng tính phí ngay lập tức. Hãy xác minh hành vi của provider đang dùng và theo dõi request còn chạy sau cancellation.

## Backpressure và giới hạn tài nguyên

`Flux` hỗ trợ mô hình backpressure của Reactive Streams, cho phép subscriber điều tiết lượng dữ liệu muốn nhận. Tuy nhiên, cách áp dụng ngược đến socket hoặc model provider phụ thuộc adapter và transport. Một số tầng có thể buffer dữ liệu trước khi subscriber tiêu thụ.

Khi thiết kế streaming, cần:

- Giới hạn số stream đồng thời theo người dùng hoặc tenant.
- Đặt timeout cho thời gian chờ kết nối và toàn bộ lượt sinh.
- Giới hạn độ dài prompt và token đầu ra.
- Tránh buffer không giới hạn khi tích lũy nội dung.
- Theo dõi số chunk, thời gian đến chunk đầu tiên và tổng thời gian hoàn tất.
- Xử lý client chậm hoặc ngắt kết nối.

Không nên dùng `.collectList()` hoặc gom toàn bộ chunk nếu mục tiêu là chuyển tiếp dữ liệu ngay lập tức, trừ khi ứng dụng cần kết quả đầy đủ để xử lý sau.

## Xử lý lỗi giữa luồng

Trong phản hồi đầy đủ, lỗi thường được nhận trước khi ứng dụng có một response hoàn chỉnh. Trong streaming, lỗi có thể xảy ra sau khi một số chunk đã được gửi đến client. Vì vậy, client có thể đã hiển thị một phần câu trả lời nhưng không nhận được phần kết thúc.

Có thể xử lý lỗi reactive ở service:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .onErrorResume(error -> {
            log.warn("AI stream failed: {}", error.getClass().getSimpleName());
            return Flux.error(new AiStreamingException("Không thể hoàn tất câu trả lời", error));
        });
}
```

`AiStreamingException` là exception do ứng dụng định nghĩa. Ví dụ này chuyển lỗi sang loại nội bộ để tầng API xử lý. Không gửi stack trace, API key hoặc thông báo nhạy cảm từ provider ra client.

Với SSE, có thể định nghĩa hợp đồng event riêng như `chunk`, `complete` và `error`. Nếu lỗi xảy ra sau khi response HTTP đã bắt đầu, server thường không thể đổi status code như một response JSON thông thường; cần gửi event lỗi theo giao thức đã thống nhất hoặc đóng luồng. Client phải biết phân biệt kết thúc bình thường và kết thúc do lỗi.

Không tự động retry trong suốt sau khi đã phát một phần nội dung. Nếu retry tạo ra một câu trả lời mới, client có thể nhận các chunk bị lặp hoặc hai câu trả lời nối vào nhau. Nếu cần retry, hãy định nghĩa rõ event báo bắt đầu lại, ID lượt sinh và cách client bỏ nội dung cũ.

## Chọn chế độ theo use case

| Use case | Chế độ phù hợp | Lý do |
|---|---|---|
| Phân loại ticket thành enum | Phản hồi đầy đủ | Cần kiểm tra toàn bộ object trước khi định tuyến. |
| Trích xuất dữ liệu hóa đơn | Phản hồi đầy đủ | Cần parse, validate và đối chiếu các trường trước khi lưu. |
| Trợ lý chat trên giao diện web | Streaming | Người dùng có thể đọc phần đầu trong khi model tiếp tục sinh. |
| Tạo bản giải thích dài | Streaming | Hiển thị dần giúp giảm cảm giác chờ đợi. |
| Tạo nội dung cần phê duyệt | Có thể streaming để xem trước, nhưng chỉ chấp nhận sau khi hoàn tất và kiểm tra | Phần hiển thị tạm thời chưa phải kết quả đã xác thực. |
| Tác vụ chạy nền hoặc batch | Thường phản hồi đầy đủ | Có thể xử lý kết quả sau khi hoàn tất mà không cần giữ kết nối người dùng. |

Quyết định dựa trên cách sử dụng kết quả. Nếu bước sau cần một object hợp lệ, phản hồi đầy đủ thường đơn giản hơn. Nếu mục tiêu chính là trải nghiệm tương tác, streaming có thể hữu ích.

## Kiểm thử streaming

Unit test có thể kiểm tra luồng bằng `StepVerifier` của Reactor:

```java
StepVerifier.create(aiChatService.streamAnswer("Giải thích Spring AI."))
    .expectNext("Spring ")
    .expectNext("AI giúp tích hợp mô hình.")
    .verifyComplete();
```

Đây là test dùng nguồn `Flux` giả hoặc mock, không gọi model thật. Các trường hợp nên kiểm tra:

- Luồng phát nhiều chunk theo đúng thứ tự.
- Luồng hoàn tất bình thường.
- Luồng phát lỗi sau một số chunk.
- Subscriber hủy subscription.
- Client chậm và cơ chế buffer/backpressure.
- Nội dung tích lũy chỉ được lưu khi hoàn tất theo chính sách.
- Event SSE báo lỗi hoặc hoàn tất theo hợp đồng API.

Integration test với provider thật cần xác minh endpoint thực sự phát dữ liệu tăng dần, thời điểm chunk đầu tiên, metadata cuối và cancellation. Không chỉ kiểm tra rằng method trả về `Flux`; một `Flux` vẫn có thể chỉ phát một phần tử sau khi toàn bộ response đã được gom.

Vì nội dung model không tất định, không so sánh nguyên văn các chunk với một câu trả lời cố định trong integration test. Hãy kiểm tra thứ tự, số lượng tối thiểu khi phù hợp, việc hoàn tất, cấu trúc và các thuộc tính nghiệp vụ.

## Quan sát hoạt động streaming

Các chỉ số hữu ích gồm:

- **Time to first chunk:** thời gian từ lúc nhận request đến khi client nhận phần nội dung đầu tiên.
- **Total generation time:** tổng thời gian đến khi luồng hoàn tất.
- **Chunk count và byte count:** số lượng và kích thước dữ liệu được phát.
- **Cancellation rate:** tỷ lệ người dùng hủy trước khi hoàn tất.
- **Stream error rate:** tỷ lệ luồng lỗi sau khi bắt đầu.
- **Token usage và chi phí:** dùng metadata provider trả về khi có.
- **Concurrent streams:** số luồng đang hoạt động cùng lúc.

Gắn request ID để liên kết controller, service và provider. Không log toàn bộ prompt, nội dung chunk hoặc dữ liệu cá nhân nếu không có lý do và chính sách lưu giữ rõ ràng. Nếu cần debug, ưu tiên metadata đã giảm nhạy cảm và giới hạn quyền truy cập log.

## Ghi nhớ

- `.call()` trả kết quả sau khi model hoàn tất; `.stream()` cho phép nhận dữ liệu theo thời gian qua `Flux`.
- `.stream().content()` phù hợp khi cần text; `.stream().chatResponse()` phù hợp khi cần các đối tượng response và metadata mà adapter phát ra.
- Chunk không nhất thiết là một token hoặc một câu hoàn chỉnh; không parse hay thực thi dữ liệu chưa hoàn tất.
- Streaming cần model, provider, adapter, server và client cùng hỗ trợ.
- Xử lý cancellation, backpressure, lỗi sau khi đã phát chunk và chính sách lưu kết quả cuối.
- Không retry trong suốt sau khi đã gửi một phần nội dung nếu chưa có giao thức bắt đầu lại rõ ràng.
- Kiểm thử bằng `StepVerifier` và integration test provider; theo dõi thời gian chunk đầu, tổng thời gian, lỗi, cancellation và usage.
