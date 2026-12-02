# Đăng ký Advisor mặc định bằng defaultAdvisors

## 1. Vì sao cần đăng ký Advisor mặc định?

Giả sử bạn xây dựng một trợ giảng lập trình bằng Spring AI. Người học gửi hai câu:

1. “Mình đang học Java 21. Hãy giải thích thật ngắn.”
2. “Giờ hãy cho ví dụ phù hợp với phiên bản Java mình đang dùng.”

Ở câu thứ hai, model phải nhận lại dữ kiện **Java 21** mới có cơ sở trả lời theo đúng ngữ cảnh. Một lời gọi `ChatModel` riêng lẻ thường không tự giữ được thông tin ở request trước. Ứng dụng cần một cơ chế đọc và đưa các thông điệp đã lưu vào prompt. Trong Spring AI, `MessageChatMemoryAdvisor` thực hiện chức năng đó khi được kết hợp với `ChatMemory`.

Trong chương **Tích hợp ChatClient** của module **SPRING_AI_MEMORY_ADVISORS**, ta sẽ tập trung vào phương thức **`defaultAdvisors(...)`**: đăng ký Advisor ngay lúc dựng `ChatClient`, để mọi lời gọi tạo từ client ấy đi qua cùng một chuỗi Advisor đã cấu hình. Đây là bước kết nối thực tế giữa `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, bộ nhớ cửa sổ và những cơ chế truy hồi như Vector Store. Khi triển khai, vẫn phải kiểm soát quyền riêng tư, chi phí token và tính nhất quán giữa các cuộc hội thoại.

**Sau bài học, bạn có thể:**

- Phân biệt Advisor **mặc định ở cấp ChatClient** với Advisor hoặc tham số bổ sung **ở cấp từng request**.
- Đăng ký `MessageChatMemoryAdvisor` bằng `defaultAdvisors(...)` theo các dạng overload phổ biến.
- Giải thích vì sao đăng ký Advisor mặc định **không có nghĩa** cấu hình một `conversationId` chung cho tất cả người dùng.
- Cấu hình một bean `ChatClient`, gọi hai lượt bằng cùng ID rồi kiểm tra phần memory thực sự được lưu.
- Kết hợp Advisor quản lý memory với Advisor truy hồi RAG/Vector Store và hiểu vai trò của `getOrder()`.
- Nhận diện lỗi đăng ký thiếu Advisor, quên ID, ghi trùng message, leak thông tin trong log, nhầm thứ tự Advisor và vấn đề xử lý đồng thời.
- Nhận biết API thay thế bằng `SessionAdvisors` ở Spring AI 2.1+.

> **Phạm vi phiên bản:** mã thực hành chính dùng `ChatMemory` và `MessageChatMemoryAdvisor` của dòng Spring AI 1.x/2.x. Tài liệu Spring AI 2.1.0 đánh dấu `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` là *deprecated*, dự kiến loại bỏ ở 3.0.0 để chuyển sang **Session Memory**. Mục tiêu học thuật về `defaultAdvisors(...)` vẫn áp dụng cho Session Advisors; mục 11 trình bày cách chuyển đổi.

## 2. Advisor hoạt động ở đâu trong ChatClient?

Advisor là một thành phần nằm trong pipeline gọi model. Nó có thể quan sát/chỉnh request, nạp thông tin từ memory hoặc kho tài liệu, kiểm tra dữ liệu, ghi nhận trạng thái rồi quan sát response khi model trả về.

Ví dụ `MessageChatMemoryAdvisor`:

```mermaid
sequenceDiagram
    autonumber
    participant U as Ứng dụng
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant L as ChatModel/LLM
    U->>C: prompt().user(...).advisors(id).call()
    C->>A: Request + Advisor context
    A->>M: get(conversationId)
    M-->>A: Message còn giữ
    A->>L: Prompt gồm câu mới + memory được chọn
    L-->>A: Model response
    A->>M: add(conversationId, các message phù hợp)
    A-->>C: Response đã qua Advisor
    C-->>U: Nội dung câu trả lời
