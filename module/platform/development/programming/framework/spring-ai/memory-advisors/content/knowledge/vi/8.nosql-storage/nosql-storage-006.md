# Cấu hình kết nối, schema hoặc chỉ mục theo từng hệ lưu trữ

## 1. Bối cảnh và mục tiêu

Trong một ứng dụng Spring AI, người dùng có thể nhắn “Tôi đang học Java 21”, rồi ở lượt sau hỏi “Hãy đưa ví dụ phù hợp với phiên bản của tôi”. Để trợ lý hiểu ngữ cảnh, ứng dụng cần lưu và truy xuất thông điệp của **đúng cuộc hội thoại**. Khi nhiều người dùng trò chuyện đồng thời hoặc ứng dụng chạy trên nhiều instance, việc chỉ lưu thông điệp trong RAM không còn đáp ứng được yêu cầu giữ dữ liệu qua lần khởi động.

Chương **Lưu trữ NoSQL** của module **SPRING_AI_MEMORY_ADVISORS** tập trung vào cách kết nối `ChatMemoryRepository` với những hệ lưu trữ khác nhau, chuẩn bị **collection, bảng, cấu trúc đồ thị hoặc chỉ mục tìm kiếm** theo đặc điểm riêng của chúng. Nền tảng của toàn module vẫn là quản lý ngữ cảnh hội thoại qua `ChatMemory`, `ChatMemoryRepository`, Advisor và `ChatClient`; giới hạn cửa sổ thông điệp, kết hợp bộ nhớ ngữ nghĩa với Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm của `ChatMemory`, repository và dịch vụ NoSQL thực tế.
2. Chọn một **starter Chat Memory Repository** tương ứng với MongoDB, Redis, Cassandra hoặc Neo4j.
3. Đặt thuộc tính kết nối đúng **namespace**, đặc biệt phân biệt `spring.data.mongodb.*`, `spring.cassandra.*`, `spring.neo4j.*` và `spring.ai.chat.memory.repository.redis.*`.
4. Giải thích khi nào cần **collection**, **TTL index**, **CQL table**, **Neo4j index** hoặc **Redis Search index**; tránh sử dụng cùng một cách khởi tạo cho mọi database.
5. Kiểm tra ứng dụng có đọc/ghi đúng `conversationId` và truy xuất thông điệp sau restart hay không.
6. Nhận biết những rủi ro thực tế: TTL, nội dung nhạy cảm, lọc theo tenant, thứ tự tin nhắn, xử lý đồng thời và khả năng lưu tool messages.

> **Lưu ý phiên bản:** Các ví dụ repository trong bài mô tả **Chat Memory API** của Spring AI 2.0/2.1. Tài liệu Spring AI **2.1.0** đánh dấu `ChatMemory`, `MessageChatMemoryAdvisor` và các repository JDBC/Cassandra/MongoDB/Neo4j/Redis là *deprecated*, dự kiến loại bỏ ở **3.0.0**. **Session Memory** là hướng thay thế; trong tài liệu 2.1.0, JDBC Session Repository đã có, còn các session store NoSQL tương ứng được đưa vào kế hoạch. Không giả định một dependency NoSQL Chat Memory cũ có thể tự chuyển thành Session Repository.

## 2. Kiến trúc: repository khác với chiến lược giữ ngữ cảnh

`ChatMemory` có các thao tác như `add(conversationId, messages)`, `get(conversationId)` và `clear(conversationId)`. Một implementation phổ biến, `MessageWindowChatMemory`, quyết định giữ tối đa bao nhiêu thông điệp gần đây. `ChatMemoryRepository` mới là thành phần giao tiếp với cơ sở dữ liệu.

```mermaid
flowchart TD
    USER["Người học"] --> CLIENT["ChatClient"]
    CLIENT --> ADV["MessageChatMemoryAdvisor"]
    ADV <-->|"get / add theo conversationId"| MEM["MessageWindowChatMemory"]
    MEM <-->|"saveAll / findByConversationId / delete"| REPO["ChatMemoryRepository"]
    REPO --> MONGO[("MongoDB: collection + indexes")]
    REPO --> REDIS[("Redis Stack: JSON + search index")]
    REPO --> CASS[("Cassandra: keyspace + CQL table")]
    REPO --> NEO[("Neo4j: nodes + relationships + indexes")]
    ADV --> MODEL["ChatModel / LLM"]
    MODEL --> ADV
    ADV --> CLIENT
    CLIENT --> USER
```

Các nhánh NoSQL trong sơ đồ là **những lựa chọn thay thế**: một ứng dụng demo thông thường chọn **một** repository làm nguồn lưu Chat Memory, chứ không đồng thời dùng cả bốn để tự động đồng bộ cùng một cuộc hội thoại.

| Lớp | Quyết định chính | Không nên nhầm với |
| --- | --- | --- |
| `ChatClient` + `MessageChatMemoryAdvisor` | Message nào được cấp cho model trước lượt gọi và ghi lại sau lượt gọi. | Cấu hình database hoặc cơ chế phân quyền. |
| `MessageWindowChatMemory` | Chính sách giữ message trong cửa sổ; chẳng hạn `maxMessages(10)`. | Nhật ký lịch sử đầy đủ. |
| `ChatMemoryRepository` | Cách đọc/ghi/xóa message theo `conversationId`. | Chiến lược ngữ nghĩa để chọn thông tin cho prompt. |
| Database NoSQL | Kết nối, lưu bền vững, mô hình dữ liệu, index, TTL, sao lưu. | Bảo đảm model sẽ nhớ hoặc trả lời đúng mọi chi tiết. |
| Vector Store | Lưu embedding và truy hồi theo độ tương đồng. | Kho chat memory theo thứ tự message. |

