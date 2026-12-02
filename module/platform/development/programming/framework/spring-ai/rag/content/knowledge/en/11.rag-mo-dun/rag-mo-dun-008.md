# Truyền cấu hình theo yêu cầu mà không chia sẻ trạng thái người dùng

## Vì sao cấu hình RAG cần theo từng request?

Một ứng dụng Retrieval-Augmented Generation (RAG) có thể phục vụ nhiều người dùng, tenant và cuộc hội thoại cùng lúc. Mỗi request có thể cần phạm vi tài liệu, bộ lọc metadata, mã hội thoại hoặc một số tùy chọn xử lý khác nhau. Ví dụ, nhân viên thuộc tenant A chỉ được tìm trong tài liệu của tenant A; một request khác của tenant B phải được giới hạn vào dữ liệu của tenant B.

Nếu lưu các giá trị này vào một đối tượng dùng chung rồi thay đổi trước mỗi lần gọi mô hình, hai request chạy đồng thời có thể ghi đè cấu hình của nhau. Khi đó, truy vấn của người dùng này có thể sử dụng filter, conversation ID hoặc context của người dùng khác. Đây vừa là lỗi đồng thời, vừa có thể trở thành lỗ hổng rò rỉ dữ liệu.

Spring AI cung cấp cách truyền tham số qua từng lần gọi `ChatClient` và advisor chain. Ứng dụng có thể giữ một `ChatClient` đã cấu hình dùng chung, còn các giá trị phụ thuộc người dùng được truyền vào prompt cụ thể. Cách tổ chức này phù hợp với module **SPRING_AI_RAG**, nơi pipeline cần nạp tài liệu, embedding, vector store, truy xuất, bổ sung ngữ cảnh, đánh giá câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát và tối ưu chi phí.

## Phân biệt cấu hình dùng chung và cấu hình theo request

Cấu hình dùng chung là những giá trị ổn định trong suốt vòng đời của client hoặc ứng dụng, ví dụ:

- Chat model và embedding model được sử dụng.
- Vector store và index mặc định.
- Timeout, giới hạn tài nguyên và chính sách retry.
- Advisor chain mặc định và template hệ thống dùng chung.
- Các giới hạn vận hành như số chunk tối đa theo chính sách của ứng dụng.

Cấu hình theo request là những giá trị gắn với một người dùng hoặc một lần gọi:

- Tenant hoặc phạm vi dữ liệu được phép truy cập.
- Filter expression được tạo từ danh tính đã xác thực.
- Conversation ID để đọc và ghi lịch sử đúng cuộc hội thoại.
- Ngôn ngữ phản hồi hoặc định dạng đầu ra theo yêu cầu.
- Một số tham số truy xuất mà advisor hoặc tầng ứng dụng hỗ trợ truyền động.

| Cấu hình | Phạm vi phù hợp | Cách quản lý |
|---|---|---|
| Chat model, VectorStore | Dùng chung theo ứng dụng hoặc nhóm nghiệp vụ | Bean được cấu hình khi khởi động |
| Template RAG mặc định | Dùng chung, ít thay đổi | Cấu hình advisor bất biến |
| Tenant filter | Từng request | Tạo từ principal đã xác thực và truyền vào advisor |
| Conversation ID | Từng cuộc hội thoại | Kiểm tra quyền sở hữu rồi truyền vào memory advisor |
| Ngôn ngữ trả lời | Từng request | Tham số của prompt |
| Top K hoặc threshold | Mặc định dùng chung; có thể thay đổi theo request nếu API hỗ trợ | Truyền tham số được hỗ trợ hoặc dùng retriever tùy chỉnh |

Không phải mọi thuộc tính của advisor đều tự động có thể thay đổi theo request. Chỉ những tham số mà advisor hoặc adapter hỗ trợ mới nên được truyền động. Nếu cần thay đổi cấu hình truy xuất mà API không hỗ trợ, hãy thiết kế retriever hoặc advisor riêng nhận request context bất biến thay vì sửa một advisor dùng chung.

## Dùng AdvisorSpec để truyền tham số theo từng lần gọi

Một `ChatClient` có thể được tạo một lần với các advisor mặc định. Mỗi lần gọi, ứng dụng truyền thêm tham số bằng callback `advisors(...)`. Tham số được gắn vào request hiện tại và advisor có thể đọc chúng trong quá trình xử lý.

