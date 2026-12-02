# Schema lưu thông điệp và lựa chọn dialect theo cơ sở dữ liệu

## 1. Vì sao cần hiểu schema và dialect?

Một trợ lý học lập trình sử dụng `ChatClient` và `MessageChatMemoryAdvisor` có thể ghi nhớ các lượt trao đổi gần đây bằng `ChatMemory`. Nếu dùng `InMemoryChatMemoryRepository`, bộ nhớ thường mất khi tiến trình dừng. `JdbcChatMemoryRepository` giải quyết nhu cầu **lưu phần thông điệp đang được memory quản lý vào một cơ sở dữ liệu quan hệ**, để ứng dụng có thể đọc lại sau khi khởi động.

Khi chuyển sang JDBC, có hai vấn đề cần hiểu riêng:

1. **Schema**: database phải có bảng, cột, kiểu dữ liệu và chỉ mục mà repository mong đợi; đặc biệt phải lưu được thứ tự thông điệp của cùng một cuộc hội thoại.
2. **Dialect**: các hệ quản trị như PostgreSQL, MySQL và SQL Server có cú pháp SQL và cách xử lý kiểu dữ liệu khác nhau. Spring AI dùng một tầng dialect để tạo truy vấn phù hợp, cùng các script khởi tạo schema tương ứng.

Bài học thuộc chương **Lưu trữ JDBC** của module **SPRING_AI_MEMORY_ADVISORS**. Những nội dung này hỗ trợ mục tiêu chung: quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository` và Advisor gắn với `ChatClient`; thực hành ghi/đọc thông điệp, giới hạn cửa sổ, kết hợp bộ nhớ ngữ nghĩa với Vector Store, kiểm soát quyền riêng tư, chi phí và tính nhất quán.

**Kết quả cần đạt**

- Nhận diện cấu trúc bảng `SPRING_AI_CHAT_MEMORY` và vai trò các cột `conversation_id`, `content`, `type`, `timestamp`, `sequence_id`.
- Giải thích vì sao Spring AI 2.0 thêm `sequence_id` thay vì chỉ sắp xếp theo thời gian.
- Phân biệt **SQL dialect chạy truy vấn** và **database platform chọn schema script**.
- Cấu hình JDBC starter, datasource và chính sách khởi tạo schema cho môi trường phát triển hoặc production.
- Tạo một hội thoại, lưu/đọc lại message và quan sát dữ liệu trực tiếp bằng SQL.
- Phác thảo kế hoạch nâng cấp schema từ Spring AI 1.x, vận hành migration và kiểm soát dữ liệu nhiều người dùng.

> **Phiên bản API:** ví dụ chính theo `JdbcChatMemoryRepository` thuộc dòng Spring AI 2.0/2.1. Từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository` và các repository JDBC tương ứng được đánh dấu *deprecated*, dự kiến loại bỏ trong **3.0.0**; ứng dụng mới nên cân nhắc **Session Memory JDBC**. Hai cơ chế dùng **schema khác nhau**, được đối chiếu ở cuối bài. Không áp dụng SQL ở đây cho bảng của Session Memory.

## 2. ChatMemory, Repository và database liên kết như thế nào?

`ChatMemory` quyết định những thông điệp nào **còn được giữ lại làm ngữ cảnh**. `ChatMemoryRepository` nhận trách nhiệm lưu/đọc trạng thái message do memory cung cấp. `JdbcChatMemoryRepository` thực thi hợp đồng repository qua JDBC, còn `MessageChatMemoryAdvisor` có thể kết nối memory với `ChatClient`.

```mermaid
flowchart TD
    U["Người học hỏi câu mới"] --> CC["ChatClient"]
    CC --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory (MessageWindowChatMemory)"]
    M <-->|"findByConversationId / saveAll / delete"| R["JdbcChatMemoryRepository"]
    R --> D["JdbcChatMemoryRepositoryDialect"]
    D <-->|"SQL tương ứng database"| DB[("SPRING_AI_CHAT_MEMORY")]
    M --> A
    A --> MODEL["ChatModel / LLM"]
    MODEL --> A
    A --> CC
    CC --> U
```

Một lượt thông thường có thể diễn ra như sau:

1. Ứng dụng xác thực người dùng và xác định `conversationId`.
2. Advisor đọc các message còn trong memory của cuộc hội thoại.
3. `ChatClient` đưa message được chọn vào prompt và gọi model.
4. Advisor cập nhật `ChatMemory` bằng dữ liệu lượt mới theo hành vi của phiên bản đang dùng.
5. `MessageWindowChatMemory` áp dụng giới hạn cửa sổ; repository ghi **trạng thái còn được giữ** vào database.

**JDBC persistence không đồng nghĩa lưu toàn bộ lịch sử.** Nếu `MessageWindowChatMemory` chỉ giữ 10 message, dữ liệu cũ có thể bị loại khỏi bảng khi lưu cửa sổ mới. Muốn xuất toàn bộ các lượt kể từ ngày đầu, phải thiết kế kho `chat_history` nghiệp vụ riêng hoặc chọn kiến trúc session đáp ứng đúng yêu cầu.

### 2.1. Hợp đồng ở tầng repository

`ChatMemoryRepository` hỗ trợ những thao tác chính:

```java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
```

Đây là chữ ký lược giản để minh họa. `saveAll` lưu **toàn bộ trạng thái message mới của conversation**, không mang ý nghĩa SQL `INSERT` một bản ghi bất kỳ mỗi lần gọi. Với triển khai JDBC, việc thay trạng thái có thể bao gồm **xóa các hàng cũ của conversation rồi ghi lại các hàng cần giữ** trong một giao dịch. Vì thế những hàng bị loại khỏi cửa sổ sẽ không còn trong bảng.

