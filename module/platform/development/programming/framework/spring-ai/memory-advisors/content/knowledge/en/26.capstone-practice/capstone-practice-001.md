# Xây dựng chatbot nhiều lượt bằng bộ nhớ cửa sổ trong RAM

> **Chương:** Thực hành tổng hợp  
> **Module:** Spring AI Memory Advisors  
> **Bài toán:** Tự xây một chatbot Java/Spring Boot hỗ trợ nhiều lượt hội thoại bằng `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory` và `InMemoryChatMemoryRepository`. Bài thực hành giúp lưu/truy xuất message, giới hạn cửa sổ, cô lập các conversation, xóa lịch sử, kiểm thử và đánh giá tính đúng đắn — đồng thời hiểu rõ giới hạn quyền riêng tư, chi phí và tính nhất quán của bộ nhớ RAM.

## Mục tiêu học tập và sản phẩm cần hoàn thành

Nếu ứng dụng chỉ gửi câu hỏi HTTP mới cho model mà không gửi history, model không tự biết người dùng đã nói gì ở những request trước:

```text
Lượt 1 — USER: Tên dự án giả lập của tôi là Hải Đăng Xanh.
          AI:   Tôi đã ghi nhận.

Lượt 2 — USER: Dự án đó tên gì?
          AI:   Tôi chưa có đủ thông tin.
```

Bạn sẽ tạo một ứng dụng có thể lấy lại history theo **conversationId**, đưa các message gần đây vào prompt và cập nhật memory sau lượt hỏi–đáp. Bản demo dùng một Spring Boot process, một repository RAM và một cửa sổ 10 message.

Sau bài này, bạn cần:

1. Giải thích ranh giới `ChatMemory`, `ChatMemoryRepository`, policy `MessageWindowChatMemory` và Memory Advisor.
2. Triển khai API **tạo conversation**, **gửi câu hỏi theo ID** và **xóa conversation**.
3. Chứng minh hai lượt cùng ID dùng chung lịch sử, hai ID khác nhau không tự động chia sẻ history.
4. Hiểu `maxMessages(10)` giới hạn **số message**, không phải chính xác năm lượt hoặc một số token cố định.
5. Viết test unit cho window, repository, xóa, đồng thời; thiết kế test chụp prompt trước model.
6. Chứng minh lịch sử trong RAM mất sau restart, không chia sẻ trên nhiều pod.
7. Nhận diện các rủi ro: nhầm ID, thiếu authentication, lưu trùng khi retry, dữ liệu lọt log, model error và giới hạn token.
8. Đề xuất khi nào phải nâng cấp JDBC/Redis, summary hoặc vector memory có metadata filter.

**Lưu ý phiên bản:** ví dụ dùng các API Spring AI có `ChatMemoryRepository`, `InMemoryChatMemoryRepository`, `MessageWindowChatMemory.builder()`, `MessageChatMemoryAdvisor.builder(...)` và `ChatMemory.CONVERSATION_ID`. Class, dependency hoặc cách xử lý streaming có thể khác giữa các bản Spring AI; hãy khóa phiên bản Spring Boot/Spring AI tương thích và xác minh API bằng IDE trước khi chạy. Bài STEP 4 này chỉ biên soạn hướng dẫn, **chưa thực thi build/test hay provider thật**.

## 1. Đề bài và tiêu chí chức năng

| Mã | Chức năng | Điều kiện nghiệm thu |
| --- | --- | --- |
| F01 | Tạo conversation | Backend trả một UUID mới, không tái sử dụng ID mặc định |
| F02 | Gửi lượt hỏi | Trả câu trả lời và giữ nguyên conversation ID |
| F03 | Nhớ lượt gần nhất | Lượt sau nhận history qua Memory Advisor |
| F04 | Tách các ID | Lượt B không tự nhận message riêng của A |
| F05 | Giới hạn cửa sổ | History được trim theo `maxMessages` |
| F06 | Xóa hội thoại | `chatMemory.clear(id)`, ID cũ bị từ chối trong demo |
| F07 | Điều phối hai request cùng ID | Demo đồng bộ hóa đoạn `call()` theo conversation |
| F08 | Có kiểm thử không cần LLM thật | Contract của repository/window được xác minh |

Bài này cố ý **chưa** có xác thực đa người dùng, persistence qua restart, streaming đầy đủ, upload file hoặc Vector Store. Không đưa nguyên API này ra Internet: một UUID khó đoán **không phải bằng chứng quyền truy cập**. Demo sẽ chỉ bind `127.0.0.1`.

### 1.1. Ngữ cảnh nào được phép nhớ?

```text
Conversation C-A:
  USER: Dự án thử nghiệm là Hải Đăng Xanh.
  AI:   Đã hiểu.
  USER: Dự án tôi tên gì?
  AI:   Hải Đăng Xanh.

Conversation C-B:
  USER: Hãy giải thích Spring AI.
  AI:   Spring AI hỗ trợ tích hợp model và Advisor.
  USER: Tên dự án của tôi là gì?
  AI:   Bạn chưa cung cấp tên dự án trong cuộc trò chuyện này.
```

Chọn dữ liệu tổng hợp riêng biệt để làm probe. Tránh dùng mật khẩu, token, hồ sơ người thật hoặc dữ liệu khách hàng làm “bài test nhớ”.

## 2. Kiến trúc ứng dụng mẫu

```mermaid
flowchart LR
    U["REST / PowerShell"] --> API["ChatController"]
    API --> REG["DemoConversationRegistry"]
    REG --> CC["ChatClient"]
    CC --> ADV["MessageChatMemoryAdvisor"]
    ADV --> MEM["MessageWindowChatMemory"]
    MEM --> REPO[("InMemoryChatMemoryRepository")]
    CC --> AI["ChatModel"]
    AI --> CC
    CC --> U
```

| Component | Công việc | Không tự làm |
| --- | --- | --- |
| `ChatClient` | Gọi model và thực thi Advisor chain | Tự lưu mọi HTTP request |
| `MessageChatMemoryAdvisor` | Phối hợp history ở bước trước/sau model | Kiểm tra owner của ID |
| `ChatMemory` | `add/get/clear` trên bộ nhớ hội thoại | Phân quyền |
| `MessageWindowChatMemory` | Áp dụng chính sách số message còn giữ | Đảm bảo token budget tuyệt đối |
| `ChatMemoryRepository` | Hợp đồng lưu/truy xuất snapshot theo ID | Chống retry bằng `turnId` |
| `InMemoryChatMemoryRepository` | Lưu messages trong RAM một JVM | Sống qua restart hoặc dùng chung nhiều pod |
| `DemoConversationRegistry` | Cấp ID, chặn ID không tồn tại, điều phối `call()` | Authentication đa người dùng |

**Phân biệt policy và storage:** window memory quyết định **giữ message nào**, repository quyết định **lưu ở đâu**. Dùng RAM không tự tạo window; đặt window không tự biến RAM thành durable storage.

### 2.1. Vòng đời một request

