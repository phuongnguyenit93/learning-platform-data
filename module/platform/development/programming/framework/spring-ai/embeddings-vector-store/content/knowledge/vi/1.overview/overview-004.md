# Vai trò của Spring AI trong việc kết nối mô hình embeddings với kho vector

Trong một ứng dụng tìm kiếm ngữ nghĩa hoặc Retrieval-Augmented Generation (RAG), mô hình embeddings và kho vector đảm nhiệm hai công việc khác nhau. Mô hình embeddings chuyển văn bản thành các vector số để biểu diễn ý nghĩa; kho vector lưu những vector đó cùng nội dung và metadata, sau đó tìm các mục gần với câu truy vấn. Spring AI cung cấp lớp tích hợp để ứng dụng Spring sử dụng hai thành phần này qua những API Java thống nhất.

Nhờ Spring AI, mã nghiệp vụ có thể làm việc với các khái niệm như **EmbeddingModel**, **Document** và **VectorStore** mà không phải tự triển khai toàn bộ quy trình gọi mô hình, chuyển đổi dữ liệu và truy vấn từng hệ quản trị vector. Ứng dụng vẫn cần lựa chọn mô hình, thiết kế cách chia tài liệu, cấu hình kho dữ liệu và kiểm soát quyền truy cập phù hợp với bài toán.

## 1. Vì sao cần kết nối embeddings với kho vector?

Tìm kiếm từ khóa thường dựa vào việc văn bản truy vấn và tài liệu có những từ giống nhau. Cách này hữu ích khi người dùng biết chính xác thuật ngữ cần tìm, nhưng có thể bỏ sót tài liệu diễn đạt cùng ý bằng từ ngữ khác.

Tìm kiếm ngữ nghĩa biểu diễn văn bản thành vector trong một không gian nhiều chiều. Những đoạn văn có ý nghĩa gần nhau thường có vector gần nhau theo một độ đo tương đồng hoặc khoảng cách được hệ thống hỗ trợ. Ví dụ, truy vấn “cách khôi phục mật khẩu” có thể tìm được tài liệu nói về “quy trình đặt lại thông tin đăng nhập”, dù hai câu không dùng cùng cụm từ.

Để thực hiện quy trình này, ứng dụng cần phối hợp hai năng lực:

- **Tạo biểu diễn ngữ nghĩa:** chuyển nội dung tài liệu và câu hỏi thành vector bằng một mô hình embeddings.
- **Lưu trữ và truy xuất vector:** lưu vector, nội dung liên quan và metadata; tìm các vector phù hợp với vector truy vấn.

Nếu tự tích hợp từng nhà cung cấp, ứng dụng phải xử lý riêng cách gọi mô hình, định dạng dữ liệu, thao tác ghi và cú pháp tìm kiếm. Spring AI giảm phần mã kết nối đó bằng các abstraction chung, trong khi vẫn cho phép chọn nhà cung cấp mô hình và công nghệ lưu trữ phù hợp.

## 2. Ba thành phần chính trong Spring AI

### 2.1. EmbeddingModel: chuyển văn bản thành vector

**EmbeddingModel** là abstraction đại diện cho mô hình tạo embeddings. Đầu vào là văn bản hoặc tập văn bản; đầu ra là các vector số có số chiều do mô hình quy định. Mỗi vector là biểu diễn được mô hình học từ dữ liệu huấn luyện, không phải bản dịch trực tiếp của từng từ thành một con số.

Mô hình embeddings thường được dùng ở hai thời điểm:

1. **Khi nạp dữ liệu:** tạo vector cho từng đoạn tài liệu để có thể lưu và tìm kiếm.
2. **Khi truy vấn:** tạo vector cho câu hỏi để so sánh với các vector tài liệu đã lưu.

Hai thời điểm này cần dùng cùng mô hình hoặc các mô hình được thiết kế tương thích trong cùng không gian vector. Nếu thay mô hình hoặc thay đổi số chiều embeddings, các vector cũ có thể không còn so sánh được với vector mới. Khi đó cần đánh giá và thường phải tạo lại embeddings, đồng thời xây dựng lại index tương ứng.

