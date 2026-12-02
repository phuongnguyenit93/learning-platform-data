# Elasticsearch và OpenSearch khi cần kết hợp hạ tầng tìm kiếm hiện có

Không phải hệ thống nào cũng cần triển khai một vector database riêng. Nếu tổ chức đã vận hành Elasticsearch hoặc OpenSearch để lập chỉ mục nội dung, tìm kiếm toàn văn, lọc metadata, phân tích log hay cung cấp search API, bạn có thể mở rộng hạ tầng đó để lưu embedding và tìm kiếm ngữ nghĩa. Cách tiếp cận này giúp kết hợp lexical search, vector search và dữ liệu nghiệp vụ trong cùng một nền tảng.

Spring AI cung cấp hai implementation riêng là `ElasticsearchVectorStore` và `OpenSearchVectorStore`. Cả hai đều triển khai abstraction `VectorStore`, cho phép ứng dụng thêm `Document`, tìm kiếm tương đồng, xóa và upsert theo capability của implementation. Tuy nhiên, Elasticsearch và OpenSearch đã phát triển thành hai hệ sinh thái độc lập; mapping, client, engine k-NN, filter và một số tính năng nâng cao không thể xem là tương thích hoàn toàn.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, bài học này tập trung vào cách lựa chọn engine, cấu hình Spring AI, thiết kế index, sử dụng metadata filter và mở rộng sang hybrid search khi hệ thống cần kết hợp BM25 với vector ranking.

## 1. Vì sao dùng Elasticsearch hoặc OpenSearch cho vector search?

Elasticsearch và OpenSearch vốn là các search engine hướng document. Ngoài vector, chúng có thể lưu nội dung văn bản, field có cấu trúc, metadata và dữ liệu phục vụ các truy vấn nghiệp vụ khác.

Một index tìm kiếm có thể hỗ trợ đồng thời:

- **Lexical search:** tìm từ khóa, cụm từ, fuzzy match, analyzer, synonym và BM25.
- **Dense vector search:** tìm các document gần query embedding bằng k-NN.
- **Sparse/neural search:** truy xuất dựa trên biểu diễn thưa hoặc mô hình semantic tùy engine và phiên bản.
- **Metadata filtering:** giới hạn theo tenant, trạng thái, category, thời gian, quyền truy cập hoặc field nghiệp vụ.
- **Aggregations và facets:** tổng hợp kết quả theo loại, trạng thái, nhãn hoặc khoảng thời gian.
- **Hybrid search:** kết hợp kết quả lexical và semantic thành một danh sách xếp hạng.

Ví dụ, một cổng tài liệu nội bộ có thể dùng BM25 để tìm chính xác mã lỗi `ERR-1042`, dùng vector search để tìm câu hỏi diễn đạt khác từ nhưng cùng ý nghĩa, rồi kết hợp cả hai để trả về một danh sách kết quả.

### 1.1. Khi nào phù hợp?

Elasticsearch/OpenSearch thường đáng cân nhắc khi:

- Hệ thống đã có cluster, quy trình vận hành, backup, monitoring và phân quyền tương ứng.
- Search API hiện tại đã dùng analyzer, synonym, field boosting, aggregations hoặc query DSL.
- Ứng dụng cần lexical, vector và structured filtering trong cùng một request.
- Đội ngũ muốn dùng một nền tảng tìm kiếm chung cho ứng dụng, catalog, knowledge base và các workload khác.
- Cần truy cập tính năng native ngoài hợp đồng `VectorStore`, ví dụ hybrid retriever, pipeline ranking, script score hoặc search template.

### 1.2. Khi nào nên cân nhắc vector database chuyên dụng?

Nếu workload chủ yếu là vector search, cần tối ưu sâu cho ANN, collection isolation, vector-specific operations hoặc vận hành một kho vector độc lập, hãy so sánh thêm PGvector, Qdrant và Milvus. Không nên chọn Elasticsearch/OpenSearch chỉ vì chúng đã lưu log; cần đo memory, index size, query latency, recall, write throughput và chi phí cluster trên corpus thực tế.

## 2. Vị trí của hai engine trong kiến trúc Spring AI

Spring AI cung cấp adapter để chuyển `Document` và embedding sang index của từng engine. Ứng dụng nghiệp vụ có thể phụ thuộc vào `VectorStore` nếu chỉ cần các thao tác vector chung.

```mermaid
flowchart TD
    A["Source documents"] --> B["Ingestion pipeline"]
    B --> C["Chunking + metadata"]
    C --> D["EmbeddingModel"]
    D --> E["Document + vector"]
    E --> F["Spring AI VectorStore"]
    F --> G["ElasticsearchVectorStore"]
    F --> H["OpenSearchVectorStore"]
    G --> I["Elasticsearch index"]
    H --> J["OpenSearch index"]
    Q["User query"] --> R["Query service"]
    R --> S["VectorStoreRetriever / VectorStore"]
    S --> I
    S --> J
    I --> T["Relevant Documents"]
    J --> T
```

