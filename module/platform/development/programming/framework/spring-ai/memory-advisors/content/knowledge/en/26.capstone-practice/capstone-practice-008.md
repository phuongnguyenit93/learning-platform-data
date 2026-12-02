# Thực nghiệm gọi công cụ trong cuộc hội thoại có bộ nhớ

> **Chương:** Thực hành tổng hợp  
> **Module:** `SPRING_AI_MEMORY_ADVISORS`  
> **Mục tiêu module:** Quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor của `ChatClient`; giới hạn cửa sổ thông điệp, bổ sung trí nhớ ngữ nghĩa qua Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.  
> **Nhánh thực hành:** Spring AI **2.0.x**, Java **17+**, Spring Boot và một `ChatModel` hỗ trợ tool calling. Ví dụ tập trung vào bộ nhớ `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`; mục 20 giải thích chuyển sang Session Memory từ 2.1.x.

## 1. Đề bài capstone: trợ giảng tra cứu học phần và nhớ những gì đã tra

Xây một trợ giảng học Java/Spring AI có khả năng:

1. Dùng **công cụ Java** để tra cứu dữ liệu học phần do ứng dụng cung cấp, thay vì tự đoán.
2. Trả lời người học bằng ngôn ngữ tự nhiên dựa trên **kết quả công cụ thực tế**.
3. Ở lượt tiếp theo, nhớ **kết luận được lưu trong memory** khi người học hỏi “Bài vừa tra dài bao nhiêu phút?”.
4. Phân biệt việc mô hình **đã gọi công cụ** với việc nó chỉ **tự nói rằng đã tra**.
5. Quan sát `MessageWindowChatMemory`: xem role, thứ tự, số message, giới hạn cửa sổ; chứng minh tool messages trung gian **không được lưu mặc định**.
6. Chạy thử hai hội thoại khác nhau và xác nhận memory không trộn giữa học viên A và B.
7. Nêu rủi ro khi retry, stream bị hủy, tool có side effect và chuyển sang semantic memory/Vector Store.

**Câu hỏi tình huống:** “Học phần `AI-MEM-01` dài bao nhiêu phút?” — model phải quyết định có gọi `lookupLesson` không, công cụ trả metadata có kiểm soát, rồi model tạo câu trả lời. Lượt sau hỏi “Học phần đó có yêu cầu học trước gì không?” để kiểm tra trí nhớ theo conversation ID.

### 1.1. Tiêu chí nghiệm thu định lượng

| Mã | Điều kiện đạt | Phép đo đáng tin |
| --- | --- | --- |
| C1 | Tool tra học phần được gọi thật khi model yêu cầu | Counter/observation tại phương thức `@Tool`, không đọc lời tự nhận của LLM |
| C2 | Tool trả dữ liệu khớp catalogue ứng dụng | Assert kết quả Java từ tool; quan sát nội dung final |
| C3 | Một lượt tool hoàn tất lưu USER và ASSISTANT final | `chatMemory.get(conversationId)` với role/order |
| C4 | Không thấy `ToolResponseMessage` trung gian trong memory mặc định | Kiểm tra `MessageType` của snapshot |
| C5 | Lượt hỏi tiếp theo dùng đúng memory của hội thoại | Truyền **cùng** `ChatMemory.CONVERSATION_ID`; kiểm snapshot/prompt |
| C6 | Hai thread có ID khác nhau không chia memory | Assert snapshot A/B và quyền sở hữu |
| C7 | Không dùng `"default"` chung cho nhiều học viên | Canonical ID do backend cấp/tra sau xác thực |
| C8 | Retry/cancel không được coi là exactly-once tự động | Có chính sách idempotency/khả năng hoàn tác hoặc reconciliation |

**Mức bảo đảm:** test thuần Java chứng minh tool logic và memory rules; lần chạy với LLM thật chứng minh tool loop được tích hợp. LLM có thể chọn **không gọi công cụ** dù prompt yêu cầu; trường hợp đó bài thực nghiệm **chưa đạt C1**, không nên tự coi là thành công.

## 2. Sơ đồ kiến trúc: tool loop và memory có những vòng đời khác nhau

```mermaid
flowchart TD
    U["Học viên hỏi"] --> AUTH["Service: xác thực và kiểm quyền thread"]
    AUTH --> CC["ChatClient<br/>request context: CONVERSATION_ID"]
    CC --> MEM["MessageChatMemoryAdvisor<br/>load short-term history"]
    MEM --> TOOL["ToolCallingAdvisor<br/>mặc định tự đăng ký"]
    TOOL --> MODEL["ChatModel hỗ trợ tool calling"]
    MODEL --> DEC{"Model yêu cầu gọi tool?"}
    DEC -->|Có| MANAGER["ToolCallingManager"]
    MANAGER --> J["Java @Tool: lookupLesson"]
    J --> MANAGER
    MANAGER --> RESPONSE["ToolResponseMessage vào vòng LLM"]
    RESPONSE --> MODEL
    DEC -->|Không, final| MEM
    MEM --> REPO[("ChatMemoryRepository<br/>USER + final ASSISTANT")]
    MEM --> OUT["Trả câu trả lời"]
```

**Luồng thường gặp (Spring AI 2.0.x):**

1. `MessageChatMemoryAdvisor` đọc memory theo `conversationId` và đưa vào prompt.
2. `ToolCallingAdvisor` nhận model response có tool call, rồi ủy quyền cho `ToolCallingManager` chạy callback Java.
3. Kết quả tool trở thành `ToolResponseMessage` cho **lần gọi model kế tiếp trong cùng tool loop**.
4. Model trả final answer; memory Advisor ghi dữ liệu của lượt logic vào `ChatMemory`.

Mô hình chỉ sinh **yêu cầu gọi tool**, không trực tiếp gọi Java method; framework/application mới thực hiện. Không thể suy tool chạy chỉ vì người dùng có câu “hãy dùng công cụ”.

### 2.1. Những kho dữ liệu và nguồn sự thật

| Thành phần | Dữ liệu | Có phải chat memory không? |
| --- | --- | --- |
| `LessonCatalogTools` | Metadata học phần (tên, thời lượng, tiên quyết) | **Không**; đây là nguồn nghiệp vụ |
| `ToolContext` | Tenant ID, trace/request ID do server cấp | **Không**; context nội bộ cho tool execution |
| `ToolCallingAdvisor` | Chuỗi tool calls/responses trong **lượt đang chạy** | Không phải persistent memory mặc định |
| `MessageWindowChatMemory` | Các message gần đây theo conversation ID | **Có**, short-term context |
| `ChatMemoryRepository` | Snapshot của message memory | Backend lưu trữ memory |
| `VectorStoreChatMemoryAdvisor` | Các document gần nghĩa của lượt cũ | Semantic memory, tùy chọn ở bài mở rộng |
| Full chat history/event log | Các sự kiện/tác vụ/argument đã xác thực, phục vụ audit | Phải thiết kế **riêng** khi cần full transcript |

Ở chế độ mặc định, memory **không tự thành sổ ghi lịch sử đầy đủ của tool**. Bạn sẽ kiểm chứng trực tiếp ở mục 10.

## 3. Chuẩn bị môi trường

Đề xuất: JDK 17+, dự án Spring Boot **tương thích với Spring AI 2.0.x** đã pin BOM, một model/provider hỗ trợ tool calling. Dùng dữ liệu học phần **giả**, không đưa API key hoặc thông tin riêng tư vào bài thực hành.

### 3.1. Maven dependencies minh họa

```xml
<!-- Phải import Spring AI BOM tương thích phiên bản Spring Boot đang dùng.
     Chọn starter model/provider có hỗ trợ tool calling. -->
<dependencies>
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
```

Nếu provider không phải OpenAI, thay bằng starter tương ứng. Đừng nhầm việc dùng model **hỗ trợ tool calling** với việc chỉ khai báo `@Tool`: provider và model chọn phải nhận tool definitions và trả tool-call messages theo schema.

`ChatMemory` và `MessageWindowChatMemory` nằm trong những API model của Spring AI; ở đây dùng `InMemoryChatMemoryRepository` để chạy thử mà không cần khởi động database. Khi chuyển production, một kho persistent như JDBC/NoSQL phải được cấu hình riêng và kiểm tra compatibility với từng loại message.

### 3.2. Cấu hình tối thiểu và API key

Ví dụ cấu hình khi sử dụng OpenAI-compatible starter:

```yaml
# application.yml minh họa - KHÔNG ghi API key thật vào repository
spring:
  ai:
    openai:
      chat:
        options:
          model: YOUR_TOOL_CAPABLE_MODEL
```

API key được cung cấp bằng **biến môi trường hoặc secret manager** phù hợp starter, không hard-code trong tool code hay transcript. Với CI không có provider/network, chỉ chạy unit test thuần Java và fake model; bài thực nghiệm tool calling thực có thể chạy opt-in tại môi trường phát triển được cấp quyền.

### 3.3. Kiểm tra trước khi bắt đầu

- [ ] Project compile với **một bộ** Spring AI BOM và Spring Boot tương thích.
- [ ] Import được `org.springframework.ai.tool.annotation.Tool` và `ToolParam`.
- [ ] Model hỗ trợ function/tool calling, không chỉ text generation.
- [ ] `ChatClient` tự dùng `ToolCallingAdvisor` mặc định (không tắt auto-register).
- [ ] Có cách sinh/tra canonical `conversationId` từ backend và không dùng cùng ID cho hai người.
- [ ] Chỉ dùng công cụ **read-only** ở vòng thí nghiệm đầu để không tạo side effect ngoài ý muốn.

