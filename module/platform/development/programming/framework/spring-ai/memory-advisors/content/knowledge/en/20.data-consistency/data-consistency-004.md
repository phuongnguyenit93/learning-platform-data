# Đồng bộ giữa nhiều bản sao ứng dụng dùng repository chung

## 1. Vấn đề: dùng cùng database vẫn có thể mất hội thoại

Hãy xét một trợ giảng Java chạy **ba bản sao Spring Boot** sau load balancer. Người học đang sử dụng một conversation có ID `C-42`. Request thứ nhất đến **App A**: “Dự án hiện dùng Java 21”. Ngay sau đó, người học gửi request thứ hai đến **App B**: “Database của mình là PostgreSQL”. Cả hai instance có `ChatClient`, `MessageChatMemoryAdvisor` và `MessageWindowChatMemory`, đều kết nối đến **cùng một `ChatMemoryRepository` JDBC**.

Dùng chung repository giúp App B có cơ hội đọc lại ngữ cảnh mà App A đã lưu; tuy nhiên **không bảo đảm hai lượt được xử lý tuần tự**, càng không bảo đảm không mất message. Khi hai instance cùng đọc một snapshot rồi ghi lại snapshot đã sửa, kết quả cuối có thể chỉ còn **một trong hai cập nhật**. Ngay cả khi database ghi hoàn toàn thành công, prompt của hai lần gọi model vẫn có thể dựa trên **hai ảnh chụp cũ** khác nhau.

Bài **“Đồng bộ giữa nhiều bản sao ứng dụng dùng repository chung”** thuộc chương **Nhất quán dữ liệu** trong module **SPRING_AI_MEMORY_ADVISORS**. Mục tiêu là hiểu sâu cách quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; từ đó vận hành an toàn khi lưu/truy xuất message qua JDBC, NoSQL, cửa sổ thông điệp hoặc bộ nhớ ngữ nghĩa với Vector Store, trong khi bảo vệ quyền riêng tư, chi phí và tính nhất quán.

**Kết quả học tập:**

1. Phân biệt các khái niệm **shared persistence**, **read-your-writes**, **lost update**, **stale read**, **linearizable writes**, **turn ordering** và **idempotency**.
2. Trình bày vì sao `MessageWindowChatMemory.add` kết hợp `get → process → saveAll` có nguy cơ lost update giữa nhiều app instance.
3. Chỉ ra lý do `MessageChatMemoryAdvisor` thường ghi user **trước** khi gọi model và assistant **sau** khi có response, làm xuất hiện các trạng thái trung gian.
4. Tạo mô phỏng hai writer cạnh tranh và kiểm tra bằng kiểm thử có điều khiển lịch thực thi.
5. Thiết kế các phương án **serialize theo conversation**, **CAS/optimistic locking**, **queue/lease có fencing** và phân biệt ưu/nhược của chúng.
6. Tránh các phương án không đủ như sticky session, `synchronized` trong một JVM, Redis Pub/Sub hoặc chỉ bật transaction quanh một thao tác `saveAll`.
7. Sử dụng `SessionRepository.getEventVersion`, `appendEvents(expectedVersion)` và event log của Spring AI 2.1+ đúng phạm vi.
8. Thiết kế cơ chế lỗi/retry/idempotency, cache invalidation, authorization và quan sát production.

> **Phạm vi phiên bản:** Spring AI **2.1.0** đánh dấu `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` cùng các repository Chat Memory cũ là *deprecated*, dự kiến loại bỏ trong 3.0.0. **Session Memory** là hướng thay thế; `VectorStoreChatMemoryAdvisor` không bị deprecated. Vì vậy bài trình bày cả phương án **giảm rủi ro ở hệ cũ** và cơ chế **session/event log mới**. Khi sử dụng Spring AI 1.x, 2.0 hay một bản 2.1.x cụ thể, luôn đối chiếu Javadoc/source của đúng dependency.

## 2. Kiến trúc nhiều instance dùng chung một repository

```mermaid
flowchart TD
    USER["Người dùng gửi các lượt chat"] --> LB["Load balancer"]
    LB --> A["App A: ChatClient + Memory Advisor"]
    LB --> B["App B: ChatClient + Memory Advisor"]
    LB --> C["App C: ChatClient + Memory Advisor"]
    A --> MEMA["MessageWindowChatMemory A"]
    B --> MEMB["MessageWindowChatMemory B"]
    C --> MEMC["MessageWindowChatMemory C"]
    MEMA --> DB[("ChatMemoryRepository chung: JDBC/NoSQL")]
    MEMB --> DB
    MEMC --> DB
    A -. "Gọi model" .-> LLM["ChatModel provider"]
    B -. "Gọi model" .-> LLM
    C -. "Gọi model" .-> LLM
```

**Điều đã đạt được:** cả ba app dùng chung một kho message, nên nếu một lượt đã ghi thành công và lượt sau đọc đúng nguồn mới nhất, việc đổi node không nhất thiết mất ngữ cảnh.

**Điều chưa được bảo đảm:** ba process có lịch xử lý, heap, cache và lời gọi model độc lập. Không có một mutex/transaction tự động bao trùm **từ lúc tải history đến khi ghi phản hồi cuối** chỉ vì cùng database.

| Mối quan tâm | Repository chung giúp gì? | Còn thiếu gì? |
| --- | --- | --- |
| Persistence | Message không phụ thuộc heap của một app. | Cần backup, retention và hỗ trợ tool type phù hợp. |
| Phục hồi sau restart | Node mới đọc lại state đã commit. | Không tự khôi phục request đang dở hoặc model đã gọi. |
| Chuyển request giữa app | App khác có thể đọc cùng `conversationId`. | Phải kiểm tra ID, tenant, quyền và stale cache. |
| Lost update | Database có thao tác ghi thành công. | Cần serial processing hoặc version/CAS xuyên thao tác cập nhật. |
| Thứ tự lượt | Repository có thể trả message theo thứ tự lưu. | **Thứ tự lưu** không nhất thiết trùng **thứ tự người dùng gửi**. |
| Prompt nhất quán | Mỗi request có thể nạp message hiện có. | Concurrent request có thể tạo prompt từ snapshot chưa có lượt kia. |
| Xóa dữ liệu | Có nơi xóa chính. | Cần xử lý in-flight requests và cache/vector/backup. |

### 2.1. Đừng dùng InMemoryChatMemoryRepository cho dữ liệu chung

`InMemoryChatMemoryRepository` lưu dữ liệu trong bộ nhớ của **một JVM**. Dù App A và App B đều khai báo `@Bean ChatMemoryRepository` cùng kiểu, đó vẫn là **hai instance khác nhau** ở hai process. Không có “chia sẻ memory” chỉ vì tên bean giống nhau.

Nếu cần persistent shared storage, chọn repository JDBC/NoSQL được hỗ trợ, cấu hình cùng nguồn dữ liệu và schema/collection phù hợp. Nếu dùng `RedisChatMemoryRepository` của Spring AI, Redis là **repository chia sẻ** chứ không mặc nhiên là cache L2 đứng trước một SQL repository khác; phân biệt rõ vai trò từng cấu hình.

### 2.2. Shared DB không có nghĩa mọi node đọc được ngay

Ngay cả với một database logic chung:
- App A có thể ghi vào primary còn App B đọc qua **read replica bị trễ**.
- App B có thể giữ một snapshot cũ trong **Caffeine/L1 cache**.
- Redis/L2 cache có thể chưa nhận invalidation.
- Transaction của App B đã bắt đầu trên một **snapshot isolation** cũ.
- Hai request có thể đã lấy dữ liệu **trước khi** bất kỳ node nào commit.

Vì vậy “cùng JDBC URL” mới chỉ là **điều kiện cần về lưu trữ**, không phải bằng chứng của read-your-writes hay thứ tự xử lý end-to-end.

## 3. Hợp đồng ChatMemoryRepository và điểm phát sinh lost update

`ChatMemoryRepository` cung cấp các thao tác cơ bản:

```java
public interface ChatMemoryRepository {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

Đây là chữ ký rút đúng theo API Chat Memory 2.1. **`saveAll` thay thế toàn bộ danh sách message của một conversation**, không phải “append message này vào cuối một log có version”.

Ở mức logic, `MessageWindowChatMemory.add` thực hiện:

```text
current = repository.findByConversationId(conversationId)
combined = combine(current, incomingMessages)
trimmed = applySystemMessageAndTurnWindowRules(combined, maxMessages)
repository.saveAll(conversationId, trimmed)
```

Đây là **pseudocode mô tả hành vi**, không phải đoạn copy source. Ở Spring AI 2.1, eviction của `MessageWindowChatMemory` giữ `SystemMessage` theo quy tắc implementation, và khi cắt lịch sử sẽ tránh cắt ngang **turn** nếu cần. **Không dùng số message làm đại diện tuyệt đối cho số lượt hoặc số token.**

### 3.1. Hai node đọc cùng snapshot

Giả sử DB ban đầu có `H0 = [U0, A0]`. App A nhận `UA`, App B nhận `UB`:

```mermaid
sequenceDiagram
    autonumber
    participant A as App A
    participant B as App B
    participant D as Shared Repository
    A->>D: findByConversationId(C1)
    D-->>A: H0
    B->>D: findByConversationId(C1)
    D-->>B: H0
    Note over A: newA = H0 + UA
    Note over B: newB = H0 + UB
    A->>D: saveAll(C1, newA)
    Note over D: DB = H0 + UA
    B->>D: saveAll(C1, newB)
    Note over D: DB = H0 + UB
    Note over A,B: UA đã bị mất khỏi snapshot