Một deployment thông thường chỉ chọn một backend làm bean `VectorStore` mặc định. Nếu ứng dụng cần chạy song song hai engine để migration hoặc so sánh, hãy đặt hai bean có tên/qualifier rõ ràng và không để service inject một bean mơ hồ.

Spring AI quản lý embedding và ánh xạ Document ở tầng adapter. Engine vẫn chịu trách nhiệm lưu index, xây dựng vector index, chạy truy vấn và áp dụng filter. Các tính năng đặc thù như RRF retriever, search pipeline, analyzer tùy chỉnh hoặc truy vấn nhiều nhánh cần client native của engine.

## 3. Elasticsearch và OpenSearch có gì khác nhau?

OpenSearch được phát triển từ một nhánh của Elasticsearch và đã có API, plugin, client và vòng đời release riêng. Tên gọi tương tự không có nghĩa mapping hoặc request body có thể thay thế trực tiếp.

| Khía cạnh | Elasticsearch | OpenSearch |
|---|---|---|
| Vector field | `dense_vector` | `knn_vector` trong k-NN plugin |
| ANN | HNSW và các chiến lược/index option theo phiên bản Elastic | k-NN plugin với engine như Lucene, Faiss; NMSLIB đã deprecated |
| Exact search | `script_score` hoặc các đường tìm kiếm phù hợp phiên bản | Exact/brute-force k-NN qua cấu hình Spring AI hoặc query native |
| Similarity config | `cosine`, `l2_norm`, `dot_product` trong dense vector | `cosinesimil`, `l1`, `l2`, `linf`, `innerproduct` tùy engine |
| Metadata filter | Query DSL/filter và filter trong kNN | Query DSL; efficient k-NN filter phụ thuộc engine/method/version |
| Hybrid search | Retriever tree, RRF, linear retriever và các semantic workflow | `hybrid` query, normalization processor, score ranker/RRF tùy version |
| Spring AI adapter | `ElasticsearchVectorStore` | `OpenSearchVectorStore` |
| Native client | Elasticsearch Java API Client | OpenSearch Java Client |

Không dùng Elasticsearch client để giả định có thể quản trị OpenSearch đầy đủ, hoặc ngược lại. Hãy dùng starter/client tương ứng với server đang vận hành và kiểm tra ma trận tương thích của phiên bản cụ thể.

## 4. Dense vector và dimension

Embedding là mảng số thực có độ dài cố định. Nếu `EmbeddingModel` trả vector 1.536 chiều thì field vector trong index phải chấp nhận đúng 1.536 phần tử. Query vector và document vector cũng phải thuộc cùng embedding space.

Elasticsearch dùng field `dense_vector`. Ví dụ mapping native:

```json
PUT knowledge-es
{
  "mappings": {
    "properties": {
      "content": { "type": "text" },
      "metadata": { "type": "object" },
      "embedding": {
        "type": "dense_vector",
        "dims": 1536,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

`dims` là dimension của model thực tế, không phải giá trị mặc định cần sao chép. Elasticsearch có thể tự chọn chiến lược vector index theo phiên bản và loại phần tử; `index_options` cho phép cấu hình cụ thể hơn ở các phiên bản hỗ trợ.

OpenSearch dùng field `knn_vector`. Ví dụ mapping với HNSW và engine Lucene:

```json
PUT knowledge-os
{
  "settings": {
    "index": {
      "knn": true
    }
  },
  "mappings": {
    "properties": {
      "content": { "type": "text" },
      "metadata": { "type": "object" },
      "embedding": {
        "type": "knn_vector",
        "dimension": 1536,
        "method": {
          "name": "hnsw",
          "engine": "lucene",
          "space_type": "cosinesimil",
          "parameters": {
            "ef_construction": 128,
            "m": 16
          }
        }
      }
    }
  }
}
```

Đây là hai mapping minh họa cho hai engine khác nhau. Không copy mapping `dense_vector` của Elasticsearch sang OpenSearch hoặc `knn_vector` sang Elasticsearch.

### 4.1. Chọn similarity function

Chọn metric theo cách embedding model được huấn luyện và tài liệu của provider:

| Engine | Giá trị thường dùng | Ý nghĩa |
|---|---|---|
| Elasticsearch | `cosine` | Độ tương đồng góc; thường là điểm bắt đầu cho text embedding. |
| Elasticsearch | `l2_norm` | Khoảng cách Euclidean; giá trị distance thấp hơn tương ứng gần hơn. |
| Elasticsearch | `dot_product` | Tích vô hướng; cần tuân theo yêu cầu chuẩn hóa của engine/model. |
| OpenSearch | `cosinesimil` | Cosine similarity. |
| OpenSearch | `l2` | Euclidean distance. |
| OpenSearch | `innerproduct` | Inner product. |
| OpenSearch | `l1`, `linf` | Manhattan và Chebyshev distance. |

Không so sánh score thô của hai engine như cùng một thang đo. Engine có thể chuyển distance thành `_score` theo quy tắc riêng; điều cần so sánh là thứ hạng và chất lượng truy xuất trên cùng bộ query.

## 5. Thêm dependency Spring AI

Spring AI 2.1 cung cấp starter riêng cho mỗi backend. Quản lý version bằng Spring AI BOM tương thích với Spring Boot của dự án; không tự trộn các phiên bản artifact.

### 5.1. Elasticsearch

Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-elasticsearch</artifactId>
</dependency>
```

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-elasticsearch'
}
```

### 5.2. OpenSearch

Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-opensearch</artifactId>
</dependency>
```

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-opensearch'
}
```

Cả hai starter cần một `EmbeddingModel` bean đã được cấu hình. Starter vector store không tự cung cấp model embedding.

## 6. Cấu hình ElasticsearchVectorStore

Elasticsearch client sử dụng các thuộc tính `spring.elasticsearch.*`; cấu hình vector store nằm dưới `spring.ai.vectorstore.elasticsearch.*`.

Ví dụ:

```yaml
spring:
  elasticsearch:
    uris: https://elasticsearch.example.internal:9200
    username: ${ELASTICSEARCH_USERNAME}
    password: ${ELASTICSEARCH_PASSWORD}
    connection-timeout: 2s
    socket-timeout: 30s
  ai:
    vectorstore:
      elasticsearch:
        index-name: knowledge-chunks
        dimensions: 1536
        similarity: cosine
        embedding-field-name: embedding
        initialize-schema: false