## 4. Định nghĩa công cụ học phần: dữ liệu xác định, không phụ thuộc LLM

Thiết kế hai tool **không thay đổi dữ liệu**:

- `lookupLesson(code)` trả metadata chính xác cho học phần có mã `AI-MEM-01` hoặc `AI-TOOLS-02`.
- `estimateStudyMinutes(minutesPerPass, passes)` tính thời lượng ôn tập nếu model muốn lập kế hoạch nhiều vòng.

`ToolContext` mang thông tin tenant/trace do backend cấp; **nó không phải tham số JSON mà model tự chọn**.

```java
package com.example.learning.capstone;

import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class LessonCatalogTools {

    public record LessonInfo(
            String code,
            String title,
            int durationMinutes,
            String prerequisite) {}

    private static final Map<String, LessonInfo> CATALOG = Map.of(
            "AI-MEM-01",
            new LessonInfo("AI-MEM-01",
                    "ChatMemory và cửa sổ hội thoại", 40, "Java records"),
            "AI-TOOLS-02",
            new LessonInfo("AI-TOOLS-02",
                    "Tool calling với ChatClient", 35, "AI-MEM-01"));

    private final AtomicInteger lookupCount = new AtomicInteger();
    private final AtomicInteger estimateCount = new AtomicInteger();

    @Tool(name = "lookupLesson",
            description = "Tra cứu dữ liệu học phần theo mã chính xác; "
                    + "phải dùng công cụ khi hỏi tên, thời lượng hoặc tiên quyết.")
    public LessonInfo lookupLesson(
            @ToolParam(description =
                    "Mã học phần, ví dụ AI-MEM-01 hoặc AI-TOOLS-02")
                    String lessonCode,
            ToolContext toolContext) {

        String tenantId = requireTenantId(toolContext);
        // Fixture công khai cho mọi tenant đã được xác thực.
        // Với dữ liệu private, repository PHẢI filter theo tenantId.
        if (!Set.of("academy-A", "academy-B").contains(tenantId)) {
            throw new SecurityException("Tenant not permitted");
        }

        if (lessonCode == null || lessonCode.isBlank()) {
            throw new IllegalArgumentException("Missing lesson code");
        }
        lookupCount.incrementAndGet();
        LessonInfo found = CATALOG.get(lessonCode);
        return found != null
                ? found
                : new LessonInfo(lessonCode,
                        "NOT_FOUND", 0, "NONE");
    }

    @Tool(name = "estimateStudyMinutes",
            description = "Tính tổng số phút ôn tập từ số phút mỗi lượt "
                    + "và số lần học; không đọc hay ghi dữ liệu người dùng.")
    public int estimateStudyMinutes(
            @ToolParam(description = "Số phút của một lượt học, từ 1 đến 300")
                    int minutesPerPass,
            @ToolParam(description = "Số lần lặp lại, từ 1 đến 10")
                    int passes) {

        if (minutesPerPass < 1 || minutesPerPass > 300
                || passes < 1 || passes > 10) {
            throw new IllegalArgumentException("Invalid study estimate");
        }
        estimateCount.incrementAndGet();
        return Math.multiplyExact(minutesPerPass, passes);
    }

    private static String requireTenantId(ToolContext toolContext) {
        if (toolContext == null
                || !(toolContext.getContext().get("tenantId")
                        instanceof String tenantId)
                || tenantId.isBlank()) {
            throw new SecurityException("Missing verified tenant scope");
        }
        return tenantId;
    }

    public int lookupCount() { return lookupCount.get(); }
    public int estimateCount() { return estimateCount.get(); }
}
```

### 4.1. Hợp đồng của tool

| Đầu vào | Kết quả xác định | Tác dụng phụ |
| --- | --- | --- |
| `lookupLesson("AI-MEM-01")` | `ChatMemory và cửa sổ hội thoại, 40 phút, tiên quyết Java records` | Chỉ tăng counter đo thí nghiệm |
| `lookupLesson("AI-TOOLS-02")` | `Tool calling với ChatClient, 35 phút, tiên quyết AI-MEM-01` | Chỉ tăng counter |
| `lookupLesson("UNKNOWN")` | `NOT_FOUND` | Không truy xuất kho khác |
| `estimateStudyMinutes(40, 2)` | `80` | Chỉ tăng counter |
| `estimateStudyMinutes(40, 0)` | Ném `IllegalArgumentException` | Không tính kết quả |

Trong thí nghiệm này, `Map` chứa dữ liệu **giả và công khai**, nên kiểm tenant chỉ là lớp minh họa kiểm context. Với dữ liệu thật theo học viên, công cụ phải truy vấn `lessonRepository.findByTenantAndCode(verifiedTenant, code)` (hoặc ACL tương đương), **không** cho phép model tự truyền tenant ID để đọc tenant khác.

**Phân biệt:** counter là **instrumentation** giúp kiểm tool có thực sự chạy, không phải bằng chứng chống duplicate side effect. Một retry có thể gọi `lookupLesson` hai lần; ở đây tool read-only nên không gây sửa dữ liệu, nhưng vẫn phát sinh token/chi phí model.

### 4.2. Vì sao ToolContext không phải Advisor context?

```java
// Context dùng trong @Tool, không tự cấp ID cho Memory Advisor:
.toolContext(Map.of("tenantId", "academy-A"))

// Context dùng trong Memory Advisor, không tự đến ToolContext:
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
```

Hai API có **đường truyền khác nhau**. `ToolContext` không được gửi trực tiếp tới model; còn `ChatMemory.CONVERSATION_ID` được Advisor dùng để chọn thread. Nếu công cụ cần tenant ID, truyền từ service đã xác thực bằng `.toolContext(...)`; nếu memory cần conversation ID, cấp bằng `.advisors(...)`. Đặt một key đúng ở nơi sai sẽ gây lỗi khó nhận ra.

## 5. Cấu hình ChatMemory và ChatClient một lần

`MessageWindowChatMemory` giúp tạo một **cửa sổ ngữ cảnh**. Trong thí nghiệm này chọn `maxMessages(8)` để dễ quan sát eviction sau nhiều lượt.

```java
package com.example.learning.capstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CapstoneConfiguration {

    @Bean
    ChatMemory experimentMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(8)
                .build();
    }

    @Bean
    LessonCatalogTools lessonCatalogTools() {
        return new LessonCatalogTools();
    }

    @Bean
    ChatClient experimentChatClient(
            ChatModel chatModel, ChatMemory experimentMemory) {
        return ChatClient.builder(chatModel)
                .defaultSystem("""
                        Bạn là trợ giảng Spring AI, trả lời tiếng Việt.
                        Khi cần biết dữ liệu học phần, hãy dùng công cụ
                        lookupLesson thay vì tự tạo thông tin.
                        Nếu không có bằng chứng từ tool hoặc history,
                        hãy nói không biết; không bịa thời lượng.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(experimentMemory).build())
                .build();
    }
}
```

**Không khai báo thêm `ToolCallingAdvisor` lần thứ hai.** Trên Spring AI 2.0.x, `DefaultChatClient` tự đăng ký một Tool Advisor mặc định khi tool calling được bật. Nếu ứng dụng đã có một `ToolCallingAdvisor` do mình đăng ký, kiểm tra cấu hình thay thế và bảo đảm chỉ có **một** tool advisor trong chain. Đồng thời đừng vô tình tắt `spring.ai.chat.client.tool-calling.enabled` trong config thí nghiệm.

`ChatClient` có thể tái sử dụng giữa nhiều request, nhưng **conversation ID và tool context được cấp riêng cho từng lượt**. Đừng lưu `currentConversationId` làm field mutable của bean singleton.

### 5.1. Vì sao không đặt toàn bộ tool vào defaultTools?

`.defaultTools(catalogTools)` khiến tool có mặt trên những lời gọi được tạo từ ChatClient đó. Bài này dùng `.tools(catalogTools)` **theo request** để quan sát:

- Lượt 1: có tool, model có khả năng gọi catalogue.
- Lượt 2: **không cung cấp tool**, nên câu trả lời chỉ có thể dựa vào prompt/system/memory hiện có (hoặc suy đoán; cần test memory).

Khi có tool thay đổi dữ liệu hoặc tool theo tenant, cung cấp chúng có điều kiện tại thời điểm gọi thường dễ kiểm soát quyền hơn mặc định mở cho mọi request.

## 6. Service cấp conversation ID và tool context theo đúng scope

Định nghĩa port nghiệp vụ `ConversationAccess`. Đầu vào từ người dùng là `threadId`; service phải kiểm tra quyền rồi lấy một `conversationId` chuẩn tắc.

