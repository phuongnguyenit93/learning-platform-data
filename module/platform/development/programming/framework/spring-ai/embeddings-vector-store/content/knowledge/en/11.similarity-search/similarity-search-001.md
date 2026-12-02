# Từ chuỗi truy vấn đến vector truy vấn và danh sách Document kết quả

Trong tìm kiếm ngữ nghĩa, người dùng nhập một câu hỏi bằng ngôn ngữ tự nhiên, nhưng VectorStore cần một biểu diễn có thể so sánh với các vector tài liệu đã lưu. Spring AI kết nối hai phía qua EmbeddingModel và VectorStore: câu hỏi được chuyển thành vector truy vấn, vector đó được dùng để tìm các vector gần nhất, rồi nội dung và metadata của những bản ghi phù hợp được trả về dưới dạng danh sách Document.

Luồng này là bước truy xuất cốt lõi của ứng dụng RAG. Chất lượng kết quả phụ thuộc vào cách tạo query embedding, tính tương thích với embedding tài liệu, metric, số lượng kết quả, ngưỡng tương đồng và metadata filter. Hiểu rõ từng bước giúp phân biệt lỗi embedding với lỗi cấu hình tìm kiếm hoặc lỗi dữ liệu trong kho.

Sau bài học, bạn có thể:

- Mô tả luồng từ câu hỏi văn bản đến vector truy vấn và danh sách Document.
- Giải thích vai trò của EmbeddingModel trong truy vấn similarity search.
- Sử dụng SearchRequest để cấu hình topK, similarity threshold và metadata filter.
- Hiểu cách VectorStore xếp hạng và trả kết quả.
- Phân biệt API tìm kiếm cấp cao nhận query text với API cấp thấp nhận vector.
- Xử lý trường hợp không có kết quả, kết quả không phù hợp và truy vấn cần giới hạn quyền truy cập.

## 1. Bức tranh tổng thể của một truy vấn

Trước khi tìm kiếm, hệ thống đã đọc tài liệu, chia chúng thành chunk, tạo embedding và lưu vector cùng nội dung/metadata vào VectorStore. Khi người dùng đặt câu hỏi, hệ thống thực hiện luồng ngược lại ở phía truy vấn:

1. Nhận chuỗi truy vấn và kiểm tra đầu vào.
2. Áp dụng tiền xử lý cần thiết cho câu hỏi.
3. Dùng EmbeddingModel tương thích để tạo query vector.
4. Tìm các vector gần query vector theo metric của VectorStore.
5. Áp dụng filter và giới hạn số kết quả.
6. Chuyển các bản ghi phù hợp thành Document.
7. Trả danh sách Document cho ứng dụng hoặc dùng làm context cho RAG.

~~~mermaid
flowchart TD
    A[Câu hỏi người dùng] --> B[Validate và chuẩn hóa query]
    B --> C[EmbeddingModel]
    C --> D[Query vector]
    D --> E[VectorStore similarity search]
    F[Document vectors và metadata đã lưu] --> E
    G[TopK, threshold, metadata filter] --> E
    E --> H[Danh sách Document]
    H --> I[Ứng dụng hoặc RAG context]
~~~

Query vector và các vector tài liệu phải thuộc cùng không gian embedding hoặc cặp encoder được thiết kế để tương thích. Cùng số chiều chưa đủ để bảo đảm điều đó. Nếu tài liệu được embedding bằng một model nhưng câu hỏi được embedding bằng model khác không tương thích, phép đo vẫn có thể chạy nhưng thứ hạng không còn đáng tin cậy.

## 2. Từ câu hỏi văn bản đến query vector

Người dùng thường nhập một câu hỏi như:

~~~text
Làm thế nào để giới hạn quyền truy cập tài liệu theo từng tenant?
~~~

EmbeddingModel chuyển câu hỏi thành một mảng số thực có số chiều do model quy định. Có thể gọi trực tiếp:

~~~java
float[] queryVector = embeddingModel.embed(
    "Làm thế nào để giới hạn quyền truy cập tài liệu theo từng tenant?"
);
~~~

Vector đầu ra không phải bản dịch từng từ của câu hỏi. Nó là biểu diễn được model học để giữ thông tin ngữ nghĩa trong không gian vector. Câu hỏi có cách diễn đạt khác nhưng cùng ý định có thể tạo ra các vector gần nhau.

