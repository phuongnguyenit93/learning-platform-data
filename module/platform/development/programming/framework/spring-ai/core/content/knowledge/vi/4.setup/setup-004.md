# Cấu trúc dự án tối thiểu cho ứng dụng Spring AI

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Tổ chức một dự án Spring Boot nhỏ có tích hợp Spring AI theo các lớp API, service và cấu hình.
- Chọn dependency Spring AI tương ứng với provider và quản lý phiên bản bằng BOM.
- Cấu hình API key và model bên ngoài source code.
- Tạo `ChatClient`, gọi mô hình từ service và công bố một endpoint đơn giản.
- Chạy thử ứng dụng, kiểm thử phần nghiệp vụ và nhận biết những phần cần bổ sung trước khi triển khai.

## Phạm vi của ứng dụng mẫu

Ứng dụng trong bài là một Spring Boot REST API nhỏ nhận câu hỏi từ client, gửi câu hỏi đến chat model qua Spring AI và trả về câu trả lời. Ví dụ dùng một provider OpenAI để minh họa dependency và cấu hình; có thể thay bằng provider khác nếu starter, model và phiên bản Spring AI tương ứng hỗ trợ.

Spring AI cung cấp các API nền tảng như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`. Trong cấu trúc tối thiểu này, service dùng `ChatClient` để giữ phần gọi mô hình tập trung. Khi cần kiểm soát trực tiếp prompt hoặc metadata phản hồi, service có thể sử dụng `ChatModel` và các kiểu dữ liệu liên quan.

Ứng dụng mẫu không tự lưu lịch sử hội thoại, không truy xuất tài liệu nội bộ và không thực thi tool. Mỗi request chỉ gửi câu hỏi hiện tại. Những khả năng đó cần thêm thành phần lưu trữ, retrieval hoặc callback và quy tắc nghiệp vụ tương ứng.

## Cấu trúc thư mục đề xuất

```text
spring-ai-demo/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/springai/
    │   │       ├── SpringAiApplication.java
    │   │       ├── config/
    │   │       │   └── AiConfiguration.java
    │   │       ├── api/
    │   │       │   ├── AiChatController.java
    │   │       │   ├── AskRequest.java
    │   │       │   └── AskResponse.java
    │   │       └── service/
    │   │           └── AiChatService.java
    │   └── resources/
    │       └── application.yml
    └── test/
        └── java/
            └── com/example/springai/
                ├── api/
                │   └── AiChatControllerTest.java
                └── service/
                    └── AiChatServiceTest.java
```

Ý nghĩa của các phần:

| Thành phần | Trách nhiệm |
|---|---|
| `SpringAiApplication` | Điểm khởi động Spring Boot và component scan. |
| `config/AiConfiguration` | Tạo bean `ChatClient` từ builder được Spring AI tự cấu hình. |
| `api/` | Nhận HTTP request, kiểm tra dữ liệu và định dạng response. |
| `service/` | Chứa nghiệp vụ gọi mô hình và xử lý kết quả AI. |
| `application.yml` | Cấu hình ứng dụng và tham chiếu thông tin xác thực từ môi trường. |
| `test/` | Kiểm thử API và nghiệp vụ mà không phụ thuộc vào lời gọi provider thật trong mọi lần chạy. |

Với dự án nhỏ, có thể bắt đầu bằng các package trên. Khi ứng dụng lớn hơn, hãy tách thêm `domain`, `repository`, `client`, `exception` hoặc `observability` khi có trách nhiệm cụ thể cần quản lý.

## Khởi tạo dự án và dependency

Có thể tạo dự án từ Spring Initializr với Java, Maven, Spring Boot và Spring Web. Sau đó thêm starter Spring AI cho provider cần dùng. Ví dụ Maven dưới đây dùng BOM của Spring AI và starter OpenAI.

```xml
<modelVersion>4.0.0</modelVersion>

<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.x.y</version>
    <relativePath/>
</parent>

<groupId>com.example</groupId>
<artifactId>spring-ai-demo</artifactId>
<version>0.0.1-SNAPSHOT</version>

<properties>
    <java.version>17</java.version>
    <spring-ai.version>1.x.y</spring-ai.version>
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
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

`3.x.y` và `1.x.y` là chỗ giữ chỗ cho phiên bản cụ thể, không phải số phiên bản có thể dùng trực tiếp. Chọn một bản Spring Boot và Spring AI tương thích theo bảng tương thích và tài liệu của release đang triển khai. Không trộn các phiên bản Spring AI khác nhau trong cùng ứng dụng; để BOM quản lý phiên bản các module Spring AI.

