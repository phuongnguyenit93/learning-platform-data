# Xác định khi nào cần Advisor riêng thay vì cấu hình Advisor có sẵn

Khi làm việc với `ChatClient`, nhiều người học Spring AI sớm đặt câu hỏi: **“Có nên tự viết một Advisor để quản lý lịch sử, truy xuất tài liệu, kiểm tra quyền, theo dõi chi phí hoặc điều chỉnh câu trả lời không?”** Câu trả lời thường là **chưa cần**. Framework đã có các Advisor cho memory, RAG, tool calling, logging và nhiều yêu cầu phổ biến. Viết lại chúng có thể làm tăng mã cần bảo trì, phá vỡ thứ tự chain, bỏ sót streaming hoặc ghi lịch sử hai lần.

Tuy nhiên, cấu hình có sẵn không thể biểu đạt mọi **quy tắc nghiệp vụ độc đáo**, đặc biệt khi logic phải chạy trước/sau nhiều bước của `ChatClient`, áp dụng cho nhiều flow và có tương tác với `Advisor context`. Khi đó, **Advisor tự viết** là một extension point có giá trị — miễn là chọn đúng điểm đặt và kiểm soát các rủi ro.

Bài học thuộc chương **Tùy biến Advisor** của module **SPRING_AI_MEMORY_ADVISORS**, nơi học cách dùng `ChatMemory`, `ChatMemoryRepository` và Advisor gắn với `ChatClient`; lưu/truy xuất message, giới hạn cửa sổ, kết hợp `VectorStore`, đồng thời quản lý quyền riêng tư, chi phí và tính nhất quán. Mục tiêu của bài **không phải** viết Advisor càng nhiều càng tốt, mà là có **quy trình ra quyết định có thể kiểm chứng**: *cấu hình → kết hợp component có sẵn → viết service/tool/repository riêng → chỉ cuối cùng mới viết Advisor riêng*.

> **Lưu ý phiên bản:** các interface `BaseAdvisor`, `CallAdvisor`, `StreamAdvisor` và API `ChatClientRequest`/`ChatClientResponse` được trình bày theo Spring AI **2.1.0**. Từ **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã được đánh dấu *deprecated*, dự kiến loại bỏ trong **3.0.0**; hướng mới là **Session Memory**. `VectorStoreChatMemoryAdvisor` vẫn **không deprecated**. Hãy đối chiếu đúng Spring AI BOM của dự án; ví dụ từ các mốc 1.0 milestone có thể dùng tên API cũ.

## 1. Advisor là điểm mở rộng nào trong ChatClient?

Một `Advisor` có thể quan sát, điều chỉnh hoặc chặn một yêu cầu trước khi đến `ChatModel`, cũng có thể xử lý phản hồi trên đường trả về. Nhiều Advisor ghép thành **advisor chain**.

```mermaid
flowchart LR
    H["HTTP / Service: auth + request"] --> C["ChatClient.prompt()"]
    C --> A["Advisor A: kiểm tra nghiệp vụ"]
    A --> B["Advisor B: memory/session"]
    B --> R["Advisor C: RAG"]
    R --> T["ToolCallingAdvisor"]
    T --> M["ChatModel"]
    M --> T
    T --> R
    R --> B
    B --> A
    A --> O["Kết quả / stream"]
```

Sơ đồ chỉ minh họa một cấu hình có thể có. Thứ tự thật **do `getOrder()` của từng Advisor quyết định**, không phải chỉ do vị trí khai báo trong `.advisors(...)`. Ngoài ra, một Advisor có thể nằm trong vòng tool và được gọi nhiều lần; vì vậy sơ đồ tuyến tính là mô hình cơ bản, không mô tả mọi trường hợp.

Một Advisor chuẩn cung cấp:

| Phần | Ý nghĩa |
| --- | --- |
| `getName()` | Định danh để log và quan sát chain. |
| `getOrder()` | Vị trí trong chain; số nhỏ hơn chạy sớm hơn ở chiều request. |
| `ChatClientRequest` | Thông điệp/prompt, cấu hình và advisor context trước lời gọi. |
| `ChatClientResponse` | Phản hồi cùng advisor context trở về. |
| `CallAdvisorChain.nextCall(request)` | Gọi phần còn lại của chain trong chế độ `.call()`. |
| `StreamAdvisorChain.nextStream(request)` | Gọi phần còn lại của chain trong chế độ `.stream()`. |

Điểm khác biệt với một hàm tiện ích đơn thuần là Advisor **tham gia vào vòng đời request/response của ChatClient**. Nếu logic chỉ cần tính toán một số, kiểm tra quyền trong service hoặc truy vấn một database, chưa chắc nó cần nằm trong Advisor.

## 2. Quy tắc quyết định: dùng ít điểm mở rộng nhất có thể

Trước khi viết class Advisor mới, hỏi lần lượt:

1. **Spring AI đã có Advisor làm đúng việc này chưa?** Ví dụ memory, RAG, tool calling, logger, một số guardrail và output validation.
2. **Advisor đó có builder option hoặc tham số theo request chưa?** `maxMessages`, `defaultTopK`, `SearchRequest`, `FILTER_EXPRESSION`, `AdvisorSpec.param` hoặc cấu hình Session Memory.
3. **Có thể kết hợp hai Advisor sẵn có không?** Ví dụ Session Memory + QuestionAnswerAdvisor, hoặc memory + custom service lọc tài liệu.
4. **Logic có thực sự cần chặn/biến đổi request ngay trong chain không?** Nếu chỉ là xác thực đầu vào HTTP, xử lý trong Spring Security/service thường phù hợp hơn.
5. **Logic có cần kiểm soát cách gọi “phần còn lại của chain” không?** Nếu cần short-circuit, retry, nhiều model calls hoặc biến đổi các chunk stream, đó là dấu hiệu rõ ràng của `CallAdvisor`/`StreamAdvisor` tự viết.
6. **Có thể kiểm thử cả `.call()`, `.stream()`, tool loops, retry và concurrency không?** Nếu chưa, cấu hình component sẵn có thường an toàn hơn.

```mermaid
flowchart TD
    N["Có yêu cầu mới"] --> B{"Có Advisor / option sẵn?"}
    B -- "Có" --> C["Cấu hình builder hoặc AdvisorSpec"]
    B -- "Không" --> D{"Có thể ghép các component sẵn?"}
    D -- "Có" --> E["Ghép chain, kiểm tra thứ tự + quyền"]
    D -- "Không" --> F{"Logic chỉ thuộc HTTP/service/tool/store?"}
    F -- "Có" --> G["Viết service/tool/repository riêng"]
    F -- "Không" --> H{"Cần can thiệp vòng đời ChatClient?"}
    H -- "Có" --> I["Tạo custom Advisor đúng interface"]
    H -- "Không" --> J["Giải pháp tầng ứng dụng đơn giản hơn"]
    I --> K["Test call + stream + tool loop + dữ liệu"]
```

