# Truyền mã hội thoại và thực hiện cuộc hội thoại hai lượt

## 1. Mục tiêu của bài thực hành

Trong chương **Thiết lập** của module **SPRING_AI_MEMORY_ADVISORS**, chúng ta sẽ cho một ứng dụng Spring AI thực hiện **hai lần gọi `ChatClient` liên tiếp và dùng chung một mã hội thoại** (conversation ID). Mục đích là quan sát cách bộ nhớ hội thoại giữ thông tin của lượt trước để mô hình trả lời lượt sau.

Sau khi hoàn thành, bạn có thể:

- Gắn `MessageChatMemoryAdvisor` vào `ChatClient` và chuẩn bị `ChatMemory`.
- Truyền `conversationId` qua **Advisor context** ở **cả hai** lần gọi.
- Quan sát một câu trả lời có sử dụng thông tin từ lượt trước, mặc dù câu hỏi lượt hai không lặp lại thông tin đó.
- Đọc các message còn trong `ChatMemory` và phân biệt việc **lưu message** với việc mô hình **trả lời đúng**.
- Giải thích vì sao hai mã khác nhau tạo hai cuộc hội thoại tách biệt và vì sao không được dùng một mã cố định cho mọi người dùng.
- Biết cách chuyển ví dụ sang `SessionAdvisors` của Spring AI 2.1+.

**Kết quả mong đợi:** lượt một người học nói “Mình đang học Java 17”; lượt hai hỏi “Mình đang học phiên bản Java nào?” trong cùng mã hội thoại. Mô hình có thể nhắc lại **Java 17** nhờ Advisor cung cấp lại nội dung cũ.

> Phạm vi: đây là ví dụ minh họa cách truyền mã và dùng cửa sổ Chat Memory. Để chạy thực tế, ứng dụng cần một `ChatModel` đã cấu hình và có quyền gọi provider. Nội dung trả lời của LLM có thể khác nhau; bằng chứng lưu được message phải kiểm tra bằng memory/repository, không chỉ dựa vào câu trả lời sinh ra.

## 2. Hiểu đúng “hai lượt” trong ứng dụng

Một **lượt tương tác** (turn) trong bài này là một câu hỏi của người dùng và câu trả lời của assistant. Ta thực hiện **hai lượt**, tức thường có **bốn thông điệp**:

| Thứ tự | Vai trò | Nội dung minh họa | Mã hội thoại |
| --- | --- | --- | --- |
| 1 | User | “Mình đang học Java 17. Hãy chào mình bằng một câu ngắn.” | `demo-001` |
| 2 | Assistant | “Chào bạn, chúc bạn học Java 17 tốt!” | `demo-001` |
| 3 | User | “Mình đang học phiên bản Java nào?” | `demo-001` |
| 4 | Assistant | “Bạn đang học Java 17.” | `demo-001` |

Cột phản hồi của assistant chỉ là **ví dụ**. Điều quan trọng là **request thứ hai không nhắc tới “17”**. Nếu model vẫn nhắc lại được, ta có dấu hiệu rằng thông tin từ lượt một đã được đưa vào prompt của lượt hai.

Một mô hình ngôn ngữ thông thường không tự duy trì trạng thái cho mọi lần gọi API. `ChatClient` cũng không tự nhớ câu hỏi cũ chỉ vì dùng lại cùng một biến Java. Việc đọc, chèn và ghi thông điệp phải do **Advisor + ChatMemory** đảm nhiệm, hoặc dùng **Session Memory** ở API mới.

```mermaid
sequenceDiagram
    autonumber
    participant U as Người học
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant L as LLM
    U->>C: Lượt 1: "Mình học Java 17"
    C->>A: Request với conversationId=demo-001
    A->>M: Đọc các thông điệp của demo-001
    M-->>A: Chưa có thông điệp cũ
    A->>L: Prompt lượt 1
    L-->>A: Phản hồi lượt 1
    A->>M: Ghi user + assistant
    A-->>C: Phản hồi lượt 1
    C-->>U: Hiển thị
    U->>C: Lượt 2: "Mình học Java mấy?"
    C->>A: Request với conversationId=demo-001
    A->>M: Đọc các thông điệp của demo-001
    M-->>A: User + assistant của lượt 1
    A->>L: Lượt 1 + câu hỏi lượt 2
    L-->>A: "Java 17" (kỳ vọng)
    A->>M: Cập nhật memory của lượt 2
    A-->>C: Phản hồi lượt 2
    C-->>U: Hiển thị
```

