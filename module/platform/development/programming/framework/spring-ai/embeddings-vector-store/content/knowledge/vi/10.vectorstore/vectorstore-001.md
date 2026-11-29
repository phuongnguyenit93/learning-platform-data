# Hợp đồng VectorStore và trách nhiệm của từng thành phần tham gia

Trong một ứng dụng tìm kiếm ngữ nghĩa, nhiều thành phần cùng tham gia vào việc đưa tài liệu vào kho và tìm lại nội dung liên quan. Ứng dụng đọc tài liệu và chia thành các đoạn; `EmbeddingModel` biến nội dung thành vector; backend lưu vector cùng nội dung và metadata; khi người dùng đặt câu hỏi, ứng dụng gửi yêu cầu tìm kiếm và nhận lại các `Document` phù hợp. Nếu không phân định rõ trách nhiệm, mã nghiệp vụ dễ phụ thuộc trực tiếp vào một nhà cung cấp hoặc xử lý trùng lặp những việc mà Spring AI đã đảm nhiệm.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, `VectorStore` là abstraction trung tâm cho thao tác lưu và truy xuất tài liệu bằng vector. Hợp đồng này giúp ứng dụng làm việc với nhiều backend thông qua một API tương đối thống nhất, trong khi mỗi backend vẫn có cách kết nối, lập chỉ mục, lọc và vận hành riêng. Hiểu đúng trách nhiệm của `VectorStore`, `EmbeddingModel`, `Document`, `SearchRequest`, backend và lớp nghiệp vụ là nền tảng để xây dựng pipeline có thể thay đổi và kiểm thử.

## 1. VectorStore là gì?

`VectorStore` là interface của Spring AI mô tả các thao tác phổ biến với kho vector. Ứng dụng gửi các `Document` để lưu, yêu cầu xóa dữ liệu và tìm những tài liệu gần với một truy vấn theo độ tương đồng. Phần triển khai cụ thể kết nối với backend như PGvector, Redis, Elasticsearch, Milvus hoặc dịch vụ vector khác.

Một kho vector thường quản lý các thông tin liên quan với nhau:

- **ID:** định danh của tài liệu hoặc chunk.
- **Nội dung:** văn bản cần trả lại khi có kết quả tìm kiếm.
- **Embedding:** vector số biểu diễn nội dung trong không gian nhiều chiều.
- **Metadata:** các thuộc tính để truy vết, phân loại, lọc hoặc trình bày kết quả.

Khi tìm kiếm, hệ thống so sánh vector truy vấn với vector đã lưu, sau đó trả về những mục gần nhất theo phép đo và cấu hình của backend. `VectorStore` cung cấp điểm gọi chung; nó không tự quyết định nội dung nguồn nào đáng tin cậy, chunk nên chia ra sao hay người dùng có quyền đọc tài liệu nào.

## 2. Hợp đồng API cốt lõi

Các thao tác thường gặp trong `VectorStore` gồm:

| Thao tác | Mục đích | Đầu vào/đầu ra chính |
|---|---|---|
| `add(List<Document>)` | Thêm tài liệu vào kho và tạo/lưu embedding theo tích hợp | Danh sách `Document`; thường không trả về giá trị |
| `delete(List<String>)` | Xóa tài liệu theo danh sách ID | Danh sách ID |
| `delete(Filter.Expression)` | Xóa tài liệu theo điều kiện metadata nếu backend hỗ trợ | Biểu thức filter |
| `similaritySearch(SearchRequest)` | Tìm tài liệu gần với truy vấn | `SearchRequest` và danh sách `Document` kết quả |

Một số API cung cấp overload tiện ích như `similaritySearch(String query)` để tìm kiếm với thiết lập mặc định. Khi cần điều khiển số lượng kết quả, ngưỡng tương đồng hoặc metadata filter, nên tạo `SearchRequest` tường minh.

Hợp đồng chung giúp lớp nghiệp vụ không phải gọi trực tiếp câu SQL, lệnh index hoặc REST API riêng của từng backend. Tuy nhiên, khả năng thực tế của các thao tác phụ thuộc implementation. Đặc biệt, cú pháp filter, cách xử lý ID trùng, hành vi cập nhật, hỗ trợ xóa theo filter và thông tin điểm số trong kết quả có thể khác nhau. Cần xác minh các khả năng đó với backend được triển khai.

## 3. Trách nhiệm của từng thành phần

Một pipeline Spring AI thường có các thành phần sau:

| Thành phần | Trách nhiệm chính | Không nên giao nhầm trách nhiệm |
|---|---|---|
| Lớp nghiệp vụ/ingestion | Chọn nguồn dữ liệu, xác thực quyền, chuẩn bị tài liệu, điều phối cập nhật và xóa | Không phụ thuộc vào API riêng của backend nếu không cần thiết |
| Reader/parser | Đọc định dạng nguồn và trích xuất nội dung cùng thông tin vị trí | Không quyết định toàn bộ chính sách truy xuất |
| Chunker/transformer | Chia tài liệu, bổ sung ngữ cảnh và metadata cho từng chunk | Không tự đảm bảo quyền truy cập hoặc chất lượng embedding |
| `Document` | Mang ID, text và metadata qua pipeline | Không phải bản thân kho lưu trữ |
| `EmbeddingModel` | Chuyển nội dung thành vector | Không quản lý vòng đời tài liệu trong backend |
| `VectorStore` | Cung cấp thao tác thêm, xóa và tìm kiếm theo vector | Không thay thế xác thực người dùng hoặc quản trị nguồn dữ liệu |
| Backend | Lưu vector/nội dung/metadata, lập chỉ mục và thực thi tìm kiếm | Không hiểu chính sách nghiệp vụ nếu ứng dụng không biểu diễn chúng trong truy vấn |

Trong nhiều tích hợp Spring AI, `VectorStore` được cấu hình cùng một `EmbeddingModel`. Khi gọi `add`, implementation dùng model để tạo embedding cho tài liệu; khi tìm kiếm, nó cũng tạo embedding cho câu truy vấn rồi gửi yêu cầu tới backend. Ứng dụng thường chỉ cần thao tác qua `VectorStore`. Một số backend hoặc kiến trúc đặc biệt có thể tạo embedding ở nơi khác; khi đó cần bảo đảm vector được ghi và truy vấn theo cùng một quy ước.

## 4. Document là đơn vị dữ liệu trao đổi

`Document` là kiểu dữ liệu Spring AI dùng để chuyển nội dung và metadata giữa reader, transformer, embedding model và vector store. Ví dụ:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document chunk = Document.builder()
    .id("leave-policy-0007")
    .text("Nhân viên gửi yêu cầu nghỉ phép cho quản lý trực tiếp.")
    .metadata("source_id", "leave-policy")
    .metadata("department", "hr")
    .metadata("page", 7)
    .metadata("chunk_id", "leave-policy-0007")
    .build();
```

ID giúp ứng dụng tham chiếu cùng một chunk qua các lần nạp, cập nhật hoặc xóa. Nếu không chỉ định ID, framework có thể tạo ID tự động; điều đó tiện cho dữ liệu tạm thời nhưng không phải lúc nào cũng phù hợp với pipeline cần đồng bộ và xóa theo phiên bản. Hãy chọn ID ổn định theo nguồn và chunk, đồng thời xác định rõ cách xử lý khi nội dung nguồn thay đổi.

Metadata thường chứa `source_id`, `source_revision`, `chunk_id`, `heading_path`, `tenant_id`, loại tài liệu hoặc vị trí trang/dòng. Chỉ lưu những trường cần thiết và bảo đảm kiểu dữ liệu tương thích với backend. Metadata được dùng cho filter phải được tạo từ nguồn đáng tin cậy và không được xem là bằng chứng xác thực quyền của người gọi.

## 5. Thêm tài liệu bằng VectorStore

Ví dụ dưới đây minh họa lớp service thêm các chunk đã được reader và chunker chuẩn bị:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexChunks(List<Document> chunks) {
        if (chunks == null || chunks.isEmpty()) {
            return;
        }

        vectorStore.add(chunks);
    }
}
```

Service nhận các `Document` đã có nội dung, ID và metadata. Khi gọi `vectorStore.add(chunks)`, tích hợp thường phối hợp với `EmbeddingModel` đã cấu hình để tạo vector và ghi dữ liệu xuống backend.

Trước khi gọi `add`, lớp ingestion cần bảo đảm:

- Nội dung đã được trích xuất đúng và không rỗng.
- Chunk có kích thước phù hợp với giới hạn model và backend.
- Metadata có nguồn gốc rõ ràng, kiểu dữ liệu hợp lệ và đủ thông tin truy vết.
- ID được tạo theo chính sách ổn định của ứng dụng.
- Model embedding và số chiều vector tương thích với index đích.

Không nên giả định `add` có cùng hành vi khi gặp ID đã tồn tại trên mọi backend. Có implementation hỗ trợ upsert hoặc thay thế bản ghi; implementation khác có thể báo lỗi hoặc xử lý theo quy tắc riêng. Nếu cần đồng bộ lại tài liệu, hãy xác minh semantics của backend và thiết kế quy trình xóa/nạp lại hoặc upsert rõ ràng.

## 6. Tìm kiếm bằng SearchRequest

`SearchRequest` mô tả yêu cầu truy xuất. Những trường thường dùng gồm:

- `query`: câu hỏi hoặc văn bản cần tìm nội dung liên quan.
- `topK`: số lượng kết quả tối đa mong muốn.
- `similarityThreshold`: ngưỡng tương đồng tối thiểu theo cách diễn giải của implementation.
- `filterExpression`: điều kiện lọc theo metadata.

Ví dụ:

```java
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

    public List<Document> searchHrPolicies(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.70)
            .filterExpression("department == 'hr'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Trong ví dụ, `topK(5)` giới hạn số kết quả tối đa là năm. `similarityThreshold(0.70)` minh họa cách đặt ngưỡng; giá trị thực tế phải được hiệu chỉnh bằng tập đánh giá và phép đo mà backend sử dụng. Không nên coi `0.70` là ngưỡng chuẩn cho mọi provider hoặc metric. Filter giới hạn kết quả vào nhóm tài liệu có metadata `department` bằng `hr`.

Nếu filter chứa giá trị đến từ người dùng, không ghép trực tiếp chuỗi tùy ý vào biểu thức. Hãy xác thực giá trị, ánh xạ từ lựa chọn đã cho phép sang điều kiện filter hoặc dùng API biểu thức có kiểu nếu integration hỗ trợ. Tốt nhất, điều kiện tenant và quyền truy cập phải được tạo từ principal đã xác thực ở phía máy chủ.

`similaritySearch` trả về danh sách `Document`. Ứng dụng có thể dùng `getText()` để lấy nội dung và `getMetadata()` để đọc nguồn, vị trí hoặc các trường mô tả. Cách backend biểu diễn điểm tương đồng/khoảng cách trong kết quả có thể khác nhau; nếu cần điểm số để xếp hạng hoặc hiển thị, hãy kiểm tra hợp đồng cụ thể của implementation.

## 7. Xóa và cập nhật dữ liệu

Dữ liệu trong vector store phải theo kịp vòng đời tài liệu nguồn. Khi một tài liệu bị xóa, hết hiệu lực hoặc được thay bằng phiên bản mới, ứng dụng cần cập nhật các vector tương ứng. `VectorStore` có thao tác xóa theo ID; một số implementation còn hỗ trợ xóa theo biểu thức metadata.

Ví dụ xóa các chunk theo ID đã quản lý:

```java
import java.util.List;

