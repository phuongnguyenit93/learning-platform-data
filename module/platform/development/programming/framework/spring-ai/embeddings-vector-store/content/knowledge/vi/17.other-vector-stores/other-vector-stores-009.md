# Lập bảng đối chiếu khả năng và xác định thao tác cần client gốc

Spring AI hỗ trợ nhiều vector store để ứng dụng có thể dùng chung các thao tác ingestion và similarity search. Tuy nhiên, một API chung không làm cho các backend có cùng mô hình dữ liệu hoặc cùng khả năng. Redis có thể kết hợp vector search với full-text search; Elasticsearch và OpenSearch có query DSL, analyzer và aggregation; Neo4j kết hợp vector với quan hệ đồ thị; MongoDB Atlas tìm vector trong document; Pinecone tổ chức dữ liệu theo index và namespace; Weaviate hỗ trợ hybrid retrieval và named vectors.

VectorStore giúp mã nghiệp vụ gọi các thao tác phổ biến mà không phụ thuộc trực tiếp vào từng database. Khi cần một khả năng riêng của backend, ứng dụng có thể dùng native client mà integration cung cấp qua getNativeClient(), hoặc cấu hình client riêng nếu integration không expose client đó. Quyết định này nên dựa trên capability matrix: thao tác nào đã được API chung hỗ trợ, thao tác nào có cấu hình riêng trong Spring AI, và thao tác nào thực sự cần API gốc.

Bài học sử dụng Spring AI 2.1.0 làm mốc tham chiếu. Danh sách integration, starter và khả năng cụ thể có thể thay đổi theo phiên bản Spring AI, server và client library. Khi triển khai, hãy đối chiếu đúng phiên bản đang dùng.

Sau bài học, bạn có thể:

- Phân biệt API VectorStore với API native của backend.
- Nhóm các vector store theo mô hình dữ liệu và thế mạnh tìm kiếm.
- Đối chiếu filter, hybrid search, index, namespace, partition và graph retrieval.
- Nhận biết các thao tác có thể dùng API chung và thao tác cần native client.
- Kiểm tra getNativeClient() an toàn bằng Optional.
- Nhận diện các capability opt-in như upsert và tìm kiếm bằng query embedding tự cung cấp.
- Thiết kế adapter để giới hạn phụ thuộc backend trong ứng dụng Spring Boot.
- Chọn vector store dựa trên workload, dữ liệu, vận hành và khả năng mở rộng.

## 1. Ranh giới giữa VectorStore API và native client

### 1.1. Các thao tác phổ biến của VectorStore

VectorStore là abstraction ở tầng ứng dụng. Các thao tác cốt lõi gồm:

| Thao tác | Mục đích |
|---|---|
| add(List<Document>) | Ghi Document; store dùng EmbeddingModel đã cấu hình để tạo vector |
| upsert(List<EmbeddedDocument>) | Ghi Document cùng embedding đã có sẵn; chỉ hoạt động ở store đã triển khai capability này |
| delete(List<String>) | Xóa theo ID |
| delete(Filter.Expression) | Xóa theo metadata filter nếu backend hỗ trợ biểu thức tương ứng |
| similaritySearch(SearchRequest) | Tìm kiếm theo query text, topK, threshold và filter |
| similaritySearch(float[], SearchRequest) | Tìm kiếm bằng query vector do ứng dụng cung cấp; chỉ hoạt động ở store đã triển khai |
| getNativeClient() | Trả về native client dưới dạng Optional nếu implementation cung cấp |

VectorStoreRetriever cung cấp bề mặt chỉ đọc để thành phần chỉ cần tìm kiếm không có quyền gọi các thao tác mutation. Có thể inject VectorStoreRetriever vào RAG service và giữ VectorStore ở ingestion service.

Ví dụ:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.stereotype.Service;

@Service
class DocumentIndexer {

    private final VectorStore vectorStore;

    DocumentIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void index(List<Document> documents) {
        vectorStore.add(documents);
    }
}

@Service
class DocumentRetriever {

    private final VectorStoreRetriever retriever;

    DocumentRetriever(VectorStoreRetriever retriever) {
        this.retriever = retriever;
    }

    List<Document> search(String question) {
        return retriever.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
        );
    }
}
~~~

Việc tách interface giúp giới hạn quyền. Một service chỉ truy xuất không cần phụ thuộc vào add hoặc delete.

### 1.2. API chung không đồng nghĩa mọi capability đều có

Các thao tác phổ biến có thể dùng chung, nhưng API không thể mô tả hết các tính năng riêng của từng backend. Ví dụ:

- Tạo hoặc xóa index, collection, namespace, partition hay search pipeline.
- Chọn analyzer, scoring profile, sparse vector, named vector hoặc hybrid query.
- Chạy aggregation, facet, graph traversal hoặc SQL/CQL tùy biến.
- Điều khiển consistency, durability, replica, TTL hoặc transaction.
- Tối ưu tham số HNSW, IVF, quantization hoặc query plan ở cấp server.
- Quản lý tenant, alias, backup, snapshot và lifecycle.

