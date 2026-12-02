# Giới hạn số thông điệp không tương đương giới hạn số token

## 1. Mục tiêu bài học

Trong Spring AI, `MessageWindowChatMemory` cho phép giữ lại một số lượng thông điệp gần đây để `ChatClient` có ngữ cảnh khi trả lời. Tuy nhiên, một cuộc hội thoại có **10 thông điệp** không có nghĩa là nó chỉ chiếm một lượng token nhất định. Một thông điệp có thể dài vài chữ, vài nghìn chữ hoặc đính kèm dữ liệu đa phương thức; mô hình còn phải xử lý hướng dẫn hệ thống, kết quả truy xuất, khai báo công cụ và phần trả lời dự kiến.

Sau bài học trong chương **Cửa sổ thông điệp**, bạn sẽ:

- Giải thích sự khác nhau giữa `maxMessages`, số token đầu vào, số token đầu ra và cửa sổ ngữ cảnh của mô hình.
- Dự đoán cơ chế `MessageWindowChatMemory` loại các lượt cũ, đồng thời nhận biết giới hạn của chiến lược này.
- Đo lượng token thực tế từ `ChatResponse` và ước lượng token của lịch sử bằng `TokenCountEstimator`.
- Thiết kế ngân sách token, giữ lại các lượt cần thiết, kết hợp tóm tắt/bộ nhớ ngữ nghĩa với Vector Store.
- Nhận diện ảnh hưởng đến độ chính xác, chi phí, quyền riêng tư và tính nhất quán khi giới hạn ngữ cảnh.

**Phạm vi phiên bản:** Ví dụ sử dụng `ChatMemory`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` thuộc API Spring AI 1.1.x/2.0.x. Từ Spring AI **2.1.0**, nhóm API này được đánh dấu *deprecated* và dự kiến loại bỏ trong 3.0.0, nhường chỗ cho **Session Memory**. Những ví dụ giúp hiểu cơ chế của module `SPRING_AI_MEMORY_ADVISORS`; dự án bắt đầu với nhánh 2.1.0+ nên cân nhắc API Session Memory ngay từ đầu.

## 2. Ba giới hạn thường bị nhầm

| Khái niệm | Đơn vị | Do đâu quyết định? | Có bảo đảm request không quá dài? |
| --- | --- | --- | --- |
| **Cửa sổ thông điệp** (`maxMessages`) | Số đối tượng `Message` | `MessageWindowChatMemory` | **Không**. Mỗi message có độ dài khác nhau. |
| **Ngân sách token đầu vào** | Token mà provider tính cho prompt | Thiết kế ứng dụng, tokenizer, cấu trúc prompt, dữ liệu thực tế | Chỉ khi được kiểm tra bằng cách tương thích provider và áp dụng trước khi gọi mô hình. |
| **Cửa sổ ngữ cảnh của mô hình** | Token có thể xử lý trong một lượt / theo giới hạn provider | Tên model, phiên bản và chính sách nhà cung cấp | Là ràng buộc của mô hình; vượt giới hạn có thể gây lỗi hoặc bị cắt ngữ cảnh tùy API. |

Ngoài ra, các tham số kiểu `maxTokens`, `maxOutputTokens` hay `maxCompletionTokens` thường điều khiển **phần sinh đầu ra** tùy nhà cung cấp. Chúng **không** đồng nghĩa với `maxMessages` và **không** tự thu ngắn lịch sử hội thoại đã đưa vào prompt.

**Token không phải từ, ký tự hay message.** Token là đơn vị sau bước tokenization. Một đoạn tiếng Việt, code Java, JSON dài, URL, ký tự đặc biệt và các nội dung có cấu trúc có thể có tỷ lệ token/ký tự khác nhau. Cùng văn bản có thể được đếm khác nhau bởi hai tokenizer hoặc hai mô hình.

Ví dụ minh họa, **các số token dưới đây chỉ là giả định để so sánh**, không phải kết quả tokenizer thực tế:

| Lịch sử trong memory | Số message | Ước lượng token nội dung | Kết luận |
| --- | ---: | ---: | --- |
| 10 câu rất ngắn, mỗi câu khoảng 10 token | 10 | Khoảng 100 | Nhỏ dù có nhiều message. |
| 2 message gồm một yêu cầu dán 5.000 token code và một câu trả lời 2.000 token | 2 | Khoảng 7.000 | Lớn dù chỉ có hai message. |
| 8 message gồm nhiều kết quả tra cứu JSON | 8 | Khoảng 12.000 | Có nguy cơ vượt ngân sách đầu vào. |
| 6 message text ngắn, nhưng còn ảnh, khai báo tool và 3.000 token dữ liệu RAG | 6 | Không suy được từ text | Chi phí thực tế phụ thuộc cả phần ngoài memory. |

Do đó, `maxMessages(10)` chỉ nói về số thông điệp mà cơ chế cửa sổ muốn giữ, **không phải** `maxTokens(10)`, `10 × một số token cố định` hoặc bảo đảm chi phí cố định.

## 3. `MessageWindowChatMemory` thực sự giới hạn điều gì?

Spring AI cung cấp `MessageWindowChatMemory` làm chiến lược memory theo số lượng message. Cửa sổ mặc định có **20 message**; có thể thay bằng `maxMessages(n)`.

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

**Ba đặc điểm cần nhớ:**

1. **Đếm đối tượng `Message`, không đếm token.** Text của một `UserMessage` dài 20.000 ký tự vẫn chỉ là một message; một lượt dùng nhiều tool messages có thể chứa nhiều message hơn một cặp hỏi–đáp bình thường.
2. **Ưu tiên bảo toàn `SystemMessage`.** Khi loại bỏ message cũ, chiến lược này giữ các system message theo quy tắc của nó. Nếu thêm system message mới, các system message trước đó có thể bị thay thế. Đây là ngoại lệ cần tính đến khi thiết kế ngân sách.
3. **Loại theo ranh giới lượt hội thoại trên các phiên bản hỗ trợ.** Ở nhánh Spring AI mới hơn, khi cần loại cũ, cửa sổ loại **nguyên lượt** bắt đầu bằng `UserMessage`; nó có thể giữ ít hơn chính xác `maxMessages` để tránh bắt đầu lịch sử bằng một phản hồi `AssistantMessage` hoặc `ToolResponseMessage` không có đầu lượt.

Sơ đồ minh họa khi có một system message và ba lượt `USER → ASSISTANT`:

```text
Trước giới hạn (7 message)
SYSTEM | USER 1 | ASSISTANT 1 | USER 2 | ASSISTANT 2 | USER 3 | ASSISTANT 3

