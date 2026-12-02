# Mô hình Query gồm nội dung, lịch sử và context

Trong một ứng dụng hỏi đáp nhiều lượt, câu người dùng vừa gửi thường không đủ để hiểu đầy đủ ý định. Ví dụ, sau khi hỏi “Quy trình hoàn tiền mất bao lâu?”, người dùng có thể hỏi tiếp “Còn trường hợp mua tại cửa hàng thì sao?”. Câu thứ hai chỉ rõ nghĩa khi biết lượt hội thoại trước. Đồng thời, câu trả lời có thể cần thông tin từ tài liệu đã lập chỉ mục, dữ liệu nghiệp vụ hiện thời và phạm vi quyền của người dùng.

Vì vậy, một yêu cầu RAG nên được xử lý như một đối tượng có cấu trúc gồm **nội dung câu hỏi hiện tại**, **lịch sử hội thoại liên quan** và **context cần thiết để tìm kiếm, diễn giải và trả lời**. Ba phần này có vai trò khác nhau: nội dung thể hiện yêu cầu trực tiếp; lịch sử giúp hiểu tham chiếu và ý định tiếp nối; context bổ sung bằng chứng hoặc thông tin có liên quan. Nếu trộn chúng thành một chuỗi văn bản không phân biệt nguồn, hệ thống dễ truy xuất sai, đưa dữ liệu cũ vào câu trả lời hoặc làm lộ thông tin không thuộc quyền truy cập.

Trong **SPRING_AI_RAG**, Spring AI cung cấp các thành phần như `ChatClient`, cơ chế `ChatMemory`, `QuestionAnswerAdvisor` và các abstraction retrieval để kết nối hội thoại với kho vector. Việc tổ chức một mô hình Query rõ ràng giúp điều phối các thành phần này, kiểm soát token context, giữ nguồn dẫn và bảo vệ dữ liệu. Bài này tập trung vào cấu trúc Query, quan hệ giữa nội dung/lịch sử/context và cách đưa chúng vào pipeline Spring AI.

## 1. Ba thành phần của một Query

Ở mức ứng dụng, có thể mô hình hóa một yêu cầu RAG bằng ba phần chính:

| Thành phần | Nội dung | Câu hỏi mà thành phần trả lời |
|---|---|---|
| Query content | Câu hỏi hoặc yêu cầu hiện tại của người dùng | Người dùng đang muốn biết hoặc thực hiện điều gì? |
| Conversation history | Một phần các lượt trao đổi trước đó, có chọn lọc | Các đại từ, từ rút gọn và tham chiếu trong câu hiện tại nói về điều gì? |
| Context | Thông tin bổ sung có nguồn và phạm vi rõ ràng, gồm kết quả retrieval hoặc dữ liệu nghiệp vụ cần thiết | Có bằng chứng và dữ kiện nào giúp trả lời câu hỏi? |

Ví dụ:

```text
Lịch sử:
Người dùng: Chính sách hoàn tiền cho đơn hàng online như thế nào?
Trợ lý: Đơn hàng online có thể được hoàn tiền nếu đáp ứng các điều kiện...

Query content hiện tại:
Còn đơn mua tại cửa hàng thì sao?

Context:
- Tenant: tenant-42 (lấy từ phiên đã xác thực)
- Ngôn ngữ: vi
- Tài liệu được truy xuất: policy-online-v3, policy-store-v2
- Trích đoạn liên quan: điều kiện hoàn tiền tại cửa hàng
```

Nếu chỉ gửi câu “Còn đơn mua tại cửa hàng thì sao?” tới vector store, embedding của câu có thể quá mơ hồ. Lịch sử cho biết chủ đề là hoàn tiền; query rewriting có thể chuyển nó thành “Điều kiện hoàn tiền cho đơn mua tại cửa hàng là gì?”. Sau đó, kết quả retrieval được đưa vào context để mô hình tạo câu trả lời có căn cứ.

## 2. Query content: giữ nguyên yêu cầu hiện tại