```

Các thuộc tính quan trọng:

| Property | Ý nghĩa |
|---|---|
| `spring.elasticsearch.uris` | Danh sách endpoint Elasticsearch. |
| `spring.elasticsearch.username/password` | Thông tin xác thực client. |
| `spring.elasticsearch.connection-timeout` | Thời gian chờ kết nối. |
| `spring.elasticsearch.socket-timeout` | Thời gian chờ socket. |
| `spring.ai.vectorstore.elasticsearch.index-name` | Tên index lưu Document và embedding. |
| `spring.ai.vectorstore.elasticsearch.dimensions` | Số chiều vector. |
| `spring.ai.vectorstore.elasticsearch.similarity` | `cosine`, `l2_norm` hoặc `dot_product`. |
| `spring.ai.vectorstore.elasticsearch.embedding-field-name` | Tên field vector. |
| `spring.ai.vectorstore.elasticsearch.initialize-schema` | Cho phép adapter tự tạo index/schema. |

Trong Spring AI 2.1, schema initialization là opt-in và mặc định `false`. Khi index đã được tạo qua template/migration riêng, giữ `initialize-schema: false`. Nếu muốn Spring AI tự tạo mapping cơ bản, bật `true` và xác nhận mapping được tạo đúng với dimension/metric của model.

Nếu cần analyzer, custom field, nested object hoặc vector index options riêng, nên tạo index bằng Elasticsearch client trước khi kết nối adapter. Custom mapping của index hiện hữu không tự được viết lại chỉ vì thay đổi property ở ứng dụng.

## 7. Cấu hình OpenSearchVectorStore

OpenSearch cấu hình kết nối và vector store dưới `spring.ai.vectorstore.opensearch.*`.

Ví dụ self-managed:

```yaml
spring:
  ai:
    vectorstore:
      opensearch:
        uris: https://opensearch.example.internal:9200
        username: ${OPENSEARCH_USERNAME}
        password: ${OPENSEARCH_PASSWORD}
        index-name: knowledge-chunks
        dimensions: 1536
        similarity-function: cosinesimil
        use-approximate-knn: true
        initialize-schema: false
        connect-timeout: 2s
        read-timeout: 30s
        aws:
          enabled: false
