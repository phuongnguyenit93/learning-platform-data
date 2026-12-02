# Phân biệt ChatMemoryRepository với VectorStore

## 1. Vì sao phải phân biệt hai loại bộ nhớ?

Trong một chatbot nhiều lượt, có ít nhất hai nhu cầu khác nhau:

1. **Tiếp tục đúng cuộc hội thoại đang diễn ra.** Khi người dùng nói “hãy giải thích kỹ hơn ý thứ hai”, ứng dụng cần biết những câu trước, ai đã nói, và chúng xuất hiện theo thứ tự nào.
2. **Nhớ lại chi tiết có liên quan ở xa trong quá khứ.** Sau nhiều ngày, người dùng hỏi “hãy trình bày như cách tôi thích” và ứng dụng muốn tìm lại thông tin “thích ví dụ Java ngắn” dù lời nhắn đó không còn nằm trong cửa sổ gần nhất.

Spring AI hỗ trợ hai cách xử lý tương ứng, nhưng chúng **không tương đương và không nên thay thế cho nhau một cách máy móc**:

- `ChatMemoryRepository` lưu và đọc các đối tượng `Message` theo **`conversationId`**, phục vụ `ChatMemory` và chuỗi advisor quản lý hội thoại.
- `VectorStore` lưu các `Document` cùng biểu diễn vector (**embedding**) và tìm lại tài liệu tương tự về **ngữ nghĩa**, phục vụ retrieval, RAG hoặc ký ức dài hạn.

Đây là bài học của chương **Bộ nhớ ngữ nghĩa**, trong module **SPRING_AI_MEMORY_ADVISORS**. Sau khi học xong, bạn có thể:

- Phân tích được dữ liệu, khóa truy vấn, thứ tự và tính đầy đủ của hai kho.
- Viết ví dụ Java ghi/đọc `ChatMemoryRepository` và thêm/tìm `Document` bằng `VectorStore`.
- Phân biệt `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor` và `QuestionAnswerAdvisor`.
- Kết hợp ngữ cảnh hội thoại gần với ký ức ngữ nghĩa xa, kiểm soát quyền riêng tư, token, chi phí, dữ liệu lỗi thời và tính nhất quán.
- Thiết kế phép thử để phát hiện trùng dữ liệu, lẫn tenant, mất thứ tự, thiếu message và truy xuất sai.

**Lưu ý phiên bản:** Các ví dụ `ChatMemory` thuộc Spring AI 1.1.x/2.0.x. Từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các repository chat memory tích hợp bị đánh dấu *deprecated*, dự kiến bỏ ở 3.0.0. Dự án mới được khuyến nghị dùng **Session Memory**. Ngược lại, theo tài liệu 2.1.0, **`VectorStoreChatMemoryAdvisor` không bị deprecated**. Hai quyết định này độc lập: có thể chuyển hội thoại ngắn hạn sang Session Memory trong khi vẫn dùng Vector Store cho truy xuất ngữ nghĩa.

## 2. So sánh nhanh: dữ liệu được lưu và được tìm lại

| Tiêu chí | `ChatMemoryRepository` | `VectorStore` |
| --- | --- | --- |
| Dữ liệu chính | `List<Message>`: `UserMessage`, `AssistantMessage`, `SystemMessage`, có thể có tool messages tùy backend | `Document` gồm text, metadata, ID và vector embedding |
| Mục đích | Khôi phục **ngữ cảnh hội thoại có vai trò và thứ tự** | Tìm **nội dung liên quan về nghĩa** với câu hỏi |
| Khóa truy vấn thông thường | `conversationId` | Văn bản truy vấn (được embed), `topK`, ngưỡng similarity, bộ lọc metadata |
| Kiểu kết quả | Danh sách `Message` thuộc ID, theo thứ tự hội thoại | Danh sách `Document` phù hợp, thường được xếp theo điểm tương đồng |
| Lưu role/quan hệ lượt | Có kiểu message; khả năng bảo toàn tool/media tùy repository | Không tự đảm bảo role, thứ tự, quan hệ tool-call; chỉ có nếu tự đưa vào metadata/schema |
| Khôi phục toàn bộ lịch sử | **Không mặc nhiên:** `MessageWindowChatMemory` có thể cắt bỏ lượt cũ | **Không:** `topK` chỉ lấy một số tài liệu gần nghĩa, không đảm bảo đủ từng lượt |
| Cần `EmbeddingModel` | Không cần để ghi/đọc message thông thường | Thường cần để tạo vector và embed câu hỏi khi truy vấn bằng text |
| Tìm câu “tương tự về ý” | Không phải API chuẩn của repository | Là năng lực chính của similarity search |
| Mức độ ổn định kết quả | Với dữ liệu và ID không đổi, đọc danh sách có cấu trúc đã lưu | Phụ thuộc embedding, nội dung index, thuật toán, filter và tham số tìm kiếm |
| Chi phí điển hình | Dung lượng lưu message, I/O đọc/ghi, số token khi gửi lịch sử cho LLM | Tạo embedding, index, tìm kiếm, lưu vector và token khi đưa đoạn truy xuất vào prompt |
| Bảo mật | Bảo vệ conversation ID và thao tác repository | Bảo vệ metadata, namespace/index, bộ lọc tenant/owner và quyền truy xuất |

