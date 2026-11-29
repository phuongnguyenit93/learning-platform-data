# Tạo SearchRequest bằng builder và cấu hình các tham số truy xuất

Trong Spring AI, `SearchRequest` mô tả một yêu cầu tìm kiếm gửi tới `VectorStore`. Thay vì gọi tìm kiếm chỉ với một chuỗi câu hỏi, ứng dụng có thể tạo request bằng `SearchRequest.builder()` để kiểm soát nội dung truy vấn, số kết quả tối đa, ngưỡng tương đồng và điều kiện lọc metadata.

Các tham số này ảnh hưởng trực tiếp tới tập document được trả về. `query` mô tả điều người dùng muốn tìm; `topK` giới hạn số kết quả; `similarityThreshold` loại những kết quả có mức tương đồng thấp hơn ngưỡng; `filterExpression` thu hẹp dữ liệu theo metadata. Cần hiểu từng tham số và cách chúng phối hợp để cân bằng độ chính xác, độ bao phủ, độ trễ và chi phí trong ứng dụng Spring AI sử dụng `EmbeddingModel` và `VectorStore`.

## 1. SearchRequest nằm ở đâu trong luồng truy xuất?

Khi ứng dụng gọi `VectorStore.similaritySearch(SearchRequest)`, vector store nhận request, dùng `EmbeddingModel` đã được cấu hình để tạo vector cho câu truy vấn dạng text, sau đó gửi vector cùng các điều kiện truy xuất tới backend. Backend thực hiện tìm kiếm tương đồng và trả về các document phù hợp.

```mermaid
flowchart TD
    A["Câu hỏi và điều kiện nghiệp vụ"] --> B["SearchRequest.builder()"]
    B --> C["SearchRequest"]
    C --> D["VectorStore.similaritySearch()"]
    D --> E["EmbeddingModel: tạo query vector"]
    E --> F["Vector database"]
    F --> G["Áp dụng filter và xếp hạng tương đồng"]
    G --> H["Tối đa topK Document"]
```

`SearchRequest` là đối tượng mô tả tham số truy xuất, không phải vector embedding. Ứng dụng cung cấp câu hỏi bằng văn bản; trong luồng semantic search thông thường, vector store gọi `EmbeddingModel` để tạo query embedding. Việc tạo request không tự gọi model và cũng không truy cập database; quá trình tìm kiếm bắt đầu khi service gọi `similaritySearch(request)`.

## 2. Tạo request cơ bản bằng builder

Ví dụ tối thiểu:

```java
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
        .query("Cách cấu hình kết nối PostgreSQL trong Spring Boot?")
        .build();
```

Builder cho phép thiết lập từng tham số rồi gọi `build()` để tạo đối tượng request bất biến dùng cho thao tác truy xuất. Trong code nghiệp vụ, nên đặt request gần với nơi gọi `VectorStore` để người đọc thấy rõ câu hỏi và chính sách tìm kiếm áp dụng.

Ví dụ service hoàn chỉnh:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeSearchService {

    private final VectorStore vectorStore;

    KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.70)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Các con số trong ví dụ chỉ là điểm khởi đầu để minh họa. Giá trị `topK` và `similarityThreshold` cần được điều chỉnh bằng dữ liệu truy vấn thực tế. API builder có thể thay đổi giữa các release Spring AI; hãy đồng bộ dependency bằng BOM và kiểm tra tài liệu đúng phiên bản dự án sử dụng.

## 3. Các tham số chính của SearchRequest

Trong luồng similarity search bằng text, những tham số thường dùng gồm:

| Tham số | Ý nghĩa | Tác động tới kết quả |
|---|---|---|
| `query` | Văn bản người dùng muốn tìm | Được embedding để tạo vector truy vấn |
| `topK` | Số kết quả tối đa cần lấy | Giới hạn số document trả về |
| `similarityThreshold` | Ngưỡng tương đồng tối thiểu | Loại kết quả không đạt mức tương đồng yêu cầu |
| `filterExpression` | Điều kiện lọc theo metadata | Thu hẹp tập document được phép xét |

Không nên nhầm lẫn các tham số. `topK` điều khiển số lượng kết quả tối đa; `similarityThreshold` điều khiển mức tương đồng tối thiểu; `filterExpression` điều khiển phạm vi dữ liệu. Một request có thể dùng riêng từng tham số hoặc kết hợp cả ba.

## 4. query: nội dung cần tìm

