# Tạo lớp dịch vụ bao bọc ChatModel

`ChatModel` là abstraction cốt lõi của Spring AI để gửi một `Prompt` tới mô hình chat và nhận lại `ChatResponse`. Có thể gọi trực tiếp `ChatModel` từ bất kỳ bean Spring nào, nhưng nếu controller, use case và nhiều service cùng tự tạo prompt, chọn options rồi xử lý response, logic tích hợp AI sẽ bị lặp lại và khó kiểm soát.

Một lớp dịch vụ bao bọc `ChatModel` tạo ra điểm tập trung để xây dựng prompt, áp dụng options mặc định, gọi model, kiểm tra response và chuẩn hóa lỗi. Lớp này giúp các thành phần khác trong ứng dụng sử dụng khả năng sinh nội dung qua một API rõ ràng. Bài học trình bày cách thiết kế lớp dịch vụ đó trong Spring Boot, cách giữ ranh giới giữa tích hợp kỹ thuật và nghiệp vụ, cùng cách kiểm thử và vận hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của `ChatModel` và lý do nên đặt lời gọi trong một lớp dịch vụ.
- Thiết kế API dịch vụ nhận yêu cầu của ứng dụng và trả về kiểu dữ liệu phù hợp.
- Tạo `Prompt` từ system/user message và áp dụng `ChatOptions`.
- Inject `ChatModel` bằng constructor injection trong Spring Boot.
- Kiểm tra `ChatResponse`, xử lý kết quả rỗng và ánh xạ lỗi provider.
- Bổ sung streaming khi use case cần nhận nội dung theo từng phần.
- Giữ lớp dịch vụ nhỏ, dễ kiểm thử và không để kiểu Spring AI lan vào domain.

## 1. `ChatModel` trong kiến trúc Spring AI

`ChatModel` đại diện cho khả năng gọi một mô hình chat. Ở mức cơ bản, ứng dụng tạo `Prompt`, gọi `chatModel.call(prompt)` và nhận `ChatResponse`. `Prompt` chứa các message và tùy chọn của request; `ChatResponse` chứa kết quả do model trả về cùng metadata nếu provider hỗ trợ.

Luồng gọi đơn giản:

```mermaid
flowchart TD
    C[Controller hoặc use case] --> S[Chat service]
    S --> P[Tạo Prompt và ChatOptions]
    P --> M[ChatModel]
    M --> A[Provider adapter]
    A --> API[Provider API]
    API --> R[ChatResponse]
    R --> S
    S --> C
```

Spring AI starter thường cấu hình `ChatModel` dựa trên provider và các property của Spring Boot. Ứng dụng có thể inject abstraction này mà không cần tự tạo HTTP client hoặc quản lý API key trong lớp dịch vụ.

### Vì sao nên bao bọc lời gọi?

Một lớp dịch vụ tập trung có thể đảm nhiệm:

- Tạo system message và user message theo quy ước của ứng dụng.
- Chọn `ChatOptions` mặc định hoặc theo loại tác vụ.
- Kiểm tra dữ liệu đầu vào và giới hạn kích thước trước khi gửi.
- Gọi `ChatModel` và kiểm tra cấu trúc response.
- Chuyển lỗi provider thành loại lỗi mà ứng dụng hiểu.
- Ghi nhận metadata cần thiết như model, usage, latency và trạng thái hoàn tất.
- Cung cấp một API ổn định cho controller hoặc use case.

Nhờ đó, controller không cần biết cách tạo `Prompt`, còn use case không cần phụ thuộc vào chi tiết response của một provider.

### Lớp dịch vụ không nên làm mọi việc

Không nên biến wrapper thành một service khổng lồ chứa mọi prompt, quyền truy cập, truy xuất dữ liệu, nghiệp vụ và xử lý tool. Hãy giữ trách nhiệm rõ ràng:

- Controller tiếp nhận request HTTP và ánh xạ dữ liệu đầu vào.
- Use case kiểm tra quyền, trạng thái và quy tắc nghiệp vụ.
- Dịch vụ tích hợp AI tạo request phù hợp, gọi `ChatModel` và ánh xạ kết quả.
- Domain/application service xác thực kết quả trước khi dùng cho quyết định nghiệp vụ.

