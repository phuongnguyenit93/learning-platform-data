# Phân biệt call() với stream() trong luồng RAG

Trong một ứng dụng Retrieval-Augmented Generation (RAG), chat model nhận câu hỏi cùng các đoạn tài liệu đã truy xuất rồi tạo câu trả lời. Spring AI `ChatClient` cung cấp hai cách lấy kết quả phổ biến: `call()` và `stream()`. `call()` phù hợp khi ứng dụng cần nhận kết quả sau khi model hoàn tất; `stream()` phù hợp khi muốn chuyển các phần nội dung đến người dùng ngay khi chúng được tạo ra.

Hai cách gọi này thay đổi cách ứng dụng nhận phản hồi, nhưng không làm thay đổi mục tiêu của RAG: câu trả lời vẫn phải dựa trên bằng chứng truy xuất, giữ citation, tuân thủ quyền truy cập và được kiểm soát chi phí. Khi dùng streaming, ứng dụng còn phải xử lý các phần trả lời chưa hoàn chỉnh, lỗi giữa luồng, người dùng hủy kết nối và backpressure. Việc một chat model hỗ trợ streaming cũng chưa đủ; các advisor trong pipeline phải hỗ trợ đúng kiểu lời gọi.

Bài học thuộc chương **Sinh câu trả lời** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt `ChatClient.call()` và `ChatClient.stream()`.
- Chọn cách gọi phù hợp với API đồng bộ, giao diện tương tác và tác vụ nền.
- Tích hợp RAG advisor vào luồng call và stream.
- Trả nội dung streaming qua reactive endpoint hoặc Server-Sent Events (SSE).
- Xử lý backpressure, cancellation, timeout và lỗi xảy ra giữa luồng.
- Tích lũy nội dung để kiểm tra câu trả lời, citation và định dạng cuối cùng.
- Đánh giá độ trễ, token, chi phí và trải nghiệm người dùng của hai cách gọi.

## 1. Hai cách nhận phản hồi từ ChatClient

`ChatClient` là API fluent của Spring AI để xây dựng prompt và gọi chat model. Sau khi cấu hình nội dung user, system, options và advisor, ứng dụng chọn một trong hai nhánh:

| Cách gọi | Kết quả chính | Mô hình xử lý |
|---|---|---|
| `call()` | Response hoàn chỉnh sau khi model xử lý xong | Request/response đồng bộ; caller chờ kết quả |
| `stream()` | Các phần response được phát dần | Reactive stream; subscriber nhận dữ liệu khi có |

Ví dụ call:

```java
String answer = chatClient.prompt()
    .user("Điều kiện hoàn tiền trong chính sách hiện hành là gì?")
    .call()
    .content();
```

Ví dụ stream:

```java
Flux<String> answerStream = chatClient.prompt()
    .user("Điều kiện hoàn tiền trong chính sách hiện hành là gì?")
    .stream()
    .content();
```

Trong ví dụ thứ nhất, ứng dụng nhận một `String` khi lời gọi hoàn tất. Trong ví dụ thứ hai, ứng dụng nhận một `Flux<String>` phát các phần nội dung theo thời gian. `Flux` là publisher của Project Reactor; dữ liệu chỉ bắt đầu được xử lý khi có subscriber đăng ký.

`call()` không có nghĩa model suy nghĩ theo một cơ chế khác với `stream()`. Khác biệt chủ yếu là cách kết quả được chuyển về ứng dụng. Khả năng streaming phụ thuộc chat model/provider và implementation Spring AI đang dùng.

## 2. call(): lấy câu trả lời hoàn chỉnh

`call()` phù hợp khi ứng dụng cần một kết quả hoàn chỉnh để xử lý tiếp. Ví dụ:

- API nội bộ cần trả về một JSON hoàn chỉnh.
- Tác vụ nền tạo bản tóm tắt rồi lưu vào cơ sở dữ liệu.
- Batch job sinh nội dung và cần kiểm tra toàn bộ response trước khi ghi.
- Quy trình RAG cần xác thực cấu trúc câu trả lời hoặc trích xuất citation trước khi trả kết quả.

Một service đơn giản:

```java
@Service
public class PolicyAnswerService {

    private final ChatClient ragChatClient;

    public PolicyAnswerService(ChatClient ragChatClient) {
        this.ragChatClient = ragChatClient;
    }

    public String answer(String question) {
        return ragChatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Khi `ragChatClient` đã được gắn `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor`, advisor sẽ tham gia vào luồng call theo khả năng mà implementation hỗ trợ. Ứng dụng nhận nội dung cuối sau khi pipeline hoàn tất.

### 2.1. Ưu điểm của call()

- Dễ xử lý toàn bộ câu trả lời như một đơn vị.
- Dễ parse JSON, kiểm tra schema và validate citation trước khi trả về.
- Dễ thực hiện các bước hậu xử lý cần toàn văn bản.
- Hợp với tác vụ nền, batch và API không yêu cầu hiển thị từng token.
- Dễ lưu response hoàn chỉnh và ghi nhận trạng thái thành công/thất bại.

### 2.2. Hạn chế của call()

Người dùng phải chờ đến khi model hoàn thành mới nhận được nội dung. Với câu trả lời dài, thời gian chờ cảm nhận có thể lớn dù model đã bắt đầu sinh token từ trước. Nếu server giữ một request đồng bộ lâu, cần tính đến timeout, thread hoặc connection đang bị giữ và khả năng mở rộng khi có nhiều request đồng thời.

Call đồng bộ cũng không tự giải quyết việc retrieval chậm. Nếu advisor cần embedding câu hỏi và tìm vector trước khi gọi chat model, toàn bộ thời gian đó vẫn nằm trong thời gian chờ của request.

## 3. stream(): nhận nội dung theo từng phần

`stream()` mở luồng phản hồi thay vì đợi toàn bộ nội dung. Với `ChatClient`, các lựa chọn thường gặp là:

```java
Flux<String> content = chatClient.prompt()
    .user(question)
    .stream()
    .content();
```

Hoặc nhận các `ChatResponse` để xử lý thêm metadata, usage hoặc thông tin kết thúc nếu model/provider và API cung cấp:

```java
Flux<ChatResponse> responses = chatClient.prompt()
    .user(question)
    .stream()
    .chatResponse();
```

`content()` thuận tiện khi giao diện chỉ cần nội dung văn bản. `chatResponse()` hữu ích khi cần xử lý cấu trúc response, metadata hoặc thông tin bổ sung theo từng phần. Không phải provider nào cũng gửi đầy đủ usage hoặc finish reason trong mọi chunk; một số thông tin chỉ xuất hiện ở response cuối hoặc trong metadata cuối luồng.

Streaming có thể cải thiện *time to first token*: người dùng nhìn thấy phần trả lời đầu tiên sớm hơn. Tổng thời gian model hoàn tất có thể tương đương hoặc gần với call; streaming không đảm bảo tổng thời gian xử lý ngắn hơn.

### 3.1. Ưu điểm của stream()

- Giao diện có thể hiển thị câu trả lời dần dần.
- Người dùng sớm biết hệ thống đã bắt đầu phản hồi.
- Phù hợp với trợ lý hội thoại, giao diện chat và nội dung dài.
- Có thể xử lý từng phần, cập nhật trạng thái hoặc chuyển dữ liệu qua SSE.
- Có thể dừng việc nhận dữ liệu khi subscriber hủy, nếu tầng transport và provider hỗ trợ cancellation.

### 3.2. Hạn chế của stream()

- Nội dung phát ra có thể chưa phải câu hoàn chỉnh hoặc cấu trúc hoàn chỉnh.
- Lỗi có thể xảy ra sau khi người dùng đã nhìn thấy một phần câu trả lời.
- Khó validate toàn bộ JSON, citation hoặc chính sách trước khi phát nội dung.
- Cần quản lý subscription, cancellation, timeout và backpressure.
- Các advisor hoặc model adapter không hỗ trợ streaming có thể không dùng được trong đường gọi này.

Không nên chọn streaming chỉ vì giao diện trông hiện đại. Nếu ứng dụng phải kiểm tra toàn bộ response trước khi công bố, `call()` có thể phù hợp hơn hoặc cần một thiết kế streaming có bước xác nhận cuối.

## 4. Luồng RAG có call() và stream() như thế nào?

Trong RAG, phần lớn kiến trúc retrieval vẫn giống nhau:

1. Nhận câu hỏi và xác định người dùng, tenant cùng phạm vi quyền.
2. Chạy query transformation nếu cần.
3. Tìm các `Document` trong vector store.
4. Lọc, deduplicate, rerank và chọn context.
5. Đưa câu hỏi cùng context vào chat model.
6. Nhận câu trả lời và tạo citation phù hợp.

Khác biệt là cách bước 5 và 6 trả nội dung về caller. Với call, ứng dụng nhận response sau khi hoàn tất. Với stream, nội dung có thể được phát từng phần khi model sinh ra.

```mermaid
flowchart TD
    Q[Câu hỏi] --> A[RAG advisor]
    A --> T[Query transform nếu cần]
    T --> R[Document retrieval]
    R --> P[Post-process và chọn context]
    P --> M[Chat model]
    M --> C[call: response hoàn chỉnh]
    M --> S[stream: các content delta]
    C --> V[Validate và trả kết quả]
    S --> U[Phát dần qua Flux / SSE]
