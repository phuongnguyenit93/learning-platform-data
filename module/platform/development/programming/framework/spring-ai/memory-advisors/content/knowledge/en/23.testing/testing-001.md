# Kiểm thử add, get, clear bằng repository trong bộ nhớ trong Spring AI

## 1. Tình huống: làm sao biết chatbot thực sự nhớ đúng?

Bạn đang xây dựng một trợ lý học Java với `ChatClient` và `MessageChatMemoryAdvisor`. Sau hai lượt hỏi–đáp, bạn muốn chắc chắn rằng:

- Lượt mới được **thêm đúng conversation**.
- `get` trả lại message theo **đúng thứ tự và vai trò**.
- `clear` chỉ xóa cuộc trò chuyện được chọn.
- Những cuộc trò chuyện khác không bị lẫn dữ liệu.
- Cửa sổ `MessageWindowChatMemory` loại thông điệp cũ theo chính sách.
- Test không cần gọi ChatModel bên ngoài, không cần API key và không cần cài cơ sở dữ liệu.

Giải pháp phù hợp là tạo một `InMemoryChatMemoryRepository` riêng cho mỗi bài test, dùng `MessageWindowChatMemory` làm đối tượng cần kiểm thử rồi gọi trực tiếp `add`, `get`, `clear`.

Đây là bài **“Kiểm thử add, get, clear bằng repository trong bộ nhớ”** thuộc chương **Kiểm thử** của module **SPRING_AI_MEMORY_ADVISORS**. Phạm vi module là học quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; thực hành lưu/truy xuất message, giới hạn cửa sổ ngữ cảnh, kết hợp bộ nhớ ngữ nghĩa từ Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

**Trọng tâm:** kiểm thử **hợp đồng memory cục bộ** bằng repository trong bộ nhớ. Đây là nền móng để sau đó kiểm thử Advisor hoặc database bền vững; không nên đưa ChatModel vào mọi test của `ChatMemory`.

### Kết quả học tập

Hoàn thành bài, bạn có thể:

1. Tạo `InMemoryChatMemoryRepository` và `MessageWindowChatMemory` đúng package/API Spring AI.
2. Viết JUnit 5 test cho `add(String, Message)` và `add(String, List<Message>)`.
3. Kiểm tra `get` bằng cả **số lượng, nội dung, role và thứ tự**.
4. Viết test cho `clear`, bao gồm sự cô lập giữa các `conversationId`.
5. Phân biệt `ChatMemory.add(...)` (chính sách memory) với `ChatMemoryRepository.saveAll(...)` (ghi thay thế trạng thái).
6. Kiểm thử `SystemMessage` mới nhất và eviction theo ranh giới lượt, theo phiên bản hỗ trợ.
7. Tránh test phụ thuộc dữ liệu cũ, kết quả ngẫu nhiên, API model và độ bền không tồn tại của kho in-memory.
8. Biết khi nào cần thêm integration test với `ChatClient`, repository database thực và vector memory.

## 2. Phân biệt ba thứ đang kiểm thử

```mermaid
flowchart TD
    T[JUnit 5 test] --> M[ChatMemory: MessageWindowChatMemory]
    M --> P[Chính sách giới hạn cửa sổ]
    P --> R[ChatMemoryRepository: InMemoryChatMemoryRepository]
    R --> H[(ConcurrentHashMap trong JVM)]
    A[MessageChatMemoryAdvisor] -. "Chỉ dùng ở integration test" .-> M
    C[ChatClient] -. "Test riêng khi cần" .-> A
    L[ChatModel] -. "Không cần cho add/get/clear unit tests" .-> C
```

| Thành phần | Vai trò | Ta xác minh gì? |
| --- | --- | --- |
| `ChatMemory` | Hợp đồng quản lý lịch sử theo conversation ID | `add`, `get`, `clear` và quy tắc nhớ |
| `MessageWindowChatMemory` | Implementation giới hạn cửa sổ message | Khi thêm nhiều message, phần nào còn lại |
| `ChatMemoryRepository` | Giao diện lưu/truy xuất trạng thái memory | `findByConversationId`, `saveAll`, `deleteByConversationId` |
| `InMemoryChatMemoryRepository` | Implementation repository lưu trong RAM | Test nhanh, độc lập với JDBC/Mongo/Redis |
| `MessageChatMemoryAdvisor` | Tự nạp/ghi history khi `ChatClient` chạy | Test integration của Advisor, không phải unit test repository |
| `ChatClient`/`ChatModel` | Chuẩn bị prompt/gọi model | Test riêng cho việc truyền `conversationId` và thực tế model nhận gì |

**Không nên gọi tất cả là “kiểm thử memory” rồi dùng cùng một assertion.** Test trực tiếp repository chủ yếu xác minh *storage contract*; test qua `MessageWindowChatMemory` xác minh *chính sách*; test qua `ChatClient` xác minh *hành vi Advisor chain*.

## 3. Các API Spring AI cần biết

Theo Javadoc dòng `ChatMemory` legacy, các method chính:

```java
public interface ChatMemory {
    void add(String conversationId, List<Message> messages);
    default void add(String conversationId, Message message) { /* ... */ }
    List<Message> get(String conversationId);
    void clear(String conversationId);
}
```

Đây là **chữ ký rút gọn** để giải thích, không phải mã thay thế file interface của thư viện. `add(id, Message)` là overload mặc định giúp thêm một message; implementation chính xử lý `List<Message>`.

Ở tầng repository:

```java
public interface ChatMemoryRepository {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

Phân biệt quan trọng:

- `ChatMemory.add` có ý nghĩa **thêm message theo chính sách nhớ**.
- `ChatMemoryRepository.saveAll` có ý nghĩa **thay toàn bộ danh sách đang lưu của conversation bằng danh sách cung cấp**, không phải append.
- `ChatMemory.get` trả **những gì policy đang giữ**, không nhất thiết toàn transcript.
- `ChatMemory.clear` xóa memory theo đúng ID tại backend tương ứng.

### Import đúng package

Ở dòng API Spring AI 2.1 đang được tài liệu/Javadoc mô tả:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
```

**Đặc biệt:** `InMemoryChatMemoryRepository` và `ChatMemoryRepository` ở package `org.springframework.ai.chat.memory`, **không** phải `org.springframework.ai.chat.memory.repository`. Những backend JDBC/Mongo/Redis có package riêng dưới `...memory.repository...`, vì vậy rất dễ nhầm.

Các import message thông dụng:

```java
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
```

## 4. Vì sao chọn repository trong bộ nhớ cho unit test?

`InMemoryChatMemoryRepository` lưu dữ liệu bằng `ConcurrentHashMap` trong JVM, không cần database độc lập.

**Ưu điểm:**

