# Giao dịch, kết nối và tranh chấp khi cập nhật cùng hội thoại

## 1. Vấn đề: lưu được hội thoại chưa đồng nghĩa cập nhật đúng

Giả sử một ứng dụng Spring AI sử dụng `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory` và `JdbcChatMemoryRepository` để ghi nhớ hội thoại. Hai yêu cầu HTTP đến gần như đồng thời, đều sử dụng `conversationId = "c-101"`:

- Lượt A: “Tôi thích các ví dụ bằng Java.”
- Lượt B: “Từ nay hãy trả lời bằng tiếng Việt.”

Cả hai có thể đọc cùng trạng thái bộ nhớ cũ, gọi Chat Model độc lập, sau đó ghi trạng thái mới. Nếu lần ghi của B thay thế danh sách mà A vừa lưu, lượt tiếp theo có thể không còn thấy sở thích “ví dụ Java”. Cơ sở dữ liệu vẫn chạy bình thường, các câu lệnh SQL đều thành công, nhưng **một cập nhật hợp lệ đã bị mất**.

Chủ đề này nằm ở giao điểm của ba vấn đề:

1. **Giao dịch (transaction):** các thay đổi SQL cần nhất quán khi có lỗi giữa chừng.
2. **Kết nối (connection):** ứng dụng cần sử dụng `DataSource`, connection pool và timeout hợp lý để không nghẽn hoặc cạn kết nối.
3. **Tranh chấp cập nhật (concurrency):** nhiều lượt dùng chung `conversationId` cần được điều phối để không đọc ngữ cảnh lỗi thời hoặc ghi đè dữ liệu của nhau.

Bài học thuộc chương **Lưu trữ JDBC** của module **SPRING_AI_MEMORY_ADVISORS**. Mục tiêu của module là quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository` và Advisor gắn với `ChatClient`, giới hạn cửa sổ thông điệp, kết hợp Vector Store khi cần bộ nhớ ngữ nghĩa, đồng thời kiểm soát tính nhất quán, chi phí và quyền riêng tư.

### Kết quả mong đợi

Sau bài học, bạn có thể:

- Cấu hình và kiểm tra kết nối JDBC cho Spring AI Chat Memory.
- Phân biệt **atomicity** của một lần ghi với **isolation** giữa nhiều lượt hội thoại.
- Giải thích lỗi *lost update*, thứ tự lượt, *delete–write race* và các trường hợp retry ghi trùng.
- Chọn chiến lược tuần tự hóa theo hội thoại, kiểm soát phiên bản hoặc khóa phù hợp.
- Xác định ranh giới dùng `@Transactional` để không giữ kết nối database xuyên suốt lời gọi LLM.
- Kiểm tra tính đúng bằng thử nghiệm đồng thời, quan sát SQL/pool và trạng thái memory thực.

## 2. Luồng JDBC trong Spring AI Chat Memory

Trong nhánh API `ChatMemory` truyền thống, luồng cơ bản là:

```mermaid
flowchart TD
    A["HTTP request: principal + conversationId"] --> B["Backend kiểm tra quyền"]
    B --> C["ChatClient"]
    C --> D["MessageChatMemoryAdvisor"]
    D --> E["MessageWindowChatMemory"]
    E --> F["JdbcChatMemoryRepository"]
    F <--> G[("DataSource / connection pool")]
    G <--> H[("Database: SPRING_AI_CHAT_MEMORY")]
    D --> I["Chat Model (lời gọi qua mạng)"]
    I --> D
    D --> C
    C --> J["HTTP response"]
```

Các tầng có trách nhiệm khác nhau:

| Thành phần | Công việc chính | Điều nó **không tự đảm bảo** |
| --- | --- | --- |
| `ChatClient` | Tổ chức prompt và gọi mô hình | Không phân quyền `conversationId` thay ứng dụng |
| `MessageChatMemoryAdvisor` | Nạp và cập nhật ngữ cảnh hội thoại | Không bảo đảm hai HTTP request cùng conversation được tuần tự hóa |
| `MessageWindowChatMemory` | Giữ một cửa sổ thông điệp hữu hạn | Không giữ transcript đầy đủ sau khi thông điệp bị loại |
| `JdbcChatMemoryRepository` | Đọc, ghi thay thế hoặc xóa message trong database | Không bảo đảm toàn bộ vòng model/tool/HTTP là một transaction |
| `DataSource` / HikariCP | Cấp phát và tái sử dụng kết nối JDBC | Không giải quyết lost update của logic nghiệp vụ |
| Database | Duy trì ràng buộc, transaction và isolation SQL | Không tự biết lượt nào trong hội thoại phải chạy trước |

### 2.1. Hợp đồng đặc biệt quan trọng của `saveAll`

`ChatMemoryRepository` có các phương thức chính:

```java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
```

**`saveAll` có nghĩa là “thay thế toàn bộ thông điệp của hội thoại bằng danh sách mới”**, không phải “thêm các thông điệp mới vào cuối bảng”. `MessageWindowChatMemory` sử dụng đặc điểm này để duy trì cửa sổ: những message đã bị loại khỏi danh sách mới cũng không còn trong trạng thái repository được lưu.

Ví dụ biểu diễn mục đích:

```text
Trước saveAll("c-101", [M3, M4, M5]):
    DB: [M1, M2, M3, M4]

Sau saveAll thành công:
    DB: [M3, M4, M5]
