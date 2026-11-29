# Khởi tạo schema trong môi trường phát triển và quản lý migration

Một ứng dụng Spring AI có thể ghi thông điệp xuống PostgreSQL qua `JdbcChatMemoryRepository` nhưng vẫn thất bại khi khởi động vì bảng chưa tồn tại, hoặc chạy được trên máy phát triển nhưng lỗi khi nâng phiên bản do cấu trúc bảng đã thay đổi. **Khởi tạo schema** giải quyết việc tạo bảng cho môi trường mới; **database migration** giải quyết việc đưa cấu trúc và dữ liệu của database đang tồn tại sang phiên bản mà ứng dụng kỳ vọng.

Bài học thuộc phần **Lưu trữ JDBC** của module **SPRING_AI_MEMORY_ADVISORS**. Phạm vi gồm lưu và đọc hội thoại với `ChatMemory`/`ChatMemoryRepository`, gắn vào `ChatClient` qua `MessageChatMemoryAdvisor`, cũng như lựa chọn khởi tạo tự động hay giao toàn bộ thay đổi schema cho Flyway/Liquibase. Khi lựa chọn cách lưu, cần nhớ rằng bộ nhớ hội thoại có giới hạn cửa sổ, trong khi bộ nhớ ngữ nghĩa dùng `VectorStore` có vòng đời schema riêng.

> **Lưu ý phiên bản:** `JdbcChatMemoryRepository` là API của Spring AI 1.x và 2.0, vẫn có trong **2.1.0** nhưng thuộc nhóm `ChatMemory` đã được đánh dấu *deprecated*, dự kiến loại bỏ ở **3.0.0**. Tài liệu Spring AI 2.1 khuyến nghị **Session Memory**, với JDBC repository và bộ bảng khác. Bài học giải thích cả hai hướng; các ví dụ dùng bảng `SPRING_AI_CHAT_MEMORY` phục vụ nhánh Chat Memory và có ghi chú chuyển sang Session JDBC. Trước khi áp dụng migration, xác nhận đúng bản Spring AI trong ứng dụng.

## 1. Schema thuộc lớp nào trong hệ thống?

`MessageWindowChatMemory` chỉ quyết định **thông điệp nào còn nằm trong cửa sổ hội thoại**; `ChatMemoryRepository` chịu trách nhiệm **đọc và ghi các thông điệp đã được chọn**. Với JDBC, repository này làm việc với một `DataSource` và các bảng trong database. Khi kết hợp với `ChatClient`, memory advisor tự lấy lịch sử theo conversation ID rồi cập nhật nó sau khi tương tác.

```mermaid
flowchart LR
    C["ChatClient + MessageChatMemoryAdvisor"] --> M["MessageWindowChatMemory"]
    M --> R["JdbcChatMemoryRepository"]
    R --> DB[("SPRING_AI_CHAT_MEMORY")]
    A["Schema initializer hoặc Flyway/Liquibase"] --> DB
    V["VectorStore / RAG (nếu có)"] --> VD[("Bảng và chỉ mục vector riêng")]
```

Bảng do JDBC Chat Memory quản lý có tên mặc định **`SPRING_AI_CHAT_MEMORY`**. Một số trường quan trọng trong schema Spring AI 2.0+:

| Thành phần | Vai trò |
| --- | --- |
| `conversation_id` | Nhóm các message thuộc cùng cuộc hội thoại; bản PostgreSQL chuẩn thường khai báo `VARCHAR(36)`, vì vậy phải kiểm tra độ dài ID. |
| `content` | Nội dung được repository ghi lại; có thể là thông tin riêng tư. |
| `type` | Vai trò message như `USER`, `ASSISTANT`, `SYSTEM` hoặc giá trị mà schema hỗ trợ. |
| `"timestamp"` | Thời điểm tạo message; giá trị được trả về trong metadata theo API JDBC mới. |
| `sequence_id` | Vị trí của message trong một conversation; được bổ sung ở Spring AI **2.0** để bảo đảm thứ tự ổn định. |
| Chỉ mục theo `conversation_id` và thứ tự | Tăng hiệu quả đọc lịch sử đúng trình tự; tên và cú pháp index tùy script/DB vendor. |

**Tạo bảng thành công không bảo đảm đã dùng đúng repository.** Nếu cấu hình bean vẫn trỏ đến `InMemoryChatMemoryRepository` thì hệ thống có thể tiếp tục mất lịch sử sau restart, dù database đã có bảng. Ngược lại, dùng JDBC mà không tạo bảng/schema cần thiết thì lần đọc/ghi đầu tiên có thể phát sinh lỗi SQL.

**JDBC Chat Memory không phải kho lưu toàn bộ lịch sử.** `MessageWindowChatMemory` loại bớt message ngoài cửa sổ, rồi `ChatMemoryRepository.saveAll` lưu lại danh sách đã chọn. Database bền vững giúp giữ phần bộ nhớ còn lại qua restart, nhưng các lượt đã bị loại khỏi cửa sổ có thể không còn trong bảng. Nếu cần nhật ký hội thoại đầy đủ, hãy thiết kế hệ thống lưu history riêng hoặc cân nhắc Session Memory.

