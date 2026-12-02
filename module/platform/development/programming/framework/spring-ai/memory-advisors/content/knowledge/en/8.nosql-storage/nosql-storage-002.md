# Neo4jChatMemoryRepository và biểu diễn hội thoại bằng đồ thị

## 1. Mục tiêu bài học

Trong module **SPRING_AI_MEMORY_ADVISORS**, chúng ta dùng `ChatMemory`, `ChatMemoryRepository` và các advisor gắn với `ChatClient` để duy trì ngữ cảnh qua nhiều lượt trò chuyện. Khi ứng dụng cần lưu dữ liệu ở ngoài bộ nhớ JVM, `Neo4jChatMemoryRepository` là một lựa chọn NoSQL dựa trên **property graph**: các cuộc hội thoại và thông điệp được biểu diễn thành **node**, còn quan hệ giữa chúng được biểu diễn thành **relationship**.

Bài này thuộc chương **Lưu trữ NoSQL** và tập trung vào cách dùng Neo4j như một kho thông điệp cho Spring AI. Sau bài học, bạn có thể:

- Giải thích các node `Session`, `Message`, `ToolCall`, `ToolResponse`, `Metadata`, `Media` và liên hệ của chúng với kiểu `Message` trong Java.
- Kết nối Spring Boot với Neo4j và sử dụng `Neo4jChatMemoryRepository` qua auto-configuration hoặc builder.
- Lưu, khôi phục, xóa message theo `conversationId` và kiểm tra dữ liệu bằng Cypher.
- Phân biệt khả năng lưu message của repository với khả năng **quan sát tool loop** của `MessageChatMemoryAdvisor`.
- Đánh giá việc cắt cửa sổ, độ bền dữ liệu, truy vấn đồ thị, phân quyền, chi phí và cập nhật đồng thời.
- Hiểu tại sao **Neo4j chat memory không tự động trở thành knowledge graph hoặc vector memory**.

**Giới hạn phiên bản:** Mã thực hành dùng API `ChatMemory` của Spring AI 1.1.x/2.0.x. Từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các repository liên quan được đánh dấu *deprecated*, dự kiến bỏ ở 3.0.0; Spring AI khuyên dùng **Session Memory** cho dự án mới. Tại thời điểm tài liệu Spring AI 2.1.0, Session Memory có repository in-memory và JDBC, còn bộ chuyển đổi session riêng cho Neo4j được lên kế hoạch. Không coi `Neo4jChatMemoryRepository` là `Neo4jSessionRepository`.

## 2. Vì sao hội thoại có thể biểu diễn dưới dạng đồ thị?

Một cuộc hội thoại không chỉ là một chuỗi văn bản. Mỗi lượt có người gửi, thứ tự, nội dung, metadata và có thể có các bước gọi công cụ. Trong mô hình đồ thị, ta có thể biểu diễn cuộc hội thoại, các message và thành phần phụ của chúng thành những thực thể liên kết được.

Ví dụ **mô hình khái niệm** (những mũi tên đến thành phần phụ chỉ biểu thị quan hệ, không phải toàn bộ tên relationship thật của từng phiên bản):

```mermaid
flowchart TD
    S["Session: conversationId=lesson-42"] -->|"HAS_MESSAGE"| U["Message #0: USER"]
    S -->|"HAS_MESSAGE"| A["Message #1: ASSISTANT"]
    S -->|"HAS_MESSAGE"| T["Message #2: TOOL"]
    A -. "liên kết thành phần" .-> TC["ToolCall"]
    T -. "liên kết thành phần" .-> TR["ToolResponse"]
    A -. "liên kết thành phần" .-> MD["Metadata"]
    U -. "liên kết thành phần" .-> ME["Media"]
```

Trong cách biểu diễn này, `Session` là **nhãn node cho cuộc hội thoại của repository chat memory cũ**. Nó **không đồng nghĩa** với đối tượng `Session` hay `SessionService` của API Session Memory mới. Khi truy vấn một graph đã tồn tại, luôn kiểm tra phiên bản thư viện và các label thực tế.

