# Metadata payload, chỉ mục lọc và tìm kiếm trong Qdrant

Một vector store không chỉ lưu embedding. Khi truy xuất tài liệu, ứng dụng thường cần giới hạn kết quả theo tenant, loại tài liệu, trạng thái xuất bản, thời gian hiệu lực hoặc nguồn dữ liệu. Những thuộc tính này được lưu cùng point dưới dạng **payload** trong Qdrant. Để lọc nhanh, Qdrant cho phép tạo **payload index** theo từng field; bộ máy tìm kiếm kết hợp index payload với vector index để chọn chiến lược truy vấn phù hợp.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, `QdrantVectorStore` của Spring AI giúp lưu `Document`, tạo embedding qua `EmbeddingModel` và tìm kiếm tương đồng. Qdrant quản lý collection, vector index và payload index ở tầng database. Hiểu cách thiết kế payload, chọn kiểu index, tạo filter và kiểm tra kết quả giúp ứng dụng vừa tìm đúng nội dung vừa giới hạn dữ liệu theo điều kiện nghiệp vụ.

## 1. Payload là gì?

Trong Qdrant, một **point** là đơn vị dữ liệu được lưu trong collection. Point thường gồm ba thành phần:

- **ID:** định danh point.
- **Vector:** một hoặc nhiều vector số dùng cho tìm kiếm tương đồng.
- **Payload:** object JSON chứa các thuộc tính mô tả point.

Ví dụ point của một chunk tài liệu:

```json
{
  "id": "hr-policy-v3-chunk-0007",
  "vector": [0.012, -0.084, 0.031],
  "payload": {
    "doc_content": "Nhân viên gửi yêu cầu nghỉ phép cho quản lý trực tiếp.",
    "tenantId": "acme",
    "department": "hr",
    "documentType": "policy",
    "status": "PUBLISHED",
    "publishedYear": 2025,
    "sourceId": "hr-leave-policy",
    "page": 7
  }
}
```

Vector trong ví dụ chỉ có ba phần tử để minh họa cấu trúc; vector thực tế phải có đúng số chiều của collection và `EmbeddingModel`. Payload có thể chứa text để trả lại cho ứng dụng, cùng metadata dùng để lọc hoặc truy vết.

Khi dùng Spring AI `QdrantVectorStore`, nội dung document mặc định được lưu trong payload field `doc_content`; có thể đổi tên bằng `content-field-name` hoặc `contentFieldName(...)` khi tích hợp collection có schema sẵn. Metadata của `Document` được chuyển thành các payload field để filter. Ví dụ `metadata` có key `tenantId` thì filter Spring AI dùng key `tenantId`, không tự thêm tiền tố `metadata.` như một số backend lưu metadata dưới object lồng nhau.

### Cấu hình QdrantVectorStore trong Spring AI

Thêm starter Qdrant tương ứng với BOM Spring AI mà dự án đang sử dụng:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-qdrant</artifactId>
</dependency>
```

Ví dụ cấu hình kết nối trong `application.yml`:

```yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: ${QDRANT_HOST:localhost}
        port: ${QDRANT_GRPC_PORT:6334}
        api-key: ${QDRANT_API_KEY:}
        collection-name: knowledge
        content-field-name: doc_content
        use-tls: ${QDRANT_USE_TLS:false}
        dimensions: 1536
        initialize-schema: false
