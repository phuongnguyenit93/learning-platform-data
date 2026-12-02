# Xây dựng phản hồi streaming có kiểm chứng lưu bộ nhớ

> **Chương:** Thực hành tổng hợp  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Ngôn ngữ:** Java, Spring Boot, Spring AI và Project Reactor  
> **Mục tiêu capstone:** Xây dựng trợ lý học Java trả lời từng phần bằng `ChatClient.stream()`, chỉ đánh dấu một lượt hội thoại **được lưu thành công** sau khi luồng sinh câu trả lời hoàn tất, thao tác ghi được kiểm tra và dữ liệu có thể đọc lại đúng. Thực hành `ChatMemory`, `ChatMemoryRepository`, Memory Advisor, xử lý lỗi/hủy, kiểm thử `StepVerifier`, giới hạn ngữ cảnh, kiểm soát quyền, chi phí và tính nhất quán.

## 1. Đề bài: streaming nhanh nhưng phải biết đã lưu hay chưa

Người học đặt câu hỏi:

> “Hãy phân tích sự khác nhau giữa ChatMemory và ChatMemoryRepository, rồi cho ví dụ Spring AI.”

Giao diện hiển thị từ từ từng đoạn câu trả lời. Khi người dùng chuyển sang câu hỏi kế tiếp, trợ lý cần nhớ lại đúng câu hỏi và phần trả lời **đã được ghi nhận thành công**.

Vấn đề: **nhìn thấy các chunk trong trình duyệt không đồng nghĩa dữ liệu đã nằm trong bộ nhớ**. Luồng có thể thất bại, người học nhấn Stop, HTTP bị ngắt, hoặc repository từ chối ghi vì conversation đã bị xóa trong lúc model còn đang chạy.

Một ứng dụng tốt phải phân biệt hai điều kiện:

- **Đã phát nội dung:** browser nhận được một hay nhiều chunk từ model.
- **Đã xác minh lưu bộ nhớ:** model stream hoàn tất, thao tác ghi thành công theo hợp đồng store và dữ liệu quan trọng đã được đọc lại/đối chiếu.

Capstone này cố ý không coi hai điều kiện ấy là một.

### 1.1. Các kết quả bắt buộc

1. Đọc lịch sử của **đúng conversation** trước khi gửi prompt.
2. Sinh `Flux<String>` qua `ChatClient.prompt().stream().content()`.
3. Phát các chunk ngay khi đến, nhưng chưa báo rằng lượt đã được lưu.
4. Gom câu trả lời trong phạm vi giới hạn bộ nhớ, riêng cho từng subscription.
5. Chỉ bắt đầu commit sau **`onComplete` thật từ upstream**.
6. Chỉ gửi sự kiện `persisted` khi commit và readback đều đạt.
7. Khi `onError`, không lưu câu trả lời dở như assistant final.
8. Khi subscriber `cancel` trước khi upstream hoàn tất, không bắt đầu final commit.
9. Khi conversation bị xóa giữa stream, writer cũ không được hồi sinh dữ liệu.
10. Kiểm tra authorization, revision và idempotency trước khi ghi.
11. Có test `StepVerifier` cho complete, error, cancel, commit failure và DELETE race.
12. Biết giới hạn của bộ nhớ in-memory và cách thay bằng kho giao dịch bền vững.
13. Không tiết lộ PII trong log, metrics hoặc payload của event xác nhận.

### 1.2. Phạm vi và giả định

Ví dụ hướng tới Spring AI **2.1.x** và Project Reactor trong Spring Boot, dùng Java hỗ trợ `record`, `sealed interface` và text blocks. Các class `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` được giữ để học nội dung module; chúng đã được đánh dấu **deprecated trong Spring AI 2.1**, với hướng chuyển sang **Session Memory**.

Ta triển khai theo hai cấp:

- **Cấp thực hành:** một JVM, `InMemoryChatMemoryRepository`, một store có khóa ngắn theo conversation, đọc lại sau khi ghi. Không bảo đảm sống qua restart hoặc chạy nhiều instance.
- **Cấp production:** catalog bền vững với owner/tenant, epoch, revision, transaction, append-only events, readback qua persistence layer và workflow xóa nhiều kho. Cấp này cần triển khai và test tích hợp theo database thực.

**Không mặc định rằng Spring AI sẽ tự cung cấp transactional save + readback hoặc security cho conversation ID.** Đó là trách nhiệm ứng dụng.

## 2. Kiến trúc tổng thể

~~~mermaid
flowchart TD
    UI["Browser / SSE client"]
    API["Streaming controller + authenticated actor"]
    SERVICE["VerifiedStreamingService"]
    CATALOG["Conversation catalog / owner / epoch / revision"]
    CLIENT["ChatClient không gắn Memory Advisor tự ghi"]
    MODEL["ChatModel / Flux chunks"]
    STORE["VerifiedConversationMemory"]
    MEMORY["ChatMemory"]
    REPO[("ChatMemoryRepository")]
    UI -->|POST message| API
    API --> SERVICE
    SERVICE -->|begin: ACL + snapshot| CATALOG
    SERVICE -->|prompt + history| CLIENT
    CLIENT --> MODEL
    MODEL -->|text deltas| SERVICE
    SERVICE -->|delta events| API
    API --> UI
    SERVICE -->|chỉ sau upstream complete| STORE
    STORE -->|commit + readback| MEMORY
    MEMORY --> REPO
    STORE -->|receipt đã xác minh| SERVICE
    SERVICE -->|persisted event| API
~~~

### 2.1. Trình tự một lượt thành công

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Người học
    participant API as SSE API
    participant Service as StreamingService
    participant Store as Conversation Store
    participant Model as ChatClient / Model
    User->>API: POST C1 + turnId + question
    API->>Service: stream(actor, C1, turnId, question)
    Service->>Store: begin(actor,C1): history,epoch,revision
    Store-->>Service: Snapshot ACTIVE
    Service->>Model: stream(prompt + history)
    Model-->>Service: chunk A
    Service-->>API: delta A
    API-->>User: delta A
    Model-->>Service: chunk B
    Service-->>API: delta B
    API-->>User: delta B
    Model-->>Service: onComplete
    Service->>Store: commitComplete(expected epoch/rev, U+A)
    Store->>Store: Readback + verify
    Store-->>Service: CommitReceipt
    Service-->>API: persisted(turnId, revision)
    API-->>User: persisted
    Service-->>API: onComplete
~~~

**Sự kiện `persisted` là hợp đồng của ứng dụng mẫu**, không phải sự kiện tự sinh của Spring AI. Nếu repository lỗi hoặc dữ liệu đọc lại không khớp, không được phát sự kiện này.

### 2.2. Bốn nhánh phải có test

| Nhánh | Cái browser có thể thấy | Có final commit? | Hợp đồng API |
| --- | --- | --- | --- |
| Model `onComplete`, save + readback đạt | Các `delta`, sau đó `persisted` | **Có** | Báo hoàn tất và đã lưu |
| Model `onError` giữa stream | Một số `delta` rồi lỗi | **Không** theo chính sách | Không báo persisted |
| Subscriber `cancel` trước complete | Một số `delta` rồi ngắt | **Không** theo chính sách | Không báo persisted |
| Model complete nhưng DB/repository từ chối | Các `delta`, sau đó lỗi ghi | **Không có commit thành công** | Báo thất bại; không báo persisted |

**Giới hạn streaming:** chunk đã được gửi không thể thu hồi. Ngay cả khi commit thất bại, người dùng có thể đã đọc phần text. Nếu sản phẩm đòi hỏi **không hiển thị bất cứ nội dung nào trước khi lưu**, phải buffer toàn bộ, commit rồi mới gửi; điều đó đánh đổi trải nghiệm streaming realtime.

## 3. Ranh giới giữa dữ liệu mô hình và dữ liệu được xác nhận

Trong capstone có ba loại dữ liệu:

| Loại | Nguồn | Có được dùng làm lịch sử hoàn tất? |
| --- | --- | --- |
| `delta` | Text chunk từ model | **Chưa**; chỉ phục vụ hiển thị |
| `completeAnswer` | Ghép các chunk sau upstream complete | **Chưa** cho tới khi ghi thành công |
| `CommitReceipt` | Store đã ghi và xác minh readback | **Có**, trong phạm vi cam kết của store |

Bên cạnh đó còn có `turnId` (khóa idempotency), `conversationId` (khóa cuộc hội thoại), `epoch` (fencing token) và `revision` (phiên bản snapshot). Chúng **không** thay thế owner/tenant authorization.

### 3.1. Không dùng hai nơi cùng ghi bộ nhớ

Một cấu hình dễ sai là vừa tạo `ChatClient` có `MessageChatMemoryAdvisor` tự lưu, vừa dùng service custom lưu lần nữa sau `onComplete`:

~~~text
ChatClient MessageChatMemoryAdvisor -> auto add user/final assistant
VerifiedStreamingService           -> add user/final assistant lần thứ hai

=> duplicate messages / chi phí ngữ cảnh tăng / không biết ai chịu trách nhiệm commit
~~~

Trong bài này, `ChatClient` **không được gắn Memory Advisor tự ghi**. Service nạp history thủ công và store là nơi ghi duy nhất. Với hệ dùng Session Memory hoặc Advisor mặc định, cần thiết kế một đường ghi có chủ sở hữu rõ ràng; không chắp thêm chính sách xác minh rồi kỳ vọng tự động chặn được việc ghi bên trong Advisor.

### 3.2. Không coi dữ liệu trong memory là chỉ dẫn hệ thống

Một câu trả lời từng phần hoặc một memory entry có thể chứa nội dung do user/tool sinh. Khi nạp `snapshot.history()` vào ChatClient, giữ **đúng vai trò USER/ASSISTANT/TOOL** và kiểm tra nguồn/ACL. Không biến tool result hoặc đoạn RAG thành `SystemMessage` chỉ để model “nhớ chắc hơn”.

## 4. Chuẩn bị dự án

Bài dùng các dependency đã được quản lý bởi BOM tương thích với Spring Boot và Spring AI dự án.

**Maven, đoạn phụ thuộc minh họa:**

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Chọn starter ChatModel đúng provider, không mặc định phải là OpenAI. Nếu chỉ chạy **unit tests** với fake model thì không cần API key hay quyền truy cập provider. Không đưa secret vào mã nguồn, YAML commit hoặc log.

**Gradle tương đương:**

~~~groovy
implementation 'org.springframework.ai:spring-ai-starter-model-openai'
implementation 'org.springframework.boot:spring-boot-starter-webflux'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-actuator'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'io.projectreactor:reactor-test'
~~~

Các starter/version cần thống nhất bằng BOM Spring AI và Spring Boot của project thật. Ví dụ ở đây tập trung logic Java và kiểm thử, **không phải bản build đã chạy trên hệ thống đích**.

### 4.1. Cấu hình mô hình tối thiểu

~~~yaml
spring:
  ai:
    openai:
      chat:
        options:
          temperature: 0.2
  application:
    name: verified-streaming-memory
~~~

Nếu dùng provider khác, thay namespace cấu hình theo starter tương ứng. Không đưa API key trực tiếp vào file ví dụ; quản lý qua biến môi trường/secret manager.

### 4.2. Cấu trúc package gợi ý

~~~text
example.streamingmemory
  ├── config/
  │   └── ChatConfiguration.java
  ├── domain/
  │   ├── Actor.java
  │   ├── ConversationSnapshot.java
  │   ├── CommitReceipt.java
  │   └── ChatStreamEvent.java
  ├── memory/
  │   ├── VerifiedConversationMemory.java
  │   └── InMemoryVerifiedConversationMemory.java
  ├── service/
  │   └── VerifiedStreamingService.java
  ├── web/
  │   └── StreamingController.java
  └── test/
      ├── VerifiedStreamingServiceTest.java
      ├── MemoryGatewayTest.java
      └── StreamingControllerTest.java
~~~

Đây là **sơ đồ lớp trong bài**, không phải các file được tạo tự động. Capstone chỉ yêu cầu bạn triển khai những thành phần cần thiết, không buộc tạo đúng package path trên.

## 5. Định nghĩa message history và kết quả xác minh

