# So sánh, kiểm tra tập giá trị và kết hợp điều kiện AND, OR, NOT

Trong tìm kiếm ngữ nghĩa, vector giúp tìm những document có nội dung gần với câu hỏi. Tuy nhiên, nhiều ứng dụng còn phải giới hạn kết quả theo các điều kiện nghiệp vụ: chỉ lấy tài liệu đã xuất bản, đúng tenant, đúng loại tài liệu, thuộc một khoảng thời gian hoặc không nằm trong danh sách trạng thái bị loại. Những điều kiện này được biểu diễn bằng metadata filter.

Spring AI hỗ trợ biểu thức lọc metadata thông qua `filterExpression` của `SearchRequest` và kiểu `Filter.Expression`. Biểu thức có thể so sánh giá trị, kiểm tra một field có thuộc tập giá trị hay không, rồi kết hợp nhiều điều kiện bằng AND, OR và NOT. Hiểu đúng các toán tử và cách nhóm điều kiện giúp truy vấn rõ ràng, tránh lấy nhầm dữ liệu và giữ phạm vi truy xuất đúng với nghiệp vụ.

## 1. Metadata filter giải quyết vấn đề gì?

Giả sử một `VectorStore` chứa tài liệu của nhiều khách hàng. Người dùng hỏi: “Quy trình xử lý sự cố thanh toán là gì?”. Semantic search có thể tìm được tài liệu liên quan về mặt nội dung, nhưng ứng dụng còn phải bảo đảm kết quả thuộc đúng khách hàng, đúng trạng thái và đúng loại tài liệu.

Một document có thể mang metadata như sau:

```java
Document document = new Document(
        "Khi payment-api không phản hồi, kiểm tra health check và dependency database.",
        Map.of(
                "tenantId", "tenant-a",
                "documentType", "runbook",
                "status", "PUBLISHED",
                "priority", 2,
                "publishedYear", 2025));
```

Metadata filter cho phép tìm kiếm trong phần dữ liệu thỏa điều kiện cấu trúc. Query và filter có vai trò khác nhau:

| Thành phần | Câu hỏi mà nó trả lời | Ví dụ |
|---|---|---|
| `query` | Nội dung nào gần với ý định tìm kiếm? | “Cách xử lý sự cố thanh toán” |
| Metadata filter | Document nào được phép tham gia tìm kiếm? | `tenantId == 'tenant-a' && status == 'PUBLISHED'` |

Filter không tạo embedding và không thay đổi ý nghĩa của query. Trong semantic search, vector store vẫn dùng `EmbeddingModel` để biểu diễn query; filter giới hạn tập document mà backend xét theo metadata.

## 2. Hai cách biểu diễn filter trong Spring AI

Spring AI hỗ trợ hai cách phổ biến để truyền điều kiện lọc vào `SearchRequest`:

1. **Chuỗi biểu thức:** truyền DSL dạng text qua `.filterExpression(String)`.
2. **Biểu thức có cấu trúc:** tạo `Filter.Expression` bằng `FilterExpressionBuilder`, rồi truyền qua `.filterExpression(Filter.Expression)`.

Ví dụ với chuỗi:

```java
SearchRequest request = SearchRequest.builder()
        .query("Quy trình xử lý sự cố thanh toán")
        .topK(8)
        .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
        .build();
```

Ví dụ với expression builder:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression filter = b.and(
        b.eq("tenantId", "tenant-a"),
        b.eq("status", "PUBLISHED")
).build();

SearchRequest request = SearchRequest.builder()
        .query("Quy trình xử lý sự cố thanh toán")
        .topK(8)
        .filterExpression(filter)
        .build();
```

Chuỗi biểu thức gọn và dễ đọc với điều kiện đơn giản. `Filter.Expression` hữu ích khi cần xây điều kiện động từ các giá trị đã được kiểm tra, hoặc khi muốn ghép nhiều nhánh logic mà không tự nối chuỗi. Tên package và method cần được xác nhận theo release Spring AI mà dự án sử dụng.

## 3. Các toán tử so sánh

Toán tử so sánh dùng để kiểm tra giá trị metadata của một field so với một literal. Những toán tử phổ biến gồm:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `==` | Bằng | `status == 'PUBLISHED'` |
| `!=` | Khác | `status != 'ARCHIVED'` |
| `>` | Lớn hơn | `priority > 2` |
| `>=` | Lớn hơn hoặc bằng | `publishedYear >= 2024` |
| `<` | Nhỏ hơn | `priority < 5` |
| `<=` | Nhỏ hơn hoặc bằng | `publishedYear <= 2026` |

Ví dụ tìm tài liệu đã xuất bản từ năm 2024:

```java
SearchRequest request = SearchRequest.builder()
        .query("Chính sách bảo vệ dữ liệu khách hàng")
        .topK(10)
        .filterExpression("status == 'PUBLISHED' && publishedYear >= 2024")
        .build();
