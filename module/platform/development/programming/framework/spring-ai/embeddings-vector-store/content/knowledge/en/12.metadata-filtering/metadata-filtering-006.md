# Chuyển bộ lọc chung sang cú pháp gốc và nhận diện giới hạn tích hợp

Spring AI cung cấp một cách mô tả metadata filter tương đối độc lập với nhà cung cấp. Ứng dụng có thể tạo điều kiện bằng Filter.Expression hoặc viết biểu thức dạng chuỗi rồi truyền vào SearchRequest. Khi truy vấn chạy, VectorStore implementation chuyển biểu thức chung sang dạng mà backend hiểu, chẳng hạn SQL/JSON path của PostgreSQL, filter object của Qdrant hoặc filter map của Pinecone.

Lớp trừu tượng này giúp mã nghiệp vụ ít phụ thuộc vào một vector database. Tuy nhiên, không phải mọi toán tử và kiểu dữ liệu đều được mọi backend hỗ trợ giống nhau. Một biểu thức parse thành công chưa chắc được dịch chính xác hoặc có thể thực thi trên mọi integration. Khi cần chức năng đặc thù, ứng dụng có thể dùng native client, nhưng phải chấp nhận ranh giới phụ thuộc backend và kiểm soát an toàn truy vấn.

Sau bài học, bạn có thể:

- Mô tả đường đi từ Filter.Expression đến filter native của VectorStore.
- Viết bộ lọc bằng FilterExpressionBuilder hoặc text DSL của Spring AI.
- Đối chiếu một điều kiện chung với cú pháp native của PGvector, Qdrant và Pinecone.
- Nhận diện giới hạn về toán tử, kiểu dữ liệu, null, nested metadata và index.
- Chọn thời điểm dùng portable filter và thời điểm cần native client.
- Thiết kế adapter, kiểm thử tương thích và bảo vệ filter phân quyền tenant.

## 1. Vì sao cần chuyển bộ lọc chung sang cú pháp gốc?

Metadata của Document có thể chứa tenant, loại tài liệu, trạng thái, ngày cập nhật hoặc nhóm quyền. Khi tìm kiếm, ứng dụng thường cần kết hợp hai điều kiện:

1. Tìm các vector gần query vector theo metric.
2. Chỉ xét những Document có metadata thỏa điều kiện nghiệp vụ.

Ví dụ, một ứng dụng quản lý tri thức muốn tìm các chính sách được phát hành từ năm 2024 trong tenant hiện tại. Điều kiện logic có thể viết:

    tenant_id == 'tenant-42'
    AND document_type == 'policy'
    AND status == 'published'
    AND year >= 2024

Spring AI biểu diễn điều kiện này bằng Filter.Expression. VectorStore implementation nhận biểu thức và dịch nó thành dạng phù hợp với backend:

~~~mermaid
flowchart TD
    A[Điều kiện nghiệp vụ] --> B[FilterExpressionBuilder hoặc text DSL]
    B --> C[Filter.Expression]
    C --> D[VectorStore implementation]
    D --> E[Native filter translator]
    E --> F[PostgreSQL JSON path / SQL]
    E --> G[Qdrant filter object]
    E --> H[Pinecone filter map]
    F --> I[Similarity search có metadata filter]
    G --> I
    H --> I
~~~

Ứng dụng giữ một biểu thức logic ở tầng Spring AI. Phần chuyển đổi phụ thuộc vào integration cụ thể. Đây là lợi ích chính của portable filter: phần lớn logic nghiệp vụ không phải tự tạo SQL hoặc JSON riêng cho từng backend.

## 2. Hai cách tạo filter trong Spring AI

Spring AI hỗ trợ biểu thức dạng chuỗi và API builder có kiểu. Cả hai đều tạo ra cấu trúc Filter.Expression trước khi VectorStore thực thi truy vấn.

### 2.1. Text DSL

