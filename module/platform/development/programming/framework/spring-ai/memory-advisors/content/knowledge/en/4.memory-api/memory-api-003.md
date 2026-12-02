# Lấy ngữ cảnh theo mã hội thoại bằng ChatMemory.get

> **Chương:** API bộ nhớ  
> **Module:** SPRING_AI_MEMORY_ADVISORS — quản lý ngữ cảnh hội thoại trong Spring AI bằng ChatMemory, ChatMemoryRepository và các Advisor gắn với ChatClient.

## 1. Bài toán: làm sao lấy đúng lịch sử cho một cuộc trò chuyện?

Giả sử một nền tảng học trực tuyến có nhiều người dùng hỏi trợ lý AI:

- Trong cuộc hội thoại **A**, người học nói: “Tôi đang học Spring AI bằng Java”.
- Trong cuộc hội thoại **B**, một người khác nói: “Tôi muốn tìm hiểu Vector Store”.
- Khi người học ở A hỏi “Tôi đang học ngôn ngữ nào?”, ứng dụng cần lấy **lịch sử của A**, không được đọc nhầm dữ liệu từ B.

Một lần gọi mô hình AI riêng lẻ không có nghĩa là mô hình đã biết toàn bộ những cuộc trò chuyện trước đó. Ứng dụng phải quản lý lịch sử, chọn phần cần sử dụng và đưa nó vào prompt. Với Spring AI, **ChatMemory.get(conversationId)** là thao tác đọc các thông điệp đang được bộ nhớ quản lý cho **một mã hội thoại cụ thể**.

Đây là thao tác nền tảng để xây dựng trợ lý có ngữ cảnh, đồng thời là điểm cần kiểm soát quyền riêng tư, cửa sổ ngữ cảnh, chi phí token và tính nhất quán.

### Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Hiểu chữ ký và ý nghĩa của `ChatMemory.get(String conversationId)`.
2. Lấy và kiểm tra danh sách thông điệp của từng cuộc hội thoại mà không trộn dữ liệu giữa các ID.
3. Hiểu mối quan hệ giữa `ChatMemory`, `ChatMemoryRepository`, chính sách cửa sổ và `ChatClient`.
4. Phân biệt **đọc dữ liệu đã nhớ** với **thực sự đưa dữ liệu đó vào prompt**.
5. Dùng `ChatMemory.get` trực tiếp hoặc để Memory Advisor thực hiện việc truy xuất tự động.
6. Thiết kế kiểm tra quyền truy cập, giới hạn chi phí và xử lý các tình huống song song, dữ liệu cũ, lịch sử trống.

## 2. ChatMemory.get là gì?

`ChatMemory` là API quản lý thông điệp hội thoại. Một hợp đồng điển hình của API bao gồm:

```java
public interface ChatMemory {

    String CONVERSATION_ID = "chat_memory_conversation_id";

    void add(String conversationId, List<Message> messages);

    List<Message> get(String conversationId);

    void clear(String conversationId);
}
```

> Đoạn mã trên tóm lược các thao tác để giải thích nguyên lý; cần dùng interface thực tế từ **phiên bản Spring AI mà dự án cài đặt**, thay vì sao chép đoạn minh họa này vào dự án.

Phương thức quan tâm trong bài:

```java
List<Message> history = chatMemory.get(conversationId);
```

Trong đó:

| Thành phần | Ý nghĩa |
| --- | --- |
| `chatMemory` | Đối tượng triển khai `ChatMemory`, ví dụ `MessageWindowChatMemory`. |
| `conversationId` | Khóa xác định cuộc hội thoại muốn đọc. |
| `get(...)` | Truy xuất những thông điệp mà triển khai bộ nhớ hiện tại trả về cho khóa này. |
| `List<Message>` | Danh sách đối tượng thông điệp, có thể gồm các vai trò như `USER`, `ASSISTANT` và các loại khác tùy trường hợp. |

**Điều cần nhớ:** `get` **không gọi mô hình AI** và **không tự tạo câu trả lời**. Nó đọc ngữ cảnh từ hệ thống bộ nhớ để ứng dụng hoặc Advisor sử dụng khi cần.

Với triển khai lưu trữ thông thường, nếu hội thoại chưa có dữ liệu, `get` trả danh sách rỗng. Dù vậy, cần xem xét hợp đồng và hành vi của triển khai `ChatMemory` cụ thể nếu sử dụng một triển khai tùy chỉnh.

## 3. Mã hội thoại quyết định phạm vi truy xuất

Cùng một đối tượng `ChatMemory` có thể quản lý nhiều hội thoại. Hai khóa khác nhau phải đại diện cho hai không gian ngữ cảnh khác nhau trong triển khai đúng.

```text
ChatMemory
├── conversationId = "course-a-session-01"
│   ├── USER:      Tôi đang học Spring AI bằng Java
│   └── ASSISTANT: Bạn muốn bắt đầu từ phần nào?
│
└── conversationId = "course-b-session-02"
    ├── USER:      Tôi muốn tìm hiểu Vector Store
    └── ASSISTANT: Ta sẽ tìm hiểu embedding và truy xuất
```

Các lời gọi đọc khác nhau:

```java
List<Message> historyA =
        chatMemory.get("course-a-session-01");

List<Message> historyB =
        chatMemory.get("course-b-session-02");
```

Kết quả của A phản ánh dữ liệu thuộc khóa A; kết quả của B phản ánh dữ liệu thuộc khóa B. Đây là **cách phân vùng logic theo khóa** của bộ nhớ, nhưng **chưa đủ để coi là cơ chế phân quyền**.

### 3.1. Conversation ID không phải User ID

Một người dùng có thể mở nhiều cuộc trò chuyện, và một nhóm học tập có thể có một cuộc hội thoại chung. Vì thế:

- **User ID** định danh người dùng.
- **Conversation ID** định danh một luồng hội thoại.
- **Tenant ID** định danh tổ chức hoặc phạm vi dữ liệu khi hệ thống phục vụ nhiều tổ chức.

Ví dụ thiết kế khóa:

```text
tenant-17 / user-204 / conversation-7f3e...
```

Tên khóa có thể bao gồm các namespace để giảm nguy cơ va chạm, nhưng **việc đặt tên không thay thế kiểm tra quyền**. Backend phải kiểm tra người đang gọi được phép truy cập conversation ID trước khi thực thi `get`. Không được tin tưởng một chuỗi ID do client tự nhập rồi dùng nó để đọc tùy ý.

### 3.2. Quy tắc tạo và duy trì ID

Nên tạo mã hội thoại khó đoán, không chứa dữ liệu nhạy cảm, ổn định giữa các lượt nhắn trong cùng cuộc hội thoại. Không tạo ID mới cho mỗi tin nhắn nếu mục đích là nối tiếp ngữ cảnh.

Nếu hệ thống lưu hội thoại qua nhiều thiết bị hoặc sau khi người dùng đăng nhập lại, cần lưu ánh xạ **người dùng ↔ hội thoại** trong nguồn dữ liệu quản lý quyền truy cập. Tránh dùng một ID mặc định chung cho toàn ứng dụng, vì nhiều người dùng có thể bị trộn lịch sử.

## 4. Dữ liệu đi từ đâu đến ChatMemory.get?

Một cấu hình phổ biến gồm ba lớp:

```mermaid
flowchart TD
    A["Ứng dụng hoặc Memory Advisor"]
    B["ChatMemory.get(conversationId)"]
    C["MessageWindowChatMemory<br/>chính sách cửa sổ thông điệp"]
    D["ChatMemoryRepository"]
    E["Bộ nhớ RAM hoặc cơ sở dữ liệu"]
    F["List&lt;Message&gt;"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> D
    D --> C
    C --> F
    F --> A
```

**ChatMemory** là hợp đồng thao tác với lịch sử; **ChatMemoryRepository** phụ trách lưu và truy xuất dữ liệu ở tầng thấp hơn. Triển khai như `MessageWindowChatMemory` còn thực hiện chính sách giữ số thông điệp trong cửa sổ.

Vì vậy, kết quả `get` phản ánh **chính sách của ChatMemory hiện hành**. Không được tự động kết luận đó là toàn bộ những thông điệp từng tồn tại trong đời một cuộc hội thoại.

Ví dụ:

- Một bộ nhớ giới hạn 10 message có thể chỉ trả các message được giữ trong cửa sổ.
- Một repository trong RAM có thể không còn dữ liệu sau khi khởi động lại ứng dụng.
- Một repository bền vững vẫn cần được cấu hình đúng nguồn dữ liệu; tính bền vững không tự xuất hiện chỉ từ việc gọi `get`.
- Bộ nhớ ngữ nghĩa trong Vector Store sử dụng chiến lược truy xuất tương đồng; nó không phải cùng thao tác với lấy danh sách message theo khóa.

## 5. Ví dụ Java: thêm thông điệp rồi đọc bằng get

Để học API, bắt đầu với `InMemoryChatMemoryRepository` và `MessageWindowChatMemory`. Ví dụ phù hợp với cách xây dựng ChatMemory bằng builder trong các phiên bản Spring AI sử dụng API này.

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class ReadConversationExample {

    public static void main(String[] args) {
        ChatMemory chatMemory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        String conversationA = "student-a";
        String conversationB = "student-b";

        chatMemory.add(
                conversationA,
                List.of(
                        new UserMessage(
                                "Tôi đang học Spring AI bằng Java"),
                        new AssistantMessage(
                                "Bạn có thể bắt đầu với ChatClient.")
                )
        );

        chatMemory.add(
                conversationB,
                List.of(
                        new UserMessage(
                                "Tôi muốn tìm hiểu Vector Store"),
                        new AssistantMessage(
                                "Ta có thể bắt đầu từ embedding.")
                )
        );

        List<Message> historyA =
                chatMemory.get(conversationA);

        List<Message> historyB =
                chatMemory.get(conversationB);

        System.out.println("A: " + historyA.size());
        System.out.println("B: " + historyB.size());

        for (Message message : historyA) {
            System.out.println(
                    message.getMessageType()
                            + ": "
                            + message.getText());
        }
    }
}
```

Trong ví dụ này, mỗi ID được thêm hai message nên, khi không có thao tác khác hoặc chính sách loại bỏ đặc biệt, cả A và B đều có hai message. Vòng lặp chỉ in nội dung thuộc A.

Đối tượng `Message` cho biết **loại message** và **nội dung văn bản**. Trong ứng dụng thực tế, message cũng có thể chứa metadata hoặc nội dung đa phương thức; không nên coi `getText()` là biểu diễn đầy đủ mọi trường hợp.

> **Lưu ý riêng tư:** Ví dụ dùng `System.out.println` để quan sát hành vi trong môi trường học tập với dữ liệu giả. Không ghi nguyên văn lịch sử người dùng vào log vận hành.

### 5.1. Chỉ đọc ngữ cảnh, không làm thay đổi lịch sử

```java
List<Message> history =
        chatMemory.get("student-a");