Với `QuestionAnswerAdvisor`, một trường hợp thường gặp là truyền filter expression riêng cho lần truy vấn. Ví dụ sau giả định ứng dụng đã có một `TenantFilterFactory` tạo biểu thức hợp lệ theo cú pháp của vector store:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

QuestionAnswerAdvisor ragAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(5)
                        .similarityThreshold(0.72)
                        .build())
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(ragAdvisor)
        .build();
~~~

Ở đây, model, vector store, số kết quả mặc định và ngưỡng tương đồng được cấu hình khi tạo client. Mỗi request có thể bổ sung filter riêng:

~~~java
public String answer(
        String question,
        AuthenticatedUser user) {

    String tenantFilter =
            tenantFilterFactory.forTenant(user.tenantId());

    return chatClient.prompt()
            .user(question)
            .advisors(advisorSpec -> advisorSpec.param(
                    QuestionAnswerAdvisor.FILTER_EXPRESSION,
                    tenantFilter))
            .call()
            .content();
}
~~~

`AuthenticatedUser` và `TenantFilterFactory` là kiểu do ứng dụng định nghĩa. `tenantId` phải lấy từ principal hoặc security context đã được xác thực. Factory cần tạo filter expression đúng cú pháp backend và xử lý an toàn giá trị; không nối trực tiếp chuỗi tenant do người dùng gửi trong query parameter hoặc request body.

`QuestionAnswerAdvisor.FILTER_EXPRESSION` là tham số được dùng trong các phiên bản Spring AI hỗ trợ filter động cho advisor. Hãy xác minh hằng số và cách truyền tham số trong phiên bản dependency của dự án. Cú pháp filter cũng phụ thuộc khả năng của vector store. Nếu adapter không hỗ trợ filter tương ứng, không được bỏ qua điều kiện phân quyền để request tiếp tục chạy.

Tham số được gắn với lần gọi hiện tại. Không cần thay đổi filter trên đối tượng `ragAdvisor` hoặc `chatClient` trước mỗi request. Đây là điểm quan trọng khi nhiều request chạy đồng thời.

## Tạo filter từ danh tính đã xác thực

Tenant filter là một ranh giới bảo mật. Nếu ứng dụng dùng metadata `tenant_id` để phân vùng dữ liệu, filter phải được tạo từ thông tin định danh đáng tin cậy.

Luồng đúng:

1. Spring Security xác thực người gọi.
2. Ứng dụng lấy tenant và quyền từ principal hoặc dịch vụ phân quyền.
3. Factory tạo biểu thức filter theo cú pháp mà vector store hỗ trợ.
4. Request truyền biểu thức vào advisor.
5. Vector store áp dụng filter ngay trong truy vấn.
6. Chỉ những Document được phép mới được đưa vào prompt.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Spring Security xác thực]
    B --> C[Principal và tenant đã xác minh]
    C --> D[TenantFilterFactory]
    D --> E[Filter theo tenant]
    A --> F[ChatClient prompt]
    E --> G[Advisor params của request]
    F --> G
    G --> H[QuestionAnswerAdvisor]
    H --> I[(VectorStore áp dụng filter)]
    I --> J[Document được phép]
    J --> K[Prompt gửi ChatModel]
~~~

Không lấy tenant ID từ nội dung câu hỏi, metadata do client tùy ý gửi hoặc giá trị do mô hình tự sinh. Những dữ liệu đó có thể bị giả mạo. Nếu người dùng có quyền truy cập nhiều tenant, ứng dụng cần kiểm tra tenant được chọn nằm trong tập quyền của principal trước khi tạo filter.

Một factory nên chịu trách nhiệm chuyển giá trị định danh sang biểu thức an toàn. Ví dụ, interface có thể được thiết kế như sau:

~~~java
public interface TenantFilterFactory {
    String forTenant(String verifiedTenantId);
}
~~~

Phần triển khai cần tuân thủ grammar của vector store, xử lý ký tự đặc biệt và kiểm tra tenant ID. Nếu backend cung cấp API xây dựng filter expression có kiểu thay vì nhận chuỗi, ưu tiên dùng API đó. Không giả định cú pháp filter của một vector store có thể dùng nguyên vẹn với backend khác.

Không nên truy xuất toàn bộ dữ liệu rồi lọc theo tenant trong Java sau khi nhận kết quả. Lúc đó dữ liệu ngoài phạm vi có thể đã đi qua ứng dụng, log, cache hoặc prompt. Filter cần được thực thi tại vector store hoặc một lớp dữ liệu bảo đảm cùng ranh giới quyền trước khi nội dung được trả về.

