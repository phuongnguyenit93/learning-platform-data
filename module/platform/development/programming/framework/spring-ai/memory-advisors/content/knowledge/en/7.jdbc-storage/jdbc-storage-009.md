# Khôi phục cuộc hội thoại sau khi ứng dụng khởi động lại

> **Chương:** Lưu trữ JDBC  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Trọng tâm:** Giữ và khôi phục ngữ cảnh hội thoại qua những lần dừng/khởi động ứng dụng Spring AI bằng `JdbcChatMemoryRepository`, `ChatMemory` và Memory Advisor của `ChatClient`.

## 1. Tình huống thực tế và mục tiêu học tập

Một trợ lý học Java nhận được cuộc trò chuyện:

- Lượt 1: “Tôi đang học Spring AI và muốn dùng Java 21”.
- Lượt 2: “Tôi muốn nghiên cứu thêm về ChatMemory”.

Sau đó ứng dụng được triển khai lại hoặc khởi động lại vì bảo trì. Người học quay lại và hỏi: “Tôi đã chọn phiên bản Java nào?”. Nếu lịch sử chỉ nằm trong RAM, tiến trình mới không còn những message đã tạo. Nếu lịch sử được ghi vào cơ sở dữ liệu bền vững và ứng dụng dùng lại **đúng conversation ID**, hệ thống có thể đọc lại những message còn được bộ nhớ lưu giữ, rồi đưa chúng vào prompt của lần hỏi tiếp theo.

Đây là vấn đề cần giải quyết trong bài: **khôi phục phần ngữ cảnh hội thoại đã được lưu sau khi ứng dụng Spring AI khởi động lại**.

Sau bài học, bạn sẽ có thể:

1. Giải thích vì sao `InMemoryChatMemoryRepository` mất dữ liệu theo vòng đời tiến trình và vì sao JDBC có thể phục hồi qua restart.
2. Cấu hình một `JdbcChatMemoryRepository` với PostgreSQL hoặc cơ sở dữ liệu quan hệ bền vững tương đương.
3. Phân biệt vòng đời của **ứng dụng**, **JVM**, **kết nối JDBC**, **database** và **conversation ID**.
4. Tự thực hiện thí nghiệm **ghi lịch sử → dừng ứng dụng → chạy lại → đọc lịch sử** mà không cần gọi LLM.
5. Gắn `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` vào `ChatClient` để tiếp tục cuộc hội thoại.
6. Chẩn đoán các trường hợp “có JDBC nhưng vẫn mất hội thoại”: dùng DB tạm, thiếu bảng, nhầm ID, cấu hình sai repository, thay đổi schema hoặc bị giới hạn cửa sổ.
7. Nhận diện yêu cầu bảo mật, chi phí, tính nhất quán, giới hạn với tool messages và hướng nâng cấp sang Session Memory.

## 2. Hiểu đúng “khôi phục hội thoại”

Khi ứng dụng khởi động lại, các đối tượng Java như `ChatClient`, `ChatMemory` và các bean Spring được tạo mới. Bộ nhớ RAM của tiến trình cũ không tự chuyển sang tiến trình mới. Tuy nhiên, một cơ sở dữ liệu được quản lý độc lập có thể tiếp tục giữ các hàng dữ liệu được commit.

**Khôi phục hội thoại** không có nghĩa là tiếp tục chính JVM hoặc “bật lại trí nhớ” bên trong mô hình LLM. Nó có nghĩa là:

1. Các message cần giữ đã được **lưu thành công** vào database trước khi tiến trình cũ dừng.
2. Tiến trình mới kết nối tới **cùng nguồn dữ liệu bền vững** và schema tương thích.
3. Tiến trình mới xác định **cùng conversation ID** của người dùng.
4. `ChatMemory.get(conversationId)` hoặc Memory Advisor đọc những message còn được lưu.
5. Ứng dụng đưa chúng vào prompt khi cần, giúp mô hình sử dụng lại ngữ cảnh.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Người học
    participant App1 as Ứng dụng - lần chạy 1
    participant DB as PostgreSQL bền vững
    participant App2 as Ứng dụng - lần chạy 2
    participant AI as ChatModel

    User->>App1: "Tôi dùng Java 21" (ID=C42)
    App1->>DB: Lưu message theo C42
    DB-->>App1: Ghi thành công
    Note over App1: Ứng dụng dừng / triển khai lại
    Note over DB: Database và dữ liệu vẫn tồn tại
    Note over App2: Khởi động mới, kết nối cùng DB
    User->>App2: "Tôi chọn Java mấy?" (ID=C42)
    App2->>DB: Lấy lịch sử của C42
    DB-->>App2: Message "Tôi dùng Java 21"
    App2->>AI: Prompt + lịch sử đã khôi phục
    AI-->>App2: Phản hồi có sử dụng ngữ cảnh
    App2-->>User: Trả lời
~~~

Mô hình có thể sinh câu chữ khác nhau ở từng lần chạy. **Bằng chứng kỹ thuật đáng tin cậy hơn** là kiểm tra danh sách message mà JDBC trả về sau restart, sau đó mới thử câu hỏi nối tiếp bằng LLM.

### 2.1. Điều gì được giữ, điều gì không?

| Thành phần | Sau khi Spring Boot restart | Lý do |
| --- | --- | --- |
| Bean `ChatMemory` của tiến trình cũ | Không còn | Đối tượng nằm trong bộ nhớ JVM. |
| `InMemoryChatMemoryRepository` | Không còn dữ liệu cũ | Lưu dữ liệu trong bộ nhớ tiến trình. |
| `JdbcChatMemoryRepository` | Bean được tạo lại | Bean là Java object mới nhưng có thể truy cập dữ liệu DB cũ. |
| Message đã commit trong PostgreSQL có ổ đĩa bền vững | Có thể đọc lại | Dữ liệu thuộc hệ lưu trữ độc lập và được bảo toàn. |
| Conversation ID chỉ nằm trong biến tạm | Có nguy cơ mất | Ứng dụng phải bảo quản hoặc xác định lại ID. |
| Phần lịch sử đã bị chính sách cửa sổ loại bỏ | Không tự xuất hiện lại | Repository chỉ giữ phần bộ nhớ đã được ghi. |
| Bộ nhớ ngữ nghĩa trong Vector Store riêng | Phụ thuộc kho đó | Đây là nguồn dữ liệu riêng, không tự đồng bộ với JDBC chat memory. |

