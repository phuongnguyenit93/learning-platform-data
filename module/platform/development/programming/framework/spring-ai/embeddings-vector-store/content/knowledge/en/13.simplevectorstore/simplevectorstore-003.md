# Thực hiện thêm, tìm kiếm, lọc và xóa trên tập dữ liệu nhỏ

Spring AI cung cấp SimpleVectorStore như một triển khai VectorStore gọn nhẹ, lưu các Document và vector embedding trong bộ nhớ của tiến trình. Thành phần này phù hợp để học cách làm việc với vector, xây dựng demo, kiểm thử pipeline hoặc thử nghiệm retrieval trên một tập dữ liệu nhỏ.

Với SimpleVectorStore, ứng dụng có thể thêm Document, tìm kiếm theo mức tương đồng, lọc theo metadata và xóa bản ghi theo ID thông qua abstraction VectorStore. Các thao tác này là nền tảng của luồng truy xuất: dữ liệu được chuẩn bị thành Document, vector được tạo bằng EmbeddingModel, rồi VectorStore tìm những nội dung phù hợp với câu truy vấn.

Bài viết hướng dẫn khởi tạo SimpleVectorStore, thêm dữ liệu, thực hiện similarity search, kết hợp top-k và similarity threshold, lọc metadata, xóa dữ liệu, kiểm tra kết quả và xử lý các giới hạn khi dùng một vector store trong bộ nhớ.

## 1. SimpleVectorStore là gì?

SimpleVectorStore là một triển khai đơn giản của interface VectorStore trong Spring AI. Nó lưu các Document cùng embedding vector trong bộ nhớ ứng dụng và cung cấp các thao tác cơ bản:

- Thêm một hoặc nhiều Document.
- Tạo embedding cho nội dung thông qua EmbeddingModel được cấu hình.
- Tìm các Document gần với truy vấn theo vector similarity.
- Lọc kết quả theo metadata.
- Xóa Document theo ID.

Luồng dữ liệu cơ bản:

~~~text
                 Document
          nội dung + metadata + ID
                     |
                     v
               EmbeddingModel
                     |
                     v
               Embedding vector
                     |
                     v
               SimpleVectorStore
                     |
          +----------+----------+
          |          |          |
          v          v          v
        Add       Search      Delete
                     |
                     v
              Query embedding
                     |
                     v
             Similarity ranking
                     |
                     v
                Top-k results
~~~

SimpleVectorStore giúp tập trung vào cách sử dụng API và hiểu các khái niệm retrieval mà không cần dựng database vector riêng. Nó thường phù hợp với:

- Demo hoặc prototype có ít Document.
- Unit test và integration test cho tầng retrieval.
- Ví dụ giảng dạy về EmbeddingModel và VectorStore.
- Kiểm tra nhanh metadata filter và cách xếp hạng.
- Ứng dụng thử nghiệm chạy trong một tiến trình.

Khi dữ liệu tăng, cần nhiều instance ứng dụng cùng truy cập, hoặc yêu cầu lưu trữ bền vững, khả năng mở rộng và vận hành production, nên đánh giá một VectorStore dựa trên database hoặc dịch vụ chuyên dụng như PGvector.

## 2. SimpleVectorStore hoạt động cùng EmbeddingModel

EmbeddingModel chuyển văn bản thành một vector số. VectorStore dùng vector đó để so sánh nội dung tài liệu với câu truy vấn.

Ví dụ, người dùng hỏi:

~~~text
Làm thế nào để tìm tài liệu bằng ý nghĩa của câu hỏi?
~~~

Ứng dụng tạo query embedding cho câu hỏi, sau đó so sánh với vector của các Document đã lưu. Tài liệu nói về semantic search có thể được tìm thấy dù không lặp lại nguyên văn câu hỏi.

SimpleVectorStore không tự định nghĩa ngữ nghĩa của văn bản. Chất lượng kết quả phụ thuộc vào:

- EmbeddingModel và phiên bản model.
- Ngôn ngữ, miền dữ liệu và nội dung được đưa vào embedding.
- Cách chia chunk và chuẩn hóa tài liệu.
- Metadata và filter được sử dụng.
- Metric và cấu hình tìm kiếm của implementation.

Document embedding và query embedding phải được tạo trong cùng một không gian vector tương thích. Không được thêm vector từ một model rồi tìm kiếm bằng vector của model khác chỉ vì cả hai có cùng số chiều.

## 3. Khởi tạo SimpleVectorStore

