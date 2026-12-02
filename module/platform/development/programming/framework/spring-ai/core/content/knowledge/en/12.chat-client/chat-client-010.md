# Tái sử dụng cấu hình client và tránh chia sẻ trạng thái yêu cầu

`ChatClient` là API fluent của Spring AI để xây dựng prompt và gọi mô hình chat. Trong ứng dụng Spring Boot, nhiều request thường dùng chung provider, model mặc định, system instruction và các tùy chọn vận hành. Tạo lại client cho từng request vừa lặp cấu hình vừa làm vòng đời tài nguyên khó kiểm soát. Ngược lại, lưu nội dung request hoặc lịch sử hội thoại vào field dùng chung của một service singleton có thể khiến dữ liệu giữa các người dùng bị trộn lẫn khi có request đồng thời.

Thiết kế phù hợp là tạo `ChatClient` đã cấu hình một lần trong Spring context rồi tái sử dụng; mỗi lần gọi tạo prompt, tham số và dữ liệu hội thoại riêng trong phạm vi request đó. Bài học này giải thích cách tổ chức cấu hình mặc định, tạo nhiều client có mục đích riêng, cô lập trạng thái request và kiểm thử an toàn khi có nhiều lời gọi cùng lúc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích phần nào của `ChatClient` nên được tái sử dụng và phần nào thuộc từng request.
- Tạo bean `ChatClient` đã cấu hình trong Spring Boot.
- Đặt system instruction và `ChatOptions` mặc định tại thời điểm xây dựng client.
- Dùng `@Qualifier` khi ứng dụng có nhiều client hoặc model.
- Tạo prompt, tham số và options riêng cho từng lần gọi.
- Tránh lưu user input, prompt hoặc conversation state trong field mutable của singleton service.
- Cô lập lịch sử hội thoại theo người dùng/phiên và xử lý request đồng thời.
- Kiểm thử rằng request của người dùng này không ảnh hưởng request khác.

## 1. Phân biệt cấu hình client và trạng thái request

Một ứng dụng thường có những giá trị ổn định trong suốt thời gian chạy:

- `ChatModel` hoặc provider được chọn cho một tác vụ.
- System instruction mặc định.
- `ChatOptions` mặc định như temperature và giới hạn đầu ra.
- Advisor hoặc cơ chế quan sát được cấu hình chung.
- Chính sách timeout, retry và các giới hạn vận hành được cấu hình ở tầng provider.

Những giá trị này phù hợp để cấu hình khi khởi tạo bean `ChatClient`.

Ngược lại, những dữ liệu sau thay đổi theo từng lần gọi:

- Câu hỏi hoặc nội dung người dùng gửi.
- Tham số template như ngôn ngữ, tên tài liệu hoặc loại tác vụ đã được backend xác thực.
- Các đoạn context được truy xuất cho request hiện tại.
- Conversation ID và message history của một phiên cụ thể.
- Tùy chọn được điều chỉnh riêng cho một tác vụ, nếu policy cho phép.
- `Prompt`, `ChatResponse` và dữ liệu trung gian trong quá trình xử lý.

Không lưu nhóm dữ liệu thứ hai vào field mutable dùng chung trong một bean singleton.

| Thành phần | Vòng đời phù hợp | Ví dụ |
|---|---|---|
| `ChatClient` đã build | Toàn ứng dụng hoặc một bean được định danh | Client hỏi đáp tài liệu |
| System instruction mặc định | Cấu hình client | Quy tắc trả lời của trợ lý |
| `ChatOptions` mặc định | Cấu hình client | Temperature mặc định |
| Request spec/prompt | Một lần gọi | Câu hỏi và context hiện tại |
| Conversation ID | Một phiên hội thoại | ID của cuộc trò chuyện đã xác thực |
| Message history | Một cuộc hội thoại được phân vùng | Các lượt user/assistant của phiên đó |
| Response | Một lần gọi | Nội dung và usage metadata |

## 2. Tạo `ChatClient` một lần trong Spring context