Trước khi lấy native client, hãy kiểm tra thứ tự sau:

1. VectorStore hoặc VectorStoreRetriever đã có thao tác cần dùng chưa?
2. Integration có property hoặc builder option để cấu hình capability đó chưa?
3. Có API chuyên biệt của Spring AI cho capability đó không?
4. Nếu vẫn chưa đủ, integration có expose native client qua getNativeClient() không?
5. Nếu không có, có thể inject client SDK riêng dùng chung connection/authentication không?

Không nên dùng native client chỉ vì nó có nhiều method hơn. Mỗi lần đi qua native API, mã ứng dụng phải tự chịu trách nhiệm về cú pháp query, mapping, version compatibility và semantics riêng của backend.

### 1.3. getNativeClient() là capability tùy chọn

Trong Spring AI 2.1, VectorStore có method generic:

~~~java
default <T> Optional<T> getNativeClient() {
    return Optional.empty();
}
~~~

Implementation có thể override method này để trả native client. Vì vậy:

- Không giả định mọi VectorStore đều trả client.
- Luôn xử lý trường hợp Optional.empty().
- Lấy đúng kiểu client theo implementation cụ thể.
- Không ép kiểu Object tùy tiện hoặc dùng reflection để gọi API.
- Không đưa native client vào mọi service; giữ nó sau một adapter theo backend.

Ví dụ với một bean Redis cụ thể:

~~~java
@Service
class RedisIndexAdministration {

    private final RedisVectorStore redisVectorStore;

    RedisIndexAdministration(RedisVectorStore redisVectorStore) {
        this.redisVectorStore = redisVectorStore;
    }

    void inspectNativeCapabilities() {
        var nativeClient = redisVectorStore.getNativeClient();

        nativeClient.ifPresentOrElse(
            client -> {
                // Dùng Redis client cho lệnh Redis-specific,
                // chẳng hạn kiểm tra thông tin search index.
            },
            () -> {
                throw new IllegalStateException(
                    "Redis native client is not available"
                );
            }
        );
    }
}
~~~

Đoạn code minh họa cách xử lý Optional; phần gọi lệnh Redis cụ thể phụ thuộc client version được Spring AI quản lý trong dự án.

## 2. Các nhóm vector store trong Spring AI

Spring AI 2.1.0 có nhiều integration, có thể nhóm theo hệ thống dữ liệu nền:

| Nhóm | Backend tiêu biểu | Đặc điểm dữ liệu |
|---|---|---|
| Search engine | Elasticsearch, OpenSearch, Redis, Typesense | Vector search kết hợp full-text, filter, aggregation hoặc query DSL |
| Document database | MongoDB Atlas, Couchbase | Vector nằm trong document; có thể kết hợp truy vấn document và field |
| Graph database | Neo4j | Vector gắn với node; có thể mở rộng bằng quan hệ và Cypher |
| Distributed database | Apache Cassandra | CQL, partition/clustering key, SAI và vector similarity |
| Vector database chuyên dụng | Pinecone, Weaviate, Chroma | Tập trung vào collection/index, vector, metadata và retrieval |
| Cloud search/managed retrieval | Azure AI Search, Amazon Bedrock Knowledge Bases | Dịch vụ quản lý index hoặc retrieval pipeline |
| Database có vector capability | MariaDB, Oracle, Oracle Coherence, GemFire | Kết hợp vector với dữ liệu và cơ chế truy vấn của nền tảng |
| Object storage vector | Amazon S3 Vectors | Vector storage tích hợp dịch vụ lưu trữ AWS |

Ngoài ra, SimpleVectorStore phục vụ demo và kiểm thử; không được thiết kế cho production. Azure Cosmos DB có integration bên ngoài do nhóm Azure Cosmos DB duy trì, không nên nhầm nó với starter vector store nằm trong core Spring AI.

Danh sách trên mô tả các integration được tài liệu Spring AI công bố tại mốc 2.1.0. Không phải mọi integration đều có cùng mức hỗ trợ upsert, query embedding tự cung cấp, filter hoặc native client.

## 3. Bảng đối chiếu capability theo backend

Các cột thế mạnh và khi cần native dưới đây là định hướng lựa chọn. Một capability có thể cần cấu hình builder hoặc property riêng trước khi phải gọi native API.

