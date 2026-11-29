# Thiếu conversationId hoặc dùng nhầm khóa tham số ngữ cảnh

> **Chương:** Chẩn đoán lỗi  
> **Module:** `SPRING_AI_MEMORY_ADVISORS`  
> **Bối cảnh:** Học quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor của `ChatClient`; lưu/truy xuất thông điệp, giới hạn cửa sổ, dùng `VectorStore` cho ký ức ngữ nghĩa và kiểm soát quyền riêng tư, chi phí, tính nhất quán.  
> **Nhánh minh họa:** Spring AI **2.0.x**, Java **17+**. API Session Memory từ nhánh 2.1.x có cách khai báo và exception riêng; xem mục 18.  
> **Dấu hiệu cần ghi nhớ:** với `MessageChatMemoryAdvisor` hoặc `VectorStoreChatMemoryAdvisor` của Spring AI 2.0.x, **mỗi lần gọi** phải truyền `ChatMemory.CONVERSATION_ID` qua `.advisors(a -> a.param(...))`; không có ID mặc định an toàn.

## 1. Triệu chứng: cùng một lỗi nhưng có nhiều nguyên nhân

Một ứng dụng trợ giảng Java có một `ChatClient` được cấu hình với `MessageChatMemoryAdvisor`. Khi chạy:

```java
String answer = chatClient.prompt()
        .user("Tôi đang học chủ đề nào?")
        .call()
        .content();
```

Lời gọi có thể ném `IllegalArgumentException` **trước khi model trả kết quả**, bởi Memory Advisor cần biết phải đọc memory của hội thoại nào. Trên Spring AI 2.0.x, tham số `ChatMemory.CONVERSATION_ID` là bắt buộc và **không có default conversation ID**.

Nhưng trong thực tế người học còn gặp những biểu hiện khác:

- Không có exception, nhưng mô hình **không nhớ** lượt trước do client thay ID ở mỗi request.
- Memory của hai học viên **bị trộn** do cùng dùng một ID như `"default"`.
- Tham số tưởng đã truyền nhưng Advisor vẫn báo thiếu do dùng khóa `"conversationId"` thay vì hằng số của Spring AI.
- Biến `conversationId` đã được đặt trong `.system(...param(...))` hoặc `.user(...param(...))`, nhưng không xuất hiện trong **Advisor context**.
- Mã cũ không compile vì `ChatMemory.DEFAULT_CONVERSATION_ID` hoặc `MessageChatMemoryAdvisor.builder(...).conversationId(...)` không còn trên bản mới.
- `MessageChatMemoryAdvisor` hoạt động, nhưng `VectorStoreChatMemoryAdvisor` không lấy được ký ức vì dùng sai ID hoặc đang đọc một Vector Store/index khác.
- Lời gọi streaming lỗi khác với `call()` vì code chỉ gắn tham số cho một nhánh thực thi.

**Đừng khắc phục bằng cách bỏ Memory Advisor hoặc đặt một ID toàn cục cho mọi user.** Cần xác định đúng tầng chứa thông tin, cách định danh và quyền sở hữu của conversation.

### Kết quả mong đợi sau bài học

1. Hiểu `conversationId` được dùng ở đâu và vì sao không thể thiếu.
2. Nhận diện **chính xác khóa context** trên Spring AI 2.0.x.
3. Phân biệt `AdvisorSpec.param`, `PromptSystemSpec.param`, `PromptUserSpec.param`, model options và `ChatMemory.get`.
4. Sửa code sai theo từng biểu hiện (compile error, runtime error, memory rỗng, memory trộn).
5. Gắn ID vào **cả call và stream**, không lưu ID của request trong singleton mutable field.
6. Viết unit/integration tests để bảo đảm quyền truy cập, thứ tự và tính độc lập của các cuộc hội thoại.

## 2. Conversation ID là khóa của memory, không phải một đoạn prompt

LLM nhìn chung không tự có trạng thái liên tục giữa các HTTP requests. Khi dùng Spring AI `ChatClient` với memory Advisor:

1. Service lấy một **conversation ID chuẩn tắc** đã xác minh người dùng có quyền.
2. Khi prompt được thực thi, Advisor đọc ID từ **Advisor context**.
3. `MessageChatMemoryAdvisor` dùng ID để lấy/ghi các message từ `ChatMemory`.
4. `ChatMemoryRepository` lưu snapshot theo cùng ID để những lượt sau đọc lại đúng.
5. `VectorStoreChatMemoryAdvisor` dùng ID để khoanh vùng tìm kiếm và ghi ký ức semantic trong Vector Store tương ứng.

```mermaid
sequenceDiagram
    actor User as Học viên
    participant API as API/service
    participant Client as ChatClient
    participant Advisor as Memory Advisor
    participant Memory as ChatMemory/Repository
    participant Model as ChatModel
    User->>API: threadId + câu hỏi
    API->>API: Xác thực + requireOwner(threadId)
    API->>Client: user(question) + advisors.param(CONVERSATION_ID, canonicalId)
    Client->>Advisor: ChatClientRequest.context()
    Advisor->>Memory: get(canonicalId)
    Memory-->>Advisor: messages của đúng hội thoại
    Advisor->>Model: Prompt + memory
    Model-->>Advisor: Câu trả lời
    Advisor->>Memory: add(canonicalId, USER/ASSISTANT)
    Advisor-->>User: Response
```

**Quy tắc:** mỗi logical **thread** có một ID ổn định qua các lượt, nhưng các thread khác nhau phải có ID khác nhau. Một `requestId` dùng để chống retry trùng **không phải** `conversationId`.

### 2.1. Phân biệt những ID dễ bị nhầm

| Loại | Vòng đời | Ví dụ | Có truyền làm `ChatMemory.CONVERSATION_ID` không? |
| --- | --- | --- | --- |
| `conversationId` | Nhiều lượt trong một thread | `"conv-9f3..."` | **Có** |
| `requestId` / `turnId` | Một lượt logic, giữ nguyên qua retry | `"req-b73..."` | **Không**; key riêng nếu cần |
| `attemptId` | Một lần thực thi model/provider | `"attempt-02"` | **Không** |
| `threadId` từ URL | Định danh bên ngoài, cần kiểm quyền | UUID trong `/threads/{id}` | Chỉ sau khi backend map sang canonical ID |
| `userId` | Một người dùng, có thể có nhiều thread | `"learner-42"` | Không nên dùng riêng userId nếu một user có nhiều thread |
| `tenantId` | Một tổ chức/không gian dữ liệu | `"school-7"` | Không; chỉ là một thành phần phân vùng/ACL |

**Không dùng câu hỏi làm khóa:** hai người có thể hỏi cùng một câu. **Không tạo ID mới mỗi lần hỏi:** model sẽ luôn nhìn thấy conversation mới. **Không dùng một literal `"default"` cho mọi học viên:** rủi ro truy cập chéo dữ liệu.

## 3. Khóa đúng trên Spring AI 2.0.x là gì?

Import chính thức:

```java
import org.springframework.ai.chat.memory.ChatMemory;
```

Và dùng hằng số:

```java
ChatMemory.CONVERSATION_ID
```

Trên nhánh Spring AI 2.0.x, giá trị chuỗi của hằng số là **`"chat_memory_conversation_id"`**. Tuy nhiên, ứng dụng **nên dùng hằng số**, không hard-code literal, để tránh typo và dễ đối chiếu phiên bản.

Ví dụ chuẩn:

```java
String conversationId = "conv-8a467"; // Chỉ là ID minh họa.

String content = chatClient.prompt()
        .user("Hôm trước tôi học gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Ở đây:

- `.advisors(...)` cấu hình **AdvisorSpec của request hiện tại**.
- `.param(String key, Object value)` đưa giá trị vào map context mà các Advisor đọc.
- `ChatMemory.CONVERSATION_ID` chính là key mà memory Advisor nhận diện.
- `conversationId` là **giá trị** tương ứng và phải ổn định, có quyền sở hữu rõ ràng.

### 3.1. Bảng đúng/sai về tên khóa

| Cách viết | Đúng cho memory Advisor 2.0.x? | Vì sao? |
| --- | --- | --- |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | **Đúng** | Đúng key ở đúng context |
| `.advisors(a -> a.param("chat_memory_conversation_id", id))` | Có thể hoạt động | Literal đúng bản 2.0.x, nhưng dễ lỗi/migration; nên dùng hằng số |
| `.advisors(a -> a.param("conversationId", id))` | **Sai** | Đây là key do ứng dụng tự đặt, không phải key memory |
| `.advisors(a -> a.param("conversation_id", id))` | **Sai** | Không phải key framework |
| `.advisors(a -> a.param("threadId", id))` | **Sai** | Advisor không tự biết key này |
| `.advisors(a -> a.param("CONVERSATION_ID", id))` | **Sai** | Đây chỉ là chuỗi tên hằng, không phải giá trị của hằng |
| `.advisors(a -> a.param("requestId", id))` | **Sai cho memory** | RequestId là khái niệm khác |
| `.system(s -> s.param("conversationId", id))` | **Sai cho memory** | Chỉ dùng để render biến system prompt |
| `.user(u -> u.param("conversationId", id))` | **Sai cho memory** | Chỉ dùng để render biến user prompt |
| `.options(...)` | **Sai cho memory** | Model options không phải Advisor context |

Nếu một custom Advisor vẫn đọc `"conversationId"`, nó có thể hoạt động **riêng** nhưng sẽ không tự cấp tham số cho `MessageChatMemoryAdvisor`. Hai component cần thống nhất schema context — không tự suy rằng key tương tự nhau sẽ được framework alias.

### 3.2. Tham số đúng nhưng giá trị sai

Những trường hợp cũng cần kiểm tra:

```java
// Sai: null -> memory advisor ném IllegalArgumentException.
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, null))

// Sai thiết kế: thay ID ở mỗi lượt -> mất khả năng nhớ.
.advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, java.util.UUID.randomUUID().toString()))

// Sai về loại: value phải là String, không đưa object UUID thô.
.advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, java.util.UUID.randomUUID()))

// Sai bảo mật: literal chung cho nhiều user.
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, "default"))
```

`ChatMemory.CONVERSATION_ID` nhận một **conversation ID kiểu String**. Với object `UUID`, một số implementation có thể ném lỗi ép kiểu hoặc báo tham số không hợp lệ; nên chuẩn hóa ở service trước. Với chuỗi trống/chỉ khoảng trắng, không dựa vào memory Advisor để xử lý input validation thay cho API; dùng `String#isBlank()` và từ chối ở boundary.

## 4. Phân biệt Advisor context, prompt template và model options

Spring AI có nhiều method cùng tên `param` nhưng đặt dữ liệu vào **những nơi khác nhau**.

| Tầng | Phương thức | Dùng để làm gì? | Có tự cấp conversation ID cho memory? |
| --- | --- | --- | --- |
| **Advisor context** | `.advisors(a -> a.param(key, value))` | Tham số runtime giữa các Advisor | **Có**, với đúng key |
| **System prompt template** | `.system(s -> s.text(...).param(...))` | Thay biến `{...}` trong system prompt | **Không** |
| **User prompt template** | `.user(u -> u.text(...).param(...))` | Thay biến `{...}` trong user prompt | **Không** |
| **Model options** | `.options(...)` | Model, temperature, giới hạn output... | **Không** |
| **Direct memory API** | `chatMemory.add/get/clear(id)` | Thao tác kho memory | Không tự thêm ID vào `ChatClient.prompt()` |
| **Vector filter** | `SearchRequest.filterExpression(...)` | Khoanh vùng vector documents | Không tự sửa Advisor context |

Ví dụ sai rất giống code hợp lệ:

```java
String answer = chatClient.prompt()
        .system(s -> s.text("Bạn hỗ trợ thread {thread}.")
                .param("thread", conversationId))
        .user("Bạn nhớ điều gì?")
        .call()
        .content();
```

Prompt có chữ thread nhưng `MessageChatMemoryAdvisor` **vẫn thiếu context key**. Sửa bằng cách **giữ prompt template nếu cần** và truyền thêm tham số Advisor:

```java
String answer = chatClient.prompt()
        .system(s -> s.text("Bạn hỗ trợ thread {thread}.")
                .param("thread", conversationId))
        .user("Bạn nhớ điều gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

**Khuyến nghị riêng tư:** không cần đưa conversation ID thô vào prompt để model biết nó đang ở thread nào. Việc render ID vào system text thường chỉ làm tốn token, có thể lộ metadata và **không tạo được bộ nhớ**. Chỉ truyền ID vào Advisor context khi mục đích là chọn conversation.

### 4.1. Tại sao thêm message thủ công không sửa lỗi thiếu param?

```java
chatMemory.add(conversationId, new UserMessage("Tôi đang học Spring AI"));

// Lỗi vẫn xảy ra nếu ChatClient có memory advisor nhưng thiếu context:
chatClient.prompt()
        .user("Tôi đang học gì?")
        .call()
        .content();
```

`chatMemory.add(id, ...)` ghi data vào memory. Nó **không thay đổi context** của một `ChatClient.prompt()` mới. Để Advisor đọc đúng những message đã ghi, vẫn cần truyền `ChatMemory.CONVERSATION_ID` trong mỗi lần gọi.

## 5. Sửa lỗi trong cấu hình ChatClient cơ bản

Đây là mẫu nền tảng với `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .maxMessages(12)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

// ID này phải do service trả về sau khi xác minh owner.
String conversationId = "conv-demo-001";

String answer = chatClient.prompt()
        .user("Giải thích ChatMemoryRepository.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`chatModel` trong ví dụ là bean/model đã được cấu hình và có quyền gọi provider. `"conv-demo-001"` **chỉ dành cho demo cục bộ**; ứng dụng nhiều người dùng phải dùng ID đã được kiểm quyền theo tenant, user và thread.

**Nguyên tắc hai tầng cấu hình:**

- `.defaultAdvisors(...)` gắn **implementation Advisor** vào một ChatClient có thể tái sử dụng.
- `.advisors(a -> a.param(...))` cấp **giá trị của từng request** khi gọi prompt, không phải tạo lại memory hay model.

Không đặt một ID hội thoại của người A vào cấu hình mặc định của singleton ChatClient dùng cho mọi user, vì request của người B có thể vô tình dùng đúng ID đó.

## 6. Khắc phục khi dùng VectorStoreChatMemoryAdvisor

`VectorStoreChatMemoryAdvisor` dùng `VectorStore` để truy hồi các ký ức có nội dung gần nghĩa với câu hỏi. Tuy nhiên, Advisor này **cũng yêu cầu conversation ID** trên mỗi request của nhánh Spring AI 2.0.x.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;

ChatClient semanticClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                VectorStoreChatMemoryAdvisor.builder(memoryVectorStore)
                        .defaultTopK(6)
                        .build())
        .build();