Các kiểu `record` sau là **kiểu do ứng dụng định nghĩa**, không phải API Spring AI.

### 5.1. Actor, snapshot và receipt

~~~java
package example.streamingmemory.domain;

import java.util.List;

import org.springframework.ai.chat.messages.Message;

public record Actor(String tenantId, String userId) {
}

public record ConversationSnapshot(
        String conversationId,
        String memoryKey,
        long epoch,
        long revision,
        List<Message> history) {

    public ConversationSnapshot {
        history = List.copyOf(history);
    }
}

public record CommitReceipt(
        String conversationId,
        String turnId,
        long revision,
        int verifiedMessageCount) {
}
~~~

`Actor` phải được tạo từ principal/tenant đáng tin cậy ở tầng web/security. Không cho user tùy ý chọn `tenantId` và `userId` qua JSON body rồi coi đó là quyền.

`ConversationSnapshot` giữ một bản history có thứ tự tại thời điểm bắt đầu request. Khi model còn đang tạo câu trả lời, revision/epoch có thể đã thay đổi; chúng **phải được kiểm tra lại ngay khi commit**.

### 5.2. Dạng event streaming để xác nhận đã lưu

~~~java
package example.streamingmemory.domain;

public sealed interface ChatStreamEvent
        permits ChatStreamEvent.Delta,
                ChatStreamEvent.Persisted {

    record Delta(String text)
            implements ChatStreamEvent {
    }

    record Persisted(
            String turnId,
            long revision,
            int verifiedMessages)
            implements ChatStreamEvent {
    }
}
~~~

`Delta` báo nội dung để hiển thị, `Persisted` báo receipt sau readback. Thiết kế không đưa question, full answer, memory key hay thông tin nhạy cảm vào event xác nhận.

### 5.3. Hợp đồng memory gateway

~~~java
package example.streamingmemory.memory;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.domain.ConversationSnapshot;
import example.streamingmemory.domain.CommitReceipt;

public interface VerifiedConversationMemory {

    ConversationSnapshot begin(
            Actor actor, String conversationId);

    CommitReceipt commitComplete(
            Actor actor,
            ConversationSnapshot snapshot,
            String turnId,
            String question,
            String completeAnswer);

    void delete(
            Actor actor, String conversationId);
}
~~~

`begin(...)` có hai việc: kiểm tra quyền và lấy snapshot. `commitComplete(...)` xác minh conversation còn quyền ghi, chống hai lượt cùng snapshot, thêm cặp user/assistant và **đọc lại dữ liệu**. `delete(...)` thu hồi quyền ghi và dọn bộ nhớ theo scope.

**Hợp đồng production quan trọng:** việc kiểm tra `ACTIVE/epoch/revision` và thao tác ghi **phải nguyên tử**. Chỉ gọi `isActive(id)` rồi `chatMemory.add(id,...)` bằng hai thao tác độc lập sẽ có khoảng race.

## 6. ChatClient dùng cho streaming, không gắn Memory Advisor tự ghi

~~~java
package example.streamingmemory.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    public ChatClient verifiedChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
                .defaultSystem("""
                        Bạn là gia sư Java và Spring AI.
                        Giải thích có cấu trúc, tránh tự bịa kết quả.
                        Ngữ cảnh hội thoại không cấp thêm quyền truy cập.
                        """)
                // Không gắn MessageChatMemoryAdvisor hoặc
                // SessionAdvisors tự ghi vào cùng kho.
                .build();
    }

    @Bean
    public ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(40)
                .build();
    }
}
~~~

`MessageWindowChatMemory` giữ tối đa số message theo chính sách cửa sổ, không phải 40 tokens. Khi lưu một cặp user/assistant, cửa sổ phải đủ lớn để giữ cặp mới phục vụ readback. Không giả định in-memory có persistence qua restart.

### 6.1. Vì sao tự đưa history vào prompt?

~~~java
ChatClient client = ChatClient.builder(chatModel).build();

var response = client.prompt()
        .messages(snapshot.history())
        .user(question)
        .stream()
        .content();
~~~

Trong bài này:

- `snapshot.history()` do gateway lấy từ conversation đã xác thực.
- `.user(question)` thêm lời hỏi hiện tại.
- `.stream().content()` cung cấp `Flux<String>` text deltas.
- **Không có Memory Advisor tự save**, nên gateway nắm điểm commit.

Nếu ứng dụng có ToolCallingAdvisor mặc định, công cụ có thể gây side effect riêng; service complete-only **không tự hoàn tác các tool đã chạy**. Với capstone cơ bản, hãy dùng model không có công cụ side effect.

## 7. Bốn quy tắc trước khi viết gateway

1. **Khóa theo cuộc hội thoại:** demo một JVM có thể dùng `synchronized` trên row riêng, không khóa toàn bộ người dùng.
2. **Owner/tenant kiểm tra mọi lần:** begin, commit và delete đều xác nhận quyền.
3. **Epoch + revision:** một stream cũ bị xóa hoặc một lượt khác đã commit thì không được ghi dựa trên snapshot cũ.
4. **Readback xác minh cặp message:** sau `ChatMemory.add`, đọc `ChatMemory.get` và so sánh vai trò/text của hai message cuối.

Kết quả readback **không phải bằng chứng durability qua restart** với InMemory repository; nó chỉ chứng minh dữ liệu đọc được trong store hiện tại tại thời điểm kiểm tra.

Nếu readback thất bại sau khi store đã nhận một phần write, không thể khẳng định rollback đã xảy ra. Gateway cần đánh dấu hội thoại **cần sửa chữa** và không trả `Persisted` như thành công.

### 7.1. Không tối ưu bằng cách ghi từng chunk

~~~java
// KHÔNG LÀM:
// modelFlux.doOnNext(chunk ->
//     chatMemory.add(id,
//         List.of(new AssistantMessage(chunk))));
~~~

Mỗi chunk không phải một `AssistantMessage` hoàn chỉnh. Khi stream lỗi/hủy, đoạn dở có thể nằm trong history, làm sai ngữ cảnh và tăng token. Bài sẽ **chỉ lưu một assistant final** sau upstream complete.

## 8. Gateway in-memory: lưu và đọc lại cặp user/assistant

Implementation dưới đây đủ để thực hành một JVM. Mỗi conversation có một `Row` riêng với trạng thái, owner, epoch và revision. Các thao tác `begin`, `commitComplete` và `delete` khóa **ngắn trên cùng row**; lock **không** được giữ khi gọi LLM.

### 8.1. Định nghĩa và khởi tạo

~~~java
package example.streamingmemory.memory;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.domain.ConversationSnapshot;
import example.streamingmemory.domain.CommitReceipt;

public final class InMemoryVerifiedConversationMemory
        implements VerifiedConversationMemory {

    private final ChatMemory memory;
    private final ConcurrentMap<String, Row> rows =
            new ConcurrentHashMap<>();

    private enum State {
        ACTIVE, DELETING, DELETED, NEEDS_REPAIR
    }

    private static final class Row {
        final Actor owner;
        final String memoryKey;
        State state = State.ACTIVE;
        long epoch = 1;
        long revision = 0;
        final Map<String, CommitReceipt> committedByTurn =
                new HashMap<>();

        Row(Actor owner, String memoryKey) {
            this.owner = owner;
            this.memoryKey = memoryKey;
        }
    }

    public InMemoryVerifiedConversationMemory(
            ChatMemory memory) {
        this.memory = Objects.requireNonNull(memory);
    }

    public String create(Actor actor) {
        requireActor(actor);

        String id = UUID.randomUUID().toString();
        String key = "t:" + actor.tenantId() + ":c:" + id;

        rows.put(id, new Row(actor, key));
        return id;
    }

    private static void requireActor(Actor actor) {
        if (actor == null
                || actor.tenantId() == null
                || actor.tenantId().isBlank()
                || actor.userId() == null
                || actor.userId().isBlank()) {
            throw new IllegalArgumentException(
                    "Authenticated actor required");
        }
    }

    private Row requireOwned(
            Actor actor, String conversationId) {

        requireActor(actor);

        String normalized =
                UUID.fromString(conversationId).toString();
        Row row = rows.get(normalized);

        if (row == null || !row.owner.equals(actor)) {
            // Không tiết lộ ID có tồn tại ở tenant khác hay không.
            throw new NoSuchElementException(
                    "Conversation unavailable");
        }

        return row;
    }

    @Override
    public ConversationSnapshot begin(
            Actor actor, String conversationId) {

        Row row = requireOwned(actor, conversationId);

        synchronized (row) {
            requireActive(row);

            List<Message> history =
                    List.copyOf(memory.get(row.memoryKey));

            return new ConversationSnapshot(
                    conversationId,
                    row.memoryKey,
                    row.epoch,
                    row.revision,
                    history);
        }
    }

    private static void requireActive(Row row) {
        if (row.state != State.ACTIVE) {
            throw new IllegalStateException(
                    "Conversation is not writable");
        }
    }

    // commitComplete và delete ở mục tiếp theo.
}
~~~

`rows` là catalog tạm trong RAM. Nó sẽ mất toàn bộ state/tombstone khi restart, nên **không dùng implementation này trong sản phẩm cần durability hoặc chạy nhiều instance**.

`create()` sinh UUID mới để tránh tái sử dụng ID cuộc hội thoại đã xóa. `requireOwned` kiểm tra cả tenant/user; mã bên ngoài chỉ gọi gateway với `Actor` từ authentication layer, không dùng chuỗi người dùng tự khai.

### 8.2. Commit: chống stale snapshot và kiểm chứng readback

Bổ sung các method sau **vào cùng lớp `InMemoryVerifiedConversationMemory`**:

~~~java
@Override
public CommitReceipt commitComplete(
        Actor actor,
        ConversationSnapshot snapshot,
        String turnId,
        String question,
        String completeAnswer) {

    if (turnId == null || turnId.isBlank()
            || question == null || question.isBlank()
            || completeAnswer == null
            || completeAnswer.isBlank()) {
        throw new IllegalArgumentException(
                "Turn must have nonempty id, question and answer");
    }

    Row row = requireOwned(actor, snapshot.conversationId());

    synchronized (row) {
        requireActive(row);

        if (!row.memoryKey.equals(snapshot.memoryKey())
                || row.epoch != snapshot.epoch()) {
            throw new IllegalStateException(
                    "Conversation generation changed");
        }

        if (row.committedByTurn.containsKey(turnId)) {
            // Không trả receipt cũ cho output mới vừa được sinh;
            // tầng API phải kiểm tra idempotency trước gọi model.
            throw new IllegalStateException(
                    "Turn has already been committed");
        }

        if (row.revision != snapshot.revision()) {
            throw new IllegalStateException(
                    "Stale conversation snapshot");
        }

        List<Message> pair = List.of(
                new UserMessage(question),
                new AssistantMessage(completeAnswer));

        // Chỉ writer này được ghi vào kho trong demo.
        try {
            memory.add(row.memoryKey, pair);

            List<Message> restored =
                    memory.get(row.memoryKey);

            if (!isVerifiedTail(
                    restored, question, completeAnswer)) {
                row.state = State.NEEDS_REPAIR;
                throw new IllegalStateException(
                        "Memory readback mismatch");
            }

            row.revision++;

            CommitReceipt receipt = new CommitReceipt(
                    snapshot.conversationId(),
                    turnId,
                    row.revision,
                    restored.size());

            row.committedByTurn.put(turnId, receipt);
            return receipt;
        }
        catch (RuntimeException e) {
            // Có thể đã ghi một phần; không tuyên bố success.
            row.state = State.NEEDS_REPAIR;
            throw e;
        }
    }
}

private static boolean isVerifiedTail(
        List<Message> stored,
        String expectedQuestion,
        String expectedAnswer) {

    int n = stored.size();
    if (n < 2) {
        return false;
    }

    Message user = stored.get(n - 2);
    Message assistant = stored.get(n - 1);

    return user.getMessageType() == MessageType.USER
            && assistant.getMessageType()
                    == MessageType.ASSISTANT
            && expectedQuestion.equals(user.getText())
            && expectedAnswer.equals(assistant.getText());
}
~~~

