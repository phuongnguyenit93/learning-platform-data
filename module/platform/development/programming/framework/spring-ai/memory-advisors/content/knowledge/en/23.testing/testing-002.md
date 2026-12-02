# Kiểm thử giới hạn cửa sổ và bảo toàn thông điệp hệ thống

> **Chương:** Kiểm thử  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Ngữ cảnh:** Xây dựng bộ nhớ ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor của `ChatClient` trong Spring AI; kiểm soát độ dài lịch sử, thứ tự/role, quyền riêng tư, chi phí và tính nhất quán.  
> **Phiên bản ví dụ:** Spring AI **2.0.x**, Java **17+**, JUnit Jupiter 5. Các ví dụ ở tầng `ChatMemory` không cần tài khoản LLM, API key hoặc gọi model thật. Lưu ý API memory truyền thống thay đổi trên Spring AI 2.1.x ở mục 18.

## 1. Tình huống: trợ giảng quên sai, giữ nhầm hoặc đánh mất chỉ dẫn

Một trợ giảng Java có các lượt:

```text
SYSTEM    "Trả lời bằng tiếng Việt và không lộ thông tin riêng tư."
USER      "Giải thích lớp Java."
ASSISTANT "Lớp là khuôn mẫu tạo đối tượng..."
USER      "Giải thích interface."
ASSISTANT "Interface định nghĩa hợp đồng..."
USER      "Còn ChatMemory thì sao?"
ASSISTANT "ChatMemory giữ ngữ cảnh hội thoại..."
```

Ứng dụng dùng `MessageWindowChatMemory.builder().maxMessages(5)`. Nếu repository cứ **append** dữ liệu thay vì thay snapshot, lịch sử không bao giờ bị giới hạn đúng. Nếu thuật toán chỉ lấy **5 phần tử cuối** không xét ranh giới lượt, prompt có thể bắt đầu bằng một `ASSISTANT` mà thiếu câu hỏi tương ứng. Nếu vô tình loại `SystemMessage`, trợ lý có thể mất những chỉ dẫn định dạng được lưu trong memory.

Vì vậy không nên kiểm thử bằng câu hỏi “model có trả lời bằng tiếng Việt không?”; câu trả lời của model có thể ngẫu nhiên hoặc đúng vì nguồn prompt khác. Phải kiểm tra **danh sách `Message` thực tế** mà memory trả về và snapshot repository lưu.

**Mục tiêu của bài:** viết bộ kiểm thử có thể lặp lại nhằm xác nhận:

1. Cửa sổ giới hạn số **message**, không phải số lượt hay số token.
2. Khi vượt ngưỡng, memory loại **lượt cũ đầy đủ**; không giữ một `AssistantMessage` lẻ bị mất `UserMessage` mở đầu.
3. `SystemMessage` được ưu tiên giữ qua eviction, nhưng **system mới thay thế system cũ**.
4. Thứ tự message và role không bị đảo qua `ChatMemoryRepository`.
5. Các conversation độc lập, `clear` có đúng phạm vi và dữ liệu không xuất hiện lại do concurrency/retry.
6. Biết khi nào dùng unit test thuần Java, khi nào phải dùng integration test có `ChatClient`/database/streaming.

## 2. Các API liên quan và hợp đồng cần nắm

Spring AI 2.0.x dùng:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
```

Tạo memory phục vụ test:

```java
ChatMemoryRepository repository = new InMemoryChatMemoryRepository();
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(5)
        .build();

String conversationId = "test-conversation-001";
memory.add(conversationId, List.of(
        new SystemMessage("Trả lời bằng tiếng Việt."),
        new UserMessage("U1"),
        new AssistantMessage("A1")));

List<Message> current = memory.get(conversationId);
```

### 2.1. Ba lớp trách nhiệm không được đánh đồng

| Lớp | Hợp đồng | Điều cần kiểm thử |
| --- | --- | --- |
| `MessageWindowChatMemory` | Nối message, giữ system, giới hạn cửa sổ và eviction theo lượt | Số lượng, role, thứ tự, tính nguyên vẹn của lượt |
| `ChatMemoryRepository` | Đọc/ghi snapshot theo conversation ID | `saveAll` **thay toàn bộ**, không append; đọc cũ → mới |
| `MessageChatMemoryAdvisor` | Lấy memory vào prompt, thêm USER và final ASSISTANT trong `ChatClient` | Đúng ID, không mất system, không ghi trùng/chia chunk |

`ChatMemory` không phải toàn bộ **chat history**. Khi `MessageWindowChatMemory` loại một lượt khỏi ngữ cảnh, điều đó **không có nghĩa** sự kiện đã biến mất khỏi history DB hoặc ký ức semantic ở `VectorStore`.

### 2.2. Những quy tắc chính của MessageWindowChatMemory

Theo tài liệu/Javadoc Spring AI:

- `maxMessages` mặc định là **20** và phải lớn hơn **0**; thông điệp dùng trong các ví dụ có thể tự đặt bằng `maxMessages(N)`.
- `SystemMessage` được ưu tiên giữ khi cần eviction các message thông thường.
- Khi thêm một `SystemMessage` **mới**, những `SystemMessage` cũ bị loại; lời chỉ dẫn hệ thống mới thay thế cũ trong memory.
- Một *turn* bắt đầu ở `UserMessage` và gồm các phản hồi ASSISTANT/tool liên quan tới trước `UserMessage` kế tiếp.
- Nếu điểm cắt để đạt giới hạn rơi vào giữa lượt, memory **dịch điểm cắt về `USER` kế tiếp**, bỏ trọn phần lượt cũ. Vì vậy kết quả có thể chứa **ít hơn N message**.
- `get(id)` trả những message hiện có của đúng ID; `clear(id)` xóa memory của ID đó qua repository.

```mermaid
flowchart TD
    ADD["ChatMemory.add(id, newMessages)"] --> READ["Repository.findByConversationId(id)"]
    READ --> SYS["Xử lý SystemMessage mới/cũ"]
    SYS --> MERGE["Gộp memory cũ + newMessages"]
    MERGE --> LIMIT{"Vượt maxMessages?"}
    LIMIT -->|Không| SAVE["Repository.saveAll(id, snapshot)"]
    LIMIT -->|Có| CUT["Giữ SYSTEM, cắt các non-system<br/>tới ranh giới USER hợp lệ"]
    CUT --> SAVE
    SAVE --> GET["get(id) trả snapshot theo thứ tự"]
