# Tuân thủ hợp đồng saveAll, thứ tự đọc và xóa theo hội thoại

> **Chương:** Tùy biến bộ nhớ  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Phạm vi:** Tự triển khai hoặc thay thế `ChatMemoryRepository` cho `MessageWindowChatMemory` và các Advisor của `ChatClient`; tập trung ngữ nghĩa `saveAll`, thứ tự message, xóa đúng conversation ID, tính nhất quán và quyền riêng tư.  
> **Nhánh API thực hành:** Spring AI **2.0.x**, Java **17+**. Các API chat memory truyền thống được đánh dấu deprecated từ Spring AI 2.1.0; xem mục 16.

## 1. Vì sao repository tùy biến dễ gây lỗi dù ứng dụng vẫn chạy?

Bạn xây một trợ giảng Spring AI lưu ngữ cảnh trên hệ thống riêng thay vì repository có sẵn. Ở lượt đầu, học viên nói “Tôi đang học Java”. Lượt tiếp theo, người dùng hỏi “Tôi đang học gì?”. Model đáng lẽ phải nhớ lời nói trước đó, nhưng đôi khi trả lời sai hoặc thấy thứ tự USER/ASSISTANT bị đảo.

Những lỗi thường gặp trong repository tự viết:

- `saveAll` được triển khai bằng **append** thay vì **replace**, khiến cửa sổ thông điệp phát triển vô hạn và các lượt cũ xuất hiện lặp.
- `findByConversationId` đọc theo timestamp giảm dần, biến lịch sử từ **cũ nhất → mới nhất** thành **mới nhất → cũ nhất**.
- `deleteByConversationId` xóa toàn bộ dữ liệu của một user/tenant hoặc collection, thay vì chỉ một conversation ID.
- Đọc một conversation không tồn tại trả `null` khiến `MessageWindowChatMemory` lỗi khi xử lý danh sách.
- `saveAll` xóa bản ghi cũ rồi insert bản ghi mới **không có transaction**, để lộ snapshot rỗng hoặc một nửa message.
- Hai request đồng thời cùng conversation ID đọc một trạng thái cũ rồi lần lượt ghi đè nhau (**lost update**).

Các lỗi này có thể không xuất hiện khi chỉ test một lượt gọi tuần tự. Vì vậy repository tùy biến cần được đánh giá như một **hợp đồng dữ liệu**, không chỉ là bốn phương thức nối tới database.

**Mục tiêu bài học:** hiểu và thực thi chính xác các phương thức `ChatMemoryRepository`, kiểm chứng thay thế snapshot, bảo toàn thứ tự và phân lập ID, sau đó kiểm soát transaction, serializer, concurrency, retention và tích hợp `ChatClient`.

## 2. Ranh giới trách nhiệm: ChatMemory khác ChatMemoryRepository

```mermaid
flowchart TD
    USER["Request + conversationId"] --> CLIENT["ChatClient"]
    CLIENT --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> MEMORY["MessageWindowChatMemory<br/>merge + eviction"]
    MEMORY --> REPO["ChatMemoryRepository<br/>find / saveAll / delete"]
    REPO --> STORE[("RAM / SQL / NoSQL / backend tùy biến")]
    CLIENT --> MODEL["ChatModel"]
    MODEL --> CLIENT
```

| Thành phần | Quyết định điều gì? | Ví dụ |
| --- | --- | --- |
| `ChatMemory` | Cách thêm, lấy, xóa memory theo hội thoại | `add`, `get`, `clear` |
| `MessageWindowChatMemory` | Message nào được giữ, khi nào loại lượt cũ | `maxMessages(6)`, giữ system message |
| `ChatMemoryRepository` | Snapshot hiện hành được lưu/đọc/xóa bằng cách nào | `saveAll`, `findByConversationId` |
| `MessageChatMemoryAdvisor` | Khi gọi `ChatClient`, lúc nào đọc/ghi memory | Truyền `ChatMemory.CONVERSATION_ID` |
| `VectorStoreChatMemoryAdvisor` | Truy hồi ký ức theo độ tương đồng ngữ nghĩa | Vector search, không thay cho repository theo thứ tự |

**Tách trách nhiệm là điểm thiết kế quan trọng:** repository không được tự cắt history theo `maxMessages`, tự đảo vai trò message hoặc tự quyết định “thêm mới” cho mỗi `saveAll`. Các quy tắc memory thuộc về `ChatMemory`; repository phải lưu **chính xác danh sách snapshot hiện hành mà tầng trên yêu cầu**.

Thay đổi backend từ RAM sang JDBC hay NoSQL không được khiến cùng một lời gọi `memory.add(...)` sinh ra trình tự trả về khác nhau. Muốn có chính sách lưu toàn bộ transcript hoặc tóm tắt dài hạn, cần thiết kế **kho history / memory khác** thay vì âm thầm sửa nghĩa của `ChatMemoryRepository`.

## 3. Hợp đồng Java của ChatMemoryRepository

Trên Spring AI 2.0.x, interface `org.springframework.ai.chat.memory.ChatMemoryRepository` có bốn phương thức:

```java
package org.springframework.ai.chat.memory;

import java.util.List;
import org.springframework.ai.chat.messages.Message;

public interface ChatMemoryRepository {

    List<String> findConversationIds();

    List<Message> findByConversationId(String conversationId);

    void saveAll(String conversationId, List<Message> messages);

    void deleteByConversationId(String conversationId);
}
```

| Phương thức | Hợp đồng cốt lõi | Yêu cầu thiết kế cần kiểm tra |
| --- | --- | --- |
| `findConversationIds()` | Liệt kê những conversation ID mà repository lưu | Không đưa ID của tenant khác ra API công khai; chính sách với snapshot rỗng phải nhất quán |
| `findByConversationId(id)` | Đọc danh sách message của đúng ID | **Giữ nguyên thứ tự cũ nhất → mới nhất**; khi không có dữ liệu nên trả danh sách rỗng, không trả `null` |
| `saveAll(id, messages)` | **Thay thế toàn bộ** các message hiện có của ID bằng danh sách được truyền | Không append, không tự re-order; replace nên atomic trong backend |
| `deleteByConversationId(id)` | Xóa dữ liệu memory của đúng ID | Không xóa hội thoại khác, gọi lại không được gây tác dụng phụ ngoài scope |

Javadoc 2.0.1 ghi rõ `saveAll` **replaces all existing messages** của conversation ID. Đó là điều kiện quan trọng nhất cho việc tích hợp với `MessageWindowChatMemory`.

