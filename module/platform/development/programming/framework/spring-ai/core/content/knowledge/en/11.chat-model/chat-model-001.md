# ChatModel

## Hợp đồng ChatModel và khi nào nên gọi trực tiếp

`ChatModel` là abstraction cốt lõi của Spring AI dành cho một lần tương tác với mô hình hội thoại. Ứng dụng cung cấp một `Prompt`, model trả về `ChatResponse`; với model hỗ trợ streaming, ứng dụng có thể nhận phản hồi theo từng phần. Hợp đồng này tách logic ứng dụng khỏi API riêng của Anthropic, Google, OpenAI hoặc nhà cung cấp khác.

`ChatClient` được xây dựng ở mức sử dụng cao hơn, cung cấp API fluent để ghép chỉ dẫn, câu hỏi, template, chuyển đổi đầu ra và streaming. Vì vậy, phần lớn luồng nghiệp vụ thông thường có thể dùng `ChatClient`. Gọi trực tiếp `ChatModel` phù hợp khi ứng dụng cần kiểm soát đối tượng `Prompt`, đọc đầy đủ cấu trúc `ChatResponse`, tự điều phối nhiều bước hoặc xây dựng một lớp tích hợp cấp thấp.

```mermaid
flowchart TD
    A[Application service] --> B{Mức kiểm soát cần thiết?}
    B -->|Fluent API, template, entity, tool workflow| C[ChatClient]
    B -->|Prompt và response trực tiếp| D[ChatModel]
    C --> E[Prompt]
    D --> E
    E --> F[Provider ChatModel implementation]
    F --> G[Provider API]
    G --> H[ChatResponse]
    H --> I[Generation / AssistantMessage / Metadata]
    I --> J[Ứng dụng kiểm tra và xử lý]
```

### 1. Hợp đồng của ChatModel

Ở mức khái niệm, `ChatModel` nhận đầu vào hội thoại đã được chuẩn hóa và trả về phản hồi theo kiểu chung của Spring AI. Hai thao tác quan trọng là:

| Thao tác | Đầu vào | Đầu ra | Ý nghĩa |
| --- | --- | --- | --- |
| `call(Prompt)` | Một prompt hoàn chỉnh | `ChatResponse` | Gửi request và chờ phản hồi hoàn tất |
| `stream(Prompt)` | Một prompt hoàn chỉnh | `Flux<ChatResponse>` | Nhận các phần phản hồi trong khi model đang sinh nội dung, nếu provider/model hỗ trợ |

`ChatModel` là hợp đồng ở tầng model, không phải controller HTTP và cũng không phải client dành riêng cho một nhà cung cấp. Triển khai cụ thể chịu trách nhiệm ánh xạ `Prompt` sang request của provider, gọi dịch vụ bên ngoài, rồi chuyển response về các kiểu Spring AI.

Ứng dụng nên phụ thuộc vào interface `ChatModel` qua constructor injection:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.stereotype.Service;

@Service
public class ModelGateway {

    private final ChatModel chatModel;