**Cần phân biệt:** MongoDB/Redis/Cassandra/Neo4j dưới dạng **Chat Memory Repository** lưu **message**. Một Vector Store chạy trên MongoDB, Redis hay Neo4j lưu **embedding và tài liệu để tìm theo ngữ nghĩa**. Cùng một công nghệ database không có nghĩa cùng schema, index hoặc API. `VectorStoreChatMemoryAdvisor` có thể bổ sung truy hồi ngữ nghĩa nhưng không tạo, sửa hay thay thế các collection/index chat memory ở bài này.

## 3. Bảng so sánh bốn hệ lưu trữ được Spring AI hỗ trợ

| Hệ lưu trữ | Repository / starter | Dữ liệu vật lý | Khởi tạo / index chủ yếu | Cấu hình hết hạn |
| --- | --- | --- | --- | --- |
| **MongoDB** | `MongoChatMemoryRepository` / `spring-ai-starter-model-chat-memory-repository-mongodb` | Collection `ai_chat_memory`, các document message | Tạo collection nếu thiếu; tạo index theo cấu hình `create-indices` | `spring.ai.chat.memory.repository.mongo.ttl` tính bằng **giây**; cần xem TTL index. |
| **Redis Stack** | `RedisChatMemoryRepository` / `spring-ai-starter-model-chat-memory-repository-redis` | RedisJSON documents, key prefix và Redis Search index | Tự tạo **search index** khi `initialize-schema=true` | `spring.ai.chat.memory.repository.redis.time-to-live` như `24h`, `30d`. |
| **Cassandra** | `CassandraChatMemoryRepository` / `spring-ai-starter-model-chat-memory-repository-cassandra` | Keyspace + bảng CQL `ai_chat_memory` (mặc định) có dạng time-series | Có cơ chế tạo bảng khi startup; cần keyspace và quyền CQL phù hợp | `spring.ai.chat.memory.cassandra.time-to-live`; TTL của các bản ghi Cassandra. |
| **Neo4j** | `Neo4jChatMemoryRepository` / `spring-ai-starter-model-chat-memory-repository-neo4j` | Node cuộc hội thoại và message, quan hệ đồ thị | Repository bảo đảm index cho conversation ID và message index | Không có thuộc tính TTL Chat Memory tiêu chuẩn giống Mongo/Redis trong bảng cấu hình chính thức. |

**Cosmos DB** có một module Chat Memory Repository **bên ngoài** do đội Azure Cosmos DB duy trì. Không nên tự giả định các property hay schema của module này giống MongoDB starter trong Spring AI core. Khi chọn Cosmos DB, dùng chính tài liệu của integration đó và kiểm tra phiên bản tương thích.

Các chi tiết mặc định có thể thay đổi giữa các phiên bản Spring AI/Spring Boot. Ví dụ trong phần tiếp theo sử dụng **một bộ dependency được quản lý bởi Spring AI BOM thống nhất** và minh họa cấu hình cho database chạy ở môi trường phát triển. Với môi trường production, đặt tên database, quyền, TLS, retention và công cụ triển khai schema theo chính sách của tổ chức.

## 4. Chuẩn bị chung cho mọi ví dụ

### 4.1. Chọn một starter

Với Maven, dependency của từng trường hợp như sau. **Chỉ thêm starter của hệ bạn chọn**, trừ khi ứng dụng có nhu cầu triển khai nhiều repository và đã chủ động chọn bean bằng `@Qualifier`:

```xml
<!-- Chọn MỘT trong bốn dependency sau cho bài tập. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-mongodb</artifactId>
</dependency>

<!-- Redis Stack:
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-redis</artifactId>
</dependency>
-->

<!-- Cassandra:
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-cassandra</artifactId>
</dependency>
-->

<!-- Neo4j:
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-neo4j</artifactId>
</dependency>
-->
```

Mẫu trên minh họa **tọa độ artifact**, không phải một `pom.xml` hoàn chỉnh. Phần dependency management, Spring Boot parent, Java version và model starter (nếu gọi LLM) phải tương thích với phiên bản Spring AI của dự án. Nếu muốn chạy demo không cần LLM, chỉ cần bean repository và `ChatMemory`.

### 4.2. Khai báo một ChatMemory dùng repository đã cấu hình

Đây là cấu hình chung dùng được với bất kỳ bean `ChatMemoryRepository` phù hợp nào do starter tạo ra:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NoSqlMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }
}
```

Điều kiện là Spring có **một bean repository thích hợp**. Nếu classpath có nhiều starter hoặc bạn tự tạo nhiều bean repository, cần chỉ định rõ bean được dùng bằng `@Qualifier` và tránh cấu hình lẫn kho dữ liệu.

`maxMessages(10)` là giới hạn **số message** trong bộ nhớ mà Advisor lấy lại cho model, không phải 10 lượt và cũng không phải 10 token. Việc giới hạn chi phí prompt vẫn phải tính kích thước message, system prompt, RAG và đầu ra dự kiến.

### 4.3. Kiểm tra trực tiếp, không cần ChatModel

Chương trình Spring Boot dưới đây minh họa ghi hai lượt và đọc lại từ repository đã chọn:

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
class NoSqlRoundTripDemo {

    @Bean
    CommandLineRunner checkStorage(ChatMemory memory) {
        return args -> {
            String id = UUID.randomUUID().toString();
            System.out.println("Conversation ID: " + id);

            memory.add(id, List.of(
                    new UserMessage("Tôi đang học Java 21."),
                    new AssistantMessage("Tôi sẽ ưu tiên ví dụ Java 21.")
            ));
            memory.add(id, List.of(
                    new UserMessage("Hãy giải thích ChatMemoryRepository."),
                    new AssistantMessage("Nó là tầng lưu/đọc thông điệp.")
            ));

            List<Message> messages = memory.get(id);
            System.out.println("Message còn giữ: " + messages.size());
            for (Message message : messages) {
                System.out.printf("%s: %s%n",
                        message.getMessageType(), message.getText());
            }
        };
    }
}
```

