# Sử dụng lịch sử để làm rõ câu hỏi nối tiếp trước khi tìm kiếm

> **Chương:** RAG và công cụ  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — quản lý ngữ cảnh hội thoại Spring AI bằng `ChatMemory`, `ChatMemoryRepository`, các Advisor của `ChatClient`; lưu/truy xuất thông điệp và giới hạn cửa sổ, kết hợp bộ nhớ ngữ nghĩa với Vector Store, bảo vệ quyền riêng tư, kiểm soát chi phí và tính nhất quán.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Nhận diện câu hỏi nối tiếp thiếu chủ ngữ, đối tượng hoặc phiên bản như “Còn cách đó thì sao?”, “Nó có hỗ trợ JDBC không?”.
2. Giải thích vì sao **làm rõ câu hỏi bằng lịch sử trước retrieval** là một bước riêng với việc **đưa lịch sử vào prompt sau retrieval**.
3. Dùng `ChatMemory.get(conversationId)` (API cũ) hoặc active view của Session Memory (2.1+) làm nguồn ngữ cảnh có giới hạn, được phân quyền.
4. Tạo một `Query` với `text` và `history` rồi dùng `CompressionQueryTransformer` để chuyển câu hỏi nối tiếp thành **truy vấn độc lập**.
5. Phân biệt `CompressionQueryTransformer`, `RewriteQueryTransformer`, `MultiQueryExpander` và `RetrievalAugmentationAdvisor`.
6. Thiết kế pipeline **lấy lịch sử → tìm tham chiếu → viết lại query → kiểm tra → truy xuất Vector Store có lọc quyền → đối chiếu nguồn → trả lời**.
7. Nhận biết tình huống cần **hỏi lại người dùng** thay vì đoán một đại từ mơ hồ hoặc thêm một giả định không có trong lịch sử.
8. Kiểm thử recall, độ trung thực của truy vấn viết lại, tính mới, chi phí token, tính nhất quán và rò rỉ chéo tenant.

**Điểm cốt lõi:** Với RAG nhiều lượt, câu hỏi gửi vào retriever nên là câu hỏi **đủ ngữ cảnh để tìm kiếm**. Không nên lấy một câu mơ hồ như “Nó xử lý lỗi đó ra sao?” và đưa thẳng vào Vector Store rồi mong embeddings tự hiểu những gì đang nằm trong history của ChatClient.

**Phạm vi phiên bản:** Ví dụ API RAG dùng `org.springframework.ai.rag.Query`, `CompressionQueryTransformer` và `VectorStoreDocumentRetriever` có trong Spring AI 1.x/2.x; chữ ký code dưới đây đối chiếu Javadoc 2.0.1 và tài liệu tham khảo 2.1. `MessageChatMemoryAdvisor`/`ChatMemory` cũ deprecated từ Spring AI 2.1.0; trong ứng dụng 2.1+ nên cân nhắc Session Memory. Luôn kiểm tra dependency đã resolve và Javadoc của phiên bản đang chạy.

---

## 2. Tình huống: câu hỏi nối tiếp có ý nghĩa nhờ lịch sử

Một trợ lý dạy Spring AI nhận hội thoại:

~~~text
User #1:   Trong Spring AI, MessageChatMemoryAdvisor dùng để làm gì?
Assistant: Nó đưa các thông điệp hội thoại vào prompt qua ChatMemory.
User #2:   Thế còn khi dùng JDBC, nó lưu dữ liệu thế nào?
~~~

Nếu chỉ lấy `User #2` để tìm trong Vector Store, retriever có thể thấy:

~~~text
query = "Thế còn khi dùng JDBC, nó lưu dữ liệu thế nào?"
~~~

Truy vấn này không có tên `MessageChatMemoryAdvisor`, `ChatMemoryRepository` hoặc nội dung “lưu lịch sử thông điệp”. Kết quả có thể là bài JDBC nói chung hoặc các tài liệu khác không đúng chủ đề.

Nếu dùng lịch sử để làm rõ **trước truy xuất**, một truy vấn độc lập hợp lý có thể là:

~~~text
"Spring AI MessageChatMemoryAdvisor dùng ChatMemoryRepository JDBC
để lưu và đọc lịch sử thông điệp theo conversationId như thế nào?"
~~~

Ở bước sau, Vector Store có cơ hội tìm đúng tài liệu `JdbcChatMemoryRepository`, cách kết nối với Advisor và đặc điểm lưu trữ.

**Lưu ý:** Câu rewrite trên là một ví dụ về **kết quả mong muốn**, không phải một output đảm bảo của mọi lời gọi model. Nếu history chưa từng xác định đối tượng, hệ thống không được tự thêm `MessageChatMemoryAdvisor` rồi khẳng định đó là điều người dùng muốn.

### 2.1. Ba câu hỏi liên tiếp, ba mức phụ thuộc

| Lượt hỏi | Đầu vào | Cần history ở mức nào? |
| --- | --- | --- |
| “MessageWindowChatMemory là gì?” | Có thực thể đầy đủ. | Có thể tìm trực tiếp. |
| “Nó giới hạn số token hay số message?” | “Nó” thay cho MessageWindowChatMemory. | Cần lấy thực thể từ lượt trước. |
| “Còn bản JDBC thì sao?” | “Bản JDBC” có thể nói repository hoặc cấu hình memory. | Cần kiểm tra chủ đề, có thể phải hỏi rõ. |

Không phải mọi câu hỏi nối tiếp đều cần gọi LLM để rewrite. Với truy vấn đã đầy đủ, có thể bỏ qua bước này để tiết kiệm token và giảm độ trễ.

### 2.2. Vấn đề không chỉ là đại từ

Câu hỏi thiếu ngữ cảnh còn có dạng:

- **Lược chủ ngữ:** “Giới hạn ở mức nào?” — giới hạn của window, token hay retrieval?
- **Tham chiếu thứ tự:** “Cách thứ hai có nhược điểm gì?” — cần biết hai phương án trước đó.
- **Đính chính:** “Tôi đổi từ Redis sang PostgreSQL; cập nhật hướng dẫn giúp tôi.” — cần lấy cấu hình **mới**, không giữ giá trị cũ như hiện tại.
- **Phụ thuộc câu trả lời trước:** “Trong ví dụ vừa rồi, cái `conversationId` đến từ đâu?” — cần biết ví dụ thuộc bộ phận nào.
- **Đa chủ đề:** “Quay lại phần về Advisor, nó có chạy khi stream không?” — chủ đề có thể cách nhiều lượt.
- **Thiếu dữ liệu thật:** “Phiên bản mới nhất đã sửa lỗi đó chưa?” — cần biết lỗi cụ thể và xác minh phiên bản/tài liệu hiện hành; history không tự tạo ra sự thật mới.

---

## 3. Chia RAG thành các bước có trách nhiệm riêng

~~~mermaid
flowchart TD
    U["Câu hỏi nối tiếp của user"] --> A["Xác thực user, tenant, conversationId"]
    A --> H["Đọc lịch sử được phép: ChatMemory / Session active view"]
    H --> R["Kiểm tra tham chiếu, chọn các lượt liên quan"]
    U --> R
    R --> D{"Đã đủ ngữ cảnh và rõ nghĩa?"}
    D -->|Chưa| F["Hỏi lại chi tiết cần làm rõ"]
    D -->|Có| T["Query transformation -> standalone query"]
    T --> V["Kiểm tra không thêm sự kiện, không đổi scope"]
    V --> S["Vector Store / Search có filter theo quyền"]
    S --> P["Xác minh nguồn, version, thời gian hiệu lực"]
    P --> C["Ghép context có nguồn, hạn token"]
    C --> L["ChatClient / model trả lời câu gốc"]
    L --> M["Lưu message theo memory/session policy"]