| Backend | Mô hình và thế mạnh | API chung phù hợp | Khi nên dùng native client |
|---|---|---|---|
| Redis | Hash/JSON, HNSW hoặc FLAT, KNN/range search và full-text | Add, similarity search, filter trên metadata field đã khai báo | FT.CREATE, FT.INFO, FT.SEARCH, aggregation, quản lý index/key/TTL và truy vấn Redis Search đặc thù |
| Elasticsearch | Document index, dense vector, lexical search, analyzer và aggregation | Vector search, filter portable, upsert ở integration hỗ trợ | Custom mapping, analyzer, alias, rescore, script score, aggregation/facet và query DSL |
| OpenSearch | k-NN, lexical/hybrid search, index pipeline và analytics | Vector search, filter portable, lựa chọn exact/approximate qua cấu hình | Query DSL nâng cao, search pipeline, hybrid score normalization, alias, index settings và aggregation |
| MongoDB Atlas | Vector nằm trong document, $vectorSearch và full-text search | Add/search/filter, upsert ở phiên bản hỗ trợ | Aggregation pipeline, compound filter, index definition, projection, join bằng $lookup và thao tác document phức tạp |
| Couchbase | JSON document, Search Service, SQL++ và vector search | Add/search/filter qua SQL++ filter translation | SQL++ tùy biến, SearchIndexManager, FTS/hybrid query, facet và key-value durability |
| Neo4j | Embedding trên node, vector index và graph relationships | Similarity search và filter cơ bản | Cypher traversal, path query, graph expansion, transaction và kết hợp vector result với quan hệ |
| Cassandra | CQL table, partition/clustering key, SAI và JVector | Add/search/filter theo schema hỗ trợ | CQL tùy biến, schema/keyspace, TTL, consistency, batch, partition design và truy vấn dữ liệu nghiệp vụ |
| Pinecone | Index, namespace, dense/sparse vector và metadata | Add/search/filter; namespace cấu hình theo store | Quản lý index/namespace, index statistics, sparse-dense hybrid, query option và thao tác quản trị |
| Weaviate | Collection/object, vector, metadata, hybrid search và multi-tenancy | Add/search/filter theo field đã cấu hình | Named vectors, tenant lifecycle, hybrid BM25/vector, generative search, consistency và query object đặc thù |
| Chroma | Collection, embedding, metadata và vector query | Add/search/filter cơ bản | where_document, include fields, collection lifecycle, persistence và query option riêng |
| Azure AI Search | Search index, vector field, OData filter, lexical/semantic search | Add/search/filter portable | Semantic configuration, scoring profile, facet, suggester, vector profile, index admin và hybrid query nâng cao |
| Amazon Bedrock Knowledge Bases | Retrieval trên knowledge base được AWS quản lý | Similarity search theo cấu hình store | BedrockAgentRuntimeClient cho Retrieve/RetrieveAndGenerate và API quản lý knowledge base bằng control-plane client riêng |
| Typesense | Collection, vector query và text search | Add/search/filter trong phạm vi integration | Multi-search, facet, typo tolerance, sort, grouping và query parameter riêng |
| MariaDB / Oracle / GemFire / Coherence | Vector search nằm trong database hoặc data platform tương ứng | Các thao tác VectorStore mà integration triển khai | SQL, stored procedure, graph/relational join, index management, transaction và tính năng riêng của nền tảng |

### 3.1. Redis: khi cần cả cache, text và vector

Redis Search có thể lưu vector cùng metadata trong Hash hoặc JSON. Integration Spring AI cho phép chọn HNSW hoặc FLAT, distance metric và một số tham số HNSW. Filter portable được chuyển thành Redis query syntax.

Một chi tiết cần lưu ý: metadata field dùng trong filter phải được khai báo với kiểu phù hợp như TAG, TEXT hoặc NUMERIC. RedisVectorStore cũng chỉ trả về những metadata field đã đăng ký trong metadataFields; nếu cần một field xuất hiện trong kết quả, phải khai báo field đó, không chỉ khai báo field lọc.

Native Redis client phù hợp khi cần quản lý index ngoài cấu hình Spring AI, kiểm tra FT.INFO, chạy full-text query, aggregation, radius search hoặc kết hợp với các cấu trúc Redis khác như TTL, stream và cache. Nếu chỉ add Document và similarity search, VectorStore thường đã đủ.

### 3.2. Elasticsearch và OpenSearch: khi retrieval là một phần của search platform

Hai hệ thống này phù hợp với ứng dụng đã có search index, analyzer, lexical query và observability. Spring AI ánh xạ metadata filter portable sang query riêng của từng engine. Điều này không có nghĩa toàn bộ Elasticsearch Query DSL hoặc OpenSearch Query DSL đã được biểu diễn trong SearchRequest.

Native client nên được dùng khi cần:

- Tạo mapping với field type, analyzer hoặc vector configuration đặc thù.
- Quản lý index alias và rollover.
- Dùng hybrid search kết hợp BM25 và vector score theo chiến lược riêng.
- Dùng rescore, script score, pipeline hoặc aggregation/facet.
- Điều khiển exact/approximate k-NN và index settings ở mức thấp.