```

`port` trong cấu hình này là cổng gRPC. `dimensions` phải khớp với vector do `EmbeddingModel` tạo ra. `initialize-schema` mặc định là `false`; nếu collection chưa tồn tại, hãy tạo trước bằng Qdrant API hoặc bật initialization có chủ đích trong môi trường phù hợp. Với production, nên quản lý collection và payload index bằng quy trình triển khai riêng.

`initialize-schema` giúp `QdrantVectorStore` tạo collection với cấu hình vector; nó không thay thế bước khai báo payload index cho từng metadata field cần lọc. Các lệnh tạo payload index trong phần sau vẫn cần được chạy cho collection tương ứng.

## 2. Phân biệt payload với vector index

Qdrant dùng hai nhóm index phối hợp với nhau:

| Nhóm index | Tối ưu cho | Ví dụ |
|---|---|---|
| Vector index | Tìm các vector gần vector truy vấn | HNSW cho nearest-neighbor search |
| Payload index | Tìm point thỏa điều kiện metadata | `tenantId`, `status`, `publishedYear` |

Vector index giúp tìm kiếm theo ngữ nghĩa; payload index giúp xác định nhanh tập point thỏa filter. Chỉ có vector index không đủ để đảm bảo filter hiệu quả. Qdrant còn dùng payload index để ước lượng cardinality — số point dự kiến khớp điều kiện — từ đó chọn cách thực thi phù hợp.

Ví dụ, truy vấn “quy trình nghỉ phép” có thể tìm được nhiều vector gần nhau. Filter `tenantId == 'acme'` và `status == 'PUBLISHED'` giới hạn kết quả vào tài liệu đã xuất bản của tenant hiện tại. Vector ranking vẫn quyết định độ gần trong tập ứng viên hợp lệ.

## 3. Chọn kiểu payload index theo kiểu dữ liệu

Qdrant hỗ trợ nhiều loại payload index. Kiểu index phải phù hợp với kiểu giá trị và phép lọc mà ứng dụng dùng.

| Kiểu index | Dữ liệu phù hợp | Điều kiện được hỗ trợ thường gặp | Ví dụ field |
|---|---|---|---|
| `keyword` | Chuỗi cần so khớp chính xác | Match, substring và tùy chọn prefix | `tenantId`, `status`, `documentType` |
| `integer` | Số nguyên | Match và range | `publishedYear`, `page`, `priority` |
| `float` | Số thực | Range | `price`, `score`, `weight` |
| `bool` | Boolean | Match | `isPublic`, `isArchived` |
| `datetime` | Thời điểm | Range theo thời gian | `publishedAt`, `expiresAt` |
| `geo` | Tọa độ địa lý | Bounding box, radius | `location` |
| `text` | Chuỗi cần tìm theo từ/ngữ | Full-text filtering | `title`, `summary` |
| `uuid` | UUID | Match tối ưu cho UUID | `sourceUuid` |

Hai loại chuỗi cần phân biệt:

- `keyword` dùng để so khớp giá trị nguyên vẹn, ví dụ `status = PUBLISHED` hoặc `tenantId = acme`.
- `text` là full-text index; nội dung được tokenize để tìm từ hoặc cụm từ theo cấu hình tokenizer.

Không dùng `text` thay cho `keyword` nếu yêu cầu là so khớp chính xác ID, trạng thái hoặc mã phân loại. Ngược lại, không dùng `keyword` nếu cần tìm các từ xuất hiện trong một đoạn mô tả dài.

## 4. Thiết kế payload schema cho tài liệu RAG

Một payload schema tốt nên ổn định, có kiểu dữ liệu rõ ràng và phản ánh các điều kiện truy xuất thực tế. Ví dụ:

| Field | Kiểu payload | Dùng cho |
|---|---|---|
| `tenantId` | `keyword` | Cách ly dữ liệu theo tenant |
| `department` | `keyword` | Giới hạn theo phòng ban |
| `documentType` | `keyword` | Phân loại policy, guide, FAQ |
| `status` | `keyword` | Chỉ lấy tài liệu đã xuất bản |
| `publishedYear` | `integer` | Lọc theo khoảng năm |
| `publishedAt` | `datetime` | Lọc theo thời điểm hiệu lực |
| `isPublic` | `bool` | Lọc tài liệu công khai |
| `sourceId` | `keyword` hoặc `uuid` | Truy vết và xóa theo nguồn |
| `title` | `text` hoặc `keyword` | Full-text hoặc so khớp tên chính xác tùy nhu cầu |

Nên chuẩn hóa tên field và kiểu dữ liệu trước khi nạp số lượng lớn document. Nếu cùng một field lúc được ghi là số, lúc lại là chuỗi số, filter range hoặc payload index có thể không hoạt động như mong đợi.

Không đưa mọi metadata vào index chỉ vì chúng tồn tại. Chỉ mục những field thật sự xuất hiện trong filter hoặc cần full-text search. Payload vẫn có thể chứa field không được index; chúng có thể được trả về cùng kết quả, nhưng truy vấn filter trên field không index có thể chậm hoặc bị từ chối khi strict mode được bật.

## 5. Tạo payload index bằng REST API

Qdrant tạo payload index theo từng collection và field. Ví dụ tạo index cho `tenantId` kiểu keyword:

Nếu collection chưa tồn tại, tạo collection trước với vector size và distance metric phù hợp:

```bash
curl -X PUT "http://localhost:6333/collections/knowledge" \
  -H "Content-Type: application/json" \
  -d '{
    "vectors": {
      "size": 1536,
      "distance": "Cosine"
    }
  }'
