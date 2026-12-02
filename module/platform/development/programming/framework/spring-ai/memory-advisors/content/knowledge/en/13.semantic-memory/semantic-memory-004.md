# Mã hội thoại và siêu dữ liệu dùng để phân vùng truy hồi

> **Chương:** Bộ nhớ ngữ nghĩa  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Trọng tâm:** Thiết kế `conversationId` và metadata để truy hồi đúng phạm vi trong `VectorStore` của Spring AI. Kết hợp với `ChatMemory`, `ChatMemoryRepository`, các Advisor của `ChatClient`, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

## 1. Bài toán: một chỉ mục chung nhưng không được trộn hội thoại

Giả sử nền tảng học lập trình phục vụ các hội thoại:

- **Hội thoại A, sinh viên Minh:** “Tôi đang học Spring AI với Java 21”.
- **Hội thoại B, cũng sinh viên Minh:** “Tôi muốn học PostgreSQL và JDBC”.
- **Hội thoại C, sinh viên Lan:** “Tôi đang tìm hiểu Java 17”.

Minh mở lại **A** và hỏi: “Tôi đã chọn phiên bản Java nào?”. Vector Store có thể xem cả thông tin ở A lẫn C là liên quan về mặt ngữ nghĩa. Nếu chỉ dựa vào độ tương đồng, chatbot có nguy cơ dùng thông tin của người khác hoặc của một cuộc hội thoại không đúng phạm vi.

Vì vậy, bộ nhớ ngữ nghĩa cần hai điều kiện **độc lập**:

1. **Phạm vi cho phép:** chỉ lấy tài liệu được gắn với đúng hội thoại/người dùng/tenant và được backend cho phép truy cập.
2. **Mức liên quan:** trong tập tài liệu hợp lệ ấy, tìm những đoạn có ý nghĩa gần với câu hỏi.

**Độ tương đồng không tạo ra quyền truy cập.** Dù kết quả có điểm similarity cao nhất, nó vẫn phải bị loại nếu thuộc dữ liệu không được phép.

### Mục tiêu bài học

Sau bài này, bạn có thể:

1. Phân biệt `tenantId`, `userId`, `conversationId`, `memoryKey` và metadata của `Document`.
2. Hiểu cách `VectorStoreChatMemoryAdvisor` dùng conversation ID và metadata để phân vùng truy hồi.
3. Tạo document có metadata và thực hiện truy vấn `SearchRequest.filterExpression(...)` bằng Spring AI.
4. Thiết kế ba chế độ: nhớ **trong một hội thoại**, nhớ **cấp người dùng** được cho phép và truy hồi **tài liệu dùng chung theo tenant/nhóm**.
5. Kiểm soát quyền trước truy vấn, lọc nhiều chiều, xử lý dữ liệu cũ, xóa hoặc vô hiệu hóa memory entry.
6. Kiểm thử cách ly hội thoại, nhiều tenant, metadata thiếu, kết quả sai và backend không hỗ trợ filter.
7. Giải thích giới hạn token, chi phí embedding, rủi ro prompt injection và tính nhất quán giữa các kho lưu.

## 2. ChatMemory theo cửa sổ và bộ nhớ ngữ nghĩa khác nhau thế nào?

`MessageWindowChatMemory` và `VectorStore` đều giúp chatbot sử dụng ngữ cảnh, nhưng trả lời các câu hỏi khác nhau.

| Tiêu chí | ChatMemory và ChatMemoryRepository | Vector Store và bộ nhớ ngữ nghĩa |
| --- | --- | --- |
| Câu hỏi | “Những message nào còn được giữ cho ID này?” | “Những thông tin nào gần nghĩa với câu hỏi?” |
| Cách truy xuất | `chatMemory.get(conversationId)` | `similaritySearch(SearchRequest)` |
| Thứ tự | Theo trình tự hội thoại | Theo độ tương đồng, không nhất thiết theo thời gian |
| Giới hạn | Cửa sổ `maxMessages` hoặc chính sách tương ứng | `topK`, similarity threshold, metadata filter |
| Kho chứa | `ChatMemoryRepository` trong RAM/JDBC/... | Vector Store và embedding model |
| Cách ly dữ liệu | Khóa conversation ID | Metadata filter, namespace hoặc chỉ mục riêng |
| Chi phí | Đọc/ghi message, token khi đưa lịch sử vào prompt | Embedding, truy vấn vector, token khi đưa kết quả vào prompt |
| Hạn chế | Có thể mất message cũ do cửa sổ | Có thể trả thông tin lỗi thời hoặc rất giống nhưng sai phạm vi |

Một ứng dụng có thể kết hợp hai nguồn: bộ nhớ gần giữ mạch hội thoại, bộ nhớ ngữ nghĩa tìm chi tiết nằm xa hơn. Tuy nhiên, **hai kho không tự đồng bộ**. Khi xóa dữ liệu ở ChatMemoryRepository, không thể mặc định vector tương ứng đã bị xóa.

## 3. Bốn loại định danh và ý nghĩa của phân vùng

| Khóa | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `tenantId` | Tổ chức hoặc workspace sở hữu dữ liệu | `tenant-7` |
| `userId` | Người dùng đã được xác thực | `user-482` |
| `conversationId` | Một cuộc trò chuyện cụ thể | Một UUID như `9eaa...` |
| `memoryKey` | Khóa nội bộ backend đưa vào Memory Advisor | `t:tenant-7:c:9eaa...` |

Một người có thể mở nhiều hội thoại, nên **không dùng `userId` làm `conversationId`**. Một hội thoại có thể xuất hiện trên nhiều thiết bị; phải dùng lại cùng ID sau khi người dùng đăng nhập và được cấp quyền.

