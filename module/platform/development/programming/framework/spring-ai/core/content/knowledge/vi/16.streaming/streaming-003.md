# Nhận luồng ChatResponse và metadata

Streaming cho phép ứng dụng nhận phản hồi từ mô hình theo từng phần thay vì chờ toàn bộ câu trả lời hoàn tất. Trong Spring AI, `ChatModel.stream(Prompt)` và `ChatClient` với `.stream()` cung cấp luồng phản hồi dựa trên Reactor `Flux`. Nếu chỉ cần nội dung để hiển thị, ứng dụng có thể nhận các đoạn text; nếu cần theo dõi generation và metadata, hãy nhận các phần tử `ChatResponse`.

Điểm cần hiểu là một luồng streaming có thể phát nhiều response từng phần. Mỗi phần có thể chứa nội dung mới, còn metadata như usage hoặc finish reason có thể chỉ xuất hiện ở một phần cuối hoặc không được provider cung cấp. Ứng dụng không nên giả định mỗi chunk đều có đủ metadata hay mỗi lần gọi luôn phát cùng số lượng chunk. Hãy xử lý luồng như một chuỗi sự kiện có thể kết thúc bình thường, lỗi giữa chừng hoặc bị hủy.

## 1. Streaming khác lời gọi đồng bộ như thế nào?

Với lời gọi đồng bộ, ứng dụng chờ model hoàn tất rồi mới nhận `ChatResponse`. Với streaming, ứng dụng nhận nhiều phần response theo thời gian. Điều này giúp giao diện hiển thị nội dung sớm hơn và cho phép theo dõi quá trình sinh nội dung.

| Cách gọi | Dạng kết quả | Đặc điểm |
|---|---|---|
| `ChatModel.call(Prompt)` | Một `ChatResponse` | Nhận kết quả sau khi lời gọi hoàn tất |
| `ChatModel.stream(Prompt)` | `Flux<ChatResponse>` | Nhận response từng phần và metadata đi kèm nếu có |
| `ChatClient.call().content()` | Một `String` | Lấy nội dung cuối cùng theo API thuận tiện |
| `ChatClient.stream().content()` | `Flux<String>` | Nhận các phần text để hiển thị dần |
| `ChatClient.stream().chatResponse()` | `Flux<ChatResponse>` | Nhận response từng phần để đọc generation và metadata |

Streaming không bảo đảm model sinh nhanh hơn hoặc tạo ra câu trả lời tốt hơn. Nó thay đổi cách ứng dụng nhận và chuyển tiếp dữ liệu. Độ trễ đến chunk đầu tiên, khoảng cách giữa các chunk và tổng thời gian hoàn tất phụ thuộc model, provider, mạng và kích thước prompt.

## 2. Luồng dữ liệu từ ChatClient đến client ứng dụng

Một luồng streaming thường đi qua các bước:

1. Service xây dựng `Prompt` từ system/user message và context cần thiết.
2. `ChatClient` hoặc `ChatModel` gọi provider bằng chế độ streaming.
3. Provider trả các sự kiện hoặc chunk theo giao thức riêng.
4. Provider integration chuyển các sự kiện đó thành `ChatResponse` của Spring AI.
5. Ứng dụng đọc text và metadata từ từng response.
6. Controller chuyển nội dung thành luồng HTTP/SSE cho client hoặc chuyển đến một consumer khác.
7. Khi hoàn tất, ứng dụng đóng luồng và giải phóng tài nguyên.

```mermaid
flowchart TD
    A[Prompt] --> B[ChatClient.stream hoặc ChatModel.stream]
    B --> C[Provider streaming API]
    C --> D[Provider integration]
    D --> E[Flux<ChatResponse>]
    E --> F[Đọc generation và metadata]
    F --> G[Flux<String> hoặc sự kiện ứng dụng]
    G --> H[HTTP SSE / UI / consumer]
    E --> I[Complete, error hoặc cancel]
```

`Flux` là publisher reactive có thể phát 0 đến nhiều phần tử, sau đó hoàn tất hoặc phát lỗi. Không nên coi mỗi phần tử là một câu trả lời độc lập; nhiều phần tử có thể ghép lại thành một phản hồi duy nhất.

