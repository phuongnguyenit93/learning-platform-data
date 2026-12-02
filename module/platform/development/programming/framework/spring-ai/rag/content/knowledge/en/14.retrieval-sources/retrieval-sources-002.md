# VectorStoreDocumentRetriever với ngưỡng, topK và filter

## Vai trò của VectorStoreDocumentRetriever

Trong Retrieval-Augmented Generation (RAG), ứng dụng cần tìm các đoạn tài liệu có liên quan đến câu hỏi trước khi đưa chúng vào prompt cho mô hình ngôn ngữ. Spring AI cung cấp VectorStoreDocumentRetriever để thực hiện bước này trên một VectorStore và trả về các Document phù hợp cho pipeline retrieval augmentation.

Retriever nhận truy vấn, yêu cầu vector store tìm kiếm theo embedding và áp dụng các điều kiện đã cấu hình. Ba tùy chọn thường quyết định tập kết quả là:

- **similarity threshold:** ngưỡng tương đồng tối thiểu để một tài liệu được chấp nhận.
- **topK:** số lượng tài liệu tối đa muốn lấy.
- **filter expression:** điều kiện lọc theo metadata, chẳng hạn tenant, trạng thái xuất bản hoặc loại tài liệu.

Ba tùy chọn giải quyết ba câu hỏi khác nhau: tài liệu cần gần với truy vấn đến mức nào, lấy tối đa bao nhiêu tài liệu và chỉ tìm trong phạm vi dữ liệu nào. Cần hiểu từng tùy chọn và cách chúng kết hợp để tránh trả về quá nhiều đoạn nhiễu hoặc bỏ sót bằng chứng.

Trong module **SPRING_AI_RAG**, retriever là một thành phần của pipeline gồm nạp tài liệu, chia chunk, embedding, lưu vector, truy xuất và bổ sung ngữ cảnh cho mô hình. Chất lượng retriever ảnh hưởng đến câu trả lời, dẫn nguồn, độ trễ và chi phí token; vì vậy các tham số phải được chọn dựa trên đánh giá dữ liệu thực tế.

## Luồng truy xuất

Một request RAG thường đi qua các bước:

1. Ứng dụng nhận câu hỏi và xác định phạm vi dữ liệu mà người dùng được phép truy cập.
2. Retriever chuyển câu hỏi thành yêu cầu tìm kiếm cho VectorStore.
3. VectorStore tìm các vector gần với embedding truy vấn.
4. Filter giới hạn kết quả theo metadata, còn similarity threshold loại các kết quả không đạt ngưỡng.
5. topK giới hạn số Document tối đa được trả về.
6. Pipeline sử dụng Document và metadata nguồn để tạo ngữ cảnh cho ChatModel.

~~~mermaid
flowchart TD
    A[Câu hỏi] --> B[VectorStoreDocumentRetriever]
    B --> C[Embedding truy vấn]
    C --> D[(VectorStore)]
    F[Metadata filter] --> D
    D --> E[Tìm kiếm vector]
    E --> G[Lọc theo similarity threshold]
    G --> H[Giới hạn topK]
    H --> I[Document và metadata]
    I --> J[Retrieval augmentation]
    J --> K[Prompt gửi ChatModel]
~~~

Thứ tự thực thi nội bộ giữa filter, tìm kiếm và ngưỡng phụ thuộc backend. Về mặt logic, filter giới hạn phạm vi tài liệu hợp lệ, threshold xác định mức tương đồng chấp nhận được và topK giới hạn số kết quả. Adapter của vector store có thể đẩy filter xuống truy vấn cơ sở dữ liệu hoặc áp dụng theo cách riêng; cần kiểm tra khả năng và semantics của backend đang dùng.

## Cấu hình VectorStoreDocumentRetriever

Có thể tạo retriever bằng builder, cung cấp vector store, ngưỡng tương đồng, số kết quả tối đa và filter metadata.

Ví dụ dưới đây dùng API Filter.Expression của Spring AI để tìm tài liệu thuộc một tenant và đã được xuất bản:

~~~java
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;

