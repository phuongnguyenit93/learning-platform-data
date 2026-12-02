# Kiểm thử JDBC hoặc NoSQL bằng Testcontainers và khởi động lại ứng dụng

Trong module **SPRING_AI_MEMORY_ADVISORS**, chúng ta học cách dùng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient` để duy trì ngữ cảnh; giới hạn cửa sổ message, kết hợp ký ức ngữ nghĩa với `VectorStore` và kiểm soát quyền riêng tư, chi phí, tính nhất quán. Một câu hỏi quan trọng là: **sau khi tiến trình ứng dụng dừng rồi khởi động lại, trợ lý có còn đọc được đúng những thông điệp đã lưu trước đó hay không?**

Một unit test dùng `InMemoryChatMemoryRepository` thường chứng minh được hành vi `add/get/clear` **trong cùng tiến trình**, nhưng không chứng minh độ bền của JDBC, MongoDB, Redis hoặc một NoSQL backend ngoài tiến trình. Muốn kiểm tra lời hứa *persistent memory*, cần chạy kho dữ liệu thật hoặc đủ tương đồng bằng **Testcontainers**, chủ động thay thế `ApplicationContext` hoặc client/repository, rồi **đọc lại qua instance mới**.

Bài học thuộc chương **Kiểm thử**, tập trung vào **kiểm thử JDBC hoặc NoSQL bằng Testcontainers và khởi động lại ứng dụng**. Nội dung gồm cách dựng fixture, ví dụ Java với PostgreSQL và MongoDB, kiểm tra schema migration, thứ tự message, cách ly conversation, TTL, xử lý lỗi, retry, streaming và hướng chuyển sang Session Memory 2.1.

Sau bài này, bạn sẽ:

- Phân biệt test memory trong RAM, integration test với database thật và test **restart ứng dụng giữ nguyên database**.
- Dùng Testcontainers khởi động PostgreSQL/MongoDB với cổng động, không phụ thuộc dịch vụ DB cài sẵn.
- Chứng minh dữ liệu **được commit** vẫn đọc được sau khi đóng `ApplicationContext`/DB client cũ và tạo instance mới.
- Kiểm tra giới hạn `MessageWindowChatMemory`, isolation theo `conversationId`, khả năng lưu message types và độ bền qua nhiều request.
- Hiểu khác biệt **restart app**, **restart container** và **database durability với volume**.
- Kiểm soát trạng thái schema, thời gian sống TTL, parallel tests, container lifecycle và dữ liệu thử không chứa bí mật.
- Thiết kế các kiểm thử bổ sung cho `MessageChatMemoryAdvisor`, `ChatClient`, `SessionAdvisors` và `JdbcSessionRepository`.

> **Phạm vi phiên bản:** các API memory được trình bày theo Spring AI **2.1.0**, nơi `ChatMemory`/`ChatMemoryRepository`/`MessageChatMemoryAdvisor` đã **deprecated** (dự kiến loại bỏ trong 3.0.0) nhưng vẫn chạy trong giai đoạn chuyển đổi. Định hướng mới là **Session Memory** với `JdbcSessionRepository`. Những đoạn import Testcontainers minh họa tổ hợp **Spring Boot 3.x và Testcontainers 1.x** (các package `org.testcontainers.containers.*`); nếu dự án dùng **Spring Boot 4.x/Testcontainers 2.x**, cần đối chiếu module và package mới như `org.testcontainers.postgresql.PostgreSQLContainer`. Không trộn dependency từ hai major version mà không kiểm tra BOM.

## 1. Vì sao cần kiểm thử khởi động lại?

Hãy hình dung một chatbot học Java:

```text
Lượt 1 (trước restart):
  USER: "Tôi chọn PostgreSQL để lưu memory."
  ASSISTANT: "Đã ghi nhận lựa chọn PostgreSQL."

Ứng dụng dừng rồi khởi động lại.

Lượt 2 (sau restart):
  USER: "Hồi trước tôi chọn database nào?"
```

Nếu backend thực sự là JDBC/NoSQL persistent repository, ứng dụng mới cần tìm được lời nói trước đó từ cùng `conversationId`. Nếu sử dụng repository in-memory, dữ liệu thường biến mất theo tiến trình.

**Điểm kiểm chứng không phải model có trả lời đúng từ suy đoán hay không.** Một model có thể đoán “PostgreSQL” mà repository đã mất dữ liệu; cũng có thể repository còn đủ history nhưng model vẫn trả lời sai. **Bằng chứng lưu bền** phải đến từ việc đọc lại `ChatMemoryRepository` hoặc `SessionRepository` qua instance mới và so sánh chính xác message, role, metadata phù hợp.

### Ba mức kiểm thử

| Mức | Điều đang thử | Cách triển khai | Kết luận hợp lệ |
| --- | --- | --- | --- |
| **Unit test** | Logic window, ID, mapper, filter. | `InMemoryChatMemoryRepository`/fake. | Quy tắc trong tiến trình hoạt động. |
| **Integration test** | Đọc/ghi/deserialize trên DB thật. | Testcontainers PostgreSQL/MongoDB/Redis. | Adapter lưu dữ liệu đúng trong container đang chạy. |
| **Restart integration test** | Một app instance khác đọc dữ liệu đã ghi. | Đóng context/client A, tạo context/client B, **giữ DB container A**. | Dữ liệu sống sót qua restart ứng dụng. |
| **Disaster/durability test** | DB mất tiến trình/pod/host, phục hồi volume/backup. | Hạ tầng staging, volume/backup/recovery. | Độ bền của DB theo chính sách backup/replication. |

Một `@DirtiesContext` **có thể** bắt Spring TestContext dựng context khác, nhưng bản thân annotation đó không chứng minh database còn nguyên và cũng không bảo đảm các container có vòng đời phù hợp. Test restart nên kiểm soát tường minh hai đời `ApplicationContext` trong cùng một phương thức hoặc có một harness riêng xác nhận container vẫn sống.

## 2. Mô hình đúng: application restart nhưng database vẫn sống

```mermaid
sequenceDiagram
    participant T as JUnit / Testcontainers
    participant DB as PostgreSQL / MongoDB container
    participant A as App context A
    participant B as App context B
    T->>DB: Start một container duy nhất
    T->>A: Boot app với URL của DB
    A->>DB: Tạo schema / kết nối
    A->>DB: Lưu U1, A1 theo conversation C
    DB-->>A: Xác nhận ghi thành công
    T->>A: close()
    Note over DB: Container và database vẫn chạy
    T->>B: Boot app mới, cùng DB URL và schema
    B->>DB: get(C)
    DB-->>B: Trả U1, A1 từ bản ghi bền
    T->>T: Assert role, text, order và isolation
    T->>B: close()
    T->>DB: Stop container khi test hoàn tất
