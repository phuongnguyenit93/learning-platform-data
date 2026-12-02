# Retry, timeout và nguy cơ tạo thông điệp trùng

> **Chương:** Nhất quán dữ liệu  
> **Phạm vi:** Spring AI Memory Advisors — xử lý lỗi và yêu cầu gửi lại trong ứng dụng dùng `ChatClient`, `ChatMemory`, `ChatMemoryRepository` và các Advisor. Trọng tâm là xác định một lượt hội thoại đã **thực sự được xử lý/ghi hay chưa**, ngăn sinh thông điệp lặp, bảo vệ lịch sử giữa các conversation, và kiểm soát tính nhất quán khi có streaming, `VectorStore` hoặc tool gây tác dụng phụ.

## Mục tiêu học tập

Người dùng gửi “Hãy giải thích Redis memory”, chờ 20 giây rồi thấy thông báo timeout. Họ bấm **Thử lại**. Liệu đây là lần gọi model đầu tiên, hay lần thứ hai? Trước khi timeout, model có thể đã trả lời, Memory Advisor có thể đã ghi cặp user/assistant, còn HTTP response chỉ bị mất trên đường về.

Nếu không phân biệt những khả năng đó, thao tác retry dễ làm history chứa:

```text
USER:      Hãy giải thích Redis memory.
ASSISTANT: Redis có thể lưu trạng thái...
USER:      Hãy giải thích Redis memory.   <-- cùng một lượt nghiệp vụ bị chạy lại
ASSISTANT: Redis thường được dùng...    <-- phản hồi mới, không phải bản cũ
```

Trong học phần này, bạn sẽ:

1. Phân biệt **request HTTP**, **lượt hội thoại logic**, **model invocation** và **bản ghi trong repository**.
2. Biết vì sao timeout không cho biết thao tác đã thành công hay thất bại ở hệ thống phía sau.
3. Thiết kế khóa idempotency/`turnId` và trạng thái xử lý bền vững để phát hiện retry.
4. Phân tích ba dạng trùng: bản ghi trong memory, nội dung chèn lặp vào prompt và tool/Vector Store side effect bị lặp.
5. Chọn retry an toàn cho lỗi tạm thời với backoff/jitter, deadline và giới hạn số lần; không dùng `retryWhen` vô điều kiện quanh cả lời gọi LLM.
6. Xử lý nhiều request cùng `conversationId`, hủy streaming và yêu cầu xóa dữ liệu đang chạy.
7. Xây bài kiểm thử lỗi giả lập tại từng điểm: trước khi gọi model, sau khi model trả lời, trong lúc ghi memory và sau khi commit nhưng trước khi trả HTTP.

**Giới hạn kỹ thuật:** các ví dụ mô tả Spring AI với `MessageChatMemoryAdvisor` và `MessageWindowChatMemory` theo những phiên bản còn hỗ trợ API này. Hành vi ghi memory, streaming và bộ Advisor mặc định có thể thay đổi theo phiên bản. Các interface quản lý lượt như `TurnLedger`, `ConversationGate` là **hợp đồng do ứng dụng tự thiết kế**, không phải chức năng idempotency có sẵn của Spring AI.

## 1. Xác định “một lượt” trước khi nói về trùng

Trong một hệ thống chat, bốn đối tượng có thể mang các ID khác nhau:

| Đối tượng | ID minh họa | Ý nghĩa |
| --- | --- | --- |
| Hội thoại | `conversationId = c-17` | Nơi chứa mạch lịch sử |
| Lượt logic | `turnId = t-42` | Một hành động hỏi–đáp mà người dùng muốn thực hiện **một lần** |
| Request truyền tải | `httpRequestId = req-003` | Một lần gửi qua HTTP; retry tạo request ID mới |
| Lời gọi tới model | `modelAttemptId = ai-002` | Một lần gọi nhà cung cấp mô hình; một lượt có thể phát sinh nhiều attempts |

Ví dụ:

```text
conversationId: c-17
turnId:         t-42

HTTP request #1: req-001
  model invocation: ai-001
  client timeout

HTTP request #2: req-002      (retry cùng lượt)
  turnId vẫn là t-42
  KHÔNG tự động tạo model invocation ai-002
  trước khi xác định trạng thái lượt t-42.
```

**Cùng nội dung text chưa chắc là lượt trùng.** Người dùng có thể hỏi “Tiếp tục” hai lần vào hai thời điểm, mỗi lần có `turnId` khác nhau và ý nghĩa khác nhau. Ngược lại, một request gửi lại có thể thay đổi khoảng trắng hoặc metadata nhưng vẫn là retry của một hành động logic; cần kiểm tra quy ước fingerprint thay vì chỉ dùng `String.equals(...)`.

### 1.1. Ba lớp nhất quán cần xem xét

| Lớp | Câu hỏi cần trả lời | Đơn vị kiểm soát |
| --- | --- | --- |
| **Giao thức/API** | Client gửi lại có tạo thêm một lượt không? | `turnId`, idempotency key, request fingerprint |
| **Ngữ cảnh và memory** | Câu hỏi/đáp có lưu hoặc chèn vào prompt nhiều lần không? | `ChatMemory`, `ChatMemoryRepository`, chính sách Advisor |
| **Tác dụng phụ ngoài** | Tool, index vector, email, đơn hàng có chạy hai lần không? | Transaction/unique key/idempotency của từng hệ thống |

Không có một khóa chung nào tự động làm ba lớp trở nên exactly-once. Cần xác định **nơi tạo bản ghi, thời điểm commit và cách retry** của mỗi lớp.

## 2. Timeline: timeout có thể xảy ra ở nhiều vị trí

Một lượt điển hình:

```mermaid
sequenceDiagram
    participant Client as Trình duyệt
    participant API as Backend API
    participant Advisor as Memory Advisor
    participant Repo as ChatMemoryRepository
    participant Model as ChatModel / Provider

    Client->>API: POST /chat (conversationId, turnId)
    API->>API: Xác thực + kiểm tra quyền + claim lượt
    API->>Advisor: ChatClient request
    Advisor->>Repo: Đọc history
    Repo-->>Advisor: History
    Advisor->>Model: Gửi prompt
    Model-->>Advisor: Assistant response
    Advisor->>Repo: Cập nhật history theo implementation
    Repo-->>Advisor: Ack
    Advisor-->>API: Kết quả
    API->>API: Ghi trạng thái lượt COMPLETED
    API-->>Client: Trả response
```

Hãy đánh dấu các điểm lỗi:

| Điểm lỗi | Điều đã chắc chắn? | Điều còn chưa chắc? |
| --- | --- | --- |
| A — trước khi backend nhận request | Có thể chưa làm gì | Request có tới server hay không nếu mạng lỗi mơ hồ |
| B — sau khi claim `turnId`, trước model | Có bản ghi lượt đang chạy | Đã đọc memory/đã gửi model hay chưa |
| C — request đã gửi provider nhưng client của provider timeout | Model có thể đang hoặc đã xử lý | Có sinh/thu phí/tạo response không |
| D — model trả response, ghi memory gặp timeout | Model đã tạo output | Repository đã commit hay chưa |
| E — memory đã commit, API ghi ledger hoặc trả HTTP lỗi | History có thể đã được lưu | Client có nhận kết quả và ledger đã cập nhật không |
| F — client đã nhận một phần stream rồi ngắt | Một số chunk đã hiển thị | Provider còn chạy hay memory đã lưu phần nào |

**Kết luận cốt lõi:** timeout là sự kiện “bên chờ **không nhận được kết quả đúng hạn**”, không phải bằng chứng “bên thực hiện **chưa làm gì**”. Hệ thống muốn retry an toàn phải xử lý trạng thái **không xác định** (in-doubt/unknown outcome).

### 2.1. Lỗi trước khi gửi khác lỗi sau khi gửi

Nếu biết chắc request bị từ chối **trước khi** gọi provider và trước mọi thay đổi bền vững, có thể thử lại lượt logic mà không nhân đôi model call. Nhưng lỗi ở ranh giới network khiến bạn **không biết chắc** provider có nhận lệnh hay chưa. Khi đó không được mặc định lỗi là “chưa thực hiện”.

