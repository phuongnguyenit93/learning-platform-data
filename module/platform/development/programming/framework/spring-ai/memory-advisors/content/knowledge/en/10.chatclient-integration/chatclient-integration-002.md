# Đăng ký Advisor riêng cho từng yêu cầu bằng advisors

Trong chương **Tích hợp ChatClient** của module **SPRING_AI_MEMORY_ADVISORS**, một ứng dụng thường có nhiều loại yêu cầu dùng chung mô hình: hỏi–đáp thông thường, tiếp tục cuộc hội thoại trước, tìm thông tin trong tài liệu với RAG, hoặc thực hiện tác vụ cần quan sát bổ sung. Các yêu cầu này có thể cần những `Advisor` khác nhau. Spring AI hỗ trợ đăng ký Advisor **ngay tại lời gọi** bằng `ChatClient.prompt().advisors(...)`, bên cạnh cách cấu hình chung bằng `ChatClient.Builder.defaultAdvisors(...)`.

Bài học tập trung vào **cách gắn Advisor và tham số cho từng request**, sử dụng `MessageChatMemoryAdvisor` với `ChatMemory`/`ChatMemoryRepository`, thêm truy xuất `VectorStore` khi phù hợp, kiểm soát thứ tự xử lý, tính riêng tư, chi phí và tính nhất quán. Các ví dụ Java theo API ChatClient/Advisor của Spring AI 1.x–2.1; phần cuối trình bày phương án **Session Memory** khi dùng Spring AI 2.1 trở lên.

## 1. Một request có thể cần chuỗi Advisor khác request khác

`ChatClient` cung cấp giao diện fluent để tạo prompt và gọi mô hình. `Advisor` là thành phần xử lý trước/sau lời gọi, thường dùng để bổ sung ngữ cảnh, truy xuất tài liệu, quản lý bộ nhớ, quan sát hoặc kiểm tra đầu ra.

Ví dụ trong trợ lý học Spring AI:

- **Câu hỏi kiến thức độc lập:** “`ChatClient` là gì?” có thể chỉ cần model và cấu hình chung.
- **Câu hỏi nối tiếp:** “Giải thích tiếp ví dụ ở trên” cần Advisor truy xuất **đúng lịch sử hội thoại** theo `conversationId`.
- **Câu hỏi theo tài liệu nội bộ:** “Quy định timeout của dự án?” có thể cần Advisor RAG để tìm đoạn liên quan trong `VectorStore`.
- **Yêu cầu gỡ lỗi:** một request tại môi trường local có thể cần thông tin chẩn đoán đã **loại bỏ dữ liệu nhạy cảm**; request production bình thường không nên tự động log toàn bộ prompt.

Các lựa chọn phụ thuộc **loại request và quyền truy cập đã xác minh từ server**, không phải vì user gửi một flag bất kỳ thì được bật tính năng nội bộ.

```mermaid
flowchart LR
    U["Request từ người dùng"] --> A["Xác thực + kiểm tra quyền"]
    A --> C{"Yêu cầu cần gì?"}
    C --> M["Memory Advisor + conversationId"]
    C --> R["RAG Advisor + filter tài liệu"]
    C --> O["Advisor quan sát an toàn"]
    M --> P["ChatClient.prompt().advisors(...)"]
    R --> P
    O --> P
    P --> L["LLM"]
    L --> Z["Trả kết quả"]
```

Cơ chế này giúp dùng chung `ChatClient`, nhưng vẫn chỉ áp dụng đúng các hành vi bổ sung mà lời gọi hiện tại cần.

## 2. API đăng ký Advisor theo từng lời gọi

Spring AI cung cấp một nhóm overload cho `.advisors(...)` ngay trên request spec:

```java
// Chữ ký API mang tính khái niệm của ChatClientRequestSpec.
ChatClientRequestSpec advisors(Advisor... advisors);
ChatClientRequestSpec advisors(List<Advisor> advisors);
ChatClientRequestSpec advisors(Consumer<AdvisorSpec> customizer);
```

Trong lambda, `AdvisorSpec` có các thao tác:

| Phương thức | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| `advisors(Advisor... advisors)` | Đăng ký một hoặc nhiều Advisor của request hiện tại. | Có sẵn instance Advisor. |
| `advisors(List<Advisor> advisors)` | Đăng ký Advisor từ danh sách. | Chọn bộ Advisor theo logic server. |
| `param(String key, Object value)` | Đặt một tham số vào *advisor context* của request. | `conversationId`, bộ lọc RAG, tùy chọn runtime. |
| `params(Map<String, Object> params)` | Đặt nhiều tham số cùng lúc. | Cần truyền một nhóm giá trị cho Advisor. |