`query` là câu hoặc cụm văn bản được dùng để tìm kiếm. Trong semantic search, nội dung này được chuyển thành embedding rồi so sánh với vector của các document đã lưu.

Ví dụ:

```java
SearchRequest request = SearchRequest.builder()
        .query("Làm sao khôi phục kết nối database sau khi thay mật khẩu?")
        .topK(5)
        .build();
```

Query nên thể hiện đủ ý định và ngữ cảnh để embedding model tạo biểu diễn hữu ích. Một truy vấn quá ngắn như `database` có thể bao phủ quá nhiều chủ đề. Một truy vấn có quá nhiều nội dung không liên quan có thể làm tín hiệu chính bị loãng.

Một số nguyên tắc khi chuẩn bị query:

- Giữ nguyên mã lỗi, tên API, phiên bản và định danh nếu chúng là điều kiện quan trọng.
- Viết rõ triệu chứng hoặc mục tiêu thay vì chỉ đưa một từ khóa chung chung.
- Không thêm thông tin không liên quan chỉ để làm câu hỏi dài hơn.
- Dùng ngôn ngữ phù hợp với dữ liệu và embedding model; nếu kho dữ liệu đa ngôn ngữ, hãy đánh giá truy vấn giữa các ngôn ngữ.
- Kiểm tra query rỗng hoặc chỉ chứa khoảng trắng trước khi tạo request.

Semantic search phù hợp khi người dùng diễn đạt cùng một ý bằng từ ngữ khác với tài liệu. Với mã định danh hoặc cụm từ bắt buộc khớp chính xác, có thể kết hợp keyword search hoặc metadata filter để tránh phụ thuộc riêng vào vector.

## 5. topK: giới hạn số kết quả tối đa

`topK` xác định số document tối đa mà ứng dụng muốn nhận từ một lần tìm kiếm. Ví dụ `.topK(5)` yêu cầu tối đa năm kết quả có thứ hạng cao nhất thỏa các điều kiện truy xuất.

```java
SearchRequest request = SearchRequest.builder()
        .query("Cách cấu hình connection pool cho PostgreSQL?")
        .topK(8)
        .build();
```

`topK` là giới hạn trên, không phải cam kết luôn có đủ số lượng. Backend có thể trả ít hơn nếu index có ít document, filter thu hẹp phạm vi hoặc ngưỡng tương đồng loại bỏ các kết quả còn lại.

### Chọn topK theo mục tiêu

| Giá trị tương đối | Khi cân nhắc | Đánh đổi |
|---|---|---|
| Nhỏ | Câu hỏi hẹp, UI chỉ hiển thị vài kết quả, cần giảm lượng ngữ cảnh | Nhanh và gọn hơn, nhưng có thể bỏ sót tài liệu liên quan |
| Trung bình | Tìm kiếm tri thức thông thường | Cân bằng giữa độ bao phủ và lượng kết quả cần xử lý |
| Lớn | Tạo candidate set cho reranking hoặc phân tích nhiều nguồn | Có thể tăng độ bao phủ, nhưng tăng latency và lượng dữ liệu cần xử lý |

Với ứng dụng RAG, `topK` thường được chọn theo tổng ngân sách context của mô hình sinh câu trả lời. Nếu mỗi chunk dài, lấy quá nhiều kết quả có thể làm prompt vượt giới hạn hoặc đưa nhiều nội dung trùng lặp vào context. Nếu lấy quá ít, hệ thống có thể thiếu điều kiện hoặc bằng chứng cần thiết.

Không nên tăng `topK` để bù cho chunking kém hoặc index nhiễu. Hãy kiểm tra chất lượng chunk và xếp hạng trước khi tăng số lượng kết quả.

## 6. similarityThreshold: ngưỡng tương đồng tối thiểu

`similarityThreshold` quy định mức tương đồng tối thiểu mà kết quả cần đạt để được giữ lại. Trong API Spring AI, giá trị được biểu diễn theo thang tương đồng chuẩn hóa; các ví dụ thường dùng số trong khoảng 0.0 đến 1.0. Ý nghĩa chính xác của điểm số và cách backend chuyển đổi giữa similarity với distance phụ thuộc vector store implementation.

Ví dụ:

```java
SearchRequest request = SearchRequest.builder()
        .query("Quy trình xử lý lỗi xác thực database")
        .topK(10)
        .similarityThreshold(0.75)
        .build();
```