```

Điều cần phân biệt:

- **`ChatClient`** xây dựng lời gọi; nó không tự trở thành kho lịch sử.
- **`ChatMemory`** quản lý các message còn giữ theo `conversationId`, có thể áp dụng cửa sổ giới hạn số message.
- **`ChatMemoryRepository`** là tầng lưu/đọc message cho memory, ví dụ trong RAM hoặc JDBC/NoSQL.
- **`MessageChatMemoryAdvisor`** kết nối memory vào request/response của `ChatClient`.
- **`defaultAdvisors(...)`** đăng ký Advisor để client sử dụng trong **các lần gọi sau**; nó không thực hiện lời gọi model tại thời điểm đăng ký.

Khi đã đăng ký memory Advisor, ứng dụng **không phải tự gọi `chatMemory.get(id)` và ghép mọi message vào prompt** ở mỗi request. Việc tự nối lịch sử lần nữa có thể gây trùng message và tốn token. `get(id)` vẫn hữu ích khi kiểm tra hoặc cần một chức năng quản trị riêng.

## 3. Phân biệt defaultAdvisors và advisors

`ChatClient.Builder` cung cấp các overload của `defaultAdvisors(...)`. `ChatClientRequestSpec` có `advisors(...)` dùng trong một request cụ thể.

| Phương thức | Nơi gọi | Ý nghĩa |
| --- | --- | --- |
| `.defaultAdvisors(advisor1, advisor2)` | Khi dựng `ChatClient` | Đăng ký những Advisor dùng mặc định cho các request từ client này. |
| `.defaultAdvisors(List<Advisor>)` | Khi dựng `ChatClient` | Cùng ý nghĩa, nhưng nhận một danh sách Advisor được tạo sẵn. |
| `.defaultAdvisors(spec -> spec.advisors(...))` | Khi dựng `ChatClient` | Cấu hình Advisor qua `AdvisorSpec`; có thể đặt tham số ngữ cảnh mặc định khi thực sự có giá trị dùng chung. |
| `.advisors(advisor)` | Trên `chatClient.prompt()` | Thêm/cấu hình Advisor cho request cụ thể theo cách API hỗ trợ. |
| `.advisors(spec -> spec.param(key, value))` | Trên `chatClient.prompt()` | Đặt dữ liệu vào **Advisor context của request này**, ví dụ ID hội thoại. |

Đăng ký Advisor mặc định là cách tiện lợi khi **mọi lời gọi của client đều phải có cùng một middleware**. `advisors(...)` trên request dùng cho **dữ liệu thay đổi theo request** hoặc Advisor chỉ cần ở một lời gọi.

Đối với memory Advisor, một quy tắc quan trọng:

> **Đăng ký Advisor ở cấp client; cung cấp `conversationId` ở cấp từng request.** Không biến client dùng chung thành một “hội thoại mặc định” duy nhất.

Ví dụ cấu hình chuẩn:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String answer = chatClient.prompt()
        .user("Mình đang học Java phiên bản nào?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`ChatMemory.CONVERSATION_ID` là **tên khóa** trong Advisor context; `conversationId` là **giá trị** của hội thoại hiện tại. Đặt ID vào chuỗi `.user(...)` hoặc khai báo một biến Java ở ngoài request **không thay thế** lời gọi `.advisors(a -> a.param(...))`.

Ở phiên bản Spring AI hiện hành, **mọi request dùng memory Advisor phải cung cấp mã tường minh**. Thiếu khóa này sẽ phát sinh `IllegalArgumentException`. `ChatMemory.DEFAULT_CONVERSATION_ID` và `MessageChatMemoryAdvisor.Builder.conversationId(...)` đã bị loại khỏi API các phiên bản mới.

## 4. Cấu hình Spring Boot với một ChatClient dùng chung

Ví dụ sau giả định dự án Spring Boot đã có một bean `ChatModel` do starter model tương ứng cung cấp; khi chạy thật cần cấu hình provider và credentials hợp lệ. Để tập trung vào `defaultAdvisors(...)`, ta dùng repository **trong bộ nhớ**. Sau đó có thể thay bằng JDBC hoặc NoSQL repository khi cần giữ dữ liệu qua lần khởi động.

### 4.1. Tạo ChatMemory và ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient learningChatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultSystem(
                        "Bạn là trợ giảng lập trình Java. "
                      + "Giải thích bằng tiếng Việt, có ví dụ rõ ràng.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
```

Trong ví dụ:

1. `MessageWindowChatMemory` có cửa sổ tối đa **12 message**, không phải 12 lượt và không phải 12.000 token.
2. Không truyền repository vào builder, nên ví dụ dùng mặc định lưu **trong RAM**. Một restart sẽ mất dữ liệu nếu không có persistence.
3. `MessageChatMemoryAdvisor.builder(chatMemory).build()` tạo **một Advisor** gắn với chính bộ nhớ đã cấu hình.
4. `.defaultAdvisors(...)` đăng ký Advisor này cho client. Sau khi `.build()`, các request từ bean `ChatClient` sẽ chạy qua chuỗi Advisor tương ứng.
5. `.defaultSystem(...)` thiết lập **chỉ dẫn hệ thống chung** cho trợ giảng; đây là một loại thiết lập khác với Advisor và với thông tin theo conversation.

Trong một ứng dụng đã auto-configure bean `ChatMemory` hoặc `ChatClient.Builder`, có thể **tái sử dụng bean sẵn có** thay vì khai báo bản thứ hai. Trước khi thêm `@Bean` riêng, xác định ứng dụng có bao nhiêu bean của mỗi loại; nếu có nhiều `ChatClient` cùng kiểu, dùng tên bean/`@Qualifier` để các service nhận đúng client. Tài liệu này là một phương án cấu hình độc lập, không yêu cầu tạo hai bean memory trùng mục đích.

