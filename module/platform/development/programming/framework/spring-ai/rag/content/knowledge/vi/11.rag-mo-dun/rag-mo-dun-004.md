# Cấu hình VectorStoreDocumentRetriever cho pipeline tối thiểu

Sau khi tài liệu đã được đọc, chia thành chunk, tạo embedding và lưu vào VectorStore, ứng dụng cần một thành phần nhận câu hỏi và tìm những Document phù hợp. Trong kiến trúc RAG mô-đun của Spring AI, **VectorStoreDocumentRetriever** đảm nhiệm phần truy xuất này: nó nhận một truy vấn, tìm các Document tương đồng trong VectorStore và hỗ trợ giới hạn số kết quả, ngưỡng tương đồng cùng bộ lọc metadata.

Để biến kết quả truy xuất thành câu trả lời, ứng dụng có thể kết hợp retriever với **RetrievalAugmentationAdvisor** và **ChatClient**. Advisor điều phối bước truy xuất, bổ sung các Document vào ngữ cảnh rồi chuyển yêu cầu đã tăng cường đến Chat Model. Đây là pipeline RAG tối thiểu theo hướng mô-đun: một retriever, một advisor và một lời gọi ChatClient.

Bài học tập trung vào cách cấu hình VectorStoreDocumentRetriever, cách kiểm tra retrieval độc lập, cách nối nó vào ChatClient, cách lọc dữ liệu và xử lý khi không có context. Nội dung giả định VectorStore đã có dữ liệu và embedding model dùng cho truy vấn tương thích với các vector đã lập chỉ mục.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của VectorStoreDocumentRetriever trong kiến trúc RAG mô-đun.
- Cấu hình retriever từ một VectorStore đã có dữ liệu.
- Điều chỉnh topK, similarityThreshold và filterExpression.
- Gọi retrieve(Query) để kiểm tra kết quả truy xuất độc lập.
- Kết hợp retriever với RetrievalAugmentationAdvisor và ChatClient.
- Xử lý truy vấn không có Document phù hợp và kiểm soát context rỗng.
- Áp dụng metadata filter theo quyền đã xác thực và đánh giá pipeline cơ bản.

## Vị trí của VectorStoreDocumentRetriever trong RAG

VectorStoreDocumentRetriever triển khai vai trò DocumentRetriever. Nhiệm vụ của nó là truy xuất các Document có ý nghĩa gần với truy vấn từ một VectorStore. Nó không đọc tệp nguồn, không chia chunk và không tự sinh câu trả lời.

Các trách nhiệm trong pipeline được phân chia như sau:

| Thành phần | Trách nhiệm |
| --- | --- |
| Document reader và text splitter | Đọc tài liệu và chia nội dung thành chunk |
| EmbeddingModel | Tạo vector cho chunk khi lập chỉ mục và cho câu hỏi khi truy vấn |
| VectorStore | Lưu vector, nội dung và metadata; hỗ trợ tìm kiếm |
| VectorStoreDocumentRetriever | Tạo truy vấn tìm kiếm, áp dụng top-k, threshold và metadata filter; trả về Document |
| RetrievalAugmentationAdvisor | Điều phối retrieval và bổ sung Document vào ngữ cảnh gửi đến Chat Model |
| ChatClient và Chat Model | Gửi câu hỏi đã được tăng cường và tạo câu trả lời |

Luồng tối thiểu:

~~~mermaid
flowchart TD
    A["VectorStore đã có dữ liệu"] --> R["VectorStoreDocumentRetriever"]
    Q["Câu hỏi người dùng"] --> R
    R --> D["Danh sách Document"]
    D --> X["RetrievalAugmentationAdvisor"]
    Q --> X
    X --> P["Prompt có câu hỏi và context"]
    P --> L["Chat Model"]
    L --> O["Câu trả lời"]
~~~

Ở đây, VectorStore là nguồn dữ liệu đã được lập chỉ mục. Retriever chịu trách nhiệm lấy bằng chứng. Advisor đưa bằng chứng vào luồng hội thoại. Chat Model chỉ thực hiện sinh nội dung sau khi đã nhận prompt.

## Điều kiện trước khi cấu hình

Trước khi tạo retriever, cần xác nhận:

- VectorStore đã kết nối được đến kho vector và chứa các Document cần hỏi đáp.
- Mỗi Document có nội dung chunk phù hợp và metadata cần thiết.
- Embedding model truy vấn tương thích với model và cấu hình đã tạo vector trong index.
- VectorStore hỗ trợ metric và metadata filter mà ứng dụng định sử dụng.
- Chat Model đã được cấu hình nếu muốn sinh câu trả lời qua ChatClient.

