# Phân biệt cấu hình mặc định với tham số thay đổi theo hội thoại

> **Chương:** Tích hợp ChatClient  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Bối cảnh:** Quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; kết hợp bộ nhớ ngữ nghĩa `VectorStore`, kiểm soát quyền riêng tư, chi phí và tính nhất quán.  
> **Phạm vi API:** Spring AI **2.0.x** (ví dụ có thể dùng 2.0.3), Spring Boot **4.1.x**, Java **17+**. API memory truyền thống bị đánh dấu deprecated từ Spring AI 2.1.0; xem mục 15.

## 1. Vấn đề: một ChatClient phục vụ nhiều cuộc hội thoại

Giả sử ứng dụng trợ giảng có một nghìn học viên. Mọi học viên cần dùng **cùng cách trả lời**: tiếng Việt, lịch sự, kiến thức Java, có `MessageChatMemoryAdvisor`. Tuy nhiên, mỗi học viên có nhiều cuộc hội thoại khác nhau, và memory phải được tìm theo **đúng hội thoại của từng lần gọi**.

Nếu đặt `conversationId = "default"` vào cấu hình dùng chung, yêu cầu của học viên A có thể được ghi vào cùng memory mà học viên B đang đọc. Đây là lỗi phân tách dữ liệu, không phải lỗi của mô hình AI.

Ngược lại, tạo một `ChatClient` mới mỗi khi có request chỉ để gắn conversation ID cũng làm thiết kế rườm rà, dễ lẫn cấu hình provider, advisor và quản lý dependency. Cách làm phù hợp trong Spring AI là:

1. **Cấu hình dùng chung** trên `ChatClient.Builder`: model, system instruction ổn định, model options mặc định và danh sách Advisor.
2. **Tham số từng request** trên `chatClient.prompt()`: câu hỏi thực tế, `conversationId`, tham số template, tùy chọn model cần điều chỉnh và metadata nghiệp vụ phù hợp.
3. **Trạng thái hội thoại** trong `ChatMemoryRepository`, được truy cập bởi `ChatMemory` theo ID; trạng thái không nằm trong biến cục bộ toàn cục của `ChatClient`.

Bài học giúp bạn phân biệt ba tầng này, tích hợp đúng Advisor và kiểm tra hai hội thoại độc lập khi dùng lại cùng một bean `ChatClient`.

## 2. Ba tầng cấu hình không được nhầm lẫn

| Tầng | Tồn tại trong phạm vi nào? | Đặt bằng đâu? | Ví dụ |
| --- | --- | --- | --- |
| **Mặc định của ChatClient** | Dùng làm giá trị nền cho các request của client được xây dựng | `ChatClient.Builder.defaultSystem(...)`, `defaultOptions(...)`, `defaultAdvisors(...)`, `defaultTools(...)` | Trợ giảng trả lời tiếng Việt; dùng memory advisor |
| **Tham số của request** | Chỉ áp dụng cho lần `prompt().call()` hoặc `prompt().stream()` đang tạo | `.user(...)`, `.system(...)`, `.options(...)`, `.advisors(a -> a.param(...))` | Câu hỏi mới; conversation ID của thread; ngôn ngữ đã chọn |
| **Memory theo hội thoại** | Qua nhiều lượt của cùng conversation ID, phụ thuộc repository/retention | `ChatMemory` → `ChatMemoryRepository` | Các cặp USER/ASSISTANT còn trong cửa sổ |

**`ChatClient` không tự là một kho lịch sử.** Một client đã được cấu hình `MessageChatMemoryAdvisor` có thể chia sẻ cho nhiều request; advisor lấy và cập nhật ngữ cảnh từ repository dựa trên ID của request đó.

```mermaid
flowchart TD
    B["Khởi động ứng dụng"] --> C["ChatClient bean<br/>defaultSystem + defaultAdvisors"]
    C --> A["Request A<br/>user=A, thread=1"]
    C --> D["Request B<br/>user=B, thread=4"]
    A --> AA["Advisor context<br/>CONVERSATION_ID = key-A1"]
    D --> BB["Advisor context<br/>CONVERSATION_ID = key-B4"]
    AA --> M["MessageChatMemoryAdvisor"]
    BB --> M
    M --> W["MessageWindowChatMemory"]
    W --> R[("ChatMemoryRepository")]
    R --> RA["Memory key-A1"]
    R --> RB["Memory key-B4"]
```

### Hai loại “mặc định” khác nhau

