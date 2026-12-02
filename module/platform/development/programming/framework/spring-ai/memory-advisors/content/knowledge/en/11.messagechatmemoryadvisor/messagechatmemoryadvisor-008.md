# Giới hạn lưu kết quả khi mô hình lỗi hoặc không có nội dung

> **Chương:** MessageChatMemoryAdvisor  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Phạm vi:** Quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; chú trọng cửa sổ message, quyền riêng tư, chi phí, bộ nhớ ngữ nghĩa `VectorStore` và tính nhất quán.  
> **Nhánh API thực hành:** Spring AI **2.0.x** với Java 17+. Spring AI 2.1.x đã đánh dấu các API chat memory truyền thống là deprecated; xem cuối bài.

## 1. Một câu hỏi không nhất thiết có câu trả lời

Trong trường hợp bình thường, một lượt hội thoại được lưu thành hai thông điệp có vai trò rõ ràng:

```text
USER:      "MessageChatMemoryAdvisor dùng để làm gì?"
ASSISTANT: "Nó nạp và cập nhật lịch sử hội thoại."
```

Nhưng một yêu cầu tới mô hình có thể **timeout**, bị giới hạn tốc độ, trả HTTP 500, bị lọc bởi chính sách, ngắt luồng streaming hoặc trả về kết quả không có nội dung hữu ích. Nếu cứ coi mỗi lần gọi `ChatClient` là một lượt hoàn thành, kho memory có thể chứa **USER không có ASSISTANT tương ứng**, hoặc có `AssistantMessage` với text trống.

Hậu quả có thể là:

- Lượt tiếp theo nhìn thấy câu hỏi chưa được trả lời và mô hình hiểu nhầm trạng thái của cuộc hội thoại.
- `MessageWindowChatMemory` mất chỗ cho một câu hỏi thất bại, làm rơi những lượt cũ.
- Một số model provider từ chối message có cấu trúc không hợp lệ hoặc nội dung rỗng.
- Việc retry lặp lại cùng câu hỏi làm memory dài hơn, tăng token và chi phí.
- Ứng dụng báo thành công cho người dùng dù dữ liệu chưa lưu được hoặc câu trả lời không có nội dung.

**Mục tiêu của bài:** xác định chính xác `MessageChatMemoryAdvisor` đã lưu gì tại từng bước; chọn chính sách ghi memory phù hợp, kiểm tra lỗi và response rỗng; đồng thời kiểm soát retry, streaming, quyền riêng tư và đồng thời ghi.

## 2. Vòng đời của MessageChatMemoryAdvisor trong Spring AI 2.0.x

`MessageChatMemoryAdvisor` lấy conversation ID qua tham số `ChatMemory.CONVERSATION_ID` của Advisor context. Không có ID mặc định:

```java
String answer = chatClient.prompt()
        .user("Lần trước tôi học chủ đề gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Hai phần của Advisor cần phân biệt:

1. **`before()`:** đọc memory của conversation, ghép với prompt, rồi **ghi USER hiện tại vào `ChatMemory` trước khi gọi model**.
2. **`after()`:** khi chuỗi Advisor trả về `ChatClientResponse` bình thường, lấy các output từ `ChatResponse.getResults()` và đưa vào `ChatMemory`.

```mermaid
sequenceDiagram
    participant Service as Application service
    participant Advisor as MessageChatMemoryAdvisor
    participant Memory as ChatMemory
    participant Model as ChatModel
    Service->>Advisor: Request + conversationId
    Advisor->>Memory: get(conversationId)
    Memory-->>Advisor: message window hiện tại
    Advisor->>Memory: add(USER)
    Advisor->>Model: Prompt gồm history + USER
    alt Model trả response
        Model-->>Advisor: ChatResponse
        Advisor->>Memory: add(ASSISTANT outputs)
        Advisor-->>Service: ChatClientResponse
    else Model ném exception
        Model--xAdvisor: Exception
        Advisor--xService: Propagate error
        Note over Memory: USER có thể đã được ghi
    end
