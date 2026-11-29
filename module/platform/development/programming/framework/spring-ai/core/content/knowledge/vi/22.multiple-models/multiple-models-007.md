# Chuẩn hóa đầu ra và kiểm thử khác biệt giữa nhà cung cấp

Một ứng dụng Spring Boot có thể dùng nhiều mô hình AI cùng lúc: model nhanh và ít tốn kém cho phân loại, model mạnh hơn cho phân tích dài, hoặc một provider dự phòng khi dịch vụ chính gặp sự cố. Spring AI cung cấp các abstraction như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse` để giảm sự phụ thuộc vào API riêng của từng nhà cung cấp. Tuy nhiên, cùng một request không có nghĩa các provider sẽ trả về kết quả giống hệt nhau.

Khác biệt có thể xuất hiện ở định dạng nội dung, cách kết thúc generation, usage metadata, hỗ trợ tool calling, structured output, streaming, multimodality và cách diễn giải tham số. Để ứng dụng hoạt động ổn định khi đổi model, cần xác định một hợp đồng đầu ra thuộc về nghiệp vụ, chuyển response của Spring AI sang hợp đồng đó, giữ lại thông tin chẩn đoán cần thiết và kiểm thử từng provider theo cùng một bộ tiêu chí.

## 1. Vì sao cần chuẩn hóa khi dùng nhiều provider?

Giả sử hệ thống có hai model: OpenAI dùng cho yêu cầu thông thường và Anthropic dùng cho tác vụ phân tích. Cả hai đều có thể được gọi qua `ChatClient`, nhưng có thể khác nhau ở:

- Nội dung văn bản: cách diễn đạt, thứ tự ý, độ dài và mức độ chi tiết.
- Finish reason: một provider trả `stop`, provider khác trả `end_turn` hoặc tên khác.
- Usage: số token, cache token và cách trả metadata có thể khác.
- Tool calling: cách biểu diễn tool call, dữ liệu tham số và vòng lặp thực thi.
- Structured output: mức hỗ trợ JSON Schema, constrained output và cách báo lỗi schema.
- Tham số: `temperature`, `topP`, giới hạn token hoặc các options riêng không có ý nghĩa giống nhau hoàn toàn.
- Modality: model có thể hỗ trợ ảnh, audio, video hoặc tài liệu khác nhau.
- Streaming: cách chia chunk, metadata và thời điểm báo finish có thể khác.

Nếu service nghiệp vụ đọc trực tiếp response native của từng provider, mỗi lần thêm hoặc thay model sẽ kéo theo nhiều nhánh `if/else`. Việc chuẩn hóa tạo một ranh giới rõ ràng: tầng tích hợp hiểu đặc điểm provider, còn tầng nghiệp vụ làm việc với một cấu trúc thống nhất.

Chuẩn hóa không có nghĩa xóa hết khác biệt. Những thông tin như raw finish reason, model ID, response ID hoặc usage native vẫn hữu ích cho chẩn đoán, tính chi phí và phân tích lỗi. Hãy giữ chúng trong lớp tích hợp hoặc telemetry, đồng thời cung cấp các trường ổn định cho nghiệp vụ.

## 2. Những abstraction chung của Spring AI

Spring AI định nghĩa API chat dùng chung và các implementation cho nhiều provider.

| Abstraction | Trách nhiệm |
|---|---|
| `ChatModel` | Gửi `Prompt` đồng bộ và nhận `ChatResponse` |
| `StreamingChatModel` | Gửi `Prompt` và nhận `Flux<ChatResponse>` |
| `ChatClient` | API fluent để dựng prompt, gọi model, nhận text, response hoặc Java entity |
| `Prompt` | Đóng gói danh sách message và options cho model |
| `ChatOptions` | Tập tham số portable như model, temperature, topP, maxTokens và stop sequences |
| `ChatResponse` | Chứa các `Generation` cùng response metadata |
| `Generation` | Một kết quả sinh, gồm assistant message và generation metadata |
| `ChatResponseMetadata` | Metadata cấp response như ID, model, usage và rate limit khi provider hỗ trợ |
| `ChatGenerationMetadata` | Metadata của generation như raw finish reason và finish reason category |

`ChatModel` giúp thay implementation mà phần lớn mã gọi model không cần đổi. `ChatResponse` cũng đưa nhiều trường kết quả về một cấu trúc chung. Dù vậy, các abstraction này không thể làm cho năng lực và hành vi của mọi model trở nên đồng nhất.

### 2.1. ChatOptions chung và options riêng của provider

`ChatOptions` định nghĩa các tham số phổ biến như `model`, `frequencyPenalty`, `maxTokens`, `presencePenalty`, `stopSequences`, `temperature`, `topK` và `topP`. Provider có thể mở rộng bằng options riêng. Ví dụ, OpenAI Chat Completion có các trường như `seed`, `logitBias` hoặc các lựa chọn riêng của API.

Khi xây dựng cấu hình dùng chung, hãy phân biệt:

- **Portable options:** tham số có mặt trong `ChatOptions` và được adapter provider hỗ trợ ở model cụ thể.
- **Provider-specific options:** tham số chỉ có trong một implementation, ví dụ `OpenAiChatOptions` hoặc `AnthropicChatOptions`.
- **Unsupported options:** tham số không được model/provider nhận hoặc có thể bị bỏ qua.

Không giả định cùng một giá trị `temperature` sẽ tạo ra cùng mức ngẫu nhiên ở mọi model. Cũng không gửi tất cả options đến mọi provider rồi mong chúng tự bỏ qua an toàn. Hãy lập profile cấu hình theo năng lực của model và chỉ truyền các trường được xác nhận hỗ trợ.

Khi gọi trực tiếp `ChatModel.call(Prompt)`, nếu `Prompt` chứa options thì đó phải là bộ options đầy đủ và sẽ thay thế options mặc định của model; dùng `null` để model áp dụng mặc định. `ChatClient` hỗ trợ cách ghi đè từng phần ở request, thuận tiện khi chỉ muốn thay một vài giá trị so với cấu hình mặc định.

## 3. Đăng ký nhiều ChatModel và ChatClient trong Spring Boot

Spring Boot thường tự cấu hình một `ChatClient.Builder` gắn với một `ChatModel`. Khi ứng dụng có nhiều `ChatModel` bean, việc inject builder mặc định có thể trở nên mơ hồ. Nên tạo từng `ChatClient` có tên rõ ràng, gắn với model tương ứng và inject bằng `@Qualifier`.

Ví dụ cấu hình hai provider đã được auto-configure bởi starter tương ứng:

```java
import org.springframework.ai.anthropic.AnthropicChatModel;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.model.chat.client.autoconfigure.ChatClientBuilderConfigurer;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiProviderChatConfiguration {

    @Bean("openAiChatClient")
    ChatClient openAiChatClient(
            OpenAiChatModel chatModel,
            ChatClientBuilderConfigurer configurer) {
        return configurer.configure(ChatClient.builder(chatModel)).build();
    }

    @Bean("anthropicChatClient")
    ChatClient anthropicChatClient(
            AnthropicChatModel chatModel,
            ChatClientBuilderConfigurer configurer) {
        return configurer.configure(ChatClient.builder(chatModel)).build();
    }
}
```

`ChatClientBuilderConfigurer` áp dụng các `ChatClientBuilderCustomizer` và cấu hình observability cho builder. Nếu tự tạo client bằng `ChatClient.builder(chatModel).build()` mà bỏ qua configurer, các customizer và cấu hình quan sát từ auto-configuration có thể không được áp dụng.

Khi có nhiều `ChatModel`, hãy kiểm tra điều kiện tạo bean `ChatClient.Builder` mặc định. Nếu ứng dụng còn cần builder mặc định, có thể đánh dấu model chính bằng `@Primary` hoặc cung cấp builder riêng. Nếu inject `ChatClient` ở nơi có nhiều bean, dùng `@Qualifier` hoặc đánh dấu một client là `@Primary` theo thiết kế.

Sử dụng client theo tên:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProviderComparisonService {

    private final ChatClient openAiChatClient;
    private final ChatClient anthropicChatClient;

    public ProviderComparisonService(
            @Qualifier("openAiChatClient") ChatClient openAiChatClient,
            @Qualifier("anthropicChatClient") ChatClient anthropicChatClient) {
        this.openAiChatClient = openAiChatClient;
        this.anthropicChatClient = anthropicChatClient;
    }

    public String askOpenAi(String question) {
        return openAiChatClient.prompt(question).call().content();
    }

    public String askAnthropic(String question) {
        return anthropicChatClient.prompt(question).call().content();
    }
}
```