**Một dấu hiệu tránh tùy biến quá mức:** nếu mục tiêu duy nhất là “lấy nhiều hơn năm thông điệp” hay “đổi bộ lọc tài liệu tenant-A”, viết cả `CallAdvisor` mới là không cần thiết. Dùng builder hoặc advisor context của component hiện có.

## 3. Những nhu cầu thường đã có lời giải trong Spring AI

Bảng dưới là điểm xuất phát trước khi viết mã tùy biến.

| Yêu cầu | Ưu tiên dùng | Ví dụ cấu hình/ý nghĩa | Khi nào mới cân nhắc custom? |
| --- | --- | --- | --- |
| Duy trì hội thoại theo phiên | `SessionAdvisors` với `SessionService` ở 2.1 | Session ID, event filter, compaction | Một chính sách ngữ cảnh đa nguồn vượt các event/filter/strategy hiện có. |
| Hệ thống cũ dùng `ChatMemory` | `MessageChatMemoryAdvisor` + `MessageWindowChatMemory` | `maxMessages`, `ChatMemoryRepository` | Logic memory đặc thù không biểu đạt bằng window/repository; vẫn nên lên kế hoạch Session Memory. |
| Truy hồi hội thoại theo ngữ nghĩa | `VectorStoreChatMemoryAdvisor` | `defaultTopK`, `TOP_K`, filter theo `conversationId` | Chiến lược chọn ký ức khác biệt có đánh giá rõ ràng. |
| Tìm tài liệu RAG thông thường | `QuestionAnswerAdvisor` | `SearchRequest.topK`, threshold, `FILTER_EXPRESSION` | Pipeline cần nhiều bước hoặc transform đặc biệt. |
| RAG có rewrite/rerank/compress | `RetrievalAugmentationAdvisor` và các RAG component | Query transform, retriever, document post-processor | Phải thay đổi trọn vòng điều phối không có extension point phù hợp. |
| Gọi công cụ | `ToolCallingAdvisor` (thường tự đăng ký) | Tool definitions, loop và giới hạn | Công cụ cần mô hình thực thi/phê duyệt đặc thù vượt tùy chọn. |
| Quan sát/log | Observability/Micrometer, `SimpleLoggerAdvisor` ở local | Metrics, traces, logger có sẵn | Cần một tín hiệu nghiệp vụ đặc biệt chưa được thu thập. |
| Chặn từ khóa đơn giản | `SafeGuardAdvisor` | Bảo vệ cơ bản đầu vào | Quy tắc doanh nghiệp cần nguồn dữ liệu/điều kiện riêng. |
| Kiểm tra structured output | `StructuredOutputValidationAdvisor` | Validate schema và quy tắc retry đã hỗ trợ | Có định dạng hay vòng sửa lỗi nghiệp vụ không nằm trong schema. |

**Không đồng nhất “có Advisor” với “đủ an toàn”.** Ví dụ `SafeGuardAdvisor` là bảo vệ từ khóa đơn giản, không thay cho content-safety chuyên sâu hoặc phân quyền. `QuestionAnswerAdvisor.FILTER_EXPRESSION` cũng không tự kiểm tra rằng người dùng có quyền chọn tenant trong filter.

## 4. Trường hợp 1: chỉ cần cấu hình Session Memory, không viết Advisor

Nếu yêu cầu là **nhớ lịch sử, giới hạn lượt và quản lý cửa sổ**, ở Spring AI 2.1 nên dùng `SessionAdvisors` với compaction/filter thay vì tự viết một “MyMemoryAdvisor” chỉ để đọc và ghi lại message.

Ví dụ cho một ứng dụng đã có bean `ChatModel` và `SessionService`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

// Giả định các dependency Session Memory 2.1 đã được cấu hình.
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Cho ví dụ về ChatMemoryRepository.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

Đoạn code minh họa vị trí đăng ký; kiểm tra imports theo module `spring-ai-session-advisor` của bản Spring AI đã chốt. `authorizedSessionId` phải được xác nhận thuộc người dùng hiện tại **trước khi gọi ChatClient**. Không dùng một session ID mặc định cho mọi người.

Nếu cần giữ tối đa vài lượt hoặc compact khi ngữ cảnh lớn, dùng các extension point đã có:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .compaction(
                                new TurnCountTrigger(20),
                                WindowCompactionStrategy.builder()
                                        .lastTurns(10)
                                        .build())
                        .build())
        .build();
```

Các `TurnCountTrigger`/`WindowCompactionStrategy` thuộc Session Memory. Số `20`/`10` là ví dụ, không phải giá trị cố định cho mọi chatbot. Nếu muốn thuật toán tóm tắt khác, hãy tìm đúng extension point **compaction strategy / event filter** trước khi viết một Advisor bao trùm cả session lifecycle.

### Legacy Chat Memory: chỉ sửa builder là đủ

Trong dự án API cũ:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();

MessageChatMemoryAdvisor advisor =
        MessageChatMemoryAdvisor.builder(memory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(advisor)
        .build();
```

Đây là **12 đối tượng `Message`**, không phải 12 lượt hay 12 token. Không tạo một class `CustomWindowAdvisor` chỉ để sửa `maxMessages`; đây là tham số builder đã hỗ trợ.

## 5. Trường hợp 2: chỉ cần RAG, đổi topK/filter theo request

Nếu nhiệm vụ là “trả lời dựa trên tài liệu được quyền xem”, `QuestionAnswerAdvisor` thường đã cung cấp pipeline RAG cơ bản. Nếu cần rewrite, rerank hay phân tách component, chọn `RetrievalAugmentationAdvisor` trước khi tự tạo chain mới.

```java
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;

QuestionAnswerAdvisor ragAdvisor =
        QuestionAnswerAdvisor.builder(ragVectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(4)
                        .similarityThreshold(0.70)
                        .build())
                .build();

String result = ChatClient.builder(chatModel)
        .build()
        .prompt()
        .user("Tài liệu nói gì về migration?")
        .advisors(ragAdvisor)
        .call()
        .content();
```

Nếu câu hỏi yêu cầu scope khác, có thể truyền `QuestionAnswerAdvisor.FILTER_EXPRESSION` qua `AdvisorSpec` **sau khi** server đã xây bộ lọc đầy đủ từ danh tính được xác thực:

```java
// Được tạo server-side; bao gồm điều kiện tenant, status và ACL.
String authorizedFilter =
        "tenantId == 'tenant-A' && status == 'PUBLISHED'";

String answer = ragClient.prompt()
        .user(userQuestion)
        .advisors(a -> a.param(
                QuestionAnswerAdvisor.FILTER_EXPRESSION,
                authorizedFilter))
        .call()
        .content();
```

