# Tạo mã hội thoại phía máy chủ và gắn với danh tính đã xác thực

Một trợ lý AI có thể phục vụ hàng nghìn người dùng, mỗi người mở nhiều cuộc hội thoại khác nhau. Để duy trì lịch sử chính xác, Spring AI sử dụng **conversation ID** như một khóa để truy xuất thông điệp trong **ChatMemory**. Nhưng **conversation ID không phải bằng chứng về quyền sở hữu**. Nếu ứng dụng nhận bất kỳ ID nào từ trình duyệt rồi đưa thẳng vào bộ nhớ, người dùng có thể đoán hoặc thay ID để đọc lịch sử của tài khoản khác.

Giải pháp là **máy chủ sinh một mã hội thoại khó đoán**, **ghi nhận quyền sở hữu trong kho dữ liệu nghiệp vụ** và **kiểm tra quyền dựa trên danh tính đã xác thực trước mỗi thao tác đọc/ghi/xóa**. Khi đó, ChatClient và Memory Advisor chỉ nhận ID đã được ứng dụng chấp thuận.

Bài học thuộc chương **Định danh hội thoại** của module **SPRING_AI_MEMORY_ADVISORS**. Module hướng dẫn quản lý ngữ cảnh bằng **ChatMemory**, **ChatMemoryRepository**, các **Advisor** gắn với **ChatClient**, giới hạn cửa sổ thông điệp, kết hợp bộ nhớ ngữ nghĩa từ **Vector Store**, và kiểm soát quyền riêng tư, chi phí, tính nhất quán. Chủ đề bài này là ranh giới **xác thực → phân quyền → conversation ID → ChatMemory**, một điều kiện bảo mật cốt lõi của những thành phần đó.

## 1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Phân biệt **định danh người dùng**, **định danh tenant**, **conversation ID** và **khóa truy xuất trong ChatMemory**.
2. Sinh conversation ID ở phía máy chủ bằng một thuật toán tạo mã ngẫu nhiên đủ mạnh.
3. Tạo bảng danh mục conversation có trường **owner_user_id**, **tenant_id** và các thông tin vòng đời.
4. Lấy danh tính từ cơ chế xác thực đáng tin cậy, thay vì từ dữ liệu client tự khai báo.
5. Kiểm tra quyền sở hữu hoặc quyền truy cập trước khi truyền **ChatMemory.CONVERSATION_ID** cho Memory Advisor.
6. Thiết kế endpoint tạo cuộc hội thoại, gửi tin nhắn, liệt kê và xóa mà không làm lộ lịch sử chéo tài khoản.
7. Giải thích giới hạn của UUID khó đoán: không thay thế kiểm tra quyền, không quyết định retention hoặc tính toàn vẹn.
8. Viết kịch bản kiểm thử trường hợp hai user và hai tenant có quyền khác nhau.

Yêu cầu trước: Java, Spring Boot, REST API, Spring Security cơ bản, khái niệm ChatMemory và ChatClient.

## 2. Phân biệt bốn loại định danh

| Định danh | Được dùng để làm gì? | Nguồn đáng tin cậy |
|---|---|---|
| **User ID** | Xác định người dùng của hệ thống | Identity provider hoặc bảng người dùng nội bộ được ánh xạ sau xác thực |
| **Tenant ID** | Xác định tổ chức/không gian dữ liệu và chính sách phân quyền | Claims đã được kiểm chứng cộng với xác minh tư cách thành viên trên máy chủ |
| **Conversation ID** | Xác định một cuộc trao đổi logic | **Máy chủ tạo**, lưu trong danh mục conversation |
| **Memory key** | Khóa dùng để đọc và ghi message trong ChatMemoryRepository | Ứng dụng xác định từ conversation đã được phân quyền |

Ví dụ:

~~~text
Tenant:       school-01
User:         member-108
Conversation: 93519a89-e036-4fd0-a8c3-d4026d75aefe

Danh mục nghiệp vụ:
  (school-01, member-108)
      owns
  93519a89-e036-4fd0-a8c3-d4026d75aefe

ChatMemory:
  key = 93519a89-e036-4fd0-a8c3-d4026d75aefe
  messages = [USER, ASSISTANT, USER, ASSISTANT, ...]
~~~

**ChatMemory biết cách truy xuất message theo ID, nhưng không tự biết user hay tenant nào có quyền với ID ấy.** Các thành phần ChatMemoryRepository như InMemory hay JDBC cũng không mặc định cung cấp danh mục hội thoại theo chủ sở hữu.

