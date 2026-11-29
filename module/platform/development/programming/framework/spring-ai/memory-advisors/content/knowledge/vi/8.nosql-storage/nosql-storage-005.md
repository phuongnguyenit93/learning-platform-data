# Phân biệt repository tích hợp với phần mở rộng bên ngoài như Cosmos DB

## 1. Mục tiêu bài học

Ứng dụng trợ lý học Java cần nhớ cuộc trao đổi ngay cả khi người dùng đóng trình duyệt hoặc dịch vụ Spring Boot khởi động lại. Để làm được điều đó, ứng dụng có thể lưu các thông điệp bằng `ChatMemoryRepository`. Ngoài cơ sở dữ liệu quan hệ qua JDBC, Spring AI còn hỗ trợ một số kho NoSQL.

Khi tìm tài liệu, bạn có thể thấy `MongoChatMemoryRepository`, `CassandraChatMemoryRepository`, `Neo4jChatMemoryRepository`, `RedisChatMemoryRepository` và `CosmosDBChatMemoryRepository`. Chúng cùng phục vụ lưu trữ hội thoại, nhưng **không cùng thuộc một gói phát hành và không do cùng một nhóm trực tiếp duy trì**. Sự khác biệt này ảnh hưởng đến dependency, cấu hình, hỗ trợ phiên bản và trách nhiệm vận hành.

Sau bài học, bạn có thể:

- Nhận biết **repository tích hợp trong dự án Spring AI** và **repository từ module bên ngoài**.
- Giải thích vì sao Azure Cosmos DB từng xuất hiện trong Spring AI nhưng hiện được phân phối bởi nhóm Azure Cosmos DB.
- Chọn đúng dependency và kiểu cấu hình cho MongoDB hoặc Cosmos DB.
- Sử dụng cả hai loại repository thông qua giao diện `ChatMemoryRepository` và kết nối với `ChatMemory`/`MessageChatMemoryAdvisor`.
- Xây dựng tiêu chí đánh giá tương thích, độ bền dữ liệu, phân quyền, chi phí và khả năng lưu các loại message.
- Phân biệt lưu trữ chat memory với Vector Store dùng cho truy xuất ngữ nghĩa.

Bài thuộc chương **Lưu trữ NoSQL** của module **SPRING_AI_MEMORY_ADVISORS**, trong đó ChatMemory, ChatMemoryRepository và Advisor phối hợp để duy trì ngữ cảnh cho ChatClient.

## 2. "Tích hợp" và "bên ngoài" là khác nhau ở đâu?

**Repository tích hợp (built-in)** là triển khai được phát hành và tài liệu hóa trong hệ module do chính dự án Spring AI duy trì. Bạn thêm starter tương ứng, khai báo kết nối kho dữ liệu và có thể tận dụng cơ chế auto-configuration nếu phiên bản hỗ trợ.

**Repository bên ngoài (external extension)** là thư viện do nhóm khác duy trì nhưng triển khai giao diện của Spring AI. Nó vẫn có thể cung cấp Spring Boot auto-configuration, builder và đầy đủ thao tác đọc/ghi. "Bên ngoài" nói về **nguồn duy trì và phát hành**, không có nghĩa bắt buộc phải viết repository thủ công.

~~~mermaid
flowchart TD
    API["ChatMemoryRepository<br/>giao diện của Spring AI"]
    API --> B["Các triển khai Spring AI duy trì"]
    API --> X["Các triển khai do bên ngoài duy trì"]
    B --> M["MongoChatMemoryRepository"]
    B --> C["CassandraChatMemoryRepository"]
    B --> N["Neo4jChatMemoryRepository"]
    B --> R["RedisChatMemoryRepository"]
    X --> D["CosmosDBChatMemoryRepository<br/>Azure Cosmos DB team"]
    API --> CM["ChatMemory<br/>ví dụ MessageWindowChatMemory"]
    CM --> A["MessageChatMemoryAdvisor"]
    A --> CC["ChatClient"]
~~~

Bảng so sánh:

| Tiêu chí | Repository tích hợp | Repository bên ngoài như Cosmos DB |
|---|---|---|
| Nơi duy trì mã nguồn | Dự án Spring AI | Nhóm/tổ chức phát triển extension |
| Maven groupId thường gặp | `org.springframework.ai` | `com.azure.spring.ai` cho Cosmos DB extension hiện nay |
| Chu kỳ phát hành | Theo bản phát hành tương ứng của Spring AI | Có phiên bản và lịch phát hành riêng |
| API tích hợp | Triển khai `ChatMemoryRepository` | Cũng triển khai `ChatMemoryRepository` trong phiên bản tương thích |
| Auto-configuration | Thường có starter của Spring AI | Có thể có module auto-configuration riêng của extension |
| Cấu hình kết nối | Thuộc tính của repository và hệ CSDL tương ứng | Thuộc tính do extension quy định |
| Trách nhiệm kiểm tra tương thích | Theo release notes Spring AI | Phải kiểm tra **cả** Spring AI và extension |
| Cần chạy dịch vụ dữ liệu? | Có, nếu không dùng kho trong RAM | Có, ví dụ tài khoản Azure Cosmos DB và quyền phù hợp |

**Đừng suy ra "tích hợp" có nghĩa cơ sở dữ liệu được cài sẵn.** Dù dùng MongoDB starter chính thức, bạn vẫn cần MongoDB đang chạy, cấu hình kết nối, tài khoản và quyền cần thiết.

## 3. Lưu ý đặc biệt về phiên bản Spring AI và Cosmos DB

Trạng thái tích hợp có thể **thay đổi giữa các phiên bản**:

1. Ở một số bản Spring AI 1.x, tài liệu và API từng liệt kê module Azure Cosmos DB dưới namespace `org.springframework.ai`.
2. **Từ Spring AI 2.0.0-M7**, các module Cosmos DB dành cho Vector Store và Chat Memory cùng auto-configuration/starter liên quan **được chuyển khỏi dự án Spring AI**. Nhóm Azure Cosmos DB hiện duy trì các module độc lập.
3. Tài liệu Spring AI **2.1.0** còn hiển thị `CosmosDBChatMemoryRepository` trong phần repository, nhưng mô tả rõ đó là **module bên ngoài**; việc xuất hiện trong trang tài liệu chính thức không đồng nghĩa nó nằm trong bộ starter Spring AI.
4. Từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các repository chat memory truyền thống được đánh dấu **deprecated**, dự kiến loại bỏ trong **3.0.0** để chuyển sang **Session Memory**. Đây là cảnh báo về lộ trình API, không có nghĩa mọi ứng dụng 2.1 dùng chúng đều dừng hoạt động ngay.

Ví dụ: nếu bạn đang dùng Spring AI 2.x và sao chép Maven dependency Cosmos DB cũ với groupId `org.springframework.ai` từ một hướng dẫn 1.x, bản artifact đó có thể không tồn tại trong dòng phát hành bạn đã chọn. Phải tra tài liệu của nhà duy trì hiện tại để lấy tọa độ Maven và ma trận phiên bản.

**Quy tắc thực hành:** luôn kiểm tra **Spring AI version + Spring Boot version + extension version + Java version** trước khi cấu hình. Tài liệu của extension Cosmos DB v1.0.0 ghi yêu cầu Java 21+, Spring Boot 4.1+, Spring AI 2.0+; cần xác minh ma trận đúng với bản phát hành dự định triển khai.

## 4. Những repository NoSQL do Spring AI tích hợp

Theo tài liệu Spring AI 2.1.0, những repository NoSQL điển hình gồm:

| Repository | Loại hệ dữ liệu | Dependency starter (groupId `org.springframework.ai`) | Lưu ý vận hành |
|---|---|---|---|
| `MongoChatMemoryRepository` | MongoDB, document | `spring-ai-starter-model-chat-memory-repository-mongodb` | Dùng Spring Data MongoDB; hỗ trợ TTL và tạo index theo cấu hình |
| `CassandraChatMemoryRepository` | Apache Cassandra, wide-column | `spring-ai-starter-model-chat-memory-repository-cassandra` | Có thể dùng TTL; cần keyspace và kết nối CQL phù hợp |
| `Neo4jChatMemoryRepository` | Neo4j, graph | `spring-ai-starter-model-chat-memory-repository-neo4j` | Lưu hội thoại bằng node/relationship; quản lý label và index |
| `RedisChatMemoryRepository` | Redis Stack, key/document JSON | `spring-ai-starter-model-chat-memory-repository-redis` | Yêu cầu Redis Stack với Redis Query Engine và RedisJSON, có TTL/index |

`JdbcChatMemoryRepository` cũng là repository tích hợp, nhưng sử dụng cơ sở dữ liệu **quan hệ** nên không thuộc nhóm NoSQL trong bảng.

### 4.1. MongoDB: lựa chọn dễ hình dung cho dữ liệu hội thoại