## 2. Hai chiến lược tạo schema và thời điểm dùng

Có hai cách cơ bản:

1. **Schema initializer của Spring AI:** cho framework chạy script SQL đóng gói theo database khi ứng dụng khởi động. Hữu ích cho bài lab, database nhúng, hoặc database mới dùng riêng cho phát triển.
2. **Migration có phiên bản:** tạo các file SQL/changeset có thứ tự, được Flyway hoặc Liquibase áp dụng một lần có kiểm soát. Đây là hướng phù hợp cho staging/production và cho cả môi trường phát triển khi muốn mọi môi trường tuân theo một lịch sử schema.

| Tiêu chí | Spring AI tự khởi tạo | Flyway/Liquibase |
| --- | --- | --- |
| Nguồn SQL | `schema-@@platform@@.sql` trong thư viện, hoặc script tùy chỉnh. | File migration được version control và review. |
| Quản lý lần chạy | Dựa vào thuộc tính `initialize-schema` và hành vi script. | Ghi nhận lịch sử version/checksum trong database. |
| Thay đổi bảng đã có | Không thay thế quy trình nâng cấp có backfill dữ liệu. | Có thể bổ sung cột, backfill, index, đổi constraint theo từng version. |
| Phát hiện drift | Hạn chế; dễ phụ thuộc nội dung script trong bản thư viện. | Theo dõi migration đã áp dụng và kiểm tra checksum/drift. |
| Dùng ở đâu | Local/sandbox mới tạo. | Staging, production, môi trường chia sẻ; rất nên áp dụng cho local khi đã chọn migration. |

Không để hai công cụ cùng “sở hữu” một bảng: nếu Flyway/Liquibase là chủ sở hữu schema, hãy đặt `spring.ai.chat.memory.repository.jdbc.initialize-schema=never`. Nếu dùng schema initializer cho một lab tạm thời, đừng đồng thời đưa cùng lệnh `CREATE TABLE` vào Flyway của lab đó.

## 3. Ba chế độ initialize-schema của JDBC Chat Memory

Spring AI cung cấp nhóm thuộc tính sau (dành cho nhánh Chat Memory):

| Thuộc tính | Ý nghĩa | Giá trị mặc định |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | Quyết định có chạy script DDL khi khởi động. | `embedded` |
| `spring.ai.chat.memory.repository.jdbc.schema` | Đường dẫn script SQL, có thể chứa placeholder database. | `classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql` |
| `spring.ai.chat.memory.repository.jdbc.platform` | Chỉ định tên nền tảng để giải quyết `@@platform@@` khi cần. | Tự phát hiện |

Các chế độ:

- **`embedded` (mặc định):** chỉ tự tạo bảng khi DataSource là loại database nhúng được nhận diện. Với PostgreSQL/MySQL bên ngoài, chế độ này **không tự tạo bảng**.
- **`always`:** chạy initializer mỗi lần startup trong môi trường đã bật. Dùng cho một DB phát triển mới nếu muốn tiện thử nhanh; cần biết script có an toàn khi chạy lại hay không và không dùng làm cách upgrade schema cũ.
- **`never`:** không chạy initializer của JDBC Chat Memory. Dùng khi Flyway/Liquibase hoặc DBA quản lý schema.

Ví dụ khai báo trong YAML:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: embedded
```

**Đừng nhầm** `spring.ai.chat.memory.repository.jdbc.initialize-schema` với `spring.sql.init.mode` (initializer SQL chung của Spring Boot) hoặc `spring.jpa.hibernate.ddl-auto` (Hibernate/JPA). Đây là các cơ chế riêng, có thể tương tác hoặc va chạm nếu cùng tạo một bảng. `SPRING_AI_CHAT_MEMORY` không phải entity JPA của ứng dụng.

Placeholder `@@platform@@` thuộc đường dẫn **tài nguyên SQL của Spring AI**, không phải biến môi trường `${...}` do Spring Boot giải quyết. Nếu auto-detect nền tảng sai, kiểm tra driver/JDBC metadata trước khi cân nhắc đặt `platform` thủ công.

## 4. Thiết lập một lab phát triển với H2

Để thử nhanh quá trình tự tạo bảng, H2 là lựa chọn nhẹ. Ví dụ dưới đây giả định dự án Spring Boot sử dụng **một bản Spring AI đồng nhất**, có BOM/dependency management tương ứng, và chọn thư viện Chat Memory JDBC.

### 4.1. Khai báo dependencies

Ví dụ Gradle (Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'com.h2database:h2'
}
```