Ở một repository đã kết nối tốt, với hai lượt đơn giản và cửa sổ đủ lớn, ta thường thấy **4 message**, theo thứ tự USER → ASSISTANT → USER → ASSISTANT. Lưu lại mã ID được in ra; để kiểm tra persistence, khởi động lại ứng dụng, **không xóa database**, và thử `memory.get(idDaLuu)` bằng đúng ID cũ. Runner trên sinh **ID mới mỗi lần chạy**, nên muốn đọc lại một conversation cũ phải sửa demo hoặc cung cấp ID từ cấu hình/đầu vào hợp lệ.

Kết quả thực tế còn phụ thuộc thời hạn TTL, chính sách giữ message và giới hạn repository. Nếu kết quả rỗng, hãy kiểm tra **đúng database, đúng ID, index/schema, TTL và loại repository** trước khi quy cho model.

## 5. MongoDB: kết nối, collection và TTL index

### 5.1. Khi nào dùng MongoDB?

`MongoChatMemoryRepository` phù hợp khi ứng dụng đã sử dụng MongoDB và muốn lưu chat message dưới dạng document, với khả năng triển khai nhanh, sao lưu và truy vấn theo thuộc tính. Spring AI tự tạo collection **`ai_chat_memory`** khi thiếu. Repository đọc message theo thứ tự timestamp tăng dần.

**Lưu ý:** `MongoChatMemoryRepository` không hỗ trợ đầy đủ các message tool calling. Các `AssistantMessage` có tool call và `ToolResponseMessage` bị lọc bỏ khi lưu theo tài liệu của Spring AI 2.1. Không dùng repository này làm nguồn audit duy nhất khi sản phẩm phải phục dựng mọi vòng tool execution.

### 5.2. Cấu hình kết nối mẫu

Với ứng dụng Spring Boot sử dụng namespace `spring.data.mongodb` (ví dụ Spring Boot 3.x), cấu hình một MongoDB **đã chạy và có quyền truy cập**:

```yaml
spring:
  data:
    mongodb:
      uri: ${MONGODB_URI:mongodb://localhost:27017/spring_ai_learning}
  ai:
    chat:
      memory:
        repository:
          mongo:
            create-indices: true
            ttl: 86400
```

Ở đây:

- `MONGODB_URI` là URI kết nối đọc từ biến môi trường; chỉ giá trị fallback localhost dùng cho máy phát triển. Nếu chạy MongoDB Atlas, truyền URI TLS có xác thực qua biến môi trường hoặc secret store.
- `spring.ai.chat.memory.repository.mongo.create-indices=true` cho phép repository tạo/cập nhật index khi khởi động; **mặc định là `false`**.
- `ttl: 86400` nghĩa là **86.400 giây = 24 giờ**. Theo tài liệu, `ttl: 0` (hoặc không đặt) là lưu không hết hạn tự động.
- Spring Boot 4 có thể thay đổi namespace cấu hình MongoDB so với Spring Boot 3; phải đối chiếu **configuration properties của Spring Boot đang sử dụng** khi kết nối không hoạt động.

**Thời hạn lưu thuộc về mục tiêu nghiệp vụ**, không có giá trị “24 giờ” mặc định cho mọi chatbot. Ví dụ học tập đặt TTL ngắn để dễ quan sát; hệ thống thật phải xác định thời gian lưu, yêu cầu xóa và nhu cầu truy xuất từ người dùng.

### 5.3. Kiểm tra collection và index

Trong `mongosh` kết nối đến **đúng database demo**:

```javascript
use spring_ai_learning

// Xác định collection có tồn tại không.
show collections

// Liệt kê các index hiện có (bao gồm TTL nếu được tạo).
db.ai_chat_memory.getIndexes()

// Quan sát document, giới hạn output để tránh in nhiều dữ liệu nhạy cảm.
db.ai_chat_memory.find({}, { _id: 1 }).limit(5)
```

**Không tự suy diễn tên field trong document** từ ví dụ khác: bản lưu cụ thể do repository và version quyết định. Khi cần truy vấn theo conversation, kiểm tra một document thử nghiệm đã tạo rồi dùng đúng tên field; tránh viết query production dựa trên phỏng đoán. Mục đích của `getIndexes()` là kiểm tra index thực sự được tạo, không phải chỉ tin property trong YAML.

MongoDB TTL index dọn document **bất đồng bộ**, nên document hết hạn không nhất thiết biến mất đúng giây được cấu hình. Nếu đổi TTL và bật `create-indices`, Spring AI có thể **drop và tạo lại TTL index**. Trên collection lớn, đây là thao tác cần xem xét tác động, thực hiện bằng quy trình triển khai có kiểm soát; không chỉnh TTL trực tiếp ở production rồi giả định không ảnh hưởng index.

### 5.4. Những lỗi phổ biến

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không tạo được bean repository | Thiếu starter hoặc không có `MongoTemplate`/kết nối. | Kiểm tra dependency và cấu hình MongoDB của đúng Spring Boot version. |
| Không thấy index mong muốn | `create-indices=false` hoặc user thiếu quyền. | Kiểm tra `getIndexes()` và quyền tạo index. |
| Message biến mất sau một thời gian | TTL đã bật, hoặc cửa sổ memory đã loại message cũ. | Xem TTL index và `maxMessages`. |
| Chạy lại ứng dụng vẫn không thấy dữ liệu | Kết nối sang database khác, dùng ID mới hoặc dữ liệu đã hết hạn. | Đối chiếu URI đã che credentials, database, ID và TTL. |

