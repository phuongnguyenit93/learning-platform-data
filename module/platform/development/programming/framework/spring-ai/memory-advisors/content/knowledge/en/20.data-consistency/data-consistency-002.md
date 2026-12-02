# Mất cập nhật khi nhiều yêu cầu cùng ghi một conversationId

## 1. Bài toán: mỗi request đều thành công nhưng lịch sử vẫn thiếu

Một ứng dụng Spring AI phục vụ người dùng qua nhiều tab hoặc nhiều HTTP request có thể nhận hai câu hỏi **cùng lúc** cho cùng một cuộc hội thoại. Cả hai lời gọi mô hình đều trả câu trả lời hợp lý, không có exception, nhưng khi đọc `ChatMemory` sau đó, hệ thống chỉ còn lưu một trong hai lượt.

Đây là hiện tượng **lost update (mất cập nhật)**: hai tác vụ cùng dựa trên một trạng thái cũ, rồi tác vụ ghi sau **thay thế** phần cập nhật của tác vụ ghi trước. Với API `ChatMemoryRepository` cũ, rủi ro đặc biệt rõ vì thao tác `saveAll(conversationId, messages)` **thay toàn bộ danh sách message** của conversation, không phải một câu lệnh append có kiểm tra phiên bản.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chương **Nhất quán dữ liệu**, bài học này hướng dẫn nhận diện, tái hiện và xử lý lost update khi dùng `ChatClient`, `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và các Memory Advisor.

Sau bài học, bạn có thể:

1. Giải thích chính xác lịch trình hai request gây mất cập nhật, phân biệt nó với **đọc dữ liệu cũ**, **đảo thứ tự lượt**, **ghi trùng** và **trộn lịch sử người dùng**.
2. Chỉ ra giới hạn của `ConcurrentHashMap`, transaction cho từng lần `saveAll` và một repository dùng chung giữa nhiều pod.
3. Tạo test JUnit xác định bằng `CyclicBarrier`, không dựa vào việc “gửi hai request thật nhanh” rồi hy vọng xảy ra lỗi.
4. Dùng một cơ chế tuần tự hóa theo conversation trong **một JVM** và biết rõ vì sao nó chưa giải quyết bài toán **nhiều instance**.
5. So sánh hàng đợi theo conversation, lease/lock phân tán và **optimistic concurrency** có version/CAS.
6. Thiết kế retry, idempotency và commit semantics phù hợp với streaming, tool calling và lỗi provider.
7. Hiểu khả năng của **Session Memory 2.1.0+** và điều gì vẫn cần điều phối dù đã chuyển sang event log.

**Lưu ý phiên bản:** Phần code chính dùng `ChatMemory`/`MessageWindowChatMemory` trên Spring AI **1.1.x/2.0.x**. Từ **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` bị đánh dấu *deprecated*, dự kiến loại bỏ ở **3.0.0**; dự án mới nên cân nhắc **Session Memory**. Những ví dụ điều phối request là giải pháp ở tầng ứng dụng, **không phải** API khóa conversation có sẵn trong Spring AI.

## 2. Tại sao `ChatMemoryRepository` dễ gặp lost update?

`ChatMemoryRepository` có các thao tác đọc, lưu snapshot và xóa:

```java
List<Message> before =
        repository.findByConversationId(conversationId);

repository.saveAll(conversationId, newSnapshot);

repository.deleteByConversationId(conversationId);
```

Theo hợp đồng của API cũ, `saveAll` **replaces all existing messages** của ID bằng danh sách mới. Phần chính sách `MessageWindowChatMemory` sử dụng luồng logic:

```java
// MÃ GIẢ để diễn giải luồng, không phải source copy nguyên văn.
void add(String conversationId, List<Message> newMessages) {
    List<Message> before =
            repository.findByConversationId(conversationId);

    List<Message> next =
            processAndTrimWindow(before, newMessages);

    repository.saveAll(conversationId, next);
}
```

`processAndTrimWindow(...)` là hàm **minh họa** cho việc thêm message và cắt theo chính sách cửa sổ; nó không phải phương thức public để gọi trực tiếp. Trong Spring AI 2.1.0, mã nguồn `MessageWindowChatMemory.add` thực hiện rõ ba bước **`findByConversationId → process → saveAll`**. Đây là một chuỗi **read–modify–write**, không phải một thao tác cập nhật nguyên tử đã kiểm soát phiên bản.

Một repository có thể bảo đảm từng lần `findByConversationId` hoặc `saveAll` hoạt động tốt nhưng **không bảo đảm toàn bộ ba bước được cách ly khỏi một request khác**.

### Có bao nhiêu “đơn vị” trong một cuộc hội thoại?

| Thuật ngữ | Phạm vi | Tác dụng |
| --- | --- | --- |
| `conversationId` | Khóa logic của một conversation | Xác định danh sách message được đọc/ghi |
| `Message` | Một user, assistant, system hoặc tool message | Phần tử mà memory window đếm và xử lý |
| **Turn** | Một lượt hỏi–đáp của người dùng, có thể có nhiều vòng tool | Đơn vị nghiệp vụ nên giữ thứ tự và ranh giới |
| **Model round** | Một lần gọi model trong một turn | Có thể xảy ra nhiều lần nếu dùng tool |
| **Snapshot** | Danh sách message hiện được repository lưu cho ID | Bản bị `saveAll` thay thế |
| **Version** | Số phiên bản do ứng dụng/backend quản lý nếu có | Dùng phát hiện snapshot đã đổi sau khi đọc |

`maxMessages(12)` là giới hạn **số message**, không phải mười hai lượt hoặc mười hai token. Khi cửa sổ đầy, chính sách có thể cắt các lượt cũ; việc mất message do **window eviction có chủ ý** khác hoàn toàn với mất lượt **vì race**.

## 3. Lịch trình lỗi: hai request đọc cùng một snapshot

Giả sử cùng ID `conversation-42` có lịch sử:

```text
S0 = [U0: "Tôi học Spring AI",
      A0: "Mình sẽ giải thích từng bước"]
```

Hai tab cùng gửi:

- **R1:** `U1` = “Ví dụ về MessageWindowChatMemory?”
- **R2:** `U2` = “Giải thích về VectorStoreChatMemoryAdvisor?”