```

Hành vi ghi thay thế là lý do cần giao dịch ở repository và cũng là nguồn phát sinh *lost update* nếu nhiều luồng tự xây danh sách mới từ cùng một bản đọc cũ.

### 2.2. Thứ tự thông điệp và khả năng lưu tool call

Trong Spring AI 2.1, `JdbcChatMemoryRepository` đọc thông điệp theo thứ tự cũ đến mới, sử dụng cột `sequence_id`; thời điểm tạo có thể đọc từ metadata với khóa `JdbcChatMemoryRepository.CONVERSATION_TS`. Từ nhánh 2.0, schema đã bổ sung `sequence_id` nên cần migration khi nâng cấp bảng cũ.

Repository JDBC của dòng Chat Memory này **không lưu đầy đủ thông điệp tool call**: `AssistantMessage` chứa tool calls và `ToolResponseMessage` được lọc khi lưu. Vì vậy không nên coi bảng JDBC là nguồn transcript/audit đầy đủ của một agent có công cụ. Nếu cần lưu toàn bộ sự kiện, dùng kho lịch sử riêng hoặc xem Session Memory ở phần sau.

## 3. Cấu hình kết nối: starter, `DataSource` và schema

Để dùng JDBC repository, thêm starter tương ứng. Phiên bản Spring AI cần do BOM quản lý:

```xml
<!-- Thêm trong phần <dependencies> của pom.xml;
     giả định dự án đã import spring-ai-bom. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>

<!-- Driver PostgreSQL, phiên bản có thể do Spring Boot BOM quản lý. -->
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Với Gradle Kotlin DSL, khai báo tương đương:

```kotlin
implementation("org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc")
runtimeOnly("org.postgresql:postgresql")
```

Ví dụ `application.yml` cho PostgreSQL và HikariCP:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 10
      connection-timeout: 30000
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

Các biến `DB_URL`, `DB_USERNAME`, `DB_PASSWORD` được cung cấp từ môi trường hoặc hệ thống secrets. Ví dụ `DB_URL` có dạng `jdbc:postgresql://localhost:5432/chatdb` trong môi trường phát triển. Không commit mật khẩu thật vào repository.

**Giải thích các giá trị:** `maximum-pool-size: 10` là giới hạn tối đa 10 kết nối hoạt động trong pool ở ví dụ, **không phải** con số tối ưu cho mọi hệ thống. `connection-timeout: 30000` quy định tối đa khoảng 30 giây chờ lấy connection từ pool, **không phải** thời gian chờ phản hồi của LLM hay timeout của toàn transaction. Cần chọn pool theo năng lực database và số SQL request đồng thời, đo bằng số liệu thực tế.

### 3.1. Ai tạo kết nối?

Trong ứng dụng Spring Boot, `DataSource` thường được quản lý bởi Spring Boot và pool HikariCP. `JdbcTemplate`/`JdbcChatMemoryRepository` nhận connection thông qua `DataSource`, sử dụng cho SQL rồi trả lại pool khi xong; application không cần mở một connection riêng cho mỗi hội thoại.

**Không giữ `Connection` trong biến instance hoặc map `conversationId -> Connection`.** Một conversation có thể tồn tại hàng tháng, trong khi JDBC connection là tài nguyên ngắn hạn, có thể bị mạng hoặc DB đóng và không nên gắn với vòng đời hội thoại.

Phân biệt ba khóa:

- `conversationId`: định danh **ngữ cảnh hội thoại**.
- `Connection`: tài nguyên database ngắn hạn lấy từ pool để thực hiện SQL.
- Transaction: nhóm câu lệnh có cùng ranh giới commit/rollback và yêu cầu isolation.

Một hội thoại có thể đọc/ghi bằng nhiều connection ở các thời điểm khác nhau. Một connection cũng lần lượt phục vụ nhiều hội thoại, miễn là không bị dùng đồng thời trái hợp đồng.

### 3.2. Khởi tạo schema và migration

`JdbcChatMemoryRepository` mặc định sử dụng bảng `SPRING_AI_CHAT_MEMORY`. Thuộc tính `spring.ai.chat.memory.repository.jdbc.initialize-schema` chấp nhận:

| Giá trị | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| `embedded` | Mặc định, khởi tạo schema cho DB nhúng đủ điều kiện | Demo với H2/HSQLDB |
| `always` | Yêu cầu khởi tạo schema khi ứng dụng khởi động | Môi trường thử nghiệm được phép thay đổi schema |
| `never` | Không tự khởi tạo | Production có Flyway/Liquibase/migration riêng |

Không tự viết một bảng tùy ý thiếu `sequence_id` rồi giả định Spring AI 2.1 sẽ chạy đúng. Khi nâng cấp từ schema cũ, áp dụng migration tương ứng với version trước khi nhận traffic. Thông tin về cách sắp xếp cột và các dialect hỗ trợ cần lấy từ tài liệu của đúng bản Spring AI đang dùng; lỗi schema thường biểu hiện thành lỗi SQL ngay lúc đọc/ghi chứ không phải lỗi của model.

### 3.3. Đảm bảo đúng bean đang được dùng

