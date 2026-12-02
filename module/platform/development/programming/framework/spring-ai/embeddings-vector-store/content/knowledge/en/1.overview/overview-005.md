# Luồng tổng thể: tài liệu → chia đoạn → tạo embeddings → lưu trữ → truy xuất

Một ứng dụng tìm kiếm ngữ nghĩa thường có hai luồng chạy song song theo thời gian: **nạp dữ liệu** và **truy vấn dữ liệu**. Luồng nạp biến tài liệu nguồn thành các đoạn văn bản có vector đại diện rồi lưu chúng vào vector store. Luồng truy vấn biến câu hỏi thành vector, tìm các đoạn gần nhất trong không gian vector và trả các đoạn phù hợp về cho ứng dụng.

Trong Spring AI, `EmbeddingModel` cung cấp khả năng chuyển văn bản thành embedding; `VectorStore` cung cấp giao diện thống nhất để thêm tài liệu và tìm kiếm theo độ tương đồng. Với cách dùng thông thường, ứng dụng gọi `VectorStore.add(...)` và `VectorStore.similaritySearch(...)`; vector store phối hợp với embedding model đã cấu hình để tạo vector cho cả tài liệu lẫn câu hỏi. Vì vậy, không cần tự tạo embedding trước khi gọi `add` nếu adapter vector store đã được cấu hình đúng.

## 1. Nhìn toàn bộ pipeline

```mermaid
flowchart TD
    subgraph INGEST[Luồng nạp tài liệu]
        A[Tài liệu nguồn: PDF, HTML, DOCX, dữ liệu nghiệp vụ] --> B[Đọc và trích xuất nội dung]
        B --> C[Chuẩn hóa văn bản và gắn metadata]
        C --> D[Chia thành các chunk]
        D --> E[VectorStore.add danh sách Document]
        E --> F[EmbeddingModel tạo vector cho từng chunk]
        F --> G[(PGvector / Vector Store)]
    end
    subgraph QUERY[Luồng truy vấn]
        H[Câu hỏi của người dùng] --> I[VectorStore.similaritySearch]
        I --> J[EmbeddingModel tạo vector câu hỏi]
        J --> K[Tìm kiếm gần nhất và áp dụng metadata filter]
        G --> K
        K --> L[Top K Document phù hợp]
        L --> M[Hiển thị nguồn hoặc đưa vào ngữ cảnh RAG]
    end
```

| Bước | Đầu vào | Kết quả | Thành phần Spring AI thường dùng |
|---|---|---|---|
| Đọc tài liệu | Tệp hoặc bản ghi nguồn | Nội dung và thông tin nguồn | `DocumentReader`, chẳng hạn reader cho PDF hoặc Tika |
| Chuẩn hóa | Nội dung vừa trích xuất | Văn bản sạch, metadata nhất quán | Logic của ứng dụng và `Document` |
| Chia đoạn | Tài liệu dài | Nhiều `Document` nhỏ hơn | `TokenTextSplitter` hoặc splitter phù hợp |
| Tạo embedding | Nội dung từng đoạn | Vector số biểu diễn ngữ nghĩa | `EmbeddingModel` |
| Lưu trữ | Nội dung, vector, metadata | Các bản ghi có thể tìm kiếm | `VectorStore`, ví dụ PGvector |
| Truy xuất | Câu hỏi và điều kiện lọc | Danh sách đoạn liên quan | `SearchRequest`, `VectorStore.similaritySearch(...)` |

Các bước đầu tạo ra dữ liệu có thể tìm kiếm; các bước cuối tìm lại dữ liệu đó theo ý nghĩa của câu hỏi. Vector store là điểm kết nối giữa hai luồng.

## 2. Đọc và chuẩn hóa tài liệu

Nguồn dữ liệu có thể là PDF, Word, HTML, trang web, email, bản ghi cơ sở dữ liệu hoặc nội dung do một dịch vụ khác cung cấp. Mục tiêu của bước đọc là chuyển nguồn thành văn bản mà mô hình embedding có thể xử lý, đồng thời giữ lại thông tin giúp ứng dụng nhận biết văn bản đến từ đâu.

