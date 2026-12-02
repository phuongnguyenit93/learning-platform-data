# Bổ sung TTL và tác vụ dọn dữ liệu bằng cơ chế ứng dụng hoặc kho lưu trữ

Một chatbot có thể lưu hàng nghìn cuộc hội thoại trong **ChatMemoryRepository**. Nếu dữ liệu cứ tăng mà không có chính sách hết hạn, ứng dụng có thể phải trả chi phí lưu trữ, sao lưu và xử lý dữ liệu lớn hơn dự kiến. Quan trọng hơn, những thông điệp vốn chỉ cần phục vụ ngữ cảnh ngắn hạn có thể tiếp tục tồn tại quá thời gian cần thiết. **TTL (Time To Live)** và **tác vụ dọn dữ liệu** giúp giới hạn vòng đời lưu trữ, nhưng phải được thiết kế để không xóa nhầm cuộc hội thoại còn hoạt động, không trộn quyền giữa người dùng và không vô tình ghi lại dữ liệu vừa xóa.

Bài thuộc chương **Tùy biến bộ nhớ** của module **SPRING_AI_MEMORY_ADVISORS**. Module hướng dẫn quản lý ngữ cảnh hội thoại bằng **ChatMemory**, **ChatMemoryRepository** và các **Advisor** gắn với **ChatClient**; thực hành giới hạn cửa sổ, kết hợp bộ nhớ ngữ nghĩa với **Vector Store**, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán. Riêng ở đây, chúng ta bổ sung TTL theo hai hướng: **cơ chế ứng dụng có metadata thời hạn và lịch chạy dọn dẹp**, hoặc **tính năng TTL do kho dữ liệu hỗ trợ**, rồi kết hợp chúng khi cần chính sách xóa toàn bộ dữ liệu.

> **Nguyên tắc:** `MessageWindowChatMemory.maxMessages(...)` không phải TTL. Việc số message trong prompt bị giới hạn **không chứng minh** mọi dữ liệu đã hết hạn trong repository, index, log, backup hay Vector Store đều đã được xóa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **TTL**, **message window**, **retention**, **token limit** và **xóa dữ liệu theo yêu cầu**.
2. Chọn giữa **TTL cố định**, **TTL trượt theo hoạt động** và **TTL cho từng message**.
3. Giải thích vì sao API `ChatMemoryRepository` không tự cung cấp một tham số TTL chung cho mọi backend.
4. Thiết kế **conversation registry** có `expires_at`, `last_activity_at` và trạng thái xóa, đồng thời liên kết nó với quyền user/tenant.
5. Viết tác vụ dọn dẹp dùng Spring `@Scheduled` và `ChatMemoryRepository.deleteByConversationId(...)`.
6. Dùng TTL gốc của backend như Redis/MongoDB/Cassandra khi phiên bản Spring AI và kho dữ liệu thực tế hỗ trợ.
7. Xử lý các tình huống **nhiều instance**, **retry**, **xóa một phần**, **request đang chạy** và **dữ liệu tái xuất hiện sau khi xóa**.
8. Kiểm thử TTL bằng `Clock` có thể điều khiển thay vì phụ thuộc `Thread.sleep`.
9. Thiết lập chính sách quyền riêng tư, giám sát, cảnh báo và xóa dữ liệu lan truyền sang các kho khác.

Kiến thức cần có: Java, Spring Boot, ChatClient, ChatMemory, một repository RAM/JDBC/NoSQL và căn bản về SQL hoặc Redis.

## 2. TTL khác message window và retention như thế nào?

| Khái niệm | Cơ chế | Ví dụ | Không bảo đảm điều gì? |
|---|---|---|---|
| **Message window** | Giữ số message gần nhất khi xây/duy trì lịch sử | `maxMessages(12)` | Không tự xóa mọi bản sao lịch sử lâu dài |
| **TTL** | Đặt thời hạn tồn tại cho bản ghi/key hoặc conversation | Hết hạn sau 30 ngày không hoạt động | Không tự dọn mọi hệ thống liên quan |
| **Retention policy** | Quy định thời gian lưu phù hợp mục đích và quyền xóa | Giữ 30 ngày, có ngoại lệ được phê duyệt | Không tự triển khai xóa nếu thiếu kỹ thuật |
| **Prompt token budget** | Giới hạn token đưa vào ChatModel | Cắt prompt khi vượt ngưỡng | Không thay đổi vòng đời dữ liệu trong DB |
| **Xóa theo yêu cầu** | Người có quyền chủ động yêu cầu hủy dữ liệu | DELETE conversation | Không tự xóa backup, log hoặc Vector Store |
| **Khóa quyền khi hết hạn** | Ngăn truy xuất hoặc ghi sau thời điểm hiệu lực | `expires_at <= now` → từ chối | Không chắc bản ghi vật lý đã bị dọn ngay |

Giả sử một cuộc hội thoại có `maxMessages=12` nhưng retention 30 ngày. Sau nhiều lượt, ChatMemory chỉ cung cấp một cửa sổ message gần nhất; tuy nhiên **backend, bản sao lưu hoặc sự kiện audit riêng** vẫn có thể chứa dữ liệu cũ. Ngược lại, khi toàn bộ conversation hết hạn, ta phải **từ chối truy cập ngay theo chính sách**, kể cả tác vụ dọn dữ liệu vật lý chưa đến lượt thực thi.

### 2.1. Hai đồng hồ cần theo dõi

Trong thiết kế phổ biến có hai mốc:

- `last_activity_at`: lần hoạt động nào được hệ thống công nhận là làm mới cuộc hội thoại.
- `expires_at`: thời điểm từ đó cuộc hội thoại **không còn được phép sử dụng**.

Đồng hồ hệ thống phải dùng nguồn thời gian nhất quán, lưu theo UTC (`Instant`/`TIMESTAMPTZ`). Không tính TTL chỉ bằng thời gian tại trình duyệt vì đồng hồ client không đáng tin và có thể khác múi giờ.

## 3. Chọn TTL cố định hay TTL trượt

### 3.1. TTL cố định từ lúc tạo

Một cuộc hội thoại tạo lúc `2026-11-01T00:00:00Z`, TTL 30 ngày, sẽ hết hạn lúc `2026-12-01T00:00:00Z`, bất kể số lượt chat trong khoảng đó.

~~~text
created_at ------- 30 ngày ------- expires_at
    |       |     |                   |
   Tạo    Chat  Chat                 Hết hạn
~~~

**Ưu điểm:** có giới hạn tồn tại tối đa dễ hiểu và dễ thực thi. **Nhược điểm:** người dùng đang hoạt động có thể bị ngắt ngay khi đến hạn, nên UX cần cảnh báo hoặc cơ chế tạo conversation mới.

### 3.2. TTL trượt theo hoạt động

Với **idle TTL 30 ngày**, mỗi hoạt động hợp lệ có thể dời `expires_at` sang thời điểm hoạt động cộng 30 ngày.

~~~text
01/11: Tạo           → expires_at = 01/12
20/11: Gửi tin hợp lệ → expires_at = 20/12
15/12: Gửi tin hợp lệ → expires_at = 14/01
~~~

**Ưu điểm:** cuộc hội thoại đang được sử dụng không dễ bị xóa. **Nhược điểm:** nếu người dùng liên tục hoạt động, dữ liệu có thể được giữ lâu hơn dự tính. Khi cần giới hạn retention cứng, kết hợp:

~~~text
expires_at = min(
    last_activity_at + idle_ttl,
    created_at + max_lifetime
)
~~~

Ví dụ idle TTL 30 ngày và tuổi tối đa 180 ngày giúp cuộc hội thoại được gia hạn theo hoạt động nhưng không vượt quá giới hạn tổng.

### 3.3. TTL từng message

Một số backend đặt TTL cho **mỗi entry/message**. Nếu U1/A1 được ghi trước U2/A2 vài ngày, message cũ có thể hết hạn trước message mới. Điều này khác với xóa **nguyên một conversation** theo `expires_at` trong registry.