```

**Quan trọng:** hệ thống không nhất thiết cắt đúng \(N\) phần tử cuối. Quy tắc ranh giới lượt và bảo toàn SYSTEM là điều phải xác nhận bằng test, thay vì chỉ assert `size() == maxMessages`.

## 3. Ma trận ví dụ trước khi viết test

Ký hiệu `S` là `SystemMessage`, `U1`/`A1` là một cặp USER/ASSISTANT, `U2`/`A2` là cặp tiếp theo. Những danh sách bên dưới viết từ **cũ nhất đến mới nhất**:

| Giới hạn | Dữ liệu nạp vào | Snapshot đúng theo quy tắc | Lý do |
| ---: | --- | --- | --- |
| 4 | `[U1,A1,U2,A2]` | `[U1,A1,U2,A2]` | Đúng giới hạn, không eviction |
| 4 | `[U1,A1,U2,A2,U3]` | `[U2,A2,U3]` | Điểm cắt rơi ở A1; bỏ cả U1/A1 |
| 4 | `[U1,A1,U2,A2,U3,A3]` | `[U2,A2,U3,A3]` | Giữ hai lượt hoàn chỉnh |
| 4 | `[S,U1,A1,U2,A2]` | `[S,U2,A2]` | Giữ SYSTEM; bỏ cả U1/A1, còn 3 message |
| 5 | `[S,U1,A1,U2,A2]` | `[S,U1,A1,U2,A2]` | Vừa bằng giới hạn |
| 5 | `[S,U1,A1,U2,A2,U3,A3]` | `[S,U2,A2,U3,A3]` | Giữ hai lượt cuối cùng và SYSTEM |
| 2 | `[S,U1,A1]` | `[S]` | Không đủ chỗ cho một lượt hai message và SYSTEM |
| 3 | `[S,U1,A1]` | `[S,U1,A1]` | Có đủ chỗ cho một lượt và SYSTEM |

**Không phải mọi row là “lấy N message gần nhất”.** Chẳng hạn `maxMessages=4` với `[S,U1,A1,U2,A2]` chỉ trả **3** message, không phải 4, để không để lại `A1` mồ côi.

### 3.1. Nhầm lẫn phổ biến: số lượt, số message và số token

```text
1 lượt đơn giản:  USER + ASSISTANT = 2 messages.
1 lượt có tool: USER + ASSISTANT(tool call) + TOOL + ASSISTANT = 4 messages.
1 SYSTEM:      1 message; được ưu tiên giữ.
```

`maxMessages(6)` không có nghĩa “6 lượt hỏi đáp”. Cũng không có nghĩa “6.000 token”: một `SystemMessage` rất dài có thể vượt ngân sách token dù số lượng message vẫn nhỏ. Nếu sản phẩm đòi giới hạn token thực tế, bổ sung token counting/compaction/budget ở tầng prompt, không suy từ số `Message`.

## 4. Chuẩn bị project test và test fixture

Với một dự án Spring Boot đã quản lý dependency bằng Spring AI BOM phù hợp bản 2.0.x, có thể dùng thư viện model chứa `MessageWindowChatMemory` và bộ test JUnit từ Spring Boot.

**Maven — các dependency chính (ví dụ):**

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-model</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

**Gradle — nếu dùng Gradle thay Maven:**

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-model'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Phải import Spring AI BOM **tương thích** với Spring Boot version thực tế của dự án (không trộn nhiều phiên bản thư viện để chữa lỗi import). Các test `ChatMemory` sau đây chỉ dùng repository RAM, nên **không cần** OpenAI starter/API key.

Tạo helper để mỗi test có **memory và repository mới** (tránh nhiễu từ các test chạy trước):

```java
package com.example.learning.memory;

import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;

final class MemoryFixtures {

    private MemoryFixtures() {}

    record Setup(ChatMemory memory, ChatMemoryRepository repository) {}

    static Setup create(int capacity) {
        ChatMemoryRepository repo = new InMemoryChatMemoryRepository();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repo)
                .maxMessages(capacity)
                .build();
        return new Setup(memory, repo);
    }

    static List<String> texts(List<Message> messages) {
        return messages.stream().map(Message::getText).toList();
    }
}
```

Không sử dụng `@TestInstance(PER_CLASS)` hoặc singleton repository chia sẻ giữa các testcase nếu chúng có thể chạy song song. Nếu phải tái sử dụng backend persistent, mỗi test nên dùng namespace/conversation ID riêng và cleanup trong `finally`.

## 5. JUnit: kiểm tra đúng ngưỡng và ranh giới lượt

Test đầu tiên không cần mô hình thật. Tất cả assertions dựa vào danh sách `Message` của `memory.get`.

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class MessageWindowBoundaryTest {

    @Test
    void exactlyAtLimitDoesNotEvict() {
        var f = MemoryFixtures.create(4);
        String id = "boundary-exact";

        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1"),
                new UserMessage("U2"), new AssistantMessage("A2")));

        assertEquals(List.of("U1", "A1", "U2", "A2"),
                texts(f.memory().get(id)));
        assertEquals(4, f.memory().get(id).size());
    }

    @Test
    void crossingLimitWithUserMessageDoesNotLeaveOrphanAssistant() {
        var f = MemoryFixtures.create(4);
        String id = "boundary-plus-one";

        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1"),
                new UserMessage("U2"), new AssistantMessage("A2")));
        f.memory().add(id, List.of(new UserMessage("U3")));

        // Không giữ [A1,U2,A2,U3], vì A1 mất USER mở đầu.
        assertEquals(List.of("U2", "A2", "U3"),
                texts(f.memory().get(id)));
        assertEquals(MessageType.USER,
                f.memory().get(id).get(0).getMessageType());
    }

    @Test
    void whenAssistantArrivesTheWindowHasCompleteTurns() {
        var f = MemoryFixtures.create(4);
        String id = "boundary-complete";

        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1"),
                new UserMessage("U2"), new AssistantMessage("A2")));
        f.memory().add(id, List.of(
                new UserMessage("U3"), new AssistantMessage("A3")));

        List<Message> result = f.memory().get(id);
        assertEquals(List.of("U2", "A2", "U3", "A3"), texts(result));
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                result.stream().map(Message::getMessageType).toList());
    }
}
```

**Vì sao test đầu tiên chưa đủ?** Nó chỉ xác nhận `size == N` tại một thời điểm. Một implementation sai kiểu “lấy N message cuối” vẫn có thể vượt qua test đó. Hai test sau kiểm chứng **nội dung nào còn**, role nào mở đầu và thứ tự đúng.

### 5.1. Nên assert bằng cả text và MessageType

Chỉ so nội dung text có thể không bắt được serializer biến một `AssistantMessage` thành `UserMessage`. Chỉ so size cũng không phát hiện việc đảo lịch sử. Vì vậy những phép kiểm quan trọng cần assert:

```java
List<Message> actual = f.memory().get(id);

assertEquals(expectedTexts,
        actual.stream().map(Message::getText).toList());
assertEquals(expectedRoles,
        actual.stream().map(Message::getMessageType).toList());
```

`expectedTexts` và `expectedRoles` là dữ liệu fixture đã chuẩn bị trong test, **không phải biến Spring AI tự cấp**. Nếu hệ thống dùng tool/media, test thêm các field có cấu trúc; chỉ `getText()` sẽ không bao phủ toàn bộ payload.

## 6. JUnit: bảo toàn SYSTEM khi eviction