Spring AI starter cần được quản lý phiên bản qua BOM tương ứng với Spring Boot và bản Spring AI của dự án. Với Maven, artifact tương ứng là:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>runtime</scope>
</dependency>
```

Không thêm provider mô hình hay API key nếu mục tiêu bài lab chỉ là kiểm tra `ChatMemory.add`/`get`: thao tác repository có thể chạy độc lập với LLM. Nếu tích hợp thêm `ChatClient` thật, cần model/provider hợp lệ và chi phí phát sinh từ các lời gọi AI.

### 4.2. Cấu hình profile local

```yaml
# src/main/resources/application-local.yml
spring:
  datasource:
    url: jdbc:h2:mem:ai_memory_lab;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
    password: ""
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: embedded
```

Chạy ứng dụng với profile `local` được cấp từ môi trường chạy, ví dụ `SPRING_PROFILES_ACTIVE=local`. Dấu `;DB_CLOSE_DELAY=-1` chỉ giữ cơ sở dữ liệu H2 trong vòng đời JVM khi connection tạm đóng; **không** giúp dữ liệu sống qua lần dừng JVM.

Ở lần startup, initializer có thể tạo bảng `SPRING_AI_CHAT_MEMORY`. Để kiểm tra, dùng database console hoặc JDBC metadata của H2 trong môi trường thử. Không cần mở H2 web console công khai; nếu bật console trong local, giới hạn truy cập vào máy phát triển.

### 4.3. Thực hiện thao tác ghi và đọc không cần gọi model

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JdbcMemoryLab {

    @Bean
    CommandLineRunner memorySmokeTest(ChatMemory memory) {
        return args -> {
            String id = "9b5aac96-6c73-4dfc-a4db-5bc2b734a914";

            memory.add(id, new UserMessage("Đây là dữ liệu thử cho JDBC."));
            memory.add(id, new AssistantMessage("Đã ghi nhận."));

            List<Message> messages = memory.get(id);
            if (messages.size() != 2) {
                throw new IllegalStateException("JDBC memory readback failed");
            }

            System.out.println("Memory readback count = " + messages.size());
        };
    }
}
```

ID minh họa theo dạng UUID dài 36 ký tự, phù hợp schema `VARCHAR(36)` của JDBC Chat Memory phổ biến. Ví dụ giả định auto-configuration đã tạo bean `ChatMemory` dựa trên repository JDBC và không có bean tùy chỉnh khác ghi đè. Nếu cần tự tạo memory, truyền `JdbcChatMemoryRepository` vào `MessageWindowChatMemory.builder().chatMemoryRepository(repository)`.

Đoạn `CommandLineRunner` chỉ nên bật trong bài lab/profiles thử nghiệm. Không đưa nó vào production, vì mỗi lần khởi động sẽ ghi lại dữ liệu. Khi chạy thật, ứng dụng cần chọn conversation ID riêng theo người dùng đã xác thực.

### 4.4. Nếu cần kiểm tra khả năng lưu qua restart

H2 in-memory mất dữ liệu khi JVM dừng. Muốn kiểm tra **lưu bền** ở local, dùng PostgreSQL phát triển, hoặc H2 file database với JDBC URL phù hợp (ví dụ `jdbc:h2:file:./.local/ai-memory-db`). Với H2 file, không dùng cùng một file DB cho nhiều tiến trình cạnh tranh và không commit file dữ liệu vào Git. Việc “readback trong cùng tiến trình” chỉ chứng minh thao tác read/write, chưa chứng minh persistence sau restart.

## 5. Dùng PostgreSQL phát triển với initialize-schema: always

Khi muốn thử đúng loại database dự kiến dùng ở production, cấu hình PostgreSQL local có tài khoản, database và quyền riêng. Ví dụ:

```yaml
# src/main/resources/application-local-postgres.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/ai_memory_lab
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
```

Cần có PostgreSQL JDBC driver:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
```

Trong ví dụ, `CHAT_DB_USER`/`CHAT_DB_PASSWORD` phải được cấp ngoài repository. Không ghi giá trị thật vào YAML hoặc log. Tài khoản lab được phép tạo bảng/index trong database riêng; tài khoản ứng dụng production không nhất thiết phải có quyền DDL.

**`always` không có nghĩa là schema migration tự động.** Nếu bảng đã tồn tại từ Spring AI 1.x và bản 2.x yêu cầu thêm `sequence_id`, việc chạy lại script `CREATE TABLE IF NOT EXISTS` sẽ không thêm cột còn thiếu. Khi nâng phiên bản, phải tạo migration bổ sung và backfill dữ liệu, hoặc quyết định xóa toàn bộ bộ nhớ thử nghiệm nếu thật sự có thể mất dữ liệu.

Khi database staging/production đã có dữ liệu, không dùng cách “xóa bảng cho chạy được”. Xóa sẽ làm mất lịch sử đang còn trong chat memory; cần quyết định retention, backup và migration có kiểm soát.

## 6. Chuyển sang Flyway: một chủ sở hữu schema

Trong môi trường chia sẻ, nên đưa cấu trúc database vào source control bằng **migration có phiên bản**. Ví dụ với Flyway và PostgreSQL:

### 6.1. Dependencies và cấu hình

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
    implementation 'org.flywaydb:flyway-core'
    // Với Flyway đời mới, PostgreSQL có thể cần module database riêng:
    runtimeOnly 'org.flywaydb:flyway-database-postgresql'
}
```

