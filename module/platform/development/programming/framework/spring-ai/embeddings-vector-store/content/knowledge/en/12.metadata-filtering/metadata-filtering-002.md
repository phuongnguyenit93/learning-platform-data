# Cú pháp lọc dạng chuỗi và biểu diễn Filter.Expression

Trong ứng dụng Spring AI, metadata đi cùng mỗi Document giúp mô tả nguồn, tenant, loại nội dung, trạng thái và các thuộc tính nghiệp vụ khác. Khi tìm kiếm, ứng dụng có thể dùng metadata filter để giới hạn tập tài liệu được phép xét theo các điều kiện đó.

Spring AI cung cấp hai cách biểu diễn điều kiện lọc: cú pháp dạng chuỗi gần giống SQL và cấu trúc Filter.Expression. Cả hai mô tả điều kiện trên metadata của Document, sau đó được adapter chuyển sang cách truy vấn phù hợp với vector store đang sử dụng.

## 1. Metadata filter giải quyết việc gì?

Tìm kiếm vector xếp hạng tài liệu theo mức độ gần với embedding của câu hỏi. Tuy nhiên, độ tương đồng ngữ nghĩa không thể hiện đầy đủ các quy tắc nghiệp vụ. Một tài liệu có thể gần về ngữ nghĩa nhưng thuộc tenant khác, đã hết hiệu lực, ở trạng thái nháp hoặc nằm ngoài phạm vi quyền của người dùng.

Metadata filter bổ sung các điều kiện như:

- Chỉ tìm tài liệu thuộc tenant hiện tại.
- Chỉ lấy tài liệu có trạng thái published.
- Giới hạn theo loại nội dung, ngôn ngữ hoặc ngày hiệu lực.
- Chọn tài liệu có version từ một mốc nhất định.
- Kết hợp nhiều điều kiện bằng AND, OR và NOT.

Ví dụ, một Document có thể mang metadata:

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;

Document document = new Document(
        "Hướng dẫn cấu hình dịch vụ tìm kiếm...",
        Map.of(
                "tenantId", "tenant-42",
                "category", "operations",
                "status", "published",
                "year", 2025,
                "isActive", true
        )
);
~~~

Metadata là các cặp key-value. Kiểu dữ liệu của value cần được giữ nhất quán giữa lúc ghi và lúc lọc. Trong ví dụ, year là số nguyên và isActive là boolean; không nên lúc ghi year dưới dạng số 2025, lúc khác lại lưu chuỗi "2025".

Metadata filter chỉ kiểm tra metadata. Nó không tìm từ khóa trong phần text và cũng không thay thế phép đo khoảng cách vector.

## 2. Hai cách biểu diễn điều kiện lọc

Spring AI có hai dạng chính:

| Dạng | Cách tạo | Phù hợp khi |
|---|---|---|
| Filter string | Viết biểu thức dưới dạng chuỗi | Điều kiện cố định, cấu hình khai báo hoặc biểu thức dễ đọc |
| Filter.Expression | Tạo cây biểu thức bằng FilterExpressionBuilder hoặc API Filter | Điều kiện được xây dựng từ dữ liệu đầu vào và cần kiểm soát kiểu dữ liệu |

Cả hai được truyền vào SearchRequest.Builder.filterExpression(...). Spring AI dùng FilterExpressionTextParser để phân tích chuỗi thành Filter.Expression. Với Filter.Expression, ứng dụng tạo cấu trúc điều kiện trực tiếp bằng Java.

Không phải mọi vector store đều hỗ trợ mọi tính năng filter. Tính di động của biểu thức chỉ áp dụng trong phạm vi adapter có hỗ trợ metadata filtering và các toán tử tương ứng.

## 3. Cú pháp filter dạng chuỗi

Filter string là một DSL gần giống mệnh đề WHERE của SQL. Ví dụ:

~~~text
country == 'VN'
genre == 'drama' && year >= 2020
isActive == true && status == 'published'
genre in ['comedy', 'documentary', 'drama']
~~~

Một số quy tắc cơ bản:

- Tên metadata đứng bên trái toán tử.
- Giá trị chuỗi đặt trong dấu nháy đơn.
- Số và số thập phân viết trực tiếp, không đặt trong dấu nháy.
- Boolean dùng true hoặc false.
- Danh sách giá trị đặt trong dấu ngoặc vuông.
- Dùng dấu ngoặc đơn để nhóm các điều kiện phức tạp.