`findConversationIds()` có thể trả về ID từ nhiều người dùng cùng dùng database. API này **không tự thực thi phân quyền tenant/user**. Chỉ cấp quyền thực hiện cho thành phần server tin cậy.

## 3. Schema chuẩn của JdbcChatMemoryRepository

Trên các phiên bản Spring AI 2.0/2.1, starter JDBC dùng bảng **`SPRING_AI_CHAT_MEMORY`**. Mỗi hàng đại diện cho **một message đang được repository lưu**, và các hàng được gắn với cùng một `conversation_id`.

| Cột | Mục đích | Lưu ý |
| --- | --- | --- |
| `conversation_id` | Khóa logic gom message theo cuộc hội thoại. | Script chuẩn cho PostgreSQL sử dụng `VARCHAR(36) NOT NULL`. Không mặc định chứa ID tenant hay user. |
| `content` | Nội dung text của message. | Kiểu SQL phụ thuộc database; PostgreSQL dùng `TEXT NOT NULL`. Nội dung có thể chứa dữ liệu cá nhân. |
| `type` | Vai trò message: `USER`, `ASSISTANT`, `SYSTEM`, `TOOL` theo schema. | Đây là **kiểu dữ liệu được khai báo trong bảng**, không phải cam kết mọi loại message đều được repository hỗ trợ đầy đủ. |
| `timestamp` | Thời điểm tạo message. | Giữ để hiển thị/đối chiếu thời gian; từ 2.0, không còn là nguồn sắp xếp chính. |
| `sequence_id` | Số thứ tự của message **trong một conversation**. | Thêm từ Spring AI 2.0; cần có để repository 2.0+ truy vấn đúng thứ tự. |

### 3.1. Ví dụ PostgreSQL: DDL tham khảo từ Spring AI 2.0.1

Đây là cấu trúc SQL của schema PostgreSQL do Spring AI cung cấp ở dòng 2.0.1 (đã trình bày lại cho dễ đọc). Trong dự án thực tế, ưu tiên **script đóng gói trong chính phiên bản dependency đang dùng**, vì schema có thể thay đổi ở phiên bản sau:

```sql
CREATE TABLE IF NOT EXISTS SPRING_AI_CHAT_MEMORY (
    conversation_id VARCHAR(36) NOT NULL,
    content TEXT NOT NULL,
    type VARCHAR(10) NOT NULL
        CHECK (type IN ('USER', 'ASSISTANT', 'SYSTEM', 'TOOL')),
    "timestamp" TIMESTAMP NOT NULL,
    sequence_id BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_TIMESTAMP_IDX
    ON SPRING_AI_CHAT_MEMORY(conversation_id, "timestamp");

CREATE INDEX IF NOT EXISTS SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
    ON SPRING_AI_CHAT_MEMORY(conversation_id, sequence_id);
```

Những điều cần hiểu từ DDL:

- **Một conversation có nhiều hàng**; `conversation_id` lặp lại là bình thường, nên không đặt `UNIQUE` chỉ trên cột này.
- `sequence_id` có ý nghĩa **trong phạm vi một conversation**. Hai conversation khác nhau đều có thể có message thứ tự 0, 1, 2.
- Chỉ mục `(conversation_id, sequence_id)` phục vụ truy vấn các message theo thứ tự thời gian logic; chỉ mục timestamp hỗ trợ tác vụ dùng mốc thời gian.
- PostgreSQL đặt `"timestamp"` trong dấu nháy kép; không tự sao chép cú pháp trích dẫn identifier này sang mọi DBMS.
- Độ dài `VARCHAR(36)` khiến chuỗi định danh quá 36 ký tự không phù hợp với schema mặc định. **UUID dạng chuỗi chuẩn (36 ký tự)** là lựa chọn đơn giản. Một ID do ứng dụng tạo như `tenant-123:user-456:conversation-789` có thể vượt độ dài.
- Script này không có cột `tenant_id`, `user_id`, `expires_at` hay trạng thái audit. Các yêu cầu đó phải được quản lý ở tầng nghiệp vụ/sổ đăng ký conversation hoặc thiết kế kho dữ liệu khác.

**Không coi ví dụ DDL là script migration chung.** Với database đã có bảng, việc `CREATE TABLE IF NOT EXISTS` chạy thành công **không tự động thêm `sequence_id` đang thiếu**, cũng không sửa các cột cũ sai kiểu dữ liệu.

### 3.2. Schema lưu được vai trò TOOL, nhưng repository có giới hạn

Trong schema có giá trị `'TOOL'` ở `type`. Tuy nhiên, theo tài liệu Spring AI, `JdbcChatMemoryRepository` **không hỗ trợ lưu đầy đủ tool-call message**: các `AssistantMessage` có tool call và `ToolResponseMessage` bị **lọc bỏ khi lưu**. Điều này là giới hạn của repository, không được khắc phục chỉ bằng cách mở rộng danh sách type trong DDL.

Nếu sản phẩm cần tái hiện chính xác toàn bộ tool execution, kết quả tool và thứ tự nhiều bước, cần chọn cơ chế lưu trữ phù hợp, ví dụ Session Memory hoặc một audit/history store riêng. Đừng diễn giải “bảng có `TOOL`” thành “JDBC memory lưu được toàn bộ tool history”.

## 4. Vì sao Spring AI 2.0 thêm sequence_id?

