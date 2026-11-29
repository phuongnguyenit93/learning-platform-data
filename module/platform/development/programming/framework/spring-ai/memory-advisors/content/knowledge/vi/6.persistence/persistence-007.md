# Kết nối repository tùy chọn với MessageWindowChatMemory

> **Chương:** Kho lưu trữ  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Phạm vi:** Spring AI `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, các Advisor của `ChatClient` và cách kết hợp với bộ nhớ ngữ nghĩa.  
> **Phiên bản thực hành:** Spring AI **2.0.x** (ví dụ có thể dùng 2.0.3), Spring Boot **4.1.x**, Java **21** (Java 17+ đáp ứng yêu cầu tối thiểu). Từ Spring AI 2.1.x, các API chat memory truyền thống được đánh dấu deprecated để chuyển dần sang Session Memory.

## 1. Vì sao cần repository tùy chọn?

Một trợ lý học tập cần nhớ những gì học viên vừa nói để trả lời câu tiếp theo. Nhưng có hai công việc độc lập:

1. **Chọn ngữ cảnh:** giữ những thông điệp nào, giới hạn bao nhiêu message, bỏ thông điệp nào khi cửa sổ đầy.
2. **Lưu ngữ cảnh:** thông điệp nằm ở RAM, cơ sở dữ liệu hay một hệ thống lưu trữ khác; cách tìm, ghi và xóa theo conversation ID.

Spring AI tách hai công việc bằng `ChatMemory` và `ChatMemoryRepository`:

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| `MessageWindowChatMemory` | Giữ một cửa sổ thông điệp, xử lý cập nhật và eviction | Giữ tối đa 10 message, ưu tiên giữ `SystemMessage` và ranh giới lượt |
| `ChatMemoryRepository` | Đọc/ghi/xóa danh sách thông điệp của từng cuộc hội thoại | `findByConversationId`, `saveAll`, `deleteByConversationId` |
| `InMemoryChatMemoryRepository` | Triển khai repository bằng RAM của tiến trình | Demo, test, phát triển một instance |
| `JdbcChatMemoryRepository` | Triển khai repository dựa trên cơ sở dữ liệu quan hệ | Giữ trạng thái memory qua lần khởi động lại |
| `MessageChatMemoryAdvisor` | Sử dụng `ChatMemory` khi gọi `ChatClient` | Nạp lịch sử cũ trước khi gọi model; thêm lượt trao đổi sau đó |

**Ý tưởng chính:** `MessageWindowChatMemory` không bắt buộc gắn với một công nghệ lưu trữ cố định. Bạn có thể chọn repository khi tạo memory qua `.chatMemoryRepository(repository)`. Nếu không chỉ định, builder tự dùng repository in-memory; khi cần lưu bền vững hoặc chia sẻ giữa các instance, cung cấp repository phù hợp.

### Kết quả học tập

Sau bài này, bạn có thể:

- Tạo `MessageWindowChatMemory` không khai báo repository và tạo memory sử dụng repository tự chọn.
- Hiểu cách `ChatMemoryRepository` đọc, ghi **thay thế toàn bộ** và xóa theo conversation ID.
- Cấu hình Spring Boot để inject repository in-memory hoặc JDBC vào cùng một bean `ChatMemory`.
- Phân biệt **memory window** với kho lưu toàn bộ transcript; không nhầm lưu bền vững với việc “nhớ mãi”.
- Kiểm tra đọc lại sau restart, giữ thứ tự, ranh giới bảo mật, chi phí và nguy cơ ghi đồng thời.

## 2. Quan hệ giữa ChatClient, ChatMemory và repository

```mermaid
flowchart TD
    REQUEST["Request + conversationId"] --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> MEMORY["MessageWindowChatMemory<br/>quyết định giữ/bỏ"]
    MEMORY --> API["ChatMemoryRepository<br/>hợp đồng lưu trữ"]
    API --> RAM["InMemoryChatMemoryRepository"]
    API --> JDBC["JdbcChatMemoryRepository"]
    API --> CUSTOM["Repository tùy chỉnh"]
    ADVISOR --> MODEL["ChatClient → ChatModel"]
    MODEL --> ADVISOR
