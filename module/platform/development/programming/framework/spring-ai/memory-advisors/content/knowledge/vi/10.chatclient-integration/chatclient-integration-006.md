# Chia sẻ ChatClient an toàn giữa nhiều người dùng

## 1. Mục tiêu và tình huống thực tế

Một dịch vụ chatbot Spring Boot có thể phục vụ hàng nghìn người dùng bằng **một bean `ChatClient`**. Lợi ích là dùng chung cấu hình mô hình, system prompt và chuỗi advisor, thay vì tạo một client mới cho từng HTTP request. Điều quan trọng là **lịch sử hội thoại phải thuộc đúng người dùng và đúng cuộc hội thoại**, ngay cả khi nhiều request chạy đồng thời trên cùng ứng dụng.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chương **Tích hợp ChatClient** này tập trung vào ranh giới giữa cấu hình dùng chung và trạng thái riêng của từng request. Sau bài học, bạn có thể:

- Giải thích vì sao có thể dùng chung một `ChatClient` được cấu hình sẵn cho nhiều người dùng.
- Đưa câu hỏi, `conversationId` và các tham số advisor vào **từng lần gọi `prompt()`**, tránh giữ thông tin người dùng trong cấu hình toàn cục.
- Gắn một conversation với danh tính đã xác thực và kiểm tra quyền sở hữu trước khi đọc hoặc ghi memory.
- Phân biệt tính độc lập giữa các conversation với vấn đề **hai request đồng thời cập nhật cùng một conversation**.
- Kết hợp `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, bộ nhớ theo cửa sổ và bộ nhớ ngữ nghĩa mà không làm lộ dữ liệu giữa các tenant.
- Chọn repository dùng chung khi scale nhiều instance, đồng thời thiết kế kiểm thử quyền riêng tư, chi phí và độ nhất quán.

**Lưu ý phiên bản:** Ví dụ chính dùng `ChatMemory`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` theo Spring AI 1.1.x/2.0.x. Từ **Spring AI 2.1.0**, nhóm `ChatMemory` và các advisor liên quan bị đánh dấu *deprecated* và dự kiến bỏ ở 3.0.0; Spring AI hướng đến **Session Memory**. Cách xác thực người dùng, cấp phát conversation và phân quyền vẫn cần thiết khi chuyển API.

## 2. Thành phần nào dùng chung và thành phần nào thuộc request?

Một `ChatClient` được tạo qua `ChatClient.Builder` chủ yếu mang **cấu hình dùng chung**. Spring AI tự cấu hình `ChatClient.Builder` dạng *prototype* khi có `ChatModel` phù hợp; mỗi điểm inject có thể nhận một builder riêng. Ứng dụng thông thường có thể gọi `build()` một lần trong bean `@Configuration` và inject `ChatClient` đó vào service/controller.

| Thành phần | Phạm vi nên dùng | Lưu ý |
| --- | --- | --- |
| `ChatModel`, `ChatClient` đã build | Dùng chung trong ứng dụng khi cấu hình và dependency phù hợp | Client có thể khởi tạo một request spec mới mỗi lần `prompt()`. |
| `ChatClient.Builder` | Dùng để tạo/cấu hình client, thường ở startup | Builder thay đổi cấu hình; không đặt logic thay đổi builder cho từng người dùng trên một biến dùng chung. |
| `MessageChatMemoryAdvisor` | Có thể đăng ký trong `defaultAdvisors` của client dùng chung | Advisor đọc ID từ context của **từng lần gọi**, không cố định một ID cho mọi người. |
| `ChatMemory`, `ChatMemoryRepository` | Bean dùng chung để phục vụ nhiều ID | Dữ liệu tách theo `conversationId` và khả năng của repository; tự nó không kiểm tra chủ sở hữu. |
| `ChatClient.ChatClientRequestSpec` từ `prompt()` | Một yêu cầu cụ thể | Chứa text, options, advisor parameters và tool registrations của request đó. |
| `conversationId` nội bộ | Một cuộc hội thoại cụ thể | Phải được máy chủ gắn với người dùng/tenant đã xác thực. |
| Danh tính, quyền truy cập và câu hỏi | Một HTTP request | Lấy từ security context đã xác thực, không từ một trường có thể giả mạo trong body. |

Sơ đồ tổng quan:

```mermaid
flowchart TD
  A["User A: request / conversation A"] --> G["Xác thực + kiểm tra quyền"]
  B["User B: request / conversation B"] --> G
  G --> R["Chọn memory key nội bộ theo chủ sở hữu"]
  R --> C["Cùng một ChatClient bean"]
  C --> D["MessageChatMemoryAdvisor"]
  D --> M["ChatMemory"]
  M --> K[("ChatMemoryRepository dùng chung")]
  K --> A1["Lịch sử conversation A"]
  K --> B1["Lịch sử conversation B"]
  C --> L["ChatModel"]
```

**Dùng chung `ChatClient` không tự động có nghĩa là dùng chung lịch sử.** Việc tách biệt phụ thuộc vào ID được truyền vào advisor, backend lưu trữ và kiểm tra quyền của ứng dụng. Ngược lại, tạo một `ChatClient` riêng cho mỗi người dùng **không thay thế** được phân quyền nếu các client vẫn ghi vào cùng một memory key.

## 3. Hai cách thiết kế dễ làm lẫn dữ liệu

### Lỗi 1: Dùng một ID cho mọi người

```java
// SAI: tất cả người dùng cùng đọc/ghi một luồng lịch sử.
String answer = chatClient.prompt()
        .user(userQuestion)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, "default"))
        .call()
        .content();
```

Nếu user A nói “Mã đơn của tôi là A123” rồi user B hỏi “Mã đơn tôi là gì?”, advisor có thể nạp lịch sử của A vào prompt của B. Đây là lỗi **rò rỉ ngữ cảnh**, không chỉ là giảm chất lượng câu trả lời.

Các bản Spring AI mới **không còn** `ChatMemory.DEFAULT_CONVERSATION_ID`: `MessageChatMemoryAdvisor` yêu cầu `ChatMemory.CONVERSATION_ID` tường minh và sẽ báo lỗi nếu thiếu. Tuy nhiên, tự truyền chuỗi hằng `"default"` vẫn là sai về bảo mật dù code có thể chạy.

### Lỗi 2: Ghi thông tin người dùng vào biến dùng chung

```java
// SAI: biến trạng thái request nằm trong một singleton service.
@Service
class UnsafeChatService {
    private final ChatClient chatClient;
    private String currentConversationId;

    UnsafeChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String ask(String conversationId, String question) {
        this.currentConversationId = conversationId;
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        this.currentConversationId))
                .call()
                .content();
    }
}
```

Hai thread có thể xen kẽ như sau: A gán `currentConversationId = "A"`, B gán `"B"`, rồi A đọc biến sau khi B đã thay đổi. Kết quả là request A vô tình dùng ID B. Việc gắn `volatile` hay dùng `AtomicReference` **không** sửa lỗi thiết kế: vẫn chỉ có một ô nhớ chứa ID cuối cùng cho tất cả request.

Giải pháp là để `conversationId` trong **biến cục bộ** của lời gọi và chỉ truyền nó vào request spec vừa tạo. Tránh lưu request spec, `Authentication` hoặc dữ liệu theo user trong field mutable của singleton advisor/service.

## 4. Cấu hình một `ChatClient` dùng chung

Giả sử ứng dụng Spring Boot đã có starter `ChatModel` và `ChatClient.Builder` được tự cấu hình. Khai báo một `ChatClient` và một `ChatMemory` rõ ràng:

```java
package com.example.multiuser;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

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
                .defaultSystem(
                        "Bạn là trợ lý học Java. Trả lời rõ và đúng phạm vi.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Các bean trên được chia sẻ cho tất cả request. Trong cấu hình Spring AI có starter memory phù hợp, `ChatMemoryRepository` in-memory có thể được cung cấp mặc định nếu chưa khai báo repository khác. Nó phù hợp để học và kiểm thử nhưng không bền qua restart và không được chia sẻ giữa nhiều instance. Khi triển khai thật, thay bằng repository dùng chung như JDBC nếu cần giữ lịch sử qua deployment.

Những gì **có thể dùng chung** là system prompt chung và cấu hình advisor. Những gì **không được cố định** trong bean là `conversationId`, câu hỏi, token đăng nhập, định danh tenant, tham số lọc Vector Store và các quyền riêng của request.

## 5. Bảo vệ conversation: ID công khai và memory key nội bộ

`ChatMemoryRepository` nhận `conversationId` như một khóa lưu/đọc; nó **không biết** ID đó thuộc user nào. Nếu HTTP client tự gửi một ID bất kỳ và server chuyển thẳng ID đó vào advisor, một người có thể đoán hoặc lấy được ID người khác và yêu cầu hệ thống đọc lịch sử không thuộc quyền.

Một thiết kế an toàn sử dụng hai loại định danh:

| Định danh | Ai tạo / quản lý? | Mục đích |
| --- | --- | --- |
| `publicConversationId` | Máy chủ cấp phát và gửi cho ứng dụng khách; nên khó đoán như UUID ngẫu nhiên | Chọn hội thoại trong API và giao diện. |
| `memoryKey` | Máy chủ sinh và lưu cùng bản ghi conversation | Khóa nội bộ dùng với `ChatMemory.CONVERSATION_ID`, không cần lộ ra ngoài. |
| `ownerSubject`, `tenantId` | Lấy từ danh tính đã xác thực và bản ghi server-side | Kiểm tra quyền trước khi trả `memoryKey`. |

Ví dụ một bảng **PostgreSQL** dùng để ánh xạ chủ sở hữu:

```sql
CREATE TABLE ai_conversation (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_subject VARCHAR(256) NOT NULL,
    memory_key VARCHAR(80) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_ai_conversation_owner
    ON ai_conversation (tenant_id, owner_subject);
```

Khi tạo conversation, server sinh `id = UUID.randomUUID()` và `memory_key = UUID.randomUUID().toString()` rồi insert bản ghi với `tenant_id` và `owner_subject` lấy từ identity hợp lệ. Mỗi cuộc hội thoại có **memory key khác nhau**, kể cả khi cùng một user tạo nhiều conversation.

Khi truy cập, server tìm khóa bằng **cả ba điều kiện**: `id`, `tenant_id`, `owner_subject`. Không tìm theo `id` rồi mới hy vọng logic ở tầng model phân quyền. Bản ghi không có hoặc không thuộc người dùng nên trả `404 Not Found` hoặc thông báo từ chối thích hợp theo chính sách của hệ thống, tránh để lộ sự tồn tại của conversation người khác.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as API + Spring Security
    participant O as Conversation ownership DB
    participant C as Shared ChatClient
    participant M as Memory repository
    U->>S: POST publicConversationId + message
    S->>S: Kiểm tra token / user / tenant
    S->>O: Tìm id AND tenant AND owner
    alt Không có quyền
        O-->>S: Không có kết quả
        S-->>U: 404/403
    else Được phép
        O-->>S: memoryKey nội bộ
        S->>C: prompt().user().advisors(memoryKey)
        C->>M: Đọc/ghi theo memoryKey
        M-->>C: Lịch sử đúng conversation
        C-->>U: Nội dung trả lời
    end
```

Thiết kế này cần **database ánh xạ chủ sở hữu** bên cạnh kho chat memory. Có thể dùng một database cho cả hai loại dữ liệu với schema/bảng riêng; `ChatMemoryRepository` không tự cung cấp chức năng quản lý hội thoại và phân quyền.

## 6. Ví dụ REST API nhận danh tính đã xác thực

Ví dụ dưới đây minh họa ứng dụng sử dụng Spring Security OAuth2 Resource Server, JWT đã được xác minh chữ ký/issuer/audience theo cấu hình của dự án và một `ChatMemoryRepository` đã được cấu hình. Giả sử identity provider có claim `tenant_id`; đây là **quy ước của ứng dụng**, không phải claim bắt buộc của mọi JWT.

Với Gradle Groovy DSL, các dependency thường cần (phiên bản do Spring Boot BOM và Spring AI BOM tương thích quản lý):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
```

`application.yml` (lấy tất cả bí mật qua environment/secret manager):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${JWT_ISSUER_URI}
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Trong môi trường thật, phải kiểm tra **audience**, phạm vi token, cách ánh xạ tenant đáng tin cậy và các quy tắc truy cập bằng cấu hình Spring Security/authorization server. Phần code dưới đây chỉ tập trung vào chọn conversation trước khi gọi `ChatClient`; nó **không thay thế toàn bộ cấu hình bảo mật** của dự án.

### 6.1. Đọc `memoryKey` từ bản ghi mà user được quyền sử dụng

```java
package com.example.multiuser;

import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.web.server.ResponseStatusException;

@Repository
public class ConversationAccess {

    private final JdbcTemplate jdbc;

    public ConversationAccess(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String requireMemoryKey(
            String tenantId, String ownerSubject, UUID publicId) {

        String key = jdbc.query(
                """
                SELECT memory_key
                  FROM ai_conversation
                 WHERE id = ?
                   AND tenant_id = ?
                   AND owner_subject = ?
                """,
                rs -> rs.next() ? rs.getString("memory_key") : null,
                publicId, tenantId, ownerSubject);

        if (key == null) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Không tìm thấy hội thoại");
        }
        return key;
    }
}
```

Câu SQL này lấy `tenantId` và `ownerSubject` từ danh tính **đã xác thực**, không từ body. Nếu UUID tồn tại nhưng thuộc về user khác, truy vấn vẫn không trả `memoryKey`. `JdbcTemplate` dùng tham số bind, tránh nối chuỗi SQL từ đầu vào.

### 6.2. Service dùng chung `ChatClient`, truyền ID theo lời gọi

```java
package com.example.multiuser;

import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    public ChatService(ChatClient chatClient, ConversationAccess access) {
        this.chatClient = chatClient;
        this.access = access;
    }

    public String ask(
            String tenantId, String ownerSubject, UUID publicId,
            String question) {

        // Phân quyền trước khi advisor có thể đọc hoặc ghi memory.
        String memoryKey = access.requireMemoryKey(
                tenantId, ownerSubject, publicId);

        // Mỗi lần prompt() có request spec và context riêng.
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, memoryKey))
                .call()
                .content();
    }
}
```

Không có biến `currentUser`, `currentTenant` hay `currentConversationId` trong field của `ChatService`. Hai HTTP request có thể cùng dùng `chatClient` nhưng truyền **hai `memoryKey` khác nhau** vào hai request spec khác nhau.

### 6.3. Controller lấy user và tenant từ JWT

```java
package com.example.multiuser;