```

Ví dụ dùng một vector không đặt tên. Nếu collection dùng named vectors hoặc nhiều vector field, cấu hình collection và cách ghi vector phải khớp schema đó; không dùng cấu hình đơn vector này cho collection đa vector.

```bash
curl -X PUT "http://localhost:6333/collections/knowledge/index?wait=true" \
  -H "Content-Type: application/json" \
  -d '{
    "field_name": "tenantId",
    "field_schema": "keyword"
  }'
```

Tạo index cho các field thường dùng trong truy xuất tài liệu:

```bash
curl -X PUT "http://localhost:6333/collections/knowledge/index?wait=true" \
  -H "Content-Type: application/json" \
  -d '{
    "field_name": "status",
    "field_schema": "keyword"
  }'

curl -X PUT "http://localhost:6333/collections/knowledge/index?wait=true" \
  -H "Content-Type: application/json" \
  -d '{
    "field_name": "publishedYear",
    "field_schema": "integer"
  }'
```

Tham số `wait=true` yêu cầu API chờ thao tác tạo index hoàn tất trước khi trả kết quả. Trong production, cần xác thực bằng API key hoặc cơ chế bảo vệ endpoint tương ứng; không mở REST API quản trị Qdrant ra Internet mà không có lớp bảo vệ.

Nếu field nằm trong object lồng nhau, Qdrant hỗ trợ dot notation, ví dụ `attributes.tenantId`. Tuy nhiên, với payload do Spring AI `QdrantVectorStore` tạo theo metadata map thông thường, hãy kiểm tra cấu trúc payload thực tế trước khi dùng path lồng nhau; metadata key thường được đưa lên payload ở cấp field trực tiếp.

## 6. Tạo payload index trước khi nạp dữ liệu

Thứ tự tạo index ảnh hưởng tới khả năng tìm kiếm có filter của HNSW. Qdrant khuyến nghị tạo payload index sau khi tạo collection và trước khi nạp point. Khi payload index đã tồn tại trong lúc dữ liệu được đưa vào, Qdrant có thể tạo thêm các cạnh filter-aware trong HNSW graph.

Nếu tạo payload index sau khi đã nạp dữ liệu, index payload vẫn có thể phục vụ filter và query planning. Tuy nhiên, HNSW graph cũ không tự có toàn bộ các cạnh được xây dựng dựa trên index mới. Muốn tận dụng filter-aware edges, cần rebuild HNSW index theo hướng dẫn vận hành của Qdrant.

Quy trình khuyến nghị:

1. Tạo collection với vector size và distance metric phù hợp embedding model.
2. Tạo payload index cho các field filter chính như `tenantId`, `status`, `documentType`.
3. Nạp document và metadata qua `VectorStore.add(...)`.
4. Kiểm tra payload schema và số lượng point được lập chỉ mục.
5. Chạy truy vấn có filter và đo latency, recall, số kết quả.

Không tạo index cho mọi field dự đoán có thể dùng trong tương lai. Mỗi payload index tiêu tốn CPU, bộ nhớ và dung lượng lưu trữ. Hãy chọn field có tần suất filter cao và khả năng thu hẹp tập kết quả tốt.

## 7. Query planner sử dụng payload index như thế nào?

Khi nhận truy vấn có filter, Qdrant ước lượng số point khớp từng điều kiện. Với nhiều điều kiện, query planner có thể ưu tiên index có tính chọn lọc cao nhất trước.

Ví dụ:

```text
tenantId = "acme"          -> 1.5% số point
status = "PUBLISHED"       -> 80% số point
documentType = "policy"    -> 12% số point
```

Trong ví dụ, `tenantId` có thể thu hẹp tập ứng viên mạnh hơn `status`. Index giúp Qdrant xác định các point phù hợp và chọn chiến lược tìm kiếm trên vector index. Kết quả thực tế phụ thuộc cardinality, số segment, cấu hình HNSW và phiên bản Qdrant; không nên giả định planner luôn dùng cùng một thứ tự hoặc cùng một thuật toán.

Payload index có chi phí. Nếu index một field có rất ít giá trị khác nhau và gần như mọi point đều có cùng giá trị, mức giảm ứng viên có thể thấp. Hãy dùng thống kê filter và benchmark để quyết định field nào đáng index.

## 8. Kết hợp filter với tìm kiếm tương đồng

Qdrant hỗ trợ các clause chính:

- `must`: mọi điều kiện đều phải đúng, tương đương AND.
- `should`: ít nhất một điều kiện phải đúng, tương đương OR.
- `must_not`: loại các point thỏa điều kiện được liệt kê.

Ví dụ filter native Qdrant:

```json
{
  "must": [
    { "key": "tenantId", "match": { "value": "acme" } },
    { "key": "status", "match": { "value": "PUBLISHED" } },
    { "key": "publishedYear", "range": { "gte": 2024 } }
  ],
  "must_not": [
    { "key": "documentType", "match": { "value": "draft" } }
  ]
}
```

Các điều kiện có thể lồng nhau để tạo biểu thức phức tạp. Qdrant còn hỗ trợ match, range, geo, full-text, kiểm tra null/rỗng và điều kiện ID tùy loại truy vấn. Các field filter quan trọng nên có payload index tương ứng.

## 9. Dùng FilterExpressionBuilder với Spring AI

Spring AI cung cấp metadata filter portable. `QdrantVectorStore` chuyển biểu thức chung sang filter riêng của Qdrant. Ví dụ:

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

    public List<Document> searchPublished(String query, String tenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        Filter.Expression filter = b.and(
            b.eq("tenantId", tenantId),
            b.and(
                b.eq("status", "PUBLISHED"),
                b.gte("publishedYear", 2024)
            )
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .filterExpression(filter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Ở đây, `tenantId`, `status` và `publishedYear` phải tồn tại trong payload của document. Filter expression chỉ mô tả điều kiện; để truy vấn hiệu quả, collection cần payload index với kiểu `keyword` cho hai field chuỗi và `integer` cho `publishedYear`.

`tenantId` trong ví dụ phải được lấy từ principal đã xác thực ở phía server, không lấy trực tiếp từ input chưa kiểm tra của client. Metadata filter giúp giới hạn tập truy xuất, nhưng không thay thế xác thực, phân quyền hoặc ACL của ứng dụng.

## 10. Kiểm tra payload index bằng collection info

Có thể xem schema payload của collection bằng API thông tin collection:

```bash
curl "http://localhost:6333/collections/knowledge" \
  -H "api-key: ${QDRANT_API_KEY}"