**Hai điều kiện độc lập:** cần **nơi lưu bền vững** và **cách tìm lại đúng hội thoại**. Có database mà mỗi lần tạo một ID mới vẫn có cảm giác “quên”; có cùng ID nhưng dùng in-memory repository cũng không khôi phục được sau restart.

## 3. Vai trò của ChatMemory, Repository và Advisor

Trong phạm vi của module **SPRING_AI_MEMORY_ADVISORS**, các lớp có trách nhiệm tách biệt:

| Thành phần | Vai trò trong khôi phục |
| --- | --- |
| `ChatMemory` | API thêm, lấy và xóa message theo `conversationId`. |
| `MessageWindowChatMemory` | Quản lý số message được giữ theo chính sách cửa sổ; sử dụng một repository phía dưới. |
| `ChatMemoryRepository` | Hợp đồng lưu trữ và truy xuất tập message theo conversation ID. |
| `JdbcChatMemoryRepository` | Triển khai hợp đồng qua JDBC, dùng cơ sở dữ liệu quan hệ để giữ dữ liệu qua vòng đời ứng dụng. |
| `ChatClient` | Tạo yêu cầu và gọi mô hình AI. |
| `MessageChatMemoryAdvisor` | Lấy lịch sử trước khi gọi mô hình và quản lý cập nhật bộ nhớ qua vòng đời ChatClient. |

~~~mermaid
flowchart TB
    C["ChatClient"]
    A["MessageChatMemoryAdvisor"]
    M["MessageWindowChatMemory"]
    R["JdbcChatMemoryRepository"]
    D[("PostgreSQL / bảng SPRING_AI_CHAT_MEMORY")]
    C --> A --> M --> R --> D
    D --> R --> M --> A
~~~

**Lưu ý:** JDBC giúp lưu dữ liệu giữa các lần chạy, nhưng `ChatMemoryRepository` **không tự chèn lịch sử vào prompt**. Để mô hình dùng ngữ cảnh, ứng dụng vẫn cần cấu hình Memory Advisor hoặc tự xây dựng prompt từ `chatMemory.get(id)`.

## 4. Những điều kiện bắt buộc để dữ liệu sống qua restart

Để khôi phục có thể kiểm chứng, hãy kiểm tra đủ các điều kiện sau:

1. **Nguồn dữ liệu không biến mất khi ứng dụng dừng.** Ví dụ: PostgreSQL trên máy chủ độc lập hoặc container sử dụng volume bền vững. Với H2, `jdbc:h2:mem:...` là cơ sở dữ liệu trong RAM, còn `jdbc:h2:file:...` dùng tệp trên ổ đĩa khi cấu hình đúng.
2. **Kết nối đến cùng database và schema.** JDBC URL, tên database, schema mặc định, quyền database user và địa chỉ mạng phải nhất quán.
3. **Schema lưu chat memory tồn tại, tương thích phiên bản.** Spring AI dùng bảng `SPRING_AI_CHAT_MEMORY` với cấu trúc theo dialect/phiên bản.
4. **Có ghi thành công trước khi dừng.** Nếu cuộc gọi đang chạy dở, transaction bị rollback hoặc stream bị hủy, có thể chưa có đủ message mong đợi.
5. **Conversation ID được bảo toàn.** Backend phải lấy lại ID của hội thoại trước đó và xác thực quyền truy cập.
6. **Ứng dụng thực sự sử dụng JDBC repository.** Cần tránh vô tình tự tạo một `InMemoryChatMemoryRepository` hoặc dùng một `ChatMemory` khác.
7. **Chính sách cửa sổ chưa loại bỏ dữ liệu cần nhớ.** Dữ liệu đã bị xóa hoặc cắt khỏi `MessageWindowChatMemory` không tự phục hồi chỉ vì database còn hoạt động.
8. **Đường xử lý ChatClient dùng cùng bộ nhớ.** Nếu tạo nhiều ChatClient/Advisor, cần chỉ định bộ nhớ tương ứng cho đường gọi mà người dùng sử dụng.

Một câu hỏi chẩn đoán rất hiệu quả là: **Sau restart, truy vấn trực tiếp `ChatMemoryRepository.findByConversationId(id)` có thấy message cũ không?** Nếu có mà chatbot vẫn không sử dụng chúng, kiểm tra Advisor/prompt và ID. Nếu không, kiểm tra quá trình ghi, database và schema trước.

## 5. Chuẩn bị môi trường thực hành với PostgreSQL

Ví dụ sau có hai giai đoạn:

- **Giai đoạn A:** kiểm chứng lưu và đọc bằng `ChatMemory` mà không dùng mô hình AI.
- **Giai đoạn B:** tùy chọn bổ sung `ChatClient` và Memory Advisor để tiếp tục hỏi đáp.

### 5.1. PostgreSQL phải có dữ liệu bền vững

Nếu đã có PostgreSQL dùng cho bài học, bạn có thể dùng database đó. Khi dùng Docker Compose cho môi trường cá nhân, ví dụ:

~~~yaml
# compose.yml - nội dung ví dụ, không chứa thông tin bí mật thật
services:
  postgres:
    image: postgres:17
    environment:
      POSTGRES_DB: spring_ai_memory_demo
      POSTGRES_USER: memory_demo
      POSTGRES_PASSWORD: local_demo_only_change_me
    ports:
      - "5432:5432"
    volumes:
      - memory_pgdata:/var/lib/postgresql/data

volumes:
  memory_pgdata:
~~~

Khởi động database:

~~~bash
docker compose up -d
~~~

**Volume `memory_pgdata`** giữ dữ liệu PostgreSQL qua thao tác dừng/chạy lại container thông thường. Nếu dùng `docker compose down -v` hoặc chủ động xóa volume, dữ liệu có thể bị xóa. Ví dụ sử dụng tài khoản và mật khẩu mẫu chỉ để luyện tập trên máy cá nhân; môi trường thực tế phải dùng cơ chế quản lý secrets, giới hạn truy cập mạng và tài khoản tối thiểu quyền.