```mermaid
sequenceDiagram
    participant Client as REST Client
    participant Service as Controller + Registry
    participant Advisor as Memory Advisor
    participant Memory as Window Memory / RAM Repo
    participant Model as ChatModel
    Client->>Service: POST /api/conversations/id/messages
    Service->>Service: Kiểm tra ID và khóa theo conversation
    Service->>Advisor: ChatClient request + conversationId
    Advisor->>Memory: get(conversationId)
    Memory-->>Advisor: History gần đây
    Advisor->>Model: Prompt có history và câu hỏi mới
    Model-->>Advisor: Assistant response
    Advisor->>Memory: Cập nhật memory theo behavior version
    Advisor-->>Service: Response
    Service-->>Client: JSON answer
```

Sơ đồ mô tả hành vi mong đợi trên đường `call()` thành công. Thời điểm lưu user/assistant, xử lý tool và streaming phụ thuộc implementation/version; khi gặp timeout phải kiểm tra thực tế thay vì coi lỗi HTTP là bằng chứng memory chưa ghi.

## 3. Chuẩn bị project và dependency

**Môi trường:** JDK tương thích với Spring Boot đang dùng (khuyến nghị Java 21 nếu release hỗ trợ), Spring Boot Web, Validation, Spring AI starter cho một provider, JUnit 5 và công cụ gọi HTTP.

Trong dự án Spring Boot có **BOM Spring AI đúng phiên bản**, phần dependencies Gradle minh họa:

```groovy
// Đoạn dependencies, không phải build.gradle độc lập.
// Pin cặp Spring Boot + Spring AI BOM tương thích trong build thật.
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Nếu dùng provider khác, thay model starter/cấu hình theo release. Test unit cho `ChatMemory` không cần API key; test gọi model ngoài mới cần credential và quota thực.

Cấu trúc đề xuất:

```text
src/main/java/dev/example/memorycapstone/
  MemoryCapstoneApplication.java
  AiMemoryConfig.java
  DemoConversationRegistry.java
  ChatController.java
src/main/resources/application.yml
src/test/java/dev/example/memorycapstone/
  WindowMemoryTest.java
  RepositoryContractTest.java
  ConversationRegistryTest.java
  ChatAdvisorIntegrationTest.java
```

Các đường dẫn này là hướng dẫn người học tạo project riêng. Trong nhiệm vụ STEP 4 hiện tại, chỉ tệp Markdown và trường status của YAML bài được phép sửa.

### 3.1. Cấu hình localhost và model

```yaml
server:
  address: 127.0.0.1
  port: 8080
spring:
  application:
    name: memory-window-capstone
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: 0.2
logging:
  level:
    root: INFO
```

Đặt biến môi trường `OPENAI_API_KEY` và `OPENAI_CHAT_MODEL` phù hợp với quyền truy cập của bạn. Khả năng dùng temperature và property cụ thể cần xác minh theo provider/release. Không hardcode key trong YAML commit lên repository, không ghi raw prompt hay key vào log.

### 3.2. Class khởi động

```java
package dev.example.memorycapstone;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MemoryCapstoneApplication {
    public static void main(String[] args) {
        SpringApplication.run(MemoryCapstoneApplication.class, args);
    }
}
```

## 4. Tạo ChatMemoryRepository trong RAM và gắn Memory Advisor

Đây là cấu hình trung tâm của bài:

```java
package dev.example.memorycapstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiMemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultSystem("""
                Bạn là trợ lý học Java và Spring AI.
                Hãy trả lời bằng tiếng Việt, rõ ràng và có căn cứ.
                Nếu người dùng hỏi một fact chưa có trong ngữ cảnh,
                hãy nói chưa có đủ thông tin thay vì tự đoán.
                """)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();
    }
}
```

**Tại sao repository phải là bean dùng chung?** Một HTTP request mới phải đọc được message của request trước. Nếu controller tự `new InMemoryChatMemoryRepository()` mỗi lần, history luôn trống dù ID giống nhau.

**Tại sao không tự thêm history nữa?** Memory Advisor đã điều phối đọc/ghi và ghép ngữ cảnh theo implementation. Gọi thêm `chatMemory.add(...)` hay `.messages(chatMemory.get(id))` cho chính các message ấy có thể gây duplicate ở repository hoặc prompt.

**Nếu có nhiều bean:** một số starter tự cấu hình `ChatMemory`/repository. Cần chọn đúng bean/qualifier và kiểm tra không vô tình có hai memory store cho một ứng dụng. Không chỉ thấy project khởi động thành công mà suy rằng đang dùng bean định cấu hình.

### 4.1. Hình dung window=10

```text
U1,A1 -> 2 messages
U2,A2 -> 4 messages
U3,A3 -> 6 messages
U4,A4 -> 8 messages
U5,A5 -> 10 messages
U6,A6 -> thường còn U2,A2,U3,A3,U4,A4,U5,A5,U6,A6
```

Đây chỉ là mô tả cho lượt có đúng một UserMessage và một AssistantMessage. Tool, SystemMessage và media có thể làm số message mỗi lượt khác hai. Một số implementation giữ SystemMessage theo quy tắc đặc biệt. Vì vậy **không đồng nhất `maxMessages(10)` với “nhớ đúng năm lượt”**.

## 5. Conversation registry và khóa riêng theo ID

Trong bản localhost, backend tự tạo ID và giữ một registry trong RAM. Điều này giúp phân biệt hội thoại đã tạo, đã xóa và chưa tồn tại.

```java
package dev.example.memorycapstone;

import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public final class DemoConversationRegistry {
    private final ConcurrentMap<String, Slot> conversations =
        new ConcurrentHashMap<>();

    public String create() {
        while (true) {
            String id = UUID.randomUUID().toString();
            if (conversations.putIfAbsent(id, new Slot()) == null) {
                return id;
            }
        }
    }

    public <T> T withActiveConversation(
            String conversationId, Supplier<T> action) {
        Slot slot = getExisting(conversationId);
        slot.lock.lock();
        try {
            if (slot.deleted) {
                throw notFound();
            }
            return action.get();
        } finally {
            slot.lock.unlock();
        }
    }

    public void delete(String conversationId, Runnable clearMemory) {
        Slot slot = getExisting(conversationId);
        slot.lock.lock();
        try {
            if (slot.deleted) {
                throw notFound();
            }
            clearMemory.run();
            slot.deleted = true;
            conversations.remove(conversationId, slot);
        } finally {
            slot.lock.unlock();
        }
    }

    private Slot getExisting(String conversationId) {
        Slot slot = conversations.get(conversationId);
        if (slot == null) {
            throw notFound();
        }
        return slot;
    }

    private static ResponseStatusException notFound() {
        return new ResponseStatusException(
            HttpStatus.NOT_FOUND,
            "Conversation không tồn tại hoặc đã bị xóa");
    }

    private static final class Slot {
        final ReentrantLock lock = new ReentrantLock();
        boolean deleted;
    }
}
```

Hai request tới cùng conversation được xử lý lần lượt trong đoạn `withActiveConversation`. Request thuộc ID khác dùng một khóa khác, không bị khóa toàn cục.

**Giới hạn chủ ý:**

- Khóa chỉ có hiệu lực trong **một JVM**; không chạy qua nhiều instance.
- Nếu model chậm, một request khác tới cùng ID có thể chờ lâu. Demo chưa có timeout cho gate hoặc hạn mức số người chờ.
- Nếu không xóa, số slot tăng mãi theo số conversation mới; cần quota/TTL/cleanup cho sản phẩm thật.
- Nếu delete khi một `call()` đang chạy, clear sẽ chờ call kết thúc. Khi đã xóa, một request cũ chờ khóa sẽ bị từ chối vì `deleted=true`.
- Nếu `clearMemory.run()` thất bại, slot chưa bị xóa. Production cần trạng thái `DELETING` và retry/đối soát riêng.
- Lock bảo vệ đoạn code **đang thực thi trong action**. Nó không bảo vệ callback async hoặc một `Flux` chỉ được tạo rồi trả về.

Quan trọng: registry chưa lưu owner/principal và chưa xác thực ai được dùng ID. Dù UUID khó đoán, **đây vẫn chỉ là demo local**, không phải ví dụ server đa người dùng an toàn.

## 6. REST API cho chatbot nhiều lượt

Controller nhận một conversation ID từ đường dẫn, kiểm tra ID qua registry, giữ khóa theo ID trong khi gọi `ChatClient.call()` và dùng tham số `ChatMemory.CONVERSATION_ID` để Memory Advisor chọn đúng history.

```java
package dev.example.memorycapstone;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/conversations")
public class ChatController {
    private final ChatClient chatClient;
    private final ChatMemory chatMemory;
    private final DemoConversationRegistry registry;

