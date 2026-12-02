# Xây dựng JdbcChatMemoryRepository bằng builder hoặc cấu hình tự động

## 1. Mục tiêu và tình huống áp dụng

Một trợ lý học Spring Boot có thể sử dụng `InMemoryChatMemoryRepository` để nhớ các tin nhắn trong một tiến trình Java. Nhưng khi ứng dụng khởi động lại hoặc chạy nhiều instance, dữ liệu chỉ nằm trong RAM không còn đủ đáp ứng yêu cầu duy trì hội thoại. Với **JDBC**, Spring AI có thể lưu các đối tượng `Message` vào cơ sở dữ liệu quan hệ và truy xuất lại bằng `conversationId`.

Bài học thuộc chương **Lưu trữ JDBC** trong module **SPRING_AI_MEMORY_ADVISORS**. Trọng tâm là **hai cách xây dựng `JdbcChatMemoryRepository`**:

1. **Cấu hình tự động (auto-configuration):** thêm Spring AI JDBC memory starter, cấu hình `DataSource`, để Spring tạo repository.
2. **Tạo thủ công bằng builder:** chủ động tạo bean bằng `JdbcChatMemoryRepository.builder()`, truyền `JdbcTemplate` và dialect phù hợp.

Sau khi học, bạn có thể thiết lập dependency, chọn cách khởi tạo schema, tạo `ChatMemory` gắn JDBC repository, tích hợp với `ChatClient` qua Advisor và kiểm tra dữ liệu sau khi khởi động lại ứng dụng. Bạn cũng sẽ hiểu giới hạn của lưu trữ bền vững đối với cửa sổ thông điệp, chi phí, quyền riêng tư và tính nhất quán.

> **Phạm vi phiên bản:** Các ví dụ Java sử dụng nhánh API **Spring AI 1.x** với `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`. Từ **Spring AI 2.1.0**, nhóm API này được đánh dấu *deprecated* và dự kiến loại bỏ ở 3.0.0 để chuyển sang **Session Memory**. Hãy xác định đúng phiên bản của dự án trước khi sao chép các ví dụ hoặc nâng cấp dependency.

## 2. Hiểu đúng vai trò của JDBC memory

Sơ đồ dưới đây thể hiện đường đi của một tin nhắn trong ứng dụng sử dụng Advisor:

~~~mermaid
flowchart TB
    U["Người dùng<br/>conversationId + câu hỏi"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["MessageWindowChatMemory<br/>giữ tối đa maxMessages"]
    M <--> R["JdbcChatMemoryRepository"]
    R <--> J["JdbcTemplate / DataSource"]
    J <--> DB[("Cơ sở dữ liệu quan hệ<br/>SPRING_AI_CHAT_MEMORY")]
    A <--> L["Chat Model"]
    L --> C
    C --> U
~~~

Các tầng chịu trách nhiệm khác nhau:

| Thành phần | Vai trò |
|---|---|
| `ChatClient` | Gửi yêu cầu tới mô hình và lấy kết quả |
| `MessageChatMemoryAdvisor` | Đọc/ghi lịch sử ở thời điểm xử lý yêu cầu ChatClient |
| `ChatMemory`, ví dụ `MessageWindowChatMemory` | Quy định chính sách thêm, đọc, loại bớt thông điệp |
| `JdbcChatMemoryRepository` | Triển khai `ChatMemoryRepository`, lưu và đọc `Message` bằng SQL |
| `JdbcTemplate` và `DataSource` | Kết nối và thực thi SQL trên hệ quản trị cơ sở dữ liệu |
| `JdbcChatMemoryRepositoryDialect` | Cung cấp phần SQL phù hợp với hệ CSDL đang sử dụng |
| `conversationId` | Khóa logic để tách lịch sử của từng cuộc trò chuyện |

**Repository lưu thông điệp; Advisor mới quyết định thời điểm đưa thông điệp vào prompt thông qua ChatMemory.** Nếu chỉ khai báo repository mà ChatClient không dùng Memory Advisor phù hợp, mô hình sẽ không tự nhìn thấy lịch sử cũ.

**JDBC giúp dữ liệu tồn tại ngoài tiến trình ứng dụng.** Nó không tự đảm bảo giữ toàn bộ transcript: `MessageWindowChatMemory` có thể loại các message cũ theo `maxMessages`. Nếu nghiệp vụ yêu cầu bản ghi đầy đủ cho giao diện hay kiểm toán, nên dùng thêm một kho lịch sử chuyên biệt.

## 3. Chuẩn bị dependency và cơ sở dữ liệu

### 3.1. Chọn hệ quản trị dữ liệu

Các dialect JDBC memory được Spring AI hỗ trợ tùy phiên bản, với những lựa chọn phổ biến gồm PostgreSQL, MySQL/MariaDB, SQL Server và HSQLDB; những phiên bản mới có thêm dialect khác. Các ví dụ sau dùng **PostgreSQL** để dễ đối chiếu giữa cấu hình tự động và builder.

Chuẩn bị một PostgreSQL đang hoạt động, một database dành cho ứng dụng và tài khoản có đủ quyền đối với bảng lưu chat memory. Đừng ghi mật khẩu thật trực tiếp trong source code.

### 3.2. Dependency cho cấu hình tự động

Nếu dự án Maven đã quản lý phiên bản Spring AI bằng BOM tương thích, thêm starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Ví dụ tương đương với Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
~~~

Starter JDBC memory phục vụ **repository**. Muốn gọi Chat Model thật, dự án còn cần starter của nhà cung cấp mô hình tương ứng, chẳng hạn OpenAI, Ollama hoặc model khác đã cấu hình. **Không cần gọi LLM** khi kiểm tra riêng chức năng lưu và đọc repository.

Để tạo thủ công mà không dùng starter auto-configuration, có thể sử dụng artifact triển khai JDBC `org.springframework.ai:spring-ai-model-chat-memory-repository-jdbc` cùng `spring-boot-starter-jdbc` và JDBC driver. Bảo đảm các artifact cùng dòng phiên bản Spring AI; trong một ứng dụng nên chọn cách đăng ký bean nhất quán.

## 4. Cách 1 — Spring Boot cấu hình tự động JdbcChatMemoryRepository

### 4.1. Cấu hình kết nối trong application.yml

Ví dụ một cấu hình cho môi trường học tập có PostgreSQL:

~~~yaml
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/learning_ai}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always  # Chỉ nên dùng trong môi trường demo do bạn kiểm soát
~~~

Trong ứng dụng thật, đặt các biến môi trường `DB_URL`, `DB_USER`, `DB_PASSWORD`; ví dụ `DB_URL=jdbc:postgresql://localhost:5432/learning_ai`. Các biến này được Spring Boot resolve khi chạy, tránh đưa mật khẩu vào source control.

Khi có starter, DataSource hợp lệ và điều kiện auto-configuration được đáp ứng, Spring có thể cung cấp bean `JdbcChatMemoryRepository` và bean `ChatMemory` dùng repository đó. Bạn không phải viết mã `new JdbcChatMemoryRepository(...)` hoặc tự đăng ký tất cả các bean.

### 4.2. Nhận bean do Spring tạo

~~~java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.stereotype.Service;

@Service
public class MemoryRepositoryInspector {

    private final ChatMemoryRepository repository;

    public MemoryRepositoryInspector(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public boolean isJdbcRepository() {
        return repository instanceof JdbcChatMemoryRepository;
    }
}
~~~

Bean `ChatMemoryRepository` ở ví dụ này nên là JDBC khi starter và cấu hình đúng. Nếu kết quả không đúng, kiểm tra context có nhiều bean repository hay đang dùng một bean tự khai báo thay thế. Spring AI có thể cung cấp repository trong RAM khi không có repository chuyên biệt.

### 4.3. Tùy chỉnh số thông điệp giữ lại

Muốn chủ động chọn cửa sổ, đăng ký một `ChatMemory` dùng repository đang được quản lý bởi Spring:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }
}
~~~

Đoạn này **không tự tạo JdbcChatMemoryRepository**: nó nhận repository đã có từ auto-configuration và tạo chính sách bộ nhớ. Trong dự án có bean `ChatMemory` khác tự khai báo, cần giữ lại đúng một bean phù hợp hoặc sử dụng qualifier để tránh nhập nhằng.

`maxMessages(12)` là **12 đối tượng Message**, không phải 12 lượt hỏi đáp hoặc 12 token. Dù repository lưu trong PostgreSQL, chính sách cửa sổ vẫn có thể xóa các thông điệp cũ.