Filter.Expression metadataFilter = new Filter.Expression(
        Filter.ExpressionType.AND,
        new Filter.Expression(
                Filter.ExpressionType.EQ,
                new Filter.Key("tenant_id"),
                new Filter.Value("tenant-a")),
        new Filter.Expression(
                Filter.ExpressionType.EQ,
                new Filter.Key("status"),
                new Filter.Value("PUBLISHED")));

VectorStoreDocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .similarityThreshold(0.72)
                .topK(5)
                .filterExpression(metadataFilter)
                .build();
~~~

Các giá trị trong ví dụ chỉ để minh họa. Tên package và API builder có thể thay đổi theo phiên bản Spring AI. Kiểm tra đúng dependency đang dùng để xác nhận phương thức filterExpression, các kiểu biểu thức và khả năng hỗ trợ filter của VectorStore adapter.

Biểu thức trên yêu cầu cả hai điều kiện đều đúng: metadata tenant_id bằng tenant-a và status bằng PUBLISHED. Có thể kết hợp nhiều điều kiện bằng AND, OR hoặc phủ định theo grammar mà Filter API và backend hỗ trợ. Kiểu dữ liệu của Filter.Value cần tương thích với kiểu metadata đã lưu; ví dụ số nên được lọc bằng giá trị số, không chuyển tùy tiện thành chuỗi.

## Hiểu similarity threshold

Similarity threshold đặt mức tương đồng tối thiểu để nhận một kết quả. Trong cách biểu diễn similarity thường gặp của Spring AI, ngưỡng cao hơn làm điều kiện chặt hơn và chỉ giữ các kết quả có điểm tương đồng đủ cao. Ví dụ 0.72 thường được hiểu là chỉ chấp nhận kết quả đạt mức tương đồng từ ngưỡng đã đặt trở lên.

Không nên coi 0.72 là giá trị phù hợp cho mọi model hoặc vector store. Điểm tương đồng phụ thuộc vào:

- Embedding model và cách model được huấn luyện.
- Ngôn ngữ của câu hỏi và tài liệu.
- Cách chia chunk, chuẩn hóa văn bản và tiền xử lý.
- Metric và cách backend chuyển khoảng cách thành similarity score.
- Đặc điểm corpus và cách truy vấn được diễn đạt.

Một số backend làm việc trực tiếp với distance, một số adapter chuẩn hóa điểm về thang similarity. Vì vậy cần xác minh semantics mà Spring AI adapter cung cấp thay vì suy luận từ tên metric trong database. Không sao chép ngưỡng từ một vector store sang backend khác nếu chưa đo lại phân bố điểm.

### Ngưỡng quá cao và quá thấp

Nếu threshold quá cao, các đoạn có liên quan nhưng cách diễn đạt khác câu hỏi có thể bị loại. Kết quả là retriever trả ít tài liệu hoặc danh sách rỗng, dù corpus có bằng chứng phù hợp.

Nếu threshold quá thấp, retriever có thể trả về nhiều đoạn chỉ liên quan lỏng lẻo. Những đoạn này làm tăng nhiễu trong prompt, tiêu thụ token và khiến mô hình dễ kết hợp thông tin không cần thiết.

Nên đánh giá phân bố điểm của truy vấn trên tập dữ liệu có nhãn. Lấy một mẫu câu hỏi, xác định đoạn nào thực sự liên quan, rồi quan sát điểm của nhóm liên quan và không liên quan. Chọn threshold dựa trên trade-off giữa recall và precision thay vì điều chỉnh theo một vài câu hỏi thử.

## Hiểu topK

topK xác định số Document tối đa retriever yêu cầu lấy về. Nếu đặt topK bằng 5, retriever sẽ lấy tối đa năm kết quả phù hợp với các điều kiện tìm kiếm. Số lượng thực tế có thể ít hơn do filter, threshold hoặc kho dữ liệu không có đủ kết quả.

topK ảnh hưởng trực tiếp đến lượng context được đưa vào prompt:

- **topK nhỏ:** giảm số đoạn nhiễu, token và thời gian xử lý; có thể bỏ sót bằng chứng cần thiết.
- **topK lớn:** tăng cơ hội tìm đủ bằng chứng, nhất là câu hỏi cần tổng hợp nhiều tài liệu; đồng thời tăng context, chi phí và nguy cơ lặp nội dung.
- **topK quá lớn:** mô hình có thể bị phân tán bởi nhiều đoạn ít liên quan, kể cả khi các đoạn đầu tốt.

