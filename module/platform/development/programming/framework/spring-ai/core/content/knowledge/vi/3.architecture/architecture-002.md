# Quan hệ giữa ChatModel, StreamingChatModel và ChatClient

Trong Spring AI Core, `ChatModel`, `StreamingChatModel` và `ChatClient` cùng tham gia vào một luồng tương tác với mô hình chat, nhưng chúng nằm ở những tầng trừu tượng khác nhau. `StreamingChatModel` mô tả hợp đồng nhận kết quả theo luồng; `ChatModel` mở rộng hợp đồng đó và bổ sung lời gọi đồng bộ; `ChatClient` cung cấp API fluent cấp ứng dụng để tạo prompt, chọn cách nhận kết quả và chuyển đổi response.

Hiểu đúng quan hệ này giúp chọn đúng abstraction khi viết service Spring Boot, tổ chức dependency injection và xử lý sự khác biệt giữa phản hồi hoàn chỉnh với các phần dữ liệu được sinh dần. Trong phạm vi Spring AI Core, đây là nền tảng để xây dựng các tính năng chat, streaming, structured output và tích hợp provider một cách có kiểm soát.

## 1. Nhìn tổng thể kiến trúc

Ba thành phần không phải ba cách gọi tương đương. Chúng kết nối với nhau theo cấu trúc sau:

```mermaid
flowchart TB
    A[Spring Boot service] --> B[ChatClient]
    B --> C[Prompt]
    C --> D[ChatModel]
    D -. kế thừa .-> E[StreamingChatModel]
    D --> F[call Prompt]
    E --> G[stream Prompt]
    F --> H[ChatResponse]
    G --> I[Flux ChatResponse]
    H --> J[Kết quả hoàn chỉnh]
    I --> K[Các phần kết quả theo thời gian]
```

Có thể đọc sơ đồ theo ba ý:

1. `StreamingChatModel` là hợp đồng cấp thấp mô tả thao tác `stream(Prompt)` trả về `Flux<ChatResponse>`.
2. `ChatModel` kế thừa `StreamingChatModel` và bổ sung `call(Prompt)` trả về một `ChatResponse`. Một implementation `ChatModel` vì vậy có thể cung cấp cả hai kiểu tương tác.
3. `ChatClient` nằm ở tầng sử dụng. Nó nhận một `ChatModel`, giúp xây dựng prompt qua API fluent và cho phép chọn `call()` hoặc `stream()` khi thực thi.

Trong API Spring AI 1.0.x và 2.x, quan hệ kế thừa giữa `ChatModel` và `StreamingChatModel` được thể hiện trực tiếp trong định nghĩa interface. Hãy đối chiếu Javadoc đúng phiên bản dependency của dự án khi làm việc với release cũ hơn hoặc API đã thay đổi.

## 2. `StreamingChatModel`: hợp đồng trả kết quả theo luồng

`StreamingChatModel` đại diện cho khả năng gửi một `Prompt` và nhận các phần của phản hồi theo thời gian. API cốt lõi có dạng:

```java
public interface StreamingChatModel {
    Flux<ChatResponse> stream(Prompt prompt);
}
```

`Flux` thuộc Project Reactor. Nó biểu diễn một chuỗi phần tử có thể được phát ra sau khi phương thức trả về, thay vì yêu cầu ứng dụng chờ toàn bộ kết quả rồi mới nhận một đối tượng duy nhất.

Ví dụ gọi trực tiếp:

```java
Prompt prompt = new Prompt(
    new UserMessage("Giải thích dependency injection trong Spring.")
);

Flux<ChatResponse> responseStream = streamingChatModel.stream(prompt);

responseStream.subscribe(response -> {
    String chunk = response.getResult().getOutput().getText();
    System.out.print(chunk);
});
```

Trong ví dụ này, mỗi phần tử `ChatResponse` phát ra chứa dữ liệu nhận được ở một thời điểm của quá trình sinh. Một phần tử không nhất thiết là một từ, một câu hoặc một đoạn văn hoàn chỉnh. Ranh giới chunk phụ thuộc vào provider và cách model truyền dữ liệu.

Streaming phù hợp với giao diện chat cần hiển thị nội dung tăng dần, tác vụ có thời gian sinh dài hoặc pipeline reactive. Ứng dụng có thể chuyển các phần văn bản đến trình duyệt qua Server-Sent Events hoặc một giao thức streaming khác.

