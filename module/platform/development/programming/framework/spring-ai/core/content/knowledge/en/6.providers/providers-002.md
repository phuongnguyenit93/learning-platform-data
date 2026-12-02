# Kết nối dịch vụ OpenAI qua tích hợp Spring AI

Spring AI cho phép ứng dụng Spring Boot gọi các mô hình chat của OpenAI qua một integration chuyên biệt. Starter OpenAI cung cấp cấu hình tự động và implementation `ChatModel`; ứng dụng có thể sử dụng `ChatClient` để xây dựng prompt và nhận kết quả bằng API Java. Cách tích hợp này giúp mã nghiệp vụ tập trung vào tác vụ cần giải quyết, trong khi thông tin xác thực, model và kết nối được quản lý ở cấu hình triển khai.

Bài học tập trung vào OpenAI API trực tiếp. Azure OpenAI là dịch vụ và cách cấu hình riêng, thường dùng endpoint tài nguyên cùng deployment name; không nên lấy cấu hình của Azure thay cho cấu hình OpenAI thông thường.

## 1. Kiến trúc tích hợp

Một request từ ứng dụng đi qua các thành phần sau:

```mermaid
flowchart LR
    A[Spring Boot service] --> B[ChatClient]
    B --> C[ChatModel của Spring AI]
    C --> D[OpenAI integration]
    D --> E[OpenAI API]
    E --> F[Model được chọn]
    F --> E --> D --> C --> B --> A
```

- **Ứng dụng Spring Boot** kiểm tra quyền, chuẩn bị dữ liệu và quyết định cách sử dụng kết quả.
- **`ChatClient`** cung cấp API fluent để ghép system message, user message, prompt template, tùy chọn và cách lấy kết quả.
- **`ChatModel`** là abstraction gọi mô hình chat trong Spring AI.
- **OpenAI integration** chuyển đổi dữ liệu của Spring AI sang request mà OpenAI API hỗ trợ, gửi request với thông tin xác thực và chuyển response về kiểu Java.
- **OpenAI model** xử lý prompt và sinh đầu ra theo khả năng, giới hạn cùng tham số của model được chọn.

Spring AI không lưu trữ model OpenAI trong ứng dụng. Ứng dụng cần kết nối mạng đến API, có thông tin xác thực hợp lệ và được cấp quyền sử dụng model tương ứng.

## 2. Thêm dependency

Với Maven, quản lý phiên bản Spring AI qua BOM tương thích với phiên bản Spring Boot của dự án, sau đó thêm starter OpenAI:

```xml
<properties>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
</properties>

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
</dependencies>
```

`YOUR_COMPATIBLE_SPRING_AI_VERSION` là placeholder cần thay bằng phiên bản Spring AI đã chọn và tương thích với Spring Boot của dự án. Không nên trộn các phiên bản starter khác nhau hoặc tự đặt version riêng cho starter khi đã dùng BOM. Khi nâng cấp, kiểm tra ma trận tương thích và hướng dẫn migration của phiên bản đích.

Starter đưa các thư viện cần thiết và auto-configuration vào ứng dụng. Khi cấu hình hợp lệ, Spring Boot có thể tạo OpenAI `ChatModel` và `ChatClient.Builder` để inject vào bean.

## 3. Cấu hình API key và model

OpenAI API key là bí mật dùng để xác thực request. Đặt key trong biến môi trường hoặc secret manager của môi trường chạy. Ví dụ `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.2
```

Trong ví dụ:

- `spring.ai.openai.api-key` nhận giá trị từ biến môi trường `OPENAI_API_KEY`.
- `spring.ai.openai.chat.options.model` chọn model chat. `gpt-4o-mini` chỉ là giá trị ví dụ; hãy thay bằng model ID đang khả dụng cho project và tài khoản của bạn.
- `temperature` là tùy chọn điều khiển cách sinh nội dung. Khả năng và phạm vi hỗ trợ phụ thuộc model/API.

Nếu biến môi trường không được đặt, ứng dụng có thể không khởi động được hoặc không thực hiện được request tùy cách cấu hình và phiên bản. Nên kiểm tra cấu hình bắt buộc ngay khi triển khai thay vì đợi đến khi người dùng gọi chức năng AI.

