# Nhiều mô hình

## Xây dựng ChatClient riêng cho từng mô hình

Một ứng dụng Spring AI có thể dùng nhiều mô hình chat cho các mục đích khác nhau: model nhanh cho câu hỏi đơn giản, model có năng lực suy luận cao cho phân tích phức tạp, model đa phương thức cho ảnh hoặc một provider dự phòng khi dịch vụ chính gặp sự cố. Mỗi mô hình có thể cần system instruction, options, advisor, giới hạn và chính sách dữ liệu riêng.

`ChatClient` được gắn với một `ChatModel` khi được tạo. Vì vậy, cách tổ chức rõ ràng là tạo một bean `ChatClient` cho từng model hoặc từng cấu hình sử dụng model, đặt tên bean ổn định rồi inject bằng `@Qualifier`. Tầng ứng dụng chọn client theo use-case đã được server xác định. Việc chọn client không nên phụ thuộc vào một chuỗi model ID tùy ý do người dùng gửi lên.

```mermaid
flowchart TD
    A[Business Service] --> B[Model Routing Policy]
    B --> C{Loại tác vụ}
    C -->|Câu hỏi nhanh| D[fastChatClient]
    C -->|Phân tích sâu| E[reasoningChatClient]
    C -->|Ảnh / media| F[visionChatClient]
    D --> G[ChatModel provider A]
    E --> H[ChatModel provider B]
    F --> I[ChatModel provider C]
    G --> J[Response chuẩn hóa]
    H --> J
    I --> J
```

### 1. Một ChatClient gắn với một ChatModel

`ChatClient` là API fluent ở tầng ứng dụng; `ChatModel` là abstraction thực hiện request tới model. Khi gọi `ChatClient.builder(chatModel)` hoặc `ChatClient.create(chatModel)`, client được tạo sẽ dùng model được truyền vào.

Điều này có một hệ quả quan trọng: `.options(...)` có thể ghi đè các tùy chọn hoặc model ID trong phạm vi provider/model đã cấu hình, nhưng không tự đổi `ChatClient` sang một provider khác. Nếu muốn gọi Anthropic thay vì OpenAI, ứng dụng phải có `ChatModel` của Anthropic và một `ChatClient` được tạo từ model đó.

Một client riêng cho từng model giúp:

- Cấu hình system prompt mặc định khác nhau.
- Áp dụng advisor và tool set phù hợp từng tác vụ.
- Đặt model options, giới hạn token và timeout riêng.
- Theo dõi provider/model rõ ràng trong log và metrics.
- Chuyển đổi hoặc fallback giữa các model ở tầng routing.
- Kiểm thử từng cấu hình độc lập.

### 2. Nhiều ChatClient dùng chung một ChatModel

