# Weaviate với schema, thuộc tính và cấu hình vector phù hợp

Weaviate lưu dữ liệu dưới dạng object trong các collection. Mỗi collection định nghĩa các property, cách tạo hoặc tiếp nhận vector, loại vector index, distance metric và những tùy chọn vận hành như multi-tenancy. Schema phù hợp giúp dữ liệu được lưu nhất quán, filter hoạt động đúng và tìm kiếm vector có hiệu năng ổn định.

Trong Spring AI, `WeaviateVectorStore` kết nối ứng dụng với Weaviate qua abstraction `VectorStore`. Ứng dụng có thể dùng `EmbeddingModel` của Spring AI để tạo vector rồi gửi vector cùng Document đến Weaviate. Khi thiết kế collection, cần bảo đảm schema phía Weaviate tương thích với cấu trúc Document, metadata và cách tạo embedding của ứng dụng.

## 1. Collection, object và schema trong Weaviate

Weaviate tổ chức dữ liệu theo collection. Trong API schema cũ, collection được biểu diễn bằng khái niệm class; vì vậy tài liệu Spring AI và một số thuộc tính adapter vẫn dùng tên `object-class`. Collection định nghĩa kiểu dữ liệu của object và cách Weaviate lưu, đánh chỉ mục cũng như truy xuất chúng.

Một object có thể gồm:

- Các property như title, content, category, source và createdAt.
- Một hoặc nhiều vector embedding.
- Metadata hệ thống như UUID và thời điểm tạo/cập nhật.
- Tenant nếu collection bật multi-tenancy.

Ví dụ collection `KnowledgeChunk` có thể lưu từng đoạn nội dung đã được chunk:

~~~text
Collection: KnowledgeChunk
  Object A
    content = "Cấu hình kết nối PostgreSQL..."
    meta_documentId = "database-guide"
    meta_category = "database"
    vector = [0.12, -0.08, ...]

  Object B
    content = "Thiết lập pool connection..."
    meta_documentId = "database-guide"
    meta_category = "database"
    vector = [0.03, 0.42, ...]
~~~

Collection schema mô tả cấu trúc và cấu hình index. Object là bản ghi dữ liệu thực tế thuộc collection đó. Không nên nhầm collection với một object hoặc với metadata của một Document trong Spring AI.

## 2. Các thành phần chính của collection schema

Một collection definition có thể chứa các thành phần:

| Thành phần | Chức năng |
|---|---|
| Name/class | Tên collection |
| Description | Mô tả mục đích sử dụng |
| Properties | Khai báo các trường dữ liệu và kiểu dữ liệu |
| Vectorizer/vector config | Chọn cách tạo vector hoặc khai báo vector do ứng dụng cung cấp |
| Vector index type | Chọn HNSW, Flat, Dynamic hoặc loại được phiên bản hỗ trợ |
| Vector index config | Cấu hình metric và tham số index |
| Inverted index config | Cấu hình chỉ mục cho filter và tìm kiếm từ khóa |
| Multi-tenancy config | Bật cô lập dữ liệu theo tenant |
| Replication/sharding config | Điều khiển phân mảnh và sao chép trong cluster |

Ví dụ schema ở dạng REST JSON theo cấu trúc class:

~~~json
{
  "class": "KnowledgeChunk",
  "description": "Các đoạn tài liệu dùng cho semantic retrieval",
  "vectorizer": "none",
  "vectorIndexType": "hnsw",
  "vectorIndexConfig": {
    "distance": "cosine",
    "efConstruction": 128,
    "maxConnections": 32
  },
  "properties": [
    {
      "name": "content",
      "dataType": ["text"],
      "indexSearchable": true,
      "indexFilterable": false
    },
    {
      "name": "meta_documentId",
      "dataType": ["text"],
      "indexFilterable": true,
      "indexSearchable": false
    },
    {
      "name": "meta_category",
      "dataType": ["text"],
      "indexFilterable": true,
      "indexSearchable": false
    },
    {
      "name": "meta_year",
      "dataType": ["int"],
      "indexFilterable": true,
      "indexRangeFilters": true
    }
  ]
}
~~~

Đây là ví dụ cấu hình theo schema REST; khi dùng Weaviate client mới, cấu hình collection có thể được biểu diễn bằng API client tương ứng. Các tham số và khả năng thay đổi schema phụ thuộc phiên bản Weaviate.