Trong ứng dụng Spring AI, có thể khởi tạo SimpleVectorStore từ một EmbeddingModel.

Ví dụ cấu hình bean:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class VectorStoreConfiguration {

    @Bean
    SimpleVectorStore simpleVectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
~~~

Spring quản lý EmbeddingModel thông qua provider integration đã được cấu hình. SimpleVectorStore nhận model này để tạo vector khi thêm tài liệu và xử lý vector truy vấn khi tìm kiếm.

Trong tầng nghiệp vụ, có thể inject abstraction VectorStore để giảm phụ thuộc vào implementation cụ thể:

~~~java
@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }
}
~~~

Nếu ứng dụng khai báo nhiều bean VectorStore, cần dùng qualifier hoặc cấu hình bean phù hợp để Spring biết implementation nào cần inject.

Tên package, builder và cách cấu hình provider cần đối chiếu với phiên bản Spring AI mà dự án đang quản lý. Các ví dụ trong bài thể hiện API phổ biến; một số chi tiết có thể thay đổi giữa các release.

## 4. Chuẩn bị Document trước khi thêm

VectorStore làm việc với Document. Một Document thường chứa:

- Nội dung văn bản để tạo embedding.
- Metadata mô tả nguồn, loại tài liệu hoặc ngữ cảnh.
- ID để tham chiếu và xóa bản ghi.

Ví dụ tạo Document:

~~~java
import java.util.Map;
import org.springframework.ai.document.Document;

Document guide = new Document(
    "Spring AI cung cấp EmbeddingModel để chuyển văn bản thành vector.",
    Map.of(
        "source", "spring-ai-guide.md",
        "category", "embedding",
        "language", "vi"
    )
);
~~~

Document có thể được tạo từ TextReader, MarkdownDocumentReader, PDF reader hoặc một nguồn dữ liệu khác. Trong ví dụ này, nội dung được tạo trực tiếp để tập trung vào thao tác của SimpleVectorStore.

### 4.1. Metadata có vai trò gì?

Metadata không phải nội dung chính được embedding trong mọi trường hợp. Nó mô tả Document và có thể được dùng để lọc kết quả.

Ví dụ:

| Metadata | Giá trị | Mục đích |
|---|---|---|
| source | spring-ai-guide.md | Truy vết file nguồn |
| category | embedding | Phân loại nội dung |
| language | vi | Lọc theo ngôn ngữ |
| version | 1.x | Chọn phiên bản tài liệu |
| tenantId | tenant-01 | Phạm vi dữ liệu |
| status | active | Loại tài liệu không còn hiệu lực |

Chỉ đưa metadata cần thiết vào Document. Các trường dùng cho filter cần có kiểu dữ liệu và cách đặt tên nhất quán.

Nếu metadata ảnh hưởng đến phân quyền, không được tin giá trị do người dùng tự gửi. Ứng dụng phải gán hoặc xác minh thuộc tính quyền truy cập từ nguồn đáng tin cậy và áp dụng kiểm tra authorization ở tầng truy vấn.

## 5. Thêm Document vào SimpleVectorStore

Thao tác thêm thường dùng phương thức add với một danh sách Document:

~~~java
List<Document> documents = List.of(
    new Document(
        "EmbeddingModel chuyển văn bản thành vector số.",
        Map.of("category", "embedding", "language", "vi")
    ),
    new Document(
        "VectorStore lưu Document và hỗ trợ tìm kiếm tương đồng.",
        Map.of("category", "vector-store", "language", "vi")
    ),
    new Document(
        "PGvector lưu embedding trong PostgreSQL và hỗ trợ truy vấn vector.",
        Map.of("category", "database", "language", "vi")
    )
);

vectorStore.add(documents);
~~~

Trong quá trình add, VectorStore sử dụng EmbeddingModel đã cấu hình để tạo embedding cho các Document rồi lưu chúng cùng metadata và ID.

Một số lưu ý:

- Truyền một danh sách có kích thước vừa phải thay vì nạp corpus rất lớn trong một lần.
- Nội dung rỗng hoặc chỉ có ký tự không hữu ích nên được kiểm tra trước khi thêm.
- Đảm bảo Document giữ metadata nguồn cần thiết cho citation và quản lý.
- Không trộn Document được tạo bởi các model embedding không tương thích vào cùng một không gian tìm kiếm.
- Xử lý exception từ provider hoặc storage layer để biết thao tác nào thất bại.

### 5.1. Thêm một Document

Nếu chỉ có một Document, có thể dùng danh sách một phần tử:

~~~java
Document document = new Document(
    "SimpleVectorStore phù hợp với tập dữ liệu nhỏ và demo.",
    Map.of(
        "category", "simple-vector-store",
        "language", "vi"
    )
);

vectorStore.add(List.of(document));
~~~

API VectorStore nhận danh sách Document để dùng chung cho các implementation. Dù chỉ thêm một tài liệu, vẫn có thể gọi add với List chứa một phần tử.

### 5.2. Ghi nhận ID sau khi thêm

Mỗi Document có một ID. Nếu ứng dụng cần xóa một bản ghi sau này, hãy giữ ID của Document hoặc lưu ID đó vào bảng quản lý nguồn.

Ví dụ:

~~~java
Document document = new Document(
    "Hướng dẫn tìm kiếm bằng vector similarity.",
    Map.of("category", "search")
);

String documentId = document.getId();

vectorStore.add(List.of(document));

// Lưu documentId cùng sourceId vào hệ thống quản lý ingestion.
~~~

Cần kiểm tra API ID của phiên bản đang dùng. Nếu ứng dụng tự gán ID, hãy sử dụng ID ổn định theo source/version/chunk để hỗ trợ retry và đồng bộ. Không giả định rằng mỗi lần gọi add với nội dung giống nhau sẽ tự động ghi đè bản cũ.

### 5.3. Thêm dữ liệu theo lô nhỏ

Dù SimpleVectorStore dành cho tập dữ liệu nhỏ, nên tổ chức dữ liệu thành các nhóm vừa phải:

~~~java
for (List<Document> batch : batches) {
    vectorStore.add(batch);
}
~~~

Cách chia batch giúp kiểm soát bộ nhớ và dễ xử lý lỗi hơn. Tuy nhiên, SimpleVectorStore vẫn giữ dữ liệu trong bộ nhớ tiến trình; chia batch không biến nó thành một kho lưu trữ có khả năng mở rộng vô hạn.

## 6. Tìm kiếm tương đồng bằng similaritySearch

Sau khi thêm Document, có thể tìm nội dung liên quan bằng similarity search.

Ví dụ đơn giản:

~~~java
List<Document> results =
    vectorStore.similaritySearch("Làm thế nào để tạo embedding?");
~~~

VectorStore tạo query embedding bằng EmbeddingModel, so sánh với các vector đã lưu và trả về các Document phù hợp theo thứ tự xếp hạng của implementation.

Kết quả là danh sách Document, trong đó nội dung và metadata giúp ứng dụng hiển thị hoặc đưa vào context của RAG.

### 6.1. Tìm kiếm với SearchRequest

Để kiểm soát số lượng kết quả và điều kiện tìm kiếm, dùng SearchRequest:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
    .query("Cách tìm tài liệu bằng ý nghĩa của câu hỏi")
    .topK(5)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Các tùy chọn thường dùng:

| Tùy chọn | Ý nghĩa |
|---|---|
| query | Câu truy vấn văn bản |
| topK | Số kết quả tối đa muốn lấy |
| similarityThreshold | Ngưỡng similarity tối thiểu |
| filterExpression | Điều kiện lọc theo metadata |

Cấu hình chính xác phụ thuộc API của phiên bản Spring AI và implementation VectorStore.

### 6.2. Hiển thị kết quả

Có thể duyệt kết quả và đọc nội dung cùng metadata:

~~~java
for (Document result : results) {
    System.out.println("ID: " + result.getId());
    System.out.println("Text: " + result.getText());
    System.out.println("Metadata: " + result.getMetadata());
}
~~~

Trong ứng dụng thực tế, nên chuyển kết quả thành DTO của tầng API thay vì trả trực tiếp toàn bộ object nội bộ. Có thể hiển thị tiêu đề, trích đoạn, source, page hoặc section tùy dữ liệu đã lưu.

Không nên ghi toàn bộ nội dung nhạy cảm vào log khi debug kết quả tìm kiếm.

## 7. Điều chỉnh top-k

Top-k xác định số lượng kết quả tối đa được trả về. Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Cấu hình VectorStore trong Spring AI")
    .topK(3)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Nếu top-k bằng 3, hệ thống lấy tối đa ba kết quả. Số kết quả thực tế có thể ít hơn nếu không có đủ bản ghi phù hợp hoặc filter/threshold loại bỏ phần còn lại.

### 7.1. Top-k nhỏ

Ưu điểm:

- Context ngắn hơn.
- Ít nội dung thừa.
- Giảm lượng dữ liệu phải xử lý ở bước sau.
- Phù hợp với câu hỏi hẹp hoặc giao diện chỉ hiển thị một vài kết quả.

Rủi ro:

- Có thể bỏ sót bằng chứng bổ sung.
- Câu hỏi nhiều khía cạnh có thể cần nhiều tài liệu.
- Một kết quả sai ở vị trí đầu có thể ảnh hưởng mạnh đến câu trả lời.

### 7.2. Top-k lớn

Ưu điểm:

- Tăng khả năng lấy được nhiều đoạn liên quan.
- Có thêm ngữ cảnh cho câu hỏi phức tạp.
- Hữu ích khi kết hợp reranking hoặc lọc ở tầng ứng dụng.

Rủi ro:

- Nhiều kết quả có thể không liên quan.
- Context RAG dài hơn và tốn token.
- Có thể có các đoạn gần trùng hoặc cùng tài liệu.
- Tăng thời gian xử lý hậu truy xuất.

Không nên chọn top-k theo một giá trị cố định cho mọi câu hỏi. Hãy đo Recall@k, Precision@k và chất lượng câu trả lời trên tập query đại diện.

## 8. Sử dụng similarity threshold

Top-k giới hạn số lượng kết quả; similarity threshold giới hạn mức độ phù hợp tối thiểu.

Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Tài liệu về tạo embedding")
    .topK(10)
    .similarityThreshold(0.75)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Ngưỡng 0.75 chỉ là giá trị minh họa. Không có một threshold phù hợp cho mọi embedding model, metric, corpus hoặc VectorStore.

Nếu threshold quá cao:

- Có thể không trả về kết quả dù vẫn có tài liệu hữu ích.
- Recall giảm.
- Các câu hỏi diễn đạt khác với tài liệu dễ bị bỏ sót.

Nếu threshold quá thấp:

- Có thể trả về nhiều kết quả nhiễu.
- Precision giảm.
- Context chứa nhiều nội dung không cần thiết.

### 8.1. Phân biệt top-k và threshold

| Cấu hình | Tác dụng |
|---|---|
| topK = 5, không đặt threshold | Lấy tối đa năm kết quả theo thứ hạng |
| topK = 10, threshold cao | Chỉ lấy kết quả đạt ngưỡng, tối đa mười |
| topK = 3, threshold thấp | Lấy tối đa ba kết quả, kể cả kết quả có mức tương đồng thấp hơn |
| topK = 10, threshold phù hợp | Cân bằng số lượng và mức liên quan theo dữ liệu đánh giá |

Similarity score hoặc distance có thể được biểu diễn khác nhau tùy backend. Không nên so sánh trực tiếp threshold của hai VectorStore hoặc mang threshold cũ sang model embedding mới mà chưa hiệu chỉnh.

### 8.2. Hiệu chỉnh threshold

Có thể thực hiện:

1. Chuẩn bị tập query có tài liệu liên quan đã gán nhãn.
2. Chạy tìm kiếm với nhiều ngưỡng.
3. Tính Precision@k và Recall@k.
4. Kiểm tra các query bị trả về rỗng.
5. Đọc thủ công các trường hợp false positive và false negative.
6. Chọn ngưỡng phù hợp với mục tiêu ứng dụng.

Với câu hỏi cần tránh bỏ sót bằng chứng, có thể ưu tiên Recall. Với giao diện hiển thị kết quả ngắn hoặc context có ngân sách thấp, có thể ưu tiên Precision cao hơn.

## 9. Lọc kết quả theo metadata

Metadata filter giúp giới hạn tìm kiếm trong một tập con của Document. Điều này hữu ích khi ứng dụng có nhiều loại tài liệu, ngôn ngữ, phiên bản hoặc nhóm dữ liệu.

