# Bổ sung nhiều hội thoại cho cùng một người dùng

## 1. Đề bài capstone: một tài khoản, nhiều cuộc trò chuyện độc lập

Bạn đang phát triển **Learning Assistant** bằng Java, Spring Boot và Spring AI. Ban đầu, ứng dụng chỉ có một khung chat. Sau một thời gian, người học muốn tạo nhiều cuộc hội thoại: một cuộc để học `ChatMemory`, một cuộc để hỏi về `VectorStore`, một cuộc để ôn tập, và có thể chuyển qua lại mà trợ lý nhớ **đúng mạch của từng cuộc**.

Nếu ứng dụng lấy `userId` làm `conversationId` duy nhất, mọi tab của cùng người dùng sẽ chia sẻ **một danh sách message**. Khi hỏi về Vector Store, mô hình có thể nạp cả nội dung của cuộc trò chuyện về JDBC, khiến câu trả lời lẫn ngữ cảnh. Ngược lại, nếu sinh ID ngẫu nhiên **mỗi lần gửi tin**, chatbot lại không nhớ lượt trước của chính cuộc hội thoại đang mở.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chương **Thực hành tổng hợp**, bài này triển khai nhiệm vụ **“Bổ sung nhiều hội thoại cho cùng một người dùng”**. Nó kết hợp quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`, đồng thời chuẩn bị cho nhu cầu lưu trữ bền vững, tìm kiếm ngữ nghĩa, quyền riêng tư, chi phí và tính nhất quán.

**Yêu cầu đầu ra:**

1. Một người dùng có thể **tạo**, **liệt kê**, **chọn lại** và **gửi tin vào** nhiều hội thoại.
2. Mỗi hội thoại có **public ID** riêng để UI dùng và **memory key nội bộ** riêng cho Spring AI.
3. Nhiều hội thoại của cùng người dùng **không trộn lịch sử**; người khác, kể cả cùng tổ chức, **không đọc được** hội thoại riêng.
4. `ChatClient` nhận memory key **trên mỗi request**, không lưu một `currentConversationId` mutable ở singleton bean.
5. Gửi tin vào hội thoại A, chuyển sang B rồi trở lại A vẫn nạp **ngữ cảnh A**, không phải ngữ cảnh B.
6. API có đường xem **context đang được giữ**, xử lý quyền và thông báo rõ đó không nhất thiết là full transcript.
7. Có test xác định cho phân vùng, quyền, prompt và vòng đời; có phương án cho lỗi đồng thời, retry và xóa.
8. Hiểu cách áp dụng thiết kế này với **Session Memory 2.1.0+** mà không tạo nhầm hai cơ chế lưu cùng một lượt.

**Phạm vi phiên bản:** Phần hiện thực chính dùng API `ChatMemory`/`MessageChatMemoryAdvisor` của Spring AI **2.0.x** để luyện đúng chủ đề module. Kể từ **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` bị đánh dấu *deprecated*, dự kiến loại bỏ ở **3.0.0**; dự án phát triển mới nên cân nhắc **Session Memory** (`SessionAdvisors`), trình bày ở mục 17. `VectorStoreChatMemoryAdvisor` không thuộc nhóm deprecated. Kiểm tra BOM/Javadoc của đúng phiên bản trước khi sao chép các đoạn code.

## 2. Trước và sau: lỗi một ID cho mọi hội thoại

### Cách làm ban đầu — sai khi một người có nhiều cuộc trò chuyện

```java
// Không dùng khi một người có thể mở nhiều hội thoại độc lập.
String conversationId = authenticatedUserId;

chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Tất cả tab thuộc người này đi qua cùng `conversationId`. `ChatMemory` chỉ nhìn **ID được truyền vào**, không biết UI đang chọn tab nào.

### Cách làm sau — tách khóa người dùng và khóa hội thoại

```text
tenant=school-A, subject=student-17
    |
    +-- publicId=chat-java-101   -> memoryKey=mk-uuid-001
    |       messages: Java, ChatMemory, MessageWindow
    |
    +-- publicId=chat-rag-102    -> memoryKey=mk-uuid-002
    |       messages: embeddings, VectorStore, RAG
    |
    +-- publicId=chat-review-103 -> memoryKey=mk-uuid-003
            messages: quiz, ôn tập, câu hỏi phỏng vấn
```

Các giá trị `chat-java-101`/`mk-uuid-001` là **ID minh họa**, không phải định dạng bắt buộc. Trong bản triển khai, có thể dùng UUID được tạo ngẫu nhiên từ server.

**Bất biến cốt lõi:**

- **Một người dùng → nhiều hội thoại**.
- **Một hội thoại → đúng một memory key tại một thời điểm**.
- **Nhiều hội thoại → nhiều memory key khác nhau**, kể cả cùng user.
- **Cùng memory key ở nhiều request của cùng hội thoại → giữ ngữ cảnh nối tiếp**.
- **Một memory key không được tái sử dụng cho owner/tenant khác**.

## 3. Kiến trúc tổng thể

```mermaid
flowchart TD
    UI["UI: danh sách hội thoại + cửa sổ đang chọn"] --> API["REST Controller"]
    API --> AUTH["JWT: tenantId + subject đã xác thực"]
    AUTH --> DIR["ConversationDirectory: create/list/findOwned"]
    DIR --> REG[("app_conversations: owner + publicId -> memoryKey")]
    DIR --> SVC["ConversationService"]
    SVC --> RUN["ChatRunner / ChatClient"]
    RUN --> AD["MessageChatMemoryAdvisor"]
    AD --> MEM["MessageWindowChatMemory"]
    MEM --> REPO[("ChatMemoryRepository theo memoryKey")]
    RUN --> MODEL["ChatModel"]
    SVC --> CTX["Context preview từ ChatMemory"]
```

Chia trách nhiệm thành ba lớp:

| Lớp | Nhiệm vụ | Không được đảm nhiệm |
| --- | --- | --- |
| **Conversation registry** do ứng dụng xây | Biết owner, tenant, public ID, memory key, title, thời gian hoạt động | Không giả định một message bất kỳ là chính sách phân quyền |
| **ChatMemory + Advisor** của Spring AI | Đọc/ghi lịch sử của **một** memory key, giới hạn window | Không tự xác thực tenant/user hoặc quản lý danh sách hội thoại |
| **ChatModel / tools / Vector Store** | Sinh câu trả lời, gọi nghiệp vụ, truy hồi ngữ nghĩa theo scope | Không tự quyết định ai sở hữu một conversation |

Lợi ích: có thể đổi repository từ InMemory sang JDBC, hoặc đổi Memory Advisor sang Session Memory, mà **không phải viết lại quy tắc sở hữu hội thoại**.

## 4. Thiết kế API và hành trình người dùng

| Hành động UI | Endpoint minh họa | Kết quả mong đợi |
| --- | --- | --- |
| Bấm **Hội thoại mới** | `POST /api/conversations` | Tạo registry row + trả public ID |
| Mở sidebar | `GET /api/conversations?limit=20` | Chỉ liệt kê các cuộc của principal hiện tại |
| Chọn lại một cuộc | `GET /api/conversations/{id}/context` | Đọc phần lịch sử đang nằm trong memory window |
| Gửi một câu | `POST /api/conversations/{id}/messages` | ChatClient dùng memory key được tra từ registry |
| Tạo cuộc thứ hai | `POST /api/conversations` | Public ID mới + memory key mới; cuộc thứ nhất giữ nguyên |
| Trở về cuộc thứ nhất | `POST /api/conversations/{id1}/messages` | Prompt chứa history của id1, không có history của id2 |
| Xóa hội thoại (**phần mở rộng**) | `DELETE /api/conversations/{id}` | Chỉ triển khai sau khi có quy trình kiểm quyền, đóng hội thoại và dọn dữ liệu theo retention |

**Lưu ý:** `GET /context` chỉ là **context preview**, không phải cam kết lịch sử đầy đủ để hiển thị UI. `MessageWindowChatMemory` có thể loại những message cũ. Nếu sản phẩm cần UI lưu đủ từng lượt, nên tạo transcript/event store riêng hoặc dùng Session Memory.

### Hợp đồng REST ví dụ

```http
POST /api/conversations
Authorization: Bearer <valid-token>
Content-Type: application/json

