# Phân biệt an toàn luồng với tính nguyên tử của đọc, sửa và ghi

Trong một ứng dụng trợ lý AI, hai yêu cầu có thể cùng cập nhật **một conversation ID**. Chẳng hạn người dùng gửi hai tin nhắn gần như đồng thời từ hai tab, hoặc một luồng streaming bị đăng ký lại khi retry. Ngay cả khi **ChatMemoryRepository** dùng cấu trúc dữ liệu an toàn luồng như `ConcurrentHashMap`, lịch sử cuối cùng **vẫn có thể bị mất cập nhật** nếu quy trình gồm nhiều bước riêng biệt: **đọc lịch sử → sửa danh sách → ghi lại**.

Bài học thuộc chương **Nhất quán dữ liệu** của module **SPRING_AI_MEMORY_ADVISORS**. Module hướng dẫn quản lý ngữ cảnh bằng **ChatMemory**, **ChatMemoryRepository**, các **Advisor** gắn với **ChatClient**, cửa sổ thông điệp, truy xuất bộ nhớ ngữ nghĩa với **Vector Store**, cùng các vấn đề quyền riêng tư, chi phí và tính nhất quán. Bài này tập trung vào ranh giới giữa **thread safety ở từng thao tác** và **atomicity của cả một phép cập nhật logic**, từ bộ nhớ RAM đến database nhiều instance.

> **Quy tắc then chốt:** “Mỗi lệnh gọi repository đều an toàn khi có nhiều thread” **không suy ra** “toàn bộ lượt đọc, sửa, ghi qua nhiều lệnh là nguyên tử”. Muốn ngăn lost update, phải có một cơ chế đồng bộ hóa hoặc kiểm soát cạnh tranh **bao phủ đúng đơn vị dữ liệu và toàn bộ phép biến đổi**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thread safety**, **atomicity**, **visibility**, **isolation**, **ordering**, **idempotency** và **durability**.
2. Vẽ lịch thực thi làm xuất hiện lỗi **lost update** khi hai request cùng đọc một snapshot.
3. Giải thích tại sao `ConcurrentHashMap.get()` và `put()` đều thread-safe nhưng tổ hợp `get → modify → put` không tự thành một transaction.
4. Sử dụng `ConcurrentHashMap.compute(...)` với dữ liệu bất biến để thực hiện cập nhật nguyên tử **theo một key trong một JVM**.
5. Phân biệt **khóa trong một tiến trình** với giải pháp đa instance như **database transaction, row lock, optimistic locking/CAS, serialization theo conversation ID**.
6. Giải thích giới hạn của `ChatMemoryRepository` và `MessageWindowChatMemory` trong một pipeline ChatClient có nhiều lượt đồng thời.
7. Xây ví dụ **versioned update** bảo vệ dữ liệu và nhận diện lỗi tranh chấp.
8. Phân biệt **thứ tự nhận request**, **thứ tự phản hồi AI**, **thứ tự commit** và **thứ tự message hiển thị**.
9. Viết unit test tái hiện mất cập nhật có kiểm soát, rồi kiểm thử giải pháp nguyên tử.
10. Xây chiến lược chống ghi trùng khi **streaming, retry, tool calling, xóa dữ liệu** hoặc lưu ra nhiều backend.

Kiến thức đầu vào: Java, Spring Boot, Concurrent Collections, ChatClient, ChatMemory và căn bản về SQL transaction.

## 2. Bối cảnh: một conversation được nhiều request sử dụng

Một ChatClient có thể gắn `MessageChatMemoryAdvisor`, dùng `MessageWindowChatMemory` để chỉ giữ một số thông điệp gần nhất:

~~~mermaid
flowchart TD
    A["Request A: USER hỏi câu 1"] --> C["ChatClient + Memory Advisor"]
    B["Request B: USER hỏi câu 2"] --> C
    C --> M["MessageWindowChatMemory"]
    M --> R[("ChatMemoryRepository<br/>conversation ID → Message list")]
    C --> L["ChatModel"]
~~~

Giả sử cả A và B được phép sử dụng cùng conversation ID. Một hoặc hai request có thể đọc một lịch sử giống nhau, gọi ChatModel với prompt riêng, rồi ghi thêm thông điệp. Nếu kết quả AI hoàn tất không theo thứ tự request đến, lịch sử có thể **không tương ứng với thứ tự người dùng nhìn thấy**.

**Điều cần đánh giá không chỉ là collection có bị lỗi hay không.** Cần kiểm tra mỗi lượt đã ghi đủ message chưa, có mất một lượt không, các message còn đúng thứ tự không, và một lượt có bị thực thi hoặc lưu hai lần không.

## 3. Các khái niệm không được đánh đồng

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Thread safety** | Nhiều thread gọi API đồng thời có làm hỏng trạng thái/cấu trúc và vi phạm hợp đồng của API không? | Một `ConcurrentHashMap` có thể cho phép get/put đồng thời |
| **Atomicity** | Một phép biến đổi logic có được xem như một bước không thể quan sát trạng thái trung gian không? | “Thêm đúng một message vào lịch sử” là một thao tác nguyên tử |
| **Visibility** | Khi một thread cập nhật, thread khác có nhìn thấy giá trị phù hợp theo Java Memory Model không? | `volatile`, khóa và collection concurrent tạo quan hệ đồng bộ |
| **Isolation** | Các transaction đồng thời có nhìn thấy thay đổi của nhau ở mức nào? | `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE` |
| **Ordering** | Sự kiện có được sắp theo một thứ tự xác định và được giữ khi lưu không? | `turn_sequence` cho mỗi conversation |
| **Idempotency** | Thử lại cùng một lượt logic có tạo thêm tác động không mong muốn không? | Hai HTTP retries với cùng `turnId` không nhân đôi message |
| **Durability** | Dữ liệu đã commit có sống qua restart và lỗi máy chủ không? | JDBC/DB persistent so với kho RAM |
| **Application consistency** | Các bất biến nghiệp vụ còn đúng sau khi xử lý cạnh tranh không? | Mỗi lượt chỉ có một kết quả cuối được công nhận |

Một hệ thống có thể **thread-safe nhưng không atomic ở tầng nghiệp vụ**. Ngược lại, một SQL `UPDATE` có thể là nguyên tử trên một row nhưng nếu API nhận nhầm conversation ID của người khác thì **vẫn sai về phân quyền**.

### 3.1. Thread-safe không nhất thiết là linearizable toàn bộ workflow

Một operation **linearizable** có thể được xem như xảy ra tại một thời điểm giữa lúc bắt đầu và kết thúc. Nhiều concurrent collection cung cấp hợp đồng nguyên tử cho **các phương thức cụ thể**, chẳng hạn `ConcurrentHashMap.compute` trên một key. Nhưng một workflow gồm **nhiều phương thức liên tiếp** không tự có một điểm linearization chung.

Ngay cả khi `get()`, `put()` và `remove()` đều có hành vi đúng riêng lẻ, caller vẫn có thể mắc lỗi nếu:

~~~text
1. get(key)
2. thay đổi giá trị trong một biến cục bộ
3. put(key, giá trị mới)
~~~

Đây chính là chỗ dễ nhầm khi ứng dụng tự tùy biến ChatMemoryRepository.

## 4. Lost update: hai request cùng đọc một snapshot

Ban đầu:

~~~text
Conversation c-01:
  [U1, A1]
~~~

Hai request A và B cùng muốn thêm một UserMessage:

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant R as Repository
    participant B as Thread B
    A->>R: get(c-01) → [U1,A1]
    B->>R: get(c-01) → [U1,A1]
    A->>A: nextA = [U1,A1,UA]
    B->>B: nextB = [U1,A1,UB]
    A->>R: save(c-01,nextA)
    B->>R: save(c-01,nextB)
    Note over R: Nếu save thay snapshot,<br/>kết quả có thể chỉ còn UB
~~~

Nếu repository dùng kiểu **thay thế toàn bộ snapshot**, kết quả cuối có thể là:

~~~text
Mong đợi:
  [U1, A1, UA, UB]    (hoặc UB, UA theo quy tắc thứ tự)

Thực tế có thể:
  [U1, A1, UB]        (UA bị mất)
~~~

Đây là **lịch thực thi minh họa lost update**, không phải khẳng định mọi backend `ChatMemoryRepository.saveAll(...)` luôn thay snapshot hoặc luôn mất message. Một backend append độc lập, một transaction có kiểm soát hoặc một thiết kế event log có thể có hành vi khác. Bài học nằm ở **tổ hợp read–modify–write do ứng dụng thực hiện** khi không có cơ chế đồng bộ.

### 4.1. Vì sao lỗi khó phát hiện?

Ứng dụng có thể:

- không có exception, vì cả hai lần ghi đều hợp lệ ở mức API;
- trả hai câu trả lời đúng cho hai HTTP request riêng biệt;
- chỉ mất một message trong history ở lượt tiếp theo;
- phát hiện lỗi sau khi người dùng nói “Bạn vừa quên câu hỏi của tôi”;
- chỉ gặp khi có tải hoặc request thực thi chồng lấn, khó tái hiện khi debug tuần tự.