```

**Điểm mấu chốt:** lưu USER và lưu ASSISTANT **không phải một transaction nghiệp vụ duy nhất**. Lỗi ở bước model xảy ra *sau khi* `before()` đã ghi USER, nên không được mặc định memory tự rollback.

### 2.1. Pseudocode của hai bước

Đây là **mô tả giản lược của luồng xử lý**, không phải mã nguồn nguyên vẹn hay một API để sao chép:

```java
// before()
String id = getConversationId(request.context());
List<Message> old = chatMemory.get(id);
ChatClientRequest enriched = mergePromptWithHistory(request, old);
Message user = enriched.prompt().getLastUserOrToolResponseMessage();
chatMemory.add(id, user); // Trước model
return enriched;

// after()
List<Message> assistantOutputs = List.of();
if (response.chatResponse() != null) {
    assistantOutputs = response.chatResponse().getResults().stream()
            .map(g -> (Message) g.getOutput())
            .toList();
}
chatMemory.add(getConversationId(response.context()), assistantOutputs);
return response;
```

Với `MessageWindowChatMemory`, `add(id, List.of())` không thêm một assistant mới nhưng vẫn có thể đọc và lưu lại snapshot. **Khác biệt quan trọng:** nếu một generation thực sự chứa `AssistantMessage("")`, Advisor có thể đưa chính message rỗng đó vào memory vì đoạn `after()` không có bộ lọc `getText().isBlank()`.

## 3. Bảng hành vi: model lỗi, thiếu response và text rỗng

Giả sử conversation ID hợp lệ và `before()` đã ghi USER thành công:

| Trường hợp | `after()` có chạy? | Trạng thái có thể còn trong memory | Chính sách cần xem xét |
| --- | --- | --- | --- |
| Model trả assistant text hợp lệ | Có | USER và ASSISTANT | Công nhận lượt thành công |
| Model ném exception trong `ChatModel.call` | Thường không | USER chưa có assistant | Đánh dấu `FAILED`, cân nhắc retry |
| HTTP 429, 5xx hoặc timeout thành exception | Thường không | USER chưa có assistant | Backoff, idempotency, giới hạn chi phí |
| Wrapper `ChatClientResponse` có `chatResponse() == null` | Có nếu chain trả wrapper bình thường | Thêm danh sách output rỗng | Đánh dấu `NO_RESPONSE` |
| `ChatResponse.getResults()` rỗng | Có nếu chain trả response | Không có assistant mới | Không báo “đã trả lời” |
| `AssistantMessage` tồn tại nhưng `getText()` trống | Có nếu không lỗi khác | **Có thể lưu assistant rỗng** | Kiểm tra theo loại payload |
| Nhiều generations, một output rỗng | Có | Có thể lưu nhiều output, gồm cả output rỗng | Kiểm soát candidate được chấp nhận |
| Assistant là tool call hoặc media không có text | Phụ thuộc tool flow | Payload có thể có ý nghĩa dù text rỗng | Đừng gạt bỏ tất cả theo text |
| Stream bị lỗi hoặc client hủy | Không được giả định có `after()` hoàn chỉnh | USER có thể đã lưu, ASSISTANT tùy diễn tiến luồng | Kiểm tra cancel/error/complete |
| Thiếu conversation ID ngay đầu `before()` | Không | Thông thường chưa thêm USER | Truyền ID trong từng request |

Ba trường hợp sau **không đồng nhất**:

- **Không có `ChatResponse`**: hoàn toàn chưa có kết quả chat từ chain.
- **Có response nhưng `getResults()` rỗng**: không có generation để chuyển thành assistant.
- **Có generation nhưng assistant text rỗng**: đối tượng `AssistantMessage` vẫn tồn tại và có thể đã được lưu.

Do vậy, `.call().content()` trả `null` hoặc chuỗi rỗng **không chứng minh** trong repository không có assistant message. Muốn biết chính xác, kiểm tra `ChatResponse` và nội dung thực tế trong `ChatMemoryRepository`.

## 4. Lỗi có thể xảy ra trước hoặc sau khi model chạy

| Vị trí lỗi | Ví dụ | Trạng thái có thể xảy ra |
| --- | --- | --- |
| `getConversationId` | Tham số thiếu/null | Từ chối trước khi lưu USER |
| `chatMemory.get` | DB/Redis không sẵn sàng | Chưa ghi USER; model chưa gọi |
| `chatMemory.add(id, USER)` | Repository ghi lỗi | Model có thể chưa gọi; không chắc DB đã commit nếu lỗi mạng |
| `ChatModel.call` | Timeout, lỗi provider | USER đã ghi nếu `before` hoàn tất |
| `chatMemory.add(id, ASSISTANT)` | Repository lỗi ở `after` | Model đã tạo response, nhưng lưu câu trả lời không thành công |
| HTTP connection đến client bị cắt | Response gửi ra chậm, mạng mất | Model và memory có thể đã hoàn tất dù phía client thấy lỗi |

**Lỗi ở HTTP client không đồng nghĩa model chưa chạy**, vì lỗi có thể đến *sau* khi nhà cung cấp đã xử lý và tính phí. Nếu retry, phải có khóa idempotency của lượt riêng với conversation ID.

## 5. ChatClient với Advisor mặc định: điều gì được bảo đảm?

Một cấu hình Spring Boot điển hình:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryAdvisorConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder.defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Với client này, bạn có thể kiểm tra text trước khi đưa tới UI:

```java
try {
    String text = chatClient.prompt()
            .user("Hãy giải thích Memory Advisor.")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();

    if (text == null || text.isBlank()) {
        // Phản hồi không đủ văn bản để hiển thị như câu trả lời.
        // KHÔNG có nghĩa là memory chưa ghi USER/ASSISTANT.
        System.out.println("Không có câu trả lời văn bản.");
    }
}
catch (RuntimeException error) {
    // Không log prompt hoặc dữ liệu cá nhân khi ghi nhận lỗi.
    System.out.println("Yêu cầu chưa hoàn tất.");
}
```

Việc kiểm tra `text.isBlank()` **sau `.call().content()` không chặn** thao tác lưu mà Advisor đã thực hiện. Do đó giải pháp này phù hợp để **kiểm soát kết quả hiển thị**, không phải chính sách “chỉ commit sau khi có câu trả lời hợp lệ”.

## 6. Chọn chính sách ghi memory trước khi viết xử lý lỗi

| Chính sách | Khi mô hình lỗi | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Giữ USER đã gửi** | USER có thể nằm trong active memory | Trợ lý biết người dùng từng hỏi gì | Có thể thiếu assistant và gây eviction sớm |
| **Chỉ commit lượt hoàn tất** | Không thêm USER/ASSISTANT mới | Memory giữ các lượt thành công | Cần tự quản lý luồng ghi và concurrency |
| **Lưu trạng thái lượt riêng** | Event `FAILED` hoặc `EMPTY` trong kho audit | Theo dõi retry và giải thích lỗi cho UI | Không phải prompt memory; cần retention/phân quyền |
| **Trả lỗi nghiệp vụ không lưu thành lời assistant** | UI hiển thị mã lỗi và nút thử lại | Không khiến mô hình hiểu lỗi hạ tầng là câu trả lời | Phải quyết định có giữ USER trong memory không |

Nên tách **active memory** khỏi **full chat history/event log**. Event log có thể chứa `requestId`, trạng thái `PENDING / SUCCEEDED / FAILED / EMPTY / CANCELLED` và thời điểm xử lý theo chính sách, còn `ChatMemory` chỉ chứa message được phép dùng làm ngữ cảnh.

Không lưu lỗi dạng “HTTP 503” thành `AssistantMessage` như thể đó là phát ngôn của model. Cũng không xóa toàn bộ history chỉ vì một request lỗi.

## 7. Ví dụ: chỉ commit cặp USER/ASSISTANT khi đã có văn bản hợp lệ

Đối với **chat text-only không gọi tool**, nếu yêu cầu nghiệp vụ là không thêm lượt thất bại vào memory, có thể gọi `ChatModel` trực tiếp rồi tự lưu hai message **sau khi** response vượt kiểm tra. **Không gắn `MessageChatMemoryAdvisor` vào luồng này**, vì Advisor sẽ ghi USER trước model.

```java
package com.example.memory;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

