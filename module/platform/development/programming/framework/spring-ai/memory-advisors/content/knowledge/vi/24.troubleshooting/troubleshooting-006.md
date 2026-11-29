# Sai thứ tự thông điệp hoặc lỗi schema và dialect JDBC

Một ứng dụng dùng `MessageChatMemoryAdvisor` có thể gặp hai lỗi dễ nhầm với lỗi mô hình: **trợ lý dường như đọc sai thứ tự hội thoại**, hoặc **mọi lời gọi bắt đầu lỗi sau khi đổi database/nâng Spring AI**. Người dùng thấy một câu trả lời vô lý; kỹ sư lại thấy trong log các thông báo như *column sequence_id does not exist*, *table not found*, *bad SQL grammar* hay *unsupported database*. Cách xử lý đúng không phải lập tức đổi prompt, tăng `maxMessages` hoặc xóa sạch bảng.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chúng ta học cách giữ ngữ cảnh với `ChatMemory`, `ChatMemoryRepository`, các Advisor gắn `ChatClient`, cửa sổ thông điệp, bộ nhớ ngữ nghĩa bằng `VectorStore`, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán. Bài thuộc chương **Chẩn đoán lỗi**, tập trung vào **sai thứ tự thông điệp hoặc lỗi schema và dialect JDBC**: cách cô lập nguyên nhân, đọc evidence từ repository và database, kiểm tra migration `sequence_id`, khớp driver/dialect/schema, khôi phục an toàn và ngăn lỗi tái diễn bằng Testcontainers.

**Sau bài này**, bạn sẽ biết:

- Phân biệt sai thứ tự **lưu trong DB**, sai thứ tự **trả về từ repository**, sự khác nhau do **window/Advisor**, và việc **model diễn giải sai lịch sử**.
- Chẩn đoán sự thay đổi từ `timestamp` sang `sequence_id` của JDBC Chat Memory từ Spring AI 2.0.
- Kiểm tra chính xác `DataSource`, schema, dialect, script `schema-@@platform@@.sql`, quyền database và migration version.
- Dùng truy vấn SQL **chỉ đọc** để quan sát dữ liệu trước khi thay đổi hoặc xóa bất cứ thứ gì.
- Xử lý các lỗi thường gặp của PostgreSQL, MySQL/MariaDB, SQL Server và những khác biệt hỗ trợ ở Session Memory 2.1.
- Thiết kế test thứ tự, schema migration, restart ứng dụng và concurrency có thể tái lập.
- Phân loại tình huống lỗi kỹ thuật với dữ liệu đã bị ghi sai, tránh làm rò hay mất lịch sử người dùng.