Trong Spring AI, `Document` là đơn vị dữ liệu phổ biến để chuyển nội dung qua các bước tiếp theo. Một `Document` chứa nội dung văn bản, mã định danh và metadata. Reader phù hợp có thể tạo danh sách `Document` từ tệp; ứng dụng cũng có thể tự tạo `Document` khi dữ liệu đến từ API hoặc cơ sở dữ liệu.

Ví dụ tạo một tài liệu từ nội dung đã trích xuất:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document source = new Document(
    "Chính sách hoàn tiền áp dụng trong vòng 30 ngày kể từ ngày mua.",
    Map.of(
        "sourceId", "policy-refund-2026",
        "title", "Chính sách hoàn tiền",
        "documentType", "policy",
        "tenantId", "tenant-a",
        "language", "vi"
    )
);
```

Trước khi chia đoạn, nên chuẩn hóa các vấn đề ảnh hưởng đến ý nghĩa và khả năng truy xuất: loại bỏ phần đầu/cuối lặp lại, xử lý ký tự lỗi, giữ tiêu đề và cấu trúc mục, chuyển bảng thành dạng văn bản có thể hiểu được, và loại bỏ nội dung trùng lặp nếu phù hợp. Với PDF nhiều trang, cần giữ số trang hoặc thông tin vị trí để có thể dẫn người dùng về nguồn gốc của kết quả.

Metadata nên được thiết kế ngay từ bước này. Các trường thường hữu ích gồm `sourceId`, `fileName`, `title`, `page`, `section`, `chunkIndex`, `documentType`, `tenantId`, `ownerId`, `createdAt` và `version`. Chỉ lưu trường có mục đích rõ ràng; metadata sẽ được dùng để lọc, phân quyền, hiển thị nguồn hoặc quản lý vòng đời dữ liệu.

## 3. Chia tài liệu thành các chunk

Embedding một tài liệu quá dài thường làm giảm độ chính xác của truy xuất. Vector đại diện phải bao quát nhiều chủ đề cùng lúc, trong khi câu hỏi của người dùng thường chỉ liên quan đến một phần nhỏ. Chia đoạn giúp mỗi vector tập trung vào một ý hoặc một chủ đề đủ hẹp để tìm kiếm.

Một chunk tốt cần cân bằng ba yếu tố:

- **Đủ ngữ cảnh:** đoạn văn phải giữ được định nghĩa, điều kiện, chủ thể và kết luận cần thiết để hiểu độc lập.
- **Đủ tập trung:** tránh gộp nhiều chủ đề không liên quan vào cùng một vector.
- **Có thể truy nguyên:** giữ metadata của tài liệu gốc và bổ sung số thứ tự hoặc vị trí của chunk.

Có thể bắt đầu thử nghiệm với khoảng 300–800 token mỗi chunk và overlap khoảng 10–20%, nhưng đây chỉ là điểm khởi đầu. Tài liệu pháp lý, hướng dẫn thao tác, mã nguồn và bảng dữ liệu có cấu trúc có thể cần kích thước hoặc quy tắc chia khác nhau. Nên ưu tiên chia theo ranh giới tự nhiên như tiêu đề, mục, đoạn văn hoặc khối mã trước khi cắt theo giới hạn token.

Overlap là phần nội dung được lặp lại giữa hai chunk liền kề. Nó giúp giữ ngữ cảnh khi một ý quan trọng nằm ở ranh giới đoạn, nhưng overlap quá lớn sẽ tạo nhiều vector gần trùng nhau, làm tăng chi phí embedding và lưu trữ.

Spring AI cung cấp `TokenTextSplitter` để chia danh sách `Document` theo giới hạn token. Ví dụ minh họa:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> chunks = splitter.apply(List.of(source));
```

Splitter mặc định giúp dựng pipeline ban đầu nhanh chóng. Với dữ liệu thực tế, hãy cấu hình kích thước chunk và overlap theo phiên bản Spring AI đang dùng, hoặc viết splitter chuyên biệt nếu cần bảo toàn cấu trúc tiêu đề, bảng, đoạn mã hay quan hệ giữa tài liệu cha và đoạn con. Sau khi chia, kiểm tra cả nội dung lẫn metadata của chunk; không giả định mọi reader hoặc splitter đều giữ đúng tất cả trường tùy chỉnh theo cách ứng dụng mong muốn.