## 3. Nhận các đoạn text bằng `stream().content()`

Nếu giao diện chỉ cần hiển thị nội dung đang được sinh, `content()` là API ngắn gọn:

```java
Flux<String> chunks = chatClient.prompt()
        .system("Bạn là trợ lý Spring Boot. Trả lời rõ ràng bằng tiếng Việt.")
        .user("Giải thích vòng đời của một Spring Bean qua các bước.")
        .stream()
        .content();
```

Mỗi phần tử `String` đại diện cho phần nội dung được phát ra ở thời điểm đó. Có thể chuyển tiếp trực tiếp đến WebFlux controller hoặc một consumer reactive.

```java
@GetMapping(value = "/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<String> streamAnswer(@RequestParam String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content();
}
```

Controller minh họa này dùng Spring WebFlux. Với Spring MVC, cần chọn cách tích hợp streaming tương thích với stack đang sử dụng. Không trả `Flux` từ một ứng dụng MVC blocking rồi mặc định rằng mọi tầng trung gian đều giữ nguyên hành vi streaming.

`content()` thuận tiện nhưng không cung cấp đầy đủ metadata của từng response. Nếu cần usage, finish reason, model hoặc thông tin generation, hãy dùng `chatResponse()`.

## 4. Nhận `Flux<ChatResponse>` bằng ChatClient

Khi cần quan sát từng phần response, sử dụng `.stream().chatResponse()`:

```java
Flux<ChatResponse> responses = chatClient.prompt()
        .user("Viết giải thích có ví dụ về constructor injection trong Spring.")
        .stream()
        .chatResponse();
```

Mỗi phần tử `ChatResponse` có thể chứa generation hiện tại và metadata mà provider integration cung cấp tại thời điểm đó. Để đọc phần text:

```java
Flux<String> textChunks = responses
        .map(response -> {
            Generation generation = response.getResult();
            if (generation == null || generation.getOutput() == null) {
                return "";
            }
            String text = generation.getOutput().getText();
            return text == null ? "" : text;
        })
        .filter(text -> !text.isEmpty());
```

Ví dụ tách text từ generation khi có. Trong code thực tế, có thể cần kiểm tra các loại output khác như tool call hoặc message có media tùy capability đang dùng. Không giả định mọi response từng phần đều có text khác rỗng.

## 5. Nhận luồng trực tiếp từ ChatModel

Nếu service đã tạo `Prompt` và muốn dùng abstraction model trực tiếp, gọi `ChatModel.stream(prompt)`:

```java
Prompt prompt = new Prompt(List.of(
        new SystemMessage("Bạn là trợ lý Java. Trả lời bằng tiếng Việt."),
        new UserMessage("Giải thích interface và đưa ra ví dụ ngắn.")
));

Flux<ChatResponse> responseStream = chatModel.stream(prompt);
```

API này phù hợp khi ứng dụng cần kiểm soát prompt, message hoặc options ở mức model. `ChatClient` thường thuận tiện hơn cho service nghiệp vụ cần fluent API, default system message, advisors hoặc các cách đọc kết quả tích hợp.

Hai cách đều đưa luồng response vào Reactor. Chọn một cách theo ranh giới kiến trúc của ứng dụng; không cần chuyển qua `ChatClient` nếu service đã có `ChatModel` và chỉ cần stream trực tiếp.

## 6. Đọc generation và output từ từng ChatResponse

`ChatResponse` là cấu trúc phản hồi của Spring AI. Với chat thông thường, response có thể chứa một `Generation`; generation chứa output dạng `AssistantMessage` và metadata riêng của generation nếu có.

```java
responses.doOnNext(response -> {
    Generation generation = response.getResult();
    if (generation == null) {
        return;
    }

    AssistantMessage output = generation.getOutput();
    if (output != null && output.getText() != null) {
        // Chuyển phần text mới đến consumer phù hợp.
    }
});
```