Tên starter có thể khác giữa các thế hệ Spring AI. Với release dùng starter theo tên `spring-ai-starter-model-*`, hãy dùng đúng artifact được công bố cho provider đã chọn. Nếu dự án đang ở một release cũ hơn, tra tài liệu migration thay vì tự đổi tên dependency theo ví dụ của release mới.

Nếu dùng Gradle, nguyên tắc vẫn giống nhau: import Spring AI BOM bằng dependency platform và thêm starter tương ứng vào `implementation`. Không cần khai báo riêng phiên bản cho từng module Spring AI khi BOM đã quản lý chúng.

## Cấu hình provider và thông tin xác thực

Trong `src/main/resources/application.yml`, khai báo tên ứng dụng và các thuộc tính provider. Ví dụ:

```yaml
spring:
  application:
    name: spring-ai-demo
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: 0.2

server:
  port: 8080
```

`OPENAI_API_KEY` và `OPENAI_CHAT_MODEL` được cung cấp từ môi trường chạy. Không ghi API key thật vào `application.yml`, source code, file mẫu được commit hoặc log. Tên property và cấu trúc options phụ thuộc starter/provider cùng phiên bản Spring AI; cần đối chiếu tài liệu của đúng release.

Trên PowerShell, có thể đặt biến cho phiên làm việc hiện tại:

```powershell
$env:OPENAI_API_KEY = "<api-key-cua-ban>"
$env:OPENAI_CHAT_MODEL = "<model-id-duoc-provider-ho-tro>"
```

Trên Linux hoặc macOS:

```bash
export OPENAI_API_KEY="<api-key-cua-ban>"
export OPENAI_CHAT_MODEL="<model-id-duoc-provider-ho-tro>"
```

Thay các giá trị giữ chỗ bằng thông tin do provider cấp. Không đưa các lệnh chứa key thật vào tài liệu nhóm hoặc lịch sử commit. Trong môi trường triển khai, ưu tiên secret manager hoặc cơ chế quản lý secret của nền tảng.

Nếu đổi provider, cần thay starter, namespace cấu hình và các thuộc tính model tương ứng. Phần nghiệp vụ có thể tiếp tục dùng `ChatClient` nếu provider có adapter tương thích và tính năng cần dùng được hỗ trợ.

## Tạo lớp khởi động Spring Boot

File `SpringAiApplication.java`:

```java
package com.example.springai;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SpringAiApplication {

    public static void main(String[] args) {
        SpringApplication.run(SpringAiApplication.class, args);
    }
}
```

Đặt các package còn lại bên dưới `com.example.springai` để component scan mặc định tìm thấy controller, service và configuration. Nếu chọn package gốc khác, hãy bảo đảm phạm vi scan bao phủ các thành phần đó.

## Khai báo `ChatClient`

Khi starter model được cấu hình đúng, Spring AI Boot auto-configuration tạo các bean kết nối provider, trong đó có `ChatModel` và builder dành cho `ChatClient` theo phiên bản tương ứng. Ta có thể tạo một bean `ChatClient` dùng chung.

File `config/AiConfiguration.java`:

```java
package com.example.springai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Bạn là trợ lý kỹ thuật. Trả lời rõ ràng bằng tiếng Việt.")
            .build();
    }
}
```

`ChatClient.Builder` được cung cấp bởi cấu hình tự động khi điều kiện của starter được đáp ứng. `defaultSystem` đặt chỉ dẫn mặc định cho các request dùng client này. Không đặt bí mật, dữ liệu riêng của người dùng hoặc quy tắc phân quyền trong system message; quyền truy cập phải được kiểm tra ở server.

Nếu ứng dụng có nhiều provider hoặc nhiều model với mục đích khác nhau, hãy tạo bean riêng có tên rõ ràng và dùng `@Qualifier` tại nơi inject. Điều này giúp tránh việc chọn nhầm model khi context Spring có nhiều bean tương thích.

## Tạo service gọi mô hình

File `service/AiChatService.java`:

```java
package com.example.springai.service;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AiChatService {

    private final ChatClient chatClient;

    public AiChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Service nhận chuỗi đã được kiểm tra từ tầng API, tạo prompt và gọi mô hình đồng bộ. `call()` thực hiện request; `content()` lấy nội dung văn bản. Khi cần dùng metadata, token usage hoặc thông tin phản hồi khác, hãy xử lý response đầy đủ theo API của phiên bản Spring AI đang dùng.

Giữ lời gọi mô hình trong service giúp controller không phụ thuộc vào provider. Đây cũng là nơi phù hợp để bổ sung prompt template, giới hạn ngữ cảnh, timeout, metric, xử lý lỗi và validation kết quả.

## Tạo DTO và REST controller

File `api/AskRequest.java`:

```java
package com.example.springai.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AskRequest(
    @NotBlank
    @Size(max = 4000)
    String question
) {}
```

File `api/AskResponse.java`:

```java
package com.example.springai.api;