maxMessages = 6, cần loại lượt cũ nhất:
SYSTEM | USER 2 | ASSISTANT 2 | USER 3 | ASSISTANT 3

Kết quả: 5 message <= 6; không còn USER 1/ASSISTANT 1.
```

Điều này giải thích vì sao cấu hình `maxMessages(6)` **không bảo đảm luôn có đúng 6 message**, cũng không bảo đảm còn 3 cặp hỏi–đáp. Với lượt gọi công cụ có nhiều thông điệp, cả một lượt có thể lớn hơn cửa sổ; chiến lược theo ranh giới lượt có thể loại hết các message không thuộc system khi không đủ chỗ chứa một lượt hoàn chỉnh.

> Việc cắt theo ranh giới lượt được mô tả rõ trong tài liệu Spring AI mới. Khi dùng một bản 1.x/2.0.x cụ thể, cần đối chiếu tài liệu/Javadoc của **chính phiên bản đó** trước khi phụ thuộc vào chi tiết thuật toán cắt lượt.

## 4. Thực hành quan sát `maxMessages` mà không cần gọi LLM

Đoạn Java dưới đây dùng `ChatMemory` với kho in-memory nên chạy được mà không cần API key. Mục tiêu là xác minh **số message** và thứ tự còn lại, sau đó so sánh với độ dài văn bản.

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class MessageCountDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repo = new InMemoryChatMemoryRepository();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repo)
                .maxMessages(6)
                .build();
        String id = "lesson-window-003";

        memory.add(id, List.of(
                new SystemMessage("Bạn là trợ lý học lập trình."),
                new UserMessage("Lượt 1: Java là gì?"),
                new AssistantMessage("Java là ngôn ngữ lập trình.")
        ));

        memory.add(id, List.of(
                new UserMessage("Lượt 2: Spring AI là gì?"),
                new AssistantMessage("Spring AI giúp tích hợp các mô hình AI.")
        ));

        memory.add(id, List.of(
                new UserMessage("Lượt 3: ChatMemory dùng làm gì?"),
                new AssistantMessage("Nó lưu ngữ cảnh cần cho các lượt tiếp theo.")
        ));

        List<Message> messages = memory.get(id);
        System.out.println("Số message còn lại: " + messages.size());
        for (Message m : messages) {
            System.out.printf("%s: %s%n", m.getMessageType(), m.getText());
        }

        // Đếm ký tự chỉ để minh họa: ký tự KHÔNG phải token.
        long chars = messages.stream()
                .map(Message::getText)
                .filter(text -> text != null)
                .mapToLong(String::length)
                .sum();
        System.out.println("Tổng ký tự text còn lại: " + chars);
    }
}
```

