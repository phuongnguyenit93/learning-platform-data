# Thông điệp bị lặp do ghi thủ công và ghi tự động cùng lúc

## 1. Mục tiêu bài học và dấu hiệu sự cố

Trong một chatbot Spring Boot, nhóm phát triển muốn **lưu lại hội thoại** để người dùng tiếp tục hỏi ở lượt sau. Service chủ động gọi `chatMemory.add(conversationId, ...)` vì nghĩ phải tự ghi lịch sử; đồng thời, `ChatClient` đã được cấu hình `MessageChatMemoryAdvisor` để **tự đọc và tự ghi** lịch sử. Kết quả: một câu hỏi có thể xuất hiện hai lần và một câu trả lời có thể xuất hiện hai lần khi truy xuất memory.

Ví dụ, người dùng chỉ gửi một lần:

```text
USER: Tôi muốn học ChatMemory với ví dụ Java.
ASSISTANT: Chúng ta sẽ bắt đầu từ MessageWindowChatMemory.
```

Nhưng snapshot đọc lại có thể là:

```text
USER: Tôi muốn học ChatMemory với ví dụ Java.           # ghi tay
USER: Tôi muốn học ChatMemory với ví dụ Java.           # advisor ghi
ASSISTANT: Chúng ta sẽ bắt đầu từ MessageWindowChatMemory.  # advisor ghi
ASSISTANT: Chúng ta sẽ bắt đầu từ MessageWindowChatMemory.  # ghi tay
```

Trong module **SPRING_AI_MEMORY_ADVISORS**, chương **Chẩn đoán lỗi**, bài này tập trung vào lỗi **“Thông điệp bị lặp do ghi thủ công và ghi tự động cùng lúc”**. Đây không nhất thiết là lỗi từ LLM, database hoặc `MessageWindowChatMemory`: rất thường gặp khi **hai thành phần cùng nghĩ mình là chủ sở hữu thao tác lưu một lượt**.

Sau bài học, bạn sẽ có thể:

1. Phân biệt **trùng trong kho memory**, **trùng trong prompt** và **trùng do request thực thi nhiều lần**.
2. Hiểu trách nhiệm của `MessageChatMemoryAdvisor`, `ChatMemory.add`, `ChatMemoryRepository.saveAll` và `MessageWindowChatMemory`.
3. Tái hiện sự cố bằng JUnit và `ChatModel` giả, không cần suy đoán từ lời đáp ngẫu nhiên của LLM.
4. Sửa bằng nguyên tắc **một chủ sở hữu ghi cho mỗi lượt**: hoặc dùng advisor, hoặc tự điều phối toàn bộ history.
5. Nhận diện các nguồn lặp khác: hai memory advisors, tự nạp history qua `.messages(...)`, tool loop, streaming retry và HTTP retry.
6. Kiểm tra cửa sổ, nhiều người dùng, quyền truy cập, chi phí token và cạnh tranh cùng `conversationId`.
7. Có quy trình xử lý dữ liệu đã bị lặp mà không vô tình xóa các message thật.
8. Chuyển tư duy sang **Session Memory 2.1.0+** mà không lặp lại sai lầm manual append + advisor append.

**Phạm vi phiên bản:** Ví dụ chính dùng `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` từ Spring AI **1.1.x/2.0.x**. Kể từ Spring AI **2.1.0**, các API Chat Memory cũ này bị đánh dấu *deprecated*, dự kiến bỏ trong **3.0.0**; hướng khuyến nghị cho dự án mới là **Session Memory**. `VectorStoreChatMemoryAdvisor` là một advisor khác, không bị deprecated; nó có thể làm context chứa text giống nhau nhưng không đồng nghĩa với việc một `ChatMemoryRepository` bị ghi lặp.

## 2. Xác định vị trí lặp trước khi sửa

Đừng chỉ nhìn UI hiển thị hai câu giống nhau rồi lập tức xóa database. Cùng một biểu hiện có nhiều nguyên nhân:

| Hiện tượng | Kiểm tra gì? | Nguyên nhân thường gặp |
| --- | --- | --- |
| Repository có `USER, USER, ASSISTANT, ASSISTANT` | `chatMemory.get(id)` và `repository.findByConversationId(id)` | Ghi tay user trước call và assistant sau call, đồng thời advisor cũng ghi |
| Repository có `USER, USER, ASSISTANT` | Readback kho sau một lượt | Service `add(user)` trước, advisor `add(user, finalAssistant)` |
| Repository có `USER, ASSISTANT, ASSISTANT` | Readback kho sau call | Advisor đã ghi, service lại `add(assistant)` |
| Repository chỉ có `USER, ASSISTANT` nhưng prompt chứa history hai lần | Capture `Prompt` gửi đến `ChatModel` | `.messages(memory.get(id))` **và** memory advisor cùng nạp |
| Hai lượt `USER, ASSISTANT` hoàn chỉnh lặp nhau | Request ID, model call count, HTTP/queue logs | Người dùng double-click, HTTP retry, hai subscription hoặc cùng request bị xử lý hai lần |
| Có hai đoạn gần nghĩa trong prompt, repository vẫn đúng | Phân biệt typed history và text truy hồi | Memory advisor + vector memory/RAG cùng đưa một sự kiện vào context |
| Tool messages hoặc các round trông lặp | Advisor chain order và tool history | ToolCallingAdvisor và memory trong loop cùng dựng history khi cấu hình sai |
| Memory thiếu message cũ nhưng không hẳn trùng | `maxMessages`, repository snapshot và concurrency | Window eviction hoặc lost update, cần điều tra riêng |

**Quan sát theo thứ tự:** (1) request có chạy một lần không, (2) repository cuối chứa gì, (3) prompt mỗi model round có gì, (4) client/UI hiển thị gì. Mỗi tầng có thể tạo ra một biểu hiện lặp độc lập.

### Ba lớp dữ liệu cần đặt cạnh nhau

```mermaid
flowchart TD
    H["HTTP request / requestId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> R[("ChatMemoryRepository: snapshot")]
    A --> P["Prompt gửi ChatModel"]
    P --> M["ChatModel response"]
    M --> A
    C --> UI["UI hiển thị phản hồi"]
    R --> D["Readback để kiểm chứng"]
    P --> O["Probe prompt roles/content trong test"]
    H --> Q["Trace retry / số lần thực thi"]
```

