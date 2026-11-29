# CassandraChatMemoryRepository và mô hình lưu trữ theo hội thoại

> **Chương:** Lưu trữ NoSQL  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Nội dung:** Lưu và truy xuất thông điệp theo `conversationId` bằng Apache Cassandra; kết nối `CassandraChatMemoryRepository` với `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`; quản lý cửa sổ, thời gian lưu, quyền riêng tư, chi phí và tính nhất quán.  
> **Nhánh API thực hành:** Spring AI **2.0.x**, ví dụ dùng **2.0.3** cùng Spring Boot **4.1.x** và Java **21**. Các API `ChatMemory` và repository truyền thống đã được thông báo deprecated từ Spring AI 2.1.0; xem mục 15.

## 1. Vì sao dùng Cassandra để lưu bộ nhớ hội thoại?

Một mô hình ngôn ngữ không tự giữ trạng thái giữa các yêu cầu. Để trợ lý học tập trả lời được “Lần trước tôi đang học phần nào?”, ứng dụng phải nạp lại một số thông điệp từ cuộc hội thoại trước vào prompt. Trong Spring AI, `ChatMemory` chọn thông điệp cần giữ, `ChatMemoryRepository` lưu/truy xuất dữ liệu, và advisor gắn memory vào `ChatClient`.

`InMemoryChatMemoryRepository` đơn giản nhưng dữ liệu chỉ sống trong tiến trình. Khi triển khai nhiều instance, restart hoặc chuyển request sang một instance khác, bộ nhớ RAM riêng có thể khiến context không nhất quán. **`CassandraChatMemoryRepository`** là một lựa chọn lưu trữ bền vững bằng **Apache Cassandra** để các tiến trình dùng chung dữ liệu hội thoại thông qua một cluster.

Cassandra phù hợp khi ứng dụng có lượng cuộc hội thoại lớn, cần mở rộng phân tán, khả năng sẵn sàng cao và chính sách **TTL (time to live)**. Tuy nhiên, “dùng Cassandra” tự nó không bảo đảm tính đúng của thứ tự, đồng thời ghi, phân quyền hay lưu đầy đủ lịch sử. Những yêu cầu này vẫn cần được thiết kế và kiểm chứng.

Sau bài học, bạn có thể:

- Phân biệt `MessageWindowChatMemory` và `CassandraChatMemoryRepository`.
- Giải thích mô hình **partition theo hội thoại**, **clustering theo thời gian/snapshot** và cách lưu các cửa sổ cũ.
- Cấu hình starter, kết nối Cassandra, keyspace, table và TTL bằng đúng property của Spring AI 2.0.x.
- Sử dụng repository qua auto-configuration hoặc tạo thủ công từ `CqlSession`.
- Ghi/đọc/xóa memory, xác nhận cô lập giữa hai conversation ID và kiểm thử persistence qua restart.
- Nêu giới hạn lưu tool call, eviction, xung đột khi ghi đồng thời và rủi ro quyền riêng tư.

## 2. Tách chiến lược memory khỏi công nghệ lưu trữ

Spring AI định nghĩa hai lớp trách nhiệm:

| Thành phần | Chịu trách nhiệm | Không tự bảo đảm |
| --- | --- | --- |
| `MessageWindowChatMemory` | Ghép message mới, giữ một cửa sổ tối đa `maxMessages`, cắt thông điệp cũ theo ranh giới lượt và ưu tiên `SystemMessage` | Không lưu toàn bộ transcript |
| `ChatMemoryRepository` | Cung cấp các thao tác tìm, ghi thay thế và xóa theo conversation ID | Không tự quyết định chiến lược eviction |
| `CassandraChatMemoryRepository` | Triển khai hợp đồng repository trên Cassandra, dùng lược đồ time-series, hỗ trợ cấu hình TTL | Không thay thế kiểm tra quyền truy cập hoặc cơ chế chống lost update |
| `MessageChatMemoryAdvisor` | Gọi memory trong luồng yêu cầu/đáp ứng `ChatClient` | Không tự lưu mọi bước gọi tool trung gian |
| `VectorStoreChatMemoryAdvisor` | Truy hồi nội dung có liên quan bằng embedding và độ tương tự | Không phải kho transcript sắp xếp thời gian |

```mermaid
flowchart TD
    USER["Người học (đã xác thực)"] --> API["API / Conversation Service"]
    API --> CLIENT["ChatClient"]
    CLIENT --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> WINDOW["MessageWindowChatMemory<br/>maxMessages = 10"]
    WINDOW --> REPO["CassandraChatMemoryRepository"]
    REPO <--> DB[("Cassandra Cluster<br/>keyspace / table")]
    CLIENT --> MODEL["ChatModel"]
    API -.-> AUDIT["Chat history đầy đủ (nếu cần,<br/>thiết kế và phân quyền riêng)"]
    API -.-> VECTOR["VectorStore / semantic recall<br/>(nếu được cấu hình riêng)"]
```