## 5. Cách 2 — Tự xây dựng repository bằng builder

Khi cần quản lý chính xác cách khởi tạo repository, chọn một dialect cố định hoặc tích hợp với hạ tầng `JdbcTemplate` hiện có, có thể khai báo bean thủ công.

### 5.1. Builder với JdbcTemplate và dialect PostgreSQL

~~~java
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.PostgresChatMemoryRepositoryDialect;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
public class ManualJdbcMemoryConfig {

    @Bean
    JdbcChatMemoryRepository jdbcChatMemoryRepository(JdbcTemplate jdbcTemplate) {
        return JdbcChatMemoryRepository.builder()
            .jdbcTemplate(jdbcTemplate)
            .dialect(new PostgresChatMemoryRepositoryDialect())
            .build();
    }
}
~~~

Ở đây:

1. Spring Boot xây dựng `JdbcTemplate` dựa trên `DataSource`.
2. Builder nhận `JdbcTemplate` để thực hiện lệnh SQL.
3. `PostgresChatMemoryRepositoryDialect` biểu diễn cú pháp dành cho PostgreSQL.
4. `build()` trả về một `JdbcChatMemoryRepository` có thể inject vào `ChatMemory`.

**Đừng khai báo đồng thời bean thủ công và một bean cùng chức năng do auto-configuration tạo ra mà không kiểm tra điều kiện đăng ký.** Trong các ví dụ này, hãy chọn **một** phương án tạo repository, rồi dùng nó thống nhất trong ứng dụng.

### 5.2. Builder với DataSource

Builder của Spring AI 1.x còn hỗ trợ truyền `DataSource`:

~~~java
import javax.sql.DataSource;

import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DataSourceMemoryConfig {

    @Bean
    JdbcChatMemoryRepository jdbcChatMemoryRepository(DataSource dataSource) {
        return JdbcChatMemoryRepository.builder()
            .dataSource(dataSource)
            .build();
    }
}
~~~

Với cách này, dialect có thể được xác định từ thông tin của DataSource cho những hệ CSDL Spring AI hỗ trợ. Nếu dùng một hệ CSDL đặc biệt hoặc phát hiện tự động không phù hợp, hãy truyền dialect tường minh và kiểm tra SQL thực tế.

**Hai lớp `ManualJdbcMemoryConfig` và `DataSourceMemoryConfig` là hai phương án thay thế nhau; không đặt cả hai trong cùng component scan khi chúng đăng ký cùng loại bean.**

### 5.3. Kết hợp builder với ChatMemory

Khi đã có repository thủ công, `ChatMemory` sử dụng nó giống hệt repository được tạo tự động:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;

// Thêm bean này vào lớp @Configuration đã tạo repository.
@Bean
ChatMemory chatMemory(JdbcChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
}
~~~

Builder chỉ tạo **đối tượng repository**. Nó không tự thay thế công việc chuẩn bị bảng, index hoặc chạy migration. Schema phải sẵn sàng trước lần đọc/ghi đầu tiên; có thể sử dụng cơ chế khởi tạo schema của starter hoặc công cụ migration.

## 6. Quản lý schema: embedded, always, never

Repository JDBC cần bảng để lưu các thông điệp. Tài liệu Spring AI dùng bảng tên **`SPRING_AI_CHAT_MEMORY`** và cung cấp script SQL theo từng database.

Với auto-configuration, các thuộc tính dưới đây quyết định việc chạy script:

| Thuộc tính | Ý nghĩa |
|---|---|
| `spring.ai.chat.memory.repository.jdbc.initialize-schema` | Chế độ khởi tạo schema: `embedded`, `always`, `never` |
| `spring.ai.chat.memory.repository.jdbc.schema` | Đường dẫn script SQL; có thể dùng `classpath:` và placeholder nền tảng |
| `spring.ai.chat.memory.repository.jdbc.platform` | Giá trị platform dùng cho script theo hệ CSDL khi cần |

Mặc định **`initialize-schema: embedded`**: khởi tạo khi phát hiện cơ sở dữ liệu nhúng được hỗ trợ, không tự động tạo bảng trên PostgreSQL production.

**Các chế độ:**