public void removeChunks(List<String> chunkIds) {
    if (chunkIds == null || chunkIds.isEmpty()) {
        return;
    }

    vectorStore.delete(chunkIds);
}
```

Một quy trình cập nhật thường có các bước:

1. Xác định phiên bản nguồn mới và những chunk bị thay đổi.
2. Tạo chunk mới với ID và metadata theo quy tắc đã chọn.
3. Xóa hoặc thay thế các chunk cũ theo semantics của backend.
4. Thêm embedding cho các chunk mới.
5. Kiểm tra số lượng bản ghi, filter và truy vấn đại diện.

Không nên giả định thao tác xóa và thêm mới cùng nằm trong một transaction nguyên tử với cơ sở dữ liệu nghiệp vụ. Nếu backend vector và database nguồn là hai hệ thống riêng, cần thiết kế xử lý lỗi, retry và cơ chế đối soát để tránh trạng thái một bên đã cập nhật nhưng bên kia chưa hoàn tất.

## 8. Filter metadata và ranh giới bảo mật

Metadata filter giúp thu hẹp tập tìm kiếm theo thuộc tính như `department`, `tenant_id`, `document_type` hoặc `status`. Nó có thể giảm nhiễu và hỗ trợ tách dữ liệu. Ví dụ, khi tìm hướng dẫn nhân sự, ứng dụng chỉ truy vấn các tài liệu có `department = hr`.

Filter không tự xác thực người dùng. Nếu client tự gửi `tenant_id` hoặc tên phòng ban, ứng dụng không nên mặc định giá trị đó là đáng tin. Thay vào đó:

- Xác thực người gọi trước khi tìm kiếm.
- Lấy tenant/role/department từ danh tính đã xác thực hoặc nguồn phân quyền tin cậy.
- Tạo filter ở phía máy chủ và kết hợp các điều kiện bắt buộc.
- Không cho client bỏ qua hoặc ghi đè điều kiện phân quyền.
- Kiểm tra backend thực thi filter trước hoặc trong quá trình nearest-neighbor search theo cách phù hợp với yêu cầu bảo mật.

Với dữ liệu nhạy cảm hoặc nhiều tenant, cần xác minh khả năng filter của backend, hành vi khi filter không được hỗ trợ và cách index xử lý các điều kiện kết hợp. Không nên dùng kết quả similarity search làm cơ chế phân quyền sau cùng.

## 9. VectorStore và backend cụ thể

`VectorStore` tạo ranh giới API giữa ứng dụng và hệ thống lưu trữ. Backend vẫn quyết định những đặc tính vận hành quan trọng:

| Khía cạnh | Câu hỏi cần xác minh với backend |
|---|---|
| Kết nối | Dùng JDBC, HTTP, SDK hay dịch vụ được quản lý? |
| Lưu trữ | Nội dung và metadata được lưu cùng vector hay lưu riêng? |
| Kích thước vector | Có giới hạn số chiều nào? Schema có cố định dimensions không? |
| Chỉ mục | Hỗ trợ HNSW, IVF hoặc kiểu index nào? Có thể xây lại index không? |
| Khoảng cách | Hỗ trợ cosine, inner product, Euclidean hay metric nào? |
| Filter | Hỗ trợ kiểu dữ liệu, toán tử và biểu thức kết hợp nào? |
| Cập nhật/xóa | `add` với ID trùng có upsert không? Xóa theo filter có được hỗ trợ không? |
| Vận hành | Có backup/restore, replication, phân vùng, giới hạn batch và giám sát nào? |

Một ứng dụng có thể chuyển từ backend này sang backend khác mà ít thay đổi ở lớp service nếu chỉ dùng API chung. Tuy nhiên, vẫn cần chuyển dữ liệu, tạo lại index, kiểm tra metadata filter, điều chỉnh metric và đánh giá lại chất lượng truy xuất. Abstraction giảm phụ thuộc ở mã gọi; nó không làm dữ liệu và cấu hình của các backend tự động tương thích.

## 10. Kiểm thử hợp đồng và hành vi thực tế

Để kiểm tra một tích hợp `VectorStore`, nên xây dựng bộ kiểm tra dùng cùng một tập tài liệu nhỏ và chạy trên backend mục tiêu. Các tình huống cơ bản gồm:

1. Thêm một `Document` có ID, text và metadata.
2. Tìm bằng câu hỏi gần nghĩa và xác nhận nội dung mong đợi xuất hiện trong kết quả.
3. Tìm với `topK` khác nhau và kiểm tra giới hạn số kết quả.
4. Áp dụng filter metadata và xác nhận tài liệu ngoài phạm vi không xuất hiện.
5. Xóa theo ID và xác nhận tài liệu không còn được truy xuất.
6. Thử ID trùng để ghi nhận hành vi upsert, thay thế hoặc lỗi.
7. Thử metadata với các kiểu dữ liệu và toán tử mà ứng dụng thực sự sử dụng.
8. Kiểm tra hành vi khi embedding provider hoặc backend tạm thời không sẵn sàng.

Ngoài kiểm tra chức năng, cần đánh giá Recall@k, Precision@k, MRR/nDCG, độ trễ và chi phí. Một backend có thể trả kết quả hợp lệ nhưng thứ hạng hoặc chất lượng truy xuất khác backend cũ do khác metric, index hoặc cách filter.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Để controller gọi SDK riêng của backend | Khó đổi backend và khó kiểm thử nghiệp vụ | Inject `VectorStore` qua service |
| Không có ID ổn định | Khó cập nhật và xóa đúng chunk | Định nghĩa ID theo nguồn và phiên bản chunk |
| Cho rằng `add` luôn là upsert | Có thể tạo bản ghi trùng hoặc lỗi | Kiểm tra semantics của backend |
| Dùng threshold mặc định mà không đánh giá | Có thể bỏ kết quả tốt hoặc lấy nhiều nhiễu | Hiệu chỉnh theo metric và tập truy vấn thực tế |
| Tin filter do client tự gửi | Có nguy cơ truy cập chéo tenant | Tạo điều kiện filter từ danh tính đã xác thực |
| Không đồng bộ khi nguồn thay đổi | Kết quả chứa dữ liệu cũ hoặc đã bị xóa | Quản lý vòng đời chunk và đối soát |
| Cho rằng mọi backend hỗ trợ cùng cú pháp filter | Truy vấn lỗi hoặc filter không có tác dụng như mong đợi | Kiểm thử và giới hạn vào tập tính năng chung đã xác nhận |

## 12. Kết luận

`VectorStore` là hợp đồng Spring AI cho việc thêm, xóa và tìm kiếm tài liệu bằng vector. `Document` mang ID, nội dung và metadata; `EmbeddingModel` tạo vector; `SearchRequest` mô tả truy vấn; backend lưu trữ, lập chỉ mục và thực thi tìm kiếm. Lớp nghiệp vụ chịu trách nhiệm về nguồn dữ liệu, chunking, ID, quyền truy cập, đồng bộ và đánh giá. Phân chia rõ trách nhiệm giúp ứng dụng sử dụng abstraction nhất quán mà vẫn kiểm soát được các khác biệt quan trọng giữa các backend.

## Tài liệu tham khảo chính thức

- [Spring AI Vector Database / VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI VectorStore API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI SearchRequest API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI Document API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