Để tạo memory một cách minh bạch với repository đã được Spring auto-configure:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {
    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }
}
```

Ví dụ giả định ứng dụng chỉ có **một** `ChatMemoryRepository` phù hợp. Nếu có nhiều repository, dùng `@Qualifier` hoặc cấu hình rõ để tránh trường hợp service xóa/ghi vào DB A trong khi Advisor đọc DB B. Khi Spring AI đã auto-configure `ChatMemory` bean theo ứng dụng, không tạo bean trùng nếu không cần.

## 4. Giao dịch SQL giải quyết điều gì?

Một transaction trong database có các thuộc tính thường được mô tả bằng ACID:

| Thuộc tính | Ý nghĩa với JDBC memory |
| --- | --- |
| Atomicity | Nếu thao tác thay thế message gồm nhiều SQL statement, tránh lưu trạng thái dang dở khi một bước thất bại |
| Consistency | Dữ liệu sau commit tuân thủ các ràng buộc DB đã định nghĩa |
| Isolation | Kiểm soát những gì các transaction đồng thời nhìn thấy và tác động lẫn nhau |
| Durability | Thay đổi đã commit tồn tại theo cam kết của DB/cấu hình lưu trữ |

Trong các bản đầu của JDBC Chat Memory, `saveAll` sử dụng xóa + chèn lại các message; Spring AI đã bổ sung transaction support cho thao tác này từ năm 2025. Vì thế, khi học bản **Spring AI 2.1**, không nên mặc định khẳng định `saveAll` hoàn toàn không có transaction. Dù thao tác thay thế bản ghi đã được bảo vệ như một đơn vị, **vẫn cần xử lý tranh chấp giữa nhiều lượt hội thoại**.

### 4.1. Atomicity khác với lost update

Xét bộ nhớ ban đầu có `[M0]`. Hai request cùng lấy một bản đọc:

| Thời điểm | Request A | Request B | Dữ liệu sau bước |
| --- | --- | --- | --- |
| T0 | Đọc `[M0]` | | `[M0]` |
| T1 | | Đọc `[M0]` | `[M0]` |
| T2 | Xây `[M0, A]` và gọi `saveAll` | | `[M0, A]` |
| T3 | | Xây `[M0, B]` và gọi `saveAll` | **`[M0, B]`** |

Mỗi lần `saveAll` có thể commit thành công với tính nguyên tử. Nhưng request B đã ghi danh sách dựa trên **trạng thái T1**, nên không chứa A. Kết quả là **lost update**: A bị mất khỏi ngữ cảnh sau T3. Một transaction chỉ bao quanh riêng lần `saveAll` không tự biết rằng B đã tính toán từ bản đọc cũ.

Nếu cả hai request còn gọi mô hình trước khi save, vấn đề nghiêm trọng hơn: phản hồi A và B đều có thể được tạo từ cùng history, tức **tính nhất quán hội thoại bị sai ngay từ bước dựng prompt**, trước khi database tranh chấp.

### 4.2. Các kiểu tranh chấp khác

| Hiện tượng | Diễn giải | Hệ quả |
| --- | --- | --- |
| *Lost update* | Hai luồng đọc một trạng thái rồi lần lượt ghi đè | Mất tin nhắn hợp lệ |
| *Stale read* | Lượt B lấy history trước khi A ghi phản hồi | B trả lời thiếu ngữ cảnh mới nhất |
| *Delete–write race* | A xóa conversation, B kết thúc sau và ghi message | Hội thoại “đã xóa” xuất hiện lại |
| *Duplicate request* | HTTP retry chạy lại lượt A | Trùng message, tốn token, có thể gọi tool hai lần |
| *Out-of-order completion* | Lượt B trả lời xong trước A | Lịch sử và ý nghĩa đối thoại lệch thứ tự |
| *Deadlock / lock wait* | Nhiều transaction giữ khóa đối nghịch hoặc chờ nhau | Timeout/rollback, cần retry có giới hạn |

**Không kết luận “JDBC đã có transaction nên mọi lượt song song đều an toàn”.** Transaction database bảo vệ phạm vi SQL, còn thứ tự các lượt model là quyết định orchestration của ứng dụng.

## 5. `@Transactional` trong Spring: đặt đúng ranh giới

Spring hỗ trợ transaction khai báo bằng `@Transactional` khi có transaction manager và lời gọi đi qua Spring proxy tương ứng.

Ví dụ cho một operation chỉ làm việc với JDBC:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConversationMemoryWriter {
    private final JdbcTemplate jdbcTemplate;
    private final ChatMemory chatMemory;

    public ConversationMemoryWriter(
            JdbcTemplate jdbcTemplate,
            ChatMemory chatMemory) {
        this.jdbcTemplate = jdbcTemplate;
        this.chatMemory = chatMemory;
    }

    @Transactional
    public void appendUserMessageUnderDbLock(
            String verifiedConversationId,
            String content) {

        // Bảng do ỨNG DỤNG thiết kế; phải có sẵn một hàng
        // cho mỗi conversation trước khi hàm này chạy.
        String state = jdbcTemplate.queryForObject(
            """
            SELECT state FROM conversation_guard
            WHERE conversation_id = ? FOR UPDATE
            """,
            String.class,
            verifiedConversationId
        );

        if (!"ACTIVE".equals(state)) {
            throw new IllegalStateException("Conversation is not active");
        }

        // Đọc - cập nhật - ghi trong phạm vi transaction/row lock.
        chatMemory.add(
            verifiedConversationId,
            List.of(new UserMessage(content))
        );
    }
}
```

Đây là ví dụ **giải thích cách khóa bảo vệ một đoạn đọc–ghi JDBC**. `conversation_guard` là bảng ứng dụng tự tạo, không có sẵn trong Spring AI; ví dụ này giả định quyền truy cập đã được kiểm tra trước, bảng guard đã có row tương ứng và `JdbcTemplate`/`ChatMemory` sử dụng **cùng DataSource và transaction manager**.

Mục đích của `SELECT ... FOR UPDATE` là giữ khóa một hàng đại diện cho conversation **đến khi transaction commit**. Nếu mọi writer của conversation đều tuân thủ cùng quy tắc, hai lần đọc–ghi không chen vào nhau theo cách trên. Một số lưu ý:

- Với conversation chưa có hàng `conversation_guard`, `SELECT ... FOR UPDATE` **không khóa được hàng không tồn tại**; cần tạo guard row bằng quy trình có ràng buộc duy nhất và xử lý tranh chấp khi tạo.
- Việc giữ lock chỉ an toàn nếu **tất cả** luồng cập nhật cùng conversation dùng cùng giao thức khóa. Một `MessageChatMemoryAdvisor` mặc định ghi trực tiếp từ request khác có thể bỏ qua service này.
- Cú pháp và hành vi khóa khác nhau theo dialect/DB; ví dụ trên phù hợp hướng PostgreSQL và phải điều chỉnh nếu dùng DB khác.
- `@Transactional` phải chạy qua Spring proxy từ bean khác. Tự gọi một phương thức `@Transactional` từ phương thức cùng object có thể bỏ qua transaction interceptor trong chế độ proxy.
- Nếu phương thức này chạy trong một transaction bên ngoài, transaction propagation/isolation của nó phụ thuộc cấu hình. Không giả định nó tự commit riêng sau mỗi SQL statement.

### 5.1. Không mở transaction rồi giữ xuyên suốt lời gọi mô hình

