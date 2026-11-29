# Các thuật ngữ chính, kiến thức tiên quyết và thứ tự học của module

Module `SPRING_AI_EMBEDDINGS_VECTOR_STORE` hướng dẫn xây dựng luồng embedding và truy xuất dữ liệu theo mức tương đồng ngữ nghĩa bằng Spring AI. Bạn sẽ học cách biến nội dung thành vector, lưu vector cùng nội dung và metadata, chia tài liệu thành các đoạn phù hợp, tìm các đoạn liên quan bằng `EmbeddingModel` và `VectorStore`, tích hợp PostgreSQL với PGvector, rồi đánh giá chất lượng và chi phí truy xuất.

Đích đến của module là giúp bạn tự thiết kế được một luồng nạp dữ liệu và tìm kiếm ngữ nghĩa có thể kiểm tra, cập nhật và vận hành. Đây là một phần nền tảng thường được dùng trong hệ thống RAG (Retrieval-Augmented Generation): vector store tìm các đoạn có liên quan; một thành phần ứng dụng khác có thể đưa các đoạn đó vào ngữ cảnh để mô hình ngôn ngữ tạo câu trả lời.

## 1. Bức tranh tổng thể

Một hệ thống tìm kiếm ngữ nghĩa thường có hai luồng chính:

- **Nạp dữ liệu (ingestion):** nhận tài liệu, chuẩn hóa nội dung, chia thành các đoạn nhỏ, tạo embedding cho từng đoạn, sau đó lưu vector, nội dung và metadata vào vector store.
- **Truy xuất (retrieval):** nhận câu hỏi, tạo embedding cho câu hỏi bằng mô hình tương thích, tìm các vector gần nhất, áp dụng điều kiện lọc và trả về những đoạn nội dung phù hợp.

```mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Đọc và chuẩn hóa"]
    B --> C["Chia thành chunks"]
    C --> D["EmbeddingModel tạo vector"]
    D --> E["VectorStore lưu vector, nội dung, metadata"]
    Q["Câu hỏi tìm kiếm"] --> QE["EmbeddingModel tạo vector truy vấn"]
    QE --> S["Tìm kiếm tương đồng và lọc metadata"]
    E --> S
    S --> R["Các đoạn liên quan"]
    R --> X["Ứng dụng hoặc pipeline RAG"]
```

Kết quả truy xuất phụ thuộc vào cả ba phần: chất lượng embedding, cách chia và mô tả tài liệu, cùng cách cấu hình tìm kiếm trong vector store. Chỉ chọn một mô hình embedding tốt chưa đủ để bảo đảm kết quả tốt nếu chunk bị cắt sai ngữ cảnh hoặc metadata lọc không đúng.

## 2. Các thuật ngữ chính