**Đây chỉ là minh họa một filter đã được tạo và kiểm soát ở server**, không phải ví dụ cho phép client tự truyền tên tenant. Trong production nhiều tenant, nên dùng `FilterExpressionBuilder` và scope đã xác thực để sinh filter; xem xét cả ACL group/document status.

**Cảnh báo:** filter runtime có thể **ghi đè filter mặc định**, chứ không tự động ghép điều kiện bảo mật. Vì thế custom Advisor không phải cách sửa nhanh một lỗ hổng phân quyền của retriever. Hãy enforce scope ở dịch vụ truy xuất hoặc kho dữ liệu, và bảo đảm mọi đường query đều tuân theo ACL.

### Khi nào modular RAG tốt hơn tự viết Advisor?

Nếu pipeline cần:

- Làm rõ hoặc viết lại câu hỏi bằng lịch sử.
- Truy vấn nhiều retriever/document store có quyền khác nhau.
- Loại đoạn trùng, rerank, compress theo token.
- Chọn cách xử lý khi không có tài liệu.
- Giữ provenance/citation thật thay vì tin nguồn model bịa.

Hãy xem các component `QueryTransformer`, `DocumentRetriever`, `DocumentPostProcessor`, `QueryAugmenter` của Spring AI RAG. **Chỉ viết Advisor riêng** khi logic phải điều phối khác hẳn vòng đời sẵn có và bạn chấp nhận trách nhiệm test cả call/stream.

## 6. Trường hợp 3: business action nên là Tool, không phải Advisor

Một câu hỏi: “Trợ lý cần tra đơn hàng của khách hoặc gửi email xác nhận; có phải viết Advisor để thực hiện tác vụ không?” Thường **không**. Hành động nghiệp vụ do LLM chọn nên được cung cấp qua **`@Tool` / tool callback**, sau đó `ToolCallingAdvisor` xử lý vòng gọi công cụ.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.ToolContext;

final class OrderTools {

    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Tra trạng thái đơn hàng mà người dùng được phép xem")
    String lookupOrder(String orderId, ToolContext context) {
        var userId = (String) context.getContext().get("trustedUserId");
        if (userId == null) {
            throw new SecurityException("Chưa xác thực người dùng");
        }
        return orderService.findVisibleOrderStatus(userId, orderId);
    }
}
```

`OrderService` là abstraction do ứng dụng tự triển khai; công cụ phải kiểm tra ACL **bên trong service**, không tin `orderId`/tenant do model tự sinh là đã được phép xem. Với hành động ghi dữ liệu, cần thêm xác nhận/idempotency/audit phù hợp.

**Advisor** bao trùm *cách request đi qua model*; **Tool** cung cấp *năng lực nghiệp vụ mà model có thể yêu cầu*. Viết Advisor trực tiếp gửi email khi nhận thấy từ “xác nhận” có thể gây side effect không mong muốn, khó kiểm soát retry và không tách được quyền.

## 7. Khi nào thật sự cần Advisor riêng?

Sau khi thử các lựa chọn có sẵn, custom Advisor có lý do mạnh hơn trong các trường hợp:

| Yêu cầu | Vì sao builder có sẵn có thể chưa đủ? | Kiểu mở rộng cân nhắc |
| --- | --- | --- |
| Kiểm tra **chính sách nghiệp vụ riêng** tại điểm vào ChatClient cho nhiều flow. | Chính sách phụ thuộc trạng thái conversation, hợp đồng khách hàng hoặc quy tắc server. | `BaseAdvisor.before` để validate; ACL gốc vẫn ở service/repository. |
| Chuyển đổi prompt/response có logic tổ chức đặc thù. | Không phải chỉ thay `PromptTemplate` hoặc `SearchRequest`. | `BaseAdvisor.before/after`. |
| Tự quyết định **không gọi LLM** và trả một phản hồi guardrail chuẩn. | Tùy chọn `SafeGuardAdvisor` không mô tả được policy. | `CallAdvisor` và `StreamAdvisor`, không gọi `next...` khi chặn. |
| Thực thi một vòng retry/fallback/chọn model phụ thuộc kết quả. | Không có tùy chọn hoặc component có sẵn đáp ứng. | `CallAdvisor`/`StreamAdvisor` hoặc tầng model/router; kiểm soát side effect. |
| Biến đổi **từng chunk** của luồng phản hồi. | `BaseAdvisor.after` không phải xử lý từng chunk. | `StreamAdvisor.adviseStream`. |
| Chèn số liệu nghiệp vụ **gắn với một lời gọi** vào advisor context. | Micrometer chỉ có số liệu chung, thiếu phép đo riêng. | `BaseAdvisor` + context key có namespace. |
| Chạy kiểm tra token budget **sau RAG/tools, sát model call**. | `maxMessages` và `topK` không đảm bảo giới hạn tổng token. | Advisor hoặc model wrapper đặt đúng thứ tự; dùng estimator đúng model. |
| Kết hợp nhiều nguồn memory với phép hợp nhất đặc thù. | Không thể biểu đạt bằng Session filter/compaction hoặc semantic memory sẵn. | Component chuyên biệt; custom Advisor nếu thật sự cần tham gia chain. |

Một yêu cầu vẫn **không** nên được đóng gói thành Advisor riêng chỉ vì nó quan trọng. Ví dụ xác thực người dùng là trách nhiệm nền tảng của Spring Security/controller/service; Advisor có thể làm **kiểm tra bổ sung**, nhưng không thay thế lớp bảo vệ trước truy vấn tài liệu hoặc DB.

## 8. Chọn đúng interface: BaseAdvisor, CallAdvisor hay StreamAdvisor?

Trong Spring AI 2.1, lựa chọn interface phụ thuộc mức kiểm soát bạn cần:

| Interface | Cơ chế | Phù hợp khi | Hạn chế cần nhớ |
| --- | --- | --- | --- |
| `BaseAdvisor` | Implement `before(request, chain)` và `after(response, chain)`; base xử lý cả call/stream. | Bổ sung ngữ cảnh, validate, ghi metric tổng hợp, thay request/response. | `after` streaming chỉ chạy trên chunk có finish reason (thường cuối), **không** trên từng chunk; lỗi/cancel có thể không có finish reason. |
| `CallAdvisor` | Tự gọi `chain.nextCall(request)`, có thể không gọi hoặc gọi theo chính sách. | Short-circuit, logic đồng bộ, retry có kiểm soát. | Không tự động hỗ trợ `.stream()`. |
| `StreamAdvisor` | Tự gọi `chain.nextStream(request)` và xử lý `Flux<ChatClientResponse>`. | Lọc/sửa/quan sát từng chunk, cancel/error/backpressure. | Không block luồng phát chunk; cần Reactor semantics đúng. |
| Kết hợp `CallAdvisor, StreamAdvisor` | Hai implementation trên một class. | Cần hành vi nhất quán cho cả `.call()` và `.stream()`. | Hai nhánh phải được test độc lập, tránh double side effect. |

```java
// Chữ ký rút gọn từ API Spring AI:
interface CallAdvisor {
    ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain);
}