Hai client có thể dùng cùng một template nghiệp vụ và các advisor chung, nhưng vẫn giữ cấu hình model, credential, timeout và options riêng theo provider.

## 4. Xây dựng hợp đồng đầu ra thuộc về ứng dụng

Không nên để controller hoặc domain service phụ thuộc vào JSON native của OpenAI, Anthropic hay Google. Hãy định nghĩa DTO mô tả kết quả mà nghiệp vụ cần.

Ví dụ hệ thống cần một câu trả lời hỗ trợ khách hàng:

```java
import java.util.List;

public record SupportAnswer(
        String answer,
        AnswerStatus status,
        List<String> evidenceIds,
        boolean requiresHumanReview) {
}

public enum AnswerStatus {
    ANSWERED,
    NEEDS_MORE_INFORMATION,
    OUT_OF_SCOPE,
    REVIEW_REQUIRED
}
```

Hợp đồng này mô tả ý nghĩa nghiệp vụ độc lập với provider. `evidenceIds` là định danh nguồn do hệ thống cung cấp, không phải trích dẫn tùy ý mà model có thể tự tạo. `status` dùng enum để backend kiểm tra được. `requiresHumanReview` giúp workflow quyết định có cần người xử lý tiếp hay không.

Khi định nghĩa DTO, cần thống nhất:

- Tên và ý nghĩa trường.
- Trường bắt buộc và trường tùy chọn.
- Enum và giá trị mặc định được phép.
- Kiểu dữ liệu, đơn vị, múi giờ và quy tắc chuẩn hóa.
- Cách biểu diễn dữ liệu thiếu hoặc chưa xác định.
- Schema version nếu hợp đồng sẽ thay đổi theo thời gian.
- Các quy tắc nghiệp vụ cần kiểm tra sau khi parse.

Đừng yêu cầu model trả về trường mà backend có thể xác định đáng tin cậy hơn. Ví dụ `provider`, `modelId`, `requestId`, thời điểm gọi và usage phải lấy từ cấu hình/response metadata, không lấy từ nội dung model sinh.

## 5. Chuyển đầu ra thành DTO với Structured Output

Spring AI hỗ trợ chuyển văn bản model thành Java entity qua `.entity(...)`. Có thể bật kiểm tra schema và, nếu provider/model hỗ trợ, yêu cầu structured output ở cấp API.

```java
SupportAnswer result = openAiChatClient.prompt()
        .system("""
                Bạn là trợ lý hỗ trợ khách hàng.
                Chỉ sử dụng dữ liệu nguồn được cung cấp.
                Nếu thiếu căn cứ, chọn NEEDS_MORE_INFORMATION hoặc REVIEW_REQUIRED.
                Không tự tạo evidence ID.
                """)
        .user(user -> user
                .text("""
                        Câu hỏi: {question}
                        Nguồn tham khảo: {context}
                        """)
                .param("question", question)
                .param("context", verifiedContext))
        .call()
        .entity(SupportAnswer.class, spec -> spec.validateSchema());
```

`validateSchema()` kiểm tra JSON theo schema của entity và có thể yêu cầu model sửa đầu ra khi schema không hợp lệ. Đây là một bước kiểm tra định dạng; ứng dụng vẫn phải kiểm tra `evidenceIds` có tồn tại và có quyền truy cập, enum có hợp lệ trong workflow và câu trả lời có được nguồn hỗ trợ hay không.

Nếu model/provider hỗ trợ constrained structured output, có thể bật `.useProviderStructuredOutput()`:

```java
SupportAnswer result = anthropicChatClient.prompt()
        .user(promptText)
        .call()
        .entity(SupportAnswer.class, spec -> spec
                .useProviderStructuredOutput()
                .validateSchema());
```

Chỉ bật tính năng provider-level khi profile năng lực xác nhận provider và model đang chọn hỗ trợ. Có provider có JSON mode nhưng không hỗ trợ đầy đủ JSON Schema; có provider không có built-in JSON. Một lời gọi có thể thất bại nếu gửi option không được hỗ trợ. Hãy kiểm thử từng adapter trước khi bật cho traffic thật.

## 6. Chuẩn hóa ChatResponse và metadata

`ChatResponse` cung cấp cấu trúc chung nhưng vẫn giữ một số thông tin theo provider. Một response có thể có nhiều `Generation`; mỗi generation chứa assistant message và `ChatGenerationMetadata`. Metadata cấp response chứa thông tin như ID, model, usage và rate limit nếu implementation provider có ánh xạ.

Điểm quan trọng khi chuẩn hóa:

1. Lấy nội dung từ `Generation.getOutput()` thay vì đọc JSON native của provider.
2. Dùng `getFinishReasonCategory()` để phân loại lý do kết thúc theo nhóm chung.
3. Giữ raw finish reason từ provider để điều tra trường hợp đặc biệt.
4. Đọc usage qua `ChatResponseMetadata.getUsage()` nhưng chấp nhận trường hợp provider không trả đủ số liệu.
5. Lưu provider ID từ cấu hình adapter, không suy ra chỉ từ tên model.
6. Không giả định response chỉ có một generation nếu request có thể yêu cầu nhiều kết quả.

Spring AI 2.1 chuẩn hóa finish reason thành các nhóm:

| `FinishReasonCategory` | Ý nghĩa nghiệp vụ gợi ý |
|---|---|
| `COMPLETED` | Model hoàn thành phản hồi |
| `TRUNCATED` | Phản hồi bị cắt do giới hạn token/độ dài |
| `TOOL_CALL` | Model yêu cầu thực thi tool |
| `FILTERED` | Safety filter hoặc cơ chế từ chối đã chặn phản hồi |
| `OTHER` | Lý do chưa có ý nghĩa chung giữa các provider |
| `UNSPECIFIED` | Provider không cung cấp lý do kết thúc |

Không bỏ raw finish reason. Ví dụ `stop`, `end_turn`, `content_filter` hoặc `SAFETY` có thể mang ý nghĩa riêng trong từng API. Spring AI phân loại dựa trên hiểu biết của từng adapter provider, nhưng raw value vẫn cần để chẩn đoán.

### 6.1. Tạo DTO chuẩn hóa cho phản hồi

Ví dụ DTO dùng trong lớp tích hợp:

```java
public enum CompletionState {
    COMPLETED,
    TRUNCATED,
    TOOL_CALL,
    FILTERED,
    OTHER,
    UNSPECIFIED
}

public record TokenUsageSummary(
        Integer promptTokens,
        Integer completionTokens,
        Integer totalTokens) {
}

public record NormalizedCompletion(
        String providerId,
        String modelId,
        String responseId,
        String text,
        CompletionState state,
        String rawFinishReason,
        TokenUsageSummary usage) {
}
```