Không phải lúc nào cũng cần nhiều provider. Có thể tạo nhiều client từ cùng một model nhưng đặt mặc định khác nhau. Spring Boot auto-configuration cung cấp `ChatClient.Builder` prototype-scoped; mỗi injection point nhận một builder mới để tạo client độc lập.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientProfiles {

    @Bean("supportChatClient")
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Bạn là trợ lý hỗ trợ khách hàng. Trả lời ngắn gọn và lịch sự.")
            .build();
    }

    @Bean("analysisChatClient")
    ChatClient analysisChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Bạn là trợ lý phân tích kỹ thuật. Nêu giả định và lập luận rõ ràng.")
            .build();
    }
}
```

Hai bean dùng chung model mặc định nhưng có vai trò và system instruction khác nhau. Vì builder là prototype, việc gọi `.build()` cho client thứ hai không làm thay đổi cấu hình client thứ nhất.

Nếu mỗi client cần options riêng, có thể đặt `.defaultOptions(...)` trên builder tương ứng. Các options cần được hỗ trợ bởi model đang gắn với builder. Nếu model mặc định là OpenAI, không truyền `AnthropicChatOptions` vào client đó với kỳ vọng framework tự chuyển provider.

### 3. Tạo ChatClient riêng cho các ChatModel khác provider

Khi ứng dụng có nhiều loại model, hãy inject từng model cụ thể và tạo client tương ứng. Ví dụ dưới đây minh họa hai provider: OpenAI và Anthropic.

Trong Spring AI 2.1.x, nếu muốn giữ các `ChatClientBuilderCustomizer` và cấu hình observability do Spring Boot auto-configuration đăng ký, nên dùng `ChatClientBuilderConfigurer` để cấu hình builder tạo từ từng model:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.anthropic.AnthropicChatModel;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.observation.AdvisorObservationConvention;
import org.springframework.ai.chat.client.observation.ChatClientObservationConvention;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.model.chat.client.autoconfigure.ChatClientBuilderConfigurer;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class MultiModelChatClientConfiguration {

    @Bean("openAiChatClient")
    @Primary
    ChatClient openAiChatClient(
            OpenAiChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> observationRegistry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolAdvisorBuilder) {
        return buildClient(model, configurer, observationRegistry,
            clientConvention, advisorConvention, toolAdvisorBuilder);
    }

    @Bean("anthropicChatClient")
    ChatClient anthropicChatClient(
            AnthropicChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> observationRegistry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolAdvisorBuilder) {
        return buildClient(model, configurer, observationRegistry,
            clientConvention, advisorConvention, toolAdvisorBuilder);
    }

    private ChatClient buildClient(
            ChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> observationRegistry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolAdvisorBuilder) {

        ChatClient.Builder builder = ChatClient.builder(
            model,
            observationRegistry.getIfUnique(() -> ObservationRegistry.NOOP),
            clientConvention.getIfUnique(),
            advisorConvention.getIfUnique(),
            toolAdvisorBuilder.getIfAvailable()
        );

        return configurer.configure(builder).build();
    }
}
```

Ví dụ sử dụng overload `ChatClient.builder(...)` có nhận observation registry, conventions và tool advisor builder. `ChatClientBuilderConfigurer` áp dụng các customizer và cấu hình tương tự auto-configuration cho builder đó. Đây là cách phù hợp khi cần nhiều model mà vẫn muốn giữ instrumentation và customizer đã khai báo trong ứng dụng.

Các bean `OpenAiChatModel` và `AnthropicChatModel` phải được tạo từ starter và cấu hình provider tương ứng. Nếu ứng dụng tự tạo nhiều bean cùng kiểu concrete, hãy dùng `@Qualifier` ở tham số thay vì inject theo kiểu đơn thuần. Tên package và overload cần khớp với release Spring AI đang dùng.

#### Nhiều endpoint tương thích OpenAI

Một trường hợp khác là nhiều dịch vụ cùng triển khai giao thức OpenAI-compatible. Có thể dùng cùng `OpenAiChatModel` implementation nhưng cấu hình `baseUrl`, API key và model khác nhau cho từng endpoint. Ví dụ dưới đây minh họa một endpoint Groq và endpoint OpenAI:

```java
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.chat.client.ChatClient;

OpenAiChatModel groqModel = OpenAiChatModel.builder()
    .options(OpenAiChatOptions.builder()
        .baseUrl("https://api.groq.com/openai/v1")
        .apiKey(groqApiKey)
        .model("openai/gpt-oss-120b")
        .build())
    .build();

OpenAiChatModel openAiModel = OpenAiChatModel.builder()
    .options(OpenAiChatOptions.builder()
        .baseUrl("https://api.openai.com/v1")
        .apiKey(openAiApiKey)
        .model("gpt-5.4-mini")
        .build())
    .build();

ChatClient groqClient = ChatClient.builder(groqModel).build();
ChatClient openAiClient = ChatClient.builder(openAiModel).build();
```

`groqApiKey` và `openAiApiKey` phải được lấy từ secret store hoặc biến môi trường. Model ID chỉ là ví dụ; hãy thay bằng model mà endpoint đã cấp quyền. Cùng giao thức không bảo đảm mọi model hỗ trợ cùng options, tool calling, JSON Schema hoặc multimodality. Nếu cần observability và `ChatClientBuilderCustomizer`, hãy áp dụng configurer như ví dụ trước cho các builder tạo thủ công.

### 4. Vì sao cần ChatClientBuilderConfigurer?

Một cách viết ngắn hơn là:

```java
ChatClient openAiClient = ChatClient.builder(openAiChatModel).build();
ChatClient anthropicClient = ChatClient.builder(anthropicChatModel).build();
```