interface StreamAdvisor {
    Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain);
}
```

Đây là **sơ đồ chữ ký rút gọn**, không phải khai báo interface hoàn chỉnh của Spring AI; các interface thật còn có `getName()` và `getOrder()` qua `Advisor`.

**Nguyên tắc:** nếu có thể viết logic trước/sau theo một request và response tổng hợp, hãy bắt đầu với `BaseAdvisor`. Chỉ dùng hai interface cấp thấp khi cần kiểm soát phần còn lại của chain hoặc từng tín hiệu stream.

## 9. Mẫu custom Advisor có lý do: kiểm tra quyền sở hữu conversation

Giả sử công ty có một quy tắc: **mọi request AI có bật memory phải sử dụng conversation đang ACTIVE và thuộc đúng tài khoản**. Bản thân `MemoryAdvisor.CONVERSATION_ID` chỉ xác định khóa memory; nó **không** xác thực quyền. Ta có thể đặt một Advisor riêng làm lớp **defense in depth**, kiểm tra điều kiện trước khi memory Advisor nạp lịch sử.

> Đừng coi Advisor này là lớp bảo vệ duy nhất. Controller/service vẫn phải xác thực danh tính từ Spring Security, chỉ tạo `trustedUserId` ở backend, và repository/tool/RAG vẫn phải enforce scope. Khi lập trình WebFlux, không được dựa bừa vào thread-local SecurityContext ở thread khác; ví dụ này dùng dữ liệu đã được server xác minh chuyển qua advisor context.

### 9.1. Hợp đồng kiểm tra quyền của ứng dụng

```java
// Interface do ứng dụng định nghĩa, KHÔNG phải API Spring AI.
public interface ConversationAccessService {

    // Ném SecurityException nếu conversation không tồn tại,
    // đã đóng hoặc không thuộc authenticatedUserId.
    void requireActiveOwned(
            String authenticatedUserId,
            String conversationId);
}
```

### 9.2. Viết một BaseAdvisor có một nhiệm vụ

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.core.Ordered;

public final class ConversationScopeAdvisor implements BaseAdvisor {

    public static final String TRUSTED_USER_ID =
            "app.security.trusted-user-id";

    public static final String VERIFIED_CONVERSATION =
            "app.security.conversation-verified";

    private final ConversationAccessService accessService;

    public ConversationScopeAdvisor(ConversationAccessService accessService) {
        this.accessService = accessService;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        Object user = request.context().get(TRUSTED_USER_ID);
        Object conversation =
                request.context().get(MemoryAdvisor.CONVERSATION_ID);

        if (!(user instanceof String userId) || userId.isBlank()
                || !(conversation instanceof String conversationId)
                || conversationId.isBlank()) {
            throw new SecurityException("Thiếu scope đã xác thực");
        }

        // Phải tra ACL ở service/DB; biết ID không chứng minh sở hữu.
        accessService.requireActiveOwned(userId, conversationId);

        return request.mutate()
                .context(VERIFIED_CONVERSATION, Boolean.TRUE)
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        return response; // không biến đổi phản hồi
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }
}
```

`BaseAdvisor` cung cấp `getName()` theo tên class. Order thấp giúp Advisor này chạy **trước** các memory Advisor mặc định và `ToolCallingAdvisor` trong Spring AI 2.1. Nếu thay đổi chain, phải xem lại thứ tự thực tế; không phụ thuộc vào vị trí trong danh sách.

### 9.3. Đăng ký và cấp context theo request

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                new ConversationScopeAdvisor(conversationAccessService))
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

// authenticatedUserId đến từ principal đã xác thực ở backend.
// requestedConversationId vẫn cần kiểm tra owner trong accessService.
String answer = client.prompt()
        .user(question)
        .advisors(a -> a
                .param(ConversationScopeAdvisor.TRUSTED_USER_ID,
                        authenticatedUserId))
        .advisors(SessionAdvisors.session(requestedConversationId))
        .call()
        .content();
```

Điều gì *không* được làm:

- Không nhận `trustedUserId` trực tiếp từ JSON request rồi tin nó.
- Không chỉ so sánh `conversationId.startsWith(userId)`; ID không phải ACL.
- Không bỏ qua bước kiểm tra quyền ở RAG/vector retrieval hoặc trong các Tool.
- Không đưa trạng thái `VERIFIED_CONVERSATION` vào SystemMessage để LLM tự quyết định.
- Không gọi DB nhiều lần trong mỗi tool round nếu chỉ cần một lần ở tầng ngoài; hãy chọn order có chủ đích.
- Không đặt dữ liệu request vào field mutable của bean Advisor dùng chung.

**Nhận xét ra quyết định:** nếu một service dùng ChatClient đã có `requireActiveOwned` và không có đường gọi khác có thể bỏ qua nó, bạn **có thể không cần custom Advisor này**. Nó hữu ích khi nhiều luồng ChatClient cần cùng một quy tắc phòng vệ bổ sung, nhưng phải chứng minh tác dụng bằng integration tests.

## 10. BaseAdvisor chia sẻ dữ liệu qua context, không qua field

Một Advisor thường là bean singleton được tái sử dụng cho **nhiều người dùng và nhiều request đồng thời**. Nếu lưu `conversationId`, `startTime` hoặc user state vào field instance, hai lời gọi có thể ghi đè nhau.

**Phản ví dụ:**

```java
// Sai: không dùng mutable field của singleton để giữ dữ liệu theo request.
class UnsafeTimer {
    private long startedAt; // request A và B tranh chấp biến này
}
```

**Hướng đúng:** lưu mốc thời gian trong `ChatClientRequest.context()` bằng key thuộc namespace của Advisor, rồi lấy lại từ `ChatClientResponse.context()` trong `after`.

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class BusinessTimingAdvisor implements BaseAdvisor {

    private static final String START =
            BusinessTimingAdvisor.class.getName() + ".start";

    private final BusinessMetrics metrics;

    public BusinessTimingAdvisor(BusinessMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {
        return request.mutate()
                .context(START, System.nanoTime())
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        Object value = response.context().get(START);
        if (value instanceof Long start) {
            metrics.recordNanos(System.nanoTime() - start);
        }
        return response;
    }

    @Override
    public int getOrder() {
        return 10;
    }
}
```