### 2.1. Tiền xử lý query

Không nên tự động áp dụng mọi bước làm sạch của tài liệu lên câu hỏi. Query thường ngắn, có thể chứa mã lỗi, tên sản phẩm, tên API hoặc từ khóa chính xác mà người dùng muốn tìm.

Các bước thường hữu ích:

- Loại khoảng trắng ở đầu/cuối và kiểm tra chuỗi rỗng.
- Chuẩn hóa Unicode nếu pipeline tài liệu cũng dùng quy tắc tương ứng.
- Giữ nguyên tên riêng, mã định danh, dấu tiếng Việt và ký hiệu quan trọng.
- Áp dụng instruction hoặc task type cho query nếu model yêu cầu.
- Không tự ý xóa stop word hoặc đổi ngôn ngữ nếu model được huấn luyện để xử lý câu hỏi tự nhiên.

Query preprocessing cần nhất quán với embedding profile. Nếu document pipeline ghép title vào body hoặc thêm instruction riêng, query pipeline phải tuân theo cách dùng mà model quy định. Với mô hình retrieval bất đối xứng, query encoder có thể khác document encoder nhưng phải là cặp được huấn luyện để làm việc cùng nhau.

### 2.2. Kiểm tra query vector

Trước khi gửi vector xuống tầng tìm kiếm, hệ thống nên bảo đảm:

- Vector không null và có số chiều như embedding profile.
- Mọi thành phần là số hữu hạn, không chứa NaN hoặc vô cực.
- Cách chuẩn hóa phù hợp với model và metric.
- Model ID, revision và task type tương thích với vector tài liệu đã lưu.

Nếu model trả về vector có số chiều khác schema của collection, cần dừng truy vấn và ghi nhận lỗi cấu hình. Không nên cố cắt hoặc đệm số 0 để làm cho vector vừa kích thước vì phép biến đổi đó không tạo ra không gian embedding tương thích.

## 3. EmbeddingModel tham gia vào similarity search như thế nào?

Spring AI cung cấp hai cách nhìn về bước tạo query embedding.

**Cách cấp cao:** ứng dụng truyền chuỗi truy vấn vào VectorStore thông qua SearchRequest. VectorStore đã được cấu hình với EmbeddingModel sẽ tự tạo query embedding trước khi tìm kiếm. Đây là cách thông dụng và giúp ứng dụng không phải quản lý vector thủ công.

**Cách tách riêng:** ứng dụng gọi EmbeddingModel trực tiếp để nhận vector, phục vụ kiểm tra, logging số liệu, cache hoặc một API tìm kiếm cấp thấp của backend. Interface VectorStore tổng quát của Spring AI thường nhận query text trong SearchRequest; nó không yêu cầu ứng dụng truyền một mảng vector tùy ý vào phương thức similaritySearch.

Ví dụ đường cấp cao:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Cách giới hạn quyền truy cập theo tenant?")
    .topK(5)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Trong luồng này, VectorStore dùng embedding model được cấu hình cho nó để tạo vector truy vấn. Ứng dụng không cần gọi embeddingModel.embed(...) lần nữa cho cùng câu hỏi.

Ví dụ tách riêng để quan sát vector:

~~~java
float[] queryVector = embeddingModel.embed(question);
int dimensions = queryVector.length;
~~~

Việc tạo queryVector không tự động gửi vector đó vào VectorStore. Nếu cần tìm kiếm trực tiếp bằng vector, phải dùng API cấp thấp của backend hoặc abstraction cụ thể có hỗ trợ vector query. Cần bảo đảm đường truy vấn đó dùng đúng metric, filter và collection tương ứng.

## 4. SearchRequest: mô tả một yêu cầu tìm kiếm

SearchRequest gom câu hỏi và các tham số điều khiển truy xuất. Các thuộc tính thường dùng:

| Thuộc tính | Ý nghĩa | Tác động |
|---|---|---|
| query | Chuỗi truy vấn | Đầu vào để tạo query embedding |
| topK | Số kết quả tối đa cần lấy | Điều khiển kích thước tập kết quả |
| similarityThreshold | Ngưỡng tương đồng tối thiểu theo cách triển khai | Loại các kết quả có điểm dưới ngưỡng |
| filterExpression | Điều kiện lọc metadata | Giới hạn phạm vi tài liệu được xét |

Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .similarityThreshold(0.70)
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

