# MongoDB Atlas Vector Search và yêu cầu chuẩn bị chỉ mục

MongoDB Atlas có thể lưu dữ liệu nghiệp vụ, nội dung tài liệu, metadata và embedding trong cùng một collection. Để tìm kiếm theo ngữ nghĩa, ứng dụng cần tạo MongoDB Vector Search index trên trường chứa vector. Index xác định đường dẫn vector, số chiều và phép đo tương đồng; các trường metadata cần dùng để lọc cũng phải được khai báo trong index. Nếu collection đã có document nhưng index chưa được tạo hoặc chưa sẵn sàng, thao tác ghi dữ liệu vẫn có thể thành công trong khi truy vấn vector chưa hoạt động đúng.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, MongoDB Atlas là một backend khác cho `VectorStore` của Spring AI. `EmbeddingModel` tạo vector, `MongoDBAtlasVectorStore` lưu `Document` và phối hợp truy vấn, còn Atlas Vector Search index xác định cách MongoDB lập chỉ mục và tìm các vector gần nhất. Chuẩn bị đúng cluster, collection, vector path, dimensions, similarity và filter fields là điều kiện để pipeline nạp dữ liệu và truy xuất vận hành nhất quán.

## 1. MongoDB Atlas Vector Search hoạt động như thế nào?

MongoDB Atlas Vector Search cho phép lưu embedding như một trường array số trong MongoDB document và tìm các document có vector gần vector truy vấn. Truy vấn native dùng stage `$vectorSearch` trong aggregation pipeline. Atlas hỗ trợ approximate nearest neighbor (ANN) dựa trên HNSW và exact nearest neighbor (ENN) trên những phiên bản/deployment đáp ứng yêu cầu.

Khi tích hợp Spring AI, luồng tổng quát như sau:

```mermaid
flowchart TD
    A[Document: text + metadata] --> B[EmbeddingModel]
    B --> C[Embedding vector]
    A --> D[MongoDB collection]
    C --> D
    D --> E[Atlas Vector Search index]
    F[Query text] --> G[EmbeddingModel]
    G --> H[Query vector]
    H --> I[$vectorSearch]
    E --> I
    I --> J[Document kết quả]
```

Index vector là một loại index tìm kiếm riêng, khác với index B-tree thông thường của MongoDB. Nó trỏ tới trường chứa embedding, khai báo số chiều và metric để Atlas có thể thực hiện nearest-neighbor search. Có thể thêm các field metadata vào cùng index để lọc trước khi so sánh vector.

## 2. Điều kiện cần chuẩn bị trước

Trước khi cấu hình Spring AI, cần xác nhận các điều kiện sau:

- **MongoDB Atlas cluster:** tài liệu Spring AI 2.1.0 nêu cluster chạy MongoDB 6.0.11, 7.0.2 hoặc phiên bản mới hơn, với Vector Search được bật. Khả năng cụ thể còn phụ thuộc loại deployment và phiên bản MongoDB.
- **Network access:** địa chỉ IP của ứng dụng hoặc môi trường phát triển phải nằm trong Atlas project IP access list; production nên dùng network rule phù hợp thay vì mở truy cập rộng.
- **Database và collection:** xác định database và collection sẽ lưu vector document. Ví dụ trong bài dùng database `knowledge` và collection `vector_store`.
- **Database user:** user cần quyền đọc/ghi collection. Nếu ứng dụng tự tạo index, tài khoản triển khai còn cần quyền tạo search index (`createSearchIndexes`) hoặc vai trò Atlas tương ứng.
- **EmbeddingModel:** ứng dụng phải có bean `EmbeddingModel` hoạt động và biết chính xác số chiều vector mà model trả về.
- **Vector Search index:** tạo index trên đúng collection và đúng đường dẫn vector trước khi chạy truy vấn. Nếu bật schema initialization của Spring AI, việc tạo index được thực hiện theo cấu hình của integration.

Không nên dùng connection string của một cluster nhưng tạo index ở cluster khác. Hãy kiểm tra cả database, collection, tên index và môi trường trước khi nạp dữ liệu.

## 3. Cấu trúc document trong collection

Spring AI `MongoDBAtlasVectorStore` lưu nội dung và embedding cùng metadata trong MongoDB document. Schema mặc định mà tài liệu Spring AI mô tả có các trường:

| Trường | Kiểu dữ liệu | Vai trò |
|---|---|---|
| `id` | String | ID của `Document` trong Spring AI |
| `content` | String | Nội dung text của document hoặc chunk |
| `metadata` | Document/Object | Metadata dùng để truy vết, lọc và hiển thị |
| `embedding` | Vector/array số | Vector do `EmbeddingModel` tạo ra |

MongoDB còn có trường `_id` nội bộ để định danh document trong collection. Không nên nhầm `_id` với trường `id` mà Spring AI dùng cho `Document`.

Ví dụ một document được lưu có hình dạng khái quát:

```json
{
  "_id": "...",
  "id": "leave-policy-v3-chunk-0007",
  "content": "Nhân viên gửi yêu cầu nghỉ phép cho quản lý trực tiếp.",
  "metadata": {
    "tenantId": "acme",
    "documentType": "policy",
    "status": "PUBLISHED",
    "sourceId": "leave-policy",
    "page": 7
  },
  "embedding": [0.012, -0.084, 0.031]
}
```

Mảng embedding trong ví dụ được rút gọn để minh họa; vector thật có đúng số chiều do model tạo ra, ví dụ 1536. Tên `embedding` là đường dẫn mặc định của Spring AI; nếu đổi `path-name`, trường vector trong document và path trong index phải đổi đồng bộ.

Metadata cần được thiết kế nhất quán ngay từ ingestion. Nếu `tenantId` lúc lưu là chuỗi, lúc khác lại là số hoặc nằm ở một đường dẫn khác, filter và index mapping có thể không khớp.

## 4. Vector Search index gồm những gì?

Một MongoDB Vector Search index có mảng `fields`. Mảng này cần ít nhất một field loại `vector`; có thể thêm nhiều field loại `filter` để hỗ trợ pre-filter.

| Thuộc tính | Ý nghĩa |
|---|---|
| `type: "vector"` | Khai báo field chứa embedding cần lập chỉ mục |
| `path` | Đường dẫn trường vector trong MongoDB document |
| `numDimensions` | Số chiều vector, phải khớp đầu ra embedding model |
| `similarity` | Phép đo tương đồng như `cosine`, `euclidean` hoặc `dotProduct` |
| `type: "filter"` | Khai báo field metadata được phép dùng trong pre-filter |

Ví dụ, collection dùng trường `embedding` với vector 1536 chiều, metric cosine và ba field filter trong metadata:

```json
{
  "fields": [
    {
      "type": "vector",
      "path": "embedding",
      "numDimensions": 1536,
      "similarity": "cosine"
    },
    {
      "type": "filter",
      "path": "metadata.tenantId"
    },
    {
      "type": "filter",
      "path": "metadata.documentType"
    },
    {
      "type": "filter",
      "path": "metadata.status"
    }
  ]
}
```

`path` là đường dẫn tương đối trong document, vì vậy metadata lồng bên trong `metadata` phải dùng dạng `metadata.<field>`. Chỉ thêm những field cần dùng làm pre-filter; một metadata có trong document không tự động trở thành field được Vector Search index hỗ trợ lọc.

## 5. Dimensions và similarity phải khớp EmbeddingModel

`numDimensions` phải bằng số phần tử của vector mà `EmbeddingModel` tạo ra. Nếu model trả về 1536 chiều thì index phải khai báo `numDimensions: 1536`. Nếu đổi model hoặc cấu hình output dimensions, cần đánh giá lại index và dữ liệu đã lưu.

Atlas Vector Search hỗ trợ các metric:

| Metric | Ý nghĩa khái quát | Lưu ý |
|---|---|---|
| `cosine` | So sánh hướng của hai vector | Thường dùng cho embedding văn bản |
| `euclidean` | Đo khoảng cách L2 giữa hai vector | Phụ thuộc cách model và dữ liệu được biểu diễn |
| `dotProduct` | Tích vô hướng giữa hai vector | Cần tuân theo quy ước chuẩn hóa và hướng dẫn của model |

Tài liệu Spring AI 2.1.0 về `MongoDBAtlasVectorStore` hiện mô tả hỗ trợ cosine similarity. Atlas native có nhiều metric, nhưng không nên suy ra rằng mọi metric đều được exposed hoặc kiểm thử bởi mọi phiên bản Spring AI integration. Nếu chọn `euclidean` hoặc `dotProduct`, hãy xác nhận tương thích với phiên bản Spring AI đang dùng.