Elasticsearch và OpenSearch có client SDK riêng. Không dùng client của một engine cho engine còn lại chỉ vì API có nhiều điểm tương tự.

### 3.3. MongoDB Atlas và Couchbase: khi vector gắn với document nghiệp vụ

MongoDB Atlas Vector Search lưu embedding trong document và dùng $vectorSearch trong aggregation pipeline. Spring AI hỗ trợ schema/index cơ bản, filter field được khai báo và truy xuất Document. Nếu cần compound aggregation, $lookup, projection tùy chỉnh hoặc quản trị index phức tạp, native MongoDB client phù hợp hơn.

Couchbase lưu Document trong bucket/scope/collection và sử dụng Search Service. Integration hỗ trợ filter expression được chuyển thành SQL++ filter. Native Couchbase SDK hữu ích khi cần join bằng SQL++, quản lý search index, kết hợp FTS và vector search, hoặc dùng key-value API với durability level.

### 3.4. Neo4j: khi câu trả lời cần quan hệ giữa các thực thể

Neo4j lưu embedding trên node và dùng vector index để tìm node gần query. Điểm mạnh riêng là sau khi tìm được node, ứng dụng có thể đi theo relationship để lấy hệ thống liên quan, chủ sở hữu, dependency, sự kiện hoặc tài liệu tham chiếu.

VectorStore chỉ trả Document theo abstraction. Nếu nghiệp vụ cần truy vấn dạng “tìm dịch vụ tương tự rồi lấy các node phụ thuộc trong hai bước quan hệ”, hãy dùng Neo4j Driver và Cypher qua một graph retrieval adapter.

### 3.5. Cassandra: khi cần phân phối dữ liệu và kiểm soát partition

CassandraVectorStore làm việc với keyspace/table, partition key, clustering key và metadata column. Filter trên metadata column cần cột đó là primary key hoặc có SAI index theo hướng dẫn integration.

Native CqlSession cần thiết khi muốn kiểm soát schema, CQL, TTL, consistency, partition key hoặc kết hợp vector retrieval với bảng nghiệp vụ khác. Cần thiết kế partition key theo access pattern của Cassandra; không dùng vector search để thay thế tư duy phân vùng dữ liệu.

### 3.6. Pinecone, Weaviate và Chroma: khi dùng vector database chuyên dụng

Pinecone tổ chức dữ liệu theo index và namespace. Namespace có thể dùng để tách logical scope, còn metadata filter dùng để giới hạn ứng viên. Native Pinecone client phù hợp với quản trị index, namespace, thống kê, sparse-dense query và các tham số không có trong SearchRequest.

Weaviate tổ chức object trong collection, hỗ trợ vector configuration, metadata filter và các khả năng hybrid. Khi cần named vector, tenant lifecycle, BM25/vector fusion hoặc consistency option, kiểm tra builder/API của integration trước; nếu chưa expose, dùng WeaviateClient.

Chroma phù hợp với mô hình collection và thao tác vector cơ bản. Native client có ích khi cần where_document, các field include, collection lifecycle, persistence hoặc query option riêng mà VectorStore không biểu diễn.

### 3.7. Azure AI Search và Bedrock Knowledge Bases: khi muốn dùng dịch vụ quản lý

Azure AI Search kết hợp vector search với full-text, semantic ranking, OData filter, scoring profile và facet. AzureVectorStore phù hợp cho ingestion và similarity search cơ bản. SearchClient hoặc SearchIndexClient cần thiết khi thiết kế index nâng cao, semantic configuration, scoring profile, suggester hoặc hybrid query.

Amazon Bedrock Knowledge Bases là trường hợp khác: AWS quản lý nhiều phần của ingestion và retrieval pipeline. Spring AI integration tập trung vào similarity search. Khi ứng dụng cần Retrieve hoặc RetrieveAndGenerate với cấu hình riêng, dùng BedrockAgentRuntimeClient; thao tác tạo/sửa knowledge base và data source thuộc control plane, cần client quản lý tương ứng thay vì runtime client.

## 4. Bảng quyết định: thao tác nào cần client gốc?