**EmbeddingModel** không chịu trách nhiệm quản lý vòng đời tài liệu hay lưu trữ kết quả tìm kiếm. Nó tập trung vào việc tạo biểu diễn vector.

### 2.2. Document: đơn vị dữ liệu được đưa vào kho vector

Spring AI dùng **Document** để đóng gói nội dung văn bản cùng metadata. Nội dung có thể là một đoạn được tách từ tài liệu lớn; metadata có thể chứa nguồn, loại tài liệu, mã khách hàng, ngôn ngữ, phiên bản hoặc thông tin phân loại.

Metadata giúp ứng dụng:

- Lọc kết quả theo loại tài liệu, nguồn hoặc trạng thái.
- Giới hạn truy xuất theo tenant hay phạm vi người dùng được phép xem.
- Truy ngược kết quả về tài liệu gốc để hiển thị nguồn hoặc cập nhật dữ liệu.
- Quản lý phiên bản và hỗ trợ xóa, thay thế những đoạn đã lỗi thời.

**Document** là đơn vị trao đổi giữa tầng xử lý nội dung và **VectorStore**. Việc trích xuất văn bản, làm sạch, chia chunk và xác định metadata thường thuộc trách nhiệm của pipeline nạp dữ liệu trong ứng dụng.

### 2.3. VectorStore: lưu trữ và tìm kiếm theo độ tương đồng

**VectorStore** là abstraction của Spring AI cho thao tác với kho vector. Các phương thức thường dùng gồm:

- **add(...):** thêm các Document vào kho.
- **similaritySearch(...):** tìm các tài liệu gần với nội dung truy vấn.
- **delete(...):** xóa các mục đã lưu theo định danh.

Với những triển khai **VectorStore** thông dụng của Spring AI, adapter được cấu hình cùng **EmbeddingModel** sẽ tạo embeddings cho tài liệu khi ghi và tạo embedding cho câu truy vấn khi tìm kiếm. Sau đó adapter trao đổi với hệ quản trị vector để lưu hoặc truy xuất dữ liệu. Chi tiết triển khai và khả năng hỗ trợ có thể khác nhau theo adapter và nhà cung cấp.

Ứng dụng làm việc với abstraction **VectorStore**, còn adapter cụ thể đảm nhiệm giao tiếp với công nghệ lưu trữ. Chẳng hạn, một ứng dụng có thể sử dụng PGvector để lưu vector trong PostgreSQL. Việc thay đổi backend vẫn cần kiểm tra các khác biệt về kiểu dữ liệu, metadata filter, index, metric và cấu hình, nhưng phần mã nghiệp vụ có thể giữ cách gọi ở mức abstraction.

### 2.4. Spring AI đóng vai trò lớp tích hợp

Spring AI kết nối các thành phần trên thông qua:

- **API thống nhất:** cung cấp các interface và kiểu dữ liệu chung để mã ứng dụng không phải phụ thuộc trực tiếp vào API riêng của từng nhà cung cấp.
- **Tích hợp Spring Boot:** các starter và auto-configuration phù hợp có thể tạo bean cho mô hình embeddings và kho vector dựa trên dependency cùng cấu hình ứng dụng.
- **Dependency injection:** service có thể nhận **EmbeddingModel** hoặc **VectorStore** qua constructor, thuận tiện cho việc kiểm thử và thay thế cấu hình.
- **Truy vấn có điều kiện:** **SearchRequest** cho phép mô tả truy vấn, số lượng kết quả, ngưỡng tương đồng và biểu thức lọc metadata khi adapter hỗ trợ.

Spring AI không tự quyết định tài liệu nào cần được nạp, cách chia chunk nào là tốt nhất hay người dùng nào được xem dữ liệu nào. Những quyết định đó thuộc thiết kế ứng dụng và cấu hình hạ tầng.

## 3. Luồng dữ liệu từ tài liệu đến kết quả tìm kiếm