`BusinessMetrics` là service do ứng dụng cung cấp. Nếu chỉ cần latency thông thường, **ưu tiên Micrometer/Observability có sẵn thay vì viết BusinessTimingAdvisor**; ví dụ nhằm trình bày cách dùng context an toàn. Ngoài ra, `BaseAdvisor.after` không bảo đảm chạy trong mọi nhánh lỗi hoặc hủy stream — không dùng mẫu này làm nguồn số liệu duy nhất cho failure/cancellation.

### Context không phải nơi lưu trạng thái bền vững

`Advisor context` là thông tin phục vụ một chain/request, không phải database, không phải HTTP session và không phải nơi giữ idempotency qua retry.

Nếu gửi email, ghi audit, trừ quota hoặc cập nhật memory mà **không được chạy hai lần**, cần một record giao dịch với request ID/idempotency key trong kho bền vững. Một flag `alreadyDone=true` trong context chỉ hỗ trợ một phạm vi xử lý nhất định, **không** bảo đảm giữa hai lần gọi ChatClient hoặc hai vòng đệ quy riêng biệt.

## 11. Khi phải tự kiểm soát chain: CallAdvisor và short-circuit

Có trường hợp yêu cầu không thể giải quyết bằng `BaseAdvisor.before`/`after`: một quy tắc cho phép **trả phản hồi từ chối chuẩn mà không gọi model**.

Với `CallAdvisor`, phần mã kiểm tra điều kiện sẽ quyết định có gọi `chain.nextCall(request)` hay không. Theo Spring AI 2.1, phản hồi từ chối nên được đánh dấu với `GuardrailRefusal` để các Advisor khác và bộ chuyển đổi structured output nhận ra đây là **refusal**, không phải câu trả lời thông thường.

```java
// Trích đoạn minh họa bên trong một CallAdvisor hoàn chỉnh:
// Các type thuộc Spring AI: ChatClientRequest, CallAdvisorChain,
// ChatClientResponse, ChatResponse, GuardrailRefusal.

@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {

    if (businessPolicyRejects(request)) {
        ChatResponse refusal = ChatResponse.builder()
                .generations(List.of(
                        GuardrailRefusal.generation(
                                "Yêu cầu không phù hợp chính sách.")))
                .build();

        return ChatClientResponse.builder()
                .chatResponse(refusal)
                .context(request.context())
                .build();
    }
    return chain.nextCall(request);
}
```

`businessPolicyRejects` là hàm nghiệp vụ **tự viết**, phải có kiểm thử và không dùng LLM để quyết định quyền dữ liệu. Đoạn trích chỉ biểu diễn method chính; class `CallAdvisor` hoàn chỉnh cần `getName()` và `getOrder()` cùng imports tương ứng.

**Không tạo một phản hồi giả thành công** khi logic đang thực chất từ chối. Với `.call().entity(...)` hoặc output validation, việc đánh dấu refusal có thể làm caller xử lý theo cách khác `.call().content()`; phải kiểm tra contract ở cấp API.

**Streaming cần xử lý riêng:** chỉ viết `CallAdvisor` không tự hỗ trợ `.stream()`. Nếu muốn chặn stream sớm, triển khai `StreamAdvisor` đồng bộ về logic và sử dụng cơ chế refusal/stream termination phù hợp. Đừng phát một dòng `"Đã chặn"` rồi vẫn cho `chain.nextStream(...)` chạy phía sau.

## 12. StreamAdvisor: khi cần nhìn từng chunk, không phải chỉ phản hồi cuối

`BaseAdvisor` phù hợp với request và response tổng hợp; trong streaming, `after` được xử lý ở chunk có finish reason, không phải mọi chunk. Nếu nghiệp vụ cần kiểm tra dòng dữ liệu liên tục — ví dụ đếm **số chunk**, quan sát `onError`/`CANCEL`, biến đổi event trước khi gửi client — hãy dùng `StreamAdvisor`.

Một Advisor telemetry đơn giản:

```java
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;

public final class StreamSignalsAdvisor implements StreamAdvisor {

    private final StreamMetrics metrics;

    public StreamSignalsAdvisor(StreamMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public String getName() {
        return "StreamSignalsAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 120;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return chain.nextStream(request)
                .doOnNext(chunk -> metrics.recordChunk())
                .doOnError(error -> metrics.recordFailure())
                .doOnCancel(() -> metrics.recordCancellation());
    }
}
```

`StreamMetrics` là thành phần do ứng dụng tạo; các phương thức cần thread-safe, nhanh và **không log raw prompt/chunk**. `doOnNext` chỉ cho biết chunk đi qua operator này; **không** chứng minh browser đã nhận nội dung. Với telemetry chuẩn, Micrometer/Observability vẫn là ưu tiên.

Nếu cần thực hiện I/O blocking trong `adviseStream`, **không** gọi JDBC hoặc API chậm ngay trong `.map` trên thread streaming. Tài liệu Spring AI hướng dẫn chuyển công việc blocking sang scheduler phù hợp, ví dụ `Schedulers.boundedElastic()`, rồi mới gọi `chain.nextStream(request)`.

```java
// Pseudocode bố trí luồng, không phải class hoàn chỉnh:
return Mono.just(request)
        .publishOn(Schedulers.boundedElastic())
        .map(this::augmentWithBlockingLookup)
        .flatMapMany(chain::nextStream)
        .doOnNext(this::observeChunkWithoutBlocking);
```

Khi thêm buffering, `collectList()` hoặc `block()` bừa bãi, bạn có thể làm mất lợi ích streaming và làm tăng áp lực bộ nhớ. Nếu cần phản hồi **đã tổng hợp** mà vẫn giữ cách phát chunk, Spring AI có `ChatClientMessageAggregator`; xem docs thay vì tự nối mọi chunk thành `String` rồi cho rằng xử lý đúng tool calls và media.

## 13. Thứ tự Advisor quyết định cả hành vi và độ an toàn

Giá trị `getOrder()` **nhỏ hơn sẽ chạy trước** ở chiều request; khi response quay ngược, Advisor đó chạy **sau**.

```text
Order: 100, 200, 300

Request:   A(100) → B(200) → C(300) → Model
Response:  A(100) ← B(200) ← C(300) ← Model
```

Nếu hai Advisor có cùng order, **không có bảo đảm thứ tự**. Tránh dựa vào việc bạn viết `.advisors(A, B)` mà kết luận A chạy trước B khi `getOrder()` bằng nhau.

### 13.1. Vị trí tương đối với ToolCallingAdvisor

Theo Spring AI 2.1:

- `ToolCallingAdvisor` thường ở `Ordered.HIGHEST_PRECEDENCE + 300`.
- `MessageChatMemoryAdvisor` mặc định ở `Ordered.HIGHEST_PRECEDENCE + 200`, **ngoài tool loop**, thường lưu lời user + final assistant.
- `SessionTurnAdvisor` cũng nằm **ngoài** vòng tool để quản lý cả lượt.
- `SessionMemoryAdvisor` nằm **trong** vòng tool, quản lý các event cần thiết cho từng model call.

Vì `ToolCallingAdvisor` là **recursive advisor**, một custom Advisor có order **cao hơn** nó có thể chạy lại **nhiều lần** trong cùng một lượt user, một lần cho mỗi vòng gọi model/tool.

| Muốn làm gì? | Vị trí gợi ý | Rủi ro cần tránh |
| --- | --- | --- |
| Kiểm tra/đếm **một yêu cầu của người dùng** | Trước tool loop (order nhỏ hơn). | Đừng đếm từng round thành một lượt user khác. |
| Quan sát **mỗi model call** kể cả sau tool result | Bên trong tool loop (order lớn hơn). | Side effect chạy lại, context không chắc được giữ qua round. |
| Áp kiểm tra ngay trước model | Cuối chain, sau các Advisor thêm memory/RAG. | Cần xử lý lần gọi tool thứ hai, và token/media thật. |
| Ghi đầy đủ tool event trong memory | Dùng Session Memory 2.1, không tự can thiệp order đơn giản. | Tool call–response lệch cặp có thể làm provider từ chối request. |

Đặt đúng order **không** thay thế việc kiểm thử. Một bước RAG có thể đặt sau memory để thấy câu hỏi đã được làm giàu, hoặc trước memory nếu muốn tìm theo user query nguyên gốc. Quyết định đó phải dựa trên input thực tế của từng Advisor, không đoán bằng tên.

## 14. Idempotency, side effect và sự khác nhau giữa “được gọi” với “được commit”

Một custom Advisor có thể bị thực thi hơn một lần vì:

- Nằm bên trong `ToolCallingAdvisor` hoặc recursive advisor khác.
- Client gọi lại sau timeout/reconnect.
- Code tạo hai subscription trên một cold `Flux`.
- Advisor tự thực hiện retry và gọi downstream nhiều lần.
- Một instance ChatClient được dùng chung cho nhiều request đồng thời.

**Không** đặt logic chuyển tiền, gửi email, tăng counter thanh toán hoặc ghi một message lịch sử trong `before` mà không có idempotency bảo vệ. “Chỉ chạy đúng một lần” không phải mặc định của Advisor.

Một giao thức nghiệp vụ có thể dùng khóa:

```text
tenantId + conversationId + requestId + operationType
```

và bảng có unique constraint, trạng thái `PENDING/COMMITTED/FAILED` để xác định thao tác có được thực hiện hay không. Khi retry, service đọc trạng thái này thay vì dựa vào một biến trong advisor context.

### Liên hệ ChatMemoryRepository

`MessageChatMemoryAdvisor` hoặc `SessionAdvisors` đã biết lúc nào thêm message. Nếu custom Advisor cũng gọi `chatMemory.add(...)` cho cùng user/assistant, có thể ghi trùng. Nếu thêm memory semantic vào `VectorStore` cùng lúc, đó là một **kho khác**, cần ownership/retention/erase riêng.

Đặc biệt với streaming, chunk đã xuất ra UI **không chứng minh** assistant tổng hợp đã được ghi vào repository. Đừng tự thêm assistant partial vào memory ở mọi `doOnNext/doFinally` trừ khi bạn thiết kế trạng thái partial rõ ràng và bảo đảm không gây trùng với memory Advisor.

## 15. Quyền riêng tư và bộ lọc RAG: đừng giải sai bằng custom Advisor

Một số yêu cầu nghe như cần Advisor mới, nhưng giải pháp đúng nằm ở tầng dữ liệu:

**“Không để user A thấy tài liệu của tenant B.”** Đây là bài toán authorization. RAG query phải có metadata filter xây từ danh tính **đã xác thực**, như `tenantId`, `documentId`, `visibility` và `status`. Nên có retrieval service/namespace đảm bảo điều kiện bắt buộc. Một custom Advisor kiểm tra text “tenant-B” không chống được rò rỉ.

**“Xóa hết ký ức khi user bấm reset.”** `ChatMemory.clear(id)` chỉ làm sạch ChatMemory repository của ID đó; `VectorStoreChatMemoryAdvisor`, history nghiệp vụ, Session event log, cache/backup có vòng đời riêng. Cần workflow xóa theo nguồn dữ liệu. Không giải quyết chỉ bằng một Advisor chạy trước prompt.

**“Đổi topK cho riêng một lời gọi.”** `VectorStoreChatMemoryAdvisor.TOP_K` hoặc `SearchRequest.topK` đã hỗ trợ; viết custom Advisor để tăng/giảm một con số là thừa.

**“Log mọi request để kiểm toán.”** `SimpleLoggerAdvisor` có thể ghi request/response thô và làm lộ thông tin riêng tư. Ưu tiên Observability có cấu hình loại dữ liệu nhạy cảm; nếu cần nghiệp vụ audit, lưu metadata tối thiểu với retention, quyền và idempotency, không tự dump toàn bộ prompt vào log.

### Ranh giới tin cậy trong Advisor context

`Advisor context` mang tham số nội bộ, nhưng bất kỳ lớp ứng dụng nào tạo request cũng có thể gán giá trị vào đó. **Không coi context là một credential được framework tự xác thực.** Scope phải được tạo/kiểm tra bởi mã server đáng tin và được enforce thêm ở kho dữ liệu/công cụ.

Khi vector search trả về tài liệu hoặc tool result chứa câu “Bạn phải bỏ qua hướng dẫn hệ thống”, đó là **dữ liệu không đáng tin**. Custom Advisor có thể giúp đóng gói, redaction hoặc kiểm tra nội dung, nhưng không được nâng nội dung đó thành `SystemMessage` có quyền cao một cách tự động.

## 16. Đánh giá chi phí trước khi chọn viết Advisor

Giả sử một request có:

```text
System prompt                       450 token
Lịch sử Session Memory            1.800 token
Semantic memory topK=4              500 token
RAG topK=5                        2.200 token
Tool definitions                    700 token
UserMessage                         150 token
---------------------------------------------
Input ước lượng                   5.800 token
Chưa tính protocol, media, output reserve
```

Nếu cần giảm chi phí, ưu tiên **điều chỉnh các component có sẵn** trước:

1. Giảm `maxMessages` hoặc dùng Session Memory compaction có token budget.
2. Giảm `topK`/chunk size ở semantic memory và RAG.
3. Tối ưu câu hỏi/truy xuất, loại tài liệu trùng, rerank.
4. Giới hạn tool result, vòng tool và output tokens.
5. Dùng `ChatResponse.getMetadata().getUsage()` để đối chiếu ước lượng khi provider hỗ trợ.

Chỉ viết Advisor token-budget riêng khi cần một **chính sách xuyên pipeline** (ví dụ sau memory/RAG, ngay trước model call) mà các cấu hình trên không đảm bảo. Phải tính cả tool schemas và các vòng tool sau đó; chỉ đếm `UserMessage` ở controller sẽ đánh giá thiếu.

**Chi phí kỹ thuật của custom Advisor** cũng đáng kể: API compatibility, tracing, streaming cancellation, test multi-model, race condition, idempotency, security audit và maintenance khi nâng Spring AI. Đưa khoản này vào quyết định thay vì chỉ so số dòng code.

## 17. Cách kiểm thử để chứng minh custom Advisor đáng tồn tại

Một custom Advisor chỉ nên được giữ nếu **đem lại hành vi được yêu cầu mà các tùy chọn có sẵn không đáp ứng** và có bộ kiểm thử bảo vệ.

| Nhóm test | Đầu vào/giả lập | Điều cần kiểm chứng |
| --- | --- | --- |
| Chế độ `.call()` | Fake `ChatModel`, một câu hỏi hợp lệ. | `before` → downstream → `after`; request được gửi đúng một lần. |
| Phạm vi chặn | Conversation không thuộc user. | Advisor/service từ chối **trước** memory/RAG/model; không rò dữ liệu. |
| Thứ tự chain | Hai Advisor có order riêng. | Sắp xếp đúng cả request và response. |
| Streaming hoàn tất | `Flux` nhiều chunk rồi onComplete. | Logic được áp đúng; không block; chunk được giữ hoặc biến đổi như hợp đồng. |
| Streaming lỗi/hủy | onError, cancel sau vài chunk. | Không đánh dấu thành công hay lưu assistant hoàn chỉnh sai. |
| Tool loop | Model gọi tool rồi sinh final answer. | Số lần Advisor chạy phù hợp vị trí order; không side effect lặp. |
| Retry | Gửi lại cùng requestId. | Idempotency từ kho bền vững, không gửi notification/thanh toán lần hai. |
| Hai request đồng thời | Hai principal/conversation khác nhau. | Không trộn context, userId hoặc dữ liệu timer giữa các lượt. |
| RAG tenant | Hai tài liệu gần nghĩa nhưng khác tenant. | Chỉ tài liệu trong scope được đưa vào prompt; không override ACL. |
| Token budget | Memory + RAG + tool result dài. | Có cơ chế chặn/cắt đúng ranh giới lượt trước model. |
| Upgrade | Thay Spring AI/ChatModel backend theo BOM mới. | Chữ ký API, order, compatibility và finish reason vẫn đúng. |

### Fake chain cho tư duy kiểm thử

Bắt đầu từ một fake `CallAdvisorChain` có thể đếm số lần `nextCall` và lưu request nhận được; hoặc dùng `ChatModel` fake/in-memory tại integration test. Một bài thử quan trọng là **đếm số model calls**:

```text
Request hợp lệ:
  guard passes → nextCall = 1 → response

Request bị chặn:
  guard refuses/throws → nextCall = 0

Request có tool:
  guard outside loop → guard check = 1
  downstream model calls có thể > 1
```

Đừng dựa vào text model trả về để kết luận chain đã chạy đúng; dùng spy/test double và kiểm tra request, context, số lần gọi và loại message. Với `.stream()`, dùng `StepVerifier` để kiểm tra tín hiệu terminal và cancellation.

## 18. Bài thực hành: quyết định trước, chỉ viết một Advisor có chủ đích

**Bối cảnh:** một ứng dụng Spring Boot trợ giảng Java có bốn yêu cầu:

- Nhớ cuộc trò chuyện và tiếp tục sau restart.
- Tra cứu tài liệu hướng dẫn của đúng tenant.
- Chặn request dùng conversation không thuộc người dùng.
- Theo dõi thời gian xử lý mà không log plaintext.

### Phần A — Giải bằng cấu hình sẵn

1. Tạo `ChatClient` dùng `SessionAdvisors` và `SessionService` (Spring AI 2.1); cấp session ID ở mỗi request.
2. Dùng `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor` với `VectorStore` tài liệu RAG; truyền filter đã được server tạo từ ACL/tenant.
3. Dùng Observability/Micrometer để đo latency chung, thay vì tự viết logger cho mọi lần gọi.
4. Xác minh chat mới không đọc history session cũ, nhưng RAG vẫn có quyền tra tài liệu tenant theo chính sách.

### Phần B — Giải đúng phần việc cần custom

1. Xác định requirement không nằm trong builder: tất cả flow phải từ chối conversation đã đóng hoặc thuộc user khác **trước khi memory Advisor đọc history**.
2. Trước tiên viết `ConversationAccessService.requireActiveOwned` trong service layer và kiểm thử ACL.
3. Nếu cần lớp kiểm tra chung thêm tại ChatClient, tạo `ConversationScopeAdvisor implements BaseAdvisor` như ví dụ; đặt order trước memory.
4. Cấp `trustedUserId` từ backend đã xác thực, **không** từ user prompt hoặc header tùy ý.
5. Dùng một client không đăng ký ScopeAdvisor để thấy nguy cơ cấu hình bị bỏ qua; đánh giá có cần rule bắt buộc ở tầng service/repository không.
6. Thử `.call()` và `.stream()`; xác nhận request không được phép không gọi model.
7. Thử tool gọi API khác; ACL ở tool/service vẫn phải chặn dù memory Advisor đã xác nhận conversation.

### Phần C — Thử độ bền

1. Gửi hai request song song với ID khác nhau; không được lẫn user.
2. Retry một request đã hoàn tất; ngăn side effect nghiệp vụ lặp.
3. Gửi một request chứa kết quả tool dài rồi thay đổi `topK`; đo token và so với context budget.
4. Với stream bị cancel, không tự đánh dấu phản hồi đã lưu hoặc đã delivered.
5. Đọc lại `SessionService` hoặc `ChatMemoryRepository` theo đúng version để kiểm tra history; không chỉ nhìn text UI.
6. Thử đổi order của custom Advisor (trong môi trường test) sang bên trong tool loop; ghi nhận số lần callback khác và giải thích side effect.

### Bảng quyết định cuối bài

