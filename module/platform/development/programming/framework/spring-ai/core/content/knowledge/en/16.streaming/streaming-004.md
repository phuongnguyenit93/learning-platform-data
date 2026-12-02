# Hiểu từng phần dữ liệu trả về và ghép nội dung hoàn chỉnh

Streaming cho phép ứng dụng nhận nội dung do mô hình sinh ra theo từng phần thay vì chờ toàn bộ câu trả lời. Trong Spring AI, `ChatClient` cung cấp API `.stream()` để tiêu thụ các phần nội dung hoặc response qua Reactor `Flux`. Ứng dụng có thể chuyển từng phần đến giao diện để hiển thị dần, đồng thời tích lũy chúng khi cần lưu hoặc kiểm tra kết quả hoàn chỉnh.

Điểm quan trọng là một chunk chỉ là phần dữ liệu được truyền đến ở một thời điểm. Ranh giới chunk không nhất thiết trùng với ranh giới từ, câu hay token của mô hình. Muốn ghép lại văn bản, hãy nối các phần theo đúng thứ tự và không tự thêm dấu cách hoặc dấu xuống dòng nếu giao thức không quy định.

## 1. Streaming khác lời gọi đồng bộ như thế nào?

Với lời gọi đồng bộ, ứng dụng chờ model hoàn thành rồi mới nhận kết quả. Với streaming, response được phát thành nhiều phần:

```mermaid
sequenceDiagram
    participant App as Ứng dụng Spring Boot
    participant AI as Spring AI
    participant Model as Provider và model
    App->>AI: Gửi prompt và yêu cầu stream
    AI->>Model: Gửi request streaming
    loop Khi model phát nội dung
        Model-->>AI: Một phần response (delta/chunk)
        AI-->>App: Flux phát chunk
    end
    Model-->>AI: Tín hiệu hoàn tất hoặc metadata cuối
    AI-->>App: Hoàn tất Flux
```

| Đặc điểm | Gọi đồng bộ (`call()`) | Streaming (`stream()`) |
| --- | --- | --- |
| Thời điểm nhận nội dung | Sau khi response hoàn chỉnh | Nhận dần trong lúc model sinh |
| Trải nghiệm giao diện | Hiển thị sau khi chờ | Có thể hiển thị phần đầu sớm hơn |
| Kiểu tiêu thụ phổ biến | Giá trị hoàn chỉnh | `Flux` phát nhiều phần tử |
| Xử lý lỗi | Thường xảy ra trước khi trả kết quả | Có thể xảy ra sau khi một số chunk đã được gửi |
| Xác thực toàn bộ | Có thể thực hiện ngay trên response hoàn chỉnh | Thường cần chờ luồng kết thúc rồi mới xác thực toàn bộ |

Streaming giảm thời gian chờ đến phần nội dung đầu tiên, nhưng không bảo đảm tổng thời gian hoàn tất ngắn hơn. Model vẫn cần thời gian để xử lý prompt và sinh toàn bộ câu trả lời.

## 2. Chunk là gì và không phải là gì?

Một chunk là phần dữ liệu mà provider hoặc integration phát ra trong luồng. Chunk có thể chứa một phần từ, một từ, nhiều từ hoặc một đoạn nội dung dài hơn. Ranh giới này phụ thuộc giao thức streaming, cách provider đóng gói delta và implementation của integration.

Ví dụ, câu “Spring AI hỗ trợ streaming” có thể được phát thành các phần như:

```text
"Spring"
" AI"
" hỗ trợ"
" stream"
"ing"
```

Ví dụ chỉ minh họa cách chia dữ liệu; chunk thực tế không cố định theo mẫu này. Vì vậy:

- Không giả định một chunk là một token hoặc một từ hoàn chỉnh.
- Không tự thêm khoảng trắng giữa các chunk; khoảng trắng có thể đã nằm ở đầu hoặc cuối chunk.
- Giữ nguyên thứ tự phát ra khi ghép nội dung.
- Có thể gặp chunk không chứa text nhưng mang metadata hoặc thông tin điều khiển, tùy API/provider.
- Không parse JSON hoặc thực thi lệnh dựa trên một chunk riêng lẻ nếu chưa có bộ phân tích luồng được thiết kế rõ ràng.