Ở một số schema Spring AI 1.x, repository dựa trên `timestamp` để sắp xếp message. Đây là một giả định dễ hỏng: độ chính xác thời gian của database có thể không đủ phân biệt hai message được ghi sát nhau. MySQL/MariaDB với độ chính xác timestamp mặc định theo giây là ví dụ điển hình.

Giả sử người dùng nói và assistant phản hồi trong cùng một giây:

| conversation_id | type | timestamp | sequence_id (2.0+) |
| --- | --- | --- | --- |
| `c-100` | USER | `10:00:01` | 0 |
| `c-100` | ASSISTANT | `10:00:01` | 1 |
| `c-100` | USER | `10:00:01` | 2 |
| `c-100` | ASSISTANT | `10:00:01` | 3 |

Nếu `ORDER BY timestamp`, thứ tự của các hàng trùng timestamp **không được đảm bảo**. Với `ORDER BY sequence_id` trong phạm vi một conversation, kết quả ổn định và đúng thứ tự logic khi repository gán thứ tự.

Truy vấn PostgreSQL minh họa:

```sql
SELECT conversation_id, sequence_id, type, content, "timestamp"
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = '550e8400-e29b-41d4-a716-446655440000'
ORDER BY sequence_id ASC;
```

Giá trị conversation ID ở đây là **ví dụ**; thay bằng UUID được ứng dụng tạo và thực sự đang tồn tại trong database thử nghiệm. `sequence_id` có thể được gán lại khi `saveAll` thay nội dung của cửa sổ; không nên coi nó là ID vĩnh viễn của một bản ghi audit.

### 4.1. Timestamp vẫn có mục đích riêng

Spring AI 2.0+ vẫn giữ cột `timestamp` như **thời điểm tạo message**. Với repository JDBC, metadata của message đọc ra có key `JdbcChatMemoryRepository.CONVERSATION_TS` chứa một `java.time.Instant`. Tài liệu nêu timestamp của message được bảo toàn khi lưu lại trạng thái cuộc hội thoại.

```java
List<Message> messages = chatMemory.get(conversationId);
for (Message message : messages) {
    Instant createdAt = (Instant) message.getMetadata()
            .get(JdbcChatMemoryRepository.CONVERSATION_TS);
    System.out.println(createdAt + " | " + message.getText());
}
```

Ví dụ cần import `java.time.Instant`, `java.util.List`, `org.springframework.ai.chat.messages.Message` và `org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository`. Khi tự tạo message ở trong RAM trước khi lưu, metadata timestamp có thể chưa tồn tại, vì đây là dữ liệu bổ sung của repository JDBC khi đọc ra.

Do metadata thay đổi sau khi đọc lại, một message vừa tạo bằng constructor có thể **không `equals`** với message đọc từ JDBC dù nội dung văn bản giống nhau. Kiểm thử nên so sánh vai trò/nội dung và thời điểm với quy tắc rõ ràng, tránh dùng so sánh object nguyên trạng.

## 5. Dialect: cú pháp SQL phù hợp hệ quản trị

`JdbcChatMemoryRepositoryDialect` là tầng trừu tượng giúp repository phát sinh hoặc chọn SQL tương thích database ở các thao tác đọc, ghi và xóa message. Ví dụ SQL PostgreSQL, MySQL và SQL Server có thể khác nhau ở cách trích dẫn tên cột, kiểu dữ liệu, cú pháp và các đặc điểm cụ thể của engine.

### 5.1. Các database được hỗ trợ

Theo tài liệu Spring AI 2.1, các dialect JDBC chat memory được cung cấp cho:

| Database | Dialect tương ứng | Lưu ý khi dùng |
| --- | --- | --- |
| PostgreSQL | `PostgresChatMemoryRepositoryDialect` | Dùng script `schema-postgresql.sql`. |
| MySQL / MariaDB | `MysqlChatMemoryRepositoryDialect` | Chọn script `schema-mysql.sql` và kiểm tra collation/kiểu text theo engine. |
| Microsoft SQL Server | `SqlServerChatMemoryRepositoryDialect` | Kiểm tra cú pháp SQL, schema và quyền DB tương ứng. |
| HSQLDB | `HsqldbChatMemoryRepositoryDialect` | Phù hợp môi trường thử nghiệm tương thích. |
| H2 | `H2ChatMemoryRepositoryDialect` | Có thể dùng in-memory database cho bài tập. |
| Oracle Database | `OracleChatMemoryRepositoryDialect` | Kiểu `sequence_id` khác BIGINT trong DDL của PostgreSQL; dùng script Oracle. |
| SQLite | `SqliteChatMemoryRepositoryDialect` | Dùng script tương ứng và kiểm tra khả năng phù hợp môi trường. |

**Bảng này mô tả API của dòng Spring AI 2.1; các phiên bản cũ có thể có danh sách dialect khác.** Không suy đoán database được hỗ trợ chỉ từ tên driver JDBC. Hãy đối chiếu tài liệu và starter đã cài trước khi triển khai.

### 5.2. Hai loại “chọn database” dễ bị nhầm lẫn

| Cơ chế | Dùng để làm gì? | Cách cấu hình |
| --- | --- | --- |
| **Runtime dialect**: `JdbcChatMemoryRepositoryDialect` | Chọn SQL cho `findByConversationId`, `saveAll`, `deleteByConversationId`... | Repository builder dùng dialect được phát hiện từ `DataSource` hoặc khai báo rõ bằng `.dialect(...)`. |
| **Schema platform**: `spring.ai.chat.memory.repository.jdbc.platform` | Thay `@@platform@@` trong đường dẫn **script tạo bảng**. | Thuộc tính cấu hình auto-initialization; mặc định cố gắng phát hiện database. |