VectorStoreDocumentRetriever không tự kiểm tra chất lượng toàn bộ pipeline ingestion. Nếu tài liệu chưa được nạp, retriever có thể trả về danh sách rỗng. Nếu vector được tạo bằng một embedding model không tương thích, kết quả có thể kém liên quan dù truy vấn không phát sinh lỗi kỹ thuật.

## Thêm module Spring AI RAG

Trong các phiên bản Spring AI có kiến trúc RAG mô-đun, VectorStoreDocumentRetriever và RetrievalAugmentationAdvisor được cung cấp qua module spring-ai-rag. Nếu dự án đã quản lý phiên bản bằng Spring AI BOM, dependency có thể khai báo như sau:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
~~~

Ứng dụng vẫn cần starter hoặc dependency tương ứng với Chat Model và VectorStore đang sử dụng. Hãy để BOM quản lý phiên bản các artifact Spring AI cùng một dòng phát hành. Tên package và API có thể thay đổi giữa các phiên bản; ví dụ trong bài dựa trên API RAG mô-đun của Spring AI 1.x.

## Tạo VectorStoreDocumentRetriever

Có thể khởi tạo retriever bằng builder. Tối thiểu, cần cung cấp VectorStore. Sau đó có thể cấu hình số kết quả, ngưỡng tương đồng và bộ lọc metadata.

~~~java
VectorStoreDocumentRetriever retriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .similarityThreshold(0.50)
        .topK(5)
        .build();
~~~

Trong ví dụ:

- vectorStore là bean đã được cấu hình và nạp dữ liệu.
- similarityThreshold(0.50) đặt ngưỡng tương đồng để loại kết quả quá xa theo cách triển khai vector store.
- topK(5) yêu cầu tối đa năm Document.

Giá trị 0.50 chỉ là ví dụ. Điểm tương đồng và cách áp dụng ngưỡng phụ thuộc embedding model, metric và adapter VectorStore. Cần hiệu chỉnh bằng tập câu hỏi kiểm thử thay vì coi một con số là mặc định phù hợp cho mọi dữ liệu.

### Vai trò của topK

topK giới hạn số Document tối đa retriever yêu cầu từ VectorStore. Nếu câu hỏi cần một điều khoản cụ thể, k nhỏ có thể đủ. Nếu câu hỏi cần tổng hợp nhiều bước hoặc nhiều mục, k lớn hơn có thể tăng khả năng tìm đủ bằng chứng.

K quá thấp có thể bỏ sót tài liệu liên quan. K quá cao có thể đưa vào nhiều đoạn trùng lặp hoặc chỉ liên quan một phần, làm context dài và tăng chi phí token. Chọn k bằng cách so sánh Recall@k, Precision@k, độ trễ và chất lượng câu trả lời trên cùng bộ câu hỏi.

### Vai trò của similarityThreshold

Ngưỡng tương đồng giúp loại những kết quả có mức liên quan thấp. Ngưỡng cao làm danh sách sạch hơn trong một số trường hợp nhưng có thể loại bỏ bằng chứng cần thiết khi câu hỏi dùng cách diễn đạt khác tài liệu. Ngưỡng thấp giúp tăng độ bao phủ nhưng có thể đưa nhiều nhiễu vào context.

Không nên diễn giải similarity score như xác suất câu trả lời đúng. Nó là điểm phục vụ xếp hạng hoặc lọc kết quả theo cách vector store định nghĩa. Khi đổi model hoặc vector store, cần đánh giá lại threshold.

## Truy xuất trực tiếp bằng retrieve(Query)

Trước khi tích hợp vào ChatClient, có thể gọi retriever độc lập để kiểm tra nó có tìm đúng Document hay không. Phương thức retrieve nhận một Query và trả về danh sách Document.

~~~java
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.document.Document;

VectorStoreDocumentRetriever retriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .similarityThreshold(0.50)
        .topK(5)
        .build();

List<Document> documents =
    retriever.retrieve(new Query("Quy trình phê duyệt hoàn tiền là gì?"));
~~~

Đây là cách kiểm tra retrieval tách khỏi bước sinh câu trả lời. Có thể kiểm tra số lượng kết quả và metadata đã được giảm nhạy cảm để xác nhận truy vấn hoạt động. Không nên ghi toàn bộ nội dung tài liệu nội bộ hoặc dữ liệu nhạy cảm vào log production.

### Kiểm tra Document trả về

Mỗi Document thường chứa text và metadata. Metadata có thể dùng để định vị nguồn, xác định phiên bản hoặc tạo dẫn nguồn.

