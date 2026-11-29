# Phân biệt tham số ngữ cảnh Advisor với biến mẫu prompt

## 1. Mục tiêu bài học

Trong Spring AI, cả hai đoạn code sau đều có phương thức tên `param`:

~~~java
.user(u -> u.text("Giải thích {topic}").param("topic", "ChatMemory"))
~~~

~~~java
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
~~~

Chúng **không làm cùng một việc**. Đoạn đầu cung cấp giá trị cho **biến mẫu prompt** (prompt template variable) để tạo nội dung gửi tới mô hình. Đoạn sau truyền **tham số ngữ cảnh Advisor** (advisor context parameter) để thành phần trong chuỗi Advisor biết phải xử lý yêu cầu như thế nào, chẳng hạn truy xuất bộ nhớ của cuộc trò chuyện nào.

Nhầm hai cơ chế này có thể khiến mô hình không nhận được thông tin mong muốn, Advisor không tìm thấy conversation ID, truy vấn Vector Store thiếu bộ lọc hoặc rò rỉ dữ liệu giữa các cuộc trò chuyện.

Bài thuộc chương **Chuỗi Advisor** của module **SPRING_AI_MEMORY_ADVISORS**, trong đó ứng dụng sử dụng `ChatMemory`, `ChatMemoryRepository` và Advisor gắn với `ChatClient` để duy trì ngữ cảnh. Sau bài học, bạn có thể:

- Phân biệt dữ liệu được **render vào user/system prompt** với dữ liệu được **truyền cho Advisor xử lý**.
- Dùng chính xác `.user(... .param(...))`, `.system(... .param(...))` và `.advisors(a -> a.param(...))`.
- Cấu hình `ChatMemory.CONVERSATION_ID` trong request dùng `MessageChatMemoryAdvisor`.
- Hiểu cách nhiều Advisor chia sẻ ngữ cảnh, thứ tự thực thi và mối quan hệ với RAG/Vector Store.
- Phát hiện lỗi thường gặp về key, scope, quyền riêng tư và chi phí khi đưa dữ liệu vào prompt.

> **Lưu ý phiên bản:** Các ví dụ chính sử dụng `ChatClient`, `MessageChatMemoryAdvisor` và `ChatMemory` trong **Spring AI 1.1.x / nhánh API chat memory truyền thống**. Trên Spring AI **2.1.0**, `ChatMemory` và `MessageChatMemoryAdvisor` đã được đánh dấu deprecated, hướng thay thế là **Session Memory**. Cơ chế truyền tham số cho Advisor vẫn có ý nghĩa; với Session Memory dùng `MemoryAdvisor.CONVERSATION_ID` hoặc helper `SessionAdvisors.session(id)` theo tài liệu tương ứng.

## 2. Hai "không gian dữ liệu" trong ChatClient

Khi xây dựng một lần gọi ChatClient, có thể hình dung hai đường riêng biệt:

~~~mermaid
flowchart TD
    APP["Ứng dụng Spring Boot"] --> TM["Biến mẫu prompt<br/>user/system .param(...)"]
    APP --> AC["Tham số Advisor<br/>.advisors(a -> a.param(...))"]
    TM --> REN["TemplateRenderer<br/>thay {topic}, {language}..."]
    REN --> PROMPT["UserMessage / SystemMessage đã render"]
    AC --> CTX["Advisor context<br/>Map&lt;String, Object&gt;"]
    PROMPT --> CHAIN["Chuỗi Advisor"]
    CTX --> CHAIN
    CHAIN --> MEMORY["Memory Advisor<br/>dùng conversationId"]
    CHAIN --> RAG["RAG Advisor<br/>dùng filter, tùy cấu hình"]
    MEMORY --> FINAL["Prompt cuối cùng"]
    RAG --> FINAL
    FINAL --> MODEL["Chat Model"]
~~~

Trong sơ đồ, **TemplateRenderer** biến chuỗi có placeholder thành văn bản hoàn chỉnh. **Advisor context** là tập tham số để các Advisor đọc và trao đổi trạng thái khi xử lý một lời gọi. Advisor có thể quyết định sửa prompt, chèn lịch sử hoặc tài liệu truy xuất, nhưng **chỉ đặt một key vào advisor context không tự thêm key/value đó vào tin nhắn gửi cho mô hình**.