**Phản ví dụ:**

```java
@Transactional // Không nên bao cả lời gọi LLM có thể chậm.
public String ask(String conversationId, String question) {
    conversationRepository.markInProgress(conversationId);

    String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
            ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content(); // Có thể mất nhiều giây hoặc hàng chục giây.

    conversationRepository.markCompleted(conversationId);
    return answer;
}
```

Mẫu trên có thể giữ transaction đang mở, database lock và tài nguyên liên quan trong thời gian mô hình xử lý qua mạng; sau một thao tác JDBC, connection thường vẫn được buộc với transaction. Khi nhiều request chạy đồng thời, pool sẽ cạn, làm các request khác chờ `connection-timeout`.

Thay vào đó, tổ chức thành **những bước database ngắn** và một pha gọi model bên ngoài DB transaction:

```text
1. Transaction ngắn:
   - xác thực conversation thuộc principal;
   - đăng ký requestId và trạng thái PROCESSING;
   - áp dụng cơ chế chỉ cho phép một lượt xử lý/conversation;
   COMMIT.

2. Ngoài transaction:
   - nạp ngữ cảnh được phép;
   - gọi Chat Model/Advisor;
   - ghi nhận kết quả trung gian theo hợp đồng ứng dụng.

3. Transaction ngắn:
   - kiểm tra requestId/quyền ghi còn hiệu lực;
   - đánh dấu COMPLETED và lưu kết quả;
   COMMIT.
```

Với cấu hình `ChatClient` đã gắn `MessageChatMemoryAdvisor`, Advisor thường tự thực hiện read/write memory trong vòng đời lượt model. Do đó bước 2 **vẫn cần cơ chế tuần tự hóa lượt theo conversation** (phần 6) để không xảy ra lost update. Giao dịch ngắn chỉ giải quyết atomicity của các bước database, không thay thế orchestration.

### 5.2. Khi nào cần `TransactionTemplate`?

`TransactionTemplate` phù hợp khi muốn xác định rõ một đoạn JDBC ngắn có transaction, nhất là trong quy trình có các bước I/O khác:

```java
import org.springframework.transaction.support.TransactionTemplate;

// transactionTemplate do Spring cấu hình từ transaction manager.
transactionTemplate.executeWithoutResult(status -> {
    // Chỉ làm các thao tác JDBC ngắn, chẳng hạn:
    // 1) xác minh/tranh chấp quyền xử lý requestId trong DB;
    // 2) ghi trạng thái PROCESSING;
    // Không gọi chatClient.call() trong callback này.
});

// Gọi mô hình sau khi callback đã kết thúc/commit.
```

Trong trường hợp sử dụng nhiều transaction manager, cần chọn manager đúng với `DataSource` của repository; transaction ở database A không tự bao phủ các ghi ở database B hoặc Vector Store từ xa.

## 6. Chiến lược xử lý đồng thời cho cùng `conversationId`

Không có một phương án duy nhất phù hợp mọi hệ thống. Lựa chọn phụ thuộc việc ứng dụng có một hay nhiều instance, có cần chạy song song các lượt cùng conversation không và có yêu cầu giữ đúng thứ tự hỏi–đáp hay không.

### 6.1. Khuyến nghị cơ bản: một lượt đang xử lý trên mỗi conversation

Đối với trợ lý hội thoại tuần tự, người dùng thường mong lượt B **thấy phản hồi của A**. Vì thế, cách rõ ràng nhất là để một conversation chỉ có **một turn active tại một thời điểm**:

```mermaid
sequenceDiagram
    participant A as Request A
    participant Q as Per-conversation coordinator
    participant M as ChatClient + Memory Advisor
    participant B as Request B
    A->>Q: start(c-101, request-A)
    Q->>M: Đọc memory, gọi model, ghi kết quả A
    B->>Q: start(c-101, request-B)
    Q-->>B: Xếp hàng / 409 tùy chính sách
    M-->>Q: Hoàn tất A
    Q->>M: Đọc memory mới, gọi model, ghi kết quả B
    M-->>B: Hoàn tất B
```

Hai lựa chọn UX phổ biến: **xếp hàng** lượt mới đến khi lượt trước kết thúc, hoặc **trả `409 Conflict`** để client gửi lại sau. Tùy sản phẩm cũng có thể cho phép người dùng hủy lượt đang chạy rồi gửi yêu cầu mới, nhưng phải xử lý kết quả tool/memory của lượt bị hủy.

Nếu chỉ có **một JVM**, một hàng đợi hoặc khóa theo conversation tại ứng dụng có thể là đủ cho demo. `synchronized` hoặc `ReentrantLock` trong bộ nhớ **không hoạt động xuyên nhiều instance/pod**. Với ứng dụng phân tán, cần cơ chế điều phối chung, ví dụ một hàng đợi phân vùng theo conversation, trạng thái turn trong database, hoặc distributed lease có timeout và fencing token.

**Không giữ database row lock suốt thời gian chờ LLM** để giả lập queue: cách đó làm tăng lock wait, sử dụng connection lâu và dễ nghẽn khi service scale.

### 6.2. Mẫu trạng thái turn trong database

Một bảng **do ứng dụng sở hữu** có thể điều phối quyền bắt đầu lượt:

```sql
-- PostgreSQL minh họa; không phải schema Spring AI.
CREATE TABLE conversation_turn_state (
    conversation_id VARCHAR(128) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    state VARCHAR(24) NOT NULL,
    active_request_id VARCHAR(128),
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT valid_turn_state
        CHECK (state IN ('IDLE', 'PROCESSING', 'DELETING'))
);

-- Chỉ một request giành được quyền từ IDLE sang PROCESSING.
UPDATE conversation_turn_state
SET state = 'PROCESSING',
    active_request_id = :requestId,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE conversation_id = :conversationId
  AND tenant_id = :tenantId
  AND state = 'IDLE'
  AND version = :expectedVersion;
```

