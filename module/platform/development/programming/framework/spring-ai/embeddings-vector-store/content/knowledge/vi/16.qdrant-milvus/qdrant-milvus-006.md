# Thiết kế collection, schema, chỉ mục và phạm vi dữ liệu trong Milvus

Milvus lưu embedding dưới dạng vector trong các collection. Một collection xác định cấu trúc dữ liệu, gồm khóa chính, trường vector và các trường scalar dùng để mô tả tài liệu, lọc kết quả hoặc giới hạn phạm vi truy vấn. Chỉ mục vector quyết định cách Milvus tìm các vector gần nhất; partition và partition key giúp thu hẹp tập dữ liệu cần tìm.

Khi dùng Spring AI, `MilvusVectorStore` kết nối ứng dụng với Milvus và cung cấp API chung `VectorStore` để thêm `Document`, tìm kiếm semantic và lọc metadata. Tuy nhiên, thiết kế collection, index và cách phân vùng vẫn là quyết định ở tầng Milvus. Cần hiểu cấu trúc backend trước khi bật schema initialization hoặc đưa dữ liệu thật vào.

Bài này tập trung vào Milvus trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`. Các ví dụ Spring AI tham chiếu tài liệu Spring AI 2.1.0; ví dụ native schema dùng Java Milvus SDK V2. Cú pháp và tính năng chi tiết phụ thuộc phiên bản Milvus/SDK đang triển khai.

## 1. Collection là đơn vị dữ liệu và tìm kiếm

Có thể hình dung collection gần giống một bảng trong cơ sở dữ liệu quan hệ:

- **Collection** chứa các entity cùng tuân theo một schema.
- **Entity** là một bản ghi, thường đại diện cho một chunk tài liệu đã embedding.
- **Field** là thuộc tính của entity, chẳng hạn ID, nội dung, tenant, loại tài liệu hoặc vector.
- **Index** tổ chức dữ liệu để truy vấn nhanh.
- **Partition** chia collection thành các vùng dữ liệu nhỏ hơn.
- **Database** chứa các collection.

Một ứng dụng RAG thường lưu mỗi chunk thành một entity. Mỗi entity có một ID, vector embedding, nội dung hoặc tham chiếu tới nội dung, cùng metadata để lọc và truy vết nguồn.

```mermaid
flowchart TD
    A[Milvus cluster] --> B[Database: knowledge]
    B --> C[Collection: knowledge_chunks]
    C --> D[Schema]
    D --> E[Primary key: chunk_id]
    D --> F[Vector field: embedding]
    D --> G[Scalar fields: tenant, source, type]
    D --> H[Content / metadata]
    C --> I[Vector index]
    C --> J[Scalar indexes]
    C --> K[Partitions / partition key]
    C --> L[Entities: one row per chunk]
