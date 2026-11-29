# Hợp đồng ChatMemory và trách nhiệm quản lý thông điệp được giữ lại

## 1. ChatMemory giải quyết vấn đề gì?

Trong ứng dụng Spring AI, một lời gọi mô hình thường không tự mang theo các tin nhắn của lần gọi trước. Nếu người học nói “Tôi đang dùng Java 17”, sau đó hỏi “Hãy đưa ví dụ đúng với phiên bản của tôi”, ứng dụng phải **chọn, lưu và cung cấp lại** thông tin phù hợp để mô hình hiểu “phiên bản của tôi” là gì.

`ChatMemory` là hợp đồng lập trình để quản lý **phần thông điệp hội thoại được giữ lại làm ngữ cảnh cho các lần tương tác tiếp theo**. Nó nằm trong module **SPRING_AI_MEMORY_ADVISORS**, nơi ta học cách kết hợp `ChatMemory`, `ChatMemoryRepository` và Advisor với `ChatClient`; kiểm soát cửa sổ ngữ cảnh, lưu và truy xuất thông điệp, tích hợp bộ nhớ ngữ nghĩa với Vector Store, đồng thời cân nhắc quyền riêng tư, chi phí và tính nhất quán.

Chủ đề của chương **API bộ nhớ** này tập trung vào **hợp đồng** của `ChatMemory` và trách nhiệm của nó đối với thông điệp còn được giữ. Các cơ chế khác như repository, Advisor và Vector Store được giải thích để làm rõ ranh giới trách nhiệm, không thay thế trọng tâm của bài.

### Mục tiêu

Sau bài học, bạn có thể:

1. Đọc và sử dụng ba thao tác chính của `ChatMemory`: `add`, `get` và `clear`.
2. Giải thích chính xác “thông điệp được giữ lại” nghĩa là gì và vì sao `get` không đồng nghĩa truy xuất **toàn bộ** lịch sử.
3. Phân biệt **chính sách bộ nhớ** với **cơ chế lưu trữ** của `ChatMemoryRepository` và **cách đưa bộ nhớ vào prompt** của Advisor.
4. Dùng `MessageWindowChatMemory` để quan sát thông điệp được thêm, bị loại khỏi cửa sổ và được xóa.
5. Thiết kế ứng dụng an toàn khi nhiều người dùng, nhiều cuộc hội thoại hoặc nhiều request đồng thời.
6. Xác định lúc nào cần kho lịch sử riêng, Session Memory hoặc truy hồi bằng Vector Store.

## 2. Hợp đồng ChatMemory: ba thao tác cốt lõi

Ở các phiên bản Spring AI sử dụng API Chat Memory, hợp đồng cốt lõi có thể hình dung qua chữ ký phương thức sau (lược bỏ chi tiết phụ thuộc phiên bản):

```java
public interface ChatMemory {

    void add(String conversationId, List<Message> messages);

    List<Message> get(String conversationId);

    void clear(String conversationId);
}
```

`Message` là kiểu thông điệp trong Spring AI, bao gồm những loại như `UserMessage`, `AssistantMessage` và `SystemMessage`. `conversationId` xác định **cuộc hội thoại** được thao tác. Mã này là chuỗi do ứng dụng quản lý, **không phải** số thứ tự lượt gọi và không tự chứng minh quyền sở hữu.

| Phương thức | Ý định của caller | Kết quả cần hiểu |
| --- | --- | --- |
| `add(id, messages)` | Đưa một hoặc nhiều thông điệp vào bộ nhớ của hội thoại `id`. | Memory áp dụng **chính sách giữ lại** của implementation trước hoặc trong khi lưu; không cam kết tất cả message cũ sẽ còn mãi. |
| `get(id)` | Lấy các thông điệp **hiện đang được quản lý và giữ lại** cho `id`. | Trả về phần ngữ cảnh được giữ tại thời điểm đọc, **không mặc nhiên** là bản ghi lịch sử đầy đủ. |
| `clear(id)` | Xóa bộ nhớ của hội thoại `id` khỏi kho của memory đó. | Các lần `get` tiếp theo không còn message đã xóa trong memory này; không có nghĩa xóa mọi bản sao ở history, log hoặc Vector Store. |