Ngưỡng cao thường làm kết quả chặt hơn, giảm các document ít liên quan nhưng cũng có thể loại bỏ tài liệu hữu ích được diễn đạt khác. Ngưỡng thấp có thể tăng recall nhưng làm danh sách kết quả nhiễu hơn.

### Threshold không phải xác suất đúng

Điểm tương đồng 0.75 không có nghĩa tài liệu có 75% xác suất trả lời đúng câu hỏi. Đây là tín hiệu xếp hạng được tính từ vector theo cách đo và ánh xạ của implementation. Một tài liệu có điểm cao vẫn có thể sai phiên bản, sai điều kiện hoặc chỉ cùng chủ đề mà không trả lời đúng ý định.

Không nên sao chép cùng một ngưỡng số sang mọi embedding model và vector database. Cùng một ngưỡng có thể cho phân bố kết quả khác nhau khi thay model, metric hoặc adapter. Cần đánh giá bằng tập truy vấn đã gắn nhãn và kiểm tra cách implementation áp dụng threshold.

### Khi nào nên dùng threshold?

- Khi muốn loại bỏ các kết quả quá xa về ngữ nghĩa.
- Khi hệ thống cần trả trạng thái “không tìm thấy đủ nội dung phù hợp” thay vì luôn lấy một số document bất kể chất lượng.
- Khi đã có tập truy vấn đại diện để hiệu chỉnh ngưỡng.
- Khi nghiệp vụ chấp nhận trả ít kết quả hơn nếu không có tài liệu đạt mức liên quan yêu cầu.

Nếu đặt ngưỡng quá cao, một truy vấn có thể trả danh sách rỗng dù index vẫn có dữ liệu. Khi đó cần kiểm tra threshold, model, query, metadata filter và chất lượng tài liệu trước khi kết luận không có thông tin.

## 7. filterExpression: lọc theo metadata

`filterExpression` giới hạn các document mà vector store được phép xét dựa trên metadata. Ví dụ, hệ thống chỉ muốn tìm tài liệu đã xuất bản của tenant hiện tại hoặc chỉ tìm trong nhóm tài liệu hướng dẫn.

```java
SearchRequest request = SearchRequest.builder()
        .query("Cách cấu hình kết nối PostgreSQL?")
        .topK(5)
        .similarityThreshold(0.65)
        .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
        .build();
```

Biểu thức trên minh họa lọc theo hai metadata: `tenantId` và `status`. Metadata tương ứng phải được lưu cùng document trong quá trình ingest. Nếu một field không tồn tại, sai kiểu dữ liệu hoặc không được backend hỗ trợ filter, kết quả có thể không như mong đợi hoặc request có thể thất bại.

### Filter khác query như thế nào?

`query` được embedding để tìm nội dung gần nghĩa. `filterExpression` được dùng như điều kiện cấu trúc để giới hạn tập bản ghi. Ví dụ:

- Query: “Hướng dẫn xử lý lỗi kết nối database”.
- Filter: `tenantId == 'tenant-a' && status == 'PUBLISHED'`.

Query trả lời câu hỏi “nội dung nào gần với ý định tìm kiếm?”. Filter trả lời câu hỏi “những bản ghi nào được phép tham gia tìm kiếm?”. Không nên đưa tenant ID hoặc trạng thái vào query text thay cho filter, vì embedding không bảo đảm thực hiện điều kiện phân quyền hay lọc chính xác.

### Cú pháp filter phụ thuộc backend

Spring AI cung cấp biểu thức filter ở tầng abstraction, nhưng khả năng và cách dịch biểu thức phụ thuộc vector store. Các toán tử phổ biến có thể gồm so sánh bằng/khác, so sánh số, kết hợp điều kiện và kiểm tra tập giá trị; không phải backend nào cũng hỗ trợ đầy đủ cùng một tập cú pháp.

Hãy kiểm tra tài liệu adapter đang dùng, kiểu dữ liệu metadata và cách backend triển khai filter. Biểu thức filter của Spring AI không phải SQL tùy ý và không nên được nối trực tiếp từ chuỗi do người dùng gửi lên.

Trong ứng dụng nhiều tenant, giá trị tenant và quyền truy cập phải được lấy từ security context đã xác thực. Không tin `tenantId` do client tự khai báo. Filter giúp giới hạn truy xuất nhưng không thay thế kiểm tra authorization ở tầng nghiệp vụ.

## 8. Kết hợp topK, threshold và filterExpression

Ba tham số này giải quyết ba vấn đề khác nhau và thường được dùng cùng nhau:

1. Filter xác định phạm vi document được phép xét.
2. Similarity search xếp hạng các document theo độ gần với query.
3. Threshold loại các kết quả không đạt mức tương đồng tối thiểu.
4. TopK giới hạn số kết quả tối đa được trả về.

Ví dụ một request cho kho tri thức nội bộ:

```java
SearchRequest request = SearchRequest.builder()
        .query("Cách khôi phục dịch vụ sau khi secret database hết hạn?")
        .topK(6)
        .similarityThreshold(0.68)
        .filterExpression("tenantId == 'tenant-a' && visibility == 'INTERNAL'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Request này yêu cầu tối đa sáu document, có mức tương đồng đạt ngưỡng đã chọn và thuộc phạm vi metadata chỉ định. Kết quả thực tế có thể ít hơn sáu.

Không nên diễn giải thứ tự thực thi nội bộ như một chuỗi cố định cho mọi backend. Vector store có thể đẩy filter xuống database, áp dụng threshold trong truy vấn hoặc xử lý một phần ở adapter. Điều quan trọng ở tầng ứng dụng là hiểu điều kiện mong muốn và xác minh implementation trả về kết quả thỏa điều kiện đó.

## 9. Xây dựng SearchRequest từ tham số nghiệp vụ

Trong ứng dụng thật, `topK`, threshold và filter thường phụ thuộc loại tìm kiếm. Có thể gom chính sách này vào một service để tránh mỗi controller tự đặt giá trị khác nhau.

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.stereotype.Component;

@Component
class SearchRequestFactory {

    SearchRequest knowledgeRequest(String query, String trustedTenantId) {
        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        // Ví dụ minh họa; tenant phải lấy từ ngữ cảnh đã xác thực.
        String filter = "tenantId == '" + trustedTenantId + "'";

        return SearchRequest.builder()
                .query(query.trim())
                .topK(5)
                .similarityThreshold(0.70)
                .filterExpression(filter)
                .build();
    }
}
```

Đây là ví dụ tối giản. Trong production, không nên ghép chuỗi filter từ dữ liệu chưa xác thực hoặc không được escape theo grammar của Spring AI. Hãy xác thực tenant ID từ security context, kiểm tra định dạng, hoặc dùng API tạo `Filter.Expression` có kiểu nếu release và adapter đang dùng hỗ trợ. Chỉ cho phép các field và toán tử mà ứng dụng chủ động quản lý.

Có thể định nghĩa chính sách riêng cho từng use case:

| Use case | topK khởi điểm để thử | Threshold | Filter |
|---|---:|---|---|
| Tìm FAQ hiển thị trực tiếp | 3–5 | Có thể đặt cao hơn sau khi đánh giá | Ngôn ngữ, trạng thái published |
| RAG cho tài liệu kỹ thuật | 5–10 | Hiệu chỉnh để không bỏ sót bằng chứng | Tenant, quyền xem, phiên bản hiệu lực |
| Tìm candidate trước reranking | 10–30 | Có thể nới hơn để tăng recall | Phạm vi nghiệp vụ và quyền truy cập |
| Tra cứu trong một tập dữ liệu hẹp | 3–5 | Phụ thuộc phân bố similarity của tập nhỏ | Loại tài liệu, project hoặc source ID |

Các con số chỉ là phạm vi thử nghiệm ban đầu, không phải cấu hình chuẩn. Hãy đo latency, chất lượng và số token downstream trước khi chọn giá trị vận hành.

## 10. Xử lý khi không có kết quả hoặc có quá nhiều kết quả

Một request có thể trả về danh sách rỗng. Điều đó không nhất thiết có nghĩa kho dữ liệu không chứa thông tin cần tìm. Các nguyên nhân thường gặp gồm:

- Chưa ingest tài liệu hoặc embedding chưa được ghi thành công.
- Query quá chung chung hoặc dùng cách diễn đạt khác xa nội dung nguồn.
- `similarityThreshold` quá cao.
- `filterExpression` loại hết document vì sai tenant, trạng thái, field hoặc kiểu dữ liệu.
- Query embedding và document embedding được tạo bởi model/cấu hình không tương thích.
- Chunking làm mất ngữ cảnh hoặc nội dung quan trọng không được trích xuất.

Khi không có kết quả, nên kiểm tra lần lượt filter, threshold, trạng thái index và chất lượng query. Có thể chạy thử một request trong môi trường kiểm soát với threshold thấp hơn hoặc bỏ filter không liên quan để xác định nguyên nhân; không được bỏ kiểm tra quyền truy cập trong request production.