```

Điều kiện cốt lõi:

1. **Cùng một container/database**: không tạo Testcontainer mới khi dựng context B.
2. **Thật sự có hai instance**: context A đã đóng, context B dùng `ChatMemory`/repository bean **mới**.
3. **Dữ liệu đã được ghi**: bước thêm message thành công trước khi đóng context A.
4. **Không dựa vào cache trong RAM**: đọc qua instance B; có thể xác minh bằng truy vấn DB trực tiếp trong môi trường thử.
5. **Không xóa schema/dữ liệu ở lần boot hai**: tránh test setup có `DROP TABLE`, `clean` hoặc `deleteAll` vô tình chạy khi restart.
6. **Assertions kiểm chứng đúng thứ cần đo**: số message, `MessageType`, text, conversation isolation; không chỉ hỏi LLM rồi đánh giá câu chữ.

**Không nhầm:** Testcontainers dừng rồi tạo mới một container database mặc định **không** tương đương restart ứng dụng. Container mới có thể bắt đầu bằng một database trống; muốn kiểm tra sống sót qua restart DB, cần volume/backup đúng cách và kế hoạch kiểm thử riêng.

## 3. Thiết kế bộ kiểm thử tối thiểu trước khi viết code

Với mỗi repository, thiết kế các ca:

| ID | Bước | Điều phải assert |
| --- | --- | --- |
| P1 | `add(C1, U1)` và `add(C1, A1)`. | `get(C1)` chứa message đã ghi, đúng role/text. |
| P2 | Đóng app/context A; khởi tạo B bằng cùng DB. | `get(C1)` từ B vẫn có U1/A1. |
| P3 | Dùng `get(C2)` với ID khác. | Không có message của C1 trong C2. |
| P4 | Ghi thêm U2/A2 ở B rồi đọc lại. | Lịch sử đã có cả hai lượt theo contract của backend. |
| P5 | Xóa C1 và dựng client/repository mới. | C1 rỗng, C2 không bị xóa. |
| P6 | Đóng/restart B nhiều lần không xóa data. | Các message không tự nhân đôi chỉ vì app boot. |
| P7 | Message chứa tiếng Việt/Unicode/JSON. | Nội dung round-trip, không bị lỗi encoding. |
| P8 | Một message dài, metadata hợp lệ. | Không bị cắt âm thầm ngoài contract/window. |
| P9 | Tool calls/responses (nếu API hỗ trợ). | Phù hợp contract từng repository, không khẳng định loại unsupported được lưu. |
| P10 | Concurrency/retry. | Không tạo trùng lượt trái chính sách; kiểm tra version/transaction. |
| P11 | TTL/session expiry theo backend. | Được xóa/hết hạn theo chính sách **sau khi đủ thời gian**, không phụ thuộc sleep cứng. |
| P12 | RAG/semantic memory nếu có. | Metadata/ACL filter đúng; chat store và Vector Store không bị nhầm. |

**Một bài test restart đầu tiên chỉ cần P1–P3.** Các ca còn lại giúp đưa hệ thống lên production và phát hiện khác biệt giữa JDBC, NoSQL, Session Memory.

## 4. Chọn dependency và phiên bản nhất quán

Ví dụ Gradle Groovy DSL cho **Spring Boot 3.x + Spring AI 2.1.0 + Testcontainers 1.x**, với PostgreSQL:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'

    // Test Spring Boot + JUnit Jupiter.
    testImplementation 'org.springframework.boot:spring-boot-starter-test'

    // Các tên artifact bên dưới dành cho Testcontainers 1.x.
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'

    // Driver thường được starter JDBC/DB config quản lý.
    runtimeOnly 'org.postgresql:postgresql'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

**Cần import BOM tương thích** do dự án quản lý cho Spring AI, Spring Boot và Testcontainers. Những dependencies trên là **danh sách định hướng**, không thay thế dependency management của dự án thật.

Nếu dùng Testcontainers 2.x, module/database container có thể mang artifact riêng như `testcontainers-postgresql` và import class chuyển sang package `org.testcontainers.postgresql`. Kiểm tra tài liệu Testcontainers của major version đang dùng, tránh vừa dùng `org.testcontainers.containers.PostgreSQLContainer` vừa nâng thư viện sang nhánh không còn class đó.

### NoSQL MongoDB

Dành cho nhánh MongoDB:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-mongodb'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:mongodb'
}
```

Những artifact Testcontainers ở đây cũng là **kiểu Testcontainers 1.x**. Khi dùng Redis Chat Memory, repository của Spring AI yêu cầu **Redis Stack với RedisJSON + Query Engine**, không nên chọn image Redis thường rồi giả định tất cả khả năng memory/index đều hoạt động.

### Cấu hình Docker

Testcontainers cần runtime container tương thích (Docker Engine, Docker Desktop hoặc môi trường được hỗ trợ). Trong CI:

- Xác nhận runner có quyền sử dụng container runtime; tránh kiểm thử tình cờ trỏ sang DB thật.
- Pin image/tag DB được hỗ trợ, không dùng `latest`.
- Cho phép truy cập image registry hoặc có cơ chế mirror đáng tin.
- Đặt timeout có cơ sở cho khởi động container lần đầu, không kéo dài vô hạn.
- Không lưu password thử nghiệm vào log/CI artifact nếu chúng có thể dùng trên hệ thống khác.

**Chưa chạy test được vì thiếu Docker** là vấn đề môi trường, không phải bằng chứng repository lỗi. Không nên tự đổi sang H2 rồi tuyên bố đã kiểm tra PostgreSQL thật.

## 5. Spring Boot + Testcontainers: hai phương pháp kết nối

Spring Boot có hai cách phổ biến để cấp thông tin kết nối database.

### Cách A — @DynamicPropertySource

Dùng JUnit/Testcontainers static container, đăng ký URL/user/password động:

```java
@Testcontainers
@SpringBootTest
class JdbcMemoryIT {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
        props.add(
            "spring.ai.chat.memory.repository.jdbc.initialize-schema",
            () -> "always");
    }

    @Autowired
    ChatMemory memory;

    @Test
    void writesAndReads() {
        String id = "test-" + UUID.randomUUID();
        memory.add(id, new UserMessage("Tôi học Spring AI."));
        assertEquals("Tôi học Spring AI.",
                memory.get(id).get(0).getText());
    }
}
```

Các import đã được lược ở ví dụ ngắn; xem ví dụ có đầy đủ imports cho bài **restart** trong mục tiếp theo. `@DynamicPropertySource` cấp properties trong giai đoạn Spring dựng `ApplicationContext`; đó là **tích hợp một context**, chưa chứng minh việc đóng và dựng một context khác.

### Cách B — @ServiceConnection

Với Spring Boot có `spring-boot-testcontainers`, có thể dùng:

```java
@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
```

`@ServiceConnection` cung cấp `JdbcConnectionDetails` từ container cho Spring Boot, bớt phải viết `@DynamicPropertySource`. Ví dụ này cần:

```groovy
testImplementation 'org.springframework.boot:spring-boot-testcontainers'
```

Khi dùng custom image hoặc `GenericContainer`, đôi khi cần `@ServiceConnection(name = "...")` để Spring biết loại dịch vụ. **Spring Boot ưu tiên connection details hơn properties kết nối**; không nên trộn hai cơ chế rồi cho rằng `spring.datasource.url` nhất định đang thắng.

Cả hai cách vẫn cần test **khởi động lại context** nếu bài toán là persistence qua restart.

## 6. Bài test đầy đủ: PostgreSQL sống qua hai ApplicationContext

Ví dụ dưới đây là cốt lõi của bài. Nó cố ý dùng **JUnit 5 + Testcontainers 1.x + Spring Boot 3.x**, và **không gọi LLM**. Spring Boot tự tạo `ChatMemory`/`JdbcChatMemoryRepository` dựa trên JDBC starter. Trong cả hai lần boot, cùng một PostgreSQL container vẫn chạy.

