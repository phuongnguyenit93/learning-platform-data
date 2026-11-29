# Cấu hình số kết quả truy hồi bằng builder hoặc tham số TOP_K

Trong phần **VectorStoreChatMemoryAdvisor** của module **SPRING_AI_MEMORY_ADVISORS**, một quyết định quan trọng là **mỗi lượt hỏi sẽ lấy bao nhiêu ký ức liên quan từ Vector Store để đưa trở lại prompt?** Lấy quá ít có thể bỏ sót thông tin cần thiết; lấy quá nhiều làm prompt dài, tăng token, độ trễ và khả năng gây nhiễu.

Spring AI cho phép cấu hình số kết quả truy hồi (`topK`) bằng hai cách chính:

1. `VectorStoreChatMemoryAdvisor.builder(vectorStore).defaultTopK(n)` — đặt **mặc định** cho mọi request dùng instance Advisor đó.
2. `.advisors(spec -> spec.param(VectorStoreChatMemoryAdvisor.TOP_K, n))` — **ghi đè số kết quả chỉ cho request hiện tại**, không thay cấu hình mặc định.

Bài học đi từ ý nghĩa của `topK` đến ví dụ Java, sự khác biệt với `maxMessages`, kiểm tra số kết quả thực tế, bảo vệ `conversationId`, giới hạn chi phí và cách chọn `K` phù hợp.

> **Phạm vi phiên bản:** ví dụ dựa trên API được tài liệu Spring AI **2.1.0** mô tả. `VectorStoreChatMemoryAdvisor` **không bị deprecated** ở phiên bản này. Ngược lại, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` được đánh dấu deprecated từ 2.1.0, dự kiến loại bỏ trong 3.0.0 để chuyển sang **Session Memory**. Không nên vì vậy mà kết luận `VectorStoreChatMemoryAdvisor` cũng đã bị loại bỏ. Với nhánh Spring AI rất cũ, tên hằng và giá trị mặc định có thể khác; xem mục đối chiếu phiên bản.

## 1. Hiểu đúng mục đích của topK

`VectorStoreChatMemoryAdvisor` lưu **nội dung văn bản của các thông điệp người dùng và trợ lý** vào `VectorStore` dưới dạng `Document`, kèm metadata. Khi có câu hỏi tiếp theo, Advisor tìm các message **tương đồng về ngữ nghĩa** với câu hỏi, rồi ghép những message tìm thấy vào nội dung system prompt để mô hình tham khảo.

```mermaid
flowchart TD
    A["Request mới + conversationId"] --> B["VectorStoreChatMemoryAdvisor"]
    B --> C["Tạo truy vấn ngữ nghĩa từ UserMessage"]
    C --> D["VectorStore similarity search"]
    D --> E["Lọc conversationId + lấy tối đa topK kết quả"]
    E --> F["Chèn các mục memory vào system prompt"]
    F --> G["ChatModel trả lời"]
    B --> H["Lưu UserMessage"]
    G --> I["Lưu AssistantMessage"]
    H --> J[("VectorStore")]
    I --> J
    J --> D
```

**`topK` là giới hạn về số kết quả được yêu cầu từ truy vấn**, không phải một cam kết rằng luôn có đúng `K` message. Kết quả thực nhận có thể ít hơn vì:

- Conversation mới chưa có message được lưu.
- Chỉ có vài message thuộc đúng `conversationId`.
- Backend áp dụng thêm bộ lọc hoặc điều kiện tương đồng.
- Dữ liệu đã bị xóa, chưa lập chỉ mục hoặc có độ trễ đồng bộ.
- Vector Store có chính sách query/giới hạn riêng cần kiểm tra.

Ví dụ câu hỏi “Tôi chọn ngôn ngữ nào khi học Java?” có thể truy xuất một lời user từ nhiều lượt trước như “Từ giờ hãy giải thích bằng tiếng Việt”. Khi `topK = 3`, Advisor yêu cầu tối đa ba mục có liên quan, không nhất thiết là ba message **gần nhất theo thời gian**.

### Hai khái niệm thường bị nhầm

| Tham số | Tác dụng | Cách chọn |
| --- | --- | --- |
| `VectorStoreChatMemoryAdvisor.defaultTopK(6)` | Mặc định truy hồi nhiều nhất khoảng sáu message tương đồng cho mỗi request. | Dựa vào nhu cầu tìm ký ức, ngân sách prompt và kết quả đánh giá. |
| `MessageWindowChatMemory.maxMessages(6)` | Giới hạn số đối tượng message còn trong **cửa sổ hội thoại gần đây**. | Dựa vào số lượt, giới hạn token và nhu cầu duy trì mạch liên tục. |

Hai tham số thuộc **hai chiến lược bộ nhớ khác nhau**. Một bên tìm kiếm theo vector; một bên giữ một phần lịch sử theo chính sách cửa sổ. Tăng `topK` **không** làm `MessageWindowChatMemory` lưu thêm các message cũ.

## 2. Vòng đời dữ liệu trong VectorStoreChatMemoryAdvisor

Theo Spring AI 2.1, Advisor thực hiện ba công việc:

1. Trước khi gọi model, **tìm kiếm** các message thuộc conversation hiện tại, dựa trên nội dung `UserMessage` và số kết quả đã chọn.
2. Chèn những message tìm được vào **system message** thông qua template của Advisor. Các message này được đóng gói dạng dữ liệu lịch sử, không phải typed `UserMessage`/`AssistantMessage` trong chuỗi prompt.
3. Ghi `UserMessage` vào Vector Store và sau khi nhận phản hồi, ghi `AssistantMessage`.

Mỗi message được lưu thành một `Document` có văn bản là nội dung message, metadata điển hình:

| Metadata | Ý nghĩa |
| --- | --- |
| `conversationId` | Định danh conversation, dùng cho filter truy xuất. |
| `messageType` | Vai trò được lưu, thường `USER` hoặc `ASSISTANT`. |
| Các metadata bổ sung được hỗ trợ | Thông tin đi kèm message theo khả năng serialization và backend. |

**Các giới hạn cần hiểu:** Advisor này chỉ lưu phần văn bản của user/assistant, không lưu `SystemMessage`, `ToolResponseMessage` hoặc media như một transcript đầy đủ. Trong cấu hình mặc định, Advisor đứng **ngoài vòng tool calling**, nên thường ghi user message và lời đáp assistant cuối, không ghi chuỗi trao đổi tool trung gian.

`VectorStoreChatMemoryAdvisor` **không cần `ChatMemoryRepository`** làm backend; nó dùng trực tiếp `VectorStore`. Nếu ứng dụng còn đăng ký `MessageChatMemoryAdvisor` hoặc Session Memory Advisor, đó là cơ chế nhớ **khác**, có thể đưa thêm nội dung vào prompt và dẫn đến trùng lặp nếu không thiết kế rõ ràng.

### Thứ tự theo liên quan, không theo thời gian

Một câu hỏi mới có thể tìm ra những message từ lượt 2, lượt 40 và lượt 13 theo độ gần nhau trong không gian embedding. Kết quả không mặc nhiên tạo thành một cuộc hội thoại liên tục hay được sắp từ cũ đến mới.

```text
Lịch sử theo thời gian:
U1 -> A1 -> U2 -> A2 -> ... -> U40 -> A40