Khi provider starter đã cấu hình `ChatModel`, có thể tạo một bean `ChatClient` trong lớp cấu hình:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
            .defaultSystem("""
                Bạn là trợ lý của ứng dụng.
                Trả lời rõ ràng và nêu rõ khi thiếu dữ kiện.
                """)
            .defaultOptions(ChatOptions.builder()
                .temperature(0.2)
                .maxTokens(700)
                .build())
            .build();
    }
}
```

`ChatClient.builder(chatModel)` tạo builder từ model đã được Spring cấu hình. `defaultSystem(...)` và `defaultOptions(...)` đặt giá trị mặc định cho các request dùng client này. Sau khi gọi `build()`, bean có thể được inject vào nhiều service và tái sử dụng.

Tên phương thức hoặc option chi tiết có thể thay đổi theo phiên bản Spring AI/provider. Ví dụ `maxTokens` chỉ minh họa một giới hạn đầu ra; cần kiểm tra option được adapter đang dùng hỗ trợ. Không đưa API key vào builder. Credential, base URL và HTTP client thuộc cấu hình provider của Spring Boot.

### Inject client vào service

```java
@Service
public class DocumentAnswerService {
    private final ChatClient assistantChatClient;

    public DocumentAnswerService(ChatClient assistantChatClient) {
        this.assistantChatClient = assistantChatClient;
    }

    public String answer(String question) {
        return assistantChatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Mỗi lần gọi `prompt()` tạo một request spec mới để bổ sung nội dung của lượt hiện tại. Service không cần tạo lại `ChatClient` hoặc thay đổi cấu hình mặc định.

### Vì sao không build client trong mỗi request?

Nếu mỗi lần gọi đều dùng `ChatClient.builder(chatModel)...build()`, cấu hình mặc định có thể bị lặp ở nhiều nơi. Điều đó làm khó kiểm soát khi cần đổi system instruction, options, advisor hoặc cách quan sát. Tạo client tại composition/configuration layer giúp cấu hình tập trung và dễ review.

Việc build client một lần cũng không có nghĩa phải dùng duy nhất một client cho mọi tác vụ. Nếu các tác vụ cần system policy hoặc model khác nhau, hãy tạo các bean riêng có tên rõ ràng.

## 3. Quản lý cấu hình mặc định bằng properties

Không nên hard-code mọi giá trị trong lớp cấu hình nếu chúng cần thay đổi theo môi trường. Có thể gom các tham số ứng dụng vào `@ConfigurationProperties`:

```java
@ConfigurationProperties(prefix = "app.ai.assistant")
@Validated
public record AssistantClientProperties(
    @NotBlank String systemPrompt,
    @DecimalMin("0.0") @DecimalMax("2.0") double temperature,
    @Positive int maxOutputTokens
) {}
```

Đăng ký properties bằng `@ConfigurationPropertiesScan` ở lớp ứng dụng hoặc `@EnableConfigurationProperties` trong lớp cấu hình.

```yaml
app:
  ai:
    assistant:
      system-prompt: "Trả lời bằng tiếng Việt, không suy đoán khi thiếu dữ kiện."
      temperature: 0.2
      max-output-tokens: 700
```

Sau đó dùng properties khi tạo client:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatModel chatModel,
            AssistantClientProperties properties) {
        ChatOptions defaults = ChatOptions.builder()
            .temperature(properties.temperature())
            .maxTokens(properties.maxOutputTokens())
            .build();

        return ChatClient.builder(chatModel)
            .defaultSystem(properties.systemPrompt())
            .defaultOptions(defaults)
            .build();
    }
}
```

Các giá trị số chỉ mang tính minh họa. Miền giá trị và cách diễn giải của temperature hoặc giới hạn token phụ thuộc model/provider. Nếu provider có namespace cấu hình riêng cho model, API key và endpoint, hãy giữ các giá trị đó trong cấu hình provider tương ứng.

## 4. Nhiều client cho nhiều tác vụ

Một ứng dụng có thể có client cho hỏi đáp tài liệu, phân loại ticket và tóm tắt. Mỗi client có thể dùng model, system instruction hoặc options mặc định khác nhau.

```java
@Configuration
public class AiClientConfiguration {

    @Bean("summaryChatClient")
    ChatClient summaryChatClient(
            @Qualifier("summaryChatModel") ChatModel model) {
        return ChatClient.builder(model)
            .defaultSystem("Tóm tắt tài liệu, giữ lại dữ kiện quan trọng.")
            .defaultOptions(ChatOptions.builder()
                .temperature(0.2)
                .maxTokens(900)
                .build())
            .build();
    }

    @Bean("classificationChatClient")
    ChatClient classificationChatClient(
            @Qualifier("classificationChatModel") ChatModel model) {
        return ChatClient.builder(model)
            .defaultSystem("Phân loại theo tập nhãn đã được cung cấp.")
            .defaultOptions(ChatOptions.builder()
                .temperature(0.0)
                .maxTokens(120)
                .build())
            .build();
    }
}
```

Đây là ví dụ wiring cho ứng dụng đã khai báo hai bean `ChatModel` tương ứng. Nếu chỉ có một model, không cần tạo các qualifier giả. Tên qualifier phải khớp bean thực tế; nếu thiếu bean, Spring sẽ báo lỗi khi khởi tạo context.

Service sử dụng đúng client:

```java
@Service
public class TicketClassificationService {
    private final ChatClient classificationChatClient;