import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final ChatService chats;

    public ChatController(ChatService chats) {
        this.chats = chats;
    }

    public record AskRequest(UUID conversationId, String message) {}
    public record AskReply(String answer) {}

    @PostMapping("/messages")
    public AskReply ask(
            @AuthenticationPrincipal Jwt jwt,
            @RequestBody AskRequest input) {

        if (jwt == null || jwt.getSubject() == null
                || jwt.getSubject().isBlank()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN, "Thiếu tenant hợp lệ");
        }

        if (input == null || input.conversationId() == null
                || input.message() == null
                || input.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "conversationId và message không được để trống");
        }

        return new AskReply(chats.ask(
                tenantId, jwt.getSubject(),
                input.conversationId(), input.message()));
    }
}
```

Endpoint `/api/chat/messages` phải được bảo vệ bởi Spring Security Resource Server với JWT đã xác thực; `@AuthenticationPrincipal` không tự cấu hình cơ chế xác thực. Tên claim `tenant_id` và quyền tương ứng phải được chuẩn hóa ở identity provider/ứng dụng. Không chấp nhận trường `tenantId` hay `userId` do client tự thêm vào JSON để thay thế identity.

Ví dụ HTTP:

```http
POST /api/chat/messages
Authorization: Bearer <access-token-of-current-user>
Content-Type: application/json