> **Phạm vi phiên bản:** Bài tham chiếu Spring AI **2.1.0** và [Upgrade Notes chính thức](https://docs.spring.io/spring-ai/reference/upgrade-notes.html). Từ 2.1.0, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` đã **deprecated**, dự kiến gỡ ở 3.0.0; hướng mới là **Session Memory** với `JdbcSessionRepository`. `VectorStoreChatMemoryAdvisor` không thuộc nhóm deprecated. Bài vẫn hướng dẫn JDBC Chat Memory vì đây là nơi thường gặp lỗi cột `sequence_id` khi nâng cấp. **Không chạy SQL sửa schema trên production chỉ dựa vào đoạn ví dụ**: sao lưu, kiểm tra bản schema, review migration và chạy trên staging trước.

## 1. Bản đồ nguyên nhân: sai thứ tự chưa chắc do SQL

Một cuộc trò chuyện có thể đi qua nhiều lớp:

```mermaid
flowchart TD
    U["HTTP / UI với conversationId"] --> C["ChatClient + MessageChatMemoryAdvisor"]
    C --> W["MessageWindowChatMemory"]
    W --> R["JdbcChatMemoryRepository"]
    R --> D[("SPRING_AI_CHAT_MEMORY\nDataSource + SQL dialect")]
    C --> P["Prompt đưa tới ChatModel"]
    P --> L["LLM"]
    L --> O["Output / streaming UI"]
    X["Tool loop / retry / concurrent requests"] -.-> C
    X -.-> R
    T["schema migration / driver / permissions"] -.-> D
```

Nếu thông điệp “B” đứng trước “A” trong UI, có ít nhất năm khả năng:

1. **UI stream bị trộn:** hai request có thể phát chunk vào cùng một message bubble hoặc renderer sắp sai.
2. **Sai `conversationId`:** request đọc nhầm cuộc chat khác; ID không phải bằng chứng quyền sở hữu.
3. **Window/Advisor đã chọn lại ngữ cảnh:** `MessageWindowChatMemory` loại lượt cũ hoặc `MessageChatMemoryAdvisor` ghép system/current user khác với dự đoán.
4. **Repository/DB trả sai thứ tự:** cột `sequence_id`, query `ORDER BY`, migration hoặc dữ liệu bị ghi chồng có vấn đề.
5. **LLM hiểu nhầm:** thứ tự prompt đúng nhưng model diễn giải logic hội thoại không chính xác.

**Nguyên tắc chẩn đoán:** tìm **lớp đầu tiên** mà thứ tự không còn đúng. Đừng thay model, sửa dữ liệu và tăng window cùng lúc; khi đó sẽ không biết thay đổi nào giải quyết vấn đề.

### Thang kiểm tra từ dưới lên

| Bằng chứng | Cách kiểm tra | Có thể kết luận |
| --- | --- | --- |
| SQL trong DB | Truy vấn theo `conversation_id`, `ORDER BY sequence_id`. | Thứ tự các hàng mà database đang giữ. |
| Repository | `findByConversationId(id)`. | Thứ tự và nội dung sau deserialize của adapter. |
| ChatMemory | `chatMemory.get(id)`. | Cửa sổ thông điệp thực sự được memory cung cấp. |
| Prompt | Spy/fake `ChatModel` ghi các `Message` gửi vào model. | Advisor đã ghép history/current request thế nào. |
| Output | `ChatResponse`, HTTP stream, frontend. | Model/UI đã hiển thị gì, **không** tự chứng minh thứ tự DB. |

Nếu DB đúng nhưng `chatMemory.get` thiếu câu đầu tiên, vấn đề có thể là **window eviction hợp lệ**, không phải SQL. Nếu prompt đúng nhưng model trả lời sai, cần đánh giá model và prompt design riêng.

## 2. Thay đổi nền tảng: sequence_id thay cho timestamp

**JDBC Chat Memory từ Spring AI 2.0** sử dụng cột `sequence_id` để xác định **vị trí thông điệp trong một conversation**. Trước đó, sắp xếp thường dựa vào `timestamp`. Nhưng độ chính xác timestamp không giống nhau giữa các hệ quản trị — trên MySQL/MariaDB, cấu hình `TIMESTAMP` mặc định có thể chỉ chính xác đến **một giây**. Hai message được ghi trong cùng giây có timestamp bằng nhau, nên thứ tự khi chỉ `ORDER BY timestamp` **không được bảo đảm**.

Ví dụ:

```text
conversation_id = C1

Message | timestamp              | sequence_id
--------+------------------------+------------
U1      | 2026-11-28 08:00:01    | 0
A1      | 2026-11-28 08:00:01    | 1
U2      | 2026-11-28 08:00:01    | 2
A2      | 2026-11-28 08:00:02    | 3
```

`timestamp` phù hợp khi muốn **hiển thị lúc message được tạo**; `sequence_id` phù hợp để **đưa message cho LLM đúng thứ tự**. Một chỉ số thời gian không mặc nhiên là một thứ tự tổng đầy đủ.

Theo docs Spring AI, `JdbcChatMemoryRepository` đọc **oldest → newest**, dựa trên `sequence_id`. Cột `timestamp` vẫn tồn tại và được đưa vào metadata của message dưới khóa `JdbcChatMemoryRepository.CONVERSATION_TS` kiểu `Instant`.

### Tác động quan trọng khi nâng từ Spring AI 1.x

- Bảng `SPRING_AI_CHAT_MEMORY` cũ **thiếu `sequence_id`**: SQL mới có thể báo *column not found* hoặc *invalid column name*.
- Có cột nhưng chưa **backfill**: bản ghi cũ có `NULL` ở `sequence_id` hoặc không sắp xếp đúng.
- Backfill theo timestamp khi có tie: **không thể khôi phục chắc chắn thứ tự gốc** chỉ dựa vào những timestamp giống nhau; cần nguồn thứ tự đáng tin khác nếu có.
- Chưa có index `SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX`: truy vấn vẫn có thể đúng nhưng chậm, tùy SQL và kích thước bảng.
- Sau khi đọc lại, message có thêm metadata `CONVERSATION_TS`: test dùng `Message.equals` để so với object vừa tạo có thể fail dù text và role đúng.

Đừng sửa bằng cách “sort mọi message theo timestamp ở tầng Java”. Cách đó có thể **phá** thứ tự `sequence_id` vốn đã đúng.

## 3. Checklist 60 giây trước khi đụng database

Khi gặp lỗi trong runtime, ghi nhận **thông tin kỹ thuật tối thiểu**:

1. **Spring AI BOM/version**: 1.x, 2.0.x hay 2.1.x? Có module repository cũ còn nằm trong classpath không?
2. **Backend và JDBC URL** (che password/host nhạy cảm): PostgreSQL, MySQL/MariaDB, SQL Server, HSQLDB, Oracle hay khác?
3. **Repository bean thực tế**: `JdbcChatMemoryRepository` hay `InMemoryChatMemoryRepository`? Có nhiều `DataSource` hay bean override không?
4. **Conversation scope**: ID nào được server **xác thực quyền sở hữu**; có hai request đang dùng cùng ID không?
5. **Loại lỗi**: startup schema, câu SQL khi đọc, câu SQL khi ghi, hoặc chỉ là câu trả lời model “không nhớ”?
6. **Khác biệt môi trường**: local H2 pass nhưng production PostgreSQL/MySQL fail? Đã chạy Flyway/Liquibase ở DB này chưa?
7. **Message count và thứ tự theo ba lớp**: DB → `ChatMemoryRepository` → `ChatMemory`.
8. **Chuỗi nguyên nhân exception**: root `SQLException`, SQLState/vender error code, không chỉ dòng `BadSqlGrammarException` bên ngoài.
9. **Schema version**: có `sequence_id`, index và các cột từ bản Spring AI đang dùng không?
10. **Trạng thái an toàn**: có backup/snapshot trước khi cân nhắc backfill hoặc đổi migration không?

Các thông tin trên có thể được lưu thành **incident metadata đã khử nhạy cảm**; không đổ toàn bộ prompt, lịch sử người dùng, mật khẩu JDBC hoặc document RAG vào log.

## 4. Ma trận triệu chứng → nguyên nhân → cách kiểm chứng

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra đầu tiên |
| --- | --- | --- |
| `column "sequence_id" does not exist` | App mới đọc schema 1.x. | `information_schema.columns`; migration history. |
| `relation "spring_ai_chat_memory" does not exist` | Chưa init bảng, kết nối sai DB/schema hoặc sai `search_path`. | `current_database/current_schema`, bảng và migrations. |
| `Table '...SPRING_AI_CHAT_MEMORY' doesn't exist` (MySQL) | Sai database, quyền, schema init mặc định `embedded`. | `SELECT DATABASE()`, `information_schema.tables`. |
| `invalid object name` (SQL Server) | Sai default schema/database hoặc table không tồn tại. | `DB_NAME()`, `SCHEMA_NAME()`, quyền và tên bảng. |
| `BadSqlGrammarException` | Dialect không khớp DB, cột thiếu, tên reserved/quote sai. | Root SQLException + SQL thực tế đã redact. |
| `Cannot determine dialect` / `IllegalStateException` | JDBC URL/metadata không nhận diện backend; DB chưa hỗ trợ. | `DatabaseMetaData`, driver, builder dialect. |
| `permission denied` | DB user thiếu `SELECT/INSERT/UPDATE/DELETE` hay quyền schema. | User, grants, role và schema; không dùng superuser để che lỗi. |
| `DuplicateKeyException` / conflict | Sequence trùng, race ghi đồng thời hoặc migration sai. | Query duplicate theo `conversation_id, sequence_id`; thread/attempt IDs. |
| Câu sau đứng trước câu trước | Sort theo timestamp/Java hoặc dữ liệu sequence lỗi. | SQL `ORDER BY sequence_id` và repository readback. |
| Lịch sử tự dưng mất câu cũ | `MessageWindowChatMemory` evict whole turn, TTL/clear, sai ID. | So repository trực tiếp với `memory.get`. |
| Tool response biến mất | JDBC ChatMemory cũ không hỗ trợ lưu tool calls/results. | Kiểm tra message type và bản API; cân nhắc Session Memory. |
| App restart mất memory | Dùng in-memory bean, kết nối DB khác hoặc schema bị reset. | Bean class, JDBC URL, container/schema lifecycle. |
| Hai lượt đồng thời bị đè | Tranh chấp read–modify–write cùng conversation. | Logs theo requestId và test race có barrier. |
| `Message.equals` fail sau round-trip | Metadata thêm `CONVERSATION_TS`. | So `type/text` và metadata cần thiết riêng. |

**Không lấy một exception class bên ngoài làm kết luận.** `BadSqlGrammarException` có thể bọc lỗi “missing column”, “wrong table”, hoặc SQL dành cho hệ quản trị khác. Root cause và thông tin DB mới giúp chọn hướng sửa.

## 5. Kiểm tra repository đang thực sự dùng

Nếu ứng dụng khởi động nhưng “quên” mọi thứ sau restart, có khả năng Spring AI đang dùng `InMemoryChatMemoryRepository`. Theo docs, Spring AI **tự cấu hình in-memory** nếu không có repository persistent khác.

### Java: kiểm tra loại bean trong môi trường kiểm thử

```java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.context.ApplicationContext;

public final class MemoryWiringProbe {

    public static void inspect(ApplicationContext context) {
        ChatMemoryRepository repository =
                context.getBean(ChatMemoryRepository.class);
        ChatMemory memory = context.getBean(ChatMemory.class);

        System.out.println("repositoryClass=" +
                repository.getClass().getName());
        System.out.println("memoryClass=" +
                memory.getClass().getName());
    }
}
```

Đoạn probe này chỉ nên chạy trong lab/debug có kiểm soát. Nếu có nhiều bean cùng interface, `getBean(...)` có thể ném `NoUniqueBeanDefinitionException`; hãy xem **bean name và qualifier** trong cấu hình ứng dụng. Class name tự nó không chứng minh kết nối đúng DB.

### Dependency cần có đối với JDBC Chat Memory cũ

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql' // Nếu DB là PostgreSQL
}
```

Nếu bạn chỉ có `spring-boot-starter-jdbc` nhưng không có JDBC Chat Memory starter hoặc chưa khai báo repository bean, đừng mặc nhiên nghĩ `ChatMemory` đã ghi xuống SQL. Nếu có cả starter JDBC và một bean in-memory tự định nghĩa, hãy kiểm tra auto-configuration/backoff và lựa chọn bean thực tế.

Một lưu ý nữa: legacy `ChatMemory` và mới `SessionService` dùng **bảng khác nhau**. Thêm `spring-ai-starter-model-session-jdbc` không tự di chuyển bản ghi cũ.

## 6. Cấu hình ba thuộc tính schema JDBC quan trọng

Spring AI JDBC Chat Memory cung cấp:

| Property | Vai trò | Giá trị mặc định theo docs 2.1 |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | Thời điểm chạy script khởi tạo. | `embedded`. |
| `spring.ai.chat.memory.repository.jdbc.schema` | Đường dẫn script schema. | `classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql`. |
| `spring.ai.chat.memory.repository.jdbc.platform` | Chọn tên platform thay cho placeholder `@@platform@@`. | Tự nhận diện. |

`initialize-schema` nhận:

- `embedded`: khởi tạo khi Spring nhận ra database **embedded**; **không** tự tạo bảng cho PostgreSQL production.
- `always`: chạy script khởi tạo trên startup — hữu ích cho **Testcontainers DB trống** hoặc development có kiểm soát; **không** dùng thay migration production.
- `never`: không chạy initializer của Spring AI; dùng khi schema do **Flyway/Liquibase/migration riêng** quản lý.

Ví dụ profile test với PostgreSQL Testcontainer mới:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/memory_lab
    username: memory_test
    password: ${MEMORY_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
```

**Lưu ý:** URL/password là **ví dụ cấu hình của một môi trường lab**, không phải URL từ Testcontainers; với Testcontainers hãy dùng `postgres.getJdbcUrl()` vì host port thay đổi theo từng lần chạy. Trong code nguồn, cấu hình password bằng secret manager/environment, không commit credential. Trong file Markdown này, ký hiệu `${MEMORY_DB_PASSWORD}` có ý nghĩa placeholder Spring Boot.

