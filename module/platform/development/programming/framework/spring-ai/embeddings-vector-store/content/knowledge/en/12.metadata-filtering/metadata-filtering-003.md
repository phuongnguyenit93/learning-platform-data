# Tạo bộ lọc bằng FilterExpressionBuilder

Khi nhiều loại tài liệu cùng nằm trong một vector index, truy vấn theo độ tương đồng có thể trả về các đoạn gần nghĩa nhưng không thuộc đúng phạm vi người dùng cần. Ví dụ, câu hỏi về chính sách nhân sự có thể khớp với tài liệu đã hết hiệu lực, tài liệu của tenant khác hoặc một bản nháp nội bộ. Metadata filter giúp giới hạn tập document theo những thuộc tính đã lưu trong lúc ingestion trước khi ứng dụng sử dụng kết quả.

Spring AI cung cấp `FilterExpressionBuilder` để tạo biểu thức lọc bằng Java DSL. Thay vì ghép chuỗi biểu thức thủ công, ứng dụng có thể kết hợp các điều kiện so sánh, tập hợp và logic thành một `Filter.Expression`, sau đó truyền vào `SearchRequest` hoặc thao tác xóa của `VectorStore`. Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, builder này là cách thể hiện điều kiện lọc có cấu trúc; khả năng thực thi từng toán tử vẫn phụ thuộc backend vector store đang sử dụng.

## 1. Metadata filter giải quyết vấn đề gì?

Mỗi `Document` có thể mang metadata như `tenantId`, `department`, `status`, `documentType`, `sourceId`, `publishedAt` hoặc `visibility`. Khi ghi document vào `VectorStore`, những trường này được lưu cùng nội dung và vector theo khả năng của backend.

Ví dụ, một index dùng chung có thể chứa:

| ID | Nội dung | Metadata |
|---|---|---|
| `hr-001` | Quy trình xin nghỉ phép | `department=hr`, `status=PUBLISHED`, `tenantId=acme` |
| `hr-002` | Bản nháp chính sách nghỉ phép | `department=hr`, `status=DRAFT`, `tenantId=acme` |
| `it-001` | Hướng dẫn cấu hình máy chủ | `department=it`, `status=PUBLISHED`, `tenantId=acme` |
| `hr-003` | Quy trình nghỉ phép của tổ chức khác | `department=hr`, `status=PUBLISHED`, `tenantId=globex` |

Nếu chỉ tìm theo vector, cả bốn document có thể có nội dung gần câu hỏi “Làm sao để xin nghỉ phép?”. Nếu ứng dụng chỉ muốn tài liệu đã xuất bản của phòng nhân sự thuộc tenant hiện tại, cần kết hợp similarity search với filter tương ứng.

Filter metadata không tạo embedding mới và không thay đổi nội dung document. Nó bổ sung điều kiện chọn bản ghi dựa trên metadata đã lưu. Vì vậy, một field muốn dùng để lọc phải được đưa vào metadata từ bước ingestion và có tên, kiểu dữ liệu nhất quán.

## 2. FilterExpressionBuilder là gì?

`FilterExpressionBuilder` thuộc package `org.springframework.ai.vectorstore.filter`. Đây là DSL builder để tạo `Filter.Expression`, biểu diễn một điều kiện hoặc tổ hợp điều kiện metadata theo cấu trúc.

Ví dụ đơn giản nhất:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.eq("country", "VN").build();
```

Biểu thức trên tương đương điều kiện `country == 'VN'`. `eq` tạo một điều kiện bằng nhau; `build()` chuyển node DSL thành `Filter.Expression` để truyền cho API nhận filter.

Builder không truy vấn database trực tiếp và cũng không tự kiểm tra metadata có tồn tại trong index hay không. Nó tạo biểu diễn chung để integration của `VectorStore` chuyển đổi sang cú pháp mà backend hiểu được. Tên key vẫn là chuỗi, nên ứng dụng cần quản lý schema metadata và tránh gõ sai tên field.

## 3. Các toán tử so sánh

Builder cung cấp những toán tử so sánh phổ biến:

| Phương thức | Ý nghĩa | Ví dụ |
|---|---|---|
| `eq(key, value)` | Bằng | `b.eq("status", "PUBLISHED")` |
| `ne(key, value)` | Khác | `b.ne("status", "DELETED")` |
| `gt(key, value)` | Lớn hơn | `b.gt("priority", 3)` |
| `gte(key, value)` | Lớn hơn hoặc bằng | `b.gte("publishedYear", 2024)` |
| `lt(key, value)` | Nhỏ hơn | `b.lt("expiresAtEpoch", 1893456000L)` |
| `lte(key, value)` | Nhỏ hơn hoặc bằng | `b.lte("priority", 5)` |

Ví dụ lọc tài liệu đã xuất bản từ năm 2024:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.and(
    b.eq("status", "PUBLISHED"),
    b.gte("publishedYear", 2024)
).build();
```

