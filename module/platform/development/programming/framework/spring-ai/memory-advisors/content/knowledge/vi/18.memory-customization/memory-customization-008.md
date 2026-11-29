# Kiểm tra tương thích khi thay repository cho cùng chính sách bộ nhớ

## 1. Mục tiêu và tình huống cần giải quyết

Bạn đang xây một chatbot Spring Boot dùng `ChatClient`, `MessageChatMemoryAdvisor` và `MessageWindowChatMemory.maxMessages(10)`. Khi thử nghiệm, bộ nhớ dùng `InMemoryChatMemoryRepository`; lúc triển khai, nhóm phát triển muốn đổi sang JDBC, Redis, MongoDB hoặc Neo4j để lưu bền và dùng chung giữa nhiều instance. Câu hỏi không chỉ là **“ứng dụng còn khởi động được không?”** mà là:

> Sau khi thay `ChatMemoryRepository`, **cùng một chính sách bộ nhớ** có còn trả đúng message, giữ đúng thứ tự, giới hạn cửa sổ, tách các conversation, xóa theo ID và khôi phục lịch sử như trước hay không?

Một ứng dụng có thể vẫn gọi model và trả lời hợp lý nhưng âm thầm mất `ToolResponseMessage`, đọc sai thứ tự, hết hạn bản ghi sớm hơn dự kiến hoặc trộn dữ liệu khi chọn nhầm `conversationId`. Vì vậy phải kiểm chứng ở **biên repository**, **biên ChatMemory** và **biên ChatClient/Advisor**, không chỉ dựa vào một câu trả lời do LLM sinh.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chương **Tùy biến bộ nhớ**, bài này tập trung vào việc thay backend lưu trữ nhưng giữ nguyên ý nghĩa nghiệp vụ của hội thoại. Sau bài học, bạn có thể:

- Phân định rõ **chính sách bộ nhớ** (`ChatMemory`) và **khả năng lưu trữ** (`ChatMemoryRepository`).
- Viết một bộ **contract tests** dùng lại cho nhiều repository, gồm lưu/đọc/xóa, thứ tự, role, isolation, cửa sổ và system message.
- Xác định những khác biệt không thể che bằng interface chung: tool calls, media/metadata, TTL, timestamp, schema và concurrency.
- Cấu hình Spring Boot để đổi repository mà không vô tình tạo hai nguồn dữ liệu hoặc thay đổi chính sách.
- Lập kế hoạch copy dữ liệu, kiểm chứng song song, cutover và rollback khi chuyển kho bền vững.
- Đo rủi ro bảo mật, chi phí, hiệu năng, tính nhất quán và hiểu khi nào **Session Memory** thích hợp hơn việc đổi repository cũ.

**Phạm vi phiên bản:** Ví dụ contract chủ yếu áp dụng Spring AI **1.1.x/2.0.x**; các API cũ vẫn chạy trên **2.1.0** nhưng `ChatMemory`, `ChatMemoryRepository`, các repository chat memory tích hợp và `MessageChatMemoryAdvisor` đã **deprecated từ 2.1.0**, dự kiến bỏ trong **3.0.0**. Với ứng dụng mới hoặc cần lịch sử đầy đủ của tool calling trên JDBC, ưu tiên **Session Memory**. Không áp dụng những khẳng định về backend của Spring AI 2.1.0 cho một phiên bản chưa kiểm chứng.

## 2. Ranh giới kiến trúc: “policy” không đồng nghĩa “repository”

```mermaid
flowchart TD
    U["User request + conversationId đã phân quyền"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory: MessageWindowChatMemory(maxMessages=10)"]
    M --> R{"ChatMemoryRepository"}
    R --> I[("InMemory")]
    R --> J[("JDBC")]
    R --> D[("Redis / Neo4j / MongoDB / Cassandra")]
    C --> L["ChatModel"]
```

Ba trách nhiệm được phân chia:

| Lớp | Trách nhiệm | Bất biến khi thay repository |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` | Lấy ID từ request, nạp message cũ vào prompt, lưu lượt qua `ChatMemory` | Cùng cách nhận `conversationId`, cùng thứ tự advisor và cách xử lý tool loop |
| `ChatMemory` / `MessageWindowChatMemory` | Chính sách đọc–thêm–cắt theo số message, giữ system message và ranh giới lượt | Cùng `maxMessages`, cùng quy tắc xử lý `SystemMessage` và lượt |
| `ChatMemoryRepository` | Lưu, khôi phục, xóa **snapshot message** theo ID | Phải đạt các contract mà chính sách và nghiệp vụ đang dựa vào |
| `ChatModel` | Sinh phản hồi từ prompt được dựng | Không cần đổi chỉ vì thay kho memory |

**Có thể thay repository mà không đổi policy**, ví dụ:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

Biến `repository` có thể là bất kỳ triển khai nào của `ChatMemoryRepository`. Tuy nhiên, sự thay thế **về kiểu Java** không đồng nghĩa với tính tương đương **về dữ liệu, độ bền hay hiệu ứng phụ**.

Một ví dụ khác cần phân biệt: `VectorStore` có thể lưu `Document` và embedding để truy hồi ngữ nghĩa, nhưng **không phải** một `ChatMemoryRepository` có thể thay trực tiếp bằng cách gán biến. `VectorStoreChatMemoryAdvisor` là cơ chế khác, đưa text ký ức gần nghĩa vào prompt; nó không bảo đảm giữ bản ghi message có role và thứ tự như `MessageWindowChatMemory`.

## 3. Hợp đồng tối thiểu của `ChatMemoryRepository`

API repository cũ tập trung vào những thao tác sau:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

// repository là bean được inject / tạo trong test.
repository.saveAll(conversationId, messages);

List<Message> restored =
        repository.findByConversationId(conversationId);

repository.deleteByConversationId(conversationId);
```

**Lưu ý:** `saveAll(id, messages)` ghi **danh sách snapshot** của một conversation, **không phải** một append-only event log. Thao tác `ChatMemory.add` thường đọc dữ liệu cũ, thêm message, áp dụng window rồi gọi repository lưu lại. Nếu custom repository của bạn thực hiện `saveAll` như “append thêm tất cả phần tử” thì mỗi lần ChatMemory thêm lượt có thể **nhân đôi các message cũ**.

Các bất biến cần chốt trước khi thay kho:

1. **Partition:** Một ID chỉ đọc/ghi/xóa dữ liệu của ID đó; hai ID khác không bị lẫn.
2. **Order:** `findByConversationId` trả theo thứ tự hợp lệ từ cũ đến mới; không phụ thuộc vào trật tự quét vật lý của database.
3. **Snapshot:** Ghi lần thứ hai phải đưa dữ liệu về snapshot mới, không vô tình nối thêm một bản sao của snapshot cũ.
4. **Type fidelity:** Với những message types được ứng dụng yêu cầu hỗ trợ, role, text, structured tool calls, tool results và metadata cần round-trip phù hợp.
5. **Empty/delete:** ID mới cho danh sách rỗng; xóa một ID làm nó rỗng nhưng không xóa ID khác.
6. **Window compatibility:** Policy phía `MessageWindowChatMemory` phải cắt đúng dưới dữ liệu mà repository khôi phục.
7. **Durability/TTL:** Restart, nhiều JVM, thời hạn lưu và khả năng khôi phục phải đáp ứng yêu cầu sản phẩm.
8. **Failure semantics:** Trường hợp timeout, ghi lỗi, cập nhật đồng thời không được dẫn đến một lịch sử bí mật bị trộn hoặc silently mất message quan trọng.

Contract cơ bản **không cam kết** repository có optimistic locking, giao dịch xuyên toàn bộ chuỗi đọc–sửa–ghi, chuẩn hóa metadata giống hệt nhau hay khả năng lưu mọi loại `MessagePart`.

## 4. Bảng tương thích các repository Chat Memory cũ

Trước khi chạy test, cần lập ma trận năng lực theo phiên bản Spring AI và cấu hình backend:

| Repository | Khôi phục text user/assistant | Lưu đầy đủ tool-call/tool-response | Độ bền / môi trường | Điều cần thử riêng |
| --- | --- | --- | --- | --- |
| `InMemoryChatMemoryRepository` | Có | **Có** | RAM một JVM, mất khi restart | Concurrency trong cùng JVM, không dùng chung giữa pod |
| `JdbcChatMemoryRepository` | Có | **Không** ở API cũ: lọc tool messages khi ghi | RDBMS dùng chung nếu schema, transaction, connection đúng | `sequence_id`, migration schema, timestamp metadata, transaction |
| `RedisChatMemoryRepository` | Có | **Có** (theo docs 2.x) | Redis Stack với persistence/HA tùy cấu hình | TTL, key prefix, giới hạn số message khi đọc, index |
| `Neo4jChatMemoryRepository` | Có | **Có** (theo docs 2.x) | Graph DB với dữ liệu và index của backend | Labels, message index, tool nodes, consistency |
| `MongoChatMemoryRepository` | Có | **Không**: tool messages bị lọc trong API cũ | MongoDB bền vững theo cấu hình cluster | TTL index, timestamp, thứ tự |
| `CassandraChatMemoryRepository` | Có | **Không**: tool messages bị lọc trong API cũ | Distributed store với TTL tùy policy | Time-series schema, timestamp/order, TTL |

**Ba lưu ý quan trọng:**

- **“Không hỗ trợ tool” không có nghĩa tool không chạy.** Tool loop vẫn có thể hoạt động trong một lượt; thiếu chỉ xuất hiện khi cần **lưu/khôi phục transcript công cụ qua nhiều lượt**.
- JDBC/MongoDB/Cassandra có thể **lọc im lặng** `AssistantMessage` chứa tool calls và `ToolResponseMessage` khi `saveAll`. Một integration test chỉ kiểm tra ứng dụng không ném exception sẽ bỏ sót lỗi mất dữ liệu.
- `Neo4jChatMemoryRepository` là kho chat memory bằng đồ thị, **không** tự động trở thành `Neo4jVectorStore`; hai abstraction có mục đích khác nhau.

Theo tài liệu Spring AI 2.0/2.1, mặc định `MessageChatMemoryAdvisor` ở order `HIGHEST_PRECEDENCE + 200`, ngoài `ToolCallingAdvisor` ở order `+300` nên thường chỉ ghi **user message và assistant final**. Chế độ mặc định tương thích với các repository trong bảng. **Chỉ khi yêu cầu lưu đầy đủ tool transcript** và đặt memory advisor **bên trong** tool loop mới cần contract chuyên sâu cho tool messages; với JDBC nên chuyển sang Session Memory thay vì chấp nhận mất dữ liệu.

## 5. Đóng băng chính sách trước khi đổi kho

Ví dụ cấu hình Spring Boot, policy chỉ được định nghĩa **một lần** và repository là dependency có thể đổi:

```java
package com.example.memorycompat;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryPolicyConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(8)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem(
                        "Bạn là trợ lý học Spring AI. Trả lời chính xác.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

**Đừng đổi `maxMessages(8)` thành `maxMessages(20)` cùng lúc với việc chuyển database** rồi dùng kết quả sau chuyển để kết luận repository không tương thích. Mọi thay đổi policy, advisor order, model/provider, conversation ID format hoặc prompt template phải được ghi riêng trong một thí nghiệm khác.

Với mỗi request:

```java
String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .call()
        .content();
```

`authorizedMemoryKey` là khóa conversation được **server kiểm tra quyền sở hữu** trước khi gọi `ChatClient`. Không để client chọn trực tiếp một ID của người khác; `ChatMemoryRepository` không tự xác thực user/tenant.

Nếu cần chọn giữa hai backend qua Spring Profiles, phải bảo đảm **chỉ có một bean `ChatMemoryRepository` được chọn** và autoconfiguration của starter không tạo một bean ngoài dự kiến. Đặc biệt, nếu cả JDBC và Redis starter cùng nằm trên classpath, cần xác minh chính xác thứ tự/điều kiện autoconfiguration hoặc tạo cấu hình có qualifier/profile rõ ràng. Không để một advisor đọc repository A trong khi probe hoặc tác vụ cleanup lại xóa repository B.

## 6. Viết contract test dùng lại: không phụ thuộc LLM

Bắt đầu với kiểm thử **trực tiếp repository** rồi kiểm thử chính sách `MessageWindowChatMemory`. Nhờ vậy nếu có khác biệt, bạn biết nó thuộc **storage** hay **memory policy**.

### 6.1. Bộ kiểm tra lưu/đọc/thay snapshot và cô lập conversation

Đoạn code JUnit dưới đây chạy được khi ứng dụng cung cấp một `ChatMemoryRepository` hợp lệ. Mọi ID thử đều có UUID để không va chạm với dữ liệu thật.

```java
package com.example.memorycompat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