Tên collection/class thường viết theo PascalCase và tên property viết thường theo quy ước của Weaviate. Spring AI có default class name `SpringAiWeaviate`; nếu dùng collection khác, cấu hình `object-class` phải khớp với tên collection đã tạo.

## 3. Thiết kế property và kiểu dữ liệu

Property xác định dữ liệu nào được lưu cùng mỗi object. Cần chọn kiểu dữ liệu theo cách ứng dụng ghi và truy vấn.

| Kiểu dữ liệu | Trường hợp sử dụng |
|---|---|
| `text` | Nội dung, tiêu đề, tên danh mục |
| `int` | Số lượng, năm, cấp độ |
| `number` | Điểm số, giá trị thập phân |
| `boolean` | Cờ active, published |
| `date` | Thời điểm tạo, ngày hiệu lực |
| `uuid` | Định danh nghiệp vụ |
| `text[]` | Danh sách nhãn hoặc từ khóa |

Ví dụ metadata của một chunk:

~~~json
{
  "content": "Connection pool giúp tái sử dụng kết nối...",
  "meta_documentId": "database-guide",
  "meta_version": 4,
  "meta_language": "vi",
  "meta_isPublished": true
}
~~~

Trong thiết kế thực tế, hãy quyết định trước các metadata field cần filter. Không nên lưu mọi giá trị thành text: nếu cần lọc theo khoảng năm hoặc so sánh số, hãy dùng kiểu số phù hợp. Giá trị ghi từ Spring AI phải tương thích với kiểu property đã khai báo trong Weaviate.

### Index property cho filter và keyword search

Weaviate có inverted index cho các thao tác filter và keyword search. Các cấu hình thường gặp:

- `indexFilterable`: tạo index để lọc theo property.
- `indexSearchable`: tạo index phục vụ tìm kiếm văn bản trên property text.
- `indexRangeFilters`: hỗ trợ range filter cho các kiểu dữ liệu và phiên bản có hỗ trợ.

Không phải property nào cũng cần mọi loại index. Nội dung chunk dài có thể cần searchable cho keyword search; documentId hoặc tenant metadata thường cần filterable; các field chỉ dùng hiển thị có thể không cần index tìm kiếm.

Index giúp truy vấn nhanh hơn nhưng tiêu tốn bộ nhớ và dung lượng. Chỉ bật index theo workload thật thay vì đánh chỉ mục mọi field theo thói quen.

## 4. Chọn vectorizer: Weaviate tạo vector hay Spring AI tạo vector?

Weaviate có thể tích hợp model provider để tự vectorize property. Ngoài ra, ứng dụng có thể tạo embedding bên ngoài rồi gửi vector vào Weaviate; cách này thường được gọi là bring-your-own-vectors.

Với Spring AI `WeaviateVectorStore`, ứng dụng cung cấp một `EmbeddingModel`. Khi gọi `VectorStore.add(documents)`, Spring AI tạo embedding và gửi dữ liệu cùng vector đến Weaviate. Với mô hình này, collection nên được cấu hình để nhận vector do ứng dụng cung cấp, thường dùng vectorizer `none`.

Luồng Spring AI tạo embedding:

~~~mermaid
flowchart TD
    A["Document + metadata"] --> B["Spring AI EmbeddingModel"]
    B --> C["Embedding vector"]
    A --> D["WeaviateVectorStore"]
    C --> D
    D --> E["Weaviate collection"]
    F["Query text"] --> G["Spring AI EmbeddingModel"]
    G --> H["Query vector"]
    H --> I["Weaviate vector search"]
    E --> I
    I --> J["Document kết quả"]
~~~

Nếu bật vectorizer server-side trong khi ứng dụng cũng gửi vector, cần hiểu rõ hành vi của collection và adapter để tránh tạo embedding hai lần hoặc vector không nhất quán. Không cấu hình Weaviate dùng model A trong khi Spring AI dùng model B rồi giả định hai vector thuộc cùng một không gian.

Khi thay model embedding, cần kiểm tra dimensions, metric, named vector và khả năng tương thích của dữ liệu đã lưu. Nếu model mới tạo không gian embedding khác, nên tạo collection/version mới, nạp lại vector và chuyển truy vấn sau khi xác minh.

## 5. Một vector hay nhiều named vectors?