## Cô lập lịch sử hội thoại theo Conversation ID

Bộ nhớ hội thoại cũng là trạng thái cần được phân vùng. Nếu mọi request cùng dùng một conversation ID mặc định, lịch sử của người dùng khác có thể bị trộn vào prompt.

Khi tích hợp `MessageChatMemoryAdvisor`, ứng dụng có thể truyền conversation ID riêng cho mỗi lần gọi. Ví dụ sau minh họa cách kết hợp tham số bộ nhớ với tenant filter:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                ragAdvisor)
        .build();

public String answer(
        String question,
        AuthenticatedUser user,
        String requestedConversationId) {

    String conversationId =
            conversationAccess.requireOwnedConversation(
                    user.subjectId(),
                    user.tenantId(),
                    requestedConversationId);

    String tenantFilter =
            tenantFilterFactory.forTenant(user.tenantId());

    return chatClient.prompt()
            .user(question)
            .advisors(advisorSpec -> advisorSpec
                    .param(ChatMemory.CONVERSATION_ID, conversationId)
                    .param(QuestionAnswerAdvisor.FILTER_EXPRESSION, tenantFilter))
            .call()
            .content();
}
~~~

`AuthenticatedUser`, `conversationAccess` và `tenantFilterFactory` là thành phần thuộc ứng dụng. `requireOwnedConversation` cần xác minh conversation ID thuộc đúng người dùng và tenant trước khi đọc hoặc ghi memory. Conversation ID do client gửi lên chỉ là một định danh cần kiểm tra, không phải bằng chứng quyền sở hữu.

Tên constant và API của memory advisor có thể thay đổi theo phiên bản Spring AI. Đối chiếu phiên bản đang dùng để xác nhận `ChatMemory.CONVERSATION_ID` và cơ chế truyền advisor params. Nếu một triển khai memory dùng khóa khác, hãy dùng đúng khóa mà advisor đó yêu cầu.

Tenant filter và conversation ID giải quyết hai phạm vi khác nhau. Tenant filter giới hạn tài liệu có thể truy xuất; conversation ID giới hạn lịch sử trao đổi được nạp. Cần kiểm tra cả hai. Một người có thể thuộc cùng tenant nhưng không có quyền đọc cuộc hội thoại riêng của đồng nghiệp.

## Tránh mutable shared state trong bean singleton

Các bean Spring thường có scope singleton. Điều này phù hợp với client và cấu hình dùng chung, nhưng không phù hợp để lưu dữ liệu tạm của từng người dùng trong field có thể thay đổi.

Ví dụ thiết kế nguy hiểm:

~~~java
public class RagService {

    private String currentTenantId;
    private String currentConversationId;

    public String answer(String question, User user) {
        currentTenantId = user.tenantId();
        currentConversationId = user.conversationId();

        // Một request khác có thể ghi đè hai field trước khi
        // request hiện tại hoàn tất truy xuất.
        return invokeRag(question);
    }
}
~~~

Hai request đồng thời có thể xen kẽ như sau:

~~~text
Request A: currentTenantId = tenant-A
Request B: currentTenantId = tenant-B
Request A: truy xuất với tenant-B
~~~

Kết quả có thể là truy xuất sai tenant hoặc sử dụng nhầm memory. Không dùng field singleton, biến static hoặc một `Map` dùng chung không có cơ chế đồng bộ và phân vùng rõ ràng để lưu cấu hình request.

Thiết kế an toàn hơn là giữ dữ liệu request trong biến cục bộ và truyền qua lời gọi:

~~~java
public String answer(String question, AuthenticatedUser user) {
    String filter = tenantFilterFactory.forTenant(user.tenantId());
    String conversationId = conversationAccess.currentIdFor(user);

    return chatClient.prompt()
            .user(question)
            .advisors(spec -> spec
                    .param(ChatMemory.CONVERSATION_ID, conversationId)
                    .param(QuestionAnswerAdvisor.FILTER_EXPRESSION, filter))
            .call()
            .content();
}
~~~

Mỗi lần gọi tạo một bộ tham số riêng. `ChatClient` và các advisor cấu hình mặc định có thể được tái sử dụng, còn giá trị phụ thuộc người dùng được truyền qua request context. Không sửa cấu hình nội bộ của advisor singleton để phản ánh request đang chạy.