    public ModelGateway(ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
```

Bean `ChatModel` thường được tạo bởi auto-configuration của provider starter khi dependency và cấu hình phù hợp đã có. Nếu tự khai báo nhiều model, cần đặt tên bean và dùng `@Qualifier` để chọn đúng provider. Không nên dựa vào việc Spring tự chọn một bean bất kỳ khi có nhiều triển khai cùng kiểu.

### 2. Prompt là hợp đồng đầu vào

`Prompt` biểu diễn nội dung hội thoại và các tùy chọn dành cho lần gọi model. Nội dung thường được tổ chức thành các `Message` có vai trò khác nhau:

| Kiểu message | Mục đích |
| --- | --- |
| `SystemMessage` | Chỉ dẫn do ứng dụng đặt: vai trò, mục tiêu, quy tắc và giới hạn |
| `UserMessage` | Câu hỏi hoặc dữ liệu do người dùng cung cấp |
| `AssistantMessage` | Nội dung assistant đã sinh; có thể bao gồm yêu cầu gọi công cụ |
| `ToolResponseMessage` | Kết quả công cụ được đưa trở lại hội thoại |

Ví dụ tạo prompt trực tiếp:

```java
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

Prompt prompt = new Prompt(List.of(
    new SystemMessage("Bạn là trợ lý kỹ thuật. Trả lời bằng tiếng Việt."),
    new UserMessage("Giải thích dependency injection trong Spring.")
));
```

Danh sách message giữ nguyên cấu trúc vai trò khi chuyển đến provider. Điều này hữu ích khi cần tự quản lý lịch sử hội thoại hoặc kết hợp kết quả retrieval. Tuy nhiên, lịch sử phải được lọc theo đúng người dùng và phiên làm việc; không gửi toàn bộ hội thoại mặc định nếu có thể chứa dữ liệu nhạy cảm hoặc thông tin không liên quan.

### 3. ChatOptions điều khiển lần sinh nội dung

Prompt có thể mang các tùy chọn chung hoặc tùy chọn riêng của provider. Những tham số thường gặp gồm:

- Model ID hoặc deployment được chọn.
- `temperature`, `top-p` hoặc `top-k` nếu model hỗ trợ.
- Giới hạn token đầu ra.
- Tùy chọn response format hoặc JSON mode.
- Tham số riêng như thinking, safety settings hoặc service tier.

Ví dụ tạo prompt kèm tùy chọn chung:

```java
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;

ChatOptions options = ChatOptions.builder()
    .temperature(0.2)
    .maxTokens(800)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Tóm tắt vai trò của ChatModel.")),
    options
);
```

Tên method và tập tùy chọn cụ thể cần đối chiếu với release Spring AI đang dùng. Không phải provider hoặc model nào cũng hỗ trợ mọi tham số; một số provider bỏ qua, giới hạn hoặc diễn giải khác nhau cùng một tùy chọn. Nếu cần một tính năng riêng, dùng options class của provider và kiểm tra tài liệu đúng model.

Không nên giả định options trong prompt luôn được merge với mọi mặc định theo cùng cách ở tất cả API. Khi gọi trực tiếp `ChatModel`, hãy cung cấp những giá trị cần thiết một cách tường minh và kiểm tra cấu hình mặc định của bean/model. Với các request khác nhau, tạo prompt/options riêng thay vì sửa một object dùng chung có thể bị chia sẻ giữa nhiều luồng.

### 4. Gọi trực tiếp ChatModel bằng call(Prompt)

Phương thức `call(Prompt)` phù hợp cho một request đồng bộ khi ứng dụng muốn giữ quyền kiểm soát đầu vào và nhận nguyên cấu trúc response. Ví dụ:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class DirectChatService {

    private final ChatModel chatModel;

    public DirectChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String explain(String question) {
        Prompt prompt = new Prompt(List.of(
            new SystemMessage("Bạn là trợ lý kỹ thuật, trả lời ngắn gọn bằng tiếng Việt."),
            new UserMessage(question)
        ));

        ChatResponse response = chatModel.call(prompt);

        if (response == null || response.getResults().isEmpty()) {
            throw new IllegalStateException("Model không trả về generation nào.");
        }

        return response.getResults().get(0).getOutput().getText();
    }
}
```

Ví dụ lấy generation đầu tiên vì tác vụ chỉ cần một câu trả lời. Với ứng dụng cần hỗ trợ nhiều generation, hãy duyệt `getResults()` thay vì mặc định chỉ có một kết quả. Cũng nên kiểm tra output text có rỗng hay không và xử lý trường hợp provider trả về tool call hoặc nội dung không phải văn bản theo đúng nghiệp vụ.

Lời gọi đồng bộ thường giữ thread chờ provider phản hồi. Đặt timeout ở cấu hình client/provider và giới hạn đồng thời để tránh làm cạn thread khi dịch vụ chậm. Nếu API cần trả kết quả từng phần hoặc có tải I/O lớn, cân nhắc streaming và mô hình xử lý reactive.

### 5. Đọc cấu trúc ChatResponse

`ChatResponse` là đối tượng phản hồi tổng thể. Thay vì chỉ lấy chuỗi văn bản, có thể đọc các generation và metadata:

| Thành phần | Nội dung |
| --- | --- |
| `getResults()` | Danh sách các `Generation` được trả về |
| `Generation.getOutput()` | `AssistantMessage` chứa đầu ra assistant |
| `AssistantMessage.getText()` | Phần văn bản nếu generation có nội dung text |
| Assistant message metadata | Thông tin bổ sung như tool calls hoặc dữ liệu liên quan tùy provider |
| `ChatResponse.getMetadata()` | Metadata ở cấp response, có thể gồm model, usage hoặc thông tin kết thúc tùy tích hợp |

Trong một lần gọi, model có thể trả về văn bản, nhiều phương án, yêu cầu gọi công cụ hoặc kết quả có cấu trúc. Vì vậy, không nên coi mọi `ChatResponse` là một chuỗi văn bản thuần.

Metadata usage có thể cho biết token đầu vào, token đầu ra hoặc tổng mức sử dụng. Các trường có mặt phụ thuộc provider và response; một số nhà cung cấp không trả đầy đủ usage trong mọi chế độ, đặc biệt khi streaming hoặc khi request bị hủy. Hãy kiểm tra giá trị có sẵn trước khi dùng cho báo cáo chi phí.

Ví dụ duyệt generation:

```java
for (Generation generation : response.getResults()) {
    AssistantMessage output = generation.getOutput();
    String text = output.getText();

    // Kiểm tra text, metadata và tool calls theo loại tác vụ.
}
```

Nếu chỉ hiển thị văn bản, có thể lấy nội dung từ generation đầu tiên sau khi kiểm tra danh sách. Nếu ứng dụng điều phối tool calling, phải kiểm tra danh sách tool call, xác thực tên và tham số, thực thi công cụ với quyền giới hạn rồi mới gửi kết quả công cụ trở lại model. Không thực thi thao tác dựa trên chuỗi do model sinh ra mà bỏ qua kiểm tra server.

### 6. Gọi trực tiếp khi cần kiểm soát cấp model

Một số trường hợp hợp lý để gọi `ChatModel` trực tiếp:

1. **Tự xây dựng adapter hoặc gateway:** một lớp nội bộ nhận `Prompt` chuẩn, áp dụng chính sách chung rồi gọi model.
2. **Cần giữ nguyên response:** đọc nhiều generation, finish reason, usage hoặc metadata của provider.
3. **Tự điều phối hội thoại:** quản lý lịch sử, retrieval, tool result và nhiều vòng gọi model theo state machine của ứng dụng.
4. **Tích hợp pipeline riêng:** nối model với các bước tiền xử lý/hậu xử lý hoặc luồng reactive hiện có.
5. **Kiểm thử abstraction:** thay `ChatModel` bằng fake/mock để kiểm tra service mà không gọi provider thật.
6. **Cần API thấp hơn `ChatClient`:** muốn tự tạo `Prompt` và quyết định cách xử lý `ChatResponse`.

Ví dụ một adapter có thể ghi nhận metadata mà vẫn không phụ thuộc vào provider cụ thể:

```java
public record ModelResult(
    String text,
    String model,
    Integer promptTokens,
    Integer completionTokens
) {}

public ModelResult generate(Prompt prompt) {
    ChatResponse response = chatModel.call(prompt);
    if (response == null || response.getResults().isEmpty()) {
        throw new IllegalStateException("Phản hồi model rỗng.");
    }

    String text = response.getResults().get(0).getOutput().getText();
    ChatResponseMetadata metadata = response.getMetadata();
    Usage usage = metadata.getUsage();

    return new ModelResult(
        text,
        metadata.getModel(),
        usage == null ? null : usage.getPromptTokens(),
        usage == null ? null : usage.getCompletionTokens()
    );
}
```

Đây là ví dụ minh họa việc chuẩn hóa kết quả cho ứng dụng. Kiểu metadata và các accessor usage có thể thay đổi theo phiên bản; cần đối chiếu API của release đang dùng và xử lý trường hợp provider không trả usage. Nếu muốn giữ tính độc lập tối đa, adapter nên biểu diễn metadata thiếu bằng giá trị nullable hoặc kiểu optional thay vì tự gán số token bằng 0.

### 7. Khi nào nên dùng ChatClient

Với endpoint chat thông thường, `ChatClient` thường làm mã ứng dụng dễ đọc và ngắn hơn. API fluent hỗ trợ đặt system/user message, template, options, chuyển đổi entity, tool workflow và streaming mà không phải tự quản lý mọi chi tiết.

| Nhu cầu | API nên cân nhắc | Lý do |
| --- | --- | --- |
| Nhận câu hỏi và trả lời văn bản | `ChatClient` | Luồng đơn giản, dễ đọc |
| Dùng prompt template và tham số | `ChatClient` | Có API fluent để dựng message và bind biến |
| Chuyển đầu ra thành DTO | `ChatClient` | Hỗ trợ `.entity(...)` và converter |
| Dùng tool calling theo cơ chế Spring AI | `ChatClient` | Có cơ chế đăng ký và điều phối tool ở mức client |
| Tự xây dựng nhiều vòng gọi hoặc xử lý response | `ChatModel` | Kiểm soát trực tiếp prompt và response |
| Cần nhiều generation hoặc metadata cấp thấp | `ChatModel` | Nhận toàn bộ `ChatResponse` |
| Tích hợp vào pipeline Reactor riêng | `ChatModel.stream(...)` | Nhận trực tiếp luồng response từ model |

Không cần chuyển toàn bộ ứng dụng sang `ChatModel` chỉ để đọc một chuỗi câu trả lời. Nếu `ChatClient` đã đáp ứng yêu cầu, dùng API cấp cao và chỉ đi xuống `ChatModel` ở nơi thực sự cần kiểm soát cấp model. Ngược lại, một lớp adapter hoặc orchestration service có thể dùng trực tiếp `ChatModel`, sau đó cung cấp API nghiệp vụ đơn giản cho controller.

### 8. Streaming trực tiếp qua ChatModel

Với model hỗ trợ streaming, `stream(Prompt)` trả về `Flux<ChatResponse>`. Mỗi phần phát ra có thể chứa một đoạn nội dung được sinh trong quá trình model phản hồi. Ví dụ:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.ChatModel;

public Flux<ChatResponse> stream(Prompt prompt) {
    return chatModel.stream(prompt);
}
```

Ứng dụng có thể chuyển các response thành sự kiện cho client hoặc kết hợp chúng với pipeline reactive. Tuy nhiên, không nên giả định mỗi phần tương ứng với một từ, một câu hoặc một token. Một phần có thể chứa metadata, nội dung rỗng hoặc cấu trúc khác nhau tùy provider. Cần xử lý lỗi giữa stream, client hủy kết nối và trường hợp stream kết thúc mà chưa có nội dung.

Nếu chỉ cần các đoạn text, có thể ánh xạ response sang text sau khi kiểm tra generation và output. Việc này phải giữ lại metadata cần thiết nếu ứng dụng cần usage, finish reason hoặc tool call. Khi stream có tool call, không nối phần text một cách mù quáng rồi xem đó là câu trả lời cuối cùng.

Streaming cũng có đặc điểm backpressure của Reactor. Nếu downstream xử lý chậm, hãy xác định chiến lược buffering hoặc hủy stream phù hợp. Giữ kết nối mở quá lâu có thể chiếm tài nguyên; đặt timeout, giới hạn số request đồng thời và theo dõi thời gian đến phần dữ liệu đầu tiên.

### 9. Giới hạn và tính không tất định của hợp đồng

`ChatModel` chuẩn hóa cách gọi và kiểu dữ liệu, nhưng không làm cho mọi provider có hành vi giống hệt nhau. Các khác biệt còn lại gồm:

- Model ID, endpoint, authentication và quota.
- Tập options được hỗ trợ và cách diễn giải.
- Tool calling, structured output và đa phương thức.
- Metadata, usage và finish reason mà provider trả về.
- Hành vi streaming, retry và timeout.
- Giới hạn context window, token và tốc độ request.

Đầu ra cũng không hoàn toàn tất định. Cùng một prompt có thể tạo nội dung khác nhau do model, tham số sampling, phiên bản model, ngữ cảnh và trạng thái provider. Vì vậy, kiểm thử nên xác minh hợp đồng và quy tắc nghiệp vụ thay vì so sánh toàn bộ văn bản theo từng ký tự.

Khi đổi provider, hãy kiểm thử lại các khả năng ứng dụng thực sự dùng. Một lần gọi `ChatModel.call(prompt)` thành công chỉ chứng minh request cụ thể được xử lý; nó không chứng minh provider mới hỗ trợ toàn bộ options, tool hoặc media mà ứng dụng cần.

### 10. Xử lý lỗi ở tầng ChatModel

Lỗi có thể xuất hiện trước, trong hoặc sau khi gọi provider:

| Thời điểm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Trước khi gọi | Prompt thiếu message, options không hợp lệ hoặc dữ liệu quá lớn | Validate prompt và giới hạn input trước khi gửi |
| Tạo request | Model không hỗ trợ option, media hoặc tool schema | Kiểm tra khả năng model/provider và cấu hình options |
| Giao tiếp | Timeout, DNS, TLS, rate limit hoặc lỗi xác thực | Phân loại lỗi provider; retry có giới hạn với lỗi tạm thời |
| Nhận response | Không có generation, output rỗng hoặc finish reason bất thường | Kiểm tra response và trả lỗi nghiệp vụ có thể giải thích |
| Hậu xử lý | JSON không parse được hoặc dữ liệu không đạt schema | Validate và xử lý parse error; không dùng dữ liệu chưa hợp lệ |

Không retry vô hạn. Lỗi xác thực, request sai hoặc model không tồn tại thường không được khắc phục bằng retry. Với lỗi tạm thời, dùng backoff và giới hạn số lần; cân nhắc chi phí vì mỗi lần gọi model có thể phát sinh tính phí. Log nên chứa correlation ID, model/provider, thời gian và nhóm lỗi; tránh ghi API key, prompt nhạy cảm hoặc toàn bộ response nếu không cần.

### 11. Kiểm thử service phụ thuộc ChatModel

Vì `ChatModel` là interface, có thể thay thế bằng mock trong unit test. Điều này giúp kiểm tra logic ứng dụng độc lập với mạng và provider:

```java
@ExtendWith(MockitoExtension.class)
class DirectChatServiceTests {