| Câu hỏi | Biến mẫu prompt | Tham số Advisor |
|---|---|---|
| Đường cấu hình | `.user(u -> u.text(...).param(...))` hoặc `.system(s -> s.text(...).param(...))` | `.advisors(a -> a.param(key, value))` hoặc `.advisors(a -> a.params(map))` |
| Nơi dữ liệu được dùng trước tiên | `TemplateRenderer` của nội dung user/system | `AdvisorSpec` và request context |
| Mục đích | Thay placeholder thành văn bản prompt | Điều khiển hành vi của Advisor hoặc chia sẻ trạng thái giữa các Advisor |
| Kiểu dữ liệu phổ biến | Giá trị render thành chuỗi trong template | Giá trị `Object`, có thể là ID, bộ lọc hoặc cấu hình |
| Mô hình có thấy trực tiếp không? | Có, **nếu** phần prompt đó được gửi đến mô hình | Không tự động; chỉ có khi một Advisor chủ động chuyển thông tin vào prompt |
| Có tự lưu qua lần gọi tiếp theo không? | Không | Không; phải gửi lại hoặc có cơ chế lưu trạng thái riêng |
| Ví dụ | `topic = "Spring AI"` | `ChatMemory.CONVERSATION_ID = "chat-001"` |

Điểm quan trọng là **hai cách gọi `param` thuộc hai API khác nhau**, dù tên method giống nhau.

## 3. Biến mẫu prompt: tạo ra nội dung mà mô hình sẽ đọc

### 3.1. Biến trong user prompt

~~~java
ChatClient chatClient = ChatClient.create(chatModel);

String answer = chatClient.prompt()
    .user(u -> u
        .text("Giải thích {topic} bằng {language}, có một ví dụ Java.")
        .param("topic", "ChatMemory")
        .param("language", "tiếng Việt"))
    .call()
    .content();
~~~

Với renderer mặc định, phần văn bản user được render tương đương:

~~~text
Giải thích ChatMemory bằng tiếng Việt, có một ví dụ Java.
~~~

Ở đây, `topic` và `language` là tên biến mẫu, còn các giá trị được đưa vào **nội dung câu hỏi**. Mô hình có thể sử dụng trực tiếp văn bản sau khi render để tạo câu trả lời.

Spring AI sử dụng cơ chế `PromptTemplate` và mặc định dùng `StTemplateRenderer` dựa trên StringTemplate, thường nhận diện placeholder bằng dấu `{...}`. Khi ứng dụng cần chèn JSON hoặc cú pháp chứa nhiều dấu ngoặc nhọn, nên chủ động chọn renderer hoặc delimiter phù hợp để tránh xung đột.

### 3.2. Biến trong system prompt

~~~java
String answer = chatClient.prompt()
    .system(s -> s
        .text("Bạn là trợ lý dạy {subject}. Luôn trả lời bằng {language}.")
        .param("subject", "Spring AI")
        .param("language", "tiếng Việt"))
    .user("ChatMemoryRepository dùng để làm gì?")
    .call()
    .content();
~~~

Trong ví dụ này, `subject` và `language` được thay trong **SystemMessage**, còn nội dung user là câu hỏi. Không cần đưa hai giá trị này vào Advisor context nếu không có Advisor nào sử dụng chúng.

Có thể khai báo system template mặc định ở `ChatClient.Builder`:

~~~java
ChatClient client = ChatClient.builder(chatModel)
    .defaultSystem("Bạn là giảng viên {subject}.")
    .build();

String answer = client.prompt()
    .system(s -> s.param("subject", "Spring AI"))
    .user("Giải thích vòng đời của một conversation.")
    .call()
    .content();
~~~

Template rendering thuộc luồng chuẩn bị prompt. Nếu placeholder được dùng mà không cung cấp dữ liệu tương ứng, có thể gặp lỗi render hoặc văn bản không đúng mong đợi tùy renderer và cấu hình. Cần kiểm tra kết quả render thay vì hy vọng Advisor sẽ tự tìm các biến thiếu.