**Đọc lại repository sau một lượt** là cần thiết để phát hiện lịch sử mất message, nhưng vẫn nên có test chủ động ép hai request cùng đọc một trạng thái ban đầu.

## 5. Ví dụ Java: ConcurrentHashMap vẫn có thể mất cập nhật

Đây là ví dụ thuần Java, không phụ thuộc Spring AI, để nhìn rõ cơ chế:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

public final class UnsafeHistoryStore {

    private final ConcurrentHashMap<String, List<String>> history =
            new ConcurrentHashMap<>();

    public void append(String conversationId, String message) {
        // get() thread-safe ...
        List<String> snapshot = new ArrayList<>(
                history.getOrDefault(conversationId, List.of()));

        snapshot.add(message); // thay đổi bản sao cục bộ

        // ... put() cũng thread-safe, nhưng cả chuỗi KHÔNG atomic.
        history.put(conversationId, List.copyOf(snapshot));
    }

    public List<String> get(String conversationId) {
        return history.getOrDefault(conversationId, List.of());
    }
}
~~~

Nếu hai thread cùng chạy `append("c-01", ...)`, chúng có thể cùng lấy danh sách trước khi bất kỳ thread nào ghi lại. Kết quả là **mỗi thread ghi một danh sách hợp lệ**, nhưng lần ghi sau vô tình loại bỏ message do lần trước thêm.

**Điểm tích cực:** ví dụ tạo bản sao và lưu `List.copyOf`, nên không chia sẻ một `ArrayList` mutable giữa các thread. Cấu trúc Map không bị hỏng, nhưng **logic cập nhật vẫn sai**. Đây là minh họa rõ nhất cho sự khác biệt giữa **an toàn cấu trúc dữ liệu** và **nguyên tử ở mức nghiệp vụ**.

### 5.1. Dùng synchronizedList hay volatile có đủ không?

Không tự động:

~~~java
// Chỉ làm biến tham chiếu có visibility, không làm phép cộng nguyên tử:
volatile int count = 0;
// count++ vẫn gồm đọc, tính toán, ghi.
~~~

Tương tự, `Collections.synchronizedList(...)` đồng bộ từng lời gọi `list.add` hoặc `list.get`, nhưng **lặp và sửa qua nhiều lời gọi** vẫn cần vùng khóa thống nhất theo hợp đồng của collection.

Ví dụ counter:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();
int value = counter.incrementAndGet(); // một phép tăng atomic
~~~

`AtomicInteger.incrementAndGet()` giải quyết phép tăng đơn giản, nhưng **không làm cho ChatMemoryRepository.read → ChatModel.call → save trở thành một giao dịch nguyên tử**.

## 6. Cách sửa trong một JVM: ConcurrentHashMap.compute

Với kho RAM do ứng dụng tự xây, `ConcurrentHashMap.compute(key, fn)` cho phép **tính và thay giá trị của một key nguyên tử** theo hợp đồng Java:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

public final class AtomicInMemoryHistoryStore {

    private final ConcurrentHashMap<String, List<String>> history =
            new ConcurrentHashMap<>();

    public void append(String conversationId, String message) {
        history.compute(conversationId, (id, current) -> {
            List<String> next = new ArrayList<>(
                    current == null ? List.of() : current);
            next.add(message);
            return List.copyOf(next);
        });
    }

    public List<String> get(String conversationId) {
        return history.getOrDefault(conversationId, List.of());
    }
}
~~~

Ưu điểm của ví dụ:

1. Mọi thao tác cập nhật trên **cùng key** qua `compute` được thực thi nguyên tử theo hợp đồng của `ConcurrentHashMap`.
2. Hàm remapping làm việc ngắn, chỉ tạo danh sách mới và trả về trạng thái, không gọi ChatModel hoặc I/O.
3. Danh sách trả về là **bất biến ở giao diện**, tránh một thread bí mật sửa chung `ArrayList` sau khi đã put.
4. Các key conversation khác nhau có thể được xử lý đồng thời, phù hợp phân vùng tự nhiên theo ID.

**Không làm những việc sau trong compute:** gọi mạng, truy vấn database chậm, gọi model AI, thay đổi chính Map từ bên trong hàm remapping hoặc giữ một tài nguyên blocking lâu. Các thao tác cập nhật khác trên Map có thể bị chặn trong thời gian remapping.

### 6.1. Giới hạn của compute

`compute` chỉ bảo vệ **một instance Map bên trong một JVM**. Nếu ứng dụng có hai pod:

~~~text
Pod A: ConcurrentHashMap A
Pod B: ConcurrentHashMap B
~~~

thì **hai Map là hai trạng thái độc lập**. Chúng không chia sẻ lịch sử; `compute` không cung cấp đồng bộ liên tiến trình. Nếu cả hai pod dùng cùng một JDBC/Redis repository ở tầng dưới, khóa trên một Map cục bộ cũng **không tự bảo vệ thao tác trên backend chung**.

Hơn nữa, bài toán một lượt AI gồm nhiều I/O và thời điểm commit; `compute` không thích hợp để giữ khóa bao trùm cả thời gian mô hình suy luận.

## 7. Ví dụ Spring AI: một lượt chat là nhiều thao tác

Với API ChatMemory của Spring AI (dòng legacy), ứng dụng có thể dùng:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import java.util.List;

void processTurn(
        ChatMemory memory, String conversationId,
        String userText) {

    memory.add(
            conversationId,
            new UserMessage(userText));

    List<Message> promptHistory =
            memory.get(conversationId);

    // Gọi ChatModel bằng promptHistory ...
    // Sau đó lưu AssistantMessage.
}
~~~

Hoặc ứng dụng dùng `MessageChatMemoryAdvisor` với `ChatClient`, nơi việc lấy lịch sử và cập nhật message được Advisor quản lý.

**Cả hai cách đều cần cân nhắc concurrent turns.** Những bước quan trọng có thể nằm trên một khoảng thời gian lớn:

~~~text
Request A:
  lấy history -- gửi prompt tới ChatModel -- nhận response -- ghi history

Request B:
       lấy history -- gửi prompt tới ChatModel -- nhận response -- ghi history
~~~

Trong khoảng hai lời gọi model chồng nhau, cả hai có thể dựa trên cùng một snapshot. Kể cả backend **không mất dữ liệu**, câu trả lời của A và B có thể cùng **không biết sự tồn tại của lượt còn lại**. Đây là vấn đề **tính nhất quán của ngữ cảnh mà model thực sự sử dụng**, không chỉ vấn đề lưu message.

### 7.1. MessageWindowChatMemory và read–modify–write

`MessageWindowChatMemory` giới hạn số Message theo chính sách cửa sổ, đồng thời giữ các `SystemMessage` theo quy tắc của implementation và tránh cắt giữa một turn khi loại bỏ message. Giới hạn `maxMessages` là **quy tắc giữ lịch sử**, **không phải giao thức concurrency**.

Ví dụ nếu hai thread cùng:

1. đọc cùng danh sách trước khi cắt;
2. thêm những message khác nhau;
3. mỗi thread tính cửa sổ giữ lại;
4. lưu kết quả đã tính;

thì tùy backend và cách triển khai, ta có thể thấy **lost update**, **mất nguyên một lượt** hoặc một cửa sổ không phản ánh thứ tự hoạt động mong muốn. **Không được giả định** bản thân việc giới hạn cửa sổ sẽ deduplicate hoặc serialize các lượt AI.

### 7.2. Thread-safe của repository không bảo đảm nguyên tử toàn bộ pipeline

Tài liệu Spring AI nêu `InMemoryChatMemoryRepository` lưu message bằng **ConcurrentHashMap**. Điều đó là thông tin về **cấu trúc lưu trữ**. Nó **không phải** hợp đồng bảo đảm mọi tổ hợp `findByConversationId`, `saveAll`, `deleteByConversationId` cùng với gọi model đều diễn ra như một transaction.

Với **JDBC, Redis, MongoDB** và các backend khác, cần xem hợp đồng của implementation cụ thể: việc lưu có thể có transaction/locking/append riêng. **Không kết luận chắc chắn repository nào mất cập nhật nếu chưa có bằng chứng từ implementation hoặc kiểm thử đồng thời**.

### 7.3. Chọn conversation ID đúng phạm vi

Với mọi thao tác:

- server phải xác thực user/tenant và kiểm tra quyền đối với conversation ID;
- hai người dùng khác nhau không được vô tình chia sẻ một ID mặc định;
- cùng một ID chỉ có thể được dùng bởi các actor đã có quyền theo chính sách;
- một khóa khó đoán không thay thế permission check.

Sai quyền conversation là lỗi **cách ly dữ liệu**, độc lập với lỗi lost update.

## 8. Dùng synchronized hoặc Lock: có hiệu lực tới đâu?

Nếu toàn bộ conversation được xử lý trên **một JVM**, bạn có thể bảo vệ một đoạn code bằng khóa theo conversation ID:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.locks.ReentrantLock;