Ví dụ với metadata của tài liệu nội bộ:

~~~text
tenantId == 'tenant-42'
&& status == 'published'
&& year >= 2024
&& isActive == true
~~~

Biểu thức trên chỉ khớp các Document đồng thời thuộc tenant-42, đã xuất bản, có year từ 2024 trở lên và đang hoạt động.

### Các toán tử so sánh

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| == | Bằng | status == 'published' |
| != | Khác | status != 'draft' |
| > | Lớn hơn | year > 2020 |
| >= | Lớn hơn hoặc bằng | year >= 2020 |
| < | Nhỏ hơn | price < 100 |
| <= | Nhỏ hơn hoặc bằng | priority <= 3 |

Các phép so sánh lớn hơn/nhỏ hơn phù hợp với metadata có kiểu số hoặc kiểu có thứ tự được backend hỗ trợ. Không nên so sánh ngày, số hoặc version được lưu dưới dạng chuỗi nếu ý nghĩa thứ tự không được định nghĩa rõ ràng.

### Kết hợp AND và OR

Dùng AND khi tất cả điều kiện phải đúng:

~~~text
tenantId == 'tenant-42'
&& status == 'published'
&& language == 'vi'
~~~

Dùng OR khi chỉ cần một trong các điều kiện đúng:

~~~text
category == 'security' || category == 'operations'
~~~

Có thể kết hợp AND và OR. Dùng ngoặc đơn để thể hiện rõ nhóm điều kiện:

~~~text
tenantId == 'tenant-42'
&& (category == 'security' || category == 'operations')
&& status == 'published'
~~~

Không nên dựa vào thứ tự ưu tiên toán tử khi biểu thức có nhiều nhóm logic. Viết ngoặc đơn rõ ràng giúp người đọc, parser và adapter diễn giải đúng ý định.

### IN, NOT IN và NOT

Dùng IN để kiểm tra một giá trị có thuộc danh sách cho phép:

~~~text
status in ['published', 'approved']
~~~

Dùng NOT IN để loại trừ một danh sách:

~~~text
category not in ['archived', 'temporary']
~~~

Có thể dùng NOT để phủ định một biểu thức:

~~~text
not (isActive == false)
~~~

Cú pháp cụ thể cần được kiểm tra theo parser và adapter của phiên bản đang sử dụng. Đặc biệt, không suy luận rằng mọi toán tử trong DSL đều được backend hỗ trợ giống nhau.

### Kiểm tra giá trị null

Filter DSL có thể biểu diễn điều kiện:

~~~text
source is null
source is not null
~~~

Tuy nhiên, IS NULL và IS NOT NULL chưa được triển khai trong tất cả vector store. Ngoài ra, giá trị null tường minh và metadata không có key có thể được backend xử lý khác nhau. Nếu nghiệp vụ phụ thuộc vào trường hợp này, hãy kiểm thử trực tiếp trên backend thật hoặc thiết kế metadata với giá trị trạng thái tường minh.

## 4. Dùng FilterExpressionBuilder để tạo Filter.Expression

FilterExpressionBuilder cung cấp API fluent để tạo biểu thức Java. Ví dụ điều kiện đơn giản:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression =
        b.eq("country", "VN").build();
~~~

Ví dụ kết hợp nhiều điều kiện:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.and(
        b.eq("tenantId", "tenant-42"),
        b.and(
                b.eq("status", "published"),
                b.gte("year", 2024)
        )
).build();
~~~

Trong builder, and(...) và or(...) nhận hai biểu thức. Khi cần kết hợp ba điều kiện trở lên, có thể lồng biểu thức như ví dụ trên hoặc dùng group(...) để kiểm soát nhóm.

Các phương thức thường dùng:

| Phương thức | Ý nghĩa |
|---|---|
| eq(key, value) | Bằng |
| ne(key, value) | Khác |
| gt(key, value) | Lớn hơn |
| gte(key, value) | Lớn hơn hoặc bằng |
| lt(key, value) | Nhỏ hơn |
| lte(key, value) | Nhỏ hơn hoặc bằng |
| and(left, right) | Cả hai biểu thức đúng |
| or(left, right) | Một trong hai biểu thức đúng |
| in(key, values...) | Giá trị thuộc danh sách |
| nin(key, values...) | Giá trị không thuộc danh sách |
| not(expression) | Phủ định biểu thức |
| isNull(key) | Metadata key có giá trị null theo semantics của backend |
| isNotNull(key) | Metadata key không null theo semantics của backend |
| group(expression) | Nhóm biểu thức |

