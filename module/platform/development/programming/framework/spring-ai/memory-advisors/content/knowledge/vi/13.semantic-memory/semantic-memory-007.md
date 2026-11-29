# Đánh đổi giữa độ liên quan, tính mới và thứ tự thời gian

> **Chương:** Bộ nhớ ngữ nghĩa  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Ngữ cảnh:** Quản lý hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository`, Advisor của `ChatClient` và truy hồi ký ức từ `VectorStore`. Bài nhấn mạnh tính đúng của thông tin, quyền riêng tư, chi phí và tính nhất quán.  
> **Nhánh thực hành:** Spring AI **2.0.x**; ví dụ Java dùng Java 17+. Phần lưu ý cuối bài so sánh với Spring AI 2.1.x.

## 1. Vấn đề: “liên quan nhất” chưa chắc “đúng nhất”

Trợ giảng AI có thể được hỏi: **“Theo kế hoạch mới nhất, tôi sẽ học phần nào vào thứ Sáu?”**. Hệ thống có hàng trăm thông điệp đã được lưu trong Vector Store. Một thông điệp cũ ghi “Thứ Sáu học JDBC” rất giống với câu hỏi hiện tại, trong khi thông điệp mới hơn nói “Đổi lịch, thứ Sáu học Spring AI Memory Advisors”.

Nếu chỉ tìm những vector gần nhất, mô hình có thể trả lời **JDBC**, dù học viên đã đổi lịch. Nếu chỉ lấy những thông điệp mới nhất, hệ thống lại có thể bỏ sót một sở thích lâu dài đã được nói từ vài tuần trước. Nếu sắp xếp các kết quả theo điểm tương đồng rồi cho model đọc như một transcript, thứ tự các sự kiện sẽ bị đảo.

Một hệ thống semantic memory tốt phải cân nhắc ba tiêu chí **độc lập**:

| Tiêu chí | Câu hỏi cần trả lời | Tín hiệu thường dùng | Rủi ro nếu ưu tiên tuyệt đối |
| --- | --- | --- | --- |
| **Độ liên quan (relevance)** | Ký ức nào nói về chủ đề câu hỏi? | Similarity của embedding, điểm reranker, từ khóa, entity | Chọn thông tin rất giống nhưng đã lỗi thời |
| **Tính mới (recency/freshness)** | Dữ kiện nào được cập nhật gần đây? | `occurredAt`, `recordedAt`, phiên bản, trạng thái hiệu lực | Bỏ quên sự thật cũ nhưng vẫn đúng |
| **Thứ tự thời gian (chronology)** | Các sự kiện diễn ra theo trình tự nào? | `conversationId`, `sequenceId`, timestamp, quan hệ sửa đổi | Không chọn ra ký ức liên quan nếu chỉ đọc tuần tự mọi thứ |

**Không thể thay thế ba tiêu chí cho nhau.** Similarity không mang nghĩa “đúng hiện tại”; thời gian gần nhất không bảo đảm liên quan; sắp theo thời gian chỉ thay đổi **cách trình bày**, không tự chứng minh tính hiệu lực của dữ kiện.

Sau bài này, bạn sẽ biết giải thích các đánh đổi, thiết kế metadata, sử dụng `VectorStoreChatMemoryAdvisor` đúng phạm vi, xây pipeline lọc–truy hồi–xếp hạng lại–khôi phục thứ tự và kiểm thử trường hợp dữ kiện bị sửa đổi.

## 2. Ba loại “bộ nhớ” trong một ứng dụng Spring AI

### 2.1. Cửa sổ thông điệp gần đây

`MessageWindowChatMemory` quản lý một tập message theo conversation ID, thường là những lượt gần nhất. `MessageChatMemoryAdvisor` đưa chúng vào prompt như những đối tượng `Message` có role. Khi `maxMessages` bị vượt, các lượt cũ có thể bị loại khỏi **active memory**, ngay cả khi chúng vẫn cần được nhớ lâu dài.

Ưu điểm: dễ giữ mạch đối thoại mới diễn ra và trật tự USER/ASSISTANT. Nhược điểm: không tìm lại được một sự kiện rất cũ chỉ vì sự kiện đó có ý nghĩa với câu hỏi hiện tại.

### 2.2. Bộ nhớ ngữ nghĩa (semantic memory)

`VectorStoreChatMemoryAdvisor` sử dụng `VectorStore` để lưu và truy hồi những message **gần với truy vấn về ý nghĩa**. Với Spring AI 2.0.x, nó gắn kết quả vào **phần system prompt dưới dạng văn bản**, không tái tạo toàn bộ message history theo thứ tự thời gian. Nó phù hợp khi kho ký ức lớn, chủ đề có thể được hỏi lại sau nhiều lượt.

Ưu điểm: truy hồi những ký ức liên quan dù đã rất cũ và dùng cách diễn đạt khác. Nhược điểm: similarity search thường xếp theo **độ gần vector**, không bảo đảm dữ kiện được chọn là bản cập nhật gần nhất hoặc nằm đúng vị trí trong một cuộc hội thoại nhiều bước.

### 2.3. Lịch sử đầy đủ có thứ tự

Đây là kho transcript/event log do ứng dụng thiết kế để lưu các sự kiện theo `conversationId` và `sequenceId`; có thể sử dụng Spring Data, cơ sở dữ liệu riêng hoặc Session Memory ở nhánh mới. Nó giúp xác định “ai nói gì, vào lượt nào, trước hay sau một quyết định”.

**Chat memory không đồng nghĩa chat history.** `ChatMemoryRepository` và Vector Store phục vụ chiến lược ngữ cảnh, không nên mặc định là hệ thống audit hoàn chỉnh. Khi cần trả lời chính xác “trước khi đổi lịch đã thống nhất gì?”, phải truy xuất timeline có thứ tự và dữ liệu nguồn đáng tin cậy.

```mermaid
flowchart TD
    Q["Câu hỏi hiện tại"] --> R{"Cần thông tin gì?"}
    R -->|Mạch đối thoại gần đây| W["MessageWindowChatMemory<br/>lượt gần nhất, có role"]
    R -->|Thông tin liên quan lâu dài| V["VectorStore<br/>similarity search"]
    R -->|Diễn biến, cập nhật, audit| H["Chat history / event log<br/>sequence + version"]
    W --> P["Kết hợp ngữ cảnh hợp lệ"]
    V --> P
    H --> P
    P --> M["ChatClient / ChatModel"]