Text DSL có cú pháp gần với điều kiện SQL:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Quy trình phê duyệt quyền truy cập")
    .topK(10)
    .filterExpression(
        "tenant_id == 'tenant-42' && document_type == 'policy' && year >= 2024"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Khi truyền chuỗi, SearchRequest sử dụng FilterExpressionTextParser để phân tích biểu thức. Đây là DSL riêng của Spring AI, không phải SQL đầy đủ và cũng không phải JSON filter của một backend.

Ví dụ toán tử thường gặp:

| Nhóm | Toán tử DSL | Ví dụ |
|---|---|---|
| So sánh | ==, != | status == 'published' |
| So sánh số | >, >=, <, <= | year >= 2024 |
| Kết hợp | &&, AND, ||, OR | active == true && year > 2023 |
| Tập giá trị | in, nin | category in ['security', 'platform'] |
| Phủ định | not | not (status == 'draft') |
| Null | is null, is not null | expires_at is null |

Danh sách toán tử thực thi được còn phụ thuộc translator và backend. Tài liệu Spring AI ghi nhận IS NULL và IS NOT NULL chưa được triển khai trên tất cả VectorStore. Không suy luận rằng một toán tử có trong parser là mọi integration đều hỗ trợ.

### 2.2. FilterExpressionBuilder

Builder giúp tạo biểu thức bằng Java, giảm việc ghép chuỗi và xử lý dấu nháy:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.eq("tenant_id", tenantId),
    b.eq("document_type", "policy"),
    b.eq("status", "published"),
    b.gte("year", 2024)
).build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(filter)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Các phương thức phổ biến gồm eq, ne, gt, gte, lt, lte, in, nin, and, or, not, isNull và isNotNull. Tên phương thức cụ thể cần đối chiếu Javadoc của phiên bản Spring AI trong dự án.

Builder đặc biệt hữu ích khi giá trị đến từ biến ứng dụng. Dù vậy, tên field vẫn cần được kiểm soát bằng allowlist; không nên để người dùng tự chọn một metadata key tùy ý.

### 2.3. So sánh hai cách

| Tiêu chí | Text DSL | FilterExpressionBuilder |
|---|---|---|
| Dễ đọc trong cấu hình | Tốt | Cần code Java |
| Giá trị động | Cần xử lý quoting cẩn thận | Truyền giá trị qua phương thức builder |
| Kiểm tra cấu trúc | Được parser kiểm tra lúc chạy | Cấu trúc được tạo từ các method |
| Tái sử dụng | Có thể lưu biểu thức cấu hình | Có thể đóng gói thành hàm/factory |
| Phụ thuộc backend | Translator của VectorStore | Translator của VectorStore |

Hai cách không loại bỏ giới hạn của backend. Builder giúp tạo biểu thức rõ ràng hơn, nhưng không tự bổ sung operator mà integration chưa hỗ trợ.

## 3. Từ Filter.Expression đến native filter

Filter.Expression là cây biểu thức logic, không phải chuỗi SQL hay object JSON của database. VectorStore implementation duyệt cây biểu thức và chuyển từng thành phần sang cú pháp riêng.

Ví dụ điều kiện:

    tenant_id == 'tenant-42' AND year >= 2024

Có thể được diễn giải theo các backend:

| Tầng | Cách biểu diễn |
|---|---|
| Nghiệp vụ | Tài liệu thuộc tenant-42 và năm từ 2024 |
| Spring AI DSL | tenant_id == 'tenant-42' && year >= 2024 |
| PostgreSQL | Điều kiện trên metadata JSON/JSONB hoặc JSON path |
| Qdrant | Filter có must chứa match và range condition |
| Pinecone | Filter map có $and, $eq và $gte |

Translator chịu trách nhiệm chuyển kiểu giá trị, kết hợp AND/OR và tên field. Nếu một biểu thức không thể biểu diễn bằng native API, integration có thể từ chối, không áp dụng một phần hoặc có hành vi riêng được tài liệu hóa. Không nên giả định mọi translator có cùng cách xử lý lỗi.

## 4. Ví dụ chuyển đổi với PostgreSQL và PGvector

PGvector lưu embedding trong cột vector; metadata thường nằm trong cột JSON hoặc JSONB. Spring AI PgVectorStore chuyển portable filter expression sang PostgreSQL JSON path expressions để lọc metadata.