Cách này tạo client gắn với đúng model, nhưng builder được tạo trực tiếp từ `ChatClient.builder(model)` không tự đi qua builder đã được Spring Boot auto-configure. Vì vậy các `ChatClientBuilderCustomizer` và phần wiring observability có thể không được áp dụng.

Khi ứng dụng không cần những customizer hoặc instrumentation đó, builder trực tiếp là lựa chọn đơn giản. Với ứng dụng Spring Boot cần metrics/tracing nhất quán, dùng `ChatClientBuilderConfigurer` như ví dụ trước để áp dụng các tùy chỉnh đã đăng ký.

Không nên tự sao chép danh sách customizer hoặc cấu hình Micrometer vào từng bean. Hãy để một configurer chung áp dụng các quy tắc đó, nhờ vậy client mới được tạo theo cùng chính sách vận hành.

### 5. Xử lý nhiều bean ChatModel và ChatClient

Khi có nhiều `ChatModel` trong ApplicationContext, injection theo kiểu `ChatModel` có thể trở nên mơ hồ. Tương tự, injection theo kiểu `ChatClient` cũng mơ hồ nếu có nhiều client bean.

Quy tắc thực tế:

- Dùng `@Qualifier("openAiChatClient")` hoặc `@Qualifier("anthropicChatClient")` khi inject client cụ thể.
- Dùng `@Primary` cho client mặc định nếu ứng dụng có nhiều bean `ChatClient` và có nơi inject không dùng qualifier.
- Nếu auto-configured `ChatClient.Builder` cần một `ChatModel` mặc định nhưng có nhiều model, đánh dấu model mặc định bằng `@Primary` hoặc tự cấu hình builder phù hợp.
- Không dựa vào tên bean ngầm định khi ứng dụng có nhiều provider.

Ví dụ inject rõ ràng:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class TranslationService {

    private final ChatClient openAiChatClient;
    private final ChatClient anthropicChatClient;

    public TranslationService(
            @Qualifier("openAiChatClient") ChatClient openAiChatClient,
            @Qualifier("anthropicChatClient") ChatClient anthropicChatClient) {
        this.openAiChatClient = openAiChatClient;
        this.anthropicChatClient = anthropicChatClient;
    }
}
```

`@Primary` giúp Spring chọn một bean khi injection chỉ dựa trên type; `@Qualifier` diễn đạt chính xác bean mà use-case cần. Với service quan trọng, ưu tiên qualifier để quyết định provider được nhìn thấy ngay trong constructor.

### 6. Cấu hình provider và credentials

Mỗi `ChatModel` cần cấu hình riêng về provider, endpoint, credentials và model/deployment. Ví dụ cấu hình OpenAI và Anthropic bằng biến môi trường:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: gpt-4.1-mini
          temperature: 0.2
    anthropic:
      api-key: ${ANTHROPIC_API_KEY}
      chat:
        options:
          model: claude-sonnet-4-6
          temperature: 0.2
```

Đoạn YAML minh họa tên property thường dùng của các provider; cần đối chiếu chính xác với starter và release đang dùng. Khả năng auto-configure đồng thời nhiều provider phụ thuộc cơ chế model selection và điều kiện auto-configuration của phiên bản. Nếu chỉ một provider được auto-configure thành `ChatModel`, hãy tạo model còn lại bằng bean cấu hình rõ ràng hoặc điều chỉnh cấu hình auto-configuration theo hướng dẫn chính thức.

Không commit API key vào repository. Dùng secret manager hoặc biến môi trường của môi trường triển khai. Nếu hai provider có chính sách lưu trữ hoặc vùng xử lý dữ liệu khác nhau, routing phải xét phân loại dữ liệu trước khi chọn client.

### 7. Đặt mặc định riêng cho từng ChatClient