Ví dụ, chỉ tìm trong tài liệu tiếng Việt thuộc nhóm embedding:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Cách tạo vector từ văn bản")
    .topK(5)
    .filterExpression("category == 'embedding' && language == 'vi'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Filter expression thường hỗ trợ các phép so sánh và kết hợp điều kiện, nhưng cú pháp và khả năng hỗ trợ toán tử phụ thuộc Spring AI cùng VectorStore implementation.

### 9.1. Các kiểu filter thường gặp

| Nhu cầu | Ví dụ biểu thức |
|---|---|
| Bằng một giá trị | category == 'embedding' |
| Kết hợp điều kiện | category == 'guide' && language == 'vi' |
| Khác giá trị | status != 'archived' |
| So sánh số | year >= 2024 |
| Kết hợp nhiều nhóm | language == 'vi' || language == 'en' |

Hãy đối chiếu cú pháp filter với phiên bản Spring AI đang dùng. Kiểu dữ liệu trong metadata cần tương thích với toán tử: số nên được lưu dưới dạng số, ngày nên được chuẩn hóa theo một định dạng thống nhất và giá trị chuỗi cần thống nhất cách viết.

### 9.2. Filter theo phiên bản

Trong kho tài liệu kỹ thuật, cùng một chủ đề có thể có nhiều phiên bản:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Cấu hình SimpleVectorStore")
    .topK(5)
    .filterExpression("version == '1.x' && status == 'active'")
    .build();
~~~

Filter giúp giới hạn kết quả theo phiên bản và trạng thái. Nếu tài liệu có thời gian hiệu lực, nên lưu các trường ngày bắt đầu/kết thúc và xác định điều kiện phù hợp với thời điểm truy vấn.

### 9.3. Filter theo tenant và quyền truy cập

Ví dụ về phạm vi tenant:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(userQuery)
    .topK(5)
    .filterExpression("tenantId == 'tenant-01'")
    .build();
~~~

Giá trị tenant phải được lấy từ security context hoặc danh tính đã xác thực. Không dùng tenantId do client tự gửi mà không kiểm tra.

Metadata filter là một phần của retrieval. Nó không thay thế authorization. Ứng dụng cần bảo đảm người dùng chỉ có thể truy cập tài liệu trong phạm vi được phép, kể cả khi gọi API search trực tiếp.

### 9.4. Filter trước hay sau similarity?

Về mặt chức năng, ứng dụng muốn nhận những kết quả vừa phù hợp ngữ nghĩa vừa thỏa điều kiện metadata. Cách implementation thực hiện filter trước, trong hoặc sau bước tìm kiếm có thể khác nhau.

Với tập dữ liệu nhỏ, khác biệt hiệu năng có thể không đáng kể. Tuy nhiên, vẫn cần kiểm tra:

- Filter có được hỗ trợ đầy đủ không?
- Trường metadata có đúng kiểu dữ liệu không?
- Kết quả sau filter có đủ top-k không?
- Filter có giữ đúng ranh giới tenant và version không?
- Cú pháp expression có được validate trước khi chạy không?

Không nên nối trực tiếp chuỗi filter do người dùng gửi vào SearchRequest. Hãy xây dựng expression từ các trường cho phép và giá trị đã được kiểm tra.

## 10. Xóa Document khỏi SimpleVectorStore

Khi tài liệu bị xóa, hết hiệu lực hoặc cần thay thế, ứng dụng có thể xóa theo ID:

~~~java
vectorStore.delete(List.of(documentId));
~~~

Phương thức delete nhận danh sách ID. Có thể xóa một hoặc nhiều Document:

~~~java
List<String> idsToDelete = List.of(
    "document-id-001",
    "document-id-002"
);

vectorStore.delete(idsToDelete);
~~~

ID phải là ID của Document đã được lưu. Vì vậy, khi ingest cần lưu quan hệ giữa source ID, chunk ID và Document ID.

### 10.1. Xóa theo nguồn tài liệu

Một tài liệu gốc có thể được chia thành nhiều chunk. Khi xóa nguồn, cần tìm tất cả ID chunk thuộc tài liệu đó rồi gửi danh sách ID cần xóa.

Ví dụ luồng xử lý:

~~~text
sourceId
   |
   v
Tra cứu danh sách chunk ID
   |
   v
Kiểm tra phạm vi và phiên bản
   |
   v
vectorStore.delete(chunkIds)
   |
   v
Cập nhật trạng thái nguồn
~~~

VectorStore không nhất thiết biết quan hệ giữa một file nguồn và các chunk của file đó. Ứng dụng cần giữ metadata hoặc bảng mapping để xóa đúng toàn bộ dữ liệu liên quan.

### 10.2. Xóa rồi thêm lại khi tài liệu thay đổi

Nếu nội dung tài liệu thay đổi, không nên chỉ thêm các chunk mới rồi để các chunk cũ tồn tại. Retrieval có thể trả cả nội dung cũ và mới.

Một quy trình thay thế:

1. Đọc phiên bản nguồn mới.
2. Tạo chunk và ID cho phiên bản mới.
3. Ghi dữ liệu mới vào vùng hoặc collection mới nếu cần chuyển đổi an toàn.
4. Xác minh dữ liệu mới có thể truy xuất.
5. Xóa các chunk thuộc phiên bản cũ.
6. Cập nhật trạng thái tài liệu.

Với SimpleVectorStore dùng trong demo, có thể thực hiện xóa ID cũ rồi thêm lại. Với ứng dụng cần tính nhất quán cao, nên thiết kế versioning và quy trình chuyển đổi có thể rollback.

### 10.3. Xóa không đồng nghĩa với xóa nguồn gốc

Xóa vector khỏi SimpleVectorStore không tự động xóa file gốc hoặc bản ghi trong hệ thống quản lý tài liệu. Cần xác định rõ thao tác xóa đang áp dụng cho:

- Document/vector trong VectorStore.
- Bản ghi metadata quản lý ingestion.
- File nguồn trong object storage hoặc filesystem.
- Cache hoặc bản sao ở hệ thống khác.

Các thao tác này có thể có vòng đời và quyền hạn khác nhau.

## 11. Ví dụ hoàn chỉnh: thêm, tìm, lọc và xóa

Ví dụ dưới đây minh họa service sử dụng VectorStore abstraction. Document được tạo với metadata để có thể lọc và ID được giữ lại để xóa.

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SimpleKnowledgeService {

    private final VectorStore vectorStore;

    public SimpleKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public String addGuide() {
        Document document = new Document(
            "SimpleVectorStore hỗ trợ thêm Document và tìm kiếm "
                + "theo mức tương đồng vector.",
            Map.of(
                "category", "simple-vector-store",
                "language", "vi",
                "status", "active"
            )
        );

        String id = document.getId();
        vectorStore.add(List.of(document));

        return id;
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .similarityThreshold(0.65)
            .filterExpression(
                "category == 'simple-vector-store' && status == 'active'"
            )
            .build();

        return vectorStore.similaritySearch(request);
    }

    public void delete(String documentId) {
        vectorStore.delete(List.of(documentId));
    }
}
~~~

Trình tự sử dụng:

1. Gọi addGuide để tạo Document và thêm vào VectorStore.
2. Giữ lại ID được trả về.
3. Gọi search với câu hỏi và filter metadata.
4. Đọc nội dung và metadata của các kết quả.
5. Gọi delete với ID đã lưu khi cần loại bỏ Document.

Threshold trong ví dụ là giá trị minh họa. Cần điều chỉnh theo model, dữ liệu và kết quả benchmark.

Trong hệ thống có nhiều Document, nên tách service quản lý nguồn và service tìm kiếm. Không nên chỉ lưu ID trong bộ nhớ của controller vì ID cần tồn tại đủ lâu để xóa hoặc cập nhật sau khi ứng dụng khởi động lại.

## 12. Kiểm tra kết quả sau mỗi thao tác

Một demo tốt nên kiểm tra hành vi thay vì chỉ xác nhận phương thức không ném exception.

### 12.1. Sau khi thêm

- Số Document dự kiến đã được thêm.
- Metadata có đúng giá trị.
- ID đã được lưu vào nơi quản lý.
- Embedding model tạo vector thành công.
- Không có lỗi hoặc batch bị bỏ sót.

### 12.2. Sau khi tìm kiếm

- Query đúng ngôn ngữ và nội dung thử nghiệm.
- Kết quả đầu có liên quan.
- Top-k không vượt giới hạn.
- Threshold loại các kết quả quá thấp theo cấu hình.
- Filter chỉ trả về Document đúng điều kiện.
- Metadata nguồn đủ để hiển thị hoặc trích dẫn.

### 12.3. Sau khi xóa

- ID được yêu cầu xóa đã được gửi đến VectorStore.
- Tìm lại bằng truy vấn liên quan không còn trả về bản ghi đã xóa.
- Các Document khác vẫn có thể tìm thấy.
- Mapping nguồn và trạng thái ingestion được cập nhật nhất quán.

Không nên kiểm tra xóa chỉ bằng cách tìm lại cùng câu truy vấn rồi kết luận ngay. Kết quả có thể vẫn chứa một Document khác có nội dung tương tự. Nếu cần xác minh chính xác, hãy kiểm tra theo ID hoặc trạng thái trong lớp quản lý dữ liệu phù hợp.

## 13. Vòng đời và giới hạn của SimpleVectorStore

SimpleVectorStore lưu dữ liệu trong bộ nhớ của tiến trình. Điều này làm cho việc bắt đầu sử dụng đơn giản, nhưng có những giới hạn rõ ràng:

- Dữ liệu trong bộ nhớ không tự chia sẻ giữa nhiều instance ứng dụng.
- Khởi động lại tiến trình có thể làm mất dữ liệu nếu không có cơ chế snapshot/persistence được cấu hình và quản lý.
- Heap bị giới hạn bởi tài nguyên của JVM.
- Khi số vector tăng, thời gian tìm kiếm và bộ nhớ có thể không còn phù hợp.
- Không cung cấp đầy đủ các đặc tính vận hành của database chuyên dụng như backup, replication, transaction và quản trị chỉ mục.
- Khó phối hợp cập nhật đồng thời từ nhiều tiến trình độc lập.

Một số phiên bản hoặc cách cấu hình có thể cung cấp cơ chế lưu/khôi phục snapshot ra file. Nếu sử dụng, cần kiểm tra API và giới hạn của phiên bản đang chạy. Snapshot file không tự tạo ra khả năng truy cập đa instance, transaction phân tán, backup nhất quán hoặc cơ chế HA.

### 13.1. Khi nào nên dùng SimpleVectorStore?

Phù hợp khi:

- Tập dữ liệu nhỏ và có giới hạn rõ ràng.
- Dữ liệu chỉ cần tồn tại trong vòng đời một tiến trình thử nghiệm.
- Cần kiểm thử thao tác add/search/filter/delete.
- Muốn minh họa pipeline Spring AI trước khi tích hợp database.
- Không yêu cầu nhiều instance cùng chia sẻ một kho vector.

### 13.2. Khi nào nên chuyển sang VectorStore khác?

Cân nhắc chuyển khi:

- Corpus tăng nhanh hoặc vượt ngân sách heap.
- Ứng dụng cần lưu dữ liệu bền vững.
- Nhiều instance cần truy cập cùng một index.
- Cần backup, replication, monitoring và quản trị dữ liệu.
- Cần metadata filter hoặc ANN index tối ưu ở quy mô lớn.
- Cần cập nhật và xóa dữ liệu với yêu cầu nhất quán cao.

Spring AI cung cấp abstraction VectorStore để ứng dụng có thể thay implementation. Tuy nhiên, việc đổi backend vẫn cần kiểm tra dimension, metric, filter expression, semantics delete/upsert, cấu hình index và chất lượng retrieval. Không nên giả định mọi VectorStore có hành vi giống nhau hoàn toàn.

## 14. Những lỗi thường gặp

### 14.1. Chưa cấu hình EmbeddingModel

SimpleVectorStore cần EmbeddingModel để tạo vector. Nếu provider chưa được cấu hình hoặc bean không được tạo, thao tác add/search có thể thất bại.

Hãy kiểm tra provider starter, API key, endpoint và cấu hình model của phiên bản Spring AI đang sử dụng.

### 14.2. Vector dimension không tương thích

Nếu Document embedding và query embedding được tạo bởi các model hoặc cấu hình khác nhau, kết quả so sánh không đáng tin cậy. Với vector store có schema cố định, dimension không khớp còn có thể gây lỗi ghi hoặc tìm kiếm.

Giữ cùng model ID/version và cấu hình embedding cho cả quá trình tạo chỉ mục lẫn query.

### 14.3. Filter expression sai cú pháp

Filter có thể không chạy nếu:

- Tên metadata không tồn tại.
- Chuỗi không được đặt trong dấu nháy phù hợp.
- Giá trị số bị lưu thành chuỗi.
- Dùng toán tử không được implementation hỗ trợ.
- Tên field khác nhau giữa các Document.

Hãy thử filter đơn giản trước, sau đó thêm từng điều kiện và kiểm tra kết quả.

### 14.4. Threshold quá cao

Nếu không có kết quả, chưa chắc VectorStore không chứa tài liệu liên quan. Threshold có thể quá nghiêm ngặt hoặc cách diễn đạt truy vấn khác với dữ liệu.

Hãy xem score/ranking theo khả năng API cung cấp, thử ngưỡng thấp hơn trong môi trường đánh giá và kiểm tra lại tập query.

### 14.5. Xóa sai ID

Nếu ứng dụng không lưu Document ID sau khi add, có thể không biết cần xóa bản ghi nào. Hãy duy trì mapping source ID, version, chunk index và vector ID.

### 14.6. Dữ liệu bị mất sau khi khởi động lại

Đây là giới hạn cần dự kiến khi dùng store trong bộ nhớ. Nếu dữ liệu phải tồn tại lâu dài, cần chọn cơ chế persistence được hỗ trợ hoặc chuyển sang database vector phù hợp.

### 14.7. Dùng SimpleVectorStore cho corpus quá lớn

Khi số vector tăng, chi phí bộ nhớ và tìm kiếm có thể vượt nhu cầu ban đầu. Hãy đo số Document, heap, latency và throughput thay vì chỉ dựa vào việc demo chạy thành công với vài chục bản ghi.

## 15. Bài thực hành

Có thể tự kiểm tra bằng một tập tài liệu nhỏ gồm năm Document:

| ID logic | Nội dung | Metadata |
|---|---|---|
| A | Giới thiệu EmbeddingModel | category=embedding, language=vi |
| B | Cách tạo vector từ văn bản | category=embedding, language=vi |
| C | Giới thiệu VectorStore | category=vector-store, language=vi |
| D | Hướng dẫn PGvector | category=database, language=vi |
| E | Embedding model overview | category=embedding, language=en |

Thực hiện các thao tác:

1. Thêm cả năm Document vào SimpleVectorStore.
2. Tìm kiếm với câu hỏi “Làm thế nào để tạo embedding?” và top-k bằng 3.
3. Thêm filter chỉ lấy category=embedding.
4. Thêm điều kiện language=vi.
5. Thử một threshold cao hơn và quan sát số kết quả.
6. Lưu ID của Document B rồi xóa Document đó.
7. Chạy lại truy vấn và xác minh Document B không còn trong store.
8. Kiểm tra các Document A, C, D và E vẫn có thể được tìm thấy khi điều kiện phù hợp.

Khi làm bài thực hành, nên ghi lại query, top-k, threshold, filter và danh sách ID trả về. Điều này giúp so sánh các lần thay đổi cấu hình và hiểu vì sao kết quả khác nhau.

## 16. Checklist sử dụng SimpleVectorStore

- [ ] Đã cấu hình EmbeddingModel và provider cần thiết.
- [ ] SimpleVectorStore được tạo với EmbeddingModel tương thích.
- [ ] Document có nội dung hợp lệ và metadata nhất quán.
- [ ] ID của Document được lưu nếu cần cập nhật hoặc xóa.
- [ ] Đã thêm Document bằng VectorStore.add().
- [ ] Đã thử similarity search với câu truy vấn đại diện.
- [ ] Đã chọn top-k theo mục tiêu retrieval.
- [ ] Đã hiệu chỉnh similarity threshold bằng tập query.
- [ ] Metadata filter dùng đúng tên field và kiểu dữ liệu.
- [ ] Filter tenant/ACL lấy từ ngữ cảnh xác thực đáng tin cậy.
- [ ] Đã xóa Document bằng đúng ID.
- [ ] Đã xác minh kết quả sau khi xóa.
- [ ] Đã tính đến việc dữ liệu trong bộ nhớ có thể mất khi tiến trình dừng.
- [ ] Đã xác định giới hạn số vector và heap.
- [ ] Đã có tiêu chí chuyển sang VectorStore bền vững khi dữ liệu tăng.

## 17. Ghi nhớ

- SimpleVectorStore là triển khai VectorStore gọn nhẹ, lưu Document và vector trong bộ nhớ, phù hợp với demo, thử nghiệm và tập dữ liệu nhỏ.
- EmbeddingModel tạo vector cho Document và truy vấn; hai phía phải dùng cùng không gian embedding tương thích.
- Dùng VectorStore.add() để thêm một danh sách Document; lưu ID để quản lý vòng đời bản ghi.
- Dùng similaritySearch() và SearchRequest để tìm kiếm, giới hạn top-k và đặt similarity threshold.
- Top-k quyết định số kết quả tối đa; threshold loại các kết quả không đạt mức phù hợp đã chọn.
- Metadata filter giới hạn kết quả theo category, language, version hoặc tenant; cú pháp và khả năng hỗ trợ phụ thuộc phiên bản/implementation.
- Dùng VectorStore.delete() với danh sách ID để xóa Document; ứng dụng cần quản lý quan hệ giữa nguồn và các chunk.
- Không dùng metadata filter như sự thay thế cho authorization.
- Dữ liệu trong SimpleVectorStore gắn với vòng đời tiến trình; snapshot nếu có cần được quản lý riêng và không thay thế database production.
- Khi cần lưu trữ bền vững, chia sẻ nhiều instance, backup hoặc mở rộng corpus, hãy đánh giá một VectorStore dựa trên database như PGvector.