Mỗi request gọi mô hình, nhận tương ứng `A1` và `A2` rồi muốn giữ lại cả lịch sử mới. Nếu cả hai cùng nhìn thấy `S0`, chuỗi thực thi có thể như sau:

| Thời điểm | Request R1 | Request R2 | Repository thực tế |
| --- | --- | --- | --- |
| T0 | — | — | `S0 = [U0, A0]` |
| T1 | Đọc `S0` | — | `S0` |
| T2 | — | Đọc `S0` | `S0` |
| T3 | Dựng `S1 = S0 + [U1,A1]` | — | `S0` |
| T4 | — | Dựng `S2 = S0 + [U2,A2]` | `S0` |
| T5 | `saveAll(S1)` thành công | — | `[U0,A0,U1,A1]` |
| T6 | — | `saveAll(S2)` thành công | **`[U0,A0,U2,A2]`** |

**Kết quả:** R1 đã trả thành công nhưng `U1/A1` **không còn trong repository**. Nếu thứ tự hai lệnh ghi đảo lại, `U2/A2` có thể bị mất. Lỗi này gọi là **last writer wins** ở mức snapshot.

```mermaid
sequenceDiagram
    participant R1 as HTTP Request R1
    participant R2 as HTTP Request R2
    participant M as MessageWindowChatMemory
    participant DB as ChatMemoryRepository
    R1->>M: add(ID, [U1, A1])
    M->>DB: findByConversationId(ID)
    DB-->>M: S0
    Note over R1,DB: R1 giữ bản S0
    R2->>M: add(ID, [U2, A2])
    M->>DB: findByConversationId(ID)
    DB-->>M: S0
    R1->>DB: saveAll(ID, S0+[U1,A1])
    Note right of DB: Kho tạm có R1
    R2->>DB: saveAll(ID, S0+[U2,A2])
    Note right of DB: R1 bị ghi đè
```

Sơ đồ diễn giải **hai thao tác `add` đơn lẻ**. Với `MessageChatMemoryAdvisor`, thời điểm thêm user/assistant cụ thể còn phụ thuộc adapter/đường `.call()` hoặc `.stream()`, phiên bản và tool loop. Nhưng mất cập nhật vẫn có thể xảy ra khi **bất kỳ hai thao tác sửa snapshot cùng ID** đọc chung một phiên bản rồi ghi bản mới.

### Vì sao lỗi này nghiêm trọng hơn “model quên”?

- Ứng dụng có thể vẫn trả HTTP 200 và text hoàn chỉnh cho cả R1 lẫn R2.
- Một lượt chỉ tồn tại trong log hoặc UI client, không còn trong memory của lượt kế tiếp.
- Mô hình ở R2 có thể **đã không nhìn thấy R1**, nên dù ghi đủ cả hai theo cách nào đó, thứ tự nhân quả trong hội thoại vẫn chưa chắc đúng.
- Nếu tool đã thực thi side effect, “mất memory” không có nghĩa thao tác ngoài hệ thống được hoàn tác.
- Khi cần kiểm toán, một `MessageWindowChatMemory` có giới hạn cửa sổ không phải transcript nguồn đầy đủ; bản bị ghi đè có thể không thể tái dựng.

## 4. Phân biệt lost update với những lỗi liên quan

| Hiện tượng | Dấu hiệu | Nguyên nhân / cách kiểm tra |
| --- | --- | --- |
| **Lost update** | R1/R2 thành công nhưng repository cuối chỉ có một lượt | Hai nhánh cùng đọc snapshot cũ và `saveAll` thay thế nhau |
| **Stale read** | R2 trả lời mà không biết R1 dù R1 sắp hoàn tất | R2 đã dựng prompt trước khi R1 commit; không cần có mất message |
| **Out-of-order turns** | Câu trả lời cho U2 xuất hiện trước U1 dù UI gửi ngược | Scheduler/LLM latency khác nhau; cần thứ tự nghiệp vụ |
| **Duplicate turn** | Cùng một request xuất hiện hai lần | HTTP retry, queue at-least-once, thiếu idempotency |
| **Truncated window** | Lượt rất cũ không còn do `maxMessages` | Eviction **theo chính sách**; không nhất thiết là bug |
| **Conversation mixing** | Message của user A xuất hiện trong B | ID dùng chung, thiếu kiểm tra quyền/tenant, mutable singleton state |
| **Write failure / partial turn** | Thiếu assistant hoặc có status lỗi | Provider/DB/stream cancel, ghi chưa hoàn tất hoặc lỗi rollback |

Không kết luận “lost update” nếu chỉ thấy một message cũ biến mất do `maxMessages`. Hãy tái hiện trong cửa sổ **đủ lớn**, lưu request IDs và kiểm tra snapshot bị ghi thay **mặc dù chưa chạm giới hạn cửa sổ**.

## 5. Tại sao repository thread-safe vẫn chưa đủ?

### 5.1. `ConcurrentHashMap` không làm `add` trở thành transaction

`InMemoryChatMemoryRepository` của Spring AI dùng `ConcurrentHashMap`. Bản đồ đó hỗ trợ những thao tác truy cập đồng thời trên cấu trúc của nó, nhưng `MessageWindowChatMemory.add` **không** tự động gộp cả chuỗi đọc–xử lý–ghi vào một thao tác nguyên tử như `compute` có kiểm soát theo khóa.

```text
Thread-safe map:
  get(key)       => an toàn ở mức thao tác
  put(key, list) => an toàn ở mức thao tác

KHÔNG đồng nghĩa:
  get(key) + process(list) + put(key, result)
  là một transaction chống lost update.
```

Tương tự, chỉ đổi biến lưu `conversationId` thành `volatile` hoặc `AtomicReference` **không giải quyết** lost update. Thứ cần đồng bộ là **toàn bộ lượt xử lý liên quan đến cùng conversation**, không phải khả năng đọc/ghi một biến.

### 5.2. JDBC có transaction cho `saveAll` vẫn có thể mất lượt

Giả sử `JdbcChatMemoryRepository.saveAll` thực hiện xóa/ghi danh sách trong một transaction. Điều đó bảo vệ tính nguyên vẹn của **một lần ghi snapshot**, nhưng hai lời gọi vẫn có thể cùng đọc `S0` trước đó rồi tuần tự ghi `S1` và `S2`.