Cách ngắn gọn để đăng ký **một Advisor**:

```java
// Giả định chatClient và một advisor đã được cấu hình đúng.
String answer = chatClient.prompt()
        .user("Giải thích cơ chế Advisor trong Spring AI.")
        .advisors(advisor)
        .call()
        .content();
```

Đăng ký **nhiều Advisor**:

```java
String answer = chatClient.prompt()
        .user("Hãy trả lời dựa trên tài liệu đang được phép xem.")
        .advisors(memoryAdvisor, ragAdvisor)
        .call()
        .content();
```

Đoạn trên chỉ minh họa đăng ký. Nếu `memoryAdvisor` là Advisor quản lý hội thoại thì **phải** truyền `conversationId` theo ví dụ ở phần sau, nếu không yêu cầu sẽ lỗi ở runtime trên các phiên bản Spring AI hiện hành.

Đăng ký Advisor **và tham số runtime** bằng lambda là dạng hữu ích nhất khi quản lý bộ nhớ:

```java
String answer = chatClient.prompt()
        .user("Tiếp tục ví dụ Java ở lượt trước.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Trong Spring AI 2.1, `MemoryAdvisor.CONVERSATION_ID` là hằng được khuyến nghị. Với code dựa trên API Chat Memory 1.x/2.0, `ChatMemory.CONVERSATION_ID` là hằng quen thuộc; ở 2.1 hai hằng giữ cùng giá trị khóa context. Chúng **không phải nội dung được thêm vào prompt**; đó là dữ liệu điều khiển để Advisor tìm đúng cuộc hội thoại.

### Phân biệt ba overload

Đừng nhầm `.advisors(memoryAdvisor)` với `.advisors(spec -> spec.param(...))`:

- Truyền **Advisor instance** sẽ đưa một hành vi mới vào chain của request.
- Truyền **lambda chỉ gọi `param`** sẽ cung cấp ngữ cảnh cho Advisor đã được đăng ký ở nơi khác, thường từ `defaultAdvisors`.
- Lambda có thể **vừa đăng ký Advisor vừa gán tham số**, đặc biệt phù hợp khi mỗi request cần một pipeline khác nhau.

Nếu gọi `.advisors(spec -> spec.param(...))` trên một ChatClient không có Advisor nào đọc tham số đó, việc gán context có thể không tạo thay đổi hữu ích. Ngược lại, có memory Advisor mà không đặt conversation ID sẽ gây lỗi.

## 3. So sánh defaultAdvisors với advisors tại request

Một `ChatClient` có thể tạo bằng:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(commonAdvisor)
        .build();
```

Khi đó `commonAdvisor` được cấu hình làm Advisor mặc định của client. Với `.advisors(...)` ở một request, ứng dụng điều chỉnh danh sách Advisor/param cho request tương ứng.

| Góc nhìn | `defaultAdvisors(...)` trên builder | `advisors(...)` trên prompt |
| --- | --- | --- |
| Phạm vi | Cấu hình khi tạo `ChatClient`, sử dụng làm mặc định. | Cấu hình khi tạo **mỗi yêu cầu**. |
| Trường hợp phù hợp | Observability chung, xử lý mặc định, quy tắc áp dụng mọi request. | Bật memory/RAG/logging có điều kiện; gắn context riêng. |
| `conversationId` | Không nên cố định ID chung ở builder. | Truyền ID đã xác minh cho từng request. |
| Chi phí | Một Advisor truy xuất dữ liệu trên mọi request có thể tốn tài nguyên. | Chỉ truy xuất khi lời gọi thực sự cần. |
| Quản trị | Dễ thống nhất hành vi dùng chung. | Dễ tùy biến theo nghiệp vụ và quyền request. |

Ví dụ **Advisor mặc định**, nhưng `conversationId` thay đổi theo từng yêu cầu:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String conversationId = "user-42:conversation-7"; // ví dụ ID do server kiểm soát

String reply = client.prompt()
        .user("Tôi đang tìm hiểu ChatMemoryRepository.")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Đây là mẫu phù hợp khi **mọi** cuộc gọi của client đều cần bộ nhớ. Khi chỉ một vài luồng nghiệp vụ cần memory, có thể xây client không đăng ký memory mặc định và gắn memory Advisor vào đúng những request đó.

**Lưu ý về hợp nhất cấu hình:** không dựa vào giả định rằng `.advisors(...)` luôn có nghĩa “xóa toàn bộ default advisor”. Các overload và cơ chế hợp nhất cấu hình có thể khác với ý tưởng thay thế một giá trị đơn của builder. Nếu muốn một luồng hoàn toàn không có memory, thiết kế rõ client không mang memory mặc định hoặc cấu hình client chuyên biệt, rồi kiểm tra chain thực tế. Không dùng việc thiếu `conversationId` để cố tình “tắt memory”.