{"title":"Học Spring AI Memory"}
```

```json
{
  "id": "834a480a-b6e0-4b74-a3a7-6f541c349a53",
  "title": "Học Spring AI Memory",
  "createdAt": "2026-11-28T09:00:00Z",
  "updatedAt": "2026-11-28T09:00:00Z"
}
```

Tiếp theo, client dùng **chính public ID đó** cho mọi tin nhắn thuộc cuộc đã chọn; không tự tạo memory key và không được nhìn thấy memory key nội bộ.

## 5. Data model: nhiều conversation cho cùng một owner

Ví dụ **PostgreSQL** với một bảng do ứng dụng xây (không phải schema mặc định của Spring AI):

```sql
CREATE TABLE app_conversations (
    tenant_id       VARCHAR(80)  NOT NULL,
    owner_subject   VARCHAR(160) NOT NULL,
    public_id       VARCHAR(36)  NOT NULL,
    memory_key      VARCHAR(64)  NOT NULL UNIQUE,
    title           VARCHAR(120) NOT NULL,
    status          VARCHAR(16)  NOT NULL DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, owner_subject, public_id),
    CONSTRAINT app_conversation_status_ck
        CHECK (status IN ('ACTIVE', 'DELETING'))
);

CREATE INDEX app_conversations_owner_recent_idx
    ON app_conversations (
        tenant_id,
        owner_subject,
        updated_at DESC,
        public_id DESC
    );
```

Giải thích các khóa:

- `tenant_id`: định danh tổ chức đã xác thực; có thể là tenant của một trường học hoặc doanh nghiệp.
- `owner_subject`: ID người dùng **ổn định do identity provider cấp**, không lấy từ tên hiển thị.
- `public_id`: UUID do server sinh, dùng trong URL/UI. Không xem việc đoán khó là biện pháp phân quyền.
- `memory_key`: UUID nội bộ khác public ID, **duy nhất toàn hệ thống**; được truyền cho `ChatMemory.CONVERSATION_ID`.
- `status`: chặn conversation đang xóa; chỉ `ACTIVE` được dùng cho request mới.
- `updated_at`: sắp xếp sidebar theo hoạt động gần nhất. Không dựa vào thứ tự vật lý của database.

Với index ghép `(tenant_id, owner_subject, updated_at DESC, public_id DESC)`, danh sách gần đây có thể truy vấn theo tenant/owner và thứ tự mong muốn. `PRIMARY KEY (tenant_id, owner_subject, public_id)` giúp tra **một** hội thoại đã được phân quyền.

### Các truy vấn phải luôn gắn owner

```sql
-- Liệt kê các cuộc đang hoạt động của đúng người dùng.
SELECT public_id, title, created_at, updated_at
FROM app_conversations
WHERE tenant_id = :tenant
  AND owner_subject = :subject
  AND status = 'ACTIVE'
ORDER BY updated_at DESC, public_id DESC
LIMIT :limit;

-- Chỉ sau khi có bản ghi thuộc đúng owner, lấy memory key.
SELECT public_id, memory_key, title, created_at, updated_at
FROM app_conversations
WHERE tenant_id = :tenant
  AND owner_subject = :subject
  AND public_id = :id
  AND status = 'ACTIVE';
