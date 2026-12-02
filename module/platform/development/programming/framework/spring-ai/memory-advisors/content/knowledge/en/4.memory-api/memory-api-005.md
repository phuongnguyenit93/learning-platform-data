# ChatMemory.CONVERSATION_ID và tham số ngữ cảnh của Advisor trong Spring AI

## 1. Vì sao một câu hỏi phải đi kèm định danh hội thoại?

Mô hình ngôn ngữ không tự biết yêu cầu hiện tại thuộc cuộc trò chuyện nào. Nếu một ứng dụng cung cấp chatbot cho nhiều người, câu hỏi “Vậy cách thứ hai thì sao?” chỉ có ý nghĩa khi ứng dụng đọc đúng các thông điệp người dùng và trợ lý đã trao đổi trong **chính cuộc hội thoại đó**. Trong Spring AI, giá trị `conversationId` thường đóng vai trò khóa để `ChatMemory` tìm và cập nhật lịch sử.

Ví dụ:

```text
Hội thoại A
User:      Tôi đang tìm cách lưu lịch sử bằng JDBC.
Assistant: Bạn có thể dùng ChatMemoryRepository phù hợp.
User:      Vậy nó lưu dữ liệu trong bảng nào?

Hội thoại B
User:      Tôi đang dùng Vector Store để truy hồi tài liệu.
Assistant: Hãy đặt bộ lọc phạm vi dữ liệu khi tìm kiếm.
User:      Vậy nó lưu dữ liệu trong bảng nào?
```

Hai câu cuối giống nhau về mặt văn bản nhưng nhắc đến hai chủ đề khác nhau. Nếu ứng dụng lấy lịch sử theo khóa sai, mô hình có thể trả lời lạc đề hoặc vô tình tiết lộ nội dung của người dùng khác.

Trong module **SPRING_AI_MEMORY_ADVISORS**, thuộc chương **API bộ nhớ**, chúng ta học cách dùng `ChatMemory`, `ChatMemoryRepository` và Memory Advisor kết hợp `ChatClient` để quản lý lịch sử, giới hạn cửa sổ ngữ cảnh, mở rộng truy hồi dài hạn bằng Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán. Chủ đề cụ thể của bài này là **`ChatMemory.CONVERSATION_ID` và cách đưa tham số ngữ cảnh vào Advisor theo từng lượt gọi**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `conversationId`, tham số Advisor, nội dung prompt và dữ liệu lưu trong repository.
2. Giải thích lý do dùng hằng `ChatMemory.CONVERSATION_ID` thay vì tự viết tên khóa ở nhiều nơi.
3. Truyền `conversationId` trên từng request của `ChatClient` bằng `.advisors(spec -> spec.param(...))`.
4. Hiểu luồng Memory Advisor dùng khóa này để đọc lịch sử, ghép prompt, gọi mô hình và lưu lượt tương tác.
5. Tổ chức định danh hội thoại an toàn cho nhiều người dùng, nhiều tenant và nhiều request đồng thời.
6. Chẩn đoán các trường hợp “mất trí nhớ”, trộn hội thoại, ghi trùng lịch sử hoặc vượt giới hạn token.

## 2. Ba khái niệm cần tách bạch ngay từ đầu

| Khái niệm | Nơi sử dụng | Chức năng | Có mặc nhiên được gửi đến mô hình? |
| --- | --- | --- | --- |
| `conversationId` | Ứng dụng và `ChatMemory` | Định danh một chuỗi trao đổi cần đọc/ghi lịch sử | Không. Nó là khóa định tuyến bộ nhớ; chỉ xuất hiện trong prompt nếu ứng dụng chủ động đưa vào. |
| `ChatMemory.CONVERSATION_ID` | API của Spring AI | Hằng khóa chuẩn để Memory Advisor tìm giá trị `conversationId` trong tham số ngữ cảnh | Bản thân hằng không phải nội dung prompt. |
| **Advisor parameter/context** | Chuỗi xử lý `ChatClient` và Advisor | Mang metadata theo lời gọi, chẳng hạn ID hội thoại | Không mặc nhiên. Advisor phải quyết định cách sử dụng. |
| `UserMessage` / `SystemMessage` | Prompt gửi mô hình | Chuyển câu hỏi và chỉ dẫn cần thiết | Có, khi chúng là thành phần của prompt đã được xây. |
| `ChatMemoryRepository` | Tầng lưu trữ | Lưu và truy xuất thông điệp theo khóa | Không; chỉ các thông điệp được chọn và thêm vào prompt mới tới mô hình. |

Đặc biệt, câu lệnh:

```java
.advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID,
        conversationId
))
```

có nghĩa **“cung cấp giá trị này cho Advisor của lời gọi hiện tại”**. Nó **không** tương đương với:

```java
.user("conversationId=" + conversationId + "; " + question)
```

Ở ví dụ thứ hai, `conversationId` chỉ là một chuỗi trong lời nói người dùng. Memory Advisor không nên dựa vào chuỗi đó để xác định kho hội thoại, và việc đưa ID vào nội dung gửi mô hình còn tăng nguy cơ lộ metadata nội bộ.