```java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class JdbcMemoryRestartIT {

    // STATIC: sống qua hai lần đóng/mở Spring ApplicationContext.
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("memory_test")
                    .withUsername("test_user")
                    .withPassword("test_password");

    // Test configuration tối thiểu, không quét thêm business beans thật.
    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class MemoryApp {
    }

    private ConfigurableApplicationContext startApp(String initSchemaMode) {
        return new SpringApplicationBuilder(MemoryApp.class)
                .web(WebApplicationType.NONE)
                .properties(Map.of(
                        "spring.datasource.url", POSTGRES.getJdbcUrl(),
                        "spring.datasource.username", POSTGRES.getUsername(),
                        "spring.datasource.password", POSTGRES.getPassword(),
                        "spring.ai.chat.memory.repository.jdbc.initialize-schema",
                        initSchemaMode))
                .run();
    }

    @Test
    void persistedMessagesRemainAfterApplicationRestart() {
        String conversationId = "restart-" + UUID.randomUUID();

        // APPLICATION INSTANCE #1: khởi tạo schema và ghi dữ liệu.
        try (ConfigurableApplicationContext first = startApp("always")) {
            ChatMemory memory = first.getBean(ChatMemory.class);

            memory.add(conversationId, List.of(
                    new UserMessage("Tôi chọn PostgreSQL."),
                    new AssistantMessage("Đã ghi nhận PostgreSQL.")));

            List<Message> before = memory.get(conversationId);
            assertEquals(2, before.size());
            assertEquals(MessageType.USER,
                    before.get(0).getMessageType());
            assertEquals(MessageType.ASSISTANT,
                    before.get(1).getMessageType());
        } // Đóng context, DataSource, repository bean của app #1.

        // PostgreSQL CONTAINER vẫn đang chạy.
        assertTrue(POSTGRES.isRunning());

        // APPLICATION INSTANCE #2: không khởi tạo lại schema.
        try (ConfigurableApplicationContext second = startApp("never")) {
            ChatMemory memory = second.getBean(ChatMemory.class);

            List<Message> after = memory.get(conversationId);
            assertEquals(2, after.size());

            assertEquals("Tôi chọn PostgreSQL.",
                    after.get(0).getText());
            assertEquals("Đã ghi nhận PostgreSQL.",
                    after.get(1).getText());

            // Phân vùng theo conversation ID.
            assertTrue(memory.get(
                    "other-" + UUID.randomUUID()).isEmpty());

            // Có thể tiếp tục từ app #2 bằng một message mới.
            memory.add(conversationId, new UserMessage(
                    "Hãy giải thích JDBC Memory."));

            assertEquals(3, memory.get(conversationId).size());
        }
    }
}
```

### Giải thích từng dòng quan trọng

- `@Testcontainers` và `@Container`: JUnit quản lý vòng đời một Testcontainer **cho cả test class**. Vì field là `static`, container vẫn chạy khi test method đang mở/đóng nhiều context.
- `MemoryApp`: cấu hình Boot nhỏ, tập trung vào auto-config JDBC Chat Memory thay vì chạy toàn bộ ứng dụng thật. Nếu project có nhiều datasource hoặc bean trùng, điều chỉnh test configuration đúng production wiring.
- `POSTGRES.getJdbcUrl()`: URL với cổng được Testcontainers ánh xạ động. **Không hardcode `localhost:5432`**.
- `startApp("always")` lần đầu: cho auto-config tạo schema `SPRING_AI_CHAT_MEMORY` trên PostgreSQL trống.
- `first.close()` trong try-with-resources: toàn bộ context A và các bean do nó sở hữu được đóng.
- `POSTGRES.isRunning()`: xác nhận DB vẫn sống sau khi đóng context A.
- `startApp("never")` lần hai: dùng **cùng database**, không chạy lại thao tác tạo schema; đây là điều quan trọng để tránh phép thử bị tác động bởi initialization.
- `getBean(ChatMemory.class)` ở B: instance mới đọc lại dữ liệu thông qua repository JDBC; đó là bằng chứng persistence, không phải cache từ A.
- `message role + text + count`: kiểm tra chính xác dữ liệu lưu, không nhờ model đoán.

### Các giả định cần kiểm tra khi áp vào dự án thật

1. Classpath có `spring-ai-starter-model-chat-memory-repository-jdbc` và driver PostgreSQL.
2. Không có bean `ChatMemory` khác tự khai báo (ví dụ in-memory bean) khiến auto-configuration chọn sai repository.
3. Spring AI/Boot version tương thích, schema script có thể khởi tạo thành công trên PostgreSQL sạch.
4. Test không tự bật Flyway/Liquibase tạo cùng bảng với initializer, hoặc nếu dùng migration, phải đổi chế độ schema và quy trình cho phù hợp.
5. Test chạy tuần tự theo conversation; không có test khác xóa toàn bộ database cùng lúc.
6. Mặc định `MessageWindowChatMemory` giữ tối đa 20 message; ba message trong ví dụ không bị window eviction.

Nếu test đã được đưa vào ứng dụng có nhiều auto-config, có thể cần giới hạn component scan/định nghĩa test-specific properties để ngăn model bean đòi API key. Mục tiêu là **kiểm chứng JDBC persistence không cần gọi LLM thật**.

## 7. Schema initialization: không trộn chế độ phát triển và production

Spring AI JDBC Chat Memory có property:

```properties
spring.ai.chat.memory.repository.jdbc.initialize-schema=embedded
```

Các giá trị chính:

| Giá trị | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| `embedded` (mặc định) | Chỉ khởi tạo schema trên embedded database được nhận diện. | H2/HSQL trong test, không tự tạo PostgreSQL thông thường. |
| `always` | Chạy script tạo schema lúc startup. | Testcontainer **mới, trống** hoặc development có kiểm soát. |
| `never` | Không để Spring AI chạy script khởi tạo. | Khi schema do Flyway/Liquibase hoặc migration bên ngoài quản lý. |

**Production:** ưu tiên migration versioned và `initialize-schema=never`. Không lấy cấu hình `always` trong lab rồi mặc định dùng cho môi trường thật, đặc biệt khi script thay đổi schema qua các phiên bản. Một số migration có thể fail nếu bảng đã tồn tại hoặc thiếu column mới.

Spring AI 2.0 đã thêm cột **`sequence_id`** vào `SPRING_AI_CHAT_MEMORY` để đảm bảo thứ tự message JDBC; nếu database được tạo từ phiên bản cũ, phải chạy migration tương ứng. Một bài restart test chỉ trên DB mới trống **không** phát hiện được vấn đề nâng cấp từ schema cũ.

### Test migration độc lập

Có thể dùng thêm một phép thử:

1. Khởi tạo container PostgreSQL với schema ở phiên bản cũ do fixture/migration phiên bản cũ tạo.
2. Ghi dữ liệu hợp lệ theo schema cũ.
3. Chạy migration nâng cấp, **không** xóa bảng hoặc dữ liệu.
4. Khởi động app dùng Spring AI mới với `initialize-schema=never`.
5. Đọc lại các message cũ, kiểm tra thứ tự theo `sequence_id` sau migration.
6. Thêm message mới và xác minh cũ/mới cùng đọc được.
7. Khởi động lại thêm một lần để đảm bảo migration không nhân đôi hoặc xóa data.

Đây là **migration test** khác với restart test trên schema mới. Đặt chúng thành hai nhóm để dễ phân biệt nguyên nhân failure.

## 8. Phân biệt repository trực tiếp và MessageWindowChatMemory

Một bài test dùng `ChatMemory` có thể chịu ảnh hưởng của **window policy**, không phản ánh toàn bộ những gì từng được ghi vào `ChatMemoryRepository`.

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(jdbcRepository)
        .maxMessages(4)
        .build();