```java
package com.example.learning.capstone;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.stereotype.Service;

record VerifiedLearner(String tenantId, String learnerId) {}

interface ConversationAccess {
    String requireOwnedConversationId(
            VerifiedLearner learner, UUID threadId);
}

@Service
public final class ToolMemoryExperimentService {

    private final ChatClient chatClient;
    private final ChatMemory memory;
    private final ConversationAccess access;
    private final LessonCatalogTools catalog;

    public ToolMemoryExperimentService(
            ChatClient chatClient,
            ChatMemory memory,
            ConversationAccess access,
            LessonCatalogTools catalog) {

        this.chatClient = Objects.requireNonNull(chatClient);
        this.memory = Objects.requireNonNull(memory);
        this.access = Objects.requireNonNull(access);
        this.catalog = Objects.requireNonNull(catalog);
    }

    public String askWithTools(
            VerifiedLearner learner, UUID threadId,
            UUID requestId, String question) {

        checkInput(learner, threadId, question);
        Objects.requireNonNull(requestId, "requestId");
        String conversationId =
                access.requireOwnedConversationId(learner, threadId);

        return chatClient.prompt()
                .user(question)
                .tools(catalog)
                .toolContext(Map.of(
                        "tenantId", learner.tenantId(),
                        "requestId", requestId.toString()))
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }

    public String askFromMemory(
            VerifiedLearner learner, UUID threadId, String question) {

        checkInput(learner, threadId, question);
        String conversationId =
                access.requireOwnedConversationId(learner, threadId);

        // KHÔNG cung cấp tool ở lượt này.
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }

    // CHỈ dùng trong test / lab có kiểm tra owner;
    // không tự tạo REST endpoint trả transcript thô cho người dùng.
    public List<Message> snapshotForLab(
            VerifiedLearner learner, UUID threadId) {
        String id = access.requireOwnedConversationId(learner, threadId);
        return List.copyOf(memory.get(id));
    }

    public void clearForLab(
            VerifiedLearner learner, UUID threadId) {
        String id = access.requireOwnedConversationId(learner, threadId);
        memory.clear(id);
    }

    private static void checkInput(
            VerifiedLearner learner, UUID threadId, String question) {

        if (learner == null || learner.tenantId() == null
                || learner.tenantId().isBlank()
                || learner.learnerId() == null
                || learner.learnerId().isBlank()
                || threadId == null || question == null
                || question.isBlank()) {
            throw new IllegalArgumentException("Invalid chat request");
        }
    }
}
```

**Điểm cần nhận xét:**

- `ChatMemory.CONVERSATION_ID` được cấp **cho cả lượt gọi có tool và lượt không tool**. Thiếu nó khiến Memory Advisor nhánh 2.0.x ném `IllegalArgumentException`.
- `ToolContext` lấy `tenantId` từ `VerifiedLearner` đã được tầng xác thực tạo, không đọc từ text do LLM đoán ra. Dữ liệu ToolContext **không được gửi trực tiếp** đến model như tool argument.
- `requestId` ở đây chỉ là **correlation ID**. Việc truyền ID vào ToolContext **không tự làm lời gọi idempotent**; mục 15 sẽ bổ sung thiết kế chống xử lý trùng.
- `ConversationAccess` là port nghiệp vụ **do ứng dụng triển khai**, không có sẵn trong Spring AI. Tên `VerifiedLearner` không tạo ra bảo đảm xác thực nếu caller tự khởi tạo nó từ JSON chưa xác minh.
- `snapshotForLab`/`clearForLab` hỗ trợ thực nghiệm nhưng **không** được xem là API xóa/lấy toàn bộ dữ liệu production. `clear` chỉ làm sạch memory đã chọn, không tự xóa full chat history và vector.
- Nếu hệ thống thật có `ChatClient` được cấu hình bằng nhiều bean, hãy xác minh `experimentChatClient` dùng đúng `experimentMemory` đang quan sát.

## 7. Cấp thread giả an toàn cho bài lab

Để các đoạn Java có thể chạy trong môi trường demo mà không cần xây hệ thống đăng nhập, dùng một port `ConversationAccess` **in-memory chỉ dành cho lab**. Identity được runner/test tự cấp từ fixture, không từ request HTTP.

```java
package com.example.learning.capstone;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
public final class DemoConversationAccess implements ConversationAccess {

    private record OwnerKey(
            String tenantId, String learnerId, UUID threadId) {}

    private final Map<OwnerKey, String> conversations =
            new ConcurrentHashMap<>();

    public UUID createThreadFor(VerifiedLearner learner) {
        UUID threadId = UUID.randomUUID();
        conversations.put(new OwnerKey(
                learner.tenantId(), learner.learnerId(), threadId),
                UUID.randomUUID().toString());
        return threadId;
    }

    @Override
    public String requireOwnedConversationId(
            VerifiedLearner learner, UUID threadId) {
        if (learner == null || threadId == null) {
            throw new SecurityException("Conversation unavailable");
        }
        String id = conversations.get(new OwnerKey(
                learner.tenantId(), learner.learnerId(), threadId));
        if (id == null) {
            throw new SecurityException("Conversation unavailable");
        }
        return id;
    }
}
```

**Chỉ là fixture:** map RAM sẽ mất sau restart và không thay thế database ownership/ACL. Không đưa class này thành endpoint nơi client tự gửi `tenantId` và `learnerId` rồi được coi là đã đăng nhập. Với production, thay bằng một `ConversationAccess` tra DB đã phân quyền, có tenant isolation và trạng thái `ACTIVE/DELETING/DELETED`.

### 7.1. Vì sao cần cả threadId và conversationId?

`threadId` là định danh người dùng thao tác ở UI/API, còn `conversationId` là khóa thực sự gửi vào memory. Backend có thể giữ mapping:

```text
academy-A / learner-01 / thread-1 -> conv-e3a...
academy-A / learner-01 / thread-2 -> conv-f71...
academy-B / learner-02 / thread-1 -> conv-0bd...
```

Tên thread có thể giống nhau, nhưng canonical conversation ID trong một kho dùng chung phải phân biệt. Không để các tenant dùng chung `"default"`. Nếu người dùng biết một conversation ID khác, service vẫn phải kiểm owner thay vì tin ID đó như quyền truy cập.

## 8. Chạy chuỗi thí nghiệm bằng CommandLineRunner (opt-in)

Để nhìn được kết quả khi có model/tool thật, thêm runner chỉ được kích hoạt ở profile `capstone-lab`. **Đo số lần tool gọi trước/sau**; không đánh giá bằng duy nhất lời văn của model.

```java
package com.example.learning.capstone;

import java.util.UUID;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("capstone-lab")
public class CapstoneLabRunner {

    @Bean
    CommandLineRunner runExperiment(
            ToolMemoryExperimentService service,
            DemoConversationAccess access,
            LessonCatalogTools catalog) {

        return args -> {
            VerifiedLearner a = new VerifiedLearner(
                    "academy-A", "learner-01");
            VerifiedLearner b = new VerifiedLearner(
                    "academy-B", "learner-02");

            UUID aThread = access.createThreadFor(a);
            UUID bThread = access.createThreadFor(b);

            int before = catalog.lookupCount();
            String a1 = service.askWithTools(
                    a, aThread, UUID.randomUUID(),
                    "Hãy dùng lookupLesson tra AI-MEM-01; "
                            + "cho tôi tên, thời lượng và tiên quyết.");
            int toolDelta = catalog.lookupCount() - before;

            System.out.println("A1=" + a1);
            System.out.println("Tool calls during A1=" + toolDelta);
            System.out.println("A memory messages after A1="
                    + service.snapshotForLab(a, aThread).size());

            String a2 = service.askFromMemory(
                    a, aThread,
                    "Bài học tôi vừa tra dài bao nhiêu phút? "
                            + "Bạn chỉ có ngữ cảnh hội thoại, không có tool.");
            System.out.println("A2=" + a2);

            String b1 = service.askFromMemory(
                    b, bThread,
                    "Tôi vừa tra học phần nào? Nếu không biết hãy nói không biết.");
            System.out.println("B1=" + b1);

            System.out.println("A memory messages after A2="
                    + service.snapshotForLab(a, aThread).size());
            System.out.println("B memory messages after B1="
                    + service.snapshotForLab(b, bThread).size());
        };
    }
}
```

**Chạy trên môi trường có secret hợp lệ và model hỗ trợ tools** với profile `capstone-lab`, ví dụ bằng tùy chọn Spring Boot/IDE thích hợp. Lệnh kích hoạt profile là cấu hình chạy demo, **không tự chạy mỗi lần khởi động production**. Những dòng `System.out` chỉ dùng dữ liệu giả trong lab; production không log nguyên câu trả lời, lịch sử hoặc arguments.

### 8.1. Ghi kết quả vào phiếu quan sát

| Lượt | Tool có được cung cấp? | Expected memory scope | Quan sát cần ghi |
| --- | --- | --- | --- |
| A1 | Có, `lookupLesson` và `estimateStudyMinutes` | Của thread A | `toolDelta` thực tế; final answer; snapshot A |
| A2 | Không | Của thread A | Có nhớ **40 phút** từ A1 không?; số tools tăng thêm? |
| B1 | Không | Của thread B | Không có memory A; câu trả lời không được giả biết A |
| A3 (tự làm) | Có, tra `AI-TOOLS-02` | Vẫn thread A | Có thêm dữ liệu 35 phút, không reset A |
| B2 (tự làm) | Có, tra `AI-MEM-01` | Vẫn thread B | Cùng course catalog nhưng memory A/B tách biệt |

**Kỳ vọng cần phân biệt:** A1 **chỉ đạt yêu cầu gọi tool** nếu `toolDelta >= 1`. Nếu `toolDelta = 0`, dừng và điều tra model/tool wiring; đừng lấy câu A1 có chữ “40 phút” làm bằng chứng tool đã chạy. A2 không được cung cấp tool nên không thể tự tra lại qua `LessonCatalogTools` của lượt đó; tuy nhiên model vẫn có thể tự đoán, vì vậy phải kết hợp kiểm snapshot và kiểm cấu hình.

### 8.2. Kết quả ví dụ là minh họa, không phải output bảo đảm của LLM

```text
A1: "AI-MEM-01: ChatMemory và cửa sổ hội thoại, 40 phút;
     cần kiến thức Java records."
Tool calls during A1=1
A memory messages after A1=2

A2: "Bài vừa tra dài 40 phút."
A memory messages after A2=4

B1: "Bạn chưa cho tôi biết học phần đã tra."
B memory messages after B1=2
```