Nếu lệnh `UPDATE` trả **1 hàng**, request đã nhận quyền xử lý theo phiên bản được kiểm tra. Nếu trả **0 hàng**, có người khác đang xử lý, state thay đổi hoặc version đã cũ. Application phải đọc lại trạng thái và quyết định xếp hàng/từ chối/retry có giới hạn; không tự tiếp tục gọi model như thể đã nhận quyền.

Sau khi hoàn tất lượt, một transaction ngắn cập nhật state trở lại `IDLE` **chỉ khi `active_request_id` khớp** request đang xử lý. Đồng thời lưu kết quả theo `requestId` để retry trả lại kết quả đã hoàn tất. Nếu worker chết giữa chừng, cần quy trình khôi phục/stale lease và cơ chế chống writer cũ ghi lại (*fencing*). Cột `version` và phép CAS trong mẫu là **thiết kế của ứng dụng**, không phải tính năng mặc định của `JdbcChatMemoryRepository`.

### 6.3. Optimistic concurrency control

Với dữ liệu do ứng dụng tự quản lý, một chiến lược khác là:

1. Đọc dữ liệu và `version = 7`.
2. Xây thay đổi.
3. Thực hiện `UPDATE ... WHERE version = 7` và tăng `version` lên 8.
4. Nếu số hàng cập nhật bằng 0, đã có người thay đổi; đọc lại và tính toán lại, hoặc từ chối lượt.

Kiểm soát phiên bản kiểu này tránh lost update ở phần dữ liệu **được bảo vệ bởi cùng phép CAS**. Nhưng nếu model đã sinh phản hồi từ prompt cũ, việc chỉ retry SQL không làm phản hồi đó trở nên đúng với lịch sử mới. Với hội thoại tuần tự, xếp hàng trước khi gọi model thường đơn giản hơn. Không tự động chạy lại tool có side effect chỉ để xử lý CAS thất bại.

### 6.4. Pessimistic locking

`SELECT ... FOR UPDATE` khóa một row đại diện cho conversation trong một DB transaction. Chiến lược này có ích cho **đoạn read–modify–write ngắn**. Nó đòi hỏi:

- Row guard tồn tại từ trước, được bảo vệ bởi unique constraint.
- Mọi code path ghi vào cùng dữ liệu đều tuân thủ quy ước khóa.
- Timeout rõ ràng và xử lý deadlock khi database từ chối một transaction.
- Không giữ lock suốt lời gọi LLM hoặc các tác vụ mạng lâu.

Khi dùng nhiều instance, row lock có thể hoạt động xuyên instance **nếu mọi instance truy cập cùng DB** và tuân thủ giao thức; nhưng nó vẫn chỉ bảo vệ phạm vi transaction, không tự điều phối toàn bộ hội thoại đang diễn ra bên ngoài transaction.

### 6.5. Isolation level không phải phép màu

`READ_COMMITTED`, `REPEATABLE_READ` và `SERIALIZABLE` có hành vi khác nhau tùy database. Isolation cao hơn có thể làm tăng chờ khóa hoặc yêu cầu retry transaction bị hủy; nó không tự đảm bảo một request B **đợi cho lượt A sinh câu trả lời** khi hai request đều gọi LLM ngoài DB transaction.

Không tự đổi toàn hệ thống sang `SERIALIZABLE` rồi coi như đã giải quyết mọi vấn đề. Trước tiên xác định invariant cụ thể: “mỗi conversation có tối đa một active turn”, “mỗi requestId chỉ ghi kết quả một lần”, hoặc “không cho ghi vào session đã xóa”. Chọn locking/CAS/queue và test đúng invariant đó.

## 7. Connection pool, timeout và hiệu năng

Một lỗi vận hành thường bị nhầm với lỗi Memory Advisor: request treo khi nạp bộ nhớ, không phải vì mô hình chậm mà vì không lấy được JDBC connection.

### 7.1. Những timeout cần phân biệt

| Timeout | Bảo vệ bước nào? | Ví dụ |
| --- | --- | --- |
| Pool acquisition timeout | Đợi lấy connection từ HikariCP | `spring.datasource.hikari.connection-timeout` |
| Database statement/query timeout | Đợi SQL hoàn thành | JDBC/database driver hoặc `JdbcTemplate`/cấu hình khác |
| Transaction timeout | Giới hạn một transaction | `@Transactional(timeout = ...)` hoặc transaction manager |
| LLM HTTP timeout | Đợi phản hồi từ model provider | Client/model provider configuration |
| End-to-end request timeout | Toàn bộ HTTP request/gateway | Server, gateway, caller |

Các timeout này là **những giới hạn khác nhau**. Ví dụ `connection-timeout: 30000` không hề đảm bảo model trả lời trong 30 giây.

### 7.2. Vì sao không nên giữ connection khi đợi mô hình?

Giả sử pool có 10 connection và có 30 request đang gọi mô hình trong 15 giây. Nếu mỗi request giữ một DB transaction/connection trong toàn bộ 15 giây, chỉ tối đa khoảng 10 request có thể giữ connection cùng lúc; các request khác phải đợi dù database thực sự chỉ cần vài mili giây để đọc/ghi message.

Với transaction ngắn, connection được trả về pool giữa các SQL operation; số connection cần thiết lúc đó phụ thuộc SQL concurrency, không tỷ lệ trực tiếp với số request đang đợi LLM.

Sơ đồ:

```text
KHÔNG NÊN:
  acquire DB connection
  BEGIN
  đọc memory
  đợi LLM qua mạng ................ (giữ transaction/connection)
  ghi kết quả
  COMMIT

NÊN:
  BEGIN -> ghi state/kiểm tra quyền -> COMMIT  (trả connection)
  gọi LLM và chạy Advisor cần thiết
  BEGIN -> ghi state/kết quả -> COMMIT        (trả connection)
```

`JdbcChatMemoryRepository` có thể tự mượn connection trong các thao tác lưu/truy xuất; điều quan trọng là **không đặt một transaction ứng dụng bao bọc toàn bộ lời gọi `ChatClient.call()`** nếu chưa có lý do và biện pháp kiểm soát tài nguyên.