Các version phải đồng bộ với dependency management của dự án; đừng tùy tiện trộn Spring Boot, Flyway và driver khác đời.

```yaml
# application-staging.yml hoặc application-prod.yml
spring:
  datasource:
    url: ${CHAT_DB_URL}
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
  flyway:
    enabled: true
    locations: classpath:db/migration
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

Spring Boot sẽ tích hợp Flyway vào quá trình khởi tạo database theo cơ chế của Boot. Lịch sử migration được theo dõi trong bảng `flyway_schema_history`. Lần khởi động sau, Flyway biết migration nào đã chạy và kiểm tra checksum; không cần chạy lại thủ công từng lệnh `CREATE TABLE`.

### 6.2. Tổ chức thư mục migration

```text
src/main/resources/
  application.yml
  application-local.yml
  application-prod.yml
  db/
    migration/
      V1__create_chat_memory_schema.sql
      V2__add_chat_memory_indexes.sql
      V3__future_change.sql
```

Tên `V1`, `V2` chỉ minh họa **thứ tự version của schema cho một database mới**. Không tạo file `V2` chỉ vì bản Spring AI là 2.0: version Flyway của dự án và version thư viện là hai thứ khác nhau. Nếu V1 được tạo ngay từ schema Spring AI 2.x thì nó **đã phải có `sequence_id`**, không cần migration thêm cột lần nữa.

Với một ứng dụng mới, cách an toàn nhất là lấy **script DDL PostgreSQL đúng với artifact Spring AI đã chốt phiên bản**, đặt nội dung đã review vào `V1__create_chat_memory_schema.sql`, rồi để Flyway áp dụng. Trong jar Spring AI, template script thông thường là:

```text
classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-postgresql.sql
```

Có thể lấy từ dependency jar hoặc source tag tương ứng và rà soát độ dài cột, kiểu dữ liệu, check constraints và các index. **Đừng viết một DDL “tương tự” rồi mặc định tương thích vĩnh viễn với bản Spring AI mới hơn.**

Để thấy cấu trúc SQL cần hiểu, đây là **bản minh họa PostgreSQL cho một schema mới kiểu Spring AI 2.0+**; trước khi dùng thực tế, hãy đối chiếu với SQL gốc của artifact:

```sql
-- V1__create_chat_memory_schema.sql (minh họa cho database mới)
CREATE TABLE IF NOT EXISTS spring_ai_chat_memory (
    conversation_id VARCHAR(36) NOT NULL,
    sequence_id BIGINT NOT NULL,
    "timestamp" TIMESTAMP NOT NULL,
    type VARCHAR(10) NOT NULL,
    content TEXT NOT NULL,
    CONSTRAINT chat_memory_role_check
        CHECK (type IN ('USER', 'ASSISTANT', 'SYSTEM', 'TOOL'))
);

CREATE INDEX IF NOT EXISTS chat_memory_lookup_by_position
    ON spring_ai_chat_memory (conversation_id, sequence_id);

CREATE INDEX IF NOT EXISTS chat_memory_lookup_by_time
    ON spring_ai_chat_memory (conversation_id, "timestamp");
```

Các tên constraint/index ở ví dụ mang tính minh họa; script chuẩn của Spring AI đặt tên index riêng. Khi triển khai thật, nên dùng script đã chốt và **không đổi tên index giữa chừng**, đặc biệt nếu migration ở các bước sau tham chiếu tên đó.

### 6.3. Chọn một thời điểm thực thi migration

Có thể để Flyway chạy khi Spring Boot startup hoặc trong một job/pipeline riêng trước khi triển khai application. Với production, một bước migrate chuyên trách có quyền DDL còn tiến trình ứng dụng chỉ có quyền DML thường dễ kiểm soát hơn. Nếu ứng dụng tự migrate khi startup, cần xét đến trường hợp nhiều instance khởi chạy cùng lúc, rollback deploy và khóa migration theo cơ chế của Flyway.

Không nên cùng lúc bật cả:

```yaml
spring:
  flyway:
    enabled: true
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always # Không phù hợp khi Flyway sở hữu bảng.
```

Thay dòng cuối bằng `never`, rồi xác minh migration chạy **trước** khi có lời gọi JDBC memory đầu tiên.

## 7. Nâng schema Spring AI 1.x lên 2.0+: cột sequence_id

Một thay đổi quan trọng khi nâng từ Spring AI 1.x lên **2.0** là việc bổ sung `sequence_id` để sắp thứ tự message ổn định. Trước đó, một số database dựa vào `timestamp`; độ chính xác thời gian có thể khiến nhiều message ghi gần nhau có cùng mốc giờ và kết quả đọc không nhất quán.

Với **database PostgreSQL đã có bảng Chat Memory từ 1.x**, kế hoạch migration cần:

1. Sao lưu hoặc có phương án phục hồi dữ liệu cần giữ, xác nhận schema hiện tại.
2. Thêm cột `sequence_id` ở trạng thái cho phép NULL tạm thời.
3. Đánh số message theo từng `conversation_id`, dùng thời điểm cũ để suy ra thứ tự; nếu timestamp trùng nhau, cần quy tắc phụ và thừa nhận không thể khôi phục chính xác thứ tự ban đầu nếu dữ liệu không có khóa phân biệt.
4. Backfill tất cả hàng, chuyển cột sang `NOT NULL`, tạo index theo conversation và sequence.
5. Kiểm tra dữ liệu cũ vẫn đọc đúng thứ tự, sau đó mới chạy ứng dụng Spring AI bản mới.

Ví dụ **migration PostgreSQL cho bảng đang tồn tại** (tham khảo ý tưởng từ Spring AI 2.0 Upgrade Notes, cần rà soát trước khi chạy trên dữ liệu thật):

```sql
-- V_next__chat_memory_sequence_id.sql
-- Chỉ dùng khi bảng 1.x đã tồn tại và chưa có sequence_id.
ALTER TABLE spring_ai_chat_memory
    ADD COLUMN sequence_id BIGINT;