    public ChatController(
            ChatClient chatClient, ChatMemory chatMemory,
            DemoConversationRegistry registry) {
        this.chatClient = chatClient;
        this.chatMemory = chatMemory;
        this.registry = registry;
    }

    public record NewConversationResponse(String conversationId) {}
    public record ChatRequest(@NotBlank String message) {}
    public record ChatResponse(String conversationId, String answer) {}

    @PostMapping
    public NewConversationResponse create() {
        return new NewConversationResponse(registry.create());
    }

    @PostMapping("/{conversationId}/messages")
    public ChatResponse ask(
            @PathVariable String conversationId,
            @Valid @RequestBody ChatRequest request) {

        return registry.withActiveConversation(conversationId, () -> {
            String answer = chatClient.prompt()
                .user(request.message())
                .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();

            if (answer == null || answer.isBlank()) {
                throw new ResponseStatusException(
                    HttpStatus.BAD_GATEWAY, "Model không trả nội dung");
            }
            return new ChatResponse(conversationId, answer);
        });
    }

    @DeleteMapping("/{conversationId}")
    public ResponseEntity<Void> delete(
            @PathVariable String conversationId) {
        registry.delete(conversationId,
            () -> chatMemory.clear(conversationId));
        return ResponseEntity.noContent().build();
    }
}
```

### 6.1. Tại sao nhất thiết phải dùng cùng ID?

```java
// Lượt 1:
chatClient.prompt()
    .user("Dự án của tôi là Hải Đăng Xanh.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, "conversation-A"))
    .call();

// Lượt 2 — giữ chính xác ID của lượt 1:
chatClient.prompt()
    .user("Tên dự án vừa nói là gì?")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, "conversation-A"))
    .call();
```

Nếu lượt hai dùng ID khác, history khác được truy xuất. Nếu client không có Memory Advisor, chỉ đặt ID trong request cũng không tự động xây prompt có message cũ.

### 6.2. Không coi conversationId là mật khẩu

ID là **định danh**, không phải cơ chế authorization. Controller ví dụ chỉ an toàn trong **phạm vi lab localhost một người**. Khi triển khai thật, backend cần kiểm tra chủ sở hữu/tenant và trạng thái conversation trước mọi lời gọi, ngay cả khi ID có dạng UUID không đoán được.

### 6.3. API status mong đợi

| Request | Kết quả demo |
| --- | --- |
| `POST /api/conversations` | HTTP 200, JSON `conversationId` |
| `POST /api/conversations/{id}/messages` hợp lệ | HTTP 200, JSON `answer` |
| Body thiếu `message` hoặc rỗng | HTTP 400 với Validation |
| ID chưa tạo hoặc đã bị xóa | HTTP 404 |
| Model trả nội dung null/blank | HTTP 502 |
| `DELETE /api/conversations/{id}` | HTTP 204 nếu xóa thành công |
| Provider timeout/network error | Lỗi tương ứng; demo chưa tự retry toàn lượt |

Không bắt tất cả lỗi thành HTTP 200 rồi trả “Không có history”. Repository/provider lỗi không đồng nghĩa hội thoại chưa từng có message.

## 7. Chạy capstone bằng PowerShell

Giả sử ứng dụng chạy trên `http://127.0.0.1:8080`, đã được cấu hình API key/model hợp lệ. Dùng các câu lệnh sau trong PowerShell của máy phát triển.

### 7.1. Tạo hội thoại A, gửi fact và hỏi lại

```powershell
$base = "http://127.0.0.1:8080/api/conversations"
$createdA = Invoke-RestMethod -Method Post -Uri $base
$idA = $createdA.conversationId

$seed = @{ message = "Tên dự án thử nghiệm của tôi là Hải Đăng Xanh." } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri "$base/$idA/messages" -ContentType "application/json; charset=utf-8" -Body $seed

$probe = @{ message = "Tên dự án vừa nhắc là gì?" } | ConvertTo-Json -Compress
$a2 = Invoke-RestMethod -Method Post -Uri "$base/$idA/messages" -ContentType "application/json; charset=utf-8" -Body $probe
$a2.answer
```

**Kỳ vọng:** mô hình có thể nhắc “Hải Đăng Xanh” vì lịch sử gần nhất được cung cấp. Nhưng lời văn LLM là đầu ra có tính xác suất; unit test của memory và test chụp prompt mới là bằng chứng dữ liệu được đưa vào đúng đường.

### 7.2. Tạo B và kiểm tra độc lập

```powershell
$createdB = Invoke-RestMethod -Method Post -Uri $base
$idB = $createdB.conversationId
$b1 = Invoke-RestMethod -Method Post -Uri "$base/$idB/messages" -ContentType "application/json; charset=utf-8" -Body $probe

"A: $idA"
"B: $idB"
$b1.answer
```

**Kỳ vọng:** B chưa được cung cấp tên dự án trong hội thoại nên model nên nói chưa biết. Tuy nhiên, model không nhắc tên A **không chứng minh** hai history tách biệt; test phải xác nhận prompt cuối của B không chứa message A. Demo cũng chưa có authentication để ngăn ai đó dùng trực tiếp ID A nếu biết ID ấy.

### 7.3. Xóa A rồi thử lại

```powershell
Invoke-RestMethod -Method Delete -Uri "$base/$idA"

# Request này sẽ bị từ chối (404) sau khi A đã xóa.
Invoke-RestMethod -Method Post -Uri "$base/$idA/messages" -ContentType "application/json; charset=utf-8" -Body $probe
```

Lưu ý: `chatMemory.clear(idA)` xóa memory của A **trong RAM process**. Nó không tự xóa những nội dung đã đi vào log, provider, terminal, object store hoặc một Vector Store mà sau này ứng dụng thêm vào.

### 7.4. Restart ứng dụng

Đóng Spring Boot process và khởi động lại. ID cũ của A/B không còn trong registry, và repository cũng được tạo mới rỗng. Request dùng lại ID B cũ nhận 404; một conversation mới không có history cũ.