Hãy thử thay `UserMessage` lượt 3 bằng một chuỗi dài gồm hàng nghìn dòng code. **Số message** ở memory có thể không thay đổi, nhưng **số ký tự** tăng rất mạnh và số token gửi cho mô hình sẽ tăng theo nội dung. Đây chính là lỗi tư duy cần tránh khi xem `maxMessages` như bộ kiểm soát token.

Một chi tiết quan trọng: `ChatMemoryRepository` lưu snapshot mà `ChatMemory` đã lựa chọn. Khi cửa sổ loại lượt cũ, `repository.findByConversationId(id)` thường cũng không còn lượt đó. Nếu nghiệp vụ cần xem **toàn bộ lịch sử**, phải có hệ thống lưu lịch sử riêng hoặc dùng mô hình Session Memory phù hợp, không trông chờ vào cửa sổ message.

## 5. Những thứ tiêu thụ token nhưng không hiện ra từ `memory.get(id).size()`

Luồng tạo prompt thực tế có thể gồm nhiều nguồn:

```mermaid
flowchart TD
    A["System prompt và quy tắc ứng dụng"] --> P["Prompt hoàn chỉnh"]
    B["MessageChatMemoryAdvisor: lịch sử trong window"] --> P
    C["UserMessage hiện tại"] --> P
    D["RAG / Vector Store: đoạn truy xuất"] --> P
    E["Tool definitions, schema, kết quả tool"] --> P
    F["Media: ảnh, âm thanh, tài liệu"] --> P
    P --> T["Tokenizer + định dạng của provider"]
    T --> L{"Đủ ngân sách context?"}
    L -->|Có| M["Gọi mô hình và sinh output"]
    L -->|Không| X["Rút gọn / chia nhỏ / từ chối / yêu cầu người dùng làm rõ"]
```

Trong đó:

- **System prompt:** Có thể dài, chứa quy tắc nghiệp vụ, ví dụ hoặc chính sách. `maxMessages` không tự rút gọn phần system prompt được cấu hình trực tiếp trên `ChatClient`.
- **User message hiện tại:** Đây là nội dung mới của request. Dù memory đã cắt hết lượt cũ, một yêu cầu mới quá dài vẫn có thể vượt cửa sổ mô hình.
- **RAG và Vector Store:** `VectorStoreChatMemoryAdvisor` hoặc các advisor truy xuất khác có thể đưa các đoạn văn liên quan từ vector store vào prompt. Số đoạn và độ dài của từng đoạn quyết định token bổ sung.
- **Tool definitions và tool results:** Định nghĩa hàm, schema tham số, tài liệu API, JSON trả về hoặc nhiều vòng gọi công cụ có thể chiếm lượng token đáng kể.
- **Media và format đặc thù:** Text được dùng để ước lượng không phản ánh đầy đủ ảnh, âm thanh, video hay các phần metadata/định dạng do provider tính phí.
- **Phần đầu ra:** Mô hình cần không gian sinh câu trả lời. Nếu chỉ nhắm tới giới hạn tối đa của input mà không dành chỗ cho output, request có thể thất bại hoặc kết thúc sớm.

Một câu ngắn như “Hãy tóm tắt tài liệu trên” có thể gây request rất lớn nếu các advisor đồng thời thêm 20 trang tài liệu truy xuất và một system prompt dài. Ngược lại, 20 lượt chat ngắn có thể ít tốn token.

## 6. Đo token thực tế từ `ChatResponse`