## 3. Mã hội thoại có vai trò gì?

`conversationId` là **khóa định danh** để Spring AI biết phải lấy và cập nhật bộ nhớ của cuộc hội thoại nào. Nó không phải nội dung câu hỏi, ID một lời gọi model, hay token bí mật. Một người dùng có thể có nhiều hội thoại; mỗi hội thoại cần một mã riêng.

Quy tắc tối thiểu:

1. **Cùng một cuộc hội thoại → cùng một mã** cho các lượt cần chia sẻ ngữ cảnh.
2. **Cuộc hội thoại khác → mã khác** để tránh lẫn message.
3. **Mỗi lần gọi qua Memory Advisor đều truyền mã**, kể cả khi `ChatClient` là singleton.
4. Trong ứng dụng nhiều người dùng, server cần bảo đảm ID thuộc về đúng người đang đăng nhập; không tin tùy ý một ID do client gửi tới.

Trong API `ChatMemory`, tham số này được đặt trong **Advisor context**:

```java
String response = chatClient.prompt()
        .user("Mình đang học phiên bản Java nào?")
        .advisors(advisor -> advisor.param(
                ChatMemory.CONVERSATION_ID, conversationId
        ))
        .call()
        .content();
```

`ChatMemory.CONVERSATION_ID` là khóa tham số, còn `conversationId` là **giá trị** do ứng dụng chọn. Ở các phiên bản hỗ trợ, `MemoryAdvisor.CONVERSATION_ID` là khóa tương ứng được Advisor sử dụng. Trong ví dụ này, mã phải giống nhau ở hai lượt.

Điều **không tương đương**:

```java
// SAI MỤC ĐÍCH: ghi mã vào câu hỏi; không cung cấp khóa cho Memory Advisor.
chatClient.prompt()
        .user("conversationId=demo-001; Mình đang học phiên bản nào?")
        .call()
        .content();

// SAI MỤC ĐÍCH: request hai không tự kế thừa Advisor context của request một.
chatClient.prompt().user("Câu hỏi tiếp theo").call().content();
```

Trong các bản Spring AI yêu cầu mã hội thoại tường minh, gọi `MessageChatMemoryAdvisor` mà thiếu khóa `ChatMemory.CONVERSATION_ID` sẽ ném `IllegalArgumentException`. Không có conversation ID mặc định để vô tình dùng chung giữa tất cả người dùng.

## 4. Chuẩn bị một ứng dụng Spring AI