Nếu có quá nhiều kết quả nhiễu, hãy kiểm tra query, tăng threshold dựa trên đánh giá, thu hẹp metadata filter hoặc cải thiện chunking. Giảm `topK` có thể làm danh sách ngắn hơn nhưng không tự sửa thứ hạng hoặc loại bỏ nội dung sai nếu các kết quả đó vẫn nằm trong nhóm đầu.

## 11. Hiệu chỉnh tham số bằng dữ liệu đánh giá

Không nên chọn topK và threshold chỉ bằng một vài truy vấn do người phát triển tự nghĩ ra. Hãy tạo tập truy vấn đại diện cho người dùng thực tế, ghi lại các document liên quan và mức độ liên quan của chúng. Sau đó thử nhiều cấu hình trên cùng tập dữ liệu.

Ví dụ ma trận thử nghiệm:

| Lần thử | topK | Threshold | Mục tiêu quan sát |
|---|---:|---:|---|
| A | 3 | 0.80 | Kết quả có tập trung cao nhưng bỏ sót tài liệu không? |
| B | 5 | 0.70 | Cân bằng precision và recall như thế nào? |
| C | 10 | 0.60 | Recall tăng bao nhiêu và lượng nhiễu tăng ra sao? |

Các giá trị trong bảng chỉ dùng để minh họa cách thiết kế thí nghiệm. Phân bố điểm tương đồng phụ thuộc embedding model, dữ liệu, metric và adapter; không thể coi 0.60, 0.70 hoặc 0.80 là ngưỡng phổ quát.

Một số chỉ số hữu ích:

- **Precision@k:** trong k kết quả đầu, tỷ lệ document thực sự liên quan.
- **Recall@k:** trong các document liên quan đã biết, tỷ lệ được tìm thấy trong k kết quả đầu.
- **MRR:** đánh giá vị trí của kết quả liên quan đầu tiên.
- **nDCG:** đánh giá thứ hạng khi có nhiều mức độ liên quan.
- **Latency:** thời gian tạo query embedding và thời gian backend tìm kiếm.
- **Context cost:** tổng số token của các chunk đưa vào mô hình sinh câu trả lời.

Nên đánh giá riêng từng nhóm query: câu hỏi tự nhiên, query chứa mã lỗi, truy vấn đa ngôn ngữ, câu hỏi có điều kiện phủ định và truy vấn dùng metadata filter. Một cấu hình có điểm trung bình tốt vẫn có thể thất bại ở nhóm nghiệp vụ quan trọng.

## 12. Lưu ý về phiên bản Spring AI và vector store implementation

`SearchRequest` là abstraction của Spring AI, nhưng khả năng thực thi từng tham số phụ thuộc adapter và phiên bản. Trước khi dùng trong production, cần xác nhận:

- Phiên bản Spring AI BOM và package của `SearchRequest`.
- Builder method được hỗ trợ, gồm `query`, `topK`, `similarityThreshold` và `filterExpression`.
- Giới hạn hợp lệ của `topK` và threshold trong phiên bản đang dùng.
- Backend có hỗ trợ metadata filter hay không và hỗ trợ những toán tử nào.
- Cách adapter ánh xạ similarity threshold sang metric hoặc distance của backend.
- Backend có trả score/distance trong metadata hay không, và score đó có ý nghĩa gì.
- Giới hạn topK, timeout, pagination hoặc các tùy chọn riêng của backend.

Không nên dựa vào việc một request biên dịch thành công để kết luận mọi tham số đều được backend thực thi giống nhau. Hãy kiểm tra tài liệu adapter, log truy vấn và integration test với database thật hoặc test container.

## 13. Kiểm thử SearchRequest

Có thể kiểm thử ở hai mức:

**Unit test cho lớp tạo request:** xác nhận query được trim, topK và threshold đúng chính sách, filter được tạo từ thông tin đã xác thực. Nếu dùng builder trực tiếp trong service, có thể mock `VectorStore` để xác nhận service gửi request với cấu hình dự kiến.

**Integration test với VectorStore:** tạo một số document có nội dung và metadata khác nhau, ghi vào backend, rồi chạy request với topK, threshold và filter khác nhau. Kiểm tra kết quả có đúng phạm vi, số lượng tối đa và mức liên quan kỳ vọng.