Đây là hai cơ chế **liên quan nhưng khác chức năng**. Ví dụ, chỉ đổi `platform: postgresql` trong file cấu hình **không phải** cách chuẩn để bắt repository đang dùng một `DataSource` MySQL thực thi SQL dialect PostgreSQL. Sai kết hợp dialect/schema có thể gây lỗi khởi tạo hoặc truy vấn.

Trong dòng tài liệu Spring AI 2.1, `JdbcChatMemoryRepositoryDialect.from(DataSource)` lấy tên sản phẩm database từ JDBC metadata để lựa chọn dialect. Với database không được nhận diện, cơ chế fallback có thể không phù hợp, vì vậy nên **khai báo dialect tường minh và kiểm tra truy vấn thực tế** thay vì coi phát hiện tự động là bảo đảm cho database chưa được hỗ trợ.

### 5.3. Khi cần chỉ định dialect bằng Java

Phần lớn ứng dụng Spring Boot chỉ cần cấu hình starter và `DataSource`; repository sẽ được auto-configure. Nếu cần chủ động thiết lập bằng `JdbcTemplate` hoặc kiểm soát transaction, có thể xây dựng repository thủ công:

```java
import javax.sql.DataSource;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepositoryDialect;
import org.springframework.jdbc.core.JdbcTemplate;

// Đặt đoạn mã trong một @Configuration hoặc factory của ứng dụng.
ChatMemoryRepository repository = JdbcChatMemoryRepository.builder()
        .jdbcTemplate(new JdbcTemplate(dataSource))
        .dialect(JdbcChatMemoryRepositoryDialect.from(dataSource))
        .build();
```

`dataSource` là đối tượng `DataSource` đã được cấu hình. Nếu biết chắc database là PostgreSQL, có thể thay dòng dialect bằng:

```java
.dialect(new PostgresChatMemoryRepositoryDialect())
```

Đoạn thay thế trên là **một dòng builder**, không phải một biểu thức Java đứng độc lập; cần import `org.springframework.ai.chat.memory.repository.jdbc.PostgresChatMemoryRepositoryDialect`. Chỉ dùng khi database thực sự là PostgreSQL. Nếu muốn khai báo một bean repository thủ công, phải **tránh tạo hai bean cùng loại không có phân định** cùng với auto-configuration.

Khi hỗ trợ DBMS khác, có thể triển khai `JdbcChatMemoryRepositoryDialect` riêng với các SQL tương ứng và có kiểm thử integration trên database đó; sửa DDL đơn lẻ thường không đủ.

## 6. Khởi tạo schema và lựa chọn script

Spring AI cung cấp các SQL script theo database trên classpath. Với JDBC chat memory, đường dẫn mặc định dùng placeholder:

```properties
spring.ai.chat.memory.repository.jdbc.schema=classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql
```

Ví dụ, trên PostgreSQL, khi platform nhận diện là `postgresql`, script tương ứng có tên `schema-postgresql.sql`. Nếu ứng dụng cần custom schema SQL cho một dialect được hỗ trợ, có thể trỏ `schema` đến vị trí khác. Tên script phải đúng với engine và đúng phiên bản Spring AI.

Ba thuộc tính thường dùng:

| Property | Mặc định | Chức năng |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | `embedded` | Chọn thời điểm chạy script: `embedded`, `always`, `never`. |
| `spring.ai.chat.memory.repository.jdbc.schema` | `classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql` | Script SQL khởi tạo bảng và chỉ mục. |
| `spring.ai.chat.memory.repository.jdbc.platform` | Phát hiện tự động | Tên nền tảng thay vào placeholder `@@platform@@`. |

### 6.1. Sử dụng initialize-schema đúng môi trường

- **`embedded` (mặc định):** chạy script cho database nhúng khi được nhận diện; hữu ích với H2/HSQLDB ở môi trường phát triển.
- **`always`:** yêu cầu khởi tạo schema lúc startup, kể cả database bên ngoài. Phù hợp thí nghiệm trên một database mới, dành riêng cho demo; cần bảo đảm script tương thích và tài khoản DB có quyền.
- **`never`:** không tự chạy script của Spring AI. Nên dùng khi Flyway, Liquibase hoặc quy trình triển khai database đã quản lý schema.

**Không đặt `always` như giải pháp migration cho production.** Nó không phân biệt phiên bản schema và không tự nâng cấp cột còn thiếu của bảng đã tồn tại. Với production, schema nên được triển khai qua thay đổi có phiên bản, có sao lưu và được kiểm tra trước khi ứng dụng sử dụng.

### 6.2. Phân biệt schema script và SQL query dialect

Trong trường hợp hiếm khi auto-detection sai, bạn có thể đặt:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
            platform: postgresql
```

Cấu hình này chỉ minh họa **lựa chọn script cho PostgreSQL khi ứng dụng thật sự dùng PostgreSQL**. `platform` không thay `spring.datasource.url`, không cài driver và không xác nhận truy vấn dialect đúng. Khi debug, phải kiểm tra cả URL/driver, database metadata, tên dialect runtime và script schema được tải.

## 7. Thiết lập ví dụ thực tế với PostgreSQL

Trong phần này, ta dùng PostgreSQL và `MessageWindowChatMemory`. Mục tiêu là lưu được message, đọc lại đúng thứ tự sau khi tạo một đối tượng memory mới nối cùng database, đồng thời nhìn được nội dung trong bảng.

### 7.1. Dependency Maven

Nếu dự án đã dùng Spring AI BOM thích hợp, thêm starter cho JDBC repository và driver tương ứng:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Spring AI starter cần được quản lý phiên bản thống nhất với các module `ChatClient`/`ChatModel` của dự án. Để gọi LLM qua `ChatClient`, cần thêm một starter model provider tương thích và cấu hình API key; bài thử JDBC cơ bản bên dưới **không cần gọi model**.

### 7.2. application.yml cho môi trường phát triển

Giả định PostgreSQL đang chạy tại `localhost:5432`, database `spring_ai_learning` đã được tạo:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/spring_ai_learning
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
```