WITH ranked AS (
    SELECT
        ctid AS row_locator,
        ROW_NUMBER() OVER (
            PARTITION BY conversation_id
            ORDER BY "timestamp", ctid
        ) - 1 AS new_seq
    FROM spring_ai_chat_memory
)
UPDATE spring_ai_chat_memory AS target
SET sequence_id = ranked.new_seq
FROM ranked
WHERE target.ctid = ranked.row_locator;

ALTER TABLE spring_ai_chat_memory
    ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX spring_ai_chat_memory_conversation_id_sequence_id_idx
    ON spring_ai_chat_memory (conversation_id, sequence_id);
```

**Giới hạn của ví dụ:** `ctid` là locator nội bộ của **PostgreSQL**, không dùng trên MySQL, SQL Server hay Oracle; câu lệnh chỉ có ý nghĩa khi bảng chưa có cột/index đó. Với bản gốc có nhiều message cùng timestamp, thứ tự lịch sử có thể vốn đã không xác định được; `ctid` chỉ tạo một thứ tự phụ trong lần migration, không phục hồi tri thức đã mất. Nếu file migration của dự án đã tạo index tương ứng, không tạo lại.

Trong một số môi trường local không chứa dữ liệu cần giữ, lựa chọn đơn giản hơn là xóa và tạo lại **database thử nghiệm** theo script mới. Chỉ dùng khi đã chắc chắn đây là dữ liệu có thể bỏ, tuyệt đối không tự động áp dụng cách này với staging/production.

### Vì sao phải backfill trước khi đặt NOT NULL?

Nếu thêm thẳng cột `sequence_id BIGINT NOT NULL` vào bảng đang có hàng, các dòng cũ không có giá trị sẽ vi phạm ràng buộc. Trình tự `ADD COLUMN nullable → UPDATE → SET NOT NULL → CREATE INDEX` giúp migration có thể hoàn tất với dữ liệu hiện có.

Kiểm tra sau migration, ví dụ PostgreSQL:

```sql
-- Tất cả message đều đã được gán vị trí:
SELECT COUNT(*) AS missing_sequence
FROM spring_ai_chat_memory
WHERE sequence_id IS NULL;

-- Không có hai message cùng vị trí trong cùng conversation:
SELECT conversation_id, sequence_id, COUNT(*) AS duplicated
FROM spring_ai_chat_memory
GROUP BY conversation_id, sequence_id
HAVING COUNT(*) > 1;

-- Kiểm tra vài conversation giả ở môi trường thử:
SELECT conversation_id, sequence_id, type, "timestamp"
FROM spring_ai_chat_memory
WHERE conversation_id = '9b5aac96-6c73-4dfc-a4db-5bc2b734a914'
ORDER BY sequence_id;
```

Nếu database đã có dữ liệu, kiểm tra cả tổng số hàng trước/sau, quyền truy cập, khóa/index và khả năng đọc bằng repository bản mới. Không cần in `content` để đối chiếu thứ tự, tránh đưa thông tin hội thoại vào log hoặc báo cáo.

## 8. Liquibase là phương án thay thế Flyway

Nếu dự án đã dùng **Liquibase**, có thể quản lý schema bằng changelog có ID, author, checksum và thứ tự phụ thuộc thay vì dùng file `V1__...sql` của Flyway.

```yaml
# application-prod.yml - phần liên quan
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

Luồng triển khai tương tự:

- Changelog đầu tiên tạo bảng từ DDL tương thích với JDBC repository đang sử dụng.
- Changeset tiếp theo thực hiện thay đổi như bổ sung `sequence_id` và backfill nếu đang nâng schema cũ.
- Mỗi thay đổi được review và version control; không chỉnh sửa tùy tiện changeset đã chạy ở môi trường khác.
- Ứng dụng sử dụng tài khoản có quyền phù hợp, không cần tự tạo bảng sau mỗi lần startup.