Một số điểm cần xử lý:

- **Hoàn tất:** biết khi luồng kết thúc bình thường để đóng trạng thái đang sinh.
- **Lỗi giữa luồng:** lỗi có thể xuất hiện sau khi người dùng đã nhận một phần câu trả lời. Giao diện cần thể hiện kết quả chưa hoàn chỉnh.
- **Hủy:** khi người dùng rời màn hình hoặc hủy request, cần truyền việc hủy xuống subscription để tránh tiếp tục tiêu tốn tài nguyên.
- **Backpressure:** subscriber có thể tiêu thụ chậm hơn tốc độ phát dữ liệu; cần thiết kế pipeline phù hợp với tải thực tế.
- **Không blocking:** tránh gọi `.block()` trên event loop của ứng dụng reactive.

Không phải provider hay model nào cũng hỗ trợ streaming ở cùng mức độ. Một implementation có thể không triển khai khả năng này hoặc ném `UnsupportedOperationException` khi gọi `stream()`. Việc một biến có kiểu `StreamingChatModel` chỉ cho biết hợp đồng Java; ứng dụng vẫn phải xác nhận khả năng của provider/model được cấu hình.

## 3. `ChatModel`: hợp đồng chat gồm đồng bộ và streaming

`ChatModel` là abstraction chính để tương tác với mô hình chat. Nó kế thừa `StreamingChatModel` và bổ sung lời gọi đồng bộ:

```java
public interface ChatModel
        extends Model<Prompt, ChatResponse>, StreamingChatModel {

    ChatResponse call(Prompt prompt);
}
```

Vì kế thừa `StreamingChatModel`, một `ChatModel` có cả hai thao tác:

| Thao tác | Kiểu trả về | Cách ứng dụng nhận kết quả |
| --- | --- | --- |
| `call(Prompt)` | `ChatResponse` | Nhận response sau khi lời gọi hoàn tất |
| `stream(Prompt)` | `Flux<ChatResponse>` | Nhận các phần response theo thời gian |

Ví dụ gọi đồng bộ:

```java
Prompt prompt = new Prompt(
    new UserMessage("Nêu ba lợi ích của dependency injection.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Ứng dụng nhận một `ChatResponse` sau khi model hoàn thành lời gọi. Cách này dễ sử dụng trong service nghiệp vụ cần kết quả trước khi thực hiện bước tiếp theo, chẳng hạn tạo bản tóm tắt hoặc phân loại một yêu cầu.

Nếu cùng model hỗ trợ streaming, có thể gọi phương thức kế thừa:

```java
Flux<ChatResponse> chunks = chatModel.stream(prompt);
```

Do đó, `ChatModel` thường là dependency phù hợp khi một thành phần cần quyền lựa chọn giữa đồng bộ và streaming. Nếu một thành phần chỉ cần streaming, có thể khai báo phụ thuộc ở kiểu hẹp hơn `StreamingChatModel` để thể hiện đúng nhu cầu.

`ChatResponse` là cấu trúc kết quả chung. Nó có thể chứa một hoặc nhiều `Generation` cùng metadata, tùy model và cấu hình. Với streaming, từng chunk có thể chỉ chứa một phần nội dung. Không nên xử lý chunk như thể đó là response hoàn chỉnh nếu nghiệp vụ cần toàn bộ văn bản hoặc một cấu trúc JSON hoàn chỉnh.

## 4. `ChatClient`: API fluent ở tầng ứng dụng

`ChatClient` cung cấp cách sử dụng dễ đọc hơn cho service Spring Boot. Nó được xây dựng trên một `ChatModel`, giúp ứng dụng ghép các thành phần của `Prompt`, thực hiện lời gọi và lấy kết quả theo kiểu mong muốn.

Trong Spring Boot, khi provider starter và cấu hình phù hợp đã được thiết lập, ứng dụng thường có thể nhận `ChatClient.Builder` qua dependency injection:

```java
@Service
public class AssistantService {
    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("Bạn là trợ lý kỹ thuật. Trả lời ngắn gọn và chính xác.")
            .user(question)
            .call()
            .content();
    }
}
```

Ở đây, `ChatClient` đảm nhiệm việc xây dựng prompt qua các lời gọi `.system()` và `.user()`. Khi gọi `.call().content()`, client sử dụng chế độ đồng bộ và trả nội dung văn bản sau khi model hoàn tất.

Nếu cần stream, service có thể dùng cùng client:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .system("Bạn là trợ lý kỹ thuật. Trả lời rõ ràng từng phần.")
        .user(question)
        .stream()
        .content();
}
```