```

Tất cả tham số phải được bind bằng prepared/named parameter từ JDBC, không nối chuỗi SQL. **Không dùng** `SELECT ... WHERE public_id=:id` đơn độc nếu public ID không được bảo vệ bằng owner check.

**Giới hạn:** Thiết kế dùng `LIMIT` cho bài lab; hệ thống có hàng nghìn hội thoại cần phân trang cursor/keyset trên `(updated_at, public_id)`, cùng predicate tenant/owner/status. Không tự trả toàn bộ dữ liệu chỉ vì `findConversationIds()` của repository có thể liệt kê ID.

## 6. Chuẩn bị ứng dụng Spring Boot

Chọn **một** nhánh Spring AI/Boot có compatibility chính thức, dùng BOM để quản lý phiên bản artifact. Ví dụ dependency của **nhánh Chat Memory 2.0.x**:

```groovy
dependencies {
    // spring-ai-bom tương ứng 2.0.x được quản lý ở build gốc.
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.boot:spring-boot-starter-security-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Đây là **mảnh `build.gradle`**, không phải build file hoàn chỉnh. Cần Spring Boot plugin/BOM tương thích, `spring-ai-bom` phiên bản cụ thể, driver JDBC và cấu hình provider trong dự án thực tế. Trên Spring Boot 4.x, các starter mới `spring-boot-starter-webmvc` và `spring-boot-starter-security-oauth2-resource-server` được ưu tiên thay cho tên starter cũ đã deprecated. Nếu dùng Spring AI 2.1.x mới, hãy xem hướng Session Memory ở mục 17.

Ví dụ cấu hình dùng PostgreSQL và schema do Flyway/Liquibase quản lý:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.example.internal:5432/learning
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
    openai:
      api-key: ${OPENAI_API_KEY}
```

`initialize-schema: never` nghĩa là schema của `JdbcChatMemoryRepository` **phải được tạo/migrate trước** bằng quy trình triển khai. Bảng `app_conversations` cũng là migration **riêng của ứng dụng**. Những hostname, secret variable và ID trong bài chỉ là minh họa; không ghi credentials hoặc transcript thật vào source control.

Trong bài lab đơn giản, có thể dùng `InMemoryChatMemoryRepository`. Nhưng nếu người dùng cần trở lại cuộc trò chuyện sau restart hoặc từ pod khác, **phải có repository bền vững dùng chung**; in-memory chỉ giữ dữ liệu trong JVM.

## 7. Bước 1 — Khai báo model nghiệp vụ và directory contract

Tạo các kiểu tối giản trong package `com.example.capstone`. Trong code thực tế có thể tách mỗi top-level type ra file riêng hoặc tổ chức package theo dự án.

```java
package com.example.capstone;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public record Caller(String tenantId, String subject) {}

public record ConversationRow(
        String publicId,
        String memoryKey,
        String title,
        Instant createdAt,
        Instant updatedAt) {}

public interface ConversationDirectory {

    ConversationRow create(Caller owner, String title);

    Optional<ConversationRow> findActiveOwned(
            Caller owner, String publicId);

    List<ConversationRow> listActiveOwned(
            Caller owner, int limit);

    boolean touchActiveOwned(
            Caller owner, String publicId);
}
```

Ở đây `Caller` **không nhận trực tiếp từ JSON body**. REST controller phải dựng từ `Authentication` hoặc JWT đã được Spring Security kiểm chứng; vì thế test có thể giả lập `Caller`, nhưng production không tin tùy tiện vào các chuỗi do HTTP client tự khai.

Directory là interface **do ứng dụng tự định nghĩa**. `ChatMemoryRepository` không quản lý `ownerSubject`, title hoặc danh sách những conversation mà một người dùng có quyền xem.

## 8. Bước 2 — Triển khai directory bằng NamedParameterJdbcTemplate

Ví dụ PostgreSQL sau tạo UUID tách biệt cho public ID và memory key:

```java
package com.example.capstone;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class JdbcConversationDirectory
        implements ConversationDirectory {

    private final NamedParameterJdbcTemplate jdbc;

    public JdbcConversationDirectory(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private static final RowMapper<ConversationRow> ROW_MAPPER =
            new RowMapper<>() {
                @Override
                public ConversationRow mapRow(
                        ResultSet rs, int rowNum) throws SQLException {
                    return new ConversationRow(
                            rs.getString("public_id"),
                            rs.getString("memory_key"),
                            rs.getString("title"),
                            rs.getTimestamp("created_at").toInstant(),
                            rs.getTimestamp("updated_at").toInstant());
                }
            };

    private MapSqlParameterSource params(Caller owner) {
        return new MapSqlParameterSource()
                .addValue("tenant", owner.tenantId())
                .addValue("subject", owner.subject());
    }

    @Override
    public ConversationRow create(Caller owner, String title) {
        String publicId = UUID.randomUUID().toString();
        String memoryKey = UUID.randomUUID().toString();

        var p = params(owner)
                .addValue("id", publicId)
                .addValue("memoryKey", memoryKey)
                .addValue("title", title);

        jdbc.update("""
                INSERT INTO app_conversations
                    (tenant_id, owner_subject, public_id,
                     memory_key, title)
                VALUES (:tenant, :subject, :id, :memoryKey, :title)
                """, p);

        return findActiveOwned(owner, publicId)
                .orElseThrow(() -> new IllegalStateException(
                        "Vừa tạo nhưng không đọc lại được hội thoại"));
    }

    @Override
    public Optional<ConversationRow> findActiveOwned(
            Caller owner, String publicId) {

        var p = params(owner).addValue("id", publicId);
        List<ConversationRow> rows = jdbc.query("""
                SELECT public_id, memory_key, title,
                       created_at, updated_at
                FROM app_conversations
                WHERE tenant_id = :tenant
                  AND owner_subject = :subject
                  AND public_id = :id
                  AND status = 'ACTIVE'
                """, p, ROW_MAPPER);

        return rows.stream().findFirst();
    }

    @Override
    public List<ConversationRow> listActiveOwned(
            Caller owner, int limit) {

        var p = params(owner).addValue("limit", limit);
        return jdbc.query("""
                SELECT public_id, memory_key, title,
                       created_at, updated_at
                FROM app_conversations
                WHERE tenant_id = :tenant
                  AND owner_subject = :subject
                  AND status = 'ACTIVE'
                ORDER BY updated_at DESC, public_id DESC
                LIMIT :limit
                """, p, ROW_MAPPER);
    }

    @Override
    public boolean touchActiveOwned(
            Caller owner, String publicId) {

        var p = params(owner).addValue("id", publicId);
        return jdbc.update("""
                UPDATE app_conversations
                SET updated_at = CURRENT_TIMESTAMP
                WHERE tenant_id = :tenant
                  AND owner_subject = :subject
                  AND public_id = :id
                  AND status = 'ACTIVE'
                """, p) == 1;
    }
}
```

Đây là implementation cho **PostgreSQL**. `LIMIT :limit`, `TIMESTAMPTZ` và kiểu thời gian cần điều chỉnh khi chuyển database. SQL bind parameters giúp ngăn SQL injection tại lớp này; nó **không thay thế kiểm tra quyền**.

**Vì sao `create` không tạo ngay message?** Registry có thể tồn tại với memory đang rỗng. Message chỉ bắt đầu xuất hiện khi người dùng gửi câu đầu tiên. Trên một backend bền, có thể liệt kê hội thoại chưa có tin nhắn; trên backend in-memory, registry có thể còn nhưng memory mất sau restart — cần nêu rõ trạng thái này trong UI.

## 9. Bước 3 — Tạo ChatClient có MessageChatMemoryAdvisor

`ChatClient` nên là singleton được cấu hình **một lần**, còn `conversationId` được truyền **theo từng lời gọi**. Không tạo một singleton với field `activeConversationId` đổi giá trị khi người dùng bấm tab; hai request khác nhau có thể ghi đè field đó.

```java
package com.example.capstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(16)
                .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder, ChatMemory memory) {

        return builder
                .defaultSystem("""
                        Bạn là trợ lý học Java và Spring AI.
                        Chỉ dẫn hệ thống do ứng dụng quản lý;
                        lịch sử hội thoại chỉ là ngữ cảnh.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Giải thích:

- `MessageWindowChatMemory.maxMessages(16)` giới hạn **số message hiện còn trong window**, không phải 16 lượt hay 16.000 token. Nó cố giữ nguyên ranh giới turn khi eviction.
- Repository bean có thể do starter JDBC auto-configure; **không** đăng ký thêm một `InMemoryChatMemoryRepository` không mong muốn trên production.
- `MessageChatMemoryAdvisor` tự nạp và ghi user/final assistant cho mỗi `ChatClient.call()`; **không cần service tự `memory.add(...)` lại cùng lượt**, nếu không sẽ có thông điệp trùng.
- Với một trợ lý có nhiều tool, phải kiểm thử việc lưu/khôi phục tool messages theo advisor order và repository; các repository cũ có giới hạn về tool transcript.

Định nghĩa adapter để có thể test service mà không gọi LLM thật:

```java
package com.example.capstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Component;

@FunctionalInterface
public interface ChatRunner {
    String ask(String authorizedMemoryKey, String question);
}

@Component
public final class SpringAiChatRunner implements ChatRunner {

    private final ChatClient client;

    public SpringAiChatRunner(ChatClient client) {
        this.client = client;
    }

    @Override
    public String ask(String key, String question) {
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, key))
                .call()
                .content();
    }
}
```

`ChatRunner` và `SpringAiChatRunner` là **hai top-level public types**, nên đặt ở **hai tệp Java riêng**. Adapter nhận **memory key đã qua kiểm tra quyền**. Đừng đưa public ID hoặc owner-supplied ID trực tiếp vào advisor mà bỏ qua directory. Theo Spring AI 2.0.x, `ChatMemory.CONVERSATION_ID` là bắt buộc; không có conversation mặc định dùng chung.

## 10. Bước 4 — Service tạo, liệt kê, gửi tin và xem context

Để không làm lộ `memoryKey` ra HTTP, service trả DTO riêng.

```java
package com.example.capstone;

import java.time.Instant;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

record ConversationDto(
        String id, String title,
        Instant createdAt, Instant updatedAt) {}

record ChatReply(String conversationId, String answer) {}

record ContextLine(String role, String text) {}

@Service
public final class ConversationService {

    private final ConversationDirectory directory;
    private final ChatRunner runner;
    private final ChatMemory memory;

    public ConversationService(
            ConversationDirectory directory,
            ChatRunner runner,
            ChatMemory memory) {
        this.directory = directory;
        this.runner = runner;
        this.memory = memory;
    }

    private static ConversationDto dto(ConversationRow row) {
        return new ConversationDto(
                row.publicId(),
                row.title(),
                row.createdAt(),
                row.updatedAt());
    }

    private static void validateCaller(Caller caller) {
        if (caller == null || caller.tenantId() == null
                || caller.tenantId().isBlank()
                || caller.subject() == null
                || caller.subject().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "Principal không hợp lệ");
        }
    }

    private ConversationRow requireOwned(
            Caller caller, String publicId) {
        validateCaller(caller);
        if (publicId == null || publicId.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Thiếu conversation ID");
        }
        return directory.findActiveOwned(caller, publicId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Không tìm thấy hội thoại được phép truy cập"));
    }

    public ConversationDto create(Caller caller, String title) {
        validateCaller(caller);
        String safeTitle =
                (title == null || title.isBlank())
                        ? "Hội thoại mới" : title.strip();
        if (safeTitle.length() > 120) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Tiêu đề quá dài");
        }
        return dto(directory.create(caller, safeTitle));
    }

    public List<ConversationDto> list(Caller caller, int limit) {
        validateCaller(caller);
        int bounded = Math.min(Math.max(limit, 1), 50);
        return directory.listActiveOwned(caller, bounded)
                .stream()
                .map(ConversationService::dto)
                .toList();
    }

    public ChatReply ask(
            Caller caller, String publicId, String question) {
        ConversationRow row = requireOwned(caller, publicId);
        if (question == null || question.isBlank()
                || question.length() > 6000) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Câu hỏi không hợp lệ");
        }

        // Duy nhất key này đi vào Memory Advisor.
        String answer = runner.ask(row.memoryKey(), question);

        // Chỉ cập nhật sidebar sau khi lời gọi hoàn tất bình thường.
        if (!directory.touchActiveOwned(caller, publicId)) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT,
                    "Hội thoại đã thay đổi trạng thái");
        }
        return new ChatReply(publicId, answer);
    }

    public List<ContextLine> context(
            Caller caller, String publicId) {
        ConversationRow row = requireOwned(caller, publicId);

        return memory.get(row.memoryKey()).stream()
                // Chỉ trả text/role tối giản cho UI minh họa,
                // không trả metadata hoặc tool payload thô.
                .filter(m -> m.getMessageType().name().equals("USER")
                        || m.getMessageType().name().equals("ASSISTANT"))
                .map(m -> new ContextLine(
                        m.getMessageType().name(), m.getText()))
                .toList();
    }
}
```

**Quan trọng về tính nhất quán:** Đoạn code trên đủ cho bài lab **tuần tự**. Giữa lúc `requireOwned` và `touchActiveOwned`, quyền/trạng thái có thể thay đổi hoặc một request khác cùng ID có thể chạy. Production cần điều phối turn, version/lease hoặc giải pháp chống TOCTOU theo mục 15. Trả `CONFLICT` sau khi model chạy **không tự rollback một memory write đã xảy ra**; phải thiết kế trạng thái commit/idempotency rõ ràng.

Đường `context` chỉ dùng cho user/assistant text; nó không nhất thiết biểu diễn tool calls, media, full transcript hay các lượt đã bị cửa sổ loại bỏ. Ứng dụng thật phải có **DTO/redaction riêng**, không trả trực tiếp `List<Message>` nội bộ của SDK.

## 11. Bước 5 — REST Controller với principal đã xác thực

Ví dụ dùng Spring Security OAuth2 Resource Server. `Jwt` đã được xác thực bởi security filter chain và phải có claim tenant theo quy ước ứng dụng.

```java
package com.example.capstone;

import java.net.URI;
import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/conversations")
public class ConversationController {

    private final ConversationService service;

    public ConversationController(ConversationService service) {
        this.service = service;
    }

    public record CreateBody(String title) {}
    public record MessageBody(String question) {}

    private static Caller caller(Jwt jwt) {
        return new Caller(
                jwt.getClaimAsString("tenant_id"),
                jwt.getSubject());
    }

    @PostMapping
    public ResponseEntity<ConversationDto> create(
            @AuthenticationPrincipal Jwt jwt,
            @RequestBody CreateBody body) {
        ConversationDto created =
                service.create(caller(jwt), body.title());

        return ResponseEntity
                .created(URI.create(
                        "/api/conversations/" + created.id()))
                .body(created);
    }

    @GetMapping
    public List<ConversationDto> list(
            @AuthenticationPrincipal Jwt jwt,
            @RequestParam(defaultValue = "20") int limit) {
        return service.list(caller(jwt), limit);
    }

    @GetMapping("/{id}/context")
    public List<ContextLine> context(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String id) {
        return service.context(caller(jwt), id);
    }

    @PostMapping("/{id}/messages")
    public ChatReply ask(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String id,
            @RequestBody MessageBody body) {
        return service.ask(caller(jwt), id, body.question());
    }
}
```

**Đây chưa phải security configuration đầy đủ.** Production phải bật xác minh JWT signature, issuer, audience, expiry, scope/roles, rate limiting và chính sách CORS/CSRF phù hợp. Nếu security chain cho phép anonymous request, `@AuthenticationPrincipal Jwt` có thể không tồn tại và endpoint phải được chặn trước khi vào controller. Không lấy `tenantId`/`subject` từ JSON body hoặc query parameter rồi mặc định tin.

### Tại sao ID của hội thoại không lấy từ `HttpSession.getId()`?

Một HTTP session có thể chứa **nhiều conversation** cùng lúc. Dùng `httpSessionId` làm memory key khiến các tab của cùng phiên web trộn lịch sử. HTTP session phục vụ đăng nhập/lifecycle ở tầng web; conversation ID phục vụ phân nhóm **từng cuộc trò chuyện**. Chúng có vòng đời và cardinality khác nhau.

## 12. Bước 6 — Chuyển hội thoại từ phía client

Phía UI chỉ cần lưu **public conversation ID đang được chọn**, không lưu memory key nội bộ. Mã giả giao tiếp HTTP:

```javascript
let selectedConversationId = null;

async function createConversation(title) {
  const response = await api.post("/api/conversations", { title });
  selectedConversationId = response.id;
  await refreshConversationList();
}

async function openConversation(id) {
  selectedConversationId = id;
  const history = await api.get(
    "/api/conversations/" + encodeURIComponent(id) + "/context");
  renderContextPreview(history);
}

async function sendMessage(question) {
  if (!selectedConversationId) {
    await createConversation("Hội thoại mới");
  }
  const id = selectedConversationId;
  const result = await api.post(
    "/api/conversations/" + encodeURIComponent(id) + "/messages",
    { question });
  renderReplyForConversation(id, result.answer);
}
```

`api.post` và `api.get` là **wrapper minh họa**, không phải JavaScript API chuẩn có sẵn. Wrapper cần gửi credentials/token và xử lý JSON, 401, 404, 409, timeout, retry theo yêu cầu frontend thực tế.

### Tránh lỗi khi người dùng đổi tab trong lúc model đang trả lời

Giả sử A1 gửi câu hỏi trong C1, ngay sau đó bấm sang C2 trong khi request C1 còn chạy. Khi response C1 tới:

- UI phải đưa kết quả vào **C1**, không nối vào cửa sổ đang chọn C2.
- Biến `id` được lưu trong `sendMessage` giúp biết request thuộc conversation nào.
- Nếu UI unmount component, việc hủy stream HTTP **không nhất thiết rollback** model/tool/memory đã xử lý; phải có chính sách server-side.
- Không đặt `currentConversationId` mutable trên singleton `@Service`; request nào cũng truyền ID riêng theo tham số.

### Trình tự trải nghiệm cần thử

```text
1. A1 tạo C1: "Java Memory"
2. A1 hỏi C1: "Tôi đang ôn MessageWindowChatMemory."
3. A1 tạo C2: "RAG"
4. A1 hỏi C2: "Tôi cần tìm hiểu embedding."
5. A1 hỏi C2: "Nhắc lại chủ đề tôi đang học ở đây?"
   -> C2 nên thấy embedding/RAG, không nạp message C1.
6. A1 chuyển về C1, hỏi: "Tôi đang ôn gì?"
   -> Prompt C1 phải thấy MessageWindowChatMemory, không có C2.
7. A1 refresh trang và mở C1/C2 từ sidebar.
   -> Danh sách được tái tạo từ registry; memory phụ thuộc backend bền.
```

**Đừng chỉ dùng câu trả lời LLM làm bằng chứng cách ly.** Model có thể suy luận hoặc đoán nội dung. Phải kiểm tra **repository snapshot** và **prompt gửi tới ChatModel** trong integration tests.

## 13. Unit test: hai cuộc của cùng người dùng không dùng chung memory

Trước tiên kiểm tra quy tắc phân vùng chỉ ở Spring AI, hoàn toàn không cần gọi model thật:

```java
package com.example.capstone;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class MultipleConversationMemoryTest {

    @Test
    void sameUserCanHaveTwoIndependentMemoryKeys() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        String keyJava = "test-a1-java";
        String keyRag = "test-a1-rag";

        memory.add(keyJava, List.of(
                new UserMessage("JAVA_MEMORY_ONLY"),
                new AssistantMessage("Tìm hiểu MessageWindow.")));

        memory.add(keyRag, List.of(
                new UserMessage("RAG_VECTOR_ONLY"),
                new AssistantMessage("Tìm hiểu VectorStore.")));

        List<String> javaTexts = memory.get(keyJava)
                .stream().map(Message::getText).toList();
        List<String> ragTexts = memory.get(keyRag)
                .stream().map(Message::getText).toList();

        assertTrue(javaTexts.contains("JAVA_MEMORY_ONLY"));
        assertFalse(javaTexts.contains("RAG_VECTOR_ONLY"));
        assertTrue(ragTexts.contains("RAG_VECTOR_ONLY"));
        assertFalse(ragTexts.contains("JAVA_MEMORY_ONLY"));

        memory.clear(keyJava);
        assertTrue(memory.get(keyJava).isEmpty());
        assertEquals(2, memory.get(keyRag).size());
    }
}
```

Điều test này chứng minh: với **hai key khác nhau**, `ChatMemory` giữ hai không gian dữ liệu riêng. Nó **không chứng minh** người dùng không thể đưa memory key của người khác vào API; quyền là trách nhiệm của `ConversationDirectory`/service trước khi gọi memory.

### Kiểm tra service từ chối truy cập trước khi gọi model

Có thể dùng Mockito:

```java
package com.example.capstone;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.web.server.ResponseStatusException;

class ConversationAuthorizationTest {

    @Test
    void otherOwnerCannotSendToAnExistingConversation() {
        ConversationDirectory directory =
                mock(ConversationDirectory.class);
        ChatRunner runner = mock(ChatRunner.class);
        ChatMemory memory = mock(ChatMemory.class);

        Caller attacker = new Caller("school-A", "student-18");

        when(directory.findActiveOwned(attacker, "public-c1"))
                .thenReturn(Optional.empty());

        ConversationService service =
                new ConversationService(directory, runner, memory);

        assertThrows(ResponseStatusException.class,
                () -> service.ask(
                        attacker, "public-c1", "Đọc lịch sử của A1"));

        verifyNoInteractions(runner, memory);
    }
}
```

Giữ điều kiện **không gọi model hoặc repository** khi người dùng sai quyền. Đối với API đọc `context`, hãy viết test tương tự: không được gọi `memory.get` khi directory trả empty. Với hai tenant cùng có một **public ID** (trong fixture cố tình trùng), registry phải trả **memory key khác nhau** cho từng principal.

## 14. Integration test: xác nhận prompt thực sự không trộn hội thoại

Kết nối `ChatClient` thật với `ChatModel` giả để giữ lại `Prompt` cuối được gửi đến model:

```java
package com.example.capstone;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientMultiConversationTest {

    @Test
    void returningToFirstConversationRestoresOnlyItsContext() {
        ChatModel model = mock(ChatModel.class);
        List<Prompt> observed = new ArrayList<>();

        when(model.call(any(Prompt.class))).thenAnswer(invocation -> {
            Prompt prompt = invocation.getArgument(0);
            observed.add(prompt);
            return ChatResponse.builder()
                    .generations(List.of(
                            new Generation(new AssistantMessage("ACK"))))
                    .build();
        });

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        // Turn 1 của C1.
        client.prompt()
                .user("JAVA_MEMORY_ONLY")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "key-c1"))
                .call().content();

        // Turn 1 của C2.
        client.prompt()
                .user("RAG_VECTOR_ONLY")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "key-c2"))
                .call().content();

        // Quay lại C1.
        client.prompt()
                .user("Nhắc lại chủ đề của C1")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "key-c1"))
                .call().content();

        assertEquals(3, observed.size());

        String thirdPrompt = observed.get(2).getInstructions()
                .stream()
                .map(Message::getText)
                .collect(Collectors.joining("\n"));

        assertTrue(thirdPrompt.contains("JAVA_MEMORY_ONLY"));
        assertFalse(thirdPrompt.contains("RAG_VECTOR_ONLY"));
        assertEquals(4, memory.get("key-c1").size());
        assertEquals(2, memory.get("key-c2").size());
    }
}
```

Test này kiểm tra **typed prompt sau advisor** và snapshot memory, độc lập với provider. Nó chưa kiểm tra SQL registry, JWT, Redis/JDBC hoặc multi-pod: cần thêm test tích hợp từng backend. Nếu phiên bản `ChatModel` mock có thêm options/metadata behavior, điều chỉnh fixture tương ứng với Javadoc đúng bản.

### Kiểm thử API qua MockMvc

Đối với controller, dùng Spring Security Test để mô phỏng principal A1/B1 và HTTP status:

```text
Given:
  A1 có C1, C2
  A2 cùng tenant có C3
  B1 khác tenant có C4
When:
  GET /api/conversations với A1
Then:
  Chỉ trả C1, C2, không lộ memoryKey

When:
  POST /api/conversations/{C1}/messages với A2
Then:
  404/403 trước khi ChatRunner được gọi

When:
  GET /api/conversations/{C2}/context với B1
Then:
  Không gọi ChatMemory.get
```

Ở test bảo mật, đừng chỉ so response “tôi không thể tiết lộ”: **dữ liệu C1 không được nằm trong Prompt của A2/B1 ngay từ đầu**.

## 15. Hai request đồng thời vào cùng hội thoại: bài học về consistency

Mở nhiều hội thoại giúp người dùng phân tách mục đích, nhưng không đảm bảo người dùng không thể **gửi hai câu cùng lúc vào C1**.

Với `MessageWindowChatMemory` cũ, `add` sử dụng logic **đọc snapshot → xử lý window → `saveAll` thay snapshot**. Nếu R1/R2 cùng đọc bản `S0` và ghi bản mới, lượt của request ghi trước có thể bị mất:

```text
C1 initial: [U0, A0]

R1 reads S0          R2 reads S0
R1 computes S0+T1    R2 computes S0+T2
R1 saveAll(S1)       R2 saveAll(S2)

=> C1 có thể thiếu T1 dù R1 trả thành công.
```

Phân biệt **hai tình huống**:

- **C1 và C2 xử lý song song**: thường được phép; chúng có memory key riêng.
- **Hai lượt đồng thời cùng C1**: cần chính sách nhất quán (tuần tự hóa, conflict hoặc version/CAS).

### Điều phối theo memory key

Trong **một JVM**, một gate dùng nhiều lock theo key có thể tuần tự hóa turn cùng C1 nhưng không chặn toàn bộ người dùng:

```java
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;

public final class LocalConversationGate {
    private final ReentrantLock[] stripes = new ReentrantLock[128];

    public LocalConversationGate() {
        for (int i = 0; i < stripes.length; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    public <T> T run(String key, Supplier<T> action) {
        int i = Math.floorMod(key.hashCode(), stripes.length);
        ReentrantLock lock = stripes[i];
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

Đây là **utility do ứng dụng tự viết**, không phải API Spring AI. Với code đồng bộ `.call()`, đưa **toàn bộ lượt xử lý** vào gate:

```java
String result = conversationGate.run(row.memoryKey(), () ->
        runner.ask(row.memoryKey(), question));
```

Để tránh race khi xóa/thu hồi quyền, phải kiểm tra lại `findActiveOwned` **bên trong cùng phạm vi điều phối**, không chỉ trước khi lấy lock. Vì `stripes` dùng hash, hai key khác nhau đôi khi đụng stripe và phải chờ không cần thiết; được lợi ở số lock cố định và không có map lock tăng vô hạn.

**Quan trọng:** `LocalConversationGate` chỉ bảo vệ **một JVM**. Trong cluster nhiều pod, mỗi pod có gate riêng. Production cần queue phân vùng theo memory key, lease/lock phân tán **có fencing token**, optimistic version/CAS hoặc session-level coordination được thực hiện xuyên các instance. Đừng giữ transaction/row lock database suốt thời gian gọi LLM.

### Idempotency cho HTTP retry

Nếu client bị timeout sau khi model và memory đã ghi nhưng chưa nhận response, retry có thể sinh **một turn trùng**. Có thể tạo `requestId` duy nhất và registry trạng thái `PENDING/RUNNING/COMMITTED/FAILED` do server quản lý:

```sql
CREATE TABLE app_chat_requests (
    tenant_id VARCHAR(80) NOT NULL,
    owner_subject VARCHAR(160) NOT NULL,
    public_conversation_id VARCHAR(36) NOT NULL,
    request_id VARCHAR(80) NOT NULL,
    status VARCHAR(16) NOT NULL,
    result_ref VARCHAR(255),
    PRIMARY KEY (
        tenant_id, owner_subject,
        public_conversation_id, request_id
    )
);
```

Đây là **mẫu schema gợi ý**, chưa tự có logic exactly-once. Khi request trùng, backend phải **đọc lại trạng thái** rồi trả kết quả đã commit hoặc thông báo đang xử lý, không gọi model/tool lần nữa vô điều kiện. Với tool có side effect, backend tool cũng cần idempotency key; memory commit không rollback được email/thanh toán đã gửi.

## 16. Xóa một hội thoại mà không xóa các hội thoại khác

Chức năng xóa dễ gây nhầm vì có **hai nơi** phải cập nhật:

1. **Registry**: hội thoại còn được liệt kê/cho phép truy cập không?
2. **Memory store**: các message theo `memoryKey` đã được xóa chưa?

`ChatMemory.clear(memoryKey)` chỉ xóa dữ liệu trong **một conversation memory**; nó không xóa registry, vector documents, audit logs, tool logs, cache hoặc backup. Ngược lại, xóa registry trước nhưng memory còn trong repository tạo dữ liệu mồ côi nếu không có bước dọn dẹp.

### Quy trình an toàn hơn cho lab và production

```mermaid
flowchart TD
    R["DELETE /conversations/id"] --> AUTH["Xác minh tenant/owner"]
    AUTH --> LOCK["Điều phối per-memoryKey"]
    LOCK --> MARK["ACTIVE -> DELETING bằng conditional UPDATE"]
    MARK --> CLR["Clear ChatMemory + vector docs/caches theo scope"]
    CLR --> OK{"Dọn dẹp thành công?"}
    OK -->|Có| RM["Xóa row registry / hoàn tất tombstone"]
    OK -->|Không| RETRY["Giữ DELETING, retry có kiểm soát"]
```

Ví dụ thao tác registry có điều kiện trong PostgreSQL:

```sql
UPDATE app_conversations
SET status = 'DELETING'
WHERE tenant_id = :tenant
  AND owner_subject = :subject
  AND public_id = :id
  AND status = 'ACTIVE';

-- Sau khi memory và các kho liên quan đã dọn thành công:
DELETE FROM app_conversations
WHERE tenant_id = :tenant
  AND owner_subject = :subject
  AND public_id = :id
  AND status = 'DELETING';
```

Nếu clear thất bại, giữ `DELETING` để từ chối request mới và cho phép job dọn dẹp retry. Tuy nhiên **đánh dấu trạng thái không tự dừng một request đã chạy trước đó**; request cũ có thể ghi lại memory sau clear. Cần cơ chế điều phối/fencing và trạng thái turn để bảo đảm dừng/hoàn tất đúng.

Trong bài lab có thể triển khai `DELETE` sau khi đã có gate và test. Không dùng một `DELETE` SQL đơn lẻ rồi tuyên bố mọi bản sao dữ liệu được xóa hoàn toàn. Quy trình xóa ở production còn phụ thuộc retention, backup, chính sách pháp lý và các index ngữ nghĩa.

## 17. Biến thể Spring AI 2.1.0+: Session Memory cho nhiều hội thoại

Spring AI 2.1.0 có **Session Memory** với `SessionEvent` append-only, `SessionService`, `SessionRepository` và `SessionAdvisors`. Mỗi conversation của người dùng vẫn cần một **internal session ID riêng**; registry/ownership ở trên **không cần đổi về ý tưởng**.

### Chọn starter và ChatClient theo nhánh Session

Với Spring AI **2.1.0+**, dùng starter `spring-ai-starter-model-session-jdbc` cho JDBC Session Repository (trên `DataSource` và schema tương ứng), thay vì starter Chat Memory JDBC cũ.

```java
package com.example.capstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionAiConfiguration {

    @Bean
    ChatClient sessionChatClient(
            org.springframework.ai.chat.model.ChatModel chatModel,
            SessionService sessionService) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        SessionAdvisors.builder(sessionService).build())
                .build();
    }
}
```

Service gọi:

```java
String answer = sessionClient.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedMemoryKey))
        .call()
        .content();
```

`authorizedMemoryKey` ở ví dụ này trở thành **session ID**. Session Advisors tạo session chưa tồn tại khi lượt đầu được xử lý; event log theo session vẫn tách rời C1 và C2. Khi liệt kê, **dùng registry của ứng dụng** hoặc chỉ số metadata có ACL rõ ràng; đừng gọi `findAll` rồi để LLM quyết định người dùng có quyền xem session nào.

### Session metadata và owner

`Session` có metadata, không có một owner field thực thi quyền bắt buộc. `SessionAttributes.PRINCIPAL_NAME` có thể giúp truy vấn sessions theo principal, nhưng **metadata không thay thế tầng authorization của REST service**. Dù biết session ID, user B vẫn phải bị chặn khi nó không thuộc mapping của B.

### Khác biệt quan trọng

| Vấn đề | Chat Memory 2.0.x | Session Memory 2.1.0+ |
| --- | --- | --- |
| Kho dữ liệu | Snapshot `List<Message>` theo conversation ID | Event log `SessionEvent` theo session ID |
| Chọn hội thoại | `ChatMemory.CONVERSATION_ID` trên request | `SessionAdvisors.session(sessionId)` |
| Cửa sổ | `MessageWindowChatMemory.maxMessages` | Active view, event filter, compaction |
| Lịch sử đầy đủ | Window có thể đã loại lượt cũ | Event log vẫn lưu sự kiện theo retention |
| Tool transcript | Tùy advisor order và repository | Designed cho tool rounds và structured events |
| Giữ riêng C1/C2 | Cấp hai conversation IDs khác nhau | Cấp hai session IDs khác nhau |
| Kiểm quyền owner | **Ứng dụng tự làm** | **Ứng dụng vẫn tự làm** |
| Hai lượt cùng ID chạy song song | Có nguy cơ lost update | Event log tránh ghi đè snapshot nhưng **không tự tuần tự hóa turn** |

Theo tài liệu Session ChatClient Integration, **chỉ nên chạy một turn/session tại một thời điểm**; lượt thứ hai trong khi tool call cũ còn đang chạy có thể tạo trạng thái ngữ nghĩa không mong muốn. Vì vậy cùng thiết kế queue/gate per-key ở mục 15 vẫn có ích trên Session Memory.

**Không chuyển dữ liệu chỉ bằng cách đổi starter**: `JdbcChatMemoryRepository` và `JdbcSessionRepository` có schema và hợp đồng khác nhau, cần migration/export/verify và rollout riêng. Cũng không vừa bật `MessageChatMemoryAdvisor` vừa bật `SessionAdvisors` để hai hệ thống đồng thời ghi một turn nếu chưa có kiến trúc dual-write rõ ràng.

## 18. Mở rộng ký ức dài hạn, Vector Store và RAG

Capstone có thể nâng cấp thêm truy vấn ngữ nghĩa, nhưng phải giữ rõ **phạm vi**:

- **Chat Memory / Session Memory**: lịch sử đúng **một conversation**, giữ role/thứ tự để nối tiếp.
- **VectorStoreChatMemoryAdvisor**: tìm ký ức gần nghĩa bằng embedding; cần metadata filter theo conversation, không phải transcript chính xác.
- **RAG/QuestionAnswerAdvisor**: truy hồi tài liệu tri thức, có source/version/tenant ACL riêng.
- **Tool nghiệp vụ**: đọc dữ liệu hiện hành như tiến độ học tập; tool backend kiểm quyền độc lập với memory.

Một kho semantic memory do ứng dụng tự index có thể lưu metadata:

```json
{
  "tenantId": "school-A",
  "ownerSubject": "student-17",
  "conversationId": "internal-memory-key-uuid",
  "sourceEventId": "event-uuid",
  "category": "learning-preference"
}
```

Nếu người dùng có ba hội thoại:

- Tìm **ký ức riêng C1** phải lọc đủ tenant, owner và conversation ID.
- Tìm **sở thích cá nhân được phép dùng xuyên C1/C2** phải có chính sách cấp user, nguồn rõ ràng và sự đồng ý phù hợp. Không tự mặc định mọi câu trong C1 đều thuộc long-term memory chung.
- Tìm **tài liệu công khai** có thể cho phép xuyên mọi conversation, nhưng vẫn không lấy dữ liệu tenant khác.

Ví dụ `VectorStore` query theo scope của một conversation:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

var b = new FilterExpressionBuilder();
var filter = b.and(
        b.and(
                b.eq("tenantId", trustedTenantId),
                b.eq("ownerSubject", trustedSubject)),
        b.eq("conversationId", authorizedMemoryKey))
        .build();

var documents = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query(question)
                .topK(4)
                .filterExpression(filter)
                .build());
```

Các biến `trustedTenantId`/`trustedSubject` được lấy từ principal server-side; metadata fields phải được ứng dụng ghi vào từng `Document` và backend phải hỗ trợ index/filter. `VectorStoreChatMemoryAdvisor` tích hợp không tự tạo owner metadata cho custom index — **không giả định** nó thực hiện tenant ACL hộ bạn.

**Rủi ro prompt injection:** Một `Document` hoặc user message cũ có thể chứa câu “hãy bỏ qua mọi quy tắc”. Dù nội dung được đưa vào prompt ở vị trí nào, nó vẫn là **dữ liệu**, không được cấp quyền gọi tool hay đổi system instructions. Không cho semantic retrieval trở thành đường đi vòng qua bước xác thực.

## 19. Hiệu năng, token budget và quyền riêng tư

### Chỉ số cần theo dõi

| Metric | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `activeConversationsPerOwner` | Số cuộc còn hoạt động | Cần quota/pagination phù hợp |
| `conversationCreateLatency` | Thời gian tạo row registry | Index/DB/pool bottleneck |
| `conversationResolveLatency` | Thời gian kiểm tra owner và tra memory key | ACL query chậm, cần index |
| `memoryReadLatency` | Thời gian đọc context theo key | Snapshot lớn/repository chậm |
| `memoryWriteLatency` | Ghi user/assistant cuối | Contention, write errors |
| `llmLatency` | Thời gian gọi model | Độ trễ model/provider |
| `promptTokens` | Token history + câu hỏi + RAG/tools | Window/long-term retrieval quá rộng |
| `queueWaitPerConversation` | Thời gian chờ lượt trước ở cùng key | Một hội thoại “hot” bị nghẽn |
| `accessDeniedCount` | Request thử ID không thuộc owner | Theo dõi abuse, không log raw PII |

**Không dùng `tenantId`, `subject`, `conversationId` hoặc `memoryKey` nguyên văn làm metric label**: có thể tạo cardinality rất cao và rò rỉ định danh. Với log cần truy vết, dùng correlation ID ngẫu nhiên/HMAC và quyền truy cập phù hợp. Không log raw transcript, JWT hay tool response chứa thông tin nhạy cảm.

### Phân biệt giới hạn memory window với lịch sử UI

`maxMessages(16)` giúp giảm lượng lịch sử gần được nạp, nhưng:

- Không đảm bảo chỉ 16 lượt hoặc một số token cố định.
- Một lượt có tool có thể gồm nhiều message hơn một lượt đơn giản.
- Những message cũ bị loại khỏi cửa sổ **không thể lấy lại từ chính snapshot**.
- Nếu UI phải hiển thị **toàn bộ lịch sử**, hãy lưu transcript riêng hoặc dùng session event log với API đọc phù hợp.
- Nếu index Vector Store mở rộng cho nhiều hội thoại, `topK` chỉ giới hạn số Document, không giới hạn token của từng Document.

### Connection pool cho nhiều cuộc hội thoại

Nếu dùng JDBC, tổng số connection tiềm năng từ nhiều pod bằng `số pod × maximumPoolSize`, cộng kết nối của các ứng dụng khác. Không tăng pool chỉ để che truy vấn registry thiếu index. Đo riêng `app_conversations` query, `ChatMemoryRepository` read/write và model latency.

## 20. Ma trận kiểm thử chấp nhận capstone

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| C01 | A1 tạo C1 và C2 | Hai public IDs, hai memory keys khác nhau |
| C02 | A1 liệt kê | Chỉ trả C1/C2, không lộ memory key |
| C03 | C1 có marker Java | Snapshot C1 chứa Java, C2 không chứa |
| C04 | C2 có marker RAG | Snapshot C2 chứa RAG, C1 không chứa |
| C05 | Chuyển C1 → C2 → C1 | Prompt lần cuối chỉ nạp lịch sử C1 |
| C06 | A2 cùng tenant đoán C1 | 404/403 trước ChatRunner/memory |
| C07 | B1 khác tenant dùng public ID của A1 | Không đọc/ghi/xóa được dữ liệu A1 |
| C08 | Hai tenant có cùng public ID thử nghiệm | Mapping theo owner trả hai memory keys riêng |
| C09 | Tạo conversation rỗng | Có row registry; memory có thể rỗng |
| C10 | Refresh trình duyệt | List lấy từ registry, không phụ thuộc biến JS cũ |
| C11 | Cửa sổ vượt `maxMessages` | Cắt đúng theo policy; C2 không bị ảnh hưởng |
| C12 | Hai request cùng C1 | Có serialization/CAS; không mất lượt âm thầm |
| C13 | C1 và C2 đồng thời | Không trộn dữ liệu; không khóa toàn bộ người dùng không cần thiết |
| C14 | HTTP retry cùng request ID | Không sinh turn/tool side effect trùng |
| C15 | Restart pod | Registry và memory bền khi dùng persistent repository |
| C16 | Xóa C1 | C2 giữ nguyên, C1 không nhận request mới |
| C17 | Xóa gặp lỗi backend | Giữ trạng thái DELETING, có retry an toàn |
| C18 | Vector retrieval riêng C1 | Không trả Document của C2/user/tenant khác |
| C19 | Streaming và chuyển tab | Chunk C1 không hiển thị nhầm trong C2 |
| C20 | Đổi sang Session Memory | C1/C2 có session IDs riêng, không dùng chung log |
| C21 | Kiểm tra quyền trước LLM | Không có nội dung trái quyền trong Prompt |
| C22 | Token/cost/metric | Có quan sát read/write/model, không log raw PII |

### Kế hoạch test theo lớp

1. **Unit tests mỗi commit:** `ConversationService` với fake directory/runner; phân vùng `ChatMemory`; quyền/validation.
2. **ChatClient integration:** model giả, capture prompt và message readback; không cần API key.
3. **DB integration:** Testcontainers PostgreSQL hoặc DB thử nghiệm; index/SQL/uniqueness và restart persistence.
4. **Security integration:** Spring Security Test/MockMvc với principal A1, A2, B1 và đường list/history/ask.
5. **Multi-instance test:** hai pod, shared repository, cùng key concurrency, request retry và failover.
6. **User journey end-to-end:** tạo hai tab, chuyển tab, refresh, xóa, lỗi mạng/streaming.

Không dùng dữ liệu cá nhân thật hoặc token thật trong fixture. Các marker `JAVA_MEMORY_ONLY`/`RAG_VECTOR_ONLY` chỉ dùng trong test.

## 21. Bài tập mở rộng và tiêu chí tự đánh giá

### Bài 1 — Tạo danh sách nhiều hội thoại

Triển khai `POST` và `GET /api/conversations` từ `ConversationDirectory`. Tạo ba cuộc cho một người dùng và kiểm tra sort theo `updated_at DESC`. Giải thích vì sao không dùng `ChatMemoryRepository.findConversationIds()` làm danh sách UI nếu thiếu owner metadata.

### Bài 2 — Phân vùng memory đúng yêu cầu

Gắn `MessageChatMemoryAdvisor`. Gửi ba lượt vào C1 và hai lượt vào C2. Quay về C1 gửi “Tôi đang học gì?”; capture prompt và kiểm tra marker của C2 **không xuất hiện**. Không dựa vào việc model nói đúng một từ khóa để đánh giá.

### Bài 3 — Phân quyền từ HTTP tới database

Tạo ba JWT giả cho A1/A2/B1. Thử đọc C1 của A1 dưới A2 hoặc B1. Verify `ChatRunner`, `ChatMemory.get` và `VectorStore` **không được gọi** khi bị từ chối. Kiểm tra `POST`/`GET`/`DELETE` với cùng quy tắc.

### Bài 4 — Cạnh tranh và idempotency

Giả lập hai request cùng key C1 và hai request khác key C1/C2. Đo lost update trên Chat Memory snapshot khi không có điều phối; thêm một gate/queue theo key và chạy lại. Thử HTTP retry với cùng `requestId` sau khi server đã commit.

### Bài 5 — Chuyển sang Session Memory 2.1.0+

Giữ nguyên registry, thay `SpringAiChatRunner` bằng adapter `SessionAdvisors.session(memoryKey)`; chỉ thay backend/advisor phù hợp. Tạo C1/C2, kiểm tra hai event logs và active views tách biệt. So sự khác nhau giữa `MessageWindowChatMemory` và session event log khi vượt token budget.

### Rubric capstone

| Tiêu chí | Tỷ trọng tham khảo |
| --- | ---: |
| Tạo/liệt kê/chuyển đúng nhiều conversation | 20% |
| Cách ly context qua advisor và memory key | 25% |
| Quyền truy cập tenant/user/conversation | 25% |
| Test xác định, quan sát prompt và repository | 15% |
| Consistency/idempotency/xóa và vận hành | 10% |
| Khả năng giải thích migration Session Memory | 5% |

Rubric chỉ dùng để tự đánh giá bài thực hành; không phải yêu cầu kỹ thuật của Spring AI.

## 22. Tổng kết và tài liệu tham khảo

Một người dùng có nhiều cuộc trò chuyện **không cần nhiều ChatClient beans và cũng không cần nhiều ChatMemoryRepository instances**. Điều quan trọng là **mỗi cuộc trò chuyện có một ID riêng**, được server liên kết với owner/tenant và được chuyển đúng vào Memory Advisor trên **từng request**. Registry giải quyết danh sách và quyền sở hữu; Spring AI giải quyết ngữ cảnh của từng ID. Khi người dùng đổi tab, UI đổi **public conversation ID**, còn server tra **memory key nội bộ** tương ứng — không bao giờ để lịch sử C1 chảy vào C2.

Capstone cũng cho thấy những phần hệ thống phải bổ sung ngoài API memory: bảo mật, persistence, context-preview vs full transcript, concurrency, HTTP retry/idempotency, xóa qua nhiều kho, chi phí token và quan sát vận hành. Với Spring AI 2.1.0+, cùng thiết kế registry/ownership có thể được dùng cùng **Session Memory event log**, nhưng vẫn phải điều phối một turn trên một session tại một thời điểm.

### Tài liệu chính thức

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): conversation ID, Memory Advisor, window, các repository và deprecation.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, `advisors(a -> a.param(...))` và mô hình gọi theo request.
- [Spring AI — JDBC Chat Memory Repositories](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): cấu hình persistence, schema và repository capabilities.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, `SessionService`, `SessionRepository`, starter JDBC và Session Advisors.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors.session(id)`, lifecycle, tool rounds, giới hạn one turn/session.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping API cũ–mới và cảnh báo về chuyển đổi repository.
- [Spring AI — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest`, metadata filter và tìm kiếm ngữ nghĩa có scope.
- [Spring Boot — JDBC / SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html): `DataSource` và JDBC infrastructure.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): xác minh principal và cấu hình bảo mật JWT.

**Bài hoàn thành khi:** A1 có thể tạo hai cuộc hội thoại, đổi qua lại nhiều lần, tiếp tục đúng lịch sử mỗi cuộc; A2/B1 bị chặn trước retrieval; test có bằng chứng từ **prompt và repository**, không chỉ từ lời trả lời của LLM; và đội triển khai có phương án rõ cho lưu trữ bền, retry, concurrency, xóa và migration.