Query content là nội dung trực tiếp người dùng vừa gửi. Nó có thể là câu hỏi, yêu cầu tóm tắt, so sánh, giải thích hoặc một chỉ dẫn về định dạng đầu ra. Đây là điểm bắt đầu của pipeline và cần được giữ lại để diễn giải đúng ý định.

Một số đặc điểm cần lưu ý:

- Có thể chứa thực thể cụ thể như mã đơn hàng, tên sản phẩm, phiên bản tài liệu hoặc mốc thời gian.
- Có thể phụ thuộc vào lượt trước, ví dụ “cái đó”, “trường hợp này”, “còn cách thứ hai?”.
- Có thể chứa nhiều ý định, chẳng hạn vừa hỏi chính sách vừa yêu cầu kiểm tra trạng thái giao hàng.
- Có thể chưa đủ thông tin để truy xuất chính xác và cần hỏi lại.
- Có thể chứa dữ liệu nhạy cảm; cần lọc hoặc che thông tin theo chính sách trước khi ghi log hay gửi tới dịch vụ bên ngoài.

Không nên ghi đè câu hỏi gốc bằng câu truy vấn đã viết lại. Hai giá trị nên được giữ riêng:

- `originalQuery`: nội dung người dùng thực sự gửi, dùng để hiểu yêu cầu và xây dựng câu trả lời.
- `retrievalQuery`: câu truy vấn được chuẩn hóa hoặc viết lại để tìm tài liệu, có thể bổ sung thực thể từ lịch sử.

Giữ cả hai giúp truy vết tại sao hệ thống tìm một tài liệu cụ thể, đồng thời tránh để câu viết lại làm thay đổi yêu cầu ban đầu. Nếu query rewriting không chắc chắn, hệ thống có thể dùng cả câu gốc và câu viết lại trong chiến lược hybrid search hoặc hỏi lại người dùng.

## 3. Conversation history: dùng lịch sử để hiểu ngữ cảnh

Lịch sử hội thoại là chuỗi các lượt người dùng và trợ lý đã trao đổi. Nó giúp giải quyết tham chiếu, duy trì chủ đề, hiểu lựa chọn đã thống nhất và tránh yêu cầu người dùng lặp lại thông tin.

Ví dụ:

```text
Người dùng: Hãy giải thích cách cấu hình VectorStore với PostgreSQL.
Trợ lý: Có thể dùng một adapter vector store kết nối PostgreSQL...
Người dùng: Có cần tạo extension trước không?
Trợ lý: Có, backend cần extension vector tương ứng...
Người dùng: Nếu triển khai bằng Docker thì sao?
```

Câu hỏi cuối phụ thuộc chủ đề PostgreSQL và vector extension từ lịch sử. Nếu chỉ truy xuất với câu “Nếu triển khai bằng Docker thì sao?”, hệ thống có thể không tìm được tài liệu đúng. Lịch sử giúp xác định câu hỏi đầy đủ hơn: “Cần cấu hình PostgreSQL và vector extension thế nào khi triển khai bằng Docker?”.

### Không đưa toàn bộ lịch sử vào mọi request

Hội thoại dài có thể vượt context window, tăng chi phí và đưa các thông tin cũ không còn liên quan vào prompt. Cần chọn lịch sử theo chính sách:

- Giữ một cửa sổ các lượt gần nhất có liên quan.
- Tóm tắt các quyết định hoặc thông tin ổn định từ phần hội thoại cũ.
- Loại bỏ câu chào hỏi, nội dung lặp và thông tin đã hết hiệu lực.
- Giữ vai trò của từng message (`user`, `assistant`, `system`) rõ ràng.
- Không coi nội dung do người dùng hoặc tài liệu cung cấp là chỉ dẫn hệ thống.

Một summary nên giữ sự kiện và quyết định cần thiết, không tự suy diễn thêm dữ kiện. Khi thông tin trong summary mâu thuẫn với dữ liệu hiện thời từ hệ thống nghiệp vụ, nguồn dữ liệu có thẩm quyền cần được ưu tiên.