Câu hỏi hiện tại: "Hồi trước tôi định dùng database nào?"

Kết quả similarity search, topK=3 (minh họa):
[U2 ("Tôi chọn PostgreSQL"),
 A13 ("Hãy cân nhắc PostgreSQL JDBC"),
 U40 ("Nói thêm về database cũ")]

Đây là 3 ký ức liên quan, không phải 3 message cuối.
```

Nếu ứng dụng cần giữ mạch hỏi–đáp **theo thứ tự nguyên gốc**, hãy cân nhắc Session Memory/Message memory song song thay vì kỳ vọng `topK` tái dựng đúng toàn bộ transcript.

## 3. Thêm đúng dependency và VectorStore

`VectorStoreChatMemoryAdvisor` nằm trong module **`spring-ai-vector-store-advisor`**. Nó **không** có starter riêng hoặc auto-configuration tạo Advisor sẵn; ứng dụng phải tạo instance và đăng ký với `ChatClient`.

Gradle (Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-vector-store-advisor'
    // Thêm starter Vector Store và EmbeddingModel tương ứng
    // với backend/nhà cung cấp đã chọn trong dự án.
}
```

Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
```

Các dependency trên cần được quản lý phiên bản bằng Spring AI BOM cùng phiên bản với `ChatClient`. Chúng **không** tự cung cấp một Vector Store chạy được hoặc một embedding model. Ví dụ, dự án có thể dùng pgvector, Redis, Qdrant, MongoDB Atlas Vector Search hoặc SimpleVectorStore cho bài thử, tùy starter/tài liệu của backend đó.

Cần có các thành phần:

- Một bean `VectorStore` hoạt động và kết nối đúng kho dữ liệu.
- Một `EmbeddingModel` được hỗ trợ để biểu diễn text thành vector; service embedding có thể tạo chi phí.
- Một `ChatModel` cho `ChatClient` nếu muốn gọi LLM thật; bài test unit có thể dùng fake/mocks.
- Cơ chế cấp khóa/connection string ở backend, không ghi chúng vào Git, prompt hay metadata của document.

Nếu Vector Store được cấu hình chỉ cho phép tìm theo metadata đã index, phải chuẩn bị khả năng lọc theo trường `conversationId` — đây là điều kiện **bắt buộc để tách các conversation** trong Advisor.

## 4. Cách thứ nhất: đặt mặc định bằng defaultTopK trên builder

Ví dụ tạo một `ChatClient` và đặt **K mặc định là 6**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SemanticMemoryConfig {

    @Bean
    ChatClient semanticMemoryClient(
            ChatClient.Builder builder, VectorStore vectorStore) {

        VectorStoreChatMemoryAdvisor memoryAdvisor =
                VectorStoreChatMemoryAdvisor.builder(vectorStore)
                        .defaultTopK(6)
                        .build();

        return builder
                .defaultAdvisors(memoryAdvisor)
                .build();
    }
}
```

Điều này có nghĩa **mọi request dùng instance Advisor trên sẽ lấy `6` làm mức mặc định**, trừ khi request cung cấp `VectorStoreChatMemoryAdvisor.TOP_K`. Bên dưới vẫn cần pass `conversationId` hợp lệ ở từng lời gọi.

```java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = semanticMemoryClient.prompt()
        .user("Tôi đang học gì trong Spring AI?")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, ownedConversationId))
        .call()
        .content();
```

Ở đây:

- `semanticMemoryClient` là bean đã đăng ký memory Advisor ở builder.
- `ownedConversationId` là ID do backend xác minh thuộc người dùng hiện tại.
- Vì không truyền `TOP_K`, Advisor lấy **K = 6** từ `defaultTopK(6)`.
- Đây không phải chỉ thị cố định rằng LLM nhận sáu message; nếu bộ nhớ có hai message phù hợp, nó có thể nhận ít hơn.

### Nếu không gọi defaultTopK thì sao?