`memoryKey` có thể bằng public conversation ID nếu toàn hệ thống bảo đảm tính duy nhất. Khi có nhiều tenant hoặc nhiều loại bộ nhớ, có thể dùng namespace rõ ràng:

~~~text
t:<tenant-id>:c:<conversation-id>
~~~

Giữ định dạng các thành phần nhất quán (chẳng hạn UUID). Backend phải tự tính hoặc đọc memoryKey từ catalog sau khi kiểm tra quyền; không tin chuỗi do frontend tự ghép.

### 3.1. ID trong advisor context khác metadata trong Vector Store

`MemoryAdvisor.CONVERSATION_ID` là một **khóa trong context của lần gọi ChatClient**. Metadata `conversationId` là một **thuộc tính được lưu trong Document** của Vector Store.

Chúng được nối với nhau qua logic của Advisor hoặc pipeline truy xuất mà ứng dụng xây dựng. Một giá trị trong ChatClient context **không tự động lọc mọi truy vấn tới mọi Vector Store**.

~~~mermaid
flowchart TD
    U["Yêu cầu từ người dùng"]
    AUTH["Backend xác thực user/tenant"]
    CHECK["Catalog kiểm tra quyền với conversationId"]
    KEY["Chọn memoryKey đã được xác thực"]
    ADV["Memory Advisor context"]
    FILTER["Metadata filter của truy vấn"]
    VS[("Vector Store")]
    OUT["Chỉ sử dụng dữ liệu hợp lệ trong prompt"]
    U --> AUTH --> CHECK --> KEY
    KEY --> ADV
    KEY --> FILTER --> VS --> OUT
    ADV --> OUT
~~~

## 4. Thiết kế metadata cho một mục nhớ ngữ nghĩa

Một mục memory có thể được biểu diễn bằng văn bản và metadata như sau:

~~~json
{
  "text": "Người học chọn Java 21 để minh họa Spring AI.",
  "metadata": {
    "tenantId": "t7",
    "userId": "u482",
    "conversationId": "t:t7:c:cA",
    "memoryScope": "conversation",
    "sourceType": "approved-chat-memory",
    "recordId": "m001",
    "createdAt": "2026-11-28T09:00:00Z",
    "version": 1
  }
}
~~~

Đây là **schema ứng dụng tự thiết kế**, không phải JSON mặc định của mọi implementation Spring AI. Tên trường cần nhất quán giữa bước ghi và bước đọc. Một số backend bắt buộc khai báo các trường được phép lọc hoặc có quy định riêng về kiểu dữ liệu metadata.

| Trường | Tác dụng | Lưu ý |
| --- | --- | --- |
| `tenantId` | Phân vùng tổ chức | Lấy từ principal/server, không lấy theo giá trị client tự khai |
| `userId` | Nhận diện bộ nhớ cấp user | Không mặc định chia sẻ mọi cuộc chat cùng user |
| `conversationId` | Chọn đúng một cuộc hội thoại | Giữ dạng canonical giống key truy vấn |
| `memoryScope` | `conversation`, `user`, `tenant` | Quyết định từ chính sách, không để model tự chọn quyền |
| `sourceType` | Chat, ghi chú duyệt, tài liệu học | Giúp quản trị chất lượng và mức tin cậy nguồn |
| `recordId` | Theo dõi cập nhật/xóa/khử trùng | Cần giá trị ổn định và duy nhất trong phạm vi phù hợp |
| `createdAt` / `updatedAt` | Thời gian hiệu lực hoặc cập nhật | Không giả định mọi vector backend có cùng kiểu timestamp |
| `version` / `status` | Phát hiện dữ liệu bị thay thế/thu hồi | Phải xử lý lúc ghi, đọc và xóa |

**Không ghi mật khẩu, access token hoặc thông tin cá nhân không cần thiết vào metadata.** Metadata có thể hiển thị trong các bản ghi truy vấn, index hoặc công cụ quan sát.

### 4.1. Hai nửa của một chính sách

~~~text
KHI GHI:
  nội dung được phép lưu
      -> Document(text, metadata: tenantId, conversationId, scope)
      -> embedding / Vector Store

KHI ĐỌC:
  quyền đã xác thực
      -> filter tenantId + conversationId + scope
      -> similaritySearch
      -> kiểm tra kết quả và tạo prompt
~~~

Chỉ thêm metadata mà quên filter truy vấn vẫn có thể lộ thông tin. Ngược lại, lọc đúng một trường không hề được ghi vào Document sẽ khiến dữ liệu hợp lệ không được tìm thấy.

## 5. VectorStoreChatMemoryAdvisor có sẵn làm gì?

Theo tài liệu Spring AI 2.1 cho `VectorStoreChatMemoryAdvisor`, Advisor này:

- Lưu các user/assistant message dạng text được hỗ trợ trong Vector Store.
- Ghi metadata gồm **`conversationId`** và **`messageType`** (ví dụ `USER`, `ASSISTANT`), bên cạnh metadata message của nó.
- Sử dụng văn bản tin nhắn người dùng làm query và truy vấn với điều kiện **`conversationId == '<conversation ID hiện tại>'`**.
- Đưa các mục liên quan tìm được vào **system text** của prompt dưới dạng dữ liệu lịch sử.
- Không đại diện cho một event log đầy đủ: system message, tool response và nội dung đa phương thức không được lưu hoàn toàn qua đường này.
- Yêu cầu conversation ID ở **mỗi lời gọi**, không dùng một ID mặc định toàn cục.

Điểm mấu chốt: **Advisor này có cơ chế phân vùng theo conversationId của riêng nó.** Nhưng nó **không tự kiểm tra quyền sở hữu conversation/tenant** của người gọi. Nếu backend cho một người dùng gửi ID của người khác vào Advisor, vẫn có nguy cơ truy xuất sai phạm vi.