Điều này tương tự gọi API thanh toán: việc client không nhận response không chứng minh giao dịch chưa được xử lý. LLM có thể không tạo side effect nghiệp vụ như thanh toán, nhưng **vẫn phát sinh chi phí**, các tool gọi trong vòng xử lý có thể tạo tác dụng phụ và Memory Advisor có thể ghi lại lượt.

## 3. Ba dạng “trùng” trong Spring AI

### 3.1. Trùng bản ghi tại repository

Ứng dụng gọi `ChatMemory.add(...)` thủ công trước/sau khi dùng client có `MessageChatMemoryAdvisor`, hoặc xử lý lại cùng `turnId` sau timeout. Kết quả có thể có hai bản `UserMessage` hoặc `AssistantMessage` cho cùng lượt.

```text
Kho memory:
  U1, A1,
  U2, A2,
  U2, A2       <-- do retry, import hoặc hai nơi ghi
```

Nếu memory dùng cửa sổ theo số message, các bản trùng chiếm vị trí và đẩy context hữu ích cũ ra sớm. Lượt kế tiếp có thể đưa các bản trùng đó vào prompt, tăng token và gây nhiễu.

### 3.2. Trùng trong prompt nhưng repository không trùng

Service tự gọi `chatMemory.get(id)` để truyền `.messages(history)` **và** dùng một `ChatClient` đã gắn `MessageChatMemoryAdvisor`. Advisor có thể chèn lại cùng lịch sử vào request.

```java
// MẪU CÓ NGUY CƠ NHÂN ĐÔI NGỮ CẢNH:
List<Message> history = chatMemory.get(conversationId);

String answer = advisedChatClient.prompt()
    .messages(history)
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Memory có thể vẫn chứa mỗi message một lần, nhưng prompt đến model chứa hai bản. **Đọc `ChatMemory.get(id)` thôi không thể loại trừ lỗi này**: cần quan sát message cuối được gửi tới model bằng test double/tracing có kiểm soát.

### 3.3. Trùng tác dụng phụ ngoài memory

Lặp một `ChatClient` request có thể:

- Gọi model hai lần và bị tính phí hai lần.
- Chạy tool như gửi email, tạo ticket hay cập nhật đơn hàng hai lần.
- Ghi hai document có nội dung gần giống nhau vào `VectorStore`.
- Phát hai response khác nhau về cùng một câu hỏi nếu model sinh không xác định.
- Gửi thông báo, event hoặc metric “hoàn thành” nhiều lần.

Loại này không thể giải quyết bằng cách chỉ xóa message trùng trong `ChatMemoryRepository`. Phải áp dụng idempotency ở **từng nguồn tác dụng phụ**.

## 4. Trạng thái bền vững của một lượt hội thoại

Muốn client retry mà không tạo lượt mới, backend cần một **turn ledger** riêng lưu trạng thái theo khóa nghiệp vụ.

| Trạng thái mẫu | Ý nghĩa | Phản ứng với request retry cùng key |
| --- | --- | --- |
| `IN_PROGRESS` | Lượt đã được claim, chưa xác định kết quả cuối | Trả “đang xử lý”, chờ có giới hạn hoặc cung cấp URL theo dõi |
| `COMPLETED` | Lượt đã hoàn thành theo định nghĩa commit của ứng dụng | Trả lại **kết quả đã lưu**, không gọi model lần nữa |
| `FAILED_BEFORE_DISPATCH` | Đã xác minh chưa gửi provider/tool, chưa có side effect | Có thể tái xử lý qua bước claim mới có điều kiện |
| `INDETERMINATE` | Có thể đã sinh output/ghi history nhưng chưa chứng minh kết quả | Đối soát; **không tự gọi lại model** |
| `CANCELLED` | Người dùng đã yêu cầu dừng hoặc kết nối bị hủy | Xác minh upstream/commit thực tế trước khi cho retry |

Đây là các **trạng thái ứng dụng đề xuất**, không phải enum tích hợp sẵn trong Spring AI. Một số hệ thống có thể bổ sung `FAILED_FINAL`, `WAITING_FOR_TOOL`, `PARTIAL`, `EXPIRED` hoặc trạng thái giải quyết xung đột.

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Claim turnId nguyên tử
    IN_PROGRESS --> COMPLETED: Kết quả/commit đã xác minh
    IN_PROGRESS --> FAILED_BEFORE_DISPATCH: Chắc chắn chưa gửi tới bên ngoài
    IN_PROGRESS --> INDETERMINATE: Timeout/lỗi sau dispatch
    IN_PROGRESS --> CANCELLED: Hủy, kết quả cần xác minh
    FAILED_BEFORE_DISPATCH --> IN_PROGRESS: Retry hợp lệ, claim mới
    INDETERMINATE --> COMPLETED: Đối soát thấy đã commit
    INDETERMINATE --> IN_PROGRESS: Chỉ khi chứng minh an toàn + claim/fence mới
    CANCELLED --> COMPLETED: Đối soát thấy đã hoàn tất
    CANCELLED --> INDETERMINATE: Chưa rõ downstream
```

### 4.1. Điểm commit nào được gọi là COMPLETED?

Ứng dụng phải quyết định rõ. Ví dụ cam kết “lượt hoàn thành khi cả câu trả lời lẫn memory đã lưu” đòi hỏi:

1. Có câu trả lời assistant cuối cùng.
2. Memory/repository đã xác nhận ghi theo chính sách.
3. Turn ledger có thể trả lại kết quả cho retry.

Nếu ghi history thành công nhưng turn ledger chưa được cập nhật, trạng thái tạm thời vẫn có thể **không xác định**. Nếu ledger báo `COMPLETED` trước khi memory ghi thành công, retry có thể thấy câu trả lời nhưng lượt sau lại không có ngữ cảnh. Muốn tránh, cần thiết kế ranh giới commit/đối soát, không chỉ đổi thứ tự hai dòng code.

**Không có giao dịch phân tán tự động** giữa HTTP client, ChatModel, ChatMemoryRepository, Vector Store và các tool. “Exactly once” ở quy mô toàn luồng cần nhiều điều kiện hơn một bảng turn_id.

## 5. Thiết kế khóa idempotency có phạm vi đúng

### 5.1. Khóa của một lần hỏi logic

Một thiết kế thường dùng:

```text
idempotencyScope = tenantId + ownerId + conversationId + turnId

requestFingerprint = hash(
  normalizedUserInput,
  modelRoute,
  relevantRequestOptions,
  semanticVersion
)
```

`turnId` do phía client hoặc server tạo một lần cho **hành động logic** và giữ nguyên khi retry. Nếu người dùng chủ động đặt câu hỏi mới, dù text giống hệt, đó là `turnId` mới.

`requestFingerprint` dùng phát hiện **tái sử dụng key với nội dung khác**, không dùng để tự quyết định “hai câu giống nhau là một lượt”. Chính sách normalize phải cẩn thận: cắt mất khoảng trắng hoặc media metadata có thể thay đổi ý nghĩa. Với ảnh/audio, fingerprint cần tính theo tham chiếu/định danh nội dung đã kiểm chứng, không chỉ text.

### 5.2. Một bảng turn ledger minh họa

```sql
-- DDL minh họa; điều chỉnh cú pháp/kiểu/index cho database thực tế.
CREATE TABLE chat_turn (
    tenant_id         VARCHAR(100) NOT NULL,
    owner_id          VARCHAR(100) NOT NULL,
    conversation_id   VARCHAR(160) NOT NULL,
    turn_id           VARCHAR(160) NOT NULL,
    request_hash      VARCHAR(128) NOT NULL,
    status            VARCHAR(32)  NOT NULL,
    fence_token       BIGINT       NOT NULL,
    answer_ref        VARCHAR(255),
    started_at        TIMESTAMP    NOT NULL,
    updated_at        TIMESTAMP    NOT NULL,
    PRIMARY KEY (
        tenant_id, owner_id, conversation_id, turn_id
    )
);
```

Điểm cốt lõi là **unique constraint ở tầng database**. Đoạn code `if (!exists) insert` trong hai câu lệnh tách rời không chống được hai request đến đồng thời. Một thao tác claim phải nguyên tử (insert có unique key, compare-and-set hoặc transaction tương đương).