Ví dụ chính bên dưới dùng bộ API `ChatMemory`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`. Cấu trúc này phù hợp khi học các thành phần của module hoặc đang bảo trì dự án Spring AI 1.x/2.0.

**Lưu ý phiên bản:** Spring AI **2.1.0** đánh dấu các API Chat Memory này *deprecated*, dự kiến loại bỏ ở **3.0.0**. Ứng dụng mới trên 2.1+ nên xem cách dùng `SessionService` và `SessionAdvisors` tại mục 10. Cách truyền mã vẫn giữ nguyên nguyên tắc “mỗi request có đúng một mã hội thoại”.

### 4.1. Điều kiện trước khi chạy

- Một dự án Spring Boot tương thích với phiên bản Spring AI đã chọn, sử dụng JDK phù hợp với Spring Boot.
- Dependency quản lý bằng Spring AI BOM **cùng một phiên bản** để tránh trộn các module khác thế hệ.
- Một model provider đã cấu hình thành công, ví dụ OpenAI qua `spring-ai-starter-model-openai`, và API key hợp lệ của chính bạn.
- Có kết nối mạng tới provider; hai lượt sẽ phát sinh **hai lần gọi model** và có thể bị tính phí theo token.

Trong Maven, nếu ứng dụng đã import Spring AI BOM, dependency provider có dạng:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Ví dụ cấu hình trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Giá trị này đọc từ biến môi trường `OPENAI_API_KEY`. Không commit API key vào repository. Nếu dùng provider khác, chọn starter và property tương ứng. Ví dụ Java phía dưới chỉ cần một bean `ChatModel` do starter phù hợp tạo ra.

Trong bài này, repository lưu memory trong RAM để việc chạy thử đơn giản. Dữ liệu chỉ tồn tại khi tiến trình còn hoạt động, không dùng cho yêu cầu khôi phục sau restart hoặc lưu lịch sử đầy đủ.

## 5. Tạo ChatMemory và gắn Advisor vào ChatClient

Đặt cấu hình sau trong ứng dụng Spring Boot:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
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

Giải thích:

- `MessageWindowChatMemory` là chiến lược giới hạn các thông điệp gần đây, **không phải kho lưu lịch sử trọn đời**.
- `maxMessages(20)` giới hạn theo **số message**, không phải số lượt hay số token. Với một cuộc hội thoại ngắn không có tool, hai lượt thường nằm gọn trong cửa sổ.
- Khi không chỉ định repository, builder sử dụng repository trong bộ nhớ cho ví dụ đơn giản.
- `MessageChatMemoryAdvisor` đọc và cập nhật memory dựa trên khóa conversation ID nhận trong **từng request**.
- `ChatClient` có thể dùng chung cho nhiều cuộc hội thoại; chính giá trị `conversationId` giúp tách các nhóm message.

**Tách vai trò:** `ChatMemory` chọn và quản lý thông điệp còn dùng làm ngữ cảnh; `ChatMemoryRepository` đảm nhận lưu/đọc phần thông điệp này. Cấu hình repository JDBC ở bước nâng cao giúp memory có thể sống qua restart, nhưng không có nghĩa thông điệp đã bị loại khỏi cửa sổ vẫn được giữ nguyên.

## 6. Thực hiện cuộc hội thoại hai lượt

Ta sử dụng một `CommandLineRunner` để tự chạy hai lượt ngay sau khi ứng dụng Spring Boot khởi động. Giữ **nguyên mã** qua cả hai lần gọi:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TwoTurnsDemo {

    @Bean
    CommandLineRunner runTwoTurns(ChatClient chatClient,
                                  ChatMemory chatMemory) {
        return args -> {
            // Tạo mới một cuộc hội thoại cho lần chạy demo này.
            String conversationId = "learning-" + UUID.randomUUID();

            System.out.println("conversationId = " + conversationId);

            // ===== LƯỢT 1 =====
            String answer1 = chatClient.prompt()
                    .user("Mình đang học Java 17. " +
                          "Hãy chào mình bằng một câu ngắn.")
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, conversationId))
                    .call()
                    .content();

            System.out.println("Assistant lượt 1: " + answer1);

            // ===== LƯỢT 2 =====
            // Cùng conversationId, nhưng không lặp lại thông tin "Java 17".
            String answer2 = chatClient.prompt()
                    .user("Mình đang học phiên bản Java nào? " +
                          "Nếu biết, hãy trả lời ngắn gọn.")
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, conversationId))
                    .call()
                    .content();

            System.out.println("Assistant lượt 2: " + answer2);

            List<Message> messages = chatMemory.get(conversationId);
            System.out.println("Số message trong memory: " + messages.size());
        };
    }
}
```

Hai class `MemoryConfig` và `TwoTurnsDemo` được Spring Boot quét dưới package gốc của ứng dụng. Chạy `@SpringBootApplication` như bình thường: Spring Boot sẽ tạo các bean, sau đó thực hiện `CommandLineRunner`. Không cần tạo hai instance `ChatClient`, và cũng **không** thêm lịch sử bằng tay khi đã dùng Advisor này.

### 6.1. Đọc kết quả

Đầu ra có thể có dạng:

```text
conversationId = learning-8c5e...  (UUID khác nhau mỗi lần chạy)
Assistant lượt 1: Chào bạn, chúc bạn học Java 17 vui vẻ!
Assistant lượt 2: Bạn đang học Java 17.
Số message trong memory: 4
```

