# Xung đột giữa xóa hội thoại với yêu cầu còn đang xử lý

> **Chương:** Nhất quán dữ liệu  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Trọng tâm:** Giải quyết race condition khi xóa một cuộc trò chuyện trong lúc `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, các Memory Advisor, Vector Store hoặc các tool vẫn đang xử lý. Thiết kế hàng rào xóa, ngăn late write, quản lý tính nhất quán và dữ liệu riêng tư.

## 1. Bài toán: một cuộc hội thoại đã xóa lại xuất hiện

Một người học lập trình đang trò chuyện với trợ lý Spring AI:

1. **10:00:00:** người dùng gửi yêu cầu R1 “Phân tích đoạn mã Java này”.
2. Backend đọc lịch sử C1 từ `ChatMemory`, rồi gọi mô hình. Phản hồi cần vài giây.
3. **10:00:03:** người dùng chọn “Xóa cuộc hội thoại C1”.
4. Backend gọi `chatMemory.clear("C1")` và trả “Đã xóa”.
5. **10:00:07:** lời gọi mô hình R1 hoàn tất; `MessageChatMemoryAdvisor` ghi lại cặp user/assistant vào cùng C1.
6. C1 có message trở lại, hoặc kết quả từ C1 vẫn xuất hiện trong tìm kiếm ngữ nghĩa.

**Cả lệnh xóa và lệnh ghi có thể đều thành công**, nhưng kết quả cuối vi phạm yêu cầu của người dùng. Đây là lỗi **late write / resurrection** — một tiến trình cũ ghi dữ liệu sau khi quyền ghi đã bị thu hồi.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant API as API
    participant Client as ChatClient
    participant Mem as ChatMemoryRepository
    participant Model as ChatModel
    User->>API: POST /conversations/C1/messages (R1)
    API->>Client: Yêu cầu mô hình
    Client->>Mem: Đọc history C1
    Mem-->>Client: [U1,A1]
    Client->>Model: Prompt + lịch sử
    User->>API: DELETE /conversations/C1
    API->>Mem: Xóa messages C1
    Mem-->>API: Thành công
    API-->>User: Thông báo đã xóa
    Model-->>Client: R1 hoàn tất
    Client->>Mem: Lưu U2/A2 dưới C1
    Note over Mem: Dữ liệu C1 hồi sinh
~~~

**Đây không phải lỗi conversation ID khác nhau.** R1 sử dụng đúng C1, nhưng hệ thống không có cơ chế ngăn ghi từ lượt cũ sau khi C1 đã bị xóa.

### Mục tiêu bài học

Sau bài này, bạn có thể:

1. Phân biệt xóa logic, xóa vật lý, tombstone và kết quả thông báo cho người dùng.
2. Nhận diện xung đột giữa `DELETE` với các request, stream, tool và job truy hồi còn đang chạy.
3. Thiết kế trạng thái `ACTIVE → DELETING → DELETED` và fencing token/epoch.
4. Bảo đảm không có lượt ghi muộn sau hàng rào xóa, kể cả qua Memory Advisor.
5. Sử dụng transaction, row lock hoặc optimistic concurrency control đúng nơi.
6. Phối hợp xóa dữ liệu qua JDBC, Vector Store, file, cache, event log và backup.
7. Xử lý streaming, cancellation, retry và các side effects của tool.
8. Kiểm thử race condition với latch/barrier thay vì `Thread.sleep` ngẫu nhiên.
9. Phân biệt trách nhiệm của `ChatMemoryRepository` với catalog quyền và vòng đời hội thoại.
10. Lựa chọn mô hình dữ liệu, API, telemetry và cơ chế phục hồi khi xóa chỉ hoàn thành một phần.

## 2. Những loại xung đột thường xuất hiện

| Tình huống | Thứ tự thao tác | Hậu quả |
| --- | --- | --- |
| **Late write** | R1 đọc → DELETE → R1 lưu phản hồi | Hội thoại xuất hiện lại |
| **Stale response** | R1 đọc nội dung → DELETE → R1 trả lời | Dữ liệu đã xóa vẫn đến client |
| **Lost update** | R1/R2 đọc cùng snapshot → mỗi bên `saveAll` | Một lượt bị ghi đè |
| **Reindex** | Xóa vector C1 → job embedding cũ ghi lại | Ký ức ngữ nghĩa “hồi sinh” |
| **Tool side effect** | Lên lịch tool → DELETE → tool cập nhật hệ thống khác | Xóa chat không hoàn tác được tác động |
| **Retry sau xóa** | DELETE → retry của POST cũ | Ghi trở lại nếu API tự tạo ID |
| **Nhầm phạm vi** | Xóa public ID mà không lọc tenant | Xóa nhầm hoặc rò rỉ dữ liệu của người khác |

Để hiểu thứ tự, đặt ba mốc:

- `t_start`: lúc request R1 bắt đầu.
- `t_barrier`: lúc backend **commit trạng thái thu hồi quyền ghi** cho C1.
- `t_purge`: lúc những kho dữ liệu liên quan hoàn tất dọn nội dung theo chính sách.

Nếu `t_start < t_barrier < t_response` thì phản hồi R1 **không được ghi lại** vào C1. Nếu `t_barrier < t_purge` thì cuộc hội thoại có thể vẫn **đang xóa**, dù mọi request thông thường đã phải bị chặn.

### 2.1. Cancellation không đủ để bảo đảm đúng

Hủy HTTP request hoặc `Future.cancel(true)`, `Flux.cancel()` có thể giúp giảm chi phí, nhưng:

- Provider có thể đã nhận prompt và vẫn đang tạo phản hồi.
- Worker khác không biết cờ cancel ở RAM của instance hiện tại.
- Tool có thể đã tác động lên một hệ thống ngoài trước khi nhận tín hiệu hủy.
- Retry hoặc callback đến muộn vẫn có thể chạy đoạn lưu repository.

**Cancel là cơ chế giảm công việc; hàng rào ghi bền vững mới là cơ chế bảo vệ tính đúng đắn.**

## 3. Bất biến của một thao tác xóa an toàn

Một thiết kế nên giữ các điều kiện sau:

1. Conversation không còn `ACTIVE` thì **không cho phép request mới**.
2. Mọi thao tác ghi phải kiểm tra quyền **khi commit**, không chỉ khi bắt đầu.
3. Request cũ trả phản hồi sau khi bị xóa không được tuyên bố hoàn tất thành công như lượt hợp lệ.
4. Xóa từ ChatMemoryRepository không tự bảo đảm đã xóa ở Vector Store, file, cache hoặc event log.
5. Xóa nhiều lần phải idempotent; retry không tạo lại dữ liệu.
6. Không tái sử dụng conversation ID cho thread mới sau khi thread cũ bị xóa.
7. Mọi writer — ChatClient Advisor, ingestion job, summary job, tool callback — phải tuân thủ cùng hàng rào.
8. Việc xóa một cuộc hội thoại không được xóa tài liệu RAG dùng chung với tenant khác.
9. Quyền truy cập vào conversation phải được kiểm tra trước đọc/xóa/ghi.
10. Hành động đã commit ở hệ thống bên ngoài không tự bị rollback khi xóa chat.

**Lưu ý riêng của Spring AI:** `ChatMemory.clear(conversationId)` xóa phần bộ nhớ theo ID. Nó **không phải** API quản lý trạng thái vòng đời, phân quyền và yêu cầu đang chạy.

### 3.1. “Xóa thành công” có nhiều mức độ

| Mức cam kết | Điều đã hoàn tất | Điều chưa thể khẳng định |
| --- | --- | --- |
| Đã nhận yêu cầu xóa | Hàng rào `DELETING` commit, chặn request/ghi mới | Mọi vector, file và backup đã purge |
| Xóa khỏi các kho online | Dọn dữ liệu đang hoạt động và xác nhận | Backup ngoài hệ còn dữ liệu theo retention |
| Hoàn tất quy trình retention | Các nguồn phái sinh/backup được xử lý theo policy | Provider từng nhận prompt chưa bao giờ thấy dữ liệu |

Không trả thông báo “đã xóa vĩnh viễn khỏi mọi nơi” khi chỉ mới gọi `clear(id)`.

## 4. Trạng thái ACTIVE, DELETING, DELETED và tombstone

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Tạo hội thoại
    ACTIVE --> DELETING: Yêu cầu xóa được chấp nhận
    DELETING --> DELETING: Retry dọn các kho dữ liệu
    DELETING --> DELETED: Hoàn tất active-store purge
    DELETED --> [*]: Dọn metadata theo retention
~~~

| Trạng thái | Mở/gửi tin nhắn mới | Commit kết quả request cũ | Đọc history thông thường |
| --- | --- | --- | --- |
| `ACTIVE` | Theo ACL | Nếu epoch/revision còn hợp lệ | Theo ACL |
| `DELETING` | **Từ chối** | **Từ chối** | **Từ chối** |
| `DELETED` | **Từ chối** | **Từ chối** | **Từ chối** |

**Tombstone** là bản ghi bền vững cho biết ID đã bị thu hồi. Nếu xóa row catalog ngay và một đường code có hành vi “không có ID thì tạo ID mới”, request cũ có thể tạo lại thread đã xóa. Nên giữ tombstone hoặc danh sách ID đã bị từ chối đủ lâu để chống retry và công việc đến muộn, theo chính sách retention.

### 4.1. Chỉ gọi clear chưa đủ

~~~java
// THIẾU BẢO VỆ: không dùng làm quy trình delete production.
public void delete(String id) {
    chatMemory.clear(id);
}
~~~

Ngay cả khi `clear` chạy trong transaction, một request R1 hoàn tất ở **transaction sau** vẫn có thể `add` message cùng ID. Một transaction cho thao tác xóa **không ngăn hoạt động ghi mới** vào một key trong tương lai.

### 4.2. ID ổn định nhưng không thể tái sử dụng

Một user có thể mở nhiều conversation, mỗi ID phải riêng biệt. Khi xóa C1, không âm thầm dùng lại C1 cho cuộc trò chuyện mới, kể cả frontend retry `POST /C1/messages` sau lỗi mạng. Nếu người dùng chủ động tạo thread mới, cấp C2 hoàn toàn mới.

## 5. Epoch và revision: hai loại kiểm tra khác nhau

Đề xuất catalog có:

- `conversationId`: UUID không tái sử dụng.
- `tenantId` / `ownerUserId`: phạm vi phân quyền.
- `state`: trạng thái vòng đời.
- `epoch`: **fencing token** cho một vòng đời; tăng khi xóa/thu hồi.
- `revision`: số phiên bản nội dung; tăng khi commit message hoặc đổi state.
- `next_sequence`: bộ đếm thứ tự append event, không dựa vào timestamp.

| Trường | Chặn lỗi gì? | Khi thay đổi |
| --- | --- | --- |
| `state` | Ngăn đọc/ghi lên hội thoại đã bị xóa | Đổi khi lifecycle chuyển |
| `epoch` | Loại request giữ quyền từ vòng đời cũ | Tăng khi nhận xóa/thu hồi |
| `revision` | Phát hiện hai lượt đồng thời cùng đọc một snapshot | Tăng khi ghi hoặc đổi state |
| `next_sequence` | Đảm bảo thứ tự event không trùng | Cấp trong transaction |
| `ownerUserId` / `tenantId` | Phân quyền và cách ly | Quản lý bằng nghiệp vụ xác thực |

Request R1 được cấp `epoch=12, revision=31` khi bắt đầu. Lúc ghi phản hồi, nếu catalog là `DELETING`, `epoch=13` hoặc revision khác, thao tác commit phải thất bại theo chính sách.

### 5.1. Schema PostgreSQL minh họa

~~~sql
CREATE TABLE app_conversation (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_user_id UUID NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    epoch BIGINT NOT NULL DEFAULT 1,
    revision BIGINT NOT NULL DEFAULT 0,
    next_sequence BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delete_requested_at TIMESTAMPTZ,
    deleted_at TIMESTAMPTZ,
    CHECK (state IN ('ACTIVE', 'DELETING', 'DELETED')),
    CHECK (epoch > 0),
    CHECK (revision >= 0),
    CHECK (next_sequence > 0)
);

CREATE INDEX idx_conversation_owner
    ON app_conversation (
        tenant_id, owner_user_id, state);
~~~

Bảng log nếu ứng dụng cần lưu event đầy đủ:

~~~sql
CREATE TABLE app_conversation_event (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    conversation_id UUID NOT NULL
        REFERENCES app_conversation(id),
    sequence_no BIGINT NOT NULL,
    turn_id UUID NOT NULL,
    role VARCHAR(16) NOT NULL,
    body_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, conversation_id, sequence_no)
);

CREATE INDEX idx_conversation_event_order
    ON app_conversation_event (
        tenant_id, conversation_id, sequence_no);
~~~

Đây là **schema do ứng dụng tự thiết kế**, không phải schema của `JdbcChatMemoryRepository` hoặc `SessionRepository`. Cần migration, transaction và hạn chế dữ liệu phù hợp; đặc biệt dữ liệu `body_json` có thể chứa thông tin cá nhân nên phải áp dụng quyền truy cập/retention.

### 5.2. Phân biệt version conflict và deletion conflict

Nếu hai lượt đều bắt đầu với `revision=31`, một lượt commit trước và nâng revision lên 32. Lượt kia phải **retry với lịch sử mới**, chứ không ghi kết quả được sinh từ snapshot 31 như thể chưa có gì thay đổi.

Nếu một lượt bắt đầu với `epoch=12` nhưng lệnh xóa nâng lên 13 và đổi state `DELETING`, lượt đó **không được retry bằng ID C1**. Đây không phải xung đột có thể giải quyết bằng cách gọi LLM lại.

## 6. Cửa kiểm soát ghi phải nằm tại transaction commit

Một lời gọi model kéo dài và một transaction database ngắn có mục đích khác nhau. Trình tự nên là:

~~~mermaid
sequenceDiagram
    autonumber
    participant R as Request R1
    participant DB as Conversation Store
    participant LLM as ChatModel
    participant D as Delete API
    R->>DB: Đọc snapshot (epoch 12, revision 31)
    DB-->>R: History + token
    R->>LLM: Model call, không giữ DB lock
    D->>DB: ACTIVE -> DELETING, epoch 13
    DB-->>D: Tombstone đã commit
    LLM-->>R: Assistant response
    R->>DB: Commit với expected epoch 12, rev 31
    DB-->>R: REJECTED (đã xóa)
    Note over R: Không ghi U/A hoặc trả success
~~~

Nếu request ghi thành công **trước khi** lệnh xóa được commit, thao tác xóa phải dọn luôn các message mà request vừa thêm. Ta có hai thứ tự hợp lệ:

~~~text
A. DELETE thắng:
   DELETE đặt DELETING, epoch tăng
   -> response R1 hoàn tất
   -> ghi của R1 bị chặn

B. Ghi của R1 thắng:
   R1 commit message U/A
   -> DELETE đặt DELETING
   -> cleanup xóa cả U/A của R1
~~~

Không được để thứ tự thứ ba: DELETE xác nhận đã chặn ghi, nhưng R1 vẫn có thể insert message sau đó.

### 6.1. CAS (compare-and-swap) cho một transaction ghi

~~~sql
BEGIN;

UPDATE app_conversation
SET revision = revision + 1
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :owner_id
  AND state = 'ACTIVE'
  AND epoch = :expected_epoch
  AND revision = :expected_revision;

-- BẮT BUỘC kiểm tra row count tại đây.
-- Nếu 0 row: ROLLBACK, không được INSERT bất cứ message nào.
-- Nếu 1 row: tiếp tục ghi messages trong CÙNG transaction.

INSERT INTO app_conversation_event (
    event_id, tenant_id, conversation_id,
    sequence_no, turn_id, role, body_json
) VALUES (
    :user_event_id, :tenant_id, :conversation_id,
    :user_sequence, :turn_id, 'USER', :user_json
);

INSERT INTO app_conversation_event (
    event_id, tenant_id, conversation_id,
    sequence_no, turn_id, role, body_json
) VALUES (
    :assistant_event_id, :tenant_id, :conversation_id,
    :assistant_sequence, :turn_id, 'ASSISTANT', :assistant_json
);

COMMIT;
~~~

Ví dụ minh họa quy tắc **state + epoch + revision + ghi event phải nguyên tử**. `sequence_no` còn phải được cấp duy nhất bằng row lock/counter trong transaction, không tự lấy từ đồng hồ hoặc từ một biến cục bộ. Nếu không kiểm tra row count trước INSERT, đoạn SQL mất tác dụng.

### 6.2. Row lock và thứ tự thao tác

Một cách rõ ràng hơn khi cần cấp sequence:

~~~sql
BEGIN;

SELECT state, epoch, revision, next_sequence
FROM app_conversation
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :owner_id
FOR UPDATE;

-- Kiểm tra:
-- state = ACTIVE
-- epoch = expectedEpoch
-- revision = expectedRevision
-- Nếu sai: ROLLBACK.

-- INSERT user event với sequence_no = next_sequence
-- INSERT assistant event với sequence_no = next_sequence + 1

UPDATE app_conversation
SET revision = revision + 1,
    next_sequence = next_sequence + 2
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :owner_id;

COMMIT;
~~~

Khi cả thao tác xóa và thao tác ghi cùng dùng **row lock trên bản ghi conversation**:

- Nếu DELETE lấy lock trước, ghi tới sau thấy `DELETING` và từ chối.
- Nếu ghi lấy lock trước, DELETE chờ transaction ghi hoàn tất, sau đó đặt `DELETING` và cleanup nhìn thấy dữ liệu đã commit.
- Hai writer cùng snapshot có thể bị từ chối bởi revision mismatch thay vì ghi đè nhau.

Đây là **giao dịch trên cùng database/connection transaction manager**. Không thể tự động suy ra tính nguyên tử nếu event được ghi vào Vector Store/Redis hay một datasource khác.

### 6.3. Không giữ DB transaction trong lúc model chạy

Không nên:

~~~java
@Transactional
public String ask() {
    // SELECT app_conversation FOR UPDATE
    // Call ChatClient: có thể mất nhiều giây
    // Save messages và COMMIT
    return answer;
}
~~~

Một transaction kéo dài qua network/provider call giữ connection và lock, làm tăng contention, timeout và rủi ro deadlock. Xóa có thể bị kẹt vì một request vẫn đang sinh hàng nghìn token.

**Mẫu an toàn:** đọc snapshot trong transaction ngắn → gọi model **ngoài transaction** → mở transaction ngắn để kiểm tra state/epoch/revision và commit hoặc từ chối.

## 7. Java: tách model call và thao tác commit có bảo vệ

Để thấy trách nhiệm rõ ràng, bài dùng một interface `GuardedConversationStore` **tự thiết kế**, không phải interface có sẵn của Spring AI.

### 7.1. Các kiểu dữ liệu nghiệp vụ

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.messages.Message;

public record Actor(UUID tenantId, UUID userId) {
}

public record ConversationSnapshot(
        UUID conversationId,
        long epoch,
        long revision,
        List<Message> history) {
}

public enum CommitResult {
    COMMITTED,
    STALE_REVISION,
    DELETED_OR_FORBIDDEN
}

public interface GuardedConversationStore {

    // Phân quyền trước khi đọc + trả snapshot bất biến.
    ConversationSnapshot readActive(
            Actor actor, UUID conversationId);

    // Kiểm tra lại state/epoch/revision khi commit,
    // ghi cả user và assistant như một đơn vị.
    CommitResult commitTurn(
            Actor actor,
            ConversationSnapshot snapshot,
            UUID turnId,
            String question,
            String answer);
}
~~~

**Hợp đồng quan trọng:** `commitTurn` phải thực hiện kiểm tra và ghi trong cùng một transaction hoặc cơ chế nguyên tử tương đương. Việc implement interface bằng hai lời gọi độc lập `isActive()` và `saveAll(...)` **không đáp ứng** hợp đồng này.

### 7.2. Dùng ChatClient không có Memory Advisor tự động ghi

Trong ví dụ thực hành về fencing, tạo ChatClient riêng cho đường xử lý được quản lý thủ công:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GuardedChatConfiguration {

    @Bean("guardedChatClient")
    ChatClient guardedChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem(
                        "Bạn là gia sư Java. Trả lời bằng tiếng Việt.")
                // Không gắn MessageChatMemoryAdvisor vào client này.
                .build();
    }
}
~~~

Service gọi model một lần, sau đó chỉ công bố thành công nếu ghi vào kho an toàn:

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class GuardedConversationService {

    private final GuardedConversationStore store;
    private final ChatClient chatClient;

    public GuardedConversationService(
            GuardedConversationStore store,
            @Qualifier("guardedChatClient") ChatClient chatClient) {
        this.store = store;
        this.chatClient = chatClient;
    }

    public String ask(
            Actor authenticatedActor,
            UUID conversationId,
            UUID turnId,
            String question) {

        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "Question must not be blank");
        }

        ConversationSnapshot snapshot =
                store.readActive(authenticatedActor, conversationId);

        // Đọc lịch sử từ snapshot đã phân quyền.
        // ChatClient này KHÔNG gắn Memory Advisor tự ghi.
        String answer = chatClient.prompt()
                .messages(snapshot.history())
                .user(question)
                .call()
                .content();

        CommitResult result = store.commitTurn(
                authenticatedActor,
                snapshot,
                turnId,
                question,
                answer);

        return switch (result) {
            case COMMITTED -> answer;

            case STALE_REVISION ->
                    throw new ResponseStatusException(
                            HttpStatus.CONFLICT,
                            "Conversation changed; retry with fresh history");

            case DELETED_OR_FORBIDDEN ->
                    throw new ResponseStatusException(
                            HttpStatus.NOT_FOUND,
                            "Conversation no longer accessible");
        };
    }
}
~~~

**Các ranh giới quan trọng của ví dụ:**

- `Actor` phải lấy từ principal/tenant đáng tin cậy; không phải dữ liệu do client tự khai.
- `readActive` cần thực sự kiểm tra quyền và trạng thái, không chỉ lấy lịch sử theo ID.
- `snapshot.history()` là bản copy có thứ tự và được giới hạn số message/token; không giữ tham chiếu mutable trong RAM dùng chung.
- Không tạo một `@Transactional` bọc toàn bộ `ask(...)`.
- `turnId` là idempotency key, nên được cấp/kiểm tra ở tầng API và lưu trong event store để chống retry trùng.
- Nếu revision bị thay đổi vì request khác, không trả câu trả lời dựa trên snapshot cũ như đã commit; có thể yêu cầu retry hoặc điều phối tuần tự.
- Nếu C1 bị xóa, không retry `ask` trên ID ấy.
- Dù ChatClient không có Memory Advisor, nó vẫn có thể có tool/RAG Advisor khác. Các side effects đó cũng cần bảo vệ riêng.
- Đây là kiến trúc **custom store**, không phải cách bọc `JdbcChatMemoryRepository` mặc định rồi mặc nhiên có fencing.

### 7.3. Khi cần dùng ChatMemory trong đường xử lý thủ công

Tầng đọc có thể sử dụng `chatMemory.get(memoryKey)` để lấy lịch sử, nhưng quyền phải được kiểm tra trước; tầng ghi **không được** gọi `chatMemory.add` ở ngoài transaction bảo vệ hoặc sau khi CAS thành công theo cách không nguyên tử.

Nếu backend cần tiếp tục dùng `MessageWindowChatMemory`, có thể tổ chức một adapter kiểm soát toàn bộ `ChatMemoryRepository.saveAll` bằng cùng hàng rào và transaction, hoặc chuyển sang một mô hình log/view do ứng dụng quản lý.

**Không trộn hai writer:** nếu đã chọn service ghi thủ công như trên, không gắn thêm `MessageChatMemoryAdvisor` tự động ghi cùng hội thoại ở `ChatClient` đó.

## 8. Vì sao Memory Advisor có thể ghi muộn sau lời gọi model?

Spring AI cung cấp `MessageChatMemoryAdvisor` để tự lấy và cập nhật history trong mỗi lần gọi:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient memoryClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory)
                        .build())
        .build();
~~~

Lời gọi truyền ID:

~~~java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = memoryClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID,
                verifiedMemoryKey))
        .call()
        .content();
~~~

Advisor đọc lịch sử trước mô hình và cập nhật bộ nhớ theo lifecycle sau khi có response. Trong Spring AI 2.1, Memory Advisor mặc định **nằm ngoài tool loop** và thường lưu user/final assistant response, không phải toàn bộ intermediate tool messages.

### 8.1. Mẫu sai: chỉ kiểm tra trước khi gọi ChatClient

~~~java
if (!conversationService.isActive(conversationId)) {
    throw new IllegalStateException("Deleted");
}

String answer = memoryClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, memoryKey))
        .call()
        .content();  // Advisor có thể ghi trước khi caller nhận answer.
~~~

Giữa `isActive(...)` và lần save của Advisor, một request xóa có thể đã commit. Kiểm tra lại `isActive()` **sau** khi `content()` trả về có thể quá muộn để chặn chính thao tác ghi của Advisor.

### 8.2. Những cách tiếp cận đúng về nguyên tắc

| Cách | Khi nên dùng | Điều phải bảo đảm |
| --- | --- | --- |
| **Manual history + guarded commit** như mục 7 | Muốn kiểm soát thứ tự, ghi và deletion barrier rõ | Không để Advisor nào tự ghi ngoài hàng rào |
| **Decorate/replace ChatMemoryRepository** | Muốn giữ API Memory Advisor cũ | Tất cả đường `saveAll` phải được fence tại transaction commit |
| **Session Memory + guarded session service** | Cần event log/turn/tool đầy đủ, lưu bền vững | Append/delete cũng phải phối hợp với trạng thái tombstone |
| **Per-conversation queue/lease** | Muốn tuần tự hóa toàn bộ lượt xử lý | Lease hết hạn và worker cũ phải bị fencing, không chỉ có mutex trong RAM |

Một decorator chỉ gọi `isActive()` rồi `delegate.saveAll()` không đủ khi giữa hai thao tác có thể xảy ra DELETE. Tương tự, chỉ dùng `synchronized` trên một instance Java không ngăn writer ở instance khác.

### 8.3. Vì sao không tự bật “memory advisor trong tool loop” để sửa lỗi?

Đưa Memory Advisor vào trong tool loop có thể làm nó nhìn thấy nhiều tool messages hơn, đồng thời **tăng số cơ hội ghi muộn**. Nó không giải quyết việc thu hồi quyền ghi. Không dùng việc đổi advisor order thay cho transaction/fencing.

## 9. API DELETE: đặt hàng rào trước khi dọn dữ liệu

Một quy trình API đáng tin cậy có hai pha:

1. **Pha A — chấp nhận xóa và khóa quyền ghi:** đổi `ACTIVE → DELETING`, tăng `epoch`, ghi event/outbox trong transaction ngắn.
2. **Pha B — dọn dữ liệu:** xóa history, vector, attachments và các bản sao được phép; sau khi hoàn tất active-store purge, đổi `DELETED`.

~~~mermaid
flowchart TD
    D["DELETE /conversations/C1"]
    ACL["Kiểm tra owner/tenant"]
    BAR["Transaction: ACTIVE -> DELETING, epoch++"]
    OUT["Outbox: ConversationDeleteRequested"]
    W["Purge worker có idempotency"]
    MEM["Xóa ChatMemory / event log"]
    VS["Xóa vector thuộc C1"]
    OBJ["Xóa file/cache/bản tóm tắt"]
    DONE["Đánh dấu DELETED"]
    D --> ACL --> BAR --> OUT --> W
    W --> MEM
    W --> VS
    W --> OBJ
    MEM --> DONE
    VS --> DONE
    OBJ --> DONE
~~~

Ví dụ SQL pha A:

~~~sql
BEGIN;

UPDATE app_conversation
SET state = 'DELETING',
    epoch = epoch + 1,
    revision = revision + 1,
    delete_requested_at = now()
WHERE id = :conversation_id
  AND tenant_id = :tenant_id
  AND owner_user_id = :owner_id
  AND state = 'ACTIVE';

-- Nếu row count = 1: ghi DELETE outbox event trong cùng transaction.
-- Nếu row count = 0: kiểm tra quyền/trạng thái hiện tại;
--   DELETING/DELETED -> idempotent response; không có quyền -> từ chối.

INSERT INTO app_outbox (
    event_id, aggregate_id, event_type, payload_json
) VALUES (
    :outbox_id, :conversation_id,
    'ConversationDeleteRequested', :payload
);

COMMIT;
~~~

**`app_outbox` là bảng nghiệp vụ cần định nghĩa riêng.** Đoạn SQL minh họa nhánh **UPDATE thành công**; không chạy INSERT nếu row count bằng 0. Cần ràng buộc duy nhất và cơ chế retry để tránh outbox trùng.

### 9.1. Pha B: dọn từng kho nhưng không mở lại quyền ghi

Purge worker đọc trạng thái `DELETING`, xác thực job đúng tenant/conversation/epoch, thực hiện các bước có thể retry:

- Xóa message trong ChatMemoryRepository (nếu phù hợp).
- Xóa event log/history nghiệp vụ của C1.
- Xóa vector memory và tài liệu upload riêng cho C1.
- Xóa cache, summary và file gắn với C1.
- Ghi trạng thái từng bước; retry nếu một kho đang lỗi.
- Chỉ chuyển `DELETED` khi điều kiện hoàn tất theo chính sách đã được xác minh.

Trong suốt pha B, mọi reader/writer thông thường đều bị chặn vì C1 **không còn ACTIVE**, kể cả nếu message vẫn tạm còn ở một backend chậm.

### 9.2. Vì sao nên trả 202 thay vì 204 ngay?

Một cách thiết kế API:

| Kết quả | Trường hợp |
| --- | --- |
| `202 Accepted` | Đã commit barrier, purge nhiều kho vẫn đang chạy |
| `204 No Content` | Đã hoàn tất chính sách xóa online có thể kiểm chứng |
| `404 Not Found` | Không có ID được phép truy cập (hoặc ẩn sự tồn tại) |
| `409 Conflict` | Tùy policy, một thao tác không thể xóa ngay, cần retry |
| `GET /deletion-requests/{id}` | Truy vấn trạng thái purge mà không trả nội dung hội thoại |

Không có quy tắc HTTP duy nhất cho mọi sản phẩm, nhưng phải **không báo “đã xóa hết” trước khi các kho dữ liệu đã thực sự đạt mức cam kết**.

## 10. Xóa từ nhiều kho: JDBC, Vector Store và lịch sử nghiệp vụ

Một ứng dụng Spring AI có thể dùng nhiều nguồn:

| Kho | Thường chứa gì? | Xóa bằng gì? | Race cần chặn |
| --- | --- | --- | --- |
| `ChatMemoryRepository` | Các message trong cửa sổ chat | `ChatMemory.clear(id)` hoặc API repository tương đương | Advisor ghi lại sau khi clear |
| `app_conversation_event` | Lịch sử đầy đủ do ứng dụng tự lưu | Transaction/delete theo tenant+conversation | Request đang append, retry |
| `VectorStore` | Embeddings của semantic memory hoặc tài liệu upload | `VectorStore.delete(Filter.Expression)` nếu backend hỗ trợ | Embedding/index job ghi muộn |
| `SessionRepository` | Session log và view (Spring AI 2.1) | API session thích hợp, ví dụ `SessionService.delete(id)` | Session Advisor append sau xóa |
| Cache | Prompt summary, response, retriever result | Eviction theo scope hoặc version | Cache miss kích hoạt tái tạo |
| Object storage | File/audio/image của hội thoại | API xóa có scope, ACL | Upload hoặc transcoding đang chạy |
| Job queue | Indexing, summarize, export | Dừng/đánh dấu job mất quyền | Job chạy chậm hoặc được retry |
| Backup/log | Bản sao và telemetry | Retention, quy trình xóa thích hợp | Dữ liệu có thể tồn tại lâu hơn online store |

**Xóa ChatMemory không xóa Vector Store.** Ngược lại, xóa vector không làm lịch sử JDBC biến mất. Cần một workflow chủ động phối hợp các kho.

### 10.1. Filter vector chỉ theo hội thoại đã xác minh

Giả sử ứng dụng tự ghi semantic-memory `Document` với metadata:

~~~json
{
  "tenantId": "t1",
  "conversationId": "t:t1:c:c1",
  "memoryScope": "conversation",
  "recordId": "m42"
}
~~~

Khi dọn các vector riêng của C1, một worker được ủy quyền có thể xây filter:

~~~java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class ConversationVectorPurger {

    private final VectorStore vectorStore;

    public ConversationVectorPurger(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void purge(PurgeScope authorized) {
        FilterExpressionBuilder b =
                new FilterExpressionBuilder();

        Filter.Expression target = b.and(
                b.eq("tenantId", authorized.tenantId()),
                b.eq("conversationId",
                        authorized.memoryKey()),
                b.eq("memoryScope", "conversation")
        ).build();

        vectorStore.delete(target);
    }
}

// Kiểu nghiệp vụ do ứng dụng định nghĩa,
// không phải class Spring AI:
record PurgeScope(
        String tenantId, String memoryKey, long deleteEpoch) {
}
~~~

`PurgeScope` phải do worker lấy từ tombstone/job đã xác thực, không dựng thẳng từ ID client. Cần xác minh metadata thực tế của từng pipeline; ví dụ trên **không phải schema mặc định** của `VectorStoreChatMemoryAdvisor`.

**Không dùng filter trống hoặc `deleteAll()` trên index chung** chỉ để dọn một cuộc trò chuyện. Tài liệu RAG chung của cả tổ chức không thuộc dữ liệu phải xóa khi một user xóa thread của mình.

### 10.2. Reindex muộn sau khi Vector Store đã được xóa

~~~mermaid
sequenceDiagram
    participant I as Embedding Job
    participant DB as Conversation Catalog
    participant V as VectorStore
    participant D as Delete Worker
    I->>DB: C1 ACTIVE, epoch=8
    I->>I: Tạo embedding chậm
    D->>DB: C1 -> DELETING, epoch=9
    D->>V: Xóa vectors C1
    V-->>D: Thành công
    I->>V: add(document C1)
    Note over V: Vector C1 hồi sinh
~~~

Chỉ kiểm tra trạng thái **trước khi bắt đầu embedding** không đủ. Worker ghi vector phải phối hợp với hàng rào tại thời điểm publish và với quy trình purge.

Đối với Vector Store ở hệ lưu trữ khác, không thể dùng một PostgreSQL transaction để nguyên tử hóa tất cả thao tác. Có thể kết hợp:

1. **Outbox/inbox** và versioned work item `(conversationId, epoch)`.
2. Không cho enqueue công việc mới khi `DELETING`.
3. Worker xác minh epoch/ACL lúc nhận và trước khi publish kết quả.
4. Phối hợp **per-conversation write lease với fencing** hoặc đợi/drain mọi writer đã cấp phép trước khi đánh dấu purge hoàn tất.
5. Nếu backend không có primitive write fencing, cho phép purge retry và **reconciliation** phát hiện/xóa các vector đến muộn.
6. Giữ trạng thái `DELETING` cho tới khi điều kiện “không còn writer có thể publish” và cleanup đã hoàn tất được bảo đảm, không chỉ tới khi một lệnh `delete(filter)` trả thành công.

Một lần kiểm tra catalog ngay trước `vectorStore.add` vẫn có race giữa kiểm tra và add. Cần thiết kế một **quy tắc phối hợp thật sự** (lock/lease/fence hỗ trợ ở ranh giới ghi, drain hoặc reconciliation) thay vì tuyên bố check-before-call là nguyên tử.

### 10.3. Chống xóa nhầm khi tài liệu được chia sẻ

Phân biệt:

- **Message và semantic memory riêng của C1:** có thể thuộc phạm vi xóa.
- **File riêng do người dùng tải vào C1:** xóa theo chính sách và ACL.
- **Document RAG của khóa học:** có thể được nhiều user dùng chung, không xóa vì C1 đã bị xóa.
- **User memory xuyên hội thoại có consent:** có chính sách quyền riêng và lifecycle riêng; không luôn đồng nghĩa xóa C1.
- **Dữ liệu đã được kết xuất ra hệ ngoài:** phải xử lý theo chính sách của hệ đích.

Xóa bằng key/metadata **phải biết loại dữ liệu**. Một câu `delete where tenantId=T1` có thể phá hủy toàn bộ ký ức của tenant, không chỉ C1.

## 11. Trong một instance và nhiều instance: khóa khác nhau thế nào?

### 11.1. Một JVM: khóa theo conversation ID

Một `ReentrantLock` hoặc executor tuần tự theo C1 có thể ngăn hai request trong một tiến trình ghi chồng nhau. Tuy nhiên:

- Một request có thể crash rồi retry ở nơi khác.
- Một instance mới không nhìn thấy lock của instance cũ.
- Lock trong RAM biến mất khi ứng dụng restart.
- Có thể rò rỉ lock objects nếu giữ khóa cho hàng triệu conversation mãi mãi.
- Không nên giữ lock xuyên toàn bộ thời gian gọi model nếu muốn xóa phản hồi nhanh.

Do đó mutex một JVM chủ yếu là **tối ưu điều phối cục bộ**, không phải hàng rào xóa bền vững.

### 11.2. Nhiều instance: fencing token bền vững

Nếu R1 chạy trên instance A và DELETE chạy trên B, mọi writer phải dùng trạng thái/epoch có thể nhìn thấy chung từ database hoặc một hạ tầng khóa phù hợp.

Một distributed lock hết TTL là chưa đủ:

~~~text
A lấy lease L1, đọc C1, bắt đầu model call lâu.
Lease L1 hết hạn.
B lấy lease L2, xóa C1.
A tỉnh lại và cố ghi.
~~~

Không được cho A ghi chỉ vì nó *từng có lease*. Writer phải mang **fencing token/epoch**; tầng lưu từ chối token cũ sau khi B thu hồi quyền.

Đối với một datastore chỉ chấp nhận lệnh `saveAll(id, messages)` mà không có token, **không thể bảo đảm fencing chỉ bằng cách truyền ID vào method đó**. Cần adapter hoặc protocol bên ngoài phối hợp với bước ghi.

### 11.3. Không dùng ThreadLocal làm bảo vệ duy nhất

Trong ứng dụng có `@Async`, `CompletableFuture`, Reactor `Flux` hoặc WebFlux, thread thực thi có thể thay đổi. `ThreadLocal<epoch>` có thể không được truyền qua ranh giới async hoặc bị tái sử dụng sai.

Nên truyền định danh `conversationId`, `epoch`, `turnId` dưới dạng context **tường minh**, gắn với work item hoặc reactor context thích hợp và xác minh ở boundary ghi. Với Memory Advisor cũ dùng repository interface không mang epoch, phải thiết kế adapter/context propagation có kiểm chứng; không dựa vào giả định thread luôn cố định.

## 12. Những hành động tool không thể “xóa ngược” chỉ bằng clear

Một cuộc trò chuyện có thể kích hoạt tool gọi hệ thống bên ngoài:

~~~text
User: "Gửi bản tóm tắt tiến độ cho giáo viên"
  -> Assistant gọi sendEmail()
  -> User xóa hội thoại
  -> sendEmail thực sự gửi email
~~~

Sau khi email được gửi, `chatMemory.clear` không thể thu hồi email đó. Với tác vụ ghi dữ liệu hoặc phát sinh side effect, cần chính sách mạnh hơn:

1. Kiểm tra quyền tool **trước khi thực thi**, không chỉ khi mô hình đề xuất.
2. Nếu hành động gắn chặt với C1, kiểm tra trạng thái/epoch ngay tại lúc enqueue hoặc dispatch.
3. Với workflow hỗ trợ, dùng một **outbox cho lệnh tool**; dispatcher kiểm tra fence trước khi phát hành side effect.
4. Sử dụng idempotency key để retry không thực thi gửi email/thanh toán hai lần.
5. Nếu hành động đã commit, báo trạng thái thực tế và dùng thao tác bù trừ **nếu hệ ngoài hỗ trợ**.
6. Cung cấp xác nhận riêng cho hành động nhạy cảm thay vì coi chat delete là thao tác thu hồi quyền tool tổng quát.

### 12.1. Ranh giới bất khả hồi tố

Lệnh xóa có thể chặn **lưu trữ tương lai** và xóa dữ liệu trong các kho do ứng dụng kiểm soát, nhưng không thể thay đổi một sự kiện đã xảy ra:

- Nội dung đã được gửi sang provider LLM.
- Phần response đã stream tới trình duyệt.
- Email đã gửi hoặc API ngoài đã thực thi.
- Nội dung đã được user tải xuống.
- Dữ liệu còn trong backup theo retention.

Vì vậy, phải phân biệt “ngăn thông tin tiếp tục xuất hiện” với “hoàn tác mọi tác động đã từng xảy ra”.

## 13. Streaming: không thể rút lại chunk đã gửi

Với `ChatClient.prompt().stream()`, model có thể trả dần các chunk trong khi một DELETE xảy ra.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant API as Streaming API
    participant M as ChatModel
    participant DB as Conversation Catalog
    U->>API: Bắt đầu stream C1
    API->>DB: Snapshot epoch=5, ACTIVE
    API->>M: Bắt đầu stream
    M-->>API: Chunk 1
    API-->>U: Chunk 1
    U->>API: DELETE C1
    API->>DB: DELETING, epoch=6
    M-->>API: Chunk 2
    API->>DB: Kiểm tra epoch/state
    Note over API: Hủy stream và không gửi tiếp
~~~

Nếu chunk 1 đã gửi cho client, backend không thể “thu hồi” byte đã thấy. Nhưng có thể ngăn các chunk tiếp theo và ngăn việc ghi transcript cuối bằng commit fence.

### 13.1. Hai chiến lược hiển thị

| Chiến lược | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Stream ngay lập tức, kiểm tra định kỳ | UX nhanh | Dữ liệu đã stream trước xóa không thể rút lại |
| Buffer toàn bộ rồi chỉ gửi sau khi commit fence | Không trả success sau khi xóa giữa chừng | Mất UX streaming, tốn RAM/bandwidth |
| Stream với generation ID/epoch trong event | Frontend có thể bỏ chunk từ phiên cũ | Chỉ phòng UI sai; không thu hồi được byte đã nhận |

Một giải pháp thực dụng: API stream có `turnId` và `epoch`, backend kiểm tra trạng thái ở các điểm hợp lý; khi xóa, hủy/cắt luồng, gửi event `conversation-deleted` nếu kênh còn mở, và không commit final response. Frontend cũng phải xóa UI state/cache và không tự tạo lại C1 khi nhận chunk cũ.

### 13.2. Đừng cho stream bị hủy ghi một lượt “hoàn chỉnh”

Theo Spring AI, stream có thể kết thúc bằng `complete`, `error` hoặc `cancel`. Các trường hợp này không tương đương nhau. Memory Advisor hoặc code tự viết cần chính sách lưu rõ:

- Nếu complete và epoch còn hợp lệ → commit theo hợp đồng.
- Nếu cancel sau khi deletion barrier → **không commit**.
- Nếu error từ provider → không đánh dấu câu trả lời hoàn chỉnh.
- Nếu phần transcript cần audit → có thể ghi trạng thái `INCOMPLETE/CANCELLED` vào event log có quyền, nhưng không nhập thành message hoàn chỉnh cho prompt.
- Nếu retry → chống duplicate bằng idempotency key.

**Không mặc định streaming được bảo vệ chỉ vì request mở đầu đã vượt qua `isActive`.**

## 14. Retry, timeout, idempotency và trạng thái giao dịch

Hệ thống phân tán thường có retry ở browser, gateway, queue, provider SDK và worker. Một `POST` có thể chạy nhiều lần dù user chỉ bấm một lần.

### 14.1. Idempotency key cho lượt chat

Một thiết kế event có:

- `conversationId` định danh hội thoại.
- `turnId` định danh lượt gửi.
- `requestId` dùng cho correlation/observability.
- `epoch` chống request của vòng đời cũ.
- `revision` chống hai lượt cùng snapshot.
- `eventId` giúp chống ghi trùng.

Ví dụ ràng buộc:

~~~sql
CREATE UNIQUE INDEX uq_chat_turn
ON app_conversation_event (
    tenant_id, conversation_id, turn_id, role
);
~~~

Ràng buộc này chỉ phù hợp schema ví dụ **mỗi turn có tối đa một USER và một ASSISTANT**. Nếu một lượt có nhiều assistant/tool events, cần khóa idempotency/sequence khác. Không áp dụng ràng buộc trên vào log công cụ đầy đủ nếu nó cấm các events hợp lệ.

### 14.2. Xử lý kết quả retry

| Trường hợp | Phản hồi phù hợp |
| --- | --- |
| Turn ID đã commit, hội thoại vẫn ACTIVE | Trả kết quả đã lưu nếu caller còn quyền; không gọi model lần nữa |
| Turn ID đang xử lý | Trả trạng thái đang chạy hoặc từ chối retry song song |
| Turn ID xung đột với nội dung khác | Báo lỗi idempotency conflict |
| Hội thoại chuyển DELETING sau lần gọi đầu | Không trả lại nội dung đã xóa như một success bình thường |
| Conversation đã DELETED | Không tạo lại ID; trả not found/gone theo policy |
| Xóa được gọi lần thứ hai | Giữ trạng thái đang xóa/đã xóa, không tạo job gây hại |

### 14.3. Timeout không đồng nghĩa đã dừng việc ghi

Một HTTP timeout chỉ cho biết caller không nhận kết quả đúng hạn. Provider hoặc worker có thể vẫn hoạt động. Bất kỳ callback/response đến muộn đều phải đi qua **cửa commit với fencing**.

Trong quá trình xóa, các lượt chưa hoàn tất có thể được đánh dấu `CANCEL_REQUESTED` để tối ưu dừng; **nhưng kể cả khi không hủy được**, chúng vẫn phải bị từ chối ghi nhờ state/epoch.

## 15. Nhất quán ở mức nào: tuyến tính và nhất quán sau cùng

### 15.1. Trong một database: tuyến tính hóa bước cấm ghi

Nếu mọi writer và DELETE đều phối hợp qua cùng row lock/CAS:

- DELETE có một **điểm commit** chuyển state sang DELETING.
- Writer commit trước điểm ấy sẽ bị cleanup sau đó xóa.
- Writer đến sau điểm ấy phải bị từ chối.
- Snapshot/history phải được xác minh theo quyền và state khi đọc.

Đây là phạm vi có thể thiết kế bảo đảm mạnh trong **một hệ lưu trữ giao dịch**.

### 15.2. Giữa nhiều kho: thường cần eventual consistency

Với PostgreSQL, Vector Store, Redis, S3 và queue độc lập, một transaction địa phương không thể bảo đảm xóa nguyên tử toàn bộ. Ta cần:

- Tombstone chặn reads/writes bên ngoài.
- Outbox job theo trạng thái để retry không bỏ sót kho.
- Cơ chế chống write-after-delete ở từng pipeline ghi.
- Reconciliation/quét dữ liệu phái sinh còn sót.
- Hoàn tất và ghi nhận được mỗi bước purge.
- Quy định độ trễ mục tiêu và retention thay vì tuyên bố “đồng bộ ngay”.

**Tombstone giúp hệ thống không hiển thị dữ liệu còn sót trong quá trình dọn**, nhưng không có nghĩa dữ liệu vật lý đã được xóa. Việc kiểm soát quyền đọc và cleanup phải được xử lý song song.

### 15.3. Cache và index không phải nguồn chân lý cho state

Một cache `ACTIVE` có thể đã cũ đúng lúc DELETE commit ở DB. Không dựa hoàn toàn vào cache để cho phép commit. Dữ liệu trạng thái có tính quyết định phải được kiểm tra ở hệ thống sở hữu quyền và version/fence.

Cache được dùng tối ưu ở bước sàng lọc, nhưng **cửa ghi cuối phải tham chiếu nguồn có khả năng đồng bộ/transaction**. Với một request đã có dữ liệu cũ trong RAM, kết quả cũ không được tự ghi lại khi nhận event cache invalidation muộn.

## 16. Kiểm thử race bằng CountDownLatch, không dùng Thread.sleep

Đối với race condition, bài kiểm thử dựa vào `Thread.sleep(100)` có thể thỉnh thoảng đạt, thỉnh thoảng thất bại tùy máy, CPU và lịch chạy. Cần **chủ động điều khiển thời điểm** để tạo đúng thứ tự:

1. Worker đọc state ban đầu.
2. Worker đứng chờ như đang gọi model.
3. Test xóa conversation và xác nhận barrier đã có hiệu lực.
4. Cho worker tiếp tục và cố commit.
5. Kiểm tra commit bị từ chối, không có dữ liệu mới.

### 16.1. Ví dụ JUnit 5 với fake store cùng tiến trình

Đây là **test logic hàng rào ở một JVM**, chưa thay thế kiểm thử tích hợp với PostgreSQL, Message Advisor hoặc nhiều instance.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class DeleteBarrierRaceTest {

    enum State { ACTIVE, DELETING }

    record Snapshot(long epoch, long revision) {
    }

    static final class FakeConversation {
        private State state = State.ACTIVE;
        private long epoch = 1;
        private long revision = 0;
        private final List<String> messages = new ArrayList<>();

        synchronized Snapshot snapshot() {
            if (state != State.ACTIVE) {
                throw new IllegalStateException("Deleted");
            }
            return new Snapshot(epoch, revision);
        }

        synchronized boolean commitIfValid(
                Snapshot expected, String answer) {

            if (state != State.ACTIVE
                    || expected.epoch() != epoch
                    || expected.revision() != revision) {
                return false;
            }

            messages.add(answer);
            revision++;
            return true;
        }

        synchronized void delete() {
            state = State.DELETING;
            epoch++;
            revision++;
            messages.clear();
        }

        synchronized int messageCount() {
            return messages.size();
        }

        synchronized State state() {
            return state;
        }
    }

    @Test
    void deletionWinsAndBlocksLateResponse() throws Exception {
        FakeConversation store = new FakeConversation();
        CountDownLatch modelStarted = new CountDownLatch(1);
        CountDownLatch releaseModel = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<Boolean> result = executor.submit(() -> {
                Snapshot old = store.snapshot();
                modelStarted.countDown();

                if (!releaseModel.await(5, TimeUnit.SECONDS)) {
                    throw new AssertionError(
                            "Test model was not released");
                }

                // Mô phỏng lời gọi model vừa hoàn tất.
                return store.commitIfValid(old, "late answer");
            });

            assertTrue(
                    modelStarted.await(5, TimeUnit.SECONDS));

            // Barrier thắng khi model vẫn còn đang chờ.
            store.delete();
            releaseModel.countDown();

            assertFalse(
                    result.get(5, TimeUnit.SECONDS));
            assertEquals(0, store.messageCount());
            assertEquals(State.DELETING, store.state());
        }
        finally {
            releaseModel.countDown();
            executor.shutdownNow();
        }
    }

    @Test
    void writeBeforeDeleteIsAlsoRemoved() {
        FakeConversation store = new FakeConversation();
        Snapshot first = store.snapshot();

        assertTrue(store.commitIfValid(first, "early answer"));
        assertEquals(1, store.messageCount());

        // Xóa thắng ở bước tiếp theo, dọn cả lượt đã commit.
        store.delete();
        assertEquals(0, store.messageCount());

        // Không thể mở lại bằng snapshot cũ.
        assertFalse(
                store.commitIfValid(first, "should not resurrect"));
        assertThrows(
                IllegalStateException.class,
                store::snapshot);
    }

    @Test
    void newerRevisionRejectsAnOlderResponse() {
        FakeConversation store = new FakeConversation();
        Snapshot a = store.snapshot();
        Snapshot b = store.snapshot();

        assertTrue(store.commitIfValid(a, "answer A"));
        assertFalse(store.commitIfValid(b, "stale answer B"));
        assertEquals(1, store.messageCount());
    }
}
~~~

**Phạm vi kết luận:** synchronized giúp mô phỏng tính nguyên tử, epoch và revision trong một JVM. Nó **không chứng minh** ứng dụng nhiều instance hoặc `JdbcChatMemoryRepository` mặc định an toàn. Phải thay fake store bằng transaction/CAS thật và kiểm thử với database/provider thực tế.

### 16.2. Kiểm thử tích hợp với MessageChatMemoryAdvisor

Một bài test tích hợp giá trị là đặt một **blocking model fake** trong ChatClient có Memory Advisor:

1. Bắt đầu request R1; fake model nhận prompt rồi chặn trước khi trả response.
2. Khi R1 đang chờ, gọi DELETE C1 và commit tombstone.
3. Nhả fake model.
4. Xác minh adapter repository **không cho ghi mới** và API không trả success.
5. Mở lại C1 qua API: bị từ chối, không có history được phép đọc.
6. Kiểm tra trực tiếp kho lưu để phát hiện message nào vẫn được tạo.
7. Chạy lại với `VectorStoreChatMemoryAdvisor` hoặc job embedding để kiểm tra vector late write.

Nếu dùng `MessageChatMemoryAdvisor` mặc định với repository không có fencing, **bài test này có thể chứng minh hệ thống đang lỗi**. Đừng sửa test bằng cách chèn một `isActive()` sau `ChatClient.call().content()` rồi coi như đã bảo vệ được bước ghi bên trong Advisor.

### 16.3. Kiểm thử nhiều instance

Chạy instance A và B với database/queue chung:

- A bắt đầu model call R1 và giữ `epoch=10`.
- B nhận DELETE C1, commit `DELETING/epoch=11`.
- A nhận model response rồi cố ghi.
- DB phải từ chối write của A, dù instance A không nhìn thấy cache invalidation của B.
- Queue worker đang reindex cũng phải tuân thủ chính sách không publish dữ liệu đã bị thu hồi.
- Nếu B crash giữa pha dọn, worker khác tiếp tục purge nhờ outbox/status.

Một test dùng chung lock JVM **không** thay được kịch bản này.

## 17. Ma trận kiểm thử bắt buộc

| Kịch bản | Thứ tự điều khiển | Kết quả mong đợi |
| --- | --- | --- |
| **Delete trước khi model kết thúc** | R1 start → delete → R1 finish | Commit R1 bị từ chối |
| **Ghi trước DELETE** | R1 commit → delete | Cleanup xóa lượt R1 |
| **Hai lượt cùng snapshot** | R1/R2 đọc revision 1 → R1 commit → R2 commit | R2 phát hiện stale revision |
| **Xóa hai lần** | DELETE → DELETE lại | Không mở lại ID, không tạo dữ liệu sai |
| **Retry POST sau DELETE** | DELETE → POST cũ retry | Từ chối, không tự cấp lại ID |
| **Stale cache ACTIVE** | DB DELETING, cache vẫn ACTIVE | Final commit vẫn bị chặn |
| **Tool đang chạy** | Tool start → DELETE → tool complete | Ghi trong chat bị chặn, side effect có chính sách |
| **Streaming** | Chunk 1 → DELETE → Chunk 2 | Không commit final; giới hạn phát chunk mới |
| **Index chậm** | Embedding start → purge vector → index publish | Không tồn tại vector sau khi purge hoàn tất |
| **Job dọn crash** | Tombstone commit → một kho lỗi | Trạng thái vẫn DELETING, retry được |
| **Wrong tenant** | U2 biết ID của U1 và gọi DELETE | Bị từ chối trước khi xóa |
| **Archive thay delete** | Chỉ archive C1 | Theo chính sách read/write riêng, không đồng nghĩa purge |
| **Tài liệu RAG chung** | Xóa C1 | Tài liệu dùng chung vẫn còn |
| **Full event log** | C1 có tool call/result | Xóa scope đúng, không xóa ngoài tenant |
| **Old lease holder** | Worker A lease hết hạn → B xóa → A write | Fencing token cũ bị từ chối |
| **Provider timeout** | Model timeout nhưng callback đến muộn | Không ghi sau barrier |
| **Tombstone hết retention** | ID cũ được retry rất muộn | Không tái sử dụng ID, có chính sách chống resurrection |
| **Không có metadata vector** | Document thiếu conversationId | Không dùng truy vấn xóa toàn index; phân loại xử lý riêng |

## 18. Giám sát và vận hành

Đo được race mà không ghi nội dung chat:

| Metric/log field | Ý nghĩa |
| --- | --- |
| `delete_requested_total` | Số yêu cầu xóa nhận được |
| `delete_barrier_committed_total` | Số lần chuyển sang DELETING thành công |
| `conversation_commit_rejected_total` | Ghi bị chặn vì state/epoch/revision |
| `late_write_prevented_total` | Số lượt bị từ chối sau khi đã xóa |
| `purge_step_retry_total` | Số lần một kho dữ liệu cần retry |
| `purge_duration_seconds` | Độ trễ từ hàng rào tới hoàn tất active stores |
| `vector_orphans_found_total` | Số bản ghi vector còn sót khi reconciliation |
| `tool_after_delete_attempt_total` | Tool định thực thi sau barrier |
| `stream_cancelled_on_delete_total` | Stream bị hủy khi hội thoại bị xóa |
| `conversation_revision_conflict_total` | Hai lượt cùng snapshot gây CAS conflict |

Những tên metric là **gợi ý của ứng dụng**, không phải meter mặc định Spring AI. Có thể đưa chúng vào Micrometer/observability tùy dự án.

### 18.1. Cảnh báo nên đặt

- Có **bất kỳ write thành công** vào conversation đang DELETING/DELETED.
- Worker purge bị kẹt quá SLA.
- Reconciliation liên tục tìm được vector mới thuộc ID đã xóa.
- Tỷ lệ CAS conflict tăng đột ngột.
- Retry outbox cùng job ID tăng bất thường.
- Thông báo UI “đã xóa” nhưng active data vẫn truy hồi được qua API.
- Tool side effect bị thực thi cho một turn đã bị thu hồi.

### 18.2. Không log nội dung để đo race

Log nên gồm `tenantId` đã làm mờ, hash conversation ID, request/turn ID, epoch, revision, state, timestamps và kết quả. Không log prompt, câu trả lời, embedding source, raw tool results hoặc API key chỉ vì đang debug.

**ID khó đoán không phải bí mật cấp quyền.** Mọi endpoint tra trạng thái/deletion job vẫn phải xác thực người gọi và tenant.

## 19. Cách chọn giải pháp theo tình huống

| Tình huống | Giải pháp ưu tiên | Cần thêm |
| --- | --- | --- |
| Demo một user, in-memory | Giới hạn request đồng thời và trạng thái xóa | Không bảo đảm qua restart; giải thích giới hạn |
| Backend JDBC một instance | Transaction + row lock/CAS | Bảo đảm mọi write đi qua guarded store |
| Backend JDBC nhiều instance | State/epoch trong DB chung + guarded commit | Outbox/worker, idempotency |
| Memory Advisor tự ghi | Decorate repository với write fencing **nguyên tử**, hoặc tách manual history | Không chỉ check trước/sau call |
| Cần đầy đủ tool transcripts | Session Memory/event log với guarded append/delete | Tool authorization và quản lý phiên |
| Vector Store riêng | Outbox + fencing workflow + drain/reconciliation | Kiểm tra metadata, xóa đúng scope |
| Chat streaming | Cancel + check generation/epoch + guarded final commit | Không thể rút lại chunk đã gửi |
| Tool có side effect | Xác thực quyền ở dispatch/commit, idempotency | Compensation nếu hệ ngoài hỗ trợ |
| Nội dung nhạy cảm cần xóa nhiều kho | Tombstone + trạng thái purge + audit | SLA, backup/retention và thông báo minh bạch |

### 19.1. Trade-off hiệu năng

- Kiểm tra DB state ở mỗi commit thêm một transaction ngắn, nhưng tránh mất nhất quán nghiêm trọng.
- Giữ row lock trong model call giảm concurrency quá mạnh; không nên làm.
- Chạy purge đồng bộ toàn bộ các kho có thể làm DELETE mất nhiều giây/phút hoặc timeout; tombstone + worker thường dễ vận hành hơn.
- Optimistic concurrency có thể làm nhiều request song song thất bại; nếu trải nghiệm yêu cầu gửi đồng thời, có thể dùng queue tuần tự theo conversation.
- Tombstone và event log tăng dung lượng; retention phải được thiết kế, không xóa tùy tiện khiến retry cũ có cơ hội hồi sinh dữ liệu.

## 20. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân gốc | Hướng xử lý |
| --- | --- | --- |
| Xóa rồi chat lại xuất hiện | Memory Advisor ghi sau `clear` | Guarded repository hoặc manual commit có fencing |
| Chỉ kiểm tra `isActive()` vẫn lỗi | TOCTOU giữa check và save | Check nguyên tử tại commit |
| Không thấy lỗi trên một JVM nhưng lỗi production | Chỉ dùng `synchronized` | Lock/version ở hệ lưu dùng chung |
| Model call bị chậm khi DELETE | Giữ row lock DB suốt LLM call | Tách snapshot/model/short commit |
| Vector vẫn có dữ liệu sau purge | Job index đến muộn | Drain/fence worker và reconciliation |
| Xóa C1 làm mất tài liệu toàn tenant | Filter xóa thiếu memoryScope/conversation | Kiểm tra schema/ACL và purge theo phạm vi |
| Truy vấn vẫn thấy C1 khi DELETING | Reader chỉ đọc repository, bỏ qua tombstone | Chặn truy xuất ở service/catalog |
| HTTP timeout rồi ghi lại dữ liệu | Callback/retry vẫn chạy | Mọi write dùng epoch/revision check |
| Stream vẫn phát sau DELETE | Không xử lý cancel/generation | Kiểm tra state, hủy và chặn final commit |
| Tool gửi email dù chat bị xóa | Side effect không có guard | Tool dispatch fencing, idempotency, compensation |
| 202 được hiển thị thành “đã xóa vĩnh viễn” | UI không phân biệt barrier/purge | Trình bày trạng thái theo cam kết |
| Xóa conversation rồi reopen cùng ID | Code tự động `findOrCreate` | Không tái sử dụng tombstoned ID |
| CAS liên tục 409 | Hai lượt chạy chung snapshot | Queue hoặc retry có ngữ cảnh mới |
| Purge dở sau restart | Không có durable outbox/status | Retry worker có idempotency |
| Đã clear ChatMemory nhưng RAG còn nhớ | Vector Store lưu độc lập | Phân biệt memory/vector và purge từng kho |
| User biết ID người khác và xóa được | Không kiểm tra tenant/owner | ACL tại API và kho lưu |

## 21. Bài thực hành: chứng minh xóa không bị “hồi sinh”

**Bối cảnh:** xây dựng một ứng dụng Spring Boot kết hợp ChatClient, ChatMemory theo conversation ID, PostgreSQL làm kho metadata và Vector Store chứa ký ức hội thoại. Một user có thể gửi câu hỏi rồi xóa thread ngay khi model đang xử lý.

### 21.1. Chuẩn bị

1. Tạo bảng `app_conversation` với `state`, `epoch`, `revision`, `next_sequence`, tenant và owner.
2. Tạo bảng `app_conversation_event` với event/message ID, turn ID, role, body và sequence.
3. Tạo một `GuardedConversationStore` có hai đường `readActive` và `commitTurn` đúng hợp đồng.
4. Tạo ChatClient **không có Memory Advisor tự ghi** cho đường thủ công; chỉ thêm history đã được xác thực.
5. Tạo route `POST /conversations/{id}/messages` và `DELETE /conversations/{id}`.
6. Với route xóa, chuyển state sang DELETING, tăng epoch và ghi outbox event trong cùng transaction.
7. Worker dọn dữ liệu ChatMemory/event log và Vector Store có scope C1, ghi lại trạng thái mỗi bước.
8. Trả API status có ý nghĩa `202` hoặc `204` theo mức xóa đã hoàn tất.

### 21.2. Các bài test cần thực hiện

**Thí nghiệm A — xóa thắng:** tạo C1, chặn fake model trước khi trả lời; gọi DELETE C1; nhả model; xác nhận không có USER/ASSISTANT event mới và API không báo thành công.

**Thí nghiệm B — ghi thắng:** tạo C2; commit lượt mới; sau đó DELETE C2; dọn kho; xác nhận lượt đã ghi được xóa.

**Thí nghiệm C — hai tin nhắn song song:** R1 và R2 cùng đọc revision ban đầu; chỉ một lượt được commit; lượt còn lại nhận `STALE_REVISION` hoặc được queue/retry theo chính sách. Không xảy ra mất message do `saveAll`.

**Thí nghiệm D — vector reindex muộn:** tạo memory entry C3, trì hoãn embedding job, xóa C3, cho job tiếp tục; xác nhận writer bị fencing hoặc reconciliation xóa kết quả đến muộn, không đánh dấu purge hoàn tất sai.

**Thí nghiệm E — tool side effect:** mô phỏng tool có trạng thái `PENDING/SENT`. Xóa C4 khi tool đang chờ; kiểm tra job chưa dispatch bị hủy, job đã SENT được ghi trạng thái đúng và không tự tuyên bố hoàn tác.

**Thí nghiệm F — streaming:** stream một số chunk, xóa C5; xác nhận không có final commit; frontend không khôi phục C5 từ callback trễ.

**Thí nghiệm G — đa tenant:** U1/T1 có C6; U2/T2 biết ID C6 nhưng không thể đọc, xóa hoặc gọi tool trên C6. Đừng coi việc biết UUID là quyền.

**Thí nghiệm H — restart:** commit tombstone và outbox event, restart server khi purge mới hoàn thành một nửa; worker tiếp tục xóa đúng scope mà không tạo lại dữ liệu.

### 21.3. Kết quả cần thu thập

| Chỉ số | Cách kiểm tra |
| --- | --- |
| Conversation state | `ACTIVE/DELETING/DELETED` trong catalog |
| Epoch/revision | Tăng đúng khi xóa và khi ghi |
| Commit result | `COMMITTED/STALE_REVISION/DELETED_OR_FORBIDDEN` |
| Message count | Query repository/event store đã phân quyền |
| Vector count | Query Vector Store theo metadata scope |
| Outbox state | Pending, retry, completed, dead-letter |
| Client response | Không trả answer thành công nếu commit bị từ chối |
| Tool side effect | Kiểm tra hệ thống ngoài, không chỉ history |
| Latency/cost | Model calls không cần thiết, purge duration, token usage |

### 21.4. Tiêu chí đạt

- Một lượt model đã bắt đầu trước DELETE **không thể** ghi sau hàng rào xóa.
- Nếu lượt ghi commit trước DELETE, cleanup xóa được lượt ấy.
- Hệ nhiều instance không phụ thuộc lock RAM của một node.
- Không có code path nào gọi `ChatMemoryRepository.saveAll` hoặc `VectorStore.add` mà bỏ qua hàng rào thích hợp.
- Xóa có thể retry; khi một kho lỗi, trạng thái không bị ghi thành DELETED sai.
- User/tenant không bị trộn quyền, dữ liệu và ID.
- Stream/tool side effects có hợp đồng xử lý riêng; không hứa rollback điều không thể rollback.
- Có kiểm thử mà kết quả không phụ thuộc `Thread.sleep`.

## 22. Câu hỏi tự kiểm tra

**1. Tại sao `chatMemory.clear(id)` thành công vẫn có thể thấy hội thoại xuất hiện lại?**

Vì một request đọc lịch sử trước khi xóa có thể hoàn tất sau đó và Memory Advisor/worker ghi message mới dưới cùng ID. `clear` không tự tạo tombstone hoặc thu hồi writer.

**2. Kiểm tra `isActive(id)` ngay trước khi gọi model đã đủ chưa?**

Chưa. DELETE có thể xảy ra khi model đang sinh câu trả lời. Phải kiểm tra lại một cách nguyên tử ở ranh giới ghi.

**3. `epoch` và `revision` khác nhau thế nào?**

`epoch` dùng để fencing request thuộc vòng đời đã bị thu hồi; `revision` phát hiện request đang xử lý trên snapshot nội dung cũ.

**4. Vì sao không giữ `@Transactional` suốt thời gian gọi LLM?**

Vì transaction có thể giữ DB connection/row lock nhiều giây, tăng timeout và contention. Tách đọc snapshot, model call và transaction commit ngắn.

**5. Nếu request commit trước DELETE thì có được giữ lại không?**

Không nếu DELETE yêu cầu xóa hội thoại. Lượt commit trước có thể hợp lệ về thứ tự, nhưng cleanup của DELETE phải bao gồm nó.

**6. Một Memory Advisor tự ghi có thể vượt hàng rào nếu chỉ kiểm tra ở service không?**

Có. Advisor có thể ghi trong lifecycle trước khi `ChatClient.call().content()` trả về. Phải bảo vệ repository hoặc dùng đường ghi thủ công không có Advisor tự ghi.

**7. Vì sao `synchronized` không đủ trong hệ nhiều replica?**

Vì mutex chỉ tồn tại trong một JVM. Instance khác hoặc worker queue có thể ghi song song; cần state/fence ở nguồn chia sẻ.

**8. Có thể xóa Vector Store một lần rồi đánh dấu DELETED ngay không?**

Không nếu vẫn có embedding/index worker đang chạy và có thể publish sau đó. Cần phối hợp writer, retry/reconciliation và kiểm tra điều kiện hoàn tất.

**9. `202 Accepted` và `204 No Content` biểu thị điều gì?**

Theo thiết kế mẫu: 202 khi barrier đã commit nhưng purge đang chạy; 204 khi mức xóa online được cam kết đã hoàn tất. Không coi hai mã là lời hứa về backup ngoài phạm vi.

**10. Khi một tool đã gửi email xong trước khi người dùng xóa chat, có thể thu hồi bằng ChatMemory không?**

Không. Side effect ở hệ ngoài cần trạng thái thật, idempotency hoặc compensation nếu hệ đích hỗ trợ.

**11. Hủy một stream có bảo đảm không còn byte nào tới người dùng không?**

Không. Chunk đã gửi không thể rút lại. Có thể chặn những chunk tiếp theo và không ghi response hoàn chỉnh sau khi deletion barrier có hiệu lực.

**12. Tại sao cần tombstone dù đã xóa vật lý tất cả message?**

Để tránh retry/job trễ hoặc logic tạo lại ID cũ dẫn đến resurrection. ID cần có vòng đời và trạng thái bền vững.

**13. Khi R1 và R2 cùng revision, có thể chỉ ghi cả hai mà không kiểm tra xung đột không?**

Có thể nếu sản phẩm thiết kế append độc lập và thứ tự phản hồi có kiểm soát, nhưng không được ngầm dùng `saveAll` thay snapshot. Nếu mỗi response dựa vào cùng history cũ, cần quyết định queue, retry hoặc phân nhánh, thay vì tự xem hai lượt là tuyến tính.

**14. Chỉ giữ active-store data trong database thì việc xóa có đơn giản hơn không?**

Có thể mạnh hơn nếu mọi writer và DELETE chia sẻ một transaction/lock, nhưng vẫn cần xem xét provider đã nhận prompt, cache, tool side effects và retention. “Cùng database” không tự bảo đảm nếu repository bỏ qua transaction chung.

**15. Vì sao Session Memory không tự giải quyết mọi race condition khi xóa?**

Append-only log và API session giúp quản lý sự kiện rõ hơn, nhưng nếu append từ một worker cũ không kiểm tra trạng thái/epoch, vẫn có thể xảy ra write-after-delete. Cần thiết kế concurrency và deletion barrier ở tầng session service/repository.

## 23. Ghi nhớ cốt lõi

Trong hệ Spring AI có nhiều request, câu hỏi không chỉ là **“đã xóa message chưa?”** mà là **“sau thời điểm thu hồi quyền ghi, có tiến trình nào còn có thể lưu hoặc phát tán dữ liệu của hội thoại này không?”**

Một thiết kế vững cần:

1. **Tombstone bền vững:** `ACTIVE → DELETING → DELETED`, không tái sử dụng ID.
2. **Fencing tại commit:** state/epoch/revision được xác minh nguyên tử cùng thao tác ghi, không chỉ trước LLM call.
3. **Memory Advisor được quản lý:** không để `MessageChatMemoryAdvisor`/`ChatMemoryRepository.saveAll` ghi ngoài hàng rào.
4. **Giao dịch ngắn:** không giữ DB lock suốt lời gọi ChatModel.
5. **Purge nhiều kho:** ChatMemory, Session Memory, Vector Store, event log, file, cache và backup theo chính sách.
6. **Chống worker trễ:** outbox, idempotency, fencing/drain, retry và reconciliation.
7. **Trung thực về tác động:** stream đã gửi và tool side effect đã commit không thể bị `clear` tự hoàn tác.
8. **Bảo mật và quan sát:** quyền theo tenant/user, metrics an toàn, kiểm thử race có lịch trình xác định.

Theo tài liệu Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã deprecated, hướng nâng cấp là **Session Memory** với log sự kiện và view prompt. Tuy vậy, nguyên tắc **xóa phải chặn được writer cũ** vẫn áp dụng cho cả hệ thống dùng ChatMemory lẫn Session Memory. Chuyển API mà không thiết kế deletion barrier không tự làm biến mất race condition.

### Tài liệu tham khảo chính thức

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory.get/add/clear`, repository, conversation ID bắt buộc và hướng chuyển Session Memory.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Memory Advisor, lifecycle call/stream và `ChatClient`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vị trí Memory Advisor trong tool loop và các intermediate messages.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only log, session service, JDBC repository và view prompt.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `delete(Filter.Expression)`, metadata filters và việc chọn backend.
- [Spring AI — Upgrade to 2.1](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): deprecation ChatMemory, hướng Session Memory và migration.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): nguyên tắc transaction boundaries và xử lý lỗi khi truy cập dữ liệu.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row-level locks, thứ tự ghi/xóa và transaction concurrency.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): các mức isolation, snapshot và cách giải quyết xung đột.