Đừng nhầm **khởi động lại ứng dụng Spring Boot** với **xóa database**. Thí nghiệm này yêu cầu dừng tiến trình ứng dụng và để dữ liệu PostgreSQL tồn tại.

### 5.2. Dependency cho JDBC chat memory

Với Maven, thêm starter JDBC memory và driver PostgreSQL, sử dụng quản lý phiên bản Spring AI nhất quán của dự án:

~~~xml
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
~~~

Gradle (Groovy DSL) tương đương:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
~~~

Trong một dự án Spring Boot hoàn chỉnh, phần dependency/version còn phụ thuộc Spring Boot BOM, Spring AI BOM và cấu hình DataSource đang có. Starter JDBC memory chịu trách nhiệm phần tự cấu hình repository; cần có driver, datasource đúng và starter AI model nếu muốn sử dụng ChatClient thực sự.

**Không cần API key của LLM** để thực hành kiểm chứng `ChatMemory.add/get` với JDBC; phần gọi ChatClient chỉ cần khi tiến sang bước hội thoại.

### 5.3. Kết nối datasource trong application.yml

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/spring_ai_memory_demo
    username: memory_demo
    password: ${DB_PASSWORD:local_demo_only_change_me} # chỉ demo

  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always # dành cho môi trường học tập
~~~

Cấu hình này chỉ dành cho thí nghiệm với database mới và SQL schema của starter tương ứng. Với PostgreSQL, **mặc định `initialize-schema` là `embedded`**, nghĩa là cơ chế tự khởi tạo thông thường không chạy như với embedded database. Nếu chưa có bảng, phải chọn chiến lược tạo schema rõ ràng.

| Giá trị `initialize-schema` | Cách hiểu | Tình huống |
| --- | --- | --- |
| `embedded` (mặc định) | Chỉ tự khởi tạo với database embedded được nhận diện. | Ví dụ ngắn với DB nhúng. |
| `always` | Chạy cơ chế khởi tạo schema khi ứng dụng khởi động. | Môi trường thực hành có kiểm soát; cần kiểm tra DDL thực tế có an toàn khi chạy lại. |
| `never` | Spring AI không tự khởi tạo schema. | Môi trường quản lý migration bằng Flyway/Liquibase hoặc DBA. |

Để kiểm chứng restart, **không để startup chạy script xóa bảng rồi tạo lại**. Khi triển khai thực tế, nên dùng migration có kiểm soát và `initialize-schema: never`. Với thí nghiệm nếu schema đã được tạo trong lần chạy đầu, có thể chuyển sang `never` ở lần chạy tiếp theo để tập trung kiểm chứng rằng chính dữ liệu cũ được đọc lại.

**Lưu ý nâng phiên bản:** Spring AI 2.0.0 bổ sung cột `sequence_id` trong schema JDBC để duy trì thứ tự message. Database cũ cần migration tương thích; chỉ thay dependency mà bỏ qua migration có thể khiến việc đọc/ghi thất bại. Nên lấy SQL schema từ đúng phiên bản đang chạy, không tự trộn script của nhiều phiên bản.

## 6. Cấu hình ChatMemory dùng đúng JDBC repository

Khi starter JDBC cung cấp `ChatMemoryRepository` phù hợp, bạn có thể tiêm repository đó vào `MessageWindowChatMemory`.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JdbcMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }
}
~~~

Đường đi của `chatMemory.add(id, messages)` về nguyên lý:

~~~mermaid
flowchart LR
    ADD["ChatMemory.add(id, messages)"]
    WINDOW["Xử lý cửa sổ"]
    SAVE["Repository.saveAll(id, snapshot)"]
    DB[("Bảng JDBC")]
    ADD --> WINDOW --> SAVE --> DB
~~~

Còn `chatMemory.get(id)` lấy danh sách đang được bộ nhớ quản lý theo ID qua repository.

**Điểm dễ nhầm:** Hãy để Spring AI tự cấu hình JDBC repository hoặc tự tạo đúng một bean JDBC theo chủ đích. Nếu bạn tự khai báo `@Bean ChatMemoryRepository` trả `new InMemoryChatMemoryRepository()`, cấu hình đó có thể khiến ứng dụng dùng kho trong RAM, dù dự án đã có PostgreSQL và JDBC starter.

Không tự tạo một repository mới cho từng yêu cầu. Repository bean cần dùng datasource được quản lý và vòng đời của Spring Boot.

## 7. Thí nghiệm quan trọng: ghi ở lần chạy 1, đọc ở lần chạy 2

Đây là cách trực tiếp nhất để **chứng minh khả năng khôi phục sau restart**. Không cần có `ChatModel`, không phụ thuộc câu trả lời ngẫu nhiên từ LLM.

### 7.1. Chương trình demo

Giả sử ứng dụng Spring Boot đã cấu hình PostgreSQL, schema và `ChatMemory` như phần trên. Thêm một `CommandLineRunner`:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class RestartProofRunner {

    @Bean
    CommandLineRunner verifyRestart(
            ChatMemory memory,
            ChatMemoryRepository repository,
            Environment environment) {

        return args -> {
            String id = environment.getProperty(
                    "demo.conversation-id",
                    "student-42-session-01");

            String mode = environment.getProperty(
                    "demo.mode",
                    "read");

            if ("write".equalsIgnoreCase(mode)) {
                // Chạy một lần trước khi dừng ứng dụng.
                memory.add(id, List.of(
                        new UserMessage(
                                "Tôi muốn ví dụ bằng Java 21"),
                        new AssistantMessage(
                                "Đã ghi nhận lựa chọn Java 21")
                ));

                System.out.println("Wrote conversation: " + id);
                System.out.println(
                        "Messages after write: "
                        + repository.findByConversationId(id).size());

            } else if ("read".equalsIgnoreCase(mode)) {
                // Tiến trình mới đọc từ database cũ.
                List<Message> history =
                        memory.get(id);

                System.out.println("Recovered ID: " + id);
                System.out.println(
                        "Recovered messages: " + history.size());

                // Chỉ in nội dung giả trong môi trường demo.
                for (Message message : history) {
                    System.out.println(
                            message.getMessageType()
                            + ": "
                            + message.getText());
                }

            } else {
                throw new IllegalArgumentException(
                        "demo.mode must be write or read");
            }
        };
    }
}
~~~