Mỗi client có thể có system instruction, options và advisors riêng. Ví dụ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenAiChatClientProfiles {

    @Bean("fastChatClient")
    ChatClient fastChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Trả lời ngắn gọn, ưu tiên thông tin trực tiếp.")
            .defaultOptions(OpenAiChatOptions.builder()
                .model("gpt-4.1-mini")
                .temperature(0.2)
                .build())
            .build();
    }

    @Bean("reasoningChatClient")
    ChatClient reasoningChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Phân tích cẩn thận, nêu giả định và giới hạn của kết luận.")
            .defaultOptions(OpenAiChatOptions.builder()
                .model("gpt-5.4")
                .build())
            .build();
    }
}
```

Đây là ví dụ hai profile dùng cùng OpenAI provider và cùng kiểu options. Model ID chỉ mang tính minh họa; thay bằng model được cấp quyền và hỗ trợ trong tài khoản. Nếu hai client dùng hai provider khác nhau, hãy tạo từng client từ `ChatModel` tương ứng thay vì dùng chung `OpenAiChatOptions`.

Options đặt trên `ChatClient.Builder` tạo mặc định cho client. Request có thể override một số giá trị qua `.options(...)`; `ChatClient` kết hợp delta options của request với mặc định của model/client. Khi gọi trực tiếp `ChatModel.call(Prompt)`, quy tắc options khác: options trong `Prompt` có thể thay toàn bộ mặc định của model. Vì bài này tập trung vào `ChatClient`, hãy dùng request options builder phù hợp với provider đã gắn vào client.

### 8. Định tuyến request đến đúng client

Không để controller tự quyết định bean bằng cách truyền tên bean hoặc model ID tùy ý. Tạo một chính sách routing ở tầng ứng dụng:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

public enum AiTask {
    QUICK_REPLY,
    COMPLEX_ANALYSIS,
    TRANSLATION
}

@Service
public class AiClientRouter {

    private final ChatClient fastChatClient;
    private final ChatClient reasoningChatClient;
    private final ChatClient translationChatClient;

    public AiClientRouter(
            @Qualifier("fastChatClient") ChatClient fastChatClient,
            @Qualifier("reasoningChatClient") ChatClient reasoningChatClient,
            @Qualifier("translationChatClient") ChatClient translationChatClient) {
        this.fastChatClient = fastChatClient;
        this.reasoningChatClient = reasoningChatClient;
        this.translationChatClient = translationChatClient;
    }

    public ChatClient forTask(AiTask task) {
        return switch (task) {
            case QUICK_REPLY -> fastChatClient;
            case COMPLEX_ANALYSIS -> reasoningChatClient;
            case TRANSLATION -> translationChatClient;
        };
    }
}
```

Service nghiệp vụ gọi router bằng `AiTask` do server xác định sau khi phân loại use-case. Nếu client gửi preference như “muốn câu trả lời nhanh”, ứng dụng có thể cân nhắc preference đó trong policy, nhưng phải kiểm tra allowlist, quyền và ngân sách trước khi chọn.

### 9. Dùng router trong business service

