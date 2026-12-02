# Đăng ký MessageChatMemoryAdvisor cho ứng dụng tối thiểu

## Mục tiêu bài học

Khi xây dựng trợ lý học tập bằng Spring AI, một yêu cầu thường gặp là người dùng cung cấp thông tin ở lượt đầu rồi đặt câu hỏi tiếp theo mà không phải nhắc lại. Mô hình ngôn ngữ không tự có lịch sử của những lời gọi độc lập; ứng dụng cần lưu thông điệp, truy xuất chúng theo cuộc trò chuyện và gửi phần lịch sử phù hợp vào prompt kế tiếp.

Bài thực hành này xây dựng **một ứng dụng Spring Boot có REST API** với `ChatClient`, `ChatMemory`, `ChatMemoryRepository` và **`MessageChatMemoryAdvisor`**. Sau khi hoàn thành, bạn có thể:

- Đăng ký `ChatMemory` sử dụng kho lưu trữ trong RAM và cửa sổ tối đa 20 thông điệp.
- Tạo bean `ChatClient` có `MessageChatMemoryAdvisor` mặc định.
- Gửi nhiều câu hỏi thuộc cùng một `conversationId` và quan sát mô hình sử dụng lịch sử.
- Kiểm tra việc tách biệt hai cuộc trò chuyện bằng hai ID khác nhau.
- Phân biệt bản demo với yêu cầu lưu bền vững, phân quyền và kiểm soát chi phí của hệ thống thật.

**Phạm vi phiên bản:** Các ví dụ dùng **Spring Boot 3.5.15, Spring AI 1.1.8 và Java 21**, với API `MessageChatMemoryAdvisor` thuộc nhánh Spring AI 1.x. Từ **Spring AI 2.1.0**, `ChatMemory`, các repository tương ứng và `MessageChatMemoryAdvisor` được đánh dấu *deprecated*, dự kiến bị loại bỏ ở 3.0.0 để thay bằng **Session Memory**. Bài học vẫn thực hiện đúng API nêu trong đề bài; dự án dùng nhánh Spring AI mới nên tham khảo hướng chuyển đổi ở mục cuối.

## 1. Hiểu luồng xử lý của Chat Memory Advisor

~~~mermaid
flowchart LR
    U["Người dùng: message + conversationId"] --> R["REST Controller"]
    R --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"đọc / ghi lịch sử theo ID"| M["ChatMemory"]
    M <--> D["ChatMemoryRepository"]
    A <-->|"prompt có lịch sử / phản hồi"| L["ChatModel"]
    C --> R
    R --> U
~~~

- **ChatClient** gửi yêu cầu tới mô hình qua API của Spring AI.
- **MessageChatMemoryAdvisor** lấy lịch sử hội thoại từ memory, gắn lịch sử vào yêu cầu mô hình và cập nhật memory sau lượt gọi.
- **ChatMemory** quy định cách quản lý thông điệp; ví dụ này dùng một **cửa sổ thông điệp** có giới hạn.
- **ChatMemoryRepository** là tầng lưu trữ, dùng RAM trong bài học.
- **Conversation ID** quyết định nhóm thông điệp được truy xuất; ID khác nhau chỉ đến các cuộc hội thoại khác nhau.

**Quan trọng:** Đăng ký Advisor chưa đủ để phân biệt các cuộc trò chuyện. Trong Spring AI 1.x, **mỗi lời gọi phải truyền `ChatMemory.CONVERSATION_ID`**; không có giá trị mặc định. Bỏ qua tham số này có thể dẫn đến `IllegalArgumentException` khi chạy.

## 2. Chuẩn bị ứng dụng Spring Boot tối thiểu

Cấu trúc project:

~~~text
memory-demo/
├── pom.xml
└── src/main/
    ├── java/com/example/memorydemo/
    │   ├── MemoryDemoApplication.java
    │   ├── MemoryChatConfig.java
    │   └── MemoryChatController.java
    └── resources/application.yml
~~~