Nếu **chỉ UI lặp** mà repository/prompt không lặp, cần kiểm tra frontend append response hai lần; nếu **prompt lặp** nhưng repository không lặp, sửa đường dựng prompt; nếu **repository đã có hai bản**, phải xác định chính xác thành phần đã ghi.

## 3. Trách nhiệm của từng API Spring AI

| Thành phần | Nó thực sự làm gì? | Hệ quả khi dùng sai |
| --- | --- | --- |
| `ChatMemory.add(id, messages)` | Chủ động thêm message vào memory theo chính sách | Ghi tay trùng những message advisor định tự ghi |
| `ChatMemory.get(id)` | Đọc những message hiện nằm trong memory | Nếu đưa thủ công vào `ChatClient` cùng advisor sẽ nạp history hai lần |
| `MessageWindowChatMemory` | Dùng repository, quản lý message window, giữ system và ranh giới lượt khi cắt | `maxMessages` **không** phải cơ chế deduplicate |
| `ChatMemoryRepository.saveAll(id, messages)` | **Thay** danh sách snapshot theo ID, không phải append-only event log | Gọi trực tiếp sai có thể mất history hoặc làm xuất hiện bản sao của snapshot cũ |
| `MessageChatMemoryAdvisor` | Tự nạp history theo conversation ID vào prompt và tự ghi user/final assistant sau lượt | Không cần cùng lúc tự `add(user)` / `add(assistant)` cho chính lượt đó |
| `ToolCallingAdvisor` (2.0+) | Điều phối các model rounds và tool results của **một turn** | Không được nhầm history nội bộ của vòng tool với data đã persist |
| `VectorStoreChatMemoryAdvisor` | Tìm/lưu ký ức theo similarity trong Vector Store, thêm text vào system context | Có thể khiến prompt trùng ý với typed memory dù kho message không lặp |
| `SessionAdvisors` (2.1+) | Tự quản lý session event log, active view và turn lifecycle | Không manual `appendMessage` lại chính message advisor vừa ghi |

Spring AI docs xác nhận rằng khi gắn `MessageChatMemoryAdvisor` vào `ChatClient`, memory **được advisor tự quản lý** theo conversation ID. Với `ToolCallingAdvisor` mặc định ở order `HIGHEST_PRECEDENCE + 300` và Memory Advisor ở `+200`, advisor memory nằm **ngoài tool loop**, nên thường lưu **một user message và một assistant message cuối** cho mỗi lượt thành công.

**Lưu ý:** Từ khóa `add` trong API không mang nghĩa SQL `INSERT INTO`. `MessageWindowChatMemory.add` có thể đọc snapshot, xử lý window rồi gọi repository `saveAll`. Vì vậy “hai lần thêm” không chắc làm số dòng database tăng đúng gấp đôi ở mọi thời điểm, nhưng **danh sách message logic có thể chứa bản trùng**.

## 4. Dòng thời gian: một lượt bị ghi hai lần

Giả sử `conversationId = "lab-dup-001"`, repository ban đầu rỗng, cửa sổ `maxMessages(40)` đủ lớn nên không cắt.

```mermaid
sequenceDiagram
    participant S as Service (ghi tay)
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant R as ChatMemory / Repository
    participant L as ChatModel
    S->>R: add(id, [UserMessage(U1)])
    Note right of R: Memory = [U1 tay]
    S->>C: prompt.user(U1).call()
    C->>A: Request + conversationId
    A->>R: get(id)
    R-->>A: [U1 tay]
    A->>L: Prompt = U1 tay + U1 hiện tại
    L-->>A: AssistantMessage(A1)
    A->>R: add(id, [U1, A1])
    Note right of R: Memory = [U1 tay, U1 auto, A1 auto]
    A-->>C: A1
    C-->>S: A1
    S->>R: add(id, [AssistantMessage(A1)])
    Note right of R: Memory = [U1, U1, A1, A1]
```

Trong ví dụ này **không có yêu cầu HTTP thứ hai** và ChatModel cũng chỉ cần sinh phản hồi **một lần**. Nguồn lặp nằm ở **quyền ghi không rõ ràng giữa service và advisor**.

Nhận biết theo mẫu:

```text
Chỉ ghi user thủ công trước ChatClient:
  [U(manual), U(advisor), A(advisor)]

Chỉ ghi assistant thủ công sau ChatClient:
  [U(advisor), A(advisor), A(manual)]

Ghi cả user và assistant thủ công:
  [U(manual), U(advisor), A(advisor), A(manual)]

Không ghi thủ công; chỉ bật advisor:
  [U(advisor), A(advisor)]
```

Đây là **mẫu cho một turn thành công, không có tool, không có eviction, không bị lỗi và không có những advisor ghi memory khác**. Khi cửa sổ nhỏ, cùng một lỗi có thể bị **che bớt** bởi thao tác cắt ranh giới lượt; đừng dựa vào việc chỉ có hai message trong cửa sổ để kết luận pipeline đã đúng.

## 5. Tái hiện lỗi bằng Java: anti-pattern thường gặp

### 5.1. Cấu hình Spring Boot có Memory Advisor

```java
package com.example.memorydiagnostics;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(40)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("Bạn là trợ lý học Spring AI.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

`ChatMemoryRepository` là bean đã cấu hình bằng starter phù hợp (ví dụ InMemory cho phòng lab hoặc JDBC cho production). Nếu dự án đã auto-configure `ChatMemory`/repository, cần kiểm tra bean selection để tránh cấu hình hai instance không được mong muốn. Giá trị `maxMessages(40)` chỉ dùng để giữ mẫu lặp rõ ràng khi chẩn đoán, **không phải cấu hình production mặc định**.

### 5.2. Service bị lỗi: cùng lượt ghi tay và tự động

```java
package com.example.memorydiagnostics;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.stereotype.Service;

@Service
public class DuplicatingChatService {

    private final ChatClient client;
    private final ChatMemory memory;

    public DuplicatingChatService(ChatClient client, ChatMemory memory) {
        this.client = client;
        this.memory = memory;
    }