Đoạn mã không tự khởi tạo JDBC repository mới. Nó dùng đúng `ChatMemory` và `ChatMemoryRepository` đã được Spring Boot tiêm vào, từ đó kiểm tra cấu hình đang dùng thật.

Khi có thể, hãy kiểm tra loại bean thực tế và các chỉ số kết nối database trong môi trường thử nghiệm để bảo đảm không rơi về in-memory repository.

### 7.2. Chạy lần thứ nhất: ghi dữ liệu

Khởi động ứng dụng với tham số:

~~~bash
java -jar target/learning-app.jar --demo.mode=write --demo.conversation-id=student-42-session-01
~~~

Tên `target/learning-app.jar` là ví dụ, hãy thay bằng tên file JAR mà dự án tạo ra.

Kỳ vọng sau khi `CommandLineRunner` chạy:

~~~text
Wrote conversation: student-42-session-01
Messages after write: 2
~~~

Đảm bảo ứng dụng ghi thành công và transaction hoàn tất. Sau đó **dừng ứng dụng Spring Boot** theo cách bình thường. Để database PostgreSQL và volume còn nguyên.

### 7.3. Chạy lần thứ hai: đọc lại, không ghi thêm

Khởi động lại **chính ứng dụng**, dùng cùng datasource và cùng ID:

~~~bash
java -jar target/learning-app.jar --demo.mode=read --demo.conversation-id=student-42-session-01
~~~

Với schema và repository đúng, kết quả dự kiến:

~~~text
Recovered ID: student-42-session-01
Recovered messages: 2
USER: Tôi muốn ví dụ bằng Java 21
ASSISTANT: Đã ghi nhận lựa chọn Java 21
~~~

Điều này chứng minh **một JVM mới** đã đọc message mà JVM trước ghi lại vào cơ sở dữ liệu. Nó không cần kế thừa biến, session HTTP hoặc đối tượng Java của lần chạy trước.

Nếu chạy lần thứ hai với ID khác, ví dụ `student-42-session-02`, kết quả thường là danh sách rỗng vì đó là hội thoại khác.

### 7.4. Kiểm tra trực tiếp ở database

Trong môi trường thử nghiệm, có thể kiểm tra số message theo conversation ID bằng SQL (tên bảng tương ứng với schema được starter tạo):

~~~sql
SELECT conversation_id, COUNT(*) AS message_count
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id
ORDER BY conversation_id;
~~~

Câu truy vấn này chỉ nhằm quan sát số bản ghi, không đưa nội dung nhạy cảm vào log. Khi dùng schema hoặc phiên bản khác, kiểm tra tên bảng và cột thực tế trước khi sao chép SQL.

**Đừng chỉ dựa vào SQL COUNT**: muốn xác minh việc khôi phục phục vụ ChatClient, còn phải kiểm tra `memory.get(id)` trả những message phù hợp với chính sách cửa sổ và thứ tự đúng.

### 7.5. Một bảng kiểm chứng trước/sau

| Thời điểm | Tác vụ | Kỳ vọng |
| --- | --- | --- |
| Lần chạy A | `ChatMemory.add(id, [U1, A1])` | Repository lưu dữ liệu với ID đã chọn. |
| Dừng ứng dụng | JVM kết thúc | Không còn bean/biến Java của A. |
| Lần chạy B | Tạo bean ChatMemory mới, kết nối cùng DB | Có thể truy xuất repository đã lưu. |
| Lần chạy B | `ChatMemory.get(id)` | Lấy được U1, A1 nếu chưa có thao tác loại bỏ/xóa. |
| Lần chạy B | `ChatMemory.get(otherId)` | Chỉ đọc hội thoại thuộc `otherId`, thường rỗng nếu chưa tạo. |
| Lần chạy B | Tiếp tục thêm U2/A2 | Lịch sử mới tiếp nối phần còn được giữ của hội thoại đó. |

## 8. Khôi phục vào ChatClient bằng Memory Advisor

Khi đã xác minh JDBC đọc lại lịch sử thành công, bước tiếp theo là dùng phần lịch sử ấy trong hội thoại.

Ví dụ bean ChatClient, với điều kiện dự án đã cấu hình một ChatModel/starter AI model phù hợp:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LearningAssistantConfiguration {

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder,
            ChatMemory memory) {

        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(memory)
                                .build())
                .build();
    }
}
~~~

Lớp dịch vụ cần truyền **đúng conversation ID của hội thoại cũ**:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String verifiedConversationId,
                      String question) {

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        verifiedConversationId))
                .call()
                .content();
    }
}
~~~

Giả sử lần chạy trước đã có tin nhắn **“Tôi muốn ví dụ bằng Java 21”**. Sau restart, nếu vẫn dùng cùng ID và JDBC còn message, Memory Advisor sẽ đọc và đưa lịch sử tương ứng vào yêu cầu mô hình. Vì vậy, khi người học hỏi **“Tôi đã chọn Java nào?”**, mô hình có dữ liệu để trả lời.

**Không tự chèn lại lịch sử từ `memory.get(id)` vào prompt khi đã dùng `MessageChatMemoryAdvisor` cho cùng bộ nhớ**. Làm vậy có thể đưa nội dung trùng lặp hoặc gây hành vi ghi dữ liệu khó dự đoán.

Trong các phiên bản Spring AI có `MessageChatMemoryAdvisor`, tham số `ChatMemory.CONVERSATION_ID` phải được cung cấp cho từng yêu cầu; đừng trông chờ có một ID mặc định an toàn cho tất cả người dùng.

## 9. Cách lưu và tìm lại conversation ID

Bộ nhớ được truy xuất bằng **khóa**, không phải bằng câu hỏi hiện tại của người dùng. Vì thế cần thiết kế vòng đời của khóa cùng vòng đời của database.

Một mô hình dữ liệu nghiệp vụ hợp lý:

~~~text
users
  user_id

conversations
  conversation_id
  owner_user_id
  tenant_id
  title
  created_at

SPRING_AI_CHAT_MEMORY
  conversation_id
  ...
~~~

Sơ đồ chỉ mô tả quan hệ logic. Bảng `users` và `conversations` là bảng do ứng dụng tự thiết kế; **Spring AI không tự cung cấp việc phân quyền owner/tenant chỉ bằng `ChatMemoryRepository`**.

Khi người dùng tạo hội thoại mới, backend cấp một ID đủ khó đoán, lưu ánh xạ với user/tenant và trả cho client một tham chiếu phù hợp. Khi họ tiếp tục sau restart, backend xác thực người dùng, kiểm tra quyền với conversation ID trong bảng nghiệp vụ, rồi mới gọi ChatMemory/ChatClient.

### 9.1. Ví dụ luồng an toàn

~~~mermaid
flowchart TD
    Q["User mở lại cuộc trò chuyện"]
    A["Xác thực user + tenant"]
    V{"User có quyền với conversation ID?"}
    N["Từ chối, không truy xuất bộ nhớ"]
    R["Dùng ID đã xác thực"]
    G["ChatMemory.get(ID) / Advisor"]
    M["ChatClient xử lý ngữ cảnh"]
    Q --> A --> V
    V -->|Không| N
    V -->|Có| R --> G --> M
~~~

Đừng chỉ tin một UUID khó đoán. Khóa định danh giúp tìm dữ liệu; quyền truy cập phải được thực thi ở backend. Với multi-tenant, ID trùng hoặc bị người dùng sửa có thể dẫn đến lộ lịch sử nếu thiếu kiểm tra.

### 9.2. Không dùng ID sinh mới ở mọi request

Sai về mặt nghiệp vụ:

~~~java
String conversationId = UUID.randomUUID().toString();
// Nếu làm lại mỗi câu hỏi, lần sau không còn truy cập đúng lịch sử.
~~~

Đúng về nguyên tắc:

~~~java
// Tạo ID một lần khi người dùng mở hội thoại mới.
// Lưu ánh xạ ID <-> owner/tenant.
// Mỗi lượt tiếp theo dùng lại ID đã xác minh quyền.
String verifiedConversationId =
        conversationAccess.requireReadableConversation(
                currentUserId,
                requestedConversationId);
~~~

`conversationAccess` là thành phần minh họa **do ứng dụng triển khai**, không phải một lớp Spring AI. Nếu muốn tránh trùng lặp quyền đọc/ghi, có thể thiết kế các phương thức phân quyền riêng cho truy vấn lịch sử và gửi tin nhắn mới.

## 10. Cửa sổ ngữ cảnh giới hạn phần lịch sử được khôi phục

Độ bền vững của JDBC và độ dài lịch sử do ChatMemory giữ là hai vấn đề khác nhau.

Giả sử `MessageWindowChatMemory` được cấu hình:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(4)
        .build();
~~~

Cuộc hội thoại lần lượt có ba lượt:

| Lượt | USER | ASSISTANT |
| --- | --- | --- |
| 1 | “Tôi học Java 21” | “Đã ghi nhận” |
| 2 | “Giải thích ChatMemory” | “ChatMemory giữ ngữ cảnh” |
| 3 | “Tiếp theo là JDBC” | “JDBC dùng database” |

Với các lượt đơn giản và không có message đặc biệt, chính sách cửa sổ có thể chỉ giữ message của **lượt 2 và lượt 3** trong repository. Sau restart, dữ liệu lượt 1 không tự được “khôi phục”, vì nó **không còn trong snapshot đang lưu**.

Đây là hệ quả của chính sách bộ nhớ, **không phải lỗi JDBC**. Ngoài ra:

- `maxMessages(4)` là giới hạn số **message**, không phải 4 lượt trao đổi và cũng không phải 4 token.
- Chính sách có thể đối xử riêng với system message và ranh giới lượt theo phiên bản.
- Một message có thể rất dài, nên token đầu vào vẫn có thể lớn.
- Với mục tiêu giữ **toàn bộ** lịch sử cho audit/giao diện, cần một kho lịch sử riêng hoặc kiến trúc event log; không dùng cửa sổ prompt như kho dữ liệu lưu trữ vĩnh viễn.
- Khi cần nhớ chi tiết liên quan từ rất lâu trước đó, có thể bổ sung tóm tắt hoặc Vector Store, nhưng cần kiểm soát thông tin lỗi thời và quyền truy cập.

## 11. Tính nhất quán sau restart và khi có nhiều instance

Kết nối tới database bền vững không tự bảo đảm mọi cập nhật đồng thời đều an toàn.

### 11.1. Lời gọi saveAll và lost update

Nhiều triển khai ChatMemory theo cửa sổ sẽ đọc danh sách hiện tại, thêm message, lọc theo chính sách và gọi `repository.saveAll(id, snapshot)`. `saveAll` có **ngữ nghĩa thay toàn bộ các message hiện có của một hội thoại**.

Nếu hai request của cùng conversation ID cùng đọc snapshot cũ rồi lần lượt save:

~~~mermaid
sequenceDiagram
    participant X as Request X
    participant DB as JDBC Repository
    participant Y as Request Y
    X->>DB: Đọc [U1, A1]
    DB-->>X: [U1, A1]
    Y->>DB: Đọc [U1, A1]
    DB-->>Y: [U1, A1]
    X->>DB: saveAll([U1, A1, U2, A2])
    Y->>DB: saveAll([U1, A1, U3, A3])
    Note over DB: U2/A2 có thể bị ghi đè
~~~

Dù database xử lý từng transaction chính xác, **chuỗi đọc → gọi mô hình → ghi** thường dài hơn một transaction đơn lẻ và dễ bị xung đột. Khi cần lịch sử theo thứ tự nghiêm ngặt, hãy cân nhắc xếp hàng theo conversation ID, optimistic locking/version hoặc thiết kế append-only. Với nhiều instance, khóa chỉ nằm trong một JVM không đủ.

### 11.2. Lời gọi đang chạy khi server dừng

Trong lúc người dùng gửi tin nhắn:

1. Ứng dụng có thể đã nhận câu hỏi nhưng chưa lưu.
2. Mô hình có thể đang sinh câu trả lời.
3. Advisor hoặc tầng ứng dụng có thể đang thực hiện ghi.

Nếu tiến trình bị dừng đột ngột, **không thể mặc định cả lượt đã được lưu**. Cần xem các điều kiện commit, transaction, luồng lỗi/timeout, hủy stream và retry. Trong các ứng dụng quan trọng, nên có ID riêng cho từng lượt để chống ghi trùng khi retry và quy trình shutdown hoàn tất những công việc cần thiết.

### 11.3. Nhiều instance dùng chung database

Hai instance cùng datasource có thể đọc chung dữ liệu JDBC; mỗi instance không cần giữ bản sao RAM đầy đủ. Tuy nhiên, phải thống nhất cấu hình schema, version, cách đánh ID và chính sách xử lý đồng thời. Nếu instance A dùng database X còn instance B dùng database Y, trải nghiệm của người dùng có thể thay đổi tùy instance họ được định tuyến vào.

## 12. Những sự cố thường gặp khi khởi động lại

| Triệu chứng | Kiểm tra đầu tiên | Hướng khắc phục |
| --- | --- | --- |
| Sau restart `get(id)` rỗng | Thực tế dùng `InMemoryChatMemoryRepository`? | Xác nhận bean JDBC được tiêm vào `ChatMemory`, tránh định nghĩa bean RAM không chủ ý. |
| PostgreSQL vẫn chạy nhưng không có dữ liệu | Docker volume hoặc dữ liệu DB còn không? | Dùng database/volume bền vững, không xóa volume khi thử restart. |
| DB có nhiều dữ liệu nhưng không tìm thấy hội thoại | `conversationId` có giống trước không? | Lưu ánh xạ ID ↔ user/tenant và dùng đúng ID cũ. |
| Lỗi bảng `SPRING_AI_CHAT_MEMORY` không tồn tại | `initialize-schema` có đang mặc định `embedded`? | Bootstrap schema đúng dialect/phiên bản hoặc dùng migration. |
| Startup báo lỗi schema/column | Spring AI đã nâng cấp nhưng schema chưa migration? | Cập nhật bảng theo upgrade notes, nhất là `sequence_id` trong Spring AI 2.0. |
| Khôi phục được vài message cuối, mất phần đầu | `maxMessages` quá nhỏ hoặc đã `clear`? | Phân biệt cửa sổ ngữ cảnh với lịch sử toàn phần; điều chỉnh kiến trúc phù hợp. |
| ChatMemory đọc được lịch sử nhưng LLM “quên” | ChatClient có Memory Advisor? Có truyền ID? | Kiểm tra đúng ChatClient/Advisor và prompt được bổ sung lịch sử. |
| Hai lần hỏi gần nhau khiến mất lượt | Ghi snapshot đồng thời với cùng ID | Tuần tự hóa/phiên bản hóa các cập nhật. |
| Lịch sử công cụ không được khôi phục | JDBC ChatMemoryRepository không giữ tool-call messages | Chọn Session Memory JDBC nếu cần lưu đầy đủ loại message đó. |
| H2 dùng JDBC nhưng vẫn mất dữ liệu | URL có `jdbc:h2:mem:`? | Dùng DB file-based hoặc DB server bền vững. |
| Hội thoại xuất hiện ở tài khoản khác | Kiểm tra quyền theo owner/tenant trước `get`? | Thực thi phân quyền ở backend; tuyệt đối không tin ID gửi từ client. |
| Session Memory mới không tìm thấy dữ liệu cũ | Có chuyển từ `SPRING_AI_CHAT_MEMORY` sang session repository? | Hai kho dùng bảng khác nhau; cần kế hoạch migration dữ liệu riêng. |

### 12.1. Quy trình chẩn đoán theo từng lớp

~~~text
[1] Request có đúng conversation ID và đã kiểm tra quyền?
      |
[2] Bean ChatMemory trỏ tới JDBC repository?
      |
[3] JDBC URL, database, schema và quyền DB đúng?
      |
[4] Bảng có bản ghi thuộc conversation ID?
      |
[5] repository.findByConversationId(id) trả dữ liệu?
      |
[6] chatMemory.get(id) trả phần lịch sử phù hợp?
      |
[7] Memory Advisor đưa chúng vào ChatClient prompt?
      |
[8] LLM có nhận yêu cầu hoàn chỉnh và trả lời?
~~~

Ở bước 4–6, dùng dữ liệu giả và kiểm tra số lượng/loại message trong môi trường sản xuất; chỉ in nguyên văn nội dung khi có môi trường kiểm thử an toàn.

## 13. Giới hạn kỹ thuật của JDBC ChatMemoryRepository

JDBC lưu được hội thoại bền vững, nhưng không có nghĩa mọi loại message và metadata đều được bảo đảm trên mọi phiên bản.

### 13.1. Thứ tự và timestamp

Tài liệu Spring AI 2.x cho biết `JdbcChatMemoryRepository` truy xuất message **từ cũ đến mới**, sử dụng `sequence_id` trong schema để giữ thứ tự. Metadata thời điểm tạo có thể được đọc qua `JdbcChatMemoryRepository.CONVERSATION_TS`.

Nếu nâng cấp từ schema cũ, cần thực hiện migration trước khi dựa vào các cột này. Không viết SQL thủ công tùy tiện làm mất thứ tự của các message thuộc một cuộc trò chuyện.

### 13.2. Tool calling không được khôi phục đầy đủ bằng API này

Ở dòng API `JdbcChatMemoryRepository` đang được tài liệu Spring AI mô tả, **`AssistantMessage` chứa tool calls và `ToolResponseMessage` bị lọc khi lưu**, nên không thể kỳ vọng các thông điệp công cụ đó xuất hiện trong lịch sử đọc lại.

Nếu sản phẩm cần tái tạo đầy đủ vòng đời gọi công cụ, hãy đánh giá **Session Memory với JDBC session repository**, được tài liệu định hướng để lưu nhiều loại thông điệp hơn. Bài học này tập trung vào khôi phục ngữ cảnh text qua `ChatMemory` theo phạm vi module.