```

Trong phản hồi, phần `payload_schema` cho biết các field đã được index và kiểu dữ liệu của chúng. Ví dụ:

```json
{
  "payload_schema": {
    "tenantId": { "data_type": "keyword" },
    "status": { "data_type": "keyword" },
    "publishedYear": { "data_type": "integer" }
  }
}
```

Kiểm tra này giúp xác nhận field name và type đúng với filter mà ứng dụng gửi. Nếu `publishedYear` vô tình được index thành `keyword`, điều kiện range có thể không hoạt động như dự kiến.

## 11. Strict mode và filter trên field chưa index

Qdrant có thể thực thi filter trên payload field chưa được index bằng cách đọc payload của các point ứng viên. Điều này có thể chậm và tiêu tốn tài nguyên, đặc biệt khi collection lớn.

Strict mode cho phép từ chối các truy vấn filter trên field chưa index bằng cấu hình `unindexed_filtering_retrieve: false`. Cách này giúp phát hiện sớm việc thiếu payload index thay vì âm thầm để một truy vấn chậm ảnh hưởng các request khác.

Khi bật strict mode:

- Kiểm tra tất cả filter field đã được index đúng kiểu.
- Thêm test cho các filter mới trước khi triển khai.
- Theo dõi lỗi truy vấn do field chưa index.
- Cập nhật schema/index có kiểm soát khi thêm field nghiệp vụ.

Không bật chế độ từ chối filter chưa index nếu chưa có inventory đầy đủ các truy vấn hiện tại; nếu không, các truy vấn đang hoạt động có thể bắt đầu lỗi sau khi cấu hình được áp dụng.

## 12. Nested payload và điều kiện trên cùng phần tử

Payload có thể chứa object hoặc array lồng nhau. Ví dụ một document có danh sách các quyền truy cập:

```json
{
  "access": [
    { "role": "manager", "department": "hr" },
    { "role": "employee", "department": "it" }
  ]
}
```

Nếu điều kiện yêu cầu cùng một phần tử trong array phải có `role = manager` và `department = hr`, dùng nested filter để giữ quan hệ giữa các field trong cùng object. Nếu chỉ dùng hai filter phẳng, một điều kiện có thể khớp phần tử thứ nhất và điều kiện còn lại khớp phần tử thứ hai, dẫn đến kết quả sai ý nghĩa.

Với nested filter hiệu năng cao, Qdrant hỗ trợ per-element payload index cho field trong array object ở các phiên bản phù hợp. Chỉ dùng khi schema thực tế và điều kiện nested cần thiết; index thường trên các field riêng lẻ có thể chỉ thu hẹp ứng viên và Qdrant vẫn cần đọc payload để xác minh cùng phần tử.

## 13. Full-text index khác keyword index

Nếu muốn tìm các từ trong `title` hoặc `summary`, Qdrant hỗ trợ full-text payload index với kiểu `text`. Có thể cấu hình tokenizer, lowercase, stemming, stopwords và phrase matching tùy nhu cầu.

Ví dụ tạo full-text index:

```bash
curl -X PUT "http://localhost:6333/collections/knowledge/index?wait=true" \
  -H "Content-Type: application/json" \
  -d '{
    "field_name": "title",
    "field_schema": {
      "type": "text",
      "tokenizer": "word",
      "lowercase": true
    }
  }'