Đặt biến môi trường `DB_USER` và `DB_PASSWORD` tương ứng với tài khoản demo; không ghi credential vào Git. Nếu database chưa tồn tại, việc khởi tạo bảng **không tự tạo database** cho bạn. User kết nối phải có quyền cần thiết để tạo table/index trong schema đã chọn.

Với PostgreSQL production, thay `initialize-schema: always` bằng `never` rồi áp dụng các migration trước khi ứng dụng sử dụng repository. Không để app production nắm quyền DDL nếu không cần.

### 7.3. Cấu hình ChatMemory dùng repository đã auto-configure

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JdbcMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }
}
```

Trong cấu hình này, starter tạo bean JDBC repository nếu datasource và dependency tương thích; `ChatMemory` nhận bean qua dependency injection. Nếu dự án đã có một bean `ChatMemory` khác, hãy giữ **một cấu hình có chủ đích** để tránh ambiguity.

### 7.4. Ghi và đọc lại message bằng Java

Thử đoạn sau trong một `CommandLineRunner` của dự án Spring Boot đã kết nối PostgreSQL:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JdbcMemoryRoundTripDemo {

    @Bean
    CommandLineRunner tryJdbcMemory(ChatMemory memory) {
        return args -> {
            String conversationId = UUID.randomUUID().toString();
            System.out.println("Conversation ID = " + conversationId);

            memory.add(conversationId, List.of(
                    new UserMessage("Tôi đang học Java 21."),
                    new AssistantMessage("Tôi sẽ lấy ví dụ Java 21.")
            ));
            memory.add(conversationId, List.of(
                    new UserMessage("ChatMemoryRepository dùng để làm gì?"),
                    new AssistantMessage("Nó lưu và đọc thông điệp hội thoại.")
            ));

            List<Message> retained = memory.get(conversationId);
            for (Message message : retained) {
                System.out.printf("%s | %s%n",
                        message.getMessageType(), message.getText());
            }

            System.out.println("Số message = " + retained.size());
        };
    }
}
```

Với cửa sổ 10 message, hai lượt user/assistant đơn giản thường để lại **4 message**. Dữ liệu được lưu trong database, có thể quan sát bằng SQL. Kết quả văn bản do ta tự đưa vào, nên ví dụ xác minh JDBC và policy memory mà không phụ thuộc chất lượng phản hồi LLM.

Sau khi chạy, sao chép **chính xác** UUID được in ra và thực hiện truy vấn trong database demo:

```sql
SELECT sequence_id, type, content, "timestamp"
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'UUID_DA_IN_RA_O_CONSOLE'
ORDER BY sequence_id;
```

Thay `UUID_DA_IN_RA_O_CONSOLE` bằng UUID hợp lệ từ output. Kết quả mong đợi là các hàng cho hai lượt theo thứ tự **USER → ASSISTANT → USER → ASSISTANT**, với `sequence_id` tương ứng 0, 1, 2, 3.

Sau đó **khởi động lại ứng dụng nhưng không xóa database**, dùng đúng UUID cũ để đọc. Ví dụ `ChatMemory.get(oldConversationId)` sẽ cho phép kiểm tra dữ liệu vẫn còn hay không. Một UUID mới sẽ chỉ ra một conversation khác và thường không có message.

## 8. Đổi cửa sổ memory: dữ liệu cũ trên SQL thay đổi ra sao?

Giả sử bạn cấu hình:

```java
MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(4)
        .build();
```

Sau khi thêm lần lượt ba cặp user/assistant cho cùng `conversationId`:

| Thời điểm | Message trong memory và bảng JDBC | Ghi chú |
| --- | --- | --- |
| Sau lượt 1 | U1, A1 | 2 message. |
| Sau lượt 2 | U1, A1, U2, A2 | 4 message. |
| Sau lượt 3 | U2, A2, U3, A3 | U1/A1 bị loại theo cửa sổ. |

Khi repository lưu trạng thái mới, các hàng của lượt cũ không còn được bảo đảm tồn tại trong `SPRING_AI_CHAT_MEMORY`. Do đó `SELECT * FROM SPRING_AI_CHAT_MEMORY WHERE conversation_id=...` **không phải** truy vấn toàn bộ các tin nhắn đã xảy ra trong ứng dụng.

Nếu có `SystemMessage`, chiến lược memory có thể bảo toàn nó khi cắt cửa sổ; khi có system mới, nó xử lý thay thế system cũ theo quy tắc implementation. Bảng JDBC chỉ chứa **kết quả cuối của chính sách memory**, không quyết định chính sách đó.

### 8.1. Các API có trách nhiệm khác nhau

```java
chatMemory.get(conversationId);      // Các message được memory giữ.
chatMemory.clear(conversationId);    // Xóa memory của cuộc hội thoại.

repository.findByConversationId(conversationId); // Trạng thái lưu ở repository.
repository.deleteByConversationId(conversationId);
```

`repository` ở đây là biến `ChatMemoryRepository` của ứng dụng. Hai API đọc thường mô tả cùng dữ liệu được giữ, nhưng logic chuyên biệt nằm ở memory. Nếu dùng JDBC, `clear` dẫn tới thao tác xóa liên quan ở repository; nó không tự xóa bản sao trong kho lịch sử nghiệp vụ, Vector Store, cache hoặc log.