Đây là kết quả **minh họa**, không phải transcript được đảm bảo chính xác: model có thể diễn đạt khác. Với hai câu hỏi và hai câu trả lời thành công, không có tool/system message được lưu thêm và giới hạn 20 đủ lớn, `chatMemory.get(id)` thường trả về bốn message.

Ba điều cần quan sát:

1. **Lượt một:** Advisor tìm memory trống cho mã mới và cập nhật message khi có phản hồi.
2. **Lượt hai:** Advisor tìm lại message lượt một do mã vẫn giống; prompt mới bao gồm cả ngữ cảnh phù hợp đã lưu.
3. **Sau lượt hai:** `chatMemory.get(conversationId)` cho thấy các message còn trong cửa sổ. Số lượng này xác nhận trạng thái lưu trữ; nó **không** chứng minh chất lượng lập luận của LLM.

Muốn nhìn chi tiết các vai trò và nội dung được giữ, có thể bổ sung vào cuối `runTwoTurns`:

```java
for (Message message : chatMemory.get(conversationId)) {
    System.out.printf("%s: %s%n",
            message.getMessageType(),
            message.getText());
}
```

Nếu dự án của bạn dùng model có chức năng tool calling, hãy nhớ các thông điệp trung gian của tool có thể không được lưu đủ bằng ChatMemory Advisor cũ. Với luồng tool nhiều bước, nên nghiên cứu Session Memory.

## 7. Thử thay mã ở lượt hai để quan sát sự khác biệt

Giữ nguyên lượt một, nhưng tạo mã **khác** cho lượt hai:

```java
String firstConversationId = "user-42:lesson-a";
String anotherConversationId = "user-42:lesson-b";

String greeting = chatClient.prompt()
        .user("Mình học Java 17. Chào mình nhé.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, firstConversationId))
        .call()
        .content();

String result = chatClient.prompt()
        .user("Mình đang học Java phiên bản nào?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, anotherConversationId))
        .call()
        .content();
```

Lần gọi thứ hai lấy bộ nhớ của `user-42:lesson-b`, **không** lấy lượt một của `user-42:lesson-a`. Nếu không có nguồn thông tin khác, model **không đủ căn cứ** để biết phiên bản Java của người học. Câu trả lời có thể là “Mình chưa biết”, hoặc một câu đoán; vì thế không dựa vào một câu trả lời ngẫu nhiên để kết luận hệ thống có hay không có memory.

Kiểm tra trực tiếp:

```java
System.out.println(chatMemory.get(firstConversationId).size());
System.out.println(chatMemory.get(anotherConversationId).size());
```

Thông thường, sau hai request thành công, mỗi ID có một cặp user/assistant riêng. Không dùng hai ID cố định minh họa này cho tất cả người dùng trong ứng dụng thật.

## 8. Tích hợp vào service thay vì viết toàn bộ trong Runner