## 4. Tạo embeddings

Embedding là một vector số nhiều chiều được mô hình tạo ra từ văn bản. Các văn bản có nội dung hoặc ý nghĩa gần nhau thường có vector gần nhau theo một thước đo khoảng cách hoặc độ tương đồng. Nhờ vậy, hệ thống có thể tìm đoạn liên quan ngay cả khi câu hỏi dùng từ khác với tài liệu.

Ví dụ, câu hỏi “Làm thế nào để lấy lại tiền sau khi mua hàng?” có thể tìm thấy đoạn “Chính sách hoàn tiền áp dụng trong vòng 30 ngày...” dù hai câu không dùng cùng một cụm từ. Khả năng này bổ sung cho tìm kiếm từ khóa; nó không đảm bảo mọi kết quả gần vector đều đúng với ngữ cảnh nghiệp vụ.

Trong Spring AI, `EmbeddingModel` trừu tượng hóa nhà cung cấp embedding. Khi cần gọi trực tiếp, ứng dụng có thể lấy vector từ văn bản:

```java
import org.springframework.ai.embedding.EmbeddingModel;

float[] vector = embeddingModel.embed("Chính sách hoàn tiền trong 30 ngày");
```

Trong pipeline sử dụng `VectorStore`, thông thường không cần gọi `EmbeddingModel` trực tiếp. Khi thêm tài liệu, vector store gửi nội dung từng `Document` tới embedding model và lưu vector nhận được. Khi tìm kiếm, vector store tạo embedding cho câu hỏi rồi dùng vector đó để truy vấn kho dữ liệu. Gọi trực tiếp `EmbeddingModel` phù hợp hơn với trường hợp cần kiểm tra vector, xây dựng quy trình tùy chỉnh hoặc tích hợp với hệ thống không dùng `VectorStore`.

Hai điều kiện phải được giữ nhất quán:

1. **Cùng không gian embedding:** vector tài liệu và vector câu hỏi phải được tạo bởi cùng mô hình hoặc các mô hình tương thích, với cùng cách tiền xử lý. Không thể thay model tùy ý rồi tiếp tục so sánh vector cũ với vector mới.
2. **Đúng số chiều:** kích thước vector phải khớp cấu hình cột vector của kho lưu trữ. Nếu đổi model hoặc số chiều, cần có kế hoạch tạo lại embedding và chuyển đổi dữ liệu.

## 5. Lưu vector bằng VectorStore và PGvector

`VectorStore` là abstraction của Spring AI cho các thao tác lưu và tìm kiếm tài liệu theo vector. Các phương thức thường dùng là:

- `add(List<Document>)`: thêm tài liệu; adapter tạo embedding và lưu dữ liệu theo cấu hình.
- `similaritySearch(SearchRequest)`: tìm các tài liệu gần với câu hỏi, có thể giới hạn số kết quả, ngưỡng tương đồng và điều kiện metadata.
- `delete(...)`: xóa dữ liệu theo mã tài liệu hoặc cơ chế mà adapter cụ thể hỗ trợ.

PGvector là phần mở rộng của PostgreSQL để lưu vector và thực hiện phép tìm kiếm láng giềng gần nhất. Dùng PGvector giúp ứng dụng tận dụng hệ sinh thái PostgreSQL, kết hợp dữ liệu quan hệ, metadata và vector trong cùng một hệ quản trị. Spring AI cung cấp adapter PGvector để ứng dụng làm việc qua `VectorStore`.

Với dự án Spring Boot sử dụng starter PGvector, cấu hình khái quát có thể như sau:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: app
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: 1536 # Ví dụ; phải khớp số chiều của embedding model
        distance-type: COSINE_DISTANCE
        index-type: HNSW