Một transaction **chỉ bọc `saveAll`** không giữ được bất biến `S2` phải bao gồm lượt đã được commit ở `S1`. Muốn bảo đảm điều này cần **transaction/lock ở mức conversation bao phủ quyết định đọc–sửa–ghi**, hoặc **CAS có version** để từ chối ghi trên snapshot đã lỗi thời.

Với một lượt gọi LLM kéo dài vài giây, **không khuyến nghị giữ transaction DB hoặc row lock suốt thời gian chờ mạng** chỉ để đảm bảo thứ tự. Nó có thể chiếm connection, tăng lock time và tạo bottleneck; xem phương án queue/lease/version ở các mục sau.

### 5.3. Cùng database giữa nhiều pod không giải quyết ordering

```mermaid
flowchart LR
    U["User mở hai tab"] --> LB["Load balancer"]
    LB --> P1["Pod A: ChatClient + MemoryAdvisor"]
    LB --> P2["Pod B: ChatClient + MemoryAdvisor"]
    P1 --> DB[("Shared JDBC/Redis Repository")]
    P2 --> DB
```

Hai pod cùng trỏ tới một repository dùng chung giúp **đọc được dữ liệu qua restart/chuyển pod**, nhưng không tự tạo cơ chế “một turn mỗi conversation tại một thời điểm”. Một `synchronized` hoặc `ReentrantLock` trong pod A cũng **không khóa pod B**.

## 6. Cấu hình Spring AI để quan sát tình huống thật

Giữ đúng một `ChatMemory` và một `ChatClient` dùng chung cấu hình, truyền ID **theo từng request**:

```java
package com.example.consistency;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem(
                        "Bạn là trợ lý học Spring AI. Trả lời rõ ràng.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Với starter memory phù hợp, Spring AI có thể tự cấu hình repository in-memory hoặc repository riêng được khai báo. **Không tạo hai bean cùng chức năng** rồi không biết `ChatClient` đang dùng bean nào. `ChatClient.Builder` được Spring AI cấu hình bởi starter ChatModel tương ứng; việc dùng một client chung không phải nguồn gốc của lost update, **trùng `conversationId` có các lượt chạy song song mới là điểm cần kiểm soát**.

Service minh họa:

```java
package com.example.consistency;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class UnsafeConcurrentChatService {

    private final ChatClient client;

    public UnsafeConcurrentChatService(ChatClient client) {
        this.client = client;
    }

    public String ask(String memoryKey, String question) {
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, memoryKey))
                .call()
                .content();
    }
}
```

Ở đây `memoryKey` **phải** do server tra cứu sau khi kiểm tra user/tenant sở hữu conversation. Ví dụ chỉ nêu luồng memory, **chưa triển khai xác thực HTTP**. Nếu R1 và R2 cùng gọi `ask(key, ...)`, service này **không có cơ chế serialization** để tránh tranh chấp snapshot.

## 7. Tái hiện lost update bằng một bài kiểm thử xác định

Kiểm thử “chạy hai thread cùng lúc” thường không ổn định: nhiều lần scheduler thực hiện tuần tự nên không thấy lỗi. Để **chứng minh** đúng bản chất lost update mà không gọi LLM, dùng một repository bọc ngoài repository in-memory. Nó buộc **hai thao tác đọc đầu tiên** lấy được cùng snapshot rồi cùng tiếp tục.

### 7.1. Repository test chặn sau khi đọc snapshot

```java
package com.example.consistency;

import java.util.List;
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