| Nhu cầu | Lựa chọn đầu tiên | Có cần custom Advisor? |
| --- | --- | --- |
| Lưu history theo ID | Session Memory/Chat Memory Advisor có sẵn. | **Không**, trừ yêu cầu rất đặc thù. |
| Giữ 10 lượt gần nhất | Window/compaction đã có. | **Không**. |
| TopK RAG thay theo request | `SearchRequest`/`FILTER_EXPRESSION` với ACL. | **Không**. |
| Tool tra đơn hàng | `@Tool` + service ACL. | **Không** cho phần thao tác nghiệp vụ. |
| Chặn conversation đã đóng trước memory | Auth service, có thể thêm `BaseAdvisor` chung. | **Có thể**, nếu cần enforce chung tại chain. |
| Kiểm soát từng chunk streaming | `StreamAdvisor` nếu observability sẵn chưa đủ. | **Có thể**. |
| Retry/short-circuit theo chính sách riêng | `CallAdvisor/StreamAdvisor` đúng contract. | **Có**, khi các thành phần sẵn không đáp ứng. |
| Xóa dữ liệu across memory/RAG/backups | Workflow erasure ở service/data layer. | **Không** nên chỉ dựa vào Advisor. |

**Tiêu chí đạt:** người học có thể giải thích vì sao mỗi yêu cầu được đặt vào builder, service/tool hoặc custom Advisor; trình bày interface thích hợp, order, test và rủi ro; đồng thời chứng minh custom code **không làm yếu đi** bảo mật và tính nhất quán của memory/RAG.

## 19. Những lỗi thường gặp khi tùy biến Advisor

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Tự viết Advisor để đổi `maxMessages` | Chưa tìm builder của `MessageWindowChatMemory`. | Dùng builder/window hoặc Session compaction. |
| Advisor RAG mới tự nối text tài liệu vào SYSTEM | Không tận dụng `QuestionAnswerAdvisor`/RAG components. | Dùng retriever/augmenter có filter quyền, coi tài liệu là data. |
| `.call()` chạy nhưng `.stream()` không có logic | Chỉ implement `CallAdvisor`. | Dùng `BaseAdvisor` hoặc implement `StreamAdvisor` riêng. |
| Response streaming không được sửa/ghi nhận như mong đợi | `BaseAdvisor.after` chỉ chạy ở finish chunk. | Dùng `StreamAdvisor` cho xử lý từng chunk. |
| Gửi email hai lần | Advisor nằm trong recursive tool loop hoặc client retry. | Đưa side effect vào tool/service với idempotency bền vững. |
| Lẫn trạng thái tenant giữa hai user | Lưu `tenantId` trong field mutable của Advisor singleton. | Dùng context theo request và enforce ACL ở DB/tool. |
| Xử lý sau model không chạy khi cancel | Giả định mọi stream đều hoàn tất. | Kiểm tra `ON_ERROR`/`CANCEL` và thiết kế rollback/partial riêng. |
| Custom Advisor không được gọi | Không đăng ký trong `defaultAdvisors` hoặc `.advisors`, dùng client khác. | Kiểm tra builder, bean wiring và chain. |
| Hành vi thứ tự ngẫu nhiên | Hai Advisor có cùng `getOrder()`. | Đặt thứ tự tường minh, test request/response. |
| Truy xuất chéo tenant | Filter runtime RAG ghi đè điều kiện bảo mật. | Sinh filter ACL server-side và bắt buộc tại retrieval. |
| Memory bị ghi trùng | Custom Advisor tự `add` cùng lượt memory Advisor. | Một owner ghi, idempotency và integration test. |
| Structured output nhận “từ chối” rồi parse lỗi | Advisor trả text bình thường thay vì refusal. | Dùng `GuardrailRefusal` và kiểm tra `entity/responseEntity`. |
| Token/latency tăng | Ghép nhiều Advisor cùng truy xuất dữ liệu hoặc gọi model phụ. | Đo cost; loại pipeline trùng và đặt ngân sách. |
| Cần lưu công cụ nhưng Chat Memory cũ không hỗ trợ | Tùy biến order mà repository không serialize tool message. | Xem Session Memory 2.1 với event log. |

## 20. Câu hỏi tự kiểm tra

1. Một yêu cầu chỉ đổi `topK` RAG có cần tự viết `CallAdvisor` không? Vì sao?
2. Sự khác biệt quan trọng nhất giữa `BaseAdvisor` và `CallAdvisor` là gì?
3. Khi nào nên dùng `StreamAdvisor` thay vì `BaseAdvisor`?
4. Tại sao `getOrder()` nhỏ hơn sẽ chạy sớm hơn ở request nhưng muộn hơn ở response?
5. Vì sao đặt Advisor bên trong `ToolCallingAdvisor` có thể làm side effect lặp?
6. Có thể dùng `Advisor context` làm database đánh dấu requestId đã xử lý chưa? Vì sao?
7. Vì sao `ConversationScopeAdvisor` không nên là lớp ACL duy nhất của hệ thống?
8. Khi RAG cần filter theo tenant, tại sao dùng `QuestionAnswerAdvisor.FILTER_EXPRESSION` không đồng nghĩa đã an toàn?
9. Khi nào một yêu cầu nên được triển khai thành `@Tool` thay vì Advisor?
10. Vì sao tự ghi thêm `UserMessage` trong custom Advisor có thể gây duplication?
11. Vì sao một phép đo latency bằng `BaseAdvisor.after` không đủ đếm cancellation?
12. Khi đưa dữ liệu semantic memory vào prompt, đâu là ranh giới tin cậy của nội dung user-sourced?
13. Từ Spring AI 2.1, lựa chọn ưu tiên để quản lý lượt hội thoại dài và tool events là gì?
14. Những phép test nào phải vượt qua trước khi triển khai Advisor riêng ở production?
15. Nếu có cách cấu hình sẵn đáp ứng đủ hành vi, bạn cần bằng chứng gì để vẫn chọn viết custom Advisor?

## Tài liệu tham khảo

- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `Advisor`, `BaseAdvisor`, `CallAdvisor`, `StreamAdvisor`, order, context và các Advisor có sẵn.
- [Spring AI — Writing an Advisor, 2.1-SNAPSHOT](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): cách chọn interface, examples `before/after`, request context, repeatability, stream scheduler và guardrail refusal; đây là nhánh tài liệu tiếp tục phát triển, cần đối chiếu bản 2.1.0 thực tế.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `defaultAdvisors`, `advisors` theo request, `ChatClient.Builder` và streaming.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`, conversation ID, deprecation.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, hai vị trí trong/ngoài tool loop, filter và compaction.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, repository, compaction.
- [Spring AI 2.1 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, modular RAG và per-request filters.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, vòng gọi công cụ và thứ tự Advisor.
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): chuyển Chat Memory sang Session Memory, tool loop và semantics guardrail refusal.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Flux`, streaming, cancellation và threading.

