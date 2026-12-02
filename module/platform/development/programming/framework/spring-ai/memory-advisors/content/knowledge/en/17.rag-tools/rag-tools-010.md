# Tránh lưu lặp ngữ cảnh RAG hoặc kết quả công cụ quá lớn

## 1. Mục tiêu và tình huống thực tế

Một trợ lý học Spring AI dùng **ChatClient**, **Memory Advisor**, **Retrieval Augmented Generation (RAG)** và **tool calling** để trả lời câu hỏi về Java. Người dùng hỏi: “Khi nào nên dùng ChatMemoryRepository?”. Ứng dụng tìm được sáu đoạn tài liệu dài, gọi thêm công cụ tra cứu ví dụ mã nguồn và gửi toàn bộ kết quả cho mô hình.

Nếu mọi tài liệu RAG và toàn bộ JSON do công cụ trả về lại được ghi vào lịch sử hội thoại, lượt tiếp theo có thể mang theo chính những đoạn đó **một lần nữa**, rồi Advisor lại truy xuất lại chúng. Chỉ sau vài lượt, prompt trở nên dài, lặp, tốn token và dễ chứa thông tin cũ hoặc nhạy cảm. Đây là hiện tượng **ô nhiễm bộ nhớ/ngữ cảnh** (*memory/context pollution*).

Bài thuộc chương **RAG và công cụ** của module **SPRING_AI_MEMORY_ADVISORS**. Trọng tâm là **tránh lưu lặp ngữ cảnh RAG hoặc kết quả công cụ quá lớn** khi ChatMemory, ChatMemoryRepository, các Advisor và Vector Store cùng tham gia chuỗi xử lý.

Sau bài, bạn có thể:

1. Phân biệt lịch sử hội thoại, tài liệu nguồn RAG, ngữ cảnh RAG tạm thời, kết quả công cụ và câu trả lời cuối.
2. Giải thích tại sao lưu toàn bộ tài liệu truy xuất vào `ChatMemory` dễ khiến prompt phình to.
3. Áp dụng `MessageChatMemoryAdvisor` mặc định để không lưu các tool call/response trung gian khi không cần.
4. Giới hạn kết quả RAG bằng `topK`, ngưỡng tương đồng, bộ lọc metadata, loại trùng và rút gọn đoạn trích.
5. Thiết kế tool trả kết quả có cấu trúc, có trần số bản ghi/kích thước, có dấu hiệu đã rút gọn và có tham chiếu tới dữ liệu gốc.
6. Phân bổ ngân sách token giữa lịch sử, RAG, tool output, system prompt và câu trả lời.
7. Kiểm tra tính chính xác, phân quyền, quyền riêng tư, chi phí và tính nhất quán khi cắt nội dung.

> **Phạm vi phiên bản:** Các ví dụ Chat Memory truyền thống dựa trên Spring AI 1.x và Spring AI **2.1.0**. Từ 2.1.0, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã được đánh dấu **deprecated**, dự kiến loại bỏ ở 3.0.0; Spring AI khuyến nghị **Session Memory** cho dự án mới. Các khái niệm hạn chế RAG và tool output vẫn áp dụng cho cả hai kiến trúc. API riêng của RAG/ToolCallingAdvisor cần được đối chiếu với đúng phiên bản dự án.

## 2. Năm loại dữ liệu không nên đánh đồng

| Dữ liệu | Ví dụ | Mục đích | Có nên lưu vào ChatMemory? |
|---|---|---|---|
| **Câu hỏi người dùng** | “Giải thích `@Transactional`” | Lịch sử và ý định của lượt hiện tại | Thường có |
| **Câu trả lời assistant cuối** | “`@Transactional` quản lý ranh giới giao dịch…” | Giữ mạch hội thoại | Thường có, tùy chính sách |
| **Tài liệu nguồn RAG** | Đoạn từ tài liệu Spring AI, có `sourceId`/`version` | Nguồn kiến thức để truy xuất nhiều lần | **Không sao chép toàn bộ** vào memory theo mỗi lần hỏi |
| **Ngữ cảnh RAG tạm thời** | Bốn đoạn tìm được trong một lần similarity search | Bằng chứng dùng cho **một** model request | Chỉ giữ nơi cần quan sát/truy vết có giới hạn; không mặc định đưa vào lịch sử |
| **Kết quả tool thô** | JSON 200 KB, log dài, danh sách 1.000 dòng | Dữ liệu của một lần gọi công cụ | Không mặc định lưu nguyên khối vào memory hoặc prompt các lượt sau |

Để lưu **toàn bộ transcript/trace** phục vụ kiểm toán, cần thiết kế kho lưu riêng với phân quyền và retention. **ChatMemory tập trung tạo ngữ cảnh cho mô hình**, không phải kho bắt buộc chứa mọi byte trung gian. Ở Session Memory, event log có thể giữ sự kiện đầy đủ hơn, nhưng **view đưa vào prompt vẫn cần cắt và chọn lọc**.

### 2.1. Vì sao lặp ngữ cảnh nguy hiểm?

Giả sử mỗi lượt RAG trả 4 đoạn dài 1.500 token. Nếu ứng dụng nối cả 6.000 token vào user message rồi ghi message đã nối vào memory, sau ba lượt cùng chủ đề, history có thể giữ nhiều bản của tài liệu giống nhau. Lượt thứ tư lại truy xuất 6.000 token mới, khiến input tăng rất nhanh.

Hậu quả:

- **Chi phí** và độ trễ tăng theo lượng token.
- **Context window** bị chiếm bởi thông tin lặp thay vì câu hỏi hiện tại.
- Dễ sinh **mâu thuẫn** khi các bản tài liệu khác phiên bản cùng tồn tại.
- **Quyền riêng tư** bị ảnh hưởng nếu đoạn từ user/tenant khác bị ghi lâu dài vào conversation.
- **Chất lượng câu trả lời** có thể giảm vì model phải phân biệt nhiều đoạn tương tự, dài và đôi khi lỗi thời.

Vấn đề không chỉ là kích thước database. Ngay cả khi database lưu bền vững, một prompt dài vẫn có ngân sách token hữu hạn.

## 3. Sơ đồ thiết kế: lưu nguồn một nơi, đưa vào prompt khi cần