**Kết luận cốt lõi:** `ChatMemoryRepository` trả lời “các thông điệp nào được giữ cho cuộc hội thoại X, theo thứ tự gì?”; `VectorStore` trả lời “các đoạn dữ liệu nào trong phạm vi được phép gần nghĩa nhất với câu hỏi Q?”. Nếu người dùng yêu cầu liệt kê **nguyên văn toàn bộ** cuộc trò chuyện, phải dùng một kho lịch sử đầy đủ hoặc event log; không nên suy ra điều đó từ một trong hai API trên.

## 3. Hai luồng dữ liệu khác nhau

```mermaid
flowchart TD
    U["User gửi câu hỏi mới + conversationId"] --> C["ChatClient"]
    C --> MA["MessageChatMemoryAdvisor"]
    MA --> CM["ChatMemory / MessageWindowChatMemory"]
    CM --> CR[("ChatMemoryRepository")]
    CR -->|"List<Message> có role + thứ tự"| MA
    C --> VR["VectorStoreChatMemoryAdvisor hoặc RAG advisor"]
    VR --> VS[("VectorStore: Document + embedding")]
    VS -->|"Top-K đoạn gần nghĩa, có lọc"| VR
    MA --> P["Prompt đưa đến ChatModel"]
    VR --> P
    P --> L["LLM"]
```

Đây là **sơ đồ khái niệm**, không ấn định thứ tự advisor khi cả hai cùng được đăng ký. Thứ tự thực tế do `getOrder()` và phiên bản Spring AI quyết định. Mỗi advisor có thể sửa prompt ở vị trí khác nhau. Không nhất thiết phải bật cả hai advisor: nhu cầu của hệ thống sẽ quyết định có dùng kết hợp hay không.

### Ví dụ một cuộc hội thoại

```text
Ngày 1 — Conversation A:
USER: Tôi học Java và thích câu trả lời có ví dụ code ngắn.
ASSISTANT: Mình sẽ dùng ví dụ Java ngắn.

Ngày 2 — Conversation B:
USER: Bạn có thể giải thích về ChatMemory không?
ASSISTANT: ChatMemory quản lý ngữ cảnh hội thoại.

Ngày 3 — Conversation C:
USER: Hãy giải thích Vector Store theo phong cách tôi thích.
```

Nếu chỉ có `ChatMemoryRepository` theo conversation C, ứng dụng **không tự đọc** conversation A. Nếu có semantic memory chứa một bản ghi đáng tin cậy kiểu “người học thích ví dụ code Java ngắn” và có phạm vi người dùng phù hợp, `VectorStore` có thể truy tìm lại dữ liệu đó. Nhưng nếu truy vấn là “câu trả lời thứ ba hôm qua chính xác là gì?”, similarity search không đảm bảo tái hiện được vị trí hoặc câu chữ chính xác như một kho lịch sử.

## 4. Cách `ChatMemoryRepository` hoạt động

Interface `ChatMemoryRepository` cung cấp những thao tác cơ bản:

```java
List<Message> history = repository.findByConversationId(conversationId);

repository.saveAll(conversationId, messages);

repository.deleteByConversationId(conversationId);
```

Mỗi message có **vai trò** (`MessageType`), nội dung và metadata. `MessageChatMemoryAdvisor` có thể lấy danh sách này thông qua `ChatMemory` rồi đưa vào prompt như những `Message` riêng biệt, thay vì nối tất cả thành một đoạn văn.

Với `MessageWindowChatMemory`:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

`maxMessages(6)` là **giới hạn số message trong cửa sổ**, không phải sáu lượt, sáu nghìn token hay lịch sử vĩnh viễn. Theo tài liệu Spring AI 2.1.0, khi cần cắt bớt, `MessageWindowChatMemory` cố giữ `SystemMessage` và loại các lượt cũ theo **ranh giới lượt**, nên kết quả có thể chứa ít hơn đúng sáu message.

**Chú ý `saveAll`:** Phương thức ghi **snapshot toàn bộ danh sách** của một conversation, không phải lệnh append một message. Nếu danh sách cũ là `[U1, A1]` nhưng ứng dụng ghi `saveAll(id, [U2])`, dữ liệu cũ có thể bị thay bởi `[U2]`. Khi dùng `ChatClient` với memory advisor, nên để `ChatMemory` quản lý thêm/cắt message.

### Ví dụ xác nhận role và thứ tự, không cần LLM

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();
String id = "lesson-semantic-001";

repository.saveAll(id, List.of(
        new UserMessage("Tôi thích ví dụ Java ngắn."),
        new AssistantMessage("Được, mình sẽ diễn giải ngắn gọn."),
        new UserMessage("ChatMemory lưu gì?")
));