Trong streaming, output thường đại diện cho phần nội dung được phát ở thời điểm hiện tại. Không nối lại toàn bộ text của response nếu adapter đang phát cumulative content thay vì delta; cần hiểu semantics của provider integration và kiểm tra bằng integration test. Với nhiều provider, chunk là phần bổ sung, nhưng không nên áp dụng giả định này cho mọi implementation nếu chưa xác minh.

Nếu ứng dụng cần hỗ trợ nhiều generation, hãy dùng API danh sách generation tương ứng. Đừng mặc định `getResult()` luôn đủ cho mọi chế độ hoặc provider.

## 7. Đọc metadata của ChatResponse

Ngoài nội dung, `ChatResponse` có thể mang metadata tổng thể. Metadata thường có thể chứa model ID, usage, finish reason hoặc thông tin kỹ thuật do provider trả về. Một số trường chỉ có khi response hoàn tất; một số provider không gửi chúng trong streaming.

```java
Flux<ChatResponse> responseStream = chatClient.prompt()
        .user("Tóm tắt dependency injection trong Spring.")
        .stream()
        .chatResponse();

responseStream.doOnNext(response -> {
    ChatResponseMetadata metadata = response.getMetadata();
    if (metadata == null) {
        return;
    }

    // Đọc những trường metadata mà provider/version hiện tại hỗ trợ.
    Usage usage = metadata.getUsage();
    String modelId = metadata.getModel();
});
```

Đoạn code minh họa nhóm API metadata thường gặp trong Spring AI; kiểm tra accessor và kiểu cụ thể theo phiên bản đang cài đặt. `usage` hoặc `model` có thể chưa có ở chunk đầu, vắng mặt ở các chunk trung gian hoặc không được provider hỗ trợ. Không giả định mỗi phần tử đều chứa bản sao metadata đầy đủ.

### 7.1. Usage và token

Usage có thể mô tả token đầu vào, token đầu ra hoặc tổng usage theo cách provider cung cấp. Với streaming, provider có thể gửi usage ở event cuối, qua một response metadata riêng hoặc không gửi nếu endpoint không hỗ trợ.

Nếu ứng dụng tính chi phí, hãy:

- Chỉ ghi usage khi provider thực sự trả về.
- Phân biệt usage cuối cùng với số liệu ước lượng.
- Không cộng cùng một usage metadata lặp lại trên nhiều chunk.
- Xác định đơn vị và cách tính theo provider/model.
- Xử lý trường hợp luồng kết thúc mà không có usage.

Không gán usage thiếu bằng zero vì zero có nghĩa là đã đo được không sử dụng token, còn missing nghĩa là không có dữ liệu.

### 7.2. Finish reason

Finish reason cho biết lý do generation kết thúc, nếu provider cung cấp. Ví dụ có thể là kết thúc bình thường, chạm giới hạn output hoặc dừng theo stop sequence. Tên và cách ánh xạ reason có thể khác nhau giữa provider.

Với stream, finish reason có thể chỉ có ở phần tử cuối. Nếu cần phát hiện nội dung bị cắt, hãy đọc metadata cuối luồng khi có và kết hợp kiểm tra cấu trúc/độ đầy đủ của kết quả. Không suy luận hoàn tất chỉ từ việc client đã nhận được một số text.

## 8. Phân biệt chunk nội dung và metadata cuối luồng

Một luồng response có thể phát nhiều phần tử chứa text nhưng chỉ có một phần tử cuối chứa thông tin kết thúc hoặc usage. Cũng có provider gửi metadata riêng sau phần text. Do đó, xử lý streaming nên phân chia:

1. **Trong khi stream:** chuyển tiếp nội dung mới, giữ thứ tự, theo dõi thời gian và trạng thái.
2. **Khi stream hoàn tất:** ghi nhận metadata cuối cùng nếu có, đóng trạng thái lượt gọi và lưu kết quả hoàn chỉnh.
3. **Khi lỗi:** ghi nhận loại lỗi, dừng gửi nội dung và đánh dấu kết quả chưa hoàn tất.
4. **Khi bị hủy:** giải phóng subscription và tài nguyên, không giả định model đã sinh xong.