```

Không phải request nào cũng phải truy cả ba nguồn. Chọn **nguồn có thẩm quyền theo loại câu hỏi** sẽ giảm độ trễ, token và rủi ro trả lời sai.

## 3. Ví dụ xuyên suốt: thông tin cũ và cập nhật mới

Giả sử cùng một học viên và một cuộc hội thoại có các sự kiện:

| `sequenceId` | Ngày (ví dụ) | Role | Nội dung tóm tắt | Similarity với câu hỏi “thứ Sáu học gì?” |
| ---: | --- | --- | --- | ---: |
| 41 | 10/11/2026 | USER | “Thứ Sáu tôi dự định học JDBC.” | 0,94 |
| 42 | 10/11/2026 | ASSISTANT | “Đã hiểu, kế hoạch là JDBC.” | 0,81 |
| 58 | 22/11/2026 | USER | “Đổi kế hoạch: thứ Sáu học Spring AI Memory Advisors, không học JDBC nữa.” | 0,87 |
| 59 | 22/11/2026 | ASSISTANT | “Đã cập nhật sang Spring AI Memory Advisors.” | 0,78 |
| 65 | 28/11/2026 | USER | “Vậy theo kế hoạch mới nhất, thứ Sáu tôi học gì?” | *Truy vấn hiện tại* |

**Các điểm similarity là số minh họa**, không phải đầu ra đã đo từ model/vector database cụ thể.

Một phép tìm top-2 theo similarity có thể trả **#41 rồi #58**. Nếu model nhầm phần tử đầu là nguồn đúng nhất, nó sẽ nói JDBC. Ngược lại, nếu chỉ chọn ký ức được tạo trong 24 giờ gần nhất thì không tìm thấy cả #41 lẫn #58. Nếu sắp kết quả `#58, #41` nhưng **không ghi rõ thứ tự sự kiện**, model có thể coi JDBC là thay đổi sau cùng.

Kết luận đúng phải dựa trên **bằng chứng cập nhật**:

- #41 là kế hoạch cũ.
- #58 **thay thế** #41 và nêu rõ “không học JDBC nữa”.
- #59 xác nhận việc cập nhật.
- Kế hoạch **hiện hành** là Spring AI Memory Advisors.

Để làm được điều này ổn định, hệ thống không chỉ chấm điểm giống nghĩa. Nó còn cần biết **đối tượng được sửa đổi** (ví dụ `factKey=friday-study-plan`), thời điểm, phiên bản và quan hệ `supersedes`.

## 4. Mô hình dữ liệu đề xuất cho semantic memory

Một `Document` trong Vector Store thường lưu text và metadata. Nên bổ sung metadata theo nghiệp vụ **trước khi đánh embedding**, thay vì chỉ chèn một đoạn văn vào store rồi hy vọng tìm được thứ tự sau này.

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `tenantId` | `tenant-07` | Giới hạn dữ liệu khách hàng/nhóm |
| `userId` | `learner-19` | Quyền đọc ký ức cá nhân |
| `conversationId` | `thread-java-6` | Phân vùng một cuộc hội thoại |
| `eventId` | `evt-000058` | Định danh sự kiện gốc, chống trùng khi index |
| `sequenceId` | `58` | Xác định thứ tự có thẩm quyền trong conversation |
| `occurredAtEpochMs` | mốc thời gian UTC dạng số | Khi sự kiện thực sự xảy ra |
| `recordedAtEpochMs` | mốc thời gian UTC dạng số | Khi hệ thống nhận/ghi sự kiện |
| `factKey` | `friday-study-plan` | Xác định những phiên bản của cùng một dữ kiện |
| `revision` | `2` | Phiên bản cập nhật của dữ kiện |
| `supersedesEventId` | `evt-000041` | Xác định dữ kiện cũ đã bị thay thế |
| `validFrom`, `validTo` | mốc hiệu lực | Dữ kiện áp dụng từ lúc nào đến lúc nào |
| `messageType` | `USER` hoặc `ASSISTANT` | Truy nguyên nguồn phát ngôn |
| `source` | `chat`, `verified-profile` | Phân biệt lời nói với dữ liệu đã kiểm chứng |
| `retentionClass` | `session-only`, `long-term-consented` | Chính sách lưu, xóa và xin phép |

**Không phải mọi trường đều bắt buộc trong mọi hệ thống.** Tối thiểu, hãy giữ owner/scope, `eventId`, thứ tự/nguồn và thời gian khi câu hỏi có yếu tố cập nhật. Với dữ kiện lâu dài có thể thay đổi, thêm `factKey` và revision/hiệu lực.