## 9. Migration schema: từ Spring AI 1.x sang 2.0+

Thay đổi quan trọng nhất trong JDBC schema là thêm `sequence_id` và chỉ mục tương ứng. **Bảng đã tạo bởi bản 1.x có thể không hoạt động với repository mới** nếu thiếu cột này. Chỉ khởi động lại ứng dụng với `initialize-schema: always` **không thay thế việc migration**.

### 9.1. Quy trình migration an toàn

Trước khi thay đổi schema, thực hiện các bước:

1. Xác định phiên bản Spring AI **đang chạy** và **sẽ nâng cấp**; đối chiếu script schema đóng gói trong phiên bản đích.
2. Sao lưu database/bảng memory và kiểm tra khả năng restore trong môi trường thử nghiệm.
3. Dừng hoặc ngăn các request ghi vào cùng bảng trong thời gian nâng cấp để tránh ghi xen kẽ.
4. Thêm cột mới, backfill `sequence_id` theo thứ tự hội thoại cũ, đặt ràng buộc `NOT NULL` và tạo index.
5. Kiểm tra bằng cách đọc một số conversation cũ, thử ghi thêm lượt mới và xác minh `ORDER BY sequence_id`.
6. Triển khai ứng dụng dùng repository mới sau khi migration thành công; theo dõi lỗi SQL và dữ liệu phát sinh.

### 9.2. Ví dụ migration cho PostgreSQL

Đây là phương án tham khảo theo Spring AI Upgrade Notes dành cho một bảng **1.x chưa có `sequence_id`**. SQL phải được kiểm tra trên bản sao dữ liệu và quy trình migration phù hợp trước khi áp dụng:

```sql
-- 1) Thêm cột tạm thời cho phép NULL.
ALTER TABLE SPRING_AI_CHAT_MEMORY
    ADD COLUMN sequence_id BIGINT;

-- 2) Đánh số từ 0 trong từng conversation.
WITH ordered AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY conversation_id
               ORDER BY "timestamp"
           ) - 1 AS seq
    FROM SPRING_AI_CHAT_MEMORY
)
UPDATE SPRING_AI_CHAT_MEMORY t
SET sequence_id = o.seq
FROM ordered o
WHERE t.ctid = o.ctid;

-- 3) Chốt ràng buộc và chỉ mục.
ALTER TABLE SPRING_AI_CHAT_MEMORY
    ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
    ON SPRING_AI_CHAT_MEMORY(conversation_id, sequence_id);
```

`ctid` là định danh hàng đặc thù của PostgreSQL, **không portable** sang MySQL/SQL Server/Oracle. Cú pháp quote tên cột, kiểu số và chiến lược nhận diện hàng cần điều chỉnh theo DBMS. Với bảng đã có `sequence_id` hoặc index cùng tên, **không chạy nguyên trạng migration này lần nữa**.

**Giới hạn lịch sử:** nếu nhiều hàng 1.x có cùng timestamp và ứng dụng cũ không lưu khóa thứ tự khác, migration **không thể suy ra chắc chắn** thứ tự thật ban đầu chỉ từ timestamp. Có thể bổ sung tiêu chí sắp xếp ổn định nếu dữ liệu có cột phù hợp, nhưng điều đó vẫn không phục hồi được thứ tự vốn chưa được ghi lại. Khi memory chỉ phục vụ ngữ cảnh tạm thời và có chính sách cho phép, tạo bảng mới từ script 2.0 rồi khởi tạo lại memory là một phương án khác, với sự đồng ý về mất dữ liệu.

### 9.3. Dùng Flyway hoặc Liquibase

Với production, tạo một migration có phiên bản rõ ràng (chẳng hạn `V3__add_chat_memory_sequence_id.sql`) và chọn:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

Các deployment phải chạy migration trước khi tiến trình ứng dụng bắt đầu đọc/ghi. Không cho hai cơ chế **Spring AI schema initializer** và **Flyway/Liquibase** cạnh tranh cùng sửa một bảng. Với ứng dụng multi-instance, cần tổ chức migration một lần và bảo đảm các instance không sử dụng đồng thời hai schema version không tương thích.

## 10. Vấn đề vận hành và an toàn dữ liệu

### 10.1. Khóa conversation không phải quyền truy cập

`SPRING_AI_CHAT_MEMORY` được nhóm theo `conversation_id`; nó **không chứa mặc định user/tenant identity**. Nếu ứng dụng tin một ID tùy ý từ client, người dùng có thể đọc nhầm memory của người khác.

Thiết kế ứng dụng nên có bảng/khối nghiệp vụ quản lý `conversationId → ownerUserId / tenantId` và kiểm tra quyền **trước** khi dùng ID trong `ChatMemory.get/add/clear` hoặc Advisor. Ưu tiên UUID sinh phía server; tránh dùng một ID chung `default`. Với các hệ nhiều tenant, có thể dùng cơ chế database riêng/schema riêng hoặc bộ lọc quyền bổ sung theo yêu cầu bảo mật.

### 10.2. Chi phí token không giảm chỉ vì lưu trong JDBC

Repository JDBC giúp memory bền vững, nhưng **không nén prompt**. Mỗi lần Advisor đưa 10 message vào lời gọi model, số token tiêu thụ phụ thuộc vào tổng nội dung những message ấy, system prompt, câu hỏi hiện tại và dữ liệu truy hồi. `maxMessages(10)` là giới hạn số message, **không phải 10 token hay 10 lượt**.