Với production có Flyway:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
  flyway:
    enabled: true
```

Điều này **không** tự tạo migration. Bạn phải đảm bảo Flyway đang chạy đúng schema và file SQL đã được review áp dụng trước khi repository thực hiện truy vấn.

### Hai initializer không phải một thứ

- `spring.ai.chat.memory.repository.jdbc.initialize-schema` điều khiển **Spring AI JDBC Chat Memory schema**.
- `spring.sql.init.mode` điều khiển **SQL initialization của Spring Boot**, thường cho `schema.sql`/`data.sql`.
- `spring.flyway.*` / `spring.liquibase.*` là các cơ chế migration khác.

Nếu bật đồng thời nhiều initializer trên cùng bảng, có thể gặp lỗi “relation already exists”, init sai thứ tự hoặc thay schema không nhất quán. Hãy chọn **một chủ sở hữu schema** cho production.

## 7. Kiểm tra database, schema và search_path trước khi nghi dialect

Một JDBC URL có thể trỏ đúng máy chủ nhưng **sai database/schema**. PostgreSQL có `search_path`; SQL Server có default schema; MySQL/MariaDB dùng database name trong URL.

### PostgreSQL: các câu SQL chỉ đọc

Chạy dưới **cùng DB user** và **cùng database URL** mà ứng dụng sử dụng; trên production tuân thủ quyền read-only:

```sql
-- 1) Đang kết nối vào đâu?
SELECT current_database() AS db_name,
       current_schema() AS current_schema,
       current_user AS db_user,
       current_setting('search_path') AS search_path;

-- 2) Tên bảng thực tế trong search path hiện tại?
SELECT to_regclass('spring_ai_chat_memory') AS memory_table;

-- 3) Bảng này nằm trong schema nào?
SELECT table_schema, table_name
FROM information_schema.tables
WHERE lower(table_name) = 'spring_ai_chat_memory'
ORDER BY table_schema;

-- 4) Kiểu dữ liệu và nullable columns trong bảng:
SELECT table_schema, table_name, column_name, data_type,
       is_nullable, ordinal_position
FROM information_schema.columns
WHERE lower(table_name) = 'spring_ai_chat_memory'
ORDER BY table_schema, ordinal_position;

-- 5) Index có thực sự tồn tại ở schema đang dùng?
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE lower(tablename) = 'spring_ai_chat_memory'
ORDER BY schemaname, indexname;
```

Các truy vấn trên **không sửa dữ liệu**, phù hợp bước khảo sát. Nếu bảng ở schema `app_memory` nhưng `search_path` chỉ có `public`, câu SQL `SELECT ... FROM SPRING_AI_CHAT_MEMORY` có thể lỗi dù bảng tồn tại.

### MySQL/MariaDB: các câu tương đương

```sql
SELECT DATABASE() AS selected_database, CURRENT_USER() AS db_user;

SELECT TABLE_SCHEMA, TABLE_NAME
FROM information_schema.tables
WHERE lower(TABLE_NAME) = 'spring_ai_chat_memory';

SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME,
       DATA_TYPE, IS_NULLABLE, ORDINAL_POSITION
FROM information_schema.columns
WHERE lower(TABLE_NAME) = 'spring_ai_chat_memory'
ORDER BY TABLE_SCHEMA, ORDINAL_POSITION;

SELECT TABLE_SCHEMA, TABLE_NAME, INDEX_NAME,
       COLUMN_NAME, SEQ_IN_INDEX, NON_UNIQUE
FROM information_schema.statistics
WHERE lower(TABLE_NAME) = 'spring_ai_chat_memory'
ORDER BY TABLE_SCHEMA, INDEX_NAME, SEQ_IN_INDEX;
```

MySQL/MariaDB có hành vi phân biệt hoa/thường của table name phụ thuộc OS và `lower_case_table_names`. Không áp nguyên cơ chế quoting của PostgreSQL sang MySQL; dùng metadata hiện có và script vendor tương ứng.

### SQL Server và Oracle

- SQL Server: kiểm tra `DB_NAME()`, `SCHEMA_NAME()`, `INFORMATION_SCHEMA.COLUMNS` hoặc catalog `sys.tables/sys.schemas`; đừng giả định default schema là `dbo` cho mọi user.
- Oracle: tên định danh không quote thường được chuẩn hóa chữ hoa; kiểm tra `USER_TABLES`/`ALL_TAB_COLUMNS` và quyền truy cập; số kiểu `NUMBER(19)` cho sequence cần khớp script của dialect.
- HSQLDB/H2: test local có thể khởi động được, nhưng không được dùng kết quả ở H2 để kết luận syntax và lock/sequence behavior giống PostgreSQL, MySQL hay Oracle.

**Không dùng quyền superuser để “sửa” một lỗi schema không rõ nguyên nhân.** Cần xác định schema đúng rồi cấp đặc quyền nhỏ nhất.

## 8. Kiểm tra dữ liệu và thứ tự bằng truy vấn chỉ đọc

Sau khi xác nhận cột `sequence_id` tồn tại, đọc **một conversation thử nghiệm đã có quyền**.

### PostgreSQL

```sql
-- Thay ID bằng ID giả/đã được cấp quyền; dùng bind parameter ở code Java.
SELECT conversation_id, sequence_id, "timestamp", type,
       LEFT(content, 80) AS content_preview
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'lab-conversation-001'
ORDER BY sequence_id ASC;
```

**Lưu ý schema/column:** tên cột cho loại message và nội dung (`type`, `content`) phải được xác nhận từ **schema script/version cụ thể** của ứng dụng trước khi chạy câu trên. Nếu schema đang dùng đặt khác, bắt đầu bằng `information_schema.columns`, không tự tạo column rồi cho rằng repository sai.

Để giảm rủi ro khi điều tra dữ liệu thật, **không SELECT nội dung plaintext**. Thay bằng chỉ role/sequence/timestamp/count hoặc dùng dữ liệu lab riêng. Ví dụ an toàn hơn:

```sql
SELECT conversation_id, sequence_id, "timestamp"
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'lab-conversation-001'
ORDER BY sequence_id ASC;
```

### Phát hiện sequence trùng, thiếu, không đều

```sql
-- Những sequence_id trùng trong cùng conversation.
SELECT conversation_id, sequence_id, COUNT(*) AS duplicates
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id, sequence_id
HAVING COUNT(*) > 1;

-- Có bản ghi chưa được backfill?
SELECT COUNT(*) AS missing_sequence
FROM SPRING_AI_CHAT_MEMORY
WHERE sequence_id IS NULL;

-- Xem MIN/MAX + số bản ghi để kiểm tra gaps (không tự sửa).
SELECT conversation_id,
       COUNT(*) AS rows_count,
       MIN(sequence_id) AS min_seq,
       MAX(sequence_id) AS max_seq
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id
ORDER BY rows_count DESC;
```

**Cẩn trọng:** một gap trong `sequence_id` **không tự chứng minh dữ liệu bị mất**, vì thuật toán repository có thể xây lại sequence khi `saveAll`/window eviction hoặc thay phiên bản. Hãy kiểm tra contract của implementation đang chạy và history nghiệp vụ trước khi suy ra mất dữ liệu.

### Nhận diện timestamp tie của schema cũ

```sql
SELECT conversation_id, "timestamp",
       COUNT(*) AS messages_at_same_time
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id, "timestamp"
HAVING COUNT(*) > 1
ORDER BY messages_at_same_time DESC;
```

Hai hàng timestamp bằng nhau **không phải lỗi nếu `sequence_id` đã xác định đúng thứ tự**. Chúng chỉ trở nên quan trọng khi migration/backfill thiếu nguồn thứ tự đáng tin.

## 9. So sánh SQL với ChatMemoryRepository và ChatMemory

Nếu SQL đúng nhưng lịch sử trả về bị đổi, hãy cô lập adapter và policy memory.

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class MemoryOrderProbe {

    private final ChatMemoryRepository repository;
    private final ChatMemory memory;

    public MemoryOrderProbe(ChatMemoryRepository repository, ChatMemory memory) {
        this.repository = repository;
        this.memory = memory;
    }

    public void inspectAuthorizedConversation(String authorizedId) {
        // Chỉ dùng ID của cuộc trò chuyện test hoặc đã check owner.
        List<Message> fromRepository =
                repository.findByConversationId(authorizedId);
        List<Message> fromMemory = memory.get(authorizedId);

        System.out.println("repository.count=" + fromRepository.size());
        System.out.println("memory.count=" + fromMemory.size());

        for (int i = 0; i < fromMemory.size(); i++) {
            Message m = fromMemory.get(i);
            // Không in raw m.getText() hoặc m.getMetadata() ở production.
            System.out.println("memory[" + i + "].type=" +
                    m.getMessageType());
        }
    }
}
```