- Nhanh, khởi tạo trực tiếp bằng `new`.
- Không yêu cầu Docker, Flyway, JDBC URL hay API key.
- Mỗi test có thể tạo repository mới để giữ dữ liệu độc lập.
- Có thể đọc trạng thái repository ngay sau `ChatMemory.add/get/clear`.
- Phù hợp cho những case chức năng mang tính xác định.

**Giới hạn:**

- Dữ liệu **mất khi JVM/process kết thúc**.
- Không kiểm tra SQL transaction, persistence qua restart, TTL của Redis, schema Mongo hoặc cơ chế replication.
- `ConcurrentHashMap` không tự biến toàn bộ chuỗi read–modify–write thành atomic transaction.
- Không chứng minh hành vi serializer/tool messages của một repository khác.
- Không kiểm thử security authorization nếu ứng dụng chưa dựng lớp phân quyền.
- Không dùng để khẳng định hiệu năng production hoặc độ bền backup.

Vì vậy test in-memory là **tầng đầu tiên**, không phải phương pháp kiểm chứng thay thế mọi backend.

## 5. Chuẩn bị dependency và môi trường test

Cần một dự án Java tương thích với phiên bản Spring AI mà bạn đang dùng, JUnit Jupiter và những class memory từ Spring AI dependency đã được đưa vào classpath.

Ví dụ phần khai báo test của Maven:

```xml
<dependencies>
    <!-- Ứng dụng đã khai báo Spring AI dependency chứa ChatMemory,
         MessageWindowChatMemory và InMemoryChatMemoryRepository,
         sử dụng version được Spring AI BOM quản lý. -->

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Với Spring Boot thường có thể dùng `spring-boot-starter-test` để nhận JUnit 5 và các thư viện kiểm thử cần thiết. Dự án phải đồng bộ phiên bản Java/Spring Boot/Spring AI BOM; không ghép riêng JAR từ những dòng API khác nhau.

**Không cần `@SpringBootTest` chỉ để kiểm thử `add/get/clear`**. Các test ở bài này khởi tạo trực tiếp object Java và không gọi model hay container Spring. Cách đó giúp bài test nhanh, tránh startup application context không cần thiết.

Nếu IDE không nhận các class, trước tiên kiểm tra:

1. Phiên bản Spring AI và dependency trong dự án.
2. Package import đúng như mục 3.
3. Test source set và Maven Surefire/JUnit Platform.
4. Có đang nâng lên nhánh API Session Memory thay cho legacy không?

Không sửa code theo tên class suy đoán khi IDE báo không có; hãy đọc Javadoc của BOM thực tế.

## 6. Fixture chuẩn: tạo một repository mới cho mỗi test

Sử dụng JUnit 5 `@BeforeEach`:

```java
import org.junit.jupiter.api.BeforeEach;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

class ChatMemoryBasicsTest {

    private ChatMemoryRepository repository;
    private ChatMemory memory;