    public TicketClassificationService(
            @Qualifier("classificationChatClient") ChatClient client) {
        this.classificationChatClient = client;
    }
}
```

Việc chọn client nên do cấu hình backend quyết định theo tác vụ. Không nhận tên bean, provider hoặc model ID tùy ý từ request công khai.

## 5. Giữ dữ liệu request trong phạm vi từng lời gọi

Một service Spring thường là singleton. Nhiều request có thể gọi cùng một instance đồng thời. Vì vậy, field của service chỉ nên chứa dependency ổn định như `ChatClient`, repository hoặc properties bất biến.

Ví dụ không an toàn:

```java
@Service
public class UnsafeAssistantService {
    private final ChatClient chatClient;
    private String currentQuestion;

    public UnsafeAssistantService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        this.currentQuestion = question;
        return chatClient.prompt()
            .user(this.currentQuestion)
            .call()
            .content();
    }
}
```

Nếu hai thread gọi `answer()` cùng lúc, thread thứ hai có thể ghi đè `currentQuestion` trước khi thread thứ nhất đọc giá trị. Kết quả là request có thể nhận câu hỏi của người khác.

Phiên bản an toàn giữ dữ liệu trong biến cục bộ:

```java
@Service
public class AssistantService {
    private final ChatClient chatClient;

    public AssistantService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        String validatedQuestion = validate(question);