Một collection có thể dùng một vector mặc định hoặc nhiều named vectors. Named vectors cho phép cùng object có các embedding khác nhau, mỗi vector có vectorizer, nguồn property, index và cấu hình riêng.

Ví dụ một tài liệu có thể có:

- `title_vector`: embedding chỉ từ tiêu đề.
- `content_vector`: embedding từ nội dung.
- `title_country_vector`: embedding kết hợp tiêu đề và quốc gia.

Named vectors hữu ích khi một object cần được truy vấn theo nhiều góc nhìn. Tuy nhiên, ứng dụng phải xác định vector name trong thao tác ghi và truy vấn. Không phải mọi abstraction hoặc phiên bản adapter Spring AI đều phơi bày đầy đủ các tham số named-vector của Weaviate.

Với `WeaviateVectorStore`, hãy kiểm tra API và tùy chọn của đúng phiên bản trước khi thiết kế collection nhiều named vectors. Nếu adapter đang dùng chỉ thao tác với vector mặc định, có thể cần native Weaviate client hoặc một adapter riêng để chọn vector name.

## 6. Chọn vector index phù hợp

Weaviate hỗ trợ nhiều loại vector index, tùy phiên bản và cấu hình:

| Index | Đặc điểm | Khi cân nhắc |
|---|---|---|
| HNSW | ANN dựa trên graph, truy xuất nhanh trên tập lớn | Lựa chọn phổ biến cho phần lớn workload |
| Flat | So sánh tuyến tính, không cần graph ANN | Tập nhỏ hoặc tenant shard có ít object |
| Dynamic | Có thể chuyển từ Flat sang HNSW theo ngưỡng | Workload tăng dần; kiểm tra trạng thái tính năng trong phiên bản |
| HFresh | Index kiểu mới tối ưu cho một số workload | Chỉ chọn khi phiên bản và metric hỗ trợ |

HNSW thường là lựa chọn mặc định cho collection có nhiều object. Flat có thể phù hợp với collection hoặc tenant shard nhỏ vì chi phí duy trì graph có thể không đáng kể so với số lượng dữ liệu.

Dynamic và HFresh có yêu cầu phiên bản riêng. Không giả định mọi Weaviate Cloud cluster hoặc phiên bản self-hosted đều hỗ trợ chúng giống nhau.

### Các tham số HNSW

Một số tham số quan trọng:

| Tham số | Ý nghĩa | Đánh đổi |
|---|---|---|
| `maxConnections` | Số kết nối tối đa của một node trong graph | Cao hơn có thể tăng recall nhưng tốn RAM |
| `efConstruction` | Kích thước tập ứng viên khi xây graph | Cao hơn có thể cải thiện graph nhưng tăng thời gian ingest |
| `ef` | Kích thước tập tìm kiếm khi truy vấn | Cao hơn thường tăng recall và latency |
| `dynamicEfMin` / `dynamicEfMax` | Giới hạn cho dynamic ef nếu được hỗ trợ | Điều khiển chi phí tìm kiếm theo workload |

Không nên sao chép một bộ tham số HNSW từ môi trường khác mà không đo lại. Số chiều, số lượng vector, phân bố dữ liệu, metric và phần cứng đều ảnh hưởng kết quả.

## 7. Chọn distance metric và hiểu chiều điểm số

Weaviate hỗ trợ các distance metric như cosine, dot, l2-squared, hamming và manhattan, tùy loại index.

| Metric | Ý nghĩa | Giá trị tốt hơn |
|---|---|---|
| cosine | Khoảng cách góc, thường là 1 trừ cosine similarity | Thấp hơn |
| dot | Negative dot product | Thấp hơn |
| l2-squared | Bình phương Euclidean distance | Thấp hơn |
| hamming | Số chiều khác nhau của vector nhị phân | Thấp hơn |
| manhattan | Tổng khoảng cách tuyệt đối theo từng chiều | Thấp hơn |

Trong Weaviate, distance nhỏ hơn biểu thị hai vector gần nhau hơn. Với cosine, giá trị 0 thể hiện hai vector cùng hướng; giá trị có thể tiến tới 2 khi vector ngược hướng. Với dot, Weaviate dùng negative dot product để giữ quy ước distance thấp hơn là gần hơn.

Cấu hình metric phải phù hợp với cách EmbeddingModel tạo vector và cách ứng dụng mong đợi score. Đừng so sánh trực tiếp native distance của Weaviate với similarity score đã được adapter khác chuẩn hóa. Khi dùng Spring AI, kiểm tra cách adapter chuyển distance sang Document score và cách áp dụng similarity threshold trong phiên bản đang dùng.