MongoDB Vector Search hiện hỗ trợ vector tối đa 8192 chiều theo tài liệu overview. Giới hạn có thể thay đổi theo phiên bản và kiểu index; hãy xác nhận giới hạn thực tế của cluster và model trước khi chọn dimensions lớn.

## 6. Chuẩn bị cluster và dependency Spring AI

Với Spring AI 2.1.0, starter dành cho MongoDB Atlas Vector Store là:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-mongodb-atlas</artifactId>
</dependency>
```

Quản lý phiên bản Spring AI bằng BOM phù hợp với Spring Boot của dự án, không tự ghim các phiên bản module rời rạc khác nhau. Ứng dụng cũng cần starter hoặc dependency cung cấp `EmbeddingModel` và cấu hình model tương ứng.

Ví dụ cấu hình kết nối và vector store trong `application.yml`:

```yaml
spring:
  data:
    mongodb:
      uri: ${MONGODB_ATLAS_URI}
      database: knowledge
  ai:
    vectorstore:
      mongodb:
        initialize-schema: false
        collection-name: vector_store
        index-name: vector_index
        path-name: embedding
        metadata-fields-to-filter: tenantId,documentType,status
```

Các property chính trong Spring AI 2.1.0:

| Property | Mặc định | Ý nghĩa |
|---|---|---|
| `initialize-schema` | `false` | Có tự khởi tạo collection/index cần thiết hay không |
| `collection-name` | `vector_store` | Collection lưu document và embedding |
| `index-name` | `vector_index` | Tên MongoDB Vector Search index |
| `path-name` | `embedding` | Đường dẫn trường vector |
| `metadata-fields-to-filter` | Danh sách rỗng | Metadata fields được phép dùng để filter |

Không commit connection string chứa username/password vào Git. Dùng biến môi trường hoặc secret manager cho `MONGODB_ATLAS_URI`, đồng thời giới hạn quyền của database user theo nhu cầu ứng dụng.

## 7. Tự động tạo schema hay tạo index thủ công?

Spring AI có thể khởi tạo cấu trúc cần thiết, nhưng từ các phiên bản hiện hành, việc này phải được bật rõ ràng bằng `initialize-schema: true`; mặc định là `false`. Đây là thay đổi quan trọng so với một số phiên bản cũ từng tự khởi tạo schema.

Trong môi trường phát triển, có thể bật:

```yaml
spring:
  ai:
    vectorstore:
      mongodb:
        initialize-schema: true