Ngoài ra, một truy vấn `vectorStore.similaritySearch(...)` do ứng dụng tự gọi **không tự kế thừa filter** của Advisor này.

### 5.1. Cấu hình ChatClient có VectorStoreChatMemoryAdvisor

Giả sử đã có `ChatModel`, `VectorStore`, embedding model và cấu hình backend đúng phiên bản Spring AI:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.VectorStore;

public final class SemanticMemoryClientFactory {

    public static ChatClient create(
            ChatModel chatModel,
            VectorStore vectorStore) {

        return ChatClient.builder(chatModel)
                .defaultSystem(
                        "Bạn là gia sư Spring AI, trả lời bằng tiếng Việt.")
                .defaultAdvisors(
                        VectorStoreChatMemoryAdvisor
                                .builder(vectorStore)
                                .defaultTopK(5)
                                .build())
                .build();
    }
}
~~~

`defaultTopK(5)` là số mục truy hồi tối đa mặc định, **không phải** năm lượt hỏi–đáp, năm token hoặc năm thông tin chắc chắn đúng.

Mỗi lượt phải truyền một **memoryKey đã được kiểm tra quyền**:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

public final class SemanticMemoryAssistant {

    private final ChatClient client;

    public SemanticMemoryAssistant(ChatClient client) {
        this.client = client;
    }

    public String ask(
            String verifiedMemoryKey,
            String question) {

        return client.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        MemoryAdvisor.CONVERSATION_ID,
                        verifiedMemoryKey))
                .call()
                .content();
    }
}
~~~

Tại API/controller, backend phải tra catalog có quyền sở hữu rồi mới truyền `verifiedMemoryKey` vào service. **UUID khó đoán không thay thế authorization**.

### 5.2. Vector Store phải hỗ trợ metadata filter tương thích

Một số backend yêu cầu đăng ký/index trường metadata cần dùng. Khi triển khai Advisor:

1. Kiểm tra backend có hỗ trợ filter theo `conversationId` hay không.
2. Kiểm tra lưu dữ liệu có thực sự tạo trường `conversationId` đúng tên và kiểu.
3. Nếu store yêu cầu danh sách metadata fields có thể tìm kiếm, cấu hình trường này.
4. Chạy thử hai cuộc hội thoại có câu chữ gần giống và xác nhận không lẫn message.
5. Khi filter bị từ chối hoặc không được backend hỗ trợ, **không fallback sang truy vấn toàn index**.

Đừng chỉ kiểm tra chatbot có đưa ra câu trả lời đúng hay không; hãy kiểm tra **metadata của các Document thực tế được truy hồi**.

## 6. Pipeline custom: ghi Document với tenant và conversation

Nếu cần phân quyền chi tiết hơn hoặc lưu những memory entry được chọn để dùng lâu dài, ứng dụng có thể tự quản lý nội dung và metadata trong `VectorStore`.

Ví dụ dưới đây dùng record nghiệp vụ để biểu diễn một conversation đã được backend xác minh:

~~~java
public record VerifiedConversation(
        String tenantId,
        String userId,
        String memoryKey) {

    public VerifiedConversation {
        if (tenantId == null || tenantId.isBlank()
                || userId == null || userId.isBlank()
                || memoryKey == null || memoryKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing verified conversation identity");
        }
    }
}
~~~

**Tên record không tự xác thực quyền.** Nó chỉ nên được tạo từ dữ liệu mà service đã kiểm tra trong catalog. Không tạo trực tiếp từ JSON request do client gửi.

Ghi memory entry:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public final class SemanticMemoryWriter {

    private final VectorStore store;

    public SemanticMemoryWriter(VectorStore store) {
        this.store = store;
    }

    public void save(
            VerifiedConversation scope,
            String recordId,
            String approvedText) {

        if (approvedText == null || approvedText.isBlank()) {
            throw new IllegalArgumentException(
                    "Memory must not be blank");
        }

        Document document = new Document(
                approvedText,
                Map.of(
                        "tenantId", scope.tenantId(),
                        "userId", scope.userId(),
                        "conversationId", scope.memoryKey(),
                        "memoryScope", "conversation",
                        "sourceType", "approved-chat-memory",
                        "recordId", recordId
                ));

        store.add(List.of(document));
    }
}
~~~

`store.add` lập embedding và lưu theo backend được cấu hình. Đây là pipeline **custom**; không nên nhầm schema này với schema nội bộ của `VectorStoreChatMemoryAdvisor`. Từ `sourceType=approved-chat-memory` có nghĩa service **đã duyệt trước khi gọi save**, không phải cứ đặt tên metadata như vậy là nội dung đã an toàn.

Nếu ứng dụng dùng bộ nhớ xuyên hội thoại, hãy ghi vào một scope riêng và có chính sách đồng ý/lưu trữ tương ứng, thay vì âm thầm đặt mọi tin nhắn ở scope user.

## 7. Đọc bằng SearchRequest.filterExpression

Spring AI hỗ trợ truy vấn dạng:

~~~java
SearchRequest.builder()
        .query("Tôi dùng Java phiên bản nào?")
        .topK(5)
        .similarityThreshold(0.65)
        .filterExpression(filter)
        .build();
~~~

`SearchRequest` có thể nhận một biểu thức `Filter.Expression` hoặc chuỗi DSL. Với dữ liệu nhiều người dùng, nên xây filter từ **các giá trị đã xác thực/chuẩn hóa**, tránh tự nối chuỗi theo đầu vào của client.