```

Lời gọi này mô tả thao tác **đọc**. Để cập nhật bộ nhớ, dùng `add`; để xóa lịch sử theo khóa, dùng `clear`:

```java
chatMemory.add(
        "student-a",
        List.of(new UserMessage(
                "Tôi muốn học tiếp phần Advisor"))
);

chatMemory.clear("student-b");
```

Sau `clear("student-b")`, truy xuất ở B thường trả danh sách rỗng đối với triển khai chuẩn; nó không làm xóa A nếu repository thực hiện cách ly theo conversation ID đúng cách. Trên hệ thống thật, chức năng xóa còn phải tính đến bản sao lưu, chỉ mục ngữ nghĩa và các nguồn lưu độc lập khác.

### 5.2. Khi chưa có dữ liệu

```java
List<Message> history =
        chatMemory.get("new-conversation");

if (history.isEmpty()) {
    // Hội thoại chưa có thông điệp trong bộ nhớ hiện tại.
    // Ứng dụng có thể bắt đầu một lượt trao đổi mới.
}
```

Danh sách rỗng **không có nghĩa chắc chắn người dùng chưa từng trò chuyện**. Nó cũng có thể xảy ra do mã hội thoại khác trước, bộ nhớ đã bị xóa, dữ liệu không được lưu bền vững, hoặc chính sách cửa sổ và triển khai riêng đã loại bỏ dữ liệu.

## 6. Giới hạn cửa sổ thay đổi kết quả get như thế nào?

`MessageWindowChatMemory` thường được cấu hình bởi `maxMessages`:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
        .maxMessages(4)
        .build();
```

Giả sử lịch sử của một hội thoại nhận ba lượt hỏi–đáp, mỗi lượt có một `UserMessage` và một `AssistantMessage`:

| Thứ tự | Loại | Nội dung minh họa |
| --- | --- | --- |
| 1 | USER | Tôi học Java 17 |
| 2 | ASSISTANT | Tôi sẽ minh họa bằng Java 17 |
| 3 | USER | Tôi muốn tìm hiểu ChatMemory |
| 4 | ASSISTANT | Bắt đầu từ API get/add/clear |
| 5 | USER | Tiếp theo là Advisor |
| 6 | ASSISTANT | Advisor tham gia vòng đời ChatClient |

Với cửa sổ tối đa bốn message và không có loại thông điệp được giữ riêng, kết quả `get` sau khi cập nhật sẽ thường bao gồm các message số **3, 4, 5, 6**. Thông tin “Java 17” có thể đã rời khỏi bộ nhớ theo chính sách cửa sổ.

Phân biệt ba đơn vị:

- **Message**: một đối tượng thông điệp, ví dụ câu người dùng hoặc câu trả lời.
- **Lượt trao đổi**: thường bao gồm một câu người dùng và một câu trợ lý, nhưng có thể khác khi có tool call hoặc luồng phức tạp.
- **Token**: đơn vị sử dụng của mô hình, không đồng nghĩa với message và biến động theo văn bản cũng như tokenizer.

Vì thế `maxMessages(4)` **không bảo đảm prompt chỉ dùng bốn token**, và không bảo đảm luôn giữ đúng hai lượt trao đổi. Một số chiến lược có quy định riêng cho system message hoặc các loại message khác; cần kiểm tra chính sách triển khai trước khi dựa vào số đếm chính xác.

### 6.1. Giới hạn cửa sổ không phải truy xuất ngữ nghĩa

Nếu câu hỏi hiện tại đề cập đến một chi tiết đã bị loại khỏi cửa sổ, `ChatMemory.get` không tự tìm lại chi tiết đó từ toàn bộ lịch sử dài hạn.

Khi ứng dụng cần **bộ nhớ ngữ nghĩa**, có thể lưu các thông tin đã chọn vào **Vector Store** và tìm theo độ tương đồng. Tuy nhiên, truy xuất ngữ nghĩa có thể lấy thông tin lỗi thời, bỏ sót kết quả hoặc lấy dữ liệu không liên quan. Cần kết hợp bộ lọc quyền truy cập và chiến lược ưu tiên dữ liệu mới; không coi Vector Store là nguồn chuẩn cho trạng thái nghiệp vụ cần tính chính xác tuyệt đối.

## 7. Từ get đến ChatClient: đọc lịch sử khác với gửi lịch sử

Bước thường gây nhầm lẫn nhất là:

```java
List<Message> history = chatMemory.get(conversationId);
```

Sau khi gọi dòng trên, **biến `history` tồn tại trong ứng dụng Java**. Mô hình AI **chưa tự động nhìn thấy** biến đó. Muốn phản hồi có ngữ cảnh, ứng dụng phải đưa các message phù hợp vào prompt, hoặc sử dụng một Memory Advisor làm việc này.

```mermaid
flowchart LR
    M["ChatMemory.get(ID)"] --> H["List&lt;Message&gt;"]
    H --> P{"Ai đưa ngữ cảnh vào prompt?"}
    P -->|Tự thao tác| A["Ứng dụng tạo Prompt"]
    P -->|Memory Advisor| B["Advisor xây dựng yêu cầu"]
    A --> C["ChatModel"]
    B --> C
    C --> R["Phản hồi"]
```

Có hai cách thực hành. Trong sản phẩm thông thường, cách dùng Memory Advisor giúp giảm phần xử lý lặp. Cách thao tác thủ công hữu ích để hiểu chính xác `get` cung cấp gì.

### 7.1. Cách 1: ứng dụng đọc và ghép prompt thủ công

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

public class ManualMemoryAssistant {

    private final ChatMemory memory;
    private final ChatClient chatClient;

    public ManualMemoryAssistant(
            ChatMemory memory,
            ChatClient chatClient) {
        this.memory = memory;
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        // Ví dụ rút gọn: quyền truy cập conversationId phải
        // được xác thực ở tầng ứng dụng trước khi gọi.
        List<Message> messages =
                new ArrayList<>(memory.get(conversationId));

        UserMessage currentQuestion =
                new UserMessage(question);

        messages.add(currentQuestion);

        String answer = chatClient
                .prompt(new Prompt(messages))
                .call()
                .content();

        if (answer == null) {
            throw new IllegalStateException(
                    "Model khong tra ve noi dung");
        }

        memory.add(
                conversationId,
                List.of(
                        currentQuestion,
                        new AssistantMessage(answer)
                )
        );

        return answer;
    }
}
```

Luồng trên thể hiện rõ:

1. `get(conversationId)` lấy lịch sử hiện có.
2. Ứng dụng thêm câu hỏi mới vào danh sách để lập prompt.
3. ChatClient gửi prompt đến mô hình và nhận câu trả lời.
4. `add(conversationId, ...)` cập nhật message của lượt mới.

**Điều kiện của ví dụ:** ChatClient này **không được đồng thời cài Memory Advisor tự chèn/ghi cùng lịch sử**. Nếu vừa ghép thủ công vừa dùng Memory Advisor cho cùng bộ nhớ, ngữ cảnh và thao tác ghi có thể bị trùng lặp.

Mã trên minh họa một lượt **đồng bộ hoàn tất thành công**. Trong ứng dụng thực tế còn cần xác thực đầu vào, xử lý lỗi và timeout, phòng chống ghi lặp khi retry, giới hạn độ dài câu hỏi và chính sách xử lý yêu cầu đồng thời.

### 7.2. Cách 2: để MessageChatMemoryAdvisor đọc bộ nhớ

Khi ChatClient được cấu hình với **MessageChatMemoryAdvisor**, ứng dụng không cần gọi `get` rồi tự chèn lịch sử cho mỗi yêu cầu. Advisor làm việc với `ChatMemory` trên đường xử lý của ChatClient.

Ví dụ cấu hình trong ứng dụng Spring Boot:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(chatMemory)
                                .build()
                )
                .build();
    }
}
```

Một lượt hỏi:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public class AdvisorBasedAssistant {

    private final ChatClient chatClient;

    public AdvisorBasedAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId))
                .call()
                .content();
    }
}
```

Tham số `ChatMemory.CONVERSATION_ID` giúp Advisor xác định bộ nhớ của hội thoại. Tùy loại Advisor, lịch sử có thể được đưa vào dạng danh sách message hoặc nội dung prompt. Vì vậy, cần phân biệt **cấu hình phương thức lấy dữ liệu** và **cấu hình cách đưa dữ liệu vào yêu cầu mô hình**.

Ở chế độ này, nếu muốn quan sát sau mỗi lượt mà không tự tạo prompt, có thể đọc:

```java
List<Message> currentHistory =
        chatMemory.get(conversationId);
```

Việc đọc để kiểm tra này khác với việc tự thêm lịch sử vào lời gọi ChatClient. Hãy ưu tiên quan sát số lượng, loại message và metadata không nhạy cảm trong môi trường vận hành.

### 7.3. Ví dụ ba lượt hội thoại

Giả sử Advisor được cấu hình đúng và backend đã xác thực quyền với các mã:

```java
assistant.ask("alice-lesson-1",
        "Tôi đang học Java và Spring AI.");

assistant.ask("alice-lesson-1",
        "Tôi đang học công nghệ nào?");

assistant.ask("bob-lesson-1",
        "Tôi đang học công nghệ nào?");