| Nhu cầu | Dùng API chung trước? | Khi cần native |
|---|---|---|
| Thêm Document và tạo embedding | Có: VectorStore.add | Khi cần bulk API hoặc write option đặc thù |
| Xóa theo ID | Có: VectorStore.delete(List<String>) | Khi cần xóa theo query phức tạp hoặc xóa hàng loạt native |
| Similarity search topK | Có: similaritySearch(SearchRequest) | Khi cần query vector đặc thù, search profile hoặc ranking option riêng |
| Filter metadata cơ bản | Có: Filter.Expression | Khi cần filter operator không portable, nested query hoặc backend-specific expression |
| Upsert embedding có sẵn | Kiểm tra support trước | Khi store chưa triển khai hoặc cần bulk/upsert semantics riêng |
| Tìm kiếm bằng query vector tự cung cấp | Kiểm tra support trước | Khi store chưa triển khai hoặc cần query parameter riêng |
| Hybrid lexical + vector | Chỉ khi integration có expose | Khi cần BM25/vector fusion, RRF, reranking hoặc query pipeline riêng |
| Sparse/named/multiple vectors | Chỉ khi integration có expose | Khi cần chọn vector field, named vector hoặc sparse query |
| Quản lý collection/index/schema | Thường không phải nhiệm vụ của VectorStore API | Dùng client quản trị hoặc migration |
| Aggregation/facet/grouping | Chỉ khi integration có expose | Dùng query DSL hoặc native aggregation |
| Graph traversal/SQL/CQL/joins | Không | Dùng native query API của database |
| Consistency, TTL, durability, replica | Tùy cấu hình integration | Dùng native client khi cần điều khiển vượt cấu hình có sẵn |
| Backup, snapshot, alias, reindex | Không | Dùng API quản trị backend hoặc hạ tầng |

Nguyên tắc là giữ thao tác phổ biến ở API chung và chuyển sang native đúng tại ranh giới capability. Không cần viết lại toàn bộ retrieval service chỉ vì một bước quản trị index cần native client.

## 5. Capability opt-in: upsert và query embedding tự cung cấp

Spring AI 2.1 bổ sung hai thao tác hữu ích khi ứng dụng có embedding pipeline riêng:

- upsert(List<EmbeddedDocument>): ghi Document cùng vector đã tính.
- similaritySearch(float[] queryEmbedding, SearchRequest): tìm kiếm bằng query vector đã tính.

Hai thao tác này không được bảo đảm bởi mọi VectorStore. Mặc định của interface có thể ném UnsupportedOperationException; chỉ gọi sau khi xác nhận implementation có hỗ trợ.

Theo tài liệu Spring AI 2.1.0, hai thao tác này được triển khai ở các store sau:

| Store | Upsert vector có sẵn | Search bằng query vector có sẵn |
|---|---:|---:|
| PGVector | Có | Có |
| Redis | Có | Có |
| Elasticsearch | Có | Có |
| Qdrant | Có | Có |
| OpenSearch | Có | Có |
| Neo4j | Có | Có |
| MongoDB Atlas | Có | Có |
| Typesense | Có | Có |
| MariaDB | Có | Có |
| Chroma | Có | Có |
| Couchbase | Có | Có |

Danh sách này là trạng thái theo Spring AI 2.1.0; cần kiểm tra release đang dùng trước khi dựa vào capability. Không suy luận rằng Cassandra, Pinecone, Weaviate, Azure hoặc Bedrock cũng hỗ trợ chỉ vì chúng implement VectorStore.

Ví dụ:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.EmbeddedDocument;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class PrecomputedEmbeddingService {

    private final VectorStore vectorStore;

    public PrecomputedEmbeddingService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void store(String id, String text, float[] embedding) {
        Document document = Document.builder()
            .id(id)
            .text(text)
            .metadata("embedding_model", "embedding-model-v1")
            .build();

        vectorStore.upsert(
            List.of(new EmbeddedDocument(document, embedding))
        );
    }

    public List<Document> search(float[] queryEmbedding) {
        return vectorStore.similaritySearch(
            queryEmbedding,
            SearchRequest.builder()
                .topK(5)
                .build()
        );
    }
}
~~~

Ví dụ giả định backend được chọn đã triển khai cả hai capability. Nếu không, hãy xử lý UnsupportedOperationException hoặc chọn một integration hỗ trợ.

### 5.1. Đảm bảo cùng embedding space

Vector có cùng số chiều chưa chắc thuộc cùng không gian embedding. Nếu ghi vector từ model A nhưng query bằng model B có cùng dimensions, database có thể vẫn chấp nhận truy vấn nhưng thứ hạng không còn ý nghĩa.

Cần quản lý:

- Model ID và version.
- Dimensions.
- Cấu hình normalize.
- Input type riêng cho document và query nếu provider yêu cầu.
- Metric của index.
- Phiên bản pipeline tiền xử lý.

Nên lưu embedding_model và embedding_version trong metadata hoặc catalog của collection/index. Khi thay model, cần migration hoặc tách index/namespace phù hợp; không trộn vector space chỉ vì dimensions trùng nhau.

## 6. Metadata filter: portable syntax nhưng không portable tuyệt đối

Spring AI có filter DSL để tránh viết query riêng cho từng backend:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

SearchRequest request = SearchRequest.builder()
    .query("Quy trình thu hồi quyền truy cập")
    .topK(10)
    .filterExpression(
        b.and(
            b.eq("tenant_id", "tenant-42"),
            b.eq("status", "published")
        ).build()
    )
    .build();