```

`keyword` phù hợp với `title = 'Spring AI Guide'` nếu cần so khớp nguyên văn. `text` phù hợp với điều kiện tìm từ hoặc cụm từ bên trong tiêu đề. Hai loại index giải quyết hai yêu cầu khác nhau; không nên tạo cả hai nếu ứng dụng không có truy vấn tương ứng.

## 14. Payload index ảnh hưởng HNSW như thế nào?

Qdrant có thể tạo thêm các cạnh filter-aware trong HNSW dựa trên payload index. Điều này hỗ trợ tìm kiếm khi filter giới hạn một phần dữ liệu trong đồ thị.

Nếu payload index được tạo trước khi ingestion, HNSW có thể tận dụng các field đó khi xây dựng đồ thị. Nếu payload index được thêm sau, cần cân nhắc rebuild HNSW để có thêm các cạnh filter-aware. Rebuild index tiêu tốn tài nguyên và thời gian, vì vậy cần lên lịch vận hành và theo dõi trạng thái.

Với các tổ hợp filter rất chặt hoặc nhiều điều kiện, graph vẫn có thể khó đi qua đủ vùng phù hợp. Qdrant cung cấp ACORN search algorithm cho một số trường hợp filtered search khó; đây là cấu hình nâng cao cần benchmark theo dữ liệu và phiên bản, không phải mặc định cần bật cho mọi collection.

## 15. Khi nào nên dùng native Qdrant client?

`VectorStore` và `FilterExpressionBuilder` cung cấp API portable cho các thao tác phổ biến. Tuy nhiên, một số tính năng riêng của Qdrant như tạo payload index, cấu hình index chuyên sâu, nested condition, per-element index hoặc ACORN có thể cần native client hoặc REST API.

Spring AI `QdrantVectorStore` cung cấp `getNativeClient()` để truy cập `QdrantClient` khi bean thực tế là `QdrantVectorStore`:

```java
import java.util.Optional;

import io.qdrant.client.QdrantClient;
import org.springframework.ai.vectorstore.qdrant.QdrantVectorStore;

public class QdrantNativeOperations {

    private final QdrantVectorStore qdrantVectorStore;

    public QdrantNativeOperations(QdrantVectorStore qdrantVectorStore) {
        this.qdrantVectorStore = qdrantVectorStore;
    }