        return chatClient.prompt()
            .user(user -> user.text("Câu hỏi: {question}")
                .param("question", validatedQuestion))
            .call()
            .content();
    }

    private String validate(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("question must not be blank");
        }
        return question.trim();
    }
}
```

`validatedQuestion` chỉ tồn tại trong lần gọi phương thức đó. `ChatClient` được tái sử dụng, còn request spec và dữ liệu động được tạo riêng cho từng lời gọi.

### Những đối tượng không nên lưu trong field dùng chung

- User input hoặc nội dung tài liệu của request hiện tại.
- `Prompt`, request spec của `ChatClient` hoặc builder đang được cấu hình dở.
- Danh sách message có thể bị thêm/xóa trong từng request.
- Map tham số template được tái sử dụng và sửa đổi giữa các request.
- `ChatResponse` hoặc kết quả tạm thời của người dùng trước.
- Conversation ID hoặc message history của phiên hiện tại.

Nếu cần giữ cấu hình, dùng properties bất biến hoặc object được tạo xong trước khi publish bean. Nếu cần giữ lịch sử, dùng kho memory có phân vùng theo conversation/user thay vì field trong singleton.

## 6. Không sửa builder dùng chung trong lúc xử lý request

`ChatClient.Builder` là đối tượng dùng để cấu hình client. Hãy hoàn tất cấu hình và gọi `build()` ở giai đoạn khởi tạo bean. Không giữ builder trong service rồi thay `defaultSystem`, `defaultOptions` hoặc model cho từng request.

Ví dụ thiết kế cần tránh:

```java
// Không nên: thay đổi cấu hình builder dùng chung theo request.
sharedBuilder.defaultSystem(request.systemPrompt());
ChatClient client = sharedBuilder.build();
```

Hai request đồng thời có thể can thiệp vào trạng thái builder và khiến request dùng nhầm cấu hình. Ngoài ra, việc cho request công khai thay đổi system prompt có thể mở đường để người dùng sửa policy của ứng dụng.

Nếu một tác vụ cần options riêng, tạo `ChatOptions` mới trong phương thức và gắn vào request spec:

```java
public String summarize(String document, int outputLimit) {
    ChatOptions requestOptions = ChatOptions.builder()
        .temperature(0.2)
        .maxTokens(outputLimit)
        .build();

    return chatClient.prompt()
        .user(user -> user.text("Tóm tắt tài liệu sau: {document}")
            .param("document", document))
        .options(requestOptions)
        .call()
        .content();
}
```

`outputLimit` cần được kiểm tra với giới hạn mà backend cho phép trước khi tạo options. Cách kết hợp options mặc định và options theo request có thể phụ thuộc phiên bản Spring AI/provider; hãy kiểm thử giá trị hiệu lực cuối cùng thay vì giả định mọi option đều được ghi đè theo cùng một cách.

## 7. Cô lập lịch sử hội thoại

Tái sử dụng `ChatClient` không có nghĩa chia sẻ lịch sử giữa mọi người dùng. Lịch sử phải được lưu và truy xuất theo một định danh hội thoại đã được xác thực.

Một luồng phù hợp:

1. Backend xác thực người dùng và xác định tenant/phiên hội thoại.
2. Tạo hoặc kiểm tra quyền với conversation ID.
3. Lấy lịch sử chỉ thuộc conversation đó.
4. Chọn các message cần thiết và giới hạn token.
5. Tạo prompt cho request hiện tại bằng client dùng chung.
6. Lưu message và kết quả vào đúng conversation sau khi xử lý thành công.

Không dùng một biến `currentConversationId` trong service singleton. Cũng không dùng một conversation ID cố định cho mọi request nếu advisor hoặc memory dùng ID đó để tải lịch sử.

Nếu sử dụng chat memory advisor của Spring AI, truyền conversation ID theo từng request qua cơ chế được phiên bản đang dùng hỗ trợ. ID cần được lấy từ ngữ cảnh đã xác thực, không tin trực tiếp một ID do client gửi mà chưa kiểm tra quyền. Cấu hình advisor có thể được tái sử dụng, nhưng tham số conversation phải riêng cho mỗi lời gọi.

### Không nhầm memory với client configuration

Client configuration mô tả cách gọi model. Memory lưu message của các cuộc hội thoại. Hai phần có vòng đời khác nhau:

- `ChatClient` có thể là bean singleton.
- Advisor có thể được cấu hình cùng client nếu nó không chứa trạng thái request dùng chung có thể thay đổi.
- Conversation ID và history thuộc từng phiên.
- Kho memory phải phân vùng dữ liệu và áp dụng quyền truy cập.

Giới hạn số message không bảo đảm giới hạn token; cần kiểm soát cả độ dài nội dung khi dựng prompt.

## 8. Xử lý request đồng thời và reactive flow

Trong môi trường web, nhiều request có thể được xử lý đồng thời trên cùng service và cùng `ChatClient`. Thiết kế không trạng thái ở tầng service giúp tránh race condition và rò rỉ dữ liệu.

Với Reactor, giữ dữ liệu cần thiết trong biến cục bộ hoặc truyền tường minh qua chuỗi reactive. Không dùng `ThreadLocal` để giữ user ID, conversation ID hoặc prompt context nếu luồng có thể chuyển thread. Nếu cần truyền metadata xuyên suốt reactive pipeline, dùng Reactor Context hoặc cơ chế context propagation phù hợp.

Ví dụ streaming:

```java
public Flux<String> streamAnswer(String question) {
    String validatedQuestion = validate(question);

    return chatClient.prompt()
        .user(validatedQuestion)
        .stream()
        .content();
}
```

Mỗi lần gọi `streamAnswer` tạo một request spec riêng và trả về publisher của request đó. Không lưu `Flux` của một người dùng vào field để chia sẻ cho người dùng khác. Cần để cancellation và lỗi truyền đúng tới subscriber, đồng thời không coi stream bị ngắt là kết quả hoàn tất.

### Giới hạn tải vẫn cần được quản lý

Client dùng chung không tự giới hạn số request đang chạy. Nếu provider có rate limit hoặc ứng dụng có ngân sách concurrency, cần cấu hình giới hạn ở tầng phù hợp như rate limiter, bulkhead, semaphore hoặc gateway. Không giải quyết tải đồng thời bằng cách dùng chung một mutable request object hoặc khóa toàn bộ service nếu không có lý do cụ thể.

## 9. Kiểm thử khả năng tái sử dụng và cô lập trạng thái

### Kiểm thử cấu hình mặc định

Kiểm tra bean được tạo đúng model, system instruction, options mặc định và advisor. Nếu có nhiều client, xác nhận qualifier nối đúng client với service tương ứng.

### Kiểm thử request độc lập

Gọi service với hai input khác nhau và capture `Prompt` được gửi tới `ChatModel`. Xác nhận mỗi prompt chứa đúng input của nó và không có dữ liệu từ request còn lại.

Ví dụ ý tưởng với Mockito:

```java
ArgumentCaptor<Prompt> promptCaptor = ArgumentCaptor.forClass(Prompt.class);

service.answer("Câu hỏi A");
service.answer("Câu hỏi B");

verify(chatModel, times(2)).call(promptCaptor.capture());
List<Prompt> prompts = promptCaptor.getAllValues();