```

Sơ đồ mô tả một luồng phổ biến. Thời điểm retrieval và context augmentation chạy chính xác phụ thuộc advisor. Một số advisor thực hiện retrieval trước khi bắt đầu stream generation; advisor khác có thể tham gia vào từng phần của stream. Cần xác minh advisor đang dùng hỗ trợ call, stream hay cả hai.

## 5. Tích hợp RAG advisor với call()

Giả sử ứng dụng đã cấu hình `ChatClient` với `QuestionAnswerAdvisor`:

```java
@Bean
ChatClient policyRagChatClient(
        ChatClient.Builder builder,
        QuestionAnswerAdvisor questionAnswerAdvisor) {
    return builder
        .defaultAdvisors(questionAnswerAdvisor)
        .build();
}
```

Lời gọi đồng bộ:

```java
String answer = policyRagChatClient.prompt()
    .system("Trả lời dựa trên tài liệu được cung cấp; nêu rõ khi thiếu bằng chứng.")
    .user("Nhân viên cần báo trước bao lâu khi xin nghỉ phép?")
    .call()
    .content();
```

Advisor thực hiện retrieval và đưa context vào prompt theo cấu hình của nó. Ứng dụng chỉ nhận `answer` sau khi chat model hoàn tất. Nếu cần citation có cấu trúc, phải giữ metadata nguồn và dùng cơ chế lấy retrieval result tương ứng với advisor hoặc tự điều phối retrieval; không giả định `content()` tự động chứa danh sách citation đáng tin cậy.

Nếu sử dụng `RetrievalAugmentationAdvisor`, cần kiểm tra các component bên trong như query transformer, document retriever và post-processor có hỗ trợ đường call hay không. Advisor có thể được cấu hình đúng cho call nhưng chưa chắc tương thích với stream.

## 6. Tích hợp RAG advisor với stream()

Nếu chat model và advisor hỗ trợ streaming, có thể gọi:

```java
Flux<String> answer = policyRagChatClient.prompt()
    .system("Trả lời dựa trên tài liệu được cung cấp; nêu rõ khi thiếu bằng chứng.")
    .user("Nhân viên cần báo trước bao lâu khi xin nghỉ phép?")
    .stream()
    .content();
```

Đầu ra là `Flux<String>`. Ứng dụng có thể chuyển publisher đến WebFlux controller, ghi log metadata theo từng phần hoặc ghép các phần thành văn bản cuối. Không nên gọi `.block()` trước khi trả `Flux`, vì thao tác đó sẽ chờ kết quả và làm mất lợi ích streaming.

### 6.1. Advisor phải hỗ trợ stream

Spring AI advisor có thể có đường xử lý call và đường xử lý stream. Một advisor chỉ hỗ trợ call không tự động trở thành stream-compatible. Khi dùng `stream()`, hãy kiểm tra implementation của advisor có hỗ trợ streaming và cách nó xử lý prompt, context cùng response.

Các điểm cần kiểm tra:

- Advisor có triển khai hợp đồng stream tương ứng của release Spring AI không?
- Retrieval được thực hiện một lần trước khi stream hay bị lặp ở từng phần?
- Query transformer có gọi model đồng bộ bên trong và làm chậm thời điểm phát token đầu tiên không?
- Post-processor có hoàn tất trước khi generation bắt đầu không?
- Advisor có giữ metadata/citation hoặc usage ở phần kết thúc không?
- Thứ tự advisor có giống giữa call và stream không?

Không suy luận khả năng streaming chỉ từ việc class advisor có thể gắn vào `ChatClient`. Kiểm tra tài liệu và mã của đúng release Spring AI, đồng thời viết integration test với model adapter đang triển khai.

## 7. Trả stream qua Spring WebFlux

Với ứng dụng reactive, controller có thể trả `Flux<String>` trực tiếp:

```java
@RestController
@RequestMapping("/api/rag")
public class RagController {

