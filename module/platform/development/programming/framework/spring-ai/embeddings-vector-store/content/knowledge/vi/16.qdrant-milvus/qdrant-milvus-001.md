# Mô hình collection và sự khác nhau giữa Qdrant với Milvus

Qdrant và Milvus đều tổ chức dữ liệu tìm kiếm vector theo collection, nhưng cấu trúc bên trong collection của hai hệ thống khác nhau. Qdrant tập trung vào point: mỗi point có ID, vector và payload metadata tùy chọn. Milvus tổ chức collection theo schema: mỗi entity tuân theo các field đã khai báo, thường gồm primary key, vector field và scalar fields. Sự khác biệt này ảnh hưởng đến cách thiết kế metadata, phân vùng dữ liệu, index, truy vấn và tích hợp với Spring AI.

Hiểu đúng mô hình collection giúp chọn database phù hợp với cấu trúc dữ liệu và workload. Nếu chỉ nhìn thấy cùng tên collection hoặc cùng API VectorStore, ta dễ cho rằng hai hệ thống có thể thay thế trực tiếp mà không cần thay đổi schema hay cách vận hành. Thực tế, Spring AI thống nhất một phần thao tác ở tầng Java; các khả năng chuyên biệt vẫn phụ thuộc Qdrant hoặc Milvus.

Sau bài học, bạn có thể:

- Giải thích collection, point, vector và payload trong Qdrant.
- Giải thích collection, schema, entity, field, partition, shard và segment trong Milvus.
- So sánh cách hai hệ thống mô hình hóa vector và metadata.
- Phân biệt partition, shard và segment trong từng kiến trúc.
- Hiểu cách index và filter tác động đến tìm kiếm.
- Cấu hình QdrantVectorStore hoặc MilvusVectorStore trong Spring AI.
- Chọn mô hình phù hợp với dữ liệu, truy vấn và yêu cầu vận hành.

## 1. Collection là đơn vị tổ chức dữ liệu tìm kiếm

Collection là một nhóm dữ liệu mà ứng dụng truy vấn bằng vector similarity search. Collection thường xác định hoặc ràng buộc cấu hình vector, metric, schema và cách dữ liệu được phân phối.

Một ứng dụng quản lý tri thức có thể tạo collection knowledge_articles để lưu các chunk tài liệu. Mỗi chunk cần có:

- Nội dung văn bản.
- Vector embedding được tạo từ nội dung.
- ID ổn định để cập nhật hoặc xóa.
- Metadata như tenant, source, loại tài liệu, phiên bản và quyền truy cập.

Qdrant và Milvus đều có thể lưu những thông tin này. Điểm khác biệt nằm ở cách mô tả bản ghi và cách quản lý các thuộc tính.

~~~mermaid
flowchart TD
    A[Document / chunk] --> B[EmbeddingModel]
    B --> C[Vector]
    A --> D[ID và metadata]
    C --> E[Vector database]
    D --> E
    E --> F[Similarity search + filter]
    F --> G[Document kết quả]
    subgraph Q[Qdrant]
        E1[Collection]
        E2[Point = ID + vector(s) + payload]
        E1 --> E2
    end
    subgraph M[Milvus]
        M1[Collection]
        M2[Schema]
        M3[Entity = primary key + fields]
        M1 --> M2 --> M3
    end
    E -. mô hình dữ liệu .-> E1
    E -. mô hình dữ liệu .-> M1
~~~

Collection không có cùng một cấu trúc vật lý ở mọi vector database. Khi thiết kế, cần phân biệt khái niệm logic của ứng dụng với cách backend lưu và truy vấn dữ liệu.

## 2. Mô hình dữ liệu của Qdrant

### 2.1. Collection và point

Trong Qdrant, collection là tập hợp có tên gồm các point có thể tìm kiếm cùng nhau. Point là đơn vị dữ liệu cơ bản, gồm:

- id: định danh point, có thể là số nguyên không dấu 64-bit hoặc UUID.
- vector: một hoặc nhiều vector đã được cấu hình trong collection.
- payload: metadata có cấu trúc, là tùy chọn.