`stream().content()` trả về `Flux<String>` để ứng dụng chuyển các phần văn bản đến tầng trình bày. Nếu cần giữ thông tin response đầy đủ hơn, có thể chọn phương thức trả về `ChatResponse` hoặc kiểu response tương ứng trong API của phiên bản đang dùng.

`ChatClient` còn cung cấp những cách lấy kết quả khác nhau:

| Cách lấy kết quả | Mục đích |
| --- | --- |
| `call().content()` | Lấy nội dung văn bản |
| `call().chatResponse()` | Lấy `ChatResponse` và metadata |
| `call().entity(MyDto.class)` | Chuyển đầu ra thành kiểu Java |
| `stream().content()` | Nhận các phần văn bản qua `Flux<String>` |
| `stream().chatResponse()` | Nhận các phần response có cấu trúc qua luồng |

Các phương thức cụ thể có thể khác theo phiên bản. Điểm kiến trúc không đổi là `ChatClient` tạo trải nghiệm API ở tầng ứng dụng, còn `ChatModel` thực hiện hợp đồng giao tiếp với model.

## 5. Luồng xử lý khi gọi qua ChatClient

Với lời gọi đồng bộ, quy trình khái quát như sau:

1. Service gọi `chatClient.prompt()` và thêm system message, user message, lịch sử hoặc dữ liệu cần thiết.
2. `ChatClient` tạo `Prompt` từ nội dung đã cấu hình.
3. Client gọi `ChatModel.call(prompt)`.
4. Provider integration chuyển prompt sang request của dịch vụ AI và gửi đi.
5. Provider trả kết quả; integration ánh xạ kết quả thành `ChatResponse`.
6. `ChatClient` cung cấp nội dung, response hoặc chuyển đổi sang kiểu Java theo phương thức ứng dụng đã chọn.

Với streaming, các bước chuẩn bị prompt và chọn model vẫn tương tự. Khác biệt chính nằm ở thao tác gọi: client sử dụng `stream(prompt)` và chuyển các phần response đến subscriber. Ứng dụng có thể bắt đầu hiển thị kết quả trước khi toàn bộ nội dung được sinh xong.

```mermaid
sequenceDiagram
    participant S as Service
    participant C as ChatClient
    participant M as ChatModel
    participant P as Provider API
    S->>C: prompt().user(question)
    alt Gọi đồng bộ
        S->>C: call().content()
        C->>M: call(Prompt)
        M->>P: Gửi request
        P-->>M: Response hoàn chỉnh
        M-->>C: ChatResponse
        C-->>S: String content
    else Streaming
        S->>C: stream().content()
        C->>M: stream(Prompt)
        M->>P: Gửi request streaming
        loop Khi có dữ liệu
            P-->>M: Một phần kết quả
            M-->>C: Flux chunk
            C-->>S: String chunk
        end
        P-->>M: Kết thúc luồng
    end
```

Sơ đồ mô tả trách nhiệm logic. Chi tiết HTTP client, scheduler, advisor và cách provider phân mảnh dữ liệu phụ thuộc cấu hình và implementation cụ thể.

## 6. Khi nào nên dùng abstraction nào?

Lựa chọn phụ thuộc vào tầng mã đang viết và mức kiểm soát cần có:

| Nhu cầu | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Service cần tạo prompt nhanh và lấy văn bản | `ChatClient` | API fluent giúp thể hiện rõ chỉ dẫn và dữ liệu đầu vào |
| Service cần lấy metadata hoặc response đầy đủ | `ChatClient` với `chatResponse()` hoặc `ChatModel` | Có thể truy cập `ChatResponse` thay vì chỉ lấy chuỗi văn bản |
| Service cần chọn đồng bộ hoặc streaming ở mức thấp | `ChatModel` | Có cả `call()` và `stream()` |
| Thành phần chỉ tiêu thụ dữ liệu streaming | `StreamingChatModel` | Phụ thuộc đúng hợp đồng mà thành phần cần |
| Xây dựng adapter, orchestrator hoặc lớp tích hợp riêng | `ChatModel` hoặc `StreamingChatModel` | Kiểm soát trực tiếp prompt, response và vòng đời gọi model |
| Ứng dụng cần advisors, cấu hình prompt mặc định hoặc chuyển đổi DTO | `ChatClient` | Cung cấp điểm mở rộng ở tầng ứng dụng |