Không bao giờ lấy `tenantId/ownerId` từ chuỗi client tự khai để cấp quyền. Backend lấy danh tính đã xác thực, kiểm tra owner của `conversationId`, rồi mới thực hiện claim.

### 5.3. Bốn kết quả của claim

| Kết quả | Điều kiện | API nên làm |
| --- | --- | --- |
| `STARTED` | Chưa có key, claim thành công | Một worker được quyền bắt đầu xử lý lượt |
| `RUNNING` | Key tồn tại và đang xử lý | Không tạo model invocation mới; cho client theo dõi |
| `COMPLETED` | Key đã hoàn tất | Trả cached/result reference đã kiểm chứng |
| `CONFLICT` | Cùng key nhưng fingerprint khác | Trả lỗi nghiệp vụ, chẳng hạn HTTP 409 |

Với lượt `INDETERMINATE` cần thêm kết quả `REQUIRES_RECONCILIATION` thay vì đánh đồng với `STARTED`. Nếu turn đã `CANCELLED`, chính sách nghiệp vụ phải quyết định nó được tiếp tục, xem lại phần đã phát, hay khởi tạo một lượt mới.

**Dùng đúng thứ tự:** xác thực chủ sở hữu → kiểm tra conversation còn hoạt động → claim ID nguyên tử → kiểm soát xử lý cùng conversation → gọi Advisor/Model → đối soát commit → trả kết quả.

## 6. Ví dụ Java: chặn retry trước ChatClient

Ví dụ này tập trung vào điều phối ở tầng ứng dụng. Các kiểu như `TurnLedger`, `ConversationGate` và `ConversationAccess` **không thuộc Spring AI**, phải được triển khai bằng database/coordinator phù hợp.

### 6.1. Contract claim rõ ràng

```java
// Java 21: các record/sealed interface do ứng dụng định nghĩa.
sealed interface TurnClaim
        permits Started, Running, Completed, Conflict, Unresolved {}

record Started(long fence) implements TurnClaim {}
record Running() implements TurnClaim {}
record Completed(String answer) implements TurnClaim {}
record Conflict() implements TurnClaim {}
record Unresolved() implements TurnClaim {}

interface TurnLedger {
    // Nguyên tử theo (ownerId, conversationId, turnId) trong namespace tenant.
    TurnClaim claim(String ownerId, String conversationId,
                    String turnId, String requestHash);

    // Ghi COMPLETED chỉ khi fence còn là chủ sở hữu hợp lệ.
    void completeIfOwned(String ownerId, String conversationId,
                         String turnId, long fence, String answer);

    // KHÔNG ghi đè một lượt đã COMPLETED thành INDETERMINATE.
    void markIndeterminateIfOwned(String ownerId, String conversationId,
                                  String turnId, long fence);
}

interface ConversationAccess {
    void requireWritableByOwner(String ownerId, String conversationId);
}

interface ConversationGate {
    // Scope đóng khi permit được giải phóng; phải hỗ trợ multi-instance nếu cần.
    AutoCloseable acquire(String conversationId);
}
```

Trong multi-tenant production, `tenantId` cũng phải là một phần của mỗi thao tác, không chỉ cột trong DB. Ví dụ rút gọn giả định `ownerId` đã được namespace toàn cục hóa và xác minh; cách tốt hơn là truyền đối tượng `AuthorizedConversation` mang cả tenant/owner/ID do backend xác thực.

### 6.2. Service điều phối một lượt

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

// Mẫu kiến trúc. Các method hỗ trợ thuộc ứng dụng tự triển khai.
final class IdempotentChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;
    private final TurnLedger ledger;
    private final ConversationGate gate;

    IdempotentChatService(ChatClient chatClient,
                          ConversationAccess access,
                          TurnLedger ledger,
                          ConversationGate gate) {
        this.chatClient = chatClient;
        this.access = access;
        this.ledger = ledger;
        this.gate = gate;
    }

    String ask(String authenticatedOwnerId,
               String conversationId,
               String turnId,
               String question,
               String requestHash) throws Exception {

        access.requireWritableByOwner(
            authenticatedOwnerId, conversationId);

        TurnClaim claim = ledger.claim(
            authenticatedOwnerId, conversationId, turnId, requestHash);

        if (claim instanceof Completed done) {
            return done.answer();
        }
        if (claim instanceof Conflict) {
            throw new IllegalStateException(
                "turnId đã dùng với nội dung request khác");
        }
        if (claim instanceof Running) {
            throw new IllegalStateException(
                "Lượt đã được tiếp nhận, hãy truy vấn trạng thái");
        }
        if (claim instanceof Unresolved) {
            throw new IllegalStateException(
                "Kết quả chưa rõ; phải đối soát trước khi retry");
        }

        Started started = (Started) claim;
        try (AutoCloseable permit = gate.acquire(conversationId)) {
            // Kiểm tra lần nữa sau khi chờ gate.
            access.requireWritableByOwner(
                authenticatedOwnerId, conversationId);

            String answer = chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();

            // Phải phản ánh định nghĩa commit nghiệp vụ.
            ledger.completeIfOwned(
                authenticatedOwnerId, conversationId,
                turnId, started.fence(), answer);
            return answer;
        } catch (Exception problem) {
            // Bảo thủ vì model/Advisor/repository có thể đã chạy.
            ledger.markIndeterminateIfOwned(
                authenticatedOwnerId, conversationId,
                turnId, started.fence());
            throw problem;
        }
    }
}
```

**Điểm quan trọng của ví dụ:**

1. Hai HTTP request cùng `turnId` không được tự động chạy `ChatClient` hai lần, nhờ claim nguyên tử.
2. `Completed` trả lời từ kết quả đã lưu, không gọi lại model.
3. `Running/Unresolved` không giả định lần trước đã thất bại.
4. `ConversationGate` bảo vệ thứ tự các lượt khác nhau cùng conversation.
5. `fence` giúp ngăn một worker đã mất quyền ghi kết quả đè worker mới nếu triển khai thực sự kiểm tra token.
6. `markIndeterminateIfOwned` phải là cập nhật có điều kiện, **không** làm trạng thái quay lùi từ `COMPLETED`.

**Giới hạn cố ý của ví dụ:** `chatClient.prompt().call()` và `ledger.completeIfOwned(...)` không nằm trong một distributed transaction. Nếu Memory Advisor đã ghi rồi ledger ghi thất bại, trạng thái có thể `INDETERMINATE`. Service ở trên **chặn retry mù**, nhưng chưa chứng minh “exactly-once memory write”. Cần quy trình đối soát và có thể cần tái thiết kế đường ghi như mục 13. `requestHash` phải được server tính/kiểm tra một cách nhất quán; không dùng một giá trị giả do client tự khai.

### 6.3. Controller và mã phản hồi

Một API có thể nhận:

```json
{
  "conversationId": "c-17",
  "turnId": "t-42",
  "question": "Giải thích ChatMemoryRepository bằng ví dụ Java"
}
```

Người dùng được xác thực ở backend; không nhận owner/tenant từ request body làm cơ sở cấp quyền.

Gợi ý hành vi:

| Tình trạng | Hướng trả API minh họa |
| --- | --- |
| Claim mới và hoàn thành | HTTP 200 kèm câu trả lời + `turnId` |
| Retry của `COMPLETED` | HTTP 200 cùng kết quả đã lưu |
| Cùng key vẫn `IN_PROGRESS` | HTTP 202 + endpoint kiểm tra trạng thái hoặc HTTP 409 theo hợp đồng |
| Cùng key, payload khác | HTTP 409 Conflict |
| Chưa rõ có side effect | HTTP 202/409 kèm trạng thái “đang đối soát” |
| Quá tải/rate limit | HTTP 429 hoặc 503, `Retry-After` nếu có thể xác định |

Đây là lựa chọn thiết kế API, không phải quy định cố định mà Spring AI áp dụng. Điều quan trọng là **không tuyên bố kết quả đã thất bại/chưa chạy** khi backend không có bằng chứng.

## 7. Memory Advisor và sự khác biệt giữa ghi tự động/ghi thủ công

`MessageChatMemoryAdvisor` thường:

1. Đọc lịch sử theo `ChatMemory.CONVERSATION_ID` trước lời gọi.
2. Bổ sung history vào prompt.
3. Tương tác với `ChatMemory` để lưu thông điệp liên quan đến lượt xử lý, theo implementation.

Nếu service đã có Advisor, **không tự thêm cùng một cặp message bằng `ChatMemory.add(...)`** trước và sau lời gọi chỉ vì muốn “chắc chắn đã lưu”:

```java
// MẪU DỄ TẠO DUPLICATE — không dùng như cách triển khai chuẩn.
chatMemory.add(conversationId, List.of(
    new UserMessage(question)));