### 7.3. Các tín hiệu cần theo dõi

- Số connection đang sử dụng, nhàn rỗi, chờ và tổng số connection của HikariCP.
- Thời gian chờ lấy connection, số timeout và lỗi kết nối.
- Độ trễ và số lỗi của `findByConversationId`/`saveAll`.
- Số retry do conflict/deadlock/optimistic lock.
- Số lượt đang xếp hàng trên mỗi conversation, tuổi của request ở trạng thái `PROCESSING`.
- Thời gian phản hồi LLM, tổng token của prompt và số message được nạp.

Không bật log toàn bộ SQL parameters/chat content trong production vì các thông điệp có thể chứa dữ liệu cá nhân. Metrics nên có nhãn hữu ích nhưng tránh đưa `conversationId` tự do vào tag nếu gây cardinality quá cao hoặc lộ thông tin.

## 8. Lỗi kết nối và xử lý kết quả thành công một phần

Lời gọi model là I/O qua mạng còn persistence JDBC là I/O tới database. **Không tồn tại một transaction ACID tự nhiên bao trùm cả hai**, kể cả khi code đặt trong cùng một hàm Java.

Ví dụ các điểm lỗi:

| Điểm lỗi | Điều có thể đã xảy ra | Cách xử lý |
| --- | --- | --- |
| Không lấy được JDBC connection trước khi dựng prompt | Không tải được memory | Trả lỗi rõ ràng, thử lại có giới hạn hoặc thực hiện chính sách suy giảm chức năng đã được phép |
| Đọc memory thành công nhưng model timeout | Chưa có câu trả lời hoàn tất, có thể model/provider vẫn xử lý | Lưu trạng thái request, không tự cho rằng chưa có side effect |
| Model trả lời nhưng ghi memory lỗi | Người dùng có câu trả lời nhưng lượt sau không thấy ngữ cảnh | Đánh dấu chưa đồng bộ, đối soát/retry ghi có idempotency |
| Memory ghi thành công nhưng lưu transcript riêng lỗi | Prompt memory mới hơn lịch sử giao diện | Retry/đối soát archive, tránh gọi model lại chỉ để lưu kết quả |
| Deadlock/serialization failure | DB đã rollback một transaction | Retry có backoff nếu operation an toàn và không lặp tool side effect |
| Sau khi xóa, request cũ ghi lại | Xóa và ghi đã chạy đua nhau | Chặn lượt mới bằng state/tombstone, đối soát request đang chạy |

Một số lỗi kết nối mang tính tạm thời; có thể retry phần **SQL ngắn, idempotent**. Tuy nhiên không nên retry toàn bộ lời gọi `ChatClient` chỉ vì cập nhật DB sau đó thất bại: lần gọi lại có thể phát sinh thêm token, câu trả lời khác hoặc hành động nghiệp vụ trùng. Nếu cần retry end-to-end, triển khai trạng thái lượt và **idempotency key** cho cả tool side effects.

### 8.1. Chọn “fail closed” hay “fail soft” khi DB memory không sẵn sàng?

Với yêu cầu bắt buộc phải có lịch sử để quyết định quyền hoặc thực hiện hành động, ứng dụng nên **từ chối hành động khi không thể xác minh trạng thái**. Đối với câu hỏi thông thường, sản phẩm có thể cho phép người dùng tiếp tục trong chế độ không nhớ ngữ cảnh, nhưng phải có chính sách rõ ràng và thông báo rằng lời gọi này không có memory.

Đừng âm thầm dùng history cache của conversation khác hoặc dùng ID mặc định chung để “chữa cháy” khi JDBC lỗi. Các chính sách quyền và dữ liệu nghiệp vụ phải nằm ở hệ thống có thẩm quyền, không phụ thuộc vào văn bản do mô hình suy đoán.

## 9. JDBC memory, quyền riêng tư và giới hạn prompt

Kết nối thành công chưa chứng minh dữ liệu an toàn. `conversationId` thường là ranh giới nhóm memory; ứng dụng phải kiểm tra người dùng/tenant có quyền trước khi đưa ID vào Advisor và trước khi đọc/xóa repository.

Những yêu cầu cần xét cùng transaction/concurrency:

1. **Cách ly dữ liệu:** principal đã xác thực → kiểm tra quyền sở hữu → đúng conversation ID. Không tin ID gửi từ client như bằng chứng được phép đọc.
2. **Retention và xóa:** `ChatMemoryRepository.deleteByConversationId(id)` chỉ xóa nội dung đang lưu trong repository đó. Nếu có transcript, summary, Vector Store, cache, backup, phải xử lý theo từng nguồn và chính sách.
3. **Không biến memory thành audit log:** `MessageWindowChatMemory` loại bỏ message cũ; JDBC Chat Memory không giữ đầy đủ tool messages. Cần kho sự kiện nghiệp vụ riêng khi muốn truy vết.
4. **Chặn ghi sau xóa:** điều phối lượt `PROCESSING/DELETING` để không tái tạo memory ngoài ý muốn sau khi người dùng yêu cầu xóa.
5. **Bảo mật DB:** quyền SQL tối thiểu, TLS khi phù hợp, secrets bên ngoài mã nguồn, giới hạn log chứa dữ liệu nhạy cảm.
6. **Chi phí:** giữ cửa sổ message hợp lý, kết hợp summary/Vector Store khi cần; `maxMessages` giới hạn **số message**, không phải số token.
7. **Chỉ dẫn vs dữ liệu:** lời nói cũ hoặc đoạn truy xuất không được nâng thành system instruction hay quyền gọi công cụ. Kiểm tra quyền tại backend.

### 9.1. Đồng bộ với Vector Store

Nếu kiến trúc có `VectorStoreChatMemoryAdvisor` hoặc bước lưu embedding riêng, việc ghi/xóa JDBC và ghi/xóa Vector Store không nằm trong cùng transaction JDBC. Phải chuẩn bị retry/đối soát, ánh xạ document ID với conversation và lọc theo tenant trước khi truy xuất.