Class này **không tự xác thực chủ sở hữu ID**. Phải kiểm tra ở service trước khi gọi. Nên chạy với dữ liệu giả/đã phê duyệt và chỉ ghi role/count.

Nếu `repository.findByConversationId` trả 12 message còn `memory.get` chỉ còn 6, xác minh có một **`MessageWindowChatMemory`** đã thực hiện eviction hoặc chính repository được gọi bằng context khác. Nếu SQL sắp sai nhưng repository sắp đúng, adapter có thể tự sắp xếp; vẫn cần xác minh correctness theo contract, không chỉ nhìn UI.

### Test phải kiểm tra thứ tự chứ không chỉ kích thước

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.*;

String id = java.util.UUID.randomUUID().toString();

chatMemory.add(id, List.of(
        new UserMessage("U1: chọn PostgreSQL"),
        new AssistantMessage("A1: đã ghi nhận"),
        new UserMessage("U2: hỏi tiếp"),
        new AssistantMessage("A2: dùng JDBC")));

List<Message> stored = chatMemory.get(id);

assertEquals(4, stored.size());
assertEquals(List.of(
        MessageType.USER,
        MessageType.ASSISTANT,
        MessageType.USER,
        MessageType.ASSISTANT),
        stored.stream().map(Message::getMessageType).toList());

assertEquals("U1: chọn PostgreSQL", stored.get(0).getText());
assertEquals("A1: đã ghi nhận", stored.get(1).getText());
assertEquals("U2: hỏi tiếp", stored.get(2).getText());
assertEquals("A2: dùng JDBC", stored.get(3).getText());
```

`chatMemory` là fixture được tạo với JDBC repository thật (không phải memory in-memory), `maxMessages >= 4` và conversation ID riêng. Để kết luận persistence, đóng context/repository rồi đọc lại qua **instance mới**.

## 10. Khi thiếu sequence_id: làm migration đúng quy trình

Đây là lỗi phổ biến khi nâng Spring AI **1.x → 2.0/2.1**. Upgrade Notes đưa ra một ví dụ migration **PostgreSQL**:

```sql
-- Dành cho migration review/kiểm thử sau backup,
-- KHÔNG chạy trực tiếp trên production mà chưa kiểm tra schema.
ALTER TABLE SPRING_AI_CHAT_MEMORY
    ADD COLUMN sequence_id BIGINT;

WITH ordered AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY conversation_id
               ORDER BY "timestamp"
           ) - 1 AS seq
    FROM SPRING_AI_CHAT_MEMORY
)
UPDATE SPRING_AI_CHAT_MEMORY AS t
SET sequence_id = o.seq
FROM ordered AS o
WHERE t.ctid = o.ctid;

ALTER TABLE SPRING_AI_CHAT_MEMORY
    ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
    ON SPRING_AI_CHAT_MEMORY (conversation_id, sequence_id);
```

Đây là **mẫu migration do tài liệu Spring AI cung cấp**, áp dụng cho PostgreSQL trên schema cũ phù hợp. Nó không phải SQL chung cho MySQL/MariaDB/SQL Server/Oracle. Trong code migration thực tế, **chạy đúng một lần** theo versioned Flyway/Liquibase và xác nhận mỗi câu lệnh sau khi hoàn tất.

### Vì sao cần cân nhắc timestamp tie trước khi backfill?

`ROW_NUMBER() OVER (PARTITION BY conversation_id ORDER BY "timestamp")` tạo các số khác nhau, nhưng nếu hai hàng cùng timestamp, **thứ tự giữa chúng không được định nghĩa** bởi expression này. PostgreSQL có thể chọn một thứ tự thực thi; migration sẽ gán sequence theo thứ tự đó, **không chứng minh** nó là thứ tự gửi ban đầu.

Nếu cần bảo tồn dữ liệu hội thoại quan trọng:

1. Tạm dừng writer/đặt maintenance window hoặc sử dụng chiến lược zero-downtime có kiểm soát.
2. Sao lưu và kiểm tra khôi phục backup.
3. Dùng SQL chỉ đọc ở mục 8 để thống kê timestamp trùng theo conversation.
4. Nếu có **message ID, transaction log, audit event hoặc thứ tự nghiệp vụ** đáng tin, dùng chúng để làm tie-breaker.
5. Nếu không có, thừa nhận không thể tái tạo toàn bộ thứ tự gốc bằng một phép sort timestamp thuần túy; quyết định chính sách dữ liệu với chủ hệ thống.
6. Chạy migration trên bản clone/staging, kiểm tra role pairs/turn boundaries và readback bằng repository mới.
7. Review index, cardinality, locks/downtime rồi mới phát hành migration production.

`ctid` trong script là **định danh vật lý hàng của PostgreSQL trong thời điểm thực thi**, dùng để nối kết quả backfill; **không phải business primary key bền vững** và không nên trở thành khóa nhận diện message trong ứng dụng. Không áp cú pháp `ctid` cho database khác.

### Nên thêm constraint gì?

Doc mô tả cột `sequence_id` và index `conversation_id, sequence_id`, không đồng nghĩa mọi phiên bản đều tạo **UNIQUE constraint** cho cặp này. Trước khi thêm unique index:

- Xem script schema chuẩn của đúng phiên bản.
- Xem repository có bao giờ hợp lệ khi dùng lại sequence sau window eviction không.
- Kiểm tra dữ liệu hiện có và race.
- Thử với `saveAll`, `clear`, retry và concurrent writes trên Testcontainers.

**Đừng tự thêm unique constraint chỉ vì muốn “sửa order” mà chưa biết contract**; một thay đổi schema không tương thích có thể làm mọi ghi mới thất bại.

## 11. Một chiến lược migration an toàn cho production

```mermaid
flowchart TD
    I["Phát hiện schema version cũ"] --> B["Backup + khả năng restore"]
    B --> R["Audit read-only: columns/index/timestamp ties"]
    R --> M{"Có nguồn thứ tự đáng tin?"}
    M -- "Có" --> O["Backfill theo business order"]
    M -- "Không" --> C["Đánh giá rủi ro & tie-break policy"]
    O --> S["Apply migration trên staging clone"]
    C --> S
    S --> T["Test JDBC repository + Advisor + restart"]
    T --> Q{"Đạt contract?"}
    Q -- "Không" --> F["Sửa migration/test; không release"]
    Q -- "Có" --> P["Triển khai theo kế hoạch + đo/giám sát"]
```

**Checklist theo từng lần nâng phiên bản:**

- Chốt version Spring AI/Boot/JDBC driver/database tương thích.
- Chốt tên schema/table/column và custom schema script (nếu có).
- Ghi migration vào lịch sử Flyway/Liquibase, **không chạy thủ công ngoài hệ thống quản lý version**.
- Không trộn hai version app dùng khác schema trong cùng deployment nếu chúng không tương thích; cần kế hoạch rollout/rollback.
- Không drop bảng `SPRING_AI_CHAT_MEMORY` trong production để “cho app tự tạo lại”.
- Khi rollback app, chú ý schema nâng cấp có thể không còn phù hợp driver/repository cũ; xác định chiến lược rollback thực tế.
- Dùng Testcontainers trên **schema cũ có dữ liệu** chứ không chỉ DB trống.
- Đo SQL errors, pool exhaustion và memory readback sau triển khai.

Trong development với DB không có dữ liệu giá trị, có thể xóa và tạo lại bảng theo script mới để thử nhanh, nhưng **đó là reset dữ liệu**, không phải migration bảo toàn conversation.

## 12. Dialect là gì và vì sao sai dialect gây lỗi khó hiểu?

`JdbcChatMemoryRepositoryDialect` định nghĩa SQL mà repository dùng để **select/insert/delete messages**. Các database có khác biệt về:

- Cú pháp pagination, identifier quoting, kiểu thời gian/JSON/text.
- Xử lý tên cột giống keyword (như `timestamp`).
- Ký hiệu bind parameter, cách batch write, identity/sequence.
- Tên bảng/schema có phân biệt chữ hoa/thường hay không.
- Mức hỗ trợ transactional DDL và khóa.
- SQL state/error codes.

Theo docs Chat Memory 2.1, JDBC ChatMemory có các dialect dựng sẵn cho **PostgreSQL, MySQL/MariaDB, SQL Server, HSQLDB và Oracle**. Cần phân biệt với **JDBC Session Memory 2.1**: dialect được liệt kê riêng, hiện hỗ trợ **PostgreSQL, MySQL/MariaDB, SQL Server và H2**. Một backend có ChatMemory dialect không có nghĩa đã có Session JDBC dialect tương ứng.

### Chọn dialect từ DataSource

```java
import javax.sql.DataSource;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepositoryDialect;
import org.springframework.jdbc.core.JdbcTemplate;