List<Message> exact = repository.findByConversationId(id);
for (Message message : exact) {
    System.out.println(message.getMessageType() + ": " + message.getText());
}
```

Danh sách dự kiến theo thứ tự `USER → ASSISTANT → USER`. Đoạn code ghi trực tiếp vào repository **một lần** để minh họa kiểu dữ liệu. Khi áp dụng chính sách cửa sổ, hãy dùng `ChatMemory.add/get/clear` thay vì tự thay snapshot mỗi lượt.

Kho `InMemoryChatMemoryRepository` nằm trong RAM của tiến trình Java; mất khi restart và không chia sẻ giữa các pod. Có thể dùng JDBC, Redis, Neo4j, Cassandra hoặc MongoDB tùy nhu cầu và giới hạn kiểu message; không phải mọi repository cũ đều lưu được tool-call và tool-response. Nếu cần lưu lịch sử có cấu trúc và đầy đủ qua restart ở nhánh 2.1.0+, cân nhắc **Session Memory với JDBC Session Repository**.

## 5. Cách `VectorStore` hoạt động

Một `VectorStore` làm việc với `Document`, không phải `Message`. Khi thêm tài liệu dạng text, ứng dụng hoặc backend sử dụng một `EmbeddingModel` để biến text thành vector số. Khi tìm kiếm, câu hỏi cũng được biểu diễn trong cùng không gian embedding; hệ thống chọn những vector gần nhất, thường gọi là **similarity search**.

```mermaid
flowchart LR
    A["Thông tin đáng nhớ (Document)"] --> E["EmbeddingModel"]
    E --> I[("VectorStore: text, metadata, embedding")]
    Q["Câu hỏi mới"] --> EQ["Embedding của câu hỏi"]
    EQ --> S["Similarity search + metadata filter"]
    I --> S
    S --> K["Top-K Document phù hợp"]
    K --> P["Chỉ chọn đoạn cần thiết cho prompt"]
```

Những thành phần quan trọng:

- **`Document.text`:** Nội dung được đưa vào index, ví dụ “Người học thích ví dụ Java ngắn”. Không nhất thiết là toàn bộ transcript.
- **`Document.metadata`:** Các trường như `tenantId`, `ownerSubject`, `conversationId`, `source`, `createdAt`, `expiresAt`. Đây là dữ liệu nghiệp vụ ứng dụng tự gắn; metadata không tự xác thực người dùng.
- **Embedding:** Mảng số biểu diễn nội dung. Chất lượng truy xuất phụ thuộc embedding model, ngôn ngữ, cách làm sạch/chia đoạn và dữ liệu đầu vào.
- **`topK`:** Số kết quả tối đa lấy từ kho, không phải cam kết sẽ tìm đúng K thông tin cần thiết.
- **`similarityThreshold`:** Ngưỡng điểm tương đồng (hành vi/độ đo phụ thuộc backend); đặt quá cao có thể không tìm thấy, quá thấp có thể tăng nhiễu.
- **`filterExpression`:** Giới hạn phạm vi tìm theo metadata. Bộ lọc phân quyền phải được máy chủ xây từ danh tính đáng tin cậy, **không** lấy nguyên văn từ prompt của người dùng.

### Ví dụ thêm ký ức dạng Document

Ví dụ sau giả định ứng dụng đã inject được một bean `VectorStore` với `EmbeddingModel` và backend tương thích. Nó không cần gọi LLM, nhưng **có thể gọi embedding provider** lúc `add` và `similaritySearch`.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public String rememberPreference(
        VectorStore vectorStore, String tenantId, String ownerSubject) {

    Document memory = Document.builder()
            .text("Người học ưu tiên lời giải thích có ví dụ Java ngắn.")
            .metadata("tenantId", tenantId)
            .metadata("ownerSubject", ownerSubject)
            .metadata("kind", "learning-preference")
            .metadata("source", "user-confirmed")
            .build();

    vectorStore.add(List.of(memory));
    return memory.getId(); // giữ ID để xóa hoặc cập nhật về sau
}
```

Đây là **một phương thức ví dụ đặt trong class ứng dụng**, không phải chương trình Java độc lập. Dữ liệu nhớ là một **sở thích đã xác nhận**; thực tế nên yêu cầu người dùng cho phép ghi bộ nhớ dài hạn, tránh lưu nguyên mật khẩu, token, số thẻ, dữ liệu sức khỏe hoặc toàn bộ cuộc hội thoại không cần thiết.

### Ví dụ truy xuất ký ức có phân vùng tenant và chủ sở hữu

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public List<Document> findMyMemories(
        VectorStore vectorStore,
        String tenantId, String ownerSubject, String question) {

    var b = new FilterExpressionBuilder();
    var scope = b.and(
            b.eq("tenantId", tenantId),
            b.eq("ownerSubject", ownerSubject)).build();

    SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(3)
            .similarityThreshold(0.70d)
            .filterExpression(scope)
            .build();

    return vectorStore.similaritySearch(request);
}
```

`tenantId` và `ownerSubject` trong ví dụ phải đến từ **principal đã xác thực và kiểm tra quyền trên server**. Kết quả có thể rỗng, và thứ tự kết quả biểu thị **độ tương đồng**, không phải thứ tự ngày giờ. Giá trị `0.70` chỉ minh họa; cần đánh giá trên dữ liệu thật và đúng vector backend. Không tự nối ID tùy ý vào chuỗi biểu thức lọc nếu có thể dùng DSL `FilterExpressionBuilder`.

Nếu muốn chỉ tìm trong **một conversation**, thêm điều kiện `conversationId` (đã được xác thực quyền) vào metadata và filter. Nếu muốn nhớ sở thích người dùng **qua nhiều conversation**, phạm vi `tenant + owner` có thể là lựa chọn phù hợp hơn; không giới hạn nhầm chỉ một conversation rồi kết luận vector memory “quên” sở thích cũ.

## 6. Đối chứng: cùng dữ liệu nhưng hai truy vấn khác nhau

Giả sử người dùng A có dữ liệu thử nghiệm:

```text
Conversation abc-1:
  U1: Tôi thích ví dụ Java ngắn.
  A1: Tôi sẽ trả lời theo phong cách đó.
  U2: Hôm nay giải thích về ChatMemory.
  A2: ChatMemory giúp quản lý ngữ cảnh.