## Những cấu hình nào nên truyền động?

Không phải mọi tham số đều cần thay đổi theo người dùng. Hãy chỉ truyền những giá trị thực sự phụ thuộc request và có quy tắc kiểm soát rõ ràng.

| Tham số | Có thể truyền theo request? | Lưu ý |
|---|---|---|
| Tenant filter | Có | Bắt buộc tạo từ principal đã xác thực |
| Conversation ID | Có | Kiểm tra quyền sở hữu trước khi dùng |
| Ngôn ngữ phản hồi | Có | Kiểm tra danh sách ngôn ngữ được hỗ trợ |
| Top K | Có nếu retriever/advisor hỗ trợ | Giới hạn min/max ở server để kiểm soát chi phí |
| Similarity threshold | Có nếu retriever/advisor hỗ trợ | Không để client tùy ý hạ ngưỡng nhằm mở rộng dữ liệu |
| Vector store endpoint | Thường không | Quản lý theo cấu hình tin cậy của ứng dụng |
| API key của model | Không | Quản lý bằng secret store, không nhận từ request |
| Quyền truy cập tài liệu | Không được tin từ client | Tính từ authorization phía server |

Nếu cần top K hoặc threshold thay đổi theo request nhưng advisor hiện tại không hỗ trợ tham số đó, có thể xây dựng service truy xuất riêng nhận một đối tượng request bất biến, hoặc một advisor tùy chỉnh đọc tham số đã được xác thực. Đối tượng cấu hình nên được tạo mới cho từng request và chỉ chứa các giá trị đã được kiểm tra.

Ví dụ một request context nội bộ:

~~~java
public record RagRequestContext(
        String tenantId,
        String conversationId,
        String responseLanguage,
        int topK,
        double similarityThreshold) {
}
~~~

Tạo context sau khi xác thực và áp dụng giới hạn:

~~~java
RagRequestContext context = new RagRequestContext(
        authenticatedUser.tenantId(),
        authorizedConversationId,
        requestedLanguage,
        Math.clamp(requestedTopK, 1, 10),
        Math.clamp(requestedThreshold, 0.60, 0.90)
);
~~~

`Math.clamp` có trong các phiên bản Java mới hơn; với Java cũ hơn, dùng hàm giới hạn tương đương. Các ngưỡng ở ví dụ chỉ để minh họa. Chính sách thực tế cần được xác định từ đánh giá retrieval, quyền truy cập và ngân sách chi phí. Không cho request thay đổi endpoint, credential hoặc phạm vi quyền.

## Truyền context cho advisor tùy chỉnh

Khi một xử lý RAG cần nhiều tham số không được advisor có sẵn hỗ trợ, có thể xây dựng advisor hoặc retriever tùy chỉnh. Các giá trị được truyền qua advisor context của request thay vì lưu trong field của singleton.

Mẫu ý tưởng:

~~~java
chatClient.prompt()
        .user(question)
        .advisors(spec -> spec
                .param("rag.request.context", requestContext))
        .call()
        .content();
~~~

Advisor tùy chỉnh đọc tham số từ context mà Spring AI cung cấp cho request. Tên API đọc context và cách triển khai interface phụ thuộc phiên bản Spring AI; cần kiểm tra contract tương ứng trước khi viết adapter. Advisor chỉ nên đọc context và tạo truy vấn cho request hiện tại, không ghi context đó vào trạng thái dùng chung.

Có thể dùng cách này cho các nhu cầu như chọn retriever theo loại tài liệu, giới hạn số chunk, áp dụng policy lọc bổ sung hoặc gắn trace metadata. Tuy nhiên, context phải là dữ liệu đã được ứng dụng xác minh. Không cho phép prompt hoặc tài liệu truy xuất thay đổi quyền, endpoint hay cấu hình bảo mật.

## Quan sát request mà không làm lộ dữ liệu

Truyền cấu hình theo request giúp trace có thể ghi nhận vì sao một truy vấn được thực hiện trong phạm vi nào. Có thể ghi các thuộc tính vận hành như:

- Request ID hoặc trace ID.
- Mã tenant nội bộ đã được bảo vệ hoặc phân loại phù hợp.
- Index/collection logic được truy vấn.
- Số chunk được trả về và số chunk sau lọc.
- Thời gian truy xuất, thời gian embedding và thời gian gọi model.
- Trạng thái kết quả: có tài liệu, không có kết quả hay dependency unavailable.
- Model và phiên bản cấu hình được dùng.