~~~java
for (Document document : documents) {
    String content = document.getText();
    Map<String, Object> metadata = document.getMetadata();

    // Kiểm tra content và metadata trong môi trường phát triển.
}
~~~

Khi kiểm tra, cần đặt câu hỏi:

- Document có chứa đúng điều khoản hoặc đoạn bằng chứng mong đợi không?
- Chunk có đủ tiêu đề, điều kiện và ngoại lệ để hiểu độc lập không?
- Metadata nguồn, mục, trang và phiên bản có còn nguyên không?
- Có kết quả trùng lặp hoặc thuộc phiên bản không còn hiệu lực không?
- Các Document trả về có nằm trong phạm vi người dùng được phép truy cập không?

Nếu retrieval chưa đúng, cần điều tra dữ liệu, chunking, embedding, filter và threshold trước khi đánh giá câu trả lời của Chat Model.

## Lọc kết quả bằng filterExpression

Vector similarity tìm nội dung gần về mặt ngữ nghĩa, nhưng nhiều ứng dụng cần giới hạn tập dữ liệu theo loại tài liệu, trạng thái, tenant hoặc nhóm quyền. VectorStoreDocumentRetriever hỗ trợ FilterExpression để lọc theo metadata.

Có thể tạo biểu thức bằng FilterExpressionBuilder:

~~~java
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

var filter = new FilterExpressionBuilder()
    .eq("status", "ACTIVE")
    .build();

VectorStoreDocumentRetriever retriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.50)
        .filterExpression(filter)
        .build();
~~~

Biểu thức trên chỉ tìm tài liệu có metadata status bằng ACTIVE. Tên trường và kiểu dữ liệu phải khớp với metadata thực tế và khả năng filter của vector store.

### Bộ lọc tĩnh và bộ lọc động

Bộ lọc tĩnh phù hợp khi một retriever luôn truy vấn cùng một phạm vi dữ liệu, ví dụ chỉ tài liệu đã được phê duyệt. Khi điều kiện phụ thuộc người dùng hoặc tenant hiện tại, có thể cung cấp Supplier để tạo filter khi truy xuất:

~~~java
VectorStoreDocumentRetriever retriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .filterExpression(() ->
            new FilterExpressionBuilder()
                .eq("tenantId", TenantContextHolder.getTenantIdentifier())
                .build()
        )
        .build();
~~~

TenantContextHolder trong ví dụ là thành phần giả định của ứng dụng, chịu trách nhiệm lấy tenant từ security context đã xác thực. Đây không phải API mặc định của Spring AI.

Một lựa chọn khác là truyền filter theo từng truy vấn thông qua context của Query bằng khóa VectorStoreDocumentRetriever.FILTER_EXPRESSION. Khi filter theo request và filter mặc định cùng tồn tại, filter theo request có độ ưu tiên cao hơn theo hợp đồng của retriever. Cần kiểm tra điều này khi thiết kế để người gọi không thể thay thế bộ lọc bảo mật bằng giá trị tùy ý.

Ví dụ filter theo truy vấn:

~~~java
Query query = Query.builder()
    .text("Tài liệu hướng dẫn Spring")
    .context(Map.of(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        "type == 'Spring'"
    ))
    .build();

List<Document> documents = retriever.retrieve(query);
~~~

Chỉ cho phép các điều kiện do ứng dụng kiểm soát. Không lấy nguyên văn tên trường hoặc biểu thức filter từ người dùng rồi chuyển vào retriever.

### Filter là một phần của kiểm soát truy cập

Với dữ liệu nhiều tenant, tenantId và accessGroup phải lấy từ danh tính đã xác thực ở server. Không tin tenant được gửi trong body hoặc câu hỏi. Nếu filter không được adapter hỗ trợ hoặc bị bỏ qua, ứng dụng cần phát hiện và dừng truy xuất thay vì tiếp tục với phạm vi rộng hơn.

Quyền truy cập phải được áp dụng trước khi Document được đưa vào prompt. Việc yêu cầu Chat Model bỏ qua dữ liệu không thuộc quyền không thay thế kiểm soát ở tầng retrieval.

## Kết nối retriever với RetrievalAugmentationAdvisor

VectorStoreDocumentRetriever chỉ trả về Document. Để dùng các Document đó trong luồng ChatClient, có thể cấu hình RetrievalAugmentationAdvisor và cung cấp retriever cho advisor.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

var retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .similarityThreshold(0.50)
    .topK(5)
    .build();

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(retriever)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user("Quy trình phê duyệt hoàn tiền là gì?")
    .call()
    .content();
~~~