### 13.3. Nâng cấp từ ChatMemory sang Session Memory

Theo tài liệu Spring AI **2.1.0**, `ChatMemory`, các repository, `MessageChatMemoryAdvisor` và auto-configuration tương ứng **đã deprecated** và có lộ trình loại bỏ ở **3.0.0**. Hướng thay thế là **Session Memory**:

| API bộ nhớ hội thoại | Hướng Session Memory |
| --- | --- |
| `ChatMemory` | `SessionService` |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` |
| `MessageChatMemoryAdvisor` | `SessionAdvisors` |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` theo contract mới |
| `spring-ai-starter-model-chat-memory-repository-jdbc` | `spring-ai-starter-model-session-jdbc` |

**Quan trọng:** hai kiểu JDBC repository **không dùng chung bảng dữ liệu**. Nếu ứng dụng đổi sang Session Memory, dữ liệu cũ trong `SPRING_AI_CHAT_MEMORY` **không tự được đọc** bằng `JdbcSessionRepository`. Muốn giữ hội thoại lịch sử phải thiết kế chuyển dữ liệu có kiểm chứng, xét loại message, thứ tự, quyền riêng tư và tương thích schema. Không nên chỉ đổi dependency rồi giả định dữ liệu đã được migrate.

## 14. Quyền riêng tư và chi phí của lưu trữ dài hạn

Khôi phục được dữ liệu cũng đồng nghĩa dữ liệu có thể tồn tại lâu hơn vòng đời một tiến trình, do đó chính sách quản trị dữ liệu trở nên quan trọng.

### 14.1. Quyền truy cập và vòng đời dữ liệu

- Ràng buộc hội thoại với **người dùng/tenant** trong nguồn dữ liệu quản lý quyền; kiểm tra trước mọi thao tác đọc/ghi/xóa.
- Dùng tài khoản database ít quyền, kết nối được bảo vệ và quản lý credentials qua secrets/environment.
- Có chính sách thời hạn lưu, chức năng xóa theo yêu cầu, backup/restore và kiểm soát những bản sao dữ liệu.
- Tránh log nguyên văn `List<Message>`, prompt hoặc thông tin riêng tư trong quá trình debug restart.
- Nếu một cuộc hội thoại bị xóa khỏi ChatMemory nhưng nội dung cũng từng được lưu ở Vector Store hoặc hệ thống audit riêng, cần cơ chế xóa/đồng bộ phù hợp ở các nguồn đó.

### 14.2. Chi phí và hiệu năng

| Loại chi phí | Xuất hiện khi nào | Cách theo dõi |
| --- | --- | --- |
| Dung lượng lưu trữ | Message tồn tại trên database/backup. | Số cuộc hội thoại, số message, kích thước bảng. |
| Đọc/ghi JDBC | Mỗi thao tác bộ nhớ, đặc biệt `saveAll` thay snapshot. | Thời gian query, throughput, lock, transaction. |
| Lịch sử trong prompt | Memory Advisor gửi lịch sử đến mô hình. | Token đầu vào, kích thước prompt, độ trễ LLM. |
| Bộ nhớ ngữ nghĩa | Embedding và tìm kiếm Vector Store nếu dùng. | Số truy vấn, kết quả trùng/lỗi thời, độ trễ retrieval. |
| Migration/backup | Khi nâng cấp schema hoặc phục hồi sự cố. | Thời gian phục hồi và kiểm tra toàn vẹn. |

Lưu 10.000 message trong database không đồng nghĩa nên gửi cả 10.000 vào mô hình. Bộ nhớ hội thoại cần chính sách cửa sổ hoặc chọn ngữ cảnh để giới hạn token và tránh nhiễu. Còn nếu cần lưu toàn bộ lịch sử, quản trị độc lập với phần prompt.

## 15. Kiểm thử khôi phục đáng tin cậy

Một kiểm thử trong **cùng một JVM** chưa chứng minh được dữ liệu sống qua restart. Để xác nhận thực sự, cần hai lần chạy tách biệt nhưng sử dụng cùng database bền vững.

### 15.1. Kịch bản kiểm thử tích hợp

| Bước | Thao tác | Tiêu chí đạt |
| --- | --- | --- |
| 1 | Khởi tạo PostgreSQL với volume và schema chuẩn. | Kết nối JDBC thành công. |
| 2 | Lần chạy A: dùng ID `course-42`, lưu một cặp U/A. | `findByConversationId("course-42")` trả dữ liệu. |
| 3 | Dừng hoàn toàn ứng dụng A, không xóa database. | JVM A không còn. |
| 4 | Lần chạy B: tạo ChatMemory mới, kết nối cùng DB. | Truy xuất U/A bằng cùng ID. |
| 5 | Đọc ID `course-43` chưa tạo. | Không đọc nhầm message của `course-42`. |
| 6 | Thêm U/A lượt thứ hai trong B. | Dữ liệu tương ứng với chính sách cửa sổ. |
| 7 | Dừng B, chạy C và truy vấn lại. | Các message còn được lưu tiếp tục xuất hiện. |
| 8 | Kiểm tra một ID không thuộc quyền người dùng hiện tại. | Backend từ chối trước khi đọc JDBC. |

### 15.2. Thử giới hạn cửa sổ riêng

Đặt `maxMessages(4)`, gửi ba lượt hỏi–đáp bằng `ChatMemory.add` hoặc Memory Advisor, rồi restart. Nếu những lượt đầu đã bị loại bởi chính sách cửa sổ, điều đó **không phải lỗi khôi phục**.

Trình tự kiểm tra tốt là so sánh `repository.findByConversationId(id)` **ngay trước khi dừng** với dữ liệu **sau khi khởi động lại**. Hai kết quả cần nhất quán nếu không có thao tác ghi, xóa hay migration xen giữa.

### 15.3. Thử ứng dụng nhiều instance

Cho instance A ghi hội thoại, instance B đọc cùng database và ID trong điều kiện không có cập nhật đồng thời. Sau khi xác nhận, bổ sung ca thử hai yêu cầu viết cùng ID để phát hiện lost update. Không trộn kiểm thử tính bền vững với kiểm thử đồng thời ngay từ đầu vì nguyên nhân lỗi sẽ khó xác định.