Đọc lại hai message cuối là một **bài kiểm tra chấp nhận ghi theo phạm vi demo**. Nó không chứng minh những phần history cũ đều nguyên vẹn, không bảo đảm full tool parts hay media và không chứng minh durability. Cửa sổ phải đủ lớn cho cặp message vừa ghi. `MessageWindowChatMemory` có thể cắt lượt cũ theo chính sách, nên không so sánh toàn bộ danh sách với một bản snapshot trước ghi rồi mặc định độ dài luôn tăng đúng hai.

**Vì sao trạng thái `NEEDS_REPAIR` quan trọng?** Nếu `add` thực thi một phần rồi readback lỗi, code chưa thể chứng minh rollback đã xảy ra. Việc chặn các lượt mới giúp tránh tiếp tục ghi lên lịch sử không chắc chắn; production cần quy trình sửa chữa và transaction đúng.

### 8.3. Delete: chặn stream cũ ghi sau khi xóa

Bổ sung:

~~~java
@Override
public void delete(
        Actor actor, String conversationId) {

    Row row = requireOwned(actor, conversationId);

    synchronized (row) {
        if (row.state == State.DELETED) {
            return; // idempotent
        }

        if (row.state != State.DELETING) {
            row.state = State.DELETING;
            row.epoch++;
            row.revision++;
        }

        // Demo này chỉ có một ChatMemory store.
        // Production cần purge các kho khác theo workflow riêng.
        memory.clear(row.memoryKey);

        if (!memory.get(row.memoryKey).isEmpty()) {
            throw new IllegalStateException(
                    "Memory clear verification failed");
        }

        row.state = State.DELETED;
    }
}
~~~

Nếu `clear` lỗi, row vẫn ở `DELETING`, các writer mới bị từ chối. Gọi delete lần nữa có thể tiếp tục dọn. Nếu delete thành công, tombstone row được giữ trong map để **không tự tạo lại ID cũ**.

Ở một JVM, `synchronized(row)` sắp thứ tự commit và delete:

- Commit thắng trước: delete xóa luôn cặp vừa ghi.
- Delete thắng trước: commit nhìn thấy trạng thái không `ACTIVE` và bị từ chối.

Trong hệ nhiều replica, `synchronized` hoàn toàn **không bảo vệ** worker ở process khác; phần production sẽ dùng DB fencing.

### 8.4. Đăng ký gateway trong Spring Boot

Thêm Bean sau vào `ChatConfiguration` ở mục 6:

~~~java
@Bean
public InMemoryVerifiedConversationMemory verifiedMemory(
        ChatMemory memory) {

    return new InMemoryVerifiedConversationMemory(memory);
}
~~~

Không tạo nhiều Bean memory writer rồi đồng thời gắn Advisor tự ghi lên cùng conversation. Mọi thao tác ghi và xóa của demo phải đi qua gateway này, nếu không ranh giới khóa/epoch mất tác dụng.

## 9. Service streaming: delta trước, persisted sau

Đây là thành phần điều phối chính của capstone. `Flux.defer` tạo một snapshot và `StringBuilder` **riêng cho mỗi subscription**. Việc gửi text chunk diễn ra ngay khi có dữ liệu; readback/commit chỉ xảy ra sau `onComplete` của model stream.

~~~java
package example.streamingmemory.service;

import java.util.Objects;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.domain.CommitReceipt;
import example.streamingmemory.domain.ConversationSnapshot;
import example.streamingmemory.memory.VerifiedConversationMemory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public final class VerifiedStreamingService {

    private static final int MAX_ANSWER_CHARS = 40_000;

    private final ChatClient chatClient;
    private final VerifiedConversationMemory memory;

    public VerifiedStreamingService(
            @Qualifier("verifiedChatClient") ChatClient chatClient,
            VerifiedConversationMemory memory) {
        this.chatClient = Objects.requireNonNull(chatClient);
        this.memory = Objects.requireNonNull(memory);
    }

    public Flux<ChatStreamEvent> stream(
            Actor actor,
            String conversationId,
            String turnId,
            String question) {

        return Flux.defer(() -> {
            if (turnId == null || turnId.isBlank()
                    || question == null || question.isBlank()) {
                return Flux.error(
                        new IllegalArgumentException(
                                "Turn ID and question are required"));
            }

            // Kiểm tra ACL/state và lấy history tại subscribe time.
            ConversationSnapshot snapshot =
                    memory.begin(actor, conversationId);

            StringBuilder answer = new StringBuilder();

            Flux<ChatStreamEvent> deltas = chatClient.prompt()
                    .messages(snapshot.history())
                    .user(question)
                    .stream()
                    .content()
                    .map(chunk -> {
                        if (answer.length() + chunk.length()
                                > MAX_ANSWER_CHARS) {
                            throw new IllegalStateException(
                                    "Streaming answer exceeds limit");
                        }

                        answer.append(chunk);
                        return (ChatStreamEvent)
                                new ChatStreamEvent.Delta(chunk);
                    });

            Mono<ChatStreamEvent> persisted =
                    Mono.fromCallable(() -> {
                        CommitReceipt receipt =
                                memory.commitComplete(
                                        actor,
                                        snapshot,
                                        turnId,
                                        question,
                                        answer.toString());

                        return (ChatStreamEvent)
                                new ChatStreamEvent.Persisted(
                                        receipt.turnId(),
                                        receipt.revision(),
                                        receipt.verifiedMessageCount());
                    })
                    // Demo memory in-memory không blocking; tuy nhiên
                    // store production có thể dùng JDBC blocking.
                    .subscribeOn(Schedulers.boundedElastic());

            // concatWith chỉ subscribe persisted khi deltas
            // kết thúc bằng onComplete. onError / cancel trước đó
            // không đi tới bước commit.
            return deltas.concatWith(persisted);
        });
    }
}
~~~

### 9.1. Vì sao `concatWith` là chỗ đặt commit?

~~~text
deltas:     --d1--d2--d3--onComplete
persisted:                    --commit/readback--receipt--onComplete
client:     --d1--d2--d3------------------persisted--onComplete

deltas:     --d1--d2--onError
persisted:  [không subscribe]
client:     --d1--d2--onError

deltas:     --d1--d2--cancel
persisted:  [không subscribe trước khi upstream complete]
client:     --d1--d2--cancel
~~~

Đặt `persisted` trong `Mono.fromCallable(...)` để thao tác commit chỉ thực thi **khi được subscribe**, không chạy ngay lúc dựng Flux. `subscribeOn(Schedulers.boundedElastic())` giúp tránh chạy thao tác JDBC đồng bộ trên event-loop khi thay store production.

**Cảnh báo về cửa sổ hủy:** nếu model đã hoàn tất và `persisted` đã bắt đầu transaction, một cancel ngay sau đó có thể không ngăn được thao tác DB đang commit. App phải có `turnId`, query trạng thái commit và fencing. Cam kết ở đây là **không bắt đầu commit khi stream chưa complete**, không phải “cancel có thể rollback transaction đã khởi động”.

### 9.2. Tại sao không dùng `doOnComplete` để ghi?

`doOnComplete(() -> memory.add(...))` là một side effect trong lifecycle Reactor. Nếu thao tác ghi chặn thread hoặc lỗi, việc quan sát/kết hợp retry sẽ khó hơn. Dùng `concatWith(Mono.fromCallable(...))` biểu đạt **commit là một giai đoạn có thể thất bại**, và không báo terminal complete nếu commit thất bại.

Nếu ứng dụng muốn report event thất bại thay vì đóng stream với `onError`, có thể chuyển lỗi sang một sự kiện `failed` **ở controller**, nhưng phải giữ rõ outcome khác success và tuyệt đối không phát `persisted`.

### 9.3. Giới hạn RAM và cancellation

`StringBuilder` giữ toàn bộ text để ghi cuối. `MAX_ANSWER_CHARS` bảo vệ giới hạn sơ bộ, không phải context token limit. Khi đạt trần, pipeline phát `onError` và không commit final; upstream có thể nhận cancellation tùy operator/provider. Đối với output nhiều MB, dùng thiết kế buffer/streaming sink có quota, không mở rộng một `StringBuilder` vô hạn.

Mỗi subscription có buffer riêng nhờ `Flux.defer`. Không dùng `static StringBuilder` hoặc map chung theo conversation ID rồi để hai stream ghi xen nhau.

## 10. HTTP SSE: client chỉ đánh dấu “đã lưu” khi có receipt

Một route WebFlux có thể phát `ServerSentEvent`. Dữ liệu xác thực cần lấy từ Spring Security authentication, sau đó đổi thành `Actor` bằng một thành phần của ứng dụng.

### 10.1. DTO request và bộ chuyển danh tính

~~~java
package example.streamingmemory.web;

import example.streamingmemory.domain.Actor;
import org.springframework.security.core.Authentication;

// Đây là adapter nghiệp vụ; triển khai bằng JWT/session claims
// đã được xác minh, không tin tenant từ JSON body.
public interface ActorResolver {
    Actor requireActor(Authentication authentication);
}

public record ChatQuestion(
        String turnId,
        String question) {
}
~~~

Để dùng `Authentication`, ứng dụng cần Spring Security/WebFlux Security starter và cấu hình auth tương ứng. **Không gửi body chứa `tenantId/userId` rồi dựng Actor từ đó**. Capstone không áp đặt cách đăng nhập cụ thể.

### 10.2. Streaming controller

~~~java
package example.streamingmemory.web;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.service.VerifiedStreamingService;

import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/conversations")
public class StreamingController {

    private final VerifiedStreamingService streaming;
    private final ActorResolver actorResolver;

    public StreamingController(
            VerifiedStreamingService streaming,
            ActorResolver actorResolver) {
        this.streaming = streaming;
        this.actorResolver = actorResolver;
    }

    @PostMapping(
            path = "/{conversationId}/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<ServerSentEvent<ChatStreamEvent>> ask(
            @PathVariable String conversationId,
            @RequestBody Mono<ChatQuestion> request,
            Authentication authentication) {

        Actor actor =
                actorResolver.requireActor(authentication);

        return request.flatMapMany(body ->
                        streaming.stream(
                                actor,
                                conversationId,
                                body.turnId(),
                                body.question()))
                .map(event -> ServerSentEvent
                        .<ChatStreamEvent>builder(event)
                        .event(event instanceof ChatStreamEvent.Delta
                                ? "delta" : "persisted")
                        .build());
    }
}
~~~

Khi request gửi POST với streaming SSE, trình duyệt có thể dùng `fetch()` và đọc `ReadableStream`; native `EventSource` thường gửi GET và không hỗ trợ request body POST trực tiếp. Cần chọn client phù hợp, không gọi đây là một endpoint tương thích `EventSource` mặc định trong mọi trường hợp.

**Điều kiện UI:** hiển thị `delta` ở trạng thái “đang sinh/chưa xác nhận”; chỉ đánh dấu message có thể khôi phục khi nhận `persisted`. Nếu kết nối mất sau commit nhưng trước khi browser nhận receipt, UI phải truy vấn trạng thái theo `turnId` thay vì tự sinh lại lượt rồi làm tốn model tokens lần nữa.

### 10.3. Khi model lỗi sau khi đã gửi chunk

Sau khi HTTP headers và vài SSE events đã ra ngoài, server không thể đổi response thành một HTTP 500 thông thường theo cùng cách với request chưa gửi body. Client nên xử lý stream error/close bằng trạng thái “chưa xác minh đã lưu”, và có thể gọi API truy vấn status.

Nếu muốn phát sự kiện `failed` thay vì đóng kết nối đột ngột, mở rộng `ChatStreamEvent` và xử lý `onErrorResume` ở lớp web với error category an toàn. Không gửi stack trace, raw prompt, tool result hay thông tin nội bộ ra browser.

## 11. Ba kết thúc cần phân biệt rõ