```

Cả `saveAll` đều có thể trả về thành công. Dữ liệu cuối chỉ còn `UB`, vì App B ghi **snapshot được tạo từ H0** sau App A.

**Đây là lost update.** Không phải lỗi mạng hay exception. Nó xảy ra vì API không có tham số `expectedVersion` để nói “chỉ ghi nếu H0 vẫn là phiên bản hiện hành”.

### 3.2. Lượt xử lý model còn có nhiều ghi hơn

Với `MessageChatMemoryAdvisor` mặc định (nằm ngoài tool loop), chuỗi thường là:

```text
App A:
  before: get(C1) -> H0
          add(C1, UA)           // Ghi USER trước khi model chạy
  model : tạo AA
  after : add(C1, AA)           // Ghi ASSISTANT sau khi có response

App B:
  before: get(C1) -> H0 hoặc H1
          add(C1, UB)
  model : tạo AB
  after : add(C1, AB)
```

Vì `add` mỗi lần có thể lại làm `read → process → saveAll`, ta có **ít nhất hai giai đoạn ghi** cho một lượt hỏi đáp thông thường. Khi hai request cùng `conversationId` chạy song song, không chỉ có lost update: thứ tự có thể thành `[UA, UB, AA, AB]`, một câu trả lời của A có thể đứng sau câu hỏi B, và cả hai model có thể được gọi khi chưa thấy câu hỏi của nhau.

**Kết luận quan trọng:** đảm bảo “mỗi thao tác ghi DB là transaction nguyên tử” **không đủ** để đảm bảo “một lượt hội thoại là transaction nguyên tử”. Lời gọi model thường nằm ngoài transaction của database và không thể rollback token/chi phí đã phát sinh.

### 3.3. Ba loại thứ tự khác nhau

| Khái niệm | Ví dụ | Có thể dùng làm chuẩn không? |
| --- | --- | --- |
| **Arrival order** | A gửi lúc 10:00:00, B gửi lúc 10:00:01. | Cần một sequencer/ID server nếu nghiệp vụ yêu cầu. |
| **Model completion order** | B trả sau 1 giây, A trả sau 5 giây. | Không phản ánh trình tự người dùng gửi. |
| **Persisted order** | DB lưu UA, UB, AB, AA. | Phản ánh thao tác ghi, không tự ghép lại đúng các lượt. |

Một repository có `timestamp` hay `sequence_id` giúp **đọc thứ tự các bản ghi đã lưu**, nhưng không tự khôi phục update đã bị ghi đè và không gán đúng quan hệ giữa request A/B nếu không có turn/request identifiers.

## 4. Những cấp độ nhất quán cần phân biệt

| Mức hoặc tính chất | Ý nghĩa trong chat | Khi nào cần |
| --- | --- | --- |
| **Eventual consistency** | Node B có thể đọc history cũ trong một khoảng, cuối cùng sẽ thấy state mới. | Có thể chấp nhận với dashboard/metadata không nhạy cảm. |
| **Read-your-writes** | Sau khi A hoàn tất một lượt, request kế tiếp của chính conversation thấy thông điệp vừa commit. | Trợ lý hội thoại thông thường. |
| **No lost update** | Hai thay đổi cùng conversation không âm thầm ghi đè nhau. | Cần cho mọi hệ lưu memory quan trọng. |
| **Idempotency** | Retry một request không tạo thêm lượt nghiệp vụ tương đương. | API có timeout/retry, mobile mạng chập chờn. |
| **Linearizable state transition** | Một cập nhật có điểm commit rõ ràng và kiểm tra trạng thái mới nhất. | Các tác vụ cần state chính xác, quyền, nhạy cảm. |
| **Serial conversation execution** | Các lượt cùng conversation được chạy lần lượt từ đọc prompt → model/tools → lưu kết quả. | Hội thoại có phụ thuộc thứ tự, tool loop, pause/resume. |
| **Cross-store consistency** | Raw history, memory window, Vector Store/cache cùng phản ánh chính sách cập nhật/xóa. | Ứng dụng nhiều tầng lưu, compliance. |

**No lost update ≠ serial conversation execution.** Giả sử một event store append thành công cả UA và UB bằng CAS, hai model vẫn có thể đã sinh AA/AB dựa trên **H0** mà không thấy lời của nhau. Để phản hồi B **dựa trên phản hồi A**, phải đưa các lượt vào một thứ tự thực thi rõ ràng, không chỉ ghi log đúng thứ tự sau cùng.

## 5. Sticky session và synchronized: giải pháp không đủ

### 5.1. Sticky session qua load balancer

Cho mọi request từ cùng browser quay về một node có thể giúp giảm cache miss. Tuy nhiên:
- Hai tab hoặc hai thiết bị có thể gửi qua route khác nhau.
- Node có thể bị restart, scale-down, deploy rolling hoặc failover.
- Một node vẫn có thể chạy **nhiều request cùng ID ở nhiều thread**.
- Browser cookie không phải một khóa độc quyền phân tán.
- Các tác vụ nền, retry, consumer queue có thể bỏ qua load balancer.

Vì vậy sticky session **không phải tính đúng đắn**; có thể là một tối ưu định tuyến khi đã có cơ chế đồng bộ thực sự.

### 5.2. synchronized / ReentrantLock ở JVM

`synchronized(lockFor(id))` hoặc `ReentrantLock` chỉ bảo vệ **các thread thuộc cùng instance**. App A và App B có hai heap, hai lock object. Một `ConcurrentHashMap` chỉ giúp map local thread-safe; nó không làm cho chuỗi `get/process/saveAll` trên hai process trở thành một thao tác nguyên tử.

Đặt một lock global quanh mọi conversation còn làm giảm thông lượng vô lý: request của người X có thể phải đợi model của người Y. Nếu cần serialize, **khóa/queue theo conversation** và giới hạn số request đang chờ.

### 5.3. Transaction cho saveAll có đủ không?

Ngay cả khi `saveAll` của JDBC dùng một transaction xóa và ghi lại các rows:
- A và B đều đã đọc H0 trước đó.
- Hai transaction ghi tuần tự H0+UA rồi H0+UB.
- Kết quả vẫn có thể mất UA dù từng `saveAll` nguyên tử.

Một transaction **chỉ quanh phương thức saveAll** không cung cấp compare-and-set cho ảnh chụp đã đọc từ trước.

Đặt `@Transactional` bao quanh **toàn bộ lời gọi LLM** cũng không phải giải pháp mặc định: transaction và DB lock có thể sống nhiều giây/phút, gây lock contention, connection exhaustion, deadlock; database rollback không hủy được tool side effect hoặc phí model. Hệ thống cần tách một **giai đoạn claim/serialize** khỏi transaction ngắn ghi dữ liệu.

## 6. Bảng chọn giải pháp ở cấp độ kiến trúc

| Giải pháp | Có ngăn lost update? | Có tuần tự hóa prompt/model? | Đổi lại |
| --- | --- | --- | --- |
| Chỉ dùng repository chung | **Không bảo đảm** | Không | Đơn giản, có persistence. |
| Sticky routing + lock cục bộ | Không khi failover/đa node | Chỉ một phần | Rất dễ sai khi scale. |
| Cache/Redis PubSub invalidation | Không | Không | Chỉ cải thiện đường đọc. |
| Transaction một lần `saveAll` | Không chắc | Không | Bảo vệ write nội bộ, không bảo vệ read-modify-write. |
| Snapshot CAS với expectedVersion | **Có thể**, nếu mọi writer dùng CAS đúng | **Không** | Xung đột phải retry/rebase. |
| Queue/actor **theo conversation** | Có, nếu có một writer đúng nghĩa | **Có**, nếu giữ quyền đến khi lượt kết thúc | Cần quản lý backlog, crash recovery. |
| Lease phân tán + **fencing token** + versioned writes | Có thể, khi storage từ chối writer quá hạn | Có, nếu admission/lease bảo vệ toàn lượt | Phức tạp, cần timeout và xử lý model in-flight. |
| Session Memory event log + atomic versioned append | Bảo vệ nhóm event và log append | **Không tự động** | Vẫn phải serialize các lời gọi cùng session. |

Một sản phẩm có thể kết hợp **Session Memory + per-session queue**, hoặc **legacy Chat Memory + per-conversation serialization**. Với tính đúng đắn cao, chọn một cơ chế nguồn sự thật và ghi rõ **mọi đường ghi đều phải tuân thủ cơ chế ấy**, kể cả background jobs và tool workflows.

## 7. Thực hành: chứng minh lost update bằng hai bộ nhớ dùng chung repository

Không cần gọi LLM để tái hiện lỗi: vấn đề xảy ra ở thao tác lưu snapshot. Test dưới đây chủ động khiến **hai thread đọc xong cùng snapshot** rồi mới cho phép ghi. Hai `MessageWindowChatMemory` độc lập đóng vai hai app instance; cả hai cùng sử dụng một `ChatMemoryRepository` giả.

### 7.1. Repository chặn hai lần đọc đầu ở một điểm hẹn

```java
import java.util.List;
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