Lớp chuyển đổi:

```java
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.stereotype.Component;

@Component
public class ChatResponseNormalizer {

    public NormalizedCompletion normalize(
            String providerId,
            ChatResponse response) {

        if (response == null || response.getResult() == null) {
            return new NormalizedCompletion(
                    providerId, null, null, "", CompletionState.UNSPECIFIED,
                    null, new TokenUsageSummary(null, null, null));
        }

        Generation generation = response.getResult();
        var generationMetadata = generation.getMetadata();
        var responseMetadata = response.getMetadata();

        String rawFinishReason = generationMetadata == null
                ? null
                : generationMetadata.getFinishReason();

        String categoryName = generationMetadata == null
                || generationMetadata.getFinishReasonCategory() == null
                ? "UNSPECIFIED"
                : generationMetadata.getFinishReasonCategory().name();

        CompletionState state = switch (categoryName) {
            case "COMPLETED" -> CompletionState.COMPLETED;
            case "TRUNCATED" -> CompletionState.TRUNCATED;
            case "TOOL_CALL" -> CompletionState.TOOL_CALL;
            case "FILTERED" -> CompletionState.FILTERED;
            case "OTHER" -> CompletionState.OTHER;
            default -> CompletionState.UNSPECIFIED;
        };

        if (response.hasToolCalls() && state != CompletionState.FILTERED) {
            state = CompletionState.TOOL_CALL;
        }

        String text = generation.getOutput() == null
                ? ""
                : generation.getOutput().getText();

        String modelId = responseMetadata == null
                ? null
                : responseMetadata.getModel();
        String responseId = responseMetadata == null
                ? null
                : responseMetadata.getId();

        Usage usage = responseMetadata == null
                ? null
                : responseMetadata.getUsage();

        TokenUsageSummary usageSummary = usage == null
                ? new TokenUsageSummary(null, null, null)
                : new TokenUsageSummary(
                        usage.getPromptTokens(),
                        usage.getCompletionTokens(),
                        usage.getTotalTokens());

        return new NormalizedCompletion(
                providerId,
                modelId,
                responseId,
                text,
                state,
                rawFinishReason,
                usageSummary);
    }
}
```

`providerId` được truyền từ adapter hoặc model registry vì `ChatResponseMetadata` không bảo đảm mọi implementation đều cung cấp một trường provider chung. `modelId` và `responseId` có thể rỗng tùy provider. Usage cũng có thể thiếu; không tự tính token bằng số ký tự hoặc thay số liệu không có bằng `0` vì như vậy sẽ nhầm “không được báo cáo” với “không tiêu thụ”.

Ví dụ trên chuẩn hóa generation đầu tiên và text-only response. Nếu ứng dụng dùng nhiều generation, media parts, reasoning parts hoặc tool calls, cần ánh xạ đầy đủ các phần tương ứng vào hợp đồng riêng. `AssistantMessage.getText()` chỉ cung cấp phần văn bản; nó không đại diện cho toàn bộ message đa phương thức hoặc tool payload.

### 6.2. Giữ metadata native ở ranh giới tích hợp

Một số provider trả chi tiết usage riêng, ví dụ cached tokens, audio tokens hoặc reasoning tokens. Spring AI có thể cung cấp qua `Usage.getNativeUsage()` khi adapter hỗ trợ. Dữ liệu native hữu ích cho dashboard chi phí hoặc chẩn đoán chuyên sâu, nhưng không nên đưa kiểu SDK của provider vào DTO domain dùng chung.

Có thể lưu dữ liệu native trong telemetry có kiểm soát, gắn với provider ID và phiên bản adapter. Khi tổng hợp kết quả từ nhiều model call, không phải metadata native nào cũng có thể cộng hoặc hợp nhất một cách đúng nghĩa. Hãy giữ các số liệu chuẩn chung để so sánh và lưu số liệu native theo từng lần gọi.

## 7. Chuẩn hóa structured output và lỗi

Khi provider A trả JSON hợp lệ còn provider B bọc JSON trong Markdown hoặc thiếu trường, không nên để các controller tự xử lý riêng. Dùng một pipeline chung:

```mermaid
flowchart TD
    A[Chọn ChatClient theo model profile] --> B[Gửi prompt và schema]
    B --> C[Nhận ChatResponse]
    C --> D[Kiểm tra finish category]
    D --> E{Filtered hoặc tool call?}
    E -->|Filtered| F[Xử lý từ chối theo policy]
    E -->|Tool call| G[Để tool lifecycle xử lý]
    E -->|Còn lại| H[Parse theo DTO]
    H --> I{Schema hợp lệ?}
    I -->|Không| J[Repair có giới hạn hoặc lỗi hợp đồng]
    I -->|Có| K[Bean Validation + domain validation]
    K --> L{Nghiệp vụ hợp lệ?}
    L -->|Không| M[Review / fallback nghiệp vụ]
    L -->|Có| N[Trả DTO chuẩn hóa]
```

