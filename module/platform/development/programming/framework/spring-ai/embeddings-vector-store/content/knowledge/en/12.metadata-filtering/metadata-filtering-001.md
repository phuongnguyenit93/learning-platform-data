# Vai trò của metadata filter trong việc giới hạn tập tài liệu được tìm

Vector search tìm những `Document` có embedding gần với embedding của câu hỏi. Tuy nhiên, mức tương đồng ngữ nghĩa không cho biết tài liệu có thuộc đúng khách hàng, ngôn ngữ, loại nội dung, trạng thái hiệu lực hay phạm vi quyền truy cập mà người dùng đang cần hay không. Nếu tìm trên toàn bộ index, kết quả có thể rất giống về ý nghĩa nhưng sai phạm vi nghiệp vụ.

Metadata filter giải quyết vấn đề đó bằng cách thêm điều kiện trên các thuộc tính có cấu trúc của `Document` vào truy vấn. Trong Spring AI, filter được truyền qua `SearchRequest` và được chuyển đổi bởi từng `VectorStore` implementation sang cách lọc mà backend hỗ trợ. Nhờ vậy, ứng dụng có thể giới hạn tập tài liệu đủ điều kiện tham gia truy xuất trước khi dùng kết quả làm context cho RAG.

Với `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, metadata filter là phần nối giữa thiết kế metadata ở ingestion và logic retrieval ở query time. Để filter có tác dụng, các trường như `tenant_id`, `language`, `document_type`, `status` và `document_version` phải được gắn nhất quán vào mọi chunk ngay khi lập chỉ mục.

## 1. Vì sao tìm kiếm tương đồng cần metadata filter?

Giả sử vector store dùng chung lưu tài liệu của nhiều khách hàng. Một người dùng hỏi: “Quy trình hoàn tiền được áp dụng như thế nào?”. Trong index có thể tồn tại:

- Chính sách hoàn tiền của tenant A.
- Chính sách hoàn tiền của tenant B.
- Bản chính sách cũ đã hết hiệu lực.
- Tài liệu hướng dẫn nội bộ chỉ dành cho nhân viên.
- Bản dịch tiếng Anh và tiếng Việt của cùng một chính sách.

Embedding search có thể xếp các tài liệu trên gần nhau vì nội dung nói về cùng chủ đề. Nhưng người dùng tenant A chỉ được xem tài liệu tenant A, và có thể chỉ cần bản tiếng Việt đang hiệu lực. Similarity score không tự biểu diễn các điều kiện đó.

Metadata filter giới hạn tập kết quả theo thuộc tính nghiệp vụ, ví dụ:

```text
tenant_id == 'tenant-a'
AND language == 'vi'
AND status == 'published'
AND is_current == true
```

Truy vấn vector khi đó tìm tài liệu tương đồng trong phạm vi phù hợp với các điều kiện metadata. Filter giúp:

1. **Phân vùng dữ liệu logic:** chọn tài liệu của tenant, dự án hoặc knowledge base cụ thể trong một index dùng chung.
2. **Giới hạn theo trạng thái:** loại bản nháp, bản đã thu hồi hoặc phiên bản không còn hiệu lực.
3. **Giới hạn theo ngữ cảnh:** chọn ngôn ngữ, loại tài liệu, bộ phận, sản phẩm hoặc thời gian phát hành.
4. **Giảm nhiễu truy xuất:** loại các tài liệu không đủ điều kiện nghiệp vụ dù chúng có nội dung gần với câu hỏi.
5. **Quản lý vòng đời:** dùng cùng điều kiện để tìm hoặc xóa các chunk thuộc một nguồn hay phiên bản.

Metadata filter không thay đổi embedding của tài liệu. Nó bổ sung điều kiện trên metadata đã lưu để xác định tài liệu nào được xét trong truy vấn.

## 2. Filter nằm ở đâu trong quá trình similarity search?

Một truy vấn RAG điển hình có thể mô tả như sau:

```mermaid
flowchart TD
    A[Câu hỏi người dùng] --> B[Xác thực và lấy ngữ cảnh truy cập]
    B --> C[Tạo query embedding]
    C --> D[SearchRequest: query + metadata filter + topK + threshold]
    D --> E[VectorStore / backend]
    E --> F[Tập Document thỏa filter và phù hợp theo vector]
    F --> G[Kiểm tra quyền và trạng thái nguồn]
    G --> H[Context cho RAG hoặc kết quả tìm kiếm]