**Dòng xử lý:** advisor lấy context theo `conversationId`, gửi tới model và cập nhật memory. `MessageWindowChatMemory` quyết định thông điệp nào còn ở cửa sổ; repository chịu trách nhiệm lưu/truy xuất. Đổi backend sang Cassandra không làm thay đổi `maxMessages` hay quy tắc cắt của `MessageWindowChatMemory`.

## 3. Mô hình lưu trữ Cassandra theo hội thoại

### 3.1. Partition key và clustering key

Cassandra tối ưu cho các truy vấn được xác định trước. Với dữ liệu chat, truy vấn quan trọng nhất là **“đọc memory của một conversation ID”**. Do đó cần tổ chức dữ liệu để không quét toàn cluster:

- **Partition key** xác định nhóm dữ liệu của cùng một hội thoại, ví dụ `conversation_id` hoặc `session_id`. Các bản ghi cùng partition key được nhóm để truy vấn có giới hạn.
- **Clustering key** xác định thứ tự các bản ghi bên trong partition, ví dụ ID của lần cập nhật hoặc mốc thời gian (có thể kết hợp định danh để tránh đụng độ).
- **Payload** chứa thông điệp/cửa sổ đã serialize, giữ nội dung và vai trò mà repository hỗ trợ.
- **TTL** cho phép dữ liệu hết hạn theo thời gian lưu đã chọn; TTL và số lượng message trong window là **hai giới hạn độc lập**.

Javadoc của Spring AI còn công bố các tên mặc định có liên quan tới cấu trúc như `DEFAULT_SESSION_ID_NAME`, `DEFAULT_EXCHANGE_ID_NAME` và `DEFAULT_MESSAGES_COLUMN_NAME`; builder cho phép tùy chỉnh partition/clustering keys và cách ánh xạ conversation ID. **Không nên tự giả định schema của thư viện chỉ từ tên cột**: hãy xem bảng thực tế được tạo bởi đúng phiên bản.

Một **lược đồ minh họa để hiểu thiết kế Cassandra** (không phải DDL do Spring AI cung cấp) có thể là:

```sql
-- MINH HỌA NGHIỆP VỤ, không dùng thay schema của Spring AI.
CREATE TABLE demo_chat.chat_window_snapshots (
    conversation_id text,
    snapshot_id timeuuid,
    messages_json text,
    PRIMARY KEY ((conversation_id), snapshot_id)
) WITH CLUSTERING ORDER BY (snapshot_id ASC);
```

Nếu chọn `conversation_id` làm partition key, truy vấn theo một hội thoại không cần `ALLOW FILTERING`:

```sql
-- Chỉ áp dụng cho bảng minh họa ở trên.
SELECT snapshot_id, messages_json
FROM demo_chat.chat_window_snapshots
WHERE conversation_id = 'tenant-a:user-7:thread-1'
ORDER BY snapshot_id ASC;
```

Đối với hệ thống thật, tránh partition tăng vô hạn: một hội thoại kéo dài nhiều năm hoặc một ID được chia sẻ giữa rất nhiều người dùng có thể tạo **hot partition**. Phải đo kích thước partition, tần suất ghi, chính sách TTL và chiến lược lưu trữ phù hợp trước khi mở rộng.

### 3.2. Đặc điểm time-series của CassandraChatMemoryRepository

Theo tài liệu Spring AI, `CassandraChatMemoryRepository` có schema **time-series**, có thể giữ các **snapshot của những cửa sổ chat trong quá khứ**. Message được trả về theo chiều timestamp **cũ nhất → mới nhất** khi nạp context. Vì vậy cần phân biệt:

| Dữ liệu | Vai trò | Có phải toàn bộ transcript đáng tin cậy? |
| --- | --- | --- |
| **Cửa sổ memory hiện được `findByConversationId` trả về** | Những message có thể được gửi lại cho LLM | Không; window có thể đã cắt message cũ |
| **Các snapshot từng được ghi trong Cassandra** | Dấu vết lịch sử những cửa sổ đã có, tùy schema/TTL | Không mặc nhiên; có thể trùng lặp, thiếu tool events, đã hết TTL |
| **Chat history đầy đủ, có message/event ID** | Đối soát, audit, UI lịch sử, replay nếu cần | Chỉ khi ứng dụng chủ động thiết kế và kiểm thử |

Ví dụ memory giới hạn **4 message** (mỗi lượt là USER + ASSISTANT):

```text
Lần ghi 1: [U1, A1]
Lần ghi 2: [U1, A1, U2, A2]
Lần ghi 3: [U2, A2, U3, A3]  <- cửa sổ hiện hành

Cassandra có thể có các snapshot cửa sổ trước đó theo time-series;
nhưng ChatMemory.get(id) vẫn chỉ nên được hiểu là memory hiện hành.
```

Đặc biệt, không tạo tính năng audit bằng cách chỉ duyệt các snapshot rồi coi mỗi lần xuất hiện của U2/A2 là message mới: cùng một thông điệp có thể hiện diện trong nhiều snapshot. Với yêu cầu audit hoặc pháp lý, cần kho event có định danh và chính sách riêng.