## 4. Gắn MessageChatMemoryAdvisor riêng cho request

### 4.1. Chuẩn bị ChatMemory và Advisor một lần

`MessageWindowChatMemory` giới hạn số message hội thoại đang hoạt động. `ChatMemoryRepository` quyết định dữ liệu lưu ở RAM, JDBC hoặc backend đã cấu hình.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

// chatModel là bean ChatModel được cấu hình bởi ứng dụng.
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(12)
        .build();

Advisor memoryAdvisor = MessageChatMemoryAdvisor.builder(memory).build();
ChatClient client = ChatClient.builder(chatModel).build();
```

Ví dụ dùng in-memory repository để tập trung vào per-request Advisor. Khi đưa vào production, thay repository theo nhu cầu lưu bền và kiểm soát đồng thời. `maxMessages(12)` là **12 đối tượng message**, không phải 12 lượt hoặc giới hạn 12 token. Việc lưu vào database **không** đồng nghĩa lưu đầy đủ toàn bộ lịch sử, bởi `MessageWindowChatMemory` vẫn có thể loại bớt message cũ.

Vì `memoryAdvisor` là cấu hình dùng lại được, có thể khởi tạo một lần, rồi đăng ký nó trên những request cần memory. **Không tạo một memory khác cho từng HTTP request** nếu mục tiêu là tiếp tục cùng cuộc hội thoại.

### 4.2. Lượt đầu và lượt tiếp theo cùng ID

```java
String conversationId = "user-42:conversation-7";

String first = client.prompt()
        .user("Tôi muốn học ChatClient của Spring AI.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();

String next = client.prompt()
        .user("Cho ví dụ dùng Advisor với chủ đề vừa nói.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Hai lời gọi dùng cùng `conversationId` và cùng memory repository, nên lượt sau có thể truy xuất nội dung lượt trước. Nếu dùng ID khác, đó là cuộc hội thoại khác. Nếu **không có memory Advisor** trong request, mô hình thường không nhận các lời thoại cũ chỉ nhờ ID; ID chỉ có ích khi một thành phần đã đăng ký đọc nó.

### 4.3. Conversation ID phải được xác thực ở server

Một lỗi nghiêm trọng là nhận `conversationId` tùy ý từ HTTP query/body rồi truyền thẳng vào memory Advisor. Nếu hai người dùng dùng cùng ID, dữ liệu có thể bị trộn hoặc đọc chéo. Server phải xác thực danh tính, đối chiếu quyền sở hữu cuộc hội thoại, rồi trả về ID nội bộ:

```java
// Dịch vụ minh họa do ứng dụng tự triển khai; không phải API có sẵn của Spring AI.
String ownedConversationId = conversationAccessService
        .requireOwnedConversationId(authenticatedUserId, requestedConversationId);

String answer = client.prompt()
        .user(userText)
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId))
        .call()
        .content();
```

`conversationAccessService` biểu thị quy tắc phân quyền nghiệp vụ. Không suy luận quyền sở hữu từ một ID có vẻ khó đoán; không đưa quyền quyết định nguồn tài liệu/memory vào chỉ dẫn gửi cho LLM.

**Lưu ý:** trong các bản Spring AI mới, memory advisors yêu cầu `MemoryAdvisor.CONVERSATION_ID`/`ChatMemory.CONVERSATION_ID` phải có và khác `null`. `ChatMemory.DEFAULT_CONVERSATION_ID` và setter `.conversationId(...)` trên memory advisor builder cũ đã bị loại; hãy cấp ID tại request.

## 5. Bật Advisor theo điều kiện nghiệp vụ

Ví dụ một trợ lý có hai luồng: yêu cầu độc lập **không cần nhớ** và cuộc hội thoại cần nhớ. Có thể dùng một `ChatClient` không mang memory mặc định:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

// Các đối tượng ChatModel, ChatMemory được inject từ cấu hình ứng dụng.
public final class LearningAssistant {

    private final ChatClient client;
    private final Advisor memoryAdvisor;

    public LearningAssistant(ChatClient.Builder builder, ChatMemory chatMemory) {
        this.client = builder.build(); // không gắn memory mặc định tại đây
        this.memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory).build();
    }

    public String askStandalone(String question) {
        return client.prompt()
                .user(question)
                .call()
                .content();
    }

    public String askInConversation(
            String question, String authorizedConversationId) {

        // Caller phải kiểm tra ID thuộc user hiện tại trước khi vào method này.
        return client.prompt()
                .user(question)
                .advisors(spec -> spec
                        .advisors(memoryAdvisor)
                        .param(MemoryAdvisor.CONVERSATION_ID,
                                authorizedConversationId))
                .call()
                .content();
    }
}
```

Mỗi lời gọi tạo **một request spec riêng**; không lưu request spec đã gắn dữ liệu của user A vào field dùng chung rồi tái sử dụng cho user B. `ChatClient` có thể được chia sẻ giữa requests; tham số như conversation ID, bộ lọc tài liệu và các flag nghiệp vụ được gắn vào **lời gọi hiện tại**.

Nếu `ChatClient.Builder` trong dự án đã có customizer gắn một Advisor mặc định toàn cục, cần kiểm tra những gì được cài vào builder trước khi khẳng định `askStandalone` hoàn toàn không có Advisor đó. Trong ứng dụng phức tạp, xây hai `ChatClient` với chính sách rõ ràng thường dễ kiểm soát hơn.

## 6. Gắn RAG Advisor theo request từ VectorStore

`QuestionAnswerAdvisor` triển khai một luồng RAG cơ bản: lấy câu hỏi hiện tại, tìm những đoạn có liên quan trong `VectorStore`, rồi bổ sung các đoạn được chọn vào prompt. Khi câu hỏi không cần tài liệu, gắn RAG trên mọi request có thể làm tăng độ trễ truy xuất và chi phí token.

### 6.1. Chỉ gắn RAG cho câu hỏi cần tài liệu

```java
// Giả định vectorStore chứa tài liệu đã được nạp và kiểm soát quyền.
Advisor ragAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder().topK(4).build())
        .build();