Tạo một dự án Maven dùng Java 21, sau đó sử dụng `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.15</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>memory-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
        <spring-ai.version>1.1.8</spring-ai.version>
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
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-model-openai</artifactId>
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
</project>
~~~

| Thành phần | Tác dụng |
|---|---|
| `spring-boot-starter-web` | Nhận HTTP/JSON bằng REST Controller. |
| `spring-ai-starter-model-openai` | Tự cấu hình `ChatModel` và `ChatClient.Builder`, cung cấp API model và advisor dùng trong ví dụ. |
| `spring-ai-bom` | Quản lý phiên bản nhất quán cho thư viện Spring AI. |

Ví dụ dùng repository trong RAM nên **chưa cần** starter JDBC, Redis hay Vector Store. Nếu đổi nhà cung cấp mô hình, phải thay starter và thuộc tính kết nối tương ứng.

## 3. Cấu hình kết nối mô hình

Tạo `src/main/resources/application.yml`:

~~~yaml
server:
  port: 8080

spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: gpt-4o-mini
~~~

Với Spring AI 1.1.x, `spring.ai.openai.chat.options.model` chọn model. Có thể chọn model chat khác đang khả dụng với tài khoản. Đặt API key bằng biến môi trường, **không ghi khóa thật vào Git**:

~~~powershell
$env:OPENAI_API_KEY = "your-api-key"
mvn spring-boot:run
~~~

Hoặc trong Bash:

~~~bash
export OPENAI_API_KEY="your-api-key"
mvn spring-boot:run
~~~

Đoạn `your-api-key` chỉ là giá trị minh họa. Nếu bạn đã có ứng dụng với `ChatModel` và `ChatClient.Builder`, có thể giữ cấu hình sẵn và bắt đầu trực tiếp từ bước đăng ký bean bên dưới.

## 4. Đăng ký MessageChatMemoryAdvisor

### 4.1. Lớp khởi động

`src/main/java/com/example/memorydemo/MemoryDemoApplication.java`:

~~~java
package com.example.memorydemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MemoryDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(MemoryDemoApplication.class, args);
    }
}
~~~

### 4.2. Các bean cấu hình Memory

`src/main/java/com/example/memorydemo/MemoryChatConfig.java`:

~~~java
package com.example.memorydemo;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryChatConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

Giải thích từng quyết định:

1. `chatMemoryRepository()` tạo một nơi lưu tạm trong bộ nhớ tiến trình Java. Spring AI có cơ chế tự cấu hình memory/repository trong môi trường phù hợp; bài này khai báo tường minh để thấy các quan hệ phụ thuộc.
2. `chatMemory(...)` tạo `MessageWindowChatMemory` dựa trên repository. `maxMessages(20)` tính theo **thông điệp**, không phải 20 lượt hỏi đáp hoặc 20 token. Khi cần loại thông điệp cũ, cơ chế cửa sổ có chính sách giữ lại system message.
3. `chatClient(...)` nhận `ChatClient.Builder` do Spring AI auto-configuration cung cấp và gắn Advisor qua `defaultAdvisors(...)`. Các lời gọi sử dụng bean ChatClient này đều đi qua cùng Advisor.
4. `MessageChatMemoryAdvisor.builder(memory).build()` liên kết Advisor với `ChatMemory` đã tạo. Advisor đọc/ghi lịch sử tự động quanh yêu cầu, nên trong Controller không cần chủ động gọi `memory.add(...)` hay `memory.get(...)`.
5. Trong cấu hình Spring thông thường, các bean được chia sẻ trong ứng dụng. Điều này cho phép những lời gọi khác nhau dùng cùng repository; thông điệp được phân tách bằng **conversation ID**, không phải bằng cách tạo repository cho từng request.

### Đăng ký mặc định hay gắn trên từng lời gọi?

Bài này dùng `defaultAdvisors(...)` để tránh lặp cấu hình trong mọi Controller. Bạn cũng có thể gắn Advisor trực tiếp ở một lời gọi nếu chỉ một luồng xử lý cần memory:

~~~java
chatClient.prompt()
    .user("Tôi đang học Spring Boot.")
    .advisors(a -> a
        .advisors(MessageChatMemoryAdvisor.builder(memory).build())
        .param(ChatMemory.CONVERSATION_ID, "study-a"))
    .call()
    .content();
~~~

Đây là **lựa chọn thay thế** khi ChatClient chưa có memory advisor mặc định. Nếu đã khai báo `defaultAdvisors(...)` như ví dụ chính, chỉ truyền tham số ID ở từng lời gọi; gắn trùng Advisor có thể khiến luồng xử lý và ghi memory bị lặp.

## 5. Tạo endpoint POST /api/chat

Tạo `src/main/java/com/example/memorydemo/MemoryChatController.java`:

~~~java
package com.example.memorydemo;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/chat")
public class MemoryChatController {

    private final ChatClient chatClient;

    public MemoryChatController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @PostMapping
    public ChatReply chat(@RequestBody ChatRequest request) {
        if (request == null
                || request.conversationId() == null
                || request.conversationId().isBlank()
                || request.message() == null
                || request.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "conversationId và message không được để trống"
            );
        }

        String answer = chatClient.prompt()
                .user(request.message())
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        request.conversationId()
                ))
                .call()
                .content();

        return new ChatReply(request.conversationId(), answer);
    }

    public record ChatRequest(String conversationId, String message) {}

    public record ChatReply(String conversationId, String answer) {}
}
~~~

Controller chỉ nhận JSON, gọi ChatClient kèm ID và trả câu trả lời. **Dòng quan trọng**:

~~~java
.advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID,
        request.conversationId()
))
~~~

`ChatMemory.CONVERSATION_ID` là tham số truyền cho Advisor của Spring AI 1.x để xác định kho thông điệp thuộc cuộc trò chuyện nào. Nó khác với gửi một system prompt hoặc đặt một tùy chọn của model.

> **Lưu ý về quyền truy cập:** API nhận `conversationId` từ JSON chỉ để thực hành đơn giản. Trong ứng dụng thật có nhiều người dùng, backend cần xác thực và kiểm tra người gọi có quyền truy cập cuộc trò chuyện đó; chỉ biết một ID không được xem là có quyền đọc lịch sử.

## 6. Chạy thử ba lượt để xác minh memory

Sau khi đặt API key và chạy `mvn spring-boot:run`, gọi endpoint trên PowerShell.

**Lượt 1 — cung cấp dữ kiện ở cuộc trò chuyện A:**

~~~powershell
Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8080/api/chat" `
  -ContentType "application/json; charset=utf-8" `
  -Body '{"conversationId":"study-a","message":"Mã học tập của tôi là Q7M-42. Hãy ghi nhớ mã này."}'
~~~

**Lượt 2 — dùng lại ID A:**

~~~powershell
Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8080/api/chat" `
  -ContentType "application/json; charset=utf-8" `
  -Body '{"conversationId":"study-a","message":"Mã học tập tôi đã nói là gì?"}'
~~~

**Lượt 3 — dùng ID B chưa có lịch sử:**

~~~powershell
Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8080/api/chat" `
  -ContentType "application/json; charset=utf-8" `
  -Body '{"conversationId":"study-b","message":"Mã học tập tôi đã nói là gì?"}'
~~~

Ứng dụng trả về JSON có `conversationId` và `answer`. Kết quả mô hình không cố định hoàn toàn, nhưng có thể đối chiếu:

| Lượt | ID | Điều cần quan sát |
|---|---|---|
| 1 | `study-a` | Advisor lưu thông điệp chứa mã `Q7M-42` vào memory của A. |
| 2 | `study-a` | Mô hình có dữ kiện từ lượt 1 để trả lời `Q7M-42`. |
| 3 | `study-b` | B không có dữ liệu từ A; không có căn cứ để khẳng định mã của B. |

Có thể thay mã bằng giá trị ngẫu nhiên như `R8X-73` để tránh tình huống mô hình vô tình đoán đúng. Tiếp theo, thử tắt ứng dụng rồi khởi động lại: `InMemoryChatMemoryRepository` **không giữ dữ liệu qua lần restart**.

### Quan sát bộ nhớ trực tiếp trong Java

Trong một đoạn mã thử nghiệm có sẵn bean `ChatMemory`, bạn có thể xem số thông điệp của A bằng:

~~~java
var messages = chatMemory.get("study-a");
System.out.println("Số thông điệp trong A: " + messages.size());
~~~

Không nên in toàn bộ nội dung của người dùng ra log trong môi trường thật. Việc repository có chứa dữ liệu và việc mô hình trả lời đúng cần được kiểm chứng độc lập.

## 7. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `IllegalArgumentException` về conversation ID | Quên truyền `ChatMemory.CONVERSATION_ID` | Truyền `.advisors(a -> a.param(...))` trên mọi lời gọi dùng Advisor. |
| Lượt 2 không dùng được dữ kiện lượt 1 | ID thay đổi, gọi ChatClient khác hoặc dữ kiện đã bị loại khỏi cửa sổ | Kiểm tra ID, bean ChatClient, `maxMessages` và thông điệp được lưu. |
| Memory mất khi restart | Dùng `InMemoryChatMemoryRepository` | Chọn repository bền vững như JDBC khi yêu cầu lưu lâu dài. |
| Thiếu bean `ChatClient.Builder` / `ChatModel` | Starter hoặc auto-configuration chưa đúng | Kiểm tra dependency và cấu hình model provider. |
| HTTP 401/403 từ nhà cung cấp | Khóa hoặc quyền sử dụng model không phù hợp | Kiểm tra biến môi trường, model và tài khoản; không in key ra log. |
| Hai người dùng thấy chung lịch sử | Cùng ID hoặc không kiểm tra quyền | Backend quản lý ID và kiểm tra quyền sở hữu trước khi truy xuất. |
| Phản hồi chậm, chi phí tăng | Cửa sổ chứa nhiều thông điệp dài | Theo dõi token/độ trễ và điều chỉnh chính sách memory. |

Nếu bổ sung logging phục vụ debug, tránh ghi API key, prompt nhạy cảm và hội thoại cá nhân.

## 8. Hạn chế của bản demo và hướng phát triển

**Đây là bộ nhớ cho prompt, không phải nhật ký hội thoại đầy đủ.** `MessageWindowChatMemory` loại những thông điệp cũ khi cần để giữ cửa sổ. Nếu cần lịch sử đầy đủ phục vụ tra cứu, hiển thị hoặc kiểm toán, ứng dụng cần một tầng lưu trữ có chính sách riêng.

**RAM chỉ phù hợp để học hoặc chạy trong một tiến trình.** Nếu dùng nhiều instance sau load balancer, request chuyển instance có thể mất ngữ cảnh. Bộ nhớ bền vững hoặc repository dùng chung giúp khắc phục hạn chế này; lựa chọn và cấu hình phụ thuộc môi trường triển khai.

**Giới hạn số thông điệp không phải giới hạn token.** Dù `maxMessages(20)`, một vài thông điệp dài có thể tiêu thụ nhiều token và tăng chi phí. Bộ nhớ ngữ nghĩa với Vector Store có thể giúp tìm lại dữ kiện từ hội thoại cũ, nhưng cần cơ chế ghi/chọn/truy xuất riêng; nó không tự thay thế việc cấu hình ChatMemory.

**Bộ nhớ có thể chứa dữ kiện cũ hoặc mâu thuẫn.** Nếu người dùng đổi thời gian học từ 45 phút lên 90 phút, ứng dụng cần cách xác định dữ kiện còn hiệu lực. Cũng cần quyền xóa thông tin và chính sách bảo vệ dữ liệu riêng tư tại repository, cache, log và kho ngữ nghĩa.

**API có vòng đời phiên bản.** Trong tài liệu Spring AI mới, `MessageChatMemoryAdvisor` và `ChatMemory` đã được đánh dấu deprecated từ 2.1.0. Với ứng dụng mới dựa trên Session Memory, hướng tương ứng là `SessionAdvisors.builder(sessionService).build()` và `SessionAdvisors.session(conversationId)`, kèm repository/session service phù hợp. Đây là một nhánh triển khai khác, cần tham khảo hướng dẫn migrate thay vì chỉ đổi tên class.

## 9. Câu hỏi tự kiểm tra

1. Vì sao lớp `MemoryChatConfig` cần cả bean `ChatMemoryRepository` lẫn `ChatMemory`?
2. Sau khi dùng `defaultAdvisors(...)`, tham số nào vẫn **bắt buộc** trên từng lời gọi?
3. Điều gì xảy ra nếu hai request lần lượt dùng `study-a` và `study-b`?
4. Vì sao `maxMessages(20)` không đồng nghĩa với 20 lượt hỏi đáp hay 20 token?
5. Trước khi đưa demo vào ứng dụng nhiều người dùng, cần kiểm soát gì đối với `conversationId`?

## Tài liệu tham khảo

- [Spring AI 1.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/1.1/api/chatclient.html) — cách tạo ChatClient và khai báo Advisor.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html) — khái niệm repository, conversation ID và hướng chuyển sang Session Memory.
- [Spring AI — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html) — dependency và cấu hình kết nối model.
- [Thông báo Spring AI 1.1.8](https://spring.io/blog/2026/06/12/spring-ai-1-1-8-1-0-9-avaialble-now/) — phiên bản sử dụng trong ví dụ.

**Kết quả cần đạt:** ứng dụng có endpoint `POST /api/chat`, một bean `ChatClient` được gắn `MessageChatMemoryAdvisor`, và mỗi request cung cấp `conversationId` để duy trì lịch sử đúng cuộc trò chuyện.