Không đặt một transaction JDBC quanh lời gọi embedding/Vector Store qua mạng rồi giả định tất cả cùng rollback. Với yêu cầu đồng bộ bền vững, có thể dùng transactional outbox tại database cho các event cần đồng bộ và worker xử lý idempotent ở phía Vector Store.

## 10. Hướng chuyển sang Session Memory trong Spring AI 2.1

**Lưu ý phiên bản:** Từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor` và các repository/auto-configuration tương ứng được đánh dấu **deprecated**, dự kiến loại bỏ ở Spring AI 3.0. Chúng vẫn hữu ích khi bảo trì hoặc học kiến trúc cũ. Với ứng dụng mới trên 2.1, nên xem **Session Memory**.

Session Memory thay đổi mô hình persistence:

- `SessionRepository` lưu **event log append-only**, thay vì mỗi lần save thay toàn bộ danh sách message.
- `JdbcSessionRepository` sử dụng các bảng `AI_SESSION`, `AI_SESSION_INDEX` và `AI_SESSION_EVENT`.
- Thứ tự event được đảm bảo bằng `seq`; compaction chỉ thêm event ranh giới và thay đổi *active view*, không xóa event cũ.
- `AI_SESSION.event_version` hỗ trợ optimistic concurrency khi append event/compaction. `appendEvents` có kiểm tra expected version để tránh ghi boundary trùng hoặc dựa trên view đã cũ.
- **Điều đó không tự tuần tự hóa toàn bộ hai lượt Chat Model chạy đồng thời trên một session.** Ứng dụng vẫn nên tổ chức một active turn/session nếu muốn lượt tiếp theo thấy kết quả của lượt trước.

Starter dùng cho Session Memory JDBC:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

Ví dụ `ChatClient` tích hợp Session Advisors:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;

@Bean
ChatClient sessionChatClient(ChatModel chatModel, SessionService sessionService) {
    return ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();
}

// Sau khi backend xác thực session ID:
String answer = chatClient.prompt()
    .user("Giải thích transaction bằng một ví dụ.")
    .advisors(SessionAdvisors.session(verifiedSessionId))
    .call()
    .content();
```

Ví dụ này dựa trên Session API của Spring AI 2.1; cần cấu hình `DataSource`/starter tương ứng và các bean trên trong một lớp `@Configuration` hoặc service thích hợp. Session Advisors dùng **session ID trên mỗi lượt**, không có ID mặc định toàn hệ thống. Để dọn session và event đã lưu, dùng `SessionService.delete(sessionId)` và vẫn xem xét các kho dữ liệu dẫn xuất.

**Chọn công nghệ theo bài toán:** với hệ thống cũ, giữ `JdbcChatMemoryRepository` và bổ sung điều phối đồng thời. Với hệ thống mới, Session Memory thuận lợi hơn cho event log, tool flow và compaction, nhưng vẫn phải giải quyết quyền truy cập, idempotency của lời gọi model/tool, kết nối DB và trạng thái của các lượt.

## 11. Kiểm thử tính nhất quán và sự cố JDBC

Không nên chỉ chạy “chat hai câu rồi restart thấy memory còn”. Kiểm thử cần tạo được tranh chấp thực tế và quan sát **database state** sau khi các lượt kết thúc.

| Tình huống | Cách dựng thử | Kết quả mong đợi |
| --- | --- | --- |
| Hai writer ghi thay thế | Hai luồng đọc cùng phiên bản history, cùng gọi `saveAll` | Reproduce lost update ở thiết kế chưa có điều phối; xử lý được khi có locking/CAS/queue |
| Hai lượt cùng conversation | Dùng `CountDownLatch` cho cả hai lượt bắt đầu gần nhau | Ứng dụng xếp hàng/từ chối/giữ invariant một active turn |
| Hai hội thoại độc lập | A dùng `c-101`, B dùng `c-102` | Không khóa chung ngoài ý muốn; dữ liệu tách biệt |
| Ghi thay thế thất bại giữa SQL | Injection failure trước bước insert cuối | Transaction rollback, không còn danh sách chỉ bị xóa một nửa |
| Kiểm tra pool | Nhiều request gọi model chậm | Connection được trả giữa các bước; không rò rỉ connection |
| PostgreSQL restart | Đang ghi memory hoặc ngay sau commit | Recovery theo hợp đồng DB, không dùng trạng thái RAM làm nguồn sự thật |
| Connection timeout | Pool giới hạn nhỏ, tạo tải có kiểm soát | Timeout được quan sát và phản hồi rõ ràng |
| Retry cùng request ID | Gửi lại request sau khi có kết quả | Không sinh thêm câu trả lời/tool side effect không mong muốn |
| Delete–write race | Xóa khi một turn đang chờ LLM | Không hồi sinh conversation đã bị đánh dấu `DELETING/DELETED` |
| Nâng cấp schema | Chạy app trên schema thiếu `sequence_id` trong môi trường test | Báo lỗi/migrate trước khi nhận traffic |
| Quyền truy cập | User B gửi ID của user A | Bị từ chối trước khi đọc memory |

### 11.1. Ví dụ kiểm thử lost update bằng repository

Sau đây là **mã minh họa rủi ro**, không phải test cần cố tình chạy trên production. Các bước mô phỏng hai luồng đã đọc cùng dữ liệu cũ:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