```

`aws.enabled: false` hữu ích cho self-managed cluster nếu AWS SDK có mặt trên classpath do dependency khác. Nếu không, auto-configuration có thể chọn nhánh AWS authentication theo điều kiện classpath/configuration.

Các thuộc tính chính:

| Property | Ý nghĩa |
|---|---|
| `uris` | Endpoint OpenSearch. |
| `username/password` | Basic authentication nếu cluster dùng cách này. |
| `index-name` | Tên index lưu vector. |
| `dimensions` | Dimension dùng cho validation và mapping. |
| `similarity-function` | `cosinesimil`, `l1`, `l2`, `linf`, `innerproduct`. |
| `use-approximate-knn` | Bật HNSW approximate k-NN; `false` dùng exact brute-force theo implementation. |
| `mapping-json` | Custom JSON mapping khi adapter tạo index mới. |
| `initialize-schema` | Cho phép adapter tự tạo mapping/index. |
| `connect-timeout/read-timeout` | Timeout kết nối và phản hồi. |
| `path-prefix` | Prefix khi API đi qua reverse proxy. |
| `ssl-bundle` | SSL bundle do Spring Boot quản lý. |
| `aws.*` | Cấu hình truy cập Amazon OpenSearch Service. |

Trong Spring AI 2.1, `initialize-schema` mặc định `false`; `use-approximate-knn` mặc định `false`. Nếu muốn ANN HNSW, hãy bật rõ ràng và kiểm tra engine/method mà mapping thực tế sử dụng. Nếu muốn exact search trên tập nhỏ hoặc để làm baseline, giữ chế độ exact.

### 7.1. Lưu ý về mapping-json

`mapping-json` cho phép kiểm soát mapping index khi `OpenSearchVectorStore` tạo index. Nếu mapping đã có dimension cố định, property `dimensions` phải trùng với giá trị đó; property không ghi đè một dimension cố định trong JSON mapping. Nếu muốn adapter thay placeholder dimension, dùng placeholder theo cú pháp được tài liệu Spring AI phiên bản tương ứng hỗ trợ.

Custom mapping chỉ được áp dụng khi adapter tạo index. Nó không thay đổi mapping của index đã tồn tại. Với index production đã có dữ liệu, thay đổi type hoặc dimension thường cần index mới và migration/reindex.

## 8. Dùng VectorStore API chung

Sau khi cấu hình một backend, service có thể phụ thuộc vào `VectorStore`:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index() {
        List<Document> documents = List.of(
            new Document(
                "spring-ai-vector-001",
                "Spring AI cung cấp VectorStore để lưu và truy vấn embedding.",
                Map.of(
                    "sourceId", "spring-ai-guide",
                    "category", "framework",
                    "status", "PUBLISHED"
                )
            )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.70)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`add` nhận nội dung và metadata; adapter dùng `EmbeddingModel` được cấu hình để tạo vector rồi ghi vào index. Khi search bằng query text, adapter tạo query embedding và thực hiện truy vấn vector. Hãy giữ cùng model/version, dimension và preprocessing giữa ingestion với query.

Ví dụ trên giả định chỉ có một bean `VectorStore`. Nếu cả Elasticsearch và OpenSearch cùng được cấu hình trong một application context, cần đặt bean có qualifier rõ ràng hoặc dùng profile để chọn backend.

## 9. Metadata filtering

Spring AI cung cấp `FilterExpressionBuilder` và filter expression dạng chuỗi. Hai adapter chuyển biểu thức portable thành truy vấn filter riêng của engine.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public List<Document> searchPublished(
        VectorStore vectorStore,
        String question,
        String authenticatedTenantId) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();
    var filter = b.and(
        b.eq("tenantId", authenticatedTenantId),
        b.eq("status", "PUBLISHED"),
        b.in("category", "engineering", "platform")
    ).build();

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .filterExpression(filter)
        .build();

    return vectorStore.similaritySearch(request);
}
```

Với Elasticsearch, Spring AI chuyển filter portable thành Elasticsearch Query string query trên metadata. Với OpenSearch, adapter cũng chuyển filter sang Query string query tương ứng.

Các biểu thức này giúp dùng chung logic cơ bản, nhưng không đảm bảo mọi capability filter native của từng engine đều được expose. Ví dụ, OpenSearch có efficient k-NN filtering với một số engine/method/version khi filter nằm bên trong `knn` clause. Filter được chuyển qua abstraction `VectorStore` không đồng nghĩa ứng dụng đang sử dụng mọi tối ưu native đó.

`authenticatedTenantId` phải được lấy từ principal/security context ở server. Không nhận tenant, role hoặc filter expression nguyên vẹn từ client. Metadata filter không thay thế authorization; hãy xác minh quyền đọc trên nguồn chuẩn trước khi trả chunk hoặc đưa nó vào LLM.

## 10. Exact k-NN và approximate k-NN

Hai engine đều có đường tìm kiếm exact và approximate, nhưng tên property và cách triển khai khác nhau.

### 10.1. Elasticsearch

Elasticsearch lưu dense vector trong `dense_vector`. Vector có thể được dùng trong `script_score` để tính exact similarity bằng cách quét tập document đã lọc. Với ANN, field vector được index và truy vấn bằng kNN search.

Indexing vector có chi phí CPU, bộ nhớ và thời gian ingest. Cấu hình index options, quantization và thuật toán nội bộ phụ thuộc phiên bản Elastic và loại vector. Không giả định một index mapping được tạo trên phiên bản cũ có cùng chiến lược vật lý như phiên bản mới.

### 10.2. OpenSearch

OpenSearch k-NN plugin hỗ trợ exact và approximate search. `OpenSearchVectorStore` dùng `use-approximate-knn` để chọn chế độ theo implementation. Với ANN, mapping `knn_vector` có thể chỉ định method/engine như HNSW với Lucene hoặc Faiss.