// jdbcTemplate đã gắn ĐÚNG DataSource.
DataSource dataSource = jdbcTemplate.getDataSource();

JdbcChatMemoryRepositoryDialect dialect =
        JdbcChatMemoryRepositoryDialect.from(dataSource);

ChatMemoryRepository repository =
        JdbcChatMemoryRepository.builder()
                .jdbcTemplate(jdbcTemplate)
                .dialect(dialect)
                .build();
```

Đoạn này minh họa API `JdbcChatMemoryRepositoryDialect.from(DataSource)`, **không thay thế** việc xác thực đúng DB user/schema. Nếu `getDataSource()` trả `null` trong cấu hình tùy chỉnh, phải lấy `DataSource` đã inject trực tiếp; không tự tạo JDBC connection string để đoán dialect.

Nếu cần override có chủ đích cho PostgreSQL:

```java
import org.springframework.ai.chat.memory.repository.jdbc.PostgresChatMemoryRepositoryDialect;

ChatMemoryRepository repo =
        JdbcChatMemoryRepository.builder()
                .jdbcTemplate(jdbcTemplate)
                .dialect(new PostgresChatMemoryRepositoryDialect())
                .build();
```

**Chỉ override khi database thực sự là PostgreSQL** và đã xác minh lý do auto-detection sai. Không chọn Postgres dialect để kết nối MySQL chỉ vì bản query PostgreSQL “trông ngắn hơn”.

### Custom database

Nếu một hệ quản trị không được hỗ trợ, cần implement interface `JdbcChatMemoryRepositoryDialect` **và** schema/migration phù hợp, sau đó chạy contract tests về:

- Round-trip USER/ASSISTANT, message ordering, Unicode/metadata.
- `saveAll` semantics, `findByConversationId`, delete/clear.
- Khả năng rollback khi ghi lỗi, transaction consistency.
- Quoting, schema qualification, concurrency và index.
- Chạy lại trên Testcontainers hoặc database vendor thật.

Không suy rằng đổi `spring.ai.chat.memory.repository.jdbc.platform` thành một tên tùy ý sẽ tự sinh ra **dialect implementation** mới. Property `platform` hỗ trợ **chọn script schema**; dialect xử lý **SQL runtime** là một vấn đề khác.

## 13. Đọc chính xác root SQLException và metadata của driver

Khi có lỗi SQL, người xử lý cần biết **database thực**, **JDBC driver thực** và **SQLState**.

Ví dụ helper Java chỉ dùng ở lab/diagnostic:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public final class JdbcEnvironmentProbe {

    public static void printNonSecretFacts(DataSource dataSource)
            throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            System.out.println("DB product: " +
                    meta.getDatabaseProductName());
            System.out.println("DB version: " +
                    meta.getDatabaseProductVersion());
            System.out.println("Driver: " +
                    meta.getDriverName());
            System.out.println("Driver version: " +
                    meta.getDriverVersion());
        }
    }
}
```

Không in `connection.getMetaData().getURL()` nguyên vẹn vào log khi JDBC URL chứa username/password hoặc host nhạy cảm. Dùng dữ liệu trên để kiểm tra mapping dialect và driver version.

### Nhìn vào SQLState theo nhóm

| SQLState class (thường gặp) | Ý nghĩa tổng quát | Hướng điều tra |
| --- | --- | --- |
| `08` | Connection exception. | Network, auth, pool, TLS, DB availability. |
| `22` | Data exception. | Giá trị quá dài, kiểu/encoding, dữ liệu serialize. |
| `23` | Integrity constraint violation. | Unique/FK/NOT NULL, duplicate writes, migration. |
| `40` | Transaction rollback/serialization. | Deadlock, concurrent transactions, retry có kiểm soát. |
| `42` | Syntax/access rule violation. | Thiếu bảng/cột, quoting, quyền, sai SQL dialect. |

Đây là **nhóm SQLState tiêu chuẩn**, nhưng driver/vendor có thể cung cấp mã chi tiết khác và Spring `DataAccessException` thường đã map lỗi. Hãy truy nguyên `getCause()` đến `SQLException` mà không log toàn bộ bind parameters hay câu chat. Lỗi `42` có thể là quyền (access) chứ không chỉ syntax.

### Không lạm dụng logging SQL

Bật mọi SQL statement và bind parameters có thể làm lộ `conversation_id` và **nội dung chat**. Khi debug production, ưu tiên:

- Chỉ tên operation, lỗi vendor code, trạng thái migration.
- SQL đã loại bỏ literals/parameters.
- Backend, schema name (nếu chính sách cho phép), correlation ID.
- Số message trước/sau và thời gian xử lý.
- Tắt SQL debug chi tiết sau khi sự cố kết thúc.

## 14. Một lỗi rất giống sai SQL: MessageWindowChatMemory eviction

`MessageWindowChatMemory` mặc định giữ tối đa **20 đối tượng Message** theo docs. Từ Spring AI 2.0, khi phải evict, window giữ **ranh giới lượt hội thoại**: nó cắt tại `UserMessage` mới thay vì giữa một chuỗi user–assistant–tool.

```text
History:
  U1, A1, U2, A2, U3, A3

maxMessages = 3

Cắt đơn thuần 3 phần tử cuối -> A2, U3, A3   (sai ranh giới lượt)
Cắt theo UserMessage         -> U3, A3       (hợp lệ, chỉ 2 message)
```

Kết quả **ít hơn `maxMessages` là có thể đúng**. Nếu app chỉ thấy `U3,A3` mà SQL adapter hoàn toàn đúng, đừng tăng `sequence_id` hoặc sửa index để “khôi phục” `U1`; dữ liệu cũ có thể đã bị repository window loại khỏi active history theo policy.

Những điểm cần kiểm tra:

- `maxMessages` là **số message**, không phải số lượt và không phải token budget.
- `SystemMessage` thường được bảo toàn khi window evict theo thiết kế.
- Khi một turn lớn hơn window, phần non-system có thể bị evict hết, tùy ranh giới.
- `ChatMemory` là context window, **không phải sổ lịch sử hội thoại đầy đủ**. Nếu sản phẩm cần transcript bất biến để audit, cần kho history nghiệp vụ riêng hoặc kiến trúc Session Memory theo contract.

## 15. Một lỗi rất giống sai thứ tự: ghi đồng thời cùng conversation

Giả sử hai HTTP request dùng cùng `conversationId`:

```text
T1: đọc [U1,A1]
T2: đọc [U1,A1]
T1: thêm [U2,A2] rồi lưu
T2: thêm [U3,A3] rồi lưu

Hệ quả có thể: lost update, lượt bị xen kẽ hoặc
history không tương ứng với thứ tự người dùng thực sự gửi.
```

`sequence_id` giúp **sắp xếp các hàng đã lưu**, không tự đảm bảo thứ tự nghiệp vụ khi **hai writer cùng xử lý**. Nếu repository thực hiện read–modify–write, một writer có thể ghi đè snapshot của writer còn lại tùy transaction và schema. **Một kết quả SQL sắp đúng các hàng còn lại không chứng minh đã không mất lượt.**

Phòng ngừa:

1. Áp **một ChatClient call đang hoạt động trên mỗi conversation/session** nếu yêu cầu nhất quán lượt.
2. Gắn `requestId/turnId/attemptId`, không dùng `conversationId` làm idempotency key cho mọi lượt.
3. Dùng queue hoặc per-conversation serialization ở tầng service; khi scale đa instance cần coordination phân tán.
4. Với operation nghiệp vụ có side effect, dùng idempotency/transaction riêng.
5. Kiểm tra lost update bằng concurrency test có barrier và DB thật.
6. Nếu retry, không gọi lại toàn `ChatClient` mù quáng khi `UserMessage`/tool có thể đã ghi.