    public String ask(String authorizedConversationId, String input) {
        // SAI: advisor sẽ tự thêm UserMessage của lượt hiện tại.
        memory.add(authorizedConversationId,
                List.of(new UserMessage(input)));

        String answer = client.prompt()
                .user(input)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .call()
                .content();

        // SAI: advisor đã ghi AssistantMessage cuối.
        memory.add(authorizedConversationId,
                List.of(new AssistantMessage(answer)));

        return answer;
    }
}
```

**Sai ở cả hai `memory.add(...)`**, không phải ở `ChatClient.prompt().user(input)`. Khi dùng `MessageChatMemoryAdvisor`, việc gọi `.user(input)` vẫn là cách đưa câu hỏi hiện tại vào model. Điều không cần thiết là **thêm chính câu hỏi và chính câu trả lời đó lần nữa vào cùng bộ nhớ**.

`authorizedConversationId` phải là ID nội bộ đã được server kiểm tra quyền sở hữu, không phải một chuỗi do người dùng tự chọn làm bằng chứng quyền. Trùng lặp và rò rỉ cross-tenant là **hai loại lỗi khác nhau**; sửa lặp không tự khắc phục thiếu phân quyền.

## 6. JUnit xác định: thấy rõ cả dữ liệu lưu và prompt

Thay vì gọi model thật rồi hỏi “Bạn có thấy hai câu giống nhau không?”, có thể dùng một `ChatModel` Mockito trả câu trả lời cố định. Khi đó test có thể đếm số model calls, nội dung `Prompt` và danh sách message trong memory.

### 6.1. Fixture: client có advisor nhưng không cần API key

```java
package com.example.memorydiagnostics;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

final class MemoryTestFixture {

    final ChatMemoryRepository repository;
    final ChatMemory memory;
    final ChatModel model;
    final ChatClient client;

