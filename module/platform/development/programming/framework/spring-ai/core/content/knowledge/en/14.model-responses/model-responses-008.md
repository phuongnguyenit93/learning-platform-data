# Ánh xạ kết quả mô hình sang đối tượng phản hồi của ứng dụng

Khi gọi model bằng Spring AI, tầng tích hợp nhận về `ChatResponse`. Đây là cấu trúc phản hồi phù hợp cho framework, nhưng API nghiệp vụ của ứng dụng thường cần một DTO rõ ràng và ổn định hơn. Vì vậy, ứng dụng nên ánh xạ nội dung, trạng thái hoàn tất và những metadata cần thiết từ `ChatResponse` sang đối tượng phản hồi do chính ứng dụng định nghĩa.

Spring AI chia thông tin thành hai lớp. **`ChatResponseMetadata`** mô tả toàn bộ lần gọi; **`ChatGenerationMetadata`** mô tả từng generation do model tạo ra. Hiểu hai lớp này giúp mapper chọn đúng dữ liệu để đưa vào DTO, theo dõi token usage, phát hiện câu trả lời bị cắt và xử lý tool call hoặc safety filter.

Các ví dụ trong bài dựa trên Spring AI 2.1.0. Metadata thực tế phụ thuộc provider, model và endpoint; một số trường có thể không được cung cấp.

## 1. ChatResponse gồm nội dung và metadata

`ChatResponse` là kiểu phản hồi chuẩn hóa của Spring AI. Nó triển khai `ModelResponse<Generation>` và chứa:

- Danh sách `Generation`: một hoặc nhiều kết quả được model tạo ra.
- `ChatResponseMetadata`: thông tin chung của lần gọi, chẳng hạn response ID, model, usage và rate limit.

Mỗi `Generation` chứa một `AssistantMessage` cùng `ChatGenerationMetadata` của kết quả đó. Vì vậy, metadata về token usage của toàn bộ request nằm ở response, còn finish reason gắn với từng generation.

```mermaid
flowchart TD
    A[ChatResponse] --> B[ChatResponseMetadata]
    A --> C[Generation 1]
    A --> D[Generation 2 ...]
    C --> E[AssistantMessage]
    C --> F[ChatGenerationMetadata]
    D --> G[AssistantMessage]
    D --> H[ChatGenerationMetadata]
    B --> I[Response ID / model]
    B --> J[Usage / RateLimit]
    B --> K[PromptMetadata]
```

Không nên giả định một request luôn có đúng một generation. Một số model hoặc cấu hình có thể trả nhiều lựa chọn. `getResult()` lấy generation đầu tiên; `getResults()` trả toàn bộ danh sách. DTO của ứng dụng cần quyết định rõ sẽ giữ một kết quả hay toàn bộ candidates. Nếu API công khai chỉ cho phép một câu trả lời, hãy chọn generation theo chính sách đã xác định thay vì vô tình lấy phần tử đầu tiên.

## 2. Lấy ChatResponse làm nguồn cho mapper

Với `ChatModel`, phương thức `call(Prompt)` trả trực tiếp `ChatResponse`:

```java
ChatResponse response = chatModel.call(new Prompt(question));
```

Với `ChatClient`, cần gọi `.chatResponse()` sau `.call()` để giữ lại response đầy đủ cho bước ánh xạ:

```java
ChatResponse response = chatClient.prompt()
    .user(question)
    .call()
    .chatResponse();
```

Nếu chỉ gọi `.content()`, ứng dụng nhận chuỗi text tiện lợi nhưng không còn giữ đối tượng `ChatResponse` để đọc usage, rate limit hoặc generation metadata. Khi cần nội dung có cấu trúc cùng metadata, Spring AI còn cung cấp `responseEntity(...)` để nhận entity đã chuyển đổi và response gốc trong cùng kết quả.

## 3. ChatResponseMetadata: metadata cấp response

Lấy metadata bằng `response.getMetadata()`. Các thông tin phổ biến gồm:

| Getter | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `getId()` | ID của lần hoàn tất chat | Đối chiếu log, trace hoặc báo cáo từ provider |
| `getModel()` | Model thực tế xử lý request | Theo dõi model routing, so sánh hiệu năng và chi phí |
| `getUsage()` | Token usage của request | Ước tính mức tiêu thụ và theo dõi ngân sách |
| `getRateLimit()` | Thông tin quota/rate limit do provider trả về | Theo dõi request/token còn lại và thời điểm reset |
| `getPromptMetadata()` | Metadata liên quan đến prompt trong quá trình xử lý | Đọc thông tin bổ sung nếu implementation cung cấp |

Ví dụ đọc metadata cơ bản:

```java
ChatResponse response = chatModel.call(new Prompt(question));

var metadata = response.getMetadata();
String responseId = metadata.getId();
String actualModel = metadata.getModel();
var usage = metadata.getUsage();
var rateLimit = metadata.getRateLimit();
```

Một số trường phụ thuộc provider và có thể không có dữ liệu. Không nên dùng response ID hoặc tên model làm dữ liệu xác thực; chúng chỉ phục vụ truy vết và quan sát.

## 4. Usage: theo dõi token đầu vào và đầu ra

`Usage` mô tả lượng token được dùng trong một lần trao đổi với model. Các trường chuẩn gồm:

- `getPromptTokens()`: số token của prompt đầu vào.
- `getCompletionTokens()`: số token model sinh ra.
- `getTotalTokens()`: tổng token đầu vào và đầu ra.
- `getNativeUsage()`: đối tượng usage gốc của provider nếu có.

Ví dụ:

```java
var usage = response.getMetadata().getUsage();

if (usage != null) {
    Integer promptTokens = usage.getPromptTokens();
    Integer completionTokens = usage.getCompletionTokens();
    Integer totalTokens = usage.getTotalTokens();

    log.info(
        "AI usage: prompt={}, completion={}, total={}",
        promptTokens, completionTokens, totalTokens
    );
}
```

Provider không phải lúc nào cũng trả đủ usage. Vì vậy, cần xử lý trường hợp usage hoặc một giá trị con không có dữ liệu. Không tự coi giá trị thiếu là 0 token; 0 và không được báo cáo là hai trạng thái khác nhau.

### 4.1. Dùng token usage để ước tính chi phí

Với dịch vụ tính phí theo token, usage giúp ước tính chi phí cho request:

\[
\text{Chi phí} =
\frac{\text{prompt tokens} \times \text{đơn giá input}}{\text{đơn vị tính}}
+
\frac{\text{completion tokens} \times \text{đơn giá output}}{\text{đơn vị tính}}
\]

Đơn giá và đơn vị tính phải lấy từ bảng giá hiện hành của provider, model, vùng triển khai và loại token tương ứng. Một số model có giá khác nhau cho token cache, audio, image hoặc reasoning. `totalTokens` hữu ích cho thống kê tổng quát nhưng không đủ để tính mọi hóa đơn.

Không nên dùng một đơn giá cố định cho tất cả model. Khi provider thay model thực tế hoặc chuyển request sang model khác, hãy lưu tên model trong metadata cùng usage để việc tính toán phản ánh đúng dịch vụ đã sử dụng.

### 4.2. Prompt cache usage

Với provider hỗ trợ prompt caching, `Usage` cung cấp thêm:

- `getCacheReadInputTokens()`: token đầu vào được đọc từ cache.
- `getCacheWriteInputTokens()`: token đầu vào được ghi vào cache.

Hai trường này có thể là `null` nếu provider không hỗ trợ hoặc không trả dữ liệu cache. Có thể đọc như sau:

```java
Long cacheRead = usage.getCacheReadInputTokens();
Long cacheWrite = usage.getCacheWriteInputTokens();

if (cacheRead != null || cacheWrite != null) {
    log.debug("Prompt cache: read={}, write={}", cacheRead, cacheWrite);
}
```

Nếu cần thông tin chi tiết riêng của provider, có thể xem `getNativeUsage()`. Đối tượng này phụ thuộc SDK/provider nên làm giảm tính di động của mã ứng dụng.

### 4.3. Usage trong luồng nhiều bước