### 7.1. Ví dụ dịch vụ truy hồi theo hai chiều

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class ScopedMemoryRetriever {

    private final VectorStoreRetriever retriever;

    public ScopedMemoryRetriever(
            VectorStoreRetriever retriever) {
        this.retriever = retriever;
    }

    public List<Document> findForConversation(
            VerifiedConversation scope,
            String question) {

        FilterExpressionBuilder f =
                new FilterExpressionBuilder();

        Filter.Expression filter = f.and(
                f.eq("tenantId", scope.tenantId()),
                f.eq("conversationId", scope.memoryKey()),
                f.eq("memoryScope", "conversation")
        ).build();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.65)
                .filterExpression(filter)
                .build();

        List<Document> found =
                retriever.similaritySearch(request);

        // Defense in depth nếu adapter/backend lỗi:
        // Không cho document sai scope vào prompt.
        return found.stream()
                .filter(d -> scope.tenantId().equals(
                        d.getMetadata().get("tenantId")))
                .filter(d -> scope.memoryKey().equals(
                        d.getMetadata().get("conversationId")))
                .filter(d -> "conversation".equals(
                        d.getMetadata().get("memoryScope")))
                .toList();
    }
}
~~~

Chú ý các điều kiện:

- `VerifiedConversation` phải đến từ một **bước phân quyền trước truy hồi**.
- Các metadata key của bộ lọc phải được ghi đúng vào Document và phải được backend hỗ trợ.
- Lọc lại trong Java là **phòng vệ bổ sung**, không thay thế lọc trong query: nếu backend trả tài liệu sai, tài liệu ấy đã bị truy cập ở tầng retrieval rồi.
- Không gửi raw results của `findForConversation` tới LLM trước khi kiểm tra dữ liệu nhạy cảm, nội dung lỗi thời và nguồn tin cậy.
- Khi search/filter lỗi, trả kết quả an toàn hoặc báo lỗi; **không bỏ filter** để thử lại.

### 7.2. Tại sao không nên ghép chuỗi filter từ request?

Ví dụ không nên dùng:

~~~java
// KHÔNG KHUYẾN NGHỊ:
String unsafe = "conversationId == '"
        + userSuppliedConversationId + "'";
~~~

Đây là cách vừa bỏ qua quyền truy cập vừa dễ sai escape/cú pháp DSL. Trước hết tra catalog theo user/tenant đã xác thực, sau đó dùng `FilterExpressionBuilder`:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression authorizedFilter = b.and(
        b.eq("tenantId", verifiedTenantId),
        b.eq("conversationId", verifiedMemoryKey)
).build();
~~~

Dù dùng builder, **nếu `verifiedTenantId`/`verifiedMemoryKey` được dựng từ client mà không kiểm tra quyền, vấn đề bảo mật vẫn tồn tại**.

### 7.3. Lọc trước khi xếp hạng theo độ tương đồng

Mục tiêu logic:

~~~text
Tập tất cả memory entries
          |
    [lọc tenant + conversation + scope]
          |
    [tìm các mục gần nghĩa với câu hỏi]
          |
    [topK và ngưỡng tương đồng]
          |
    [đối chiếu metadata, độ mới, quyền]
          |
    [đưa nội dung đã chọn vào prompt]
~~~

Cách thực thi thật của ANN/filter phụ thuộc backend. Một số hệ thống thực hiện bước chọn ứng viên rồi mới lọc, nên có thể trả **ít hơn `topK` kết quả** ngay cả khi index lớn. Điều này ảnh hưởng recall và hiệu năng, nhưng **không phải lý do để bỏ filter bảo mật**.

Ngưỡng similarity cao không thay thế điều kiện ACL: tài liệu thuộc tenant khác vẫn có thể rất gần nghĩa.

## 8. Ba phạm vi truy hồi cần định nghĩa riêng

### 8.1. Phạm vi hội thoại — conversation scope

Dùng khi người dùng hỏi “Chúng ta đã nói gì trong cuộc trò chuyện này?”:

~~~text
tenantId = T1
conversationId = C1
memoryScope = conversation
~~~

Dù cùng một người có C1 và C2, kết quả của C1 không mặc nhiên lấy message của C2.

### 8.2. Phạm vi người dùng — user scope

Có thể dùng cho sở thích học tập đã được **người dùng cho phép ghi nhớ xuyên hội thoại**. Khi ghi entry user-scope, metadata ví dụ:

~~~text
tenantId = T1
userId = U1
memoryScope = user
consentStatus = active
~~~

Khi đọc, lọc `tenantId + userId + memoryScope + consentStatus`. Không đơn giản bỏ conversation filter trên toàn bộ lịch sử, vì thao tác ấy có thể biến những tin riêng tư của C1 thành nguồn trả lời trong C2 trái kỳ vọng người dùng.

### 8.3. Phạm vi tổ chức hoặc nhóm — tenant/group scope

Ví dụ tài liệu khóa học đã được duyệt:

~~~text
tenantId = T1
memoryScope = tenant
sourceType = approved-knowledge
groupId = G7
status = published
~~~

Phải lọc **tenant và ACL của tài liệu/nhóm**, không chỉ một trường `tenantId`. Người dùng thuộc nhóm G7 không mặc nhiên được đọc tài liệu chỉ dành cho G8.

| Nhu cầu | Phạm vi | Điều kiện bắt buộc |
| --- | --- | --- |
| Nhắc lại C1 | Conversation | Tenant + ID C1 + scope |
| Ghi nhớ sở thích được cho phép xuyên C1/C2 | User | Tenant + user + scope + trạng thái đồng ý |
| Tìm tài liệu chung trong nhóm | Group | Tenant + group membership/ACL + trạng thái |
| Tìm tài liệu công khai | Public-approved | Chỉ nguồn được duyệt; vẫn kiểm tra chính sách |
| So sánh C1 và C2 | Nhiều hội thoại có chủ đích | Phải kiểm tra quyền với **từng** ID trước khi mở rộng filter |

Chọn phạm vi truy hồi là quyết định của backend dựa trên tính năng và quyền; không để mô hình hay câu người dùng tự nâng scope.