FilterExpressionBuilder.Op là biểu diễn trung gian. Gọi build() để nhận Filter.Expression có thể truyền vào SearchRequest.

## 5. Truyền filter vào SearchRequest

SearchRequest gom các tham số của một lần truy xuất: query, topK, similarityThreshold và filterExpression.

Ví dụ dùng chuỗi:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(5)
                .similarityThreshold(0.70)
                .filterExpression(
                        "status == 'published' && language == 'vi'")
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Ví dụ dùng Filter.Expression:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public List<Document> searchForTenant(
        VectorStore vectorStore,
        String query,
        String authenticatedTenantId) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();

    Filter.Expression filter = b.and(
            b.eq("tenantId", authenticatedTenantId),
            b.eq("status", "published")
    ).build();

    SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .filterExpression(filter)
            .build();

    return vectorStore.similaritySearch(request);
}
~~~

Trong ví dụ thứ hai, authenticatedTenantId phải đến từ security context hoặc dịch vụ xác thực phía server. Không lấy tenantId tùy ý từ request body rồi dùng nó để xác định phạm vi dữ liệu.

Trong Spring AI 2.1.0, SearchRequest.Builder có overload filterExpression(String) và filterExpression(Filter.Expression). Nếu dùng phiên bản cũ hơn, cần đối chiếu API của đúng phiên bản Spring AI trong dự án.

## 6. Kết hợp metadata filter với topK và similarityThreshold

Ba thành phần này có vai trò khác nhau:

| Thành phần | Vai trò |
|---|---|
| filterExpression | Giới hạn tài liệu theo điều kiện metadata |
| topK | Giới hạn số kết quả tối đa được yêu cầu |
| similarityThreshold | Loại các kết quả có điểm tương đồng thấp hơn ngưỡng |

Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("Cách bảo vệ API key trong môi trường production")
        .topK(8)
        .similarityThreshold(0.72)
        .filterExpression(
                "tenantId == 'tenant-42' && status == 'published'")
        .build();
~~~

Filter không làm tăng điểm tương đồng của tài liệu. Nó xác định nhóm tài liệu được phép tham gia truy xuất theo metadata. topK giới hạn số lượng kết quả và similarityThreshold lọc theo điểm tương đồng.

Cách backend áp dụng metadata filter — trước khi tìm kiếm vector, trong truy vấn native hay ở bước xử lý sau — phụ thuộc adapter. Điều này có thể ảnh hưởng đến hiệu năng và số lượng kết quả cuối cùng. Hãy kiểm tra tài liệu backend và đo trên dữ liệu thực tế.

## 7. Chọn giữa chuỗi và Filter.Expression

Dùng filter string khi điều kiện ổn định, dễ đọc và không cần ghép giá trị động:

~~~java
SearchRequest request = SearchRequest.builder()
        .query(query)
        .filterExpression("status == 'published' && language == 'vi'")
        .build();
~~~

Dùng FilterExpressionBuilder khi điều kiện phụ thuộc vào dữ liệu runtime:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();
List<String> allowedCategories = List.of("security", "operations");

Filter.Expression filter = b.and(
        b.eq("tenantId", authenticatedTenantId),
        b.in("category", allowedCategories.toArray())
).build();
~~~

Trong ví dụ, toArray() cung cấp các phần tử dưới dạng Object[] cho overload varargs của builder. FilterExpressionBuilder giúp tránh nối chuỗi thủ công và giữ giá trị dưới dạng object Java. Đây là lựa chọn phù hợp khi giá trị đến từ người dùng hoặc security context.

Không viết:

~~~java
String filter = "tenantId == '" + tenantIdFromRequest + "'";
~~~

Việc ghép chuỗi từ dữ liệu không đáng tin cậy có thể làm thay đổi cú pháp hoặc phạm vi điều kiện. Nếu cần nhận lựa chọn từ người dùng, hãy kiểm tra quyền và giá trị hợp lệ rồi đưa chúng vào builder.

## 8. FilterExpressionTextParser

Spring AI cung cấp FilterExpressionTextParser để chuyển biểu thức chuỗi thành Filter.Expression. Ví dụ:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionTextParser;

FilterExpressionTextParser parser = new FilterExpressionTextParser();