assertThat(prompts.get(0)).containsUserText("Câu hỏi A");
assertThat(prompts.get(1)).containsUserText("Câu hỏi B");
```

`containsUserText(...)` ở đây là hàm trợ giúp giả định của test để minh họa ý tưởng; có thể thay bằng cách đọc message list từ `Prompt` theo API thực tế. Cần kiểm tra thêm rằng prompt thứ nhất không chứa dữ liệu của B và prompt thứ hai không chứa dữ liệu của A.

### Kiểm thử đồng thời

Dùng executor hoặc công cụ test concurrency để gửi nhiều request cùng lúc với dữ liệu đánh dấu khác nhau. Mock `ChatModel` có thể giữ lại các prompt nhận được rồi trả response tương ứng. Xác nhận không có request nào nhận nhầm input, conversation ID hoặc kết quả.

Không chỉ kiểm thử tuần tự; race condition thường chỉ xuất hiện khi các lời gọi chồng lấp thời gian.

### Kiểm thử conversation isolation

Tạo hai conversation thuộc hai người dùng hoặc tenant khác nhau, lưu message riêng và gửi request tiếp theo cho từng conversation. Xác nhận mỗi prompt chỉ nhận lịch sử được phép. Thử cả trường hợp người dùng đoán hoặc gửi conversation ID của người khác; backend phải từ chối hoặc không trả lịch sử đó.

### Kiểm thử streaming và cancellation

Xác nhận mỗi subscriber nhận đúng stream của request, cancellation không làm ảnh hưởng request khác và lỗi của một stream không kết thúc publisher của request khác. Không dùng một mutable buffer dùng chung để ghép nội dung từ nhiều stream.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Tạo `ChatClient` trong mỗi request | Cấu hình lặp và khó quản lý vòng đời | Build bean tại configuration layer |
| Thay đổi `ChatClient.Builder` dùng chung | Request đồng thời có thể nhận cấu hình sai | Chỉ cấu hình builder lúc khởi tạo |
| Lưu user input trong field singleton | Dữ liệu request có thể ghi đè lẫn nhau | Dùng biến cục bộ theo lần gọi |
| Lưu `Prompt` hoặc request spec trong field | Request có thể chia sẻ dữ liệu động | Tạo prompt/spec mới trong mỗi phương thức |
| Dùng conversation ID cố định | Lịch sử nhiều người dùng bị trộn | Dùng ID được xác thực cho từng conversation |
| Dùng ThreadLocal trong reactive pipeline | Context có thể mất hoặc gắn sai thread | Truyền tường minh hoặc dùng Reactor Context |
| Dùng chung mutable list/map cho template | Tham số có thể thay đổi giữa lúc render | Tạo collection riêng hoặc immutable per request |
| Cho client tự chọn model tùy ý | Có thể truy cập model hoặc chi phí ngoài policy | Ánh xạ tác vụ sang client/model được phê duyệt |
| Cho rằng singleton tự giới hạn concurrency | Có thể vượt rate limit hoặc quá tải | Dùng giới hạn tải và rate control riêng |

## 11. Quy trình triển khai

Khi thêm `ChatClient` vào ứng dụng Spring AI, có thể làm theo thứ tự:

1. Xác định các nhóm tác vụ và model/provider cần dùng.
2. Định nghĩa system instruction, options và advisor mặc định cho từng client.
3. Tạo bean `ChatClient` trong lớp cấu hình bằng model đã được Spring inject.
4. Dùng tên bean và `@Qualifier` nếu có nhiều client.
5. Inject client vào service qua constructor.
6. Tạo prompt, template parameters và request options mới trong từng lần gọi.
7. Giữ lịch sử trong memory store có phân vùng theo conversation/user.
8. Tránh field mutable, builder mutation và ThreadLocal cho dữ liệu request.
9. Kiểm thử request độc lập, đồng thời, conversation isolation và cancellation.
10. Theo dõi concurrency, latency, usage và lỗi; không ghi nội dung nhạy cảm vào log.

## Kết luận

`ChatClient` đã được cấu hình có thể được tạo một lần trong Spring context và tái sử dụng qua nhiều request. System instruction, options mặc định, model và advisor thuộc cấu hình client; câu hỏi, tham số template, prompt, conversation ID và message history thuộc từng lần gọi hoặc từng phiên hội thoại.

Giữ service singleton không trạng thái, không sửa builder dùng chung trong lúc xử lý request, tạo request spec và dữ liệu động riêng cho mỗi lời gọi, đồng thời phân vùng memory theo conversation đã xác thực. Cách tổ chức này giúp tận dụng cấu hình client dùng chung mà vẫn bảo vệ tính riêng tư và tính đúng đắn khi nhiều người dùng gọi model đồng thời.