## 6. Redis Stack: RedisJSON và Redis Search index

### 6.1. Điều kiện hệ thống

`RedisChatMemoryRepository` của Spring AI dùng **Redis Stack**, cần **Redis Query Engine/Search và RedisJSON**. Một Redis key-value tối giản **không đáp ứng** toàn bộ yêu cầu này. Tài liệu Spring AI ghi yêu cầu Redis Stack **7.0+** (hoặc Redis tương thích có các tính năng cần thiết).

Repository lưu message dưới dạng JSON, tạo **search index** hỗ trợ tìm theo nội dung, loại message, thời gian và metadata. Nó cung cấp thêm `AdvancedRedisChatMemoryRepository` để chạy các truy vấn này, ngoài `ChatMemoryRepository` thông thường.

### 6.2. Cấu hình kết nối

Redis Chat Memory starter sử dụng **namespace riêng** `spring.ai.chat.memory.repository.redis`. Đừng chỉ cấu hình `spring.data.redis.*` rồi mặc định rằng repository Redis Chat Memory sẽ nhận đủ host/password.

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            host: ${CHAT_REDIS_HOST:localhost}
            port: ${CHAT_REDIS_PORT:6379}
            username: ${CHAT_REDIS_USERNAME:default}
            password: ${CHAT_REDIS_PASSWORD:}
            index-name: chat-memory-idx
            key-prefix: 'chat-memory:'
            time-to-live: 24h
            initialize-schema: true
            max-conversation-ids: 1000
            max-messages-per-conversation: 1000
```

Giải thích:

- `host`/`port`/`username`/`password` là cấu hình kết nối. Production cần ACL, TLS, secret và phân đoạn mạng phù hợp; tham số TLS cụ thể phải theo client/phiên bản đang dùng.
- `index-name` là **tên Redis Search index** (mặc định `chat-memory-idx`). `key-prefix` (mặc định `chat-memory:`) xác định không gian khóa message. Thay đổi chúng có thể khiến chương trình **không tìm thấy dữ liệu cũ** dù Redis vẫn còn key.
- `time-to-live: 24h` là thời gian sống của các key được repository quản lý; **không đặt** thì không hết hạn tự động theo repository.
- `initialize-schema: true` (mặc định) tạo Search index khi chưa có. “Schema” ở đây là **định nghĩa index/field cho RedisJSON**, không phải bảng SQL.
- `max-conversation-ids` và `max-messages-per-conversation` giới hạn lượng kết quả đọc của repository; **khác với** `MessageWindowChatMemory.maxMessages` và không phải một policy an toàn dữ liệu hoàn chỉnh.

Nếu Redis ở máy demo **không có xác thực**, cấu hình mẫu sử dụng placeholder rỗng ở `password`; môi trường thật nên đặt secrets theo cơ chế triển khai. Không commit credential hay để mật khẩu thật trong `application.yml`.

### 6.3. Kiểm tra module và index

Sau khi kết nối tới Redis đúng môi trường, sử dụng `redis-cli`:

```text
MODULE LIST
FT._LIST
FT.INFO chat-memory-idx
SCAN 0 MATCH chat-memory:* COUNT 20
```

`MODULE LIST` giúp xác minh Redis Stack có module/khả năng Search và JSON phù hợp; trên Redis phiên bản mới, tên module có thể khác. `FT.INFO` hiển thị schema/field của index, `SCAN` giúp tìm một nhóm nhỏ các key. **Không sử dụng `KEYS *` trên production** vì quét toàn bộ keyspace có thể ảnh hưởng hiệu năng.

Nếu `FT.INFO` báo “Unknown Index name”, cần kiểm tra `initialize-schema`, tên index và quyền ACL. Nếu lệnh `FT.*` hoặc `JSON.*` không tồn tại, máy chủ Redis đang dùng có thể thiếu tính năng bắt buộc. Nếu Redis Search index vẫn tồn tại nhưng key hết TTL, truy vấn không trả message vì dữ liệu đã hết hạn.

### 6.4. Chỉ mục metadata tùy chỉnh

Spring AI cho phép khai báo metadata field để hỗ trợ tìm kiếm hiệu quả theo các kiểu **`tag`**, **`text`** và **`numeric`**:

```properties
spring.ai.chat.memory.repository.redis.metadata-fields[0].name=category
spring.ai.chat.memory.repository.redis.metadata-fields[0].type=tag
spring.ai.chat.memory.repository.redis.metadata-fields[1].name=qualityScore
spring.ai.chat.memory.repository.redis.metadata-fields[1].type=numeric
spring.ai.chat.memory.repository.redis.metadata-fields[2].name=topic
spring.ai.chat.memory.repository.redis.metadata-fields[2].type=text
```

Chọn:

- **`tag`** cho lọc giá trị như `category=JAVA`.
- **`numeric`** cho điều kiện số như score trong khoảng.
- **`text`** cho tìm nội dung văn bản.

Các metadata được index không nên tùy tiện chứa email, số điện thoại, token hoặc thông tin nhạy cảm. Đổi định nghĩa metadata có thể yêu cầu quản lý lại index; cần giám sát thời gian và quyền tạo index trên hệ production.

`AdvancedRedisChatMemoryRepository` có thể tìm message **xuyên nhiều cuộc hội thoại**, ví dụ theo loại hoặc nội dung. Chức năng này phải được bảo vệ quyền và lọc user/tenant ở tầng nghiệp vụ. Không trả trực tiếp kết quả truy vấn toàn cục cho bất kỳ user đã đăng nhập nào.

### 6.5. Phân biệt Redis Chat Memory và Redis Vector Store

Hai starter khác nhau:

```text
spring-ai-starter-model-chat-memory-repository-redis
spring-ai-starter-vector-store-redis
```

Chat Memory Repository dùng JSON và index để quản lý **message theo hội thoại**; Redis Vector Store dùng embedding/index vector để **tìm document theo độ tương đồng**. Cài starter thứ nhất không tự cấu hình embedding model hay index vector. Cài starter thứ hai không tự thay thế `ChatMemoryRepository`.

## 7. Cassandra: keyspace, bảng CQL và TTL

### 7.1. Mô hình lưu trữ

`CassandraChatMemoryRepository` sử dụng Cassandra để ghi message trong một **keyspace** và bảng **`ai_chat_memory`** theo cấu trúc time-series. Tài liệu Spring AI mô tả repository có thể giữ vết các **cửa sổ hội thoại đã được ghi** theo thời gian, hữu ích khi cần quan sát biến động memory; khác với giả định rằng mọi repository đều chỉ ghi đè một bản snapshot.

Thiết kế bảng Cassandra phụ thuộc **partition key**, **clustering key** và quy tắc truy vấn. Không chuyển nguyên xi DDL MongoDB hoặc schema SQL sang CQL. Việc tự thêm index phụ không nhất thiết giúp truy vấn tốt hơn: cần hiểu truy vấn do repository hỗ trợ và dữ liệu được phân vùng theo conversation như thế nào.

### 7.2. Cấu hình kết nối và bảng

Ví dụ cho một Cassandra cluster phát triển tại localhost, datacenter `datacenter1`:

```yaml
spring:
  cassandra:
    contact-points: localhost
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: springframework
  ai:
    chat:
      memory:
        cassandra:
          keyspace: springframework
          table: ai_chat_memory
          time-to-live: 2592000