    @Mock
    ChatModel chatModel;

    @InjectMocks
    DirectChatService service;

    @Test
    void sendsPromptAndReturnsFirstGeneration() {
        AssistantMessage output = new AssistantMessage("Câu trả lời thử nghiệm");
        Generation generation = new Generation(output);
        ChatResponse response = new ChatResponse(List.of(generation));

        when(chatModel.call(any(Prompt.class))).thenReturn(response);

        String answer = service.explain("Giải thích ChatModel");

        assertEquals("Câu trả lời thử nghiệm", answer);
        verify(chatModel).call(any(Prompt.class));
    }
}
```

Đoạn test giả định service ở ví dụ trước và các kiểu Spring AI tương ứng của phiên bản dự án. Khi triển khai test thực tế, có thể capture `Prompt` bằng `ArgumentCaptor` để xác minh system/user message, đồng thời bổ sung trường hợp response rỗng và output không hợp lệ.

Các tầng kiểm thử nên tách biệt:

1. **Unit test:** mock `ChatModel`, kiểm tra prompt, xử lý response và phân loại lỗi.
2. **Context test:** xác minh provider starter tạo đúng bean và cấu hình được bind.
3. **Integration test:** gọi model thật với prompt nhỏ trong môi trường riêng, có giới hạn chi phí và timeout.
4. **Streaming test:** kiểm tra thứ tự phần dữ liệu, xử lý lỗi, hủy subscription và kết thúc stream.

Với kết quả model không tất định, ưu tiên assertion về cấu trúc, trường bắt buộc, metadata và điều kiện nghiệp vụ. Có thể dùng response cố định cho unit test; integration test nên dùng tiêu chí chấp nhận thay vì so sánh nguyên văn.

### 12. Checklist chọn gọi trực tiếp

- [ ] Cần thao tác trực tiếp với `Prompt` hoặc danh sách message.
- [ ] Cần đọc nhiều `Generation` hoặc metadata của `ChatResponse`.
- [ ] Có logic orchestration riêng hoặc vòng tool call do ứng dụng điều khiển.
- [ ] Cần nối `Flux<ChatResponse>` vào pipeline reactive.
- [ ] Cần xây dựng adapter dùng chung cho nhiều provider.
- [ ] Đã xác định cách kiểm tra response rỗng, tool call và lỗi provider.
- [ ] Đã kiểm thử bằng mock/fake và có integration test phù hợp.

Nếu không có nhu cầu nào trong số này, `ChatClient` thường là điểm bắt đầu phù hợp hơn cho logic nghiệp vụ thông thường.

### Tóm tắt

`ChatModel` định nghĩa hợp đồng thấp cấp: nhận `Prompt`, trả `ChatResponse` qua `call(...)` hoặc luồng `Flux<ChatResponse>` qua `stream(...)`. Hợp đồng chung giúp ứng dụng ít phụ thuộc API riêng của provider, đồng thời cho phép kiểm soát message, options, generation và metadata. Gọi trực tiếp khi cần orchestration, response đầy đủ, streaming reactive hoặc adapter cấp model; dùng `ChatClient` cho luồng nghiệp vụ thông thường cần template, chuyển đổi entity và tool workflow. Dù chọn API nào, ứng dụng vẫn phải kiểm tra response, phân loại lỗi, quản lý quyền và kiểm thử những khác biệt giữa provider.