```

Một collection nên gom những entity có cùng cách biểu diễn vector và cùng cấu trúc dữ liệu. Nếu hai nhóm dữ liệu dùng embedding model có dimension hoặc embedding space khác nhau, hãy cân nhắc tách collection hoặc tách vector field/index theo thiết kế được hỗ trợ. Không trộn các vector không tương thích chỉ vì chúng đều là mảng số.

## 2. Chọn ranh giới collection trước khi tạo schema

Trước khi tạo collection, hãy trả lời các câu hỏi sau:

1. Dữ liệu thuộc cùng một miền nghiệp vụ hay cần tách theo sản phẩm, môi trường hoặc loại tài liệu?
2. Các document có dùng chung embedding model, dimension, metric và quy tắc tiền xử lý không?
3. Những trường nào cần lọc thường xuyên trong truy vấn?
4. Có cần cô lập dữ liệu theo tenant không? Mức cô lập là logic hay vật lý?
5. Tập dữ liệu dự kiến có bao nhiêu chunk và tốc độ ghi/xóa ra sao?
6. Collection có luôn nóng để tìm kiếm hay có nhóm dữ liệu ít được truy cập?
7. Ứng dụng có cần truy vấn chéo tenant hoặc cần schema riêng theo khách hàng không?

Ví dụ phân chia:

| Collection | Phạm vi | Lý do |
|---|---|---|
| `knowledge_vi_v1` | Tài liệu tiếng Việt, embedding profile A | Cùng schema và embedding space |
| `knowledge_en_v1` | Tài liệu tiếng Anh, embedding profile B | Model hoặc cấu hình embedding khác |
| `product_manuals_v1` | Hướng dẫn sản phẩm | Chính sách truy cập và vòng đời riêng |
| `support_archive_v1` | Tài liệu hỗ trợ cũ | Có thể load/release theo nhu cầu |

Không cần tạo một collection cho mỗi source nếu các nguồn có cùng schema và chính sách truy vấn. Quá nhiều collection làm tăng công việc quản trị, tạo index, load/release và theo dõi trạng thái.

## 3. Thiết kế schema: primary key, vector và scalar fields

Một schema Milvus cần ít nhất:

- Một primary field để định danh entity.
- Ít nhất một vector field để tìm kiếm tương đồng.
- Các scalar field cần thiết cho metadata, lọc và trả kết quả.

Với kho chunk tài liệu, có thể bắt đầu từ mô hình sau:

| Field | Kiểu dữ liệu gợi ý | Vai trò |
|---|---|---|
| `chunk_id` | `VARCHAR` hoặc `INT64` | Primary key của chunk |
| `embedding` | `FLOAT_VECTOR` | Vector do EmbeddingModel tạo |
| `content` | `VARCHAR` hoặc trường nội dung phù hợp | Nội dung chunk nếu lưu trực tiếp |
| `tenant_id` | `VARCHAR` | Phạm vi tenant |
| `source_id` | `VARCHAR` | Nguồn tài liệu |
| `source_version` | `VARCHAR` | Phiên bản nguồn |
| `document_type` | `VARCHAR` | Loại tài liệu |
| `chunk_index` | `INT64` | Vị trí chunk trong tài liệu |
| `created_at` | Kiểu số hoặc thời gian phù hợp | Thời điểm ingestion |
| `metadata` | `JSON` hoặc dynamic field | Thuộc tính linh hoạt |

Đừng thêm mọi thuộc tính có thể tưởng tượng vào schema. Hãy ưu tiên trường có ý nghĩa trong truy vấn, kiểm soát truy cập, vòng đời hoặc audit. Một field không được dùng trong filter, output hoặc vận hành có thể chỉ làm schema phức tạp hơn.

### Primary key và AutoID

Primary key trong Milvus nhận giá trị kiểu số nguyên 64-bit hoặc chuỗi VARCHAR. Có thể để Milvus tự sinh ID bằng AutoID hoặc để ứng dụng tự cấp ID.

Với ingestion tài liệu, ID do ứng dụng quản lý thường hữu ích khi cần:

- Retry một batch mà không tạo thêm chunk logic trùng lặp.
- Xóa tất cả chunk của một source.
- Đồng bộ vector record với source catalog.
- Theo dõi phiên bản chunker và source version.
- Ghi lại ID của chunk trong audit log.

Một ID ổn định có thể được tạo từ `sourceId`, `sourceVersion`, `chunkerFingerprint`, `chunkIndex` và `chunkHash`. Nếu dùng AutoID, cần lưu mapping ID được Milvus trả về để thực hiện xóa hoặc cập nhật sau này.

Không dùng source ID làm primary key cho mọi chunk của cùng tài liệu. Mỗi chunk cần một ID riêng.

### Vector field và dimension

Với embedding văn bản thông dụng, trường vector thường là `FLOAT_VECTOR`. Dimension phải bằng số phần tử do `EmbeddingModel` thực sự trả về.

Ví dụ model tạo vector 1.536 chiều thì field phải được khai báo với dimension 1.536. Khi thay model hoặc cấu hình output dimension, cần đánh giá việc tạo collection mới và tái embedding. Thay tên model trong application configuration không tự chuyển vector đã lưu sang embedding space mới.

Milvus còn hỗ trợ các kiểu vector khác như `FLOAT16_VECTOR`, `BFLOAT16_VECTOR`, `BINARY_VECTOR` và `SPARSE_FLOAT_VECTOR`. Chọn kiểu theo định dạng đầu ra và phép tìm kiếm của model. Không dùng `BINARY_VECTOR` cho embedding float thông thường.

Milvus hỗ trợ nhiều vector field trong một collection ở các phiên bản hiện hành. Cách này có thể phục vụ hybrid hoặc multi-vector search, nhưng mỗi field cần dimension, index và metric phù hợp. Nếu ứng dụng chỉ dùng một `EmbeddingModel` và một luồng semantic search, một dense vector field thường dễ quản lý hơn.

## 4. Scalar fields và metadata

Scalar fields giúp giới hạn kết quả trước hoặc trong quá trình tìm kiếm vector. Với ứng dụng Spring AI, các trường thường có giá trị gồm:

- `tenant_id`: tenant được phép truy cập.
- `source_id`: nguồn gốc của chunk.
- `document_type`: loại nội dung.
- `language`: ngôn ngữ.
- `published_at`: thời điểm công bố.
- `source_version`: revision nguồn.
- `access_level`: mức phân quyền.

Hãy chọn kiểu dữ liệu theo cách sử dụng. ID và nhãn phân loại thường là VARCHAR; số thứ tự/version số dùng INT64; thời điểm dùng kiểu thời gian hoặc số đã chuẩn hóa. Không lưu số cần so sánh số học thành chuỗi tùy ý.

Các field thường dùng trong filter nên được khai báo tường minh và có scalar index phù hợp. Nếu một field chỉ xuất hiện ở một vài document và không tham gia truy vấn, có thể lưu trong JSON hoặc dynamic field.

### JSON field và dynamic field

Milvus có JSON field và dynamic field. Dynamic field là field JSON dành riêng tên `$meta`; khi bật dynamic schema, các key không được khai báo trong schema có thể được lưu dưới dạng key-value trong field này và vẫn có thể được dùng trong filter theo cú pháp tương ứng.

Dynamic field hữu ích khi metadata thay đổi thường xuyên, nhưng không nên dùng nó làm nơi chứa mọi field quan trọng một cách thiếu kiểm soát:

- Field thường xuyên lọc nên trở thành scalar field có schema rõ ràng.
- Cần kiểm tra hỗ trợ JSON path index và hiệu năng filter theo phiên bản Milvus.
- Key động có thể tạo ra nhiều biến thể và khó quản lý chất lượng dữ liệu.
- Cần thống nhất kiểu dữ liệu giữa các document.

**Lưu ý khi dùng Spring AI:** thuộc tính `metadata-field-name` của `MilvusVectorStore` và dynamic field `$meta` của Milvus là hai khái niệm khác nhau. Spring AI adapter có cấu hình tên field metadata riêng; không giả định rằng bật dynamic field sẽ tự động thay thế field metadata mà adapter đang dùng.

## 5. Ví dụ tạo schema bằng Java Milvus SDK V2

Ví dụ dưới đây minh họa schema native cho một collection tài liệu. Nó dùng khóa chuỗi ổn định, vector 1.536 chiều, các scalar field cho tenant/source và một partition key là `tenant_id`.

Đây là ví dụ quản trị schema bằng Java Milvus SDK V2. Nó không phải đoạn cấu hình auto-configuration của Spring AI; hãy dùng phiên bản SDK tương thích với cụm Milvus.

```java
import io.milvus.v2.common.DataType;
import io.milvus.v2.common.IndexParam;
import io.milvus.v2.service.collection.request.AddFieldReq;
import io.milvus.v2.service.collection.request.CreateCollectionReq;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

