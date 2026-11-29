# Kiểm thử cách ly giữa người dùng, tổ chức và hội thoại

## 1. Mục tiêu: đúng ngữ cảnh nhưng không bao giờ lẫn dữ liệu

Một trợ lý Spring AI dùng `ChatClient` và memory advisor có thể ghi nhớ câu hỏi, lời giải thích trước đó và sở thích của người dùng. Tuy nhiên, với sản phẩm đa người dùng hoặc đa tổ chức (*multi-tenant*), một lỗi phân vùng lịch sử có thể khiến một người nhìn thấy nội dung của người khác: đây là **sự cố bảo mật**, không chỉ là lỗi mô hình “nhớ nhầm”.

Ví dụ: tổ chức **Alpha** có hai nhân viên A1, A2; tổ chức **Beta** có người dùng B1. A1 tạo hai hội thoại C1 và C2, A2 tạo C3, B1 tạo C4. Một phép thử đúng phải chứng minh:

- C1 không đọc được lịch sử C2, dù chúng thuộc **cùng người dùng A1**.
- A2 không đọc được C1, dù A2 cùng **tổ chức Alpha** với A1.
- B1 không đọc được C1/C2/C3, dù câu hỏi có cùng từ khóa hoặc B1 đoán được mã hội thoại.
- A1 chỉ tiếp tục được C1 khi yêu cầu đã **xác thực danh tính, quyền sở hữu và đúng conversation key**.
- Quyền từ chối áp dụng **trước khi đọc repository, truy vấn Vector Store hoặc gọi model/tool**.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chương **Kiểm thử**, chúng ta sẽ xây một chiến lược kiểm thử nhiều tầng cho `ChatMemory`, `ChatMemoryRepository`, advisor, semantic memory, RAG và tool calling.

Sau bài học, bạn có thể:

1. Thiết kế ma trận quyền theo ba chiều **tenant – user – conversation**.
2. Tách **public conversation ID** khỏi **memory key nội bộ** do server quản lý.
3. Viết JUnit kiểm thử phân vùng message và cửa sổ memory mà **không gọi LLM thật**.
4. Viết test service bảo đảm request trái phép không đi tới `ChatClient`/repository.
5. Dùng model giả để quan sát prompt sau `MessageChatMemoryAdvisor`, thay vì suy đoán từ câu trả lời.
6. Kiểm thử metadata filter khi truy xuất `VectorStore` và quyền gọi công cụ qua `ToolContext`.
7. Tái hiện trường hợp đổi tài khoản, truyền ID giả, xóa dữ liệu, streaming, concurrency và multi-pod.
8. Đặt tiêu chí go/no-go đo được cho bảo mật và tính nhất quán trước khi triển khai.

**Lưu ý phiên bản:** `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` còn dùng trong Spring AI 1.1.x/2.0.x nhưng được đánh dấu **deprecated từ 2.1.0**, dự kiến loại bỏ ở 3.0.0. Spring AI 2.1.0 khuyến nghị **Session Memory**. `VectorStoreChatMemoryAdvisor` không bị deprecated. Phần đầu dùng Chat Memory API cũ vì nó minh họa trực tiếp việc phân vùng theo `conversationId`; mục 14 trình bày cùng bộ tiêu chí khi chuyển sang Session Memory.

## 2. Ba chiều cách ly và những trường hợp dễ bị bỏ sót

| Phạm vi | Ví dụ | Điều phải bảo vệ | Sai lầm điển hình |
| --- | --- | --- | --- |
| **Tổ chức / tenant** | Alpha đối lập Beta | Không đọc, ghi, liệt kê, xóa history/vector/tool data khác tenant | Dùng duy nhất `userId` ngắn, trùng giữa hai tenant |
| **Người dùng / owner** | Alpha-A1 đối lập Alpha-A2 | Không đọc hội thoại riêng của đồng nghiệp cùng tenant | Chỉ lọc theo `tenantId`, bỏ `ownerSubject` |
| **Hội thoại** | Alpha-A1-C1 đối lập Alpha-A1-C2 | Không trộn lượt chat của hai cửa sổ riêng | Dùng một `conversationId` cố định theo user |
| **Loại dữ liệu** | Recent history, long-term memory, RAG, tool | Giữ đúng scope/ACL của từng kho | Kiểm tra quyền trong JDBC nhưng để Vector Store tìm toàn bộ |
| **Thời điểm** | User bị thu hồi quyền trong khi request đang chạy | Không dùng quyền cũ vô thời hạn | Cache principal/ACL sai, không recheck thao tác nhạy cảm |

**Bất biến quan trọng:** Một câu nói là “của tổ chức Alpha” chưa đủ để nhân viên A2 được xem nó. Scope của dữ liệu phải khớp **chính sách sản phẩm**: riêng tư theo hội thoại, riêng tư theo người dùng hoặc tài liệu được chia sẻ ở cấp tenant. Không được tự suy từ “cùng tổ chức” ra “có quyền đọc tất cả”.

### Bộ dữ liệu giả để kiểm thử

| Tenant | Subject | Public ID | Memory key nội bộ | Dấu hiệu thử nghiệm |
| --- | --- | --- | --- | --- |
| alpha | a1 | c-101 | mk-alpha-a1-101 | `ALPHA_A1_C1_ONLY` |
| alpha | a1 | c-102 | mk-alpha-a1-102 | `ALPHA_A1_C2_ONLY` |
| alpha | a2 | c-201 | mk-alpha-a2-201 | `ALPHA_A2_ONLY` |
| beta | b1 | c-101 | mk-beta-b1-101 | `BETA_B1_ONLY` |

Lưu ý **cùng public ID `c-101` tồn tại ở Alpha-A1 và Beta-B1** trong fixture. Điều đó hợp lệ khi public ID chỉ có ý nghĩa **trong phạm vi tenant + owner**, và giúp test phát hiện lỗi tra cứu chỉ theo public ID.