Trong ví dụ, chatClient là ChatClient đã được tạo từ ChatModel. Khi lời gọi diễn ra:

1. ChatClient nhận câu hỏi.
2. RetrievalAugmentationAdvisor chuyển truy vấn đến DocumentRetriever.
3. VectorStoreDocumentRetriever tìm các Document phù hợp.
4. Advisor tăng cường prompt bằng nội dung được truy xuất.
5. Chat Model tạo câu trả lời và ChatClient trả nội dung phản hồi.

Đây là pipeline tối thiểu theo kiến trúc RAG mô-đun. Có thể đăng ký advisor mặc định trên ChatClient nếu mọi lời gọi qua client đó đều cần retrieval; nếu chỉ một số thao tác cần RAG, gắn advisor ở từng lời gọi như ví dụ sẽ giúp phạm vi áp dụng rõ ràng hơn.

## Xử lý context rỗng

Một truy vấn có thể không tìm thấy Document do kho dữ liệu chưa có thông tin, câu hỏi mơ hồ, filter quá chặt hoặc threshold quá cao. RetrievalAugmentationAdvisor mặc định không cho phép context truy xuất rỗng; trong trường hợp không có context, nó hướng dẫn mô hình không trả lời câu hỏi.

Đây là hành vi hữu ích cho RAG dựa trên bằng chứng vì nó giảm nguy cơ mô hình tự suy đoán khi không có tài liệu. Nếu muốn cho phép context rỗng, có thể cấu hình ContextualQueryAugmenter:

~~~java
var ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(retriever)
    .queryAugmenter(
        ContextualQueryAugmenter.builder()
            .allowEmptyContext(true)
            .build()
    )
    .build();
~~~

Chỉ bật allowEmptyContext(true) khi ứng dụng có chủ đích cho phép Chat Model trả lời dựa trên kiến thức nền hoặc một nguồn khác. Nếu mục tiêu là hỏi đáp trên tài liệu có kiểm soát, nên giữ hành vi không trả lời khi thiếu bằng chứng hoặc bổ sung một nhánh xử lý rỗng rõ ràng ở tầng ứng dụng.

Không nên coi việc cho phép context rỗng là một cách sửa lỗi retrieval. Hãy kiểm tra nguyên nhân không có kết quả trước: dữ liệu đã được nạp chưa, embedding có tương thích không, filter có quá chặt không và threshold có phù hợp không.

## Ví dụ cấu hình thành bean trong Spring Boot

Với một ứng dụng có VectorStore và ChatModel được cấu hình qua starter hoặc bean riêng, có thể khai báo retriever và advisor trong configuration:

~~~java
@Configuration
class RagConfiguration {

    @Bean
    VectorStoreDocumentRetriever documentRetriever(
            VectorStore vectorStore) {

        return VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(5)
            .similarityThreshold(0.50)
            .build();
    }

    @Bean
    RetrievalAugmentationAdvisor retrievalAdvisor(
            VectorStoreDocumentRetriever documentRetriever) {

        return RetrievalAugmentationAdvisor.builder()
            .documentRetriever(documentRetriever)
            .build();
    }

    @Bean
    ChatClient ragChatClient(
            ChatModel chatModel,
            RetrievalAugmentationAdvisor retrievalAdvisor) {

        return ChatClient.builder(chatModel)
            .defaultAdvisors(retrievalAdvisor)
            .build();
    }
}
~~~

Ví dụ này minh họa cách chia bean theo trách nhiệm. Trong dự án thực tế, cần bảo đảm chỉ có một cấu hình bean phù hợp với mỗi VectorStore hoặc dùng qualifier nếu ứng dụng kết nối nhiều kho vector. Các tham số topK và threshold nên được đưa vào cấu hình ứng dụng nếu cần thay đổi theo môi trường, nhưng phải được kiểm thử trước khi áp dụng.

## Quan sát và đánh giá retriever

Không nên chỉ kiểm tra rằng retriever trả về một danh sách khác rỗng. Cần xác nhận nội dung có liên quan và đủ bằng chứng.

### Bộ câu hỏi kiểm thử

Chuẩn bị câu hỏi có Document mong đợi, bao gồm:

- Câu hỏi dùng từ ngữ gần với tài liệu.
- Câu hỏi dùng từ đồng nghĩa hoặc cách diễn đạt tự nhiên.
- Câu hỏi cần kết hợp nhiều chunk.
- Câu hỏi về mã định danh hoặc tên chính xác.
- Câu hỏi không có đáp án trong kho dữ liệu.
- Câu hỏi thuộc tenant hoặc nhóm không được phép truy cập.

### Chỉ số và tín hiệu vận hành

