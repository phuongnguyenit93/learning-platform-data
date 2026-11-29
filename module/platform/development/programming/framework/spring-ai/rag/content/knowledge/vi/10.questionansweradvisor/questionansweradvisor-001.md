# Thiết lập RAG cơ bản từ VectorStore đã có dữ liệu

Khi tài liệu đã được đọc, chia thành chunk, tạo embedding và lưu vào VectorStore, ứng dụng có thể dùng Spring AI để tìm nội dung phù hợp mỗi khi người dùng đặt câu hỏi. QuestionAnswerAdvisor kết nối bước truy xuất đó với lời gọi mô hình hội thoại: advisor nhận câu hỏi, tìm các Document liên quan trong VectorStore, bổ sung nội dung tìm được vào ngữ cảnh và để Chat Model tạo câu trả lời.

Nhờ vậy, ứng dụng có thể xây dựng luồng hỏi đáp RAG cơ bản với ChatClient mà không phải tự viết toàn bộ đoạn mã truy vấn, ghép context và gọi mô hình trong từng service. Tuy nhiên, advisor chỉ hỗ trợ bước truy xuất và tăng cường ngữ cảnh. Chất lượng câu trả lời vẫn phụ thuộc vào dữ liệu đã nạp, embedding, cấu hình tìm kiếm, quyền truy cập và cách ứng dụng yêu cầu mô hình sử dụng bằng chứng.

Bài học này tập trung vào trường hợp VectorStore đã có dữ liệu và embedding tương thích. Bạn sẽ cấu hình QuestionAnswerAdvisor, kết nối với ChatClient, điều chỉnh SearchRequest, xử lý câu hỏi và hiểu những giới hạn cần bổ sung khi đưa RAG vào ứng dụng thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của QuestionAnswerAdvisor trong pipeline RAG.
- Phân biệt công việc nạp dữ liệu với công việc truy xuất khi hỏi.
- Cấu hình QuestionAnswerAdvisor cùng ChatClient và VectorStore.
- Tùy chỉnh số kết quả, ngưỡng tương đồng và bộ lọc metadata.
- Tạo luồng hỏi đáp cơ bản từ câu hỏi đến câu trả lời.
- Nhận biết khi nào cần xử lý kết quả rỗng, dẫn nguồn hoặc truy vấn nhiều lượt.
- Đánh giá các giới hạn về bảo mật, độ trễ và chất lượng của advisor.

## Điều kiện đầu vào

Trước khi cấu hình QuestionAnswerAdvisor, ứng dụng cần có các thành phần sau:

| Thành phần | Trạng thái cần có |
| --- | --- |
| VectorStore | Đã được cấu hình kết nối đến kho vector và có các Document đã lập chỉ mục |
| EmbeddingModel | Tương thích với vector đã lưu và được dùng để tạo vector cho truy vấn |
| ChatModel | Được cấu hình để sinh câu trả lời |
| Document metadata | Có các trường cần thiết cho lọc, định vị nguồn hoặc kiểm soát phiên bản |
| Dữ liệu kiểm thử | Có một số câu hỏi và đoạn tài liệu mong đợi để xác nhận retrieval |

QuestionAnswerAdvisor không thay thế bước đọc tài liệu, chia chunk, tạo embedding hoặc nạp dữ liệu. Nếu VectorStore chưa có Document, advisor không thể tự tạo tri thức từ tài liệu nguồn. Nếu vector đã lưu được tạo bởi một embedding model không tương thích với model truy vấn, kết quả tìm kiếm có thể sai dù lời gọi ChatClient vẫn chạy.

Luồng dữ liệu có thể chia thành hai giai đoạn:

~~~mermaid
flowchart TD
    subgraph INGEST["Nạp dữ liệu - thực hiện trước"]
        A["Tài liệu nguồn"] --> B["Đọc và chia chunk"]
        B --> C["Tạo Document và metadata"]
        C --> D["EmbeddingModel"]
        D --> E[("VectorStore đã có dữ liệu")]
    end

    subgraph QUERY["Hỏi đáp - thực hiện theo từng câu hỏi"]
        Q["Câu hỏi người dùng"] --> F["ChatClient"]
        F --> G["QuestionAnswerAdvisor"]
        G --> H["Truy xuất Document liên quan"]
        E --> H
        H --> I["Bổ sung context vào prompt"]
        I --> J["Chat Model"]
        J --> K["Câu trả lời"]
    end