{
  "conversationId": "0252722f-8e88-4ad5-ab23-f4572794b82c",
  "message": "Tôi đang học Spring AI. Hãy ghi nhớ điều đó."
}
```

Chỉ dùng ID đã được **server tạo trước đó** cho người dùng hiện tại; endpoint tạo conversation và chính sách xác thực không nằm trong phạm vi ví dụ. Câu truy vấn quyền sở hữu sẽ từ chối UUID chưa tồn tại hoặc không thuộc user/tenant hiện hành.

## 7. Tính độc lập giữa người dùng và rủi ro khi ghi đồng thời

Có hai kiểu đồng thời cần phân biệt:

| Tình huống | `ChatClient` dùng chung | Memory cần xử lý |
| --- | --- | --- |
| User A và user B hỏi cùng lúc, ID khác nhau | Có thể tạo hai request spec riêng và xử lý độc lập | Repository trả lịch sử của từng ID; không để advisor tùy chỉnh dùng biến mutable chung. |
| User A mở hai conversation cùng lúc | Một client dùng chung | Mỗi conversation có memory key riêng; không gom hai hội thoại chỉ vì cùng chủ sở hữu. |
| Hai tab cùng cập nhật **một** conversation | Một client dùng chung | Nguy cơ hai lượt đọc cùng snapshot rồi ghi đè; cần quy tắc tuần tự hóa hoặc kiểm soát xung đột. |
| Hai pod phục vụ cùng conversation | Mỗi pod có client riêng, không sao | Repository phải dùng chung và có chiến lược consistency cho cùng ID. |

**`ChatClient` dùng chung không bảo đảm hai request ghi cùng một conversation sẽ có thứ tự hợp lý.** Với `MessageWindowChatMemory`, thao tác thêm thường gồm đọc danh sách hiện tại, thêm message, cắt cửa sổ, rồi gọi `ChatMemoryRepository.saveAll`. Hai request đồng thời có thể xảy ra:

```text
T0: Memory ID X = [U1, A1]
T1: Request R2 đọc [U1, A1]
T2: Request R3 đọc [U1, A1]
T3: R2 ghi [U1, A1, U2, A2]
T4: R3 ghi [U1, A1, U3, A3]
=> R2 có thể bị mất trong snapshot cuối dù đã nhận phản hồi.
```

Thậm chí nếu database đảm bảo mỗi `saveAll` chạy trong transaction, **tổng chuỗi đọc–sửa–ghi** tại tầng memory vẫn có thể không nguyên tử. Có thể giải quyết bằng:

1. Tuần tự hóa các lượt theo `memoryKey`, không chặn conversation của người dùng khác.
2. Khi có nhiều pod, dùng queue hoặc cơ chế lock/version phân tán; `synchronized` trong một JVM không đủ.
3. Xác định thứ tự trước khi gọi LLM, kiểm soát retry và timeout để tránh một lượt được ghi hai lần.
4. Đặt giới hạn số lượt cùng lúc cho một conversation; trả trạng thái đang xử lý hoặc xếp hàng theo thiết kế giao diện.

Không dùng một lock toàn cục cho mọi conversation nếu không cần thiết, vì nó khiến các user độc lập phải chờ nhau.

## 8. Một repository cho nhiều instance và giới hạn của memory window

`InMemoryChatMemoryRepository` giữ dữ liệu trong RAM của từng tiến trình. Khi ứng dụng khởi động lại hoặc load balancer chuyển request sang pod khác, một `conversationId` có thể trả về lịch sử rỗng hoặc khác nhau.

```mermaid
flowchart TD
    U["User với conversation đã xác thực"] --> LB["Load balancer"]
    LB --> P1["Pod A: ChatClient + Advisor"]
    LB --> P2["Pod B: ChatClient + Advisor"]
    P1 --> D[("JDBC ChatMemoryRepository dùng chung")]
    P2 --> D
```

Với JDBC repository chia sẻ, cả hai pod đọc cùng kho và có thể giữ ngữ cảnh qua restart của một pod. Cần cùng schema, connection credentials và quy tắc memory key; đồng thời thử các tình huống cập nhật đồng thời. JDBC Chat Memory API cũ **không lưu đầy đủ tool-call/tool-response messages**; nếu cần transcript công cụ đầy đủ, nên đánh giá Session Memory với `JdbcSessionRepository`.

`MessageWindowChatMemory.maxMessages(12)` chỉ giới hạn **số message của một conversation**, không giới hạn token, không bảo đảm lưu toàn bộ lịch sử và không đặt trần cho số conversation trong kho. Một user gửi tài liệu dài có thể khiến prompt rất lớn dù chỉ có vài message. Nên giới hạn độ dài request, số lượt đồng thời, dữ liệu được khôi phục và ngân sách token; theo dõi usage từ provider.

## 9. Kết hợp bộ nhớ ngữ nghĩa mà vẫn tách đúng tenant

`VectorStoreChatMemoryAdvisor` có thể truy xuất những thông điệp hoặc nội dung liên quan theo ngữ nghĩa, bổ sung cho bộ nhớ ngắn hạn. Nhưng truy vấn vector thường **không hoạt động tự động theo quyền sở hữu của `ChatMemoryRepository`**. Khi dùng vector store chung:

- Mỗi document/chunk cần gắn metadata đáng tin cậy như `tenantId`, `ownerSubject`, `conversationId` nội bộ, chính sách thời hạn lưu.
- Mọi truy vấn similarity phải có **bộ lọc quyền ở phía server** và chỉ trả lại các chunk nằm trong phạm vi được phép. Không lấy `tenantId` hay filter từ văn bản prompt của người dùng.
- Không cho dữ liệu của tenant A vào prompt của tenant B, kể cả kết quả vector có score cao.
- Phân biệt kết quả tìm kiếm tương đồng với lịch sử chính xác theo thứ tự. Vector store không thay thế cơ chế truy xuất đầy đủ của chat repository hoặc nguồn dữ liệu nghiệp vụ.
- Xử lý xóa đồng bộ giữa chat repository, vector index, cache và các bản sao dữ liệu theo chính sách lưu trữ.

Một bài kiểm thử quan trọng: user A lưu thông tin chỉ dành cho tenant A; user B hỏi câu có embedding rất giống. Kết quả truy xuất cho B **không được chứa** tài liệu của A. Chỉ kiểm tra `ChatMemory.get(id)` trong trường hợp này là chưa đủ.

## 10. Streaming, tool calling và dữ liệu người dùng

Với `.stream()`, ứng dụng vẫn dùng chung `ChatClient` và đặt `memoryKey` trên từng request:

```java
Flux<String> reply = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, memoryKey))
        .stream()
        .content();
