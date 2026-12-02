# Chọn starter mô hình và tách cấu hình nhà cung cấp khỏi cấu hình bộ nhớ

Khi xây dựng ứng dụng hội thoại bằng Spring AI, chúng ta cần giải quyết hai bài toán khác nhau: **gọi mô hình AI** và **duy trì ngữ cảnh hội thoại**. Starter của nhà cung cấp giúp Spring Boot kết nối với mô hình; còn **ChatMemory**, **ChatMemoryRepository** và các **Advisor** giúp ứng dụng lấy lại, đưa vào prompt và lưu các thông điệp có liên quan đến cuộc hội thoại. Hai phần này cần được thiết kế và cấu hình độc lập để có thể thay nhà cung cấp mà không phải viết lại chính sách bộ nhớ.

Bài học thuộc chương **Thiết lập** của module **SPRING_AI_MEMORY_ADVISORS**. Trọng tâm là lựa chọn đúng dependency, tổ chức cấu hình Spring Boot, nối bộ nhớ vào **ChatClient** và kiểm tra ranh giới giữa cấu hình mô hình với cấu hình lưu trữ.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Chọn một starter mô hình Spring AI phù hợp với môi trường phát triển hoặc triển khai.
2. Phân biệt **ChatModel**, **ChatClient**, **ChatMemory**, **ChatMemoryRepository** và **MessageChatMemoryAdvisor**.
3. Đặt khóa API, địa chỉ máy chủ và tên mô hình trong cấu hình riêng của nhà cung cấp; đặt giới hạn thông điệp và lựa chọn nơi lưu trong cấu hình bộ nhớ.
4. Xây dựng một ứng dụng hội thoại nhỏ có bộ nhớ theo **conversation ID**.
5. Chuyển từ bộ nhớ trong RAM sang repository bền vững mà không phải thay logic gọi mô hình.
6. Phát hiện các lỗi cấu hình thường gặp và hiểu tác động tới riêng tư, chi phí và tính nhất quán.

Để theo dõi bài, bạn nên biết Maven, Spring Boot, cấu hình YAML, Dependency Injection và cách tạo REST endpoint.

## 2. Hai lớp trách nhiệm: mô hình và bộ nhớ

Một yêu cầu hội thoại có thể đi qua chuỗi xử lý sau:

~~~mermaid
flowchart LR
    U["Người dùng gửi message + conversationId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"Đọc / ghi thông điệp"| M["ChatMemory"]
    M <-->|"Lưu / truy vấn"| R["ChatMemoryRepository"]
    A --> P["Prompt đã có ngữ cảnh"]
    P --> L["ChatModel"]
    L --> V["API hoặc máy chủ mô hình"]
    V --> L
    L --> A
    A --> C
    C --> U
~~~

| Thành phần | Trách nhiệm | Có nên phụ thuộc trực tiếp vào nhà cung cấp AI? |
|---|---|---|
| **Model starter** | Đưa thư viện, cấu hình tự động và tích hợp cần thiết để gọi một nhà cung cấp mô hình vào ứng dụng | Có, vì mỗi nhà cung cấp có API và thông số riêng |
| **ChatModel** | Giao diện thực hiện lời gọi mô hình chat | Mã ứng dụng thường chỉ phụ thuộc vào giao diện |
| **ChatClient** | API mức cao để tạo prompt, gọi mô hình và thêm Advisor | Không cần biết chi tiết API HTTP của nhà cung cấp |
| **ChatMemory** | Điều phối việc thêm, lấy và giới hạn thông điệp hội thoại | Không |
| **ChatMemoryRepository** | Đọc/ghi các thông điệp theo định danh hội thoại trong RAM hoặc kho dữ liệu | Không |
| **MessageChatMemoryAdvisor** | Nối ChatMemory với luồng xử lý của ChatClient | Không |

**Phân biệt quan trọng:** starter mô hình không tự biến mọi yêu cầu API thành một cuộc hội thoại có nhớ. Bạn cần nối Advisor hoặc tự quản lý lịch sử. Ngược lại, repository chỉ lưu dữ liệu; bản thân nó không tự đưa các thông điệp cũ vào yêu cầu gửi tới mô hình.

ChatMemory cũng không đồng nghĩa với bộ nhớ ngữ nghĩa. **MessageWindowChatMemory** làm việc trên lịch sử thông điệp theo conversation ID và chính sách cửa sổ. **Vector Store** thường dùng để truy xuất tài liệu hoặc thông tin liên quan theo ngữ nghĩa. Hai kỹ thuật có thể phối hợp, nhưng giải quyết các nhu cầu khác nhau.

## 3. Chọn starter mô hình

Lựa chọn bắt đầu từ nơi mô hình thực thi, cách xác thực, yêu cầu mạng và vận hành:

| Lựa chọn | Maven artifact | Khi phù hợp | Thông số cần quản lý |
|---|---|---|---|
| **OpenAI** | **spring-ai-starter-model-openai** | Ứng dụng gọi mô hình qua API được quản lý | Khóa API, tên mô hình, giới hạn truy cập và chi phí |
| **Ollama** | **spring-ai-starter-model-ollama** | Phát triển với mô hình chạy tại máy hoặc máy chủ do nhóm quản lý | Base URL, tên mô hình đã tải, tài nguyên và khả năng phục vụ |
| **Anthropic** | **spring-ai-starter-model-anthropic** | Hệ thống chọn mô hình Anthropic qua API | Khóa API, tên mô hình và chính sách nhà cung cấp |

Tên artifact và các thuộc tính hỗ trợ có thể thay đổi giữa những phiên bản Spring AI. Hãy dùng **Spring AI BOM** tương thích với phiên bản Spring Boot của dự án và đối chiếu tài liệu của chính phiên bản đó trước khi nâng cấp. Các ví dụ tiếp theo minh họa kiểu API Spring AI 1.x.

Với ứng dụng học tập, **chọn một model starter trên runtime classpath** giúp việc tự cấu hình ChatModel và tiêm dependency rõ ràng. Nếu cần đồng thời nhiều mô hình, hãy quyết định cách đặt tên bean, chọn bằng **@Qualifier** hoặc xây dựng **ChatClient** riêng cho từng ChatModel; không nên giả định rằng Spring sẽ tự biết chọn bean nào.

### 3.1. Maven cho OpenAI

Ví dụ dự án đã dùng Spring Boot và đã khai báo property **spring-ai.version** với phiên bản Spring AI tương thích:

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
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

**Spring AI BOM** quản lý các phiên bản dependency thuộc Spring AI; bạn không cần khai báo version rời rạc trên từng starter. Phiên bản BOM cần được chọn cùng hệ phiên bản Spring Boot đang dùng.

### 3.2. Thay starter khi chạy Ollama

Nếu muốn chạy mô hình trên máy cục bộ, thay dependency mô hình ở ví dụ trên bằng:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
~~~

Bạn vẫn cần cài đặt/chạy dịch vụ Ollama và tải mô hình tương ứng. Chẳng hạn, nếu chọn **llama3.2**, cần bảo đảm máy chủ Ollama đã có mô hình này trước khi gửi yêu cầu. Đổi Spring profile chỉ đổi các giá trị cấu hình; **không tự thêm hoặc gỡ Maven dependency**.

## 4. Tổ chức cấu hình để mỗi phần có ranh giới rõ ràng

Một cách tổ chức đơn giản gồm:

~~~text
src/main/resources/
├── application.yml
├── application-openai.yml
└── application-ollama.yml
~~~

Trong dự án thực tế, hai file profile của nhà cung cấp chỉ được kích hoạt khi starter tương ứng hiện diện và mô hình đó được chọn. Không bắt buộc đóng gói cả hai starter trong cùng một bản triển khai.

### 4.1. Cấu hình chung chỉ mô tả chính sách bộ nhớ

**application.yml**:

~~~yaml
app:
  ai:
    memory:
      max-messages: ${CHAT_MEMORY_MAX_MESSAGES:20}
~~~

Prefix **app.ai.memory** do ứng dụng tự định nghĩa và sẽ được ánh xạ vào một **@ConfigurationProperties** ở phần sau. Đây **không phải** thuộc tính bộ nhớ mặc định do Spring AI tự hiểu. Giá trị **max-messages** điều khiển số thông điệp trong cửa sổ bộ nhớ, chứ không bảo đảm prompt nằm dưới một số token cố định.

### 4.2. Cấu hình chỉ dành cho OpenAI

**application-openai.yml**:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

Khi dùng starter OpenAI, các property thuộc prefix **spring.ai.openai** là cấu hình tích hợp nhà cung cấp. Cần cấp **OPENAI_API_KEY** và **OPENAI_CHAT_MODEL** qua môi trường triển khai. Không đưa khóa API thật vào repository.

### 4.3. Cấu hình chỉ dành cho Ollama

**application-ollama.yml**:

~~~yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
~~~

Tên mô hình Ollama phải khớp với mô hình có sẵn trên máy chủ. Base URL thuộc cấu hình nhà cung cấp, không thuộc ChatMemoryRepository.

### 4.4. Vì sao nên tách như vậy?

Giả sử nhóm đang dùng OpenAI và muốn chuyển sang Ollama. Khi các phần được tách riêng, bạn thay starter, profile và cấu hình vận hành mô hình. **MemoryConfiguration**, cách truyền conversation ID và logic lưu lịch sử vẫn giữ được giao diện làm việc. Ngược lại, khi chuyển từ lưu RAM sang PostgreSQL, bạn thay repository và cấu hình cơ sở dữ liệu mà không cần đổi khóa API hay cách gọi ChatModel.

Nguyên tắc này cũng giúp quản lý quyền truy cập: khóa API của nhà cung cấp AI và thông tin xác thực kho dữ liệu hội thoại có thể thuộc những secret khác nhau, với quyền và quy trình xoay vòng độc lập.

## 5. Cài bộ nhớ cửa sổ trong RAM để thử nghiệm

Đầu tiên, dùng **InMemoryChatMemoryRepository** nhằm kiểm chứng luồng gửi yêu cầu và truy xuất lịch sử. Repository này giữ dữ liệu trong tiến trình ứng dụng; khởi động lại ứng dụng sẽ làm mất lịch sử.

### 5.1. Ánh xạ cấu hình bộ nhớ

Tạo **MemoryProperties.java**:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.ai.memory")
public record MemoryProperties(int maxMessages) {

    public MemoryProperties {
        if (maxMessages <= 0) {
            throw new IllegalArgumentException(
                "app.ai.memory.max-messages must be positive"
            );
        }
    }
}
~~~

Một kiểu dữ liệu chuyên cho bộ nhớ sẽ tránh việc những class khác phải đọc trực tiếp property của OpenAI hoặc Ollama khi chúng chỉ cần biết chính sách lưu thông điệp.

### 5.2. Khai báo repository và ChatMemory

Tạo **MemoryConfiguration.java**:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(MemoryProperties.class)
public class MemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(
            ChatMemoryRepository repository,
            MemoryProperties properties) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(properties.maxMessages())
                .build();
    }
}
~~~

