# Tuần tự hóa yêu cầu hoặc khóa theo từng cuộc hội thoại

## 1. Vấn đề: hai câu trả lời cùng ghi vào một lịch sử

Giả sử trợ lý học Java có một cuộc trò chuyện `conversationId = "study-001"`. Người dùng gửi hai tin gần như đồng thời:

- **Request A:** “Hãy giải thích `@Transactional`.”
- **Request B:** “Tạo ví dụ Java cho `@Transactional`.”

Cả hai request có thể cùng đọc lịch sử cũ từ `ChatMemory`, gọi mô hình và ghi kết quả. Nếu không điều phối, kết quả B có thể ghi đè các message mà A vừa lưu, dù cả hai HTTP request đều trả thành công.

Bài thuộc chương **Nhất quán dữ liệu** của module **SPRING_AI_MEMORY_ADVISORS**: quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository`, Advisor gắn với `ChatClient`; đồng thời cân nhắc bộ nhớ ngữ nghĩa, quyền riêng tư, chi phí và tính nhất quán.

Trọng tâm của bài là **tuần tự hóa yêu cầu hoặc khóa theo từng cuộc hội thoại**, thay vì khóa toàn bộ ứng dụng hay hy vọng repository tự giải quyết mọi cạnh tranh.

Sau bài học, bạn có thể:

1. Nhận diện `lost update`, `out-of-order reply`, `duplicate request` và race giữa chat với thao tác xóa.
2. Giải thích vì sao `ChatMemoryRepository.saveAll(id, messages)` không phải phép nối message nguyên tử.
3. Dùng `ReentrantLock` theo `conversationId` để bảo vệ toàn bộ chu kỳ đọc lịch sử → gọi mô hình → ghi bộ nhớ **trong một JVM**.
4. So sánh khóa cục bộ, hàng đợi theo ID, distributed lock, lease/fencing và optimistic concurrency.
5. Thiết kế luồng streaming sao cho quyền sở hữu phiên xử lý kéo dài tới lúc `complete/error/cancel`.
6. Tránh ghi trùng khi client retry, reconnect hoặc cùng một request bị subscribe nhiều lần.
7. Đặt kiểm tra quyền user/tenant và trạng thái cuộc trò chuyện tại đúng ranh giới.
8. Hiểu giới hạn đồng bộ của Session Memory và Vector Store, cách kiểm thử và quan sát hiệu năng.

> **Phiên bản:** Ví dụ chính dùng `ChatMemory`/`ChatMemoryRepository` và `MessageChatMemoryAdvisor` theo Spring AI 1.x/2.x. Từ Spring AI **2.1.0**, các API Chat Memory truyền thống này được đánh dấu **deprecated** (dự kiến bỏ ở 3.0.0), hướng thay thế là **Session Memory**. Dù sử dụng Session Memory, việc nhiều lượt cùng đọc một ngữ cảnh và hành động dựa trên ngữ cảnh đó vẫn cần chính sách thứ tự/đồng thời.

## 2. Vì sao cùng một conversationId có thể xảy ra lost update?

Giao diện `ChatMemoryRepository` truyền thống có các thao tác:

~~~java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
~~~

Theo hợp đồng API Spring AI, **`saveAll` thay thế toàn bộ danh sách message hiện có của một conversation ID bằng danh sách được truyền vào**. Nó không có tham số `expectedVersion`, không phải lệnh `appendOneMessageAtomically(...)` và không tự bảo đảm một chu kỳ đọc–sửa–ghi chống lost update.

Ví dụ có lịch sử ban đầu là `H0`:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as ChatMemoryRepository
    participant B as Request B
    A->>R: Đọc H0
    R-->>A: H0
    B->>R: Đọc H0
    R-->>B: H0
    A->>A: Sinh QA từ H0
    B->>B: Sinh QB từ H0
    A->>R: saveAll(H0 + QA)
    Note over R: Bộ nhớ có H0 + QA
    B->>R: saveAll(H0 + QB)
    Note over R: Bộ nhớ còn H0 + QB
    Note over A,B: QA bị mất khỏi lịch sử
~~~

Dù mỗi `saveAll` là một thao tác riêng thành công, **kết quả tổng thể** vẫn sai: lịch sử cuối không chứa A. Một backend có transaction hoặc `ConcurrentHashMap` thread-safe cũng không mặc nhiên làm chuỗi thao tác của **hai request** thành một transaction logic.

Có thể gặp thêm những lỗi:

| Hiện tượng | Diễn giải | Hậu quả |
|---|---|---|
| **Lost update** | Hai writer dựa trên cùng snapshot; writer sau ghi đè writer trước | Mất message đã từng được xác nhận |
| **Out-of-order turn** | B hoàn tất trước A dù A bắt đầu trước | Người dùng/model thấy thứ tự trái kỳ vọng |
| **Stale context** | B sinh câu trả lời từ H0 khi A đã cập nhật H1 | Bỏ qua quyết định mới của user |
| **Duplicate generation** | Retry/subscription tạo hai lần xử lý cùng yêu cầu | Nhân đôi message, tool side effect và chi phí |
| **Delete–write race** | A đang sinh, B xóa hội thoại, A ghi sau khi xóa | Dữ liệu đã xóa xuất hiện lại |
| **Split-brain lease** | Hai instance đều nghĩ mình sở hữu cuộc trò chuyện | Ghi chồng ngay cả khi có khóa phân tán yếu |

**Cần phân biệt hai mục tiêu:** không mất dữ liệu đã ghi (**storage consistency**) và sinh câu trả lời theo đúng lịch sử mà người dùng kỳ vọng (**conversation semantics**). Chỉ thêm optimistic retry ở bước ghi có thể bảo vệ byte dữ liệu mà vẫn không sửa được việc B đã trả lời từ ngữ cảnh cũ.

## 3. Xác định đơn vị tuần tự hóa

Một cách cân bằng là dùng **mỗi cuộc trò chuyện như một luồng công việc tuần tự**:

~~~text
Tenant X:
  conversation A: A1 -> A2 -> A3   (không chạy chồng lên nhau)
  conversation B: B1 -> B2         (có thể chạy song song với A)

Tenant Y:
  conversation C: C1 -> C2         (độc lập với A và B)
~~~

Điều này khác việc đặt một khóa `synchronized` toàn cục cho mọi request: khóa toàn cục làm một cuộc hội thoại đang gọi model lâu chặn luôn các cuộc hội thoại không liên quan.

### 3.1. Khóa phải bao trùm phần nào?

Trong thiết kế đơn giản có `MessageChatMemoryAdvisor`, khoảng bảo vệ cần bao gồm:

1. Xác minh trạng thái hội thoại và quyền thao tác.
2. Advisor đọc lịch sử theo `conversationId`.
3. Gọi model/tool, bao gồm các bước cần dựa vào trạng thái hiện tại.
4. Advisor cập nhật memory hoặc Session events.
5. Xác nhận kết thúc/commit trước khi trả quyền xử lý cho request kế tiếp.

Nếu **chỉ khóa ở lúc gọi `repository.saveAll`**, hai request vẫn có thể đã đọc `H0` và tạo hai câu trả lời từ snapshot cũ. Vì thế khóa phải đặt **bên ngoài đoạn ChatClient chứa Memory Advisor**, không chỉ quanh từng lệnh save.

### 3.2. Khóa theo key nào?

Khóa theo **định danh hội thoại canonical** đã được server xác minh. Với hệ multi-tenant, ví dụ key logic là `(tenantId, conversationId)`; nếu mọi ID có tính duy nhất toàn hệ thống thì `conversationId` cũng có thể đủ. Không dùng `userId` làm khóa chung cho mọi chat của người dùng khi không cần, vì như vậy hạn chế song song quá mức.

Dùng cùng cách chuẩn hóa key ở mọi API: send message, regenerate, cancel/delete, update summary và các công việc background có ghi memory. Hai biến thể `"abc"` và `"ABC"` không được phép tạo hai khóa cho cùng một tài nguyên nếu backend coi chúng là một.

**Khóa không phải phân quyền.** Actor vẫn phải được xác thực, conversation ID vẫn phải được kiểm tra quyền sở hữu/tenant và trạng thái ACTIVE.

## 4. Phương án 1: ReentrantLock theo cuộc trò chuyện trong một JVM

Với ứng dụng Spring Boot chạy **một instance**, `ReentrantLock` hoặc `Semaphore` theo key là bước đầu thực tế. Không nên tạo `new ReentrantLock()` trong mỗi request: hai request sẽ cầm **hai khóa khác nhau** nên không bảo vệ được gì.

### 4.1. Khóa cố định theo stripe để tránh tăng bộ nhớ vô hạn

Thay vì giữ một `ConcurrentHashMap<String, Lock>` lớn dần theo số conversation ID, có thể dùng **mảng khóa cố định**. Những conversation ID khác nhau đôi khi cùng stripe và phải chờ nhau, nhưng không gây rò rỉ map khóa.

~~~java
import java.util.concurrent.locks.ReentrantLock;

import org.springframework.stereotype.Component;

@Component
public final class ConversationLocks {

    private final ReentrantLock[] stripes = new ReentrantLock[256];

    public ConversationLocks() {
        for (int i = 0; i < stripes.length; i++) {
            stripes[i] = new ReentrantLock(true);
        }
    }

    public ReentrantLock forKey(String canonicalKey) {
        if (canonicalKey == null || canonicalKey.isBlank()) {
            throw new IllegalArgumentException("Lock key is required");
        }
        int index = Math.floorMod(canonicalKey.hashCode(), stripes.length);
        return stripes[index];
    }
}
~~~

Ở đây, giá trị 256 là lựa chọn minh họa. `ReentrantLock(true)` là khóa có ưu tiên công bằng khi tranh chấp, nhưng **không bảo đảm strict FIFO ở toàn bộ hệ thống**; nó có thêm overhead. Có thể dùng khóa không công bằng nếu ưu tiên throughput và chấp nhận khác biệt lịch xử lý.

**Nhược điểm:** hai conversation khác nhau có hash cùng stripe sẽ bị serialize dù không liên quan. Đổi số stripe theo mức concurrency và đo độ chờ lock thực tế.

### 4.2. Service đồng bộ hóa trọn lượt gọi ChatClient

Đây là ví dụ dùng `ChatClient.call()` trên một thread thông thường, không phải Netty event loop. `ConversationAccess` và `Actor` là các kiểu **do ứng dụng tự định nghĩa**, không phải lớp Spring AI.

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public final class SerializedChatService {

    private final ConversationLocks locks;
    private final ConversationAccess access;
    private final ChatClient chatClient;

    public SerializedChatService(
            ConversationLocks locks,
            ConversationAccess access,
            ChatClient chatClient) {
        this.locks = locks;
        this.access = access;
        this.chatClient = chatClient;
    }

    public String reply(Actor actor, String id, String text) {
        // Kiểm tra sớm để ID không được phép không chiếm lock vô ích.
        access.requireWriteAndActive(actor, id);

        String key = actor.tenantId() + ":" + id;
        ReentrantLock lock = locks.forKey(key);

        try {
            if (!lock.tryLock(3, TimeUnit.SECONDS)) {
                throw new ResponseStatusException(
                    HttpStatus.CONFLICT, "Conversation is busy");
            }
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Interrupted while waiting for conversation lock", ex);
        }

        try {
            // Kiểm tra lại sau thời gian chờ: quyền/trạng thái
            // có thể đã thay đổi trong lúc đợi lock.
            access.requireWriteAndActive(actor, id);

            return chatClient.prompt()
                .user(text)
                .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();
        }
        finally {
            lock.unlock();
        }
    }
}
~~~

Giao diện nghiệp vụ tối thiểu (đặt trong các tệp Java riêng nếu khai báo `public`):

~~~java
public record Actor(String tenantId, String userId) {}

public interface ConversationAccess {
    void requireWriteAndActive(Actor actor, String conversationId);
}
~~~

`access.requireWriteAndActive` cần kiểm tra quyền **trên dữ liệu hiện tại** từ server, không nhận `tenantId` hay `userId` tự khai trong nội dung user prompt. Chính bean `chatClient` được inject phải đã gắn `MessageChatMemoryAdvisor`; nếu không, khóa có thể bảo vệ luồng gọi nhưng vẫn không có memory.

### Vì sao phải mở khóa trong finally?

Nếu model lỗi, timeout, tool ném exception hoặc authorization lần hai từ chối, `finally` vẫn gọi `unlock()`. Nếu quên, những request khác trúng stripe đó có thể chờ vô hạn.

`tryLock` cho giới hạn thời gian chờ; nếu quá hạn, ví dụ trả HTTP 409. Trong sản phẩm có thể chọn 429, 409, 202 + queue status hoặc một mã nội bộ nhất quán. Không retry vô hạn ở client.

### Giới hạn của ví dụ

- Chỉ có tác dụng **trong cùng một JVM** và cùng bean `ConversationLocks`.
- Một lời gọi ChatModel đồng bộ có thể giữ lock hàng chục giây; các request sau cùng ID phải chờ.
- Nếu gọi service này từ reactive event loop, thao tác chờ lock và gọi model đồng bộ có thể **chặn Netty**. Dùng thread pool phù hợp hoặc API reactive và cổng điều phối bất đồng bộ.
- Nếu một request ném exception sau khi Advisor đã ghi một phần, khóa **không tự rollback** các thay đổi.
- Nếu tool có side effect, khóa **không thay thế idempotency** của tool.
- API DELETE, jobs và những luồng ghi khác phải dùng cùng cơ chế điều phối, không được đi đường vòng.

## 5. Khóa theo conversation ID và đăng ký Advisor

Bạn có thể xây memory theo cách thông thường:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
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
~~~

Luồng thực tế khi gọi `SerializedChatService.reply(...)`:

~~~mermaid
flowchart TD
    REQ["Request: user + conversationId"] --> AUTH{"Kiểm tra quyền sớm"}
    AUTH -->|Không hợp lệ| DENY["Từ chối"]
    AUTH -->|Có| WAIT["Chờ khóa theo conversationId"]
    WAIT --> LOCK["Lấy khóa"]
    LOCK --> CHECK{"Kiểm tra ACTIVE + WRITE lần nữa"}
    CHECK -->|Không| RELEASE["finally: unlock"]
    CHECK -->|Có| CC["ChatClient + MessageChatMemoryAdvisor"]
    CC --> READ["Đọc lịch sử ChatMemory"]
    READ --> MODEL["LLM / tool calls"]
    MODEL --> SAVE["Ghi bộ nhớ sau xử lý"]
    SAVE --> RELEASE
    RELEASE --> RESP["Trả kết quả hoặc lỗi"]
~~~

Chỉ xử lý một lượt cùng ID tại một thời điểm giúp request sau nhìn thấy state đã được request trước **xử lý xong**, trong giới hạn hành vi repository và Advisor. Nhưng vẫn phải quyết định **thứ tự vào hàng đợi**. ReentrantLock công bằng không giải quyết hoàn toàn thứ tự user gửi trên nhiều kết nối mạng.

### Thứ tự có thể khác thời điểm user bấm gửi

Nếu browser gửi A rồi B nhưng mạng làm B đến server trước, khóa có thể cho B chạy trước. Muốn bảo đảm đúng thứ tự UI, dùng `clientSequence` hoặc `expectedTurnNumber` do server quản lý, xác minh mỗi turn tiếp theo và xếp hàng/loại request cũ theo quy tắc cụ thể. Không chỉ dựa vào timestamp của client, vì đồng hồ và mạng có sai lệch.

## 6. Phương án 2: hàng đợi hoặc actor theo conversation ID

Một cách khác là **mỗi conversation ID có một luồng công việc logic**: tất cả request gửi vào hàng đợi của cùng ID và một worker xử lý theo thứ tự. Các conversation ID khác vẫn có thể chạy song song.

~~~mermaid
flowchart LR
    A1["A: turn 1"] --> QA["Queue A"]
    A2["A: turn 2"] --> QA
    A3["A: turn 3"] --> QA
    B1["B: turn 1"] --> QB["Queue B"]
    B2["B: turn 2"] --> QB
    QA --> WA["1 active worker cho A"]
    QB --> WB["1 active worker cho B"]
    WA --> MA["ChatMemory A"]
    WB --> MB["ChatMemory B"]
~~~

Ưu điểm:

- Có thể áp đặt thứ tự FIFO theo số thứ tự mà server xác nhận.
- Không cần giữ một Java thread chờ lock trong suốt thời gian LLM sinh câu trả lời, nếu engine điều phối được thiết kế bất đồng bộ.
- Dễ quản lý `PENDING/RUNNING/COMPLETED/FAILED/CANCELLED` và số lượng request chờ.
- Có thể giới hạn độ dài queue và trả response rõ ràng khi quá tải.

Nhược điểm:

- Cần quản lý lifecycle của worker, queue, retry và dead-letter.
- Phải dọn các queue không còn hoạt động để tránh tăng RAM vô hạn.
- Hàng đợi trong RAM mất dữ liệu khi tiến trình chết; cần broker hoặc DB nếu phải khôi phục.
- Trên nhiều instance, phải bảo đảm **chỉ một consumer sở hữu conversation** tại một thời điểm; chỉ đặt `groupBy(conversationId)` trên từng instance không giải quyết điều phối toàn cụm.

### 6.1. Pseudocode hàng đợi theo ID

Đây là **pseudocode**, không phải API Spring AI:

~~~text
onIncomingTurn(actor, conversationId, requestId, message):
    authorize(actor, conversationId, WRITE)
    assertConversationActive(conversationId)
    existing = findAttemptByRequestId(conversationId, requestId)
    if existing:
        return existing.statusOrResult

    enqueue(conversationId, {
        actor, requestId, message, serverSequence
    })
    return ACCEPTED_WITH_ATTEMPT_ID

workerFor(conversationId):
    while hasNext():
        job = dequeueOldest()
        acquireConversationOwnership(conversationId)
        try:
            recheckAuthorizationAndStatus(job)
            markRunning(job)
            result = callChatClientWithConversationId(job)
            markCompletedAtomically(job, result)
        catch error:
            markFailedOrRetryable(job, error)
        finally:
            releaseOwnership(conversationId)
~~~

Một công việc `RUNNING` không nên tự động được phát lại sau restart nếu nó đã gọi tool có side effect mà chưa rõ kết quả. Cần lưu `attemptId`, idempotency key và trạng thái từng bước.

## 7. Streaming: khóa phải tồn tại đến tín hiệu kết thúc

Với `ChatClient.stream().content()`, việc **tạo `Flux` không đồng nghĩa đã chạy xong**. Dòng code sau là sai:

~~~java
// SAI: unlock xảy ra trước khi framework subscribe và sinh câu trả lời.
lock.lock();
try {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
finally {
    lock.unlock();
}
~~~

Khi trả `Flux`, method có thể kết thúc ngay; `finally` mở khóa trong khi request A vẫn đang sinh token. Request B có thể bắt đầu dùng cùng lịch sử và gây lost update.

### 7.1. Dùng quyền sở hữu bất đồng bộ theo subscription

Với streaming, nên xây một **cổng điều phối bất đồng bộ** có hợp đồng:

- `acquireForWrite(actor, conversationId)` trả một `Mono<Permit>` khi có quyền sở hữu và người dùng được phép ghi.
- Nếu request bị hủy khi đang chờ, cổng phải **không rò permit/lease**.
- `permit.release()` trả `Mono<Void>`, giải phóng idempotent khi complete, error **hoặc cancel**.
- Việc lấy/quản lý permit phải hoạt động đúng khi có nhiều subscription, nhiều instance và DELETE.
- Không sử dụng `ReentrantLock` rồi unlock từ một thread Reactor khác: `ReentrantLock` **gắn quyền sở hữu vào thread**, trong khi subscription và callback có thể chạy trên các thread khác nhau.

Mẫu Reactor:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ConversationPermitService {

    Mono<Permit> acquireForWrite(Actor actor, String conversationId);

    interface Permit {
        Mono<Void> release();
    }
}

// Ví dụ sử dụng trong service:
// permitService là implementation của ứng dụng đã kiểm soát
// authorization, cancellation, timeout và đồng thời.
Flux<String> streamReply(Actor actor, String id, String question) {

    return Flux.usingWhen(
        permitService.acquireForWrite(actor, id),

        permit -> chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, id))
            .stream()
            .content(),

        permit -> permit.release(),                 // complete
        (permit, error) -> permit.release(),        // error
        permit -> permit.release()                  // cancel
    );
}
~~~

`ConversationPermitService` là **hợp đồng do ứng dụng tự xây**, không phải bean Spring AI có sẵn. Đoạn `streamReply` được đặt trong service đã inject `chatClient` và `permitService`.

`Flux.usingWhen(...)` gắn thời gian sống của permit với vòng đời **subscription**, thay vì scope của method Java. Từng nhánh cleanup phải được kiểm thử kỹ; việc release lỗi hoặc bị treo có thể tác động tín hiệu downstream. Đừng làm ghi database blocking trực tiếp trên Reactor event loop.

### 7.2. Xác định lúc kết thúc của request

| Sự kiện | Quy tắc |
|---|---|
| Stream hoàn tất bình thường | Release permit sau các bước commit mà chính sách yêu cầu |
| Stream phát lỗi | Ghi attempt `FAILED`, quyết định dữ liệu partial nào được giữ, release permit |
| Subscriber hủy | Ghi `CANCELLED` theo quy tắc, giải phóng tài nguyên; provider có thể vẫn đang xử lý |
| Client mất kết nối | Có thể quan sát thành cancel hoặc I/O error; không giả định một loại duy nhất |
| `onErrorResume` tạo fallback | Completion ở downstream không chứng minh model đã hoàn tất; giữ trạng thái lỗi nguồn riêng |
| `retry` hoặc subscribe lại | Có thể gọi lại model/tool/memory; phải có idempotency và giới hạn retry |

**Đặc biệt:** `usingWhen` bảo đảm chạy cleanup khi luồng Reactor kết thúc theo hợp đồng toán tử, nhưng **không tự đảm bảo mọi tool side effect đã dừng** hoặc mọi bản ghi memory đã commit chính xác. Cần thiết kế commit, cancellation và fencing phù hợp với backend.

## 8. Phương án 3: nhiều instance và distributed lock

Khi có hai pod Spring Boot cùng phục vụ một conversation ID, `ReentrantLock` cục bộ trong pod 1 **không nhìn thấy** khóa của pod 2. Nếu traffic dùng load balancer phân phối hai request sang hai pod, lost update vẫn có thể xảy ra.

Các lựa chọn:

| Phương án | Phạm vi | Điểm mạnh | Giới hạn |
|---|---|---|---|
| `ReentrantLock` / striped locks | Một JVM | Đơn giản, độ trễ thấp | Không bảo vệ pod khác |
| Queue/actor được route ổn định | Theo worker/partition | Thứ tự nghiệp vụ dễ xác định | Cần xử lý failover và partition rebalance |
| `LockRegistry` JDBC/Redis/ZooKeeper | Nhiều JVM dùng chung backend | Có cơ chế lock phân tán | Lease expiry, network partition, unlock và thread ownership |
| DB optimistic version/CAS | Nơi lưu dữ liệu | Phát hiện writer cũ khi commit | Writer vẫn có thể gọi model trên ngữ cảnh cũ; cần retry/serialize |
| Lease + fencing token | Nhiều JVM, commit có version | Chặn chủ sở hữu cũ ghi sau khi lease hết hạn | Cần enforce ở **tất cả đường ghi** |

### 8.1. Spring Integration LockRegistry

Spring Integration cung cấp abstraction `LockRegistry` và các implementation như `DefaultLockRegistry` cho RAM, `JdbcLockRegistry` và `RedisLockRegistry` cho điều phối phân tán. Ở phiên bản hỗ trợ, có thể dùng `obtain(key)` để lấy một `Lock`.

Ví dụ **khái niệm** cho xử lý đồng bộ, với registry đã được cấu hình trong ứng dụng:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;

import org.springframework.integration.support.locks.LockRegistry;

Lock lock = lockRegistry.obtain(tenantId + ":" + conversationId);

if (!lock.tryLock(3, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Conversation is already in progress");
}

try {
    // Trong phạm vi bảo vệ này:
    // - kiểm tra quyền và trạng thái ACTIVE,
    // - chạy ChatClient + Memory Advisor,
    // - commit kết quả theo chính sách.
}
finally {
    lock.unlock();
}
~~~

`lockRegistry` là biến đã được Spring inject, không phải một thư viện tự được cài khi thêm Spring AI. Với nhiều implementation, thời hạn lease, renewal, transaction và hành vi khi mất kết nối khác nhau. Phải đọc tài liệu của **phiên bản Spring Integration** đang dùng.

**Lưu ý streaming:** với API `Lock` dùng thread ownership, không trả `Flux` rồi mở khóa ở thread khác. Cần adapter bất đồng bộ được thiết kế đúng hoặc queue per ID; không bê nguyên mẫu đồng bộ vào WebFlux.

### 8.2. Distributed lock không đủ nếu lease hết hạn

Một chuỗi sự kiện nguy hiểm:

~~~mermaid
sequenceDiagram
    participant A as Pod A
    participant L as Lock/Lease Store
    participant B as Pod B
    participant DB as Chat Memory DB
    A->>L: Acquire lease token=41
    L-->>A: OK
    A->>A: Model xử lý rất lâu
    Note over L: Lease của A hết hạn
    B->>L: Acquire lease token=42
    L-->>B: OK
    B->>DB: Commit B (token=42)
    Note over DB: Lịch sử B hợp lệ
    A->>DB: Commit A muộn (token=41)
    Note over DB: Nếu không fencing, A có thể ghi đè B
~~~

Giải pháp là **fencing token tăng đơn điệu**, kiểm tra tại nơi lưu: khi token 42 đã được chấp nhận, writer token 41 không được quyền commit nữa.

**Điểm rất quan trọng đối với Spring AI:** giao diện `ChatMemoryRepository.saveAll(id, messages)` truyền thống **không có tham số fencing token**. Vì vậy, việc cài distributed lock ngoài service **chưa tự làm các lệnh ghi của Memory Advisor chống stale writer**. Nếu dùng lease/fencing, cần adapter lưu trữ, cổng commit hoặc kiến trúc ghi có điều kiện mà **mọi đường ghi** đều tuân thủ, hoặc dùng queue/Session Memory với cơ chế phiên bản phù hợp.

Đừng coi “có Redis lock” là bằng chứng chắc chắn không mất message khi model chạy lâu, pod bị pause hoặc kết nối mạng chập chờn.

## 9. Phương án 4: optimistic locking và version check

Nếu ứng dụng tự quản lý một bản ghi trạng thái/hội thoại, có thể lưu `version` và chỉ ghi khi phiên bản vẫn giống phiên bản đã đọc.

Một cách cập nhật có điều kiện trong SQL:

~~~sql
UPDATE conversation_state
SET
    state_payload = :newState,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
  AND version = :expectedVersion
  AND status = 'ACTIVE';
~~~

Nếu **0 dòng** được cập nhật, có khả năng snapshot đã cũ hoặc hội thoại không còn ACTIVE. Service cần đọc lại trạng thái và quyết định **chạy lại logic**, từ chối với conflict hoặc đưa request về queue. **Không nối dữ liệu mù quáng** để “sửa” khi model đã trả lời dựa trên snapshot cũ.

SQL ở đây minh họa **kho trạng thái do ứng dụng sở hữu**, không phải câu lệnh có sẵn trong `JdbcChatMemoryRepository`. Chỉ thêm `version` vào bảng metadata mà các lệnh `saveAll` của repository không sử dụng **không tự chặn lost update**.

### 9.1. Optimistic lock có thay thế tuần tự hóa model không?

Không hoàn toàn. Ví dụ:

- A và B cùng đọc history version 10.
- A sinh câu trả lời và commit, version thành 11.
- B sinh câu trả lời trên history version 10, commit bị từ chối.
- Nếu muốn trả B sau A, B có thể cần **đọc history mới và gọi lại model**.

Lặp model có chi phí, có thể sinh output khác và làm trùng tool side effects. Do đó một queue/lock theo conversation ID thường trực tiếp hơn nếu sản phẩm cần **thứ tự hội thoại nghiêm ngặt**; optimistic version hữu ích như **lớp bảo vệ ở nơi lưu**, đặc biệt cho nhiều instance.

## 10. Session Memory trong Spring AI 2.1+: append-only nhưng vẫn cần điều phối

Spring AI 2.1.0 hướng tới **Session Memory**: lịch sử được biểu diễn bằng **event log append-only**, còn phần ngữ cảnh cho model là một view của log đó. `SessionRepository` có API quản lý version, trong đó:

~~~java
// Minh họa các chữ ký liên quan trong SessionRepository:
long getEventVersion(String sessionId);

boolean appendEvents(
    String sessionId,
    List<SessionEvent> events,
    long expectedVersion
);
~~~

Theo contract `SessionRepository`:

- `appendEvents` thêm cả batch **nguyên tử** nếu version hiện tại bằng `expectedVersion`.
- Nếu version không khớp, phương thức trả **`false`** và không thêm batch.
- `appendEvent(event)` xử lý idempotent theo **event ID** khi retry cùng event, nhưng không tự giải quyết mọi tranh chấp logic.
- `SessionRepository` vẫn không xác minh owner/tenant chỉ qua session ID.

**Ví dụ luồng lạc quan ở mức khái niệm:**

~~~text
expected = repository.getEventVersion(sessionId)
view = readActiveSessionView(sessionId)
decision = computeNextOperation(view)

events = buildEventsWithStableIds(decision)

if repository.appendEvents(sessionId, events, expected):
    success
else:
    // Phải đọc lại phiên bản và quyết định lại.
    // Không commit events sinh từ view cũ một cách vô điều kiện.
    return CONFLICT_OR_RETRY_WITH_FRESH_VIEW
~~~

Đây là **pseudocode nghiệp vụ**; `readActiveSessionView` và `buildEventsWithStableIds` không phải method có sẵn của `SessionRepository`.

Append-only giảm rủi ro kiểu `saveAll` ghi thay thế toàn bộ danh sách, nhưng **không bảo đảm hai câu trả lời LLM sinh song song dựa trên cùng lịch sử sẽ hợp logic thời gian**. Nếu yêu cầu “B phải nhìn thấy A trước”, vẫn cần serialize **toàn bộ turn** hoặc áp dụng conflict resolution có chủ đích. Ngoài ra, mọi tool side effect, memory compaction và DELETE cần được đưa vào chính sách đồng thời.

## 11. Idempotency và retry: một request không được thành hai lượt

Dù đã khóa theo conversation ID, một lỗi mạng có thể khiến client không biết server đã xử lý xong chưa. Client gửi lại cùng prompt và server có thể xử lý thành **hai lượt khác nhau** nếu không có idempotency key.

Thiết kế tối thiểu:

~~~text
conversation_attempt
  tenant_id          String
  conversation_id    String
  request_id         UUID (do client tạo hoặc server cấp)
  status             PENDING | RUNNING | COMPLETED
                     | FAILED | CANCELLED
  result_ref         String nullable
  started_at         Timestamp
  updated_at         Timestamp
  unique(tenant_id, conversation_id, request_id)
~~~

Ví dụ workflow:

1. Client gửi `requestId` ổn định cho cùng một hành động nghiệp vụ.
2. Server xác thực actor và kiểm tra quyền trên conversation.
3. Trong giao dịch với unique constraint, server **tạo hoặc tìm lại attempt**.
4. Nếu `COMPLETED`, trả trạng thái/kết quả đã có; **không gọi lại model**.
5. Nếu `RUNNING`, trả attempt status/HTTP 202; tránh tạo lần xử lý song song mới.
6. Nếu `FAILED`, chỉ cho retry theo chính sách rõ ràng: một attempt mới hoặc tiếp tục cùng attempt nếu đã chứng minh chưa có side effect.
7. Xử lý khóa/queue, ghi memory và cập nhật attempt trong thứ tự được bảo vệ.

### Tool side effects cần idempotency riêng

Nếu model gọi tool đặt lịch hoặc gửi email, việc hủy stream không đảo ngược hành động đã xảy ra. Khi retry, phải dùng idempotency key ở **tool/application boundary** và kiểm tra trạng thái nghiệp vụ, không chỉ tránh nhân đôi message. Trong hệ nhiều kho, outbox, transaction log hoặc saga/compensation có thể phù hợp.

**Không đặt `retry(1)` lên toàn bộ `ChatClient.stream()` rồi coi đó là cơ chế retry an toàn**: re-subscribe có thể gọi lại model và tool, ghi thêm message và nhân đôi chi phí.

## 12. Hủy stream, lỗi giữa luồng và hoàn tất không giống nhau

Một cuộc hội thoại có thể đang streaming từ `ChatClient.stream().content()`. Khi client bấm Stop hoặc mạng bị mất, downstream có thể hủy subscription. Khi provider lỗi, stream có thể phát `onError`. Còn hoàn tất bình thường là `onComplete`.

| Tín hiệu Reactor | Ý nghĩa | Tác động điều phối |
|---|---|---|
| `ON_COMPLETE` | Publisher quan sát đã kết thúc bình thường | Xác minh policy commit rồi release quyền xử lý |
| `ON_ERROR` | Publisher thất bại | Ghi trạng thái FAILED; kiểm tra memory đã ghi gì trước lỗi |
| `CANCEL` | Subscriber không muốn tiếp tục | Ghi trạng thái CANCELLED; giải phóng permit/lease theo quy tắc |
| Timeout downstream | Có thể là lỗi phía downstream nhưng cancel phía upstream | Theo dõi đúng vị trí trong pipeline |
| `onErrorResume` | Có thể đổi error thành completion | Không đánh dấu COMPLETED chỉ từ completion sau fallback |

**Không giả định mọi Advisor đều chỉ ghi memory khi stream hoàn tất.** Tùy phiên bản, user message có thể đã được ghi trước khi model sinh, còn assistant cuối chưa được ghi nếu bị cancel. Đọc repository thực tế và thiết kế `generation_attempt` riêng để biết điều gì đã được commit.

Một câu trả lời đang phát dở không được coi là câu trả lời hoàn chỉnh chỉ vì UI đã nhận vài chunk. Nếu cần lưu partial output, lưu riêng với trạng thái/TTL và không tự đưa vào memory view như một AssistantMessage cuối cùng.

## 13. DELETE conversation phải dùng cùng ranh giới đồng thời

Tình huống nguy hiểm:

~~~text
T1: A đã đọc memory, bắt đầu gọi LLM.
T2: Người dùng xóa conversation.
T3: ChatMemory.clear(id) / repository.deleteByConversationId(id) thành công.
T4: A nhận phản hồi LLM và Advisor ghi memory lại.
T5: Cuộc trò chuyện đã xóa xuất hiện trở lại.
~~~

Một quy trình an toàn:

1. Kiểm tra quyền `DELETE` theo actor và tenant.
2. Chuyển trạng thái hội thoại từ `ACTIVE` sang `DELETING` theo thao tác DB có điều kiện.
3. Ngăn các request mới được bắt đầu hoặc lấy quyền xử lý.
4. Hủy/chờ các attempt đang chạy theo chính sách đã định, đồng thời chặn commit stale.
5. Xóa memory, transcript, summary và Vector Store liên quan theo retention.
6. Chỉ đánh dấu `DELETED` sau khi các bước bắt buộc hoàn thành; xử lý retry nếu dọn nhiều kho thất bại.

Nếu quyết định **đợi lock** để xóa, API DELETE cũng phải lấy **cùng khóa**. Nhưng chỉ đợi một `ReentrantLock` cục bộ không đủ trên nhiều pod. Với lease/fencing, kho dữ liệu phải từ chối mọi writer cũ sau khi trạng thái đã đổi.

Đừng xóa memory trong callback `doFinally` của stream, vì callback đó chạy cả khi stream hoàn tất bình thường. **Cancel generation** và **Delete conversation** là hai hành động nghiệp vụ khác nhau, cần quyền riêng.

## 14. Quyền riêng tư và dữ liệu của nhiều tenant

Một `conversationId` do client gửi là **khóa tra cứu**, không phải chứng minh caller có quyền. Trước khi request được xếp hàng hoặc lấy lock, nên xác thực user và kiểm tra quyền ở server; sau thời gian chờ, kiểm tra lại trạng thái và quyền khi bắt đầu xử lý.

Trong mô hình nhiều tenant:

- Không dùng một `conversationId = "default"` chung cho mọi người.
- Khóa/queue nên dùng tên key canonical phù hợp với cách backend định danh hội thoại.
- Không để người dùng không có quyền chiếm lock của conversation người khác bằng cách gửi tùy ý một ID.
- Thực hiện kiểm tra permission trước khi Memory Advisor đọc lịch sử.
- Không ghi raw prompts/messages vào log chỉ để chẩn đoán race.
- Khi dùng Vector Store cho bộ nhớ ngữ nghĩa, filter tenant/source/conversation và thao tác xóa phải tuân thủ đúng quyền.

**Đồng bộ không phải phân quyền**: một khóa tốt có thể bảo đảm request của attacker chạy một mình, nhưng nếu không kiểm tra quyền, nó vẫn có thể đọc lịch sử của người khác.

## 15. Tính nhất quán của Vector Store và dữ liệu RAG

Ứng dụng có thể dùng `VectorStoreChatMemoryAdvisor` hoặc RAG Advisor song song với Message Memory. Khi một turn hoàn thành:

- Bộ nhớ cửa sổ/repository có thể đã cập nhật.
- Transcript có thể được ghi sau đó.
- Embedding/Document trong Vector Store có thể được index bất đồng bộ.
- Bản tóm tắt có thể được cập nhật theo batch.

Vì thế “request A hoàn tất” không nhất thiết có nghĩa **mọi kho phụ đã đồng bộ ngay tức thì**. Phân biệt:

| Loại nhất quán | Ví dụ | Giải pháp thường gặp |
|---|---|---|
| **Read-your-writes** | Lượt B phải thấy dữ kiện A vừa nói | Serialize ChatMemory/Session view chính và xác nhận commit |
| **Eventual consistency** | Embedding của A xuất hiện trong vector search sau vài giây | Dùng status index, retry có giới hạn, nguồn chính làm fallback |
| **Source revision** | A sửa dữ kiện “35 phút” thành “60 phút” | Lưu version/effectiveAt; không truy xuất dữ kiện lỗi thời như hiện hành |
| **Delete consistency** | Xóa A rồi embedding cũ vẫn còn | Tombstone/DELETING, dọn theo source ID và chặn truy xuất ngay |
| **Cross-store consistency** | Memory đã ghi, summary chưa cập nhật | Outbox/event processing có idempotency, quan sát lag |

Nếu yêu cầu **nhớ ngay dữ kiện từ lượt trước**, dùng memory/session view đã commit làm nguồn đầu tiên, đừng chỉ tin vào embedding mới có thể chưa được index.

Đồng thời, không nên đưa toàn bộ tool response hoặc RAG context dài vào memory khi mỗi lượt đều ghi: chúng làm tăng chi phí và có thể khiến `maxMessages` eviction dữ kiện quan trọng sớm hơn.

## 16. Chi phí và hiệu năng của việc tuần tự hóa

Khóa toàn bộ turn ngăn nhiều race nhưng đánh đổi **độ trễ**:

- Nếu model mất 15 giây để trả lời A, B cùng conversation có thể đợi ít nhất 15 giây.
- Một tool call bị treo có thể chiếm quyền xử lý lâu, cần timeout và cancellation rõ ràng.
- Nếu nhiều cuộc trò chuyện trùng cùng stripe, chúng bị chặn dù không liên quan.
- Cần giới hạn số request pending và xử lý overload có kiểm soát.
- Không để thread pool cạn kiệt bởi quá nhiều request chờ lock trong môi trường reactive.

### Các chỉ số nên đo

| Metric | Mục đích |
|---|---|
| `conversation_lock_wait_ms` | Người dùng chờ quyền xử lý bao lâu |
| `conversation_turn_duration_ms` | Một turn giữ quyền xử lý bao lâu |
| `conversation_queue_depth` | Số việc đang chờ theo conversation |
| `lock_timeout_total` | Tần suất bị từ chối vì bận |
| `duplicate_request_total` | Tần suất client retry cùng request ID |
| `version_conflict_total` | Mức tranh chấp optimistic writes |
| `stale_writer_rejected_total` | Fencing đang chặn commit muộn |
| `stream_cancel_total` | Yêu cầu bị hủy trong lúc xử lý |
| `memory_write_failed_total` | Các attempt đã gọi model nhưng commit memory lỗi |
| `vector_index_lag_ms` | Độ trễ của bộ nhớ ngữ nghĩa |
| `input_tokens/output_tokens` | Chi phí thật của retry và đợi model |

Đừng đưa raw `conversationId` có thể đoán hoặc metadata bí mật vào metric labels: số lượng nhãn có thể bùng nổ và gây rò rỉ thông tin. Dùng nhóm trạng thái, tenant đã khử định danh hoặc correlation ID có kiểm soát.

## 17. Kiểm thử cạnh tranh một cách có chủ đích

Kiểm thử theo từng lớp sẽ giúp xác định lỗi ở khóa, memory hay model.

### 17.1. Unit test cho striped locks

Ví dụ dùng JUnit 5, hai thread cùng khóa một key. Test này **chỉ kiểm tra chính sách khóa cục bộ**, chưa kiểm tra ChatClient:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class ConversationLocksTest {

    @Test
    void sameConversationNeverEntersCriticalSectionConcurrently()
            throws Exception {

        ConversationLocks locks = new ConversationLocks();
        AtomicInteger active = new AtomicInteger();
        AtomicInteger maxActive = new AtomicInteger();

        Callable<Void> task = () -> {
            var lock = locks.forKey("tenant-A:conversation-1");

            lock.lock();
            try {
                int now = active.incrementAndGet();
                maxActive.accumulateAndGet(now, Math::max);
                Thread.sleep(30);
                active.decrementAndGet();
            }
            finally {
                lock.unlock();
            }
            return null;
        };

        try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
            Future<Void> a = executor.submit(task);
            Future<Void> b = executor.submit(task);
            a.get();
            b.get();
        }

        assertEquals(1, maxActive.get());
    }
}
~~~

**Lưu ý Java:** cú pháp `try (ExecutorService ...)` phù hợp JDK nơi `ExecutorService` hỗ trợ `AutoCloseable` (Java 19+). Nếu dự án dùng JDK cũ hơn, thay bằng `ExecutorService executor = ...` và gọi `shutdown()/awaitTermination()` trong `finally`. Không chạy kiểm thử bằng JDK khác phiên bản của dự án rồi kết luận mọi môi trường đều giống nhau.

### 17.2. Test lost update có kiểm soát

Với fake repository thực hiện `saveAll` ghi thay thế danh sách:

1. Khởi tạo `H0`.
2. Cho A và B cùng đọc H0 qua barrier.
3. Cho A ghi `H0+A`, sau đó B ghi `H0+B`.
4. Xác nhận A bị mất — test chứng minh **vấn đề khi không có điều phối**.
5. Đưa toàn bộ chu kỳ đọc/sinh/ghi vào `ConversationLocks`.
6. Chạy lại và xác nhận history cuối có cả A và B theo thứ tự mà gate đã xử lý.

Không cần gọi LLM thật để phát hiện lost update. Nếu dùng fake ChatModel, điều khiển độ trễ bằng latch/barrier thay vì `Thread.sleep` thật lâu để test ổn định.

### 17.3. Test đa instance

Chạy hai service instance chia sẻ cùng repository nhưng **khác** `ConversationLocks` cục bộ. Kiểm tra lost update có thể tái hiện khi điều phối không phân tán. Sau đó bật cơ chế queue/distributed ownership và kiểm tra:

- Chỉ một instance có quyền xử lý một conversation ở một thời điểm.
- Lease hết hạn khi A vẫn chạy, B lấy token mới; commit muộn của A bị từ chối.
- Pod chết giữa model call không làm queue bị khóa vĩnh viễn.
- Retry cùng request ID không tạo hai turn hoặc hai tool side effects.
- Hai conversation khác nhau vẫn có thể chạy song song.

### 17.4. Test streaming và DELETE

Dùng fake streaming model phát một chunk rồi chờ:

- Request A lấy quyền xử lý và đang streaming.
- Request B cùng ID phải chờ hoặc nhận trạng thái busy.
- Client cancel A: permit được release đúng một lần và trạng thái attempt phù hợp.
- Bắt đầu DELETE khi A đang chạy: không có ghi memory sau khi hội thoại đã `DELETED`.
- Giả lập lỗi sau một số chunk: không gắn assistant partial như câu trả lời cuối nếu chính sách không cho phép.

**Kiểm tra repository sau mỗi kịch bản**, không chỉ kiểm tra HTTP status hoặc số chunk. Một stream có thể bị hủy trước khi Memory Advisor ghi assistant cuối; điều đó phụ thuộc phiên bản và thứ tự Advisor.

## 18. Bảng lựa chọn giải pháp

| Tình huống | Giải pháp khởi đầu | Khi cần nâng cấp |
|---|---|---|
| Demo Spring Boot một JVM, `call()` đồng bộ | Striped `ReentrantLock` theo conversation | Khi nhiều pod hoặc throughput tăng |
| Một JVM, streaming WebFlux | Queue/async permit theo conversation ID | Khi cần failover, lease và persistence |
| Nhiều pod, cần strict turn order | Durable queue phân vùng theo conversation ID | Khi có multi-region/active-active |
| Nhiều pod, cần khóa đồng bộ ngắn | `JdbcLockRegistry` hoặc `RedisLockRegistry` đúng cấu hình | Khi lease dài, pause hoặc stale writer: bổ sung fencing |
| Kho ứng dụng có bản ghi version | Optimistic `UPDATE ... WHERE version=...` | Khi thường xuyên conflict do LLM calls dài |
| Đang dùng Session Memory 2.1+ | Append-only event log, `appendEvents(expectedVersion)` | Khi cần thứ tự ngữ nghĩa, vẫn dùng queue/gate |
| Có tool gửi email/đặt lịch | Idempotency key cho tool | Khi cần outbox/saga |
| Có RAG/Vector Store | Ghi nguồn chính trước, index async có version | Khi cần read-your-writes hoặc xóa tức thì |

**Không có lựa chọn “một khóa giải quyết tất cả”.** Chọn giải pháp theo mức độ đúng cần bảo đảm, topology triển khai, streaming, cost và độ phức tạp vận hành.

## 19. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| Hai câu trả lời thành công nhưng thiếu một đoạn history | `saveAll` từ snapshot cũ ghi đè bản mới | Serialize toàn chu kỳ hoặc dùng nơi lưu có version check |
| Dùng `synchronized` mà vẫn mất message trên hai pod | Khóa chỉ bảo vệ một JVM | Queue/distributed gate có fencing |
| Đã lấy lock khi save nhưng kết quả vẫn sai | Hai lượt đã đọc history H0 trước lock | Lấy quyền **trước khi Advisor đọc** |
| UI gửi A rồi B nhưng history B trước A | Thứ tự đến server khác thứ tự click | Server sequence/queue theo turn |
| Request khác bị chậm dù không chung ID | Striped hash collision hoặc khóa toàn cục | Tăng stripe hoặc gate riêng, đo wait time |
| Stream trả về Flux xong thì unlock ngay | `finally` quanh return Flux | Dùng resource scope theo subscription |
| Unlock lỗi do thread khác | Dùng `ReentrantLock` qua reactive callbacks | Async permit không phụ thuộc thread |
| Distributed lock hết TTL, writer cũ vẫn ghi | Không có fencing ở nơi lưu | Từ chối stale token khi commit |
| Retry tạo hai lần gọi LLM | Không có attempt ID/idempotency | Deduplicate tại boundary, không retry vô điều kiện |
| DELETE xong message xuất hiện lại | Stream cũ vẫn được phép ghi | `DELETING` + chặn commit, phối hợp lock/lease |
| Một lượt làm tool gửi email hai lần | Side effect không idempotent | Idempotency riêng ở tool |
| Vector Store chưa thấy dữ kiện mới | Index async chậm | Quan sát lag, fallback về nguồn chính |
| Session append atomically nhưng B vẫn trả lời từ H0 | Model calls chạy song song dù log append an toàn | Serialize full turn nếu cần read-your-writes |
| Người khác chiếm lock hội thoại của owner | Chưa xác thực/kiểm tra quyền trước gate | Authorize trước queue và recheck khi xử lý |
| Chi phí tăng dù không thêm user | Retry/conflict gọi lại model | Đo attempt và token theo request ID |

## 20. Bài tập thực hành

### Bài A — Minh họa lost update

Tạo repository thử nghiệm nhận `saveAll`, lịch sử ban đầu H0. Mô phỏng A và B cùng đọc H0, sau đó ghi lần lượt H0+A và H0+B. Giải thích vì sao danh sách cuối thiếu A. Thử đọc lại từ repository để không dựa trên suy luận từ nội dung model trả về.

**Tiêu chí đạt:** nhận diện đúng `saveAll` là thao tác ghi thay thế, không phải append nguyên tử.

### Bài B — Khóa theo conversation ID

Tạo `ConversationLocks` dạng 256 stripe và `SerializedChatService`. Dùng fake ChatClient/model có delay ngắn, chạy hai request cùng ID và hai request khác ID. Quan sát độ chờ và lịch sử cuối.

**Tiêu chí đạt:** hai request cùng ID không chạy chồng trong critical section; request khác ID có thể song song nếu không va stripe.

### Bài C — Streaming và cancel

Tạo `ConversationPermitService` giả dùng permit bất đồng bộ, ghép với `Flux.usingWhen`. Mô phỏng nguồn hoàn tất, lỗi và cancel. Theo dõi số lần release và số attempt đang RUNNING.

**Tiêu chí đạt:** permit không bị giải phóng trước khi stream kết thúc, không bị release hai lần, không mất permit khi request bị hủy trong hàng chờ.

### Bài D — Hai instance và lease expiry

Cho Pod A lấy lease token 41, xử lý model rất lâu; lease hết hạn và Pod B lấy token 42. B commit trước, A commit sau.

**Tiêu chí đạt:** mô tả vì sao lock hết hạn chưa đủ an toàn, đề xuất fencing tại nơi ghi và chỉ ra điểm hạn chế của `ChatMemoryRepository.saveAll`.

### Bài E — Idempotency và xóa

Gửi hai lần cùng `requestId` cho một lượt, đồng thời bắt đầu DELETE. Yêu cầu service không gọi model hai lần cho cùng attempt và không ghi trở lại khi conversation đã chuyển `DELETING`.

**Tiêu chí đạt:** trạng thái attempt/DELETE không mâu thuẫn; các công cụ có side effect được bảo vệ riêng.

### Bài F — Session Memory và optimistic concurrency

Dùng `SessionRepository` hoặc fake API tương đương. Hai worker cùng đọc version 10 rồi gọi `appendEvents(..., 10)`. Một worker thành công, worker còn lại nhận false.

**Tiêu chí đạt:** giải thích sự khác nhau giữa “đã phát hiện version conflict” và “đã làm cho mô hình B nhìn thấy câu trả lời A trước khi sinh”.

### Câu hỏi tự kiểm tra

1. Vì sao `saveAll` có thể gây lost update trong hai request cùng conversation ID?
2. Đặt khóa quanh riêng `saveAll` đã đủ chưa? Vì sao?
3. Khóa theo từng hội thoại khác khóa toàn bộ ứng dụng ở điểm nào?
4. Vì sao `ReentrantLock` cục bộ không bảo vệ hai instance?
5. Striped locks có thể khiến hai conversation khác nhau chờ nhau không?
6. Vì sao không dùng `finally { lock.unlock(); }` quanh method **trả Flux**?
7. `Flux.usingWhen` hỗ trợ quản lý permit theo những tín hiệu nào?
8. Distributed lease có thể hết hạn trong khi model vẫn đang xử lý không?
9. `ChatMemoryRepository.saveAll` có hỗ trợ fencing token hoặc expectedVersion trong chữ ký không?
10. Vì sao optimistic version check khi commit chưa chắc giải quyết stale LLM response?
11. `SessionRepository.appendEvents(..., expectedVersion)` cung cấp bảo đảm gì?
12. Tại sao retry sau lỗi mạng có thể làm tool gọi hai lần?
13. `DELETE` cần phối hợp với stream đang chạy như thế nào?
14. Vì sao kiểm tra ownership phải có trước khi queue/Memory Advisor xử lý?
15. Bộ nhớ ngữ nghĩa từ Vector Store thường có loại nhất quán nào khác nguồn chính?
16. Những metric nào giúp thấy lock quá rộng hoặc queue quá dài?

## 21. Tổng kết

Để bảo toàn lịch sử hội thoại khi nhiều request tới đồng thời, hãy coi **mỗi conversation ID là một đơn vị điều phối**. Trong API ChatMemory truyền thống, `ChatMemoryRepository.saveAll(...)` **ghi thay thế toàn bộ danh sách**, nên hai request cùng đọc lịch sử cũ có thể ghi đè nhau. Vì vậy, cần bảo vệ **trọn chu kỳ Memory Advisor đọc → model/tool xử lý → memory cập nhật**, không chỉ lệnh lưu cuối.

Với **một JVM**, có thể dùng `ReentrantLock` theo key hoặc striped locks. Với **streaming**, quyền xử lý phải kéo dài theo subscription đến khi complete/error/cancel, không mở khóa ngay sau khi trả `Flux`. Với **nhiều instance**, dùng queue/ownership phân tán, lock registry hoặc optimistic version kết hợp fencing khi cần, đồng thời bảo vệ DELETE và retry bằng attempt ID/idempotency.

Trên **Spring AI 2.1+**, Session Memory mang lại event log append-only và `appendEvents(..., expectedVersion)` để phát hiện xung đột phiên bản, nhưng không tự làm các lượt model sinh song song trở thành một cuộc hội thoại đúng thứ tự. Trong mọi kiến trúc, cần kiểm tra quyền trước khi đọc lịch sử, bảo vệ dữ liệu cá nhân, đo latency/chi phí, và xác định rõ tính nhất quán giữa ChatMemory, transcript, summary và Vector Store.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, repository, conversation ID và trạng thái deprecated.
- [Spring AI Java API — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/2.1.0-SNAPSHOT/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): contract `saveAll` thay thế danh sách theo conversation ID.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, session view và giới hạn hội thoại.
- [Spring AI Java API — SessionRepository](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionRepository.html): `getEventVersion`, `appendEvents(expectedVersion)` và event ID idempotency.
- [Spring AI Reference — Session Memory Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): optimistic concurrency khi ghi state events.
- [Spring Integration — Distributed Locks](https://docs.spring.io/spring-integration/reference/distributed-locks.html): `LockRegistry`, JDBC/Redis/ZooKeeper và lease.
- [Spring Integration — Redis Lock Registry](https://docs.spring.io/spring-integration/reference/redis.html): Redis distributed lock, thời hạn và renewal.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): memory advisor, streaming và conversation ID.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `Flux.usingWhen`, lifecycle và cancel.