Với hội thoại dài, cần ngân sách token và lựa chọn cửa sổ phù hợp. Nếu truy hồi thêm nội dung từ Vector Store, cũng phải giới hạn `topK`, độ dài đoạn truy hồi và chất lượng nguồn dữ liệu.

### 10.3. Tính nhất quán khi nhiều request đồng thời

`saveAll` cập nhật toàn bộ trạng thái conversation. Nếu hai request song song cùng đọc trạng thái cũ rồi cùng lưu phiên bản mới, kết quả có thể phụ thuộc thứ tự cập nhật và một lượt có thể bị ghi đè. Chỉ mục `sequence_id` **không tự giải quyết** vấn đề lost update ở mức workflow.

Với yêu cầu hội thoại nghiêm ngặt, cân nhắc xử lý tuần tự theo conversation, cơ chế khóa hoặc versioning ở tầng nghiệp vụ, transaction đúng phạm vi và kiểm thử tải đồng thời trên database thật.

### 10.4. Lưu giữ và xóa dữ liệu

Một bảng JDBC có persistence không tự đặt TTL. Cần quyết định thời hạn retention, quy trình xóa conversation không còn hợp lệ, quyền sao lưu/khôi phục và giới hạn log nội dung nhạy cảm. Nếu người dùng yêu cầu xóa, `ChatMemory.clear(id)` chỉ xử lý memory ở repository hiện tại; cần giải quyết thêm dữ liệu trong kho history, Vector Store, bản backup và log theo chính sách áp dụng.

### 10.5. SQL log và truy vấn thủ công

`content` có thể chứa dữ liệu riêng tư. Không xuất toàn bộ bảng ra log, dashboard hoặc ticket hỗ trợ khi không được phép. Trong quá trình debug, ưu tiên kiểm tra `conversation_id`, số hàng, `sequence_id` và role; khi cần xem content, thực hiện trong môi trường được phân quyền và giảm dữ liệu nhận diện.

## 11. Xử lý lỗi liên quan schema và dialect

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `relation SPRING_AI_CHAT_MEMORY does not exist` | Schema chưa khởi tạo, dùng schema namespace khác, sai datasource. | Kiểm tra JDBC URL, `initialize-schema`, script log và `search_path`/schema DB. |
| `column sequence_id does not exist` | Bảng cũ 1.x chưa migration. | Kiểm tra cột trên DB rồi áp dụng migration tương ứng Spring AI 2.0+. |
| Lỗi SQL liên quan `timestamp` hoặc cú pháp tạo bảng | Sử dụng script không đúng database. | Đối chiếu `platform`, schema path, dialect runtime và engine thực tế. |
| `value too long for type character varying(36)` | `conversationId` dài hơn cột mặc định. | Dùng UUID 36 ký tự hoặc thiết kế migration có kiểm soát; không đổi cột tùy tiện. |
| Data vẫn rỗng sau restart | Đang dùng RAM repository, kết nối database khác hoặc dùng ID mới. | Kiểm tra bean thực tế, datasource, dữ liệu bảng và cùng `conversationId`. |
| Thứ tự tin nhắn sai sau nâng cấp | Thiếu/thiết lập sai `sequence_id`, backfill không đúng. | Query `ORDER BY sequence_id` trong một conversation và đối chiếu log gốc. |
| Tool calls không xuất hiện trong bảng | Giới hạn của JDBC chat memory repository. | Xem kiến trúc Session Memory hoặc kho audit ghi sự kiện tool. |
| Message cũ biến mất dù JDBC vẫn hoạt động | Memory window đã cắt các lượt cũ và `saveAll` ghi lại trạng thái mới. | Kiểm tra `maxMessages`; xây dựng history riêng nếu cần toàn bộ quá khứ. |
| Khởi động lỗi trên DB mới | Driver/dialect không được hỗ trợ hoặc không đọc được JDBC metadata. | Xác minh driver, product name, dialect hỗ trợ và quyền DB. |

Khi chẩn đoán, hãy xác định **phiên bản Spring AI**, **database**, **schema thực tế**, **runtime dialect**, **cơ chế init schema**, và **mã conversation** trước khi sửa SQL. Đừng đoán từ một thông báo lỗi đơn lẻ.

## 12. Đối chiếu Session Memory JDBC (Spring AI 2.1+)

Spring AI 2.1.0 giới thiệu **Session Memory** nhằm thay thế các API Chat Memory cũ. JDBC Session Memory có starter `spring-ai-starter-model-session-jdbc` và sử dụng **các bảng khác**:

| Thành phần Session Memory | Chức năng |
| --- | --- |
| `AI_SESSION` | Thông tin session và metadata. |
| `AI_SESSION_INDEX` | Chỉ mục các thuộc tính metadata cần tra cứu. |
| `AI_SESSION_EVENT` | Nhật ký event được sắp xếp theo sequence do database cấp. |

Các bảng này **không phải `SPRING_AI_CHAT_MEMORY`**. Chuyển từ `JdbcChatMemoryRepository` sang `JdbcSessionRepository` và `SessionService` **không tự động di chuyển dữ liệu cũ**.

Điểm cần hiểu về schema: **ChatMemory + MessageWindowChatMemory** có thể bỏ message cũ khi cập nhật cửa sổ. **Session Memory** tập trung vào *event log* và tạo *active view* để đưa vào prompt; compaction xử lý cách nhìn mà không mặc nhiên xóa các event đã ghi. Tuy vậy việc lưu full history, xóa theo chính sách và quản lý event vẫn phải được xác định theo yêu cầu sản phẩm.