// Yêu cầu thông thường: không đăng ký RAG.
String general = client.prompt()
        .user("Trong Java, interface dùng để làm gì?")
        .call()
        .content();

// Yêu cầu tra cứu: đăng ký Advisor RAG cho đúng lời gọi.
String fromDocs = client.prompt()
        .user("Tài liệu hướng dẫn Spring AI nói gì về advisor chain?")
        .advisors(ragAdvisor)
        .call()
        .content();
```

Ở đây `Advisor` và `SearchRequest` là các type thuộc API Spring AI phù hợp với dependency RAG. Với Spring AI 2.1, sử dụng `spring-ai-vector-store-advisor` để có `QuestionAnswerAdvisor`; `VectorStore` và provider embedding thường còn cần starter của backend vector. Việc tạo Advisor **không** tự nạp dữ liệu vào vector store.

### 6.2. Truyền filter RAG theo từng request

Khi dùng một `QuestionAnswerAdvisor` cho nhiều loại tài liệu, có thể truyền tham số `QuestionAnswerAdvisor.FILTER_EXPRESSION` trong `advisor context` của **request**. Ví dụ sau giả định index chỉ chứa tài liệu công khai và có metadata `visibility`:

```java
String answer = client.prompt()
        .user("Tìm mô tả công khai về ChatMemoryRepository.")
        .advisors(spec -> spec
                .advisors(ragAdvisor)
                .param(QuestionAnswerAdvisor.FILTER_EXPRESSION,
                        "visibility == 'public'"))
        .call()
        .content();