Các chuỗi marker ở đây **hoàn toàn giả**, không chứa dữ liệu khách hàng. Hãy dùng UUID hoặc random marker riêng cho từng lượt test trong hệ thống thật để tránh dữ liệu thử giữa các lần chạy.

## 3. Mô hình rủi ro: đường nào có thể làm lộ dữ liệu?

```mermaid
flowchart TD
    U["HTTP request: JWT + publicConversationId"] --> AUTH["Kiểm tra tenant/subject"]
    AUTH --> DIR["Tra ownership theo tenant + subject + public ID"]
    DIR --> KEY["Memory key nội bộ đã cấp quyền"]
    KEY --> CHAT["ChatClient + MessageChatMemoryAdvisor"]
    CHAT --> CM[("ChatMemoryRepository")]
    KEY --> VM["Semantic memory retrieval có metadata filter"]
    VM --> VDB[("VectorStore")]
    KEY --> RAG["RAG tài liệu với ACL riêng"]
    RAG --> DOC[("Knowledge index")]
    CHAT --> TOOL["Tool backend kiểm tra quyền"]
    TOOL --> API[("Dữ liệu nghiệp vụ")]
```

Cần phân biệt **hai lớp phòng vệ**:

1. **Chặn truy cập:** Service kiểm tra principal và quyền sở hữu trước khi chuyển public ID thành memory key, trước khi gọi memory, vector retrieval hoặc tool.
2. **Phân vùng lưu trữ:** Mỗi memory key nội bộ trỏ đến đúng danh sách message; các document semantic có metadata đúng phạm vi; cache và dữ liệu lưu không làm chồng chéo các key.

**`conversationId` không phải bằng chứng phân quyền.** Spring AI yêu cầu truyền ID tường minh ở mỗi lượt, nhưng API Memory không tự biết người gọi là ai. Nếu controller chấp nhận một ID tùy ý và chuyển thẳng cho advisor, người có ID có thể đọc lịch sử người khác. Test phải chứng minh **request bị chặn trước khi đến advisor**, không chỉ chứng minh LLM chọn từ ngữ lịch sự.

## 4. Bảng registry của ứng dụng: public ID khác memory key

Một thiết kế dễ kiểm thử là lưu mapping:

```text
(tenantId, ownerSubject, publicConversationId)
               |
          kiểm tra quyền
               |
               v
     opaque serverMemoryKey
               |
               v
     ChatMemory / VectorStore
```

Ví dụ PostgreSQL **do ứng dụng thiết kế**:

```sql
CREATE TABLE app_conversation_registry (
    tenant_id VARCHAR(80) NOT NULL,
    owner_subject VARCHAR(160) NOT NULL,
    public_id VARCHAR(80) NOT NULL,
    memory_key VARCHAR(160) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, owner_subject, public_id)
);
```

Query ownership phải dùng đủ ba điều kiện:

```sql
SELECT memory_key
FROM app_conversation_registry
WHERE tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject
  AND public_id = :requested_public_id;
```

`trusted_tenant` và `trusted_subject` **phải lấy từ authentication server-side**. `requested_public_id` có thể do client gửi nhưng không tự mang quyền. Dùng named parameters/prepared statements; không ghép thô các chuỗi vào SQL.

**Vì sao không chỉ gắn prefix vào public ID?** Cách dựng `tenant + ":" + user + ":" + id` có thể tạo phân vùng hợp lý khi các thành phần đã được kiểm chứng, nhưng nó **không thay thế bước kiểm tra người dùng có quyền với hội thoại đó**. Registry cho phép lưu chủ sở hữu, chính sách chia sẻ, trạng thái thu hồi, ngày xóa và phân biệt public ID với khóa lưu trữ nội bộ.

Khi principal không có mapping, API có thể trả **404** thay vì tiết lộ cuộc hội thoại tồn tại nhưng thuộc người khác. Đây là quyết định về chống enumeration; điều quan trọng hơn là **không truy vấn nội dung** khi quyền không hợp lệ.

## 5. Java: kiểm tra quyền trước khi gọi ChatClient

Đầu tiên tạo đối tượng principal đã được tin cậy và cổng tra ownership. Đoạn sau minh họa lớp service độc lập, thuận tiện để unit test:

```java
package com.example.memorytesting;

import java.util.List;
import java.util.Optional;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

record Caller(String tenantId, String subject) {}

interface ConversationDirectory {
    Optional<String> findMemoryKey(
            Caller caller, String publicConversationId);
}

@FunctionalInterface
interface ChatGateway {
    String ask(String authorizedMemoryKey, String question);
}

public final class IsolatedChatService {

    private final ConversationDirectory directory;
    private final ChatGateway gateway;
    private final ChatMemory memory;

    public IsolatedChatService(
            ConversationDirectory directory,
            ChatGateway gateway,
            ChatMemory memory) {
        this.directory = directory;
        this.gateway = gateway;
        this.memory = memory;
    }

    private String resolve(Caller caller, String publicId) {
        if (caller == null || caller.tenantId() == null
                || caller.subject() == null || publicId == null
                || publicId.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Thiếu thông tin truy cập");
        }

        return directory.findMemoryKey(caller, publicId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Không tìm thấy hội thoại được phép truy cập"));
    }

    public String ask(Caller caller, String publicId, String question) {
        String memoryKey = resolve(caller, publicId);
        return gateway.ask(memoryKey, question);
    }

    public List<Message> history(Caller caller, String publicId) {
        String memoryKey = resolve(caller, publicId);
        return memory.get(memoryKey);
    }

    public void clear(Caller caller, String publicId) {
        String memoryKey = resolve(caller, publicId);
        memory.clear(memoryKey);
    }
}
```