Kiểu của giá trị truyền vào cần tương thích với kiểu metadata đã lưu. Nếu `publishedYear` được lưu dưới dạng số nguyên, hãy so sánh với một giá trị số; không chuyển thành chuỗi chỉ để biểu thức dễ đọc. Nếu lưu thời gian dưới dạng epoch, dùng cùng đơn vị và kiểu số ở cả ingestion lẫn filter.

## 4. Kết hợp điều kiện AND và OR

`and(left, right)` yêu cầu cả hai nhánh cùng đúng. `or(left, right)` yêu cầu ít nhất một nhánh đúng. Có thể lồng nhiều điều kiện để biểu diễn quy tắc nghiệp vụ.

Ví dụ: tìm tài liệu thuộc tenant hiện tại, đã xuất bản và thuộc phòng nhân sự hoặc phòng pháp chế:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.and(
    b.eq("tenantId", tenantId),
    b.and(
        b.eq("status", "PUBLISHED"),
        b.or(
            b.eq("department", "hr"),
            b.eq("department", "legal")
        )
    )
).build();
```

Về logic, điều kiện tương đương:

```text
tenantId == tenantId hiện tại
AND status == 'PUBLISHED'
AND (department == 'hr' OR department == 'legal')
```

Nên nhóm điều kiện theo ý nghĩa nghiệp vụ và dùng `group(...)` khi muốn thể hiện rõ một nhánh logic cần được đánh giá cùng nhau. Đừng dựa vào thứ tự ưu tiên toán tử mà không đọc lại cấu trúc biểu thức đã tạo.

## 5. Nhóm biểu thức và phủ định

`group(expression)` tạo nhóm logic; `not(expression)` phủ định điều kiện con. Hai phương thức này hữu ích khi biểu thức có nhiều nhánh.

Ví dụ: tài liệu thuộc tenant hiện tại và hoặc là tài liệu công khai, hoặc do chính người dùng sở hữu; đồng thời loại tài liệu đã bị thu hồi:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression visibility = b.or(
    b.eq("visibility", "PUBLIC"),
    b.eq("ownerId", userId)
);

Filter.Expression expression = b.and(
    b.eq("tenantId", tenantId),
    b.and(
        b.group(visibility),
        b.not(b.eq("status", "REVOKED"))
    )
).build();
```

Biểu thức giúp đọc rõ phạm vi tenant, quy tắc hiển thị và trạng thái bị loại trừ. Tuy nhiên, filter chỉ là một lớp điều kiện truy xuất. Với tài liệu nhạy cảm, ứng dụng vẫn cần xác thực principal và kiểm tra quyền ở phía server trước khi đưa nội dung vào prompt hoặc trả về client.

## 6. Lọc theo danh sách với IN và NIN

Khi một field có thể nhận nhiều giá trị hợp lệ, `in` và `nin` giúp tránh phải tạo nhiều nhánh OR hoặc AND.

Ví dụ chỉ lấy tài liệu thuộc một trong ba phòng ban:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.in(
    "department",
    "hr",
    "legal",
    "finance"
).build();
```

`in(key, values...)` chọn document có giá trị metadata nằm trong tập đã cho. `nin(key, values...)` chọn document có giá trị không nằm trong tập đó.

Ví dụ loại các trạng thái không được phép hiển thị:

```java
Filter.Expression expression = b.nin(
    "status",
    "DRAFT",
    "REVOKED",
    "DELETED"
).build();
```

Nếu danh sách giá trị rỗng, hãy quyết định rõ ý nghĩa nghiệp vụ trước khi tạo filter. Không nên mặc định danh sách rỗng có nghĩa là “không giới hạn”, vì điều đó có thể vô tình mở rộng phạm vi truy vấn. Hãy kiểm tra input và từ chối hoặc xử lý trường hợp rỗng một cách tường minh.

## 7. Kiểm tra giá trị null

Builder có `isNull(key)` và `isNotNull(key)` để tạo điều kiện kiểm tra field null hoặc không null:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression missingExpiry = b.isNull("expiresAt").build();
Filter.Expression hasOwner = b.isNotNull("ownerId").build();
```

Không phải mọi vector store đều hỗ trợ `IS NULL` và `IS NOT NULL`. Tài liệu Spring AI cũng cảnh báo hai toán tử này chưa được triển khai trong tất cả backend. Trước khi sử dụng, cần xác nhận integration cụ thể hỗ trợ chúng; nếu không, hãy thiết kế metadata có giá trị trạng thái tường minh như `hasExpiry=true/false` hoặc chuẩn hóa dữ liệu theo cách backend có thể lọc.