void demonstrateLostUpdate(ChatMemoryRepository repository) {
    String id = "race-demo";
    repository.saveAll(id, List.of(new UserMessage("M0")));

    // Hai request đều đọc trước khi một trong hai ghi.
    List<Message> snapshotA = repository.findByConversationId(id);
    List<Message> snapshotB = repository.findByConversationId(id);

    List<Message> nextA = new ArrayList<>(snapshotA);
    nextA.add(new UserMessage("A"));

    List<Message> nextB = new ArrayList<>(snapshotB);
    nextB.add(new UserMessage("B"));

    repository.saveAll(id, nextA);
    repository.saveAll(id, nextB);

    // Lần lưu sau dùng snapshot cũ, nên không giữ message A.
    // Transaction cho mỗi saveAll vẫn có thể hoàn toàn thành công.
}
```

Đây là một lịch thực thi theo thứ tự, minh họa kết quả có thể xảy ra khi hai request thực sự chạy song song; không cần đòi hỏi hệ điều hành tạo race ngẫu nhiên. Với integration test thực tế, dùng barrier/latch để điều khiển điểm đọc–ghi, và kiểm tra kết quả với cả một và nhiều instance.

Đối với phép ghi thông qua `ChatMemory.add(...)`, test thêm đường đi thực của `MessageWindowChatMemory`/Advisor; đừng suy luận rằng test trực tiếp repository đã bao trùm mọi vấn đề của lời gọi `ChatClient`.

### 11.2. Cách quan sát thông điệp trong database

Khi kiểm tra thủ công với schema JDBC phù hợp, ví dụ PostgreSQL:

```sql
-- Chỉ dùng trong môi trường thử nghiệm, với dữ liệu giả.
SELECT conversation_id, sequence_id, type, "timestamp"
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'race-demo'
ORDER BY sequence_id;
```

Không bật SQL logging chứa nội dung thật của người dùng trong production. `sequence_id` có ý nghĩa thứ tự trong trạng thái hiện tại; không suy đoán đó là số thứ tự liên tục, bất biến của **toàn bộ lịch sử** sau nhiều lần `saveAll`.

## 12. Bài thực hành và câu hỏi tự đánh giá

### Bài tập A — Cấu hình connection pool

Tạo một ứng dụng Spring Boot có `spring-ai-starter-model-chat-memory-repository-jdbc`, PostgreSQL và `MessageWindowChatMemory` giới hạn 12 message. Cấu hình HikariCP và migration schema đúng phiên bản Spring AI. Gửi nhiều lượt, restart ứng dụng và xác nhận memory còn trong phạm vi cửa sổ.

Sau đó giảm pool size ở môi trường **thử nghiệm** và tạo một số request song song. Đo active/pending connection và phân biệt timeout lấy connection với timeout của mô hình. Giải thích vì sao bọc cả `ChatClient.call()` bằng transaction có thể gây cạn pool.

### Bài tập B — Reproduce và khắc phục lost update

1. Viết test mô phỏng hai luồng đọc cùng history và gọi `saveAll` lần lượt.
2. Quan sát mất message của writer ghi trước.
3. Triển khai một cơ chế phối hợp theo `conversationId`: queue một lượt, hoặc transaction ngắn với guard row bảo vệ những đoạn read–modify–write phù hợp.
4. Chạy lại dưới tải đồng thời và đối chiếu số thông điệp/trật tự.
5. Thử với hai conversation ID khác nhau để xác nhận không khóa toàn bộ ứng dụng.

### Bài tập C — Thất bại một phần và retry

Thiết kế trạng thái `PROCESSING/COMPLETED/FAILED` cho lượt, gắn `requestId` ổn định. Mô phỏng mô hình đã trả lời nhưng ghi memory thất bại. Mô tả cách lưu lại kết quả đã sinh, retry ghi theo nguyên tắc idempotent và không gọi lại một công cụ thanh toán/đặt hàng có side effect.

### Bài tập D — So sánh Session Memory

Thử cùng kịch bản với `spring-ai-starter-model-session-jdbc` và Session Advisors. Quan sát `AI_SESSION_EVENT`, `AI_SESSION.event_version` và cách compaction thay active view. Trả lời: optimistic concurrency ở repository bảo vệ sự kiện nào, và còn phải làm gì để đảm bảo hai lượt Chat Model của cùng session không chạy sai thứ tự?

### Câu hỏi nhanh

**1. `saveAll(id, list)` là append hay replace?** Replace toàn bộ danh sách message của ID.

**2. Ghi thay thế có transaction rồi thì hai request đồng thời chắc chắn không bị lost update?** Không. Hai request vẫn có thể tính từ cùng snapshot cũ.

**3. `@Transactional` quanh lời gọi LLM có lợi cho connection pool không?** Thường bất lợi nếu giữ transaction/connection/lock khi chờ I/O mạng.

**4. `SELECT ... FOR UPDATE` có khóa được conversation chưa có row đại diện không?** Không; phải tạo/đảm bảo row và ràng buộc phù hợp.

**5. `ReentrantLock` trong một JVM có đủ cho hai pod không?** Không; cần cơ chế phối hợp chung giữa các instance.

**6. `maxMessages(12)` có đảm bảo prompt nhỏ hơn 12.000 token không?** Không. Đây là số message, mỗi message có thể dài khác nhau.

**7. Session Memory 2.1 có thể dùng để lưu event log thay danh sách được ghi đè không?** Có; nhưng vẫn cần điều phối các active turn theo ngữ nghĩa của ứng dụng.

## 13. Tài liệu tham khảo

- [Spring AI 2.1 — Chat Memory, JDBC Repository và schema](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory và Session Advisors](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI — Session JDBC Repository và optimistic concurrency](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html)
- [Spring AI — Session Concepts, event version và compaction](https://docs.spring.io/spring-ai/reference/api/session/concepts.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring AI — Thảo luận và bản sửa transaction cho JDBC `saveAll`](https://github.com/spring-projects/spring-ai/issues/3153)
- [HikariCP — Connection Pool Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby)

> **Ghi nhớ:** JDBC giúp `ChatMemoryRepository` tồn tại bền vững, còn transaction bảo vệ **một nhóm thao tác SQL**. Tranh chấp giữa các lượt cùng `conversationId` phải được xử lý ở cấp **điều phối hội thoại**, thường bằng một active turn/conversation, kết hợp idempotency và transaction ngắn. Giữ connection pool khỏe, giới hạn prompt đúng mục tiêu và bảo vệ quyền riêng tư ở mọi tầng.