    @BeforeEach
    void setUp() {
        repository = new InMemoryChatMemoryRepository();

        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    // Các phương thức @Test sẽ nằm ở dưới.
}
```

### Vì sao không dùng một repository static cho cả test suite?

```java
// KHÔNG NÊN trong bộ test cần độc lập dữ liệu.
static final ChatMemoryRepository SHARED =
        new InMemoryChatMemoryRepository();
```

Các test chạy nối tiếp hoặc song song có thể dùng cùng conversation ID và làm ảnh hưởng nhau. Một test gọi `clear` có thể xóa dữ liệu test khác; một test kiểm tra eviction có thể dựa nhầm trên lịch sử đã được test trước thêm vào.

**Quy tắc:** tạo repository mới trong `@BeforeEach` hoặc ngay trong từng test. Không dựa vào thứ tự chạy test, không dùng dữ liệu thật và không dựa vào Spring context cache để coi RAM tự reset.

## 7. Bài test đầu tiên: add một UserMessage, rồi get

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import java.util.List;

class AddAndGetTest {

    private final ChatMemory memory =
            MessageWindowChatMemory.builder()
                    .chatMemoryRepository(
                            new InMemoryChatMemoryRepository())
                    .maxMessages(10)
                    .build();

    @Test
    void addSingleUserMessageThenGet() {
        String id = "test-add-one";

        memory.add(id, new UserMessage("Xin chào Spring AI"));

        List<Message> actual = memory.get(id);

        assertEquals(1, actual.size());
        assertInstanceOf(UserMessage.class, actual.get(0));
        assertEquals("Xin chào Spring AI", actual.get(0).getText());
    }
}
```

**Ba assertion có ba nhiệm vụ khác nhau:**

- `assertEquals(1, actual.size())` kiểm tra số message.
- `assertInstanceOf(UserMessage.class, ...)` kiểm tra **vai trò**.
- `assertEquals(..., getText())` kiểm tra **nội dung**.

Chỉ kiểm tra `getText()` mà không kiểm tra loại message có thể bỏ qua lỗi một assistant bị lưu sai thành user.

### Test có cần ChatClient không?

**Không.** Đây là test trực tiếp `ChatMemory`. Nếu bạn thêm `ChatClient`, stub model hoặc Advisor vào đây, test trở nên phức tạp mà không làm rõ contract `add/get`.

## 8. Kiểm thử add danh sách và giữ đúng trình tự

`ChatMemory.add(id, List<Message>)` thêm một nhóm message theo thứ tự đã cung cấp.

```java
@Test
void addListPreservesUserAssistantOrder() {
    String id = "test-pair-order";

    memory.add(id, List.of(
            new UserMessage("U1: Java là gì?"),
            new AssistantMessage("A1: Java là một ngôn ngữ lập trình."),
            new UserMessage("U2: Spring AI dùng để làm gì?"),
            new AssistantMessage("A2: Tích hợp AI vào ứng dụng Spring.")
    ));

    List<Message> history = memory.get(id);

    assertEquals(4, history.size());

    assertInstanceOf(UserMessage.class, history.get(0));
    assertEquals("U1: Java là gì?", history.get(0).getText());

    assertInstanceOf(AssistantMessage.class, history.get(1));
    assertEquals(
            "A1: Java là một ngôn ngữ lập trình.",
            history.get(1).getText()
    );

    assertInstanceOf(UserMessage.class, history.get(2));
    assertEquals("U2: Spring AI dùng để làm gì?",
            history.get(2).getText());

    assertInstanceOf(AssistantMessage.class, history.get(3));
    assertEquals(
            "A2: Tích hợp AI vào ứng dụng Spring.",
            history.get(3).getText()
    );
}
```

Đoạn test giả định `memory` là fixture ở mục 6 (hoặc biến tương đương trong lớp test hiện tại).

**Điểm cần nhớ:** repository trả danh sách theo trật tự hội thoại, không phải theo mức độ liên quan semantic như Vector Store. Đảo vị trí U2/A2 là lỗi ngữ cảnh ngay cả khi tất cả text vẫn còn.

## 9. Thêm message qua nhiều lần gọi không được ghi đè lịch sử

Với `ChatMemory.add`, lần thêm tiếp theo phải nối thêm message vào trạng thái đang lưu (trong giới hạn policy).

```java
@Test
void twoAddCallsAppendWithinWindow() {
    String id = "test-two-adds";

    memory.add(id, List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1")
    ));

    memory.add(id, List.of(
            new UserMessage("U2"),
            new AssistantMessage("A2")
    ));

    List<Message> actual = memory.get(id);

    assertEquals(4, actual.size());
    assertEquals("U1", actual.get(0).getText());
    assertEquals("A1", actual.get(1).getText());
    assertEquals("U2", actual.get(2).getText());
    assertEquals("A2", actual.get(3).getText());
}
```

Nếu test cho ra đúng hai message U2/A2, có thể bạn đang **gọi `repository.saveAll(...)` trực tiếp**, chứ không đi qua `ChatMemory.add(...)`; hoặc một custom memory triển khai sai.

### Hai tầng có semantics khác nhau

```text
ChatMemory.add("A", [U1,A1])
  -> Repo state: [U1,A1]

ChatMemory.add("A", [U2,A2])
  -> Repo state: [U1,A1,U2,A2] (nếu chưa chạm window)

Repository.saveAll("A", [U3,A3])
  -> Repo state: [U3,A3] (thay thế danh sách)
```

Đừng sử dụng method `saveAll` như thể nó là `append` của event log.

## 10. Kiểm thử clear: xóa một hội thoại và đọc lại

```java
@Test
void clearRemovesConversationHistory() {
    String id = "test-clear";

    memory.add(id, List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1")
    ));

    assertEquals(2, memory.get(id).size());

    memory.clear(id);

    assertEquals(0, memory.get(id).size());
    assertEquals(0, repository.findByConversationId(id).size());
}
```

Kết quả kỳ vọng: `get(id)` trả danh sách rỗng; trạng thái repository cho ID đó cũng rỗng.

**Giới hạn của assertion:** ta chỉ xác nhận trạng thái của **repository trong RAM**. Test không chứng minh đã xóa thông tin khỏi snapshot, cache ngoài, Vector Store, log hay provider.

### Clear khác eviction

- `clear(id)` là thao tác **chủ động xóa** memory của ID.
- Eviction do `maxMessages` là thao tác **tự giới hạn kích thước** khi thêm message.
- Cả hai chỉ tác động lên dữ liệu memory của backend cụ thể; chúng không tương đương một yêu cầu “xóa toàn bộ dữ liệu cá nhân”.

## 11. Clear hai lần: nên xác minh trạng thái cuối, không giả định mọi backend

```java
@Test
void clearingAlreadyEmptyMemoryStaysEmpty() {
    String id = "test-clear-again";

    memory.clear(id);
    assertEquals(0, memory.get(id).size());

    memory.add(id, new UserMessage("U1"));
    memory.clear(id);
    memory.clear(id);

    assertEquals(0, memory.get(id).size());
}
```

Với `InMemoryChatMemoryRepository`, xóa ID chưa có dữ liệu và xóa lặp là thao tác đơn giản. Test này hữu ích cho việc xác nhận trạng thái cuối cùng.

Tuy nhiên, **không suy ra mọi repository bên ngoài đều có cùng lỗi/timeout/idempotency**. Một backend mạng có thể báo lỗi sau khi đã xóa thành công nhưng chưa gửi ACK. Integration test theo backend là bước kế tiếp nếu cần bảo đảm xóa nghiêm ngặt.

## 12. Cô lập dữ liệu giữa hai conversation ID

Lỗi phổ biến nhất của ứng dụng nhiều người dùng là dùng chung một conversation ID cho nhiều cuộc hội thoại.

```java
@Test
void differentConversationIdsAreIsolated() {
    String alpha = "test-alpha";
    String beta = "test-beta";

    memory.add(alpha, List.of(
            new UserMessage("Alpha hỏi về JDBC"),
            new AssistantMessage("Alpha chọn PostgreSQL")
    ));

    memory.add(beta, List.of(
            new UserMessage("Beta hỏi về Redis"),
            new AssistantMessage("Beta chọn Redis")
    ));

    List<Message> a = memory.get(alpha);
    List<Message> b = memory.get(beta);

    assertEquals(2, a.size());
    assertEquals(2, b.size());

    assertEquals("Alpha hỏi về JDBC", a.get(0).getText());
    assertEquals("Beta hỏi về Redis", b.get(0).getText());

    memory.clear(alpha);

    assertEquals(0, memory.get(alpha).size());
    assertEquals(2, memory.get(beta).size());
    assertEquals("Beta chọn Redis",
            memory.get(beta).get(1).getText());
}
```

**Test này xác nhận scoping theo string key**, chứ không xác nhận quyền truy cập. Nếu user Alpha biết ID của Beta và backend không có authorization, Alpha vẫn có thể yêu cầu đọc/xóa memory Beta. Khi kiểm thử endpoint thật, phải có test phân quyền chạy **trước** Memory Advisor/repository.

## 13. Repository in-memory lưu trạng thái theo chính instance

Tạo hai repository khác nhau:

```java
ChatMemoryRepository first = new InMemoryChatMemoryRepository();
ChatMemoryRepository second = new InMemoryChatMemoryRepository();

ChatMemory memoryA = MessageWindowChatMemory.builder()
        .chatMemoryRepository(first)
        .maxMessages(10)
        .build();

ChatMemory memoryB = MessageWindowChatMemory.builder()
        .chatMemoryRepository(second)
        .maxMessages(10)
        .build();

memoryA.add("same-id", new UserMessage("Chỉ A có"));
```

Kỳ vọng:

```java
assertEquals(1, memoryA.get("same-id").size());
assertEquals(0, memoryB.get("same-id").size());
```

Điểm quan trọng: `"same-id"` là khóa trong **hai kho in-memory độc lập**. Một test tạo repository mới sẽ không thấy dữ liệu của repository khác, dù dùng cùng conversation ID.

### Khi hai ChatMemory dùng chung repository

Nếu tạo **hai `MessageWindowChatMemory` khác nhau nhưng cùng một instance repository**, chúng sẽ thấy cùng trạng thái theo ID, miễn không có cơ chế cache riêng và đã hoàn tất thao tác ghi đồng bộ. Điều đó hữu ích để kiểm tra việc thay instance `ChatMemory` có làm mất dữ liệu đang nằm trong repository hay không.

Nó **không** chứng minh dữ liệu sẽ tồn tại khi tiến trình JVM restart.

## 14. Kiểm thử trực tiếp ChatMemoryRepository

Để phân biệt repository contract, tạo test độc lập:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

class InMemoryRepositoryContractTest {