### 4.2. Khi dùng repository bền vững

Nếu hệ thống có bean `ChatMemoryRepository` do JDBC hoặc MongoDB/Redis/Cassandra/Neo4j starter tạo ra, có thể thay phần memory bằng:

```java
@Bean
ChatMemory chatMemory(ChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
}
```

Đoạn này cần import `org.springframework.ai.chat.memory.ChatMemoryRepository`. Chỉ dùng **một trong hai** phiên bản khai báo `chatMemory`. `ChatClient` và `MessageChatMemoryAdvisor` không đổi vì chúng phụ thuộc vào **hợp đồng memory**, không cần biết repository lưu ở đâu.

Đổi repository từ RAM sang JDBC giúp **message hiện đang được memory giữ lại** có thể sống qua restart. Nhưng `MessageWindowChatMemory` vẫn được phép loại message cũ khi vượt cửa sổ. Muốn lưu toàn bộ lịch sử cần một cơ chế history khác với yêu cầu retention rõ ràng.

## 5. Thực hành: hai lần gọi qua cùng Advisor mặc định

Chúng ta thực hiện hai lượt với cùng một `conversationId` nhưng nội dung câu thứ hai **không lặp lại dữ kiện Java 21**.

### 5.1. Viết service dùng lại bean ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient learningChatClient) {
        this.chatClient = learningChatClient;
    }

    public String ask(String authorizedConversationId, String question) {
        if (authorizedConversationId == null
                || authorizedConversationId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã hội thoại");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Câu hỏi không hợp lệ");
        }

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

Phương thức `ask` **không cần đăng ký lại `MessageChatMemoryAdvisor`**, vì Advisor đã được gắn khi tạo bean `ChatClient`. Request chỉ truyền giá trị `authorizedConversationId` đang thay đổi theo phiên.

Biến có tên `authorizedConversationId` nhằm nhắc rằng **tầng gọi service** phải xác thực người dùng và quyền sở hữu conversation. Việc kiểm tra chuỗi không rỗng **không phải kiểm tra quyền**. Trong sản phẩm thật, server nên xác định và xác thực ID từ phiên đăng nhập hoặc một bản ghi conversation có chủ sở hữu.

### 5.2. Gọi hai lượt

Bạn có thể chạy ví dụ trong một `CommandLineRunner`:

```java
import java.util.UUID;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ConversationDemo {

    @Bean
    CommandLineRunner runConversation(LearningAssistant assistant,
                                      ChatMemory memory) {
        return args -> {
            String conversationId = "lesson-" + UUID.randomUUID();

            String first = assistant.ask(
                    conversationId,
                    "Mình đang học Java 21. Hãy chào mình ngắn gọn.");

            String second = assistant.ask(
                    conversationId,
                    "Mình đang học Java phiên bản nào?");

            System.out.println("conversationId = " + conversationId);
            System.out.println("Lượt 1: " + first);
            System.out.println("Lượt 2: " + second);

            List<Message> retained = memory.get(conversationId);
            System.out.println("Message còn giữ: " + retained.size());
            for (Message message : retained) {
                System.out.printf("%s | %s%n",
                        message.getMessageType(), message.getText());
            }
        };
    }
}
```

Một kết quả **minh họa**, không phải transcript đảm bảo của provider:

```text
conversationId = lesson-3d9c...
Lượt 1: Chào bạn! Chúc bạn học Java 21 thật hiệu quả.
Lượt 2: Bạn đang học Java 21.
Message còn giữ: 4
USER      | Mình đang học Java 21. Hãy chào mình ngắn gọn.
ASSISTANT | Chào bạn! Chúc bạn học Java 21 thật hiệu quả.
USER      | Mình đang học Java phiên bản nào?
ASSISTANT | Bạn đang học Java 21.
```

Với hai lượt user/assistant thông thường, không có tool message được lưu và giới hạn 12 đủ lớn, memory thường có **4 message**. Nội dung trả lời của model có thể khác. Quan trọng hơn câu trả lời là **`memory.get(conversationId)` chứa những message nào**: đây mới là dấu hiệu trực tiếp cho việc Advisor đã ghi memory.

### 5.3. Nếu đổi conversation ID ở lượt hai

Thử:

```java
String firstId = "alice-lesson-" + UUID.randomUUID();
String secondId = "alice-other-" + UUID.randomUUID();

assistant.ask(firstId, "Mình đang học Java 21.");
String result = assistant.ask(
        secondId, "Mình đang học Java phiên bản nào?");
```

Lúc này `MessageChatMemoryAdvisor` đọc **memory của `secondId`**, không phải `firstId`. Mô hình sẽ không có căn cứ từ hai câu trên để biết người dùng ở hội thoại đầu học Java 21. Model có thể đoán được một phiên bản bất kỳ, nên cần **đọc từng memory** để kiểm chứng:

```java
System.out.println(memory.get(firstId).size());
System.out.println(memory.get(secondId).size());
```

Tách biệt này là **tách biệt logic theo ID**, không phải bảo mật tự động. Server vẫn phải xác thực rằng người gọi có quyền đối với ID đó.

## 6. Ba cách đăng ký Advisor mặc định

`ChatClient.Builder` có các overload; chọn cách phù hợp với số lượng Advisor và cấu trúc cấu hình của ứng dụng.

### 6.1. Cách 1 — Truyền một hoặc nhiều Advisor

```java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();
```

Đây là cách đơn giản và rõ ràng cho một Advisor. Khi có nhiều Advisor:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                QuestionAnswerAdvisor.builder(vectorStore).build()
        )
        .build();
```

`QuestionAnswerAdvisor` đến từ phần RAG của Spring AI; cần có bean `VectorStore` và dependency tương ứng. Nó tìm tài liệu liên quan để bổ sung prompt, còn `MessageChatMemoryAdvisor` nạp các message hội thoại đang được giữ. Truyền cùng lúc hai Advisor **không tự tạo Vector Store** và không biến chat history thành embedding.

### 6.2. Cách 2 — Truyền List<Advisor>

```java
import java.util.List;
import org.springframework.ai.chat.client.advisor.api.Advisor;

List<Advisor> defaultAdvisors = List.of(
        MessageChatMemoryAdvisor.builder(chatMemory).build(),
        QuestionAnswerAdvisor.builder(vectorStore).build()
);

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(defaultAdvisors)
        .build();
```

Phù hợp khi hệ thống tạo danh sách Advisor bằng cấu hình hoặc một factory. Mỗi Advisor cần bean/phụ thuộc hợp lệ, và thứ tự thực thi phụ thuộc **`getOrder()`** chứ không nên suy đoán chỉ từ thứ tự viết `List.of(...)`.

### 6.3. Cách 3 — Dùng Consumer<AdvisorSpec>

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(a -> a.advisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                QuestionAnswerAdvisor.builder(vectorStore).build()
        ))
        .build();
```

`AdvisorSpec` hỗ trợ `advisors(...)`, `param(key, value)` và `params(map)`. Có thể đặt một tham số **thực sự chung** khi dựng client. Tuy nhiên, **không** đặt một conversation ID cố định cho ứng dụng nhiều người dùng:

```java
// TRÁNH ở ứng dụng nhiều người dùng:
ChatClient unsafe = ChatClient.builder(chatModel)
        .defaultAdvisors(a -> a
                .advisors(MessageChatMemoryAdvisor.builder(chatMemory).build())
                .param(ChatMemory.CONVERSATION_ID, "default"))
        .build();
```

Nếu mọi request dùng `"default"`, chúng có thể dùng chung cùng một vùng memory. Đối với conversation ID, ưu tiên **cấu hình từ request đã xác thực**.

## 7. Phân biệt Advisor mặc định với Advisor theo request

Bạn có thể dùng một `ChatClient` đã gắn memory mặc định và bổ sung Advisor khác cho một truy vấn đặc biệt.

Ví dụ truy vấn chỉ ở một request cần thêm tài liệu tham khảo:

```java
String answer = chatClient.prompt()
        .user("Dựa trên tài liệu hiện tại, giải thích ChatClient.")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, conversationId)
                .advisors(QuestionAnswerAdvisor.builder(vectorStore).build()))
        .call()
        .content();
```

Ở đây `ChatClient` đã có **memory Advisor mặc định**, còn `QuestionAnswerAdvisor` được khai báo trong lời gọi cụ thể. Đừng đăng ký cùng `QuestionAnswerAdvisor` mặc định rồi lại thêm nó ở mỗi request mà không kiểm tra chuỗi Advisor hiệu lực: truy hồi hoặc ghép nội dung có thể bị lặp, tăng số token và độ trễ.

Khi cần thay đổi vĩnh viễn bộ Advisor cho một nhóm nghiệp vụ, có thể tạo một client phái sinh bằng `chatClient.mutate()`:

```java
ChatClient clientForRag = chatClient.mutate()
        .defaultAdvisors(QuestionAnswerAdvisor.builder(vectorStore).build())
        .build();
```

`mutate()` trả về builder mới dựa trên cấu hình hiện có, thuận tiện để tạo biến thể. **Kiểm tra danh sách Advisor hiệu lực** khi thêm/cập nhật trên client phái sinh để tránh lặp hoặc thiếu Advisor; không giả định một lệnh gọi `mutate()` tự động gắn lại ID hội thoại vào các request.

**Nguyên tắc thiết kế:** dùng một bean `ChatClient` với các default cố định theo chức năng; dùng Advisor context cho dữ liệu động theo request; tách client/bean khi các nhóm nghiệp vụ cần pipeline khác nhau rõ rệt.

## 8. Thứ tự Advisor thực thi: đừng nhầm thứ tự đăng ký với precedence