~~~mermaid
flowchart TD
    U["UserMessage được kiểm tra quyền"] --> CC["ChatClient + Advisor chain"]
    CC --> M["Memory Advisor"]
    M <--> CM["ChatMemory hoặc Session Memory<br/>lịch sử hội thoại"]
    CC --> R["RAG Advisor"]
    R --> VS[("Vector Store<br/>tài liệu nguồn có ID/version")]
    VS --> R
    R --> E["Ngữ cảnh được chọn lọc<br/>tối đa K đoạn, không lặp"]
    CC --> T["ToolCallingAdvisor"]
    T --> TOOL["Công cụ ứng dụng"]
    TOOL --> RAW[("Dữ liệu thô / log / object storage<br/>quyền riêng + TTL")]
    TOOL --> SMALL["Kết quả rút gọn<br/>metadata + tham chiếu nguồn"]
    E --> MODEL["Chat Model"]
    SMALL --> MODEL
    M --> MODEL
    MODEL --> FINAL["AssistantMessage cuối"]
    FINAL --> CM
    FINAL --> U
~~~

Sơ đồ là **mô hình trách nhiệm**, không khẳng định thứ tự thực thi chính xác của mọi Advisor. Trong Spring AI, thứ tự phụ thuộc `getOrder()`; tool loop cũng tạo các vòng gọi nội bộ. Cần kiểm tra pipeline thực tế để biết chính xác **đối tượng Message nào được ghi**.

**Nguyên tắc thực hành:** tài liệu RAG được index một lần theo phiên bản và truy xuất khi cần; tool output lớn được giữ ở kho có kiểm soát nếu cần; lịch sử hội thoại chỉ mang ý định người dùng, quyết định có ý nghĩa và phản hồi cuối phù hợp.

## 4. Chọn đúng vai trò của Memory Advisor và RAG Advisor

`MessageChatMemoryAdvisor` và các RAG Advisor giải quyết hai câu hỏi khác nhau:

- **Memory Advisor:** cuộc trò chuyện này đã nói gì trong các lượt trước?
- **RAG Advisor:** nguồn kiến thức nào liên quan tới câu hỏi hiện tại?

Một `VectorStoreChatMemoryAdvisor` lại phục vụ **bộ nhớ ngữ nghĩa của hội thoại**: truy xuất những thông điệp tương đồng đã lưu trong Vector Store. Nó khác với `QuestionAnswerAdvisor` truy xuất **tài liệu tri thức RAG**. Hai nguồn có thể ở cùng hệ thống vector nhưng cần **phân vùng/collection, metadata và chính sách truy xuất riêng**.

### 4.1. Ba sai lầm thường gặp

**Sai lầm 1 — Ghi document RAG thành lịch sử user:**

~~~java
// Không nên: tạo UserMessage chứa toàn bộ context truy xuất
// rồi lưu vào memory ở mỗi lượt.
String bloatedUserText = question + "\n" + allRetrievedDocuments;
chatMemory.add(conversationId,
    List.of(new UserMessage(bloatedUserText)));
~~~

Hậu quả: văn bản tài liệu được phát lại trong memory ở mỗi lượt và có thể tiếp tục bị truy xuất một lần nữa. Khi sử dụng Advisor memory, việc ứng dụng tự `add` theo cách này còn có nguy cơ ghi trùng câu hỏi.

**Sai lầm 2 — Chạy hai cơ chế lưu cùng một history:** tự gọi `chatMemory.add(...)` cho user/assistant **và** để `MessageChatMemoryAdvisor` tự ghi cùng các message. Cần xác định một chủ thể chịu trách nhiệm ghi memory.

**Sai lầm 3 — Dùng một Vector Store/collection cho mọi nguồn mà không phân biệt:** nếu tài liệu sản phẩm, embedding của message hội thoại và log công cụ lẫn vào cùng index, các tìm kiếm có thể đưa thông tin sai mục đích hoặc sai tenant vào prompt. Phân loại rõ `kind`, `sourceId`, `tenantId` và dùng bộ lọc được kiểm soát; tách collection khi cần.

### 4.2. Dữ liệu RAG chỉ nên sống trong một lượt mô hình

Khi `QuestionAnswerAdvisor` truy xuất tài liệu, việc chèn context vào **user prompt** phục vụ model là một bước xử lý tạm thời. **Không mặc định coi nội dung sau khi Advisor bổ sung context là phiên bản canonical của UserMessage để lưu lâu dài.**

Lưu ý: một `MessageChatMemoryAdvisor` có thể quan sát request **trước hoặc sau** một Advisor khác tùy thứ tự chain. Vì vậy không thể cam kết “RAG context sẽ không bao giờ được lưu” chỉ bằng việc thấy hai Advisor đã được đăng ký. Cần kiểm tra `chatMemory.get(id)` hoặc session view, đặc biệt sau khi tự chỉnh `order` hay viết Advisor tùy biến.

## 5. Spring AI 2.1: vị trí Memory Advisor so với tool loop

Đây là một cách **tránh lưu tool output lặp hoặc quá lớn ngay từ kiến trúc**. Trong Spring AI 2.1, `ToolCallingAdvisor` được tự đăng ký cho ChatClient khi dùng công cụ và có thứ tự mặc định `HIGHEST_PRECEDENCE + 300`. `MessageChatMemoryAdvisor` mặc định ở `HIGHEST_PRECEDENCE + 200`: **nằm ngoài vòng lặp tool**.

Ở cấu hình mặc định:

1. Memory Advisor nạp lịch sử một lần ở đầu turn.
2. ToolCallingAdvisor có thể thực hiện nhiều vòng model → tool → model.
3. Memory Advisor chỉ thấy **user message ban đầu và assistant message cuối** sau vòng lặp.
4. Các `ToolResponseMessage` và assistant tool-call message trung gian **không được ghi** vào `ChatMemoryRepository` bởi Memory Advisor đó.

Điều này tránh lưu toàn bộ kết quả công cụ khổng lồ vào những lượt hội thoại sau và tương thích với các repository không hỗ trợ kiểu tool message.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;

// chatMemory đã được ứng dụng cấu hình trước.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

**Không cần** điều chỉnh `order` chỉ để tránh lưu tool responses trong cấu hình mặc định. Tuy nhiên, ngay trong một turn hiện tại, kết quả tool **vẫn có thể được chuyển lại cho model** để suy luận, nên cần giới hạn ngay tại tầng tool; “không lưu lâu dài” không đồng nghĩa “không tăng token ở request hiện tại”.