Với phần lớn service nghiệp vụ trong ứng dụng Spring Boot, `ChatClient` là điểm bắt đầu thuận tiện. Dùng `ChatModel` trực tiếp khi cần kiểm soát chi tiết request/response hoặc đang xây dựng một abstraction cao hơn. Dùng `StreamingChatModel` khi muốn khai báo rõ một thành phần chỉ phụ thuộc khả năng streaming.

Không nên tạo một lớp wrapper quanh `ChatClient` chỉ để đổi tên vài phương thức. Một service bao quanh có ích khi nó thực sự bổ sung quy tắc nghiệp vụ, quản lý prompt, xác thực kết quả, chính sách retry hoặc kiểm soát quyền truy cập.

## 7. Dependency injection và cấu hình

Một implementation do provider starter cung cấp có thể được Spring Boot cấu hình thành bean `ChatModel`. Do `ChatModel` kế thừa `StreamingChatModel`, bean đó cũng có thể được sử dụng qua kiểu `StreamingChatModel` nếu implementation hỗ trợ thao tác streaming.

Ví dụ tiêm `ChatModel` để service có thể dùng cả hai chế độ:

```java
@Service
public class ModelGateway {
    private final ChatModel chatModel;

    public ModelGateway(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse complete(Prompt prompt) {
        return chatModel.call(prompt);
    }

    public Flux<ChatResponse> stream(Prompt prompt) {
        return chatModel.stream(prompt);
    }
}
```

Nếu chỉ cần streaming, có thể tiêm kiểu `StreamingChatModel`:

```java
@Service
public class StreamingGateway {
    private final StreamingChatModel streamingChatModel;

    public StreamingGateway(StreamingChatModel streamingChatModel) {
        this.streamingChatModel = streamingChatModel;
    }

    public Flux<ChatResponse> stream(Prompt prompt) {
        return streamingChatModel.stream(prompt);
    }
}
```

Đây là hai cách khai báo phụ thuộc thay thế nhau theo nhu cầu của thành phần. Nếu ứng dụng có nhiều provider hoặc nhiều bean cùng implement một interface, cần cấu hình bean được chọn bằng `@Qualifier`, `@Primary` hoặc cơ chế lựa chọn phù hợp. Không nên dựa vào thứ tự khởi tạo bean để chọn provider.

`ChatClient.Builder` thường được auto-configure dựa trên `ChatModel` đã có trong context. Khi cần nhiều client với prompt mặc định hoặc advisors khác nhau, có thể tạo các client riêng từ builder đã cấu hình. Hãy kiểm tra cách builder được cung cấp trong phiên bản Spring AI của dự án để tránh vô tình chia sẻ cấu hình có trạng thái giữa các luồng request.

## 8. Khác biệt quan trọng giữa call và stream

Hai chế độ có cùng mục tiêu là nhận câu trả lời của model nhưng có vòng đời khác nhau:

| Khía cạnh | `call()` | `stream()` |
| --- | --- | --- |
| Kiểu kết quả | Một `ChatResponse` | `Flux<ChatResponse>` |
| Thời điểm nhận dữ liệu | Sau khi lời gọi hoàn tất | Khi từng phần dữ liệu sẵn sàng |
| Trải nghiệm giao diện | Hiển thị sau khi có kết quả | Có thể hiển thị tăng dần |
| Xử lý lỗi | Lỗi của lời gọi | Lỗi có thể xuất hiện sau một số chunk |
| Hủy xử lý | Hủy request hoặc timeout theo client | Hủy subscription và kết nối streaming |
| Tài nguyên | Có thể giữ request trong thời gian chờ | Giữ subscription/kết nối trong suốt luồng |

Streaming không làm cho model suy luận nhanh hơn; nó thay đổi cách ứng dụng nhận và chuyển tiếp dữ liệu. Tổng thời gian hoàn thành có thể tương tự lời gọi đồng bộ, nhưng thời gian hiển thị phần đầu thường ngắn hơn. Khi đo hiệu năng, nên tách thời gian đến chunk đầu tiên, thời gian giữa các chunk và tổng thời gian hoàn tất.