Giá trị topK bằng 5 yêu cầu tối đa năm kết quả. Ngưỡng 0.70 chỉ là giá trị minh họa; không có một ngưỡng phù hợp cho mọi model, metric, backend và tập dữ liệu. Cần hiệu chỉnh dựa trên kết quả đánh giá.

### 4.1. Chọn topK

topK quyết định số Document tối đa mà bước retrieval trả về. topK thấp giảm lượng context, thời gian xử lý và chi phí ở các bước sau, nhưng có thể bỏ sót tài liệu liên quan. topK cao tăng khả năng thu thập bằng chứng, nhưng có thể đưa nhiều đoạn nhiễu hoặc trùng lặp vào prompt.

Một số điểm cần cân nhắc:

- Tài liệu ngắn, rõ ràng có thể cần ít kết quả.
- Câu hỏi nhiều phần có thể cần topK lớn hơn để thu thập đủ bằng chứng.
- Chunk overlap có thể khiến nhiều kết quả liền kề chứa nội dung gần giống nhau.
- Context window của ChatModel giới hạn tổng lượng nội dung có thể đưa vào.
- Reranker có thể nhận một tập ứng viên lớn hơn rồi sắp xếp lại.

Không nên tăng topK để bù cho embedding hoặc chunking kém chất lượng. Hãy xem xét các truy vấn thất bại và xác định nguyên nhân trước.

### 4.2. Similarity threshold

Threshold là điều kiện loại kết quả có độ tương đồng thấp hơn ngưỡng. Nó giúp hệ thống trả ít kết quả hơn khi không có tài liệu đủ liên quan, thay vì luôn lấy đủ topK dù điểm thấp.

Điểm số có thể là similarity hoặc giá trị được adapter chuyển đổi từ distance tùy backend. Hướng tối ưu và miền giá trị không nhất thiết giống nhau ở mọi implementation. Không so sánh trực tiếp điểm từ hai VectorStore hoặc hai metric khác nhau nếu chưa hiểu cách tính và chuẩn hóa điểm.

Nên hiệu chỉnh threshold bằng tập query có nhãn:

1. Thu thập các câu hỏi đại diện, gồm cả câu hỏi có đáp án và không có đáp án trong kho.
2. Ghi nhận điểm của kết quả đúng và sai.
3. Chọn ngưỡng cân bằng giữa bỏ sót và nhận nhầm.
4. Kiểm tra riêng theo loại câu hỏi, ngôn ngữ và tenant nếu phân bố dữ liệu khác nhau.
5. Theo dõi lại sau khi thay model, chunking, metric hoặc dữ liệu.

Threshold quá cao gây false negative: tài liệu đúng bị loại. Threshold quá thấp gây false positive: tài liệu không đủ liên quan vẫn được trả về. Với một số tác vụ, trả về danh sách rỗng tốt hơn đưa context sai vào LLM.

### 4.3. Metadata filter

Filter giới hạn tập vector được xét dựa trên metadata. Ví dụ, một ứng dụng nhiều tenant chỉ được tìm trong tài liệu của tenant hiện tại:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .filterExpression("tenant_id == 'tenant-42'")
    .build();
~~~

Biểu thức trên là ví dụ với giá trị tenant cố định. Trong ứng dụng thực tế, tenant phải lấy từ principal hoặc security context đã xác thực ở server. Không ghép trực tiếp chuỗi filter từ input người dùng; cần dùng builder/biểu thức có kiểu hoặc cơ chế escape phù hợp với VectorStore implementation.

Các filter thường gặp:

- tenant_id bằng một tenant cụ thể.
- document_type thuộc một nhóm cho phép.
- is_active bằng true.
- created_at nằm trong một khoảng thời gian.
- access_group hoặc visibility thỏa quyền của người dùng.

Filter expression và toán tử được hỗ trợ phụ thuộc backend. Cần kiểm tra kiểu metadata, cú pháp filter và index tương ứng. Filter sai cú pháp có thể gây lỗi; filter không được áp dụng đúng có thể dẫn đến trả dữ liệu ngoài phạm vi.

