# Đọc văn bản, metadata và nội dung của AssistantMessage

Sau khi gọi mô hình bằng Spring AI, phần văn bản do assistant tạo thường nằm trong `AssistantMessage` của một `Generation` thuộc `ChatResponse`. Ứng dụng có thể đọc nội dung bằng `getText()`, xem metadata gắn với message và kiểm tra các tool call nếu mô hình yêu cầu thực thi công cụ. Việc đọc đúng từng lớp giúp ứng dụng không nhầm văn bản trả lời với metadata của generation hoặc metadata tổng thể của lần gọi.

Trong `SPRING_AI_CORE`, `ChatModel` và `ChatClient` cung cấp các cách gọi mô hình ở mức trừu tượng khác nhau. Bài này tập trung vào cấu trúc phản hồi ở mức thấp, nơi `AssistantMessage` biểu diễn đầu ra của assistant. Các ví dụ dùng API phổ biến của Spring AI 1.x; một số kiểu metadata và chi tiết provider có thể thay đổi theo phiên bản.

## 1. AssistantMessage nằm ở đâu trong phản hồi?

Một lời gọi `ChatModel` thường trả về `ChatResponse`. Bên trong response có một hoặc nhiều `Generation`; mỗi generation chứa output message của assistant và metadata riêng của phương án sinh đó.

```mermaid
flowchart TD
    P[Prompt] --> M[ChatModel.call]
    M --> R[ChatResponse]
    R --> G[Generation]
    G --> A[AssistantMessage]
    A --> T[Text: getText]
    A --> MM[Message metadata]
    A --> TC[Tool calls nếu có]
    G --> GM[Generation metadata]
    R --> RM[ChatResponse metadata]
```

Các lớp có trách nhiệm khác nhau:

| Thành phần | Nội dung chính | Ví dụ thông tin |
|---|---|---|
| `ChatResponse` | Phản hồi tổng thể của lần gọi model | Danh sách generation, metadata chung |
| `Generation` | Một phương án sinh cụ thể | Output message và finish reason nếu provider trả về |
| `AssistantMessage` | Message do assistant tạo | Văn bản, metadata message, tool call |
| `ToolCall` | Một yêu cầu gọi công cụ nằm trong assistant message | ID, tên tool và đối số |

Trong trường hợp thông thường, ứng dụng lấy generation đầu tiên bằng `response.getResult()` rồi đọc `generation.getOutput()` để nhận `AssistantMessage`. Nếu cần nhiều phương án, hãy duyệt `response.getResults()` thay vì giả định luôn chỉ có một generation.

## 2. Đọc văn bản bằng getText()

`AssistantMessage` triển khai `Message` và cung cấp nội dung dạng văn bản qua `getText()`. Ví dụ:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class AssistantTextService {

    private final ChatModel chatModel;

    public AssistantTextService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String ask(String question) {
        ChatResponse response = chatModel.call(new Prompt(question));

        if (response == null || response.getResults().isEmpty()) {
            throw new IllegalStateException("Model returned no generation");
        }

        Generation generation = response.getResult();
        AssistantMessage assistantMessage = generation.getOutput();

        if (assistantMessage == null) {
            throw new IllegalStateException("Generation has no assistant message");
        }

        String text = assistantMessage.getText();
        if (text == null || text.isBlank()) {
            throw new IllegalStateException("Assistant message has no text content");
        }

        return text;
    }
}
```

Luồng đọc dữ liệu là `ChatResponse` → `Generation` → `AssistantMessage` → `getText()`. Việc kiểm tra response và generation trước khi truy cập giúp tránh lỗi null hoặc danh sách rỗng. Trong ứng dụng thật, nên chuyển các tình huống không có nội dung thành lỗi nghiệp vụ hoặc kết quả có trạng thái rõ ràng.

Không nên mặc định mọi assistant message đều chứa văn bản hiển thị cho người dùng. Khi mô hình yêu cầu gọi tool, nội dung text có thể rỗng hoặc chỉ chứa phần giải thích phụ; thông tin quan trọng lúc đó nằm trong danh sách tool call. Với tác vụ đa phương thức hoặc định dạng đặc thù, cần kiểm tra representation và metadata mà provider trả về.

## 3. Phân biệt message metadata, generation metadata và response metadata

Spring AI có thể gắn metadata ở nhiều cấp. Cần đọc đúng cấp dữ liệu cần quan sát:

| Cấp | Nơi truy cập | Mục đích |
|---|---|---|
| Message | `assistantMessage.getMetadata()` | Thuộc tính gắn với message assistant; có thể chứa thông tin tùy provider |
| Generation | `generation.getMetadata()` | Metadata của một phương án sinh, ví dụ finish reason hoặc thông tin liên quan |
| Response | `response.getMetadata()` | Metadata tổng thể của lần gọi, ví dụ model, token usage hoặc thông tin giới hạn nếu provider cung cấp |

Không nên coi ba nhóm metadata này là một map duy nhất. Một trường chỉ có ở cấp response không nhất thiết xuất hiện trong `AssistantMessage`; finish reason của một generation cũng không nhất thiết là thuộc tính message.

Ví dụ lấy message metadata:

```java
import java.util.Map;