Một thao tác nghiệp vụ có thể gọi model nhiều lần, chẳng hạn model yêu cầu tool, ứng dụng chạy tool rồi gửi kết quả trở lại model. Với luồng `ChatClient` nhiều bước, `getUsage()` trên response cuối có thể là tổng usage của tất cả lần gọi model trong lượt xử lý đó.

Điều này hữu ích khi theo dõi chi phí của một yêu cầu nghiệp vụ hoàn chỉnh. Tuy nhiên, đối tượng native usage của provider không thể luôn được gộp giữa nhiều response; sau khi usage được tổng hợp từ nhiều lần gọi, `getNativeUsage()` có thể là `null`. Nếu cần native usage chi tiết, hãy đọc từ từng lần gọi `ChatModel` riêng.

## 5. RateLimit: quota và thời gian reset

`RateLimit` biểu diễn thông tin giới hạn do provider trả về, có thể gồm:

| Getter | Ý nghĩa |
|---|---|
| `getRequestsLimit()` | Giới hạn số request trong chu kỳ |
| `getRequestsRemaining()` | Số request còn lại |
| `getRequestsReset()` | Thời gian còn lại đến lúc reset request quota |
| `getTokensLimit()` | Giới hạn token trong chu kỳ |
| `getTokensRemaining()` | Số token còn lại |
| `getTokensReset()` | Thời gian còn lại đến lúc reset token quota |

Chỉ những integration ánh xạ thông tin rate limit từ response hoặc HTTP headers mới cung cấp dữ liệu thực. Nếu provider không hỗ trợ, `getRateLimit()` trả `EmptyRateLimit`; các getter của nó trả 0 thay vì `null`. Vì thế, không được diễn giải mọi giá trị 0 là quota đã cạn. Hãy kiểm tra kiểu `EmptyRateLimit` trước khi đưa ra quyết định.

Rate limit từ response cũng không thay thế cơ chế kiểm soát tải của ứng dụng. Ứng dụng vẫn nên có giới hạn concurrency, timeout, retry có backoff và xử lý HTTP 429 phù hợp.

## 6. ChatGenerationMetadata: lý do model kết thúc

`Generation` đại diện cho một kết quả do model tạo ra. Metadata của generation có thể chứa finish reason và thông tin khác liên quan đến kết quả đó.

Provider có thể dùng các tên finish reason khác nhau, ví dụ `stop`, `end_turn`, `STOP`, `length`, `content_filter`, `SAFETY` hoặc `refusal`. Spring AI giữ tên thô qua `getFinishReason()` và cung cấp `getFinishReasonCategory()` để ánh xạ sang nhóm chung.

| FinishReasonCategory | Ý nghĩa | Cách ứng dụng có thể xử lý |
|---|---|---|
| `COMPLETED` | Model hoàn tất câu trả lời | Tiếp tục validation hoặc trả kết quả |
| `TRUNCATED` | Đầu ra bị cắt do giới hạn độ dài/token | Có thể yêu cầu tiếp tục hoặc thông báo kết quả chưa đầy đủ |
| `TOOL_CALL` | Model yêu cầu thực thi tool | Chuyển sang luồng kiểm tra và thực thi tool đã đăng ký |
| `FILTERED` | Safety filter chặn hoặc model từ chối | Áp dụng chính sách từ chối và ghi nhận trạng thái phù hợp |
| `OTHER` | Lý do không có ánh xạ chung hoặc chưa nhận diện | Ghi nhận raw finish reason để chẩn đoán |
| `UNSPECIFIED` | Provider không cung cấp lý do | Không suy đoán nguyên nhân kết thúc |

Ví dụ đọc finish reason của từng generation:

```java
import org.springframework.ai.chat.metadata.FinishReasonCategory;
import org.springframework.ai.chat.model.Generation;

for (Generation generation : response.getResults()) {
    var generationMetadata = generation.getMetadata();
    if (generationMetadata == null) {
        continue;
    }

    String rawReason = generationMetadata.getFinishReason();
    FinishReasonCategory category =
        generationMetadata.getFinishReasonCategory();

    log.info(
        "Generation finished: rawReason={}, category={}",
        rawReason, category
    );
}
```