Kiểm thử riêng `SystemMessage` vì đây là nội dung cần được giữ ưu tiên theo contract `MessageWindowChatMemory`.

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class SystemMessageRetentionTest {

    @Test
    void systemMessageSurvivesEvictionOfWholeOldTurn() {
        var f = MemoryFixtures.create(4);
        String id = "system-window";
        f.memory().add(id, List.of(
                new SystemMessage("Chỉ trả lời tiếng Việt"),
                new UserMessage("U1"), new AssistantMessage("A1")));

        f.memory().add(id, List.of(
                new UserMessage("U2"), new AssistantMessage("A2")));

        List<Message> result = f.memory().get(id);
        assertEquals(List.of(
                "Chỉ trả lời tiếng Việt", "U2", "A2"), texts(result));
        assertEquals(MessageType.SYSTEM,
                result.get(0).getMessageType());
        assertEquals(MessageType.USER,
                result.get(1).getMessageType());
        assertEquals(MessageType.ASSISTANT,
                result.get(2).getMessageType());

        // Cửa sổ còn 3 message, không bắt buộc vừa đủ 4.
        assertEquals(3, result.size());
    }

    @Test
    void newSystemMessageReplacesOlderSystemMessage() {
        var f = MemoryFixtures.create(10);
        String id = "system-revision";

        f.memory().add(id, List.of(
                new SystemMessage("Chính sách cũ"),
                new UserMessage("U1"), new AssistantMessage("A1")));
        f.memory().add(id, List.of(
                new SystemMessage("Chính sách mới")));

        List<Message> actual = f.memory().get(id);
        assertEquals(1, actual.stream()
                .filter(SystemMessage.class::isInstance).count());
        assertFalse(texts(actual).contains("Chính sách cũ"));
        assertTrue(texts(actual).contains("Chính sách mới"));
        assertEquals(List.of("U1", "A1", "Chính sách mới"),
                texts(actual));
    }

    @Test
    void verySmallWindowCanKeepOnlySystemMessage() {
        var f = MemoryFixtures.create(2);
        String id = "system-priority";
        f.memory().add(id, List.of(
                new SystemMessage("S"),
                new UserMessage("U1"),
                new AssistantMessage("A1")));

        assertEquals(List.of("S"), texts(f.memory().get(id)));
        assertEquals(MessageType.SYSTEM,
                f.memory().get(id).get(0).getMessageType());
    }

    @Test
    void windowThatFitsSystemAndOneTurnKeepsAllThreeMessages() {
        var f = MemoryFixtures.create(3);
        String id = "system-and-turn";
        f.memory().add(id, List.of(
                new SystemMessage("S"),
                new UserMessage("U1"),
                new AssistantMessage("A1")));

        assertEquals(List.of("S", "U1", "A1"),
                texts(f.memory().get(id)));
    }
}
```

### 6.1. Hai điều tinh tế cần test bằng version đã khóa

**Thứ tự của SYSTEM:** nếu thêm system **sau** một số lượt, Spring AI không bảo đảm tự chuyển system mới lên **đầu** danh sách memory. Trong ví dụ `newSystemMessageReplacesOlderSystemMessage`, các message USER/ASSISTANT cũ không bị tự xóa, và SYSTEM mới được thêm vào vị trí phát sinh sau cùng. Vì vậy đừng viết test “SYSTEM phải ở index 0” cho **mọi** kịch bản. Thay vào đó assert **đúng system còn tồn tại**, **system cũ biến mất** và **thứ tự các message còn lại không bị phá**.

**Nhiều SYSTEM trong một batch:** hành vi giữ ưu tiên cho `SystemMessage` có thể khiến số system bất thường chiếm hết cửa sổ, thậm chí làm một số giả định `size <= N` thiếu chính xác nếu ứng dụng cố đưa nhiều system độc lập cùng lúc. Trong ứng dụng trợ giảng thông thường, nên duy trì **một policy system hiện hành** và test riêng những kịch bản dữ liệu legacy/migration có nhiều system. Không áp dụng bừa invariant giới hạn cho dữ liệu malformed.

### 6.2. “Giữ SYSTEM” không có nghĩa là lưu SYSTEM vĩnh viễn

Một `SystemMessage` **mới** có thể thay thế system cũ — đó là chính sách hợp lệ của `MessageWindowChatMemory`. Việc bảo toàn system được hiểu là **không tùy tiện eviction system hiện hành chỉ vì số lượng message tăng**, chứ không phải mọi chỉ dẫn system từng xuất hiện đều tồn tại mãi.

Đặc biệt, `SystemMessage` trong prompt `ChatClient.defaultSystem(...)` và `SystemMessage` đã được lưu trong `ChatMemory` là hai đường dữ liệu khác nhau. Khi kiểm thử tính bảo toàn ở **repository**, cần thực sự thêm `SystemMessage` vào `memory.add` hoặc xác nhận một Advisor đã lưu nó; không chỉ dựa trên việc ChatClient có default system template.

## 7. Parameterized test: nhiều giá trị giới hạn

Thử một hoặc hai cấu hình cố định dễ bỏ sót lỗi *off-by-one*. Với JUnit 5, có thể chạy cùng một test trên các capacity nhỏ, lẻ và chẵn.

```java
package com.example.learning.memory;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class MessageWindowParameterizedTest {

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 3, 4, 5, 6, 7, 10})
    void neverKeepsOrphanAssistantWhenAddingCompleteSimpleTurns(
            int capacity) {

        var f = MemoryFixtures.create(capacity);
        String id = "capacity-" + capacity;

        for (int turn = 1; turn <= 30; turn++) {
            f.memory().add(id, List.of(
                    new UserMessage("U" + turn),
                    new AssistantMessage("A" + turn)));
        }

        List<Message> result = f.memory().get(id);
        assertTrue(result.size() <= capacity);
        assertEquals(0, result.size() % 2,
                "Complete 2-message turns must have even length");

        for (int i = 0; i < result.size(); i += 2) {
            assertEquals(MessageType.USER,
                    result.get(i).getMessageType());
            assertEquals(MessageType.ASSISTANT,
                    result.get(i + 1).getMessageType());
        }

        if (capacity >= 2) {
            assertEquals("A30",
                    result.get(result.size() - 1).getText());
        }
    }
}
```

Khi capacity = **1**, một lượt USER+ASSISTANT có hai message nên có thể bị loại hoàn toàn để không giữ ASSISTANT mồ côi. Vì vậy không bắt buộc `get(id)` khác rỗng. Khi capacity lớn hơn, số message có thể **ít hơn** capacity lẻ do không cắt giữa lượt.

### 7.1. Property-based test hữu ích hơn test vài giá trị

Nếu dự án dùng jqwik/QuickTheories, sinh những chuỗi lượt hợp lệ:

```text
SYSTEM?
(USER ASSISTANT)+
và đôi khi USER cuối đang chờ ASSISTANT
```

Kiểm tra property:

- Từng non-system message còn lại duy trì thứ tự tương đối của input.
- Khi đã cắt, phần non-system được giữ bắt đầu tại `USER`, không phải `ASSISTANT` hoặc `TOOL`.
- Không có hai conversation bị trộn.
- System hiện hành không bị mất chỉ vì eviction; system mới loại system cũ theo hợp đồng.
- Với test chỉ có các lượt USER+ASSISTANT, `result.size() <= N` và không có ASSISTANT lẻ đầu danh sách.
- Sau `clear(id)`, `get(id)` không còn những message của ID đó.

Khi có tool call, cần **generator tạo lượt có cấu trúc**, không sinh role ngẫu nhiên rồi bắt thuật toán khôi phục những lượt vốn đã sai ngay từ input.

## 8. Kiểm thử repository: snapshot phải bị thay thế

`MessageWindowChatMemory` chỉ tính toán danh sách cần giữ rồi gọi `ChatMemoryRepository.saveAll(id, processedMessages)`. Nếu repository hiểu `saveAll` là **append**, cửa sổ có thể phình vô hạn dù thuật toán eviction đúng.

Ví dụ:

```text
Before:  [U1, A1, U2, A2]
Add:     [U3, A3]
Desired: [U2, A2, U3, A3]