```

Trong cấu hình này:

- `spring.cassandra.*` thuộc cấu hình kết nối Cassandra của Spring Boot: contact point, native protocol port, datacenter và keyspace mặc định.
- `spring.ai.chat.memory.cassandra.*` thuộc cấu hình repository Cassandra trong tài liệu Spring AI 2.1. `keyspace` mặc định `springframework`; `table` mặc định `ai_chat_memory`.
- `2592000` giây là **30 ngày** TTL trong ví dụ; thời lượng này chỉ minh họa, không phải yêu cầu bắt buộc.
- Keyspace `springframework` phải tồn tại hoặc được provision theo cách mà **phiên bản và quyền ứng dụng** hỗ trợ. Không mặc định app có quyền tạo keyspace.

**Chú ý khác biệt trong tài liệu:** bảng cấu hình chính thức liệt kê `spring.ai.chat.memory.cassandra.initialize-schema`, nhưng mục “Schema Initialization” lại đưa `spring.ai.chat.memory.repository.cassandra.initialize-schema=false` để tắt tạo bảng. Vì có hai tiền tố khác nhau trong chính tài liệu, hãy **đối chiếu metadata cấu hình hoặc lớp auto-configuration của đúng dependency/version** trước khi áp dụng thuộc tính tắt tạo schema. Đừng giả định cả hai tên đều hoạt động. Cấu hình mẫu ở trên chủ động không đặt thuộc tính này; khi triển khai production, quản lý tạo bảng qua quy trình đã xác minh.

### 7.3. Kiểm tra bảng và schema bằng cqlsh

Với tài khoản CQL đủ quyền đọc metadata và keyspace tương ứng:

```sql
DESCRIBE KEYSPACE springframework;
DESCRIBE TABLE springframework.ai_chat_memory;
```

Sau khi app tạo message thử nghiệm, xác định partition/clustering key thực tế từ `DESCRIBE TABLE`. Chỉ viết câu `SELECT` theo khóa đã quan sát để tránh full scan không được Cassandra hỗ trợ hiệu quả. Không dùng `ALLOW FILTERING` như một “bản sửa” mặc định cho truy vấn không đúng mô hình dữ liệu.

Do Cassandra có cơ chế phân tán và TTL, hãy kiểm tra **consistency level**, đồng hồ các node, thời gian sống và thứ tự đọc theo timestamp mà repository thực hiện. TTL không phải một công cụ thay thế chính sách xóa dữ liệu nhạy cảm xuyên các bản sao lưu.

**Giới hạn tool messages:** tài liệu Spring AI nêu `CassandraChatMemoryRepository` lọc các `AssistantMessage` chứa tool call và `ToolResponseMessage` khi lưu. Không dùng nó một mình để phục dựng chính xác vòng gọi tool.

### 7.4. Khi nào cần tối ưu index?

Trong Cassandra, một câu hỏi đúng hơn “có cần thêm secondary index không?” là “repository truy vấn bằng **partition key và clustering key** nào?”. Nếu workload chỉ đọc message của một conversation theo thứ tự, schema phục vụ kiểu truy vấn đó thường quan trọng hơn một index mới tùy ý.

Trên production, cân nhắc số message theo partition, chiến lược retention/TTL, compaction và chi phí đọc dữ liệu cũ. Các biện pháp này cần được đo trên workload thực tế; không coi một giá trị TTL là tối ưu cho mọi hệ thống.

## 8. Neo4j: kết nối, nhãn node và index đồ thị

### 8.1. Khác biệt của mô hình property graph

`Neo4jChatMemoryRepository` lưu conversation và các message dưới dạng **nodes và relationships**. Spring AI đọc message theo **message index** tăng dần để phục hồi thứ tự. Repository có thể lưu thêm cấu trúc cho tool call, metadata hoặc media tùy API và loại message được hỗ trợ.

Neo4j thường phù hợp khi ứng dụng đã có đồ thị tri thức hoặc cần liên kết thêm dữ liệu quan hệ; tuy nhiên **đồ thị message theo conversation** vẫn không mặc nhiên là Vector Store hay kho tri thức của model.

### 8.2. Cấu hình kết nối

Ví dụ Spring Boot với Neo4j ở local, credentials lấy từ biến môi trường:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          neo4j:
            session-label: Session
            message-label: Message
            tool-call-label: ToolCall
            metadata-label: Metadata
            tool-response-label: ToolResponse
            media-label: Media
```