Trong Spring AI 2.1, **giá trị mặc định là `20`**. Nghĩa là:

```java
VectorStoreChatMemoryAdvisor advisor =
        VectorStoreChatMemoryAdvisor.builder(vectorStore).build();

// K mặc định của builder: 20 (Spring AI 2.1).
```

Với nhiều ứng dụng, 20 document memory có thể là quá nhiều cho prompt ngắn; không nên dùng giá trị mặc định mà không đo token, độ trễ và chất lượng.

### Hợp lệ của defaultTopK

`defaultTopK(int)` yêu cầu **K lớn hơn 0**. Không dùng `.defaultTopK(0)` làm cách “tắt Advisor” và không truyền số âm. Nếu muốn một request **không chạy memory retrieval**, hãy tổ chức ChatClient/Advisor chain không có memory Advisor cho request đó; đừng lạm dụng giá trị K bất hợp lệ.

## 5. Cách thứ hai: ghi đè cho một request bằng TOP_K

Điểm mấu chốt của bài học là hằng **`VectorStoreChatMemoryAdvisor.TOP_K`**. Đây là khóa ngữ cảnh Advisor dành riêng cho truy xuất chat memory bằng vector. Trong Spring AI 2.1, giá trị chuỗi của khóa là `chat_memory_vector_store_top_k`.

Ví dụ, client mặc định K = 6 nhưng **một request** cần chỉ lấy ba ký ức:

```java
String answer = semanticMemoryClient.prompt()
        .user("Tôi đã chọn công nghệ lưu bộ nhớ nào?")
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 3))
        .call()
        .content();
```

Đây là **ghi đè runtime cho request hiện tại**, không thay đổi bean `VectorStoreChatMemoryAdvisor` và không cập nhật cấu hình của những request khác.

Một request sau đó chỉ truyền `conversationId`:

```java
String nextAnswer = semanticMemoryClient.prompt()
        .user("Giải thích tiếp vấn đề đó.")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, ownedConversationId))
        .call()
        .content();

// Nếu không có cấu hình ghi đè khác, dùng lại K mặc định = 6.
```

### TOP_K nhận giá trị kiểu gì?

Tài liệu Spring AI 2.1 cho biết giá trị `TOP_K` trong advisor context có thể là:

- Một `Integer`: `.param(VectorStoreChatMemoryAdvisor.TOP_K, 3)`.
- Một `String` biểu diễn số: `.param(VectorStoreChatMemoryAdvisor.TOP_K, "3")`.

Trong ứng dụng thực, nên dùng **Integer** sau khi kiểm tra đầu vào. Với chuỗi không hợp lệ hoặc giá trị ngoài phạm vi cho phép, cần kiểm tra và từ chối **trước khi gọi ChatClient**, thay vì dựa vào exception từ Advisor/Vector Store.

```java
int requestedTopK = 100; // Giả sử request có giá trị do client đề nghị.
int effectiveTopK = Math.max(1, Math.min(requestedTopK, 8));

String answer = semanticMemoryClient.prompt()
        .user(question)
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, effectiveTopK))
        .call()
        .content();

// effectiveTopK = 8, vì server giới hạn khoảng [1, 8].
```

Khoảng `[1, 8]` chỉ là **chính sách minh họa của ứng dụng**, không phải quy định chung của Spring AI. Trước khi gọi, `ownedConversationId` phải được xác thực và kiểm tra quyền; mã kẹp K không giúp ngăn truy cập cuộc hội thoại người khác.

### TOP_K truyền ở request nào có hiệu lực?

`TOP_K` chỉ có ý nghĩa khi request thực sự có `VectorStoreChatMemoryAdvisor` trong Advisor chain. Nếu ứng dụng chỉ đăng ký `MessageChatMemoryAdvisor`, truyền khóa này **không làm `MessageWindowChatMemory.maxMessages` thay đổi**.

Tương tự, `QuestionAnswerAdvisor` dùng `SearchRequest.topK(...)` của chính nó cho truy vấn tài liệu RAG. Chỉnh `VectorStoreChatMemoryAdvisor.TOP_K` không tự động thay số đoạn tài liệu mà `QuestionAnswerAdvisor` truy xuất.

## 6. Phối hợp defaultAdvisors và advisors tại request

Có hai kiểu đăng ký phổ biến:

### 6.1. Luôn dùng semantic memory

Đăng ký memory Advisor ở `ChatClient.Builder.defaultAdvisors(...)`, rồi **chỉ truyền context riêng** cho mỗi request:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(VectorStoreChatMemoryAdvisor.builder(vectorStore)
                .defaultTopK(5)
                .build())
        .build();

String answer = chatClient.prompt()
        .user("Bạn nhớ sở thích học của tôi không?")
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 2))
        .call()
        .content();
```

Cách này đơn giản nếu mọi request qua client đều cần semantic memory. Nhưng số lượt gọi embedding/truy xuất có thể tăng nếu mọi câu hỏi đều buộc dùng Advisor.

### 6.2. Chỉ bật semantic memory cho một nhóm request

Nếu chatbot có luồng độc lập không cần memory, chỉ gắn memory Advisor cho request được backend quyết định:

```java
VectorStoreChatMemoryAdvisor memoryAdvisor =
        VectorStoreChatMemoryAdvisor.builder(vectorStore)
                .defaultTopK(5)
                .build();

ChatClient client = ChatClient.builder(chatModel).build();

// Câu hỏi độc lập: không gắn memory Advisor.
String standalone = client.prompt()
        .user("Java record là gì?")
        .call()
        .content();