Ví dụ dùng Spring AI:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.eq("tenant_id", "tenant-42"),
    b.eq("document_type", "policy"),
    b.gte("year", 2024)
).build();

SearchRequest request = SearchRequest.builder()
    .query("Chính sách quản lý quyền truy cập")
    .topK(8)
    .filterExpression(filter)
    .build();

List<Document> results = pgVectorStore.similaritySearch(request);
~~~

Ở tầng PostgreSQL, điều kiện tương đương về mặt ý nghĩa có thể được viết bằng toán tử JSON:

~~~sql
SELECT id, content, metadata
FROM vector_store
WHERE metadata ->> 'tenant_id' = :tenant_id
  AND metadata ->> 'document_type' = :document_type
  AND (metadata ->> 'year')::integer >= :minimum_year;
~~~

Đây là SQL minh họa cho cách truy cập metadata, không phải câu SQL chính xác mà Spring AI luôn sinh ra. Cú pháp named parameter phụ thuộc công cụ truy cập JDBC được dùng. Khi tự viết SQL, bind giá trị qua PreparedStatement hoặc NamedParameterJdbcTemplate; không nối trực tiếp dữ liệu người dùng vào chuỗi SQL.

### Giới hạn cần lưu ý

- Metadata field phải tồn tại với kiểu dữ liệu phù hợp. Nếu year lúc là chuỗi số, lúc là object hoặc null, phép ép kiểu có thể lỗi.
- Truy vấn JSON path và toán tử JSON phụ thuộc kiểu cột, PostgreSQL version và index.
- Filter portable của Spring AI không đồng nghĩa mọi toán tử PostgreSQL đều dùng được.
- Nếu cần truy vấn JSON path phức tạp, full-text search hoặc kết hợp bảng quan hệ, có thể cần SQL riêng qua JdbcTemplate.
- Filter SQL tự viết phải giữ cùng điều kiện phân quyền và cùng quy tắc với đường VectorStore.

Một số field được lọc thường xuyên nên được đánh giá index riêng. GIN index hoặc expression index có thể phù hợp với các mẫu truy vấn JSON cụ thể, nhưng cần benchmark với dữ liệu và query plan thực tế.

## 5. Ví dụ chuyển đổi với Qdrant

Qdrant lưu metadata dưới dạng payload gắn với point. Native filter của Qdrant dùng các nhóm điều kiện như must, should, must_not; điều kiện scalar có thể dùng match hoặc range.

Điều kiện Spring AI:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.eq("tenant_id", "tenant-42"),
    b.gte("year", 2024),
    b.in("status", "published", "approved")
).build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(filter)
    .build();

List<Document> results = qdrantVectorStore.similaritySearch(request);
~~~

Native Qdrant filter có thể biểu diễn cùng ý nghĩa:

~~~json
{
  "must": [
    {
      "key": "tenant_id",
      "match": {
        "value": "tenant-42"
      }
    },
    {
      "key": "year",
      "range": {
        "gte": 2024
      }
    },
    {
      "key": "status",
      "match": {
        "any": ["published", "approved"]
      }
    }
  ]
}
~~~

Đây là cấu trúc native Qdrant để minh họa; không truyền JSON này vào SearchRequest.filterExpression(String). Portable filter của Spring AI được QdrantVectorStore chuyển đổi sang filter riêng của Qdrant.

### Giới hạn cần lưu ý

- Qdrant có các kiểu payload và điều kiện riêng; một biểu thức portable có thể chỉ ánh xạ được một phần chức năng native.
- Với field được lọc thường xuyên, nên xem xét payload index để giảm chi phí lọc.
- Nested payload, array, null và điều kiện đặc thù cần kiểm tra theo Qdrant version và translator của Spring AI.
- Nếu cần tính năng Qdrant chưa được bộc lộ qua VectorStore, có thể lấy QdrantClient từ native client của implementation.

## 6. Ví dụ chuyển đổi với Pinecone

Pinecone metadata filter dùng một object dạng JSON với các toán tử như $eq, $ne, $gt, $gte, $lt, $lte, $in, $nin, $and và $or, tùy quy tắc API hiện hành.