### 3.3. Tham số template không phải là bộ nhớ

~~~java
chatClient.prompt()
    .user(u -> u.text("Tên tôi là {name}.").param("name", "Lan"))
    .call()
    .content();
~~~

Nếu lời gọi kế tiếp chỉ là:

~~~java
chatClient.prompt()
    .user("Tên tôi là gì?")
    .call()
    .content();
~~~

thì việc đã dùng `.param("name", "Lan")` **không giúp mô hình tự nhớ Lan ở request mới**. Để duy trì ngữ cảnh giữa nhiều lượt, ứng dụng phải gửi lại lịch sử hoặc cấu hình bộ nhớ và định danh cuộc trò chuyện nhất quán.

## 4. Tham số Advisor: cung cấp dữ kiện điều khiển cho chuỗi xử lý

### 4.1. Cách truyền một hoặc nhiều tham số

`AdvisorSpec` hỗ trợ hai cách đặt context parameter:

~~~java
// Một tham số:
.advisors(a -> a.param("app.mode", "study"))

// Nhiều tham số:
.advisors(a -> a.params(Map.of(
    "app.mode", "study",
    "app.requestTag", "lesson-001"
)))
~~~

`Map` có kiểu khóa `String` và giá trị `Object`. Đây là dữ liệu **đầu vào cho Advisor**; tự nó không trở thành `{app.mode}` hoặc một đoạn văn bản trong user prompt.

Nên dùng các key có ý nghĩa rõ ràng; với Advisor tích hợp, dùng **hằng số key do thư viện cung cấp** thay cho chuỗi tự đoán. Ví dụ `ChatMemory.CONVERSATION_ID` là key mà Memory Advisor đọc để định vị lịch sử.

### 4.2. Vì sao Advisor cần context?

Một Advisor có thể dùng context để:

1. Chọn lịch sử từ `ChatMemory` dựa trên conversation ID.
2. Lọc tài liệu từ `VectorStore` theo nhóm/ngữ cảnh, nếu Advisor truy xuất hỗ trợ key đó.
3. Chọn chính sách xử lý hoặc metadata của một lần gọi.
4. Truyền dữ liệu phát sinh giữa các Advisor trong cùng chuỗi.
5. Đính kèm thông tin truy vết do ứng dụng quản lý, miễn tuân thủ chính sách bảo mật.

Advisor có thể thêm văn bản truy xuất được vào prompt, nhưng **đó là hành vi lập trình của Advisor**, không phải tính năng template rendering tự động của `AdvisorSpec.param`.

## 5. Trường hợp điển hình: conversation ID của MessageChatMemoryAdvisor

### 5.1. Cấu hình ChatMemory và Advisor

Đoạn mã sau sử dụng Spring AI chat memory truyền thống:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .maxMessages(20)
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

`MessageWindowChatMemory` quản lý lịch sử với giới hạn `maxMessages`, còn `MessageChatMemoryAdvisor` đọc/ghi bộ nhớ quanh lần gọi ChatClient. `ChatMemoryRepository` là tầng lưu trữ bên dưới `ChatMemory`; muốn lưu qua restart phải chọn repository bền vững phù hợp, thay vì mặc định lưu RAM.

### 5.2. Gửi conversation ID vào đúng không gian Advisor

~~~java
String conversationId = "user-42:java-study-001";

// Lượt 1:
String first = chatClient.prompt()
    .user(u -> u
        .text("Tôi muốn học {topic} trong 40 phút mỗi tối.")
        .param("topic", "Spring AI"))
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