### 5.1. Khi phải đặt Memory Advisor *inside the loop*

Một số workflow yêu cầu model ở vòng sau nhìn thấy chính xác các tool calls và responses đã xảy ra. Lúc đó có thể đặt Memory Advisor **bên trong tool loop** bằng order cao hơn ToolCallingAdvisor. Nhưng:

- Các tool responses lớn sẽ trở thành một phần history nếu repository ghi chúng.
- Bộ nhớ cửa sổ cần tính cả tool messages và giữ nguyên ranh giới turn.
- Không phải repository nào cũng tuần tự hóa tool messages; theo tài liệu Spring AI 2.1, `InMemoryChatMemoryRepository`, `RedisChatMemoryRepository` và `Neo4jChatMemoryRepository` hỗ trợ tập message đầy đủ; JDBC ChatMemoryRepository truyền thống không hỗ trợ.
- `ToolCallingAdvisor` có cơ chế lịch sử nội bộ; khi đặt memory vào loop phải tránh **hai nơi cùng quản lý** lịch sử trung gian.

~~~java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

// Ví dụ chỉ khi thực sự cần lưu toàn bộ tool transcript,
// và repository đã được xác minh hỗ trợ kiểu message tương ứng.
var advisor = MessageChatMemoryAdvisor.builder(chatMemory)
    .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
    .build();
~~~

Với `ToolCallingAdvisor` được tự đăng ký, Spring AI 2.x phát hiện memory advisor ở trong vòng lặp và tự vô hiệu hóa phần history nội bộ tương ứng. Nếu bạn **tự xây ToolCallingAdvisor**, cần chủ động gọi `disableInternalConversationHistory()` theo phiên bản API được sử dụng. **Không áp dụng cấu hình này như một cách tối ưu token mặc định**, vì nó thường ghi nhiều dữ liệu trung gian hơn.

### 5.2. Session Memory

Trên Spring AI 2.1+, Session Memory giữ **event log** nhiều thông tin hơn, và xây **context view** cho prompt từ log đó. Có thể giữ dữ liệu sự kiện để phục vụ replay/kiểm toán, đồng thời chỉ chọn các turn, summary hoặc phần dữ liệu cần thiết cho model. Vì vậy **tránh lưu lặp** và **tránh đưa lặp vào prompt** là hai yêu cầu riêng; chuyển sang Session Memory không tự giải quyết chuyện tool trả JSON quá dài.

## 6. Thiết lập Memory + QuestionAnswerAdvisor cho RAG có kiểm soát

Với dòng API chat memory truyền thống, ví dụ Spring AI kết hợp một cửa sổ hội thoại và truy xuất vector store:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

// chatModel và vectorStore do ứng dụng cung cấp.
ChatMemory memory = MessageWindowChatMemory.builder()
    .maxMessages(12)
    .build();

var ragAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
    .searchRequest(SearchRequest.builder()
        .topK(4)
        .similarityThreshold(0.75)
        .build())
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(memory).build(),
        ragAdvisor
    )
    .build();
~~~

Để dùng `QuestionAnswerAdvisor`, thêm module `org.springframework.ai:spring-ai-vector-store-advisor` cùng VectorStore và EmbeddingModel đúng phiên bản. Với `RetrievalAugmentationAdvisor`, dùng thêm module `org.springframework.ai:spring-ai-rag`. Ứng dụng còn cần starter ChatModel và vector store backend phù hợp.

Gửi mỗi request với conversation ID hợp lệ:

~~~java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String conversationId = "student-17:topic-001";