OpenSearch có các cách áp dụng filter khác nhau:

- Efficient k-NN filtering: filter được áp dụng trong quá trình ANN search; khả năng hỗ trợ phụ thuộc engine, method và phiên bản.
- Post-filter: filter sau khi ANN tạo ứng viên; kết quả có thể ít hơn K nếu filter quá chặt.
- Scoring script: lọc trước rồi tính exact similarity trên tập con; có thể chậm khi tập con lớn.

Ví dụ OpenSearch hiện hỗ trợ efficient filter với Lucene HNSW từ 2.4+, Faiss HNSW từ 2.9+ và Faiss IVF từ 2.10+. NMSLIB đã deprecated. Hãy kiểm tra phiên bản server và engine cụ thể trước khi thiết kế truy vấn.

### 10.3. Chọn chế độ dựa trên workload

| Workload | Hướng bắt đầu |
|---|---|
| Corpus nhỏ, cần ground truth | Exact search. |
| Corpus lớn, ưu tiên latency | ANN HNSW hoặc engine phù hợp, đo Recall@K. |
| Filter chọn lọc mạnh | Kiểm tra filter execution mode và số candidate; có thể exact search trên tập con nhanh hơn. |
| Hybrid keyword + vector | Native hybrid/retriever API của engine. |
| Cần so sánh chất lượng | Exact search làm baseline, ANN làm candidate retrieval. |

Không bật ANN chỉ vì index hỗ trợ nó. Hãy so sánh latency, recall, memory, indexing cost và tỷ lệ kết quả sau filter.

## 11. Hybrid search: kết hợp BM25 và vector

Vector search hiểu ý nghĩa nhưng có thể yếu khi cần khớp chính xác mã, tên riêng, SKU, phiên bản hoặc chuỗi kỹ thuật. BM25/lexical search mạnh ở token, phrase, analyzer và synonym nhưng có thể bỏ sót câu hỏi diễn đạt khác. Hybrid search chạy cả hai nhánh rồi hợp nhất kết quả.

```mermaid
flowchart TD
    Q["User query"] --> A["Lexical branch: BM25"]
    Q --> B["Semantic branch: query embedding + kNN"]
    A --> C["Candidate documents"]
    B --> C
    C --> D["Fusion: RRF or normalized scores"]
    D --> E["Optional reranker"]
    E --> F["Final ranked results"]
```

Không cộng trực tiếp BM25 score và vector score nếu chưa chuẩn hóa, vì hai score có phân bố và ý nghĩa khác nhau. Reciprocal Rank Fusion (RRF) là điểm bắt đầu tốt: nó hợp nhất theo thứ hạng của mỗi nhánh thay vì so sánh score thô.

### 11.1. Hybrid search trên Elasticsearch

Elasticsearch hỗ trợ retriever tree để kết hợp `standard` lexical query và `knn` retriever. Ví dụ RRF:

```json
GET knowledge-es/_search
{
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "multi_match": {
                "query": "ERR-1042 không thể kết nối database",
                "fields": ["title^3", "content"]
              }
            }
          }
        },
        {
          "knn": {
            "field": "embedding",
            "query_vector": [0.12, 0.34, 0.56],
            "k": 50,
            "num_candidates": 200
          }
        }
      ],
      "rank_window_size": 50,
      "rank_constant": 60
    }
  },
  "size": 10
}
```

Vector trong ví dụ chỉ minh họa hình dạng request; phải thay bằng query embedding đúng dimension của index. `rank_window_size` điều khiển số kết quả mỗi nhánh đưa vào fusion; `rank_constant` ảnh hưởng mức đóng góp của tài liệu ở các rank thấp hơn.

Elasticsearch cũng có linear retriever để kết hợp score sau normalization và các workflow semantic/hybrid khác. Chọn RRF khi chưa có cơ sở hiệu chỉnh score; chỉ chuyển sang weighted/linear fusion khi có tập đánh giá và biết tác động của từng nhánh.

### 11.2. Hybrid search trên OpenSearch

OpenSearch hỗ trợ `hybrid` query kết hợp nhiều query clause. Search pipeline có thể dùng `normalization-processor` để chuẩn hóa score rồi kết hợp; `score-ranker-processor` hỗ trợ RRF trên các phiên bản có plugin phù hợp.

Tạo search pipeline dùng min-max normalization và arithmetic mean:

```json
PUT /_search/pipeline/knowledge-hybrid-pipeline
{
  "description": "Normalize BM25 and vector scores before combining",
  "phase_results_processors": [
    {
      "normalization-processor": {
        "normalization": {
          "technique": "min_max"
        },
        "combination": {
          "technique": "arithmetic_mean",
          "parameters": {
            "weights": [0.4, 0.6]
          }
        }
      }
    }
  ]
}
```