Khi nhiều Advisor cùng tồn tại, Spring AI sắp xếp theo `Advisor.getOrder()`:

- `getOrder()` có **giá trị thấp hơn** được thực thi **trước** trên đường request.
- Chuỗi Advisor hoạt động như **ngăn xếp**: Advisor đầu tiên trên request là Advisor cuối cùng trên response.
- Nếu hai Advisor có cùng `getOrder()`, thứ tự tương đối giữa chúng không được bảo đảm.

```mermaid
flowchart TD
    IN["Request ChatClient"] --> A["Advisor A: order thấp"]
    A --> B["Advisor B: order cao hơn"]
    B --> MODEL["Model"]
    MODEL --> B2["Advisor B: xử lý response"]
    B2 --> A2["Advisor A: xử lý response"]
    A2 --> OUT["Response trả cho ứng dụng"]
```

### 8.1. Memory và RAG cần được phối hợp

Giả sử câu hỏi là “Dựa trên tài liệu, hãy giải thích API đang dùng hôm trước”. Bộ nhớ hội thoại giúp xác định “API đang dùng” là gì; RAG truy xuất tài liệu phù hợp theo câu hỏi. Nếu muốn kết quả từ memory ảnh hưởng đến truy vấn RAG, cần xem Advisor RAG lấy dữ liệu từ request/context **ở thời điểm nào**, thứ tự `getOrder()` của hai Advisor và cách advisor xây dựng query. Chỉ đưa hai Advisor vào cùng danh sách **không đảm bảo** RAG tự tái viết truy vấn dựa trên history.

Một số chiến lược khả thi:

1. Memory Advisor đọc các lượt gần đây, đưa chúng vào request.
2. Một bước query rewriting chuyên dụng tạo câu hỏi độc lập từ hội thoại khi cần.
3. RAG thực hiện retrieval từ `VectorStore` theo truy vấn đã chuẩn hóa.
4. Model nhận cả ngữ cảnh hội thoại và tài liệu phù hợp.

Spring AI có các Advisor khác nhau cho memory và retrieval; chúng cần được **kết hợp theo hành vi thực tế**, nhất là khi có nhiều người dùng hoặc nhiều nguồn dữ liệu.

### 8.2. Lưu ý ToolCallingAdvisor ở Spring AI 2.1

Ở Spring AI 2.1, `ToolCallingAdvisor` có thứ tự mặc định `Ordered.HIGHEST_PRECEDENCE + 300`; memory Advisor cũ mặc định ở `Ordered.HIGHEST_PRECEDENCE + 200`. Trong cấu hình mặc định, memory nằm **ngoài vòng lặp tool calling**, chỉ ghi lượt user/assistant cuối cùng, không tự lưu toàn bộ các tool-call message trung gian.

Đây là cơ chế phù hợp với nhiều `ChatMemoryRepository` vốn không hỗ trợ đủ các loại tool message. Nếu ứng dụng thực sự cần lưu mọi bước tool, hãy xem **Session Memory** hoặc lịch sử sự kiện độc lập; không chỉ đổi vị trí Advisor rồi tin rằng repository cũ sẽ tự hỗ trợ mọi loại message.

### 8.3. Chỉ định order khi thật sự cần

Spring AI cung cấp API đặt order trên builder của nhiều Advisor. Chẳng hạn với memory Advisor:

```java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 200)
                .build();
```

Đoạn trên cần import `org.springframework.core.Ordered`. Đây chỉ là cách minh họa chọn thứ tự; **không cần đặt lại order khi đã dùng giá trị mặc định**. Khi chủ động đổi order, hãy xác nhận chuỗi Advisor và tác động đến request, response, tool calling và khả năng lưu message.

## 9. Kiểm soát quyền truy cập, chi phí và tính nhất quán

### 9.1. Truyền ID an toàn qua ứng dụng nhiều người dùng

Một `ChatClient` thường được tái sử dụng qua nhiều HTTP request, thread và người dùng. Điều này an toàn về mặt phân chia memory **chỉ khi** mỗi request có ID riêng phù hợp, và server đã kiểm tra quyền:

```text
request: POST /api/conversations/{id}/messages
  |
  +--> xác thực user/tenant từ security context
  +--> đọc conversation {id} từ kho nghiệp vụ
  +--> kiểm tra conversation.owner == authenticatedUser
  +--> gọi LearningAssistant.ask(id, message)
  +--> trả phản hồi
```

Luồng trên là **pseudocode của ứng dụng**, không phải endpoint do Spring AI tự cung cấp. `conversationId` là khóa nhóm message, **không phải chứng chỉ quyền truy cập**. UUID khó đoán giúp giảm khả năng đoán ID, nhưng không thay thế kiểm tra chủ sở hữu.

Không đưa một ID dùng chung vào `defaultAdvisors` của bean `ChatClient` dùng cho tất cả người dùng. Nếu nhiều tenant dùng chung repository, cần chính sách phân quyền ở tầng ứng dụng và đúng bộ lọc tenant/user khi truy hồi Vector Store.