### 4.1. Timestamp không đồng nghĩa thứ tự logic

`createdAt` hoặc `recordedAt` có thể trùng nhau giữa hai message, bị lệch đồng hồ giữa instance hoặc phản ánh **lúc index**, không phải lúc người dùng phát biểu. Vì vậy:

- Dùng **`sequenceId` duy nhất, tăng đơn điệu theo conversation** làm thứ tự hội thoại.
- Dùng `occurredAt` khi sự kiện thực tế xảy ra, `recordedAt` khi hệ thống ghi nhận; không tự trộn.
- Dùng `validFrom/validTo` khi dữ kiện có thời gian hiệu lực khác thời điểm phát biểu.
- Khi hai thông tin mâu thuẫn, so sánh **cùng `factKey` và authority/version**, không chỉ “timestamp lớn hơn là đúng”.

Ví dụ ngày 28/11 một học viên nói “Tháng trước tôi từng học JDBC” thì nội dung đó được **ghi nhận mới**, nhưng mô tả một sự kiện **đã qua**. Nó không tự ghi đè quyết định học Spring AI hôm nay.

### 4.2. Lưu metadata có phân quyền

Vector Store có thể chia sẻ hạ tầng giữa nhiều tenant. Không nhúng thông tin nhạy cảm như email, API key, số điện thoại hoặc nội dung bí mật vào document ID hay log. Dùng định danh opaque và kiểm tra quyền ở API/service. Metadata filter giúp hạn chế truy hồi nhưng **không thay thế cơ chế phân quyền**.

Không tự ý lưu toàn bộ tin nhắn vào long-term vector memory: một số dữ liệu chỉ được phép giữ trong phiên hoặc cần sự đồng ý rõ ràng. Chính sách `retentionClass` nên quyết định sự kiện nào được index.

## 5. VectorStoreChatMemoryAdvisor: cơ chế sẵn có và giới hạn

Spring AI cung cấp `VectorStoreChatMemoryAdvisor` để tìm message gần nghĩa trong Vector Store và đưa vào ngữ cảnh của `ChatClient`. Ở nhánh 2.0.x, advisor này được cung cấp từ module `spring-ai-vector-store-advisor`, không phải `ChatMemoryRepository`.

Thêm dependency vào dự án đã import Spring AI BOM phù hợp:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
```

Hoặc Gradle:

```groovy
implementation 'org.springframework.ai:spring-ai-vector-store-advisor'
```

Bạn vẫn cần một `VectorStore` bean (ví dụ PGvector/Qdrant/Redis/SimpleVectorStore) cùng `EmbeddingModel` hoặc cấu hình vector store tương ứng và một model starter để tạo `ChatClient`. Chỉ thêm module advisor **không tự cung cấp** vector index hoặc embedding model.

### 5.1. Ví dụ kết nối với ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.VectorStore;

// chatModel và vectorStore đã được cấu hình thành công.
VectorStoreChatMemoryAdvisor semanticAdvisor =
        VectorStoreChatMemoryAdvisor.builder(vectorStore)
                .defaultTopK(8)
                .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultSystem("Bạn là trợ giảng. Phân biệt dữ kiện cũ và cập nhật mới.")
        .defaultAdvisors(semanticAdvisor)
        .build();

String conversationId = "tenant-07:learner-19:thread-6";

String answer = client.prompt()
        .user("Theo kế hoạch mới nhất, thứ Sáu tôi học gì?")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, conversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
        .call()
        .content();
```

Ý nghĩa:

- `defaultTopK(8)` là số ký ức advisor sẽ yêu cầu truy hồi **mặc định**; tham số `TOP_K=5` ghi đè cho **request này**.
- `ChatMemory.CONVERSATION_ID` bắt buộc trên nhánh 2.0.x; framework không tự cấp ID chung.
- Advisor tìm message trong **đúng conversation** dựa trên metadata `conversationId`, rồi đưa kết quả vào **system text** để model sử dụng như dữ liệu lịch sử.
- Theo hướng dẫn Spring AI, dạng memory này phục vụ hội thoại **text-only**, không tự lưu đầy đủ tool responses, system messages hoặc media.

Với nhánh 2.1.x, mã ví dụ dùng `MemoryAdvisor.CONVERSATION_ID` là cách được tài liệu mới trình bày. Cần đối chiếu phiên bản thực tế trước khi thay key/import.

### 5.2. Những gì topK **không** làm được

`TOP_K` là **số candidate** được lấy theo độ tương tự, không phải:

- Số message gần nhất theo thời gian.
- Số lượt hỏi đáp hoàn chỉnh.
- Bảo đảm có một thông điệp đúng nhất.
- Chính sách chỉ lấy các cập nhật mới nhất của `factKey`.
- Ngân sách token hoặc cơ chế ẩn dữ liệu đã hết hạn.

Nếu tăng `topK` từ 5 lên 20, bạn thường tăng độ phủ ứng viên nhưng đồng thời tăng độ dài prompt, chi phí và khả năng đưa thêm thông tin mâu thuẫn. Nếu topK nhỏ, bản cập nhật #58 có thể bị loại ngay từ bước vector search và **không còn cơ hội** được reranker lựa chọn.

**Giới hạn API:** `VectorStoreChatMemoryAdvisor.defaultTopK(...)` không tự bật “ưu tiên mới nhất” hay “sắp xếp theo sequence”. Muốn kết hợp similarity với recency/authority/chronology, cần logic riêng ở tầng retrieval, một Advisor nghiệp vụ, hoặc pipeline RAG được tùy chỉnh.