**Không giả định** TTL của Redis/Cassandra/Mongo tự đồng bộ với chính sách conversation-level. Nếu thông điệp được lưu thành nhiều key/row, việc hết hạn có thể xảy ra không đồng thời; lịch sử còn một phần.

### 3.4. Bảng lựa chọn

| Nhu cầu | Chính sách nên cân nhắc |
|---|---|
| Phiên hỗ trợ ngắn, chỉ có giá trị trong ngày | TTL cố định ngắn theo phiên |
| Trợ lý học tập người dùng quay lại thường xuyên | Idle TTL trượt + max lifetime |
| Hệ thống bắt buộc giới hạn tuổi dữ liệu | TTL cố định hoặc hard deadline |
| Cache message không yêu cầu history đầy đủ | Native per-key/per-message TTL |
| Có yêu cầu xóa toàn bộ một conversation | Registry + cleanup theo conversation ID |
| Có transcript/audit bắt buộc lưu theo quy định | Retention riêng, phân vùng dữ liệu và quyền phù hợp |

Không đặt TTL từ một con số chung cho mọi dữ liệu. **Lịch sử chat, tài liệu RAG, fact được phê duyệt, tool logs và backup** có thể có thời hạn khác nhau và cần chính sách rõ ràng.

## 4. Hai hướng thực thi TTL

~~~mermaid
flowchart TB
    A["Chính sách lưu trữ"] --> B{"Cơ chế nào chịu trách nhiệm?"}
    B --> C["Ứng dụng quản lý expires_at"]
    B --> D["Kho dữ liệu hỗ trợ TTL native"]
    C --> E["Registry quyền + trạng thái"]
    E --> F["Scheduled reaper / background worker"]
    F --> G["ChatMemoryRepository.deleteByConversationId"]
    D --> H["Redis EXPIRE / Mongo TTL index / Cassandra TTL"]
    G --> I["Đối soát dữ liệu còn lại"]
    H --> I
~~~

| Hướng | Lợi thế | Điểm cần cảnh giác |
|---|---|---|
| **Ứng dụng kiểm soát TTL** | Chính sách cố định/trượt; xóa nguyên conversation; đồng bộ với owner/tenant và kho khác | Cần registry, scheduler, retry, monitoring và xử lý race |
| **TTL native của kho dữ liệu** | Tự động hết hạn key/document/row, ít lệnh xóa thủ công | Ngữ nghĩa theo entry, backend/version; không tự xử lý quyền và các kho khác |
| **Kết hợp cả hai** | Backend dọn dữ liệu thô; ứng dụng áp dụng policy và xóa xuyên kho | Phải tránh xung đột đồng hồ, TTL khác nhau và trạng thái “registry còn nhưng message đã mất” |

Trong Spring AI, các repository có tính năng khác nhau. **`ChatMemoryRepository` không có một phương thức `setTimeToLive(...)` dùng chung cho mọi implementation**. TTL của Redis, Mongo hoặc Cassandra phải xem tài liệu và cấu hình **riêng theo phiên bản**; với JDBC thường dùng job/chính sách ở tầng ứng dụng hoặc database.

## 5. API bộ nhớ cần sử dụng

Các thao tác thường gặp của ChatMemory/ChatMemoryRepository:

~~~java
// API ChatMemory cũ, minh họa:
chatMemory.get(conversationId);
chatMemory.add(conversationId, messages);
chatMemory.clear(conversationId);

// API ChatMemoryRepository, minh họa:
repository.findConversationIds();
repository.findByConversationId(conversationId);
repository.saveAll(conversationId, messages);
repository.deleteByConversationId(conversationId);
~~~

**`deleteByConversationId`** là điểm quan trọng để dọn **message được repository đó quản lý**. Nó **không** xóa danh mục conversation do ứng dụng tạo, media, tài liệu trong VectorStore, audit log hoặc những bản sao ngoài repository.

Đối với tác vụ dọn có chính sách, **không dùng `findConversationIds()` làm nguồn duy nhất để tìm conversation đã hết hạn**: API này chỉ trả ID, không có owner/tenant hay hạn sử dụng phổ quát, và một số backend giới hạn số ID được trả về. Ứng dụng nên duy trì **conversation registry** riêng có `expires_at` để ra quyết định dọn.

### 5.1. Lưu ý phiên bản Spring AI

Theo tài liệu Spring AI, từ **2.1.0** API `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` đã **deprecated** để chuyển sang **Session Memory**, dự kiến loại bỏ API cũ ở 3.0.0. Với dự án mới dùng 2.1+, hãy đánh giá Session Memory (`SessionService`/`SessionRepository`) và phương thức xóa session tương ứng, thay vì thiết kế lâu dài trên API cũ.

Các ví dụ `ChatMemoryRepository.deleteByConversationId(...)` trong bài áp dụng cho **ứng dụng đang dùng ChatMemory legacy ở phiên bản còn hỗ trợ**. **Chính sách expires_at, chống race và dọn nhiều kho không phụ thuộc framework** nên vẫn hữu ích khi di chuyển sang Session Memory.

## 6. Thiết kế conversation registry có expires_at

Để không phụ thuộc vào cách từng ChatMemoryRepository lưu bản ghi, ứng dụng quản lý metadata riêng. Ví dụ PostgreSQL:

~~~sql
CREATE TABLE app_conversation (
    conversation_id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL,
    last_activity_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    deletion_started_at TIMESTAMPTZ,
    deletion_lease_until TIMESTAMPTZ,
    deletion_token VARCHAR(36),
    deletion_attempts INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT ck_conversation_state
        CHECK (state IN ('ACTIVE', 'DELETING', 'DELETED'))
);

CREATE INDEX idx_conversation_due
    ON app_conversation (expires_at, conversation_id)
    WHERE state = 'ACTIVE';

CREATE INDEX idx_conversation_retry
    ON app_conversation (deletion_lease_until, conversation_id)
    WHERE state = 'DELETING';

CREATE INDEX idx_conversation_owner
    ON app_conversation
        (tenant_id, owner_user_id, last_activity_at DESC);
~~~

Bảng **app_conversation** là metadata **do ứng dụng tự tạo**, không phải schema JDBC ChatMemoryRepository mặc định. Nếu ứng dụng sử dụng Redis, registry này vẫn có thể nằm trong một database riêng; đó là thiết kế lai **repository message + registry vòng đời**.

| Trường | Ý nghĩa |
|---|---|
| `conversation_id` | ID do server sinh, liên kết với khóa ChatMemory |
| `tenant_id`, `owner_user_id` | Kiểm tra quyền trước đọc/ghi và xóa |
| `state` | ACTIVE được phép hoạt động; DELETING chặn hoạt động; DELETED là tombstone |
| `created_at` | Mốc tính maximum lifetime |
| `last_activity_at` | Mốc hoạt động được chính sách công nhận |
| `expires_at` | Thời điểm từ chối mọi thao tác thông thường |
| `deletion_started_at` | Thời điểm bắt đầu dọn |
| `deletion_lease_until`, `deletion_token` | Phối hợp retry và nhiều worker |
| `deletion_attempts` | Theo dõi số lần dọn thất bại |
| `deleted_at` | Thời điểm hoàn tất cleanup theo phạm vi đã định |

**Tombstone** giúp ngăn việc ID đã xóa bị tái sử dụng hoặc “tự sống lại”. Bản ghi tombstone cũng cần retention riêng; nếu xóa hoàn toàn metadata, cần một chính sách bảo đảm ID cũ không thể được sử dụng làm conversation hợp lệ.

### 6.1. Những bất biến quan trọng

1. `state != ACTIVE` → API thường không được đọc hoặc ghi vào memory cho ID đó.
2. `expires_at <= now` → không cho gia hạn lại một cuộc hội thoại đã hết hạn.
3. Chỉ hoạt động **đã được xác thực và cấp quyền** mới được gia hạn TTL.
4. Không gia hạn cuộc hội thoại của user B bằng request của user A dù biết conversation ID.
5. Cleanup cần có retry an toàn và tránh hai worker xử lý trùng một bản ghi trong cùng thời điểm.
6. Bất cứ side effect nào của một lượt AI đang chạy cũng phải được xét khi conversation chuyển sang DELETING.