public record AskResponse(String answer) {}
```

File `api/AiChatController.java`:

```java
package com.example.springai.api;

import com.example.springai.service.AiChatService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/ai")
public class AiChatController {

    private final AiChatService aiChatService;

    public AiChatController(AiChatService aiChatService) {
        this.aiChatService = aiChatService;
    }

    @PostMapping("/chat")
    public AskResponse chat(@Valid @RequestBody AskRequest request) {
        String answer = aiChatService.ask(request.question());
        return new AskResponse(answer);
    }
}
```

Controller chỉ đảm nhiệm HTTP và validation cơ bản. Service đảm nhiệm lời gọi AI. DTO tạo hợp đồng request/response ổn định cho client, tránh để API phụ thuộc trực tiếp vào các kiểu nội bộ của Spring AI.

## Luồng xử lý tổng thể

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant R as AiChatController
    participant S as AiChatService
    participant A as ChatClient / Spring AI
    participant P as Provider API
    participant M as Chat Model
    C->>R: POST /api/ai/chat
    R->>R: Validate AskRequest
    R->>S: ask(question)
    S->>A: Tạo prompt và gọi call()
    A->>P: Gửi request
    P->>M: Chuyển yêu cầu đến model
    M-->>P: Nội dung được sinh
    P-->>A: Chat response
    A-->>S: content()
    S-->>R: answer
    R-->>C: AskResponse JSON
```

Nếu dữ liệu đầu vào không hợp lệ, validation có thể từ chối request trước khi gọi provider. Nếu provider lỗi hoặc hết quota, service cần chuyển lỗi thành phản hồi API phù hợp. Không nên trả thông tin xác thực, request header hoặc thông báo nội bộ của provider về client.

## Chạy ứng dụng

Sau khi tạo Maven wrapper và cấu hình biến môi trường, chạy ứng dụng từ thư mục dự án:

```bash
./mvnw spring-boot:run
```

Trên Windows:

```powershell
.\mvnw.cmd spring-boot:run
```

Nếu máy đã cài Maven và dự án không có wrapper, có thể dùng `mvn spring-boot:run`. Khi khởi động, kiểm tra log để xác nhận Spring Boot đã tạo được bean model/client và ứng dụng đang lắng nghe trên cổng đã cấu hình. Lỗi thiếu API key, model ID không hợp lệ hoặc dependency không tương thích thường xuất hiện trong giai đoạn cấu hình hoặc khi gửi request đầu tiên.

Gửi thử request:

```bash
curl -X POST http://localhost:8080/api/ai/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"Spring AI ChatClient dùng để làm gì?"}'
```

Response thành công có dạng:

```json
{
  "answer": "ChatClient cung cấp API thuận tiện để xây dựng và gửi yêu cầu đến mô hình hội thoại..."
}
```

Nội dung `answer` là kết quả do model sinh ra nên có thể thay đổi giữa các lần gọi. Không dùng nguyên văn ví dụ response làm kết quả cố định trong test.

## Kiểm thử dự án

Giữ unit test độc lập với dịch vụ AI để chạy nhanh và ổn định:

- **Controller test:** mock `AiChatService`, gửi request hợp lệ và xác minh status, JSON response; gửi chuỗi rỗng hoặc quá dài để xác minh validation.
- **Service test:** mock abstraction được service sử dụng hoặc tách một interface nội bộ để kiểm tra prompt, kết quả và cách xử lý lỗi mà không gọi mạng.
- **Context test:** xác minh các bean Spring được tạo khi cấu hình provider hợp lệ. Dùng cấu hình kiểm thử phù hợp để không yêu cầu API key thật trong unit test.
- **Integration test:** gọi provider thật trong một profile hoặc pipeline riêng, dùng secret được cấp an toàn, quota giới hạn và dữ liệu không nhạy cảm.
- **Evaluation test:** đánh giá chất lượng câu trả lời bằng bộ prompt và tiêu chí rõ ràng; kiểm tra thuộc tính đầu ra thay vì so sánh chuỗi tuyệt đối.

Một cấu trúc test có thể tổ chức theo package `api` và `service` như cây thư mục ở đầu bài. Nếu dùng `@WebMvcTest`, cung cấp mock cho service để controller test không khởi tạo kết nối model. API mock bean có thể khác theo phiên bản Spring Boot; dùng annotation được khuyến nghị trong release của dự án.

## Xử lý lỗi, bảo mật và cấu hình môi trường

Ví dụ ban đầu cố ý giữ luồng gọi đơn giản. Trước khi dùng trong ứng dụng thật, cần bổ sung các điểm sau:

**Xử lý lỗi provider:** phân biệt lỗi xác thực, rate limit, timeout, lỗi mạng và lỗi chuyển đổi response. Chỉ retry lỗi tạm thời với số lần giới hạn và backoff; không retry lỗi xác thực hoặc dữ liệu sai. Trả HTTP status và thông báo phù hợp, không để lộ chi tiết nội bộ.

**Giới hạn đầu vào và tài nguyên:** giới hạn kích thước câu hỏi, số request đồng thời, thời gian chờ và token đầu ra theo nhu cầu. Có thể áp dụng quota theo người dùng hoặc tenant để kiểm soát chi phí.

**Bảo vệ dữ liệu:** chỉ gửi dữ liệu cần thiết đến provider; loại bỏ hoặc che thông tin nhạy cảm nếu không cần thiết. Xác minh chính sách lưu trữ và xử lý dữ liệu của provider trước khi chọn dịch vụ.

**Bảo vệ đầu ra:** xem nội dung model sinh ra là dữ liệu không đáng tin cậy. Escape khi hiển thị, validate khi chuyển thành đối tượng Java và không đưa trực tiếp kết quả vào SQL, shell hoặc thao tác nghiệp vụ.

**Quan sát:** ghi nhận request ID, provider, model, thời gian xử lý, usage và loại lỗi nếu có. Tránh ghi API key, toàn bộ prompt hoặc dữ liệu cá nhân vào log. Metric và tracing nên được bổ sung theo khả năng của phiên bản Spring AI và nền tảng quan sát đang dùng.

**Cấu hình theo môi trường:** dùng profile hoặc biến môi trường cho model, endpoint, timeout và giới hạn phù hợp từng môi trường. Không dùng chung API key phát triển cho production; quản lý secret bằng công cụ của nền tảng triển khai.

## Mở rộng cấu trúc khi tính năng tăng lên

Khi ứng dụng phát triển, có thể mở rộng theo nhu cầu:

| Nhu cầu | Thành phần nên bổ sung |
|---|---|
| Nhiều prompt hoặc use case | Package `prompt` hoặc các service chuyên biệt cho từng tác vụ. |
| Nhiều provider/model | Cấu hình bean riêng, `@Qualifier` và chính sách lựa chọn/fallback. |
| Hội thoại nhiều lượt | `conversation` service và kho lưu lịch sử, có phân tách người dùng/tenant. |
| Structured output | DTO/record riêng, converter và validation nghiệp vụ. |
| Tool calling | Package `tools` hoặc application service chứa callback có kiểm tra quyền. |
| RAG | Thành phần ingestion, embedding, vector store, retrieval và kiểm tra quyền tài liệu. |
| Streaming | Endpoint streaming phù hợp và cơ chế hủy luồng khi client ngắt kết nối. |
| Theo dõi vận hành | Metric, tracing, log có kiểm soát và cảnh báo quota/độ trễ. |

Không cần tạo tất cả package ngay từ đầu. Chỉ thêm thành phần khi có use case cụ thể và xác định được trách nhiệm của nó. Với mọi phần mở rộng, giữ nguyên nguyên tắc: controller xử lý giao tiếp, service điều phối nghiệp vụ và Spring AI làm cầu nối đến model.

## Checklist hoàn thành ứng dụng tối thiểu

- [ ] Chọn phiên bản Spring Boot và Spring AI tương thích.
- [ ] Thêm BOM và starter cho đúng provider.
- [ ] Cấu hình API key và model qua môi trường hoặc secret manager.
- [ ] Xác nhận Spring AI auto-configuration tạo được `ChatModel` và `ChatClient.Builder`.
- [ ] Tạo bean `ChatClient` và inject vào service.
- [ ] Tạo DTO có validation và REST endpoint.
- [ ] Gửi request thử và nhận được response từ provider.
- [ ] Có unit test không gọi provider thật và integration test riêng khi cần.
- [ ] Giới hạn dữ liệu đầu vào, timeout, usage và log nhạy cảm trước khi triển khai.

## Ghi nhớ

- Dự án tối thiểu có thể bắt đầu với một provider starter, `ChatClient`, một service và một REST controller.
- BOM giữ các module Spring AI tương thích về phiên bản; starter cung cấp auto-configuration cho provider đã chọn.
- API key và model ID phải được cấu hình bên ngoài source code.
- Controller nhận và kiểm tra request; service gọi `ChatClient`; provider thực hiện suy luận và trả kết quả.
- Ứng dụng mẫu chưa có memory, RAG hay tool execution; hãy bổ sung lưu trữ, retrieval và kiểm tra quyền khi use case yêu cầu.
- Trước khi triển khai, cần hoàn thiện kiểm thử, xử lý lỗi, giới hạn tài nguyên, bảo mật dữ liệu và quan sát vận hành.