Spring AI cung cấp `ChatResponse.getMetadata().getUsage()`. Tùy provider, `Usage` có thể cung cấp:

- `getPromptTokens()`: token đầu vào theo cách provider thống kê.
- `getCompletionTokens()`: token đầu ra được sinh.
- `getTotalTokens()`: tổng token đầu vào và đầu ra trong phạm vi phản hồi.
- `getNativeUsage()`: dữ liệu đặc thù provider, nếu có.

Với một bean `ChatClient` đã cấu hình sẵn `MessageChatMemoryAdvisor`, bạn có thể đo mỗi lượt như sau:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

public class MeasuredChatService {

    private final ChatClient chatClient;

    public MeasuredChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        ChatResponse response = chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .chatResponse();

        if (response == null) {
            throw new IllegalStateException("Provider không trả ChatResponse");
        }

        Usage usage = response.getMetadata() != null
                ? response.getMetadata().getUsage() : null;

        if (usage != null) {
            System.out.printf(
                    "promptTokens=%s, completionTokens=%s, totalTokens=%s%n",
                    usage.getPromptTokens(),
                    usage.getCompletionTokens(),
                    usage.getTotalTokens()
            );
        }

        return response.getResult() == null
                || response.getResult().getOutput() == null
                ? "" : response.getResult().getOutput().getText();
    }
}
```

Đối với ứng dụng thực, thay `System.out.printf` bằng metrics tổng hợp theo nhóm chức năng, model hoặc request. Không ghi toàn bộ câu hỏi, câu trả lời hay lịch sử người dùng vào log chỉ để đo chi phí. **Không phải provider nào cũng trả đủ thông tin usage**, vì vậy mã phải chấp nhận `null` và kiểm tra đặc tính của nhà cung cấp.

Trong các nhánh Spring AI hỗ trợ cộng gộp usage của **vòng tool calling**, thống kê `getUsage()` từ `ChatClient` có thể là tổng của nhiều lần gọi model trong cùng một lượt. Khi so sánh chi phí, cần phân biệt *một request từ người dùng* với *một hoặc nhiều model calls* bên dưới.

### Đừng dùng `messages.size()` làm thước đo token

Giả sử hai request cùng có `memory.get(id).size() == 6`. Request A có sáu câu ngắn; request B có một message chứa JSON 50 KB. Chênh lệch token thực tế có thể lên đến hàng nghìn lần, dù chỉ số message bằng nhau. Hãy thu thập **cả message count lẫn provider token usage**; hai thước đo trả lời hai câu hỏi khác nhau.

## 7. Ước lượng token trước khi gọi mô hình

Để ra quyết định trước request, Spring AI có `TokenCountEstimator` và triển khai `JTokkitTokenCountEstimator`:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.tokenizer.JTokkitTokenCountEstimator;
import org.springframework.ai.tokenizer.TokenCountEstimator;

TokenCountEstimator estimator = new JTokkitTokenCountEstimator();
List<Message> history = memory.get(conversationId);

// Ước lượng đơn giản trên TEXT của từng message đã lưu.
int approxHistoryTextTokens = history.stream()
        .map(Message::getText)
        .filter(text -> text != null)
        .mapToInt(estimator::estimate)
        .sum();

System.out.println("Estimated text tokens = " + approxHistoryTextTokens);
```

Đây là **ước lượng phần text của history**, không phải token usage cuối cùng của request. Nó chưa gồm lời nhắn hiện tại, system prompt ngoài memory, cấu trúc role/tool, schema, RAG, media và overhead của giao thức provider. `JTokkitTokenCountEstimator` mặc định dùng encoding `CL100K_BASE`, có thể khác tokenizer của model mà ứng dụng đang chọn. Vì thế, không nên coi tổng này là một giới hạn bảo đảm tuyệt đối.

Nếu muốn ước lượng sát hơn, ứng dụng có thể dùng `estimator.estimate(history)` trên tập message hỗ trợ `MediaContent`, bổ sung các phần prompt khác và hệ số dự phòng. Dù vậy, chỉ số do provider trả về sau lời gọi vẫn là nguồn quan sát thực tế để hiệu chỉnh. Với luồng nhiều model/tool, cần tính từng lượt hoặc đo tổng do framework/provider hỗ trợ.