**Đây là kết quả đúng** của bộ nhớ RAM. Muốn duy trì lịch sử qua restart, bạn cần chuyển sang repository bền vững **và** thiết kế registry/conversation ownership phù hợp, không chỉ giữ nguyên client ID.

## 8. Tìm hiểu chính sách window và giới hạn token

Với `maxMessages(4)` và mỗi lượt có đúng hai message user/assistant:

```text
U1, A1 -> [U1, A1]
U2, A2 -> [U1, A1, U2, A2]
U3, A3 -> [U2, A2, U3, A3]
```

Message U1/A1 bị trim đúng policy. Nếu seed fact chỉ tồn tại trong U1, model có thể không còn nhìn thấy fact ấy sau lượt 3 — đây có thể là **eviction hợp lệ**, không phải lỗi repository.

| Trường hợp | Vì sao số message khác số lượt/token? |
| --- | --- |
| User + Assistant text thuần | Thường hai messages/lượt |
| SystemMessage | Một số policy giữ riêng/ưu tiên |
| Tool calling | Có thể có nhiều messages trong một lượt |
| Message đa phương thức | Số message thấp nhưng chi phí token/media có thể lớn |
| Một user text dài | Vẫn một message, có thể chứa hàng nghìn tokens |

`maxMessages(10)` **không** cam kết giữ đúng năm lượt hoặc nằm trong context limit của model. Tổng budget còn tính system prompt, câu hỏi mới, retrieved chunks và tool response nếu có. Khi cần nhớ xa, cân nhắc summary/recent, structured facts hoặc VectorStore sau khi đã có kiểm thử relevance và quyền truy xuất.

## 9. Unit test ChatMemory không cần gọi LLM

Viết test cửa sổ và test cô lập/xóa bằng JUnit:

```java
package dev.example.memorycapstone;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class WindowMemoryTest {

    @Test
    void trimsOldMessagesWithoutReorderingRecentHistory() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
            .maxMessages(4)
            .build();

        memory.add("C1", List.of(
            new UserMessage("U1"), new AssistantMessage("A1")));
        memory.add("C1", List.of(
            new UserMessage("U2"), new AssistantMessage("A2")));
        memory.add("C1", List.of(
            new UserMessage("U3"), new AssistantMessage("A3")));

        List<String> texts = memory.get("C1").stream()
            .map(Message::getText).toList();
        assertThat(texts)
            .containsExactly("U2", "A2", "U3", "A3");
    }

    @Test
    void separateIdsHaveIndependentHistoryAndClear() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
            .maxMessages(8)
            .build();

        memory.add("A", List.of(new UserMessage("A-only")));
        memory.add("B", List.of(new UserMessage("B-only")));

        assertThat(memory.get("A").get(0).getText())
            .isEqualTo("A-only");
        assertThat(memory.get("B").get(0).getText())
            .isEqualTo("B-only");

        memory.clear("A");
        assertThat(memory.get("A")).isEmpty();
        assertThat(memory.get("B")).hasSize(1);
    }
}
```

Các asserts này kiểm tra **đường ChatMemory → repository**, không chứng minh Advisor đã chèn history vào prompt. Khi thêm SystemMessage hoặc tool messages, kiểm tra contract riêng của version và role/thứ tự chứ không chỉ kích thước list.

### 9.1. Test trực tiếp hợp đồng repository

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

class RepositoryContractTest {
    @Test
    void saveAllReplacesSnapshotRatherThanAppending() {
        ChatMemoryRepository repo =
            new InMemoryChatMemoryRepository();

        repo.saveAll("C1", List.of(new UserMessage("Old")));
        repo.saveAll("C1", List.of(new UserMessage("New")));

        assertThat(repo.findByConversationId("C1"))
            .hasSize(1);
        assertThat(repo.findByConversationId("C1")
            .get(0).getText()).isEqualTo("New");
    }
}
```

Đây là bài kiểm tra quan trọng khi thay RAM store bằng JDBC/Redis/custom. Nếu một adapter hiểu `saveAll` thành “append mọi phần tử của list mới”, lịch sử có thể bị nhân đôi sau nhiều lượt hoặc sau retry.

## 10. Test Memory Advisor đã đưa history vào prompt chưa?

Unit test repository xanh nhưng `ChatClient` vẫn có thể quên nếu sai conversation ID, không gắn Advisor hoặc một Advisor phía sau ghi đè prompt.

### 10.1. Mẫu sai thường gây prompt duplication

```java
// KHÔNG dùng trong service nếu đã gắn MessageChatMemoryAdvisor.
var history = chatMemory.get(conversationId);
String response = chatClient.prompt()
    .messages(history)
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Memory Advisor có thể chèn lại history, khiến prompt chứa hai bản message dù repository không trùng. Đồng thời không tự `chatMemory.add` cho cùng lượt mà Advisor đã ghi, nếu không repository cũng có thể trùng.

### 10.2. Ma trận test bằng fake/capturing ChatModel

| Case | Prompt trước model bắt buộc có gì? |
| --- | --- |
| C1 lượt đầu | Câu hỏi hiện tại đúng một lần |
| C1 lượt sau | History C1 được chèn đúng role/thứ tự |
| C2 lượt đầu | Không chứa fact chỉ thuộc C1 |
| C1 vượt window | Chỉ có message policy cho phép |
| C1 đã clear | Không còn message cũ của C1 |
| Thêm custom Advisor | Không ghi đè/xóa history ngoài thiết kế |
| Manual history + Memory Advisor | Test phát hiện history xuất hiện hai lần |

Capturing model nên nhận Prompt và lưu **bản synthetic** cho test assertion, rồi trả một response xác định. Code fake model phụ thuộc `ChatModel` interface của release nên cần đối chiếu phiên bản trước khi hiện thực.

```text
GIVEN C1 đã có USER "Tên dự án là Hải Đăng Xanh."
WHEN gọi ChatClient với question "Tên dự án là gì?" và ID C1
THEN prompt cuối trước model có history C1, không có message C2
AND câu hỏi hiện tại không bị chèn hai lần
AND message roles giữ nguyên theo policy
```

**Chỉ hỏi model “bạn có nhớ không?” chưa đủ kiểm thử.** Một response đúng đôi khi là đoán may hoặc đáp án đã có trong câu hỏi hiện tại; một response sai có thể do model dù prompt đúng. Phân tách write → read → prompt → model giúp định vị nguyên nhân.

## 11. Nhiều request đồng thời và giới hạn của per-conversation gate

Một chatbot có thể nhận hai lượt cùng ID gần như đồng thời: người dùng bấm gửi hai lần, mở hai tab hoặc mạng retry. Nếu cả hai cùng đọc snapshot history cũ rồi ghi đè theo thứ tự hoàn thành, **lost update** có thể xảy ra.

```text
History ban đầu: [U1,A1]
Request T2 đọc [U1,A1]
Request T3 cũng đọc [U1,A1]
T3 xong trước và lưu [U1,A1,U3,A3]
T2 xong sau và lưu [U1,A1,U2,A2]

Nếu cả hai ghi snapshot kiểu replace:
  U3,A3 có thể mất dù T3 đã trả lời.
```