### 2.1. `add` là thêm thông điệp vào memory, không phải cam kết lưu vĩnh viễn

Ví dụ:

```java
memory.add(conversationId, List.of(
        new UserMessage("Mình đang học Java 17."),
        new AssistantMessage("Mình sẽ dùng ví dụ phù hợp Java 17.")
));
```

Gọi `add` thường làm cho hai message mới trở thành một phần bộ nhớ của `conversationId`. Tuy vậy, nếu implementation giữ cửa sổ tối đa N message, thêm dữ liệu mới có thể làm các message cũ bị loại. Đối với một implementation khác, quy tắc giữ lại có thể là thời gian sống (TTL), tóm tắt, lọc loại message, hoặc chiến lược do ứng dụng tự xây dựng.

**Hợp đồng không đồng nghĩa “append-only audit log”.** Nếu sản phẩm yêu cầu chứng minh chính xác một câu đã được nói trong quá khứ, phải thiết kế chỗ lưu lịch sử có quy tắc ghi và retention phù hợp.

### 2.2. `get` đọc ngữ cảnh được giữ, không bắt đầu một lần gọi LLM

```java
List<Message> retained = memory.get(conversationId);
```

`get` thao tác với memory; nó **không** gửi prompt đến mô hình và không tự thêm thông điệp người dùng mới. Phần trả về có thể rỗng nếu conversation mới, đã `clear`, dữ liệu chưa được ghi, hoặc repository lưu trong RAM bị khởi động lại. Ứng dụng thường chuyển kết quả này tới một Advisor để đưa vào prompt.

Khi kiểm thử, hãy **đọc các message** bằng `get` để xác minh trạng thái lưu, thay vì chỉ đoán qua câu trả lời của model. Model có thể trả lời đúng ngẫu nhiên dù thiếu memory, hoặc trả lời sai dù thông tin đã có trong ngữ cảnh.

Một kết quả `List<Message>` nên được coi là **ảnh chụp logic của bộ nhớ tại thời điểm đọc**. Không chỉnh trực tiếp list với kỳ vọng repository tự được cập nhật; khi muốn đổi nội dung đang giữ, dùng API có chủ đích hoặc thiết kế cơ chế nghiệp vụ phù hợp.

### 2.3. `clear` đặt lại memory của một conversation

```java
memory.clear(conversationId);
List<Message> afterClear = memory.get(conversationId);
System.out.println(afterClear.isEmpty());
```

Trong ví dụ đơn giản, đoạn mã trên in ra `true`. Điều đó chỉ chứng minh memory đang đọc **không còn thông điệp cũ** của ID này. Nếu ứng dụng còn lưu bản ghi trong cơ sở dữ liệu lịch sử, lưu embedding trong Vector Store hoặc ghi dữ liệu vào log, `clear` **không tự xóa** những nơi đó.

Không gọi `clear` tùy tiện trong các lần hỏi đáp bình thường: nếu xóa ngay sau lượt một, lượt hai sẽ không có ngữ cảnh trước đó. Chỉ dùng khi người dùng tạo một hội thoại mới, yêu cầu xóa memory hoặc chính sách sản phẩm quyết định kết thúc/ngắt ngữ cảnh.

### 2.4. Những điều hợp đồng không hứa hẹn

Chỉ từ ba phương thức này, ta **không thể suy ra**:

- Mọi thông điệp đã từng đến ứng dụng đều được lưu.
- Dữ liệu còn tồn tại sau khi tiến trình tắt.
- `add` từ nhiều luồng đồng thời trên cùng ID được xử lý nguyên tử và đúng thứ tự.
- Ngữ cảnh được giới hạn token hay bảo đảm luôn nằm trong context window của mô hình.
- Thông tin được phân quyền tự động theo user/tenant.
- Một lần `get` luôn cho cùng kết quả dù có thao tác ghi/xóa đồng thời.
- `Message` từ mọi vòng tool calling đều có mặt; điều này phụ thuộc cách Advisor và phiên bản xử lý.

Các thuộc tính này phải được thiết kế và xác minh từ **implementation, repository, Advisor và ứng dụng nghiệp vụ**.