Gọi hybrid query:

```json
GET knowledge-os/_search?search_pipeline=knowledge-hybrid-pipeline
{
  "query": {
    "hybrid": {
      "queries": [
        {
          "multi_match": {
            "query": "ERR-1042 không thể kết nối database",
            "fields": ["title^3", "content"]
          }
        },
        {
          "knn": {
            "embedding": {
              "vector": [0.12, 0.34, 0.56],
              "k": 50
            }
          }
        }
      ]
    }
  },
  "size": 10
}
```

OpenSearch hybrid query được giới thiệu từ 2.11. `normalization-processor` có từ 2.10; RRF score ranker processor có từ 2.19. Các phiên bản mới còn có fusion mode và thay đổi capability theo release. Hãy chọn cách fusion phù hợp với server version thay vì sao chép query từ tài liệu latest sang cluster cũ.

### 11.3. Vai trò của Spring AI trong hybrid search

`VectorStore.similaritySearch()` tập trung vào truy xuất vector. Nó không phải một API portable để biểu diễn mọi query DSL của Elasticsearch/OpenSearch, search pipeline hay retriever tree.

Khi cần hybrid search:

1. Dùng Spring AI `EmbeddingModel` để tạo query embedding nếu engine không tự tạo embedding.
2. Dùng native Elasticsearch/OpenSearch client để gửi request hybrid.
3. Đưa phần gọi native vào adapter/service riêng.
4. Ánh xạ kết quả native về DTO chung của ứng dụng.
5. Giữ riêng lexical score, vector score, rank từng nhánh và final score để debug.

Không nhồi toàn bộ query DSL vào metadata filter hoặc cố ép `VectorStore` thành một abstraction bao phủ mọi tính năng search.

## 12. Upsert và quản lý ID

Elasticsearch và OpenSearch adapters của Spring AI hỗ trợ `upsert(List<EmbeddedDocument>)` trong phiên bản 2.1. API này nhận `Document` cùng embedding đã được ứng dụng tính trước; ghi lại cùng ID sẽ thay thế document hiện tại trong các điều kiện hỗ trợ của implementation.

Với OpenSearch, upsert phụ thuộc `manageDocumentIds=true` (mặc định). Nếu để OpenSearch tự sinh ID, adapter không thể thay thế một document theo ID nghiệp vụ mà ứng dụng không quản lý.

ID nên ổn định, ví dụ:

```text
sourceId + ":" + sourceRevision + ":" + chunkIndex
```

Hoặc dùng UUID deterministic/content hash theo chiến lược của ứng dụng. ID ổn định giúp retry ingestion không tạo duplicate ngoài ý muốn và giúp xóa các chunk thuộc một revision.

Nếu cần dùng vector do pipeline khác tạo, có thể gọi `upsert` với `EmbeddedDocument` khi backend hỗ trợ. Nếu dùng `add`, adapter sẽ tạo embedding bằng `EmbeddingModel` đã cấu hình.

## 13. Quản lý index, mapping và migration

Index của search engine là schema có vòng đời. Một số thay đổi như thêm field có thể thực hiện trực tiếp; thay đổi kiểu field, dimension vector hoặc cấu hình vector index thường cần index mới và reindex.

### 13.1. Tách index theo version

Một cách triển khai an toàn là dùng index versioned:

```text
knowledge-chunks-v1
knowledge-chunks-v2
knowledge-chunks-current  -> alias
```

Quy trình migration:

1. Tạo index v2 với mapping mới, dimension và similarity đã xác nhận.
2. Rebuild chunk/embedding hoặc copy dữ liệu nếu vector space còn tương thích.
3. Chạy kiểm thử query, filter, aggregation và authorization.
4. So sánh recall, latency và kết quả hybrid với index hiện tại.
5. Chuyển alias `knowledge-chunks-current` sang v2 bằng thao tác alias phù hợp.
6. Theo dõi sau chuyển đổi và giữ v1 trong khoảng rollback.
7. Xóa v1 sau khi hết thời gian giữ và xác nhận không còn consumer sử dụng.

Alias giúp ứng dụng dùng tên ổn định trong khi index vật lý được thay đổi. Kiểm tra alias và write alias riêng nếu ingestion và query có yêu cầu khác nhau.

### 13.2. Bulk ingestion và refresh

Không nên index từng chunk bằng một HTTP request nhỏ nếu có thể gửi batch. Dùng batching strategy phù hợp với số token/payload, giới hạn provider embedding và giới hạn bulk request của cluster.

Refresh làm document mới có thể tìm kiếm được, nhưng refresh quá thường xuyên làm tăng chi phí segment và merge. Trong bulk ingestion, có thể tạm điều chỉnh refresh interval hoặc dùng cơ chế bulk phù hợp, sau đó refresh khi cần xác nhận index. Đừng đặt `refresh=wait_for` cho từng document trong luồng throughput cao nếu không cần read-after-write ngay lập tức.