Hai luồng chính là nạp dữ liệu và truy xuất dữ liệu. Cả hai cùng sử dụng mô hình embeddings để đưa văn bản vào một không gian vector nhất quán.

~~~mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Trích xuất, làm sạch và chia chunk"]
    B --> C["Tạo Document kèm metadata"]
    C --> D["VectorStore.add"]
    D --> E["EmbeddingModel tạo vector"]
    E --> F[("Kho vector")]

    Q["Câu hỏi của người dùng"] --> S["VectorStore.similaritySearch"]
    S --> M["EmbeddingModel tạo vector truy vấn"]
    M --> F
    F --> R["Các Document phù hợp nhất"]
    R --> P["Ứng dụng sử dụng kết quả"]
~~~

### 3.1. Nạp tài liệu

Một pipeline nạp dữ liệu thường thực hiện các bước sau:

1. Nhận tài liệu từ file, cơ sở dữ liệu, trang web hoặc nguồn nghiệp vụ.
2. Trích xuất nội dung, chuẩn hóa văn bản và loại bỏ phần không cần thiết.
3. Chia tài liệu thành các chunk có kích thước phù hợp. Có thể tạo phần chồng lấn giữa các chunk để giữ ngữ cảnh ở ranh giới đoạn.
4. Tạo **Document** cho mỗi chunk, gắn metadata cần thiết.
5. Gọi **VectorStore.add(...)**. Với adapter được cấu hình theo cách thông dụng, Spring AI phối hợp với **EmbeddingModel** để tạo vector rồi yêu cầu kho vector lưu vector cùng dữ liệu tài liệu.

Chia chunk trước khi tạo embeddings giúp một tài liệu dài được biểu diễn thành những đơn vị có ngữ cảnh tập trung hơn. Nếu lưu cả tài liệu quá dài thành một vector, kết quả tìm kiếm có thể khó xác định đúng phần thông tin cần thiết.

### 3.2. Truy xuất theo câu hỏi

Khi người dùng đặt câu hỏi, ứng dụng gửi nội dung truy vấn cùng các điều kiện tìm kiếm đến **VectorStore**. Adapter tạo embedding cho câu hỏi, tìm các vector gần nhất trong kho và trả về những **Document** tương ứng.

Kết quả thường được giới hạn bằng số lượng hàng đầu (**topK**), ngưỡng tương đồng và bộ lọc metadata. Ứng dụng có thể dùng các đoạn được tìm thấy để hiển thị trực tiếp hoặc đưa vào ngữ cảnh cho mô hình ngôn ngữ trong một quy trình RAG.

Tìm kiếm vector chỉ cung cấp các đoạn có khả năng liên quan. Nó không tự xác minh câu trả lời, không thay thế kiểm tra quyền truy cập và cũng không bảo đảm mọi kết quả đều đúng với ý định người dùng.

## 4. Ví dụ: nạp và tìm kiếm tài liệu qua VectorStore

Giả sử ứng dụng quản lý các hướng dẫn nội bộ. Pipeline đã trích xuất văn bản và chia tài liệu thành các chunk. Mỗi chunk có nội dung, nguồn và danh mục. Các bean **VectorStore** đã được cấu hình bằng starter và thông tin kết nối phù hợp với mô hình embeddings cùng kho vector mà ứng dụng chọn.

Ví dụ sau tập trung vào API ở tầng nghiệp vụ; cấu hình cụ thể của nhà cung cấp được đặt riêng trong cấu hình Spring Boot.

~~~java
import java.util.List;
import java.util.Map;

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

    public void index(List<KnowledgeChunk> chunks) {
        List<Document> documents = chunks.stream()
                .map(chunk -> new Document(
                        chunk.text(),
                        Map.of(
                                "source", chunk.source(),
                                "category", chunk.category()
                        )
                ))
                .toList();

        if (!documents.isEmpty()) {
            vectorStore.add(documents);
        }
    }

    public List<Document> searchGuides(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.72)
                .filterExpression("category == 'guide'")
                .build();

        return vectorStore.similaritySearch(request);
    }
}

record KnowledgeChunk(String text, String source, String category) {
}
~~~