Khi đã thử thành công hai lượt, hãy gom thao tác truyền mã vào một service để caller không quên Advisor context:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningChatService {

    private final ChatClient chatClient;

    public LearningChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String authorizedConversationId, String question) {
        if (authorizedConversationId == null
                || authorizedConversationId.isBlank()) {
            throw new IllegalArgumentException("Thiếu conversationId");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Câu hỏi không được rỗng");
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

Tên tham số `authorizedConversationId` nhắc rằng **tầng gọi service phải xác thực quyền** trước khi gọi. Việc kiểm tra chuỗi không rỗng ở đây chỉ là kiểm tra đầu vào, **không phải xác thực**. Với Spring Security, có thể thực hiện như sau ở tầng nghiệp vụ:

```text
authenticatedUser = securityContext.currentUser()
conversation = conversationRepository.findById(request.conversationId)
assert conversation.ownerId == authenticatedUser.id
answer = learningChatService.ask(conversation.id, request.question)
```

Đây là **pseudocode**, không phải các API Spring AI có sẵn. Một ứng dụng có thể dùng UUID sinh từ server và một bản ghi ánh xạ `conversationId` với user/tenant. Điều quan trọng là quyền truy cập được kiểm tra trước khi dùng ID để đọc/gửi dữ liệu hội thoại.

### 8.1. Hai HTTP request nối tiếp

Ví dụ giao diện/API gọi:

```http
POST /api/conversations/9c7f.../messages
Content-Type: application/json

{"message":"Mình đang học Java 17."}
```

Sau khi nhận phản hồi:

```http
POST /api/conversations/9c7f.../messages
Content-Type: application/json

{"message":"Mình đang học phiên bản Java nào?"}
```

Đây là **minh họa giao thức**; `/api/conversations/.../messages` là endpoint do **ứng dụng của bạn tự xây dựng**, không phải endpoint dựng sẵn của Spring AI. Server lấy/kiểm tra ID từ đường dẫn, sau đó gọi `LearningChatService.ask(id, message)`. Trên web/mobile, ID cần được giữ qua hai HTTP request; phía server không thể đoán rằng hai request mới là cùng một hội thoại nếu không có định danh đáng tin cậy.

## 9. Các lỗi thường gặp và cách tìm nguyên nhân

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Thiếu mã và nhận `IllegalArgumentException` | Quên `.advisors(a -> a.param(...))` ở request | Truyền conversation ID **mỗi lượt**; kiểm tra key đúng. |
| Lượt hai “quên” Java 17 | Đổi mã, restart khi dùng RAM, cửa sổ bị đẩy, hoặc Advisor chưa gắn | In ID từng lượt, xem `chatMemory.get(id)`, kiểm tra cấu hình Advisor. |
| Mọi người dùng nhìn thấy dữ liệu nhau | Dùng ID chung như `"default"` hoặc tin ID client không kiểm tra | Tạo ID duy nhất theo conversation và kiểm tra quyền server-side. |
| Memory không còn sau restart | Dùng `InMemoryChatMemoryRepository` | Chuyển sang repository bền vững khi có yêu cầu giữ thông tin qua restart. |
| Đã lưu dữ liệu nhưng LLM vẫn trả lời sai | Model có thể bỏ qua, hiểu sai hoặc bị nhiễu ngữ cảnh | Kiểm tra message trong memory, prompt được xây dựng, giới hạn token và cách đặt câu hỏi. |
| Xảy ra lỗi khi hai request đồng thời dùng chung ID | Ghi/đọc xen kẽ, xung đột thứ tự conversation | Bảo đảm thứ tự xử lý theo conversation, đặc biệt trong chat có streaming/tool. |
| Không thể xuất toàn bộ lịch sử từ memory | `MessageWindowChatMemory` đã loại message cũ | Dùng kho history riêng hoặc Session Memory với thiết kế lưu giữ phù hợp. |
| Phát sinh chi phí bất ngờ | Truyền thêm các message cũ mỗi request | Giới hạn cửa sổ, theo dõi token, tránh gửi dữ liệu thừa. |

Để chẩn đoán cơ bản, ghi log **conversation ID, độ dài message và số lượng message** ở mức thông tin được phép quan sát. Tránh ghi nguyên văn prompt, API key hoặc nội dung cá nhân lên log sản xuất khi không cần thiết.

### 9.1. Phân biệt số message với số token

Một cửa sổ giữ 20 message không có nghĩa chi phí luôn nhỏ. Nếu một message chứa đoạn mã dài, tổng token prompt vẫn có thể lớn. Ngân sách đầu vào bao gồm system instructions, user message mới, memory được Advisor chèn vào, và có thể thêm nội dung RAG/tool. Khi hội thoại kéo dài, hãy theo dõi token thực tế và cân nhắc tóm tắt hoặc truy hồi có chọn lọc thay vì tăng không giới hạn `maxMessages`.

## 10. Cùng bài thực hành trên Session Memory (Spring AI 2.1+)

Từ Spring AI **2.1.0**, **Session Memory** là hướng phát triển thay cho `ChatMemory`/`MessageChatMemoryAdvisor`. Session giữ các sự kiện hội thoại và tạo một **góc nhìn (view)** phù hợp để đưa vào prompt; nhờ đó có thể áp dụng cửa sổ hoặc compaction theo lượt.

Để dùng Session Memory trong dự án Spring Boot có JDBC `DataSource`, tài liệu chính thức cung cấp starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

Cần cấu hình JDBC DataSource phù hợp và tạo schema cho database được sử dụng. Starter cho phép Spring Boot tự cấu hình bean `SessionService`. Nếu dùng PostgreSQL/MySQL trong môi trường phát triển, có thể bật `spring.ai.session.repository.jdbc.initialize-schema=always` theo tài liệu và **không áp dụng tùy tiện trên database production**. Với thử nghiệm không cần JDBC, tài liệu cũng hướng dẫn khởi tạo `DefaultSessionService` kết hợp `InMemorySessionRepository`.

Thay phần `MemoryConfig` trước đó bằng cấu hình dưới đây, trong một **phương án chạy riêng**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.ai.session.SessionService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionConfig {

    @Bean
    ChatClient chatClient(ChatModel model, SessionService sessionService) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        SessionAdvisors.builder(sessionService).build()
                )
                .build();
    }
}
```

Các import `org.springframework.ai.session.advisor.SessionAdvisors` và `org.springframework.ai.session.SessionService` tương ứng với Spring AI 2.1.0. Nếu dùng phiên bản khác, hãy đối chiếu API và dependency trong tài liệu của đúng phiên bản đó.

Hai lần gọi:

```java
String sessionId = "session-" + UUID.randomUUID();