### 3.3. Hợp đồng API vẫn là ChatMemoryRepository

```java
public interface ChatMemoryRepository {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

`saveAll` theo **hợp đồng logic** là **thay thế toàn bộ message hiện hành** của conversation, không phải thêm phần tử vào cuối. Cassandra có thể hiện thực hóa thay thế logic bằng cơ chế snapshot theo thời gian; chi tiết lưu vật lý cần xem implementation của đúng nhánh. Để bổ sung lượt mới mà vẫn áp dụng eviction, gọi `ChatMemory.add` hoặc dùng advisor:

```java
chatMemory.add(conversationId, List.of(
        new UserMessage("U3"),
        new AssistantMessage("A3")
));
```

Không tự gọi `repository.saveAll(id, List.of(U3, A3))` với ý định append, vì như vậy kết quả đọc hiện hành có thể chỉ còn U3/A3. Tương tự, `deleteByConversationId` xóa memory liên quan trong repository, nhưng không phải bằng chứng rằng mọi bản sao ở backup, audit log hoặc vector index đều đã được xóa.

## 4. Thiết lập dependency và phiên bản

Với Spring AI **2.0.x**, artifact chính xác cho Cassandra repository là:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-cassandra</artifactId>
</dependency>
```

Đặt dependency trên trong phần `<dependencies>` của project Maven đã import **Spring AI BOM**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.0.3</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Nhánh **Spring Boot 4.1.x** được quản lý bằng Spring Boot parent/BOM tương ứng. Java 21 là lựa chọn cho bài thực hành (Java tối thiểu 17). Nếu cần gọi LLM thông qua `ChatClient`, còn phải thêm **model starter** phù hợp, chẳng hạn `spring-ai-starter-model-openai`, và cung cấp thông tin kết nối tới model.

Với Gradle Groovy DSL:

```groovy
dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.1.3')
    implementation platform('org.springframework.ai:spring-ai-bom:2.0.3')

    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-cassandra'

    // Chỉ thêm khi cần ChatClient kết nối một model cụ thể:
    // implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

Ở dự án Gradle, plugin Spring Boot/Java vẫn cần được khai báo trong phần `plugins`. Chọn một cơ chế nhất quán để import BOM; nếu dùng `io.spring.dependency-management` thì không cần lặp lại quản lý version một cách mâu thuẫn.

> **Chú ý khi xem tài liệu các nhánh cũ:** từ Spring AI 2.0, các starter repository được đổi tên theo dạng `spring-ai-starter-model-chat-memory-repository-*` và properties dùng tiền tố `spring.ai.chat.memory.repository.*`. Không sao chép prefix cũ `spring.ai.chat.memory.cassandra.*` từ hướng dẫn chưa cập nhật. Với mỗi bản phát hành, đối chiếu phần `@ConfigurationProperties` trong Javadoc.

## 5. Chuẩn bị Cassandra và keyspace

Bạn cần một cluster Cassandra đang hoạt động, truy cập được từ máy chạy Spring Boot qua cổng native CQL (thường là **9042**). Trên môi trường học tập có thể dùng một node cục bộ; môi trường thật cần thiết kế độ sao chép theo datacenter, bảo mật, backup và quyền truy cập.

Ví dụ tạo **keyspace dành riêng cho bài học** bằng `cqlsh`:

```sql
-- Chỉ dùng cho Cassandra local một node, phục vụ học tập.
CREATE KEYSPACE IF NOT EXISTS learning_memory
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
```

Kiểm tra:

```sql
DESCRIBE KEYSPACE learning_memory;
```

Đối với cluster production nhiều datacenter, cần cơ chế replication phù hợp như `NetworkTopologyStrategy` cùng replication factor được vận hành phê duyệt. Không bê nguyên `SimpleStrategy` với replication factor 1 vào production.

**Tạo keyspace trước khi ứng dụng khởi tạo bảng.** Tùy môi trường, user ứng dụng không có quyền tạo keyspace/table; khi đó DBA hoặc quy trình migration phải tạo schema. Việc khai báo `initialize-schema: true` trong Spring AI không nên được xem là cơ chế thay thế quản lý schema production.

## 6. Cấu hình Spring Boot 4.1 và Spring AI 2.0.x

Ví dụ `application.yml`:

```yaml
spring:
  cassandra:
    contact-points: "127.0.0.1:9042"
    local-datacenter: "datacenter1"
    keyspace-name: "learning_memory"
  ai:
    chat:
      memory:
        repository:
          cassandra:
            keyspace: "learning_memory"
            table: "ai_chat_memory"
            messages-column: "messages"
            initialize-schema: true
            time-to-live: 30d