```

Nếu thêm sáu message, `memory.get(id)` sẽ chỉ trả cửa sổ sau eviction. Spring AI 2.0+ còn căn điểm cắt theo **ranh giới lượt `UserMessage`**, nên số message thực nhận có thể **ít hơn bốn**.

Các loại test nên tách:

- **Repository contract:** `saveAll/findByConversationId/deleteByConversationId` lưu/trả dữ liệu chính xác và riêng tư.
- **Window contract:** `MessageWindowChatMemory.add/get` áp chính sách giữ message, role và ranh giới lượt.
- **Advisor integration:** `MessageChatMemoryAdvisor` đọc history đưa vào prompt và ghi user/assistant đúng vòng đời.
- **Restart contract:** Bean/repository mới đọc được phần **được phép còn tồn tại** theo chính sách của hệ thống.

Không khẳng định “sau restart mất message cũ = lỗi JDBC” nếu trước restart chính `MessageWindowChatMemory` đã loại message khỏi cửa sổ.

### Những thứ cần kiểm tra khi đọc message

| Trường | Vì sao? |
| --- | --- |
| `MessageType.USER`, `ASSISTANT`, `SYSTEM` | Vai trò không bị đổi khi serialize. |
| `Message.getText()` | Nội dung tiếng Việt/Unicode vẫn nguyên. |
| Thứ tự message | Lịch sử đưa tới LLM phải có thứ tự hợp lệ. |
| Metadata (khi backend hỗ trợ) | Không bị mất timestamp hoặc thuộc tính cần thiết. |
| Số message | Không mất hoặc thêm trùng ngoài policy. |
| `conversationId` / access control | Người dùng khác không đọc được history chỉ vì đoán ID. |
| Tool call/response | Phải phù hợp **khả năng chính thức của repository**. |

## 9. Không khẳng định tool messages được lưu nếu repository không hỗ trợ

Một khác biệt dễ bỏ sót khi xây integration test:

| Repository | Hỗ trợ message text USER/ASSISTANT | Tool call/ToolResponseMessage | Thứ tự |
| --- | --- | --- | --- |
| `JdbcChatMemoryRepository` (ChatMemory cũ) | Có. | **Không**: assistant có tool calls và tool responses bị lọc khỏi save. | `sequence_id` tăng theo vị trí. |
| `MongoChatMemoryRepository` | Có. | **Không** theo docs 2.1; bị lọc. | Theo timestamp. |
| `CassandraChatMemoryRepository` | Có. | **Không** theo docs 2.1; bị lọc. | Theo timestamp. |
| `Neo4jChatMemoryRepository` | Có. | Kiểm tra theo version, không suy từ JDBC/Mongo. | Theo message index. |
| `RedisChatMemoryRepository` | Có. | Kiểm tra theo version/schema và modules Redis Stack. | Theo timestamp. |
| `JdbcSessionRepository` (Session Memory 2.1) | Có. | **Có**, lưu message parts/tool calls/results trong event log. | Theo sequence DB, giữ cấu trúc event. |

**Không viết một test luôn kỳ vọng `ToolResponseMessage` round-trip qua JDBC ChatMemory cũ** rồi gọi đó là bug nếu docs đã nêu rõ loại message này không được hỗ trợ. Với agent có tool calling, nên test riêng **Session Memory/JdbcSessionRepository** để bảo toàn các loại message quan trọng.

Điều này cũng ảnh hưởng test restart: một conversation trước restart có tool messages có thể đọc lại khác với transcript bạn dự đoán nếu adapter cố tình lọc chúng. Test phải phản ánh **contract phiên bản đang dùng**.

## 10. Biến thể NoSQL: MongoDB container và hai đời repository

Để thử NoSQL mà không cần MongoDB cài sẵn, dùng `MongoDBContainer`. Ví dụ dưới tập trung vào **hai MongoClient/MongoTemplate/repository khác nhau nhưng cùng MongoDB container**, qua đó chứng minh persistence ở tầng adapter. Đây là *repository/client restart test*; nếu cần chứng minh **toàn bộ Spring Boot restart**, áp cùng mô hình hai `ApplicationContext` như PostgreSQL, nhưng cấu hình Mongo datasource đúng major Spring Boot.

```java
import java.util.List;
import java.util.UUID;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.mongo.MongoChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class MongoMemoryReconnectIT {

    @Container
    static final MongoDBContainer MONGO =
            new MongoDBContainer("mongo:7.0");

    @Test
    void newRepositoryCanReadOldMessages() {
        String id = "mongo-" + UUID.randomUUID();
        String database = "memory_test";

        // Repository A: ghi vào MongoDB thật trong container.
        try (MongoClient firstClient =
                     MongoClients.create(MONGO.getReplicaSetUrl())) {

            MongoTemplate firstTemplate =
                    new MongoTemplate(firstClient, database);

            ChatMemory firstMemory = MessageWindowChatMemory.builder()
                    .chatMemoryRepository(
                            MongoChatMemoryRepository.builder()
                                    .mongoTemplate(firstTemplate)
                                    .build())
                    .maxMessages(20)
                    .build();

            firstMemory.add(id, new UserMessage(
                    "Tôi chọn MongoDB để lưu ký ức."));
            assertEquals(1, firstMemory.get(id).size());
        } // Đóng client A, dữ liệu vẫn ở MongoDB container.

        // Repository B: object/client mới; không dùng RAM từ lần đầu.
        try (MongoClient secondClient =
                     MongoClients.create(MONGO.getReplicaSetUrl())) {

            MongoTemplate secondTemplate =
                    new MongoTemplate(secondClient, database);

            ChatMemory secondMemory = MessageWindowChatMemory.builder()
                    .chatMemoryRepository(
                            MongoChatMemoryRepository.builder()
                                    .mongoTemplate(secondTemplate)
                                    .build())
                    .maxMessages(20)
                    .build();

            List<Message> persisted = secondMemory.get(id);

            assertEquals(1, persisted.size());
            assertEquals(MessageType.USER,
                    persisted.get(0).getMessageType());
            assertEquals("Tôi chọn MongoDB để lưu ký ức.",
                    persisted.get(0).getText());
        }
    }
}
```

**Lưu ý package:** Spring AI 2.1 đặt lớp này trong `org.springframework.ai.chat.memory.repository.mongo`, còn tên artifact Maven là `spring-ai-starter-model-chat-memory-repository-mongodb`. Nếu nâng Spring AI, hãy kiểm tra Javadoc/import theo chính BOM đã chốt, không tự đoán package từ tên artifact. Builder `MongoChatMemoryRepository.builder().mongoTemplate(...).build()` là API được tài liệu mô tả.

**Tại sao đây chưa phải test restart Spring Boot?** Ta chỉ tái tạo `MongoClient`/`MongoTemplate`/`ChatMemory`. Đối với kiểm thử **ứng dụng khởi động lại hoàn chỉnh**, cần thay cả `ApplicationContext`/auto-configuration. Tuy nhiên ví dụ đã chứng minh điểm quan trọng ở repository: **client mới vẫn thấy dữ liệu cùng DB**.

### MongoDB ordering cần test khôn ngoan

Spring AI Mongo repository trả messages theo **timestamp tăng dần**. Nếu hai message có cùng timestamp độ chính xác của backend, một phép assert thứ tự tuyệt đối trong tình huống ghi sát nhau có thể nhạy với tie-breaker. Đừng chỉ dựa vào `Thread.sleep(1)` để “đảm bảo thứ tự”; hãy kiểm tra thực tế field và cơ chế sắp xếp/version của adapter. Nếu nghiệp vụ cần total order chắc chắn, cân nhắc Session Memory JDBC với sequence DB hoặc thiết kế chỉ số thứ tự riêng.

## 11. Nếu NoSQL là Redis, cần Redis Stack chứ không chỉ Redis

Spring AI `RedisChatMemoryRepository` dựa trên **Redis Stack** (Redis Query Engine + RedisJSON), lưu message ở dạng JSON và có search index. Dùng image Redis `redis:7` thông thường có thể khởi động thành công nhưng không đáp ứng các câu lệnh module cần thiết.

Trong Testcontainers:

```java
// Testcontainers 1.x — ví dụ tạo Redis Stack container.
GenericContainer<?> redisStack = new GenericContainer<>(
        DockerImageName.parse("redis/redis-stack-server:7.2.0-v18"))
        .withExposedPorts(6379);