// client đã được tạo và kết nối tới Milvus.
CreateCollectionReq.CollectionSchema schema = client.createSchema();
schema.setEnableDynamicField(true);

schema.addField(AddFieldReq.builder()
    .fieldName("chunk_id")
    .dataType(DataType.VarChar)
    .maxLength(256)
    .isPrimaryKey(true)
    .autoID(false)
    .build());

schema.addField(AddFieldReq.builder()
    .fieldName("tenant_id")
    .dataType(DataType.VarChar)
    .maxLength(128)
    .isPartitionKey(true)
    .build());

schema.addField(AddFieldReq.builder()
    .fieldName("source_id")
    .dataType(DataType.VarChar)
    .maxLength(256)
    .build());

schema.addField(AddFieldReq.builder()
    .fieldName("document_type")
    .dataType(DataType.VarChar)
    .maxLength(64)
    .build());

schema.addField(AddFieldReq.builder()
    .fieldName("chunk_index")
    .dataType(DataType.Int64)
    .build());

schema.addField(AddFieldReq.builder()
    .fieldName("content")
    .dataType(DataType.VarChar)
    .maxLength(65535)
    .build());

schema.addField(AddFieldReq.builder()
    .fieldName("metadata")
    .dataType(DataType.JSON)
    .build());

schema.addField(AddFieldReq.builder()
    .fieldName("embedding")
    .dataType(DataType.FloatVector)
    .dimension(1536)
    .build());

Map<String, Object> hnswParams = new HashMap<>();
hnswParams.put("M", 16);
hnswParams.put("efConstruction", 200);

IndexParam embeddingIndex = IndexParam.builder()
    .fieldName("embedding")
    .indexType(IndexParam.IndexType.HNSW)
    .metricType(IndexParam.MetricType.COSINE)
    .extraParams(hnswParams)
    .build();

IndexParam tenantIndex = IndexParam.builder()
    .fieldName("tenant_id")
    .indexType(IndexParam.IndexType.INVERTED)
    .build();

List<IndexParam> indexes = new ArrayList<>();
indexes.add(embeddingIndex);
indexes.add(tenantIndex);

CreateCollectionReq createRequest = CreateCollectionReq.builder()
    .collectionName("knowledge_chunks")
    .collectionSchema(schema)
    .indexParams(indexes)
    .numPartitions(64)
    .build();