    public void inspectNativeClient() {
        Optional<QdrantClient> nativeClient = qdrantVectorStore.getNativeClient();

        if (nativeClient.isPresent()) {
            QdrantClient client = nativeClient.get();
            // Dùng API native cho payload index hoặc tính năng riêng của Qdrant.
        }
    }
}
```

Nếu cần tạo index trong quá trình triển khai, nên tách migration/index provisioning khỏi request runtime. Cấp quyền quản trị index cho tài khoản triển khai; tài khoản ứng dụng chỉ nên có quyền đọc/ghi và truy vấn cần thiết.

## 16. Quy trình thiết kế payload index

Một quy trình triển khai có thể thực hiện theo thứ tự:

1. Liệt kê filter trong các use case tìm kiếm: tenant, trạng thái, loại tài liệu, ngày, phòng ban.
2. Chuẩn hóa tên field và kiểu dữ liệu trong `Document.metadata`.
3. Tạo collection với vector size và distance metric khớp `EmbeddingModel`.
4. Tạo payload index cho field filter quan trọng trước khi nạp point.
5. Nạp một tập document mẫu qua `VectorStore.add(...)`.
6. Kiểm tra payload thực tế và `payload_schema`.
7. Chạy similarity search không filter và có filter để đối chiếu kết quả.
8. Đo latency, recall và số kết quả sau filter.
9. Bật strict mode nếu muốn bắt buộc các truy vấn dùng field đã index, sau khi đã kiểm tra toàn bộ query path.
10. Theo dõi kích thước payload index và điều chỉnh field được index theo workload.

## 17. Kiểm thử metadata filtering

Nên chuẩn bị dữ liệu kiểm thử có các giá trị khác nhau để chứng minh filter thực sự giới hạn đúng tập point:

| ID | tenantId | status | documentType | publishedYear |
|---|---|---|---|---:|
| `p1` | `acme` | `PUBLISHED` | `policy` | 2025 |
| `p2` | `acme` | `DRAFT` | `policy` | 2025 |
| `p3` | `acme` | `PUBLISHED` | `guide` | 2023 |
| `p4` | `globex` | `PUBLISHED` | `policy` | 2025 |

Truy vấn `tenantId = acme AND status = PUBLISHED AND publishedYear >= 2024` chỉ được phép trả `p1`. Bộ kiểm thử nên xác nhận:

- Kết quả không chứa point của tenant khác.
- Point có trạng thái `DRAFT` bị loại.
- Điều kiện range dùng đúng kiểu số/ngày.
- Filter không làm mất kết quả hợp lệ do schema hoặc kiểu index sai.
- Field chưa index được phát hiện trong môi trường strict mode.
- Truy vấn không filter vẫn trả kết quả tương đồng như baseline.

Ngoài tính đúng, đo latency p50/p95 và số kết quả theo từng nhóm filter. Payload index làm tăng chi phí lưu trữ và cập nhật; chỉ giữ những index mang lại lợi ích cho workload thật.

## 18. Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ tạo HNSW, không tạo payload index | Filter có thể phải đọc payload của nhiều point | Tạo payload index cho field filter thường dùng |
| Tạo payload index sau khi nạp dữ liệu | HNSW cũ thiếu filter-aware edges | Cân nhắc rebuild HNSW theo hướng dẫn Qdrant |
| Dùng `text` cho tenant/status | Tokenization khiến semantics so khớp không còn là exact match | Dùng `keyword` |
| Dùng `keyword` cho range số | Không hỗ trợ range theo kiểu số đúng nghĩa | Dùng `integer` hoặc `float` |
| Index mọi metadata field | Tốn bộ nhớ, disk và chi phí cập nhật | Chỉ index field có truy vấn thực tế |
| Filter key không khớp payload | Không có kết quả hoặc truy vấn lỗi | Kiểm tra payload field name và mapping Spring AI |
| Tin filter là cơ chế phân quyền duy nhất | Có nguy cơ truy cập chéo tenant nếu server tạo filter sai | Lấy tenant/ACL từ principal và kiểm soát ở tầng ứng dụng |
| Bật strict mode khi chưa kiểm kê query | Truy vấn hiện tại có thể bị từ chối | Kiểm thử và bổ sung index trước khi bật |

## 19. Kết luận

Payload là metadata JSON đi kèm mỗi point trong Qdrant; payload index giúp lọc nhanh và cung cấp thông tin cardinality cho query planner. Hãy chọn kiểu index đúng với dữ liệu: `keyword` cho so khớp chính xác, `integer`/`float` cho range, `bool` cho trạng thái, `datetime` cho thời gian, `geo` cho vị trí và `text` cho full-text filtering. Tạo payload index trước khi ingestion để HNSW có thể xây dựng các cạnh hỗ trợ filter-aware search. Trong Spring AI, dùng `FilterExpressionBuilder` cho các điều kiện portable; khi cần tính năng đặc thù, truy cập native Qdrant client. Thiết kế metadata ổn định, bảo vệ tenant filter ở phía server và đo chất lượng truy xuất giúp Qdrant tìm đúng point với chi phí hợp lý.

## Tài liệu tham khảo chính thức

- [Spring AI Qdrant VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Qdrant Payload](https://qdrant.tech/documentation/manage-data/payload/)
- [Qdrant Indexing and Payload Index](https://qdrant.tech/documentation/manage-data/indexing/)
- [Qdrant Filtering](https://qdrant.tech/documentation/search/filtering/)
- [Qdrant Search and Query Planning](https://qdrant.tech/documentation/search/search/)