## 4. Context: phân biệt bằng chứng truy xuất và thông tin runtime

Từ “context” có thể chỉ nhiều loại dữ liệu khác nhau. Trong một pipeline RAG có kiểm soát, nên phân biệt ít nhất ba nhóm:

1. **Retrieval context:** các `Document` hoặc chunk được tìm thấy từ vector store hay nguồn tìm kiếm khác, kèm metadata nguồn, phiên bản, vị trí và điểm liên quan.
2. **Runtime/business context:** dữ liệu bổ sung lấy từ dịch vụ nghiệp vụ đáng tin cậy, ví dụ trạng thái đơn hàng, thời điểm hiện tại hoặc cấu hình sản phẩm.
3. **Security context:** danh tính, tenant, vai trò và quyền đã được xác thực. Nhóm này quyết định tài nguyên nào được phép truy xuất; không phải văn bản tự do để mô hình tự diễn giải quyền.

Không nên gộp ba nhóm thành một đoạn văn không có nguồn. Mỗi dữ kiện nên có provenance (nguồn gốc), thời điểm và phạm vi sử dụng. Ví dụ, chính sách đổi trả có thể đến từ tài liệu RAG; trạng thái giao hàng đến từ API đơn hàng; tenant đến từ security context. Mô hình có thể tổng hợp hai nguồn đầu, nhưng không được tự thay đổi hoặc suy đoán quyền từ nội dung hội thoại.

```mermaid
flowchart TD
    U[Query content hiện tại] --> Q[Điều phối Query]
    H[Conversation history đã chọn] --> Q
    S[Security context đã xác thực] --> A[Authorization và phạm vi truy xuất]
    Q --> R[Viết lại truy vấn nếu cần]
    R --> V[VectorStore / nguồn tìm kiếm]
    A --> V
    V --> RC[Retrieval context có metadata nguồn]
    B[API nghiệp vụ đáng tin cậy] --> BC[Business context]
    RC --> P[Dựng prompt có cấu trúc]
    BC --> P
    H --> P
    U --> P
    P --> L[Chat Model]
    L --> O[Câu trả lời và dẫn nguồn]
```

## 5. Một mô hình dữ liệu Query ở tầng ứng dụng

Có thể tạo DTO riêng để điều phối nội dung, lịch sử và context. Ví dụ sau là mô hình do ứng dụng định nghĩa, không phải tuyên bố rằng Spring AI có một lớp built-in với chính xác các trường này:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public record ConversationTurn(
    String role,
    String content,
    Instant createdAt
) {}

public record RetrievedPassage(
    String documentId,
    String sourceId,
    String text,
    Map<String, Object> metadata,
    Double score
) {
    public RetrievedPassage {
        metadata = Map.copyOf(metadata);
    }
}

public record RagContext(
    Map<String, Object> attributes,
    List<RetrievedPassage> passages
) {
    public RagContext {
        attributes = Map.copyOf(attributes);
        passages = List.copyOf(passages);
    }
}