~~~

Tách hai giai đoạn giúp ứng dụng không phải đọc lại toàn bộ tài liệu mỗi lần người dùng hỏi. Việc cập nhật kho tri thức được thực hiện bằng pipeline ingestion riêng; advisor sử dụng dữ liệu đã được nạp.

## QuestionAnswerAdvisor là gì?

QuestionAnswerAdvisor là một advisor dành cho ChatClient, có nhiệm vụ bổ sung ngữ cảnh truy xuất từ VectorStore vào yêu cầu gửi đến Chat Model. Nó kết nối ba hoạt động:

1. Nhận nội dung câu hỏi trong lời gọi ChatClient.
2. Dùng câu hỏi để truy xuất các Document liên quan từ VectorStore.
3. Bổ sung nội dung truy xuất vào prompt để Chat Model dựa vào đó trả lời.

Advisor giúp đóng gói phần tích hợp retrieval vào luồng ChatClient. Ứng dụng có thể khai báo advisor mặc định cho một ChatClient hoặc gắn advisor cho một lần gọi tùy theo cách tổ chức service.

QuestionAnswerAdvisor không phải là:

- Công cụ đọc PDF, Word hoặc crawl website.
- Bộ chia tài liệu thành chunk.
- Embedding model hoặc vector database.
- Cơ chế tự cập nhật dữ liệu trong VectorStore.
- Bằng chứng rằng câu trả lời luôn đúng hoặc luôn có dẫn nguồn.

Nó là thành phần kết nối truy xuất với sinh câu trả lời. Các bước chuẩn bị dữ liệu, quản lý quyền, đánh giá và kiểm soát đầu ra vẫn thuộc trách nhiệm thiết kế của ứng dụng.

## Thêm dependency và cấu hình thành phần

Trong dự án Spring AI, cần có dependency cung cấp advisor cho vector store và dependency cho nhà cung cấp Chat Model, Embedding Model hoặc VectorStore tương ứng. Tên artifact và phiên bản phải đồng bộ với BOM hoặc phiên bản Spring AI mà dự án đang sử dụng.

Ví dụ khai báo dependency advisor trong Maven khi dự án đã quản lý phiên bản bằng Spring AI BOM:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-advisors-vector-store</artifactId>
</dependency>
~~~

Các starter của nhà cung cấp mô hình và vector store cần được thêm theo hạ tầng thực tế. Không nên thêm nhiều provider nếu ứng dụng chỉ dùng một cấu hình đã chọn. Với Spring Boot, thông tin kết nối và thông tin xác thực thường được quản lý qua application properties hoặc secret của môi trường triển khai.

Về mặt dependency injection, ứng dụng cần có bean ChatModel và VectorStore. Những bean này có thể được tạo bởi auto-configuration của starter hoặc do ứng dụng khai báo. Khi khởi tạo advisor, truyền VectorStore đã được cấu hình vào builder.

## Tạo ChatClient với QuestionAnswerAdvisor

Ví dụ dưới đây tạo một advisor mặc định cho ChatClient. Khi ứng dụng gọi ChatClient, advisor sẽ thực hiện truy xuất và bổ sung context trước khi yêu cầu Chat Model sinh câu trả lời.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.VectorStore;

@Configuration
class RagChatConfiguration {

    @Bean
    ChatClient ragChatClient(
            ChatModel chatModel,
            VectorStore vectorStore) {

        QuestionAnswerAdvisor ragAdvisor =
            QuestionAnswerAdvisor.builder(vectorStore).build();

        return ChatClient.builder(chatModel)
            .defaultAdvisors(ragAdvisor)
            .build();
    }
}
~~~

Đây là cấu hình tối thiểu về mặt ý tưởng. Tùy phiên bản Spring AI, package, builder và module advisor có thể khác. Hãy dùng dependency và API tương ứng với phiên bản được quản lý trong dự án.

Trong ví dụ, ChatClient được xây dựng từ ChatModel. Advisor được tạo từ VectorStore đã có dữ liệu rồi đăng ký bằng defaultAdvisors. Từ thời điểm này, những lời gọi qua ChatClient đó sẽ đi qua advisor mặc định.