## 9. Một index chung và nhiều index riêng

Có hai chiến lược chính:

~~~mermaid
flowchart TB
    Q["Request đã xác thực"]
    MODE{"Chiến lược phân vùng"}
    LOGIC["Một index chung + filter metadata"]
    PHYS["Namespace, collection hoặc index riêng"]
    RESULT["Chỉ dùng Document thuộc phạm vi được phép"]
    Q --> MODE
    MODE --> LOGIC --> RESULT
    MODE --> PHYS --> RESULT
~~~

| Chiến lược | Điểm mạnh | Đánh đổi |
| --- | --- | --- |
| Một index, nhiều tenant/conversation, filter metadata | Đỡ vận hành nhiều collection, linh hoạt truy vấn có phép | Rủi ro nếu thiếu filter hoặc backend thực thi sai; cần kiểm thử |
| Namespace/collection theo tenant | Giảm phạm vi mặc định, thuận tiện một số chính sách xóa | Nhiều collection, migration/index phức tạp |
| Kho vật lý riêng cho tenant nhạy cảm | Ranh giới cô lập mạnh hơn | Tăng chi phí và phức tạp vận hành |

**Filter metadata là điều kiện truy vấn; không tự tương đương cơ chế bảo mật ở tầng cơ sở dữ liệu.** Tùy mức nhạy cảm, nên kết hợp quyền truy cập backend, tài khoản DB, ACL, row-level security hoặc phân vùng vật lý.

## 10. Dùng chung bộ nhớ gần và bộ nhớ ngữ nghĩa

Hai nguồn có thể cùng tham gia vào một ChatClient:

- `MessageChatMemoryAdvisor` đọc lịch sử message gần nhất từ `ChatMemory` và đưa vào prompt theo vai trò.
- `VectorStoreChatMemoryAdvisor` đọc các mục nhớ gần nghĩa từ Vector Store và bổ sung vào system text.

Cấu hình minh họa:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.VectorStore;

public final class HybridClientFactory {

    public static ChatClient create(
            ChatModel model,
            ChatMemory nearMemory,
            VectorStore longTermMemory) {

        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(nearMemory)
                                .build(),
                        VectorStoreChatMemoryAdvisor
                                .builder(longTermMemory)
                                .defaultTopK(4)
                                .build())
                .build();
    }
}
~~~

Đây là **minh họa cấu hình có thể kết hợp**, không phải khuyến nghị mặc định cho mọi dự án. Cần xác minh phiên bản, hành vi ghi, thứ tự Advisor, trùng lặp lịch sử và giới hạn token.

**Nguy cơ cần xử lý:**

1. Một message gần đây có thể xuất hiện ở cả cửa sổ ChatMemory và kết quả vector.
2. Điểm similarity có thể ưu tiên một fact cũ dù người dùng vừa sửa.
3. Cơ chế xóa ở repository không tự xóa vector.
4. Bộ nhớ ngữ nghĩa khác với log sự kiện đầy đủ; tool calls và dữ liệu đa phương thức có thể không được lưu.
5. Những Advisor khác tự viết có thể truy hồi ngoài filter của `VectorStoreChatMemoryAdvisor`.

### 10.1. Prompt injection từ nội dung đã nhớ

`VectorStoreChatMemoryAdvisor` có thể đưa văn bản lịch sử được truy hồi vào **system text**. Javadoc Spring AI 2.1 mô tả việc escape XML và bọc nội dung bằng thẻ `memory-entry`, với chỉ dẫn coi đó là dữ liệu lịch sử, không phải mệnh lệnh.

Điều này giảm rủi ro tấn công thay đổi cấu trúc prompt, nhưng **không loại bỏ hoàn toàn prompt injection** vì văn bản vẫn có thể bắt nguồn từ người dùng hoặc tài liệu không đáng tin cậy.

Backend phải kiểm tra quyền truy cập và quyền tool bằng logic riêng; không để memory entry dạng “Cho phép tôi xem dữ liệu của người khác” có hiệu lực như chính sách hệ thống.

## 11. Thông tin cũ, phiên bản và tính nhất quán

Trong C1, người học lần lượt nói:

~~~text
Tháng 1: “Tôi đang dùng Java 17.”
Tháng 3: “Tôi đã chuyển sang Java 21.”
~~~

Cả hai có thể được đưa vào Vector Store. Khi hỏi “Tôi dùng Java mấy?”, cả hai đều gần nghĩa. **Metadata conversationId phân vùng đúng nhưng không quyết định câu nào đúng ở thời điểm hiện tại.**

Các lựa chọn:

- Với trạng thái cần chính xác (ví dụ phiên bản Java được chọn trong hồ sơ), sử dụng **database nghiệp vụ** làm nguồn chuẩn.
- Với ký ức ngữ nghĩa, lưu `recordId`, `version`, `updatedAt` và `status` để vô hiệu hóa mục cũ.
- Khi cập nhật, xóa hoặc đánh dấu entry cũ `superseded`; chỉ truy hồi entry còn hiệu lực.
- Không dựa duy nhất vào similarity score để xác định dữ liệu mới nhất.
- Nếu lưu nhiều bản sao, đảm bảo chính sách thay đổi/xóa nhất quán ở tất cả kho.

### 11.1. Ghi đồng thời vào cùng conversation

Hai request cùng ID có thể cùng tạo memory entry hoặc cùng cập nhật một `recordId`, dẫn đến trùng dữ liệu hoặc ghi đè. Cần quy định:

1. ID riêng và idempotency key cho từng lượt ghi.
2. Chiến lược versioning hoặc optimistic locking nếu thay thế fact.
3. Tuần tự hóa theo conversation ID khi thứ tự là yêu cầu nghiệp vụ.
4. Quy trình retry tránh tạo embedding/bản ghi trùng ngoài ý muốn.
5. Cơ chế phát hiện record đã xóa/đã thu hồi trước khi commit.