### 3.1. Phân biệt API của repository với API của memory

```java
// ChatMemory: biết nối message mới và áp dụng chiến lược cửa sổ.
memory.add(conversationId, List.of(new UserMessage("U2")));
List<Message> context = memory.get(conversationId);
memory.clear(conversationId);

// Repository: thao tác trực tiếp với snapshot đang lưu.
repository.saveAll(conversationId, snapshot);
List<Message> stored = repository.findByConversationId(conversationId);
repository.deleteByConversationId(conversationId);
```

**Không gọi `repository.saveAll` khi bạn chỉ muốn “thêm một message mới”** mà chưa tự xây toàn bộ snapshot; hãy dùng `memory.add`. Nếu cả code ứng dụng lẫn `MessageChatMemoryAdvisor` đều ghi cùng lượt, history có thể bị lặp.

## 4. saveAll là replace snapshot, không phải append

Giả sử trước khi ghi, repository chứa:

```text
conversation A:
position=0 USER      "U1: Tôi đang học Java"
position=1 ASSISTANT "A1: Hãy bắt đầu với lớp"
```

Một lập trình viên gọi:

```java
repository.saveAll("A", List.of(
        new UserMessage("U2: Tôi học Spring AI"),
        new AssistantMessage("A2: Ta học ChatMemory")));
```

**Kết quả đúng:**

```text
conversation A:
position=0 USER      "U2: Tôi học Spring AI"
position=1 ASSISTANT "A2: Ta học ChatMemory"
```

**Kết quả sai nếu repository append:**

```text
USER "U1" -> ASSISTANT "A1" -> USER "U2" -> ASSISTANT "A2"
```

Trong ngữ cảnh **`ChatMemoryRepository.saveAll`**, việc giữ U1/A1 là sai vì caller đã yêu cầu **thay thế snapshot**. Nếu ứng dụng muốn giữ cả hai lượt, hãy gọi:

```java
memory.add("A", List.of(
        new UserMessage("U2: Tôi học Spring AI"),
        new AssistantMessage("A2: Ta học ChatMemory")));
```

`MessageWindowChatMemory.add` sẽ tự đọc snapshot cũ, nối lượt mới, xử lý cửa sổ và cuối cùng gọi `repository.saveAll("A", processedMessages)`.

### 4.1. Tại sao quy tắc này gắn chặt với eviction?

Ví dụ `maxMessages=4`:

```text
Trước: [U1, A1, U2, A2]
Thêm : [U3, A3]
Sau khi memory xử lý: [U2, A2, U3, A3]
saveAll(id, [U2, A2, U3, A3])  // replace, chỉ còn 4 message
```

Nếu repository hiểu `saveAll` là **append**, dữ liệu vật lý sẽ có thể trở thành:

```text
[U1, A1, U2, A2, U2, A2, U3, A3]
```

Lần đọc tiếp theo trả tám message, trong khi `maxMessages` chỉ là bốn. Đây là lỗi **repository phá hợp đồng của memory**, không phải vì eviction algorithm không chạy.

### 4.2. Snapshot rỗng và lệnh xóa

`saveAll(id, List.of())` có ý nghĩa logic là **snapshot hiện hành không còn message nào**. Còn `deleteByConversationId(id)` diễn đạt rõ ràng **xóa hội thoại khỏi repository**. Interface không bắt buộc mọi backend phải biểu diễn snapshot rỗng như nhau trong `findConversationIds()`.

Trong repository ví dụ ở mục 7, chúng ta chọn:

- `saveAll(id, List.of())` lưu một khóa `id` có danh sách rỗng.
- `findByConversationId(id)` trả `[]`.
- `findConversationIds()` **vẫn có id** vì khóa còn tồn tại.
- `deleteByConversationId(id)` loại hẳn khóa, và `findConversationIds()` không còn id.

Đây là **chính sách cụ thể của ví dụ**, không phải yêu cầu duy nhất của interface với mọi backend. Bất kể triển khai nào, đọc lại sau `saveAll(id, [])` không được tự xuất hiện những message cũ.

## 5. Thứ tự đọc: cũ nhất đến mới nhất

Với message chat, thứ tự là một phần **ý nghĩa**. Một cuộc hội thoại:

```text
1. USER:      "Tôi đang học JDBC."
2. ASSISTANT: "Tôi sẽ giúp bạn."
3. USER:      "Tôi đổi sang Spring AI."
4. ASSISTANT: "Được, học Spring AI nhé."
```

Nếu repository trả ngược:

```text
ASSISTANT "Được, học Spring AI nhé."
USER      "Tôi đổi sang Spring AI."
ASSISTANT "Tôi sẽ giúp bạn."
USER      "Tôi đang học JDBC."
```

LLM nhận lịch sử sai nguyên nhân–kết quả, có thể coi JDBC là kế hoạch mới nhất hoặc gặp lỗi do thứ tự role. Theo Spring AI Upgrade Notes 2.0, các chat memory repository thống nhất **oldest-to-newest**; lỗi MongoDB trả ngược ở bản cũ đã được sửa.

### 5.1. Không dựa chỉ vào timestamp khi lưu SQL

Ở một số database, hai message được ghi rất gần nhau có thể có cùng timestamp do độ chính xác thấp. Vì vậy `JdbcChatMemoryRepository` trên Spring AI 2.0.x sử dụng cột **`sequence_id`** để giữ thứ tự tin cậy trong mỗi conversation.

Một schema tự xây có thể áp dụng nguyên tắc tương tự:

| conversation_id | position | message_type | text |
| --- | ---: | --- | --- |
| A | 0 | USER | U1 |
| A | 1 | ASSISTANT | A1 |
| A | 2 | USER | U2 |
| A | 3 | ASSISTANT | A2 |

Truy vấn nên tương đương:

```sql
SELECT message_payload
FROM app_chat_memory
WHERE conversation_id = :conversationId
ORDER BY position ASC;
```

**Không** dùng `ORDER BY created_at DESC` cho prompt history. **Không** dùng `SELECT ...` không có `ORDER BY` rồi giả định database trả kết quả theo insertion order.

### 5.2. Giữ role và cấu trúc message

Ngoài thứ tự, repository phải bảo toàn các phần thông điệp mà ứng dụng thực sự sử dụng:

- Vai trò: `USER`, `ASSISTANT`, `SYSTEM` và `TOOL` khi backend hỗ trợ.
- Văn bản và metadata cần thiết; không tự gộp hai message thành một string.
- Tool call ID, tool arguments, tool response và nội dung đa phương tiện nếu ứng dụng cần replay chúng.
- Thứ tự giữa các message **và** thứ tự các content parts nếu phiên bản hỗ trợ nội dung có cấu trúc.

Không được viết serializer chỉ dùng `message.getText()` rồi khôi phục mọi hàng thành `UserMessage`. Điều đó làm mất role và metadata, có thể phá tool loop. Nếu backend không hỗ trợ đầy đủ một kiểu message, **từ chối dữ liệu không hỗ trợ hoặc ghi rõ giới hạn**, không âm thầm cắt bớt nội dung khi nghiệp vụ yêu cầu lưu trọn vẹn.

## 6. Xóa đúng conversation, không xóa nhầm chủ thể khác

Giả sử hai học viên A và B dùng chung một `ChatMemoryRepository`:

```text
tenant-1:user-A:thread-7 => [UA1, AA1]
tenant-1:user-B:thread-3 => [UB1, AB1]
```

Gọi:

```java
repository.deleteByConversationId("tenant-1:user-A:thread-7");
```

Kết quả đúng là memory của A bị xóa, **B không thay đổi**. Các lỗi nguy hiểm:

- SQL `DELETE FROM app_chat_memory` không có `WHERE conversation_id = ?`.
- Dùng `WHERE user_id = ?` khiến **mọi thread của A** bị xóa khi chỉ yêu cầu xóa một thread.
- Chỉ so sánh thread ID thô `"thread-7"`, vô tình trúng cùng tên của tenant khác.
- Không xác minh quyền, cho người dùng đưa conversation ID của người khác vào lệnh xóa.

`ChatMemory.clear(id)` thông thường ủy quyền cho `repository.deleteByConversationId(id)`, **không xóa các vector document** được `VectorStoreChatMemoryAdvisor` lưu ở kho khác. Cũng không tự xóa lịch sử đầy đủ, log hoặc backup.

**Phân quyền bắt buộc nằm ở API/service trước khi gọi repository.** `conversationId` là khóa dữ liệu, không phải bằng chứng người dùng được phép xem/xóa. `findConversationIds()` cần được xem như một chức năng quản trị nhạy cảm.

## 7. Tự viết repository in-memory tuân thủ hợp đồng

Ví dụ này hữu ích để nhìn rõ toàn bộ thao tác. Nó dùng `ConcurrentHashMap` và **snapshot list bất biến** để tránh caller sửa trực tiếp danh sách sau khi lưu. Đây là implementation phục vụ học tập và test, **không bền sau restart và không tự chống lost update ở tầng memory**.

```java
package com.example.memory;

import java.util.List;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class SnapshotInMemoryChatMemoryRepository
        implements ChatMemoryRepository {

    private final ConcurrentMap<String, List<Message>> conversations =
            new ConcurrentHashMap<>();

    @Override
    public List<String> findConversationIds() {
        // Sort để API quản trị/test trả kết quả ổn định trong ví dụ.
        return conversations.keySet().stream().sorted().toList();
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        String id = requireId(conversationId);
        return conversations.getOrDefault(id, List.of());
    }

    @Override
    public void saveAll(String conversationId, List<Message> messages) {
        String id = requireId(conversationId);
        Objects.requireNonNull(messages, "messages");
        if (messages.stream().anyMatch(Objects::isNull)) {
            throw new IllegalArgumentException(
                    "messages cannot contain null elements");
        }

        // QUAN TRỌNG: put REPLACE toàn bộ snapshot; không append.
        // List.copyOf giữ nguyên thứ tự và không cho sửa danh sách.
        conversations.put(id, List.copyOf(messages));
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        conversations.remove(requireId(conversationId));
    }

    private static String requireId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId must not be null or blank");
        }
        return id;
    }
}
```

### 7.1. Vì sao từng dòng quan trọng?

| Dòng/đặc điểm | Lợi ích | Giới hạn |
| --- | --- | --- |
| `put(id, List.copyOf(messages))` | Thay thế một snapshot nguyên danh sách tại một key; giữ thứ tự phần tử | Không bảo đảm các đối tượng `Message`/metadata bên trong là immutable sâu |
| `getOrDefault(id, List.of())` | Trả `[]` khi ID chưa tồn tại; không null | Không nói ID có thuộc người dùng đang gọi không |
| `remove(id)` | Xóa đúng một key, gọi lại không gây xóa ID khác | Không xóa log/backup/vector store |
| `keySet().stream().sorted()` | Danh sách ID ổn định cho kiểm thử | Không tự phân quyền hoặc phân trang cho kho dữ liệu lớn |
| `ConcurrentHashMap` | Bảo vệ các thao tác map đơn lẻ trong nhiều thread | **Không** làm chuỗi read–merge–saveAll nguyên tử |
| `requireId` | Từ chối ID null/rỗng, tránh vô tình gom dữ liệu không có scope | Không xác minh quyền sở hữu ID |

`List.copyOf` chỉ sao chép **cấu trúc list**, không serialize/cloning từng `Message`. Nếu application sửa `metadata` của một message sau khi gọi `saveAll`, dữ liệu có thể bị thay đổi ngoài ý muốn tùy thiết kế message. Với persistence thật, cần codec bảo toàn cấu trúc và snapshot semantics mà không rò rỉ tham chiếu mutable.

**Điểm khác biệt có chủ ý với một số repository thực tế:** ví dụ giữ key khi `saveAll(id, List.of())`. Đây là một cách biểu diễn snapshot rỗng; nếu sản phẩm muốn xóa luôn khóa, phải xác định và kiểm thử rõ ảnh hưởng tới `findConversationIds()`. Không được để danh sách đọc lại chứa message cũ.

### 7.2. Dùng thử với ChatMemory

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemoryRepository repository =
        new SnapshotInMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(4)
        .build();

String a = "tenant-1:user-A:thread-7";
memory.add(a, List.of(
        new UserMessage("U1"),
        new AssistantMessage("A1")));
memory.add(a, List.of(
        new UserMessage("U2"),
        new AssistantMessage("A2")));

// Sau 2 lượt: [U1,A1,U2,A2].
System.out.println(memory.get(a).size()); // 4

memory.add(a, List.of(
        new UserMessage("U3"),
        new AssistantMessage("A3")));