Với ứng dụng nhiều tenant, có thể dùng khóa memory có namespace, ví dụ **tenant-ID + conversation-ID**. Dù vậy, namespace chỉ là cách cô lập dữ liệu về mặt khóa; **không thay thế kiểm tra quyền**. Trong các ví dụ dưới đây, UUID là duy nhất trên toàn hệ thống nên chính UUID được dùng làm memory key; chính sách truy cập vẫn nằm ở bảng nghiệp vụ.

## 3. Vì sao không cho client tự chọn một ID tùy ý?

Một cách tích hợp không an toàn thường có dạng:

~~~java
// KHÔNG AN TOÀN: conversationId đi thẳng từ HTTP request vào ChatMemory.
String answer = chatClient.prompt()
        .user(request.text())
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                request.conversationId()))
        .call()
        .content();
~~~

Nếu client gửi ID thuộc cuộc hội thoại khác, Memory Advisor có thể lấy nhầm lịch sử hoặc ghi thêm vào đó. Việc sử dụng **UUID v4**, ID dài hay một chuỗi hash không giải quyết lỗi này: một ID có thể xuất hiện trong URL, log, thông báo chia sẻ, screenshot hoặc bị lộ qua lỗi API.

### 3.1. Ba quy tắc thiết kế

1. **Server tạo ID mới.** Endpoint tạo cuộc hội thoại không nhận ID do trình duyệt áp đặt; client chỉ nhận ID do server trả về.
2. **Server kiểm tra quyền với ID hiện có.** Mọi yêu cầu gửi message, lấy lịch sử, đặt tên, xóa hoặc xuất transcript đều kiểm tra owner/tenant hoặc quyền thành viên được cấp.
3. **Server mới truyền ID cho ChatMemory.** Khi kiểm tra đạt, đưa ID đã được chấp thuận vào Advisor qua **ChatMemory.CONVERSATION_ID**.

### 3.2. Tính khó đoán không đồng nghĩa phân quyền

**UUID.randomUUID()** của Java tạo UUID phiên bản 4 dựa trên nguồn số ngẫu nhiên phù hợp, với không gian ID rất lớn. Nó giúp hạn chế khả năng đoán được các ID khác so với việc đánh số **1, 2, 3...**. Nhưng mã có thể bị sao chép hoặc vô tình lộ, nên **điều kiện phân quyền bắt buộc vẫn là danh tính đã xác thực cộng với bản ghi quyền trên máy chủ**.

Tránh các cách tạo khóa như:

~~~text
conversationId = userEmail
conversationId = username + "-chat"
conversationId = currentDate + "-" + incrementalNumber
conversationId = request.getParameter("id")    // Không kiểm soát
conversationId = "default"                      // Dễ trộn mọi người vào một lịch sử
~~~

Các ví dụ trên có thể dễ đoán, chứa thông tin cá nhân, va chạm giữa các tenant hoặc tái sử dụng một ID cho nhiều conversation.

## 4. Kiến trúc: xác thực và kiểm tra quyền trước Memory Advisor

~~~mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant S as Spring Security
    participant R as Conversation Registry
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemoryRepository
    B->>S: POST /conversations/{id}/messages + access token
    S->>S: Xác thực token và principal
    S->>R: userId, tenantId, conversationId
    R->>R: Kiểm tra owner/tenant/trạng thái
    alt Được phép
        R-->>C: Cho phép sử dụng conversationId
        C->>A: ChatClientRequest + ID đã kiểm tra
        A->>M: Lấy message theo ID
        M-->>A: Lịch sử được lưu
        A-->>C: Kết quả mô hình / cập nhật memory
        C-->>B: Trả lời
    else Không được phép
        R-->>B: 404 hoặc 403 theo chính sách
    end
~~~

Sơ đồ cho thấy **kiểm tra quyền phải xảy ra trước việc truy xuất ChatMemory**. Nếu endpoint trả **404 Not Found** cho các ID không thuộc quyền truy cập, nó giúp tránh tiết lộ liệu ID đó có tồn tại hay không. Quyết định trả 404 hay 403 tùy hợp đồng API; cần dùng nhất quán và không làm rò rỉ thông tin qua lỗi hoặc thời gian phản hồi.

### 4.1. Không đặt toàn bộ bảo mật trong system prompt

Các câu như “không tiết lộ cuộc trò chuyện của người khác” là chỉ dẫn cho mô hình, không phải cơ chế thực thi phân quyền. Nếu một Advisor đã đưa message của user khác vào prompt, thông tin đã vượt qua ranh giới dữ liệu cần bảo vệ. Phân quyền phải diễn ra **trước truy xuất**, trong code ứng dụng hoặc lớp dịch vụ dữ liệu.

## 5. Thiết kế bảng danh mục conversation

**ChatMemoryRepository** lưu message, còn ứng dụng cần quản lý **metadata và quyền sở hữu**. Một bảng PostgreSQL nghiệp vụ có thể bắt đầu như sau:

~~~sql
CREATE TABLE app_conversation (
    conversation_id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    title VARCHAR(255),
    state VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_conversation_state
        CHECK (state IN ('ACTIVE', 'CLOSED', 'DELETING'))
);

CREATE INDEX idx_conversation_owner_updated
    ON app_conversation (
        tenant_id, owner_user_id,
        updated_at DESC, conversation_id DESC
    );
~~~

Đây là **bảng do ứng dụng tự thiết kế**, không phải schema mặc định của JDBC ChatMemoryRepository. Hai kho có thể cùng sử dụng PostgreSQL nhưng phục vụ trách nhiệm khác nhau.

| Trường | Lý do cần thiết |
|---|---|
| **conversation_id** | Khóa toàn cục để ánh xạ sang ChatMemory |
| **tenant_id** | Giới hạn không gian dữ liệu giữa các tổ chức |
| **owner_user_id** | Người sở hữu conversation |
| **title** | Tên hiển thị, không cần truy vấn toàn bộ message để dựng danh sách |
| **state** | Chặn thao tác chat khi hội thoại đã đóng hoặc đang xóa |
| **created_at** | Phục vụ vận hành, hiển thị và audit |
| **updated_at** | Sắp xếp các hội thoại gần đây |

Nếu một cuộc hội thoại có thể được chia sẻ cho nhiều người, một trường **owner_user_id** là chưa đủ. Khi đó nên có bảng thành viên/quyền riêng, ví dụ **app_conversation_member(conversation_id, user_id, permission)** và kiểm tra các quyền như **READ**, **WRITE**, **DELETE**. Không tự động cho phép mọi thành viên tenant truy cập mọi cuộc hội thoại của tenant đó.

### 5.1. Dùng định danh người dùng bền vững

Các token xác thực thường có **sub (subject)**, issuer và các claim bổ sung. Tùy hệ thống, subject có thể chỉ duy nhất trong một issuer; email và display name có thể thay đổi. Nếu hỗ trợ nhiều identity provider, hãy ánh xạ **(issuer, subject)** sang một **internal user ID** duy nhất. Đừng mặc định email là khóa owner ổn định hoặc không thể bị tái sử dụng.

**tenant_id** cũng phải đến từ nguồn đã được máy chủ kiểm chứng. Nếu tenant có thể chuyển đổi trong UI, máy chủ phải xác minh người dùng thực sự là thành viên của tenant được chọn thay vì tin một HTTP header tùy ý.

## 6. Tạo conversation ID ở máy chủ bằng Java

Một service nghiệp vụ có thể nhận **AuthenticatedActor** đã được xác thực, tự sinh UUID và ghi bản ghi sở hữu. Chúng ta dùng **JdbcTemplate** để minh họa, nhưng cũng có thể sử dụng JPA hoặc repository tùy dự án.

### 6.1. Kiểu dữ liệu danh tính

~~~java
public record AuthenticatedActor(
        String tenantId,
        String userId
) {}
~~~

**AuthenticatedActor** phải được tạo từ cơ chế xác thực/ủy quyền trên server, không phải được deserialize trực tiếp từ JSON do client gửi. Để code dễ đọc, các ví dụ tiếp theo giả định actor đã được xác minh và có ID ổn định.