| Thuật ngữ | Ý nghĩa | Vai trò trong module |
|---|---|---|
| **Embedding** | Biểu diễn một đoạn văn bản thành một dãy số thực (vector) để mô tả các đặc trưng ngữ nghĩa mà mô hình học được. | Cho phép so sánh nội dung bằng khoảng cách hoặc độ tương đồng trong không gian vector. |
| **EmbeddingModel** | Thành phần tạo embedding từ văn bản. Trong Spring AI, đây là abstraction để ứng dụng làm việc với nhà cung cấp mô hình thông qua một giao diện thống nhất. | Tạo vector cho cả dữ liệu lúc nạp và câu hỏi lúc truy xuất. |
| **Vector / vector dimension** | Vector là dãy số do mô hình trả về; dimension là số phần tử của vector. | Kích thước vector phải tương thích với cấu hình cột vector và chỉ mục của nơi lưu trữ. |
| **Vector space** | Không gian nhiều chiều mà mỗi vector biểu diễn một nội dung. Các vector gần nhau theo một metric có thể biểu thị nội dung liên quan. | Là cơ sở hình học của tìm kiếm tương đồng; không nên hiểu tọa độ của từng chiều như một nhãn có ý nghĩa trực tiếp với con người. |
| **Document** | Đối tượng tài liệu trong Spring AI, thường gồm phần nội dung và metadata đi kèm. Nó có thể đại diện cho toàn bộ tài liệu hoặc một chunk sau khi chia nhỏ. | Là đơn vị dữ liệu ứng dụng đưa vào và nhận ra từ `VectorStore`. |
| **Chunk / chunking** | Chunk là một đoạn được tách từ tài liệu lớn; chunking là quá trình chia tài liệu thành các đoạn. | Giúp truy xuất đúng phần liên quan thay vì phải lấy cả tài liệu dài. |
| **Metadata** | Các thuộc tính mô tả chunk, ví dụ `sourceId`, `page`, `section`, `tenantId`, `language`, `version`. | Hỗ trợ lọc, phân quyền, truy vết nguồn và quản lý vòng đời dữ liệu. |
| **VectorStore** | Abstraction lưu trữ và tìm kiếm dữ liệu vector. Spring AI cung cấp giao diện chung để ứng dụng làm việc với nhiều backend. | Nhận tài liệu để lập chỉ mục và thực hiện tìm kiếm tương đồng. |
| **PGvector** | Extension của PostgreSQL bổ sung kiểu dữ liệu và phép toán cho vector, cùng các phương án lập chỉ mục vector. | Cho phép dùng PostgreSQL làm nơi lưu nội dung, metadata và vector trong cùng một hệ quản trị dữ liệu. |
| **Similarity / distance metric** | Quy tắc đo mức gần nhau giữa hai vector, thường gặp cosine distance, Euclidean distance và inner product. | Ảnh hưởng trực tiếp đến thứ tự kết quả tìm kiếm. Cần hiểu backend biểu diễn score theo similarity hay distance. |
| **Top K** | Số lượng kết quả tối đa cần lấy trong một lần truy vấn. | Điều khiển độ rộng của tập ứng viên được trả về. |
| **Similarity threshold** | Ngưỡng dùng để loại các kết quả không đạt mức tương đồng yêu cầu, nếu backend và cấu hình hỗ trợ. | Giúp hạn chế kết quả quá xa, nhưng cần hiệu chỉnh bằng dữ liệu đánh giá thực tế. |
| **Metadata filter** | Biểu thức điều kiện lọc theo thuộc tính metadata, chẳng hạn chỉ tìm trong một tenant hoặc một loại tài liệu. | Giới hạn phạm vi tìm kiếm theo ngữ cảnh nghiệp vụ và quyền truy cập. |
| **Indexing** | Quá trình chuẩn bị dữ liệu và cấu trúc chỉ mục để truy vấn hiệu quả. | Tách biệt việc nạp/cập nhật dữ liệu với việc tìm kiếm thường xuyên. |
| **Retrieval** | Quá trình lấy các đoạn dữ liệu liên quan đến câu hỏi hoặc truy vấn. | Cung cấp bằng chứng hoặc ngữ cảnh cho bước xử lý tiếp theo. |
| **Reranking** | Bước xếp hạng lại một tập kết quả ứng viên bằng mô hình hoặc tiêu chí khác. | Có thể cải thiện thứ tự kết quả sau tìm kiếm vector, nhưng làm tăng độ trễ và chi phí. |
| **Hybrid search** | Kết hợp tìm kiếm vector với tìm kiếm từ khóa hoặc phương pháp truy xuất khác. | Hữu ích khi truy vấn có mã định danh, tên riêng, số hiệu hoặc thuật ngữ cần khớp chính xác. |

### 2.1. Embedding không phải là bản tóm tắt

Embedding không lưu lại câu văn dưới dạng có thể đọc ngược một cách trực tiếp. Nó là biểu diễn số được mô hình học để phục vụ các tác vụ như so sánh ngữ nghĩa. Hai câu dùng từ khác nhau vẫn có thể có vector gần nhau nếu chúng diễn đạt ý tương tự; ngược lại, các đoạn có từ giống nhau chưa chắc liên quan về mục đích.

Vector của cùng một văn bản có thể khác nhau khi dùng mô hình embedding, phiên bản mô hình, cách tiền xử lý hoặc cấu hình khác nhau. Vì vậy, dữ liệu được lập chỉ mục bằng một mô hình cần được truy vấn bằng mô hình tương thích. Khi thay đổi mô hình hoặc số chiều embedding, thường phải tạo lại embedding và cập nhật cấu trúc lưu trữ tương ứng.

### 2.2. Document, chunk và metadata liên hệ với nhau thế nào?