public final class SuccessfulTurnService {

    private final ChatModel chatModel;
    private final ChatMemory memory;

    public SuccessfulTurnService(ChatModel chatModel, ChatMemory memory) {
        this.chatModel = Objects.requireNonNull(chatModel);
        this.memory = Objects.requireNonNull(memory);
    }

    public String ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("Conversation ID required");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        List<Message> prompt = new ArrayList<>(memory.get(conversationId));
        UserMessage user = new UserMessage(question);
        prompt.add(user);

        // Exception từ model -> không gọi memory.add trong method này.
        ChatResponse response = chatModel.call(new Prompt(prompt));
        Generation first = response == null ? null : response.getResult();
        AssistantMessage assistant =
                first == null ? null : first.getOutput();

        // Chỉ chấp nhận đúng một câu trả lời TEXT không có tool/media.
        if (assistant == null
                || assistant.getText() == null
                || assistant.getText().isBlank()
                || assistant.hasToolCalls()
                || !assistant.getMedia().isEmpty()) {
            throw new IllegalStateException(
                    "No complete text response to persist");
        }

        memory.add(conversationId, List.of(user, assistant));
        return assistant.getText();
    }
}
```

**Giới hạn của ví dụ:**

1. Nếu model ném exception hoặc trả kết quả thiếu text hợp lệ, method chưa gọi `memory.add` cho lượt mới.
2. Hai message được gửi trong **một lời gọi logic** `memory.add(id, List.of(user, assistant))`, tránh mẫu ghi USER trước, rồi ghi ASSISTANT sau.
3. Điều này **chưa** tạo transaction nguyên tử giữa nhiều request. `MessageWindowChatMemory` vẫn phải đọc–ghép–cắt–lưu; hai request đồng thời cùng ID có thể lost update.
4. Đoạn code chỉ dành cho câu trả lời **text-only**; nó cố ý từ chối output có tool calls hoặc media vì những loại đó cần workflow/repository hỗ trợ payload cấu trúc.
5. Khi chuyển từ `ChatClient` sang `ChatModel` trực tiếp, bạn không còn tự động có tất cả Advisor, tool loop, RAG, prompt options hoặc cơ chế streaming của client; muốn dùng chúng, phải xây lại một pipeline phù hợp.

Ở ứng dụng thật, trước `memory.get` cần kiểm tra conversation ID thuộc tenant/user đã xác thực. Cấu hình `maxMessages` phải đủ giữ các lượt quan trọng, nhưng cũng cần giám sát token và chi phí theo provider.

### Vì sao không rollback bằng clear()?

Đoạn sau **sai**:

```java
try {
    chatClient.prompt().user(question)
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
            .call().content();
}
catch (RuntimeException ex) {
    memory.clear(conversationId);  // SAI: xóa tất cả lượt cũ!
}
```

`clear(id)` xóa memory cả conversation, không phải một lượt. Hơn nữa, `before()` thêm USER có thể khiến `MessageWindowChatMemory` đã eviction các lượt cũ; việc xóa một USER cuối **không khôi phục** lịch sử cũ. Nếu nghiệp vụ cần rollback chính xác, phải có event version, transaction/locking và cơ chế khôi phục có kiểm soát. Không ghi lại một snapshot cũ lên repository nếu request khác có thể đã thêm dữ liệu mới.

## 8. Dữ liệu rỗng: hãy kiểm tra theo kiểu, không chỉ getText()

Một `ChatResponse` có thể thiếu generation, còn `AssistantMessage` có thể có text rỗng nhưng chứa tool calls hoặc media. Ví dụ chỉ xét phần văn bản:

```java
// Giả sử chatModel và prompt đã được tạo trong ứng dụng/test.
ChatResponse response = chatModel.call(prompt);