Không nên dùng một chunk rỗng làm tín hiệu kết thúc trừ khi giao thức cụ thể định nghĩa như vậy. Trong Reactor, tín hiệu complete là sự kiện kết thúc luồng; lỗi là tín hiệu terminal riêng.

## 9. Ghép các chunk thành nội dung hoàn chỉnh

Nếu ứng dụng cần lưu câu trả lời đầy đủ sau khi stream hoàn tất, có thể tích lũy các phần text. Ví dụ:

```java
Mono<String> fullAnswer = chatClient.prompt()
        .user("Giải thích cách Spring quản lý bean.")
        .stream()
        .content()
        .collect(Collectors.joining());
```

`collect(joining())` chỉ phát ra chuỗi hoàn chỉnh sau khi luồng complete. Nếu luồng lỗi giữa chừng, Mono sẽ lỗi và không có câu trả lời hoàn chỉnh. Nếu cần vừa hiển thị từng chunk vừa lưu kết quả cuối, có thể dùng một service quản lý cả luồng và accumulator; tránh subscribe hai lần vào một publisher lạnh vì điều đó có thể tạo hai request đến provider.

Nếu chunk chứa dữ liệu có cấu trúc hoặc nhiều loại content, không nối chuỗi một cách mù quáng. Hãy dùng API phù hợp để tổng hợp message/parts theo định dạng mà Spring AI/provider cung cấp.

## 10. Trả streaming qua Server-Sent Events

Một cách phổ biến để đẩy text đến trình duyệt là Server-Sent Events (SSE). Spring WebFlux có thể trả `Flux<ServerSentEvent<T>>`:

```java
@GetMapping(value = "/chat/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerSentEvent<String>> streamEvents(@RequestParam String question) {
    return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .map(chunk -> ServerSentEvent.builder(chunk)
                    .event("token")
                    .build());
}
```

Mỗi chunk được gửi như một event `token`. Client có thể nối các event theo thứ tự để hiển thị câu trả lời. Nếu cần gửi metadata cuối luồng, hãy định nghĩa event riêng, ví dụ `complete`, với những trường đã được làm sạch. Không gửi toàn bộ `ChatResponseMetadata` ra client nếu chứa thông tin nội bộ hoặc dữ liệu không cần thiết.

### 10.1. Báo lỗi trong SSE

Sau khi HTTP stream bắt đầu, status code thường đã được gửi. Nếu provider lỗi giữa chừng, ứng dụng có thể gửi một event lỗi có thông báo an toàn hoặc kết thúc kết nối theo giao thức của sản phẩm.

```java
Flux<ServerSentEvent<String>> events = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .map(chunk -> ServerSentEvent.builder(chunk).event("token").build())
        .onErrorResume(error -> Flux.just(
                ServerSentEvent.builder("Không thể hoàn tất phản hồi.")
                        .event("error")
                        .build()));
```

Không đưa exception message, URL nội bộ, API key hoặc raw provider payload vào event lỗi. Ghi chi tiết đã làm sạch ở server để điều tra.

## 11. Backpressure, cancellation và client disconnect

`Flux` hỗ trợ backpressure ở tầng Reactor, nhưng khả năng điều tiết ngược đến model/provider phụ thuộc adapter và giao thức bên dưới. Nếu client nhận chậm, ứng dụng cần tránh tích lũy vô hạn các chunk trong bộ nhớ.

Những điều cần thiết kế:

- Giới hạn số stream đồng thời theo người dùng hoặc tenant.
- Đặt timeout tổng và timeout chờ chunk đầu tiên phù hợp.
- Hạn chế buffer và kích thước phản hồi.
- Xử lý client disconnect và cancellation.
- Giải phóng subscription, connection và tài nguyên khi kết thúc.
- Theo dõi stream bị hủy trước khi hoàn tất.

Có thể dùng `doFinally` để quan sát tín hiệu kết thúc:

```java
Flux<String> chunks = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .doFinally(signalType -> {
            // Ghi nhận COMPLETE, ERROR hoặc CANCEL bằng metric đã làm sạch.
        });
```