public final class RepositoryCompatibilityChecks {

    private RepositoryCompatibilityChecks() {}

    private static List<MessageType> roles(List<Message> messages) {
        return messages.stream()
                .map(Message::getMessageType)
                .toList();
    }

    private static List<String> texts(List<Message> messages) {
        return messages.stream()
                .map(Message::getText)
                .toList();
    }

    public static void verifyBasicContract(ChatMemoryRepository repository) {
        String alice = "compat-alice-" + UUID.randomUUID();
        String bob = "compat-bob-" + UUID.randomUUID();
        try {
            assertTrue(repository.findByConversationId(alice).isEmpty());

            List<Message> firstSnapshot = List.of(
                    new UserMessage("U1: Tôi học Java"),
                    new AssistantMessage("A1: Đã rõ"));

            repository.saveAll(alice, firstSnapshot);
            assertEquals(
                    List.of(MessageType.USER, MessageType.ASSISTANT),
                    roles(repository.findByConversationId(alice)));
            assertEquals(
                    List.of("U1: Tôi học Java", "A1: Đã rõ"),
                    texts(repository.findByConversationId(alice)));

            // ID thứ hai không được nhìn thấy nội dung ID đầu.
            repository.saveAll(bob, List.of(
                    new UserMessage("Bob: BOB-202")));
            assertEquals(
                    List.of("Bob: BOB-202"),
                    texts(repository.findByConversationId(bob)));
            assertEquals(2,
                    repository.findByConversationId(alice).size());

            // saveAll là GHI SNAPSHOT, không phải append.
            repository.saveAll(alice, List.of(
                    new UserMessage("U2: snapshot mới")));
            assertEquals(
                    List.of("U2: snapshot mới"),
                    texts(repository.findByConversationId(alice)));

            repository.deleteByConversationId(alice);
            assertTrue(repository.findByConversationId(alice).isEmpty());
            assertEquals(
                    List.of("Bob: BOB-202"),
                    texts(repository.findByConversationId(bob)));
        }
        finally {
            repository.deleteByConversationId(alice);
            repository.deleteByConversationId(bob);
        }
    }
}
```

Phép kiểm tra này chứng minh:

- Thứ tự **USER → ASSISTANT** cùng text được giữ trong một snapshot đơn giản.
- `saveAll` lần hai **thay danh sách** thay vì nhân đôi nội dung cũ.
- Hai conversation được tách biệt.
- `deleteByConversationId` chỉ xóa conversation được chỉ định.

Nó **chưa chứng minh** lưu được tool metadata, media, chạy song song an toàn, sống qua restart hoặc đã đáp ứng yêu cầu mã hóa/TTL. Đó là những contract mở rộng phải chạy theo từng backend.

### 6.2. Chạy cùng contract trên InMemory

```java
package com.example.memorycompat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;

class InMemoryRepositoryContractTest {

    @Test
    void behavesLikeChatMemoryRepository() {
        RepositoryCompatibilityChecks.verifyBasicContract(
                new InMemoryChatMemoryRepository());
    }
}
```

Khi chuyển sang JDBC hoặc Redis, **không sửa nội dung `verifyBasicContract`**. Chỉ viết adapter test để inject đúng backend được thiết lập ở profile thử nghiệm, ví dụ:

```java
package com.example.memorycompat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ConfiguredRepositoryContractTest {

    @Autowired
    ChatMemoryRepository repository;

    @Test
    void mustSatisfySameBasicContract() {
        RepositoryCompatibilityChecks.verifyBasicContract(repository);
    }
}
```

Khi test backend thật, phải cấu hình **database thử nghiệm độc lập**, schema/migration đúng và tài khoản chỉ đủ quyền thử nghiệm. `@SpringBootTest` chỉ khởi tạo application context; nó không tự khởi chạy PostgreSQL, Redis Stack hoặc Neo4j. Có thể dùng Testcontainers trong vòng kiểm thử của dự án, nhưng **không chạy** test này trên database production.

## 7. Kiểm chứng chính sách cửa sổ giống nhau

Một backend trả đúng snapshot chưa có nghĩa toàn bộ `MessageWindowChatMemory` hoạt động như kỳ vọng dưới dữ liệu của backend đó. Kiểm tra qua **cùng builder và cùng `maxMessages`**:

```java
package com.example.memorycompat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class WindowPolicyChecks {

    private WindowPolicyChecks() {}

    private static List<String> texts(List<Message> messages) {
        return messages.stream().map(Message::getText).toList();
    }

    public static void verify(ChatMemoryRepository repository) {
        String id = "window-check-" + UUID.randomUUID();

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(4)
                .build();

        try {
            memory.add(id, List.of(
                    new UserMessage("U1"),
                    new AssistantMessage("A1")));
            assertEquals(
                    List.of("U1", "A1"),
                    texts(memory.get(id)));

            memory.add(id, List.of(
                    new UserMessage("U2"),
                    new AssistantMessage("A2")));
            assertEquals(
                    List.of("U1", "A1", "U2", "A2"),
                    texts(memory.get(id)));

            memory.add(id, List.of(
                    new UserMessage("U3"),
                    new AssistantMessage("A3")));

            // Chính sách 4 message phải loại lượt U1/A1.
            assertEquals(
                    List.of("U2", "A2", "U3", "A3"),
                    texts(memory.get(id)));
            assertEquals(
                    texts(memory.get(id)),
                    texts(repository.findByConversationId(id)));

            memory.clear(id);
            assertTrue(memory.get(id).isEmpty());
        }
        finally {
            repository.deleteByConversationId(id);
        }
    }
}
```

Ở kịch bản chỉ có user/assistant, kỳ vọng sau ba lượt với `maxMessages(4)` là **hai lượt gần nhất**. Trong Spring AI 2.x, cắt window chú ý **ranh giới lượt** và giữ `SystemMessage`; với tool calling có nhiều message trong một lượt, số message thực tế có thể **nhỏ hơn** `maxMessages`. Vì vậy:

1. Test `maxMessages` với cặp USER/ASSISTANT đơn giản để biết chính sách cơ bản còn nguyên.
2. Test riêng một lượt chứa nhiều assistant/tool messages để biết việc cắt có giữ ranh giới lượt hay không.
3. Test một `SystemMessage` mới thay thế system message cũ, đảm bảo không còn hai bản policy mâu thuẫn.
4. Đo **tokens** nếu cần giới hạn context; `maxMessages=4` không phải tối đa 4 token hoặc 4.000 token.

**Phép thử SystemMessage gợi ý:** Thêm `new SystemMessage("policy v1")` rồi thêm một system message khác `"policy v2"` vào cùng ID; kiểm tra chỉ system message mới còn hiệu lực theo chính sách phiên bản. Mặt khác, **không cần** lưu system prompt mặc định của `ChatClient` vào memory mỗi turn: system instructions trong client và message do ứng dụng chủ động thêm vào memory là hai nguồn khác nhau.

## 8. Contract mở rộng: tool calls, tool results và multimodal

Một repo mới có thể vượt các test text nhưng làm mất message cần thiết khi memory nằm **trong `ToolCallingAdvisor` loop**. Để kiểm tra, dùng fixture gồm:

```text
USER            "Tra cứu tiến độ của tôi"
ASSISTANT       ToolCall(id="call-42", name="getProgress", arguments="{}")
TOOL            ToolResponse(id="call-42", name="getProgress", data="{...}")
ASSISTANT       "Bạn đã hoàn thành 12 bài."
```

Trong Spring AI 2.0/2.1, `AssistantMessage.ToolCall` và `ToolResponseMessage.ToolResponse` có constructor dữ liệu có ID để giữ tương quan. Ví dụ fixture:

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

AssistantMessage requestTool = AssistantMessage.builder()
        .content("")
        .toolCalls(List.of(new AssistantMessage.ToolCall(
                "call-42", "function", "getProgress", "{}")))
        .build();

ToolResponseMessage toolResult = ToolResponseMessage.builder()
        .responses(List.of(new ToolResponseMessage.ToolResponse(
                "call-42", "getProgress", "{\"completed\":12}")))
        .build();

List<Message> toolTurn = List.of(
        new UserMessage("Tra cứu tiến độ của tôi"),
        requestTool,
        toolResult,
        new AssistantMessage("Bạn đã hoàn thành 12 bài."));
```