```

Trước lượt thứ hai của Alice, Advisor có thể lấy lịch sử lượt thứ nhất bằng cùng ID. Khi hỏi bằng ID của Bob, Advisor chỉ nên lấy ngữ cảnh từ cuộc hội thoại Bob; nếu chưa có dữ liệu, mô hình không nên được cung cấp lịch sử của Alice.

**Để kiểm thử khả năng cách ly**, hãy kiểm tra dữ liệu mà `chatMemory.get("alice-lesson-1")` và `chatMemory.get("bob-lesson-1")` trả về. Một câu trả lời của AI nghe có vẻ đúng chưa đủ chứng minh việc truy xuất được cách ly chính xác.

## 8. Một hàm đọc lịch sử an toàn hơn cho ứng dụng

Trong ứng dụng có đăng nhập, **không truyền trực tiếp ID từ HTTP request vào `ChatMemory.get`** khi chưa xác thực. Luồng nên như sau:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as Controller
    participant Auth as Quyền truy cập hội thoại
    participant Memory as ChatMemory

    User->>API: GET /conversations/{id}/history
    API->>Auth: Kiểm tra user/tenant có quyền với id
    alt Không có quyền
        Auth-->>API: Từ chối
        API-->>User: 403 / 404 theo chính sách
    else Có quyền
        Auth-->>API: ID hội thoại đã xác thực
        API->>Memory: get(verifiedId)
        Memory-->>API: List<Message>
        API-->>User: Dữ liệu đã lọc theo chính sách API
    end
```

Mã giả thể hiện ranh giới tin cậy:

```java
public List<Message> getAuthorizedHistory(
        String currentUserId,
        String requestedConversationId) {

    String verifiedConversationId =
            conversationAccess.requireReadableConversation(
                    currentUserId,
                    requestedConversationId);

    return List.copyOf(
            chatMemory.get(verifiedConversationId));
}
```

Ở đây `conversationAccess` là **thành phần nghiệp vụ do dự án tự xây dựng**, không phải một lớp có sẵn của Spring AI. Nó phải kiểm tra người dùng và tenant với nguồn dữ liệu quyền truy cập có thẩm quyền.

`List.copyOf(...)` giúp bên gọi không tùy ý sửa danh sách trả về. Nó **không bảo đảm deep copy**: các đối tượng `Message` và metadata bên trong vẫn phải được đối xử phù hợp với hợp đồng bất biến của từng loại dữ liệu.

Nếu hiển thị lịch sử lên giao diện, thường nên ánh xạ sang DTO chỉ chứa trường cần thiết. Tránh vô tình trả về system prompt, tool result, metadata nội bộ hoặc dữ liệu không được phép hiển thị.

## 9. Bảng phân biệt get, add, clear và Advisor

| Thao tác | Đầu vào chính | Kết quả/ảnh hưởng | Dùng khi |
| --- | --- | --- | --- |
| `ChatMemory.get(id)` | Mã hội thoại | Trả danh sách thông điệp đang được quản lý. | Đọc lịch sử, kiểm tra bộ nhớ hoặc tự lập prompt. |
| `ChatMemory.add(id, messages)` | Mã hội thoại và thông điệp | Cập nhật bộ nhớ theo chính sách triển khai. | Ghi lượt tương tác hoặc thông tin cần nhớ. |
| `ChatMemory.clear(id)` | Mã hội thoại | Xóa dữ liệu của hội thoại theo hợp đồng bộ nhớ. | Xóa/ngắt ngữ cảnh cuộc trò chuyện. |
| `ChatClient.prompt(...).call()` | Prompt/yêu cầu | Gọi mô hình để sinh phản hồi. | Trả lời yêu cầu. |
| `MessageChatMemoryAdvisor` | Request, conversation ID, ChatMemory | Tích hợp truy xuất/cập nhật bộ nhớ trong vòng đời ChatClient. | Muốn ChatClient tự quản lý ngữ cảnh qua Advisor. |

Cần nhìn rõ ranh giới: **lấy một danh sách message** là hoạt động ở tầng bộ nhớ, còn **sử dụng danh sách đó để sinh lời đáp** là hoạt động ở tầng prompt/ChatClient.

## 10. Các tình huống quan trọng khi dùng get

### 10.1. Lịch sử được lưu nhưng không còn sau khi restart

Nếu `ChatMemory` sử dụng `InMemoryChatMemoryRepository`, toàn bộ dữ liệu gắn với tiến trình sẽ mất khi tiến trình kết thúc. Khi khởi động lại:

```java
List<Message> history =
        chatMemory.get("student-a");
```

có thể trả danh sách rỗng dù trước đó đã thêm thông điệp thành công.

Để giữ lịch sử sau restart hoặc chia sẻ giữa nhiều instance, cần repository bền vững phù hợp (ví dụ nền tảng cơ sở dữ liệu được dự án cấu hình), cùng chính sách backup, migration, retention và quyền truy cập. Chỉ thay ChatMemory.get không giải quyết được bài toán lưu trữ.

### 10.2. Hai yêu cầu cùng conversation ID chạy đồng thời

Giả sử request X và Y cùng gọi:

```java
List<Message> history = chatMemory.get("student-a");
```

rồi gửi prompt và cập nhật lịch sử. Hai request có thể đều thấy trạng thái cũ, sau đó ghi thông điệp theo thứ tự khác với thứ tự người dùng mong muốn. Một cuộc gọi `get` độc lập **không khóa** toàn bộ quy trình đọc → gọi mô hình → ghi.

