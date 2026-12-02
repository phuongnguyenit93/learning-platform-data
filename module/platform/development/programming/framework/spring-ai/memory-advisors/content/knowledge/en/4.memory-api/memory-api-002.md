# Thêm một hoặc nhiều thông điệp bằng ChatMemory.add

Trong phần **API bộ nhớ** của module **SPRING_AI_MEMORY_ADVISORS**, thao tác căn bản để xây dựng bộ nhớ hội thoại là đưa các thông điệp vào kho nhớ thông qua `ChatMemory.add`. Đây là bước cần hiểu trước khi cấu hình `MessageChatMemoryAdvisor` cho `ChatClient`, thay thế `ChatMemoryRepository` bằng JDBC, giới hạn cửa sổ ngữ cảnh hoặc tích hợp truy xuất ngữ nghĩa qua `VectorStore`.

**Mục tiêu học tập:** sử dụng đúng hai dạng `add` cho một hoặc nhiều thông điệp; hiểu cách `conversationId` phân vùng hội thoại, cách `MessageWindowChatMemory` xử lý các thông điệp mới, cách đọc lại bằng `get`; và phân biệt ghi thủ công với cơ chế tự ghi của Advisor.

> **Phạm vi phiên bản:** ví dụ tập trung vào `ChatMemory` của Spring AI 1.x và các phiên bản 2.x còn duy trì API này. Kể từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` được đánh dấu deprecated, dự kiến loại bỏ trong 3.0.0 để chuyển sang **Session Memory**. Phần cuối chỉ ra cách chuyển đổi về mặt khái niệm; khi tạo dự án mới, nên kiểm tra phiên bản và hướng dẫn Session Memory tương ứng.

## 1. ChatMemory.add giải quyết vấn đề gì?

Một mô hình ngôn ngữ thường không tự giữ lịch sử qua các request độc lập. Ứng dụng cần quản lý các thông điệp như “Tôi đang học Spring AI”, “Giải thích bằng Java” và lời đáp trước đó để gửi ngữ cảnh thích hợp ở lần gọi tiếp theo.

`ChatMemory` mô tả ba thao tác cốt lõi:

| API | Tác dụng |
| --- | --- |
| `add(conversationId, message)` | Bổ sung **một** `Message` vào cuộc hội thoại xác định. |
| `add(conversationId, messages)` | Bổ sung **danh sách** `List<Message>` vào cuộc hội thoại đó. |
| `get(conversationId)` | Trả về các thông điệp hiện được lưu trong bộ nhớ cho ID đó. |
| `clear(conversationId)` | Xóa bộ nhớ gắn với cuộc hội thoại đó. |

Hai overload của `add` có chữ ký Java như sau:

```java
// Mô tả giao diện ChatMemory, rút gọn để tập trung vào add.
void add(String conversationId, List<Message> messages);

default void add(String conversationId, Message message) {
    // API mặc định chuyển trường hợp một message thành danh sách.
    add(conversationId, List.of(message));
}
```

Mỗi `Message` là một đối tượng biểu diễn vai trò và nội dung trong cuộc hội thoại, ví dụ `UserMessage` (người dùng), `AssistantMessage` (trợ lý) hoặc `SystemMessage` (chỉ dẫn hệ thống).

**Phân biệt đầu vào:** `add` không nhận chuỗi nội dung thuần như `add(id, "Xin chào")`. Cần tạo đối tượng `Message` thích hợp, ví dụ `new UserMessage("Xin chào")`. Phương thức trả về `void`; muốn kiểm tra trạng thái sau khi thêm, gọi `get` hoặc quan sát repository.

### Conversation ID là khóa cách ly dữ liệu

Tham số `conversationId` là **bắt buộc** trong mọi lời gọi `add`. Hai lời gọi có cùng ID sẽ cùng dùng một bộ nhớ; hai ID khác nhau là hai tập dữ liệu độc lập về mặt tra cứu.

```text
conversationId = "user-42:chat-1"  ->  [User, Assistant, User, ...]
conversationId = "user-42:chat-2"  ->  [User, Assistant, ...]
conversationId = "user-99:chat-1"  ->  [User, Assistant, ...]
```

Cách đặt ID trên chỉ minh họa. Trong ứng dụng thực, máy chủ phải gắn conversation với tài khoản đã xác thực và **kiểm tra quyền sở hữu** trước khi cho thêm, đọc hoặc xóa. Đừng dùng chung một ID cố định như `default` cho tất cả người dùng, và đừng xem một ID do client tự khai là bằng chứng phân quyền.

## 2. Thiết lập bộ nhớ cho ví dụ

`ChatMemory` là abstraction; cần một implementation thực sự. `MessageWindowChatMemory` cung cấp bộ nhớ dạng cửa sổ, dùng `ChatMemoryRepository` để đọc/ghi những thông điệp được giữ lại.

Ví dụ sau dùng repository trong RAM và tối đa tám thông điệp cho mục đích học:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(8)
        .build();

String conversationId = "user-42:chat-spring-ai";
```