```

Tham số `local-datacenter` phải khớp tên datacenter thực tế (kiểm tra bằng cấu hình cluster/CQL); `datacenter1` chỉ là ví dụ. Nếu Cassandra ở host khác, đổi `contact-points`. Với môi trường có xác thực hoặc TLS, cấu hình CQL driver/`CqlSession` tương ứng và dùng secret manager; không đưa password vào Git.

| Property | Vai trò | Giá trị ví dụ |
| --- | --- | --- |
| `spring.cassandra.contact-points` | Node liên hệ ban đầu để driver tìm cluster | `127.0.0.1:9042` |
| `spring.cassandra.local-datacenter` | Datacenter local của driver | `datacenter1` |
| `spring.cassandra.keyspace-name` | Keyspace mặc định của `CqlSession` Spring Boot | `learning_memory` |
| `spring.ai.chat.memory.repository.cassandra.keyspace` | Keyspace Spring AI repository sử dụng | `learning_memory` |
| `spring.ai.chat.memory.repository.cassandra.table` | Tên bảng memory | `ai_chat_memory` |
| `spring.ai.chat.memory.repository.cassandra.messages-column` | Tên cột payload | `messages` |
| `spring.ai.chat.memory.repository.cassandra.initialize-schema` | Cho phép tạo bảng khi khởi động | `true` |
| `spring.ai.chat.memory.repository.cassandra.time-to-live` | Thời hạn giữ dữ liệu dạng `Duration` | `30d` |

**Mặc định được tài liệu Spring AI công bố:** keyspace `springframework`, table `ai_chat_memory`, cột `messages`, `initialize-schema=true`; không đặt TTL thì không có hạn hết hạn mặc định. Với môi trường production, cân nhắc `initialize-schema: false` và quản lý bảng bằng migration có kiểm soát.

### Xác nhận schema vừa được tạo

Sau khi start ứng dụng với quyền và cấu hình hợp lệ:

```sql
DESCRIBE TABLE learning_memory.ai_chat_memory;
SELECT * FROM learning_memory.ai_chat_memory LIMIT 5;
```

Xem DDL thật để nhận diện partition/clustering key và cột payload. **Không tự chạy ví dụ DDL `demo_chat.chat_window_snapshots` ở mục 3 thay cho bảng của Spring AI**: đó chỉ là sơ đồ minh họa. Tránh `SELECT *` không giới hạn trên bảng chứa dữ liệu người dùng trong môi trường production.

## 7. Kết nối Cassandra repository với MessageWindowChatMemory

### 7.1. Dùng auto-configuration

Khi Spring Boot thiết lập `CqlSession` thành công và starter Cassandra repository có trên classpath, Spring AI có thể tự tạo bean `CassandraChatMemoryRepository`. Có thể inject repo này rồi ghép vào `MessageWindowChatMemory`:

```java
package com.example.memory;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.cassandra.CassandraChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CassandraMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(CassandraChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }
}
```

Nếu ứng dụng đã có bean `ChatMemory` tự cấu hình phù hợp, không cần tạo thêm bean thứ hai. **Một ứng dụng nên có lựa chọn rõ ràng về repository và ChatMemory đang được `ChatClient` sử dụng**; nhiều bean cùng kiểu có thể dẫn đến lỗi chọn bean hoặc dùng nhầm kho lưu trữ.

### 7.2. Tạo repository thủ công từ CqlSession

Khi cần tự quản lý `CqlSession`, keyspace/table hoặc TTL, có thể dùng API factory đã được công bố:

```java
import java.time.Duration;

import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.cassandra.CassandraChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.cassandra.CassandraChatMemoryRepositoryConfig;

// cqlSession đã được tạo/configured để kết nối cluster.
CassandraChatMemoryRepositoryConfig config =
        CassandraChatMemoryRepositoryConfig.builder()
                .withCqlSession(cqlSession)
                .withKeyspaceName("learning_memory")
                .withTableName("ai_chat_memory")
                .withTimeToLive(Duration.ofDays(30))
                .build();

ChatMemoryRepository repository =
        CassandraChatMemoryRepository.create(config);

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

Đoạn trên giả định biến `cqlSession` đã có kiểu `CqlSession`, keyspace tồn tại và user có quyền phù hợp. Builder cũng hỗ trợ `withPartitionKeys`, `withClusteringKeys`, `withMessagesColumnName`, `withChatExchangeToPrimaryKeyTranslator` và `disallowSchemaChanges`. Chỉ tùy biến key khi bạn kiểm soát được cả schema lẫn cách chuyển ID sang primary key; thay đổi không đồng bộ có thể khiến memory cũ không đọc được.

**Chọn một trong hai cách:** dùng auto-configuration hoặc tạo repository thủ công. Nếu tự đăng ký bean `ChatMemoryRepository`, nên để Spring AI auto-configuration không tạo thêm bean cạnh tranh; kiểm tra `@Qualifier`/`@Primary` khi có nhiều kho cho nhiều nghiệp vụ.

## 8. Dùng memory với ChatClient và Advisor