Nếu yêu cầu đúng thứ tự hội thoại, ứng dụng cần chính sách tuần tự hóa theo ID, giao dịch/version ở lớp lưu trữ hoặc xử lý xung đột rõ ràng. Retry cũng cần được thiết kế để không ghi lặp một lượt.

### 10.3. Thông điệp vừa ghi nhưng get chưa nhìn thấy

Trong một triển khai dùng lưu trữ phân tán, bộ nhớ đệm hoặc ghi bất đồng bộ, độ nhất quán đọc-sau-ghi phụ thuộc tầng lưu trữ. Cần kiểm tra hợp đồng repository và cấu hình triển khai, không áp đặt giả định rằng mọi hệ thống đều có cùng mức nhất quán.

Khi chẩn đoán, kiểm tra lần lượt ID, kết quả `add`, trạng thái repository, chính sách cửa sổ và thời điểm đọc. Không quy kết ngay cho AI nếu dữ liệu chưa có trong `ChatMemory`.

### 10.4. Không thể truy xuất đúng chi tiết cũ

Nếu chi tiết đã bị loại khỏi cửa sổ, `get` không thể tự trả lại thông tin đó. Các hướng xử lý phù hợp tùy nhu cầu:

- Tăng cửa sổ trong giới hạn token và ngân sách.
- Tóm tắt những phần hội thoại quan trọng và quản lý nội dung tóm tắt.
- Truy xuất các ghi chú ngữ nghĩa bằng Vector Store, kèm lọc tenant, thời gian và độ liên quan.
- Với dữ liệu trạng thái chính xác (ví dụ phiên bản Java mà người học đang chọn trong hồ sơ), truy vấn nguồn dữ liệu nghiệp vụ thay vì trông chờ mô hình suy luận từ lịch sử.

### 10.5. Streaming và câu trả lời chưa hoàn chỉnh

`ChatMemory.get` chỉ là thao tác lấy lịch sử và không thay đổi về ý nghĩa khi ứng dụng dùng `ChatClient.stream()`. Nhưng việc **ghi** câu trả lời streaming vào ChatMemory phụ thuộc cơ chế Advisor và chính sách ứng dụng; luồng có thể kết thúc, lỗi hoặc bị hủy.

Không mặc định rằng khi stream bị hủy thì đã có một câu trả lời hoàn chỉnh để lưu. Nếu ứng dụng tự quản lý lịch sử, cần định nghĩa rõ có lưu phản hồi từng phần hay chỉ lưu khi hoàn tất, đồng thời tránh gửi nhầm nội dung chưa hoàn chỉnh vào lượt tiếp theo.

## 11. Quyền riêng tư, chi phí và kiểm soát dữ liệu

### 11.1. Phân quyền trước khi đọc

`conversationId` có thể bị đoán, bị lộ hoặc bị người dùng sửa trong request. Vì thế:

1. **Xác thực người dùng** trước.
2. **Kiểm tra quyền** đối với hội thoại và tenant.
3. **Chuyển ID đã được xác thực** vào `ChatMemory.get` hoặc tham số Advisor.
4. **Giới hạn dữ liệu trả về** cho giao diện hoặc dịch vụ gọi đến.

Nếu kết hợp Vector Store, truy vấn ngữ nghĩa cũng phải có bộ lọc quyền; truy xuất “gần nghĩa” không phải giấy phép tiết lộ thông tin.

### 11.2. Chính sách lưu và xóa

Lịch sử có thể chứa tên, dữ liệu công việc, mã nguồn nội bộ hoặc nội dung cá nhân. Cần quy định thời hạn lưu, cơ chế xóa theo yêu cầu, xóa bản sao hoặc dữ liệu phái sinh nếu có, và giới hạn truy cập của hệ thống quan sát.

Khi debug `get`, không ghi log toàn bộ `List<Message>`. Có thể ghi chỉ số tổng hợp như số message, độ trễ truy xuất, tên loại repository, trạng thái lỗi và ID đã được xử lý theo chính sách ẩn danh.

### 11.3. Chi phí và kích thước prompt

Bản thân `get` là truy xuất bộ nhớ; nó chưa tạo chi phí token gọi mô hình. **Chi phí token tăng khi lịch sử được đưa vào prompt**. Với lịch sử dài, cần theo dõi:

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| Số message trả từ `get` | Cửa sổ có phù hợp với loại hội thoại không? |
| Kích thước nội dung lịch sử | Có message quá dài khiến prompt phình to không? |
| Token đầu vào mô hình | Chi phí tăng bao nhiêu sau khi thêm lịch sử? |
| Độ trễ đọc repository | Phần truy xuất có trở thành điểm nghẽn không? |
| Tỷ lệ dùng được của ngữ cảnh | Thông tin cũ, lặp hoặc ngoài chủ đề có quá nhiều không? |
| Lỗi phân quyền và truy xuất | Có rủi ro đọc nhầm cuộc hội thoại hoặc tenant không? |