Ví dụ integration test minh họa:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class SearchRequestIntegrationTest {

    private final VectorStore vectorStore;

    SearchRequestIntegrationTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void shouldLimitResultsAndApplyMetadataFilter() {
        vectorStore.add(List.of(
                new Document(
                        "Hướng dẫn cấu hình PostgreSQL cho Spring Boot.",
                        Map.of("tenantId", "tenant-a", "status", "PUBLISHED")),
                new Document(
                        "Hướng dẫn cấu hình datasource và connection pool.",
                        Map.of("tenantId", "tenant-a", "status", "PUBLISHED")),
                new Document(
                        "Tài liệu triển khai PostgreSQL nội bộ.",
                        Map.of("tenantId", "tenant-b", "status", "PUBLISHED"))));

        SearchRequest request = SearchRequest.builder()
                .query("Cách cấu hình PostgreSQL trong ứng dụng?")
                .topK(2)
                .similarityThreshold(0.0)
                .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
                .build();

        List<Document> results = vectorStore.similaritySearch(request);

        assertThat(results).hasSizeLessThanOrEqualTo(2);
        assertThat(results).allSatisfy(document ->
                assertThat(document.getMetadata().get("tenantId"))
                        .isEqualTo("tenant-a"));
    }
}
```

Đây là ví dụ tích hợp cần một `VectorStore` đã cấu hình và dữ liệu test được cô lập. Ngưỡng `0.0` chỉ giúp minh họa giới hạn topK và metadata filter; hãy xác nhận cách backend diễn giải ngưỡng trong release đang dùng. Trong test thực tế, cần dọn dữ liệu sau mỗi lần chạy hoặc dùng collection/schema riêng để tránh kết quả từ test trước ảnh hưởng.

## 14. Những lỗi cấu hình thường gặp

- **Không đặt topK rõ ràng:** ứng dụng phụ thuộc giá trị mặc định có thể thay đổi theo phiên bản hoặc không phù hợp nghiệp vụ.
- **Đặt topK quá thấp:** bỏ sót tài liệu liên quan trước khi reranking hoặc tổng hợp câu trả lời.
- **Đặt topK quá cao:** tăng latency, dữ liệu trùng và lượng token đưa vào RAG.
- **Dùng threshold như xác suất đúng:** diễn giải sai điểm similarity và loại nhầm kết quả hữu ích.
- **Đặt threshold quá cao:** request thường xuyên trả danh sách rỗng.
- **Không kiểm tra filter:** metadata thiếu hoặc sai kiểu khiến kết quả bị loại hoặc filter không hoạt động như kỳ vọng.
- **Nối chuỗi filter từ input không tin cậy:** có thể tạo biểu thức sai hoặc mở rộng phạm vi dữ liệu ngoài ý muốn.
- **Dùng filter thay authorization:** filter cần dựa trên danh tính và quyền đã xác thực.
- **Không đánh giá theo từng nhóm truy vấn:** cấu hình tốt với FAQ có thể không tốt với mã lỗi hoặc tài liệu đa ngôn ngữ.
- **Giả định backend giống nhau:** cách áp dụng threshold, filter và score có thể khác theo adapter.

## 15. Quy trình chọn tham số cho ứng dụng

1. Xác định loại truy vấn và phạm vi tài liệu cần tìm.
2. Chuẩn hóa query và xác thực đầu vào không rỗng.
3. Xác định filter từ tenant, quyền truy cập và trạng thái dữ liệu đáng tin cậy.
4. Chọn topK ban đầu theo UI hoặc ngân sách context của RAG.
5. Chọn threshold ban đầu dựa trên khả năng backend và dữ liệu thử nghiệm.
6. Tạo `SearchRequest` bằng builder và gọi `VectorStore.similaritySearch(request)`.
7. Đánh giá Precision@k, Recall@k, MRR/nDCG, latency và context cost.
8. Điều chỉnh topK, threshold và filter theo từng nhóm truy vấn; kiểm thử lại khi đổi model hoặc vector store.

`SearchRequest.builder()` giúp gom các tham số truy xuất vào một đối tượng rõ ràng và có thể kiểm soát. Hãy dùng `query` cho ý định tìm kiếm, `topK` cho giới hạn số kết quả, `similarityThreshold` cho mức tương đồng tối thiểu và `filterExpression` cho điều kiện metadata. Khi hiệu chỉnh từng tham số bằng dữ liệu đánh giá và kiểm tra đúng hành vi của backend, ứng dụng Spring AI có thể trả về tập document phù hợp hơn, đồng thời kiểm soát được độ trễ và chi phí truy xuất.