Khi người dùng đóng trang, WebFlux có thể hủy subscription downstream. Hành vi dừng request upstream phụ thuộc provider integration; cần kiểm tra thực tế và không giả định provider chắc chắn đã hủy generation. Dùng giới hạn thời gian và concurrency để bảo vệ tài nguyên ngay cả khi upstream không dừng tức thì.

## 12. Xử lý lỗi và retry trong streaming

Streaming có thể lỗi trước chunk đầu tiên hoặc sau khi đã gửi một phần nội dung. Các nhóm lỗi thường gặp:

- Credential sai hoặc thiếu quyền.
- Model/endpoint không hỗ trợ streaming.
- Request không hợp lệ hoặc vượt context.
- Rate limit hoặc quota.
- Timeout, mất kết nối hoặc lỗi provider 5xx.
- Lỗi giải mã event hoặc chuyển đổi response trong adapter.
- Client hủy hoặc kết nối downstream bị đóng.

Retry cần được cân nhắc kỹ. Nếu lỗi xảy ra trước khi gửi dữ liệu cho client, có thể retry giới hạn với backoff khi lỗi là tạm thời và request phù hợp. Nếu đã gửi một phần câu trả lời, tự động khởi động lại stream có thể khiến client nhận nội dung trùng hoặc hai câu trả lời nối vào nhau. Trong trường hợp đó, thường nên kết thúc stream với trạng thái lỗi và yêu cầu client bắt đầu một lượt mới theo chính sách sản phẩm.

Không retry lỗi xác thực, request sai hoặc capability không được hỗ trợ. Với tool calling có side effect, cần idempotency và kiểm soát hành động trước khi thực thi.

## 13. Kiểm thử streaming và metadata

Nên tách unit test và integration test:

1. **Unit test service:** dùng `Flux.just(...)`, `Flux.error(...)` hoặc fake publisher để kiểm tra service chuyển tiếp chunk, xử lý lỗi và complete.
2. **Test aggregation:** xác minh chunk được ghép đúng thứ tự và lỗi giữa chừng không bị xem là kết quả hoàn chỉnh.
3. **Test metadata:** kiểm tra trường usage/finish reason khi có và xử lý an toàn khi thiếu.
4. **Web layer test:** xác minh endpoint trả đúng content type, event name và thứ tự dữ liệu.
5. **Cancellation test:** hủy subscription và kiểm tra cleanup ở tầng ứng dụng.
6. **Integration test provider:** gọi model thật để xác minh endpoint streaming và metadata mà provider cung cấp.

Ví dụ test một luồng text bằng Reactor StepVerifier:

```java
Flux<String> fakeChunks = Flux.just("Spring ", "AI ", "streaming");

StepVerifier.create(fakeChunks)
        .expectNext("Spring ")
        .expectNext("AI ")
        .expectNext("streaming")
        .verifyComplete();
```

Đây là unit test publisher giả lập, không chứng minh provider thật hỗ trợ streaming. Integration test cần chạy riêng với credential được quản lý, quota giới hạn và model ID cụ thể.

Không yêu cầu số lượng chunk cố định. Provider có thể chia nội dung khác nhau theo thời điểm hoặc độ dài response. Kiểm tra thứ tự, nội dung sau khi ghép, trạng thái kết thúc và tiêu chí latency thay vì so khớp ranh giới chunk.

## 14. Quan sát streaming trong môi trường chạy

Các metric hữu ích:

- Số stream bắt đầu, hoàn tất, lỗi và bị hủy.
- Thời gian đến chunk đầu tiên (time to first token/chunk).
- Tổng thời gian stream và khoảng cách giữa các chunk.
- Số byte hoặc ký tự được phát ra.
- Provider/model ID và prompt version.
- Usage metadata cuối luồng khi có.
- Tỷ lệ timeout, rate limit và lỗi theo nhóm.

Không đưa nội dung prompt/response, conversation ID nhạy cảm hoặc API key vào metric label. Log nên dùng correlation ID, trạng thái và thông tin đã làm sạch. Nếu lưu nội dung để đánh giá, áp dụng quyền truy cập và retention phù hợp.

Metadata cuối luồng không phải lúc nào cũng có. Khi provider không trả usage hoặc finish reason, ghi nhận là unavailable thay vì suy đoán. Đừng cộng usage lặp trên mỗi chunk nếu metadata là tổng cuối cùng.