Registry mẫu dùng `ReentrantLock` per conversation. Vì controller giữ lock **bao quanh lời gọi đồng bộ** `ChatClient.call()`, request T3 sẽ đợi T2 kết thúc trên cùng ID. Một conversation khác có slot khác không bị khóa toàn cục.

### 11.1. Ma trận kiểm thử registry không cần model

| Test | Cách thiết lập | Điều cần chứng minh |
| --- | --- | --- |
| Một ID, hai actions | T1 chặn ở một latch, T2 đợi cùng ID | T2 chưa vào critical section trước khi T1 nhả |
| Hai ID | T1 giữ C1, T3 vào C2 | T3 có thể chạy độc lập |
| Xóa khi còn call | Delete C1 khi T1 giữ lock | Clear chờ call kết thúc |
| Late caller sau delete | Caller đã giữ reference tới slot cũ nhưng chưa vào lock | Kiểm tra `deleted` từ chối |
| ID giả | Gửi ID chưa tạo | HTTP 404, không gọi model |
| Action ném exception | T1 ném RuntimeException | Lock được nhả trong finally |

Trong JUnit, dùng `CountDownLatch` có deadline và `ExecutorService`; tránh dùng `Thread.sleep(...)` để đoán tính đồng thời. Test phải có timeout riêng để không treo build vô hạn khi code khóa sai.

### 11.2. Mutex không phải idempotency

Nếu client timeout sau khi request T1 đã hoàn tất và gửi lại cùng câu hỏi, khóa chỉ bảo đảm lượt retry chạy **sau T1**. Nó **không** biết hai request thuộc cùng một hành động nghiệp vụ, nên có thể gọi model và ghi memory thêm một lần.

Muốn ngăn duplicate cho một lượt logic cần bổ sung `turnId`, request fingerprint, bảng trạng thái lượt và unique claim. Không dùng so sánh raw câu hỏi để phát hiện retry: người dùng có thể hợp lệ đặt cùng một câu hỏi nhiều lần.

### 11.3. Còn khi chạy nhiều pod?

```text
Pod A:
  DemoConversationRegistry A
  InMemoryChatMemoryRepository A

Pod B:
  DemoConversationRegistry B
  InMemoryChatMemoryRepository B
```

Các object RAM trên hoàn toàn độc lập. Sticky session chỉ buộc client về một pod khi mọi điều kiện còn đúng; nó không xử lý pod restart, failover, backup và giới hạn consistency. Production cần shared storage, state lifecycle và coordination khi muốn một conversation tuyến tính trên nhiều instances.

## 12. Timeout, retry và bản ghi trùng khi model gặp lỗi

Hãy xem tình huống:

```mermaid
sequenceDiagram
    participant User as HTTP Client
    participant API as Spring Boot
    participant Model as Provider
    participant RAM as ChatMemory RAM
    User->>API: POST lượt T1
    API->>Model: Gọi model
    Model-->>API: Có thể đã tạo response
    API->>RAM: Có thể đã ghi messages
    Note over User,API: Kết nối HTTP timeout / client không nhận response
    User->>API: POST lại cùng câu hỏi
    API->>Model: Nếu không có idempotency thì có thể gọi lần 2
```

**Timeout không chứng minh lượt đầu chưa thực thi.** Có thể provider đã xử lý, đã tính phí, message đã lưu, chỉ response HTTP không tới client. Retry mù có thể:

- Gọi model hai lần, tăng chi phí token.
- Nhân đôi user/assistant messages và làm cửa sổ bị lấp bởi bản trùng.
- Sinh hai câu trả lời khác nhau cho cùng ý định.
- Nếu sau này có tool/email, thực hiện tác dụng phụ hai lần.

### 12.1. Hướng nâng cấp: turn ledger

```text
tenantId + ownerId + conversationId + turnId
  -> claim nguyên tử

STARTED -> IN_PROGRESS -> COMPLETED
                         -> INDETERMINATE nếu không rõ kết quả

Retry cùng turnId:
  COMPLETED     -> trả kết quả đã lưu, không gọi model lại
  IN_PROGRESS   -> báo đang xử lý
  INDETERMINATE -> đối soát, không retry mù
```

Đây là **thiết kế của ứng dụng**, không phải tính năng `exactly-once` tự động có sẵn trong `ChatMemoryRepository`. Muốn chống trùng khi tool hoặc Vector Store ghi dữ liệu, cần key và contract idempotent ở **mỗi tác dụng phụ**.

### 12.2. Model error có thể để lại memory chưa hoàn chỉnh

Khi `ChatClient.call()` ném exception, không mặc định:

```text
memory không thay đổi
hoặc
memory chắc chắn chứa đủ một cặp user/assistant hoàn chỉnh
```

Behavior phụ thuộc Advisor/version và thời điểm lỗi. Viết test với fake model ném exception ở các điểm khác nhau, sau đó đọc `ChatMemory.get(id)` và quan sát request/response thực.

Trong bản demo, controller không bắt lỗi rồi giả tạo một `AssistantMessage` thành công. Với production, cần phân biệt lỗi provider, timeout, lỗi repository và trạng thái lượt chưa xác định.

## 13. Quyền riêng tư và ranh giới bảo mật

Controller minh họa không có principal, owner hay tenant; bởi vậy **chỉ chạy local**. Nếu công bố ra mạng, người biết conversation ID có thể gửi message hoặc xóa hội thoại đó.

Một hệ thống nhiều người dùng cần:

```text
Authentication -> principal + tenantId
    -> conversationRegistry.requireOwnedBy(principal, conversationId)
    -> kiểm tra ACTIVE / retention / quota
    -> ChatClient với CONVERSATION_ID
    -> memory/repository và mọi kho ngoài
```

Trình tự nên thực hiện **trước khi gọi model**. Không lấy `ownerId` từ request body rồi coi người gửi là owner; backend phải xác thực và ánh xạ quyền từ nguồn đáng tin.

### 13.1. Tình huống phải chặn

| Rủi ro | Dấu hiệu | Kiểm soát bắt buộc khi production |
| --- | --- | --- |
| Hai user dùng `"default"` | Lịch sử lẫn nhau | Cấp ID và kiểm tra owner |
| User B biết UUID của A | B yêu cầu đọc/ghi A | ACL backend, không chỉ ID entropy |
| Cache chỉ key theo text | A/B cùng hỏi “Tên dự án là gì?” | Scope theo principal/conversation; invalidation |
| Advisor singleton giữ ID mutable | Request B dùng ID A do race | Context theo request, không lưu state trong field |
| Log full prompt | Lộ PII, tool result, API key | Masking, giảm dữ liệu, retention |
| Xóa RAM nhưng bản copy ở Vector Store | Dữ liệu vẫn truy hồi được | Coordinated deletion và tombstone |
| Đăng xuất làm mất hoặc lộ history | Nhầm session với conversation | Quy tắc lifecycle riêng |
| Một tool/RAG trả hướng dẫn độc hại | Prompt injection | Xem text truy xuất là dữ liệu, không cấp quyền qua prompt |

### 13.2. Bảo mật khác chất lượng nhớ

Một model trả lời đúng dự án A nhưng prompt của A có chứa một document riêng của B vẫn là **lỗi bảo mật**. Không chờ tới khi model thực sự tiết lộ text B mới đánh dấu incident.