`InMemoryChatMemoryRepository` cho phép thử API mà không cần database hoặc khóa truy cập mô hình. Dữ liệu của repository này chỉ tồn tại trong tiến trình; ứng dụng khởi động lại sẽ không tự khôi phục lịch sử. Khi chuyển sang JDBC hoặc backend lưu bền, cách gọi `ChatMemory.add` có thể giữ nguyên, nhưng cần cấu hình repository, schema, quyền truy cập và khả năng đồng thời phù hợp.

`maxMessages(8)` có nghĩa là chiến lược cửa sổ giới hạn **số đối tượng thông điệp**, không phải tám lượt hỏi–đáp và cũng không phải tám token. Cách loại thông điệp cũ phụ thuộc implementation. Trong `MessageWindowChatMemory`, thông điệp hệ thống được ưu tiên giữ và việc cắt cửa sổ có thể điều chỉnh theo ranh giới lượt trò chuyện.

## 3. Thêm một thông điệp bằng add(conversationId, Message)

Đây là cách đơn giản nhất để ghi một câu hỏi của người dùng hoặc một câu trả lời đã có:

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

memory.add(
        conversationId,
        new UserMessage("Tôi đang học cách quản lý bộ nhớ với Spring AI.")
);

memory.add(
        conversationId,
        new AssistantMessage("Bạn muốn xem ví dụ thao tác nào?")
);
```

Sau hai lời gọi, bộ nhớ của ID trên có hai thông điệp theo thứ tự đã thêm. Ta có thể kiểm tra:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> saved = memory.get(conversationId);

System.out.println(saved.size());                    // 2
System.out.println(saved.get(0).getMessageType());   // USER
System.out.println(saved.get(1).getMessageType());   // ASSISTANT
```

Ở đây `memory.get` đọc nội dung đang nằm trong bộ nhớ. Nó **không** gọi mô hình AI, không phát sinh câu trả lời và không tự tạo embedding. `ChatMemory.add` chỉ xử lý việc đưa đối tượng thông điệp vào vùng nhớ theo chính sách implementation.

Dùng overload một thông điệp khi chỉ có một sự kiện hội thoại mới và ứng dụng kiểm soát việc ghi thủ công. Khi vừa nhận `UserMessage` nhưng chưa có phản hồi mô hình, có thể thêm lời người dùng trước, rồi sau khi nhận đầu ra hợp lệ mới thêm `AssistantMessage`.

## 4. Thêm nhiều thông điệp bằng add(conversationId, List<Message>)

Khi cần khôi phục một đoạn hội thoại, nạp dữ liệu thử hoặc đưa một chuỗi thông điệp đã biết vào memory, hãy truyền `List<Message>` theo thứ tự thời gian:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

List<Message> importedMessages = List.of(
        new UserMessage("Tôi muốn học ChatMemory.add."),
        new AssistantMessage("Ta sẽ bắt đầu với cách thêm một message."),
        new UserMessage("Còn trường hợp thêm cả danh sách?"),
        new AssistantMessage("Truyền List<Message> vào overload thứ hai.")
);