boolean missingResponse = response == null;
boolean emptyResults = response != null
        && (response.getResults() == null
            || response.getResults().isEmpty());
boolean blankFirstOutput = response != null
        && response.getResult() != null
        && response.getResult().getOutput() != null
        && (response.getResult().getOutput().getText() == null
            || response.getResult().getOutput().getText().isBlank());
```

| Output | Có thể có ý nghĩa không? | Hành động |
| --- | --- | --- |
| `AssistantMessage("Xin chào")` | Có | Xem là text response ứng viên hợp lệ |
| `AssistantMessage("")` không có payload khác | Thường không | Không coi là lượt đã trả lời |
| Assistant text trống nhưng có `toolCalls` | Có, là bước gọi tool | Chờ tool result/câu trả lời cuối, không lưu như text answer |
| Response audio/image không có text | Có thể | Dùng schema hỗ trợ media, không lọc mù quáng |
| Response có finish reason bị lọc | Không phải phản hồi thành công | Xử lý theo chính sách provider và ứng dụng |
| Nhiều generations | Có thể | Định nghĩa rõ candidate nào được UI và memory công nhận |

`MessageChatMemoryAdvisor.after()` chuyển **các generation trong `getResults()`** thành message, không nhất thiết chỉ lưu candidate được `.content()` hiển thị. Khi provider trả nhiều results, cần test riêng cho trường hợp một output rỗng, một output có text. Một số repository truyền thống lọc tool messages; việc loại bỏ tool payload có thể biến lịch sử sau đó thành không hợp lệ.

## 9. Streaming: hoàn tất, lỗi, hủy và các chunk chưa hoàn chỉnh

Khi dùng `chatClient.prompt().stream()`, Advisor thực hiện `before()` trong đường reactive rồi chuyển luồng kết quả qua `ChatClientMessageAggregator` để tạo response tổng hợp và gọi `after()`. Cần phân biệt:

- **Subscribe:** luồng bắt đầu xử lý; USER có thể được thêm vào memory trước khi phát token đầu tiên.
- **Complete:** dữ liệu đã hoàn tất bình thường; aggregator có thể tổng hợp và truyền cho `after()`.
- **Error:** luồng bị ngắt do exception; không mặc định đã có response hoàn chỉnh cho `after()`.
- **Cancel:** phía client/người dùng hủy subscription; không mặc định assistant được lưu hoàn chỉnh.
- **Partial response:** một số chunk có text không có nghĩa final answer đã hợp lệ hay đã được ghi vào repository.

```mermaid
flowchart TD
    START["Subscribe stream"] --> BEFORE["Advisor.before()<br/>ghi USER"]
    BEFORE --> DECIDE{"Tín hiệu kết thúc?"}
    DECIDE -->|Complete| AGG["Aggregator<br/>response tổng hợp nếu có"]
    AGG --> AFTER["Advisor.after()<br/>có thể lưu ASSISTANT"]
    DECIDE -->|Error| FAILED["Ghi nhận FAILED<br/>tại service"]
    DECIDE -->|Cancel| CANCEL["Ghi nhận CANCELLED<br/>tại service"]
    FAILED -.-> LEFT["USER có thể còn trong memory"]
    CANCEL -.-> LEFT