Với nhiều tác vụ khác nhau, có thể tạo các facade theo tác vụ như `DocumentSummaryService` hoặc `TicketClassificationService`, cùng dùng một thành phần tích hợp thấp hơn. Không nên gom mọi loại prompt vào một phương thức với nhiều cờ boolean hoặc chuỗi `taskType` không được kiểm soát.

## 2. Thiết kế hợp đồng của lớp dịch vụ

Trước khi viết code, hãy xác định thành phần gọi dịch vụ cần truyền gì và nhận gì. Một API đơn giản có thể nhận câu hỏi và trả về văn bản:

```java
public interface ChatGenerationService {
    String generate(String userInput);
}
```

Đây là lựa chọn phù hợp cho một tính năng nhỏ chỉ cần text. Khi tác vụ có thêm thông tin, hãy dùng request object thay vì mở rộng phương thức bằng nhiều tham số rời rạc:

```java
public record ChatGenerationRequest(
    String instruction,
    String input
) {}
```

Với kết quả, có thể trả về chuỗi nếu caller chỉ cần nội dung. Nếu ứng dụng cần metadata đã được chuẩn hóa, định nghĩa response riêng:

```java
public record GeneratedAnswer(
    String content,
    String model,
    Integer promptTokens,
    Integer completionTokens
) {}
```

Các trường metadata có thể không có vì một số provider không trả usage hoặc không trả model theo cùng cách. Dùng kiểu nullable/optional phù hợp và không tự đặt số token mặc định bằng 0 khi thực tế không biết.

### Có nên trả thẳng `ChatResponse`?

Nếu wrapper chỉ là một lớp tích hợp nội bộ rất mỏng, trả `ChatResponse` có thể hữu ích cho một số adapter hoặc tầng kỹ thuật cần metadata đầy đủ. Tuy nhiên, khi `ChatResponse` đi vào controller hoặc domain, các thành phần đó bị gắn với abstraction của Spring AI.

Thông thường, nên giữ `ChatResponse` bên trong adapter rồi chuyển thành kiểu dữ liệu của ứng dụng. Chỉ để `ChatResponse` vượt qua ranh giới khi caller thực sự là một thành phần kỹ thuật làm việc trực tiếp với Spring AI.

## 3. Inject `ChatModel` bằng Spring Boot

Khi provider starter được thêm vào dự án và cấu hình hợp lệ, Spring AI có thể auto-configure bean `ChatModel`. Lớp dịch vụ nhận bean qua constructor injection:

```java
@Service
public class BasicChatService {
    private final ChatModel chatModel;

    public BasicChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
```

Constructor injection giúp dependency hiện rõ, hỗ trợ kiểm thử bằng mock/fake và bảo đảm service không tự tạo model mới trong mỗi lần gọi.

Không khởi tạo provider client hoặc `ChatModel` thủ công bên trong phương thức `generate()`. Cấu hình endpoint, API key, model mặc định, HTTP client và timeout thuộc Spring Boot/provider configuration. Wrapper chỉ sử dụng bean đã được Spring tạo.

### Khi có nhiều `ChatModel`

Nếu ứng dụng cấu hình nhiều provider hoặc nhiều model, có thể xuất hiện nhiều bean cùng kiểu `ChatModel`. Khi đó, cần chọn rõ bean bằng `@Qualifier`, `@Primary` hoặc cấu hình có điều kiện.

Ví dụ:

```java
@Service
public class SummaryChatService {
    private final ChatModel summaryModel;

    public SummaryChatService(
            @Qualifier("summaryChatModel") ChatModel summaryModel) {
        this.summaryModel = summaryModel;
    }
}
```

Tên bean trong ví dụ cần khớp với bean được khai báo trong cấu hình của ứng dụng. Không dựa vào thứ tự khởi tạo hoặc thứ tự khai báo dependency để chọn model.

## 4. Cấu hình options cho dịch vụ