String answer = advisedClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(
    new AssistantMessage(answer)));
```

Tùy version, Advisor có thể đã ghi các message ấy. Thêm một đường ghi nữa tạo nguy cơ trùng trong repository, cửa sổ memory hoặc prompt lượt sau.

### 7.1. Câu hỏi then chốt khi chẩn đoán

| Cần kiểm tra | Cách kiểm tra |
| --- | --- |
| Ai sở hữu việc ghi user/assistant? | Liệt kê Advisor có hiệu lực và mọi chỗ gọi `ChatMemory.add` |
| Lượt đã được ghi mấy lần? | Đọc lại history theo ID, quan sát role/thứ tự/turn metadata |
| Prompt có trùng history không? | Quan sát request cuối trước model với dữ liệu giả |
| Retry có tạo lời gọi model thứ hai? | Đếm invocation theo `turnId` trong tracing |
| Repository đã nhận ghi hay chỉ request đã gửi? | Readback/ack theo contract của backend |
| Cửa sổ memory có đẩy tin quan trọng quá sớm? | Kiểm tra số message và thứ tự sau nhiều lượt |

Sử dụng `MessageWindowChatMemory.maxMessages(10)` chỉ giới hạn số message theo chính sách memory, **không** khử trùng, không giới hạn token tuyệt đối và không tự sinh `turnId` nghiệp vụ.

### 7.2. ChatMemoryRepository không có idempotency key theo lượt mặc định

Những API như `findByConversationId`, `saveAll` và `deleteByConversationId` phục vụ lưu/đọc snapshot message. Chúng không mang một `turnId` chuẩn xuyên mọi implementation để tự từ chối “user/assistant cùng lượt đã ghi”.

Nếu cần exactly-once về **lượt nghiệp vụ**, phải bổ sung cơ chế turn ledger, transaction/gate hoặc message/event store có khóa duy nhất. Đừng dựa vào so sánh chuỗi text của hai `UserMessage` để xóa duplicate: người dùng có thể hợp lệ gửi cùng câu hỏi hai lần.

## 8. saveAll, cửa sổ memory và nguy cơ lost update

Trong API Spring AI hỗ trợ `ChatMemoryRepository`, thao tác `saveAll(conversationId, messages)` thường được dùng theo nghĩa **lưu tập message hiện tại**, không phải append delta vô điều kiện.

Giả sử memory window chỉ giữ 4 message:

```text
saveAll(C1, [U1, A1])
saveAll(C1, [U1, A1, U2, A2])
saveAll(C1, [U2, A2, U3, A3])
```

Nếu backend custom mỗi lần append toàn bộ list, repository sẽ nhân đôi nhiều message và còn giữ những message đáng lẽ đã rời window. Khi retry `saveAll` sau timeout, lỗi append càng nguy hiểm.

### 8.1. Thay snapshot có giúp retry an toàn hoàn toàn không?

**Không.** Một thao tác replace cùng snapshot có thể dễ idempotent hơn append, nhưng khi hai request cùng conversation chạy:

```text
T1: read(C1) = [U1, A1]
T2: read(C1) = [U1, A1]

T1: saveAll(C1, [U1, A1, U2, A2])
T2: saveAll(C1, [U1, A1, U3, A3])

=> Nếu T2 ghi cuối, U2/A2 có thể mất.
```

Đây là **lost update**, không phải duplicate. Backend có thể bảo đảm mỗi lần replace nguyên tử mà vẫn không bảo đảm toàn bộ chuỗi đọc–sửa–ghi là nguyên tử.

### 8.2. Biện pháp bảo vệ

- Một lượt in-flight cho mỗi `conversationId` nếu mạch hội thoại cần thứ tự tuyệt đối.
- CAS/version hoặc transaction thích hợp ở tầng lưu trữ, nếu implementation và API điều phối hỗ trợ.
- Fence/lease khi worker có thể mất quyền do crash/timeout.
- Event log có `turnId` và sequence để đối soát, nếu yêu cầu khắt khe.
- Đường đọc không bỏ qua lỗi backend bằng cách trả danh sách rỗng như thể chưa từng có memory.

Không giữ một transaction database mở trong toàn bộ thời gian gọi LLM nếu có thể tránh; thay vào đó phân tách claim/commit, phiên bản và cơ chế phục hồi.

## 9. Retry có điều kiện: lỗi nào nên thử lại?

Không phải mọi exception đều tương đương.

| Tình huống | Có nên retry tự động cả lượt LLM? | Lý do |
| --- | --- | --- |
| Request chưa được gửi ra ngoài và chưa có tác dụng phụ, có bằng chứng rõ | Có thể, trong hạn mức | Không có model/tool invocation trước |
| HTTP 429 từ provider và biết request chưa được thực thi | Có thể theo chính sách/`Retry-After` | Tôn trọng quota và deadline |
| 503/connection reset sau khi đã gửi body tới provider | **Không mặc định** | Không biết provider đã xử lý hay chưa |
| Read-only metadata query gặp lỗi mạng | Thường có thể retry có giới hạn | Không thay đổi state, nhưng vẫn cần timeout/quota |
| `ChatMemoryRepository.saveAll` timeout sau khi gửi | Cần xác minh backend, không append lại mù | Ghi có thể đã thành công |
| Tool gửi email/tạo đơn timeout | Chỉ khi tool hỗ trợ idempotency hoặc có đối soát | Side effect có thể đã xảy ra |
| Stream đã phát token rồi lỗi | Không retry toàn stream như thể mới bắt đầu | Client có thể thấy nội dung lặp, tool/model chạy lại |
| 400/401/403 hoặc input/schema không hợp lệ | Không | Retry cùng dữ liệu không sửa được lỗi |
| Conversation đã bị xóa/hết hạn | Không | Trái chính sách trạng thái dữ liệu |

**Tiêu chuẩn:** trước khi retry, xác định **thao tác là read-only hay write**, có thể đã thực thi chưa, kết quả có thể quan sát/đối soát không, và key có được downstream tôn trọng hay không.

### 9.1. Backoff, jitter và Retry-After

Retry ngay lập tức trên hàng nghìn request có thể tạo **retry storm**. Một chính sách tốt thường có:

- Số lần thử tối đa và deadline tổng.
- Exponential backoff với jitter để tránh đồng bộ thành từng đợt.
- Tôn trọng `Retry-After` khi provider/API trả về và nó phù hợp với deadline.
- Giới hạn số kết nối/request đồng thời; không để retry vượt quota.
- Phân loại exception; tránh retry lỗi xác thực, dữ liệu sai hoặc lỗi không rõ kết quả.
- Một cơ chế circuit breaker/bulkhead cho dependency không ổn định.

Không dùng “retry tối đa 10 lần” mặc định cho một lời gọi model có giá hoặc tool có tác dụng phụ. Số lần phải dựa trên rủi ro, SLO và quan sát thực tế.

### 9.2. Reactor Retry: ví dụ an toàn cho thao tác đọc

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.retry.Retry;

Mono<List<Message>> readHistory = Mono.fromCallable(
        () -> chatMemory.get(conversationId))
    .subscribeOn(Schedulers.boundedElastic()) // nếu repository blocking
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(this::isTransientReadFailure)
    );
```

`isTransientReadFailure` là phương thức **ứng dụng tự viết** để nhận diện lỗi đọc tạm thời phù hợp. Code này minh họa retry của một thao tác đọc, không phải gợi ý tự đọc history thủ công nếu `MessageChatMemoryAdvisor` đã tự quản lý memory trong cùng lượt.