Ở đây:

- **ChatMemoryRepository** cung cấp thao tác lưu/đọc thông điệp theo conversation ID.
- **MessageWindowChatMemory** thực hiện chính sách cửa sổ thông điệp.
- **MemoryProperties** cung cấp giới hạn riêng của ứng dụng.

Đặt repository sau một interface giúp thay cách lưu mà không sửa các nơi sử dụng ChatMemory. Nếu có sẵn một repository do starter tự cấu hình, tránh khai báo thêm bean cùng loại một cách vô ý.

### 5.3. Kết nối ChatMemory vào ChatClient qua Advisor

Tạo **ChatClientConfiguration.java**:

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

**ChatModel** được cung cấp bởi starter nhà cung cấp đã chọn. **MessageChatMemoryAdvisor** sử dụng cùng đối tượng ChatMemory do ứng dụng định nghĩa. Vì vậy code này không cần tham chiếu API key, URL hay model ID.

Nếu ứng dụng định nghĩa nhiều **ChatModel**, tham số **ChatModel chatModel** có thể trở nên mơ hồ khi tiêm dependency. Khi đó phải chọn bean cụ thể hoặc cấu hình từng ChatClient; đây là quyết định về chọn mô hình, không phải về chính sách bộ nhớ.

### 5.4. REST endpoint truyền conversation ID tường minh

Tạo **ConversationController.java**:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/ai")
public class ConversationController {

    private final ChatClient chatClient;

    public ConversationController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @PostMapping("/chat")
    public ChatReply chat(@RequestBody ChatRequest request) {
        String answer = chatClient.prompt()
                .user(request.message())
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID,
                        request.conversationId()
                ))
                .call()
                .content();

        return new ChatReply(answer);
    }

    public record ChatRequest(String conversationId, String message) {}

    public record ChatReply(String answer) {}
}
~~~