    @Test
    void saveAllReplacesRatherThanAppends() {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        String id = "repo-replace-test";

        repository.saveAll(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));

        repository.saveAll(id, List.of(
                new UserMessage("U2")
        ));

        var actual = repository.findByConversationId(id);

        assertEquals(1, actual.size());
        assertEquals("U2", actual.get(0).getText());
    }

    @Test
    void deleteByConversationIdRemovesOnlyTarget() {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        repository.saveAll("A", List.of(new UserMessage("A")));
        repository.saveAll("B", List.of(new UserMessage("B")));

        repository.deleteByConversationId("A");

        assertTrue(repository.findByConversationId("A").isEmpty());
        assertEquals("B", repository.findByConversationId("B")
                .get(0).getText());
    }
}
```

Các test này **không kiểm tra eviction** vì `MessageWindowChatMemory` không tham gia. Thay vào đó, chúng cho phép khẳng định repo đã ghi thay thế, đọc và xóa theo ID đúng như giao diện `ChatMemoryRepository`.

## 15. Kiểm thử findConversationIds với phạm vi rõ ràng

`ChatMemoryRepository.findConversationIds()` trả danh sách các conversation ID hiện có theo implementation:

```java
@Test
void repositoryListsStoredConversationIds() {
    ChatMemoryRepository repository =
            new InMemoryChatMemoryRepository();

    repository.saveAll("test-B", List.of(new UserMessage("B")));
    repository.saveAll("test-A", List.of(new UserMessage("A")));

    List<String> ids = repository.findConversationIds();

    assertTrue(ids.contains("test-A"));
    assertTrue(ids.contains("test-B"));
}
```

**Không assert** `ids.equals(List.of("test-A", "test-B"))` trừ khi contract cam kết thứ tự. `ConcurrentHashMap` không cung cấp thứ tự duyệt ổn định phù hợp để kiểm tra chronology của các **conversation IDs**.

Thứ tự của **message bên trong một conversation** lại là vấn đề khác: nó cần được kiểm tra vì model phụ thuộc vào role và chronology.

## 16. Test SystemMessage: thay chính sách cũ bằng chính sách mới

Tài liệu `MessageWindowChatMemory` mô tả `SystemMessage` đặc biệt: khi thêm system message mới, các system messages trước được thay thế; khi eviction cần loại message khác, system message được ưu tiên giữ.

```java
@Test
void mostRecentSystemMessageReplacesPreviousSystem() {
    String id = "test-system-replacement";

    memory.add(id, List.of(
            new SystemMessage("Chính sách V1"),
            new UserMessage("U1"),
            new AssistantMessage("A1")
    ));

    memory.add(id, new SystemMessage("Chính sách V2"));

    List<Message> result = memory.get(id);

    long systemCount = result.stream()
            .filter(SystemMessage.class::isInstance)
            .count();

    assertEquals(1, systemCount);
    assertTrue(result.stream()
            .anyMatch(m -> m instanceof SystemMessage
                    && "Chính sách V2".equals(m.getText())));
    assertFalse(result.stream()
            .anyMatch(m -> m instanceof SystemMessage
                    && "Chính sách V1".equals(m.getText())));
}
```

Không nên chỉ kiểm tra danh sách có chuỗi `"Chính sách V2"`. Cần kiểm tra cả **SystemMessage role**, vì nội dung text của user không thể được tự xem là instruction có mức ưu tiên cao.

### Security boundary

Bài test ở tầng memory chỉ kiểm tra **cách lưu role**. Nó không chứng minh user không thể chèn một `SystemMessage` qua endpoint ứng dụng. Tầng nhập liệu phải chỉ cho ứng dụng tin cậy tạo system instruction; các message do người dùng cung cấp phải giữ role user.

## 17. Test eviction theo ranh giới lượt, không cắt giữa lời hỏi–đáp

Với dòng Spring AI có **turn-boundary eviction**, một lượt bắt đầu tại `UserMessage` và chứa tất cả những message tiếp theo đến trước `UserMessage` kế tiếp. Khi cửa sổ quá nhỏ, `MessageWindowChatMemory` loại **toàn bộ lượt cũ**, tránh giữ lẻ một phần lượt.

### Ví dụ sáu message với cửa sổ năm

```text
Trước eviction:
  U1, A1, U2, A2, U3, A3
maxMessages = 5

Cắt đúng theo số message sẽ thành:
  A1, U2, A2, U3, A3    <-- bắt đầu bằng assistant lẻ

Eviction theo ranh giới lượt:
  U2, A2, U3, A3        <-- bốn message, hai lượt nguyên vẹn