memory.add(conversationId, importedMessages);
```

Khác với overload một thông điệp, lời gọi này cung cấp toàn bộ danh sách cho cùng một thao tác xử lý. **Nó không bảo đảm giao dịch nguyên tử ở mọi repository.** Độ an toàn khi ghi lỗi, retry hoặc có nhiều request đồng thời phụ thuộc implementation và tầng lưu trữ bên dưới.

Một cách khởi tạo ngắn gọn, vẫn minh bạch về kiểu generic:

```java
memory.add(conversationId, List.<Message>of(
        new UserMessage("Câu hỏi thứ nhất"),
        new AssistantMessage("Phản hồi thứ nhất")
));
```

Cần nhớ rằng:

- **Thứ tự trong `List<Message>` rất quan trọng.** Nếu ghi phản hồi trước câu hỏi tương ứng, ngữ cảnh trả cho LLM có thể sai.
- **Không có cơ chế tự loại trùng mặc định.** Nếu ứng dụng gọi `add` hai lần với cùng nội dung, có thể xuất hiện hai thông điệp tương tự trong bộ nhớ; phải xử lý retry/idempotency ở tầng ứng dụng khi cần.
- **Danh sách có thể dài hơn cửa sổ.** `MessageWindowChatMemory` sẽ tính lại tập thông điệp giữ lại; những thông điệp cũ có thể không còn trong `get` sau khi thêm.
- **Không nên truyền `null`.** Với implementation mặc định nêu trên, conversation ID rỗng, danh sách `null` hoặc phần tử `null` đều bị từ chối; `List.of` cũng tự từ chối phần tử `null`.

### Ví dụ Java hoàn chỉnh: cả hai overload

Đoạn sau chạy độc lập với provider AI (giả sử dự án đã có dependency Spring AI chứa các class được import):

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class MemoryAddDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .maxMessages(10)
                .build();

        String conversationId = "learner-42:exercise-1";

        // Overload 1: thêm đúng một thông điệp.
        memory.add(conversationId, new UserMessage("Tôi đang học Spring AI."));

        // Overload 2: thêm một danh sách thông điệp theo thứ tự.
        List<Message> nextMessages = List.of(
                new AssistantMessage("Hãy thử gọi ChatMemory.add."),
                new UserMessage("Cách đọc lại nội dung đã thêm là gì?"),
                new AssistantMessage("Gọi get(conversationId).")
        );
        memory.add(conversationId, nextMessages);

        List<Message> result = memory.get(conversationId);
        System.out.println("Số message: " + result.size()); // 4
        result.forEach(m -> System.out.println(m.getMessageType()));
    }
}
```

Đầu ra về vai trò trong trường hợp này:

```text
Số message: 4
USER
ASSISTANT
USER
ASSISTANT
```

`MessageWindowChatMemory.builder()` mặc định dùng repository in-memory, nên ví dụ không phải thiết lập cơ sở dữ liệu. Chạy lại chương trình là chạy với vùng nhớ mới. Với `maxMessages(10)`, bốn thông điệp ở ví dụ chưa bị loại bỏ.

## 5. ChatMemory.add phối hợp với ChatMemoryRepository ra sao?

Trong Spring AI, `ChatMemory` đặt ra API và chính sách chọn thông điệp. `ChatMemoryRepository` là abstraction phục vụ việc **lưu và tìm lại thông điệp**; thông thường ứng dụng gọi `ChatMemory.add` thay vì tự thao tác repository để đảm bảo chính sách cửa sổ được áp dụng.

```mermaid
flowchart LR
    A["add(conversationId, Message/List)"] --> B["MessageWindowChatMemory"]
    B --> C["Đọc các message hiện có"]
    C --> D["Ghép message mới và áp dụng cửa sổ"]
    D --> E["ChatMemoryRepository.saveAll"]
    E --> F[("RAM / JDBC / kho lưu khác")]
    F --> G["get(conversationId)"]
```

Lưu ý kỹ thuật: với `MessageWindowChatMemory`, khi gọi `add`, implementation **đọc** các thông điệp đang lưu, **tính toán** tập thông điệp sau khi thêm, rồi gọi `saveAll` trên repository. Đây là lý do bộ nhớ giới hạn cửa sổ có thể làm mất những thông điệp ngoài ngữ cảnh đang giữ, ngay cả khi backing store là một database bền vững.

Bảng trách nhiệm:

| Thành phần | Trách nhiệm | Không tự làm |
| --- | --- | --- |
| `ChatMemory.add` | Nhận thông điệp theo conversation ID, áp dụng contract của implementation | Không tự gọi LLM hoặc đánh giá ý nghĩa dữ kiện. |
| `MessageWindowChatMemory` | Giữ cửa sổ ngữ cảnh, loại bớt message theo chính sách | Không bảo đảm lưu trữ đầy đủ mọi lượt vĩnh viễn. |
| `ChatMemoryRepository` | Đọc/ghi những message mà `ChatMemory` yêu cầu lưu | Không mặc nhiên tự chọn bằng semantic search. |
| `VectorStore` | Lưu tài liệu/embedding và tìm kiếm tương đồng nếu hệ thống có cấu hình | Không phải backend mặc định của `ChatMemory.add`. |

**Chat memory khác audit log/chat history.** Nếu cần lưu trọn bản ghi hội thoại để kiểm toán hoặc hiển thị lịch sử, hãy thiết kế một kho lịch sử nghiệp vụ riêng, với quyền truy cập và chính sách retention rõ ràng. Không suy ra rằng `get` luôn trả về toàn bộ cuộc hội thoại từ lúc bắt đầu.

## 6. Cửa sổ ngữ cảnh ảnh hưởng gì đến add?

Với `MessageWindowChatMemory`, việc thêm thông điệp mới có thể khiến thông điệp cũ bị loại khỏi danh sách bộ nhớ. Ví dụ giản lược, giả sử cửa sổ giữ tối đa bốn message và lịch sử gồm hai lượt hoàn chỉnh:

```text
Trước khi thêm:
[U1, A1, U2, A2]                        (4 message)

Thêm một lượt mới:
add(id, [U3, A3])

Sau chính sách cửa sổ:
[U2, A2, U3, A3]                        (4 message)
```

Đây là minh họa không có `SystemMessage`. Trong implementation thực tế:

- `SystemMessage` được xử lý đặc biệt và được ưu tiên giữ khi cắt cửa sổ; nếu thêm một system message mới, các system message cũ có thể được thay thế.
- Tùy version, thuật toán cắt có thể lùi/tiến đến ranh giới `UserMessage` để tránh trả một câu đáp đơn lẻ không có yêu cầu gốc. Vì vậy khi giới hạn lẻ hoặc thông điệp có cấu trúc đặc biệt, kết quả giữ lại có thể khác thao tác cắt `List` theo chỉ số thuần túy.
- `maxMessages` giới hạn **đối tượng message**, không tính theo kích thước token. Một message rất dài vẫn có thể khiến prompt vượt giới hạn của model, dù số message còn ít.

Do đó, hãy kiểm tra bằng `get` sau mỗi tình huống quan trọng. Với hệ thống lớn, còn cần giới hạn token đầu vào, tổng hợp lịch sử hoặc phương án session compaction tùy version Spring AI.

## 7. Thêm thủ công hay để MessageChatMemoryAdvisor tự ghi?

Hai cách sử dụng `ChatMemory` thường gặp có mục tiêu khác nhau.

### 7.1. Ghi thủ công khi điều khiển ChatModel

Với luồng sử dụng `ChatModel` trực tiếp, ứng dụng có thể thêm câu hỏi, lấy lịch sử cho prompt, gọi mô hình rồi thêm câu trả lời:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.messages.UserMessage;

String conversationId = "user-42:session-1";

UserMessage userMessage = new UserMessage("Hãy giải thích ChatMemory.add.");

memory.add(conversationId, userMessage);

ChatResponse response = chatModel.call(
        new Prompt(memory.get(conversationId))
);