Ngoài ra, cần phân biệt field không tồn tại với field có giá trị null. Backend có thể xử lý hai trường hợp này khác nhau. Nếu ứng dụng cần lọc chính xác, nên định nghĩa schema metadata rõ ràng và ghi nhận giá trị mặc định ngay trong quá trình ingestion.

## 8. Truyền Filter.Expression vào SearchRequest

Sau khi tạo expression, truyền nó vào `SearchRequest.builder().filterExpression(...)`. Ví dụ service tìm kiếm tài liệu đã xuất bản trong tenant hiện tại:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> searchPublished(
            String question,
            String authenticatedTenantId) {

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
            b.eq("tenantId", authenticatedTenantId),
            b.eq("status", "PUBLISHED")
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression(filter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Ở đây, `authenticatedTenantId` phải đến từ principal hoặc ngữ cảnh đã xác thực ở server. Không lấy trực tiếp tenant ID từ query parameter rồi dùng làm điều kiện phân quyền. `FilterExpressionBuilder` giúp biểu diễn filter rõ ràng; nó không xác thực người dùng hoặc tự tạo metadata tenant cho document.

## 9. Dùng cùng biểu thức cho thao tác xóa

`VectorStore` cũng hỗ trợ xóa document bằng `Filter.Expression` nếu implementation backend cung cấp khả năng tương ứng. Ví dụ xóa các document thuộc một nguồn trong tenant cụ thể:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression deleteFilter = b.and(
    b.eq("tenantId", tenantId),
    b.eq("sourceId", sourceId)
).build();

vectorStore.delete(deleteFilter);
```

Đây là thao tác có ảnh hưởng đến dữ liệu. Hãy tạo điều kiện từ ID nguồn và tenant đã xác minh, giới hạn phạm vi bằng các field bắt buộc, và kiểm thử trên dữ liệu thử trước khi chạy trên index thật. Không dùng filter do client gửi nguyên trạng cho thao tác xóa.

Khả năng xóa theo filter không giống nhau giữa các backend. Một số backend thực hiện filter-delete phía server; backend khác có thể phải liệt kê bản ghi rồi lọc ở client. Với index lớn, chi phí và thời gian thực hiện có thể khác biệt đáng kể. Hãy kiểm tra tài liệu implementation trước khi dùng trong job dọn dữ liệu quy mô lớn.

## 10. FilterExpressionBuilder và chuỗi filter

Spring AI cũng cho phép truyền biểu thức filter dạng chuỗi SQL-like, ví dụ:

```java
SearchRequest request = SearchRequest.builder()
    .query("Quy trình xin nghỉ phép")
    .topK(5)
    .filterExpression("tenantId == 'acme' && status == 'PUBLISHED'")
    .build();
```

Hai cách biểu diễn có mục tiêu tương tự nhưng cách xây dựng khác nhau:

| Cách dùng | Đặc điểm | Khi phù hợp |
|---|---|---|
| `FilterExpressionBuilder` | Tạo cây biểu thức qua các phương thức Java và giá trị có kiểu | Điều kiện được xây dựng từ logic ứng dụng hoặc cần tái sử dụng từng nhánh |
| Chuỗi filter | Viết biểu thức SQL-like dưới dạng text để parser chuyển thành expression | Filter ngắn, cố định và dễ đọc trong ví dụ hoặc cấu hình |

Builder giúp tránh tự nối chuỗi và giảm lỗi dấu nháy khi giá trị chứa ký tự đặc biệt. Tuy vậy, key vẫn là chuỗi và backend vẫn có thể từ chối toán tử hoặc kiểu dữ liệu không hỗ trợ. Không nên coi builder là cơ chế kiểm soát quyền hay một lớp xác thực input hoàn chỉnh.

## 11. Tính portable và khác biệt giữa backend

`Filter.Expression` là mô hình biểu thức chung để Spring AI có thể chuyển đổi sang cú pháp filter riêng của từng vector store. Mức độ hỗ trợ thực tế vẫn phụ thuộc integration:

| Nhóm tính năng | Ví dụ | Điều cần xác minh |
|---|---|---|
| So sánh | `eq`, `ne`, `gt`, `gte`, `lt`, `lte` | Kiểu metadata được so sánh và quy tắc ép kiểu |
| Logic | `and`, `or`, `not`, `group` | Cách nhóm biểu thức và thứ tự ưu tiên |
| Tập hợp | `in`, `nin` | Hỗ trợ mảng/list và giới hạn số phần tử |
| Null | `isNull`, `isNotNull` | Backend có triển khai hay không |
| Xóa theo filter | `vectorStore.delete(expression)` | Server-side hay client-side; chi phí trên index lớn |
| Kiểu dữ liệu | String, number, boolean, date-like value | Kiểu nào được lưu và hỗ trợ bởi native filter |

Ví dụ, tài liệu Spring AI về Pinecone cho thấy biểu thức portable được chuyển thành filter native của Pinecone. Tài liệu S3 Vector Store cũng minh họa chuyển expression thành cấu trúc filter của AWS SDK; riêng filter-delete ở S3 Vectors có thể liệt kê vector và đánh giá filter phía client vì dịch vụ không có API xóa theo filter phía server. Điều này cho thấy cùng một DSL không bảo đảm chi phí hoặc hiệu năng giống nhau ở mọi backend.

Vì vậy, hãy dùng tập toán tử chung mà backend mục tiêu hỗ trợ, viết integration test cho các điều kiện quan trọng và ghi rõ những filter nào là bắt buộc trong ứng dụng.

## 12. Quy tắc bảo mật khi tạo filter động

Filter thường chứa tenant ID, user ID, phòng ban hoặc trạng thái tài liệu. Những giá trị này có thể ảnh hưởng trực tiếp đến phạm vi dữ liệu được trả về. Một số quy tắc nên áp dụng:

1. **Lấy quyền từ server:** tenant, role và user ID phải đến từ principal đã xác thực hoặc hệ thống phân quyền đáng tin cậy.
2. **Cho phép danh sách key:** không cho client gửi tên metadata tùy ý để truy vấn các field nội bộ.
3. **Kiểm tra kiểu giá trị:** số phải là số, boolean phải là boolean, danh sách phải nằm trong giới hạn hợp lý.
4. **Không nối chuỗi tùy tiện:** dùng builder để biểu diễn điều kiện thay vì ghép input trực tiếp vào filter text.
5. **Giữ điều kiện bắt buộc:** filter tenant/ACL phải luôn được kết hợp với điều kiện tìm kiếm do người dùng chọn; không cho client ghi đè hoặc bỏ điều kiện này.
6. **Kiểm tra quyền trước LLM:** không đưa chunk chưa được phép truy cập vào prompt rồi mới ẩn nó khỏi giao diện.

Ví dụ, người dùng có thể chọn `department` trong danh sách phòng ban được phép; server ánh xạ lựa chọn đó sang một key cố định và vẫn kết hợp với tenant ID lấy từ principal. Nếu người dùng không có quyền chọn phòng ban, server bỏ qua tham số client và dùng phạm vi được cấp trong authorization context.

## 13. Kiểm thử biểu thức filter

Nên kiểm thử cả việc tạo expression lẫn cách backend thực thi. Một bộ kiểm tra cơ bản có thể gồm:

1. Tạo các document có metadata khác nhau về tenant, status, department và năm phát hành.
2. Ghi chúng vào vector store thử nghiệm.
3. Tạo filter bằng `eq` và xác nhận chỉ document đúng key/value được trả về.
4. Kiểm tra `and` và `or` với các tổ hợp có thể phân biệt rõ kết quả.
5. Kiểm tra `gt/gte/lt/lte` trên field số, không dùng chuỗi số.
6. Kiểm tra `in/nin` với danh sách nhiều giá trị và danh sách rỗng.
7. Chỉ kiểm tra `isNull/isNotNull` khi backend được chọn công bố hỗ trợ.
8. Kiểm tra tenant isolation: truy vấn bằng principal tenant A không trả document tenant B.
9. Nếu dùng filter-delete, xác nhận chỉ đúng các bản ghi mục tiêu bị xóa và ghi nhận chi phí thực tế.

Khi test `or` lồng trong `and`, hãy chọn dữ liệu sao cho nếu thiếu ngoặc thì kết quả sẽ khác. Cách này giúp phát hiện lỗi grouping hoặc chuyển đổi expression của backend.

## 14. Kết luận

`FilterExpressionBuilder` là DSL của Spring AI để tạo `Filter.Expression` từ các điều kiện metadata có cấu trúc. Builder hỗ trợ so sánh, kết hợp logic, nhóm, phủ định, kiểm tra tập hợp và kiểm tra null; expression có thể được truyền vào `SearchRequest` hoặc thao tác xóa của `VectorStore` khi backend hỗ trợ. Hãy giữ kiểu dữ liệu metadata nhất quán, lấy tenant và quyền từ server, kiểm tra các toán tử backend thực sự triển khai và đánh giá cả độ đúng lẫn chi phí filter. Như vậy, metadata filtering sẽ thu hẹp kết quả similarity search đúng phạm vi mà vẫn giữ được tính portable ở mức API Spring AI.

## Tài liệu tham khảo chính thức

- [Spring AI Vector Databases — Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI Filter API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/Filter.html)
- [Spring AI Pinecone — Metadata Filtering](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html)
- [Spring AI S3 Vector Store — Metadata Filtering and Filter-based Deletion](https://docs.spring.io/spring-ai/reference/api/vectordbs/s3-vector-store.html)