```

Tên starter, thuộc tính cấu hình và khả năng của adapter phụ thuộc phiên bản Spring AI. Hãy dùng đúng tài liệu của phiên bản dự án; đặc biệt kiểm tra `dimensions`, kiểu khoảng cách và loại index. `initialize-schema` hữu ích khi phát triển hoặc khởi tạo môi trường mới. Trong môi trường production, nên quản lý quyền tạo schema và thay đổi cấu trúc bằng quy trình migration của hệ thống.

Các index như HNSW hoặc IVFFlat giúp tăng tốc tìm kiếm gần đúng trên tập vector lớn. Chúng có đánh đổi giữa tốc độ, bộ nhớ, thời gian xây dựng index và mức độ chính xác của kết quả. Chọn index dựa trên kích thước dữ liệu, tốc độ cập nhật, tải truy vấn và kết quả đo thực tế.

## 6. Truy xuất theo câu hỏi

Khi người dùng đặt câu hỏi, ứng dụng gửi câu hỏi tới `VectorStore`. Vector store tạo embedding của câu hỏi bằng mô hình đã cấu hình, tìm các vector gần nhất trong kho, áp dụng điều kiện lọc metadata nếu có, rồi trả về danh sách `Document` phù hợp.

Ví dụ truy vấn:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

SearchRequest request = SearchRequest.builder()
    .query("Khách hàng có thể yêu cầu hoàn tiền trong bao lâu?")
    .topK(5)
    .similarityThreshold(0.70)
    .filterExpression("tenantId == 'tenant-a' && documentType == 'policy'")
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
```

Các tham số cần hiểu rõ:

- `query`: câu hỏi hoặc cụm từ cần tìm. Chất lượng câu hỏi và cách tiền xử lý có thể ảnh hưởng đến kết quả.
- `topK`: số lượng kết quả tối đa. Top K quá thấp có thể bỏ sót bằng chứng; quá cao có thể đưa nhiều đoạn nhiễu vào bước xử lý sau.
- `similarityThreshold`: ngưỡng lọc theo độ tương đồng mà adapter hỗ trợ. Ý nghĩa và thang điểm có thể khác theo vector store và cấu hình khoảng cách; cần kiểm tra hành vi của adapter đang dùng.
- `filterExpression`: điều kiện lọc trên metadata, chẳng hạn loại tài liệu hoặc tenant. Lọc giúp giới hạn phạm vi tìm kiếm và hỗ trợ kiểm soát quyền truy cập.

Không nên ghép trực tiếp dữ liệu tùy ý do người dùng nhập vào chuỗi filter. Hãy kiểm soát giá trị, chuẩn hóa hoặc dùng cách xây dựng biểu thức an toàn mà phiên bản Spring AI hỗ trợ. Với dữ liệu nhiều tenant, điều kiện phân vùng và quyền truy cập phải được áp dụng ở phía máy chủ cho mọi truy vấn; không dựa vào yêu cầu do client tự gửi.

Kết quả `similaritySearch` là các đoạn tài liệu được truy xuất, không phải câu trả lời hoàn chỉnh do mô hình ngôn ngữ tạo ra. Ứng dụng có thể hiển thị trực tiếp các đoạn cùng thông tin nguồn, hoặc đưa chúng vào prompt của một mô hình chat trong quy trình Retrieval-Augmented Generation (RAG). Nếu dùng RAG, cần giữ nguồn trích dẫn và yêu cầu mô hình trả lời dựa trên ngữ cảnh đã truy xuất.

## 7. Ví dụ ghép các bước trong một service