public final class LocalConversationLocks {

    private final ConcurrentHashMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<>();

    public void runExclusive(String conversationId, Runnable task) {
        ReentrantLock lock = locks.computeIfAbsent(
                conversationId, ignored -> new ReentrantLock());

        lock.lock();
        try {
            task.run();
        }
        finally {
            lock.unlock();
        }
    }
}
~~~

Nếu **mọi writer và reader cần bảo vệ** đều dùng chung instance `LocalConversationLocks`, đoạn `task` được thực thi tuần tự cho cùng conversation ID trên cùng JVM. Nhưng:

1. **Hai pod khác nhau có hai bộ khóa khác nhau**; Redis/JDBC chung vẫn có thể nhận yêu cầu đồng thời.
2. Khóa chỉ bảo vệ các đường code **thực sự dùng khóa**. Một Memory Advisor ghi trực tiếp xuống repository mà không đi qua wrapper vẫn có thể chen vào.
3. Map chứa khóa có thể tăng không giới hạn theo số conversation. **Không tự xóa khóa ngay sau unlock** nếu còn thread đang đợi dùng cùng khóa; việc loại khóa cần một cơ chế vòng đời an toàn.
4. Nếu `task` chứa gọi ChatModel kéo dài hàng chục giây, khóa có thể gây độ trễ lớn, nghẽn tài nguyên và khó hủy.
5. `ReentrantLock` không tạo transaction JDBC/Redis và không bảo đảm I/O giữa nhiều kho thành công hoặc rollback cùng nhau.

**Khi nào dùng được?** Demo một instance; tác vụ cập nhật dữ liệu trong RAM rất ngắn; hoặc một hệ thống đã điều phối toàn bộ lượt ở cùng tiến trình. Với dịch vụ production nhiều instance, cần đồng bộ ở **kho dữ liệu/điều phối phân tán**, không chỉ đặt `synchronized` quanh một service bean.

### 8.1. Không giữ khóa trong suốt network call nếu chưa chọn rõ đánh đổi

Giả sử:

~~~text
lock(conversation)
  read history
  await ChatModel.call()   ← có thể rất chậm
  save result
unlock(conversation)
~~~

Điều này có thể tuần tự hóa một cuộc hội thoại, nhưng cái giá là **head-of-line blocking**, timeout và trách nhiệm dọn khóa khi worker lỗi. Nếu muốn có **một lượt đang chạy tại mỗi conversation**, nên dùng một **turn queue/lease** có trạng thái rõ ràng, thay vì giữ một SQL transaction hoặc monitor JVM xuyên suốt lời gọi mạng.

## 9. Dùng database để bảo vệ read–modify–write

Khi nhiều JVM chia sẻ cùng database, transaction và constraint có thể làm nền tảng cho tính nguyên tử. Tuy nhiên, **`@Transactional` không phải phép màu**: cần bảo đảm mọi lệnh cần bảo vệ thuộc cùng transaction/resource, chọn isolation/locking phù hợp và xử lý conflict.

### 9.1. Atomic SQL statement

Ví dụ một counter trong PostgreSQL:

~~~sql
UPDATE app_conversation
   SET accepted_turn_count = accepted_turn_count + 1
 WHERE conversation_id = :id;
~~~

Phép cộng được thực hiện **ngay trong một lệnh UPDATE**, tránh mô hình:

~~~sql
SELECT accepted_turn_count FROM app_conversation WHERE conversation_id = :id;
-- Java: count = oldCount + 1
UPDATE app_conversation SET accepted_turn_count = :count WHERE conversation_id = :id;
~~~

Ví dụ dùng counter chỉ để minh họa **đưa phép sửa vào cùng một lệnh ghi**, không phải khẳng định thứ tự/đầy đủ của danh sách Message đã được bảo vệ. Để lưu một transcript, cần schema và invariants riêng.

### 9.2. Optimistic locking: chỉ ghi nếu version chưa đổi

Ứng dụng có thể lưu một snapshot có version. Schema sau là **schema tùy biến của ứng dụng**, **không phải schema mặc định của Spring AI JDBC ChatMemoryRepository**:

~~~sql
CREATE TABLE app_conversation_snapshot (
    conversation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    messages_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Hai request cùng đọc `version = 7` rồi tự xây JSON mới. Chỉ request ghi trước mới đổi được version:

~~~sql
UPDATE app_conversation_snapshot
   SET messages_json = CAST(:next_json AS jsonb),
       version = version + 1,
       updated_at = CURRENT_TIMESTAMP
 WHERE conversation_id = :conversation_id
   AND tenant_id = :tenant_id
   AND owner_user_id = :owner_user_id
   AND version = :expected_version;
~~~

Kiểm tra **số hàng bị cập nhật**:

- `1`: dữ liệu đã được thay cùng với việc tăng version trong **một SQL UPDATE**.
- `0`: bản ghi đã đổi, không tồn tại, không thuộc quyền hoặc trạng thái không cho phép; **không được im lặng coi là đã ghi thành công**.

Sơ đồ:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant D as DB row version=7
    participant B as Request B
    A->>D: SELECT snapshot, version=7
    B->>D: SELECT snapshot, version=7
    A->>D: UPDATE ... WHERE version=7
    D-->>A: updated=1, version=8
    B->>D: UPDATE ... WHERE version=7
    D-->>B: updated=0 (conflict)
    Note over B: Đọc lại và tính lại hoặc trả conflict
~~~

**Điểm mạnh:** không có ghi đè im lặng như ví dụ lost update. **Giới hạn:** sau conflict, caller phải quyết định **đọc lại và tính lại** hay trả lỗi/đưa lượt vào queue. Nếu dữ liệu mới là câu trả lời AI đã sinh từ snapshot cũ, **không đơn giản retry ghi y nguyên** rồi cho rằng ngữ cảnh đã đúng.

### 9.3. Ví dụ Java: CAS bằng JdbcTemplate

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.jdbc.core.JdbcTemplate;

public final class VersionedSnapshotWriter {

    private final JdbcTemplate jdbc;

    public VersionedSnapshotWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void saveIfUnchanged(
            String conversationId,
            String authenticatedTenantId,
            String authenticatedUserId,
            long expectedVersion,
            String nextMessagesJson) {

        int rows = jdbc.update("""
                UPDATE app_conversation_snapshot
                   SET messages_json = CAST(? AS jsonb),
                       version = version + 1,
                       updated_at = CURRENT_TIMESTAMP
                 WHERE conversation_id = CAST(? AS uuid)
                   AND tenant_id = ?
                   AND owner_user_id = ?
                   AND version = ?
                """,
                nextMessagesJson,
                conversationId,
                authenticatedTenantId,
                authenticatedUserId,
                expectedVersion);

        if (rows != 1) {
            throw new OptimisticLockingFailureException(
                    "Conversation changed or not available");
        }
    }
}
~~~

**Giải thích:** `nextMessagesJson` phải được tạo bởi serializer có kiểm soát và dữ liệu hợp lệ. Bài này không tự xây serializer cho các lớp Message, vì nhiều loại message chứa media/tool data với hợp đồng khác nhau. API này chỉ mô tả một **snapshot store do ứng dụng sở hữu**, không thay thế trực tiếp một implementation ChatMemoryRepository bất kỳ.

Ở production, cần thêm điều kiện trạng thái (ACTIVE/not expired) và trả thông báo lỗi phù hợp mà không tiết lộ conversation thuộc user khác. Nếu hỗ trợ nhiều tenant, không cho client trực tiếp cung cấp `authenticatedTenantId` hoặc `authenticatedUserId`; chúng phải được lấy từ principal đã kiểm chứng.

### 9.4. Ghi memory và tăng version ở hai kho có thật sự atomic không?

**Không mặc định.** Ví dụ:

~~~text
1. UPDATE app_conversation SET version=version+1  (DB A)
2. ChatMemoryRepository.saveAll(...)               (Redis hoặc DB B)
~~~

Nếu bước 1 thành công nhưng bước 2 lỗi, version và history có thể lệch nhau. Ngược lại, nếu ghi history thành công rồi tăng version thất bại, caller có thể thử lại và tạo bản sao.

Chỉ có thể nói “một transaction” khi tất cả dữ liệu cần thay đổi **đều tham gia cùng transaction thật sự** với commit/rollback thống nhất. Với Redis + JDBC hoặc Vector Store + JDBC, thường cần **outbox/saga, trạng thái từng bước, retry idempotent hoặc đối soát**. Không lấy `@Transactional` ở service làm bằng chứng atomic xuyên nhiều backend.

## 10. Pessimistic locking: SELECT FOR UPDATE

Một lựa chọn khác là **khóa row conversation** trong một transaction ngắn rồi thực hiện thao tác ghi liên quan:

~~~sql
BEGIN;

SELECT version
  FROM app_conversation_snapshot
 WHERE conversation_id = :id
 FOR UPDATE;

-- Đọc/kiểm tra trạng thái và thực hiện UPDATE cùng transaction.

COMMIT;
~~~

Với PostgreSQL, `FOR UPDATE` khóa row được chọn để chặn các transaction khác cập nhật/xóa row đó cho tới khi transaction kết thúc. Nhưng cần chú ý:

1. **Row phải tồn tại** mới có row để khóa. Với conversation mới, cần tạo registry/record hoặc sử dụng một cách đồng bộ thích hợp.
2. **Mọi writer phải tuân thủ cùng giao thức khóa** hoặc các ràng buộc database đủ mạnh; một thành phần khác không tham gia transaction vẫn có thể làm lịch sử lệch.
3. Khóa giữ tới commit/rollback, nên **không giữ nó trong lúc ChatModel gọi API mạng kéo dài**.
4. Một isolation level cao có thể gây **serialization failure** và yêu cầu retry **toàn bộ transaction**, không chỉ thử lại lệnh UPDATE cuối.
5. Khóa một row registry **không tự khóa** một Redis key hay nội dung trong VectorStore.

### 10.1. @Transactional và isolation

Ví dụ khung service:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConversationCommitService {

    private final ConversationCommitDao dao;

    public ConversationCommitService(ConversationCommitDao dao) {
        this.dao = dao;
    }

    @Transactional
    public void commitPreparedTurn(
            String conversationId,
            String authenticatedOwner,
            PreparedTurn turn) {
        dao.lockConversationRow(conversationId, authenticatedOwner);
        dao.ensureTurnNotCommitted(turn.turnId());
        dao.appendTurnEvents(turn);
        dao.markTurnCommitted(turn.turnId());
    }
}
~~~

`ConversationCommitDao` và `PreparedTurn` là **kiểu ứng dụng giả định**, không phải Spring AI API. Các phương thức DAO phải dùng **cùng DataSource và transaction** để khung này có ý nghĩa. Chỉ thực hiện những thao tác I/O ngắn, có kiểm chứng và nằm trong cơ sở dữ liệu hỗ trợ transaction đó. **Không gọi ChatModel ở bên trong phương thức commit này.**

### 10.2. Chọn optimistic hay pessimistic?

| Chiến lược | Phù hợp khi | Điểm cần kiểm soát |
|---|---|---|
| **Optimistic version/CAS** | Xung đột không quá thường xuyên; muốn tránh giữ lock lâu | Phát hiện conflict, đọc lại, tính lại, retry có giới hạn |
| **Pessimistic row lock** | Cần commit các thao tác ngắn theo thứ tự, xung đột cao | Lock contention, timeout, deadlock, transaction scope |
| **Atomic append bằng SQL** | Schema lưu từng message/event độc lập | Unique key, thứ tự và idempotency |
| **Queue theo conversation ID** | Muốn các lượt AI cùng conversation chạy tuần tự | Queue durability, throughput, crash recovery |
| **Khóa trong JVM** | Một instance và critical section ngắn | Không bảo vệ pod khác; tránh rò rỉ lock object |
| **Distributed lease + fencing token** | Phải điều phối công việc dài qua nhiều instance | Token monotonic, kiểm tra tại nơi ghi, hết lease |

Không tồn tại một cơ chế tốt nhất cho mọi workload. Bắt đầu bằng việc **xác định invariants**, sau đó chọn kỹ thuật đáp ứng chúng với chi phí và độ phức tạp chấp nhận được.

## 11. Event log append-only và thứ tự message

Một cách tránh “ghi đè toàn bộ lịch sử” là lưu **các sự kiện bất biến**, rồi xây prompt từ tập sự kiện đã commit. Ví dụ:

~~~sql
CREATE TABLE app_conversation_event (
    conversation_id UUID NOT NULL,
    event_seq BIGINT NOT NULL,
    turn_id UUID NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (conversation_id, event_seq)
);

CREATE UNIQUE INDEX uq_conversation_turn_event
    ON app_conversation_event (
        conversation_id, turn_id, event_type
    );
~~~

Đây là **schema minh họa**. Unique key theo `turn_id, event_type` chỉ phù hợp khi mỗi turn có **tối đa một event của từng loại**. Với tool calling có nhiều **TOOL_CALL/TOOL_RESULT**, cần thêm `step_index` hoặc `event_id` để phân biệt sự kiện hợp lệ, không nên dùng constraint trên làm mất các tool event.

### 11.1. event_seq phải do server cấp an toàn

Nếu hai worker cùng tính `MAX(event_seq) + 1` rồi insert, chúng có thể lấy **cùng số**. Primary key sẽ từ chối ít nhất một lần ghi; không có nghĩa hệ thống đã tự xử lý retry hoặc giữ đúng thứ tự.

Một cách tạo sequence là dùng một row counter/registry cho conversation và atomic SQL:

~~~sql
UPDATE app_conversation
   SET last_event_seq = last_event_seq + 1
 WHERE conversation_id = :id
 RETURNING last_event_seq;
~~~

Sau đó insert event cùng **một transaction database** nếu cần bảo đảm cấp số và ghi sự kiện đi chung. Cần xử lý trường hợp transaction rollback và các quy tắc ID/authorization. Nếu dùng database sequence toàn cục, số có thể nhảy hoặc không phản ánh thứ tự commit như mong muốn; chọn rõ hợp đồng ordering.

### 11.2. Event log không tự giải quyết ngữ cảnh stale

Append-only giúp tránh ghi đè các sự kiện đã lưu và hỗ trợ audit. Tuy vậy:

~~~text
A và B cùng đọc đến event_seq=10.
A tạo câu trả lời dựa trên history 1..10.
B cũng tạo câu trả lời dựa trên history 1..10.
A và B đều append event hợp lệ sau đó.
~~~

Dù **không mất message**, câu trả lời B **không hề dựa trên câu trả lời A**. Nếu nghiệp vụ yêu cầu một mạch hội thoại tuyến tính, cần **serialize turns**, kiểm tra `parent_version` hoặc quyết định tách nhánh khi hai lượt cạnh tranh.

### 11.3. Lưu một turn theo quan hệ rõ ràng

Với trợ lý có tool, một turn có thể gồm:

~~~text
turn-42:
  USER               seq=101
  ASSISTANT_TOOL_CALL seq=102, toolCallId=tool-1
  TOOL_RESULT         seq=103, toolCallId=tool-1
  ASSISTANT_FINAL     seq=104
~~~

Không dùng riêng `created_at` hoặc thứ tự trả về của VectorStore similarity search để tái dựng vòng gọi tool. Cần event sequence, turn ID, toolCallId, loại dữ liệu và schema hỗ trợ. Trong Spring AI 2.1, **Session Memory** được thiết kế theo hướng session/event log và là lựa chọn được khuyến nghị cho ứng dụng mới; `ChatMemory` legacy đã deprecated.

## 12. Ba loại thứ tự trong một cuộc hội thoại

Một cuộc hội thoại có thể bị sai ngay cả khi không một message nào bị mất. Phân biệt:

1. **Thứ tự tiếp nhận:** server nhận request A trước B.
2. **Thứ tự snapshot:** A và B được xây prompt từ history version nào.
3. **Thứ tự hoàn tất/commit:** model trả lời hoặc database ghi xong A trước hay B trước.

Ví dụ:

~~~text
10:00:00.000  Server nhận A: "Tôi muốn học JDBC."
10:00:00.050  Server nhận B: "Hãy cho ví dụ về nó."
10:00:00.100  B đọc history trước khi A hoàn tất.
10:00:00.300  B hoàn tất; không biết "nó" là JDBC.
10:00:01.500  A hoàn tất.
~~~

Nếu chỉ lưu cả hai phản hồi theo thứ tự hoàn tất, lịch sử có thể **đầy đủ nhưng vô nghĩa về ngữ cảnh**. Nếu sắp theo thứ tự request nhận, câu trả lời B vẫn có thể được sinh khi chưa thấy A.

### 12.1. Hợp đồng tuyến tính theo conversation

Một trợ lý giáo dục đơn giản có thể chọn: **mỗi conversation chỉ xử lý một lượt logic tại một thời điểm**. Khi nhận B trong lúc A đang chạy:

~~~text
Accept A → RUNNING A → COMMIT A
          Accept B (queued)
                       → load history có A
                       → RUNNING B → COMMIT B
~~~

Cách làm này có thể dùng **queue phân vùng theo conversation ID** hoặc một worker/actor per conversation. Độ trễ của B sẽ tăng, nhưng B có ngữ cảnh phù hợp hơn. Cần thiết kế queue bền vững và xử lý worker crash.

### 12.2. Chấp nhận xử lý song song có điều kiện

Một hệ khác có thể cho phép nhiều nhánh hội thoại song song. Khi ấy cần lưu:

- `turn_id` và actor/tenant;
- `parent_version` hoặc `based_on_event_seq` của snapshot dùng để tạo prompt;
- `attempt_id` nếu retry;
- kết quả model và mốc commit;
- quan hệ nhánh hoặc thứ tự hiển thị do nghiệp vụ quyết định.

Nếu B được sinh từ version 12, trong khi A đã commit version 13, hệ thống có thể **chấp nhận một nhánh độc lập**, đánh dấu B là **stale** hoặc yêu cầu user gửi lại. **Không im lặng ghi đè version 13 bằng snapshot version 12**.

### 12.3. Thời điểm hiển thị khác thời điểm commit

Trong HTTP streaming, người dùng có thể **đã nhìn thấy một phần câu trả lời** trước khi transaction lưu kết quả cuối thành công. Nếu commit thất bại vì version conflict, bạn không thể “thu hồi” các token đã gửi như rollback SQL.

Do đó cần định nghĩa:

1. Một phản hồi streaming đã phát chunk nhưng chưa commit có được coi là final không?
2. UI hiển thị trạng thái **Đang xử lý**, **Đã hoàn tất**, **Cần thử lại** như thế nào?
3. Nếu conflict xảy ra, hệ thống giữ phản hồi ở một nhánh hay từ chối commit?
4. Chính sách retry có cho phép gọi model lại và tính phí tiếp không?

**Transaction database và trải nghiệm người dùng không có cùng ranh giới atomicity.** Đây là lý do các ứng dụng nghiêm ngặt cần định nghĩa cả giao thức **turn** chứ không chỉ một câu `UPDATE`.

## 13. Idempotency: hai lần thực thi không có nghĩa hai lượt logic

Một yêu cầu có thể được gửi lại vì:

- trình duyệt bị timeout nhưng server vẫn chạy;
- proxy hoặc client retry request;
- Reactor `Flux` bị subscribe nhiều lần;
- retry của ChatClient hoặc provider;
- worker crash sau khi commit nhưng trước khi trả HTTP response.

Nếu chỉ dùng conversation ID, hệ thống **không phân biệt được** “hai câu hỏi thật sự khác nhau” với “hai lần thử xử lý cùng một câu hỏi”.

### 13.1. turnId, idempotency key và attemptId

| Định danh | Phạm vi | Tác dụng |
|---|---|---|
| `conversationId` | Toàn bộ cuộc hội thoại | Chọn bộ nhớ/chuỗi sự kiện |
| `turnId` | Một lượt logic được chấp nhận | Xác định đúng một lượt cần commit |
| `idempotencyKey` | Request của caller trong phạm vi user/tenant | Nhận diện việc gửi lại cùng một lượt |
| `attemptId` | Một lần thực thi model/workflow | Phân biệt retry, lỗi và chi phí |
| `parentVersion` | Snapshot mà model dựa vào | Phát hiện ngữ cảnh đã thay đổi |

Mẫu bảng nghiệp vụ:

~~~sql
CREATE TABLE app_chat_turn (
    turn_id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    parent_version BIGINT NOT NULL,
    state VARCHAR(16) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    committed_at TIMESTAMPTZ,
    UNIQUE (tenant_id, owner_user_id,
            conversation_id, idempotency_key),
    CONSTRAINT ck_turn_state
        CHECK (state IN (
            'ACCEPTED', 'RUNNING', 'COMPLETED',
            'FAILED', 'CANCELLED', 'CONFLICT'))
);
~~~

Khi nhận lại cùng key, server truy vấn **lượt đã có** và áp dụng chính sách trả trạng thái/kết quả, **không mặc định mở một lượt model mới**. Idempotency key phải được kiểm tra theo **actor đã xác thực**, không cho user A tìm kết quả của user B chỉ bằng cách đoán key.

**Cần lưu ý:** unique constraint chỉ ngăn **tạo hai row có cùng key**. Nó **không tự ngăn hai worker đều gọi model** trên cùng một row nếu worker claim/lease không được thiết kế chặt chẽ. Các side effect bên ngoài như gửi email hoặc thanh toán cần idempotency riêng tại chính dịch vụ được gọi.

### 13.2. Phân biệt retry CAS với retry ChatModel

Khi câu lệnh `UPDATE ... WHERE version = expected` bị conflict, có hai dạng thử lại:

1. **Retry transaction cập nhật:** đọc snapshot mới và tính lại phép cập nhật thuần. Phù hợp với cộng counter hoặc thêm event đã được xác nhận.
2. **Retry cả lượt AI:** đọc history mới, gửi lại prompt cho ChatModel rồi tạo câu trả lời mới. Tốn token, có thể tạo văn bản khác và cần chính sách UI nếu stream đã gửi partial output.

**Không nhầm hai loại retry.** Với câu trả lời sinh từ dữ liệu cũ, tự động chỉ thử lại câu lệnh ghi SQL có thể “lưu thành công” một câu trả lời **đã lỗi ngữ cảnh**.

## 14. Streaming và Memory Advisor làm phức tạp tính nhất quán

`chatClient.prompt().stream().content()` thường trả một **Flux**. Với nguồn lạnh, **mỗi subscription có thể kích hoạt thêm một lần thực thi**. Ví dụ:

~~~java
Flux<String> answer = chatClient.prompt()
        .user("Giải thích RAG và memory.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .stream()
        .content();

// ANTI-PATTERN: có thể tạo hai executions trên cold Flux.
answer.subscribe(chunk -> collectForLogging(chunk));
return answer; // WebFlux có thể subscribe lần nữa.
~~~

Đoạn này giả định nằm trong một phương thức trả `Flux<String>`; `collectForLogging` là hàm minh họa. Đừng áp dụng nguyên mẫu trên trong production.

**Cách quan sát đúng** là gắn operator vào cùng Publisher do subscriber chính sử dụng:

~~~java
return answer
        .doOnSubscribe(subscription ->
                metrics.onSubscription())
        .doOnNext(chunk ->
                metrics.onChunkReceived(chunk.length()))
        .doOnError(error ->
                metrics.onStreamError())
        .doFinally(signal ->
                metrics.onStreamFinished(signal));
~~~

`metrics` là dịch vụ ứng dụng tự định nghĩa. Các operator không tạo một subscriber phụ, nhưng khi một Publisher được đăng ký nhiều lần, chúng cũng có thể chạy nhiều lần. **Không suy đoán số lần ChatModel được gọi chỉ từ số chunk**.

### 14.1. Các trường hợp cần quy định

| Tình huống | Điều có thể xảy ra | Invariant cần kiểm tra |
|---|---|---|
| Stream hoàn tất | Có final response | Turn được commit tối đa một lần |
| Stream lỗi sau vài chunk | UI nhận partial | Không đánh dấu final nếu chưa đạt điều kiện |
| Client cancel | Upstream có thể dừng nhưng tác động trước đó vẫn còn | Lưu trạng thái CANCELLED và xử lý writer |
| `retry(1)` | Có thể subscribe lại, gọi model lần nữa | Attempt ID, retry budget, không ghi trùng |
| Hai tab cùng ID | Hai history snapshot khác thứ tự | Serialize turns hoặc có parentVersion |
| Tool được gọi | Tool có thể có side effect | Tool-call ID, idempotency và quyền công cụ |
| VectorStore memory | Có thể index Document trùng | Source event/turn ID ổn định và chính sách dọn |

### 14.2. Tool calls và thứ tự event

Một lượt có thể chứa:

~~~text
USER → ASSISTANT_TOOL_CALL → TOOL_RESULT → ASSISTANT_FINAL
~~~

Đừng chỉ lưu câu trả lời cuối rồi suy ra log công cụ nguyên bản. Nếu cần audit hoặc phát lại chính xác, dùng **Session Memory/event log** hỗ trợ cấu trúc, toolCallId và sequence. Với công cụ có hiệu ứng thực (đặt hàng, gửi email), transaction của ChatMemory **không bảo vệ** hiệu ứng của công cụ.

## 15. Tính nhất quán khi xóa và giữ dữ liệu

Giả sử một job TTL hoặc người dùng yêu cầu xóa conversation:

~~~mermaid
sequenceDiagram
    participant A as Chat request A
    participant R as Conversation registry
    participant J as Cleanup job
    participant M as ChatMemoryRepository
    A->>R: Kiểm tra ACTIVE và quyền
    A->>M: Đọc history
    J->>R: Chuyển state=DELETING
    J->>M: deleteByConversationId(id)
    A->>M: Ghi AssistantMessage đến muộn
    Note over M: Dữ liệu có thể xuất hiện lại
~~~

Lỗi này là **write-after-delete**, không phải chỉ lost update. Một repository thread-safe vẫn có thể chấp nhận thao tác ghi xảy ra **sau** thao tác xóa một cách hoàn toàn hợp lệ theo hợp đồng từng method.

Để ngăn:

1. **Conversation registry** lưu `state`, owner/tenant, version và thời hạn.
2. Khi bắt đầu xóa, chuyển sang **CLOSING/DELETING** để không nhận lượt mới.
3. Theo dõi những lượt đang chạy; đợi/hủy và bảo vệ **đường ghi cuối** bằng trạng thái hoặc fencing.
4. Chỉ thực hiện physical deletion khi không còn writer có thể ghi trở lại.
5. Lặp lại/đối soát thao tác xóa nếu backend hoặc process gặp lỗi.

**Chỉ kiểm tra trạng thái trước khi gửi prompt không đủ** cho một model call kéo dài. Nếu việc kiểm tra trạng thái ở thời điểm commit và việc ghi repository là hai thao tác rời rạc, giữa chúng vẫn có race; cần đồng bộ ở điểm lưu hoặc cơ chế điều phối writer.

### 15.1. Memory Repository và VectorStore là hai nơi lưu khác nhau

Một hệ thống có thể cập nhật:

~~~text
ChatMemoryRepository: thêm USER/ASSISTANT
VectorStore: index fact hoặc tóm tắt cuộc hội thoại
Conversation registry: cập nhật trạng thái/phiên bản
~~~

Ba bước này không mặc định cùng một transaction. Nếu VectorStore lưu thành công nhưng ChatMemory không lưu, một **fact semantic memory** có thể tồn tại dù lượt chưa được công nhận là hoàn tất. Ngược lại, history đã có lời nhắc nhưng vector index chưa cập nhật.

Nếu yêu cầu hai kho nhất quán theo thời gian, có thể dùng:

- **Outbox:** commit message/turn và sự kiện cần index trong cùng một transaction nguồn; worker index vector sau, retry theo event ID.
- **Saga/workflow:** lưu trạng thái từng bước, retry và compensation nếu cần.
- **Reconciliation job:** phát hiện Document thiếu hoặc mồ côi theo `source_event_id`.
- **Version/provenance:** gắn nguồn, actor, timestamp và trạng thái đã duyệt trước khi đưa fact vào prompt.

Không để vector similarity search trở thành công cụ xác định sự kiện nào “đã commit” hoặc “mới nhất”; nó chỉ tìm gần nghĩa và thường không bảo toàn thứ tự nghiệp vụ.

### 15.2. Distributed lock hoặc lease có đủ không?

Redis hoặc một hệ điều phối có thể cấp **lease tạm thời** để một worker xử lý conversation. Nhưng phải tính đến:

- **Lease hết hạn** trong khi worker A vẫn còn chạy ChatModel.
- Worker B nhận lease mới và bắt đầu lượt mới.
- Worker A quay lại, tưởng mình vẫn giữ quyền và ghi kết quả cũ.
- Lỗi mạng khiến không thể biết chắc A còn sống hay đã ngừng.

Trong bài toán cần an toàn mạnh, kết hợp **fencing token tăng đơn điệu** với kiểm tra token/version **tại điểm commit**: backend phải từ chối writer có token đã cũ. Một UUID ngẫu nhiên dùng nhận diện worker **không phải** fencing token có thứ tự; token cần cơ chế cấp và so sánh phù hợp.

**Không giữ Redis lock xuyên suốt lời gọi AI rồi coi TTL của lock là đủ**. Lock chỉ hữu ích khi mọi writer tuân thủ giao thức và backend lưu dữ liệu cũng kiểm tra quyền ghi còn hiệu lực.

## 16. Quy trình một lượt hội thoại có kiểm soát

Đối với sản phẩm muốn lịch sử nhất quán, có thể định nghĩa **protocol** như sau:

~~~mermaid
flowchart TD
    A["HTTP request + authenticated actor"] --> B["Kiểm tra tenant, owner, conversation ACTIVE"]
    B --> C{"Idempotency key đã tồn tại?"}
    C -->|"Có"| D["Trả trạng thái/kết quả turn cũ"]
    C -->|"Chưa"| E["Tạo turnId, trạng thái ACCEPTED"]
    E --> F["Queue / claim lượt theo conversation"]
    F --> G["Đọc history kèm version và scope"]
    G --> H["ChatModel: call hoặc stream"]
    H --> I{"Commit còn hợp lệ?"}
    I -->|"Không"| J["CONFLICT/FAILED, không ghi đè âm thầm"]
    I -->|"Có"| K["Commit event/message + version, chỉ một lần"]
    K --> L["Gửi sự kiện outbox cập nhật VectorStore"]
    L --> M["Đánh dấu COMPLETED và trả kết quả"]
~~~

Với **streaming**, việc “trả kết quả” trong sơ đồ có thể bắt đầu trước commit; khi đó phải đánh dấu rõ dữ liệu **partial** và cách báo lỗi nếu commit cuối thất bại. Giao thức nào cũng cần quyết định rõ lúc nào user được phép xem/tiếp tục lượt mới.

### 16.1. Invariants nên viết thành tiêu chí kiểm thử

| Invariant | Diễn giải |
|---|---|
| **Không lost update** | Một lượt đã commit không bị lượt khác ghi đè/mất âm thầm |
| **Không duplicate final** | Một `turnId` chỉ có tối đa một final answer được công nhận |
| **Không trộn tenant** | Actor A không đọc/ghi conversation hoặc Document của B |
| **Không stale overwrite** | Writer dựa trên version cũ không thay snapshot mới mà không báo conflict |
| **Không resurrection** | Conversation đã DELETING/DELETED không có message mới từ worker cũ |
| **Có thứ tự có nghĩa** | Event có sequence hoặc branch/parent rõ ràng |
| **Có trạng thái lỗi** | Timeout/cancel/retry không tự biến thành COMPLETED |
| **Có đối soát xuyên kho** | Fact vector trỏ đến nguồn còn được phép và có trạng thái hợp lệ |

**Mức độ nhất quán phải được phát biểu cụ thể.** Ví dụ một trò chuyện thử nghiệm có thể chấp nhận eventual consistency cho semantic memory, nhưng không được chấp nhận việc hiển thị dữ liệu sai tenant.

### 16.2. Tránh gọi mô hình bên trong transaction dài

Không nên:

~~~text
BEGIN TRANSACTION
SELECT ... FOR UPDATE
  -> gọi LLM trong 20–60 giây
  -> gọi tool bên ngoài
  -> ghi dữ liệu
COMMIT
~~~

Thay vào đó, **claim lượt** trong transaction ngắn → gọi model ngoài transaction → **commit có kiểm tra version/lease/state** trong transaction ngắn. Nếu sản phẩm yêu cầu một lượt active mỗi conversation, queue/turn registry sẽ ngăn việc xếp hàng mơ hồ mà không cần giữ row lock trong lúc gọi mạng.

## 17. So sánh lựa chọn lưu trữ và nhất quán

| Nguồn lưu | Có thể thread-safe? | Có thể bảo đảm atomic RMW? | Cần kiểm tra thêm |
|---|---|---|---|
| **ConcurrentHashMap** | Có cho API theo hợp đồng | `compute` theo key; `get + put` không | Một JVM, không có durability |
| **InMemoryChatMemoryRepository** | Dùng ConcurrentHashMap theo tài liệu Spring AI | Không suy ra toàn bộ turn atomic | Hợp đồng add/get/save và window của version |
| **JDBC repository** | DB xử lý concurrent requests | Tùy transaction, khóa và cách repository lưu | Isolation, row lock, conflict, message ordering |
| **Redis repository** | Một lệnh Redis có semantics nguyên tử riêng | Nhiều lệnh cần Lua/transaction/CAS hoặc protocol khác | TTL, key layout, retry, multi-instance |
| **MongoDB repository** | Driver/server xử lý truy cập đồng thời | Atomicity theo mức document/transaction được dùng | Filter version, update document, index |
| **VectorStore** | Có khả năng đọc/ghi đa luồng tùy backend | Không suy ra atomic với ChatMemory | ID/provenance, upsert semantics, delete, filter |
| **Session event store** | Tùy implementation | Có thể thiết kế atomic append/sequence | Turn boundaries, tool events, conflict/transaction |

**Không đánh đồng khả năng của database với hợp đồng Spring AI repository**. PostgreSQL hỗ trợ transactions không có nghĩa mọi lần `ChatMemoryRepository.saveAll` đều tự khóa conversation đúng cách, và Redis hỗ trợ Lua không có nghĩa adapter Spring AI dùng Lua để bảo vệ toàn bộ read–modify–write.

## 18. Kiểm thử đồng thời không phụ thuộc may rủi

Test concurrency chỉ tạo hai thread rồi hy vọng chúng “vừa đúng lúc” chồng lên nhau rất dễ **PASS giả**. Một cách tốt hơn là dùng **`CountDownLatch`**, `CyclicBarrier` hoặc một fake repository có cổng chặn rõ ràng để **ép hai worker cùng đọc snapshot cũ**.

### 18.1. Test chứng minh get–put có lost update

Ví dụ JUnit 5 + AssertJ:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class HistoryAtomicityTest {

    @Test
    void getThenPutCanLoseOneAppend() throws Exception {
        String id = "conversation-test";
        var store = new ConcurrentHashMap<String, List<String>>();
        store.put(id, List.of("seed"));

        var bothHaveRead = new CountDownLatch(2);
        var releaseWrites = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<Void> append = () -> {
            List<String> snapshot =
                    new ArrayList<>(store.get(id));

            bothHaveRead.countDown();
            if (!releaseWrites.await(3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Test synchronization timed out");
            }

            snapshot.add(Thread.currentThread().getName());
            store.put(id, List.copyOf(snapshot));
            return null;
        };

        try {
            Future<Void> a = pool.submit(append);
            Future<Void> b = pool.submit(append);

            assertThat(bothHaveRead.await(3, TimeUnit.SECONDS))
                    .isTrue();

            releaseWrites.countDown();
            a.get(3, TimeUnit.SECONDS);
            b.get(3, TimeUnit.SECONDS);

            // Chỉ có seed + một append cuối:
            // Hai thread đã cùng đọc seed, một update bị mất.
            assertThat(store.get(id)).hasSize(2);
        }
        finally {
            releaseWrites.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

**Tại sao test này có sức thuyết phục?** Hai thread bị chặn ở điểm sau khi đọc, vì thế **chắc chắn chúng cùng dùng danh sách `["seed"]`**. Khi cùng được thả, mỗi thread put một danh sách dài 2; lịch sử cuối chỉ dài 2 thay vì 3. Test không cần gọi ChatModel và không chờ race tự xuất hiện.

Đoạn test này cố ý khẳng định **hậu quả của mã không an toàn**, không phải kiểm thử một yêu cầu production phải cho phép mất dữ liệu.

### 18.2. Test compute giữ đủ cả hai cập nhật

Với `AtomicInMemoryHistoryStore` ở mục 6:

~~~java
@Test
void computeKeepsBothAppends() throws Exception {
    AtomicInMemoryHistoryStore store =
            new AtomicInMemoryHistoryStore();
    store.append("c-01", "seed");

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<?> a = pool.submit(
                () -> store.append("c-01", "from-A"));
        Future<?> b = pool.submit(
                () -> store.append("c-01", "from-B"));

        a.get(3, TimeUnit.SECONDS);
        b.get(3, TimeUnit.SECONDS);

        assertThat(store.get("c-01"))
                .containsExactlyInAnyOrder(
                        "seed", "from-A", "from-B");
    }
    finally {
        pool.shutdownNow();
    }
}
~~~

Đoạn này là phương thức test nằm **trong class có import ở mục 18.1**. Nó kiểm tra **không mất message**, nhưng **không giả định thứ tự A/B** vì hai thread chạy đồng thời. Muốn thứ tự nghiệp vụ xác định cần một giao thức event sequence hoặc queue.

### 18.3. Test CAS phát hiện conflict

Với test PostgreSQL và bảng `app_conversation_snapshot`:

1. Tạo một row `conversationId` với `version=5`.
2. Hai reader cùng lấy snapshot và `expectedVersion=5`.
3. Writer A gọi `saveIfUnchanged(..., 5, nextA)`, kỳ vọng cập nhật thành công.
4. Writer B gọi `saveIfUnchanged(..., 5, nextB)`, kỳ vọng `OptimisticLockingFailureException`.
5. Đọc row cuối: version=6 và `messages_json=nextA`, không âm thầm thành nextB.
6. Đọc lại version=6, tính **nextB mới từ snapshot hiện hành** nếu chính sách cho phép, rồi thử commit lại.

**Lưu ý:** một conflict cũng có thể do sai quyền/ID không tồn tại nếu SQL dùng chung predicate. API nên **không tiết lộ sự tồn tại của conversation khác** trong thông báo lỗi. Ở tầng nghiệp vụ, phân biệt conflict thật với lỗi quyền bằng truy vấn có phân quyền phù hợp và thông báo nhất quán.

### 18.4. Test tích hợp Spring AI bằng ChatModel giả

Trong môi trường test, tạo `ChatClient` có `MessageChatMemoryAdvisor`, `MessageWindowChatMemory` và repository đang đánh giá. Dùng **fake ChatModel** để điều khiển thời điểm trả lời của request A/B:

~~~text
Given conversation C có [U1,A1]
When A và B cùng đi qua Memory Advisor
And fake ChatModel chặn cả hai tại thời điểm đã nhận prompt
Then kiểm tra mỗi prompt dựa trên snapshot nào
When mở chặn cho B rồi A
Then đọc lại repository và kiểm tra:
  - không mất message đã commit
  - không ghi hai final responses cho cùng turnId
  - xử lý đúng phiên bản/ngữ cảnh stale
  - lịch sử có thứ tự nhất quán theo policy
~~~

Đừng hard-code giả định **một request luôn gọi repository.get hoặc add đúng một lần**; số thao tác phụ thuộc Advisor, phiên bản Spring AI và đường call/stream. Thay vào đó, so sánh baseline một request với tình huống đồng thời và xác minh **invariants**.

### 18.5. Test hai instance và nhiều backend

Các ca nên có:

| Ca | Thiết lập | Kỳ vọng |
|---|---|---|
| Hai JVM cùng conversation ID | Hai application context/instance, cùng JDBC | Cơ chế CAS/DB lock chống lost update |
| Một JVM nhiều thread | Dùng Map chung | compute giữ đủ message |
| Writer bypass khóa JVM | Một đường ghi trực tiếp repository | Test cho thấy khóa cục bộ không bao phủ writer đó |
| Redis multi-instance | Hai service cùng key, retry xen kẽ | Không giả định atomic toàn lượt nếu thiếu protocol |
| CAS conflict | Hai writer dùng cùng version | Một thành công, một được báo conflict |
| Streaming cancel | Fake Flux phát vài chunk rồi cancel | Không đánh dấu turn COMPLETED sai |
| Hai subscriptions | Cùng cold Flux bị subscribe hai lần | Đếm attempts và kiểm tra idempotency |
| Tool retry | Gọi cùng tool với cùng operation key | Không phát sinh hành động bên ngoài hai lần |
| Xóa giữa model call | Chuyển DELETING trước khi response A về | Không có message bị ghi lại sau khi xóa |
| Vector index lỗi | Outbox đã commit nhưng index chưa xong | Retry/đối soát không tạo fact trùng vô hạn |

Các integration test có thể cần Testcontainers hoặc backend test thật. **Đừng thay bằng unit test RAM rồi kết luận SQL isolation, Redis Lua hoặc phân tán đã an toàn**.

## 19. Giám sát và xử lý sự cố

Khi lỗi chỉ xảy ra dưới tải, quan sát những thông số giúp phân biệt nguyên nhân:

| Metric/log an toàn | Ý nghĩa |
|---|---|
| `conversation_id` dạng correlation ID được bảo vệ | Liên kết sự kiện cùng cuộc hội thoại trong log có quyền |
| `turn_id`, `attempt_id` | Phân biệt lượt logic với lần thực thi |
| `parent_version`, `committed_version` | Nhận diện ngữ cảnh stale hoặc conflict |
| `cas_conflict_total` | Tần suất conflict khi commit |
| `turn_duplicate_suppressed_total` | Lượt retry được dedup |
| `active_turns_per_conversation` | Có bao nhiêu lượt chồng lấn một ID |
| `memory_reads/writes` | Nhận diện tác động lặp từ Advisor/Flux |
| `stream_cancel/error/complete` | Phân biệt vòng đời streaming |
| `queue_wait_seconds` | Độ trễ do serialize turns |
| `vector_outbox_lag_seconds` | Độ trễ đồng bộ semantic memory |
| `write_after_delete_rejected_total` | Phát hiện writer cũ bị chặn |

Không log **nguyên transcript, prompt hệ thống, API key, kết quả công cụ nhạy cảm hoặc embedding** để sửa một lỗi đồng thời. Dùng ID/metric tổng hợp và dữ liệu giả trong môi trường test.

### 19.1. Bảng xử lý lỗi thường gặp

| Triệu chứng | Nhầm lẫn/nguyên nhân | Hướng xử lý |
|---|---|---|
| ConcurrentHashMap được dùng nhưng vẫn thiếu message | get–modify–put không atomic | Dùng compute một key hoặc protocol DB |
| Số message đúng nhưng câu trả lời B không hiểu A | Hai model calls đọc cùng history cũ | Serialize turns, parentVersion, retry có chính sách |
| Khóa `synchronized` vẫn mất update khi scale pod | Khóa chỉ ở JVM | Dùng DB/CAS/queue phân tán |
| `@Transactional` vẫn không đồng bộ Redis | Transaction JDBC không bao Redis | Outbox/compensation hoặc protocol tương ứng |
| Một UPDATE fail nhưng API vẫn trả 200 | Bỏ qua số rows=0 khi CAS | Bắt conflict, không báo commit giả |
| Retry sau lỗi tạo câu trả lời mới | Retry model thay vì chỉ retry transaction | Turn/attempt ID, budget và UI contract |
| Một response stream được ghi hai lần | Hai subscribers hoặc retry | Một subscriber chính, idempotency |
| History chỉ còn một message gần nhất | Lost update, window eviction hoặc TTL | Kiểm tra từng tầng, đừng mặc định nguyên nhân |
| Tool thực thi hai lần dù history chỉ lưu một | Công cụ ngoài transaction | Idempotency tại tool và turn |
| Xóa rồi message xuất hiện lại | Writer đến muộn | State + fencing/điều phối in-flight turn |
| VectorStore có fact chưa commit | Index trước khi transaction nguồn hoàn tất | Outbox và provenance |
| Người dùng thấy history của người khác | Thiếu ownership check conversation ID | Kiểm tra ACL trước mọi memory/retrieval |

**Chẩn đoán theo tầng:** nếu số message bị thiếu, kiểm tra write protocol; nếu tất cả message tồn tại nhưng nghĩa của câu trả lời sai, kiểm tra history snapshot và order; nếu lặp hành động, kiểm tra retry/subscription/idempotency; nếu rò rỉ dữ liệu, kiểm tra owner/tenant ACL chứ không chỉ đồng thời.

## 20. Bài thực hành

### Bài 1 — Tìm điểm không nguyên tử

Cho code:

~~~java
List<String> messages = store.get(conversationId);
List<String> next = new ArrayList<>(messages);
next.add(newMessage);
store.put(conversationId, List.copyOf(next));
~~~

Hãy vẽ một interleaving của hai thread khiến mất một update. Giải thích tại sao mỗi `get` và `put` của ConcurrentHashMap đúng hợp đồng mà kết quả cuối vẫn sai.

**Tiêu chí đạt:** xác định được bước đọc chung snapshot và hai lần ghi đè.

### Bài 2 — Chuyển sang compute

Viết một `AtomicInMemoryHistoryStore` chỉ dùng `compute` để thêm message, lưu danh sách bất biến. Cho 10 thread cập nhật một conversation ID rồi đếm message.

**Tiêu chí đạt:** đủ các message; không phụ thuộc thứ tự thread; không gọi I/O bên trong remapping.

### Bài 3 — Atomicity và thread safety khác durability

Giả sử lưu lịch sử bằng ConcurrentHashMap.compute và ứng dụng restart. Hãy giải thích vì sao cập nhật có thể atomic và thread-safe **trước restart** nhưng dữ liệu vẫn mất.

**Tiêu chí đạt:** phân biệt atomicity/thread safety với persistence/durability.

### Bài 4 — Optimistic locking

Tạo bảng snapshot có `version`; viết lệnh `UPDATE ... WHERE version=?`. Chạy hai writer cùng đọc version cũ.

**Tiêu chí đạt:** không có ghi đè im lặng; một writer phải nhận conflict và có chính sách xử lý.

### Bài 5 — Đánh giá nội dung từ ngữ cảnh cũ

Hai request A/B cùng đọc history version 7 và tạo hai câu trả lời. A commit trước thành version 8. B nhận CAS conflict.

**Yêu cầu:** giải thích tại sao không nên chỉ ghi lại câu trả lời B đã sinh từ version 7; đề xuất retry model hoặc tạo nhánh độc lập.

**Tiêu chí đạt:** phân biệt data loss với stale contextual answer.

### Bài 6 — Session/turn queue

Thiết kế state machine cho một cuộc hội thoại chỉ cho phép một lượt RUNNING, nhiều lượt ACCEPTED xếp hàng và một lượt COMPLETED. Giải thích cách recover sau worker crash.

**Tiêu chí đạt:** không giữ transaction SQL xuyên mạng, có lease hoặc ownership và retry an toàn.

### Bài 7 — Tool calling và idempotency

Một tool giả lập đặt hàng nhận operation ID. Client timeout rồi retry cùng `turnId`. Thiết kế cơ chế để không tạo hai đơn hàng.

**Tiêu chí đạt:** tool service có idempotency theo operation ID, không chỉ dựa vào ChatMemory.

### Bài 8 — Dọn dữ liệu khi có request đang chạy

Cho lượt AI chạy 20 giây; sau giây thứ 5, người dùng xóa conversation. Hãy thiết kế các bước chặn lượt mới, hủy/đợi writer cũ và dọn history/vector.

**Tiêu chí đạt:** không có write-after-delete; có kiểm tra quyền và trạng thái conversation ở thời điểm cần thiết.

### Bài 9 — Đánh giá nhiều instance

Khởi tạo hai instance ứng dụng chia sẻ JDBC memory repository. Chạy đồng thời hai lượt cùng ID, ghi lại prompt snapshot, kết quả lưu và số xung đột.

**Tiêu chí đạt:** không coi khóa JVM là biện pháp đủ; giải thích rõ mức bảo đảm của JDBC adapter được kiểm thử.

## 21. Câu hỏi tự kiểm tra

1. Thread safety khác atomicity ở điểm nào?
2. `ConcurrentHashMap.get()` và `put()` thread-safe có làm `get → modify → put` thành atomic không?
3. Vì sao `List.copyOf` giúp tránh shared mutation nhưng chưa chữa lost update?
4. `compute` bảo vệ phạm vi nào: một key, toàn Map, hay toàn hệ thống phân tán?
5. Vì sao không nên gọi ChatModel hoặc I/O chậm trong `compute`?
6. Khóa `synchronized` của một bean có bảo vệ request chạy trên pod khác không?
7. Thread-safe có tự bảo đảm dữ liệu sống qua restart không?
8. Lost update và stale contextual answer khác nhau như thế nào?
9. Một SQL `UPDATE count = count + 1` có ưu thế gì so với SELECT rồi UPDATE?
10. Optimistic locking phát hiện conflict bằng điều kiện gì?
11. Vì sao CAS conflict của một câu trả lời AI không luôn sửa được bằng retry SQL?
12. `SELECT FOR UPDATE` khóa gì, trong bao lâu và khi nào nên tránh?
13. Vì sao không giữ transaction database trong khi gọi model 30 giây?
14. `@Transactional` có bao trùm JDBC + Redis + VectorStore mặc định không?
15. Append-only event log có tự bảo đảm model B đã đọc câu trả lời A không?
16. Vì sao event_seq không nên tính đơn giản bằng `MAX(seq)+1` khi có concurrency?
17. `turnId`, `attemptId` và `conversationId` khác nhau ra sao?
18. Vì sao unique idempotency key chưa đủ nếu hai worker vẫn thực thi cùng turn?
19. Cold Flux bị subscribe hai lần có thể ảnh hưởng thế nào tới ChatMemory?
20. Tool gọi side effect có được bảo vệ bởi transaction của ChatMemory không?
21. Làm sao ngăn AssistantMessage ghi lại sau khi conversation đã bị xóa?
22. Vì sao vector memory không được xem là nguồn thứ tự sự kiện chính xác?
23. Test dùng CountDownLatch có lợi thế gì so với test chạy hai thread ngẫu nhiên?
24. Invariants quan trọng nhất của một cuộc hội thoại nhiều tenant là gì?

## 22. Tổng kết

**An toàn luồng** nói về việc các thao tác đồng thời tuân thủ hợp đồng của cấu trúc hay API; **tính nguyên tử của đọc–sửa–ghi** nói về việc cả phép biến đổi nghiệp vụ có được bảo vệ như một đơn vị hay không. Một `ConcurrentHashMap` có thể hoàn toàn thread-safe trong khi `get → copy → append → put` vẫn mất message. `compute` sửa được phạm vi **một key trong một JVM**, nhưng không thay thế cơ chế đồng bộ đa instance, transaction hoặc giao thức lượt hội thoại.

Với **Spring AI ChatMemory và ChatMemoryRepository**, cần nhìn xa hơn một lần `get`/`add`: **MessageWindowChatMemory** quản lý cửa sổ, Memory Advisor tham gia chuỗi request/response, ChatModel xử lý bất đồng bộ, và nhiều lượt có thể dùng **snapshot cũ** ngay cả khi repository không mất dữ liệu. Khi cần nhất quán mạnh, hãy xác định invariants, chọn **CAS/version, transaction/row lock, append-only event log hoặc queue theo conversation ID**, đồng thời xử lý **turnId, idempotency, streaming, tool calling và xóa dữ liệu**.

**Không có kỹ thuật concurrency nào tự tạo quyền truy cập.** Mọi request vẫn phải xác minh actor/tenant và conversation ID trước khi truy xuất lịch sử hoặc Document. Với ứng dụng Spring AI 2.1 trở lên, ưu tiên đánh giá **Session Memory** được khuyến nghị; dù thay API bộ nhớ, các nguyên tắc về tính nguyên tử, thứ tự, quyền và nhất quán xuyên backend vẫn giữ nguyên.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): ChatMemory, MessageWindowChatMemory, InMemoryChatMemoryRepository và phạm vi conversation ID.
- [Spring AI Reference — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): thay ChatMemory legacy bằng Session Memory theo hướng event log.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Memory Advisor, cấu hình ChatClient và các lượt call/stream.
- [Java SE 21 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): hợp đồng thread safety, compute nguyên tử theo key và giới hạn remapping.
- [Java SE 21 — AtomicInteger](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): phép cập nhật atomic đơn giản.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation levels và xử lý serialization conflicts.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): `SELECT FOR UPDATE`, khóa row và thời hạn transaction.
- [Project Reactor — Hot versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html): subscription và khả năng chạy lại nguồn.