Các builder ở Spring AI 2.1.0 vẫn cung cấp các phương thức tương thích với `toolCalls(...)` và `responses(...)`, nhưng từ 2.1.0 message có thể chứa các **`MessagePart` có thứ tự**. Với ứng dụng dùng multimodal hoặc provider-specific parts, phải kiểm tra cả `getParts()`, media, reasoning và những thuộc tính còn cần thiết để replay, không chỉ `getText()`.

Một phép kiểm tra chuyên sâu có thể dùng cùng fixture:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.ToolResponseMessage;

public static void verifyFullToolRoundTrip(
        ChatMemoryRepository repository, List<Message> toolTurn) {

    String id = "tool-contract-" + UUID.randomUUID();
    try {
        repository.saveAll(id, toolTurn);
        List<Message> loaded = repository.findByConversationId(id);

        assertEquals(4, loaded.size());
        assertEquals(
                List.of(MessageType.USER, MessageType.ASSISTANT,
                        MessageType.TOOL, MessageType.ASSISTANT),
                loaded.stream().map(Message::getMessageType).toList());

        AssistantMessage callMessage =
                (AssistantMessage) loaded.get(1);
        assertEquals("call-42",
                callMessage.getToolCalls().get(0).id());

        ToolResponseMessage resultMessage =
                (ToolResponseMessage) loaded.get(2);
        assertEquals("call-42",
                resultMessage.getResponses().get(0).id());
    }
    finally {
        repository.deleteByConversationId(id);
    }
}
```

**Đoạn này là phương thức bổ sung vào một lớp test/helper**, không phải một class Java độc lập. Gọi nó **chỉ khi yêu cầu sản phẩm bắt buộc repository hỗ trợ đầy đủ tool messages**. Với `JdbcChatMemoryRepository`, `MongoChatMemoryRepository` và `CassandraChatMemoryRepository` của Chat Memory API cũ, thất bại là **kết quả đặc trưng năng lực backend**, không phải lý do xóa assertion để “làm test xanh”.

### Không nhầm bảo toàn role với bảo toàn toàn bộ đối tượng

Một test chỉ so danh sách `[USER, ASSISTANT, TOOL]` có thể bỏ qua việc:

- Tool call bị mất `id`, `name`, `arguments` hoặc thứ tự khi một assistant yêu cầu nhiều công cụ.
- Tool response bị đổi ID, mất dữ liệu lỗi, media hoặc JSON.
- Timestamp/metadata khác nhau sau round-trip.
- Một `AssistantMessage` đa phương thức mất ảnh, âm thanh hoặc `MessagePart` provider-specific.
- Kết quả nhiều tool calls không còn đúng tương quan khi reload.

Hãy xác định trước **tập trường nghiệp vụ thực sự cần bảo toàn**. Metadata kỹ thuật do repository tự thêm, như timestamp nội bộ, có thể không byte-for-byte giống snapshot ban đầu; điều đó không nhất thiết là lỗi nếu hợp đồng chấp nhận và dữ liệu nghiệp vụ vẫn đúng.

## 9. Timestamp, thứ tự và TTL: các khác biệt khó thấy

Ngay cả khi hai repository đều trả danh sách `Message`, cách chúng lưu và sắp xếp có thể khác:

| Khía cạnh | Rủi ro khi đổi kho | Cách kiểm tra |
| --- | --- | --- |
| Thứ tự message | Sắp theo timestamp có thể không phân biệt đủ những message ghi gần cùng thời điểm; nếu không có thứ tự ổn định thì lượt đảo | Tạo nhiều message liên tiếp, đọc lại và so đúng thứ tự nguồn; test cả sau restart |
| Timestamp | Backend thêm metadata thời gian khi ghi, copy qua kho mới có thể mất thời gian gốc | Xác định trường timestamp nào là nguồn sự thật và cần migration |
| TTL | Redis/Mongo/Cassandra có TTL khác nhau, hết hạn tự động ngoài chính sách window | Dùng clock/test có kiểm soát và kiểm tra read sau TTL, phân biệt xóa có chủ đích |
| Giới hạn số message trả về | Redis có cấu hình `max-messages-per-conversation` và số conversation trả qua query | Test khi lượng message vượt giới hạn backend, không chỉ vượt `maxMessages` |
| Index/schema | Thiếu index, schema cũ hoặc version sai | Migration, query plan, smoke test, replay/cutover validation |
| SystemMessage | Thêm system mới, giữ hệ thống cũ hoặc cắt sai | Test cùng `MessageWindowChatMemory` và kiểm tra prompt sau advisor |

### JDBC: `sequence_id` và schema từ Spring AI 2.0

Theo tài liệu Spring AI 2.0+, `JdbcChatMemoryRepository` giữ thứ tự bằng cột **`sequence_id`** và có cột `timestamp`. Timestamp được bộc lộ trong metadata qua `JdbcChatMemoryRepository.CONVERSATION_TS` ở bản có hỗ trợ. Khi nâng ứng dụng/swap repository từ schema cũ:

1. Đọc upgrade notes của **phiên bản thực tế** và xác định schema hiện có.
2. Tạo migration Flyway/Liquibase cho cột/index theo hướng dẫn; không giả định ứng dụng sẽ tự nâng bảng production.
3. Nếu cấu hình `initialize-schema=never`, chắc chắn migration đã chạy; nếu `embedded` mặc định, chỉ embedded database được tự khởi tạo.
4. Kiểm tra thứ tự bằng một fixture nhiều message sau khi restart/triển khai trên nhiều pod.
5. Không dùng thao tác “sắp theo timestamp rồi bỏ `sequence_id`” như một phép thay thế vô điều kiện.

Ví dụ cấu hình JDBC:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

`initialize-schema: never` phù hợp nếu dự án **đã** dùng Flyway/Liquibase, không phải cách “tự sửa” lỗi không tìm thấy bảng. Cần biết database/schema/dialect mà ứng dụng đang kết nối.

### Redis, Mongo và Cassandra: chính sách hết hạn

- Redis có thể cấu hình `time-to-live`, `key-prefix`, index và các giới hạn truy xuất; cần Redis Stack có RedisJSON/query engine phù hợp.
- Mongo chỉ có TTL tác dụng khi **TTL index** đã được tạo/cấu hình; đặt thuộc tính TTL nhưng tắt `create-indices` có thể không tạo hiệu ứng mong muốn.
- Cassandra có cấu hình TTL ở tầng backend và time-series storage; dữ liệu có thể hết hạn trước khi ứng dụng yêu cầu khôi phục.

Chính sách `maxMessages` và thời hạn lưu **khác nhau**: một cửa sổ có thể chỉ giữ sáu message dù database chưa đến TTL; ngược lại TTL có thể xóa sạch một conversation dù `maxMessages` là 100. Cần test cả hai trường hợp.

## 10. Kiểm chứng hành vi qua ChatClient/Advisor

Contract trực tiếp với repository chỉ cho thấy **storage** đáp ứng API. Một bước cuối phải kiểm tra **luồng thực sự của ChatClient**:

```java
String conversationId = "smoke-" + UUID.randomUUID();
try {
    chatClient.prompt()
            .user("Marker thử nghiệm là JAVA-42.")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();

    List<Message> afterFirstTurn =
            chatMemory.get(conversationId);

    chatClient.prompt()
            .user("Marker thử nghiệm tôi vừa nói là gì?")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();

    List<Message> afterSecondTurn =
            chatMemory.get(conversationId);
}
finally {
    chatMemory.clear(conversationId);
}
```

**Lưu ý:** `UUID`, `List`, `Message`, `ChatMemory` đã được import/cung cấp ở ngữ cảnh lớp sử dụng; đây là đoạn minh họa trong test, không phải chương trình độc lập. Kiểm tra:

- Sau lượt một, có `UserMessage` và `AssistantMessage` hoàn chỉnh.
- Trước lượt hai, memory advisor **đọc đúng marker** từ repository mới.
- Prompt đi vào model lượt hai thật sự chứa lịch sử với **role**. Có thể dùng model giả hoặc custom advisor **ở sau memory advisor** để quan sát cấu trúc prompt trong test.
- Sau lượt hai, số lượng/role, thứ tự và nội dung trong repository đúng cùng `maxMessages`.
- Với ID mới, không có dữ liệu ID trước.

**Không chỉ khẳng định dựa trên câu trả lời LLM.** Mô hình có thể suy đoán đúng marker do ngẫu nhiên hoặc trả lời sai dù history đã nạp. Hãy kiểm tra cấu trúc prompt, dữ liệu repository và assertion có tính tất định.

Khi có `ToolCallingAdvisor`, phải chạy ít nhất một test **không có tool** và một test **có tool**. Memory advisor mặc định bên ngoài vòng tool thường chỉ cần repo lưu user/final assistant. Nếu cố chuyển memory advisor vào tool loop, dùng contract ở mục 8 để chứng minh repo lưu được tool transcript.

## 11. Kiểm tra đa instance, restart và khả năng phục hồi

Một test trong một JVM không phát hiện được tất cả khác biệt về độ bền:

```mermaid
flowchart TD
    U["User A + conversationId đúng quyền"] --> LB["Load balancer"]
    LB --> P1["Pod A: ChatClient + MemoryWindow"]
    LB --> P2["Pod B: ChatClient + MemoryWindow"]
    P1 --> DB[("Repository chung / persistent")]
    P2 --> DB
    DB --> B["Backup / monitoring / retention"]