client.createCollection(createRequest);
```

Một số điểm cần chú ý:

- `1536` phải khớp dimension của model embedding đang dùng.
- `tenant_id` là partition key nên phải có giá trị không rỗng, không null trên mỗi entity.
- `numPartitions(64)` chỉ áp dụng khi schema có partition key; Milvus có số partition mặc định nếu không chỉ định.
- `INVERTED` là scalar index phù hợp với filter equality/IN trên tenant ID.
- `M` và `efConstruction` là tham số xây HNSW; giá trị trong ví dụ là điểm bắt đầu, cần benchmark.
- Bật dynamic field cho phép giữ các metadata phát sinh thêm trong `$meta`; các field cốt lõi vẫn được khai báo tường minh.

Nếu collection được tạo cùng index parameters, Milvus có thể load collection khi tạo xong. Nếu tạo schema và index theo các bước riêng, hãy tạo index cho vector field trước khi load collection để phục vụ similarity search.

## 6. Thiết kế index vector

Index vector là thành phần cần có để thực hiện ANN search trên vector field. Milvus hỗ trợ nhiều lựa chọn, với trade-off giữa độ chính xác, tốc độ, bộ nhớ và thời gian xây index.

| Index | Đặc điểm | Khi cân nhắc |
|---|---|---|
| `FLAT` | Quét toàn bộ vector, kết quả chính xác | Dataset nhỏ, baseline để so sánh recall |
| `IVF_FLAT` | Chia vector thành cụm; truy vấn một số cụm gần nhất | Dataset lớn hơn, cần cân bằng tốc độ và recall |
| `IVF_SQ8` | Kết hợp IVF và scalar quantization | Muốn giảm bộ nhớ, chấp nhận sai số |
| `IVF_PQ` | Product quantization giảm kích thước index | Bộ nhớ hạn chế, chấp nhận trade-off độ chính xác |
| `HNSW` | Đồ thị nhiều tầng cho ANN search | Cần truy vấn nhanh và recall tốt, có đủ bộ nhớ |
| `AUTOINDEX` | Để Milvus tự chọn cấu hình index phù hợp | Muốn bắt đầu nhanh, cần kiểm tra lựa chọn thực tế |

Không có một index tốt nhất cho mọi dataset. Hãy dùng FLAT làm baseline nếu cần đo recall của ANN. Với dữ liệu lớn, thử HNSW hoặc IVF_FLAT, sau đó so sánh latency p95/p99, recall@K, memory và thời gian ingestion.

### HNSW: M, efConstruction và ef

HNSW xây đồ thị để đi nhanh tới các vector lân cận:

- `M` điều khiển số liên kết tối đa của node trong graph. Tăng M thường làm graph lớn hơn và có thể cải thiện chất lượng tìm kiếm.
- `efConstruction` điều khiển phạm vi tìm kiếm khi xây index. Giá trị cao hơn có thể tạo graph chất lượng hơn nhưng tốn thời gian build.
- `ef` điều khiển phạm vi tìm kiếm khi query. Giá trị cao hơn thường cải thiện recall nhưng tăng latency.

Khi dùng HNSW, `ef` cần lớn hơn hoặc bằng `topK`. Hãy điều chỉnh từng tham số dựa trên benchmark, không tăng tất cả cùng lúc.

### IVF_FLAT: nlist và nprobe

IVF_FLAT phân vector thành các cụm:

- `nlist` là số cụm khi xây index.
- `nprobe` là số cụm được dò khi tìm kiếm.

Tăng nprobe thường cải thiện recall vì Milvus khảo sát nhiều cụm hơn, nhưng latency cũng tăng. Nếu nprobe quá thấp, kết quả có thể thiếu những vector thực sự gần query.

Tài liệu Spring AI Milvus lưu ý rằng với IVF_FLAT, cần truyền search parameters phù hợp; adapter có thể dùng `nprobe=1` nếu không chỉ định. Hãy thiết lập `searchParamsJson` qua `MilvusSearchRequest` và đánh giá với dữ liệu thực tế thay vì dựa vào giá trị mặc định.

## 7. Chọn metric phù hợp với embedding model

Metric phải tương thích với vector field và cách model tạo embedding.

| Metric | Ý nghĩa | Hướng xếp hạng |
|---|---|---|
| `COSINE` | So sánh góc giữa hai vector | Giá trị lớn hơn gần hơn |
| `IP` | Inner product | Giá trị lớn hơn gần hơn |
| `L2` | Khoảng cách Euclidean | Giá trị nhỏ hơn gần hơn |

Với embedding văn bản, COSINE là lựa chọn phổ biến. IP phù hợp khi model/pipeline đã chuẩn hóa vector theo cách tương ứng; với vector đơn vị, inner product và cosine có quan hệ tương đương. L2 đo khoảng cách Euclidean và có hướng xếp hạng ngược với COSINE/IP.

Không trộn metric khác nhau giữa index và search request. Không so sánh raw distance giữa các metric hoặc embedding space khác nhau như thể chúng có cùng thang điểm.

## 8. Scalar index cho metadata filter

Ngoài vector index, có thể tạo scalar index cho field được dùng nhiều trong filter. Một số lựa chọn:

| Scalar index | Trường hợp sử dụng |
|---|---|
| `INVERTED` | Equality, IN và các filter theo giá trị |
| `BITMAP` | Field có cardinality thấp |
| `STL_SORT` | Một số truy vấn range trên numeric/VARCHAR |

Ví dụ:

- `tenant_id` thường lọc theo equality hoặc IN: cân nhắc INVERTED.
- `document_type` có ít loại: BITMAP có thể phù hợp nếu cardinality thấp.
- `created_at` hoặc `chunk_index` thường lọc theo khoảng: xem xét index scalar phù hợp kiểu dữ liệu.

Với partition key, Milvus vẫn cần đánh giá filter trên các entity trong partition được chọn. Vì vậy, scalar index trên partition key vẫn quan trọng; partition key không thay thế scalar index.

## 9. Partition và partition key

Partition chia collection thành các vùng dữ liệu. Có hai cách chính:

**Partition thủ công:** ứng dụng hoặc quản trị viên tạo partition và chủ động chọn partition khi insert/search/delete. Một collection có giới hạn số partition thủ công; tài liệu Milvus hiện hành nêu tối đa 1.024 partition cho một collection. Cách này phù hợp khi số vùng dữ liệu có giới hạn và có quy tắc vận hành rõ ràng.

**Partition key:** chọn một scalar field làm partition key. Milvus dùng giá trị field để hash và tự định tuyến entity vào một partition trong nhóm partition nội bộ. Partition key giúp phục vụ nhiều giá trị tenant hơn so với việc tạo một partition thủ công cho mỗi tenant.

Nếu collection có partition key, truy vấn ANN cần có filter dựa trên partition key để Milvus thu hẹp phạm vi tìm kiếm. Ví dụ:

```text
tenant_id == "tenant-a" && document_type == "policy"
```

Partition key phải có giá trị hợp lệ ở mọi entity; không dùng field có thể missing hoặc null làm partition key. Khi xóa dữ liệu theo tenant, filter có một giá trị partition key cụ thể cũng giúp giảm phạm vi xử lý.

### Partition Key Isolation

Milvus có tính năng Partition Key Isolation để tạo index riêng theo từng giá trị partition key, giúp truy vấn tenant-specific thu hẹp vùng tìm kiếm hơn nữa. Tuy nhiên:

- Hiện áp dụng cho search dùng HNSW.
- Filter phải chỉ định một giá trị partition key cụ thể để chọn sub-index tương ứng.
- Vẫn nên tạo scalar index cho partition key.
- Không thay thế kiểm soát truy cập ở tầng ứng dụng.

Không bật Partition Key Isolation nếu workload thường xuyên tìm kiếm nhiều tenant cùng lúc hoặc index type không tương thích.

## 10. Chọn chiến lược multi-tenancy

Milvus hỗ trợ nhiều cấp độ cô lập tenant. Mỗi cách có đánh đổi về khả năng mở rộng, độ cô lập và quyền quản trị.

| Chiến lược | Cách tổ chức | Ưu điểm | Giới hạn cần biết |
|---|---|---|---|
| Database-level | Mỗi tenant có database riêng | Cô lập vật lý, RBAC, schema linh hoạt | Số database mặc định có giới hạn |
| Collection-level | Mỗi tenant có collection riêng | Cô lập dữ liệu mạnh, schema riêng | Quản lý nhiều collection/index |
| Partition-level | Mỗi tenant có partition thủ công | Cùng schema, có thể load/release theo tenant | Tối đa 1.024 partition/collection; không có RBAC ở cấp partition |
| Partition-key-level | Nhiều tenant dùng chung collection và partition key | Mở rộng tới số lượng tenant rất lớn | Cô lập vật lý yếu hơn; không có RBAC ở cấp partition key |

Hướng chọn:

- Dữ liệu có yêu cầu cách ly nghiêm ngặt hoặc schema riêng: cân nhắc database/collection riêng.
- Số tenant hữu hạn và cần load/release riêng: cân nhắc partition.
- Số tenant rất lớn, schema dùng chung và truy vấn thường chỉ nhắm một tenant: cân nhắc partition key.
- Cần truy vấn chéo tenant: kiểm tra partition/partition-key strategy và chính sách phân quyền trước khi triển khai.

Partition key không phải ranh giới bảo mật hoàn chỉnh. Nhiều tenant có thể cùng nằm trong một physical partition; ứng dụng vẫn phải lấy tenant ID từ security context và luôn áp dụng filter ở server. Không để client tự chọn tenant hoặc tự gửi expression tùy ý.

## 11. Spring AI MilvusVectorStore: starter và cấu hình

Spring AI cung cấp starter `spring-ai-starter-vector-store-milvus`. Vector store cần một `EmbeddingModel` để tạo embedding cho tài liệu và câu hỏi.

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-milvus</artifactId>
</dependency>
```