```

Ví dụ **quan sát**, không can thiệp chính sách lưu memory:

```java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

// Tạo biến riêng cho mỗi request/stream, không dùng global field.
AtomicReference<SignalType> termination = new AtomicReference<>();

Flux<String> chunks = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content()
        .doFinally(termination::set);

// Sau khi có subscriber và luồng kết thúc, termination có thể là:
// ON_COMPLETE, ON_ERROR hoặc CANCEL.
```

`doFinally` được gọi khi complete, error hoặc cancel, nhưng **không làm USER và ASSISTANT trở thành một giao dịch ghi nguyên tử**. Không tự ghi từng chunk thành một `AssistantMessage` mới: sẽ tạo nhiều message không hoàn chỉnh, khiến cửa sổ đầy bất thường và có thể sai thứ tự tool call.

Khi cần commit response streaming theo điều kiện “đã nhận đủ”, ứng dụng phải có cơ chế buffer có giới hạn, đánh dấu hoàn tất, xác định nội dung hợp lệ và **chỉ ghi một lần**. Thực hiện theo đường xử lý event có kiểm soát hoặc kiến trúc Session Memory phù hợp; tránh chỉ dựa vào `doFinally` để sửa trạng thái memory đã bị ghi ở `before()`.

## 10. Retry và idempotency: một câu hỏi có thể xuất hiện hai lần

Xét một yêu cầu với `requestId=R1`:

```text
R1: USER được lưu -> provider timeout -> API trả lỗi
R2: cùng nội dung được retry -> USER lại được lưu -> model trả ASSISTANT
```

Nếu không có chính sách retry, memory có thể trở thành:

```text
USER: "Tôi đang học gì?"
USER: "Tôi đang học gì?"
ASSISTANT: "Bạn đang học Spring AI."
```

Đây không nhất thiết là lỗi thứ tự của repository: chính các lần thử đã được ghi thành những USER khác nhau. Lời hỏi trùng gây tăng token, chiếm cửa sổ và có thể khiến model hiểu đó là yêu cầu nhấn mạnh.

**Thiết kế chống lặp nên có:**

1. `conversationId` dùng để **phân vùng hội thoại**; `requestId` hoặc `turnId` dùng để **nhận diện một lần hỏi logic**. Hai ID có chức năng khác nhau.
2. Bảng trạng thái riêng theo `(tenantId, conversationId, requestId)` với các trạng thái như `PENDING`, `SUCCEEDED`, `FAILED`, `EMPTY`, `CANCELLED`.
3. Chính sách nhận diện retry cùng idempotency key: trả lại kết quả đã có hoặc tiếp tục lượt lỗi mà không ghi thành lượt mới trùng.
4. Giới hạn số lần retry, backoff cho lỗi tạm thời, timeout và circuit breaker theo nhà cung cấp.
5. Kiểm soát kết quả đến muộn: response từ request cũ không tự ghi đè nội dung của lượt mới hơn.

Không lấy nội dung câu hỏi làm idempotency key duy nhất: người dùng có thể cố ý hỏi lại cùng câu sau khi ngữ cảnh đã đổi. Không dùng cùng một `conversationId` làm khóa cho *tất cả* lần thử của hội thoại.

## 11. Cửa sổ memory có thể bị cắt ngay khi model lỗi

Giả sử `MessageWindowChatMemory` có `maxMessages=5` và memory ban đầu:

```text
SYSTEM | U1 A1 | U2 A2
```

Ở `before()`, USER mới U3 được ghi; tổng sẽ thành 6 message. Thuật toán giữ `SystemMessage` và cắt theo ranh giới lượt, nên bộ nhớ có thể trở thành:

```text
SYSTEM | U2 A2 | U3
```

Nếu model timeout, **U3 còn trong memory mà chưa có A3**, trong khi U1/A1 đã bị eviction. Vì thế:

- Một câu hỏi thất bại vẫn có thể làm mất ngữ cảnh cũ.
- Việc xóa riêng U3 không tự khôi phục U1/A1 nếu repository không giữ lịch sử đầy đủ.
- Tăng `maxMessages` không bảo đảm an toàn tuyệt đối: một message dài vẫn tiêu tốn nhiều token.
- JDBC/NoSQL repository có thể giúp memory tồn tại sau restart, nhưng không tự biến cửa sổ thành full chat history hoặc khôi phục được mọi lượt đã loại.

### Concurrent requests làm tăng rủi ro

Khi hai request cùng `conversationId` chạy đồng thời, chúng có thể đều đọc cùng snapshot rồi gọi `saveAll` với các danh sách đã xử lý khác nhau:

```text
Request A: read -> add(U3) -> call slow model -> add(A3)
Request B: read -> add(U4) -> call fast model -> add(A4)
```

Kết quả có thể lệch thứ tự logic hoặc mất cập nhật tùy repository và thời điểm ghi. `ConcurrentHashMap` không bảo đảm toàn bộ chuỗi read–modify–write là atomic, và database có transaction cũng cần khóa/version phù hợp.

Khi tính nhất quán cao là yêu cầu bắt buộc, tuần tự hóa theo conversation ID ở tầng service/queue hoặc dùng optimistic locking, transactional event log và cơ chế retry có idempotency. Không dựa vào việc ChatClient có thể chia sẻ giữa thread để suy ra memory tự tuần tự.

## 12. Tool calling và bộ nhớ ngữ nghĩa: không chỉ có text

Trong Spring AI 2.0.x, `MessageChatMemoryAdvisor` mặc định có thứ tự ưu tiên **`Ordered.HIGHEST_PRECEDENCE + 200`**, đứng ngoài `ToolCallingAdvisor` (mặc định **`HIGHEST_PRECEDENCE + 300`**). Nó thường chỉ thấy câu hỏi người dùng và **câu trả lời cuối** của vòng tool calling, không lưu toàn bộ `ASSISTANT(tool_call)` và `TOOL(tool_result)` trung gian.

Một message tool call có thể **không có text** nhưng vẫn mang `toolCallId`, tên tool và JSON arguments. Nếu cần lưu/replay toàn bộ workflow, không được coi “text rỗng” là tiêu chí loại mọi message; cần chọn repository và API hỗ trợ dữ liệu có cấu trúc. Một số `ChatMemoryRepository` truyền thống lọc tool messages.

Khi kết hợp `VectorStoreChatMemoryAdvisor`:

- Vector retrieval chọn ký ức theo tương đồng ngữ nghĩa, **không** bảo đảm thứ tự hội thoại.
- Việc loại message lỗi khỏi window memory **không** tự xóa bản embedding tương ứng trong vector index.
- Không lưu tự động các câu hỏi lỗi, secret, output rỗng hoặc dữ liệu không có quyền sử dụng vào Vector Store chỉ để “nhớ lâu”.
- Muốn xóa dữ liệu theo yêu cầu, đồng bộ retention và ACL giữa memory repository, full history, vector store, audit log và backup.

## 13. Quan sát lỗi mà không log dữ liệu riêng tư

Khi điều tra, ưu tiên **metadata** thay vì prompt và câu trả lời nguyên văn:

| Thông tin | Mục đích |
| --- | --- |
| `requestId`, `conversationId` nội bộ hoặc đã hash | Ghép sự kiện của đúng lượt |
| Trạng thái model `SUCCEEDED/FAILED/FILTERED/TIMEOUT` | Phân biệt lỗi provider với nội dung rỗng |
| Số `generations` và độ dài text | Phát hiện response thiếu/blank |
| Số message theo role trước/sau | Phát hiện USER chưa có ASSISTANT hoặc eviction |
| Kết thúc stream `COMPLETE/ERROR/CANCEL` | Biết response có được hoàn tất không |
| Trạng thái ghi memory và độ trễ repository | Phân biệt thành công model với lỗi lưu |
| Số lượt retry, model calls, input/output tokens | Quản lý chi phí kể cả khi client timeout |

Không log nguyên `ChatResponse`, assistant tool arguments hoặc toàn bộ context ở môi trường production trừ khi có chính sách dữ liệu và quyền hạn rõ ràng. Các bản ghi lỗi cần TTL/retention, phân quyền và quy trình xóa; conversation ID không nên lộ email, số điện thoại hay API key.

## 14. Kiểm thử failure path có thể dự đoán

### 14.1. Ma trận test cần có

| Ca kiểm thử | Thiết lập | Điều cần xác minh |
| --- | --- | --- |
| Thành công | Model trả text | USER và ASSISTANT được lưu đúng thứ tự |
| Model ném exception | Fake ChatModel ném lỗi | Advisor mặc định có thể đã lưu USER |
| Response wrapper không có ChatResponse | `chatResponse() == null` | Không có ASSISTANT mới, nếu path `after()` vẫn chạy |
| Không có generation | `getResults()` là list rỗng | Không có assistant output mới |
| Generation text rỗng | `AssistantMessage("")` | Bản ghi rỗng có thể vào memory |
| Nhiều generation | Kết quả gồm text và output rỗng | Kiểm tra tất cả outputs được xử lý thế nào |
| Thiếu conversation ID | Bỏ Advisor parameter | `IllegalArgumentException` trước khi lưu |
| Lỗi repository ở `before()` | Ghi USER thất bại | Model chưa được gọi hoặc trạng thái commit không chắc chắn |
| Lỗi repository ở `after()` | Model thành công nhưng lưu ASSISTANT lỗi | Client không được báo memory đã lưu chắc chắn |
| Stream complete | Có đầy đủ chunk | Aggregator và memory có câu trả lời cuối mong đợi |
| Stream cancel/error | Hủy trước khi hoàn tất | Không giả định có ASSISTANT hoàn chỉnh |
| Timeout rồi retry | Cùng idempotency key | Không ghi trùng USER/ASSISTANT theo chính sách |
| Cửa sổ gần đầy | USER mới rồi model lỗi | Xác minh lượt cũ có bị eviction |
| Hai request cùng ID | Concurrent calls | Không lost update sau khi đã áp dụng bảo vệ |

### 14.2. JUnit 5: service chỉ commit khi thành công

Test sau xác minh **service tự quản `SuccessfulTurnService` của mục 7**, không phải Advisor mặc định:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

class SuccessfulTurnServiceTest {

    @Test
    void failureDoesNotCommitUserMessage() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(10).build();
        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class)))
                .thenThrow(new IllegalStateException("Provider unavailable"));

        var service = new SuccessfulTurnService(model, memory);
        String conversationId = "test:thread-1";

        assertThrows(IllegalStateException.class,
                () -> service.ask(conversationId, "Tôi học gì?"));
        assertTrue(memory.get(conversationId).isEmpty());
    }
}
```