## 3. Hằng ChatMemory.CONVERSATION_ID là gì?

Trong API Spring AI, `ChatMemory.CONVERSATION_ID` là khóa dùng để truyền định danh cuộc hội thoại cho các thành phần xử lý bộ nhớ. Cách dùng phổ biến là gắn hằng này với giá trị string cụ thể thông qua `ChatClient`.

```java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "conversation-7f42";

String answer = chatClient.prompt()
        .user("Nhắc lại chủ đề tôi vừa hỏi.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
```

### Phân biệt tên khóa và giá trị khóa

- `ChatMemory.CONVERSATION_ID`: tên tham số mà Memory Advisor biết để đọc. Dùng hằng tránh lỗi gõ sai và giảm phụ thuộc vào chuỗi được viết rải rác.
- `conversationId`: giá trị cụ thể, do ứng dụng xác định cho từng hội thoại, ví dụ `conversation-7f42`.
- `ChatMemory`: thành phần dùng ID đó để tìm thông điệp, về mặt logic tương đương `chatMemory.get(conversationId)`.
- `ChatMemoryRepository`: cách dữ liệu thực sự được lưu và đọc phía sau `ChatMemory`.

Mô hình hóa bằng sơ đồ:

```text
ChatMemory.CONVERSATION_ID  ->  "conversation-7f42"
        ^                             ^
     tên tham số                    giá trị
        \_____________________________/
                        |
              Advisor parameters
                        |
                 Memory Advisor
                        |
               ChatMemory.get(id)
                        |
            ChatMemoryRepository
```

Không nên đồng nhất `conversationId` với ID của người dùng. Một người dùng có thể mở nhiều hội thoại; nếu dùng mỗi `userId` làm khóa, tất cả những chủ đề khác nhau của người đó có thể bị trộn vào cùng lịch sử.

## 4. Tham số ngữ cảnh của Advisor được truyền ở đâu?

Một lời gọi `ChatClient` có ít nhất hai nhóm thông tin:

1. **Nội dung nghiệp vụ gửi mô hình**: chỉ dẫn hệ thống, câu hỏi hiện tại và dữ liệu tham khảo đã được chọn.
2. **Thông tin điều khiển của ứng dụng**: định danh hội thoại, một số tham số cần cho Advisor, dữ liệu phục vụ đo lường hoặc chính sách truy hồi.

API `.advisors(...)` cho phép cấu hình tham số trên **một lượt gọi**. Trong ví dụ dưới đây, `ChatMemory.CONVERSATION_ID` sẽ được Memory Advisor dùng làm khóa đọc/ghi lịch sử:

```java
String answer = chatClient.prompt()
        .user("Giải thích MessageWindowChatMemory.")
        .advisors(advisor -> advisor.param(
                ChatMemory.CONVERSATION_ID,
                "thread-001"
        ))
        .call()
        .content();
```

Các Advisor khác có thể đọc những tham số riêng mà chúng hỗ trợ. Ví dụ một Advisor do ứng dụng tự phát triển có thể dùng khóa `app.traceId` để liên kết log hoặc khóa `app.knowledgeScope` để quyết định phạm vi tài liệu cần truy hồi:

```java
String answer = chatClient.prompt()
        .user("Tóm tắt tài liệu liên quan đến ChatMemory.")
        .advisors(spec -> spec
                .param(ChatMemory.CONVERSATION_ID, conversationId)
                .param("app.traceId", traceId)
                .param("app.knowledgeScope", knowledgeScope))
        .call()
        .content();
```

**Chú ý:** `app.traceId` và `app.knowledgeScope` ở trên là **tên do ứng dụng tự đặt**, không phải tham số mặc định mà mọi Advisor của Spring AI đều hiểu. Chúng chỉ có tác dụng khi ứng dụng có Advisor hoặc mã xử lý được cấu hình để đọc chúng. Việc đặt một tham số vào context **không tự bật tính năng** hay biến tham số thành dữ liệu đã được lưu trong `ChatMemory`.

### Phạm vi của tham số là theo lời gọi

Một `ChatClient` có thể dùng chung cho nhiều request, nhưng mỗi request phải cung cấp đúng ID:

```java
String reply(String conversationId, String question) {
    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID,
                    conversationId
            ))
            .call()
            .content();
}
```

Không nên lấy ID của request A rồi gắn cứng vào cấu hình client dùng chung cho tất cả người dùng. `ChatClient` được tái sử dụng, còn **ID hội thoại là dữ liệu thay đổi theo từng request**.

## 5. Memory Advisor đọc tham số để làm gì?

Với một Memory Advisor hỗ trợ `ChatMemory`, luồng logic điển hình là:

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant S as Service/API
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel
    U->>S: Gửi question và threadId
    S->>S: Xác thực, kiểm tra quyền truy cập
    S->>C: .user(question) + param(CONVERSATION_ID, id)
    C->>A: Chuyển request và Advisor context
    A->>A: Lấy conversationId từ context
    A->>M: get(conversationId)
    M->>R: Đọc lịch sử hội thoại
    R-->>M: Các message đã lưu
    M-->>A: Lịch sử theo chính sách cửa sổ
    A->>L: Prompt có lịch sử và câu hỏi mới
    L-->>A: Phản hồi mô hình
    A->>M: Cập nhật các message cần lưu
    M->>R: Ghi trạng thái bộ nhớ
    A-->>C: Kết quả
    C-->>S: Nội dung phản hồi
    S-->>U: Câu trả lời
