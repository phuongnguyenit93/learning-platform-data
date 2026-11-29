# Thiết lập starter JDBC và nguồn dữ liệu cho bộ nhớ hội thoại

Ứng dụng chat chạy thử trên máy cá nhân có thể lưu lịch sử trong RAM. Tuy nhiên, khi tiến trình Spring Boot khởi động lại, phần bộ nhớ này sẽ mất. Khi ứng dụng phục vụ nhiều người dùng hoặc cần duy trì ngữ cảnh qua nhiều lần triển khai, ta thường cần một kho dữ liệu bền vững. **JdbcChatMemoryRepository** của Spring AI cung cấp cách lưu thông điệp hội thoại vào cơ sở dữ liệu quan hệ thông qua JDBC.

Đây là bài học thuộc chương **Lưu trữ JDBC** của module **SPRING_AI_MEMORY_ADVISORS**. Bài tập trung vào **chọn starter JDBC**, **cấu hình DataSource** và **khởi tạo schema** để ChatMemory đọc/ghi thông điệp lâu dài. Từ nền tảng đó, **ChatClient** và **MessageChatMemoryAdvisor** có thể tiếp tục sử dụng lịch sử theo conversation ID. Các chủ đề giới hạn cửa sổ, truy xuất ngữ nghĩa bằng Vector Store, quyền riêng tư, chi phí và tính nhất quán đều liên quan trực tiếp tới quyết định lưu trữ này.

## 1. Mục tiêu học tập

Sau bài học, bạn sẽ có thể:

1. Giải thích vì sao bộ nhớ JDBC cần cả **ChatMemoryRepository** và **DataSource**.
2. Thêm đúng **Spring AI JDBC Chat Memory Repository starter** và JDBC driver vào dự án Maven.
3. Cấu hình kết nối PostgreSQL bằng các thuộc tính **spring.datasource.***, tách thông tin xác thực khỏi mã nguồn.
4. Chọn chính sách tạo bảng bằng **spring.ai.chat.memory.repository.jdbc.initialize-schema** cho môi trường phát triển và production.
5. Tạo **MessageWindowChatMemory** sử dụng repository JDBC được Spring Boot tự cấu hình và gắn vào ChatClient qua Advisor.
6. Kiểm tra việc ghi/đọc hội thoại trước và sau khi khởi động lại ứng dụng.
7. Nhận diện lỗi driver, kết nối, schema, bean trùng và các rủi ro dữ liệu khi nhiều request truy cập cùng cuộc hội thoại.

Bạn nên biết Spring Boot, Maven, cấu hình YAML, JDBC, cơ sở dữ liệu quan hệ và khái niệm conversation ID.

## 2. Vai trò của JDBC trong kiến trúc bộ nhớ Spring AI