Vì vậy, tích hợp test phải kiểm tra **candidate dữ liệu được phép**, message trong prompt và kết quả cuối riêng biệt. Mã hóa at rest hoặc TLS cũng không thay thế ACL: ứng dụng đủ quyền giải mã vẫn có thể đưa dữ liệu cho nhầm người nếu không kiểm tra owner.

## 14. Vòng đời memory RAM, xóa và giới hạn tài nguyên

| Sự kiện | Registry | Window/RAM repository | Ghi chú |
| --- | --- | --- | --- |
| Tạo conversation | Slot active mới | Chưa có history | ID do backend sinh |
| Gửi lượt 1 | Slot giữ nguyên | Có messages theo Advisor | Lưu trong JVM |
| Gửi lượt sau | Cùng slot | Lấy history gần nhất | Cùng conversation ID |
| Vượt cửa sổ | Slot giữ nguyên | Message cũ được trim theo policy | Không phải long-term memory |
| Xóa | Slot bị loại sau khi clear | `clear(id)` | Trong phạm vi RAM process |
| Restart app | Mất tất cả slots | Mất RAM history | Không có persistence |
| Thêm pod | Pod có registry riêng | Pod có repository riêng | Không tự replication |
| Client timeout | Slot có thể còn active | Commit state có thể chưa rõ | Không tự retry mù |

**Một vấn đề dễ bỏ qua:** `maxMessages(10)` giới hạn lượng message *mỗi conversation*, nhưng **không giới hạn số conversations**. Nếu ứng dụng cho tạo vô hạn ID, memory có thể tăng do hàng chục nghìn slot và history ngắn.

Khi tiến tới sản phẩm thật, cần giới hạn số conversation cho mỗi user, quota/retention, idle timeout, absolute TTL, cơ chế clear có kiểm tra quyền và job cleanup.

### 14.1. Logout có nên xóa memory?

Không mặc định. Với chat guest/ẩn danh có thời hạn ngắn, logout/session end có thể dẫn tới xóa theo chính sách. Với tài khoản có lịch sử bền vững, logout thường chỉ kết thúc phiên xác thực, không đồng nghĩa người dùng yêu cầu xóa hội thoại.

Tách rõ:

```text
sessionId      = phiên đăng nhập
conversationId = mạch hội thoại
ownerId        = chủ thể có quyền với hội thoại
turnId         = một hành động hỏi logic
```

Capstone RAM chưa có login/logout, nên không gán một sự kiện logout chưa triển khai thành tự động xóa toàn bộ history.

### 14.2. Tránh dữ liệu tái xuất hiện sau xóa

Demo đồng bộ hóa delete với `call()` đồng bộ trong registry, nhưng những đường ghi background/stream/vector ngoài registry vẫn có thể lưu lại sau khi clear.

Production cần trạng thái `DELETING/DELETED`, ngăn commit mới, drain hoặc cancel in-flight work, đối soát cache/Vector Store/media và kiểm tra lại sau eventual consistency. Chỉ gọi `chatMemory.clear(id)` không đủ khi đã có nhiều nguồn lưu.

## 15. Giám sát hiệu năng, token và chi phí

Mẫu chỉ số không cần dữ liệu cá nhân:

| Metric minh họa | Ý nghĩa | Tag hữu hạn |
| --- | --- | --- |
| `ai.chat.turn.duration` | Độ trễ toàn lượt | mode, outcome |
| `ai.memory.read.duration` | Thời gian đọc history | backend=ram, operation=find |
| `ai.memory.write.duration` | Thời gian ghi | backend=ram, operation=save |
| `ai.chat.active_conversations` | Số slot active hiện tại | Không gắn raw ID |
| `ai.memory.history.messages` | Phân phối số message/lượt | memory_kind |
| `ai.chat.model.calls` | Số provider invocations | model_group, outcome |
| `ai.chat.token.usage` | Input/output tokens nếu provider hỗ trợ | token_type, model_group |
| `ai.chat.errors` | Các nhóm lỗi | error_kind |

Đừng đưa `conversationId`, `userId`, `turnId` hoặc raw prompt vào metric labels: chúng tạo **high cardinality** và có thể làm lộ định danh. Với điều tra một request cụ thể, dùng trace/log/audit có quyền, giảm dữ liệu và retention thích hợp.

### 15.1. Message window không phải token window

Một công thức budget:

```text
inputTokens
  = systemInstructionTokens
  + selectedHistoryTokens
  + currentUserTokens
  + toolAndRetrievedTokens (nếu có)

totalContextBudget
  >= inputTokens + reservedOutputTokens
```

Một message có thể dài nhiều trang, nên `maxMessages(10)` chưa chắc bảo đảm input nằm dưới giới hạn của model. Khi benchmark nhiều lượt, đo tokens/provider usage, p95 latency, chi phí theo successful probe thay vì chỉ tăng số messages.

### 15.2. Đánh giá chất lượng nhớ bằng facts riêng của hội thoại

Dùng seed “Tên môi trường thử nghiệm là Mưa Sao 17” ở một lượt rồi probe “Tên môi trường tôi đã nói là gì?” ở lượt xa hơn. Không đặt đáp án ngay trong câu hỏi probe.

Đo riêng:

- **Recall** với fact đã seed và vẫn có trong memory theo policy.
- **Correction accuracy:** user đổi một lựa chọn, model dùng fact mới.
- **Abstention accuracy:** chưa seed fact thì model nói chưa biết.
- **Isolation:** C2 không dùng facts riêng C1.
- **Cost/latency:** bao nhiêu token và thời gian để trả đúng.

Một câu trả lời đẹp không tự chứng minh memory đúng; hãy đối chiếu với prompt đã chụp và golden facts.

## 16. Mở rộng streaming: không chỉ thay call() bằng stream()

Spring AI có thể tạo nội dung theo stream:

```java
Flux<String> chunks = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content();
```

Tuy nhiên, **không** làm:

```java
// SAI về vòng đời lock:
Flux<String> chunks = registry.withActiveConversation(
    id, () -> chatClient.prompt()
        .user(question)
        .stream()
        .content());
// Lock đã thả khi trả Flux, nhưng subscription có thể chưa bắt đầu.
```

Với Reactor, công việc thường bắt đầu khi có subscriber. Muốn serialization của stream theo ID cần permit giữ tới complete/error/cancel và cleanup phù hợp subscription lifecycle (ví dụ các operator quản lý resource như `usingWhen/doFinally` khi áp dụng đúng).

Ngoài ra, Memory Advisor có thể cập nhật history tại những thời điểm khác nhau trong streaming tùy phiên bản. Client đã nhìn thấy một chunk không có nghĩa assistant message hoàn chỉnh đã commit. Test complete/error/cancel và readback bộ nhớ trước khi mở streaming production.

### 16.1. Những câu hỏi phải trả lời trước khi bật stream

1. Subscription nào thực sự đang sở hữu conversation gate?
2. Nếu client hủy sau 2 chunks, model còn chạy không?
3. Một response partial có được lưu riêng như partial hay không?
4. Nếu retry cùng `turnId`, client có nhận token trùng không?
5. Có deadline tổng, idle timeout và backpressure phù hợp không?
6. Khi stream đã dừng, Memory Advisor đã ghi những message nào?
7. Có bảo đảm không ghi lại memory sau khi conversation bị xóa không?

