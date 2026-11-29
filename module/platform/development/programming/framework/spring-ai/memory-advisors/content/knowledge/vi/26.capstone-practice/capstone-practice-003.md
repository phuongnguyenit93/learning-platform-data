# Chuyển chatbot sang JDBC và kiểm chứng khôi phục sau khởi động lại

## 1. Đề bài capstone và tiêu chí hoàn thành

Bạn đang vận hành một chatbot trợ giảng Java viết bằng **Spring Boot + Spring AI**. Chatbot dùng `ChatClient` và `MessageChatMemoryAdvisor` để đưa lịch sử gần đây vào prompt, còn `MessageWindowChatMemory` giữ một cửa sổ hữu hạn. Phiên bản đầu lưu dữ liệu trong `InMemoryChatMemoryRepository`. Người học nói “Dự án dùng Java 21, tên mã ORBIT-26”, sau đó ứng dụng được khởi động lại; chatbot quên toàn bộ ngữ cảnh.

Mục tiêu bài **“Chuyển chatbot sang JDBC và kiểm chứng khôi phục sau khởi động lại”**, thuộc chương **Thực hành tổng hợp** của module **SPRING_AI_MEMORY_ADVISORS**, là **đổi nơi lưu memory sang PostgreSQL thông qua `JdbcChatMemoryRepository`** và cung cấp bằng chứng độc lập rằng cùng một cuộc hội thoại được đọc lại sau khi JVM cũ đã dừng, JVM mới khởi động.

Đây là một bài thực hành tích hợp về quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và Advisor trên `ChatClient`; người học đồng thời kiểm tra cửa sổ message, độ bền lưu trữ, thứ tự, phân tách người dùng, quyền riêng tư, chi phí token và tính nhất quán. **Không** chỉ thay một dependency rồi gọi là xong.

### 1.1. Yêu cầu chức năng

1. Giữ nguyên API chat ở tầng ứng dụng: người dùng có thể gửi một câu hỏi kèm `conversationId` hợp lệ.
2. Lượt 1 ghi nhận một dữ kiện kiểm thử, ví dụ `ORBIT-26`, bằng `MessageChatMemoryAdvisor`.
3. Lượt tiếp theo trên **cùng ID** dùng lại lịch sử sau khi **Spring Boot process đã dừng hoàn toàn và được chạy mới**.
4. Một `conversationId` khác không đọc được history của cuộc hội thoại trước.
5. `MessageWindowChatMemory.maxMessages` tiếp tục giới hạn số message đưa vào prompt và snapshot đã lưu; không nhầm memory window với **raw history đầy đủ**.
6. Chỉ ghi dữ liệu khi repository JDBC sẵn sàng; lỗi kết nối, sai schema hoặc không commit phải được phát hiện.
7. Có tối thiểu một phép kiểm chứng **không cần LLM thật**: so sánh các `Message` đọc lại từ DB, không chỉ dựa vào câu trả lời ngẫu nhiên của model.
8. Nêu được rủi ro migration dữ liệu RAM cũ, dữ liệu nhạy cảm, xóa dữ liệu và các request đồng thời.

### 1.2. Sản phẩm đầu ra mong đợi

| Hạng mục | Dấu hiệu đạt |
| --- | --- |
| Kiến trúc | Diagram thể hiện ChatClient → Advisor → ChatMemory → JDBC repository → PostgreSQL. |
| PostgreSQL | Có database/schema và persistent volume hoặc DB server không bị xóa theo vòng đời ứng dụng. |
| Cấu hình | `spring.datasource.*` đúng; JDBC starter có mặt; chỉ có **một** ChatMemoryRepository dự kiến. |
| Java | Bean `ChatMemory` dùng repository JDBC, `ChatClient` gắn `MessageChatMemoryAdvisor`, mỗi request có conversation ID. |
| Bằng chứng trước restart | DB hoặc repository có message với ID `C1`; application trả lời lượt 1. |
| Bằng chứng sau restart | **PID/JVM mới**, cùng database và cùng ID đọc ra message đã lưu trước đó. |
| Tách biệt | ID `C2` không có marker của `C1`. |
| Lỗi | Thiếu ID, database down, schema sai và mất quyền được xử lý đúng. |
| Vận hành | Có rollback/backup, log tối thiểu, không ghi secret hoặc prompt thật ra log. |

### 1.3. Định nghĩa chính xác “khôi phục thành công”

Tuyên bố đạt khi có **ba bằng chứng đồng thời**:

- **Dữ liệu tồn tại ở nguồn chuẩn:** truy vấn PostgreSQL hoặc `JdbcChatMemoryRepository.findByConversationId(C1)` trả các message đã ghi.
- **Ứng dụng đã restart thực sự:** PID/process hoặc container ID ứng dụng **thay đổi**; `ChatClient`/`ChatMemory`/repository trong JVM mới được dựng lại, không dùng object Java trước đó.
- **Lượt sau tiếp tục bằng đúng ID:** history cũ được nạp vào prompt hoặc đọc qua repository, không phải chỉ vì model tình cờ đoán ra câu trả lời.

Nếu chỉ tạo một bean `MessageWindowChatMemory` mới nhưng dùng cùng `InMemoryChatMemoryRepository` còn sống, đó **chưa phải** bằng chứng khôi phục sau restart. Ngược lại, nếu dừng cả PostgreSQL rồi vô tình xóa volume, mất dữ liệu do thao tác môi trường thử nghiệm không chứng minh lỗi của `JdbcChatMemoryRepository`.

## 2. Kiến trúc trước và sau khi chuyển

### 2.1. Trước: dữ liệu nằm trong heap của ứng dụng

```mermaid
flowchart LR
    REQ["HTTP request / CLI"] --> CLIENT["ChatClient"]
    CLIENT --> ADV["MessageChatMemoryAdvisor"]
    ADV --> WIN["MessageWindowChatMemory"]
    WIN --> RAM[("InMemoryChatMemoryRepository — JVM heap")]
    CLIENT --> MODEL["ChatModel"]
    RESTART["Restart JVM"] -. "Mất toàn bộ heap" .-> RAM
```

`InMemoryChatMemoryRepository` sử dụng map trong memory của process; khi process kết thúc, dữ liệu biến mất. Nó rất phù hợp unit test và demo nhưng không phải persistent storage. Nếu có hai Spring Boot replicas, mỗi replica có **một heap khác nhau**.

### 2.2. Sau: repository dùng PostgreSQL chung

```mermaid
flowchart TD
    A["HTTP request: conversationId + message"] --> AUTH["Validate / authorize ID"]
    AUTH --> CC["ChatClient"]
    CC --> M["MessageChatMemoryAdvisor"]
    M --> WINDOW["MessageWindowChatMemory(maxMessages=12)"]
    WINDOW --> REPO["JdbcChatMemoryRepository"]
    REPO --> DB[("PostgreSQL: SPRING_AI_CHAT_MEMORY")]
    CC --> MODEL["ChatModel / LLM"]
    R["Restart JVM"] -. "Rebuild beans; DB không bị xóa" .-> CC
    DB --> BACKUP["Backups / retention / ACL"]
```

**Điểm thay đổi nhỏ nhưng quan trọng:** `ChatClient` vẫn dùng `MessageChatMemoryAdvisor` và `ChatMemory`; chỉ thay implementation của `ChatMemoryRepository` từ RAM sang JDBC. Đây là tính chất của abstraction: phần gọi model không cần tự viết SQL.

**Điểm không thay đổi:** một chatbot vẫn phải gửi `conversationId` ở **mỗi lần gọi** Advisor; DB không tự biết user nào đang nói. DataSource không phải authorization. `MessageWindowChatMemory` vẫn giới hạn context; JDBC không tự biến memory window thành nhật ký lưu mọi lượt bất biến.

### 2.3. Chữ “migration” có hai nghĩa

| Việc bạn làm | Dữ liệu có tự chuyển không? |
| --- | --- |
| Thay bean repository mới, các cuộc hội thoại sẽ tạo **sau** deploy | Có, message mới được lưu JDBC khi wiring/schema đúng. |
| Muốn mang các conversation **đã lưu trong RAM** sang JDBC | **Không tự động**; phải copy khi process cũ còn sống hoặc có nguồn lịch sử khác. |
| Muốn nâng từ schema JDBC Spring AI 1.x sang 2.x | Phải migration schema, bao gồm `sequence_id`. |
| Muốn chuyển từ Chat Memory JDBC sang **Session Memory JDBC 2.1** | Hai loại kho dùng **bảng khác nhau**, cần kế hoạch chuyển dữ liệu/lifecycle riêng. |

Bài tập chính thực hiện **chuyển backend cho các conversation tiếp theo**. Mục 13 giải thích cách xử lý history RAM cũ nếu nghiệp vụ yêu cầu.

## 3. Chuẩn bị môi trường và giới hạn phiên bản