Không ghi API key, token, toàn bộ conversation history, prompt chứa dữ liệu cá nhân hoặc nội dung tài liệu nhạy cảm vào log mặc định. Tránh dùng tenant ID, conversation ID hoặc câu hỏi làm nhãn metric có cardinality cao. Nếu cần liên kết log với người dùng để điều tra, dùng định danh nội bộ có kiểm soát và chính sách lưu giữ phù hợp.

## Kiểm thử tính cô lập giữa các request

Một kiểm thử quan trọng là xác minh hai request đồng thời không dùng nhầm filter hoặc conversation ID. Có thể dùng mock retriever hoặc vector store ghi nhận filter nhận được cho mỗi request.

Ví dụ kịch bản:

| Request | Principal | Conversation | Filter mong đợi |
|---|---|---|---|
| A | user-A, tenant-A | conversation-A | tenant-A |
| B | user-B, tenant-B | conversation-B | tenant-B |
| C | user-C, tenant-A | conversation-C | tenant-A |

Cho các request chạy đồng thời và xác minh:

- Request A chỉ truy xuất tài liệu tenant-A.
- Request B chỉ truy xuất tài liệu tenant-B.
- Request C có thể cùng tenant với A nhưng memory vẫn dùng conversation-C.
- Không request nào đọc được lịch sử hội thoại của request khác.
- Khi conversation ID không thuộc principal, ứng dụng từ chối trước khi gọi advisor.
- Khi tenant không có quyền, truy vấn không được thực hiện với filter rộng hơn.

Cũng cần kiểm thử lỗi: filter factory thất bại, conversation không hợp lệ, vector store timeout hoặc tham số vượt giới hạn. Không được fallback sang truy xuất không filter khi khâu tạo filter lỗi. Đối với request yêu cầu bằng chứng nội bộ, nên fail closed nếu không thể xác định phạm vi quyền.

## Những lỗi thiết kế thường gặp

**Lưu tenant ID hiện tại trong field của singleton.** Request đồng thời có thể ghi đè giá trị. Hãy giữ dữ liệu trong biến cục bộ và truyền qua advisor params.

**Thay SearchRequest của advisor dùng chung trước mỗi lần gọi.** Một request có thể nhìn thấy cấu hình của request khác. Dùng tham số được advisor hỗ trợ hoặc tạo request context/retriever riêng.

**Tin tenant ID từ request body.** Người dùng có thể sửa tenant để truy xuất dữ liệu ngoài phạm vi. Lấy tenant từ principal đã xác thực và kiểm tra quyền.

**Dùng chung conversation ID cho mọi người.** Lịch sử hội thoại có thể trộn giữa các người dùng. Tạo ID theo cuộc hội thoại và kiểm tra quyền sở hữu.

**Cho phép client thay API key hoặc endpoint.** Request có thể khiến dữ liệu được gửi đến dịch vụ không được phê duyệt. Credential và endpoint phải đến từ cấu hình tin cậy phía server.

**Lọc tenant sau khi truy xuất.** Dữ liệu không được phép có thể đã vào ứng dụng hoặc prompt. Áp dụng filter tại vector store hoặc lớp dữ liệu có bảo đảm quyền tương đương.

**Dùng ThreadLocal để giữ trạng thái request mà không quản lý vòng đời.** Thread pool tái sử dụng thread; dữ liệu có thể còn lại nếu không được xóa đúng cách và không tự truyền qua mọi cơ chế async/reactive. Ưu tiên truyền tham số tường minh hoặc context được framework hỗ trợ.

## Ghi nhớ

Cấu hình ổn định như ChatModel, VectorStore và advisor mặc định có thể dùng chung trong ứng dụng. Giá trị phụ thuộc người dùng như tenant filter và conversation ID phải được tạo từ danh tính đã xác thực, kiểm tra quyền rồi truyền vào từng lần gọi qua advisor params hoặc request context. Giữ trạng thái request trong biến cục bộ hoặc đối tượng bất biến, không sửa field của bean singleton. Filter phải được áp dụng trước khi tài liệu vào prompt, memory phải được phân vùng theo cuộc hội thoại, và các kiểm thử đồng thời cần chứng minh request không thể đọc dữ liệu hoặc lịch sử của người dùng khác.