Một point đại diện cho một đối tượng tìm kiếm, chẳng hạn một chunk tài liệu, một sản phẩm hoặc một hình ảnh. Qdrant không yêu cầu mỗi point phải chứa toàn bộ nội dung gốc; payload có thể lưu nội dung hoặc chỉ lưu metadata và tham chiếu về nguồn bên ngoài.

Ví dụ point:

~~~json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "vector": [0.12, -0.31, 0.08, 0.44],
  "payload": {
    "tenant_id": "tenant-42",
    "source_id": "policy-001",
    "chunk_index": 3,
    "content": "Quản trị viên có thể thu hồi quyền truy cập..."
  }
}
~~~

Đây là ví dụ minh họa với vector bốn chiều. Trong ứng dụng thực tế, kích thước vector phải khớp cấu hình collection và EmbeddingModel.

### 2.2. Cấu hình vector ở cấp collection

Khi tạo collection, Qdrant xác định cấu hình vector như kích thước và distance metric. Với collection dùng một vector không đặt tên, cấu hình có dạng:

~~~json
{
  "vectors": {
    "size": 768,
    "distance": "Cosine"
  }
}
~~~

Các metric phổ biến gồm:

- Cosine: so sánh hướng vector; thường dùng cho embedding văn bản.
- Dot: tích vô hướng.
- Euclid: khoảng cách Euclidean.
- Manhattan: khoảng cách L1.

Các vector trong cùng một vector space phải tuân theo kích thước và metric đã cấu hình. Không ghi vector từ model khác kích thước vào cùng vector field chỉ vì cả hai đều là mảng số.

### 2.3. Named vectors

Qdrant cho phép một point chứa nhiều vector có tên khác nhau. Mỗi named vector có thể có kích thước, metric và loại vector riêng. Ví dụ một point có thể chứa:

- text: dense vector từ nội dung văn bản.
- image: dense vector từ hình ảnh.
- text_sparse: sparse vector cho lexical retrieval.

~~~json
{
  "vectors": {
    "text": {
      "size": 768,
      "distance": "Cosine"
    },
    "image": {
      "size": 1024,
      "distance": "Dot"
    }
  },
  "sparse_vectors": {
    "text_sparse": {}
  }
}
~~~

Named vectors hữu ích khi một đối tượng có nhiều cách biểu diễn. Ví dụ sản phẩm có vector văn bản và vector hình ảnh nhưng vẫn dùng chung ID và payload mô tả sản phẩm. Qdrant cũng hỗ trợ dense, sparse và multivector; mỗi loại có yêu cầu cấu hình và cách tìm kiếm riêng.

Khi truy vấn named vector, request cần chỉ rõ vector space sẽ dùng. Nếu collection có nhiều vector nhưng ứng dụng không chỉ định đúng tên vector, truy vấn có thể không chạy theo representation mong muốn.

### 2.4. Payload và payload index

Payload là metadata gắn với point. Payload có thể chứa chuỗi, số, boolean, mảng và object lồng nhau. Ứng dụng dùng payload để lọc, hiển thị hoặc truy vết nguồn.

Ví dụ:

~~~json
{
  "tenant_id": "tenant-42",
  "document_type": "policy",
  "status": "published",
  "year": 2025,
  "tags": ["security", "access-control"]
}
~~~

Qdrant cho phép tạo payload index cho từng field được dùng trong filter. Index này giúp tăng tốc lọc và hỗ trợ query planner ước lượng số point thỏa điều kiện. Không cần index tất cả payload field: index làm tăng bộ nhớ, dung lượng lưu trữ và chi phí cập nhật. Ưu tiên field thường được filter và có khả năng thu hẹp tập kết quả đáng kể.

Ví dụ tạo payload index cho tenant_id:

~~~json
{
  "field_name": "tenant_id",
  "field_schema": "keyword"
}
~~~

Payload filter và payload index là hai khái niệm khác nhau. Filter là điều kiện truy vấn; index là cấu trúc hỗ trợ thực hiện điều kiện đó hiệu quả hơn.

## 3. Mô hình dữ liệu của Milvus

### 3.1. Collection và schema

Milvus tổ chức collection theo schema. Có thể hình dung collection giống một bảng: mỗi entity là một hàng, mỗi field là một cột. Schema định nghĩa các field và kiểu dữ liệu mà entity phải tuân theo.

Một collection thường có:

- Primary key field để nhận diện entity.
- Ít nhất một vector field để thực hiện vector search.
- Scalar fields để lưu metadata như tenant, loại tài liệu, trạng thái hoặc ngày tạo.
- Có thể có JSON field hoặc dynamic field nếu cần metadata linh hoạt.

Ví dụ schema logic cho một collection tài liệu:

| Field | Kiểu dữ liệu | Vai trò |
|---|---|---|
| id | INT64 hoặc VARCHAR | Primary key |
| embedding | FLOAT_VECTOR | Vector embedding của chunk |
| tenant_id | VARCHAR | Phân vùng logic và lọc tenant |
| source_id | VARCHAR | Tham chiếu tài liệu gốc |
| chunk_index | INT64 | Vị trí chunk trong tài liệu |
| status | VARCHAR | Trạng thái tài liệu |
| content | VARCHAR hoặc TEXT theo phiên bản | Nội dung chunk nếu lưu trong Milvus |

Kiểu field, giới hạn độ dài và khả năng index phải tuân theo phiên bản Milvus đang triển khai. Không nên sao chép schema ví dụ mà bỏ qua giới hạn dữ liệu thực tế.

### 3.2. Entity và field

Entity là một bản ghi trong collection. Khác với Qdrant payload linh hoạt, các field schema-defined của Milvus có tên và kiểu dữ liệu được khai báo trước. Mọi entity phải đáp ứng schema khi insert.

Điều này có lợi khi ứng dụng cần dữ liệu có cấu trúc ổn định, kiểu field rõ ràng và scalar index cho các điều kiện lọc thường xuyên. Đổi lại, khi thêm metadata field mới, nhóm phát triển cần xem xét thay đổi schema và quy trình migration.

### 3.3. Dynamic field và JSON field

Milvus hỗ trợ dynamic field để nhận các thuộc tính không khai báo trong schema. Khi bật, các field chưa định nghĩa được lưu trong một JSON field nội bộ có tên $meta.

Ví dụ schema chỉ khai báo id và embedding, nhưng entity có thêm department và category. Nếu dynamic field được bật, các thuộc tính này có thể được lưu trong $meta.

Dynamic field phù hợp với metadata tùy chọn hoặc thay đổi theo loại entity. Những field quan trọng, được dùng thường xuyên trong filter, vẫn nên được khai báo rõ trong schema và tạo scalar index khi phù hợp.

JSON field là field được khai báo tường minh trong schema. Nó phù hợp khi một nhóm thuộc tính có cấu trúc lồng nhau. Dynamic field và JSON field không đồng nghĩa: dynamic field tự gom các field chưa khai báo vào $meta, còn JSON field là một field cụ thể do ứng dụng thiết kế.

## 4. Partition, shard và segment trong Milvus

Ba khái niệm này phục vụ những mục đích khác nhau và không nên dùng thay thế cho nhau.

### 4.1. Partition

Partition là một phần dữ liệu thuộc collection, dùng chung schema với collection cha. Ứng dụng có thể giới hạn search/query trong một hoặc nhiều partition để giảm phạm vi tìm kiếm.

Milvus tạo partition mặc định _default. Nếu không quản lý partition riêng, entity được ghi vào partition mặc định. Với partition thủ công, ứng dụng có thể chia dữ liệu theo thời gian, khu vực hoặc nhóm nghiệp vụ. Số partition thủ công có giới hạn theo phiên bản; tài liệu hiện hành mô tả tối đa 1.024 partition trong một collection.

Partition key cho phép chọn một scalar field để Milvus phân phối entity vào các partition dựa trên giá trị field. Khi search có filter theo partition key, Milvus có thể thu hẹp phạm vi partition cần truy vấn. Đây là một lựa chọn cho multi-tenancy, nhưng không thay thế kiểm tra quyền truy cập ở tầng ứng dụng.

### 4.2. Shard

Shard là lát cắt ngang dùng để phân phối luồng ghi và công việc trên các node. Trong Milvus, shard gắn với data input channel; tăng số shard có thể giúp tận dụng nhiều Streaming Node và tăng khả năng xử lý ghi song song.

Shard không phải một nhóm dữ liệu mà người dùng chọn để filter như partition. Số shard thường được xác định khi tạo collection dựa trên throughput, dung lượng và topology triển khai.