`ChatOptions` chứa các tùy chọn cho request, ví dụ temperature, giới hạn token đầu ra và model nếu adapter hỗ trợ chọn model theo request. Không nên hard-code các giá trị vận hành rải rác trong nhiều lớp.

Có thể gom cấu hình ứng dụng vào `@ConfigurationProperties`:

```java
@ConfigurationProperties(prefix = "app.ai.chat")
@Validated
public record ChatServiceProperties(
    @NotBlank String systemInstruction,
    @DecimalMin("0.0") @DecimalMax("2.0") double temperature,
    @Positive int maxOutputTokens
) {}
```

Đăng ký configuration properties bằng `@ConfigurationPropertiesScan` ở lớp ứng dụng hoặc `@EnableConfigurationProperties` trong lớp cấu hình phù hợp.

Ví dụ YAML:

```yaml
app:
  ai:
    chat:
      system-instruction: "Trả lời rõ ràng, không suy đoán khi thiếu dữ kiện."
      temperature: 0.2
      max-output-tokens: 700
```

Giá trị temperature và giới hạn token hợp lệ phụ thuộc model/provider. Ví dụ trên chỉ minh họa cấu trúc; cần kiểm tra miền giá trị và option được hỗ trợ bởi adapter thực tế. API key và base URL nên nằm trong namespace provider/secret configuration, không đưa vào `ChatServiceProperties` nếu wrapper không cần đọc trực tiếp.

## 5. Xây dựng `Prompt` trong service wrapper

Một wrapper cơ bản có thể nhận `ChatModel` và `ChatServiceProperties`, sau đó tạo prompt cho từng lần gọi:

```java
@Service
public class DefaultChatGenerationService implements ChatGenerationService {
    private final ChatModel chatModel;
    private final ChatServiceProperties properties;

    public DefaultChatGenerationService(
            ChatModel chatModel,
            ChatServiceProperties properties) {
        this.chatModel = chatModel;
        this.properties = properties;
    }

    @Override
    public String generate(String userInput) {
        if (userInput == null || userInput.isBlank()) {
            throw new IllegalArgumentException("userInput must not be blank");
        }

        Prompt prompt = new Prompt(List.of(
            new SystemMessage(properties.systemInstruction()),
            new UserMessage(userInput)
        ), ChatOptions.builder()
            .temperature(properties.temperature())
            .maxTokens(properties.maxOutputTokens())
            .build());

        ChatResponse response = chatModel.call(prompt);
        return extractText(response);
    }

    private String extractText(ChatResponse response) {
        if (response == null || response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new EmptyAiResponseException();
        }

        String text = response.getResult().getOutput().getText();
        if (text == null || text.isBlank()) {
            throw new EmptyAiResponseException();
        }
        return text;
    }
}
```

Ví dụ minh họa API Spring AI phổ biến: `ChatModel.call(Prompt)`, `Prompt`, `SystemMessage`, `UserMessage` và `ChatOptions.builder()`. Chữ ký builder hoặc tên option có thể thay đổi theo phiên bản; hãy đối chiếu dependency Spring AI đang dùng. Các exception `EmptyAiResponseException` là loại lỗi do ứng dụng tự định nghĩa.

### Vì sao kiểm tra đầu vào ở đây?

Wrapper có thể thực hiện các kiểm tra kỹ thuật chung như null, rỗng, giới hạn độ dài hoặc loại dữ liệu. Các kiểm tra nghiệp vụ như người dùng có quyền đọc tài liệu, tài liệu có được phép xử lý hay không vẫn thuộc use case trước khi gọi wrapper.

Nếu wrapper được dùng cho nhiều tác vụ, không nên áp một system instruction duy nhất cho mọi tình huống. Có thể truyền một `ChatGenerationRequest` gồm instruction đã được use case chọn từ policy được kiểm soát, hoặc tạo facade riêng theo tác vụ để tránh caller gửi system prompt tùy ý.

### Tránh chia sẻ trạng thái mutable giữa request

`ChatModel` thường được dùng như bean singleton. Không lưu prompt hiện tại, user input, response hoặc message history trong field mutable của service. Hãy tạo `Prompt` và dữ liệu theo từng lời gọi để các request đồng thời không ghi đè ngữ cảnh của nhau.