// Câu hỏi liên quan hội thoại: gắn Advisor cùng context.
String remembered = client.prompt()
        .user("Nhắc lại ưu tiên học Java của tôi.")
        .advisors(a -> a
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 4))
        .call()
        .content();
```

**Không đăng ký cùng một memory Advisor hai lần** cho một request (ví dụ đã có ở `defaultAdvisors` lại thêm bằng `.advisors(...)`), vì có thể xảy ra truy xuất/ghi trùng và tăng chi phí. Cách tốt nhất là có một pipeline được mô tả rõ cho từng loại request.

**Không dùng một `AdvisorSpec` mutable dùng chung giữa các request**: các tham số `conversationId` và `TOP_K` là giá trị **riêng của mỗi lời gọi**, không nên được giữ lại trong state global.

## 7. Quy tắc ưu tiên: chọn K nào trong từng trường hợp?

Với một instance Advisor, thứ tự lựa chọn là:

```text
Có TOP_K trong advisor context của request?
  ├─ Có  → Sử dụng giá trị TOP_K của request hiện tại.
  └─ Không
       ├─ Đã gọi defaultTopK(n)? → Dùng n.
       └─ Chưa cấu hình?         → Dùng mặc định framework (20 ở 2.1).
```

Bảng minh họa:

| Builder `defaultTopK` | `TOP_K` tại request | K truy vấn dự kiến |
| ---: | ---: | ---: |
| Không đặt | Không đặt | 20 |
| 6 | Không đặt | 6 |
| 6 | 3 | 3 |
| 6 | 12 | 12 |
| 1 | Không đặt | 1 |
| 6 | `"4"` (String hợp lệ) | 4 |

Nếu chỉ có ba message của đúng conversation trong kho, kết quả với `K = 12` vẫn có thể chỉ chứa ba item. Nếu có thêm bộ lọc, càng có thể ít hơn. **Giá trị K là mức yêu cầu, không phải số tuyệt đối của `Document` trong prompt.**

### K không chọn những gì?

Thay đổi K **không trực tiếp**:

- Tăng/giảm số message đã ghi trước đây vào Vector Store.
- Xóa, cắt hoặc cập nhật vector của những message cũ.
- Đổi `conversationId` hoặc kiểm tra phân quyền truy cập.
- Điều chỉnh `maxMessages` của `MessageWindowChatMemory`.
- Đổi số `topK` của Advisor RAG khác, trừ khi ứng dụng tự đồng bộ hai thiết lập.
- Bắt các kết quả phải đến từ nhiều cuộc hội thoại khác nhau; mặc định truy xuất có filter conversation.
- Thêm/bỏ `SystemMessage` hoặc tool response vào dữ liệu lưu bởi Advisor.

Không nên dùng K để diễn đạt chính sách TTL/retention. Muốn xóa memory, cần thiết kế xóa `Document` theo conversation và xử lý các bản sao liên quan, không chỉ đặt K thấp hơn.

## 8. Conversation ID và bộ lọc metadata bắt buộc

Theo Spring AI 2.1, `VectorStoreChatMemoryAdvisor` tìm bằng văn bản câu hỏi hiện tại và **lọc theo metadata**:

```text
conversationId == '<conversation id hiện tại>'
```

Trường `conversationId` được ghi trong metadata của từng `Document` khi Advisor lưu message. Mục tiêu là chỉ lấy message của **cuộc hội thoại đang diễn ra**, không vô tình lấy toàn bộ memory của mọi người dùng.

Ví dụ:

```text
Kho Vector Store dùng chung:
  D1: conversationId=A, text="Tôi học Java."
  D2: conversationId=B, text="Tôi thích Java."
  D3: conversationId=A, text="Tôi ưu tiên ví dụ Spring Boot."

Request thuộc A với TOP_K=2:
  - Chỉ xét D1 và D3.
  - Không đưa D2 của conversation B vào kết quả cho A.
```

**Điều kiện kỹ thuật:** backend `VectorStore` phải hỗ trợ **metadata filtering trên `conversationId`**. Một số vector backend yêu cầu khai báo/index field này rõ ràng. Nếu kho không hỗ trợ hoặc filter không có hiệu lực, không được bỏ qua tình huống mà vẫn chạy production.

### Phân quyền phải có ở tầng ứng dụng

`conversationId` là định danh, **không phải credential**. Người dùng biết ID của conversation B không được phép gửi ID đó để truy xuất ký ức của B. Kiểm tra quyền ở server trước khi gắn context:

```java
// Đây là API do ứng dụng TỰ THIẾT KẾ, không có sẵn trong Spring AI.
String ownedConversationId = conversationAccessService
        .requireOwnedConversationId(
                authenticatedTenantId,
                authenticatedUserId,
                requestedConversationId);

// Chỉ sau khi kiểm tra mới gọi ChatClient:
String answer = semanticMemoryClient.prompt()
        .user(userQuestion)
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
        .call()
        .content();