Một `Document` trong Spring AI thường chứa nội dung văn bản cùng một map metadata. Khi chia tài liệu nguồn thành nhiều chunk, mỗi chunk nên giữ đủ metadata để xác định nguồn và vị trí của nó. Ví dụ, một sổ tay có thể được chia thành nhiều đoạn; mỗi đoạn giữ `sourceId`, `page`, `section`, `chunkIndex` và `version`. Khi kết quả được trả về, ứng dụng có thể dùng các thuộc tính này để hiển thị nguồn, kiểm tra quyền hoặc tìm lại tài liệu gốc.

Metadata không thay thế nội dung chunk. Nội dung cung cấp thông tin để mô hình tìm kiếm biểu diễn bằng embedding; metadata hỗ trợ lọc và quản lý. Các trường cần lọc nên có kiểu dữ liệu và quy ước nhất quán. Không nên đưa mọi thông tin nghiệp vụ vào metadata nếu không có nhu cầu lọc, phân quyền hoặc truy vết rõ ràng.

### 2.3. Similarity, distance, Top K và threshold

Cosine, Euclidean và inner product đo quan hệ giữa vector theo những cách khác nhau. Với cosine, người dùng thường quan tâm đến hướng của vector; Euclidean đo khoảng cách hình học; inner product tính tích vô hướng và có thể chịu ảnh hưởng của độ lớn vector. Không có một metric luôn tốt nhất cho mọi mô hình và tập dữ liệu.

Tên gọi `similarity` và `distance` không đồng nghĩa về chiều điểm số: similarity thường cao hơn là tốt hơn, trong khi distance thường thấp hơn là gần hơn. Backend có thể chuyển đổi hoặc chuẩn hóa điểm theo cách riêng. Khi dùng ngưỡng, hãy xác nhận ý nghĩa và miền giá trị của score do phiên bản Spring AI và vector store đang dùng trả về; không sao chép một ngưỡng từ hệ thống khác mà chưa đo kiểm.

`Top K` giới hạn số kết quả được lấy, còn threshold giới hạn mức phù hợp tối thiểu. Tăng K có thể tăng khả năng tìm thấy đoạn hữu ích nhưng cũng đưa thêm nội dung nhiễu vào bước sau. Ngưỡng quá chặt có thể bỏ sót kết quả tốt; ngưỡng quá lỏng có thể làm giảm độ chính xác. Hai tham số này cần được hiệu chỉnh cùng nhau bằng các truy vấn mẫu.

## 3. Kiến thức tiên quyết

Bạn không cần nền tảng nghiên cứu machine learning chuyên sâu để bắt đầu. Tuy vậy, các kiến thức sau sẽ giúp bạn hiểu được luồng xử lý và tự khắc phục lỗi khi tích hợp.

| Kiến thức | Cần nắm | Vì sao cần |
|---|---|---|
| **Java cơ bản** | Class, interface, collection, generic, exception, stream và cách quản lý dependency. | Đọc và tổ chức mã tích hợp Spring AI, xử lý danh sách `Document` và kết quả truy vấn. |
| **Spring Boot** | Dependency injection, bean, cấu hình qua properties/environment variables, profile và quản lý vòng đời ứng dụng. | Khai báo và cấu hình `EmbeddingModel`, `VectorStore`, datasource cùng các thành phần liên quan. |
| **REST API và cấu hình dịch vụ** | HTTP cơ bản, timeout, retry, biến môi trường và quản lý secret. | Kết nối nhà cung cấp embedding, xử lý lỗi mạng, giới hạn tốc độ và bảo vệ API key. |
| **SQL và PostgreSQL** | Bảng, kiểu dữ liệu, khóa, transaction, index, migration và truy vấn có điều kiện. | Hiểu cách PGvector lưu vector cùng dữ liệu quan hệ và cách vận hành schema. |
| **Khái niệm vector cơ bản** | Vector là dãy số; số chiều; khoảng cách và độ tương đồng ở mức trực giác. | Hiểu kết quả tìm kiếm và các yêu cầu tương thích giữa mô hình với nơi lưu trữ. |
| **Xử lý văn bản và tài liệu** | Đọc tệp, chuẩn hóa văn bản, cấu trúc tiêu đề, trang, bảng và dữ liệu trích xuất. | Chất lượng dữ liệu đầu vào và chunk ảnh hưởng mạnh đến chất lượng truy xuất. |
| **Khái niệm LLM/RAG cơ bản** | Prompt, context window và vai trò của bước retrieval trong RAG. | Biết giới hạn trách nhiệm của vector store và cách kết quả truy xuất được sử dụng. |