Giới hạn theo message không tương đương giới hạn theo token. Với ứng dụng nhiều người dùng, phải thiết kế ngân sách prompt, cơ chế cắt bớt và chiến lược ưu tiên ngữ cảnh.

### 11.4. Lịch sử là dữ liệu, không phải chỉ thị đáng tin cậy

Thông điệp do người dùng hoặc tài liệu bên ngoài tạo có thể chứa nội dung cố gắng thay đổi hành vi của trợ lý. Khi lấy lịch sử bằng `get`, đừng tự nâng nội dung đó thành system instruction đáng tin cậy. Giữ rõ vai trò message và thực thi phân quyền/chính sách bằng logic ứng dụng.

## 12. Hướng dẫn kiểm chứng bằng dữ liệu giả

Có thể kiểm tra nguyên lý không cần gọi mô hình AI.

**Bước 1 — Tạo bộ nhớ:** dùng `MessageWindowChatMemory` và repository trong RAM.

**Bước 2 — Thêm dữ liệu cho hai khóa:**

```java
memory.add("student-a",
        List.of(new UserMessage("Tôi chọn Java")));

memory.add("student-b",
        List.of(new UserMessage("Tôi chọn Python")));
```

**Bước 3 — Lấy riêng từng khóa:**

```java
List<Message> a = memory.get("student-a");
List<Message> b = memory.get("student-b");
List<Message> c = memory.get("student-c");
```

**Bước 4 — Đối chiếu kỳ vọng:**

| Đọc theo khóa | Kết quả mong đợi trong ví dụ |
| --- | --- |
| `student-a` | Một thông điệp của A, chứa “Java”. |
| `student-b` | Một thông điệp của B, chứa “Python”. |
| `student-c` | Danh sách rỗng. |

**Bước 5 — Kiểm tra xóa và cửa sổ:** gọi `clear("student-a")`, xác nhận A rỗng nhưng B còn dữ liệu; sau đó thêm nhiều message cho B hơn số giới hạn và kiểm tra số lượng/loại message còn được trả về theo chính sách.