Filter.Expression expression = parser.parse(
        "country == 'VN' && isActive == true && year >= 2020");
~~~

Trong SearchRequest.Builder, overload filterExpression(String) thực hiện bước phân tích này bên trong. Dùng parser trực tiếp khi ứng dụng cần phân tích biểu thức trước khi truyền vào một thành phần khác, kiểm tra cú pháp hoặc chuẩn hóa luồng cấu hình.

Nếu biểu thức không hợp lệ, parser có thể ném lỗi phân tích cú pháp. Nên kiểm tra biểu thức cấu hình lúc khởi động hoặc trả lỗi đầu vào rõ ràng thay vì để lỗi xuất hiện giữa một request truy xuất.

## 9. Khác biệt giữa các vector store

Filter.Expression là biểu diễn chung của Spring AI. Adapter chuyển nó sang ngôn ngữ filter hoặc cấu trúc truy vấn riêng của backend.

| Khía cạnh | Cần kiểm tra |
|---|---|
| Toán tử | Backend hỗ trợ EQ, NE, so sánh số, IN, NOT IN, AND, OR đến đâu |
| Kiểu metadata | String, number, decimal, boolean và list được ánh xạ thế nào |
| Null | IS NULL và IS NOT NULL có được hỗ trợ không |
| Nested metadata | Backend có lọc được field lồng nhau hay chỉ field cấp cao nhất |
| Thực thi | Filter được đẩy xuống server hay xử lý ở tầng adapter/client |
| Hiệu năng | Có index cho các trường metadata thường lọc không |
| Giới hạn | Độ dài biểu thức, số điều kiện, kích thước danh sách IN |

Một biểu thức parse thành công không đồng nghĩa backend chắc chắn thực thi được mọi toán tử trong biểu thức đó. Khi chuyển từ pgvector sang Redis, Qdrant hoặc một vector store khác, cần kiểm tra lại capability và test cùng một bộ điều kiện.

Nếu một filter bắt buộc cho bảo mật nhưng backend không hỗ trợ, ứng dụng cần từ chối truy vấn hoặc dùng cơ chế phân vùng/quyền truy cập khác đã được kiểm chứng. Không âm thầm bỏ điều kiện lọc.

## 10. Bảo mật và phân vùng dữ liệu bằng metadata

Trong một index dùng chung cho nhiều tenant, mỗi Document cần có metadata nhận diện tenant ngay từ lúc ghi. Truy vấn cần áp dụng điều kiện tenant lấy từ danh tính đã xác thực.

Ví dụ metadata khi nạp:

~~~java
Document document = new Document(
        content,
        Map.of(
                "tenantId", authenticatedTenantId,
                "documentId", documentId,
                "status", "published"
        )
);
~~~

Ví dụ filter khi tìm kiếm:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression tenantScope = b.and(
        b.eq("tenantId", authenticatedTenantId),
        b.eq("status", "published")
).build();
~~~

Một số nguyên tắc:

- Gắn tenantId từ backend, không lấy từ text hoặc metadata do người tải file tự khai báo.
- Áp dụng tenant filter cho mọi đường truy xuất có thể đọc index dùng chung.
- Không cho client tự gửi một filter expression tùy ý nếu không có bước kiểm tra quyền.
- Không dùng filter metadata thay cho xác thực và phân quyền ở tầng ứng dụng.
- Kiểm thử trường hợp hai tenant có documentId hoặc tên tài liệu giống nhau.
- Nếu backend không hỗ trợ filter đúng yêu cầu, tách collection/index theo tenant hoặc dùng cơ chế cô lập khác.

Filter giúp giới hạn tập dữ liệu được tìm kiếm, nhưng ứng dụng vẫn chịu trách nhiệm xác định người dùng được phép truy cập tài liệu nào.

## 11. Kiểm thử biểu thức lọc

Nên kiểm thử metadata filter với một bộ dữ liệu nhỏ có giá trị đa dạng:

| Document | tenantId | status | year | isActive |
|---|---|---|---:|---|
| A | tenant-42 | published | 2025 | true |
| B | tenant-42 | draft | 2025 | true |
| C | tenant-99 | published | 2025 | true |
| D | tenant-42 | published | 2021 | false |

Với filter:

~~~text
tenantId == 'tenant-42'
&& status == 'published'
&& year >= 2024
&& isActive == true
~~~

Chỉ Document A thỏa tất cả điều kiện.