String first = chatClient.prompt()
        .user("Mình đang học Java 17. Chào mình bằng một câu.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Mình đang học phiên bản Java nào?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

Trong các đoạn mã này, `UUID` là `java.util.UUID`. `SessionAdvisors.session(sessionId)` đưa ID vào Advisor context với cùng mục đích như `ChatMemory.CONVERSATION_ID` ở API cũ. Session chưa có sẽ được tạo khi dùng lần đầu trong cơ chế Advisor. **Không đăng ký đồng thời cả hai cấu hình `MemoryConfig` và `SessionConfig` như hai bean `ChatClient` cùng mục đích** trong cùng bài demo.

So sánh nhanh:

| Chat Memory API cũ | Session Memory 2.1+ |
| --- | --- |
| `MessageChatMemoryAdvisor.builder(memory).build()` | `SessionAdvisors.builder(sessionService).build()` |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | `.advisors(SessionAdvisors.session(id))` |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` |
| `MessageWindowChatMemory` giới hạn số message | Session có view/window/filter và compaction theo lượt |
| Repository lưu message memory | Repository lưu các event của session |

Khi nâng cấp dự án đang sử dụng bảng lưu ChatMemory cũ, **không giả định dữ liệu tự chuyển sang Session Repository**. Đây là hai cơ chế và hai cấu trúc lưu trữ khác nhau.

## 11. Kết hợp bộ nhớ ngữ nghĩa và Vector Store ở mức nào?

Bài hai lượt chỉ cần **memory gần đây**; không cần Vector Store vì thông tin “Java 17” mới xuất hiện ngay ở lượt trước. Nhưng trong một hội thoại dài hàng trăm lượt, thông tin ban đầu có thể đã ra khỏi cửa sổ.

Khi đó, có thể lưu **những dữ kiện được phép giữ** vào Vector Store rồi truy hồi những đoạn liên quan để đưa vào prompt. Trong Spring AI, `VectorStoreChatMemoryAdvisor` là một hướng dành cho bộ nhớ ngữ nghĩa; khi xây dựng RAG từ tài liệu, các Advisor truy hồi cũng có thể giúp cung cấp dữ liệu ngoài.

Ba khác biệt cần nhớ:

- **Conversation ID:** phân tách cuộc hội thoại, tránh tải nhầm lịch sử giữa các cuộc trò chuyện.
- **Memory/Session:** giữ và cấp lại ngữ cảnh có liên quan theo quy tắc của ứng dụng.
- **Vector Store:** hỗ trợ truy hồi theo ý nghĩa, **không bảo đảm** đúng mọi dữ kiện cũ và **không thay thế** bộ nhớ tuần tự hoặc bản ghi lịch sử chính xác.

Nếu đưa dữ liệu hội thoại vào Vector Store, phải lọc ít nhất theo user/tenant phù hợp, kiểm tra quyền truy cập trước khi nạp vào prompt, lưu thời điểm để xử lý thông tin đã thay đổi, đặt chính sách xóa và tránh nhầm kết quả tương đồng với bằng chứng chính xác.

## 12. Bài tập tự kiểm tra

### Bài tập 1 — Hai lượt cùng mã

Chạy mã `TwoTurnsDemo`. Hãy xác định mã in ra ở đầu lần chạy, câu trả lời của lượt hai, số message còn trong memory. Thay đổi “Java 17” thành “Java 21” ở lượt một và kiểm tra lượt hai có sử dụng dữ kiện mới.

**Tiêu chí đạt:** cả hai request có cùng ID; không cần chép dữ kiện Java vào câu hỏi thứ hai; memory sau hai lượt giữ hai cặp message khi không có yếu tố khác làm thay đổi cửa sổ.

### Bài tập 2 — Hai mã khác nhau

Thay mã lượt hai bằng một ID mới. So sánh dữ liệu trong `chatMemory.get(firstId)` và `chatMemory.get(secondId)`. Giải thích vì sao model không còn căn cứ để biết người dùng ở hội thoại đầu đang học Java phiên bản nào.

**Tiêu chí đạt:** hai nhóm message độc lập; không trộn dữ kiện người dùng hoặc cuộc hội thoại.

### Bài tập 3 — Bỏ mã ở lượt hai

Gỡ `.advisors(a -> a.param(...))` ở một request đang dùng Memory Advisor. Quan sát loại exception và giải thích lý do cơ chế này yêu cầu định danh tường minh.

**Tiêu chí đạt:** hiểu rằng Advisor context không được tự động mang từ request trước sang request sau.

### Bài tập 4 — Vượt cửa sổ

Giảm giới hạn xuống `maxMessages(4)`, chạy nhiều hơn hai lượt và hỏi lại dữ kiện chỉ có ở lượt đầu. Dùng `chatMemory.get(id)` để kiểm tra lượt nào đã bị loại. Chỉ kết luận về memory khi đã quan sát trạng thái lưu trữ thực tế; model có thể đoán đúng ngẫu nhiên.

**Tiêu chí đạt:** phân biệt dữ liệu đã từng xuất hiện với dữ liệu còn được đưa vào prompt.

### Bài tập 5 — Nâng cấp Session

Đổi sang cấu hình `SessionAdvisors` ở Spring AI 2.1+, dùng cùng ID ở hai lượt, rồi thử đổi ID ở lượt hai. Hãy so sánh hành vi và giải thích sự khác nhau giữa **session lưu event** với **view được cấp cho model**.

## 13. Kết luận và checklist

Trước khi xem là hoàn thành bài học, hãy tự xác minh:

- [ ] Ứng dụng có `ChatModel` hoạt động và `ChatClient` được gắn Advisor quản lý memory/session.
- [ ] Mỗi lượt gọi đều truyền conversation ID trong Advisor context, không chỉ viết ID vào prompt.
- [ ] Hai lượt muốn nối tiếp sử dụng đúng **cùng một ID**.
- [ ] Hai cuộc hội thoại khác nhau sử dụng **ID khác nhau** và được server kiểm soát quyền.
- [ ] Có thể quan sát các message/event được lưu, không chỉ nhìn câu trả lời của mô hình.
- [ ] Hiểu giới hạn memory trong RAM, cửa sổ message và chi phí token.
- [ ] Biết rằng Spring AI 2.1+ ưu tiên **Session Memory** cho ứng dụng mới.

**Điểm cần nhớ:** `ChatClient` thực hiện lời gọi, **Advisor** quyết định cách chèn và cập nhật ngữ cảnh, **memory/session** lưu trạng thái cuộc hội thoại, còn `conversationId` giúp chúng phối hợp chính xác giữa các request.

### Tài liệu tham khảo chính thức

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): mô hình `ChatMemory`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor` và việc bắt buộc truyền conversation ID.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cách thiết lập `ChatClient` và tham số Advisor.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): kiến trúc Session Memory, starter và vòng đời session.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, truyền session ID và giới hạn khi xử lý đồng thời.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi API và quy tắc conversation ID khi nâng phiên bản.