AssistantMessage assistantMessage = response.getResult().getOutput();
Map<String, Object> messageMetadata = assistantMessage.getMetadata();

Object providerValue = messageMetadata.get("provider_specific_field");
```

`messageMetadata` là map dữ liệu, trong đó key và kiểu value có thể phụ thuộc provider. Không ép kiểu tùy tiện khi chưa kiểm tra kiểu dữ liệu thực tế; cũng không giả định một key riêng của provider luôn tồn tại khi đổi model hoặc adapter.

Với metadata generation và response, API cụ thể có thể cung cấp các accessor có kiểu như finish reason, usage, model hoặc rate limit. Hãy đọc theo kiểu metadata của phiên bản Spring AI đang dùng và xử lý trường không có giá trị. Không dùng metadata chỉ để hiển thị nếu chưa xác minh nó có ý nghĩa giống nhau giữa các provider.

## 4. Đọc tool call từ AssistantMessage

Một `AssistantMessage` có thể mang tool call khi mô hình yêu cầu ứng dụng thực hiện một công cụ. Tool call không phải kết quả cuối cùng và cũng không phải văn bản mà người dùng nhất thiết cần nhìn thấy.

Trong Spring AI 1.x, `AssistantMessage` cung cấp danh sách `ToolCall`. Mỗi phần tử thường có các trường:

- `id`: mã định danh của lần gọi công cụ.
- `type`: loại yêu cầu tool theo giao thức/provider.
- `name`: tên tool mà mô hình yêu cầu.
- `arguments`: đối số do mô hình tạo, thường ở dạng JSON string.

Ví dụ đọc danh sách tool call:

```java
import org.springframework.ai.chat.messages.AssistantMessage;

AssistantMessage assistantMessage = response.getResult().getOutput();

for (AssistantMessage.ToolCall toolCall : assistantMessage.getToolCalls()) {
    String callId = toolCall.id();
    String toolName = toolCall.name();
    String argumentsJson = toolCall.arguments();

    // Ghi nhận metadata đã được làm sạch hoặc chuyển cho bộ điều phối.
}
```

Tên accessor và cấu trúc `ToolCall` có thể khác giữa các major version. Dùng đúng API của phiên bản Spring AI đang khai báo trong dự án.

Không thực thi trực tiếp tên tool hoặc đối số do model tạo mà không kiểm tra. Backend phải ánh xạ tên tool vào danh sách callback được phép, parse và validate đối số, xác thực danh tính người dùng, kiểm tra quyền trên tài nguyên và giới hạn dữ liệu trả về. Tool calling được điều phối riêng; `getText()` không tự thực thi công cụ.

## 5. Đọc nhiều Generation

Một response có thể chứa nhiều generation tùy cấu hình và provider. Mỗi generation là một phương án đầu ra riêng, không phải một phần văn bản nối tiếp nhau.

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.Generation;

for (Generation generation : response.getResults()) {
    AssistantMessage message = generation.getOutput();
    if (message == null) {
        continue;
    }

    String candidate = message.getText();
    if (candidate != null && !candidate.isBlank()) {
        // Đánh giá hoặc lưu phương án này theo chính sách của ứng dụng.
    }
}
```