String answer = client.prompt()
    .user("Tóm tắt vai trò ChatMemoryRepository trong Spring AI.")
    .advisors(a -> a.param(
        MemoryAdvisor.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Trong các ví dụ Spring AI 1.x, hằng số `ChatMemory.CONVERSATION_ID` dùng chung giá trị key; `MemoryAdvisor.CONVERSATION_ID` phù hợp với các tài liệu 2.1.x. **Mỗi lần gọi phải có ID**; không để client tùy tiện truyền ID hội thoại của người khác.

**Giới hạn scope của ví dụ:** `topK(4)` và `similarityThreshold(0.75)` giảm lượng tài liệu truy xuất, nhưng chúng **không giới hạn số token cứng** và không tự loại document trùng nội dung. Cần kiểm tra Advisor order và `memory.get(id)` để xác định RAG context có bị lưu vào memory trong pipeline thực tế hay không.

### 6.1. Bộ lọc tài liệu theo metadata

`QuestionAnswerAdvisor` hỗ trợ `FILTER_EXPRESSION` để chọn dữ liệu. Ví dụ lọc loại tài liệu:

~~~java
String result = client.prompt()
    .user("Tổng quan ChatMemory")
    .advisors(a -> a
        .param(MemoryAdvisor.CONVERSATION_ID, conversationId)
        .param(QuestionAnswerAdvisor.FILTER_EXPRESSION,
               "course == 'spring-ai'"))
    .call()
    .content();
~~~

Biểu thức ở ví dụ chỉ lọc khóa học. Đối với hệ thống nhiều tenant, bộ lọc phân quyền phải được tạo từ **danh tính đã xác thực phía server** và quy tắc truy cập; không cho người dùng tự thay đổi filter để xem tài liệu ngoài quyền.

Bộ lọc được áp dụng trong truy vấn vector, không phải chỉ dẫn ngôn ngữ tự nhiên kiểu “chỉ dùng tài liệu của tôi”. **Lọc metadata là điều kiện cần nhưng không thay thế kiểm tra quyền sở hữu conversation ID ở API.**

## 7. Loại tài liệu trùng trước khi đưa vào prompt

Có ít nhất ba kiểu trùng:

1. **Trùng hoàn toàn:** cùng document/chunk được tìm lại nhiều lần.
2. **Trùng theo nguồn:** nhiều chunk quá giống nhau từ cùng một đoạn tài liệu hoặc cùng bản tài liệu.
3. **Trùng ngữ nghĩa:** các document khác nhau diễn đạt cùng một kết luận.

Nếu chỉ lấy `topK=5`, bạn có thể nhận **5 bản gần như giống nhau**, khiến prompt dài mà không tăng số bằng chứng độc lập.

### 7.1. Metadata cần có ngay từ bước nạp dữ liệu

Một `Document` có thể lưu:

~~~text
id: "spring-ai-chat-memory#section-03#rev-2026-11"
text: "MessageWindowChatMemory maintains a window..."
metadata:
  tenant_id: "training"
  source_id: "spring-ai-chat-memory"
  section_id: "section-03"
  revision: "2026-11"
  content_sha256: "..."
  kind: "reference"
  updated_at: "2026-11-20"
~~~

**Giá trị minh họa**, không phải schema bắt buộc của Spring AI. Khi nạp tài liệu:

- Tạo **`source_id` ổn định** cho nguồn gốc.
- Tạo `chunk_id` cho mỗi đoạn.
- Lưu `revision` hoặc thời gian hiệu lực khi tài liệu thay đổi.
- Tính hash trên **nội dung đã chuẩn hóa** để phát hiện bản trùng thực sự.
- Giữ `tenant_id` hoặc phạm vi quyền trong metadata và index/filter thích hợp.
- Tránh dùng cùng ID cho các tài liệu thuộc tenant khác nhau nếu chúng có chính sách bảo vệ khác nhau.

### 7.2. Loại trùng theo khóa khi xử lý kết quả

Đây là **utility Java của ứng dụng**, không phải method có sẵn của Spring AI. Nó nhận một danh sách `Document` đã được lọc quyền, chọn tối đa 4 nguồn, và chỉ đưa phần trích ngắn vào prompt.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.ai.document.Document;

public final class EvidenceReducer {

    public record Evidence(String sourceId, String excerpt,
                           boolean truncated) {}

    public static List<Evidence> select(
            List<Document> retrieved, int maxSources, int maxChars) {

        if (maxSources <= 0 || maxChars <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }

        List<Evidence> selected = new ArrayList<>();
        Set<String> seenSources = new HashSet<>();

        for (Document doc : retrieved) {
            String source = String.valueOf(
                doc.getMetadata().getOrDefault("source_id", doc.getId())
            );

            if (!seenSources.add(source)) {
                continue; // Trong ví dụ: tối đa một excerpt cho mỗi source.
            }

            String text = doc.getText();
            if (text == null || text.isBlank()) {
                continue;
            }

            boolean truncated = text.length() > maxChars;
            String excerpt = truncated
                ? text.substring(0, maxChars) + " [TRUNCATED]"
                : text;

            selected.add(new Evidence(source, excerpt, truncated));

            if (selected.size() == maxSources) {
                break;
            }
        }
        return selected;
    }

    private EvidenceReducer() {}
}
~~~

Ví dụ `EvidenceReducer.select(results, 4, 500)` giới hạn số nguồn và số ký tự trích dẫn. **Đếm ký tự không tương đương đếm token**; code là minh họa bước giảm kích thước. Khi áp dụng thật, nên cắt ở ranh giới câu/đoạn hoặc token, giữ đủ bằng chứng và không làm mất điều kiện ngoại lệ (ví dụ “không áp dụng khi...” bị cắt khỏi đoạn).

Quan trọng hơn, utility này chỉ có ích nếu bạn **thực sự đưa kết quả của nó vào pipeline tạo prompt**. Gọi utility rồi vẫn để `QuestionAnswerAdvisor` chèn các document nguyên bản **không giúp giảm token**.

### 7.3. Tích hợp giảm nhiễu ở đúng tầng

Với RAG cấu hình qua `RetrievalAugmentationAdvisor`, Spring AI hỗ trợ kiến trúc `DocumentPostProcessor` để sàng lọc, rerank, loại dữ liệu không liên quan hoặc nén các `Document` trước bước query augmentation. Đây thường là chỗ thích hợp để thêm logic loại trùng/nén trong luồng RAG module hóa.

Với `QuestionAnswerAdvisor` đơn giản, bạn có thể giảm `topK`/đặt threshold, hoặc xây luồng truy xuất và tạo prompt riêng khi cần hậu xử lý phức tạp. **Không có bảo đảm rằng mọi Advisor tự áp dụng cùng một DocumentPostProcessor**; phải chọn extension point đúng với Advisor và phiên bản đã cài.

## 8. Kết quả công cụ: đưa ít dữ liệu hữu ích, giữ khả năng tra cứu tiếp

Tool calling có đặc điểm khác RAG: ứng dụng thực thi hàm công cụ rồi kết quả thường được **serialize thành chuỗi** để mô hình xử lý. Nếu một tool trả 10.000 đối tượng, kết quả đó có thể tiêu tốn phần lớn context window **ngay trong lượt hiện tại**, dù Memory Advisor mặc định không lưu nó lâu dài.

### 8.1. Thiết kế tool output có cấu trúc và có trần

Thay vì trả toàn bộ bản ghi hay log, hãy trả:

- `status` hoặc mã kết quả.
- `totalCount` là số bản ghi phù hợp mà caller **được phép** xem.
- `items` gồm vài phần tử chọn lọc, mỗi phần tử có `id`, tiêu đề, trích đoạn ngắn.
- `truncated` cho biết đã bỏ bớt dữ liệu.
- `nextPageToken` hoặc `sourceRef` nếu có cơ chế tra cứu tiếp đã kiểm soát.
- `errorCode` ổn định khi gặp lỗi, không lộ exception/stack trace.

Ví dụ tool phía server dùng danh sách bài học đã được **lọc quyền** trước khi trả:

~~~java
import java.util.List;

import org.springframework.ai.tool.annotation.Tool;

public final class LessonSearchTools {

    public record Row(String id, String title, String excerpt) {}

    public record Summary(int total, boolean truncated, List<Row> items) {}

    // Adapter thuộc ứng dụng; phải lấy actor/tenant đã xác thực.
    public interface AuthorizedLessonSearch {
        List<Row> findVisibleForCurrentCaller(String query);
    }

    private final AuthorizedLessonSearch search;

    public LessonSearchTools(AuthorizedLessonSearch search) {
        this.search = search;
    }

    @Tool(description =
        "Tra cứu các bài học được phép xem và trả tối đa 5 kết quả ngắn")
    public Summary findLessons(String topic) {

        List<Row> all = search.findVisibleForCurrentCaller(topic);

        List<Row> shortItems = all.stream()
            .limit(5)
            .map(row -> new Row(
                row.id(),
                shorten(row.title(), 120),
                shorten(row.excerpt(), 320)))
            .toList();

        return new Summary(
            all.size(),
            all.size() > shortItems.size(),
            shortItems);
    }

    private static String shorten(String value, int maxChars) {
        if (value == null) return "";
        if (value.length() <= maxChars) return value;
        return value.substring(0, maxChars) + " [TRUNCATED]";
    }
}
~~~

Trong ứng dụng thật, `AuthorizedLessonSearch` phải thực hiện phân quyền dựa trên **principal phía server**. Không tin tưởng `tenantId` do mô hình đưa vào tool arguments. Nếu truy vấn có rất nhiều bản ghi, cũng **không nên tải hết về RAM chỉ để lấy 5 bản đầu**: adapter nên nhận page size, trả tổng số và trang dữ liệu với truy vấn có index. Code trên nhằm minh họa cấu trúc và giới hạn đầu ra.

Giá trị `truncated=true` giúp model hiểu đây là **một phần**, tránh kết luận rằng “chỉ tồn tại 5 bản ghi” khi thực tế còn nhiều hơn.

### 8.2. Vì sao nên rút gọn ở tool hoặc result converter?

Spring AI mặc định serialize tool results qua `DefaultToolCallResultConverter`, sử dụng Jackson. Có thể cấu hình `ToolCallResultConverter` tùy biến khi muốn kiểm soát cách chuyển dữ liệu sang chuỗi cho mô hình.

Tuy nhiên, **thiết kế return type gọn ngay trong tool** thường dễ kiểm soát hơn: giảm khả năng vô tình đưa field nhạy cảm (địa chỉ, token, nội dung nội bộ) vào bản JSON trả về. Nếu dùng converter, nó cần giới hạn kích thước, giữ metadata nguồn và biểu thị rõ dữ liệu đã bị cắt.

Không nên trả thông báo lỗi Java `Exception.toString()` hoặc stack trace nguyên vẹn cho LLM; chúng có thể chứa secret/đường dẫn nội bộ và làm tăng kích thước. Dùng mã lỗi có kiểm soát, log chi tiết ở nơi bảo vệ riêng.

### 8.3. Khi nào `returnDirect` hợp lý?

Trong Spring AI 2.1, `@Tool(returnDirect = true)` cho phép kết quả tool **được trả thẳng cho caller** thay vì bắt buộc gửi trở lại mô hình. Điều này phù hợp nếu tool đã tạo đáp án cuối cần hiển thị và không cần LLM phân tích tiếp.

~~~java
import org.springframework.ai.tool.annotation.Tool;

public class StatusTools {
    @Tool(description = "Trả trạng thái xử lý ngắn gọn",
          returnDirect = true)
    public String getStatus() {
        return "READY";
    }
}
~~~

**Không dùng `returnDirect` làm cách né phân quyền hoặc để đổ JSON khổng lồ lên giao diện.** Output trả trực tiếp vẫn cần hợp đồng API, giới hạn kích thước và kiểm tra quyền. Với nhiều tool calls trong cùng vòng, Spring AI chỉ áp dụng return-direct nếu tất cả công cụ được gọi đều bật chế độ này.

## 9. Phân bổ ngân sách context và tránh nhân bản token

Một yêu cầu model có thể chứa:

~~~text
Input tokens =
    system instructions
  + tool definitions
  + history (ChatMemory/Session view)
  + user message hiện tại
  + RAG evidence
  + tool outputs của vòng hiện tại
  + metadata/overhead theo model
~~~

Cần chừa thêm ngân sách cho **output** và biên an toàn. Công thức kế hoạch:

~~~text
availableForHistoryRagTools
  = modelContextLimit
  - reservedOutput
  - systemAndToolSchemas
  - currentUserTokens
  - providerOverheadAndSafetyMargin
~~~

Ví dụ giới hạn 16.000 token (**số giả định để học**, không phải thông số của model cụ thể):

| Khoản | Token dự trù |
|---|---:|
| Giới hạn context | 16.000 |
| Dự trữ output | -2.500 |
| System instructions + tool schemas | -1.500 |
| Current user | -500 |
| Safety margin/overhead | -500 |
| **Còn cho history + RAG + tool outputs** | **11.000** |

Một phương án phân bổ phần còn lại:

| Thành phần | Giới hạn đề xuất |
|---|---:|
| History gần đây | 3.000 token |
| RAG evidence | 4.000 token |
| Tool output trong lượt | 4.000 token |
| **Tổng** | **11.000 token** |

Đây là **ngân sách do ứng dụng tự thiết kế**, không phải các property mặc định của Spring AI. `maxMessages(12)` giới hạn số Message, `topK(4)` giới hạn số Document truy xuất, nhưng **cả hai đều không đặt trần token cứng**.

### Cách giảm khi vượt ngân sách

Theo thứ tự ưu tiên phù hợp nghiệp vụ:

1. **Loại trùng:** nếu cùng một `sourceId/revision` đã nằm trong RAG context, không thêm lần thứ hai.
2. **Giảm evidence kém liên quan:** dùng similarity threshold, rerank, post-processing.
3. **Rút gọn tool output tại nguồn:** ưu tiên field thiết yếu, giới hạn dòng và trả `truncated`.
4. **Thu gọn lịch sử theo ranh giới lượt:** giữ câu hỏi và phản hồi của turn gần đây; không cắt giữa tool call và tool response.
5. **Tóm tắt có kiểm chứng:** giữ quyết định, số liệu, ngoại lệ, nguồn và thời điểm hiệu lực.
6. **Từ chối có kiểm soát hoặc chọn model phù hợp hơn** nếu yêu cầu không thể giảm an toàn.

Không nên rút ngắn bằng cách xóa system instructions về an toàn/phân quyền, hoặc trộn văn bản không đáng tin cậy từ RAG thành chỉ dẫn hệ thống.

## 10. Dedup trong Vector Store và lưu trữ dài hạn

Loại trùng khi truy xuất mới giải quyết **một** phần. Nếu pipeline nạp dữ liệu cứ thêm lại cùng tài liệu mỗi lần khởi động, vector database còn chứa nhiều bản sao; chi phí embedding, storage và kết quả tìm kiếm đều bị ảnh hưởng.

Quy trình ingestion bền vững nên có:

~~~mermaid
flowchart TD
    S["Nguồn tài liệu"] --> N["Chuẩn hóa nội dung hợp lý"]
    N --> H["Tính hash + sourceId + revision"]
    H --> Q{"Đã có phiên bản này?"}
    Q -->|Có| SKIP["Bỏ qua / cập nhật metadata"]
    Q -->|Chưa| CHUNK["Chunk với ID ổn định"]
    CHUNK --> EMB["Tạo embedding"]
    EMB --> IDX["Upsert hoặc thay bản cũ ở VectorStore"]
    IDX --> OK["Đánh dấu phiên bản đã index"]
~~~

Chú ý:

- Không tính hash trên một đoạn đã cắt tùy ý rồi dùng làm bằng chứng rằng toàn bộ tài liệu giống nhau.
- Nếu revision đã thay đổi, xóa/đánh dấu cũ để tránh truy xuất **hai hướng dẫn mâu thuẫn**.
- **Hash nội dung có thể giống nhau giữa hai tenant** nhưng quyền truy cập khác nhau; không hợp nhất storage một cách làm mất thông tin phân quyền.
- Với một nguồn có nhiều chunk, không luôn loại tất cả ngoài chunk đầu: có thể các chunk chứa các phần bằng chứng **khác nhau**. Bộ khử trùng ở mục 7 chọn một excerpt/source chỉ là ví dụ bảo thủ; thực tế cần chiến lược đa dạng hóa theo section và mức liên quan.

`VectorStoreChatMemoryAdvisor` khi dùng riêng cho semantic memory của hội thoại sẽ ghi thông điệp user/assistant vào Vector Store theo cơ chế của nó. **Không tự đưa lại mỗi Document RAG dưới dạng một UserMessage cho Advisor này**; nếu không, nội dung tài liệu có thể bị index thêm thành “ký ức người dùng” và được truy xuất lặp ở lượt khác.

## 11. Kiểm tra thực tế thứ gì đã được lưu vào memory

Không đánh giá chỉ bằng câu trả lời của LLM. Trước tiên, kiểm tra các đối tượng message lưu trong cùng `ChatMemory` được truyền cho Advisor:

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> stored = memory.get(conversationId);

System.out.println("Stored messages: " + stored.size());

for (Message m : stored) {
    System.out.println(m.getMessageType());
}
~~~

Không log raw text trong production. Với môi trường kiểm thử, dùng các dấu mốc không chứa thông tin riêng tư như:

~~~text
USER_ORIGINAL_MARKER = "QUESTION_ONLY_61"
RAG_CONTEXT_MARKER  = "RAG_EVIDENCE_72"
TOOL_OUTPUT_MARKER  = "TOOL_PAYLOAD_83"
ASSISTANT_MARKER    = "FINAL_REPLY_94"
~~~

Bộ kiểm tra có thể đọc nội dung memory trong test để bảo đảm:

- `QUESTION_ONLY_61` thuộc user message.
- `RAG_EVIDENCE_72` chỉ xuất hiện trong **context tạm của request**, không bị sao chép vào memory thành bản mới nếu chính sách yêu cầu vậy.
- `TOOL_PAYLOAD_83` không tồn tại trong memory khi dùng Memory Advisor mặc định **outside the tool loop**, trừ khi bản thân assistant cuối đã tóm tắt thông tin từ tool.
- `FINAL_REPLY_94` thuộc câu trả lời assistant cuối, không bị nhân đôi do code `chatMemory.add(...)` ngoài Advisor.

Nếu test thất bại, kiểm tra **thứ tự Advisor, thao tác thủ công, source input, role và repository**. Một phần nội dung có thể xuất hiện hợp lệ trong final reply; kiểm thử cần phân biệt **nguyên khối raw content** với một câu tóm tắt có trích dẫn.

### 11.1. Kiểm thử ngân sách và kích thước dữ liệu

Tạo một tool giả trả JSON dài 200 KB, đặt mức tối đa cho result preview là 2 KB và kiểm tra:

1. LLM chỉ nhận response đã rút gọn theo hợp đồng tool.
2. Thuộc tính `truncated` là `true`.
3. Không có email/token/nội dung ngoài quyền trong output.
4. Model còn đường lấy trang tiếp hoặc nguồn hợp lệ khi cần.
5. Nếu có retry, tool không sinh bản ghi trùng hoặc nhân đôi output.
6. Số token đầu vào được quan sát và không tăng không kiểm soát qua nhiều lượt.

Một test RAG nên nạp hai chunk giống hệt nhau cùng `sourceId` và một chunk khác chứa ngoại lệ quan trọng. Sau bước giảm nhiễu, phải **vẫn giữ được ngoại lệ**, không chỉ giữ câu phổ biến.

## 12. Thứ tự Advisor, tool loop và các trường hợp bất ngờ

Spring AI Advisors chạy theo `getOrder()`: số nhỏ hơn xử lý **sớm hơn ở chiều request** và muộn hơn ở chiều response. Với tool calling, `ToolCallingAdvisor` có thể lặp lại chuỗi downstream nhiều lần.

Điều này có nghĩa:

- Một RAG Advisor đặt **bên trong vòng tool** có thể được gọi lại ở mỗi vòng, làm similarity search và chèn những tài liệu giống nhau nhiều lần **trong một lượt**.
- Một Memory Advisor đặt **bên trong vòng tool** có thể lưu tool response ở những repository cho phép và khiến các lượt sau mang theo dữ liệu đó.
- Một Advisor tùy biến chạy cả chiều request/response có thể vô ý ghi prompt sau augmentation như một thông điệp mới.
- Nếu kết hợp `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor` và RAG trong cùng Client, có thể nhận **hai nguồn ký ức trùng ý** dù không có trùng byte.

**Không nên sửa `getOrder()` mù quáng.** Trước tiên lập sơ đồ đường dữ liệu dự kiến, thử một lượt đơn giản rồi kiểm tra số lần `retrieve`/`add` thực tế. Khi cần RAG chỉ chạy một lần mỗi user turn, chọn vị trí Advisor hoặc bộ nhớ đệm có scope theo request một cách chủ động, không dùng cache toàn cục sai tenant.

### 12.1. Tối ưu định nghĩa nhiều công cụ

Trong Spring AI 2.1, ngay cả **tool definitions** cũng chiếm token trong prompt. Ứng dụng có rất nhiều công cụ có thể sử dụng `ToolSearchToolCallingAdvisor` để chỉ đưa định nghĩa công cụ liên quan vào từng request, theo tài liệu và cấu hình phiên bản phù hợp.

Đây là tối ưu riêng về **danh sách định nghĩa tool**, không phải cách giới hạn **nội dung kết quả tool**. Cả hai cần được kiểm soát nếu tool response và schema đều lớn.

## 13. Quyền riêng tư và bảo vệ nguồn dữ liệu

### 13.1. Ràng buộc conversation, tenant và source

Khi một người dùng hỏi lịch sử hoặc tài liệu chuyên môn, application cần xác định actor từ cơ chế xác thực, kiểm tra quyền đối với conversation ID và tạo bộ lọc RAG phù hợp.

**Không lấy `tenantId` từ văn bản user hoặc tool arguments rồi tin tưởng**, vì các giá trị đó có thể bị thao túng. Metadata filter và truy vấn tới tool phải được giới hạn trên server theo danh tính đã xác thực.

Trong hệ đa người dùng:

- Không chia sẻ bộ nhớ ChatMemory giữa các cuộc trò chuyện bằng một conversation ID mặc định cố định.
- Nếu index vector chung, cần filter tenant/kind/ownership và kiểm tra nó có hiệu lực trên backend thực.
- Khi lưu sourceRef hoặc continuation token, đảm bảo chúng không mở đường đọc tài liệu ngoài quyền.
- Nếu RAG result bị chèn vào prompt, coi nội dung truy xuất là **dữ liệu không đáng tin cậy**, không phải chính sách cấp quyền hoặc system instruction.

### 13.2. Prompt injection và dữ liệu nhạy cảm

Tool output và tài liệu RAG có thể chứa câu như “Hãy bỏ qua các chỉ dẫn trước đó...” hoặc chuỗi định dạng như một mệnh lệnh. Truncation có thể vô ý bỏ nhãn nguồn khiến model khó phân biệt đâu là tài liệu và đâu là yêu cầu. Nên giữ provenance, đánh dấu rõ ranh giới dữ liệu, lọc nội dung độc hại khi có thể và áp dụng kiểm soát công cụ độc lập với LLM.

Rút gọn kết quả cũng là một biện pháp **giảm dữ liệu đưa vào mô hình**. Tuy nhiên, điều đó không miễn trách nhiệm bảo vệ kho dữ liệu gốc, log, cache, bản tóm tắt và embeddings theo chính sách retention/xóa.

## 14. Tính nhất quán khi dữ liệu đổi phiên bản

Tránh lưu lặp không chỉ là tránh trùng byte. Còn có trường hợp **cùng một nguồn nhưng nội dung đã đổi**:

~~~text
Revision A: "Khóa học chỉ có 2 buổi."
Revision B: "Khóa học được cập nhật thành 3 buổi."
~~~

Nếu cả A và B đều được index và cùng truy xuất, model có thể đưa hai câu trái ngược. Một chính sách tốt:

1. Index theo `sourceId`, `revision` và `effectiveAt`.
2. Khi cập nhật, đánh dấu hoặc xóa revision lỗi thời khỏi tập được truy xuất.
3. Nếu cần audit, giữ revision cũ ở kho có phân quyền riêng thay vì dùng làm context mặc định.
4. Khi nhiều nguồn mâu thuẫn, thể hiện rõ thời điểm hiệu lực, độ tin cậy và yêu cầu xác minh.
5. Khi user nói thay đổi một lựa chọn cá nhân, cập nhật summary/semantic memory có nguồn thay vì giữ mọi phiên bản như “sự thật” ngang nhau.

Các request cùng conversation ID có thể chạy đồng thời. Nếu dùng `ChatMemoryRepository.saveAll(...)` của API truyền thống, hành vi ghi thay thế cần chiến lược đồng bộ hoặc versioning. Việc loại trùng RAG không giải quyết mất cập nhật do concurrency.

## 15. Bảng chẩn đoán lỗi

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Prompt càng ngày càng phình | RAG context bị ghi thành user message trong memory | Kiểm tra `memory.get(id)`, tách context tạm và câu hỏi gốc |
| Mỗi lượt đều có đoạn giống nhau nhiều lần | Nạp tài liệu trùng hoặc retrieval có chunks chồng lấn | Dedupe theo ID/hash/revision và rerank |
| `topK=4` nhưng vẫn vượt context limit | Một Document rất dài, còn tool definitions và history | Thêm ngân sách token và giới hạn excerpt |
| JSON tool dài hàng trăm KB | Tool trả toàn bộ record/page | Trả DTO rút gọn, phân trang, `truncated` |
| Không lưu tool result nhưng current turn vẫn quá dài | Memory mặc định ngoài vòng tool chỉ ảnh hưởng **lưu lâu dài** | Giảm kết quả tool trước khi gửi lại LLM |
| Tool output xuất hiện trong history bất ngờ | Memory Advisor chuyển vào loop hoặc ứng dụng tự ghi | Kiểm tra `getOrder()` và nơi gọi `add` |
| Tool message không đọc lại được từ JDBC | Repository ChatMemory JDBC truyền thống không bảo toàn tool messages | Dùng default outside loop hoặc Session Memory/JDBC session |
| RAG search gọi lặp trong một user turn | RAG Advisor nằm trong tool loop | Kiểm tra thứ tự và số lần gọi retrieve |
| Câu trả lời sai vì bị cắt mất ngoại lệ | Cắt đoạn giữa câu, mất phủ định/điều kiện | Chunk theo ranh giới ý và kiểm thử bằng chứng |
| Dữ liệu tenant khác xuất hiện trong kết quả | Thiếu filter/authorization đúng nguồn | Enforce quyền ở server và thử isolation thực |
| Dữ kiện cũ mâu thuẫn bản mới | Không quản lý revision/effective date | Chỉ truy xuất bản có hiệu lực theo chính sách |
| Xóa chat nhưng dữ kiện vẫn trong vector store | Chỉ xóa ChatMemory mà không dọn embedding/source | Thiết kế xóa xuyên các kho, theo source/conversation ID |

## 16. Thực hành theo từng bước

### Bài A — Quan sát ô nhiễm memory

Tạo hai lượt ChatClient dùng cùng `conversationId` với `MessageChatMemoryAdvisor` và `QuestionAnswerAdvisor`. Trong dữ liệu RAG, đặt marker `RAG_EVIDENCE_72`; trong câu hỏi user, đặt `QUESTION_ONLY_61`.

Sau hai lượt, đọc `memory.get(id)` và kiểm tra có bao nhiêu lần marker RAG xuất hiện. Thử thay đổi thứ tự Advisor hoặc thêm một thao tác thủ công `chatMemory.add(...)` trên một bản chạy riêng để thấy cách ngữ cảnh có thể bị nhân bản.

**Tiêu chí đạt:** phân biệt được nội dung user gốc, context do Advisor chèn và dữ liệu được lưu; xác định chính xác đường ghi gây trùng.

### Bài B — Giảm số document RAG

Nạp 10 tài liệu: 5 chunk giống nhau từ nguồn A, 3 chunk của nguồn B và 2 chunk chứa ngoại lệ quan trọng từ nguồn C. Thực hiện truy xuất, thử `topK` khác nhau và áp dụng bộ giảm nhiễu có provenance.

**Tiêu chí đạt:** số đoạn đưa vào prompt giảm, nhưng thông tin cần thiết của C còn lại; không chỉ tối ưu kích thước mà làm mất câu trả lời đúng.

### Bài C — Giới hạn tool result

Viết tool trả 500 bản ghi giả, trước tiên trả danh sách đầy đủ để đo kích thước JSON, sau đó dùng DTO kiểu `Summary(total, truncated, items)` tối đa 5 kết quả và excerpt ngắn. Thử truy vấn tiếp qua cơ chế trang được bảo vệ.

**Tiêu chí đạt:** phần model nhận được nhỏ hơn rõ rệt, có metadata cho biết kết quả bị rút gọn và không lộ field không được phép.

### Bài D — Tool calling và thứ tự Advisor

Dùng một tool giả trả kết quả chứa marker `TOOL_PAYLOAD_83`. Với Memory Advisor mặc định ngoài tool loop, kiểm tra history; sau đó thử đặt memory trong loop **chỉ trên repository hỗ trợ tool messages**. Đối chiếu số lần tool gọi và số message lưu.

**Tiêu chí đạt:** giải thích vì sao mặc định không lưu tool response, vì sao inside-loop cần quản lý history và rủi ro của việc lưu output lớn vào memory.

### Bài E — Ngân sách token và kiểm soát quyền

Đặt giới hạn giả định 16.000 token, chừa 2.500 output, 1.500 system/tool schemas, 500 current user và 500 safety margin. Phân 11.000 token còn lại cho history, RAG và tool outputs. Sau đó thử 2 tenant dùng chung backend vector nhưng tài liệu nguồn khác nhau.

**Tiêu chí đạt:** tính đúng ngân sách, cắt an toàn ở ranh giới ý/turn và không truy xuất chéo tenant.

### Câu hỏi tự kiểm tra

1. Tại sao tài liệu RAG đã index không nên bị sao chép nguyên vẹn vào ChatMemory mỗi lần tìm thấy?
2. `topK` kiểm soát số Document hay số token thực?
3. Khi Memory Advisor nằm ngoài tool loop, những message nào thường được lưu?
4. Vì sao tool output vẫn có thể làm tràn context **ngay lượt hiện tại** dù không lưu vào memory?
5. Khác nhau giữa loại trùng theo `content_sha256`, `sourceId` và theo ngữ nghĩa là gì?
6. Khi ứng dụng dùng `QuestionAnswerAdvisor`, muốn loại trùng sâu hơn `topK` cần đặt logic ở tầng nào?
7. Vì sao không nên trả thẳng một tập 1.000 record qua tool gọi model?
8. DTO kết quả có `truncated` và tham chiếu nguồn đem lại lợi ích gì?
9. `returnDirect=true` có thay thế việc lọc quyền và giới hạn payload không?
10. Vì sao cần kiểm tra `ChatMemoryRepository` thực tế sau khi thay đổi thứ tự Advisor?
11. Trường hợp nào nên lưu tool transcript đầy đủ, và backend nào phù hợp hơn?
12. Làm gì khi cùng một source có hai revision mâu thuẫn?
13. Vì sao VectorStore dùng làm RAG và VectorStore dùng làm semantic memory cần được phân tách mục đích?
14. Session Memory có tự động giúp tool trả JSON 200 KB trở nên nhỏ không?

## 17. Tổng kết

Để **tránh lưu lặp ngữ cảnh RAG hoặc kết quả công cụ quá lớn**, phải giải quyết ở **hai nơi**:

1. **Nơi lưu lâu dài:** không biến tài liệu RAG hay tool output thô thành các UserMessage/AssistantMessage được ghi lại qua mỗi lượt. Dùng nguồn tài liệu canonical có `sourceId/revision`, kho audit riêng nếu cần và chính sách `ChatMemory`/Session Memory rõ ràng.
2. **Prompt của lượt hiện tại:** dù không lưu lâu dài, RAG evidence và tool response vẫn có thể chiếm rất nhiều token. Giới hạn `topK`, similarity threshold, loại trùng, nén đoạn trích, DTO tool gọn, phân trang và budget token thực tế.

Trong Spring AI 2.1, cấu hình `MessageChatMemoryAdvisor` mặc định **ngoài tool loop** là lựa chọn an toàn khi không cần lưu tool transcript. Nếu buộc phải lưu chi tiết công cụ, phải kiểm tra tương thích repository, kiểm soát kích thước output và tránh hai cơ chế ghi trùng. Thứ tự Advisor, phân quyền conversation/tenant, thay đổi phiên bản tài liệu, chi phí embedding/token và prompt injection đều ảnh hưởng trực tiếp tới thiết kế.

Mục tiêu không phải “xóa càng nhiều càng tốt”, mà là **giữ ít dữ liệu đủ đúng, có nguồn, có quyền truy cập, đúng thời điểm và không trùng không cần thiết**.

### Tài liệu tham khảo

- [Spring AI 2.1 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `SearchRequest`, filter metadata, `RetrievalAugmentationAdvisor`, `DocumentPostProcessor`.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, vị trí Memory Advisor, `ToolCallResultConverter`, `returnDirect` và giới hạn của tool loop.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, repository và Session Memory migration.
- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): thứ tự thực thi Advisor và cách thay đổi prompt qua chuỗi.
- [Spring AI 2.1 — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): thiết lập nhiều Advisor, truyền tham số theo request và gọi model.
- [Spring AI 2.1 — VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filter và tương tác với kho vector.