topK không phải số chunk mà mô hình chắc chắn sẽ đọc. Retriever có thể trả ít hơn giới hạn; bước sau còn có thể lọc, loại trùng, rerank hoặc giới hạn context theo token budget.

Nên bắt đầu với một giá trị nhỏ, chẳng hạn 4 hoặc 5, rồi đánh giá Recall@K, Precision@K, độ trễ và số token context. Với câu hỏi cần nhiều bằng chứng, có thể tăng topK hoặc bổ sung reranking. Với câu hỏi hẹp, topK thấp thường giúp prompt gọn hơn.

## Kết hợp threshold và topK

Hai tham số này bổ sung cho nhau. Threshold quyết định kết quả có đạt mức tương đồng tối thiểu hay không; topK giới hạn số kết quả tối đa sau truy vấn. Có thể mô tả kết quả mong muốn như sau:

- Chỉ xét tài liệu nằm trong phạm vi filter.
- Loại các kết quả không đạt threshold theo semantics của adapter.
- Trả về tối đa topK kết quả phù hợp, thường theo thứ hạng tương đồng.

Ví dụ, topK bằng 5 và threshold bằng 0.72 không đảm bảo luôn có năm Document. Nếu chỉ có hai tài liệu đạt ngưỡng, kết quả có thể chỉ gồm hai tài liệu. Nếu không có tài liệu đạt ngưỡng, kết quả rỗng là một kết quả truy xuất hợp lệ.

Không nên hạ threshold tự động mỗi khi danh sách rỗng mà không có chính sách. Kết quả rỗng có thể do câu hỏi ngoài phạm vi, filter quá hẹp, index chưa được nạp hoặc threshold chưa phù hợp. Cần phân biệt các nguyên nhân bằng metrics và kiểm tra truy vấn.

## Filter expression giới hạn phạm vi dữ liệu

Filter expression là điều kiện trên metadata của Document. Các trường thường dùng gồm:

| Metadata | Ví dụ điều kiện | Mục đích |
|---|---|---|
| tenant_id | Bằng tenant đã xác thực | Cô lập dữ liệu giữa tenant |
| status | Bằng PUBLISHED | Loại tài liệu nháp hoặc đã ngừng hiệu lực |
| document_type | Bằng POLICY hoặc GUIDE | Giới hạn loại nguồn |
| language | Bằng vi hoặc en | Chọn ngôn ngữ tài liệu |
| department | Thuộc bộ phận được phép | Giới hạn phạm vi nghiệp vụ |
| effective_date | Nhỏ hơn hoặc bằng ngày hiện tại | Chọn tài liệu đã có hiệu lực, nếu backend hỗ trợ phép so sánh |

Filter chỉ hoạt động khi metadata được gắn và lưu đúng kiểu trong quá trình ingest. Nếu một số Document thiếu tenant_id, điều kiện filter có thể loại chúng hoặc được backend xử lý theo quy tắc riêng. Không được giả định trường bị thiếu sẽ tự có giá trị mặc định.

### Tạo filter từ security context

Trong ứng dụng đa tenant, tenant filter là một điều kiện bảo mật. Giá trị tenant phải đến từ principal hoặc security context đã được xác thực, không lấy từ câu hỏi, prompt hay metadata do client tự gửi.

~~~java
String verifiedTenantId = authenticatedUser.tenantId();

Filter.Expression tenantFilter = new Filter.Expression(
        Filter.ExpressionType.EQ,
        new Filter.Key("tenant_id"),
        new Filter.Value(verifiedTenantId));
~~~

Đoạn mã minh họa cách tạo điều kiện từ danh tính đã xác minh. Trong hệ thống thật, cần kiểm tra tenant có nằm trong phạm vi quyền của người dùng và dùng API filter có kiểu để tránh ghép chuỗi không an toàn.