```

Một test theo tài liệu phiên bản hỗ trợ:

```java
@Test
void evictionKeepsWholeTurns() {
    ChatMemory tiny = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

    String id = "test-turn-eviction";

    tiny.add(id, List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1"),
            new UserMessage("U2"),
            new AssistantMessage("A2"),
            new UserMessage("U3"),
            new AssistantMessage("A3")
    ));

    List<Message> actual = tiny.get(id);

    assertEquals(4, actual.size());
    assertEquals("U2", actual.get(0).getText());
    assertEquals("A2", actual.get(1).getText());
    assertEquals("U3", actual.get(2).getText());
    assertEquals("A3", actual.get(3).getText());
}
```

**Điểm phụ thuộc phiên bản:** tài liệu các dòng hiện hành mô tả turn-boundary eviction. Nếu dùng phiên bản cũ chưa áp dụng hoặc có implementation riêng, phải điều chỉnh kỳ vọng theo hợp đồng/Javadoc của version thực tế, không sửa test để “ép” một hành vi chưa được hỗ trợ.

## 18. SystemMessage và cửa sổ giới hạn: test độc lập

Một test khác cần chắc chắn system instruction không biến mất chỉ vì các lượt hội thoại cũ bị loại:

```java
@Test
void systemMessageSurvivesWindowEviction() {
    ChatMemory tiny = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

    String id = "test-system-eviction";

    tiny.add(id, new SystemMessage("Chỉ dẫn hệ thống do app quản lý."));
    tiny.add(id, List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1"),
            new UserMessage("U2"),
            new AssistantMessage("A2"),
            new UserMessage("U3"),
            new AssistantMessage("A3")
    ));

    List<Message> result = tiny.get(id);

    assertTrue(result.stream()
            .anyMatch(m -> m instanceof SystemMessage
                    && m.getText().contains("do app quản lý")));

    assertTrue(result.size() <= 5);
}
```

**Không khẳng định** `result.size()==5` vì số message sau eviction có thể ít hơn `maxMessages` do phải giữ nguyên ranh giới lượt. Với tool calls, một lượt lớn hơn limit thậm chí có thể bị loại toàn bộ theo policy phiên bản.

## 19. Kiểm thử một conversation mới chưa có history

```java
@Test
void unknownConversationReturnsEmptyHistory() {
    String notCreated = "test-new-conversation";

    assertTrue(memory.get(notCreated).isEmpty());
}
```

Đây là test đơn giản nhưng quan trọng: code gọi `get` không nên mặc định luôn có ít nhất một message.

### Tránh nhầm rỗng với bị từ chối truy cập

Trong test trực tiếp `ChatMemory`, một ID chưa có dữ liệu trả rỗng. Trong API production, **một ID của người khác không được biến thành “hội thoại rỗng” chỉ vì thiếu authorization**. Phải kiểm tra ownership trước `get`; không dùng dữ liệu rỗng làm chứng minh rằng người dùng có quyền.

## 20. Kiểm thử list rỗng, dữ liệu null và conversation ID sai

Nên phân biệt các loại input:

| Input | Điều cần xác minh | Có nên cố định một exception? |
| --- | --- | --- |
| `memory.add(id, List.of())` | Không tạo message không cần thiết | Hành vi cụ thể theo implementation/version |
| `memory.get(id)` với ID mới | Danh sách rỗng | Có thể assert trực tiếp |
| `memory.clear(id)` với ID mới | Kết quả cuối rỗng | Với in-memory có thể assert |
| `id=null` hoặc `id=""` | Ứng dụng phải từ chối trước memory | Không nên coi repository là lớp authorization/validation duy nhất |
| Danh sách chứa `null` | Validation rõ ràng ở service | `List.of` vốn không cho null; đừng kết luận hành vi repository từ đó |
| Message rỗng text | Kiểm tra policy nội dung của ứng dụng | Có thể vẫn là Message hợp lệ tùy use case |
| Message quá dài | Đánh giá memory window và token budget | `maxMessages` không đo token |

Nếu đang viết một **custom ChatMemory**, bạn có thể định nghĩa rõ `IllegalArgumentException` cho ID rỗng và viết test cho hợp đồng đó. Với implementation framework, không nên mặc định một exception cụ thể trước khi kiểm tra Javadoc/mã nguồn của bản dùng.

## 21. Tạo test giúp học viên nhìn thấy trạng thái sau từng bước

Một bài test theo kiểu Arrange → Act → Assert có thể dùng chuỗi thao tác:

```text
Arrange:
  repository = new InMemoryChatMemoryRepository()
  memory = MessageWindowChatMemory(maxMessages=10)
  id = "demo-A"

Act 1:
  add(id, User("U1"))
Assert 1:
  get(id) == [User("U1")]

Act 2:
  add(id, Assistant("A1"))
Assert 2:
  get(id) == [User("U1"), Assistant("A1")]

Act 3:
  clear(id)
Assert 3:
  get(id).isEmpty()
```

### Mỗi assertion có mục đích

- Sau `Act 1`, kiểm tra trạng thái tối thiểu đã được thêm.
- Sau `Act 2`, kiểm tra **append** và chronology.
- Sau `Act 3`, kiểm tra xóa theo ID.
- Trong suốt test, không gọi ChatModel, vì việc tạo response A1 ở đây là **fixture**, không phải dự đoán của mô hình.

Nếu bài học chỉ cần chứng minh add/get/clear, trình tự này đã là một smoke test tốt; các mục tiếp theo tăng khả năng phát hiện regression.

## 22. Test repository có thể độc lập với policy của memory

Xét hai kiểm thử:

```java
// Test A: repository direct
repository.saveAll(id, List.of(new UserMessage("U1")));
repository.saveAll(id, List.of(new UserMessage("U2")));
assertEquals(1, repository.findByConversationId(id).size());
```

```java
// Test B: ChatMemory
memory.add(id, new UserMessage("U1"));
memory.add(id, new UserMessage("U2"));
assertEquals(2, memory.get(id).size());
```

Nếu dùng cùng fixture/ID trong một test, trạng thái đầu có thể đã chứa U2; vì vậy khi so sánh A/B, hãy dùng **hai repository mới** hoặc hai ID cô lập.

Kết luận không phải là hai method mâu thuẫn, mà chúng có **mức trừu tượng khác nhau**:

- `saveAll`: một thao tác ghi lại toàn bộ danh sách.
- `add`: thêm message rồi áp dụng policy.
- `get`: đọc trạng thái đã được policy giữ lại.

## 23. Khi nào cần assert cả repository và memory?

Trong những test cơ bản:

```java
memory.add(id, new UserMessage("U1"));