Ví dụ cấu hình với schema do Spring AI quản lý:

```yaml
spring:
  ai:
    vectorstore:
      milvus:
        client:
          host: localhost
          port: 19530
          username: root
          password: MILVUS_PASSWORD
        database-name: knowledge
        collection-name: vector_store
        initialize-schema: true
        embedding-dimension: 1536
        index-type: IVF_FLAT
        metric-type: COSINE
        index-parameters: '{"nlist": 1024}'
        id-field-name: doc_id
        auto-id: false
        content-field-name: content
        metadata-field-name: metadata
        embedding-field-name: embedding
```

Các thuộc tính quan trọng:

| Thuộc tính | Vai trò |
|---|---|
| `database-name` | Database Milvus |
| `collection-name` | Collection lưu vector |
| `initialize-schema` | Cho phép adapter tạo schema |
| `embedding-dimension` | Dimension của vector |
| `index-type` | Loại vector index |
| `metric-type` | Metric so sánh |
| `index-parameters` | Tham số xây index |
| `id-field-name` | Tên primary field |
| `auto-id` | Milvus tự sinh ID hay ứng dụng cấp ID |
| `content-field-name` | Field lưu nội dung |
| `metadata-field-name` | Field lưu metadata |
| `embedding-field-name` | Field lưu vector |

Trong Spring AI 2.x, schema initialization cần được bật rõ ràng; mặc định là false. Chỉ bật `initialize-schema: true` khi muốn adapter tạo collection/schema theo cấu hình. Nếu schema đã được quản lý bằng Java SDK hoặc migration riêng, đặt false để tránh khởi tạo lại.

Nếu dùng HNSW, thay `index-type` và tham số tương ứng, ví dụ `index-parameters: '{"M": 16, "efConstruction": 200}'`. Không giữ `nlist` của IVF_FLAT rồi chuyển sang HNSW vì đó là tham số của index khác.