Trong hệ thống thực, việc đặt timeout/deadline và retry cũng phải phù hợp với HTTP thread, Scheduler, pool kết nối và giới hạn của backend. Đọc lại không nên tạo side effect; nếu nó có cập nhật trạng thái truy cập thì cần đánh giá riêng.

### 9.3. Mẫu retry nguy hiểm cho lời gọi có side effect

```java
// CẦN TRÁNH: resubscribe toàn bộ pipeline có thể gọi model lại.
Flux<String> risky = advisedClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content()
    .retryWhen(Retry.backoff(3, Duration.ofMillis(300)));
```

Nếu upstream đã gửi chunk hoặc đã gọi tool/ghi history, resubscribe có thể tái chạy side effects. Hãy retry **bước cụ thể đã chứng minh an toàn**, thay vì toàn bộ pipeline bất chấp trạng thái lượt.

## 10. Timeout: cần nhiều giới hạn thời gian khác nhau

Một ứng dụng chat thường có:

| Timeout/deadline | Mục đích | Rủi ro khi hiểu sai |
| --- | --- | --- |
| Client HTTP timeout | Không khiến người dùng chờ vô hạn | Backend có thể tiếp tục xử lý |
| Proxy/load balancer idle timeout | Ngắt kết nối không có dữ liệu | Model vẫn có thể đang chạy |
| Admission/queue deadline | Không chờ slot quá lâu | Request có thể đã được nhận nhưng chưa dispatch |
| Model/provider connect timeout | Giới hạn thiết lập kết nối | Không suy từ lỗi network rằng provider chưa nhận body |
| Time-to-first-token deadline | Hạn thời gian đợi chunk đầu | Không phải thời hạn tổng của cả stream |
| Stream idle timeout | Phát hiện không có tín hiệu giữa các chunk | Stream vẫn có thể chạy rất lâu nếu cứ có chunk |
| Total turn deadline | Giới hạn tài nguyên cho một lượt logic | Deadline có thể kết thúc trước khi side effect được xác nhận |
| Repository operation timeout | Giới hạn I/O lưu/đọc | Timeout ghi không chứng minh dữ liệu chưa commit |

### 10.1. timeout() trong Flux không nhất thiết là deadline tổng

```java
Flux<String> content = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(30));
```

Với `Flux.timeout(Duration)`, một stream phát chunk đều trong mỗi khoảng dưới 30 giây có thể **tiếp tục lâu hơn 30 giây**; operator này thường đặt deadline giữa các tín hiệu. Muốn giới hạn **tổng thời gian** từ lúc subscribe, cần một nguồn deadline/cancellation riêng hoặc điều phối ở tầng request.

Khi timeout/hủy, không tự đánh dấu `FAILED_BEFORE_DISPATCH` nếu đã gửi yêu cầu model/tool. Hãy chuyển trạng thái phù hợp với mức độ chắc chắn của bằng chứng.

### 10.2. Deadline không phải quyền được lặp vô hạn

Một retry chỉ được phép nếu:

1. Còn thời gian trong deadline.
2. Chưa vượt retry budget và rate quota.
3. Trạng thái lượt cho phép.
4. Side effects của bước định retry an toàn/idempotent hoặc có cơ chế đối soát.

Ví dụ client đợi 10 giây, backend có deadline nghiệp vụ 45 giây. Client hết hạn không khiến backend tự động ngừng mọi hoạt động. Nếu client gửi lại sau 10 giây, backend phải nhận ra **cùng `turnId`** thay vì khởi tạo một lượt mới.

## 11. Streaming: hiển thị từng chunk không đồng nghĩa đã commit

Trong `ChatClient.stream().content()`, client có thể đã thấy một phần assistant response khi kết nối bị ngắt. Tại thời điểm đó:

- Model có thể vẫn tiếp tục xử lý phía provider.
- Một số tool có thể đã được gọi.
- Memory Advisor có thể chưa lưu assistant hoặc đã lưu theo implementation.
- Nếu backend retry từ đầu, các chunk đã hiển thị có thể xuất hiện **lần nữa**.

```mermaid
sequenceDiagram
    participant UI as Trình duyệt
    participant API as Backend SSE
    participant AI as Model/Tool
    participant Memory as Memory Repository

    UI->>API: turnId=t-42, mở stream
    API->>AI: Gọi model
    AI-->>API: chunk 1
    API-->>UI: event token, seq=1
    AI-->>API: chunk 2
    API-->>UI: event token, seq=2
    UI-xAPI: Mất kết nối
    Note over API,AI: Không chắc upstream đã dừng ngay
    AI-->>API: Có thể sinh tiếp hoặc kết thúc
    API->>Memory: Có thể ghi tùy chính sách/Advisor
    UI->>API: Retry cùng turnId
    API-->>UI: Trạng thái hoặc replay các chunk đã lưu
```

### 11.1. Ba chính sách khi client ngắt

| Chính sách | Cách vận hành | Điều phải bảo đảm |
| --- | --- | --- |
| **Hủy và không lưu partial như hoàn chỉnh** | Dừng downstream nếu có thể, đánh dấu `CANCELLED/INDETERMINATE` | Không ghi câu trả lời dở là assistant response hoàn chỉnh |
| **Tiếp tục backend, cho client kiểm tra trạng thái** | Model vẫn chạy có kiểm soát, commit xong mới trả kết quả | Có ledger bền và deadline/resource quota |
| **Resume/replay** | Lưu chunk theo `turnId + sequence` và phát phần thiếu | Có event log/chunk store, quyền truy cập, chống replay chồng lặp |

Không phải provider nào cũng hỗ trợ tiếp tục sinh token chính xác từ chỗ ngắt. **Resume SSE** là bài toán giao thức/chunk log của ứng dụng, không phải cứ `retryWhen` là được.

### 11.2. Token/chunk trùng sau reconnect

Một client hỗ trợ replay nên giữ:

```text
turnId: t-42
lastReceivedSequence: 12

Reconnect -> GET /turns/t-42/events?after=12
Server chỉ trả event sequence > 12 từ event log hợp lệ.
```

Không dùng text chunk làm ID (hai chunk có thể cùng nội dung). Nếu không có event log bền và quyền phù hợp, hãy thể hiện rõ “stream đã ngắt, không thể nối lại chính xác” thay vì tự phát lại cùng lượt như thể không có sự cố.

### 11.3. Memory có lưu partial không?

Tùy Advisor/version, memory có thể được cập nhật khi stream hoàn tất, khi nhận finish reason hoặc theo cơ chế tổng hợp response riêng. Do đó phải kiểm thử **complete/error/cancel** bằng fake model rồi đọc lại `ChatMemory.get(id)`. Không suy từ số token đã thấy trên màn hình.

Nếu ứng dụng yêu cầu lưu trạng thái `PARTIAL` riêng, nên đặt nó trong turn ledger/transcript nghiệp vụ, không biến mọi partial thành một `AssistantMessage` hoàn chỉnh mà không có metadata phù hợp.

## 12. Nhiều lượt cùng conversation: retry không phải lỗi duy nhất

Hai request **khác `turnId` nhưng cùng `conversationId`** cũng có thể gây mất ngữ cảnh:

```text
T1 gửi U2, đọc history [U1,A1].
T2 gửi U3, cũng đọc history [U1,A1].
T2 xong trước và lưu [U1,A1,U3,A3].
T1 xong sau và ghi [U1,A1,U2,A2].

=> U3/A3 có thể bị mất khỏi snapshot cuối.
```

Đây là lost update, không phải “client gửi lại”. Một idempotency key cho mỗi turn **không tự giải quyết** sự cạnh tranh giữa hai turn khác nhau.

### 12.1. Cơ chế xử lý

- **Một lượt in-flight per conversation:** từ chối hoặc xếp hàng lượt mới trong khi lượt trước đang chạy.
- **Gate xuyên nhiều instance:** nếu service scale ngang, khóa cục bộ JVM không đủ.
- **Version/fence:** ngăn worker cũ ghi sau khi quyền xử lý đã chuyển cho worker khác.
- **Read-after-write/ordered commit:** yêu cầu lượt tiếp theo dùng history đã được xác nhận từ lượt trước.
- **Bounded queue:** không giữ vô hạn các lượt xếp hàng, có deadline và hủy phù hợp.