Một chunk văn bản không nhất thiết là một câu hoàn chỉnh. Nếu ứng dụng cần kiểm tra JSON, validate DTO hoặc thực hiện quyết định nghiệp vụ dựa trên toàn bộ câu trả lời, hãy đợi luồng hoàn tất hoặc dùng cơ chế tổng hợp thích hợp trước khi xử lý. Không thực hiện side effect chỉ vì một phần nội dung tạm thời trông có vẻ hợp lệ.

## 9. Những lỗi thiết kế thường gặp

**Nhầm `ChatClient` là model:** `ChatClient` là facade ở tầng ứng dụng. Provider integration được kết nối qua `ChatModel`; việc đổi model thường liên quan đến cấu hình hoặc bean `ChatModel` mà client sử dụng.

**Cho rằng `ChatModel` chỉ hỗ trợ đồng bộ:** trong API 1.0.x và 2.x, `ChatModel` kế thừa `StreamingChatModel`. Tuy vậy, cần kiểm tra implementation có hỗ trợ streaming thực tế hay không.

**Cho rằng có `Flux` nghĩa là provider chắc chắn stream được:** kiểu trả về biểu diễn hợp đồng reactive, nhưng khả năng thực thi phụ thuộc implementation. Một số model có thể từ chối thao tác streaming.

**Dùng `.block()` trong luồng reactive:** thao tác này có thể chặn event loop và làm giảm khả năng phục vụ request. Hãy trả `Flux` đến tầng phù hợp hoặc chuyển công việc blocking sang scheduler được thiết kế cho mục đích đó.

**Coi chunk là response cuối cùng:** chunk có thể chứa nội dung chưa hoàn chỉnh. Hãy tổng hợp hoặc chờ hoàn tất khi cần JSON, DTO hay quyết định nghiệp vụ.

**Để `ChatClient` thay thế kiểm tra nghiệp vụ:** việc ánh xạ sang `String` hoặc DTO không chứng minh câu trả lời đúng. Service vẫn cần xác thực dữ liệu, kiểm tra quyền và áp dụng quy tắc nghiệp vụ.

## 10. Kiểm thử quan hệ giữa các abstraction

Kiểm thử nên xác nhận hành vi của service và cách nó sử dụng abstraction, không yêu cầu mô hình trả một câu văn cố định.

- Với service dùng `ChatModel`, giả lập `call(Prompt)` và xác minh prompt được tạo đúng; kiểm tra kết quả được ánh xạ đúng vào domain.
- Với service dùng `StreamingChatModel`, cung cấp một `Flux` gồm nhiều chunk và xác minh ứng dụng chuyển tiếp, tổng hợp hoặc hủy luồng theo yêu cầu.
- Với service dùng `ChatClient`, kiểm tra nội dung system/user message, tùy chọn model và cách lấy `content`, `chatResponse` hoặc `entity`.
- Với integration test, kiểm tra provider thật có hỗ trợ `call()` và `stream()` như cấu hình mong đợi; giới hạn số request và chi phí.
- Với test lỗi, mô phỏng timeout, exception khi bắt đầu stream và lỗi sau một vài chunk để xác minh ứng dụng không đánh dấu câu trả lời chưa hoàn tất thành thành công.

Đầu ra AI có tính không tất định. Unit test nên kiểm tra cấu trúc, quy tắc và trạng thái; evaluation test dùng bộ dữ liệu đại diện để theo dõi chất lượng. Khi thay provider hoặc phiên bản model, cần kiểm tra lại cả chế độ đồng bộ lẫn streaming vì metadata, finish reason, cách phân mảnh và hỗ trợ tính năng có thể khác nhau.

## 11. Tài liệu tham khảo

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): định nghĩa `ChatModel`, `StreamingChatModel`, `Prompt` và `ChatResponse`.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cách tạo prompt, gọi đồng bộ, streaming và lấy response qua `ChatClient`.
- [Spring AI 1.0.x Javadoc — ChatModel](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/chat/model/ChatModel.html) và [StreamingChatModel](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/chat/model/StreamingChatModel.html): hợp đồng interface của dòng 1.0.x.

Khi triển khai, hãy dùng tài liệu khớp với phiên bản Spring AI được khai báo trong dự án. Các ví dụ trong bài minh họa quan hệ và cách sử dụng API; import, constructor, builder và một số phương thức tiện ích có thể thay đổi giữa các phiên bản.