final class TwoReadersBarrierRepository implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate =
            new InMemoryChatMemoryRepository();

    private final CyclicBarrier bothHaveRead = new CyclicBarrier(2);
    private final AtomicInteger reads = new AtomicInteger();

    void seed(String id, List<Message> messages) {
        // Bypass barrier khi chuẩn bị fixture.
        delegate.saveAll(id, messages);
    }

    @Override
    public List<Message> findByConversationId(String id) {
        List<Message> snapshot = delegate.findByConversationId(id);

        // Buộc hai caller đầu tiên đều đã đọc snapshot
        // trước khi một trong hai được phép ghi.
        if (reads.incrementAndGet() <= 2) {
            try {
                bothHaveRead.await(5, TimeUnit.SECONDS);
            }
            catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new AssertionError("Test bị gián đoạn", e);
            }
            catch (BrokenBarrierException | TimeoutException e) {
                throw new AssertionError("Không đủ hai reader", e);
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

`TwoReadersBarrierRepository` là một **test double**, **không dùng trong production**. Nó chủ động chặn sau khi cả hai thread đã đọc snapshot, khiến lịch trình “hai người cùng đọc `S0`” có thể lặp lại.

### 7.2. JUnit chứng minh một trong hai lượt bị ghi đè

```java
package com.example.consistency;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

class LostUpdateReproductionTest {

    @Test
    void concurrentAddCanLoseOneTurn() throws Exception {
        var repository = new TwoReadersBarrierRepository();
        String id = "race-" + UUID.randomUUID();

        repository.seed(id, List.of(
                new UserMessage("U0"),
                new AssistantMessage("A0")));

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<?> r1 = pool.submit(() -> memory.add(id, List.of(
                    new UserMessage("U1"),
                    new AssistantMessage("A1"))));

            Future<?> r2 = pool.submit(() -> memory.add(id, List.of(
                    new UserMessage("U2"),
                    new AssistantMessage("A2"))));

            r1.get(10, TimeUnit.SECONDS);
            r2.get(10, TimeUnit.SECONDS);

            var stored = repository.findByConversationId(id);

            // Nếu cả hai lượt đều còn: 2 + 2 + 2 = 6 message.
            // Với hai snapshot ghi đè nhau: chỉ 2 + 2 = 4.
            assertEquals(4, stored.size());

            String lastUser = stored.get(2).getText();
            assertTrue(List.of("U1", "U2").contains(lastUser));
        }
        finally {
            pool.shutdownNow();
            repository.deleteByConversationId(id);
        }
    }
}
```

Đây là một **negative test được thiết kế để bộc lộ race**, không phải một contract mong muốn của sản phẩm. `maxMessages(20)` đủ lớn để không cắt bất kỳ lượt nào trong ví dụ. Hai `Future` đều hoàn thành; snapshot cuối chỉ có **bốn** message, thay vì sáu. Bản nào thắng phụ thuộc thứ tự ghi, vì vậy test **không** gán cứng R1 hay R2 là lượt mất.

Lợi ích của `CyclicBarrier` là mô phỏng **đúng điểm cạnh tranh ở repository** mà không cần phụ thuộc độ trễ mô hình hoặc mạng. Để xác nhận biện pháp khắc phục, hãy thêm một **positive test**: hai lượt được điều phối tuần tự, snapshot cuối có **sáu** message và thứ tự phù hợp với thứ tự được nhận xử lý.

### Điều bài test chưa chứng minh

- Không đại diện cho mọi cách `MessageChatMemoryAdvisor` xử lý user/assistant ở từng phiên bản.
- Không kiểm tra được deadlock, lease hết hạn hoặc lock xuyên hai pod.
- Không tự kiểm chứng độ bền khi restart hoặc lỗi DB commit.
- Không cho thấy model của R2 có thấy câu trả lời R1 hay chưa.
- Không bảo đảm tính an toàn của các tool có side effect.

Vì vậy hãy giữ **unit test tái hiện race** riêng với **integration test đầy đủ** của API trong production.

## 8. Giải pháp mức một JVM: tuần tự hóa theo conversation

Nếu ứng dụng chỉ chạy **một instance**, cách trực quan nhất là yêu cầu mọi lời gọi liên quan đến cùng conversation phải **chờ nhau**. Nhưng không nên dùng **một lock toàn cục** khiến user A chờ user B.

Một lớp quản lý nhiều lock theo **stripe** có số lượng cố định:

```java
package com.example.consistency;

import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;

public final class LocalConversationGate {

    private final ReentrantLock[] stripes;

    public LocalConversationGate(int stripeCount) {
        if (stripeCount < 1) {
            throw new IllegalArgumentException("stripeCount phải dương");
        }
        stripes = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripes.length; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    public <T> T execute(String memoryKey, Supplier<T> action) {
        if (memoryKey == null || memoryKey.isBlank()) {
            throw new IllegalArgumentException("Thiếu memoryKey");
        }
        int index = Math.floorMod(memoryKey.hashCode(), stripes.length);
        ReentrantLock lock = stripes[index];
        lock.lock();
        try {
            return action.get();
        }
        finally {
            lock.unlock();
        }
    }
}
```

Sử dụng **một instance duy nhất** của gate dưới dạng bean:

```java
@Bean
LocalConversationGate conversationGate() {
    return new LocalConversationGate(256);
}
```

Và trong service xử lý lời gọi đồng bộ:

```java
public String ask(String authorizedMemoryKey, String question) {
    return conversationGate.execute(authorizedMemoryKey, () ->
            chatClient.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID,
                            authorizedMemoryKey))
                    .call()
                    .content());
}
```

Các biến `conversationGate` và `chatClient` là dependency inject vào service. `authorizedMemoryKey` phải được tra từ mapping conversation **sau khi xác thực user/tenant**.

Ở cách này, lock được giữ trong lúc:

1. Memory Advisor đọc history hiện tại.
2. Model sinh phản hồi, có thể gọi tool hoặc chờ provider.
3. Memory Advisor xử lý việc ghi lại lượt sau phản hồi.

Khi R2 cùng khóa đến sau R1, R2 chỉ được bắt đầu **sau khi R1 ra khỏi gate**. Nhờ đó R2 thấy history mà R1 vừa ghi khi lời gọi hoàn tất bình thường.

### Vì sao chọn stripes thay vì `ConcurrentHashMap<String, ReentrantLock>`?

Tạo một lock mới cho mỗi conversation có thể làm map lớn vô hạn nếu không có chính sách vòng đời. Nguy hiểm hơn, xóa lock khỏi map ngay sau `unlock()` có thể khiến hai thread đang chờ và một thread mới **dùng hai lock khác nhau cho cùng ID**.

`LocalConversationGate` dùng **256 lock cố định** nên không có vấn đề rò rỉ một lock mỗi ID. Nhược điểm là **hai ID khác nhau nhưng có cùng hash stripe sẽ bị tuần tự hóa không cần thiết**; đó là trade-off an toàn/dung lượng bộ nhớ, không phải bằng chứng chúng là cùng conversation.

**Giới hạn:** giải pháp chỉ chạy trong **một JVM** và dành cho luồng đồng bộ `.call()`. Không dùng `synchronized` hoặc `ReentrantLock` theo cách chặn event loop của WebFlux; streaming trả `Flux` ngay nên một khóa bao quanh thao tác **tạo Flux** không bảo vệ được vòng đời subscription đến lúc ghi memory. Với reactive hoặc nhiều instance, dùng một hàng đợi/lease được quản lý riêng.

## 9. Nhiều pod: cần điều phối có phạm vi toàn hệ thống

Khi một người dùng có thể gửi hai request cùng `conversationId` tới hai pod khác nhau, tất cả pod phải thống nhất **ai được xử lý lượt kế tiếp**.

```mermaid
flowchart TD
    A["Request R1 / memoryKey=X"] --> Q["Queue / coordinator phân vùng theo X"]
    B["Request R2 / memoryKey=X"] --> Q
    C["Request R3 / memoryKey=Y"] --> Q
    Q --> W1["Worker: xử lý lần lượt X"]
    Q --> W2["Worker: xử lý Y độc lập"]
    W1 --> DB[("Shared memory / session repository")]
    W2 --> DB
```

Các phương án thường gặp:

| Phương án | Phạm vi và lợi ích | Rủi ro phải xử lý |
| --- | --- | --- |
| **Queue partition theo memoryKey** | Mọi lượt cùng key đi vào một chuỗi có thứ tự; người dùng khác có thể song song | Retry/at-least-once, dead-letter, thứ tự trong partition, backpressure, idempotency |
| **Distributed lease/lock** | Một pod giữ quyền xử lý key trong thời hạn lease | Lease hết hạn khi LLM còn chạy, clock skew, crash, stale owner, cần **fencing token** |
| **Single-flight theo phiên ở gateway/router** | Dễ triển khai với sticky session hoặc một owner | Sticky session chỉ là routing; failover và scale vẫn cần quy tắc ownership |
| **Optimistic version/CAS** | Không cần giữ lock lâu khi gọi model, phát hiện conflict ở commit | Phải biết làm gì khi có conflict; câu trả lời đã sinh từ prompt cũ có thể phải sinh lại |
| **Session event log** | Không ghi đè snapshot, giữ lịch sử sự kiện | **Không tự bảo đảm** một user turn được xử lý tuần tự hoặc model không dùng stale context |

### Vì sao không giữ database transaction quanh cả LLM call?

```text
BEGIN TRANSACTION
SELECT ... FOR UPDATE
CALL EXTERNAL LLM (có thể vài giây hoặc lâu hơn)
DELETE + INSERT snapshot
COMMIT
```

Cách này có thể giữ row lock và connection trong thời gian chờ mạng, khiến những request khác tranh chấp, khó timeout và kéo dài transaction. Nếu dùng, phải có lý do, giới hạn thời gian chặt và cân nhắc mức tải. Thông thường nên **tách thời gian sinh câu trả lời khỏi transaction ngắn của lưu trữ**, điều phối trước bằng queue/lease hoặc kiểm tra version khi commit.

### Fencing token cho distributed lease

Một lock có TTL chỉ bảo đảm chủ sở hữu tạm thời. Nếu worker A giữ lease nhưng bị pause lâu hơn TTL, worker B có thể lấy lease mới và xử lý lượt khác. Khi A tỉnh lại, nó vẫn có thể ghi **một snapshot đã lỗi thời**, trừ khi backend từ chối.

Vì vậy cần **fencing token tăng đơn điệu** hoặc một phiên bản/generation kiểm tra **tại thời điểm ghi**; token cũ không được phép ghi sau token mới. Không coi Redis `SET NX EX` hay một khóa hết hạn là giải pháp toàn diện khi có yêu cầu nhất quán nghiêm ngặt.

## 10. Optimistic concurrency: phiên bản hóa snapshot

`ChatMemoryRepository` chuẩn của API cũ có `findByConversationId` và `saveAll`, **không có tham số `expectedVersion` hay CAS**. Để dùng optimistic locking, cần một **repository/điều phối tùy chỉnh** hoặc một tầng dữ liệu nghiệp vụ bổ sung, chứ không thể chỉ thêm `@Transactional` vào chỗ gọi `ChatClient` rồi mặc nhiên có CAS.

Ví dụ schema PostgreSQL **do ứng dụng tự thiết kế**:

```sql
CREATE TABLE conversation_snapshot (
    memory_key VARCHAR(128) PRIMARY KEY,
    version BIGINT NOT NULL DEFAULT 0,
    messages_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Khi hai request đọc cùng `version=8`, chỉ một request được quyền nâng lên `9`:

```sql
UPDATE conversation_snapshot
   SET messages_json = :next_snapshot,
       version = version + 1,
       updated_at = CURRENT_TIMESTAMP
 WHERE memory_key = :memory_key
   AND version = :expected_version;
```

Kiểm tra **affected rows**:

- `1`: commit snapshot mới thành công, version đã tăng.
- `0`: conversation không tồn tại **hoặc** version đã đổi; cần kiểm tra nguyên nhân và xử lý conflict. Không báo thành công nếu dữ liệu chưa được ghi.

Đối với conversation mới, cần tạo hàng bằng một thao tác `INSERT ... ON CONFLICT ...` phù hợp trước khi dùng CAS; không giả định UPDATE tự thêm row. Bảo đảm câu UPDATE, phiên bản và dữ liệu message nằm trong cùng transaction phù hợp.

### Không “retry save” mù quáng

Kịch bản:

1. R1 và R2 cùng đọc version 8.
2. R1 gọi model, commit version 9.
3. R2 đã gọi model **trên history version 8**, sau đó CAS thất bại.

Nếu R2 chỉ đọc version 9 rồi **chèn đáp án cũ vào snapshot mới**, lịch sử có thể chứa cả hai lượt nhưng **A2 không được tạo với thông tin về R1**. Lúc đó bạn đã tránh mất message nhưng **chưa giải quyết tính nhất quán ngữ nghĩa**.

Các chính sách hợp lệ cần chọn trước:

- **Từ chối conflict:** Trả HTTP 409 hoặc trạng thái “conversation đã thay đổi”; client gửi lại sau khi lấy lượt mới.
- **Sinh lại trên history mới:** Đọc version mới, dựng lại prompt, gọi lại model rồi CAS lần nữa, với số lần thử được giới hạn.
- **Tuần tự hóa ngay từ đầu:** Đẩy R2 vào queue; R2 chỉ bắt đầu sau khi R1 commit, phù hợp nhất khi cần hội thoại có thứ tự.

Nếu R2 đã gọi tool có side effect, **không tự động gọi lại tool** chỉ để rerun LLM. Tool phải có idempotency key, thông tin trạng thái và chính sách bù trừ/không lặp lại phù hợp.

## 11. Session Memory 2.1.0+: append-only log giúp gì và không giúp gì?

Spring AI 2.1.0 giới thiệu **Session Memory** để thay dần `ChatMemory`. Một session lưu những `SessionEvent` trong **log append-only**, rồi dựng **active view** dùng cho prompt. Việc compaction/giới hạn context không cần thay thế hoặc xóa log sự kiện gốc.

So sánh:

| Khía cạnh | Chat Memory cũ | Session Memory 2.1.0+ |
| --- | --- | --- |
| Hình thức ghi | `saveAll` thay **snapshot** message cho một ID | **Append event** vào log của session |
| Cửa sổ | `MessageWindowChatMemory` cắt message trực tiếp trong snapshot | Active view / compaction là phép chiếu trên event log |
| Tool transcript | Tùy advisor order và repository, một số backend cũ lọc tool messages | Session events được thiết kế giữ thông tin các vòng/tool |
| Version/CAS | SPI `ChatMemoryRepository` không có `expectedVersion` | `SessionRepository.appendEvents(id, events, expectedVersion)` có CAS cho batch |
| Mất cập nhật kiểu snapshot | Có thể xảy ra khi hai writer cùng thay snapshot | **Không còn cùng cơ chế ghi đè snapshot** nếu append events đúng cách |
| Đảm bảo thứ tự user turn/đúng prompt | Không tự có | **Vẫn không tự có**: hai turn có thể chạy đồng thời và đọc view cũ |

Ví dụ tích hợp Session Memory:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = chatClient.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`chatModel`, `sessionService` và `authorizedSessionId` phải đến từ cấu hình/handler của ứng dụng. `spring-ai-starter-model-session-jdbc` có thể auto-configure `SessionService` trên DataSource phù hợp. Việc chuyển `JdbcChatMemoryRepository` sang `JdbcSessionRepository` **không tự di chuyển dữ liệu**, do hai schema và mô hình lưu trữ khác nhau.

### CAS trên session repository: công cụ kiểm soát trạng thái

Trong API `SessionRepository` 2.1.0, `appendEvents(sessionId, events, expectedVersion)` chỉ ghi **cả batch** khi version khớp; nếu không khớp, trả `false`. `getEventVersion(sessionId)` đọc version để làm cơ sở cho phép thử.

Mã minh họa cho **một sự kiện nghiệp vụ do ứng dụng tự định nghĩa**:

```java
import java.util.List;

import org.springframework.ai.session.EventType;
import org.springframework.ai.session.SessionEvent;
import org.springframework.ai.session.SessionRepository;

public boolean recordClaim(
        SessionRepository repository,
        String sessionId,
        String requestId) {

    long expected = repository.getEventVersion(sessionId);

    SessionEvent claim = SessionEvent.builder()
            .sessionId(sessionId)
            .type(EventType.of("APP.TURN_CLAIM"))
            .payload("requestId", requestId)
            .build();

    return repository.appendEvents(
            sessionId, List.of(claim), expected);
}
```

Đây là **một phép CAS đơn lẻ**, không phải triển khai đầy đủ mutex. Để dùng event claim như khóa logic, phải **đọc claim hiện hành**, quyết định nó có cho phép nhận việc mới không, rồi CAS trên version vừa đọc; cần retry có giới hạn, lease/ownership, xử lý worker chết, trạng thái hoàn tất và tính idempotent. Session phải tồn tại từ trước theo contract của repository.

Spring AI dùng version-checked append để bảo vệ những cập nhật như **compaction boundary** khi log thay đổi đồng thời; khả năng đó **không mặc định biến mọi ChatClient turn thành single-flight**. Nếu sản phẩm yêu cầu “lượt kế tiếp phải thấy toàn bộ lượt trước”, vẫn cần queue/lock/coordination ở tầng ứng dụng.

## 12. Retry, idempotency và lỗi sau khi đã trả lời

Một vấn đề khó hơn lost update là **hệ thống không biết chắc một request đã commit hay chưa** khi kết nối mạng bị đứt đúng thời điểm ghi.

### Ma trận lỗi theo vòng đời turn

| Thời điểm | Dấu hiệu | Hành động đúng |
| --- | --- | --- |
| Trước khi đọc memory | Chưa có lượt nào được bắt đầu | Có thể retry an toàn nếu đã kiểm tra quyền |
| Sau khi đọc, trước khi gọi LLM | Prompt snapshot có thể đã lỗi thời | Chờ queue hoặc kiểm tra lại version |
| Trong lúc gọi LLM | Timeout / stream error | Kiểm tra trạng thái turn, tránh giả định đã có assistant final |
| Sau khi model trả answer, trước khi ghi memory | Answer đã sinh nhưng memory chưa commit | Tránh trả “đã lưu” khi chưa xác nhận; xử lý bù/đặt trạng thái |
| Trong lúc `saveAll` / append event | Không rõ commit có xảy ra không | Đọc lại theo request/event ID trước khi retry để tránh ghi trùng |
| Sau commit, trước HTTP response | Client tưởng lỗi và gửi lại | Idempotency key phải trả kết quả cũ hoặc trạng thái đã commit |
| Tool đã thực thi, sau đó memory thất bại | Side effect tồn tại ngoài chat memory | Không gọi tool lại mù quáng; reconciliation/compensation riêng |

### Mẫu trạng thái turn ở tầng ứng dụng

Có thể thiết kế bảng/trạng thái riêng để theo dõi:

```text
requestId: "req-202"
conversationKey: "server-generated-memory-key"
status: PENDING -> RUNNING -> COMMITTED
                                  |
                           FAILED / CANCELLED
inputHash: SHA-256(canonical request payload)
resultRef: location of committed answer
versionRead: 8
versionCommitted: 9
```

`requestId` nên do server xác thực hoặc được kiểm tra chống giả mạo/replay; không coi client tự chọn một ID là đủ quyền truy cập conversation. Với queue at-least-once, bảng idempotency/unique key trên phạm vi `tenant + conversation + requestId` giúp tránh thực thi lặp. Phải giữ quyết định **xử lý lại, từ chối hay trả kết quả cũ** nhất quán với side effects.

**Không bảo đảm “exactly once” chỉ bằng một lần đọc memory.** Một turn có thể phải phối hợp model provider, tool API, memory store và HTTP response — các hệ thống này không chia sẻ transaction tự động. Thiết kế thực tế thường dùng **at-least-once delivery + idempotent processing + trạng thái commit có thể tra cứu**.

## 13. Streaming và tool calling làm phạm vi cạnh tranh phức tạp hơn

### 13.1. Reactive streaming không commit khi vừa tạo `Flux`

```java
Flux<String> chunks = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .stream()
        .content();
```

`.stream()` tạo một publisher; xử lý và các side effects của advisor thường bắt đầu khi có subscriber. Nếu service chỉ lock trong lúc **trả về đối tượng `Flux`**, lock có thể được mở **trước khi** request thực sự đọc memory hoặc lưu phản hồi.

Đối với WebFlux, cơ chế điều phối cần nắm quyền **từ lúc subscription bắt đầu đến khi turn đã commit/abort**, bao gồm `onComplete`, `onError` và `cancel`. Đừng dùng `ReentrantLock.lock()` để giữ một blocking lock xuyên event loop; cân nhắc reactive queue/actor theo conversation hoặc một coordinator bất đồng bộ.

Khi client đóng kết nối, một phần token có thể đã gửi đến UI nhưng `AssistantMessage` cuối **chưa được lưu**. Cần xác định rõ chính sách:

- Lưu bản trả lời hoàn chỉnh chỉ khi provider kết thúc thành công.
- Lưu trạng thái `PARTIAL/CANCELLED` vào event log riêng nếu cần audit.
- Trả lại kết quả commit cũ khi client retry với cùng request ID.
- Không để request sau coi những token đã stream nhưng chưa commit là lịch sử chắc chắn.

### 13.2. Tool side effects không bị rollback cùng memory

Trong Spring AI 2.0+, `ToolCallingAdvisor` có thể gọi lại model nhiều vòng. Khi memory advisor mặc định ở **ngoài tool loop**, thường chỉ có user/final assistant được ghi; tool request/response trung gian nằm trong history của vòng tool.

Nếu một tool tạo order hoặc gửi email rồi model/memory gặp lỗi, **không** thử lại toàn bộ turn như một phép ghi thuần túy. Cần idempotency key tại API của tool, kiểm tra trạng thái thực thi, giới hạn retry và bảo vệ quyền. Nếu memory cần giữ transcript công cụ đầy đủ, dùng repository phù hợp hoặc Session Memory 2.1.0+.

```mermaid
flowchart TD
    R["Nhận requestId đã xác thực"] --> Q{"Conversation có turn đang chạy?"}
    Q -->|Có| W["Xếp hàng hoặc trả conflict"]
    Q -->|Không| S["Đọc memory/version"]
    S --> L["Gọi LLM và tools có idempotency"]
    L --> C{"Commit hợp lệ?"}
    C -->|Có| OK["Đánh dấu COMMITTED / trả đáp án"]
    C -->|Không| X["Đọc lại trạng thái, xử lý conflict"]
    X --> W
```

## 14. Quyền riêng tư: trùng ID không chỉ gây race

`conversationId` là **khóa truy xuất dữ liệu**, không phải token phân quyền. Có hai tình huống khác nhau:

1. **Cùng user, cùng conversation, hai request chạy song song:** Có nguy cơ lost update, stale prompt và đảo thứ tự.
2. **Hai user khác nhau cùng dùng một ID hằng `"default"`:** Có nguy cơ **rò rỉ dữ liệu chéo người dùng** ngay cả khi request được xử lý tuần tự hoàn toàn.

Một hệ thống cần:

- Tạo **public conversation ID** khó đoán và một **memory key nội bộ** do server quản lý.
- Lưu mapping `tenantId + ownerSubject + publicConversationId → memoryKey` trong database có kiểm tra quyền.
- Dùng `memoryKey` đã được xác thực làm **cùng một khóa** cho gate/queue/repository. Nếu gate dựa vào public ID nhưng repository dùng một ID khác, hai request có thể lọt vào hai luồng điều phối khác nhau.
- Giữ quyền kiểm tra trong các endpoint đọc, ghi, reset, liệt kê và xóa memory; bộ nhớ không tự thực hiện ACL.
- Không log raw prompt, transcript, nội dung tool result hoặc tenant-specific document trong các metrics. Theo dõi bằng request ID và correlation ID đã được làm an toàn.

Nếu người dùng có thể tạo nhiều conversation, **khóa theo từng conversation**, không khóa toàn bộ user trừ khi yêu cầu nghiệp vụ cần như vậy.

## 15. Quan sát và kiểm thử nhất quán trong production

### 15.1. Những gì nên đo

| Metric / trace field | Giải thích | Cảnh báo vận hành |
| --- | --- | --- |
| `activeTurnsPerConversation` | Số lượt đồng thời cùng memory key | `> 1` khi policy quy định single-flight |
| `conversationQueueWaitMs` | Thời gian R2 chờ lượt trước | P95/P99 tăng kéo dài gây UX xấu |
| `memoryReadVersion` / `writeVersion` | Cơ sở phát hiện snapshot cũ (nếu app có version) | Version mismatch hoặc retry cao |
| `casConflictCount` | CAS thất bại do version đã thay đổi | Nhiều hơn baseline hoặc tăng sau scale |
| `memoryWriteFailures` | Thất bại commit | Có câu trả lời đã gửi nhưng chưa lưu |
| `duplicateRequestCount` | Idempotency trùng request ID | HTTP retry/queue redelivery |
| `abortedOrPartialTurns` | Lượt bị cancel/error | Lịch sử chỉ có phần đã commit |
| `lostTurnDetectionCount` | Đối chiếu request COMMITTED với event/message nguồn | Có chênh lệch đáng điều tra |
| `promptTokens` / `completionTokens` | Chi phí cho từng round model | Retry tạo thêm lượt model và tăng chi phí |

Không dùng `conversationId` thô làm **metrics label** vì cardinality cao và có thể làm lộ định danh. Khi debug cần truy vết conversation, đặt ID trong log bảo mật có retention và quyền truy cập thích hợp, không xuất nội dung người dùng.

### 15.2. Ma trận test bắt buộc

| Kịch bản | Cách tạo | Tiêu chí đạt |
| --- | --- | --- |
| Hai `add` cùng snapshot | `CyclicBarrier` như mục 7 | **Tái hiện lỗi** với implementation không điều phối; dùng làm regression target |
| Sửa bằng local gate | Hai request cùng ID và một JVM | Hai turn được lưu; request sau đọc được turn trước |
| Hai ID khác nhau | Gửi song song vào ID A/B | Cả hai độc lập; không lẫn message và không phải chờ nhau trừ collision stripe |
| Hai pod cùng ID | Load balancer rải A/B | Queue/lease/version hoạt động xuyên pod |
| Crash sau model, trước commit | Injection fault | Trạng thái pending/error không bị coi là COMMITTED |
| HTTP retry sau commit | Cùng request ID lần hai | Không nhân đôi turn hoặc tool side effect |
| CAS conflict | Cả hai đọc version 8 | Một commit thành công, nhánh còn lại được retry/reject có kiểm soát |
| Lease hết hạn giữa LLM | Worker A chậm, B nhận lease mới | Fencing từ chối A ghi snapshot cũ |
| Window cắt lịch sử | Vượt `maxMessages` theo lượt | Phân biệt eviction đúng chính sách với mất cập nhật |
| Streaming cancel | Hủy giữa `Flux` | Không báo assistant hoàn chỉnh khi chưa commit |
| Tool gọi API có side effect | Fault injection sau tool result | Retry không chạy lại tool sai ý muốn |
| Hai tenant trùng public ID | Tạo hai owner/tenant khác nhau | Mapping/ACL tách biệt; không đọc history của nhau |
| Restart / failover | Chuyển pod hoặc khởi động lại | Dữ liệu đã commit bền vững khi dùng backend bền |

### Positive test cho chính sách tuần tự hóa

Với gate đúng phạm vi, không dùng repository barrier test **ở bên trong lock** vì barrier đang yêu cầu hai reader **cùng đi qua `findByConversationId`** — trong khi một gate thành công **cố ý không cho điều đó xảy ra**.

Thay vào đó, dùng repository in-memory thông thường và hai request cùng key:

```java
// Mã kiểm thử minh họa:
// 1. Tạo LocalConversationGate và MessageWindowChatMemory với
//    repository thông thường.
// 2. Hai Future cùng gọi gate.execute(id, () ->
//        memory.add(id, List.of(user, assistant))).
// 3. Chờ cả hai Future hoàn tất.
// 4. Assert repository có đủ cả hai cặp user/assistant,
//    không phải chỉ cặp ghi sau.
// 5. Chạy thêm nhiều ID khác và đo khả năng song song.
```

Để kiểm chứng lớp `ChatClient` thật, dùng mock/scripted `ChatModel` nhằm điều khiển thời điểm model bắt đầu/kết thúc; đặt observer **sau memory advisor** để kiểm tra prompt của R2 đã chứa lịch sử R1. Không lấy việc model trả lời đúng một marker là bằng chứng duy nhất.

## 16. Quy trình xử lý sự cố lost update

Khi người dùng báo “Tôi vừa hỏi mà chatbot không nhớ”:

1. **Khoanh phạm vi:** Lấy server-side memory key/correlation ID (không yêu cầu người dùng gửi secret), xác định có hai request gần đồng thời không.
2. **Kiểm tra cửa sổ:** `maxMessages` đã cắt lượt cũ theo thiết kế hay snapshot vẫn đáng lẽ đủ chứa lượt?
3. **So trạng thái commit:** Hai HTTP 200 có tương ứng với hai memory commits hay không? Nếu không đo commit, đây là khoảng trống observability.
4. **Tìm dấu hai read cùng version:** Xem trace read/modify/save, timestamp hoặc custom version fields trong môi trường có kiểm soát.
5. **Kiểm tra nhiều pod:** Có thể một ID được xử lý đồng thời trên hai instance không?
6. **Kiểm tra tool và streaming:** Có cancel/timeout/returnDirect, hoặc tool side effect mà memory không lưu không?
7. **Không ghi lại lịch sử bằng phỏng đoán của LLM:** Nếu cần khôi phục, lấy từ event log/audit có nguồn; không tự “bù” message không có bằng chứng.
8. **Chặn tái diễn:** Bật queue/CAS và idempotency, thêm regression test gây interleaving xác định.
9. **Đo lại:** So `lostTurnDetectionCount`, queue latency, token cost và tốc độ xử lý để tránh sửa race nhưng tạo bottleneck quá lớn.

Đặc biệt, nếu repository là **InMemory** và ứng dụng restart, lịch sử biến mất là vấn đề **độ bền**, không cần có bất kỳ lost update nào. Nếu hai user bị lẫn câu nói, hãy kiểm tra **conversation ID và quyền** trước khi quy trách nhiệm cho concurrency.

## 17. Bài tập thực hành

### Bài 1 — Chứng minh race

Chạy `LostUpdateReproductionTest` trên `MessageWindowChatMemory.maxMessages(20)`. Giải thích tại sao cả hai `Future` đều hoàn tất mà chỉ còn một cặp mới; thay đổi thứ tự submit nhưng không khẳng định request nào luôn thắng.

### Bài 2 — Sửa trong một JVM

Tạo bean `LocalConversationGate(256)` và đưa **toàn bộ** lượt xử lý đồng bộ vào `execute(memoryKey, ...)`. Viết positive test cho cùng ID và test cho hai ID khác nhau. Giải thích vì sao một lock được tạo/xóa ngây thơ theo map có thể gây race phụ.

### Bài 3 — Thiết kế cho nhiều pod

Giả sử một ứng dụng có ba pod, dùng JDBC repository chung, một conversation nhận hai lượt trong 100 ms nhưng gọi LLM cần vài giây. Chọn **queue theo key** hoặc **lease kèm fencing token**; vẽ timeline xử lý khi một pod chết giữa lượt, và ghi chính xác khi nào request được coi là COMMITTED.

### Bài 4 — Version/CAS và stale prompt

Mô phỏng R1 và R2 cùng đọc version 8, R1 ghi version 9, R2 thất bại CAS. So sánh ba chính sách: 409, gọi lại model trên history mới và tuần tự hóa trước khi gọi model. Với một tool tạo side effect, xác định chính sách nào tránh gọi lại tool sai.

### Bài 5 — Session Memory và log sự kiện

Thử `SessionService` và `SessionRepository` của Spring AI 2.1.0. So sánh log append-only, active view và `appendEvents(expectedVersion)` với `ChatMemoryRepository.saveAll`. Chứng minh append-only tránh **ghi đè cả snapshot**, nhưng vẫn cần kiểm tra thứ tự xử lý những turn đồng thời.

## 18. Tổng kết và tài liệu tham khảo

**Lost update khi cùng `conversationId` là lỗi của chuỗi read–modify–write, không phải lỗi “LLM quên thông tin”.** Trong API Chat Memory cũ, `MessageWindowChatMemory` đọc một danh sách, xử lý rồi `saveAll` thay snapshot, vì thế hai request có thể ghi đè nhau dù từng thao tác repository riêng lẻ thread-safe. Cách giải quyết phải xác định rõ phạm vi: **lock/queue theo conversation** cho lượt có thứ tự, **version/CAS** để từ chối ghi trên snapshot cũ, **idempotency** để tránh chạy lại turn/tool, và **phân quyền** để không trộn conversation giữa người dùng. Session Memory với event log append-only giảm một lớp rủi ro ghi đè, nhưng **không tự đảm bảo** mọi turn được xử lý tuần tự hay prompt không bị stale.

Tài liệu tham khảo chính thức:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và `conversationId`; deprecation từ 2.1.0.
- [Spring AI — MessageWindowChatMemory source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): luồng `findByConversationId → process → saveAll`.
- [Spring AI — ChatMemoryRepository API](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `saveAll` thay thế toàn bộ danh sách, không có expected-version.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, compaction và session repository.
- [Spring AI — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): `SessionEvent`, thứ tự và khả năng dựng active view.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): `appendEvents(expectedVersion)`, optimistic concurrency và chiến lược retry có giới hạn.
- [Spring AI — Session JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `event_version` và cơ chế kiểm soát cập nhật đồng thời.