Nếu chỉ quan tâm một số trạng thái, `ChatResponse.hasFinishReasonCategory(...)` cho phép kiểm tra xem có generation nào thuộc nhóm đó hay không. Ví dụ, response có thể chứa một generation bị cắt hoặc bị lọc; ứng dụng không nên chỉ kiểm tra chuỗi text có rỗng hay không để kết luận request thành công.

### 6.1. Vì sao cần giữ cả raw finish reason và category?

Category giúp viết logic dùng chung giữa các provider. Raw finish reason giữ lại thông tin cụ thể mà provider gửi. Ví dụ, hai provider có thể dùng hai chuỗi khác nhau cho trạng thái tương tự; Spring AI có thể ánh xạ chúng về cùng category, nhưng raw value vẫn hữu ích khi điều tra lỗi.

Việc ánh xạ cũng phụ thuộc kiến thức của từng implementation. Có provider báo refusal qua trường riêng dù raw finish reason là một trạng thái stop bình thường; model integration có thể phân loại thành `FILTERED`. Vì vậy, nên ưu tiên category cho xử lý chung và giữ raw reason cho log/chẩn đoán.

### 6.2. Nhiều generation trong một response

Nếu một prompt yêu cầu nhiều lựa chọn, mỗi generation có thể có finish reason và metadata riêng. Một generation hoàn tất không có nghĩa mọi generation đều hoàn tất. Khi ứng dụng hiển thị hoặc lưu nhiều lựa chọn, hãy kiểm tra từng generation và chỉ dùng các kết quả đáp ứng điều kiện nghiệp vụ.

## 7. Đọc metadata trong ChatClient và structured output

Nếu muốn đọc metadata sau một lời gọi `ChatClient`, hãy lấy `ChatResponse`:

```java
ChatResponse response = chatClient.prompt()
    .user("Tóm tắt nội dung tài liệu này trong năm ý.")
    .call()
    .chatResponse();

var usage = response.getMetadata().getUsage();
```

Nếu lời gọi đồng thời cần một Java object có cấu trúc và metadata gốc, dùng API `responseEntity(...)` thay vì chỉ lấy entity. Kết quả cung cấp entity đã chuyển đổi và `ChatResponse` để ứng dụng kiểm tra usage, finish reason và model.

Đối với structured output, parse thành object không đồng nghĩa model đã hoàn tất theo đúng ý định. Cần kiểm tra finish reason, schema, giá trị và quy tắc nghiệp vụ trước khi lưu hoặc thực thi.

## 8. Metadata trong streaming

Khi dùng streaming, mỗi chunk có thể mang metadata hoặc generation data từng phần. Không nên mặc định rằng chunk cuối chứa đầy đủ mọi thông tin của toàn bộ request.

Một số lưu ý:

- Text có thể được chia thành nhiều chunk; muốn lưu câu trả lời hoàn chỉnh cần tổng hợp đúng thứ tự.
- Finish reason có thể xuất hiện ở chunk kết thúc; hãy kiểm tra theo hợp đồng của provider và cách Spring AI tổng hợp response.
- Usage có thể chỉ đầy đủ khi luồng kết thúc hoặc tùy provider mới có trong stream.
- Tool call argument có thể được gửi thành nhiều delta; chỉ xử lý tool call hoàn chỉnh sau khi tổng hợp.
- Nếu client hủy stream, response có thể không có metadata cuối cùng.

Nếu nghiệp vụ cần usage và finish reason đáng tin cậy, hãy lưu kết quả sau khi stream hoàn tất và xử lý riêng trường hợp cancellation hoặc error.

## 9. Observability: metrics và tracing

Spring AI tích hợp observability của hệ sinh thái Spring cho `ChatClient`, `ChatModel` và các thành phần khác. Metrics và tracing giúp theo dõi thời gian gọi model, số request, token usage, model được yêu cầu và model thực tế trả lời.

Các nhóm thông tin hữu ích gồm:

| Nhóm | Ví dụ chỉ số/thông tin | Mục đích |
|---|---|---|
| Latency | Thời gian thực thi `ChatClient.call/stream` và `ChatModel.call/stream` | Theo dõi tốc độ và phát hiện provider chậm |
| Request | Provider, model request, model response, response ID | Truy vết routing và sự cố |
| Token usage | Input, output, total tokens | Theo dõi tiêu thụ và ngân sách |
| Finish reason | Lý do dừng theo từng generation | Phát hiện output bị cắt hoặc bị lọc |
| Tool | Tên tool và thời gian thực thi | Phân tích luồng agent và bước chậm |

Để dùng metrics/tracing, cấu hình observability theo hướng dẫn Spring Boot và Micrometer của dự án. Không nên đưa prompt, response, user ID hoặc response ID có độ đa dạng rất lớn thành nhãn metric; dữ liệu có cardinality cao phù hợp với trace hoặc log có kiểm soát hơn.

### 9.1. Prompt và completion không được log mặc định

Nội dung prompt và completion có thể lớn và chứa dữ liệu riêng tư. Spring AI không xuất chúng vào observations mặc định. Có thể bật log trong môi trường gỡ lỗi bằng cấu hình tương ứng:

```yaml
spring:
  ai:
    chat:
      observations:
        log-prompt: false
        log-completion: false
      client:
        observations:
          log-prompt: false
          log-completion: false
```

Các property ở trên minh họa cấu hình tắt log nội dung cho lớp ChatModel và ChatClient. Nếu bật để điều tra sự cố, hãy giới hạn môi trường, quyền truy cập và thời gian lưu; che dữ liệu cá nhân, token, thông tin xác thực và dữ liệu nghiệp vụ nhạy cảm. Sau khi điều tra, đưa cấu hình về trạng thái phù hợp với chính sách dữ liệu.

Không ghi nguyên đối tượng `ChatResponse` vào log một cách tùy tiện. Native metadata có thể chứa thông tin provider-specific, nội dung tool hoặc dữ liệu không phù hợp để lưu lâu dài.

## 10. Ánh xạ ChatResponse thành DTO của ứng dụng

Không nên để controller trả trực tiếp `ChatResponse` ra API công khai. Kiểu này thuộc Spring AI và có thể chứa nhiều generation, metadata hoặc cấu trúc phụ thuộc provider. Nếu trả thẳng nó ra ngoài, hợp đồng HTTP của ứng dụng sẽ gắn chặt với chi tiết của thư viện tích hợp.

Thay vào đó, hãy định nghĩa response DTO theo nhu cầu nghiệp vụ. Ví dụ một API trợ lý có thể trả:

```java
import java.util.List;

public record AiReply(
    String responseId,
    String model,
    List<AiReply.GenerationReply> generations,
    AiReply.TokenUsage usage
) {

    public record GenerationReply(
        String text,
        String finishReason,
        String finishCategory
    ) { }

    public record TokenUsage(
        Integer promptTokens,
        Integer completionTokens,
        Integer totalTokens
    ) { }
}
```

DTO trên giữ những thông tin cần cho client: nội dung được sinh, model đã xử lý, ID để truy vết và token usage nếu provider cung cấp. `finishReason` giữ tên thô của provider; `finishCategory` là nhóm chuẩn hóa của Spring AI. Hai trường usage có thể là `null` khi không có dữ liệu. Nếu API nghiệp vụ không cần usage hoặc model name, hãy bỏ chúng khỏi DTO để giữ hợp đồng nhỏ gọn.

### 10.1. Viết mapper từ ChatResponse

Mapper là nơi chuyển đổi kiểu của Spring AI sang kiểu của ứng dụng. Có thể ánh xạ từng generation và giữ danh sách rỗng nếu model không trả kết quả:

```java
import java.util.List;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

public final class AiReplyMapper {

    private AiReplyMapper() { }

    public static AiReply from(ChatResponse response) {
        var responseMetadata = response.getMetadata();

        List<AiReply.GenerationReply> generations = response.getResults()
            .stream()
            .map(AiReplyMapper::mapGeneration)
            .toList();

        var usage = responseMetadata.getUsage();
        AiReply.TokenUsage tokenUsage = usage == null
            ? null
            : new AiReply.TokenUsage(
                usage.getPromptTokens(),
                usage.getCompletionTokens(),
                usage.getTotalTokens()
            );

        return new AiReply(
            responseMetadata.getId(),
            responseMetadata.getModel(),
            generations,
            tokenUsage
        );
    }

    private static AiReply.GenerationReply mapGeneration(Generation generation) {
        var metadata = generation.getMetadata();
        String finishReason = metadata == null
            ? null
            : metadata.getFinishReason();
        String finishCategory = metadata == null
                || metadata.getFinishReasonCategory() == null
            ? null
            : metadata.getFinishReasonCategory().name();

        return new AiReply.GenerationReply(
            generation.getOutput().getText(),
            finishReason,
            finishCategory
        );
    }
}
```

`finishCategory` được chuyển thành chuỗi để DTO không cần phụ thuộc enum của Spring AI. Tương tự, DTO chỉ giữ ba số token chuẩn thay vì đưa `Usage` hoặc `getNativeUsage()` của provider ra ngoài. Nhờ vậy, ứng dụng có thể đổi provider mà không phải thay đổi JSON contract chỉ vì SDK bên dưới thay đổi.

Nếu API chỉ chấp nhận một kết quả, mapper có thể dùng `response.getResult()` và áp dụng chính sách khi kết quả vắng mặt. Nếu API hỗ trợ nhiều lựa chọn, giữ `getResults()` như ví dụ. Quyết định này là một phần của thiết kế API nghiệp vụ, không nên để phụ thuộc ngẫu nhiên vào thứ tự response của provider.

### 10.2. Dùng DTO trong service và controller

Service gọi model, sau đó chuyển response ngay tại ranh giới ứng dụng:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.stereotype.Service;

@Service
public class AssistantService {

    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public AiReply answer(String question) {
        ChatResponse response = chatClient.prompt()
            .user(question)
            .call()
            .chatResponse();

        return AiReplyMapper.from(response);
    }
}
```

Controller chỉ trả kiểu dữ liệu của ứng dụng:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/assistant")
public class AssistantController {

    private final AssistantService assistantService;

    public AssistantController(AssistantService assistantService) {
        this.assistantService = assistantService;
    }

    @PostMapping
    public AiReply answer(@RequestBody AskRequest request) {
        return assistantService.answer(request.question());
    }

    public record AskRequest(String question) { }
}
```

Kết quả JSON trả về có cấu trúc do ứng dụng định nghĩa. Client không cần biết `Generation`, `ChatResponseMetadata` hay lớp options của provider là gì.

### 10.3. Chọn metadata nào được đưa vào DTO?

Không phải metadata nào cũng cần xuất hiện trong response HTTP. Hãy chọn theo mục đích:

| Dữ liệu | Có nên đưa vào DTO công khai? | Lý do |
|---|---|---|
| Text đã được kiểm tra | Có, nếu đây là nội dung nghiệp vụ cần trả | Là kết quả chính mà client sử dụng |
| Finish category | Có thể | Giúp client phân biệt hoàn tất, bị cắt, cần tool hoặc bị lọc |
| Response ID | Có thể | Hữu ích khi client cần gửi mã tham chiếu để hỗ trợ điều tra |
| Model name | Tùy chính sách | Có ích cho debug, nhưng có thể không muốn công khai chi tiết provider |
| Token usage | Tùy nghiệp vụ | Phù hợp cho dashboard/quota; không phải API nào cũng cần lộ |
| Rate limit headers/metadata | Thường chỉ dùng nội bộ | Quota của provider không nhất thiết là quota của người dùng ứng dụng |
| Native provider usage | Thường không | Gắn DTO với SDK và schema riêng của provider |
| Prompt/completion đầy đủ | Không mặc định | Có thể chứa dữ liệu cá nhân hoặc nội dung nội bộ |

DTO nên thể hiện hợp đồng mà client được phép dựa vào. Metadata chỉ phục vụ chẩn đoán nội bộ có thể được ghi vào log có kiểm soát hoặc trace thay vì gửi ra API.