## 3. Ranh giới trách nhiệm giữa các thành phần

`ChatMemory` nằm ở giữa chính sách ngữ cảnh và tầng lưu trữ; nó không trực tiếp gọi LLM. Sơ đồ sau mô tả một đường đi phổ biến:

```mermaid
flowchart TD
    USER["Người dùng gửi câu hỏi"] --> CLIENT["ChatClient"]
    CLIENT --> ADV["MessageChatMemoryAdvisor"]
    ADV -->|"get(conversationId)"| MEMORY["ChatMemory"]
    MEMORY <-->|"đọc / ghi thông điệp còn giữ"| REPO[("ChatMemoryRepository")]
    MEMORY -->|"các message đã chọn"| ADV
    ADV --> PROMPT["Prompt có lịch sử gần đây"]
    PROMPT --> MODEL["ChatModel / LLM"]
    MODEL --> ADV
    ADV -->|"add(conversationId, ...)"| MEMORY
    ADV --> CLIENT
    CLIENT --> USER

    USER -. "sự kiện nghiệp vụ" .-> HISTORY[("Kho chat history riêng (nếu cần)")]
```

| Thành phần | Trách nhiệm | Không nên giao cho thành phần này |
| --- | --- | --- |
| `ChatMemory` | Cung cấp API `add/get/clear` và áp dụng chính sách quản lý message được giữ lại. | Gọi model, xác thực người dùng, tự quản lý nhật ký nghiệp vụ đầy đủ. |
| `MessageWindowChatMemory` | Implementation của `ChatMemory` giữ cửa sổ message gần đây. | Đảm bảo retention vĩnh viễn hoặc giới hạn token tuyệt đối. |
| `ChatMemoryRepository` | Lưu, đọc, xóa trạng thái message mà memory yêu cầu. | Quyết định tất cả các message lịch sử phải tồn tại mãi. |
| `MessageChatMemoryAdvisor` | Liên kết `ChatClient` với memory trước/sau lời gọi để đưa ngữ cảnh vào prompt và lưu tương tác được hỗ trợ. | Đóng vai trò cơ chế cấp quyền hay kho audit đầy đủ. |
| `ChatClient` / `ChatModel` | Xây dựng request và gọi mô hình. | Tự ghi nhớ lâu dài giữa các request khi không có cơ chế memory/session. |
| Kho chat history nghiệp vụ | Lưu vết chính xác theo quy tắc sản phẩm, hỗ trợ tìm kiếm/xuất lịch sử/kiểm toán. | Tự quyết định toàn bộ history có nên gửi vào prompt hay không. |

Một phân biệt đặc biệt dễ nhầm:

> **Có persistence không đồng nghĩa có history đầy đủ.** Một `JdbcChatMemoryRepository` có thể lưu bền vững **trạng thái message đang được giữ** qua nhiều lần restart, nhưng `MessageWindowChatMemory` vẫn có thể loại các message cũ khi vượt giới hạn.

Vì thế, nếu muốn “xem lại tất cả 500 lượt”, không dùng `chatMemory.get(id)` như một lời bảo đảm đủ dữ liệu. Với yêu cầu đó, ứng dụng cần kho lịch sử riêng, hoặc đánh giá kiến trúc Session Memory theo tiêu chí lưu giữ và xuất dữ liệu của sản phẩm.

## 4. Thế nào là “thông điệp được giữ lại”?

Giả sử một cuộc hội thoại có các thông điệp:

| Message | Nội dung tóm tắt |
| --- | --- |
| U1 | User: “Mình dùng Java 17.” |
| A1 | Assistant trả lời về Java 17. |
| U2 | User hỏi về Spring Boot. |
| A2 | Assistant trả lời Spring Boot. |
| U3 | User hỏi về `ChatClient`. |
| A3 | Assistant giải thích `ChatClient`. |

Với một cửa sổ chỉ giữ **4 message gần đây**, sau khi thêm đủ 6 message, bộ nhớ thường còn **U2, A2, U3, A3** (giả sử toàn bộ là cặp user/assistant thông thường, không có system/tool message và implementation đang áp dụng cửa sổ như mô tả).