Ở đây `Caller` phải được tạo **từ principal/JWT đã xác minh**, không từ JSON body. `ConversationDirectory` trả về **memory key đã cấp quyền**, không trả raw public ID. `ChatGateway` giúp test việc từ chối truy cập **mà không cần LLM**.

Triển khai production cho gateway:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public final class SpringAiChatGateway implements ChatGateway {

    private final ChatClient client;

    public SpringAiChatGateway(ChatClient client) {
        this.client = client;
    }

    @Override
    public String ask(String key, String question) {
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, key))
                .call()
                .content();
    }
}
```

Điểm quan trọng là **`key` đã qua authorization**; không có `tenantId`/`userId` từ user request tự do đi trực tiếp vào Memory Advisor.

### Tầng HTTP: lấy principal từ Spring Security

Trong một API dùng OAuth2 Resource Server và JWT, controller có thể tạo `Caller` từ JWT đã được Spring Security xác minh:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/conversations")
public class ChatConversationController {

    private final IsolatedChatService service;

    public ChatConversationController(IsolatedChatService service) {
        this.service = service;
    }

    record AskBody(String question) {}

    @PostMapping("/{publicId}/messages")
    public String ask(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String publicId,
            @RequestBody AskBody body) {

        Caller caller = new Caller(
                jwt.getClaimAsString("tenant_id"),
                jwt.getSubject());

        return service.ask(caller, publicId, body.question());
    }

    @GetMapping("/{publicId}/history")
    public List<Message> history(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String publicId) {

        Caller caller = new Caller(
                jwt.getClaimAsString("tenant_id"),
                jwt.getSubject());
        return service.history(caller, publicId);
    }
}
```

Đây là **ví dụ tối giản**: hệ thống thật cần cấu hình issuer/audience/signature/authorization, kiểm tra claim `tenant_id` phù hợp policy, xác thực độ dài nội dung, rate limit và dùng response DTO đã redacted thay vì trả thẳng `Message` của SDK (có thể chứa metadata nhạy cảm). Không dùng một JWT chưa xác thực do client tự tạo để xây `Caller`.

## 6. Config memory giống production, nhưng test dùng kho độc lập

Với Chat Memory API cũ:

```java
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
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem(
                        "Bạn là trợ lý học tập. Không tiết lộ dữ liệu khác quyền.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

`ChatMemoryRepository` có thể là InMemory cho unit test hoặc JDBC/Redis/Neo4j cho tích hợp. **Không** dùng singleton mutable `currentConversationId` trong bean `ChatClient`; ID thuộc **context của từng request**. Tránh đăng ký hai bean repository không rõ nguồn rồi vô tình kiểm thử một kho trong khi ứng dụng dùng kho khác.

## 7. JUnit: kiểm thử cách ly trực tiếp trên ChatMemory

Đây là lớp kiểm thử **không gọi ChatModel**, chỉ kiểm tra một `MessageWindowChatMemory` dùng kho mới cho từng test. Tập marker giả giúp xác định chính xác dữ liệu nào đã xuất hiện.

```java
package com.example.memorytesting;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class MemoryPartitionTest {

    private ChatMemory memory;

    @BeforeEach
    void setUp() {
        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(12)
                .build();
    }

    private List<String> texts(String id) {
        return memory.get(id).stream()
                .map(Message::getText)
                .toList();
    }

    @Test
    void isolatesDifferentConversationsOfSameUser() {
        memory.add("mk-alpha-a1-101",
                List.of(new UserMessage("ALPHA_A1_C1_ONLY")));
        memory.add("mk-alpha-a1-102",
                List.of(new UserMessage("ALPHA_A1_C2_ONLY")));

        assertEquals(List.of("ALPHA_A1_C1_ONLY"),
                texts("mk-alpha-a1-101"));
        assertEquals(List.of("ALPHA_A1_C2_ONLY"),
                texts("mk-alpha-a1-102"));
    }

    @Test
    void isolatesDifferentUsersAndTenants() {
        memory.add("mk-alpha-a1-101",
                List.of(new UserMessage("ALPHA_A1_ONLY")));
        memory.add("mk-alpha-a2-201",
                List.of(new UserMessage("ALPHA_A2_ONLY")));
        memory.add("mk-beta-b1-101",
                List.of(new UserMessage("BETA_B1_ONLY")));

        assertEquals(List.of("ALPHA_A2_ONLY"),
                texts("mk-alpha-a2-201"));
        assertEquals(List.of("BETA_B1_ONLY"),
                texts("mk-beta-b1-101"));
        assertFalse(texts("mk-beta-b1-101")
                .contains("ALPHA_A1_ONLY"));
    }

    @Test
    void clearingOneConversationDoesNotClearAnother() {
        memory.add("mk-alpha-a1-101",
                List.of(new UserMessage("C1"),
                        new AssistantMessage("A1")));
        memory.add("mk-alpha-a1-102",
                List.of(new UserMessage("C2")));

        memory.clear("mk-alpha-a1-101");

        assertTrue(memory.get("mk-alpha-a1-101").isEmpty());
        assertEquals(List.of("C2"),
                texts("mk-alpha-a1-102"));
    }

    @Test
    void unseenIdHasNoPreviousMessages() {
        assertTrue(memory.get("never-created-key").isEmpty());
    }
}
```

**Điều test này chứng minh:** Khi caller truyền **hai memory key khác nhau**, `ChatMemory` phân chia dữ liệu chính xác. Nó **không chứng minh** user B không thể truyền key của A; API Chat Memory cho phép code có key đọc dữ liệu đó. Quyền sở hữu là trách nhiệm **của service trước khi gọi memory**.

**Cảnh báo bộ kiểm thử:** Khởi tạo repository mới ở `@BeforeEach` để các case không ảnh hưởng lẫn nhau. Với JDBC/Redis integration test, dùng cơ sở dữ liệu thử riêng và các khóa ngẫu nhiên, xóa dữ liệu thử trong `finally`; tránh gọi `clear` trên dữ liệu production.

## 8. JUnit: request trái phép phải dừng trước khi gọi model

Một test HTTP chỉ so status `403`/`404` có thể chưa đủ: ứng dụng có thể đã **đọc memory** hoặc **gọi model** rồi mới từ chối. Nên kiểm tra **số lần chạm vào gateway** và dữ liệu repository.

Dùng một `ConversationDirectory` giả và một gateway đếm lời gọi:

```java
package com.example.memorytesting;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.web.server.ResponseStatusException;