String answer = semanticClient.prompt()
        .user("Hôm trước tôi nói thích học chủ đề nào?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

`memoryVectorStore` là `VectorStore` đã được cấu hình cho **semantic chat memory**, không phải giả định bất cứ vector database nào trong hệ thống đều chứa đúng ký ức hội thoại. `canonicalConversationId` được service kiểm tra quyền.

### 6.1. TOP_K không phải CONVERSATION_ID

Trong Spring AI 2.0.x, `VectorStoreChatMemoryAdvisor.TOP_K` là một **khóa khác**, dùng để điều khiển số lượng document được truy hồi, không phải ID hội thoại:

```java
String answer = semanticClient.prompt()
        .user("Tóm tắt điều đã học.")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, canonicalConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
        .call()
        .content();
```

Lỗi thường gặp:

```java
// Sai: gán conversation ID vào key TOP_K.
.advisors(a -> a.param(
        VectorStoreChatMemoryAdvisor.TOP_K, canonicalConversationId))

// Sai: truyền TOP_K nhưng bỏ conversation ID.
.advisors(a -> a.param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
```

`TOP_K` và `CONVERSATION_ID` có hai mục đích độc lập. Nếu chỉ có TOP_K, Memory Advisor vẫn có thể báo thiếu conversation ID. Nếu đưa `String` vào TOP_K, có thể gặp lỗi kiểu hoặc cấu hình ở lúc retrieval.

**Chẩn đoán một bước tiếp theo:** nếu key đã đúng nhưng semantic memory vẫn không tìm được kết quả, xác minh adapter/index, metadata `conversationId` của document, embedding provider, search filters, `TOP_K` và ingestion. **Đừng bỏ bộ lọc conversation hoặc dùng một ID chung** chỉ để khiến retrieval trả nhiều kết quả hơn.

### 6.2. Hai Advisor dùng chung ID nhưng không chung kho

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(shortTermMemory).build(),
                VectorStoreChatMemoryAdvisor.builder(memoryVectorStore).build())
        .build();