“U1 đã từng được gửi đến model” là sự thật về **lịch sử hoạt động**, nhưng “U1 vẫn nằm trong memory” có thể là **sai**. Nếu người dùng hỏi lại “Tôi đang dùng Java phiên bản nào?”, `get` không còn cung cấp U1 để Advisor truyền cho model.

### 4.1. Message window và context window khác nhau

Hai loại cửa sổ mang ý nghĩa khác nhau:

- **Message window** (`maxMessages`): một **số lượng message** được implementation memory giữ lại.
- **Model context window**: giới hạn **token** của mỗi lần suy luận. Prompt còn chứa system instructions, câu hỏi hiện tại, dữ liệu RAG, kết quả tool và phần token dự kiến dành cho đầu ra.

Ví dụ, một message chứa đoạn mã dài có thể tốn hàng nghìn token; 10 message như vậy vẫn có thể quá lớn. Chỉ tăng hoặc giảm `maxMessages` không cho bạn một ngân sách token chính xác.

### 4.2. SystemMessage và ranh giới lượt

`MessageWindowChatMemory` có các quy tắc riêng dành cho `SystemMessage` và việc chọn/loại message theo cửa sổ; ở một số phiên bản Spring AI, system message được giữ ưu tiên và việc cắt chọn tuân theo ranh giới lượt. Vì thế, **không nên viết kiểm thử mặc định rằng mọi tình huống đều phải có đúng N message khi cấu hình `maxMessages(N)`**.

Khi thiết kế:

1. Xác định phiên bản Spring AI và implementation cụ thể.
2. Kiểm tra `get(id)` trả lại những loại message nào sau mỗi `add`.
3. Tránh liên tục ghi các system instructions chứa secrets vào memory.
4. Tính token thực tế trước khi gọi model nếu cần bảo đảm không vượt giới hạn.

## 5. Thực hành trực tiếp hợp đồng add/get/clear

Ví dụ dưới đây sử dụng API của dòng Spring AI có `ChatMemory` và `MessageWindowChatMemory`. Các phiên bản mới có thể ưu tiên Session Memory; phần tương thích được nhắc ở mục 11.

### 5.1. Tạo bộ nhớ và repository trong RAM