Không giữ một transaction database mở trong suốt lời gọi model nhiều chục giây để giải quyết tất cả: vừa chiếm connection, vừa tăng nguy cơ lock contention. Tầng điều phối nghiệp vụ có thể cấp quyền xử lý một lượt rồi commit snapshot với version phù hợp.

### 12.2. Khi conversation đã bị xóa

Một race nguy hiểm:

```text
T1 đã bắt đầu gọi ChatClient.
T2 yêu cầu xóa C1, chuyển sang DELETING.
T2 chatMemory.clear(C1) thành công.
T1 model trả lời và Advisor ghi memory C1 lần nữa.
```

Kết quả C1 xuất hiện lại. Để ngăn điều đó, cần chặn ghi khi `DELETING/DELETED`, drain/cancel các lượt in-flight hoặc phối hợp một cơ chế commit có kiểm tra trạng thái. Không chỉ chặn request mới ở controller rồi cho request cũ tiếp tục ghi vô điều kiện.

## 13. Khi cần bảo đảm mạnh hơn: tách state nghiệp vụ và context AI

Với một ứng dụng chỉ cần trợ lý học tập đơn giản, idempotent API và gate per conversation có thể đủ để giảm phần lớn duplicate. Nhưng nếu lời gọi chat còn tạo ticket, email, transaction hoặc ký ức lâu dài trong `VectorStore`, nên tách các lớp trách nhiệm rõ hơn.

### 13.1. Kiến trúc tham khảo

```mermaid
flowchart TD
    HTTP["HTTP / SSE: conversationId + turnId"] --> ACL["Xác thực owner + ACTIVE"]
    ACL --> CLAIM["TurnLedger: atomic claim / fingerprint"]
    CLAIM -->|COMPLETED| CACHE["Trả lại kết quả đã lưu"]
    CLAIM -->|RUNNING/UNKNOWN| STATUS["Trả trạng thái, không gọi model mới"]
    CLAIM -->|STARTED| GATE["ConversationGate / quota"]
    GATE --> AI["ChatClient + Memory/Tool Advisors"]
    AI --> RESULT["Staged result và side-effect outcomes"]
    RESULT --> COMMIT["Commit theo policy + update ledger"]
    COMMIT --> OUTBOX["Outbox/event để đồng bộ nguồn khác"]
    OUTBOX --> M[("ChatMemory / transcript")]
    OUTBOX --> V[("VectorStore / các hệ thống ngoài")]
    COMMIT --> CACHE
```

Sơ đồ thể hiện **mục tiêu tách trách nhiệm**, không khẳng định mọi triển khai `MessageChatMemoryAdvisor` tự hỗ trợ staged commit. Nếu Advisor đã tự động ghi memory trước khi code application nhận response, bạn phải tính đường ghi đó vào thiết kế commit hoặc chọn một cách điều phối khác.

### 13.2. Ba mức cam kết nhất quán

| Mức | Bảo đảm thực tế | Ví dụ hướng triển khai |
| --- | --- | --- |
| **At-most-one active attempt** | Một worker xử lý một key tại một thời điểm | Unique claim, lease/fence, gate |
| **Idempotent result API** | Retry sau hoàn thành nhận cùng kết quả | Lưu response theo turn và trả cached result |
| **Bản ghi/side effect nhất quán** | Không mất/nhân đôi event theo contract từng kho | Transaction trong cùng DB, outbox, unique event ID, reconciler, idempotent consumer |

Một hệ thống vẫn có thể gọi provider hai lần do network/worker crash dù đảm bảo kết quả cuối cho người dùng xuất hiện một lần. Do đó **“exactly-once user-visible commit” khác “exactly-once model invocation”**. Nhà cung cấp model phải có contract idempotency riêng nếu muốn kiểm soát mạnh hơn số invocation của provider.

### 13.3. Transactional outbox giúp gì?

Nếu turn ledger và một event/outbox cùng nằm trong **một database có transaction**, có thể commit cả hai nguyên tử:

```text
BEGIN TRANSACTION
  UPDATE chat_turn SET status='COMPLETED', answer_ref=...
  INSERT INTO outbox_event(event_id, turn_id, type, payload_ref)
COMMIT

Worker sau đó:
  đọc outbox
  cập nhật transcript/vector/notification
  đánh dấu event đã xử lý
```

Consumer có thể nhận event lặp; vì vậy nó cần unique event ID và cách xử lý idempotent. Outbox giúp tránh “ledger đã hoàn thành nhưng event gửi sang hệ ngoài bị mất”, **không biến giao dịch DB thành transaction với ChatModel hoặc Vector Store**.

### 13.4. Khi memory ghi tự động không phù hợp

Nếu nghiệp vụ yêu cầu user/assistant event phải commit cùng turn ledger trong **một transaction**, bạn có thể cần:

- Dùng `ChatClient` không có memory Advisor ghi tự động cho luồng quan trọng, rồi ghi transcript/memory qua một bộ điều phối có contract rõ.
- Tạo repository/Advisor tùy biến hỗ trợ version, fencing và chính sách commit phù hợp.
- Tách memory dùng để tạo prompt khỏi event log nghiệp vụ có khóa `turnId`.

Không trộn cơ chế tự ghi của Advisor với một đường `chatMemory.add(...)` khác cho cùng lượt mà không có phép kiểm tra để tránh duplicate.

## 14. Đối soát trạng thái không xác định sau timeout

Không thể chỉ giữ lượt `INDETERMINATE` mãi mãi. Cần một reconciliation workflow có thể quan sát và có deadline riêng.

### 14.1. Các bước đối soát

1. Đọc turn ledger theo `turnId`: owner, trạng thái, fence, request fingerprint và thời điểm cuối.
2. Kiểm tra worker/lease có còn hoạt động, có một lượt model/tool in-flight không.
3. Đối chiếu kết quả đã lưu (nếu có), event/outbox và message/provenance theo lượt.
4. Kiểm tra trạng thái của các tool có tác dụng phụ bằng idempotency key riêng.
5. Chỉ khi có bằng chứng đã commit đầy đủ mới chuyển thành `COMPLETED`.
6. Nếu chứng minh chưa thực hiện và an toàn, cho phép thử lại dưới claim/fence mới.
7. Nếu không thể xác định, giữ trạng thái giải quyết theo chính sách và cung cấp thông báo rõ cho người dùng; không tự tạo lượt mới trùng.

**Cảnh báo:** `ChatMemoryRepository` mặc định có thể chỉ lưu role/text mà **không có `turnId` ổn định cho từng message**, nên đối soát “message này thuộc lượt nào” có thể không chắc chắn. Muốn đối soát đáng tin cậy, cần ID/provenance ở kho transcript/event hoặc repository tùy biến, không suy từ hai chuỗi text giống nhau.

### 14.2. Vì sao không thể chỉ tìm câu trả lời giống nhau?

Model không xác định tuyệt đối: hai lời gọi cùng prompt có thể trả hai câu khác nhau. Đồng thời một câu trả lời ngắn giống nhau (“Đồng ý”) có thể hợp lệ cho nhiều lượt. Vì vậy, **ngữ nghĩa giống nhau không phải định danh duy nhất**.

Để đối soát cần dùng correlation key đáng tin như `turnId`, `eventId`, `modelAttemptId` và version của snapshot, chứ không chỉ so sánh `Message.getText()`.

## 15. Vector Store và tool: mỗi kho có chính sách chống lặp riêng

### 15.1. Với VectorStoreChatMemoryAdvisor

Một Advisor lưu ký ức ngữ nghĩa vào `VectorStore` có thể tạo document/embedding mới sau mỗi lần xử lý. Nếu retry chạy lại toàn bộ lượt, store có thể chứa hai bản gần giống, tăng kích thước index và khiến cùng ký ức xuất hiện nhiều lần khi truy xuất.

Biện pháp:

- Gắn `conversationId` và quyền owner/tenant được backend xác nhận.
- Có `turnId`/source ID riêng cho document nếu hệ thống yêu cầu idempotency.
- Dùng deterministic document ID/upsert hoặc bảng ánh xạ ID có unique constraint **khi backend hỗ trợ**, và kiểm tra hành vi thực tế của adapter.
- Không dựa vào filter similarity hoặc `topK` để tự nhận diện bản ghi trùng nghiệp vụ.
- Khi xóa conversation, xử lý cả vector documents, không chỉ `ChatMemory.clear(id)`.

`VectorStoreChatMemoryAdvisor` không nhất thiết dùng `ChatMemoryRepository` làm backend. Vì vậy, sửa duplicate trong repository không tự xóa duplicate đã vào vector index.

### 15.2. Với tool gây tác dụng phụ

Ví dụ một tool gọi dịch vụ gửi email:

```text
turnId = t-42
toolActionId = "send-email:t-42:notification-1"

Lần gọi thứ nhất timeout sau khi email đã được gửi.
Lần gọi lại cùng toolActionId:
  backend email cần trả kết quả đã có hoặc đối soát,
  KHÔNG gửi email lần thứ hai.
```

Một idempotency key ở HTTP ingress chỉ ngăn trùng nếu **chính lần xử lý ấy** không bị chạy lại. Tool cũng cần idempotency riêng vì một Advisor có thể retry model/tool bên trong hoặc một worker bị crash sau khi tool chạy.

Nếu dịch vụ đích không hỗ trợ idempotent operation, có thể cần cơ chế outbox, trạng thái yêu cầu hoặc quy trình xác nhận thủ công trước khi hành động có rủi ro. Không thể bảo đảm exactly-once một cách tuyệt đối chỉ bằng retry/backoff.

## 16. Quyền riêng tư, retention và chi phí

### 16.1. Quyền sở hữu conversation trước khi retry

Một retry có thể tới sau khi:

- Session đã đăng xuất.
- Người dùng đã bị thu hồi quyền.
- Conversation hết hạn retention.
- Hội thoại đã chuyển sang `DELETING`.

Backend phải **kiểm tra quyền/trạng thái ở mỗi request mới**, kể cả request có idempotency key hợp lệ. Không cho phép một lượt cũ mở lại quyền truy cập data đã hết hạn hoặc đã bị xóa.

Nếu trả cached response của `COMPLETED`, việc trả lại vẫn là **đọc dữ liệu**: cần phân quyền phù hợp. Cached answer có thể chứa dữ liệu nhạy cảm nên phải áp dụng retention và xóa theo conversation, không lưu vô hạn trong ledger.

### 16.2. Chi phí do retry

| Loại chi phí | Tăng khi retry làm gì? |
| --- | --- |
| Model input/output | Gọi lại provider, sinh token mới |
| Embedding/vector query | Tính embedding và tìm kiếm lại |
| Vector write/index | Lưu lại ký ức hoặc chunk trùng |
| Database | Ghi/đọc snapshot message nhiều lần |
| Tool/API ngoài | Lặp email, notification, request có phí |
| Hạ tầng streaming | Giữ kết nối/queue/buffer lâu hơn |
| Độ phức tạp vận hành | Reconciliation, retry workers và giám sát |

Một chính sách retry tốt nhằm tăng tỷ lệ thành công **mà không tăng tác dụng phụ và chi phí ngoài kiểm soát**. Đếm số lượt logic, số attempts và số model/tool invocations riêng biệt để không nhầm 100 request HTTP với 100 lượt người dùng.

### 16.3. TTL cho idempotency key

Khóa idempotency không nhất thiết tồn tại vĩnh viễn, nhưng **không được xóa quá sớm** khi client vẫn còn khả năng retry hoặc tool còn kết quả chưa đối soát. Thời hạn lưu cần cân bằng:

- Cửa sổ retry có thể xảy ra, kể cả client offline lâu.
- Thời gian tối đa provider/tool và job reconciliation có thể chạy.
- Retention của conversation và yêu cầu xóa dữ liệu.
- Chi phí lưu ledger, cached response và log.

Nếu ledger đã hết hạn nhưng memory/tool còn tác dụng phụ, một request rất cũ có thể bị xử lý như lượt mới. Hãy định nghĩa chính sách cho key quá hạn và client retry muộn, thay vì chỉ để cache tự evict không có hợp đồng API.

## 17. Quan sát sự cố mà không log dữ liệu nhạy cảm

| Dấu hiệu | Metric/event nên ghi | Giúp phát hiện |
| --- | --- | --- |
| HTTP retry | Số request cùng `turnId` | Client gửi trùng |
| Model re-invocation | Số `modelAttemptId` trên mỗi turn | Retry không an toàn |
| Tool duplicate | Số lần dùng cùng `toolActionId` | Side effect trùng |
| Claim conflict | `idempotency.conflicts` | Cùng key khác payload |
| Unknown outcome | Số lượt `INDETERMINATE` và tuổi của chúng | Reconciliation backlog |
| Memory mismatch | Số message theo ID/turn, role và version | Duplicate/lost update |
| Streaming cancel | Tín hiệu `CANCEL` và trạng thái lượt | Partial/truncated response |
| Provider 429/5xx | Mã lỗi, retry delay và tổng attempts | Rate limit/overload |
| Conversation gate | Wait time, active per conversation | Tranh chấp cùng ID |
| Chi phí | Token/embedding/tool calls theo nhóm quota | Retry storm |

Không log nguyên văn prompt, token bí mật, tool response hoặc memory text trong production. Nếu cần debug đúng nội dung, dùng synthetic fixtures, che thông tin nhạy cảm và giới hạn quyền/trữ lượng log. Với metric, tránh dùng `conversationId/turnId` thô làm nhãn có cardinality vô hạn; đưa correlation IDs vào trace/log đã kiểm soát thay vì metric tag không giới hạn.

## 18. Ma trận fault-injection: phải thử lỗi tại đúng điểm

| Kịch bản test | Cách mô phỏng | Kỳ vọng |
| --- | --- | --- |
| Claim lần đầu | Hai request cùng key chạy đồng thời | Chỉ một `STARTED`, request còn lại `RUNNING` |
| Cùng key, payload khác | Gửi lại với fingerprint khác | `CONFLICT`, không gọi model |
| Retry sau hoàn thành | Mô phỏng mất HTTP response sau commit | Trả cùng cached result, số model calls không tăng |
| Lỗi rõ trước dispatch | Fake provider chưa nhận request | Cho retry theo chính sách, không ghi trùng |
| Timeout sau dispatch | Model xử lý nhưng client không có kết quả | `INDETERMINATE`, không gọi lại mù |
| Repository save timeout **sau khi đã commit** | Store fake ghi xong rồi ném exception | Reconciliation nhận diện đã ghi; không append lại |
| Repository save timeout **trước khi commit** | Store fake ném lỗi trước ghi | Không mất snapshot cũ; trạng thái phản ánh không chắc chắn phù hợp |
| Hai lượt khác turnId cùng conversation | Điều khiển read/write xen kẽ | Có gate/version, không lost update |
| Advisor + ghi tay cùng lượt | Thử `ChatMemory.add` ngoài Advisor | Test phát hiện duplicate trong memory |
| `.messages(history)` + Advisor | Quan sát prompt cuối | Test phát hiện history lặp trong prompt |
| Client hủy SSE | Hủy sau vài chunks | Trạng thái PARTIAL/CANCELLED đúng policy |
| Retry toàn Flux | Cố tình dùng `retryWhen` không điều kiện | Test minh họa khả năng model/tool chạy lại |
| Tool timeout sau side effect | Fake tool đã tạo sự kiện rồi timeout | Không tạo sự kiện thứ hai khi retry cùng action ID |
| Vector memory retry | Hai lần ghi cùng source turn | Không nhân đôi khi có upsert/unique ID phù hợp |
| Xóa conversation giữa lượt | Chuyển trạng thái `DELETING` khi model chạy | Không tái tạo history sau xóa |
| Hai tenant dùng ID tương tự | User B thử ID của A | ACL từ chối trước retrieval; không rò memory |
| Restart worker khi đang chạy | Crash sau model trước ledger commit | Chuyển đối soát, không coi key là mới |

### 18.1. Kiểm thử không phụ thuộc câu trả lời LLM thật