Các lỗi nên được phân loại thành:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Request/configuration | Model không hỗ trợ option, sai endpoint hoặc sai MIME | Sửa profile/cấu hình; không retry cùng request |
| Authentication/authorization | 401, 403 hoặc project không có quyền | Sửa credential/quyền; không fallback để né kiểm soát truy cập |
| Rate limit/transient | 429, timeout, 5xx | Retry có giới hạn, backoff và circuit breaker theo policy |
| Filtered/refusal | Safety filter hoặc model từ chối | Xử lý theo policy; không coi là JSON lỗi để repair vô hạn |
| Structured output | JSON sai cú pháp, thiếu trường hoặc sai kiểu | Validation, repair hữu hạn hoặc trả lỗi hợp đồng |
| Domain validation | Mã chứng từ không tồn tại, số tiền không khớp | Tra cứu lại nguồn hoặc chuyển người duyệt |

Không gộp tất cả exception vào một `catch (Exception)` rồi gọi model khác. Ví dụ, chuyển sang provider dự phòng khi provider chính trả `FILTERED` có thể làm suy yếu chính sách an toàn. Fallback chỉ phù hợp với lỗi tạm thời hoặc lỗi vận hành đã được xác định, và provider dự phòng phải áp dụng cùng ràng buộc nghiệp vụ.

## 8. Khác biệt về capability giữa provider và model

Spring AI có bảng so sánh khả năng của các chat model như multimodality, tool calling, streaming, retry, observability và built-in JSON. Bảng này hữu ích khi chọn model, nhưng khả năng thực tế vẫn phụ thuộc model ID, API endpoint, phiên bản và cấu hình.

Ví dụ một số khác biệt thường cần kiểm tra:

| Nhóm | OpenAI | Anthropic | Google GenAI |
|---|---|---|---|
| Đầu vào | Tùy model có text, image, audio | Tùy model có text, image, PDF | Tùy model có text, image, audio, video, PDF |
| Tool calling | Có ở các model/API hỗ trợ | Có ở các model/API hỗ trợ | Có ở các model/API hỗ trợ |
| Streaming | Có | Có | Có |
| Built-in JSON/schema | Có ở các API/model phù hợp | Không phải model nào cũng có built-in JSON | Có ở các model/API phù hợp |
| Options riêng | `OpenAiChatOptions` | `AnthropicChatOptions` | `GoogleGenAiChatOptions` |

Đây là hướng dẫn so sánh theo nhóm provider, không phải cam kết cho mọi model. Trước khi triển khai, hãy kiểm tra bảng capability và trang tài liệu của đúng model. Một provider có thể có nhiều API khác nhau; ví dụ OpenAI Chat Completions và Responses API không có cùng toàn bộ options hay metadata.

### 8.1. Lập capability profile trong ứng dụng

Không nên rải điều kiện `if (provider.equals("openai"))` khắp service. Hãy lưu capability theo model profile:

```java
public record ModelCapabilities(
        boolean streaming,
        boolean toolCalling,
        boolean providerStructuredOutput,
        boolean imageInput,
        boolean audioInput,
        boolean videoInput) {
}

public record ModelProfile(
        String id,
        String providerId,
        String modelId,
        ModelCapabilities capabilities) {
}
```

Registry có thể được cấu hình trong application properties hoặc database được quản lý bởi đội vận hành. Profile phải được kiểm thử theo model ID và API endpoint cụ thể. Không cho client tự gửi một tên provider hoặc model tùy ý để backend tra cứu bean; chỉ chọn trong danh sách model đã được cho phép.

Khi model không hỗ trợ capability cần thiết, router có thể chọn model khác đã được kiểm thử hoặc trả lỗi không hỗ trợ. Ví dụ, tác vụ yêu cầu ảnh không được chuyển sang text-only model chỉ vì provider đó đang sẵn sàng.

## 9. Chuẩn hóa options giữa các nhà cung cấp

Có thể định nghĩa cấu hình ứng dụng theo mục tiêu tác vụ thay vì buộc mọi service dùng một bộ options native:

```java
public record GenerationProfile(
        double temperature,
        int maxOutputTokens,
        boolean requireJson) {
}
```