String result = client.prompt()
        .user("Tôi đã học gì?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

Cùng `ChatMemory.CONVERSATION_ID` được truyền qua context cho cả hai Advisor, nhưng một bên lấy snapshot tuần tự từ `ChatMemoryRepository`, bên kia lấy tài liệu gần nghĩa từ Vector Store. Hai kho có thể khác về thời hạn lưu, mức nhất quán, cách xóa và các loại message được hỗ trợ. **Không suy rằng tìm thấy vector đồng nghĩa short-term memory chứa dữ liệu đó, hoặc ngược lại.**

## 7. Nâng cấp phiên bản: vì sao mã cũ không compile?

Một số tutorial cũ dùng API không còn trên Spring AI 2.0.x. Spring AI Upgrade Notes có các thay đổi trực tiếp tới conversation ID:

| Code/triệu chứng cũ | Thực trạng trên 2.0.x | Cách sửa |
| --- | --- | --- |
| `ChatMemory.DEFAULT_CONVERSATION_ID` | Hằng số đã bị loại bỏ | Tự cấp một ID đúng phạm vi từ service |
| `MessageChatMemoryAdvisor.builder(memory).conversationId(id)` | Không còn builder method `conversationId` | Truyền ID ở từng lời gọi `ChatClient` |
| `VectorStoreChatMemoryAdvisor.builder(vectorStore).conversationId(id)` | Builder không còn method | Dùng `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID,id))` |
| `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` | Key/constant đã đổi chỗ từ API cũ | Import `ChatMemory.CONVERSATION_ID` |
| `BaseChatMemoryAdvisor.getConversationId(context, fallback)` | Chữ ký có fallback đã được đổi | Dùng `getConversationId(context)` và đảm bảo context có ID |
| `PromptChatMemoryAdvisor` | Đã bị loại trong nhánh 2.0 | Thay bằng `MessageChatMemoryAdvisor` nếu phù hợp nghiệp vụ |

### 7.1. Ví dụ migration từ builder ID sang request context

**Cũ — không phải API Spring AI 2.0.x:**

```java
// Minh họa từ phiên bản cũ, KHÔNG compile ở Spring AI 2.0.x.
ChatClient oldClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory)
                        .conversationId("my-thread")
                        .build())
        .build();

String answer = oldClient.prompt()
        .user("Xin chào")
        .call()
        .content();
```

**Mới — nhánh 2.0.x:**

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Xin chào")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Lợi ích: `ChatClient` có thể sử dụng chung trong ứng dụng, còn **mỗi request** chọn memory scope riêng. Việc cấp ID chỉ ở builder đã khiến cùng client khó cách ly nhiều hội thoại.

### 7.2. Mô hình mới 2.1.x không chỉ đổi tên class

Trên nhánh Spring AI 2.1.x, các API `ChatMemory`/`MessageChatMemoryAdvisor` truyền thống được đánh dấu deprecated và hướng thay thế là **Session Memory**. Session Advisor có các hằng số/shortcut riêng, chẳng hạn `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY` hoặc `SessionAdvisors.session(sessionId)`.

Điểm dễ nhầm: theo tài liệu Session Memory hiện hành, khóa session ID có cùng giá trị string `"chat_memory_conversation_id"`, nhưng **kiểu Advisor, lifecycle và exception** có thể khác; thiếu session ID có thể ném `IllegalStateException` thay vì `IllegalArgumentException` của memory Advisor truyền thống. **Không kết luận chỉ cần thay import rồi mọi hợp đồng còn giống nhau.** Khi nâng cấp, đối chiếu đúng tag Javadoc và viết lại test theo Session Memory.

## 8. Quy trình chẩn đoán: xác định lỗi trước khi sửa

Đừng thay nhiều cấu hình cùng lúc. Hãy dùng một đường điều tra có thể lặp lại:

```mermaid
flowchart TD
    START["Báo lỗi memory hoặc không nhớ"] --> BUILD{"Compile được?"}
    BUILD -->|Không| VERSION["Kiểm tra Spring AI BOM/import<br/>builder method/constant bị xóa"]
    BUILD -->|Có| ERR{"Có IllegalArgumentException<br/>về conversation ID?"}
    ERR -->|Có| KEY["Kiểm tra đúng<br/>ChatMemory.CONVERSATION_ID<br/>trong Advisor context"]
    KEY --> VALUE{"Giá trị String có khác null/rỗng<br/>và có quyền sở hữu?"}
    VALUE -->|Không| FIX["Sửa service ID và truyền per-request"]
    VALUE -->|Có| TRACE["Kiểm tra custom Advisor<br/>ghi đè key hoặc sai order"]
    ERR -->|Không| ATTACHED{"Đã gắn Memory Advisor?"}
    ATTACHED -->|Không| ADD["Đăng ký Message/Vector Memory Advisor"]
    ATTACHED -->|Có| STABLE{"ID có ổn định qua các lượt?"}
    STABLE -->|Không| ID["Không tạo UUID mới mỗi lần hỏi"]
    STABLE -->|Có| STORE["Kiểm tra đúng repo/index,<br/>instance, TTL, window, search filter"]
    TRACE --> TEST["Test context + memory theo conversation"]
    FIX --> TEST
    ADD --> TEST
    ID --> TEST
    STORE --> TEST
```

### 8.1. Checklist phân loại nhanh theo lỗi

| Triệu chứng | Kiểm tra trước | Chưa nên làm |
| --- | --- | --- |
| `IllegalArgumentException` trước model call | Có key `ChatMemory.CONVERSATION_ID` trong Advisor context không? | Xóa Advisor khỏi chain |
| `ClassCastException` hoặc lỗi value | Có truyền `UUID`/`Integer` thay vì `String` không? | Ép kiểu tùy tiện từ request |
| Compile error `DEFAULT_CONVERSATION_ID` | Version Spring AI và Upgrade Notes | Thêm lại constant tự tạo global |
| Compile error builder `conversationId` | Đã chuyển sang API per-request chưa? | Downgrade nhiều module riêng lẻ |
| Không còn nhớ lượt trước, không exception | ID thay đổi, memory Advisor không gắn, backend RAM bị restart | Tăng `maxMessages` ngay |
| A nhìn thấy memory của B | ID chung hoặc bị custom Advisor ghi đè | Bỏ filter tenant để debug |
| Short-term memory đúng, vector retrieval sai | Metadata/index/filter/embedding/TOP_K | Dùng cùng query không scope |
| Chỉ stream lỗi | Nhánh `stream()` có truyền Advisor param không? | Gọi model lần hai để “kiểm” |

### 8.2. Bản ghi chẩn đoán tối thiểu

Khi nhận một incident, ghi lại metadata đã được kiểm soát:

```text
springAiVersion=2.0.x
chatClientMode=call|stream
memoryAdvisor=MessageChatMemoryAdvisor|VectorStoreChatMemoryAdvisor
conversationIdPresent=true|false
conversationIdType=String|UUID|null|other
conversationScopeVerified=true|false
repositoryKind=InMemory|JDBC|NoSQL|Vector
exceptionType=IllegalArgumentException|ClassCastException|...
```

Không log nguyên ID nếu nó chứa user/tenant hoặc giá trị nhạy cảm. Nếu cần correlation, dùng hash/HMAC hoặc mã trace riêng đã kiểm soát, **không** in toàn bộ prompt, message history hay `ChatClientRequest.context()`.

## 9. Service cấp ID đúng từ thread và identity đã xác thực

Để tránh copy `.advisors(a -> a.param(...))` sai ở nhiều controller, đặt một wrapper/service dùng chung. Ví dụ:

```java
package com.example.learning.chat;

import java.util.Objects;
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

// Kiểu nghiệp vụ MINH HỌA, không phải lớp Spring AI.
record VerifiedIdentity(String tenantId, String userId) {}

interface ConversationAccess {
    // Đọc ownership từ DB thật; không tin ID/role từ request body.
    String requireOwnedConversationId(
            VerifiedIdentity identity, UUID threadId);
}

@Service
public final class LearningChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    public LearningChatService(
            ChatClient chatClient, ConversationAccess access) {
        this.chatClient = Objects.requireNonNull(chatClient);
        this.access = Objects.requireNonNull(access);
    }

    public String ask(
            VerifiedIdentity identity, UUID threadId, String question) {

        if (identity == null || threadId == null
                || question == null || question.isBlank()) {
            throw new IllegalArgumentException("Invalid chat request");
        }

        String id = access.requireOwnedConversationId(identity, threadId);
        if (id == null || id.isBlank()) {
            throw new IllegalStateException(
                    "Verified conversation ID is unavailable");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();
    }
}
```

**Bảo đảm của ví dụ:** logic cấp và kiểm tra ID được đặt trong `ConversationAccess`, không rải ở từng controller. Service sẽ không vô tình tạo một ID mới khi người dùng chỉ đang hỏi thêm trong thread hiện có.

**Chưa được bảo đảm chỉ bằng đoạn code:** `ConversationAccess` phải thực sự đọc nguồn quyền sở hữu; `VerifiedIdentity` phải do authentication layer xây dựng; `ChatClient` phải gắn Memory Advisor; kho memory phải được cấu hình đúng; và ứng dụng vẫn cần xử lý retry/concurrency khi nhiều yêu cầu cùng thread.

### 9.1. Conversation ID có thể là UUID nhưng phải truyền String

```java
UUID conversationUuid = UUID.fromString(
        "5ce6eafa-2c8f-49ba-922b-7cc768d0ee97");

String conversationId = conversationUuid.toString();

chatClient.prompt()
        .user("Tôi học bài nào?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Việc `toString()` chỉ giải quyết **kiểu dữ liệu**. Nếu UUID do một người dùng lạ gửi mà không qua ownership check, code vẫn không an toàn. UUID không phải bearer token hoặc quyền đọc memory.

## 10. Kiểm tra custom Advisor có ghi đè context không?

Một ứng dụng có thể truyền key đúng ở service nhưng **Advisor khác sửa lại** trước khi Memory Advisor đọc. Ví dụ lỗi:

```java
// SAI: một Advisor chỉ định trace lại ghi đè key của framework.
ChatClientRequest changed = request.mutate()
        .context(ChatMemory.CONVERSATION_ID, requestId)
        .build();

return chain.nextCall(changed);
```

Ở đây `requestId` không phải ID hội thoại. Cả hai đều có thể là `String`, vì vậy lỗi **không nhất thiết ném exception** — memory có thể chỉ đọc một thread mới/rỗng. Nếu ID trùng với một thread khác, đây là sự cố phân tách dữ liệu nghiêm trọng.

### 10.1. Đặt namespace cho tham số tùy biến

```java
public final class LearningContextKeys {
    private LearningContextKeys() {}

    public static final String REQUEST_ID =
            "com.example.learning.trace.request_id";

    public static final String VERIFIED_SCOPE =
            "com.example.learning.auth.scope_verified";
}
```

`REQUEST_ID` và `VERIFIED_SCOPE` là khóa **do ứng dụng định nghĩa**, không thuộc Spring AI. Chúng **không** thay thế `ChatMemory.CONVERSATION_ID`. Với dữ liệu authorization, một flag tự đặt `scope_verified=true` cũng không thể thay thế việc kiểm tra quyền ở service.

### 10.2. Kiểm tra trước khi chuyển request xuống chain

Trong một custom `CallAdvisor`, có thể dùng:

```java
Object rawId = request.context()
        .get(ChatMemory.CONVERSATION_ID);

if (!(rawId instanceof String id) || id.isBlank()) {
    throw new IllegalArgumentException(
            "Chat conversation ID missing or invalid");
}

return chain.nextCall(request);
```

Đây là **đoạn code trong Advisor**, chưa phải class độc lập. Nó giúp phát hiện sai kiểu/rỗng sớm và đưa lỗi có ý nghĩa hơn, **không** kiểm tra user có quyền truy cập ID. Muốn guard chạy **trước** `MessageChatMemoryAdvisor` mặc định nhánh 2.0.x, cần đặt `getOrder()` sớm hơn Advisor đó, hoặc kiểm tra ngay ở service trước khi gọi ChatClient.

## 11. JUnit: tái hiện lỗi thiếu, sai khóa và sửa đúng

Một test tốt phải tái hiện được **lỗi trước khi gọi model thật**. Không cần API key: dùng Mockito tạo `ChatModel` giả, để kiểm tra luồng ChatClient/Advisor.

### 11.1. Test thiếu ID và truyền sai key

```java
package com.example.learning.chat;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

class MissingConversationIdTest {

    private ChatClient client(ChatModel model) {
        ChatMemory memory = MessageWindowChatMemory.builder().build();
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }

    @Test
    void missingConversationIdFailsBeforeModel() {
        ChatModel model = mock(ChatModel.class);
        ChatClient client = client(model);

        assertThrows(IllegalArgumentException.class,
                () -> client.prompt()
                        .user("Tôi đang học gì?")
                        .call().content());

        verify(model, never()).call(any(Prompt.class));
    }

    @Test
    void wrongContextKeyAlsoFails() {
        ChatModel model = mock(ChatModel.class);
        ChatClient client = client(model);

        assertThrows(IllegalArgumentException.class,
                () -> client.prompt()
                        .user("Xin chào")
                        .advisors(a -> a.param("conversationId", "conv-A"))
                        .call().content());

        verify(model, never()).call(any(Prompt.class));
    }
}
```

Hai test phân biệt **không truyền param** với **đã truyền nhưng không đúng tên key**. Test không cần xác nhận exact text của exception vì thông điệp có thể thay đổi giữa các phiên bản; chỉ xác minh loại lỗi và model chưa bị gọi.

### 11.2. Test đúng khóa và cách ly hai conversation

```java
package com.example.learning.chat;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;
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

class ConversationIdIsolationTest {

    @Test
    void sameIdReusesHistoryAndDifferentIdStaysSeparate() {
        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class))).thenReturn(
                new ChatResponse(List.of(
                        new Generation(new AssistantMessage("Đã hiểu.")))));

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(10).build();
        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        client.prompt().user("U1-A")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "conv-A"))
                .call().content();
        client.prompt().user("U2-A")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "conv-A"))
                .call().content();
        client.prompt().user("U1-B")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "conv-B"))
                .call().content();

        List<String> aTexts = memory.get("conv-A").stream()
                .map(Message::getText).toList();
        List<String> bTexts = memory.get("conv-B").stream()
                .map(Message::getText).toList();

        assertEquals(List.of("U1-A", "Đã hiểu.", "U2-A", "Đã hiểu."),
                aTexts);
        assertEquals(List.of("U1-B", "Đã hiểu."), bTexts);
        verify(model, times(3)).call(any(Prompt.class));
    }
}
```

Test xác minh **memory trực tiếp** thay vì câu trả lời của mô hình xác suất. Nó chưa chứng minh quyền sở hữu thread hoặc persistence qua restart; cần test ở service và backend thật để bảo đảm các điều đó.

### 11.3. Lỗi im lặng khi tạo UUID mới mỗi lượt

```java
String first = UUID.randomUUID().toString();
String second = UUID.randomUUID().toString();
assertNotEquals(first, second);