Nếu muốn chứng minh **Advisor mặc định** lưu USER trước khi model lỗi, hãy tạo `ChatClient` có fake `ChatModel` ném exception và `MessageChatMemoryAdvisor` gắn với memory in-memory. Sau khi lời gọi ném lỗi, đọc `memory.get(conversationId)`: với nhánh API và đường lỗi đã mô tả, USER có thể đã nằm trong kết quả. Đừng dùng kết quả của test service tự quản để suy ra hành vi Advisor mặc định.

Thêm các test integration riêng cho repository JDBC/NoSQL qua restart, phần text rỗng, nhiều generations, tool calling và cancellation của Reactor `Flux`. Chỉ assert chuỗi `.content()` là chưa đủ; hãy assert **danh sách message thực tế theo role và thứ tự** trong memory.

## 15. Bài tập ứng dụng

**Tình huống:** Trợ giảng Spring AI có `MessageWindowChatMemory.maxMessages(6)`. Memory trước yêu cầu:

```text
SYSTEM:    Trả lời bằng tiếng Việt.
USER:      Tôi đang học ChatClient.
ASSISTANT: ChatClient quản lý lời gọi tới model.
USER:      Advisor là gì?
ASSISTANT: Advisor bao quanh request/response.
```

Học viên hỏi: “`MessageChatMemoryAdvisor` có lưu khi model lỗi không?”. Bước `before()` ghi câu USER, nhưng provider ném timeout.