## 6. Xử lý `ChatResponse` và metadata

`ChatResponse` không chỉ chứa nội dung văn bản. Tùy provider, nó có thể mang metadata về model, usage, finish reason hoặc thông tin phục vụ quan sát. Nếu service chỉ trả về `String`, cần quyết định liệu metadata có cần được ghi nhận trước khi chuyển đổi.

Một cách xử lý tổng quát:

1. Kiểm tra response có tồn tại.
2. Kiểm tra result/output có dữ liệu.
3. Lấy text và xử lý trường hợp rỗng.
4. Đọc usage hoặc metadata nếu provider trả về.
5. Xác định response có hoàn tất bình thường hay bị dừng do giới hạn.
6. Chuyển nội dung sang kiểu response của ứng dụng.

Ví dụ ghi usage khi có:

```java
ChatResponse response = chatModel.call(prompt);
var usage = response.getMetadata().getUsage();

if (usage != null) {
    log.info("AI usage: prompt={}, completion={}, total={}",
        usage.getPromptTokens(),
        usage.getCompletionTokens(),
        usage.getTotalTokens());
}
```

Đoạn code minh họa cách đọc usage metadata trong các phiên bản Spring AI cung cấp API tương ứng. Usage có thể vắng mặt tùy provider và kiểu request; không được coi thiếu metadata là lỗi sinh nội dung. Khi log, chỉ ghi số liệu và metadata đã được lọc, không ghi API key hoặc prompt chứa dữ liệu nhạy cảm.

### Kết quả bị cắt hoặc không đầy đủ

Nếu provider cho biết response kết thúc do chạm giới hạn output, wrapper có thể đánh dấu trạng thái không hoàn chỉnh hoặc chuyển thành lỗi phù hợp. Không nên trả một đoạn JSON bị cắt như thể đó là kết quả hợp lệ. Với tác vụ văn bản, có thể trả trạng thái completion cùng nội dung để caller quyết định cách hiển thị.

## 7. Chuẩn hóa lỗi từ provider

Lời gọi `ChatModel` có thể thất bại vì xác thực, quyền truy cập, model không tồn tại, rate limit, quota, lỗi mạng, timeout, context window hoặc lỗi nội bộ của provider. Nếu mọi lớp đều phải hiểu exception riêng của từng adapter, việc đổi provider sẽ lan thay đổi khắp ứng dụng.

Wrapper có thể chuyển lỗi thành các loại lỗi ứng dụng, ví dụ:

| Loại lỗi ứng dụng | Ý nghĩa | Hành vi thường phù hợp |
|---|---|---|
| `AiAuthenticationException` | Credential không hợp lệ hoặc thiếu quyền | Báo lỗi cấu hình, không retry liên tục |
| `AiRateLimitException` | Provider giới hạn tần suất | Backoff theo chính sách và giới hạn retry |
| `AiProviderUnavailableException` | Provider tạm thời không sẵn sàng | Có thể retry có giới hạn hoặc dùng fallback được phê duyệt |
| `AiContextLimitException` | Prompt vượt giới hạn ngữ cảnh | Giảm lịch sử/context hoặc chia tác vụ |
| `AiInvalidResponseException` | Response rỗng hoặc không đúng hợp đồng | Ghi nhận lỗi và xử lý theo use case |
| `AiRequestRejectedException` | Request không hợp lệ hoặc model không hỗ trợ option | Sửa request/cấu hình, không retry nguyên trạng |

Tên exception trên là ví dụ do ứng dụng định nghĩa. Exception cụ thể của provider có thể khác nhau giữa các starter và phiên bản.

### Chỉ retry lỗi có khả năng hồi phục

Không phải lỗi nào cũng nên retry. Rate limit hoặc một số lỗi mạng có thể hồi phục; lỗi xác thực, model không tồn tại hoặc prompt vượt context thường không tự hết khi gửi lại cùng request.