// redisStack.start();
// String host = redisStack.getHost();
// int port = redisStack.getMappedPort(6379);
```

**Tag image chỉ là ví dụ**, cần pin một tag còn tồn tại và phù hợp môi trường, xác nhận module `JSON` và `FT.SEARCH` trên image thử nghiệm. Không thay image Docker `redis/redis-stack-server` bằng image Redis vanilla rồi kết luận adapter memory lỗi.

Nếu dùng `@DynamicPropertySource`, map host/port vào các property của repository:

```properties
spring.ai.chat.memory.repository.redis.host=...
spring.ai.chat.memory.repository.redis.port=...
spring.ai.chat.memory.repository.redis.initialize-schema=true
spring.ai.chat.memory.repository.redis.key-prefix=test-memory:
spring.ai.chat.memory.repository.redis.index-name=test-memory-index
spring.ai.chat.memory.repository.redis.time-to-live=24h
```

Khi chứng minh restart, phải dùng **cùng Redis Stack container**, cùng key prefix và index, không vô tình thay tên index giữa hai lần. Ngoài ra, Redis persistence qua **Redis process/container restart** còn tùy cấu hình AOF/RDB/volume; đó là một bài khác với restart Java app.

## 12. Test khởi động lại thật khác @DirtiesContext như thế nào?

`@DirtiesContext` hữu ích khi cần reset Spring test context, nhưng không phải công tắc “giữ DB, khởi động lại app và xác minh”. Hai rủi ro lớn:

1. **Cache ApplicationContext:** Spring TestContext có thể cache context theo cấu hình để tái sử dụng giữa test classes. Nếu một class dùng static `@Container` rồi Testcontainers tắt nó sau class, cached context có thể trỏ vào container **đã dừng** ở class khác.
2. **Reset database không đúng lúc:** SQL test hooks, `@Sql`, `deleteAll`, `Flyway.clean` hoặc initializer có thể xóa dữ liệu giữa hai context, khiến test thất bại sai nguyên nhân.

Spring Boot docs khuyến nghị cân nhắc khai báo container dưới dạng **Spring bean với `@ImportTestcontainers`/`@ServiceConnection`** khi cần lifecycle của container đi cùng cached context. Với bài restart minh họa, ta cố ý không dựa vào cache: **một test method sở hữu cả hai context trong khi static container vẫn chạy**.

### Không lạm dụng singleton container reuse

Testcontainers có cơ chế `withReuse(true)` mang tính **experimental**, không khuyến nghị cho CI vì container sống ngoài vòng test và khó cách ly/cleanup. Không cần bật tính năng này để thực hiện bài học. Một static container sống suốt class đã đủ để kiểm tra hai đời `ApplicationContext`.

Trong CI có nhiều test chạy song song, JUnit Testcontainers extension cũng có những giới hạn khi điều phối parallel execution. Tránh chia sẻ một database mutable cho các test thực thi đồng thời mà không có schema/database namespace riêng.

## 13. Kiểm thử quyền riêng tư: conversation ID không phải credential

Một request chỉ nên đọc memory mà user hiện tại **được phép truy cập**. `ChatMemory.get(conversationId)` là truy xuất theo khóa; Spring AI **không tự kiểm tra người đang gọi có sở hữu ID đó không**.

Một integration test phải có hai tầng:

1. **Storage isolation:** `get(C1)` không trả message của C2.
2. **Authorization isolation:** service phải **từ chối user A hỏi C2** nếu C2 thuộc user B, dù biết chính xác UUID.

Ví dụ pseudocode service test:

```java
// API ứng dụng tự định nghĩa, không phải Spring AI sẵn có.
String cA = conversationRegistry.createFor("tenant-A", "alice");
String cB = conversationRegistry.createFor("tenant-B", "bob");

memory.add(cA, new UserMessage("Alice học Java 21."));
memory.add(cB, new UserMessage("Bob học Python."));

assertEquals("Alice học Java 21.", memory.get(cA).get(0).getText());
assertEquals("Bob học Python.", memory.get(cB).get(0).getText());

// Test Authorization: biết ID không cho phép đọc.
assertThrows(AccessDeniedException.class,
        () -> conversationService.getAuthorizedHistory(
                authenticatedAlice, cB));
```

`conversationRegistry`, `conversationService` và `authenticatedAlice` là fixtures của ứng dụng. Đoạn này **không có nghĩa** lớp `ChatMemory` tự thực hiện kiểm tra quyền; đó chính là điều phải viết trong service/repository layer.

Đọc lại từ ứng dụng B sau restart cũng cần đi qua service xác thực, không chỉ gọi repository trực tiếp ở API sản xuất. Test repository riêng có thể gọi `get` để xác nhận lưu bền; test HTTP phải xác nhận ACL.

## 14. Test thứ tự message, Unicode và metadata

Các dữ liệu thử nên bao gồm:

```text
C1:
  USER      "Tôi học Spring AI bằng tiếng Việt 🇻🇳."
  ASSISTANT "Ví dụ: MessageWindowChatMemory."
  USER      "Vậy dùng JDBC hay MongoDB?"
  ASSISTANT "JDBC thích hợp khi đã có cơ sở dữ liệu quan hệ."

C2:
  USER      "Đây là một conversation khác."
```

Kiểm tra:

- Không mất Unicode/emoji khi serialize/deserialize.
- Message role không đổi.
- Thứ tự **theo contract backend**; JDBC dùng `sequence_id`, MongoDB/Cassandra/Redis dựa trên timestamp, Neo4j dùng index.
- Metadata được lưu đúng các trường mà adapter tuyên bố hỗ trợ, không mặc định giữ mọi object Java tùy ý.
- `SystemMessage` có chính sách riêng; một số memory window giữ SystemMessage khác các message còn lại.
- Với tool calls/media, không tự kỳ vọng round-trip nếu adapter lọc hoặc không hỗ trợ.

**Đừng viết assertion dựa vào timestamp tuyệt đối của máy test.** Container có clock riêng, timezone và độ chính xác lưu trữ khác. Nếu dùng `Instant`, kiểm tra kiểu và khoảng thời gian hợp lý, không yêu cầu so khớp từng nanosecond khi backend chỉ giữ millisecond.

### Cấu trúc assert rõ ràng

```java
List<Message> messages = memory.get(id);

assertEquals(4, messages.size());
assertEquals(List.of(
        MessageType.USER,
        MessageType.ASSISTANT,
        MessageType.USER,
        MessageType.ASSISTANT),
        messages.stream()
                .map(Message::getMessageType)
                .toList());
```

Chỉ dùng assertion này với backend có thứ tự xác định và dữ liệu test đã chuẩn bị phù hợp; với một Mongo test ghi trong cùng timestamp, có thể cần kiểm tra từng content/type hoặc thứ tự dựa trên contract đã quan sát, thay vì tạo sleep để tránh race tình cờ.

## 15. Kiểm thử xóa dữ liệu và đảm bảo không hồi sinh sau restart

Yêu cầu “xóa hội thoại” là một phần của quyền riêng tư, không chỉ thao tác kỹ thuật. Với Chat Memory cũ:

```java
memory.clear(conversationId);

assertTrue(memory.get(conversationId).isEmpty());
```

Sau đó **đóng context/repository, tạo instance mới** và gọi `get(id)` lần nữa. Nếu dữ liệu xuất hiện lại, có thể do:

- Chưa commit delete trên backend.
- Một stream hoặc request cũ ghi `AssistantMessage` muộn sau khi đã xóa.
- Test đọc nhầm key prefix/database/collection.
- Cache giữ bản cũ hoặc index eventual consistency.
- Một nguồn memory khác (semantic `VectorStore` hoặc history nghiệp vụ) vẫn chứa dữ liệu.

`ChatMemory.clear(id)` **không đồng nghĩa** xóa Session event log, RAG corpus, Vector Store semantic memory, backup hoặc log. Mỗi kho có policy erasure riêng; test phải xác định kho nào là **source of truth** và nguồn nào cần đồng bộ xóa.

### Kiểm tra không xóa nhầm

Luôn giữ ít nhất hai conversation C1/C2:

1. Ghi U/A cho cả C1 và C2.
2. Xóa C1.
3. Đọc lại C1 rỗng.
4. Đọc lại C2 vẫn đầy đủ.
5. Restart app, kiểm tra lại cả hai.
6. Không dùng lệnh xóa toàn collection/database làm cách thực hiện `clear(C1)`.

## 16. Kiểm thử TTL/retention: tránh phụ thuộc sleep cố định

MongoDB và Redis có TTL; Cassandra cũng hỗ trợ TTL theo cấu hình repository. Nhưng **TTL không đồng nghĩa với thời điểm hàng bị xóa ngay tức thì**.

| Backend | Cơ chế | Điểm đặc biệt cho test |
| --- | --- | --- |
| MongoDB | TTL index và background sweeper. | Không assert biến mất chính xác ở giây hết hạn; TTL monitor có lịch riêng. |
| Redis Stack | Key expiration theo TTL. | Kiểm tra thời hạn và policy gia hạn, index cập nhật; dùng polling giới hạn. |
| Cassandra | TTL theo bản ghi/cell theo schema. | Độ trễ compaction, đồng hồ và consistency level ảnh hưởng quan sát. |
| JDBC Chat Memory | Không có một TTL chung cho mọi dialect theo docs. | Nếu có cleanup job của ứng dụng, test chính job/policy đó. |
| Session Memory | Session TTL/expiry và cleanup. | Test `SessionService`/repository theo contract, không nhầm compaction với delete. |

Dùng Awaitility hoặc polling có timeout:

```java
// Pseudocode cho test TTL; verify điều kiện theo backend.
// Không áp cứng 2 giây cho Mongo TTL monitor.
await()
        .atMost(Duration.ofMinutes(3))
        .pollInterval(Duration.ofSeconds(2))
        .until(() -> repository.findByConversationId(id).isEmpty());