Các số `2/4/2` minh họa trường hợp tất cả lời gọi thành công và memory Advisor ở **ngoài tool loop**. Trong chạy thật, tool có thể không được gọi, model có thể yêu cầu nhiều tool, hoặc lỗi/retry làm trạng thái khác đi. **Dùng đo đạc sau khi chạy mới là bằng chứng**, không dùng bảng minh họa làm assert cho một provider bất kỳ.

## 9. Đo chính xác: ai gọi tool, model chạy bao nhiêu vòng?

Mỗi lần model quyết định gọi `lookupLesson`, framework sẽ chạy Java method rồi có thể gọi model **một lần nữa** để tạo final answer. Một yêu cầu HTTP **không nhất thiết bằng một model call**.

```mermaid
sequenceDiagram
    actor Learner as Học viên A
    participant S as ToolMemoryExperimentService
    participant MA as MessageChatMemoryAdvisor
    participant TA as ToolCallingAdvisor
    participant LLM as ChatModel
    participant TOOL as LessonCatalogTools
    participant MEM as ChatMemoryRepository
    Learner->>S: A1: Tra AI-MEM-01
    S->>MA: CONVERSATION_ID = A
    MA->>MEM: get(A)
    MEM-->>MA: []
    MA->>TA: Prompt + history
    TA->>LLM: Request #1 + tool definitions
    LLM-->>TA: tool_call lookupLesson("AI-MEM-01")
    TA->>TOOL: lookupLesson(..., ToolContext)
    TOOL-->>TA: LessonInfo(40 phút,...)
    TA->>LLM: Request #2 + ToolResponseMessage
    LLM-->>TA: Final answer
    TA-->>MA: Final answer
    MA->>MEM: save USER + ASSISTANT final
    MA-->>S: Final answer
    S-->>Learner: Trả lời
```

Lưu ý diagram mô tả **một vòng tool thành công**. Model có thể gọi nhiều tools, nhiều vòng, hoặc không tool nào. Với streaming, response chunks và aggregation cũng ảnh hưởng thời điểm ghi memory.

### 9.1. Đo từ nhiều góc

| Tín hiệu | Đo ở đâu? | Vì sao không đủ một mình? |
| --- | --- | --- |
| `lookupCount()` | Bên trong công cụ `@Tool` | Chứng minh tool chạy nhưng không chứng minh memory đúng |
| `estimateCount()` | Công cụ tính số phút | Không suy ra model đã dùng kết quả vào final answer |
| Model request count | Observability/callback của `ChatModel` | Một lượt có thể cần nhiều LLM calls |
| Final response | `.call().content()` | Model có thể tự đoán đúng số, không chứng minh tool chạy |
| Memory snapshot | `chatMemory.get(id)` | Chứng minh message có/không trong ngữ cảnh gần đây |
| Canonical transcript | Kho history riêng nếu có | Phân biệt lịch sử đầy đủ với memory đã eviction |

Với một singleton `LessonCatalogTools`, counter tổng **có thể tăng do request khác**. Trong bài lab chạy tuần tự, delta trước/sau một lượt là tín hiệu đủ dùng. Trong production, nên đo tool calls theo **trace/span/requestId có kiểm soát** trong observability, không lấy global count làm dữ liệu kế toán.

### 9.2. “Trả lời đúng 40 phút” chưa chứng minh tool gọi thật

Nếu model đã biết hoặc đoán thời lượng, nó vẫn có thể xuất ra `40` mà không gọi `lookupLesson`. Tiêu chí C1 đòi bằng chứng ở **tool invocation**, không phải câu trả lời. Nếu không có invocation:

1. Xác nhận `.tools(catalog)` hiện diện ở request A1.
2. Xác nhận auto tool calling của `ChatClient` không bị tắt.
3. Xác nhận provider/model hỗ trợ tool calls và giới hạn tool không chặn.
4. Kiểm tool definition/schema của `lookupLesson` và tên mã trong prompt.
5. Chạy lại bằng **request mới, conversation mới** để tránh memory cũ khiến model trả lời mà không cần tool.

Không dùng vòng retry vô hạn chỉ để ép model gọi tool; mỗi attempt có thể tốn phí. Khi nghiệp vụ **bắt buộc** có kết quả catalogue, service có thể gọi repository/tool **trực tiếp** ở tầng đáng tin, sau đó đưa dữ liệu vào prompt. Model quyết định tool call không phải cơ chế đảm bảo đọc DB.

## 10. Chứng minh tool transcript **không được lưu mặc định** trong ChatMemory

Trên nhánh 2.0, thứ tự mặc định:

```text
MessageChatMemoryAdvisor:
  Ordered.HIGHEST_PRECEDENCE + 200
  → ngoài tool loop

ToolCallingAdvisor:
  Ordered.HIGHEST_PRECEDENCE + 300
  → bên trong memory advisor

Yêu cầu: memory trước → tool loop → memory sau
```

Trong Advisor chain, **order nhỏ chạy trước ở chiều request**, response quay ngược. Vì memory có order nhỏ hơn ToolCallingAdvisor, nó **bao quanh toàn bộ vòng tool**:

- Memory đọc history **một lần** trước vòng.
- `ToolCallingAdvisor` giữ cuộc trao đổi tool **tạm thời** giữa các lần gọi model trong vòng.
- Memory lưu **USER và ASSISTANT final** sau khi tool loop hoàn tất.
- `AssistantMessage` chứa tool request và `ToolResponseMessage` trung gian **không tự được lưu** vào `ChatMemoryRepository` trong cấu hình mặc định.

Đây là cơ chế hợp lý cho những repository không hỗ trợ tất cả loại tool message, nhưng nó có hệ quả: nếu một tool trả dữ liệu quan trọng mà **ASSISTANT final không nhắc lại**, lượt sau không thể chắc chắn dựa vào memory để lấy lại dữ liệu tool thô.

### 10.1. Đọc snapshot theo role và thứ tự

Với fixture giả, ta có thể in **chỉ role** (không in text nhạy cảm):

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> messages =
        service.snapshotForLab(learnerA, threadA);

for (int i = 0; i < messages.size(); i++) {
    System.out.printf("%d: %s%n",
            i, messages.get(i).getMessageType());
}
```

Sau một A1 tool-call thành công trong cấu hình mặc định, quan sát điển hình:

```text
0: USER
1: ASSISTANT
```

Không xuất hiện `TOOL` ở đây **không có nghĩa tool đã không chạy**. Counter `lookupCount` có thể > 0 và `ToolCallingAdvisor` vẫn đã gửi tool response đến **model trong lượt A1**. Memory snapshot và tool execution log là **hai nguồn quan sát khác nhau**.

### 10.2. Test “final answer chỉ giữ một phần” của tool output

Thực hiện:

1. A1 tra `AI-MEM-01`; kiểm tool trả `LessonInfo` đầy đủ.
2. A1 prompt yêu cầu chỉ trả **một câu** về thời lượng; final có thể bỏ trường `prerequisite`.
3. A2 hỏi “Yêu cầu học trước là gì?” mà **không cung cấp tool**.
4. Đọc snapshot A: nếu final A1 không chứa yêu cầu học trước, A2 có thể không biết, dù A1 đã gọi tool thành công.

Đây là **giới hạn của short-term memory**, không phải lỗi `ToolContext`. Nếu sản phẩm buộc phải truy hồi mọi kết quả tool, dùng **canonical event log**, Session Memory hoặc lưu structured fact theo schema/ACL riêng, không tự động tăng `maxMessages` và mong công cụ thô xuất hiện.

### 10.3. Vì sao không nên tự động đổi memory vào bên trong tool loop?

Spring AI 2.0 cho phép đặt `MessageChatMemoryAdvisor` **bên trong** vòng tool bằng order lớn hơn `ToolCallingAdvisor.DEFAULT_ORDER`. Nhưng khi đó memory phải xử lý `AssistantMessage` có tool calls và `ToolResponseMessage` — **không phải mọi repository đều hỗ trợ**.

Nếu người học muốn thực hành nâng cao, có thể tham khảo cấu hình mẫu:

```java
import org.springframework.core.Ordered;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;

var toolAdvisor = ToolCallingAdvisor.builder()
        .disableInternalConversationHistory()
        .build();