**Chỉ chọn một công cụ làm chủ sở hữu schema cho một database.** Nếu đang có Flyway, không tự thêm Liquibase chạy cùng lúc trên các bảng đó mà thiếu kế hoạch chuyển quyền sở hữu và baseline.

## 9. Schema của Session Memory 2.1 là hệ thống khác

Trong Spring AI **2.1**, triển khai mới được khuyến nghị sử dụng `SessionService` và `JdbcSessionRepository`. Đây là hệ thống lưu **event log** của session, có compaction và chính sách chọn active view. Starter, property và bảng hoàn toàn khác với JDBC Chat Memory.

| Chat Memory JDBC (API cũ) | Session Memory JDBC (hướng mới) |
| --- | --- |
| Starter: `spring-ai-starter-model-chat-memory-repository-jdbc` | Starter: `spring-ai-starter-model-session-jdbc` |
| Repository: `JdbcChatMemoryRepository` | Repository: `JdbcSessionRepository` |
| Bảng: `SPRING_AI_CHAT_MEMORY` | `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT` |
| Property: `spring.ai.chat.memory.repository.jdbc.initialize-schema` | `spring.ai.session.repository.jdbc.initialize-schema` |
| Script: `org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql` | `org/springframework/ai/session/jdbc/schema-@@platform@@.sql` |
| Dữ liệu: các message đang được memory window giữ | Event log theo session; view/compaction quyết định phần dùng trong prompt |
| Tool messages: JDBC Chat Memory cũ có giới hạn hỗ trợ | Session JDBC lưu được các dạng event, tool calls và tool results theo hợp đồng session |

**Không đổi property Chat Memory sang property Session rồi kỳ vọng dữ liệu tự chuyển.** Bảng `SPRING_AI_CHAT_MEMORY` không được `JdbcSessionRepository` tự nhận là một session; cần migration/nhập dữ liệu nghiệp vụ riêng nếu muốn bảo tồn các cuộc hội thoại cũ. Session JDBC 2.1 hiện hỗ trợ PostgreSQL, MySQL/MariaDB, SQL Server và H2 theo tài liệu chính thức; kiểm tra version vì danh sách dialect có thể thay đổi.

### Khởi tạo Session JDBC trên database phát triển

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-session-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
```

```yaml
# application-local-postgres.yml (khi dùng Session Memory 2.1)
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/ai_memory_lab
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
  ai:
    session:
      repository:
        jdbc:
          initialize-schema: always
```

Khi chuyển sang Flyway/Liquibase, đặt property session ở `never` rồi lấy **schema-session PostgreSQL chính xác theo version** (ví dụ `org/springframework/ai/session/jdbc/schema-postgresql.sql`) đưa vào migration đầu tiên cho session. Không chép script Chat Memory sang migration Session JDBC.

Session JDBC có các bảng liên kết bằng khóa ngoại và event log có thứ tự. Bởi vậy, việc khởi tạo thiếu một bảng như `AI_SESSION_INDEX` hoặc `AI_SESSION_EVENT` vẫn có thể khiến repository không hoạt động dù bảng `AI_SESSION` đã tồn tại.

## 10. Vòng đời migration: từ phát triển đến production

Một quy trình minh họa:

```mermaid
flowchart TD
    A["Chốt phiên bản Spring AI và database"] --> B["Lấy DDL gốc đúng version"]
    B --> C["Tạo / review migration trong Git"]
    C --> D["Chạy trên DB trống ở môi trường dev"]
    D --> E["Thử nâng DB mẫu có dữ liệu cũ"]
    E --> F["Kiểm tra schema + readback + quyền truy cập"]
    F --> G{"Đạt yêu cầu?"}
    G -- "Chưa" --> C
    G -- "Đạt" --> H["Backup và triển khai migration ở staging"]
    H --> I["Đánh giá rollout, monitoring, rollback"]
    I --> J["Chạy production bằng quy trình có quyền DDL riêng"]
```

Trước khi áp dụng migration vào một database đã sử dụng, cần trả lời:

- Bản schema trước là gì và có cần giữ dữ liệu chat memory không?
- Migration mới là **tạo bảng mới** hay **nâng bảng cũ**? Có index/constraint nào đã tồn tại?
- Khi chuyển từ Spring AI 1.x sang 2.0+, cột `sequence_id` đã có chưa?
- Nếu chuyển sang Session JDBC, cần nhập dữ liệu cũ như thế nào? Có giữ lại dữ liệu thô hay chỉ những cuộc hội thoại còn hoạt động?
- Người chạy migration có quyền DDL, còn ứng dụng có thể hoạt động bằng quyền DML hạn chế không?
- Có thể rollback code khi schema đã thay đổi? Nếu thay đổi không tương thích, có cần chiến lược expand/contract để hai version chạy song song?
- Bản backup có kiểm thử phục hồi không, nhất là khi backfill hoặc tái tạo index trên bảng lớn?

Không sửa file migration đã được áp dụng ở staging/production chỉ để “sửa cho chạy” nếu có lịch sử checksum; hãy tạo một migration kế tiếp. Không bật `baselineOnMigrate` bừa bãi với database lạ chỉ để bỏ qua cảnh báo: baseline sai có thể khiến hệ thống tin rằng DDL đã được tạo đầy đủ dù thực tế thiếu bảng.

## 11. Kiểm tra và xử lý lỗi khi khởi tạo schema

### 11.1. Kiểm tra bảng và cột

Với PostgreSQL, có thể truy vấn metadata mà không xem nội dung nhạy cảm:

```sql
-- Bảng đã tồn tại trong schema ứng dụng chưa?
SELECT table_schema, table_name
FROM information_schema.tables
WHERE lower(table_name) = 'spring_ai_chat_memory';