Các ví dụ credential ở trên chỉ dành cho local development. Môi trường thật cần dùng secret manager, bật TLS khi kết nối qua mạng và giới hạn quyền của tài khoản Milvus.

## 12. Spring AI và partition scope

Spring AI có thuộc tính `partition-name` để chỉ định một partition đã tồn tại cho thao tác insert, delete và search. Thuộc tính này **chỉ chọn partition có sẵn**; nó không tự tạo partition, không khai báo partition key và không biến một giá trị metadata thành partition key.

Ví dụ cấu hình cho một partition cố định:

```yaml
spring:
  ai:
    vectorstore:
      milvus:
        database-name: knowledge
        collection-name: vector_store
        partition-name: tenant_a
        initialize-schema: false
        embedding-dimension: 1536
```

Nếu ứng dụng có nhiều tenant và muốn chọn partition động theo request, một cấu hình tĩnh duy nhất không đủ. Có thể quản lý các store/client theo partition đã định trước hoặc dùng native Milvus client với API truy vấn phù hợp.

Partition key là tính năng ở schema Milvus. Tài liệu Spring AI Milvus liệt kê `partition-name`, nhưng không có property tương ứng để tự định nghĩa partition-key field trong cấu hình vector store. Khi cần partition key hoặc schema tùy chỉnh, hãy tạo collection bằng native Milvus SDK, rồi xác minh mapping field của adapter. Không giả định `Document.metadata` tự động được ghi vào một scalar partition-key field riêng.

Nếu adapter không thể populate field tùy chỉnh cần thiết, cần một lớp mapping/adapter riêng hoặc thao tác native client có kiểm soát. Bảo đảm vector, content, ID và metadata được ghi theo cùng một schema.

Trong ví dụ `VectorStore.add(...)` ở phần sau, `tenant_id` và `document_type` là metadata keys dùng qua filter abstraction của Spring AI. Chúng không tự động trở thành scalar field `tenant_id` được đánh dấu làm partition key trong schema native. Nếu collection dùng partition key, ingestion mapping phải ghi giá trị vào đúng field scalar đó cho từng entity.

## 13. Thêm và tìm kiếm Document qua VectorStore