saveAll đúng (replace):
  repository = [U2, A2, U3, A3]

saveAll sai (append):
  repository = [U1, A1, U2, A2, U2, A2, U3, A3]
```

### 8.1. Test kết quả trong repository, không chỉ qua wrapper memory

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

class RepositorySnapshotTest {

    @Test
    void repositoryContainsExactlyTheProcessedWindow() {
        var f = MemoryFixtures.create(4);
        String id = "repository-window";
        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1")));
        f.memory().add(id, List.of(
                new UserMessage("U2"), new AssistantMessage("A2")));
        f.memory().add(id, List.of(
                new UserMessage("U3"), new AssistantMessage("A3")));

        assertEquals(List.of("U2", "A2", "U3", "A3"),
                texts(f.repository().findByConversationId(id)));
        assertEquals(texts(f.memory().get(id)),
                texts(f.repository().findByConversationId(id)));
        assertEquals(4,
                f.repository().findByConversationId(id).size());
    }

    @Test
    void saveAllDirectlyReplacesInsteadOfAppending() {
        var f = MemoryFixtures.create(4);
        String id = "repository-direct";
        f.repository().saveAll(id, List.of(
                new UserMessage("old"),
                new AssistantMessage("old-answer")));
        f.repository().saveAll(id, List.of(
                new UserMessage("new")));

        assertEquals(List.of("new"),
                texts(f.repository().findByConversationId(id)));
    }
}
```

**Test `saveAllDirectlyReplacesInsteadOfAppending` là kiểm thử contract repository**, không phải test eviction; nó bắt được một adapter lưu trữ sai ngay cả khi test cửa sổ ngắn chưa bộc lộ.

### 8.2. Test lỗi đảo thứ tự từ SQL/NoSQL

Với repository persistent, gọi `saveAll` với:

```text
S, U1, A1, U2, A2
```

Sau đó tạo **repository instance mới** trỏ tới cùng database và đọc lại. Assert:

```java
assertEquals(List.of("S", "U1", "A1", "U2", "A2"),
        texts(reloadedRepository.findByConversationId(id)));
```

`reloadedRepository` được tạo bằng factory test cho backend thật. Với JDBC, cần bảo đảm `ORDER BY sequence_id ASC` theo schema Spring AI phiên bản đã dùng; chỉ `ORDER BY timestamp` có thể không phân biệt các message ghi cùng mốc. Với Mongo/Redis, kiểm tra thứ tự oldest-to-newest và serializer khi reload.

## 9. Kiểm thử cách ly conversation và clear đúng phạm vi

`ChatMemory` sử dụng `conversationId` để tìm dữ liệu, không tự có cơ chế xác thực owner. Hai conversation có ID khác nhau phải giữ memory riêng trong cùng repository.

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ConversationIsolationTest {

    @Test
    void oneConversationEvictsAndClearsWithoutChangingAnother() {
        var f = MemoryFixtures.create(4);
        String a = "tenant-A:conversation-A";
        String b = "tenant-B:conversation-B";

        f.memory().add(a, List.of(
                new SystemMessage("Policy A"),
                new UserMessage("UA1"), new AssistantMessage("AA1")));
        f.memory().add(b, List.of(
                new SystemMessage("Policy B"),
                new UserMessage("UB1"), new AssistantMessage("AB1")));

        f.memory().add(a, List.of(
                new UserMessage("UA2"), new AssistantMessage("AA2")));

        assertEquals(List.of("Policy A", "UA2", "AA2"),
                texts(f.memory().get(a)));
        assertEquals(List.of("Policy B", "UB1", "AB1"),
                texts(f.memory().get(b)));

        f.memory().clear(a);

        assertTrue(f.memory().get(a).isEmpty());
        assertTrue(f.repository().findByConversationId(a).isEmpty());
        assertEquals(List.of("Policy B", "UB1", "AB1"),
                texts(f.memory().get(b)));
    }

    @Test
    void aNewConversationStartsEmpty() {
        var f = MemoryFixtures.create(5);
        assertTrue(f.memory().get("not-created-yet").isEmpty());
    }
}
```

**Giới hạn của test:** dùng hai chuỗi ID khác nhau đã được chọn sẵn, nên test chứng minh **phân vùng theo khóa** của repository, không chứng minh hệ thống đã **xác thực người dùng**. Production phải tạo canonical ID riêng theo tenant/user/thread và kiểm tra quyền tại API/service trước `ChatClient`. Nếu hai user dùng chung literal ID `"default"`, bộ nhớ có nguy cơ bị trộn dù tất cả test ở đây đều pass.

`clear(id)` xóa memory tại repository tương ứng, **không tự xóa full chat history hay vector documents** do `VectorStoreChatMemoryAdvisor` tạo. Khi yêu cầu xóa dữ liệu cá nhân, cần test workflow nhiều kho riêng, không lấy `memory.get(id).isEmpty()` làm bằng chứng toàn hệ thống đã sạch.

## 10. Kiểm thử validation và đầu vào bất thường

Những test này giúp ngăn việc tạo cửa sổ không hợp lệ, dùng ID rỗng hoặc chèn phần tử null:

```java
package com.example.learning.memory;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class MessageWindowValidationTest {

    @Test
    void zeroOrNegativeWindowSizeIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> MessageWindowChatMemory.builder()
                        .maxMessages(0).build());
        assertThrows(IllegalArgumentException.class,
                () -> MessageWindowChatMemory.builder()
                        .maxMessages(-1).build());
    }

    @Test
    void blankConversationIdIsRejected() {
        ChatMemory memory = MemoryFixtures.create(4).memory();
        assertThrows(IllegalArgumentException.class,
                () -> memory.get(""));
        assertThrows(IllegalArgumentException.class,
                () -> memory.clear(" "));
        assertThrows(IllegalArgumentException.class,
                () -> memory.add(null, List.of(
                        new UserMessage("U1"))));
    }

    @Test
    void nullListsAndNullElementsAreRejected() {
        ChatMemory memory = MemoryFixtures.create(4).memory();

        assertThrows(IllegalArgumentException.class,
                () -> memory.add("c", (List<Message>) null));

        List<Message> malformed = new ArrayList<>();
        malformed.add(new UserMessage("Valid"));
        malformed.add(null);
        assertThrows(IllegalArgumentException.class,
                () -> memory.add("c", malformed));
    }
}
```

Đây là test cho hành vi input validation của `MessageWindowChatMemory` trên nhánh 2.0.x, không phải một schema validation hay security filter ở phía HTTP. Một ID hợp lệ theo Java vẫn có thể là ID **không thuộc user đang đăng nhập**; cần kiểm tra authorization riêng.

### 10.1. Dữ liệu malformed được nạp từ repository

Với `ChatMemoryRepository` tự viết, các kết quả như `null`, message không hợp lệ hoặc thứ tự bị đảo có thể khiến memory hoạt động sai dù `MessageWindowChatMemory` được cấu hình đúng. Nên có test adapter:

- `findByConversationId(id)` với ID chưa tồn tại trả `List.of()`, không `null`.
- `saveAll(id, list)` phải **replace**, không append.
- Danh sách trả về theo thứ tự **oldest-to-newest**; nếu query SQL không có `ORDER BY`, điều này không được đảm bảo.
- Các role và metadata cần dùng được bảo toàn sau serialize–deserialize.
- Nếu backend không hỗ trợ tool messages/media, test phải xác nhận giới hạn hoặc fail rõ ràng, không khẳng định round-trip đầy đủ.

## 11. Kiểm thử SYSTEM qua nhiều vòng eviction

Một test mạnh hơn chỉ thêm đúng một `SystemMessage` rồi tạo hàng chục lượt, bảo đảm chỉ dẫn system hiện hành không biến mất khi cửa sổ trượt liên tục.

```java
package com.example.learning.memory;