```

Các literal cần có kiểu dữ liệu phù hợp với metadata:

- Chuỗi thường được đặt trong dấu nháy đơn, ví dụ `'PUBLISHED'`.
- Số được ghi trực tiếp, ví dụ `priority >= 2`.
- Boolean dùng `true` hoặc `false`, ví dụ `isPublic == true`.
- Tên field phải khớp chính xác với khóa metadata đã lưu.

Nếu `publishedYear` được lưu dưới dạng chuỗi, phép so sánh có thể không mang ý nghĩa số học như mong muốn. Hãy lưu số dưới kiểu số khi cần so sánh số. Với ngày tháng, thống nhất kiểu dữ liệu và định dạng ở cả ingest lẫn filter; khả năng so sánh date/time phụ thuộc backend.

### Ví dụ dùng FilterExpressionBuilder

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("status", "PUBLISHED"),
        b.gte("publishedYear", 2024)
).build();
```

Các method thường dùng của builder tương ứng với các phép so sánh như `eq`, `ne`, `gt`, `gte`, `lt` và `lte`. Tên method và overload cần đối chiếu Javadoc của phiên bản Spring AI đang dùng.

## 4. Kiểm tra một field có thuộc tập giá trị: IN

`IN` kiểm tra giá trị metadata có nằm trong một tập giá trị được cho hay không. Đây là cách viết gọn khi một field có thể nhận nhiều giá trị hợp lệ.

Ví dụ chỉ tìm tài liệu thuộc loại `guide`, `runbook` hoặc `policy`:

```java
SearchRequest request = SearchRequest.builder()
        .query("Cách xử lý sự cố production")
        .topK(10)
        .filterExpression("documentType in ['guide', 'runbook', 'policy']")
        .build();
```

Nếu không dùng `IN`, có thể viết nhiều điều kiện bằng OR:

```text
documentType == 'guide'
    OR documentType == 'runbook'
    OR documentType == 'policy'
```

`IN` giúp biểu thức ngắn và dễ mở rộng khi tập giá trị dài. Với `FilterExpressionBuilder`, có thể dùng:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression allowedTypes = b.in(
        "documentType",
        "guide",
        "runbook",
        "policy").build();
```

Tập giá trị nên có cùng kiểu với metadata field. Ví dụ, nếu `priority` là số thì các giá trị trong tập phải là số; không nên trộn chuỗi `'2'` với số `2`.

## 5. Loại trừ một tập giá trị: NIN

`NIN` (not in) kiểm tra metadata field không thuộc tập giá trị đã chỉ định. Nó hữu ích khi muốn loại một số trạng thái hoặc loại tài liệu khỏi kết quả.

Ví dụ bỏ qua tài liệu `DRAFT` và `ARCHIVED`:

```java
SearchRequest request = SearchRequest.builder()
        .query("Quy trình vận hành dịch vụ")
        .topK(10)
        .filterExpression("status nin ['DRAFT', 'ARCHIVED']")
        .build();
```

Tương đương về ý định với việc phủ định điều kiện IN:

```text
NOT (status in ['DRAFT', 'ARCHIVED'])
```

Builder có method `nin` trong các phiên bản hỗ trợ:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.nin(
        "status",
        "DRAFT",
        "ARCHIVED").build();
```

Không nên mặc định `NIN` sẽ coi metadata bị thiếu giống metadata có giá trị khác các phần tử trong tập. Cách xử lý field không tồn tại hoặc null có thể phụ thuộc parser và backend. Nếu dữ liệu có thể thiếu field, hãy xác định rõ chính sách và kiểm thử trường hợp đó.

## 6. Kết hợp điều kiện bằng AND