## 7. Tạo và gia hạn TTL theo hoạt động

Chúng ta dùng **`Clock`** để có thể kiểm thử thời gian. Cấu hình:

~~~java
import java.time.Clock;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetentionPolicyConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    Duration conversationIdleTtl() {
        return Duration.ofDays(30);
    }
}
~~~

Ở hệ thống thật, TTL thường đến từ **application configuration** được validate và có quy trình thay đổi chính sách. Ví dụ Bean Duration giúp bài dễ đọc, không phải cách bắt buộc cho mọi dự án.

### 7.1. Tạo mới conversation

~~~java
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ConversationLifetimeService {

    private final JdbcTemplate jdbc;
    private final Clock clock;
    private final Duration idleTtl;

    public ConversationLifetimeService(
            JdbcTemplate jdbc, Clock clock,
            Duration conversationIdleTtl) {
        this.jdbc = jdbc;
        this.clock = clock;
        this.idleTtl = conversationIdleTtl;
    }

    public String create(String tenantId, String ownerUserId) {
        Instant now = clock.instant();
        Instant expiry = now.plus(idleTtl);
        String id = UUID.randomUUID().toString();

        jdbc.update("""
                INSERT INTO app_conversation (
                    conversation_id, tenant_id, owner_user_id,
                    state, created_at, last_activity_at, expires_at
                ) VALUES (?, ?, ?, 'ACTIVE', ?, ?, ?)
                """,
                id, tenantId, ownerUserId,
                Timestamp.from(now), Timestamp.from(now),
                Timestamp.from(expiry));

        return id;
    }

    public void authorizeAndTouch(
            String tenantId, String ownerUserId,
            String conversationId) {

        Instant now = clock.instant();
        Instant newExpiry = now.plus(idleTtl);

        int updated = jdbc.update("""
                UPDATE app_conversation
                   SET last_activity_at = ?,
                       expires_at = ?
                 WHERE conversation_id = ?
                   AND tenant_id = ?
                   AND owner_user_id = ?
                   AND state = 'ACTIVE'
                   AND expires_at > ?
                """,
                Timestamp.from(now), Timestamp.from(newExpiry),
                conversationId, tenantId, ownerUserId,
                Timestamp.from(now));

        if (updated != 1) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Conversation not available");
        }
    }
}
~~~

**Điểm có chủ đích:** câu `UPDATE ... WHERE state='ACTIVE' AND expires_at > now` kết hợp **xác thực owner/tenant + kiểm tra còn hạn + gia hạn TTL** thành một thao tác SQL, tránh tình huống service đọc bản ghi rồi ghi gia hạn cho một conversation đã hết hạn hoặc bị xóa giữa hai lệnh.

**Nguồn danh tính:** `tenantId` và `ownerUserId` phải lấy từ actor đã xác thực trên server. Controller không được tin các trường này từ HTTP body. Ví dụ không triển khai đầy đủ validate, multi-tenant membership hoặc max lifetime; khi production cần bổ sung chúng.

### 7.2. Thời điểm gia hạn

Ví dụ gia hạn **khi server chấp nhận request hợp lệ**, không phải sau khi ChatModel trả lời. Điều đó có nghĩa một lời gọi AI thất bại vẫn có thể dời hạn nếu nó đã được chấp nhận là hoạt động.

Một chính sách khác chỉ gia hạn khi **lượt hoàn tất**. Khi đó cần tính đến stream bị hủy, retry và request kéo dài; không đơn giản đưa `touch` vào `doOnComplete` mà bỏ qua quyền đã thay đổi. Hãy chọn một định nghĩa hoạt động rõ ràng và kiểm thử nhất quán.

### 7.3. Không để request đồng thời rút ngắn hạn

Ví dụ `authorizeAndTouch` thích hợp cho diễn giải cơ chế, nhưng nếu hai request xử lý đồng thời với đồng hồ khác nhau hoặc TTL khác nhau, bản cập nhật đến muộn có thể **làm hạn ngắn lại**. Với cơ chế sliding TTL yêu cầu monotonic, cân nhắc SQL:

~~~sql
UPDATE app_conversation
   SET last_activity_at = GREATEST(last_activity_at, :now),
       expires_at = GREATEST(expires_at, :new_expiry)
 WHERE conversation_id = :id
   AND tenant_id = :tenant_id
   AND owner_user_id = :owner_id
   AND state = 'ACTIVE'
   AND expires_at > :now;
~~~

Khi có giới hạn tuổi tối đa, dùng `LEAST(..., created_at + max_lifetime)` hoặc giá trị deadline đã tính. Tùy nhu cầu, sử dụng thời gian **của database** thay vì thời gian từng instance để tránh clock skew; đảm bảo cấu hình/test biết rõ nguồn đồng hồ.

## 8. Tác vụ dọn dẹp dùng Spring @Scheduled

Cách đơn giản là cứ mỗi khoảng thời gian, ứng dụng tìm những conversation hết hạn, chuyển chúng sang trạng thái không còn được dùng và gọi `repository.deleteByConversationId(id)`. Tuy nhiên, nếu có **nhiều instance**, việc chỉ chạy:

~~~java
// KHÔNG NÊN dùng nguyên mẫu này cho nhiều instance:
for (String id : findExpiredConversationIds()) {
    repository.deleteByConversationId(id);
}
~~~

sẽ có nguy cơ hai instance xóa cùng ID, đồng thời user request có thể ghi thêm message vào ID đã được chọn để xóa. Một mô hình an toàn hơn gồm **claim batch**, **lease có thời hạn**, **trạng thái DELETING** và **retry idempotent**.

### 8.1. Tại sao cần claim trước khi xóa?

~~~mermaid
sequenceDiagram
    participant A as Cleanup worker A
    participant B as Cleanup worker B
    participant D as Conversation Registry
    participant M as ChatMemoryRepository
    A->>D: Claim batch đã hết hạn bằng SKIP LOCKED
    D-->>A: conversation-1, token-A
    B->>D: Claim batch khác bằng SKIP LOCKED
    D-->>B: conversation-2, token-B
    A->>M: deleteByConversationId(conversation-1)
    M-->>A: Xong
    A->>D: Mark DELETED nếu token-A còn hiệu lực
~~~

**Quy trình logic:**

1. Chỉ chọn bản ghi **ACTIVE và đã hết hạn**, hoặc bản ghi **DELETING nhưng lease cũ đã hết** để retry.
2. Trong một thao tác database, claim một batch nhỏ bằng **`FOR UPDATE SKIP LOCKED`** và đặt **state=DELETING**, lease/token mới.
3. Ngay khi state không còn ACTIVE, request mới phải bị chặn trước khi ChatMemory được gọi.
4. Worker gọi `ChatMemoryRepository.deleteByConversationId(...)`.
5. Nếu thành công, cập nhật thành **DELETED** với điều kiện token vẫn thuộc worker này.
6. Nếu worker bị crash hoặc backend không sẵn sàng, bản ghi giữ DELETING; sau khi lease hết hạn, worker khác có thể nhận lại.

**Quan trọng:** ví dụ bên dưới dùng SQL dành cho **PostgreSQL**. Với MySQL, SQL Server hoặc database khác, cú pháp row locking/claim cần được thay cho phù hợp. Không dùng `SKIP LOCKED` như một SQL di động áp dụng ở mọi JDBC dialect.

### 8.2. Tạo DAO claim batch