Điều kiện Spring AI:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.in("author", "john", "jill"),
    b.eq("article_type", "blog"),
    b.gte("year", 2022)
).build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(filter)
    .build();

List<Document> results = pineconeVectorStore.similaritySearch(request);
~~~

Native Pinecone filter tương đương có dạng:

~~~json
{
  "$and": [
    {
      "author": {
        "$in": ["john", "jill"]
      }
    },
    {
      "article_type": {
        "$eq": "blog"
      }
    },
    {
      "year": {
        "$gte": 2022
      }
    }
  ]
}
~~~

Spring AI PineconeVectorStore chuyển portable filter expression thành filter tương ứng của Pinecone. Nếu dùng Pinecone native client trực tiếp, ứng dụng phải tự tạo đúng cấu trúc theo SDK/API và index/namespace đang truy vấn.

### Giới hạn cần lưu ý

- Metadata phải tuân thủ kiểu dữ liệu và giới hạn được Pinecone công bố cho index/plan hiện hành.
- Native filter hỗ trợ các toán tử và kiểu nhất định; không giả định có thể truy vấn tùy ý mọi object lồng nhau.
- Namespace và metadata filter là hai cách phân vùng khác nhau. Chọn namespace khi muốn tách phạm vi lưu trữ; dùng filter cho thuộc tính của record trong phạm vi index/namespace.
- Filter trên field có cardinality hoặc phân bố đặc biệt có thể ảnh hưởng hiệu năng và số kết quả; cần benchmark với dữ liệu thực tế.

## 7. So sánh cách chuyển đổi giữa các backend

| Nhu cầu | PGvector | Qdrant | Pinecone |
|---|---|---|---|
| Bằng scalar | SQL/JSON path trên metadata | match condition | $eq |
| So sánh số | JSON path hoặc biểu thức SQL | range | $gt/$gte/$lt/$lte |
| AND | SQL AND hoặc JSON path | must | $and |
| OR | SQL OR hoặc JSON path | should với semantics phù hợp | $or |
| Danh sách giá trị | IN hoặc JSON path | match any/has id tùy kiểu | $in |
| Field null/vắng mặt | JSON null/missing và SQL semantics | is_null/is_empty hoặc điều kiện riêng | phụ thuộc operator và metadata schema |
| Native extension | SQL, JSONB, join và index PostgreSQL | payload filter, nested condition và QdrantClient | native filter map và Pinecone client |

Bảng chỉ là định hướng khái niệm. Ví dụ OR trong Qdrant có thể có thêm điều kiện minimum_should hoặc kết hợp must/should; không nên chuyển máy móc mọi OR sang should mà không kiểm tra semantics của API. Tương tự, null và field không tồn tại có thể được xử lý khác nhau giữa các backend.

## 8. Những giới hạn của portable filter

Portable filter giúp giữ logic chung nhưng phải giới hạn vào phần giao nhau của các integration.

### 8.1. Toán tử không đồng nhất

Các toán tử so sánh cơ bản và AND/OR thường được hỗ trợ rộng hơn. Những toán tử như IS NULL, IS NOT NULL, NIN, NOT hoặc biểu thức phủ định phức tạp có thể không được hỗ trợ trên mọi store.

Trước khi dùng một operator:

1. Kiểm tra parser của phiên bản Spring AI.
2. Kiểm tra translator của VectorStore đang dùng.
3. Kiểm tra backend native API có biểu diễn được điều kiện đó không.
4. Viết integration test trên đúng server/SDK version.

Nếu parser chấp nhận nhưng backend không hỗ trợ, lỗi có thể chỉ xuất hiện lúc chạy truy vấn.

### 8.2. Kiểu dữ liệu và so sánh

Một field có thể được lưu thành chuỗi ở backend này nhưng là số ở backend khác. Điều kiện year >= 2024 có ý nghĩa số học khi year là numeric. Nếu year được lưu thành chuỗi, thứ tự từ điển có thể khác thứ tự số.

Ví dụ, so sánh chuỗi "100" và "20" không tương đương so sánh số 100 và 20. Vì vậy:

- Dùng một kiểu dữ liệu nhất quán cho mỗi metadata key.
- Không trộn null, chuỗi rỗng và field vắng mặt.
- Chuẩn hóa thời gian về một quy ước, ví dụ UTC ISO-8601 hoặc epoch.
- Kiểm tra backend có ép kiểu ngầm hay không; không dựa vào coercion không được bảo đảm.

### 8.3. Null và field không tồn tại

Null, missing và empty không phải cùng một trạng thái. Một backend có thể không lưu field null; backend khác có thể giữ null trong JSON. Một native filter có thể phân biệt is_empty với is_null, trong khi portable DSL không thể diễn đạt đầy đủ khác biệt đó.

Nếu nghiệp vụ cần phân biệt, nên dùng một field trạng thái rõ ràng như has_expiration hoặc expiration_state thay vì dựa vào semantics null khác nhau giữa các backend.

### 8.4. Nested object và array

Portable filter không nhất thiết hỗ trợ truy cập đường dẫn lồng nhau như source.owner.department hoặc điều kiện phức tạp trên từng phần tử array. Một backend có thể hỗ trợ JSON path hoặc nested payload, nhưng integration chung có thể không cung cấp cách biểu diễn tương ứng.

Nếu một field cần filter thường xuyên, cân nhắc làm phẳng metadata thành scalar field như owner_department. Cách này thường dễ di chuyển và index hơn.

### 8.5. Index và hiệu năng

Một filter hợp lệ về cú pháp chưa chắc hiệu quả. Filter trên field không được index có thể cần quét nhiều metadata record hoặc làm tăng thời gian ANN search. Cách backend kết hợp metadata filter với nearest-neighbor search cũng khác nhau:

- Pre-filter giới hạn tập record trước hoặc trong khi tìm nearest neighbors.
- Post-filter lấy ứng viên vector trước rồi mới loại record không đạt điều kiện.
- Một số backend có chiến lược iterative scan hoặc mở rộng candidate set.

Pre-filter và post-filter có thể cho số kết quả và recall khác nhau khi filter chọn lọc mạnh. Cần kiểm tra query plan, index metadata và số ứng viên thực tế.

## 9. Khi nào nên dùng native filter?

Ưu tiên portable filter khi điều kiện nằm trong tập operator chung, ứng dụng có thể đổi backend hoặc muốn giữ logic nghiệp vụ độc lập với database.

Dùng native filter khi có yêu cầu cụ thể mà abstraction chung chưa biểu diễn được, ví dụ:

- Nested payload hoặc JSON path phức tạp.
- Full-text hoặc hybrid condition đặc thù backend.
- Geo filter, array operator hoặc điều kiện chuyên biệt.
- Tối ưu truy vấn bằng index hint hoặc tham số native.
- Tận dụng tính năng mới của backend trước khi Spring AI integration hỗ trợ.

Spring AI VectorStore có phương thức getNativeClient() tùy implementation. Phương thức này có thể trả về client gốc để thực hiện thao tác riêng. Không phải mọi store đều cung cấp cùng native client hoặc cùng khả năng.

### Đánh đổi khi dùng native filter

| Lợi ích | Chi phí |
|---|---|
| Dùng được đầy đủ tính năng backend | Mã phụ thuộc backend và SDK |
| Tối ưu chính xác theo query engine | Cần bảo trì theo phiên bản server/client |
| Diễn đạt điều kiện phức tạp | Khó chuyển sang backend khác |
| Truy cập API chưa có trong VectorStore | Có thể phải tự xử lý mapping kết quả, lỗi và quan sát |

Không nên để cú pháp native rải rác trong nhiều service. Hãy đặt nó sau một interface hoặc adapter có tên rõ ràng, ví dụ TenantDocumentFilterRepository hoặc NativeMetadataQueryAdapter.

## 10. Thiết kế adapter cho portable và native filter

Ứng dụng có thể định nghĩa một mô hình điều kiện nghiệp vụ độc lập với Spring AI, sau đó có adapter chuyển thành Filter.Expression hoặc native request tùy backend.