Khi dùng `Flux<String>`, ứng dụng nhận các phần văn bản. Khi dùng `Flux<ChatResponse>`, mỗi phần tử có thể mang thêm generation hoặc metadata. Hãy chọn loại luồng theo thông tin mà use case cần.

## 3. Lấy từng phần nội dung bằng ChatClient

Với nhu cầu hiển thị văn bản dần, `ChatClient` có thể trả `Flux<String>` qua `.stream().content()`:

```java
import reactor.core.publisher.Flux;

Flux<String> answerChunks = chatClient.prompt()
        .system("Bạn là trợ lý kỹ thuật. Trả lời ngắn gọn và rõ ràng.")
        .user(question)
        .stream()
        .content();
```

`stream()` bắt đầu chế độ streaming; `content()` chọn phần nội dung văn bản từ các response. `Flux` là publisher của Project Reactor, phát không hoặc nhiều chuỗi rồi kết thúc, hoặc phát lỗi.

Service nên trả `Flux` cho tầng web hoặc tầng điều phối tiếp theo thay vì tự gọi `subscribe()` rồi quản lý vòng đời thủ công:

```java
import reactor.core.publisher.Flux;
import org.springframework.stereotype.Service;

@Service
class StreamingAnswerService {

    private final ChatClient chatClient;

    StreamingAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    Flux<String> streamAnswer(String question) {
        return chatClient.prompt()
                .system("Trả lời bằng tiếng Việt. Nếu thiếu dữ kiện, hãy nói rõ.")
                .user(question)
                .stream()
                .content();
    }
}
```

Publisher thường là lazy: request đến provider được thực hiện khi có subscriber. Mỗi lần subscribe có thể khởi tạo một lần gọi model mới. Không nên subscribe một lần để hiển thị và subscribe lần thứ hai chỉ để lấy nội dung đầy đủ, trừ khi đã chủ động thiết kế chia sẻ hoặc cache luồng.

## 4. Đọc response stream khi cần metadata

Nếu cần quan sát generation hoặc metadata thay vì chỉ nhận chuỗi, dùng API response của luồng:

```java
import org.springframework.ai.chat.model.ChatResponse;
import reactor.core.publisher.Flux;

Flux<ChatResponse> responseChunks = chatClient.prompt()
        .user(question)
        .stream()
        .chatResponse();
```

Hoặc gọi trực tiếp `ChatModel` với `Prompt`:

```java
Flux<ChatResponse> responseChunks = chatModel.stream(prompt);
```

Luồng `ChatResponse` hữu ích khi ứng dụng cần xử lý delta, tool call hoặc metadata được provider phát trong quá trình streaming. Không phải mọi chunk đều chứa đủ metadata. Một số trường như usage hoặc finish reason có thể chỉ xuất hiện ở phần cuối, nếu provider và cấu hình hỗ trợ.

Nếu chỉ cần hiển thị văn bản, `Flux<String>` đơn giản hơn. Nếu cần usage, finish reason hoặc thông tin khác, kiểm tra API streaming của đúng starter và phiên bản đang dùng để biết metadata nào được chuyển tiếp.

## 5. Ghép các chunk thành một chuỗi hoàn chỉnh

Khi cần lưu câu trả lời, kiểm tra toàn bộ văn bản hoặc chuyển sang bước xử lý tiếp theo sau khi model hoàn tất, có thể tích lũy các chunk bằng toán tử Reactor:

```java
import reactor.core.publisher.Mono;

Mono<String> completeAnswer = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .collect(StringBuilder::new, (builder, chunk) -> builder.append(chunk))
        .map(StringBuilder::toString);
```

`collect(...)` nhận từng chunk theo thứ tự, nối vào `StringBuilder` và chỉ phát chuỗi cuối cùng khi nguồn hoàn tất thành công. Kết quả là `Mono<String>` vì mỗi lần gọi tạo ra tối đa một chuỗi hoàn chỉnh.