```

Các API `await()` của Awaitility cần dependency test. Đây là **pseudocode minh họa**, không phải SLA mặc định của backend. Với Mongo, phải cấu hình TTL index đúng và tránh dùng một collection chung bị thay TTL bởi test khác.

Ngoài việc chờ sau hạn, hãy kiểm tra **không biến mất trước hạn** (với biên hợp lý) và xem hệ thống có tự gia hạn TTL khi thêm message không. Với yêu cầu pháp lý, TTL chỉ là một phần; backup/replica/index/cache phải có policy riêng.

## 17. Tính nhất quán và các cuộc hội thoại đồng thời

Một test tuần tự dễ pass nhưng production có nhiều request song song:

```text
Request A: read C → [U1, A1]
Request B: read C → [U1, A1]
Request A: append U2, A2
Request B: append U3, A3
```

Nếu repository dùng read–modify–save mà không có concurrency control, một lượt có thể bị ghi đè. **Testcontainers không tự giải quyết race condition**, nó chỉ cho phép tái hiện trên DB thật.

Mẫu test suy nghĩ:

```java
// Pseudocode: cần ExecutorService, CountDownLatch
// và teardown đúng. Không dùng test song song mù quáng.
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch fire = new CountDownLatch(1);

// Hai worker chuẩn bị cùng conversation C, rồi đồng thời add.
Future<?> left = pool.submit(() -> {
    ready.countDown();
    fire.await();
    memory.add(id, new UserMessage("Từ request A"));
    return null;
});
Future<?> right = pool.submit(() -> {
    ready.countDown();
    fire.await();
    memory.add(id, new UserMessage("Từ request B"));
    return null;
});

assertTrue(ready.await(10, TimeUnit.SECONDS));
fire.countDown();

left.get();
right.get();

List<Message> stored = memory.get(id);
// Đánh giá theo contract/concurrency policy của repository.
// Không mặc nhiên cho rằng thứ tự A/B là xác định.
```

Đoạn trên là **pseudocode kiểm thử concurrent behavior**, cần import/exception handling/`pool.shutdown()` trước khi sử dụng thật. Một test pass một lần chưa chứng minh an toàn race; cần lặp nhiều iteration, run dưới tải và xem transaction version/lock behavior.

Với **Session Memory 2.1**, JDBC session repository có `event_version` và optimistic concurrency cho `appendEvents`/compaction; tự thiết kế SessionRepository phải đáp ứng contract đó. Tuy nhiên, tài liệu Session Memory vẫn lưu ý **mỗi session nên có một ChatClient call đang chạy tại một thời điểm** để không đan xen tool events. Version check của repository không thay thế điều phối nghiệp vụ mọi lời gọi.

## 18. Lỗi lưu giữa chừng, retry và mô hình “đã gửi” khác “đã lưu”

Khi gọi `ChatClient.stream()` với `MessageChatMemoryAdvisor`:

- `UserMessage` có thể được lưu **trước** khi model sinh nội dung.
- Assistant thường được tổng hợp và lưu **khi luồng phản hồi hoàn tất**.
- Browser có thể thấy chunk text nhưng repository chưa có `AssistantMessage`.
- Nếu stream lỗi/hủy, memory có thể chỉ có user hoặc trạng thái khác theo Advisor/version.
- Nếu user retry, có thể ghi user/assistant trùng nếu không có request ID/idempotency.

Do đó cần test hai kết quả độc lập:

| Kịch bản | UI/subscriber | Kiểm tra memory |
| --- | --- | --- |
| Model trả bình thường | Có đủ nội dung. | Readback đúng U/A và status persisted. |
| Model lỗi sau 2 chunk | UI thấy partial. | Đọc repo xác định U/A nào thực sự đã ghi. |
| Browser cancel | Chỉ thấy một phần hoặc không thấy. | Không suy từ UI; kiểm tra repository/terminal signal. |
| Repository fail khi save | Có thể UI đã thấy response. | Bắt lỗi lưu, không báo persisted giả. |
| Retry cùng requestId | Có thể chạy lại hoặc replay. | Không có side effect/duplicates ngoài policy. |

**Không dùng `doFinally` để tự ghi tất cả delta thành assistant hoàn chỉnh.** Khi có memory Advisor, làm vậy có thể ghi trùng; khi stream bị cancel, phần đã phát không nhất thiết là câu trả lời hợp lệ để đưa vào prompt lượt sau.

### Cách kiểm tra thực chất

Trong integration test dùng fake ChatModel/Flux có thể chủ động phát `onNext`, `onError`, `cancel`. Sau khi tín hiệu kết thúc và tác vụ ghi đã được xử lý theo contract, đọc repository từ **một instance khác**. Không dùng buffer UI làm source of truth của persistence.

## 19. Kiểm thử Advisor mà không cần API key LLM

Một bài test persistence đầu tiên **không cần gọi model**. Khi cần kiểm tra `MessageChatMemoryAdvisor` thực sự đưa history vào prompt, dùng **fake ChatModel hoặc mock**:

```java
// Pseudocode minh họa: fakeChatModel ghi lại Prompt và
// trả ChatResponse cố định, không cần kết nối provider thật.
ChatClient client = ChatClient.builder(fakeChatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Nhắc lại database tôi đã chọn.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedConversationId))
        .call()
        .content();

assertTrue(fakeChatModel.lastPrompt()
        .getInstructions().stream()
        .anyMatch(message -> message.getText()
                .contains("Tôi chọn PostgreSQL.")));
```

`fakeChatModel` là test double **do bài test tự triển khai**, không phải một Spring AI class có `lastPrompt()` mặc định. Trong test thật, dùng `Mockito`/test model tùy version để capture prompt và stub `ChatResponse`.

**Tách được hai vấn đề:**

- `repository.get(id)` sau restart xác nhận **persistence**.
- Capture prompt kiểm tra Advisor đã đọc history và đưa **đúng** message vào lời gọi model.

Một bài test hỏi thật provider rồi thấy trả lời “PostgreSQL” có thể pass do suy đoán, mạng, cache hoặc model version; không nên xem đó là bằng chứng persistence duy nhất.

## 20. Session Memory 2.1: kiểm thử JDBC event log sau restart

Từ Spring AI 2.1, hướng mới là Session Memory, dùng:

- `SessionService` / `SessionRepository`.
- `JdbcSessionRepository` cho PostgreSQL, MySQL/MariaDB, SQL Server và H2.
- `SessionAdvisors` gắn với `ChatClient`.
- Event log append-only và active view được quản lý bằng filter/compaction.

Dependency:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-session-jdbc'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    runtimeOnly 'org.postgresql:postgresql'
}
```

**Không đồng thời giả định JDBC ChatMemory và JDBC Session dùng chung bảng.** Chúng **không** dùng cùng schema. Chuyển đổi sang Session Memory cần workflow/migration dữ liệu riêng, không phải chỉ đổi import.

### Các bảng Session JDBC cần hiểu

| Bảng | Chức năng |
| --- | --- |
| `AI_SESSION` | ID, metadata, expiry và `event_version`. |
| `AI_SESSION_INDEX` | Các thuộc tính session được index để tìm theo metadata. |
| `AI_SESSION_EVENT` | Các event được lưu theo `seq` do DB cấp; gồm message/event types. |