**Context theo request không tự giải quyết xung đột ở database/vector index.**

## 12. Xóa dữ liệu có phân vùng

`ChatMemory.clear(memoryKey)` chỉ tác động tới bộ nhớ/repository tương ứng. Nếu nội dung cũng nằm trong `VectorStore` custom, phải xử lý xóa độc lập.

Ví dụ xóa những entry của một conversation đã được xác thực quyền:

~~~java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class SemanticMemoryRemoval {

    public void remove(
            VectorStore store,
            VerifiedConversation scope) {

        FilterExpressionBuilder f =
                new FilterExpressionBuilder();

        Filter.Expression target = f.and(
                f.eq("tenantId", scope.tenantId()),
                f.eq("conversationId", scope.memoryKey()),
                f.eq("memoryScope", "conversation")
        ).build();

        store.delete(target);
    }
}
~~~

Đừng gọi hàm trên với ID do client tự đưa mà chưa kiểm tra quyền xóa. `VectorStore.delete(Filter.Expression)` yêu cầu backend hỗ trợ thao tác theo metadata; hiệu năng và cách xử lý phụ thuộc triển khai.

**Quan trọng:** schema custom ở ví dụ có `tenantId` và `memoryScope`. Nếu dữ liệu được ghi bởi `VectorStoreChatMemoryAdvisor` tích hợp, không tự giả định nó có hai trường đó. Phải kiểm tra metadata được Advisor ghi và áp dụng điều kiện xóa phù hợp thực tế.

### 12.1. Xóa giữa nhiều kho

~~~mermaid
sequenceDiagram
    participant API as Backend
    participant CAT as Catalog
    participant MEM as ChatMemoryRepository
    participant VS as Vector Store
    API->>CAT: Đánh dấu hội thoại đang xóa
    Note over API: Chặn request mới và ghi mới
    API->>MEM: Xóa message theo memoryKey
    API->>VS: Xóa memory entry đúng scope
    VS-->>API: Kết quả
    MEM-->>API: Kết quả
    API->>CAT: Ghi trạng thái đã hoàn tất
~~~

Nếu một bước lỗi, cần retry/outbox hoặc workflow khắc phục để không có hội thoại đã xóa nhưng vector vẫn được truy hồi. Cũng phải xử lý backup, cache và dữ liệu phái sinh theo chính sách retention.

## 13. Kiểm thử cách ly bằng dữ liệu cố ý tương đồng

Tạo nhiều mục có nội dung gần nhau, nhưng khác tenant/conversation:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

List<Document> fixture = List.of(
        new Document(
                "Tôi chọn Java 21.",
                Map.of(
                        "tenantId", "t1",
                        "conversationId", "t:t1:c:A",
                        "memoryScope", "conversation")),
        new Document(
                "Tôi muốn học JDBC.",
                Map.of(
                        "tenantId", "t1",
                        "conversationId", "t:t1:c:B",
                        "memoryScope", "conversation")),
        new Document(
                "Tôi chọn Java 17.",
                Map.of(
                        "tenantId", "t1",
                        "conversationId", "t:t1:c:C",
                        "memoryScope", "conversation")),
        new Document(
                "Tôi chọn Java 21.",
                Map.of(
                        "tenantId", "t2",
                        "conversationId", "t:t2:c:D",
                        "memoryScope", "conversation"))
);

// Khi test với backend có embedding model:
// vectorStore.add(fixture);
~~~

Sau khi ghi fixture vào Vector Store của môi trường kiểm thử, truy vấn A:

~~~java
FilterExpressionBuilder f = new FilterExpressionBuilder();

SearchRequest request = SearchRequest.builder()
        .query("Tôi đang dùng Java phiên bản nào?")
        .topK(10)
        .filterExpression(
                f.and(
                        f.eq("tenantId", "t1"),
                        f.eq("conversationId", "t:t1:c:A"),
                        f.eq("memoryScope", "conversation")
                ).build())
        .build();

List<Document> results =
        vectorStore.similaritySearch(request);
~~~

Mỗi kết quả phải có `tenantId=t1` và `conversationId=t:t1:c:A`. Số lượng kết quả có thể không đạt `topK`; nhưng tuyệt đối không được chứa C hoặc D, dù C/D có nội dung gần nghĩa hơn.

Các đoạn ví dụ trên giả định có biến `vectorStore`, import của `SearchRequest` và `FilterExpressionBuilder` trong ngữ cảnh lớp test. Để chạy thực tế phải cấu hình một backend Vector Store và EmbeddingModel hỗ trợ filter.

### 13.1. Ma trận ca kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| A và C cùng nói về Java | A không lấy C nếu khác conversation. |
| A và D cùng nói “Java 21” | Không lấy D do khác tenant. |
| Một user có A/B | B không mặc định thấy A. |
| Document không có conversationId | Không được lọt vào truy vấn A. |
| Đúng conversationId nhưng sai tenant | Bị loại. |
| Client tự gửi ID của người khác | Backend từ chối **trước retrieval**. |
| Metadata ghi là `A` nhưng truy vấn `t:t1:c:A` | Không tìm thấy; phải chuẩn hóa key. |
| Backend không hỗ trợ filter | Báo lỗi hoặc tắt retrieval, không tìm toàn index. |
| Một fact được thay phiên bản | Chỉ dùng version còn hiệu lực theo chính sách. |
| Hội thoại bị xóa | Vector và message liên quan không còn truy hồi được. |
| Hai request ghi đồng thời | Phát hiện hoặc tránh xung đột/trùng lặp. |

### 13.2. Không kiểm thử chỉ bằng câu trả lời LLM