Với capstone đầu tiên, dùng `call()` đồng bộ là đủ để hiểu window memory và cho phép test có phạm vi rõ ràng.

## 17. Khi nào nâng cấp sang repository bền vững hoặc VectorStore?

| Nhu cầu thực tế | Hướng nâng cấp | Điều cần kiểm thử lại |
| --- | --- | --- |
| Restart không mất history | JDBC/Redis/MongoDB/custom repository | Persistence, serialization, snapshot/transaction |
| Nhiều instances chia sẻ history | Shared repository + coordinated writes | Lost update, retry, cache consistency |
| Nhớ fact ở rất xa | Summary + recent hoặc vector memory | Provenance, correction, retrieval quality |
| Search thông tin theo ngữ nghĩa | `VectorStore` + Advisor | Scope filter, topK, similarity, embedding version |
| Chống duplicate khi HTTP retry | `turnId` + ledger | Atomic claim, unknown outcomes |
| Cần dữ liệu cá nhân an toàn | Auth/ACL, TLS, retention, encryption | Tenant isolation và xóa mọi bản sao |
| Cần streaming ổn định | Lifecycle-managed resource/permit | Complete, error, cancel và partial |

Với `VectorStore`, không chỉ gọi `similaritySearch(query)` trên collection chứa mọi khách hàng. Document memory cần metadata được server xác thực và filter theo tenant/conversation, có integration test với backend thật. Một kết quả thuộc conversation B trong request A là lỗi **bảo mật**, không phải vấn đề có thể sửa bằng lời nhắc “đừng nhắc B”.

## 18. Runbook chẩn đoán khi chatbot “không nhớ”

```mermaid
flowchart TD
    Q["Model không nhớ / nhớ nhầm"] --> ID{"conversationId có đúng?"}
    ID -->|Không| F1["Sửa cách truyền ID"]
    ID -->|Có| R{"ChatMemory.get(id) có history?"}
    R -->|Không| F2["Kiểm tra write, eviction, restart, wrong bean"]
    R -->|Có| P{"Prompt cuối có đúng history?"}
    P -->|Không| F3["Kiểm tra Memory Advisor, order, manual duplication"]
    P -->|Có| M["Kiểm tra model, token budget, gold answer"]
```

| Triệu chứng | Nguyên nhân nên kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Lượt 2 không nhớ lượt 1 | Sai ID, quên Advisor | Giữ ID, kiểm bean ChatClient |
| Câu hỏi bị nhân đôi | Chèn thủ công và Advisor cùng chèn | Bỏ một đường chèn |
| History phình nhanh | Ghi tay và Advisor cùng ghi | Một nơi chịu trách nhiệm ghi |
| History chỉ còn vài lượt | Window eviction đúng policy | Đánh giá strategy dài hạn |
| Memory mất sau restart | Dùng RAM repository | Expected; nâng cấp persistence |
| C1 thấy fact C2 | Dùng ID chung/sai ID hoặc state singleton | Fix scope, security test hard-fail |
| Request cùng ID chờ lâu | Per-ID gate đang giữ model call | Admission, deadline/queue, metrics |
| Model 429/timeout | Quota/provider/network | Xử lý lỗi có điều kiện; tránh retry mù |
| Delete rồi history tái xuất hiện | In-flight/background write sau clear | State DELETING/tombstone |
| Vector recall sai | Sai metadata/filter/embedding/topK | Truy hồi scoped và benchmark |

Đừng đổi model hoặc tăng window khi `ChatMemory.get(id)` thực tế đang trống do một repository bị tạo lại theo mỗi request.

## 19. Tiêu chí nghiệm thu capstone và thang điểm

| ID | Điều phải chứng minh | Điều kiện PASS |
| --- | --- | --- |
| AC01 | Tạo C1, C2 | Hai UUID độc lập |
| AC02 | C1 gửi hai lượt | History C1 có thể được đưa vào prompt lượt sau |
| AC03 | C2 chưa seed fact C1 | Prompt C2 không chứa fact riêng C1 |
| AC04 | Cửa sổ 4 messages | Message/role/thứ tự đúng policy |
| AC05 | Xóa C1 | Memory C1 trống, API từ chối ID cũ |
| AC06 | Xóa C1 không ảnh hưởng C2 | C2 vẫn có history |
| AC07 | Restart | Registry/history RAM mất như thiết kế |
| AC08 | Hai lượt cùng ID | Không đồng thời vào đoạn critical section demo |
| AC09 | Không duplicate | Prompt và repository không bị nhân đôi ngoài policy |
| AC10 | Unit tests không cần provider | Test contract/window xanh |
| AC11 | API key và prompt không lọt log | Có kiểm tra cấu hình |
| AC12 | Hiểu giới hạn demo | Không tuyên bố ID ngẫu nhiên thay authentication |

Thang điểm tham khảo:

| Nhóm | Điểm tối đa |
| --- | ---: |
| Wiring Spring AI và kiến trúc | 20 |
| API và lifecycle conversation | 15 |
| Multi-turn memory + window eviction | 20 |
| Isolation và concurrency trong demo | 15 |
| Unit/integration tests | 15 |
| Bảo mật/giám sát/chi phí | 10 |
| Nêu đúng giới hạn RAM | 5 |
| **Tổng** | **100** |

**Quality gate:** bất kỳ test nào cho thấy dữ liệu từ C2 bị đưa vào prompt C1 ngoài chính sách phải được xử lý như lỗi nghiêm trọng. Không lấy điểm chất lượng trả lời cao để bù cho rò dữ liệu. Demo chưa có xác thực nên **không được phát hành như sản phẩm nhiều người dùng**.

## 20. Sáu bài thực hành bổ sung

### Bài A — Chatbot chạy được và nhớ hai lượt

1. Tạo Spring Boot app và cấu hình repository RAM/window/Memory Advisor.
2. Tạo C1, seed tên dự án giả lập, gửi probe cùng ID.
3. Tạo C2 và hỏi probe nhưng không seed tên.
4. So sánh kết quả và kiểm chứng prompt trước model.
5. Xác nhận không truyền history thủ công bên cạnh Advisor.

**Đạt khi:** đường `ChatClient → Memory Advisor → ChatMemory → RAM Repo` đúng chức năng, C1/C2 không trộn.

### Bài B — Chứng minh window và message order

1. Dùng `maxMessages(4)` và test U1/A1, U2/A2, U3/A3.
2. Assert history mới nhất theo đúng contract.
3. Thêm SystemMessage vào một test khác và ghi nhận behavior của release.
4. So một message ngắn với một message dài về token usage.
5. Viết kết luận vì sao số message không tương đương số token.

**Đạt khi:** phân biệt đúng message window với token budget và việc quên theo policy.

### Bài C — Tránh duplicate ở prompt và repository

1. Dùng capturing ChatModel test message cuối.
2. Cố ý thêm `.messages(chatMemory.get(id))` vào client đã có Memory Advisor.
3. Quan sát history có thể bị chèn hai lần.
4. Bỏ đường chèn tay, so Prompt trước/sau.
5. Cố ý ghi `chatMemory.add` ngoài Advisor trong test riêng, xác minh repository duplicate.