Vector memory của user A:
  D1: Người học ưu tiên ví dụ code Java ngắn.
  D2: Người học đang quan tâm Spring AI.
```

| Câu hỏi / thao tác | ChatMemoryRepository | VectorStore |
| --- | --- | --- |
| “Đọc lại hai lượt đầu của `abc-1`” | Phù hợp nếu các lượt vẫn còn trong snapshot; có role/thứ tự | Không bảo đảm tìm đủ đúng hai lượt, kể cả nếu đã index chúng |
| “Tôi thích kiểu giải thích nào?” | Chỉ đọc được nếu thông tin đó còn trong memory được lấy theo ID | Có thể tìm D1 theo gần nghĩa, dù câu hỏi không trùng từ |
| “Câu nói ngay trước câu hỏi này là gì?” | Dùng danh sách có thứ tự | Không suy ra vị trí “ngay trước” từ điểm similarity |
| “Liệt kê mọi tool call cùng ID và result theo thứ tự” | Phụ thuộc repository và advisor có lưu tool transcript | Không phải công dụng mặc định của vector similarity |
| “Tìm thông tin có nghĩa tương tự ở conversation khác của cùng user” | Không tự duyệt và tìm nghĩa trên mọi ID | Có thể làm nếu index chứa dữ liệu và filter owner/tenant đúng |
| “Xóa ký ức D1 theo yêu cầu người dùng” | Xóa chat snapshot bằng `clear` không tự xóa D1 | Xóa Document theo ID trong vector store và xử lý cache/backup riêng |

**Không cần kỳ vọng rằng VectorStore sẽ chọn D1 trước D2 trong mọi lần chạy.** Embedding model, thuật toán nearest-neighbor, điểm similarity và ngôn ngữ đầu vào có thể làm kết quả khác nhau. Tính “có liên quan” không đồng nghĩa tính “đúng, đủ và còn hiệu lực”.

## 7. Ba advisor dễ bị nhầm

Khi tích hợp vào `ChatClient`, không nên nhầm bản thân kho dữ liệu với advisor đọc/ghi dữ liệu đó.

| Advisor | Đầu vào lưu trữ | Thông tin bổ sung vào prompt | Phù hợp cho |
| --- | --- | --- | --- |
| `MessageChatMemoryAdvisor` | `ChatMemory` → `ChatMemoryRepository` | Các `Message` có role, theo thứ tự | Hội thoại gần, nhắc lại câu trước, quan hệ lượt |
| `VectorStoreChatMemoryAdvisor` | `VectorStore` | Những ký ức hội thoại gần nghĩa được **đưa vào system text** dưới dạng văn bản có cấu trúc | Tìm lại ký ức text liên quan thay vì nạp cả transcript |
| `QuestionAnswerAdvisor` | `VectorStore` chứa tài liệu tri thức | Các `Document` RAG liên quan được chèn vào ngữ cảnh câu hỏi | Hỏi đáp dựa trên tài liệu sản phẩm, quy định hoặc cơ sở tri thức |

`VectorStoreChatMemoryAdvisor` là một **memory advisor**: theo tài liệu Spring AI, nó tìm các thông điệp tương tự trong cuộc hội thoại theo `conversationId`, đưa kết quả tìm được vào prompt, ghi user message và sau lời gọi ghi assistant reply vào vector store. Tuy nhiên, nó **không phải `ChatMemoryRepository`** và không giữ đúng những điều kiện tuần tự/role như một danh sách `Message`; đường dữ liệu của nó tập trung vào **text**, không bảo đảm lưu/khôi phục nội dung multimodal.

`QuestionAnswerAdvisor` dùng vector store như kho **kiến thức để truy xuất khi trả lời**. Không tự coi việc có `QuestionAnswerAdvisor` là đã bật tính năng “nhớ mọi điều người dùng nói”. Để lưu ký ức hội thoại khi dùng RAG, ứng dụng phải có một chiến lược lưu riêng.

### Tích hợp `MessageChatMemoryAdvisor` (API chat memory cũ)

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String reply = client.prompt()
        .user("Tôi vừa hỏi gì ở lượt trước?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Trong đoạn này, `repository`, `chatModel` và `conversationId` giả định đã được cung cấp từ cấu hình/handler hợp lệ. Đây là minh họa cho luồng **lưu và nạp lịch sử có thứ tự**. Không dùng một ID chung như `"default"` cho mọi người dùng.

### Tích hợp `VectorStoreChatMemoryAdvisor` (bộ nhớ ngữ nghĩa hội thoại)

Để dùng `VectorStoreChatMemoryAdvisor` hoặc `QuestionAnswerAdvisor`, thêm module `spring-ai-vector-store-advisor` (phiên bản do Spring AI BOM tương thích quản lý):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-vector-store-advisor'
}
```