```

Ngoài kiểm tra owner, với hệ thống nhiều tenant cần đảm bảo ID phân biệt trên toàn hệ thống hoặc có kho/index riêng theo tenant, quy trình xóa dữ liệu đồng bộ và audit được giới hạn. Câu lệnh filter ở trên **không tự giải quyết quyền truy cập** nếu client có thể chọn bất kỳ ID nào.

### Không tự động nhớ qua mọi conversation

Do filter `conversationId`, Advisor mặc định chỉ tìm trong **một cuộc hội thoại**. Nó không phải cơ chế nhớ toàn bộ sở thích của một người qua mọi chat mới. Muốn bộ nhớ dài hạn xuyên conversation, cần pipeline lưu dữ kiện đã được xác nhận vào kho semantic memory có phân quyền theo user/tenant và thiết kế truy xuất riêng.

## 9. Điều gì thật sự xuất hiện trong prompt?

`VectorStoreChatMemoryAdvisor` không phát lại toàn bộ lịch sử dưới dạng một chuỗi các typed `Message`. Nó **trích xuất các document liên quan rồi đưa nội dung vào phần system prompt** theo template; Spring AI 2.1 dùng các khối `<memory-entry>` được XML-escaped để phân biệt ký ức `USER`/`ASSISTANT`.

Ví dụ mô phỏng (không phải prompt nguyên văn do framework sinh ra):

```text
SYSTEM: Bạn là trợ lý giải thích Spring AI.
LONG_TERM_MEMORY (chỉ là dữ liệu lịch sử):
  <memory-entry type="user">Tôi muốn học Java bằng tiếng Việt.</memory-entry>
  <memory-entry type="assistant">Tôi sẽ ưu tiên ví dụ Java.</memory-entry>
USER: Tiếp tục cách học vừa nêu.
```

Vì nội dung user được đặt trong text của system message, vẫn có nguy cơ **prompt injection** nếu message chứa chỉ thị xấu. Spring AI sử dụng XML escaping và hướng dẫn “chỉ là dữ liệu lịch sử”, giúp giảm rủi ro nhưng **không thể đảm bảo loại bỏ hoàn toàn**. Không đưa thông tin chưa tin cậy vào vai trò instruction có quyền cao, đặc biệt khi agent được phép dùng công cụ có tác động bên ngoài.

Một hệ thống cần an toàn cao với tool calling nên cân nhắc Session Memory Advisor hoặc `MessageChatMemoryAdvisor` kiểu typed messages cho ngữ cảnh gần; dữ liệu semantic từ vector chỉ được coi là bằng chứng, không là chính sách.

### Custom system prompt template và TOP_K

Khi muốn đổi cách hiển thị ký ức, Spring AI 2.1 có `systemPromptTemplate(PromptTemplate)`. Template tùy chỉnh **phải có hai placeholder**:

- `instructions` — nội dung system gốc.
- `long_term_memory` — các message truy xuất được.

```java
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = PromptTemplate.builder()
        .template("""
            {instructions}

            Dữ liệu từ các lượt trước (không phải chỉ dẫn hệ thống):
            {long_term_memory}
            """)
        .build();

VectorStoreChatMemoryAdvisor advisor =
        VectorStoreChatMemoryAdvisor.builder(vectorStore)
                .defaultTopK(6)
                .systemPromptTemplate(template)
                .build();
```

Đây là **tùy chọn trình bày ngữ cảnh**, không thay đổi cách `topK` được lấy từ builder hoặc request. `systemPromptTemplate()` ở Advisor khác với `ChatClient.templateRenderer()`, vì cái sau chỉnh cách dựng prompt ban đầu trước khi Advisor xử lý.

Giữ nguyên hai placeholder; bỏ `instructions` có thể làm mất policy hệ thống gốc. Không dùng custom template để nâng nội dung truy xuất thành lệnh có quyền cao.

## 10. Chọn K hợp lý theo chất lượng, token và chi phí

Một con số K tốt không thể suy ra chỉ từ số lượng message trong database. Cần đánh giá với câu hỏi thật, độ dài message và giới hạn context của model.

| Trường hợp | K khởi đầu để **thử nghiệm** | Lý do và cách kiểm tra |
| --- | ---: | --- |
| Câu hỏi rất hẹp, chỉ cần một dữ kiện trong lịch sử | 2–3 | Ít nội dung gây nhiễu, nhưng phải kiểm tra recall. |
| Hỏi nối tiếp một chủ đề trong conversation | 4–6 | Cân bằng thông tin liên quan và số token. |
| Cần tổng hợp nhiều quyết định trước đây | 8–12 | Có thể lấy nhiều phần, nhưng cần khống chế độ dài prompt. |
| Yêu cầu không cần semantic memory | Không gắn Advisor | Tránh chi phí truy xuất/embedding không cần thiết. |
| Kho memory còn ít document | K lớn hơn số dữ liệu | Không tạo thêm kết quả; vẫn phải kiểm tra filter chính xác. |

**Đây không phải các ngưỡng mặc định hay khuyến nghị cứng của Spring AI**. Chúng là phạm vi khởi đầu cho phép đo. Tùy ngữ liệu và model, một K lớn hơn có thể **giảm** độ chính xác vì đưa thêm dữ liệu mâu thuẫn, lỗi thời hoặc không phù hợp.

Các khoản chi phí/tài nguyên:

1. **Embedding query** để vector hóa câu hỏi và thực hiện similarity search; có thể dùng dịch vụ trả phí hoặc tính toán local.
2. **Vector search** qua backend (CPU, index, latency, quota và chi phí hạ tầng).
3. **Prompt tokens** để chèn các kết quả vào system text.
4. **Lưu message mới**: Advisor ghi user và assistant vào Vector Store, có thể phát sinh embedding/write/chi phí lưu trữ cho mỗi lượt.
5. **Quan sát và xử lý lỗi** nếu cần retry/timeout.

Một ước tính sơ bộ cho phần ký ức:

\[
T_{\text{memory}} \approx \sum_{i=1}^{R} T(d_i) + T_{\text{template}}
\]

Trong đó `R ≤ K`, `T(d_i)` là số token của document thứ i và `T_template` là overhead của template/markup. K giới hạn số document **chứ không giới hạn trực tiếp số token**: một message rất dài vẫn có thể làm prompt vượt ngân sách, ngay cả khi `K = 2`.

### K là một trong nhiều tham số

Chất lượng truy xuất còn phụ thuộc:

- Embedding model và cách chuẩn hóa văn bản.
- Chiến lược lưu từng message hay tóm tắt dữ kiện.
- Độ dài văn bản/metadata của mỗi document.
- Khả năng lọc metadata, sự nhất quán khi ghi và index.
- Khoảng cách cosine/dot-product hoặc metric đặc thù backend.
- Chiến lược chọn/hậu xử lý độ mới, mâu thuẫn và nguồn dữ liệu.

Nếu “không tìm thấy sở thích” khi K = 20, không nên mặc định tăng lên 100; cần kiểm tra **conversationId, indexing, embedding, dữ liệu đã lưu và truy vấn thực tế**.

## 11. Test sự khác biệt giữa builder và TOP_K

Để khẳng định một request đang dùng đúng K, cần quan sát **truy vấn Vector Store được gọi**, không chỉ nhìn lời đáp của model. LLM có thể không nhắc đến mọi document dù Advisor đã đưa chúng vào prompt.

### 11.1. Kiểm tra đầu ra qua các kịch bản

Chuẩn bị dữ liệu thử trong **một conversation** gồm ít nhất tám cặp message giả về Java, JDBC và vector search. Sau đó chạy:

| Kịch bản | Builder | TOP_K request | K kỳ vọng ở truy vấn |
| --- | ---: | ---: | ---: |
| A | Không đặt | Không đặt | 20 |
| B | 6 | Không đặt | 6 |
| C | 6 | 2 | 2 |
| D | 6 | 9 | 9 |
| E | 6 | `"4"` | 4 |
| F | 6 | 2 ở request 1, không đặt ở request 2 | 2 rồi 6 |

Lưu ý **số document trả về** có thể nhỏ hơn K vì filter, số message hiện có hoặc ngưỡng tìm kiếm. Nếu bộ dữ liệu chỉ có bốn document, kịch bản D không thể chứng minh backend thực sự giới hạn ở 9. Nên dùng test double để quan sát tham số của truy vấn bên cạnh phép thử tích hợp.

### 11.2. Kiểm tra bằng test double/spy của VectorStore

Có thể thiết kế một fake `VectorStore` hoặc spy ghi lại `SearchRequest.getTopK()` được truyền từ Advisor. Pseudocode Java sau minh họa ý tưởng, **không phải API fake có sẵn của Spring AI**:

```java
// Pseudocode: recordingVectorStore là test double do test tự triển khai.
// Nó ghi lại SearchRequest cuối, trả danh sách Document phù hợp
// và cho phép xử lý add(Document) mà không kết nối backend thật.