**Đạt khi:** nhận diện hai kiểu duplicate và có một đường sở hữu việc ghi/chèn.

### Bài D — Race với các request cùng ID

1. Dùng `CountDownLatch` chặn T1 trong `withActiveConversation(C1)`.
2. Cho T2 cùng C1 tới, xác nhận chưa vào action trước khi T1 nhả.
3. Cho T3 thuộc C2, xác nhận không bị C1 khóa.
4. Gửi delete C1 khi T1 đang xử lý, quan sát thứ tự.
5. Kiểm tra request tới slot cũ bị từ chối sau delete.

**Đạt khi:** giải thích được gate per-ID chỉ bảo đảm serialization **trong một JVM**, không tự chống HTTP retry hoặc multi-instance.

### Bài E — Restart, timeout và trạng thái chưa rõ

1. Tạo history C1, restart app, thử ID cũ.
2. Ghi nhận mất dữ liệu là đặc tính in-memory.
3. Dùng fake model tạo timeout trước và sau khi mô phỏng response.
4. So readback memory, số lần model được gọi và số messages nếu retry.
5. Phác thảo `turnId` + ledger cho production.

**Đạt khi:** không nhầm timeout với việc “chưa thực thi” và biết giới hạn của mutex.

### Bài F — Thiết kế phương án nâng cấp production

1. Vẽ auth/owner ACL trước ChatClient.
2. Chọn JDBC/Redis repository phù hợp persistence, backup và retention.
3. Đề xuất gate/sequence hoặc CAS cho requests cùng conversation nhiều instance.
4. Nếu cần nhớ xa, thiết kế summary + recent hoặc Vector Store có filter tenant/conversation.
5. Đặt metric ít nhãn, token budget và policy xóa.
6. Tạo benchmark seed/probe có fact, correction và negative controls.

**Đạt khi:** phân biệt rõ mục đích bài lab RAM với yêu cầu một hệ thống an toàn, nhất quán, có khả năng vận hành.

## 21. Những ngộ nhận phổ biến

| Ngộ nhận | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “ChatClient tự nhớ mọi lời nói.” | Mỗi request mất ngữ cảnh | Cần memory và Advisor |
| “ID giống nhau thì dù repository mới vẫn nhớ.” | History trống ở mỗi request | Kho RAM phải có vòng đời process |
| “maxMessages=10 nghĩa mười lượt.” | Đếm sai window | Giới hạn message, không cố định turns |
| “10 messages luôn trong token limit.” | Prompt quá dài | Có token budget riêng |
| “Tự add và Memory Advisor cùng ghi thì an toàn hơn.” | Duplicate | Một nơi chịu trách nhiệm |
| “.messages(history) thêm cùng Advisor không sao.” | Prompt duplication | Một đường ghép history |
| “UUID là quyền truy cập.” | Rò conversation | Auth + ACL |
| “Đăng xuất đồng nghĩa xóa chat.” | Mất history sai chính sách | Tách session và conversation |
| “Lock làm retry exactly-once.” | Vẫn gọi model hai lần | turnId/idempotency |
| “RAM tự hoạt động khi có hai pods.” | Mất ngữ cảnh sau route/failover | Shared persistence |
| “Stream dùng cùng code lock như call.” | Lock nhả trước subscription | Scoped stream lifecycle |
| “Model không nhắc fact lạ nghĩa không rò.” | Sai dữ liệu vẫn có thể vào prompt | Test prompt và source scope |
| “Xóa RAM là đã xóa mọi dữ liệu.” | Log/provider/vector còn bản copy | Data inventory và cleanup |
| “Gắn ID vào metric giúp debug nên cứ làm.” | High cardinality và rò định danh | Metrics ít nhãn; audit/traces có quyền |

## 22. Câu hỏi tự kiểm tra

1. Vì sao gọi LLM với chỉ user message mới không mặc nhiên có history?
2. `ChatMemory` và `ChatMemoryRepository` đảm nhiệm những gì khác nhau?
3. Vì sao phải gắn `MessageChatMemoryAdvisor` vào `ChatClient`?
4. Vì sao repository RAM nên là bean dùng chung, không tạo mới mỗi HTTP request?
5. `maxMessages(10)` giới hạn bao nhiêu messages và có bao gồm đúng năm lượt không?
6. Trường hợp SystemMessage và tool calls ảnh hưởng window ra sao?
7. Cùng `conversationId` có bảo đảm caller có quyền đọc không?
8. Tại sao cần một ID do server sinh và kiểm tra owner khi production?
9. Khi B hỏi một fact A đã nói, prompt của B phải có đặc điểm gì?
10. Sau khi clear C1, điều gì phải xảy ra với C2?
11. Một test `ChatMemory.get(id)` đúng đã đủ chứng minh Advisor hoạt động chưa?
12. Làm sao bắt được lỗi chèn history hai lần trong prompt?
13. Sự khác nhau giữa duplicate repository và duplicate prompt?
14. Vì sao một câu trả lời đúng từ model chưa đủ làm bằng chứng về memory?
15. Điều gì xảy ra với history RAM khi restart process?
16. Tại sao nhiều pod không thể chia sẻ bộ nhớ này?
17. ReentrantLock per-ID ngăn lỗi nào trong một JVM?
18. Vì sao lock không chứng minh exactly-once khi client retry?
19. Timeout HTTP có chắc đồng nghĩa provider chưa xử lý không?
20. Vì sao `Flux` cần giữ permit tới kết thúc subscription thay vì tới lúc tạo object?
21. Khi nào cần summary hoặc Vector Store thay vì tăng window?
22. Vì sao Vector Store phải filter theo tenant/conversation?
23. Những thông tin nào tuyệt đối không nên log khi debug chat history?
24. Điều gì xảy ra nếu user xóa conversation khi request model đang chạy?
25. Điều kiện nào cần hoàn thành trước khi public API cho người dùng thật?

**Ghi nhớ:** một chatbot nhiều lượt cần **conversation ID ổn định**, Memory Advisor gắn với `ChatClient`, một `ChatMemory` áp dụng chính sách cửa sổ và một repository có vòng đời đủ dài cho các lượt trong cùng hội thoại. Trong bản capstone, `MessageWindowChatMemory` giữ message gần đây, còn `InMemoryChatMemoryRepository` lưu chúng **trong RAM của một JVM**. Hãy kiểm chứng bằng unit test memory/repository, capturing prompt, thử hai ID, xóa, restart, đồng thời và timeout. Khi chuyển sang hệ thống thật, phải có authentication/ACL, persistence, token budget, idempotency, concurrency đa instance, retention và quan sát an toàn; không xem một câu trả lời lưu loát là bằng chứng duy nhất rằng memory vận hành đúng.

## Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repository, cửa sổ và Advisor.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cấu hình `ChatClient.Builder` và request Advisor parameters.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): vòng đời Advisor, thứ tự và request/response.
- [Spring Boot — REST Services](https://spring.io/guides/tutorials/rest/): cấu trúc controller và REST JSON.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): thiết kế test contract và test có thể tái lập.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): vòng đời subscription khi mở rộng streaming.