Ta chọn `InMemoryChatMemoryRepository` để thử nghiệm không cần database:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class ChatMemoryContractDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String conversationId = "lesson-" + UUID.randomUUID();

        // Lượt 1: hai message
        memory.add(conversationId, List.of(
                new UserMessage("Mình đang học Java 17."),
                new AssistantMessage("Mình sẽ dùng ví dụ Java 17.")
        ));
        printMemory(memory, conversationId, "Sau lượt 1");

        // Lượt 2: thêm hai message
        memory.add(conversationId, List.of(
                new UserMessage("Giải thích ChatClient là gì."),
                new AssistantMessage("ChatClient giúp xây dựng lời gọi model.")
        ));
        printMemory(memory, conversationId, "Sau lượt 2");

        // Lượt 3: vượt giới hạn maxMessages(4)
        memory.add(conversationId, List.of(
                new UserMessage("ChatMemory có phương thức nào?"),
                new AssistantMessage("Có add, get và clear.")
        ));
        printMemory(memory, conversationId, "Sau lượt 3");

        // Xóa memory của cuộc hội thoại này
        memory.clear(conversationId);
        System.out.println("Rỗng sau clear: "
                + memory.get(conversationId).isEmpty());
    }

    private static void printMemory(
            ChatMemory memory, String conversationId, String label) {

        List<Message> retained = memory.get(conversationId);
        System.out.printf("%s (%d message):%n", label, retained.size());
        for (Message message : retained) {
            System.out.printf("  %s: %s%n",
                    message.getMessageType(), message.getText());
        }
    }
}
```

Ví dụ này **không gọi LLM** và không cần API key. Ta trực tiếp thêm các đối tượng message để phân biệt hành vi của hợp đồng memory với chất lượng phản hồi của mô hình.

### 5.2. Phân tích kết quả kỳ vọng

Trong tình huống chỉ có ba cặp user/assistant và giới hạn bốn message:

| Thời điểm | Dữ liệu còn trong memory | Ý nghĩa |
| --- | --- | --- |
| Sau lượt 1 | U1, A1 | Chưa vượt giới hạn. |
| Sau lượt 2 | U1, A1, U2, A2 | Vừa đủ bốn message. |
| Sau lượt 3 | U2, A2, U3, A3 | Cặp cũ nhất không còn trong cửa sổ. |
| Sau `clear` | Rỗng | Cuộc hội thoại không còn message trong memory này. |

Khi chạy với phiên bản có quy tắc cắt theo lượt, kết quả của ví dụ vẫn minh họa đúng bản chất: **memory được phép bỏ thông điệp cũ để giữ cửa sổ ngữ cảnh**. Với `SystemMessage` hoặc tool message, cần quan sát trực tiếp kết quả và đọc chính sách implementation tương ứng.

### 5.3. `get` không được dùng như cách sửa bộ nhớ

Đoạn sau dễ gây hiểu lầm:

```java
List<Message> messages = memory.get(conversationId);
messages.clear(); // Không phải cách xóa bộ nhớ của conversation!
```

Dù `List` có cho phép chỉnh sửa hay không, thay đổi collection do `get` trả về **không phải lời gọi hợp đồng** để cập nhật repository. Muốn xóa memory, dùng `memory.clear(conversationId)`. Muốn ghi thông điệp, dùng `memory.add(conversationId, messages)` theo quy tắc của implementation.

Không sửa trực tiếp object message/lists được trả về trong mã ứng dụng rồi kỳ vọng repository phản ánh thay đổi đó.

## 6. Từ ChatMemory thuần sang ChatClient + Advisor

Trong ứng dụng thật, người dùng gửi lời nhắn tới `ChatClient`, không gọi `ChatMemory.add` bằng tay ở mỗi request. Advisor đảm nhiệm liên kết:

1. Nhận `conversationId` của request.
2. Gọi `chatMemory.get(conversationId)` để lấy thông điệp còn giữ.
3. Đưa những thông điệp phù hợp vào prompt.
4. Sau khi có kết quả, cập nhật memory theo quy tắc của Advisor.

### 6.1. Cấu hình mẫu với Spring Boot

Ví dụ sau giả định dự án đã có `ChatModel` do starter của model provider tạo ra:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

### 6.2. Truyền mã hội thoại cho từng lần gọi

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String authorizedConversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` là khóa trong **Advisor context**. `authorizedConversationId` là giá trị đã được tầng nghiệp vụ kiểm tra quyền. Mỗi request cần truyền ID tường minh; không mặc định việc dùng lại cùng một `ChatClient` sẽ tạo trạng thái chung an toàn.

Ví dụ hai lượt:

```java
String id = "conversation-" + java.util.UUID.randomUUID();

String first = assistant.ask(id, "Mình đang học Java 17.");
String second = assistant.ask(id, "Mình đang học phiên bản Java nào?");

System.out.println(first);
System.out.println(second);
```

Model **có thể** trả lời “Java 17” ở lượt hai nhờ ngữ cảnh được Advisor đưa vào. Để kiểm tra liệu memory đã ghi thông điệp hay chưa, hãy dùng `chatMemory.get(id)` và quan sát dữ liệu thực tế.

**Tránh ghi trùng:** khi đã dùng `MessageChatMemoryAdvisor` để tự động quản lý message, không đồng thời `memory.add` các message user/assistant của chính lượt đó trong service trừ khi bạn cố ý thiết kế và kiểm soát việc ghi. Hai đường ghi có thể tạo bản sao trùng, vượt cửa sổ sớm hoặc làm sai thứ tự.

### 6.3. Thay repository không thay đổi mục tiêu của hợp đồng

Nếu muốn memory tồn tại qua restart, có thể thay repository RAM bằng `JdbcChatMemoryRepository` hoặc lựa chọn bền vững được hỗ trợ trong phiên bản đang dùng. Phần còn lại của ứng dụng vẫn giao tiếp với `ChatMemory` qua `add/get/clear`; Spring AI xử lý các thao tác repository phía sau.

Tuy nhiên:

- Repository bền vững chỉ lưu **trạng thái do memory chọn giữ**.
- `maxMessages(20)` vẫn cho phép message cũ bị loại.
- Không có cơ chế cấp quyền tự động chỉ vì dữ liệu được lưu trong database.
- Việc chuyển repository không tự di chuyển các message đã nằm ở repository cũ.

