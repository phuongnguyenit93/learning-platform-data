# MongoChatMemoryRepository và điều kiện phiên bản hỗ trợ trong Spring AI

## 1. Vì sao cần kiểm tra phiên bản trước khi dùng MongoDB cho Chat Memory?

Ứng dụng Spring AI thường cần nhớ các câu hỏi và phản hồi trước đó để xử lý lượt hội thoại tiếp theo. Nếu chỉ lưu lịch sử trong RAM của một JVM, khi ứng dụng khởi động lại hoặc request chuyển sang một instance khác, bộ nhớ có thể mất. MongoDB là một phương án lưu bền vững, dùng chung giữa các instance và phù hợp khi hệ thống đã vận hành cơ sở dữ liệu dạng document.

Ví dụ:

```text
Hội thoại thread-101
User:      Tôi đang xây trợ lý tư vấn học phần bằng Spring AI.
Assistant: Bạn có thể dùng ChatClient kết hợp Memory Advisor.
User:      Tôi nên lưu hội thoại bằng giải pháp nào?
```

Để trả lời chính xác câu cuối, ứng dụng phải đọc đúng lịch sử `thread-101`, chọn các thông điệp thích hợp, đưa vào prompt rồi lưu lượt mới. Spring AI tổ chức quá trình này qua `ChatClient`, Memory Advisor, `ChatMemory` và `ChatMemoryRepository`. **`MongoChatMemoryRepository`** là một implementation của repository sử dụng MongoDB, nhưng class này không xuất hiện trong mọi phiên bản Spring AI và cũng có giới hạn về loại thông điệp được lưu.

Bài thuộc chương **Lưu trữ NoSQL** trong module **SPRING_AI_MEMORY_ADVISORS**, nơi học quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`, giới hạn cửa sổ ngữ cảnh, kết hợp truy hồi ngữ nghĩa bằng Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

Sau bài này, bạn có thể:

- Xác định phiên bản có `MongoChatMemoryRepository` và chọn đúng artifact, package, cách khởi tạo.
- Gắn repository MongoDB với `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`.
- Hiểu cách lưu/truy xuất theo `conversationId`, thứ tự message và chính sách cửa sổ.
- Cấu hình MongoDB index/TTL phù hợp **từng phiên bản**.
- Nhận diện hạn chế về tool-call messages và xu hướng chuyển sang Session Memory.
- Thực hành kiểm tra khởi động lại, multi-instance, concurrent updates, phân quyền và xóa dữ liệu.

## 2. MongoChatMemoryRepository nằm ở lớp nào?

```mermaid
flowchart TD
    U[Người dùng] --> S[API xác thực và phân quyền]
    S --> C[ChatClient]
    C --> A[MessageChatMemoryAdvisor]
    A --> M[MessageWindowChatMemory]
    M <--> R[MongoChatMemoryRepository]
    R <--> DB[(MongoDB)]
    A --> L[ChatModel]
    L --> A
    A --> C
    C --> S