| Thành phần graph | Vai trò điển hình | Liên hệ với Spring AI |
| --- | --- | --- |
| `Session` | Điểm gốc đại diện một `conversationId` | Gom các message thuộc cùng hội thoại. |
| `Message` | Nội dung và vai trò của một thông điệp | Liên quan `SystemMessage`, `UserMessage`, `AssistantMessage`, `ToolResponseMessage`. |
| `ToolCall` | Thông tin lời gọi tool từ assistant | Có thể bao gồm tên, ID lời gọi và arguments. |
| `ToolResponse` | Kết quả công cụ trả lại | Giữ liên hệ dữ liệu giữa yêu cầu gọi và kết quả. |
| `Metadata` | Dữ liệu bổ sung đi kèm message | Ví dụ nhãn nghiệp vụ hoặc thông tin được framework chuyển đổi. |
| `Media` | Dữ liệu/tham chiếu đa phương thức | Hữu ích khi message có ảnh, âm thanh hoặc dạng media khác. |

Các tên trên là **label mặc định có thể cấu hình** của `Neo4jChatMemoryRepository`. Repository hỗ trợ cấu trúc dành cho tool calls, tool responses, metadata và media; **không nên giả định** mọi loại giá trị Java hoặc mọi khối media đều được khôi phục nguyên vẹn trên tất cả các bản phát hành. Với dữ liệu thực tế, hãy làm phép thử ghi rồi đọc lại.

### Đồ thị khác danh sách message ở điểm nào?

Ở tầng API, `ChatMemoryRepository.findByConversationId(id)` vẫn trả về `List<Message>`. Neo4j chỉ là cách **lưu trữ bên dưới**; ứng dụng không phải tự chuyển node thành `Message` mỗi lần gọi advisor. Tài liệu Spring AI nêu rằng `Neo4jChatMemoryRepository` trả message theo **message index tăng dần**, tức thứ tự cũ đến mới.

Điểm mạnh của graph là có thể quan sát hoặc mở rộng quan hệ trong một cơ sở dữ liệu vốn hỗ trợ truy vấn đồ thị. Tuy nhiên, **repository tích hợp sẵn không tự trích xuất entity, sở thích, quan hệ giữa người dùng và chủ đề**, cũng không tự tạo embedding. Nếu muốn knowledge graph hoặc semantic recall, cần có thêm pipeline xử lý và schema tương ứng.

## 3. Từ `ChatClient` đến dữ liệu Neo4j

```mermaid
flowchart LR
    H["HTTP request: ID + message"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory"]
    M --> R["Neo4jChatMemoryRepository"]
    R <-->|"Bolt driver"| N[("Neo4j graph")]
    A --> L["ChatModel / LLM"]
    L --> A
    A --> O["HTTP response"]
```

Ba tầng có trách nhiệm khác nhau:

1. **`MessageChatMemoryAdvisor`** đọc lịch sử trước lời gọi model, thêm lịch sử vào prompt và ghi các message nó quan sát được sau khi có phản hồi.
2. **`ChatMemory`** quản lý danh sách dùng làm ngữ cảnh. `MessageWindowChatMemory` giữ tối đa `maxMessages` theo quy tắc của nó, bảo toàn `SystemMessage` và cắt theo ranh giới lượt ở các phiên bản hỗ trợ.
3. **`ChatMemoryRepository`** lưu snapshot được giao. `Neo4jChatMemoryRepository` ánh xạ dữ liệu này vào Neo4j và đọc trở lại theo `conversationId`.

Đường đi của một lượt:

```text
request(conversationId="lesson-42", user="Tôi đang học gì?")
   -> advisor lấy lịch sử trong repository
   -> ChatMemory tạo ngữ cảnh tương ứng
   -> ChatClient gửi prompt cho model
   -> advisor ghi các message thuộc lượt mà nó quan sát
   -> repository lưu dữ liệu vào Neo4j
   -> request sau truy xuất lại theo cùng conversationId
```

Đừng nhầm **lịch sử đã được lưu trong graph** với **mọi sự kiện từng xảy ra trong ứng dụng**. Khi `MessageWindowChatMemory` cắt bớt các lượt, repository nhận snapshot đã bị cắt. Nếu cần lưu toàn bộ lịch sử phục vụ audit hoặc phục hồi, hãy dùng kho event/chat history riêng hoặc mô hình Session Memory phù hợp.

### Những thao tác cốt lõi của repository

```java
List<Message> history = repository.findByConversationId(conversationId);

repository.saveAll(conversationId, updatedMessages);

repository.deleteByConversationId(conversationId);
```