```

Spring AI sẽ tạo index theo cấu hình integration, collection, path và embedding dimensions mà model cung cấp. Cách này thuận tiện để thử nghiệm nhanh.

Trong production, thường nên tạo index thủ công bằng Atlas UI, Atlas Administration API hoặc Atlas CLI khi cần kiểm soát mapping nâng cao, filter fields, quy trình triển khai và quyền tạo index. Khi đó giữ `initialize-schema: false` để ứng dụng không tự thay đổi index lúc khởi động.

Không nên bật auto initialization nếu index đã tồn tại nhưng cấu hình không tương thích. Nếu một index cùng tên đã có trên collection, Spring AI không nhất thiết tạo một index mới để thay thế; một index cũ với dimensions hoặc path khác có thể khiến thao tác tìm kiếm thất bại.

## 8. Tạo index bằng mongosh

Sau khi collection `vector_store` tồn tại, có thể tạo Vector Search index bằng `db.collection.createSearchIndex()`:

```javascript
db.vector_store.createSearchIndex(
  "vector_index",
  "vectorSearch",
  {
    fields: [
      {
        type: "vector",
        path: "embedding",
        numDimensions: 1536,
        similarity: "cosine"
      },
      { type: "filter", path: "metadata.tenantId" },
      { type: "filter", path: "metadata.documentType" },
      { type: "filter", path: "metadata.status" }
    ]
  }
);
```

Thao tác này yêu cầu quyền tạo search index trên database/collection. Tùy cách quản trị Atlas, có thể cần quyền project-level như Project Data Access Admin hoặc quyền `createSearchIndexes` tương ứng. Người quản trị nên cấp quyền này cho tài khoản triển khai index; tài khoản runtime chỉ nên có quyền cần thiết để đọc và ghi dữ liệu.

Tên index phải khớp với `spring.ai.vectorstore.mongodb.index-name`; path vector phải khớp `path-name`; các metadata field cần filter phải được khai báo trong phần `fields` của index và trong `metadata-fields-to-filter` của Spring AI.

## 9. Index build bất đồng bộ và trạng thái queryable

Tạo index thành công chỉ có nghĩa yêu cầu build đã được chấp nhận. Atlas cần thời gian để xây dựng index; trong khoảng thời gian này, index có thể chưa dùng được cho truy vấn.

Sau khi tạo, hãy kiểm tra trạng thái index trong Atlas UI hoặc dùng lệnh/aggregation tương ứng như `$listSearchIndexes` hay `getSearchIndexes()`. Chỉ đưa ứng dụng vào bước kiểm thử truy vấn khi index đã ở trạng thái sẵn sàng/queryable.

Khi chỉnh sửa định nghĩa index, Atlas có thể rebuild index. Trong lúc rebuild, index cũ tiếp tục phục vụ truy vấn cho tới khi index mới sẵn sàng và được thay thế. Với thay đổi dimensions hoặc vector path, cần xác nhận dữ liệu đã có đúng hình dạng trước khi chuyển sang index mới.

## 10. Khai báo metadata fields để pre-filter

MongoDB Vector Search hỗ trợ pre-filter trên các field được khai báo là `type: "filter"`. Các kiểu dữ liệu được hỗ trợ bao gồm boolean, date, ObjectId, numeric, string, UUID và array của các kiểu này.

Ví dụ, nếu muốn lọc theo tenant, loại tài liệu và trạng thái, cần khai báo ba path trong index:

```json
{
  "fields": [
    { "type": "vector", "path": "embedding", "numDimensions": 1536, "similarity": "cosine" },
    { "type": "filter", "path": "metadata.tenantId" },
    { "type": "filter", "path": "metadata.documentType" },
    { "type": "filter", "path": "metadata.status" }
  ]
}
```

Trong Spring AI, khai báo các field tương ứng:

```yaml
spring:
  ai:
    vectorstore:
      mongodb:
        metadata-fields-to-filter: tenantId,documentType,status