var memoryInside = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(Ordered.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(toolAdvisor, memoryInside)
        .build();
```

`ToolCallingAdvisor` vẫn có default order `HIGHEST_PRECEDENCE + 300`. Trong cấu hình **tự đăng ký tool Advisor**, cần `disableInternalConversationHistory()` để tránh hai nơi cùng quản lý các thông điệp trung gian. Với auto-registered ToolCallingAdvisor, Spring AI mới có thể phát hiện MemoryAdvisor bên trong và tự tắt internal history; phải **kiểm tra contract phiên bản cụ thể**.

**Cảnh báo backend:** chỉ dùng cấu hình trên với `ChatMemoryRepository` **thực sự lưu/đọc được tool-call messages**. Một số backend JDBC/Mongo/Cassandra truyền thống lọc hoặc không hỗ trợ loại message này. Mô hình event-based `Session Memory` thích hợp hơn nếu production yêu cầu full tool transcript và JDBC. Test round-trip persistence trước khi kết luận mọi tool messages đã được giữ.

### 10.4. Cửa sổ và ranh giới lượt khi có tool calls

`MessageWindowChatMemory.maxMessages(8)` giới hạn **số message**, không phải 8 lượt hay 8 model calls. Spring AI áp dụng **turn-boundary eviction**: khi cắt, loại **cả lượt cũ** thay vì giữ lẻ một ASSISTANT/TOOL message mà thiếu USER mở đầu; `SystemMessage` có ưu tiên giữ lại.

Trong cấu hình mặc định của bài, mỗi lượt text-only thành công thường đóng góp **2 message** (USER/ASSISTANT), nên 8 message tương đương khoảng 4 lượt. Khi memory đặt trong tool loop, một lượt có thể chứa nhiều messages hơn; window 8 có thể không chứa nổi toàn bộ một lượt tool phức tạp.

## 11. Kiểm thử tool thuần Java: không cần model hoặc API key

Đừng bắt đầu bằng integration test LLM. Trước hết chứng minh `LessonCatalogTools` hoạt động và kiểm tra đầu vào/tenant đúng:

```java
package com.example.learning.capstone;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ToolContext;

class LessonCatalogToolsTest {

    @Test
    void lookupReturnsDeterministicLessonMetadata() {
        var tools = new LessonCatalogTools();
        var context = new ToolContext(
                Map.of("tenantId", "academy-A", "requestId", "test-001"));

        var lesson = tools.lookupLesson("AI-MEM-01", context);

        assertEquals("AI-MEM-01", lesson.code());
        assertEquals(40, lesson.durationMinutes());
        assertEquals("Java records", lesson.prerequisite());
        assertEquals(1, tools.lookupCount());
    }

    @Test
    void missingToolContextDoesNotReadCatalog() {
        var tools = new LessonCatalogTools();

        assertThrows(SecurityException.class,
                () -> tools.lookupLesson("AI-MEM-01",
                        new ToolContext(Map.of())));
        assertEquals(0, tools.lookupCount());
    }

    @Test
    void wrongTenantIsRejected() {
        var tools = new LessonCatalogTools();

        assertThrows(SecurityException.class,
                () -> tools.lookupLesson("AI-MEM-01",
                        new ToolContext(Map.of("tenantId", "unknown"))));
        assertEquals(0, tools.lookupCount());
    }

    @Test
    void estimateValidatesInputsAndIsDeterministic() {
        var tools = new LessonCatalogTools();

        assertEquals(80, tools.estimateStudyMinutes(40, 2));
        assertThrows(IllegalArgumentException.class,
                () -> tools.estimateStudyMinutes(40, 0));
        assertEquals(1, tools.estimateCount());
    }
}
```

Những test này xác minh **tool implementation**, chưa xác minh model có sinh tool call. `ToolContext` ở đây được tạo trực tiếp bởi Java test; ở hệ thật nó phải được cấp từ `.toolContext(Map.of(...))` sau xác thực.

### 11.1. Test metadata tool definition

Spring AI cho phép tạo `ToolCallback[]` từ các phương thức `@Tool`:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbacks;

var tools = new LessonCatalogTools();
ToolCallback[] callbacks = ToolCallbacks.from(tools);

assertEquals(2, callbacks.length);
assertTrue(java.util.Arrays.stream(callbacks)
        .anyMatch(cb ->
                cb.getToolDefinition().name().equals("lookupLesson")));
```

Đặt đoạn trong JUnit `@Test` với assertions đã import. Nó giúp phát hiện annotation bị quên, callback không được đăng ký hoặc tên tool bị đổi. **Không** chứng minh tool đã được gọi trong một ChatClient request thật.

## 12. Kiểm thử cửa sổ memory và cách ly hội thoại

Tạo repository RAM riêng từng test, không phụ thuộc API key:

```java
package com.example.learning.capstone;

import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class CapstoneMemoryTest {

    @Test
    void retainsRecentWholeTurnsAndIsolatesConversations() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String a = "conv-A";
        String b = "conv-B";

        for (int turn = 1; turn <= 3; turn++) {
            memory.add(a, List.of(
                    new UserMessage("U" + turn),
                    new AssistantMessage("A" + turn)));
        }
        memory.add(b, List.of(
                new UserMessage("UB1"),
                new AssistantMessage("AB1")));

        List<Message> snapshotA = memory.get(a);
        List<Message> snapshotB = memory.get(b);

        assertEquals(List.of("U2", "A2", "U3", "A3"),
                snapshotA.stream().map(Message::getText).toList());
        assertEquals(List.of("UB1", "AB1"),
                snapshotB.stream().map(Message::getText).toList());
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                snapshotA.stream().map(
                        Message::getMessageType).toList());

        memory.clear(a);
        assertTrue(memory.get(a).isEmpty());
        assertEquals(2, memory.get(b).size());
    }
}
```

Đây là test **window/isolated keys**, không mô phỏng tool loop. Việc lưu `UserMessage`/`AssistantMessage` bằng tay chỉ giúp xác minh kết quả mà Memory Advisor **sẽ** lưu ở chế độ mặc định, chứ không chứng minh frame tool đã chạy.

### 12.1. Test ranh giới khi có SYSTEM

Với `maxMessages(4)`:

```text
Input:  SYSTEM, U1, A1, U2, A2
Output: SYSTEM, U2, A2
```

Không ép `size() == 4`: vì thuật toán bỏ **nguyên lượt** nên kết quả có thể ngắn hơn giới hạn. Test phải kiểm role/thứ tự và SYSTEM còn, không chỉ `size <= maxMessages`. Nếu dữ liệu đầu vào có nhiều tool messages hoặc model response đang streaming, thiết kế test chuyên biệt; đừng áp invariant “luôn có số message chẵn” cho mọi trường hợp.

## 13. Integration test opt-in: xác minh cả tool loop lẫn memory

Test này gọi model/provider thật, nên chỉ chạy ở môi trường đã cho phép chi phí và có API key. **Không** dùng làm unit test bắt buộc mỗi commit nếu model có thể trả lời khác nhau.

```java
package com.example.learning.capstone;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ai.chat.messages.MessageType;

@SpringBootTest
@Tag("llm-integration")
@EnabledIfEnvironmentVariable(
        named = "RUN_LLM_INTEGRATION", matches = "true")
class ToolMemoryIntegrationTest {

    @Autowired ToolMemoryExperimentService service;
    @Autowired DemoConversationAccess access;
    @Autowired LessonCatalogTools catalog;

    @Test
    void toolIsCalledAndFinalMessageIsRemembered() {
        VerifiedLearner learner =
                new VerifiedLearner("academy-A", "lab-user");
        UUID thread = access.createThreadFor(learner);

        int countBefore = catalog.lookupCount();
        String first = service.askWithTools(
                learner, thread, UUID.randomUUID(),
                "Dùng công cụ lookupLesson tra chính xác AI-MEM-01, "
                        + "trả lời tên và thời lượng bằng tiếng Việt.");

        assertNotNull(first);
        assertFalse(first.isBlank());
        assertTrue(catalog.lookupCount() > countBefore,
                "Model chưa thực sự gọi lookupLesson");

        var afterFirst = service.snapshotForLab(learner, thread);
        assertEquals(2, afterFirst.size());
        assertEquals(MessageType.USER,
                afterFirst.get(0).getMessageType());
        assertEquals(MessageType.ASSISTANT,
                afterFirst.get(1).getMessageType());

        int beforeFollowUp = catalog.lookupCount();
        String second = service.askFromMemory(
                learner, thread,
                "Bài tôi vừa tra dài bao nhiêu phút?");
        assertNotNull(second);
        assertEquals(beforeFollowUp, catalog.lookupCount(),
                "Lượt không cung cấp tool không được gọi lookupLesson");

        var afterSecond = service.snapshotForLab(learner, thread);
        assertEquals(4, afterSecond.size());
    }
}
```

**Giới hạn của integration test:**

- `assertTrue(toolCount > before)` cố ý có thể fail nếu model không chọn tool. Đây là tín hiệu **đầu ra thí nghiệm**, không được lặng lẽ bỏ assert để tuyên bố tool calling hoạt động.
- `afterFirst.size() == 2` dựa trên cấu hình memory **ngoài tool loop**, một lượt đã hoàn tất và không có SYSTEM được thêm trực tiếp vào memory. Nếu đổi order/đặt memory trong tool loop, phải đổi expectation theo contract mới.
- Test dùng provider thật có thể gặp rate limit, lỗi mạng hoặc thay đổi chính sách model. Giới hạn số lần chạy và lưu kết quả chẩn đoán bằng metadata (không in raw prompt trong CI).
- Assertion về **câu trả lời có đúng “40 phút” hay không** nên được đánh giá riêng; nhớ đúng content không tự chứng minh tool đã được chạy, và tool chạy không tự đảm bảo model dùng kết quả trung thực.
- Để có test hoàn toàn tất định của **điều phối tool loop**, dựng fake `ChatModel` phát lần lượt **AssistantMessage có tool call** rồi **final response** và assert `ToolCallingManager`/callback; cần fixtures đúng cấu trúc `ToolCall` và `ChatResponse` của phiên bản đang dùng. Đừng tạo một mock chỉ trả `"40 phút"` rồi cho rằng đã test tool loop.

## 14. Thực nghiệm gọi tool ở chế độ streaming

Spring AI hỗ trợ `ToolCallingAdvisor` cho cả `.call()` và `.stream()`, nhưng lifecycle stream khác một lời gọi đồng bộ: model có thể trả nhiều chunk và **client có thể hủy trước khi nhận final answer**.

Mở rộng `ToolMemoryExperimentService` bằng method sau (cùng bean và các helper `checkInput`/`access` ở mục 6):

```java
import java.util.Map;
import java.util.UUID;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

public Flux<String> streamWithTools(
        VerifiedLearner learner, UUID threadId,
        UUID requestId, String question) {

    checkInput(learner, threadId, question);
    java.util.Objects.requireNonNull(requestId, "requestId");
    String id = access.requireOwnedConversationId(learner, threadId);

    return chatClient.prompt()
            .user(question)
            .tools(catalog)
            .toolContext(Map.of(
                    "tenantId", learner.tenantId(),
                    "requestId", requestId.toString()))
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, id))
            .stream()
            .content();
}
```

**Cần biết:** `Flux` thường là **cold publisher**: phần lớn công việc thật xảy ra khi subscribe. Một `try/catch` chỉ bao quanh câu lệnh xây Flux không bảo đảm bắt được lỗi xuất hiện sau khi đã subscribe.

### 14.1. Cách chạy đúng một subscription

```java
import java.util.List;
import reactor.core.publisher.Flux;

Flux<String> chunks = service.streamWithTools(
        learner, thread, UUID.randomUUID(),
        "Dùng lookupLesson tra AI-TOOLS-02 và giải thích tiên quyết.");

// CHỈ một subscription cho một lượt thí nghiệm.
List<String> resultChunks = chunks.collectList().block();

String completeAnswer =
        resultChunks == null ? "" : String.join("", resultChunks);
```

**Không làm:**

```java
Flux<String> stream = service.streamWithTools(
        learner, thread, requestId, question);

stream.subscribe(System.out::println);
stream.blockLast();  // Có thể subscribe LẦN HAI -> gọi model/tool lại.
```

Một subscription lặp có thể phát sinh model calls và phí mới, đồng thời gây thêm lần ghi memory. Nó **không tương đương** việc đọc lại câu trả lời đã hoàn tất từ repository.

### 14.2. Ma trận stream và trạng thái memory

| Luồng | Cơ chế có thể xảy ra | Khi kiểm memory phải nhớ |
| --- | --- | --- |
| `COMPLETE` | Tool call được tổng hợp, model trả final answer | Memory Advisor lưu USER và ASSISTANT final theo lifecycle |
| `ERROR` trước tool | Model/tool chưa thành công | Không được giả có ASSISTANT hoàn chỉnh |
| `ERROR` sau tool, trước final | Tool đã chạy, model sau đó lỗi | Tool side effect có thể đã xảy ra; memory có thể chỉ có USER |
| `CANCEL` giữa chừng | Client đóng SSE/Flux | Không coi response một phần là committed answer |
| Client reconnect | Cùng request logical, stream cũ chưa rõ trạng thái | Không tự động subscribe lại và giả chỉ có một execution |

Khi cần test reactive, sử dụng `StepVerifier` để kiểm `onComplete`, `onError` hoặc cancellation bằng **một subscription duy nhất**. Với provider thật, signal và thời điểm tool được kích hoạt phụ thuộc model; để test lỗi từng vị trí có thể dùng fake model/handler điều khiển được.

**Quan trọng:** một stream tool đang chạy không được hủy rồi coi như toàn bộ tác dụng phụ đã rollback. Điều này đặc biệt nguy hiểm nếu tool có chức năng ghi tiến độ, đăng ký học phần hoặc gửi email.

## 15. Retry và concurrency: requestId không phải conversationId

Trong service ở mục 6, `requestId` chỉ được truyền vào `ToolContext`. Đây là bước tạo trace, **chưa phải idempotency**. Phải bổ sung một kho trạng thái nếu muốn retry cùng một lượt **không chạy model/tool lần nữa**.

### 15.1. Ba ID trong bài thực nghiệm

| ID | Gắn với | Cần giữ ổn định khi nào? |
| --- | --- | --- |
| `conversationId` | Một thread của học viên | Qua **nhiều lượt khác nhau** trong thread |
| `requestId` | **Một lượt logic** | Qua mọi HTTP retry của lượt đó |
| `attemptId` | Một lần gọi/execution model/provider | Đổi khi thực sự thử thực thi lại |

```text
Thread A: conversation C-A
  request R1: tra AI-MEM-01
    attempt 1: provider timeout
    attempt 2: retry cùng R1 (nếu policy cho phép)
  request R2: "Bài vừa tra dài mấy phút?" (ID mới R2)
```

Không được dùng `requestId` làm `ChatMemory.CONVERSATION_ID`. Nếu làm vậy, mỗi lượt sẽ mở một memory scope mới; hệ thống có thể không báo lỗi nhưng không nhớ lịch sử.

### 15.2. Một yêu cầu gửi hai lần có thể gọi tool hai lần

Giả sử:

```text
T0  Browser gửi R1; model yêu cầu lookupLesson.
T1  Tool đã tra xong.
T2  Model trả final nhưng HTTP bị ngắt.
T3  Browser retry cùng R1.
T4  Nếu không có idempotency store, ChatClient lại chạy model/tool.
```

Đối với `lookupLesson` read-only, chạy hai lần là **tương đối an toàn về dữ liệu** nhưng tăng thời gian và chi phí. Với tool ghi DB/gửi email, đây có thể là sự cố nghiêm trọng.

**Thiết kế production đề xuất:**

1. Backend kiểm quyền thread và tính fingerprint của payload đã chuẩn hóa.
2. Claim duy nhất `(tenantId, requestId)` trong database (**UNIQUE constraint/atomic INSERT**).
3. Nếu đã `SUCCEEDED`, trả **cached answer** của lượt đã commit thay vì gọi model.
4. Nếu `PENDING`, trả trạng thái đang xử lý hoặc chờ, không gọi một vòng tool thứ hai.
5. Nếu key cũ dùng cho payload/thread khác, báo `CONFLICT`.
6. Khi provider timeout hoặc worker chết mà side effect chưa rõ, chuyển `IN_DOUBT` để reconcile — không retry mù.
7. Với mỗi tool ghi, thêm **operationId riêng** để tránh tác động trùng trong trường hợp một request được resume/retry.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> PENDING: Claim atomic requestId
    PENDING --> SUCCEEDED: Final answer + receipt commit
    PENDING --> IN_DOUBT: Timeout/crash/unknown tool outcome
    PENDING --> FAILED_FINAL: Input or authorization invalid
    IN_DOUBT --> PENDING: Reconciliation + fenced retry
    IN_DOUBT --> SUCCEEDED: Find committed result
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

Đây là state machine **do ứng dụng xây**, không phải `ChatClient` tự có. Một DB transaction có thể bảo đảm chính xác một canonical turn/receipt trong database đó, nhưng **không chứng minh chỉ gọi provider hoặc external tool đúng một lần** sau mọi crash/network failure.

### 15.3. Hai requestId khác nhau vẫn có thể mất cập nhật memory

`ChatMemoryRepository.saveAll(conversationId, messages)` dùng ngữ nghĩa **thay thế snapshot**. Hai request R1/R2 **khác nhau** nhưng cùng conversation có thể:

```text
R1 đọc memory [U0,A0].
R2 đọc memory [U0,A0].
R1 ghi [U0,A0,U1,A1].
R2 ghi [U0,A0,U2,A2].
→ U1/A1 có thể bị mất.
```

Thế nên cần **hai cơ chế**: idempotency theo `requestId` và tuần tự/versioning theo `conversationId`. Nếu hệ thống ưu tiên mạch trò chuyện tuyến tính, queue request theo conversation hoặc dùng event log với sequence/version, không dựa vào lock trong một JVM khi ứng dụng chạy nhiều instance.

## 16. Bài mở rộng: tool **ghi tiến độ học** an toàn

Chỉ sau khi tool read-only hoạt động và kiểm được memory, mới thêm một công cụ có side effect, ví dụ `markLessonCompleted`.

### 16.1. Contract đề xuất

```text
Input từ model:
  lessonCode = "AI-MEM-01"

Input từ backend qua ToolContext:
  verifiedTenantId
  verifiedLearnerId
  requestId
  operationId = requestId + ":markLessonCompleted:v1"

Database:
  UNIQUE(tenant_id, operation_id)

Behavior:
  nếu operationId mới → validate ownership + INSERT/UPDATE tiến độ;
  nếu operationId đã SUCCEEDED với cùng payload → replay kết quả;
  nếu cùng ID nhưng payload khác → CONFLICT;
  nếu kết quả không rõ → reconcile, không gọi lại vô điều kiện.
```

**Không cho mô hình tự chọn `learnerId`, tenant hoặc operation ID của người khác.** Bản ghi nào được cập nhật phải được xác định bằng principal đã xác thực tại service/tool. Nội dung model sinh ra là **input không đáng tin**, cần validate/allowlist tương tự HTTP input.

### 16.2. Giao dịch DB và tool side effects

```sql
-- DDL minh họa nghiệp vụ, KHÔNG phải schema Spring AI.
CREATE TABLE study_tool_operation (
    tenant_id       VARCHAR(128) NOT NULL,
    operation_id    VARCHAR(180) NOT NULL,
    request_id      UUID NOT NULL,
    lesson_code     VARCHAR(64) NOT NULL,
    status          VARCHAR(20) NOT NULL,
    result_json     TEXT,
    PRIMARY KEY (tenant_id, operation_id)
);
```

Một lần gọi tool ghi tiến độ phải kiểm **claim operation ID**, xác minh course/learner ownership và commit kết quả cùng trạng thái nghiệp vụ **trong transaction phù hợp**. Nếu cần gửi thông báo ra bên ngoài, dùng outbox/idempotency của provider; không xem tool đã trả chuỗi `"OK"` là một transaction toàn hệ thống thành công.

Đặt side-effect tools **chỉ trên những endpoint đã được cấp quyền** bằng `.tools(...)`; không đăng ký toàn bộ action tools ở `defaultTools(...)` của một chatbot mà mọi user đều có quyền dùng.

## 17. Tích hợp semantic memory với Vector Store

Khi cửa sổ ngắn `maxMessages(8)` loại lượt cũ, người học có thể muốn truy hồi một sở thích hoặc chủ đề đã học **từ xa hơn**. Spring AI có `VectorStoreChatMemoryAdvisor` để đưa ký ức ngữ nghĩa liên quan vào prompt.

Ví dụ **mở rộng tùy chọn**, chỉ dùng khi đã có `VectorStore` hỗ trợ embedding và đã xây chính sách lưu dữ liệu:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient clientWithSemanticMemory = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(shortTermMemory).build(),
                VectorStoreChatMemoryAdvisor.builder(memoryVectorStore)
                        .defaultTopK(4)
                        .build())
        .build();