### 4.3. Segment

Segment là đơn vị tổ chức dữ liệu bên trong collection. Milvus có growing segment cho dữ liệu đang nhận ghi và sealed segment cho dữ liệu đã được đóng để xử lý lịch sử. Khi growing segment đạt ngưỡng, dữ liệu có thể được flush/seal, index được xây dựng và segment được chuyển giao cho các Query Node để phục vụ truy vấn.

Segment là chi tiết lifecycle và vận hành nội bộ. Ứng dụng thông thường không thiết kế metadata nghiệp vụ dựa trên segment ID.

~~~mermaid
flowchart TD
    A[Database] --> B[Collection]
    B --> C[Schema: fields]
    B --> D[Partition A]
    B --> E[Partition B]
    D --> F[Entities]
    E --> G[Entities]
    F --> H[Growing / Sealed segments]
    G --> I[Growing / Sealed segments]
    B -. phân phối ingest .-> J[Shards / channels]
~~~

Partition giúp tổ chức và giới hạn phạm vi dữ liệu; shard phân phối tải; segment phục vụ lưu trữ, index và truy vấn nội bộ.

## 5. Sharding và replication trong Qdrant

Qdrant phân phối point của collection qua các shard. Khi tạo collection, có thể cấu hình shard_number. Trong cluster, shard được phân bố trên các node. Replica là bản sao của shard để tăng khả năng chịu lỗi và có thể hỗ trợ throughput đọc.

Hai tham số cần phân biệt:

- shard_number: số shard logic mà collection được chia.
- replication_factor: số bản sao shard được duy trì trong cluster.

Replication factor bằng 1 nghĩa là không có bản sao bổ sung. Tăng replication factor làm tăng dung lượng cần thiết. Hành vi thay đổi replication factor sau khi tạo collection còn phụ thuộc cách triển khai: Qdrant Cloud có cơ chế tự cân bằng/điều chỉnh, trong khi self-hosted có thể cần thao tác shard replica thủ công.

Qdrant dùng Raft để đồng bộ topology cluster và cấu trúc collection. Việc bật cluster mode không tự động đồng nghĩa dữ liệu đã được replicate; cần cấu hình và kiểm tra shard placement, replica và trạng thái cluster.

Với multi-tenancy, Qdrant có thể dùng payload filter, tenant payload index hoặc custom shard key. Chỉ nên dùng custom sharding khi đặc tính tenant và truy vấn phù hợp; tạo shard riêng cho quá nhiều tenant nhỏ có thể làm tăng chi phí quản lý.

## 6. Index và tìm kiếm trong hai hệ thống

### 6.1. Qdrant

Qdrant kết hợp vector index với payload index:

- Vector index như HNSW giúp tìm nearest neighbors.
- Payload index giúp thực thi filter trên metadata.
- Sparse vector index phục vụ tìm kiếm sparse.
- Quantization có thể giảm chi phí lưu trữ và tìm kiếm vector.

Một collection không nhất thiết lập chỉ mục mọi point ngay lập tức. Optimizer có thể tạo index segment khi dữ liệu đạt ngưỡng. Vì vậy, một số count như points_count và indexed_vectors_count là số liệu nội bộ mang tính xấp xỉ và không nên dùng thay cho count API chính xác.

### 6.2. Milvus

Milvus cho phép tạo vector index theo loại vector và metric. Các loại index phổ biến gồm FLAT, IVF_FLAT, IVF_SQ8, IVF_PQ, HNSW và DISKANN, tùy phiên bản và loại vector. Milvus cũng hỗ trợ scalar index để tăng tốc filter trên field không phải vector.

Sau khi tạo index, collection/partition cần được load theo cơ chế của Milvus trước khi search. Việc load và phân phối segment ảnh hưởng bộ nhớ, tài nguyên query node và độ trễ truy vấn. Cần đưa index build, load/release và compaction vào kế hoạch vận hành.

### 6.3. Filter

Qdrant dùng payload filter trên các key trong payload. Milvus dùng filter expression trên scalar field, JSON field hoặc dynamic field. Hai cú pháp filter không giống nhau và semantics của một số kiểu dữ liệu có thể khác.