### 13.3. Mapping không tự thay đổi khi đổi property

Nếu index đã tồn tại, đổi `dimensions`, `similarity` hoặc `mapping-json` trong `application.yml` không tự sửa mapping cũ. Tạo index mới hoặc thực hiện migration được engine hỗ trợ. Không ghi vector dimension khác vào field cũ.

## 14. Bảo mật và phân quyền

Elasticsearch và OpenSearch thường chứa nhiều loại dữ liệu dùng chung. Cần thiết kế quyền theo index, document và field phù hợp với engine/license/deployment đang dùng.

- Dùng TLS khi truyền dữ liệu và xác thực bằng service account riêng.
- Cấp quyền tối thiểu: ingestion cần quyền ghi index; query service chỉ cần quyền đọc/search nếu có thể tách.
- Không để client gửi tùy ý index name, tenant filter hoặc query DSL.
- Lấy `tenantId` và access scope từ identity đã xác thực ở server.
- Lưu metadata phục vụ filter nhưng vẫn kiểm tra quyền nguồn chuẩn trước khi trả nội dung.
- Tránh đưa API key/password vào YAML commit; dùng secret manager hoặc biến môi trường.
- Hạn chế quyền truy cập native client vì native API có thể thực hiện thao tác rộng hơn `VectorStoreRetriever`.
- Xem xét snapshot, backup và log search như dữ liệu nhạy cảm vì chúng có thể chứa nội dung tài liệu và metadata.

Với Amazon OpenSearch Service, authentication/signing và endpoint có thể khác self-managed cluster. Cấu hình Spring AI có nhánh AWS riêng; không giả định basic username/password luôn là cách kết nối duy nhất.

## 15. Kiểm thử và quan sát

Một integration test nên chạy trên đúng engine và version mà ứng dụng triển khai. Test với mock hoặc `SimpleVectorStore` chỉ kiểm tra logic chung; nó không xác nhận mapping, query DSL, filter hay ANN engine native.

Các kiểm tra nên có:

| Nhóm | Kiểm tra |
|---|---|
| Schema | Index tồn tại, field vector đúng type, dimension và similarity. |
| Ingestion | Add/upsert tạo document, metadata và ID đúng. |
| Retrieval | Query trả về source/chunk mong đợi trong Top K. |
| Filter | Tenant, category, status và range filter hoạt động đúng. |
| Update/delete | Retry với ID ổn định không tạo duplicate; xóa đúng chunk. |
| Hybrid | Lexical-only, vector-only và hybrid có ranking phù hợp. |
| Security | User/tenant không truy cập được document ngoài phạm vi. |
| Performance | Đo p95/p99, throughput, memory, refresh/merge và recall. |
| Migration | Alias switch và rollback không làm mất dữ liệu. |

Theo dõi ít nhất:

- Request rate, latency p50/p95/p99 và error rate.
- Embedding latency, quota/rate limit và retry.
- Indexing throughput, bulk failures và refresh time.
- Search thread pool, rejected tasks, queue và node heap.
- Vector index size, segment/merge hoặc k-NN graph memory theo engine.
- Số kết quả sau filter, empty-result rate và Recall@K trên tập đánh giá.

Spring AI có observability cho thao tác `VectorStore`; engine metrics vẫn cần được theo dõi riêng. Metric adapter không thay thế monitoring node, shard, JVM, disk và search thread pool.

## 16. Chọn engine theo yêu cầu

| Nhu cầu | Hướng cân nhắc |
|---|---|
| Tổ chức đã chuẩn hóa Elastic Stack và Elastic Cloud | ElasticsearchVectorStore để tích hợp với index/search hiện có. |
| Muốn dùng nền tảng Apache 2.0 và hệ sinh thái OpenSearch | OpenSearchVectorStore. |
| Cần lexical + vector + RRF/retriever tree theo Elastic | Dùng Elasticsearch native retriever API bên cạnh Spring AI. |
| Cần hybrid query/search pipeline trong OpenSearch | Dùng native hybrid query và pipeline theo version/plugin. |
| Cần API vector CRUD cơ bản, code ít phụ thuộc engine | Dùng `VectorStore` abstraction. |
| Cần filter ANN native, mapping hoặc plugin đặc thù | Dùng native client adapter và integration test theo engine. |
| Chỉ cần vector storage/search và không cần full-text ecosystem | So sánh PGvector, Qdrant, Milvus theo workload trước khi chọn search engine tổng quát. |

Không chọn theo tên sản phẩm hoặc benchmark tổng quát. Hãy dùng cùng corpus, model, dimension, query set, filter và SLO để so sánh hai engine.

## 17. Các lỗi thường gặp