Nếu bạn chưa quen PostgreSQL, hãy ôn SQL, transaction và index trước khi đi sâu vào PGvector. Nếu chưa học RAG, chỉ cần hiểu rằng retrieval lấy các đoạn liên quan để cung cấp ngữ cảnh; việc tạo câu trả lời là bước riêng có thể học sau.

## 4. Thứ tự học đề xuất

Nên đi theo thứ tự từ dữ liệu đầu vào đến truy xuất, sau đó mới tối ưu và vận hành. Mỗi chặng tạo ra một kết quả có thể kiểm tra trước khi chuyển sang chặng tiếp theo.

### Bước 1: Hiểu bài toán và luồng dữ liệu

Xác định loại tài liệu, người dùng truy vấn, quy mô dữ liệu, yêu cầu phân quyền và cách ứng dụng sử dụng kết quả. Phân biệt nạp dữ liệu với truy xuất dữ liệu; xác định lúc nào tài liệu được thêm, cập nhật hoặc xóa.

**Kết quả cần đạt:** mô tả được luồng từ tài liệu nguồn đến danh sách chunk liên quan, đồng thời nêu được dữ liệu nào cần lưu để truy vết và lọc.

### Bước 2: Nắm embedding và EmbeddingModel

Tìm hiểu cách văn bản trở thành vector, số chiều, giới hạn token, batching, độ trễ và chi phí của nhà cung cấp. Kiểm tra mô hình được cấu hình trong Spring AI và xác định cùng một cấu hình sẽ được dùng khi nạp lẫn khi truy vấn.

**Kết quả cần đạt:** tạo được embedding từ một số văn bản thử nghiệm, kiểm tra số chiều và hiểu vì sao không thể tùy ý trộn vector từ các mô hình không tương thích.

### Bước 3: Xử lý Document và thiết kế chunking

Đọc và chuẩn hóa tài liệu trước khi chia. Ưu tiên chia theo cấu trúc tự nhiên như tiêu đề, mục, đoạn hoặc trang; sau đó mới dùng giới hạn token để điều chỉnh kích thước. Overlap có thể giữ ngữ cảnh ở ranh giới giữa hai chunk, nhưng overlap quá lớn làm tăng dữ liệu trùng, chi phí embedding và kết quả lặp.

Thiết kế metadata ngay từ đầu: mã tài liệu nguồn, vị trí, loại tài liệu, phiên bản, tenant hoặc quyền truy cập nếu có. Giữ khả năng truy ngược chunk về đúng nguồn.

**Kết quả cần đạt:** tạo được danh sách `Document` có nội dung dễ hiểu, kích thước hợp lý và metadata nhất quán; kiểm tra thủ công một số chunk ở đầu, giữa và cuối tài liệu.

### Bước 4: Tích hợp VectorStore và PGvector

Tìm hiểu giao diện `VectorStore` của Spring AI và cách triển khai cụ thể kết nối với PostgreSQL/PGvector. Chuẩn bị database, bật extension `vector`, cấu hình kết nối, schema, số chiều vector và metric phù hợp. Kiểm tra migration và quyền truy cập database trước khi nạp dữ liệu.

**Kết quả cần đạt:** ứng dụng Spring Boot có thể lưu một nhóm tài liệu thử nghiệm và đọc lại được các bản ghi tương ứng. Cần xác nhận số chiều trong storage khớp với embedding model.

### Bước 5: Thực hiện similarity search

Gửi câu hỏi qua cùng embedding model tương thích, sau đó dùng `VectorStore` tìm các đoạn gần nhất. Thử thay đổi `topK`, metric và threshold; quan sát cả trường hợp tìm đúng, tìm thiếu và trả về đoạn không liên quan.

**Kết quả cần đạt:** viết được một luồng truy vấn trả về các chunk cùng metadata nguồn, đồng thời giải thích được các tham số ảnh hưởng đến kết quả.