Trong ví dụ:

- Constructor injection giúp Spring cung cấp bean **VectorStore** đã cấu hình.
- Mỗi chunk được chuyển thành một **Document**, trong đó nội dung là văn bản cần tìm kiếm và metadata lưu nguồn cùng danh mục.
- **vectorStore.add(documents)** chuyển các tài liệu đến adapter để tạo embeddings và lưu vào kho theo cấu hình.
- **SearchRequest** mô tả câu hỏi, giới hạn tối đa năm kết quả, đặt ngưỡng tương đồng minh họa và lọc theo danh mục **guide**.
- **similaritySearch(request)** trả về các **Document** phù hợp để service tiếp tục xử lý.

Giá trị ngưỡng **0.72** chỉ có tính minh họa. Ý nghĩa và thang điểm phụ thuộc vào adapter, metric và cách triển khai tìm kiếm. Cần đo trên bộ câu hỏi thực tế để chọn ngưỡng phù hợp. Cú pháp metadata filter cũng cần đối chiếu với khả năng của vector store đang sử dụng.

Trong ứng dụng nhiều tenant, điều kiện lọc cần được tạo từ danh tính và quyền đã xác thực ở phía máy chủ. Không nhận trực tiếp biểu thức filter tùy ý từ người dùng. Bộ lọc ở tầng truy xuất cần được kết hợp với kiểm soát quyền ở tầng nghiệp vụ và cơ chế bảo vệ dữ liệu của hệ thống.

## 5. Ranh giới trách nhiệm giữa Spring AI và ứng dụng

Phân chia trách nhiệm rõ ràng giúp tránh kỳ vọng rằng chỉ cần cấu hình một **VectorStore** là toàn bộ hệ thống tìm kiếm đã hoàn chỉnh.

| Thành phần | Trách nhiệm chính | Ví dụ công việc |
|---|---|---|
| Ứng dụng | Điều phối nghiệp vụ và quản lý dữ liệu nguồn | Chọn tài liệu, xác thực quyền, lên lịch nạp lại |
| Pipeline xử lý tài liệu | Chuẩn hóa và chia nội dung | Trích xuất PDF, loại bỏ phần thừa, chia chunk |
| **EmbeddingModel** | Tạo biểu diễn vector | Tạo vector cho chunk và câu truy vấn |
| **Document** | Đóng gói nội dung và metadata | Lưu đoạn văn, nguồn và danh mục |
| **VectorStore** | Cung cấp thao tác lưu và truy xuất vector | Thêm, tìm kiếm, xóa tài liệu |
| Hệ quản trị vector | Lưu dữ liệu và thực thi truy vấn theo khả năng backend | Quản lý collection/table, index và metric |
| Tầng RAG hoặc giao diện | Sử dụng kết quả truy xuất | Xếp hạng bổ sung, dựng prompt, hiển thị nguồn |

Spring AI giúp thống nhất cách ứng dụng gọi mô hình và kho vector. Chất lượng tìm kiếm vẫn phụ thuộc vào mô hình embeddings, dữ liệu đầu vào, cách chia chunk, metadata, cấu hình index và cách đánh giá kết quả.

## 6. Những điểm cần thiết kế khi triển khai

### Chọn mô hình embeddings phù hợp

Đánh giá mô hình theo ngôn ngữ của dữ liệu, chất lượng trên miền nghiệp vụ, số chiều vector, độ trễ, giới hạn kích thước đầu vào và chi phí. Với dữ liệu tiếng Việt, nên kiểm thử bằng câu hỏi và tài liệu tiếng Việt thực tế thay vì chỉ dựa vào kết quả benchmark tổng quát.

Mô hình dùng lúc nạp dữ liệu và lúc truy vấn phải tương thích. Cần ghi nhận tên mô hình, phiên bản và số chiều trong quy trình vận hành để có thể tái tạo hoặc lập kế hoạch re-embedding khi thay đổi.

### Chọn kích thước chunk và metadata