```

Sơ đồ trình bày **quan hệ logic**. Thứ tự chính xác của việc thêm message đầu vào, ghi phản hồi, xử lý lỗi và streaming có thể khác nhau giữa các Advisor hoặc phiên bản Spring AI. Cần kiểm chứng implementation nếu ứng dụng cần bảo đảm giao dịch hoặc lưu được từng trạng thái trung gian.

### Điểm then chốt

- Advisor nhận `conversationId` thông qua **ngữ cảnh của lượt gọi**.
- `ChatMemory` dùng ID đó để đọc/ghi message theo một hội thoại.
- Advisor chọn lịch sử và ghép vào prompt; mô hình chỉ nhìn thấy phần ngữ cảnh được gửi đến nó.
- `ChatMemoryRepository` chịu trách nhiệm lưu trữ theo implementation được cấu hình.
- Cùng ID ở lượt sau giúp nối tiếp hội thoại; khác ID phải đọc lịch sử khác.
- Hằng `ChatMemory.CONVERSATION_ID` **không tự thực hiện xác thực/phân quyền** và **không tự quyết định loại repository**.

## 6. Ví dụ đầy đủ: ChatClient, ChatMemory và MessageChatMemoryAdvisor

Đoạn mã minh họa theo API của dòng **Spring AI 1.x**. Ví dụ giả định các dependency phù hợp đã có, và Spring Boot đã cung cấp `ChatClient.Builder` qua cấu hình model.

### 6.1. Cấu hình repository, bộ nhớ và Advisor

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatMemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("""
                        Bạn là trợ lý hướng dẫn Spring AI.
                        Giải thích bằng tiếng Việt, tránh suy đoán khi thiếu dữ liệu.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

Giải thích:

- `InMemoryChatMemoryRepository` phù hợp thực hành một tiến trình; dữ liệu không tồn tại khi tiến trình kết thúc và không tự chia sẻ giữa nhiều instance.
- `MessageWindowChatMemory` quản lý cửa sổ hội thoại; `maxMessages(12)` giới hạn theo số message, **không phải số lượt trao đổi hay số token**.
- `MessageChatMemoryAdvisor` gắn vào `ChatClient` và bổ sung lịch sử dưới dạng các thông điệp theo vai trò.
- `defaultSystem(...)` thiết lập chỉ dẫn hệ thống; không nên tự đồng nhất chỉ dẫn mặc định này với một message đã được ghi trong repository.
- Đây là cấu hình bộ nhớ, nhưng **ID cụ thể** vẫn phải được cung cấp ở từng lời gọi.

### 6.2. Service truyền conversationId đúng vị trí

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistantService {

    private final ChatClient chatClient;

    public LearningAssistantService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    // Chỉ gọi sau khi tầng nghiệp vụ kiểm tra quyền truy cập conversationId.
    public String reply(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("question is required");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
```

Đoạn kiểm tra `null` hoặc chuỗi rỗng chỉ giúp phát hiện đầu vào thiếu. **Nó chưa xác minh quyền sở hữu hội thoại.** Trong ứng dụng thực, tầng API/service phải kiểm tra danh tính và quyền truy cập vào ID trước khi gọi method này.

### 6.3. Gọi thử với hai hội thoại

```java
service.reply("thread-A", "Tôi muốn lưu lịch sử chatbot tư vấn học tập.");
service.reply("thread-A", "Vậy tôi nên chọn ChatMemoryRepository nào?");

service.reply("thread-B", "Vậy tôi nên chọn ChatMemoryRepository nào?");
```

Ở lượt thứ hai của `thread-A`, Advisor có thể lấy lịch sử `thread-A` và giúp mô hình hiểu bối cảnh “chatbot tư vấn học tập”. Lượt của `thread-B` có ID khác, vì thế phải sử dụng lịch sử riêng của B. Nếu B chưa có thông tin trước đó, mô hình có thể hỏi thêm thay vì tự viện dẫn yêu cầu của A.

## 7. Theo dõi một conversationId qua nhiều lượt

Giả sử một repository ban đầu chưa có dữ liệu và cửa sổ đủ lớn. Bảng sau mô tả kết quả kỳ vọng trong luồng gọi thành công thông thường:

| Lượt | Giá trị `CONVERSATION_ID` | Lịch sử Advisor đọc | Nội dung mới | Bộ nhớ sau lượt |
| --- | --- | --- | --- | --- |
| A1 | `thread-A` | Rỗng | User A1, Assistant A1 | A1 |
| A2 | `thread-A` | A1 | User A2, Assistant A2 | A1 + A2, nếu còn trong cửa sổ |
| B1 | `thread-B` | Rỗng | User B1, Assistant B1 | B1, chỉ thuộc B |
| A3 | `thread-A` | A1 + A2 (nếu còn) | User A3, Assistant A3 | A1 + A2 + A3 theo chính sách cửa sổ |