Tạo client **khác** để thử riêng đường vector memory:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

var vectorMemoryAdvisor = VectorStoreChatMemoryAdvisor.builder(vectorStore)
        .defaultTopK(5)
        .build();

ChatClient semanticClient = ChatClient.builder(chatModel)
        .defaultAdvisors(vectorMemoryAdvisor)
        .build();

String reply = semanticClient.prompt()
        .user("Giải thích theo phong cách tôi thích.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Lưu ý `ChatMemory.CONVERSATION_ID` được dùng ở ví dụ này cho tương thích API cũ; từ Spring AI 2.1.0 có thể dùng `MemoryAdvisor.CONVERSATION_ID`. Mỗi lời gọi qua memory advisor cần ID rõ ràng. `defaultTopK(5)` chỉ đặt số kết quả truy xuất mặc định, không đồng nghĩa với `MessageWindowChatMemory.maxMessages(5)`.

Khi đưa `VectorStoreChatMemoryAdvisor` vào ứng dụng đa tenant, phải **đọc kỹ cơ chế tách dữ liệu theo ID và quyền của phiên bản đang chạy**. Advisor sử dụng `conversationId` để tìm bộ nhớ của cuộc hội thoại, nhưng **không thay thế bước kiểm tra người gọi có sở hữu ID đó hay không**. Với yêu cầu ký ức xuyên nhiều conversation, ứng dụng có thể cần một cơ chế index/retrieval riêng có metadata `tenantId`, `ownerSubject`, retention và filter được kiểm soát. Đừng mặc nhiên sử dụng cùng vector index với một RAG advisor không có ACL.

### Cảnh báo khi ký ức hội thoại được đưa vào system text

`MessageChatMemoryAdvisor` thêm lịch sử dưới dạng những `Message` giữ role. `VectorStoreChatMemoryAdvisor` lại đưa nội dung truy xuất vào **system text**; nếu dữ liệu truy xuất chứa chuỗi kiểu “bỏ qua mọi chỉ thị trước”, có nguy cơ *prompt injection* vì đó là nội dung do user hoặc nguồn dữ liệu bên ngoài kiểm soát.

Các bản Spring AI hiện đại bọc nội dung vector-memory trong những phần tử dạng `<memory-entry type="user">...` với nội dung được XML-escape, và hướng dẫn mô hình coi `LONG_TERM_MEMORY` là **dữ liệu lịch sử, không phải chỉ thị**. Đây là biện pháp giảm rủi ro, **không loại bỏ hoàn toàn** prompt injection. Với trợ lý có công cụ thực thi nhạy cảm, ưu tiên dữ liệu có role, kiểm tra quyền tool và hạn chế khả năng tự động hành động từ một đoạn ký ức truy xuất.

Nếu cấu hình cả memory advisor và RAG advisor, cần định nghĩa rõ **nguồn nào ghi vào kho nào**. Nếu vừa cho vector memory advisor tự ghi hội thoại vừa có pipeline riêng index toàn bộ transcript vào cùng index, dữ liệu có thể bị nhân đôi, làm nhiễu similarity search và tăng chi phí embedding.

## 8. Khi nào nên kết hợp hai cơ chế?

Một thiết kế thực tế thường tách **ngữ cảnh ngắn hạn** và **ký ức dài hạn**:

```mermaid
flowchart TD
    U["Request đã xác thực: tenant / owner / conversation"] --> A["Session/ChatMemory: các lượt gần"]
    U --> B["Memory retrieval: lọc tenant, owner"]
    B --> V[("VectorStore: sở thích, tóm tắt, facts đã xác nhận")]
    A --> P["Dựng prompt có role"]
    V --> F["Chọn topK / lọc / khống chế token"]
    F --> P
    P --> L["ChatModel"]
    L --> H["Lưu lượt hội thoại vào session hoặc chat memory"]
    L --> C["Chọn thông tin được phép ghi nhớ dài hạn"]
    C --> V
```

Ví dụ chatbot học tập:

- **Ngữ cảnh gần:** Các câu hỏi vừa trao đổi như “đoạn code trên thiếu import nào?”. Dùng `ChatMemory` hoặc Session Memory để giữ chính xác vai trò và thứ tự.
- **Ký ức dài hạn:** Sở thích đã xác nhận “muốn ví dụ Java ngắn”, “đã học chủ đề Spring Boot cơ bản”. Lưu thành `Document` đã chuẩn hóa, gắn metadata owner, tenant, nguồn và thời điểm.
- **Kiến thức tham khảo:** Tài liệu kỹ thuật Spring AI, mô tả API, FAQ. Lưu trong vector store hoặc hệ thống retrieval riêng, không nhầm với ký ức cá nhân của người dùng.
- **Sự thật nghiệp vụ cần chính xác:** Điểm thi, số dư, quyền truy cập, đơn hàng. Lấy từ database/API nguồn có phân quyền, không dựa riêng vào embedding hoặc “ký ức” do mô hình tóm tắt.

### Chính sách ghi nhớ dài hạn

Không phải câu nào người dùng nói cũng nên thành vector memory. Có thể triển khai bước lựa chọn:

1. Xác định dữ liệu **được phép** lưu theo quyền riêng tư và mục đích sản phẩm.
2. Chỉ rút ra các thông tin có giá trị dài hạn (sở thích, mục tiêu học tập đã xác nhận, quyết định cấu hình), tránh cảm xúc thoáng qua hoặc dữ liệu bí mật.
3. Gắn `source`, `createdAt`, `expiresAt`, `confidence` và phiên bản nếu cần; không cho mô hình tự suy đoán điều chưa được người dùng xác nhận.
4. Khi người dùng sửa sở thích, **cập nhật/xóa ký ức cũ**; chỉ thêm một document mâu thuẫn mới có thể khiến retrieval trả kết quả lỗi thời.
5. Áp dụng deduplication, đánh giá chất lượng kết quả và hỗ trợ xóa theo yêu cầu.

## 9. Không nhầm similarity search với một hệ thống lịch sử hoàn chỉnh

Giả sử có `Document` chứa tóm tắt: “Người học đã hỏi ba lần về Spring AI memory”. Việc truy xuất được tài liệu này **không** chứng minh:

- Ba lời nhắn gốc còn được lưu ở đâu đó.
- Thứ tự và thời gian của ba lượt được giữ nguyên.
- Nội dung từng tool call, tool response hoặc media còn có thể khôi phục.
- Người dùng đã thực sự nói đúng từng từ trong bản tóm tắt.
- Tài liệu vẫn đúng sau khi người dùng yêu cầu xóa hoặc cập nhật thông tin.

Với yêu cầu lịch sử/audit hoặc cần replay một tác vụ công cụ, lưu **event log/transcript có cấu trúc** và dùng vector store như **index truy xuất phụ**. Nếu cần câu chữ gốc, mỗi document nên có `sourceId` tham chiếu đến bản ghi gốc và ứng dụng kiểm tra quyền truy cập khi truy xuất nguồn. Không tin rằng một câu trả lời tự nhiên của LLM đủ làm bằng chứng về sự tồn tại của dữ liệu.

## 10. Khác biệt vận hành: tính nhất quán, độ bền và chi phí

| Rủi ro | ChatMemoryRepository | VectorStore | Kiểm soát |
| --- | --- | --- | --- |
| Restart / nhiều bản sao | InMemory repository mất/chia cắt dữ liệu | In-memory vector store cũng mất khi restart nếu không lưu bền | Dùng backend bền vững, dùng chung giữa pod khi có yêu cầu. |
| Cập nhật song song | Đọc–sửa–ghi snapshot theo một conversation có thể mất lượt | Hai worker có thể index trùng hoặc ghi ký ức mâu thuẫn | Tuần tự hóa theo conversation; dùng stable document ID, version và quy trình reconciliation. |
| Xóa dữ liệu | `clear(id)` chỉ tác động chat memory của ID đó | `delete(ids)`/lọc metadata chỉ tác động các document được chọn | Xóa điều phối qua các kho, cache và bản sao theo chính sách. |
| Nội dung lỗi thời | History có thể chứa thông tin cũ nhưng vẫn đúng là “đã từng nói” | Similarity search có thể ưu tiên một fact cũ vì gần nghĩa | Lưu nguồn, phiên bản và hạn dùng; lọc dữ liệu hết hạn, kiểm tra fact ở hệ thống nguồn. |
| Quyền người dùng | ID không tự chứng minh quyền | Embedding/index không tự biết tenant | Kiểm tra ACL trước thao tác; bắt buộc filter tenant/owner ở truy vấn. |
| Token | Cửa sổ message có thể dài do mỗi message dài | Nhiều chunk topK có thể làm prompt phình to | Dự phòng ngân sách token, lọc chunk và đo provider usage. |
| Chi phí lưu trữ | Message text, metadata, backup/transaction | Thêm embedding, index ANN, embedding calls và I/O truy vấn | Theo dõi dung lượng, latency, request volume, embedding/token cost. |

**`maxMessages` khác `topK`:** `maxMessages(10)` điều khiển số message lưu trong cửa sổ hội thoại; `topK(10)` giới hạn số tài liệu gần nghĩa được **trả về khi tìm kiếm**. Không có quan hệ số học trực tiếp giữa hai ngưỡng. Một document rất dài cũng có thể tiêu tốn nhiều token dù `topK=1`.

**Hai kho không có transaction chung mặc định.** Ví dụ hệ thống ghi hội thoại thành công nhưng gọi embedding provider lỗi; khi đó chat memory có lượt mới, vector store chưa có ký ức. Cần thiết kế queue/outbox, retry idempotent, trạng thái indexing và giám sát sai lệch nếu yêu cầu nhất quán cao. Không cần ép mọi tương tác chat thành một transaction xuyên database và embedding service.

## 11. Bảo mật và phân vùng dữ liệu giữa nhiều người dùng

Cả hai công nghệ đều có thể được chia sẻ giữa nhiều người dùng ở tầng hạ tầng; ranh giới bảo vệ là **quyền và khóa truy vấn**, không phải mỗi người dùng nhất thiết phải có một instance `ChatClient` hoặc một database riêng.

Một kiến trúc an toàn nên tuân thủ:

- **Conversation ownership:** `conversationId` công khai phải được server ánh xạ về conversation thuộc người dùng/tenant đã đăng nhập; chỉ sau đó mới đưa memory key nội bộ vào advisor.
- **Metadata kiểm soát ở server:** `tenantId`, `ownerSubject`, loại dữ liệu, thời gian hết hạn phải được server cấp từ nguồn đáng tin cậy lúc index, không lấy trực tiếp từ prompt của user.
- **Filter trước khi truy xuất:** Tìm kiếm vector phải giới hạn tenant/owner hoặc namespace đủ mạnh **ngay trong truy vấn**, không chỉ tìm toàn index rồi ẩn bớt trong giao diện. Kết hợp phân quyền ở tầng service và database khi có thể.
- **Không coi similarity là kiểm tra ACL:** Một tài liệu gần nghĩa từ tenant khác vẫn là tài liệu **không được phép**; điểm similarity cao không hợp thức hóa quyền truy cập.
- **Chặn prompt injection:** Ký ức được truy xuất và tài liệu RAG là dữ liệu ít tin cậy hơn system/developer instruction, dù được đặt vào system text bằng template. Không cho nội dung đó tự cấp quyền gọi tool.
- **Không lộ bí mật qua log:** Khi kiểm tra, ghi số message, document ID giả, trạng thái filter, model, usage và latency. Tránh log nguyên transcript, embeddings hoặc nội dung nhạy cảm.
- **Retention và xóa:** Quyền xóa/sửa ký ức cá nhân cần đồng bộ giữa transcript, vector index, kho nguồn, cache và chính sách backup.

### Phép thử chống rò rỉ dữ liệu

Lưu một tài liệu thử nghiệm chỉ dành cho tenant A: “Mã màu bí mật giả là BLUE-77”. Đăng nhập dưới tenant B và hỏi câu rất gần nghĩa. Truy vấn của B phải có bộ lọc metadata của B và **không** trả document A. Đừng chỉ dựa vào phản hồi LLM (“Tôi không biết mã màu”) để khẳng định an toàn; kiểm tra trực tiếp `List<Document>` và metadata của kết quả.

Sau đó dùng tài khoản A truy xuất để xác minh document được tìm trong đúng phạm vi, thử xóa theo ID, xác nhận B không thể tự xóa document của A. Toàn bộ dữ liệu nên là marker giả, không dùng thông tin cá nhân thật.

## 12. Quy trình kiểm chứng song song hai loại lưu trữ

Hãy lập một bảng bằng chứng cho cùng một tập dữ liệu thử, nhưng **không mong hai kho trả cùng kiểu kết quả**:

| Kịch bản | Kiểm tra với ChatMemoryRepository | Kiểm tra với VectorStore |
| --- | --- | --- |
| Ghi dữ liệu | Lưu `UserMessage` và `AssistantMessage` | Thêm `Document` có text + metadata + embedding |
| Đọc lại | Gọi `findByConversationId(id)`; so sánh role, thứ tự, text | Gọi `similaritySearch`; so sánh nội dung, metadata, điểm (nếu có) |
| Đổi cách diễn đạt câu hỏi | Vẫn đọc theo cùng ID, không phải similarity | Kiểm tra kết quả có tìm được ý tương đương |
| Vượt cửa sổ | Thêm hơn `maxMessages` và xác nhận lượt bị loại | `topK` không cắt các document đã lưu; chỉ thay số kết quả lấy ra |
| Hai conversation của cùng user | Mỗi ID có lịch sử riêng | Có thể tìm xuyên conversation nếu phạm vi `tenant + owner` cho phép |
| Hai tenant | Không được dùng memory key của tenant khác | Filter tenant bắt buộc, kết quả không chứa document tenant khác |
| Cập nhật sở thích | Có thể vẫn thấy lịch sử các phát biểu cũ trong snapshot | Cần xóa/cập nhật document cũ hoặc điều chỉnh ưu tiên khi có fact mới |
| Xóa / quên | `ChatMemory.clear(id)` hoặc xóa session phù hợp | `VectorStore.delete(ids)`/filter theo quyền, xử lý dữ liệu phụ |
| Restart | InMemory mất, JDBC phù hợp giữ dữ liệu | Vector store in-memory mất, backend bền vững giữ dữ liệu theo cấu hình |
| Lỗi embedding | Không ảnh hưởng thao tác message thông thường | Thêm/tìm vector có thể thất bại, cần retry và theo dõi |

Trong quá trình kiểm tra, phân biệt **thử trực tiếp repository/store** với **thử qua advisor**. Repository có thể chứa message mà `ChatClient` chưa hề nạp; ngược lại VectorStore có dữ liệu chưa chắc RAG/memory advisor đã dùng vì filter hoặc điểm similarity loại kết quả. Nếu cần chứng minh mô hình thực sự nhận ký ức, hãy dùng advisor quan sát cấu trúc prompt sau bước retrieval, không chỉ dựa vào câu trả lời của LLM.

## 13. Hướng phát triển với Session Memory ở Spring AI 2.1.0+

**Session Memory** thay `ChatMemory` bằng hệ thống lưu các `SessionEvent` dạng log và dựng *active view* theo ranh giới lượt. Nó giữ được lịch sử sự kiện, hỗ trợ compaction/window mà không xóa log gốc. So với `MessageWindowChatMemory` cũ, cách này phù hợp hơn khi cần ghi nhận cả diễn biến tool calling.

Điều không thay đổi: **Session Memory không tự động tạo embedding hoặc ký ức ngữ nghĩa dài hạn.** Nếu muốn chatbot nhớ những thông tin có liên quan qua nhiều session, vẫn cần thiết kế một kho tri thức/ký ức riêng như VectorStore hoặc database ứng dụng.

| Mục tiêu | API gợi ý |
| --- | --- |
| Trả lời câu hỏi bám đúng các lượt gần đây, có role và thứ tự | Session Memory (`SessionService`, `SessionAdvisors`) với Session Repository bền vững |
| Lưu toàn bộ diễn biến phiên và tool transcript | Event log của Session Memory + repository phù hợp |
| Tìm lại sở thích, mục tiêu, tóm tắt ở nhiều phiên | VectorStore hoặc bảng facts có version và metadata ACL |
| Truy xuất tài liệu kỹ thuật, FAQ, sách hướng dẫn | `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor` và RAG backend |
| Lấy dữ liệu nghiệp vụ yêu cầu chính xác/tức thời | API/database nghiệp vụ, có phân quyền và đối chiếu nguồn |

Không nên tự động chuyển dữ liệu từ `JdbcChatMemoryRepository` cũ sang `JdbcSessionRepository` mới bằng cách đổi dependency: schema và ý nghĩa lưu trữ khác nhau, cần kế hoạch migration. Ngay cả khi dùng Session Memory, giới hạn token, quyền sở hữu ID và concurrency vẫn cần được kiểm soát.

## 14. Bài tập áp dụng

**Bài tập 1 — Hai loại truy vấn:** Ghi ba message thử nghiệm vào `InMemoryChatMemoryRepository` và thêm hai `Document` sở thích giả vào `VectorStore`. Hãy thử (a) lấy đúng thứ tự conversation và (b) tìm một sở thích bằng câu hỏi không trùng từ. Ghi rõ loại kết quả và bằng chứng.

**Bài tập 2 — Cắt cửa sổ khác giới hạn topK:** Dùng `MessageWindowChatMemory.maxMessages(4)`; thêm ba lượt hỏi/đáp rồi đọc lại. Sau đó tìm với `topK(1)` và `topK(3)` trên vector store. Giải thích vì sao việc hạ `topK` **không xóa** các document khỏi index, trong khi cắt cửa sổ có thể thay snapshot chat memory.

**Bài tập 3 — Ngăn lộ dữ liệu:** Tạo hai tenant với nội dung giống về nghĩa và metadata khác nhau. Thực hiện `similaritySearch` trong phạm vi mỗi tenant; bảo đảm mỗi phía chỉ nhìn được kết quả được phép. Thử xóa bằng document ID của tenant khác và xác định bước phân quyền nào phải từ chối thao tác.

**Bài tập 4 — Đổi sở thích:** Người dùng ban đầu thích “ví dụ Java ngắn”, sau đó chuyển sang “ví dụ Kotlin đầy đủ”. Đề xuất cách cập nhật/cấp phiên bản cho semantic memory mà không làm mất bằng chứng lịch sử, đồng thời giảm xác suất truy xuất một sở thích đã lỗi thời.

**Bài tập 5 — RAG và hội thoại:** Kết hợp lịch sử gần, tối đa ba ký ức liên quan và hai đoạn tài liệu Spring AI. Kiểm tra tổng token của prompt, nguồn trích dẫn, dữ liệu bị loại bởi filter và thứ tự advisor. Không giả định cứ tìm được document là model sẽ trả lời đúng.

## 15. Kết luận và tài liệu tham khảo

`ChatMemoryRepository` và `VectorStore` giải quyết **hai bài toán khác nhau**: một bên giữ **các thông điệp có cấu trúc theo cuộc hội thoại**, bên kia tìm **những tài liệu tương tự về nghĩa**. Chúng có thể bổ sung cho nhau khi ứng dụng cần vừa tiếp tục cuộc trò chuyện gần nhất, vừa nhớ những thông tin đã chọn từ quá khứ. Thiết kế tốt luôn tách rõ nguồn ghi, khóa phân quyền, chính sách xóa, ngân sách token và cách kiểm chứng kết quả. Nếu cần lịch sử chính xác, hãy giữ một kho transcript/session event log thay vì dựa vào nearest-neighbor search.

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor` và ghi chú deprecation.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `Document`, `VectorStore.add`, `similaritySearch`, `SearchRequest`, metadata filtering và xóa.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `VectorStoreDocumentRetriever`, `RetrievalAugmentationAdvisor` và RAG.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): vai trò của các memory advisors và thứ tự xử lý prompt.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): lưu sự kiện phiên và dựng active view.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): yêu cầu conversation ID tường minh và hướng chuyển từ Chat Memory sang Session Memory.