    private final ChatClient ragChatClient;

    public RagController(ChatClient ragChatClient) {
        this.ragChatClient = ragChatClient;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@RequestParam String question) {
        return ragChatClient.prompt()
            .user(question)
            .stream()
            .content();
    }
}
```

`TEXT_EVENT_STREAM_VALUE` cho phép Spring WebFlux truyền nội dung theo kiểu Server-Sent Events. Ví dụ tối giản này minh họa luồng text; production cần xác thực người dùng, kiểm tra quyền, giới hạn độ dài câu hỏi, xử lý lỗi và định dạng event rõ ràng. Với API SSE có metadata, nên trả `Flux<ServerSentEvent<...>>` để phân biệt token, trạng thái, citation và lỗi.

Không nên dùng endpoint GET cho câu hỏi nhạy cảm hoặc dài nếu query string có thể bị ghi vào access log, browser history hay proxy. Có thể dùng POST và cấu hình streaming response theo nhu cầu của client.

### 7.1. SSE với event có kiểu

Một giao thức SSE có thể định nghĩa các event như:

| Event | Nội dung |
|---|---|
| `start` | Request ID, trạng thái bắt đầu |
| `token` | Một phần nội dung văn bản |
| `citation` | Nguồn dẫn đã được backend xác minh |
| `complete` | Luồng kết thúc thành công |
| `error` | Mã lỗi và thông tin an toàn cho client |

Ví dụ minh họa:

```java
public Flux<ServerSentEvent<String>> streamAnswer(String question) {
    Flux<ServerSentEvent<String>> tokens = ragChatClient.prompt()
        .user(question)
        .stream()
        .content()
        .map(part -> ServerSentEvent.builder(part)
            .event("token")
            .build());

    return Flux.concat(
        Flux.just(ServerSentEvent.<String>builder("started")
            .event("start").build()),
        tokens,
        Flux.just(ServerSentEvent.<String>builder("done")
            .event("complete").build())
    );
}
```

Đây là cấu trúc minh họa; trong ứng dụng thực tế, `complete` chỉ được phát khi stream kết thúc bình thường. Nếu stream lỗi, không phát event `complete`. Có thể dùng `onErrorResume` để phát event `error` với mã lỗi đã được làm sạch, sau đó kết thúc luồng. Không gửi stack trace, prompt nội bộ hoặc nội dung tài liệu nhạy cảm cho client.

## 8. Ghép các phần stream thành câu trả lời hoàn chỉnh

Các phần tử do `Flux<String>` phát ra không nhất thiết tương ứng với một từ, câu hoặc đoạn văn hoàn chỉnh. Một phần có thể chỉ chứa vài ký tự, dấu câu hoặc một phần Markdown. Không nên xử lý từng chunk như một câu hoàn chỉnh.

Nếu cần lưu bản trả lời cuối, có thể tích lũy các phần:

```java
String completeAnswer = ragChatClient.prompt()
    .user(question)
    .stream()
    .content()
    .collectList()
    .map(parts -> String.join("", parts))
    .block();
```

Đoạn code trên chờ đến khi stream kết thúc và chỉ phù hợp ở ranh giới đồng bộ như command-line, tác vụ kiểm thử hoặc job nền đã được thiết kế để blocking. Không gọi `.block()` trên event-loop của WebFlux hoặc trong luồng xử lý reactive chính. Nếu cần vừa phát nội dung vừa lưu bản hoàn chỉnh, có thể dùng một subscriber/service có quản lý trạng thái hoặc `doOnNext` để tích lũy, nhưng phải bảo đảm thread-safety và giới hạn bộ nhớ.

Ví dụ dùng `StringBuilder` trong một subscription đơn:

```java
StringBuilder accumulated = new StringBuilder();