### 9.2. Đừng ghi hai lần cùng một lượt

Khi `MessageChatMemoryAdvisor` đã quản lý read/write, đừng viết code tương tự sau trong service:

```java
// Không làm đồng thời với MessageChatMemoryAdvisor cho cùng một lượt.
chatMemory.add(conversationId, List.of(new UserMessage(question)));
String answer = chatClient.prompt().user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call().content();
chatMemory.add(conversationId, List.of(new AssistantMessage(answer)));
```

Advisor đã có thể lưu user/assistant, nên mã trên có nguy cơ **ghi trùng message**, làm cửa sổ đầy sớm và tạo thứ tự khó kiểm soát. Nếu cần lưu lịch sử nghiệp vụ đầy đủ, nên tạo **kho history riêng** và xác định điểm ghi, idempotency, trạng thái timeout/retry.

### 9.3. Theo dõi chi phí token

`defaultAdvisors` áp dụng ở mỗi request, nên dù người dùng chỉ hỏi một câu ngắn, memory Advisor vẫn có thể nạp các message cũ; RAG Advisor có thể bổ sung tài liệu. Ngân sách token của request là tổng:

```text
prompt_tokens ≈ system_prompt
              + current_user_message
              + chat_memory_from_advisor
              + retrieved_documents
              + tool_results
```

`MessageWindowChatMemory.maxMessages(12)` giới hạn **số thông điệp** được giữ; nó không đảm bảo tổng token nhỏ hơn context window. Với hệ thống production, phải đo token/request và độ trễ thực tế, giới hạn input dài, cân nhắc tóm tắt hoặc truy hồi thông tin có chọn lọc.

### 9.4. Bảo vệ dữ liệu trong log

`SimpleLoggerAdvisor` có thể ghi request/response phục vụ debug:

```java
ChatClient debugClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                new SimpleLoggerAdvisor())
        .build();
```

Đoạn minh họa cần import `org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor`. Khi bật debug, hãy kiểm tra **dữ liệu gì được ghi**, vì prompt có thể chứa message cá nhân, thông tin tài khoản và tài liệu nội bộ. Trên production, chỉ log metadata phù hợp; hạn chế truy cập trace và loại thông tin nhạy cảm thay vì bật nguyên văn prompt không kiểm soát.

### 9.5. Hai request đồng thời trong cùng một conversation

Nếu request A và B cùng ID, cùng đọc memory cũ rồi ghi kết quả, thứ tự có thể xen kẽ hoặc một lần ghi có thể ghi đè trạng thái mới của lần khác, tùy repository và cơ chế transaction. `defaultAdvisors` không tự bảo đảm tuần tự hóa theo ID. Với yêu cầu lịch sử nhất quán, thiết kế hàng đợi/lock theo conversation, xử lý retry có idempotency và kiểm thử tính đồng thời trên storage thật.

## 10. Lỗi thường gặp khi đăng ký defaultAdvisors

| Hiện tượng | Nguyên nhân thường gặp | Cách chẩn đoán |
| --- | --- | --- |
| Lượt hai không dùng được ngữ cảnh lượt một | Chưa gắn Advisor, tạo client khác, dùng ID khác, memory đã bị xóa hoặc vượt cửa sổ. | Kiểm tra bean `ChatClient` thực tế, `conversationId` từng request và `chatMemory.get(id)`. |
| Runtime `IllegalArgumentException` | Có memory Advisor nhưng thiếu `ChatMemory.CONVERSATION_ID`. | Truyền ID trong `.advisors(a -> a.param(...))` ở **mỗi request**. |
| Dữ liệu người dùng A xuất hiện ở B | Sử dụng `"default"` hoặc ID chung; không kiểm tra quyền. | Sinh ID theo conversation phía server, xác thực owner/tenant trước khi dùng. |
| Lượng token tăng bất ngờ | Memory/RAG Advisor chạy mặc định và thêm quá nhiều nội dung. | Đo prompt token, điều chỉnh cửa sổ và topK, hạn chế đoạn dài. |
| Một message xuất hiện hai lần | Cùng một Advisor bị đăng ký nhiều lần hoặc service tự `add` khi Advisor cũng ghi. | Kiểm tra Advisor chain và đường ghi vào memory. |
| Thay code cấu hình nhưng behavior không đổi | Service đang dùng một bean `ChatClient` khác hoặc client đã dựng trước với cấu hình cũ. | Kiểm tra DI và nơi tạo client, restart ứng dụng sau thay cấu hình. |
| Chạy độc lập đúng, thêm RAG thì sai | Thứ tự Advisor/luồng query rewriting không phù hợp. | Quan sát `getOrder()`, nội dung đưa vào prompt và truy vấn gửi Vector Store. |
| Lỗi dữ liệu khi tool calling | Repository memory cũ không lưu đủ mọi loại tool message. | Kiểm tra loại message cần lưu; xem Session Memory và audit. |
| Memory mất sau restart | Repository trong RAM. | Chọn repository bền vững và giữ nguyên ID; nhớ rằng cửa sổ vẫn có eviction. |