Bộ kiểm thử nên có:

1. Kiểm tra từng toán tử bằng, khác và so sánh số.
2. Kiểm tra AND, OR, NOT và ngoặc nhóm.
3. Kiểm tra IN và NOT IN với danh sách có một hoặc nhiều giá trị.
4. Kiểm tra string, number, decimal và boolean.
5. Kiểm tra key không tồn tại và giá trị null theo khả năng backend.
6. Kiểm tra cùng một filter qua SearchRequest với cả chuỗi và Filter.Expression.
7. Kiểm tra tenant isolation và các trường hợp metadata thiếu.
8. Đo latency khi filter trên tập dữ liệu có quy mô gần môi trường vận hành.

Đối với các filter quan trọng, hãy kiểm tra kết quả bằng truy vấn native hoặc API quản trị của backend trong môi trường kiểm thử. Không chỉ dựa vào một lần similarity search vì topK và similarityThreshold cũng ảnh hưởng số kết quả quan sát được.

## 12. Lỗi thường gặp

**Sai kiểu dữ liệu.** Metadata year được lưu là chuỗi nhưng filter so sánh với số. Chuẩn hóa schema metadata và dùng một kiểu thống nhất.

**Quên dấu nháy của chuỗi.** Giá trị text trong filter string cần được đặt trong dấu nháy đơn. Với giá trị runtime, dùng FilterExpressionBuilder để tránh lỗi tạo biểu thức.

**Dùng OR làm nới rộng phạm vi ngoài ý muốn.** Điều kiện tenant phải được kết hợp bằng AND với nhóm điều kiện nghiệp vụ. Hãy dùng ngoặc để thể hiện chính xác nhóm OR.

**Cho rằng mọi backend hỗ trợ toàn bộ toán tử.** Null check hoặc một số toán tử có thể chưa được adapter hỗ trợ. Kiểm tra capability và chạy integration test trên backend thật.

**Nối trực tiếp dữ liệu người dùng vào filter string.** Việc này có thể gây lỗi cú pháp hoặc làm thay đổi điều kiện. Kiểm tra quyền và dùng builder với giá trị đã xác thực.

**Quên filter trên một đường truy xuất.** Một service có thể áp dụng tenant filter nhưng một service khác lại tìm kiếm trực tiếp trên VectorStore mà không có điều kiện. Tập trung logic tạo SearchRequest vào một thành phần dùng chung và kiểm thử mọi đường gọi.

**Nhầm metadata filter với tìm kiếm từ khóa.** Filter chỉ kiểm tra metadata key-value. Muốn tìm từ trong nội dung cần dùng full-text search hoặc cơ chế hybrid search phù hợp.

**Không đánh giá hiệu năng.** Filter trên trường metadata không có index hoặc bị xử lý ở client có thể làm truy vấn chậm khi dữ liệu tăng. Theo dõi query plan, latency và khả năng index của backend.

## 13. Checklist trước khi triển khai

- [ ] Metadata schema được định nghĩa và kiểu dữ liệu nhất quán.
- [ ] Đã xác định trường nào dùng để filter và trường nào chỉ phục vụ hiển thị.
- [ ] Biểu thức string có cú pháp rõ ràng và được kiểm tra trước khi dùng.
- [ ] Filter.Expression được tạo bằng FilterExpressionBuilder khi có giá trị runtime.
- [ ] Điều kiện AND/OR được nhóm bằng ngoặc hoặc biểu thức lồng nhau.
- [ ] Đã xác minh các toán tử được backend hỗ trợ.
- [ ] Đã kiểm tra semantics của null và key không tồn tại.
- [ ] Tenant scope lấy từ danh tính đã xác thực.
- [ ] Tất cả đường truy xuất đều áp dụng filter bắt buộc.
- [ ] Có integration test cho metadata filter và tenant isolation.
- [ ] Đã đo hiệu năng với dữ liệu gần production.

Cú pháp filter dạng chuỗi phù hợp với các điều kiện khai báo dễ đọc; Filter.Expression phù hợp khi cần tạo điều kiện động bằng Java. Dù dùng cách nào, ứng dụng cần duy trì schema metadata nhất quán, xác minh capability của backend và kiểm thử phạm vi truy xuất. Đây là nền tảng để Spring AI kết hợp tìm kiếm vector với các quy tắc dữ liệu của ứng dụng.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Vector Databases và Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [SearchRequest.Builder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)