## 5. VectorStore tìm kiếm và xếp hạng kết quả

Sau khi có query vector, VectorStore so sánh nó với vector tài liệu trong collection hoặc index. Metric thường gặp:

- **Cosine similarity:** so sánh góc giữa hai vector; điểm lớn hơn thường biểu thị hướng gần nhau hơn.
- **Dot product / inner product:** tính tích vô hướng; chịu ảnh hưởng độ lớn nếu vector chưa chuẩn hóa.
- **Euclidean distance:** đo khoảng cách giữa hai điểm; khoảng cách nhỏ hơn biểu thị gần hơn.

Nếu cả vector tài liệu và query vector được chuẩn hóa L2, dot product bằng cosine similarity. Euclidean distance cũng cho cùng thứ tự xếp hạng với cosine trên các vector đơn vị, nhưng chiều sắp xếp ngược lại vì đây là khoảng cách.

Metric phải phù hợp với model embedding và cấu hình index. Khi dùng tìm kiếm ANN như HNSW hoặc IVFFlat, kết quả có thể là xấp xỉ để giảm thời gian truy vấn. Tham số index ảnh hưởng cân bằng giữa tốc độ, bộ nhớ và độ thu hồi ứng viên.

### Quy trình bên trong

~~~mermaid
flowchart TD
    A[Query vector] --> B[Áp dụng metadata filter]
    B --> C[Tìm nearest neighbors]
    C --> D[Tính điểm hoặc khoảng cách]
    D --> E[Sắp xếp kết quả]
    E --> F[Áp dụng threshold và topK]
    F --> G[Đọc nội dung và metadata]
    G --> H[List<Document>]
~~~

Thứ tự chính xác giữa filter, ANN search, threshold và topK phụ thuộc backend. Một số backend có pre-filter, post-filter hoặc chiến lược kết hợp. Khi filter rất chọn lọc, cách thực thi có thể ảnh hưởng mạnh đến recall và latency; cần kiểm tra query plan và tài liệu của backend.

## 6. Danh sách Document kết quả gồm những gì?

Spring AI trả kết quả similarity search dưới dạng List<Document>. Mỗi Document thường chứa:

- ID để nhận diện bản ghi.
- Text là nội dung chunk được truy xuất.
- Metadata như source, tenant, page, chunk index hoặc các trường nghiệp vụ.

Ứng dụng có thể dùng nội dung để tạo context, metadata để hiển thị nguồn hoặc truy vết về tài liệu gốc. Metadata cũng giúp loại bỏ kết quả trùng nguồn hoặc nhóm các chunk theo tài liệu cha.

Ví dụ duyệt kết quả:

~~~java
List<Document> results = vectorStore.similaritySearch(request);

for (Document document : results) {
    System.out.println("ID: " + document.getId());
    System.out.println("Text: " + document.getText());
    System.out.println("Metadata: " + document.getMetadata());
}
~~~

Trong môi trường production, không nên log toàn bộ text và metadata nếu chúng có thể chứa dữ liệu nhạy cảm. Có thể log document ID, source ID, score nếu response API cung cấp score, profile ID và thời gian truy vấn.

### 6.1. Score và metadata

Một số implementation có thể gắn điểm similarity hoặc distance vào metadata của Document, một số API/backend cung cấp score riêng trong kết quả tìm kiếm. Cách lưu score không đồng nhất giữa các VectorStore. Không giả định mọi Document đều có một key score giống nhau.

Nếu nghiệp vụ cần score để hiển thị hoặc quyết định, hãy kiểm tra hợp đồng của implementation cụ thể. Không tự thêm score giả định vào metadata gốc vì có thể ghi đè field nghiệp vụ hoặc làm lẫn lộn dữ liệu nguồn với dữ liệu phát sinh trong truy vấn.

### 6.2. Nhiều chunk từ cùng một tài liệu

Một câu hỏi có thể trả về nhiều chunk thuộc cùng một tài liệu. Có thể cần:

- Nhóm kết quả theo source_id.
- Loại các chunk trùng chính xác.
- Giữ chunk trước và sau để bổ sung ngữ cảnh.
- Giới hạn số chunk trên mỗi tài liệu.
- Sắp xếp lại bằng reranker.