### Bước 6: Lọc theo metadata và kiểm soát phạm vi truy xuất

Dùng filter để giới hạn loại tài liệu, tenant, ngôn ngữ, trạng thái hoặc phiên bản. Với dữ liệu nhiều người dùng, điều kiện phân quyền phải được áp dụng ở phía server và trong truy vấn lưu trữ phù hợp; không dựa vào việc lọc kết quả sau khi đã trả dữ liệu nhạy cảm về ứng dụng.

**Kết quả cần đạt:** chứng minh truy vấn chỉ trả về dữ liệu thuộc phạm vi người dùng được phép truy cập, kể cả khi câu hỏi có nội dung giống dữ liệu của tenant khác.

### Bước 7: Đánh giá chất lượng truy xuất

Tạo bộ câu hỏi đại diện cho các tình huống thực tế và gán nhãn những tài liệu hoặc chunk nào là liên quan. Đo kết quả ở bước retrieval trước khi đánh giá câu trả lời cuối cùng của LLM. So sánh các cấu hình chunking, embedding model, metric, Top K và threshold trên cùng bộ truy vấn.

**Kết quả cần đạt:** có bộ truy vấn kiểm thử, tiêu chí đánh giá và ghi nhận cấu hình nào cải thiện hoặc làm giảm chất lượng.

### Bước 8: Tối ưu chi phí và vận hành

Đo thời gian trích xuất, chia chunk, gọi embedding, ghi database và truy vấn. Xem xét batch, cache embedding theo nội dung và phiên bản mô hình, xử lý retry có kiểm soát, giới hạn đồng thời, cập nhật/xóa theo phiên bản tài liệu và chiến lược tạo lại chỉ mục. Với dữ liệu lớn, tìm hiểu các chỉ mục ANN như HNSW hoặc IVFFlat trong PGvector và đo trade-off giữa tốc độ, bộ nhớ, thời gian xây dựng chỉ mục và độ đầy đủ kết quả.

**Kết quả cần đạt:** có quy trình nạp lại an toàn, có thể theo dõi lỗi và chi phí, cùng số liệu trước/sau khi tối ưu.

## 5. Ví dụ luồng sử dụng Spring AI