import static com.example.learning.memory.MemoryFixtures.texts;
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class LongRunningSystemRetentionTest {

    @Test
    void currentSystemPolicyRemainsAfterTwentyTurns() {
        var f = MemoryFixtures.create(5);
        String id = "repeated-window";

        f.memory().add(id, List.of(
                new SystemMessage("Luôn trả lời bằng tiếng Việt.")));

        for (int turn = 1; turn <= 20; turn++) {
            f.memory().add(id, List.of(
                    new UserMessage("U" + turn),
                    new AssistantMessage("A" + turn)));
        }

        List<Message> result = f.memory().get(id);
        assertEquals(List.of(
                "Luôn trả lời bằng tiếng Việt.",
                "U19", "A19", "U20", "A20"), texts(result));
        assertEquals(MessageType.SYSTEM,
                result.get(0).getMessageType());
        assertEquals(1, result.stream()
                .filter(SystemMessage.class::isInstance).count());
    }

    @Test
    void replacingPolicyDoesNotReintroduceOldSystemMessages() {
        var f = MemoryFixtures.create(5);
        String id = "policy-change";

        f.memory().add(id, List.of(
                new SystemMessage("Policy v1")));
        f.memory().add(id, List.of(
                new UserMessage("U1"), new AssistantMessage("A1")));
        f.memory().add(id, List.of(
                new SystemMessage("Policy v2")));

        for (int turn = 2; turn <= 10; turn++) {
            f.memory().add(id, List.of(
                    new UserMessage("U" + turn),
                    new AssistantMessage("A" + turn)));
        }

        List<String> stored = texts(f.memory().get(id));
        assertFalse(stored.contains("Policy v1"));
        assertTrue(stored.contains("Policy v2"));
        assertEquals(1, f.memory().get(id).stream()
                .filter(SystemMessage.class::isInstance).count());
    }
}
```

Test này cũng phát hiện khi repository tự ý cắt SYSTEM hoặc cố append những snapshot cũ. Tuy nhiên, **một SystemMessage giữ được trong ChatMemory không bảo đảm policy đã được áp dụng ở mọi lần gọi model** nếu `ChatClient` được lắp sai Advisor, conversation ID bị thay đổi hoặc một prompt builder bỏ qua memory.

## 12. Tích hợp ChatClient và MessageChatMemoryAdvisor

Sau khi unit test memory pass, cần thêm integration test ở mức `ChatClient` để xác nhận **cùng conversation ID** được đưa vào Advisor khi gọi model:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.SystemMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(5)
        .build();
String conversationId = "tenant-1:learner-8:thread-3";

memory.add(conversationId, List.of(
        new SystemMessage("Trả lời bằng tiếng Việt.")));

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = client.prompt()
        .user("Lớp Java có vai trò gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`chatModel` là model bean/mock/fake đã được cấu hình. Ví dụ này cho thấy việc lắp `MessageChatMemoryAdvisor`, **không phải một unit test độc lập** vì chưa dựng fake model và assertions.

### 12.1. Integration test nên bắt chính xác điều gì?

Sử dụng một fake `ChatModel` hoặc stub provider **trả lời tất định** (không cần model mạng) rồi ghi nhận `Prompt` nhận được:

1. Prompt của model chứa message SYSTEM hiện hành đúng role.
2. Các lượt gần nhất xuất hiện theo đúng thứ tự USER/ASSISTANT.
3. Khi số lượt vượt `maxMessages`, prompt tiếp theo không còn lượt đã eviction.
4. `ChatMemoryRepository.findByConversationId(id)` phản ánh snapshot đã được window xử lý.
5. Request thiếu `ChatMemory.CONVERSATION_ID` có xử lý/lỗi như contract nhánh 2.0.x.
6. Gọi với ID của conversation B không nhận message thuộc conversation A.

Khi đã có fake model, assertions nên tập trung vào **`Prompt.getInstructions()` và state repository**, không kiểm tra câu trả lời của một LLM thật có “nhớ” đúng một cụm từ hay không.

### 12.2. System trong prompt khác với system được lưu ở ChatMemory

`ChatClient.defaultSystem(...)` tạo system instruction cho prompt, nhưng không phải lời hứa tự đưa instruction đó vào `ChatMemoryRepository`. Ngược lại, `memory.add(id, SystemMessage)` có thể lưu một system message trong memory, nhưng kết quả gửi model còn phụ thuộc cấu hình Advisor và chuỗi prompt.

Do đó nên có **hai nhóm test**:

- **Memory-level:** system đã được lưu vẫn còn sau eviction/đổi policy.
- **ChatClient-level:** model nhận system instruction mong đợi qua `Prompt` trong điều kiện cấu hình cụ thể.

Không coi unit test memory là bằng chứng hệ thống phân quyền hay chính sách an toàn của model đã được thực thi trên mọi endpoint.

## 13. Streaming và lỗi: tránh assert rằng luôn có một cặp USER/ASSISTANT

`MessageChatMemoryAdvisor` trên nhánh Spring AI 2.0.x có lifecycle:

```mermaid
sequenceDiagram
    participant API as HTTP/SSE
    participant Advisor as MessageChatMemoryAdvisor
    participant Mem as ChatMemory
    participant Model as ChatModel
    API->>Advisor: stream() + conversationId
    Advisor->>Mem: before: nạp context và thêm USER
    Advisor->>Model: chuyển prompt tới model
    Model-->>API: chunk 1
    Model-->>API: chunk 2
    alt Luồng hoàn tất
        Model-->>Advisor: onComplete / aggregate
        Advisor->>Mem: after: ghi ASSISTANT hoàn chỉnh
    else Lỗi hoặc hủy giữa chừng
        Model-->>API: onError hoặc cancel
        Note over Mem: USER có thể đã được lưu, ASSISTANT chưa có
    end