Ví dụ dưới đây minh họa cách một service nhận nội dung đã trích xuất, chia đoạn, lưu vào vector store và thực hiện tìm kiếm. Phần đọc PDF, xác thực người dùng và quản lý vòng đời tài liệu được lược giản để tập trung vào luồng Spring AI.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;
    private final TokenTextSplitter splitter;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
        this.splitter = new TokenTextSplitter();
    }

    public void index(String sourceId, String tenantId, String title, String text) {
        Document source = new Document(text, Map.of(
            "sourceId", sourceId,
            "tenantId", tenantId,
            "title", title,
            "documentType", "knowledge"
        ));

        List<Document> chunks = splitter.apply(List.of(source));
        vectorStore.add(chunks);
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .similarityThreshold(0.70)
            .filterExpression("tenantId == 'tenant-a'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Trong ví dụ, `tenant-a` là giá trị tenant minh họa cố định. Khi triển khai, hãy lấy tenant từ ngữ cảnh xác thực ở phía máy chủ và tạo filter bằng cơ chế an toàn tương ứng với phiên bản thư viện; không nhận tenant tùy ý từ client. Đồng thời bảo đảm mọi chunk kế thừa `tenantId` và metadata cần thiết từ tài liệu nguồn. Nếu splitter hoặc bước biến đổi làm mất metadata, hãy bổ sung lại trước khi gọi `add`.

Service thực tế cũng cần xử lý tài liệu cập nhật và xóa. Hãy xác định chiến lược ID ổn định cho tài liệu và chunk, lưu quan hệ giữa chunk với `sourceId`, và dùng thao tác cập nhật/xóa mà adapter hỗ trợ. Nếu chỉ thêm bản mới mà không dọn chunk cũ, kết quả tìm kiếm có thể chứa nội dung lỗi thời hoặc trùng lặp.

## 8. Đánh giá chất lượng truy xuất

Một pipeline chạy thành công về kỹ thuật chưa chắc trả về kết quả hữu ích. Chất lượng cần được đo bằng tập câu hỏi đại diện cho cách người dùng thực sự tìm thông tin.

Quy trình đánh giá cơ bản:

1. Tạo tập câu hỏi kiểm thử từ nghiệp vụ thực tế; với mỗi câu hỏi, ghi lại tài liệu hoặc chunk được xem là bằng chứng phù hợp.
2. Chạy truy vấn với các cấu hình chunk size, overlap, model embedding, top K, threshold và filter khác nhau.
3. Kiểm tra kết quả có chứa bằng chứng mong đợi hay không, thứ tự kết quả có hợp lý không và có đoạn nhiễu nào xuất hiện không.
4. Đánh giá riêng chất lượng truy xuất và chất lượng câu trả lời cuối cùng nếu pipeline có bước RAG.

Một số chỉ số thường dùng:

- **Precision@K:** trong K kết quả đầu, tỷ lệ kết quả thực sự liên quan.
- **Recall@K:** tỷ lệ bằng chứng liên quan được tìm thấy trong K kết quả đầu.
- **MRR:** vị trí của kết quả liên quan đầu tiên; kết quả xuất hiện càng sớm thì điểm càng cao.
- **nDCG:** đánh giá thứ tự xếp hạng khi mức độ liên quan có nhiều cấp độ.

Ngoài chỉ số tự động, nên kiểm tra thủ công các truy vấn khó: câu hỏi mơ hồ, câu hỏi dùng từ đồng nghĩa, tài liệu dài, dữ liệu nhiều ngôn ngữ, thông tin nằm trong bảng và trường hợp không có tài liệu phù hợp. Một hệ thống tốt phải có khả năng trả về ít hoặc không có kết quả khi bằng chứng không đủ, thay vì cố đưa ra kết quả có vẻ gần nghĩa.

## 9. Vận hành, bảo mật và tối ưu chi phí

**Kiểm soát vòng đời dữ liệu.** Lưu phiên bản nguồn, thời điểm nạp, trạng thái xử lý và quan hệ giữa chunk với tài liệu gốc. Khi tài liệu thay đổi, chỉ tạo lại embedding cho phần bị ảnh hưởng nếu quy trình cho phép; khi tài liệu bị thu hồi, xóa tất cả chunk tương ứng. Thiết kế tác vụ nạp theo hướng có thể chạy lại an toàn, có batch, retry và ghi nhận lỗi.

**Giữ embedding nhất quán.** Ghi nhận model, phiên bản, số chiều và cấu hình tiền xử lý dùng để tạo index. Khi đổi model, cần tái embedding và có kế hoạch chuyển đổi index; không trộn vector từ các không gian không tương thích trong cùng một phép tìm kiếm.

**Bảo vệ dữ liệu.** Không đưa bí mật, thông tin cá nhân hoặc dữ liệu nhạy cảm vào vector store nếu chưa có cơ sở xử lý phù hợp. Xác thực quyền đọc trước khi truy xuất; áp dụng filter tenant và ACL ở server; kiểm soát quyền truy cập database, mã hóa kết nối và sao lưu. Metadata có thể hỗ trợ lọc nhưng không tự thay thế một mô hình phân quyền được kiểm chứng.

**Giảm chi phí embedding.** Loại bỏ nội dung trùng lặp, chỉ nạp tài liệu thay đổi, chia batch hợp lý và lưu dấu phiên bản để tránh tạo lại vector không cần thiết. Với truy vấn lặp lại, có thể cân nhắc cache embedding hoặc kết quả nếu chính sách dữ liệu cho phép và cache key bao gồm các yếu tố ảnh hưởng đến kết quả.

**Tối ưu tìm kiếm.** Đo thời gian truy vấn, số lượng vector, kích thước index và chất lượng kết quả. Metadata filter có thể giảm phạm vi tìm kiếm; index ANN có thể giảm độ trễ; top K vừa đủ giúp hạn chế chi phí ở bước reranking hoặc gọi mô hình chat. Nếu tìm kiếm ngữ nghĩa chưa đủ, có thể kết hợp tìm kiếm từ khóa (hybrid search) và reranking, sau đó đánh giá lại trên cùng tập câu hỏi.

**Theo dõi pipeline.** Ghi nhận số tài liệu và chunk đã xử lý, số embedding lỗi, thời gian nạp, thời gian truy vấn, số kết quả trả về, tỷ lệ truy vấn không có kết quả và chi phí theo model. Những dữ liệu này giúp phát hiện lỗi reader, metadata thiếu, model thay đổi hoặc index suy giảm chất lượng.

## 10. Các lỗi thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra hoặc khắc phục |
|---|---|---|
| Không có kết quả | Nội dung chưa được nạp, filter quá chặt hoặc threshold quá cao | Kiểm tra số chunk đã lưu, thử bỏ filter trong môi trường kiểm thử và xem lại ngưỡng |
| Kết quả gần nghĩa nhưng sai nội dung | Chunk chứa nhiều chủ đề, dữ liệu trích xuất lỗi hoặc embedding không phù hợp | Kiểm tra văn bản sau reader, điều chỉnh ranh giới chunk và đánh giá lại model |
| Lỗi sai kích thước vector | Cấu hình PGvector không khớp model embedding | Đối chiếu số chiều model với cột vector và cấu hình adapter |
| Tài liệu cũ vẫn xuất hiện | Chunk cũ chưa được cập nhật hoặc xóa | Truy vết `sourceId`, version và chiến lược đồng bộ dữ liệu |
| Kết quả lẫn dữ liệu tenant khác | Metadata thiếu hoặc filter không được áp dụng ở server | Kiểm tra metadata của mọi chunk và bắt buộc áp dụng điều kiện phân quyền phía server |
| Truy vấn chậm khi dữ liệu tăng | Index chưa phù hợp, filter kém chọn lọc hoặc top K quá lớn | Đo tải thực tế, xem kế hoạch truy vấn và tinh chỉnh index, filter, top K |

Khi gỡ lỗi, hãy kiểm tra theo thứ tự: văn bản reader tạo ra, nội dung và metadata của chunk, embedding model và số chiều, dữ liệu đã lưu, rồi mới đến `SearchRequest` và kết quả truy xuất. Cách kiểm tra theo từng ranh giới giúp xác định lỗi thuộc bước nào trong pipeline.

## 11. Ghi nhớ luồng xử lý

- Tài liệu nguồn được đọc thành `Document` và gắn metadata để truy nguyên, lọc và quản lý quyền.
- Tài liệu dài được chia thành các chunk có ngữ cảnh đủ dùng; kích thước và overlap cần được đánh giá bằng dữ liệu thật.
- `EmbeddingModel` biến văn bản thành vector. Khi dùng `VectorStore`, thao tác thêm và tìm kiếm thường gọi embedding model ở bên trong.
- PGvector lưu vector cùng dữ liệu cần thiết và hỗ trợ tìm kiếm láng giềng gần nhất.
- `similaritySearch` trả về các đoạn liên quan; ứng dụng quyết định cách hiển thị hoặc đưa chúng vào bước RAG.
- Chất lượng truy xuất phụ thuộc đồng thời vào dữ liệu nguồn, chunking, embedding model, metadata, filter, index và cấu hình tìm kiếm.

Khi nắm được hai luồng nạp và truy vấn, có thể lần theo từng bước để thiết kế, kiểm thử và vận hành một hệ thống Spring AI Embeddings & Vector Store có khả năng truy xuất ngữ nghĩa đáng tin cậy.