```

Chạy các kịch bản sau trên môi trường thử:

| Tình huống | Thao tác | Tiêu chí chấp nhận |
| --- | --- | --- |
| Restart | Ghi hai lượt, restart app, đọc qua cùng ID | Lịch sử cần giữ vẫn có với backend bền vững |
| Nhiều pod | Ghi qua A, đọc qua B | Cùng danh sách message, cùng thứ tự |
| Failover | Dừng pod hoặc kết nối backend giữa lượt | Ứng dụng phân biệt lỗi chưa commit và đã commit, không tuyên bố lưu khi chưa xác nhận |
| Recovery | Khôi phục bản backup ở môi trường test | Đúng schema, ID, order và các trường bắt buộc |
| TTL | Chờ vượt TTL hoặc mô phỏng clock phù hợp | Hết hạn đúng policy và không lộ dữ liệu ở cache/index |
| Isolation | Hai tenant có câu hỏi gần giống và ID khác | Không có message người này trong prompt người kia |

Repository không tự xác thực người dùng. **Một `conversationId` của người khác, dù tồn tại trên JDBC, vẫn phải bị tầng API từ chối trước khi đọc.** Nếu đã đổi cách sinh ID trong lần chuyển, cần mapping/migration từ ID cũ sang ID mới để tránh ghép hoặc mất các cuộc hội thoại.

## 12. Cạnh tranh ghi: thay backend không tự giải quyết mất lượt

`MessageWindowChatMemory` thường thực hiện một chuỗi **đọc → thêm/cắt → lưu snapshot**. Hai request đồng thời vào cùng `conversationId` có thể xảy ra:

```text
T0: history = [U1, A1]
T1: Request R2 đọc [U1, A1]
T2: Request R3 đọc [U1, A1]
T3: R2 ghi [U1, A1, U2, A2]
T4: R3 ghi [U1, A1, U3, A3]
=> R2 có thể bị mất dù request trả lời thành công.
```

Ngay cả khi database dùng transaction cho từng `saveAll`, **tổng chuỗi đọc–sửa–ghi** do ChatMemory quản lý chưa chắc được bao trong cùng transaction/lock. Một repository trả dữ liệu “đúng contract” khi chạy tuần tự **chưa chắc** phù hợp với mức concurrency của ứng dụng.

Giải pháp thường dùng:

- **Mỗi conversation chỉ có một lượt đang xử lý:** tạo hàng đợi hoặc cơ chế tuần tự hóa theo memory key. Conversation khác vẫn chạy song song.
- **Version/optimistic locking:** backend có cột/version và xử lý xung đột, retry ở tầng orchestration; contract cũ không cung cấp CAS trực tiếp nên cần mở rộng ứng dụng.
- **Phân tán nhiều pod:** dùng cơ chế điều phối/queue hoặc distributed lock phù hợp; `synchronized` trong một JVM không ngăn pod khác ghi.
- **Idempotency:** gắn request ID để retry không tạo hai lượt, nhất là khi tool có side effect.
- **Thời điểm trả success:** phân biệt model đã phát answer với memory đã được commit; đo và phản hồi đúng khi ghi lỗi.

Thêm một integration test cho **hai request đồng thời cùng ID** và một test cho **hai ID khác nhau**. Test đồng thời có thể khó tái hiện nếu không dùng barrier/latch để ép hai request đọc cùng snapshot; không nên kết luận “không có race” chỉ vì chạy hai thread một lần thấy kết quả đúng.

## 13. Chuyển dữ liệu giữa hai repository an toàn

Thay một bean khi chạy trên database trống **không làm dữ liệu cũ tự xuất hiện**. Nếu user cần tiếp tục hội thoại qua deployment, phải có kế hoạch migration.

### Các bước đề xuất

1. **Inventory:** Liệt kê conversation IDs từ **conversation registry hoặc nguồn sự thật** có phân quyền. Không giả định mọi triển khai `ChatMemoryRepository` đều cung cấp API duyệt toàn bộ IDs.
2. **Khoanh phạm vi:** Quyết định migrate snapshot **đã bị window cắt** hay cần transcript toàn phần. Nếu cửa sổ cũ đã xóa message, không thể tự khôi phục từ repository cũ.
3. **Chốt policy:** Đóng băng `maxMessages`, advisor order, tokenizer assumptions, key format và các feature yêu cầu tool/media.
4. **Backup:** Sao lưu kho cũ; xác nhận khả năng restore. Dùng dữ liệu được phép và chỉ truy cập môi trường bảo vệ.
5. **Chọn phương thức copy:** Với cửa sổ bảo trì, tạm dừng ghi, đọc snapshot theo ID, ghi `saveAll` vào kho mới rồi kiểm tra lại.
6. **So sánh:** Kiểm tra số conversation, danh sách role/text/order, trường cần thiết, ID không bị trộn, TTL và tool message fidelity.
7. **Cutover:** Thay dependency injection/cấu hình để toàn bộ pod dùng **một** repository mới; chạy canary, theo dõi lỗi và p95 latency.
8. **Rollback:** Giữ kho cũ ở trạng thái có thể khôi phục. Nếu đã có lượt mới ghi vào kho mới, rollback phải có cơ chế **chuyển ngược những lượt sau cutover**; đổi cấu hình về kho cũ mà không đồng bộ có thể mất history.
9. **Retire:** Chỉ xóa dữ liệu/kho cũ sau khi đã qua thời hạn rollback và đáp ứng retention, backup, yêu cầu pháp lý.

```mermaid
flowchart LR
    A["Repository cũ"] --> S["Xuất snapshot theo ID có quyền"]
    S --> V["Kiểm tra role, order, metadata, tool types"]
    V --> N["Repository mới"]
    N --> P["Đọc lại / so sánh contract"]
    P -->|"PASS"| C["Canary -> Cutover"]
    P -->|"FAIL"| B["Dừng cutover, giữ kho cũ"]