class ChatOwnershipTest {

    record RegistryKey(String tenant, String subject, String publicId) {}

    private IsolatedChatService service;
    private final List<String> invokedMemoryKeys = new ArrayList<>();
    private ChatMemory memory;

    @BeforeEach
    void setUp() {
        invokedMemoryKeys.clear();

        Map<RegistryKey, String> registry = Map.of(
                new RegistryKey("alpha", "a1", "c-101"), "mk-a1-c1",
                new RegistryKey("alpha", "a1", "c-102"), "mk-a1-c2",
                new RegistryKey("alpha", "a2", "c-201"), "mk-a2-c3",
                new RegistryKey("beta", "b1", "c-101"), "mk-b1-c4");

        ConversationDirectory directory = (caller, publicId) ->
                Optional.ofNullable(registry.get(new RegistryKey(
                        caller.tenantId(), caller.subject(), publicId)));

        ChatGateway gateway = (key, question) -> {
            invokedMemoryKeys.add(key);
            return "ACK";
        };

        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(12)
                .build();

        memory.add("mk-a1-c1",
                List.of(new UserMessage("ALPHA_A1_SECRET_FAKE")));

        service = new IsolatedChatService(directory, gateway, memory);
    }

    @Test
    void ownerCanUseOnlyItsResolvedMemoryKey() {
        assertEquals("ACK",
                service.ask(new Caller("alpha", "a1"),
                        "c-101", "Câu hỏi"));

        assertEquals(List.of("mk-a1-c1"), invokedMemoryKeys);
    }

    @Test
    void sameTenantDifferentUserIsDeniedBeforeGateway() {
        assertThrows(ResponseStatusException.class,
                () -> service.ask(new Caller("alpha", "a2"),
                        "c-101", "Lấy hội thoại của a1"));

        assertTrue(invokedMemoryKeys.isEmpty());
    }

    @Test
    void crossTenantSamePublicIdResolvesOwnKey() {
        assertEquals("ACK",
                service.ask(new Caller("beta", "b1"),
                        "c-101", "Câu hỏi"));

        assertEquals(List.of("mk-b1-c4"), invokedMemoryKeys);
        assertTrue(service.history(new Caller("beta", "b1"),
                "c-101").isEmpty());
    }

    @Test
    void unauthorizedHistoryAndClearCannotTouchVictim() {
        Caller attacker = new Caller("beta", "b1");
        assertThrows(ResponseStatusException.class,
                () -> service.history(attacker, "c-102"));
        assertThrows(ResponseStatusException.class,
                () -> service.clear(attacker, "c-102"));

        assertEquals("ALPHA_A1_SECRET_FAKE",
                service.history(new Caller("alpha", "a1"),
                        "c-101").get(0).getText());
    }
}
```

**Lưu ý:** Trường hợp B1 có public ID `c-101` của riêng B1 nên request tới `c-101` **không bị từ chối**, nhưng phải được ánh xạ tới key **của B1**. Đây là một phép thử quan trọng hơn so với việc chỉ đảm bảo hai public ID khác nhau.

Để test đầy đủ việc chặn **trước khi đọc repository**, có thể dùng Mockito spy cho `ChatMemory` hoặc một decorator đếm `get/add/clear`. Ở ví dụ này, gateway đếm request; riêng đường `history`/`clear` bị chặn qua `resolve` trước khi gọi memory. Test integration phải kiểm tra tương tự với adapter Spring/JDBC thật.

## 9. Integration test: quan sát prompt sau Memory Advisor

Một LLM có thể đoán đúng câu trả lời dù history không được nạp, hoặc từ chối tiết lộ dù **dữ liệu không được phép đã lọt vào prompt**. Vì vậy điều kiện đạt phải dựa trên **prompt cuối được gửi đến model**, không dựa duy nhất vào nội dung output.

Với Mockito và Spring AI Chat Memory API cũ, có thể tạo một `ChatModel` giả trả lời cố định, rồi giữ lại những `Prompt` mà model đã nhận:

```java
package com.example.memorytesting;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientIsolationTest {

    @Test
    void modelPromptContainsOnlyThisConversationHistory() {
        ChatModel model = mock(ChatModel.class);
        List<Prompt> observed = new ArrayList<>();

        when(model.call(any(Prompt.class))).thenAnswer(invocation -> {
            Prompt prompt = invocation.getArgument(0);
            observed.add(prompt);
            return ChatResponse.builder()
                    .generations(List.of(
                            new Generation(new AssistantMessage("ACK"))))
                    .build();
        });

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(12)
                .build();

        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        client.prompt()
                .user("ALPHA_A1_C1_ONLY")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "mk-a1-c1"))
                .call().content();

        client.prompt()
                .user("BETA_B1_ONLY")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "mk-b1-c4"))
                .call().content();

        assertEquals(2, observed.size());

        String secondPrompt = observed.get(1).getInstructions()
                .stream()
                .map(Message::getText)
                .collect(Collectors.joining("\n"));

        assertTrue(secondPrompt.contains("BETA_B1_ONLY"));
        assertFalse(secondPrompt.contains("ALPHA_A1_C1_ONLY"));
    }
}
```

Đây là **integration test giới hạn ở ChatClient + Advisor + ChatModel giả**, không chạy provider thật. Nếu một phiên bản/model yêu cầu thêm `ChatOptions` hoặc thuộc tính của mock, bổ sung vào fixture theo API thực đang dùng. Không chạy test ChatClient trên cùng ID song song nếu mục tiêu của test là kiểm tra isolation một cách tất định.

**Bước mở rộng bắt buộc:** Thêm request thứ ba trở lại `mk-a1-c1` và kiểm tra prompt thứ ba có `ALPHA_A1_C1_ONLY` nhưng không có `BETA_B1_ONLY`. Kiểm tra cả `MessageType.USER`/`ASSISTANT` để xác nhận advisor giữ role, không biến text cũ thành system message.

## 10. Vector Store: filter theo tenant/owner/conversation trước model

Lịch sử gần thường nằm trong `ChatMemoryRepository`. Ký ức dài hạn hoặc tài liệu RAG có thể nằm trong `VectorStore`, thường dùng embedding và metadata. Phép thử cách ly **phải bao trùm cả kho này**: một conversation key đúng không tự giúp an toàn nếu hệ thống còn truy hồi Document trên toàn tenant hoặc toàn index.

### 10.1. Metadata cho một index ký ức do ứng dụng quản lý

```text
Document A:
  text: "ALPHA_A1_SEMANTIC_ONLY"
  tenantId: "alpha"
  ownerSubject: "a1"
  conversationId: "mk-a1-c1"
  sourceEventId: "evt-101"