Khi dùng collection tương thích với mapping của Spring AI, ứng dụng có thể thao tác qua abstraction chung:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void addDocuments() {
        List<Document> documents = List.of(
            new Document(
                "Milvus tổ chức vector thành collection và hỗ trợ ANN search.",
                Map.of(
                    "tenant_id", "tenant-a",
                    "source_id", "milvus-guide",
                    "document_type", "guide"
                )
            ),
            new Document(
                "HNSW dùng đồ thị để tăng tốc tìm kiếm vector gần nhất.",
                Map.of(
                    "tenant_id", "tenant-a",
                    "source_id", "index-guide",
                    "document_type", "reference"
                )
            )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String query, String trustedTenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var tenantFilter = b.eq("tenant_id", trustedTenantId).build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .filterExpression(tenantFilter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Đoạn code minh họa cách gọi API chung; filter expression cần được xây từ tenant đã xác thực ở server. Trong ứng dụng thực tế, dùng `FilterExpressionBuilder` để tạo expression từ field/value riêng biệt thay vì nối chuỗi. Đồng thời xác nhận schema/metadata mapping của collection thực sự chứa các field mà filter đang tham chiếu.

Ví dụ với DSL:

```java
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

var filter = b.and(
    b.eq("tenant_id", trustedTenantId),
    b.eq("document_type", "guide")
).build();

SearchRequest request = SearchRequest.builder()
    .query("cách Milvus tìm kiếm vector")
    .topK(5)
    .filterExpression(filter)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Spring AI chuyển portable filter expression thành filter tương ứng của Milvus. Khi đọc metadata numeric từ kết quả, các giá trị số nguyên có thể được deserialize thành `Long`, số thập phân thành `Double`; dùng `Number` hoặc kiểu đúng thay vì ép mọi giá trị sang `Double`.

## 14. Dùng MilvusSearchRequest để chỉnh tham số native

`MilvusSearchRequest` mở rộng `SearchRequest` và cho phép truyền các tùy chọn riêng của Milvus, chẳng hạn native filter expression và JSON search parameters.

Ví dụ với HNSW:

```java
import org.springframework.ai.vectorstore.milvus.MilvusSearchRequest;

MilvusSearchRequest request = MilvusSearchRequest.milvusBuilder()
    .query("thiết kế index vector cho dữ liệu tài liệu")
    .topK(10)
    .filterExpression("document_type == 'guide'")
    .searchParamsJson("{\"ef\": 64}")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Với IVF_FLAT, search parameters có thể dùng `nprobe`:

```java
MilvusSearchRequest request = MilvusSearchRequest.milvusBuilder()
    .query("tìm kiếm vector trong Milvus")
    .topK(10)
    .searchParamsJson("{\"nprobe\": 32}")
    .build();
```

`nativeExpression` có thể ghi đè portable `filterExpression` nếu cả hai cùng được đặt. Chỉ dùng native expression khi thực sự cần tính năng Milvus riêng; không nhận nguyên expression từ client.

Nếu cần truy cập thao tác chưa có trong `VectorStore`, Spring AI Milvus implementation 2.1 cung cấp native client qua `getNativeClient()` (trả về `Optional<MilvusServiceClient>`). Hãy kiểm tra đúng client API của phiên bản đang dùng và giữ các thao tác native trong một lớp repository/service riêng để phần nghiệp vụ còn lại vẫn dùng abstraction `VectorStore`.

## 15. Load, release và trạng thái collection

Trước khi search/query, collection cần được load. Milvus nạp index và dữ liệu cần thiết vào bộ nhớ để phục vụ truy vấn. Vector field cần có index trước khi load; scalar index có thể được tạo cho field thường xuyên lọc.

Khi collection đã load, entity mới được insert sẽ được index và load theo cơ chế của Milvus. Tuy vậy, load một collection lớn có thể cần nhiều RAM và tài nguyên cluster.

Vận hành cần phân biệt:

- **Load collection:** chuẩn bị index và dữ liệu trong memory để search.
- **Release collection:** giải phóng tài nguyên memory của collection khi không cần phục vụ truy vấn.
- **Load/release partition:** dùng cho các workload cần kiểm soát vùng dữ liệu nóng/lạnh nếu chiến lược và phiên bản hỗ trợ.

Không release collection đang phục vụ traffic mà không có kế hoạch readiness hoặc chuyển tải. Trước khi đưa endpoint search vào phục vụ, kiểm tra load state và index state.

## 16. Consistency và phạm vi kết quả

Milvus cung cấp các consistency level như Strong, Session, Bounded và Eventually. Mức consistency ảnh hưởng thời điểm dữ liệu mới được nhìn thấy trong query/search. Với hệ thống ingestion và truy xuất, cần chọn theo yêu cầu độ mới của dữ liệu và chi phí/độ trễ.

Ví dụ:

- Tài liệu phải xuất hiện ngay sau khi ingest và được xác nhận: cân nhắc consistency mạnh hơn.
- Tài liệu được cập nhật theo batch, chấp nhận độ trễ ngắn: Bounded có thể phù hợp.
- Dữ liệu analytics hoặc ít nhạy với độ mới: cân nhắc Eventually nếu nghiệp vụ cho phép.

Đừng nhầm consistency với filter tenant hoặc quyền truy cập. Consistency quyết định độ mới của dữ liệu được quan sát; authorization quyết định người dùng có được phép xem dữ liệu đó hay không.

## 17. Thay đổi schema và migration

Schema là hợp đồng dữ liệu của collection. Khi ứng dụng phát triển, có thể cần thêm scalar field, thay metadata hoặc đổi embedding dimension. Khả năng thay đổi schema tại chỗ phụ thuộc phiên bản Milvus.

Ở các phiên bản Milvus hiện hành, việc thêm user-defined scalar fields có hỗ trợ theo điều kiện; tài liệu nêu scalar fields được thêm phải nullable hoặc có default phù hợp. Hỗ trợ thêm vector field phụ thuộc phiên bản cụ thể. Không giả định mọi phiên bản Milvus đều hỗ trợ cùng một thao tác schema evolution.

Một số thay đổi quan trọng như primary key, partition key hoặc vector field cuối cùng không thể xử lý như một field thông thường. Đổi dimension embedding thường cần một collection mới và tái tạo vector từ nội dung nguồn.

Quy trình migration an toàn:

1. Ghi lại schema, index, metric, embedding model và dimension hiện tại.
2. Tạo collection mới với schema/index đích.
3. Cấu hình model tương thích với dimension mới.
4. Re-embedding và nạp dữ liệu theo batch.
5. Kiểm tra số lượng entity, metadata, filter và truy vấn mẫu.
6. Đánh giá Recall@K, MRR hoặc nDCG nếu thay model/index.
7. Chuyển cấu hình hoặc alias sang collection mới.
8. Giữ collection cũ trong thời gian rollback.
9. Chỉ cleanup collection cũ sau khi xác nhận chuyển đổi.

Không thay đổi dimension bằng cách cắt vector hoặc thêm số 0 vào embedding cũ. Cách đó không tạo ra vector thuộc embedding space mới.

## 18. Quy trình thiết kế collection từ đầu

Có thể dùng trình tự sau cho một kho tài liệu Spring AI:

1. Xác định nguồn dữ liệu, tenant và chính sách truy cập.
2. Chọn collection boundary theo embedding profile, dimension và vòng đời.
3. Xác định primary key ổn định cho từng chunk.
4. Chọn vector type và dimension theo EmbeddingModel.
5. Khai báo scalar fields thường xuyên lọc như tenant, source, type và version.
6. Quyết định có bật dynamic field hay dùng JSON field.
7. Chọn multi-tenancy strategy: database, collection, partition hoặc partition key.
8. Chọn vector index và metric.
9. Tạo scalar index cho filter quan trọng.
10. Tạo collection, load và kiểm tra trạng thái.
11. Kết nối Spring AI `MilvusVectorStore` với đúng database, collection và field mapping.
12. Thêm một batch nhỏ, kiểm tra search/filter và xác nhận phạm vi dữ liệu.
13. Chạy benchmark trước khi tăng quy mô ingestion.

## 19. Checklist trước khi đưa collection vào production

- [ ] Collection boundary phù hợp với embedding profile và chính sách dữ liệu.
- [ ] Primary key ổn định, duy nhất và phù hợp với chiến lược retry/delete.
- [ ] Vector field có đúng dimension của EmbeddingModel.
- [ ] Content/metadata fields có kiểu và giới hạn phù hợp.
- [ ] Field thường xuyên filter được khai báo tường minh.
- [ ] Dynamic field chỉ dùng cho metadata linh hoạt, không thay thế mọi scalar field quan trọng.
- [ ] Vector index được tạo trước khi load collection.
- [ ] Metric index khớp với cách tạo embedding.
- [ ] HNSW/IVF parameters được benchmark theo recall và latency.
- [ ] Scalar index tồn tại cho partition key và filter nóng.
- [ ] Multi-tenancy strategy đáp ứng mức cô lập và số lượng tenant.
- [ ] Query luôn có tenant filter được áp dụng ở server.
- [ ] Collection load state được kiểm tra trước khi nhận traffic.
- [ ] `initialize-schema` được bật/tắt đúng theo cách quản lý schema.
- [ ] Có kế hoạch backup, migration, rollback và cleanup.

## 20. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tạo được collection | Schema thiếu primary key/vector field hoặc field type sai | Kiểm tra schema và ràng buộc field |
| Insert báo dimension mismatch | EmbeddingModel và vector field khác số chiều | Đối chiếu dimension model với schema |
| Search báo collection chưa load | Collection hoặc partition chưa được load | Kiểm tra load state trước khi mở traffic |
| Collection load thất bại | Vector field chưa có index hoặc index build lỗi | Tạo và xác minh vector index |
| Search chậm với IVF_FLAT | `nprobe` quá thấp hoặc `nlist` không phù hợp | Tune search params theo recall/latency |
| HNSW dùng nhiều RAM | Graph và vector index cần bộ nhớ lớn | Benchmark quantization hoặc index khác |
| Filter tenant chậm | Partition key chưa có scalar index hoặc filter thiếu selectivity | Tạo scalar index và kiểm tra query plan/metrics |
| Tenant khác xuất hiện trong kết quả | Filter không được áp dụng ở server hoặc metadata sai | Lấy tenant từ security context và validate mọi chunk |
| Spring AI không dùng được collection có sẵn | Field names/schema không khớp adapter | Đồng bộ field mapping hoặc dùng adapter/custom repository |
| Thêm field nhưng filter không thấy | Schema/index chưa cập nhật hoặc field nằm trong dynamic JSON | Kiểm tra schema, JSON path và scalar index |
| Đổi `partition-name` nhưng vẫn thấy dữ liệu ngoài tenant | Cấu hình partition tĩnh không phải cơ chế authorization | Thiết kế scope động và kiểm soát quyền ở server |
| Đổi model nhưng search suy giảm | Vector cũ và query mới thuộc embedding space khác nhau | Tạo collection/profile mới và re-embedding |

## 21. Ghi nhớ

- Collection là đơn vị chứa entity, schema, index và phạm vi truy vấn trong Milvus.
- Schema cần primary key, vector field và các scalar fields phục vụ filter/truy vết.
- Dimension của vector field phải khớp output EmbeddingModel.
- Dynamic field `$meta` hữu ích cho metadata linh hoạt; field lọc thường xuyên nên được khai báo rõ.
- Vector index là điều kiện để load và search; HNSW, IVF_FLAT, FLAT có trade-off khác nhau.
- Metric COSINE, IP và L2 có cách diễn giải score khác nhau.
- Partition thủ công, partition key và multi-tenancy ở database/collection phục vụ các mức cô lập khác nhau.
- Partition key cần filter trong query và scalar index để tránh full scan.
- `partition-name` của Spring AI chọn partition đã tồn tại; nó không tạo partition key.
- Với schema tùy chỉnh, cần xác minh mapping của `MilvusVectorStore` trước khi ingestion.
- Collection phải được load trước khi search; quản lý load/release theo tài nguyên.
- Khi thay dimension hoặc embedding space, tạo collection/version mới và re-embedding có kiểm soát.

Khi collection, schema, index và phạm vi dữ liệu được thiết kế ngay từ đầu, Spring AI có thể sử dụng Milvus ổn định hơn, lọc metadata chính xác, mở rộng số lượng vector và kiểm soát dữ liệu tenant theo yêu cầu nghiệp vụ.

## Tài liệu tham khảo

- [Spring AI 2.1 – Milvus Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html)
- [Milvus – Schema Explained](https://milvus.io/docs/schema.md)
- [Milvus – Create Collection](https://milvus.io/docs/create-collection.md)
- [Milvus – In-memory Index](https://milvus.io/docs/index.md)
- [Milvus – Metric Types](https://milvus.io/docs/metric.md)
- [Milvus – Use Partition Key](https://milvus.io/docs/use-partition-key.md)
- [Milvus – Implement Multi-tenancy](https://milvus.io/docs/multi_tenancy.md)
- [Milvus – Load & Release](https://milvus.io/docs/load-and-release.md)
- [Milvus – Enable Dynamic Field](https://milvus.io/docs/enable-dynamic-field.md)
- [Milvus – Alter Collection Schema](https://milvus.io/docs/add-fields-to-an-existing-collection.md)