Nếu use case chỉ cần một câu trả lời, hãy xác định rõ generation nào được chọn. Trong trường hợp phổ biến, `getResult()` trả generation đầu tiên. Nếu muốn chọn theo điểm đánh giá riêng, cần có tiêu chí và dữ liệu hỗ trợ; không nên chọn phương án chỉ vì nó dài hơn hoặc có vẻ tự tin hơn.

## 6. Kiểm tra nội dung rỗng và lý do kết thúc

Văn bản rỗng không nhất thiết có nghĩa provider bị lỗi. Một số tình huống có thể gồm:

- Assistant message chỉ chứa tool call và không có phần text.
- Provider trả nội dung theo một representation khác hoặc một phần đa phương thức.
- Model bị dừng sớm, bị giới hạn token hoặc response không hoàn chỉnh.
- Adapter không ánh xạ được nội dung mà ứng dụng mong đợi.

Khi cần phân biệt các trường hợp này, hãy kiểm tra tool calls, generation metadata và response metadata thay vì chỉ nhìn vào `getText()`. Finish reason nếu được provider cung cấp có thể cho biết generation kết thúc bình thường, bị giới hạn token hoặc dừng vì một điều kiện khác. Tên và giá trị finish reason không nhất thiết đồng nhất giữa provider.

Một chiến lược xử lý đơn giản:

1. Kiểm tra `ChatResponse` có generation hay không.
2. Kiểm tra output message có tồn tại không.
3. Nếu text có nội dung, xử lý theo hợp đồng văn bản.
4. Nếu text rỗng nhưng có tool call, chuyển sang luồng điều phối tool.
5. Nếu không có text hoặc tool call, kiểm tra metadata và chuyển thành trạng thái lỗi/không có kết quả phù hợp.

Không nên tự tạo câu trả lời giả khi model không trả nội dung. Nếu sản phẩm cần fallback, hãy dùng một thông báo rõ ràng do ứng dụng kiểm soát.

## 7. Xử lý nội dung không phải văn bản

`getText()` chỉ là cách đọc phần văn bản của message. Với model hoặc provider hỗ trợ audio, image hay nội dung đa phương thức, representation đầu ra có thể chứa dữ liệu hoặc metadata riêng. Không giả định mọi đầu ra đều là một chuỗi văn bản thuần.

Khi tích hợp một khả năng đa phương thức:

- Kiểm tra API Spring AI và provider cho loại nội dung đầu ra đó.
- Xác định nội dung được trả dưới dạng message text, media, payload hoặc metadata riêng.
- Giữ nguyên MIME type và thông tin định dạng nếu cần chuyển tiếp dữ liệu.
- Kiểm tra kích thước, quyền truy cập và cách lưu trữ trước khi ghi media ra hệ thống.
- Không ghi payload nhị phân, nội dung audio hoặc dữ liệu nhạy cảm vào log thông thường.

Khả năng và API cụ thể phụ thuộc model/provider. Nếu adapter chỉ trả về text trong cấu hình đang dùng, ứng dụng không thể suy ra rằng model đã tạo ra một media object chỉ từ nội dung text.

## 8. Tạo đối tượng kết quả nghiệp vụ từ AssistantMessage

Không nên để controller phụ thuộc trực tiếp vào toàn bộ cấu trúc nội bộ của Spring AI. Có thể chuyển những trường cần thiết sang DTO riêng của ứng dụng:

```java
public record AssistantReply(
    String text,
    boolean hasToolCalls,
    int toolCallCount
) {
}
```

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.stereotype.Component;

@Component
public class AssistantReplyMapper {