Ví dụ điều kiện logic:

    tenant_id = 'tenant-42' AND status = 'published'

Trong Qdrant, điều kiện được biểu diễn bằng filter object với các clause như must, should, must_not. Trong Milvus, điều kiện thường được biểu diễn bằng expression trên field, ví dụ tenant_id == "tenant-42" and status == "published".

Không nối trực tiếp input người dùng vào filter string. Tenant và quyền truy cập phải lấy từ security context đã xác thực ở server.

## 7. So sánh mô hình collection

| Khía cạnh | Qdrant | Milvus |
|---|---|---|
| Đơn vị dữ liệu | Point | Entity |
| Cấu trúc bản ghi | ID + vector(s) + payload tùy chọn | Primary key + fields theo schema |
| Metadata | Payload linh hoạt, có thể lồng nhau | Scalar fields, JSON field hoặc dynamic $meta |
| Vector | Một hoặc nhiều named vectors; dense, sparse, multivector | Một hoặc nhiều vector fields được khai báo trong schema |
| Metric | Cấu hình theo vector space | Chọn metric phù hợp với vector field/index |
| Phân vùng logic | Collection, payload filter, tenant index hoặc shard key | Partition và partition key |
| Phân phối dữ liệu | Collection shards và shard replicas | Shards/data channels, partitions và segments |
| Index metadata | Payload index theo field | Scalar index và JSON indexing tùy field |
| Index vector | HNSW, sparse index và quantization | FLAT, IVF, HNSW, DISKANN và loại khác tùy phiên bản |
| Trạng thái truy vấn | Tìm kiếm trên collection, filter theo payload | Collection/partition cần load; consistency level có thể điều chỉnh |
| Tính linh hoạt schema | Payload linh hoạt, vector schema khai báo ở collection | Schema-first, có dynamic field cho metadata thay đổi |

Hai hệ thống đều có thể phục vụ semantic search và hybrid retrieval. Bảng so sánh mô tả mô hình khái niệm; khả năng cụ thể còn phụ thuộc phiên bản server, client và Spring AI integration.

## 8. Ví dụ cấu hình Spring AI với Qdrant

Spring AI cung cấp starter riêng cho Qdrant:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-qdrant</artifactId>
</dependency>
~~~

Ví dụ cấu hình:

~~~yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: localhost
        port: 6334
        collection-name: knowledge_chunks
        initialize-schema: false
~~~

Port 6334 là cổng gRPC thường dùng trong cấu hình Qdrant. Hãy kiểm tra endpoint và TLS theo môi trường triển khai. Nên tạo collection trước với dimensions, metric và named vectors phù hợp. Nếu collection chưa tồn tại, QdrantVectorStore có thể thử tạo collection dựa trên cấu hình dimensions hoặc EmbeddingModel; mặc định similarity được dùng trong hướng dẫn Spring AI là Cosine.

Schema initialization của Spring AI phải được bật tường minh nếu muốn integration tạo collection. Trong production, nên quản lý collection bằng migration/deployment step riêng để kiểm soát vector configuration và payload index.

## 9. Ví dụ cấu hình Spring AI với Milvus

Spring AI cung cấp starter riêng cho Milvus:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-milvus</artifactId>
</dependency>
~~~

Ví dụ cấu hình:

~~~yaml
spring:
  ai:
    vectorstore:
      milvus:
        client:
          host: localhost
          port: 19530
          username: root
        databaseName: default
        collectionName: knowledge_chunks
        embeddingDimension: 1536
        indexType: IVF_FLAT
        metricType: COSINE
        initializeSchema: false
~~~

Port 19530 là cổng gRPC thường dùng của Milvus. embeddingDimension phải khớp EmbeddingModel và vector field trong schema. indexType và metricType phải tương thích với phiên bản Milvus, kiểu vector và mục tiêu truy vấn.

Schema initialization cũng phải được bật tường minh. Nếu collection có schema tùy chỉnh với scalar field, partition hoặc nhiều vector field, hãy tạo và quản lý schema bằng native Milvus client hoặc quy trình triển khai phù hợp rồi cấu hình Spring AI trỏ đúng collection.

## 10. Cùng một VectorStore API, khác backend capabilities