assertEquals(1, memory.get(id).size());
assertEquals(1, repository.findByConversationId(id).size());
```

Điều này chứng minh implementation `ChatMemory` đang sử dụng **repository đã được truyền vào**.

Tuy nhiên, không cần lặp assertion trực tiếp repository trong mọi test: nếu test quá phụ thuộc chi tiết lưu trữ, việc thay `ChatMemory` implementation hoặc thêm một lớp cache có thể làm test khó bảo trì dù hợp đồng `get` vẫn đúng.

**Phân lớp test:**

- Policy tests assert qua `ChatMemory.get`.
- Adapter/repository tests assert `findByConversationId`.
- Một vài integration tests assert hai phía và dữ liệu thực model nhận.

## 24. Nếu muốn kiểm thử ChatClient, nên tách thành lớp test khác

Mục tiêu bài là memory API. Nhưng trong ứng dụng thật, `MessageChatMemoryAdvisor` có thể tự gọi `ChatMemory.get`/`add` khi chạy `ChatClient`.

Đường gọi:

```java
String answer = chatClient.prompt()
        .user("Nhắc lại lựa chọn database trước đây.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
```

Ở các phiên bản Spring AI hiện đại, tên key Advisor có thể là `MemoryAdvisor.CONVERSATION_ID`; kiểm tra API theo BOM thực tế.

**Không dùng đoạn trên thay thế test add/get/clear:** nó cần model hoặc stub model, có thể kích hoạt nhiều Advisor và phụ thuộc lifecycle. Nếu mục tiêu là xác minh history thực gửi model, hãy viết một **integration test riêng** với fake/stub ChatModel để inspect `Prompt`, rồi kiểm tra nội dung repository sau lời gọi.

### Ba loại lỗi ở tầng Advisor không được test memory trực tiếp phát hiện

1. Quên truyền `conversationId` ở request.
2. Advisor được gắn hai lần, khiến history và message ghi trùng.
3. Một Advisor khác short-circuit hoặc thay prompt, ảnh hưởng việc memory được đọc/ghi.

Bởi vậy unit test memory đạt không có nghĩa pipeline ChatClient production tự động đúng.

## 25. Đừng cố dùng LLM để “chứng minh” add/get/clear

Một phản mẫu kiểm thử:

```text
Given:
  User: "Tôi chọn PostgreSQL."

When:
  Hỏi model "Tôi chọn gì?"

Then:
  Model trả "PostgreSQL" -> kết luận memory hoạt động.
```

Model có thể suy đoán từ prompt hiện tại, cached response hoặc kiến thức ngoài. Ngược lại, model có thể trả sai dù memory đã lưu đúng. Kết quả một lần gọi mô hình **không có tính xác định cao** để xác minh repository.

Muốn test memory, hãy assert:

```java
List<Message> messages = memory.get(conversationId);

assertEquals(1, messages.size());
assertInstanceOf(UserMessage.class, messages.get(0));
assertEquals("Tôi chọn PostgreSQL.", messages.get(0).getText());
```

Sau đó, khi cần, mới kiểm thử tích hợp model với stub/tracing độc lập.

## 26. Kiểm thử dữ liệu không bị mất khi thay ChatMemory instance cùng repository

Một test hữu ích:

```java
@Test
void twoMemoryInstancesShareOneRepositoryState() {
    ChatMemoryRepository shared =
            new InMemoryChatMemoryRepository();

    ChatMemory first = MessageWindowChatMemory.builder()
            .chatMemoryRepository(shared)
            .maxMessages(10)
            .build();

    first.add("test-same-repository", new UserMessage("U1"));

    ChatMemory second = MessageWindowChatMemory.builder()
            .chatMemoryRepository(shared)
            .maxMessages(10)
            .build();

    assertEquals(1, second.get("test-same-repository").size());
    assertEquals("U1", second.get("test-same-repository")
            .get(0).getText());
}
```

Điều được chứng minh: trạng thái nằm trong **shared repository instance** thay vì nằm riêng trong object `MessageWindowChatMemory`.

Điều **không** được chứng minh: dữ liệu sẽ sống sót sau restart vì repository chỉ là một object ở RAM của JVM.

## 27. Cảnh báo concurrency: ConcurrentHashMap không đồng nghĩa atomic turn

`InMemoryChatMemoryRepository` dùng `ConcurrentHashMap` cho storage map, nhưng một lần `ChatMemory.add` có thể gồm:

```text
Thread A: findByConversationId(C) -> H
Thread B: findByConversationId(C) -> H

Thread A: merge(H, U_A) -> HA
Thread B: merge(H, U_B) -> HB

Thread A: saveAll(C, HA)
Thread B: saveAll(C, HB)

Final state = HB   -> A có thể bị mất
```

Test cơ bản chạy tuần tự không phát hiện vấn đề này.

### Khi nào thêm concurrency test?

Nếu ứng dụng cho hai request cùng conversation ID chạy đồng thời, hãy có integration test riêng:

- Dùng `CountDownLatch`/`CyclicBarrier` hoặc repository test có hook để điều phối interleaving.
- Gây tình huống A/B cùng đọc trước khi một bên ghi.
- Kiểm tra mất lượt, thứ tự, optimistic concurrency hoặc queue theo conversation.
- Không dựa vào `Thread.sleep(...)` để hy vọng race tự xảy ra.
- Nếu có nhiều replica, test ngoài phạm vi một JVM.

**Không biến concurrency unit test thành test flaky**. Thiết kế một harness điều phối có tính xác định hoặc kiểm thử repository với transaction/version thật.

## 28. Test dữ liệu đa tenant: string key không phải authorization

`ChatMemory` nhận `conversationId`, không nhận principal hay tenant object trong API cơ bản. Vì vậy `memory.get("thread-B")` ở unit test trực tiếp **không có nghĩa caller được phép đọc conversation B**.

Một production service cần:

```text
Authenticated principal
  -> Resolve tenant
  -> Validate ownership(conversationId)
  -> Call ChatMemory.get/add/clear
```

Test ở tầng service nên bao gồm:

| Tình huống | Kỳ vọng |
| --- | --- |
| User A đọc thread của A | Được phép |
| User A đọc thread của B | Từ chối **trước khi gọi repository** |
| User A xóa thread của B | Từ chối; B vẫn có dữ liệu |
| Hai tenant có cùng ID từ client | Mapping thành key nội bộ không trùng |
| Thiếu principal/ownership metadata | Fail closed |
| User đổi conversation ID giữa request | Validate lại cho mỗi lần |

Không dùng một ID cố định `"default"` cho mọi người dùng trong production. Test repository trong bộ nhớ không thay thế authorization test.

## 29. In-memory không phải phương án retention hoặc xóa dữ liệu toàn hệ thống

Một ứng dụng có thể đồng thời lưu:

```text
ChatMemoryRepository (in-memory)
  -> message window

Transcript database
  -> toàn bộ conversation

Vector Store
  -> semantic memory chunks

Cache / logs / backups
  -> bản sao hoặc dữ liệu dẫn xuất
```

Khi test `memory.clear(id)` thành công, nó **chỉ chứng minh xóa memory trong repository đang kiểm thử**.

Nếu muốn kiểm thử “xóa dữ liệu người dùng” đúng nghĩa, cần một test workflow riêng bao trùm transcript, Vector Store, summary, cache, retention và các bản sao được quản lý. Đừng dùng unit test `clear` làm bằng chứng tuân thủ deletion toàn diện.

## 30. Test với danh sách lớn và giới hạn cửa sổ

Thử gửi nhiều lượt:

```java
@Test
void windowDoesNotGrowWithoutBound() {
    ChatMemory shortWindow = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(10)
            .build();

    String id = "test-many-turns";

    for (int turn = 1; turn <= 100; turn++) {
        shortWindow.add(id, List.of(
                new UserMessage("U" + turn),
                new AssistantMessage("A" + turn)
        ));
    }

    List<Message> actual = shortWindow.get(id);

    assertTrue(actual.size() <= 10);
    assertFalse(actual.isEmpty());

    assertEquals("U100", actual.get(actual.size() - 2).getText());
    assertEquals("A100", actual.get(actual.size() - 1).getText());
}
```

Test chứng minh cửa sổ không tăng vô hạn khi có nhiều lượt **ngắn**, và những lượt mới nhất vẫn tồn tại.

**Không khẳng định `maxMessages(10)` = 10 token hoặc mười lượt.** Một message duy nhất có thể rất dài; token budget vẫn phải được tính ở bước xây prompt với model cụ thể.

## 31. Chọn role và assertions phù hợp với loại message

`Message` là interface, có nhiều implementation như:

- `SystemMessage`: chỉ dẫn hệ thống.
- `UserMessage`: yêu cầu người dùng.
- `AssistantMessage`: phản hồi assistant, đôi khi có tool calls.
- `ToolResponseMessage`: kết quả tool.

Trong bài test text-only cơ bản, dùng:

```java
assertInstanceOf(UserMessage.class, history.get(0));
assertInstanceOf(AssistantMessage.class, history.get(1));
assertEquals("U1", history.get(0).getText());
assertEquals("A1", history.get(1).getText());
```

Nếu dùng tool calling, **không đủ** để assert text. Cần kiểm tra thêm:

- Tool call ID.
- Sự hiện diện của tool result và quan hệ với call.
- Thứ tự các message trong một turn.
- Backend repository có round-trip được tool messages không.
- `MessageChatMemoryAdvisor` có được đặt trong/ngoài tool loop hay không.

Một số backend legacy không lưu đầy đủ tool call/result; vì vậy đừng lấy test của `InMemoryChatMemoryRepository` để suy ra Mongo/Cassandra luôn có cùng mức hỗ trợ.

## 32. Không dùng @DirtiesContext để chữa test fixture sai

Nếu chỉ cần test memory API:

```text
JUnit @BeforeEach:
    new InMemoryChatMemoryRepository()
    new MessageWindowChatMemory(...)
```

đã đủ để cô lập dữ liệu.

Dùng `@SpringBootTest` và `@DirtiesContext` cho mọi test sẽ làm suite chậm, tăng chi phí khởi tạo dependency và không chắc giải quyết root cause. Khi cần integration test bean auto-configured, có thể dùng Spring Test context; nhưng unit test nên **tối giản môi trường**, không gọi toàn ứng dụng.

Trong một test suite đa luồng, tránh dùng static holder/repository singleton ngầm của toàn test runner nếu không chủ ý kiểm thử chia sẻ trạng thái.

## 33. Bảng chẩn đoán khi test thất bại

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Import `InMemoryChatMemoryRepository` không tìm thấy | Nhầm package `...memory.repository` | Dùng `org.springframework.ai.chat.memory` |
| `ChatMemory` class không tồn tại | BOM/module không tương thích, đã chuyển API | Đọc Javadoc của phiên bản |
| `get` trả rỗng sau add | Dùng repository khác instance, ID khác hoặc eviction | In id, kiểm tra fixture/builder |
| Có 2 message khi mong đợi 4 | Gọi `saveAll` trực tiếp hoặc cửa sổ quá nhỏ | Phân biệt repo vs memory |
| Thứ tự các lượt sai | Code thêm sai, backend serializer khác | Assert role + content theo index |
| Test phụ thuộc thứ tự chạy | Shared static repository/ID | Tạo repo mới mỗi test |
| Test system message có 2 bản V1/V2 | Implementation/version khác hoặc policy custom | Đối chiếu Javadoc, chọn đúng memory |
| Test eviction mong đủ N nhưng còn ít hơn | Turn-boundary eviction | Assert ≤ N, kiểm tra lượt nguyên |
| Test clear xóa luôn ID B | Dùng chung key hoặc scope sai | Tách conversation ID, test isolation |
| Test clear pass nhưng vector vẫn còn | Hai backend khác nhau | Test xóa Vector Store riêng |
| Test in-memory pass, JDBC lỗi | Schema, serialization, transaction, driver | Integration test backend thật |
| Test lúc thành công lúc thất bại | Thread race/shared state | Fixture độc lập, deterministic concurrency |
| Chatbot không nhớ trong integration | Quên ID, Advisor không gắn hoặc cache | Inspect ChatClient request/Advisor chain |
| Model được gọi khi chỉ kiểm tra memory | Test lồng ChatClient không cần thiết | Test add/get/clear trực tiếp |
| Spring AI nâng version khiến test API lỗi | Memory legacy deprecated/hướng Session | Migration và regression test |

## 34. Tổ chức bộ test theo chiến lược nhiều tầng

Một tổ chức hợp lý:

```text
src/test/java/
  ChatMemoryBasicsTest.java
    - addSingleMessage
    - addList
    - appendAcrossCalls
    - clear
    - isolation

  InMemoryRepositoryContractTest.java
    - saveAllReplaces
    - findConversationIds
    - deleteByConversationId

  MessageWindowPolicyTest.java
    - systemReplaced
    - turnBoundaryEviction
    - windowLimit

  ChatMemoryAdvisorIntegrationTest.java
    - userAndAssistantPersistedWhenModelSucceeds
    - conversationIdPassedCorrectly
    - promptContainsExpectedHistory

  RepositoryBackendIntegrationTest.java
    - reloadFromDatabase
    - transactionAndOrdering
    - messageSerialization
```

Những tên class/test ở trên là **đề xuất tổ chức**, không phải file được yêu cầu tạo trong bài này. Ở bước hiện tại, chỉ cần tài liệu knowledge và ví dụ trực tiếp.

### Khi nào dùng @Nested?

JUnit 5 `@Nested` giúp gom test theo hành vi, nhưng không cần lồng class chỉ để trang trí. Nếu chia nested classes, hãy bảo đảm cách tạo fixture ở `@BeforeEach` phù hợp vòng đời test và không chia sẻ trạng thái ngoài ý muốn.

## 35. Bài thực hành: viết lần lượt các test add, get, clear

### Bước 1 — khởi tạo môi trường

Tạo một test class JUnit 5. Trong `@BeforeEach`, xây `InMemoryChatMemoryRepository` và `MessageWindowChatMemory(maxMessages=12)`. Xác nhận mọi test khởi động với state rỗng.

### Bước 2 — test add một message

Gọi:

```java
memory.add("exercise-A", new UserMessage("Tôi chọn PostgreSQL."));
```

Assert `get` có đúng một `UserMessage` và nội dung khớp.

### Bước 3 — test add hai lượt

Thêm `U1,A1` rồi `U2,A2` bằng hai lần `add`. Assert bốn message có chronology và role đúng.

### Bước 4 — test xóa

Gọi `memory.clear("exercise-A")`. Assert `get("exercise-A").isEmpty()` và repository đọc ID đó rỗng.

### Bước 5 — test cô lập conversation

Đồng thời thêm dữ liệu vào `exercise-B`. Xóa A nhưng B phải còn nguyên. Không dùng cùng conversation ID cho cả hai.

### Bước 6 — test repository.replace

Gọi `repository.saveAll("repo-A", [...])` hai lần với danh sách khác nhau. Assert lần hai **thay** dữ liệu lần một. So sánh với `ChatMemory.add`.

### Bước 7 — test SystemMessage

Thêm system V1 và V2, assert chỉ còn V2 theo implementation phù hợp.

### Bước 8 — test eviction theo lượt

Dùng cửa sổ năm, thêm U1/A1, U2/A2, U3/A3. Assert lịch sử còn U2/A2 và U3/A3 nếu version hỗ trợ turn-boundary eviction.

### Bước 9 — test 100 lượt

Thêm một trăm cặp U/A vào cửa sổ mười, assert số message không vượt mười, vẫn chứa cặp U100/A100 mới nhất.

### Bước 10 — viết test thất bại có chủ đích

Đổi kỳ vọng `saveAll` thành “append”, chạy test để thấy nó thất bại. Sửa kỳ vọng về “replace” và giải thích sự khác nhau giữa policy `ChatMemory` và storage `ChatMemoryRepository`.

### Bước 11 — kết nối với Advisor sau khi test memory đã đạt

Dùng fake ChatModel và `MessageChatMemoryAdvisor`, truyền conversation ID ở request, kiểm tra prompt thực và memory sau response. Không lồng API key thật vào unit test.

### Bước 12 — báo cáo độ tin cậy

Ghi rõ **test nào chứng minh RAM state**, test nào cần database thật, tool message round-trip, token budget, concurrency, quyền truy cập hoặc khôi phục sau restart. Không tuyên bố “đã test production memory” chỉ từ repository in-memory.

## 36. Câu hỏi tự đánh giá

1. `ChatMemory.add` và `ChatMemoryRepository.saveAll` khác nhau thế nào?
2. Vì sao cần một repository mới cho mỗi `@Test`?
3. `InMemoryChatMemoryRepository` nằm trong package nào?
4. Vì sao `ChatMemory.get` không nhất thiết trả toàn bộ transcript từ khi bắt đầu?
5. Ba assertion cơ bản để kiểm tra một `UserMessage` là gì?
6. Vì sao không chỉ assert text mà bỏ qua role?
7. Sau hai lần `ChatMemory.add`, thứ tự U1,A1,U2,A2 phải được kiểm tra ra sao?
8. `memory.clear(id)` xóa phạm vi nào?
9. Vì sao xóa memory không chứng minh Vector Store đã xóa?
10. Có cần ChatModel/API key để kiểm thử `add/get/clear` không?
11. Vì sao `findConversationIds()` không nên bị assert một thứ tự cố định?
12. Hai repository in-memory khác nhau dùng cùng conversation ID có chia sẻ state không?
13. Hai `ChatMemory` dùng chung một repository có thể nhìn thấy dữ liệu nhau không?
14. Vì sao `maxMessages(5)` có thể dẫn đến chỉ bốn message được giữ?
15. Tài liệu Spring AI xử lý `SystemMessage` mới nhất thế nào?
16. Giới hạn số message có bảo đảm token context window không?
17. `ConcurrentHashMap` có bảo đảm nguyên tử toàn bộ `get/modify/saveAll` không?
18. Test in-memory có chứng minh dữ liệu vẫn còn sau JVM restart không?
19. Vì sao `ChatMemory.CONVERSATION_ID` không phải cơ chế phân quyền?
20. Nếu test in-memory pass nhưng JDBC integration test fail, nên kiểm tra những gì?
21. Với tool calling, vì sao kiểm tra `getText()` chưa đủ?
22. Lợi ích của việc tách repository contract test và MessageWindow policy test là gì?
23. Nếu `clear` bị gọi hai lần, test nên phân biệt điều gì giữa in-memory và backend mạng?
24. Nếu nâng Spring AI 2.1+, các class memory legacy có trạng thái vòng đời thế nào?
25. Khi nào mới cần viết `ChatClient` integration test thay vì unit test `ChatMemory`?

## 37. Tổng kết và nguyên tắc quan trọng

**Để kiểm thử `add`, `get` và `clear`, hãy tạo `InMemoryChatMemoryRepository` riêng cho từng test và đưa nó vào `MessageWindowChatMemory`.** Gọi các method `ChatMemory` trực tiếp, so sánh **role, nội dung, thứ tự, số lượng** và khả năng cô lập theo conversation ID. Đây là bộ test nhanh, không cần model, không cần mạng và không cần database.

**Đừng lẫn repository contract với memory policy.** `ChatMemory.add` có trách nhiệm nối thêm và cắt theo cửa sổ, trong khi `ChatMemoryRepository.saveAll` ghi thay thế danh sách. `MessageWindowChatMemory` có quy tắc riêng với system messages và ranh giới lượt; các hành vi cần đối chiếu phiên bản.

**Đừng mở rộng kết luận vượt bằng chứng.** Test trong RAM không chứng minh persistence sau restart, transaction JDBC, vector deletion, quyền truy cập đa tenant, tool-message serialization hoặc concurrency của request thật. Sau khi unit test đạt, hãy thêm integration test cho Advisor, repository thực và chính sách vận hành tùy mục tiêu của ứng dụng.

Trong module **SPRING_AI_MEMORY_ADVISORS**, bộ kiểm thử cục bộ này là nền móng để xác nhận bộ nhớ hội thoại **thêm đúng, lấy đúng và xóa đúng** trước khi tiến tới kiểm thử streaming, chi phí token, bảo mật và nhất quán dữ liệu.

## Tài liệu chính thức để đối chiếu

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repository trong RAM, `MessageWindowChatMemory`, default 20 messages và turn-boundary eviction.
- [Spring AI 2.1 Javadoc – ChatMemory](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/ChatMemory.html): `add`, `get`, `clear` và overload.
- [Spring AI 2.1 Javadoc – ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `findConversationIds`, `findByConversationId`, `saveAll` và `deleteByConversationId`.
- [Spring AI 2.1 Javadoc – InMemoryChatMemoryRepository](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/InMemoryChatMemoryRepository.html): package, constructor và repository methods.
- [Spring AI 2.1 Javadoc – MessageWindowChatMemory.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.Builder.html): `chatMemoryRepository(...)`, `maxMessages(...)`, `build()`.
- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): truyền conversation ID cho Advisor và kiểm thử ở tầng client.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): từ 2.1.0, API ChatMemory legacy được đánh dấu deprecated để thay bằng Session Memory.
- [JUnit 5 User Guide](https://docs.junit.org/current/user-guide/): `@BeforeEach`, `@Test`, Jupiter assertions và test lifecycle.

*Ví dụ Java tập trung vào API `ChatMemory` legacy của Spring AI 1.x/2.x; cần biên dịch với BOM/Java/JUnit của dự án. Những chi tiết bị ảnh hưởng bởi phiên bản, nhất là turn-boundary eviction và deprecation, phải được kiểm tra trên release đang dùng. Content QA chuyên môn và kiểm thử tích hợp sâu được thực hiện ở STEP 6 theo quy trình.*