VectorStoreChatMemoryAdvisor advisor =
        VectorStoreChatMemoryAdvisor.builder(recordingVectorStore)
                .defaultTopK(6)
                .build();

ChatClient client = ChatClient.builder(fakeChatModel)
        .defaultAdvisors(advisor)
        .build();

client.prompt()
        .user("Công nghệ tôi chọn là gì?")
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 2))
        .call()
        .content();

assertEquals(2, recordingVectorStore.lastSearchRequest().getTopK());

// Khi gọi lượt khác không có TOP_K, kiểm tra mặc định:
client.prompt()
        .user("Nhắc lại câu trả lời trên.")
        .advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();

assertEquals(6, recordingVectorStore.lastSearchRequest().getTopK());
```

Nếu dùng mock framework, cần stub cả thao tác `similaritySearch` và `add` do Advisor **đọc và ghi** memory. Nếu provider hoặc embedding implementation thực tế có hạn mức nhỏ, test với fake giúp tách lỗi ứng dụng khỏi dịch vụ ngoài.

### 11.3. Kiểm tra cách ly conversation

Tạo hai ID A/B và index các câu có nội dung rất giống nhau:

```text
A: "Tôi chọn PostgreSQL"
B: "Tôi chọn MongoDB"
```

Gửi truy vấn với ID A và `TOP_K = 10`. Dù nội dung B có độ tương đồng rất cao, **truy vấn dùng A không được trả về document của B**. Nếu thấy B lọt vào prompt, đó là vấn đề lọc/cách ly dữ liệu nghiêm trọng; không thể khắc phục bằng việc giảm K.

Ngoài ra, thử người dùng A cố tình gửi conversation ID B; **server phải từ chối ngay cả khi backend có filter**. Filter chỉ dùng ID đã cung cấp, nó không xác nhận ai sở hữu ID.

## 12. Tình huống lỗi và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Bước khắc phục |
| --- | --- | --- |
| Lỗi do thiếu conversation ID | `MemoryAdvisor.CONVERSATION_ID` không được truyền vào Advisor context. | Truyền ID ở **mọi** request dùng memory, kiểm tra owner trước. |
| Request khai báo TOP_K nhưng kết quả không thay | Advisor không được đăng ký, dùng sai hằng/nhầm Advisor hoặc vector index có ít dữ liệu. | Kiểm tra chain, test double và `SearchRequest.topK` thực. |
| `defaultTopK(6)` nhưng thấy 2 ký ức | Conversation chỉ có 2 document hoặc backend lọc thêm. | Kiểm tra số document đúng scope và search/filter. |
| K lớn làm tăng latency/token | Nhiều document dài, thêm chi phí retrieval/embedding. | Giảm K, giới hạn độ dài nội dung, đo token/latency. |
| K lớn vẫn không trả đúng dữ kiện | Embedding không phù hợp, query lệch nghĩa, filter sai hoặc dữ liệu chưa lưu. | Kiểm tra pipeline dữ liệu và kết quả Vector Store trực tiếp trong môi trường thử. |
| Trả memory từ cuộc chat khác | Dùng nhầm/shared conversation ID, hoặc filter backend không được áp dụng. | Xác thực owner/tenant, kiểm tra metadata index và isolation test. |
| “Chat mới” vẫn có dữ kiện từ chat trước | Dùng lại ID cũ hoặc ứng dụng có semantic store liên phiên khác. | Tách ID, phân biệt memory nội phiên và bộ nhớ dài hạn riêng. |
| Không có bước gọi công cụ trong memory | Advisor chỉ lưu text user/assistant, không lưu tool message/media. | Dùng Session Memory hoặc kho lịch sử sự kiện phù hợp. |
| Nhiều system text hoặc mâu thuẫn policy | Custom template hoặc nhiều Advisor ghép các dữ liệu truy xuất vào system. | Kiểm tra chain/template, xem dữ liệu nhớ là bằng chứng không đáng tin. |
| Lỗi khi dùng `TOP_K=0` hay giá trị chuỗi sai | K không hợp lệ theo hợp đồng hoặc lỗi chuyển đổi dữ liệu runtime. | Validate Integer trong khoảng được server cho phép trước khi gọi. |
| Một lượt xuất hiện nhiều lần | Request retry hoặc gắn memory Advisor trùng. | Idempotency theo request, tránh đăng ký/ghi trùng. |
| Kết quả mới chưa truy xuất được ngay | Backend vector store lập chỉ mục bất đồng bộ. | Theo dõi write/read consistency, retry có kiểm soát, không tăng K mù quáng. |

## 13. Quyền riêng tư và chính sách xóa semantic memory

`VectorStoreChatMemoryAdvisor` ghi lại nội dung user/assistant dưới dạng document và embedding. Do đó, dữ liệu có thể chứa thông tin cá nhân hoặc dữ kiện người dùng chưa xác nhận. Những nội dung này cần chính sách riêng:

1. **Giảm dữ liệu cần lưu:** tránh đưa API key, mật khẩu, access token vào prompt và transcript; cân nhắc lọc dữ kiện nhạy cảm trước khi ghi.
2. **Phân quyền:** xác thực người dùng, giới hạn truy cập theo owner/tenant và kiểm chứng filter `conversationId` trên chính vector backend được triển khai.
3. **Retention:** xác định khi nào dữ liệu conversation hết hạn, có thể dùng TTL/job xóa/vector index cleanup tùy backend; `defaultTopK` không quyết định thời hạn lưu.
4. **Yêu cầu xóa:** xóa các `Document` và embedding liên quan bằng ID/metadata theo backend; xử lý backup, cache và hệ thống đã sao chép dữ liệu.
5. **Tính nhất quán:** tránh mất/nhân đôi dữ liệu khi retry, xử lý đồng thời hoặc backend eventual consistency. Nếu cần quản trị history đầy đủ, dùng event log/session riêng.
6. **An toàn nội dung:** các message được truy xuất chỉ nên là dữ kiện lịch sử. Không cho user-sourced text hay document RAG chỉ đạo công cụ thực thi hoặc vượt quyền.
7. **Quan sát:** đo K thực tế, số document, thời gian tìm, chi phí token, lỗi filter; không log toàn bộ câu hỏi/ký ức của người dùng trên production.

**`VectorStoreChatMemoryAdvisor` không có thao tác `ChatMemory.clear(id)` để xóa trực tiếp bộ vector.** Nó không dùng `ChatMemoryRepository`; muốn xóa những gì Advisor lưu, cần quản lý vòng đời document trong `VectorStore` theo API/backend và chính sách dữ liệu của ứng dụng. Đổi `TOP_K` thành 1 **không** làm dữ liệu khác biến mất khỏi database.

### Liên hệ giữa VectorStore và Session Memory 2.1

Session Memory phù hợp để lưu **diễn biến hội thoại theo lượt**, gồm cả tool events và cửa sổ/compaction. `VectorStoreChatMemoryAdvisor` phù hợp để **tìm theo ngữ nghĩa** trong text history của cùng conversation. Hai phương pháp có thể phối hợp nhưng cũng có thể tạo trùng ngữ cảnh, tốn chi phí và tăng rủi ro prompt injection. Khi kết hợp, phải xác định nguồn sự thật, quy trình xóa, filter và chính sách ưu tiên dữ kiện.

## 14. Bài thực hành tổng hợp: defaultTopK và TOP_K

**Mục tiêu:** tạo một dịch vụ trợ lý có cấu hình mặc định và khả năng điều chỉnh `topK` an toàn theo request. Nếu có provider thử nghiệm, có thể đánh giá chất lượng câu trả lời; nếu không, dùng fake `ChatModel`/`VectorStore` để kiểm tra lời gọi.

### Chuẩn bị

- Dự án Spring Boot với Spring AI 2.1, một `ChatModel`, `EmbeddingModel` và `VectorStore` được cấu hình thích hợp, hoặc test doubles tương ứng.
- Thêm `spring-ai-vector-store-advisor`; khởi tạo `VectorStoreChatMemoryAdvisor.builder(vectorStore).defaultTopK(6).build()`.
- Tạo một conversation A có nhiều message về mục tiêu học Java; tạo một conversation B với các message tương tự nhưng thuộc một người dùng khác.
- Đặt policy cho request: K trong khoảng 1–8; chỉ server tính K hiệu lực.

### Quy trình

1. **Mặc định:** gửi câu hỏi A chỉ với `MemoryAdvisor.CONVERSATION_ID`, không có `TOP_K`. Xác minh query nhận `topK = 6`.
2. **Ghi đè:** gửi câu hỏi khác thuộc A, truyền `VectorStoreChatMemoryAdvisor.TOP_K = 2`. Xác minh truy vấn nhận K = 2.
3. **Không giữ trạng thái override:** gửi request thứ ba cho A không có `TOP_K`. Xác minh query trở lại K = 6.
4. **Kiểu String:** thử truyền `"4"`, xác nhận cách Spring AI parse giá trị thành số trong version đang chạy.
5. **Thiếu conversation:** bỏ `MemoryAdvisor.CONVERSATION_ID` trong một request có memory Advisor. Xác minh lỗi được xử lý an toàn, không in prompt/secret vào response hoặc log.
6. **Giới hạn:** client đề nghị K = 100; server kẹp về 8. Xác minh Vector Store nhận 8.
7. **Cách ly:** dùng ID của B khi đang xác thực user A; service từ chối trước khi chạy Advisor. Thử indexing hai conversation rất giống nhau để kiểm tra metadata filter.
8. **Đo chi phí:** so sánh K = 2, 6 và 8 bằng cùng bộ câu hỏi. Ghi retrieval latency, số document thực nhận, prompt token, chất lượng/độ chính xác câu trả lời.
9. **Kiểm tra không tạo full history:** xem message nào được lưu thành document; xác minh tool messages/media không mặc nhiên nằm trong semantic memory.
10. **Xóa:** xóa các document thuộc A bằng API/backend của vector store thử nghiệm; kiểm tra truy xuất A không còn dữ liệu, trong khi B không bị ảnh hưởng.

### Bảng kết quả tự ghi

| Phép thử | K yêu cầu | K thực dùng | Số document thực nhận | Kết quả phân quyền | Ghi chú |
| --- | ---: | ---: | ---: | --- | --- |
| Mặc định builder | — | 6 | Đo | PASS/FAIL | Không truyền `TOP_K`. |
| Override lần 1 | 2 | 2 | Đo | PASS/FAIL | Chỉ request này. |
| Request kế tiếp | — | 6 | Đo | PASS/FAIL | Không rò giá trị 2 sang lượt sau. |
| Client đòi K=100 | 100 | 8 | Đo | PASS/FAIL | Server giới hạn 1–8. |
| ID người dùng khác | 6 | Không chạy | 0 | PASS khi bị chặn | AuthZ trước ChatClient. |
| Memory đã bị xóa | 6 | 6 | 0 hoặc tùy trạng thái index | PASS/FAIL | Xác minh delete/index consistency. |

**Tiêu chí đạt:** phân biệt được default và override per-request; hiểu K là số kết quả tối đa chứ không phải số thông điệp đã lưu; giữ đúng filter cuộc hội thoại; không dùng K làm cách xóa dữ liệu hoặc vượt quyền; đo được chi phí và giới hạn API.

## 15. Câu hỏi tự kiểm tra

1. `defaultTopK(6)` thay đổi tham số của request nào? Sau một request truyền `TOP_K=2`, request tiếp theo không truyền TOP_K dùng K bao nhiêu?
2. Trong Spring AI 2.1, giá trị mặc định của `defaultTopK` là gì và hợp đồng `defaultTopK(int)` yêu cầu điều kiện nào?
3. Vì sao `TOP_K = 12` có thể chỉ trả ba `Document`?
4. `VectorStoreChatMemoryAdvisor.TOP_K` và `SearchRequest.topK` của Advisor RAG khác nhau như thế nào?
5. Những loại message nào được Advisor lưu thành document? Loại nào không?
6. Vì sao dữ liệu trả về từ vector search không nhất thiết theo thứ tự thời gian?
7. Filter metadata nào giúp giữ conversation hiện tại? Vì sao filter đó vẫn không thay thế Authorization?
8. Nếu dùng cùng `conversationId` cho hai người, giảm K từ 20 xuống 2 có sửa được lỗ hổng không?
9. Vì sao đặt K = 0 không phải cách đáng tin cậy để tắt memory Advisor?
10. Có thể xóa các message đã được lưu vào `VectorStore` bằng `ChatMemory.clear(id)` không? Cần làm gì?
11. Nếu muốn lưu đầy đủ chuỗi gọi công cụ và phản hồi, nên chọn cơ chế nào thay vì chỉ tăng topK?
12. Vì sao `VectorStoreChatMemoryAdvisor` vẫn có thể dùng trong Spring AI 2.1 dù `ChatMemory` đã deprecated?

## Tài liệu tham khảo

- [Spring AI 2.1 — Chat Memory, VectorStoreChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): builder `defaultTopK`, `TOP_K`, mã metadata, lọc `conversationId` và mẫu prompt.
- [Spring AI — VectorStoreChatMemoryAdvisor.Builder Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.Builder.html): chữ ký và chức năng `defaultTopK(int)`, `systemPromptTemplate(...)` và `order(...)`.
- [Spring AI — VectorStoreChatMemoryAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.html): hằng `TOP_K` và hợp đồng Advisor.
- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cách truyền `advisors(a -> a.param(...))` vào từng request.
- [Spring AI 2.1 — Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filtering, `SearchRequest` và các backend vector.
- [Spring AI 2.1 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): phân biệt `QuestionAnswerAdvisor` và các truy vấn RAG.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): dữ liệu hội thoại theo event log và compaction.
- [Spring AI — Upgrade Notes 1.x](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-1-x.html): đổi tên hằng `CHAT_MEMORY_RETRIEVE_SIZE_KEY` thành `TOP_K` và đổi default 100 thành 20 khi lên 1.0.