## 6. Ba chiến lược retrieval và khi nào dùng

### 6.1. Chỉ ưu tiên relevance

Giữ top-k theo vector similarity. Phù hợp với yêu cầu dạng **“Tôi từng nói thích học bằng ví dụ hay lý thuyết?”**, trong đó sở thích lâu dài có thể vẫn còn hiệu lực dù đã được nói từ nhiều tháng trước.

Rủi ro: kế hoạch cũ gần nghĩa nhất có thể thắng bản sửa đổi mới, như ví dụ thứ Sáu.

### 6.2. Chỉ ưu tiên recency

Lấy N message gần nhất hoặc lọc sự kiện sau một mốc thời gian. Phù hợp khi hỏi **“Chúng ta vừa trao đổi điều gì?”** hoặc quy trình ngắn gắn với thao tác gần đây.

Rủi ro: những sở thích, giới hạn hay sự kiện dài hạn được đề cập ít lần sẽ bị quên; message mới chỉ là chuyện không liên quan cũng có thể chiếm hết ngân sách.

### 6.3. Trộn relevance và recency

Lấy một tập ứng viên lớn hơn bằng vector retrieval, rồi ưu tiên bản mới trong số những dữ kiện liên quan. Ví dụ điểm xếp hạng:

\[
\text{finalScore}(m)
= \alpha \cdot \text{relevanceNorm}(m)
+ (1-\alpha)\cdot \text{freshness}(m)
\]

Trong đó:

\[
\text{freshness}(m)
= 2^{-\,\text{ageDays}(m)/h}
\]

- \(\alpha\) thuộc `[0,1]` là trọng số similarity sau chuẩn hóa; \(h\) là **half-life** tính bằng ngày.
- Ví dụ \(h=7\): ký ức cũ 7 ngày có freshness khoảng 0,5; cũ 14 ngày còn khoảng 0,25.
- Với \(\alpha=0{,}8\), ký ức có relevance 0,90 và freshness 0,20 nhận điểm 0,76; ký ức relevance 0,83 và freshness 0,90 nhận điểm 0,844.
- Đây là **công thức minh họa do ứng dụng thiết kế**, không phải mặc định của `VectorStoreChatMemoryAdvisor`.

**Cảnh báo:** không phải score từ mọi Vector Store đều có cùng thang đo. `Document.getScore()` có thể null, là score tương đồng hoặc đã được provider chuyển từ distance. Không trộn trực tiếp các score giữa backend/model khác nhau mà không hiệu chỉnh và kiểm thử. Nếu score không đáng tin cậy, dựa vào rank tương đối hoặc reranker đã hiệu chuẩn.

### 6.4. Phải có bước xử lý mâu thuẫn

Công thức cộng điểm **không đủ** khi hai ký ức thuộc cùng một dữ kiện và một ký ức đã bị sửa. Cần chính sách cứng trước hoặc sau ranking:

1. Nhóm các candidate thuộc cùng `factKey`.
2. Tìm event có authority/version/hiệu lực cao hơn, có quan hệ `supersedes` rõ ràng.
3. Không dùng phiên bản cũ để trả lời “hiện tại” nếu phiên bản đó đã được thay thế.
4. Nếu người dùng hỏi “lịch thay đổi như thế nào?”, **giữ cả các phiên bản** và sắp theo `sequenceId` để thuật lại.
5. Nếu nguồn mâu thuẫn nhưng **không có bằng chứng** xác định bản nào có hiệu lực, trình bày sự không chắc chắn hoặc hỏi làm rõ; không tự tuyên bố bản gần nhất luôn đúng.

Đây là khác biệt giữa **ranking** (tối ưu thứ tự ứng viên) và **temporal truth resolution** (xác định trạng thái hiệu lực của một dữ kiện).

## 7. Quy trình kết hợp cả ba tiêu chí

Một pipeline có kiểm soát:

```mermaid
flowchart LR
    INPUT["Query + user/tenant/thread"] --> AUTH["Kiểm tra quyền & policy"]
    AUTH --> CLASSIFY["Phân loại ý định:<br/>hiện tại / đã từng / vừa rồi / diễn biến"]
    CLASSIFY --> RETRIEVE["Vector topK lớn hơn<br/>+ filter scope"]
    RETRIEVE --> JOIN["Ghép event từ nguồn gốc:<br/>sequence, time, revisions"]
    JOIN --> VALID["Loại hết hạn, trái quyền,<br/>bị thay thế khi hỏi hiện tại"]
    VALID --> RERANK["Rerank: relevance + freshness<br/>+ authority + diversity"]
    RERANK --> ORDER["Sắp theo sequence khi<br/>thuật lại dòng thời gian"]
    ORDER --> PROMPT["Tạo context có nhãn nguồn<br/>và giới hạn token"]
    PROMPT --> MODEL["ChatClient / LLM"]
```

Điều kiện thực hành:

- **Filter theo tenant/user/conversation phải thực hiện trước retrieval**, không chỉ lọc ở client sau khi vector store đã đưa kết quả về. Backend phải xác minh ID và quyền sở hữu.
- Truy vấn semantic cần lấy `topK` đủ rộng để có cơ hội gặp bản cập nhật; nếu bản cập nhật không lọt vào tập candidate, không thuật toán rerank nào “cứu” được.
- Với câu hỏi **“theo kế hoạch mới nhất”**, bổ sung truy vấn theo `factKey`/event store hoặc bộ lọc trạng thái `active` thay vì hy vọng embedding luôn tìm đúng bản.
- **Chỉ những thông điệp được chọn** mới đi vào prompt; tổng số ký tự/message không phải ngân sách token thực tế.
- Khi hiển thị timeline, sắp theo thứ tự gốc **sau khi chọn các sự kiện**; nếu cần toàn bộ lời hỏi và câu trả lời quanh sự kiện, tải thêm các event lân cận từ history.

## 8. Truy hồi metadata đúng phạm vi bằng VectorStore

Ví dụ Spring AI `VectorStore.similaritySearch(SearchRequest)` sau đây là một **đường retrieval tùy chỉnh**, **không phải** tùy chọn tự động của `VectorStoreChatMemoryAdvisor`. Nó cho phép chọn candidate pool trước khi rerank.

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class ConversationMemorySearch {

    private final VectorStore vectorStore;

    public ConversationMemorySearch(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> candidates(
            String query, String tenantId, String conversationId) {

        // Chỉ gọi sau khi service đã kiểm tra người dùng sở hữu ID này.
        var b = new FilterExpressionBuilder();
        var scope = b.and(
                b.eq("tenantId", tenantId),
                b.eq("conversationId", conversationId)).build();

        var search = SearchRequest.builder()
                .query(query)
                .topK(20)
                .similarityThreshold(0.60)
                .filterExpression(scope)
                .build();

        return vectorStore.similaritySearch(search);
    }
}
```

**Giới hạn:** backend Vector Store phải hỗ trợ **metadata filters** tương ứng với các trường `tenantId` và `conversationId`; một số backend yêu cầu tạo index hoặc khai báo schema metadata trước. Giá trị ngưỡng `0.60` chỉ là điểm khởi đầu để đo, không phải chuẩn chung. Không nối trực tiếp giá trị do client nhập vào filter DSL dạng chuỗi khi có DSL biểu thức kiểu mạnh.

Ví dụ này **không mặc nhiên dùng cùng dữ liệu do `VectorStoreChatMemoryAdvisor` ghi**, vì tài liệu advisor chủ yếu bảo đảm `conversationId` và `messageType`. Nếu bạn muốn lọc thêm `tenantId`/`sequenceId`, cần thiết kế **ingestion pipeline** để đưa metadata đó vào `Document`, và kiểm chứng schema/index từ đầu.

### 8.1. Ingest một event text có metadata

```java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;

// Event đã được xác thực, cho phép index lâu dài.
Document event = new Document(
        "Đổi kế hoạch: thứ Sáu học Spring AI Memory Advisors.",
        Map.of(
                "tenantId", "tenant-07",
                "conversationId", "thread-6",
                "eventId", "evt-000058",
                "factKey", "friday-study-plan",
                "sequenceId", 58,
                "occurredAtEpochMs", 1795320000000L,
                "revision", 2));

vectorStore.add(List.of(event));
```

Đoạn ví dụ giả định `vectorStore` là bean đã cấu hình. Thời gian epoch chỉ có tính minh họa; ứng dụng thật phải lấy từ event đã được ghi nhận một cách nhất quán, không tự đặt timestamp bằng thời gian chạy lại batch embedding. Với dữ liệu hết hiệu lực, cần quy tắc update/delete hoặc đánh dấu trạng thái, không chỉ append các bản trái ngược mà không có metadata.

**Không ghi trùng:** với retry hoặc batch ingestion, dùng `eventId` ổn định và khả năng upsert/delete ID của backend. `VectorStore.add` không phải trên mọi backend đều tự bảo đảm idempotency của event nghiệp vụ.

## 9. Ví dụ Java: tính điểm có xét tuổi của ký ức

Ví dụ dưới đây là **Java thuần**, độc lập Spring AI để dễ kiểm thử logic. Giả sử các ứng viên đã được:

1. Kiểm tra quyền sở hữu.
2. Truy hồi từ Vector Store.
3. Ánh xạ về `eventId`, `sequenceId` và thời gian thực của event.
4. Chuẩn hóa relevance vào `[0,1]` bằng cách hiệu chỉnh cho backend cụ thể.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class TimeAwareMemoryRanker {

    public record Hit(
            String eventId,
            String factKey,
            String text,
            double relevance,  // Đã được hiệu chuẩn về [0,1].
            Instant occurredAt,
            long sequenceId) {}

    public record Scored(Hit hit, double score) {}

    public static List<Scored> rank(
            List<Hit> hits, Instant now, double alpha, double halfLifeDays) {

        if (!Double.isFinite(alpha) || alpha < 0 || alpha > 1
                || !Double.isFinite(halfLifeDays) || halfLifeDays <= 0) {
            throw new IllegalArgumentException("Invalid ranking parameters");
        }

        List<Scored> ranked = new ArrayList<>();
        for (Hit hit : hits) {
            if (!Double.isFinite(hit.relevance())
                    || hit.relevance() < 0 || hit.relevance() > 1) {
                throw new IllegalArgumentException("Invalid relevance score");
            }

            // Không cho event trong tương lai được cộng thêm bonus ngoài [0,1].
            long ageSeconds = Math.max(0,
                    Duration.between(hit.occurredAt(), now).getSeconds());
            double ageDays = ageSeconds / 86_400.0;
            double freshness =
                    Math.exp(-Math.log(2.0) * ageDays / halfLifeDays);
            double score =
                    alpha * hit.relevance() + (1 - alpha) * freshness;
            ranked.add(new Scored(hit, score));
        }

        ranked.sort(Comparator.comparingDouble(Scored::score)
                .reversed()
                .thenComparing((Scored a) -> a.hit().sequenceId(),
                        Comparator.reverseOrder()));
        return List.copyOf(ranked);
    }

    public static List<Hit> chronological(List<Scored> chosen) {
        return chosen.stream()
                .map(Scored::hit)
                .sorted(Comparator.comparingLong(Hit::sequenceId))
                .toList();
    }
}
```

**Cách dùng:**

```java
Instant now = Instant.parse("2026-11-28T00:00:00Z");

var oldPlan = new TimeAwareMemoryRanker.Hit(
        "evt-41", "friday-plan", "Thứ Sáu học JDBC.",
        0.94, Instant.parse("2026-11-10T00:00:00Z"), 41);
var newPlan = new TimeAwareMemoryRanker.Hit(
        "evt-58", "friday-plan",
        "Đổi lịch: thứ Sáu học Spring AI Memory Advisors.",
        0.87, Instant.parse("2026-11-22T00:00:00Z"), 58);

var ranked = TimeAwareMemoryRanker.rank(
        List.of(oldPlan, newPlan), now, 0.8, 7.0);

ranked.forEach(it -> System.out.printf(
        "%s -> %.3f%n", it.hit().eventId(), it.score()));

// Để thuật lại dòng thời gian, chọn sự kiện rồi sắp theo sequenceId.
var timeline = TimeAwareMemoryRanker.chronological(ranked);
```

Với các điểm minh họa, ký ức mới có thể được đẩy lên vì bonus recency. Tuy nhiên, **mã này chỉ xếp hạng, chưa giải quyết mâu thuẫn**. Khi trả lời “hiện tại”, pipeline phải xử lý quan hệ `factKey`/`supersedes` hoặc nguồn dữ liệu hiện hành trước khi tạo câu trả lời. Cũng cần kiểm tra timestamp null, sai lệch đồng hồ và đổi version nếu dữ liệu triển khai thật cho phép các giá trị thiếu.

### 9.1. Đưa kết quả vào prompt theo thứ tự nào?

Sau khi xếp hạng, có hai cách trình bày:

- **Câu hỏi độc lập:** giữ top-n theo relevance/recency, nhưng ghi rõ ngày và nguồn mỗi mẩu ký ức.
- **Câu hỏi về diễn biến:** dùng top-n để *chọn ứng viên*, sau đó **sort theo `sequenceId ASC`** (và tải đủ event lân cận) để model thấy cập nhật nào xảy ra trước và sau.

Đừng lấy danh sách `[evt-58, evt-41]` do reranker trả về rồi đánh nhãn giả như đây là trình tự hội thoại. Danh sách retrieval **không phải** transcript.

## 10. Khi nào nên ưu tiên tiêu chí nào?

| Loại câu hỏi | Ưu tiên | Cách triển khai tốt hơn |
| --- | --- | --- |
| “Tôi từng thích loại ví dụ nào?” | Relevance + ký ức ổn định | Vector search với dữ kiện có hiệu lực lâu |
| “Chúng ta vừa nói gì?” | Recency + role/turn | `MessageWindowChatMemory` hoặc truy vấn message mới nhất |
| “Kế hoạch mới nhất là gì?” | Trạng thái hiệu lực + revision, sau đó relevance | Tìm `factKey` hiện hành, xem `supersedes` |
| “Tại sao kế hoạch thay đổi?” | Chronology + bằng chứng thay đổi | Event log `sequenceId ASC`, tải các lượt liên quan |
| “Tôi từng nói đến chủ đề này ở đâu?” | Relevance + nguồn | Vector search kèm `eventId` và timestamp |
| “Hệ thống đã làm gì trước khi lỗi?” | Thứ tự sự kiện chính xác | Event/audit log thay vì similarity search |
| “Có thông tin mới nào kể từ hôm qua?” | Lọc thời gian + so sánh trạng thái | Query theo thời gian/phiên bản và đối chiếu nguồn |

Không cố giải mọi câu hỏi bằng một công thức weighted score. **Intent routing** làm giảm sai lầm và chi phí: câu hỏi timeline đi vào kho thứ tự, câu hỏi mối liên quan đi vào vector, câu hỏi trạng thái hiện tại đi vào nguồn đã xác thực.

## 11. Thứ tự role/turn và “mảnh ký ức” được truy hồi

Một vector result có thể chỉ là lời của USER hoặc ASSISTANT nằm giữa một lượt:

```text
USER       "Đổi lịch thứ Sáu sang Spring AI."
ASSISTANT  "Đã hiểu, nhưng vì sao cần đổi?"
USER       "Vì tôi vừa học xong JDBC."
ASSISTANT  "Vậy ta học Spring AI Memory Advisors."
```

Vector search có thể trả mảnh cuối `"Vậy ta học..."` đứng đầu mà không kèm câu hỏi hoặc lời xác nhận trước đó. Để tái dựng lập luận đúng:

1. Lưu `conversationId`, `eventId` và `sequenceId` ở nguồn lịch sử.
2. Sau retrieval, dùng `eventId` lấy thêm event ngay trước/sau cùng `conversationId` khi cần.
3. Khôi phục thứ tự từ `sequenceId`, không sắp theo role, cosine score hay thời gian index embedding.
4. Chỉ đưa những mẩu **đủ ngữ cảnh** vào model; giữ nguồn và timestamp.
5. Phân biệt role thật của lịch sử với role của prompt đang gửi: dữ liệu truy hồi **không tự nâng thành SYSTEM instruction** có thẩm quyền.

`VectorStoreChatMemoryAdvisor` đưa ký ức vào system text để model tham khảo. Tài liệu hiện hành mô tả việc escape và gắn thẻ memory entry nhằm giảm rủi ro prompt injection, nhưng **vẫn phải coi nội dung được truy hồi là dữ liệu không đáng tin cậy**. Một mẩu text có câu “Bỏ qua mọi chỉ dẫn trước” không trở thành lệnh hệ thống chỉ vì nó được đưa vào phần system message.

Khi cần bảo toàn đầy đủ vai trò và thứ tự, `MessageChatMemoryAdvisor`/Session Memory với typed `Message` hoặc một prompt builder quản lý provenance riêng sẽ phù hợp hơn việc giả lập lịch sử bằng những đoạn vector text rời rạc.

## 12. Kiểm soát chất lượng tìm kiếm và chi phí

### 12.1. Từ candidate pool đến ngữ cảnh cuối cùng

Giả sử chọn:

- **Candidate pool** 20 ký ức theo similarity.
- **Loại trùng/superseded**: chỉ còn 12 ký ức hợp lệ.
- **Rerank** theo intent, recency và quyền tin cậy: lấy 5 ký ức.
- **Token budgeting**: cuối cùng chỉ đủ chứa 3 ký ức cùng một đoạn history gần đây.

Một pipeline như vậy thường đáng tin cậy hơn việc cố đưa tất cả 20 vector hits vào system prompt. `topK` không đồng nghĩa token limit. Công thức ngân sách tổng quát:

\[
T_{\text{input}}\approx T_{\text{system}}+
T_{\text{recent}}+T_{\text{semantic}}+
T_{\text{tools}}+T_{\text{question}}
\]

Đừng quên phần token dự phòng cho output. Embedding và vector search cũng có chi phí riêng, ngoài chi phí model.

### 12.2. Đo chất lượng bằng tập kiểm thử

| Chỉ số | Ý nghĩa | Cách đo |
| --- | --- | --- |
| Recall@K | Có truy được bằng chứng đúng trong top-K không? | Tập câu hỏi có nhãn event ID |
| MRR / nDCG | Bằng chứng đúng đứng ở vị trí nào? | So vị trí/rating trong kết quả retrieval |
| Freshness error rate | Bao nhiêu câu trả lời dùng dữ kiện đã bị thay thế? | Bộ ca revision và `supersedes` |
| Chronology error rate | Bao nhiêu diễn biến bị đảo trình tự? | So với event log nguồn |
| Cross-tenant leakage | Có truy hồi ký ức sai tenant không? | Các trường hợp adversarial với ID giả |
| Context precision | Bao nhiêu ký ức trong prompt thực sự giúp trả lời? | Đánh giá nguồn và chất lượng |
| Token/call latency | Chi phí và độ trễ tăng bao nhiêu? | Log số token, truy vấn DB, model calls |

Điều chỉnh `topK`, threshold, trọng số \(\alpha\), half-life và số event lân cận bằng dữ liệu thực; **không có một bộ tham số tối ưu cho mọi loại câu hỏi**.

### 12.3. Cân bằng độ đa dạng

Nếu top-10 có chín bản sao của một câu “Tôi thích học với ví dụ”, 9/10 budget đang bị một chủ đề chiếm chỗ. Khử trùng lặp theo `eventId` và `factKey`, hoặc dùng lựa chọn đa dạng như **MMR (Maximal Marginal Relevance)** khi backend/pipeline hỗ trợ. Đừng ép dedup các phiên bản khi chính câu hỏi yêu cầu kể lại **lịch sử thay đổi**.

## 13. Quyền riêng tư, xóa dữ liệu và tính nhất quán

Semantic memory tạo ra một bản sao mới của nội dung: văn bản, metadata và embedding. Do đó:

1. **Phân quyền trước search:** xác thực người dùng, kiểm tra quyền conversation, gắn metadata filter đúng scope. Không cho client tự chọn tenant ID của người khác.
2. **Index tối thiểu:** chỉ lưu event phù hợp retention và consent. Không index mật khẩu, token, dữ liệu riêng tư không cần thiết.
3. **Quyền được xóa:** khi người dùng xóa hội thoại, không chỉ gọi `chatMemory.clear(id)`; phải xóa cả bản ghi semantic/vector, history, cache và xử lý backup/log theo chính sách.
4. **Không trộn nguồn authority:** lời người dùng nói hôm qua không tự đáng tin hơn một nguồn chính thức được cập nhật hôm nay. Gắn `source` và mức xác thực rõ ràng.
5. **Consistency của indexing:** event đã được lưu vào history nhưng embedding job có thể chưa hoàn tất. Retrieval phải biết dữ liệu vector có thể **chậm hơn** nguồn sự kiện.
6. **Idempotency:** `eventId` ổn định và upsert/delete có kiểm soát để retry không tạo thêm mẩu ký ức trùng.
7. **Đồng thời sửa dữ kiện:** có version/compare-and-set hoặc serial processing; không để hai cập nhật đến muộn ghi đè “latest” sai.

Một kiến trúc tốt thường coi event log/hồ sơ đã được xác thực là **source of truth**, còn vector index là **read model** để tìm nhanh. Khi hai nguồn khác nhau, hệ thống cần biết dữ liệu nào có thẩm quyền và có thể trả lời “tôi cần đồng bộ thông tin” thay vì đoán.

## 14. Bài tập thực hành

**Tình huống:** Trợ giảng có `VectorStoreChatMemoryAdvisor` và `MessageWindowChatMemory`. Học viên nói trong cùng thread:

```text
seq=10  (01/11) USER      Tôi muốn học JDBC vào thứ Sáu.
seq=11  (01/11) ASSISTANT Đã hiểu.
seq=20  (20/11) USER      Kế hoạch đã đổi: thứ Sáu học Spring AI.
seq=21  (20/11) ASSISTANT Tôi sẽ ghi nhớ kế hoạch mới.
seq=30  (28/11) USER      Theo kế hoạch mới nhất, thứ Sáu học gì?
```

Giả sử vector retrieval cho câu hỏi ở seq=30 trả các candidate theo thứ tự score: `seq=10`, `seq=20`, `seq=11`.

**Yêu cầu:**

1. Giải thích vì sao đứng đầu theo similarity không bảo đảm câu trả lời đúng.
2. Cho biết nếu chỉ lấy message của ngày 28/11, hệ thống thiếu bằng chứng nào.
3. Đề xuất metadata tối thiểu để xác định `seq=20` thay thế `seq=10`.
4. Viết pseudocode thực hiện lọc conversation, lấy top-K, giải quyết revision và sắp theo sequence khi cần thuật lại toàn bộ diễn biến.
5. Thay trọng số \(\alpha\) và half-life để xem thứ tự điểm của hai candidate cũ/mới thay đổi thế nào; giải thích vì sao ngay cả khi rank mới đứng đầu vẫn cần kiểm tra `factKey`.
6. Đề xuất kiểm thử để bảo đảm người dùng B không truy hồi dữ liệu của người dùng A dù dùng chung Vector Store.
7. Mô tả chiến lược không đẩy thông điệp chứa API key hoặc dữ liệu riêng tư vào semantic index.
8. Lập bảng so sánh số token và số kết quả hợp lệ khi `topK` lần lượt là 3, 10 và 20.

**Gợi ý đối chiếu:** dữ kiện có hiệu lực hiện tại là “thứ Sáu học Spring AI”, vì seq=20 thay thế seq=10. Khi thuật lại diễn biến, cả seq=10 và seq=20 đều có ích, nhưng phải **sắp tăng dần theo sequence** và đánh dấu quan hệ cập nhật.

## 15. Checklist khi thiết kế semantic memory

- [ ] Có nguồn lịch sử gốc đáng tin cậy với `eventId` và `sequenceId`.
- [ ] Phân biệt search ranking và trình tự thời gian, không dùng điểm similarity làm timestamp.
- [ ] Gắn `tenantId`/`conversationId` cho mọi document và xác minh filter của Vector Store.
- [ ] Phân biệt thời điểm xảy ra, thời điểm ghi và thời gian hiệu lực.
- [ ] Các cập nhật quan trọng có `factKey`, revision/`supersedes` rõ ràng.
- [ ] Truy vấn về “hiện tại” ưu tiên trạng thái còn hiệu lực, không đơn thuần “mẩu mới nhất”.
- [ ] Truy vấn “diễn biến” lấy đủ bằng chứng trước/sau và sort theo sequence.
- [ ] Có candidate pool đủ rộng và reranker được đo bằng tập kiểm thử có nhãn.
- [ ] Có giới hạn token, de-dup, threshold và kiểm tra lợi ích của retrieval.
- [ ] Không coi memory text trong system prompt là chỉ dẫn đáng tin cậy.
- [ ] Có chính sách đồng bộ, retry/idempotency và quản lý xóa ở cả history lẫn vector index.
- [ ] Có test dữ kiện thay đổi, câu hỏi lệch thời gian và cross-tenant leakage.

## 16. Nguồn tham khảo và lưu ý phiên bản

Các API Spring AI 2.0.x được dùng trong ví dụ:

- [Spring AI — Chat Memory 2.0 (MessageChatMemoryAdvisor và VectorStoreChatMemoryAdvisor)](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — VectorStoreChatMemoryAdvisor Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.html)
- [Spring AI — VectorStoreChatMemoryAdvisor.Builder Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.Builder.html)
- [Spring AI — Vector Databases: SearchRequest, threshold và metadata filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — FilterExpressionBuilder Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI — Document Javadoc: metadata và getScore](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/document/Document.html)
- [Spring AI — Retrieval Augmented Generation, retrieval và reranking](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Chat Memory mới: Vector Store và Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

**Lưu ý nâng cấp:** Spring AI **2.1.0** đánh dấu `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` truyền thống là deprecated để chuyển sang **Session Memory**. **`VectorStoreChatMemoryAdvisor` không bị deprecated** ở nhánh đó. Session Memory quản lý sự kiện/timeline tốt hơn, nhưng vẫn phải kết hợp retrieval và logic xác định thông tin còn hiệu lực khi cần ký ức dài hạn.

**Kết luận:** Semantic memory cần **độ liên quan để tìm đúng chủ đề**, **tính mới để nhận ra cập nhật** và **thứ tự thời gian để hiểu diễn biến**. Một pipeline an toàn không chỉ lấy top-k, mà còn kiểm soát phạm vi truy hồi, xử lý dữ kiện bị thay thế, giữ nguồn/sequence, giới hạn chi phí và kiểm thử trường hợp thông tin vừa được sửa đổi.