Ví dụ chuẩn dùng **Spring AI 2.1.0**, Spring Boot cùng phiên bản được BOM tương thích quản lý, **Java 17+**, PostgreSQL và Maven. Nếu dự án đã dùng Java 21, có thể giữ Java 21, nhưng **không** cần đổi JVM chỉ để chuyển memory sang JDBC.

| Thành phần | Vai trò |
| --- | --- |
| Java/Spring Boot | Chạy ChatClient, REST controller và bean configuration. |
| Spring AI `ChatModel` | Model trả lời; có thể dùng fake model cho test persistence. |
| `spring-ai-starter-model-chat-memory-repository-jdbc` | Tạo JdbcChatMemoryRepository qua auto-configuration. |
| `postgresql` JDBC driver | Kết nối `DataSource` với PostgreSQL. |
| PostgreSQL server | Nguồn lưu có độ bền qua restart JVM. |
| Docker Compose + volume (tùy chọn) | Dựng DB local và tránh mất data khi dừng container. |
| JUnit 5/Mockito/Testcontainers (tùy chọn) | Kiểm thử repository không lệ thuộc model thật. |

> **Mốc lifecycle:** Spring AI **2.1.0** đã đánh dấu `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và JDBC repository cũ là *deprecated*, dự kiến loại bỏ ở Spring AI 3.0.0. Ví dụ legacy JDBC trong bài phục vụ **capstone nâng cấp hệ đang dùng API đó**. Với ứng dụng mới cần giữ tool events/compaction và hướng dài hạn, cân nhắc **Session Memory + JDBC** ở mục 16. Đừng chọn hai kiến trúc cùng lúc cho cùng một nguồn history nếu chưa thiết kế rõ.

## 4. Dựng PostgreSQL local với persistent volume

Có thể dùng một PostgreSQL sẵn có. Nếu dùng Docker Compose, tạo file cấu hình **trong dự án thực hành của bạn** theo ví dụ sau:

```yaml
# compose.yaml — môi trường phát triển, không phải cấu hình production.
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: chat_memory_demo
      POSTGRES_USER: chat_demo
      POSTGRES_PASSWORD: local_dev_only
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - chat_memory_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U chat_demo -d chat_memory_demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  chat_memory_pgdata:
```

**Các giá trị `local_dev_only` chỉ là mật khẩu DEMO**. Không commit secret của môi trường thật; production dùng secrets manager, TLS, security groups và tài khoản DB ít quyền nhất. Port được bind về loopback để tránh vô tình mở PostgreSQL ra toàn mạng.

Khởi động DB:

```bash
docker compose up -d postgres
docker compose ps
docker compose exec postgres pg_isready -U chat_demo -d chat_memory_demo
```

Truy vấn sau khi ứng dụng đã ghi:

```bash
docker compose exec postgres psql -U chat_demo -d chat_memory_demo
```

Trong `psql`:

```sql
SELECT COUNT(*) AS total_messages
FROM spring_ai_chat_memory;
```

**Không** dùng `docker compose down -v` hoặc `docker volume rm` giữa hai lượt kiểm thử, vì lệnh đó xóa volume dữ liệu. `docker compose down` thông thường vẫn giữ **named volume**; `docker compose up` có thể gắn lại volume đó. Dù vậy, volume Docker không thay backup production; muốn phục hồi sau xóa volume/disk failure cần cơ chế backup/restore riêng.

### 4.1. Khi chạy app trong container khác

`jdbc:postgresql://localhost:5432/chat_memory_demo` phù hợp khi ứng dụng chạy **trên host** và PostgreSQL dùng port mapping 127.0.0.1. Nếu cả ứng dụng và DB ở **hai service trong cùng Docker Compose network**, host JDBC nên là `postgres`, tức `jdbc:postgresql://postgres:5432/chat_memory_demo`. Đây là lỗi cấu hình kết nối phổ biến, dễ bị nhầm thành “JDBC memory không hoạt động”.

## 5. Chuyển dependencies sang JDBC repository

Một ứng dụng Spring AI hiện tại thường đã có `spring-ai-client-chat` và starter model provider. Bổ sung:

```xml
<!-- Spring AI BOM quản lý version, không tự pin xung đột. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>

<!-- Nếu dự án chưa có web/controller: -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<!-- Provider ví dụ; có thể thay bằng provider mà dự án đang dùng. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

JDBC repository starter có phần hỗ trợ JDBC của Spring Boot; khi ứng dụng còn dùng database khác cho nghiệp vụ, **xem lại số lượng `DataSource` beans**. Nếu có hai DataSources, auto-configuration cần một `@Primary` đúng hoặc phải tạo repository thủ công với đúng `JdbcTemplate`. Không để memory vô tình ghi nhầm vào DB nghiệp vụ hoặc vào H2 test.

**Lưu ý:** các đoạn XML ở đây chỉ là **phần `<dependencies>` bổ sung** của `pom.xml` hiện hữu, không phải POM hoàn chỉnh. Giữ BOM phiên bản Spring AI, Spring Boot và model starter tương thích với dự án; không copy một phiên bản milestone vào bản stable không kiểm tra.

## 6. application-local.yml: cấu hình datasource và schema

Giả sử Spring Boot app chạy trên host:

```yaml
# application-local.yml
server:
  address: 127.0.0.1
  port: 8080

spring:
  datasource:
    url: jdbc:postgresql://127.0.0.1:5432/chat_memory_demo
    username: ${CHAT_DB_USER:chat_demo}
    password: ${CHAT_DB_PASSWORD:local_dev_only}
    driver-class-name: org.postgresql.Driver

  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
```

Cấu hình trên là **profile `local` và chỉ dành cho thực hành**. `initialize-schema: always` cho phép Spring AI chạy vendor-specific schema script trên PostgreSQL; mặc định property này là **`embedded`**, nên với PostgreSQL chưa có bảng thì ứng dụng có thể kết nối thành công nhưng lưu message thất bại vì không tồn tại `SPRING_AI_CHAT_MEMORY`. Cấu hình schema script mặc định là `classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql`, platform thường được nhận diện từ DB.

**Production:**
- Dùng `initialize-schema: never` và quản lý schema với Flyway/Liquibase đã kiểm thử;
- database migration chạy một lần, trong quy trình deploy có quyền phù hợp, thay vì mọi app instance tự chạy DDL;
- secret phải lấy từ môi trường/vault; không chứa mật khẩu thực trong git;
- bật TLS/SSL và giới hạn quyền DB theo chính sách;
- không dùng profile local expose debug endpoint ra Internet.

### 6.1. Hạn chế schema và DB dialect

Spring AI 2.x dùng bảng `SPRING_AI_CHAT_MEMORY`, trong đó `sequence_id` quyết định thứ tự message trong conversation, còn `timestamp` ghi thời điểm message được tạo và được đưa vào metadata khi đọc lại. Khi database đang có **schema từ Spring AI 1.x**, không được chỉ bật `initialize-schema: always` rồi cho rằng schema tự nâng cấp: **phải migration cột `sequence_id` và index tương ứng**.

Nếu tự build repository thay vì auto-configuration:

```java
ChatMemoryRepository jdbcRepository =
        JdbcChatMemoryRepository.builder()
                .jdbcTemplate(jdbcTemplate)
                .dialect(new PostgresChatMemoryRepositoryDialect())
                .build();