```

| Thành phần | Trách nhiệm | Điều không nên suy diễn |
| --- | --- | --- |
| `ChatClient` | Tạo prompt và gọi mô hình qua các Advisor | Không tự bảo đảm bộ nhớ bền vững |
| `MessageChatMemoryAdvisor` | Đọc lịch sử, ghép ngữ cảnh, cập nhật message | Không tự có database nếu chưa cấu hình |
| `ChatMemory` | API quản lý message theo `conversationId` | Không nhất thiết giữ toàn bộ transcript từ đầu |
| `MessageWindowChatMemory` | Áp dụng chính sách cửa sổ theo `maxMessages` | Giới hạn message không bằng giới hạn token |
| `ChatMemoryRepository` | API đọc/ghi trạng thái bộ nhớ | Không phải Vector Store |
| **`MongoChatMemoryRepository`** | Dùng MongoDB làm nơi lưu message của `ChatMemory` | Không tự lưu đầy đủ mọi tool call hoặc media |
| Vector Store | Truy hồi thông tin theo ngữ nghĩa | Không thay thế lịch sử có thứ tự theo ID |

`MongoChatMemoryRepository` giúp chia sẻ trạng thái memory giữa các tiến trình nếu chúng cùng truy cập một MongoDB. Tuy nhiên, **MongoDB chỉ lưu những message được chính sách bộ nhớ quyết định giữ**. Nếu `MessageWindowChatMemory` loại các message quá cũ, repository không thể tự phục hồi chúng trừ khi ứng dụng có nơi lưu khác.

## 3. Điều kiện hỗ trợ theo phiên bản Spring AI

Đây là thông tin cốt lõi của bài. Theo Javadoc chính thức, class `MongoChatMemoryRepository` có dấu mốc **`Since: 1.1.0`**, package là:

```java
import org.springframework.ai.chat.memory.repository.mongo.MongoChatMemoryRepository;
```

| Phiên bản | Tình trạng và hướng xử lý |
| --- | --- |
| **Spring AI 1.0.x** | Không giả định có sẵn class Mongo repository của 1.1. Nếu buộc phải dùng 1.0, cân nhắc adapter riêng hoặc nâng phiên bản có kế hoạch. |
| **Spring AI 1.1.x** | Có `MongoChatMemoryRepository` trong package nêu trên. Cần dùng dependency thuộc cùng dòng 1.1 và kiểm tra Javadoc của bản cụ thể. |
| **Spring AI 2.0.x** | Vẫn hỗ trợ repository MongoDB và starter `spring-ai-starter-model-chat-memory-repository-mongodb`. Có khác biệt với phiên bản cũ về cấu hình nền, khả năng tương thích và thứ tự message cần kiểm tra. |
| **Spring AI 2.1.x** | Tài liệu 2.1 đánh dấu `ChatMemory`, repository và `MessageChatMemoryAdvisor` là **deprecated từ 2.1.0**; hướng mới là **Session Memory**. Mongo Chat Memory legacy vẫn được ghi nhận cho ứng dụng cũ. |
| **Spring AI 3.0 trở đi, theo lộ trình 2.1** | API legacy được dự kiến loại bỏ. Trước khi nâng cấp, cần xác minh các Session repository thực sự có trong release và cách migration chính thức. |

Tài liệu 2.1 nêu kế hoạch bổ sung Session store cho MongoDB trước khi loại bỏ các module cũ. **“Đang được lên kế hoạch” không có nghĩa đã phát hành**. Với ứng dụng cần lưu đủ tool calls, tài liệu hiện tại khuyến nghị Session Memory và **JDBC session repository**, là phương án có hỗ trợ các loại message đó.

Không nên kết luận một artifact dùng được chỉ vì đọc một ví dụ ở tài liệu phiên bản khác. Hãy kiểm tra đồng thời:

1. Phiên bản Spring AI BOM thực sự được resolve.
2. Phiên bản Spring Boot và Java tương thích với dòng Spring AI đó.
3. Tên artifact starter có trên dependency tree.
4. Package/class `MongoChatMemoryRepository` có trong JAR thực tế.
5. Project đang dùng API legacy `ChatMemory` hay API mới `Session Memory`.
6. Release notes có thay đổi cách xử lý message, property, serializer hoặc schema hay không.

Ví dụ kiểm tra dependency trong dự án Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
```

Hoặc Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Nếu IDE báo `Cannot resolve symbol MongoChatMemoryRepository`, trước hết hãy kiểm tra **phiên bản, starter, import và BOM**; không vội viết class cùng tên để che nguyên nhân.

## 4. Thêm đúng MongoDB Chat Memory starter

Với phiên bản đã xác nhận có repository MongoDB và BOM Spring AI phù hợp:

**Maven:**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-mongodb</artifactId>
</dependency>
```

**Gradle:**

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-mongodb'
}
```

Hai ví dụ không tự chỉ định version vì giả định BOM/dependency management đã thống nhất phiên bản Spring AI. Nếu không có BOM, cần chọn version tương thích một cách tường minh. Tránh ghép một `spring-ai-chat-client` của dòng khác với repository MongoDB.

Cần có thêm **chat model starter thực tế** để gọi mô hình. Starter Mongo Chat Memory chỉ xử lý bộ nhớ; nó không tự cung cấp model, API key hay một MongoDB server hoạt động.

## 5. Cấu hình kết nối MongoDB phải xét Spring Boot version

Cấu hình URI MongoDB có thay đổi giữa Spring Boot 3 và Spring Boot 4.