Các nhãn trên là giá trị mặc định, nên có thể bỏ phần `spring.ai.chat.memory.repository.neo4j` khi không cần chỉnh. Nếu đổi nhãn, chỉ dùng các định danh hợp lệ: **bắt đầu bằng chữ hoặc dấu gạch dưới**, các ký tự tiếp theo là chữ, chữ số hoặc dấu gạch dưới. Ví dụ `Chat_Message` hợp lệ, `chat-memory` không hợp lệ; Spring AI có thể ném `IllegalArgumentException` khi khởi động nếu cấu hình nhãn sai.

### 8.3. Neo4j khởi tạo index như thế nào?

Theo Spring AI 2.1, repository **tự bảo đảm index cho conversation IDs và message indices**. Nếu dùng nhãn tùy chỉnh hợp lệ, index sẽ được tạo cho các nhãn đó. Tài liệu không yêu cầu chạy script tạo bảng trước như JDBC; nhưng database phải sẵn sàng, app phải kết nối được và tài khoản cần quyền tạo index/constraint tương ứng khi khởi động.

Kiểm tra trong Neo4j Browser hoặc `cypher-shell`:

```cypher
SHOW INDEXES;

MATCH (n:Session)
RETURN count(n) AS sessionNodes;

MATCH (n:Message)
RETURN count(n) AS messageNodes;
```

Truy vấn trên dùng **nhãn mặc định** và chỉ đếm node. Nếu đã cấu hình `session-label`/`message-label` khác, thay bằng nhãn thực tế. Với môi trường nhiều người dùng, không cho một người dùng thông thường tự duyệt toàn bộ các node hoặc chạy truy vấn graph không được phân quyền.

**Không tự tạo vector index** chỉ để `Neo4jChatMemoryRepository` hoạt động. Index message/conversation và vector index phục vụ similarity search là hai cấu trúc có mục tiêu khác nhau.

### 8.4. Khi đổi nhãn phải chú ý migration

Thay `message-label: Message` thành `message-label: ChatMessage` chỉ thay cách repository tìm và tạo cấu trúc mới; nó **không tự đổi nhãn của các node cũ** nếu chưa có quy trình migration tương ứng. Dữ liệu cũ có thể còn tồn tại nhưng không được ứng dụng truy vấn theo nhãn mới.

Do đó khi nâng cấp:

1. Sao lưu database/đồ thị.
2. Ghi lại nhãn cũ, nhãn mới và index/constraint hiện có.
3. Thử migration trên một bản sao dataset.
4. Kiểm tra số session/message và kết quả `findByConversationId` trước/sau.
5. Chỉ triển khai cấu hình mới sau khi xác minh dữ liệu lịch sử được truy cập đúng.

## 9. Cấu hình index không giống cấu hình TTL

Đây là điểm thường gây nhầm lẫn khi chuyển từ database này sang database khác.

| Vấn đề | MongoDB | Redis Stack | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| **Định dạng** | BSON document. | RedisJSON document/key. | CQL rows trong bảng time-series. | Node/relationship. |
| **“Schema init”** | Tạo collection; tùy chọn tạo index. | Tạo Redis Search index. | Tạo CQL table (với keyspace/permission phù hợp). | Đảm bảo index với label đã cấu hình. |
| **Index phục vụ đọc** | Index collection, có thể có TTL index. | Redis Query Engine / FT index. | Partition và clustering key; tối ưu theo query. | Index conversation ID và message order. |
| **TTL tiêu chuẩn của repository** | TTL tính giây. | TTL cho key, dạng thời lượng. | TTL cho bản ghi. | Không có property TTL Chat Memory tương đương trong danh sách chính thức. |
| **Điều cần kiểm chứng** | `getIndexes()`, document và thời điểm xóa TTL. | `FT.INFO`, RedisJSON, key và TTL. | `DESCRIBE TABLE`, partition/clustering, TTL. | `SHOW INDEXES`, nhãn node/quan hệ. |

TTL chỉ trả lời **“dữ liệu có thể tự hết hạn khi nào?”**; index giúp trả lời **“truy vấn dữ liệu bằng cách nào cho hiệu quả?”**. Hai cơ chế không thay thế nhau. TTL cũng có thể làm trợ lý mất ngữ cảnh giữa hai lượt dù `conversationId` đúng; application nên xử lý tình huống không còn dữ liệu một cách rõ ràng.

## 10. Tích hợp repository với ChatClient và Conversation ID