Không thêm dấu phân cách tùy ý khi nối. Nếu chunk đầu kết thúc bằng khoảng trắng hoặc chunk sau bắt đầu bằng khoảng trắng, việc tự thêm khoảng trắng sẽ làm nội dung sai. Hãy nối chính xác dữ liệu nhận được.

Nếu luồng phát lỗi trước khi hoàn tất, `collect(...)` cũng kết thúc bằng lỗi thay vì phát một chuỗi được xem là hoàn chỉnh. Đây là hành vi phù hợp khi ứng dụng cần phân biệt response hoàn tất với nội dung dở dang.

## 6. Hiển thị dần và vẫn cần bản hoàn chỉnh

Một giao diện chat có thể cần gửi từng chunk cho trình duyệt, trong khi backend cũng cần lưu nội dung cuối cùng. Hãy thiết kế một pipeline duy nhất cho mỗi request để tránh vô tình gọi model hai lần.

Có thể tích lũy nội dung trong trạng thái gắn với subscription và chuyển chunk đến client trong cùng pipeline. Nếu làm vậy, trạng thái tích lũy phải thuộc về từng request/subscriber, không dùng một `StringBuilder` dùng chung giữa nhiều người dùng. Chỉ lưu bản hoàn chỉnh sau khi luồng kết thúc thành công; nếu luồng lỗi hoặc bị hủy, đánh dấu lần sinh chưa hoàn tất.

Một lựa chọn đơn giản hơn là chỉ stream cho giao diện, còn thao tác lưu nội dung cuối được thực hiện trong một tầng điều phối đã kiểm soát subscription và vòng đời. Tránh gọi `subscribe()` lồng nhau trong service để “chạy nền” vì điều đó làm mất khả năng quản lý lỗi, hủy và backpressure từ caller.

## 7. Trả streaming qua HTTP bằng Server-Sent Events