### 10.4. Ánh xạ trạng thái trước khi dùng kết quả

Mapper có thể chuyển `FinishReasonCategory` sang enum nghiệp vụ riêng, ví dụ `COMPLETED`, `INCOMPLETE`, `ACTION_REQUIRED` hoặc `BLOCKED`. Không nên trả trực tiếp enum của Spring AI nếu muốn giữ API độc lập với framework.

Trước khi trả kết quả cho client hoặc lưu dữ liệu, service cần quyết định:

- `COMPLETED`: có thể tiếp tục kiểm tra nội dung và trả kết quả.
- `TRUNCATED`: thông báo nội dung chưa hoàn chỉnh hoặc yêu cầu xử lý tiếp.
- `TOOL_CALL`: chuyển sang luồng tool calling đã đăng ký và kiểm tra quyền.
- `FILTERED`: áp dụng chính sách từ chối hoặc thông báo phù hợp.
- `OTHER`/`UNSPECIFIED`: xử lý theo chính sách mặc định và giữ raw reason để chẩn đoán.

Việc ánh xạ trạng thái không thay thế validation nội dung. Ngay cả khi model báo hoàn tất, ứng dụng vẫn phải kiểm tra schema, quyền truy cập và quy tắc nghiệp vụ trước khi thực thi hành động.

## 11. Ví dụ service ghi nhận metadata an toàn

Ví dụ sau chỉ minh họa cách ghi nhận metadata trong một service. Nếu method này phục vụ API công khai, hãy trả `AiReply` qua mapper ở phần trước thay vì trả chuỗi `String`:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.stereotype.Service;

@Service
public class AnswerService {

    private static final Logger log =
        LoggerFactory.getLogger(AnswerService.class);

    private final ChatClient chatClient;

    public AnswerService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        ChatResponse response = chatClient.prompt()
            .user(question)
            .call()
            .chatResponse();

        var responseMetadata = response.getMetadata();
        log.info(
            "AI response id={}, model={}",
            responseMetadata.getId(),
            responseMetadata.getModel()
        );

        var usage = responseMetadata.getUsage();
        if (usage != null) {
            log.info(
                "AI tokens: input={}, output={}, total={}",
                usage.getPromptTokens(),
                usage.getCompletionTokens(),
                usage.getTotalTokens()
            );
        }

        for (Generation generation : response.getResults()) {
            var generationMetadata = generation.getMetadata();
            if (generationMetadata != null) {
                log.info(
                    "AI finish: raw={}, category={}",
                    generationMetadata.getFinishReason(),
                    generationMetadata.getFinishReasonCategory()
                );
            }
        }

        Generation first = response.getResult();
        if (first == null) {
            throw new IllegalStateException(
                "Model không trả về generation nào");
        }