- **Dùng nhầm starter hoặc client:** Elasticsearch và OpenSearch có adapter riêng. Dùng đúng artifact theo server.
- **Coi hai engine tương thích hoàn toàn:** `dense_vector` và `knn_vector` có mapping khác nhau; hybrid API cũng khác. Quản lý schema và client riêng.
- **Không cấu hình dimension rõ ràng:** model và index có thể không khớp. Xác minh dimension trước ingestion.
- **Đổi mapping qua application properties trên index đã tồn tại:** mapping cũ không tự thay đổi. Tạo index version mới và reindex.
- **Cho rằng initialize-schema tự bật:** Spring AI 2.1 mặc định không tự khởi tạo schema. Bật rõ hoặc quản lý DDL/mapping riêng.
- **Không bật ANN khi cần:** OpenSearch adapter mặc định `use-approximate-knn=false`. Chọn chế độ có chủ đích và benchmark.
- **Bật ANN mà không đo recall:** latency có thể giảm nhưng bỏ sót kết quả. So sánh exact baseline với ANN.
- **Dùng filter portable rồi kỳ vọng mọi native filter optimization:** filter converter không biểu diễn mọi engine capability. Dùng native query khi cần efficient k-NN filtering.
- **Cộng BM25 score với vector score trực tiếp:** hai thang điểm khác nhau. Dùng RRF hoặc normalization có đánh giá.
- **Nghĩ VectorStore API có hybrid search portable:** hybrid retriever và search pipeline là native capability. Đặt trong adapter/service riêng.
- **Không quản lý ID OpenSearch:** upsert cần ID do ứng dụng quản lý. Dùng stable IDs và kiểm tra `manageDocumentIds`.
- **Dùng AWS auto-configuration cho self-managed cluster:** AWS SDK trên classpath có thể kích hoạt nhánh AWS. Đặt `aws.enabled=false` khi cần.
- **Tạo quá nhiều index/alias không có lifecycle:** tăng shard overhead và gây khó quản trị. Định nghĩa retention và rollover.
- **Chỉ test bằng SimpleVectorStore:** không phát hiện lỗi mapping, query DSL, filter hoặc plugin. Có integration test trên server thực.
- **Không đo refresh/merge và heap:** vector indexing có thể tiêu thụ nhiều memory/CPU. Theo dõi cả cluster metrics và query SLO.

## 18. Checklist triển khai

- [ ] Xác định rõ chọn Elasticsearch hay OpenSearch theo hệ sinh thái đang vận hành.
- [ ] Dùng Spring AI BOM và starter đúng backend/version.
- [ ] Cấu hình `EmbeddingModel` và xác minh model/version/dimension.
- [ ] Tạo mapping đúng: `dense_vector` cho Elasticsearch hoặc `knn_vector` cho OpenSearch.
- [ ] Chọn similarity function theo embedding model.
- [ ] Quyết định exact hay approximate k-NN và benchmark Recall@K.
- [ ] Đặt `initialize-schema` có chủ đích; không kỳ vọng nó sửa mapping cũ.
- [ ] Thiết kế metadata và filter từ identity server-side.
- [ ] Dùng stable document IDs và kiểm tra upsert capability.
- [ ] Dùng native client cho hybrid search, RRF và query DSL đặc thù.
- [ ] Đánh giá refresh, bulk indexing, memory và index lifecycle.
- [ ] Có integration test trên đúng engine/plugin/version.
- [ ] Theo dõi latency, throughput, error rate, node health và retrieval quality.
- [ ] Có kế hoạch index versioning, alias switch và rollback.

Elasticsearch và OpenSearch phù hợp khi vector search là một phần của hệ thống tìm kiếm rộng hơn. Spring AI giúp chuẩn hóa vòng đời `Document` và các thao tác vector cơ bản; native API của từng engine vẫn cần thiết cho hybrid search, ranking và tối ưu truy vấn chuyên sâu. Khi giữ rõ ranh giới đó, ứng dụng có thể tận dụng hạ tầng search hiện có mà vẫn kiểm soát được dimension, mapping, recall, latency và khả năng nâng cấp.

## Tài liệu tham khảo

- [Spring AI 2.1 Reference: Elasticsearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html)
- [Spring AI 2.1 Reference: OpenSearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html)
- [Elasticsearch Documentation: Dense vector field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Elasticsearch Documentation: Hybrid search](https://www.elastic.co/docs/solutions/search/hybrid-search)
- [Elasticsearch Documentation: RRF retriever](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers/rrf-retriever)
- [OpenSearch Documentation: k-NN vector search](https://docs.opensearch.org/latest/vector-search/)
- [OpenSearch Documentation: Filtering vector search results](https://docs.opensearch.org/latest/vector-search/filter-search-knn/)
- [OpenSearch Documentation: Hybrid search](https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/)
- [OpenSearch Documentation: Normalization processor](https://docs.opensearch.org/latest/search-plugins/search-pipelines/normalization-processor/)