Không truy xuất toàn bộ tài liệu rồi lọc tenant trong Java sau khi đã nhận Document. Khi đó nội dung ngoài phạm vi có thể đã đi qua ứng dụng, cache, log hoặc prompt. Filter phải được áp dụng trong vector store hoặc tại tầng dữ liệu bảo đảm ranh giới quyền tương đương trước khi trả nội dung về.

### Filter tĩnh và filter theo request

Filter được truyền vào builder của VectorStoreDocumentRetriever thường là cấu hình của instance retriever. Nếu retriever được đăng ký thành bean dùng chung với filter cố định, mọi request dùng instance đó sẽ chia sẻ cùng phạm vi filter.

Điều này phù hợp với một retriever chỉ phục vụ một kho dữ liệu hoặc một phạm vi cố định. Với ứng dụng đa tenant, không được sửa filter trên retriever singleton trước mỗi request vì các request đồng thời có thể ghi đè điều kiện của nhau.

Nếu filter cần thay đổi theo người dùng, hãy dùng một cơ chế truy xuất nhận context đã xác thực cho từng request: tạo retriever riêng theo request khi phù hợp, hoặc triển khai DocumentRetriever tùy chỉnh gọi VectorStore với filter được tạo từ security context. Không cho phép client truyền filter tùy ý để mở rộng quyền truy cập.

## Kết hợp retriever với RetrievalAugmentationAdvisor

VectorStoreDocumentRetriever có thể được dùng như DocumentRetriever trong pipeline RAG của Spring AI. RetrievalAugmentationAdvisor điều phối việc truy xuất và bổ sung Document vào prompt cho ChatModel.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

VectorStoreDocumentRetriever documentRetriever =
        VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .similarityThreshold(0.72)
                .topK(5)
                .filterExpression(metadataFilter)
                .build();

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(ragAdvisor)
        .build();

String answer = chatClient.prompt()
        .user("Quy trình thu hồi API key bị lộ được mô tả như thế nào?")
        .call()
        .content();
~~~

Trong ví dụ, retriever chọn Document theo vector similarity và metadata filter. Advisor đưa các đoạn tìm được vào ngữ cảnh trước khi ChatModel sinh câu trả lời. Nếu cần citation, ứng dụng phải giữ metadata nguồn như title, source URI, document version và vị trí trang hoặc mục xuyên suốt pipeline.

Ví dụ trên minh họa filter được cấu hình khi tạo retriever. Với request cần tenant filter riêng, hãy đảm bảo retriever nhận filter đúng của request hiện tại theo thiết kế động đã nêu; không tái sử dụng một filter cố định cho mọi người dùng nếu phạm vi quyền khác nhau.

## Cách chọn tham số theo dữ liệu thực tế

Nên điều chỉnh threshold và topK bằng một quy trình có kiểm soát:

1. Chuẩn bị tập câu hỏi đại diện cho ngôn ngữ, lĩnh vực và loại tài liệu trong corpus.
2. Gán nhãn các Document hoặc chunk có liên quan cho từng câu hỏi.
3. Giữ cố định embedding model, chunking, filter và vector store trong lượt thử.
4. Thử một số cặp threshold và topK trên cùng tập truy vấn.
5. Đo Recall@K, Precision@K, MRR và tỷ lệ truy vấn không có kết quả.
6. Đo độ trễ retrieval, số token context và chi phí model ở bước trả lời.
7. Chọn cấu hình cân bằng chất lượng, độ trễ và ngân sách; kiểm thử lại trên dữ liệu chưa dùng để điều chỉnh.

Bảng dưới đây minh họa cách diễn giải kết quả:

| Quan sát | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Recall thấp, kết quả ít | Threshold quá cao, topK thấp, embedding hoặc chunking chưa phù hợp | Xem điểm các chunk liên quan và thử cấu hình khác |
| Precision thấp, nhiều đoạn nhiễu | Threshold thấp, filter thiếu hoặc corpus có nhiều bản trùng | Kiểm tra metadata và độ liên quan của topK |
| Không có kết quả cho tenant cụ thể | Filter sai, metadata thiếu hoặc tenant chưa có tài liệu | Kiểm tra metadata đã ingest và filter được gửi |
| Kết quả đúng nhưng context quá dài | topK cao hoặc chunk quá lớn | Giảm số đoạn, giới hạn token hoặc rerank |
| Độ trễ cao | Truy vấn rộng, index/backend chậm hoặc quá nhiều kết quả | Theo dõi thời gian từng bước và tối ưu index/filter |
| Citation thiếu vị trí | Metadata nguồn không được bảo toàn | Kiểm tra ingest và quá trình chia chunk |