Chunk quá dài có thể chứa nhiều chủ đề khiến vector kém tập trung; chunk quá ngắn có thể mất ngữ cảnh. Kích thước phù hợp phụ thuộc vào cấu trúc tài liệu và mô hình. Nên thử nghiệm nhiều cấu hình với cùng một tập câu hỏi đánh giá.

Metadata cần đủ để lọc, phân quyền và truy nguồn. Tránh đưa thông tin nhạy cảm vào metadata nếu không cần thiết; đồng thời không coi metadata filter là cơ chế phân quyền duy nhất.

### Đồng bộ dữ liệu và xử lý cập nhật

Khi tài liệu nguồn thay đổi, ứng dụng cần xác định các chunk cũ phải được cập nhật hoặc xóa. Nên có định danh ổn định cho tài liệu và phiên bản, theo dõi trạng thái xử lý, xử lý retry có kiểm soát và tránh tạo bản ghi trùng khi một tác vụ nạp được chạy lại.

Nếu thay mô hình embeddings, cần đánh giá khả năng tương thích trước khi trộn vector mới và cũ trong cùng index. Khi số chiều hoặc không gian vector thay đổi, thường cần tạo index mới hoặc tái tạo dữ liệu embeddings cho toàn bộ phạm vi liên quan.

### Cấu hình index và đánh giá truy xuất

Vector store có thể cung cấp nhiều metric và loại index khác nhau. Cần chọn cấu hình tương thích với mô hình, quy mô dữ liệu, yêu cầu độ trễ và chất lượng mong muốn. Không nên xem điểm tương đồng giữa các backend là thang đo có thể so sánh trực tiếp.

Đánh giá bằng một tập câu hỏi có đáp án hoặc tài liệu liên quan đã biết. Theo dõi các chỉ số như tỷ lệ tìm thấy tài liệu phù hợp trong top K, độ chính xác của kết quả, độ trễ, số lượng token được đưa vào RAG và chi phí tạo embeddings. Điều chỉnh **topK**, ngưỡng tương đồng, chunking và filter dựa trên dữ liệu đánh giá.

### Bảo mật và quyền truy cập

Vector store có thể chứa nội dung nghiệp vụ đã được chuyển thành embeddings. Vector không làm dữ liệu trở nên vô hại hoặc tự động ẩn danh. Cần áp dụng xác thực, phân quyền, mã hóa, quản lý bí mật kết nối, chính sách lưu giữ và xóa dữ liệu phù hợp.

Với dữ liệu phân tách theo tenant hoặc người dùng, ứng dụng phải xác định phạm vi được phép truy vấn từ thông tin xác thực đáng tin cậy. Không cho phép người dùng tự thay đổi filter để truy cập dữ liệu của phạm vi khác. Cũng cần kiểm thử các trường hợp tài liệu bị thu hồi quyền hoặc xóa khỏi nguồn nhưng vẫn còn trong kho vector.

## 7. Spring AI trong một kiến trúc RAG

Trong RAG, Spring AI giúp kết nối tầng truy xuất với mô hình embeddings và vector store. Khi có câu hỏi, ứng dụng tìm các **Document** liên quan, kiểm tra quyền và mức phù hợp, rồi chọn những đoạn cần thiết để đưa vào prompt cho mô hình ngôn ngữ. Mô hình ngôn ngữ sử dụng ngữ cảnh đó để tạo câu trả lời; ứng dụng có thể hiển thị kèm nguồn tài liệu.

Quy trình có thể được nhìn theo ba phần:

1. **Ingestion:** tài liệu được trích xuất, chia chunk, tạo **Document**, embedding và lưu vào vector store.
2. **Retrieval:** câu hỏi được embedding, so khớp với vector đã lưu và trả về các đoạn phù hợp.
3. **Generation:** ứng dụng chọn ngữ cảnh, dựng prompt và gọi mô hình ngôn ngữ để tạo câu trả lời.

**VectorStore** giải quyết phần lưu trữ và truy xuất ngữ nghĩa. Việc chọn kết quả cuối cùng, kiểm tra quyền, quản lý prompt, gọi mô hình sinh và kiểm chứng câu trả lời vẫn cần được thiết kế trong quy trình RAG của ứng dụng.