```

Trước khi trả `Flux` cho controller, phải xác thực quyền sở hữu cuộc hội thoại. Nếu có các thao tác bất đồng bộ bên trong stream, không dựa vào `ThreadLocal` của request HTTP để tự tìm tenant sau khi luồng đã chuyển thread; hãy truyền identity/context theo cơ chế reactive phù hợp.

Khi client ngắt kết nối giữa chừng, luồng có thể bị `cancel`. Không giả định advisor đã lưu câu trả lời đầy đủ. Kiểm tra hành vi đối với `onComplete`, `onError`, `cancel` và quy định lượt nào được phép dùng làm ngữ cảnh cho lần sau. Với tool calling, các kết quả tool cũng phải được phân quyền: không truyền một tool handle, token hoặc dữ liệu user A sang request của user B qua shared mutable field.

Đăng ký một công cụ như `tools(new UserSpecificTools(...))` tại **từng request** có thể phù hợp nếu đối tượng tool được tạo cho identity hợp lệ. Cần kiểm soát vòng đời và quyền ở tầng tool, không coi memory advisor là hệ thống phân quyền đối với các API mà tool sẽ gọi.

## 11. Trình tự kiểm thử an toàn đa người dùng

Một bộ kiểm thử tối thiểu nên mô phỏng hai người dùng A và B, mỗi người có ít nhất hai hội thoại, và một tenant thứ hai:

| Kịch bản | Hành động | Kết quả cần đạt |
| --- | --- | --- |
| A tiếp tục cùng hội thoại | A gửi tên mình rồi hỏi lại qua cùng ID | Memory của A được khôi phục đúng phạm vi cửa sổ. |
| A tạo hội thoại mới | Dùng ID mới của A | Không tự nạp lịch sử của hội thoại trước. |
| B dùng ID công khai của A | B gửi request mang ID của A | API trả 404/403 trước khi gọi ChatClient; không đọc/ghi memory A. |
| Tenant khác có user subject trùng | Truy vấn với tenant khác | Không nhận `memoryKey` của tenant trước. |
| Hai request khác user cùng lúc | Gửi đồng thời tới một `ChatClient` bean | Mỗi response có ngữ cảnh đúng, không lẫn user ID. |
| Hai tab cùng một hội thoại | Gửi đồng thời hai lượt vào một ID | Thứ tự và quy tắc xung đột được thực thi, không âm thầm mất lượt. |
| Hai pod + restart | Gửi lần lượt qua hai pod rồi restart một pod | Với repository bền vững dùng chung, lịch sử vẫn truy xuất được. |
| Vector search đa tenant | B hỏi nội dung rất giống dữ liệu riêng của A | Filter ACL chặn kết quả của A. |
| Xóa hội thoại | A yêu cầu xóa conversation đã được xác thực | Chỉ dữ liệu được phép xóa mất, cả trong memory lẫn kho phụ theo chính sách. |

Khi kiểm tra thông tin không bị lẫn, đừng chỉ hỏi LLM “Tôi là ai?” rồi tin câu trả lời. Mô hình có thể đoán đúng hoặc sai ngẫu nhiên. Hãy quan sát bản ghi chủ sở hữu, `memoryKey` được chọn, `chatMemory.get(id)` và danh sách metadata đã lọc (không log raw transcript trong môi trường thật).

### Checklist trước khi triển khai

- Bean `ChatClient` và advisor chỉ chứa cấu hình dùng chung, không giữ state của request/user trong field mutable.
- Mỗi `prompt()` truyền `ChatMemory.CONVERSATION_ID` từ **memory key đã được xác thực quyền**.
- Client chỉ biết ID công khai; server kiểm tra `tenant + owner + conversation` trước mọi thao tác đọc/ghi/xóa/liệt kê.
- Có chiến lược tuần tự hóa khi cùng một conversation nhận request đồng thời.
- Repository lưu bền, được mọi instance truy cập, có migration/backup/retention nếu dữ liệu cần sống qua restart.
- Vector retrieval và tool execution có bộ lọc ACL độc lập với việc phân vùng `ChatMemoryRepository`.
- Quan sát token, latency, tỷ lệ lỗi, số request cùng lúc và hành vi khi stream bị hủy; tránh đưa PII/secrets vào metrics/log.

## 12. Chuyển sang Session Memory ở Spring AI 2.1.0+

Từ Spring AI 2.1.0, **Session Memory** giữ lịch sử dưới dạng event log và dùng các advisor dựng ngữ cảnh. Khi triển khai dự án mới, có thể dùng `spring-ai-starter-model-session-jdbc` với `DataSource` và một `SessionService` dùng chung:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

@Bean
ChatClient chatClient(ChatModel model, SessionService sessions) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    SessionAdvisors.builder(sessions).build())
            .build();
}

// Ở mỗi request, sau khi đã xác thực quyền sở hữu:
String reply = chatClient.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(memoryKey))
        .call()
        .content();
```