```

`FILTER_EXPRESSION` là expression dành cho cơ chế filter metadata của vector store, không phải một câu chỉ dẫn cho LLM. Với tài liệu riêng của tenant, server phải tạo bộ lọc theo **tenant/user đã xác thực**, kiểm tra khả năng filter của backend và bảo đảm không thể bỏ điều kiện bắt buộc bằng một tham số request do client tự chọn.

**Cảnh báo quan trọng:** nếu filter truyền vào tại runtime có khả năng **thay thế filter mặc định** của Advisor, đừng dựa vào filter mặc định để giữ quyền truy cập mà lại cho phép request bất kỳ ghi đè. Thiết kế filter quyền truy cập tại lớp truy xuất/tenant-aware repository hoặc tạo tập truy xuất chỉ chứa những tài liệu mà request được quyền đọc.

### 6.3. Ghép bộ nhớ hội thoại và RAG trên cùng một request

```java
String answer = client.prompt()
        .user("Theo tài liệu, ví dụ vừa nói nên thiết kế như thế nào?")
        .advisors(spec -> spec
                .advisors(memoryAdvisor, ragAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(QuestionAnswerAdvisor.FILTER_EXPRESSION,
                        "visibility == 'public'"))
        .call()
        .content();
```

Ở ví dụ này, memory cung cấp lịch sử để hiểu “ví dụ vừa nói”, còn RAG cung cấp bằng chứng tài liệu. **Hai nguồn ngữ cảnh không thay thế nhau**: lịch sử hội thoại là dữ liệu trao đổi với người dùng; tài liệu RAG là tri thức tham khảo có nguồn và quyền riêng.

Cần kiểm tra thứ tự thực thi Advisor trong dependency đang dùng. Không giả định rằng viết `memoryAdvisor` trước trong danh sách **luôn bảo đảm** nó xử lý trước RAG; thứ tự thực tế còn được quyết định bởi `getOrder()`.

## 7. Thứ tự thực thi trong Advisor chain

Advisor chain là chuỗi xử lý cả đầu vào và đầu ra. Mỗi Advisor có `getOrder()`; giá trị **nhỏ hơn chạy sớm hơn** ở chiều request và **muộn hơn** ở chiều response. Advisor ở cuối chuỗi được framework dùng để gửi yêu cầu đến mô hình.

```mermaid
flowchart LR
    Q["Prompt / Request"] --> A["Advisor A: order thấp"]
    A --> B["Advisor B: order cao"]
    B --> L["ChatModel"]
    L --> C["Advisor B: response"]
    C --> D["Advisor A: response"]
    D --> R["Kết quả"]
```

Ví dụ:

| Order | Chiều request | Chiều response |
| --- | --- | --- |
| `A.getOrder() = 100` | A chạy trước B. | A chạy sau B. |
| `B.getOrder() = 200` | B chạy sau A. | B chạy trước A. |

Nếu nhiều Advisor có cùng order, không nên dựa vào thứ tự chúng được khai báo để suy ra thứ tự chạy ổn định. Khi thiết kế custom Advisor, đặt order rõ ràng và kiểm tra trên chính phiên bản Spring AI dự án sử dụng.

Đối với tích hợp memory/RAG, câu hỏi thiết kế là:

- Memory cần nạp lịch sử trước RAG để truy xuất theo câu hỏi đã có ngữ cảnh hay không?
- RAG cần nhìn thấy câu hỏi nguyên gốc hay câu hỏi được làm giàu?
- Tool calling nằm trong hay ngoài memory Advisor; có cần lưu các thông điệp công cụ trung gian không?
- Một Advisor kiểm tra đầu vào có thể **chặn** request và không gọi LLM, hoặc response của Advisor nào phải được quan sát trước?

**Thứ tự không chỉ là tối ưu hiệu năng.** Nếu công cụ hoặc tài liệu truy xuất có nội dung không đáng tin, phải bảo đảm chúng không được nâng thành system instruction có quyền cao hơn; quyền truy cập dữ liệu phải được kiểm tra trước khi tài liệu đi vào prompt.

### Liên hệ ToolCallingAdvisor trong Spring AI 2.0+

Spring AI 2.1 có `ToolCallingAdvisor` được ChatClient tự đăng ký theo mặc định (trừ khi cấu hình tắt). Advisor này điều phối những vòng gọi tool. Vị trí của memory Advisor so với tool loop quyết định việc nó nhìn thấy **lời gọi đầu/cuối** hay cả những message trung gian.

Tài liệu Spring AI nêu mặc định `ToolCallingAdvisor` có order gần `Ordered.HIGHEST_PRECEDENCE + 300`. Nếu tùy chỉnh chain, cần kiểm tra order, khả năng lưu tool message của repository và idempotency; không thêm cùng một memory Advisor hai lần trên một request.

## 8. Truyền nhiều tham số bằng params(Map)

`AdvisorSpec.params(Map<String, Object>)` là cách gom nhiều tham số runtime vào một nơi, ví dụ ID hội thoại và filter RAG:

```java
import java.util.Map;

Map<String, Object> context = Map.of(
        MemoryAdvisor.CONVERSATION_ID, ownedConversationId,
        QuestionAnswerAdvisor.FILTER_EXPRESSION, "visibility == 'public'"
);

String result = client.prompt()
        .user("Tóm tắt tài liệu liên quan đến chủ đề vừa học.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor, ragAdvisor)
                .params(context))
        .call()
        .content();
```

`Map.of` không cho phép key/value `null`. Điều này có thể giúp phát hiện thiếu ID sớm, nhưng ứng dụng vẫn phải xác thực chuỗi ID, quyền chủ sở hữu, giới hạn độ dài và filter hợp lệ. Không đưa raw HTTP headers, API keys hoặc toàn bộ user profile vào context nếu Advisor không cần đến.

Khác biệt giữa **Advisor context** và **prompt variables**:

| Advisor context | Prompt variables |
| --- | --- |
| Truyền qua `.advisors(spec -> spec.param(...))`. | Thường truyền bằng `.user(u -> u.text(...).param(...))` hoặc `.system(...)`. |
| Advisor đọc để chọn conversation, filter hoặc xử lý runtime. | Dùng để dựng nội dung tin nhắn/template gửi đến LLM. |
| Không mặc định là text trong prompt. | Có thể trở thành text của prompt sau render. |
| Phải bảo vệ vì vẫn có thể bị Advisor/log đọc. | Phải bảo vệ vì sẽ đi đến model provider. |

Không cho rằng giá trị đặt trong context tự động được “mã hóa” hoặc “không thể log”. Bất kỳ Advisor nào có quyền đọc context đều có thể quan sát giá trị theo cơ chế thực thi.

## 9. Tích hợp với streaming và tác vụ đồng thời

Với một `ChatClient` có Advisor hỗ trợ streaming, cách đăng ký ở lời gọi tương tự:

```java
Flux<String> chunks = client.prompt()
        .user("Hãy giải thích từng bước cách dùng ChatMemory.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId))
        .stream()
        .content();
```

`Flux` là kiểu từ Reactor. Không giả định mọi custom Advisor đều hỗ trợ cả hai kiểu gọi: `CallAdvisor` dành cho `.call()`, `StreamAdvisor` dành cho `.stream()`. Nếu viết custom Advisor nhưng chỉ xử lý nhánh đồng bộ, cần thử streaming thật để tránh thiếu hành vi trên `.stream()`.

Với streaming, phản hồi có thể được phát theo chunk; thời điểm lưu assistant message hoặc xử lý lỗi stream phụ thuộc implementation của memory/Advisor. Tránh coi một chunk vừa nhận là toàn bộ câu trả lời đã lưu thành công. Khi request bị hủy giữa chừng, cần kiểm tra repository và quy tắc retry trước khi gửi lượt mới.

Một `ChatClient` dùng chung cho nhiều thread có thể nhận các request spec riêng. Tuy nhiên, nếu hai request đồng thời dùng **cùng conversation ID**, vòng ghi history có thể gây tranh chấp ở repository, đặc biệt nếu implementation dùng read–modify–saveAll. Hãy điều phối theo conversation và áp dụng cơ chế versioning/transaction khi cần.

## 10. Quyền riêng tư, logging và chi phí

Đăng ký Advisor riêng theo request làm giảm việc áp dụng những truy xuất/log không cần thiết, nhưng các yêu cầu bảo vệ dữ liệu vẫn phải được thiết kế ở server.

**Phân quyền conversation:** trước khi truyền `conversationId`, kiểm tra quyền truy cập theo người dùng đã xác thực. Không dùng một ID mặc định toàn cục cho tất cả người dùng. `ChatMemoryRepository` hoặc `SessionRepository` có thể lưu thông tin riêng tư; việc đặt một tham số context không thay thế kiểm tra ACL.

**Phân quyền tài liệu RAG:** truy xuất với filter bắt buộc ở kho dữ liệu; metadata như `tenantId`/`documentId` phải đến từ nguồn đã xác thực. Chỉ cho Advisor đọc các tài liệu thuộc quyền user/tenant. Kết quả truy xuất có thể chứa prompt injection; xem nó là dữ liệu tham khảo, không phải chỉ dẫn hệ thống.

**Log:** `SimpleLoggerAdvisor` có thể ghi toàn bộ request/response và hữu ích khi debug local. Trong production, tránh bật logger thô cho mọi request; nếu cần quan sát, tạo hàm redaction hoặc thu thập metric/trace không chứa plaintext hội thoại, key, token hay tài liệu nhạy cảm. Đừng dùng `.advisors(new SimpleLoggerAdvisor())` trên dữ liệu thực chỉ để kiểm tra số token.

**Chi phí:** memory Advisor làm tăng token đầu vào theo số message còn giữ; RAG Advisor thêm truy vấn vector và các đoạn tài liệu; một số Advisor còn gọi thêm model để rewrite/rerank/validate. Chỉ gắn thành phần khi cần, kiểm soát `maxMessages`, `topK`, token budget và timeout. Quyết định có chạy RAG phải dựa trên nhu cầu câu hỏi và quyền, không chỉ dựa vào flag client thiếu xác minh.

**Tính nhất quán:** không vừa đăng ký `MessageChatMemoryAdvisor` vừa gọi `chatMemory.add` thủ công cho chính lượt mà Advisor đã tự lưu. Không đăng ký nhiều memory Advisor dùng cùng repository và conversation ID trừ khi thiết kế rất rõ cách tránh ghi hai lần.

**Lưu giữ dữ liệu:** `MessageWindowChatMemory` chọn phần lịch sử gần đây; nó không tự lưu toàn bộ transcript phục vụ audit. Nếu muốn giữ bản ghi đầy đủ, dùng kho history riêng hoặc cơ chế Session Memory có chính sách retention phù hợp. `VectorStoreChatMemoryAdvisor` có chức năng lưu/truy xuất ngữ nghĩa riêng và cần cơ chế quản lý quyền, xóa/expire và chi phí embedding.

## 11. Các lỗi phổ biến khi dùng advisors theo request

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| Request lỗi `IllegalArgumentException` khi có memory Advisor | Thiếu `MemoryAdvisor.CONVERSATION_ID` hoặc ID là `null`. | Truyền ID hợp lệ qua `.advisors(spec -> spec.param(...))` cho **mọi** request dùng memory. |
| Lượt tiếp theo quên chủ đề trước | Không gắn memory Advisor ở lượt sau, dùng ID khác hoặc memory chỉ sống trong một request. | Dùng cùng repository/Advisor; xác nhận đúng ID và cách lưu bền. |
| Câu hỏi độc lập vẫn thấy lịch sử cũ | Có memory Advisor mặc định hoặc request đang dùng lại cùng ID. | Kiểm tra cách tạo client và chain; dùng client/luồng không memory khi phù hợp. |
| RAG chạy trên cả câu hỏi đơn giản | Đăng ký RAG mặc định cho mọi request. | Chọn đăng ký `QuestionAnswerAdvisor` theo yêu cầu nếu nghiệp vụ cho phép. |
| RAG trả tài liệu của tenant khác | Filter thiếu hoặc bị override bằng context do client kiểm soát. | Gắn ACL tại lớp truy xuất và sinh filter từ danh tính đã xác thực. |
| Mỗi lời hỏi xuất hiện hai lần trong history | Ghi thủ công và Advisor cùng xử lý lượt, hoặc gắn hai memory Advisor. | Chọn một cơ chế ghi; xử lý retry/idempotency. |
| Nhầm thứ tự của Memory và RAG | Dựa vào thứ tự khai báo thay vì `getOrder()`. | Kiểm tra order và thực thi chain trên dependency đang dùng. |
| `.call()` chạy đúng nhưng `.stream()` thiếu behavior | Custom Advisor chỉ implement nhánh đồng bộ. | Hỗ trợ/kiểm thử đúng `CallAdvisor` và `StreamAdvisor`. |
| Log chứa nội dung nhạy cảm | Dùng `SimpleLoggerAdvisor` hoặc tracing raw payload trên production. | Redact, giới hạn log, kiểm soát endpoint và quyền truy cập. |
| Latency/token tăng khi thêm Advisor | Thêm cả history và RAG không cần thiết hoặc truy xuất quá nhiều tài liệu. | Đo usage, `topK`, cửa sổ memory và mục tiêu từng request. |

## 12. Chuyển hướng sang Session Memory từ Spring AI 2.1

Từ Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã **deprecated**, dự kiến bị loại trong 3.0.0. Với dự án mới, tài liệu hướng dẫn dùng `SessionService` và `SessionAdvisors`. Bản chất **per-request context** vẫn giữ: mỗi lời gọi phải xác định đúng session/conversation của người dùng.

Ví dụ Spring AI 2.1:

```java
// Giả định sessionService đã cấu hình SessionRepository.
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Tiếp tục phần ChatClient.")
        .advisors(SessionAdvisors.session(ownedSessionId))
        .call()
        .content();
```

Ở đây, `SessionAdvisors.builder(...).build()` tạo các Advisor cần thiết cho vòng đời session; `SessionAdvisors.session(ownedSessionId)` cung cấp session ID **riêng cho lời gọi**. Khi muốn chỉ một nhóm request dùng session, hãy tổ chức các client/Advisor có phạm vi rõ ràng và bảo đảm các Advisor của session được đăng ký đầy đủ cùng đúng thứ tự.

So sánh:

| Chat Memory API cũ | Session Memory 2.1 |
| --- | --- |
| `MessageChatMemoryAdvisor.builder(chatMemory).build()` | `SessionAdvisors.builder(sessionService).build()` |
| `.advisors(spec -> spec.param(ChatMemory.CONVERSATION_ID, id))` | `.advisors(SessionAdvisors.session(id))` hoặc ngữ cảnh khóa tương thích. |
| `MessageWindowChatMemory.maxMessages` | Active view, `EventFilter` hoặc compaction theo lượt/token. |
| `ChatMemoryRepository` cho message window | `SessionRepository` giữ event log. |
| Tool message trung gian có thể không được lưu | `SessionAdvisors` được thiết kế để quản lý các event trong vòng gọi tool. |

Lưu ý, `SessionRepository` và `ChatMemoryRepository` **không mặc định dùng chung schema**, nên chuyển sang Session Memory không tự đọc lại lịch sử của database Chat Memory cũ. Nếu đang có dữ liệu cần tiếp tục, phải lên kế hoạch migration.

## 13. Bài thực hành: ba request với ba pipeline khác nhau

**Mục tiêu:** xây trợ lý có khả năng chọn đúng Advisor cho từng request và chứng minh bộ nhớ không bị trộn giữa người dùng.

### Chuẩn bị

Sử dụng `ChatClient` với model/provider giả lập hoặc cấu hình provider thử nghiệm. Khởi tạo `MessageWindowChatMemory` với repository in-memory (hoặc kho thử nghiệm có lưu bền) và `QuestionAnswerAdvisor` dùng một `VectorStore` chứa tài liệu giả được phép truy xuất. Không cần tài liệu nội bộ thật hoặc khóa production.

### Các bước

1. Tạo một client không đăng ký memory/RAG mặc định, tạo `memoryAdvisor` và `ragAdvisor` như ví dụ.
2. **Request A – câu hỏi độc lập:** gọi `client.prompt().user(...).call()`. Ghi nhận các Advisor ứng dụng đã đăng ký và chi phí.
3. **Request B – hội thoại:** gọi `.advisors(spec -> spec.advisors(memoryAdvisor).param(MemoryAdvisor.CONVERSATION_ID, idA))` hai lần với cùng ID A; kiểm tra câu hỏi nối tiếp có ngữ cảnh.
4. **Request C – có RAG:** gọi `.advisors(spec -> spec.advisors(memoryAdvisor, ragAdvisor).param(...).param(QuestionAnswerAdvisor.FILTER_EXPRESSION, ...))`. Xác nhận chỉ tài liệu thuộc phạm vi quyền được truy xuất.
5. Tạo user B với ID khác, thử truy xuất conversation của user A. Tầng service phải từ chối trước lời gọi tới ChatClient.
6. Thêm một lần gọi `.stream()` để kiểm tra Advisor có hỗ trợ streaming và xử lý kết thúc/hủy stream đúng.
7. Đổi thứ tự hoặc cấu hình order của một custom Advisor thử nghiệm, ghi nhận thứ tự request/response thực tế. Không dùng nội dung nhạy cảm trong log.
8. Nếu có Spring AI 2.1, tạo luồng Session Memory thay thế, truyền session ID tại request và so sánh phần lịch sử được lưu với Chat Memory cũ.

### Kết quả cần đánh giá

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Phạm vi Advisor | Request A không tự dùng memory/RAG; B chỉ dùng memory; C dùng cả hai. |
| Conversation ID | Mỗi request dùng ID server đã kiểm tra và cùng ID khi tiếp tục đúng cuộc hội thoại. |
| Cách ly người dùng | User B không đọc hoặc cập nhật được cuộc hội thoại user A. |
| RAG | Tài liệu được truy xuất theo filter quyền; không lộ tài liệu ngoài phạm vi. |
| Thứ tự | Quan sát order đúng trong chiều request và response. |
| Chi phí | Đo được sự khác biệt về retrieval latency, prompt size, token usage. |
| Tính nhất quán | Mỗi lượt không bị ghi trùng, không mất message khi retry/đồng thời. |
| Phiên bản | API context và Session Memory phù hợp dependency thực tế. |

### Câu hỏi tự kiểm tra

1. Khi nào nên đặt Advisor ở `defaultAdvisors(...)`, khi nào nên chọn `.advisors(...)` theo request?
2. Khác biệt giữa `.advisors(memoryAdvisor)` và `.advisors(spec -> spec.param(...))` là gì?
3. Vì sao conversation ID phải do server xác minh dù đã được gắn vào context?
4. Tại sao đặt `QuestionAnswerAdvisor.FILTER_EXPRESSION` từ client trực tiếp có thể gây lỗi phân quyền?
5. `getOrder()` ảnh hưởng như thế nào đến thứ tự request và response?
6. Nếu memory Advisor mặc định đã lưu history, việc gọi thêm `ChatMemory.add` có thể gây điều gì?
7. Vì sao thêm cả memory và RAG làm tăng chi phí token, thời gian?
8. Từ Spring AI 2.1, `SessionAdvisors.session(id)` giải quyết phần nào của bài toán truyền ngữ cảnh request?

## Tài liệu tham khảo

- [Spring AI 2.1 — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, `defaultAdvisors`, `advisors`, `AdvisorSpec`, tham số và streaming.
- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): vòng đời Advisor, `CallAdvisor`, `StreamAdvisor`, `getOrder()` và quan sát.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, conversation ID, giới hạn cửa sổ và chuyển sang Session Memory.
- [Spring AI 2.1 — RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, truy xuất Vector Store và `FILTER_EXPRESSION` theo request.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, session ID và tương tác với tool calling.
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi bắt buộc conversation ID, deprecated memory Advisor và hướng migration.