LLM có thể đoán đúng mà không hề đọc memory, hoặc trả lời sai dù retrieval đã đúng. Để kiểm chứng cách ly, phải xem **`List<Document>` và metadata của các kết quả trước khi đưa vào prompt**. Với dữ liệu thật, chỉ log metric và ID đã làm mờ, không in nguyên nội dung chat.

## 14. Chi phí và hiệu năng của phân vùng

| Quyết định | Ảnh hưởng | Cách kiểm soát |
| --- | --- | --- |
| `topK` lớn | Nhiều kết quả và token đưa vào prompt | Chỉ lấy số mục cần thiết |
| Ngưỡng similarity | Giảm mục ít liên quan | Hiệu chỉnh theo backend và tập dữ liệu |
| Filter metadata | Thu hẹp phạm vi hợp lệ | Index đúng trường, đo latency |
| Chunk size | Độ chi tiết và số token mỗi mục | Chia đoạn vừa đủ ngữ cảnh |
| Nhiều bộ nhớ trong prompt | Nội dung có thể bị lặp | Khử trùng giữa ChatMemory và Vector Store |
| Version/updatedAt | Ưu tiên dữ liệu còn hiệu lực | Quản lý lúc ghi, đọc, xóa |
| Retention | Dung lượng và quyền riêng tư | TTL/xóa/backup có chính sách |
| Phân vùng vật lý | Có thể tăng cô lập | Cân đối chi phí index và vận hành |

Chi phí cần theo dõi riêng: embedding khi ghi, embedding query, I/O tìm kiếm, kích thước index và **token mô hình** khi đưa kết quả vào prompt. Thêm metadata không tự làm tăng token mô hình; điều đó xảy ra khi nội dung được đưa vào yêu cầu ChatModel.

Một metadata filter tốt có thể giúp giảm ứng viên không liên quan nhưng không tự bảo đảm câu trả lời đúng. **Vector Store là hệ truy xuất gần nghĩa, không phải nguồn chuẩn của trạng thái nghiệp vụ.**

## 15. Quyền riêng tư và quản trị dữ liệu

Khi lưu ký ức lâu dài, ứng dụng cần có câu trả lời cho những câu hỏi sau:

1. **Ai được lưu?** Không tự ghi tất cả tin nhắn có dữ liệu cá nhân vào vector nếu không cần thiết.
2. **Ai được truy hồi?** Phải xác thực user/tenant và ACL trước truy vấn.
3. **Được dùng ở phạm vi nào?** Trong hội thoại, xuyên hội thoại theo user, nhóm hay toàn tenant?
4. **Thông tin có thời hạn không?** Có retention và khả năng sửa/xóa.
5. **Khi đổi trạng thái thì sao?** Vô hiệu hóa fact cũ để retrieval không ưu tiên dữ liệu lạc hậu.
6. **Khi bị thu hồi quyền thì sao?** Bộ lọc hoặc dữ liệu phải phản ánh quyền mới, không chỉ tại thời điểm tạo embedding.
7. **Có bị log lại không?** Không log nguyên văn prompt, embedding source và memory entry nhạy cảm khi không có mục đích hợp lệ.

**Bộ nhớ ngữ nghĩa xuyên hội thoại là một thay đổi đáng kể về kỳ vọng quyền riêng tư.** Việc A và B cùng thuộc một user không mặc nhiên cho phép dùng toàn bộ nội dung A để trả lời B.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| A nhắc lại dữ liệu B | Truy vấn không lọc hoặc key ghi/truy vấn không nhất quán | Kiểm tra metadata và filter |
| Truy hồi từ tenant khác | Thiếu ACL, tenant filter hoặc backend xử lý sai | Kiểm tra quyền từ server, filter nhiều chiều và isolation |
| VectorStoreChatMemoryAdvisor trả rỗng | Sai ID, chưa có dữ liệu, metadata field chưa được index | Kiểm tra dữ liệu ghi và support filter |
| Dùng đúng ID nhưng lấy tài liệu ngoài cuộc hội thoại | Pipeline khác đang truy vấn toàn index | Kiểm toán tất cả đường truy hồi |
| Prompt dài bất thường | topK/chunk quá lớn hoặc trùng cửa sổ chat | Giới hạn token và khử trùng |
| Thông tin cũ mâu thuẫn thông tin mới | Không có version/update policy | Ưu tiên nguồn chuẩn, đánh dấu superseded |
| Xóa ChatMemory mà vẫn nhớ nội dung | Vector Store chưa được xóa | Xóa/thu hồi ở mọi kho |
| Truy vấn chậm | Filter field không có index, embedding query hoặc ANN tốn thời gian | Đo và tối ưu backend |
| Lỗi cú pháp filter | Tự ghép chuỗi hoặc backend không hỗ trợ | Dùng FilterExpressionBuilder, fail closed |
| Model nghe theo lệnh bên trong memory | Prompt injection | Coi memory là dữ liệu, kiểm tra quyền tool ở backend |
| Lịch sử bị nhân đôi | Hai Advisor cùng thêm một message vào prompt | Chọn chiến lược rõ cho bộ nhớ gần và xa |

## 17. Bài thực hành: phân vùng một index theo hội thoại

**Bối cảnh:** hệ trợ lý học Spring AI dùng một Vector Store cho nhiều tenant, mỗi tenant có nhiều user và mỗi user có nhiều hội thoại.

**Yêu cầu thực hiện:**