Không nên đánh giá memory chỉ qua việc model trả lời đúng một lần. Model có thể đoán trúng ngẫu nhiên; mặt khác nó có thể trả lời sai dù thông tin đã có. **Trạng thái memory + prompt thực tế + kết quả model** mới là ba nguồn quan sát cần đối chiếu khi điều tra vấn đề.

## 11. Thay MessageChatMemoryAdvisor bằng SessionAdvisors

Từ Spring AI **2.1.0**, Session Memory là hướng thay thế cho `ChatMemory`. Session quản lý một **event log**, tạo view phù hợp cho prompt và giữ nguyên các sự kiện theo quy tắc lưu trữ. `SessionAdvisors.builder(sessionService).build()` tạo các Advisor dùng để tích hợp session vào `ChatClient`:

- `SessionMemoryAdvisor` xử lý việc nạp view của session và ghi message liên quan tới các vòng gọi model.
- `SessionTurnAdvisor` theo dõi toàn bộ một lượt gọi `ChatClient`, xử lý sự kiện sau vòng tool và điều phối compaction.

### 11.1. Cấu hình defaultAdvisors với Session Memory

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionAssistantConfiguration {

    @Bean
    ChatClient learningChatClient(ChatModel model,
                                  SessionService sessionService) {
        return ChatClient.builder(model)
                .defaultSystem(
                        "Bạn là trợ giảng Java. Trả lời bằng tiếng Việt.")
                .defaultAdvisors(
                        SessionAdvisors.builder(sessionService).build()
                )
                .build();
    }
}
```

Ví dụ này dành cho **một ứng dụng cấu hình Session riêng**. Không dùng đồng thời `AssistantConfiguration` (ChatMemory) và `SessionAssistantConfiguration` trên cùng tên bean trong demo. `SessionService` phải được cấu hình, ví dụ qua JDBC Session starter của Spring AI 2.1 khi ứng dụng có `DataSource` phù hợp.

### 11.2. Truyền session ID riêng ở từng request

```java
String sessionId = "lesson-" + java.util.UUID.randomUUID();