## 15. Bảo mật khi chuyển tiếp nội dung từng phần

Streaming khiến nội dung được gửi đến người dùng trước khi toàn bộ câu trả lời hoàn tất. Điều này có một số hệ quả:

- Không thể dễ dàng thu hồi phần nội dung đã gửi nếu phần cuối phát hiện vi phạm.
- Không nên stream trực tiếp output chưa được kiểm tra vào nơi thực thi lệnh hoặc hệ thống có side effect.
- Với dữ liệu nhạy cảm, cần xác định liệu có thể kiểm tra trước toàn bộ response hay phải dùng chính sách lọc phù hợp cho từng chunk.
- Không stream reasoning nội bộ hoặc metadata riêng tư nếu ứng dụng không có chủ đích và chính sách rõ ràng.
- Áp dụng rate limit và quota vì một stream mở lâu vẫn chiếm tài nguyên.

Nếu nghiệp vụ yêu cầu kiểm duyệt toàn bộ nội dung trước khi hiển thị, streaming trực tiếp có thể không phù hợp. Có thể tích lũy kết quả, kiểm tra rồi mới trả toàn bộ; lựa chọn này làm tăng thời gian chờ nhưng cho phép kiểm soát trước khi phát nội dung.

## 16. Bài thực hành: endpoint stream có metadata

Xây dựng endpoint hỗ trợ người dùng hỏi về Spring Boot và nhận câu trả lời theo luồng:

1. Dùng `ChatClient.stream().chatResponse()` để nhận `Flux<ChatResponse>`.
2. Trích text từ generation khi có và chuyển thành event `token`.
3. Theo dõi metadata response; chỉ ghi nhận usage/model/finish reason khi provider cung cấp.
4. Khi luồng complete, gửi event `complete` chứa trạng thái đã làm sạch nếu sản phẩm cần.
5. Khi lỗi, gửi event `error` chung, ghi chi tiết đã làm sạch ở server.
6. Xử lý cancellation khi client đóng kết nối và giải phóng tài nguyên.
7. Giới hạn thời gian, số stream đồng thời và độ dài output.
8. Viết unit test cho chunk, complete, error và cancel; viết integration test riêng cho provider thật.
9. Đo thời gian chunk đầu tiên và tổng thời gian stream trên một bộ prompt đại diện.

Bài thực hành hoàn thành khi client nhận được nội dung theo đúng thứ tự, server phân biệt được content với metadata, luồng lỗi/hủy được xử lý rõ ràng và ứng dụng không ghi lộ dữ liệu nhạy cảm.

## 17. Checklist tự đánh giá

- [ ] Tôi phân biệt lời gọi đồng bộ với `ChatModel.stream()` và `ChatClient.stream()`.
- [ ] Tôi biết khi nào dùng `.content()` và khi nào dùng `.chatResponse()`.
- [ ] Tôi đọc generation/output từ từng `ChatResponse` mà không giả định chunk luôn có text.
- [ ] Tôi hiểu metadata có thể chỉ xuất hiện ở cuối hoặc không được provider hỗ trợ.
- [ ] Tôi xử lý usage và finish reason thiếu mà không tự gán giá trị.
- [ ] Tôi biết cách ghép chunk thành nội dung hoàn chỉnh khi cần.
- [ ] Tôi trả streaming qua WebFlux/SSE và xử lý lỗi sau khi response đã bắt đầu.
- [ ] Tôi quản lý backpressure, timeout, cancellation và client disconnect.
- [ ] Tôi không retry mù quáng sau khi đã phát một phần nội dung.
- [ ] Tôi có unit test, Web layer test và integration test cho streaming.
- [ ] Tôi quan sát latency, trạng thái stream và usage mà không làm lộ nội dung nhạy cảm.

Khi hoàn thành checklist, người học có thể nhận luồng `ChatResponse`, đọc nội dung và metadata theo từng phần, chuyển tiếp streaming đến client và xử lý đúng các tình huống hoàn tất, lỗi hoặc hủy.