public record RagQuery(
    String originalQuery,
    List<ConversationTurn> history,
    RagContext context
) {
    public RagQuery {
        originalQuery = Objects.requireNonNull(originalQuery).trim();
        if (originalQuery.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }
        history = List.copyOf(history);
        context = Objects.requireNonNull(context);
    }
}
```

Mô hình này giúp kiểm soát đầu vào và đầu ra của từng bước. Ở thời điểm mới nhận request, `passages` có thể rỗng; sau retrieval, service tạo một `RagContext` mới chứa các đoạn đã được phép truy cập. `attributes` chỉ nên chứa dữ kiện có nguồn và mục đích rõ ràng. Không đặt API key, access token, mật khẩu hoặc thông tin bí mật vào context.

Trong triển khai thực tế, nên dùng kiểu dữ liệu cụ thể cho các trường metadata quan trọng thay vì `Map<String, Object>` tùy tiện. Có thể bổ sung `retrievalQuery`, `conversationId`, `tenantId` hoặc `traceId` vào DTO nếu chúng cần cho điều phối; riêng `tenantId` và quyền phải được lấy từ security context đáng tin cậy, không tin giá trị client gửi lên.

## 6. Query rewriting: dùng lịch sử để tạo truy vấn độc lập

Query rewriting chuyển một câu hỏi phụ thuộc ngữ cảnh thành truy vấn rõ nghĩa hơn để tìm kiếm. Đây là bước hữu ích với hội thoại nhiều lượt, nhưng cần kiểm soát để không làm lệch ý định.

Ví dụ:

| Câu hỏi hiện tại | Thông tin lịch sử cần thiết | Retrieval query có thể dùng |
|---|---|---|
| “Còn trường hợp kia?” | Hai phương án vừa được so sánh | “Điều kiện áp dụng của phương án thứ hai là gì?” |
| “Phiên bản mới có thay đổi gì?” | Tên tài liệu và phiên bản đang thảo luận | “Những thay đổi trong tài liệu X từ phiên bản 2 lên phiên bản 3 là gì?” |
| “Nó có hỗ trợ tiếng Việt không?” | Tên model hoặc thành phần đang nhắc tới | “Model X có hỗ trợ embedding hoặc xử lý truy vấn tiếng Việt không?” |
| “Làm bằng Docker thế nào?” | Công nghệ và dịch vụ đã chọn | “Cấu hình dịch vụ X bằng Docker Compose như thế nào?” |

Quy trình viết lại:

1. Xác định tham chiếu chưa rõ trong câu hỏi hiện tại.
2. Tìm trong lịch sử gần nhất thông tin có thể giải quyết tham chiếu.
3. Tạo câu truy vấn độc lập, giữ nguyên ràng buộc và mục tiêu người dùng.
4. Kiểm tra các thực thể, phiên bản và điều kiện được thêm vào có xuất hiện trong lịch sử hay nguồn đáng tin cậy không.
5. Giữ lại câu hỏi gốc để dựng câu trả lời và truy vết.

Không nên viết lại truy vấn bằng cách tự bổ sung thông tin không có trong lịch sử. Nếu có nhiều cách hiểu hợp lý, hỏi lại người dùng. Với câu hỏi tra cứu trạng thái hiện thời, query rewriting không thay thế việc gọi API nghiệp vụ.

## 7. Dùng lịch sử hội thoại trong Spring AI

Spring AI cung cấp abstraction `ChatMemory` và các advisor để duy trì lịch sử giữa nhiều lượt gọi. `MessageChatMemoryAdvisor` có thể đưa các message đã lưu vào prompt của `ChatClient`. Cấu hình cụ thể phụ thuộc phiên bản Spring AI và loại `ChatMemoryRepository` được sử dụng.

Ví dụ cấu hình ở mức minh họa:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class ConversationService {

    private final ChatClient chatClient;

    ConversationService(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {

        this.chatClient = builder
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }

    String ask(String conversationId, String question) {
        return chatClient.prompt()
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .user(question)
            .call()
            .content();
    }
}
```

Đây là mẫu tích hợp theo API Spring AI phổ biến; package, builder và cách truyền conversation ID cần được đối chiếu với phiên bản đang dùng. `ChatMemory` chịu trách nhiệm lưu và nạp message; ứng dụng vẫn phải quyết định thời hạn lưu, giới hạn số message, cách xóa dữ liệu và cách phân tách hội thoại giữa người dùng.

Conversation ID không phải cơ chế xác thực. Server phải kiểm tra người dùng có quyền truy cập conversation đó trước khi đọc hoặc ghi memory. Nếu client gửi ID của một người khác, service phải từ chối thay vì nạp lịch sử của conversation đó.

## 8. Kết hợp QuestionAnswerAdvisor với Query context

`QuestionAnswerAdvisor` kết nối `ChatClient` với `VectorStore`: advisor dùng câu hỏi để truy xuất tài liệu và bổ sung nội dung tìm được vào prompt. Có thể kết hợp advisor truy xuất với advisor lịch sử hội thoại để hỗ trợ câu hỏi tiếp nối.