Đây là hai đoạn minh họa thuộc hai vị trí khác nhau (bean config và xử lý request), không phải một file Java hoàn chỉnh. Khi có nhiều `ChatModel`, Spring AI khuyên giữ builder được tự cấu hình hoặc dùng `ChatClientBuilderConfigurer` để không đánh mất observability và các customizer. Session Memory vẫn **yêu cầu ID tường minh cho từng request**, vẫn cần xác thực chủ sở hữu và vẫn có nguy cơ race khi các lượt cùng session chạy song song nếu ứng dụng không điều phối.

`InMemorySessionRepository` cũng mất dữ liệu khi restart và không dùng chung giữa các pod. Với môi trường production cần lưu bền, xem `JdbcSessionRepository`. Dữ liệu trong bảng JDBC Chat Memory cũ **không tự động được đọc** bởi JDBC Session Repository mới; migration là công việc riêng.

## 13. Tóm tắt và bài tập

Bạn có thể **chia sẻ một bean `ChatClient` giữa nhiều người dùng** vì cấu hình chung và dữ liệu request được đưa vào các đối tượng khác nhau. Điều kiện an toàn là memory được chọn bằng khóa của conversation **đã kiểm tra quyền**, các advisor/custom tools không lưu state dùng chung sai phạm vi và repository quản lý đúng dữ liệu trong môi trường nhiều instance.

**Bài tập:** Dùng hai tài khoản test và một bảng `ai_conversation`. Tạo một conversation cho mỗi tài khoản, gửi thông tin khác nhau, rồi hoán đổi `publicConversationId` giữa hai tài khoản. API phải trả về lỗi quyền trước khi gọi mô hình. Tiếp tục thử hai request đồng thời vào cùng một ID và đề xuất cơ chế tuần tự hóa; cuối cùng kiểm tra vector search có lọc tenant nếu hệ thống bật bộ nhớ ngữ nghĩa.

## Tài liệu tham khảo

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient.Builder` dạng prototype, `ChatClient` dùng trong controller, default advisors và request-spec.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): memory theo `conversationId`, cách dùng `MessageChatMemoryAdvisor`, repository và migration.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): yêu cầu `ChatMemory.CONVERSATION_ID` tường minh; loại bỏ ID mặc định.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, session advisor, lưu sự kiện và kho JDBC.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): xác thực JWT và ánh xạ principal.