Ví dụ một factory tạo filter portable:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class PolicyFilterFactory {

    private PolicyFilterFactory() {
    }

    public static Filter.Expression publishedPolicies(
            String tenantId,
            int minimumYear) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        return b.and(
            b.eq("tenant_id", tenantId),
            b.eq("document_type", "policy"),
            b.eq("status", "published"),
            b.gte("year", minimumYear)
        ).build();
    }
}
~~~

Service tìm kiếm sử dụng filter:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(
        PolicyFilterFactory.publishedPolicies(authenticatedTenantId, 2024)
    )
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

authenticatedTenantId phải lấy từ security context đã xác thực, không nhận từ tham số tùy ý của client. Factory tập trung quy tắc filter để mọi đường truy vấn dùng cùng điều kiện.

Nếu một use case cần native filter, tạo implementation riêng của interface ứng dụng. Không nên âm thầm chuyển sang native query khi portable filter không hỗ trợ vì hành vi có thể khác giữa môi trường. Hãy fail rõ ràng hoặc định tuyến tới adapter đã được kiểm thử.

## 11. Bảo mật khi tạo filter

Metadata filter có thể quyết định người dùng được phép nhìn thấy tài liệu nào. Với hệ thống nhiều tenant, lỗi filter có thể làm lộ dữ liệu giữa các khách hàng.

Các nguyên tắc cần giữ:

- Tenant ID và quyền truy cập lấy từ principal đã xác thực ở server.
- Mọi Document phải được gắn tenant/access metadata khi ingestion.
- Mọi đường similarity search và delete đều áp dụng scope phù hợp.
- Không nối chuỗi filter từ dữ liệu người dùng không tin cậy.
- Với native SQL, dùng bind parameter; với native JSON filter, tạo object bằng SDK thay vì nối JSON thủ công.
- Metadata key động phải nằm trong allowlist.
- Khi filter không thể chuyển đổi hoặc backend báo lỗi, xử lý theo hướng fail closed.

Không dùng metadata filter làm lớp bảo vệ duy nhất nếu có endpoint khác truy cập trực tiếp VectorStore hoặc native client. Kiểm thử cách ly tenant bằng dữ liệu của ít nhất hai tenant và xác minh cả search lẫn delete.

## 12. Kiểm thử tính tương thích giữa portable và native filter

Một bộ test tốt nên chạy trên đúng phiên bản backend và Spring AI integration mà ứng dụng triển khai. Không chỉ kiểm tra parser tạo được biểu thức.

### Bộ dữ liệu kiểm thử

Tạo các Document có metadata:

| ID | tenant_id | year | status | document_type |
|---|---|---:|---|---|
| doc-1 | tenant-a | 2024 | published | policy |
| doc-2 | tenant-a | 2022 | published | policy |
| doc-3 | tenant-a | 2025 | draft | policy |
| doc-4 | tenant-b | 2025 | published | policy |
| doc-5 | tenant-a | 2025 | published | guide |

Với filter tenant-a, policy, published và year từ 2024, kết quả kỳ vọng chỉ chứa doc-1. Chạy cùng tập dữ liệu trên các backend cần hỗ trợ và so sánh ID trả về.

### Ma trận test

- EQ và NE với string, number và boolean.
- GT/GTE/LT/LTE với số và thời gian.
- AND, OR, NOT và IN/NIN.
- Null, missing và empty.
- Field không tồn tại hoặc sai kiểu.
- Giá trị có dấu nháy, ký tự Unicode và chuỗi dài.
- Nested object và array nếu ứng dụng sử dụng.
- Tenant filter trên search và delete.
- Filter chọn lọc mạnh kết hợp ANN.

Nếu một operator không được backend hỗ trợ, test phải thể hiện rõ integration từ chối hoặc ứng dụng không cho phép dùng operator đó. Không chấp nhận tình trạng filter bị bỏ qua nhưng truy vấn vẫn trả kết quả như thể đã lọc.

### Kiểm tra hiệu năng

Đo latency với và không có metadata filter, so sánh field có index và chưa có index, đồng thời kiểm tra pre-filter/post-filter nếu backend cung cấp lựa chọn. Theo dõi số ứng viên và số kết quả cuối cùng để biết filter ảnh hưởng đến recall ra sao.