### Dấu hiệu race trong log an toàn

- Hai request IDs cùng conversation (ở dạng hash/token nội bộ) có khoảng thời gian thực thi chồng nhau.
- Lỗi constraint hoặc transaction conflict xảy ra ngẫu nhiên dưới tải.
- Message count giảm sau khi writer khác lưu snapshot mới.
- Assistant cuối liên quan tới question chưa hiện ở UI.

Không dùng `Thread.sleep(...)` ở controller như một “khóa” tạm thời. Giới hạn concurrency phải có cơ chế đồng bộ thực sự và test được.

## 16. Test thứ tự trên JDBC thật với Testcontainers

H2 không đủ để kiểm tra những lỗi PostgreSQL/MySQL/SQL Server riêng. Dùng Testcontainers đúng loại database. Ví dụ cho **Spring Boot 3.x + Testcontainers 1.x**, với PostgreSQL (khi dùng Testcontainers 2.x phải đổi module/package tương ứng):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
}
```

### JUnit: kiểm tra sequence và restart

```java
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
class JdbcOrderIT {

    @Container
    static final PostgreSQLContainer<?> DB =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", DB::getJdbcUrl);
        registry.add("spring.datasource.username", DB::getUsername);
        registry.add("spring.datasource.password", DB::getPassword);
        registry.add(
            "spring.ai.chat.memory.repository.jdbc.initialize-schema",
            () -> "always");
    }

    @Autowired ChatMemory memory;

    @Test
    void readsMessagesOldestToNewest() {
        String id = UUID.randomUUID().toString();

        memory.add(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1"),
                new UserMessage("U2"),
                new AssistantMessage("A2")));

        List<Message> result = memory.get(id);

        assertEquals(4, result.size());
        assertEquals(
                List.of("U1", "A1", "U2", "A2"),
                result.stream().map(Message::getText).toList());
    }
}
```

Đây mới là **một context + database thật**, chưa chứng minh survive application restart. Mở thêm context B trên cùng DB container (không dừng DB), đặt `initialize-schema=never`, đọc cùng conversation ID và so lại role/text/order. Với schema JDBC ChatMemory PostgreSQL thông thường, `conversation_id` là `VARCHAR(36)` nên các ví dụ dùng **UUID.toString() đúng 36 ký tự**, không tự thêm tiền tố dài làm lỗi vượt kích thước cột. Khi cần test migration, hãy **nạp schema cũ có message** rồi chạy migration thay vì chỉ tạo DB mới đã đúng schema.

**Quan trọng:** trước khi chạy test này, chắc rằng Spring Boot application test đã có Jdbc Chat Memory auto-config và không có `ChatMemory` in-memory bean override. Test suite cũng không nên có migration khác dùng `DROP TABLE` khi restart.

### Test tie timestamp

Tạo nhiều message trong khoảng rất ngắn và kiểm tra thứ tự đọc lại. Không dùng `Thread.sleep(1)` để “sửa” một tie; từ Spring AI 2.0, hợp đồng JDBC phải dựa trên `sequence_id`. Test này chỉ pass chắc khi backend phù hợp schema mới và adapter đang dùng đúng dialect.

## 17. Kiểm tra DataSource nhiều bean và transaction boundary

Một ứng dụng Spring Boot có thể có:

- `DataSource` chính cho nghiệp vụ.
- `DataSource` thứ hai cho memory.
- Flyway chạy với credentials/schema khác.
- `JdbcTemplate` của `JdbcChatMemoryRepository` trỏ vào `DataSource` không phải DataSource được migration.

Khi đó schema có thể đã được tạo **ở DB A**, còn runtime lại query **DB B**. Đây là nguyên nhân đặc biệt thường bị bỏ qua khi thấy “schema đã có rồi” trong database console.

Cách xác nhận:

1. In **bean names và class** của `DataSource`/`JdbcTemplate` qua Spring Actuator/diagnostic an toàn.
2. Lấy `DatabaseMetaData` từ **chính DataSource được repository dùng**, không từ DataSource được inject ngẫu nhiên ở controller.
3. Đối chiếu `current_database()/current_schema()` của kết nối runtime và Flyway.
4. Đối chiếu user/role và grants trên bảng.
5. Kiểm tra `@Primary`, `@Qualifier` và auto-configuration conditions.
6. Với schema dùng chung, xác định transaction manager thực sự quản lý các thao tác memory; không giả định `@Transactional` ở service bao trùm mọi DataSource khác nhau.

Một transaction đã commit ở repository A không thể rollback chỉ bằng `try/catch` trong Advisor B nếu chúng dùng transaction manager khác. Không “chữa” lost update bằng cách tăng mức isolation toàn ứng dụng mà không thử lock contention và performance.

## 18. Khi nâng phiên bản: sửa dependency và schema phải đi cùng nhau

Spring AI đã thay đổi tên module/auto-configuration ở nhiều mốc phiên bản. Chẩn đoán một lỗi JDBC sau nâng cấp cần nhìn **cả dependency tree, Java package, configuration prefix và schema**.

| Dấu hiệu | Khả năng | Bước làm |
| --- | --- | --- |
| Class `JdbcChatMemoryRepository` không tìm thấy | Tên artifact/package đổi giữa 1.x–2.x. | Kiểm tra dependency và imports theo BOM. |
| App compile nhưng dùng in-memory | JDBC starter/bean không có hoặc bị override. | Inspect bean type và auto-config report. |
| Cột `sequence_id` bị thiếu | Database còn schema 1.x. | Versioned migration + backfill + index. |
| Startup chạy nhầm script | `schema`/`platform` không khớp database. | Kiểm tra resolved resource và JDBC metadata. |
| Code cũ `ChatMemory.DEFAULT_CONVERSATION_ID` lỗi compile | Từ 2.0 conversation ID cần tường minh. | Cấp ID từ authenticated session/user và check owner. |
| `Message.equals` test fail sau round-trip | JDBC thêm timestamp metadata. | So role/text/metadata theo contract. |
| `ToolResponseMessage` không xuất hiện | Legacy JDBC repository lọc tool calls/results. | Dùng Session Memory nếu cần tool log. |
| Chuyển sang Session Memory đọc rỗng | Session JDBC không đọc bảng ChatMemory. | Lập migration dữ liệu riêng, không chỉ đổi Advisor. |

Cần tránh cách “giải quyết” bằng cách giữ cả hai starter legacy/new cùng active và cùng xử lý một request mà chưa có sơ đồ owner của memory: có thể tạo **duplicate writes, double retrieval hoặc rối transaction**.

## 19. Session Memory 2.1: schema và dialect là hệ thống khác

Spring AI 2.1 khuyến nghị **Session Memory**. Đây là một **event log append-only** và active view, không phải biến thể giữ nguyên bảng legacy `SPRING_AI_CHAT_MEMORY`.

JDBC Session có ba bảng:

| Bảng | Dữ liệu |
| --- | --- |
| `AI_SESSION` | Session ID, timestamps, metadata JSON, `event_version`. |
| `AI_SESSION_INDEX` | Các thuộc tính metadata được index để tìm session. |
| `AI_SESSION_EVENT` | Event log, có `seq` được database cấp và payload message/parts. |

`JdbcSessionRepository` có dialect riêng, theo docs Spring AI 2.1: **PostgreSQL, MySQL/MariaDB, SQL Server, H2**. **Oracle/HSQLDB** có thể được hỗ trợ ở ChatMemory legacy nhưng **chưa chắc có Session JDBC dialect dựng sẵn** ở cùng version.

### Cấu hình Session JDBC khác prefix legacy

```yaml
spring:
  ai:
    session:
      repository:
        jdbc:
          initialize-schema: never