```

Đây là **phương án thay thế**, không nên đăng ký đồng thời với repository do starter auto-create nếu không kiểm soát `@Bean` và dependency injection. Mục 7 dùng auto-configuration để giảm code.

## 7. Wiring ChatMemory và ChatClient với repository JDBC

### 7.1. Cấu hình bean Spring Boot

```java
package demo.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultSystem("""
                        Bạn là trợ giảng Java.
                        Chỉ sử dụng thông tin từ ngữ cảnh được cấp;
                        khi chưa rõ, hãy nói chưa rõ.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Tại đây `ChatMemoryRepository` do JDBC starter auto-configure từ `DataSource`, **không còn `new InMemoryChatMemoryRepository()`**. `maxMessages(12)` giới hạn theo **số message**, không phải số lượt hay số token. `ChatClient` dùng một Advisor mặc định; caller vẫn phải truyền `conversationId` trên mọi request. Nếu ứng dụng có nhiều bean `ChatMemory` hoặc `ChatClient`, phải kiểm xem endpoint dùng đúng bean — không cho builder khác bỏ sót Advisor.

### 7.2. Kiểm tra repository implementation

Một kiểm tra startup trong môi trường local có thể là:

```java
// Thêm trong @Configuration với các import tương ứng.
@Bean
@Profile("local")
ApplicationRunner verifyRepositoryType(ChatMemoryRepository repository) {
    return args -> {
        if (!(repository instanceof JdbcChatMemoryRepository)) {
            throw new IllegalStateException(
                    "Expected JDBC ChatMemoryRepository: "
                    + repository.getClass().getName());
        }
        System.out.println("JDBC repository wiring OK");
    };
}
```

Import `ApplicationRunner`, `@Profile`, `@Bean` và `JdbcChatMemoryRepository` từ package đúng phiên bản (ví dụ `org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository`). Nếu có proxy/decorator, `instanceof` có thể không đủ; test hành vi **đọc bằng repository instance mới** ở mục 12 đáng tin hơn. Không log JDBC URL kèm mật khẩu hoặc raw messages.

### 7.3. Tùy chọn manual bean cho nhiều DataSource

```java
// Phương án thay thế auto-config nếu ứng dụng có nhiều DataSources.
@Bean
ChatMemoryRepository jdbcMemoryRepository(
        @Qualifier("chatMemoryJdbcTemplate") JdbcTemplate template) {
    return JdbcChatMemoryRepository.builder()
            .jdbcTemplate(template)
            .dialect(new PostgresChatMemoryRepositoryDialect())
            .build();
}
```

`chatMemoryJdbcTemplate` phải do ứng dụng cấu hình trỏ vào DB memory. Đừng tạo bean manual song song với bean auto-config và để dependency injection chọn tùy ý. Khi tự dựng repository, cần xử lý schema initialization riêng. Trong demo một DataSource, **ưu tiên cách auto-config ở mục 7.1**.

## 8. API chatbot local với conversation ID ổn định

Một endpoint chạy **chỉ profile local** đủ để kiểm hai lượt qua restart. Code dưới đây **không có authentication/authorization**; không deploy nguyên xi lên production.

```java
package demo.memory;

import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@Profile("local")
@RestController
@RequestMapping("/demo/chat")
public class LocalChatController {

    private final ChatClient chatClient;

    public LocalChatController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public record ChatInput(String conversationId, String question) { }
    public record ChatOutput(String conversationId, String answer) { }

    @PostMapping
    public ChatOutput ask(@RequestBody ChatInput input) {
        if (input == null || input.question() == null
                || input.question().isBlank()
                || input.question().length() > 3000) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid question");
        }

        final String conversationId;
        try {
            conversationId =
                    UUID.fromString(input.conversationId()).toString();
        }
        catch (IllegalArgumentException | NullPointerException ex) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid conversation ID");
        }

        String answer = chatClient.prompt()
                .user(input.question().strip())
                .advisors(a -> a.param(
                        MemoryAdvisor.CONVERSATION_ID, conversationId))
                .call()
                .content();

        return new ChatOutput(conversationId, answer);
    }
}
```

**Lưu ý:** `UUID.fromString` chỉ kiểm **định dạng**; ai biết ID không đồng nghĩa được quyền đọc history. Production phải lấy user/tenant từ authentication, kiểm owner, hạn mức, requestId/idempotency và quyền trước khi gọi `ChatClient`. Controller inject bean `ChatClient`; không gọi `ChatClient.create(model)` trong mỗi request, vì sẽ bỏ mặc định Memory Advisor.

### 8.1. Luồng an toàn ở API thật

```text
POST /api/conversations/{conversationId}/messages
 -> authenticate principal
 -> authorize principal against owner/tenant of conversation ID
 -> validate question and idempotent requestId
 -> serialize concurrent turns per conversation if necessary
 -> ChatClient + MemoryAdvisor.CONVERSATION_ID
 -> persist business outcome/metadata
 -> return permitted response fields
```

Đây là **pseudocode ứng dụng**, không phải endpoint/framework API được Spring AI cung cấp. `conversationId` xác định hội thoại, không thay thế `requestId`.

## 9. Nghiệm thu bằng hai lần chạy JVM thật sự

**Mục tiêu:** JVM-A dừng hoàn toàn; JVM-B khởi động lại, dùng **cùng DB/volume và cùng conversation ID**, đọc được message của JVM-A. Đừng dùng việc tạo lại một bean trong cùng JVM làm bằng chứng restart.

### 9.1. Chạy lần thứ nhất và ghi lại PID

Đảm bảo PostgreSQL sẵn sàng:

```bash
docker compose up -d postgres
docker compose ps
```

Chạy ứng dụng theo profile local:

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=local
```

Với Windows PowerShell, dùng `.\mvnw.cmd` thay vì `./mvnw`. Provider thật cần `OPENAI_API_KEY`; kiểm chứng JDBC thuần ở mục 12 không cần LLM hay API key. Ghi **PID-A** hoặc container ID của ứng dụng.

Chọn hai UUID thử nghiệm:

```text
C1 = 11111111-1111-4111-8111-111111111111
C2 = 22222222-2222-4222-8222-222222222222
```

Hai ID này chỉ dành cho local, **không phải token cấp quyền**.

### 9.2. Gửi hai lượt C1 trước restart

Ví dụ Bash/curl:

```bash
curl --fail-with-body -X POST "http://127.0.0.1:8080/demo/chat" \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"11111111-1111-4111-8111-111111111111","question":"Mã dự án thử nghiệm của tôi là ORBIT-26. Hãy xác nhận."}'

curl --fail-with-body -X POST "http://127.0.0.1:8080/demo/chat" \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"11111111-1111-4111-8111-111111111111","question":"Tôi đã nói mã dự án nào?"}'
```

PowerShell tương đương cho một lượt:

```powershell
$body = @{
  conversationId = '11111111-1111-4111-8111-111111111111'
  question = 'Mã dự án thử nghiệm của tôi là ORBIT-26.'
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8080/demo/chat' -ContentType 'application/json' -Body $body
```

Nếu model không nhắc chính xác `ORBIT-26` thì **chưa đủ kết luận** JDBC bị lỗi; phải kiểm history thực được lưu.

### 9.3. Kiểm dữ liệu DB trước restart

Kết nối:

```bash
docker compose exec postgres psql -U chat_demo -d chat_memory_demo
```

Truy vấn **chỉ metadata**:

```sql
SELECT conversation_id,
       COUNT(*) AS stored_messages,
       MIN(sequence_id) AS first_sequence,
       MAX(sequence_id) AS last_sequence
FROM spring_ai_chat_memory
WHERE conversation_id = '11111111-1111-4111-8111-111111111111'
GROUP BY conversation_id;

SELECT sequence_id, type, "timestamp"
FROM spring_ai_chat_memory
WHERE conversation_id = '11111111-1111-4111-8111-111111111111'
ORDER BY sequence_id;
```

Hai lượt bình thường không có tool thường lưu **4 message** (USER/ASSISTANT theo cặp), trong phạm vi `maxMessages(12)`. Nhưng con số có thể khác khi model lỗi, guardrail từ chối, stream bị hủy hay có policy khác. Thứ tự `sequence_id` là bằng chứng bổ sung mà `COUNT(*)` không có.

Với **fixture giả** duy nhất của bài tập, có thể đếm marker mà không in raw content:

```sql
SELECT COUNT(*) AS marker_rows
FROM spring_ai_chat_memory
WHERE conversation_id = '11111111-1111-4111-8111-111111111111'
  AND content LIKE '%ORBIT-26%';
```

`content` có thể chứa serialized message; substring chỉ là sanity check cho dữ liệu demo. **Không** dùng query này để dò dữ liệu người dùng thật hoặc dump message vào log production.

### 9.4. Dừng Spring Boot, giữ nguyên PostgreSQL

1. Dừng ứng dụng bằng Ctrl+C/stop service và xác nhận HTTP `127.0.0.1:8080` không còn trả response.
2. Xác nhận **PID-A đã kết thúc**; không chỉ reload trang web.
3. `docker compose ps` phải cho thấy DB vẫn chạy.
4. Có thể truy vấn PostgreSQL lần nữa **khi ứng dụng đã tắt**: dữ liệu vẫn ở DB.
5. **Không dùng `docker compose down -v`**; nó xóa named volume. Đừng xóa database/table hoặc thay `spring.datasource.url` giữa hai lượt.

### 9.5. Khởi động JVM-B và gửi lại đúng C1

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=local

curl --fail-with-body -X POST "http://127.0.0.1:8080/demo/chat" \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"11111111-1111-4111-8111-111111111111","question":"Sau khi restart, tôi đã nói mã dự án nào?"}'
```

Ghi **PID-B khác PID-A**. Chạy lại `SELECT`; dữ liệu cũ còn và có thêm message của lượt mới. Nếu đáp án model chính xác, đây là **tín hiệu bổ trợ**, không thay thế bằng chứng repository/typed history.

Sau đó gửi request bằng ID **C2**:

```bash
curl --fail-with-body -X POST "http://127.0.0.1:8080/demo/chat" \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"22222222-2222-4222-8222-222222222222","question":"Tôi là một cuộc hội thoại khác."}'
```

C2 phải có history riêng, **không mang marker `ORBIT-26` từ C1**. Kiểm bằng repository/Prompt trong test; một API production còn phải **từ chối** khi user B cố dùng ID của user A.

### 9.6. Biên bản bằng chứng

| Mốc | Process | ID | Database | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Trước restart | PID-A | C1 | PostgreSQL volume V1 | Có history U1/A1/U2/A2 theo policy. |
| Sau khi dừng app | Không có JVM app | C1 | V1 vẫn hoạt động | SQL vẫn đọc được rows. |
| Sau restart | PID-B ≠ PID-A | **C1 cũ** | **V1 cũ** | History trước restart còn; lưu lượt sau bình thường. |
| Isolation | PID-B | C2 | V1 | Không có dữ liệu C1 trong C2. |

**Điều kiện bắt buộc:** cùng DB, cùng schema, cùng ID, **process mới**. Nếu chỉ tạo một `ChatMemory` bean mới trong cùng process, test đó chưa đủ mạnh.

## 10. Xác nhận đúng typed Message và prompt, không chỉ đếm rows

Spring AI đưa **typed Message** vào prompt, không phải một chuỗi được nối tùy ý. Một helper test đọc qua `ChatMemoryRepository`:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

static boolean hasPriorUserMarker(
        ChatMemoryRepository repository,
        String conversationId, String marker) {

    List<Message> messages =
            repository.findByConversationId(conversationId);

    return messages.stream()
            .filter(m -> m.getMessageType() == MessageType.USER)
            .anyMatch(m -> m.getText().contains(marker));
}
```

Khi đã ghi `C1` vào DB, tạo **repository instance mới** hoặc chạy **JVM thứ hai** trỏ cùng `DataSource` rồi assert helper trả `true` với marker `ORBIT-26`. Kiểm thêm:
- USER/ASSISTANT có **đúng role**.
- Message được đọc từ cũ đến mới (`sequence_id`).
- Memory window giữ đúng turn-boundary/policy.
- C2 không có marker thuộc C1.
- Nếu có timestamp metadata, giá trị tạo gốc không bị thay vô cớ sau restart.

### 10.1. Timestamp từ JdbcChatMemoryRepository

```java
import java.time.Instant;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;

for (Message m : chatMemory.get(conversationId)) {
    Instant createdAt = (Instant) m.getMetadata()
            .get(JdbcChatMemoryRepository.CONVERSATION_TS);

    // Trong unit/integration test: assertNotNull(createdAt).
    // Không in m.getText() trong log production.
}
```

`CONVERSATION_TS` tương ứng thời gian message **được tạo**, không phải thời gian JVM-B restart. Nếu dữ liệu 1.x được nâng cấp, metadata/timestamp và việc so sánh `Message.equals` có thể khác so với object mới khởi tạo.

### 10.2. Capture prompt bằng fake model

Một phép kiểm riêng nhằm chứng minh Advisor đã **nạp history vào prompt**, thay vì model tự đoán:

```java
ArgumentCaptor<Prompt> captured = ArgumentCaptor.forClass(Prompt.class);
verify(fakeModel).call(captured.capture());

boolean hasOldMarker = captured.getValue().getInstructions()
        .stream()
        .anyMatch(m -> m.getMessageType() == MessageType.USER
                && m.getText().contains("ORBIT-26"));

assertTrue(hasOldMarker);
```

Đoạn assertion này thuộc **fixture JUnit có `fakeModel`** và imports Mockito/JUnit. Nó chứng minh prompt có user message cũ; **không thay thế test restart process** ở mục 9.

## 11. Đảm bảo cửa sổ message và thứ tự không đổi sau JDBC

`MessageWindowChatMemory` không phải một append-only history store. Khi `add`, nó lấy snapshot, thêm messages, thực hiện eviction rồi gọi `ChatMemoryRepository.saveAll`. Phương thức `saveAll` **thay thế toàn bộ snapshot của conversation ID**, không append hai message mới vào một transaction log.

### 11.1. Test window không phụ thuộc model

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(jdbcRepository)
        .maxMessages(6)
        .build();

String id = UUID.randomUUID().toString();

memory.add(id, List.of(
        new UserMessage("T1-U"),
        new AssistantMessage("T1-A")));
memory.add(id, List.of(
        new UserMessage("T2-U"),
        new AssistantMessage("T2-A")));
memory.add(id, List.of(
        new UserMessage("T3-U"),
        new AssistantMessage("T3-A")));

List<Message> before = memory.get(id);
assertEquals(6, before.size());

memory.add(id, List.of(
        new UserMessage("T4-U"),
        new AssistantMessage("T4-A")));

List<Message> after = memory.get(id);
assertTrue(after.size() <= 6);
assertFalse(after.stream()
        .anyMatch(m -> "T1-U".equals(m.getText())));
```

Đây là snippet dành cho test Java có imports `List`, `UUID`, `UserMessage`, `AssistantMessage`, `Message`, `ChatMemory` và JUnit. Sau eviction, **T1 có thể biến mất khỏi snapshot JDBC**; nếu business yêu cầu lịch sử đầy đủ để audit, phải lưu một raw history riêng hoặc dùng Session Memory event log với retention phù hợp.

### 11.2. Nguy cơ truncate turn

Khi `maxMessages` thấp hơn độ dài một lượt (ví dụ tool loop lớn), eviction không nên để một `ToolResponseMessage` bị “mồ côi”. Implementation Spring AI 2.x cắt theo **turn boundary**, nên số message thực lưu có thể **nhỏ hơn** giới hạn đặt ra. Đừng assert luôn đúng `maxMessages` sau mỗi lần `add`; hãy assert các role/turn hợp lệ.

### 11.3. SystemMessage và nội dung được lưu

Theo Spring AI Chat Memory, `MessageWindowChatMemory` giữ `SystemMessage` theo rule và khi xuất hiện chỉ dẫn hệ thống mới có thể loại chỉ dẫn cũ. Tuy nhiên trong ứng dụng ở mục 7, `defaultSystem(...)` trên ChatClient là policy **cấu hình ứng dụng**, không nên suy mọi system prompt đều được lưu trong JDBC memory. Test cần phân biệt system policy hiện hành với message lịch sử được `ChatMemory` quản lý.

### 11.4. Khi nào `ChatMemory.get` khác bản ghi raw DB?

`ChatMemory.get(id)` trả window hiện được quản lý. `JdbcChatMemoryRepository.findByConversationId(id)` trả snapshot đã lưu theo ID; trong thiết kế `MessageWindowChatMemory` thông thường, hai tập này gần tương ứng, nhưng có thể khác nếu:
- ứng dụng dùng cache/decorator hay summary;
- có ghi bằng repository trực tiếp ngoài ChatMemory;
- một request đang chạy song song với writer;
- code custom đặt policy khác;
- migration schema/serializer chưa tương thích.

Vì vậy test nên so *vai trò, thứ tự và marker quan trọng* thay vì so serialized JSON text như một định dạng bất biến.

## 12. Integration test JDBC bằng Testcontainers, không cần LLM

Test ở mục 9 là **process restart thật**. Trước khi chạy bài đó, có thể dùng Testcontainers để bắt lỗi schema, serialize và readback trong CI mà không cần model provider.

### 12.1. Dependencies test

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-postgresql</artifactId>
    <scope>test</scope>
</dependency>
```

Các artifact/test dependencies phải được BOM tương ứng quản lý. Testcontainers cần runtime Docker được phép chạy trong môi trường test, nhưng **bài viết này không chạy Docker hay Maven**; người học thực hành ở workspace riêng.

### 12.2. JUnit 5: hai repository instance, một PostgreSQL

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.UUID;

import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.PostgresChatMemoryRepositoryDialect;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class JdbcRepositoryRecoveryIntegrationTest {

    @Container
    static PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:16-alpine")
                    .withDatabaseName("chat_memory_test")
                    .withUsername("test_user")
                    .withPassword("test_password");

    static DataSource dataSource;

    @BeforeAll
    static void setupSchema() {
        DriverManagerDataSource ds = new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());

        new ResourceDatabasePopulator(new ClassPathResource(
                "org/springframework/ai/chat/memory/repository/jdbc/"
                + "schema-postgresql.sql")).execute(ds);

        dataSource = ds;
    }

    private ChatMemoryRepository freshJdbcRepository() {
        return JdbcChatMemoryRepository.builder()
                .jdbcTemplate(new JdbcTemplate(dataSource))
                .dialect(new PostgresChatMemoryRepositoryDialect())
                .build();
    }

    @Test
    void newRepositoryObjectCanReadPreviouslyPersistedMessages() {
        String id = UUID.randomUUID().toString();

        ChatMemoryRepository writer = freshJdbcRepository();
        writer.saveAll(id, List.of(
                new UserMessage("ORBIT-26"),
                new AssistantMessage("Đã ghi nhận.")));

        // Không dùng lại object repository writer.
        ChatMemoryRepository reader = freshJdbcRepository();
        List<Message> restored = reader.findByConversationId(id);

        assertEquals(2, restored.size());
        assertEquals(MessageType.USER,
                restored.get(0).getMessageType());
        assertEquals("ORBIT-26", restored.get(0).getText());
        assertEquals(MessageType.ASSISTANT,
                restored.get(1).getMessageType());
        assertEquals("Đã ghi nhận.", restored.get(1).getText());

        String differentId = UUID.randomUUID().toString();
        assertTrue(reader.findByConversationId(differentId).isEmpty());
    }
}
```

**Về packages/imports:** Spring AI 2.1 có các package khác nhau trong phần JDBC tùy artifact; hãy dùng IDE/Javadoc để chọn đúng class `JdbcChatMemoryRepository` và `PostgresChatMemoryRepositoryDialect` theo dependency hiện tại. Mẫu tích hợp thể hiện luồng **JDBC datasource → schema → writer → fresh reader**, không đòi một `ChatModel` bean. Nếu dự án dùng auto-config, có thể thay `freshJdbcRepository()` bằng application context/slice thích hợp; không cố dùng `@SpringBootTest` toàn bộ rồi vô tình tạo provider client cần API key.

**Quan trọng:** bài test trên chứng minh **persistence qua một object mới trong cùng process**, **chưa chứng minh restart JVM**. Bài nghiệm thu mục 9 vẫn phải chạy vì nó bắt được lỗi profile/DB URL/volume/bean wiring chỉ xuất hiện giữa hai lần khởi động.

### 12.3. Kiểm test thất bại có chủ đích

Trước khi tin kết quả PASS, thử các lỗi có kiểm soát:
- Trỏ `dataSource` vào DB trống **chưa có schema**: thao tác `saveAll` phải báo lỗi, không giả vờ ghi vào RAM.
- Khởi tạo reader với **database khác**: `findByConversationId(id)` phải rỗng. Điều này cho biết test thực sự phụ thuộc DB.
- Giảm permission tài khoản chỉ còn SELECT: write phải thất bại, không báo “đã lưu”.
- Dùng ID C2 khác: không có marker C1.
- Gọi `deleteByConversationId(C1)` rồi đọc lại: message bị xóa khỏi repository chuẩn.

Các lỗi này chạy trên **database test cô lập**, không thay đổi schema dữ liệu thật.

### 12.4. Thử “restart” tự động bằng hai tiến trình

Để có test E2E tự động **thật sự**, cần chạy ứng dụng hai lần dưới một process supervisor/test harness:

```text
start PostgreSQL container + persistent test volume
start app-process-A with --spring.profiles.active=local
wait until health check READY
POST C1 with marker
read DB, assert marker exists
stop app-process-A; assert process gone
start app-process-B with SAME datasource settings
read DB with fresh connection; assert prior marker
POST C1 follow-up; capture prompt or verify persistence
POST C2; assert isolation
stop app-process-B
cleanup only TEST data/volumes at the end
```

Đây là **test plan**, không phải file script có sẵn. Với CI, dùng fixtures và app ports riêng, health/readiness probe thực, timeout có giới hạn, record process/container IDs. Nếu model provider fake được cung cấp ở test profile, test E2E không bị token quota/network bên ngoài làm nhiễu.

## 13. Mang dữ liệu InMemory cũ sang JDBC: không có phép màu

Thay `InMemoryChatMemoryRepository` bằng `JdbcChatMemoryRepository` **không tự di chuyển những object đang trong heap**. Nếu JVM cũ đã tắt và không có backup/history khác, những messages chỉ tồn tại trong RAM **không thể được khôi phục**. Cần ra quyết định rõ:

| Trường hợp | Chiến lược |
| --- | --- |
| Chatbot demo chưa có dữ liệu cần giữ | Chuyển backend, chấp nhận conversation cũ bắt đầu lại. |
| Có business history riêng trong DB/log | Backfill từ nguồn đó, chuyển schema/role đúng. |
| In-memory process cũ vẫn chạy | Tạm dừng traffic, copy snapshots từng ID sang JDBC trước khi tắt. |
| Hệ nhiều instances giữ RAM rời rạc | Cần quét/copy từ **từng instance** còn sống, giải quyết ID collision và race; có thể không có snapshot toàn cục. |
| Có dữ liệu nhạy cảm | Áp dụng consent/retention/authorization, không âm thầm copy mọi ID. |

### 13.1. Backfill khi nguồn RAM còn sống

Ví dụ mã **chỉ chạy trong migration job có bảo vệ**, sau khi đã chặn writers vào repository RAM:

```java
ChatMemoryRepository sourceRam = existingInMemoryRepository;
ChatMemoryRepository targetJdbc = preparedJdbcRepository;

for (String id : sourceRam.findConversationIds()) {
    // 1. Kiểm chủ sở hữu/quyền, chính sách retention và namespace.
    // 2. Chặn các write cùng id trong toàn bộ thời gian snapshot.
    List<Message> sourceMessages =
            sourceRam.findByConversationId(id);

    if (!sourceMessages.isEmpty()) {
        targetJdbc.saveAll(id, List.copyOf(sourceMessages));
    }

    List<Message> restored = targetJdbc.findByConversationId(id);

    // 3. So số lượng/role/text/sequence được backend hỗ trợ;
    // 4. Báo thiếu tool messages/metadata không thể lưu.
    // 5. Audit kết quả bằng requestId/opaque ID, không in raw content.
}
```

`sourceRam` và `targetJdbc` là **hai repository khác nhau**, được cung cấp tường minh cho migration job. `saveAll` **replace snapshot**; không chạy job trong lúc ChatClient đang tiếp tục ghi RAM/JDBC song song rồi mong last write luôn đúng.

### 13.2. Quy trình cutover an toàn hơn copy nóng

1. **Plan:** liệt kê các nguồn memory và conversation có chủ, chốt retention, chọn migration window.
2. **Backup:** tạo backup DB hiện có; chuẩn bị target schema, indexes và quyền.
3. **Quiesce:** tạm ngừng nhận/gửi các lượt vào RAM, đợi in-flight writes kết thúc; nếu không, cần dual-write/CDC có conflict policy được thiết kế riêng.
4. **Copy:** đọc snapshots từ nguồn RAM **khi chúng còn sống**, chuyển typed message theo thứ tự hợp lệ.
5. **Verify:** kiểm count, role, ID, timestamp có thể giữ; test sample conversations và không lộ nội dung.
6. **Switch:** thay repository cấu hình, buộc mọi request mới đi JDBC; quan sát errors và số JDBC rows.
7. **Retire:** chỉ dừng RAM sources sau khi đã xác minh copy/traffic mới, hoặc có quyết định chấp nhận mất dữ liệu cũ.
8. **Rollback:** tránh chuyển về RAM trống, vì có thể làm mất message đã ghi **sau cutover**; nếu cần rollback, giữ JDBC làm nguồn chuẩn hoặc có reverse migration được kiểm thử.

**Giới hạn:** InMemoryChatMemoryRepository chỉ có **window snapshot**, không chứa raw history đã bị eviction. Backfill không thể tái tạo lượt đã xóa khỏi cửa sổ. Nếu cần audit, khôi phục từ **nguồn nghiệp vụ** độc lập.

### 13.3. Nâng cấp schema JDBC từ Spring AI 1.x

Khi repository JDBC đã có dữ liệu từ bản cũ, Spring AI 2.x bổ sung cột `sequence_id` và index `SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX`. Tài liệu nâng cấp có hướng migration/backfill theo từng conversation. Không xóa bảng khi dữ liệu phải giữ; không tin `initialize-schema: always` tự đổi schema cũ sang mới. Nếu schema thiếu cột, có thể thấy lỗi SQL dù JDBC URL/credentials đều đúng.

Thứ tự kiểm tra migration:
- DB đã có bảng gì, version schema nào?
- Có cột `sequence_id` và index đúng dialect không?
- Dữ liệu cũ có thứ tự ổn định/không bị trùng timestamp không?
- Script migration có được chạy một lần, được backup và rollback test không?
- Version Spring AI trên tất cả app instances có tương thích schema khi rolling deploy không?

## 14. Xử lý lỗi: từ “không có bảng” đến “model không nhớ”

### 14.1. Ma trận triệu chứng và kiểm tra

| Triệu chứng | Nguyên nhân có thể | Bằng chứng/khắc phục |
| --- | --- | --- |
| `relation "spring_ai_chat_memory" does not exist` | PostgreSQL chưa được init schema; property mặc định chỉ init DB embedded. | Với **local**, đặt `spring.ai.chat.memory.repository.jdbc.initialize-schema=always`; với production, chạy migration đúng dialect. |
| `column sequence_id does not exist` | Bảng từ Spring AI 1.x, ứng dụng đã nâng 2.x. | Dùng migration có backup để thêm/backfill `sequence_id` và index; không xóa table production. |
| JDBC connect refused | DB chưa chạy, host/port sai, Docker network khác. | `pg_isready`, `docker compose ps`, kiểm `localhost` vs `postgres`. |
| Password authentication failed | Sai tài khoản/secret, Postgres volume được tạo với credential cũ. | Kiểm secret manager, DB role; thay env `POSTGRES_PASSWORD` không tự cập nhật password của cluster đã init. |
| Spring Boot tạo sai `ChatMemoryRepository` | Starter thiếu, có bean `InMemory...` custom, multiple beans/DataSources. | Kiểm bean injection, `@Qualifier`, dependency tree và test `freshJdbcRepository()`. |
| Chatbot có lịch sử trước restart, mất sau restart | App nối vào DB khác, volume bị xóa, ID khác, profile khác, memory vẫn in-memory. | So cùng DB/volume/PID, schema, C1; đọc SQL lúc app đã tắt. |
| DB có rows nhưng model nói không nhớ | Sai `conversationId`, Advisor chưa gắn, window eviction, prompt quá dài, model suy luận sai. | Capture `Prompt.getInstructions()` với fake model; đọc `ChatMemory.get(C1)`. |
| Chỉ còn USER, thiếu ASSISTANT | Model lỗi, stream cancel, ghi after thất bại, request in-flight. | Kiểm error/terminal signal và persistence trước/sau model, không tự coi mọi request failed đã rollback. |
| Order USER/ASSISTANT sai | Schema cũ, SQL ordering, concurrency hoặc custom writer. | Kiểm `sequence_id`, window policy, version migration và request timing. |
| Lỗi unique/constraint khi save | Concurrent writes, schema mismatch, transaction bất thường. | Inspect transaction/SQL states; test hai writer cùng ID. |
| Mỗi restart lại khởi tạo bảng | `always` trong môi trường dev hoặc schema script được chạy mỗi lần. | Với DB có dữ liệu, script đúng thường idempotent; production dùng migration/`never`. |
| Tool result biến mất sau restart | `JdbcChatMemoryRepository` cũ không hỗ trợ tool call messages. | Dùng `Session Memory JDBC` nếu cần persisted tool history. |
| RAG vẫn thấy dữ liệu cũ đã xóa | Vector Store khác kho JDBC Chat Memory. | Xóa cả vector documents/cache theo policy, không chỉ `memory.clear`. |
| DB read nhanh nhưng prompt rất dài | Tăng memory window hoặc RAG topK; số message khác số token. | Đo token input, tóm tắt/chọn context, giới hạn prompt budget. |
| User B thấy conversation A | Controller tin client-supplied ID mà không xác minh owner. | Bảo vệ ở service/API và từng source retrieval; không coi UUID là access token. |

### 14.2. Các lệnh kiểm tra an toàn trong môi trường local

```bash
docker compose ps
docker compose logs --tail=100 postgres
docker compose exec postgres pg_isready -U chat_demo -d chat_memory_demo
```

Với SQL:

```sql
SELECT current_database(), current_schema(), current_user;

SELECT table_name
FROM information_schema.tables
WHERE table_schema = current_schema()
  AND table_name = 'spring_ai_chat_memory';

SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'spring_ai_chat_memory'
ORDER BY ordinal_position;
```

Không bật SQL DEBUG in cả bind parameters cho database production chứa PII; nội dung user message có thể lọt vào log. Để debug JDBC, dùng error code, operation, tên dialect, pool saturation, message count, duration và request correlation ID được kiểm soát.

### 14.3. Vì sao reset Postgres password bằng Compose không hiệu quả?

PostgreSQL official image áp dụng `POSTGRES_PASSWORD` khi **khởi tạo data directory mới**. Nếu named volume đã chứa cluster, đổi giá trị env trên container không tự chạy `ALTER ROLE ... PASSWORD`. Đây là lỗi môi trường thường bị hiểu nhầm thành lỗi Spring AI. Trong local, sửa mật khẩu bằng quản trị DB hoặc tái tạo **riêng dữ liệu thử nghiệm** có chủ đích; không xóa volume chứa dữ liệu cần giữ.

### 14.4. Lỗi test có thể là lỗi của fixture

Một `@SpringBootTest` có provider `ChatModel` thật có thể lỗi trước khi test repository vì thiếu API key. Để kiểm thuần JDBC, chọn bài `JdbcRepositoryRecoveryIntegrationTest` chỉ dựng `DataSource`, `JdbcTemplate`, repository và schema. Nếu test HTTP end-to-end, dùng fake model ở một profile test riêng để không lẫn độ trễ/chi phí provider.

## 15. Bảo mật, quyền riêng tư, retention và backup

### 15.1. Tài khoản DB và thông tin nhạy cảm

Conversation có thể chứa mã dự án, email, thông tin nội bộ, output của tool, dữ liệu người dùng. Chuyển sang persistent JDBC làm dữ liệu tồn tại **lâu hơn tuổi thọ JVM**, nên cần chính sách mới:

- DB role chỉ được đọc/ghi schema và bảng đã cấp, không dùng superuser cho ứng dụng.
- Dùng TLS, firewall, network segmentation, secret manager và rotation.
- Không log raw `UserMessage`, `AssistantMessage`, token API, filter metadata hay SQL bind values.
- Không dùng `conversationId`/`userId` làm label Micrometer/Prometheus (high cardinality và rò định danh).
- Ghi rõ thời hạn lưu, căn cứ xử lý dữ liệu, quy trình yêu cầu xóa, và backup retention.
- Với dữ liệu nội bộ có hạn chế, tránh dùng một model provider ngoài tổ chức nếu chưa được phê duyệt.
- Chỉ lưu **message cần thiết** cho context. Không coi ChatMemory là một kho audit đầy đủ bất biến.

### 15.2. Authorization trước mọi memory lookup

Ví dụ `conversationId` là UUID không đủ. Mỗi lần đọc/ghi/xóa, ứng dụng cần tra bản ghi owner/tenant bằng thông tin **đã xác thực** từ security context. Với hệ multi-tenant, có thể dùng một bảng nghiệp vụ:

```sql
-- Schema nghiệp vụ MINH HỌA, không phải table Spring AI.
CREATE TABLE app_conversation (
    id UUID PRIMARY KEY,
    owner_user_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Trong production API, `owner_user_id` phải lấy từ `Authentication` (không tin `userId` gửi trong body). Kiểm quyền **trước** `ChatMemory.get`, `ChatClient.prompt`, `deleteByConversationId` và trước truy hồi memory vector. `findConversationIds()` của repository là API thao tác backend, **không phải** endpoint liệt kê “conversation tôi có quyền xem”.

### 15.3. Xóa hội thoại và race khi còn request

`ChatMemory.clear(conversationId)` hoặc `ChatMemoryRepository.deleteByConversationId(id)` xóa memory ở **repository đó**. Nhưng nếu App A đang gọi model trong khi App B xóa C1, App A có thể ghi assistant sau thao tác xóa và **hồi sinh dữ liệu**. Nếu ứng dụng có cache, session hoặc Vector Store, xóa một bảng JDBC chưa chắc xóa những bản sao khác.

Một quy trình an toàn hơn gồm:
1. Xác minh owner và quyền xóa.
2. Đặt `DELETING/DELETED` hoặc tombstone/generation ở nguồn chuẩn của ứng dụng.
3. Chặn request mới và vô hiệu quyền commit của writer cũ.
4. Xóa repository chính, invalidation cache và vector documents theo retention.
5. Theo dõi/retry các bước xóa phân tán, đối chiếu backup và log theo chính sách.

**Không cung cấp endpoint `DELETE /demo/chat/{id}` không có authorization trong bài lab** để tránh gợi ý một bề mặt tấn công không an toàn.

### 15.4. Backup/restore khác restart

| Sự cố | JDBC + PostgreSQL tự xử lý được? |
| --- | --- |
| Spring Boot restart, DB giữ nguyên | **Có**, dữ liệu đã commit vẫn nằm ở DB. |
| Một app instance bị kill, instance mới dùng chung DB | **Có thể**, nếu dữ liệu đã commit và không bị stale/ghi đè. |
| PostgreSQL container restart, named volume còn | Thông thường **có**, theo tính bền vững của PostgreSQL/volume. |
| Xóa volume/database hoặc disk bị mất | **Không**; cần backup/replication và restore. |
| Schema migration sai/corrupt data | **Không tự chữa**; cần rollback/backup và quy trình migration. |
| Hai concurrent requests ghi đè snapshot | **Không**; cần cơ chế đồng bộ/CAS/serial turn. |
| Input message vượt cửa sổ `maxMessages` | Không tự giữ raw history; snapshot có thể eviction. |

Đừng ghi trong biên bản “hệ thống đã có disaster recovery” chỉ vì vượt qua test restart JVM.

## 16. Mở rộng: Session Memory JDBC của Spring AI 2.1

Spring AI 2.1 hướng đến `SessionService` + `SessionRepository` với **append-only event log**, active view và compaction. `JdbcSessionRepository` dùng các bảng **`AI_SESSION`**, **`AI_SESSION_INDEX`** và **`AI_SESSION_EVENT`**, khác bảng **`SPRING_AI_CHAT_MEMORY`** của Chat Memory cũ.

### 16.1. Thay starter và wiring — một thiết kế khác

Nếu xây hệ mới trên Spring AI 2.1+ thay vì duy trì legacy Chat Memory:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

Cấu hình local riêng của Session JDBC:

```yaml
spring:
  ai:
    session:
      repository:
        jdbc:
          initialize-schema: always
```

Đây là **property khác** `spring.ai.chat.memory.repository.jdbc.initialize-schema`. Production nên dùng `never` và migration schema được kiểm soát. Với DataSource, starter auto-config `JdbcSessionRepository` và `SessionService`.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

@Bean
ChatClient sessionChatClient(
        ChatModel model, SessionService sessionService) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    SessionAdvisors.builder(sessionService).build())
            .build();
}

String answer = sessionChatClient.prompt()
        .user("Hãy nhắc lại mã dự án ORBIT-26.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`authorizedSessionId` do ứng dụng đã kiểm quyền. Session ID bắt buộc mỗi call và **không có shared default session**. Trong một app có cả legacy và Session Memory, không nên đồng thời dùng hai bộ Advisor ghi cùng một user turn mà không xác định nguồn chuẩn, tránh nhân đôi history.

### 16.2. Tiêu chí restart với Session Memory

**Quy trình PID-A → PID-B vẫn giữ nguyên**, nhưng bằng chứng dữ liệu thay đổi:

- Trước restart, đọc `SessionService.getEvents(id)` hoặc `SessionRepository` để thấy events.
- Sau restart, `SessionService.getActiveMessages(id)` tạo lại active view và cho model memory của session cũ.
- `AI_SESSION_EVENT` vẫn chứa event gốc kể cả khi active view đã được compact.
- `EventFilter` hoặc compaction có thể làm **prompt không chứa hết raw history**, nên đừng nhầm với mất dữ liệu.
- JDBC Session hỗ trợ event version và `appendEvents(expectedVersion)`; dữ liệu được append, khác `saveAll` replace snapshot.
- Theo tài liệu Session ChatClient, phải **serialize một ChatClient call/session tại một thời điểm** để tool pause/resume không bị đan xen.

### 16.3. Không tự đọc lại được bảng legacy

**Đây không phải migration dữ liệu tự động:** một session ID giống `conversationId` cũ không khiến `JdbcSessionRepository` đọc từ `SPRING_AI_CHAT_MEMORY`. Khi chuyển, phải đưa legacy messages sang event log với type/order/metadata phù hợp, chuẩn hóa ownership/retention, và kiểm prompt mới. Đối với hệ nhiều tool calls, Session JDBC thích hợp hơn vì legacy `JdbcChatMemoryRepository` **không hỗ trợ tool call messages** và có thể âm thầm bỏ chúng khi save.

## 17. Quan sát hiệu năng và tính nhất quán sau cutover

Capstone không kết thúc ở việc “sau restart vẫn còn messages”. Khi dữ liệu chuyển từ heap JVM sang JDBC, request chịu thêm chi phí I/O và rủi ro concurrency. Cần ít nhất một baseline trước/sau.

### 17.1. Những số đo nên có

| Chỉ số | Đặt tại đâu | Dấu hiệu |
| --- | --- | --- |
| `chat.memory.repository.find.latency` | `ChatMemoryRepository.findByConversationId` | Độ trễ đọc trong DB, cache miss/pool wait. |
| `chat.memory.repository.save.latency` | `ChatMemoryRepository.saveAll` | Chi phí replace snapshot/transaction. |
| `chat.memory.repository.errors` | Find/save/delete | Schema lỗi, timeout, DB down. |
| `chat.memory.snapshot.message_count` | Sau load hoặc save | Window quá dài, dữ liệu bất thường. |
| `chat.client.latency` | Quanh `ChatClient` | End-to-end gồm model, RAG, memory, tool. |
| `gen_ai.client.operation` | Spring AI model observation | Độ trễ model, **không đồng nghĩa JDBC latency**. |
| `gen_ai.client.token.usage` | Model adapter/provider | Token input/output và cost trend. |
| `db.vector.client.operation` | Vector Store nếu có RAG | Retrieval/embedding overhead. |
| `chat.memory.stale_or_conflict` | Application-specific | Lost update/cached stale khi có version và kiểm tra được. |

Các meter `chat.memory.*` ở bảng là **đề xuất tùy biến**, không phải mặc định Spring AI. Đặt Timer bao quanh **từng repository method**; không gọi thời gian `MessageChatMemoryAdvisor` inclusive là “thời gian JDBC”, vì nó bao cả model/provider và inner Advisors.

**Không dùng `conversationId` hay `userId` làm metric labels**. Những giá trị này có cardinality cao, có thể khiến hệ giám sát quá tải và rò metadata. Log SQL error/correlation ID đã che giấu trong hệ thống bảo vệ riêng.

### 17.2. Một DB dùng chung không tự bảo đảm chống mất lượt

Ở legacy `MessageWindowChatMemory`:

```text
App A: find(C1) -> snapshot V
App B: find(C1) -> snapshot V
App A: saveAll(C1, V + UserA)  -> committed
App B: saveAll(C1, V + UserB)  -> committed
Final snapshot: V + UserB (UserA có thể mất)
```

Hai ghi thành công không có nghĩa hai cập nhật được merge. `saveAll` **thay thế toàn bộ snapshot**, không có `expectedVersion` trong `ChatMemoryRepository` chuẩn.

Khi production cho phép nhiều request cùng một ID:
- tuần tự hóa **toàn bộ user turn** theo conversation (queue/actor/claim phân tán);
- hoặc dùng backend versioned CAS custom, đồng thời nhận thức rằng CAS write không tự tuần tự hóa model inference;
- áp dụng idempotency khi client retry; phân biệt request ID với conversation ID;
- kiểm rollback/fencing khi worker đã mất quyền ghi sau timeout.

**`synchronized` ở một JVM** hoặc sticky session không ngăn lost update khi có nhiều replicas. `PostgreSQL transaction` quanh riêng `saveAll` cũng không bảo vệ việc hai node đọc snapshot V từ trước.

### 17.3. Cửa sổ history và chi phí token

JDBC giữ snapshot qua restart, nhưng **không tự giảm token cost**. Khi window có 12 message, model vẫn có thể phải nhận tất cả 12 message (cộng system prompt, RAG documents, tool results và output reserve). Những message dài có thể vượt budget dù count nhỏ.

Báo cáo nên so:
- P95 của `repository.find/save` trước/sau cutover;
- P95 của ChatClient/model riêng;
- số message đang lưu, input/output tokens;
- số lượt bị evict/summary;
- tỉ lệ write failure;
- chất lượng khôi phục sau process restart.

Nếu bottleneck là provider inference hay embedding, thêm một cache trước JDBC sẽ không tự giảm token context; cần tối ưu prompt/window/RAG một cách có kiểm thử.

## 18. Các bài tập mở rộng và tình huống kiểm thử

### Bài tập 1 — Chứng minh RAM không bền vững

Chạy chatbot với `InMemoryChatMemoryRepository`, ghi C1 rồi restart app. Đọc lại `memory.get(C1)`.

**Tiêu chí đạt:** C1 mới trống (nếu không có persistence bên ngoài), hiểu vì sao unit test trong cùng JVM không chứng minh restart.

### Bài tập 2 — Đổi đúng repository

Thêm JDBC starter, PostgreSQL datasource và `MessageWindowChatMemory.builder().chatMemoryRepository(repo)`. Kiểm bean thực được inject.

**Tiêu chí đạt:** không còn `new InMemoryChatMemoryRepository()` trong production wiring, không bị chọn nhầm H2 test.

### Bài tập 3 — Sửa lỗi thiếu schema

Giữ PostgreSQL trống, tạm bỏ `initialize-schema: always` và quan sát lỗi. Sau đó bật `always` ở profile local.

**Tiêu chí đạt:** phân biệt JDBC connection thành công với schema hợp lệ. Biết production nên dùng Flyway/Liquibase và `never`.

### Bài tập 4 — Lập biên bản hai JVM

Chạy app PID-A, gửi C1, kiểm SQL, dừng PID-A, chạy PID-B với **cùng DB**, gọi C1 cũ, kiểm history.

**Tiêu chí đạt:** nêu đủ ba bằng chứng process mới, DB cũ và message cũ; không dùng model answer làm bằng chứng duy nhất.

### Bài tập 5 — Tách biệt C1/C2

Tạo conversation C1 có marker `ORBIT-26`, C2 có `LUNAR-17`. Đọc từ fresh repository sau restart.

**Tiêu chí đạt:** C1 không có LUNAR-17 và C2 không có ORBIT-26; user B còn bị API từ chối dùng C1 khi đã có authorization.

### Bài tập 6 — Kiểm order và timestamp

Ghi ba cặp USER/ASSISTANT, đọc lại qua JDBC, kiểm `sequence_id` tăng theo thứ tự và `CONVERSATION_TS` có kiểu `Instant`.

**Tiêu chí đạt:** không so `Message.equals` mù quáng với object dựng mới vì JDBC thêm timestamp metadata.

### Bài tập 7 — Evict turn-boundary

Đặt `maxMessages(6)` và thêm 4 lượt. Kiểm `T1` cũ bị loại, các lượt còn lại không bị cắt giữa user/assistant.

**Tiêu chí đạt:** phân biệt “JDBC persistent window” với raw history vĩnh viễn.

### Bài tập 8 — Migration RAM còn sống

Với một app local vẫn hoạt động, tạm dừng writers, đọc `sourceRam.findConversationIds()`, copy snapshots sang `targetJdbc.saveAll` và đối chiếu.

**Tiêu chí đạt:** hiểu không thể khôi phục dữ liệu RAM sau khi process đã chết, và job copy phải có quyền/retention/điều phối writes.

### Bài tập 9 — Testcontainers không dùng AI provider

Chạy `JdbcRepositoryRecoveryIntegrationTest` trong CI với PostgreSQL Testcontainers, khởi tạo schema, ghi bằng repository thứ nhất, đọc bằng repository thứ hai.

**Tiêu chí đạt:** test không cần API key; đồng thời nói rõ nó chưa chứng minh JVM restart.

### Bài tập 10 — Lỗi connectivity

Dừng PostgreSQL khi app đang chạy, thực hiện một request mới, quan sát write failure; phục hồi DB và đối chiếu state.

**Tiêu chí đạt:** không báo đã lưu chỉ vì model trả lời; xử lý request trạng thái chưa rõ/partial write và retry có giới hạn.

### Bài tập 11 — Không lẫn tool history

Dùng một tool giả trả `TOOL_RESULT`; kiểm `JdbcChatMemoryRepository` cũ không lưu tool-call transcript đầy đủ theo tài liệu. Thử thiết kế tương tự với `SessionAdvisors`/JDBC Session Repository.

**Tiêu chí đạt:** biết khác biệt tool history của legacy snapshot và event log, tránh tuyên bố đã lưu đủ khi backend lọc tool messages.

### Bài tập 12 — Một conversation, hai writer

Tạo barrier cho hai `MessageWindowChatMemory.add(C1, ...)` dùng chung repository. Sau khi cả hai đọc snapshot cũ, cho ghi cạnh tranh.

**Tiêu chí đạt:** tái hiện nguy cơ lost update và đề xuất queue/lock phân tán hoặc CAS thực tại nguồn chuẩn.

### Bài tập 13 — Xóa conversation an toàn

Thử `chatMemory.clear(C1)`, đọc DB, sau đó mô phỏng một request in-flight ghi lại C1 sau khi xóa.

**Tiêu chí đạt:** nhận ra nhu cầu tombstone/generation, authorization, invalidation cache/vector và xóa có retry.

### Bài tập 14 — Rollback triển khai

Sau khi JDBC nhận 10 lượt mới, giả sử app phải rollback code. Xây kế hoạch rollback không làm mất 10 lượt đã commit vào JDBC.

**Tiêu chí đạt:** không rollback bằng cách quay về RAM trắng; giữ DB làm nguồn chuẩn hoặc có reverse migration được kiểm thử.

### Bài tập 15 — Nhánh Session JDBC

Dùng `spring-ai-starter-model-session-jdbc`, `SessionAdvisors`, một session ID ổn định, thực hiện PID-A → PID-B và đối chiếu `AI_SESSION_EVENT`/active view.

**Tiêu chí đạt:** không kỳ vọng `SessionRepository` đọc được `SPRING_AI_CHAT_MEMORY`, biết Session ID là bắt buộc và tool event được lưu đúng.

## 19. Thang đánh giá sản phẩm capstone

Một cách chấm điểm đề xuất tổng **100 điểm**:

| Nhóm | Điểm | Cần nộp bằng chứng gì? |
| --- | ---: | --- |
| PostgreSQL, DataSource và schema | 15 | Compose/profile, DB live, bảng/cột/index thích hợp. |
| Wiring đúng JDBC + Memory Advisor | 20 | Bean ChatMemoryRepository thật, ChatMemory window, ChatClient default Advisor, per-request ID. |
| **Restart process thật** | **25** | PID-A đã dừng, PID-B mới, cùng DB/ID, query đọc lại message cũ. |
| Test typed messages/isolation | 15 | JUnit/Testcontainers hoặc fake model prompt capture, C1/C2 tách biệt. |
| Lỗi, migration và rollback | 10 | Sai schema/DB down/RAM-history plan, không mất dữ liệu có chủ đích. |
| An toàn dữ liệu và vận hành | 10 | Authorization/retention, không lộ prompt/secret, backup/restore distinction. |
| Tài liệu nghiệm thu và phân tích trade-off | 5 | Biên bản logic, window/token/concurrency, Session JDBC alternative. |
| **Tổng** | **100** | Hoàn thành có thể tái lập. |

**Điều kiện bắt buộc để được công nhận hoàn thành:** mục **PID-A → PID-B cùng DB/ID** phải có bằng chứng. Dù đạt nhiều điểm ở các phần khác, không có bước này thì chưa chứng minh đúng yêu cầu “khôi phục sau khởi động lại”.

### 19.1. Mẫu biên bản nghiệm thu

```text
SPRING_AI_MEMORY_ADVISORS — CAPSTONE JDBC RESTART

Version: Spring AI ______ / Spring Boot ______ / Java ______
Database: PostgreSQL ______ / schema ______ / volume ______
ChatMemoryRepository: JdbcChatMemoryRepository verified? YES/NO
Window: maxMessages = ______
C1: [opaque test UUID]
C2: [opaque test UUID]

Before restart:
  app process PID-A: ______
  C1 rows / USER / ASSISTANT: ______
  marker present from repository read: YES/NO

Stop:
  PID-A exited: YES/NO
  DB and volume unchanged: YES/NO

After restart:
  app process PID-B: ______
  PID-B != PID-A: YES/NO
  same DB/schema/C1: YES/NO
  C1 previous typed messages restored: YES/NO
  C1 follow-up persisted: YES/NO
  C2 isolated: YES/NO

Additional:
  schema/version migration checked: YES/NO
  secret/PII logging avoided: YES/NO
  DB outage behavior noted: YES/NO
  rollback plan present: YES/NO
  storage-only Testcontainers result: PASS/FAIL/NOT_RUN

RESULT = PASS / FAIL / BLOCKED
Evidence: metadata logs, sanitized SQL counts, test output.
```

Biên bản chỉ chứa **test IDs và metadata đã được phép**, không lưu raw conversation của khách hàng, production credentials hay toàn bộ prompt.

## 20. Ghi nhớ và tài liệu tham khảo

1. **Restart test phải thay JVM thật**, giữ DB/volume và conversation ID; tạo bean mới trong cùng JVM chỉ chứng minh bean không giữ dữ liệu.
2. **JDBC starter chỉ đổi backend cho memory mới**, không chuyển tự động messages đã tồn tại trong `InMemoryChatMemoryRepository`.
3. **Spring AI 2.x JDBC dùng `sequence_id`** để phục hồi message đúng thứ tự; schema 1.x có thể cần migration.
4. **Schema init trên PostgreSQL mặc định không chạy** khi chỉ chọn `embedded`; `always` là lựa chọn thực hành local, `never` kết hợp Flyway/Liquibase là lựa chọn production.
5. **`MessageChatMemoryAdvisor` cần conversation ID mỗi lượt**, còn `JdbcChatMemoryRepository` lưu snapshot do `MessageWindowChatMemory` cắt theo policy.
6. **Model answer không phải bằng chứng persistence.** Kiểm SQL, typed messages, captured prompt và ID isolation.
7. **`ChatMemoryRepository.saveAll` replace snapshot**, nên shared DB không tự bảo đảm no-lost-update khi nhiều writers.
8. **JDBC Chat Memory cũ không lưu đầy đủ tool calls/results**; Session Memory JDBC là hướng cho event log và compaction của Spring AI 2.1+.
9. **Quyền riêng tư, backup/restore, TTL/retention và xóa data** là một phần của hệ memory persistent, không phải việc có thể bỏ sau khi capstone chạy được.
10. **Bằng chứng nghiệm thu quan trọng nhất:** PID-A đã kết thúc, PID-B mới, **C1 và PostgreSQL vẫn là cùng nguồn**, typed memory cũ được đọc lại.

### Nguồn chính thức nên đối chiếu theo phiên bản

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `JdbcChatMemoryRepository`, JDBC starter, schema, timestamp, tool-message limitation và migration.
- [Spring AI — Upgrade Notes 2.0](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): JDBC `sequence_id` migration, module/package name changes và thứ tự message.
- [Spring AI — Upgrade Notes 2.1](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): API Chat Memory deprecated và lý do chuyển sang Session Memory.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor order và context propagation.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `defaultAdvisors` và per-request `advisors`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): ToolCallingAdvisor, message history trong/ngoài loop.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, append-only event log, SessionAdvisors.
- [Spring AI — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `AI_SESSION`/`AI_SESSION_EVENT`, dialect và schema init.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): Session ID, serial execution, tool handling.
- [Testcontainers Java — PostgreSQL](https://java.testcontainers.org/modules/databases/postgres/): PostgreSQL container và dependencies tương thích Testcontainers 2.x.
- [Spring Boot — JDBC Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html): DataSource, JDBC và cấu hình kết nối.
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): phân biệt persistence sau restart với backup/restore khi hỏng dữ liệu.