```

Ở tầng API Spring AI, ứng dụng gửi query, filter, `topK` và `similarityThreshold` trong một `SearchRequest`. Backend chuyển biểu thức filter thành truy vấn tương ứng với vector store cụ thể. Ví dụ, PGvector chuyển filter portable thành biểu thức PostgreSQL JSON path; Qdrant chuyển thành filter riêng của Qdrant.

Về mặt nghiệp vụ, filter xác định phạm vi tài liệu đủ điều kiện; vector similarity xếp hạng tài liệu trong phạm vi đó. Cách backend thực thi kết hợp filter và nearest-neighbor search có thể khác nhau. Với hệ thống có yêu cầu hiệu năng hoặc recall nghiêm ngặt, cần kiểm tra tài liệu và kế hoạch truy vấn của backend đang dùng thay vì giả định mọi vector database có cùng chiến lược thực thi.

## 3. Phân biệt metadata filter, topK và similarity threshold

Ba tham số này thường xuất hiện cùng nhau nhưng giải quyết các câu hỏi khác nhau:

| Thành phần | Câu hỏi mà nó trả lời | Ví dụ |
|---|---|---|
| Metadata filter | Tài liệu nào được phép nằm trong phạm vi tìm kiếm? | Chỉ tài liệu `tenant_id == 'tenant-a'` và `status == 'published'` |
| `topK` | Tối đa bao nhiêu kết quả sẽ được trả về? | Lấy tối đa 8 tài liệu |
| `similarityThreshold` | Mức tương đồng tối thiểu nào được chấp nhận? | Loại kết quả dưới ngưỡng đã cấu hình |

Ví dụ, filter có thể chọn 2.000 tài liệu thuộc tenant A và trạng thái published. Vector search xếp hạng những tài liệu trong phạm vi này, `topK(8)` giới hạn tối đa 8 kết quả, còn threshold loại những kết quả không đạt mức tương đồng yêu cầu.

Không nên dùng `topK` để thay thế filter. Nếu chỉ lấy 8 kết quả toàn cục rồi lọc tenant ở tầng ứng dụng, cả 8 kết quả có thể thuộc tenant khác; ứng dụng có thể trả về rỗng dù index vẫn có nhiều tài liệu hợp lệ của tenant hiện tại. Việc hậu lọc sau topK còn làm giảm số kết quả hữu ích và có thể khiến dữ liệu ngoài phạm vi đã được tải vào process ứng dụng.

Threshold cũng không thay thế filter. Một tài liệu thuộc tenant khác vẫn có thể có similarity score rất cao. Ngược lại, tài liệu đúng tenant nhưng score thấp vẫn có thể bị threshold loại. Hai điều kiện kiểm soát hai khía cạnh độc lập: phạm vi dữ liệu và độ phù hợp ngữ nghĩa.

Similarity score không phải xác suất tài liệu đúng. Giá trị threshold cần được đánh giá theo model embedding, metric và backend thực tế.

## 4. Metadata phải được chuẩn bị ở bước ingestion

Filter chỉ hoạt động khi metadata đã được lưu trên `Document`. Khi tạo chunk, ứng dụng cần gắn các thuộc tính sẽ dùng trong truy vấn vào từng chunk, không chỉ lưu ở bản ghi tài liệu cha.

Ví dụ một chunk của chính sách hoàn tiền:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
    "Khách hàng có thể yêu cầu hoàn tiền trong vòng 30 ngày kể từ ngày thanh toán...",
    Map.of(
        "tenant_id", "tenant-a",
        "source_id", "refund-policy-2026",
        "language", "vi",
        "document_type", "policy",
        "status", "published",
        "is_current", true,
        "published_year", 2026
    )
);

vectorStore.add(java.util.List.of(chunk));
```