        return first.getOutput().getText();
    }
}
```

Ví dụ chỉ ghi metadata vận hành và không ghi prompt/response text. Ứng dụng thực tế có thể chuyển các trường này vào metrics hoặc tracing thay vì log từng request, tùy lưu lượng và yêu cầu quan sát.

## 12. Kiểm thử mapper và metadata

Có thể kiểm thử mapper và logic metadata bằng mock response, không cần gọi model thật. Nên bao phủ các trường hợp:

- Response có usage đầy đủ.
- Provider không trả usage hoặc chỉ trả một phần token count.
- Rate limit là `EmptyRateLimit`, tránh hiểu nhầm quota bằng 0.
- Response có nhiều generation với finish category khác nhau.
- Generation bị `TRUNCATED`, `FILTERED` hoặc `TOOL_CALL` được xử lý theo chính sách.
- Tool-calling flow có usage tổng hợp qua nhiều lần gọi model.
- Provider native usage không có sau khi response đã được tổng hợp nhiều bước.
- Mapper chuyển đúng text, model, response ID, usage và finish category vào DTO.
- Response có nhiều generation được ánh xạ đủ số phần tử và đúng thứ tự.
- Response không có generation tạo danh sách rỗng hoặc đi vào nhánh xử lý lỗi theo hợp đồng ứng dụng.
- Trường metadata thiếu không làm mapper ném lỗi ngoài dự kiến.

Với integration test, có thể gọi provider trong môi trường riêng để xác minh mapping metadata. Không nên khẳng định mọi provider đều trả đầy đủ usage, rate limit hoặc finish reason; kiểm thử cần chấp nhận trường không được hỗ trợ.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Không đọc được token usage | Provider không trả usage hoặc integration không ánh xạ | Kiểm tra support matrix và xử lý trường thiếu |
| Rate limit hiển thị 0 | `getRateLimit()` trả `EmptyRateLimit` | Kiểm tra kiểu dữ liệu trước khi hiểu giá trị quota |
| Câu trả lời rỗng dù request không lỗi | Generation có thể bị filter/refusal hoặc không có text | Kiểm tra finish category và message parts |
| Nội dung bị cắt | Finish category là `TRUNCATED` hoặc chạm giới hạn token | Tăng giới hạn nếu phù hợp hoặc chia nhỏ tác vụ |
| Model yêu cầu tool nhưng ứng dụng chỉ hiển thị text | Finish category là `TOOL_CALL` | Chuyển sang luồng tool calling có kiểm tra quyền |
| Chi phí tính không khớp | Dùng sai model, giá cũ hoặc bỏ qua cache/modality | Dùng response model và usage chi tiết, cập nhật bảng giá |
| Native usage không có trong luồng nhiều bước | Usage đã được tổng hợp từ nhiều model call | Đọc native usage từ từng lần gọi riêng nếu cần |
| Log chứa dữ liệu nhạy cảm | Bật log prompt/completion hoặc ghi toàn bộ response | Tắt log nội dung, che dữ liệu và giới hạn quyền truy cập |
| API công khai phụ thuộc class Spring AI | Controller trả thẳng `ChatResponse` hoặc `Generation` | Ánh xạ sang DTO do ứng dụng quản lý |
| Client không biết kết quả đã bị cắt | DTO chỉ có text, bỏ finish category | Ánh xạ trạng thái hoàn tất theo hợp đồng API |

## 14. Tự kiểm tra kiến thức

1. Phân biệt `ChatResponseMetadata` và `ChatGenerationMetadata`.
2. `Usage` cung cấp những số liệu token nào? Vì sao không nên mặc định trường thiếu bằng 0?
3. `RateLimit` có thể cung cấp thông tin nào và `EmptyRateLimit` có ý nghĩa gì?
4. Phân biệt raw finish reason và `FinishReasonCategory`.
5. Khi nào `getUsage()` có thể là usage cộng dồn của nhiều lần gọi model?
6. Vì sao `getNativeUsage()` có thể không còn sau một tool-calling flow?
7. Những thông tin nào nên đưa vào metrics, traces hoặc log để theo dõi model?
8. Vì sao prompt và completion không nên được log mặc định trong môi trường thật?
9. Vì sao controller nên trả DTO của ứng dụng thay vì trả trực tiếp `ChatResponse`?
10. Khi response chứa nhiều `Generation`, mapper nên chọn một kết quả hay giữ tất cả? Quyết định này ảnh hưởng API ra sao?

## Kết luận

`ChatResponse` là cấu trúc phản hồi ở tầng Spring AI; DTO là hợp đồng phản hồi của ứng dụng. Hãy ánh xạ `Generation`, nội dung, finish reason và những metadata thực sự cần thiết sang DTO riêng. `ChatResponseMetadata` hỗ trợ theo dõi model, response ID, usage và rate limit; `ChatGenerationMetadata` giúp xác định từng kết quả đã hoàn tất, bị cắt, yêu cầu tool hay bị lọc. Giữ ranh giới DTO rõ ràng giúp API ổn định khi thay provider, đồng thời cho phép ứng dụng kiểm tra dữ liệu và trạng thái trước khi trả kết quả.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI 2.1.0 – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1.0 – ChatClient Responses](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI API – ChatResponseMetadata](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/ChatResponseMetadata.html)
- [Spring AI API – ChatResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