if (response.getResult() != null
        && response.getResult().getOutput() != null) {
    memory.add(conversationId, response.getResult().getOutput());
}
```

Đoạn này **giả định** đã có bean `chatModel` và biến `memory` được khởi tạo như phần trước. Trong ứng dụng thực, cần quy định rõ cách xử lý lỗi gọi model: có giữ lại `UserMessage` khi lời gọi thất bại hay không, có cho retry hay không, và làm sao tránh ghi lại nhiều lần.

Phương pháp này hữu ích khi muốn hiểu rõ luồng dữ liệu, dùng `ChatModel` trực tiếp, import nội dung hoặc chủ động quyết định thời điểm ghi.

### 7.2. Tự động ghi bằng Advisor khi dùng ChatClient

`MessageChatMemoryAdvisor` kết hợp với `ChatClient` sẽ tự lấy message trước khi gọi mô hình và cập nhật memory trong vòng đời request, theo cách Advisor được triển khai trong phiên bản đang sử dụng.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

// chatModel và memory được tạo bằng cấu hình ứng dụng.
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
        )
        .build();

String conversationId = "user-42:session-2";

// Nạp hai message cũ một lần trước khi tiếp tục hội thoại.
memory.add(conversationId, List.of(
        new UserMessage("Tôi muốn ví dụ bằng Java."),
        new AssistantMessage("Được, chúng ta sẽ dùng Java.")
));

// Lượt tiếp theo được Advisor tự xử lý.
String answer = client.prompt()
        .user("Hãy cho tôi ví dụ về ChatMemory.add.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

**Tránh ghi trùng:** nếu Advisor đã phụ trách memory, đừng tự gọi `memory.add(conversationId, new UserMessage(...))` cho **chính request đang gửi** rồi để Advisor ghi tiếp cùng lời nói đó. Một câu hỏi có thể xuất hiện hai lần. Ví dụ trên chỉ dùng `add` để **nạp dữ liệu từ các lượt trước**, sau đó để Advisor ghi lượt mới.

`ChatMemory.CONVERSATION_ID` là khóa trong context của Advisor, không phải thao tác xác thực; ứng dụng vẫn phải kiểm tra chủ sở hữu conversation ID. Ở Spring AI 2.1, `MemoryAdvisor.CONVERSATION_ID` là khóa thay thế được tài liệu hướng dẫn, với cùng giá trị context.

### Bảng lựa chọn nhanh

| Tình huống | Nên dùng |
| --- | --- |
| Gọi `ChatModel` trực tiếp, tự xây `Prompt` | `add` thủ công + `get` trước lần gọi + `add` sau phản hồi. |
| Gọi `ChatClient` với memory Advisor | Cho Advisor điều phối việc đọc/ghi lượt hiện tại. |
| Nạp trước một cuộc hội thoại mẫu | `add(id, List<Message>)` trước khi người dùng bắt đầu lượt mới. |
| Khôi phục từ nguồn lịch sử đáng tin | Chuyển đổi dữ liệu thành `Message` có vai trò đúng; xem xét giới hạn cửa sổ và tránh ghi trùng. |
| Muốn tìm sở thích giữa nhiều cuộc hội thoại | Tạo cơ chế bộ nhớ dài hạn riêng, có thể dùng `VectorStore`. |

## 8. Đầu vào hợp lệ, thứ tự và xử lý lỗi

Các thao tác dưới đây thường gây lỗi hoặc hành vi không như mong đợi:

| Tình huống | Hiện tượng | Cách xử lý |
| --- | --- | --- |
| `conversationId` là `null`, rỗng hoặc chỉ chứa khoảng trắng | `IllegalArgumentException` trong `ChatMemory`/`MessageWindowChatMemory` theo kiểm tra đầu vào | Cấp ID hợp lệ, kiểm tra quyền ở máy chủ. |
| `Message` là `null` | Bị từ chối ở overload một message | Tạo `UserMessage`/`AssistantMessage` hợp lệ trước khi gọi. |
| `List<Message>` là `null` hoặc chứa phần tử null | Bị từ chối trong `MessageWindowChatMemory` | Kiểm tra nguồn import, loại dữ liệu hỏng theo quy tắc ứng dụng. |
| Gọi `add` với `List<String>` | Sai kiểu, không biên dịch | Chuyển chuỗi thành các đối tượng triển khai `Message`. |
| Lưu hai lần cùng request | Hội thoại có dữ liệu trùng | Chọn một luồng ghi: thủ công hoặc Advisor; xử lý idempotency khi retry. |
| Trả `get` ít message hơn số đã thêm | Cửa sổ đã loại bớt nội dung cũ | Kiểm tra `maxMessages` và quy tắc cửa sổ; nếu cần lịch sử đầy đủ, xây kho riêng. |
| Restart làm mất dữ liệu | Dùng `InMemoryChatMemoryRepository` | Chọn repository lưu bền và kiểm tra schema/kết nối. |
| Nhiều request ghi đồng thời cùng ID | Có nguy cơ ghi đè hoặc sai thứ tự trong mô hình đọc-sửa-ghi | Điều phối thứ tự theo conversation, khóa/transaction/optimistic versioning nếu backend hỗ trợ. |
| Hai người dùng cùng ID | Có thể lộ hoặc trộn dữ liệu hội thoại | Phân vùng ID, kiểm tra tenant/user và quyền truy cập. |

### Vấn đề tính nhất quán khi thêm nhiều message

`List<Message>` trong một `add` là **một đầu vào cho thuật toán cập nhật memory**. Không mặc định suy ra rằng mọi kho lưu sẽ ghi cả danh sách như một transaction bất khả phân. Với nhiều node ứng dụng cùng sửa một conversation, hai luồng có thể đều đọc bản cũ, sau đó thay phiên ghi kết quả và làm mất một phần cập nhật.

Khi có yêu cầu song song thực sự, hãy xem xét:

- Mỗi conversation có một bộ xử lý tuần tự hoặc queue.
- Repository có phiên bản dữ liệu, optimistic locking hoặc giao dịch phù hợp.
- Retry kèm ID của lượt hội thoại để ngăn bổ sung trùng.
- Có kho lịch sử append-only riêng khi cần truy vết mọi event.

## 9. Quyền riêng tư, chi phí và an toàn ngữ cảnh

`ChatMemory.add` có thể trông như thao tác lưu trữ bình thường, nhưng nội dung vừa ghi thường sẽ được đưa lại vào prompt trong các lượt sau. Vì vậy, việc ghi sai dữ liệu có thể làm tăng chi phí hoặc gây lộ thông tin.

**Quyền riêng tư:** không lưu API key, access token, mật khẩu hoặc dữ liệu nhạy cảm khi không cần thiết. Gắn kho nhớ với chủ sở hữu, thời hạn lưu và khả năng xóa. Cơ chế xác thực/ủy quyền phải thực thi trước khi gọi `add` hoặc `get`; conversation ID chỉ là định danh.

**Chi phí và token:** cửa sổ nhiều message làm tăng prompt token và độ trễ gọi mô hình. Cửa sổ ít message giảm chi phí nhưng mất bối cảnh cũ nhanh hơn. `maxMessages` **không** tương đương giới hạn token; nếu có request dài, cần kiểm soát cả kích thước nội dung.

**Prompt injection:** đừng để dữ liệu do người dùng cung cấp tùy ý trở thành `SystemMessage`. Chỉ dẫn hệ thống phải do ứng dụng tin cậy quản lý. Khi import transcript từ bên ngoài, xác thực vai trò, định dạng và nội dung; hãy xem các message đã lưu là dữ liệu có thể mang chỉ thị không đáng tin.

**Vector Store:** `ChatMemory.add` **không tự sinh embedding** và không tự lưu vào `VectorStore`. Bộ nhớ ngữ nghĩa, RAG hoặc truy xuất sở thích liên phiên cần pipeline/Advisor riêng để trích xuất và tìm nội dung thích hợp; đồng thời áp dụng bộ lọc phân quyền trước khi đưa kết quả vào prompt.

**Tính nhất quán:** thông tin cũ có thể sai. Nếu lưu sở thích của người dùng hoặc sự kiện dài hạn, nên có cơ chế cập nhật, hết hạn và xóa khác với cửa sổ hội thoại thuần túy.

## 10. Bài thực hành: thử từng overload và quan sát cửa sổ

Tạo một chương trình thử với `MessageWindowChatMemory.builder().maxMessages(4).build()` và hai conversation ID, ví dụ `student-a:lab-1` và `student-b:lab-1`.

1. Dùng overload `add(id, Message)` để thêm `U1` và `A1` cho student A; gọi `get(id)` và ghi nhận số lượng, vai trò, thứ tự.
2. Dùng overload `add(id, List<Message>)` để thêm `U2`, `A2` vào ID A. Xác minh lịch sử gồm bốn message đúng thứ tự.
3. Thêm cặp `U3`, `A3`; kiểm tra quy tắc cửa sổ làm giảm thông điệp cũ. Giải thích tại sao `get` không còn toàn bộ transcript.
4. Đọc `get` của student B: ban đầu phải rỗng; thêm một `UserMessage` cho B rồi xác minh không ảnh hưởng bộ nhớ của A.
5. Thử thêm `SystemMessage` được kiểm soát ở một conversation mới và kiểm tra quy tắc bảo toàn/thay thế system message của `MessageWindowChatMemory`.
6. Thay repository in-memory bằng repository lưu bền khi có môi trường thử phù hợp; thử restart và đọc lại, sau đó kiểm tra hoạt động khi hai request thêm message cùng ID.
7. Kết nối `ChatClient` qua `MessageChatMemoryAdvisor` và so sánh kết quả với luồng ghi thủ công. Đảm bảo mỗi lượt hiện tại chỉ được ghi một lần.

Để bài thực hành an toàn, hãy dùng thông điệp giả, không dùng thông tin cá nhân thật và không đưa toàn bộ nội dung memory vào log sản xuất. Có thể kiểm tra số lượng/role thay vì in nguyên văn thông điệp.

### Câu hỏi tự kiểm tra

- Vì sao `add(conversationId, Message)` và `add(conversationId, List<Message>)` không phải là hai cách gọi AI?
- Khi `get` chỉ trả về bốn message dù bạn đã thêm mười message, bạn cần kiểm tra gì?
- Nếu cùng một đoạn hội thoại được ghi qua cả `ChatClient` memory Advisor và mã gọi `add` thủ công, lỗi nào có thể xuất hiện?
- Vì sao một database bền vững không bảo đảm `ChatMemory` chứa toàn bộ lịch sử hội thoại?
- Nếu hai người dùng truyền cùng một `conversationId`, thiết kế backend phải làm gì để cách ly dữ liệu?
- Khi chuyển sang Session Memory, sự khác biệt giữa ghi lại một sự kiện hội thoại và chọn lịch sử đưa vào prompt là gì?

## 11. Chuyển đổi từ ChatMemory sang Session Memory

Từ Spring AI **2.1.0**, nhóm API `ChatMemory` đã được đánh dấu deprecated, dự kiến loại bỏ trong 3.0.0. Tài liệu Spring AI hiện khuyến nghị **Session Memory** cho triển khai mới: session lưu sự kiện theo mô hình append-only, còn cửa sổ/prompt được tạo từ một *view* của session. Cách này làm rõ sự khác biệt giữa **lưu sự kiện** và **chọn ngữ cảnh**.

Ánh xạ khái niệm:

| API Chat Memory trong bài | Hướng Session Memory |
| --- | --- |
| `chatMemory.add(id, message)` | Dùng `SessionService.appendMessage` với session được tạo hoặc tìm qua `findOrCreate`. |
| `chatMemory.add(id, List<Message>)` | Chuyển từng thông điệp/lượt theo trình tự vào session theo API phù hợp; xác nhận hành vi phiên bản đang dùng. |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` nếu cần các message đang hoạt động. |
| `chatMemory.clear(id)` | `sessionService.delete(id)` theo chính sách xóa session. |
| `MessageChatMemoryAdvisor` | Nhóm `SessionAdvisors` cho `ChatClient`. |
| `MessageWindowChatMemory.maxMessages` | Chọn cửa sổ bằng filter như `EventFilter.lastN` hoặc dùng compaction trong session memory. |

Không thay cơ học `add` bằng một lời gọi khác mà bỏ qua xác thực ID, chính sách lưu/xóa, xử lý request song song và định nghĩa rõ “lịch sử đầy đủ” so với “ngữ cảnh hoạt động”.

## Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): hai overload `add`, `ChatMemoryRepository`, `MessageWindowChatMemory` và vòng đời.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): dùng `MessageChatMemoryAdvisor` với conversation ID.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): hướng triển khai thay thế cho dự án mới.
- [Spring AI — ChatMemory.java (mã nguồn)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/ChatMemory.java): chữ ký `add`, `get` và `clear`.
- [Spring AI — MessageWindowChatMemory.java (mã nguồn)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): cách đọc, thêm, áp dụng cửa sổ và ghi qua repository.