// Memory thực hiện eviction, repository REPLACE snapshot:
// [U2,A2,U3,A3], vẫn 4 message.
System.out.println(memory.get(a).size()); // 4

memory.clear(a);
System.out.println(memory.get(a).isEmpty()); // true
```

Với cấu hình `maxMessages=4` và không có `SystemMessage`, ví dụ minh họa lượt U1/A1 bị loại trọn khi thêm U3/A3. Chỉ khi repository thực hiện đúng **replace** và giữ thứ tự, `MessageWindowChatMemory` mới duy trì được cửa sổ như mong muốn.

## 8. Tích hợp repository tùy biến vào Spring Boot và ChatClient

Trong ứng dụng Spring Boot có model starter tương ứng, đăng ký `ChatMemoryRepository` và `ChatMemory` thành bean:

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomMemoryConfiguration {

    @Bean
    ChatMemoryRepository customChatMemoryRepository() {
        return new SnapshotInMemoryChatMemoryRepository();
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
        return builder.defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Sau đó truyền ID **từng request**:

```java
String conversationId = "tenant-1:user-A:thread-7";

String answer = chatClient.prompt()
        .user("Tôi vừa nói đang học gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Điều kiện: đã có `ChatClient.Builder` từ một model starter; `conversationId` phải đến từ service đã kiểm tra quyền sở hữu. Trong ứng dụng có nhiều bean `ChatMemoryRepository`, dùng `@Qualifier` hoặc chỉ đăng ký một repository chính; **không mặc định** Spring tự chọn đúng kho nếu bạn đồng thời khai báo nhiều backend.

**Đừng tạo repository mới trên mỗi request**. Nếu mỗi lần người dùng hỏi đều `new SnapshotInMemoryChatMemoryRepository()`, thì dù ID có giống nhau, message vẫn nằm trong những map khác nhau. Để dùng nhiều instance và giữ dữ liệu qua restart, thay bằng backend bền vững có truy cập chung.

## 9. Unit test hợp đồng thay vì chỉ test lời đáp của LLM

Một repository phải được kiểm thử **độc lập với model**. Kết quả LLM không ổn định nên không nên dùng chuỗi model trả về làm bằng chứng `saveAll` đúng. Với JUnit 5, có thể xác minh trực tiếp các snapshot:

```java
package com.example.memory;

import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class ChatMemoryRepositoryContractTest {

    private final ChatMemoryRepository repository =
            new SnapshotInMemoryChatMemoryRepository();

    @Test
    void saveAllReplacesExistingSnapshot() {
        String id = "test:replace";
        repository.saveAll(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")));

        repository.saveAll(id, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")));

        assertEquals(List.of("U2", "A2"),
                texts(repository.findByConversationId(id)));
    }

    @Test
    void readKeepsTheOriginalChronologicalOrder() {
        String id = "test:order";
        repository.saveAll(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1"),
                new UserMessage("U2"),
                new AssistantMessage("A2")));

        List<Message> actual = repository.findByConversationId(id);

        assertEquals(List.of("U1", "A1", "U2", "A2"), texts(actual));
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                actual.stream().map(Message::getMessageType).toList());
    }

    @Test
    void deleteOnlyOneConversationAndCanBeRepeated() {
        String a = "test:A";
        String b = "test:B";
        repository.saveAll(a, List.of(new UserMessage("secret-A")));
        repository.saveAll(b, List.of(new UserMessage("safe-B")));

        repository.deleteByConversationId(a);
        repository.deleteByConversationId(a);

        assertEquals(List.of(), repository.findByConversationId(a));
        assertEquals(List.of("safe-B"),
                texts(repository.findByConversationId(b)));
        assertFalse(repository.findConversationIds().contains(a));
        assertTrue(repository.findConversationIds().contains(b));
    }

    @Test
    void readMissingIdAndSaveEmptySnapshot() {
        String id = "test:empty";
        assertEquals(List.of(), repository.findByConversationId(id));

        repository.saveAll(id, List.of(new UserMessage("old")));
        repository.saveAll(id, List.of());

        assertEquals(List.of(), repository.findByConversationId(id));
        // Quy tắc riêng của repository demo: key rỗng vẫn tồn tại.
        assertTrue(repository.findConversationIds().contains(id));
    }

    @Test
    void savedSnapshotIsIndependentFromCallerList() {
        String id = "test:copy";
        List<Message> input = new ArrayList<>();
        input.add(new UserMessage("U1"));
        repository.saveAll(id, input);

        input.clear();
        assertEquals(List.of("U1"),
                texts(repository.findByConversationId(id)));
        assertThrows(UnsupportedOperationException.class,
                () -> repository.findByConversationId(id)
                        .add(new UserMessage("unexpected")));
    }

    private static List<String> texts(List<Message> messages) {
        return messages.stream().map(Message::getText).toList();
    }
}
```

**Ý nghĩa của từng test:**

- `saveAllReplacesExistingSnapshot` bắt lỗi append rất phổ biến.
- `readKeepsTheOriginalChronologicalOrder` bắt lỗi đảo ngược hoặc sắp sai do timestamp.
- `deleteOnlyOneConversationAndCanBeRepeated` bắt xóa nhầm tenant/thread và xác nhận tính idempotent theo chính sách ví dụ.
- `readMissingIdAndSaveEmptySnapshot` làm rõ trạng thái chưa tồn tại/snapshot rỗng.
- `savedSnapshotIsIndependentFromCallerList` bắt trường hợp lưu tham chiếu tới list mutable do caller quản lý.

Không nên chỉ kiểm tra `size()`. Ví dụ cùng có bốn message nhưng thứ tự `[A2,U2,A1,U1]` vẫn sai. Hãy assert **nội dung, role, thứ tự và scope ID**.

### 9.1. Test tích hợp cùng MessageWindowChatMemory

```java
@Test
void windowEvictsWholeTurnsAndRepositoryKeepsNewSnapshot() {
    ChatMemoryRepository repository =
            new SnapshotInMemoryChatMemoryRepository();
    ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(4)
            .build();

    String id = "test:window";
    memory.add(id, List.of(
            new UserMessage("U1"), new AssistantMessage("A1")));
    memory.add(id, List.of(
            new UserMessage("U2"), new AssistantMessage("A2")));
    memory.add(id, List.of(
            new UserMessage("U3"), new AssistantMessage("A3")));

    assertEquals(List.of("U2", "A2", "U3", "A3"),
            repository.findByConversationId(id)
                    .stream().map(Message::getText).toList());
    memory.clear(id);
    assertEquals(List.of(), repository.findByConversationId(id));
}
```

Đặt test trong class JUnit 5 với import `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `UserMessage`, `AssistantMessage`, `Message`, `List` và `assertEquals`. Test này chứng minh repository phối hợp đúng với eviction của Spring AI, không cần API key hoặc chạy model.

### 9.2. Tái sử dụng cùng bộ test cho các backend

Khi chuyển từ repository RAM sang JDBC, MongoDB, Redis hoặc một backend tự viết, hãy chạy **cùng bộ phép thử** (contract tests) với factory tạo repository của backend đó. Với backend bền vững, thêm:

- Đọc lại sau khi tạo một repository instance mới trỏ tới **cùng** database.
- Test transaction bằng lỗi giữa thao tác delete/insert.
- Test hai instance và hai conversation ID độc lập.
- Test serializer round-trip cho System/USER/ASSISTANT và message tool/media nếu cần.
- Test paging/retention và xóa ở scope tenant thật.

Đừng chỉ mock `ChatMemoryRepository` khi mục tiêu là xác nhận backend có lưu đúng thứ tự hoặc không mất dữ liệu.

## 10. Thiết kế persistence thật: thay snapshot phải nguyên tử

Một `ConcurrentHashMap.put` có thể thay một giá trị trong RAM tức thời. Với database quan hệ, `saveAll` thường được cài đặt bằng nhiều câu SQL để thay các hàng cũ bằng danh sách mới. Nếu không bọc trong **một transaction**, người đọc có thể nhìn thấy snapshot rỗng hoặc chỉ vài hàng mới khi tiến trình lỗi.

### 10.1. Schema minh họa cho repository tùy chỉnh

```sql
-- DDL MINH HỌA để học hợp đồng, KHÔNG phải schema của Spring AI JDBC.
CREATE TABLE app_chat_memory (
    conversation_id VARCHAR(256) NOT NULL,
    position BIGINT NOT NULL,
    message_type VARCHAR(32) NOT NULL,
    message_payload TEXT NOT NULL,
    PRIMARY KEY (conversation_id, position)
);
```

`message_payload` phải chứa bản serialize đủ các field mà ứng dụng hỗ trợ: content, metadata, tool/media parts nếu có. Đừng giả sử lưu mỗi cột `message_type` và `getText()` là đủ cho mọi mô hình.

Với snapshot `[U1, A1, U2, A2]`, cách đánh `position`:

```text
position = 0, 1, 2, 3
```

Lúc đọc:

```sql
SELECT position, message_type, message_payload
FROM app_chat_memory
WHERE conversation_id = :conversationId
ORDER BY position ASC;
```

Với cùng conversation ID, repository phải trả danh sách theo thứ tự vị trí. Không phải `ORDER BY timestamp ASC` là luôn tương đương: hai message có thể có timestamp giống nhau, không đủ phân biệt.

### 10.2. Cấu trúc transaction cho saveAll

```sql
-- Pseudocode SQL: chạy cả phần thay thế snapshot trong một transaction.
BEGIN;

DELETE FROM app_chat_memory
WHERE conversation_id = :conversationId;

-- Insert TỪNG message trong danh sách mới, vị trí 0 .. N-1.
INSERT INTO app_chat_memory
    (conversation_id, position, message_type, message_payload)
VALUES
    (:conversationId, :position0, :messageType0, :payload0);

-- ... thêm hàng tương ứng với mọi message còn lại ...

COMMIT;
```

Nếu bất kỳ bước insert nào thất bại, cần **ROLLBACK transaction** để không trả một snapshot chỉ có nửa danh sách. Trong Spring, repository tự triển khai có thể dùng `@Transactional` trên phương thức ghi (khi được Spring quản lý đúng cách), hoặc `TransactionTemplate` để kiểm soát ranh giới.

**Cẩn thận:** đoạn trên minh họa **atomic snapshot replacement trong một lần `saveAll`**, chưa giải quyết read–modify–write đồng thời giữa hai `ChatMemory.add` (mục 11). Cũng cần tránh trường hợp code dùng transaction bao ngoài nhưng các câu delete/insert lại chạy ở nhiều kết nối/autocommit khác nhau.

### 10.3. Tại sao phải biết phiên bản schema?

Spring AI `JdbcChatMemoryRepository` ở nhánh 2.0.x sử dụng cột `sequence_id` để bảo đảm thứ tự; migration từ schema cũ phải theo Upgrade Notes của Spring AI. Ví dụ SQL ở mục này **không thay thế schema thư viện** và không nên chạy trên bảng `SPRING_AI_CHAT_MEMORY` có sẵn mà không đọc tài liệu migration.

Nếu dự án đã dùng repository JDBC/NoSQL có sẵn đáp ứng yêu cầu, **ưu tiên sử dụng triển khai được hỗ trợ** thay vì sao chép schema và viết serializer riêng. Tùy biến chỉ nên làm khi yêu cầu về lưu trữ, mã hóa, data residency, phân vùng hoặc audit thực sự cần thiết.

### 10.4. findConversationIds trong schema lưu theo message

Một bảng chỉ có các **hàng message** không thể biểu diễn một cuộc hội thoại có snapshot rỗng mà vẫn tồn tại ID. Khi gọi `saveAll(id, List.of())`, bảng không còn hàng nào cho ID đó; `SELECT DISTINCT conversation_id` sẽ không thấy ID.

Điều này **khác chính sách repository RAM ở mục 7**, nơi ta cố ý giữ key có danh sách rỗng. Hãy xác định nhu cầu:

- Nếu `findConversationIds()` chỉ cần liệt kê ID **có message**, bảng hiện tại phù hợp.
- Nếu cần phân biệt “thread tồn tại nhưng memory rỗng” với “thread chưa từng tồn tại”, hãy lưu metadata thread ở **bảng hội thoại riêng** hoặc một bản ghi trạng thái phù hợp.
- Nếu muốn phân quyền và xóa account/thread, **không suy chủ sở hữu chỉ từ danh sách message**; dùng bảng ownership có quyền truy cập chính thức.

Các lựa chọn về mặt vật lý khác nhau không được làm `findByConversationId` trả lại message cũ sau khi `saveAll(id, [])`.

## 11. Ghi đồng thời: saveAll atomic vẫn có thể lost update

Hợp đồng của `ChatMemoryRepository` chỉ có:

```java
void saveAll(String conversationId, List<Message> messages);
```

Nó không nhận `expectedVersion` hoặc `etag` của snapshot đã đọc. Trong `MessageWindowChatMemory.add`, các bước logic là:

```text
get(id) -> merge existing + new -> trim window -> saveAll(id, snapshot)
```

Giả sử có hai request A và B với cùng conversation ID:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Repository
    A->>R: findByConversationId() -> [U1,A1]
    B->>R: findByConversationId() -> [U1,A1]
    A->>A: Ghép [U2,A2]
    B->>B: Ghép [U3,A3]
    A->>R: saveAll([U1,A1,U2,A2])
    B->>R: saveAll([U1,A1,U3,A3])
    Note over R: Snapshot cuối mất [U2,A2]
```

Mỗi lần `saveAll` có thể được triển khai atomic và hoàn toàn đúng **nghĩa replace**, nhưng cả quy trình lại **không bảo toàn mọi cập nhật**. Đó là **lost update ở tầng phối hợp**, không thể chữa chỉ bằng `ConcurrentHashMap` hoặc việc thêm `synchronized` vào riêng `saveAll`.

### 11.1. Các mức bảo đảm cần phân biệt

| Bảo đảm | Ví dụ | Đạt được bằng gì? |
| --- | --- | --- |
| **Atomic replace** | Không có snapshot nửa cũ/nửa mới | `put` nguyên tử hoặc transaction cho `DELETE + INSERT` |
| **Read-after-write** | Request vừa ghi có thể đọc lại chính snapshot | Consistency/transaction phù hợp trên backend |
| **No lost update** | Hai lượt cùng ID không ghi đè nhau | Tuần tự hóa toàn bộ read–modify–write hoặc version compare |
| **Per-conversation ordering** | U2/A2 phải đứng trước U3/A3 theo quy tắc nghiệp vụ | Queue/lock/sequence ID có thẩm quyền |
| **Idempotent retry** | Gửi lại cùng requestId không lưu hai lần | Key cho một **lượt**, trạng thái retry |
| **No resurrection after delete** | Request cũ không ghi lại memory đã xóa | Trạng thái `DELETING/DELETED`, version/epoch, chặn ghi |

### 11.2. Cách xử lý theo kiến trúc

- **Một instance demo:** tuần tự hóa toàn bộ thao tác memory theo conversation ID ở tầng service. Chỉ `synchronized` trên phương thức `saveAll` là **chưa đủ**.
- **Nhiều instance:** dùng queue phân vùng theo ID, distributed lock với thời hạn và fencing token phù hợp, hoặc transaction DB có khóa trên bản ghi thread/snapshot.
- **Optimistic concurrency:** thêm version vào backend, yêu cầu **compare-and-set** với version người gọi đã đọc. Vì interface `saveAll` không có tham số `expectedVersion`, cách này đòi hỏi một API mở rộng và một chiến lược gọi khác — không thể mặc định nhét vào `MessageWindowChatMemory` hiện hành mà vẫn giữ đúng mọi tình huống.
- **Session/event architecture:** nếu cần lưu **mọi lượt** với idempotency, thứ tự và tool events, cân nhắc Session Memory ở Spring AI mới; nó phù hợp để tách append-only event log khỏi view dùng làm context.

**Không nhầm idempotency key với conversation ID.** Một hội thoại có nhiều lượt; `requestId`/`turnId` cần phân biệt từng lượt logic để chống ghi trùng khi retry sau timeout.

## 12. Xóa khi có request đang chạy và quyền riêng tư

Ngay cả khi `deleteByConversationId` chỉ xóa đúng ID, dữ liệu vẫn có thể **xuất hiện trở lại**:

```text
T1: Request A đang gọi model với conversation X
T2: Người dùng yêu cầu xóa X
T3: Repository.deleteByConversationId(X) thành công
T4: Model của A trả kết quả
T5: MessageChatMemoryAdvisor ghi USER/ASSISTANT của X trở lại
```

Để tránh, ứng dụng nên có một **nguồn trạng thái thread**:

```text
ACTIVE -> DELETING -> DELETED
             |
             +--> DELETE_FAILED (retry có kiểm soát)
```

Với thread `DELETING` hoặc `DELETED`, API phải từ chối request mới và xử lý request đang chạy theo chính sách. Khi cần tính đúng ở hệ nhiều instance, dùng fencing token/epoch hoặc kiểm tra version tại điểm ghi để ngăn một request cũ “hồi sinh” dữ liệu sau khi xóa.

### 12.1. Xóa một conversation hay xóa mọi dữ liệu của người dùng?

`deleteByConversationId(id)` chỉ biểu diễn việc xóa **một conversation** trong repository được gọi. Nó không tự bao phủ:

- Những conversation khác của cùng user.
- Kho transcript đầy đủ và audit/event log.
- `VectorStore` chứa embedding do `VectorStoreChatMemoryAdvisor` ghi.
- Cache, search index, file export, replica và backup.
- Metadata về thread và quyền sở hữu trong hệ thống nghiệp vụ.

Nếu người dùng yêu cầu xóa **tài khoản**, backend cần liệt kê scope được phép từ **nguồn ownership tin cậy**, không tùy tiện lặp qua `repository.findConversationIds()` rồi xóa mọi ID; phương thức đó có thể liệt kê ID của tenant khác.

Xóa từ repository **không chứng minh dữ liệu đã biến mất ngay khỏi bản sao lưu**. Chính sách retention cần chỉ rõ mức bảo đảm, thời hạn xóa và cách không khôi phục dữ liệu đã xóa khi phục hồi backup.

### 12.2. Tránh rò rỉ ID trong log và API

Conversation ID có thể tiết lộ user hoặc tenant nếu được ghép từ email, số điện thoại hay tên thật. Ưu tiên ID opaque/ngẫu nhiên, ánh xạ ownership ở backend, hạn chế log plaintext. Không dùng UUID thay cho authorization: **biết ID không đồng nghĩa được đọc/xóa ID đó**.

Nếu repository có method `findConversationIds()`, chỉ cung cấp cho đường quản trị được phân quyền; không expose danh sách này trực tiếp ra controller cho người dùng cuối.

## 13. Serialization và ranh giới backend

Repository có thể lưu bằng SQL, document database, key-value hoặc API nội bộ. Bất kỳ codec nào cũng cần được kiểm tra **round-trip**:

```text
Message -> encode -> store -> read -> decode -> Message'
```

Điều kiện mong đợi là `Message'` giữ được những field có ý nghĩa tương ứng với `Message` ban đầu.

| Kiểu dữ liệu | Nếu bị mất sẽ gây gì? | Test cần có |
| --- | --- | --- |
| `MessageType` | Đổi SYSTEM/ASSISTANT thành USER | Assert role sau round-trip |
| Text và encoding Unicode | Lỗi tiếng Việt, emoji, ký tự đặc biệt | So sánh nội dung UTF-8 |
| Thứ tự `position/sequence` | Hội thoại đảo hoặc lẫn lượt | Assert thứ tự 4–20 message |
| Metadata của message | Mất timestamp, provenance, request ID | So sánh field được hỗ trợ |
| Tool call ID, arguments, tool response | Không thể replay tool workflow | Test dữ liệu tool khi backend có hỗ trợ |
| Media/multipart content | Mất phần image/audio | Test payload hoặc từ chối có chủ đích |
| Phiên bản schema/codec | Dữ liệu cũ không đọc được sau nâng cấp | Test migration và backward compatibility |

Nếu phiên bản hiện tại không hỗ trợ loại message nào, **ghi rõ giới hạn và fail theo cách an toàn**. Không thầm bỏ qua tool response khiến model ở lượt sau thấy assistant tool call không có phản hồi tương ứng.

Một số repository chat memory truyền thống có hạn chế về tool calls hoặc media. Theo mặc định của Spring AI 2.0.x, `MessageChatMemoryAdvisor` ở **ngoài** `ToolCallingAdvisor` nên thường chỉ ghi USER và ASSISTANT cuối cùng, tránh yêu cầu backend lưu toàn bộ tool event. Nếu ứng dụng cần đầy đủ các event để replay/audit, cân nhắc kho event hoặc Session Memory thay vì ép một chat memory repository chỉ có hợp đồng snapshot.

## 14. Quan sát, lỗi và kiểm thử vận hành

Nên giám sát ba nhóm: **đúng dữ liệu, hiệu năng và phạm vi truy cập**.

| Metric / tín hiệu | Tác dụng | Tránh |
| --- | --- | --- |
| `saveAll_latency_ms` và lỗi ghi | Phát hiện backend chậm/không commit | Log nguyên danh sách message |
| `read_latency_ms` / `delete_latency_ms` | Theo dõi tốc độ truy xuất/xóa | Log raw ID chứa PII |
| `snapshot_message_count` | Phát hiện append sai hoặc memory tăng bất thường | Coi số message là số token |
| `order_violation_count` | Phát hiện message trở về sai thứ tự | Bỏ qua test do model “vẫn trả lời được” |
| `concurrent_write_conflict` | Đo lost update/version conflict | Bỏ qua retry idempotent |
| `delete_retry_count` / `resurrection_detected` | Phát hiện xóa một phần và ghi lại sau xóa | Báo xóa hoàn tất khi còn nguồn khác |
| `conversation_scope_violation` | Phát hiện truy cập xuyên tenant | Để lộ ID/metadata cá nhân trong log |
| `token_usage` và `model_calls` | Theo dõi chi phí khi memory dài hoặc retry | Kết luận từ `message.size()` đơn thuần |

### 14.1. Các failure path nên cố tình tạo trong test

1. **Crash giữa DELETE và INSERT** trong `saveAll`: transaction rollback, snapshot cũ còn nguyên hoặc có trạng thái lỗi đã ghi nhận; không thấy nửa snapshot.
2. **Đọc sau ghi** bằng kết nối khác: thứ tự giống danh sách `saveAll` đã commit.
3. **Cùng ID, hai writer**: có cơ chế conflict/serialization nếu sản phẩm yêu cầu không mất lượt.
4. **Xóa khi writer đang chạy**: thread ở trạng thái xóa không được ghi lại.
5. **Giá trị Unicode, role, metadata**: serializer không làm sai nội dung.
6. **Hai tenant có ID thread trùng dạng ngắn**: định danh chuẩn tắc và policy không truy cập chéo.
7. **Snapshot rỗng, chưa có ID, xóa hai lần**: hành vi nhất quán.
8. **Restart process**: backend persistent vẫn đọc lại đúng, còn RAM là dữ liệu tạm.
9. **Thay đổi schema/codec**: dữ liệu cũ có migration thích hợp.
10. **Bỏ network sau database commit**: retry không tự làm hỏng snapshot hoặc tạo duplicate.

Các test cuối phải chạy bằng backend **thật hoặc môi trường tương đương**. Unit test `ConcurrentHashMap` không thể chứng minh transaction SQL hoặc consistency của Cassandra/Redis.

### 14.2. Chẩn đoán lỗi điển hình

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Số message tăng vượt `maxMessages` | Repository `saveAll` append thay vì replace | Sửa contract, chạy test `saveAllReplacesExistingSnapshot` |
| Lượt mới nhất xuất hiện đầu danh sách | Query `ORDER BY ... DESC` | Trả `sequence/position ASC` |
| ASSISTANT đứng trước USER không đúng ngữ cảnh | Sort theo timestamp hoặc làm mất role | Giữ thứ tự input và serialize typed message |
| Xóa A khiến B mất memory | `DELETE` không có WHERE đúng ID hoặc tenant bị trùng key | Xác minh canonical ID, scoping và authorization |
| ID không tồn tại gây `NullPointerException` | `findByConversationId` trả `null` | Trả `List.of()` |
| Snapshot chỉ còn một vài message | Multi-statement save không có transaction | Atomic replace + rollback |
| Hai request cùng ID làm mất một lượt | Lost update read–modify–write | Serialize toàn bộ lượt hoặc versioned update |
| Sau restart không còn lịch sử | Dùng in-memory backend | Repository persistent + integration test |
| Xóa rồi memory lại xuất hiện | Request đang chạy ghi sau delete | State `DELETING/DELETED` + fencing |
| Người dùng vẫn bị gợi lại dữ liệu đã xóa | Còn vector index hoặc history khác | Quy trình xóa toàn bộ data stores liên quan |
| Tool flow lỗi sau reload | Serializer mất tool call ID hoặc parts | Round-trip test, backend hỗ trợ đầy đủ |

## 15. Bài tập tình huống và đáp án gợi ý

**Tình huống:** Bạn phải thay `InMemoryChatMemoryRepository` bằng repository riêng dùng SQL. Một conversation `C1` có bốn message theo thứ tự:

```text
[U1, A1, U2, A2]
```

Một `MessageWindowChatMemory` có `maxMessages(4)` thêm lượt `[U3, A3]`. Ứng dụng đồng thời có conversation `C2` của một học viên khác.

### Yêu cầu

1. Nêu danh sách `saveAll` sẽ nhận từ `MessageWindowChatMemory` sau eviction và kết quả mà `findByConversationId(C1)` cần trả.
2. Cho biết lỗi gì xảy ra nếu `saveAll` cài đặt bằng `INSERT` mà không xóa/thay các row cũ.
3. Viết `SELECT` có điều kiện conversation ID và thứ tự theo `position` tăng dần.
4. Nêu lý do `created_at ASC` không đủ làm thứ tự duy nhất khi có timestamp giống nhau.
5. Giải thích vì sao `saveAll(C1, [])` và `deleteByConversationId(C1)` có thể dẫn đến cách liệt kê ID khác nhau, tùy thiết kế lưu snapshot rỗng.
6. Viết test gọi `deleteByConversationId(C1)` hai lần và xác nhận dữ liệu `C2` không bị thay đổi.
7. Nêu cách bảo toàn role, metadata và các message loại TOOL khi codec của bạn không tự hỗ trợ.
8. Hai request cùng C1 đọc `[U1,A1]` rồi mỗi request ghi snapshot riêng; tại sao transaction atomic cho từng `saveAll` vẫn chưa ngăn lost update?
9. Người dùng yêu cầu xóa C1 trong khi model đang sinh phản hồi; đề xuất quy trình không cho response cũ ghi lại memory.
10. Nếu hệ thống còn có `VectorStoreChatMemoryAdvisor`, muốn xóa mọi dấu vết memory của C1 phải kiểm kê thêm những kho nào?
11. Chọn metric/trace cho việc ghi, đọc và xóa mà không log nguyên message.
12. Khi nâng ứng dụng lên Spring AI 2.1.x, giải thích tại sao cần xem xét Session Memory và tác động tới repository tự viết.

### Đối chiếu nhanh

- Sau eviction, snapshot đúng của C1 là **`[U2, A2, U3, A3]`**; các message phải trả về theo đúng thứ tự này.
- `saveAll` **thay thế**, không append: lưu thêm mà không xóa/replace sẽ tạo duplicate và phá giới hạn cửa sổ.
- Query `ORDER BY position ASC` giữ thứ tự; ID phải nằm ở mệnh đề `WHERE`.
- Xóa C1 không được làm thay đổi C2, và một lệnh xóa lặp phải được xử lý an toàn.
- Transaction của `saveAll` giải quyết **atomic replacement**; muốn không lost update giữa nhiều request, cần điều phối/compare version trên **toàn bộ** quy trình.
- Xóa repository không tự xóa vector store, full history, cache, replicas hay backups.

## 16. Checklist và nguồn tham khảo

### Checklist thực hiện

- [ ] `ChatMemoryRepository` có đủ bốn phương thức đúng chữ ký Spring AI.
- [ ] `saveAll` thay thế **toàn bộ** snapshot, không append hoặc merge ngầm.
- [ ] `findByConversationId` đọc đúng một ID, trả danh sách không null, giữ thứ tự cũ nhất → mới nhất.
- [ ] Có `position/sequence_id` hoặc cơ chế thứ tự tất định khi lưu trên backend.
- [ ] Role và metadata được bảo toàn qua encode–decode cho những message được hỗ trợ.
- [ ] `deleteByConversationId` chỉ xóa đúng ID, không xóa nhầm tenant/thread khác.
- [ ] Snapshot rỗng, ID không tồn tại và xóa lặp có hành vi rõ ràng.
- [ ] Reader không nhìn thấy một nửa snapshot khi save lỗi.
- [ ] Có giải pháp riêng chống lost update khi nhiều request cùng conversation.
- [ ] Có trạng thái/điều phối ngăn writer cũ ghi lại sau khi xóa.
- [ ] Backend đã được test qua restart, migration, lỗi mạng và dữ liệu Unicode.
- [ ] Phân quyền trước mọi thao tác read/write/delete/list ID ở service.
- [ ] Có chính sách xóa/retention cho chat memory, semantic vector, history, log và backup.
- [ ] Có theo dõi chi phí token/DB, không log nguyên nội dung riêng tư.

### Nguồn chính thức

- [Spring AI 2.0.1 — Javadoc ChatMemoryRepository: saveAll thay thế snapshot](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI 2.0.1 — Javadoc MessageWindowChatMemory](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI 2.0.1 — Javadoc InMemoryChatMemoryRepository](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/InMemoryChatMemoryRepository.html)
- [Spring AI 2.0.1 — Javadoc JdbcChatMemoryRepository](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/repository/jdbc/JdbcChatMemoryRepository.html)
- [Spring AI 2.0 — Chat Memory: sự khác nhau giữa memory và repository](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — Upgrade Notes: Mongo ordering và JDBC sequence_id](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI — Source MessageWindowChatMemory.java: read/process/saveAll/clear](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java)
- [Spring AI — Tool Calling và giới hạn lưu tool messages của repository truyền thống](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Upgrading to 2.1.0 và Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html)

**Ghi chú phiên bản:** từ Spring AI **2.1.0**, các interface `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor` và các repository truyền thống được đánh dấu **deprecated**, dự kiến loại bỏ ở **3.0.0**. Session Memory tách event log append-only khỏi view dùng cho model và có contract lưu trữ khác. Nếu mới phát triển hệ thống đòi hỏi lưu mọi lượt, tool events hoặc bảo toàn event qua nhiều instance, nên cân nhắc session architecture ngay từ đầu; **không** giả định có thể đổi tên interface mà giữ nguyên serializer/schema cũ.

**Kết luận:** Tùy biến `ChatMemoryRepository` thành công nghĩa là **`saveAll` thay thế chính xác**, **`findByConversationId` trả đúng thứ tự và vai trò**, **`deleteByConversationId` chỉ xóa đúng hội thoại**. Ba điều này là nền tảng để `MessageWindowChatMemory` và `ChatClient` hoạt động nhất quán, nhưng chưa đủ cho transaction xuyên request, đồng thời ghi, quyền riêng tư hay lịch sử đầy đủ. Hãy kiểm thử contract độc lập, kiểm thử backend thật và thiết kế các bảo đảm vận hành còn thiếu ở đúng lớp.