~~~

Integration chuyển expression thành cú pháp riêng: Redis query syntax, Elasticsearch query string, OpenSearch query, Azure OData, Cassandra CQL, Couchbase SQL++ hoặc filter object của Pinecone. Vì vậy, cùng một biểu thức Java không đảm bảo cùng hiệu năng hoặc cùng semantics ở mọi backend.

Các khác biệt cần kiểm tra:

- Kiểu dữ liệu: TAG/TEXT/NUMERIC, keyword/text, JSON/scalar.
- So sánh null và field không tồn tại.
- Mảng, nested object và toán tử membership.
- Phân biệt case-sensitive/case-insensitive.
- Filter trước hay sau ANN search.
- Field nào cần khai báo hoặc tạo index trước.
- Toán tử nào chưa được integration triển khai.

Tài liệu Spring AI lưu ý một số toán tử như IS NULL và IS NOT NULL chưa có ở mọi vector store. Với Redis, metadata field phải khai báo rõ tên và kiểu; với Cassandra, metadata column cần là primary key hoặc có SAI index; với MongoDB Atlas, metadata filter fields phải được khai báo trong cấu hình index.

### 6.1. Authorization không được giao cho client

Filter tenant và quyền truy cập phải được tạo từ security context phía server. Không ghép chuỗi filter từ input người dùng. Native client cũng không được bỏ qua hard constraint đã xác thực.

Nếu một truy vấn nghiệp vụ cần filter không portable, hãy xây adapter nhận đối tượng điều kiện đã kiểm tra và chuyển sang native query. Không nhận raw query DSL từ HTTP request.

## 7. Ví dụ thiết kế adapter cho native capability

Một service nghiệp vụ không nên biết toàn bộ class của Redis, Elasticsearch, Neo4j hoặc Pinecone. Đặt phần phụ thuộc đó trong adapter riêng:

~~~java
public interface KnowledgeSearchExtensions {

    List<Document> searchWithHybridRanking(
        String question,
        SearchScope scope,
        int topK
    );
}
~~~

Một implementation cho Elasticsearch có thể dùng ElasticsearchVectorStore cho truy vấn thông thường và ElasticsearchClient cho hybrid query nâng cao:

~~~java
public class ElasticsearchKnowledgeSearchExtensions
        implements KnowledgeSearchExtensions {

    private final ElasticsearchVectorStore vectorStore;

    ElasticsearchKnowledgeSearchExtensions(
            ElasticsearchVectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public List<Document> searchWithHybridRanking(
            String question,
            SearchScope scope,
            int topK) {

        // 1. Lấy candidate pool bằng VectorStore.
        // 2. Dùng native ElasticsearchClient nếu cần query DSL,
        //    lexical retrieval, rescore hoặc aggregation.
        // 3. Map kết quả về Document của ứng dụng.
        throw new UnsupportedOperationException(
            "Implement the Elasticsearch-specific query for this deployment"
        );
    }
}
~~~

Đoạn adapter là skeleton minh họa ranh giới kiến trúc, không phải query production hoàn chỉnh. Cấu trúc query DSL phải dựa trên mapping và Elasticsearch Java Client version của dự án.

Lợi ích:

- Service nghiệp vụ chỉ phụ thuộc interface của ứng dụng.
- Có thể thay backend mà không thay toàn bộ luồng nghiệp vụ.
- Native query được gom vào một nơi để kiểm thử và nâng cấp.
- Dễ áp dụng authorization, logging, timeout và error mapping nhất quán.

### 7.1. Không dùng native client để tạo đường đi thứ hai cho mọi thao tác

Nếu một thao tác đã có trong VectorStore, hãy dùng nó trừ khi có lý do đo được để chuyển sang native. Việc duy trì hai đường ghi có thể tạo khác biệt ID, metadata mapping, retry, transaction và observability.

Native path nên được đặt tên theo capability, ví dụ:

- searchWithHybridRanking
- traverseRelatedEntities
- createSearchIndex
- fetchDocumentAggregates
- configureTenantNamespace

Tránh một interface mơ hồ như executeNativeQuery(String query) vì nó khiến tầng nghiệp vụ phụ thuộc trực tiếp vào query language và dễ tạo lỗ hổng injection.

## 8. Bảng chọn backend theo workload

| Workload | Backend nên đưa vào shortlist | Lý do cần xem xét |
|---|---|---|
| Đã có Redis và cần cache + vector + text | Redis | Dùng chung hạ tầng, Redis Search có KNN và full-text |
| Đã có Elasticsearch/OpenSearch | Elasticsearch hoặc OpenSearch | Kết hợp lexical, vector, analyzer và aggregation |
| Dữ liệu nghiệp vụ đã ở MongoDB | MongoDB Atlas | Vector nằm cùng document và aggregation pipeline |
| Cần truy vấn quan hệ nhiều bước | Neo4j | Kết hợp vector candidate với graph traversal |
| Dữ liệu phân tán, write throughput cao | Cassandra | Phân phối theo partition và vector search |
| Muốn dịch vụ vector managed | Pinecone hoặc Weaviate Cloud | Giảm công vận hành database |
| Cần hybrid search và schema object linh hoạt | Weaviate | Vector, metadata và lexical/hybrid retrieval |
| Muốn vector search trong cloud search enterprise | Azure AI Search | OData filter, semantic ranking, scoring profile |
| Đã vận hành Couchbase | Couchbase | Tận dụng document model, SQL++ và Search Service |
| Retrieval do AWS Knowledge Base quản lý | Bedrock Knowledge Bases | Dùng pipeline managed và API runtime của AWS |

Shortlist không thay thế benchmark. Hãy đánh giá cùng dữ liệu, cùng EmbeddingModel, cùng query set, filter, topK, Recall@K, p95 latency, ingestion throughput và chi phí vận hành.

## 9. Quy trình quyết định có cần native client

Trước khi thêm native client vào service, trả lời các câu hỏi:

1. Thao tác có nằm trong VectorStore hoặc VectorStoreRetriever không?
2. Nếu chưa, integration có property hoặc builder option không?
3. Backend có expose native client bằng getNativeClient() không?
4. Native operation có cần thực hiện trong cùng transaction hoặc cùng security scope không?
5. Có thể map kết quả native về Document hoặc DTO của ứng dụng không?
6. Có test cho filter, tenant, version và error handling không?
7. Có theo dõi được latency và lỗi của native path không?
8. Khi nâng Spring AI hoặc SDK, ai chịu trách nhiệm cập nhật adapter?

Chỉ thêm native client khi capability đó mang lại giá trị rõ ràng hoặc API chung không thể biểu diễn yêu cầu. Đừng chuyển toàn bộ code sang native API chỉ để truy cập một tính năng nhỏ.

## 10. Bảo mật và vận hành khi dùng native client

Native client có thể cung cấp quyền rộng hơn VectorStore. Cần quản lý:

- Dùng service account với quyền tối thiểu.
- Tách quyền read/search khỏi quyền create/delete index.
- Không đưa API key, password hoặc raw connection string vào log.
- Dùng TLS và secret manager phù hợp.
- Áp timeout, retry và circuit breaker theo semantics của SDK.
- Giữ tenant filter ở server và kiểm thử bằng nhiều tenant.
- Parameterize query; không nối input vào SQL, CQL, Cypher, OData hoặc query DSL.
- Ghi nhận backend, index/collection, query type và latency mà không log nội dung nhạy cảm.
- Quản lý index/schema qua migration hoặc deployment pipeline.

Nếu native operation thay đổi index mapping hoặc schema, phải đánh giá khả năng tương thích với Spring AI VectorStore. Một index tùy biến có thể không còn phù hợp với giả định schema mặc định của integration.

## 11. Migration giữa các vector store

Chuyển từ backend A sang B không chỉ là thay dependency. Cần ánh xạ:

| Thành phần | Cần kiểm tra khi migrate |
|---|---|
| ID | Định dạng và tính ổn định |
| Content | Field lưu nội dung và quy tắc null/empty |
| Metadata | Nested object, array, kiểu số, null và reserved field |
| Embedding | Dimensions, model/version, normalize và metric |
| Filter | Toán tử được hỗ trợ, null semantics và index metadata |
| Ranking | Similarity/distance score, threshold và tie-breaking |
| ANN index | Loại index, build parameters, recall và latency |
| Multi-tenancy | Namespace, partition, payload filter hoặc tenant key |
| Consistency | Read-after-write, replica và visibility |
| Lifecycle | Delete, upsert, TTL, compaction, backup và restore |

Quy trình migration an toàn:

1. Chốt schema trung lập ở cấp ứng dụng.
2. Xuất dữ liệu kèm stable ID, metadata và embedding profile.
3. Tạo collection/index đích theo dimensions và metric.
4. Nạp dữ liệu và xác minh count, ID, metadata, vector dimension.
5. Chạy query set chuẩn trên cả hai backend.
6. So sánh Recall@K, nDCG, latency và filter correctness.
7. Chạy shadow traffic hoặc canary.
8. Chuyển traffic khi đạt ngưỡng chất lượng.
9. Giữ rollback và chỉ xóa backend cũ sau khi xác nhận phục hồi.

Không so sánh raw similarity score giữa hai backend nếu cách chuẩn hóa khác nhau. Hãy so sánh thứ hạng, relevance judgments và hành vi truy vấn.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Cho rằng mọi VectorStore có cùng tính năng | Gọi method không được implementation hỗ trợ | Kiểm tra capability theo phiên bản |
| Gọi upsert trên mọi store | Có thể nhận UnsupportedOperationException | Xác nhận danh sách store hỗ trợ |
| Gọi getNativeClient() mà không kiểm tra Optional | Không có client hoặc code phụ thuộc implementation | Kiểm tra Optional và dùng đúng kiểu |
| Dùng native client trong mọi service | Phụ thuộc backend lan rộng | Đặt native operation sau adapter |
| Nghĩ filter DSL có semantics giống nhau ở mọi DB | Kết quả lọc khác hoặc query lỗi | Kiểm tra translator và test từng backend |
| Không khai báo metadata field/index | Filter không hoạt động hoặc chậm | Khai báo field và tạo index theo yêu cầu |
| Dùng cùng dimensions nhưng khác embedding model | Search trả kết quả có vẻ hợp lý nhưng sai ngữ nghĩa | Quản lý embedding space/version |
| Dùng query DSL nối chuỗi từ user input | Injection và truy cập sai dữ liệu | Parameterize và tạo filter từ server |
| Dùng SimpleVectorStore trong production | Mất khả năng scale và độ bền dữ liệu | Chọn backend production |
| Đổi backend nhưng giữ nguyên threshold | Similarity score khác semantics | Hiệu chỉnh lại trên relevance set |
| Dùng Bedrock Knowledge Base như store CRUD | Kỳ vọng mutation mà integration không cung cấp | Dùng API quản lý knowledge base phù hợp |
| Quản lý index bằng ứng dụng lúc mọi instance khởi động | Race condition và thay đổi schema ngoài ý muốn | Dùng migration/deployment step |

## Ghi nhớ

- VectorStore chuẩn hóa add, delete và similarity search; VectorStoreRetriever chỉ cung cấp thao tác đọc.
- getNativeClient() là capability tùy chọn và trả Optional; không phải mọi store đều expose client.
- API chung không thay thế query DSL, graph traversal, aggregation, namespace, partition, consistency hay index management.
- Redis phù hợp khi cần kết hợp vector, full-text và cache; Elasticsearch/OpenSearch khi search DSL và hybrid ranking là trọng tâm.
- MongoDB Atlas và Couchbase phù hợp khi vector gắn với document; Neo4j khi cần graph traversal; Cassandra khi cần CQL và phân phối theo partition.
- Pinecone, Weaviate và Chroma có mô hình collection/vector riêng; Azure AI Search và Bedrock Knowledge Bases là các lựa chọn managed.
- Spring AI 2.1.0 hỗ trợ upsert và query embedding tự cung cấp ở một nhóm store cụ thể; luôn xác minh trước khi gọi.
- Metadata filter portable nhưng kiểu dữ liệu, toán tử và hiệu năng vẫn phụ thuộc backend.
- Dùng native client qua adapter, giữ authorization và tenant scope ở server.
- Chọn backend và quyết định native API bằng benchmark cùng workload, không chỉ dựa trên danh sách tính năng.

## Tài liệu tham khảo

- [Spring AI 2.1 – Vector Stores Reference](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore API, VectorStoreRetriever, native client và các integration.
- [Spring AI 2.1.0 GA announcement](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): thay đổi về upsert và tìm kiếm bằng embedding do ứng dụng cung cấp.
- [Spring AI – Redis](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html): metadata field, HNSW/FLAT, full-text search và native Redis client.
- [Spring AI – Elasticsearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html): index mapping, similarity, metadata filter và Elasticsearch client.
- [Spring AI – OpenSearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html): exact/approximate k-NN, filter và OpenSearch client.
- [Spring AI – MongoDB Atlas](https://docs.spring.io/spring-ai/reference/api/vectordbs/mongodb.html): $vectorSearch, index, metadata filter và MongoClient.
- [Spring AI – Couchbase](https://docs.spring.io/spring-ai/reference/api/vectordbs/couchbase.html): bucket/scope/collection, SQL++ filter và Search Service.
- [Spring AI – Neo4j](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html): vector index, graph database và native Driver.
- [Spring AI – Apache Cassandra](https://docs.spring.io/spring-ai/reference/api/vectordbs/apache-cassandra.html): CQL, partition keys, SAI và native CqlSession.
- [Spring AI – Pinecone](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html): index, namespace, metadata filter và native client.
- [Spring AI – Weaviate](https://docs.spring.io/spring-ai/reference/api/vectordbs/weaviate.html): collection/object, metadata filter và native WeaviateClient.
- [Spring AI – Azure AI Search](https://docs.spring.io/spring-ai/reference/api/vectordbs/azure.html): OData filter, index fields và SearchClient.
- [Spring AI – Amazon Bedrock Knowledge Bases](https://docs.spring.io/spring-ai/reference/api/vectordbs/bedrock-knowledge-base.html): managed retrieval và BedrockAgentRuntimeClient.