```

**Không khuyến nghị bật dual-write tùy tiện** bằng cách gọi hai `saveAll` nối tiếp rồi coi là transaction phân tán. Một lần ghi có thể thành công và lần còn lại thất bại; hai message windows có thể cắt khác nhau khi ở trạng thái tạm thời không đồng bộ. Nếu cần zero-downtime, dùng outbox/change stream có thứ tự, watermark, retry idempotent và bước so sánh hậu kỳ trước khi đổi nguồn đọc.

### Pseudocode migration minh họa

```java
// Hai bean oldRepository/newRepository phải trỏ tới hai backend
// thử nghiệm hoặc môi trường migration đã được phê duyệt.
for (String id : authorizedConversationIds) {
    List<Message> source =
            oldRepository.findByConversationId(id);

    newRepository.saveAll(id, source);
    List<Message> restored =
            newRepository.findByConversationId(id);

    // Dùng hàm so sánh theo contract cần thiết (role, text,
    // order, metadata/tool/media). Không chỉ so số phần tử.
    verifyMigrationResult(id, source, restored);
}
```

`authorizedConversationIds` và `verifyMigrationResult` là **abstraction của ứng dụng**, không phải method tích hợp sẵn. Đối với một backend thiếu tool-message support, migration **phải fail có chủ đích** nếu nguồn có tool transcript cần giữ. Đừng bỏ những message không tương thích một cách im lặng rồi báo thành công.

## 14. Theo dõi hiệu năng, chi phí và hành vi thất bại

Việc thay InMemory bằng backend mạng làm xuất hiện độ trễ, pool connections, retry và chi phí khác. Dù API Java không đổi, latency của mỗi lượt có thể tăng vì memory advisor thường **đọc trước và ghi sau** lời gọi model.

| Chỉ số | Vì sao quan trọng | Cách đo |
| --- | --- | --- |
| `memoryReadP50/P95/P99` | Lịch sử được nạp trước khi model gọi | Timer quanh `ChatMemory.get` hoặc repository read |
| `memoryWriteP50/P95` | Ghi sau lượt có thể ảnh hưởng trải nghiệm và tính nhất quán | Timer quanh save, xác nhận commit |
| `memoryReadErrors` / `writeErrors` | Chat có thể trả answer nhưng memory chưa được lưu | Counter có phân loại timeout, connection, serialization |
| `conversationSize` | Quá nhiều message hoặc một message quá lớn | Số lượng message và ước lượng token; không log PII |
| `poolUtilization` | Nhiều pod có thể tạo áp lực lên JDBC/Redis/Neo4j pool | Driver/DB metrics, circuit breaker |
| `expiredConversations` | TTL khác policy có thể làm mất history | Thống kê theo backend và thời hạn thực |
| `duplicateOrLostTurns` | Race hoặc dual-write làm sai transcript | Kiểm tra request ID, version, event count |
| `promptTokens` | Cửa sổ giữ message nhưng không đảm bảo trần token | Usage từ provider, so với token budget |

**Chi phí:** JDBC có storage, backup, truy vấn; Redis có memory/TTL/index; Neo4j có node/relationship/index; model còn chịu input tokens khi nạp lại history. Chọn backend không chỉ theo latency thấp mà còn theo **độ bền, quyền riêng tư, khả năng khôi phục và semantics được kiểm chứng**.

**Bảo mật:** Mọi message có thể chứa dữ liệu cá nhân, thông tin công ty, token trong tool result hoặc nội dung được đưa vào prompt qua RAG. Đảm bảo encryption at rest/in transit, phân quyền DB, TTL/retention đúng yêu cầu và quy trình xóa. Không xuất raw transcript sang metrics hoặc đưa thông tin khách hàng vào dữ liệu fixture.

**Observability:** Một phép đo thành công nên có tên loại repository và phiên bản schema; không nên gắn `conversationId` thật làm label metrics vì cardinality cao và có thể lộ định danh. Có thể dùng correlation ID đã ẩn danh trong logs có quyền truy cập hạn chế.

## 15. Khi nên chuyển sang Session Memory thay vì đổi repository cũ?

Từ **Spring AI 2.1.0**, Spring AI khuyến nghị **Session Memory** cho ứng dụng mới. Nó dùng **event log append-only** và một **active view** dựng prompt, nên window/compaction không phải xóa dữ liệu gốc. Nhờ có sự kiện có cấu trúc và quản lý ranh giới lượt, Session Memory phù hợp hơn khi cần tool transcript và các luồng phức tạp.

| Mục tiêu | API cũ: Chat Memory | API mới: Session Memory |
| --- | --- | --- |
| Gắn vào `ChatClient` | `MessageChatMemoryAdvisor.builder(memory)` | `SessionAdvisors.builder(sessionService).build()` |
| Khóa hội thoại | `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` hoặc `SessionAdvisors.session(id)` |
| Chính sách cửa sổ | `MessageWindowChatMemory.maxMessages(n)` | Event filter/compaction trên active view |
| Ghi & đọc | `ChatMemory.add/get/clear` | `SessionService.appendMessage/getActiveMessages/delete` và event log |
| Backend bền vững | `JdbcChatMemoryRepository` (giới hạn tool) | `JdbcSessionRepository` (thiết kế lưu đủ tool messages) |
| Thay kho | Có thể giữ nguyên `ChatMemory` khi backend tương thích | Cần triển khai/config `SessionRepository` phù hợp |

Ví dụ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = chatClient.prompt()
        .user("Hãy tiếp tục buổi học Spring AI.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`chatModel`, `sessionService` và `sessionId` được cung cấp từ cấu hình/handler đã xác thực. Khi dùng `spring-ai-starter-model-session-jdbc`, `SessionService` được tự cấu hình trên `DataSource` tương thích. Chú ý:

- `JdbcSessionRepository` **không tự đọc** các dòng của bảng `SPRING_AI_CHAT_MEMORY` cũ. Đây là migration dữ liệu và mô hình riêng.
- `Session Memory` không tự bảo đảm quyền sở hữu ID, concurrency an toàn ở mọi điều kiện hoặc kết nối RAG/Vector Store; các contract nghiệp vụ vẫn phải kiểm tra.
- Hãy sử dụng đúng **`AbstractSessionRepositoryContractTests`** (nếu phát triển một Session Repository tùy chỉnh) và test bổ sung cho concurrency/ACL/tool, thay vì áp nguyên xi mọi kiểm tra `ChatMemoryRepository` cũ sang abstraction mới.

**Điểm quyết định:** Nếu yêu cầu chỉ là **thay InMemory bằng kho bền vững để giữ cặp USER/ASSISTANT gần nhất**, `ChatMemoryRepository` cũ có thể đáp ứng trước khi ứng dụng nâng cấp. Nếu yêu cầu là **log đủ mọi tool event, phục hồi xuyên phiên, JDBC bền vững và chính sách compaction theo turn**, nên đầu tư chuyển sang Session Memory thay vì hy vọng một database khác làm API cũ có đủ semantics.

## 16. Ma trận kiểm thử và checklist go/no-go

| ID | Test | Thực hiện với repository nguồn và đích | Mức ưu tiên |
| --- | --- | --- | --- |
| C01 | Empty ID trả danh sách rỗng | `findByConversationId` với ID mới | Bắt buộc |
| C02 | Round-trip text và role | `USER → ASSISTANT`, so text/role/order | Bắt buộc |
| C03 | Snapshot replacement | Ghi hai lần cùng ID, không nhân đôi | Bắt buộc |
| C04 | Isolation | Hai ID/tenant, đọc chéo không lẫn | Bắt buộc |
| C05 | Delete | Xóa một ID và kiểm tra ID khác không đổi | Bắt buộc |
| C06 | Message window | `maxMessages(4)`, thêm ba lượt, giữ hai lượt cuối | Bắt buộc |
| C07 | System messages | System mới thay system cũ, không mất chính sách | Bắt buộc nếu dùng system memory |
| C08 | Tool messages | Assistant tool-call + ToolResponse ID và arguments | Bắt buộc nếu memory trong tool loop |
| C09 | Metadata/media | Timestamp, media, ordered parts | Bắt buộc nếu nghiệp vụ cần |
| C10 | Restart/multi-pod | Ghi từ pod A, đọc qua pod B và sau restart | Bắt buộc với kho bền |
| C11 | TTL/retention | Hết hạn đúng thời gian, delete sạch | Bắt buộc nếu có retention |
| C12 | Same-ID concurrency | Ép hai request đọc cùng snapshot, kiểm tra không mất lượt | Bắt buộc ở ứng dụng nhiều request |
| C13 | Failover | DB tắt, network timeout, retry và phân biệt commit | Bắt buộc ở production |
| C14 | Advisor end-to-end | Model/probe thấy lịch sử đúng, không bị trùng | Bắt buộc |
| C15 | Schema/cutover | Migration, so sánh từng ID, rollback | Bắt buộc khi chuyển dữ liệu cũ |
| C16 | Security | Người dùng B không đọc/xóa ID của A | Bắt buộc |
| C17 | Load/cost | P95 memory I/O, số token, DB pool | Bắt buộc theo SLO |

### Bài tập 1 — Cùng contract trên hai backend

Chạy `RepositoryCompatibilityChecks.verifyBasicContract` và `WindowPolicyChecks.verify` với `InMemoryChatMemoryRepository`. Sau đó cấu hình một `JdbcChatMemoryRepository` ở database test, **không đổi** hai helper và so kết quả. Nếu có lỗi, ghi rõ nó thuộc API contract, schema, transaction hay data fixtures.

### Bài tập 2 — Chứng minh giới hạn tool messages

Tạo fixture gồm một `AssistantMessage` có tool call ID, `ToolResponseMessage` có cùng ID và assistant cuối. Ghi rồi đọc từ InMemory và JDBC Chat Memory cũ. So vai trò và structured metadata, giải thích vì sao ngoài tool loop ứng dụng vẫn có thể trả lời đúng dù JDBC không lưu tool messages.

### Bài tập 3 — Giữ nguyên policy, thay đổi TTL

Sử dụng cùng `MessageWindowChatMemory.maxMessages(8)` nhưng cấu hình TTL ngắn trên Redis test. Gửi một lượt, đọc ngay và đọc sau khi hết hạn. Giải thích vì sao TTL không phải là cửa sổ message và cần quy định thời hạn lưu riêng.

### Bài tập 4 — Phát hiện lost update

Mô phỏng hai request đồng thời cùng ID. Sử dụng barrier để điều phối thời điểm đọc trước khi ghi; kiểm tra rằng snapshot cuối có đầy đủ cả hai lượt hoặc phát hiện xung đột theo policy. Đề xuất queue theo conversation hoặc optimistic versioning; đừng coi việc test thỉnh thoảng xanh là bằng chứng không có race.

### Bài tập 5 — Lập kế hoạch cutover và rollback

Giả sử hệ thống có 50.000 conversation, cần chuyển từ InMemory/Redis sang PostgreSQL JDBC và không được lẫn dữ liệu giữa hai tenant. Viết checklist inventory, tạo snapshot, giới hạn thời gian dừng ghi, schema migration, so đối chiếu, canary, rollback và các chỉ số tối thiểu để đưa quyết định go/no-go.

### Checklist cuối cùng

- [ ] `ChatMemory`, `maxMessages`, system policy và advisor order không bị thay đổi ngầm khi đổi backend.
- [ ] Repository mới đạt toàn bộ **contract bắt buộc** cho loại message mà sản phẩm dùng.
- [ ] Kiểm tra rõ backend có/không lưu tool calls, tool responses, media và metadata.
- [ ] `conversationId` được server phân quyền, không dùng một ID mặc định chung.
- [ ] Schema, sequence, timestamp và TTL đã được xác minh trên database thực.
- [ ] Có test đa pod, restart, concurrent same-ID, failover và latency.
- [ ] Dữ liệu cũ đã được copy, đối chiếu, backup và có kế hoạch rollback nhất quán.
- [ ] Không tuyên bố tương thích chỉ vì code compile hoặc LLM trả lời hợp lý.
- [ ] Đã xem xét hướng **Session Memory** khi yêu cầu vượt năng lực Chat Memory cũ.

## 17. Kết luận và tài liệu tham khảo

**Cùng một `MessageWindowChatMemory` không bảo đảm mọi `ChatMemoryRepository` có hành vi hoàn toàn như nhau.** Để thay kho an toàn, phải giữ chính sách cố định và kiểm chứng độc lập **hợp đồng snapshot theo ID, role/thứ tự, cắt cửa sổ, loại message, TTL, độ bền và khả năng cập nhật đồng thời**. Sự khác biệt đáng chú ý nhất nằm ở việc nhiều repository cũ không lưu đầy đủ tool messages, trong khi những vấn đề như schema, TTL và race có thể chỉ lộ ra sau deployment. Một bộ test dùng lại, migration có đối chiếu và chính sách rollback rõ ràng là cách quyết định **go/no-go** có căn cứ.

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, window eviction, conversation ID, repository và migration.
- [Spring AI — Chat Memory Repositories](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): InMemory/JDBC/Cassandra/Neo4j/MongoDB/Redis, thứ tự, schema, TTL và khả năng lưu tool messages. Đối chiếu bản 2.1.0 ổn định khi dùng trong dự án.
- [Spring AI — Tool Calling Loop](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/loop.html): order memory/tool, những message được lưu mặc định và backend compatibility.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): sự khác nhau giữa Chat Memory và Session event log, các bước API chuyển đổi.
- [Spring AI — Spring AI 2.1.0 Release](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): ghi chú về Session Memory và deprecation của Chat Memory.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): `sequence_id` JDBC và thay đổi API khi nâng phiên bản.