Với Spring WebFlux, controller có thể trả `Flux` trực tiếp và đặt content type là `text/event-stream`:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class AnswerController {

    private final StreamingAnswerService service;

    AnswerController(StreamingAnswerService service) {
        this.service = service;
    }

    @GetMapping(value = "/ai/answer/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<String> stream(@RequestParam String question) {
        return service.streamAnswer(question);
    }
}
```

Spring WebFlux chuyển các phần tử của `Flux` thành các event gửi dần. Ứng dụng phía client đọc từng event và nối nội dung để hiển thị. Với API cần event type rõ ràng như `token`, `done` hoặc `error`, có thể dùng `Flux<ServerSentEvent<...>>` để biểu diễn sự kiện có cấu trúc.

Nếu dùng Spring MVC, cần xác nhận cách streaming và kiểu return được hỗ trợ trong stack MVC đang cấu hình. Không trộn ví dụ WebFlux với controller MVC mà không kiểm tra runtime và converter tương ứng.

## 8. Backpressure và giới hạn tài nguyên

`Flux` hỗ trợ backpressure ở phía ứng dụng, nhưng khả năng truyền ngược nhu cầu đến tận provider phụ thuộc HTTP client và integration. Provider có thể tiếp tục gửi dữ liệu trong khi tầng downstream xử lý chậm; các tầng trung gian có thể buffer.

Để tránh tiêu thụ tài nguyên không kiểm soát:

- Giới hạn số request streaming đồng thời theo năng lực provider và ứng dụng.
- Giới hạn kích thước prompt, số token đầu ra và thời gian tối đa.
- Tránh dùng toán tử buffer không giới hạn hoặc tích lũy nội dung rất lớn trong bộ nhớ.
- Xem xét giới hạn tổng số ký tự/token được giữ nếu cần lưu toàn bộ response.
- Theo dõi thời gian đến chunk đầu tiên, thời gian giữa các chunk và tổng thời gian hoàn tất.
- Không gọi `.block()` trên event-loop thread của ứng dụng reactive.

Nếu ứng dụng không cần lưu toàn bộ nội dung, hãy chuyển tiếp chunk và giữ bộ nhớ ở mức tối thiểu. Nếu cần tích lũy, đặt giới hạn kích thước và chính sách xử lý khi vượt giới hạn.

## 9. Xử lý lỗi khi luồng đã phát một phần nội dung

Streaming có một đặc điểm quan trọng: lỗi có thể xảy ra sau khi người dùng đã nhìn thấy một phần câu trả lời. Ví dụ, provider ngắt kết nối sau vài chunk hoặc request timeout giữa chừng.

Khi đó:

- `onError` kết thúc luồng; không có bảo đảm rằng phần văn bản đã nhận là câu trả lời đầy đủ.
- Không lưu nội dung dở dang như response hoàn tất.
- Nếu giao thức client hỗ trợ, gửi event lỗi riêng để giao diện hiển thị trạng thái phù hợp.
- Không nối một lần retry vào phần nội dung cũ như thể model tiếp tục đúng từ vị trí đó; lần gọi mới có thể sinh nội dung khác.
- Nếu cần retry, khởi tạo một lần sinh mới có giới hạn và thông báo rõ trạng thái cho client.

Ví dụ xử lý lỗi ở tầng controller có thể ánh xạ exception thành event có kiểu riêng. Hãy tránh để chi tiết provider, API key hoặc stack trace xuất hiện trong event gửi ra trình duyệt.

## 10. Hủy luồng khi client ngắt kết nối

Khi người dùng rời trang hoặc đóng kết nối, subscription downstream có thể bị hủy. Reactor truyền tín hiệu cancellation về upstream; việc hủy request HTTP đến provider phụ thuộc integration và HTTP client có hỗ trợ truyền cancellation hay không.

Ứng dụng nên:

1. Không tạo subscription độc lập không cần thiết bên trong service.
2. Giữ pipeline gắn với vòng đời HTTP request để cancellation có thể được truyền tiếp.
3. Giải phóng tài nguyên và trạng thái tích lũy khi luồng bị hủy.
4. Không ghi nhận response là hoàn tất khi cancellation xảy ra trước tín hiệu hoàn tất.
5. Theo dõi số request bị hủy và thời gian tài nguyên được giải phóng.

Hủy ở ứng dụng không nhất thiết đồng nghĩa provider đã ngừng tính phí ngay lập tức. Cần kiểm tra hành vi của provider và transport thực tế.

## 11. Ghép streaming với structured output

Nếu model sinh JSON theo từng chunk, các phần đầu thường chưa tạo thành JSON hợp lệ. Không nên parse từng chunk độc lập bằng `ObjectMapper` rồi coi lỗi parse tạm thời là response lỗi.

Với nhu cầu đơn giản, hãy tích lũy toàn bộ nội dung, chờ luồng hoàn tất, sau đó parse và xác thực:

```java
import com.fasterxml.jackson.core.JsonProcessingException;

Mono<TicketSummary> summary = chatClient.prompt()
        .system("Trả về JSON phù hợp với cấu trúc TicketSummary.")
        .user(ticketText)
        .stream()
        .content()
        .collect(StringBuilder::new, (builder, chunk) -> builder.append(chunk))
        .map(StringBuilder::toString)
        .map(json -> {
            try {
                return objectMapper.readValue(json, TicketSummary.class);
            } catch (JsonProcessingException ex) {
                throw new IllegalArgumentException("Model output is not valid TicketSummary JSON", ex);
            }
        });