Sau khi xác minh kết nối NoSQL bằng ví dụ không gọi model, hãy tích hợp với `ChatClient`. Giả định ứng dụng đã cấu hình một `ChatModel`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatClientMemoryConfiguration {
    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

Lời gọi hai lượt dùng **cùng một mã hội thoại**:

```java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "6d710f1e-a1e1-4d13-834f-d1e3efb5eb56";

String first = chatClient.prompt()
        .user("Mình đang học Java 21.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Mình đang học Java phiên bản nào?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

ID trong ví dụ là giá trị **minh họa**. Ứng dụng thật nên sinh ID phía server, ánh xạ ID đến user/tenant, kiểm tra quyền sở hữu trước mỗi lượt và tránh dùng một ID mẫu cố định cho tất cả người dùng.

**Đặc biệt quan trọng:** Spring AI yêu cầu tham số conversation ID trong Advisor context **ở từng request**. Giữ một instance `ChatClient` không làm cho lượt sau tự có ID của lượt trước. Nếu quên ID khi dùng Memory Advisor, có thể nhận `IllegalArgumentException`.

Nếu gọi LLM thành công nhưng không nhớ Java 21, đừng chỉ chỉnh index. Hãy kiểm tra tuần tự:

1. Hai request có đúng **cùng conversation ID** không?
2. Advisor đã đăng ký vào `ChatClient` chưa?
3. `chatMemory.get(id)` đọc được message lượt một không?
4. Repository có kết nối đúng database/collection/index không?
5. TTL đã hết hoặc `maxMessages` đã loại message cũ chưa?
6. Prompt và model có đủ khả năng sử dụng nội dung đã truy hồi không?

## 11. Phân quyền, bảo mật và tính nhất quán

### 11.1. Không nhầm ID cuộc hội thoại với quyền truy cập

`conversationId` là khóa tra cứu, **không phải token chứng thực**. Nếu endpoint cho phép client gửi ID của một người khác và dùng trực tiếp `ChatMemory.get(id)`, dữ liệu có thể bị đọc lẫn. Rủi ro tương tự xuất hiện trong Redis advanced search, Mongo queries hoặc Neo4j graph queries khi ứng dụng quên lọc tenant.

Thiết kế tối thiểu nên có:

- `userId` và `tenantId` lấy từ danh tính **đã xác thực**.
- Bản ghi quản lý conversation gồm `conversationId` và owner/tenant, được server kiểm tra trước mọi thao tác đọc/ghi/xóa.
- Tài khoản database với quyền tối thiểu, kết nối TLS khi phù hợp, secret không đưa vào source code.
- Giới hạn hoặc loại bỏ việc ghi prompt, response và nội dung nhạy cảm vào log/trace mặc định.
- Chính sách retention, xóa trên memory, history, vector index và bản sao lưu theo yêu cầu.

Một prefix key như `tenant-a:` trong Redis hoặc một nhãn node như `Message` trong Neo4j **không thay thế** kiểm tra quyền ở tầng ứng dụng. Thậm chí index tìm kiếm xuyên conversation có thể tạo đường đọc dữ liệu mới nếu không được bảo vệ.

### 11.2. Lịch sử đầy đủ khác với memory window

`MessageWindowChatMemory` giới hạn các message còn dùng làm ngữ cảnh; không bảo đảm lưu toàn bộ lịch sử. Một số repository như Cassandra có time-series record của những cửa sổ từng ghi, nhưng **không tự đáp ứng mọi tiêu chí audit/retention/đầy đủ tool event**. Muốn xuất lại chính xác tất cả lượt, cần một thiết kế lưu lịch sử riêng hoặc Session Memory đáp ứng nghiệp vụ.

### 11.3. Đồng thời và thứ tự

Nếu hai request cùng `conversationId` đọc trạng thái cũ rồi cùng cập nhật, có thể xảy ra **lost update**, nhân đôi message hoặc thứ tự không như mong đợi. Index hoặc TTL không tự xử lý race condition ở tầng `ChatClient`. Với hội thoại cần thứ tự nghiêm ngặt, cân nhắc tuần tự hóa theo conversation, idempotency key cho retry và kiểm thử đồng thời trên đúng NoSQL engine.

Thứ tự đọc cũng khác nhau theo repository: MongoDB/Redis/Cassandra thường dựa trên timestamp; Neo4j dựa trên message index. Khi đánh giá dữ liệu, không mặc định các engine xử lý trùng timestamp hoặc thay đổi dữ liệu giống nhau.

### 11.4. Tác động của index và retention đến chi phí

Index giúp tìm kiếm nhưng chiếm dung lượng và tăng chi phí ghi; `create-indices` trên MongoDB hoặc tự tạo index khi app khởi động cần được kiểm soát trên collection lớn. TTL tiết kiệm lưu trữ nhưng có thể làm cuộc hội thoại mất ngữ cảnh. Bên cạnh đó, memory lưu bền vững **không tự giảm số token**: mỗi lượt Advisor vẫn có thể thêm nhiều message cũ vào prompt. Cần quan sát cả database latency, index size, độ dài prompt và tỉ lệ tìm đúng ngữ cảnh.

## 12. Khi nâng cấp sang Session Memory

Spring AI 2.1.0 khuyến nghị **Session Memory** thay cho Chat Memory API cũ. Điểm thay đổi về mô hình là session có **event log** và tạo **active view** cho prompt. Tại thời điểm tài liệu 2.1.0, **JDBC Session Repository** đã có; các store Session cho Cassandra, Neo4j, MongoDB và Redis được nêu như kế hoạch phát triển, nên không được giả định chúng đã sẵn có chỉ vì các Chat Memory Repository tương ứng tồn tại.

Ví dụ ý tưởng di chuyển:

| Chat Memory cũ | Session Memory mới |
| --- | --- |
| `MessageChatMemoryAdvisor` | `SessionAdvisors` |
| `ChatMemory` | `SessionService` |
| `ChatMemoryRepository` | `SessionRepository` |
| `MessageWindowChatMemory` | Session view/window/compaction |
| NoSQL Chat Memory schema/index | Cần session store/schema riêng được hỗ trợ; không dùng trực tiếp dữ liệu cũ. |

Nếu chuyển sang JDBC Session Repository, dữ liệu trong các collection/keyspace/index/graph Chat Memory cũ **không được tự động đọc** từ bảng session mới. Cần kế hoạch xuất/nhập hoặc duy trì history riêng, xác nhận quyền truy cập và giữ thứ tự sự kiện. Không đổi dependency trực tiếp ở production khi chưa có kiểm thử migration.

## 13. Thực hành kiểm tra theo từng hệ

### Bài tập A — MongoDB

1. Cài starter MongoDB Chat Memory, cấu hình URI đến database demo và `create-indices: true`.
2. Chạy `NoSqlRoundTripDemo`, xác nhận collection `ai_chat_memory` xuất hiện.
3. Dùng `getIndexes()` kiểm tra index thực tế, thay TTL trong một môi trường thử nghiệm và quan sát cách index được tạo/cập nhật.
4. Khởi động lại ứng dụng, dùng ID đã in để `get(id)`.

**Tiêu chí đạt:** biết tên collection, phân biệt document với index và chứng minh dữ liệu còn qua restart khi chưa hết TTL.

### Bài tập B — Redis Stack

1. Kết nối tới Redis có RedisJSON + Search.
2. Dùng repository Redis, chạy hai lượt demo và xác minh `FT.INFO chat-memory-idx` hoạt động.
3. Thử thay `key-prefix` ở môi trường thử nghiệm; giải thích vì sao key cũ không còn nằm trong không gian truy vấn mong đợi.
4. Đặt TTL ngắn cho một dữ liệu demo và kiểm tra sau thời gian hết hạn.

**Tiêu chí đạt:** phân biệt **Redis key**, **Search index** và **TTL**; biết repository Redis khác Redis Vector Store.

### Bài tập C — Cassandra

1. Cấu hình `contact-points`, `local-datacenter` và keyspace đã provision.
2. Xác nhận bảng `ai_chat_memory` bằng `DESCRIBE TABLE` sau khi ứng dụng khởi động.
3. Kiểm tra partition/clustering key của schema, diễn giải vì sao không nên tự dùng `ALLOW FILTERING` cho mọi truy vấn.
4. Xem dữ liệu sau TTL và ghi nhận giới hạn lưu tool messages.

**Tiêu chí đạt:** hiểu schema CQL phục vụ truy vấn theo conversation, biết phân biệt keyspace/bảng/TTL và kiểm tra thực tế property init-schema theo phiên bản.

### Bài tập D — Neo4j

1. Cài Neo4j starter, cấu hình URI/username/password và dùng nhãn mặc định.
2. Chạy demo, dùng `SHOW INDEXES` và đếm node `Session`/`Message`.
3. Thử cấu hình nhãn không hợp lệ trong môi trường demo, quan sát lỗi khởi động.
4. Giải thích vì sao đổi label mà không migration có thể khiến dữ liệu cũ không được tìm thấy.

**Tiêu chí đạt:** phân biệt index đồ thị phục vụ message với vector index; biết quản lý thay đổi nhãn.

### Bài tập E — Kịch bản nhiều người dùng

Thiết kế một API `POST /conversations/{id}/messages`. Nêu rõ nơi lấy danh tính đăng nhập, cách kiểm tra `ownerUserId`, cách truyền ID cho Advisor và cách hạn chế quyền tìm kiếm xuyên conversation. Với hai người dùng A và B, kiểm chứng B không thể dùng ID của A để xem dữ liệu dù repository lưu chung database.

**Tiêu chí đạt:** hiểu rằng **schema/index không cung cấp đủ cơ chế phân quyền** nếu thiếu kiểm soát ở tầng ứng dụng.

## 14. Những điểm cần ghi nhớ

- Mỗi hệ NoSQL có **cách kết nối và khởi tạo dữ liệu riêng**: MongoDB dùng collection/index, Redis Stack dùng RedisJSON/Search index, Cassandra dùng keyspace/CQL table, Neo4j dùng node/relationship/index.
- Chọn **đúng starter và namespace property**. Riêng Redis Chat Memory dùng `spring.ai.chat.memory.repository.redis.*`, không mặc định tái sử dụng `spring.data.redis.*`.
- **Index giúp truy vấn**, **TTL quản lý thời gian sống**, còn **`MessageWindowChatMemory` quyết định phần thông điệp được giữ để đưa vào prompt**. Không thay một cơ chế bằng cơ chế khác.
- Repository lưu theo `conversationId` nhưng **không tự xác thực quyền sở hữu**. Cần xác thực user/tenant phía server.
- MongoDB và Cassandra Chat Memory repository **không lưu đầy đủ tool-call messages** theo tài liệu; với yêu cầu lịch sử toàn bộ tool execution, đánh giá Session Memory hoặc một kho audit riêng.
- Các repository Chat Memory NoSQL của Spring AI 2.1 được đánh dấu *deprecated*; khi làm dự án mới, cần đối chiếu mức hỗ trợ của Session Memory và lập kế hoạch migration dữ liệu nếu đổi cơ chế.

### Tài liệu tham khảo chính thức

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): các repository MongoDB, Redis, Cassandra, Neo4j; dependency, property, schema/index, TTL và giới hạn message.
- [Spring AI 2.1 — Modules and Starters](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/reference/modules.html): tọa độ starter và trạng thái deprecated của các module Chat Memory.
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): chuyển đổi Chat Memory và Session Memory.
- [Spring AI 2.1 — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): ánh xạ API và trạng thái các session store.
- [Redis — Redis with Spring AI](https://redis.io/docs/latest/integrate/spring-ai/): yêu cầu Redis Search/JSON, cấu hình Chat Memory và phân biệt Redis Vector Store.
- [Spring Data MongoDB Reference](https://docs.spring.io/spring-data/mongodb/reference/): cấu hình MongoDB và quản lý index.
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): kết nối/keyspace/CQL.
- [Spring Data Neo4j Reference](https://docs.spring.io/spring-data/neo4j/reference/): kết nối Neo4j, ánh xạ graph và chỉ mục.