## 8. Cấu hình Spring AI WeaviateVectorStore

Tài liệu Spring AI 2.1.0 cung cấp module tích hợp thủ công và starter auto-configuration.

Dependency cho tích hợp thủ công:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-weaviate-store</artifactId>
</dependency>
~~~

Starter cho Spring Boot auto-configuration:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-weaviate</artifactId>
</dependency>
~~~

Quản lý phiên bản Spring AI bằng BOM của dự án. Không trộn artifact name từ tài liệu của phiên bản cũ với starter của phiên bản mới.

Cấu hình kết nối bằng application.yml:

~~~yaml
spring:
  ai:
    vectorstore:
      weaviate:
        host: "@@WEAVIATE_HOST@@"
        scheme: https
        api-key: "@@WEAVIATE_API_KEY@@"
        object-class: KnowledgeChunk
        content-field-name: content
        meta-field-prefix: meta_
        consistency-level: QUORUM
        filter-field:
          documentId: text
          category: text
          year: number
    openai:
      api-key: "@@OPENAI_API_KEY@@"
~~~

Các property chính:

| Property | Ý nghĩa | Mặc định |
|---|---|---|
| `host` | Host của Weaviate server | `localhost:8080` |
| `scheme` | Giao thức kết nối | `http` |
| `api-key` | API key của Weaviate nếu cần | Rỗng |
| `object-class` | Collection/class lưu Document | `SpringAiWeaviate` |
| `content-field-name` | Tên property chứa nội dung | `content` |
| `meta-field-prefix` | Prefix cho metadata property | `meta_` |
| `consistency-level` | Mức consistency khi đọc/ghi | `ONE` |
| `filter-field.<name>` | Khai báo metadata field được phép filter và kiểu dữ liệu | Không có |

Các metadata filter field cần được khai báo đúng kiểu. Ví dụ `documentId` và `category` là text, `year` là number. Prefix metadata trong schema phải khớp `meta-field-prefix`. Với collection được tạo trước, hãy bảo đảm các property tương ứng đã tồn tại và kiểu dữ liệu tương thích.

API key Weaviate và API key của EmbeddingModel là hai credential riêng. Dùng secret manager hoặc environment variable; không commit key vào repository.

## 9. Khai báo metadata filter bằng builder

Spring AI cho phép dùng metadata filter portable. Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("Cách cấu hình database connection pool")
        .topK(5)
        .filterExpression(
                "category == 'database' && year >= 2024")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Hoặc tạo Filter.Expression bằng builder:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("category", "database"),
        b.gte("year", 2024)
).build();

SearchRequest request = SearchRequest.builder()
        .query("Cách cấu hình database connection pool")
        .topK(5)
        .filterExpression(filter)
        .build();
~~~

Spring AI chuyển portable filter expression thành Weaviate where filter. Các field được dùng trong filter cần được khai báo qua `filter-field` hoặc `filterMetadataFields` khi cấu hình thủ công. Nếu metadata field chưa đăng ký hoặc sai kiểu, truy vấn có thể lỗi hoặc không hoạt động như mong muốn.

Không ghép trực tiếp filter string từ dữ liệu người dùng. Với tenant ID hoặc phạm vi quyền truy cập, backend phải lấy giá trị từ security context và tạo filter bằng builder.

## 10. Cấu hình thủ công và native client

Khi cần tự kiểm soát client hoặc filter field, có thể tạo `WeaviateVectorStore` bằng builder. Ví dụ khái niệm theo API Spring AI:

~~~java
@Bean
VectorStore vectorStore(
        WeaviateClient weaviateClient,
        EmbeddingModel embeddingModel) {

    return WeaviateVectorStore.builder(weaviateClient, embeddingModel)
            .consistencyLevel(ConsistentLevel.QUORUM)
            .filterMetadataFields(List.of(
                    MetadataField.text("documentId"),
                    MetadataField.text("category"),
                    MetadataField.number("year")))
            .build();
}
~~~

Đoạn code thể hiện cách cấu hình filter field và consistency level; constructor và package import cần lấy theo artifact Spring AI và Weaviate Java client tương thích trong dự án.