final class BarrierChatMemoryRepository implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate;
    private final CyclicBarrier bothReadsFinished = new CyclicBarrier(2);
    private final AtomicInteger reads = new AtomicInteger();

    BarrierChatMemoryRepository(ChatMemoryRepository delegate) {
        this.delegate = delegate;
    }

    @Override
    public List<Message> findByConversationId(String id) {
        List<Message> snapshot = delegate.findByConversationId(id);

        // Chỉ hai lần đọc đầu phải đợi nhau.
        if (reads.incrementAndGet() <= 2) {
            try {
                bothReadsFinished.await(5, TimeUnit.SECONDS);
            }
            catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", e);
            }
            catch (BrokenBarrierException | TimeoutException e) {
                throw new IllegalStateException("Barrier failed", e);
            }
        }
        return snapshot;
    }

    @Override
    public void saveAll(String id, List<Message> messages) {
        delegate.saveAll(id, messages);
    }

    @Override
    public void deleteByConversationId(String id) {
        delegate.deleteByConversationId(id);
    }

    @Override
    public List<String> findConversationIds() {
        return delegate.findConversationIds();
    }
}
```

Khi thread A và B cùng vào `findByConversationId`, mỗi thread đã có `snapshot` trả về từ backend **trước** khi hai thread qua barrier. Sau đó cả hai xử lý độc lập và `saveAll`. Đây là phương pháp **điều khiển lịch thực thi** đáng tin hơn việc cho hai thread chạy ngẫu nhiên và mong race xảy ra.

### 7.2. JUnit 5 minh họa mất cập nhật

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class SharedRepositoryRaceTest {

    @Test
    void twoReadersCanOverwriteEachOther() throws Exception {
        // Một "database" chung trong test.
        var persistent = new InMemoryChatMemoryRepository();
        var coordinated = new BarrierChatMemoryRepository(persistent);

        // Hai ChatMemory độc lập giống hai application instances.
        ChatMemory nodeA = MessageWindowChatMemory.builder()
                .chatMemoryRepository(coordinated)
                .maxMessages(10)
                .build();

        ChatMemory nodeB = MessageWindowChatMemory.builder()
                .chatMemoryRepository(coordinated)
                .maxMessages(10)
                .build();

        String id = "shared-conversation";
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<?> a = pool.submit(
                    () -> nodeA.add(id, new UserMessage("Từ app A")));
            Future<?> b = pool.submit(
                    () -> nodeB.add(id, new UserMessage("Từ app B")));

            a.get(10, TimeUnit.SECONDS);
            b.get(10, TimeUnit.SECONDS);

            // Cả hai thread đều thấy [], rồi ghi snapshot của riêng mình.
            // saveAll thay thế toàn bộ conversation -> còn 1 message.
            assertEquals(1, persistent.findByConversationId(id).size());
        }
        finally {
            pool.shutdownNow();
        }
    }
}
```

Đây là **test mô phỏng tình huống rủi ro**, không phải test chất lượng production của `InMemoryChatMemoryRepository`. `CyclicBarrier` được dùng để **cố tình tạo** hai snapshot cùng phiên bản, vì vậy kết quả một message ở đây có tính tái lập khi các API hoạt động như mô tả.

**Điều test chứng minh:** việc backend dùng map thread-safe hoặc mỗi `saveAll` thành công **không đủ** để bảo toàn hai thao tác `read-modify-write` độc lập. Nếu thay backend bằng JDBC thực mà không có CAS/serialization, vẫn phải kiểm thử race ở đúng dialect và transaction isolation đang dùng.

## 8. Phương án A: tuần tự hóa một conversation trong một instance

Trong ứng dụng **chỉ có một instance**, có thể đặt một `ReentrantLock` quanh **toàn bộ** lần gọi `ChatClient` của cùng conversation. Điều này khác với khóa riêng từng `find` hoặc `saveAll`.

### 8.1. Ví dụ service với khóa theo ID

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LocalConversationTurnService {

    private final ChatClient chatClient;
    private final ConcurrentMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<>();

    public LocalConversationTurnService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(
            String authorizedConversationId,
            String question) {

        ReentrantLock lock = locks.computeIfAbsent(
                authorizedConversationId,
                key -> new ReentrantLock());

        lock.lock();
        try {
            return chatClient.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID,
                            authorizedConversationId))
                    .call()
                    .content();
        }
        finally {
            lock.unlock();
        }
    }
}
```

**Phạm vi:** `authorizedConversationId` phải được cấp từ một bước xác thực/ủy quyền trước đó. Code chỉ minh họa phương thức `call()` đồng bộ của **một JVM**. Trong hệ thực, cần timeout, giới hạn số request đang đợi và tránh giữ vô hạn lock object trong `ConcurrentHashMap`; khi eviction lock, không được tạo hai lock khác nhau cho một conversation đang hoạt động.

### 8.2. Ưu điểm và giới hạn

Với cùng JVM, A đang gọi model có lock C1; B cùng C1 phải đợi A hoàn tất cả `before → model → after`. Request C2 dùng lock khác nên có thể xử lý đồng thời.

Tuy nhiên:
- App A và App B có **hai** `ConcurrentHashMap` và **hai** lock C1.
- Restart hoặc request đi sang instance khác bỏ qua lock trước.
- Một lời gọi LLM dài giữ lock và tăng thời gian chờ của B.
- Nếu gọi `.stream()`, **chỉ tạo đối tượng `Flux` dưới lock rồi trả về là sai**: lock phải bao phủ toàn bộ quá trình subscribe/stream completion/cancellation theo đúng reactive contract. Không nên dùng một `ReentrantLock` theo thread một cách ngây thơ qua nhiều scheduler.
- Lock không bảo vệ khỏi writer khác truy cập trực tiếp repository qua job/tool/endpoint riêng.

Vì thế pattern này **có ích cho demo hoặc hệ một instance**, không phải giải pháp cuối cho cluster.

## 9. Phương án B: hàng đợi theo conversation cho nhiều instance

Một giải pháp mạnh về **thứ tự toàn bộ lượt** là dùng **một consumer đang giữ quyền xử lý** cho mỗi conversation tại một thời điểm. Các conversation khác nhau vẫn chạy song song.

```mermaid
flowchart TD
    API["API nhận user message + requestId"] --> AUTH["AuthZ conversation"]
    AUTH --> QUEUE[("Durable request queue / DB work table")]
    QUEUE --> LEASE{"Claim conversation C1?"}
    LEASE -->|Đang có writer| WAIT["Giữ request trong hàng đợi"]
    LEASE -->|Có quyền| W["Worker nắm quyền C1"]
    W --> READ["Đọc history mới nhất"]
    READ --> MODEL["ChatClient + model/tools"]
    MODEL --> SAVE["Ghi response + trạng thái request"]
    SAVE --> ACK["ACK / release claim C1"]
    ACK --> LEASE
```

### 9.1. Contract của hàng đợi

Một công việc nên có:
- `tenantId`, `conversationId` đã kiểm tra quyền;
- `requestId` hoặc idempotency key;
- thứ tự `turnSeq` do server cấp **trong phạm vi conversation**;
- tham chiếu payload/prompt và hash để phát hiện gửi lại một ID với nội dung khác;
- trạng thái `RECEIVED / PROCESSING / COMPLETED / FAILED / CANCELLED`;
- `leaseOwner`, `leaseUntil`, `fencingToken` hoặc generation;
- lỗi retry, số lần retry, thời điểm bắt đầu/kết thúc.

**Không suy ra thứ tự nghiệp vụ chỉ từ timestamp trên từng app**. Đồng hồ hai node có thể lệch, hai request có thể được nhận gần đồng thời. Nếu cần thứ tự tuyệt đối, cấp `turnSeq` theo transaction/sequence thích hợp ở nguồn chuẩn.

### 9.2. Pseudocode xử lý một lượt

```text
handle(job):
    verifyOwnerAndTenant(job.conversationId, job.authenticatedUser)

    claim = acquireConversationClaim(job.conversationId)
    if claim.unavailable:
        requeue(job)
        return

    try:
        if jobAlreadyCompleted(job.requestId):
            return savedResponse(job.requestId)

        history = readLatestCommittedHistory(job.conversationId)
        answer = invokeChatClient(job, history)

        commitIfCurrentOwner(
            conversationId = job.conversationId,
            fencingToken = claim.token,
            requestId = job.requestId,
            response = answer
        )
        markCompleted(job.requestId)
    finally:
        releaseIfOwnerStillCurrent(claim)