Dùng fake `ChatModel` đếm số lần gọi và có thể trả cùng một câu xác định; dùng repository fake có **chế độ lỗi trước/sau commit**. Với API streaming, dùng `StepVerifier` để kiểm tra các tín hiệu complete/error/cancel, kết hợp đọc lại memory và ledger.

Không viết test chỉ assert rằng model “trả lời hợp lý”. Một câu trả lời đúng về mặt ngữ nghĩa vẫn có thể được sinh từ một prompt chứa history trùng hoặc từ lượt đã bị xử lý hai lần.

### 18.2. Assert số lần model thực sự được gọi

```text
GIVEN turnId=t-42 chưa tồn tại
WHEN  hai request cùng key đến đồng thời
THEN  chỉ một request được quyền dispatch model
AND   request còn lại nhận RUNNING hoặc trạng thái tương đương

GIVEN turnId=t-42 đã COMPLETED và response có lưu
WHEN  client retry cùng key, cùng fingerprint
THEN  nhận kết quả cũ
AND   modelInvocationCount(t-42) không tăng
AND   số message của lượt t-42 không tăng
```

Đây là đặc tả test hành vi, không phải source code JUnit biên dịch trực tiếp. Với một hệ thống thật, cần thêm test concurrent, unique constraint DB, retry qua process khác và kiểm tra các giới hạn của provider.

## 19. Năm bài thực hành

### Bài A — Tạo lại duplicate khi không có idempotency

1. Cấu hình một `ChatClient` với `MessageChatMemoryAdvisor` và repository test.
2. Gửi câu hỏi U1 với conversation C1 rồi giả lập client không nhận được HTTP response.
3. Gửi lại cùng câu hỏi bằng một HTTP request mới **không có `turnId`**.
4. Đọc history theo C1, đo số lần model được gọi và các message đã lưu.
5. Thêm `turnId`/claim nguyên tử rồi chạy lại kịch bản.

**Tiêu chí đạt:** phân biệt được retry cùng lượt với hai lượt giống text, và chứng minh model không chạy lần hai khi lượt đã `COMPLETED`.

### Bài B — Mô phỏng timeout trước và sau commit

1. Tạo fake storage có hai chế độ: ném lỗi **trước khi ghi** và **sau khi ghi thành công**.
2. Dùng cùng `turnId` cho cả hai trường hợp, đọc turn ledger và memory sau lỗi.
3. Thử retry mù bằng append để thấy khả năng nhân đôi.
4. Thay bằng trạng thái `INDETERMINATE` và workflow đối soát.
5. Xác minh không báo `COMPLETED` nếu chưa có bằng chứng về định nghĩa commit.

**Tiêu chí đạt:** mô tả được vì sao một exception giống nhau có thể tương ứng hai trạng thái bền vững khác nhau.

### Bài C — Kiểm soát hai lượt đồng thời

1. Tạo C1 có history `[U1,A1]`.
2. Khởi chạy T2 và T3 đồng thời, mỗi lượt có turnId khác nhau.
3. Điều khiển thứ tự để cả hai cùng đọc snapshot cũ; kiểm tra hậu quả lost update.
4. Bổ sung per-conversation gate và kiểm thử T3 chỉ chạy sau T2 hoàn tất theo chính sách.
5. Lặp với hai conversation C1/C2 để bảo đảm không khóa toàn bộ người dùng.

**Tiêu chí đạt:** idempotency key bảo vệ cùng lượt, gate/version bảo vệ nhiều lượt cùng conversation; cả hai giải quyết những lỗi khác nhau.

### Bài D — Streaming, hủy và retry an toàn

1. Tạo fake model phát 5 chunks có sequence.
2. Cho client nhận hai chunks rồi hủy.
3. Quan sát `ChatMemory.get(id)` và trạng thái lượt; không suy đoán response đã hoàn thành.
4. Thử `retryWhen` toàn bộ Flux trong môi trường test để đếm số model invocation.
5. Thiết kế client theo dõi `turnId` và dùng endpoint status/replay có dữ liệu bền hoặc báo không hỗ trợ resume.

**Tiêu chí đạt:** không lặp chunk hoặc tool do retry vô điều kiện; trạng thái partial/completed rõ ràng.

### Bài E — Side effects, quyền riêng tư và chi phí

1. Dùng tool giả tạo ticket với `toolActionId` duy nhất.
2. Làm tool timeout sau khi đã tạo ticket; retry cùng ID không được tạo ticket thứ hai.
3. Tạo hai user A/B, backend từ chối B dùng `conversationId` của A dù B biết `turnId`.
4. Cho A xóa conversation trong lúc một lượt đang chạy; xác minh không tái tạo memory.
5. Đo tổng model calls, embeddings, DB writes và chi phí trước/sau khi có idempotency.

**Tiêu chí đạt:** side effects không lặp ngoài chính sách, dữ liệu không trộn tenant, có con số chứng minh giảm chi phí do retry.

## 20. Câu hỏi ôn tập

1. `turnId` khác `conversationId`, `httpRequestId` và `modelAttemptId` như thế nào?
2. Vì sao hai request có cùng text không đủ để kết luận chúng là một lượt trùng?
3. Timeout sau khi gửi request tới model có chứng minh provider chưa xử lý không?
4. Bản trùng trong memory repository và bản trùng chỉ trong prompt khác nhau thế nào?
5. Tại sao cần unique constraint ở DB thay vì `if (!exists) insert`?
6. Retry cùng key nhưng fingerprint khác nên được xử lý ra sao?
7. Tại sao `INDETERMINATE` không được tự động xem như `FAILED_BEFORE_DISPATCH`?
8. Khi nào cached response của lượt `COMPLETED` có thể trả lại mà không gọi model lần nữa?
9. Vì sao `ChatMemoryRepository.saveAll` không phải thao tác append delta?
10. Thay snapshot nguyên tử có đủ ngăn lost update của hai lượt khác nhau không?
11. Vì sao không được gọi `chatMemory.add(...)` thủ công cho cùng lượt mà Memory Advisor đã ghi?
12. Khi nào đọc repository có thể retry với backoff, và khi nào ghi cần đối soát?
13. Vì sao dùng `Flux.retryWhen(...)` quanh toàn bộ pipeline có nguy cơ gọi model/tool hai lần?
14. Stream phát token đều có nhất thiết bị kết thúc sau 30 giây bởi `Flux.timeout(Duration.ofSeconds(30))` không?
15. Vì sao việc client đóng kết nối không bảo đảm provider đã dừng tính phí?
16. `turnId` ở HTTP ingress có đủ chống email gửi trùng nếu tool tự retry không?
17. Transactional outbox giúp giải quyết vấn đề gì, và không giúp đảm bảo điều gì về ChatModel?
18. Làm sao đối soát một lượt nếu `ChatMemoryRepository` không giữ message ID gắn với turn?
19. Khi conversation đã `DELETING`, cần ngăn những đường ghi nào?
20. Bạn sẽ đo những chỉ số nào để phân biệt request retry, model retry và tool retry?

**Ghi nhớ:** trong Spring AI Memory Advisors, **timeout không đồng nghĩa thất bại**, và **cùng text không đồng nghĩa cùng lượt**. Hãy cấp `turnId` cho một hành động logic, claim nguyên tử trước khi gọi model, lưu trạng thái bền vững và trả cached result cho retry sau hoàn thành. Với kết quả chưa xác định, **đối soát thay vì retry mù**. Phân biệt duplicate ở prompt, `ChatMemoryRepository` và các tool/`VectorStore`; kiểm soát nhiều lượt cùng `conversationId` bằng gate/version, bảo vệ complete/error/cancel trong streaming và kiểm tra quyền ở mỗi yêu cầu. Chỉ khi những ranh giới này rõ ràng mới có thể retry để tăng độ tin cậy mà không nhân đôi dữ liệu, tác dụng phụ và chi phí.

## Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): khái niệm memory, repository và Advisor theo phiên bản.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): thứ tự, phạm vi request/response và các Advisor có hiệu lực.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): retry, backoff và phân biệt tín hiệu lỗi của reactive chain.
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): mô hình xử lý reactive request, streaming và vòng đời HTTP.