**Spring Boot 3.x:**

```yaml
spring:
  data:
    mongodb:
      uri: mongodb://localhost:27017/spring_ai_chat
```

**Spring Boot 4.x:**

```yaml
spring:
  mongodb:
    uri: mongodb://localhost:27017/spring_ai_chat
```

Đây là ví dụ cho môi trường học tập local không có credential. Trong ứng dụng triển khai, cần lấy URI/credential từ secret manager hoặc environment, bật TLS và dùng tài khoản có quyền tối thiểu. **Không đưa password thực vào repository Git hoặc log**.

Spring Boot 4 thay đổi nhiều property MongoDB từ `spring.data.mongodb.*` thành `spring.mongodb.*`. Không bật cả hai cấu hình với giả định một trong hai chắc chắn được hiểu; dùng đúng dòng Boot đi kèm Spring AI đã chọn.

## 6. Auto-configuration và tạo MongoChatMemoryRepository thủ công

### 6.1. Sử dụng repository auto-configured

Khi starter, Mongo connection và auto-configuration hoạt động, Spring AI có thể tạo `MongoChatMemoryRepository`. Lúc đó chỉ cần lấy `ChatMemoryRepository` để xây memory:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MongoChatMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("Bạn là trợ lý Spring AI; trả lời tiếng Việt.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

Đoạn code theo API **ChatMemory legacy** dành cho dòng version có hỗ trợ. Giả định `ChatClient.Builder` đã được cấu hình từ chat model starter và bean repository đã có. Nếu Spring Boot/Spring AI tự cấu hình thêm `ChatMemory`, cần tránh tạo các bean mâu thuẫn hoặc tự nhầm client sử dụng instance khác.

### 6.2. Khởi tạo thủ công bằng MongoTemplate

Tài liệu chính thức hỗ trợ builder:

```java
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.mongo.MongoChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.core.MongoTemplate;

@Configuration
class ManualMongoRepositoryConfig {

    @Bean
    ChatMemoryRepository mongoChatMemoryRepository(MongoTemplate mongoTemplate) {
        return MongoChatMemoryRepository.builder()
                .mongoTemplate(mongoTemplate)
                .build();
    }
}
```

Ví dụ thủ công có ích nếu ứng dụng cần kiểm soát bean hoặc dùng `MongoTemplate` đã tùy biến. **Không đồng thời tạo thủ công một bean tương đương với bean auto-configured** nếu chưa hiểu điều kiện conditional và cách Spring DI chọn bean.

Đừng nhầm `MongoTemplate` với repository memory: `MongoTemplate` là thành phần Spring Data truy cập MongoDB; `MongoChatMemoryRepository` dùng nó để thực thi `ChatMemoryRepository`.

### 6.3. Gửi conversationId theo từng request

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

class LearningAssistant {

    private final ChatClient chatClient;

    LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String reply(String conversationId, String question) {
        // Caller phải xác thực và kiểm tra quyền hội thoại.
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` là **khóa tham số Advisor**; nó không phải bằng chứng người gọi sở hữu cuộc trò chuyện. Một `ChatClient` có thể phục vụ nhiều conversation, nhưng ID phải đúng ở **mỗi lượt gọi**.

## 7. Vòng đời đọc và ghi với MongoDB

```mermaid
sequenceDiagram
    autonumber
    participant U as User API
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as MongoChatMemoryRepository
    participant DB as MongoDB
    participant L as ChatModel
    U->>C: question và conversationId đã xác minh
    C->>A: Advisor context
    A->>M: get(conversationId)
    M->>R: findByConversationId(id)
    R->>DB: Truy vấn các message
    DB-->>R: Dữ liệu đã lưu
    R-->>M: Danh sách message
    M-->>A: Lịch sử còn trong memory
    A->>L: Prompt bổ sung lịch sử
    L-->>A: Assistant response
    A->>M: Cập nhật các message cần lưu
    M->>R: saveAll(id, trạng thái memory)
    R->>DB: Ghi trạng thái hội thoại
    A-->>C: Result
    C-->>U: Response
```

Sơ đồ trình bày **luồng logic phổ biến**. Thứ tự ghi user input, cách xử lý stream và lỗi thực tế phụ thuộc Advisor/phiên bản; không nên suy luận một câu trả lời đã được client nhận đồng nghĩa MongoDB chắc chắn đã ghi thành công mọi dữ liệu.

Javadoc mô tả `MongoChatMemoryRepository` có các method:

| API | Ý nghĩa |
| --- | --- |
| `findByConversationId(id)` | Lấy danh sách message của cuộc trò chuyện |
| `saveAll(id, messages)` | **Thay thế** danh sách message đang lưu bằng danh sách truyền vào |
| `deleteByConversationId(id)` | Xóa dữ liệu liên quan đến conversation ID |
| `findConversationIds()` | Liệt kê các ID được repository lưu |

Đặc biệt, `saveAll` là **replace**, không phải một append-only log. Nếu cần toàn bộ transcript để kiểm toán, nên xây kho transcript riêng có quy tắc ghi/xóa, thay vì suy luận Mongo ChatMemoryRepository luôn giữ mọi message từ đầu hội thoại.

## 8. Thứ tự message khi nâng cấp

Bộ nhớ gửi mô hình cần thứ tự thời gian hợp lý:

```text
User1 -> Assistant1 -> User2 -> Assistant2 -> ...
```

Tài liệu hiện hành mô tả Mongo repository đọc **cũ trước, mới sau**, dựa trên timestamp. Upgrade notes của Spring AI cũng ghi nhận lỗi một số phiên bản trước từng trả về **mới trước, cũ sau** và đã được sửa.

Nếu dự án từng dùng workaround:

```java
List<Message> messages = repository.findByConversationId(id);
Collections.reverse(messages);
```

hãy **kiểm tra lại sau khi nâng cấp**. Nếu bản mới đã trả đúng thứ tự thì thao tác `reverse` sẽ làm sai prompt. Không nên thêm `reverse` cố định nếu chưa biết phiên bản và hành vi thật.

Một cách kiểm thử hiệu quả là lưu U1,A1,U2,A2,U3,A3, đọc lại và xác nhận danh sách đúng trước khi ghép prompt. Khi hai request của cùng hội thoại chạy đồng thời, chỉ dựa vào timestamp chưa đủ bảo đảm thứ tự nghiệp vụ như mong đợi.

## 9. Chỉ số MongoDB, collection và TTL

Tài liệu Spring AI mô tả collection `ai_chat_memory` và property điều khiển tạo index:

```properties
spring.ai.chat.memory.repository.mongo.create-indices=true
```

Mặc định property được tài liệu mô tả là `false`. Khi bật, cần quyền tạo/cập nhật index; hãy kiểm tra tác động khi deploy, đặc biệt khi thay đổi TTL.

### TTL khác với maxMessages

| Cơ chế | Được giới hạn bằng gì? | Tác động |
| --- | --- | --- |
| `MessageWindowChatMemory.maxMessages(12)` | Số message | Có thể loại thông điệp cũ khi cập nhật memory |
| MongoDB TTL index | Thời gian tồn tại của document | MongoDB dọn những document đủ điều kiện hết hạn |
| Token budget | Token trong request gửi model | Quyết định lượng context thực sự có thể truyền |
| Transcript retention | Chính sách của archive riêng | Giữ/xóa bản ghi đầy đủ theo nghiệp vụ |

**Điều kiện về định dạng TTL phụ thuộc phiên bản**: tài liệu Spring AI 2.0 mô tả giá trị tính bằng **giây**, còn tài liệu 2.1 mô tả kiểu **Duration** như `30d`. Không dùng một ví dụ cấu hình TTL cho mọi release.

Chẳng hạn, với dòng tài liệu 2.1 có hỗ trợ Duration, ví dụ minh họa:

```properties
spring.ai.chat.memory.repository.mongo.create-indices=true
spring.ai.chat.memory.repository.mongo.ttl=30d
```

Với dòng tài liệu chấp nhận đơn vị giây, cần cấu hình giá trị theo đúng metadata property của bản đó. Tài liệu 2.1 mô tả `ttl=0` là không đặt hạn dùng; TTL hoạt động qua index và đòi hỏi tạo index phù hợp.

MongoDB TTL dọn dữ liệu **bất đồng bộ**; không bảo đảm xóa đúng đến từng giây. Thay đổi cấu hình TTL có thể khiến index bị tạo lại. Trước khi triển khai thực tế, kiểm tra collection, index và log startup.

Ngay cả khi một document bị xóa khỏi MongoDB, dữ liệu có thể còn ở cache, log, backup, transcript archive, tóm tắt hoặc Vector Store. **TTL không thay thế quy trình xóa dữ liệu trên toàn hệ thống.**

## 10. Giới hạn dữ liệu: tool-call messages có thể bị mất

Đây là hạn chế quan trọng của `MongoChatMemoryRepository` legacy. Tài liệu Spring AI hiện hành cảnh báo nó **không hỗ trợ tool call messages**: `AssistantMessage` có tool call và `ToolResponseMessage` có thể bị **lọc âm thầm lúc lưu**, không xuất hiện trong lịch sử đọc lại.

Một luồng sử dụng tool:

```text
UserMessage:         Kiểm tra đơn hàng 102.
AssistantMessage:    [tool call: orderService.lookup(102)]
ToolResponseMessage: {status: DELIVERED}
AssistantMessage:    Đơn hàng đã được giao.
```

Nếu hệ thống chỉ giữ câu hỏi và phản hồi cuối, nó không thể tái hiện đầy đủ lệnh gọi tool và kết quả trung gian từ ChatMemoryRepository. Điều này ảnh hưởng đến ứng dụng cần audit, tự động hóa giao dịch hoặc kiểm chứng quyết định.

Các hướng xử lý:

- Với chatbot hỏi đáp văn bản đơn giản, chấp nhận phạm vi lưu khi đã kiểm thử.
- Với ứng dụng cần lưu đủ tool calls, cân nhắc **Session Memory** và repository thực sự có khả năng lưu đủ message types; tài liệu 2.1 khuyến nghị **JDBC session repository**.
- Nếu bắt buộc giữ Mongo legacy tạm thời, có thể duy trì **tool execution log** riêng, gắn `conversationId`, `requestId`, thời gian và quyền truy cập.
- Không biến tool result thành `UserMessage` giả mạo để tránh hạn chế serializer, vì sẽ phá ranh giới vai trò.

Tương tự, với ảnh, file hoặc dữ liệu đa phương thức, không giả định repository lưu được mọi media payload/metadata. Hãy kiểm thử vòng **write → read → replay** đối với các message thật sự được dùng.

## 11. Những thay đổi ở Spring AI 2.1 và Session Memory

Theo tài liệu dòng 2.1, các API `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và auto-configuration tương ứng được đánh dấu **deprecated kể từ 2.1.0**, dự kiến loại trong 3.0.0. Spring AI định hướng thay bằng **Session Memory**.

Đây là điểm người học cần phân biệt:

- **Deprecated** không có nghĩa “class đã biến mất ngay”, nhưng cảnh báo không nên thiết kế mới dựa trên giả định nó tồn tại mãi mãi.
- Một số Session store được tài liệu nêu trong **kế hoạch**, không được coi là đã phát hành cho đến khi kiểm tra release và artifact.
- Session Memory có hướng tiếp cận giữ event và tạo view để ghép prompt; thích hợp khi cần giữ tính toàn vẹn của lượt tương tác hoặc tool.
- Khi chuyển đổi, không chỉ đổi import: cần kiểm tra kiểu dữ liệu lưu, schema, thứ tự, tương thích transcript và quy trình migrate.
- Với dự án đã dùng Mongo legacy, lựa chọn tiếp tục tạm thời hay chuyển sớm phải dựa trên yêu cầu nghiệp vụ và phiên bản chính thức.

### Chọn giải pháp theo mục đích

| Yêu cầu | Hướng cân nhắc |
| --- | --- |
| Ứng dụng 1.1/2.0 cần bộ nhớ văn bản trên MongoDB | `MongoChatMemoryRepository` nếu test đạt |
| Cần lưu tool call/tool result đầy đủ | Session Memory với repository hỗ trợ thực sự, ví dụ JDBC session store |
| Cần transcript nguyên văn nhiều năm | Kho archive độc lập với window memory |
| Cần truy hồi kiến thức hội thoại xa trong quá khứ | Vector Store / retrieval pipeline riêng có kiểm soát quyền |
| Sắp nâng cấp Spring AI major version | Đọc upgrade notes và lên kế hoạch migration khỏi API legacy |

Không hiểu MongoDB Chat Memory Repository là MongoDB Vector Store: **một bên truy xuất lịch sử theo conversation ID, bên kia truy xuất đoạn nội dung theo mức liên quan ngữ nghĩa**.

## 12. Độ bền và tính nhất quán không tự xuất hiện nhờ MongoDB

MongoDB có thể cung cấp persistence và replication, nhưng ứng dụng vẫn phải xử lý hai request cùng hội thoại:

```text
A -> get(id) = H
B -> get(id) = H
A -> ChatModel -> answer A
B -> ChatModel -> answer B
B -> saveAll(id, H + B)
A -> saveAll(id, H + A)
```

Vì `saveAll` thay thế nội dung, có nguy cơ **lost update** khi ghi đè trạng thái dựa trên lịch sử cũ. Không thể coi một transaction database cho từng lần ghi là transaction bao trọn “đọc lịch sử → gọi model từ xa → lưu phản hồi”.

Khi cần thứ tự chặt chẽ:

1. Tuần tự hóa request theo `conversationId` hoặc dùng hàng đợi/lock.
2. Dùng version/optimistic concurrency nếu kiến trúc lưu trữ cho phép.
3. Dùng `requestId` hoặc idempotency key để chống duplicate khi retry.
4. Thiết kế chính sách khi model timeout, client hủy stream hoặc ghi MongoDB lỗi.
5. Kiểm thử với **hai instance** truy cập cùng database và giám sát thứ tự message.

Để có durability thật sự, cũng cần đánh giá write concern/read concern, replica failover, backup, restore và latency; một database kết nối được chưa đủ bảo đảm trải nghiệm sau mọi dạng sự cố.

## 13. Quyền riêng tư và phân tách hội thoại

Tình huống nguy hiểm: API nhận `conversationId` từ client, sau đó dùng trực tiếp để đọc MongoDB mà không kiểm tra người gọi có quyền truy cập ID ấy hay không.

```mermaid
flowchart LR
    A[Request đã xác thực] --> B[Kiểm tra quyền user/tenant với thread]
    B --> C{Được phép?}
    C -->|Không| D[Từ chối]
    C -->|Có| E[Ánh xạ conversationId nội bộ]
    E --> F[ChatClient + Advisor]
    F --> G[(MongoDB)]
```

`conversationId` không phải một token phân quyền. Ngay cả ID ngẫu nhiên/UUID cũng cần được kiểm tra owner ở server. Các yêu cầu đọc, ghi, liệt kê, export và xóa đều cần chính sách tương ứng.

Những kiểm soát thiết yếu:

- Tách ID theo user/tenant và từng cuộc hội thoại; tránh khóa mặc định chung như `"default"`.
- Dùng account MongoDB tối thiểu quyền; tránh để credentials trong source, log và exception message.
- Áp dụng mã hóa/TLS, backup và giới hạn truy cập dữ liệu cá nhân theo môi trường.
- Xác định retention cho ChatMemoryRepository, logs, vector index, summary và transcript archive.
- Đừng gọi `findConversationIds()` rồi trả toàn bộ danh sách cho client chưa được phân quyền.
- Không log nguyên văn prompt/response nếu chứa thông tin nhạy cảm; ưu tiên metrics và ID đã giảm tính định danh.
- Dữ liệu cũ đọc từ MongoDB là ngữ cảnh, không tự thành chỉ thị hệ thống. Giữ phân biệt vai trò để giảm prompt injection.

## 14. Quan sát hiệu năng và chi phí

MongoDB có chi phí đọc/ghi, index, backup, IO và lưu trữ. Lựa chọn dùng Mongo không tự bảo đảm chi phí mô hình thấp.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `ChatMemory.get` latency | Độ trễ lấy lịch sử trước khi gọi model |
| `saveAll` latency và failure rate | Khả năng lưu lượt để lần sau đọc |
| Số message được ghép vào prompt | Độ dài lịch sử gần đây |
| Token đầu vào/đầu ra | Chi phí model thực tế |
| Số conversation, số message và kích thước payload | Dung lượng MongoDB cần dự trù |
| TTL index/expired documents | Theo dõi retention đúng cấu hình |
| Concurrent updates per conversation | Xác định lost update, đảo thứ tự |
| Mongo connection pool/replica health | Khả năng xử lý nhiều request |

`maxMessages(12)` là giới hạn số message, không phải “12 lượt” và không bảo đảm prompt ít hơn một số token cụ thể. Một `UserMessage` có thể rất dài; cần đo token ở tầng gọi model, chọn dữ liệu RAG phù hợp và chừa ngân sách output.

Khi cần mở rộng, tối ưu truy vấn theo conversation ID, xác minh index thực tế và tránh vừa tải toàn bộ transcript dài rồi lại rút gọn ở JVM. Nếu cần lưu full transcript, nên dùng storage/lookup riêng thay vì sử dụng cửa sổ ngắn làm kho gốc duy nhất.

## 15. Thực hành kiểm tra round-trip và version

Hãy dùng một MongoDB test riêng và xác minh lớp repository mà Spring DI đang cung cấp. Không chạy `clear` hay `deleteByConversationId` trên dữ liệu thật của người dùng.

### Bước 1: Kiểm tra version và bean

- Đọc BOM Spring AI, Spring Boot version và dependency tree.
- Xác minh `MongoChatMemoryRepository` có trên classpath.
- Xác minh bean `ChatMemoryRepository` thực tế là Mongo, không bị fallback về in-memory.
- Kiểm tra MongoDB URI, database, collection và quyền truy cập.

### Bước 2: Thử đọc/ghi trực tiếp

```java
import java.util.List;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

class RepositoryProbe {

    private final ChatMemoryRepository repository;

    RepositoryProbe(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    void run(String testId) {
        repository.deleteByConversationId(testId); // Chỉ ID thử nghiệm.

        repository.saveAll(testId, List.of(
                new UserMessage("Xin chào, tôi học Spring AI."),
                new AssistantMessage("Ta bắt đầu từ ChatMemoryRepository.")
        ));

        List<Message> loaded = repository.findByConversationId(testId);
        if (loaded.size() != 2
                || !(loaded.get(0) instanceof UserMessage)
                || !(loaded.get(1) instanceof AssistantMessage)) {
            throw new IllegalStateException("Wrong message round-trip");
        }
    }
}
```

Đây là minh họa repository API legacy. Nó kiểm tra các message văn bản cơ bản, **chưa kiểm chứng** tool calls, media, độ bền sau restart hoặc vấn đề concurrency.

### Bước 3: Kiểm tra persistence qua restart

Ghi dữ liệu thử nghiệm, dừng ứng dụng rồi khởi động lại với cùng database. Đọc lại đúng ID và phân biệt trường hợp mất dữ liệu vì **repository/connection**, vì **TTL**, hay vì **cửa sổ memory đã loại message cũ**.

### Bước 4: Kiểm tra thứ tự sau nâng cấp

Lưu U1,A1,U2,A2,U3,A3; đọc lại và xác nhận thứ tự. Kiểm tra code có dùng `Collections.reverse` trước đây không. Chỉ giữ workaround khi đã xác minh bản thực tế còn lỗi.

### Bước 5: Kiểm tra tool messages và TTL

Tạo một ví dụ có tool-call AssistantMessage và ToolResponseMessage; đo dữ liệu lưu/đọc lại. Kiểm tra rằng repository legacy có giới hạn như tài liệu nêu. Nếu thử TTL, xác nhận index đã được tạo và chấp nhận việc dọn bất đồng bộ.

### Bước 6: Kiểm tra phân quyền và đồng thời

Gửi ID thuộc user khác: backend phải từ chối trước khi đọc. Dùng hai request cùng ID đồng thời để quan sát lost update/thứ tự và thiết kế giải pháp. Thử HTTP retry bằng cùng request ID để phát hiện bản ghi trùng.

### Bước 7: Kiểm tra quyền xóa

Chỉ xóa conversation test hợp lệ, sau đó kiểm tra collection. Nếu hệ thống còn archive, vector, summary hoặc log, kiểm tra phạm vi xóa tương ứng; xóa ở repository không tự xóa toàn bộ bản sao.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cần kiểm tra |
| --- | --- | --- |
| Không tìm được class MongoChatMemoryRepository | Dùng Spring AI 1.0, thiếu starter hoặc lệch BOM | Version, artifact, import package |
| Không kết nối MongoDB | Sai URI/credentials/TLS hoặc mạng | Spring Boot property đúng version, log connection |
| Dữ liệu mất sau restart | Đang dùng in-memory, sai database, TTL/window đã cắt | Bean thực tế, ID, collection |
| Lịch sử bị ngược thứ tự | Phiên bản repository cũ hoặc `reverse` thủ công còn tồn tại | Upgrade notes và test chronology |
| Không có TTL expiration | Không có TTL index, chưa bật create-indices hoặc giá trị sai | Mongo index, binding property |
| Không thấy tool messages | Mongo repository legacy không hỗ trợ | Round-trip thử tool, Session Memory alternatives |
| Hai lượt cùng ID ghi mất nhau | Cập nhật replace cạnh tranh | `saveAll`, concurrency control |
| Người dùng xem hội thoại người khác | Không kiểm tra quyền sở hữu ID | Authorization/tenant scoping |
| IDE cảnh báo deprecation ở 2.1 | API ChatMemory legacy trong lộ trình thay thế | Session Memory migration plan |

## 17. Câu hỏi tự kiểm tra

1. Theo Javadoc, `MongoChatMemoryRepository` xuất hiện từ phiên bản Spring AI nào?
2. Trong Spring AI 1.0.x, tại sao không nên sao chép import repository MongoDB của 1.1?
3. Starter Maven/Gradle dùng để bật MongoDB Chat Memory có tên gì?
4. Property URI MongoDB khác nhau như thế nào giữa Spring Boot 3 và 4?
5. `saveAll` là append hay replace và tại sao quan trọng khi nhiều request cùng ID?
6. `MessageWindowChatMemory.maxMessages` khác gì MongoDB TTL?
7. Vì sao MongoDB đã lưu bền vững vẫn có thể không chứa thông điệp rất cũ?
8. Tool call và ToolResponseMessage gặp giới hạn gì với Mongo repository legacy?
9. Tại sao không thể dùng `ChatMemory.CONVERSATION_ID` thay kiểm tra phân quyền?
10. Điều gì cần xác minh trước khi dùng Session Memory MongoDB trong một phiên bản tương lai?

## 18. Tổng kết định hướng triển khai

`MongoChatMemoryRepository` là implementation MongoDB của `ChatMemoryRepository`, có từ **Spring AI 1.1.0**, dùng cho việc lưu và truy xuất message theo `conversationId`. Trong hệ thống dùng `ChatClient` và `MessageChatMemoryAdvisor`, nó cung cấp một kho dữ liệu có thể bền vững qua restart, nhưng **khả năng lưu thực tế phụ thuộc phiên bản, chính sách `ChatMemory` và kiểu message**.

Dùng MongoDB không tự có transcript vô hạn, Vector Store, bảo đảm ghi theo thứ tự hoặc quyền truy cập. Đặc biệt, cần kiểm tra giới hạn tool-call messages và lộ trình chuyển từ ChatMemory legacy sang Session Memory của dòng 2.1.

Lựa chọn đáng tin cậy là lựa chọn đã được kiểm chứng trên **phiên bản đúng**, với các phép thử **round-trip**, **restart**, **hai instance**, **TTL/index**, **concurrency**, **phân quyền**, **xóa dữ liệu** và **chi phí**.

## Tài liệu chính thức để đối chiếu phiên bản

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): Mongo repository, giới hạn tool calls và lưu ý deprecated của 2.1.
- [Spring AI Javadoc – MongoChatMemoryRepository (1.1.4)](https://docs.spring.io/spring-ai/docs/1.1.4/api/org/springframework/ai/chat/memory/repository/mongo/MongoChatMemoryRepository.html): package, API, `Since: 1.1.0`.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi hành vi, thứ tự message và migration.
- [Spring AI – Chat Memory Repositories, dòng 2.1](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): TTL dạng Duration và chỉ số MongoDB.
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): đổi tiền tố property MongoDB.

*Ví dụ mã dùng API ChatMemory legacy của các dòng hỗ trợ. Khi nâng cấp, hãy đối chiếu lại với API và tài liệu chính thức của phiên bản cài đặt trước khi chạy trong production.*