MongoDB lưu dữ liệu dạng document. Trong Spring AI, có thể dùng starter để tạo `MongoChatMemoryRepository` tự động hoặc dùng builder với `MongoTemplate`:

~~~java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.mongo.MongoChatMemoryRepository;
import org.springframework.data.mongodb.core.MongoTemplate;

// mongoTemplate do Spring Data MongoDB cấu hình và cung cấp.
ChatMemoryRepository repository = MongoChatMemoryRepository.builder()
    .mongoTemplate(mongoTemplate)
    .build();
~~~

Đoạn này minh họa API tạo repository; trong Spring Boot, bạn sẽ dùng nó trong một method `@Bean` hoặc chỉ nhận bean do starter tự cấu hình. Không nên đăng ký hai bean repository mà không chủ động chọn bean nào được sử dụng.

Để lưu lâu dài, cần quy định kết nối, index, TTL và backup. Dữ liệu trong MongoDB khác với transcript hiển thị ở UI nếu `ChatMemory` đã giới hạn cửa sổ.

### 4.2. Cassandra: dữ liệu phân tán và TTL

`CassandraChatMemoryRepository` thích hợp khi hệ thống đã vận hành Cassandra và muốn dùng khả năng phân tán, khả dụng hoặc TTL của Cassandra. Cần xác định keyspace, bảng, kiểu dữ liệu và thời hạn giữ message.

Việc đặt TTL là một chính sách **lưu trữ**, không phải một chức năng tự động tóm tắt lịch sử. Khi message hết hạn, yêu cầu sau không thể dựa vào message đã bị xóa để tạo ngữ cảnh.

### 4.3. Neo4j: lưu thông điệp trong graph

`Neo4jChatMemoryRepository` dùng node và relationship để biểu diễn hội thoại. Đây là lựa chọn phù hợp nếu ứng dụng đã dùng Neo4j và muốn quản lý hội thoại trong cùng nền tảng. Các node/label, chỉ mục conversation ID và thứ tự message phải được cấu hình đúng.

Có graph database **không có nghĩa** Spring AI tự tìm quan hệ ngữ nghĩa, tự tạo entity hay tự xây knowledge graph từ hội thoại. Repository vẫn chủ yếu đọc/ghi message theo contract.

### 4.4. Redis Stack: truy xuất nhanh và thời hạn sống

`RedisChatMemoryRepository` sử dụng Redis Stack với RedisJSON và Redis Query Engine, hỗ trợ TTL và có thể cung cấp khả năng truy vấn nâng cao. Nếu sử dụng Redis chỉ như cache tạm, cần xác định chiến lược hết hạn, lưu bền và khôi phục phù hợp với yêu cầu thực tế.

**Không đánh đồng Redis Stack chat repository với bất kỳ Redis instance tối giản nào.** Một số tính năng của repository yêu cầu các module/index mà Redis server đích phải có.

### 4.5. Giới hạn hỗ trợ loại thông điệp

Một điểm dễ bỏ qua: ở nhánh ChatMemoryRepository truyền thống, các triển khai như **MongoDB, Cassandra và JDBC** được tài liệu Spring AI 2.1 cảnh báo có thể **loại bỏ âm thầm** `AssistantMessage` chứa tool call và `ToolResponseMessage` khi lưu. Vì vậy, không chỉ kiểm tra lưu/đọc văn bản USER/ASSISTANT; nếu trợ lý dùng công cụ, phải kiểm tra round-trip với chính các loại message thực tế.

Ở nhánh Session Memory, JDBC session repository được tài liệu khuyến nghị cho trường hợp cần lưu đầy đủ các loại thông điệp. Khả năng của những backend khác, nhất là extension bên ngoài, cần xác minh từ tài liệu và thử nghiệm; không suy ra chúng giống nhau chỉ vì cùng triển khai một interface.

## 5. Cosmos DB: tương thích API nhưng phân phối độc lập

### 5.1. Repository này thuộc dự án nào?

Ở Spring AI 2.x, `CosmosDBChatMemoryRepository` được phân phối qua **Spring AI Azure Cosmos DB** do **Azure Cosmos DB team** duy trì. Nó hỗ trợ **Azure Cosmos DB for NoSQL** và thực hiện contract `ChatMemoryRepository` của Spring AI để lưu và đọc message theo conversation ID.

Vì vậy, hai ý sau có thể đồng thời đúng:

- `CosmosDBChatMemoryRepository` **tương thích kiến trúc ChatMemory của Spring AI** trong ma trận phiên bản được extension hỗ trợ.
- Mã phát hành và dependency hiện tại của nó **thuộc một dự án bên ngoài** Spring AI, dù tài liệu Spring AI dẫn đường tới dự án này.

Điều này quan trọng khi kiểm tra lỗi: lỗi ở tầng `ChatMemory`/Advisor và lỗi ở Cosmos SDK, cách phân vùng, xác thực hay auto-configuration có thể cần theo dõi hai nguồn tài liệu và hai nhóm duy trì khác nhau.

### 5.2. Chat Memory và Vector Store của Cosmos DB là hai mô-đun khác nhau

Dự án Cosmos DB có các module riêng cho:

| Chức năng | Cách sử dụng |
|---|---|
| **Chat Memory Repository** | Lưu/đọc chuỗi Message theo conversation ID để phục vụ ngữ cảnh hội thoại |
| **Vector Store** | Lưu embedding của `Document` và truy vấn tương đồng để tìm thông tin liên quan |
| **Auto-configuration cho Chat Memory** | Tạo repository bean theo thuộc tính Spring Boot |
| **Auto-configuration cho Vector Store** | Cấu hình kết nối và vector store theo các thuộc tính riêng |

**Cài Chat Memory module không tự động tạo Vector Store hoặc embedding**. Nếu ứng dụng cần bộ nhớ ngữ nghĩa, phải thiết kế khâu lưu/tìm vector, quyền truy cập và cách đưa dữ liệu truy xuất vào prompt.

### 5.3. Cách phân vùng dữ liệu

Tài liệu extension sử dụng đường dẫn **`/conversationId`** làm partition key mặc định cho container chat memory. Thiết kế này giúp gom dữ liệu theo cuộc trò chuyện và thuận tiện cho các thao tác theo ID.

Nhưng **partition key không thay thế cơ chế phân quyền ở tầng ứng dụng**. Người dùng A không nên được phép gửi một conversation ID của B để đọc thông điệp của B. Với hệ thống nhiều tenant, cần chủ động quản lý quyền truy cập, tính duy nhất của ID và xem xét chiến lược partition nếu số lượng hoặc phân bố cuộc trò chuyện thay đổi nhiều.

## 6. Thực hành 1: repository tích hợp qua MongoDB starter

Ví dụ này dành cho dự án **Spring AI dòng có ChatMemoryRepository 1.x/2.x**, dùng Spring Boot và một MongoDB khả dụng. Đừng kết hợp cả MongoDB và Cosmos DB repository starter trong cùng ví dụ nếu chưa cấu hình chọn bean rõ ràng.

### 6.1. Dependency Maven

Khi đã dùng Spring AI BOM phù hợp với Spring Boot, thêm:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-mongodb</artifactId>
</dependency>
~~~

Starter này cung cấp tích hợp `MongoChatMemoryRepository` trong hệ Spring AI. Bạn vẫn cần thiết lập kết nối MongoDB, thông tin xác thực và các quyền cần thiết cho môi trường cụ thể.

### 6.2. Dùng repository qua giao diện chung

Sau khi Spring tạo bean, code ứng dụng có thể chỉ phụ thuộc `ChatMemoryRepository`:

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.stereotype.Service;

@Service
public class StoredConversationService {

    private final ChatMemoryRepository repository;