String first = chatClient.prompt()
        .user("Mình đang học Java 21.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Mình đang học Java phiên bản nào?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`SessionAdvisors.session(sessionId)` truyền khóa session phù hợp qua Advisor context. Session không có ID mặc định dùng chung; nếu thiếu ID, request dùng session advisor sẽ thất bại thay vì âm thầm trộn dữ liệu các người dùng. Giống với ChatMemory, **ID phải được cấp và xác thực đúng cuộc hội thoại**.

So sánh:

| Dòng Chat Memory cũ | Dòng Session Memory mới |
| --- | --- |
| `.defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())` | `.defaultAdvisors(SessionAdvisors.builder(sessionService).build())` |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | `.advisors(SessionAdvisors.session(id))` |
| `ChatMemory` | `SessionService` |
| `ChatMemoryRepository` | `SessionRepository` |
| `MessageWindowChatMemory` với `maxMessages` | Session view/filter/compaction theo nhu cầu |
| Memory có thể chỉ giữ cửa sổ message | Session có event log và view được chọn |

**Lưu ý migration:** bảng/collection `ChatMemoryRepository` cũ không tự trở thành `SessionRepository`. Nếu cần giữ hội thoại cũ khi nâng cấp, phải xây dựng kế hoạch chuyển dữ liệu hoặc giữ kho lịch sử nghiệp vụ. Việc đăng ký Session Advisors mới bằng `defaultAdvisors(...)` **không tự chuyển dữ liệu**.

## 12. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Default Advisor hoạt động trong hai lượt

Dùng `AssistantConfiguration` và `ConversationDemo`. Xác nhận service không tự tạo memory Advisor ở mỗi lần gọi. Quan sát `memory.get(id)` sau hai lượt và đối chiếu với câu trả lời của model.

**Tiêu chí đạt:** Advisor được đăng ký **một lần ở builder**, nhưng hai request vẫn truyền **cùng conversation ID** một cách tường minh; sau hai lượt đơn giản memory thường có 4 message.

### Bài tập 2 — Hai hội thoại khác nhau trên cùng ChatClient

Tạo hai ID A và B. A nói “Mình học Java 17”, B nói “Mình học Java 21”. Gọi thêm câu “Mình học phiên bản nào?” theo từng ID. Dùng `memory.get(A)` và `memory.get(B)` để kiểm tra tách biệt.

**Tiêu chí đạt:** một `ChatClient` dùng chung nhưng không trộn thông tin giữa hai cuộc hội thoại.

### Bài tập 3 — Ba overload của defaultAdvisors

Viết cùng cấu hình qua: `defaultAdvisors(advisor)`, `defaultAdvisors(List<Advisor>)` và `defaultAdvisors(spec -> spec.advisors(advisor))`. Giải thích điểm giống và khác về cách khai báo; kiểm tra rằng chuỗi Advisor hiệu lực không bị trùng.

**Tiêu chí đạt:** hiểu overload là **cách đăng ký**, không tự quyết định chính sách lưu giữ của ChatMemory.

### Bài tập 4 — Kết hợp RAG

Thêm `QuestionAnswerAdvisor` với một `VectorStore` chứa tài liệu Spring AI phù hợp. Đặt câu hỏi cần cả ngữ cảnh hội thoại lẫn thông tin từ tài liệu. Đo số đoạn retrieval, số token, độ trễ và quan sát ảnh hưởng của thứ tự Advisor.

**Tiêu chí đạt:** phân biệt **message từ ChatMemory** với **document từ Vector Store**; không coi việc cùng có mặt trong pipeline là bằng chứng truy vấn RAG luôn được tái viết theo history.

### Bài tập 5 — Lỗi thiếu ID và đăng ký trùng

Thử bỏ `.advisors(a -> a.param(...))` ở một request, ghi lại exception. Sau đó đăng ký cùng memory Advisor theo hai đường khác nhau rồi quan sát kết quả và tìm nguy cơ ghi trùng.

**Tiêu chí đạt:** hiểu ID bắt buộc, scope của default Advisor và hậu quả của cấu hình trùng.

### Bài tập 6 — Nâng cấp sang Session Memory

Trong dự án Spring AI 2.1+, thay cấu hình Chat Memory bằng `SessionAdvisors` và chạy lại hai lượt cùng ID. Đọc active view từ `SessionService` theo API tương ứng và giải thích khác biệt với `MessageWindowChatMemory`.

**Tiêu chí đạt:** vẫn sử dụng `defaultAdvisors(...)` ở cấp client, session ID ở cấp request và không kỳ vọng tự migrate dữ liệu giữa hai repository.

### Câu hỏi củng cố

1. `defaultAdvisors(...)` thay đổi `ChatClient` vào thời điểm nào và có tự gọi LLM không?
2. Vì sao đăng ký `MessageChatMemoryAdvisor` mặc định **không đủ** để phân biệt người dùng?
3. Có thể đặt `conversationId` trong `.user(...)` để thay thế `AdvisorSpec.param(...)` không?
4. Nếu `getOrder()` của hai Advisor bằng nhau, thứ tự chúng chạy có được bảo đảm không?
5. Vì sao không nên tự `chatMemory.add(...)` khi Advisor đã tự lưu message?
6. Mỗi lượt qua một memory Advisor có luôn lưu mọi tool-call message trung gian không?
7. Đăng ký thêm RAG Advisor có làm thay đổi cấu trúc `ChatMemoryRepository` thành Vector Store không?

## 13. Ghi nhớ

- **`defaultAdvisors(...)`** đăng ký các Advisor dùng mặc định **cho một `ChatClient`**. Cách này giúp cấu hình memory/RAG/logging tập trung, không cần dựng lại Advisor ở mọi lời gọi.
- **`.advisors(...)`** trên từng `prompt()` cung cấp tham số hoặc Advisor riêng theo request; với Chat Memory, **`conversationId` phải được truyền tường minh ở mỗi lần gọi**.
- **`MessageChatMemoryAdvisor` + `ChatMemory`** duy trì ngữ cảnh hội thoại; `ChatMemoryRepository` chịu trách nhiệm lưu/đọc message; không tự bảo đảm history đầy đủ hoặc dữ liệu còn qua restart khi dùng RAM.
- Thứ tự Advisor dựa vào **`getOrder()`**; request đi xuôi, response đi ngược. Hãy kiểm tra thứ tự thật khi tích hợp memory, RAG và tool calling.
- Một `ChatClient` dùng chung chỉ an toàn khi application **xác thực quyền sở hữu conversation ID**, giới hạn logging dữ liệu nhạy cảm và xử lý hợp lý các request đồng thời.
- Với **Spring AI 2.1+**, `SessionAdvisors.builder(sessionService).build()` là hướng thay thế các memory Advisor cũ và vẫn đăng ký qua `defaultAdvisors(...)`.

### Tài liệu tham khảo chính thức

- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): các overload của `defaultAdvisors(...)`, `advisors(...)`, `mutate()` và các ví dụ memory/RAG.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): cơ chế Advisor chain, `getOrder()` và thứ tự request/response.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `ChatMemory`, yêu cầu truyền ID và giới hạn cửa sổ.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tương tác giữa `ToolCallingAdvisor` và memory Advisor.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): cấu hình `SessionAdvisors` bằng `defaultAdvisors(...)`, session ID và tool loop.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi API, yêu cầu conversation ID và hướng nâng cấp Session Memory.