memory.add(first, new UserMessage("U1"));
assertEquals(1, memory.get(first).size());
assertTrue(memory.get(second).isEmpty());
```

Đặt đoạn trên trong test JUnit có import `UUID`, `UserMessage` và assertions. Mỗi ID ở đây đều hợp lệ, nên **không nhất thiết có exception**; nhưng lượt thứ hai không thể đọc memory của lượt đầu.

## 12. Streaming: lỗi có thể chỉ xuất hiện khi subscribe

Với `ChatClient.prompt().stream()`, cần truyền tham số Advisor trong pipeline:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.chat.memory.ChatMemory;

Flux<String> chunks = chatClient.prompt()
        .user("Giải thích vai trò ChatMemory.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .stream()
        .content();
```

Một `Flux` thường chỉ thực thi khi **subscribe**, vì vậy:

- `try/catch` quanh câu lệnh **tạo Flux** có thể không bắt lỗi phát sinh lúc subscription.
- Trong test reactive, dùng `StepVerifier` để assert tín hiệu `onError`.
- Không gọi `subscribe()` để debug rồi lại trả cùng `Flux` cho controller; hai subscription trên nguồn cold có thể tạo **hai model calls**, làm memory ghi trùng.
- Không dùng field mutable của singleton Advisor để chứa `currentConversationId`; nhiều stream có thể chạy song song hoặc subscribe muộn.
- Nếu stream bị lỗi/hủy sau bước thêm USER, ASSISTANT có thể chưa được ghi. Đây là lỗi lifecycle/retry khác với lỗi thiếu key.

### 12.1. StepVerifier kiểm tra stream thiếu ID

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void missingIdInStreamProducesAnError() {
    Flux<String> chunks = client.prompt()
            .user("Xin chào")
            .stream()
            .content();

    StepVerifier.create(chunks)
            .expectError(IllegalArgumentException.class)
            .verify();
}
```

`client` trong ví dụ là `ChatClient` đã lắp `MessageChatMemoryAdvisor` trên nhánh 2.0.x và được tạo trong fixture của test; nếu version báo loại exception khác, phải kiểm tra contract trước khi thay assertion.

### 12.2. Service streaming vẫn dùng cùng ID chuẩn tắc

```java
public Flux<String> streamAnswer(
        VerifiedIdentity identity, UUID threadId, String question) {
    String id = access.requireOwnedConversationId(identity, threadId);
    if (id == null || id.isBlank()) {
        return Flux.error(new IllegalStateException(
                "Conversation is not accessible"));
    }
    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
            .stream()
            .content();
}
```

Đây là một method bổ sung vào `LearningChatService` ở mục 9; cần import `Flux` và validate `question`. Nếu thread bị xóa giữa lúc kiểm quyền và lúc subscription bắt đầu, hệ thống còn cần gate/version tại thời điểm ghi để ngăn request cũ ghi memory trở lại.

## 13. ID đúng nhưng không nhớ: điều tra ngoài lỗi context key

Khi đã truyền đúng key và giá trị, có những nguyên nhân **khác** khiến trợ lý không có ngữ cảnh:

| Dấu hiệu | Khả năng nguyên nhân | Phép kiểm phù hợp |
| --- | --- | --- |
| `chatMemory.get(id)` rỗng sau nhiều lượt | Không gắn Memory Advisor; ID khác; repository mới | Kiểm tra Advisor chain, ID được cấp và bean repository |
| Lượt gần nhất vẫn còn nhưng lượt cũ mất | `maxMessages` và eviction theo ranh giới USER | Kiểm thử chính sách `MessageWindowChatMemory` |
| Memory mất sau restart | Dùng `InMemoryChatMemoryRepository` | Chuyển sang persistence khi cần lưu bền |
| Pod A nhớ, pod B quên | RAM khác nhau ở mỗi JVM | Dùng repository chung, kiểm connection/namespace |
| Repository có dữ liệu nhưng model không thấy | Gọi `ChatModel` trực tiếp, hoặc `ChatClient` thiếu đúng Memory Advisor | Quan sát `Prompt` bằng fake model |
| Memory có USER bị lặp | Retry/stream lỗi sau `before()`; ứng dụng cũng tự gọi `add` | Thiết kế requestId/idempotency và điều phối theo conversation |
| Text/role bị đảo | Backend tự sort hoặc serialize sai | Test repository `saveAll` replace + đọc oldest-to-newest |
| Vector memory không tìm được | Sai index, filter metadata, embedding, `TOP_K` | Kiểm backend-specific search có phân quyền |
| Có đủ prompt history mà model vẫn trả sai | Khả năng model, prompt instruction, ngân sách token | Test prompt trước, rồi đánh giá model riêng |

### 13.1. So sánh số lượng message ở đúng nguồn

```java
String id = access.requireOwnedConversationId(identity, threadId);

int beforeCount = chatMemory.get(id).size();

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, id))
        .call()
        .content();