Ví dụ dưới đây minh họa cách ứng dụng đưa `Document` vào `VectorStore`, rồi tìm kiếm theo câu hỏi. `VectorStore` đã được cấu hình với backend và embedding model phù hợp trong Spring application context. Tên API và cách cấu hình chi tiết có thể thay đổi theo phiên bản Spring AI mà dự án sử dụng.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexExample() {
        List<Document> chunks = List.of(
            new Document(
                "PGvector cho phép PostgreSQL lưu và tìm kiếm dữ liệu vector.",
                Map.of(
                    "sourceId", "database-guide",
                    "section", "pgvector",
                    "tenantId", "tenant-a"
                )
            )
        );

        vectorStore.add(chunks);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.70)
            .filterExpression("tenantId == 'tenant-a'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Trong ví dụ, `add` nhận các `Document` để vector store lập chỉ mục; phần triển khai sẽ dùng embedding model đã cấu hình để tạo vector. Khi tìm kiếm, `query` là câu hỏi tự nhiên, `topK` giới hạn số kết quả, threshold đặt điều kiện mức phù hợp và filter giới hạn dữ liệu theo metadata. Giá trị `0.70` chỉ là giá trị minh họa, không phải ngưỡng dùng chung cho mọi mô hình hoặc backend. Hãy kiểm tra cách backend diễn giải score và hiệu chỉnh bằng bộ truy vấn đánh giá của chính ứng dụng.

Trong hệ thống thật, không cố định `tenantId` như ví dụ. Giá trị filter phải được xác định từ danh tính và quyền đã xác thực ở phía server. Cần kiểm thử cả trường hợp metadata thiếu, dữ liệu cũ, tài liệu bị thu hồi quyền và người dùng cố truy vấn chéo tenant.

## 6. Các quyết định thiết kế cần hiểu

### 6.1. Chọn kích thước chunk

Chunk quá lớn có thể chứa nhiều chủ đề khiến embedding kém tập trung và làm prompt nhận nhiều nội dung thừa. Chunk quá nhỏ có thể mất ngữ cảnh, tách định nghĩa khỏi phần giải thích hoặc tách một bước khỏi điều kiện của nó. Hãy thử nhiều kích thước trên chính loại tài liệu của hệ thống, kiểm tra ranh giới đoạn và đo chất lượng retrieval.

Không nên chỉ chia theo số ký tự nếu tài liệu có cấu trúc phong phú. Tiêu đề, mục, bảng, đoạn mã và danh sách có thể cần cách xử lý riêng. Với bảng hoặc tài liệu quét, chất lượng trích xuất văn bản cũng cần được kiểm tra trước khi tối ưu chunking.

### 6.2. Chọn embedding model và metric

Đánh giá mô hình theo ngôn ngữ, miền nghiệp vụ, giới hạn token, số chiều, chất lượng trên truy vấn đại diện, độ trễ, tính sẵn sàng và chi phí. Nếu hệ thống có dữ liệu tiếng Việt, cần kiểm tra trực tiếp các câu hỏi tiếng Việt, từ viết tắt, tên sản phẩm và thuật ngữ chuyên ngành.

Metric cần tương thích với cách mô hình được huấn luyện và cách backend lập chỉ mục. Đừng so sánh score thô giữa hai mô hình hoặc hai backend như thể chúng dùng chung một thang đo. Khi thay đổi model, cần có kế hoạch re-embed, kiểm tra dimension, cập nhật index và chuyển đổi dữ liệu có kiểm soát.

### 6.3. Thiết kế metadata và vòng đời dữ liệu

Một tập metadata thực dụng thường có mã nguồn ổn định, vị trí trong tài liệu, loại nội dung, phiên bản và các thuộc tính cần lọc. Định danh chunk nên hỗ trợ cập nhật lặp lại mà không tạo bản sao không kiểm soát. Khi tài liệu thay đổi, cần xác định chunk cũ được thay thế hoặc xóa thế nào; khi tài liệu bị xóa hay thu hồi quyền, vector và nội dung tương ứng cũng phải được xử lý.

Metadata dùng cho phân quyền cần được tạo hoặc kiểm soát ở phía server. Không tin các giá trị tenant hay role do client tự gửi. Cũng cần kiểm tra hành vi filter của backend khi metadata thiếu hoặc sai kiểu dữ liệu.

### 6.4. Khi nào cần hybrid search hoặc reranking?

Vector search phù hợp với truy vấn diễn đạt ý nghĩa bằng ngôn ngữ tự nhiên. Tìm kiếm từ khóa có thể tốt hơn khi người dùng cần mã lỗi, số hợp đồng, tên class, mã sản phẩm hoặc chuỗi phải khớp chính xác. Hybrid search kết hợp hai nguồn tín hiệu này.

Reranking có thể sắp xếp lại một tập ứng viên nhỏ để ưu tiên các đoạn sát câu hỏi hơn. Vì thường cần thêm bước tính toán, hãy đo mức cải thiện so với chi phí và độ trễ trước khi đưa vào production.

## 7. Đánh giá chất lượng truy xuất

Không đánh giá hệ thống chỉ bằng vài câu hỏi chạy thử hoặc cảm giác câu trả lời cuối cùng có vẻ hợp lý. Hãy chuẩn bị một tập truy vấn đại diện, xác định các chunk liên quan được mong đợi và chạy lại sau mỗi thay đổi cấu hình.

| Chỉ số | Câu hỏi được trả lời | Cách hiểu |
|---|---|---|
| **Precision@K** | Trong K kết quả đầu, có bao nhiêu kết quả là liên quan? | Cao khi danh sách trả về ít nội dung nhiễu. |
| **Recall@K** | Trong các kết quả liên quan đã biết, hệ thống tìm được bao nhiêu trong K vị trí đầu? | Cao khi ít bỏ sót nội dung cần thiết. |
| **MRR** | Kết quả liên quan đầu tiên xuất hiện sớm đến mức nào? | Hữu ích khi người dùng chủ yếu cần một kết quả đúng đầu danh sách. |
| **nDCG@K** | Các kết quả có mức độ liên quan khác nhau được xếp đúng thứ tự đến đâu? | Hữu ích khi có nhãn liên quan theo nhiều mức và vị trí đầu quan trọng hơn. |
| **Latency** | Một truy vấn mất bao lâu? | Nên đo riêng thời gian embedding, truy vấn database và các bước bổ sung. |
| **Cost per query / ingestion** | Mỗi truy vấn hoặc mỗi đợt nạp dữ liệu tốn bao nhiêu? | Giúp thấy ảnh hưởng của kích thước chunk, số lần gọi model và batch. |

Đánh giá retrieval riêng giúp xác định lỗi đến từ dữ liệu/chunking/embedding hay từ bước tạo câu trả lời. Khi so sánh hai cấu hình, hãy dùng cùng tập truy vấn, cùng tiêu chí gán nhãn và ghi lại phiên bản dữ liệu, model, metric, filter, Top K và threshold.

## 8. Những lỗi thường gặp

- **Dimension không khớp:** embedding model trả vector có số chiều khác cấu hình cột vector hoặc index. Kiểm tra cấu hình model, schema và migration.
- **Dùng hai model không tương thích:** dữ liệu được nạp bằng một model nhưng câu hỏi được embed bằng model khác. Giữ cấu hình thống nhất hoặc tạo lại toàn bộ embedding khi chuyển model.
- **Chunk mất ngữ cảnh:** nội dung bị cắt giữa tiêu đề và phần giải thích, hoặc bảng bị tách không giữ được cấu trúc. Kiểm tra chunk thực tế thay vì chỉ xem cấu hình splitter.
- **Metadata không nhất quán:** tên field, kiểu dữ liệu hoặc giá trị khác nhau giữa các đợt nạp. Chuẩn hóa schema metadata và kiểm thử filter.
- **Chọn threshold theo cảm tính:** score không có cùng ý nghĩa giữa các backend. Dùng tập truy vấn có nhãn để hiệu chỉnh.
- **K quá lớn:** trả về nhiều đoạn trùng lặp hoặc không liên quan, làm tăng độ trễ và lượng context. Điều chỉnh K, chunking, filter hoặc thêm reranking khi có bằng chứng.
- **Không đồng bộ khi cập nhật tài liệu:** chunk cũ vẫn tồn tại sau khi tài liệu nguồn thay đổi. Thiết kế định danh, versioning và quy trình xóa/cập nhật idempotent.
- **Lọc quyền quá muộn:** ứng dụng lấy dữ liệu của nhiều tenant rồi mới loại kết quả ở tầng hiển thị. Áp dụng điều kiện quyền trong truy vấn phía server và kiểm thử truy cập chéo.
- **Chỉ đo câu trả lời cuối:** không biết retrieval đã lấy đúng bằng chứng hay chưa. Ghi nhận và đánh giá danh sách chunk trước bước sinh câu trả lời.

## 9. Checklist trước khi chuyển sang phần thực hành nâng cao

- [ ] Giải thích được embedding, vector dimension, `EmbeddingModel`, `Document` và `VectorStore`.
- [ ] Phân biệt được chunking, metadata, indexing và retrieval.
- [ ] Mô tả được luồng nạp dữ liệu và luồng tìm kiếm bằng sơ đồ hoặc lời giải thích.
- [ ] Giải thích được khác biệt giữa cosine, Euclidean và inner product ở mức khái niệm.
- [ ] Biết `topK`, threshold và metadata filter tác động thế nào đến tập kết quả.
- [ ] Nêu được yêu cầu tương thích giữa embedding model và schema vector của PGvector.
- [ ] Biết cách truy ngược một chunk về tài liệu nguồn và xử lý khi tài liệu được cập nhật hoặc xóa.
- [ ] Có thể giải thích vì sao filter phân quyền phải được áp dụng ở phía server.
- [ ] Biết dùng Precision@K hoặc Recall@K để đánh giá retrieval trên tập truy vấn mẫu.
- [ ] Biết những yếu tố chính ảnh hưởng đến chi phí nạp dữ liệu, chi phí truy vấn và độ trễ.

Khi hoàn thành các mục trên, bạn đã có nền tảng để học sâu từng phần: cấu hình `EmbeddingModel`, thiết kế pipeline xử lý tài liệu, tích hợp PGvector, xây dựng filter và đánh giá chất lượng truy xuất trong ứng dụng Spring AI.