Một compaction của Session Memory **thêm boundary event**, không xóa event gốc. Do đó sau restart cần kiểm tra cả:

1. **`sessionService.getMessages(id)`** — toàn bộ message trong event log.
2. **`sessionService.getActiveMessages(id)`** — active view cho prompt theo compaction/window.
3. Thứ tự event/tool calls/results và tính hợp lệ khi replay.
4. Session TTL/expiry và quyền chủ sở hữu.
5. Optimistic concurrency của event log nếu có nhiều writer.

### Thiết kế restart test Session Memory

Dùng lại harness PostgreSQL hai context (đổi starter và property):

```java
// Lần boot đầu:
var first = startSessionApp(
        "spring.ai.session.repository.jdbc.initialize-schema=always");
SessionService s1 = first.getBean(SessionService.class);

// Cấp session ID duy nhất, tạo session theo SessionService API
// (CreateSessionRequest / findOrCreate) rồi append message.
// Có thể dùng fake ChatClient + SessionAdvisors để tạo event.
// Sau đó đóng first, KHÔNG dừng PostgreSQL container.

// Lần boot thứ hai:
var second = startSessionApp(
        "spring.ai.session.repository.jdbc.initialize-schema=never");
SessionService s2 = second.getBean(SessionService.class);

// Assertion phải đọc getMessages(id) và getActiveMessages(id),
// không chỉ xem kết quả model.
```

Đây là **pseudocode chỉ dẫn thay đổi harness**: `startSessionApp` là helper do bài test viết, không phải Spring AI API. `SessionService.findOrCreate` dùng `CreateSessionRequest`, không tự giả định overload nhận chuỗi ID; đối chiếu interface của version đã chốt.

### Contract tests chính thức cho custom SessionRepository

Spring AI có module `spring-ai-test` cung cấp:

```java
import org.springframework.ai.session.SessionRepository;
import org.springframework.ai.test.session.AbstractSessionRepositoryContractTests;

// Test class minh họa cho một SessionRepository do bạn tự tạo.
class CustomSessionStoreContractIT
        extends AbstractSessionRepositoryContractTests {

    @Override
    protected SessionRepository createRepository() {
        return new MySessionRepository(
                /* kết nối container test đã khởi tạo */);
    }
}
```

`MySessionRepository` không có sẵn, chỉ dùng khi bạn **tự xây adapter**. Bộ contract kiểm tra idempotent append, optimistic version, concurrent creates, filtering/window, compaction boundaries, cross-session reads và expiry. Nó không thay thế bài test hai đời `ApplicationContext` của chính ứng dụng, nhưng giúp xác định backend có thực thi đúng contract hay không.

## 21. Lưu ý về Testcontainers khi chạy trong CI

Một bài integration test đáng tin phải **có thể chạy lặp lại** mà không dựa vào trạng thái Docker cá nhân.

| Vấn đề | Cách xử lý |
| --- | --- |
| Image không tải được | Pin tag, cấu hình registry mirror/credential qua CI secret, quan sát lỗi rõ ràng. |
| Port conflict | Dùng `getMappedPort`/`getJdbcUrl`, không gán host port cố định. |
| Container startup lâu | Testcontainers wait strategy và timeout hợp lý; không dùng sleep cứng. |
| Trạng thái DB bị lẫn giữa test classes | Mỗi class/container/database/schema có isolation hoặc cleanup tường minh. |
| Spring cached context trỏ container đã stop | Quản lý lifecycle cùng Spring context hoặc không dùng cached context cho restart test. |
| JUnit chạy parallel | Tránh shared mutable store; Testcontainers JUnit extension không bảo đảm mọi mẫu parallel. |
| Thiếu Docker | Mark integration test bằng tag phù hợp; không đổi sang DB khác rồi báo PASS như thật. |
| CI giữ logs | Không in connection string có password, raw prompt, conversation text thật. |
| Container bị kill giữa test | Phân loại infrastructure failure và application failure; retry CI job có giới hạn. |
| `withReuse(true)` dùng trong CI | Không nên dùng experimental reusable containers cho test cách ly. |

Tùy quy mô, có thể tách các nhóm:

- `unitTest`: nhanh, không Docker.
- `integrationTest`: repository/testcontainers, không gọi LLM trả phí.
- `restartIT`: hai đời context, schema lifecycle và dữ liệu lưu bền.
- `e2eTest`: model/API thật, chỉ chạy khi có secrets, quota và môi trường được phê duyệt.

Đặt JUnit `@Tag("integration")` hoặc filter tương đương nếu pipeline của bạn hỗ trợ, nhưng không bỏ qua kết quả integration suite trong quá trình release cần xác minh persistence.

## 22. Bài thực hành tổng hợp: JDBC → restart → NoSQL

**Mục tiêu:** tự chứng minh `ChatMemory` lưu đúng message trong PostgreSQL, rồi thực hiện cùng nguyên tắc với MongoDB; cuối cùng thiết kế kiểm thử Session Memory 2.1.

### Phần A — PostgreSQL

1. Tạo dự án test riêng với JDBC Chat Memory starter và PostgreSQL Testcontainers.
2. Chạy test `JdbcMemoryRestartIT`: chỉ **một container** nhưng hai `ApplicationContext`.
3. Lưu một lượt bằng tiếng Việt, có cả USER/ASSISTANT.
4. Đóng context A, xác nhận container vẫn chạy, boot B với `initialize-schema=never`.
5. Assert đủ message, text, role, thứ tự và conversation isolation.
6. Append một message mới bằng B; đọc lại sau một vòng context mới nếu muốn tăng độ chắc chắn.
7. Xóa C1 và đọc lại sau restart; giữ C2 để test không xóa chéo.

### Phần B — MongoDB hoặc Redis Stack

1. Chọn MongoDBContainer hoặc Redis Stack image thật sự có module mà repository cần.
2. Tạo repository A và B bằng **hai client khác nhau** nhưng cùng DB instance.
3. Lưu một user message bằng A, đóng A, đọc lại bằng B.
4. Kiểm tra metadata, thứ tự theo backend và case tiếng Việt/Unicode.
5. Thử TTL theo backend; dùng Awaitility/polling, không dựa vào một khoảng sleep ngắn cố định.
6. Thử biến thể **full Spring context restart** bằng cấu hình nguồn NoSQL tương ứng; kiểm tra không đổi database/collection/index ở lần boot hai.

### Phần C — Session Memory và lỗi

1. Thay ChatMemory starter bằng `spring-ai-starter-model-session-jdbc` trong một test configuration riêng.
2. Dùng cùng PostgreSQL container, kiểm tra ba bảng `AI_SESSION`/`AI_SESSION_INDEX`/`AI_SESSION_EVENT`.
3. Tạo session, ghi event user/assistant/tool có cấu trúc phù hợp, đóng context, mở context mới.
4. Đọc `getMessages` và `getActiveMessages`, so event log với active view.
5. Thử optimistic concurrency, idempotent append và compaction bằng `AbstractSessionRepositoryContractTests` nếu tự xây repository.
6. Giả lập stream lỗi hoặc cancel: kiểm tra U/A/events thực sự đã lưu, không chỉ chunk UI.
7. Kiểm tra ACL: user A không được đọc session của user B dù biết ID.

### Bảng báo cáo thực hành

| Ca | Backend | App/client A đóng? | DB còn? | Readback ở B | Kết quả |
| --- | --- | --- | --- | --- | --- |
| JDBC ChatMemory | PostgreSQL Testcontainer | Có | Có | U/A đúng | PASS/FAIL |
| JDBC xóa rồi restart | PostgreSQL Testcontainer | Có | Có | C1 rỗng, C2 nguyên | PASS/FAIL |
| NoSQL ChatMemory | MongoDB/Redis Stack | Có | Có | Message còn | PASS/FAIL |
| TTL | MongoDB/Redis/Cassandra | Có | Có trong khoảng thử | Dữ liệu hết hạn đúng chính sách | PASS/FAIL |
| Tool messages | JDBC ChatMemory cũ | Có | Có | Có thể bị lọc theo contract | EXPECTED LIMITATION |
| Session Memory | PostgreSQL JDBC Session | Có | Có | Full log + active view đúng | PASS/FAIL |
| Concurrency | DB phù hợp | N/A | Có | Không vi phạm contract | PASS/FAIL |
| AuthZ cross-tenant | Bất kỳ | Có | Có | Không tiết lộ history | PASS/FAIL |