## 8. Thiết kế ngân sách token thay vì chỉ chọn `maxMessages`

Một cách lập kế hoạch là chia tổng cửa sổ ngữ cảnh của model thành các phần:

```text
Ngân sách lịch sử ước tính =
  Giới hạn context của model
  - Token dự phòng cho output
  - Biên an toàn cho tokenizer/protocol
  - System prompt và nội dung bắt buộc
  - User message mới
  - Tool definitions / kết quả tool dự kiến
  - Nội dung RAG / vector retrieval
```

Ví dụ **giả định** một model cho phép 16.000 token trong ngữ cảnh đang xét, ứng dụng phân bổ:

| Hạng mục | Ngân sách dự kiến |
| --- | ---: |
| Context model | 16.000 |
| Đầu ra dự phòng | −2.000 |
| Biên an toàn | −1.000 |
| System prompt | −1.000 |
| User message hiện tại | −500 |
| Tool definitions và kết quả | −1.500 |
| RAG | −3.000 |
| **Lịch sử còn khả dụng** | **7.000 token** |

Phép tính chỉ là mô hình ngân sách thiết kế; giới hạn context thực tế, quy tắc tính token media, thông tin tool và đầu ra phải lấy theo **đúng model/provider**. Trong một lượt tool calling nhiều bước, kết quả tool hoặc câu trả lời trung gian có thể thay đổi ngân sách. Dành khoảng dự phòng đủ lớn để tránh sát trần.

Nếu người dùng gửi một file dài làm **user message hiện tại** vượt ngân sách sau khi trừ các phần bắt buộc, việc giảm `maxMessages` từ 20 xuống 2 vẫn chưa chắc giải quyết được. Lúc đó phải chia nhỏ file, rút gọn dữ liệu đầu vào, phân trang, truy xuất theo nhu cầu hoặc yêu cầu người dùng thu hẹp phạm vi.

### Nguyên tắc giữ thông tin khi phải rút ngữ cảnh

1. Giữ hướng dẫn hệ thống hợp lệ và câu hỏi hiện tại; tránh chuyển nội dung user thành system instruction.
2. Ưu tiên các lượt gần nhất **nguyên vẹn**, gồm quan hệ hỏi–đáp và tool call/tool response nếu luồng có tool.
3. Không cắt đôi chuỗi tool đang được thực thi; một tool result không có lời gọi tương ứng có thể làm mô hình suy luận sai hoặc gặp lỗi format.
4. Với lịch sử xa, cân nhắc **tóm tắt có kiểm soát** hoặc **truy xuất ngữ nghĩa**, thay vì giữ mọi tin nhắn cũ.
5. Sau khi cắt/tóm tắt, vẫn phải đo lại prompt ước lượng và ghi nhận provider usage để cải thiện ngân sách.

## 9. So sánh các chiến lược xử lý ngữ cảnh dài

| Chiến lược | Cách hoạt động | Lợi ích | Giới hạn cần kiểm soát |
| --- | --- | --- | --- |
| **Giảm `maxMessages`** | Giữ ít message gần nhất | Đơn giản, rẻ về logic | Vẫn có thể chứa một message rất dài; mất thông tin xa. |
| **Ngân sách token có kiểm tra** | Tính hoặc ước lượng token trước model call; chỉ lấy các lượt nằm trong ngân sách | Kiểm soát prompt sát hơn | Phụ thuộc tokenizer và định dạng provider; cần xét tool/media. |
| **Tóm tắt lịch sử cũ** | Chuyển các lượt cũ thành thông tin cô đọng | Giảm độ dài lịch sử | Tóm tắt có thể bỏ sót/sai thông tin; tốn thêm model calls. |
| **Bộ nhớ ngữ nghĩa với Vector Store** | Truy xuất đoạn hội thoại liên quan thay vì toàn bộ lịch sử | Tìm lại thông tin xa, mở rộng theo nhiều phiên | Kết quả tìm kiếm không bảo đảm đầy đủ, đúng thứ tự hoặc chính xác tuyệt đối. |
| **Phân trang/chia nhỏ dữ liệu** | Gửi từng phần tài liệu theo nhiệm vụ cụ thể | Tránh nhồi văn bản lớn vào một request | Cần hợp nhất kết quả và quản lý ngữ cảnh giữa các phần. |
| **Session Memory (API mới)** | Lưu event log và dựng cửa sổ đọc theo lượt/compaction | Có thể giữ lịch sử lưu trữ riêng với ngữ cảnh gửi model | Vẫn phải thiết kế ngân sách token; Session Memory không tự loại bỏ mọi nguy cơ prompt quá dài. |