- **`embedded`**: thuận tiện khi học với database nhúng, không phải giải pháp mặc định cho PostgreSQL ngoài.
- **`always`**: yêu cầu chạy khởi tạo khi startup; phù hợp môi trường demo có CSDL do bạn kiểm soát, cần đảm bảo script tương thích và an toàn khi chạy lại.
- **`never`**: không để tính năng này tự chạy DDL; phù hợp khi schema được quản lý bằng Flyway/Liquibase hoặc quá trình triển khai riêng.

Ví dụ cấu hình PostgreSQL production dùng migration:

~~~yaml
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/learning_ai}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

Khi chọn `never`, hãy tạo bảng bằng script đúng **phiên bản thư viện** trước khi khởi động chức năng chat; không tự viết đại một bảng có vài cột rồi giả định repository có thể đọc/ghi. Đối với builder thủ công khi không có starter hỗ trợ SQL initialization, bạn cũng phải chủ động tạo schema hoặc cấu hình migration.

Một lỗi cấu hình điển hình:

~~~text
Spring Boot khởi động
  ├─ DataSource kết nối được PostgreSQL
  ├─ JdbcChatMemoryRepository được tạo
  └─ Khi đọc/ghi → SQL error: relation/table SPRING_AI_CHAT_MEMORY does not exist
~~~

Lỗi này cho thấy **repository bean đã được tạo, nhưng bảng cần thiết chưa có**. Kiểm tra database/schema mặc định, quyền của tài khoản kết nối và migration thay vì chỉ sửa Java.

### Lưu ý khi nâng cấp schema

Spring AI **2.0.0** bổ sung cột `sequence_id` trong schema JDBC memory để duy trì thứ tự message. Nếu nâng cấp từ 1.x sang phiên bản mới mà vẫn sử dụng JDBC memory cũ, cần kiểm tra hướng dẫn migration và cấu trúc bảng trước khi khởi động. **Không tùy tiện chạy schema khởi tạo mới trên dữ liệu production đang có** khi chưa có phương án sao lưu và migration.

## 7. Tích hợp ChatClient và Advisor

Có repository JDBC mới chỉ giải quyết lưu trữ. Để mô hình lấy lại ngữ cảnh theo cuộc trò chuyện, cấu hình **MessageChatMemoryAdvisor** dựa trên `ChatMemory` đã được gắn với repository.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientMemoryConfig {

    @Bean
    ChatClient memoryChatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }
}
~~~

Ví dụ hai lời gọi thuộc cùng cuộc trò chuyện:

~~~java
String conversationId = "java-learning-session-101";