### 6.2. ConversationRegistry quản lý quyền sở hữu

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ConversationRegistry {

    private final JdbcTemplate jdbc;

    public ConversationRegistry(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String create(AuthenticatedActor actor) {
        String id = UUID.randomUUID().toString();

        jdbc.update("""
                INSERT INTO app_conversation
                    (conversation_id, tenant_id, owner_user_id, state)
                VALUES (?, ?, ?, 'ACTIVE')
                """,
                id, actor.tenantId(), actor.userId());

        return id;
    }

    public void requireActiveOwner(
            AuthenticatedActor actor, String conversationId) {

        Integer count = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM app_conversation
                WHERE conversation_id = ?
                  AND tenant_id = ?
                  AND owner_user_id = ?
                  AND state = 'ACTIVE'
                """,
                Integer.class,
                conversationId, actor.tenantId(), actor.userId());

        if (count == null || count == 0) {
            // Không tiết lộ conversation có tồn tại với owner khác hay không.
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Conversation not found");
        }
    }
}
~~~

Điểm then chốt:

1. **UUID.randomUUID()** chạy ở máy chủ.
2. ID mới được ghi cùng **tenantId** và **userId** từ actor đã xác thực.
3. **requireActiveOwner(...)** kiểm tra cả ba điều kiện: ID, tenant, owner, đồng thời yêu cầu state = ACTIVE.
4. Một ID không hợp lệ hoặc thuộc người khác đều bị chặn **trước khi ChatMemory được gọi**.

Đối với quy mô lớn, có thể dùng truy vấn **SELECT 1 ... LIMIT 1**, một index phù hợp và chiến lược caching quyền nếu thật sự cần. Lưu ý cache phân quyền phải có cơ chế hủy hiệu lực khi quyền thay đổi.

**Điều kiện kỹ thuật:** ví dụ dùng Java text blocks, cần phiên bản Java hỗ trợ. Ứng dụng cần dependency Spring JDBC, DataSource được cấu hình và migration tạo bảng nghiệp vụ trước khi chạy. Chỉ thêm starter ChatMemory JDBC không tự tạo bảng **app_conversation**.

## 7. Lấy danh tính từ Spring Security

Ứng dụng không nên nhận JSON như sau rồi tin rằng user đã xác thực:

~~~json
{
  "userId": "victim-123",
  "tenantId": "another-company",
  "message": "Cho tôi xem lịch sử"
}
~~~

Một cấu hình phổ biến là **Spring Security OAuth2 Resource Server** xác minh JWT, sau đó lấy principal từ Security Context. Ví dụ dưới đây giả định ứng dụng đã cấu hình **issuer**, kiểm tra chữ ký/thời hạn và các validator cần thiết; **tenant_id** là claim được identity provider phát hành một cách đáng tin cậy.

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class ActorResolver {

    public AuthenticatedActor fromJwt(Jwt jwt) {
        if (jwt == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        String subject = jwt.getSubject();
        String tenant = jwt.getClaimAsString("tenant_id");

        if (subject == null || subject.isBlank()
                || tenant == null || tenant.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN,
                    "Missing required identity claims");
        }

        // Trong hệ thống nhiều IdP, cần ánh xạ
        // (issuer, subject) sang một internal user ID.
        return new AuthenticatedActor(tenant, subject);
    }
}
~~~

**Lưu ý:** việc có class Jwt hoặc claim tenant **chưa đủ bảo đảm an toàn**. Cần cấu hình resource server thực sự xác thực chữ ký, issuer, audience và hạn token theo yêu cầu hệ thống; kiểm tra membership tenant trên server khi có nhiều tổ chức hoặc tenant switching. Trong hệ thống đa issuer, ánh xạ subject sang user nội bộ như đã nêu ở mục 5.1.

Không dùng **request.getParameter("userId")**, **X-User-Id** không được xác thực, hoặc tenant gửi trong request body làm nguồn quyền truy cập. Nếu một reverse proxy đáng tin cậy thực hiện xác thực thay ứng dụng, bạn vẫn phải có hợp đồng xác minh header, mạng và danh tính proxy rõ ràng.

## 8. Gắn ID đã được phân quyền vào ChatClient

### 8.1. Tạo ChatMemory và Memory Advisor một lần

Ví dụ cấu hình bộ nhớ trong RAM dành cho học tập:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    ChatMemoryRepository memoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

**ChatModel** đến từ starter mô hình mà dự án chọn (OpenAI, Ollama hoặc một provider khác). **ChatMemoryRepository** có thể được thay bằng JDBC để lịch sử tồn tại qua restart; điều đó không làm thay đổi nguyên tắc kiểm tra quyền của conversation ID.

### 8.2. Service kiểm tra quyền trước lời gọi AI

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationChatService {

    private final ConversationRegistry registry;
    private final ChatClient client;

    public ConversationChatService(
            ConversationRegistry registry,
            ChatClient client) {
        this.registry = registry;
        this.client = client;
    }

    public String ask(
            AuthenticatedActor actor,
            String conversationId,
            String question) {

        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        // BẮT BUỘC kiểm tra trước khi Memory Advisor truy xuất history.
        registry.requireActiveOwner(actor, conversationId);

        return client.prompt()
                .system("Bạn là trợ lý học Spring AI bằng tiếng Việt.")
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId))
                .call()
                .content();
    }
}
~~~

Trong đoạn code trên, phương thức **.advisors(...param(...))** chỉ cung cấp conversation ID cho Memory Advisor đã được đăng ký bằng **defaultAdvisors**. Nó không đăng ký Advisor thêm một lần.

**Đừng gọi ChatMemory.get(conversationId) trước requireActiveOwner.** Kiểm tra quyền phải áp dụng ngay cả nếu nội dung chỉ được dùng để tạo câu trả lời, không trả transcript trực tiếp qua HTTP.

### 8.3. Vấn đề đồng thời giữa kiểm tra quyền và gọi model

Ví dụ đơn giản thực hiện **kiểm tra quyền rồi gọi model**. Trong thời gian model xử lý, owner có thể bị thu hồi quyền hoặc conversation có thể chuyển sang trạng thái DELETING. Đây là vấn đề **time-of-check/time-of-use (TOCTOU)**.

Đối với hệ thống có yêu cầu nhất quán mạnh, nên đặt chính sách **khóa lượt**, **conversation version**, **lease** hoặc điều phối xử lý tuần tự theo conversation ID, kết hợp kiểm tra lại trạng thái trước khi chốt cập nhật. Không giữ một transaction JDBC khóa database trong suốt một lời gọi mô hình có thể kéo dài; thay vào đó thiết kế workflow cho phép kết thúc hoặc hủy các lượt đã bắt đầu khi quyền thay đổi.

## 9. Thiết kế REST API: máy chủ tạo, client dùng lại ID

Một hợp đồng API cơ bản:

| Endpoint | Ý nghĩa | Quyền cần kiểm tra |
|---|---|---|
| **POST /api/conversations** | Tạo conversation ID mới | Phải đăng nhập và đủ quyền tạo trong tenant hiện tại |
| **GET /api/conversations** | Liệt kê hội thoại của mình | Lọc theo user/tenant từ danh tính xác thực |
| **POST /api/conversations/{id}/messages** | Gửi message mới vào hội thoại | Phải có quyền WRITE với ID |
| **GET /api/conversations/{id}/messages** | Đọc lịch sử được phép hiển thị | Phải có quyền READ với ID |
| **DELETE /api/conversations/{id}** | Xóa/đóng theo chính sách | Phải có quyền DELETE hoặc là owner |

### 9.1. Controller minh họa với JWT đã xác minh

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/conversations")
public class ConversationController {

    private final ActorResolver actors;
    private final ConversationRegistry registry;
    private final ConversationChatService chat;

    public ConversationController(
            ActorResolver actors,
            ConversationRegistry registry,
            ConversationChatService chat) {
        this.actors = actors;
        this.registry = registry;
        this.chat = chat;
    }

    public record CreateConversationResponse(String conversationId) {}
    public record SendMessageRequest(String text) {}
    public record SendMessageResponse(String answer) {}

    @PostMapping
    public ResponseEntity<CreateConversationResponse> create(
            @AuthenticationPrincipal Jwt jwt) {

        AuthenticatedActor actor = actors.fromJwt(jwt);
        String id = registry.create(actor);

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new CreateConversationResponse(id));
    }

    @PostMapping("/{id}/messages")
    public SendMessageResponse send(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String id,
            @RequestBody SendMessageRequest body) {

        AuthenticatedActor actor = actors.fromJwt(jwt);
        String answer = chat.ask(actor, id, body.text());
        return new SendMessageResponse(answer);
    }
}
~~~

Trong ứng dụng thực tế, bổ sung **Bean Validation** cho request DTO, giới hạn độ dài nội dung, rate limiting, phân quyền tenant và xử lý lỗi thống nhất. Chỉ cần đảm bảo controller **không nhận ownerUserId hoặc tenantId như dữ liệu xác thực từ body**, cũng không cho client tự đặt ID khi tạo.

Với API dùng Bearer JWT, Spring Security phải thực sự yêu cầu authentication cho các endpoint này và kiểm tra issuer/audience phù hợp. Một ví dụ **application.yml** tối thiểu để chỉ nguồn issuer:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${OIDC_ISSUER_URI}
~~~

Đây chưa phải cấu hình bảo mật hoàn chỉnh; hãy thiết lập authorization rules, audience validator và quyền tenant theo security design của hệ thống. **Không tắt xác thực chỉ để demo conversation ID.**

## 10. Liệt kê hội thoại an toàn

**ChatMemoryRepository.findConversationIds()** trả các ID từ phạm vi repository mà nó quản lý, không có nghĩa đã lọc theo owner. Do đó **không nên dùng kết quả này làm endpoint “Hội thoại của tôi”**.

Thay vào đó, truy vấn bảng registry theo danh tính đã xác thực:

~~~sql
SELECT conversation_id, title, updated_at
FROM app_conversation
WHERE tenant_id = :tenantId
  AND owner_user_id = :userId
  AND state <> 'DELETING'
ORDER BY updated_at DESC, conversation_id DESC
LIMIT :pageSize;
~~~

Ở đây **tenantId** và **userId** là tham số được lấy từ AuthenticatedActor, không phải các giá trị người dùng tự gửi để đổi quyền. Với dữ liệu lớn, dùng cursor/pagination và index theo owner; nếu một user có nhiều conversation, không tải toàn bộ nội dung message chỉ để tạo danh sách.

Phải kiểm tra quyền riêng khi truy cập **GET /api/conversations/{id}/messages**; việc lọc danh sách chỉ bảo vệ màn hình liệt kê, không ngăn người dùng gọi trực tiếp endpoint theo ID của người khác.

## 11. Xóa conversation: metadata và memory là hai kho khác nhau

Một lỗi thường gặp là chỉ xóa bảng **app_conversation** mà để lịch sử trong ChatMemoryRepository, hoặc chỉ gọi **memory.clear(id)** rồi để metadata hiển thị mã không còn nội dung.

Quy trình xóa cần có chính sách rõ ràng, ví dụ:

~~~mermaid
flowchart TD
    D["DELETE /conversations/{id}"] --> A["Xác thực và kiểm tra quyền DELETE"]
    A --> S["Đánh dấu state=DELETING và chặn message mới"]
    S --> M["Xóa ChatMemory của ID"]
    M --> T["Xóa / ẩn transcript, metadata, chỉ mục liên quan"]
    T --> F["Ghi nhận hoàn tất hoặc retry idempotent"]
~~~

Trên thực tế:

- **ChatMemory.clear(id)** xóa những message thuộc bộ nhớ được cấu hình, không tự xóa bảng nghiệp vụ, transcript/audit hoặc dữ liệu Vector Store.
- Nếu dữ liệu ở nhiều kho, việc xóa không nhất thiết nằm trong một database transaction duy nhất. Có thể dùng outbox/job có retry và trạng thái **DELETING** để bảo đảm eventual consistency.
- Chính sách backup, retention và quyền xóa dữ liệu cần được xử lý theo yêu cầu ứng dụng và pháp lý hiện hành.
- Trước khi bắt đầu xóa, cần chặn request ghi mới cho conversation; nếu request model đang chạy, quy trình phải xử lý kết quả đến muộn.

Khi ứng dụng hỗ trợ **chia sẻ hoặc chuyển quyền sở hữu**, cần thêm workflow thu hồi quyền truy cập và audit, không chỉ thay giá trị owner trong bảng.

## 12. Lưu ý khi dùng MessageWindowChatMemory và Vector Store

**MessageWindowChatMemory** giữ một phần lịch sử hữu hạn theo số message. Conversation ID được gắn với danh tính vẫn có hiệu lực ngay cả khi cửa sổ đã loại các message cũ: **quyền sở hữu không được suy ra từ nội dung còn trong cửa sổ**.

**Vector Store** có thể lưu các ghi chú hoặc đoạn tài liệu được truy xuất theo ngữ nghĩa. Nếu kết hợp retrieval với lịch sử:

1. Xác định user/tenant đã xác thực trước khi truy vấn vector.
2. Áp dụng filter theo chủ sở hữu, tenant hoặc quyền chia sẻ ngay tại tầng truy xuất.
3. Chỉ đưa vào prompt những tài liệu người dùng được phép xem.
4. Không coi việc conversation ID hợp lệ là quyền truy cập tới mọi document trong Vector Store.

Ví dụ cuộc hội thoại của user A có thể hỏi về một tài liệu mà chỉ user B được phép đọc. Memory ID của A hợp lệ, nhưng truy xuất Vector Store vẫn phải từ chối tài liệu B. **Phân quyền ngữ cảnh hội thoại và phân quyền dữ liệu truy xuất là hai kiểm tra khác nhau.**

Về chi phí, lựa chọn ID không trực tiếp làm giảm token; việc dùng đúng ID giúp tránh nhầm lịch sử người khác. **maxMessages**, chính sách tóm tắt và giới hạn tài liệu truy xuất mới ảnh hưởng rõ tới kích thước prompt. Đo token và độ trễ riêng, không chỉ đo số conversation.

## 13. Những rủi ro thực tế và cách phòng tránh

| Tình huống | Rủi ro | Biện pháp |
|---|---|---|
| Client chọn conversation ID tùy ý | Truy cập hoặc ghi vào lịch sử của người khác | Server sinh ID, kiểm tra quyền theo registry |
| Lấy owner từ body/header không tin cậy | Giả danh người dùng hoặc tenant | Identity từ Security Context, kiểm tra membership |
| Sử dụng email làm ID chủ sở hữu | Email thay đổi hoặc bị tái sử dụng | Dùng internal user ID ổn định |
| Dùng cùng conversation ID mặc định | Trộn lịch sử nhiều người | UUID ngẫu nhiên cho mỗi conversation |
| ID rất khó đoán nhưng không kiểm tra quyền | Lộ dữ liệu khi ID bị rò rỉ | Phân quyền trên mọi endpoint |
| Liệt kê bằng findConversationIds toàn cục | Lộ mã hội thoại giữa tài khoản | Truy vấn registry theo owner và tenant |
| Tạo ChatMemoryRepository RAM cho mỗi request | Mất lịch sử hoặc hành vi không nhất quán | Dùng bean scope phù hợp, persistent backend khi cần |
| Hai request đồng thời vào cùng ID | Đảo thứ tự hoặc mất cập nhật | Đồng bộ, version/sequence và xử lý retry |
| Thu hồi quyền khi model đang chạy | Phản hồi đến muộn có thể ghi vào hội thoại đã đóng | Chặn ghi, kiểm tra trạng thái và thiết kế lifecycle |
| Xóa chỉ một trong các kho | Còn dữ liệu mồ côi hoặc hiển thị sai | Workflow xóa đồng bộ/đối soát |
| Truy vấn Vector Store không lọc tenant | Kéo tài liệu của người khác vào prompt | Áp dụng filter dữ liệu trước model |
| Ghi log token và toàn bộ prompt | Rò rỉ bí mật hoặc dữ liệu cá nhân | Log metadata tối thiểu, bảo vệ log |

### 13.1. Xử lý lỗi ID

Nếu API yêu cầu conversation ID theo UUID, có thể kiểm tra cú pháp:

~~~java
import java.util.UUID;

public static UUID parseConversationId(String id) {
    try {
        return UUID.fromString(id);
    }
    catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Invalid conversation identifier");
    }
}
~~~

Kiểm tra cú pháp giúp giảm lỗi dữ liệu đầu vào, nhưng **UUID hợp lệ vẫn không chứng minh quyền truy cập**. Phải tiếp tục kiểm tra record theo actor. Trong hệ thống thật, nên trả lỗi HTTP 400/404 thống nhất qua exception handler và giới hạn độ dài input.

## 14. Kiểm thử phân quyền với hai user và hai tenant

Một bộ kiểm thử đáng tin cậy cần cả trường hợp được phép và bị từ chối. Đặt dữ liệu mẫu:

| Actor | Tenant | User ID | Conversation |
|---|---|---|---|
| A | school-01 | user-01 | conv-A, do server tạo |
| B | school-01 | user-02 | conv-B, do server tạo |
| C | school-02 | user-01 | conv-C, do server tạo |

**Lưu ý:** user-01 ở hai tenant có thể là cùng tài khoản hay hai tài khoản khác nhau tùy hệ thống; registry cần xem cả tenant và internal identity. Đừng dựa vào trùng tên user để suy quyền.

### 14.1. Các kịch bản kiểm thử bắt buộc

1. **A tạo conversation.** Server trả một UUID; bản ghi owner/tenant của A tồn tại trong registry.
2. **A gửi hai lượt vào ID của mình.** Memory Advisor nhận cùng conversation ID, lịch sử của A không bị lẫn.
3. **B gửi message tới ID của A.** Service phải từ chối trước khi gọi ChatClient hoặc memory repository.
4. **C dùng ID của A.** Bị từ chối dù user ID có thể trùng nếu tenant khác.
5. **A cung cấp một UUID hợp lệ nhưng không tồn tại.** API trả lỗi không làm lộ dữ liệu.
6. **A liệt kê hội thoại.** Chỉ thấy những ID A được phép, không nhận ID của B/C.
7. **A xóa cuộc hội thoại.** Một request mới vào cùng ID bị từ chối; memory được dọn theo chính sách.
8. **Hai request đồng thời cùng ID.** Kiểm tra thứ tự, bản ghi cuối, retry và hành vi khi quyền bị thu hồi.

### 14.2. Kiểm tra bằng fake ChatClient/ChatMemory

Khi kiểm thử phân quyền, nên sử dụng **ChatModel giả lập** hoặc một spy quanh **ChatMemory** để đếm số lần đọc/ghi. Với request bị từ chối, assert quan trọng là:

~~~text
registry.requireActiveOwner(actorB, convA)
    -> NOT_FOUND / FORBIDDEN

chatClientCalls == 0
memoryReads == 0
memoryWrites == 0
~~~

Đừng chỉ kiểm tra HTTP response là 404. Nếu code đã đọc history rồi mới trả 404 thì dữ liệu đã vượt ranh giới bảo mật dù không xuất hiện trong HTTP body.

Ở integration test, dùng security context hoặc JWT test đã được ký/giả lập qua cơ chế kiểm thử của Spring Security. Tránh dùng token thật của người dùng hoặc gọi dịch vụ AI có phí để kiểm tra một quy tắc phân quyền đơn giản.

## 15. Bài thực hành

### Bài 1 — Sửa một endpoint không an toàn

Cho endpoint nhận **conversationId**, **userId** và **message** từ body, sau đó gọi thẳng ChatClient với conversation ID. Hãy sửa thiết kế để:

- Không nhận userId như nguồn xác thực.
- Server tự sinh ID khi tạo conversation.
- Kiểm tra quyền trước mọi lần đọc hoặc ghi memory.
- Trả lỗi phù hợp nếu ID không thuộc quyền truy cập.

**Tiêu chí đạt:** một người dùng không thể lấy hoặc sửa history của người khác dù biết chính xác ID.

### Bài 2 — Tạo registry bằng JDBC

Tạo bảng **app_conversation** như mục 5 và class **ConversationRegistry** ở mục 6. Dùng hai actor giả lập có tenant hoặc user khác nhau, tạo hai conversation, rồi thử **requireActiveOwner**.

**Tiêu chí đạt:** chỉ owner đúng tenant được chấp thuận; ID không hợp lệ hoặc của user khác bị chặn.

### Bài 3 — Kết nối ChatClient và bộ nhớ

Gắn **MessageChatMemoryAdvisor** một lần vào ChatClient, dùng **MessageWindowChatMemory** có maxMessages = 8. Chạy hai lượt cùng ID rồi thử ID khác.

**Tiêu chí đạt:** các ID tách lịch sử, không ghi lặp vì đăng ký Advisor trùng, và mọi request đều được kiểm tra quyền trước khi truy xuất.

### Bài 4 — Thiết kế chia sẻ conversation

Đặt yêu cầu người dùng A có thể cấp quyền đọc cho B nhưng không cho B viết. Hãy bổ sung bảng thành viên và kiểm tra READ/WRITE cho từng endpoint.

**Tiêu chí đạt:** tenant và quyền chi tiết đều được xác minh; chỉ biết ID hoặc được quyền đọc không tự động cho phép viết.

### Bài 5 — Thiết kế xóa và khôi phục lỗi

Giả sử xóa metadata thành công nhưng xóa Redis memory thất bại. Xây một quy trình dùng **DELETING**, retry idempotent và đối soát để dữ liệu không bị truy cập trở lại.

**Tiêu chí đạt:** request chat mới bị chặn khi conversation đang xóa, lỗi được ghi nhận và có cơ chế tiếp tục công việc dọn dẹp.

## 16. Câu hỏi tự kiểm tra

1. Conversation ID và user ID khác nhau như thế nào?
2. Vì sao ID dạng UUID v4 vẫn không thay thế kiểm tra quyền?
3. Tại sao không nên để client tự đặt conversation ID khi tạo?
4. Nguồn nào được xem là đáng tin cậy để lấy owner user ID?
5. Vì sao cần xác minh tenant membership, không chỉ đọc tên tenant từ header?
6. ChatMemoryRepository có tự biết conversation thuộc user nào không?
7. Phải thực hiện kiểm tra quyền ở bước nào trước Memory Advisor?
8. Vì sao **findConversationIds()** không phù hợp làm endpoint “Hội thoại của tôi” nếu không lọc?
9. MessageWindowChatMemory tự xóa message cũ có làm hết quyền sở hữu conversation không?
10. Khi đổi sang JDBC hoặc Redis repository, có cần thay nguyên tắc phân quyền conversation ID không?
11. Nếu một lời gọi model đang chạy khi chủ sở hữu bị thu hồi quyền, có thể phát sinh vấn đề gì?
12. Tại sao xóa conversation cần xử lý cả metadata và memory?
13. Vì sao một conversation hợp lệ không có nghĩa được truy cập mọi tài liệu trong Vector Store?
14. Trong test, vì sao nên assert **memoryReads == 0** đối với request bị từ chối?

## 17. Tổng kết

**Conversation ID là khóa xác định ngữ cảnh, không phải quyền truy cập.** Máy chủ nên sinh mã hội thoại ngẫu nhiên, khó đoán và lưu ánh xạ của nó với danh tính đã xác thực trong một registry nghiệp vụ. Mọi thao tác lấy lịch sử, thêm message, liệt kê và xóa đều cần xác minh **tenant, owner hoặc quyền chia sẻ và trạng thái conversation** trước khi dùng ID với **ChatMemory**.

Trong Spring AI, Memory Advisor chỉ nên nhận **ChatMemory.CONVERSATION_ID** sau khi quyền đã được kiểm tra. **ChatMemoryRepository** lưu message; nó không thay thế bảng metadata và logic phân quyền. Khi triển khai thật, hãy kết hợp xác thực chuẩn, ID ổn định, kiểm thử cách ly tenant, kiểm soát cạnh tranh, cơ chế xóa nhiều kho và giới hạn ngữ cảnh/chi phí. Đó là nền tảng để bộ nhớ hội thoại vừa hữu ích vừa không làm lộ dữ liệu giữa những người dùng.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): ChatMemory, repository và conversation ID.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cách truyền Advisor params theo từng lời gọi.
- [Spring Security Reference — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): xác thực Bearer JWT và kiểm tra claims.
- [OWASP Cheat Sheet — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): kiểm tra quyền ở từng yêu cầu và phòng tránh truy cập đối tượng trái phép.