Sau đó, mỗi adapter chuyển profile chung sang options provider tương ứng. Ví dụ:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions toOpenAiOptions(GenerationProfile profile) {
    var builder = OpenAiChatOptions.builder()
            .temperature(profile.temperature())
            .maxTokens(profile.maxOutputTokens());
    return builder.build();
}
```

Với provider khác, dùng options class riêng và chỉ ánh xạ các trường được hỗ trợ. Nếu provider dùng tên khác như output token limit hoặc có dải giá trị khác, adapter cần chuyển đổi có kiểm tra. Nếu không có tương đương chính xác, hãy bỏ trường đó và ghi nhận khác biệt thay vì giả vờ hai cấu hình tương đương.

Nên định nghĩa các profile theo nhiệm vụ, ví dụ `FAST_CLASSIFICATION`, `GROUNDED_QA`, `LONG_FORM_ANALYSIS` và `STRUCTURED_EXTRACTION`. Profile có thể chọn temperature, giới hạn output, timeout, yêu cầu structured output và danh sách model được phép. Việc map profile sang model cụ thể thuộc tầng routing, không để từng controller tự chọn tham số.

## 10. Chọn model theo tác vụ và fallback có kiểm soát

Một ứng dụng có thể dùng nhiều model theo mục tiêu:

- Model nhanh/chi phí thấp cho phân loại hoặc định tuyến.
- Model có khả năng suy luận tốt hơn cho phân tích phức tạp.
- Model hỗ trợ ảnh/audio cho tác vụ đa phương thức.
- Model dự phòng cho lỗi tạm thời của dịch vụ chính.

Nên chọn model từ một allowlist/profile đã kiểm thử. Ví dụ:

```java
public enum AiTask {
    CLASSIFICATION,
    CUSTOMER_ANSWER,
    COMPLEX_ANALYSIS,
    IMAGE_REVIEW
}
```

Service routing có thể ánh xạ task sang client tương ứng. Không nhận trực tiếp bean name hoặc model ID tùy ý từ request người dùng.

Fallback cần tuân theo các nguyên tắc:

1. Chỉ fallback với lỗi tạm thời được phân loại rõ, như timeout hoặc lỗi 5xx sau khi hết retry budget.
2. Không fallback để vượt qua `FILTERED`, refusal, 401/403 hoặc policy từ chối.
3. Giữ cùng system instruction, dữ liệu nguồn, schema và kiểm tra nghiệp vụ.
4. Xác minh model dự phòng hỗ trợ đầy đủ capability của tác vụ.
5. Ghi lại provider/model được chọn và lý do fallback.
6. Giới hạn số lần chuyển provider; tránh vòng lặp luân phiên giữa các model.
7. Với tác vụ có side effect, dùng idempotency key và chỉ thực hiện side effect sau khi kết quả đã được xác minh.

Không dùng fallback để che một lỗi cấu hình kéo dài. Nếu model chính liên tục lỗi do sai API key hoặc sai tham số, circuit breaker có thể giảm tải nhưng cần cảnh báo để sửa nguyên nhân.

## 11. Kiểm thử contract chung cho mọi provider

Mục tiêu của contract test là xác nhận mỗi provider đáp ứng cùng một hợp đồng ứng dụng trong phạm vi capability mà nó tuyên bố hỗ trợ. Không yêu cầu các model trả cùng một câu chữ.

Một bộ contract test có thể kiểm tra:

- Request được gửi đến đúng model profile.
- Nội dung trả về không rỗng khi test case yêu cầu có câu trả lời.
- DTO parse được và có đủ trường bắt buộc.
- Enum nằm trong tập giá trị được phép.
- Các trường nghiệp vụ có giá trị đúng theo fixture nguồn.
- `FinishReasonCategory` được xử lý đúng, đặc biệt `FILTERED`, `TRUNCATED` và `TOOL_CALL`.
- Usage được đọc khi provider hỗ trợ; nếu không, hệ thống đánh dấu unavailable.
- Tool calling, streaming, image input hoặc JSON Schema chỉ được test ở provider/model có capability tương ứng.
- Timeout, rate limit, auth error và malformed response được ánh xạ đúng.

### 11.1. Contract test với nhiều ChatClient

Ví dụ integration test dùng các client đã cấu hình trong Spring context:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@Tag("provider-contract")
class MultiProviderContractTest {

    private final List<ChatClient> clients;

    @Autowired
    MultiProviderContractTest(
            @Qualifier("openAiChatClient") ChatClient openAi,
            @Qualifier("anthropicChatClient") ChatClient anthropic) {
        this.clients = List.of(openAi, anthropic);
    }

    @Test
    void everyProviderReturnsTheApplicationContract() {
        for (ChatClient client : clients) {
            SupportAnswer answer = client.prompt()
                    .system("""
                            Trả lời dựa trên dữ liệu đã cho.
                            Nếu dữ liệu không đủ, chọn NEEDS_MORE_INFORMATION.
                            """)
                    .user("Chính sách: đổi hàng trong 7 ngày. Câu hỏi: Tôi có thể đổi trong bao lâu?")
                    .call()
                    .entity(SupportAnswer.class, spec -> spec.validateSchema());

            assertThat(answer).isNotNull();
            assertThat(answer.answer()).isNotBlank();
            assertThat(answer.status()).isNotNull();
            assertThat(answer.evidenceIds()).isNotNull();
        }
    }
}
```

Đây là integration test gọi provider thật, vì vậy cần credentials hợp lệ và phải được bật riêng bằng profile/tag trong CI. Kết quả model có tính không tất định; kiểm tra các bất biến và ý nghĩa nghiệp vụ, không so sánh chuỗi đầu ra với một câu trả lời cố định. Nếu provider không hỗ trợ schema validation, hãy bỏ phần capability không có và kiểm tra bằng parser/validator ứng dụng.

### 11.2. Unit test cho normalizer và router

Normalizer là logic thuần, có thể kiểm thử bằng `ChatResponse` fixture hoặc mock mà không gọi mạng. Tạo các trường hợp response với:

- Finish category `COMPLETED` và raw reason `stop`.
- Finish category `TRUNCATED` và raw reason tương ứng của provider.
- Finish category `FILTERED` với nội dung rỗng hoặc refusal.
- Finish category `TOOL_CALL` và response có tool call.
- Metadata thiếu model ID hoặc usage.
- Nhiều generation trong cùng response.
- Response không có result.

Kiểm tra router bằng các model stub: lỗi tạm thời thì chọn fallback; lỗi xác thực, lỗi request, filtered response hoặc lỗi validation thì không tự động chuyển provider. Kiểm tra số lần gọi để bảo đảm không vượt retry/fallback budget.

### 11.3. Provider adapter contract với HTTP fixture

Nếu cần kiểm tra cách Spring AI adapter chuyển JSON request/response, dùng WireMock hoặc MockWebServer để giả lập endpoint của từng provider. Mỗi provider có fixture riêng vì request và response native khác nhau. Các test này xác nhận:

- Đúng endpoint, header và payload.
- Model ID và options được map đúng.
- Response native được chuyển thành `ChatResponse` đúng.
- Raw finish reason và category được ánh xạ đúng.
- Rate limit, usage và lỗi HTTP được đọc đúng khi provider cung cấp.

Không dùng cùng một JSON fixture cho tất cả provider. Mục tiêu là mỗi adapter tuân thủ hợp đồng chung, không phải ép giao thức native giống nhau.

## 12. So sánh chất lượng giữa các provider

Contract test xác nhận hệ thống dùng được; evaluation mới cho biết model nào phù hợp hơn. Hãy chuẩn bị cùng một bộ dữ liệu gồm câu hỏi, context, expected behavior và tiêu chí chấm. Chạy cùng prompt logic và cùng dữ liệu trên từng provider, giữ cấu hình tương đương trong phạm vi khả năng hỗ trợ.

Các metric nên theo dõi:

| Nhóm | Chỉ số |
|---|---|
| Chất lượng | Độ đúng, độ đầy đủ, bám sát nguồn, tính hữu ích |
| Structured output | JSON parse rate, schema pass rate, domain validation pass rate |
| An toàn | Filter/refusal rate, lỗi prompt injection, rò rỉ dữ liệu |
| Vận hành | Latency p50/p95, timeout, 429/5xx, availability |
| Chi phí | Prompt/completion tokens, native usage nếu có, chi phí trên tác vụ thành công |
| Tool calling | Tool selection accuracy, tham số hợp lệ, số vòng gọi và tỷ lệ tool failure |
| Đa phương thức | Chất lượng theo modality, độ chính xác OCR/transcription, timestamp hoặc provenance |

Với đầu ra không tất định, chạy lặp lại một số lần và so sánh theo từng test case. Dùng rubric có ví dụ cụ thể; với tác vụ quan trọng, có thể dùng người đánh giá hoặc LLM judge đã được đối chiếu với đánh giá con người. Không chọn provider chỉ vì một câu trả lời mẫu trông hay hơn.

## 13. Những khác biệt cần giữ lại thay vì xóa bỏ

Chuẩn hóa nên tạo một hợp đồng đủ dùng cho nghiệp vụ, nhưng vẫn giữ thông tin quan trọng để vận hành.

| Thông tin | Chuẩn hóa thế nào | Có nên giữ raw/native? |
|---|---|---|
| Nội dung text | Chuỗi hoặc DTO nghiệp vụ | Có, nếu cần điều tra nhưng phải bảo vệ dữ liệu |
| Finish reason | Nhóm `FinishReasonCategory` | Có, để hiểu hành vi riêng provider |
| Usage | Prompt/completion/total token nullable | Có, để phân tích cache/audio/reasoning token theo provider |
| Model/provider ID | ID tường minh từ registry và response | Có, để trace phiên bản và chi phí |
| Tool call | Hợp đồng tool của ứng dụng | Giữ tên tool, payload và attributes cần thiết trong vùng tích hợp |
| Multimodal parts | DTO theo loại media hoặc tham chiếu storage | Giữ metadata vị trí, MIME, timestamp và provenance |
| Refusal/filter | Trạng thái từ chối chung | Giữ raw reason và thông tin policy được phép ghi |

Ví dụ `getText()` của assistant message trả phần văn bản. Với response có `ToolCallPart`, `ReasoningPart`, `MediaPart` hoặc `UnknownPart`, chỉ lấy text có thể làm mất thông tin cần thiết. Nếu ứng dụng có lịch sử hội thoại đa provider, cần xác định cách lưu và replay các part; một số payload opaque chỉ có thể replay nguyên vẹn với provider tạo ra nó, còn provider khác có thể bỏ qua.

## 14. Bảo mật và quyền riêng tư khi dùng nhiều nhà cung cấp

Nhiều provider đồng nghĩa dữ liệu có thể đi qua nhiều dịch vụ và vùng xử lý. Trước khi chuyển một request từ provider này sang provider khác, hãy kiểm tra:

- Provider dự phòng có được phép xử lý cùng loại dữ liệu không?
- Dữ liệu có cần che hoặc giảm thiểu trước khi gửi ra ngoài không?
- API key và project credential có tách riêng theo provider không?
- Log có lưu prompt, response hoặc dữ liệu nhạy cảm không?
- Provider có retention, region và điều khoản sử dụng phù hợp không?
- Có cần thông báo cho người dùng về nhà cung cấp xử lý dữ liệu không?

Không fallback sang provider khác chỉ vì provider chính từ chối một yêu cầu theo policy. Không chuyển dữ liệu tenant hoặc dữ liệu cá nhân sang model khác nếu quyền truy cập, hợp đồng xử lý hoặc chính sách nội bộ không cho phép. Secret được lưu trong secret manager hoặc biến môi trường, không trong source code hay request log.

## 15. Lỗi thường gặp khi chuẩn hóa nhiều provider

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Giả định cùng API nghĩa là cùng capability | Model có thể không hỗ trợ tool, JSON hoặc modality cần thiết | Dùng capability profile theo model ID và kiểm thử |
| So sánh output bằng chuỗi chính xác | Test flaky vì LLM không tất định | Kiểm tra DTO, rubric và invariant nghiệp vụ |
| Chỉ đọc `.content()` | Mất finish reason, usage và generation metadata | Dùng `.chatResponse()` khi cần telemetry hoặc quyết định trạng thái |
| Coi mọi finish reason là thành công | Bỏ qua truncation, tool call hoặc filter | Dùng `FinishReasonCategory` và giữ raw reason |
| Giả định usage luôn có | Báo cáo chi phí sai khi provider không trả số liệu | Cho phép null/unavailable và giữ native usage nếu có |
| Dùng một options class cho mọi provider | Gửi trường không hỗ trợ hoặc sai ý nghĩa | Tách portable options và provider-specific adapter |
| Tự tạo ChatClient không áp dụng configurer | Mất customizer hoặc observability | Dùng `ChatClientBuilderConfigurer` khi dựng client riêng |
| Fallback cho mọi exception | Có thể né filter, che lỗi auth hoặc lặp side effect | Phân loại lỗi và giới hạn fallback |
| Chỉ kiểm thử một provider | Khác biệt provider xuất hiện khi triển khai | Chạy contract test trên mọi provider/model được hỗ trợ |
| Xóa hết metadata native | Khó điều tra lỗi và tính chi phí | Giữ metadata cần thiết trong vùng tích hợp/telemetry |

## 16. Checklist trước khi phát hành nhiều provider

- [ ] Đã định nghĩa DTO đầu ra thuộc về nghiệp vụ và schema version.
- [ ] Đã tạo `ChatClient` riêng cho từng model/provider và inject bằng `@Qualifier`.
- [ ] Đã xử lý ambiguity của nhiều `ChatModel` bean trong Spring context.
- [ ] Đã dùng `ChatClientBuilderConfigurer` để giữ customizer và observability.
- [ ] Đã tách portable `ChatOptions` khỏi provider-specific options.
- [ ] Đã lập capability profile theo model ID, endpoint và phiên bản.
- [ ] Đã chuẩn hóa nội dung, finish category, usage và trạng thái lỗi.
- [ ] Đã giữ raw finish reason, provider ID và metadata native cần thiết.
- [ ] Đã xác định cách xử lý nhiều generation, tool call và multimodal parts.
- [ ] Đã kiểm tra structured output, schema validation và domain validation.
- [ ] Đã phân loại lỗi transient, auth, request, filtered và validation.
- [ ] Đã giới hạn retry/fallback và bảo vệ side effect bằng idempotency.
- [ ] Đã có unit test cho normalizer, router và fallback.
- [ ] Đã có provider contract test và HTTP fixture cho từng adapter.
- [ ] Đã đánh giá chất lượng, latency, usage, chi phí và an toàn trên cùng dataset.
- [ ] Đã kiểm tra quyền riêng tư, retention và region cho từng nhà cung cấp.

## Tài liệu tham khảo

- [Spring AI Reference – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI Reference – ChatClient API và nhiều ChatModel](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Reference – Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html)
- [Spring AI Reference – Upgrade Notes 2.1.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI Javadoc – ChatResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [Spring AI Javadoc – ChatClientBuilderConfigurer](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/chat/client/autoconfigure/ChatClientBuilderConfigurer.html)

## Kết luận

Spring AI cung cấp `ChatModel`, `ChatClient` và `ChatResponse` để làm việc với nhiều provider qua API chung. Để hệ thống ổn định khi đổi model, hãy định nghĩa DTO nghiệp vụ, chuẩn hóa finish category và usage, giữ lại raw metadata cần thiết, lập capability profile theo model cụ thể và dùng `ChatClientBuilderConfigurer` khi tạo nhiều client. Kiểm thử contract trên từng provider bằng cùng tiêu chí và dữ liệu đại diện, đồng thời phân loại lỗi trước khi retry hoặc fallback. Mục tiêu là các provider cùng đáp ứng hợp đồng ứng dụng trong phạm vi capability đã được xác minh, dù cách sinh nội dung và metadata native vẫn có thể khác nhau.