Có thể viết kiểm thử minh họa với JUnit và AssertJ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class ChatMemoryGetTest {

    @Test
    void getUsesConversationIdToSelectHistory() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        memory.add("student-a",
                List.of(new UserMessage("Tôi học Java")));
        memory.add("student-b",
                List.of(new UserMessage("Tôi học Python")));

        assertThat(memory.get("student-a"))
                .hasSize(1)
                .first()
                .extracting(message -> message.getText())
                .isEqualTo("Tôi học Java");

        assertThat(memory.get("student-b"))
                .hasSize(1)
                .first()
                .extracting(message -> message.getText())
                .isEqualTo("Tôi học Python");

        assertThat(memory.get("student-c")).isEmpty();

        memory.clear("student-a");
        assertThat(memory.get("student-a")).isEmpty();
        assertThat(memory.get("student-b")).hasSize(1);
    }
}
```

Kiểm thử trên tập trung vào **phạm vi dữ liệu theo ID** và **tác động của clear**. Với triển khai khác, thêm bài kiểm tra chính sách cửa sổ, tính bền vững, quyền truy cập, xử lý request song song và cách thu hồi thông tin khỏi các kho dữ liệu khác.

## 13. Sự cố thường gặp

| Hiện tượng | Cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `get` trả rỗng sau khi người dùng đã gửi câu hỏi | Đúng conversation ID chưa? Có gọi `add` hoặc gắn Memory Advisor chưa? | Kiểm tra cùng một khóa trên lượt ghi và lượt đọc, xác minh Advisor được cấu hình. |
| Có lịch sử nhưng ChatClient không dùng | Chỉ gọi `get` ở Java, chưa đưa vào prompt. | Ghép prompt thủ công hoặc cấu hình Memory Advisor. |
| Hai người dùng nhìn thấy cùng lịch sử | Dùng ID chung, thiếu kiểm tra quyền, dùng khóa của tenant khác. | Xác minh quyền trước `get`, tạo khóa riêng và kiểm thử cách ly. |
| `get` trả ít message hơn đã gửi | `maxMessages` hoặc chính sách giữ/xóa thông điệp. | Kiểm tra cách cấu hình ChatMemory và kiểu message. |
| Restart ứng dụng thì lịch sử biến mất | Repository in-memory. | Dùng repository bền vững theo yêu cầu. |
| ChatClient nhận lịch sử trùng lặp | Vừa tự ghép `get` vừa dùng Memory Advisor. | Chọn một luồng tích hợp bộ nhớ rõ ràng cho từng request. |
| Lịch sử cũ mâu thuẫn với trạng thái hiện hành | Bộ nhớ dài hạn, tóm tắt hoặc Vector Store chứa thông tin lỗi thời. | Thêm chính sách cập nhật, ưu tiên nguồn chuẩn và thời gian. |
| Kết quả hội thoại không ổn định khi người dùng nhắn nhanh | Nhiều yêu cầu cùng ID đọc rồi ghi song song. | Quản lý thứ tự request, giao dịch/phiên bản hoặc hàng đợi theo ID. |

Khi chẩn đoán, nên đi theo thứ tự: **xác thực khóa → xác minh quyền → kiểm tra nội dung `ChatMemory.get` → xác minh ngữ cảnh được đưa vào prompt → kiểm tra chính sách cửa sổ/repository → kiểm tra thời điểm ghi**. Quy trình này giúp phân biệt lỗi tầng bộ nhớ với lỗi tầng mô hình.

## 14. Bài tập thực hành

**Bối cảnh:** tạo API xem lịch sử của trợ lý học Spring AI. Mỗi sinh viên có nhiều hội thoại và có thể tiếp tục học trên các thiết bị khác nhau.

Yêu cầu:

1. Tạo `ChatMemory` có giới hạn cửa sổ 6 message và một repository phù hợp cho môi trường thử nghiệm.
2. Tạo hai hội thoại A/B, mỗi hội thoại có ít nhất hai lượt; dùng `get` để hiển thị số message và vai trò trong từng hội thoại.
3. Gửi thêm lượt để vượt cửa sổ và so sánh kết quả `get` trước/sau. Giải thích sự khác biệt giữa **message** và **token**.
4. Cấu hình `MessageChatMemoryAdvisor` cho ChatClient, truyền conversation ID vào mỗi lần hỏi. Kiểm tra ứng dụng không tự đưa lịch sử vào prompt thêm lần nữa.
5. Phác thảo bước xác thực người dùng và phân quyền trước thao tác `get`; mô tả vì sao dùng ID khó đoán vẫn chưa đủ.
6. Giả lập hai yêu cầu đồng thời của cùng một cuộc hội thoại; đề xuất cách bảo đảm thứ tự ghi nếu nghiệp vụ yêu cầu.
7. Nêu cách mở rộng từ lịch sử gần nhất sang truy xuất ngữ nghĩa với Vector Store và lý do không thay thế trạng thái chuẩn bằng kết quả truy xuất tương đồng.

**Tiêu chí hoàn thành:** hội thoại được cách ly đúng khóa, lịch sử được đọc theo chính sách cửa sổ, luồng đưa ngữ cảnh vào ChatClient rõ ràng, không lưu/trả thông tin người dùng khác, và giải thích được các giới hạn về lưu trữ, đồng thời, chi phí.

## 15. Câu hỏi tự kiểm tra

**1. `ChatMemory.get(conversationId)` có tự gọi mô hình không?**

Không. Nó trả danh sách thông điệp đang được bộ nhớ quản lý theo mã hội thoại. Lời gọi mô hình là trách nhiệm riêng của ChatClient/ChatModel.

**2. Nếu đã gọi get rồi, mô hình đã tự có lịch sử trong prompt chưa?**

Chưa. Ứng dụng phải chủ động đưa lịch sử vào prompt hoặc dùng Memory Advisor thực hiện việc đó trong vòng đời ChatClient.

**3. `get` có luôn trả tất cả message từng được lưu không?**

Không bảo đảm. Phần lịch sử trả về phụ thuộc cách triển khai ChatMemory, cửa sổ thông điệp, hoạt động xóa và trạng thái lưu trữ.

**4. `maxMessages(10)` có nghĩa là tối đa 10 token không?**

Không. Đó là giới hạn theo số message trong chính sách cửa sổ; độ dài token của từng message có thể rất khác nhau.

**5. Chỉ cần dùng conversation ID dạng UUID là đủ bảo mật chưa?**

Chưa. UUID khó đoán giảm một số nguy cơ dò khóa, nhưng backend vẫn phải xác thực người dùng và kiểm tra quyền với từng hội thoại/tenant.

**6. Nếu dùng Memory Advisor, có cần lấy get rồi ghép thủ công nữa không?**

Thông thường không cần. Nếu Advisor đã phụ trách truy xuất và chèn lịch sử, ghép thủ công có thể khiến ngữ cảnh bị trùng và gây ghi lặp.

**7. Vì sao lần đọc ngay sau ghi có thể không phản ánh điều mình mong đợi?**

Có thể do dùng sai khóa, chính sách cửa sổ, bộ nhớ chưa ghi thành công hoặc mức nhất quán của repository phân tán. Cần kiểm tra từng tầng thay vì mặc định đây là lỗi của mô hình.

## 16. Ghi nhớ cốt lõi

`ChatMemory.get(conversationId)` là thao tác **đọc ngữ cảnh hội thoại theo khóa**. Nó giúp ứng dụng tìm đúng các `Message` đang được ChatMemory quản lý, nhưng không tự bảo đảm rằng lịch sử được gửi vào mô hình, được lưu bền vững, đầy đủ vô hạn hay được phân quyền an toàn.

Trong một ứng dụng Spring AI, hãy kết hợp **ChatMemory**, **ChatMemoryRepository**, chính sách cửa sổ, **ChatClient** và **Memory Advisor** theo trách nhiệm rõ ràng. Mọi lượt đọc phải có conversation ID nhất quán và đã kiểm tra quyền; mọi lượt đưa lịch sử vào prompt cần cân nhắc token, dữ liệu cũ và tính nhất quán. Khi cần nhớ theo ý nghĩa dài hạn, Vector Store có thể bổ sung khả năng truy xuất, với điều kiện vẫn thực thi bảo mật và kiểm soát chất lượng ngữ cảnh.