// Lượt 2, cùng conversation ID:
String second = chatClient.prompt()
    .user("Tôi đã nói sẽ học bao nhiêu phút mỗi tối?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Ở lượt 1:

- Biến `topic` được render thành **Spring AI** trong nội dung `UserMessage`.
- `ChatMemory.CONVERSATION_ID` được đưa vào **advisor context** với giá trị `user-42:java-study-001`.
- Memory Advisor dùng key này để truy xuất và cập nhật lịch sử cho đúng cuộc trò chuyện.

Ở lượt 2, không cần thêm biến template nào, nhưng **vẫn cần cung cấp conversation ID** để Advisor lấy đúng lịch sử. Mô hình có thể trả lời **40 phút** nếu dữ kiện ở lượt 1 còn được lưu và được đưa vào context.

Với các phiên bản Spring AI hiện hành sử dụng memory advisor, **thiếu conversation ID gây lỗi `IllegalArgumentException` tại runtime**; không tồn tại một conversation ID mặc định để các request cùng chia sẻ. Điều này giúp tránh vô tình trộn lịch sử giữa người dùng.

### 5.3. Sai: chỉ đặt conversation ID vào biến prompt

~~~java
// Không có conversation ID trong advisor context:
chatClient.prompt()
    .user(u -> u
        .text("Tôi đang dùng cuộc trò chuyện {conversationId}.")
        .param("conversationId", conversationId))
    .call()
    .content();
~~~

Văn bản gửi mô hình có thể chứa ID, nhưng `MessageChatMemoryAdvisor` **không lấy conversation ID từ câu văn đó**. Nếu Memory Advisor yêu cầu tham số nhưng chưa có key tương ứng trong context, request có thể bị từ chối tại runtime.

### 5.4. Sai: chỉ đặt biến topic vào Advisor context

~~~java
// Đoạn này chỉ đặt topic vào advisor context.
chatClient.prompt()
    .user(u -> u.text("Hãy giải thích {topic}."))
    .advisors(a -> a.param("topic", "Spring AI"))
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

`"topic"` trong advisor context **không tự lấp placeholder `{topic}`** của user prompt. Để render user text, phải gọi thêm `.user(u -> u.text(...).param("topic", "Spring AI"))`. Nếu có cả hai key trùng tên ở hai nơi, chúng vẫn là **hai nguồn dữ liệu riêng**.

## 6. Một lần gọi vừa dùng template, vừa dùng nhiều tham số Advisor

Trong ứng dụng thật, bạn thường cần cả biến template lẫn tham số cho Memory/RAG Advisor.

Ví dụ:

~~~java
String conversationId = "user-42:java-study-001";
String topic = "ChatMemory";
String language = "tiếng Việt";

String answer = chatClient.prompt()
    .system(s -> s
        .text("Bạn dạy về {subject}. Trả lời bằng {language}.")
        .param("subject", "Spring AI")
        .param("language", language))
    .user(u -> u
        .text("Hãy giải thích {topic} qua ví dụ về phiên trò chuyện.")
        .param("topic", topic))
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Bảng theo dõi:

| Tên | Giá trị | Được đặt ở đâu? | Được ai sử dụng? |
|---|---|---|---|
| `subject` | `Spring AI` | System template | `TemplateRenderer` để tạo SystemMessage |
| `language` | `tiếng Việt` | System template | `TemplateRenderer` |
| `topic` | `ChatMemory` | User template | `TemplateRenderer` để tạo UserMessage |
| `ChatMemory.CONVERSATION_ID` | `user-42:java-study-001` | Advisor context | Memory Advisor |

**Conversation ID không cần xuất hiện trong văn bản prompt**. Đưa ID nội bộ vào system/user message thường không giúp mô hình thực hiện nhiệm vụ và còn tăng token hoặc lộ metadata không cần thiết.

Nếu người dùng cần thấy tên cuộc trò chuyện trong câu trả lời, ứng dụng có thể truyền tên hiển thị đã kiểm soát bằng một biến mẫu riêng; **tên hiển thị không thay thế ID dùng để phân vùng dữ liệu**.

## 7. Trong chuỗi nhiều Advisor, context đi theo đường nào?

`ChatClient` cho phép đăng ký nhiều Advisor như Memory Advisor, RAG Advisor và Advisor tùy biến. Về ý nghĩa:

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant CC as ChatClient
    participant A1 as Memory Advisor
    participant A2 as RAG Advisor
    participant M as Chat Model
    App->>CC: User/System prompt + advisor params
    CC->>CC: Render biến mẫu prompt
    CC->>A1: Request + advisor context
    A1->>A1: Lấy lịch sử theo conversationId
    A1->>A2: Prompt bổ sung lịch sử + context
    A2->>A2: Truy xuất tài liệu liên quan
    A2->>M: Prompt đã bổ sung dữ liệu
    M-->>A2: Phản hồi
    A2-->>A1: Phản hồi + context
    A1-->>CC: Phản hồi và cập nhật bộ nhớ
    CC-->>App: Kết quả
~~~

Sơ đồ mô tả luồng khái niệm; hành vi cụ thể phụ thuộc loại Advisor và thứ tự thực thi. Những nguyên tắc quan trọng:

- **Request và response có context** giúp chia sẻ dữ liệu giữa Advisor trong **cùng lần gọi**.
- `CallAdvisor` thực thi đồng bộ; `StreamAdvisor` xử lý luồng phản hồi streaming.
- Giá trị `getOrder()` **nhỏ hơn được xử lý trước ở chiều request**; ở chiều response, thứ tự đi ngược lại như một stack.
- Thứ tự Advisor có thể ảnh hưởng nội dung được tìm kiếm: nếu Memory Advisor bổ sung lịch sử trước RAG Advisor, bộ truy xuất có thể nhận câu hỏi kèm thêm ngữ cảnh, tùy logic Advisor.
- Context không tự được ghi vào `ChatMemoryRepository`. Muốn nhớ thông tin giữa các lần gọi, cần cơ chế ghi/đọc lâu dài do ứng dụng thiết kế.

Spring AI thường khuyến nghị đăng ký Advisor ở thời điểm xây `ChatClient` với `defaultAdvisors(...)`, rồi truyền các **giá trị thay đổi theo request** như conversation ID qua `.advisors(a -> a.param(...))`.

## 8. Ví dụ đọc tham số trong Advisor tùy biến

Một Advisor tùy biến có thể đọc context mà request đã cung cấp. Ví dụ một `CallAdvisor` chỉ kiểm tra giá trị `app.requestCategory`, sau đó chuyển tiếp request; không tự sửa prompt:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class RequestCategoryAdvisor implements CallAdvisor {

    @Override
    public String getName() {
        return "RequestCategoryAdvisor";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        Object category = request.context().get("app.requestCategory");

        if (category != null && !(category instanceof String)) {
            throw new IllegalArgumentException(
                "app.requestCategory must be a String"
            );
        }

        // Sử dụng category nếu cần quyết định cách xử lý của Advisor.
        // Không tự thêm category vào prompt khi chỉ đọc context.
        return chain.nextCall(request);
    }
}
~~~

Gắn Advisor và tham số khi gọi:

~~~java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(new RequestCategoryAdvisor())
    .build();

String output = client.prompt()
    .user(u -> u
        .text("Giải thích {topic}.")
        .param("topic", "Advisor"))
    .advisors(a -> a.param("app.requestCategory", "education"))
    .call()
    .content();
~~~

Ở đây:

- `category` được đọc từ `request.context()`; đoạn code **không** đưa `education` vào prompt.
- `topic` được thay thành `Advisor` trong user message.
- Nếu ứng dụng cần bổ sung thông tin category vào prompt, phải tự viết logic tạo prompt mới trong Advisor, hoặc đưa một biến mẫu tương ứng vào user/system template.

Tên lớp và phương thức `ChatClientRequest.context()` trong ví dụ dựa trên API Spring AI **1.1.x**. Với API ở phiên bản khác, hãy đối chiếu JavaDoc trước khi triển khai Advisor tùy biến.

## 9. Ví dụ RAG: lọc Vector Store bằng context, đặt chủ đề bằng template

Trong RAG, ứng dụng có thể dùng câu hỏi đã render để tìm tài liệu; đồng thời cần một tham số khác để giới hạn kết quả. Spring AI cung cấp `VectorStoreDocumentRetriever.FILTER_EXPRESSION` dành cho trường hợp filter metadata theo request khi dùng `RetrievalAugmentationAdvisor`.

Giả sử `retrievalAugmentationAdvisor` đã được cấu hình với một `VectorStore` hỗ trợ metadata filter:

~~~java
String answer = chatClient.prompt()
    .user(u -> u
        .text("Hãy giải thích {topic} dựa trên tài liệu đã được phép truy xuất.")
        .param("topic", "ChatMemoryRepository"))
    .advisors(retrievalAugmentationAdvisor)
    .advisors(a -> a.param(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        "category == 'spring-ai'"
    ))
    .call()
    .content();
~~~

Ở đây:

| Phần dữ liệu | Vai trò |
|---|---|
| `topic = ChatMemoryRepository` | Render thành câu hỏi; mô hình và bước retrieval có thể dùng câu hỏi sau khi render |
| `FILTER_EXPRESSION = "category == 'spring-ai'"` | Tham số để bộ truy xuất quyết định chọn tài liệu theo metadata |
| `retrievalAugmentationAdvisor` | Tổ chức bước retrieval/augmentation rồi đưa tài liệu liên quan vào prompt |

Đây là ví dụ **bộ lọc nội dung**. Khi ứng dụng phục vụ nhiều người dùng, filter về tenant hay phân quyền phải được **suy ra từ danh tính đã xác thực phía máy chủ**, không cho người dùng tự cấp tùy ý. Không dùng câu lệnh trong prompt "chỉ xem dữ liệu của tôi" làm biện pháp kiểm soát truy cập tới Vector Store.

Trong cấu hình phức tạp, tên key và kiểu dữ liệu của filter có thể khác nhau tùy Advisor/bộ truy xuất và phiên bản thư viện. Chỉ dùng hằng số và hợp đồng chính thức của thành phần đang được cài đặt.

### Template của Advisor cũng là một phạm vi riêng

Một số Advisor RAG có `PromptTemplate` **nội bộ** để quyết định cách ghép tài liệu đã truy xuất vào prompt. Template này không nhất thiết dùng cùng `TemplateRenderer` được cấu hình cho `ChatClient.user()` hay `ChatClient.system()`.

Vì vậy, ba khái niệm cần phân biệt:

1. **Biến mẫu user/system** do `ChatClient` render.
2. **Tham số advisor context** do Advisor tiêu thụ để điều khiển hoạt động.
3. **Biến mẫu nội bộ Advisor** dùng khi bản thân Advisor dựng phần prompt bổ sung.

Ví dụ, tùy biến template nội bộ của VectorStoreChatMemoryAdvisor cần dùng builder/template dành riêng cho Advisor đó; đặt `.user(... .param(...))` không tự thay placeholder bên trong template nội bộ.

## 10. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Memory Advisor báo thiếu conversation ID | ID được đặt trong `.user().param()` hoặc không gửi ở request hiện tại | Đặt `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` trong mọi lần gọi dùng memory advisor |
| User prompt vẫn còn `{topic}` hoặc render lỗi | Truyền `topic` trong advisor context, quên user template param | Đưa `topic` vào `.user(u -> u.text(...).param(...))` |
| RAG tìm tài liệu ngoài phạm vi | Filter không đúng key, Advisor không nhận filter hoặc filter chưa đủ chặt | Kiểm tra đúng hằng số context, metadata, quyền và kết quả retrieval |
| Trộn lịch sử giữa người dùng | Dùng chung ID cố định; tin tưởng ID từ client | Server sinh/kiểm tra ID theo user/tenant và quyền truy cập |
| Advisor tùy biến không thấy giá trị | Key viết sai, truyền giá trị vào nhầm không gian hoặc sai loại | Kiểm tra key/kiểu trong `request.context()` |
| Một Advisor chạy với prompt thiếu ngữ cảnh do Advisor khác thêm | Thứ tự chain không phù hợp | Kiểm tra `getOrder()` và tác động ở chiều request |
| Log chứa nội dung nhạy cảm | Ghi toàn bộ prompt, memory hoặc context map | Chỉ log metadata an toàn và số liệu, che ID/secret khi cần |
| Đã cung cấp advisor param ở lượt trước nhưng lượt mới không thấy | Context tồn tại theo lần xử lý, không tự lưu xuyên request | Truyền lại key ở mỗi lần gọi hoặc dùng repository/cơ chế state phù hợp |

### Sai lầm đặc biệt: trùng tên key giữa hai không gian

~~~java
chatClient.prompt()
    .user(u -> u.text("Tôi học {topic}.")
        .param("topic", "Java"))
    .advisors(a -> a.param("topic", "Spring AI"))
    .call()
    .content();
~~~

Ở ví dụ này:

- UserMessage sẽ chứa **"Tôi học Java."** nhờ template variable `topic`.
- Advisor tùy biến đọc `request.context().get("topic")` sẽ nhận giá trị **Spring AI**.
- Việc cùng tên `topic` không đồng nghĩa hai giá trị ghi đè nhau. Tuy vậy, cách đặt tên này dễ gây nhầm; nên dùng key có namespace như `app.requestTopic` trong Advisor context nếu hai giá trị có mục đích khác nhau.

Nếu Memory Advisor được bật trong request minh họa này, vẫn phải gửi `ChatMemory.CONVERSATION_ID`; code trên chỉ tập trung vào xung đột tên key và giả sử ChatClient không dùng Memory Advisor.

## 11. Quyền riêng tư, chi phí và tính nhất quán

**Quyền riêng tư.** Advisor context có thể chứa ID nội bộ, bộ lọc tenant, dấu truy vết và metadata. Không tự biến tất cả thành prompt; không log tràn lan cả context map. Kiểm tra quyền trước khi truy vấn lịch sử từ `ChatMemoryRepository` hoặc tài liệu từ Vector Store. ID của một cuộc trò chuyện không phải là giấy phép truy cập dữ liệu của cuộc trò chuyện đó.

**Chi phí.** Đưa thông tin vào biến template sẽ góp phần tạo văn bản prompt, có thể làm tăng số token. Đặt metadata trong advisor context đơn thuần không nhất thiết tăng token, nhưng nếu Advisor sử dụng giá trị để kéo hàng chục message hoặc nhiều tài liệu RAG rồi đưa vào prompt, chi phí và độ trễ vẫn tăng. Theo dõi số message, token thực tế, khối lượng retrieval và thời gian xử lý.

**Tính nhất quán.** `conversationId` cần ổn định giữa các lượt cùng hội thoại nhưng khác nhau khi người dùng tạo chat mới. `ChatMemory` chịu chính sách giữ message; `ChatMemoryRepository` lưu/đọc dữ liệu. Nếu muốn ghi nhớ một sở thích lâu dài và truy xuất lại nhiều tháng sau, cần thiết kế lưu trữ bền vững hoặc bộ nhớ ngữ nghĩa; **Advisor context của một request không phải nơi lưu dài hạn**.

**An toàn dữ liệu đầu vào.** Một prompt template variable có thể chứa văn bản chưa đáng tin cậy từ người dùng. Thay placeholder không làm văn bản đó trở thành chỉ dẫn hệ thống có độ tin cậy cao. Tương tự, nội dung truy xuất từ Vector Store phải được xử lý như dữ liệu, tránh để đoạn văn ngoài kiểm soát điều khiển logic phân quyền hoặc thao tác công cụ.

## 12. Bài thực hành: sửa lỗi truyền tham số

### Bài A — Render prompt và giữ cùng conversation ID

Tạo `MessageWindowChatMemory` với `maxMessages(8)`, gắn `MessageChatMemoryAdvisor` vào ChatClient. Gọi hai lượt:

- Lượt 1: user template `"Tôi học {subject} trong 25 phút mỗi tối."`, truyền `subject = "Spring AI"`, gắn conversation ID do ứng dụng sinh.
- Lượt 2: `"Tôi có bao nhiêu phút học mỗi tối?"`, tiếp tục gắn **cùng** conversation ID.

Kiểm tra user text được render đúng, lịch sử có thông điệp của lượt 1 và câu trả lời ở lượt 2 có cơ sở để dùng dữ kiện **25 phút**. Phân biệt câu trả lời mô hình với dữ liệu thực có trong memory để tránh xem một lần đoán đúng là bằng chứng.

### Bài B — Tạo lỗi có chủ đích

Thử chuyển `conversationId` từ `.advisors(a -> a.param(...))` sang `.user(u -> u.text(...).param(...))`; quan sát phản ứng của Memory Advisor. Tiếp theo, thử chuyển `subject` từ user template sang Advisor context, giữ nguyên placeholder `{subject}`; ghi nhận lỗi hoặc nội dung không được render.

**Tiêu chí đạt:** bạn giải thích rõ **thành phần nào** cần dữ liệu, **đường API nào** phải truyền dữ liệu và **tại sao hai không gian không thay thế cho nhau**.

### Bài C — Context và thứ tự Advisor

Thêm `RequestCategoryAdvisor` ở mục 8 và truyền `app.requestCategory = "education"`; kiểm tra Advisor đọc được giá trị mà không cần đưa vào prompt. Kết hợp với một RAG Advisor dùng filter để quan sát vai trò của context trong truy xuất tài liệu. Điều chỉnh thứ tự Advisor theo mục tiêu thực tế và quan sát request/response một cách an toàn.

### Câu hỏi tự kiểm tra

1. Trong `.user(u -> u.text("Học {topic}").param("topic", "Java"))`, ai thay `{topic}`?
2. `.advisors(a -> a.param("topic", "Java"))` có tự thay `{topic}` trong user prompt không?
3. Vì sao `ChatMemory.CONVERSATION_ID` phải được đặt trong advisor context của từng request?
4. Một lần gọi có thể dùng đồng thời biến template và tham số Advisor không? Hãy đưa ví dụ.
5. Khi nhiều Advisor cùng tham gia chain, `getOrder()` ảnh hưởng thế nào tới nội dung request và response?
6. Tại sao bộ lọc tenant không nên được truyền từ lời văn người dùng rồi tin tưởng ngay?
7. Dữ liệu truyền vào Advisor context có tự trở thành bộ nhớ bền vững không?
8. Vì sao chỉnh `ChatClient.templateRenderer()` không có nghĩa đã chỉnh template nội bộ của mọi Advisor?

## 13. Tổng kết

**Biến mẫu prompt** là dữ liệu để `TemplateRenderer` thay placeholder và tạo nội dung `UserMessage` hoặc `SystemMessage`. **Tham số ngữ cảnh Advisor** là dữ liệu cấu hình/điều phối đi theo chuỗi Advisor, giúp Memory Advisor tìm đúng conversation ID, giúp RAG Advisor áp dụng bộ lọc hoặc hỗ trợ Advisor tùy biến trao đổi trạng thái. Chúng có thể cùng tên và cùng được truyền bằng method `param`, nhưng **không cùng phạm vi sử dụng**.

Trong Spring AI, `ChatMemory` và `ChatMemoryRepository` quản lý việc lưu và truy xuất lịch sử; `MessageChatMemoryAdvisor` đưa lịch sử phù hợp vào ChatClient. Luôn gắn conversation ID đúng chỗ và kiểm tra quyền truy cập trước khi đọc dữ liệu. Với dự án mới trên Spring AI 2.1+, cần theo dõi sự chuyển đổi sang **Session Memory** mà vẫn giữ nguyên nguyên tắc tách biệt **template variables** và **advisor context parameters**.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Client: Prompt Templates và Advisor Configuration](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `.user/.system` với template params, `AdvisorSpec.param/params` và cách cấu hình Advisor.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `ChatClientRequest`, context, thứ tự thực thi và ví dụ Advisor tùy biến.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, conversation ID và migration sang Session Memory.
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `VectorStoreDocumentRetriever.FILTER_EXPRESSION` trong advisor context.
- [Spring AI Java API 1.1.8 — ChatClientRequest](https://docs.spring.io/spring-ai/docs/1.1.8/api/org/springframework/ai/chat/client/ChatClientRequest.html): phương thức `context()` để đọc map trong Advisor.