Hãy chú ý rằng “A1” trong bảng là **cặp message của một lượt**, không phải một message duy nhất.

### Dùng ChatMemory để kiểm tra khi phát triển

`ChatMemory` cung cấp API ở mức thao tác theo ID. Ví dụ:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import java.util.List;

class MemoryInspector {
    private final ChatMemory memory;

    MemoryInspector(ChatMemory memory) {
        this.memory = memory;
    }

    int countMessages(String conversationId) {
        List<Message> messages = memory.get(conversationId);
        return messages.size();
    }

    void clearConversation(String conversationId) {
        memory.clear(conversationId);
    }
}
```

Trong môi trường thực hành, `memory.get(conversationId)` hữu ích để xác định các message có được lưu không. Tuy nhiên:

- Không mở API đọc toàn bộ history cho client nếu chưa có kiểm tra quyền.
- Không log nguyên văn nội dung nhạy cảm chỉ để debug; có thể log số message, thời điểm và mã tương quan đã được xử lý an toàn.
- `clear(id)` là thao tác thay đổi dữ liệu; chỉ dùng khi người dùng có quyền xóa hoặc quy trình lưu giữ cho phép. Nếu hệ thống còn lưu summary hoặc vector memory riêng, phải xử lý xóa dữ liệu tương ứng theo chính sách.
- Không gọi `memory.add(...)` thủ công cho cùng lượt khi Advisor đã quản lý việc ghi, trừ khi đã có thiết kế cụ thể nhằm tránh ghi trùng.

## 8. Chọn conversationId đúng phạm vi người dùng và tenant

Trong ứng dụng thật, một ID có thể được gửi qua URL hoặc request body:

```http
POST /api/conversations/cc31f218/messages
Content-Type: application/json
Authorization: Bearer <access-token>

{"question":"Nhắc lại câu trả lời trước giúp tôi."}
```

**Mã hội thoại không tự xác nhận quyền truy cập.** Backend phải kiểm tra token/phiên và đối chiếu quyền sở hữu hội thoại trước khi sử dụng ID để đọc lịch sử.

Một cách tổ chức:

1. Backend xác thực người gọi và xác định `userId` / `tenantId` đáng tin.
2. Backend kiểm tra `threadId` có tồn tại và người gọi được phép đọc/ghi.
3. Backend ánh xạ sang một khóa bộ nhớ nội bộ duy nhất; với ứng dụng nhiều tenant, có thể đặt namespace/khóa phức hợp bảo đảm không trùng.
4. Backend truyền khóa nội bộ qua `ChatMemory.CONVERSATION_ID`.
5. Advisor đọc/ghi dữ liệu thuộc đúng phạm vi đã được duyệt.

Ví dụ một lớp nghiệp vụ có bước phân quyền tách biệt:

```java
// Pseudocode nghiệp vụ: conversationAccess và memoryKeyFactory là
// các thành phần do ứng dụng hiện thực, không phải API Spring AI.
String reply(AuthenticatedUser currentUser,
             String threadId,
             String question) {

    conversationAccess.assertCanUse(currentUser, threadId);
    String memoryId = memoryKeyFactory.forThread(
            currentUser.tenantId(),
            threadId
    );

    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID,
                    memoryId
            ))
            .call()
            .content();
}
```

Đoạn này minh họa **vị trí của kiểm tra quyền**; không thể chạy độc lập nếu chưa triển khai các thành phần của ứng dụng. Không tự động xem khóa nội bộ “đã có namespace” là đủ bảo mật: tất cả các đường đọc/ghi/xóa, bao gồm truy hồi từ Vector Store, vẫn phải tuân theo chính sách kiểm soát truy cập.

### User ID, session ID và conversation ID khác nhau thế nào?

| Loại ID | Thường định danh | Có nên dùng trực tiếp làm `conversationId`? |
| --- | --- | --- |
| `userId` | Người dùng | Không nên khi một người có nhiều cuộc trò chuyện cần tách. |
| `tenantId` | Tổ chức/khách hàng doanh nghiệp | Không đủ; mọi thành viên của tenant có thể bị trộn lịch sử. |
| `sessionId` đăng nhập | Phiên xác thực | Chỉ phù hợp nếu nghiệp vụ thực sự muốn bộ nhớ theo phiên và đã kiểm soát quy tắc đổi phiên. |
| `threadId` / `conversationId` | Một chuỗi hội thoại | Phù hợp nếu duy nhất, được xác thực quyền sở hữu và ánh xạ ổn định. |
| `requestId` | Một request cụ thể | Không phù hợp để nối tiếp hội thoại nếu mỗi lượt tạo ID mới. Dùng cho tracing/idempotency. |

ID càng dễ đoán không đồng nghĩa dữ liệu càng dễ bị lộ nếu phân quyền đúng; tuy vậy nên dùng ID khó đoán và **đặc biệt** bảo đảm authorization ở server. Không đưa email, số điện thoại hoặc thông tin nhạy cảm thô vào ID nếu có thể tránh.

## 9. Tham số Advisor không phải là bộ nhớ ngữ nghĩa hay biến toàn cục

Dễ nhầm lẫn ba lớp metadata:

- **Per-call Advisor parameters:** dữ liệu đi cùng một lần gọi `ChatClient`; ví dụ `ChatMemory.CONVERSATION_ID`.
- **Persistent ChatMemory data:** các message theo hội thoại, được repository lưu theo chính sách.
- **Semantic memory trong Vector Store:** các mẩu thông tin được embedding và truy hồi theo ngữ nghĩa, thường có metadata nguồn, thời gian, tenant, quyền truy cập.

Khi muốn dùng cùng khóa hội thoại cho truy hồi ngữ nghĩa, ứng dụng có thể cung cấp ID/phạm vi đến một Advisor hoặc pipeline retrieval tùy biến. Tuy nhiên, việc truyền `ChatMemory.CONVERSATION_ID` vào `ChatClient` **không tự khiến Vector Store lưu, đọc hoặc lọc dữ liệu theo ID đó**. Đó là hành vi cần được thiết kế và cấu hình riêng.

Ví dụ logic kết hợp:

```mermaid
flowchart LR
    U[Request đã xác thực] --> V[Kiểm tra quyền và ánh xạ conversationId]
    V --> C[ChatClient: Advisor context]
    C --> M[Memory Advisor: ChatMemory theo conversationId]
    C --> R[Retrieval Advisor riêng: Vector Store có lọc phạm vi]
    M --> P[Ghép ngữ cảnh phù hợp]
    R --> P
    P --> L[ChatModel]
    L --> O[Assistant response]
    O --> S[Memory Advisor ghi message theo conversationId]