`AND` yêu cầu tất cả điều kiện con đều đúng. Có thể viết bằng từ khóa `AND`, chữ thường `and` hoặc toán tử `&&` trong filter string.

Ví dụ chỉ tìm tài liệu đã xuất bản, thuộc tenant hiện tại và có độ ưu tiên từ 2 trở lên:

```java
SearchRequest request = SearchRequest.builder()
        .query("Hướng dẫn xử lý sự cố thanh toán")
        .topK(8)
        .filterExpression(
                "tenantId == 'tenant-a' && status == 'PUBLISHED' && priority >= 2")
        .build();
```

Kết quả chỉ gồm document thỏa cả ba điều kiện. Nếu một điều kiện sai, document không được đưa vào tập kết quả.

Với builder:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("tenantId", "tenant-a"),
        b.and(
                b.eq("status", "PUBLISHED"),
                b.gte("priority", 2))
).build();
```

AND thường được dùng để áp dụng các ràng buộc bắt buộc như tenant, trạng thái hiệu lực, loại tài liệu hoặc thời gian áp dụng. Trong hệ thống nhiều tenant, điều kiện tenant phải được thêm từ ngữ cảnh xác thực phía server.

## 7. Kết hợp điều kiện bằng OR

`OR` yêu cầu ít nhất một điều kiện con đúng. Có thể dùng `OR`, `or` hoặc `||` trong filter string.

Ví dụ tìm tài liệu có trạng thái `PUBLISHED` hoặc `APPROVED`:

```java
SearchRequest request = SearchRequest.builder()
        .query("Chính sách triển khai dịch vụ")
        .topK(10)
        .filterExpression("status == 'PUBLISHED' || status == 'APPROVED'")
        .build();
```

OR hữu ích khi một nghiệp vụ chấp nhận nhiều trạng thái hoặc nhiều nhóm tài liệu. Tuy nhiên, một nhánh OR quá rộng có thể làm tập document lớn hơn dự kiến.

Ví dụ kết hợp AND và OR: chỉ tìm trong tenant `tenant-a`, nhưng chấp nhận tài liệu loại `guide` hoặc `runbook`:

```text
tenantId == 'tenant-a' && (documentType == 'guide' || documentType == 'runbook')
```

Builder tương ứng:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("tenantId", "tenant-a"),
        b.or(
                b.eq("documentType", "guide"),
                b.eq("documentType", "runbook"))
).build();
```

## 8. Phủ định điều kiện bằng NOT

`NOT` đảo kết quả logic của biểu thức con. Nếu biểu thức con đúng, `NOT` trả false; nếu biểu thức con sai, `NOT` trả true.

Ví dụ loại tài liệu đã lưu trữ:

```text
NOT (status == 'ARCHIVED')
```

Hoặc phủ định một phép so sánh số:

```text
NOT (priority < 2)
```

Với `FilterExpressionBuilder`, có thể dùng `not(...)`:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression notArchived = b.not(
        b.eq("status", "ARCHIVED")).build();
```

NOT đặc biệt hữu ích khi muốn loại một điều kiện phức hợp, ví dụ loại tất cả tài liệu vừa thuộc nhóm tạm thời vừa có trạng thái hết hiệu lực. Với biểu thức dài, nên nhóm điều kiện bằng ngoặc hoặc builder để người đọc hiểu chính xác phần nào đang bị phủ định.

Lưu ý: phủ định một biểu thức không tự xác định cách xử lý metadata null hoặc field không tồn tại. Nếu dữ liệu có thể thiếu field, hãy kiểm tra hành vi của adapter và dùng điều kiện null rõ ràng nếu được hỗ trợ.

## 9. Nhóm điều kiện và thứ tự logic

Khi kết hợp nhiều AND, OR và NOT, biểu thức có thể trở nên khó đọc nếu không nhóm rõ ràng. Dùng dấu ngoặc để thể hiện ý định, đặc biệt khi một nhánh OR nằm trong một điều kiện AND lớn.

Ví dụ yêu cầu:

- Chỉ lấy document thuộc `tenant-a`.
- Document phải đang `PUBLISHED`.
- Loại tài liệu phải là `guide` hoặc `runbook`.
- Document không được có trạng thái `ARCHIVED`.

Filter string:

```text
tenantId == 'tenant-a'
    AND status == 'PUBLISHED'
    AND (documentType in ['guide', 'runbook'])
    AND NOT (status == 'ARCHIVED')