```

Ví dụ giả định `objectMapper` đã được cấu hình và `TicketSummary` là DTO của ứng dụng. Trong code thực tế, `readValue` có thể ném lỗi checked; hãy bọc hoặc ánh xạ lỗi theo chính sách của service. Cũng cần kiểm tra trạng thái kết thúc của model nếu metadata có sẵn trước khi coi JSON là hoàn chỉnh.

Nếu giao diện muốn hiển thị dần JSON, hãy coi phần đang hiển thị là bản nháp. Chỉ xác nhận dữ liệu hợp lệ và thực hiện hành động sau khi toàn bộ response đã kết thúc và qua validation.

## 12. Đo lường chất lượng streaming

Ngoài tổng thời gian gọi model, streaming có các chỉ số riêng:

| Chỉ số | Ý nghĩa | Vì sao hữu ích |
| --- | --- | --- |
| Time to first chunk | Thời gian từ lúc gửi request đến chunk đầu tiên | Đo thời gian người dùng bắt đầu thấy phản hồi |
| Inter-chunk latency | Khoảng thời gian giữa các chunk | Phát hiện luồng bị khựng hoặc tốc độ phát không đều |
| Total generation time | Thời gian đến khi luồng hoàn tất | Đo thời gian hoàn thành tác vụ |
| Chunk count/bytes | Số lượng và kích thước dữ liệu phát | Phân tích lưu lượng và bộ nhớ |
| Cancellation rate | Tỷ lệ luồng bị hủy | Hiểu người dùng rời đi hoặc request quá chậm |
| Error rate | Tỷ lệ luồng lỗi giữa chừng | Đánh giá độ ổn định của provider và transport |

Gắn correlation ID với lần gọi và ghi nhận model/provider, trạng thái, thời gian cùng usage cuối nếu có. Không ghi toàn bộ nội dung prompt/response vào log nếu chứa dữ liệu nhạy cảm.

## 13. Kiểm thử việc ghép chunk

Có thể kiểm thử phần xử lý luồng mà không cần gọi model thật bằng `Flux.just(...)` hoặc `Flux.error(...)`:

```java
Flux<String> chunks = Flux.just("Spring", " AI", " streaming");

Mono<String> complete = chunks
        .collect(StringBuilder::new, (builder, chunk) -> builder.append(chunk))
        .map(StringBuilder::toString);
```

Các trường hợp cần kiểm tra:

1. Nhiều chunk được nối đúng thứ tự và không tự thêm dấu phân cách.
2. Chunk rỗng được xử lý mà không làm sai nội dung.
3. Luồng hoàn tất bình thường phát đúng một chuỗi tổng hợp.
4. Luồng lỗi sau vài chunk không phát nội dung dở dang như kết quả hoàn chỉnh.
5. Cancellation giải phóng tài nguyên và không ghi trạng thái hoàn tất.
6. JSON chỉ được parse sau khi đã nhận đủ nội dung.
7. Mỗi subscription không vô tình tạo thêm một request model ngoài dự kiến.

Integration test với provider thật nên kiểm tra event stream, cancellation, timeout và metadata cuối trong môi trường có giới hạn chi phí. Không nên khẳng định ranh giới chunk cố định hoặc so sánh cách chia chunk giữa các lần chạy.

## 14. Tự kiểm tra

1. Vì sao chunk không nhất thiết tương ứng với một token hoặc một từ?
2. `.stream().content()` trả về kiểu dữ liệu nào và khác `.stream().chatResponse()` ra sao?
3. Vì sao cần nối chunk theo đúng thứ tự mà không tự thêm dấu cách?
4. `collect(...)` phát kết quả vào thời điểm nào và điều gì xảy ra nếu luồng lỗi?
5. Vì sao không nên subscribe hai lần vào cùng publisher nếu mỗi subscription có thể tạo một lần gọi model?
6. Cần xử lý ra sao khi client ngắt kết nối sau khi đã nhận một phần nội dung?
7. Vì sao không nên parse JSON hoặc thực thi nghiệp vụ từ một chunk chưa hoàn chỉnh?

Streaming giúp ứng dụng nhận nội dung sớm và tạo trải nghiệm phản hồi liên tục. Để dùng an toàn, hãy hiểu chunk chỉ là phần dữ liệu truyền tải, nối chúng đúng thứ tự, quản lý một subscription cho mỗi lần gọi, xử lý lỗi và cancellation, rồi chỉ xác thực hoặc lưu kết quả sau khi luồng hoàn tất thành công.