`saveAll(id, messages)` ghi **toàn bộ trạng thái danh sách** cho cuộc hội thoại, không phải thao tác append từng message. Nếu đang có `[U1, A1]` nhưng bạn gọi `saveAll(id, [U2])`, danh sách cũ có thể bị thay bằng `[U2]`. Thông thường nên đi qua `chatMemory.add(id, message)` để sử dụng chính sách cửa sổ. Việc cập nhật đồng thời cùng một ID vẫn phải được điều phối riêng.

## 4. Thiết lập Spring Boot và kết nối Neo4j

Giả sử có dự án Spring Boot với Java 17+ và phiên bản Spring AI tương thích, đã quản lý version bằng `spring-ai-bom`. Để lưu chat memory vào graph, thêm starter:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-neo4j'

    // Chỉ cần khi muốn gọi LLM qua ChatClient trong cùng ứng dụng:
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

Nếu dùng Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-neo4j</artifactId>
</dependency>
```

Các dependency trên giả định project **đã** khai báo BOM và Spring Boot starter tương thích; không nên tự trộn Spring AI 1.x, 2.0.x, 2.1.x vào cùng một classpath. Để thực hiện bài thử repository trực tiếp, bạn không cần mô hình AI hay API key. Chỉ phần `ChatClient` mới cần starter/provider và cấu hình truy cập model.

Trong `application.yml`:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}

  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

`spring.neo4j.*` là cấu hình Neo4j driver do Spring Boot quản lý. Đặt `NEO4J_PASSWORD` và (nếu dùng provider trong ví dụ) `OPENAI_API_KEY` trong biến môi trường/secret manager. Không ghi mật khẩu thực vào repository Git, file YAML dùng chung hay log. Khi chỉ chạy bài thử `ChatMemoryRepository`, có thể bỏ hẳn starter OpenAI và phần `spring.ai.openai`.

Starter Neo4j Chat Memory cung cấp **auto-configuration** cho `Neo4jChatMemoryRepository`. Khi nó được cấu hình đúng và kết nối Neo4j hoạt động, Spring AI có thể dùng repository này thay in-memory repository mặc định. Tránh khai báo thêm một `ChatMemoryRepository` khác nếu không có chủ đích lựa chọn cụ thể.

### Khai báo `ChatMemory` và advisor

Tạo `MemoryConfiguration.java` dưới package được Spring Boot quét:

```java
package com.example.ai;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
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
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultSystem("Bạn hỗ trợ học Java và Spring AI.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Bean `ChatMemoryRepository` được inject từ auto-configuration của starter. Bean `ChatMemory` do ứng dụng tạo chỉ quyết định chính sách `maxMessages(12)`. Đây là **số message**, không phải token, số lượt hay số node toàn database. Khi memory bị cắt, dữ liệu trong graph của repository cũng có thể bị thay thế theo snapshot mới.

Ở một API xử lý từng request, luôn truyền ID cụ thể:

```java
String response = chatClient.prompt()
        .user(userText)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Trong các bản Spring AI mới của API này, `ChatMemory.CONVERSATION_ID` là tham số **bắt buộc** đối với memory advisor; không có ID mặc định dùng chung. Ở server, phải kiểm tra người dùng hiện tại có quyền đối với `conversationId` đó.

### Tạo repository thủ công khi không dùng auto-configuration

Nếu đã có bean Neo4j `Driver` và cần tự quản lý việc tạo repository:

```java
import org.neo4j.driver.Driver;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.neo4j.Neo4jChatMemoryRepository;

ChatMemoryRepository repository = Neo4jChatMemoryRepository.builder()
        .driver(driver)
        .build();
```

Chỉ dùng cách này như **phương án thay thế** cấu hình tự động, không đồng thời tạo hai repository giống nhau. Trong một ứng dụng chạy thực, nên quản lý `Driver` bằng bean dùng chung để tận dụng connection pool và vòng đời kết nối.

## 5. Các label mặc định và cách cấu hình

Neo4j không dùng bảng như cơ sở dữ liệu quan hệ. Nó gắn label cho node và lưu thuộc tính dưới dạng các cặp key–value. Spring AI cho phép thay tên label mà `Neo4jChatMemoryRepository` sử dụng:

| Thuộc tính cấu hình | Label mặc định | Mục đích |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.neo4j.session-label` | `Session` | Node cuộc hội thoại. |
| `spring.ai.chat.memory.repository.neo4j.message-label` | `Message` | Node thông điệp. |
| `spring.ai.chat.memory.repository.neo4j.tool-call-label` | `ToolCall` | Node lời gọi công cụ. |
| `spring.ai.chat.memory.repository.neo4j.tool-response-label` | `ToolResponse` | Node kết quả công cụ. |
| `spring.ai.chat.memory.repository.neo4j.metadata-label` | `Metadata` | Node metadata. |
| `spring.ai.chat.memory.repository.neo4j.media-label` | `Media` | Node media. |

Ví dụ muốn phân biệt label của ứng dụng khi dùng chung database:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          neo4j:
            session-label: AiConversation
            message-label: AiChatMessage
            tool-call-label: AiToolCall
            tool-response-label: AiToolResult
            metadata-label: AiMessageMetadata
            media-label: AiMedia
```

Tên label phải là **Neo4j identifier hợp lệ**: bắt đầu bằng chữ hoặc dấu gạch dưới; các ký tự tiếp theo chỉ gồm chữ, số hoặc dấu gạch dưới. Giá trị không hợp lệ khiến ứng dụng gặp `IllegalArgumentException` lúc khởi động.

**Đổi label trên hệ thống đã có dữ liệu không phải một thay đổi vô hại.** Các truy vấn và index có thể trỏ đến label khác, khiến lịch sử cũ không đọc được bằng cấu hình mới. Trước khi đổi label cần kế hoạch migration và thử nghiệm đọc lại. Repository tự bảo đảm tạo các index cho `conversationId` và **message index**; nó không cần chạy SQL schema nhưng vẫn cần quyền kết nối/cấp quyền Neo4j thích hợp.

## 6. Thực hành ghi, đọc và xóa message trực tiếp

Đây là phép thử repository không gọi LLM. Có thể dùng nó trong test tích hợp hoặc một service thử nghiệm. Dùng ID sinh ngẫu nhiên để tránh ghi đè cuộc hội thoại của người dùng thật:

```java
package com.example.ai;

import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

public class Neo4jMemoryProbe {

    private final ChatMemoryRepository repository;

    public Neo4jMemoryProbe(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public void verifyRoundTrip() {
        String id = "lesson-neo4j-" + UUID.randomUUID();

        try {
            repository.saveAll(id, List.of(
                    new UserMessage("Mình đang học Spring AI."),
                    new AssistantMessage("Mình sẽ nhớ ngữ cảnh bài học.")
            ));

            List<Message> restored = repository.findByConversationId(id);
            if (restored.size() != 2
                    || restored.get(0).getMessageType() != MessageType.USER
                    || restored.get(1).getMessageType() != MessageType.ASSISTANT) {
                throw new IllegalStateException(
                        "Không khôi phục đúng số lượng hoặc vai trò message");
            }

            System.out.println("ID: " + id);
            for (Message message : restored) {
                System.out.printf("%s | %s%n",
                        message.getMessageType(), message.getText());
            }
        }
        finally {
            // Dọn đúng dữ liệu thử nghiệm do chính ví dụ tạo.
            repository.deleteByConversationId(id);
        }
    }
}
```

Khi chạy, gọi `verifyRoundTrip()` bằng một bài test hoặc bean thử nghiệm có inject `ChatMemoryRepository`. Mọi thao tác đều đi qua **cùng Neo4j driver/database**. Kỳ vọng là nhận lại đúng hai message theo thứ tự `USER` rồi `ASSISTANT`. Đây mới là kiểm chứng cơ bản; với message có metadata, media hoặc tool calls, phải kiểm tra cả cấu trúc phụ.

Để thử **khôi phục sau restart**, làm thành hai bước **riêng**:

1. Dùng một ID thử nghiệm cố định do bạn kiểm soát. Ghi message vào Neo4j rồi dừng ứng dụng **mà không xóa ID**.
2. Khởi động lại ứng dụng, dùng cùng cấu hình Neo4j và `findByConversationId(id)`. Dữ liệu cần còn nếu database vẫn tồn tại và không có chính sách xóa/đổi schema. Kết thúc bài thử, gọi `deleteByConversationId(id)` để dọn đúng ID của mình.

Đừng dùng đoạn `finally` ở ví dụ đầu cho bài thử restart, vì nó cố ý xóa dữ liệu ngay khi phép thử kết thúc. Cũng đừng thử bằng một `InMemoryChatMemoryRepository` hoặc một database Neo4j tạm đã bị xóa volume khi container khởi động lại.

## 7. Quan sát graph bằng Cypher

Neo4j Browser hoặc một giao diện Cypher có thể giúp xác nhận rằng hội thoại đã trở thành các node liên kết. Sau khi ghi một cuộc hội thoại **thử nghiệm**, cung cấp giá trị cho tham số `conversationId` và chạy truy vấn chỉ đọc sau với **label mặc định**:

```cypher
MATCH (s:Session {id: $conversationId})-[:HAS_MESSAGE]->(m:Message)
RETURN s.id AS conversationId,
       properties(m) AS messageProperties
LIMIT 20;
```

Để xem những node được liên kết với message:

```cypher
MATCH (s:Session {id: $conversationId})-[:HAS_MESSAGE]->(m:Message)
OPTIONAL MATCH (m)-[r]->(part)
RETURN properties(m) AS messageProperties,
       type(r) AS relationshipType,
       labels(part) AS partLabels,
       properties(part) AS partProperties
LIMIT 50;
```

Truy vấn thứ hai giúp khám phá quan hệ thực tế của phiên bản đang chạy. Nó có thể trả nhiều dòng cho cùng message vì một message có nhiều thành phần. Các label phụ hoặc tên thuộc tính có thể khác theo phiên bản và cấu hình.

**Lưu ý về thứ tự:** `LIMIT` không quy định thứ tự kết quả Cypher. Tài liệu Spring AI bảo đảm `Neo4jChatMemoryRepository` trả message theo message index tăng dần ở API `findByConversationId`; nếu viết Cypher riêng để xuất transcript, cần xem **tên thuộc tính index thật** trong graph và `ORDER BY` tường minh. Không dùng thứ tự node do UI hiển thị như thứ tự cuộc trò chuyện.

Nếu bạn đã đổi `session-label` hay `message-label`, phải thay `Session` và `Message` trong Cypher bằng label mới. Không đưa chuỗi `conversationId` người dùng gửi vào Cypher bằng cách nối string; hãy dùng **tham số** và kiểm tra quyền truy cập phía ứng dụng.

### Quan sát gì sau khi ghi dữ liệu?

- Có một node cuộc hội thoại tương ứng ID thử nghiệm.
- Các node thông điệp được gắn với cuộc hội thoại qua `HAS_MESSAGE`.
- Dữ liệu text/role và chỉ số thứ tự tồn tại ở các thuộc tính của message theo schema thực tế.
- Các thành phần phụ như metadata, media, tool calls xuất hiện khi message đầu vào có dữ liệu phù hợp và backend hỗ trợ lưu.
- Sau `deleteByConversationId(id)`, việc truy vấn lại ID thử nghiệm không còn trả lịch sử đó.

Không sửa hoặc xóa thủ công các node nội bộ của repository bằng Cypher trong lúc `ChatMemory` đang sử dụng chúng. Muốn xóa một conversation, dùng API repository/ứng dụng đã kiểm tra quyền, tránh làm hỏng quan hệ hoặc để lại node mồ côi.

## 8. Tool calls: backend có hỗ trợ vẫn cần advisor nhìn thấy chúng

Một `AssistantMessage` có thể yêu cầu gọi công cụ, còn kết quả của công cụ nằm trong `ToolResponseMessage`. Tài liệu Spring AI 2.0 xác định Neo4j, Redis và InMemory là các repository tích hợp sẵn có thể lưu **đầy đủ các loại message phục vụ tool calling**, khác với một số repository JDBC/Cassandra/MongoDB của API chat memory cũ.

Tuy nhiên, điều đó **không có nghĩa** mọi cuộc hội thoại qua `ChatClient` sẽ tự có đầy đủ node tool. Mặc định trong Spring AI 2.0, `MessageChatMemoryAdvisor` chạy **ngoài** vòng `ToolCallingAdvisor`: nó chỉ thấy `UserMessage` và `AssistantMessage` cuối cùng của lượt. Các lời gọi và kết quả tool trung gian không đi vào repository.

```mermaid
flowchart TD
    U["USER hỏi tình trạng đơn hàng"] --> MA["Memory advisor mặc định"]
    MA --> TL["ToolCallingAdvisor loop"]
    TL --> TC["ASSISTANT gọi getOrder"]
    TC --> TR["TOOL trả kết quả"]
    TR --> TA["ASSISTANT trả lời cuối"]
    TA --> MA
    MA --> NR["Neo4j: lưu USER + ASSISTANT cuối"]
```

Trong **Spring AI 2.0.x**, nếu thật sự cần lưu chuỗi tool đầy đủ, có thể đặt memory advisor vào bên trong vòng tool bằng thứ tự lớn hơn `ToolCallingAdvisor.DEFAULT_ORDER`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

// Spring AI 2.0.x; có ChatModel và ChatMemory đã cấu hình.
var advisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(advisor)
        .build();
```

Nếu dùng `ToolCallingAdvisor` do `ChatClient` tự đăng ký, Spring AI 2.0 xử lý việc tắt lịch sử nội bộ để tránh ghi trùng khi memory advisor nằm trong vòng tool. Nếu tự dựng tool advisor, cần xem `disableInternalConversationHistory()`. Với Spring AI 1.x, vòng tool diễn ra ở tầng model nên advisor không thể quan sát trung gian theo cách này.

Sau khi cấu hình, kiểm chứng bằng cách đọc lại `findByConversationId(id)` và so sánh tool call ID, tên công cụ, arguments/result và thứ tự. Việc một backend **hỗ trợ** tool messages chỉ nói về khả năng serializer của nó; lưu được trong ứng dụng thực còn phụ thuộc luồng advisor, model và phiên bản.

## 9. Neo4j Chat Memory khác Neo4j Vector Store như thế nào?

Đây là hai vai trò khác nhau dù cùng dùng Neo4j:

| Khía cạnh | `Neo4jChatMemoryRepository` | `Neo4jVectorStore` |
| --- | --- | --- |
| Dữ liệu chính | Danh sách các `Message` theo `conversationId` | `Document` hoặc chunk kèm embedding. |
| Mục tiêu truy xuất | Lấy lịch sử có thứ tự để dựng prompt hội thoại | Tìm các đoạn gần nhau trong không gian vector theo nội dung/ngữ nghĩa. |
| Bộ API | `ChatMemoryRepository`, `ChatMemory`, memory advisor | `VectorStore` và các advisor truy xuất tương ứng. |
| Thứ tự trò chuyện | Quan trọng; repository đọc theo message index | Kết quả thường xếp theo độ tương đồng, không phải thứ tự hội thoại. |
| Yêu cầu mô hình embedding | Không cần để lưu message thông thường | Cần embedding model và index vector cấu hình phù hợp. |
| Khả năng tái dựng tool transcript | Có thể lưu cấu trúc tool message ở API cũ khi advisor quan sát được | Không bảo đảm tái dựng tuần tự một lượt gọi công cụ. |

**`Neo4jChatMemoryRepository` không tự tạo vector embeddings, không tự tìm “các lần nói chuyện tương tự” và không tự dựng knowledge graph từ văn bản.** Muốn bộ nhớ ngữ nghĩa dài hạn, có thể kết hợp `VectorStoreChatMemoryAdvisor` và một `Neo4jVectorStore` hoặc vector store khác. Mỗi nguồn cần ràng buộc tenant, hạn chế dữ liệu trả về và chính sách retention riêng.

Ví dụ: cửa sổ `MessageWindowChatMemory.maxMessages(12)` giữ các lượt gần đây. Một vector store tìm các đoạn mô tả sở thích học tập liên quan từ lịch sử xa. Trước khi đưa các đoạn đó vào prompt, ứng dụng giới hạn số kết quả và token. Vector retrieval có thể bỏ sót hoặc tìm nhầm, nên các thông tin nghiệp vụ như quyền truy cập, thanh toán hoặc trạng thái đơn hàng phải được lấy từ hệ thống nguồn đáng tin cậy.

## 10. Nhiều bản sao, chi phí và tính nhất quán

Khác với `InMemoryChatMemoryRepository`, Neo4j là dịch vụ bên ngoài. Nếu hai bản sao Spring Boot cùng kết nối **đúng một database Neo4j** và cùng schema, dữ liệu cuộc hội thoại có thể được đọc bởi cả hai bản sao ngay cả khi một pod khởi động lại. Điều này không bảo đảm tự động thứ tự hợp lệ khi hai request cùng ghi vào một conversation.

```mermaid
flowchart TD
    U["Người dùng / conversationId"] --> LB["Load balancer"]
    LB --> A["Pod A: ChatMemory"]
    LB --> B["Pod B: ChatMemory"]
    A --> D[("Neo4j database dùng chung")]
    B --> D
```

**Nguy cơ cập nhật cạnh tranh:** `MessageWindowChatMemory.add` có thể thực hiện chuỗi đọc lịch sử → nối thêm → cắt cửa sổ → `repository.saveAll`. Hai request song song với cùng ID có thể cùng đọc snapshot cũ và ghi đè nhau. Việc từng thao tác Neo4j là transaction không tự làm cho **toàn bộ chuỗi đọc–sửa–ghi ở tầng ứng dụng** trở thành thao tác nguyên tử.

Giải pháp tùy quy mô: tuần tự hóa lượt theo `conversationId`, dùng queue phân vùng, khóa phối hợp giữa các instance hoặc cơ chế version/transaction thích hợp. Không dựa vào khóa JVM cục bộ nếu ứng dụng có nhiều pod. Đồng thời cần xử lý timeout/retry để tránh ghi trùng lượt.

Các chi phí cần theo dõi:

- **Kết nối và I/O:** Neo4j phát sinh network round-trip, độ trễ và tài nguyên database; pool `Driver` nên được dùng chung và cấu hình phù hợp.
- **Kích thước graph:** Số conversation, message, metadata/tool/media node và các index đều tốn dung lượng. `maxMessages` giới hạn số message theo conversation nhưng không giới hạn số conversation hay độ lớn từng message.
- **Token LLM:** Neo4j lưu bền không làm giảm token tự động; mỗi lượt advisor có thể gửi lại lịch sử và dữ liệu truy xuất. Theo dõi `promptTokens` và chi phí provider.
- **Backup, retention và migration:** Cần sao lưu/khôi phục Neo4j, quy trình nâng cấp schema/index, chính sách xóa theo yêu cầu và kiểm chứng phục hồi.

## 11. Quyền riêng tư và an toàn dữ liệu

Hội thoại có thể chứa tên người dùng, dữ liệu khách hàng, code nội bộ hoặc kết quả công cụ nhạy cảm. Khi lưu thành node graph, nguy cơ còn đến từ việc một truy vấn Cypher lấy được quan hệ giữa nhiều conversation. Repository chỉ phân nhóm theo `conversationId`; **ID không phải cơ chế phân quyền**.

Thực hành cần có:

1. Tạo hoặc xác nhận `conversationId` phía server, kiểm tra chủ sở hữu và tenant trên **mọi** thao tác đọc/ghi/xóa.
2. Cấu hình tài khoản Neo4j theo **quyền tối thiểu**, tách môi trường thử nghiệm và production, dùng TLS khi kết nối qua mạng không đáng tin cậy.
3. Không ghi API key, mật khẩu, token đăng nhập hay dữ liệu không cần thiết vào message, metadata hoặc kết quả tool.
4. Thiết kế chính sách xóa, thời hạn lưu và sao lưu. Việc `chatMemory.clear(id)` chỉ tác động kho đang dùng; không tự xóa bản sao trong log, backup hay vector store.
5. Nếu xây knowledge graph hoặc truy vấn mở rộng trên cùng database, luôn ràng buộc kết quả với tenant/ACL. Truy vấn theo graph path không được vượt khỏi phạm vi quyền của người gọi.
6. Hạn chế log transcript thô; theo dõi số lượng message, độ trễ, lỗi, chi phí và token ở mức tổng hợp, tránh vô tình lưu dữ liệu nhạy cảm vào telemetry.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không inject được `Neo4jChatMemoryRepository` | Thiếu starter hoặc auto-configuration bị loại trừ | Kiểm tra dependency, Spring AI BOM/Boot tương thích và startup logs. |
| Kết nối Neo4j thất bại | Sai URI/credentials, network, TLS hoặc database chưa sẵn sàng | Xác thực biến môi trường, kết nối Bolt, quyền của tài khoản. |
| Query Cypher trả 0 dù ứng dụng đã ghi | Dùng sai ID, database, label hoặc bị memory cắt/xóa | Kiểm tra `findByConversationId(id)`, config label và index; dùng ID thử nghiệm có quyền. |
| Lỗi cú pháp Cypher liên quan dynamic label | Neo4j server không hỗ trợ cú pháp mà phiên bản Spring AI đang sử dụng | Kiểm tra ma trận tương thích Neo4j server/driver/Spring AI; nâng phiên bản phù hợp hoặc điều chỉnh stack. |
| Không thấy tool node sau khi chat dùng tool | Advisor mặc định chạy ngoài tool loop | Kiểm tra thứ tự advisor và API tool loop; thử round-trip trực tiếp ở repository. |
| Tool/metadata/media mất một số trường | Serializer không hỗ trợ kiểu giá trị thực tế hoặc chênh phiên bản | Test round-trip từng trường, làm sạch/chuẩn hóa metadata phù hợp. |
| Chatbot quên lịch sử lâu trước đó | `MessageWindowChatMemory` đã cắt dữ liệu | Tăng cửa sổ hợp lý hoặc lưu event history riêng, kết hợp tóm tắt/vector recall. |
| Hai request cùng ID làm mất một lượt | Tranh chấp đọc–sửa–ghi snapshot | Tuần tự hóa theo conversation hoặc dùng cơ chế concurrency dùng chung. |
| Đổi tên label rồi không thấy hội thoại cũ | Truy vấn không còn tìm label dữ liệu cũ | Lập kế hoạch migration; không tự ý đổi label ở production. |
| Sau chuyển sang Session Memory không thấy chat cũ | Repository chat memory và session repository có schema khác | Thiết kế import/migration dữ liệu riêng; không giả định tự chuyển. |

## 13. Bài tập thực hành và câu hỏi kiểm tra

**Bài tập 1 — Round-trip:** Dùng `Neo4jMemoryProbe` từ mục 6. Ghi hai message rồi đọc lại; xác minh số lượng, `MessageType`, text và thứ tự. Mở Neo4j Browser để xem node theo ID; dọn dữ liệu bằng repository API sau khi hoàn tất.

**Bài tập 2 — Cửa sổ:** Tạo `MessageWindowChatMemory.maxMessages(4)`, thêm ba cặp user/assistant liên tiếp với cùng ID, đọc lại bằng `chatMemory.get(id)`. So sánh các lượt còn trong memory và các node `Message` sau khi cửa sổ cắt; giải thích vì sao kho Neo4j vẫn có thể không giữ lịch sử đầy đủ.

**Bài tập 3 — Nhiều instance:** Chạy hai bản Spring Boot cùng kết nối Neo4j. Gửi một message đến A rồi dùng B đọc lại với cùng ID. Khởi động lại A và xác nhận B vẫn đọc được; sau đó gửi hai request đồng thời cùng ID để xem ứng dụng cần xử lý thứ tự ra sao.

**Bài tập 4 — Tool loop:** Ở Spring AI 2.0.x, so sánh memory advisor mặc định (ngoài vòng tool) với cấu hình inside-loop. Kiểm tra tool-call ID/result trong repository và graph; không chỉ dựa vào số node.

**Bài tập 5 — Lưu trữ ngữ nghĩa:** Tạo một câu hỏi cần thông tin ở lượt chat rất cũ. Phân biệt việc lấy **message theo thứ tự** từ `Neo4jChatMemoryRepository` với việc dùng một vector store tìm **đoạn liên quan**. Đề xuất giới hạn kết quả/token và bộ lọc quyền truy cập.

Một triển khai đạt yêu cầu khi bạn có bằng chứng đọc lại được message đúng role/thứ tự, truy vấn graph đúng `conversationId`, không lẫn dữ liệu giữa người dùng, sống qua restart với database bền vững, kiểm soát cạnh tranh ghi và biết rõ khi nào tool transcript không được ghi.

## 14. Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `Neo4jChatMemoryRepository`, starter, builder, label, index, `ChatMemory`, phiên bản API và Session Memory.
- [Spring AI — Tool Calling: Memory and the Tool Loop](https://docs.spring.io/spring-ai/reference/api/tools.html#_memory_and_the_tool_loop): vị trí advisor, tool messages và backend hỗ trợ.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): kiến trúc `SessionService`, `SessionRepository` và các repository session hiện có.
- [Spring AI — Neo4j Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html): cấu hình Neo4j driver và hệ thống vector memory riêng biệt.
- [Neo4j — Cypher Manual](https://neo4j.com/docs/cypher-manual/current/): cú pháp `MATCH`, tham số, label, `ORDER BY` và kiểm tra graph.