Không thay đổi đồng thời threshold, topK, chunk size và embedding model nếu muốn biết yếu tố nào tạo ra khác biệt. Thử từng nhóm tham số, lưu phiên bản cấu hình và so sánh trên cùng bộ dữ liệu.

## Theo dõi kết quả truy xuất trong vận hành

Nên ghi nhận các chỉ số ở mỗi lần truy xuất:

- Số Document được trả về và số đoạn sau hậu xử lý.
- Điểm similarity hoặc score nếu adapter cung cấp và cho phép quan sát.
- Tỷ lệ truy vấn không có kết quả.
- Thời gian embedding truy vấn và thời gian tìm kiếm vector.
- Filter profile hoặc loại phạm vi truy xuất, tránh log giá trị nhạy cảm.
- Kích thước context cuối cùng và số token được gửi đến ChatModel.
- Tỷ lệ câu trả lời có citation hợp lệ và kết quả đánh giá groundedness.

Không ghi API key, nội dung tài liệu nhạy cảm hoặc filter chứa thông tin định danh cá nhân vào log mặc định. Với metrics, tránh dùng tenant ID, câu hỏi hoặc source URI riêng lẻ làm label có cardinality cao. Có thể ghi loại filter, backend, index logic và trạng thái kết quả để hỗ trợ chẩn đoán.

Cần phân biệt danh sách rỗng sau truy vấn thành công với exception hoặc timeout của vector store. Danh sách rỗng cho biết không có Document đạt điều kiện hiện tại; lỗi kết nối cho biết truy vấn chưa hoàn tất. Không biến lỗi hạ tầng thành thông báo “không tìm thấy tài liệu”.

## Những lỗi thường gặp

**Đặt threshold quá cao theo cảm tính.** Tài liệu diễn đạt khác câu hỏi bị loại. Đánh giá phân bố similarity và Recall@K trước khi chọn ngưỡng.

**Đặt topK lớn để bù retrieval kém.** Nhiều chunk nhiễu làm prompt dài và tăng chi phí. Kiểm tra embedding, chunking, filter và reranking trước khi tăng số lượng.

**Dùng filter không khớp kiểu metadata.** Giá trị số, ngày hoặc boolean có thể bị so sánh như chuỗi. Chuẩn hóa schema và kiểm tra khả năng filter của backend.

**Tin filter do client gửi lên.** Người dùng có thể sửa tenant hoặc status để lấy dữ liệu ngoài quyền. Tạo filter từ security context đã xác thực.

**Thay filter trên retriever singleton theo từng request.** Request đồng thời có thể dùng nhầm filter. Dùng request context hoặc retriever riêng bất biến.

**Giả định mọi vector store hỗ trợ cùng biểu thức.** Backend có thể khác về toán tử, kiểu metadata, null handling và khả năng đẩy filter xuống index. Kiểm tra adapter cụ thể.

**Coi threshold và topK bảo đảm chất lượng câu trả lời.** Hai tham số chỉ điều khiển tập kết quả. Chất lượng còn phụ thuộc corpus, embedding, chunking, prompt và khả năng tổng hợp của ChatModel.

## Ghi nhớ

VectorStoreDocumentRetriever dùng vector store để tìm Document và có thể cấu hình bằng similarity threshold, topK cùng filter expression. Threshold đặt mức tương đồng tối thiểu, topK giới hạn số kết quả tối đa, còn filter giới hạn phạm vi metadata được tìm. Hãy xác minh semantics của adapter, chọn tham số bằng tập câu hỏi có nhãn và theo dõi recall, precision, độ trễ cùng token context. Với dữ liệu đa tenant, tạo filter từ security context và áp dụng trước khi Document được đưa vào prompt; không sửa trạng thái retriever dùng chung theo từng request.