Có thể khai báo biến môi trường trong shell trước khi chạy ứng dụng. Ví dụ PowerShell:

```powershell
$env:OPENAI_API_KEY = "<your-api-key>"
$env:OPENAI_CHAT_MODEL = "gpt-4o-mini"
```

Ví dụ Bash:

```bash
export OPENAI_API_KEY="<your-api-key>"
export OPENAI_CHAT_MODEL="gpt-4o-mini"
```

Thay placeholder bằng giá trị được cấp qua kênh quản lý bí mật. Không đưa key thật vào Git, file cấu hình mẫu, log, ảnh chụp màn hình hoặc mã JavaScript chạy trên trình duyệt. Nếu key bị lộ, cần thu hồi và tạo key mới theo quy trình của nhà cung cấp.

### Tùy chỉnh endpoint

Trong một số môi trường, ứng dụng có thể cần endpoint tương thích OpenAI do proxy hoặc gateway nội bộ cung cấp. Spring AI có thuộc tính cấu hình base URL cho integration OpenAI; chỉ thay endpoint khi gateway đó hỗ trợ giao thức và đường dẫn mà starter đang sử dụng. Endpoint tùy chỉnh không làm thay đổi yêu cầu về xác thực, quyền truy cập hoặc chính sách dữ liệu. Không dùng thuộc tính endpoint của OpenAI để cấu hình Azure OpenAI; Azure có starter và cấu trúc cấu hình riêng.

## 4. Tạo ChatClient và gọi model