```

Một request thông thường diễn ra theo trình tự:

1. Server xác định `conversationId` cho người dùng đã xác thực.
2. Advisor yêu cầu `ChatMemory` lấy các message còn được giữ của conversation đó.
3. `MessageWindowChatMemory` đọc từ repository qua `findByConversationId`.
4. Advisor đưa history vào prompt của `ChatClient`; mô hình sinh câu trả lời.
5. Advisor ghi các message của lượt trao đổi vào memory; `MessageWindowChatMemory` thực hiện cắt nếu vượt `maxMessages` rồi lưu danh sách mới xuống repository.

Việc đổi repository từ RAM sang JDBC không yêu cầu thay thuật toán cửa sổ; chỉ thay cách dữ liệu được lưu và đọc. Nhưng lựa chọn lưu trữ sẽ ảnh hưởng đến tốc độ truy cập, độ bền, khả năng dùng chung, thứ tự thông điệp và rủi ro mất cập nhật.

## 3. Hợp đồng của ChatMemoryRepository

Trong Spring AI 2.0.x, giao diện `org.springframework.ai.chat.memory.ChatMemoryRepository` có bốn phương thức chính:

```java
public interface ChatMemoryRepository {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

| Phương thức | Ý nghĩa | Điều cần chú ý |
| --- | --- | --- |
| `findConversationIds()` | Liệt kê các ID mà repository biết | Chỉ dùng ở phía quản trị có phân quyền, không đưa danh sách ID ra API công khai |
| `findByConversationId(id)` | Đọc các thông điệp của một cuộc hội thoại | Giữ **thứ tự cũ nhất → mới nhất** và vai trò message |
| `saveAll(id, messages)` | **Thay thế toàn bộ** messages đang lưu của ID | Đây không phải API append; danh sách thiếu message cũ sẽ làm mất message đó |
| `deleteByConversationId(id)` | Xóa messages của một ID khỏi repository | Không đương nhiên xóa bản ghi ở backup, cache, vector store hoặc kho history khác |

Phương thức `saveAll` đặc biệt quan trọng. Giả sử repository chứa `[U1, A1]`:

```java
repository.saveAll(id, List.of(
        new UserMessage("U2"),
        new AssistantMessage("A2")));
```

Sau lệnh này, repository có `[U2, A2]`, **không phải `[U1, A1, U2, A2]`**. Chính `MessageWindowChatMemory.add(id, messages)` mới thực hiện công việc lấy lịch sử, nối message mới, áp dụng giới hạn và gọi repository lưu kết quả:

```java
memory.add(id, List.of(
        new UserMessage("U2"),
        new AssistantMessage("A2")));
```

Vì vậy khi ứng dụng cần thêm một lượt mới, hãy đi qua `ChatMemory.add(...)` hoặc để advisor làm việc đó. Chỉ gọi trực tiếp `repository.saveAll(...)` khi chủ đích thay thế snapshot, import/migrate dữ liệu hoặc triển khai cơ chế lưu trữ mà bạn kiểm soát.

## 4. Cách 1: dùng repository mặc định, không cấu hình thêm

`MessageWindowChatMemory.builder()` dùng `InMemoryChatMemoryRepository` nếu không gọi `chatMemoryRepository(...)`:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(10)
        .build();
```

Đặc điểm:

- Không cần thiết lập DataSource, mạng hoặc schema.
- Danh sách thông điệp được giữ trong **bộ nhớ của tiến trình** và mất khi ứng dụng tắt hoặc khởi động lại.
- Mỗi lần gọi `builder().build()` không chỉ định repository sẽ có repository riêng của memory được tạo. Đừng tạo memory mới cho mỗi HTTP request nếu cần giữ hội thoại liên tục.
- Đây là lựa chọn phù hợp để học thuật toán cửa sổ và viết unit test nhanh.

### Khác nhau giữa builder mặc định và repository bean của Spring Boot

Trong ứng dụng Spring Boot đã thêm Spring AI starter, framework có thể **auto-configure bean `ChatMemoryRepository`** kiểu in-memory khi chưa có repository khác. Đó là cơ chế quản lý bean của Spring.

```java
// Tự xây qua builder: sử dụng repository mặc định bên trong builder.
ChatMemory localMemory = MessageWindowChatMemory.builder().build();

// Trong cấu hình Spring, inject bean ChatMemoryRepository có sẵn:
@Bean
ChatMemory sharedMemory(ChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
}
```

Hai cách **không đồng nghĩa dùng chung repository**. `localMemory` có thể giữ kho RAM riêng, còn `sharedMemory` dùng repository được Spring inject. Với ứng dụng có nhiều bean, ưu tiên truyền repository một cách tường minh để biết memory đang dùng kho nào.

## 5. Cách 2: chủ động truyền repository tự chọn

### 5.1. In-memory có thể dùng chung giữa nhiều đối tượng memory

Ví dụ Java thuần dưới đây không gọi LLM hay cần API key:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class SharedRepositoryDemo {
    public static void main(String[] args) {
        ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

        ChatMemory memoryA = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(3)
                .build();

        ChatMemory memoryB = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(3)
                .build();

        String id = "tenant-7:user-42:thread-1";
        memoryA.add(id, List.of(
                new SystemMessage("Giải thích ngắn gọn."),
                new UserMessage("U1: Tôi học Java."),
                new AssistantMessage("A1: Bắt đầu với Java.")));

        // memoryB thấy dữ liệu do memoryA ghi vì cùng repository + cùng ID.
        System.out.println("Memory B: " + memoryB.get(id).size()); // 3

        memoryB.add(id, List.of(
                new UserMessage("U2: Memory là gì?"),
                new AssistantMessage("A2: Memory giúp giữ ngữ cảnh.")));

        for (Message message : memoryA.get(id)) {
            System.out.println(message.getMessageType()
                    + ": " + message.getText());
        }
    }
}
```

**Kết quả dự kiến sau khi thêm U2/A2 với giới hạn 3:**

```text
SYSTEM: Giải thích ngắn gọn.
USER: U2: Memory là gì?
ASSISTANT: A2: Memory giúp giữ ngữ cảnh.
```

Cặp U1/A1 đã bị loại khỏi **cửa sổ đang lưu**, mặc dù hai memory object cùng tham chiếu đến một repository. Nếu thay repository của `memoryB` bằng `new InMemoryChatMemoryRepository()`, memoryB sẽ không nhìn thấy dữ liệu đã thêm qua memoryA.

### 5.2. Giao diện repository có thể trỏ đến các backend khác nhau

Đoạn cấu hình tạo memory **không đổi**:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

Biến `repository` có thể là:

| Triển khai | Trường hợp dùng | Điều kiện bổ sung |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Local demo, kiểm thử | Không bền qua restart |
| `JdbcChatMemoryRepository` | Lưu state trong PostgreSQL/MySQL/... | Driver JDBC, DataSource, schema đúng phiên bản |
| `MongoChatMemoryRepository` | Kho document | Spring Data Mongo và cấu hình truy cập |
| `RedisChatMemoryRepository` | Truy xuất nhanh, có thể dùng TTL | Redis Stack và các thành phần RedisJSON/Query theo tài liệu |
| Repository do ứng dụng viết | Backend riêng hoặc yêu cầu đặc thù | Cài đặt đầy đủ 4 phương thức, giữ role/order và quy tắc `saveAll` |

Spring AI còn hỗ trợ các backend khác theo nhánh phiên bản. Chọn repository theo yêu cầu vận hành thực tế; không thêm nhiều starter lưu trữ chỉ để “thử hết” trong cùng một ứng dụng, bởi có thể phát sinh nhiều bean cùng kiểu.

## 6. Tích hợp Spring Boot: inject repository vào MessageWindowChatMemory

Ví dụ sử dụng Spring AI **2.0.x** và một model starter đã được cấu hình. Chỉ cần tạo **một** bean `ChatMemory`, dùng bean `ChatMemoryRepository` mà Spring quản lý:

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Sau đó gọi `ChatClient`:

```java
String conversationId = "tenant-7:user-42:thread-1";

String answer = chatClient.prompt()
        .user("Ở lượt trước tôi đang học gì?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Advisor đọc và ghi memory theo `ChatMemory.CONVERSATION_ID`. Không dùng cùng một ID cho những người dùng không liên quan. Cũng không gọi `chatMemory.add` thủ công để lưu **cùng một lượt** nếu `MessageChatMemoryAdvisor` đã làm việc đó; ghi lặp khiến cửa sổ đầy nhanh và prompt có nội dung trùng.

### Khi có nhiều bean ChatMemoryRepository

Trong Spring, tham số `ChatMemoryRepository repository` chỉ được inject tự động khi framework xác định đúng bean. Nếu đăng ký nhiều bean cùng kiểu, ứng dụng có thể gặp `NoUniqueBeanDefinitionException`.

Hãy lựa chọn có chủ đích bằng `@Qualifier`, hoặc tạo **một** repository dành riêng cho memory và đưa nó vào `MessageWindowChatMemory`:

```java
@Bean
ChatMemory chatMemory(
        @Qualifier("primaryChatMemoryRepository")
        ChatMemoryRepository repository) {

    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
}
```

Ví dụ này áp dụng **khi đã có bean mang tên `primaryChatMemoryRepository`** và cần import `org.springframework.beans.factory.annotation.Qualifier`. Nếu ứng dụng chỉ có một bean repository, không cần `@Qualifier`. Tránh tự khai báo in-memory bean bổ sung khi auto-configuration đã tạo bean cần dùng.

## 7. Cách 3: thay repository bằng JDBC

JDBC cho phép lưu các message memory trong một cơ sở dữ liệu quan hệ và đọc lại từ ứng dụng khác hoặc sau restart. Cách kết nối với `MessageWindowChatMemory` **giống in-memory**, thay đổi chủ yếu nằm ở dependency và cấu hình nguồn dữ liệu.

### 7.1. Thêm starter repository và driver

Trong `pom.xml` đã import Spring AI BOM (ví dụ `spring-ai-bom:2.0.3`), thêm:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>

<!-- Ví dụ khi sử dụng PostgreSQL. -->
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Trong Gradle Groovy DSL, tương đương:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
```

Spring Boot dependency management và Spring AI BOM cần được cấu hình trước đó để quản lý version. Nếu dự án không tự tạo `DataSource`/`JdbcTemplate`, bảo đảm đã có các thư viện cấu hình JDBC thích hợp cho nhánh Spring Boot đang dùng.

### 7.2. Cấu hình DataSource và schema

Ví dụ `application.yml` cho **PostgreSQL đã tạo sẵn cơ sở dữ liệu và tài khoản**:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/chat_memory
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

Giá trị `CHAT_DB_USER` và `CHAT_DB_PASSWORD` được lấy từ biến môi trường; không commit mật khẩu thật vào repository mã nguồn. `initialize-schema: never` phù hợp khi Flyway/Liquibase hoặc bộ SQL migration của ứng dụng chịu trách nhiệm tạo bảng.

Khi chỉ muốn thử nghiệm ở **database nhúng** như H2, có thể để mặc định `initialize-schema: embedded` (tùy vào driver và DataSource đã cấu hình). Một database H2 **in-memory** vẫn mất dữ liệu sau khi ứng dụng dừng, cho dù đã dùng `JdbcChatMemoryRepository`. Muốn xác minh **bền qua restart**, dùng database ngoài tiến trình hoặc chế độ lưu trên đĩa phù hợp.

| Thuộc tính | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | `embedded`, `always`, `never` điều khiển tạo schema | `embedded` |
| `spring.ai.chat.memory.repository.jdbc.schema` | Đường dẫn script SQL theo platform | Script mặc định trong module JDBC |
| `spring.ai.chat.memory.repository.jdbc.platform` | Platform cho script nếu tự cấu hình | Tự phát hiện khi hỗ trợ |

Mặc định Spring AI tạo bảng `SPRING_AI_CHAT_MEMORY` cho database nhúng khi phù hợp; với PostgreSQL/MySQL/Oracle ngoài tiến trình, **không mặc định tạo schema**. Tổ chức nên triển khai migration có kiểm soát. Đặc biệt khi nâng lên Spring AI 2.0.x từ schema cũ, cần kiểm tra cột `sequence_id` mới và hướng dẫn di trú trước khi dùng dữ liệu đã có.

> **Không trộn các chiến lược khởi tạo schema.** Để framework chạy `initialize-schema: always` chỉ nên là lựa chọn chủ đích ở môi trường kiểm soát. Đối với production, hãy ưu tiên migration versioned và để `never`, nhằm tránh sửa bảng ngoài kế hoạch.

### 7.3. Dùng bean JDBC auto-configured

Khi dependency, DataSource và schema hợp lệ, Spring AI có thể tự tạo bean `JdbcChatMemoryRepository`. Vì `JdbcChatMemoryRepository` triển khai `ChatMemoryRepository`, cấu hình `ChatMemoryConfiguration` ở mục 6 tiếp tục hoạt động nếu ứng dụng chỉ có đúng một bean ứng viên.

Nếu muốn chỉ rõ loại repository:

```java
@Bean
ChatMemory persistentChatMemory(JdbcChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
}
```

Đây là **biến thể thay thế** bean `chatMemory` trong mục 6, không phải bean thứ hai cần tạo cùng lúc. Nếu giữ cả hai, `ChatClient` và các service inject theo kiểu `ChatMemory` sẽ cần phân giải bean cụ thể.

Trong những ứng dụng cần tự tạo repository thủ công, tài liệu Spring AI còn cung cấp builder:

```java
ChatMemoryRepository repository = JdbcChatMemoryRepository.builder()
        .jdbcTemplate(jdbcTemplate)
        .dialect(new PostgresChatMemoryRepositoryDialect())
        .build();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

Ở đây `jdbcTemplate` phải có một `DataSource` kết nối được PostgreSQL, schema phải tồn tại và dialect phải tương ứng hệ quản trị CSDL. Ví dụ chủ yếu minh họa **điểm mở rộng**, không cần tự dựng repository nếu auto-configuration đã đủ.

## 8. Đọc, ghi và xóa đúng vòng đời

Giả sử một service cần lưu message mà **không** đi qua advisor, có thể dùng `ChatMemory` trực tiếp:

```java
String id = "tenant-7:user-42:thread-2";

chatMemory.add(id, List.of(
        new UserMessage("Tôi đang học Java."),
        new AssistantMessage("Chúng ta cùng ôn về Java.")));

List<Message> context = chatMemory.get(id);

// Khi chủ thể có quyền xóa cuộc hội thoại yêu cầu:
chatMemory.clear(id);
```

`ChatMemory.clear(id)` xóa memory được quản lý trong repository của `ChatMemory` đang dùng. Nó không nhất thiết xóa bản ghi lịch sử ở hệ thống nghiệp vụ, file backup, log, cache hay vector store. Các nguồn dữ liệu đó cần cơ chế xóa riêng theo chính sách retention.

### Khi nào dùng `ChatMemoryRepository` trực tiếp?

- **Đọc để kiểm tra/migrate:** `findByConversationId` phục vụ xác minh dữ liệu khi đã có quyền truy cập conversation.
- **Quản trị danh sách ID:** `findConversationIds` chỉ dành cho mã quản trị có phân quyền, vì ID có thể tiết lộ thông tin hoạt động.
- **Import một snapshot hoàn chỉnh:** `saveAll` đúng khi bạn chủ động thay toàn bộ cửa sổ; phải bảo toàn role, thứ tự và các trường được repository hỗ trợ.
- **Xóa ở tầng lưu trữ:** `deleteByConversationId` xóa trạng thái một conversation trong backend cụ thể.

Các lệnh nghiệp vụ thông thường (thêm lượt, truy xuất context, clear memory) nên đi qua `ChatMemory`, vì nó chịu trách nhiệm giữ nhất quán chiến lược cửa sổ.

## 9. Điều gì thực sự bền vững khi dùng JDBC?

Giả sử `maxMessages = 5`:

```text
Ban đầu: SYSTEM | U1 A1 | U2 A2          (5 message)
Thêm:                   | U3 A3
Sau cắt: SYSTEM | U2 A2 | U3 A3          (5 message)
```

Nếu memory dùng `JdbcChatMemoryRepository`, sau khi cập nhật, kho JDBC chứa **cửa sổ đã cắt**: `SYSTEM, U2, A2, U3, A3`. Sau restart, ứng dụng đọc lại **chỉ năm message này**, vì U1/A1 đã bị loại khỏi trạng thái memory.

Lưu bền vững trả lời câu hỏi **“dữ liệu còn lại có sống qua restart không?”**. Nó không trả lời câu hỏi **“mọi thông điệp lịch sử có được giữ mãi không?”**. Muốn lịch sử đầy đủ cho tra cứu/audit, hãy dùng kho history riêng hoặc cơ chế session phù hợp.

### Tính nhất quán thứ tự

`JdbcChatMemoryRepository` trong Spring AI 2.0.x lưu thứ tự message bằng cột `sequence_id` và đọc theo **cũ nhất → mới nhất**. Cột thời gian có thể phục vụ UI nhưng không thay `sequence_id` làm thứ tự có thẩm quyền. Khi nâng từ schema cũ, phải thực hiện migration cột mới và kiểm tra lịch sử có được khôi phục đúng thứ tự.

### Tool call và metadata

Một hạn chế quan trọng: tài liệu Spring AI ghi nhận `JdbcChatMemoryRepository` không lưu các `AssistantMessage` chứa tool calls và `ToolResponseMessage`, những phần này có thể bị **lọc âm thầm khi save**. Vì vậy **không dùng JDBC chat memory truyền thống làm transcript đầy đủ của agent có tool**. Nếu cần lưu/replay mọi tool event, cân nhắc Session Memory và repository session hỗ trợ trong nhánh mới; tự kiểm tra API và migration trước khi nâng cấp.

## 10. Kiểm tra thay repository bằng test có kết quả dự kiến

### 10.1. Unit test dùng InMemoryChatMemoryRepository

Ví dụ JUnit 5 cho trường hợp hai memory object dùng chung backend:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class RepositoryWiringTest {

    @Test
    void twoMemoriesShareTheExplicitRepository() {
        ChatMemoryRepository repository = new InMemoryChatMemoryRepository();
        ChatMemory writer = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository).maxMessages(4).build();
        ChatMemory reader = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository).maxMessages(4).build();

        String id = "unit:conversation-1";
        writer.add(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")));
        reader.add(id, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")));

        List<Message> actual = writer.get(id);
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                actual.stream().map(Message::getMessageType).toList());
        assertEquals(List.of("U1", "A1", "U2", "A2"),
                actual.stream().map(Message::getText).toList());

        writer.clear(id);
        assertEquals(List.of(), reader.get(id));
    }
}
```

Test này xác minh **wiring**, **thứ tự** và **clear** mà không cần khởi động Spring, gọi model hoặc kết nối database. Thêm một test với hai repository in-memory khác nhau để kiểm chứng dữ liệu được tách biệt.

### 10.2. Integration test cho JDBC

Unit test không chứng minh dữ liệu thực sự bền qua restart. Một phép thử tích hợp đúng nên:

1. Chuẩn bị PostgreSQL test bằng container/service test, tạo bảng đúng migration cho Spring AI 2.0.x.
2. Khởi tạo repository JDBC thật, thêm `[U1,A1]` vào `conversationId=A` rồi đọc lại.
3. Hủy/đóng instance repository hoặc context Spring và khởi tạo instance mới trỏ tới **cùng database**; xác minh A vẫn có `U1,A1`.
4. Thêm `[U2,A2]` với một `MessageWindowChatMemory` giới hạn nhỏ; kiểm tra đúng eviction sau khi reload.
5. Xác minh conversation B không đọc được history A khi service áp dụng kiểm tra quyền sở hữu.
6. Dọn dữ liệu test bằng xóa conversation hoặc rollback môi trường thử nghiệm.

Nếu dùng H2 in-memory, phép thử chỉ xác nhận lưu trong thời gian database còn sống; **không chứng minh persistence qua restart của cả DB**.

## 11. Lỗi thường gặp khi kết nối repository

| Biểu hiện | Nguyên nhân thường gặp | Hướng kiểm tra/xử lý |
| --- | --- | --- |
| Sau request tiếp theo “quên” hội thoại | Mỗi request tự gọi `builder().build()` và tạo repository RAM mới | Tạo singleton `ChatMemory`/repository do Spring quản lý, giữ cùng conversation ID |
| Dữ liệu vẫn mất sau restart dù dùng JDBC | Dùng H2 in-memory; database bị reset; schema được tạo lại | Dùng DB bền vững, xác minh chuỗi JDBC URL và dữ liệu trước/sau restart |
| `NoSuchBeanDefinitionException` cho `ChatMemoryRepository` | Chưa có starter/auto-configuration phù hợp; thiếu cấu hình | Kiểm tra dependencies, điều kiện auto-config hoặc đăng ký bean một cách tường minh |
| `NoUniqueBeanDefinitionException` | Nhiều bean `ChatMemoryRepository` cùng thỏa injection | Chọn một bean, `@Qualifier` hoặc `@Primary` có chủ đích |
| `relation SPRING_AI_CHAT_MEMORY does not exist` | Schema JDBC chưa được khởi tạo trên DB ngoài tiến trình | Tạo migration hoặc cấu hình init schema thích hợp |
| Dữ liệu cũ sai thứ tự sau nâng cấp | Schema chưa có `sequence_id` hoặc migration sai | Đối chiếu Upgrade Notes Spring AI 2.0, thực hiện di trú và kiểm tra |
| Bị mất message cũ ngay khi gọi `saveAll` | `saveAll` là **replace**, không phải append | Thêm qua `ChatMemory.add`; với import phải lưu snapshot đầy đủ |
| Context bị lặp | Gọi `chatMemory.add` thủ công và để advisor ghi cùng lượt | Chọn một luồng ghi nhất quán |
| Lịch sử khác user bị trộn | Dùng lại conversation ID hoặc tin hoàn toàn vào ID từ client | Gắn ID với tenant/user đã xác thực, xác minh quyền sở hữu |
| Tool call biến mất khỏi JDBC chat memory | Backend này lọc tool call/response | Xác định yêu cầu lưu đầy đủ; cân nhắc Session Memory |
| Message mất khi hai request ghi đồng thời | Cùng đọc một snapshot rồi cùng `saveAll` ghi đè | Tuần tự hóa theo conversation ID hoặc bổ sung concurrency control |

### Ghi đồng thời và tính nguyên tử

Vì `MessageWindowChatMemory` thực hiện chuỗi **read → merge → trim → saveAll**, hai request dùng cùng conversation ID có thể cùng đọc trạng thái cũ rồi ghi đè kết quả của nhau:

```text
A đọc [U1,A1]         B đọc [U1,A1]
A thêm [U2,A2]        B thêm [U3,A3]
A saveAll(...)        B saveAll(...)
                      => U2/A2 có thể biến mất
```

Một `ConcurrentHashMap` trong repository RAM có thể bảo đảm từng thao tác thread-safe nhưng **không tự làm nguyên tử toàn bộ read–modify–write**. JDBC và database có transaction cũng cần thiết kế phạm vi transaction/lock phù hợp với nghiệp vụ.

Giải pháp tùy môi trường: điều phối tuần tự các request theo conversation ID, optimistic locking/sequence version, khóa giao dịch hoặc hàng đợi sự kiện. Cần kiểm tra retry và idempotency để tránh ghi hai lần một lượt.

## 12. Quyền riêng tư, chi phí và phạm vi lưu trữ

**Repository có thể bền vững hơn nhưng cũng giữ dữ liệu nhạy cảm lâu hơn.** Khi chuyển từ RAM sang JDBC, nhóm phát triển cần xử lý:

- **Phân quyền:** backend kiểm tra quyền sở hữu conversation ID trước mọi read/write/delete. Không để người dùng đọc dữ liệu bằng cách đoán ID.
- **Retention và xóa:** đặt thời hạn lưu, cơ chế xóa theo yêu cầu, xử lý log/backups/replicas và ghi nhận lịch sử xóa đúng chính sách.
- **Bảo mật:** mã hóa kênh kết nối, quản lý secret, phân quyền database tối thiểu và tránh log nguyên prompt hoặc câu trả lời chứa thông tin cá nhân.
- **Giới hạn ngữ cảnh:** `maxMessages` chỉ đếm message. Một message dài có thể tiêu thụ nhiều token; vẫn cần ngân sách token theo model, chi phí embedding và kết quả truy hồi từ `VectorStore`.
- **Hệ nhiều instance:** repository dùng chung giúp các instance nhìn thấy một nguồn dữ liệu, nhưng chưa giải quyết tự động thứ tự và lost update giữa các request đồng thời.
- **Tách lớp dữ liệu:** Memory window giữ phần ngữ cảnh ngắn hạn; vector store phục vụ truy hồi ngữ nghĩa; kho lịch sử đầy đủ phục vụ xem lại/audit. Mỗi lớp cần chính sách truy cập và xóa riêng.

Khi kết hợp `VectorStoreChatMemoryAdvisor`, dữ liệu được truy hồi dựa trên độ tương đồng, không thay thế `ChatMemoryRepository` của cửa sổ thông điệp. Nếu cần nhớ lâu những thông tin đã bị eviction, nên có thiết kế lưu/chỉ mục rõ ràng, kiểm soát tenant và tránh vô tình đẩy nội dung riêng tư vào vector index.

## 13. Bài tập thực hành

**Tình huống:** Một trợ lý học Spring AI hoạt động trên Spring Boot 4.1.x, Spring AI 2.0.x. Ban đầu dùng in-memory repository và giữ tối đa 4 thông điệp. Sau đó chuyển sang PostgreSQL để memory không mất khi service restart.

1. Tạo `MessageWindowChatMemory` với repository tự tạo `InMemoryChatMemoryRepository`. Dùng ID `tenant1:userA:thread1`, thêm `[U1,A1]` rồi `[U2,A2]`. Xác minh hai lượt được giữ.
2. Tạo **memory thứ hai** cùng repo nhưng cấu hình `maxMessages(4)`, đọc lại ID trên. Vì sao memory thứ hai thấy dữ liệu dù chưa nhận request từ ChatClient?
3. Thêm `[U3,A3]`. Dự đoán danh sách còn lại sau eviction và đối chiếu kết quả `get` với `findByConversationId`.
4. Đổi repository của memory thứ hai sang một `new InMemoryChatMemoryRepository()`. Kết quả `get` có còn giống không? Giải thích nguồn dữ liệu của hai memory.
5. Thêm JDBC starter, driver PostgreSQL, DataSource và migration cho bảng `SPRING_AI_CHAT_MEMORY`. Đổi bean repository từ RAM sang JDBC, giữ nguyên cấu hình window. Kiểm tra memory sau khi restart ứng dụng.
6. Cố tình cấu hình cả hai bean repository rồi xem lỗi injection. Sửa bằng cách chọn một bean hoặc `@Qualifier`.
7. Giải thích vì sao `saveAll(id, [U3,A3])` có thể làm mất U1/A1; vì sao lưu JDBC không đồng nghĩa với lưu đầy đủ transcript; và vì sao hai người dùng không được chia sẻ cùng conversation ID.

**Tiêu chí đạt:** tự kết nối repository vào `MessageWindowChatMemory`, phân biệt builder mặc định với bean của Spring, thay backend mà không thay chiến lược cửa sổ, xác minh lưu bền vững đúng cách và giải thích được hạn chế của `saveAll`, các trường hợp đồng thời, quyền riêng tư và chi phí.

## 14. Nguồn chính thức và ghi chú phiên bản

Tài liệu của Spring AI có nhiều nhánh. Ví dụ trong bài chủ yếu dùng API **2.0.x**. Spring AI **2.1.0** (phát hành GA ngày 20/11/2026) đã đánh dấu `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và các repository/Advisor truyền thống là **deprecated**, dự kiến bỏ ở 3.0.0. Các hệ thống mới trên Spring AI 2.1.x nên khảo sát **Session Memory** cùng session repository và khả năng lưu đầy đủ tool events trước khi chọn kiến trúc.

- [Spring AI — Chat Memory 2.0, repository và ví dụ cấu hình](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — ChatMemoryRepository Javadoc 2.0.1 (4 phương thức và ngữ nghĩa saveAll)](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI — MessageWindowChatMemory Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI — Chat Memory (bản tài liệu hiện hành)](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — ChatClient API và MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Upgrade Notes 2.1: chuyển từ ChatMemory sang Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html)
- [Spring AI — Thông báo phát hành 2.1.0/2.0.3 GA](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)

**Ghi nhớ:** `MessageWindowChatMemory` quyết định **giữ thông điệp nào**; `ChatMemoryRepository` quyết định **lưu những thông điệp ấy ở đâu**. Muốn đổi nơi lưu, truyền đúng repository vào builder và xác minh hành vi read/write/delete, ranh giới conversation, thứ tự, eviction và khả năng sống qua restart.