**Mặc định của Builder** là một cấu hình mà *ứng dụng chủ động* thiết lập khi tạo client. **Conversation ID mặc định của Spring AI memory advisor** là một chuyện khác: trong Spring AI 2.0.x, không có ID dự phòng do framework cấp. Nếu dùng memory advisor mà bỏ `ChatMemory.CONVERSATION_ID`, lời gọi sẽ ném `IllegalArgumentException`.

Không được dùng hằng `ChatMemory.DEFAULT_CONVERSATION_ID` hoặc gọi `MessageChatMemoryAdvisor.builder(...).conversationId(...)` theo ví dụ Spring AI cũ: những API này đã bị loại khỏi nhánh 2.0.x.

## 3. Bảng ánh xạ: cấu hình chung hay giá trị theo hội thoại?

| Thành phần | Nên khai báo ở đâu? | Vì sao? |
| --- | --- | --- |
| Chỉ dẫn nền “Bạn là trợ giảng Java; trả lời rõ ràng” | `defaultSystem(...)` trên builder | Áp dụng đồng nhất cho các yêu cầu |
| `MessageChatMemoryAdvisor` và `ChatMemory` | `defaultAdvisors(...)` / bean dùng chung | Tránh lặp cách lắp chuỗi ở mọi nơi |
| `maxMessages` và loại repository | Bean `MessageWindowChatMemory` | Đây là chính sách memory, không phải dữ liệu của người hỏi |
| Model và tùy chọn model mặc định | Cấu hình model / `defaultOptions(...)` | Thống nhất năng lực và ngân sách nền |
| `conversationId` | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` **mỗi lần gọi** | Cô lập bộ nhớ từng cuộc hội thoại |
| Câu hỏi hiện tại | `.user(message)` mỗi request | Nội dung thay đổi theo lượt |
| Ngôn ngữ hiển thị đã được phép | Tham số template `.system(s -> s.param(...))` hoặc lựa chọn template trên server | Không cần tạo client mới |
| Mức sáng tạo của một lượt đặc biệt | `.options(...)` trên request, sau kiểm tra chính sách | Có thể thay đổi tùy tác vụ hoặc gói dịch vụ |
| Tool chỉ được phép cho một người dùng | Chọn tool ở tầng request sau phân quyền | Không mở rộng quyền tool mặc định cho mọi người |
| Bộ lọc tenant/conversation của Vector Store | Tham số truy hồi theo request hoặc cấu hình truy vấn có scope | Không được trộn các tenant trong semantic memory |

Khi một yêu cầu cần điều chỉnh giá trị vốn có mặc định, phương thức tương ứng ở request có thể cung cấp cấu hình riêng. Nhưng **nguyên tắc ghi đè/ghép** có thể khác giữa system prompt, model options, advisors và tools; không suy từ một loại sang loại khác. Đặc biệt, thêm Advisor theo request không có nghĩa chắc chắn đã loại bỏ Advisor mặc định.

## 4. Tạo một ChatClient được cấu hình mặc định

Với một model starter Spring AI 2.0.x đã có trên classpath, Spring Boot cung cấp `ChatClient.Builder` để tạo client. Ví dụ:

```java
package com.example.learning;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LearningChatConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient learningChatClient(
            ChatClient.Builder builder, ChatMemory memory) {

        return builder
                .defaultSystem("""
                        Bạn là trợ giảng Java và Spring AI.
                        Trả lời bằng tiếng Việt, rõ ràng và có ví dụ.
                        Nếu không có đủ dữ kiện, hãy nói rõ giới hạn.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

**Chức năng từng bean:**

- `ChatMemoryRepository` là nơi lưu và truy xuất thông điệp; trong cấu hình Spring AI có thể được auto-configure với in-memory khi chưa có repository khác. Nếu cần lưu qua restart, thay bằng JDBC hoặc backend phù hợp.
- `ChatMemory` chọn cửa sổ tối đa **12 message**; số này không phải 12 token hoặc 12 lượt hỏi đáp.
- `MessageChatMemoryAdvisor` được lắp **một lần** vào cấu hình `ChatClient`, nhưng hoạt động dựa trên ID của từng request.
- `defaultSystem` chỉ chứa chỉ dẫn dùng chung. **Không có tên, message, conversation ID hoặc bí mật của học viên cụ thể** trong cấu hình này.

`ChatClient.Builder` do Spring Boot cung cấp là bean **prototype** theo tài liệu; có thể inject và `build()` trong lúc khởi tạo một `ChatClient` bean. Trong service, giữ `ChatClient` đã xây để dùng lại và tạo `prompt()` mới cho mỗi lần gọi. Không giữ chung một đối tượng request spec đang xây rồi sửa nội dung của nó từ nhiều thread.

> Ví dụ cần một model starter phù hợp để có `ChatClient.Builder`, chẳng hạn `spring-ai-starter-model-openai` hoặc một provider khác. Có thể biên dịch và kiểm tra wiring mà chưa gọi model; khi gọi provider thật cần cấu hình khóa/kết nối riêng và có thể phát sinh chi phí.

## 5. Truyền conversation ID cho từng yêu cầu

Sau khi có `ChatClient` chung, mã gọi chỉ cần truyền dữ liệu riêng cho cuộc hội thoại:

```java
String conversationId = "demo:student-a:thread-1";

String first = chatClient.prompt()
        .user("Tôi đang học ChatMemoryRepository.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Tôi đang học khái niệm nào?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Hai lời gọi dùng **cùng conversation ID**. `MessageChatMemoryAdvisor` đọc history của ID đó trước khi gọi model, rồi cập nhật memory sau lượt trao đổi. Khi gửi lời gọi với ID khác:

```java
String otherConversationId = "demo:student-b:thread-1";

String answer = chatClient.prompt()
        .user("Tôi đã nói đang học gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, otherConversationId))
        .call()
        .content();
```

Memory của `otherConversationId` là một phạm vi riêng, dù cả ba lời gọi cùng dùng **một `ChatClient` và cùng một `ChatMemoryRepository`**. Trợ lý không nên biết được nội dung học viên A chỉ nói trong thread của A khi trả lời câu hỏi của B, trừ khi thông tin đó đến từ nguồn hợp lệ khác.

### Tại sao truyền trong `.advisors(...)`?

Spring AI dùng `AdvisorSpec` để cấp **context parameters** cho chuỗi Advisor:

```java
// Dạng rút gọn của API cấu hình advisor.
interface AdvisorSpec {
    AdvisorSpec param(String key, Object value);
    AdvisorSpec params(java.util.Map<String, Object> values);
    // Ngoài ra còn có các overload thêm Advisor vào chuỗi.
}
```

`ChatMemory.CONVERSATION_ID` là **key do memory advisor hiểu**, không phải một đoạn text phải nhét vào user message. Sử dụng đúng key được định nghĩa giúp Advisor lấy lịch sử từ repository và xử lý namespace riêng cho mỗi lần gọi.

**Sai lầm:** viết `.user("conversationId=" + id + "\\n" + question)` không khiến `MessageChatMemoryAdvisor` tự phân vùng memory theo ID đó. Đây chỉ là một phần text đưa vào mô hình; advisor vẫn thiếu tham số bắt buộc.

## 6. Ví dụ service: ID do backend quyết định, không tin dữ liệu client

Trong ứng dụng nhiều người dùng, client có thể gửi một `threadId` qua URL/JSON. Backend phải xác định **tenant và user đã xác thực**, kiểm tra chủ sở hữu thread rồi tạo khóa memory. Không tin hoàn toàn một `conversationId` thô từ browser.

Ví dụ service sau có một policy kiểm tra quyền sở hữu thread; `VerifiedIdentity` chỉ được tạo sau khi xác thực, còn `ConversationAccessPolicy` phải được triển khai bằng dữ liệu quyền sở hữu của ứng dụng:

```java
package com.example.learning;

import java.util.Objects;
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

record VerifiedIdentity(UUID tenantId, UUID userId) {}

interface ConversationAccessPolicy {
    // Ném lỗi nếu thread không thuộc đúng tenant và user.
    void requireOwner(UUID tenantId, UUID userId, UUID threadId);
}

@Service
public class LearningChatService {

    private final ChatClient chatClient;
    private final ConversationAccessPolicy accessPolicy;

    public LearningChatService(
            ChatClient chatClient, ConversationAccessPolicy accessPolicy) {
        this.chatClient = chatClient;
        this.accessPolicy = accessPolicy;
    }

    public String ask(
            VerifiedIdentity identity, UUID threadId, String question) {

        Objects.requireNonNull(identity, "authenticated identity");
        Objects.requireNonNull(threadId, "threadId");
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question is empty");
        }

        // Bắt buộc thực thi kiểm tra quyền TRƯỚC khi tải memory.
        accessPolicy.requireOwner(
                identity.tenantId(), identity.userId(), threadId);

        // Ví dụ dùng UUID nội bộ, không đưa email/số điện thoại vào ID.
        String memoryId = "t/" + identity.tenantId()
                + "/u/" + identity.userId()
                + "/c/" + threadId;

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, memoryId))
                .call()
                .content();
    }
}
```

**Giới hạn có chủ đích của ví dụ:** cần một bean thực sự triển khai `ConversationAccessPolicy` dựa vào database của sản phẩm và một controller lấy `VerifiedIdentity` từ cơ chế xác thực. Không tạo `VerifiedIdentity` bằng `userId` do client tự khai. Chỉ khi policy trả về hợp lệ, service mới tiếp tục truy xuất memory.

Không nên đưa nguyên địa chỉ email hoặc thông tin cá nhân vào conversation ID, key của Redis/Cassandra hay log. UUID là ví dụ có cấu trúc, nhưng **UUID không thay thế phân quyền**; người dùng biết ID người khác vẫn không được phép đọc hoặc xóa thread đó.

### Truyền tham số từng request không gây trộn lẫn

Mỗi lần gọi `chatClient.prompt()` xây một request spec riêng; biến `memoryId` nằm trong local scope của method `ask`. Không sử dụng field như:

```java
// Sai: field chung thay đổi giữa các HTTP request.
private String currentConversationId;

// Request A thay field thành "A", request B thay thành "B";
// khi advisor chạy, request A có thể dùng nhầm ID của B.
```

Ngay cả khi dùng repository phân tán, một ID bị chia sẻ hoặc bị ghi sai vẫn có thể làm lộ memory. Việc phân quyền cần kiểm tra tại điểm **đọc, ghi, xóa** và cả các công cụ truy xuất qua vector store.

## 7. Phân biệt ba loại `param` trong ChatClient

Spring AI có nhiều phương thức tên `param` nhưng phục vụ **mục đích khác nhau**. Đây là nguồn gây nhầm lẫn phổ biến:

| Cú pháp | Dữ liệu đi đến đâu? | Mục tiêu |
| --- | --- | --- |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | Context của **Advisor** | Chọn memory theo hội thoại |
| `.system(s -> s.param("language", "vi"))` | Placeholder của **system prompt template** | Render chỉ dẫn system |
| `.user(u -> u.param("topic", "Java"))` | Placeholder của **user prompt template** | Render câu hỏi/ngữ cảnh user |
| `.options(...)` | **Model request options** | Điều chỉnh temperature, model hoặc tham số provider |

Ví dụ builder dùng placeholder trong chỉ dẫn mặc định:

```java
ChatClient client = builder
        .defaultSystem("""
                Bạn là trợ giảng kỹ thuật.
                Hãy trả lời bằng ngôn ngữ {language}.
                """)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String result = client.prompt()
        .system(s -> s.param("language", "tiếng Việt"))
        .user("Giải thích vai trò của ChatMemoryRepository.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Khi đó `language` được dùng để render chỉ dẫn, còn `conversationId` chỉ được trao cho Advisor để truy xuất memory. **`.system(s -> s.param(...))` không thay thế `.advisors(a -> a.param(...))`.** Tương tự, ghi `conversationId` vào `.user(...)` cũng không thay thế tham số Advisor.

Chỉ cho phép các giá trị ngôn ngữ có trong danh sách ứng dụng đã kiểm soát, ví dụ tiếng Việt/tiếng Anh. Nếu cho người dùng nhập một chuỗi tuỳ ý làm tham số system prompt, họ có thể vô tình hoặc cố ý đưa thêm chỉ dẫn không được phép vào vai trò system.

## 8. Mặc định của model so với tùy chọn riêng từng lần gọi

Các tham số như `temperature` và số token đầu ra thường có thể thiết lập mặc định khi xây client rồi điều chỉnh theo request. Ví dụ minh họa với model provider OpenAI trên Spring AI 2.0.x:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;

// builder đến từ Spring Boot hoặc ChatClient.builder(chatModel).
ChatClient client = builder
        .defaultOptions(OpenAiChatOptions.builder()
                .temperature(0.2))
        .build();

// Một tác vụ sáng tạo hơn cần tùy chọn riêng ở request.
String creative = client.prompt()
        .user("Hãy đưa ba ví dụ vui về Java records.")
        .options(OpenAiChatOptions.builder()
                .temperature(0.7))
        .call()
        .content();
```

**Diễn giải:** cấu hình nhiệt độ 0.2 là lựa chọn nền; request sáng tạo chủ động đặt 0.7. Các tùy chọn được framework/model merge theo quy tắc riêng; nên kiểm tra **request thực tế** khi dùng nhiều trường, vì không phải mọi model/provider hỗ trợ cùng một tập thuộc tính. Lưu ý Spring AI 2.0.x có các overload `defaultOptions(ChatOptions.Builder)` và `options(ChatOptions.Builder)`; tránh trộn chữ ký API của nhánh khác.

Với hệ thống nhiều tenant, **không nên cho client tự quyết định tùy ý** model, temperature hoặc token limit. Server cần chặn ngưỡng chi phí và quyền truy cập model trước khi tạo prompt.

## 9. Sai lầm: gán một conversation ID mặc định cho cả ứng dụng

Ví dụ sau dùng một ID cố định trong cấu hình chung:

```java
// Không dùng trong ứng dụng nhiều người dùng.
ChatClient unsafe = builder
        .defaultAdvisors(a -> a
                .advisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .param(ChatMemory.CONVERSATION_ID, "shared-chat"))
        .build();
```

Khi một request không truyền ID riêng, nó có thể dùng `"shared-chat"` và đọc lại thông điệp của request khác. Việc framework **không tự cấp conversation ID mặc định** không ngăn ứng dụng tự tạo một ID chung không an toàn như trên.

Cấu hình đúng là đăng ký Advisor ở mức Builder và **bắt buộc cung cấp ID tại từng lần gọi**:

```java
ChatClient safe = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = safe.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Những mẫu sai khác cần tránh:

- **Chỉ có `.defaultAdvisors(memoryAdvisor)` mà không truyền ID:** sẽ lỗi `IllegalArgumentException` với memory advisor của Spring AI 2.0.x.
- **Dùng `ChatMemory.DEFAULT_CONVERSATION_ID` hoặc `builder.conversationId(...)`:** API cũ đã bị loại trong nhánh này.
- **Tạo một `new MessageWindowChatMemory` cùng RAM repository riêng trên mỗi request:** mất ngữ cảnh ở request tiếp theo.
- **Ghi `chatMemory.add(...)` thủ công sau khi Advisor đã ghi lượt đó:** message bị lặp, cửa sổ đầy sớm và tốn token.
- **Đặt ID trong text của user hoặc system:** không làm memory advisor tự phân vùng kho lưu trữ.
- **Dùng cùng ID cho nhiều thread của một người:** các chủ đề, hướng dẫn và quyền truy cập có thể lẫn nhau.

## 10. Advisor mặc định và Advisor thêm theo request

Khi một Advisor được khai báo trong `defaultAdvisors(...)`, nó là một phần cấu hình của các lời gọi dùng client đó. Một request có thể truyền **tham số** cho Advisor, đồng thời có thể thêm Advisor khác:

```java
ChatClient client = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user(userQuestion)
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, conversationId)
                .param("app.request-kind", "learning"))
        .call()
        .content();
```

Ở đây `"app.request-kind"` chỉ là key nghiệp vụ minh họa: tự nó **không thay đổi hành vi memory** nếu không có Advisor tự viết đọc key đó. Không lạm dụng Advisor context làm nơi lưu trạng thái dài hạn; nó gắn với **lượt gọi**, còn memory nhiều lượt nằm ở repository.

Nếu có thêm `QuestionAnswerAdvisor` hoặc `VectorStoreChatMemoryAdvisor` để thực hiện truy hồi ngữ nghĩa:

```java
ChatClient clientWithRag = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                QuestionAnswerAdvisor.builder(vectorStore).build())
        .build();
```

Đó là **một cấu hình client khác**; không phải vì cùng `conversationId` mà Vector Store tự hiểu quyền truy cập tenant. Các tham số lọc truy hồi phải do ứng dụng truyền/cấu hình theo contract của advisor tương ứng. Đặc biệt:

- `MessageChatMemoryAdvisor` nạp những message còn trong cửa sổ thời gian theo ID.
- `VectorStoreChatMemoryAdvisor` truy hồi thông điệp liên quan theo embedding và độ tương đồng; không bảo đảm thứ tự hội thoại.
- `QuestionAnswerAdvisor` truy hồi tài liệu phục vụ RAG; không đồng nghĩa với cơ chế lưu chat memory.
- Nếu hai Advisor cùng đưa một đoạn vào prompt, có thể **lặp ngữ cảnh và tăng token**; đo và điều chỉnh theo hành vi thực.

`getOrder()` của Advisor quyết định thứ tự ở chiều request; nếu cần kiểm soát việc đọc memory, truy hồi và xử lý tool, kiểm tra tên/order trên các Advisor đã tạo. Đừng mặc định rằng thứ tự xuất hiện trong `defaultAdvisors(...)` luôn là thứ tự chạy.

## 11. Streaming vẫn phải truyền ID theo request

Với `chatClient.prompt().stream()`, dữ liệu cùng conversation ID vẫn phải được đưa vào Advisor context của từng lần gọi:

```java
// Flux<String>, yêu cầu provider và stack streaming đã cấu hình.
reactor.core.publisher.Flux<String> chunks = chatClient.prompt()
        .user("Giải thích MessageWindowChatMemory.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
```

Luồng token có thể hoàn tất, lỗi hoặc bị client hủy. Không tự thêm mỗi chunk vào `ChatMemory` như một `AssistantMessage` riêng. Khi cần bảo đảm một lượt được ghi đúng một lần, hãy hiểu cách memory advisor của phiên bản đó xử lý kết thúc stream, retry và cancellation.

Không sử dụng một biến global `currentConversationId` để truyền cho nhiều stream song song: thời điểm subscribe và thời điểm đọc dữ liệu có thể khác nhau, làm trộn ID. Mỗi stream phải mang theo scope của chính nó và chính sách phân quyền đã được thực thi trước khi bắt đầu.

## 12. Kiểm tra cách phân vùng memory mà không gọi model

Trước khi kiểm tra `ChatClient` với provider thật, bạn có thể kiểm tra nguyên tắc **repository theo conversation ID** hoàn toàn độc lập:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(10)
        .build();

String a = "tenant-a:user-1:thread-1";
String b = "tenant-a:user-2:thread-1";

memory.add(a, List.of(
        new UserMessage("Tôi học về ChatClient."),
        new AssistantMessage("Ta sẽ tìm hiểu Advisor.")));

memory.add(b, List.of(
        new UserMessage("Tôi học về Spring Data."),
        new AssistantMessage("Ta sẽ tìm hiểu Repository.")));

List<Message> historyA = memory.get(a);
List<Message> historyB = memory.get(b);

// A chỉ có hai message của A; B chỉ có hai message của B.
System.out.println(historyA.get(0).getText()); // Tôi học về ChatClient.
System.out.println(historyB.get(0).getText()); // Tôi học về Spring Data.
```

Đây là kiểm tra trực tiếp `ChatMemory` và repository: **chưa xác minh đường truyền `.advisors(a -> a.param(...))` của ChatClient**. Với integration test, cần gọi thật qua `ChatClient` có fake/model stub phù hợp hoặc provider test, sau đó kiểm tra nội dung repo theo A/B.

### Ma trận test tích hợp nên có

| Kiểm thử | Cách chạy | Điều cần xác nhận |
| --- | --- | --- |
| ID bắt buộc | Gọi `ChatClient` có memory advisor nhưng bỏ `CONVERSATION_ID` | Nhận `IllegalArgumentException` trước khi lưu memory |
| Cùng ID, hai lượt | Gọi hai lần với ID A | Memory A chứa hai lượt trong giới hạn |
| Hai ID cùng một client | A và B thay phiên gọi `ChatClient` chung | Memory A/B độc lập |
| Hai thread của một user | ID A1 và A2 | Mỗi thread có trạng thái riêng |
| Đổi `.user(...)` | Giữ cùng ID, đổi câu hỏi | Message mới được ghi theo đúng ID |
| Template parameter | Builder có `{language}`, mỗi request cấp ngôn ngữ hợp lệ | System prompt được render đúng, không ảnh hưởng conversation ID |
| Model option per request | Thay temperature trong một request | Model nhận cấu hình mong đợi, request khác vẫn dùng nền |
| Quyền đọc thread | Người dùng B đưa thread ID của A | Access policy chặn trước bước truy xuất memory |
| Request song song | Cùng ID, hai request đồng thời | Không lost update sau khi áp dụng biện pháp đồng bộ |
| ChatClient chung, nhiều instance | Hai instance dùng chung JDBC/NoSQL repo | Cùng ID đọc lại đúng context sau restart |
| Có Vector Store | Hai tenant có vector metadata khác nhau | Retrieval không trả dữ liệu tenant khác |
| Hủy stream | Ngắt luồng trong khi model đang trả | Không ghi message chưa hoàn chỉnh hoặc lặp ngoài chính sách |

**Gợi ý phép thử lỗi thiếu ID với JUnit 5** (đặt trong test có `chatClient` đã gắn memory advisor và model stub):

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

assertThrows(IllegalArgumentException.class, () ->
        chatClient.prompt()
                .user("Tôi đang học phần nào?")
                .call()
                .content());
```

Assertion này kiểm tra hợp đồng **bắt buộc ID** trên Spring AI 2.0.x. Những test dùng model thật có thể phát sinh chi phí, nên ưu tiên fake/model stub và kiểm tra repository/Advisor context; câu trả lời từ LLM là xác suất, không nên dùng nguyên văn để làm assertion duy nhất.

## 13. Tính nhất quán, bảo mật và chi phí khi chia sẻ ChatClient

### 13.1. Phân tách dữ liệu là trách nhiệm của ứng dụng

`ChatMemory.CONVERSATION_ID` chỉ là khóa tìm dữ liệu. Spring AI không biết ID đó có thuộc đúng người dùng hay không. Vì vậy:

- Xác thực principal và xác minh chủ sở hữu thread tại service **trước khi gọi ChatClient**.
- Dùng ID khác nhau cho mỗi tenant/user/thread; ID được sinh và kiểm soát ở backend.
- Áp dụng phân quyền khi xem, export, xóa memory; không cho client đọc tùy ý `findConversationIds()`.
- Không đưa raw PII vào ID, log hoặc tracing nếu có thể tránh; mã hóa và áp dụng retention cho kho lưu trữ.
- Nếu dùng vector store, áp dụng filter theo tenant và conversation khi thích hợp, kiểm tra cả kết quả retrieval và dữ liệu sẽ xóa.

### 13.2. Truy cập đồng thời cùng một conversation

Việc tái sử dụng `ChatClient` không đồng nghĩa mọi thao tác repository đều tuần tự. Hai request cùng ID có thể cùng đọc snapshot cũ, gọi model riêng rồi cùng cập nhật memory:

```text
A: get(id) -> history cũ -> gọi model -> saveAll(id, history + A)
B: get(id) -> history cũ -> gọi model -> saveAll(id, history + B)
                                      => có thể mất lượt A hoặc B
```

Với `MessageWindowChatMemory`, thêm message và cắt cửa sổ là một quy trình read–modify–write. Nếu ứng dụng yêu cầu thứ tự hội thoại nghiêm ngặt, cần tuần tự hóa theo conversation ID, optimistic locking/transaction hoặc một cơ chế điều phối phù hợp. Khóa `synchronized` trong một instance chưa đủ khi ứng dụng chạy nhiều instance.

### 13.3. Chi phí và giới hạn context

Default model options, số Advisor, độ dài prompt và giá trị riêng từng request đều ảnh hưởng chi phí. Một `MessageWindowChatMemory` giữ `maxMessages=12` không có nghĩa chỉ dùng tối đa 12 token. Một message dài, tool definitions và nội dung từ `VectorStore` vẫn có thể khiến request rất lớn.

Đo số **model calls**, token input/output, số message trong memory, độ dài retrieval, thời gian model/DB và chi phí theo tenant. Hạn chế chọn model/temperature/token limit tùy ý từ client không xác thực; áp dụng quota/giới hạn ở server. Advisor log cũng không nên ghi toàn bộ lịch sử hội thoại ra hệ thống quan sát.

## 14. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `IllegalArgumentException` khi gọi memory Advisor | Bỏ `ChatMemory.CONVERSATION_ID` hoặc ID null | Truyền ID từ backend ở **mọi** request |
| Hai học viên thấy lịch sử của nhau | Dùng `"default"` hoặc ID chung trong cấu hình builder | Tách ID theo tenant/user/thread; xác minh quyền sở hữu |
| Không nhớ câu hỏi trước | Mỗi request tạo `ChatMemory`/repository in-memory riêng hoặc đổi ID | Tạo memory bean dùng chung và duy trì cùng ID cho thread |
| Đổi ID nhưng memory không tách | ID thực tế gửi xuống advisor không đổi, dùng field mutable | Đặt ID trong biến local của request, kiểm tra context và khóa repo |
| Builder báo `conversationId(...)` không tồn tại | Copy ví dụ từ Spring AI cũ | Bỏ API cũ; truyền `.advisors(a -> a.param(...))` |
| Thêm ID trong user prompt nhưng vẫn lỗi | Nhầm text prompt với Advisor context | Dùng `AdvisorSpec.param` |
| Đổi `.system(s -> s.param(...))` nhưng memory không theo ID | Nhầm template parameter với conversation ID | Phân biệt hai cơ chế `param` |
| Hai lần ghi một lượt | Advisor đã lưu nhưng service tiếp tục `memory.add` | Chọn một nơi quản lý ghi memory |
| Request khác bị ảnh hưởng cấu hình | Giữ chung request spec/builder mutable hoặc field current ID | Xây request mới bằng `chatClient.prompt()` |
| Sau restart mất lịch sử | Dùng `InMemoryChatMemoryRepository` | Dùng kho bền vững phù hợp và test qua restart |
| Truy hồi Vector Store lộ dữ liệu tenant khác | Thiếu filter/kiểm tra quyền | Áp dụng filter theo người dùng/tenant và kiểm thử |
| Chi phí tăng bất ngờ | Đưa nhiều history/retrieval vào prompt hoặc thay model options không giới hạn | Kiểm soát quota, token budget, Advisor và logging |

## 15. Lưu ý phiên bản và tài liệu tham khảo

Nội dung dùng **Spring AI 2.0.x** để thực hành `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`. Từ Spring AI **2.1.0**, các API memory truyền thống này được đánh dấu **deprecated**, dự kiến bị loại ở **3.0.0**; ứng dụng mới trên nhánh 2.1.x nên nghiên cứu `SessionMemoryAdvisor`, `SessionTurnAdvisor` và dịch vụ lưu session tương ứng.

Khái niệm cấu hình chung so với dữ liệu từng request vẫn áp dụng: một client có defaults, trong khi **session/conversation identity và yêu cầu hiện tại phải được xác định cho mỗi lần gọi**. Tên khóa và các Advisor cụ thể của Session Memory khác API cũ; không chuyển đổi bằng cách thay mỗi tên class mà bỏ qua hướng dẫn migration.

Nguồn chính thức:

- [Spring AI 2.0 — ChatClient API, defaults, prompt options và AdvisorSpec](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Chat Memory, conversation ID bắt buộc](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — Advisors API và đăng ký mặc định](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0 — Upgrade Notes, bỏ DEFAULT_CONVERSATION_ID và builder.conversationId](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0.1 Javadoc — DefaultChatClientBuilder](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/DefaultChatClientBuilder.html)
- [Spring AI — Session Memory, ChatClient Integration của nhánh mới](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Chat Memory API hiện hành và cảnh báo deprecated](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

## 16. Bài tập áp dụng

**Tình huống:** Một nền tảng học Java có ba học viên. Học viên A mở hai thread về ChatClient và Vector Store; học viên B mở một thread về JDBC. Mọi người dùng chung một `ChatClient` với `MessageChatMemoryAdvisor` và `MessageWindowChatMemory`.

1. Tạo bean `ChatMemory` với `maxMessages(8)` và bean `ChatClient` có `defaultSystem(...)` cùng `defaultAdvisors(...)`. Giải thích vì sao không đặt conversation ID trong bean.
2. Thiết kế ba memory key khác nhau cho A/thread-1, A/thread-2 và B/thread-1. Giải thích nguồn gốc của tenant/user/thread ID và bước xác minh quyền sở hữu.
3. Gửi hai lượt cho A/thread-1, một lượt cho A/thread-2 và một lượt cho B/thread-1. Ghi lại nội dung `chatMemory.get(id)` theo từng key để xác nhận không trộn lịch sử.
4. Thực hiện một cuộc gọi không có `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, ...))`. Dự đoán exception trên nhánh 2.0.x.
5. Tạo một `defaultSystem` chứa placeholder `{language}`; truyền `"tiếng Việt"` vào `.system(s -> s.param(...))`, sau đó giải thích khác biệt so với `.advisors(a -> a.param(...))`.
6. Thiết lập một model option mặc định và thay giá trị trong một request được cho phép. Xác định giá trị thực được gửi model và cách bảo đảm request khác không bị ảnh hưởng.
7. Cho hai request của cùng thread chạy đồng thời; mô tả tình huống lost update và cơ chế sẽ chọn để kiểm soát thứ tự.
8. Bổ sung `VectorStoreChatMemoryAdvisor` hoặc `QuestionAnswerAdvisor`. Đề xuất cơ chế lọc tenant và ngân sách token cho memory cộng tài liệu truy hồi.

**Tiêu chí đạt:** xác định chính xác đâu là **defaults của ChatClient**, đâu là **tham số request**, đâu là **state trong repository**; truyền conversation ID riêng cho từng lượt; không dùng ID chung; phân biệt template `param` với Advisor `param`; bảo vệ quyền truy cập, chi phí và dữ liệu khi có nhiều người dùng.