int afterCount = chatMemory.get(id).size();
```

Đoạn này nên nằm trong service hoặc test với `chatMemory` đúng bean mà Advisor đang dùng. `afterCount` **không nhất thiết bằng `beforeCount + 2`**: cửa sổ có thể loại lượt cũ, có SYSTEM, hoặc lỗi khi lưu. Không log nguyên danh sách message chỉ để so count. Với dữ liệu giả, kiểm thêm role/text và thứ tự.

### 13.2. Hai lỗi khác nhau khi cùng có “memory rỗng”

**Lỗi A — ID thay đổi mỗi request:** repository có dữ liệu tại `conv-001` nhưng lần gọi sau dùng `conv-002`. Hệ thống hoạt động đúng theo key nhưng nghiệp vụ cấp ID sai.

**Lỗi B — ID đúng, repository/Advisor sai:** UI dùng `conv-001`, nhưng API tạo một `ChatClient` **không có Memory Advisor** hoặc một `InMemoryChatMemoryRepository` mới cho mỗi request. Khi đó việc thêm tham số đúng cũng **không làm history tự xuất hiện**.

Để phân biệt, test `chatMemory.get(canonicalId)` và ghi metadata tối thiểu: memory advisor có được gắn không, repository kind nào, số message trước/sau, tên môi trường/instance. Không đổ lỗi cho model nếu prompt chưa chứa context cần thiết.

## 14. Bảo mật: khóa đúng không có nghĩa là được phép đọc ID

Một sự cố nguy hiểm:

```text
Học viên A có conversationId C-A.
Học viên B lấy được C-A từ URL hoặc log.
Controller tin map do client gửi:
  {"chat_memory_conversation_id": "C-A"}
Controller truyền map này vào ChatClient.
Memory Advisor đọc/ghi memory C-A dưới request của B.
```

Hằng số `ChatMemory.CONVERSATION_ID` giải quyết **đúng tên khóa**, nhưng **không tự kiểm tra quyền sở hữu**.

### 14.1. Quy tắc server-side

1. **Xác thực** user/tenant từ cơ chế tin cậy, không từ một chuỗi được gửi tự do trong JSON.
2. Đọc `threadId`, kiểm **owner/ACL** trên bảng hội thoại.
3. Lấy **canonical conversation ID** do backend quản lý.
4. Truyền ID đó qua `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, canonicalId))`.
5. Không nhận map context tùy ý từ client rồi đưa vào `AdvisorSpec.params(...)`.
6. Nếu thread đang `DELETING/DELETED`, ngăn cả đọc, ghi và kết quả trả về muộn.
7. Tách `requestId`, `tenantId`, `documentScope` thành các field/keys có owner riêng, không ghi đè conversation ID.

### 14.2. Context keys của ứng dụng

```java
public final class LearningContextKeys {
    private LearningContextKeys() {}

    public static final String REQUEST_ID =
            "com.example.learning.trace.request_id";

    public static final String RETRIEVAL_SCOPE =
            "com.example.learning.retrieval.scope_id";
}
```

Những key `com.example.learning.*` là **do ứng dụng định nghĩa**, không phải tính năng tích hợp sẵn của Spring AI. Registry cho mỗi key nên ghi owner, kiểu dữ liệu, nơi được phép ghi và thời gian sống. Một key tên `"verified"` **không tự biến dữ liệu thành đã được xác minh**.

### 14.3. Nhận biết ghi đè context key

Đoạn sai:

```java
// RequestId khác conversationId, nên không được dùng chung key!
ChatClientRequest changed = request.mutate()
        .context(ChatMemory.CONVERSATION_ID, requestId)
        .build();
return chain.nextCall(changed);
```

Nếu `requestId` cũng là `String`, Memory Advisor có thể chấp nhận giá trị mà không báo sai kiểu, rồi **đọc một thread khác**. Đây là lý do phải kiểm tra **giá trị ID và quyền sở hữu**, không chỉ kiểm tra `context.containsKey(...)`.

Một custom Advisor tracing đúng hơn nên dùng:

```java
ChatClientRequest changed = request.mutate()
        .context(LearningContextKeys.REQUEST_ID, requestId)
        .build();
return chain.nextCall(changed);
```

Không đặt context vào field static hay `ThreadLocal` để chia sẻ giữa các request streaming. Dữ liệu có thể rò qua instance hoặc bị sai do scheduler/subscribe muộn.

## 15. Logging và observability mà không lộ hội thoại

Khi debug, việc gọi `System.out.println(request.context())` hoặc bật `SimpleLoggerAdvisor` không kiểm soát có thể đưa thông tin nhạy cảm vào log:

- ID chứa tên người dùng, tenant hoặc thông tin dễ định danh.
- Prompt đã nối memory, system instructions hoặc dữ liệu từ RAG.
- Tool arguments và thông tin nội bộ từ ChatClient context.
- Cached answer và các thông điệp lịch sử.

**Log tối thiểu thay vì log toàn bộ map:**

```java
Object value = request.context().get(ChatMemory.CONVERSATION_ID);

boolean present = value != null;
boolean validString = value instanceof String;
boolean nonBlank = value instanceof String s && !s.isBlank();

logger.debug(
        "memory_context present={} typeValid={} nonBlank={} advisor={}",
        present, validString, nonBlank, getName());
```

Đây là đoạn trong một custom Advisor có `logger` (SLF4J) và `getName()` đã định nghĩa. Không log nguyên `value` hoặc `String.valueOf(request.context())`. Nếu cần đối chiếu nhiều request mà không làm lộ ID, dùng trace ID ngẫu nhiên hoặc mã băm/HMAC có bảo vệ ở hệ thống quan sát.

### 15.1. Các thông số hỗ trợ điều tra

| Tín hiệu | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `conversationIdPresent` | Có key đúng trong Advisor context | Chưa chứng minh đúng owner |
| `conversationIdStringValid` | Giá trị đúng kiểu, không rỗng | Chưa chứng minh ID ổn định |
| `memoryAdvisorConfigured` | Có Memory Advisor trong ChatClient | Không chứng minh repository backend đúng |
| `memoryMessageCount` | Số message trong snapshot đang đọc | Không phải số token hay full history |
| `providerCalls` | Bao nhiêu lần model được gọi | Retry/stream có thể tăng số lần |
| `contextCollisionCount` | Custom Advisor phát hiện key bị ghi đè | Cần kiểm schema và thứ tự Advisor |
| `crossTenantAccessDeniedCount` | Backend từ chối scope không thuộc user | Chỉ log mã kết quả và metadata tối thiểu |
| `memoryRepositoryErrorCount` | Lỗi đọc/ghi storage | Không lưu raw exception chứa payload |

Với `SimpleLoggerAdvisor`, chỉ bật ở môi trường được phép và cấu hình callback lọc nội dung nhạy cảm nếu dùng để debug production. Không dựa vào việc tắt logging là đã có phân quyền ở storage.

## 16. Không sửa lỗi thiếu ID bằng cách phá tính nhất quán

Những cách “sửa nhanh” có thể làm bài chạy demo nhưng khiến hệ thống sai:

| Cách sửa sai | Hậu quả | Cách sửa đúng |
| --- | --- | --- |
| Gắn ID `"default"` cho mọi request | Trộn người dùng/tenant | Canonical ID per user/thread |
| Tạo UUID ở mỗi `ask()` | Không nhớ lượt trước | Lấy ID đã tồn tại từ thread |
| Bỏ Memory Advisor khỏi client | Hết exception nhưng hết memory | Cấp đúng param và giữ Advisor |
| Dán `conversationId` vào system prompt | Tốn token nhưng Advisor vẫn thiếu key | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID,id))` |
| Truyền map từ HTTP body thẳng vào AdvisorSpec | Rủi ro user chọn memory của người khác | Allowlists và authorization tại service |
| Tắt filter tenant của Vector Store | Retrieval có thể trả dữ liệu xuyên tenant | Kiểm metadata/ingestion/ID thật |
| Đổi `TOP_K` thành rất lớn | Chi phí tăng, vẫn không sửa thiếu conversation ID | Truyền đủ cả ID và TOP_K hợp lệ |
| Tăng `maxMessages` vô hạn | Prompt phình to và chi phí tăng | Sửa scope/Advisor trước, rồi tối ưu window |
| Dùng `try/catch` để nuốt `IllegalArgumentException` | Ẩn lỗi cấu hình và có thể trả sai kết quả | Fail fast với mã lỗi rõ ràng |
| Đặt ID trên singleton mutable field | Race giữa nhiều request | Per-request Advisor context |
| Gọi `ChatModel` hai lần để đối chiếu | Thêm phí và có thể ghi memory trùng | Fake model/test repository, một subscription |