~~~mermaid
flowchart TD
    U["Người dùng: conversationId + câu hỏi"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"Đọc / bổ sung message"| M["ChatMemory<br/>MessageWindowChatMemory"]
    M <-->|"saveAll / findByConversationId / delete"| R["ChatMemoryRepository<br/>JdbcChatMemoryRepository"]
    R --> J["Spring JDBC / DataSource"]
    J --> DB[("PostgreSQL<br/>SPRING_AI_CHAT_MEMORY")]
    A <--> L["ChatModel + nhà cung cấp mô hình"]
    A --> C
    C --> U
~~~

| Thành phần | Trách nhiệm | Cấu hình tiêu biểu |
|---|---|---|
| **ChatModel** | Gọi mô hình AI và nhận phản hồi | Starter mô hình, API key, tên mô hình |
| **ChatClient** | Tạo lời gọi chat và kết nối Advisor | Bean ChatClient |
| **MessageChatMemoryAdvisor** | Lấy và lưu ngữ cảnh hội thoại theo conversation ID | Bean ChatMemory |
| **MessageWindowChatMemory** | Quản lý cửa sổ message gần nhất | maxMessages |
| **JdbcChatMemoryRepository** | Lưu/truy xuất message vào database | JDBC repository starter |
| **DataSource** | Quản lý kết nối JDBC tới database | URL, username, password, connection pool |
| **Database schema** | Định nghĩa bảng và cột lưu message | SQL khởi tạo hoặc Flyway/Liquibase |

**Hai starter có mục tiêu khác nhau:** starter mô hình giúp ứng dụng gọi AI, còn starter JDBC memory repository giúp lưu lịch sử. Thay nhà cung cấp mô hình không buộc bạn đổi cách lưu message. Ngược lại, chuyển từ RAM sang JDBC không đòi hỏi viết lại logic gọi ChatClient khi các thành phần phụ thuộc vào interface chung.

### 2.1. JDBC repository không phải cơ sở dữ liệu Vector Store

JDBC memory repository tập trung vào **các thông điệp trong một conversation**: lưu, lấy và xóa message theo ID. Vector Store phục vụ **truy xuất dữ liệu liên quan theo ngữ nghĩa** (chẳng hạn kiến thức dài hạn hoặc tài liệu tham khảo). Dù hai hệ thống có thể cùng dùng một máy chủ PostgreSQL, bảng lưu message và chỉ mục vector là những cấu trúc dữ liệu, API và chính sách truy cập khác nhau.

## 3. Chọn các dependency Maven

Ví dụ sử dụng một dự án Spring Boot đã chọn phiên bản Spring AI tương thích. Ta dùng **Spring AI BOM** để quản lý phiên bản của các artifact Spring AI. Ví dụ dưới đây tập trung vào những dependency cần thiết, không phải toàn bộ tệp pom.xml.

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- Tự cấu hình JDBC ChatMemoryRepository -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
    </dependency>

    <!-- JDBC driver tương ứng với PostgreSQL -->
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Ví dụ ứng dụng sử dụng OpenAI làm ChatModel -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <!-- Nếu muốn cung cấp REST endpoint để thực hành -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

Thuộc tính **spring-ai.version** phải được khai báo trong phần properties hoặc cơ chế quản lý phiên bản của dự án. Chọn bản Spring AI được tài liệu xác nhận tương thích với bản Spring Boot đang sử dụng; không tự trộn nhiều dòng phiên bản Spring AI trong cùng một dự án.

Điểm cần nhớ:

- **spring-ai-starter-model-chat-memory-repository-jdbc** là starter cho JDBC chat memory repository.
- **postgresql** cung cấp JDBC driver để DataSource có thể kết nối PostgreSQL.
- **spring-ai-starter-model-openai** chỉ là ví dụ cho phần gọi mô hình. Nếu dùng Ollama hay nhà cung cấp khác, thay model starter và cấu hình riêng; phần JDBC vẫn có thể giữ nguyên.
- Starter JDBC memory repository tích hợp thành phần JDBC cần thiết; tránh thêm cấu hình hoặc dependency trùng lặp khi ứng dụng đã có chúng.

**Lưu ý phiên bản:** artifact, Java package và schema đã có thay đổi qua các thế hệ Spring AI. Ví dụ ở đây theo hướng tích hợp **ChatMemoryRepository** của Spring AI 1.x và các phiên bản sau còn hỗ trợ API này. Đối chiếu tài liệu đúng phiên bản và migration notes trước khi nâng cấp; đặc biệt các bản 2.x có thay đổi cấu trúc schema, trong đó có thông tin thứ tự message.

## 4. Chuẩn bị PostgreSQL cho môi trường học tập

Bạn cần một PostgreSQL instance đang chạy, một database và một tài khoản được cấp quyền thích hợp. Với máy phát triển, có thể dùng container PostgreSQL. Ví dụ tệp Docker Compose **chỉ phục vụ local development**:

~~~yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: spring_ai_memory
      POSTGRES_USER: memory_dev
      POSTGRES_PASSWORD: memory_dev_only
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - memory_pg_data:/var/lib/postgresql/data

volumes:
  memory_pg_data:
~~~

Sau khi lưu cấu hình Compose tại một thư mục thử nghiệm ngoài ví dụ này, có thể khởi động dịch vụ bằng lệnh:

~~~bash
docker compose up -d postgres
~~~

Các giá trị **memory_dev** và **memory_dev_only** chỉ là tài khoản/mật khẩu demo; không dùng chúng cho dữ liệu thật. Binding vào **127.0.0.1** giới hạn cổng công khai ở máy local. Trong sản phẩm thực tế, sử dụng secret manager, cấu hình mạng kín, TLS khi phù hợp và quyền tài khoản DB tối thiểu.

Với Docker Compose chạy ứng dụng và database trong **hai service cùng network**, hostname JDBC sẽ là tên service (chẳng hạn **postgres**) thay vì **localhost**. Với ứng dụng Spring Boot chạy trên máy host, URL thông thường là **jdbc:postgresql://localhost:5432/spring_ai_memory**.

## 5. Cấu hình DataSource và JDBC memory repository

### 5.1. DataSource thuộc Spring Boot

**application.yml** trong ví dụ:

~~~yaml
spring:
  datasource:
    url: ${CHAT_MEMORY_DB_URL:jdbc:postgresql://localhost:5432/spring_ai_memory}
    username: ${CHAT_MEMORY_DB_USER:memory_dev}
    password: ${CHAT_MEMORY_DB_PASSWORD}
    driver-class-name: org.postgresql.Driver

  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: embedded
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

Giải thích các nhóm thuộc tính:

| Property | Vai trò |
|---|---|
| **spring.datasource.url** | URL JDBC, gồm máy chủ, cổng và tên database |
| **spring.datasource.username** | Tên tài khoản kết nối DB |
| **spring.datasource.password** | Mật khẩu DB, đọc từ môi trường/secret manager |
| **spring.datasource.driver-class-name** | Driver JDBC; có thể được suy ra từ URL khi dependency thích hợp hiện diện |
| **spring.ai.chat.memory.repository.jdbc.initialize-schema** | Quy tắc tự khởi tạo bảng cho JDBC memory repository |
| **spring.ai.openai.*** | Cấu hình **mô hình AI**, độc lập với cấu hình DB |

**CHAT_MEMORY_DB_PASSWORD** không có giá trị mặc định trong ví dụ. Bạn phải cấp biến này ở môi trường chạy. Tương tự, **OPENAI_API_KEY** và **OPENAI_CHAT_MODEL** là dữ liệu của phần mô hình; nếu chỉ kiểm tra repository qua code, không cần khởi tạo và gọi một ChatModel thật.

Để tránh đưa secret vào version control, **không lưu mật khẩu thật trong application.yml**. Spring Boot có thể lấy mật khẩu từ biến môi trường, secret manager hoặc cơ chế cấu hình tập trung được tổ chức kiểm soát quyền.

### 5.2. Khởi tạo schema: embedded, always hay never?

Spring AI JDBC memory repository cung cấp property **spring.ai.chat.memory.repository.jdbc.initialize-schema**. Ba giá trị thường được hỗ trợ:

| Giá trị | Ý nghĩa | Khi nào dùng |
|---|---|---|
| **embedded** | Chạy khởi tạo schema theo chế độ mặc định đối với database nhúng được hỗ trợ | Phù hợp cho demo với embedded database |
| **always** | Chủ động chạy SQL schema khi ứng dụng khởi động | Có thể dùng trong môi trường dev/test đã kiểm soát |
| **never** | Không tự chạy SQL tạo bảng khi khởi động | Nên dùng khi schema được quản lý bằng Flyway/Liquibase hoặc DBA |

**Điểm dễ nhầm:** đối với PostgreSQL là cơ sở dữ liệu ngoài, **embedded** không có nghĩa Spring AI sẽ luôn tự tạo bảng. Vì vậy, cấu hình ở mục 5.1 chỉ minh họa giá trị mặc định; để thực hành trên một database PostgreSQL hoàn toàn mới, bạn phải chủ động chọn một trong hai hướng dưới đây.

**Phương án A — Dùng initialization tự động ở môi trường phát triển:**

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
~~~

Với cấu hình này, ứng dụng sẽ dùng SQL schema dành cho nền tảng đã nhận diện để tạo bảng memory. Người dùng DB cần có quyền DDL phù hợp. Chỉ dùng cách này trong môi trường đã kiểm soát, sau khi hiểu việc khởi tạo lại schema có an toàn với database hiện có hay không.

**Phương án B — Quản lý schema bằng migration ở production:**

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

Khi đặt **never**, một công cụ như Flyway/Liquibase hoặc quy trình vận hành DB phải tạo bảng trước khi repository bắt đầu ghi message. **Không tự viết schema chỉ dựa vào tên cột đoán được.** Hãy lấy SQL chuẩn của đúng phiên bản Spring AI và database dialect, đặt vào migration được review, rồi áp dụng theo thứ tự triển khai.

Tài liệu chính thức mô tả bảng mặc định **SPRING_AI_CHAT_MEMORY** cùng script tương ứng từng hệ database. Định nghĩa cột, thứ tự và metadata phụ thuộc phiên bản; thay đổi phiên bản Spring AI có thể cần migration. Chẳng hạn, ghi chú nâng cấp 2.0 đề cập **sequence_id** để xác định thứ tự message.

### 5.3. Khi nào cần property schema và platform?

Ngoài **initialize-schema**, Spring AI có thể hỗ trợ:

~~~properties
spring.ai.chat.memory.repository.jdbc.schema=classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql
# platform thường được tự suy ra; chỉ ghi đè nếu thực sự cần
# spring.ai.chat.memory.repository.jdbc.platform=postgresql
~~~

**schema** chỉ vị trí file SQL khởi tạo; **platform** dùng để thay placeholder **@@platform@@** khi chọn script theo hệ quản trị DB. Trong trường hợp tiêu chuẩn, để framework nhận diện platform thường đơn giản hơn cấu hình cố định. Nếu ghi đè đường dẫn schema, cần đảm bảo file thật sự tồn tại trong classpath của phiên bản đang chạy.

Đừng nhầm các thuộc tính JDBC repository này với **spring.sql.init.*** của Spring Boot; hai nhóm có nhiệm vụ cấu hình khác nhau và có thể chạy khởi tạo độc lập nếu cùng bật.

## 6. Tách cấu hình theo môi trường

Một tổ chức thực tế có thể dùng ba lớp:

~~~text
application.yml             # Cấu hình chung, hạn chế bí mật
application-local.yml       # DB cục bộ, chế độ schema cho học tập
application-prod.yml        # DB production, schema qua migration
~~~

**application.yml** có thể chứa cấu hình ứng dụng riêng:

~~~yaml
app:
  chat:
    memory:
      max-messages: 20
~~~

Đây là **property do ứng dụng định nghĩa**, không phải khóa Spring AI mặc định. Sau đó sử dụng **@ConfigurationProperties** để đọc giá trị cho MessageWindowChatMemory.

**application-local.yml** (minh họa):

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/spring_ai_memory
    username: memory_dev
    password: ${CHAT_MEMORY_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
~~~

**application-prod.yml** (minh họa):

~~~yaml
spring:
  datasource:
    url: ${CHAT_MEMORY_DB_URL}
    username: ${CHAT_MEMORY_DB_USER}
    password: ${CHAT_MEMORY_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

Ở production, cần thêm quy trình migration và quản lý secret. Không để các mật khẩu thật hay thông tin kết nối nội bộ bị ghi vào log.

## 7. Tạo ChatMemory dùng JDBC repository

Khi starter JDBC và DataSource được cấu hình đúng, Spring Boot có thể tự cấu hình bean triển khai **ChatMemoryRepository** cho JDBC. Bạn có thể tiêm bean này vào **MessageWindowChatMemory** qua interface.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }
}
~~~

Lưu ý:

- **ChatMemoryRepository** được tiêm từ Spring Context. Nếu starter JDBC đã tạo bean, **không khai báo thêm InMemoryChatMemoryRepository một cách vô ý**.
- **MessageWindowChatMemory** giới hạn số message gần nhất. Lưu JDBC giúp những message *còn trong cửa sổ* sống qua việc restart, nhưng không biến nó thành kho transcript đầy đủ.
- Nếu có nhiều bean ChatMemoryRepository, phải xác định rõ bean sử dụng (chẳng hạn bằng **@Qualifier** hoặc cấu hình chọn implementation). Không mặc định rằng Spring sẽ tự chọn JDBC.
- Code trên cố định **20 message** để dễ học. Ứng dụng có thể đọc con số này từ property riêng như **app.chat.memory.max-messages**.

### 7.1. Gắn vào ChatClient qua Advisor

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

**ChatModel** được cung cấp bởi model starter. Phần ChatClient không phải biết JDBC URL, mật khẩu DB hay tên bảng lưu memory; nó chỉ dùng **ChatMemory**.

### 7.2. Dịch vụ chat dùng conversation ID

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class MemoryChatService {

    private final ChatClient chatClient;

    public MemoryChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String message) {
        return chatClient.prompt()
                .user(message)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
~~~

Ví dụ này giả định **conversationId** đã được xác thực và kiểm tra quyền trước khi gọi dịch vụ. Trong hệ thống thật, người dùng không được phép đọc hoặc bổ sung nội dung cho một conversation ID chỉ bằng cách biết chuỗi ID đó.

Việc nối **MessageChatMemoryAdvisor** đã đảm nhiệm tích hợp bộ nhớ trong lời gọi ChatClient theo contract của phiên bản tương ứng. Nếu bạn còn tự ghi **memory.add(...)** cho cùng lượt tại tầng controller/service, lịch sử có thể bị trùng. Cần chọn một nơi chịu trách nhiệm ghi.

## 8. Kiểm chứng repository mà chưa cần gọi mô hình

Để tách việc kiểm tra **kết nối và lưu trữ** khỏi API mô hình, có thể dùng một thành phần nội bộ thực hiện thao tác với **ChatMemory** trực tiếp. Ví dụ dưới đây mô tả một phép thử logic; phần setup Spring Context ở mục 7 phải chạy với database test.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.stereotype.Component;

@Component
public class MemoryStorageProbe {

    private final ChatMemory memory;
    private final ChatMemoryRepository repository;

    public MemoryStorageProbe(
            ChatMemory memory,
            ChatMemoryRepository repository) {
        this.memory = memory;
        this.repository = repository;
    }

    public void writeSample() {
        memory.add("storage-demo-01", List.of(
                new UserMessage("Tôi đang học Spring AI."),
                new AssistantMessage("Tôi có thể hỗ trợ bạn.")
        ));
    }

    public void verifySample() {
        var messages = memory.get("storage-demo-01");
        if (messages.size() != 2) {
            throw new IllegalStateException(
                    "Lich su khong dung so luong: " + messages.size()
            );
        }

        if (!repository.findConversationIds()
                .contains("storage-demo-01")) {
            throw new IllegalStateException(
                    "Khong tim thay conversation ID"
            );
        }
    }
}
~~~

**Không gọi writeSample() mỗi lần khởi động khi kiểm tra khả năng tồn tại qua restart**. Nếu startup tự ghi lại mẫu, bạn sẽ không phân biệt được dữ liệu được lưu bền vững với dữ liệu mới được tạo. Hãy chạy thao tác ghi **một lần**, dừng hẳn ứng dụng, khởi động lại với **cùng database và credentials**, rồi chỉ chạy bước đọc/xác minh. Với một app thật, nên đưa hai thao tác này vào hai endpoint quản trị chỉ dành cho môi trường test hoặc hai lệnh/test phase rõ ràng.

### 8.1. Kịch bản kiểm chứng bền vững

1. Tạo một database test rỗng và cấu hình schema thích hợp.
2. Chạy ứng dụng với starter JDBC; xác nhận ứng dụng tạo hoặc tìm thấy bảng memory.
3. Ghi hai message với **conversation ID = storage-demo-01**.
4. Đọc lại ID và message trong **cùng tiến trình** để xác nhận ghi/đọc.
5. **Dừng tiến trình**; giữ nguyên PostgreSQL và volume dữ liệu.
6. Khởi động lại ứng dụng, dùng **cùng DataSource** và chỉ đọc **storage-demo-01**.
7. Kiểm tra message vẫn còn, đúng thứ tự và không bị ghi trùng.

Kết quả mong đợi là dữ liệu còn tồn tại sau khi restart ứng dụng. Với **InMemoryChatMemoryRepository**, cùng kịch bản này sẽ không giữ lại lịch sử sau khi tiến trình mất, trừ khi bạn đã có một cơ chế ghi khác.

### 8.2. Kiểm tra bảng trên PostgreSQL

Nếu kết nối bằng psql và đã có quyền đọc, có thể xác nhận bảng:

~~~sql
SELECT COUNT(*) FROM SPRING_AI_CHAT_MEMORY;
~~~

Tên bảng và số lượng dòng cần được đối chiếu với **schema thực tế của bản Spring AI đang dùng**. Số dòng không bắt buộc bằng số lượt hội thoại: một lượt có thể có nhiều message, chính sách cửa sổ có thể xóa bớt message cũ, và các cấu hình xử lý tool message khác nhau.

Để kiểm tra đúng nội dung theo một ID, ưu tiên API **ChatMemory.get(id)** hoặc **ChatMemoryRepository.findByConversationId(id)**. Không xây ứng dụng phụ thuộc trực tiếp vào các cột nội bộ khi chưa có lý do và hợp đồng schema ổn định.

## 9. Tránh các lỗi thiết lập thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| **No suitable driver** hoặc không tìm thấy driver | Chưa thêm JDBC driver PostgreSQL hoặc dependency bị thiếu ở runtime | Kiểm tra Maven dependencies, scope và classpath |
| **Connection refused** | PostgreSQL chưa chạy, sai hostname/port, container chưa sẵn sàng | Kiểm tra kết nối DB từ đúng môi trường ứng dụng |
| **Authentication failed** | Sai username/password hoặc thiếu quyền | Kiểm tra secret và user DB, không in mật khẩu vào log |
| **relation/table does not exist** | PostgreSQL chưa có bảng; **initialize-schema=embedded/never** không tạo bảng | Chạy migration hoặc dùng **always** trong dev đã kiểm soát |
| **permission denied** | DB user thiếu quyền cần thiết | Cấp quyền trên bảng/schema theo nguyên tắc tối thiểu |
| **schema mismatch** sau nâng cấp | SQL schema của bản cũ không phù hợp bản Spring AI mới | Xem upgrade notes, migration và column mới |
| Spring báo nhiều bean **ChatMemoryRepository** | Có bean in-memory tự tạo cùng JDBC bean | Gỡ cấu hình trùng, chỉ định đúng bean |
| Chạy được nhưng restart mất dữ liệu | Vẫn đang dùng RAM hoặc đổi database/volume khi khởi động | Xác nhận loại repository, JDBC URL và volume |
| Hai cuộc chat dùng chung lịch sử | Reuse conversation ID giữa người dùng | Ràng buộc ID với user/tenant ở tầng API |
| Prompt rất dài dù dùng JDBC | JDBC chỉ là lưu trữ, không tự giới hạn token | Dùng MessageWindowChatMemory, đo token và giới hạn đầu vào |
| Dữ liệu lưu không đúng thứ tự ở nhiều request | Race condition khi đọc và ghi cùng ID | Định nghĩa xử lý tuần tự/đồng bộ theo conversation ID |

### 9.1. Các bước chẩn đoán có thứ tự

Khi ứng dụng không lưu được message, kiểm tra tuần tự **dependency → DataSource → schema → repository bean → ChatMemory bean → Advisor → conversation ID**. Mỗi tầng có lỗi riêng; không nên sửa cấu hình mô hình AI khi nguyên nhân thực tế là bảng JDBC chưa được tạo.

Nếu DataSource hoạt động nhưng ChatMemory vẫn chỉ lưu trong RAM, hãy kiểm tra cấu hình bean thực tế và dependency, nhất là trường hợp có một **@Bean InMemoryChatMemoryRepository** từ mã học thử trước đó.

## 10. Quyền riêng tư và quyền truy cập database

Lưu hội thoại lâu dài làm tăng giá trị sử dụng, đồng thời tăng lượng dữ liệu cần quản lý. Tin nhắn có thể chứa thông tin cá nhân, nội dung dự án nội bộ, mã nguồn hoặc dữ liệu nhạy cảm do công cụ truy xuất.

Một hệ thống có trách nhiệm cần xác định:

- **Quyền của người dùng:** trước khi đọc/ghi một conversation ID, kiểm tra ID thuộc user/tenant đã xác thực. Không lấy ID do client gửi làm bằng chứng sở hữu.
- **Quyền của database user:** cấp đủ quyền **SELECT/INSERT/UPDATE/DELETE** lên bảng cần thiết; tách user làm migration với user chạy ứng dụng khi phù hợp.
- **Bảo vệ đường truyền và bản sao:** cân nhắc TLS, mã hóa dữ liệu lưu trữ, sao lưu và kiểm soát truy cập backup theo chính sách hệ thống.
- **Thời hạn lưu và xóa:** phân biệt xóa cửa sổ ChatMemory với xóa transcript, audit log, cache, bản sao lưu và dữ liệu Vector Store nếu có.
- **Giảm dữ liệu không cần thiết:** tránh lưu secret/API key trong message; kiểm soát log SQL, request body và tracing để không lộ nội dung hội thoại.
- **Quyền quản trị:** phương thức liệt kê ID trong repository không tự lọc theo người dùng; endpoint quản trị phải có phân quyền riêng.

JDBC chỉ là cơ chế lưu trữ. Nó không tự triển khai xác thực, phân quyền người dùng, chính sách retention hoặc mã hóa cấp ứng dụng.

## 11. Tính nhất quán, hiệu năng và chi phí

### 11.1. Đồng thời theo conversation ID

Hai request cùng xử lý một conversation ID có thể cùng đọc lịch sử cũ, sau đó ghi những tập message khác nhau. Tùy repository và cách điều phối, lần ghi sau có thể làm mất dữ liệu cập nhật của lần ghi trước hoặc đảo thứ tự. **Việc dùng JDBC không tự động bảo đảm cả một lượt chat là giao dịch nguyên tử từ đọc lịch sử tới gọi ChatModel rồi ghi phản hồi**.

Đối với ứng dụng cần tính đúng đắn cao, cân nhắc điều phối tuần tự theo conversation ID, cơ chế phiên bản/khóa phù hợp, idempotency cho retry và kiểm thử hai request đồng thời. Với streaming hoặc tool call, định nghĩa lúc nào một message/turn được xem là hoàn chỉnh trước khi lưu.

### 11.2. Quản lý kích thước và chi phí

Chi phí JDBC liên quan đến số message, độ lớn payload, truy vấn, chỉ mục, connection pool, backup và dung lượng lưu. Chi phí mô hình AI lại liên quan tới token đầu vào/đầu ra và các lời gọi mô hình. Hai nhóm chi phí cần được theo dõi **riêng**.

**MessageWindowChatMemory.maxMessages(20)** giới hạn số message theo chính sách cửa sổ; nó không phải giới hạn 20 lượt và không bảo đảm prompt dưới 20 token. Nếu có một message chứa hàng nghìn dòng code, vẫn cần cơ chế đo token, giới hạn input hoặc tóm tắt.

### 11.3. Cân nhắc vận hành

| Quyết định | Tác động | Gợi ý |
|---|---|---|
| Repository RAM hay JDBC | Có giữ lịch sử sau restart hay không | JDBC khi cần persistence hoặc nhiều instance |
| Tự tạo schema hay migration | Quyền DDL, kiểm soát nâng cấp | Dev có thể dùng always; production dùng migration và never |
| Kích thước cửa sổ message | Chi phí prompt và độ dài ngữ cảnh | Đo bằng dữ liệu hội thoại thực tế |
| Connection pool | Độ trễ và số kết nối DB | Theo dõi pool, giới hạn theo tải và khả năng DB |
| Vòng đời conversation | Dung lượng, khả năng xóa và compliance | Thiết kế retention và xóa dữ liệu có kiểm soát |
| Nhiều request song song | Thứ tự và mất cập nhật | Kiểm thử đồng thời, dùng đồng bộ phù hợp |
| Nhiều instance | Tính chia sẻ dữ liệu giữa tiến trình | Dùng DataSource tới cùng một DB khi cần |

## 12. Bài thực hành

### Bài 1 — Thiết lập PostgreSQL cho bộ nhớ

Tạo database test **spring_ai_memory**, thêm JDBC starter, PostgreSQL driver và cấu hình **spring.datasource.***. Chọn **initialize-schema=always** cho local. Khởi động ứng dụng, kiểm tra kết nối và sự xuất hiện của bảng memory.

**Tiêu chí đạt:** không còn lỗi driver, kết nối hoặc thiếu bảng; có thể lưu một message qua ChatMemory.

### Bài 2 — Kiểm chứng dữ liệu qua restart

Ghi hai cặp USER–ASSISTANT vào **storage-demo-01**. Ghi lại số message và thứ tự. Dừng ứng dụng, khởi động lại nhưng giữ database/volume, rồi đọc lại mà không tự ghi mẫu lần nữa.

**Tiêu chí đạt:** cùng conversation ID vẫn trả về lịch sử được lưu, trừ những message đã bị chính sách cửa sổ loại đi.

### Bài 3 — Chuyển từ JDBC sang RAM và so sánh

Trên môi trường test tách biệt, thay repository JDBC bằng **InMemoryChatMemoryRepository**, giữ nguyên cách ChatClient dùng ChatMemory. So sánh kết quả sau khi restart.

**Tiêu chí đạt:** giải thích được vì sao việc đổi repository không nhất thiết thay code Advisor, nhưng làm thay đổi vòng đời dữ liệu.

### Bài 4 — Thiết kế triển khai production

Chọn **initialize-schema=never**, viết kế hoạch áp dụng migration đúng phiên bản Spring AI trước khi deploy, chỉ định nơi lưu DB password, quyền của DB user, lịch sao lưu, lưu log và kiểm tra quyền conversation ID.

**Tiêu chí đạt:** có câu trả lời rõ ràng về cách tạo schema, nâng cấp schema, giữ/xóa dữ liệu và cô lập giữa các tenant.

### Bài 5 — Quan sát tranh chấp và chi phí

Thiết kế hai request đồng thời vào cùng conversation ID và mô tả nguy cơ mất cập nhật. Sau đó xét một cuộc hội thoại có 30 message, giới hạn cửa sổ 10 message, và giải thích dữ liệu nào còn là ngữ cảnh hoạt động.

**Tiêu chí đạt:** phân biệt được vấn đề nhất quán ghi JDBC, chi phí lưu trữ và chi phí token gửi mô hình.

## 13. Câu hỏi tự kiểm tra

1. JDBC memory repository starter khác model starter ở trách nhiệm nào?
2. Vì sao cần cả dependency PostgreSQL driver lẫn DataSource?
3. **spring.datasource.url** và **spring.ai.chat.memory.repository.jdbc.initialize-schema** điều khiển hai việc gì?
4. Vì sao **embedded** có thể không tạo bảng trong PostgreSQL?
5. Khi nào có thể chọn **always**, khi nào nên chọn **never**?
6. Tại sao không nên tự đoán SQL schema của Spring AI khi nâng cấp?
7. ChatClient có phải biết JDBC URL hay tên bảng memory để gọi mô hình không?
8. Vì sao cần tránh khai báo đồng thời repository RAM và JDBC mà không chọn bean rõ ràng?
9. Nếu ứng dụng restart nhưng PostgreSQL và volume không thay đổi, điều gì nên xảy ra với các message còn trong cửa sổ?
10. Vì sao JDBC không tự bảo đảm phân quyền conversation ID và không xử lý hết race condition?

## 14. Ghi nhớ

Thiết lập lưu trữ JDBC cho bộ nhớ hội thoại gồm **đúng starter JDBC memory repository**, **driver của database**, **DataSource hợp lệ** và **schema khớp phiên bản Spring AI**. Khi các thành phần này đã hoạt động, **MessageWindowChatMemory** có thể sử dụng ChatMemoryRepository bền vững; **MessageChatMemoryAdvisor** tiếp tục gắn lịch sử với ChatClient bằng conversation ID, trong khi ChatModel giữ cấu hình nhà cung cấp riêng.

Hãy kiểm chứng việc ghi/đọc **trước và sau restart**; phân biệt mục đích của **initialize-schema=always** cho thử nghiệm với **never** khi dùng migration. Trong môi trường thật, cần bổ sung phân quyền theo user/tenant, bảo mật secret và DB, chính sách lưu/xóa, kiểm soát cập nhật đồng thời, giám sát connection pool và ngân sách token. JDBC giúp ngữ cảnh hội thoại tồn tại bền vững, nhưng không tự biến cửa sổ thông điệp thành một kho transcript đầy đủ hoặc một hệ thống bộ nhớ ngữ nghĩa.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): repository JDBC, dialect, thuộc tính schema và ví dụ ChatMemory.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): các thay đổi khi nâng cấp phiên bản Spring AI.
- [Spring Boot Reference — SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html): cấu hình JDBC DataSource và kết nối cơ sở dữ liệu.