Mỗi chunk của tài liệu cần mang các trường dùng để giới hạn truy vấn, ví dụ `tenant_id`, `status`, `language` và `document_version`. Nếu chỉ chunk đầu tiên có `tenant_id`, các chunk còn lại không thể được chọn theo cùng filter.

### Chọn kiểu dữ liệu và tên khóa ổn định

| Metadata key | Kiểu dữ liệu nên dùng | Mục đích |
|---|---|---|
| `tenant_id` | String | Phân vùng theo khách hàng |
| `knowledge_base_id` | String | Phân vùng theo kho tri thức |
| `language` | String | Lọc theo mã ngôn ngữ như `vi`, `en` |
| `document_type` | String | Lọc theo `policy`, `manual`, `faq`... |
| `status` | String | Lọc `published`, `draft`, `archived`... |
| `is_current` | Boolean | Chọn phiên bản hiện hành |
| `published_year` | Integer | Lọc theo năm |
| `source_id` | String | Chọn tài liệu nguồn |
| `document_version` | String | Chọn phiên bản cụ thể |

Giữ kiểu dữ liệu của cùng một khóa nhất quán trên toàn index. Không lưu lúc `published_year` là số 2026, lúc là chuỗi `"2026"`; không dùng các giá trị `true`, `"true"` và `1` lẫn nhau cho cùng một cờ. Các phép so sánh và chuyển đổi filter phụ thuộc backend, nên dữ liệu có kiểu không đồng nhất sẽ tạo kết quả khó dự đoán.

Nếu một metadata key không tồn tại trên một số document, điều kiện filter trên key đó có thể không khớp theo cách backend xử lý trường thiếu. Không nên dựa vào hành vi mặc định với null/missing để biểu diễn trạng thái nghiệp vụ quan trọng; hãy chuẩn hóa schema và ghi rõ trạng thái cần lọc.

## 5. Tạo filter bằng FilterExpressionBuilder

Spring AI cung cấp `FilterExpressionBuilder` để tạo `Filter.Expression` theo kiểu fluent API. Cách này phù hợp khi filter được xây dựng từ các giá trị lấy từ security context hoặc logic nghiệp vụ của ứng dụng.