**Lưu ý về retry:** `MessageChatMemoryAdvisor` có thể ghi USER trước khi model trả lời; nếu model lỗi rồi request được retry, USER có thể bị ghi trùng. Khắc phục bằng `requestId`/idempotency và điều phối theo `conversationId`, không bằng cách đổi conversation ID sau lỗi.

## 17. Runbook chẩn đoán lỗi trong dự án thật

Khi gặp một sự cố “chat không nhớ” hoặc lỗi runtime về conversation ID, hãy lần lượt kiểm tra **từ ngoài vào trong**:

### Bước 1 — Ghi nhận phiên bản Spring AI

Tại build file của dự án (do người học tự kiểm tra), xác định phiên bản `spring-ai-bom`, model starter, repository starter và phiên bản Spring Boot tương thích. Tránh trộn jar 1.x, 2.0.x và 2.1.x. Bài này mô tả API `ChatMemory` truyền thống trên 2.0.x; nếu đang dùng Session Memory 2.1.x, xem mục 19.

### Bước 2 — Phân loại lỗi

```text
COMPILE:
  cannot find symbol DEFAULT_CONVERSATION_ID / conversationId()
  → Migrate theo Upgrade Notes, không tạo default global.

RUNTIME:
  IllegalArgumentException khi Advisor chạy
  → Tìm .advisors(...param(ChatMemory.CONVERSATION_ID, id)).

NO ERROR, NO MEMORY:
  → Đối chiếu ID của hai lượt, Advisor chain, repository instance,
    memory window/TTL, storage persistence và prompt gửi model.

DATA LEAK:
  → Chặn endpoint, xác minh tenant/thread ownership,
    loại bỏ ID shared/ghi đè context, điều tra dữ liệu đã truy cập.
```

### Bước 3 — Xác nhận context ở đúng vị trí

Kiểm tra chính xác đoạn code gọi model:

```java
chatClient.prompt()
        .user(userQuestion)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

Nếu `ChatClient` có Memory Advisor, **đây là điều kiện phải xuất hiện trên từng đường gọi** (hoặc có cách cấu hình per-request tương đương, đã xác nhận được trong runtime context). Với `.stream()` cũng vậy.

### Bước 4 — Kiểm tra giá trị và tính ổn định

So sánh *một thread đã xác thực* qua hai request liên tiếp:

```text
request 1: threadId=T1, canonicalConversationId=C1
request 2: threadId=T1, canonicalConversationId=C1  (đúng)

request 2: threadId=T1, canonicalConversationId=C2  (sai, phải điều tra)
```

Khi debug, không log raw IDs; có thể ghi một fingerprint được bảo vệ hoặc so sánh trực tiếp bằng assertions trong test với dữ liệu giả.

### Bước 5 — Kiểm tra repository, Advisor và Vector Store

- Xác nhận chính instance `ChatMemory` nào được `MessageChatMemoryAdvisor` tham chiếu.
- Đọc `chatMemory.get(id)` sau một lượt đã hoàn tất; kiểm tra role, thứ tự và số message bằng fixture giả.
- Đọc `ChatMemoryRepository.findByConversationId(id)` nếu sở hữu đúng repository đó.
- Với `VectorStoreChatMemoryAdvisor`, xác minh **đúng index/namespace**, metadata `conversationId` và kết quả truy hồi, không dựa vào `ChatMemory.get` của một kho khác.
- Nếu deployment nhiều instance, xác định liệu mỗi instance đang dùng RAM riêng hay một repository persistent chung.

### Bước 6 — Chạy kiểm thử hồi quy

Bộ kiểm thử tối thiểu cần có:

| Test | Trạng thái mong đợi |
| --- | --- |
| Thiếu context key | Bị từ chối có chủ đích trước model call |
| Key `"conversationId"` sai | Không được hiểu là key memory |
| Key đúng + String ID hợp lệ | Gọi được model, memory lưu/truy xuất theo ID |
| Hai lượt cùng thread | Giữ **cùng** ID và đúng message gần đây |
| Hai thread khác nhau | Memory không trộn A/B |
| Hai tenant cùng tên thread | Backend cấp canonical ID khác và kiểm tra quyền |
| User B cố gọi conversation A | Bị chặn ở service, không chạm memory của A |
| Call và stream | Cả hai đều cấp đúng ID; lỗi reactive được bắt đúng điểm |
| Retry cùng lượt | Không tự tạo ID mới; tránh ghi trùng theo policy |
| Thread bị xóa trong khi stream chạy | Kết quả muộn không ghi lại history/memory/vector |

### Bước 7 — Khắc phục nguyên nhân và theo dõi

Nếu nguyên nhân là thiếu param, sửa tại **service dùng chung** và chạy tất cả đường call/stream. Nếu nguyên nhân là repository RAM hoặc ID thay đổi, cần sửa **lifecycle/identity**, không sửa bằng cách nhân thêm memory Advisor hoặc tăng số message.

Sau khắc phục, theo dõi số lỗi `IllegalArgumentException` liên quan context, tỷ lệ conversation ID không hợp lệ, số lượt có memory rỗng bất thường và số yêu cầu bị chặn vì ownership. Không log raw câu hỏi hoặc conversation IDs để thu metric.

## 18. Bài tập tình huống và đáp án gợi ý

**Tình huống:** Một trợ giảng học Spring AI có `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor` và một custom `TraceAdvisor`. Hai người dùng A/B thuộc tenant khác nhau dùng chung `ChatClient`. Trình duyệt có retry sau timeout.

Đoạn code ban đầu:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                VectorStoreChatMemoryAdvisor.builder(vectorStore).build())
        .build();

String answer = client.prompt()
        .system(s -> s.text("thread={thread}")
                .param("thread", threadId.toString()))
        .user(question)
        .advisors(a -> a
                .param("conversationId", UUID.randomUUID().toString())
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
        .call()
        .content();
```

### Câu hỏi

1. Có **bao nhiêu lỗi độc lập** liên quan conversation ID trong đoạn trên? Nêu từng lỗi.
2. Vì sao việc đưa `threadId` vào system prompt **không sửa** thiếu tham số ở Memory Advisor?
3. Sửa mã để lấy `conversationId` từ backend sau kiểm tra ownership và dùng đúng `ChatMemory.CONVERSATION_ID`.
4. `VectorStoreChatMemoryAdvisor.TOP_K` có thay thế `CONVERSATION_ID` không? Giải thích hai giá trị khác nhau ở đâu.
5. Khi frontend retry cùng lượt, có nên tạo UUID mới cho conversation ID không? Mã nào nên giữ nguyên, mã nào có thể thay đổi theo attempt?
6. Nếu một custom `TraceAdvisor` thêm `.context(ChatMemory.CONVERSATION_ID, requestId)`, exception có chắc chắn xuất hiện không? Nêu nguy cơ khi cả hai đều là String.
7. Lượt đầu A được lưu ở một `InMemoryChatMemoryRepository`; lượt tiếp theo đi sang instance Spring Boot khác và không nhớ. Đây có nhất thiết là lỗi context key không?
8. Viết hai test cho thiếu key và sai key `"conversationId"`. Trong cả hai, model có được gọi không?
9. Khi `stream().content()` chưa subscribe, `try/catch` bên ngoài đã chắc chắn bắt lỗi thiếu ID chưa? Test reactive nên kiểm tra thế nào?
10. Nếu key đúng nhưng trợ lý vẫn không nhớ, nêu bốn yếu tố khác phải kiểm tra ngoài ID.
11. Thiết kế một test hai tenant cùng dùng thread name `"lesson-1"` mà không thể đọc/ghi lẫn memory.
12. Khi user yêu cầu xóa hội thoại, `chatMemory.clear(id)` có tự xóa những vector documents được Advisor lưu không?
13. Một người cố dùng `ChatMemory.DEFAULT_CONVERSATION_ID` khi nâng lên 2.0.x; sửa bằng cách nào?
14. Nếu dự án chuyển sang Session Memory 2.1.x, có được giả định mọi exception/API đều giữ nguyên không?