Nếu cần tính năng Weaviate chưa được biểu diễn trong `VectorStore`, adapter cung cấp `getNativeClient()` để lấy `WeaviateClient` khi có. Có thể dùng native client cho thao tác quản trị collection, tenant, named vectors hoặc tính năng riêng của server.

Giữ native client trong một lớp tích hợp riêng. Các service nghiệp vụ nên phụ thuộc vào abstraction nội bộ hoặc `VectorStore` để tránh ràng buộc toàn ứng dụng vào API của Weaviate.

## 11. Multi-tenancy và phân vùng dữ liệu

Weaviate hỗ trợ multi-tenancy ở cấp collection. Khi bật, mỗi tenant được lưu trong shard riêng và dữ liệu của tenant này không hiển thị trong tenant khác. Đây là lựa chọn phù hợp cho ứng dụng SaaS có nhiều khách hàng.

Một số điểm cần nhớ:

- Multi-tenancy phải được bật khi tạo collection; đây là thiết lập không thể tùy ý bật sau khi đã có collection.
- Mỗi thao tác đọc, tìm kiếm, cập nhật hoặc xóa trên collection multi-tenant cần xác định tenant.
- Tên tenant nên được backend quản lý và chuẩn hóa.
- `autoTenantCreation` có thể giúp ingestion tự tạo tenant nhưng cần kiểm soát lỗi chính tả và tên tenant ngoài dự kiến.
- Trạng thái tenant như ACTIVE và INACTIVE phụ thuộc phiên bản Weaviate; từ v1.26, tên HOT/COLD được đổi thành ACTIVE/INACTIVE.

Spring AI `WeaviateVectorStore` generic có thể không phơi bày đầy đủ mọi tham số tenant-specific của Weaviate. Trước khi dùng multi-tenancy, hãy kiểm tra adapter version. Nếu đường API chung không truyền tenant cho truy vấn, dùng native client hoặc adapter riêng; không bỏ tenant scope rồi hy vọng metadata filter thay thế được cơ chế cô lập shard.

## 12. Quản lý thay đổi schema và vòng đời collection

Schema là hợp đồng giữa ứng dụng và kho dữ liệu. Một số thay đổi có thể bổ sung dần, trong khi thay đổi kiểu dữ liệu, vectorizer hoặc cấu hình vector có thể bị giới hạn theo phiên bản Weaviate.

Trước khi thay schema:

1. Kiểm tra property nào được phép thêm hoặc thay đổi.
2. Xác định collection hiện tại có dữ liệu production hay không.
3. Tạo collection/version mới nếu cần thay đổi cấu trúc không tương thích.
4. Nạp dữ liệu và vector mới vào collection đích.
5. Kiểm tra số lượng object, metadata, dimensions và truy vấn mẫu.
6. Chuyển ứng dụng sang collection mới hoặc alias phù hợp.
7. Giữ phương án rollback và chỉ xóa collection cũ sau khi hết thời gian phục hồi.

Không dùng thao tác xóa và tạo lại collection để sửa lỗi schema khi dữ liệu cần được giữ. Collection có thể chứa toàn bộ vector đã tốn chi phí embedding; cần có backup/export hoặc quy trình reindex trước khi thay đổi phá hủy.

## 13. Hiệu năng và khả năng vận hành

Cấu hình schema và index ảnh hưởng trực tiếp đến ingest, search và chi phí.

| Quyết định | Tác động cần theo dõi |
|---|---|
| HNSW parameters | Recall, latency, RAM và thời gian build |
| Distance metric | Chất lượng xếp hạng và khả năng dùng index |
| Property indexes | Tốc độ filter/keyword và dung lượng inverted index |
| Named vectors | Số vector index trên mỗi object và chi phí lưu |
| Multi-tenancy | Số shard, trạng thái tenant và chi phí vận hành |
| Replication | Availability, consistency và tài nguyên cluster |
| Batch ingestion | Throughput, memory, retry và lỗi từng object |

Với HNSW, tăng tham số tìm kiếm thường cải thiện recall nhưng tăng latency. Tăng mức kết nối hoặc tham số xây graph có thể tăng chất lượng index nhưng cần thêm RAM và thời gian ingest.

Theo dõi ít nhất:

- Số object và số vector theo collection/tenant.
- Tỷ lệ lỗi batch insert và thời gian retry.
- Latency p50/p95 của truy vấn.
- Recall@k trên tập truy vấn đánh giá.
- RAM, dung lượng index và tốc độ tăng dữ liệu.
- Lỗi xác thực, timeout và consistency.
- Trạng thái collection, shard và tenant.