```

Các bản tóm tắt và kết quả vector search là **dữ liệu tham khảo**. Chúng không tự trở thành chỉ dẫn hệ thống hoặc sự thật chắc chắn. Nếu nhiều nguồn mâu thuẫn, cần ưu tiên dữ kiện cập nhật, có nguồn và được phép sử dụng.

## 10. Ảnh hưởng của message window đến dữ liệu theo ID

`MessageWindowChatMemory` giới hạn số thông điệp được giữ cho mỗi hội thoại theo cấu hình. Với `maxMessages(12)`, mỗi lượt thường có một `UserMessage` và một `AssistantMessage`, nhưng có thể có cả thông điệp khác; vì vậy **12 messages không đồng nghĩa đúng 6 lượt hay một giới hạn token cố định**.

```text
conversationId = "thread-A"

Từng có: [U1, A1, U2, A2, U3, A3, U4, A4, U5, A5, ...]
Bộ nhớ đang giữ: tập message còn lại theo chính sách cửa sổ
Prompt gửi model: chỉ các message mà Advisor đã chọn/ghép
```

Khi người dùng hỏi lại quyết định từ rất lâu trước đó, mô hình có thể không nhìn thấy thông tin vì message đã bị loại khỏi cửa sổ. Đây là **giới hạn chính sách bộ nhớ**, không nhất thiết là truyền sai `CONVERSATION_ID`.

Để điều chỉnh:

- Đo lượng token thực tế của câu hỏi, system instructions, lịch sử và tài liệu truy hồi.
- Chọn cửa sổ message hợp lý; chừa ngân sách đầu ra và overhead cho tool/multimodal nếu có.
- Cân nhắc tóm tắt hoặc truy hồi dài hạn bằng Vector Store với quy tắc lưu/xóa và lọc quyền.
- Kiểm tra hành vi của repository: dữ liệu bị cắt khỏi bộ nhớ hiện tại có thể không còn trong kho của chiến lược cửa sổ; đừng mặc định có bản lịch sử vô hạn để phục hồi.
- Không coi thay đổi `conversationId` là cách “đổi cửa sổ”; đổi ID thường có nghĩa chuyển sang **một cuộc hội thoại khác**.

## 11. Lỗi thường gặp khi truyền tham số Advisor

### 11.1. Truyền sai tên khóa

```java
// Sai nếu Memory Advisor không nhận khóa tên "conversationId" do bạn tự đặt:
.advisors(a -> a.param("conversationId", conversationId))
```

Nếu Advisor mong đợi khóa `ChatMemory.CONVERSATION_ID`, một chuỗi tùy ý có thể không được nhận diện. Kết quả tùy implementation: lỗi, dùng fallback hoặc không nạp đúng lịch sử.

**Nên viết:**

```java
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
```

Đối với các khóa tham số riêng của ứng dụng, hãy định nghĩa hằng và thống nhất giữa nơi cung cấp với Advisor tiêu thụ; không giả định Spring AI tự hiểu khóa mới.

### 11.2. Dùng chung một ID cho mọi request

```java
// Không dùng trong hệ thống nhiều hội thoại:
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, "default"))
```

Nếu nhiều người hoặc nhiều topic cùng dùng một khóa, lịch sử sẽ cùng một vùng bộ nhớ. Trường hợp này có thể lộ dữ liệu hoặc làm câu trả lời sai bối cảnh.

Cách đúng là truyền ID của **hội thoại đã được xác thực quyền**, không chọn ID dựa trên giá trị cố định dùng chung toàn ứng dụng.

### 11.3. Không truyền ID ở lượt tiếp theo

Nếu lượt đầu dùng `thread-A` nhưng lượt hai vô tình dùng `thread-B` hoặc không cung cấp ID, lịch sử có thể không nối tiếp. Khi không thấy câu trước, hãy kiểm tra ID của từng request trước khi kết luận model “quên”.

Một số cấu hình Advisor có thể dùng ID mặc định/fallback nếu không cung cấp tham số. Không nên xây chức năng phân tách hội thoại dựa trên giả định fallback này: **luôn truyền ID tường minh** và kiểm tra hành vi thực tế trong phiên bản đang chạy.

### 11.4. Đưa ID vào UserMessage thay vì Advisor context

```java
// Đưa ID vào prompt không phải cách thiết lập bộ nhớ:
.user("thread-A: " + question)
```

Model có thể đọc chữ `thread-A` nhưng API bộ nhớ không có nghĩa vụ tách lịch sử từ chuỗi đó. Cách truyền đúng là `.advisors(spec -> spec.param(...))`.

### 11.5. Quên gắn Memory Advisor

Có thể bạn đã truyền tham số đúng nhưng `ChatClient` chưa được gắn `MessageChatMemoryAdvisor` hoặc Advisor tương đương. Khi đó tham số không tự kích hoạt đọc/ghi bộ nhớ.

```java
// Chỉ truyền param không biến ChatClient thành một hệ thống có memory:
chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call();
```

Hãy xác minh cấu hình `.defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())` hoặc cách đăng ký Advisor phù hợp.

### 11.6. Tự lưu trùng khi Advisor đã ghi bộ nhớ

Nếu bạn gọi `chatMemory.add(conversationId, ...)` trước/sau `chatClient.prompt()` trong khi Memory Advisor cũng lưu cùng message, lịch sử có thể chứa các lượt lặp. Định rõ **một đơn vị chịu trách nhiệm ghi** và chỉ thao tác bổ sung khi có thiết kế dữ liệu rõ ràng.

### 11.7. Nhầm request ID với conversation ID

`requestId` dùng cho quan sát và chống trùng khi retry; nếu mỗi request tạo một giá trị mới làm `conversationId`, hệ thống sẽ luôn đọc lịch sử rỗng. Ngược lại, dùng một conversation ID cố định như request ID không hỗ trợ phân biệt các lần gọi để xử lý idempotency.

### 11.8. Gửi ID hợp lệ về cú pháp nhưng không có quyền

Mọi chuỗi có thể là ID hợp lệ về định dạng, nhưng vẫn có thể thuộc hội thoại của người khác. Chống IDOR bằng phân quyền tại server; kiểm tra tenant và chủ sở hữu trước khi gọi Advisor. Không xem tính ngẫu nhiên của UUID hoặc việc đặt ID trong metadata là một biện pháp phân quyền đầy đủ.

## 12. Xử lý đồng thời, lỗi và retry

Nhiều vấn đề về tính nhất quán không xuất phát từ tên khóa `CONVERSATION_ID` mà từ thứ tự vận hành.

### 12.1. Hai request cùng conversationId

Giả sử A1 và A2 đến gần như cùng lúc:

```text
A1: get(thread-1) -> lịch sử H
A2: get(thread-1) -> lịch sử H
A1: model -> response-1
A2: model -> response-2
A2: lưu trước
A1: lưu sau
```

A2 có thể đã trả lời mà chưa nhìn thấy câu hỏi A1. Tùy cách lưu repository, thứ tự sau cùng cũng có thể khác mong đợi. Chỉ dùng cùng `conversationId` **không tự tạo transaction xuyên suốt đọc–gọi model–ghi**.

Với nghiệp vụ cần thứ tự chặt, cân nhắc:

- Hàng đợi hoặc lock theo hội thoại để tuần tự hóa các lượt.
- Version/checkpoint để phát hiện request dựa trên lịch sử cũ.
- Cơ chế retry hoặc giải quyết xung đột theo đặc thù nghiệp vụ.
- Ghi nhận ID lượt và trạng thái trả lời riêng với dữ liệu transcript khi cần audit.

### 12.2. Lỗi model hoặc ghi bộ nhớ

Trong một request, có thể gặp lỗi đọc repository, timeout từ provider, lỗi lưu response hoặc bị ngắt luồng stream. Việc user input đã được ghi hay chưa, AssistantMessage có được lưu không và khi nào ghi phụ thuộc Advisor/phiên bản và cách xử lý lỗi.

Không giả định một lượt gọi không thành công luôn **hoàn toàn không có thay đổi** trong kho nhớ. Khi cần bảo đảm mạnh, hãy kiểm thử và thiết kế trạng thái lượt, ví dụ `RECEIVED`, `GENERATING`, `COMPLETED`, `FAILED` ở tầng nghiệp vụ; đây là mô hình minh họa, không phải trạng thái mặc định của Spring AI.

### 12.3. Retry gây trùng

Nếu client retry sau timeout, cùng câu hỏi có thể được ghi nhiều lần vào một conversation. `ChatMemory.CONVERSATION_ID` chỉ giúp chọn đúng hội thoại; để phân biệt hai attempt của cùng một request, nên dùng `requestId` hoặc idempotency key được kiểm tra bởi tầng nghiệp vụ.

### 12.4. Streaming

Khi `ChatClient` trả stream, một số token có thể đến client trước khi quá trình hoàn tất. Việc Memory Advisor ghi hoàn chỉnh response, ghi một phần hay không ghi sau khi stream bị hủy cần được xác định bằng hành vi implementation cụ thể. Hãy thiết kế quan sát và kiểm thử riêng cho các trường hợp stream thành công, stream bị client hủy và lỗi provider.

## 13. Chi phí, bảo mật và bảo vệ dữ liệu

`conversationId` quyết định phạm vi dữ liệu được truy vấn, vì thế nó liên quan trực tiếp đến quyền riêng tư và chi phí:

| Mối quan tâm | Nguy cơ | Kiểm soát đề xuất |
| --- | --- | --- |
| Sai hội thoại | Lịch sử của người khác được đưa vào prompt | Xác thực/ủy quyền trước khi gọi, phân vùng tenant và kiểm tra ownership. |
| ID mặc định dùng chung | Trộn ngữ cảnh nhiều request | Luôn cung cấp ID cụ thể theo hội thoại. |
| Lưu dữ liệu nhạy cảm | Token, thông tin cá nhân hoặc nội dung nội bộ tồn tại quá lâu | Lọc dữ liệu, kiểm soát lưu giữ, quyền đọc/xóa, mã hóa khi thích hợp. |
| Lịch sử dài | Tốn token, tăng độ trễ và chi phí | Cửa sổ thông điệp, token budgeting, tóm tắt/truy hồi chọn lọc. |
| Truy hồi Vector Store quá rộng | Dữ liệu ngoài tenant/hội thoại có thể bị tìm thấy | Áp dụng metadata filter hoặc cơ chế phân quyền tương đương tại truy hồi. |
| Log toàn bộ Advisor context | Lộ ID hoặc dữ liệu điều khiển của hệ thống | Log metadata tối thiểu, mask/hash ID khi phù hợp, không ghi secret. |
| Cùng ID có nhiều request đồng thời | Lịch sử sai thứ tự | Điều phối thứ tự, phát hiện xung đột và xử lý retry. |

Cần chú ý rằng `conversationId` không phải secret hay mật khẩu. Nó là khóa dữ liệu nội bộ. Dù không nên công khai các khóa nội bộ một cách không cần thiết, **bảo vệ dữ liệu phải dựa trên xác thực và phân quyền**, không dựa trên việc giữ kín tên hằng hay giá trị ID.

Khi phải xóa dữ liệu, việc xóa `ChatMemory` theo ID chưa chắc đồng nghĩa với xóa các bản tóm tắt, bản sao lưu hoặc embedding trong Vector Store. Chính sách xóa cần bao trùm toàn bộ nơi dữ liệu được sao chép/lập chỉ mục theo yêu cầu của hệ thống.

## 14. Quy trình kiểm tra “trợ lý không nhớ hội thoại”

Khi người dùng báo “trợ lý quên lời tôi vừa nói”, dùng chuỗi câu hỏi chẩn đoán theo đúng trình tự luồng dữ liệu:

| Câu hỏi kiểm tra | Kết quả cần quan sát | Gợi ý khi sai |
| --- | --- | --- |
| Request đã xác định đúng `conversationId` chưa? | ID tường minh và nhất quán giữa các lượt | ID bị tạo mới mỗi lần, dùng nhầm request ID, fallback hoặc khác namespace. |
| Đã xác thực quyền của ID chưa? | Người dùng/tenant chỉ truy cập hội thoại được phép | Lỗi phân quyền, trộn dữ liệu hoặc lộ ID. |
| `ChatClient` có Memory Advisor không? | Advisor được gắn ở client đang dùng | Request chạy qua client không có bộ nhớ. |
| Khóa param có đúng `ChatMemory.CONVERSATION_ID`? | Memory Advisor nhận được giá trị mong muốn | Dùng khóa tự viết hoặc không truyền param. |
| `ChatMemory.get(id)` trả lại gì? | Các message mong đợi còn trong bộ nhớ | Lỗi repository, khác ID, restart hoặc cửa sổ đã cắt. |
| Ngữ cảnh cuối cùng gửi model chứa gì? | Chỉ lịch sử đúng hội thoại và câu hỏi hiện tại | Advisor khác sửa prompt, ghép trùng hoặc chọn sai message. |
| Có lưu assistant response thành công không? | Lượt sau có cặp message phù hợp | Lỗi ghi, timeout, stream hủy, retry. |
| Token budget có đủ không? | Prompt không bị cắt sai hoặc vượt context | Message quá dài, cần giảm/tóm tắt ngữ cảnh. |

Để debug an toàn, có thể lưu correlation ID của request, số lượng message đọc/ghi, loại Advisor, mã lỗi và latency. Không nên bật log toàn bộ prompt/response chứa dữ liệu cá nhân trong môi trường production chỉ để tìm lỗi.

## 15. Bài thực hành: kiểm soát context của ba cuộc hội thoại

Hãy dùng cấu hình ở mục 6 rồi thực hiện các bước sau với repository phục vụ mục đích học tập.

### Bước 1. Lượt đầu của hội thoại A

```java
service.reply("demo-A", "Tôi đang nghiên cứu ChatMemoryRepository lưu bằng JDBC.");
```

Kỳ vọng: chưa có lịch sử A trước khi gọi; sau lượt thành công, bộ nhớ có những message thích hợp cho A.

### Bước 2. Lượt tiếp nối với cùng ID

```java
service.reply("demo-A", "Vậy cách này có hoạt động sau khi restart không?");
```

Kỳ vọng: câu trả lời dựa trên ngữ cảnh “repository JDBC” nếu lịch sử còn được lưu và ghép vào prompt. Nội dung thực tế phụ thuộc mô hình, nhưng ID phải dẫn đến đúng bộ nhớ.

### Bước 3. Cùng câu hỏi nhưng khác ID

```java
service.reply("demo-B", "Vậy cách này có hoạt động sau khi restart không?");
```

Kỳ vọng: không lấy lịch sử của A. Model có thể yêu cầu nói rõ “cách này” là cách nào nếu B chưa có bối cảnh.

### Bước 4. Thử ngắt và khởi động lại

Với `InMemoryChatMemoryRepository`, khởi động lại tiến trình rồi gọi `demo-A`. Lịch sử cũ không được giữ qua restart. Để có khả năng tồn tại bền vững, cần một `ChatMemoryRepository` phù hợp với môi trường triển khai; chỉ thay định danh không giải quyết vấn đề này.

### Bước 5. Kiểm tra cửa sổ

Gửi thêm đủ lượt với `demo-A` để vượt `maxMessages(12)`. Dùng `memory.get("demo-A")` trong mã kiểm tra nội bộ để quan sát các message còn lại. Xác minh việc cắt lịch sử là hành vi chính sách, không phải lỗi đổi ID.

### Bước 6. Kiểm thử phân quyền và concurrent calls

- Mô phỏng người dùng không sở hữu `demo-A` nhưng cố gửi ID đó: backend phải từ chối trước khi Advisor chạy.
- Gửi hai câu hỏi đồng thời vào `demo-A`: quan sát thứ tự phản hồi và lịch sử thực tế; xác định có cần tuần tự hóa.
- Retry một câu hỏi bằng request ID giống nhau: xác định hệ thống có cơ chế tránh ghi trùng nếu nghiệp vụ yêu cầu.
- Nếu có Vector Store, thử một truy vấn ngữ nghĩa với metadata lọc khác tenant để kiểm chứng cách ly dữ liệu.

### Câu hỏi tự đánh giá

1. Vì sao viết `ChatMemory.CONVERSATION_ID` an toàn về mặt nhất quán API hơn tự viết chuỗi khóa ở nhiều nơi?
2. `.advisors(a -> a.param(...))` khác `.user("conversationId=...")` ở điểm nào?
3. Một `ChatClient` dùng chung cho 1.000 người dùng có cần 1.000 `ChatClient` instance riêng không? Điều gì bắt buộc phải khác ở mỗi lời gọi?
4. Khi `ChatMemory.get(id)` trả rỗng, có những nguyên nhân nào ngoài việc truyền sai ID?
5. Chỉ truyền `ChatMemory.CONVERSATION_ID` có tự bật ghi nhớ ngữ nghĩa trên Vector Store không?
6. Vì sao `conversationId` không thể thay thế xác thực và phân quyền?
7. Vì sao hai request đồng thời dùng cùng ID vẫn có thể tạo lịch sử không đúng thứ tự?
8. Hệ thống phải kiểm tra những nơi lưu dữ liệu nào khi người dùng yêu cầu xóa bộ nhớ hoàn toàn?

## 16. Những nguyên tắc nên nhớ

Trong Spring AI, **`ChatMemory.CONVERSATION_ID` là tên khóa để truyền định danh hội thoại cho Memory Advisor trong ngữ cảnh của từng lời gọi `ChatClient`**. Giá trị của khóa quyết định tập message mà `ChatMemory` sẽ đọc/ghi, còn `ChatMemoryRepository` quyết định cách lưu trữ vật lý.

Hãy luôn truyền ID hội thoại tường minh, gắn đúng Memory Advisor, xác minh quyền truy cập trước khi gọi, phân biệt tham số Advisor với nội dung prompt và quan sát trạng thái lịch sử trước/sau lượt. Khi ứng dụng mở rộng, cần quản lý cửa sổ và ngân sách token, tránh retry trùng, điều phối request cùng hội thoại và giữ nhất quán chính sách quyền riêng tư giữa ChatMemory, các bản tóm tắt và Vector Store.