1. Sau lỗi, nếu `before()` hoàn tất và không có request đồng thời, cửa sổ có bao nhiêu message? Message cuối thuộc role nào?
2. Vì sao không được kết luận “request lỗi thì repository không thay đổi”?
3. Nếu cửa sổ đã đầy từ trước, mô tả một lượt cũ có thể bị eviction chỉ vì USER của một request thất bại.
4. Giải thích sự khác nhau giữa `chatResponse() == null`, `getResults().isEmpty()` và một `AssistantMessage("")`.
5. Thiết kế `requestId` khác `conversationId` để tránh ghi trùng khi người dùng retry.
6. Từ `SuccessfulTurnService`, nêu những chức năng ChatClient/Advisor nào cần xây bổ sung nếu ứng dụng có tool calls, RAG và streaming.
7. Đề xuất các trường log giúp chẩn đoán mà không lộ dữ liệu người học; giải thích cách xóa dữ liệu ở memory, event log và Vector Store.

**Đối chiếu câu 1:** có 5 message lúc đầu. Nếu thêm một USER thành công, tổng là **6 message**, message cuối là `USER` và chưa có ASSISTANT mới. Đây là kết quả khi không có lỗi repository, không có request đồng thời và không có cơ chế rollback riêng. Những giả định này phải được nêu rõ khi kết luận.