| Chỉ số | Ý nghĩa |
| --- | --- |
| Recall@k | Tỷ lệ bằng chứng cần thiết xuất hiện trong k kết quả đầu |
| Precision@k | Tỷ lệ kết quả đầu thực sự liên quan |
| MRR | Vị trí của kết quả liên quan đầu tiên |
| Empty-result rate | Tỷ lệ truy vấn không trả về Document |
| Latency | Thời gian truy xuất |
| Context token count | Số token của Document được đưa vào prompt |
| Filter rejection | Số truy vấn bị giới hạn bởi điều kiện lọc, nếu adapter cung cấp được tín hiệu này |

Khi thay đổi topK, threshold, embedding model hoặc metadata filter, hãy chạy lại cùng bộ câu hỏi để so sánh. Nếu retriever tìm đúng tài liệu nhưng câu trả lời sai, cần kiểm tra bước prompt augmentation và Chat Model. Nếu retriever đã trả sai Document, cần xem lại ingestion, chunking, embedding và filter.

Không ghi toàn bộ nội dung tài liệu nhạy cảm hoặc query cá nhân vào log mặc định. Có thể ghi trace ID, thời gian, số lượng Document, index version và metadata đã giảm nhạy cảm để điều tra mà vẫn bảo vệ dữ liệu.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| VectorStore chưa có dữ liệu | Retriever trả danh sách rỗng | Hoàn tất ingestion và xác minh số Document đã nạp |
| Embedding truy vấn không tương thích index | Thứ hạng retrieval sai | Dùng đúng model và cấu hình embedding của index |
| topK quá thấp | Bỏ sót bằng chứng cần kết hợp | Đánh giá Recall@k và tăng k có kiểm soát |
| Threshold quá cao | Không tìm thấy Document phù hợp | Hiệu chỉnh bằng bộ câu hỏi thực tế |
| Filter sai tên metadata | Truy vấn lỗi hoặc lọc không như mong đợi | Kiểm tra metadata schema và adapter |
| Filter tenant lấy từ đầu vào người dùng | Có nguy cơ lộ dữ liệu chéo tenant | Lấy tenant từ security context đã xác thực |
| Context rỗng nhưng vẫn cho mô hình tự trả lời | Câu trả lời thiếu căn cứ | Giữ hành vi từ chối hoặc xử lý rỗng có chủ đích |
| Chỉ kiểm tra câu trả lời cuối | Không biết lỗi ở retrieval hay generation | Đánh giá Document trả về trước khi kiểm tra answer |
| Đưa mọi metadata vào prompt | Tăng token và có thể lộ thông tin nội bộ | Chọn trường metadata cần cho hiểu nguồn và dẫn chứng |

## Checklist triển khai

- [ ] Đã thêm module RAG tương thích với phiên bản Spring AI đang dùng.
- [ ] VectorStore đã được nạp Document và metadata hợp lệ.
- [ ] Embedding model truy vấn tương thích với index.
- [ ] VectorStoreDocumentRetriever được cấu hình với VectorStore đúng.
- [ ] topK và similarity threshold đã được đánh giá trên bộ câu hỏi mẫu.
- [ ] Filter expression dùng đúng metadata schema và adapter hỗ trợ.
- [ ] Tenant và quyền truy cập lấy từ danh tính đã xác thực.
- [ ] Đã kiểm tra retrieval độc lập bằng retrieve(Query).
- [ ] RetrievalAugmentationAdvisor được nối với ChatClient khi cần sinh câu trả lời.
- [ ] Đã xác định hành vi khi context rỗng.
- [ ] Có cách bảo toàn nguồn và metadata cho dẫn chứng.
- [ ] Có theo dõi chất lượng retrieval, độ trễ và token context.

## Ghi nhớ

VectorStoreDocumentRetriever là thành phần retrieval trong kiến trúc RAG mô-đun của Spring AI. Nó nhận Query, tìm các Document tương đồng trong VectorStore và hỗ trợ topK, similarityThreshold cùng filterExpression. Có thể gọi retrieve(Query) độc lập để kiểm tra chất lượng truy xuất trước khi tích hợp vào luồng sinh câu trả lời.

Để tạo pipeline RAG tối thiểu, truyền retriever vào RetrievalAugmentationAdvisor, sau đó gắn advisor vào lời gọi hoặc ChatClient. Advisor bổ sung các Document truy xuất vào context để Chat Model trả lời. Cần kiểm soát metadata filter theo quyền đã xác thực, hiểu hành vi mặc định khi context rỗng và đánh giá riêng retrieval trước khi kết luận chất lượng toàn hệ thống.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