```

Builder expression:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("tenantId", "tenant-a"),
        b.and(
                b.in("documentType", "guide", "runbook"),
                b.not(b.eq("status", "ARCHIVED")))
).build();
```

Builder trả về một expression có cấu trúc; `.build()` chuyển cấu trúc đó thành `Filter.Expression` để truyền vào `SearchRequest`.

Đừng dựa vào thứ tự ưu tiên AND/OR mà không kiểm tra grammar của parser. Ngoặc giúp biểu thức dễ đọc, giảm hiểu nhầm và dễ kiểm thử. Với biểu thức động phức tạp, `Filter.ExpressionBuilder` thường dễ kiểm soát hơn việc nối chuỗi.

## 10. Dùng filter expression trong SearchRequest

Filter thường được kết hợp với query và `topK` trong một `SearchRequest`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class PolicySearchService {

    private final VectorStore vectorStore;

    public PolicySearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question, String trustedTenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        Filter.Expression allowedDocuments = b.and(
                b.eq("tenantId", trustedTenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.in("documentType", "policy", "runbook"))
        ).build();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(8)
                .similarityThreshold(0.70)
                .filterExpression(allowedDocuments)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Ví dụ giả định `trustedTenantId` đã được lấy từ security context đã xác thực. Trong code hoàn chỉnh cần import `Filter` và `FilterExpressionBuilder` từ package filter của Spring AI, kiểm tra query không rỗng và xác nhận adapter hỗ trợ các toán tử được dùng.

Khi gọi `similaritySearch(request)`, vector store sử dụng query để tạo embedding và chuyển filter sang backend theo khả năng của adapter. Filter không được embedding như một phần của câu hỏi.

## 11. So sánh filter string và Filter.ExpressionBuilder

| Tiêu chí | Filter string | `Filter.ExpressionBuilder` |
|---|---|---|
| Độ ngắn | Ngắn, dễ đọc với điều kiện đơn giản | Dài hơn do tạo từng node biểu thức |
| Điều kiện tĩnh | Rất tiện | Cũng phù hợp |
| Điều kiện động | Dễ mắc lỗi nếu nối chuỗi thủ công | Dễ ghép từ các biểu thức và giá trị đã xác thực |
| Nhóm logic phức tạp | Cần ngoặc và kiểm soát grammar | Thể hiện cấu trúc AND/OR/NOT qua method |
| Kiểm tra kiểu | Parser phân tích chuỗi lúc runtime | Builder tạo expression có cấu trúc |
| Khả năng tương thích | Parser và adapter phải hỗ trợ cú pháp | Adapter phải hỗ trợ expression type tương ứng |

Không có cách nào thay thế việc kiểm tra khả năng của backend. Cả hai hình thức cuối cùng đều phải được adapter chuyển thành filter native mà vector database hỗ trợ.

## 12. Metadata cần được chuẩn bị như thế nào?

Filter chỉ có thể hoạt động trên metadata được lưu cùng document. Vì vậy, schema metadata phải được thiết kế từ bước ingest.

Ví dụ một document:

```java
Document document = new Document(
        "Runbook hướng dẫn khôi phục dịch vụ thanh toán.",
        Map.of(
                "tenantId", "tenant-a",
                "documentType", "runbook",
                "status", "PUBLISHED",
                "priority", 2,
                "publishedYear", 2025,
                "isConfidential", true));
```

Các quy tắc cần giữ nhất quán:

- Tên field thống nhất giữa tất cả document cùng loại.
- Kiểu dữ liệu ổn định: số là số, boolean là boolean, chuỗi là chuỗi.
- Giá trị enum dùng tập từ vựng chuẩn, ví dụ `PUBLISHED`, `DRAFT`, `ARCHIVED`.
- Field dùng để lọc phải được lưu ở metadata, không chỉ xuất hiện trong text.
- Mỗi chunk kế thừa các metadata phân quyền và nguồn từ tài liệu cha.
- Khi cập nhật document, phải cập nhật metadata cũ nếu trạng thái hoặc phạm vi truy cập thay đổi.

Một field metadata bị thiếu không giống một field có giá trị `false`, `0` hoặc chuỗi rỗng. Cần quyết định rõ liệu tài liệu thiếu field có bị loại, được giữ hay được xử lý riêng.

## 13. Null và field không tồn tại

Một số filter DSL hỗ trợ kiểm tra `IS NULL` và `IS NOT NULL`, nhưng không phải mọi vector store đều triển khai các phép kiểm tra này. Nếu dùng chúng, cần xác nhận adapter/backend hỗ trợ trước khi triển khai.

Ví dụ dạng string ở backend/parser có hỗ trợ:

```text
publishedAt IS NULL
```

Hoặc:

```text
publishedAt IS NOT NULL
```

Với `FilterExpressionBuilder`, một số release cung cấp `isNull(field)` và `isNotNull(field)`. Hãy kiểm tra đúng Javadoc và test với backend thực tế. Không nên giả định `field != 'x'` sẽ tự bao gồm những document không có field đó; cách xử lý null và missing field phụ thuộc implementation.

## 14. An toàn khi tạo filter động

Filter có thể ảnh hưởng đến phạm vi dữ liệu được truy cập. Nếu ứng dụng nối trực tiếp chuỗi do client gửi vào filter expression, người dùng có thể thay đổi điều kiện ngoài ý muốn hoặc tạo biểu thức không hợp lệ.

Các nguyên tắc an toàn:

1. Lấy `tenantId`, vai trò và phạm vi quyền từ security context phía server.
2. Chỉ cho phép field metadata nằm trong danh sách được ứng dụng định nghĩa.
3. Chỉ cho phép toán tử và giá trị phù hợp với nghiệp vụ.
4. Dùng `Filter.ExpressionBuilder` để tạo expression từ giá trị đã xác thực khi filter động.
5. Không nhận toàn bộ filter DSL tự do từ client nếu không có parser/allowlist và kiểm soát quyền phù hợp.
6. Luôn áp dụng authorization ở tầng nghiệp vụ; filter là điều kiện truy vấn hỗ trợ, không phải ranh giới bảo mật duy nhất.

Ví dụ không nên làm:

```java
// Không chuyển chuỗi filter tự do do client gửi thẳng xuống vector store.
SearchRequest request = SearchRequest.builder()
        .query(question)
        .filterExpression(requestBody.filter())
        .build();
```

Thay vào đó, service nên tự xây điều kiện từ các thuộc tính đã xác thực:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression tenantScope = b.eq("tenantId", authenticatedTenantId).build();

SearchRequest request = SearchRequest.builder()
        .query(question)
        .filterExpression(tenantScope)
        .build();
```

Ở đây `authenticatedTenantId` phải đến từ principal hoặc security context, không phải giá trị tenant tùy ý trong request body.

## 15. Khả năng hỗ trợ phụ thuộc vector store

Spring AI cung cấp một biểu diễn filter ở tầng abstraction, nhưng không phải backend nào cũng hỗ trợ mọi phép toán hoặc mọi kiểu metadata. Adapter phải dịch expression sang cú pháp native của vector database.

| Nhóm toán tử | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| So sánh chuỗi | `status == 'PUBLISHED'` | Hỗ trợ field string và phép so sánh tương ứng |
| So sánh số | `priority >= 2` | Kiểu metadata phải là số và backend hỗ trợ range query |
| Tập giá trị | `documentType in ['guide', 'runbook']` | Hỗ trợ IN/NIN và kiểu giá trị trong tập |
| Logic | `a && b`, `a || b`, `not (a)` | Hỗ trợ AND/OR/NOT và nhóm biểu thức |
| Null | `publishedAt IS NULL` | Nhiều backend chưa hỗ trợ đầy đủ |

Nếu backend không hỗ trợ một toán tử, hãy thay đổi cách biểu diễn metadata hoặc thiết kế truy vấn tương đương được backend hỗ trợ. Không nên bỏ filter quan trọng về tenant hoặc quyền truy cập chỉ để request chạy thành công.

## 16. Kiểm thử filter expression

Nên kiểm thử cả biểu thức đơn giản và tổ hợp logic. Tạo dữ liệu mẫu có metadata khác nhau để xác nhận document nào được giữ hoặc bị loại.

Một ma trận kiểm thử có thể gồm:

| Trường hợp | Dữ liệu mẫu | Kết quả mong đợi |
|---|---|---|
| Equality | `status=PUBLISHED` | Chỉ document có trạng thái đúng được giữ |
| Inequality | `status!=ARCHIVED` | Loại document có trạng thái ARCHIVED theo semantics backend |
| Range | `priority>=3` | Chỉ document có priority từ 3 trở lên |
| IN | `type in [guide, runbook]` | Giữ hai loại trong tập |
| NIN | `type nin [draft, temp]` | Loại các loại trong tập |
| AND | `tenant=a AND status=PUBLISHED` | Cả hai điều kiện phải đúng |
| OR | `status=PUBLISHED OR status=APPROVED` | Ít nhất một điều kiện đúng |
| NOT | `NOT status=ARCHIVED` | Phủ định điều kiện đã nhóm |
| AND + OR | `tenant=a AND (type=guide OR type=runbook)` | Giữ đúng hai loại trong tenant đã chọn |
| Null/missing | Field có, null hoặc không có | Hành vi đúng theo hỗ trợ của adapter |

Không chỉ kiểm tra parser chấp nhận biểu thức. Integration test cần xác nhận kết quả thật từ vector store, vì backend có thể hỗ trợ khác nhau. Kiểm tra cả trường hợp filter trả về rỗng và trường hợp nhiều document cùng thỏa điều kiện.

## 17. Những lỗi thường gặp

- **Dùng nhầm `=` thay cho `==`:** grammar filter thường yêu cầu toán tử so sánh đúng cú pháp.
- **Quên dấu nháy cho chuỗi:** literal string không được parser hiểu như mong muốn.
- **So sánh sai kiểu:** lưu năm dưới dạng chuỗi nhưng lọc như số.
- **Dùng IN với tập giá trị sai kiểu:** field số nhưng danh sách chứa chuỗi.
- **Kết hợp AND/OR không có ngoặc:** biểu thức được hiểu khác với ý định nghiệp vụ.
- **Dùng NOT với field có thể thiếu:** nhầm lẫn giữa phủ định và xử lý null/missing.
- **Giả định mọi backend hỗ trợ mọi toán tử:** adapter có thể không triển khai IN, NIN, NOT hoặc null checks như nhau.
- **Nối chuỗi filter từ input không tin cậy:** có thể làm thay đổi phạm vi truy vấn.
- **Không lưu metadata lúc ingest:** filter tham chiếu field không tồn tại hoặc không đồng nhất.
- **Coi filter là authorization duy nhất:** bỏ sót kiểm tra quyền ở tầng ứng dụng.

## 18. Quy trình xây dựng filter trong ứng dụng

1. Xác định các metadata field cần lọc và kiểu dữ liệu của từng field.
2. Chuẩn hóa metadata ngay trong ingestion pipeline.
3. Xác định điều kiện bắt buộc như tenant, trạng thái và phạm vi quyền.
4. Chọn phép so sánh, IN/NIN và logic AND/OR/NOT theo nghiệp vụ.
5. Dùng filter string cho biểu thức tĩnh, đơn giản; dùng `Filter.ExpressionBuilder` cho biểu thức động hoặc phức tạp.
6. Nhóm điều kiện rõ ràng và không dựa vào precedence ngầm định.
7. Kiểm tra toán tử mà adapter/backend hỗ trợ.
8. Kiểm thử với dữ liệu có metadata đầy đủ, thiếu field và các giá trị biên.
9. Tạo filter bảo mật từ security context và kiểm tra quyền ở tầng nghiệp vụ.

Metadata filter giúp kết hợp tìm kiếm ngữ nghĩa với các điều kiện nghiệp vụ chính xác. Trong Spring AI, có thể dùng các toán tử so sánh, `IN`, `NIN` và kết hợp điều kiện bằng AND, OR, NOT thông qua chuỗi biểu thức hoặc `Filter.ExpressionBuilder`. Khi thiết kế metadata nhất quán, nhóm biểu thức rõ ràng và kiểm thử theo từng vector store implementation, ứng dụng có thể thu hẹp kết quả đúng phạm vi, giảm nhiễu và bảo vệ dữ liệu theo tenant/quyền truy cập.

## Tài liệu tham khảo

- [Spring AI 1.0 – Vector Databases và Metadata Filters](https://docs.spring.io/spring-ai/reference/1.0/api/vectordbs.html)
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Filter API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/Filter.html)