Flux<String> stream = ragChatClient.prompt()
    .user(question)
    .stream()
    .content()
    .doOnNext(accumulated::append);
```

`doOnNext` chỉ chạy khi có subscription. Không đọc `accumulated` trước khi stream hoàn tất; nếu nhiều subscription hoặc nhiều request dùng chung builder, dữ liệu có thể bị trộn. Mỗi request phải có vùng tích lũy riêng.

## 9. Citation trong streaming

Citation là một phần của độ tin cậy RAG. Khi stream, model có thể phát nội dung kết luận trước rồi mới phát phần dẫn nguồn, hoặc chia citation thành nhiều chunk. Nếu giao diện hiển thị từng token, người dùng có thể tạm thời nhìn thấy một kết luận trước khi citation xuất hiện.

Có ba cách tổ chức thường gặp:

1. **Citation trong nội dung stream:** model tạo marker nguồn trong câu trả lời. Ứng dụng cần parse marker sau khi có đủ nội dung và xác minh chúng với danh sách nguồn truy xuất.
2. **Citation event riêng:** backend phát event citation từ metadata retrieval đã xác minh. Giao diện hiển thị nguồn độc lập với token text.
3. **Phát nội dung rồi xác nhận cuối:** stream câu trả lời nháp, sau đó phát trạng thái hoàn tất cùng danh sách citation được backend kiểm tra.

Không để model tự tạo URL hoặc page number không có trong metadata. Citation phải được ánh xạ từ `sourceDocumentId`, version, title, page hoặc section của `Document`. Khi người dùng mở nguồn, backend kiểm tra quyền lại.

Nếu sản phẩm yêu cầu không hiển thị nội dung chưa được kiểm chứng, có thể buffer toàn bộ response, validate rồi mới trả về bằng call-style. Nếu ưu tiên phản hồi nhanh, cần thể hiện trạng thái “đang tạo” và chỉ đánh dấu câu trả lời hoàn tất sau khi citation cùng kiểm tra cuối đã thành công.

## 10. Streaming và structured output

Streaming văn bản tự do khá đơn giản; streaming JSON hoặc structured output phức tạp hơn. Một chunk có thể chứa nửa tên trường, dấu ngoặc hoặc giá trị chưa hoàn tất. Client không nên parse từng chunk như một JSON document độc lập.

Nếu cần JSON hợp lệ:

- Dùng output schema hoặc structured output theo API của model.
- Buffer nội dung đến khi kết thúc rồi parse toàn bộ.
- Kiểm tra schema và các ràng buộc nghiệp vụ trước khi lưu hoặc thực thi.
- Nếu parse thất bại hoặc stream bị cắt, đánh dấu response chưa hoàn chỉnh.
- Không thực thi side effect dựa trên một phần JSON chưa được xác nhận.

Với dữ liệu nhạy cảm hoặc tác vụ có side effect, có thể dùng `call()` để nhận và xác thực toàn bộ response trước khi thực hiện hành động. Nếu cần stream để hiển thị tiến độ, hãy tách progress event khỏi dữ liệu lệnh cuối cùng.

## 11. Backpressure và giới hạn bộ đệm

Reactive Streams có cơ chế backpressure để subscriber điều tiết tốc độ nhận dữ liệu. Khi downstream xử lý chậm, hệ thống không nên tích lũy vô hạn dữ liệu trong bộ nhớ.

Trong ứng dụng RAG, cần quan tâm:

- Tốc độ model phát token và tốc độ client nhận/hiển thị.
- Buffer giữa provider, Spring AI, Reactor và HTTP server.
- Giới hạn kích thước response tích lũy nếu cần lưu toàn văn bản.
- Số stream đồng thời và giới hạn connection.
- Hành vi khi browser hoặc mobile client đọc chậm.
- Timeout và cancellation khi subscriber ngừng nhận.

Không dùng `collectList()` cho stream có thể rất dài nếu không có giới hạn. Nếu cần tích lũy, đặt maximum output tokens, maximum characters hoặc maximum duration và xử lý khi vượt giới hạn.

Không gọi `subscribe()` thủ công trong controller rồi trả về một response khác. Hãy trả publisher cho framework quản lý subscription và cancellation. Việc tự subscribe có thể làm mất liên kết giữa vòng đời HTTP request và model stream, khiến công việc tiếp tục sau khi client đã ngắt kết nối.

## 12. Cancellation khi người dùng ngắt kết nối

Người dùng có thể đóng tab, chuyển trang hoặc hủy request giữa lúc model đang sinh câu trả lời. Khi subscriber bị cancel, Reactor có thể truyền tín hiệu hủy qua pipeline; hiệu quả dừng request provider phụ thuộc adapter và HTTP client.

Ứng dụng nên:

- Không tạo subscription độc lập tách khỏi vòng đời request nếu không cần.
- Theo dõi cancellation và giải phóng buffer, timer, tracing scope.
- Kiểm tra model adapter có truyền cancellation đến provider hay không.
- Dừng các bước retrieval hoặc tool chưa bắt đầu nếu có thể.
- Ghi nhận request bị hủy để phân tích chi phí và trải nghiệm.
- Không đánh dấu một response bị hủy là hoàn tất thành công.

Cancellation không đảm bảo provider hoàn tiền hoặc dừng xử lý ngay. Một phần chi phí có thể đã phát sinh trước khi tín hiệu hủy đến. Cần xác minh semantics của provider và đo usage nếu response cuối vẫn có thể được nhận.

## 13. Lỗi xảy ra giữa stream

Với call, lỗi thường được trả về trước khi ứng dụng có nội dung hoàn chỉnh. Với stream, lỗi có thể xuất hiện sau một số chunk. Ví dụ model đã phát ba đoạn văn nhưng kết nối provider bị ngắt ở đoạn thứ tư.

Một cách xử lý:

```java
Flux<String> safeStream = ragChatClient.prompt()
    .user(question)
    .stream()
    .content()
    .onErrorResume(error -> {
        log.warn("RAG stream failed", error);
        return Flux.just("\n[Không thể hoàn tất câu trả lời. Vui lòng thử lại.]");
    });