~~~java
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class ConversationCleanupDao {

    private final JdbcTemplate jdbc;

    public ConversationCleanupDao(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<String> claimDue(
            Instant now, String token,
            Duration leaseDuration, int batchSize) {

        Instant leaseUntil = now.plus(leaseDuration);

        return jdbc.query("""
                UPDATE app_conversation AS c
                   SET state = 'DELETING',
                       deletion_started_at =
                           COALESCE(c.deletion_started_at, ?),
                       deletion_lease_until = ?,
                       deletion_token = ?,
                       deletion_attempts = c.deletion_attempts + 1
                  FROM (
                      SELECT conversation_id
                        FROM app_conversation
                       WHERE (state = 'ACTIVE' AND expires_at <= ?)
                          OR (state = 'DELETING'
                              AND deletion_lease_until <= ?)
                       ORDER BY expires_at, conversation_id
                       LIMIT ?
                       FOR UPDATE SKIP LOCKED
                  ) AS due
                 WHERE c.conversation_id = due.conversation_id
                RETURNING c.conversation_id
                """,
                (rs, rowNum) -> rs.getString("conversation_id"),
                Timestamp.from(now),
                Timestamp.from(leaseUntil),
                token,
                Timestamp.from(now),
                Timestamp.from(now),
                batchSize);
    }

    public int markDeleted(
            String conversationId, String token,
            Instant completedAt) {

        return jdbc.update("""
                UPDATE app_conversation
                   SET state = 'DELETED',
                       deleted_at = ?,
                       deletion_lease_until = NULL
                 WHERE conversation_id = ?
                   AND deletion_token = ?
                   AND state = 'DELETING'
                """,
                Timestamp.from(completedAt),
                conversationId, token);
    }
}
~~~

**Giải thích:**

- `claimDue` dùng một truy vấn **UPDATE ... RETURNING** để vừa claim vừa lấy ID. Mỗi batch nhận cùng token, đủ cho việc bảo vệ thao tác đánh dấu hoàn tất.
- `FOR UPDATE SKIP LOCKED` giúp nhiều worker giảm khả năng claim cùng một bản ghi trong cùng thời điểm.
- `deletion_lease_until` cho phép nhận lại bản ghi DELETING bị bỏ dở.
- `markDeleted` có điều kiện **deletion_token** để worker đã mất lease không đánh dấu hoàn tất thay cho worker mới.
- Câu truy vấn không bao gồm **DELETED**, nên job không tự lặp lại các bản ghi đã hoàn tất.

**Giới hạn:** lease thời gian ngắn hơn thời gian thực thi có thể khiến hai worker cùng gọi xóa cho một ID. Trong triển khai thật, phải đặt timeout cho I/O, gia hạn lease khi cần, giới hạn batch và kiểm thử đặc tính **idempotent** của thao tác xóa trong backend đã chọn. Query này giải quyết phân phối công việc dọn dẹp, **không giải quyết toàn bộ vấn đề request AI còn đang chạy**.

### 8.3. Scheduler xóa thông điệp và cập nhật registry

~~~java
import java.time.Clock;
import java.time.Duration;
import java.util.List;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ExpiredConversationCleanupJob {

    private static final Logger log =
            LoggerFactory.getLogger(
                    ExpiredConversationCleanupJob.class);

    private final ConversationCleanupDao dao;
    private final ChatMemoryRepository repository;
    private final Clock clock;

    public ExpiredConversationCleanupJob(
            ConversationCleanupDao dao,
            ChatMemoryRepository repository,
            Clock clock) {
        this.dao = dao;
        this.repository = repository;
        this.clock = clock;
    }

    @Scheduled(
            fixedDelayString =
                    "${app.memory.cleanup.fixed-delay-ms:60000}")
    public void cleanup() {
        String token = UUID.randomUUID().toString();
        List<String> ids = dao.claimDue(
                clock.instant(), token,
                Duration.ofMinutes(3), 50);

        for (String id : ids) {
            try {
                repository.deleteByConversationId(id);

                int changed = dao.markDeleted(
                        id, token, clock.instant());

                if (changed != 1) {
                    log.warn("Cleanup claim changed before completion");
                }
            }
            catch (RuntimeException ex) {
                // Giữ state=DELETING để retry khi lease hết hạn.
                log.warn("Conversation cleanup failed: type={}",
                        ex.getClass().getSimpleName());
            }
        }
    }
}
~~~

Kích hoạt scheduling:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
public class MemorySchedulingConfiguration {
}
~~~

Ví dụ thuộc nhóm **minh họa triển khai**, không phải một subsystem xóa dữ liệu đã đáp ứng mọi yêu cầu production. Trong ứng dụng lớn, nên có worker/job orchestration với metrics, retry budget, dead-letter/quarantine, lease renewal và quy trình khôi phục.

### 8.4. Vì sao không giữ một transaction xuyên suốt cleanup?

Một lời gọi xóa vào Redis/JDBC khác database, VectorStore hoặc object storage có thể mất nhiều thời gian. Giữ transaction của registry trong suốt chuỗi I/O gây khóa lâu và **không làm các kho khác cùng tham gia một giao dịch nguyên tử**.

Do đó:

1. **Claim** trong một transaction ngắn, commit để thấy state=DELETING.
2. **Dọn từng kho** ngoài transaction registry.
3. **Đánh dấu hoàn tất** bằng transaction ngắn khác, với token/version phù hợp.
4. Nếu lỗi ở giữa, retry các thao tác có tính idempotent.

Đối với dữ liệu cần khẳng định đã xóa ở nhiều kho, chỉ đánh dấu **DELETED** sau khi đã hoàn tất đủ các bước thuộc chính sách. Trong ví dụ Java, trạng thái DELETED chỉ minh họa rằng **ChatMemoryRepository đã được xử lý**, chưa nói gì về kho VectorStore hoặc backup.

## 9. Chống dữ liệu tái xuất hiện sau cleanup

Đây là lỗi dễ bỏ sót hơn cả việc job chạy trùng.

~~~mermaid
sequenceDiagram
    participant U as User request
    participant S as Chat service
    participant C as Cleanup
    participant M as ChatMemoryRepository
    U->>S: Bắt đầu lượt khi conversation còn ACTIVE
    S->>M: Đọc lịch sử
    C->>C: Chuyển state=DELETING
    C->>M: deleteByConversationId(id)
    M-->>C: Đã xóa
    S->>M: Lưu phản hồi AI đến muộn
    Note over M: Message có thể xuất hiện lại!
~~~

**Kiểm tra quyền một lần trước khi gọi mô hình không đủ** để ngăn một response stream kéo dài ghi message sau khi cleanup đã xóa. Đây là **time-of-check/time-of-use (TOCTOU)**. Thậm chí trong một ứng dụng có một instance, job định kỳ và request streaming có thể chạy đồng thời.

### 9.1. Phương án khóa lượt và đợi lượt kết thúc

Một thiết kế có thể thực thi:

1. Khi request được chấp nhận, đánh dấu **in-flight turn** vào bảng nghiệp vụ và tăng bộ đếm hoặc tạo row `turn` đang hoạt động.
2. Khi chuẩn bị xóa, chuyển conversation từ ACTIVE sang **CLOSING/DELETING** để **không nhận lượt mới**.
3. Đợi các turn đã bắt đầu kết thúc, bị hủy có xác nhận, hoặc hết deadline theo chính sách.
4. Bảo đảm không còn đường ghi message từ các turn đó.
5. Xóa repository, VectorStore và dữ liệu liên quan.
6. Đánh dấu hoàn tất.

**Quan trọng:** bảng schema ở mục 6 chỉ định nghĩa ACTIVE/DELETING/DELETED. Nếu cần trạng thái **CLOSING** và bảng in-flight turns, phải **mở rộng schema và protocol tương ứng**; không coi ví dụ scheduler ở mục 8 là đã thực thi sẵn bước đợi này.

### 9.2. Phương án bảo vệ ngay tại tầng ghi

Với kiến trúc cần chống resurrection mạnh, có thể đặt một lớp **ChatMemory decorator** hoặc tầng repository tùy biến để kiểm tra state/version **trước mọi thao tác ghi**, kèm cơ chế đồng bộ với cleanup. Chỉ kiểm tra rồi ghi rời rạc cũng vẫn có race; cần transaction chung nơi có thể hoặc lock/fencing theo conversation.

Nếu dùng **MessageChatMemoryAdvisor** có sẵn, phải kiểm chứng đường ghi của Advisor, đặc biệt với **streaming, tool calling, retry**. Khi không thể bảo đảm đóng băng writer, nên dừng tiếp nhận yêu cầu, hủy/đợi các lượt đang chạy, rồi mới bắt đầu physical deletion.

### 9.3. Tác vụ xóa được yêu cầu thủ công

DELETE do người dùng hoặc quản trị viên được cấp quyền không nên đợi đến kỳ chạy TTL mới chặn truy cập:

~~~text
DELETE /api/conversations/{id}
    |
    +-- xác thực và kiểm tra owner/DELETE permission
    +-- chuyển ngay conversation sang DELETING/CLOSING
    +-- ngăn read/write mới
    +-- enqueue cleanup idempotent
    +-- trả trạng thái theo hợp đồng API
~~~

TTL dọn dữ liệu hết hạn và lệnh xóa chủ động có thể dùng **cùng một engine cleanup**, nhưng **điều kiện kích hoạt và SLA** khác nhau.

## 10. TTL do kho lưu trữ cung cấp

Các backend Spring AI hỗ trợ các cơ chế TTL khác nhau. Khi chọn native TTL, phải đối chiếu đúng **artifact, version và khả năng của server**. Không suy từ một tên database rằng repository cụ thể tự cài đặt tính năng đó.

### 10.1. RedisChatMemoryRepository

Tài liệu Spring AI mô tả `RedisChatMemoryRepository` dùng **Redis Stack 7.0+**, RedisJSON và Redis Query Engine. Khi dependency/starter và phiên bản tương thích, có property:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            host: ${CHAT_REDIS_HOST:localhost}
            port: ${CHAT_REDIS_PORT:6379}
            key-prefix: ai-chat:
            index-name: ai-chat-index
            time-to-live: 30d
            initialize-schema: true
~~~

Đây là **prefix theo dòng 2.0.1+**. Spring AI 2.0.0 dùng prefix cũ `spring.ai.chat.memory.redis.*`; phải tra upgrade notes để tránh cấu hình bị bỏ qua. Ví dụ cũng chưa thiết lập Redis ACL/TLS/secret nên chỉ mô tả phần memory TTL, không phải cấu hình production hoàn chỉnh.

`time-to-live: 30d` đặt TTL cho **các entry chat memory** theo cơ chế Redis repository. Đây không nhất thiết là một deadline nguyên tử cho toàn bộ conversation. Các câu cần xác minh bằng integration test:

- TTL được đặt cho **key nào**: message entry, conversation entry hay nhóm key khác?
- Khi ghi lại một message, TTL **được làm mới theo chính sách nào**?
- Redis index và các metadata được dọn sau khi key hết hạn như thế nào?
- Khi nhiều request đồng thời, có message còn hạn và message đã hết hạn không?
- Việc dùng Redis persistence, replication và eviction ảnh hưởng kết quả ra sao?

**Không dùng native TTL làm bằng chứng chính sách xóa toàn diện** khi ứng dụng còn transcript, fact vector, file hoặc bản sao lưu khác.

### 10.2. MongoChatMemoryRepository

**Cẩn trọng với phiên bản:** tài liệu Spring AI **2.0** mô tả `spring.ai.chat.memory.repository.mongo.ttl` là **số giây**, còn tài liệu **2.1** mô tả property này là kiểu **Duration**, ví dụ `30d`. Ở 2.1, TTL có hiệu lực qua **TTL index** và cần bật `create-indices=true`. Ví dụ cho **Spring AI 2.1**:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          mongo:
            create-indices: true
            ttl: 30d
~~~

Với **2.0**, cấu hình tương đương có thể dùng `ttl: 2592000` (30 × 24 × 60 × 60 giây), nhưng **không sao chép con số đó sang 2.1 khi property được bind thành Duration**. Nếu property không đặt hoặc dùng giá trị mặc định **0** như tài liệu mô tả, các message thường không tự hết hạn. MongoDB có cơ chế **TTL index**, việc xóa được thực hiện bất đồng bộ theo lịch của server. Do đó một document quá hạn **không nhất thiết biến mất đúng từng mili-giây**. Tài liệu cũng cảnh báo việc đổi TTL có thể liên quan đến **tạo lại TTL index** theo cấu hình; cần đánh giá tác động với tập dữ liệu lớn.

Không coi TTL index của collection Mongo chat memory là cơ chế đồng bộ tự động với bảng registry ở PostgreSQL. Registry vẫn phải áp dụng deadline của chính nó, và các hệ thống có thể tạm thời lệch nhau.

### 10.3. CassandraChatMemoryRepository

Cassandra có TTL ở mức dữ liệu được ghi và có khả năng phù hợp với kho message dạng time-series. Spring AI mô tả CassandraChatMemoryRepository như một backend có thể tận dụng TTL và thường khuyến nghị retention hữu hạn tùy mục đích.

Trong tài liệu **Spring AI 2.1**, có property `spring.ai.chat.memory.repository.cassandra.time-to-live` dạng **Duration**, chẳng hạn `1095d`. Khi triển khai, kiểm tra **cách repository truyền TTL qua schema/write options trong version đang dùng**, quy tắc timestamp và đặc tính **tombstone/compaction** của Cassandra. Đừng sao chép property từ Redis hoặc Mongo sang Cassandra mà mặc định có cùng ý nghĩa.

### 10.4. JdbcChatMemoryRepository

Không có một property TTL phổ quát tương đương Redis mà `JdbcChatMemoryRepository` mặc nhiên phải hỗ trợ. Nếu chính sách là **hết hạn toàn cuộc hội thoại**, dùng registry `expires_at` + job dọn qua `deleteByConversationId` là một lựa chọn minh bạch.

Nếu muốn tối ưu xóa số lượng lớn bằng SQL hoặc partition, phải dựa vào **schema/dialect được hỗ trợ và migration được kiểm soát**. Tránh xóa trực tiếp một phần bảng message của Spring AI bằng SQL tự viết rồi khiến thứ tự message hoặc metadata còn lại không nhất quán.

### 10.5. Bảng so sánh backend

| Backend | Hình thức TTL đáng quan tâm | Điểm cần kiểm tra |
|---|---|---|
| **InMemoryChatMemoryRepository** | Chính sách TTL do ứng dụng tự thêm | Restart mất RAM; dễ quên cleanup |
| **JdbcChatMemoryRepository** | App registry + scheduler / database retention | Schema và transaction, batch xóa |
| **RedisChatMemoryRepository** | Property `time-to-live` khi được hỗ trợ | Redis Stack, TTL của key, index, eviction |
| **MongoChatMemoryRepository** | `ttl` và TTL index | 2.0: giây; 2.1: Duration + create-indices; độ trễ expiration |
| **CassandraChatMemoryRepository** | TTL của dữ liệu được ghi | Tombstones/compaction và cách repo áp dụng TTL |
| **Session Memory mới** | Cơ chế riêng theo SessionService/SessionRepository và backend | API xóa session, event retention, tránh xóa nhầm view |

**Một TTL 30 ngày không có nghĩa các kho đều hết hạn theo cùng một mốc hoặc cùng một cách**. Quyết định bảo mật cần dựa trên **deadline ở tầng ứng dụng**, còn physical deletion có thể diễn ra theo những cơ chế khác nhau.

## 11. Tích hợp với ChatClient và Memory Advisor

TTL chỉ có ý nghĩa nếu những lần gọi ChatClient **tôn trọng trạng thái conversation trước khi đọc/ghi bộ nhớ**. Ví dụ dưới đây minh họa nguyên tắc sử dụng một Memory Advisor mặc định:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetainedChatClientConfiguration {

    @Bean
    ChatClient retainedChatClient(
            ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

Ví dụ service dùng `ConversationLifetimeService` ở mục 7:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class RetainedConversationService {

    private final ConversationLifetimeService lifetime;
    private final ChatClient client;

    public RetainedConversationService(
            ConversationLifetimeService lifetime, ChatClient client) {
        this.lifetime = lifetime;
        this.client = client;
    }

    public String ask(
            String authorizedTenantId,
            String authorizedUserId,
            String conversationId,
            String text) {

        lifetime.authorizeAndTouch(
                authorizedTenantId, authorizedUserId,
                conversationId);

        return client.prompt()
                .user(text)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
~~~

**Điểm cần nhớ:** `authorizedTenantId` và `authorizedUserId` không phải input đáng tin trực tiếp từ HTTP request. Chúng phải đến từ principal được Spring Security hoặc cơ chế danh tính của ứng dụng xác thực.

Service này **phù hợp để minh họa kiểm tra + gia hạn trước model call**. Nhưng chưa giải quyết hoàn toàn tác vụ cleanup **trong lúc model đang thực thi**: muốn bảo đảm không tái xuất hiện message, hãy kết hợp điều phối turn/lease và cơ chế đóng writer ở mục 9.

### 11.1. Streaming cần chính sách vòng đời riêng

Với `stream().content()`, lời gọi thường trả một **Flux**; có thể xảy ra:

- request được chấp thuận, nhưng người dùng **chưa subscribe**;
- stream đang phát thì đến thời điểm hết hạn;
- client đóng kết nối và stream bị **cancel**;
- retry tạo một **subscription mới**, khiến Memory Advisor chạy lại;
- cleanup worker nhận conversation trong lúc stream chưa kết thúc.

**Không mặc định một lượt streaming hoàn tất theo cách giống một lời gọi `call()`**. Một giải pháp mạnh hơn là tạo bản ghi `turnId` trước khi thực thi, gắn trạng thái RUNNING/COMPLETED/FAILED/CANCELLED, quyết định khi nào một lượt được quyền gia hạn và xử lý cleanup sau khi các writer đang hoạt động đã kết thúc.

### 11.2. Không dùng Advisor để tự tạo owner

Conversation ID truyền vào `ChatMemory.CONVERSATION_ID` là **khóa**, không phải bằng chứng phân quyền. Dù dùng ChatMemory cũ hay Session Memory mới, phải xác minh người dùng có quyền với ID **trước khi** bất kỳ Memory Advisor nào truy xuất lịch sử. Tách logic quyền/TTL khỏi prompt giúp tránh việc model tự quyết định ai được giữ hoặc xóa dữ liệu.

## 12. Dọn nhiều kho: memory, vector và media

Trong một trợ lý có RAG và bộ nhớ ngữ nghĩa, dữ liệu có thể nằm ở nhiều nơi:

~~~mermaid
flowchart TB
    C["Conversation hết hạn"] --> S["state=DELETING, chặn truy cập"]
    S --> M["ChatMemoryRepository.deleteByConversationId"]
    S --> V["VectorStore: xóa Document theo source"]
    S --> F["Media store: xóa object được phép"]
    S --> T["Transcript/event store: retention riêng"]
    M --> R["Đối soát + ghi trạng thái cleanup"]
    V --> R
    F --> R
    T --> R
    R --> D["DELETED/tombstone khi đã đạt policy"]
~~~

**Không giả định** `chatMemory.clear(id)` sẽ xóa:

1. Document tạo từ message để phục vụ **semantic memory**;
2. kiến thức được index trong **RAG VectorStore**;
3. file ảnh, audio, video hoặc PDF được đính kèm;
4. transcript, sự kiện công cụ, log ứng dụng và audit;
5. bản snapshot/backup trên kho dữ liệu hoặc bên thứ ba.

Nếu một Document vector có metadata `source_conversation_id`, ứng dụng có thể dùng trường này để tìm các Document cần xóa **chỉ khi backend hỗ trợ truy vấn/filter đó và chính sách quyền được đáp ứng**. Nên lưu **mapping source → Document IDs** ở tầng nghiệp vụ để dọn chính xác, thay vì tìm theo similarity rồi xóa các Document “gần nghĩa”.

### 12.1. Xóa có điều phối nhưng không phải giao dịch xuyên kho

Ví dụ workflow:

~~~text
1. Chuyển state=DELETING, từ chối yêu cầu chat mới.
2. Đợi hoặc hủy đúng cách các lượt AI chưa hoàn tất.
3. Delete ChatMemoryRepository theo conversation ID.
4. Delete semantic-memory Document IDs thuộc nguồn đó.
5. Xóa media object liên quan nếu retention cho phép.
6. Ghi nhận trạng thái xóa của transcript/audit theo policy.
7. Đánh dấu hoàn tất sau khi đối soát đủ kho bắt buộc.
8. Tạo cảnh báo/quarantine nếu lỗi lặp vượt ngưỡng.
~~~

Với nhiều hệ thống, các bước 3–6 không có một transaction chung. Vì vậy, phải thiết kế **retry idempotent**, lưu tiến độ và đối soát định kỳ. Nếu một bước thành công rồi ứng dụng crash, lần chạy sau phải được phép tiếp tục mà không gây lỗi nghiêm trọng hoặc phục hồi dữ liệu đã xóa.

### 12.2. Legal hold và ngoại lệ retention

Một số nghiệp vụ yêu cầu bảo toàn dữ liệu trong một khoảng thời gian được xác định, ví dụ nghĩa vụ pháp lý hoặc kiểm toán. Nếu có chế độ **legal hold** được phê duyệt, policy/registry phải nêu rõ trạng thái và quyền thay đổi ngoại lệ. Không lén tắt TTL cho toàn bộ hệ thống, cũng không dùng ngoại lệ giữ dữ liệu làm lý do cho phép người dùng thông thường truy cập lại conversation đã đóng.

## 13. Giám sát cleanup và kiểm soát chi phí

Một job có thể “chạy thành công” theo log nhưng vẫn không xóa được hết dữ liệu. Cần theo dõi **backlog** và thời gian từ khi hết hạn đến khi physical deletion đạt yêu cầu.

| Chỉ số | Cách hiểu | Tín hiệu bất thường |
|---|---|---|
| `active_conversations` | Số conversation còn hoạt động | Tăng mãi không có giới hạn rõ |
| `expired_active_count` | ACTIVE nhưng expires_at đã qua | Backlog tăng liên tục |
| `deleting_count` | Đang bị chặn và chờ dọn | Lớn bất thường hoặc không giảm |
| `cleanup_claimed_total` | Số ID job claim | Job không chạy hoặc claim thiếu |
| `cleanup_completed_total` | Số ID đạt trạng thái hoàn tất | Tỷ lệ nhỏ hơn claimed kéo dài |
| `cleanup_failed_total` | Lỗi dọn theo backend/loại | Backend bị ngắt hoặc sai cấu hình |
| `cleanup_lag_seconds` | Độ trễ từ expires_at đến deleted_at | Vi phạm SLA retention |
| `cleanup_attempts` | Lần thử theo ID | Retry quá nhiều hoặc poison record |
| `orphan_memory_entries` | Message tồn tại nhưng registry không cho phép truy cập | Có khả năng sai cleanup hoặc resurrection |
| `vector_orphans` | Document semantic memory còn sau xóa nguồn | Dọn không đầy đủ |

Nên cấu hình **batch size**, **fixed delay**, **timeout per backend**, **retry/backoff**, **số lượt thử tối đa** và cơ chế alert. Không chạy một job quét toàn bộ bảng lúc cao điểm nếu có hàng triệu conversation.

### 13.1. Vì sao cần index expires_at?

Khi chỉ có vài trăm hội thoại, truy vấn bảng có thể nhanh mà không tối ưu. Nhưng với hàng triệu bản ghi, việc quét toàn bộ table mỗi phút rất tốn tài nguyên. Index theo `state` và `expires_at` giúp nhanh chóng tìm bản ghi đến hạn. Batch nhỏ cùng `SKIP LOCKED` giảm thời gian giữ khóa và hỗ trợ worker song song.

**Không lạm dụng nhiều worker** nếu backend message chỉ có giới hạn kết nối thấp. Cần đo tải ChatMemoryRepository/VectorStore trước khi tăng tần suất dọn.

### 13.2. Logging không làm lộ history

Log nên chứa **job execution ID**, số bản ghi claim/success/failure, nhóm lỗi và độ trễ. Hạn chế log nguyên nội dung conversation, message hoặc mật khẩu backend. Nếu cần correlation ID, dùng định danh không nhạy cảm hoặc hash phù hợp với chính sách; tránh đưa owner ID thật và toàn bộ transcript vào log xử lý lỗi.

## 14. Kiểm thử TTL mà không đợi thời gian thật

Chính sách hết hạn thường sai ở **ranh giới thời gian**: đúng bằng expires_at, thay đổi múi giờ, leap day, midnight, hoặc khi nhiều instance dùng đồng hồ lệch nhau. Kiểm thử cần điều khiển thời gian bằng `Clock`.

### 14.1. Hàm tính deadline thuần

~~~java
import java.time.Duration;
import java.time.Instant;

public final class ConversationExpiryPolicy {

    private ConversationExpiryPolicy() {}

    public static Instant expiry(
            Instant createdAt, Instant lastActivityAt,
            Duration idleTtl, Duration maxLifetime) {

        if (idleTtl.isNegative() || idleTtl.isZero()
                || maxLifetime.isNegative()
                || maxLifetime.isZero()) {
            throw new IllegalArgumentException(
                    "TTL values must be positive");
        }

        Instant idleDeadline = lastActivityAt.plus(idleTtl);
        Instant hardDeadline = createdAt.plus(maxLifetime);

        return idleDeadline.isBefore(hardDeadline)
                ? idleDeadline : hardDeadline;
    }
}
~~~

Đây là hàm **thuần**, không đọc database hay gọi ChatModel. Trong một triển khai có max lifetime, khi tạo/gia hạn conversation cần thực sự dùng nó để tính expires_at; ví dụ cập nhật SQL ở mục 7 chưa bao gồm giới hạn tuổi tối đa.

### 14.2. JUnit 5 kiểm tra policy

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class ConversationExpiryPolicyTest {

    @Test
    void idleActivityCannotExceedHardLifetime() {
        Instant created = Instant.parse(
                "2026-01-01T00:00:00Z");
        Instant lastActive = Instant.parse(
                "2026-05-29T00:00:00Z");

        Instant result = ConversationExpiryPolicy.expiry(
                created, lastActive,
                Duration.ofDays(30),
                Duration.ofDays(180));

        assertThat(result)
                .isEqualTo(created.plus(Duration.ofDays(180)));
    }

    @Test
    void inactivityExpiresEarlierThanHardLimit() {
        Instant created = Instant.parse(
                "2026-01-01T00:00:00Z");

        Instant result = ConversationExpiryPolicy.expiry(
                created, created.plus(Duration.ofDays(5)),
                Duration.ofDays(30),
                Duration.ofDays(180));

        assertThat(result)
                .isEqualTo(created.plus(Duration.ofDays(35)));
    }
}
~~~

**Lưu ý về `Duration.ofDays`:** ở đây mỗi ngày là đúng 24 giờ. Nếu yêu cầu nghiệp vụ là “đến cuối ngày theo múi giờ của tổ chức”, cần thiết kế bằng **LocalDate/ZonedDateTime** và quy tắc daylight saving phù hợp, không dùng Duration 24 giờ như một thay thế mặc định cho lịch.

### 14.3. Kiểm thử service với Clock cố định

Thay vì gọi `Thread.sleep(30000)`, inject một **Clock** có thể điều khiển hoặc dùng **Clock.fixed(...)** rồi tạo service trong test. Các trường hợp nên có:

- Request **ngay trước** expires_at được phép nếu policy như vậy.
- Request **đúng bằng** expires_at bị từ chối với điều kiện `expires_at > now`.
- Request sau hạn không được gia hạn lại.
- User B và tenant B biết ID của A vẫn bị từ chối.
- Hai hoạt động đồng thời không làm expires_at lùi về quá khứ.
- Nếu đã DELETING, không được quay lại ACTIVE bằng lệnh touch.

Những phép thử này chủ yếu cần registry/test database, **không phải API LLM có phí**.

### 14.4. Integration test cho cleanup

Với PostgreSQL test container và repository giả/lưu trữ test, chạy:

1. Tạo ba conversation: A còn hạn, B đã hết hạn, C đang DELETING với lease hết hạn.
2. Gọi `claimDue` và xác minh chỉ B/C được claim.
3. Gọi job, xác minh `deleteByConversationId` chỉ nhận B/C.
4. Giả lập xóa B thành công nhưng `markDeleted` thất bại; sau lease, chạy lại và kiểm tra retry.
5. Chạy hai job ở hai instance/test thread; xác minh một lease/token đang có hiệu lực bảo vệ trạng thái claim.
6. Kéo dài thời gian xóa vượt lease; kiểm tra handling lease expiry, token cũ và idempotency.
7. Cho ChatModel giả lập phản hồi đến muộn sau khi state chuyển DELETING; kiểm tra **không ghi message trở lại** nếu hệ thống cam kết chống resurrection.

**Phân biệt:** ví dụ job ở mục 8 chỉ giải quyết claim/delete registry. Bài kiểm thử số 7 cần thêm cơ chế điều phối in-flight turn ở mục 9 trước khi có thể PASS. Không đánh dấu đã an toàn chỉ vì job chạy xong một lần.

### 14.5. Kiểm thử TTL native

Nếu dùng Redis/Mongo/Cassandra, cần test trên **backend thật có TTL** thay vì chỉ mock:

- Kiểm tra cấu hình được bind đúng theo version Spring AI.
- Ghi message, quan sát expire time của entry hoặc TTL index.
- Kiểm tra sau hạn nội dung không còn truy cập được qua repository.
- Kiểm tra có còn message khác của cùng conversation hay không.
- Kiểm tra khi gia hạn/ghi thêm, TTL có reset không.
- Xác minh ứng dụng đã chặn quyền ở `expires_at` ngay cả nếu backend xóa chậm.

Đặc biệt với Mongo TTL index, không nên assert xóa xảy ra đúng một thời điểm tuyệt đối; có độ trễ bất đồng bộ. Có thể dùng timeout kiểm thử hợp lý và đọc trạng thái trực tiếp từ backend.

## 15. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Cửa sổ chỉ 12 message nhưng DB vẫn tăng | Nhầm MessageWindow với TTL | Thiết lập retention/cleanup ở repository và các kho liên quan |
| Conversation quá hạn vẫn đọc được | Chỉ dựa vào job dọn vật lý, không kiểm tra expires_at | Chặn ở API trước khi gọi Memory Advisor |
| Redis có TTL nhưng registry vẫn hiển thị hội thoại | Hai kho có chính sách hết hạn khác nhau | Đồng bộ UX/registry, dọn metadata khi đến hạn |
| Mongo chưa xóa ngay sau deadline | TTL monitor làm việc bất đồng bộ | Phân quyền chặn ngay, chấp nhận eventual physical deletion |
| Job chạy hai lần ở nhiều instance | Không có claim/lease hoặc scheduler trùng | Dùng claim phân tán, SKIP LOCKED/lease hoặc một worker được bầu |
| DELETING không bao giờ hoàn tất | Worker crash, lease không được retry | Quan sát backlog và khôi phục lease quá hạn |
| Xóa xong rồi có message mới | In-flight request ghi response đến muộn | Đóng writer, theo dõi turn, dùng fencing/điều phối |
| Dọn một phần rồi job thất bại | Không có trạng thái từng bước và retry | Cleanup idempotent + trạng thái + outbox/đối soát |
| Lặp nhiều lần xóa gây lỗi | Backend delete không idempotent hoặc thiếu xử lý not-found | Test semantics và đưa về safe retry |
| Dữ liệu VectorStore còn sau khi xóa memory | Mỗi kho có vòng đời riêng | Mapping nguồn → document IDs, xóa theo policy |
| TTL bị ngắn lại khi nhiều request | Lost update hoặc đồng hồ lệch | Atomic GREATEST/DB time, max lifetime rõ |
| Spring AI bỏ qua property Redis | Dùng sai prefix version | Kiểm tra BOM và upgrade notes |
| Chi phí cleanup đột biến | Batch lớn hoặc full table scan | Index expires_at, batch nhỏ, rate limit |
| Người khác đoán ID rồi đọc history | Chỉ dùng UUID khó đoán mà không kiểm quyền | Kiểm tra owner/tenant trên mọi endpoint |
| Token/message bị lộ trong log job | Log raw content và exception đầy đủ | Log chỉ metric và mã lỗi cần thiết |

## 16. Bài thực hành

### Bài 1 — Phân biệt các khái niệm

Một ChatClient dùng MessageWindowChatMemory với `maxMessages=8`, JDBC repository và không có retention. Người dùng hỏi “Tại sao dữ liệu của tôi vẫn ở database sau một tháng?”.

**Yêu cầu:** giải thích vì sao message window không đồng nghĩa TTL, rồi đề xuất cơ chế registry + cleanup hoặc backend phù hợp.

### Bài 2 — Chọn fixed TTL hoặc sliding TTL

Thiết kế hai chính sách:

1. Conversation hỗ trợ kỹ thuật chỉ tồn tại tối đa 7 ngày.
2. Trợ lý học tập giữ cuộc hội thoại 30 ngày kể từ hoạt động gần nhất nhưng không quá 180 ngày từ lúc tạo.

**Tiêu chí đạt:** nêu rõ created_at, last_activity_at, expires_at và phép tính deadline; test cả thời điểm bằng deadline.

### Bài 3 — Viết conversation registry

Tạo bảng theo mục 6, service `authorizeAndTouch` và API tạo conversation ID bằng UUID.randomUUID(). Dùng hai actor khác tenant/user.

**Tiêu chí đạt:** chỉ owner đúng tenant được gia hạn; ID hết hạn không thể được hồi sinh bằng request mới.

### Bài 4 — Dọn một batch

Chạy `ConversationCleanupDao.claimDue` trên PostgreSQL test với nhiều row ACTIVE còn hạn/đã hết hạn và DELETING có lease quá hạn. Dùng fake ChatMemoryRepository ghi lại danh sách ID nhận được.

**Tiêu chí đạt:** chỉ các ID đến hạn bị claim; các ID đang có lease hợp lệ không bị worker khác nhận.

### Bài 5 — Crash sau xóa bộ nhớ

Mô phỏng `deleteByConversationId` thành công, nhưng bước `markDeleted` thất bại. Khởi động worker mới sau khi lease hết hạn và chạy cleanup lần nữa.

**Tiêu chí đạt:** không có dữ liệu tái xuất hiện và không đánh dấu DELETED sai; retry an toàn.

### Bài 6 — Request đến muộn

Tạo ChatModel giả trả kết quả chậm; trong lúc nó đang xử lý, cleanup chuyển conversation sang DELETING và xóa repository.

**Tiêu chí đạt:** tìm ra rủi ro write-after-delete trong mẫu đơn giản; thiết kế thêm in-flight turn/lease hoặc guard tại tầng ghi để ngăn resurrection.

### Bài 7 — Kết hợp TTL backend

Trong môi trường test, cấu hình Redis memory TTL ngắn, quan sát key expiration và so sánh với expires_at của registry. Thử cùng bài toán với Mongo TTL index nếu hạ tầng cho phép.

**Tiêu chí đạt:** phân biệt thời điểm chặn API và thời điểm physical deletion; không mặc định các backend có cùng semantics.

### Bài 8 — Xóa trên nhiều kho

Một conversation chứa text, ảnh và một fact được index vào VectorStore. Thiết kế workflow xóa khi owner yêu cầu, có bước retry, ghi tiến độ và đánh giá backup retention.

**Tiêu chí đạt:** xác định mỗi kho chịu trách nhiệm gì, không dùng `chatMemory.clear` làm bằng chứng toàn bộ dữ liệu đã bị xóa.

## 17. Câu hỏi tự kiểm tra

1. TTL khác MessageWindowChatMemory.maxMessages ở đâu?
2. Có thể giả định mọi ChatMemoryRepository hỗ trợ cùng một property TTL không?
3. Vì sao cần `expires_at` trong registry dù backend có native TTL?
4. TTL cố định và TTL trượt khác nhau như thế nào?
5. Làm sao kết hợp idle TTL với max lifetime?
6. Vì sao TTL theo entry không tương đương xóa cả conversation?
7. Tại sao `findConversationIds()` không đủ để xác định conversation đã hết hạn?
8. Phải kiểm tra quyền và thời hạn ở đâu trước khi ChatClient gọi Memory Advisor?
9. Đoạn `UPDATE ... state='ACTIVE' AND expires_at > now` bảo vệ bất biến gì?
10. Khi một lượt AI thất bại, có nên gia hạn TTL không? Câu trả lời phụ thuộc chính sách nào?
11. Vì sao phải có trạng thái DELETING?
12. `FOR UPDATE SKIP LOCKED` giải quyết khó khăn gì khi có nhiều worker?
13. Lease hết hạn ảnh hưởng thế nào nếu một worker vẫn đang xóa?
14. Vì sao `deletion_token` giúp tránh worker cũ ghi sai trạng thái?
15. Nếu xóa repository thành công nhưng đánh dấu DELETED thất bại thì phải làm gì?
16. Vì sao một ChatModel response đến muộn có thể ghi lại message vừa xóa?
17. Redis `time-to-live` và Mongo `ttl` khác nhau về property/đơn vị và phiên bản gì?
18. Mongo TTL index có đảm bảo xóa đúng thời điểm mili-giây không?
19. Vì sao không nên truy cập trực tiếp table message JDBC bằng SQL cleanup không kiểm soát?
20. Khi chuyển sang Session Memory từ Spring AI 2.1, cần thay API nào và giữ nguyên nguyên tắc TTL nào?
21. Làm sao test thời điểm đúng bằng `expires_at` mà không cần ngủ thật?
22. Tại sao xóa ChatMemory không đủ để xóa Document trong VectorStore?
23. Cần theo dõi metric gì để biết cleanup đã đáp ứng retention SLA?
24. Vì sao tenant/owner phải lấy từ danh tính đã xác thực thay vì request body?

## 18. Tổng kết

**Bổ sung TTL cho bộ nhớ hội thoại** đòi hỏi tách rõ **chính sách có hiệu lực** và **cơ chế xóa vật lý**. Với các ứng dụng dùng ChatMemory legacy, có thể tạo **registry gồm owner/tenant, state, created_at, last_activity_at và expires_at**; kiểm tra quyền + deadline trước mỗi lượt ChatClient, rồi dọn message bằng **ChatMemoryRepository.deleteByConversationId**. Khi triển khai nhiều instance, cần thêm claim, lease, retry và cách ngăn request đang chạy ghi lại dữ liệu sau khi xóa.

Các backend như **Redis**, **MongoDB**, **Cassandra** có thể hỗ trợ TTL native ở phạm vi key/document/row, nhưng **không bảo đảm hết hạn nguyên tử cả một conversation hay tự xóa các kho liên quan**. JDBC thường cần chính sách dọn tại ứng dụng/database; khi dùng Session Memory mới của Spring AI 2.1+, áp dụng API session tương ứng và giữ nguyên các nguyên tắc lifecycle, phân quyền, chống race và đối soát dữ liệu.

**Một hệ thống an toàn** phải chặn sử dụng ngay khi conversation hết hạn, dọn đúng kho theo retention, ghi nhận lỗi dọn dẹp, kiểm tra dữ liệu không tái xuất hiện, quản lý backup/log, và đánh giá chi phí lưu trữ cùng rủi ro quyền riêng tư. TTL không phải chỉ là một property; nó là một **hợp đồng vòng đời dữ liệu**.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): ChatMemoryRepository, Redis/Mongo/Cassandra/JDBC storage, TTL và giới hạn theo phiên bản.
- [Spring AI 2.1 — Chat Memory Repositories](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): Mongo TTL Duration/create-indices, Cassandra time-to-live và Redis TTL.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi cấu hình và lộ trình Session Memory.
- [Spring AI Reference — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): chuyển từ ChatMemory sang SessionService/SessionRepository.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@EnableScheduling`, `@Scheduled`, executor và tác vụ định kỳ.
- [PostgreSQL — SELECT / Locking Clause](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` và xử lý khóa hàng.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): semantics hết hạn theo key và lưu ý với cập nhật TTL.
- [MongoDB — TTL Indexes](https://www.mongodb.com/docs/manual/core/index-ttl/): cơ chế tự xóa document theo thời hạn và độ trễ TTL monitor.
- [Apache Cassandra — Compaction / tombstones](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/overview.html): vai trò tombstones/compaction trong vòng đời dữ liệu.