```

Sau đó có thể tìm kiếm với filter:

```java
SearchRequest request = SearchRequest.builder()
    .query("Quy trình xin nghỉ phép")
    .topK(5)
    .filterExpression(
        "tenantId == 'acme' && documentType == 'policy' && status == 'PUBLISHED'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Spring AI chuyển portable metadata filter thành biểu thức filter native của MongoDB Atlas, ví dụ các path `metadata.tenantId` và `metadata.status`. Nếu field chưa được khai báo trong index hoặc không nằm trong `metadata-fields-to-filter`, truy vấn có thể bị từ chối hoặc không chạy như mong muốn.

Filter theo tenant phải được tạo từ principal đã xác thực ở server. Không lấy `tenantId` từ query parameter chưa kiểm chứng rồi dùng nó làm điều kiện phân quyền. Metadata filter là pre-filter truy xuất, không thay thế authentication, authorization hoặc kiểm soát quyền đọc document.

## 11. numCandidates và chất lượng tìm kiếm

Spring AI MongoDB Atlas Vector Store cho phép cấu hình `numCandidates`, mặc định 200 trong builder hiện hành. Đây là số ứng viên mà Atlas cân nhắc trong quá trình ANN trước khi trả kết quả top-k.

```java
MongoDBAtlasVectorStore vectorStore = MongoDBAtlasVectorStore.builder(
        mongoTemplate,
        embeddingModel
    )
    .collectionName("vector_store")
    .vectorIndexName("vector_index")
    .pathName("embedding")
    .numCandidates(500)
    .metadataFieldsToFilter(List.of("tenantId", "documentType", "status"))
    .initializeSchema(false)
    .build();
```

Tăng `numCandidates` có thể giúp ANN xem xét nhiều ứng viên hơn và cải thiện khả năng tìm được kết quả liên quan, nhưng thường làm tăng thời gian và tài nguyên truy vấn. Không nên đặt một con số lớn tùy ý. Hãy thử nhiều mức trên tập truy vấn đại diện, so sánh Recall@k, Precision@k, độ trễ và chi phí.

`topK` là số kết quả muốn nhận; `numCandidates` là số ứng viên nội bộ mà thuật toán ANN cân nhắc. Hai tham số có vai trò khác nhau. Nếu index và embedding model không tương thích, tăng `numCandidates` không thể sửa lỗi dimensions hoặc vector path.

## 12. Những lỗi chuẩn bị index thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Index không tìm thấy | Chưa tạo index, sai tên hoặc index chưa queryable | Kiểm tra collection, `index-name` và trạng thái build |
| Sai số chiều | `numDimensions` khác đầu ra model | Đối chiếu model options với index definition và tạo lại embedding/index khi cần |
| Sai vector path | `path-name` khác `path` trong index | Dùng cùng một tên field ở Spring AI, document và index |
| Filter field bị từ chối | Metadata path chưa khai báo kiểu `filter` | Thêm `metadata.<field>` vào index và khai báo trong Spring AI |
| Filter không khớp dữ liệu | Sai kiểu hoặc sai đường dẫn metadata | Chuẩn hóa schema metadata và kiểm tra document mẫu |
| Index tồn tại nhưng cấu hình cũ | Index cùng tên có dimensions/path khác | Kiểm tra định nghĩa hiện tại, cập nhật/rebuild có kế hoạch |
| Không tạo được index | Tài khoản thiếu quyền hoặc cluster không hỗ trợ | Kiểm tra access list, cluster version và quyền `createSearchIndexes` |
| Ghi xong nhưng chưa tìm thấy ngay | Search index cần thời gian cập nhật sau write | Chờ index cập nhật và kiểm tra trạng thái trước khi kết luận lỗi |

## 13. Quy trình chuẩn bị và xác minh

Trước khi tích hợp vào ứng dụng thật, có thể thực hiện theo thứ tự:

1. Tạo hoặc chọn Atlas cluster có hỗ trợ Vector Search; xác nhận version và network access.
2. Tạo database và collection dành cho vector document.
3. Chọn `EmbeddingModel`; ghi nhận model ID, dimensions và similarity metric tương thích.
4. Chốt schema document gồm `id`, `content`, `metadata` và trường vector.
5. Chọn tên index và vector path; đảm bảo khớp cấu hình Spring AI.
6. Khai báo vector field với `numDimensions` và `similarity` chính xác.
7. Khai báo filter fields cho mọi metadata cần pre-filter.
8. Tạo index bằng Spring AI initialization hoặc quy trình Atlas quản lý thủ công.
9. Chờ index chuyển sang trạng thái queryable.
10. Thêm một số document mẫu, kiểm tra document có đủ `id`, `content`, `metadata`, `embedding`.
11. Chạy similarity search không filter và có filter tenant/status; kiểm tra kết quả và nguồn.
12. Đánh giá `numCandidates`, `topK`, chất lượng retrieval và độ trễ trước khi tăng tải.

Nếu thay embedding model hoặc dimensions, hãy tạo kế hoạch versioning index và re-embedding. Không trộn vector của các model khác nhau trong cùng index chỉ vì chúng có cùng số chiều; không gian vector có thể không tương thích về ngữ nghĩa.

## 14. Kết luận

MongoDB Atlas Vector Search cần một index riêng trên collection chứa embedding. Index phải trỏ đúng vector path, khai báo đúng `numDimensions` và similarity metric, đồng thời khai báo các metadata path dạng filter cho những điều kiện pre-filter. Spring AI `MongoDBAtlasVectorStore` cung cấp cấu hình collection, index, path, metadata fields và `numCandidates`; schema initialization mặc định tắt nên có thể quản lý index bằng Atlas UI, API hoặc CLI. Kiểm tra quyền tạo index, trạng thái queryable và sự tương thích giữa model, document schema và index trước khi nạp dữ liệu sẽ giúp tìm kiếm ngữ nghĩa hoạt động ổn định.

## Tài liệu tham khảo chính thức

- [Spring AI MongoDB Atlas Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/mongodb.html)
- [Spring AI MongoDBAtlasVectorStore API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/mongodb/atlas/MongoDBAtlasVectorStore.html)
- [MongoDB Vector Search — How to Index Fields](https://www.mongodb.com/docs/vector-search/indexes/vector-search-type/)
- [MongoDB `createSearchIndex()` — Vector Search Index Definition](https://www.mongodb.com/docs/manual/reference/method/db.collection.createsearchindex/)
- [MongoDB Vector Search Overview](https://www.mongodb.com/docs/vector-search/)