Khi starter đã cấu hình, có thể tạo một bean `ChatClient` từ builder do Spring AI cung cấp:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OpenAiConfiguration {

    @Bean
    ChatClient openAiChatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Builder được auto-configure dựa trên `ChatModel` đang có trong application context. Nếu ứng dụng chỉ có một cấu hình chat mặc định, bean trên có thể được inject vào service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
class ProductDescriptionService {

    private final ChatClient chatClient;

    ProductDescriptionService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String describe(String productName, String productFacts) {
        return chatClient.prompt()
                .system("Bạn viết mô tả sản phẩm rõ ràng, chỉ sử dụng dữ kiện được cung cấp.")
                .user(user -> user.text("Viết mô tả cho sản phẩm {name}. Dữ kiện: {facts}")
                        .param("name", productName)
                        .param("facts", productFacts))
                .call()
                .content();
    }
}
```

Ví dụ dùng template trong user message để tách mẫu câu khỏi dữ liệu sản phẩm. Dữ liệu đầu vào vẫn cần được kiểm tra và chỉ đưa vào prompt những trường được phép chia sẻ với provider. Nội dung trả về là văn bản do model sinh; service phải kiểm tra kết quả trước khi lưu hoặc hiển thị theo yêu cầu nghiệp vụ.

### Gọi ChatModel trực tiếp

Khi cần kiểm soát `Prompt`, `ChatOptions` hoặc đọc metadata chi tiết, có thể inject `ChatModel`:

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
class OpenAiDirectService {

    private final ChatModel chatModel;

    OpenAiDirectService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    ChatResponse ask(String question) {
        Prompt prompt = new Prompt(new UserMessage(question));
        return chatModel.call(prompt);
    }
}
```

`ChatClient` thường thuận tiện cho luồng ứng dụng. `ChatModel` trực tiếp phù hợp khi cần thao tác ở mức abstraction thấp hơn. Cả hai đều dùng integration đã được cấu hình trong Spring context.

## 5. Chọn model và tùy chọn theo tác vụ

Không nên chọn model chỉ dựa vào tên hoặc giá. Trước khi đưa vào sử dụng, hãy kiểm tra:

- Model ID có khả dụng trong project/tài khoản và API endpoint đang gọi không.
- Model có hỗ trợ tác vụ cần thiết như chat, streaming, tool calling, structured output hoặc đầu vào đa phương thức không.
- Context window, giới hạn đầu ra và quota có đủ cho kích thước prompt dự kiến không.
- Chất lượng trên ngôn ngữ và dữ liệu thực tế của ứng dụng có đạt yêu cầu không.
- Chi phí token đầu vào/đầu ra, độ trễ và giới hạn tốc độ có phù hợp với ngân sách không.
- Chính sách lưu trữ, xử lý dữ liệu và vùng dịch vụ có phù hợp với yêu cầu của tổ chức không.

Các tùy chọn chat như temperature và giới hạn token có thể đặt mặc định trong YAML hoặc ghi đè theo từng request nếu API và model hỗ trợ. Nên bắt đầu với cấu hình nhỏ, đo chất lượng trên tập dữ liệu đại diện rồi điều chỉnh từng tham số. Thay đổi tham số có thể ảnh hưởng độ đa dạng, độ dài, chi phí và khả năng đáp ứng định dạng.

## 6. Streaming và structured output

### Streaming

Khi giao diện cần hiển thị câu trả lời dần, `ChatClient` có thể dùng streaming:

```java
Flux<String> responseStream = chatClient.prompt()
        .user(question)
        .stream()
        .content();
```

`Flux` là kiểu của Project Reactor. Tầng web có thể chuyển các phần nội dung thành Server-Sent Events hoặc cơ chế streaming phù hợp. Cần xử lý lỗi giữa luồng, hủy subscription khi client ngắt kết nối và giới hạn thời gian/độ dài. Không xem một chunk chưa hoàn tất là kết quả đã được xác thực.

### Structured output

Nếu ứng dụng cần dữ liệu có cấu trúc, có thể yêu cầu chuyển kết quả thành DTO:

```java
record ProductSummary(String title, String shortDescription, String category) {}

ProductSummary summary = chatClient.prompt()
        .user("Tóm tắt sản phẩm sau: " + productFacts)
        .call()
        .entity(ProductSummary.class);
```

Ví dụ minh họa cách sử dụng `entity()`; kết quả chuyển đổi vẫn cần được xác thực. Kiểm tra các trường bắt buộc, độ dài, giá trị hợp lệ và dữ kiện. Structured output hỗ trợ định dạng, không chứng minh nội dung là đúng hoặc an toàn để thực hiện hành động.

## 7. Xử lý lỗi khi gọi OpenAI API

Lỗi có thể phát sinh khi cấu hình, truyền tải, giới hạn sử dụng hoặc sinh nội dung. Cần phân loại để phản hồi phù hợp:

| Nhóm lỗi | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Xác thực/quyền | API key thiếu, sai, bị thu hồi hoặc không có quyền | Kiểm tra secret và quyền của project; không retry lặp lại key sai |
| Model không hợp lệ | Model ID không tồn tại hoặc không được cấp quyền | Đối chiếu model ID và quyền truy cập trong tài khoản |
| Rate limit/quota | Gửi quá nhiều request hoặc vượt quota/ngân sách | Giảm tốc độ, xếp hàng, backoff có jitter và giới hạn retry; kiểm tra quota/billing |
| Timeout/mạng | Kết nối không ổn định hoặc provider phản hồi chậm | Đặt timeout phù hợp, retry có giới hạn nếu request có thể lặp an toàn |
| Provider 5xx | Dịch vụ gặp sự cố tạm thời | Backoff, circuit breaker hoặc fallback đã được kiểm thử |
| Đầu ra không đạt yêu cầu | Nội dung rỗng, không parse được hoặc sai quy tắc | Kiểm tra response, thử lại có giới hạn hoặc yêu cầu bổ sung thông tin |

Không retry vô điều kiện mọi lỗi. Retry một request sinh nội dung có thể tạo kết quả khác và phát sinh thêm chi phí. Với tool callback có tác động như tạo đơn hoặc gửi thông báo, cần kiểm soát idempotency và trạng thái thực thi trước khi thử lại.

Khi trả lỗi ra API của ứng dụng, hãy chuyển thông báo an toàn và dễ hiểu. Không trả stack trace, API key, request header hoặc thông tin nhạy cảm từ provider cho người dùng cuối. Log nội bộ nên có correlation ID và thông tin lỗi đã được khử nhạy cảm.

## 8. Bảo mật và quản lý dữ liệu

Khi tích hợp OpenAI, cần kiểm soát cả credential lẫn nội dung gửi đi:

1. Lưu API key trong secret manager hoặc biến môi trường được bảo vệ; cấp quyền tối thiểu và luân chuyển key theo chính sách.
2. Chỉ gọi OpenAI từ backend được bảo vệ. Không nhúng API key vào ứng dụng web/mobile phân phối cho người dùng.
3. Chỉ gửi dữ liệu cần thiết cho tác vụ; loại bỏ credential, dữ liệu cá nhân hoặc thông tin nội bộ không cần thiết.
4. Đặt timeout, giới hạn kích thước prompt và giới hạn tốc độ ở tầng ứng dụng để kiểm soát chi phí và khả năng bị lạm dụng.
5. Coi response là dữ liệu không đáng tin cậy; escape khi hiển thị, xác thực trước khi ghi vào hệ thống hoặc thực thi tool.
6. Không log nguyên văn prompt/response nếu chưa có cơ sở pháp lý và chính sách lưu trữ phù hợp.

Việc gửi dữ liệu đến provider phải tuân theo chính sách dữ liệu và hợp đồng áp dụng cho tổ chức. Không suy luận rằng mọi dữ liệu được gửi đến API đều có cùng cách lưu trữ hoặc xử lý; hãy kiểm tra điều khoản và cấu hình tài khoản đang dùng.

## 9. Kiểm thử và quan sát

### Kiểm thử

Unit test cho service nên dùng mock/fake `ChatModel` hoặc lớp phụ thuộc thích hợp để xác minh cách ứng dụng xử lý response, nội dung rỗng và exception. Không cần gọi API thật trong mỗi lần chạy unit test vì điều đó làm test phụ thuộc mạng, credential, quota và đầu ra không tất định.

Integration test có thể gọi OpenAI thật trong một pipeline hoặc môi trường kiểm thử được kiểm soát. Nên dùng model/credential dành riêng cho test, giới hạn số request và chi phí, đồng thời kiểm tra cấu trúc, ràng buộc hoặc ngưỡng chất lượng thay vì đòi chuỗi trả lời giống hệt.

### Quan sát

Theo dõi provider, model, thời gian phản hồi, trạng thái, số lần retry và token usage khi response cung cấp. Kết hợp correlation ID của request nghiệp vụ để truy vết. Không ghi API key hoặc toàn bộ dữ liệu prompt vào log thông thường.

## 10. Checklist triển khai

- [ ] Phiên bản Spring AI tương thích với Spring Boot và starter OpenAI đã được quản lý qua BOM.
- [ ] API key được cấp qua secret hoặc biến môi trường.
- [ ] Model ID được kiểm tra với tài khoản và endpoint thực tế.
- [ ] ChatClient hoặc ChatModel được inject đúng bean.
- [ ] Timeout, rate limit, retry và giới hạn chi phí đã được xác định.
- [ ] Đầu ra được kiểm tra trước khi sử dụng trong nghiệp vụ.
- [ ] Unit test không phụ thuộc API thật; integration test được giới hạn ngân sách.
- [ ] Log và tracing không làm lộ key hoặc dữ liệu nhạy cảm.

## 11. Tự kiểm tra

1. Starter nào cung cấp tích hợp OpenAI cho Spring AI và vai trò của BOM là gì?
2. Vì sao API key cần được cấp qua biến môi trường hoặc secret manager?
3. `ChatClient` và `ChatModel` có vai trò khác nhau như thế nào khi gọi OpenAI?
4. Trường `spring.ai.openai.chat.options.model` dùng để làm gì?
5. Vì sao cấu hình OpenAI API trực tiếp không thể dùng nguyên trạng cho Azure OpenAI?
6. Khi nhận lỗi rate limit hoặc timeout, ứng dụng cần cân nhắc điều gì trước khi retry?
7. Vì sao structured output vẫn cần được xác thực ở tầng nghiệp vụ?

Khi tích hợp thành công, ứng dụng Spring Boot có thể gọi OpenAI qua abstraction của Spring AI, quản lý model và credential bằng cấu hình, đồng thời kiểm soát lỗi, dữ liệu, chi phí và chất lượng kết quả trong suốt vòng đời vận hành.