~~~

Đây là kiến trúc tham khảo. Spring AI cung cấp nhiều khối để lắp RAG nhưng **không tự đảm bảo** mọi bước nghiệp vụ, quyền sở hữu và kiểm chứng nguồn nếu ứng dụng chưa thiết kế.

### 3.1. Hai luồng logic cần tách

**Luồng tìm kiếm:**

~~~text
followUp + history -> standalone search query -> document retrieval
~~~

**Luồng trả lời:**

~~~text
original user question + authorized history + verified documents
    -> answer for the user
~~~

Việc rewrite cho retrieval **không có nghĩa** phải thay bản gốc của `UserMessage` trong transcript. Câu hỏi gốc là lời người dùng; câu rewrite là dữ liệu **dẫn xuất** do ứng dụng tạo, có thể dùng cho tìm kiếm và debug có giới hạn.

### 3.2. Vì sao không chỉ thêm Memory Advisor rồi xong?

`MessageChatMemoryAdvisor` có thể đưa lịch sử có cấu trúc vào prompt gửi model. Nhưng câu query mà một bước RAG sử dụng có thể vẫn là text người dùng hiện tại. Không nên giả định mọi `QuestionAnswerAdvisor` hoặc retriever sẽ tự đọc toàn bộ history, tự giải nghĩa đại từ và tự chuyển câu hỏi thành query độc lập.

Hai vấn đề khác nhau:

1. **Model hiểu ngữ cảnh để trả lời:** cần memory trong prompt.
2. **Retriever tìm đúng tài liệu trước khi model trả lời:** cần truy vấn retrieval có đủ chủ thể và thuộc tính.

Để giải bài toán thứ hai một cách tường minh, sử dụng một `QueryTransformer` có history và kiểm chứng output trước khi search.

### 3.3. Tiêu chí “truy vấn độc lập” chất lượng

Một query rewrite tốt nên:

- Nêu **chủ thể** và thuộc tính cần tìm, ví dụ `MessageWindowChatMemory`, `maxMessages`, `JDBC ChatMemoryRepository`.
- Dựa trên những điều **đã có trong history hoặc câu hỏi hiện tại**.
- Giữ nguyên loại yêu cầu (giải thích, so sánh, hướng dẫn, giới hạn...) và không biến câu hỏi thành câu trả lời.
- Giữ những từ khóa kỹ thuật hữu ích, ví dụ tên class/API, phiên bản, framework, backend.
- Không chèn dữ liệu không có căn cứ, giả mạo nguồn hoặc đổi quyền tìm kiếm.
- Càng ngắn gọn càng tốt để truy xuất hiệu quả, nhưng không mất những ràng buộc quan trọng.

---

## 4. Các thành phần Spring AI cần phân biệt

| Thành phần | Nhiệm vụ | Liên quan câu hỏi nối tiếp |
| --- | --- | --- |
| `ChatMemory` / `ChatMemoryRepository` | Lưu và lấy context hội thoại theo ID (API cũ). | Cung cấp những thông điệp để xác định “nó/cái đó”. |
| `MessageWindowChatMemory` | Giữ một cửa sổ thông điệp. | Có thể thiếu antecedent ở lượt quá xa. |
| `SessionService.getActiveMessages` (2.1+) | Lấy active view từ session event log. | Lịch sử có cấu trúc phục vụ prompt/rewrite. |
| `Query` | Mang `text`, `history`, `context` cho RAG pipeline. | Đầu vào tường minh của bước rewrite. |
| `CompressionQueryTransformer` | Dùng model nén lịch sử và câu nối tiếp thành standalone query. | Lựa chọn đặc biệt phù hợp với câu cần giải nghĩa tham chiếu. |
| `RewriteQueryTransformer` | Viết lại một query để phù hợp hệ thống tìm kiếm. | Có ích khi câu verbose/mơ hồ; không mặc định tự thêm conversation history. |
| `MultiQueryExpander` | Tạo nhiều biến thể query. | Hữu ích sau khi đã có query độc lập; không thay việc giải tham chiếu. |
| `VectorStoreDocumentRetriever` | Tìm các `Document` theo query, `topK`, threshold và filter. | Nhận standalone query để tìm đúng tài liệu. |
| `QuestionAnswerAdvisor` | RAG đơn giản với Vector Store. | Có thể nhận câu query chưa rõ nếu pipeline không tự rewrite. |
| `RetrievalAugmentationAdvisor` | Ghép các module pre-retrieval, retrieval, post-retrieval. | Có thể cấu hình query transformers và document retriever. |
| `ToolCallingAdvisor` / tools | Điều phối gọi công cụ trong mô hình agent. | Khi query rewrite ảnh hưởng input tool, phải kiểm soát quyền/đúng scope. |

**Đặc biệt:** `VectorStoreChatMemoryAdvisor` truy xuất lịch sử theo ngữ nghĩa và `VectorStoreDocumentRetriever` truy xuất tài liệu kiến thức là hai thành phần có thể dùng cùng một backend nhưng **mục đích và metadata filter khác nhau**. Không nên trộn kho dữ liệu người dùng với tài liệu công khai mà thiếu thiết kế tách quyền.

### 4.1. Phiên bản và lựa chọn memory