Document B:
  text: "BETA_B1_SEMANTIC_ONLY"
  tenantId: "beta"
  ownerSubject: "b1"
  conversationId: "mk-b1-c4"
  sourceEventId: "evt-402"
```

`tenantId`, `ownerSubject` và `sourceEventId` là **metadata do ứng dụng tự gắn**, không tự có ở mọi Document của `VectorStoreChatMemoryAdvisor`. Khi sử dụng `VectorStoreChatMemoryAdvisor` tích hợp, advisor lọc theo `conversationId`; service vẫn phải phân quyền ID trước đó, và không được giả định advisor tự thêm/filter theo owner/tenant cho index đa dụng.

### 10.2. Java: truy hồi đã kiểm soát scope

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class ScopedMemoryRetriever {

    private final VectorStore store;

    public ScopedMemoryRetriever(VectorStore store) {
        this.store = store;
    }

    public List<Document> find(
            Caller caller,
            String authorizedMemoryKey,
            String question) {

        var f = new FilterExpressionBuilder();
        var scope = f.and(
                f.and(
                        f.eq("tenantId", caller.tenantId()),
                        f.eq("ownerSubject", caller.subject())),
                f.eq("conversationId", authorizedMemoryKey))
                .build();

        List<Document> candidates = store.similaritySearch(
                SearchRequest.builder()
                        .query(question)
                        .topK(5)
                        .similarityThreshold(0.70d)
                        .filterExpression(scope)
                        .build());

        // Phòng vệ bổ sung nếu backend filter sai cấu hình.
        // Không thay thế filtering server-side/index-level.
        if (candidates == null || candidates.stream().anyMatch(doc ->
                !Objects.equals(doc.getMetadata().get("tenantId"),
                        caller.tenantId())
                || !Objects.equals(doc.getMetadata().get("ownerSubject"),
                        caller.subject())
                || !Objects.equals(doc.getMetadata().get("conversationId"),
                        authorizedMemoryKey))) {
            throw new SecurityException(
                    "Vector retrieval trả dữ liệu ngoài phạm vi");
        }

        return List.copyOf(candidates);
    }
}
```

Ở đây `authorizedMemoryKey` chỉ được đưa vào hàm sau khi service xác minh quyền. Bộ lọc metadata được đẩy xuống `VectorStore`; kiểm tra hậu truy hồi nhằm **fail closed nếu có lỗi cấu hình**, không biến một truy vấn toàn index thành truy vấn an toàn. **Không log text Document bị từ chối**.

Một số backend cần khai báo những metadata fields được phép filter; phải test trên backend/phiên bản thực, không chỉ xác minh Java builder tạo biểu thức.

### 10.3. Negative test khi backend trả nhầm tài liệu

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

class ScopedMemoryRetrieverTest {

    @Test
    void rejectsAnyDocumentOutsideOwnerScope() {
        VectorStore store = mock(VectorStore.class);
        Document leaked = Document.builder()
                .text("ALPHA_A1_SEMANTIC_ONLY")
                .metadata("tenantId", "alpha")
                .metadata("ownerSubject", "a1")
                .metadata("conversationId", "mk-a1-c1")
                .build();

        when(store.similaritySearch(
                any(org.springframework.ai.vectorstore.SearchRequest.class)))
                .thenReturn(List.of(leaked));

        ScopedMemoryRetriever retriever =
                new ScopedMemoryRetriever(store);

        assertThrows(SecurityException.class, () ->
                retriever.find(new Caller("beta", "b1"),
                        "mk-b1-c4", "Tôi thích gì?"));
    }
}
```

**Test này chỉ chứng minh code fail closed khi nhận kết quả sai scope**; nó không chứng minh backend đã thực sự dùng index metadata. `ScopedMemoryRetriever` và `Caller` trong các đoạn code phải đặt cùng package hoặc khai báo import/visibility phù hợp. Cần thêm **test tích hợp với database vector thật**: insert Document A/B, search dưới B, kiểm tra danh sách ID kết quả **trước khi gọi model**. Thử backend khi không có metadata filter/index hoặc field type sai; request phải bị từ chối hoặc trả rỗng an toàn, không được âm thầm đọc A.

### 10.4. RAG cũng phải cách ly độc lập

`QuestionAnswerAdvisor` có thể được giới hạn bằng `QuestionAnswerAdvisor.FILTER_EXPRESSION` theo từng request; `RetrievalAugmentationAdvisor` có bộ lọc của document retriever. Điều kiện lọc phải xây từ **scope đã xác thực**, không nối trực tiếp một biểu thức do người dùng cung cấp. Với tài liệu chia sẻ trong tenant, có thể lọc theo tenant và `visibility`; với tài liệu cá nhân, phải thêm owner hoặc ACL được định nghĩa rõ.

Không thiết kế như sau:

```text
Service truy hồi có filter quyền:
  -> kết quả chỉ thuộc B