Ví dụ tìm tài liệu đã phát hành, đang hiệu lực, thuộc tenant hiện tại và có ngôn ngữ tiếng Việt hoặc tiếng Anh:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class PolicySearchService {

    private final VectorStore vectorStore;

    public PolicySearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question, UserContext user) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        var tenant = b.eq("tenant_id", user.tenantId());
        var published = b.eq("status", "published");
        var current = b.eq("is_current", true);
        var language = b.in("language", "vi", "en");

        var filter = b.and(
            tenant,
            b.and(published, b.and(current, language))
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(8)
            .similarityThreshold(0.70)
            .filterExpression(filter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`UserContext` là kiểu dữ liệu minh họa của ứng dụng. `tenantId()` phải lấy từ danh tính đã xác thực ở server, chẳng hạn principal hoặc security context. Không lấy tenant ID từ query parameter hoặc body do client tự khai báo rồi dùng nó làm ranh giới phân quyền.

`FilterExpressionBuilder` cung cấp các phép so sánh và tổ hợp biểu thức. Các phép `and` được lồng để thể hiện rằng tất cả điều kiện tenant, trạng thái, phiên bản và ngôn ngữ phải cùng đúng.

## 6. Viết filter bằng biểu thức String

Spring AI cũng cho phép truyền filter dưới dạng chuỗi theo cú pháp gần giống SQL:

```java
SearchRequest request = SearchRequest.builder()
    .query("Điều kiện hoàn tiền là gì?")
    .topK(8)
    .filterExpression(
        "tenant_id == 'tenant-a' && status == 'published' " +
        "&& is_current == true && language in ['vi', 'en'] " +
        "&& published_year >= 2024"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Một số cú pháp thường dùng:

| Nhóm | Toán tử | Ví dụ |
|---|---|---|
| So sánh bằng/khác | `==`, `!=` | `status == 'published'` |
| So sánh số | `>`, `>=`, `<`, `<=` | `published_year >= 2024` |
| Thành viên danh sách | `in`, `nin` hoặc `not in` | `language in ['vi', 'en']` |
| Kết hợp điều kiện | `&&`, `and`, `||`, `or` | `status == 'published' && language == 'vi'` |
| Phủ định | `not` | `not (status == 'archived')` |
| Nhóm biểu thức | `(...)` | `(language == 'vi' || language == 'en') && is_current == true` |
| Kiểm tra null | `is null`, `is not null` | `author is not null` |

Các phép so sánh, `IN`/`NIN`, `AND`/`OR` và `NOT` là những toán tử phổ biến trong filter abstraction. `IS NULL` và `IS NOT NULL` chưa được mọi vector store triển khai; cần kiểm tra backend cụ thể trước khi dùng. Cú pháp được parser chấp nhận không đồng nghĩa mọi adapter đều hỗ trợ đầy đủ cùng một tập toán tử.

Khi filter có nhiều nhánh `AND` và `OR`, hãy dùng ngoặc để thể hiện rõ thứ tự logic. Ví dụ:

```text
tenant_id == 'tenant-a'
&& status == 'published'
&& (language == 'vi' || language == 'en')
&& (document_type == 'policy' || document_type == 'manual')
```

### Khi nào chọn DSL và khi nào chọn String?

- `FilterExpressionBuilder` phù hợp khi filter được tạo từ biến runtime, nhiều điều kiện hoặc logic phân quyền. Cấu trúc biểu thức rõ ràng hơn và giảm việc tự ghép chuỗi.
- String expression phù hợp với filter cố định, cấu hình đơn giản hoặc khi muốn diễn đạt trực tiếp một biểu thức đã được kiểm soát.
- Không nên nhận nguyên filter DSL từ người dùng cuối. Client chỉ nên gửi các lựa chọn nghiệp vụ được phép; server kiểm tra và chuyển chúng thành expression.

## 7. Filter theo tenant và phân vùng một shared index

Một vector store có thể chứa dữ liệu của nhiều khách hàng, dự án hoặc knowledge base. Metadata filter cho phép dùng chung một index nhưng chỉ tìm trong nhóm tài liệu tương ứng.

Quy trình cần được thực hiện nhất quán ở cả ghi và đọc:

1. Khi ingestion, lấy tenant hoặc group ID từ nguồn dữ liệu đáng tin cậy.
2. Gắn metadata đó vào mọi chunk trước khi gọi `vectorStore.add(...)`.
3. Khi query, lấy tenant/group từ danh tính đã xác thực.
4. Xây dựng filter server-side và truyền vào `SearchRequest`.
5. Khi xóa tài liệu theo nhóm, dùng cùng phạm vi tenant/group và điều kiện nguồn/phiên bản cần xóa.

Ví dụ xóa một phiên bản tài liệu cụ thể:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class DocumentVersionService {

    private final VectorStore vectorStore;

    public DocumentVersionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void deleteVersion(String tenantId, String sourceId, String version) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var filter = b.and(
            b.eq("tenant_id", tenantId),
            b.and(
                b.eq("source_id", sourceId),
                b.eq("document_version", version)
            )
        ).build();

        vectorStore.delete(filter);
    }
}
```

Đây là thao tác có tính phá hủy dữ liệu. `tenantId`, `sourceId` và `version` phải được xác minh từ ngữ cảnh nghiệp vụ đã được cấp quyền; không cho phép client tự gửi một biểu thức xóa tùy ý. Với tác vụ xóa lớn, nên ghi audit log, đếm trước phạm vi mục tiêu và thực hiện theo quy trình có thể theo dõi.

## 8. Metadata filter không thay thế authorization

Filter là điều kiện truy vấn trên metadata. Nó không tự xác thực người dùng và không tự xác định người dùng được phép truy cập tài liệu nào. Nếu ứng dụng lấy `tenant_id` từ request body mà không kiểm tra, người dùng có thể thay giá trị để thử truy cập dữ liệu tenant khác.

Một thiết kế an toàn cần:

- Lấy tenant, user ID, role và quyền từ principal/security context đã xác thực.
- Xây dựng filter ở server, không nhận chuỗi filter hoàn chỉnh từ client.
- Gắn metadata tenant/access scope từ nguồn đáng tin cậy trong ingestion.
- Bảo đảm mọi chunk đều có metadata cần thiết; chunk thiếu `tenant_id` không được âm thầm trở thành dữ liệu dùng chung.
- Áp dụng filter nhất quán cho search và delete.
- Kiểm tra quyền hiện tại trên nguồn chuẩn trước khi trả nội dung nhạy cảm hoặc gửi chunk vào LLM, đặc biệt khi quyền có thể thay đổi sau lúc lập chỉ mục.
- Có kiểm thử tenant isolation và audit cho các thao tác xóa theo filter.

Filter tại vector store giúp thu hẹp truy vấn ở tầng dữ liệu và tránh hậu lọc topK trong ứng dụng. Tuy nhiên, nếu ACL phức tạp hoặc thay đổi thường xuyên, metadata filter chỉ là một lớp trong thiết kế phân quyền; có thể cần dịch vụ policy chuyên biệt hoặc kiểm tra lại quyền theo nguồn chuẩn.

## 9. Metadata filter với PGvector

`PgVectorStore` hỗ trợ metadata filter portable của Spring AI. Metadata được lưu trong cột metadata của bảng vector store; filter abstraction được chuyển thành biểu thức PostgreSQL JSON path để lọc trên metadata.

Ví dụ:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();
var filter = b.and(
    b.in("author", "john", "jill"),
    b.eq("article_type", "blog")
).build();

SearchRequest request = SearchRequest.builder()
    .query("The World")
    .topK(5)
    .similarityThreshold(0.72)
    .filterExpression(filter)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Filter portable giúp service dùng cùng một biểu thức ở mức Spring AI, còn adapter chuyển nó sang biểu thức backend. Với PGvector, tài liệu Spring AI mô tả việc chuyển thành PostgreSQL JSON path predicate. Với Qdrant, biểu thức được chuyển sang filter riêng của Qdrant.

Điều đó không có nghĩa mọi filter có cùng hiệu năng trên mọi backend. Với PostgreSQL, cần đánh giá kế hoạch truy vấn và index metadata trên dữ liệu thực. Với backend khác, kiểm tra khả năng lọc scalar, list, nested field và null của adapter. Nếu một filter rất chọn lọc nhưng truy vấn vẫn chậm, hãy xem execution plan, cardinality và index thay vì chỉ tăng `topK`.

## 10. Hiểu giới hạn và tác động của filter đến kết quả

### Filter quá chặt

Nếu điều kiện kết hợp quá nhiều, tập tài liệu hợp lệ có thể rất nhỏ hoặc rỗng. Ví dụ, filter `language == 'vi' && status == 'published' && is_current == true` sẽ không trả kết quả nếu metadata bị thiếu, status chưa được cập nhật hoặc tài liệu chỉ có bản tiếng Anh.

Khi không có kết quả, cần phân biệt:

- Không có tài liệu nào thỏa filter.
- Có tài liệu thỏa filter nhưng similarity score dưới threshold.
- Tài liệu chưa được ingestion hoặc index chưa cập nhật.
- Metadata được ghi sai kiểu hoặc sai tên khóa.
- Backend không hỗ trợ một toán tử/đường dẫn metadata cụ thể.

Không nên tự động bỏ filter tenant hoặc access scope khi kết quả rỗng. Có thể thử nới các điều kiện nghiệp vụ ít quan trọng như ngôn ngữ hoặc loại tài liệu nếu chính sách cho phép, nhưng không được nới điều kiện phân quyền.

### Filter quá rộng

Nếu chỉ lọc `status == 'published'` trong một index nhiều tenant, dữ liệu của nhiều tenant vẫn có thể được đưa vào tập tìm kiếm. Filter cần phản ánh đầy đủ các ranh giới dữ liệu bắt buộc như tenant và knowledge base.

### Filter và topK

`topK` giới hạn số kết quả tối đa. Nếu filter thu hẹp tập dữ liệu còn ít hơn `topK`, số kết quả trả về sẽ ít hơn yêu cầu. Nếu filter không được áp dụng ở tầng vector store mà chỉ hậu lọc trong ứng dụng, kết quả sau lọc có thể ít hơn nhiều vì các ứng viên tốt nhất toàn cục đã chiếm hết topK.

### Filter và similarity threshold

Filter có thể chọn đúng phạm vi nhưng không bảo đảm nội dung liên quan. Threshold có thể loại một kết quả hợp lệ nếu ngưỡng quá cao. Cần đánh giá cả hai cùng tập truy vấn thực tế và theo dõi empty-result rate.

## 11. Những lỗi thường gặp khi triển khai metadata filter

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Không gắn metadata cho mọi chunk | Một phần tài liệu không thể được filter hoặc bị bỏ lọt | Kế thừa metadata nguồn và kiểm tra completeness sau chunking |
| Dùng tên key khác nhau giữa ingestion và query | Filter không khớp dữ liệu | Chuẩn hóa schema metadata và hằng số key |
| Trộn String, Number và Boolean trong cùng key | So sánh không nhất quán giữa backend | Quy định kiểu dữ liệu và validate trước khi ghi |
| Lấy tenant ID từ client | Người dùng có thể thử truy cập tenant khác | Lấy tenant từ security context ở server |
| Ghép trực tiếp input vào filter string | Sai cú pháp hoặc filter injection | Dùng `FilterExpressionBuilder` và allowlist các giá trị |
| Chỉ hậu lọc sau khi lấy topK | Kết quả thiếu và ứng viên ngoài phạm vi đã được tải về | Truyền filter trong `SearchRequest` để backend xử lý |
| Dùng null filter mà không kiểm tra backend | Adapter có thể không hỗ trợ toán tử null | Kiểm tra compatibility của vector store hoặc chuẩn hóa metadata |
| Chỉ filter khi search, không filter khi delete | Có thể xóa nhầm dữ liệu nhóm khác | Dùng phạm vi tenant/source/version nhất quán khi xóa |
| Nới filter khi không có kết quả | Có nguy cơ mở rộng dữ liệu vượt quyền | Chỉ nới điều kiện nghiệp vụ được phép, giữ nguyên ranh giới bảo mật |
| Giả định filter portable có hiệu năng giống nhau | Truy vấn có thể chậm khi đổi backend | Benchmark và kiểm tra query plan trên backend thực tế |

## 12. Kiểm thử metadata filter

Nên tạo bộ dữ liệu kiểm thử có nhiều tenant, ngôn ngữ, trạng thái và phiên bản để xác nhận cả trường hợp khớp lẫn không khớp.

| Ca kiểm thử | Dữ liệu mẫu | Kết quả mong đợi |
|---|---|---|
| Đúng tenant | Chunk A thuộc tenant A, chunk B thuộc tenant B | Truy vấn tenant A không trả chunk B |
| Khác ngôn ngữ | Một policy có bản `vi` và `en` | Filter `language == 'vi'` chỉ trả bản tiếng Việt |
| Bản cũ | Cùng source có version 1 và version 2, `is_current` khác nhau | Filter `is_current == true` chỉ trả version hiện hành |
| Nhiều loại tài liệu | `policy`, `faq`, `manual` | Filter `document_type in [...]` chỉ trả loại được chọn |
| Kết hợp AND/OR | Nhiều status và language | Kết quả đúng với nhóm ngoặc đã định nghĩa |
| Metadata thiếu | Một chunk không có `tenant_id` | Không được coi chunk thiếu tenant là dữ liệu công khai |
| Filter rỗng | Không có document nào khớp điều kiện | Service trả trạng thái không có kết quả, không tự bỏ filter bảo mật |
| Xóa theo filter | Hai tenant có cùng source ID | Xóa đúng tenant/source/version mục tiêu |
| Null operator | Document có và không có trường metadata | Hành vi đúng với backend đã chọn hoặc bị từ chối rõ ràng nếu không hỗ trợ |

Ngoài unit test cho logic xây dựng filter, cần integration test với vector store thật. Test backend thật giúp phát hiện sự khác biệt về toán tử, kiểu dữ liệu, nested metadata, null và cách converter thực thi filter.

Các chỉ số nên theo dõi gồm tỷ lệ truy vấn không có kết quả, số ứng viên sau filter nếu backend cung cấp, latency search, số kết quả sau threshold và tỷ lệ kết quả bị loại ở bước kiểm tra quyền cuối cùng. Khi một truy vấn trả rỗng, log filter theo dạng cấu trúc hoặc mã điều kiện đã chuẩn hóa để điều tra mà không ghi thông tin nhạy cảm.

## 13. Checklist trước khi đưa metadata filter vào production

- [ ] Schema metadata có tên key và kiểu dữ liệu nhất quán.
- [ ] Mọi chunk đều mang tenant/group và các thuộc tính cần filter.
- [ ] Tenant và access scope được lấy từ nguồn tin cậy ở server.
- [ ] Query filter được tạo bằng DSL hoặc chuỗi cố định đã kiểm soát.
- [ ] Filter được truyền trong `SearchRequest`, không chỉ hậu lọc sau topK.
- [ ] Đã phân biệt vai trò của filter, `topK` và `similarityThreshold`.
- [ ] Các toán tử dùng trong biểu thức được backend hỗ trợ.
- [ ] Các biểu thức AND/OR phức tạp có grouping rõ ràng.
- [ ] Search và delete dùng cùng quy tắc phân vùng dữ liệu.
- [ ] Đã kiểm thử tenant isolation, version isolation và trường metadata bị thiếu.
- [ ] Đã kiểm tra query plan/latency với dữ liệu có quy mô thực tế.
- [ ] Có cách điều tra empty-result mà không bỏ điều kiện bảo mật.
- [ ] Có kiểm tra quyền hiện tại trước khi trả dữ liệu nhạy cảm hoặc gửi context vào LLM.

Metadata filter giúp Spring AI giới hạn phạm vi tài liệu theo thuộc tính nghiệp vụ trước khi ứng dụng sử dụng kết quả similarity search. Khi metadata được thiết kế và ghi nhất quán, filter có thể phân vùng shared index, chọn đúng ngôn ngữ/phiên bản/trạng thái và giảm nhiễu truy xuất. Hiệu quả thực tế phụ thuộc vào schema metadata, toán tử backend hỗ trợ, cách xây dựng điều kiện và kiểm thử với dữ liệu production-like.

## 14. Tài liệu tham khảo

- [Spring AI — Vector Databases: Metadata Filters và SearchRequest](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): cú pháp filter, `Filter.Expression`, `FilterExpressionBuilder`, `topK` và `similarityThreshold`.
- [Spring AI — PGvector Metadata Filtering](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): filter portable và chuyển đổi sang PostgreSQL JSON path.
- [Spring AI — Qdrant Metadata Filtering](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html): chuyển filter portable sang biểu thức native của Qdrant.
- [Spring AI — FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): DSL xây dựng biểu thức metadata filter.
- [Spring AI — Filter API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/Filter.html): các loại biểu thức, toán tử và cấu trúc grouping.