String first = memoryChatClient.prompt()
    .user("Tôi có 40 phút để học Java mỗi tối.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String second = memoryChatClient.prompt()
    .user("Tôi đã nói có bao nhiêu phút học mỗi tối?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Giá trị `ChatMemory.CONVERSATION_ID` là tham số gắn các yêu cầu với đúng lịch sử. Lượt sau có thể sử dụng dữ kiện từ lượt trước khi chúng vẫn còn trong bộ nhớ cửa sổ.

Trong ứng dụng nhiều người dùng, **conversationId phải đi kèm kiểm tra quyền sở hữu và giới hạn theo tenant/user**. Không để client nhập tùy ý ID của người khác rồi đọc dữ liệu. Việc có JDBC không tự bổ sung cơ chế xác thực hoặc phân quyền.

## 8. Kiểm tra lưu bền vững bằng API repository

Bạn có thể xác minh repository hoạt động **không cần gọi mô hình**. Ví dụ đơn giản dưới đây dựa trên `ChatMemoryRepository` đã cấu hình là JDBC:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class MemoryReadWriteExample {

    private final ChatMemoryRepository repository;

    public MemoryReadWriteExample(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public void writeSample() {
        repository.saveAll("verify-jdbc-001", List.of(
            new UserMessage("Tôi đang học Spring AI."),
            new AssistantMessage("Ta bắt đầu từ ChatMemory.")
        ));
    }

    public void readSample() {
        List<Message> messages =
            repository.findByConversationId("verify-jdbc-001");

        System.out.println("Số message: " + messages.size());
        messages.forEach(message ->
            System.out.println(message.getMessageType())
        );
    }
}
~~~

**Quy trình kiểm chứng:**

1. Chạy `writeSample()` đúng một lần sau khi database và schema sẵn sàng.
2. Chạy `readSample()`: kỳ vọng có **2 message** với vai trò **USER** rồi **ASSISTANT**.
3. Dừng hẳn tiến trình ứng dụng, giữ nguyên database.
4. Khởi động lại, tạo repository bean với **cùng DataSource** và chạy **chỉ `readSample()`**: vẫn kỳ vọng đọc lại được 2 message.
5. Đổi `conversationId` sang một ID chưa lưu: danh sách kết quả phải rỗng đối với tình huống không có dữ liệu.
6. Có thể kiểm tra bằng công cụ SQL để xác nhận các bản ghi tồn tại ở database/schema đúng, nhưng tránh in nội dung riêng tư vào log.

Nếu tạo đối tượng `InMemoryChatMemoryRepository` mới thay cho JDBC ở bước 4, dữ liệu sẽ không được khôi phục vì đối tượng RAM và PostgreSQL là hai nơi lưu khác nhau.

### Quan hệ giữa saveAll và ChatMemory.add

`ChatMemoryRepository.saveAll(id, messages)` **thay thế toàn bộ danh sách thông điệp hiện có** của conversation ID tương ứng. Nó không có hợp đồng append từng message.

Khi muốn áp dụng chính sách cửa sổ, ưu tiên:

~~~java
chatMemory.add(conversationId, List.of(
    new UserMessage("Tôi muốn học thêm về Vector Store.")
));
~~~

`ChatMemory` quyết định cách kết hợp thông điệp mới với lịch sử và ghi vào repository. Nếu tự gọi `repository.saveAll(id, List.of(newMessage))`, bạn có thể làm mất các message cũ.

| Việc cần làm | API phù hợp |
|---|---|
| Đọc các message đã lưu | `repository.findByConversationId(id)` |
| Liệt kê conversation ID đã lưu | `repository.findConversationIds()` |
| Ghi thay thế toàn bộ danh sách | `repository.saveAll(id, messages)` |
| Xóa lịch sử một conversation | `repository.deleteByConversationId(id)` |
| Thêm message qua chính sách bộ nhớ | `chatMemory.add(id, messages)` |
| Đọc bộ nhớ dùng cho prompt | `chatMemory.get(id)` |

Cần phân biệt dữ liệu repository còn lưu với toàn bộ lịch sử người dùng từng thấy: nếu `MessageWindowChatMemory` đã loại message cũ theo `maxMessages`, việc đọc JDBC repository không tự phục hồi được message đã bị xóa.

## 9. So sánh builder và auto-configuration

| Tiêu chí | Cấu hình tự động | Builder thủ công |
|---|---|---|
| Nguồn tạo repository bean | Starter Spring AI và điều kiện auto-configuration | Lớp `@Configuration` của ứng dụng |
| Kết nối DB | DataSource từ Spring Boot | Có thể dùng DataSource hoặc JdbcTemplate do ứng dụng cung cấp |
| Chọn dialect | Thường xác định theo DataSource | Có thể truyền dialect tường minh |
| Số dòng code | Ít | Nhiều hơn nhưng chủ động |
| Quản lý schema | Có các thuộc tính khởi tạo schema khi dùng starter | Builder tự nó không chạy migration; cần bảo đảm schema sẵn sàng |
| Tùy biến ChatMemory | Có thể khai báo ChatMemory riêng, ví dụ maxMessages | Tạo ChatMemory từ repository tự xây dựng |
| Khi nào nên dùng | Ứng dụng Spring Boot chuẩn, cấu hình DB thông thường | Hệ thống cần tùy chỉnh kết nối, dialect, transaction hoặc vòng đời bean |

**Kết quả cần giống nhau:** cả hai tạo được `JdbcChatMemoryRepository` tương thích với `ChatMemoryRepository`; phần còn lại của ứng dụng nên phụ thuộc abstraction phù hợp.

Khi dùng builder, API của các phiên bản Spring AI 1.x còn hỗ trợ truyền `transactionManager(...)` nếu ứng dụng cần kiểm soát giao dịch; không nên tự thêm cấu hình giao dịch tùy ý nếu chưa biết DataSource và PlatformTransactionManager thực tế.

## 10. Lỗi thường gặp

### Lỗi 1: Repository vẫn là InMemory

**Biểu hiện:** ứng dụng trả lời đúng ở một phiên nhưng mất lịch sử sau restart.

**Kiểm tra:** dependency JDBC memory starter đã vào classpath chưa; có DataSource dùng được không; bean nào đang được inject; có tự tạo InMemoryChatMemoryRepository ở nơi khác không; `ChatMemory` thực tế đang tham chiếu repository nào.

### Lỗi 2: Bảng chưa được tạo

**Biểu hiện:** SQL báo bảng `SPRING_AI_CHAT_MEMORY` không tồn tại.

**Kiểm tra:** `initialize-schema`, môi trường PostgreSQL so với embedded, migration Flyway/Liquibase, schema mặc định, quyền DDL/DML, đường dẫn script của đúng phiên bản.

### Lỗi 3: Dialect không khớp hệ CSDL

**Biểu hiện:** lỗi cú pháp SQL hoặc lỗi đặc thù driver.

**Kiểm tra:** tên và phiên bản database, JDBC URL, dialect được chọn. Với builder, truyền dialect phù hợp; với auto-configuration, kiểm tra phát hiện dialect và sự hỗ trợ của phiên bản Spring AI đang chạy.

### Lỗi 4: Không nhớ lượt trước dù có bảng JDBC

**Biểu hiện:** bảng có message, nhưng câu trả lời của ChatClient không dùng lịch sử.

**Kiểm tra:** Advisor có gắn với đúng ChatClient, dùng `ChatMemory` và `JdbcChatMemoryRepository` đúng instance, conversation ID có ổn định qua các lượt, các message liên quan còn nằm trong cửa sổ hay không.

### Lỗi 5: Mất message hoặc ghi đè trong xử lý đồng thời

**Biểu hiện:** hai yêu cầu gần nhau dùng cùng conversation ID nhưng một phần lịch sử không còn.

**Nguyên nhân có thể:** `saveAll` thực hiện ghi thay thế; nhiều luồng cùng đọc danh sách cũ rồi ghi danh sách mới có thể tạo điều kiện mất cập nhật.

**Hướng xử lý:** kiểm tra chính sách giao dịch, serialize thao tác theo conversation ID nếu cần và xác định chiến lược xử lý cạnh tranh phù hợp cho nhiều instance.

### Lỗi 6: Lưu sai loại message

Ở API chat memory repository truyền thống, **tool call message không được bảo toàn đầy đủ** trong một số phiên bản/triển khai JDBC memory. Nếu ứng dụng sử dụng tool calling, phải thử round-trip của `AssistantMessage` có tool call và `ToolResponseMessage` trên đúng phiên bản thư viện. Trong Spring AI hiện đại, tài liệu khuyến nghị **Session Memory JDBC repository** để lưu đầy đủ các loại message.

## 11. Lưu ý về quyền riêng tư, chi phí và bộ nhớ ngữ nghĩa

**Quyền riêng tư.** Nội dung chat có thể chứa dữ liệu cá nhân hoặc nghiệp vụ. Sử dụng tài khoản database có quyền tối thiểu, bảo vệ kết nối, thiết lập chính sách backup/retention/xóa và kiểm soát ai có thể truy xuất từng conversation ID. Xóa bản ghi từ repository không đồng nghĩa tự xóa bản sao trong log, cache hoặc Vector Store.

**Chi phí và độ trễ.** JDBC thêm thao tác I/O nhưng lưu được qua restart. Mọi lần tái chèn nhiều message vào prompt có thể làm tăng token và thời gian xử lý. `maxMessages` chỉ giới hạn **số message**, không giới hạn token. Cần quan sát tải DB, kết nối, token và độ trễ khi tăng số lượt hội thoại.

**Tính nhất quán.** Dữ liệu cũ có thể không còn đúng ("trước đây có 30 phút, nay có 60 phút mỗi tối"). Lưu bền vững không tự phân xử đâu là dữ kiện mới nhất. Khi xây dựng hồ sơ sở thích hoặc quyết định lâu dài, cần quy tắc cập nhật và xác định nguồn dữ kiện.

**Bộ nhớ ngữ nghĩa.** Vector Store dùng cho truy xuất thông tin liên quan từ lịch sử dài hoặc tài liệu bên ngoài. `JdbcChatMemoryRepository` **không tự nhúng vector, tạo embedding hoặc tìm kiếm tương đồng**. Nếu tích hợp semantic memory, cần một cơ chế riêng để ghi, truy vấn, lọc theo chủ sở hữu và kiểm tra thời điểm của dữ liệu. Sau đó Advisor hoặc logic ứng dụng mới đưa kết quả truy xuất vào prompt.

## 12. Bài tập thực hành

### Bài tập A — Auto-configuration

Dùng Spring Boot với PostgreSQL, Spring AI JDBC memory starter và JDBC driver. Thiết lập kết nối bằng biến môi trường. Trong môi trường thử nghiệm do bạn kiểm soát, cho Spring khởi tạo schema. Inject `ChatMemoryRepository` và xác nhận bean dùng JDBC, sau đó ghi và đọc hai message theo một conversation ID. Khởi động lại ứng dụng và đọc mà không ghi lại.

**Tiêu chí đạt:** cùng database và conversation ID vẫn trả lại dữ liệu sau restart; đổi sang ID chưa lưu không nhận các message trước đó.

### Bài tập B — Builder

Thay auto-configuration bằng phương án bean thủ công dùng `JdbcTemplate` cùng `PostgresChatMemoryRepositoryDialect`. Bảo đảm bảng đã có trước khi chạy, rồi lặp lại thao tác đọc/ghi. Thử builder dùng `DataSource` để so sánh.

**Tiêu chí đạt:** hai cách tạo repository cho cùng loại kết quả và dữ liệu được giữ bền vững.

### Bài tập C — ChatClient và cửa sổ

Tạo `MessageWindowChatMemory` với `maxMessages(6)`, gắn `MessageChatMemoryAdvisor` vào ChatClient, dùng cùng conversation ID qua bốn lượt liên tiếp. Kiểm tra số message trong `ChatMemory` và trong repository. Đổi conversation ID để xác minh các cuộc trò chuyện tách biệt.

**Tiêu chí đạt:** các message trong cửa sổ phản ánh đúng chính sách giới hạn; không suy ra số message bằng số lượt; không lộ lịch sử giữa các ID.

### Câu hỏi tự kiểm tra

1. Khi nào nên dùng starter tự động, khi nào nên sử dụng `JdbcChatMemoryRepository.builder()`?
2. Builder có tự tạo bảng `SPRING_AI_CHAT_MEMORY` khi thiếu schema không?
3. Vì sao trên PostgreSQL, `initialize-schema: embedded` thường chưa đủ để tạo bảng?
4. Có repository JDBC rồi, vì sao ChatClient vẫn có thể quên một lượt cũ?
5. `saveAll(id, List.of(message))` có phải cách append thông điệp an toàn không?
6. Cần kiểm tra gì để người dùng A không truy xuất lịch sử của người dùng B?
7. Khi nào nên dùng kho transcript riêng hoặc Vector Store thay vì chỉ tăng `maxMessages`?

## 13. Tổng kết

`JdbcChatMemoryRepository` là triển khai `ChatMemoryRepository` lưu thông điệp hội thoại bằng JDBC vào hệ CSDL quan hệ. Bạn có thể để **Spring Boot cấu hình tự động bằng JDBC memory starter** hoặc **tạo bean thủ công qua builder với JdbcTemplate/DataSource và dialect**. Cả hai cách đều cần DataSource hoạt động, schema đúng phiên bản, conversation ID ổn định và cơ chế phân quyền phù hợp.

Repository giải quyết lưu/truy xuất; `ChatMemory` quyết định giữ bao nhiêu message và `MessageChatMemoryAdvisor` đưa lịch sử vào ChatClient. Lưu bền vững không thay thế cho chính sách cửa sổ, quản lý token, xử lý cập nhật đồng thời hoặc bảo vệ dữ liệu nhạy cảm. Với dự án nâng cấp lên Spring AI 2.1+, cần theo dõi lộ trình chuyển API chat memory cũ sang Session Memory.

### Tài liệu tham khảo

- [Spring AI 1.0 Reference — Chat Memory / JdbcChatMemoryRepository](https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html): starter, ví dụ auto-configuration/builder, schema initialization và dialect.
- [Spring AI 1.1.4 API — JdbcChatMemoryRepository.Builder](https://docs.spring.io/spring-ai/docs/1.1.4/api/org/springframework/ai/chat/memory/repository/jdbc/JdbcChatMemoryRepository.Builder.html): các phương thức `jdbcTemplate`, `dataSource`, `dialect`, `transactionManager`.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): tài liệu phiên bản hiện hành và lộ trình chuyển sang Session Memory.