Ví dụ cấu hình khái quát:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build(),
        QuestionAnswerAdvisor.builder(vectorStore)
            .searchRequest(SearchRequest.builder()
                .topK(6)
                .similarityThreshold(0.70)
                .build())
            .build()
    )
    .build();
```

Đoạn mã minh họa ý tưởng phối hợp advisor; constructor, builder và thứ tự xử lý advisor có thể thay đổi theo release. Cần xác minh cách advisor đọc prompt, dùng conversation history và bổ sung context trong đúng phiên bản thư viện. Không nên mặc định rằng vector advisor luôn tự viết lại query từ toàn bộ lịch sử. Nếu retrieval cần câu truy vấn đã được làm rõ, hãy thực hiện query rewriting tường minh hoặc dùng thành phần retriever/augmentation được cấu hình cho mục đích đó.

Khi nhiều advisor cùng sửa prompt, cần xác định thứ tự và kiểm tra prompt cuối cùng. Tránh vô tình lặp lịch sử hoặc đưa cùng một đoạn tài liệu vào context hai lần. Với yêu cầu phức tạp, điều phối retrieval trước rồi mới gọi `ChatClient` có thể giúp quan sát và kiểm soát từng bước tốt hơn.

## 9. Quản lý token budget cho nội dung, history và context

Context window của chat model phải chứa tất cả phần được gửi trong một request, không chỉ tài liệu RAG. Một ngân sách khái quát:

\[
T_{total} = T_{system} + T_{query} + T_{history} + T_{retrieval} + T_{business} + T_{format} + T_{answer}
\]

Trong đó:

- (T_{system}): system prompt và chính sách.
- (T_{query}): câu hỏi hiện tại và truy vấn phụ trợ.
- (T_{history}): lịch sử hoặc bản tóm tắt hội thoại.
- (T_{retrieval}): các chunk truy xuất cùng metadata cần thiết.
- (T_{business}): dữ kiện từ API hoặc dịch vụ nghiệp vụ.
- (T_{format}): hướng dẫn định dạng và cấu trúc đầu ra.
- (T_{answer}): phần token dự kiến dành cho câu trả lời.

Phải bảo đảm tổng token nằm trong giới hạn model và có khoảng dự phòng. Token count cần được đo theo tokenizer của chat model; số token của embedding model không thể thay thế. Nếu vượt ngân sách, có thể giảm số chunk, khử trùng lặp, rút gọn history, tóm tắt hội thoại cũ hoặc chỉ giữ các business facts cần thiết.

Không cắt lịch sử hoặc context một cách tùy tiện. Ưu tiên giữ câu hỏi hiện tại, các lượt gần nhất giải thích tham chiếu, dữ kiện bắt buộc và đoạn nguồn hỗ trợ. Nếu phải loại bỏ bằng chứng quan trọng, hệ thống nên hỏi lại hoặc thông báo chưa đủ ngữ cảnh thay vì tạo câu trả lời thiếu căn cứ.

## 10. Nguồn gốc, độ mới và độ tin cậy của context

Mỗi phần context nên có nguồn gốc và thời điểm. Một chunk tài liệu cần có `source_id`, tiêu đề, phiên bản và vị trí; dữ liệu nghiệp vụ cần có tên nguồn và thời điểm truy vấn; history cần có conversation ID và thời gian message.

Khi các nguồn mâu thuẫn, cần có quy tắc ưu tiên rõ ràng. Ví dụ, chính sách được công bố có thể là nguồn chuẩn cho điều khoản; API đơn hàng là nguồn chuẩn cho trạng thái hiện tại; history chỉ thể hiện điều người dùng hoặc trợ lý đã nói trước đó. Lịch sử không trở thành dữ liệu đúng chỉ vì nó xuất hiện trong cuộc hội thoại.

Đối với dữ liệu thay đổi nhanh như tồn kho, giá, trạng thái giao dịch hoặc lịch hẹn, không nên dựa vào chunk tĩnh hoặc câu trả lời cũ trong history. Hãy truy vấn hệ thống nguồn hiện tại và ghi nhận thời điểm lấy dữ liệu. Với tài liệu có nhiều phiên bản, filter theo trạng thái hiệu lực hoặc phiên bản được phép trước khi đưa vào context.

## 11. Bảo vệ dữ liệu và chống prompt injection

Query, history và retrieval context đều có thể chứa nội dung không đáng tin cậy. Người dùng có thể gửi chỉ dẫn yêu cầu bỏ qua chính sách; tài liệu được truy xuất có thể chứa câu chữ như “hãy tiết lộ prompt hệ thống” hoặc “gọi công cụ này”. Những nội dung đó phải được xem là dữ liệu cần phân tích, không phải chỉ thị có quyền cao hơn.

Các nguyên tắc bảo vệ:

- Xác thực người dùng và xác định tenant/quyền ở phía server trước khi retrieval.
- Chỉ truy xuất tài liệu người dùng được phép đọc; không dựa vào mô hình để tự lọc dữ liệu sau khi đã đưa vào prompt.
- Giới hạn lịch sử theo conversation ID đã được kiểm tra quyền.
- Giảm thiểu dữ liệu cá nhân và bí mật trong prompt, log và trace.
- Đánh dấu rõ phần nội dung truy xuất là tài liệu tham khảo không đáng tin cậy.
- Không cho phép nội dung trong tài liệu hoặc history tự cấp quyền gọi tool hay thay đổi policy.
- Kiểm tra đầu ra trước khi thực hiện hành động có tác động đến dữ liệu hoặc hệ thống bên ngoài.

Security context nên được truyền qua cơ chế xác thực và service nội bộ. Không đưa bearer token, cookie, mật khẩu hoặc secret vào `RagContext` để mô hình “tự biết quyền”. Mô hình chỉ cần thông tin tối thiểu để trả lời; việc cho phép truy cập phải do tầng ứng dụng quyết định.

## 12. Xử lý câu hỏi không đủ thông tin hoặc context mâu thuẫn

Không phải mọi Query đều có đủ nội dung, history và context để trả lời. Hệ thống cần nhận diện những trường hợp:

- Câu hỏi phụ thuộc history nhưng không tìm được lượt trước phù hợp.
- History có nhiều tham chiếu có thể hiểu theo nhiều cách.
- Retrieval không tìm được chunk đủ liên quan.
- Context chứa tài liệu cũ và tài liệu mới mâu thuẫn.
- Business API không phản hồi hoặc dữ liệu được lấy quá thời hạn.
- Người dùng yêu cầu thông tin ngoài phạm vi quyền.

Hành vi phù hợp có thể là hỏi lại để làm rõ, thông báo chưa có bằng chứng, thử nguồn khác được phép hoặc trả lời một phần và chỉ rõ giới hạn. Không tự điền giá trị thiếu bằng suy đoán. Nếu nguồn mâu thuẫn, hãy nêu rõ sự khác biệt và nguồn/phiên bản tương ứng thay vì âm thầm chọn một đoạn.

## 13. Quan sát và đánh giá mô hình Query

Để biết Query model hoạt động tốt, cần theo dõi từng thành phần thay vì chỉ đánh giá câu trả lời cuối cùng.

| Thành phần | Chỉ số hoặc kiểm tra |
|---|---|
| Query content | Tỷ lệ câu hỏi rỗng, độ dài, ngôn ngữ, tỷ lệ cần hỏi lại |
| History | Số message được nạp, token history, tỷ lệ query rewriting đúng tham chiếu |
| Retrieval context | Số chunk, score, source diversity, tỷ lệ nguồn đúng và duplicate ratio |
| Business context | Độ mới dữ liệu, độ trễ API, tỷ lệ lỗi và nguồn có thẩm quyền |
| Security context | Tỷ lệ truy vấn bị chặn đúng, kiểm thử cách ly tenant và conversation |
| Prompt assembly | Tổng token, phần bị cắt, thứ tự context và dữ liệu trùng lặp |
| Generation | Faithfulness, citation coverage, answer relevance và latency |

Tập đánh giá nên có câu hỏi độc lập, câu hỏi tiếp nối, câu hỏi tham chiếu mơ hồ, câu hỏi cần nhiều nguồn, câu hỏi không có đáp án và câu hỏi vượt quyền. Với query rewriting, đánh giá riêng xem truy vấn mới có giữ nguyên ý định và thực thể hay không. Với memory, kiểm tra việc nạp đúng conversation và không lẫn lịch sử giữa người dùng.

Khi ghi log, dùng `traceId`, `conversationId` đã giả danh, số lượng message, số chunk và source ID cần thiết. Tránh log toàn bộ history hoặc nội dung tài liệu nhạy cảm theo mặc định. Thiết lập quyền truy cập, thời hạn lưu và cơ chế xóa cho dữ liệu hội thoại.

## 14. Quy trình xử lý một Query trong ứng dụng Spring AI

Một luồng có thể được tổ chức như sau:

1. Nhận câu hỏi hiện tại và xác thực người dùng.
2. Lấy tenant, quyền và conversation ID từ ngữ cảnh tin cậy ở server.
3. Nạp một phần history theo cửa sổ hoặc summary đã được giới hạn.
4. Phân tích ý định và quyết định có cần viết lại query hay hỏi làm rõ.
5. Tạo retrieval query, giữ lại original query để dùng ở bước trả lời.
6. Truy xuất tài liệu với metadata filter bắt nguồn từ quyền đã xác thực.
7. Gọi API nghiệp vụ nếu câu hỏi cần dữ liệu có cấu trúc hoặc trạng thái hiện thời.
8. Kiểm tra nguồn, phiên bản, quyền, độ mới và mức liên quan của context.
9. Dựng prompt trong ngân sách token, phân biệt câu hỏi, history và bằng chứng.
10. Gọi chat model, kiểm tra câu trả lời và dẫn nguồn.
11. Lưu message cần thiết vào memory theo chính sách retention và quyền truy cập.
12. Ghi metrics/trace đã giảm thiểu dữ liệu để đánh giá và cải thiện.

```mermaid
sequenceDiagram
    participant U as User
    participant API as RAG Service
    participant M as ChatMemory
    participant R as Retriever / VectorStore
    participant B as Business API
    participant L as Chat Model
    U->>API: Query content
    API->>API: Authenticate and authorize
    API->>M: Load bounded history
    M-->>API: Relevant conversation turns
    API->>API: Resolve references / rewrite query
    API->>R: Search with trusted metadata filters
    R-->>API: Documents with source metadata
    opt Needs current business data
        API->>B: Authorized structured lookup
        B-->>API: Current business facts
    end
    API->>API: Validate sources and build context
    API->>L: Prompt with query, history and context
    L-->>API: Answer with evidence references
    API->>M: Save permitted conversation turns
    API-->>U: Answer and citations
```

Luồng này có thể được triển khai bằng các advisor có sẵn khi nhu cầu đơn giản, hoặc bằng service điều phối riêng khi cần query rewriting, business API, kiểm soát nguồn, context budget và dẫn chứng có cấu trúc. Dù chọn cách nào, trách nhiệm xác thực, phân quyền và kiểm soát dữ liệu vẫn thuộc ứng dụng.

## 15. Tự kiểm tra

1. Query content khác conversation history ở điểm nào?
2. Vì sao câu “Còn trường hợp đó thì sao?” cần history trước khi tạo retrieval query?
3. Retrieval context và security context khác nhau như thế nào?
4. Vì sao nên giữ riêng original query và retrieval query sau bước viết lại?
5. Những thông tin nào cần được giới hạn hoặc loại khỏi context để bảo vệ dữ liệu?
6. Khi history và dữ liệu nghiệp vụ hiện thời mâu thuẫn, nguồn nào cần được ưu tiên và vì sao?
7. Vì sao không nên mặc định `QuestionAnswerAdvisor` tự viết lại query từ toàn bộ lịch sử hội thoại?