-- Có những cột nào và constraint NULL ra sao?
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE lower(table_name) = 'spring_ai_chat_memory'
ORDER BY ordinal_position;

-- Với Flyway: migration nào đã chạy?
SELECT installed_rank, version, description, success
FROM flyway_schema_history
ORDER BY installed_rank;
```

Nếu ứng dụng dùng schema PostgreSQL ngoài `public`, cần kiểm tra `search_path` và `current_schema()`. Một bảng có thể tồn tại trong schema khác mà JDBC repository không thấy do search path hoặc quyền. Việc nhìn thấy bảng trong công cụ quản trị không đồng nghĩa user kết nối của ứng dụng có quyền `SELECT`/`INSERT`/`DELETE`.

### 11.2. Những lỗi phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `relation "spring_ai_chat_memory" does not exist` | Đang dùng PostgreSQL nhưng `initialize-schema=embedded`; Flyway chưa chạy; sai schema/search path | Kiểm tra profile, DataSource, Flyway history và `information_schema.tables`. |
| `permission denied for table/schema` | User ứng dụng thiếu quyền tạo hoặc truy vấn | Xác nhận tài khoản kết nối; tách quyền migration DDL và runtime DML. |
| `column sequence_id does not exist` | Bảng tạo từ Spring AI 1.x, code đã chuyển 2.x | Tạo migration bổ sung cột, backfill, index; không chỉ chạy initializer. |
| `duplicate relation / table already exists` | Cùng schema được tạo bằng hai cơ chế hoặc script không hỗ trợ rerun | Chọn một owner: initializer hoặc Flyway/Liquibase; review script gốc. |
| `No suitable driver / dialect` | Driver chưa có, JDBC URL sai hoặc database chưa được hỗ trợ | Kiểm tra dependency driver, metadata và dialect của bản Spring AI. |
| `value too long for type character varying(36)` | Conversation ID vượt kích thước cột mặc định | Dùng UUID/ID phù hợp; hoặc thiết kế migration thay cột có kiểm soát. |
| Flyway báo checksum mismatch | File migration đã chạy bị sửa sau đó | Giữ lịch sử; tạo migration mới hoặc thực hiện quy trình repair có review nếu thực sự cần. |
| App khởi động nhưng memory vẫn mất sau restart | Đang inject in-memory bean, hoặc chạy với H2 in-memory | Xác nhận type `ChatMemoryRepository` thực tế và DataSource đang dùng. |
| Session app báo thiếu `AI_SESSION_EVENT` | Chỉ tạo bảng Chat Memory hoặc chạy sai script Session | Kiểm tra starter, property và toàn bộ bảng session. |
| Tool response biến mất khi đọc JDBC chat memory | Repository cũ không lưu được tool-call messages | Xem xét Session JDBC nếu cần giữ toàn bộ chuỗi tool. |

### 11.3. Smoke test sau migration

Kiểm tra khả năng **ghi và đọc lại**, không chỉ kiểm tra table tồn tại:

1. Khởi động ứng dụng bằng profile dự kiến và version Spring AI đã chốt.
2. Xác nhận bean JDBC repository thực sự được sử dụng.
3. Tạo conversation ID riêng trong môi trường thử; thêm `UserMessage`/`AssistantMessage` qua `ChatMemory.add`.
4. Dùng `ChatMemory.get` kiểm tra số lượng, thứ tự và nội dung *trong môi trường thử*.
5. Khởi động lại nếu dùng PostgreSQL hoặc H2 file database, đọc lại với cùng ID.
6. Thử conversation ID khác và xác minh không lẫn dữ liệu.
7. Nếu dùng `MessageWindowChatMemory`, ghi đủ lượt để kiểm tra eviction; đừng nhầm dữ liệu bị loại bởi cửa sổ với lỗi migration.

**Không log toàn bộ nội dung hội thoại production để kiểm tra migration.** Có thể dùng conversation giả, kiểm tra metadata, số message, ID thử nghiệm và mã trạng thái. Database chat memory cần được bảo vệ bằng TLS khi truy cập từ xa, quyền đọc tối thiểu, retention và cơ chế xóa theo chủ sở hữu.

## 12. Quyền riêng tư, chi phí và tính nhất quán khi thay schema

**Quyền riêng tư:** dữ liệu message có thể chứa thông tin cá nhân hoặc bí mật do người dùng nhập. Backup, dump, snapshot dùng để thử migration cũng cần quyền truy cập, thời hạn lưu và chính sách xóa tương ứng. Không copy dữ liệu production vào local chỉ để test một câu lệnh DDL; dùng dữ liệu giả hoặc bản đã được xử lý phù hợp.

**Chi phí:** migration tạo index, backfill cột hoặc kiểm tra dữ liệu trên bảng lớn có thể tốn CPU, I/O, lock và thời gian triển khai. Bộ nhớ `maxMessages` giới hạn số message được lưu trong cửa sổ, nhưng không giới hạn token của một message hoặc số lượng conversation; dung lượng bảng có thể vẫn tăng đáng kể theo số người dùng.

**Tính nhất quán:** `JdbcChatMemoryRepository.saveAll` ghi danh sách message đã chọn theo conversation. Khi hai request cập nhật cùng ID đồng thời, cơ chế đọc–sửa–ghi ở tầng memory có thể gây mất lượt nếu không được điều phối. Migration làm đúng schema không tự giải quyết tranh chấp này; cần kiểm soát concurrency, transaction hoặc xử lý tuần tự theo conversation nếu hệ thống yêu cầu.

**RAG/Vector Store:** nếu hệ thống sử dụng PostgreSQL/pgvector để lưu embedding cho bộ nhớ ngữ nghĩa, đây là **schema và migration khác**. Đừng giả định tạo bảng `SPRING_AI_CHAT_MEMORY` sẽ tạo extension `vector` hoặc bảng embedding. Cấu hình RAG phải có metadata và lọc quyền theo user/tenant trước khi đưa dữ liệu vào prompt.

## 13. Bài thực hành: từ auto-init đến Flyway

**Mục tiêu:** có một database phát triển chạy được với JDBC Chat Memory và quy trình tạo schema có thể lặp lại ở môi trường mới.

1. Tạo ứng dụng demo với `spring-ai-starter-model-chat-memory-repository-jdbc`, H2 driver và `application-local.yml` sử dụng `initialize-schema: embedded`. Chạy smoke test `ChatMemory.add/get` với conversation ID dạng UUID; kiểm tra có bảng `SPRING_AI_CHAT_MEMORY`.
2. Chuyển sang một PostgreSQL lab riêng. Đặt `initialize-schema: always` và cấp thông tin kết nối từ biến môi trường; kiểm tra schema tạo trên database mới.
3. Lấy script vendor `schema-postgresql.sql` **đúng bản Spring AI đang dùng**, đưa vào `db/migration/V1__create_chat_memory_schema.sql`. Bật Flyway và chuyển `initialize-schema: never`; dùng **database lab mới trống** để chứng minh Flyway thực sự tạo schema.
4. Thêm hai lượt hội thoại, đọc lại sau restart và so sánh khi dùng H2 RAM với PostgreSQL. Kiểm tra thứ tự `sequence_id`, quyền đọc của tài khoản ứng dụng và kích thước cửa sổ.
5. Chuẩn bị một database thử có schema Spring AI 1.x, tạo migration bổ sung `sequence_id` theo `Upgrade Notes` rồi xác minh dữ liệu trước/sau. Không áp dụng migration này vào DB đã có cột.
6. Thử đổi một file Flyway đã chạy và quan sát lỗi checksum, sau đó khôi phục file gốc và bổ sung migration mới. Không dùng `clean` để “sửa lỗi” trên database đang chứa dữ liệu cần giữ.
7. (Mở rộng) Thử Session Memory 2.1 bằng starter và schema của `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT` trên một database lab khác; kiểm chứng rằng session không tự đọc bảng Chat Memory cũ.

**Kết quả mong đợi:** chứng minh được chế độ `embedded`, `always` và `never`; áp dụng Flyway trên database mới; kiểm tra readback đúng thứ tự; nhận diện migration `sequence_id`; giải thích rõ quyền sở hữu schema giữa Spring AI initializer và migration tool.

## Tài liệu tham khảo

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `JdbcChatMemoryRepository`, thuộc tính `initialize-schema`, schema, dialect và giới hạn lưu tool messages.
- [Spring AI 2.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): thay đổi cột `sequence_id` và hướng migration từ schema 1.x.
- [Spring AI 2.1 — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): starter, bộ bảng `AI_SESSION*`, script theo vendor và tính nhất quán event log.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, các Advisor và active view.
- [Spring Boot — Database Initialization](https://docs.spring.io/spring-boot/reference/howto/data-initialization.html): SQL init, tương tác JPA và migration tool.
- [Spring Boot — Flyway](https://docs.spring.io/spring-boot/reference/howto/data-initialization.html#howto.data-initialization.migration-tool.flyway): cách tích hợp Flyway vào vòng đời khởi tạo database.
- [Flyway — Versioned Migrations](https://documentation.red-gate.com/fd/versioned-migrations-184127470.html): cách đặt tên và quản lý migration theo version.