```

Đây là ví dụ đơn giản. Trong production, không nên biến mọi lỗi thành một chuỗi text mà client không thể phân biệt với nội dung model. Với SSE, nên phát event `error` riêng cùng mã lỗi an toàn; với API trả `Flux<String>`, cần một giao thức lỗi được tài liệu hóa hoặc để stream kết thúc bằng error signal.

Nếu stream đã phát một phần nội dung, không thể thu hồi phần đó khỏi giao diện người dùng. Vì vậy, cần thể hiện rõ response chưa hoàn tất. Không nối một câu trả lời fallback khác vào phần văn bản dở dang như thể đó là một câu trả lời liên tục và đã được xác minh.

## 14. Timeout và deadline

Một request streaming có thể kéo dài do retrieval chậm, model sinh chậm hoặc client đọc chậm. Nên tách timeout theo giai đoạn:

- Timeout xác thực và chuẩn bị request.
- Timeout retrieval, embedding và reranking.
- Thời gian tối đa chờ token đầu tiên (time to first token).
- Khoảng thời gian tối đa giữa hai chunk nếu provider bị treo.
- Tổng deadline của stream.

Reactor có các operator timeout, nhưng cần phân biệt timeout im lặng giữa hai tín hiệu với deadline tổng. Ví dụ:

```java
Flux<String> answer = ragChatClient.prompt()
    .user(question)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(30));