## 7. Hợp đồng không phải nhật ký lịch sử đầy đủ

Một sản phẩm thường có **hai nhu cầu độc lập**:

1. **Ngữ cảnh để trả lời:** giữ đủ thông tin để câu hỏi hiện tại có nghĩa, nhưng cần giới hạn chi phí và token.
2. **Lịch sử để tra cứu:** lưu chính xác các sự kiện đã diễn ra, có thứ tự, thời điểm, chủ sở hữu, khả năng tìm kiếm và quy tắc retention.

Nếu lưu lịch sử đầy đủ, hãy thiết kế kho dữ liệu nghiệp vụ độc lập hoặc chọn cơ chế session phù hợp. Ví dụ bảng `conversation_message`:

| Trường | Mục đích |
| --- | --- |
| `message_id` | Nhận diện một bản ghi, chống ghi trùng khi retry. |
| `tenant_id`, `user_id` | Phân quyền người sở hữu. |
| `conversation_id` | Nhóm thông điệp vào đúng hội thoại. |
| `sequence_number` | Giữ thứ tự ổn định giữa các message. |
| `role`, `content` | Vai trò và nội dung tin nhắn. |
| `created_at`, `status` | Thời gian và trạng thái xử lý. |

Trong HTTP service, có thể ghi message mới vào kho lịch sử, gọi model và ghi tiếp phản hồi. Nhưng khi xảy ra timeout, retry hoặc streaming dở dang, ứng dụng phải lưu trạng thái và chống trùng để tránh lịch sử thiếu hoặc sai thứ tự. Việc ghi ở kho nghiệp vụ và `ChatMemoryRepository` **không mặc định nằm trong một transaction**.

Ví dụ, người dùng có thể yêu cầu “Xuất toàn bộ tin nhắn từ tháng trước”. Khi đó, truy vấn kho **history**, không dựa vào `get` của memory window. Nếu cần đưa một đoạn lịch sử cụ thể vào prompt, ứng dụng sẽ chọn đoạn liên quan và gửi model, vẫn chịu giới hạn context window.

## 8. Chính sách giữ lại: lựa chọn và hệ quả

| Chiến lược | Khi phù hợp | Đánh đổi cần lưu ý |
| --- | --- | --- |
| Giữ N message gần đây | Hội thoại ngắn, hỗ trợ các câu hỏi nối tiếp | Thông tin cũ có thể bị loại, N không tương ứng token. |
| Giữ đến khi hết TTL | Phiên hỗ trợ tạm thời, giảm retention | Hết thời gian có thể làm mất ngữ cảnh đang cần. |
| Tóm tắt các lượt cũ | Hội thoại dài, muốn giảm token | Tóm tắt có thể bỏ sót chi tiết, không phải bằng chứng nguyên văn. |
| Lưu lịch sử đầy đủ riêng | Xuất lịch sử, tra cứu chính xác, kiểm toán | Tăng dung lượng, yêu cầu phân quyền và chính sách dữ liệu. |
| Truy hồi ngữ nghĩa với Vector Store | Tìm sở thích hoặc sự kiện cũ theo ý nghĩa | Có nguy cơ truy hồi nhầm, lỗi thời hoặc bỏ sót nội dung. |

**Vector Store không làm thay đổi hợp đồng `ChatMemory`.** Nó là thành phần giúp truy hồi thông tin liên quan bằng embedding. Trong Spring AI, các Advisor như `VectorStoreChatMemoryAdvisor` có thể hỗ trợ bộ nhớ ngữ nghĩa; tuy nhiên cần bảo đảm bộ lọc user/tenant, độ mới của dữ kiện, quyền xóa và bảo vệ khỏi nội dung truy hồi không đáng tin.

Một tình huống:

- Ngày 1: “Mình đang dùng Java 17.”
- Ngày 10: “Mình đã chuyển sang Java 21.”
- Ngày 20: “Viết ví dụ cho Java mình đang dùng.”