## 16. Bài thực hành tổng hợp

**Bối cảnh:** một trợ lý giảng dạy quản lý hội thoại cho nhiều sinh viên. Ứng dụng được triển khai lại hằng tuần nhưng cần tiếp tục các câu hỏi đang học.

**Yêu cầu thực hiện:**

1. Tạo PostgreSQL có volume bền vững và schema JDBC chat memory đúng với phiên bản Spring AI sử dụng.
2. Cấu hình starter `spring-ai-starter-model-chat-memory-repository-jdbc` và `MessageWindowChatMemory(maxMessages=20)`.
3. Ghi lịch sử của hai hội thoại `student-a-session-01` và `student-b-session-01` với nội dung giả, đọc chúng qua `ChatMemory.get`.
4. Dừng JVM rồi chạy lại, dùng cùng database và cùng hai ID. Chứng minh cả hai lịch sử được khôi phục chính xác, không bị trộn.
5. Thay ID ở một lượt gọi và quan sát vì sao kết quả rỗng; khắc phục bằng cách dùng lại ID được ứng dụng quản lý.
6. Gắn `MessageChatMemoryAdvisor` vào ChatClient để thử câu hỏi nối tiếp, nếu đã có model provider.
7. Thử một cửa sổ ngắn để chứng minh dữ liệu bị loại khỏi bộ nhớ không tự trở lại sau restart.
8. Trình bày cách phân quyền theo user/tenant, chính sách backup/xóa, và kế hoạch khắc phục nếu có các yêu cầu cùng ID đang ghi đồng thời.
9. Nêu giới hạn tool messages của JDBC ChatMemoryRepository và cách cân nhắc Session Memory khi ứng dụng cần lưu hội thoại đầy đủ.

**Tiêu chí hoàn thành:** chứng minh bằng dữ liệu truy xuất từ JVM mới; giữ nguyên DB và ID; phân biệt rõ JDBC persistence, cửa sổ ChatMemory, ChatClient Advisor và nguồn lịch sử dài hạn; không dùng dữ liệu người dùng thật để debug.

## 17. Câu hỏi tự kiểm tra

**1. JDBC repository đã được bật, có chắc lịch sử sẽ sống qua restart không?**

Chưa chắc. Database phải bền vững, lưu thành công, schema tương thích, ứng dụng kết nối đúng nơi, dùng đúng conversation ID và bộ nhớ không xóa dữ liệu bởi chính sách cửa sổ.

**2. Tại sao `InMemoryChatMemoryRepository` không đủ?**

Nó lưu các message trong RAM của tiến trình; khi JVM kết thúc, các object và dữ liệu trong RAM không còn.

**3. Vì sao dùng `jdbc:h2:mem:chat` vẫn mất dữ liệu?**

Vì đó là chế độ H2 lưu trong bộ nhớ, phụ thuộc vòng đời database in-memory. “JDBC” chỉ là giao diện kết nối, không bảo đảm backend lưu trên đĩa.

**4. Sau restart, `repository.findByConversationId(id)` có lịch sử nhưng bot không nhắc lại được thì xem gì?**

Kiểm tra `ChatMemory` dùng đúng repository, ChatClient có gắn Memory Advisor, conversation ID được truyền đúng, lịch sử đã vào prompt và giới hạn token.

**5. Chỉ cần UUID ngẫu nhiên đủ bảo mật chưa?**

Không. UUID khó đoán hỗ trợ định danh; backend vẫn phải kiểm tra người dùng có quyền với hội thoại và tenant tương ứng trước khi đọc hoặc ghi.

**6. `maxMessages(20)` có bảo đảm khôi phục toàn bộ cuộc hội thoại 100 lượt không?**

Không. Cửa sổ được thiết kế giới hạn phần message đang giữ. Nếu cần lịch sử toàn phần, dùng kho dữ liệu độc lập hoặc mô hình lưu event phù hợp.

**7. Tăng `maxMessages` sau restart có làm xuất hiện lại message đã bị loại không?**

Không, nếu message đã bị ghi đè/xóa khỏi repository. Tăng giới hạn không tạo lại dữ liệu không còn.

**8. Hai instance chung PostgreSQL có tự bảo đảm không mất lượt do race condition không?**

Không. Chuỗi đọc–xử lý–ghi với `saveAll` vẫn có nguy cơ lost update khi cùng ID được xử lý song song; cần chiến lược thứ tự/version.

**9. Nếu chuyển từ ChatMemory sang Session Memory thì lịch sử JDBC cũ có tự dùng lại được không?**

Không. Repository sử dụng các bảng khác nhau; cần kế hoạch migration nếu muốn bảo toàn cuộc hội thoại cũ.

## 18. Kết luận

**Khôi phục cuộc hội thoại sau khi ứng dụng khởi động lại** là khả năng lấy lại những message đã được ghi bền vững từ `JdbcChatMemoryRepository`, thông qua **đúng conversation ID** trong một tiến trình Spring AI mới. JDBC giải quyết phần lưu trữ, `ChatMemory` quyết định phần ngữ cảnh được giữ, còn Memory Advisor của `ChatClient` giúp đưa lịch sử trở lại lời gọi mô hình.

Để xác nhận chức năng hoạt động, hãy thực hiện phép thử **hai lần chạy trên cùng database**, kiểm tra dữ liệu bằng `get` hoặc `findByConversationId` trước khi dựa vào câu trả lời của LLM. Đồng thời, quản lý quyền truy cập, schema/migration, cửa sổ message, yêu cầu đồng thời và các kho dữ liệu khác để bộ nhớ vừa hữu ích, vừa có thể kiểm soát được.

### Tài liệu tham khảo

- [Spring AI Reference – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): JDBC repository, schema initialization, ChatMemory, Advisor, hạn chế tool messages và hướng nâng cấp.
- [Spring AI Reference – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi schema, package và lưu ý migration giữa các phiên bản.
- [Spring AI Reference – JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): kiến trúc JDBC mới khi ứng dụng chuyển sang Session Memory.