Session JDBC có bộ dialect và script riêng, như `org/springframework/ai/session/jdbc/schema-postgresql.sql`, và property khởi tạo khác:

```properties
spring.ai.session.repository.jdbc.initialize-schema=embedded
spring.ai.session.repository.jdbc.schema=classpath:org/springframework/ai/session/jdbc/schema-@@platform@@.sql
```

Không dùng `spring.ai.chat.memory.repository.jdbc.platform` để cấu hình Session JDBC, và cũng không dùng các script `AI_SESSION_*` để tạo bảng `SPRING_AI_CHAT_MEMORY`. Khi nâng cấp, hãy lập kế hoạch di chuyển dữ liệu, phân quyền, TTL và kiểm thử hành vi thực tế.

## 13. Bài thực hành củng cố

### Bài tập 1 — Đọc schema

Khởi tạo schema PostgreSQL trong database dành cho học tập. Liệt kê cột và chỉ mục của `SPRING_AI_CHAT_MEMORY`. Nêu lý do không có ràng buộc `UNIQUE(conversation_id)` và vì sao `sequence_id` cần được gắn với conversation ID khi query.

**Tiêu chí đạt:** giải thích được mỗi hàng là một message, mỗi conversation có nhiều message và cần `ORDER BY sequence_id`.

### Bài tập 2 — So sánh hai lựa chọn init schema

Trong môi trường phát triển mới tạo database, thử `initialize-schema: always`. Sau đó chuyển sang `never` nhưng vẫn giữ bảng đã tạo. Phân biệt **chế độ tạo bảng** với **khả năng đọc/ghi message** sau khi bảng đã tồn tại.

**Tiêu chí đạt:** hiểu rằng `never` không có nghĩa vô hiệu hóa JDBC repository; nó chỉ ngừng tự khởi tạo schema.

### Bài tập 3 — Thứ tự message

Chạy `JdbcMemoryRoundTripDemo`, truy vấn `ORDER BY sequence_id` và so sánh vai trò/message theo bốn hàng. Nếu database có timestamp trùng nhau, giải thích vì sao chỉ `ORDER BY timestamp` không đảm bảo đúng thứ tự.

**Tiêu chí đạt:** phân biệt thứ tự logic và thời điểm tạo message.

### Bài tập 4 — Migration schema 1.x

Trên bản sao database thử nghiệm có bảng giả lập 1.x (thiếu `sequence_id`), chạy migration PostgreSQL đã nêu. Kiểm tra số hàng trước/sau, cột `NOT NULL`, chỉ mục mới và kết quả đọc của repository phiên bản mới.

**Tiêu chí đạt:** không mất hàng do migration và hiểu giới hạn khôi phục thứ tự đối với các timestamp bị trùng.

### Bài tập 5 — Chọn dialect theo database

Lập bảng các cấu hình cần thay khi chuyển demo từ PostgreSQL sang MySQL: driver, `spring.datasource.url`, schema SQL/script, quyền tạo bảng và dialect runtime. Giải thích vì sao chỉ đặt `platform: mysql` trong khi vẫn kết nối PostgreSQL là cấu hình sai.

**Tiêu chí đạt:** phân biệt dialect phục vụ SQL lúc chạy với platform phục vụ script init.

### Bài tập 6 — Memory và lịch sử đầy đủ

Đặt `maxMessages(4)` rồi lưu ba lượt. Dùng SQL xác minh lượt đầu bị cắt. Đề xuất một schema nghiệp vụ độc lập để đáp ứng yêu cầu “Xuất tất cả hội thoại”, có chủ sở hữu user/tenant, thời điểm và thứ tự ổn định.

**Tiêu chí đạt:** không sử dụng `SPRING_AI_CHAT_MEMORY` như bằng chứng lịch sử không bao giờ bị xóa.

## 14. Những điều cần ghi nhớ

- `JdbcChatMemoryRepository` lưu **các thông điệp còn được memory quản lý** trong bảng `SPRING_AI_CHAT_MEMORY`. Nó không tự bảo đảm lịch sử đầy đủ.
- `conversation_id` nhóm các message; `type` và `content` mô tả message; `timestamp` là thời điểm tạo; từ Spring AI 2.0, `sequence_id` giữ thứ tự nhất quán.
- **SQL dialect** quyết định cú pháp đọc/ghi của repository; **platform** quyết định script schema dùng khi khởi tạo. Cần cấu hình cả hai thống nhất với database đang kết nối.
- `initialize-schema=embedded` phù hợp mặc định cho DB nhúng; `always` dành cho demo/dev khi có chủ đích; `never` đi cùng Flyway/Liquibase trong production.
- Migration từ bảng 1.x cần bổ sung và backfill `sequence_id`. Đọc SQL và kiểm thử trên bản sao database trước khi triển khai.
- Data persistence, giới hạn cửa sổ memory, phân quyền hội thoại, chi phí token, xử lý đồng thời và quyền xóa dữ liệu là **các trách nhiệm riêng** cần được kiểm soát.
- Với Spring AI 2.1+, **Session Memory JDBC** là hướng API thay thế và sử dụng bộ bảng khác.

### Tài liệu tham khảo chính thức

- [Spring AI Reference — Chat Memory Repositories (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): JDBC repository, hỗ trợ database, schema initializer và dialect.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): vai trò `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và thay đổi phiên bản.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): `sequence_id`, timestamp metadata, migration JDBC từ 1.x sang 2.0+ và deprecated từ 2.1.0.
- [Spring AI Reference — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): schema `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT` và dialect mới.
- [Spring AI Reference — Migrating to Session Memory (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): định hướng thay thế Chat Memory, các API và yêu cầu migration.