    public AssistantReply toReply(ChatResponse response) {
        if (response == null || response.getResults().isEmpty()) {
            throw new IllegalArgumentException("ChatResponse has no generation");
        }

        AssistantMessage message = response.getResult().getOutput();
        if (message == null) {
            throw new IllegalArgumentException("Generation has no output message");
        }

        String text = message.getText();
        int toolCallCount = message.getToolCalls().size();

        return new AssistantReply(
            text == null ? "" : text,
            toolCallCount > 0,
            toolCallCount
        );
    }
}
```

DTO chỉ nên chứa trường mà API sản phẩm thực sự cần. Không trả message metadata nội bộ, raw tool arguments hoặc thông tin provider cho client bên ngoài nếu không có lý do nghiệp vụ và kiểm soát bảo mật.

## 9. Quan sát và ghi log an toàn

Metadata giúp theo dõi hành vi model, nhưng nội dung message có thể chứa dữ liệu người dùng. Nên tách telemetry kỹ thuật khỏi log nội dung:

| Có thể ghi khi phù hợp | Cần hạn chế hoặc che dữ liệu |
|---|---|
| Provider và model ID | Toàn bộ prompt và câu trả lời |
| Thời gian gọi và trạng thái | Dữ liệu cá nhân, thông tin đơn hàng |
| Token usage nếu có | Raw tool arguments và tool result |
| Finish reason nếu có | API key, token và header xác thực |
| Correlation ID và số lượng tool call | Audio/image payload hoặc dữ liệu nhị phân |

Nếu cần lưu nội dung để điều tra, hãy xác định mục đích, quyền truy cập, thời hạn lưu và cơ chế redaction. Không đưa message metadata chưa được kiểm tra vào log vì một số provider có thể gắn dữ liệu tùy chỉnh không phù hợp để công khai.

## 10. Kiểm thử cách đọc AssistantMessage

Nên kiểm thử các trường hợp độc lập mà ứng dụng có thể xử lý xác định:

1. Response có một generation và assistant text hợp lệ.
2. Response không có generation.
3. Generation không có output message.
4. Assistant text rỗng nhưng có tool call.
5. Assistant text và tool call cùng tồn tại nếu provider hỗ trợ trường hợp đó.
6. Có nhiều generation và ứng dụng chọn đúng phương án theo chính sách.
7. Message metadata thiếu key hoặc chứa kiểu dữ liệu khác dự kiến.
8. Finish reason hoặc usage không được provider cung cấp.

Trong unit test, có thể tạo `AssistantMessage` và response giả để kiểm tra mapper/service mà không cần gọi model thật. Integration test với provider thật nên được tách riêng vì đầu ra có thể không tất định và metadata có thể khác nhau theo model.

Không nên kiểm thử bằng cách yêu cầu một chuỗi văn bản sinh tự do luôn giống hệt. Hãy kiểm tra hợp đồng: có nội dung, đúng định dạng, tool call được xử lý theo quy trình và metadata tùy chọn không làm hỏng luồng nghiệp vụ.

## 11. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `getText()` trả rỗng | Message có tool call hoặc provider không trả text | Kiểm tra tool calls và metadata trước khi kết luận lỗi |
| Không tìm thấy usage trong message metadata | Usage thuộc metadata cấp response | Đọc metadata ở đúng cấp của response |
| Không có finish reason | Provider không trả hoặc adapter không ánh xạ trường đó | Xử lý metadata là tùy chọn và không phụ thuộc vào nó |
| Có nhiều generation nhưng chỉ đọc một | Code dùng `getResult()` | Duyệt `getResults()` nếu use case cần nhiều phương án |
| Tool arguments không parse được | Model trả JSON sai định dạng hoặc schema chưa rõ | Parse an toàn, validate và phản hồi lỗi có giới hạn |
| Log làm lộ dữ liệu | Ghi toàn bộ text, metadata hoặc tool result | Redact và chỉ ghi telemetry cần thiết |

## 12. Quy trình đọc phản hồi

1. Gọi `ChatModel` và nhận `ChatResponse`.
2. Kiểm tra danh sách generation và chọn phương án theo chính sách.
3. Lấy `AssistantMessage` từ `Generation.getOutput()`.
4. Đọc `getText()` nếu use case cần nội dung văn bản.
5. Kiểm tra `getToolCalls()` nếu mô hình yêu cầu gọi công cụ.
6. Đọc message metadata, generation metadata và response metadata ở đúng cấp.
7. Xác thực nội dung và chuyển đổi sang DTO nghiệp vụ.
8. Ghi telemetry an toàn, không làm lộ dữ liệu nhạy cảm.

`AssistantMessage` là message đầu ra của assistant, nhưng không phải lúc nào cũng chỉ là một đoạn văn bản. Đọc `getText()`, metadata và tool calls theo đúng cấu trúc giúp ứng dụng xử lý cả phản hồi văn bản lẫn các luồng có công cụ, đồng thời giữ được khả năng quan sát và kiểm soát dữ liệu trong tích hợp Spring AI.