    public StoredConversationService(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public void writeExample() {
        repository.saveAll("study-session-001", List.of(
            new UserMessage("Tôi muốn học về Spring AI."),
            new AssistantMessage("Ta sẽ bắt đầu từ ChatMemory.")
        ));
    }

    public List<Message> readExample() {
        return repository.findByConversationId("study-session-001");
    }
}
~~~

Gọi `writeExample()` một lần, sau đó `readExample()`. Kỳ vọng nhận danh sách hai message theo thứ tự đã ghi. Sau khi khởi động lại ứng dụng, nếu vẫn kết nối cùng database và dữ liệu chưa bị xóa/hết hạn, `readExample()` có thể lấy lại hai message.

**Nhớ rằng `saveAll` ghi thay thế danh sách hiện tại**, không phải phương thức thêm một message vào cuối. Khi cần quản lý cửa sổ và nối lịch sử, sử dụng `ChatMemory.add(...)` theo đúng chính sách của `ChatMemory`.

## 7. Thực hành 2: repository bên ngoài qua Azure Cosmos DB

Các bước dưới đây dựa trên tài liệu **Azure Cosmos DB extension v1.0.0**. Đây là ví dụ tách biệt với bài MongoDB ở trên; chọn một repository để cấu hình cho ứng dụng demo.

### 7.1. Dependency Maven do Azure Cosmos DB team phát hành

Để sử dụng **auto-configuration** dành riêng cho Cosmos DB chat memory:

~~~xml
<dependency>
    <groupId>com.azure.spring.ai</groupId>
    <artifactId>spring-ai-autoconfigure-model-chat-memory-repository-cosmos-db</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

Module trên kéo theo module triển khai `spring-ai-model-chat-memory-repository-cosmos-db` của cùng dự án. Nếu cấu hình thủ công thay cho auto-configuration, có thể dùng trực tiếp module triển khai. **Không dùng lại groupId `org.springframework.ai` cho dependency Cosmos DB hiện hành.**

Giá trị `1.0.0` ở đây là phiên bản đã được tài liệu external công bố, **không có nghĩa nó trùng phiên bản Spring AI**. Kiểm tra yêu cầu Java, Spring Boot, Spring AI và thông báo phát hành của extension trước khi ứng dụng thực tế được triển khai.

### 7.2. Cấu hình Spring Boot

Ví dụ `application.yml`:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          cosmosdb:
            endpoint: ${COSMOS_DB_ENDPOINT}
            database-name: springai
            container-name: chat_memory
            connection-mode: gateway
            partition-key-path: /conversationId
~~~

`COSMOS_ENDPOINT` là địa chỉ dịch vụ được cung cấp qua biến môi trường, ví dụ endpoint của Cosmos DB account trong Azure. Theo tài liệu extension, khi **không cấu hình `key`**, auto-configuration sử dụng **DefaultAzureCredential**; bạn cần chuẩn bị Azure Identity và quyền tương ứng.

Đối với môi trường học tập cần kết nối bằng key, extension cũng cung cấp thuộc tính `spring.ai.chat.memory.repository.cosmosdb.key`. Đừng ghi key thật trong repository, tài liệu công khai hoặc log; hãy dùng secret manager hoặc biến môi trường phù hợp.

Tài liệu extension cho biết auto-configuration có khả năng tạo database/container nếu chúng chưa tồn tại. Khả năng này còn phụ thuộc quyền của danh tính kết nối. Trong production, cân nhắc quản lý tài nguyên và quyền tạo/xóa bằng hạ tầng triển khai riêng.

### 7.3. Inject repository và kiểm tra

Với dependency, cấu hình và quyền truy cập hợp lệ, Spring Boot có thể tạo bean `CosmosDBChatMemoryRepository`. Lớp `StoredConversationService` ở phần MongoDB tiếp tục sử dụng được **không đổi các lệnh `saveAll`/`findByConversationId`**, vì nó chỉ phụ thuộc `ChatMemoryRepository`.

Điểm khác biệt nằm ở **dependency, auto-configuration, credential và nơi lưu**, không nằm ở hợp đồng đọc/ghi cơ bản mà service sử dụng.

Khi chuyển backend, hãy chạy lại thao tác ghi/đọc và kiểm tra đối tượng bean thực sự được inject. Cần kiểm tra đặc biệt nếu dự án có nhiều bean cùng kiểu `ChatMemoryRepository`; Spring không thể tự quyết định ý định nghiệp vụ của bạn trong mọi cấu hình.

### 7.4. Cấu hình thủ công khi không dùng auto-configuration

Extension cũng cung cấp ví dụ tạo `CosmosDBChatMemoryRepository` bằng client Azure Cosmos DB và cấu hình riêng:

~~~java
// Các lớp thuộc extension và Azure SDK cần có dependency tương ứng.
// Đoạn dưới minh họa cách khởi tạo trong mã cấu hình Java.
CosmosAsyncClient client = new CosmosClientBuilder()
    .endpoint(cosmosEndpoint)
    .credential(new DefaultAzureCredentialBuilder().build())
    .gatewayMode()
    .buildAsyncClient();

ChatMemoryRepository repository = CosmosDBChatMemoryRepository.create(
    CosmosDBChatMemoryRepositoryConfig.builder()
        .withCosmosClient(client)
        .withDatabaseName("springai")
        .withContainerName("chat_memory")
        .build()
);
~~~

Các import chính theo tài liệu extension:

~~~java
import com.azure.cosmos.CosmosAsyncClient;
import com.azure.cosmos.CosmosClientBuilder;
import com.azure.identity.DefaultAzureCredentialBuilder;
import com.azure.spring.ai.chat.memory.repository.cosmosdb.CosmosDBChatMemoryRepository;
import com.azure.spring.ai.chat.memory.repository.cosmosdb.CosmosDBChatMemoryRepositoryConfig;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
~~~

`cosmosEndpoint` là biến nhận endpoint từ cấu hình của ứng dụng; không phải một hằng cố định của Spring AI. Đoạn code minh họa chỉ hợp lệ khi SDK và extension tương thích, ứng dụng có quyền truy cập Cosmos DB và quản lý vòng đời client đúng cách.

Nếu đang dùng starter auto-configuration, **không cần** thêm đoạn cấu hình thủ công này.

## 8. Cùng một ChatMemory và Advisor cho các repository tương thích

Với interface chung, tầng quản lý ngữ cảnh có thể độc lập với công nghệ lưu trữ:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConversationMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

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

Ví dụ gọi:

~~~java
String conversationId = "user-42:study-session-001";

chatClient.prompt()
    .user("Tôi muốn học Spring Boot theo lịch 30 phút mỗi ngày.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String answer = chatClient.prompt()
    .user("Mỗi ngày tôi định học bao nhiêu phút?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Hai lời gọi dùng cùng ID để truy xuất cùng lịch sử. `MessageChatMemoryAdvisor` chỉ làm việc qua `ChatMemory`, còn `ChatMemory` dùng repository được inject: MongoDB hoặc Cosmos DB tùy cấu hình đã chọn.

**Lưu ý:** Mẫu `ChatMemory`/`MessageChatMemoryAdvisor` ở đây minh họa API truyền thống đang được dùng trong module học. Trên Spring AI 2.1+ cần tính đến việc các API này đã deprecated và xem xét thiết kế mới trên **Session Memory**.

Chỉ có repository không làm ChatClient tự nhớ; nếu không gắn Advisor hoặc không cung cấp conversation ID đúng, lịch sử có thể không được đưa vào lời gọi mô hình.

## 9. Kiểm tra hợp đồng thay vì chỉ kiểm tra khởi động thành công

Một extension tương thích trên giấy tờ vẫn cần được kiểm chứng trên backend thực tế.

### 9.1. Kịch bản đọc/ghi tối thiểu

Dùng `ChatMemoryRepository repository` đã inject và thử:

~~~java
String a = "tenantA:conversation-101";
String b = "tenantB:conversation-202";

repository.saveAll(a, List.of(
    new UserMessage("Tôi học vào thứ Hai."),
    new AssistantMessage("Tôi đã ghi nhận thứ Hai.")
));

repository.saveAll(b, List.of(
    new UserMessage("Tôi học vào thứ Sáu.")
));

List<Message> messagesA = repository.findByConversationId(a);
List<Message> messagesB = repository.findByConversationId(b);

System.out.println(messagesA.size()); // Kỳ vọng: 2
System.out.println(messagesB.size()); // Kỳ vọng: 1

repository.deleteByConversationId(a);
System.out.println(repository.findByConversationId(a).isEmpty()); // true
~~~

Để xác nhận **lưu bền**, hãy khởi động lại ứng dụng sau khi ghi và trước khi xóa, dùng lại cùng database/container và ID. Trường hợp repository có TTL hoặc quy tắc tự xóa, phải ghi nhận điều kiện này trong kết quả.

### 9.2. Những phép kiểm tra quan trọng

| Kiểm tra | Tại sao cần? |
|---|---|
| CRUD theo conversation ID | Xác minh đúng contract `saveAll`, `findByConversationId`, `deleteByConversationId` |
| Giữ đúng thứ tự message | Mô hình cần ngữ cảnh từ cũ tới mới |
| Không trộn A/B | Ngăn rò rỉ dữ liệu giữa cuộc trò chuyện |
| Đọc được sau restart | Xác minh kho lưu bền vững thay vì RAM |
| Lưu và đọc thông điệp có metadata/tool call/media | Phát hiện loại message bị lược hoặc biến đổi khi tuần tự hóa |
| Xử lý nhiều request cùng ID | Phát hiện ghi đè, mất cập nhật hoặc trùng lặp |
| Quyền đọc và xóa ở tenant khác | Phát hiện thiếu kiểm tra phân quyền |
| Theo dõi RU/latency/index/TTL | Đánh giá tải, chi phí và chính sách lưu trữ |

**Không suy luận "hỗ trợ mọi loại message" từ việc đọc được hai message văn bản đơn giản.** Đây là một kiểm tra nền tảng; các luồng tool calling và dữ liệu đa phương thức cần được kiểm chứng riêng.

## 10. Những lỗi chọn repository thường gặp

### 10.1. Chỉ thấy tên trong tài liệu rồi dùng nhầm dependency

Sai lầm: giả định Cosmos DB vẫn thuộc `org.springframework.ai` trên Spring AI 2.x. Hướng xử lý: xem **upgrade notes** và tài liệu extension của nhà duy trì, sau đó kiểm tra Maven coordinates và ma trận phiên bản.

### 10.2. Cho rằng external extension không có auto-configuration

Sai lầm: tự viết cấu hình client và bean ngay cả khi đã cài module auto-configuration của Azure Cosmos DB. Hướng xử lý: chọn một cách rõ ràng, xác minh bean nào được tạo và tránh xung đột nhiều bean repository.

### 10.3. Cho rằng cùng interface thì mọi hành vi giống hệt nhau

Contract của `ChatMemoryRepository` chỉ mô tả thao tác cơ bản. TTL, serialization, thứ tự lưu, khả năng round-trip message có tool call, tự tạo schema/container, giới hạn truy vấn và xử lý cạnh tranh có thể khác. Hướng xử lý: chạy bộ kịch bản nghiệp vụ trên đúng backend và phiên bản.

### 10.4. Đánh đồng kho hội thoại với bộ nhớ ngữ nghĩa

`ChatMemoryRepository` phục vụ thao tác trên message theo conversation ID. `VectorStore` tìm các đoạn liên quan bằng embedding. Việc dùng một dịch vụ dữ liệu như Cosmos DB cho cả hai tính năng không làm chúng tự chia sẻ lịch sử, embedding hoặc quyền truy cập. Hướng xử lý: thiết kế pipeline lưu/tìm ngữ nghĩa một cách tường minh.

### 10.5. Trông đợi repository lưu đầy đủ tất cả lượt

`MessageWindowChatMemory` có thể loại bỏ các message cũ để giữ giới hạn ngữ cảnh. Repository NoSQL lưu những gì chính sách bộ nhớ ghi lại; nó không tự phục hồi những message đã bị loại. Hướng xử lý: nếu yêu cầu lưu transcript đầy đủ, thiết kế kho dữ liệu phục vụ lịch sử/audit riêng, có kiểm soát lưu/xóa.

### 10.6. Dùng conversation ID như cơ chế bảo mật

Có phân vùng bằng `/conversationId` hoặc đặt ID khó đoán vẫn không đủ để xác thực người dùng. Hướng xử lý: ràng buộc conversation ID với user/tenant phía máy chủ, kiểm tra quyền **trước** khi thao tác repository, mã hóa/giới hạn secret, tránh log nội dung nhạy cảm.

## 11. Cân nhắc vận hành: nhất quán, quyền riêng tư và chi phí

**Tính nhất quán:** hội thoại có thể được ghi từ nhiều instance ứng dụng. Nếu hai request cùng đọc lịch sử cũ rồi ghi thay thế, một bản ghi cập nhật có thể bị mất. Cần đánh giá semantics của `saveAll`, transaction/concurrency, retries và thứ tự message ở backend đã chọn. Cũng cần cập nhật dữ kiện đã thay đổi thay vì cho mô hình dùng đồng thời thông tin cũ và mới trái ngược.

**Quyền riêng tư:** repository có thể chứa thông tin cá nhân hoặc nội dung nội bộ. Cần giới hạn quyền database, tách tenant, quản lý secret, audit thao tác đọc/xóa, đặt thời gian lưu phù hợp và lưu ý bản sao trong cache, backup, log hoặc Vector Store. Với Cosmos DB, Azure Identity/managed identity thường phù hợp hơn đưa key cố định vào cấu hình nguồn.

**Chi phí lưu trữ:** MongoDB có chi phí tài nguyên DB và index; Redis Stack cần đánh giá RAM/retention; Cassandra và Neo4j có chi phí vận hành cụm/index; Cosmos DB tính tới RU và cách phân vùng, throughput, vùng triển khai cùng chi phí lưu dữ liệu. Một lựa chọn có chi phí chấp nhận được ở demo chưa chắc phù hợp khi có nhiều tenant và hội thoại dài.

**Chi phí mô hình:** chuyển sang NoSQL không làm prompt ngắn đi. `maxMessages` giới hạn **số Message** chứ không phải token; tài liệu RAG, system prompt và message dài có thể vẫn vượt context window. Theo dõi token, độ trễ và chất lượng câu trả lời độc lập với hiệu năng repository.

**Khả năng mở rộng:** nếu cần bộ nhớ dài hạn theo ngữ nghĩa, kết hợp một Vector Store và chiến lược truy xuất có phân quyền, thời hạn hiệu lực và nguồn dữ kiện rõ ràng. Không gửi lại toàn bộ lịch sử chỉ vì backend có thể giữ nhiều document.

## 12. Bài tập thực hành và câu hỏi kiểm tra

### Bài tập A — So sánh nguồn phát hành

Hãy lập bảng cho MongoDB và Cosmos DB gồm: tên Maven artifact, groupId, đơn vị bảo trì, loại dịch vụ dữ liệu, khả năng cấu hình tự động, yêu cầu phiên bản và nguồn tài liệu. Giải thích tại sao **cả hai đều có thể được auto-configure** nhưng chỉ một cái là repository tích hợp trong Spring AI 2.x.

### Bài tập B — Kiểm tra hợp đồng dữ liệu

Trên một trong hai backend, lưu hai message cho conversation A và một message cho conversation B. Khởi động lại ứng dụng rồi kiểm tra:

1. A còn đúng message đã lưu theo thứ tự.
2. B không trả về message của A.
3. Khi `saveAll(A, List.of(newMessage))`, các message cũ của A bị thay thế.
4. Khi xóa A, truy vấn A không trả về các message đã xóa.
5. Một người dùng không được cấp quyền cho B bị từ chối **trước** khi repository được gọi.

### Bài tập C — Thêm luồng ChatClient

Gắn repository đã chọn vào `MessageWindowChatMemory`, đặt `maxMessages(12)` rồi cấu hình `MessageChatMemoryAdvisor` với ChatClient. Tạo cuộc trò chuyện tối thiểu hai lượt dùng cùng conversation ID và kiểm tra lịch sử. Đổi ID để bảo đảm phiên mới không nhận lịch sử của phiên trước.

### Câu hỏi tự kiểm tra

- Vì sao một thư viện ngoài Spring AI vẫn có thể triển khai `ChatMemoryRepository`?
- Từ phiên bản nào các module Cosmos DB được chuyển khỏi Spring AI, và hệ quả với dependency là gì?
- Maven groupId của extension Cosmos DB hiện hành khác gì so với các starter MongoDB/Cassandra/Neo4j?
- Nếu muốn dùng Azure Cosmos DB để truy xuất embedding, module Chat Memory có đủ không?
- Vì sao phải kiểm tra tool call và metadata sau khi đọc lại lịch sử?
- Partition key `/conversationId` có thay thế kiểm tra quyền sở hữu hội thoại không?
- Khi nâng cấp lên Spring AI 2.1+, cần lưu ý thay đổi định hướng API nào?

## 13. Tổng kết

Repository **tích hợp** như MongoDB, Cassandra, Neo4j và Redis là các module chat memory do dự án Spring AI phát hành; **CosmosDBChatMemoryRepository** ở Spring AI 2.x được phân phối dưới dạng **extension của Azure Cosmos DB team**. Cả hai nhóm đều có thể triển khai `ChatMemoryRepository` và được sử dụng qua cùng `ChatMemory`/Advisor trong phạm vi phiên bản tương thích.

Khác biệt cần kiểm tra là **nguồn duy trì, Maven coordinates, auto-configuration, ma trận phiên bản, vận hành và khả năng lưu chính xác các loại Message**. Lưu bền vững không tự thay thế phân quyền, quản lý cửa sổ ngữ cảnh, lưu transcript đầy đủ hoặc bộ nhớ ngữ nghĩa bằng Vector Store. Với dự án mới trên Spring AI 2.1+, cần cân nhắc lộ trình chuyển từ Chat Memory truyền thống sang **Session Memory**.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): các repository tích hợp và trạng thái API từ 2.1.0.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): việc chuyển các module Azure Cosmos DB ra dự án độc lập.
- [Spring AI Azure Cosmos DB — Overview](https://azurecosmosdb.github.io/spring-ai/docs/index.html): nhóm duy trì, các module và yêu cầu phiên bản.
- [Spring AI Azure Cosmos DB — Chat Memory](https://azurecosmosdb.github.io/spring-ai/docs/chat-memory.html): repository và ví dụ cấu hình thủ công.
- [Spring AI Azure Cosmos DB — Chat Memory Auto-Configuration](https://azurecosmosdb.github.io/spring-ai/docs/chat-memory-autoconfigure.html): Maven dependency, thuộc tính cấu hình và cách xác thực.