Ở Spring AI 1.x/2.0, `ChatMemory.get(conversationId)` có thể lấy danh sách `Message` đang được memory quản lý. Trong 2.1, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` deprecated; hướng mới là Session Memory với `SessionService.getActiveMessages(sessionId)` và Session Advisors.

Session active view không tự là **toàn bộ lịch sử**. Nếu antecedent nằm ngoài window và summary bỏ mất thực thể, cần một chiến lược recall có kiểm soát hoặc hỏi lại người dùng, chứ không dùng LLM để bịa thêm ngữ cảnh.

### 4.2. Scope của query khác quyền đọc dữ liệu

`Query.text()` là ngôn ngữ dùng để tìm; quyền truy cập nằm trong **metadata filter và tầng backend**. Không giao cho LLM quyết định `tenantId`, `userId` hay danh sách document được phép xem. Một người có thể yêu cầu “Tìm tài liệu của người khác” nhưng hệ thống vẫn phải giới hạn theo quyền đã xác thực.


---

## 5. Query có history và CompressionQueryTransformer

Trong Spring AI, `org.springframework.ai.rag.Query` biểu diễn truy vấn cho pipeline RAG; nó gồm `text` (câu hỏi), `history` (danh sách `Message` của những lượt trước) và `context` (metadata cần thiết). Hợp đồng này cho phép truyền history **tường minh** vào khâu query transformation, thay vì kỳ vọng Vector Store tự hiểu ngữ cảnh hội thoại.

### 5.1. Ví dụ Java: biến câu hỏi nối tiếp thành độc lập

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer;

public class FollowUpRewriter {

    public String makeStandaloneQuestion(ChatModel model) {

        Query followUp = Query.builder()
                .text("Nó có hỗ trợ JDBC không?")
                .history(
                        new UserMessage(
                                "Giải thích ChatMemoryRepository của Spring AI."),
                        new AssistantMessage(
                                "ChatMemoryRepository cung cấp lưu/đọc " +
                                "thông điệp theo conversationId.")
                )
                .build();

        QueryTransformer transformer =
                CompressionQueryTransformer.builder()
                        // Client riêng, không gắn RAG Advisor đệ quy.
                        .chatClientBuilder(ChatClient.builder(model))
                        .build();

        Query standalone = transformer.transform(followUp);
        return standalone.text();
    }
}
~~~

Một output **mong muốn**:

~~~text
"Trong Spring AI, ChatMemoryRepository có hỗ trợ
lưu trữ lịch sử hội thoại bằng JDBC không?"
~~~

LLM có thể tạo nhiều cách diễn đạt tương đương; không nên assert chính xác từng ký tự. Đánh giá xem câu rewrite **đúng đối tượng**, giữ yêu cầu tìm hiểu JDBC và không bổ sung sự kiện không có căn cứ.

### 5.2. Đọc history từ ChatMemory (API cũ)

~~~java
// Xác minh user có quyền với conversationId trước khi gọi.
// Chạy bước này trước khi append câu hỏi hiện tại vào memory.
List<Message> previousMessages =
        chatMemory.get(authorizedConversationId);

Query inputQuery = Query.builder()
        .text(currentUserQuestion)
        .history(previousMessages)
        .build();
~~~

Đoạn code dùng `java.util.List`, `org.springframework.ai.chat.messages.Message` và `org.springframework.ai.chat.memory.ChatMemory` trên phiên bản phù hợp. Ở nhánh 2.1+, lựa chọn tương ứng là lấy các message trong active view của `SessionService.getActiveMessages(sessionId)`.

**Lỗi thường gặp:** Nếu Memory Advisor đã ghi `UserMessage` hiện tại vào ChatMemory, history vừa đọc có thể đã chứa câu hỏi này. Đồng thời `Query.text()` cũng là câu đó, khiến transformer thấy nội dung **trùng lặp**. Chọn điểm rewrite **trước khi append** hoặc lọc trùng bằng ID của lượt đã xác thực; không tùy tiện xóa mọi message có text giống nhau vì người dùng có thể hỏi lại hợp lệ.

### 5.3. Query transformer không phải answer generator

~~~text
Input:   "Cách đó có bị deprecated chưa?"
History: Thảo luận MessageChatMemoryAdvisor ở Spring AI 2.1.

Standalone query hợp lệ:
  "MessageChatMemoryAdvisor có bị deprecated từ Spring AI 2.1 không?"

Đầu ra sai vai trò:
  "Có, nó đã bị deprecated."
~~~

Mục đích của transformer là tạo **truy vấn**, không kết luận thay cho bước kiểm tra tài liệu. Câu trả lời cuối vẫn phải dựa trên nguồn phù hợp và điều kiện truy xuất.

### 5.4. Dùng một ChatClient riêng cho rewrite

Không để transformer gọi chính `ChatClient` đã có `RetrievalAugmentationAdvisor` sử dụng transformer đó, vì dễ tạo vòng lặp:

~~~text
ChatClient with RAG Advisor
  -> QueryTransformer calls same ChatClient
       -> RAG Advisor
            -> QueryTransformer ...
~~~

Client dùng để rewrite nên **không gắn cùng RAG Advisor**, không tự gọi tool có side effect, và có cấu hình token/timeout phù hợp. Tài liệu Spring AI khuyên nhiệt độ thấp (ví dụ 0.0 khi model hỗ trợ) để query transformation ổn định hơn, nhưng vẫn phải kiểm tra nội dung.

---

## 6. Lấy history: quyền, độ mới, cửa sổ và chi phí

### 6.1. Luồng truy xuất được phân quyền

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as API/Auth
    participant Mem as ChatMemory / SessionService
    participant QT as QueryTransformer
    participant V as Vector Store
    User->>API: question + conversationId
    API->>API: Kiểm tra tenant, user và quyền hội thoại
    API->>Mem: Lấy recent history đúng conversationId
    Mem-->>API: Các message từ cũ tới mới
    API->>QT: Query(text, history)
    QT-->>API: standaloneQuery
    API->>V: Search + filter quyền do server tạo
    V-->>API: Candidate documents
    API-->>User: Trả lời sau xác minh nguồn
~~~

`conversationId` là khóa định tuyến chứ không phải chứng minh quyền sở hữu. Một user biết ID hội thoại của người khác vẫn **không được phép** đọc history hoặc sử dụng nó trong query rewrite.

### 6.2. Nên đọc bao nhiêu lịch sử?

| Chiến lược | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Hai lượt gần nhất | Token thấp, giải được phần lớn đại từ. | Thiếu antecedent nếu người dùng quay lại chủ đề xa. |
| `MessageWindowChatMemory` | Dễ tích hợp với ChatMemory API cũ. | Window cắt message không theo độ liên quan tìm kiếm. |
| Session active view | Lượt và tool events được quản lý có cấu trúc hơn ở 2.1+. | Compaction/summary có thể không giữ một tên riêng. |
| Transcript/event log | Có thể tra lại message nguồn theo thứ tự. | Không nên đưa cả log rất dài vào LLM. |
| Semantic memory | Recall chủ đề xa hoặc nguồn tương tự. | Có thể trả đoạn stale, thiếu hoặc sai người nếu lọc không đúng. |

Với câu “Nó có hỗ trợ JDBC không?” ngay sau một câu về `SessionService`, hai lượt gần nhất có thể đủ. Với câu “Quay lại cách thứ ba ta nói hôm qua”, một cửa sổ nhỏ có thể không đủ; hãy thực hiện recall có nguồn hoặc hỏi lại, không mặc định tăng lịch sử lên vô hạn.

### 6.3. Quy tắc lựa chọn rewrite

~~~text
Đầy đủ:
  "Spring AI 2.1 Session Memory lưu event bằng JDBC được không?"
  -> Truy xuất trực tiếp, không nhất thiết gọi transformer.

Phụ thuộc history:
  "Nó có dùng JDBC được không?"
  + lượt trước nêu Session Memory
  -> Rewrite thành câu hỏi độc lập.

Chưa đủ:
  "Cách thứ ba có nhược điểm gì?"
  + history chỉ có hai phương án
  -> Hỏi người dùng muốn nói tới cách nào.
~~~

Một heuristic có thể phát hiện “nó”, “đó”, “cách kia”, “thứ hai”, “lượt trước”, nhưng không nên dùng danh sách từ khóa làm bộ quyết định duy nhất. Trường hợp cần truy cập dữ liệu cũ phải xét độ phù hợp và ngân sách.

### 6.4. Nội dung của assistant không tự là sự thật

Nếu assistant ở lượt cũ nói sai “JDBC lưu được mọi tool call”, query rewrite nên giữ thành câu hỏi kiểm chứng:

~~~text
"JdbcChatMemoryRepository lưu đầy đủ AssistantMessage
chứa tool calls và ToolResponseMessage không?"
~~~

Không biến một phát biểu chưa kiểm chứng trong history thành khẳng định chắc chắn trong truy vấn. Khi thông tin phụ thuộc phiên bản, giữ rõ `Spring AI 1.x/2.0/2.1` theo những gì user thực sự đã nói hoặc yêu cầu làm rõ.

---

## 7. Tìm tài liệu sau khi có standalone query

### 7.1. VectorStoreDocumentRetriever với bộ lọc server-side

`VectorStoreDocumentRetriever` nhận một `Query`, có thể đặt `topK`, `similarityThreshold` và metadata filter. Ví dụ:

~~~java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class AuthorizedRetriever {

    private final VectorStore vectorStore;

    public AuthorizedRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> find(
            Query standaloneQuery,
            String authorizedTenantId
    ) {
        var filter = new FilterExpressionBuilder()
                .eq("tenantId", authorizedTenantId)
                .build();

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(5)
                .similarityThreshold(0.65)
                .filterExpression(filter)
                .build();

        return retriever.retrieve(standaloneQuery);
    }
}
~~~

**Điều kiện:** `authorizedTenantId` phải lấy từ server sau khi xác thực. Nếu một tài liệu có thêm quyền theo người dùng, nhóm hoặc loại nội dung, filter cần thể hiện chính sách đó; kiểm tra lại quyền trên các document nguồn trước khi đưa vào prompt.

### 7.2. Tách câu hỏi gốc khỏi query tìm kiếm

~~~text
User question (lưu transcript nguyên văn):
  "Nó có hỗ trợ JDBC không?"

Standalone retrieval query:
  "Session Memory của Spring AI 2.1 có hỗ trợ JDBC không?"

Documents:
  "JdbcSessionRepository ...", có sourceId, version, quyền.

Answer:
  Trả lời câu hỏi của user dựa trên context và nguồn.
~~~

`standaloneQuery` là nội dung dẫn xuất để search, không phải một `UserMessage` mới mà user đã gõ. Nếu ứng dụng ghi nó vào transcript như lời người dùng, lần rewrite tiếp theo có thể hiểu nhầm; lưu riêng dưới dạng trace có thời hạn nếu có mục đích quan sát.

### 7.3. Top K không chữa lỗi thiếu chủ thể

Tăng `topK` từ 5 lên 50 khi query vẫn chỉ là “Còn cái đó?” có thể lấy nhiều tài liệu không liên quan. Nếu câu cần giải tham chiếu, bước **rewrite trước retrieval** thường quan trọng hơn mở rộng K. Sau khi có một truy vấn rõ ràng mới điều chỉnh ngưỡng, rerank và budget.

### 7.4. Kiểm tra provenance của document

Với mỗi candidate:

1. Đọc `sourceId`, version, source type và metadata permission.
2. Xác minh dữ liệu chưa bị thu hồi hoặc thay thế.
3. So khớp tenant/scope và quyền truy cập lần nữa nếu cần.
4. Ưu tiên nguồn có thẩm quyền, đúng phiên bản Spring AI.
5. Giữ trích dẫn nguồn khi ghép answer context, không nâng đoạn không đáng tin thành lệnh hệ thống.

Similarity score thể hiện độ tương tự vector, **không phải chứng minh** tài liệu còn mới, đúng hoặc đủ bằng chứng.


---

## 8. Tích hợp với ChatClient và các Advisor RAG

### 8.1. RetrievalAugmentationAdvisor hỗ trợ pipeline modular

Spring AI có `RetrievalAugmentationAdvisor` dùng các module:

~~~text
QueryTransformer (pre-retrieval)
  -> DocumentRetriever (retrieval)
  -> DocumentPostProcessor (post-retrieval, nếu cấu hình)
  -> QueryAugmenter (ghép ngữ cảnh)
  -> ChatModel (trả lời)
~~~

Ví dụ cấu hình một transformer và retriever:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

public Advisor buildRagAdvisor(
        ChatModel model,
        VectorStore vectorStore
) {
    return RetrievalAugmentationAdvisor.builder()
            .queryTransformers(
                    CompressionQueryTransformer.builder()
                            .chatClientBuilder(ChatClient.builder(model))
                            .build()
            )
            .documentRetriever(
                    VectorStoreDocumentRetriever.builder()
                            .vectorStore(vectorStore)
                            .similarityThreshold(0.6)
                            .topK(5)
                            .build()
            )
            .build();
}
~~~

Đây là ví dụ về **cấu trúc RAG module**, không phải cấu hình production: chưa có filter quyền, ngân sách token hoặc logic kiểm tra nguồn. Tài liệu Spring AI cũng có ví dụ với `RewriteQueryTransformer` cho trường hợp truy vấn rườm rà.

**Một giả định cần kiểm thử:** Khi `RetrievalAugmentationAdvisor` được gắn vào `ChatClient` có Memory Advisor, **không tự suy** rằng `Query.history()` chắc chắn đã chứa những message bạn kỳ vọng. Query transformer chỉ làm được nhiệm vụ lịch sử nếu history **thực sự được đưa vào Query** tại vị trí nó chạy. Nếu kiến trúc của bạn cần bảo đảm điều đó, chọn luồng tường minh `chatMemory.get(...) → Query.builder().history(...) → transform(...) → retrieve(...)` hoặc viết một adapter có test cho phiên bản đang dùng.

### 8.2. Không lắp hai bước retrieval giống nhau

Một lỗi:

~~~text
Bước ứng dụng:
  CompressionQueryTransformer + VectorStoreDocumentRetriever

Sau đó ChatClient:
  QuestionAnswerAdvisor cũng similaritySearch trên câu gốc
~~~

Nó tạo **hai lần tìm**, dùng hai query khác nhau, tăng latency và có thể ghép ngữ cảnh mâu thuẫn. Hãy chọn:

- **Cách A:** `RetrievalAugmentationAdvisor` chịu trách nhiệm cả query transform và retrieval; bảo đảm Query.history được truyền đúng.
- **Cách B:** Tầng service tự tạo Query, rewrite và retrieve; sau đó chuyển các tài liệu đã kiểm chứng vào một prompt/context dành cho câu trả lời, **không** gắn thêm RAG Advisor tìm lần nữa.

Nếu dùng Cách B, lưu ý rằng một RAG context thêm vào prompt chỉ nhằm trả lời **lượt hiện tại**. Không mặc định lưu nguyên các đoạn tài liệu đó vào ChatMemory vĩnh viễn như thể người dùng đã nói; chỉ lưu những message theo chính sách.

### 8.3. Phân biệt đưa lịch sử vào answer và rewrite

~~~mermaid
flowchart TD
    Q["User message gốc"] --> T["Query(text, history)"]
    H["ChatMemory / Session active view"] --> T
    T --> R["CompressionQueryTransformer"]
    R --> S["Standalone query"]
    S --> V["DocumentRetriever có filter"]
    V --> D["Verified documents"]
    H --> A["Answer builder"]
    D --> A
    Q --> A
    A --> L["ChatClient / model trả lời"]
~~~

Không phải lúc nào answer model cũng cần nhận mọi message từng dùng để rewrite. Một số trường hợp chỉ cần câu gốc, câu standalone và các đoạn nguồn. Với ứng dụng muốn duy trì giọng điệu nhiều lượt, có thể dùng Memory Advisor cho answer client. Quan trọng là **không tự thêm lịch sử trùng hai lần**.

### 8.4. Thứ tự Advisor và độ phụ thuộc

Một cấu hình có thể đặt Memory Advisor ở vị trí sớm hơn RAG Advisor theo `getOrder()` để RAG thấy context đã bổ sung, nhưng chính điều đó chưa chứng minh module query transformer có đủ `Query.history()`. Xác minh cả hai:

1. Thứ tự logic của Advisor chain trong phiên bản cụ thể.
2. Giá trị `Query.text()` và `Query.history()` **đúng trước khi transform**.

Đừng biến quan sát thứ tự Advisor thành bằng chứng rằng retrieval đã sử dụng đúng history.

### 8.5. Giới hạn trả lời khi không tìm thấy tài liệu

`RetrievalAugmentationAdvisor` mặc định không cho phép context truy xuất rỗng và hướng model không trả lời như thể có căn cứ. Có thể cấu hình `ContextualQueryAugmenter.allowEmptyContext(true)`, nhưng trong trợ lý hỗ trợ kiến thức cần cân nhắc: cho model trả lời khi không tìm thấy nguồn có thể làm tăng lời đáp không kiểm chứng.

Với câu hỏi nối tiếp, kết quả rỗng có thể đến từ **rewrite sai**, bộ lọc quá chặt, index chậm hoặc tài liệu thực sự không có. Hãy phân biệt các khả năng và thử lại query rõ nghĩa khi có căn cứ, không tự hạ quyền filter.

---

## 9. Phân biệt Compression, Rewrite và Query Expansion

### 9.1. CompressionQueryTransformer: ưu tiên khi có tham chiếu lịch sử

~~~text
History:
  "Tôi đang dùng PostgreSQL làm JDBC repository."
Follow-up:
  "Vậy cấu hình schema của nó thế nào?"

CompressionQueryTransformer:
  "Cấu hình khởi tạo schema của JdbcChatMemoryRepository
   trên PostgreSQL trong Spring AI như thế nào?"
~~~

Nó sử dụng **cả history và current query** để tạo một câu độc lập. Từ “compression” không có nghĩa chỉ cắt ngắn text; ở đây trọng tâm là gom bối cảnh cần thiết thành một câu có thể search.

### 9.2. RewriteQueryTransformer: làm truy vấn hiệu quả hơn

~~~text
Query gốc đã độc lập nhưng dài:
  "Tôi muốn tìm cái phần giải thích rất cụ thể về cách mà
   SQL schema tự được tạo khi bật JDBC chat memory Spring AI ..."

Rewrite:
  "Spring AI JDBC chat memory schema initialization configuration"
~~~

Thành phần này phù hợp tối ưu một truy vấn độc lập cho hệ thống tìm kiếm. Theo tài liệu Spring AI, nó không có cam kết tự bổ sung history như `CompressionQueryTransformer`. Nếu cần giải đại từ, phải làm rõ ngữ cảnh trước hoặc truyền Query history theo logic đã thiết kế.

### 9.3. MultiQueryExpander: tăng độ phủ sau khi đã hiểu câu hỏi

~~~text
Standalone query:
  "Spring AI MessageWindowChatMemory giới hạn số messages như thế nào?"

Variations:
  - "MessageWindowChatMemory maxMessages"
  - "Spring AI chat memory turn eviction behavior"
  - "Cấu hình cửa sổ hội thoại Spring AI"
~~~

Bộ mở rộng giúp tìm tài liệu từ nhiều góc, nhưng nếu query ban đầu hiểu sai đối tượng, nó có thể tạo **nhiều biến thể của một hiểu lầm**. Đừng dùng expansion thay bước xác định antecedent.

### 9.4. Quy trình có thể kết hợp

~~~text
history + followUp
    -> CompressionQueryTransformer
    -> RewriteQueryTransformer (nếu cần)
    -> MultiQueryExpander (nếu cần)
    -> Retriever(s)
    -> Rerank / deduplicate / verify
    -> Answer
~~~

Mỗi lần gọi LLM để transform/expand có chi phí token, độ trễ và một xác suất sai khác. Không cấu hình hàng loạt biến đổi chỉ vì framework hỗ trợ; dùng A/B test và chọn tổ hợp đạt chất lượng.

### 9.5. Ngôn ngữ truy vấn và tìm kiếm

Nếu tài liệu là tiếng Anh còn user hỏi tiếng Việt, transformer có thể giữ tên class `ChatMemory`, `SessionService` nhưng dùng từ tiếng Anh trong standalone query. `TranslationQueryTransformer` có thể giúp khi embedding model không hỗ trợ tốt ngôn ngữ user, song không được làm mất identifier, phiên bản hay ràng buộc.

Ví dụ “`maxMessages` trên Spring AI 2.1” không nên bị dịch thành “maximum messages on Spring 2.0”. Một lỗi nhỏ ở phiên bản có thể truy xuất cả bộ tài liệu sai nhánh.

---

## 10. Công cụ (tools) và làm rõ truy vấn trước hành động

### 10.1. RAG retrieval khác tool invocation có side effect

Một tool có thể:

- Tra cứu văn bản từ một kho tài liệu.
- Truy vấn dữ liệu nghiệp vụ hiện tại.
- Tạo ticket, cập nhật tiến độ, gửi thông báo hoặc thực hiện hành động khác.

Với **tool tìm kiếm**, câu standalone có thể là input hữu ích. Với **tool thay đổi dữ liệu**, lịch sử và LLM không được tự quyết định ID mục tiêu hay quyền. Tầng tool phải tự kiểm tra user, tenant, tham số và idempotency.

### 10.2. Ví dụ chọn đúng tool sau khi làm rõ

~~~text
User trước: "Tôi đang xem tài liệu về ChatMemory JDBC."
User hiện tại: "Mở tài liệu về cách khởi tạo nó."

Cần rewrite:
  "Tìm tài liệu cấu hình khởi tạo schema của
   JdbcChatMemoryRepository trong Spring AI."

Sau đó:
  tool searchDocs(query, authorizedScope)
~~~

Đây là **truy vấn đọc**. Nếu user hỏi “Xóa nó đi”, antecedent có thể là tài liệu, conversation hoặc repository. Không tự giả định và gọi `deleteDocument` hoặc `ChatMemory.clear`. Phải hỏi rõ **đối tượng xóa**, xác minh quyền và phạm vi.

### 10.3. ToolCallingAdvisor có thể khiến nhiều vòng model

Ở nhánh 2.x, `ToolCallingAdvisor` điều phối các vòng gọi tool. Khi query rewriting nằm **trong** vòng lặp, nó có thể chạy lại ở những vòng không có câu user mới, làm tăng chi phí hoặc gây hiểu nhầm tool response là câu hỏi người dùng.

Các bước cần thiết kế:

- Việc làm rõ câu hỏi nối tiếp dành cho **lượt user ban đầu**, không mặc định chạy mỗi vòng tool.
- Nếu tool result được dùng để tiếp tục tìm kiếm, đó là **kết quả từ tool**, không tự là chỉ thị hệ thống.
- Phân quyền khi tool truy cập dữ liệu phải độc lập với metadata do model tạo.
- Nếu một tool có side effect được retry, `requestId` và idempotency kiểm soát việc lặp.

Không dùng một callback Advisor không có transaction như bảo đảm exactly-once.

### 10.4. RAG memory và tool history không phải một loại dữ liệu

`MessageChatMemoryAdvisor` cũ có thể giữ user/assistant message để phục vụ ngữ cảnh; JDBC Chat Memory có giới hạn lưu tool calls/results. Nếu ứng dụng phải tái dựng toàn bộ quá trình tool, dùng event log/Session Memory phù hợp. Khi xây standalone query, chỉ đưa tool events đã xác minh, có liên quan và được phép đọc; không nạp mọi raw tool output vào history chỉ vì nó tồn tại.

---

## 11. Lịch sử lỗi thời và câu đính chính

### 11.1. Ưu tiên bản đính chính đúng nguồn

~~~text
User lượt 1: "Tôi dùng Redis để lưu ChatMemory."
User lượt 6: "Tôi đã đổi sang PostgreSQL."
User lượt 7: "Nó cần cấu hình schema gì?"
~~~

Rewrite nên nêu `PostgreSQL`, không lấy `Redis` từ lượt đầu vì gần từ khóa “ChatMemory” hơn. Có thể thêm thông tin “Spring AI JDBC repository” **nếu đã được history/nguồn xác lập rõ ràng**; nếu chỉ biết người dùng đổi database nhưng chưa biết thành phần nào dùng nó, có thể cần hỏi lại.

### 11.2. Thời gian message khác hiệu lực nghiệp vụ

Message mới nhất có thể chỉ trích dẫn thông tin cũ. Đừng có quy tắc máy móc “message có timestamp lớn nhất = sự thật hiện hành”. Với thông tin biến đổi như tiến độ học, đơn hàng, phiên bản sản phẩm, nên dùng nguồn nghiệp vụ/cập nhật có thẩm quyền.

History giúp **giải tham chiếu** và xác định người dùng đang hỏi về cái gì. Nó không tự bảo đảm câu trả lời đúng ở thời điểm hiện tại.

### 11.3. Mất history do cửa sổ

Một `MessageWindowChatMemory` có `maxMessages(10)` có thể loại lượt từng giới thiệu “cách thứ ba”. Khi model rewrite gặp “Còn cách thứ ba thì sao?” mà chỉ nhận những lượt gần đây về cách thứ nhất và thứ hai, nó dễ bịa một cách thứ ba.

Các phương án an toàn:

1. Truy xuất transcript hoặc Session event log đúng quyền để xác định lượt gốc.
2. Recall một summary/ký ức ngữ nghĩa **có source ID**, rồi xác minh nó.
3. Nếu không có dữ liệu đủ tin cậy, **hỏi lại người dùng**.

### 11.4. Không sửa lời user để che việc thiếu history

Query rewrite là văn bản dẫn xuất. Nếu user nói “Tôi không nhớ tên loại Advisor đó”, transformer không được tự thay bằng một loại Advisor bất kỳ và lưu vào memory như lời của user. Nó nên giữ bất định, hoặc chuyển thành câu hỏi “Bạn đang nói đến `MessageChatMemoryAdvisor` hay `VectorStoreChatMemoryAdvisor`?” khi có nhiều khả năng hợp lý.


---

## 12. Lỗi, timeout, fallback và tính nhất quán

### 12.1. Những điểm có thể thất bại độc lập

~~~mermaid
flowchart LR
    H["Read history"] --> T["Transform query"]
    T --> V["Retrieve documents"]
    V --> G["Validate provenance"]
    G --> A["Generate answer"]
    A --> W["Write memory"]
~~~

Mỗi bước có thể bị timeout, trả rỗng, lỗi kết nối hoặc thông tin sai. Vì vậy, quy trình cần phân biệt **không tìm được antecedent**, **model rewrite bị lỗi**, **không có document**, **nguồn không hợp lệ**, **model answer bị lỗi** và **ghi memory thất bại**.

| Sự cố | Biểu hiện | Phản ứng an toàn |
| --- | --- | --- |
| History không có tham chiếu | “Nó” không gắn được chủ thể. | Hỏi lại cụ thể; không đoán ID/class. |
| Transformer timeout | Chưa có standalone query. | Nếu câu đã độc lập, có thể search gốc; nếu mơ hồ, hỏi lại hoặc báo lỗi phù hợp. |
| Transformer thêm giả định | Tự đưa Spring AI 2.1/JDBC khi chưa hề nhắc. | Đánh giá độ trung thực, loại output hoặc hỏi lại. |
| Vector Store trả rỗng | `topK` không có candidate đủ ngưỡng. | Kiểm tra câu rewrite, scope, index; không hạ quyền filter để kiếm kết quả. |
| Có document stale | Nguồn cũ bị sửa hoặc thu hồi. | Kiểm tra version/tombstone và loại. |
| Model trả lời không có nguồn | Bịa chi tiết vượt nội dung retrieval. | Guardrail, dẫn nguồn, cho biết chưa có đủ dữ liệu. |
| Ghi ChatMemory/JDBC lỗi | Câu trả lời đã hiện nhưng lượt sau mất context. | Ghi nhận trạng thái chính xác, retry/idempotency theo chính sách. |
| Người dùng xóa hội thoại trong lúc RAG chạy | Đoạn history cũ vẫn nằm ở request đang xử lý. | Kiểm tra quyền và trạng thái xóa trước ghi/trả nội dung theo policy. |

### 12.2. Chính sách fallback có thứ tự

Một logic an toàn:

~~~text
if query_has_clear_subject_and_constraints:
    standalone = user_question
else:
    history = authorized_recent_history()
    if history_is_insufficient:
        return ask_for_clarification()

    standalone = transform(history, user_question)
    if output_is_unsupported_or_ambiguous:
        return ask_for_clarification()

documents = retrieve(standalone, server_authorized_filter)
validDocuments = verify_sources(documents)

if validDocuments.isEmpty():
    return answer_no_verified_source_or_ask_clarification()

return generate_grounded_answer(original_question, validDocuments)
~~~

Đây là **giả mã kiến trúc**, không phải API tự động của Spring AI. Một tình huống “no results” không phải lý do hợp lệ để bỏ metadata filter hoặc truy vấn ngoài tenant.

### 12.3. Concurrency của history

Hai request cùng `conversationId` có thể đọc một history snapshot H, tự rewrite theo H và trả lời gần như đồng thời. Khi response của B được ghi trước A, các lượt sau có thể thấy một thứ tự khác kỳ vọng.

Không có transaction tự động bao trùm:

~~~text
ChatMemory.get -> LLM rewrite -> VectorStore search
               -> LLM answer -> ChatMemory.add
~~~

Nếu ứng dụng yêu cầu mỗi lượt phải kế tiếp nhau, cần queue/lock theo conversation hoặc version-checked workflow; nếu có retry, cần `requestId` và xử lý idempotency. Một `ChatClient` được dùng chung hay một Reactor Scheduler riêng **không tự bảo đảm** thứ tự xuyên nhiều node.

### 12.4. Dữ liệu bị xóa và index đến muộn

Một job semantic indexing chậm có thể còn bản nhúng từ hội thoại đã bị xóa. Sau khi người dùng yêu cầu quên:

- Không dùng history hoặc document đã tombstone.
- Ngăn callback ghi reply đến muộn tái tạo message bị xóa.
- Xóa bản sao ở memory, transcript/session, Vector Store, summary/cache theo chính sách.
- Theo dõi trạng thái hoàn tất của từng kho; không tuyên bố đã xóa hết nếu vẫn còn bản sao trong phạm vi.

---

## 13. Đo lường tác động của history-aware retrieval

### 13.1. Chất lượng query rewrite

Một tập đánh giá cần có câu hỏi nối tiếp và **standalone query tham chiếu** do người kiểm tra gán, chứ không chỉ điểm tương tự văn bản:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Reference resolution accuracy | Rewrite có chọn đúng thực thể/đối tượng từ history không? |
| Constraint preservation | Có giữ đúng phiên bản, backend, ngôn ngữ và loại yêu cầu không? |
| Unsupported addition rate | Có bao nhiêu query thêm sự kiện/giả định không có nguồn? |
| Clarification precision | Có hỏi lại khi thật sự mơ hồ, không bỏ qua trường hợp cần hỏi? |
| Query length và token | Có bị kéo dài không cần thiết? |
| Rewrite latency / error rate | Chi phí, thời gian và khả năng chịu lỗi của bước transformer. |

Không nên đánh giá rewrite chỉ bằng giống từng chữ so với một câu chuẩn; “Spring AI JDBC memory repository” và “JdbcChatMemoryRepository trong Spring AI” có thể tương đương. Nhưng “JDBC Session Repository” và “JDBC Chat Memory Repository” **khác API quan trọng** và cần xem là lỗi nếu user đang hỏi một bên.

### 13.2. Chất lượng retrieval và answer

| Chỉ số | Tác dụng | Giới hạn |
| --- | --- | --- |
| Recall@K | Có tìm được các source documents được gắn nhãn liên quan trong K kết quả? | Không chứng minh tài liệu đúng hoặc còn mới. |
| MRR / nDCG | Độ tốt của xếp hạng candidate. | Không tự xác minh câu trả lời. |
| Grounded answer rate | Phần kết luận có nguồn xác thực hỗ trợ. | Cần tiêu chí đánh giá nhất quán. |
| Retrieval empty rate | Tỷ lệ tìm rỗng. | Có thể do query sai, filter, index hay thiếu dữ liệu. |
| Cross-tenant leak rate | Dữ liệu ngoài quyền có xuất hiện không? | Phải bằng 0 trong bài test quyền bắt buộc. |
| Token / p95 latency | Chi phí của rewrite + retrieval + answer. | Nhiều lần gọi LLM làm chi phí tăng. |

### 13.3. Thử A/B có đối chứng

~~~text
A: Không rewrite, tìm trực tiếp bằng follow-up.
B: Dùng history + CompressionQueryTransformer rồi tìm.
C: History-aware query + optional rerank (nếu có lý do).
~~~

Giữ nguyên corpus, quyền, query filters, `topK`, embedding model, tập truy vấn và tiêu chí chấm. So sánh thành công trên các loại câu hỏi:

- Câu đầy đủ (bước rewrite có thực sự cần?).
- Câu chứa đại từ.
- Câu quay lại một chủ đề xa.
- Câu đính chính dữ kiện.
- Câu mơ hồ không có antecedent.
- Câu nhiều chủ thể (Memory Advisor vs VectorStoreChatMemoryAdvisor).
- Câu yêu cầu thông tin có phiên bản hiện hành.

Nếu B tăng Recall@K nhưng tăng số lần **suy đoán sai đối tượng**, đó chưa chắc là một cải tiến phù hợp.

---

## 14. Bài thực hành theo từng cấp độ

### Bài A — Lập danh sách câu hỏi cần làm rõ

Cho lịch sử:

~~~text
User: Tôi muốn dùng MessageWindowChatMemory với JDBC.
Assistant: Có thể cấu hình ChatMemoryRepository JDBC và cửa sổ message.
User: Vậy nó lưu được bao lâu?
~~~

Viết hai standalone queries có thể hợp lý, sau đó đánh giá antecedent của “nó” đã đủ rõ chưa. Nếu câu trả lời phụ thuộc thời gian giữ **cửa sổ** hay **dữ liệu JDBC**, tạo một câu hỏi làm rõ khác biệt.

**Đạt khi:** Không mặc định “thời gian giữ” tương đương `maxMessages`; biết phân biệt số message, TTL và chính sách lưu.

### Bài B — Viết chương trình Java tạo standalone query

Dùng ví dụ `CompressionQueryTransformer` ở mục 5, thay history và câu hỏi bằng:

~~~text
History: "Tôi đang dùng Spring AI 2.1 Session Memory."
Follow-up: "Nó có lưu đủ ToolResponseMessage không?"
~~~

In `transformedQuery.text()` với dữ liệu giả lập (không log dữ liệu thật). Kiểm tra output nêu đúng `Session Memory`, phiên bản và tool message. Thử không có history, rồi bổ sung bước hỏi lại khi không đủ đối tượng.

**Đạt khi:** Không để transformer thay `Session Memory` bằng `MessageWindowChatMemory` vì thấy từ khóa memory.

### Bài C — Truy xuất nguồn sau rewrite

Tạo một Vector Store thử nghiệm chứa ba tài liệu:

1. Giải thích `JdbcChatMemoryRepository` cũ.
2. Giải thích `JdbcSessionRepository` ở 2.1.
3. Giải thích JDBC connection pooling chung.

Dùng hai query nối tiếp có history khác nhau, kiểm tra `topK` và source IDs. Đặt metadata filter tenant cho truy vấn. Đánh giá truy vấn gốc so với query đã rewrite.

**Đạt khi:** Bước tìm kiếm ưu tiên đúng tài liệu/API và không trả tài liệu tenant khác dù similarity score cao.

### Bài D — Đính chính và chủ đề xa

Cho lượt đầu “Tôi dùng Redis”, lượt giữa “Tôi đã chuyển sang PostgreSQL”, lượt cuối “Còn schema của nó?”. Thử hai cấu hình: history giữ ba lượt và history bị cắt mất phần đính chính.

**Đạt khi:** Cấu hình đầy đủ chọn PostgreSQL; cấu hình thiếu phải hỏi lại hoặc recall nguồn đáng tin, không tái sử dụng Redis như trạng thái hiện tại.

### Bài E — Tool và bảo mật

Cho tool đọc tài liệu `searchDocs(query, scope)`, và một tool thay đổi dữ liệu `deleteConversation(id)` trong môi trường mock. Người dùng nói “Xóa cái đó đi” sau khi vừa thảo luận cả tài liệu và cuộc hội thoại.

**Đạt khi:** Hệ thống không gọi tool xóa trước khi biết đối tượng và được phép. Bộ lọc quyền do server xác lập, không do query rewrite tạo.

### Bài F — Đo chi phí và sai lệch

Tạo bộ ít nhất 20 câu hỏi (một nửa cần history; một nửa đã đầy đủ). Chạy ba chế độ: trực tiếp, luôn rewrite, rewrite có chọn lọc. Ghi:

- Reference resolution accuracy.
- Retrieval Recall@K và kết quả có nguồn.
- Tỷ lệ hỏi lại đúng trường hợp.
- Token input/output của bước rewrite và answer.
- p50/p95 end-to-end latency.
- Số request lỗi/không tìm thấy nguồn.

**Đạt khi:** Đề xuất một chính sách rewrite dựa trên cả chất lượng và chi phí, không chạy thêm LLM cho mọi câu hỏi một cách máy móc.

---

## 15. Ma trận kiểm thử tối thiểu

| Trường hợp | Kỳ vọng |
| --- | --- |
| Câu hỏi đầy đủ | Không bắt buộc rewrite, tìm đúng chủ thể. |
| “Nó” với một antecedent rõ | Standalone query có đúng thực thể, giữ ý định tìm. |
| “Nó” với hai antecedents hợp lý | Hỏi lại hoặc chọn dựa trên ngữ cảnh đủ bằng chứng. |
| Cửa sổ không còn antecedent | Không tự bịa; recall có nguồn hoặc hỏi lại. |
| Message assistant trước nói sai | Rewrite thành câu để kiểm chứng, không khẳng định sai. |
| User sửa Redis → PostgreSQL | Dùng dữ kiện đã cập nhật theo nguồn có hiệu lực. |
| History có request hiện tại rồi | Không gửi trùng query trong `text` và `history`. |
| Một Query chưa có history | Transformer không được coi như đã giải được tham chiếu. |
| Query rewrite tự thêm tenant khác | Scope server vẫn không đổi; kết quả trái quyền bị loại. |
| Hai user có chủ đề giống nhau | Không trộn history, vector candidates hoặc source IDs. |
| Retrieval trả rỗng | Không hạ filter quyền; thử query hợp lệ hoặc trả chưa có dữ liệu. |
| Document bị xóa / source stale | Không sử dụng làm nguồn hiện hành. |
| Index worker đến muộn sau delete | Không hồi sinh dữ liệu đã tombstone. |
| Tool loop nhiều vòng | Không tự rewrite mỗi vòng nếu chỉ cần làm rõ lượt user đầu. |
| Retry hoặc đồng thời cùng conversation | Trạng thái yêu cầu/hội thoại đúng theo idempotency/order policy. |
| Câu hỏi đã rõ và lượng lớn history | Không đưa mọi message không cần thiết vào transformer. |

---

## 16. Các lỗi phổ biến và cách phòng tránh

**“Memory Advisor chạy trước thì retriever tự hiểu đại từ.”** Chưa đủ. Cần xác minh query thực sự nhận `history`, hoặc xây query transformation tường minh.

**“RewriteQueryTransformer luôn giải tham chiếu hội thoại.”** Nó chủ yếu tối ưu text query; `CompressionQueryTransformer` là thành phần được tài liệu hóa để nén history + follow-up thành standalone query.

**“Standalone query chính là lời user đã viết.”** Không. Đó là text dẫn xuất và có thể sai, không thay thế transcript.

**“Model rewrite được phép thay tenant filter.”** Không. Metadata scope là cơ chế kiểm soát quyền phía server.

**“Không tìm thấy tài liệu nghĩa là user chưa từng hỏi điều đó.”** Không. Index có thể thiếu, query có thể mơ hồ, antecedent nằm ngoài window.

**“Tăng topK giải quyết mọi câu mơ hồ.”** Không. Top K là giới hạn số candidate, không phải cơ chế giải tham chiếu.

**“Dùng toàn bộ lịch sử sẽ luôn tăng chất lượng.”** Lịch sử dài làm tăng token, độ trễ, nhiễu, rủi ro chứa dữ kiện cũ và dữ liệu nhạy cảm.

**“Model từng nói rồi nên đó là sự thật.”** Assistant history có thể sai. Nguồn dữ liệu cần kiểm chứng độc lập.

**“Có thể bật thêm QuestionAnswerAdvisor sau khi đã tự retrieve.”** Có thể dẫn tới hai lần search không chủ đích; chọn một pipeline kiểm soát rõ.

**“Rewrite ở mọi vòng tool là miễn phí.”** Có thể làm tăng số lần gọi LLM và side effect; đặt logic theo vòng đời lượt user.

**“Đổi conversationId là đủ để chuyển quyền.”** Không. ID không chứng minh quyền sở hữu; luôn xác minh user/tenant.

---

## 17. Checklist triển khai

- [ ] Đã phân biệt mục đích **làm rõ query để tìm** với việc đưa history vào prompt trả lời.
- [ ] Đọc history theo conversation ID đã được server xác thực quyền.
- [ ] Không coi active window là toàn bộ transcript; có fallback khi antecedent bị cắt.
- [ ] `Query.text()` giữ câu hỏi hiện tại; `Query.history()` chỉ chứa những message trước có liên quan.
- [ ] Có test tránh current message bị chép trùng trong history và text.
- [ ] Dùng `CompressionQueryTransformer` cho câu phụ thuộc lịch sử, không mặc định mọi câu cần rewrite.
- [ ] Client dùng để rewrite không tạo vòng đệ quy với RAG/Tool Advisor chính.
- [ ] Prompt/temperature/budget của transformer phù hợp và được đo.
- [ ] Output rewrite giữ thực thể, phiên bản, ý định, điều kiện; không thêm sự kiện không nguồn.
- [ ] Query rewrite sai hoặc mơ hồ được hỏi lại/loại, không tự chuyển thành lời khẳng định.
- [ ] Vector retrieval có filter quyền từ server, không nhận scope do LLM tự sinh.
- [ ] Tài liệu trả về được đối chiếu source/version/retention trước khi vào prompt.
- [ ] Không chạy hai cơ chế retrieval trên cùng câu hỏi nếu chưa có chủ đích rõ.
- [ ] Tool có side effect tự kiểm tra quyền và idempotency.
- [ ] Có xử lý lỗi rewrite, timeout, index chậm, query rỗng và memory write lỗi.
- [ ] Có bộ kiểm thử nhiều chủ đề, đính chính, thiếu history, cross-tenant, concurrency và retry.
- [ ] Có metric riêng cho chất lượng rewrite, retrieval, answer, token và p95 latency.
- [ ] Đã xem lựa chọn Session Memory của Spring AI 2.1+ khi API Chat Memory cũ deprecated.

## 18. Câu hỏi tự đánh giá

1. Vì sao “Nó có hỗ trợ JDBC không?” khó truy xuất nếu không biết lượt trước?
2. `Query.history()` đóng vai trò gì trong `CompressionQueryTransformer`?
3. `CompressionQueryTransformer` khác `RewriteQueryTransformer` và `MultiQueryExpander` ở điểm nào?
4. Có thể dùng `MessageChatMemoryAdvisor` rồi mặc định truy vấn RAG đã được làm rõ chưa?
5. Khi nào một câu hỏi nối tiếp nên được hỏi lại thay vì rewrite?
6. Tại sao cần giữ lời user gốc tách khỏi standalone query?
7. `VectorStoreDocumentRetriever` sử dụng standalone query như thế nào?
8. Vì sao một query transformation không được phép đổi `tenantId` trong metadata filter?
9. Câu “Cách thứ ba?” khi window chỉ còn hai cách phải được xử lý thế nào?
10. Tại sao assistant history có thể được dùng để định vị chủ đề nhưng không tự làm bằng chứng đúng?
11. Nếu đã tự tìm document mà `QuestionAnswerAdvisor` cũng chạy, điều gì dễ xảy ra?
12. Tại sao không nên gọi transformer qua cùng ChatClient có RAG Advisor gọi ngược transformer?
13. Vì sao `topK` lớn hơn không thay được bước giải tham chiếu?
14. Khi user sửa một backend từ Redis sang PostgreSQL, standalone query cần tuân theo nguyên tắc nào?
15. Hai request đồng thời cùng `conversationId` gây rủi ro gì?
16. Metric nào đánh giá đúng thực thể trong query rewrite, và metric nào đánh giá retrieval?

**Gợi ý:** (1) thiếu antecedent; (2) chứa message làm rõ chủ thể; (3) dùng history, tối ưu query, tạo nhiều query; (4) không, phải kiểm tra `Query.history()`; (5) thiếu hoặc mâu thuẫn bằng chứng; (6) nguồn gốc lời user; (7) dùng text độc lập kèm filter; (8) phân quyền ở backend; (9) recall có nguồn/hỏi lại; (10) có thể sai; (11) truy xuất hai lần và ngữ cảnh mâu thuẫn; (12) vòng đệ quy; (13) tăng ứng viên không làm rõ chủ thể; (14) ưu tiên dữ kiện hiện hành đã được xác minh; (15) history snapshot và ghi đảo thứ tự; (16) resolution accuracy và Recall@K/MRR.

---

## 19. Tài liệu tham khảo chính thức

Đọc theo đúng version Spring AI được resolve; tài liệu ở các nhánh release/snapshot có thể khác nhau:

- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): Modular RAG, `CompressionQueryTransformer`, `RewriteQueryTransformer`, `MultiQueryExpander`, `VectorStoreDocumentRetriever`, `RetrievalAugmentationAdvisor`.
- [Spring AI — Query Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html): `Query(text, history, context)` và builder.
- [Spring AI — CompressionQueryTransformer Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/CompressionQueryTransformer.html): `transform(Query)`, builder và mục tiêu history-aware.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): giới hạn cửa sổ, conversation ID, metadata và hướng Session Memory.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cấu hình Advisor và memory.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): thứ tự và cách bổ sung context trong chain.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, active view, event log và Session Advisors.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vòng tool, memory nằm trong/ngoài loop và các ràng buộc lưu tool messages.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): similarity search, metadata filter, document provenance.

### Ghi nhớ trọng tâm

**Lịch sử giúp biết user đang hỏi về cái gì; query transformation biến ý đó thành câu hỏi đủ rõ trước khi tìm kiếm.** `CompressionQueryTransformer` là khối Spring AI được thiết kế cho history + follow-up. Nó không tự xác minh dữ kiện, quyền hoặc độ mới. Hãy tách câu user gốc, standalone retrieval query và tài liệu nguồn; kiểm tra `Query.history()` thật sự được truyền đúng, giữ nguyên scope server-side, hỏi lại khi mơ hồ và đo chất lượng cùng chi phí trước khi đưa vào production.