Nếu chỉ lấy một đoạn có similarity cao, hệ thống có thể chọn Java 17 đã lỗi thời. Chính sách bộ nhớ dài hạn nên có **timestamp**, quy tắc thay thế giá trị cũ và nguồn dữ liệu; `add/get/clear` đơn thuần không giải quyết vấn đề mâu thuẫn nghiệp vụ này.

## 9. Quyền riêng tư, định danh và an toàn khi triển khai

### 9.1. Mã hội thoại không phải cơ chế xác thực

Ví dụ nguy hiểm là dùng chung `conversationId = "default"` cho mọi request. Khi đó, các lượt của nhiều người dùng có thể cùng truy cập một memory. Một mã UUID khó đoán giúp giảm khả năng đoán ID nhưng **không thay thế** kiểm tra quyền truy cập.

Thực hành cần có:

- Tạo và quản lý mã hội thoại phía server.
- Ánh xạ `conversationId` tới `userId`/`tenantId`.
- Kiểm tra quyền đọc, ghi và xóa trước `get/add/clear` hoặc trước request sử dụng Advisor.
- Lọc đúng tenant/user khi truy hồi Vector Store.
- Kiểm soát dữ liệu nhạy cảm trong memory, history, trace, log và bản sao lưu.

### 9.2. `clear` và yêu cầu xóa dữ liệu

Người dùng yêu cầu “Quên cuộc hội thoại này” có thể mang ý nghĩa nghiệp vụ rộng hơn việc gọi `memory.clear(id)`. Hãy xác định liệu phải xóa **chat memory**, **chat history**, **vector embeddings**, **cache**, **log** hay các bản sao lưu theo chính sách áp dụng. Thiết kế xóa cần tránh việc lần truy hồi sau vô tình đưa dữ kiện người dùng đã yêu cầu loại bỏ trở lại prompt.

### 9.3. Ghi đồng thời và mất cập nhật

Giả sử hai request A và B cùng dùng `conversationId` và cùng đọc trạng thái cũ, rồi đều ghi message mới. Tùy implementation và repository, thao tác cập nhật có thể dựa trên quá trình đọc–sửa–lưu, dẫn đến thứ tự không mong muốn hoặc mất dữ liệu của một request.

Không coi ba phương thức của `ChatMemory` là lời bảo đảm **thread-safe và transactional** trong mọi tình huống. Với ứng dụng có request đồng thời trên một hội thoại, cân nhắc tuần tự hóa công việc theo conversation, giao dịch/đồng bộ có hỗ trợ từ repository và kiểm thử thực tế các trường hợp retry, streaming hoặc tool calling.

## 10. Kiểm thử hành vi thay vì chỉ kiểm tra câu trả lời LLM

Một kịch bản kiểm thử memory đáng tin nên quan sát cả trạng thái message:

| Kiểm thử | Cách thực hiện | Điều cần xác minh |
| --- | --- | --- |
| Hội thoại mới | `get(idMoi)` | Không có message trước đó. |
| Thêm thông điệp | `add(id, List.of(user, assistant))` | `get(id)` phản ánh dữ liệu đang giữ theo policy. |
| Phân tách hội thoại | `add(idA, ...)`, sau đó `get(idB)` | Không lẫn dữ liệu A sang B. |
| Vượt cửa sổ | Thêm nhiều lượt hơn `maxMessages` | Các message cũ được xử lý theo policy. |
| Xóa bộ nhớ | `clear(idA)` | `get(idA)` rỗng, `idB` vẫn độc lập. |
| Khởi động lại | Dùng lần lượt RAM và repository bền vững | Đối chiếu hành vi giữ trạng thái theo repository. |
| Hai request cùng ID | Gửi request đồng thời | Kiểm tra thứ tự, trùng message và mất cập nhật. |

**Lưu ý:** đây là ma trận quan sát, không phải bảo đảm mọi implementation có cùng kết quả chính xác. Test nên chạy trên đúng Spring AI version và repository đang triển khai.

### Bài tập A — Giới hạn cửa sổ

Dùng chương trình `ChatMemoryContractDemo`; thay `maxMessages(4)` bằng `maxMessages(2)` rồi `maxMessages(6)`. Sau mỗi lượt `add`, in các message từ `get`. Giải thích vì sao kết quả thay đổi dù `conversationId` không thay đổi.