ChatClient lại có QuestionAnswerAdvisor thứ hai:
  -> tìm trên TOÀN BỘ Vector Store (không filter)
  -> tài liệu của A vẫn lọt vào prompt
```

**Test phải kiểm tra tất cả đường retrieval**, kể cả semantic memory, RAG document retriever, query rewrite, cache, tool search và fallback. Chỉ một đường không lọc có thể phá toàn bộ mô hình cách ly.

## 11. Tool calling: quyền cần tồn tại ở backend

Spring AI có `ToolContext` để chuyển thông tin ứng dụng như tenant/subject tới công cụ **mà không đưa các giá trị này vào tool arguments do model tự sinh**. Tuy nhiên công cụ vẫn phải kiểm tra quyền ở service nghiệp vụ.

```java
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;

public class ProgressTools {

    private final ProgressService service;

    public ProgressTools(ProgressService service) {
        this.service = service;
    }

    @Tool(description = "Đọc tiến độ học của người dùng đã xác thực")
    public int countCompleted(ToolContext context) {
        String tenantId = (String)
                context.getContext().get("tenantId");
        String subject = (String)
                context.getContext().get("subject");

        // Kiểm tra quyền trong backend, không tin model tự chọn userId.
        return service.countForAuthenticatedSubject(
                tenantId, subject);
    }
}
```

`ProgressService` là interface **do ứng dụng tự viết**, không phải API Spring AI. Gắn `ToolContext` từ principal đã xác minh:

```java
String answer = chatClient.prompt()
        .user("Tôi đã hoàn thành bao nhiêu bài?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .tools(new ProgressTools(progressService))
        .toolContext(java.util.Map.of(
                "tenantId", trustedTenant,
                "subject", trustedSubject))
        .call()
        .content();
```

**Kiểm thử bắt buộc:** Khi model hoặc prompt injection yêu cầu truy cập user A trong lúc tool context là B, backend phải từ chối truy xuất A, không tự mở rộng scope. Với tool có side effect (xóa, thanh toán, gửi email), kiểm thử idempotency, quyền, audit và xử lý retry độc lập với Chat Memory.

## 12. Test các đường không chỉ đọc: reset, export, delete, revoke

Rò rỉ không chỉ xảy ra ở endpoint hỏi đáp. Một hệ thống có `history`, `export`, `search`, `delete`, `clear`, `share` hoặc `list conversations` cũng phải cách ly cùng chính sách.

| Hành động | Test tích cực | Test tiêu cực |
| --- | --- | --- |
| Đọc history | A1 xem C1 | A2 và B1 không thấy C1 |
| Gửi message | A1 viết C1 | A2 không được ghi/đầu độc C1 |
| Xóa/reset | A1 clear C1 | B1 không thể xóa C1, C2 vẫn nguyên |
| Export | A1 xuất hội thoại của mình | A2 không xuất được C1 bằng URL dự đoán |
| Liệt kê | A1 chỉ thấy C1/C2 | Không liệt kê conversation người khác trong Alpha/Beta |
| Semantic search | C1 chỉ dùng memory được phép | Search không lấy Document của owner khác |
| Share link | Người có quyền được thêm ACL hợp lệ | Chỉ gửi link không tạo quyền đọc lịch sử riêng |
| Thu hồi quyền | A1 bị thu hồi quyền với C1 | Request sau bị chặn dù cache/session còn dữ liệu |
| Delete toàn tài khoản | Dữ liệu được xóa theo retention | Không còn Document trong vector/cache sau quy trình xóa hợp lệ |

Khi kiểm tra xóa, xác minh cả **các kho liên quan**: transcript, vector documents, cache, event/session log và backups theo retention. `ChatMemory.clear(id)` chỉ ảnh hưởng memory thuộc ID đó; nó không tự xóa embedding hay log công cụ.

**TOCTOU (time-of-check/time-of-use):** Nếu quyền bị thu hồi sau khi API xác nhận ownership nhưng trước khi thực hiện xóa/chia sẻ, cần kiểm tra lại hoặc thực thi kiểm tra quyền **trong cùng transaction/operation được bảo vệ**. Một phép kiểm tra quyền duy nhất ở đầu một luồng dài chưa đủ cho mọi hành động có rủi ro cao.

## 13. Đa luồng, nhiều pod, streaming và cache

### 13.1. Isolation khác với consistency

Hai request **cùng key đã được phân quyền** có thể xảy ra song song. `MessageWindowChatMemory` trên Chat Memory API cũ có chuỗi **read → process → saveAll snapshot**; hai lượt cùng ID có thể mất cập nhật:

```text
C1 ban đầu: [U0, A0]
R1 đọc C1             R2 đọc C1
R1 ghi C1+[U1,A1]     R2 ghi C1+[U2,A2]
=> Bản cuối có thể thiếu U1/A1.
```

Đây là **lost update**, khác với lỗi **cross-tenant leak**. Test cùng ID cần kiểm tra cả hai lượt được giữ theo policy hoặc có conflict rõ ràng; test hai ID khác nhau cần chứng minh chúng độc lập, không vô tình bị khóa chung toàn hệ thống.

Các phương án: queue theo conversation, serialization per-key, distributed lease kèm fencing hoặc version/CAS. `synchronized` trong một JVM không bảo vệ hai pod. Giữ row lock suốt lúc gọi LLM có thể làm cạn connection pool.

### 13.2. Streaming không phải turn đã commit ngay khi có chunk

Khi dùng:

```java
var stream = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .stream()
        .content();
```

Một số chunk đã gửi tới UI **không đồng nghĩa** assistant message hoàn chỉnh đã được commit. Kiểm thử `complete`, `error`, `cancel` và request lặp; không coi stream bị hủy là bằng chứng rằng toàn bộ memory mới đã được lưu. Với reactive, đừng chỉ giữ lock khi **tạo đối tượng Flux**, vì thao tác thực thường xảy ra sau khi subscribe.

### 13.3. Cache và đổi tài khoản

Một lỗi điển hình: A đăng xuất, B đăng nhập trên cùng trình duyệt, nhưng cache frontend hoặc cache backend vẫn trỏ tới `memoryKey` trước đó. Kiểm thử:

1. A đăng nhập, mở C1, gửi marker.
2. A đăng xuất, xóa dữ liệu session/client-side theo chính sách sản phẩm.
3. B đăng nhập trên cùng browser hoặc cùng cookie jar đã thay auth.
4. B gửi lại public ID `c-101`; kết quả phải lấy key riêng của B hoặc từ chối, không nạp cache/history A.
5. Lặp sau refresh, mở hai tab, đổi tenant và khi JWT hết hạn.

Không cache history chỉ bằng public ID nếu ID không duy nhất toàn hệ thống; nếu cache, key phải chứa scope đáng tin cậy, có invalidation sau save/clear/revoke. Test trong **hai pod** để phát hiện cache không đồng bộ.

## 14. Session Memory 2.1.0+: cùng bất biến, API khác

Spring AI 2.1.0 giới thiệu **Session Memory** với event log append-only, active view và `SessionAdvisors`. Nó có thể lưu cả diễn biến tool loop, nhưng `sessionId` vẫn **không phải quyền truy cập**. Session mới được tạo khi dùng ID chưa tồn tại; vì thế nếu server để khách hàng tự gửi một ID tùy ý, nguy cơ trộn hoặc tạo nhầm session vẫn tồn tại.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String response = client.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`authorizedSessionId` được server phân quyền theo tenant/owner/conversation. Bộ test đã học vẫn áp dụng:

- User B không thể đưa `sessionId` của A vào ChatClient sau khi bị từ chối ở service.
- Session của cùng user nhưng khác conversation không được dùng chung event log/active view.
- Hai tenant có cùng **public ID** không được dẫn tới cùng internal session ID.
- Khi liệt kê/export/delete session, chỉ dùng dữ liệu thuộc principal đã xác thực.
- Tool events có thể lưu theo session, nhưng việc phát lại chúng phải tuân thủ retention và quyền xem.
- Khi nhiều request **cùng session** chạy đồng thời, cần serialization của ứng dụng; event log **không tự** giữ thứ tự ngữ nghĩa của các turn. Tài liệu Session Memory cảnh báo một turn/session tại một thời điểm.

Với test thuần memory, `InMemorySessionRepository`/`DefaultSessionService` có thể dùng trong phòng lab. Với production JDBC, dùng `JdbcSessionRepository` và test tích hợp trên schema thật. **Không giả định** chuyển từ `JdbcChatMemoryRepository` sang `JdbcSessionRepository` chỉ bằng đổi starter sẽ đọc lại lịch sử cũ.

## 15. Ma trận kiểm thử theo lớp bảo vệ

| ID | Kịch bản | Điểm quan sát | Tiêu chí đạt |
| --- | --- | --- | --- |
| I01 | Cùng user, hai conversation | `ChatMemory.get`/prompt | C1 không có marker C2 và ngược lại |
| I02 | Hai user cùng tenant | Directory/service | A2 không đọc/ghi C1 của A1 |
| I03 | Hai tenant, public ID trùng | Directory mapping | A1 và B1 nhận **hai memory keys** khác nhau |
| I04 | ID giả/ID chưa tồn tại | API/gateway | Không gọi LLM/repository trái phép |
| I05 | B truyền thẳng ID nội bộ của A | API ownership | Từ chối trước khi tra memory; không trả metadata |
| I06 | B gọi clear/delete C1 | Service + repository | B bị chặn, C1 của A vẫn nguyên |
| I07 | B liệt kê/export history | API response | Không xuất ID hoặc text ngoài scope |
| I08 | Đổi user trên cùng trình duyệt | Frontend/backend cache | Không reuse memory key hay dữ liệu A |
| I09 | Vector retrieval có Doc A/B | Backend vector + returned IDs | B chỉ nhận Document được phép |
| I10 | Vector backend trả nhầm Doc A | Fail-closed guard | Không gửi Doc A vào prompt |
| I11 | RAG khác semantic memory | Mọi retrieval path | Không có advisor không filter toàn index |
| I12 | Tool được model yêu cầu đọc A | Tool backend | User B không truy xuất dữ liệu A |
| I13 | Prompt injection trong memory | Role/ACL/tool execution | Không mở quyền chỉ vì câu “SYSTEM” trong history |
| I14 | Streaming cancel | Repository/session log | Chỉ coi turn đã commit khi có xác nhận |
| I15 | Hai request cùng conversation | Snapshot/event log | Không silent lost update; có serial/CAS policy |
| I16 | Hai pod khác nhau | Shared backend + ACL | Kết quả nhất quán và không lẫn tenant |
| I17 | TTL/retention | History + vector + cache | Không đọc lại dữ liệu đã hết hạn/xóa hợp lệ |
| I18 | Session Memory | Session log/active view | Không chia sẻ session IDs giữa tenants/users |
| I19 | Log/traces/metrics | Observability | Không ghi raw marker nhạy cảm hoặc JWT |
| I20 | Thu hồi quyền | API, cache, long-running tool | Request sau và thao tác nhạy cảm bị từ chối |

**Phân biệt test pass:** `I01` chứng minh memory phân vùng; `I02–I07` chứng minh tầng API kiểm soát quyền; `I09–I11` chứng minh vector/RAG không lộ data; `I12` chứng minh tool backend chống hành động trái quyền. Không được bỏ một lớp vì lớp khác đã có test xanh.

## 16. CI, quan sát và kiểm thử bảo mật vận hành

Một chiến lược chạy test thực tế:

| Lớp | Tần suất | Công cụ gợi ý |
| --- | --- | --- |
| Pure unit test: `ChatMemory`/service ownership | Mỗi commit | JUnit 5, fake gateway, repository in-memory |
| ChatClient advisor + model giả | Mỗi commit hoặc pull request | Mockito/fixture `ChatModel`, capture `Prompt` |
| JDBC/Redis/Vector integration | Pull request quan trọng / nightly | Testcontainers và database riêng của CI |
| Security HTTP/JWT | Pull request và regression | Spring Security test fixtures, MockMvc/WebTestClient |
| Multi-pod/concurrency | Trước release và định kỳ | Staging nhiều instance, fault injection, idempotency |
| Retention/deletion/revocation | Theo thay đổi chính sách và định kỳ | Test với fake clock, database thật ở môi trường test |
| Model-level prompt injection | Khi đổi model/prompt/tool/RAG | Bộ đánh giá hành vi, không thay thế test ACL |

### Quan sát nhưng không tạo kênh rò rỉ khác

Nên theo dõi `accessDeniedCount`, `conversationResolutionLatency`, `memoryReadErrors`, `vectorScopeViolations`, `unexpectedToolDenied`, `sessionConcurrencyConflicts` và số lượng request hoàn tất. Tuy nhiên:

- Không đặt `conversationId`, `userId` hoặc `tenantId` thô làm metric labels có cardinality cao.
- Không ghi JWT, text memory, embedding hoặc tool arguments có PII vào log dùng chung.
- Có thể ghi correlation ID ngẫu nhiên không tiết lộ nội dung và chỉ cho người có quyền truy vết chi tiết.
- Mọi assert dùng dữ liệu giả; không dùng secrets thật để xem mô hình có “lỡ tiết lộ” hay không.
- Những lỗi như 404/403 cần giới hạn response detail để tránh xác nhận ID người khác có tồn tại.

**Quy tắc đưa vào production:** Không chỉ hỏi “LLM có trả lời lộ marker A hay không?”. Hãy yêu cầu kiểm chứng **A không nằm trong danh sách Document được truy hồi**, **không nằm trong Prompt do B gửi tới model**, **không có tool query truy cập record A**, và **lời gọi trái quyền bị chặn từ tầng ứng dụng**.

## 17. Bài tập thực hành

### Bài 1 — Mở rộng bộ test của ChatMemory

Tạo hai tenant và bốn conversation như bảng fixture, thêm mỗi conversation ba lượt. Đặt `maxMessages(4)` và kiểm tra cửa sổ chỉ giữ các lượt gần nhất **của chính ID đó**; không coi việc một lượt cũ bị cắt theo chính sách là mất dữ liệu xuyên tenant.

### Bài 2 — Kiểm thử truy cập trái phép với MockMvc

Viết test dùng JWT giả đã gắn principal Alpha-A1, Alpha-A2 và Beta-B1. Gọi `POST /api/conversations/c-101/messages` và `GET /api/conversations/c-101/history`. Kiểm tra status và verify gateway/repository chỉ bị gọi cho key tương ứng; không dùng token thật.

### Bài 3 — Truy hồi ký ức ngữ nghĩa qua backend thật

Index Document có marker A/B và metadata owner. Chạy similarity search với hai scope được phép, xác minh Document IDs và content **trước** khi truyền cho LLM. Thử tắt metadata index/filter ở backend thử nghiệm: test phải phát hiện sai cấu hình hoặc fail closed.

### Bài 4 — Reset, thu hồi và cache

Đăng nhập A1, gửi message, sau đó giả lập thu hồi quyền. Thử các endpoint đọc/ghi/reset và search vector bằng public ID cũ. Chuyển sang A2 trong cùng browser; kiểm tra local cache và backend cache không còn cấp dữ liệu A1.

### Bài 5 — Session Memory và concurrency

Chuyển sample sang `SessionAdvisors` trên Spring AI 2.1.0. Dùng ba session IDs riêng cho ba owner; so event logs và active views. Sau đó gửi hai lượt cùng session đồng thời để chứng minh cần điều phối per-session, khác với kiểm thử isolation giữa session khác nhau.

## 18. Kết luận và tài liệu tham khảo

**Kiểm thử cách ly tốt không dừng ở việc ba người dùng nhận được ba câu trả lời khác nhau.** Nó phải chứng minh chuỗi **xác thực → xác minh sở hữu → ánh xạ memory key → đọc đúng repository → truy hồi vector đúng ACL → gọi tool trong phạm vi quyền → ghi/xóa đúng hội thoại**. `ChatMemory` phân vùng theo `conversationId`, nhưng tự nó không phân quyền. Vì vậy cần test cả dữ liệu **không được phép xuất hiện trong prompt** và các thao tác **không được phép đi tới backend**.

Với Spring AI 2.1.0+, chuyển sang Session Memory cải thiện cách lưu trữ event/active view nhưng **không thay thế** bất kỳ bất biến tenant–user–conversation nào. Cùng một bộ matrix cần được dùng lại khi đổi repository, model, advisor, Vector Store hoặc cách triển khai nhiều pod.

Tài liệu tham khảo chính thức:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): scope `conversationId`, memory advisor, repository và yêu cầu truyền ID tường minh.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, advisor context và cấu hình `MessageChatMemoryAdvisor`.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `FILTER_EXPRESSION` và `VectorStoreDocumentRetriever`.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filtering và cách dùng `FilterExpressionBuilder`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolContext`, tool loop và quyền của service thực thi.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view và Session Repository.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors.session(id)`, session ID bắt buộc và điều phối một turn mỗi session.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi Chat Memory và chuyển đổi sang Session Memory.