## 13. Quy trình chuyển backend

Khi chuyển từ PGvector sang Qdrant hoặc Pinecone:

1. Liệt kê tất cả filter expression đang được sử dụng.
2. Phân loại biểu thức theo operator, kiểu metadata và độ sâu field.
3. Xác định phần thuộc portable subset và phần đang dùng native API.
4. Đối chiếu semantics null, array, nested object và kiểu số ở backend đích.
5. Tạo schema và index cho field được filter thường xuyên.
6. Viết adapter native cho các điều kiện không portable.
7. Chạy cùng bộ test dữ liệu trên backend cũ và mới.
8. So sánh ID kết quả, quyền tenant, latency và chi phí.
9. Chuyển traffic có kiểm soát và giữ khả năng quay lui.

Không chỉ chuyển cú pháp. Hai backend có thể hiểu cùng một điều kiện theo cách khác nhau, nhất là khi field bị thiếu, giá trị null hoặc array có nhiều phần tử. Cần xác minh kết quả thực tế theo nghiệp vụ.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Cho rằng text DSL là SQL | Dùng cú pháp SQL không được parser hỗ trợ | Dùng đúng grammar Filter DSL |
| Cho rằng mọi backend hỗ trợ mọi operator | Lỗi runtime hoặc filter bị giới hạn | Kiểm tra translator và integration test |
| Truyền native JSON vào filterExpression | Parser Spring AI từ chối hoặc hiểu sai | Chỉ truyền DSL/Filter.Expression; native JSON dùng native client |
| Trộn string và number trong cùng metadata key | So sánh khác nhau giữa backend | Chuẩn hóa schema và kiểu dữ liệu |
| Dùng IS NULL mà không kiểm tra | Một số store không thực thi được | Kiểm tra support hoặc mô hình hóa trạng thái rõ ràng |
| Dùng nested path không portable | Chuyển backend thất bại | Làm phẳng field hoặc dùng native adapter |
| Filter field không có index | Truy vấn chậm khi dữ liệu lớn | Thiết kế metadata index theo query pattern |
| Nối tenant vào chuỗi filter | Rủi ro injection hoặc sai phạm vi | Dùng builder và security context |
| Dùng native filter ở nhiều service | Khó bảo trì và chuyển backend | Đóng gói native adapter |
| Không so sánh kết quả giữa backend | Sai lệch filter hoặc lộ dữ liệu sau migration | Chạy contract test và test cách ly tenant |

## Ghi nhớ

- Spring AI cung cấp Filter.Expression và text DSL để mô tả điều kiện metadata độc lập tương đối với backend.
- SearchRequest.filterExpression(String) phân tích DSL thành biểu thức; nó không nhận SQL hay native JSON.
- VectorStore implementation chuyển Filter.Expression sang native syntax của backend.
- PGvector dùng cơ chế PostgreSQL JSON path; Qdrant dùng payload filter; Pinecone dùng metadata filter object.
- Không phải mọi integration hỗ trợ cùng operator; IS NULL và IS NOT NULL chưa có ở tất cả VectorStore.
- Kiểu dữ liệu, null/missing, nested object, array và index ảnh hưởng tính tương thích và hiệu năng.
- Dùng native client khi cần tính năng riêng, nhưng đặt sau adapter để cô lập phụ thuộc.
- Filter tenant phải lấy từ security context phía server; không ghép dữ liệu không tin cậy vào SQL, JSON hoặc DSL.
- Kiểm thử cùng bộ dữ liệu trên các backend để xác minh kết quả, semantics và quyền truy cập.

## Tài liệu tham khảo

- [Spring AI – Vector Databases và Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): SearchRequest, Filter.Expression, text DSL, operator và giới hạn hỗ trợ.
- [Spring AI – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): chuyển portable filter sang PostgreSQL JSON path expressions.
- [Spring AI – Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html): chuyển portable filter sang native Qdrant filter và truy cập QdrantClient.
- [Spring AI – Pinecone](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html): chuyển portable filter sang Pinecone filter.