Việc gộp chunk phải bảo toàn ranh giới nội dung và thứ tự. Không ghép các đoạn rời rạc thành một đoạn văn mới nếu không giữ metadata và vị trí nguồn.

## 7. Tạo dịch vụ tìm kiếm trong Spring

Một service có thể nhận VectorStore qua dependency injection và xây dựng SearchRequest cho mỗi câu hỏi:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        SearchRequest request = SearchRequest.builder()
            .query(question.strip())
            .topK(5)
            .similarityThreshold(0.70)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Ví dụ này dùng một threshold minh họa. Trong ứng dụng thật, nên đưa topK và threshold vào cấu hình theo use case hoặc embedding profile. Cần kiểm tra ngưỡng bằng tập đánh giá và không dùng chung một giá trị cho mọi loại query nếu chất lượng khác nhau.

### Dịch vụ có filter tenant

Khi ứng dụng nhiều tenant, có thể xây filter từ tenant đã được xác thực:

~~~java
public List<Document> searchForTenant(String question) {
    if (question == null || question.isBlank()) {
        throw new IllegalArgumentException("Question must not be blank");
    }

    SearchRequest request = SearchRequest.builder()
        .query(question.strip())
        .topK(5)
        .filterExpression("tenant_id == 'tenant-42'")
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

Giá trị tenant-42 trong ví dụ là hằng minh họa. Trong code production, lấy tenant từ security context đã xác thực và dựng biểu thức bằng API Filter.Expression có kiểu nếu implementation hỗ trợ, hoặc escape/validate theo đúng cú pháp filter của backend. Không nối trực tiếp một chuỗi tenant tùy ý vào filter và không nhận tenant từ query string hay body do người dùng tự khai báo.

## 8. Xử lý khi không có kết quả hoặc kết quả kém

Similarity search có thể trả danh sách rỗng vì:

- Query không liên quan tới nội dung đã lập chỉ mục.
- Threshold quá cao.
- Metadata filter quá chặt hoặc sai kiểu.
- Tài liệu chưa được ingestion hoặc bị loại trong pipeline.
- Query embedding không tương thích với embedding tài liệu.
- Index ANN hoặc cấu hình truy vấn làm bỏ sót ứng viên.

Không nên tự động bỏ filter quyền truy cập hoặc giảm threshold mạnh chỉ để ép có kết quả. Cần phân biệt “không có tài liệu phù hợp trong phạm vi được phép” với “truy vấn lỗi cấu hình”.

Một chính sách xử lý có thể gồm:

1. Nếu query rỗng, yêu cầu người dùng nhập câu hỏi hợp lệ.
2. Nếu không có kết quả, trả thông báo không tìm thấy tài liệu phù hợp.
3. Nếu có kết quả nhưng điểm thấp, không đưa context đó vào prompt hoặc đánh dấu độ tin cậy thấp.
4. Ghi nhận filter, topK, threshold, embedding profile và thời gian để điều tra.
5. Kiểm tra ingestion và query profile nếu nhiều truy vấn bất thường cùng lúc.

Với RAG, nên có quy tắc không trả lời dựa trên context rỗng hoặc không liên quan. Có thể yêu cầu LLM nêu rõ không đủ thông tin thay vì suy diễn.

## 9. Hiệu năng và tối ưu truy vấn

Độ trễ truy vấn bao gồm nhiều thành phần:

- Thời gian embedding câu hỏi.
- Thời gian tìm nearest neighbors.
- Chi phí áp dụng metadata filter.
- Thời gian đọc text và metadata từ kho.
- Xử lý hậu kỳ, deduplication hoặc reranking.

Các cách tối ưu:

- Giữ embedding model và client được tái sử dụng, tránh khởi tạo cho từng request.
- Đặt topK phù hợp với context budget.
- Tạo index ANN đúng metric và cấu hình workload.
- Tạo metadata index cho field filter thường xuyên nếu backend hỗ trợ.
- Cache query embedding cho truy vấn lặp khi phù hợp, với cache key chứa embedding profile.
- Đo latency riêng cho embedding và vector search.
- Theo dõi recall của ANN so với tìm kiếm chính xác trên tập kiểm tra.

Nếu dùng cache, cần cân nhắc quyền truy cập, tenant và nội dung query. Cache query vector có thể dùng chung giữa tenant nếu embedding model không phụ thuộc tenant, nhưng kết quả tìm kiếm phải áp dụng filter quyền truy cập riêng cho từng request. Không cache danh sách Document mà bỏ qua tenant hoặc access scope.

## 10. Đánh giá chất lượng similarity search

Một truy vấn chạy thành công không có nghĩa kết quả đúng. Hãy chuẩn bị tập query có nhãn tài liệu liên quan và đo chất lượng theo nhiều khía cạnh.

| Chỉ số | Ý nghĩa |
|---|---|
| Recall@k | Tỷ lệ tài liệu liên quan được tìm thấy trong top-k |
| Precision@k | Tỷ lệ kết quả top-k thực sự liên quan |
| MRR | Vị trí của kết quả liên quan đầu tiên |
| nDCG@k | Chất lượng thứ tự xếp hạng khi relevance có nhiều mức |
| Empty-result rate | Tỷ lệ truy vấn không có kết quả |
| Latency p50/p95/p99 | Thời gian phản hồi ở các percentile |

Đánh giá riêng các trường hợp:

- Câu hỏi diễn đạt lại hoặc dùng từ đồng nghĩa.
- Câu hỏi có tên sản phẩm, mã lỗi hoặc thuật ngữ chính xác.
- Câu hỏi tiếng Việt và truy vấn đa ngôn ngữ.
- Câu hỏi không có đáp án trong kho.
- Filter theo tenant, trạng thái, loại tài liệu và thời gian.
- Query ngắn, query dài và query nhiều ý.

Khi thay model, dimensions, chunking, metric hoặc index, chạy lại cùng tập đánh giá để so sánh. Không chỉ dựa vào một vài ví dụ thủ công.

## 11. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Query dùng model khác với tài liệu | Điểm similarity không còn đáng tin cậy | Dùng embedding profile tương thích |
| Tự embed query rồi lại truyền query text vào VectorStore | Có thể tạo embedding hai lần không cần thiết | Chọn một đường truy vấn rõ ràng |
| Cắt hoặc đệm vector để khớp số chiều | Vector không còn biểu diễn đúng không gian model | Kiểm tra dimensions và profile |
| topK quá thấp | Bỏ sót tài liệu liên quan | Đánh giá Recall@k và tăng có kiểm soát |
| topK quá cao | Context nhiều nhiễu và chi phí cao | Chọn topK theo context budget |
| Threshold không được hiệu chỉnh | Bỏ sót hoặc nhận nhầm tài liệu | Chọn ngưỡng từ tập query có nhãn |
| Filter lấy trực tiếp từ người dùng | Có thể truy cập sai tenant hoặc sai phạm vi | Xây filter từ security context phía server |
| Giả định score giống nhau giữa backend | So sánh và threshold sai | Xác minh score/distance semantics của implementation |
| Không xử lý danh sách rỗng | RAG có thể sinh câu trả lời thiếu căn cứ | Định nghĩa hành vi khi không có context |
| Cache kết quả không xét quyền | Có thể lộ Document giữa tenant | Đưa tenant/access scope vào cache key hoặc cache vector riêng |

## Ghi nhớ

- Similarity search chuyển câu hỏi thành query vector rồi tìm các vector tài liệu gần nhất.
- Với SearchRequest cấp cao, VectorStore dùng EmbeddingModel đã cấu hình để embedding query text.
- EmbeddingModel.embed(...) hữu ích khi cần vector trực tiếp; nó không tự gửi vector vào API VectorStore tổng quát.
- SearchRequest điều khiển query, topK, similarityThreshold và filterExpression.
- Metric, score và thứ tự xếp hạng phụ thuộc cấu hình VectorStore/backend.
- Kết quả thường là List<Document> chứa ID, text và metadata của các đoạn được truy xuất.
- Filter phân quyền phải được xây dựng từ danh tính đã xác thực ở server.
- Cần xử lý danh sách rỗng, hiệu chỉnh threshold và đánh giá bằng Recall@k, Precision@k, MRR, nDCG cùng latency.
- Khi thay model, chunking, metric hoặc index, cần đánh giá lại toàn bộ luồng truy vấn.