    MemoryTestFixture() {
        repository = new InMemoryChatMemoryRepository();
        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(40)
                .build();

        model = mock(ChatModel.class);
        when(model.call(any(Prompt.class)))
                .thenReturn(ChatResponse.builder()
                        .generations(List.of(new Generation(
                                new AssistantMessage("Câu trả lời cố định"))))
                        .build());

        client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Đây là **fixture test không phải bean production**. Cần JUnit 5 và Mockito trong test dependencies. Mỗi test tạo fixture mới để không trộn lịch sử giữa các case.

### 6.2. Chứng minh anti-pattern tạo hai UserMessage, hai AssistantMessage

```java
package com.example.memorydiagnostics;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

class DuplicateMemoryDiagnosisTest {

    @Test
    void manualAndAdvisorWritesDuplicateOneTurn() {
        var fixture = new MemoryTestFixture();
        String id = "dup-case-1";
        String question = "Tôi muốn học ChatMemory.";

        fixture.memory.add(id,
                List.of(new UserMessage(question)));

        String answer = fixture.client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();

        fixture.memory.add(id,
                List.of(new AssistantMessage(answer)));

        List<Message> saved = fixture.memory.get(id);
        assertEquals(List.of(
                MessageType.USER,
                MessageType.USER,
                MessageType.ASSISTANT,
                MessageType.ASSISTANT),
                saved.stream().map(Message::getMessageType).toList());

        assertEquals(question, saved.get(0).getText());
        assertEquals(question, saved.get(1).getText());
        assertEquals(answer, saved.get(2).getText());
        assertEquals(answer, saved.get(3).getText());

        // Chỉ một lần model call, vì lỗi nằm ở hai đường ghi memory.
        verify(fixture.model, times(1)).call(any(Prompt.class));
    }
}
```

Đây là **negative test chứng minh lỗi**, không phải hành vi mong muốn. Nó dùng `maxMessages(40)` để không bị cơ chế eviction che mất triệu chứng. Sau khi sửa, có thể bỏ negative test khỏi regression gate hoặc giữ như bài kiểm tra cho anti-pattern được cố ý mô phỏng; test của hệ thống thực phải yêu cầu **không trùng**.

### 6.3. Positive test: một writer, hai message cho một lượt

```java
@Test
void advisorAsSoleWriterStoresExactlyOneTurn() {
    var fixture = new MemoryTestFixture();
    String id = "single-writer-case";

    fixture.client.prompt()
            .user("Xin chào")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, id))
            .call()
            .content();

    List<Message> saved = fixture.memory.get(id);
    assertEquals(List.of(MessageType.USER, MessageType.ASSISTANT),
            saved.stream().map(Message::getMessageType).toList());
    assertEquals("Xin chào", saved.get(0).getText());
    assertEquals("Câu trả lời cố định", saved.get(1).getText());
    verify(fixture.model, times(1)).call(any(Prompt.class));
}
```

Hãy **thêm phương thức này vào lớp `DuplicateMemoryDiagnosisTest`** cùng imports ở mục 6.2; nó không phải một Java file độc lập. Với production, kiểm tra một lượt có thể bị tool calling nhiều vòng hoặc `returnDirect`; đừng áp số message `=2` cho mọi trường hợp trong mọi phiên bản.

### 6.4. Quan sát prompt mà model nhận

Chứng minh rằng lỗi ghi tay user trước call cũng có thể đưa **user hiện tại hai lần vào prompt đầu tiên**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;
import org.springframework.ai.chat.prompt.Prompt;

ArgumentCaptor<Prompt> captor = ArgumentCaptor.forClass(Prompt.class);
verify(fixture.model, atLeastOnce()).call(captor.capture());

Prompt actual = captor.getAllValues().get(0);
long occurrences = actual.getInstructions().stream()
        .filter(message -> question.equals(message.getText()))
        .count();

assertEquals(2, occurrences);
```

Đây là **đoạn assertion đặt cuối test 6.2**, dùng các biến `fixture` và `question` có sẵn. Lời nhắn được truyền **một lần dưới dạng lịch sử** (do service đã add) và **một lần dưới dạng user message hiện tại** (do `.user(question)`); không cần có lỗi ở nhà cung cấp mô hình.

## 7. Cách sửa ưu tiên: advisor là chủ sở hữu ghi

Với Spring AI Chat Memory API cũ, cách đơn giản và nhất quán nhất là để `MessageChatMemoryAdvisor` tự quản lý việc **đọc và ghi**.

```java
package com.example.memorydiagnostics;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class AdvisorManagedChatService {

    private final ChatClient client;

    public AdvisorManagedChatService(ChatClient client) {
        this.client = client;
    }

    public String ask(String authorizedConversationId, String question) {
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .call()
                .content();
    }
}
```

Chỉ gọi:

```text
ChatClient.prompt().user(...).advisors(conversationId).call()
```

Không gọi thêm `chatMemory.add(id, new UserMessage(...))` trước request và không gọi `chatMemory.add(id, new AssistantMessage(...))` sau response cho cùng turn.

**Khi nào được đọc `ChatMemory.get(id)`?** Ví dụ trang “Xem lịch sử đã lưu”, màn hình debug đã phân quyền hoặc kiểm tra integration test. Đọc riêng **không** thêm message; nhưng nếu sau đó đưa toàn bộ history đó lại vào một ChatClient **đã có memory advisor**, bạn có thể gây **trùng trong prompt**.

**Khi nào `ChatMemory.add` thủ công vẫn có lý do?** Nạp dữ liệu cũ, backfill từ nguồn tin cậy, xử lý ngoại tuyến, hoặc thêm một message thật sự **khác** turn đang được advisor ghi. Những thao tác đặc biệt đó cần hợp đồng rõ ràng: không chạy song song với turn của cùng ID, không thêm lại chính một message đã được advisor lưu, có provenance và kiểm thử.

### Không cần hai nơi “lưu chắc ăn”

Anti-pattern dễ gặp:

```java
String answer = client.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call().content();

memory.add(id, List.of(new AssistantMessage(answer))); // SAI
```

Lệnh cuối **không làm dữ liệu “an toàn hơn”**; nó tạo thêm assistant message trùng trong window. Nếu lo backend ghi thất bại, hãy **quan sát lỗi commit, retry/idempotency có kiểm soát** và kiểm tra repository, không ghi lại mù quáng.

## 8. Phương án thay thế: service tự quản lý memory, bỏ advisor

Một số ứng dụng cần kiểm soát chính xác khi nào đọc, ghi hoặc bỏ message. Khi đó chọn **manual orchestration** và **không đăng ký `MessageChatMemoryAdvisor`** trên ChatClient dùng cho luồng đó.

```java
package com.example.memorydiagnostics;

import java.util.List;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class ManualMemoryChatService {

    private final ChatClient clientWithoutMemoryAdvisor;
    private final ChatMemory memory;

    public ManualMemoryChatService(
            ChatClient clientWithoutMemoryAdvisor,
            ChatMemory memory) {
        this.clientWithoutMemoryAdvisor = clientWithoutMemoryAdvisor;
        this.memory = memory;
    }

    public String ask(String id, String question) {
        // id đã được server kiểm tra quyền sở hữu.
        List<Message> history = memory.get(id);

        String answer = clientWithoutMemoryAdvisor.prompt()
                .messages(history)
                .user(question)
                .call()
                .content();

        // Một nơi duy nhất ghi lượt đã hoàn thành.
        memory.add(id, List.of(
                new UserMessage(question),
                new AssistantMessage(answer)));

        return answer;
    }
}
```

Cấu hình riêng client **không có memory advisor**:

```java
ChatClient manualClient = ChatClient.builder(chatModel)
        .defaultSystem("Bạn là trợ lý học tập.")
        .build();
```

Đừng dùng `manualClient` và client có advisor thay thế nhau cho cùng conversation trong khi không có cơ chế đồng bộ: hai luồng sẽ có thể dựng history khác nhau và ghi chồng nhau.

**Trade-off:** Ở phương án manual, bạn phải tự chịu trách nhiệm với system messages, tool loop, lỗi, streaming, security, idempotency và việc **chỉ ghi sau khi turn thực sự hoàn tất**. Khi gọi LLM thất bại, code không chạy đến `memory.add`; nếu tool đã thực thi side effect, nó vẫn có thể đã thay đổi dữ liệu nghiệp vụ. Vì vậy **chọn advisor làm writer** là mặc định dễ bảo trì hơn khi không có yêu cầu đặc biệt.

### So sánh hai lựa chọn

| Tiêu chí | Advisor quản lý | Service thủ công |
| --- | --- | --- |
| Nạp lịch sử vào prompt | `MessageChatMemoryAdvisor` | `memory.get` + `.messages(history)` |
| Ghi user/assistant | Advisor tự làm | Service gọi `memory.add` một lần |
| Phát hiện lỗi ghi | Theo đường advisor, repository và observability | Service phải kiểm soát rõ thời điểm/transaction |
| Streaming | Advisor quản lý đường stream tương ứng | Service phải ghép kết quả, xét complete/cancel |
| Tool calling | Theo thứ tự advisors và memory policy | Service phải chọn cách lưu tool transcript |
| Rủi ro trùng khi phối hợp cả hai | **Có** | **Có** nếu vẫn bật advisor |

Hai phương án **loại trừ nhau cho một turn cụ thể**. Không nên đặt “ghi bổ sung” sau lời gọi advisor để tự tin rằng dữ liệu chắc chắn đã được lưu.

## 9. Lỗi khác: nạp history thủ công và advisor cùng nạp

Có thể **không hề có lệnh ghi tay nào** mà prompt vẫn có thông điệp lặp:

```java
List<Message> history = chatMemory.get(conversationId);

String answer = chatClientWithMemoryAdvisor.prompt()
        .messages(history) // SAI: advisor cũng sẽ nạp history.
        .user("Nhắc lại ý trước.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Trong trường hợp này:

- Repository có thể vẫn chỉ lưu mỗi lượt một user/assistant.
- Prompt gửi model **chứa history do service cung cấp và history do advisor thêm**, tùy advisor thứ tự.
- LLM có thể lặp lại ý, tăng token hoặc cho rằng có hai nguồn xác nhận độc lập.
- Nếu chỉ đọc `chatMemory.get(id)` sau call, bạn có thể **không thấy dấu hiệu trùng**.

**Cách sửa:** Nếu đã có `MessageChatMemoryAdvisor`, chỉ gửi **câu hỏi mới** bằng `.user(...)`. Nếu muốn tự truyền `.messages(history)`, dùng client **không có memory advisor** và tự điều phối việc ghi.

Kiểm thử lỗi prompt-only bằng cách capture `Prompt` qua Mockito, đếm **số lần xuất hiện của marker** trong các `Message` mà ChatModel nhận, rồi đối chiếu với số lượng marker trong `chatMemory.get(id)`. Hai con số khác nhau chính là bằng chứng vị trí lỗi.

## 10. Kiểm tra advisor chain: hai thành phần cùng ghi

Ngoài ghi tay + advisor, hãy tìm trường hợp Memory Advisor được gắn hai lần, ví dụ:

```java
var advisor = MessageChatMemoryAdvisor.builder(memory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(advisor)
        .build();

// Có thể không mong muốn đăng ký lại cùng trách nhiệm ở request:
client.prompt()
        .user(question)
        .advisors(advisor)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Một số phiên bản/đường dựng chain có thể từ chối hoặc sắp xếp các advisor trùng, nên **không khẳng định chắc chắn đoạn trên luôn lưu hai lượt**. Điểm cần chẩn đoán là: đếm chính xác **số instance Memory Advisor thực sự chạy** và số lần gọi `memory.add`/repository `saveAll`.

Đặc biệt kiểm tra:

- Có cấu hình `defaultAdvisors(MessageChatMemoryAdvisor...)` và request lại gọi `.advisors(new MessageChatMemoryAdvisor...)` không?
- Có bean custom advisor tự ghi `memory.add` trong `adviseCall`/`adviseStream` bên cạnh advisor built-in không?
- Có cả `MessageChatMemoryAdvisor` và `SessionAdvisors` ghi vào hai kho cho **cùng turn** trong quá trình migration mà chưa kiểm soát dual-write không?
- Có `VectorStoreChatMemoryAdvisor` và typed memory cùng nạp một câu nói, làm **prompt trùng nghĩa** dù lưu ở hai kho khác nhau không?
- Có route/controller gọi cùng service hai lần cho một HTTP request không?

**Không xóa bừa các advisors** nếu chưa xác định chúng thực hiện việc gì. `QuestionAnswerAdvisor` truy hồi tài liệu RAG, không phải một `ChatMemoryRepository` writer mặc định. Phải phân loại mỗi advisor là **reader**, **writer**, **transformer** hay **tool loop coordinator**.

## 11. Tool loop: không nhầm history tạm với history đã ghi

Ở Spring AI 2.0+, `ToolCallingAdvisor` có order mặc định `HIGHEST_PRECEDENCE + 300`; `MessageChatMemoryAdvisor` mặc định `+200`, nằm **ngoài** vòng tool. Một lượt:

```text
USER: "Cho biết tôi đã hoàn thành mấy bài."
ASSISTANT: ToolCall(getProgress)
TOOL: {"completed":12}
ASSISTANT: "Bạn đã hoàn thành 12 bài."
```

Với memory ngoài vòng, `ToolCallingAdvisor` giữ tool-call history **trong lượt hiện tại** để round kế tiếp nhận được tool response, còn memory chỉ lưu **user và assistant cuối**. Vì vậy nếu quan sát prompt round 2 thấy user/tool-result xuất hiện, **đừng kết luận repository đã ghi lặp**.

Nếu cần lưu tool transcript qua nhiều lượt và đưa Memory Advisor vào trong loop bằng order `+400`, phải cân nhắc **hai nơi cùng quản lý history**:

- Memory Advisor trong loop tự nạp và ghi lại các messages của từng model round.
- `ToolCallingAdvisor` mặc định cũng giữ history nội bộ khi memory ở ngoài.

Spring AI 2.1.0 tự phát hiện memory advisor **bên trong** loop khi `ToolCallingAdvisor` được auto-register và tắt internal history phù hợp. Nếu bạn **tự tạo `ToolCallingAdvisor`**, phải chọn `.disableInternalConversationHistory()` cho trường hợp này để tránh prompt bị nạp trùng:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.core.Ordered;

var toolLoop = ToolCallingAdvisor.builder()
        .disableInternalConversationHistory()
        .build();

var innerMemory = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(Ordered.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(toolLoop, innerMemory)
        .build();
```

Đây là **cấu hình thay thế** cho auto-registered ToolCallingAdvisor; không thêm một tool advisor tùy biến **thứ hai** vào cùng chain. Khi cần giữ `ToolResponseMessage`, repository cũ phải hỗ trợ kiểu đó. `JdbcChatMemoryRepository` ở API cũ có thể lọc bỏ tool-call/response messages, nên test replay tool transcript phải chạy trên backend thực; nếu cần JDBC bền vững đầy đủ nên dùng Session Memory.

**Để chẩn đoán lỗi bài này, đừng “sửa” bằng cách thay order mà không có test.** Trùng storage do `memory.add` thủ công phải được sửa ở **quyền sở hữu ghi**, còn trùng prompt trong tool loop phải được sửa ở **chiến lược dựng history theo round**.

## 12. Streaming, retry và nhiều lần thực thi

Lệnh `ChatClient.prompt().stream().content()` trả về một `Flux`. Một số cách sử dụng reactive có thể khiến **một lời gọi nghiệp vụ bị thực thi nhiều lần**:

```java
Flux<String> stream = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, id))
        .stream()
        .content();

// CẦN CẨN THẬN: mỗi subscription có thể kích hoạt xử lý độc lập.
stream.subscribe(part -> render(part));
stream.subscribe(part -> audit(part)); // Không phải cách an toàn để audit.
```

Một publisher có thể **cold**, nên hai subscriptions có thể tạo **hai lượt model/ghi memory**, tùy cách operator/framework dựng và chia sẻ stream. Ngay cả khi không có lệnh `memory.add` thủ công, repository có thể xuất hiện hai user/final assistant do **hai lần thực thi cùng request**.

Không dùng `retry()` bừa quanh một stream/tool call có side effect. Khi network đứt ở điểm chưa rõ commit, retry có thể gọi lại model hoặc tool và ghi lần nữa.

Hướng xử lý:

1. **Một subscription thực sự sở hữu turn**. Nếu UI và telemetry cần cùng dữ liệu, quan sát qua `doOnNext`/`doOnError`/`doFinally` trong **cùng pipeline**, hoặc chia sẻ publisher với chính sách lifecycle được thiết kế rõ.
2. **Request ID/idempotency key** ở tầng API. Nếu client gửi lại cùng request, trả kết quả đã commit hoặc trạng thái đang xử lý thay vì tạo turn thứ hai.
3. Phân biệt `onComplete`, `onError`, `cancel`. UI đã nhận chunk **không có nghĩa** assistant message hoàn chỉnh đã persist.
4. Không lưu thủ công từng token/chunk thành một `AssistantMessage` khi advisor đang quản lý lưu. Làm vậy gây nhiều bản assistant từng phần và có thể nhân đôi bản cuối.
5. Với tool có side effect, chuyển idempotency key xuống chính backend tool và kiểm tra trạng thái thực thi trước khi retry.

### Một phép đo hữu ích

Theo dõi ba bộ đếm trong phòng lab:

```text
httpRequestsReceived     = 1
chatModelCalls            = 1
memoryWrites / saveAll    = ?
```

Nếu HTTP=1, model=1 nhưng nhiều đường ghi một lượt, nghi ngờ double-writer. Nếu HTTP=1 nhưng model=2, cần xem tool loop hoặc reactive re-subscription. Nếu HTTP=2 với cùng requestId, cần điều tra client retry/queue redelivery. **`saveAll` count không phải message count**: một lần save có thể ghi cả snapshot nhiều message.

## 13. Concurrency, idempotency và `conversationId`

Hai request song song cùng `conversationId` có thể dẫn tới nhiều hiện tượng khác nhau:

- **Duplicated turn:** Cùng một request được gửi lại với cùng nội dung và thiếu idempotency.
- **Lost update:** Hai request hợp lệ cùng đọc snapshot `S0` rồi `saveAll` ghi đè nhau. Không phải “lặp” nhưng có thể làm các dấu vết chẩn đoán gây hiểu nhầm.
- **Stale prompt:** Request sau bắt đầu trước khi request trước commit, nên không thấy câu vừa nói.
- **Mixed conversation:** Dùng chung ID `default` cho nhiều người dùng, nguy cơ lộ dữ liệu chéo tenant.

`MessageWindowChatMemory` cũ làm read–modify–write; `InMemoryChatMemoryRepository` dùng `ConcurrentHashMap` nhưng điều đó **không khiến cả chuỗi đọc–gộp–save trở thành transaction nguyên tử**.

Khi sửa double-writer, cũng cần:

1. **Server-generated conversation key** ánh xạ từ tenant/owner/publicConversationId đã kiểm tra quyền.
2. **Single-flight / queue theo conversation** nếu lượt sau phải thấy đầy đủ lượt trước.
3. **Idempotency theo requestId** cho những request có thể retry (HTTP, queue, tool).
4. Theo dõi trạng thái `PENDING → RUNNING → COMMITTED` hoặc trạng thái tương đương, phân biệt response gửi cho client với memory commit.
5. Dùng version/CAS hoặc cơ chế xung đột phù hợp khi có nhiều pod; một `synchronized` trong JVM không chặn pod khác.

Không sửa “lặp” bằng cách xóa các message trông giống nhau trên mỗi lần đọc. Một người dùng hoàn toàn có thể cố ý hỏi cùng câu hai lần; xóa theo text có thể làm mất **lượt thật** và làm đảo mạch hội thoại.

## 14. Session Memory 2.1.0+: vẫn phải tránh manual append

Session Memory của Spring AI 2.1.0 giữ một **event log append-only** và dựng **active view** cho prompt. Hai advisor của `SessionAdvisors` quản lý các bước của turn:

- `SessionTurnAdvisor` chạy **ngoài** vòng tool, quản lý session lifecycle, các đường kết thúc đặc biệt và compaction.
- `SessionMemoryAdvisor` chạy **trong** vòng tool, nạp active view và ghi các user/tool/assistant messages có liên quan.

Ví dụ mặc định:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String response = client.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

**Đừng thêm thủ công chính message đó vào `SessionService` ngay trước/sau khi gọi `SessionAdvisors`**, ví dụ gọi `sessionService.appendMessage(sessionId, new UserMessage(question))` rồi lại `client.prompt().user(question)`. Session advisor sẽ quản lý request của chính turn đó; kết quả có thể là hai events cho một user message. Đây là **cùng loại lỗi double-writer**, chỉ khác backend là **event append** thay vì `saveAll` snapshot.

Theo tài liệu Spring AI 2.1.0, `SessionMemoryAdvisor` dùng event IDs cho request/reply và biết cách giảm overlap history trong vòng tool. Các context keys `REQUEST_EVENT_ID_CONTEXT_KEY` và `RESPONSE_EVENT_IDS_CONTEXT_KEY` có thể phục vụ chẩn đoán các sự kiện đã lưu. Tuy nhiên đừng tự suy rằng hai events có text giống nhau chắc chắn là duplicate: phải xét **request ID, turn ID, message type, timestamp, tool-call correlation và nguồn tạo**.

### Khi nào ghi thủ công trong Session Memory là đúng?

`SessionService.appendMessage` có ý nghĩa khi bạn **đang tự quản lý một luồng session không thông qua SessionAdvisors** hoặc cần ghi một sự kiện có nguồn riêng đã được cấp phép. Nó không phải “bước lưu bổ sung” mặc định cho mọi ChatClient turn đã dùng `SessionAdvisors`.

So sánh:

| API | Đường ghi tự động | Điều không làm khi advisor đã bật |
| --- | --- | --- |
| Chat Memory cũ | `MessageChatMemoryAdvisor` → `ChatMemory.add` → repository snapshot | `ChatMemory.add` lại cùng user/final assistant |
| Session Memory mới | `SessionAdvisors` → `SessionService` → event log | `SessionService.appendMessage` lại cùng message của turn |

**Chuyển sang Session Memory không tự dọn dữ liệu đã bị lặp** trong repository cũ. Migration cần xác định nguồn gốc bản trùng và kiểm tra đầy đủ message/tool types, không dùng text equality đơn giản để xóa.

## 15. Chẩn đoán không tiết lộ thông tin nhạy cảm

Để quan sát số lượng và role, có thể đọc memory **sau khi đã kiểm tra ownership**:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public List<String> rolesOnly(ChatMemory memory, String authorizedId) {
    return memory.get(authorizedId).stream()
            .map(m -> m.getMessageType().name())
            .toList();
}
```

Đây là một **method minh họa trong lớp debug/service**, không phải Java class độc lập. Không đưa trực tiếp API debug này ra public endpoint không xác thực.

Khi cần điều tra một turn cụ thể, nên lưu trace với:

| Trường | Ý nghĩa | Quy tắc bảo mật |
| --- | --- | --- |
| `requestId` | Khóa idempotency của lượt vào | Giá trị không chứa bí mật; tra quyền trước khi xem |
| `conversationKeyHash` | Correlate key giữa các log | Hash/HMAC hoặc token hóa, không dùng raw key làm metric label |
| `writerComponent` | `service-manual`, `memory-advisor`, `session-advisor` | Tập giá trị hữu hạn |
| `operation` | read/add/save/append/delete | Không log raw SQL/response |
| `messageType` | USER/ASSISTANT/TOOL/SYSTEM | Không cần nội dung text |
| `messageCountBefore/After` | Phát hiện thêm thừa hoặc eviction | Đối chiếu với `maxMessages` |
| `modelRoundCount` | Phân biệt tool loop với double HTTP call | Không gắn prompt/raw tool arguments |
| `commitState` | Đã ghi hay chưa | Phân biệt lỗi database và lỗi model |

Không đưa `conversationId` thật, nội dung hội thoại, JWT, tool response, embedding hoặc dữ liệu của khách hàng vào bảng metrics/cardinality cao. Trong môi trường debug có quyền, có thể sử dụng **marker giả** thay cho dữ liệu thật để kiểm tra số lần lặp.

### Công thức nhanh để suy luận

Với **một turn không tool, không eviction**:

```text
expectedStoredMessages = 2   // 1 USER + 1 ASSISTANT

observedStoredMessages = 4
httpRequestCount = 1
modelRoundCount = 1
manualUserWriteCount = 1
manualAssistantWriteCount = 1
advisorWriterEnabled = true

=> Nghi vấn double-writer rất mạnh.
```

Với một conversation đã có history, không thể luôn lấy **tổng messageCount ÷ 2** để suy số turn: system messages, tool calls, eviction và các câu hỏi chỉ có một message đều có thể phá giả định này.

## 16. Sửa dữ liệu đã bị lặp mà không làm mất message thật

Khi lỗi đã chạy trên production, **sửa code là bước một**, không có nghĩa lịch sử cũ tự lành. Việc xóa các message trùng cần thận trọng:

1. **Ngăn phát sinh mới:** Bỏ lệnh ghi tay hoặc advisor thừa; deploy có quan sát, đảm bảo mỗi request chỉ có một writer.
2. **Đóng băng phạm vi:** Xác định conversation IDs bị ảnh hưởng, mốc thời gian, cấu hình advisor, request IDs. Chỉ làm trên dữ liệu đã được cấp quyền xử lý.
3. **Backup và xuất snapshot có kiểm soát:** `ChatMemoryRepository` có danh sách message hiện tại; không chắc còn full transcript do window eviction. Nếu có event/audit log, dùng nó làm nguồn đối chiếu đáng tin.
4. **Phân loại bản lặp:** Các bản có cùng text nhưng có thể là hai lượt hợp lệ; chỉ đánh dấu duplicate khi cùng nguồn `requestId/turnId/writer` hoặc có bằng chứng đủ mạnh về double-writer.
5. **Không xóa theo text thô:** Xóa một trong hai `USER` có thể làm thay đổi ranh giới lượt; với tool transcript còn phải giữ tool call/response tương ứng.
6. **Khôi phục trên bản sao:** Áp thuật toán remediation vào dữ liệu test/copy, kiểm tra role, thứ tự, ID, tool correlation và câu hỏi nối tiếp.
7. **Thực hiện có version/serialization:** Trong API Chat Memory cũ, `saveAll` thay snapshot; nếu dọn dẹp cùng lúc với request mới có thể ghi đè lượt thật.
8. **Đọc lại và đối chiếu:** Kiểm tra trước–sau, số lượng turn có chủ đích, dữ liệu giữa users/tenants và các cửa sổ khác.
9. **Theo dõi sau khắc phục:** Số lượt bị ghi hai lần phải về 0; latency/LLM costs và tỉ lệ lỗi không được tăng bất thường.

Ví dụ thuật toán **không nên dùng**:

```java
// SAI: sẽ xóa các lượt hợp lệ có cùng câu chữ.
List<Message> uniqueByText = messages.stream()
        .distinct()
        .toList();
```

Ngoài ra `distinct()` dựa vào `equals()` của đối tượng; nó không bảo đảm text khác metadata được coi đúng/sai theo nghiệp vụ. Dedupe cần **định danh sự kiện** và hiểu cấu trúc conversation, không nên áp quy tắc tùy tiện lên mọi message.

## 17. Ma trận regression: kiểm tra đúng lỗi và các trường hợp gần giống

| ID | Kịch bản | Cách thiết lập | Tiêu chí đạt |
| --- | --- | --- | --- |
| D01 | Chỉ bật memory advisor | Một user request với model giả | Một USER + một ASSISTANT được lưu |
| D02 | Ghi user thủ công trước advisor | Test negative có fixture riêng | Phát hiện hai USER; prompt có user hai lần |
| D03 | Ghi assistant thủ công sau advisor | Test negative riêng | Phát hiện hai ASSISTANT |
| D04 | Ghi cả user/assistant thủ công | JUnit mục 6 | `USER, USER, ASSISTANT, ASSISTANT` với một model call |
| D05 | `memory.get` rồi `.messages(history)` + advisor | Capture model prompt | Prompt lặp nhưng repository không nhất thiết lặp |
| D06 | Tự manual memory, client không có advisor | ChatMemory.get/add do service làm | Một lượt chỉ được ghi một lần |
| D07 | Hai advisors cùng quản lý memory | Kiểm tra effective chain và số lần repository save | Phát hiện hoặc chặn duplicate writer |
| D08 | Typed memory + VectorStoreChatMemoryAdvisor | Capture prompt + vector documents | Chỉ rõ trùng context hay trùng storage |
| D09 | Tool loop mặc định | Model scripted 2 rounds | Repository lưu đúng theo cấu hình ngoài loop |
| D10 | Memory trong tool loop | Order +400, repository hỗ trợ | Không nhân đôi history giữa tool rounds |
| D11 | Hai subscriptions vào stream | Capture model calls/commit | Không tạo 2 lượt ngoài ý muốn |
| D12 | HTTP retry cùng request ID | Fake API/queue | Idempotency: không ghi cùng turn hai lần |
| D13 | Hai request hợp lệ cùng conversation | Barrier/queue test | Không silent lost update; conflict hoặc tuần tự |
| D14 | Hai người dùng cùng public ID | API owner check | Không đọc/ghi chéo conversation |
| D15 | Window eviction | `maxMessages` nhỏ trong test riêng | Cắt đúng turn, không dùng eviction che lỗi |
| D16 | JDBC Chat Memory + tool | Đọc lại sau tool call | Biết giới hạn message types; không giả định tool transcript đầy đủ |
| D17 | Session Memory | SessionAdvisors vs manual append | Một message của lượt không có hai event không chủ ý |
| D18 | Restart / multi-pod | Backend bền và shared | Không biến request thành lượt thứ hai trong failover |
| D19 | Delete/cleanup | Copy data, test remediation | Không xóa lượt hợp lệ hoặc dữ liệu sai tenant |
| D20 | Metrics/traces | Request ID, writer source | Không log raw PII, không có nhãn high cardinality |

Các test D01–D06 nên chạy **mỗi commit**. D07–D12 chạy khi thay đổi advisor chain, model/provider hoặc pipeline streaming. D13–D20 cần test tích hợp với backend và môi trường tương ứng trước release. Không gọi model thật nếu chỉ cần chứng minh một lỗi **tất định** về thứ tự ghi.

## 18. Runbook chẩn đoán lỗi trong ứng dụng đang chạy

Khi có ticket “Tôi hỏi một lần mà lịch sử hiển thị hai câu giống nhau”:

1. **Xác minh định danh:** Lấy request ID, memory key được server phân quyền; tránh hỏi người dùng gửi khóa bí mật hay raw transcript.
2. **Kiểm tra lớp UI:** Response có bị append hai lần bởi callback client không? Request được network gửi bao nhiêu lần?
3. **Đọc memory có quyền:** Xem role, số message, event/request marker. Làm trên môi trường/truy cập được phép, không log raw nội dung.
4. **Capture prompt tại test/staging:** Nếu repository đúng nhưng prompt gấp đôi, tìm `.messages(memory.get(...))`, hai advisors hoặc duplicate retrieval context.
5. **Tìm hai writer:** Kiểm tra các điểm gọi `ChatMemory.add`, `ChatMemoryRepository.saveAll`, `SessionService.appendMessage`, `defaultAdvisors` và request-specific `advisors`.
6. **Kiểm tra vòng tool:** Memory nằm ngoài hay trong `ToolCallingAdvisor`? Tool loop tự giữ history hay memory đang giữ?
7. **Kiểm tra streaming/retry:** Có subscriber thứ hai, `retry` operator, HTTP retry, queue redelivery hoặc tool side effect không?
8. **Khoanh vấn đề cửa sổ:** Lặp đã bị window cắt bớt? Có thể xảy ra lost update làm missing messages chứ không phải duplicate?
9. **Đưa fix tối thiểu:** Mỗi turn có một writer, dùng ID đúng quyền, bảo vệ concurrency/idempotency.
10. **Regression trước dọn dữ liệu:** Chạy ma trận D01–D20 phù hợp; backup và làm sạch chỉ khi có bằng chứng định danh sự kiện.
11. **Theo dõi sau fix:** So tỉ lệ duplicate turns, number of writes/request, prompt token cost, exception rate và UI behavior.

### Đừng nhầm hai câu hỏi giống nhau với một lỗi kỹ thuật

```text
Turn 1: USER "Xin chào"
        ASSISTANT "Chào bạn"
Turn 2: USER "Xin chào"
        ASSISTANT "Chào bạn"
```

Đây có thể là **hai lượt thật** do người dùng tự gửi, hoặc cùng request bị xử lý lại. Không thể quyết định chỉ từ text; cần `requestId`, thứ tự, thời điểm, nguồn ghi và lịch sử sự kiện. Tương tự, một assistant có thể hợp lệ lặp lại cùng nội dung ở hai lượt khác nhau.

## 19. Bài tập thực hành

### Bài tập 1 — Từ bốn message về hai message

Chạy `DuplicatingChatService` và `DuplicateMemoryDiagnosisTest` với `InMemoryChatMemoryRepository`. Ghi lại roles sau một lượt. Loại bỏ cả hai lệnh `memory.add(...)`, chạy positive test, kiểm chứng một user/final assistant và một model call.

### Bài tập 2 — Prompt lặp nhưng kho không lặp

Tạo hai lượt để memory đã có `USER, ASSISTANT`. Ở lượt tiếp theo thử gọi `chatClient.prompt().messages(memory.get(id)).user(...)` trên client có advisor. Capture `Prompt` bằng Mockito và đếm marker cũ. Sửa bằng cách chỉ truyền `.user(...)`; đảm bảo repository không bị biến đổi trước khi thử.

### Bài tập 3 — Chọn một trong hai chiến lược ownership

Viết hai `ChatClient`: client A có `MessageChatMemoryAdvisor` và client B không có memory advisor. A chỉ truyền question/ID, B tự nạp và ghi trọn turn. Viết contract test xác nhận cả hai tạo cùng chuỗi message khi chạy **riêng**, nhưng không bao giờ dùng cả hai trên cùng request.

### Bài tập 4 — Duplicate vì retry

Giả lập một HTTP request bị timeout sau khi server đã ghi memory thành công. Client gửi lại với cùng `requestId`. Thiết kế bảng idempotency hoặc request registry để request thứ hai không tạo một turn mới. So sánh việc dùng retry nguyên request với retry một thao tác DB có xác nhận version.

### Bài tập 5 — Tool loop và Session Memory

Tạo một tool read-only giả trả `completedLessons=12`. So sánh memory ngoài tool loop, trong tool loop và `SessionAdvisors`. Xác minh số model rounds và những message **thực sự lưu**, không nhầm vòng tool với HTTP request được gọi hai lần.

### Bài tập 6 — Remediation không mất dữ liệu thật

Cho một transcript có hai `USER` cùng text nhưng khác `requestId` và một transcript có hai bản từ **cùng `requestId`** do double-writer. Đề xuất tiêu chí phân biệt trước khi xóa bản trùng. Viết báo cáo gồm backup, kiểm tra quyền, giới hạn phạm vi và rollback. Không dùng `distinct()` theo text.

## 20. Kết luận và tài liệu tham khảo

**Thông điệp bị lặp khi ghi thủ công và tự động cùng lúc là lỗi phân chia trách nhiệm.** `MessageChatMemoryAdvisor` đã nạp và lưu user/final assistant cho `ChatClient`; nếu service tiếp tục `ChatMemory.add` cùng dữ liệu, history có thể xuất hiện `USER, USER, ASSISTANT, ASSISTANT`. Cách sửa ưu tiên là **một writer cho mỗi lượt**, đo bằng repository readback và prompt capture, không chỉ nhìn câu trả lời cuối. Ngoài ra, prompt duplication, nhiều advisor, tool loop, reactive resubscription và HTTP retry là những nhánh chẩn đoán khác phải phân biệt.

Khi nâng lên Spring AI 2.1.0+, **`SessionAdvisors` cũng tự quản lý event log**, vì thế không cần manual append lại chính request/reply. Cả hai API đều cần phân quyền conversation, idempotency, bảo vệ dữ liệu nhạy cảm và xử lý concurrency.

Tài liệu tham khảo:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, cách `MessageChatMemoryAdvisor` tự quản lý history và ghi chú deprecated.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, advisors, `.messages(...)`, `.user(...)`, streaming và request context.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): thứ tự Memory Advisor, `ToolCallingAdvisor` và cơ chế history trong tool loop.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): `disableInternalConversationHistory()`, recursive rounds và auto-registration.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, session repository.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, request/reply event IDs, tool round và chỉ một writer cho session turn.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thứ tự memory/tool và migration từ Chat Memory cũ.