```

`spring.ai.session.repository.jdbc.initialize-schema` thuộc **Session Memory**, không phải `spring.ai.chat.memory.repository.jdbc.initialize-schema`. Dùng sai prefix sẽ khiến initializer không chạy theo ý muốn.

Theo docs Session JDBC, property `spring.ai.session.repository.jdbc.continue-on-error` có default là `true` trong auto-configuration. Vì vậy **không kết luận schema đã đúng chỉ vì ứng dụng vẫn startup**. Trong test hoặc quy trình deployment, nên kiểm tra migration state, lỗi init và các bảng/cột cần thiết; có thể cấu hình fail-fast theo môi trường nếu được framework/version hỗ trợ.

### Hai khái niệm sequence đừng nhầm

| Legacy ChatMemory | Session Memory 2.1 |
| --- | --- |
| `SPRING_AI_CHAT_MEMORY.sequence_id`. | `AI_SESSION_EVENT.seq` do DB cấp. |
| Chỉ định vị trí các message được lưu trong một conversation. | Thứ tự event thuộc event log append-only. |
| Có thể bị tác động khi window eviction/rewrite theo implementation. | Compaction thêm boundary event, không xóa sự kiện gốc. |
| `timestamp` là metadata thời điểm message. | `created_at`/event sequence và metadata có contract riêng. |
| Không lưu đầy đủ tool messages. | JDBC Session giữ message parts, tool calls/results theo event codec. |

**Không chạy migration thêm `sequence_id` vào `AI_SESSION_EVENT`** chỉ vì đọc một lỗi từ legacy repository; Session JDBC đã có `seq` riêng. Cần xác định rõ **repository class nào đang thực thi** trước khi sửa bất kỳ table.

### Concurrency của Session

`AI_SESSION.event_version` hỗ trợ optimistic concurrency cho các thao tác append/compaction. Nếu có version conflict, đó không phải “sai order do thiếu cột sequence_id”; phải xem retry/serialization của Session Service. Tài liệu vẫn khuyến cáo **một ChatClient call đang chạy tại một thời điểm cho mỗi session**, để tránh tool events bị đan xen.

## 20. Không nhầm schema lỗi với message filtering của tool

Legacy `JdbcChatMemoryRepository` không hỗ trợ lưu tool call messages. Theo docs 2.1:

- Một `AssistantMessage` chứa tool calls có thể bị lọc khi save.
- `ToolResponseMessage` không được lưu như message history legacy.
- Một `MessageChatMemoryAdvisor` ngoài vòng tool thường chỉ ghi user và final assistant.
- Việc thiếu phần trung gian sau readback **không tự là lỗi schema hoặc ORDER BY**.

Nếu yêu cầu của sản phẩm là replay lịch sử tool đầy đủ, dùng `SessionMemoryAdvisor` và `JdbcSessionRepository` phù hợp, hoặc một event log nghiệp vụ có contract rõ ràng. Cố “sửa” bằng thêm cột JSON tự chế vào bảng legacy mà không đổi serializer/repository sẽ **không làm adapter tự hiểu tool calls**.

### Khác biệt message cuối với UI streaming

Một stream có thể đã gửi cho frontend nhiều chunk trước khi memory commit assistant. Nếu upstream lỗi, DB có thể chỉ chứa user; nếu browser đóng tab muộn, DB có thể đã lưu đủ. **Dữ liệu UI hiển thị ≠ dữ liệu đã commit**. Khi test message order, tách riêng trạng thái delivery và persistence, không dựa vào ảnh chụp màn hình làm nguồn sự thật.

## 21. Xử lý dữ liệu đang sai thứ tự: sửa logic trước khi sửa hàng

Khi chứng minh SQL đang giữ thứ tự sai, cần phân biệt:

- **Sai vì code query thiếu `ORDER BY`**: sửa dialect/repository hoặc query path. Không động vào dữ liệu chưa có bằng chứng sai.
- **Sai vì backfill thiếu thứ tự gốc**: cần audit/khôi phục từ source thứ tự đáng tin, hoặc đánh dấu phần lịch sử có thứ tự không chắc chắn.
- **Sai vì race lost update**: bổ sung serialization/idempotency/transaction policy. Sắp xếp lại các message còn tồn tại không hồi sinh dữ liệu đã mất.
- **Sai do window policy**: điều chỉnh maxMessages/compaction hoặc dùng store transcript chính thức; không sửa `sequence_id`.
- **Sai do frontend**: gắn `requestId/sequence` cho SSE events, không rewrite database.
- **Sai do wrong conversation ID**: sửa authorization, mapping ID; đây có thể là **sự cố an toàn dữ liệu**, không chỉ bug UX.

### Những việc không nên làm trong incident

1. Không chạy `DELETE FROM SPRING_AI_CHAT_MEMORY` như một bước debug.
2. Không dùng `UPDATE sequence_id = ...` thủ công trên production khi chưa có nguồn thứ tự đáng tin.
3. Không đặt `initialize-schema=always` để thử chữa lỗi thiếu cột ở database đã có dữ liệu.
4. Không bỏ mọi authorization hoặc cho phép query toàn bảng để “xem có message không”.
5. Không log raw transcript của người dùng để dò thứ tự.
6. Không retry request có tool side effect khi chưa có idempotency/state.
7. Không sửa schema của Session JDBC bằng script cho legacy ChatMemory.
8. Không triển khai code mới và migration riêng rẽ khi có nhiều phiên bản app chạy đồng thời mà chưa có migration rollout plan.

## 22. Bài thực hành A: phân loại lỗi schema và dialect

**Mục tiêu:** dùng PostgreSQL Testcontainer trong lab để phân biệt ba lỗi: bảng không tồn tại, cột `sequence_id` thiếu, và dialect/query không hợp.

Chuẩn bị ứng dụng test Spring AI JDBC Chat Memory, Docker/Testcontainers và một schema **do môi trường thử nghiệm quản lý**. Không thử phá schema production.

### Các bước

1. Tạo **DB trống** trong PostgreSQL Testcontainer.
2. Boot ứng dụng với `initialize-schema=never` và **chưa chạy migration**: thực hiện `memory.add(...)`/`get(...)`; quan sát exception thiếu bảng.
3. Đóng context; dùng script schema chính thức đúng bản Spring AI để tạo bảng (hoặc bật initializer `always` trong **một boot mới trên DB trống**).
4. Boot lại với `initialize-schema=never`: ghi U1/A1, assert `get(id)` đúng.
5. Tạo một **fixture schema 1.x** ở **database test khác** không có `sequence_id`, có vài message; khởi động repository 2.x để quan sát root SQLException.
6. Đọc `information_schema.columns` và `pg_indexes` để xác nhận cột/index thiếu.
7. Sao lưu fixture, áp migration versioned trên database test; đọc lại các message bằng repository 2.x.
8. Tạo hai message có timestamp bằng nhau ở fixture cũ, ghi nhận giới hạn khôi phục thứ tự khi không có business sequence.
9. Test một custom dialect cố tình không khớp PostgreSQL trong **lab** (hoặc dùng query stub sai) để thấy lỗi SQL khác với lỗi schema.
10. Trả lại DB test về trạng thái sạch bằng việc **hủy container test**, không chạy cleanup trên môi trường khác.

**Điều kiện đạt:** mỗi lỗi có evidence từ SQLState/root cause, schema metadata và repository, không kết luận chỉ từ tên exception.

## 23. Bài thực hành B: xác minh thứ tự qua các tầng

**Mục tiêu:** chứng minh JDBC ChatMemory trả U1,A1,U2,A2 theo đúng thứ tự sau restart và phân biệt window eviction.

1. Khởi động PostgreSQL Testcontainer, bật schema init trên DB trống.
2. Tạo conversation ID riêng cho test, ghi lần lượt U1,A1,U2,A2.
3. Đọc trực tiếp SQL `ORDER BY sequence_id`, ghi lại dãy số và thứ tự.
4. `ChatMemoryRepository.findByConversationId(id)`: assert role/text, thời gian theo metadata nếu cần.
5. `ChatMemory.get(id)`: assert kết quả với `maxMessages >= 4`.
6. Dùng fake ChatModel/spy để capture danh sách `Message` sau Advisor; xác minh prompt gửi tới model có đúng history.
7. Đóng `ApplicationContext` A, giữ container PostgreSQL vẫn chạy.
8. Khởi động `ApplicationContext` B với cùng DB URL và `initialize-schema=never`; đọc lại và so dãy U1,A1,U2,A2.
9. Tạo fixture thứ hai với `maxMessages=3` rồi thêm đủ lịch sử; quan sát cut theo `UserMessage`, không kết luận JDBC sai vì số message nhỏ hơn 3.
10. Chạy hai request đồng thời cùng conversation; ghi nhận race/lost updates nếu có. Bổ sung serialization rồi thử lại.
11. Đo số lần gọi `ChatMemoryRepository` và latency; không in plaintext vào logs production.
12. Kết thúc bằng kiểm tra xóa đúng conversation, không xóa các conversation test khác.

### Bảng kết quả

| Lớp | Kết quả cần ghi nhận | Điều kiện PASS |
| --- | --- | --- |
| PostgreSQL SQL | `sequence_id` và timestamps. | Dữ liệu hợp lệ, đọc theo seq tăng. |
| JDBC repository | Dãy role/text. | Đúng contract oldest → newest. |
| MessageWindowChatMemory | Cửa sổ active. | Đúng maxMessages/whole-turn eviction. |
| Advisor prompt | History + current user. | Đúng ID và thứ tự mong đợi. |
| Application B sau restart | History từ DB còn sống. | Không mất/nhân đôi do boot. |
| Concurrency test | Dữ liệu sau hai writers. | Phù hợp chính sách serialize/idempotency. |

## 24. Bài thực hành C: kiểm tra Session Memory 2.1

Tạo một test configuration riêng với `spring-ai-starter-model-session-jdbc`, tránh bean legacy cùng tham gia khi không có nhu cầu.

1. Chọn PostgreSQL/H2/MySQL/MariaDB/SQL Server theo dialect **Session JDBC** thực tế được hỗ trợ.
2. Dựng `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT` bằng migration/schema Session phù hợp.
3. Tạo session riêng bằng `SessionService`/`CreateSessionRequest` theo API version, ghi một user message và assistant message.
4. Khởi động lại ứng dụng với cùng DB; đọc `getMessages(id)` và `getActiveMessages(id)`.
5. Ghi tool call/response qua Session Advisors hoặc test fixture; xác minh replay message parts đúng.
6. Thử compaction: active view thay đổi, log gốc vẫn giữ event và `COMPACTION` boundary.
7. Thử hai writers, quan sát `event_version`/optimistic concurrency mà không làm mất sự kiện.
8. Bật `continue-on-error=false` ở **môi trường thử** nếu muốn fail fast lúc init (kiểm tra cấu hình version), cố tình dùng schema thiếu một cột trong fixture và xác nhận phát hiện rõ.
9. Đọc SQL metadata để thấy khác biệt `seq` của Session và `sequence_id` của legacy.
10. Kiểm tra quyền tenant/session trước khi đọc event log.

Nếu bạn tự viết `SessionRepository`, có thể dùng `AbstractSessionRepositoryContractTests` từ `spring-ai-test` để kiểm tra contract của adapter, nhưng **vẫn cần bài restart test với database thật** cho hệ thống của mình.

## 25. Checklist phòng ngừa khi deploy

| Hạng mục | Trước khi release cần xác nhận |
| --- | --- |
| Dependency/BOM | Spring AI, Boot, JDBC driver, dialect version đã chốt và tương thích. |
| DataSource | App/repository/migration trỏ cùng backend/schema dự kiến. |
| Schema | Đúng bảng/cột/index, `sequence_id` nếu dùng JDBC ChatMemory 2.x. |
| Migration | Versioned, có backup, staging clone, review timestamp ties. |
| Init mode | `never` ở production khi migrations quản lý; không bật initializer song song. |
| Ordering | Integration test SQL/repository/ChatMemory/prompt đúng từ cũ → mới. |
| Turn/window | Test `maxMessages`, SystemMessage, whole-turn eviction. |
| Conversation scope | ID được xác minh chủ sở hữu; không dùng `default` chung. |
| Concurrency | Một lượt đang hoạt động/session hoặc cơ chế coordination phù hợp. |
| Retry/idempotency | Không nhân đôi user/assistant hoặc tool effects. |
| Session Memory | Phân biệt ba bảng và dialect/`seq`/`event_version` của Session JDBC. |
| Tool support | Không dùng legacy ChatMemory làm event log tool hoàn chỉnh. |
| Security | Không log plaintext, bind params, credentials, tài liệu RAG nhạy cảm. |
| Observability | Metrics lỗi SQL theo SQLState/backend, latency get/save, migration events. |
| Restart | Test app B dùng cùng DB và đọc lại messages qua instance mới. |
| Rollback | Rõ điều kiện tương thích schema giữa bản app cũ/mới. |

## 26. Câu hỏi tự kiểm tra

1. Tại sao một câu trả lời model sai không tự chứng minh dữ liệu JDBC đã bị sắp sai?
2. Trong Spring AI 2.0+, cột nào được dùng để xác định message order ở JDBC ChatMemory?
3. Vì sao `timestamp` có thể không đủ để sắp xếp khi nhiều message được ghi trong một giây?
4. Khi backfill `sequence_id` từ timestamp tie, có đảm bảo phục hồi đúng thứ tự gốc không?
5. `JdbcChatMemoryRepository.CONVERSATION_TS` mang kiểu dữ liệu gì, và vì sao `Message.equals` có thể đổi kết quả sau round-trip?
6. Khác biệt giữa `initialize-schema=embedded`, `always` và `never`?
7. Vì sao bật `always` không nên là cách sửa mọi schema lỗi trên production?
8. `spring.ai.chat.memory.repository.jdbc.platform` và `JdbcChatMemoryRepositoryDialect` xử lý những phần việc khác nhau nào?
9. Làm sao xác định chính xác `DataSource` mà memory repository đang dùng khi hệ thống có nhiều bean?
10. Khi PostgreSQL báo *relation does not exist*, những điều gì cần kiểm tra ngoài việc table thực sự chưa tạo?
11. SQLState class `42` có thể xuất hiện trong những lỗi nào?
12. Vì sao legacy JDBC ChatMemory và Session Memory 2.1 không dùng chung bảng?
13. Các bảng `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT` mang nhiệm vụ gì?
14. `sequence_id` ở ChatMemory khác `seq` ở Session JDBC thế nào?
15. `event_version` trong Session Memory giúp giải quyết vấn đề gì?
16. Vì sao một cột `sequence_id` và index đúng vẫn không loại bỏ lost updates khi hai request cùng ghi conversation?
17. Tại sao `maxMessages=3` có thể chỉ trả hai message?
18. Vì sao test bằng H2 có thể pass nhưng MySQL/PostgreSQL production lại lỗi dialect hoặc locking?
19. Khi một `ToolResponseMessage` không xuất hiện trong legacy JDBC history, có luôn là lỗi SQL không?
20. Vì sao cần capture prompt bằng fake ChatModel sau khi repository đã pass?
21. Testcontainers cần giữ thành phần nào còn sống khi khởi động lại `ApplicationContext`?
22. Những kiểm chứng nào phải thực hiện trước khi thêm một UNIQUE constraint trên `conversation_id, sequence_id`?
23. Khi SQL đã đúng nhưng UI hiển thị trộn nội dung, nên kiểm tra định danh nào cho từng request/stream?
24. Khi user bấm xóa lịch sử nhưng stream còn đang chạy, có thể có lỗi nào?
25. Những thông tin nào nên ghi log trong lúc điều tra JDBC mà không gây rò rỉ nội dung chat?

## Tài liệu tham khảo

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `JdbcChatMemoryRepository`, `sequence_id`, timestamp metadata, supported dialects, schema properties, window eviction và tool message limitations.
- [Spring AI — Upgrade Notes 2.0/2.1](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): migration `sequence_id` PostgreSQL, MySQL timestamp precision, message equality thay đổi, conversation ID bắt buộc và deprecation.
- [Spring AI 2.1 — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT`, dialects, `event_version`, schema options.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, `SessionService`, active view và chuyển đổi API.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionMemoryAdvisor`/`SessionTurnAdvisor` và ranh giới tool/concurrency.
- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Advisor context, conversation IDs và cơ chế prompt.
- [Spring Boot — Database Initialization](https://docs.spring.io/spring-boot/reference/how-to/data-initialization.html): Spring SQL initializer, Flyway/Liquibase và source of truth schema.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): connection details, lifecycle và integration tests.
- [Testcontainers for Java — JDBC Databases](https://java.testcontainers.org/modules/databases/jdbc/): PostgreSQL test database và connection properties.
- [PostgreSQL — Information Schema](https://www.postgresql.org/docs/current/information-schema.html): kiểm tra cấu trúc bảng/cột mà không chỉnh dữ liệu.
- [PostgreSQL — Window Functions](https://www.postgresql.org/docs/current/tutorial-window.html): ý nghĩa `ROW_NUMBER`, `PARTITION BY` và `ORDER BY` trong backfill.