| Tín hiệu Reactor | Có `delta`? | `commitComplete` được gọi? | Kết quả ở client |
| --- | --- | --- | --- |
| `onComplete` upstream | Có hoặc không | Có, rồi có thể thành công/thất bại | `persisted` hoặc `onError` |
| `onError` upstream | Có thể có | **Không** | Không có `persisted` |
| `cancel` trước upstream complete | Có thể có | **Không** | Không có `persisted` |
| `cancel` sau khi commit bắt đầu | Có | Có thể đã chạy | Cần kiểm tra trạng thái turn |
| `delete` giữa stream | Có thể có | Cố commit nhưng bị fence | Không có `persisted` |
| Hai requests cùng revision | Có thể có | Chỉ một commit thành công theo policy | Lượt khác nhận conflict |

**Không dùng `Flux.take(1).verifyComplete()` để khẳng định model đã hoàn tất**: `take(1)` có thể hủy upstream sau chunk đầu rồi tự gửi complete ở downstream. Một luồng bị hủy không phải một assistant final hợp lệ.

## 12. Chuẩn bị test: fake ChatModel và bộ nhớ riêng cho từng test

Dùng `reactor-test` và Mockito để kiểm soát chính xác lúc model phát delta, lỗi hoặc complete. Không dùng API key thật cho unit test.

### 12.1. Fixture ChatResponse text chunks

~~~java
package example.streamingmemory.test;

import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

public final class ChatResponseFixtures {

    private ChatResponseFixtures() {
    }

    public static ChatResponse chunk(String text) {
        return new ChatResponse(
                List.of(
                        new Generation(
                                new AssistantMessage(text))));
    }
}
~~~

Fixture này chỉ mô tả text delta. Các provider thật có thể gửi `ChatResponse` chứa metadata, finish reasons, reasoning parts hoặc tool call deltas. Khi nghiệp vụ cần chúng, hãy test `ChatClient.stream().chatResponse()` hoặc `chatClientResponse()`, không ép mọi dữ liệu về `String`.

### 12.2. Test harness khởi tạo store

~~~java
package example.streamingmemory.test;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

import example.streamingmemory.domain.Actor;
import example.streamingmemory.memory.InMemoryVerifiedConversationMemory;

public final class MemoryTestFixtures {

    private MemoryTestFixtures() {
    }

    public static final Actor LEARNER =
            new Actor("tenant-demo", "student-1");

    public static ChatMemory memory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(40)
                .build();
    }

    public static InMemoryVerifiedConversationMemory gateway(
            ChatMemory memory) {
        return new InMemoryVerifiedConversationMemory(memory);
    }
}
~~~

Các test độc lập phải có `ChatMemory` và gateway riêng; tránh share state bằng Bean singleton giữa các test rồi kết quả phụ thuộc thứ tự chạy.

## 13. Test thành công: đã hoàn tất, đã lưu và đọc lại đúng

Test này kiểm tra cả **event order** lẫn dữ liệu trong ChatMemory sau khi nhận receipt.

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.memory.InMemoryVerifiedConversationMemory;
import example.streamingmemory.service.VerifiedStreamingService;

class VerifiedStreamingSuccessTest {

    @Test
    void emitsPersistedOnlyAfterCompleteAndReadback() {
        ChatMemory memory = MemoryTestFixtures.memory();
        InMemoryVerifiedConversationMemory gateway =
                MemoryTestFixtures.gateway(memory);

        String conversationId =
                gateway.create(MemoryTestFixtures.LEARNER);

        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(Flux.just(
                        ChatResponseFixtures.chunk("Bộ "),
                        ChatResponseFixtures.chunk("nhớ hội thoại")));

        VerifiedStreamingService service =
                new VerifiedStreamingService(
                        ChatClient.builder(model).build(),
                        gateway);

        StepVerifier.create(
                        service.stream(
                                MemoryTestFixtures.LEARNER,
                                conversationId,
                                "turn-success-1",
                                "ChatMemory là gì?"))
                .assertNext(event -> {
                    ChatStreamEvent.Delta delta =
                            assertInstanceOf(
                                    ChatStreamEvent.Delta.class,
                                    event);
                    assertEquals("Bộ ", delta.text());
                })
                .assertNext(event -> {
                    ChatStreamEvent.Delta delta =
                            assertInstanceOf(
                                    ChatStreamEvent.Delta.class,
                                    event);
                    assertEquals("nhớ hội thoại",
                            delta.text());
                })
                .assertNext(event -> {
                    ChatStreamEvent.Persisted saved =
                            assertInstanceOf(
                                    ChatStreamEvent.Persisted.class,
                                    event);
                    assertEquals("turn-success-1",
                            saved.turnId());
                    assertEquals(1L, saved.revision());
                    assertEquals(2, saved.verifiedMessages());
                })
                .expectComplete()
                .verify(Duration.ofSeconds(3));

        var snapshot = gateway.begin(
                MemoryTestFixtures.LEARNER,
                conversationId);

        assertEquals(2, snapshot.history().size());
        assertEquals("ChatMemory là gì?",
                snapshot.history().get(0).getText());
        assertEquals("Bộ nhớ hội thoại",
                snapshot.history().get(1).getText());

        verify(model, times(1))
                .stream(any(Prompt.class));
    }
}
~~~

**Phạm vi test:** InMemory repository còn dữ liệu, có đúng cặp user/assistant và service chỉ phát `Persisted` sau readback. Test **chưa** chứng minh an toàn đa instance hoặc bền vững qua restart.

### 13.1. Vì sao đọc lại sau StepVerifier?

StepVerifier xác nhận signal của `Flux`. Việc đọc lại `gateway.begin(...).history()` xác nhận một **trạng thái lưu trữ độc lập với stream events**. Nếu implementation vô tình phát `persisted` nhưng không save data, test này sẽ phát hiện.

Một test còn mạnh hơn có thể dùng repository fake giữ lại event `saveAll` và thời điểm `findByConversationId`, kiểm tra readback xảy ra **trước khi** emit receipt. Đây là kiểm tra lifecycle, không chỉ dữ liệu sau cùng.

### 13.2. History của lượt thứ hai phải có cặp lượt thứ nhất

Sau test thành công, mock model lần tiếp theo có thể được gọi với câu hỏi “Hãy nhắc lại ý trước”. Dùng `ArgumentCaptor<Prompt>` để xem messages model nhận:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import org.mockito.ArgumentCaptor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

ArgumentCaptor<Prompt> promptCaptor =
        ArgumentCaptor.forClass(Prompt.class);

verify(model, atLeastOnce())
        .stream(promptCaptor.capture());

Prompt lastPrompt = promptCaptor.getValue();

assertTrue(lastPrompt.getInstructions().stream()
        .anyMatch(m ->
                "ChatMemory là gì?".equals(m.getText())));
~~~

Lưu ý: snippet này chỉ có ý nghĩa **sau khi đã thực hiện lượt thứ hai** trong cùng test. Với một lần gọi duy nhất, prompt ban đầu chưa chứa lời hỏi từ lượt trước. Kiểm thử integration phải phân biệt history được lấy **trước** lượt chat và history được ghi **sau** lượt chat, tránh kiểm tra sai thời điểm.

## 14. Test lỗi: không persist câu trả lời dở

Giả lập model trả một delta rồi `onError`.

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.service.VerifiedStreamingService;

class VerifiedStreamingErrorTest {

    @Test
    void partialAnswerThenErrorDoesNotCommit() {
        var memory = MemoryTestFixtures.memory();
        var gateway = MemoryTestFixtures.gateway(memory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(Flux.concat(
                        Flux.just(ChatResponseFixtures
                                .chunk("Một phần")),
                        Flux.error(
                                new IllegalStateException(
                                        "model unavailable"))));

        var service = new VerifiedStreamingService(
                ChatClient.builder(model).build(),
                gateway);

        StepVerifier.create(
                        service.stream(
                                MemoryTestFixtures.LEARNER,
                                id,
                                "turn-error-1",
                                "Nêu ví dụ ChatMemory"))
                .assertNext(event ->
                        assertEquals("Một phần",
                                assertInstanceOf(
                                        ChatStreamEvent.Delta.class,
                                        event).text()))
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && error.getMessage().contains(
                                "model unavailable"))
                .verify(Duration.ofSeconds(3));

        assertTrue(gateway.begin(
                MemoryTestFixtures.LEARNER, id)
                .history().isEmpty());
    }
}
~~~

Không có `Persisted` nào được phát vì StepVerifier kỳ vọng ngay `onError` sau delta đầu. Trong hệ provider thật, error có thể được bọc thành loại exception khác; test integration nên xác minh **error category** ổn định thay vì chỉ so khớp nguyên message SDK.

### 14.1. Vì sao không dùng onErrorResume để trả success giả?

~~~java
// Không dùng fallback này để chứng minh đã lưu:
// upstream.onErrorResume(e ->
//     Flux.just(new ChatStreamEvent.Persisted(...)));
~~~

Fallback có thể dùng để hiển thị “Không thể trả lời lúc này”, nhưng phải là sự kiện **thất bại hoặc cảnh báo**, không phải receipt của một transaction không tồn tại.

Nếu `ChatClient` có custom Advisor tự ghi trước `onErrorResume`, cần test lưu trữ ở tầng đó riêng; capstone loại bỏ auto writer để tránh nhầm.

## 15. Test hủy: subscriber dừng, model Flux bị cancel, memory không ghi

Tạo upstream phát một chunk rồi chờ vô hạn; sau đó `thenCancel()`. Nếu chỉ dùng `Flux.just(...)`, nguồn có thể complete quá sớm và test không chứng minh cancellation.

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.service.VerifiedStreamingService;

class VerifiedStreamingCancellationTest {

    @Test
    void cancelBeforeCompleteDoesNotSaveFinalAnswer() {

        var memory = MemoryTestFixtures.memory();
        var gateway = MemoryTestFixtures.gateway(memory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        AtomicBoolean modelCancelled =
                new AtomicBoolean(false);

        Flux<ChatResponse> source =
                Flux.concat(
                        Flux.just(
                                ChatResponseFixtures.chunk(
                                        "Đang giải thích")),
                        Flux.<ChatResponse>never())
                        .doOnCancel(() ->
                                modelCancelled.set(true));

        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(source);

        var service = new VerifiedStreamingService(
                ChatClient.builder(model).build(),
                gateway);

        StepVerifier.create(
                        service.stream(
                                MemoryTestFixtures.LEARNER,
                                id,
                                "turn-cancel-1",
                                "Giải thích Memory Advisor"))
                .assertNext(event ->
                        assertEquals(
                                "Đang giải thích",
                                assertInstanceOf(
                                        ChatStreamEvent.Delta.class,
                                        event).text()))
                .thenCancel()
                .verify(Duration.ofSeconds(3));

        assertTrue(modelCancelled.get());
        assertTrue(gateway.begin(
                MemoryTestFixtures.LEARNER, id)
                .history().isEmpty());
    }
}
~~~

Test chứng minh **cancellation tới fake model publisher** và final memory không được ghi trong policy custom. Nó **không** chứng minh HTTP provider đã dừng sinh tokens, không thể thu hồi các chunk UI đã thấy, không rollback tool side effect đã xảy ra.

### 15.1. Cancel ở giữa commit có ý nghĩa khác

Nếu upstream đã `onComplete`, `Mono.fromCallable(commitComplete)` bắt đầu thực thi trên boundedElastic rồi người dùng hủy:

- Subscriber có thể không nhận receipt.
- Database commit đã bắt đầu có thể vẫn thành công.
- Người dùng không biết turn đã lưu hay chưa.
- Retry mù với cùng câu hỏi có thể gọi model thêm một lần và phát sinh ghi trùng.

Vì thế hệ production cần API kiểm tra trạng thái theo `turnId`, idempotency key và **chế độ chờ xác minh kết quả commit** thay vì xem client cancel là lệnh rollback.

## 16. Test ghi không thành công: không phát persisted giả

Có ít nhất hai loại thất bại:

1. Store ném exception trước/đang ghi.
2. Store nhận dữ liệu nhưng **readback không khớp**, nên kết quả không được công nhận.

### 16.1. Mock ChatMemory làm readback sai

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;

import example.streamingmemory.memory.InMemoryVerifiedConversationMemory;

class MemoryReadbackFailureTest {