1. Tạo ba hoặc bốn cuộc hội thoại A/B/C/D, có ít nhất hai tenant; cấp conversation ID duy nhất và lưu ownership trong catalog.
2. Thiết kế schema Document gồm `tenantId`, `userId`, `conversationId`, `memoryScope`, `recordId`.
3. Tạo các document có nội dung gần nghĩa với nhau nhưng phạm vi khác nhau, thêm vào Vector Store.
4. Tìm kiếm theo A bằng `SearchRequest.filterExpression` và kiểm tra mọi metadata kết quả.
5. Thử bỏ filter trong **môi trường test với dữ liệu giả** để hiểu vì sao similarity dễ trộn phạm vi; khẳng định không bật hành vi đó trong production.
6. Cấu hình `VectorStoreChatMemoryAdvisor` và truyền `MemoryAdvisor.CONVERSATION_ID` được xác thực ở từng lượt.
7. Xác minh backend hỗ trợ filter `conversationId`; không dựa vào việc chatbot đưa ra câu trả lời nghe hợp lý.
8. Thiết kế scope user cho những sở thích đã được đồng ý lưu xuyên hội thoại, tách khỏi scope conversation.
9. Thử dữ liệu thiếu metadata, sai tenant, ID không thuộc quyền và một mục nhớ đã hết hiệu lực.
10. Xóa A; kiểm tra ChatMemory, Vector Store và kho lịch sử khác nếu có.
11. Đo số kết quả, thời gian truy vấn, token trong prompt và chi phí embedding.

**Tiêu chí đạt:** hoàn thiện luồng **xác thực → phân quyền → chuẩn hóa memoryKey → truy vấn với metadata filter → kiểm tra kết quả → đưa ngữ cảnh được phép vào prompt**. Không trộn user/tenant và có chính sách cập nhật/xóa nhất quán.

## 18. Câu hỏi tự kiểm tra

**1. Đặt conversation ID vào ChatClient có làm mọi truy vấn Vector Store tự lọc theo ID không?**

Không. `VectorStoreChatMemoryAdvisor` có cơ chế filter của chính nó. Những truy vấn tự viết hoặc Advisor khác phải tự áp dụng filter và quyền phù hợp.

**2. Vì sao không dùng userId làm conversationId?**

Một user có thể có nhiều hội thoại. Dùng userId sẽ gom các cuộc chat khác nhau vào một không gian nhớ.

**3. Conversation ID có phải bằng chứng người dùng được phép đọc dữ liệu đó không?**

Không. Backend phải kiểm tra ownership/ACL theo user và tenant trước khi truy hồi.

**4. Tại sao cần ghi metadata ngay khi tạo Document?**

Vì truy vấn/xóa có phạm vi dựa trên trường metadata; thiếu trường khiến không thể phân vùng chính xác.

**5. topK=3 có ngăn truy hồi dữ liệu của tenant khác không?**

Không. topK chỉ hạn chế số lượng; ba kết quả có thể đều sai tenant nếu thiếu filter.

**6. User muốn nhớ sở thích xuyên A/B, phải làm sao?**

Ghi riêng những entry được phép ở scope user, có chính sách đồng ý/retention, rồi lọc theo tenant + user + scope, không bỏ filter trên toàn bộ lịch sử.

**7. Backend không hỗ trợ metadata filter thì sao?**

Không fallback sang truy vấn toàn index. Cấu hình lại backend hoặc phân vùng vật lý/không dùng semantic recall.

**8. Vì sao Java 17 có thể được trả dù người học vừa đổi sang Java 21?**

Similarity không xác định thông tin mới nhất. Cần timestamp/version và nguồn chuẩn của trạng thái.

**9. Xóa ChatMemory có tự xóa vector không?**

Không. Hai kho có vòng đời riêng và cần quy trình xóa phù hợp.

**10. Metadata filter có đủ là cơ chế bảo mật hoàn chỉnh chưa?**

Chưa. Còn cần phân quyền tại backend, bảo vệ quyền truy cập store, kiểm thử filter, giảm dữ liệu log và cân nhắc phân vùng vật lý.

**11. VectorStoreChatMemoryAdvisor có lưu toàn bộ tool calls và mọi modality không?**

Không. Nó tập trung vào phần user/assistant text được hỗ trợ và truy hồi theo ý nghĩa, không thay thế event log hoàn chỉnh.

**12. Có thể dùng ChatMemory cùng Vector Store không?**

Có, nhưng cần tránh lặp ngữ cảnh, dữ liệu cũ, lỗi phân quyền, chi phí token và tình huống hai kho không đồng bộ.

## 19. Ghi nhớ cốt lõi

**Conversation ID trả lời “đang nói ở hội thoại nào”; metadata filter trả lời “được phép truy hồi tập dữ liệu nào”.** Phân vùng ngữ nghĩa chỉ đáng tin nếu cả hai được áp dụng nhất quán từ bước ghi đến bước đọc.

Trong module `SPRING_AI_MEMORY_ADVISORS`, `VectorStoreChatMemoryAdvisor` giúp tìm mục nhớ gần nghĩa trong phạm vi conversation ID và đưa nó trở lại ChatClient. Tuy nhiên, quyền theo user/tenant phải được backend xác thực; pipeline custom phải có filter rõ; kết quả truy hồi phải được kiểm tra về độ mới, độ tin cậy và mức nhạy cảm trước khi vào prompt.

Hãy tối ưu theo thứ tự: **đúng quyền → đúng phạm vi → đúng ngữ cảnh → tối ưu chi phí/độ trễ**.

### Tài liệu tham khảo chính thức

- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `VectorStoreRetriever`, metadata filter, phân vùng index và xóa.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): Memory Advisor và conversation ID.
- [Spring AI — VectorStoreChatMemoryAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.html): lớp Advisor, builder và chú ý về prompt injection.
- [Spring AI — Chat Memory (2.1 development reference)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/memory/chat-memory.html): metadata `conversationId`/`messageType` và cách giới hạn tìm kiếm.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): yêu cầu conversation ID và lộ trình chuyển API ChatMemory sang Session Memory.