Ví dụ service chọn client theo loại công việc và trả kết quả:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ExplanationService {

    private final AiClientRouter router;

    public ExplanationService(AiClientRouter router) {
        this.router = router;
    }

    public String explain(String question, AiTask task) {
        ChatClient client = router.forTask(task);

        return client.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Trong use-case thực tế, service vẫn phải validate question, kiểm tra quyền và chỉ đưa dữ liệu cần thiết vào prompt. Router chỉ quyết định client/model phù hợp; nó không thay thế domain service hoặc authorization.

### 10. Cấu hình advisor và tool set riêng cho từng client

Mỗi client có thể dùng advisor chain khác nhau:

- Client hỗ trợ khách hàng có thể dùng session context và retrieval từ tài liệu chính sách.
- Client phân tích nội bộ có thể dùng guardrail, structured output validation và metrics.
- Client xử lý code có thể có tool set được giới hạn theo quyền của người dùng.
- Client xử lý dữ liệu nhạy cảm có thể bị giới hạn provider hoặc endpoint riêng.

Ví dụ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.context.annotation.Bean;

@Bean("policyChatClient")
ChatClient policyChatClient(
        ChatClient.Builder builder,
        QuestionAnswerAdvisor policyAdvisor,
        TimingAdvisor timingAdvisor) {
    return builder
        .defaultAdvisors(policyAdvisor, timingAdvisor)
        .defaultSystem("Trả lời câu hỏi chính sách dựa trên nguồn được truy xuất.")
        .build();
}
```

Chỉ đăng ký advisor phù hợp với client. Nếu một client không cần retrieval, không nên thêm vector search chỉ vì ứng dụng đã có `VectorStore`. Tool set cũng cần được kiểm tra quyền ở server; việc một client có tool không đồng nghĩa mọi người dùng đều được phép thực thi tool đó.

### 11. Fallback giữa các ChatClient

Nhiều client cho phép ứng dụng chuyển sang model dự phòng khi provider chính không khả dụng. Fallback nên được thực hiện ở tầng routing hoặc gateway/service, nơi có đủ thông tin về loại tác vụ, dữ liệu và chính sách retry.

Một chính sách fallback cần xác định:

1. Những lỗi nào có thể chuyển provider: timeout hoặc rate limit tạm thời chẳng hạn.
2. Những lỗi nào không nên fallback: input sai, credential sai, model ID không tồn tại hoặc người dùng không có quyền.
3. Client dự phòng có hỗ trợ cùng modality, tool, schema và context window không.
4. Provider dự phòng có được phép xử lý cùng phân loại dữ liệu và vùng lưu trữ không.
5. Số lần thử tối đa, backoff, timeout và giới hạn chi phí.
6. Cách tránh lặp tác động nghiệp vụ khi lần gọi đầu timeout nhưng provider có thể đã xử lý request.

Không retry vô hạn trong một advisor hoặc router. Với tác vụ có side effect, model call chỉ nên đề xuất hành động; service/tool phải kiểm tra idempotency và trạng thái trước khi thực thi.

### 12. A/B testing và so sánh model

Có thể định tuyến một tỷ lệ request tới các client khác nhau để đánh giá chất lượng, latency và chi phí. Hãy giữ các điều kiện so sánh nhất quán:

- Dùng cùng tập prompt hoặc tập đánh giá có phiên bản.
- Cố định system instruction và cấu trúc input khi mục tiêu là so sánh model.
- Ghi nhận model/provider, options, thời gian, usage và phiên bản prompt.
- Không gửi dữ liệu người dùng vào nhóm thử nghiệm nếu chưa được chính sách cho phép.
- Không để kết quả thử nghiệm tự động ảnh hưởng quyết định quan trọng nếu chưa có tiêu chí chấp nhận.

Kết quả LLM không hoàn toàn tất định. Đánh giá nên dựa trên nhiều mẫu và tiêu chí chất lượng có thể đo, thay vì một cặp câu trả lời. Nếu hai client dùng advisor hoặc system prompt khác nhau, cần ghi nhận khác biệt đó để tránh kết luận sai rằng mọi khác biệt đều do model.

### 13. Quan sát và chi phí theo từng client

Khi có nhiều client, metrics cần phân biệt provider/model. Nên ghi nhận:

| Trường | Mục đích |
| --- | --- |
| Client bean hoặc task name | Xác định use-case đã chọn client nào |
| Provider và model ID | Xác định model thực sự xử lý request |
| Prompt version / advisor chain | Giải thích cấu hình tác động đến kết quả |
| Latency và lỗi | So sánh độ trễ, timeout, rate limit và tính sẵn sàng |
| Token usage | Ước lượng chi phí khi provider trả usage |
| Fallback count | Theo dõi số lần chuyển client |
| Output validation | Theo dõi kết quả đạt schema hoặc cần review |

Không ghi API key, prompt nhạy cảm hoặc response đầy đủ chỉ để phân biệt model. Dùng correlation ID, model name và metric đã lọc. Nếu provider không trả usage, đánh dấu thiếu dữ liệu thay vì gán bằng 0.

### 14. Kiểm thử cấu hình nhiều ChatClient

Tách kiểm thử routing, cấu hình Spring và provider call:

| Loại test | Nội dung cần xác minh |
| --- | --- |
| Unit test router | Mỗi `AiTask` chọn đúng client bean |
| Service unit test | Service validate input/quyền trước khi gọi client được chọn |
| Spring context test | Tất cả bean có tên duy nhất; qualifier và primary giải quyết injection đúng |
| Builder/configurer test | Client tạo từ model cụ thể vẫn nhận customizer và observability theo cấu hình |
| Provider integration test | Mỗi client gọi đúng provider/model và nhận response phù hợp |
| Fallback test | Chỉ lỗi được phép mới kích hoạt client dự phòng; giới hạn retry được giữ |
| Security test | Dữ liệu nhạy cảm không bị định tuyến sang provider không được phép |

Ví dụ unit test router có thể mock các client và xác minh instance được trả về:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import static org.junit.jupiter.api.Assertions.assertSame;

@ExtendWith(MockitoExtension.class)
class AiClientRouterTests {

    @Mock ChatClient fastChatClient;
    @Mock ChatClient reasoningChatClient;
    @Mock ChatClient translationChatClient;

    @Test
    void selectsReasoningClientForComplexAnalysis() {
        AiClientRouter router = new AiClientRouter(
            fastChatClient, reasoningChatClient, translationChatClient);

        assertSame(reasoningChatClient, router.forTask(AiTask.COMPLEX_ANALYSIS));
    }
}
```

Integration test với provider thật cần giới hạn số request, timeout và ngân sách. Không nên kiểm tra toàn bộ văn bản phản hồi theo chuỗi cố định vì model có thể sinh nội dung khác nhau; hãy kiểm tra client/model được chọn, cấu trúc response và điều kiện nghiệp vụ.

### 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `NoUniqueBeanDefinitionException` cho `ChatModel` | Có nhiều model bean nhưng không có primary hoặc qualifier | Chỉ định `@Primary`, `@Qualifier` hoặc builder riêng |
| `NoUniqueBeanDefinitionException` cho `ChatClient` | Có nhiều client và injection chỉ theo type | Inject bằng tên qualifier; chọn primary nếu có mặc định hợp lý |
| Client dùng sai provider | Tạo client từ model mặc định thay vì model đích | Tạo bean từ `ChatModel` đúng provider |
| Mất metrics/customizer | Dùng `ChatClient.builder(model)` trực tiếp mà không qua configurer | Dùng `ChatClientBuilderConfigurer` khi cần auto-config behavior |
| Model ID bị từ chối | Sai ID, deployment hoặc model không được cấp quyền | Kiểm tra cấu hình provider và allowlist |
| Fallback sang model không hỗ trợ ảnh/tool/schema | Chỉ kiểm tra provider còn hoạt động | Kiểm tra capability của model dự phòng trước khi retry |
| Chi phí tăng bất ngờ | Routing hoặc retry không giới hạn | Đặt policy, timeout, concurrency và ngân sách |
| Dữ liệu đi sai provider | Routing chỉ dựa vào độ trễ/giá | Kiểm tra phân loại dữ liệu và vùng xử lý trước khi chọn client |

### 16. Checklist trước khi tạo nhiều ChatClient

- [ ] Mỗi `ChatClient` được gắn với đúng `ChatModel`.
- [ ] Bean có tên rõ ràng và inject bằng `@Qualifier`.
- [ ] Đã xử lý injection ambiguity bằng qualifier/primary.
- [ ] Nếu cần giữ observability và customizers, đã dùng `ChatClientBuilderConfigurer`.
- [ ] System prompt, options, advisor và tool set phù hợp từng client.
- [ ] Provider credentials được lấy từ secret store hoặc environment.
- [ ] Routing do server kiểm soát bằng task/policy, không nhận model ID tùy ý.
- [ ] Fallback chỉ chạy với lỗi phù hợp và model dự phòng tương thích.
- [ ] Chính sách dữ liệu cho phép provider được chọn xử lý request.
- [ ] Metrics ghi nhận đúng client, provider, model và fallback.
- [ ] Đã có unit test routing và context/integration test cho từng client.

### Tài liệu tham khảo

- [Spring AI 2.1.0 — Working with Multiple Chat Models](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/chatclient/multiple-models.html) (trang snapshot có chỉ dẫn phiên bản stable 2.1.0)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

### Tóm tắt

Tạo `ChatClient` riêng cho từng `ChatModel` để cố định provider, model và cấu hình của mỗi use-case. Nhiều client có thể dùng chung một model nhưng có system prompt/advisor khác nhau; khi dùng nhiều provider, tạo từng client từ model tương ứng và inject bằng `@Qualifier`. Trong Spring Boot, dùng `ChatClientBuilderConfigurer` khi cần giữ customizer và observability cho các client tạo thủ công. Routing, fallback và A/B testing nên nằm ở tầng ứng dụng, có allowlist, kiểm tra capability, chính sách dữ liệu, giới hạn chi phí và kiểm thử riêng.