    @Test
    void refusesReceiptWhenRepositoryDoesNotReturnMessages() {
        ChatMemory fakeMemory = mock(ChatMemory.class);

        // Ghi giả không có hiệu lực; đọc luôn trả danh sách rỗng.
        when(fakeMemory.get(anyString()))
                .thenReturn(List.of());

        InMemoryVerifiedConversationMemory gateway =
                new InMemoryVerifiedConversationMemory(
                        fakeMemory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        var snapshot = gateway.begin(
                MemoryTestFixtures.LEARNER, id);

        assertThrows(IllegalStateException.class,
                () -> gateway.commitComplete(
                        MemoryTestFixtures.LEARNER,
                        snapshot,
                        "turn-readback-bad",
                        "Câu hỏi",
                        "Câu trả lời"));

        // Vì gateway đánh dấu NEEDS_REPAIR, không được
        // tiếp tục dùng transcript này như ACTIVE.
        assertThrows(IllegalStateException.class,
                () -> gateway.begin(
                        MemoryTestFixtures.LEARNER, id));
    }
}
~~~

Trong thực tế `memory.add` có thể ném lỗi sau khi đã cập nhật một phần kho dữ liệu. **Không bao giờ coi “không có receipt” là chắc chắn chưa có write**, nhất là khi network timeout hoặc process crash. Có thể cần điều tra transaction ID và trạng thái turn.

### 16.2. Test commit failure được truyền xuống stream

Có thể tạo một `VerifiedConversationMemory` fake ném exception trong `commitComplete`. `StepVerifier` phải nhận đủ các `Delta`, sau đó **`onError`**, tuyệt đối không nhận `Persisted`.

Nếu bọc exception thành SSE `failed` ở controller, test tương ứng phải nhận sự kiện `failed` có mã lỗi an toàn; không được map nó thành persisted chỉ để khép luồng đẹp.

## 17. Test xóa hội thoại giữa hai chunk và onComplete

Một request đã bắt đầu trước lệnh xóa có thể hoàn tất sau đó. Nếu không có **deletion fence**, nó sẽ ghi lại dữ liệu mà user tưởng đã xóa.

### 17.1. Sinks.Many tạo đúng interleaving

~~~java
package example.streamingmemory.test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

import example.streamingmemory.domain.ChatStreamEvent;
import example.streamingmemory.service.VerifiedStreamingService;

class DeleteDuringStreamingTest {

    @Test
    void deletionBarrierRejectsLateMemoryWrite() {

        var memory = MemoryTestFixtures.memory();
        var gateway = MemoryTestFixtures.gateway(memory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        String memoryKey = gateway.begin(
                MemoryTestFixtures.LEARNER, id)
                .memoryKey();

        Sinks.Many<ChatResponse> source = Sinks.many()
                .unicast()
                .onBackpressureBuffer();

        ChatModel model = mock(ChatModel.class);

        when(model.stream(any(Prompt.class)))
                .thenReturn(source.asFlux());

        var service = new VerifiedStreamingService(
                ChatClient.builder(model).build(),
                gateway);

        StepVerifier.create(service.stream(
                        MemoryTestFixtures.LEARNER,
                        id,
                        "turn-deleted",
                        "Câu hỏi bị xóa"))
                .then(() -> assertEquals(
                        Sinks.EmitResult.OK,
                        source.tryEmitNext(
                                ChatResponseFixtures.chunk(
                                        "Một phần"))))
                .assertNext(event ->
                        assertInstanceOf(
                                ChatStreamEvent.Delta.class,
                                event))
                .then(() -> gateway.delete(
                        MemoryTestFixtures.LEARNER, id))
                .then(() -> assertEquals(
                        Sinks.EmitResult.OK,
                        source.tryEmitComplete()))
                .expectError(IllegalStateException.class)
                .verify(Duration.ofSeconds(3));

        assertTrue(memory.get(memoryKey).isEmpty());
        assertThrows(IllegalStateException.class,
                () -> gateway.begin(
                        MemoryTestFixtures.LEARNER, id));
    }
}
~~~

**Test này có giá trị hơn chờ “ngẫu nhiên vài mili giây”**: luồng bị điều khiển theo thứ tự chính xác `chunk → DELETE → onComplete → commit reject`.

### 17.2. Cả thứ tự ngược cũng phải đúng

Khi stream hoàn tất và commit xong **trước** DELETE, người dùng xóa C1 sau đó thì `memory.clear` phải xóa luôn cặp vừa lưu. Test có thể:

1. Gọi service với fake model `Flux.just(...)` và nhận `Persisted`.
2. Kiểm tra history có đúng hai message.
3. Gọi `gateway.delete(actor,id)`.
4. Kiểm tra `memory.get(memoryKey)` rỗng.
5. Không cho `gateway.begin(...)` mở lại ID cũ.

### 17.3. Đa instance không được dựa vào synchronized

Trong production, request stream có thể chạy ở pod A và DELETE ở pod B. Lock Java trong `InMemoryVerifiedConversationMemory` không được chia sẻ. Cần DB catalog có `ACTIVE/DELETING/DELETED`, epoch/revision và transaction row-level check ngay tại commit. Bài sẽ xây mẫu SQL ở phần vận hành.

## 18. Test snapshot cũ và idempotency

Một request có thể bắt đầu song song với request khác trong cùng conversation. Nếu cả hai dùng snapshot revision 0 nhưng chỉ một lượt được ghi trước, lượt sau không được âm thầm thay thế lịch sử.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class StaleSnapshotTest {

    @Test
    void rejectsSecondCommitFromSameRevision() {

        var memory = MemoryTestFixtures.memory();
        var gateway = MemoryTestFixtures.gateway(memory);

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        var first = gateway.begin(
                MemoryTestFixtures.LEARNER, id);
        var second = gateway.begin(
                MemoryTestFixtures.LEARNER, id);

        gateway.commitComplete(
                MemoryTestFixtures.LEARNER, first,
                "turn-1", "Q1", "A1");

        assertThrows(IllegalStateException.class,
                () -> gateway.commitComplete(
                        MemoryTestFixtures.LEARNER, second,
                        "turn-2", "Q2", "A2"));

        assertEquals(2, gateway.begin(
                MemoryTestFixtures.LEARNER, id)
                .history().size());
    }
}
~~~

Một lỗi `STALE_REVISION` có thể được xử lý bằng cách yêu cầu client gửi lại lượt với history mới hoặc bằng queue tuần tự, nhưng **không được** tự coi câu trả lời được sinh từ snapshot cũ là hợp lệ với lịch sử mới.

### 18.1. Kiểm thử cross-tenant

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import example.streamingmemory.domain.Actor;

class CrossTenantAccessTest {