Ở tầng Java, cả hai integration đều cung cấp VectorStore. Ứng dụng có thể dùng chung các thao tác cơ bản:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeService {

    private final VectorStore vectorStore;

    public KnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index(String sourceId, String tenantId, String text) {
        Document document = new Document(
            text,
            Map.of(
                "source_id", sourceId,
                "tenant_id", tenantId,
                "document_type", "policy"
            )
        );
        vectorStore.add(List.of(document));
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression("tenant_id == 'tenant-42'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Ví dụ dùng tenant-42 để minh họa. Trong ứng dụng thật, tenant phải lấy từ security context; không hard-code hoặc nhận tenant do client tự khai báo.

API chung giúp mã nghiệp vụ không phụ thuộc trực tiếp vào request object của database. Tuy nhiên, một VectorStore chung không tự bộc lộ tất cả khả năng native như Qdrant named vector, custom shard key, Milvus partition key, partition load hoặc consistency level.

Khi cần tính năng riêng, Spring AI integration có thể cung cấp native client thông qua getNativeClient() tùy implementation. Qdrant dùng client gRPC của Qdrant; Milvus dùng MilvusServiceClient. Hãy đặt thao tác native sau một adapter riêng để phần phụ thuộc backend không lan rộng khắp service.

Nếu cùng ứng dụng cấu hình cả QdrantVectorStore và MilvusVectorStore, cần đặt tên bean hoặc dùng @Qualifier để tránh inject nhầm hoặc gặp lỗi nhiều bean cùng kiểu VectorStore.

## 11. Chọn collection và phân vùng theo dữ liệu

Không nên tạo collection riêng cho mọi tài liệu hoặc mọi tenant một cách máy móc. Số collection, partition, shard và index đều có chi phí quản lý.

### 11.1. Khi nào tách collection?

Tách collection khi các tập dữ liệu có khác biệt rõ về:

- Embedding model hoặc số chiều.
- Metric hoặc vector schema.
- Quyền quản trị và vòng đời dữ liệu.
- Workload, SLA hoặc chính sách lưu trữ.
- Khả năng cô lập cần thiết.

Nếu chỉ khác một vài metadata như tenant, status hoặc source type, filter hoặc cơ chế multi-tenancy có thể phù hợp hơn việc tạo hàng nghìn collection.

### 11.2. Qdrant

Một collection có thể chứa nhiều point và payload của nhiều tenant. Dùng payload filter và payload index để giới hạn truy vấn. Với workload multi-tenant đặc thù, Qdrant còn có tenant index và custom sharding; cần đánh giá cardinality tenant, mức cô lập và cách triển khai cluster.

### 11.3. Milvus

Một collection có thể dùng scalar field làm partition key để nhóm entity theo tenant hoặc thuộc tính khác. Khi query có điều kiện theo partition key, Milvus có thể thu hẹp phạm vi partition. Partition thủ công hữu ích với tập nhóm nhỏ, ổn định; không tạo partition riêng cho mỗi tenant nếu số tenant có thể tăng rất lớn.

Partition key là tối ưu hóa phạm vi tìm kiếm. Ứng dụng vẫn phải kiểm tra quyền truy cập và áp dụng filter chính xác.

## 12. Consistency và khả năng nhìn thấy dữ liệu mới

Milvus cung cấp các consistency level gồm Strong, Bounded Staleness, Session và Eventually. Mức mặc định hiện hành là Bounded Staleness. Ứng dụng có thể chọn mức phù hợp theo nhu cầu đọc dữ liệu vừa ghi và latency.

- Strong: ưu tiên đọc được dữ liệu mới nhất, thường có chi phí latency cao hơn.
- Bounded Staleness: chấp nhận một khoảng trễ có giới hạn.
- Session: cung cấp đảm bảo phù hợp trong phạm vi session.
- Eventually: ưu tiên hiệu năng và cho phép độ trễ đồng bộ lớn hơn.

Đừng giả định rằng insert xong thì mọi truy vấn trên mọi replica đều nhìn thấy dữ liệu ngay lập tức với cùng semantics. Nếu nghiệp vụ cần read-after-write, hãy xác định consistency level và kiểm thử trên phiên bản Milvus đang dùng.

Qdrant có cơ chế WAL, replica và các tham số read/write consistency riêng. Không nên ánh xạ tên consistency của Milvus sang một cấu hình Qdrant tương đương một-một. Cần đọc semantics của từng API và deployment.

## 13. Quy trình thiết kế collection

Trước khi tạo collection, hãy thực hiện các bước:

1. Xác định đơn vị tìm kiếm: tài liệu, chunk, sản phẩm hay đối tượng khác.
2. Chọn ID ổn định và quy tắc cập nhật/xóa.
3. Chốt EmbeddingModel, dimensions, loại vector và metric.
4. Liệt kê metadata cần filter, sort, hiển thị và phân quyền.
5. Chọn cấu trúc payload của Qdrant hoặc schema fields của Milvus.
6. Xác định có cần named vectors, nhiều vector fields hoặc sparse vector không.
7. Chọn collection boundary, partition, shard và replication theo workload.
8. Chọn vector index và metadata/scalar index.
9. Tạo collection và kiểm tra schema/index trước khi ingestion quy mô lớn.
10. Benchmark ingestion, search, filter, update và delete.
11. Kiểm tra backup, restore, migration và tenant isolation.

Một thay đổi embedding model hoặc dimensions thường cần chiến lược migration. Qdrant có thể dùng named vector mới để chạy song song trong một collection nếu schema phù hợp; Milvus cần thay đổi schema/index hoặc tạo collection mới tùy khả năng version. Không ghi vector mới đè vào field cũ khi dimensions hoặc metric không tương thích.

## 14. Đánh giá Qdrant và Milvus theo workload

Không có một hệ thống thắng trong mọi trường hợp. Hãy chạy benchmark với cùng dữ liệu, model, dimensions, filter và tập query.

| Tiêu chí | Câu hỏi cần đo |
|---|---|
| Ingestion throughput | Bao nhiêu point/entity mỗi giây? |
| Search latency | p50/p95/p99 với topK thực tế là bao nhiêu? |
| Recall@K | ANN có tìm được tài liệu liên quan như exact baseline không? |
| Filter performance | Filter tenant, status, time và kết hợp nhiều field có ảnh hưởng thế nào? |
| Update/delete | Upsert và xóa point/entity có làm tăng latency hoặc tạo backlog không? |
| Resource usage | RAM, CPU, disk, network và index size? |
| Scale-out | Thêm node/shard có cải thiện throughput và latency không? |
| Operations | Backup, restore, reindex, compaction và upgrade mất bao lâu? |
| Isolation | Truy vấn của tenant này có thể đọc dữ liệu tenant khác không? |

Với Qdrant, đo ảnh hưởng của payload index, HNSW, quantization, shard và replica. Với Milvus, đo vector/scalar index, partition key, load state, segment compaction và consistency level. So sánh kết quả cuối cùng theo SLA và chi phí vận hành, không chỉ theo tốc độ truy vấn không filter.

## 15. Khi nào nên chọn Qdrant?

Qdrant thường phù hợp khi:

- Mô hình dữ liệu tự nhiên là point với vector và payload.
- Cần một point có nhiều named vector, dense/sparse hoặc multivector.
- Metadata linh hoạt và filter payload là trọng tâm.
- Muốn tổ chức cluster bằng collection shard và shard replica.
- Ứng dụng cần các khả năng vector search, payload filter và hybrid query của Qdrant.

Hãy kiểm tra số named vector, kích thước payload, payload index và chiến lược shard trước khi tạo collection production.

## 16. Khi nào nên chọn Milvus?

Milvus thường phù hợp khi:

- Dữ liệu có schema rõ ràng với primary key, vector field và scalar fields.
- Cần quản lý partition và partition key để giới hạn phạm vi truy vấn.
- Muốn kiểm soát vector index, scalar index, load và segment lifecycle.
- Workload cần kiến trúc phân tách compute/storage và khả năng mở rộng theo các node chuyên trách.
- Ứng dụng cần lựa chọn consistency level theo yêu cầu đọc/ghi.

Hãy thiết kế schema, shard, partition, index và load policy theo workload. Những khái niệm này có ảnh hưởng trực tiếp đến tài nguyên và độ trễ.

## 17. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Cho rằng collection Qdrant và Milvus giống nhau | Thiết kế schema và migration sai | Phân biệt point/payload với entity/schema |
| Lưu mọi metadata thành field động | Filter quan trọng khó tối ưu hoặc khó kiểm soát kiểu | Khai báo field thường xuyên dùng trong schema/index |
| Tạo payload index cho mọi key | Tăng RAM, disk và chi phí ghi | Chỉ index field filter quan trọng |
| Nhầm partition với shard | Phân vùng dữ liệu không đúng mục tiêu | Partition giới hạn phạm vi; shard phân phối tải |
| Coi segment là partition do ứng dụng quản lý | Can thiệp sai lifecycle nội bộ | Hiểu growing/sealed segment là cơ chế của Milvus |
| Dùng nhiều collection cho mọi tenant nhỏ | Tăng số lượng object và chi phí quản trị | Đánh giá payload filter, tenant index hoặc partition key |
| Không đồng bộ dimensions và metric | Insert/search lỗi hoặc kết quả sai | Khóa embedding profile và vector schema |
| Tạo index không phù hợp với filter | Search chậm hoặc recall thấp | Benchmark vector index và metadata/scalar index |
| Quên load collection/partition trong Milvus | Search không sẵn sàng hoặc không trả kết quả | Quản lý load state theo lifecycle |
| Cho rằng VectorStore API bộc lộ mọi native feature | Không cấu hình được named vector, partition hay consistency | Dùng native client sau adapter |
| Giả định read-after-write giống nhau | Ứng dụng đọc thiếu dữ liệu mới | Xác minh consistency và replica semantics |
| Không kiểm thử tenant isolation | Nguy cơ trả dữ liệu sai tenant | Test search, query, update và delete với nhiều tenant |

## Ghi nhớ

- Qdrant collection là tập point; point có ID, vector hoặc named vectors và payload tùy chọn.
- Milvus collection được định nghĩa bằng schema; entity có primary key, vector field và scalar fields.
- Qdrant payload linh hoạt; Milvus dùng scalar/JSON fields hoặc dynamic field $meta.
- Qdrant named vectors cho phép nhiều vector space trên cùng point; Milvus khai báo vector field trong collection schema.
- Trong Milvus, partition giới hạn phạm vi dữ liệu, shard phân phối tải ghi và segment là đơn vị lifecycle/index nội bộ.
- Trong Qdrant, collection shard phân phối point; replication factor điều khiển số bản sao shard.
- Index vector và metadata/scalar index đều ảnh hưởng đến search và filter.
- Spring AI cung cấp QdrantVectorStore và MilvusVectorStore với API VectorStore chung, nhưng native features vẫn khác nhau.
- Chọn backend bằng benchmark cùng workload, đồng thời kiểm tra ingestion, filter, consistency, scale và vận hành.

## Tài liệu tham khảo

- [Qdrant – Collections](https://qdrant.tech/documentation/manage-data/collections/): collection, vector configuration, named vectors, shard và collection settings.
- [Qdrant – Points](https://qdrant.tech/documentation/manage-data/points/): point ID, vector, payload và upsert.
- [Qdrant – Payload](https://qdrant.tech/documentation/manage-data/payload/): metadata payload và filtering.
- [Qdrant – Indexing](https://qdrant.tech/documentation/manage-data/indexing/): vector index và payload index.
- [Qdrant – Distributed Deployment](https://qdrant.tech/documentation/distributed_deployment/): shard, replication factor và cluster.
- [Milvus – Schema Explained](https://milvus.io/docs/schema.md): collection schema, primary key, vector field và scalar fields.
- [Milvus – Create Collection](https://milvus.io/docs/create-collection.md): schema, shard number và collection properties.
- [Milvus – Manage Partitions](https://milvus.io/docs/manage-partitions.md): partition và partition key.
- [Milvus – Dynamic Field](https://milvus.io/docs/enable-dynamic-field.md): dynamic $meta field.
- [Milvus – Data Processing](https://milvus.io/docs/data_processing.md): growing/sealed segments và luồng truy vấn.
- [Milvus – Consistency](https://milvus.io/docs/consistency.md): các consistency level.
- [Spring AI – Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html): QdrantVectorStore, starter và cấu hình.
- [Spring AI – Milvus](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html): MilvusVectorStore, starter và cấu hình.