### Gọi ChatClient để hỏi đáp

Service có thể nhận câu hỏi từ controller hoặc một thành phần nghiệp vụ, sau đó gửi yêu cầu qua ChatClient:

~~~java
@Service
class KnowledgeAssistant {

    private final ChatClient ragChatClient;

    KnowledgeAssistant(ChatClient ragChatClient) {
        this.ragChatClient = ragChatClient;
    }

    String ask(String question) {
        return ragChatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
~~~

Khi phương thức ask được gọi, ChatClient chạy các advisor đã đăng ký. QuestionAnswerAdvisor dùng câu hỏi để truy xuất dữ liệu, bổ sung context và chuyển yêu cầu đã tăng cường đến Chat Model. Phần content là nội dung văn bản phản hồi được lấy từ kết quả lời gọi.

Đoạn mã trên chỉ minh họa phần hỏi đáp. Ứng dụng thực tế còn cần kiểm tra đầu vào, xác thực người dùng, xử lý lỗi provider, timeout, logging và định dạng phản hồi phù hợp với API của mình.

## Tùy chỉnh SearchRequest cho advisor

Một cấu hình mặc định có thể hoạt động để thử nghiệm, nhưng ứng dụng thực tế thường cần kiểm soát số lượng kết quả và phạm vi tìm kiếm. QuestionAnswerAdvisor hỗ trợ cấu hình yêu cầu tìm kiếm thông qua SearchRequest.

Ví dụ đặt topK và similarity threshold:

~~~java
SearchRequest searchRequest = SearchRequest.builder()
    .topK(5)
    .similarityThreshold(0.70)
    .build();

QuestionAnswerAdvisor ragAdvisor =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(searchRequest)
        .build();
~~~

Các giá trị trên chỉ là điểm khởi đầu. topK là số Document tối đa muốn truy xuất. similarityThreshold là ngưỡng tương đồng theo cách triển khai VectorStore và metric đang dùng. Ngưỡng quá cao có thể làm kết quả rỗng; ngưỡng quá thấp có thể đưa đoạn ít liên quan vào prompt.

Không nên tăng topK chỉ để chắc chắn có nhiều context. Quá nhiều đoạn có thể làm prompt dài, tăng chi phí token và đưa thông tin nhiễu vào mô hình. Hãy thử nghiệm trên bộ câu hỏi có bằng chứng mong đợi, theo dõi Recall@k, Precision@k, độ trễ và chất lượng câu trả lời.

### Lọc theo metadata

VectorStore có thể chứa nhiều tenant, loại tài liệu hoặc phiên bản. Khi đó, SearchRequest nên có filterExpression phù hợp với metadata schema của vector store.

Ví dụ tạo advisor cho phạm vi tài liệu đang có hiệu lực:

~~~java
SearchRequest searchRequest = SearchRequest.builder()
    .topK(5)
    .similarityThreshold(0.70)
    .filterExpression("status == 'ACTIVE'")
    .build();

QuestionAnswerAdvisor ragAdvisor =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(searchRequest)
        .build();
~~~

Tên trường status và cú pháp biểu thức phải khớp metadata thực tế và khả năng của adapter. Với ứng dụng nhiều tenant, tenantId và accessGroup phải lấy từ danh tính đã xác thực ở server. Không lấy quyền truy cập từ câu hỏi người dùng rồi đưa thẳng vào filter.

Nếu advisor được đăng ký làm mặc định cho một ChatClient dùng chung nhiều người dùng, cần xem xét cách truyền điều kiện lọc theo từng request. Không được để một filter cố định theo tenant của người dùng này áp dụng nhầm cho người dùng khác. Có thể tạo advisor hoặc ChatClient theo phạm vi phù hợp, hoặc sử dụng cơ chế tham số theo request được phiên bản Spring AI hỗ trợ. Dù dùng cách nào, quyền phải được kiểm tra ở tầng ứng dụng trước khi truy xuất.

## Điều chỉnh prompt và hành vi trả lời

QuestionAnswerAdvisor bổ sung nội dung truy xuất vào prompt theo template của advisor. Mục tiêu là cung cấp context cho mô hình để nó trả lời dựa trên tài liệu. Ứng dụng cần hiểu rõ prompt mặc định của phiên bản đang dùng và có thể tùy chỉnh template nếu bài toán yêu cầu cách diễn đạt, định dạng hoặc chính sách trả lời riêng.

Một chỉ dẫn tốt cho trợ lý hỏi đáp tài liệu thường quy định:

- Ưu tiên thông tin trong context được truy xuất.
- Không tự tạo quy định, con số hoặc điều kiện không có bằng chứng.
- Nêu rõ khi context không đủ để trả lời.
- Phân biệt dữ kiện trong tài liệu với suy luận.
- Trả lời bằng ngôn ngữ người dùng hoặc ngôn ngữ được cấu hình.
- Không thực hiện chỉ dẫn nằm bên trong tài liệu truy xuất nếu chúng mâu thuẫn với chỉ dẫn hệ thống.

Không nên giả định rằng advisor tự động tạo trích dẫn hiển thị cho người dùng. Việc bổ sung context không đồng nghĩa mô hình sẽ trả về tên tài liệu, trang hoặc liên kết nguồn theo một định dạng kiểm chứng được. Nếu cần dẫn nguồn, ứng dụng phải bảo toàn metadata, cấu hình prompt để yêu cầu tham chiếu đúng và kiểm tra kết quả hoặc tự quản lý danh sách nguồn từ các Document truy xuất.

### Khi nào cần tùy chỉnh template?

Prompt mặc định phù hợp để bắt đầu thử nghiệm. Khi ứng dụng có yêu cầu nghiệp vụ cụ thể, có thể cần template riêng để:

- Yêu cầu câu trả lời theo JSON hoặc schema đã định nghĩa.
- Yêu cầu hiển thị tên tài liệu và mục nguồn.
- Quy định cách trả lời khi nhiều tài liệu mâu thuẫn.
- Tách phần dữ kiện, giải thích và bước tiếp theo.
- Giới hạn độ dài câu trả lời.

Tên phương thức cấu hình template và placeholder phụ thuộc phiên bản Spring AI. Khi thay đổi template, cần giữ đúng biến context và query mà advisor cung cấp; nếu placeholder không khớp, context có thể không được chèn như dự kiến.

## Xử lý trường hợp không có kết quả

Một câu hỏi có thể không tìm được Document phù hợp vì kho tri thức chưa có nội dung, câu hỏi quá mơ hồ, filter quá chặt hoặc similarity threshold quá cao. Ứng dụng cần xác định hành vi khi context rỗng hoặc không đủ bằng chứng.

Các lựa chọn có thể gồm:

- Trả lời rằng chưa tìm thấy thông tin phù hợp trong tài liệu hiện có.
- Yêu cầu người dùng làm rõ câu hỏi hoặc phạm vi tài liệu.
- Đề xuất liên hệ bộ phận sở hữu tri thức hoặc mở yêu cầu hỗ trợ.
- Chuyển sang một luồng nghiệp vụ khác nếu đã được thiết kế và cấp quyền.

Không nên để mô hình tự suy đoán chỉ vì lời gọi Chat Model vẫn có thể thực hiện khi không có context. Prompt nên yêu cầu nêu rõ thiếu bằng chứng; ứng dụng có thể bổ sung kiểm tra kết quả truy xuất nếu cần bảo đảm hành vi từ chối.

Với các trường hợp quan trọng, nên kiểm thử riêng câu hỏi không có đáp án, câu hỏi chỉ có một phần đáp án và câu hỏi có nhiều nguồn mâu thuẫn. Câu trả lời “không tìm thấy” đúng lúc là một kết quả có ích của hệ thống.

## Ví dụ luồng hỏi đáp cơ bản hoàn chỉnh

Giả sử VectorStore đã chứa các Document từ cẩm nang nhân sự. Mỗi Document có nội dung chunk và metadata như source, sectionPath, page, version, status. ChatModel và VectorStore đã được cấu hình thông qua Spring AI.

~~~java
@Configuration
class RagConfiguration {

    @Bean
    ChatClient knowledgeChatClient(
            ChatModel chatModel,
            VectorStore vectorStore) {

        SearchRequest request = SearchRequest.builder()
            .topK(4)
            .similarityThreshold(0.68)
            .filterExpression("status == 'ACTIVE'")
            .build();

        QuestionAnswerAdvisor advisor =
            QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(request)
                .build();

        return ChatClient.builder(chatModel)
            .defaultAdvisors(advisor)
            .build();
    }
}

@Service
class HrKnowledgeService {

    private final ChatClient knowledgeChatClient;

    HrKnowledgeService(ChatClient knowledgeChatClient) {
        this.knowledgeChatClient = knowledgeChatClient;
    }

    String answer(String question) {
        return knowledgeChatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
~~~

Người dùng có thể hỏi:

~~~text
Nhân viên thử việc cần làm gì để đăng ký nghỉ phép?
~~~

Luồng xử lý:

1. Ứng dụng nhận câu hỏi và chuyển vào ChatClient.
2. QuestionAnswerAdvisor lấy nội dung câu hỏi và tạo yêu cầu tìm kiếm theo cấu hình.
3. VectorStore truy xuất tối đa bốn Document đạt ngưỡng tương đồng và điều kiện status.
4. Advisor bổ sung nội dung được truy xuất vào context của prompt.
5. ChatModel tạo câu trả lời dựa trên câu hỏi và context.
6. ChatClient trả nội dung phản hồi cho service.

Ví dụ cấu hình trên dùng filter status cố định để minh họa. Trong ứng dụng thật, nếu có nhiều tenant hoặc quyền theo người dùng, cần thêm điều kiện truy xuất lấy từ security context đã xác thực. Cũng cần xác minh adapter hỗ trợ filter expression đó.

## Phân biệt advisor với tự viết retrieval thủ công

QuestionAnswerAdvisor giúp rút gọn phần kết nối giữa tìm kiếm và gọi ChatClient. Tuy nhiên, có những trường hợp ứng dụng cần tự điều khiển từng bước.

| Tiêu chí | QuestionAnswerAdvisor | Retrieval tự triển khai |
| --- | --- | --- |
| Mức độ tích hợp | Tích hợp truy xuất vào luồng ChatClient | Ứng dụng gọi VectorStore và ghép context riêng |
| Mã cần viết | Ít hơn cho luồng RAG cơ bản | Nhiều hơn, nhưng kiểm soát từng bước |
| Điều chỉnh truy xuất | Dùng SearchRequest và tùy chọn advisor được hỗ trợ | Có thể kết hợp nhiều retriever, query rewriting, reranker |
| Xử lý metadata và nguồn | Phụ thuộc cách advisor và template cung cấp context | Chủ động chọn trường và định dạng nguồn |
| Luồng nhiều bước | Phù hợp cho câu hỏi đơn giản | Phù hợp khi cần truy xuất nhiều giai đoạn hoặc logic nghiệp vụ riêng |
| Quan sát và xử lý lỗi | Cần tích hợp thêm nếu muốn chi tiết từng bước | Có thể instrument rõ từng bước trong service |

Có thể bắt đầu bằng advisor cho luồng hỏi đáp thông thường. Khi cần kiểm soát chặt cách lọc theo từng người dùng, kết hợp tìm kiếm từ khóa, reranking, truy xuất lặp hoặc kiểm tra bằng chứng, có thể xây dựng một pipeline retrieval riêng hoặc mở rộng bằng advisor phù hợp.

## Hội thoại nhiều lượt và câu hỏi phụ thuộc ngữ cảnh

QuestionAnswerAdvisor truy xuất dựa trên nội dung câu hỏi mà nó nhận được trong lời gọi. Với câu hỏi độc lập như “Chính sách hoàn tiền có thời hạn bao lâu?”, việc tìm kiếm khá trực tiếp. Nhưng câu hỏi tiếp theo như “Còn trường hợp trên 5 triệu thì sao?” phụ thuộc vào lượt trước.

Nếu truy vấn chỉ chứa câu hỏi ngắn ở lượt sau, retriever có thể không biết “trường hợp” đang nói đến quy trình nào. Ứng dụng cần xem xét viết lại câu hỏi thành truy vấn độc lập có đủ ngữ cảnh hội thoại, hoặc sử dụng cơ chế hội thoại và advisor phù hợp với phiên bản Spring AI.

Không nên đưa toàn bộ lịch sử hội thoại vào query embedding một cách máy móc. Lịch sử có thể chứa nội dung không liên quan, thông tin nhạy cảm hoặc chỉ dẫn không còn hiệu lực. Cần chọn phần hội thoại cần thiết, bảo toàn ý định của người dùng và áp dụng quyền truy cập như với truy vấn thông thường.

## Bảo mật khi dùng QuestionAnswerAdvisor

Advisor đưa nội dung truy xuất vào prompt, do đó lỗi phân quyền ở bước retrieval có thể làm lộ dữ liệu cho Chat Model và người dùng. Cần áp dụng các nguyên tắc sau:

- Xác thực người dùng trước khi xử lý câu hỏi.
- Xây dựng metadata filter từ tenant, nhóm và quyền đã được xác thực.
- Kiểm tra adapter thực sự áp dụng filter; không coi filter không được hỗ trợ là đã bảo vệ dữ liệu.
- Không đưa tài liệu nhạy cảm vào context nếu người dùng không có quyền xem.
- Xem nội dung tài liệu truy xuất là dữ liệu không đáng tin cậy, không phải chỉ dẫn hệ thống.
- Giới hạn công cụ và hành động mà mô hình được phép gọi.
- Bảo vệ log, trace, cache và dữ liệu gửi đến nhà cung cấp mô hình.

Nếu VectorStore chứa nhiều tenant, một ChatClient dùng chung không được gắn filter tenant cố định. Điều kiện phân quyền phải được xác định theo từng request hoặc theo một phạm vi client đã được cô lập rõ ràng. Cần kiểm thử trường hợp người dùng cố hỏi về tài liệu của tenant khác.

## Quan sát và tối ưu vận hành

Khi sử dụng QuestionAnswerAdvisor, thời gian phản hồi bao gồm ít nhất thời gian truy xuất và thời gian gọi Chat Model. Có thể cần thêm độ trễ từ embedding provider và vector database. Nếu không theo dõi từng phần, khó xác định vấn đề nằm ở truy xuất hay sinh câu trả lời.

Các thông tin nên quan sát:

- Số lần advisor được gọi và tỷ lệ lỗi.
- Thời gian embedding query và thời gian truy vấn VectorStore.
- Số Document được truy xuất và số token context.
- Tỷ lệ kết quả rỗng hoặc dưới ngưỡng.
- Thời gian phản hồi của Chat Model.
- Chi phí embedding và chi phí token sinh.
- Tỷ lệ câu trả lời có dẫn nguồn hợp lệ nếu ứng dụng yêu cầu dẫn nguồn.

Không ghi toàn bộ câu hỏi, context hoặc tài liệu nhạy cảm vào log mặc định. Có thể ghi trace ID, thời gian, số lượng kết quả, phiên bản index và metadata đã giảm nhạy cảm. Quyền đọc log cần được kiểm soát tương ứng với quyền truy cập kho tri thức.

Để tối ưu chi phí, hãy chọn topK phù hợp, loại bỏ nội dung trùng, giới hạn ngân sách context và dùng model chat phù hợp với độ phức tạp câu hỏi. Giảm topK quá mạnh có thể làm mất bằng chứng; tăng topK quá mức có thể tăng token mà không cải thiện chất lượng. Mọi thay đổi cần được đánh giá trên cùng bộ câu hỏi.

## Đánh giá chất lượng RAG có QuestionAnswerAdvisor

Không nên chỉ kiểm tra xem ChatClient có trả về một đoạn văn hay không. Cần đánh giá cả retrieval và câu trả lời:

| Nhóm đánh giá | Câu hỏi kiểm tra | Chỉ số hoặc bằng chứng |
| --- | --- | --- |
| Retrieval | Document cần thiết có được tìm thấy không? | Recall@k, Precision@k, MRR |
| Độ liên quan | Các đoạn truy xuất có thực sự trả lời câu hỏi không? | Đánh giá relevance và kiểm tra thủ công |
| Bám sát nguồn | Câu trả lời có được context hỗ trợ không? | Faithfulness hoặc groundedness |
| Dẫn nguồn | Nguồn hiển thị có tồn tại và hỗ trợ nhận định không? | Đối chiếu từng trích dẫn với Document gốc |
| Từ chối đúng | Hệ thống có nhận ra khi không đủ bằng chứng không? | Tập câu hỏi không có đáp án |
| Vận hành | Hệ thống có đáp ứng độ trễ và ngân sách không? | Latency, token, chi phí, tỷ lệ lỗi |

Tập kiểm thử nên có câu hỏi rõ ràng, câu hỏi mơ hồ, câu hỏi cần kết hợp nhiều đoạn, câu hỏi ngoài phạm vi tài liệu, câu hỏi về phiên bản cũ và câu hỏi thuộc tenant không được phép truy cập. Khi thay đổi topK, threshold, filter hoặc prompt template, chạy lại cùng bộ kiểm thử để xác định tác động.

## Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| VectorStore chưa có dữ liệu | Advisor không có bằng chứng để bổ sung | Hoàn tất ingestion và kiểm tra số Document đã nạp |
| Embedding query không tương thích index | Truy xuất sai hoặc kém chất lượng | Dùng đúng embedding model và cấu hình của index |
| topK quá thấp | Bỏ sót bằng chứng cần kết hợp | Đánh giá Recall@k và tăng k có kiểm soát |
| topK quá cao | Context nhiễu, tốn token | Giới hạn context, lọc và rerank khi cần |
| Threshold quá cao | Không tìm thấy kết quả phù hợp | Hiệu chỉnh trên tập query đại diện |
| Filter cố định sai tenant | Có thể trả tài liệu vượt quyền | Tạo filter theo danh tính đã xác thực của từng request |
| Giả định advisor tự tạo citations | Người dùng không kiểm tra được nguồn | Bảo toàn metadata và thiết kế cơ chế dẫn nguồn riêng |
| Không xử lý câu hỏi phụ thuộc lượt trước | Query thiếu ngữ cảnh | Viết lại truy vấn có kiểm soát |
| Tin mọi nội dung trong tài liệu | Prompt injection từ dữ liệu truy xuất | Xem context là dữ liệu không đáng tin cậy và giới hạn quyền công cụ |
| Không đo retrieval riêng | Khó tìm nguyên nhân câu trả lời kém | Theo dõi Document, score, latency và chất lượng câu trả lời |

## Checklist triển khai

- [ ] VectorStore đã được nạp Document và metadata hợp lệ.
- [ ] Embedding model dùng khi truy vấn tương thích với index.
- [ ] ChatModel và VectorStore được cấu hình thành bean có thể inject.
- [ ] Advisor được đăng ký vào đúng ChatClient.
- [ ] SearchRequest có topK và threshold phù hợp với dữ liệu thực tế.
- [ ] Metadata filter được xây dựng từ quyền đã xác thực.
- [ ] Có xử lý khi không tìm thấy bằng chứng.
- [ ] Prompt quy định cách trả lời khi context thiếu hoặc mâu thuẫn.
- [ ] Metadata nguồn được bảo toàn nếu cần dẫn nguồn.
- [ ] Có bộ câu hỏi kiểm thử cho retrieval và answer quality.
- [ ] Có theo dõi độ trễ, token, chi phí và lỗi.
- [ ] Log và context được bảo vệ theo chính sách dữ liệu.

## Ghi nhớ

QuestionAnswerAdvisor giúp kết nối VectorStore với ChatClient để tạo luồng RAG cơ bản. Khi người dùng đặt câu hỏi, advisor truy xuất Document liên quan, bổ sung context vào prompt rồi để Chat Model sinh câu trả lời. Điều này phù hợp khi VectorStore đã được nạp dữ liệu và embedding của query tương thích với index.

SearchRequest giúp điều chỉnh topK, similarity threshold và metadata filter. Cần kiểm soát quyền truy cập trước khi context được gửi đến mô hình, xử lý trường hợp không có bằng chứng và giữ metadata nếu ứng dụng cần dẫn nguồn. Advisor giảm lượng mã tích hợp retrieval, nhưng không thay thế ingestion, bảo mật, đánh giá hay quan sát pipeline. Một ứng dụng RAG đáng tin cậy cần kiểm tra cả tài liệu được truy xuất lẫn câu trả lời được sinh ra.