```

Với một stream hoàn tất, tránh ghi mỗi chunk thành một `AssistantMessage` riêng. Memory Advisor dùng aggregation ở đường streaming để có câu trả lời cuối (theo version). Khi model lỗi hoặc client hủy luồng, có thể không có ASSISTANT hoàn chỉnh; USER đã được thêm trước đó vẫn tồn tại.

### 13.1. Ma trận test reactive

| Luồng | Kịch bản | Assert chính |
| --- | --- | --- |
| `COMPLETE` | Nhiều chunks text, trả final answer | Chỉ một assistant **logic** cho lượt được hoàn tất, không một message/chunk |
| `EMPTY` | Stream kết thúc không có text hữu ích | Không tự kết luận success; kiểm tra contract phiên bản |
| `ERROR` | Provider lỗi sau một hoặc nhiều chunks | Không coi output tạm là response đã commit |
| `CANCEL` | Client hủy SSE | Không mặc định có final ASSISTANT |
| Retry sau lỗi | Cùng logical request ID | Không gọi model/ghi USER hai lần nếu có cơ chế idempotency nghiệp vụ |
| Hai stream cùng conversation | Start gần như đồng thời | Bảo vệ thứ tự và tránh lost update |

**Không** có invariant “mọi snapshot luôn có số message chẵn” khi API có thể thêm USER trước ASSISTANT hoặc có SYSTEM trong list. Chỉ dùng invariant các cặp U/A hoàn chỉnh trong test **cố ý nạp các cặp hoàn chỉnh**, như ví dụ parameterized ở mục 7.

### 13.2. Đừng subscribe hai lần để kiểm tra stream

Một lỗi test thường gặp:

```java
Flux<String> stream = client.prompt()
        .user("Giải thích bộ nhớ.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();

stream.subscribe(chunk -> System.out.println(chunk));
stream.blockLast();  // Có thể SUBSCRIBE LẦN HAI -> gọi model lại.
```

Với cold publisher, mỗi subscription có thể tạo một lần gọi model mới, làm lệch kết quả kiểm thử và ghi memory trùng. Nếu cần kiểm thử, dùng **một** `StepVerifier` hoặc `collectList()` theo một subscription duy nhất. Khi kiểm tra response đã tổng hợp, sử dụng `MessageAggregator`/`ChatClientMessageAggregator` phù hợp tầng thay vì tự lưu từng chunk.

## 14. Test tính nhất quán: retry, ghi đồng thời và dữ liệu sau khi xóa

Cửa sổ đúng ở một thread test tuần tự vẫn có thể sai trong sản phẩm nhiều request cùng `conversationId`.

`MessageWindowChatMemory.add(id, messages)` có dạng logic:

```text
1. snapshot = repository.findByConversationId(id)
2. merged = process(snapshot, incoming)
3. repository.saveAll(id, merged)
```

`ChatMemoryRepository.saveAll` có ngữ nghĩa **replace snapshot**. Điều này là cần thiết để eviction hoạt động đúng, nhưng hai request đồng thời vẫn có thể đọc cùng snapshot cũ rồi ghi đè lượt của nhau.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Repository
    A->>R: get(C) = [S,U1,A1]
    B->>R: get(C) = [S,U1,A1]
    A->>R: saveAll([S,U1,A1,U2,A2])
    B->>R: saveAll([S,U1,A1,U3,A3])
    Note over R: Cặp U2/A2 đã mất dù từng saveAll atomic
```

### 14.1. Phân biệt những test cần làm

| Kiểm thử | Đảm bảo điều gì? | Cách làm |
| --- | --- | --- |
| Unit test `MessageWindowChatMemory` | Eviction, SYSTEM, thứ tự khi gọi tuần tự | Test JUnit với `InMemoryChatMemoryRepository` |
| Repository contract test | `saveAll` là replace, đọc oldest-to-newest, xóa đúng ID | Dùng cùng bộ test với từng adapter |
| Persistence integration test | Commit snapshot nguyên tử, restart không mất dữ liệu | Database thật/Testcontainers |
| Concurrency test | Không lost update khi nhiều request cùng ID | Barrier + nhiều writer + queue/version/cơ chế điều phối |
| Idempotency test | Retry cùng `requestId` không tạo lượt trùng | Unique claim và xác minh số model calls |
| Delete/resurrection test | Request cũ không ghi lại dữ liệu đã xóa | `DELETING/DELETED` + fencing/version + kiểm tra sau race |
| Cross-tenant test | A không đọc/ghi/xóa memory của B | Kiểm tra ownership tại service và repository scope |

Nếu concurrency test liên tục thấy hai lượt cùng conversation bị mất một lượt, **không sửa test bằng cách nới expected results**. Cần điều phối toàn bộ read–modify–write theo conversation hoặc dùng kho event/version phù hợp.

### 14.2. Đặt failure vào đúng vị trí

Một cách test có giá trị là tạo **barrier trong repository giả** sau khi cả hai request đã đọc snapshot, rồi mới cho từng request ghi. Test sẽ tái tạo lost update một cách tất định thay vì hy vọng thread scheduler tạo race. Cũng cần test hai request **khác ID** song song; test chỉ retry một request ID không phát hiện mất cập nhật của các lượt khác nhau.

Với dữ liệu production cần trình tự chặt, có thể dùng hàng đợi phân vùng theo `conversationId`, distributed lock có fencing, optimistic concurrency hoặc canonical event log. Lưu ý **`synchronized` của một instance** không bảo vệ các instance khác, và chỉ khóa `saveAll` không bao trùm thời gian đọc/merge ở `MessageWindowChatMemory.add`.

### 14.3. SystemMessage không thể thay cho gate xóa

Giả sử người dùng xóa thread trong khi một `ChatClient` đang stream. `ChatMemory.clear(id)` xóa repository, nhưng response đến muộn vẫn có thể được Advisor ghi lại. Test:

```text
T1: Start ChatClient request C.
T2: Chuyển C sang DELETING.
T3: Clear memory C.
T4: Response cũ hoàn thành.
T5: Verify get(C) vẫn rỗng và không có vector index mới.
```

Nếu test fail, vấn đề ở cơ chế chặn writer/commit theo epoch, **không phải** ở test `SystemMessage` hoặc giới hạn `maxMessages`. Khi có `VectorStoreChatMemoryAdvisor`, một memory clear không tự xóa vector docs.

## 15. Kiểm thử backend persistent: role, timestamp và policy

`InMemoryChatMemoryRepository` rất hữu ích vì nhanh và không có I/O. Nhưng sản phẩm có thể dùng `JdbcChatMemoryRepository`, `MongoChatMemoryRepository`, `RedisChatMemoryRepository` hoặc `CassandraChatMemoryRepository`. Bộ test nên chạy theo hai tầng:

1. **Contract chung:** dùng factory tạo repository và lặp các test `saveAll`, read order, `deleteByConversationId`, isolation, Unicode và system message.
2. **Backend-specific:** kiểm thử schema, transaction, TTL, connection failure, restart, serializer, replica lag và hành vi query theo backend.

### 15.1. Cảnh báo round-trip với loại message có tool

Một lượt có tool calling có thể gồm:

```text
USER("Lấy thời tiết?")
ASSISTANT(tool-call)
TOOL(response)
ASSISTANT(final text)
```

`MessageWindowChatMemory` được thiết kế để không cắt giữa lượt khi eviction. **Nhưng** không phải mọi `ChatMemoryRepository` truyền thống đều lưu được toàn bộ tool calls/media. Trên một số backend/phiên bản, assistant có tool calls hoặc `ToolResponseMessage` có thể bị lọc khi lưu.

Vì vậy:

- Test eviction với USER/ASSISTANT text-only trước để xác minh logic cửa sổ.
- Test serializer/tool payload **riêng** với backend thật và version đang dùng.
- Đừng báo “đã bảo toàn lượt tool” chỉ vì cửa sổ không cắt giữa lượt nếu repository đã loại tool messages.
- Nếu yêu cầu lưu full tool event và replay, cân nhắc Session Memory hoặc event log có cấu trúc theo Spring AI mới.

### 15.2. Test dữ liệu Unicode và metadata

Trong ứng dụng học tiếng Việt, thêm fixture:

```java
f.memory().add(id, List.of(
        new SystemMessage("Trả lời tiếng Việt, không tiết lộ khóa API."),
        new UserMessage("Giải thích lớp đối tượng: Định nghĩa, kế thừa, 🧠"),
        new AssistantMessage("Lớp mô tả thuộc tính và hành vi.")));
```

Sau khi reload repository, assert đúng các dấu tiếng Việt, emoji và `MessageType`; nếu có metadata dùng ở nghiệp vụ, kiểm tra serializer giữ đủ field. Một backend rút ngắn text ở kích thước cột hoặc đổi encoding có thể làm test eviction qua RAM pass nhưng hệ thống thật vẫn hỏng.

### 15.3. DEFAULT_MAX_MESSAGES = 20: test định nghĩa mặc định

Trên Spring AI 2.0.x, builder không cấu hình `maxMessages` có mặc định 20:

```java
@Test
void defaultWindowKeepsLatestTenSimpleTurns() {
    ChatMemory memory = MessageWindowChatMemory.builder().build();
    String id = "default-window";

    for (int turn = 1; turn <= 11; turn++) {
        memory.add(id, List.of(
                new UserMessage("U" + turn),
                new AssistantMessage("A" + turn)));
    }

    List<Message> result = memory.get(id);
    assertEquals(20, result.size());
    assertEquals("U2", result.get(0).getText());
    assertEquals("A11", result.get(19).getText());
}
```

Đặt ví dụ trong một class JUnit đã import `@Test`, `List`, `ChatMemory`, `MessageWindowChatMemory`, `UserMessage`, `AssistantMessage`, `Message` và `assertEquals`. Với 11 lượt hai message, 22 message vượt giới hạn 20; memory chỉ giữ 10 lượt gần nhất khi không có SYSTEM.

Đừng kiểm tra default 20 bằng cách chỉ gọi `get(id).size()` ngay sau khi tạo memory: chưa có message thì giá trị là 0, không nói được constructor đã lấy default nào.

## 16. Quyền riêng tư, chi phí và giới hạn test

`SystemMessage` được bảo toàn trong memory chủ yếu là một **đảm bảo quản lý ngữ cảnh**, không phải một cơ chế bảo mật độc lập. Nếu hệ thống đưa nhầm memory của tenant khác vào prompt, SYSTEM “không tiết lộ thông tin” không thay thế được authorization.

**Nguyên tắc an toàn:**

- Conversation ID phải được cấp/kiểm tra ownership tại server; không dùng chung literal `"default"` cho mọi user.
- Test không chứa API key thật, hồ sơ người dùng thật hoặc raw production chats. Sử dụng dữ liệu giả.
- Không in toàn bộ `ChatMemory.get(id)` hoặc `ChatClientResponse.context()` vào log CI vì chúng có thể chứa nội dung nhạy cảm.
- Kiểm thử policy system bằng message giả, không dùng chỉ dẫn bí mật như fixture và không assert việc mô hình “tuân thủ tuyệt đối”.
- Khi người dùng yêu cầu xóa, test cả history DB và vector index nếu các kho này tồn tại; `clear` chỉ xóa một nguồn memory.
- Test retry/streaming riêng để bảo đảm một câu hỏi không ghi trùng USER và ASSISTANT hoặc phát sinh model calls không cần thiết.

**Chi phí:**

| Thiết kế test | Model calls | Tốc độ/giá trị |
| --- | ---: | --- |
| Unit test `ChatMemory`/RAM | 0 | Nhanh, ổn định, phù hợp CI mỗi commit |
| Test repository với DB container | 0 | Phát hiện lỗi persistence/serializer/order |
| `ChatClient` với fake model | 0 lời gọi provider ngoài | Kiểm tra prompt/Advisor lifecycle |
| Smoke test provider thật | Ít, có budget và opt-in | Đo tích hợp model thực nhưng kết quả có thể không tất định |
| Load test nhiều lượt và nhiều tenant | Tùy fixture | Kiểm tra concurrency và tải backend, không cần LLM thật nếu chỉ test memory |

Giảm `maxMessages` có thể giảm số message trong prompt nhưng **không đảm bảo** giảm token đủ mức: một SYSTEM dài hoặc một ASSISTANT dài vẫn có thể gây vượt budget. Khi dùng `VectorStoreChatMemoryAdvisor`, kết quả semantic retrieval là **nguồn ngữ cảnh khác** và không chịu cùng giới hạn `maxMessages` của `MessageWindowChatMemory`.

## 17. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm thử/khắc phục |
| --- | --- | --- |
| `memory.get(id).size()` vượt giới hạn với lượt USER/ASSISTANT đơn giản | Repository append, adapter đọc sai hoặc memory không được cấu hình đúng | Test `saveAllReplaces` và window trên repository thật |
| Kết quả chỉ có 3 message dù `maxMessages=4` | Eviction làm tròn đến ranh giới lượt | Assert danh sách mong đợi, không ép size=4 |
| SYSTEM biến mất sau nhiều lượt | Repository mất role, filter sai, policy bị thay thế | Test `systemMessageSurvivesEvictionOfWholeOldTurn` và serializer |
| Có hai SYSTEM khác nhau từ các lần cập nhật | Serializer/equality hoặc pipeline cập nhật không theo policy | Test new system replaces old; kiểm version/source |
| SYSTEM nằm cuối snapshot | System được thêm sau user/assistant | Không giả định luôn ở index 0; test đúng nội dung và role |
| Có ASSISTANT mà thiếu USER mở đầu | Naive `takeLast(N)` hoặc repo đảo thứ tự | Test `crossingLimitWithUserMessage...` và role sequence |
| Khi capacity=1, memory rỗng sau lượt USER/ASSISTANT | Không đủ chỗ cho một lượt hoàn chỉnh | Chọn capacity đủ chứa lượt đại diện |
| Data của A xuất hiện trong B | Dùng chung conversation ID hoặc thiếu quyền | Test isolation và authorization trước `ChatClient` |
| `clear(A)` làm mất B | Xóa quá rộng ở repository | Test A/B giữ nguyên B sau clear |
| Memory vẫn có data sau restart | Dùng repository persistent, test cleanup thiếu | Reset namespace/test fixture riêng; phân biệt persistence |
| Memory mất hết sau restart | Repository RAM mặc định | Dùng JDBC/NoSQL nếu cần persistence |
| Test pass nhưng UI thấy thông tin cũ | History/vector index/cache chưa được xóa | Test workflow xóa nhiều kho |
| Stream hủy khiến USER không có ASSISTANT | USER ghi trong `before`, stream chưa hoàn tất | Test error/cancel, thiết kế trạng thái lượt |
| Test đôi lúc pass đôi lúc fail với concurrency | Lost update giữa hai request | Barrier/queue/version và test backend đa instance |
| CI gọi model tốn phí hoặc không ổn định | Test nội dung thay vì message memory | Thay bằng unit test JUnit và fake ChatModel |
| Tool events biến mất sau reload | Repository chưa hỗ trợ đầy đủ tool messages | Test round-trip tool; xem Session Memory |

## 18. Bài tập thực hành, tiêu chí đạt và tài liệu tham khảo

### 18.1. Bài tập chính

Tạo một `ChatMemory` với `maxMessages(5)`, dùng `InMemoryChatMemoryRepository`. Gọi:

```java
String c = "training-thread-A";
memory.add(c, List.of(new SystemMessage("Trả lời tiếng Việt.")));
memory.add(c, List.of(
        new UserMessage("U1"), new AssistantMessage("A1")));
memory.add(c, List.of(
        new UserMessage("U2"), new AssistantMessage("A2")));
memory.add(c, List.of(
        new UserMessage("U3"), new AssistantMessage("A3")));
```

**Yêu cầu:**

1. Viết JUnit assert toàn bộ `texts(memory.get(c))`, `MessageType` và `size()` sau lượt thứ ba.
2. Đổi capacity thành 4. Giải thích vì sao snapshot sau thêm U2/A2 chỉ có 3 message, không phải 4.
3. Gọi `memory.add(c, List.of(new SystemMessage("Policy v2")))`. Xác minh policy cũ biến mất, policy mới tồn tại, và giải thích vì sao không nên assume system luôn nằm ở index 0.
4. Viết parameterized test cho N=1..7, thêm nhiều cặp USER/ASSISTANT, khẳng định không có ASSISTANT mồ côi.
5. Viết test phân biệt `saveAll` replace với append ở repository.
6. Tạo conversation B có SYSTEM và hai lượt khác nhau. Sau `clear(A)`, kiểm tra B không thay đổi.
7. Thiết kế test với `MessageChatMemoryAdvisor` và fake ChatModel để kiểm tra prompt cuối sau eviction, không kiểm tra bằng text do model thật sinh.
8. Thử giả lập stream bị cancel sau một chunk. Nêu vì sao không thể bắt buộc repository luôn có số USER bằng số ASSISTANT.
9. Tạo tình huống hai writer cùng conversation đọc snapshot cũ rồi ghi. Giải thích tại sao `saveAll` atomic không đủ tránh lost update.
10. Nêu điều gì xảy ra nếu `ChatMemory.clear(A)` thành công nhưng các vector documents vẫn có trong `VectorStore`.

**Đáp án đối chiếu câu 1:** sau 3 lượt và capacity 5, snapshot là **`[SYSTEM "Trả lời tiếng Việt.", U2, A2, U3, A3]`**. Đúng **5** message, hai lượt U2/A2 và U3/A3 còn nguyên.

**Đáp án đối chiếu câu 2:** với capacity 4, `[SYSTEM,U1,A1,U2,A2]` vượt giới hạn; nếu chỉ bỏ U1 thì còn A1 mồ côi, vì vậy memory bỏ cả U1/A1, giữ **`[SYSTEM,U2,A2]`**.

### 18.2. Tiêu chí chấp nhận bài

- [ ] Có ít nhất một test đúng ngưỡng và một test vượt ngưỡng.
- [ ] Có test cắt nguyên lượt khi điểm cắt rơi vào ASSISTANT.
- [ ] Có test SYSTEM tồn tại sau nhiều vòng eviction.
- [ ] Có test system mới thay system cũ.
- [ ] Test kiểm tra role, text và thứ tự, không chỉ số phần tử.
- [ ] Có parameterized test cho capacity chẵn/lẻ/cực nhỏ.
- [ ] Có test repository thay snapshot và thứ tự đọc sau persistence.
- [ ] Có test cách ly A/B và xóa đúng conversation.
- [ ] Có test validation input không hợp lệ.
- [ ] Có kế hoạch test Advisor, streaming, concurrency, retry và quyền riêng tư ở tầng phù hợp.
- [ ] Không cần gọi LLM trả phí cho bộ unit test cửa sổ.
- [ ] Không log dữ liệu cá nhân hoặc secrets trong test fixture.

### 18.3. Nguồn chính thức

- [Spring AI 2.0 — Chat Memory, MessageWindowChatMemory và turn-boundary eviction](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0.1 — Javadoc MessageWindowChatMemory](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI 2.0.1 — Javadoc Builder và maxMessages](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.Builder.html)
- [Spring AI 2.0.1 — Javadoc ChatMemoryRepository / saveAll](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI 2.0 — ChatClient API và MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI — Mã nguồn MessageWindowChatMemory (đối chiếu thêm theo tag thực tế)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java)
- [JUnit 5 — Writing tests và parameterized tests](https://junit.org/junit5/docs/current/user-guide/)
- [Spring AI — Chat Memory hiện hành và Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

### 18.4. Lưu ý thay đổi ở Spring AI 2.1.x

Từ Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` truyền thống được đánh dấu **deprecated**, dự kiến loại bỏ ở **3.0.0**; hướng thay thế là **Session Memory**. Cách xây window, lưu events và compaction ở Session Memory có hợp đồng khác. Khi nâng cấp, chuyển test theo **semantics mới**, không thay tên class rồi giữ nguyên mọi assertion ở bài này. Các test về quyền truy cập, thứ tự, chính sách SYSTEM và không lưu dữ liệu trùng vẫn có giá trị, nhưng fixture/API cần được thiết kế lại.

**Kết luận:** Test đúng `MessageWindowChatMemory` phải xác minh **thông điệp nào được giữ**, **lượt nào bị loại**, **SYSTEM hiện hành có còn và có được thay đúng không**, **role/thứ tự có nguyên vẹn không**. Chỉ assert độ dài list hoặc câu trả lời từ LLM không đủ. Kết hợp unit test nhanh, contract test repository, integration test Advisor và test tình huống concurrency/xóa dữ liệu để bộ nhớ ngữ cảnh vừa hữu ích vừa an toàn.