**Tiêu chí đạt:** bài kiểm thử thật sự đóng và dựng lại app/repository; container không đổi, dữ liệu được đọc lại từ kho bền; phân biệt đúng khả năng từng backend và không đánh tráo thành kết quả unit test.

## 23. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Test sau restart trả rỗng | Dùng in-memory repository, sai bean, đổi DB/container ở lần B. | Xác minh type bean, JDBC URL/DB name và container identity. |
| Test #2 báo “table does not exist” | PostgreSQL không init schema do mặc định `embedded`. | Với DB test mới dùng `always` một lần, hoặc migration. |
| Lần boot hai xóa/mất dữ liệu | Test setup/Flyway clean hoặc schema init sai. | Tách migration, dùng `never` sau boot đầu trong harness. |
| Test pass dù chưa có DB thật | Bean `ChatMemory` bị override bằng in-memory. | Assert bean type/repository, quan sát DB query. |
| Không đọc được message sau restart | Chưa commit, window eviction hoặc TTL. | Phân biệt repository layer/window policy/retention. |
| Thứ tự MongoDB không ổn | Timestamp tie hoặc backend sắp theo timestamp. | Kiểm tra contract, không dựa vào sleep để tạo thứ tự tổng. |
| ToolResponse biến mất | JDBC/Mongo ChatMemory cũ không hỗ trợ tool calls. | Kiểm thử Session Memory JDBC khi cần event tool đầy đủ. |
| Redis test “unknown command JSON/FT” | Dùng image Redis vanilla thay Redis Stack. | Image có RedisJSON và Query Engine, verify modules. |
| `@ServiceConnection` không cấp kết nối | Thiếu `spring-boot-testcontainers`, custom image không nhận dạng. | Bổ sung dependency/name hint, kiểm tra ConnectionDetails. |
| Context cũ dùng container đã stop | Testcontainers extension stop sau class, Spring cache context. | Căn chỉnh lifecycle/không reuse stale context. |
| Test fail khi chạy parallel | Shared DB/test fixture xóa lẫn nhau. | Unique IDs/schema, không parallel trên cùng mutable scope. |
| TTL test chập chờn | Background sweeper/index chưa áp, TTL có lag. | Polling với timeout hợp lý, kiểm tra index thực. |
| Retry tạo duplicate U/A | Hai lần subscribe, tool side effects hoặc HTTP retry. | Request ID/idempotency; test single owner ghi history. |
| Lỗi bảo mật dù UUID khó đoán | Service không kiểm tra owner của conversation. | AuthZ trước ChatClient, test từ chối cross-user. |
| CI không chạy được Docker | Runner thiếu daemon/socket/quyền. | Cấu hình hạ tầng Testcontainers, không thay bằng mock rồi gọi là integration. |
| Chuyển Session Memory đọc rỗng | ChatMemory JDBC và Session JDBC không chung bảng. | Migration dữ liệu rõ ràng, không chỉ đổi dependency. |
| Restart app xong vẫn còn memory nhưng không có câu trả lời đúng | Retrieval persist đúng nhưng Advisor/model prompt có lỗi. | Tách test repository readback và test capture prompt. |
| Application close làm dừng container | Container được quản lý như bean của context vừa đóng. | Trong restart harness, quản lý DB container **ngoài** hai context. |

## 24. Câu hỏi tự kiểm tra

1. Vì sao `InMemoryChatMemoryRepository` không đủ để chứng minh persistence qua restart?
2. Sự khác biệt giữa **restart Spring ApplicationContext** và **restart PostgreSQL container** là gì?
3. Tại sao bài test phải dùng cùng `POSTGRES.getJdbcUrl()` cho cả hai lần boot?
4. `@Container static` và `@Container` instance field khác nhau thế nào về vòng đời?
5. `@DynamicPropertySource` giải quyết vấn đề gì khi Testcontainers ánh xạ cổng động?
6. `@ServiceConnection` khác `@DynamicPropertySource` ở điểm nào, và cần thêm dependency nào?
7. Vì sao chỉ dùng `@DirtiesContext` chưa phải một bài persistence restart test đầy đủ?
8. Khi PostgreSQL không có bảng `SPRING_AI_CHAT_MEMORY`, cần xem property nào?
9. Tại sao nên dùng `initialize-schema=never` khi có Flyway/Liquibase?
10. Thay đổi schema `sequence_id` ở Spring AI 2.0 ảnh hưởng test nâng cấp ra sao?
11. `MessageWindowChatMemory.maxMessages` làm cách đọc lại khác gì so với repository raw?
12. Những trường nào phải kiểm tra ngoài text để bảo đảm một message đã round-trip?
13. Vì sao test tool calls có thể fail trên JDBC/Mongo ChatMemory cũ nhưng pass trên JDBC Session Memory?
14. Tại sao test MongoDB không nên dựa vào `Thread.sleep(1)` để tạo thứ tự ổn định?
15. Redis Chat Memory cần tính năng module nào ngoài Redis cơ bản?
16. Tại sao TTL có thể hết hạn nhưng dữ liệu chưa biến mất đúng tại giây cấu hình?
17. Hai request đồng thời cùng conversation có thể gây loại mất dữ liệu nào?
18. Bài test dùng fake ChatModel và readback repository xác minh hai điều khác nhau nào?
19. Vì sao một HTTP client biết UUID của conversation B vẫn không được đọc memory của B?
20. Testcontainers `withReuse(true)` có phù hợp làm mặc định trong CI không?
21. `SessionService.getMessages` và `getActiveMessages` khác nhau như thế nào sau compaction?
22. Ba bảng chính của `JdbcSessionRepository` là gì và lưu thông tin nào?
23. Khi nào cần dùng `AbstractSessionRepositoryContractTests`?
24. Nếu app restart thành công nhưng RAG semantic memory truy hồi sai, bạn sẽ kiểm tra kho và bộ lọc nào?
25. Sau khi xóa một conversation, tại sao cần test cả các request đang chạy và các kho khác ngoài ChatMemory?

## Tài liệu tham khảo

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): JDBC/MongoDB/Cassandra/Redis/Neo4j repositories, schema, thứ tự message, khả năng lưu loại message, TTL và hướng chuyển sang Session Memory.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view và `SessionService`.
- [Spring AI 2.1 — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): ba bảng Session JDBC, schema/migration, optimistic concurrency, idempotency và contract tests.
- [Spring AI 2.1 — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): message events, tool calls và compaction.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors` và lifecycle của từng lượt.
- [Spring AI 2.1 — Upgrading](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): lịch sử thay đổi JDBC ChatMemory và deprecation/migration.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `@DynamicPropertySource`, container bean lifecycle, context caching.
- [Testcontainers for Java — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, `@Container` static/instance và giới hạn parallel execution.
- [Testcontainers for Java — PostgreSQL JDBC](https://java.testcontainers.org/modules/databases/jdbc/): tạo database PostgreSQL trong container, JDBC URL/cổng động.
- [Testcontainers for Java — MongoDB](https://java.testcontainers.org/modules/databases/mongodb/): `MongoDBContainer`, replica set và connection URI.
- [Testcontainers for Java — Reusable Containers](https://java.testcontainers.org/features/reuse/): cơ chế reuse experimental và vì sao không dùng mặc định trong CI.
- [Spring AI — AbstractSessionRepositoryContractTests Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/session/AbstractSessionRepositoryContractTests.html): bộ hợp đồng kiểm thử repository tùy chỉnh.