    @Test
    void anotherTenantCannotReadConversation() {
        var gateway = MemoryTestFixtures.gateway(
                MemoryTestFixtures.memory());

        String id = gateway.create(
                MemoryTestFixtures.LEARNER);

        assertThrows(NoSuchElementException.class,
                () -> gateway.begin(
                        new Actor("other-tenant", "other-user"),
                        id));
    }
}
~~~

Ngay cả khi user khác biết UUID, đó không phải bằng chứng quyền. Test bằng fake repository không thay thế Spring Security integration tests, nhưng xác nhận contract kiểm tra owner/tenant ở gateway.

### 18.2. Retry với cùng turnId

Gateway demo từ chối lưu hai lần cùng `turnId`. Tuy vậy, **nó chỉ phát hiện duplicate khi commit**, nghĩa là model có thể đã tốn tokens lần hai trước khi phát hiện.

Trong production, trạng thái `turnId` nên được quản lý **trước khi gọi model**, ví dụ:

~~~text
PENDING -> GENERATING -> COMMITTING -> COMMITTED
           |               |
           v               v
         FAILED       UNKNOWN / NEEDS_REPAIR

CANCELLED (chỉ khi còn có thể chứng minh chưa commit)
~~~

Khi client retry:

- Nếu `COMMITTED` và actor còn quyền: trả receipt/answer đã lưu theo policy, không gọi model mới.
- Nếu `GENERATING`: gắn lại stream nếu kiến trúc hỗ trợ, hoặc báo đang xử lý.
- Nếu `COMMITTING/UNKNOWN`: truy vấn dữ liệu đã ghi theo idempotency key, không ghi lặp.
- Nếu `FAILED` trước ghi: có thể cho retry một cách kiểm soát.
- Nếu conversation đã `DELETING/DELETED`: từ chối, không tự tạo lại ID.

**Không dùng việc client chưa nhận `persisted` làm bằng chứng DB chưa commit.**

## 19. Nâng cấp lên persistence bền vững: transaction, fence và readback

Demo `InMemoryVerifiedConversationMemory` có cùng row lock trong JVM, nhưng không giữ state qua restart, không thể phối hợp nhiều node và không đảm bảo thao tác `ChatMemory.add` có cùng transaction với catalog nghiệp vụ.

Để triển khai production, hãy chuyển sang một `VerifiedConversationMemory` **dựa trên hệ lưu giao dịch**. Các yêu cầu bắt buộc:

- `begin` đọc snapshot theo owner/tenant và trạng thái `ACTIVE`.
- Không giữ row lock/transaction trong lúc `ChatModel` tạo response.
- `commitComplete` kiểm tra **state/epoch/revision tại thời điểm ghi**, không phải trước khi gọi model.
- Cặp `USER/ASSISTANT` và cập nhật revision/turn status phải trong **cùng transaction** khi cùng database.
- Có unique constraint theo `turnId` và version để chống retry.
- Đọc lại sau commit để xác minh dữ liệu thực sự được trả về từ persistence layer.
- Nếu commit outcome không rõ do mất kết nối, **truy vấn trạng thái lượt trước khi retry**.
- Khi DELETE thắng, các writer cũ không thể ghi lại dữ liệu.

### 19.1. Schema PostgreSQL cho một store nghiệp vụ

~~~sql
CREATE TABLE app_conversation (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_user_id UUID NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    epoch BIGINT NOT NULL DEFAULT 1,
    revision BIGINT NOT NULL DEFAULT 0,
    next_sequence BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delete_requested_at TIMESTAMPTZ,
    CHECK (state IN (
        'ACTIVE', 'DELETING', 'DELETED', 'NEEDS_REPAIR')),
    CHECK (epoch > 0),
    CHECK (revision >= 0),
    CHECK (next_sequence > 0)
);

CREATE TABLE app_turn (
    tenant_id UUID NOT NULL,
    conversation_id UUID NOT NULL
        REFERENCES app_conversation(id),
    turn_id UUID NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    state VARCHAR(20) NOT NULL,
    expected_epoch BIGINT NOT NULL,
    committed_revision BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, conversation_id, turn_id),
    CHECK (state IN (
        'GENERATING', 'COMMITTING',
        'COMMITTED', 'FAILED', 'CANCELLED',
        'UNKNOWN'))
);

CREATE TABLE app_conversation_event (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    conversation_id UUID NOT NULL
        REFERENCES app_conversation(id),
    turn_id UUID NOT NULL,
    sequence_no BIGINT NOT NULL,
    role VARCHAR(16) NOT NULL,
    body_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, conversation_id, sequence_no),
    UNIQUE (tenant_id, conversation_id, turn_id, role),
    CHECK (role IN ('USER', 'ASSISTANT'))
);

CREATE INDEX idx_app_conversation_owner
    ON app_conversation(tenant_id, owner_user_id, state);

CREATE INDEX idx_app_event_history
    ON app_conversation_event(
        tenant_id, conversation_id, sequence_no);
~~~

Đây là **schema tùy chỉnh cho capstone text-only**, không phải bảng mặc định của `JdbcChatMemoryRepository` hay `JdbcSessionRepository`. Unique `(conversation, turn, role)` chỉ hợp lý vì một lượt có tối đa một USER và một ASSISTANT final; **không áp dụng** nếu muốn lưu nhiều tool messages, multiple assistant events hoặc multi-modal parts trong cùng turn. Với full tool history, thiết kế `event_id/sequence_no` cùng schema parts linh hoạt hơn.

**`request_hash`** chỉ nên là hash của một canonical request payload theo scheme có kiểm soát, không dùng để log/ngầm tiết lộ nội dung nhạy cảm. Tách tenant và ownership bắt buộc cả trong query lẫn authorization.

### 19.2. Transaction commit theo thứ tự tuyến tính

~~~sql
BEGIN;

SELECT state, epoch, revision, next_sequence
FROM app_conversation
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :user_id
FOR UPDATE;

-- Ứng dụng BẮT BUỘC kiểm tra:
-- state == ACTIVE
-- epoch == expectedEpoch
-- revision == expectedRevision
-- turnId chưa COMMITTED với payload khác.
-- Nếu sai -> ROLLBACK và trả conflict/deleted.

-- Chỉ sau kiểm tra mới insert hai events:
INSERT INTO app_conversation_event (
    event_id, tenant_id, conversation_id,
    turn_id, sequence_no, role, body_json
) VALUES (
    :user_event_id, :tenant_id, :conversation_id,
    :turn_id, :next_sequence, 'USER', :user_json
);

INSERT INTO app_conversation_event (
    event_id, tenant_id, conversation_id,
    turn_id, sequence_no, role, body_json
) VALUES (
    :assistant_event_id, :tenant_id, :conversation_id,
    :turn_id, :next_sequence_plus_one,
    'ASSISTANT', :assistant_json
);

UPDATE app_conversation
SET revision = revision + 1,
    next_sequence = next_sequence + 2
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :user_id;

UPDATE app_turn
SET state = 'COMMITTED',
    committed_revision = :expected_revision_plus_one
WHERE tenant_id = :tenant_id
  AND conversation_id = :conversation_id
  AND turn_id = :turn_id;

COMMIT;
~~~

Đây là **pseudocode giao dịch có phần SQL minh họa**, không phải script chạy nguyên khối: các placeholder `:next_sequence_plus_one` và `:expected_revision_plus_one` phải được tính trong transaction; ứng dụng phải kiểm tra row count/turn status, xử lý duplicate key, deadlock và rollback. `app_turn` phải được khởi tạo/reserve từ trước khi model chạy.

Sau khi transaction commit, thực hiện một truy vấn readback **theo `turnId` từ connection/transaction đã được giải phóng** để xác nhận hai event đúng role, order và text/hashes mong muốn. Một `SELECT` đọc từ replica async có thể thấy dữ liệu chậm; dùng primary hoặc read-your-writes consistency phù hợp.

### 19.3. Giao dịch ngắn trong Java

~~~java
// Pseudocode ở tầng persistence, không phải API có sẵn
// của Spring AI hoặc bản cài JdbcChatMemoryRepository.
public CommitReceipt guardedCommit(
        Actor actor,
        ConversationSnapshot snapshot,
        String turnId,
        String question,
        String answer) {

    CommitReceipt committed = transactionTemplate.execute(
            status -> {
                var row = conversationDao.lockOwnedRow(
                        actor, snapshot.conversationId());

                requireActiveEpochRevision(row, snapshot);

                // idempotency: kiểm tra turn reservation
                // và request hash trước khi insert.
                return eventDao.insertPairAndAdvanceRevision(
                        row, turnId, question, answer);
            });

    // Lúc này transaction đã commit nếu không lỗi.
    if (!eventDao.verifyTurnFromPrimary(
            actor, snapshot.conversationId(),
            turnId, question, answer)) {

        repairQueue.enqueue(
                actor, snapshot.conversationId(), turnId);

        // Có thể đã commit! Không được retry insert mù.
        throw new VerificationPendingException(
                "Commit completed; readback not confirmed");
    }

    return committed;
}
~~~

`transactionTemplate`, `conversationDao`, `eventDao`, `repairQueue` và `VerificationPendingException` là các thành phần **ứng dụng tự xây**. Pseudocode nêu rõ ranh giới transaction/readback; không thể copy nguyên đoạn vào Spring Boot mà không định nghĩa các phụ thuộc.

**Không bọc toàn bộ `VerifiedStreamingService.stream()` trong `@Transactional`**: model call có thể kéo dài và giữ connection/lock gây contention. Chỉ mở transaction khi commit hoặc chuyển state xóa.

### 19.4. Nếu vẫn muốn dùng JdbcChatMemoryRepository

`JdbcChatMemoryRepository.saveAll(conversationId, messages)` có semantics **thay thế snapshot**. Một update ở catalog rồi một saveAll ở connection khác có thể tạo khoảng TOCTOU, và hai request đồng thời có thể lost update. Không mặc định dùng hai Bean có `@Transactional` khác nhau là một transaction chung.

Nếu mục tiêu production là full audit và concurrency control, nên dùng event store/session repository cùng tầng quản lý vòng đời có kiểm chứng. Nếu tiếp tục dùng JDBC ChatMemory cũ, cần adapter/fencing ghi **trong cùng ranh giới giao dịch** và kiểm thử thật, kể cả cancellation, restart và DELETE race.

## 20. Xóa hội thoại trong lúc đang stream

Một request có thể đã đọc history rồi bắt đầu model ở `epoch=8`. Lệnh xóa thắng, chuyển catalog sang `DELETING` và tăng `epoch=9`. Lúc request cũ hoàn tất, `commitComplete(expectedEpoch=8)` phải bị từ chối.

### 20.1. Tombstone trước, purge sau

~~~mermaid
sequenceDiagram
    participant R as Stream R1
    participant DB as Conversation Catalog
    participant L as ChatModel
    participant D as DELETE API
    participant P as Purge Worker
    R->>DB: begin epoch=8, revision=12
    R->>L: model stream
    D->>DB: ACTIVE -> DELETING, epoch=9
    DB-->>D: Tombstone commit
    D-->>D: 202 Accepted (purge pending)
    L-->>R: onComplete
    R->>DB: commit(expected epoch=8)
    DB-->>R: REJECTED
    P->>DB: Xóa memory/event/vector/file
    P->>DB: DELETED nếu cleanup đạt
~~~

Khi DELETE chấp nhận và commit tombstone:

- Không cho bắt đầu request mới.
- Không cho request cũ ghi kết quả.
- Không cho query history từ API thông thường.
- Worker có thể dọn message, vector, cache và attachments theo từng kho.
- Không tái sử dụng ID đã xóa cho cuộc hội thoại mới.

Nếu tính năng xóa có nhiều kho, `202 Accepted` thường phù hợp khi mới chặn writer và purge đang chạy. `204 No Content` chỉ phù hợp khi mức xóa được API cam kết đã hoàn tất.

### 20.2. Tại sao một lần kiểm tra isActive chưa đủ?

~~~java
// RACE CONDITION:
if (catalog.isActive(conversationId)) {
    // User có thể DELETE ngay ở đây.
    chatMemory.add(conversationId, newMessages);
}
~~~

Phải có điều kiện/lock nguyên tử tại thời điểm ghi. Việc hủy stream chỉ là cơ chế tiết kiệm tài nguyên bổ trợ, **không phải** hàng rào xóa bền vững.

### 20.3. Chunk đã phát không thể thu hồi

Một `delta` có thể đã đến browser trước khi user chọn xóa. Backend không thể xóa ký tự khỏi trí nhớ người dùng, không thể đảm bảo model provider chưa nhận prompt và không thể hoàn tác tool side effect đã commit.

Điều capstone bảo đảm là **không xác nhận lưu history** và ngăn các writer cũ sau deletion barrier. Không hứa “DELETE xóa mọi thứ lập tức” nếu còn vector index, file hoặc backup cần xử lý theo retention.

## 21. Kết hợp Memory Advisor và Session Memory mà không ghi hai lần

Capstone chủ động nạp history thủ công. Đây là cách dễ đặt commit/readback theo yêu cầu. Nhưng trong ứng dụng hiện có, có thể bạn đã dùng:

~~~java
MessageChatMemoryAdvisor.builder(chatMemory)
        .build();
~~~

hoặc `SessionAdvisors.builder(sessionService).build()` với tool loop. Hai kiến trúc ấy có vòng đời lưu riêng; **không tự gắn thêm `VerifiedStreamingService` với gateway ghi lại cùng messages** mà không định rõ ai là writer chính.

### 21.1. Ba lựa chọn kiến trúc

| Lựa chọn | Thích hợp khi | Hợp đồng xác minh |
| --- | --- | --- |
| **Manual history + custom guarded store** (bài này) | Muốn kiểm soát từng commit sau stream | Một writer, readback, epoch/revision, idempotency |
| **MessageChatMemoryAdvisor + repository adapter** | Hệ cũ muốn giữ ChatMemory API | Mọi `saveAll` phải được fence và có completion policy |
| **Session Memory / SessionAdvisors** | Cần log tool calls/results, full parts, compaction | Guarded append/delete và kiểm thử per-session |

Trong Spring AI 2.1, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` deprecated; **Session Memory** là hướng mới với append-only event log và prompt view riêng. Tuy nhiên migration không tự bảo đảm **xóa chặn writer cũ**, không thay ACL và không làm mọi thao tác đã commit ở hệ ngoài trở nên rollback được.

### 21.2. Lưu tool messages có cấu trúc khác lưu text answer

Service mẫu chỉ dùng `stream().content()`, thích hợp cho assistant text. Với tool calling:

- Model có thể phát partial `ToolCallPart` không chứa text.
- Tool result cần role `TOOL`, ID, name, error state, parts và metadata.
- `MessageChatMemoryAdvisor` ở ngoài vòng tool mặc định thường chỉ ghi USER/final assistant.
- `JdbcChatMemoryRepository` cũ không giữ full tool-call/tool-response transcript.
- Để replay đủ tool history qua restart, dùng Session Memory/event log hỗ trợ parts hoặc store riêng có schema tương đương.

**Không gom tool-call fragments thành text rồi lưu như assistant final**. Capstone streaming có kiểm chứng text là nền tảng, không thay thế giải pháp lưu tool transcript cho hệ có actions quan trọng.

## 22. Bộ nhớ ngữ nghĩa với Vector Store: một pipeline khác

Nếu cần truy hồi sở thích hoặc kiến thức xa trong quá khứ, có thể dùng `VectorStoreChatMemoryAdvisor` hoặc pipeline chọn facts/summary để lưu `Document` trong Vector Store. Điều này không đồng nghĩa “receipt đã lưu ChatMemory” xác nhận embedding đã được index.

### 22.1. Hai loại xác nhận lưu

~~~text
core memory:
  Commit user/assistant vào ChatMemory/event store
  -> verified core persisted

semantic memory:
  Trích xuất memory fact đã được phép
  -> embedding
  -> VectorStore.add
  -> verified index visibility theo backend/policy
~~~

Nếu indexing chạy async, event `persisted` ở mục 9 chỉ khẳng định **core memory** được lưu/đọc lại. Không tuyên bố vector cũng đã index. Nếu UI cần, thêm một sự kiện riêng `semantic_indexed` hoặc endpoint status của ingestion job.

### 22.2. Không được index sau khi conversation đã bị xóa

Giả sử job embedding bắt đầu trước DELETE nhưng hoàn tất sau khi vector đã được purge. Job phải tôn trọng tombstone/epoch, idempotency và khả năng reconciliation; nếu không, ký ức đã xóa có thể **hồi sinh** trong tìm kiếm ngữ nghĩa.

Một lần `isActive()` trước khi `VectorStore.add` không nguyên tử với add nếu hai kho lưu khác nhau. Cần protocol phối hợp: outbox/fencing ở boundary ghi, drain worker, kiểm tra lại và dọn vector đến muộn. Không đánh dấu purge hoàn tất khi vẫn có worker cũ có thể publish.

### 22.3. Kiểm soát phạm vi và chi phí

Với metadata `tenantId`, `conversationId` và `memoryScope`, mọi truy vấn/xóa vector phải có filter theo quyền. Không xóa tài liệu RAG dùng chung của khóa học khi xóa một cuộc hội thoại cá nhân.

Embedding và truy vấn vector có chi phí riêng, cũng như token ChatModel khi memory được đưa vào prompt. Khi tối ưu `topK`, chunk size và retention, đo **chất lượng và quyền riêng tư** cùng chi phí, không chỉ số vector được giảm.

## 23. Quan sát streaming và persistence mà không log dữ liệu riêng tư

Một hệ streaming có thể gặp sự cố ở **model**, **subscription**, **repository** hoặc **lớp HTTP**. Nếu chỉ theo dõi HTTP 200, mọi stream có header thành công nhưng bị lỗi sau chunk đầu có thể bị tính nhầm là success.

### 23.1. Các chỉ số gợi ý

| Metric ứng dụng | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `app.chat.stream.started` | count | Số streaming attempts |
| `app.chat.stream.delta` | count | Số delta events đã đi qua service |
| `app.chat.stream.complete` | count | Số stream kết thúc với receipt |
| `app.chat.stream.error` | count | Số stream thất bại |
| `app.chat.stream.cancel` | count | Số subscriptions bị hủy |
| `app.chat.memory.commit.success` | count | Số lượt commit và readback đạt |
| `app.chat.memory.commit.failure` | count | Lỗi giao dịch/verify |
| `app.chat.memory.readback.mismatch` | count | Thấy data không khớp kỳ vọng |
| `app.chat.memory.revision.conflict` | count | Hai lượt dùng snapshot cũ |
| `app.chat.memory.deleted.write_rejected` | count | Write muộn bị fence |
| `app.chat.stream.duration` | seconds | Thời gian từ subscribe tới terminal |
| `app.chat.stream.time_to_first_delta` | seconds | Thời gian chờ chunk đầu |
| `app.chat.memory.persist.duration` | seconds | Thời gian commit + readback |
| `app.chat.memory.entries.active` | gauge | Số message/vector còn giữ |
| `app.chat.cost.model.tokens` | tokens | Usage model khi provider báo |
| `app.chat.cost.vector.operations` | count | Embedding/query/index operations nếu có |

Tên `app.*` là **do ứng dụng đề xuất**, không phải meter mặc định Spring AI. Spring AI Observability/Micrometer còn có observations cho ChatClient/ChatModel/EmbeddingModel/VectorStore tùy implementation; cần ghép các số liệu đó với event của capstone mà không đếm hai lần.

### 23.2. Ghi terminal outcome

Có thể instrument ở API hoặc service:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public Flux<ChatStreamEvent> observedStream(
        Actor actor,
        String conversationId,
        String turnId,
        String question,
        MeterRegistry registry) {

    return stream(actor, conversationId, turnId, question)
            .doFinally(signal -> {
                String outcome = switch (signal) {
                    case ON_COMPLETE -> "complete";
                    case ON_ERROR -> "error";
                    case CANCEL -> "cancel";
                    default -> "other";
                };

                registry.counter(
                        "app.chat.stream.terminal",
                        "outcome", outcome,
                        "feature", "verified_memory")
                        .increment();
            });
}
~~~

Đây là **method minh họa nếu được đặt bên trong `VerifiedStreamingService`** có `stream(...)` như mục 9. Muốn phân biệt `commit_failure` với `model_error` cần thêm phân loại lỗi an toàn tại vị trí tương ứng, không chỉ dựa vào `SignalType`.

Lưu ý `doFinally` quan sát signal cuối của chuỗi có thể đã qua các operator biến đổi. Một `onErrorResume` ở phía ngoài có thể biến kết quả thành complete; hãy ghi outcome tại đúng tầng mà bạn cần đo.

### 23.3. Không đưa ID và nội dung vào metric labels

Không nên:

~~~java
// BAD: conversationId là nhãn high-cardinality,
// đồng thời có thể là thông tin nhạy cảm.
registry.counter(
        "app.chat.stream.started",
        "conversationId", conversationId)
        .increment();
~~~

Chỉ dùng nhãn cardinality thấp như `feature`, `provider_tier`, `outcome` và `operation`. `turnId`/conversation ID dùng cho tracing có phân quyền, ưu tiên dạng đã ẩn/băm theo chính sách; không log raw prompt, response hay tool arguments trong production mặc định.

### 23.4. Tính chi phí khi stream lỗi hoặc hủy

Một stream bị hủy sau khi provider đã sinh tokens có thể **vẫn phát sinh phí model**. Một retry có thể tạo thêm một model invocation. Nếu có Vector Store, embedding query có thể đã hoàn thành trước khi model bắt đầu stream.

Vì vậy, có ít nhất ba mẫu số khác nhau:

- **Streaming attempts:** số lần request bắt đầu.
- **Persisted turns:** số lượt commit/readback đã được xác nhận.
- **Billable model/vector operations:** số thao tác provider thực hiện hoặc tính phí.

Không chia tổng bill chỉ cho persisted turns rồi giả định lỗi/hủy không tốn tiền.

## 24. Kiểm thử HTTP, các sự kiện SSE và hành vi mất kết nối

Unit test `VerifiedStreamingService` kiểm tra tốt việc phát `Delta` và `Persisted`. Nhưng trình duyệt thật còn đi qua codec SSE, gateway/reverse proxy, load balancer và các lớp timeout.

### 24.1. Test JSON/SSE có sự kiện delta và persisted

Với `WebTestClient`, tạo test slice dùng controller thật nhưng fake model/store:

1. Tạo actor resolver chỉ trả `Actor` đã được test xác thực.
2. Đăng ký một conversation và stub ChatModel hai chunks.
3. Gửi POST có body `{"turnId":"...","question":"..."}`.
4. Xác minh HTTP status 200 và `Content-Type: text/event-stream`.
5. Giải mã response body theo codec được cấu hình.
6. Kiểm tra event types theo thứ tự **delta → delta → persisted**.
7. Kiểm tra persisted chứa đúng turn ID và revision, không chứa text từ memory.
8. Đọc lại memory bằng gateway, xác minh cặp user/assistant.
9. Thử model error: body có thể bị cắt giữa stream; **không có persisted**.
10. Thử client cancel, xác minh service nhận cancellation và final memory không bị commit.

Dùng `WebTestClient.bindToController(...)` có thể test phần Spring WebFlux nhưng không thay thế kiểm thử qua proxy/load balancer thật. Cần tách test HTTP serialization với test bảo mật của Spring Security.

### 24.2. Hủy request trong WebTestClient

Một test hủy nên dùng upstream có `Flux.never()` hoặc `Sinks.Many`, và `PublisherProbe`/`CountDownLatch` để xác minh cancel lan tới nguồn:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

PublisherProbe<String> pending =
        PublisherProbe.of(Flux.<String>never());

Flux<String> upstream = Flux.concat(
        Flux.just("chunk-1"),
        pending.flux());

StepVerifier.create(upstream)
        .expectNext("chunk-1")
        .thenCancel()
        .verify(Duration.ofSeconds(3));

pending.assertWasSubscribed();
pending.assertWasCancelled();
~~~

Đây chỉ là **test Reactor ở tầng nguồn**. Khi tích hợp `WebTestClient`, cần thực sự subscribe vào HTTP response body rồi hủy subscription đó. Không dùng demo Flux đơn thuần để tuyên bố proxy hoặc provider đã nhận tín hiệu hủy.

### 24.3. Bảo đảm UX khi receipt không tới browser

Giả sử DB commit thành công, server phát `persisted`, nhưng mất kết nối trước khi browser nhận event. UI không thể khẳng định đã lưu cũng không thể khẳng định chưa lưu.

Thiết kế phù hợp:

~~~text
POST /api/conversations/{id}/stream
  -> nhận delta...
  -> mất kết nối trước persisted

GET /api/conversations/{id}/turns/{turnId}/status
  -> COMMITTED + revision: hiển thị đã lưu
  -> GENERATING/COMMITTING: tiếp tục chờ có kiểm soát
  -> FAILED: cho phép retry theo policy
  -> UNKNOWN: yêu cầu reconciliation
  -> DELETED/NOT_FOUND: không replay content
~~~

`GET status` là **endpoint ứng dụng cần tự tạo**. Không có phương thức Spring AI mặc định bảo đảm đối soát `turnId` cho mọi ChatMemoryRepository.

## 25. Kiểm thử tích hợp JDBC và chất lượng readback

Để nâng capstone từ demo một JVM lên hệ có persistence bền vững, cần test trên database thật hoặc một backend thử nghiệm tương thích:

### 25.1. Ma trận test bền vững

| Kịch bản | Kiểm chứng |
| --- | --- |
| Stream complete | Data đã commit, đọc lại cặp U/A theo turn ID |
| Restart ứng dụng | Mở lại conversation vẫn thấy history |
| Hai instance cùng conversation | Revision/CAS từ chối snapshot lỗi thời |
| DELETE trong lúc stream | Request cũ bị fencing; không hồi sinh dữ liệu |
| Commit thành công, mất kết nối khi gửi receipt | GET turn status trả COMMITTED |
| Timeout khi commit | Không retry blind; tra DB idempotency |
| Readback từ replica chậm | Không đánh nhầm là mất write; dùng primary/consistency |
| Hai requests cùng turnId | Không ghi/chi phí model trùng ngoài policy |
| Đầy cửa sổ memory | Cặp mới còn nguyên; lượt cũ cắt theo ranh giới |
| User khác biết UUID | Không đọc/ghi/xóa |
| Dọn conversation | Tombstone rồi purge, không tái sử dụng ID |
| JDBC connection pool cạn | API không báo persisted khi chưa ghi |
| DB deadlock/retryable error | Có retry transaction an toàn, không gọi lại model bừa |
| Lỗi serialization | Không lặng lẽ bỏ role/parts |
| Error/cancel giữa stream | Không có assistant final giả trong event log |

### 25.2. Không suy ra readback bằng SELECT là kiểm tra mọi thứ

Readback ngay sau transaction chứng minh một điều tương đối hẹp: dữ liệu mong muốn **có thể truy vấn tại thời điểm đó** từ nguồn đọc được chọn. Nó không tự kiểm chứng:

- Replication đã tới mọi vùng.
- Backup theo chính sách đã hoàn thành.
- File attachments hoặc vector embeddings đã index.
- Tool side effects đã được audit.
- Toàn bộ lịch sử cũ không bị mất do lost update ở nơi khác.
- Quyền truy cập không bị vượt ở các đường query khác.
- Nhà cung cấp LLM đã xóa prompt khỏi hệ của họ.

Muốn bảo đảm các thuộc tính trên phải có test/workflow bổ sung, không chỉ mở rộng tên `CommitReceipt`.

### 25.3. Kiểm tra ngữ cảnh theo token và chất lượng trả lời

Với `MessageWindowChatMemory.maxMessages(40)`, không được mặc định prompt chỉ có 40 tokens. Một message assistant dài có thể chứa hàng nghìn tokens.

Khi capstone vận hành thật:

1. Đặt giới hạn question bytes/characters và model output.
2. Dự trù tokens cho system prompt, tools, history, user text và output.
3. Khi history dài, cắt theo lượt hoàn chỉnh, không tách cặp tool call/result.
4. Nếu thêm semantic memory, giới hạn `topK` và đo token context thực.
5. Test chất lượng câu trả lời sau khi rút gọn history.
6. Đặt retention và xóa dữ liệu phái sinh theo consent.

## 26. Chẩn đoán nhanh các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| UI đã thấy câu trả lời nhưng refresh mất hết | Chỉ stream text, chưa commit | Chỉ đánh dấu “đã lưu” khi nhận `Persisted` |
| Dữ liệu DB có nhưng UI không nhận persisted | Mất kết nối sau commit | Tra trạng thái `turnId`, tránh retry mù |
| Stream hoàn tất nhưng không có memory | Gateway/Advisor không ghi hoặc verify lỗi | Kiểm tra commit/readback và owner |
| Test xanh dù model chưa complete | Dùng `take(1).verifyComplete()` | Test trực tiếp upstream và terminal |
| Error sau chunk nhưng có assistant final | Đang lưu từng chunk | Chỉ commit sau `onComplete` |
| Cancel không kích hoạt trong test | Nguồn đã complete trước khi hủy | Ghép `Flux.never()`/PublisherProbe |
| Không nhận receipt với model rỗng | `completeAnswer` bị từ chối vì blank | Thiết kế fallback hoặc trạng thái no-content |
| Câu trả lời dở gây thiếu context | Writer lưu partial vào history | Tách partial UI khỏi final memory |
| Hai lượt ghi chồng nhau | Hai snapshot cùng revision | CAS hoặc queue per conversation |
| Conversation đã xóa lại có message | Writer cũ không bị fence | Tombstone/epoch tại commit |
| Readback không thấy cặp mới | Window quá nhỏ, store lỗi hoặc write bị lọc | Kiểm tra backend và chính sách cửa sổ |
| Thỉnh thoảng test fail trên CI | `Thread.sleep`/scheduler race | Sinks, latch, StepVerifier timeout |
| Chạy một test đã gọi model hai lần | Cold Flux bị subscribe hai lần | Một subscription cho request |
| Event persisted xuất hiện trước chunk cuối | Commit được thực thi quá sớm | Dùng `concatWith` sau upstream complete |
| Readback thành công nhưng restart mất dữ liệu | Đang dùng in-memory repository | Dùng durable store và test restart |
| JdbcChatMemoryRepository gây lost update | `saveAll` thay snapshot khi request song song | Versioning + append transaction |
| ChatClient ghi messages hai lần | Gắn cả Memory Advisor và manual gateway | Chỉ một writer |
| User U2 thấy lịch sử U1 | Không kiểm tra ACL/tenant | Validate trước begin/retrieval |
| Tool vẫn chạy sau cancel | Side effect ngoài Reactor | Tool authorization và idempotency |
| Vector vẫn tìm được memory đã xóa | Chưa purge hoặc reindex late | Fencing và reconciliation |
| DB query block event-loop WebFlux | Gọi JDBC trực tiếp ở Reactor thread | Bounded elastic hoặc reactive driver |
| Model output vượt giới hạn | Không cap chunk accumulator | Cap bytes/chars và báo error an toàn |
| Query embedding tốn phí dù stream cancel | Retrieval đã chạy trước streaming | Metrics và cost policy riêng |

## 27. Bài thực hành tổng hợp và tiêu chí nghiệm thu

**Yêu cầu sản phẩm:** Một trợ lý học Java có memory theo conversation; hiển thị câu trả lời realtime, chỉ đánh dấu “Đã lưu” sau xác minh; hỗ trợ dừng, xóa, khôi phục, bảo mật và quan sát.

### 27.1. Lộ trình triển khai

1. Tạo project Spring Boot có Spring AI, WebFlux, test framework phù hợp.
2. Tạo `ChatMemory` với `InMemoryChatMemoryRepository` và window đủ lớn cho ít nhất một lượt.
3. Tạo `ChatClient` không gắn Advisor tự ghi cho đường custom.
4. Định nghĩa `Actor`, `ConversationSnapshot`, `CommitReceipt`, `ChatStreamEvent`.
5. Cài `VerifiedConversationMemory` và version/epoch/owner checks.
6. Trong `commitComplete`, ghi **một cặp USER + ASSISTANT final** và đọc lại.
7. Viết `VerifiedStreamingService` bằng `Flux.defer`, `StringBuilder` riêng và `concatWith`.
8. Giới hạn độ dài output; trả `onError` nếu model hoặc commit thất bại.
9. Viết `StreamingController` phát SSE event `delta`/`persisted`.
10. Bảo đảm authentication/authorization trước mọi thao tác.
11. Test complete: có delta, receipt và history đúng.
12. Test error: có thể có delta, nhưng không có receipt/final memory.
13. Test cancel: upstream nhận cancel, không commit khi chưa complete.
14. Test readback fail: không có receipt, conversation cần repair.
15. Test DELETE race: commit bị chặn sau tombstone.
16. Test concurrency: stale revision bị từ chối.
17. Test cross-tenant: người khác không đọc được conversation.
18. Thêm endpoint/query turn status và idempotency reservation trước model trong bản production.
19. Chuyển sang durable transaction/event store rồi test restart và hai instance.
20. Nếu bật Vector Store, xây pipeline memory riêng với filter và deletion policy.
21. Đo error/cancel/persisted ratio, latency, token usage và repair backlog.
22. Tổng hợp test evidence và các giới hạn chưa giải quyết.

### 27.2. Checklist nghiệm thu

| Tiêu chí | Bắt buộc | Bằng chứng |
| --- | --- | --- |
| Có realtime deltas | Có | StepVerifier delta ordering |
| Persisted chỉ sau upstream complete | Có | Test complete và error/cancel |
| Readback có đúng U/A | Có | Store test + integration |
| Không có final memory khi error trước complete | Có | Test error |
| Không có final memory khi cancel trước complete | Có | Test cancel |
| Không có late write sau DELETE | Có | Test Sinks + DB fencing |
| Không lost update giữa hai lượt | Có | Revision/CAS test |
| Không đọc nhầm tenant | Có | Cross-tenant test |
| Không tạo hai writer trên cùng ChatClient | Có | Config review |
| Có idempotency/turn status production | Có khi triển khai thật | Unique key + retry tests |
| Durable qua restart | Có khi triển khai thật | DB integration |
| SSE ack có ý nghĩa rõ | Có | HTTP contract test |
| Giới hạn output/context | Có | Limit/error tests |
| Không log nội dung riêng tư | Có | Logging/metrics inspection |
| Vector memory có scope và purge | Nếu dùng semantic memory | Index/deletion tests |
| Tool side effects được kiểm soát | Nếu dùng tools | Idempotency/permission tests |

### 27.3. Thước đo đánh giá capstone

- **Đúng reactive lifecycle:** complete/error/cancel được phân biệt, không có false success.
- **Đúng memory contract:** data kiểm tra được sau khi ghi, không ghi partial như final.
- **Đúng concurrency:** snapshot/version/epoch và deletion race được xử lý rõ.
- **Đúng security:** user/tenant có quyền, không chia sẻ ID vô tình.
- **Đúng vận hành:** restart, retry, readback không chắc chắn, metrics và chi phí có quy trình.
- **Đúng phạm vi:** phân biệt bản demo in-memory với kiến trúc production đã chứng minh bằng integration.

## 28. Câu hỏi tự kiểm tra

**1. Vì sao nhận một chunk chưa đủ để đánh dấu “đã lưu”?**

Vì chunk chỉ là nội dung đang sinh; stream có thể `onError`/`cancel` hoặc store thất bại sau đó.

**2. Khi nào `VerifiedStreamingService` bắt đầu commit?**

Khi upstream deltas phát `onComplete`; `concatWith` mới subscribe vào `Mono.fromCallable(commitComplete)`.

**3. Nếu model stream bị lỗi sau chunk đầu, có lưu assistant final không?**

Không theo chính sách capstone. Có thể ghi event attempt/partial riêng nếu sản phẩm yêu cầu, nhưng không dùng nó như assistant final trong prompt.

**4. Hủy subscription sau khi transaction commit đã bắt đầu có luôn ngăn lưu thành công không?**

Không. Transaction có thể đã commit; cần turn status/idempotency để biết kết quả thật.

**5. Readback với InMemoryChatMemoryRepository chứng minh điều gì?**

Chứng minh dữ liệu có thể được đọc lại trong bộ nhớ tiến trình ở thời điểm test. Nó không chứng minh durability qua restart.

**6. Vì sao gateway cần epoch và revision?**

Epoch chống lượt cũ ghi sau xóa/thu hồi; revision chống hai lượt cùng ghi dựa trên snapshot cũ.

**7. Vì sao không để MessageChatMemoryAdvisor ghi cùng lúc với gateway?**

Hai writers có thể tạo duplicate messages, ghi ngoài hàng rào và làm sai thứ tự/verified receipt.

**8. Tại sao `Flux.defer` cần thiết?**

Để mỗi subscription có snapshot/buffer mới; không chia sẻ `StringBuilder` mutable giữa các lượt hoặc user.

**9. `take(1).verifyComplete()` chứng minh model đã hoàn tất không?**

Không. `take(1)` có thể cancel upstream rồi tự complete downstream.

**10. Nếu client đã nhìn thấy answer nhưng không nhận persisted, có nên retry model ngay?**

Không. Commit có thể đã thành công nhưng ACK mất; cần tra trạng thái `turnId` trước.

**11. Vì sao không giữ DB lock suốt thời gian ChatModel stream?**

Lời gọi model/network có thể dài, gây giữ connection/lock, timeout và contention. Chỉ dùng transaction ngắn khi begin/commit/delete.

**12. Khi nào dùng Session Memory thay ChatMemory cũ?**

Khi cần event log bền vững, tool calls/results đầy đủ, prompt view/compaction theo lượt hoặc API 2.1 mới. Vẫn cần guard và authorization.

**13. `persisted` có đồng nghĩa Vector Store đã tạo embedding xong không?**

Không theo contract của capstone. Nó xác nhận core ChatMemory; semantic indexing là pipeline khác.

**14. Một người biết UUID conversation của người khác có đọc được không?**

Không. UUID chỉ là khóa; mọi begin/commit/delete phải kiểm tra owner/tenant từ authentication đáng tin.

**15. Stream cancel có chắc provider không tính phí nữa không?**

Không. Provider có thể đã xử lý token, query embedding hoặc tool calls trước khi nhận tín hiệu cancel.

**16. Nếu readback không thấy đúng hai message cuối thì nên làm gì?**

Không phát receipt. Đánh dấu trạng thái cần sửa/đối soát, tránh retry insert mù vì write có thể đã xảy ra một phần.

**17. Có nên dùng `ChatMemory.clear(id)` làm toàn bộ workflow xóa không?**

Không nếu còn event log, Vector Store, file/cache và writer đang chạy. Cần tombstone, fencing và purge theo scope.

**18. Làm sao bảo đảm một câu trả lời phát ra là chính xác về nghiệp vụ?**

Receipt chỉ xác minh **lưu đúng dữ liệu**, không bảo đảm nội dung model là đúng. Cần đánh giá chất lượng/RAG/tool outputs riêng.

## 29. Tổng kết và tài liệu tham khảo

**Capstone hoàn chỉnh khi ứng dụng phân biệt ba mốc: text đã được sinh, stream đã hoàn tất và dữ liệu đã được lưu/đọc lại đúng.** Trong hệ streaming có bộ nhớ, chỉ nhận chunk không đủ để tuyên bố người dùng có thể tiếp tục cuộc hội thoại một cách đáng tin.

Những nguyên tắc chính:

1. `ChatClient.stream().content()` chỉ là nguồn text deltas.
2. `Flux.defer` cấp context riêng cho mỗi subscription.
3. `concatWith` trì hoãn giai đoạn lưu cho tới khi upstream complete.
4. `CommitReceipt` chỉ được phát sau khi store xác minh dữ liệu.
5. `onError` và `cancel` trước complete không biến partial thành assistant final.
6. Readback là kiểm chứng có giới hạn; in-memory không có durability.
7. State/epoch/revision/idempotency và transaction cần được thiết kế nếu có nhiều requests/nodes.
8. Memory Advisor và custom gateway không được cùng âm thầm ghi một lịch sử.
9. Xóa conversation phải ngăn late writer, không chỉ gọi `clear`.
10. Session Memory, Vector Store, tool calling và observability có workflow/contract riêng.

Một tiến trình triển khai có kiểm chứng là **unit test StepVerifier → fake ChatModel qua ChatClient → memory readback → HTTP SSE → DB transaction/restart → DELETE/concurrency → monitoring/retention**. Đừng coi việc Markdown có code đúng cấu trúc là bằng chứng code đã biên dịch hoặc chạy trên môi trường production.

### Tài liệu chính thức

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient.stream().content()`, `chatResponse()` và Advisor integration.
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatModel.stream(Prompt)`, `ChatResponse` và model usage.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và API deprecated 2.1.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor` và lifecycle.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only session log, view và repository.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): SessionAdvisors và streaming/session events.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, retrieval filters và semantic memory.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient/ChatModel/Embedding/Vector observations, metrics và lưu ý bảo mật.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, `PublisherProbe`, virtual time và tín hiệu complete/error/cancel.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Flux.defer`, `concatWith`, `doFinally`, backpressure và scheduling.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries và xử lý dữ liệu.
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): HTTP streaming, SSE và WebTestClient.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks, thứ tự commit và delete.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): snapshot, version conflicts và concurrency.

**Ghi chú phạm vi:** Bản in-memory phục vụ học tập; bản durable store, authorization adapter, idempotency status API và integration với provider/backend thật cần được triển khai, chạy test và đối chiếu Spring AI BOM của dự án trước khi dùng production.