## 16. Nguồn chính thức và lưu ý phiên bản

Bài sử dụng API `ChatMemory`/`MessageChatMemoryAdvisor` của Spring AI **2.0.x**. Từ **2.1.0**, `ChatMemory`, các repository truyền thống và `MessageChatMemoryAdvisor` được đánh dấu **deprecated**, hướng thay thế là **Session Memory**. Session lưu các event có cấu trúc và tách phần sự kiện khỏi view dùng để tạo prompt; nhưng ứng dụng vẫn phải thiết kế quy tắc commit, xử lý lỗi, retries và retention. Không tự giả định kiến trúc mới sẽ giải quyết mọi lỗi nghiệp vụ.

Nguồn đối chiếu:

- [Spring AI 2.0 — Chat Memory và MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — ChatClient và Advisor context](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Advisors API](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI — Mã nguồn MessageChatMemoryAdvisor.java (before, after, stream)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java)
- [Spring AI — Mã nguồn MessageWindowChatMemory.java (add, process, eviction)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java)
- [Spring AI — Tool Calling, memory bên ngoài vòng gọi tool](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Upgrade Notes: deprecated chat memory và Session Memory](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — Chat Memory hiện hành và hướng dẫn migration](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

**Kết luận:** `MessageChatMemoryAdvisor` tự động nạp và ghi memory nhưng **không cung cấp transaction cho toàn bộ lượt USER–ASSISTANT**. USER có thể được lưu trước khi model lỗi; response rỗng có nhiều dạng với tác động khác nhau. Muốn hạn chế kết quả được lưu, ứng dụng cần quy tắc công nhận câu trả lời, commit/idempotency theo lượt, kiểm thử đúng error path và chính sách dữ liệu rõ ràng — không chỉ kiểm tra `.content()` có rỗng hay không.