```

**Pseudocode**, không phải API của Spring AI. Chỗ `commitIfCurrentOwner` phải được backend kiểm tra **nguyên tử**; lock lease hết hạn không được cho phép một writer cũ commit sau writer mới.

### 9.3. Tại sao cần fencing token?

Giả sử App A được cấp lease token **41**, sau đó bị pause trong lúc gọi model. Lease hết hạn, App B nhận token **42**, hoàn thành một lượt và commit. App A “tỉnh lại” và muốn ghi kết quả cũ. Nếu DB chỉ kiểm tra “A từng có lock”, nó vẫn có thể ghi đè.

Với **fencing**, mỗi write đi kèm token; storage từ chối token **thấp hơn token hiện hành**. Cần token tăng đơn điệu/được quản lý bởi nguồn chuẩn, và mọi đường ghi dữ liệu quan trọng phải thực thi kiểm tra ấy.

**Redis lock bằng `SET NX PX` một mình không cung cấp fencing**. Nó có thể hạn chế cạnh tranh nhưng không ngăn một process đang pause rồi resume ghi dữ liệu khi lease của nó đã hết hạn. Nếu không có version/fencing ở DB, không nên tuyên bố có bảo đảm mạnh.

### 9.4. Điểm khó khi giữ quyền qua lời gọi LLM

Model có thể chạy lâu, streaming có thể kéo dài, tool có thể cần người dùng xác nhận. **Không nên giữ database transaction mở suốt khoảng này**. Thường cần:
- claim/lease ngắn, commit nhanh ở DB;
- worker giữ quyền logic bằng lease và heartbeat;
- phần ghi cuối xác minh token/owner còn hợp lệ;
- trường hợp timeout hoặc node crash có recovery workflow;
- side effect của tool được kiểm soát bằng idempotency key/outbox, không chỉ token của conversation.

Queue phải có giới hạn backlog; nếu người dùng gửi mười câu liên tiếp, UI cần phản ánh trạng thái **đang chờ** thay vì âm thầm chạy tất cả và trả lời không theo thứ tự.

## 10. Phương án C: lưu snapshot có version và compare-and-set

Nếu không thể serialize toàn bộ lượt nhưng cần ngăn mất cập nhật ở **mức lưu trữ**, có thể thiết kế một repository **tùy biến** với optimistic concurrency.

### 10.1. Dữ liệu snapshot phiên bản

Ví dụ schema **do ứng dụng tự thiết kế** trên PostgreSQL:

```sql
CREATE TABLE conversation_snapshot (
    conversation_id VARCHAR(64) PRIMARY KEY,
    tenant_id        VARCHAR(128) NOT NULL,
    version          BIGINT NOT NULL DEFAULT 0,
    messages_json    JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

**Không nhầm bảng này với schema `SPRING_AI_CHAT_MEMORY` của `JdbcChatMemoryRepository` Spring AI.** Muốn dùng nó phải viết một storage contract khác hoặc custom `ChatMemory`. Không tự ý sửa bảng framework để thêm version rồi tin rằng `MessageWindowChatMemory` sẽ tự dùng CAS.

### 10.2. Bước ghi nguyên tử

Giả sử caller đã đọc snapshot version 18 và tạo snapshot version 19 bằng đúng chính sách cửa sổ:

```sql
UPDATE conversation_snapshot
SET messages_json = :serialized_new_snapshot::jsonb,
    version = version + 1,
    updated_at = NOW()
WHERE conversation_id = :conversation_id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
```

Với PostgreSQL, số row cập nhật:
- `1`: commit update thành công từ version dự kiến;
- `0`: không tồn tại conversation theo filter hoặc version đã thay đổi — phải phân biệt hai nguyên nhân khi xử lý.

Cần tạo row ban đầu theo một transaction/`INSERT ... ON CONFLICT` thích hợp; với các database khác phải điều chỉnh cú pháp, isolation và JSON type. Không dùng một câu SQL này mà bỏ qua authorization. `tenant_id` ở mệnh đề WHERE là một lớp defense-in-depth, không phải lời bảo đảm nếu user có quyền điều khiển giá trị nó.

### 10.3. Quy trình CAS + retry có giới hạn

```java
// PSEUDOCODE Java: VersionedConversationStore là API ứng dụng tự định nghĩa.
for (int attempt = 0; attempt < 3; attempt++) {
    VersionedSnapshot old = store.load(conversationId, tenantId);

    List<Message> next = mergeAndApplyWindow(
            old.messages(), incomingMessages);

    if (store.compareAndSet(
            conversationId, tenantId,
            old.version(), next)) {
        return;
    }
}
throw new ConcurrentModificationException(
        "Conversation changed during update");
```

`mergeAndApplyWindow` phải giữ các quy tắc `SystemMessage`, thứ tự message và ranh giới lượt. Khi CAS thất bại, **tính lại `next` từ snapshot mới**, không retry nguyên JSON stale. Nếu cạnh tranh cao, có thể trả `409 Conflict` hoặc đưa request vào queue thay vì retry vô hạn.

### 10.4. Giới hạn của CAS khi dùng ChatMemoryRepository chuẩn

`ChatMemoryRepository.saveAll(id, messages)` **không có `expectedVersion`**. Một decorator chỉ nhìn thấy `id + newMessages`, không biết chắc snapshot mà `MessageWindowChatMemory.add` vừa dùng có version bao nhiêu. Vì vậy:
- **Không thể chỉ bọc `saveAll` và giả định đã có CAS đúng**.
- Cần thay đổi **ranh giới thao tác** để load-version/process/CAS nằm trong một API nguyên tử của ứng dụng, hoặc serialize toàn bộ `ChatMemory.add` theo conversation.
- Nếu tự implement `ChatMemory`, phải kiểm thử đầy đủ window, system messages, tool/media types được backend hỗ trợ, clear và concurrency.

Với hệ đang dùng Spring AI **2.1+**, chuyển sang **SessionRepository** thường giảm lượng custom code phải viết cho event log/version, nhưng vẫn cần serial execution nếu câu trả lời của lượt B phải dựa trên lượt A.

### 10.5. CAS bảo đảm điều gì và không bảo đảm điều gì?

CAS có thể bảo toàn hai user messages nếu cả A/B cùng cập nhật snapshot. Nhưng A và B vẫn có thể đã gọi model dựa trên history cũ và trả hai kết quả **không nhất quán về mặt hội thoại**. Đừng đồng nhất **atomic write** với **serializable conversation turn**.

## 11. Spring AI 2.1+: Session Memory có event log và optimistic concurrency

Spring AI 2.1 đưa vào `SessionService` và `SessionRepository`. Thay vì lưu một danh sách message bị `saveAll` thay thế, Session Memory lưu một **append-only event log**, từ đó tạo **active view** để dựng prompt. Điều này giúp tách:
- **event log:** những message và sự kiện đã xảy ra theo thứ tự append;
- **active view:** phần log được chọn làm context hiện tại;
- **compaction:** một event ranh giới mới và summary, không xóa những event gốc.

Theo tài liệu [Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html), repository cung cấp các thao tác có ý nghĩa rõ với đồng thời:

| Phương thức | Ý nghĩa | Liên quan đến consistency |
| --- | --- | --- |
| `findOrCreate(CreateSessionRequest)` | Tìm hoặc tạo session; an toàn khi hai process cùng tạo lần đầu. | Tránh tạo hai bản metadata khác nhau cho cùng session. |
| `appendEvent(SessionEvent)` | Append một event vào log. | Idempotent nếu retry **cùng event ID** đã commit. |
| `appendEvents(sessionId, events, expectedVersion)` | Append cả batch nguyên tử chỉ khi version hiện tại bằng `expectedVersion`. | Trả `false` nếu version đã đổi; không ghi một phần batch. |
| `getEventVersion(sessionId)` | Lấy version log. | Là cơ sở read/check/write và compaction CAS. |
| `getEvents(sessionId)` | Đọc full log. | Event đã covered bởi compaction vẫn tồn tại. |
| `getActiveMessages(sessionId)` | Lấy message trong active view. | Prompt có thể không chứa toàn bộ lịch sử. |
| `compact(id, trigger, strategy)` | Tạo boundary/summary sau khi kiểm tra trigger. | Dùng versioned append để tránh ghi compaction chồng chéo. |
| `delete(id)` | Xóa session và event. | Cần invalidation cache và bảo vệ in-flight requests. |

### 11.1. Một event ID khác request ID

Mỗi `SessionEvent` có `id`; repository ngăn insert trùng cùng event ID (cùng session) ở thao tác append đơn lẻ. Nhưng **retry lời gọi ChatClient** có thể tạo **event ID mới** cho cùng một câu hỏi và vẫn append trùng nội dung nếu không có idempotency ở tầng ứng dụng.

Do đó:
- `requestId`: xác định **một yêu cầu nghiệp vụ** có thể retry.
- `eventId`: xác định **một event cụ thể** trong log.
- `sessionId`: xác định **một cuộc hội thoại dài**.
- `turnId/turnSeq`: xác định **một lượt và vị trí** của lượt trong conversation.

Không dùng một ID thay thế cho tất cả; chúng có vòng đời khác nhau. Việc reusing event ID thuộc **session khác** có thể bị repository từ chối, không được xem là một replay hợp lệ.

### 11.2. Atomic append và version

```mermaid
sequenceDiagram
    autonumber
    participant A as Worker A
    participant B as Worker B
    participant S as SessionRepository
    A->>S: getEventVersion(S1)
    S-->>A: v=17
    B->>S: getEventVersion(S1)
    S-->>B: v=17
    A->>S: appendEvents(S1, [EA], expected=17)
    S-->>A: true, version=18
    B->>S: appendEvents(S1, [EB], expected=17)
    S-->>B: false
    B->>S: Đọc lại version và trạng thái
    S-->>B: v=18
    B->>S: appendEvents(S1, [EB], expected=18)
    S-->>B: true, version=19
```

**Điểm chính xác về version:** `getEventVersion` tăng với mỗi append event mới; một **batch thành công** của `appendEvents` làm version tiến lên **một lần cho cả batch**, không phải một đơn vị cho từng event trong batch.

Với một state transition hoặc event batch phụ thuộc vào trạng thái đã đọc, pattern chuẩn:

```java
// PSEUDOCODE Java: helpers là hàm ứng dụng, không phải API Spring AI.
for (int attempt = 0; attempt < 3; attempt++) {
    long observedVersion = sessionService.getEventVersion(sessionId);

    // Đọc lại tình trạng hiện tại mà quyết định phụ thuộc vào.
    var current = readRelevantSessionState(sessionService, sessionId);
    if (!canApply(current, requestedTransition)) {
        throw new IllegalStateException("State transition rejected");
    }

    var events = buildNewEvents(sessionId, requestedTransition);
    boolean committed = sessionService.appendEvents(
            sessionId, events, observedVersion);

    if (committed) {
        return;
    }
}
throw new IllegalStateException(
        "Session changed too often; retry request later");
```

`readRelevantSessionState`, `canApply`, `buildNewEvents` và `requestedTransition` là **khái niệm nghiệp vụ do ứng dụng phải hiện thực**. Không copy đoạn pseudocode rồi coi là một ví dụ Java tự biên dịch. Khi CAS thất bại, phải đọc lại state và quyết định lại, không đẩy batch dựa trên view cũ.

### 11.3. Quy tắc transaction và isolation quan trọng

Tài liệu Spring AI [Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html) lưu ý đặc biệt với JDBC Session Repository:

- Nên chạy vòng **version read → state read → appendEvents** ngoài một transaction dài bao quanh tất cả.
- Với `REPEATABLE READ` hoặc isolation cao hơn, một transaction có thể tiếp tục thấy cùng snapshot cũ sau khi writer khác commit. Vòng retry khi đó cứ đọc cùng version cũ và thất bại; trên một số database writer thua còn nhận exception thay vì `false`.
- Vì `JdbcSessionRepository` có thể tham gia transaction manager dùng chung `DataSource` của ứng dụng, cần kiểm tra thực tế propagation/isolation khi gọi helper.
- Bất kỳ append hợp lệ nào — một message hoặc compaction — đều làm version thay đổi. CAS thất bại không nhất thiết nghĩa “đang có writer xử lý cùng loại business event”; phải đọc lại.

**Không** đặt một `@Transactional(isolation = REPEATABLE_READ)` bao trọn lời gọi model và CAS retry với hy vọng nó làm mọi thứ tuần tự. Tách transaction DB ngắn khỏi model/tool I/O.

### 11.4. Event order khác wall-clock timestamp

`SessionRepository` trả các event theo **thứ tự append**, không tự sắp theo timestamp từ các máy. JDBC Session Repository dùng một cột sequence đơn điệu do database cấp để giữ thứ tự. Đây là tiến bộ so với việc tự đoán trật tự từ `Instant.now()` của App A/B.

Dù vậy:
- thứ tự append **không mặc nhiên là thứ tự HTTP arrival**;
- một lượt gồm nhiều event có thể bị **xen kẽ** với lượt khác nếu không serialize;
- timestamp của summary/compaction có thể không phản ánh vị trí logic mà view phải chiếu — vì vậy cần hiểu `COMPACTION` boundary.

### 11.5. Session Memory vẫn đòi hỏi một call/session tại một thời điểm

Tài liệu chính thức [Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html) yêu cầu **“one call per session at a time”**. Lý do không chỉ là message order: một lượt gọi tool đang chờ xác nhận có thể bị lượt thứ hai nhìn như một tool call bỏ dở; SessionTurnAdvisor có thể xử lý phần chưa trả lời trước khi kết quả thật quay lại, khiến log phức tạp và model nhìn thấy trạng thái không mong đợi.

**Versioned append bảo vệ từng thao tác ghi**, nhưng nó **không tự biết một model round còn đang chạy**. Vì vậy khi triển khai nhiều App instances, nên có **per-session admission/queue** giống mục 9, hoặc một cơ chế tương đương bảo đảm không có hai `ChatClient.call/stream` đồng thời trên cùng ID.

### 11.6. Cấu hình SessionAdvisors với một repository JDBC dùng chung

Với Spring AI **2.1**, starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

`SessionRepository` JDBC hỗ trợ PostgreSQL, MySQL, MariaDB, SQL Server và H2 theo tài liệu 2.1; mọi instance phải dùng **cùng database/schema**, cùng phiên bản schema và cấu hình transaction nhất quán. Ví dụ bean:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SharedSessionChatConfiguration {

    @Bean
    ChatClient sessionChatClient(
            ChatModel chatModel,
            SessionService sessionService) {
        return ChatClient.builder(chatModel)
                .defaultSystem(
                        "Bạn là trợ giảng Java. Trả lời bằng tiếng Việt.")
                .defaultAdvisors(
                        SessionAdvisors.builder(sessionService).build())
                .build();
    }
}
```

Lời gọi từng request:

```java
String sessionId = authorizedConversation.getSessionId();

String answer = sessionChatClient.prompt()
        .user("Tiếp tục cấu hình PostgreSQL cho dự án Java 21.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`authorizedConversation` chỉ là đối tượng nghiệp vụ **đã qua authorization**. `SessionAdvisors.session(sessionId)` phải xuất hiện trên **mỗi request**. Không có ID mặc định dùng chung. Cấu hình bean và repository trên **không thay thế** bộ điều phối một request/session đang chạy, nhất là khi có streaming hoặc tool confirmation.

### 11.7. Vì sao Session JDBC dễ triển khai đa node hơn legacy snapshot?

| Yếu tố | ChatMemoryRepository cũ | SessionRepository 2.1 |
| --- | --- | --- |
| Cách ghi cơ bản | `saveAll` **replace** snapshot | `appendEvent` **append** event |
| Kiểm tra expected version | Không có trong SPI | `appendEvents(..., expectedVersion)` |
| Ghi tool events | Một số repository cũ bỏ tool messages | Session JDBC lưu các loại event/message được codec hỗ trợ |
| Compaction | `MessageWindowChatMemory` có thể evict message khỏi snapshot | Append boundary, raw events còn trong log |
| Ordering | Phụ thuộc repository/schema của memory | Event insertion order, JDBC `seq` |
| Chống trùng | Cần thiết kế ở tầng app | Event ID chống trùng append đơn lẻ; requestId vẫn cần |
| Chạy hai model calls cùng ID | Không tự an toàn | **Cũng không tự an toàn**; vẫn serialize theo session |

**Kết luận:** Session Memory cải thiện nền tảng lưu event và CAS, nhưng không giải quyết hoàn toàn concurrency của **toàn bộ lượt suy luận**.

## 12. Retry và idempotency: đừng ghi trùng vì timeout

Một request có thể lỗi ở nhiều điểm:

```mermaid
flowchart LR
    RECEIVED["Nhận requestId"] --> USERWRITE["Ghi UserMessage"]
    USERWRITE --> MODEL["Gọi ChatModel/tool"]
    MODEL --> REPLYWRITE["Ghi AssistantMessage"]
    REPLYWRITE --> RESP["Trả response"]
    USERWRITE -. "Có thể lỗi" .-> FAIL["Cần reconcile"]
    MODEL -. "Timeout/exception" .-> FAIL
    REPLYWRITE -. "DB lỗi/commit không rõ" .-> FAIL
    RESP -. "Mất kết nối tới client" .-> RETRY["Client retry cùng requestId"]
    RETRY --> CHECK["Kiểm tra trạng thái request trước khi chạy lại"]
```

### 12.1. “Model đã chạy” không đồng nghĩa “người dùng đã nhận”

Một tình huống hay gặp:
1. App A ghi `USER` vào repository.
2. Model sinh `ASSISTANT` và App A ghi thành công.
3. Trước khi HTTP response đến client, mạng ngắt.
4. Client retry tới App B.

Nếu App B gọi lại model mà không tra `requestId`, nó có thể ghi **lượt giống hệt lần thứ nhất** hoặc tạo câu trả lời khác. Nếu App A ghi assistant bị lỗi sau khi provider sinh nội dung, retry còn gây thêm chi phí model mà không khôi phục được đúng nội dung trước.

### 12.2. Dùng requestId ở tầng API

Một bảng nghiệp vụ có thể có:

```sql
CREATE TABLE conversation_request (
    conversation_id VARCHAR(64) NOT NULL,
    request_id      VARCHAR(64) NOT NULL,
    status          VARCHAR(16) NOT NULL,
    input_hash      VARCHAR(128) NOT NULL,
    response_text   TEXT NULL,
    last_error      TEXT NULL,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (conversation_id, request_id)
);
```

Đây là **schema gợi ý của ứng dụng**, không phải schema Spring AI. Cần tách/thêm `tenant_id` và indexes để bảo đảm ranh giới tenant trong sản phẩm thật. Không đưa secret hay raw PII vào `last_error`; message history nên quản lý retention riêng.

Hành vi nên có:
- `NEW requestId`: claim một công việc mới; lưu input hash và status.
- `SAME requestId + same input` đã `COMPLETED`: trả response đã lưu, **không gọi model lần hai**.
- `SAME requestId` đang `PROCESSING`: trả trạng thái đang xử lý hoặc đợi kết quả, không sinh thêm worker thứ hai.
- `SAME requestId + different input`: từ chối `409 Conflict` (tránh dùng ID cũ cho câu hỏi mới).
- `FAILED`: áp dụng chính sách retry/compensating có giới hạn và đối chiếu trạng thái memory trước khi thực hiện lại.

Không dùng **hash nội dung câu hỏi** làm ID duy nhất: hai lần hỏi cùng một câu hoàn toàn có thể là **hai lượt hợp lệ khác nhau**. Cần requestId được client giữ ổn định khi retry *cùng* yêu cầu.

### 12.3. Idempotency của tool khác idempotency của chat

Nếu một tool đã chuyển dữ liệu, gửi email hoặc tạo ticket, nhưng response tới model bị mất, retry cả lượt có thể thực hiện hành động **lần hai**. API tool phải tự có idempotency key, outbox/transaction phù hợp hoặc cơ chế xác nhận trạng thái độc lập. Version của SessionRepository không thể rollback một side effect đã xảy ra trên hệ thống khác.

Khi user cần xác nhận tool call rồi request tạm dừng, cần có mô hình **paused/awaiting confirmation** rõ ràng và quản lý quyền trong hàng đợi. Session Memory ghi event hỗ trợ phục hồi log, nhưng tài liệu chính thức vẫn yêu cầu serialize lời gọi trong cùng session.

### 12.4. Streaming và cancellation

Với `.stream()`, tạo `Flux` chưa thực sự chạy model; subscriber phải bắt đầu tiêu thụ. Một client có thể hủy giữa chừng sau khi server đã ghi user message. Nếu ứng dụng chỉ giữ khóa/lease khi tạo `Flux` rồi thả trước khi subscribe hoặc complete, các lượt sau có thể bắt đầu quá sớm.

**Điều phối đúng** phải giữ quyền sở hữu logical turn **đến terminal signal** (`complete`, `error`, `cancel` theo chính sách), rồi quyết định làm gì với response chưa hoàn chỉnh và trạng thái công việc. Một phản hồi được gửi cho client theo chunk cũng không có nghĩa assistant event đã được repository ghi bền vững.

## 13. Cache coherence, Redis và đọc qua replica

Trong hệ nhiều node, một cache local có thể làm giảm RTT database, nhưng lại tạo thêm trạng thái có thể lỗi:

```mermaid
flowchart TD
    A["App A / L1 cache A"] --> R[("Redis L2 cache")]
    B["App B / L1 cache B"] --> R
    A --> P[("DB primary")]
    B --> RR[("DB read replica")]
    P -. "Async replication / lag" .-> RR
    R -. "Invalidate event khi write" .-> A
    R -. "Invalidate event khi write" .-> B
```

Sơ đồ thể hiện các đường truy cập **có thể** được cấu hình, không phải hành vi tự có của mọi Spring AI repository.

### 13.1. Timeline stale read

```text
T0: DB(C1)   = H0        version=10
    L1-B(C1) = H0        version=10

T1: App A commit H1      version=11
T2: App A publish invalidation
T3: App B chưa nhận event / PubSub bị gián đoạn
T4: App B đọc L1-B -> H0, gửi prompt thiếu dữ liệu mới
```

Bật TTL ngắn có thể giới hạn thời gian tồn tại của cache stale, nhưng **không bảo đảm đọc được H1 ở T4**. Redis Pub/Sub cũng không phải event log bền vững có thể replay mọi invalidation bị mất.

### 13.2. Những biện pháp giảm stale

- Cache key gồm `tenantId / conversationId / schemaVersion` hoặc dùng ID được server bảo đảm duy nhất trong namespace; tránh lẫn prod/staging.
- Khi có snapshot version, cache theo version và **không cho event version cũ ghi đè entry mới**.
- Write-through/invalidate sau DB commit, có cách resync khi thông báo thất lạc.
- Nếu dùng read replica, những request cần read-your-writes nên đọc primary, hoặc có cơ chế đảm bảo đã theo kịp commit token/version. Không suy ra replica đã bắt kịp chỉ vì chung cluster.
- Trường hợp phải xóa hoặc thu hồi quyền, không chờ cache TTL; dùng tombstone/generation và kiểm tra authorization trước cache.
- Với hàng đợi theo conversation, worker nên đọc **nguồn chuẩn** trước khi model suy luận, không dùng snapshot cũ tùy tiện.

### 13.3. Vì sao “cache có version” chưa đủ?

Nếu backend Chat Memory cũ **không có expected version** thì một cache tự gắn số phiên bản chỉ là metadata của **bản sao**, không làm write path có CAS. Bạn có thể phát hiện stale cache, nhưng không thể chắc chắn hai writer cùng snapshot đã được merge chính xác chỉ bằng cách tăng counter ở Redis.

Để ngăn lost update, version phải là **điều kiện kiểm tra tại nơi commit nguồn** hoặc toàn bộ turn phải được serialize.

### 13.4. TTL và quyền xóa

Một cuộc hội thoại đã bị xóa khỏi primary có thể vẫn còn trong L1, Redis, vector index, logs và bản sao backup. Một request in-flight còn có thể ghi lại message sau khi xóa. Cần thiết kế xóa như một workflow có xác minh, không chỉ gọi `clear(id)` ở một node rồi xem như hoàn tất.

## 14. Đồng bộ với Vector Store và các kho dữ liệu khác

Khi ứng dụng dùng thêm `VectorStoreChatMemoryAdvisor` để nhớ dữ kiện hội thoại theo ngữ nghĩa hoặc `QuestionAnswerAdvisor` để truy hồi tài liệu RAG, dữ liệu sẽ nằm ở **hai hoặc nhiều storage systems**.

Ví dụ:
- Repository JDBC lưu typed messages của C1.
- Vector Store lưu embedding của những câu hỏi/câu trả lời được phép dùng làm semantic memory, metadata có `conversationId`.
- Kho history nghiệp vụ lưu `requestId`, status và toàn bộ lượt.
- Cache L1/L2 lưu snapshot để tăng tốc.

Một commit ở JDBC **không tự commit** ở Vector Store; dữ liệu vector có thể cần thời gian indexing trước khi query thấy. Tương tự, nếu chỉ xóa history JDBC mà không xóa document/embedding, semantic retrieval có thể vẫn tìm lại dữ liệu đã bị xóa.

### 14.1. Phân biệt nhất quán mạnh và nhất quán dữ liệu dẫn xuất

| Nguồn | Mức nhất quán nên ưu tiên | Ví dụ |
| --- | --- | --- |
| Quyền sở hữu conversation | **Mạnh** trước mọi read/write. | User B không được dùng ID của A. |
| Lượt đang được xử lý | Một writer/session hoặc quy tắc turn rõ. | B phải chờ A nếu B phụ thuộc A. |
| Snapshot memory gần đây | No lost update, read-your-writes theo yêu cầu. | Không quên câu hỏi vừa thành công. |
| Event history nghiệp vụ | Idempotent, audit theo requestId. | Retry không tạo hai giao dịch. |
| Embedding/vector index | Có thể eventual consistency với xác nhận phù hợp. | Dữ kiện cũ xuất hiện sau khi index. |
| Read cache | Có thể eventual theo TTL/version khi cho phép. | Tránh DB round trip. |

**Không** để một source dẫn xuất như embedding index quyết định quyền truy cập. Mọi lần retrieval phải kiểm tra tenant/user và metadata filter, đồng thời tuân thủ yêu cầu xóa.

### 14.2. Outbox giúp đồng bộ index theo thứ tự

Khi muốn cập nhật vector index sau khi commit history, một pattern là **transactional outbox** trong cùng database nghiệp vụ:

```mermaid
sequenceDiagram
    autonumber
    participant API as Chat service
    participant DB as History + outbox DB
    participant W as Outbox worker
    participant V as Vector Store
    API->>DB: Commit turn event + outbox record cùng transaction
    DB-->>API: Committed
    W->>DB: Lấy outbox chưa xử lý
    DB-->>W: UpsertVectorEvent(requestId, version)
    W->>V: Upsert/delete document idempotent
    V-->>W: OK
    W->>DB: Mark outbox processed
```

Hãy dùng `documentId` ổn định, có quan hệ với request/event; worker phải xử lý retry và event đến lệch thứ tự. Nếu một dữ kiện bị xóa ở version 20 mà event upsert version 19 đến muộn, cần **version/fencing/tombstone** để không phục sinh document. Outbox bảo đảm có một bản ghi cần đồng bộ sau commit, nhưng không tự làm cho Vector Store và DB có transaction phân tán chung.

### 14.3. Không trộn nội dung từ conversation khác

Đảm bảo:
- metadata filter `conversationId` và tenant được áp dụng trong Vector Store query;
- ACL/authorization ở service trước khi gọi ChatClient;
- không dùng ID mặc định `"default"` chung;
- dữ liệu một tenant không bị cache/embedding/retriever phục vụ sang tenant khác.

Đặc biệt, một tài liệu truy hồi hoặc message cũ có thể chứa **prompt injection**. Nó vẫn là dữ liệu không đáng tin, không phải system instruction mới, và không được tự cấp quyền gọi tool.

## 15. Quyền riêng tư và xóa dữ liệu khi đang có request

Một yêu cầu xóa conversation có thể xảy ra **đúng lúc** App A đang tạo câu trả lời. Nếu App B xóa repository trong khi A vẫn gọi model, A có thể ghi user/assistant lại sau khi thao tác xóa hoàn tất.

```text
T0: App A bắt đầu lượt C1 và nạp history.
T1: User yêu cầu xóa C1 qua App B.
T2: App B xóa dữ liệu trong DB, Redis và Vector Store.
T3: App A nhận phản hồi từ LLM.
T4: App A ghi lại assistant message vào C1.
=> Conversation đã xóa bị "phục sinh".
```

### 15.1. Một protocol xóa an toàn hơn

1. Xác thực người yêu cầu, xác minh chủ sở hữu/tenant và phạm vi xóa.
2. Tạo **tombstone/deletion state** ở nguồn chuẩn: `DELETING`, `DELETED` hoặc generation tăng.
3. Từ chối các request mới trên ID đã đánh dấu xóa.
4. Hủy/đợi tác vụ đang chạy hoặc vô hiệu quyền commit của chúng bằng **fencing/generation**.
5. Xóa event/message repository chuẩn và các bản sao cache.
6. Đưa yêu cầu xóa embedding, RAG-derived memory và các bản sao liên quan vào workflow có retry, xác nhận hoàn tất.
7. Kiểm tra lại sau race/restart rằng read-through cache hoặc worker cũ không được hồi sinh dữ liệu.
8. Áp dụng retention/backup/log theo chính sách quyền riêng tư và nghĩa vụ pháp lý thực tế.

**Lưu ý Session Memory 2.1:** tài liệu Session Concepts nêu `SessionService.delete(id)` xóa session và events nhưng **không tạo tombstone** mặc định. Nếu sản phẩm cần chặn tạo lại cùng ID sau xóa, tầng ứng dụng phải quản lý **generation/tombstone hoặc cấm tái sử dụng ID**. Không suy ra `delete(id)` tự khóa mọi in-flight `ChatClient` call trên node khác.

### 15.2. Authorization không thay bằng conversationId

`conversationId` là khóa nhóm các message. Nó **không phải access token** và không chứng minh người gọi sở hữu dữ liệu. API phải lấy user/tenant từ danh tính đã xác thực, kiểm tra quyền sử dụng C1, và chỉ sau đó mới đặt:

```java
chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .call().content();
```

Mã minh họa sử dụng Chat Memory API cũ; với Session Memory thay bằng `SessionAdvisors.session(authorizedSessionId)`. Nếu dùng `findByMetadata(SessionAttributes.PRINCIPAL_NAME, userId)` để liệt kê session, đây là **index tìm kiếm**, không tự là một authorization middleware. Luôn kiểm tra quyền trên đối tượng session được truy cập.

### 15.3. Log và metadata cũng cần bảo vệ

Không log toàn bộ prompt/response, tool result, PII, API key hoặc SQL parameters nhạy cảm. Cũng không đưa raw `conversationId`/`userId` làm label metrics: số lượng ID lớn gây high-cardinality và có thể lộ thông tin. Khi điều tra cụ thể, dùng correlation ID đã ẩn danh và quyền truy cập log có kiểm soát.

## 16. Triển khai và nâng cấp trong hệ nhiều node

Đồng bộ không chỉ xảy ra tại runtime. Một **rolling deployment** có thể chạy song song hai phiên bản application trên cùng repository.

### 16.1. Các rủi ro deployment

| Tình huống | Rủi ro |
| --- | --- |
| App A dùng Spring AI version khác App B | Serialization/message metadata thay đổi; instance cũ có thể không đọc dữ liệu mới. |
| Schema JDBC chưa được migration ở tất cả môi trường | Một node ghi cột/index mới trong khi node khác vẫn dùng schema cũ. |
| Một node dùng memory window 20, node khác dùng 10 | Cùng conversation có thể bị cắt khác nhau tùy node nào ghi. |
| Một node dùng Chat Memory, node khác dùng Session Memory | Hai nguồn lưu riêng, không tự đồng bộ. |
| L2 cache lưu payload theo định dạng cũ | Deserialization sai, role/metadata bị thiếu. |
| Một node đọc read replica, node khác primary | Session mới commit không nhìn thấy ngay trên một route khác. |
| Chạy multi-region active-active | Giao trễ cao, thứ tự toàn cục và quyền writer phức tạp hơn. |
| Background compaction và ChatClient dùng phiên bản khác | Có thể xung đột event schema/view logic. |

### 16.2. Checklist rolling deploy

1. Đóng băng **contract lưu trữ** và version của Spring AI artifacts.
2. Dùng **Flyway/Liquibase** hoặc migration tool quản lý schema, đánh giá khả năng đọc/ghi tương thích ở giai đoạn hai phiên bản cùng tồn tại.
3. Kiểm tra `DataSource` thực sự dùng chung primary/schema và transaction manager phù hợp.
4. Đảm bảo các node có **cùng memory window policy**, strategy, serialization và tool behavior trong quá trình migration hoặc có version/gating riêng.
5. Khi đổi Chat Memory → Session Memory, lập kế hoạch chuyển dữ liệu cụ thể; không tưởng tượng `ChatMemoryRepository` tự chuyển thành `SessionRepository`.
6. Nếu dùng cache, gắn schema version vào key/value, invalidate dần và kiểm tra cache cold start.
7. Chạy kiểm thử concurrency trên **ít nhất hai app instances** trước khi tăng replica count.
8. Khi rollout có lỗi, bảo đảm rollback không khiến app cũ ghi đè dữ liệu mới.
9. Theo dõi xung đột version, memory mismatch, session errors và data isolation.
10. Với hệ yêu cầu đúng thứ tự lượt, chỉ mở traffic khi per-conversation queue/claim hoạt động cho **mọi writer**.

### 16.3. Ranh giới transaction khi đi qua nhiều hệ thống

Một request có thể thực hiện: DB → embedding provider → model → tool → database → vector index. Không có một transaction JDBC tự động bao trùm tất cả.

Cách thiết kế thực dụng thường là:
- transaction ngắn để **claim/request status**;
- I/O model/tool ngoài DB transaction dài;
- transaction ngắn để **commit event/response** có version/fencing;
- outbox/worker cho cập nhật hệ dẫn xuất;
- error state/reconciliation cho các bước chưa hoàn tất.

Không nên để một transaction cấp serializable giữ connection/row lock suốt một streaming LLM call. Khi database sự cố, ưu tiên trả kết quả rõ ràng (“đang xử lý”, “thất bại”, “cần thử lại”) thay vì báo đã lưu khi chỉ có dữ liệu trong một process.

## 17. Observability: phát hiện sai thứ tự, sai version và mất message

### 17.1. Những chỉ số nên có

| Metric | Tác dụng | Cảnh báo khi |
| --- | --- | --- |
| `conversation.turns_inflight` | Số turn đang chạy cho cùng ID. | Có `> 1` với chế độ serial/session. |
| `conversation.queue_wait_ms` | Thời gian đợi quyền xử lý. | P95/P99 tăng, backlog lớn. |
| `conversation.claim_conflict` | Số lần claim writer bị từ chối. | Bất thường sau scale-out. |
| `conversation.cas_conflict` | Lần `expectedVersion` không khớp. | Tăng đột ngột, retry liên tục. |
| `conversation.lost_update_detected` | Phát hiện message/turn thiếu hoặc version không tương ứng. | Bất kỳ giá trị `> 0` với luồng quan trọng. |
| `memory.read_stale` | Cache/replica trả phiên bản thấp hơn nguồn chuẩn. | Vi phạm read-your-writes SLO. |
| `memory.get_latency_ms` | Chi phí tải history. | Node mới hoặc DB quá tải. |
| `memory.save_latency_ms` | Chi phí ghi repository. | Connection/lock contention. |
| `request.retry_duplicate` | RequestId đã xử lý được gửi lại. | Có thể là client timeout. |
| `request.processing_age_ms` | Request bị kẹt ở PROCESSING. | Lease zombie hoặc model timeout. |
| `session.event_version` | Điểm theo dõi tiến triển log. | Bất thường khi append/compaction. |
| `session.compaction_conflict` | CAS của compact không thành công. | Nhiều writer hoặc chính sách trigger quá dày. |
| `conversation.delete_revival` | Dữ liệu xuất hiện sau xác nhận xóa. | Cần xử lý bảo mật khẩn. |
| `prompt.input_tokens` | Chi phí context của model. | Window/RAG/summary tăng quá budget. |

**Không gắn raw ID hội thoại hoặc user vào label metrics**; sử dụng loại request, node, tier, trạng thái và histogram. Với một conversation cụ thể, dùng trace phân quyền hoặc lookup qua correlation ID ẩn danh.

### 17.2. Dấu hiệu cần truy vết

Một trace hữu ích có thể chứa các mốc an toàn:

```text
requestId=...              // opaque correlation id
turnSeq=47
instance=app-b
conversationHash=...
repoReadVersion=121
claimFencingToken=58
modelRound=1
writeExpectedVersion=121
writeCommittedVersion=122
assistantPersisted=true
requestStatus=COMPLETED
```

Các field trên là **telemetry do ứng dụng tự thiết kế**, không phải tất cả đều có sẵn từ Chat Memory API. Với legacy `ChatMemoryRepository` không có version, không được log ra một `repoReadVersion` giả làm phiên bản chuẩn. Nếu dùng Session Memory, `getEventVersion` là số thật từ repository.

### 17.3. Phân biệt lỗi correctness với lỗi retrieval

Nếu model “quên Java 21”, đừng chỉ tăng `maxMessages`:
- Câu U nói “Java 21” đã được lưu chưa?
- Có bị ghi đè do hai `saveAll`?
- App đang đọc cache hoặc read replica cũ?
- ID conversation/session có đúng không, user có quyền không?
- Memory window/compaction có loại dữ kiện khỏi active view?
- RAG/Vector Store có trả thông tin Java 17 lỗi thời?
- Model nhận đúng prompt nhưng trả lời sai?

**Mỗi nguyên nhân yêu cầu cách sửa khác nhau.** Metrics chỉ báo hiện tượng; cần test có trạng thái nguồn để kết luận.

## 18. Ma trận kiểm thử đa instance

Một test trên **một bean** hoặc **một thread** không chứng minh tính đúng đắn khi chạy nhiều replicas. Cần kết hợp unit test ép lịch thực thi, integration test với repository thật và end-to-end test qua hai app instance.

### 18.1. Kiểm thử theo lớp

| Mã | Kịch bản | Kết quả cần có |
| --- | --- | --- |
| T01 | App A ghi xong một lượt, App B đọc cùng ID từ primary. | B thấy các message đã commit, đúng thứ tự. |
| T02 | A/B cùng đọc H0 rồi gọi `saveAll` từ H0. | Test phát hiện lost update ở legacy implementation; không khẳng định hệ đã an toàn. |
| T03 | Hai writer trên version 17 gọi CAS. | Chỉ một ghi thành công, writer còn lại phải rebase hoặc báo conflict. |
| T04 | Queue nhận request seq 10, 11 trên cùng conversation. | Lượt 11 không gọi model trước khi lượt 10 commit/được xử lý theo policy. |
| T05 | Hai conversation C1/C2 đồng thời. | Không phải chờ nhau nếu độc lập. |
| T06 | Lease A hết hạn, B nhận fencing token mới. | A không được commit với token cũ. |
| T07 | Client retry cùng requestId sau HTTP timeout. | Không sinh lượt hoặc tool side effect thứ hai. |
| T08 | Client gửi same requestId nhưng text khác. | `409` hoặc lỗi idempotency hợp lệ. |
| T09 | B đọc qua DB read replica đang trễ. | Không vi phạm policy read-your-writes đã công bố. |
| T10 | Invalidation Pub/Sub bị mất. | Cache có cơ chế TTL/version/resync và không stale vô hạn. |
| T11 | Xóa conversation khi A đang gọi LLM. | A không thể ghi lại dữ liệu sau khi xóa đã chốt. |
| T12 | Hai request Session cùng ID có tool calls. | Hệ admission/queue không cho chạy đồng thời. |
| T13 | Session CAS với version stale. | `appendEvents` trả `false` và batch không bị ghi một phần. |
| T14 | Retry `appendEvent` với cùng event ID. | Không thêm event duplicate trong cùng session. |
| T15 | App A/B dùng hai phiên bản schema. | Test migration/compatibility phát hiện lỗi trước rollout. |
| T16 | RAG index nhận event upsert cũ sau event xóa. | Version/tombstone ngăn phục sinh embedding. |
| T17 | User B thử ID của user A. | Authorization chặn **trước** khi tải memory. |
| T18 | Stream bị hủy trước khi assistant hoàn tất. | State request phản ánh lỗi/dở dang; không âm thầm coi thành công. |

### 18.2. Chủ động tạo race, không chờ “may mắn”

Các công cụ phù hợp:
- `CyclicBarrier` / `CountDownLatch` để ép hai writer đã đọc **cùng snapshot** trước khi save;
- một fake/spy `ChatModel` trả response theo độ trễ có kiểm soát;
- hai ứng dụng Spring Boot thật trong integration environment, **cùng DataSource**;
- Testcontainers PostgreSQL/MySQL/Redis nếu bộ công cụ của dự án cho phép;
- chaos test gián đoạn kết nối/kill app/khởi động lại consumer khi đang `PROCESSING`;
- log/trace có `requestId` và phiên bản dữ liệu trước/sau.

Dùng dataset giả và chỉ kiểm tra metadata cần thiết. **Không dùng dữ liệu cá nhân thật** để cố tình tạo race hoặc in nội dung hội thoại ra log.

### 18.3. Test mẫu cho versioned append

Với Session Memory, một bài test ý tưởng:

```java
// PSEUDOCODE: makeEvent() là helper tạo SessionEvent hợp lệ.
long version = sessionService.getEventVersion(sessionId);

SessionEvent eventA = makeEvent(sessionId, "A");
SessionEvent eventB = makeEvent(sessionId, "B");

// Khi hai worker đã đọc CÙNG version:
// worker A: appendEvents(sessionId, [eventA], version)
// worker B: appendEvents(sessionId, [eventB], version)
//
// Expected: tối đa một kết quả true.
// Writer false phải đọc lại, sau đó thử với version mới.
```

Đừng coi hai lần gọi tuần tự trong một test single-thread là mô phỏng đầy đủ cạnh tranh. Cần barrier để chắc chắn hai writer cùng lấy version cũ trước khi commit. Và đừng tái sử dụng cùng `SessionEvent.id` trên hai session — repository có quy tắc uniqueness toàn cục cho ID sự kiện.

### 18.4. Tiêu chí chấp nhận trước scale-out

Một hệ có thể chấp nhận eventual consistency với cache/RAG, nhưng không nên chấp nhận:
- người dùng thấy lịch sử của tenant khác;
- câu hỏi/response đã báo thành công biến mất không có dấu vết;
- một request có tool side effect được chạy hai lần do retry;
- conversation đã xóa lại bị ghi bởi worker quá hạn;
- Session tool loop bị hỏng do hai request cùng ID chạy đồng thời.

Hãy viết rõ **SLO consistency** tương ứng từng luồng, không chỉ “P95 response dưới 2 giây”.

## 19. Bài tập thực hành

### Bài tập 1 — Phân tích lost update

Ban đầu repository chứa `[U0,A0]`. App A/B cùng đọc snapshot đó rồi lần lượt thêm UA/UB bằng `saveAll`. Vẽ sơ đồ thao tác và xác định message nào bị mất nếu B ghi sau A.

**Tiêu chí đạt:** phân biệt thao tác `saveAll` thành công với tính đúng đắn của toàn chuỗi `get/process/saveAll`.

### Bài tập 2 — Viết test race với barrier

Sử dụng `BarrierChatMemoryRepository` và `SharedRepositoryRaceTest` trong mục 7. Biến đổi test để chạy **100 lần**, tổng hợp số lần có mất message, sau đó bỏ barrier để quan sát kết quả phụ thuộc scheduling.

**Tiêu chí đạt:** test có barrier chứng minh được race có tính tái lập; hiểu vì sao “100 lần không gặp lỗi” khi bỏ barrier không phải bằng chứng không có race.

### Bài tập 3 — Giới hạn `synchronized`

Gắn `LocalConversationTurnService` vào một app, gọi hai request cùng ID để xác minh tuần tự. Sau đó triển khai hai process có chung DB và giải thích tại sao khóa của mỗi process không bảo vệ được process còn lại.

**Tiêu chí đạt:** không coi khóa trong JVM là distributed lock.

### Bài tập 4 — CAS snapshot

Tạo bảng `conversation_snapshot` thử nghiệm với version 1. A và B cùng đọc version 1, A cập nhật thành 2. B cố `UPDATE ... WHERE version=1` rồi kiểm tra affected rows; sau đó load version mới để hợp nhất thay đổi.

**Tiêu chí đạt:** B bị từ chối ghi stale và phải tính lại snapshot; không retry nguyên JSON cũ.

### Bài tập 5 — Queue theo conversation

Mô phỏng công việc C1 seq 10/11 và C2 seq 1. Thiết kế scheduler cho phép C1 seq 10 và C2 seq 1 chạy song song, nhưng C1 seq 11 phải đợi.

**Tiêu chí đạt:** throughput theo **số conversation độc lập**, không phải một mutex global.

### Bài tập 6 — Fencing token và timeout

A giữ lease token 41 rồi bị pause, B lấy token 42 và commit. Cho A resume và thử ghi; giải thích vì sao `SET NX PX` trên Redis không đủ nếu storage không kiểm tra fencing token.

**Tiêu chí đạt:** A bị chặn ở **điểm commit nguồn**, không chỉ vì lock đã hết hạn trên cache.

### Bài tập 7 — Session Memory version check

Với `SessionService` 2.1 và repository JDBC hoặc in-memory, chuẩn bị hai thao tác append dựa trên cùng version. Kiểm tra chỉ một batch thành công, writer còn lại đọc lại version và quyết định lại. Sau đó thử retry `appendEvent` cùng event ID.

**Tiêu chí đạt:** phân biệt idempotent event append, CAS batch và idempotency của request.

### Bài tập 8 — Cùng session nhưng hai model calls

Chạy hai `ChatClient` calls trên cùng session ID với model giả có delay khác nhau, trước tiên **không** serialize, rồi thêm queue theo session. Đối chiếu event log, active view và thứ tự phản hồi.

**Tiêu chí đạt:** nhận ra Session Memory có versioned event log vẫn cần **one call/session at a time**.

### Bài tập 9 — Read replica và cache

A ghi message trên primary, B đọc trên replica trễ hoặc dùng cache cũ. Thiết kế kiểm tra read-your-writes bằng primary read, version check hoặc routing theo commit token.

**Tiêu chí đạt:** định nghĩa rõ khi nào dữ liệu được coi là đã đồng bộ, không đánh đồng cache hit với đúng phiên bản.

### Bài tập 10 — Xóa và writer cũ

A đang gọi model, B xóa conversation và tạo tombstone. Sau đó cho A hoàn tất và cố commit. Thêm kiểm tra generation/fencing để tránh revival; kiểm tra cache và Vector Store.

**Tiêu chí đạt:** xóa đã được chấp nhận không bị một request cũ đảo ngược.

### Bài tập 11 — Idempotent retry và tool

Dùng cùng `requestId` cho hai HTTP retries của một yêu cầu tạo ticket. Phân biệt response đã lưu và side effect đã thực thi; bảo đảm tool không tạo ticket thứ hai.

**Tiêu chí đạt:** requestId hợp lệ được đối chiếu trạng thái và payload hash; tool cũng có idempotency riêng.

### Bài tập 12 — Thiết kế vận hành

Lập bảng so sánh ba kiến trúc: (A) legacy JDBC shared repository, (B) legacy + queue theo conversation, (C) Session JDBC 2.1 + queue. Đánh giá correctness, chi phí vận hành, khả năng scale, tool transcript, rollback và quyền xóa.

**Tiêu chí đạt:** không chọn theo “database nào nhanh hơn” mà dựa trên guarantee, mức phức tạp và yêu cầu hội thoại thực tế.

## 20. Ghi nhớ trọng tâm

1. **Cùng `ChatMemoryRepository` không đồng nghĩa mọi cập nhật sẽ nhất quán.** Nhiều node có thể đọc cùng snapshot rồi gọi `saveAll` thay thế dữ liệu, dẫn đến lost update.
2. **`MessageWindowChatMemory.add` là read–process–save.** Transaction chỉ cho từng `saveAll` không bảo vệ toàn bộ chuỗi; `MessageChatMemoryAdvisor` còn ghi user trước model và assistant sau response.
3. **Thứ tự event đã lưu khác thứ tự người dùng gửi và thứ tự model hoàn tất.** Khi cần hội thoại tuần tự, phải quy định một lượt đang chạy tại một thời điểm theo conversation.
4. **Sticky session, `synchronized`, cache/Redis invalidation và DB transaction ngắn không tự thay thế distributed concurrency control**. Chúng giải quyết những phạm vi nhỏ hơn.
5. **CAS tại nguồn** ngăn ghi đè snapshot stale nhưng không tự biến hai model calls song song thành một lịch hội thoại tuần tự. Legacy `ChatMemoryRepository` không có expectedVersion trong `saveAll`.
6. **Queue/claim có fencing** bảo vệ quyền writer xuyên nhiều instance; phải kiểm tra lease generation ngay tại commit, đồng thời xử lý timeout, crash và backlog.
7. **Session Memory 2.1** có append-only event log, event ID, `getEventVersion` và `appendEvents(expectedVersion)` để bảo vệ cập nhật; **vẫn yêu cầu serialize một call/session** khi gọi `ChatClient`.
8. **Request idempotency ≠ event idempotency.** Retry một lần hỏi, retry một event và retry một tool side effect là ba vấn đề riêng.
9. **Read replica/cache/Vector Store** có thể trễ so với nguồn chuẩn; phải chọn consistency policy, lọc theo tenant và đồng bộ xóa có kiểm soát.
10. **Cần kiểm thử multi-instance có điều khiển race**, theo dõi phiên bản, trùng request, xử lý xóa và bảo vệ dữ liệu người dùng — không chỉ đo latency hoặc cache hit.

### Tài liệu tham khảo chính thức

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, conversation ID, window eviction và ghi chú deprecated từ 2.1.
- [Spring AI 2.1 Javadoc — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): chữ ký `saveAll`/`findByConversationId`/`deleteByConversationId` và hợp đồng lưu snapshot.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `MessageChatMemoryAdvisor` và gắn ID vào mỗi request.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): thứ tự `MessageChatMemoryAdvisor` và `ToolCallingAdvisor`, giới hạn lưu tool messages ở repository cũ.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): kiến trúc append-only log, active view, compaction và API Session.
- [Spring AI — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): `findOrCreate`, idempotent event append, version, optimistic concurrency và event ordering.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): mẫu `appendEvents(expectedVersion)` và lưu ý quan trọng về transaction isolation/competing writers.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, tool pause/resume và yêu cầu một lời gọi đang chạy cho mỗi session.
- [Spring AI — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `JdbcSessionRepository`, `AI_SESSION`, `AI_SESSION_EVENT`, dialect và contract tests.
- [Spring AI — Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filter, semantic retrieval và các vector backend.
- [Spring AI — Upgrading to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): đối chiếu Chat Memory cũ với Session Memory 2.1 và kế hoạch chuyển đổi.