## 8. Khi nào abstraction của Spring AI hữu ích?

Spring AI đặc biệt hữu ích khi ứng dụng Spring cần thử nghiệm hoặc vận hành các mô hình embeddings và vector store từ nhiều nhà cung cấp, đồng thời muốn giữ mã nghiệp vụ ở mức API chung. Ví dụ, nhóm phát triển có thể bắt đầu với một vector store phù hợp môi trường thử nghiệm rồi đánh giá việc chuyển sang PGvector hoặc một backend khác khi yêu cầu vận hành thay đổi.

Trước khi chuyển backend, cần xác minh adapter đích hỗ trợ các tính năng ứng dụng đang dùng: metadata filter, xóa theo ID, loại metric, giới hạn batch, cơ chế index, khả năng lưu metadata và hành vi trả về kết quả. Abstraction giúp giảm phụ thuộc, nhưng không xóa bỏ khác biệt vận hành giữa các hệ thống.

Nếu ứng dụng chỉ cần tìm kiếm từ khóa hoặc dữ liệu có cấu trúc với điều kiện chính xác, cơ sở dữ liệu quan hệ hay công cụ tìm kiếm truyền thống có thể phù hợp hơn. Embeddings và vector store phát huy giá trị khi mức độ liên quan về ngữ nghĩa là một yêu cầu quan trọng.

## 9. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không ghi được vector | Chưa cấu hình đúng bean, thông tin kết nối hoặc schema | Kiểm tra dependency, cấu hình và quyền truy cập backend |
| Lỗi không tương thích số chiều | Model và index dùng kích thước vector khác nhau | Đồng bộ cấu hình; tạo lại embeddings/index khi cần |
| Kết quả tìm kiếm kém liên quan | Chunk chưa hợp lý, model không phù hợp hoặc dữ liệu nhiễu | Kiểm tra dữ liệu, thử chunking và model trên bộ đánh giá |
| Không tìm thấy tài liệu mong đợi | Ngưỡng quá cao, filter quá chặt hoặc tài liệu chưa được nạp | Kiểm tra trạng thái ingestion, filter, **topK** và threshold |
| Trả về dữ liệu ngoài phạm vi người dùng | Thiếu hoặc áp dụng sai điều kiện phân quyền | Xác định filter từ ngữ cảnh xác thực phía máy chủ và kiểm thử phân tách tenant |
| Dữ liệu cũ vẫn xuất hiện | Quy trình cập nhật hoặc xóa vector chưa đồng bộ | Theo dõi phiên bản tài liệu và xử lý xóa/cập nhật theo định danh ổn định |

Khi điều tra lỗi, nên kiểm tra lần lượt từ pipeline tài liệu, model embeddings, cấu hình **VectorStore**, dữ liệu đã lưu, filter truy vấn đến bước sử dụng kết quả. Cách này giúp xác định lỗi nằm ở khâu tạo vector, lưu trữ, truy xuất hay xử lý nghiệp vụ.

## 10. Kết luận

Spring AI đóng vai trò lớp kết nối giữa mô hình embeddings và kho vector trong ứng dụng Spring. **EmbeddingModel** tạo vector từ văn bản, **Document** mang nội dung cùng metadata, còn **VectorStore** cung cấp API để thêm, tìm kiếm và xóa dữ liệu. Các adapter và cấu hình Spring Boot giúp ứng dụng tích hợp những nhà cung cấp cụ thể qua một cách sử dụng nhất quán.

Để hệ thống tìm kiếm ngữ nghĩa hoạt động tốt, cần phối hợp abstraction của Spring AI với pipeline tài liệu có chất lượng, mô hình embeddings tương thích, metadata có ích, cấu hình vector store phù hợp và cơ chế phân quyền rõ ràng. Khi những phần này được thiết kế và đánh giá cùng nhau, Spring AI trở thành nền tảng tích hợp thuận tiện cho tìm kiếm ngữ nghĩa và tầng retrieval của các ứng dụng RAG.