## 14. Lỗi thường gặp

**Collection name không khớp object-class.** Spring AI ghi vào class mặc định trong khi ứng dụng tạo collection tên khác. Đồng bộ `object-class` và tên collection thực tế.

**Property không tồn tại hoặc sai kiểu.** Metadata được gửi dưới dạng number nhưng schema khai báo text. Chuẩn hóa metadata schema và kiểm tra trước ingestion.

**Filter field chưa được khai báo.** Spring AI không có metadata field type tương ứng hoặc property chưa filterable. Đăng ký field trong cấu hình adapter và schema Weaviate.

**Vectorizer bị cấu hình trùng.** Spring AI tạo embedding nhưng collection cũng bật vectorizer không phù hợp. Chọn rõ mô hình BYOV hoặc vectorizer server-side và kiểm tra luồng thực tế.

**Dimensions không khớp.** EmbeddingModel đổi model hoặc số chiều nhưng collection/index vẫn giữ cấu hình cũ. Tạo collection/version mới và re-embed khi cần.

**Metric không phù hợp.** Model hoặc ứng dụng giả định cosine similarity trong khi Weaviate trả native distance. Xác minh metric và quy ước score trước khi đặt threshold.

**Multi-tenancy không truyền tenant.** Collection yêu cầu tenant nhưng adapter không truyền tenant trong truy vấn. Dùng native client/adapter có hỗ trợ và kiểm thử tenant isolation.

**Tạo quá nhiều property index.** Index mọi field làm tăng dung lượng và chi phí cập nhật. Chỉ index field thật sự dùng trong filter hoặc keyword search.

**Dùng cấu hình schema cũ với client mới.** Weaviate thay đổi API collection và client library theo phiên bản. Đối chiếu tài liệu server/client tương thích, tránh sao chép code từ phiên bản khác.

## 15. Checklist trước khi đưa Weaviate vào production

- [ ] Đã chọn tên collection và property theo quy ước.
- [ ] Schema khai báo đầy đủ kiểu dữ liệu cho nội dung và metadata.
- [ ] Đã xác định property nào cần indexFilterable và indexSearchable.
- [ ] Đã chọn rõ vectorizer server-side hay bring-your-own-vectors.
- [ ] EmbeddingModel, dimensions và metric tương thích với collection.
- [ ] Đã chọn vector index phù hợp quy mô và workload.
- [ ] HNSW parameters được benchmark thay vì sao chép mặc định.
- [ ] Spring AI object-class, content-field-name và meta-field-prefix khớp schema.
- [ ] Các filter field đã được khai báo đúng kiểu ở adapter và Weaviate.
- [ ] Đã xác minh adapter có hỗ trợ named vectors và multi-tenancy cần thiết.
- [ ] API key được lưu an toàn và TLS được bật khi kết nối qua mạng.
- [ ] Có quy trình migration, reindex, backup và rollback.
- [ ] Đã chạy thử ghi, tìm kiếm, filter và xóa bằng credentials production-like.
- [ ] Đã đo Recall@k, latency, throughput và tài nguyên trước khi chuyển traffic.

Weaviate schema là hợp đồng giữa dữ liệu ứng dụng và vector index. Hãy thiết kế property theo nhu cầu filter/search, chọn vectorizer phù hợp với EmbeddingModel, và đặt metric/index dựa trên benchmark. Spring AI giúp tích hợp qua `WeaviateVectorStore`, nhưng collection, named vectors, multi-tenancy và các tính năng đặc thù vẫn cần được kiểm tra theo phiên bản Weaviate và adapter đang chạy.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Weaviate VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/weaviate.html)
- [Weaviate — Collection Definition](https://docs.weaviate.io/weaviate/config-refs/collections)
- [Weaviate — Vectorizer and Vector Index Configuration](https://docs.weaviate.io/weaviate/manage-collections/vector-config)
- [Weaviate — Vector Index](https://docs.weaviate.io/weaviate/config-refs/indexing/vector-index)
- [Weaviate — Distance Metrics](https://docs.weaviate.io/weaviate/config-refs/distances)
- [Weaviate — Multi-tenancy Operations](https://docs.weaviate.io/weaviate/manage-collections/multi-tenancy)