### Đáp án đối chiếu

| Câu | Trọng tâm |
| --- | --- |
| 1 | Key `"conversationId"` sai, ID ngẫu nhiên mới mỗi lượt, thiếu canonical ID từ quyền sở hữu; prompt thread không có tác dụng với Advisor |
| 2 | Prompt template variables nằm trong prompt, không nằm trong Advisor context |
| 3 | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, canonicalId))` sau ownership check |
| 4 | `TOP_K` chọn số document; `CONVERSATION_ID` chọn scope hội thoại |
| 5 | Retry dùng lại conversation ID của thread và requestId của logical turn; attemptId có thể khác |
| 6 | Không chắc có exception; có thể đọc một memory sai hoặc rỗng nếu giá trị là String |
| 7 | Không; có thể do RAM của hai instance độc lập, cần repository chung |
| 8 | Memory Advisor từ chối thiếu key trước khi gọi model theo contract 2.0.x |
| 9 | Chưa chắc; lỗi có thể chỉ phát khi subscribe; dùng `StepVerifier` |
| 10 | Advisor lắp sai, backend/repository khác, maxMessages/TTL, storage restart, vector filter, model prompt... |
| 11 | Server cấp ID riêng theo tenant/user/thread và kiểm authorization |
| 12 | Không; cần quy trình xóa Vector Store riêng |
| 13 | Không có default ID trên 2.0.x; cấp ID explicit theo từng request |
| 14 | Không; Session Memory có API và trạng thái/exception riêng, phải đối chiếu version |

### Thử thách nâng cao: biến một incident thành test

Chọn một sự cố thực tế giả định:

```text
Sáng: call() hoạt động, nhớ đúng.
Chiều: stream() báo IllegalArgumentException.
Sau deploy: A nhớ, B không nhớ.
```

Hãy viết **ba giả thuyết có thể kiểm chứng**:

- Nhánh `stream()` quên truyền `ChatMemory.CONVERSATION_ID`.
- Load balancer điều hướng các lượt tới hai instance `InMemoryChatMemoryRepository` khác nhau.
- Service phía B dùng thread ID mới/không thuộc ownership do mapping sai.

Với từng giả thuyết, xác định **đúng một phép kiểm** và một giải pháp không đánh đổi khả năng cách ly người dùng.

## 19. Checklist cuối bài và tài liệu chính thức

### Checklist trước khi phát hành

- [ ] Đã xác định Spring AI version và dependency BOM/Advisor tương ứng.
- [ ] Memory Advisor thật sự có trong `ChatClient` dùng cho endpoint.
- [ ] Mỗi `call()` và `stream()` đều truyền `ChatMemory.CONVERSATION_ID`.
- [ ] Không dùng `"conversationId"`, `"threadId"` hay key tự đặt thay hằng số.
- [ ] Không nhầm `PromptSpec.param` với `AdvisorSpec.param`.
- [ ] ID không null/rỗng và có kiểu `String` theo API thực tế.
- [ ] ID được cấp/tra từ backend, **ổn định qua các lượt của cùng thread**.
- [ ] ID riêng theo tenant/user/thread; controller kiểm ownership.
- [ ] Không có fallback global `"default"` hoặc field mutable singleton chứa ID.
- [ ] Không dùng `requestId` hoặc `attemptId` thay conversation ID.
- [ ] Custom Advisor không ghi đè key `ChatMemory.CONVERSATION_ID`.
- [ ] Nếu dùng `VectorStoreChatMemoryAdvisor`, `TOP_K` được truyền riêng và index/filter đúng.
- [ ] Có test thiếu ID, sai key, đúng key, hai lượt cùng ID, hai ID độc lập.
- [ ] Có test streaming với một subscription và phân biệt completion/error/cancel.
- [ ] Có test repository/persistence và concurrency nếu triển khai nhiều instance.
- [ ] Logs/metrics không chứa prompt, raw history, credentials hoặc thông tin nhận dạng.
- [ ] Nếu nâng lên 2.1.x, đã xem Session Memory API/context keys thay vì copy y nguyên code 2.0.x.

### Tài liệu đối chiếu (Spring AI)

- [Spring AI 2.0 — Chat Memory: conversation ID bắt buộc và ví dụ ChatClient](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — Upgrade Notes: bỏ DEFAULT_CONVERSATION_ID, builder.conversationId và thay đổi getConversationId](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0.1 — Javadoc ChatMemory và hằng số CONVERSATION_ID](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemory.html)
- [Spring AI 2.0.1 — Javadoc BaseChatMemoryAdvisor](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/api/BaseChatMemoryAdvisor.html)
- [Spring AI 2.0 — ChatClient API: advisor parameters](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Advisors API: CallAdvisor/StreamAdvisor và context](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0.1 — Javadoc ChatClientRequest.Builder.context](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientRequest.Builder.html)
- [Spring AI 2.0.1 — Javadoc VectorStoreChatMemoryAdvisor và TOP_K](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.html)
- [Spring AI — Chat Memory hiện hành và lưu ý deprecation](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory: ChatClient context keys / SessionAdvisors.session](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Reactor — Reactive streams và subscribe](https://projectreactor.io/docs/core/release/reference/)
- [JUnit 5 — User Guide và assertions](https://junit.org/junit5/docs/current/user-guide/)

### Ghi chú phiên bản

Spring AI **2.0.x** dùng `ChatMemory.CONVERSATION_ID` và yêu cầu truyền ID rõ ràng với memory advisors. Từ Spring AI **2.1.0**, các API `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` truyền thống bị đánh dấu deprecated, hướng thay thế là **Session Memory**. `VectorStoreChatMemoryAdvisor` không nằm trong nhóm deprecated theo tài liệu hiện hành. Với Session Memory, `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY`/`SessionAdvisors.session(id)` và trạng thái lỗi khác cần được kiểm tra ở **đúng phiên bản**. Không mặc định các đoạn code, import và exception của hai nhánh có thể thay thế cho nhau.

**Kết luận:** Khi memory Advisor báo thiếu conversation ID, giải pháp là **đặt đúng khóa `ChatMemory.CONVERSATION_ID` vào Advisor context ở từng request, với một String ID ổn định và đã được xác minh quyền**, chứ không phải dán ID vào system prompt hoặc dùng một default chung. Nếu không có exception nhưng memory vẫn sai, hãy tách lỗi **scope/identity**, **đăng ký Advisor**, **repository**, **retrieval** và **lifecycle retry/streaming** để xử lý đúng nguyên nhân mà vẫn bảo vệ dữ liệu của từng học viên.