String answer = clientWithSemanticMemory.prompt()
        .user("Tôi từng quan tâm đến phần nào của Spring AI?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

**Phạm vi:** `shortTermMemory` và `memoryVectorStore` là hai kho khác nhau. `ChatMemory.CONVERSATION_ID` phải được truyền nhất quán, còn retrieval top-K, score threshold, metadata filters và quyền truy cập phải được cấu hình đúng với adapter thực tế.

### 17.1. Hai câu hỏi phải được kiểm riêng

- **Short-term memory có nhớ câu trả lời cuối của tool?** Kiểm `chatMemory.get(id)`.
- **Semantic memory có truy hồi lại tài liệu tương đồng?** Kiểm Vector Store bằng query, scope và metadata **đã kiểm quyền**.

Không có kết quả vector không chứng minh tool chưa gọi; và có tài liệu vector không chứng minh đó là tool response gốc. `VectorStoreChatMemoryAdvisor` thêm ký ức vào system context dưới dạng text, không bảo đảm giữ cấu trúc tool event.

### 17.2. Xóa dữ liệu phải đi qua nhiều kho

`chatMemory.clear(conversationId)` chỉ xóa memory ở repository tương ứng. Nếu đã lưu các thông điệp/embedding ở Vector Store, cần **xóa vector riêng** theo metadata/doc IDs chính xác, kiểm toàn bộ phạm vi bằng native list/count hoặc ledger; không dùng `similaritySearch(topK)` để khẳng định đã xóa hết.

Trong multi-tenant application, nếu tenant A xóa thread, phải xác minh không xóa nhầm tenant B và không có worker/stream cũ tái index hoặc ghi memory của A sau khi xóa. Cache, full history và backup cũng có lifecycle riêng.

## 18. Chẩn đoán sự cố khi thực nghiệm không đạt

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng điều tra |
| --- | --- | --- |
| Model trả `40 phút` nhưng counter tool không tăng | Model tự suy luận/đoán; tool chưa được gọi | Kiểm `.tools(catalog)`, hỗ trợ tool của provider, tool schema và tool calling setting |
| Có tool definition nhưng không thấy callback chạy | `ToolCallingAdvisor` bị tắt, sai provider hoặc resolution fallback | Xác minh auto Tool Advisor; Spring AI 2.0.1 chỉ thực thi tools gắn vào request theo default |
| Lỗi `NoSuchTool` hoặc tool name không khớp | Model gọi tên cũ, tool không được attach, callbacks trùng tên | Xem `ToolCallbacks.from`, danh sách tool của request và tên `@Tool` |
| `IllegalArgumentException` về conversation ID | Bỏ `ChatMemory.CONVERSATION_ID` hoặc sai key | Đặt `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID,id))` |
| `SecurityException` ở lookupLesson | `ToolContext` thiếu tenant hoặc scope không hợp lệ | Kiểm cấp `.toolContext(Map.of(...))` tại service đã xác thực |
| Có dữ liệu tool nhưng không được nhớ ở A2 | Final assistant không chứa dữ kiện; memory chỉ lưu final | Kiểm snapshot, lưu structured facts/event log khi thật sự cần |
| A2 nhớ không chính xác | Memory đã eviction, model suy luận, hoặc final A1 khác data | Assert message đã lưu/prompt và dữ liệu tool; không chỉ tăng cửa sổ |
| B1 trả thông tin của A | Dùng chung conversation ID, custom Advisor ghi đè hoặc leak ở system prompt | Dừng đường truy cập, kiểm ACL và canonical ID |
| Model gọi `estimateStudyMinutes` nhưng số sai | Model chọn tham số sai hoặc tool nhận input không hợp lệ | Log schema/validated args có masking và test trực tiếp công cụ |
| Tool bị gọi hai lần trong một lượt | Model yêu cầu hai tool calls hoặc retry/subscription lại | Phân biệt tool loop vs HTTP retry, đo theo requestId |
| `.stream()` có output nhưng memory thiếu ASSISTANT | Stream error/cancel trước final | Không coi partial response là commit; kiểm lifecycle |
| Memory rỗng sau restart | Repository in-memory không persistent | Dùng JDBC/NoSQL hoặc SessionRepository khi cần |
| Memory có hai message ASSISTANT lặp | Retry không idempotent, hai request cùng thread | Unique request claim, conversation queue và tool operation ID |
| Khi đặt memory trong tool loop bị mất tool messages | Repository không serialize được tool-call/message type | Dùng repository hỗ trợ hoặc Session Memory/event log |
| `Cannot find symbol` ở `Tool`/`ToolCallbacks` | Dependency/BOM version bị lệch | Chọn starter đúng và version resolved khớp docs |
| Bật nhiều ToolCallingAdvisor rồi lỗi | Trùng ToolAdvisor auto + manual | Chỉ một ToolAdvisor trong chain |
| Vector memory trả dữ liệu tenant khác | Metadata/namespace không phân quyền | Sửa filter ở nguồn và ownership validation |

### 18.1. Lỗi tool execution có thể xảy ra **sau** khi memory đã ghi USER

Nếu `lookupLesson` ném `SecurityException` hoặc provider dừng khi tool trả lỗi, `MessageChatMemoryAdvisor` có thể đã xử lý USER trong bước trước model. Khi retry, không được mặc định một transaction đã rollback toàn bộ.

Kiểm tra theo thứ tự:

1. Có requestId/claim idempotency đã tồn tại không?
2. Tool nào đã chạy và có side effect hay không?
3. `chatMemory.get(id)` hiện chứa các role nào?
4. Model response final đã được commit vào nguồn bền vững chưa?
5. Nếu chưa biết kết quả, có quy trình `IN_DOUBT`/reconciliation không?

Với tool chỉ đọc catalogue, có thể thử lại trong lab với request mới **sau khi xác định nguyên nhân**. Với tool có tác dụng ghi, phải có idempotency/operation ledger trước khi tự động retry.

### 18.2. Cấu hình quan sát có kiểm soát

Một số chỉ số hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `logical_chat_turns_total` | Số lượt nghiệp vụ đã được chấp nhận |
| `model_calls_total` | Tổng số lần provider/model được gọi, gồm vòng tool |
| `tool_calls_total{toolName}` | Số invocation thật theo từng tên tool |
| `tool_errors_total{errorType}` | Lỗi permission/input/provider/tool |
| `memory_messages_per_conversation` | Kích thước cửa sổ đang dùng (aggregate) |
| `conversation_scope_denied_total` | Bị chặn vì không đúng owner |
| `idempotent_replays_total` | Số retry được trả từ kết quả đã lưu |
| `stream_cancel_total` | Số lượt streaming bị hủy trước hoàn tất |
| `input_tokens` / `output_tokens` | Chi phí LLM theo model/provider |
| `semantic_retrieval_count` / `top_k` | Tải retrieval nếu bật vector memory |

**Tránh** đặt raw `conversationId`, `requestId`, email hoặc user ID làm metric label vô hạn cardinality. Nếu cần điều tra từng lượt, dùng traces/logs có retention và quyền truy cập; mặc định **không ghi raw prompt, tool arguments hoặc output**. `ToolContext` không gửi đến model nhưng những gì **tool trả về** thường được đưa lại cho model, nên tool result cũng phải được phân quyền và lọc dữ liệu nhạy cảm.

### 18.3. Giới hạn token và chi phí

Một lượt có tool có thể cần **hai hoặc nhiều model calls**: lần đầu quyết định tool, lần sau đọc tool response, thậm chí lặp nhiều vòng. Thêm bộ nhớ, metadata tool definitions và RAG docs sẽ tăng input tokens. Để quản lý:

- Chỉ attach những tool cần thiết theo request; không cung cấp hàng chục tool không liên quan.
- Giới hạn số vòng tool/response và thời gian xử lý theo chính sách model/provider.
- Dùng `maxMessages`/compaction hợp lý, đo token thực thay vì chỉ đếm số message.
- Không chạy một `Flux` nhiều subscription chỉ để lấy log.
- Không cache một câu trả lời cho request có quyền truy cập khác; cached response phải phân theo tenant/identity/thread/fingerprint.
- Đặt timeout và circuit breaker phù hợp, nhưng nhớ timeout không chứng minh tool chưa chạy.

## 19. Bài tập nâng cao và thang đánh giá capstone

### 19.1. Bài tập A — “Tool thật hay model tự đoán?”

Đầu tiên chạy một request **không gắn tool** và hỏi thời lượng `AI-MEM-01`, ghi câu trả lời. Sau đó chạy một **conversation mới**, gắn `LessonCatalogTools`, cùng câu hỏi và ghi delta của `lookupCount`.

Giải thích:

1. Vì sao một câu trả lời đúng không chứng minh tool thực thi?
2. Khi `toolDelta=0`, cần điều tra những điểm cấu hình nào?
3. Nếu yêu cầu số phút phải **chính xác tuyệt đối theo catalogue**, nên đặt truy vấn DB tại model/tool decision hay ở service?

**Đáp án trọng tâm:** chính tool invocation/callback trace là bằng chứng. Khi nghiệp vụ bắt buộc dữ liệu xác định, service đáng tin gọi repository trực tiếp rồi cung cấp kết quả cho model; model không phải nguồn sự thật của catalogue.

### 19.2. Bài tập B — “Vừa tra, rồi hỏi tiếp không có tool”

Trong cùng một conversation:

1. A1 dùng `lookupLesson("AI-MEM-01")`.
2. A2 chỉ hỏi lại thời lượng, **không attach tool**.
3. A3 hỏi tiên quyết học phần.
4. Mỗi lượt in role/size của memory (chỉ với dữ liệu giả).

Hãy chứng minh dữ liệu được model dùng ở A2/A3 đến từ **final answer đã được lưu**, chứ không phải `ToolResponseMessage` trung gian. Nếu final A1 không chứa tiên quyết, A3 có thể không trả đúng.

### 19.3. Bài tập C — “Một lượt có hai tools”

Yêu cầu model tra `AI-MEM-01` và tính học phần đó ôn **2 lần** mất bao lâu. Kiểm:

```text
lookupLesson: count tăng >= 1 nếu model gọi
estimateStudyMinutes: count tăng >= 1 nếu model gọi
expected calculation: 40 * 2 = 80
memory default: final USER + ASSISTANT, không có raw TOOL messages
```

Nếu model không gọi `estimateStudyMinutes` mà tự tính `80`, test không đạt tiêu chí “gọi hai tools” dù phép tính đúng. Không nên đòi model phải gọi một tool tính toán cho mọi phép tính đơn giản; đây là **bài kiểm khả năng tool selection**, có thể buộc thực thi ở tầng service nếu cần.

### 19.4. Bài tập D — “Hai tenant và một mã học phần”

Tạo hai thread A/B, cùng hỏi `AI-MEM-01`. Catalogue demo có thể trả kết quả giống nhau vì là dữ liệu công khai, nhưng memory **phải nằm ở hai conversation ID** độc lập. Sau đó đổi phần truy cập catalogue sang repository riêng theo tenant và kiểm B không thể đọc dữ liệu chỉ tồn tại ở A.

Yêu cầu viết test âm tính: dùng `threadId` của A với `VerifiedLearner` của B phải nhận `SecurityException` từ `ConversationAccess` **trước khi gọi ChatClient và tool**.

### 19.5. Bài tập E — “Cancel, retry và khôi phục”

Mô phỏng stream đã chạy tool nhưng bị hủy trước final answer. Trình bày:

- Trạng thái của `requestId` sẽ là `PENDING`, `IN_DOUBT` hay `SUCCEEDED` khi nào?
- Memory có thể chứa những message nào?
- Công cụ có thể đã tạo side effect hay chưa?
- Retry với cùng request ID phải kiểm gì trước?
- Nếu người dùng xóa thread trong lúc stream chạy, cần chặn writer/embedding job cũ bằng cách nào?

**Đáp án trọng tâm:** không đồng nhất “client chưa nhận final” với “model/tool chưa chạy”. Cần durable claim, fencing, reconciliation và xóa đa kho theo policy.

### 19.6. Thang đánh giá 100 điểm

| Hạng mục | Điểm tối đa | Bằng chứng chấp nhận |
| --- | ---: | --- |
| Cấu hình tool đúng & chạy thật | 20 | Tool count/trace, data catalogue chính xác |
| ChatClient memory per-conversation | 20 | Đúng `CONVERSATION_ID` và snapshot qua ít nhất hai lượt |
| Tool loop và kiến trúc memory | 15 | Giải thích đúng order +200/+300, không nhầm raw tool history |
| Kiểm thử thuần Java | 15 | JUnit tool, input validation, window, isolation |
| Bảo mật và scope | 10 | ToolContext, ownership, test từ chối cross-tenant |
| Retry/streaming/side effects | 10 | Nhận biết at-least-once, idempotency plan, cancel |
| Quan sát và chi phí | 5 | Tool counters, token/model calls, không log raw PII |
| Mở rộng Vector Store/Session Memory | 5 | Phân biệt kho và kế hoạch migration/retention |
| **Tổng** | **100** | |

**Tiêu chí không thể bỏ qua dù tổng điểm cao:** không dùng conversation ID toàn cục cho nhiều user, không để tool ghi dữ liệu của tenant khác, không tuyên bố “tool đã gọi” nếu chỉ có lời văn model, và không hứa exactly-once cho external side effects khi chưa có bằng chứng.

## 20. Checklist nghiệm thu và tài liệu tham khảo

### 20.1. Checklist trước khi xem là hoàn thành

- [ ] Có Spring AI BOM/Boot phù hợp và model hỗ trợ tool calling.
- [ ] Có tool `@Tool` thật, với input schema, dữ liệu fixture xác định và validation rõ.
- [ ] `ToolContext` lấy scope từ backend đã xác thực, không tin argument do model tự sinh.
- [ ] Tool read-only chạy trước; side-effect tool chỉ có trong nhánh được cấp quyền.
- [ ] `ChatClient` có `MessageChatMemoryAdvisor` trỏ đúng `ChatMemory` được quan sát.
- [ ] Có đúng **một** `ToolCallingAdvisor` trong chain, auto hoặc manual.
- [ ] Truyền `ChatMemory.CONVERSATION_ID` trên **mọi** request dùng memory.
- [ ] Conversation ID riêng cho từng thread/tenant và giữ nguyên qua nhiều lượt.
- [ ] Lượt A1 xác nhận **counter tool thật** tăng; không chỉ nhìn final text.
- [ ] Lượt A2 không gắn tool; kiểm memory đã giữ final answer A1 và câu hỏi follow-up.
- [ ] Snapshot A/B khác nhau, B không nhận/ghi memory của A.
- [ ] Biết tool messages trung gian không lưu vào memory **mặc định**.
- [ ] Có unit test tool Java, validation và memory eviction/role/order.
- [ ] Có integration test tool loop opt-in, không bắt CI luôn gọi provider trả phí.
- [ ] Có test `call()`/`stream()` và không subscribe cold publisher nhiều lần.
- [ ] Có chính sách retry/idempotency riêng khi tool có side effect.
- [ ] Biết `ChatMemory.clear` không tự xóa full history, vector docs và backup.
- [ ] Không log raw prompt, tool arguments, conversation IDs nhạy cảm và cached answer.
- [ ] Khi bật semantic memory, có scoped filter và thủ tục xóa/index đúng quyền.
- [ ] Khi chuyển Spring AI version, đối chiếu lại API và repository tool-message support.

### 20.2. Tài liệu Spring AI chính thức

- [Spring AI 2.0 — Tool Calling: @Tool, ToolContext và framework-controlled tool loop](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI 2.0 — ToolCallingAdvisor, auto-registration và lifecycle](https://docs.spring.io/spring-ai/reference/2.0/api/tools/tool-calling-advisor.html)
- [Spring AI 2.0 — Chat Memory: ChatMemory, MessageWindowChatMemory, conversation ID](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — Advisors API và thứ tự chạy](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0 — ChatClient API, cung cấp tools theo request](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Upgrade Notes: memory precedence và tool loop](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0.1 — Javadoc ToolContext](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/model/ToolContext.html)
- [Spring AI 2.0.1 — Javadoc MessageChatMemoryAdvisor.Builder](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html)
- [Spring AI — Tool Calling: memory inside/outside loop và backend compatibility](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Memory: lưu trữ, window và deprecation](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory, ChatClient integration (2.1+)](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)

### 20.3. Cẩn trọng về phiên bản Spring AI 2.1+

Từ **Spring AI 2.1.0**, `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` truyền thống được đánh dấu **deprecated** để chuyển dần sang **Session Memory**. Session Memory có event log đầy đủ hơn cho tool calls/responses và mặc định tương tác với tool loop theo hợp đồng riêng; không đơn giản chỉ thay tên class hoặc copy nguyên mọi assertion của bài 2.0.

Trên 2.1, key chung ưu tiên là `MemoryAdvisor.CONVERSATION_ID` hoặc shortcut `SessionAdvisors.session(id)`. Trong khi đó, `VectorStoreChatMemoryAdvisor` chưa nằm trong nhóm deprecated theo tài liệu hiện hành. Khi nâng cấp, cần kiểm tra source compatibility, cơ chế lưu event, JDBC SessionRepository và **migration dữ liệu từ kho snapshot cũ sang session log**; dùng cùng conversation ID không tự di chuyển lịch sử.

**Kết luận:** Một cuộc hội thoại “có bộ nhớ” **không** có nghĩa tự động lưu mọi bước gọi công cụ. Ở Spring AI 2.0, `MessageChatMemoryAdvisor` mặc định bao quanh `ToolCallingAdvisor`: model có thể gọi Java `@Tool` nhiều lần trong một lượt, nhưng memory thường chỉ giữ **USER và ASSISTANT final**. Bài capstone đạt yêu cầu khi bạn **chứng minh tool thật sự được gọi**, **đọc đúng memory theo conversation ID**, **kiểm hai người dùng không trộn lịch sử**, và hiểu cách bảo vệ dữ liệu/cost/side effects khi có retry, streaming hoặc Vector Store. Đây là nền tảng để chuyển từ chatbot minh họa sang trợ giảng Spring AI vận hành đáng tin cậy.