Khi ứng dụng đã có `ChatClient.Builder` từ model starter (OpenAI, Ollama hoặc nhà cung cấp khác), gắn `MessageChatMemoryAdvisor` vào `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatClientMemoryConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Ví dụ gọi hai lượt trong cùng cuộc hội thoại:

```java
String conversationId = "tenant-a:user-7:thread-1";

String first = chatClient.prompt()
        .user("Tôi đang học CassandraChatMemoryRepository.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Tôi đang học về repository nào?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`ChatMemory.CONVERSATION_ID` là tham số bắt buộc của memory advisor trong nhánh này; không nên dùng một ID mặc định chia sẻ cho mọi người. Hãy tạo ID từ thông tin tenant/user/thread ở backend **và kiểm tra quyền sở hữu** khi đọc hoặc xóa. Nếu cùng ID, lượt hai có thể nhận lại context từ lượt một. Khi cần chạy thí nghiệm repository mà không tốn phí mô hình, dùng `ChatMemory.add/get` trực tiếp như mục 9.

Không nên gọi `chatMemory.add(...)` thêm lần nữa để ghi lại chính lượt mà `MessageChatMemoryAdvisor` đã lưu. Ghi trùng làm cửa sổ đầy nhanh hơn và tăng lượng token gửi model.

## 9. Thí nghiệm không cần API key: lưu, đọc, cắt cửa sổ

Ví dụ này chạy khi đã có bean `ChatMemory` gắn với Cassandra repository:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

// Đảm bảo memory dùng maxMessages(4) cho thí nghiệm này.
String idA = "tenant-a:user-7:thread-test";
String idB = "tenant-a:user-8:thread-test";

memory.clear(idA);
memory.clear(idB);

memory.add(idA, List.of(
        new UserMessage("U1: Tôi học Java"),
        new AssistantMessage("A1: Hãy học cấu trúc lớp")));
memory.add(idA, List.of(
        new UserMessage("U2: Tôi học Spring AI"),
        new AssistantMessage("A2: Hãy tìm hiểu ChatClient")));

List<Message> firstWindow = memory.get(idA); // U1, A1, U2, A2

memory.add(idA, List.of(
        new UserMessage("U3: Repository là gì?"),
        new AssistantMessage("A3: Lớp lưu và truy xuất memory")));

List<Message> secondWindow = memory.get(idA); // U2, A2, U3, A3
List<Message> otherWindow = memory.get(idB);  // []
```

Thử gọi `memory.get(idA)` bằng một instance ứng dụng khác có cùng cấu hình cluster/keyspace: dữ liệu của idA vẫn có thể đọc lại nếu repository đã ghi thành công. Khởi động lại ứng dụng rồi đọc lại idA để xác minh **persistence**, sau đó mới chạy `clear` để dọn test.

**Kết quả dự kiến với `maxMessages(4)`:**

| Mốc | `idA` | `idB` |
| --- | --- | --- |
| Sau U1/A1 và U2/A2 | `[U1,A1,U2,A2]` | `[]` |
| Sau U3/A3 | `[U2,A2,U3,A3]` | `[]` |
| Sau khi restart ứng dụng, DB vẫn còn | `[U2,A2,U3,A3]` | `[]` |
| Sau `clear(idA)` | `[]` | `[]` |

Đây là hành vi logic của cửa sổ. Snapshot cũ có thể đã được ghi vật lý theo mô hình time-series, nhưng **`get(idA)` không vì vậy tự biến thành API lịch sử đầy đủ**. Nếu cần soát dữ liệu vật lý, kiểm tra bằng `cqlsh` có phân quyền và đối chiếu schema thực tế.

## 10. TTL, eviction và xóa dữ liệu là ba cơ chế khác nhau

| Cơ chế | Điều kiện | Tác dụng | Điều cần tránh hiểu nhầm |
| --- | --- | --- | --- |
| **Window eviction** | Thêm message vượt `maxMessages` | `ChatMemory` chọn message không còn trong context hiện hành | Không đảm bảo xóa mọi dấu vết trong time-series/backups |
| **Cassandra TTL** | Dữ liệu đến hạn được cấu hình | Dữ liệu lưu có thể hết hiệu lực và được Cassandra thu dọn theo cơ chế nội bộ | Không đếm số message, không phải lệnh xóa tức thời khỏi mọi bản sao |
| **Delete by conversation** | Người dùng/ứng dụng yêu cầu xóa hợp lệ | `deleteByConversationId` hoặc `ChatMemory.clear` loại trạng thái của ID trong repository | Không tự xóa log, export, bản sao lưu, vector index |

Ví dụ `time-to-live: 30d` là chính sách demo có giới hạn; không có giá trị TTL chung cho mọi hệ thống. Dữ liệu học tập ít nhạy cảm có thể có thời hạn khác dữ liệu sức khỏe/tài chính. TTL cần được quyết định theo quy định về dữ liệu, quyền riêng tư, chi phí lưu trữ và nhu cầu khôi phục.

Cassandra dùng **tombstone** khi dữ liệu bị xóa/hết hạn và thu dọn theo compaction. TTL không đồng nghĩa dữ liệu biến mất ngay khỏi mọi tệp/bản sao lưu. Theo dõi số lượng tombstone, độ trễ đọc và lịch compaction với cluster có lượng message lớn.

Nếu muốn lưu lịch sử chat đầy đủ lâu dài, nên thiết kế kho event có `messageId`, `conversationId`, `sequence`, role, payload, timestamp và quyền truy cập. **Đừng dùng các snapshot memory làm nguồn audit duy nhất**, nhất là khi có tool calls, media hoặc thông điệp bị giới hạn bởi retention.

## 11. Đồng thời ghi, consistency và khả năng mở rộng

`ChatMemoryRepository.saveAll` là thao tác **thay thế logic**. `MessageWindowChatMemory.add` thường thực hiện quy trình:

```text
Request A: read oldWindow -> merge newA -> trim -> saveAll
Request B: read oldWindow -> merge newB -> trim -> saveAll
```

Nếu cả A và B đọc cùng trạng thái ban đầu, thao tác cuối có thể làm **mất cập nhật** của thao tác còn lại. Cassandra là cơ sở dữ liệu phân tán nhưng không tự biến chuỗi đọc–sửa–ghi ở tầng ứng dụng thành một transaction duy nhất.

Các biện pháp cần cân nhắc:

- **Tuần tự hóa theo conversation ID** ở service/queue khi một người dùng gửi nhiều câu hỏi đồng thời. Trong môi trường nhiều instance, lock trong RAM của một instance là chưa đủ.
- Với thiết kế repository tự quản lý, dùng version hoặc **lightweight transaction (LWT/CAS)** nếu thực sự cần compare-and-set; kiểm thử chi phí/độ trễ vì LWT đắt hơn ghi thường.
- Đặt ID duy nhất cho request/message, xử lý retry có kiểm soát để không ghi trùng khi model hoặc network lỗi.
- Chọn consistency level phù hợp với nhu cầu: mức đọc/ghi phải được đo cùng replication factor, địa lý cluster và yêu cầu “đọc lại ngay lượt vừa ghi”.
- Giới hạn kích thước hội thoại/partition, phân phối tải theo tenant và theo dõi số snapshot/time-series bản ghi tích lũy.

**Mã conversation ID** nên vừa đủ để phân tách hội thoại, không chứa token truy cập hay PII đọc được nếu có thể tránh. Trong nhiều hệ thống, ID ngẫu nhiên kết hợp một bảng ánh xạ chủ sở hữu có phân quyền an toàn và dễ quản lý hơn ghép trực tiếp email/số điện thoại vào key.

## 12. Công cụ, dữ liệu nhiều định dạng và bộ nhớ ngữ nghĩa

### 12.1. Hạn chế khi lưu tool calls

Theo tài liệu Spring AI, `CassandraChatMemoryRepository` truyền thống **không hỗ trợ đầy đủ** các message liên quan đến tool calling: `AssistantMessage` chứa tool calls và `ToolResponseMessage` có thể bị **lọc khi save**. Vì thế, không dùng repository này như bằng chứng rằng mọi bước gọi tool đã được lưu.

`MessageChatMemoryAdvisor` ở cấu hình thông thường cũng chủ yếu lưu trao đổi người dùng và câu trả lời cuối sau khi tool hoàn tất. Khi một ứng dụng agent cần replay tool events, kiểm tra giải pháp **Session Memory** có repository hỗ trợ mọi loại sự kiện; nhánh Spring AI 2.1 có JDBC session repository, còn session store Cassandra được tài liệu ghi là đang nằm trong kế hoạch.

### 12.2. Metadata và thông điệp đa phương tiện

Một `Message` có thể chứa text, metadata, media hoặc các phần có cấu trúc. Trước khi lựa chọn backend, hãy xây phép thử **round-trip** cho đúng những kiểu dữ liệu mà ứng dụng dùng. Không suy ra rằng `getText()` đại diện đầy đủ cho nội dung cần serialize. Khi nâng cấp Spring AI hoặc driver, test lại việc bảo toàn role, thứ tự và dữ liệu mở rộng.

### 12.3. Cassandra repository khác Cassandra Vector Store

Cả hai có thể dùng Cassandra nhưng khác mục tiêu:

| Thành phần | Lưu dữ liệu gì? | Truy vấn tiêu biểu |
| --- | --- | --- |
| `CassandraChatMemoryRepository` | Snapshot/message của một conversation theo quy tắc memory | Lấy context theo `conversationId`, theo thời gian |
| `CassandraVectorStore` hoặc một `VectorStore` khác | Vector embedding và metadata của tài liệu/đoạn hội thoại | Truy hồi đoạn có nội dung tương tự truy vấn |

`VectorStoreChatMemoryAdvisor` có thể bổ sung ký ức dài hạn theo ngữ nghĩa, **không tự kích hoạt** chỉ vì đã cấu hình Cassandra repository. Khi lưu embedding, cần thêm embedding model, chính sách chỉ mục, lọc theo tenant và kiểm soát chi phí; độ liên quan theo vector không đồng nghĩa thứ tự thời gian của hội thoại.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| `NoHostAvailableException` / không kết nối được | Sai `contact-points`, port, mạng, TLS hoặc node chưa sẵn sàng | Kiểm tra `cqlsh`, firewall, driver và log Cassandra |
| Driver báo sai local datacenter | `local-datacenter` không khớp cluster | Xem datacenter của node và sửa `spring.cassandra.local-datacenter` |
| `InvalidQueryException: Keyspace ... does not exist` | Chưa tạo keyspace hoặc cấu hình lệch tên | Tạo keyspace/migration trước; thống nhất hai property `keyspace-name` và `repository.cassandra.keyspace` |
| `Unconfigured table` | `initialize-schema=false` nhưng table chưa được tạo; hoặc thiếu quyền DDL | Xem `DESCRIBE TABLE`, kiểm tra quyền/migration |
| Không nhận property repository | Dùng tiền tố `spring.ai.chat.memory.cassandra.*` cũ | Chuyển sang `spring.ai.chat.memory.repository.cassandra.*` trên nhánh 2.0.x |
| `NoUniqueBeanDefinitionException` | Vừa tự tạo repository vừa để auto-config tạo bean, hoặc có nhiều backend | Chọn một bean, `@Qualifier` khi thật sự cần nhiều repo |
| Sau restart không còn memory | Trước đó dùng `InMemoryChatMemoryRepository`, sai keyspace/ID, TTL hết hạn hoặc DB không bền | Xác định bean đang được inject; đọc đúng cluster/keyspace/ID; kiểm tra TTL |
| Câu trả lời quên nội dung đã nói lâu | `MessageWindowChatMemory` đã eviction hoặc TTL hết hạn | Tăng window có đo token; bổ sung summary/semantic memory khi được phép |
| Tool result biến mất | Cassandra repository truyền thống không hỗ trợ các message tool đầy đủ | Cân nhắc Session Memory cho workflow cần replay |
| Dữ liệu từ hai người dùng bị trộn | Conversation ID được tái sử dụng hoặc không kiểm tra quyền | Phân tách ID theo người dùng/thread và xác minh quyền ở backend |
| Mất một lượt khi gửi hai câu cùng lúc | Đọc–sửa–ghi cùng snapshot gây lost update | Tuần tự theo conversation ID; kiểm tra concurrency, retry |
| Đọc chậm theo thời gian | Partition quá lớn, quá nhiều snapshot/tombstone, truy vấn không theo khóa | Theo dõi partition/TTL, thiết kế query và retention |

## 14. Kiểm chứng bằng Integration Test

Vì Cassandra là phần thiết yếu của bài học, cần **test thực tế với một cluster test** (có thể do Testcontainers cung cấp) thay vì chỉ mock `ChatMemoryRepository`. Một kịch bản kiểm chứng:

1. Tạo keyspace riêng, cấu hình TTL ngắn chỉ trong môi trường test khi cần kiểm tra hết hạn.
2. Chạy ứng dụng với starter Cassandra; xác nhận bean `CassandraChatMemoryRepository` tồn tại, bảng được tạo hoặc migration hoàn tất.
3. Dùng `ChatMemory` với `maxMessages(4)`, thêm `U1/A1` và `U2/A2` cho ID A; đọc ra đúng thứ tự.
4. Thêm `U3/A3`, kiểm tra chỉ còn `U2/A2/U3/A3` cho **cửa sổ hiện hành**.
5. Đọc ID B khác chủ sở hữu: kết quả rỗng; API ứng dụng phải từ chối truy cập A nếu người dùng B yêu cầu.
6. Hủy context ứng dụng, tạo context mới trỏ đến **cùng Cassandra cluster**; kiểm tra vẫn đọc được cửa sổ hiện hành của A.
7. Gọi `clear(A)` hoặc `deleteByConversationId(A)` và kiểm tra lần đọc sau rỗng. Đối chiếu riêng chính sách xóa bản ghi lịch sử/backup theo môi trường.
8. Chạy hai request cùng ID với nhiều lượt ghi song song để đo lost update, thứ tự và trùng message. Nếu thất bại, bổ sung kiểm soát đồng thời ở service rồi chạy lại.

Một phép kiểm **không cần model provider** sau khi đã inject bean `ChatMemory` dùng Cassandra:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

@SpringBootTest
class CassandraMemoryIntegrationTest {

    @Autowired
    ChatMemory memory; // Bean Cassandra-backed đã được cấu hình maxMessages(4).

    @Test
    void separatesConversationsAndEvictsOldTurn() {
        String a = "test:student-a:thread-1";
        String b = "test:student-b:thread-1";
        memory.clear(a);
        memory.clear(b);

        memory.add(a, List.of(new UserMessage("U1"), new AssistantMessage("A1")));
        memory.add(a, List.of(new UserMessage("U2"), new AssistantMessage("A2")));
        memory.add(a, List.of(new UserMessage("U3"), new AssistantMessage("A3")));

        List<Message> actual = memory.get(a);
        assertEquals(List.of("U2", "A2", "U3", "A3"),
                actual.stream().map(Message::getText).toList());
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                actual.stream().map(Message::getMessageType).toList());
        assertEquals(List.of(), memory.get(b));

        memory.clear(a);
    }
}
```

Với project thực, bổ sung dependency test Spring Boot phù hợp và cấu hình Cassandra test đang chạy. Test ở trên kiểm chứng cửa sổ và cô lập theo ID; **chưa** kiểm chứng đủ persistence qua restart, TTL hay quyền truy cập qua HTTP, nên cần các phép thử riêng ở các bước trên.

## 15. Ghi chú nâng cấp và giới hạn API

Từ **Spring AI 2.1.0**, `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các repository JDBC/Cassandra/Neo4j/MongoDB/Redis truyền thống được đánh dấu **deprecated**, dự kiến loại bỏ trong **3.0.0**. API còn hoạt động ở nhánh 2.1 nhưng không nên thiết kế hệ thống mới phụ thuộc dài hạn mà thiếu kế hoạch nâng cấp.

**Session Memory** tách phần lưu sự kiện hội thoại khỏi việc chọn đoạn ngữ cảnh đưa vào prompt. Khi cần mọi bước tool calling, tính nhất quán sự kiện và lưu lịch sử có cấu trúc, hãy đánh giá Session Memory trước. Ở tài liệu 2.1, **JDBC session repository đã có**, còn các session store cho Cassandra và một số NoSQL khác được liệt kê trong **kế hoạch**; không giả định đã tồn tại chỉ vì `CassandraChatMemoryRepository` truyền thống có sẵn.

Nguồn tra cứu:

- [Spring AI 2.0 — Chat Memory và CassandraChatMemoryRepository](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0.1 Javadoc — CassandraChatMemoryRepository](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/repository/cassandra/CassandraChatMemoryRepository.html)
- [Spring AI 2.0.1 Javadoc — CassandraChatMemoryRepositoryConfig.Builder](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/repository/cassandra/CassandraChatMemoryRepositoryConfig.Builder.html)
- [Spring AI 2.0.1 Javadoc — cấu hình properties Cassandra repository](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/model/chat/memory/repository/cassandra/autoconfigure/CassandraChatMemoryRepositoryProperties.html)
- [Spring AI — tài liệu repository Cassandra và prefix properties đã cập nhật](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html)
- [Spring Boot 4.1 — kết nối Cassandra](https://docs.spring.io/spring-boot/4.1/reference/data/nosql.html)
- [Apache Cassandra — CQL partition, clustering và thứ tự dữ liệu](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html)
- [Spring AI — Upgrade Notes và Session Memory](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

## 16. Bài tập ứng dụng và tự đánh giá

**Tình huống:** Bạn vận hành trợ lý học tập có 2.000 người dùng, mỗi người có nhiều cuộc hội thoại. Yêu cầu: nhớ vài lượt gần nhất, hoạt động sau restart, xóa được memory khi học viên yêu cầu và không làm lộ thông điệp giữa các học viên.

1. Thiết kế cách cấp `conversationId` có gắn với người dùng và thread; giải thích vì sao phải kiểm tra quyền sở hữu ở service trước khi đọc/xóa.
2. Dựng Cassandra local, tạo keyspace `learning_memory`; khai báo starter Spring AI 2.0.x và property `spring.ai.chat.memory.repository.cassandra.*`. Kiểm tra `DESCRIBE TABLE` để xác nhận schema thật.
3. Tạo bean `MessageWindowChatMemory` dùng `CassandraChatMemoryRepository`, đặt `maxMessages(4)` và chạy test `U1/A1, U2/A2, U3/A3`. Ghi rõ cửa sổ cuối cùng.
4. Khởi động lại ứng dụng, dùng **cùng cluster/keyspace và conversation ID** để đọc lại. Phân biệt trạng thái memory đang đọc với snapshot cũ có thể còn trong time-series.
5. Bật TTL 30 ngày, mô tả dữ liệu nào chịu chính sách hết hạn và vì sao window eviction không đủ để đáp ứng yêu cầu xóa dữ liệu cá nhân.
6. Nêu cách ứng dụng xử lý hai request cùng ID chạy song song, trường hợp tool call không được repository hỗ trợ và nhu cầu semantic recall bằng `VectorStore`.
7. Nếu hệ thống mới chuyển sang Spring AI 2.1.x, giải thích lý do cần cân nhắc Session Memory và khả năng repository Cassandra hiện có chưa tương đương với session store.

**Tiêu chí đạt:** cấu hình kết nối đúng phiên bản, phân biệt partition/clustering/snapshot với cửa sổ `ChatMemory`, đọc lại memory sau restart, thực hiện xóa và cô lập ID, hiểu TTL, concurrency, giới hạn tool message và hướng nâng cấp.