Hãy xác định một nơi chịu trách nhiệm retry để tránh nhân số lần gọi. Nếu HTTP client, wrapper và use case đều tự retry, một thao tác có thể tạo nhiều request hơn dự kiến, làm tăng chi phí và độ trễ.

### Không nuốt lỗi

Tránh catch mọi exception rồi trả về chuỗi rỗng hoặc một câu trả lời giả. Cách đó khiến caller không phân biệt được model trả nội dung rỗng với provider bị lỗi. Nếu cần fallback text cho giao diện, hãy chuyển trạng thái lỗi rõ ràng và giữ nguyên nguyên nhân để quan sát.

## 8. Cung cấp API streaming khi cần

`ChatModel` hỗ trợ API streaming trong các adapter phù hợp. Thay vì chờ toàn bộ `ChatResponse`, ứng dụng có thể nhận các phần kết quả qua `Flux<ChatResponse>`. Wrapper có thể cung cấp một phương thức streaming riêng:

```java
public Flux<String> stream(String userInput) {
    if (userInput == null || userInput.isBlank()) {
        return Flux.error(
            new IllegalArgumentException("userInput must not be blank"));
    }

    Prompt prompt = buildPrompt(userInput);

    return chatModel.stream(prompt)
        .map(this::extractChunk)
        .filter(chunk -> !chunk.isEmpty());
}
```

Trong đó, `buildPrompt(...)` dùng chung logic tạo prompt với phương thức đồng bộ, còn `extractChunk(...)` đọc nội dung từ response chunk theo API của phiên bản Spring AI. Cần kiểm tra cách adapter biểu diễn chunk, metadata và lỗi stream; không phải provider nào cũng hỗ trợ mọi chế độ streaming.

Streaming không làm tăng context window hoặc giới hạn output. Nếu client hủy kết nối, cần để luồng được cancel và giải phóng tài nguyên. Nếu lưu kết quả, chỉ đánh dấu hoàn tất khi stream kết thúc bình thường; lỗi giữa chừng không nên bị coi là câu trả lời đầy đủ.

Không nên thêm streaming chỉ vì API có hỗ trợ. Nếu use case chỉ cần một giá trị hoàn chỉnh để xử lý tiếp, phương thức đồng bộ thường đơn giản hơn.

## 9. Tích hợp lớp dịch vụ với use case và controller

Một kiến trúc có thể như sau:

```mermaid
flowchart TD
    HTTP[REST Controller] --> UC[Use case]
    UC --> PORT[ChatGenerationPort]
    PORT -. implemented by .-> ADAPTER[Spring AI Chat service]
    ADAPTER --> CM[ChatModel]
    CM --> PROVIDER[Provider]
    PROVIDER --> ADAPTER
    ADAPTER --> UC
    UC --> HTTP
```

Nếu dự án nhỏ, use case có thể inject trực tiếp `ChatGenerationService`. Với ứng dụng cần thay adapter, có thể định nghĩa interface ở tầng application:

```java
public interface ChatGenerationPort {
    GeneratedAnswer generate(ChatGenerationRequest request);
}
```

Sau đó, lớp triển khai dùng Spring AI:

```java
@Component
public class SpringAiChatGenerationAdapter implements ChatGenerationPort {
    private final ChatModel chatModel;

    public SpringAiChatGenerationAdapter(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    @Override
    public GeneratedAnswer generate(ChatGenerationRequest request) {
        // Xây Prompt, gọi ChatModel, kiểm tra ChatResponse,
        // rồi ánh xạ sang kiểu dữ liệu của ứng dụng.
        throw new UnsupportedOperationException("Illustrative outline");
    }
}
```

Phần thân phương thức là vị trí minh họa cho logic adapter đã trình bày ở các phần trước; trong mã thực tế cần triển khai đầy đủ thay vì giữ `UnsupportedOperationException`. Cách tổ chức port/adapter hữu ích khi use case cần độc lập với framework, nhưng không bắt buộc cho mọi ứng dụng nhỏ.

Controller chỉ nên xử lý HTTP:

```java
@RestController
@RequestMapping("/api/assistant")
public class AssistantController {
    private final AskAssistantUseCase useCase;

    public AssistantController(AskAssistantUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    public AnswerResponse ask(@RequestBody AskRequest request) {
        return useCase.execute(request);
    }
}
```

Controller không cần biết provider, model ID hoặc cấu trúc `Prompt`. Use case xác thực người dùng và dữ liệu trước khi gọi port/service.

## 10. Bảo mật và giới hạn trách nhiệm

Một lớp wrapper tập trung lời gọi AI nên cũng là nơi cần áp dụng một số kiểm soát kỹ thuật chung:

- Kiểm tra kích thước input trước khi tạo request.
- Không ghi secret, Authorization header hoặc dữ liệu nhạy cảm vào log.
- Không nhận base URL hoặc model ID tùy ý từ người dùng công khai.
- Chỉ đưa dữ liệu mà caller được phép sử dụng vào prompt.
- Giới hạn output token và thời gian xử lý theo tác vụ.
- Xác thực output trước khi trả cho use case hoặc thực thi tool.
- Không tự động gửi lại dữ liệu sang provider dự phòng chưa được phê duyệt.

Wrapper không thay thế xác thực và phân quyền ở tầng ứng dụng. Ví dụ, nó có thể kiểm tra `userInput` không rỗng, nhưng không thể tự kết luận người dùng có quyền đọc tài liệu được chèn vào input. Use case phải thực hiện kiểm tra đó trước khi gọi dịch vụ.

## 11. Kiểm thử lớp dịch vụ bao bọc `ChatModel`

### Unit test bằng mock hoặc fake

Có thể mock `ChatModel` để xác nhận service tạo prompt và xử lý response đúng. Các trường hợp nên kiểm tra:

- Input null hoặc rỗng bị từ chối trước khi gọi model.
- Prompt chứa đúng system message và user message.
- `ChatOptions` được áp dụng theo cấu hình.
- Response hợp lệ được ánh xạ thành nội dung mong đợi.
- Response hoặc output rỗng được xử lý rõ ràng.
- Exception từ model được chuyển thành lỗi ứng dụng phù hợp.
- Metadata vắng mặt không làm hỏng request thành công.

Ví dụ minh họa với Mockito:

```java
@Test
void generateReturnsModelText() {
    ChatModel chatModel = mock(ChatModel.class);
    ChatServiceProperties properties = new ChatServiceProperties(
        "Trả lời ngắn gọn.", 0.2, 300);

    ChatResponse response = mock(ChatResponse.class);
    Generation generation = mock(Generation.class);
    AssistantMessage output = new AssistantMessage("Xin chào!");

    when(response.getResult()).thenReturn(generation);
    when(generation.getOutput()).thenReturn(output);
    when(chatModel.call(any(Prompt.class))).thenReturn(response);

    DefaultChatGenerationService service =
        new DefaultChatGenerationService(chatModel, properties);

    assertThat(service.generate("Chào bạn")).isEqualTo("Xin chào!");
    verify(chatModel).call(any(Prompt.class));
}
```

Đây là phác thảo kiểm thử; constructor của properties và các kiểu response cần khớp với lớp thực tế trong dự án. Nếu API `ChatModel` hoặc `ChatResponse` của phiên bản đang dùng khác, điều chỉnh mock theo đúng interface đó. Nên có thêm test capture `Prompt` để kiểm tra message và options thay vì chỉ xác nhận có gọi model.

### Kiểm thử cấu hình Spring

Kiểm tra application context khởi động với provider được cấu hình, properties được bind đúng và bean `ChatModel` phù hợp được inject. Nếu có nhiều model, xác nhận qualifier hoặc điều kiện bean chọn đúng adapter.

### Integration test với provider

Integration test dùng credential riêng có quyền giới hạn và dữ liệu tổng hợp. Kiểm tra xác thực, endpoint, model, timeout, streaming hoặc metadata khi cần. Giới hạn chi phí và không phụ thuộc vào một câu trả lời cố định vì output LLM có tính không tất định.

## 12. Quan sát và vận hành

Lớp dịch vụ là điểm phù hợp để ghi nhận thông tin vận hành chung cho các lời gọi model:

- Tên tác vụ hoặc loại request.
- Provider/model được cấu hình hoặc được chọn.
- Thời gian gọi và trạng thái thành công/thất bại.
- Token đầu vào/đầu ra nếu provider trả usage.
- Finish reason hoặc trạng thái stream nếu có.
- Số lần retry và loại lỗi đã chuẩn hóa.
- Phiên bản prompt/policy nếu ứng dụng quản lý version.

Không ghi nguyên văn prompt mặc định. Nếu cần debug, dùng cơ chế logging có kiểm soát, che dữ liệu nhạy cảm và giới hạn quyền truy cập. Tránh dùng user ID, prompt text hoặc request ID làm nhãn metric có cardinality cao.

Khi đổi provider/model, wrapper có thể giữ API ứng dụng ổn định, nhưng cần chạy lại integration test và đánh giá chất lượng vì tokenization, options, context window, metadata và hành vi sinh nội dung có thể khác nhau.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Controller gọi `ChatModel` trực tiếp ở nhiều endpoint | Prompt và xử lý lỗi bị lặp | Gom lời gọi vào service/adapter |
| Tạo `ChatModel` trong mỗi request | Tốn tài nguyên và bỏ qua Spring lifecycle | Inject bean do Spring cấu hình |
| Trả `ChatResponse` xuyên suốt domain | Domain phụ thuộc Spring AI | Ánh xạ sang kiểu dữ liệu ứng dụng |
| Lưu prompt hoặc response trong field mutable | Request đồng thời có thể lẫn dữ liệu | Dùng biến cục bộ theo từng lần gọi |
| Nuốt exception rồi trả chuỗi rỗng | Không phân biệt lỗi với output hợp lệ | Chuẩn hóa lỗi và giữ nguyên nguyên nhân |
| Retry mọi lỗi | Tăng chi phí và không giải quyết lỗi cấu hình | Chỉ retry lỗi tạm thời có giới hạn |
| Đưa quyền truy cập vào system prompt | Không bảo đảm phân quyền | Kiểm tra quyền trong use case/backend |
| Một service chứa mọi tác vụ AI | Khó bảo trì và khó kiểm thử | Tách facade theo tác vụ, dùng adapter chung khi phù hợp |

## 14. Quy trình triển khai một ChatModel service

Khi thêm lớp dịch vụ bao bọc `ChatModel`, có thể thực hiện theo trình tự:

1. Xác định use case và hợp đồng đầu vào/đầu ra.
2. Quyết định caller cần chuỗi text hay response đã chuẩn hóa có metadata.
3. Inject `ChatModel` từ Spring Boot/provider starter.
4. Gom options vận hành vào cấu hình đã kiểm tra.
5. Tạo `Prompt` với message roles và dữ liệu đã xác thực.
6. Gọi `ChatModel.call(...)` và kiểm tra `ChatResponse`.
7. Chuẩn hóa lỗi provider và quy định retry ở một tầng.
8. Thêm streaming chỉ khi use case cần nhận kết quả theo từng phần.
9. Viết unit test với mock/fake và integration test có kiểm soát.
10. Ghi nhận usage, latency, model và trạng thái mà không làm lộ dữ liệu.

## Kết luận

Lớp dịch vụ bao bọc `ChatModel` tạo một điểm tích hợp thống nhất giữa ứng dụng Spring Boot và mô hình chat. Nó nhận yêu cầu đã được kiểm tra, tạo `Prompt`, áp dụng `ChatOptions`, gọi model, kiểm tra `ChatResponse` và chuyển kết quả hoặc lỗi sang hợp đồng mà ứng dụng hiểu.

Hãy inject `ChatModel` qua constructor, giữ dữ liệu request ở phạm vi từng lần gọi, tách quy tắc nghiệp vụ khỏi chi tiết provider và kiểm thử wrapper bằng mock/fake trước khi chạy integration test. Một wrapper nhỏ, có trách nhiệm rõ ràng giúp ứng dụng dễ thay provider, kiểm soát lỗi và quan sát hành vi AI hơn.