```

Ví dụ trên minh họa timeout giữa các tín hiệu theo semantics của operator `timeout`; nó không nhất thiết là tổng thời gian tối đa của toàn bộ stream nếu mỗi chunk tiếp tục đến trong khoảng thời gian cho phép. Nếu cần deadline tổng, đặt một timeout hoặc deadline riêng cho toàn request theo API Reactor phù hợp. Đồng thời cấu hình timeout ở tầng HTTP/provider để không chỉ dừng việc chờ ở ứng dụng.

Khi timeout, phát trạng thái lỗi phù hợp và ghi nhận giai đoạn đã thất bại. Không tự retry toàn bộ generation sau khi đã phát một phần nội dung nếu việc đó có thể khiến người dùng nhận hai câu trả lời khác nhau trong cùng một stream.

## 15. call() hay stream() trong từng tình huống?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| API trả lời ngắn, caller cần toàn bộ text | `call()` | Đơn giản và dễ validate |
| Giao diện chat hiển thị từng phần | `stream()` | Giảm thời gian chờ cảm nhận |
| Sinh JSON phải hợp lệ trước khi lưu | `call()` | Có thể parse và validate toàn bộ response |
| Tác vụ nền tạo báo cáo | `call()` hoặc stream có buffer giới hạn | Không nhất thiết cần phát token cho người dùng |
| Câu trả lời dài cần hiển thị tiến độ | `stream()` | Người dùng thấy nội dung dần dần |
| Model/provider không hỗ trợ streaming | `call()` | Dùng đường gọi được hỗ trợ |
| Advisor bắt buộc chỉ hỗ trợ call | `call()` hoặc thay advisor/kiến trúc | Không ép stream qua advisor không tương thích |
| Cần kiểm tra citation trước khi công bố | `call()` hoặc buffer rồi validate | Tránh công bố nội dung chưa được xác minh |
| Agent thực hiện side effect | Thường `call()` cho quyết định cuối | Không thực thi từ output chưa hoàn chỉnh |

Quyết định cũng phụ thuộc client. Web UI có thể hưởng lợi từ SSE; mobile client có thể dùng giao thức streaming khác. Một service nội bộ không cần streaming chỉ vì model hỗ trợ tính năng đó.

## 16. Quan sát hiệu năng của call và stream

Không chỉ đo tổng thời gian. Với stream, cần đo thời điểm nhận phần đầu tiên và khoảng cách giữa các phần.

| Chỉ số | Ý nghĩa |
|---|---|
| End-to-end latency | Tổng thời gian từ request đến response hoàn tất |
| Time to first token (TTFT) | Thời gian từ lúc nhận request đến phần nội dung đầu tiên |
| Inter-token / chunk latency | Khoảng thời gian giữa các phần được phát |
| Retrieval latency | Thời gian query transformation, search và post-processing |
| Generation duration | Thời gian model tạo nội dung |
| Input/output tokens | Token đầu vào và đầu ra theo usage provider |
| Cancellation rate | Tỷ lệ stream bị client hủy |
| Error-after-first-token rate | Tỷ lệ lỗi sau khi đã phát một phần nội dung |
| Completion rate | Tỷ lệ stream kết thúc bình thường |

TTFT cao có thể do retrieval, query transformation hoặc thời gian model bắt đầu sinh token. Nếu retrieval chiếm phần lớn, đổi call sang stream không giải quyết được nguyên nhân. Hãy đo riêng từng giai đoạn.

Không ghi nội dung prompt hoặc tài liệu nhạy cảm vào log chỉ để đo latency. Gắn request ID, trace ID, model ID, số document, token và thời gian từng giai đoạn.

## 17. Ảnh hưởng đến chi phí

`stream()` không mặc định rẻ hơn `call()`. Nếu cùng model, prompt, context và output, tổng token sinh ra có thể tương tự. Chi phí chủ yếu phụ thuộc token, pricing và các lần gọi bổ sung trong pipeline.

Một số khác biệt vận hành:

- Client hủy stream sớm có thể giảm token phát sinh nếu provider dừng generation kịp thời; cần xác minh theo provider.
- Nếu ứng dụng tích lũy toàn bộ stream, bộ nhớ và chi phí lưu trữ vẫn tăng theo độ dài output.
- Query transformation hoặc reranking có thể tạo thêm model call trước generation trong cả hai cách.
- Retry toàn bộ stream sau lỗi giữa chừng có thể tạo chi phí trùng.
- Stream kéo dài có thể giữ connection và tài nguyên server lâu hơn.

Để tối ưu, giới hạn output token, đặt deadline, tránh retry generation không cần thiết và chỉ bật các bước RAG thực sự cần. Theo dõi usage thực tế thay vì giả định streaming có giá khác.

## 18. Bảo mật khi stream câu trả lời RAG

Streaming làm nội dung được gửi đến client sớm hơn, vì vậy những gì đã phát ra không thể thu hồi nếu bước kiểm tra cuối phát hiện vấn đề.

Các nguyên tắc:

- Xác thực và áp dụng ACL/tenant filter trước retrieval.
- Không đưa document ngoài quyền vào prompt.
- Không phát metadata nội bộ, prompt hệ thống hoặc nội dung debug.
- Coi document truy xuất là dữ liệu không đáng tin cậy; prompt injection phải được kiểm soát trước generation.
- Nếu cần lọc nội dung đầu ra, xác định rõ có thể kiểm tra từng phần hay phải buffer toàn bộ.
- Chỉ phát citation từ metadata nguồn được backend xác minh.
- Khi client hủy, giải phóng tài nguyên và không tiếp tục gửi dữ liệu.

Nếu chính sách sản phẩm yêu cầu kiểm duyệt toàn bộ câu trả lời trước khi hiển thị, stream trực tiếp token có thể không phù hợp. Có thể dùng call, hoặc buffer stream vào vùng tạm, kiểm tra rồi mới công bố. Quyết định này cần dựa trên yêu cầu bảo mật và trải nghiệm của ứng dụng.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| `stream()` làm model trả lời chính xác hơn | Nó thay đổi cách nhận response, không tự cải thiện chất lượng retrieval hoặc generation |
| Streaming luôn giảm tổng thời gian | Nó thường giảm TTFT cảm nhận; tổng thời gian hoàn tất có thể tương đương |
| Mọi advisor dùng được với stream | Advisor phải hỗ trợ đường stream tương ứng; cần kiểm tra implementation |
| Mỗi chunk là một từ hoặc câu hoàn chỉnh | Chunk là phần dữ liệu truyền tải, có thể cắt giữa từ, câu hoặc JSON |
| Đã nhận token đầu tiên nghĩa là request thành công | Stream vẫn có thể lỗi hoặc bị hủy trước khi hoàn tất |
| `collectList()` luôn an toàn | Stream dài có thể tiêu thụ nhiều bộ nhớ; cần giới hạn output và thời gian |
| `cancel()` chắc chắn dừng provider và hoàn tiền | Việc hủy phụ thuộc adapter, HTTP client và provider; chi phí có thể đã phát sinh |
| Citation tự xuất hiện đúng trong text stream | Citation cần metadata nguồn được backend xác minh |
| Có thể parse JSON theo từng chunk | Phải tích lũy đến khi có JSON hoàn chỉnh hoặc dùng parser streaming phù hợp |
| `block()` trong controller là cách đơn giản để lấy stream | Blocking làm mất lợi ích reactive và có thể chặn event-loop |

## 20. Checklist triển khai

- [ ] Đã xác định endpoint cần response hoàn chỉnh hay nội dung phát dần.
- [ ] Đã kiểm tra chat model/provider có hỗ trợ streaming.
- [ ] Đã kiểm tra mọi advisor trong RAG pipeline hỗ trợ call, stream hoặc cả hai.
- [ ] Đã xác minh retrieval không bị lặp ngoài ý muốn trong stream path.
- [ ] Đã chọn `content()` hoặc `chatResponse()` theo nhu cầu dữ liệu.
- [ ] Reactive endpoint trả publisher và không blocking bằng `.block()`.
- [ ] Có protocol SSE phân biệt token, citation, complete và error nếu cần.
- [ ] Có giới hạn output token, buffer, thời gian và số stream đồng thời.
- [ ] Có xử lý cancellation, timeout, backpressure và lỗi giữa luồng.
- [ ] Không coi chunk stream là ranh giới câu hoặc JSON hoàn chỉnh.
- [ ] Citation được tạo từ metadata nguồn và kiểm tra quyền ở backend.
- [ ] Có cách đánh dấu response chưa hoàn tất khi lỗi xảy ra sau token đầu tiên.
- [ ] Đã đo TTFT, end-to-end latency, token, cancellation và error rate.
- [ ] Đã đánh giá yêu cầu kiểm duyệt trước khi công bố nội dung streaming.

`call()` phù hợp khi ứng dụng cần response hoàn chỉnh để validate, lưu trữ hoặc thực hiện bước tiếp theo; `stream()` phù hợp khi cần phát nội dung dần cho giao diện tương tác. Trong RAG, retrieval và context augmentation vẫn phải diễn ra đúng thứ tự, advisor phải hỗ trợ đường stream, còn ứng dụng phải quản lý partial output, citation, backpressure, cancellation và lỗi giữa luồng. Hãy chọn cách gọi theo yêu cầu nghiệp vụ và đo cả chất lượng câu trả lời lẫn trải nghiệm phản hồi.