Ví dụ kết hợp: với chatbot tư vấn khóa học, `MessageWindowChatMemory` giữ 4–6 lượt gần nhất để trợ lý hiểu câu hỏi hiện tại. Một vector store truy xuất thông tin cũ về các môn người học quan tâm và trả về vài đoạn phù hợp. Trước khi gọi model, ứng dụng giới hạn số đoạn truy xuất và ước lượng tổng token. Nhờ vậy lịch sử gần và thông tin dài hạn đều được dùng **theo nhu cầu**, mà không gửi toàn bộ hội thoại.

**Vector store không phải transcript đầy đủ.** Các đoạn vector được truy xuất theo độ tương đồng, có thể không chính xác hoặc không chứa bằng chứng cần thiết. Không dùng ký ức được truy xuất làm nguồn sự thật duy nhất cho điểm số, đơn hàng, thanh toán hoặc quyền truy cập; trường hợp đó cần truy vấn hệ thống nghiệp vụ.

## 10. Các tình huống dễ gây lỗi thực tế

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `maxMessages(5)` nhưng provider báo vượt context | Một message quá dài; system prompt, tool schema, RAG hoặc media quá lớn | Đo full prompt/usage; giảm nội dung đầu vào, giới hạn RAG và kiểm tra token trước khi gửi. |
| Dù chỉ có hai message vẫn tốn nhiều tiền | Nội dung mỗi message dài hoặc mỗi lượt gồm nhiều model/tool calls | Theo dõi `promptTokens`, `completionTokens` và số lần gọi model. |
| Đổi `maxMessages` từ 20 xuống 10 nhưng token gần như không giảm | Những message bị bỏ vốn rất ngắn; phần tốn token nằm ở system prompt hoặc RAG | Phân bổ và đo token theo từng nguồn nội dung. |
| Người dùng hỏi “Tôi đã nói gì tuần trước?” và trợ lý không nhớ | Lượt cũ đã bị window loại khỏi memory | Lưu lịch sử đầy đủ riêng; truy xuất ngữ nghĩa hoặc hỏi lại khi thiếu bằng chứng. |
| Lịch sử khôi phục bắt đầu từ một câu trả lời rời rạc | Cách tự cắt danh sách theo vị trí làm mất đầu lượt | Duy trì ranh giới lượt và liên hệ tool calls khi tỉa lịch sử. |
| Số token tăng đột ngột sau khi bật RAG | Đưa quá nhiều đoạn văn truy xuất vào prompt | Đặt giới hạn tài liệu, chunk, độ dài trích dẫn và ngân sách retrieval. |
| Chi phí khó dự báo dù message count ổn định | Model/tokenizer thay đổi; prompt động; media và tool calls | Gắn metrics với model/version, tính usage thực và có cảnh báo ngưỡng. |
| User A thấy thông tin User B | Hai người dùng dùng chung `conversationId` hoặc thiếu phân quyền | Tạo/kiểm tra ID theo danh tính ở server, kiểm tra quyền trên mọi thao tác memory. |

Một phản ví dụ quan trọng: **“Thêm `maxMessages(3)` là tự giới hạn chi phí.”** Đây là kết luận sai vì phí phụ thuộc token thực tế, loại model, số lần gọi và có thể cả token được cache. Giới hạn số message giúp giảm xu hướng tăng vô hạn của lịch sử theo lượt, nhưng không tạo ra trần chi phí hay trần prompt cho từng request.

## 11. Thực hành kiểm chứng có hệ thống

Đề xuất chạy cùng một `ChatClient`, cùng model và cùng `conversationId` cho các tình huống dưới đây. Dùng `ChatResponse.getMetadata().getUsage()` nếu provider hỗ trợ, kết hợp `chatMemory.get(id).size()`:

| Kịch bản | Việc thực hiện | Điều cần ghi nhận |
| --- | --- | --- |
| A — Nhiều message ngắn | Gửi 10 lượt ngắn; `maxMessages=10` | Số message lưu, `promptTokens` tăng đến đâu qua từng lượt. |
| B — Ít message dài | Gửi 1 yêu cầu có khối code/tài liệu dài | Message count có thể rất nhỏ nhưng `promptTokens` cao. |
| C — RAG | Gửi cùng câu hỏi với 1 đoạn và 10 đoạn được truy xuất | Chênh lệch token dù lịch sử chat không đổi. |
| D — Đổi model | Gửi cùng prompt qua hai model khác nhau | Tokenizer, giới hạn context, usage và chi phí có thể khác. |
| E — Nhiều tool calls | Gọi một công cụ trả JSON ngắn rồi JSON dài | Số model calls và mức token tổng; xem các message trung gian có được advisor lưu hay không. |
| F — Cửa sổ nhỏ hơn một lượt | Tạo lượt nhiều tool messages rồi đặt cửa sổ rất nhỏ | Hành vi cắt trọn lượt, đảm bảo prompt không bắt đầu bằng phần tool rời rạc. |

Ghi kết quả trong bảng có các cột: `conversationId` giả lập, `model`, `maxMessages`, `storedMessages`, `estimatedHistoryTokens`, `promptTokens`, `completionTokens`, `totalTokens`, `modelCalls`, `outcome`. Không dùng dữ liệu khách hàng thật trong bài thử và không đưa transcript nhạy cảm vào telemetry.

### Checklist trước khi triển khai

- `maxMessages` được chọn theo số lượt điển hình, có tính đến tool calls và system messages.
- Ứng dụng có ngưỡng dự phòng cho output, prompt tĩnh, RAG và media.
- Có số đo usage thực tế của model/provider hoặc cơ chế ước lượng có dự phòng khi thiếu usage.
- Lịch sử được cắt đúng ranh giới lượt; dữ liệu được tóm tắt/truy xuất có nguồn và kiểm soát quyền truy cập.
- `conversationId` được gắn với người dùng/tenant đã xác thực, tránh lẫn ngữ cảnh.
- Kiểm tra tình huống nhiều request cùng cập nhật một conversation để tránh mất lượt do đọc–sửa–ghi cạnh tranh.
- Memory phục vụ ngữ cảnh và kho lịch sử cần lưu dài hạn được phân biệt rõ.

## 12. Bài tập áp dụng

Xây một chatbot hỗ trợ học Spring AI có `MessageWindowChatMemory.maxMessages(6)`. Hãy tạo hai loại yêu cầu: (a) sáu câu hỏi rất ngắn; (b) một yêu cầu đính kèm đoạn code dài. Trước mỗi lượt, in số message được khôi phục và ước lượng token văn bản. Sau lượt gọi, lấy `promptTokens` thực tế và so sánh.

Tiếp theo, giả sử ngân sách prompt còn **4.000 token** sau khi trừ system prompt và phần output dự phòng. Đề xuất quy tắc chọn dữ liệu RAG và các lượt gần nhất sao cho không vượt ngân sách ước lượng. Nêu rõ hành vi khi **chỉ riêng user message mới đã vượt 4.000 token**: ứng dụng nên chia nhỏ, yêu cầu thu hẹp đầu vào hoặc xử lý tài liệu thành nhiều bước; không thể giải quyết chỉ bằng giảm `maxMessages`.

Cuối cùng, thử thay hệ thống memory theo message bằng Session Memory nếu dự án dùng Spring AI 2.1.0+. So sánh việc cắt *ngữ cảnh dùng để gọi model* với việc giữ *lịch sử phiên trong kho*; giải thích tại sao cả hai thiết kế vẫn cần quản lý token, quyền riêng tư và chi phí.

## Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, `maxMessages`, giữ system messages, loại theo ranh giới lượt và lộ trình Session Memory.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): tích hợp `MessageChatMemoryAdvisor`, `ChatMemory.CONVERSATION_ID`.
- [Spring AI — Chat Response Metadata / Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): token đầu vào, đầu ra, tổng token và cách đo với `ChatClient`.
- [Spring AI — JTokkitTokenCountEstimator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/JTokkitTokenCountEstimator.html): ước lượng token của text hoặc message.
- [Spring AI — Session Memory Event Filtering](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html): tạo cửa sổ đọc theo lượt mà vẫn giữ event log của phiên.