Trong ví dụ học tập này, client gửi **conversationId** để dễ quan sát hoạt động. **Ở hệ thống thật, không tin tưởng một conversation ID tùy ý do người dùng gửi**: phải xác thực người dùng, kiểm tra họ có quyền với cuộc hội thoại và ràng buộc ID với user/tenant trước khi cho đọc hoặc ghi bộ nhớ. Không để hai tài khoản sử dụng chung ID rồi nhìn thấy ngữ cảnh của nhau.

## 6. Kiểm tra hội thoại có nhớ

Khởi chạy ứng dụng với model starter và profile tương ứng; ví dụ với OpenAI:

~~~bash
export OPENAI_API_KEY="gia-tri-tu-secret-manager"
export OPENAI_CHAT_MODEL="ten-model-dang-duoc-cap-quyen"
./mvnw spring-boot:run -Dspring-boot.run.profiles=openai
~~~

Đoạn trên minh họa shell kiểu Unix. Trên PowerShell, cấp biến môi trường theo cú pháp PowerShell hoặc cấu hình trong môi trường chạy của IDE. Các giá trị trong dấu nháy là chỗ để thay bằng secret/model thật, không phải giá trị có thể dùng nguyên xi.

Gửi thông điệp đầu tiên:

~~~bash
curl -X POST http://localhost:8080/api/ai/chat \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"demo-java-01","message":"Tôi đang học Java và Spring AI."}'
~~~

Gửi tiếp với **cùng conversation ID**:

~~~bash
curl -X POST http://localhost:8080/api/ai/chat \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"demo-java-01","message":"Tôi vừa nói đang học gì?"}'
~~~

Nếu Advisor được nối đúng và lịch sử chưa bị giới hạn loại bỏ, phản hồi thứ hai có thể sử dụng thông tin từ thông điệp đầu. Hãy thử câu hỏi tương tự với ID **demo-java-02**: lịch sử của cuộc hội thoại mới phải được tách biệt. Vì mô hình có tính xác suất, không nên chỉ dựa vào câu chữ phản hồi để chứng minh thao tác lưu; có thể kiểm tra repository hoặc viết kiểm thử tích hợp quan sát các thông điệp theo ID.

Thử giảm **CHAT_MEMORY_MAX_MESSAGES** rồi trao đổi đủ nhiều lượt. Khi cửa sổ vượt giới hạn, những thông điệp cũ có thể bị loại khỏi ngữ cảnh hoạt động. Đó là tác động của chính sách cửa sổ, không phải lỗi của starter mô hình.

## 7. Thay bộ nhớ RAM bằng repository bền vững

Trong hệ thống nhiều instance hoặc cần giữ hội thoại sau khi restart, lưu RAM thường không đủ. Có thể dùng **JDBC ChatMemoryRepository** nếu phiên bản Spring AI và hệ cơ sở dữ liệu của dự án hỗ trợ.

### 7.1. Dependency bổ sung

Ví dụ với PostgreSQL và dependency do Spring AI BOM quản lý:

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

JDBC repository starter cung cấp tích hợp bộ nhớ với cơ sở dữ liệu. Cần có datasource hoạt động, driver tương ứng và bảng lưu dữ liệu theo schema của phiên bản Spring AI đang dùng.

### 7.2. Cấu hình hạ tầng lưu trữ

Ví dụ cấu hình cho môi trường phát triển có schema đã được tạo:

~~~yaml
spring:
  datasource:
    url: ${CHAT_MEMORY_JDBC_URL}
    username: ${CHAT_MEMORY_JDBC_USERNAME}
    password: ${CHAT_MEMORY_JDBC_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never

app:
  ai:
    memory:
      max-messages: ${CHAT_MEMORY_MAX_MESSAGES:20}
~~~

Thuộc tính **initialize-schema** thuộc về cấu hình **JDBC memory repository**, không thuộc nhà cung cấp mô hình. Ở môi trường thử nghiệm có thể dùng tùy chọn khởi tạo schema theo hướng dẫn của phiên bản Spring AI; với môi trường production nên quản lý schema và migration một cách có kiểm soát. Giá trị **never** giả định bảng đã có sẵn.

### 7.3. Chỉnh đúng điểm ghép nối

Khi đã dùng repository bean do JDBC starter cấu hình, **bỏ phương thức @Bean chatMemoryRepository() trả về InMemoryChatMemoryRepository** ở phần 5.2. Giữ nguyên bean **ChatMemory** nhận **ChatMemoryRepository** làm tham số:

~~~java
@Bean
ChatMemory chatMemory(
        ChatMemoryRepository repository,
        MemoryProperties properties) {
    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(properties.maxMessages())
            .build();
}
~~~

**ChatClientConfiguration** và **ConversationController** không cần đổi vì vẫn chỉ làm việc với ChatMemory và conversation ID. Trước khi triển khai, kiểm tra rằng Spring Context có đúng repository bean được chọn và schema thực tế phù hợp. Nếu nhiều repository bean cùng tồn tại, cần phân định rõ bean nào được dùng.

### 7.4. Các khác biệt vận hành

| Tiêu chí | Repository trong RAM | Repository qua JDBC |
|---|---|---|
| Vòng đời thông điệp | Gắn với tiến trình | Có thể tồn tại sau khi ứng dụng khởi động lại |
| Nhiều instance | Mỗi tiến trình có lịch sử riêng | Có thể cùng truy cập một nguồn lưu |
| Phụ thuộc hạ tầng | Ít, thuận tiện để học | Cần DB, kết nối và schema |
| Vận hành | Khó bảo đảm lưu trữ lâu dài | Cần sao lưu, kiểm soát quyền, retention và migration |
| Trường hợp sử dụng | Demo, thử nghiệm cục bộ | Dịch vụ cần duy trì ngữ cảnh ổn định |

Dùng chung cơ sở dữ liệu không tự động giải quyết mọi vấn đề cạnh tranh: nếu có nhiều yêu cầu đồng thời vào cùng một cuộc hội thoại, cần xem xét thứ tự xử lý, đồng bộ và tính nhất quán theo yêu cầu nghiệp vụ.

## 8. Tách cấu hình nhưng vẫn kiểm soát chi phí và quyền riêng tư

Đặt mỗi nhóm property vào đúng chỗ giúp dễ bảo trì, nhưng thiết kế bộ nhớ còn đòi hỏi các quyết định ngoài chuyện kết nối thành công:

**Chi phí và độ dài ngữ cảnh.** Số lượng thông điệp chỉ là một thước đo gần đúng. Một thông điệp rất dài vẫn có thể làm prompt vượt giới hạn token. Giới hạn cửa sổ, quản lý kích thước đầu vào và theo dõi token/chi phí của nhà cung cấp là ba việc bổ sung cho nhau.

**Ranh giới dữ liệu.** Conversation ID cần được tạo và kiểm soát theo người dùng hoặc tenant. Các ứng dụng chứa dữ liệu nhạy cảm cần chính sách lưu trữ, xóa, mã hóa, phân quyền, lưu log và thời hạn giữ dữ liệu. Bộ nhớ không có nghĩa là được phép lưu mọi nội dung vô thời hạn.

**Tính nhất quán.** Repository dùng chung cho nhiều instance có thể tăng khả năng duy trì lịch sử, nhưng yêu cầu đồng thời, retry và lỗi mạng vẫn có thể ảnh hưởng đến thứ tự thông điệp. Hãy thiết kế cách xử lý theo mức độ quan trọng của ứng dụng.

**Giới hạn của bộ nhớ hội thoại.** ChatMemory hữu ích cho lịch sử gần; việc tìm lại một sự kiện cách đây hàng nghìn lượt thường cần chiến lược tóm tắt hoặc truy xuất ngữ nghĩa. Nếu thêm Vector Store, hãy quản lý phạm vi dữ liệu, danh tính người dùng và chính sách truy xuất riêng; không coi Vector Store như phương án thay thế tự động cho ChatMemoryRepository.

**Tính linh hoạt của nhà cung cấp.** Thay ChatModel có thể làm thay đổi giới hạn token, cách dùng công cụ và định dạng phản hồi. Dù bộ nhớ vẫn tồn tại, cần kiểm tra lại chất lượng prompt, khả năng tương thích của mô hình và ngân sách sau mỗi lần đổi nhà cung cấp.

## 9. Các lỗi thiết lập thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Không có bean **ChatModel** | Thiếu starter hoặc cấu hình tự động không hoạt động | Kiểm tra Maven dependency và cấu hình Spring Boot |
| Có nhiều bean **ChatModel**, ứng dụng không khởi động | Nhiều provider cùng có mặt và chưa chỉ định lựa chọn | Dùng một starter hoặc đặt tên/chọn bean cho mỗi ChatClient |
| Lời gọi mô hình lỗi xác thực | API key sai, thiếu hoặc không được cấp quyền | Xác nhận secret và tài khoản nhà cung cấp; không in secret ra log |
| Ollama không trả kết quả | Sai base URL, dịch vụ chưa chạy hoặc model chưa được tải | Kiểm tra máy chủ, địa chỉ và tên mô hình |
| Hội thoại không nhớ lượt trước | Thiếu Advisor, truyền sai/đổi conversation ID hoặc lịch sử đã ra khỏi cửa sổ | Kiểm tra bean ChatClient, ID và nội dung repository |
| Khởi động lại mất lịch sử | Đang dùng InMemoryChatMemoryRepository | Chuyển sang repository bền vững khi có yêu cầu lưu lâu dài |
| JDBC báo thiếu bảng | Chưa khởi tạo hoặc migration schema sai | Đối chiếu schema với phiên bản Spring AI và thiết lập initialize-schema |
| Ngữ cảnh lẫn giữa các tài khoản | Tái sử dụng conversation ID hoặc thiếu kiểm soát quyền | Ràng buộc ID với user/tenant, kiểm tra quyền ở lớp API |
| Prompt quá lớn dù đã giới hạn số thông điệp | Một hoặc nhiều thông điệp quá dài | Theo dõi token và thêm giới hạn đầu vào phù hợp |

## 10. Bài thực hành tự kiểm tra

**Bài 1 — Tách cấu hình.** Tạo ba file YAML như phần 4; đặt **max-messages** tại **app.ai.memory**, còn API key, model ID và base URL trong profile nhà cung cấp. Giải thích vì sao repository không cần biết **OPENAI_API_KEY**.

**Bài 2 — Xác minh cô lập hội thoại.** Gửi hai nhóm yêu cầu với conversation ID khác nhau. Xác minh nhóm A không lấy lịch sử của nhóm B. Sau đó đổi **CHAT_MEMORY_MAX_MESSAGES** và đánh giá thời điểm thông tin cũ không còn được sử dụng.

**Bài 3 — Thay cách lưu.** Chạy ứng dụng với RAM, rồi thay bằng JDBC repository. Đối chiếu hành vi trước/sau khi restart. Chứng minh **ConversationController** không cần thay đổi nhờ phụ thuộc vào interface bộ nhớ.

**Bài 4 — Bảo vệ người dùng.** Xác định các chỗ cần xác thực, kiểm tra quyền sở hữu conversation ID, giới hạn lưu trữ và xóa lịch sử theo yêu cầu. Giải thích vì sao kiểm tra bằng ID bất kỳ chỉ thích hợp cho bản demo.

### Câu hỏi ôn tập

1. Tại sao chỉ thêm model starter chưa bảo đảm ứng dụng nhớ được những lượt chat trước?
2. Advisor đóng vai trò gì giữa ChatClient và ChatMemory?
3. Property **app.ai.memory.max-messages** khác **spring.ai.openai.chat.options.model** ở điểm nào?
4. Vì sao thay repository từ RAM sang JDBC không nhất thiết phải sửa code endpoint?
5. Có phải tăng **max-messages** luôn an toàn với giới hạn token và chi phí? Vì sao?
6. Nếu hai người dùng biết cùng một conversation ID, ứng dụng cần áp dụng kiểm soát nào để tránh lộ lịch sử?

## 11. Ghi nhớ

Starter mô hình trả lời câu hỏi **ứng dụng gọi AI ở đâu và bằng cấu hình nào**. ChatMemory, ChatMemoryRepository và Advisor trả lời câu hỏi **ứng dụng lưu, truy xuất và đưa ngữ cảnh hội thoại vào lần gọi tiếp theo như thế nào**. Khi để hai nhóm cấu hình và trách nhiệm ở các lớp riêng, việc chuyển nhà cung cấp, đổi nơi lưu trữ, giới hạn cửa sổ ngữ cảnh và áp dụng chính sách riêng tư trở nên rõ ràng hơn.

Điểm cần kiểm chứng sau khi thiết lập là: **đúng một mô hình được chọn cho ChatClient**, Advisor thực sự sử dụng ChatMemory, mọi yêu cầu có conversation ID đúng phạm vi, repository đáp ứng yêu cầu bền vững và không có secret hay dữ liệu người dùng bị đặt sai ranh giới.