### Bài tập B — Độc lập giữa hai cuộc hội thoại

Tạo `conversationA` và `conversationB`. Thêm message về Java 17 vào A, về Java 21 vào B. Dùng `get` xác nhận dữ liệu không trộn. Gọi `clear(conversationA)` và chứng minh B vẫn còn dữ liệu.

### Bài tập C — Memory và history

Thiết kế sơ đồ lưu trữ để vừa giữ bốn message gần đây cho LLM, vừa cho phép người dùng tải toàn bộ 100 lượt. Đặt tên rõ kho nào chịu trách nhiệm **ngữ cảnh** và kho nào chịu trách nhiệm **lịch sử**; trình bày cách xóa dữ liệu khi người dùng yêu cầu.

### Bài tập D — Điểm phát sinh chi phí

Cho mỗi message có kích thước rất dài. So sánh số message được giữ và số token thực tế của prompt. Đề xuất giới hạn độ dài input, chính sách tóm tắt, lựa chọn đoạn truy hồi và cách theo dõi token theo từng request.

### Bài tập E — Luồng Advisor

Gắn `MessageChatMemoryAdvisor` vào `ChatClient` và thực hiện hai lượt cùng ID. Kiểm tra `get(id)` sau từng lượt. Sau đó đổi ID cho lượt hai. Giải thích vì sao kết quả phải dựa trên trạng thái memory và mã định danh, không chỉ dựa trên câu trả lời ngẫu nhiên của model.

## 11. Lưu ý phiên bản Spring AI

API `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` là trọng tâm khi học cách quản lý message của các dự án Spring AI sử dụng Chat Memory. Từ **Spring AI 2.1.0**, tài liệu đánh dấu một số API Chat Memory cũ là *deprecated*, đồng thời giới thiệu **Session Memory** với `SessionService`, `SessionRepository` và `SessionAdvisors` như hướng kiến trúc mới.

Session Memory tập trung vào **event log** của hội thoại và việc tạo **view** để đưa vào prompt; điều này có thể giúp phân biệt rõ hơn dữ liệu sự kiện đã ghi với tập message được lựa chọn làm ngữ cảnh. Nếu đang triển khai hệ thống mới hoặc nâng cấp, hãy đọc tài liệu của **đúng phiên bản** trước khi sao chép import hoặc chọn dependency.

Về mặt tư duy, kiến thức từ bài học vẫn áp dụng:

- **Một nơi lưu** không mặc nhiên là **một bộ lịch sử đầy đủ**.
- **Bộ nhớ được giữ** không mặc nhiên đã được model nhận, nếu chưa có Advisor/cơ chế đưa vào prompt.
- **Một mã hội thoại** không thay thế kiểm tra quyền sở hữu dữ liệu.
- **Quy tắc retention, chi phí token và xóa dữ liệu** phải được định nghĩa cụ thể trong ứng dụng.

## 12. Tóm tắt trọng tâm

1. `ChatMemory` cung cấp hợp đồng thao tác **`add`, `get`, `clear`** theo `conversationId`.
2. Trách nhiệm chính của nó là quản lý **message còn được giữ lại làm ngữ cảnh**; hợp đồng không hứa hẹn giữ mọi lượt vĩnh viễn.
3. `MessageWindowChatMemory` áp dụng chính sách cửa sổ theo số message; `ChatMemoryRepository` lưu dữ liệu hiện được memory quản lý; Advisor đưa dữ liệu vào lời gọi `ChatClient`.
4. `get` trả về trạng thái memory hiện tại, không chứng minh lịch sử đầy đủ; `clear` xóa memory tương ứng, không tự xóa các bản sao ở hệ thống khác.
5. Ứng dụng thực tế còn phải kiểm soát quyền truy cập, đồng thời, token budget, thời hạn lưu giữ và dữ liệu truy hồi từ Vector Store.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, repository và chính sách lưu giữ.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): vai trò của Advisor khi xây dựng prompt và lưu memory.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cấu hình `ChatClient`, Advisor và tham số của request.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): kiến trúc session mới và lựa chọn thay thế cho API memory cũ.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): đối chiếu thay đổi giữa các phiên bản.
