# Neo4j khi cần liên kết truy xuất vector với dữ liệu đồ thị

Khi câu hỏi chỉ cần tìm một đoạn văn có ý nghĩa gần với nội dung người dùng nhập, một vector store thông thường có thể đáp ứng tốt. Nhưng nhiều câu hỏi cần thêm quan hệ giữa người, sản phẩm, tổ chức, sự kiện, tài liệu hoặc thành phần hệ thống. Ví dụ: “Những chính sách nào áp dụng cho sản phẩm đang được khách hàng này sử dụng?” cần tìm chính sách bằng ngữ nghĩa, sau đó lần theo quan hệ giữa khách hàng, hợp đồng, sản phẩm và tài liệu.

Neo4j phù hợp với loại bài toán này vì nó kết hợp lưu trữ đồ thị với vector index trong cùng một cơ sở dữ liệu. Spring AI `Neo4jVectorStore` quản lý document, metadata và embedding để tìm kiếm ngữ nghĩa; các node và relationship trong Neo4j bổ sung cấu trúc để ứng dụng mở rộng kết quả qua các thực thể liên quan.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, Neo4j là lựa chọn đáng cân nhắc khi ứng dụng cần vừa truy xuất theo ý nghĩa vừa đi theo quan hệ nhiều bước. Giá trị của nó không chỉ nằm ở việc lưu vector trong graph database, mà ở khả năng kết hợp vector retrieval với Cypher traversal để xây dựng context có quan hệ và có thể giải thích nguồn gốc.

## 1. Khi nào nên chọn Neo4j?

Neo4j lưu dữ liệu theo mô hình graph gồm node, relationship và property. Node biểu diễn thực thể; relationship biểu diễn cách các thực thể liên kết; property lưu thuộc tính của từng node hoặc relationship. Vector embedding có thể được lưu trên node hoặc relationship và được truy vấn qua vector index.

Neo4j hữu ích khi câu hỏi cần phối hợp hai loại thông tin:

- **Ngữ nghĩa:** tìm tài liệu, đoạn văn hoặc thực thể có nội dung gần với câu hỏi.
- **Cấu trúc:** đi theo quan hệ để tìm chủ thể, nguồn, thành phần, phụ thuộc, điều kiện hoặc thực thể liên quan.

Ví dụ:

| Bài toán | Vector retrieval tìm gì? | Graph traversal bổ sung gì? |
|---|---|---|
| Hỗ trợ khách hàng | Đoạn hướng dẫn giải quyết lỗi thanh toán | Khách hàng đang dùng gói nào, giao dịch thuộc đơn hàng nào, lỗi liên quan dịch vụ nào |
| Tra cứu chính sách | Các đoạn chính sách gần với câu hỏi | Chính sách áp dụng cho sản phẩm, quốc gia, nhóm khách hàng hoặc hợp đồng nào |
| Tài liệu kỹ thuật | Đoạn mô tả lỗi hoặc cấu hình | Dịch vụ nào phụ thuộc vào module lỗi, chủ sở hữu và hệ thống bị ảnh hưởng |
| Nghiên cứu | Bài viết hoặc đoạn trích liên quan chủ đề | Tác giả, tổ chức, công trình được trích dẫn và quan hệ giữa các khái niệm |
| Quản lý tri thức doanh nghiệp | Chunk tài liệu có nội dung phù hợp | Quan hệ giữa quy trình, vai trò, hệ thống, tài sản và quy định |

Nếu ứng dụng chỉ cần lưu chunk và tìm kiếm tương đồng đơn giản, không cần mô hình hóa nhiều quan hệ, PGvector hoặc một vector store chuyên dụng khác có thể đơn giản hơn. Neo4j phát huy lợi thế khi graph traversal là một phần thực sự của logic truy xuất.

## 2. Kiến trúc kết hợp Neo4jVectorStore và graph

Spring AI cung cấp `Neo4jVectorStore` để lưu `Document` và thực hiện similarity search. Theo cấu hình mặc định, document được lưu thành node có label `Document`; embedding nằm trong property `embedding`, còn metadata được lưu cùng document. Vector index hỗ trợ tìm kiếm k-nearest-neighbors bằng HNSW.

Ứng dụng có thể mở rộng graph bằng các node nghiệp vụ và relationship do pipeline ingestion tạo ra:

```mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[DocumentReader và Chunking]
    B --> C[Document chunks]
    C --> D[Neo4jVectorStore.add]
    D --> E[(Neo4j Document nodes + vector index)]
    B --> F[Entity / Relation extraction]
    F --> G[(Entity nodes và relationships)]
    E --> H[Vector similarity search]
    G --> I[Cypher graph traversal]
    H --> J[Document candidates]
    J --> I
    I --> K[Graph-enriched context]
    K --> L[LLM / RAG response]
```

Mô hình minh họa:

```text
(:Document {id, text, metadata, embedding})
    -[:MENTIONS]->(:Entity {id, name, kind})
    -[:FROM_SOURCE]->(:Source {id, uri, title})

(:Entity)-[:RELATED_TO {relation, confidence}]->(:Entity)
(:Entity)-[:PART_OF]->(:Product)
(:Customer)-[:USES]->(:Product)
(:Contract)-[:COVERS]->(:Product)
```

`Neo4jVectorStore` quản lý các node document và vector index. Ứng dụng chịu trách nhiệm trích xuất entity, chuẩn hóa định danh, tạo relationship và duy trì graph nghiệp vụ. Vector store không tự suy ra quan hệ `MENTIONS`, `USES` hoặc `RELATED_TO` chỉ từ text của document.

## 3. Tích hợp Neo4jVectorStore với Spring AI

### 3.1. Thêm dependency

Với Spring AI 2.1.x, starter dành cho Neo4j là:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-neo4j</artifactId>
</dependency>
```

Quản lý phiên bản bằng Spring AI BOM của dự án. Tài liệu Spring AI 2.1.0 yêu cầu Neo4j 5.15 trở lên và một `EmbeddingModel` bean để tạo embedding khi thêm document hoặc tìm kiếm bằng query text.

### 3.2. Cấu hình kết nối và vector index

Ví dụ `application.yml`:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:neo4j://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}
  ai:
    vectorstore:
      neo4j:
        initialize-schema: true
        database-name: neo4j
        index-name: spring-ai-document-index
        embedding-dimension: 1536
        distance-type: cosine
        label: Document
        embedding-property: embedding
```

Các property quan trọng:

| Property | Mặc định Spring AI 2.1.0 | Ý nghĩa |
|---|---|---|
| `spring.neo4j.uri` | `neo4j://localhost:7687` | URI kết nối Neo4j |
| `spring.neo4j.authentication.username` | `neo4j` | Tài khoản kết nối |
| `spring.ai.vectorstore.neo4j.initialize-schema` | `false` | Có tạo schema và vector index cần thiết hay không |
| `spring.ai.vectorstore.neo4j.database-name` | `neo4j` | Database được sử dụng |
| `spring.ai.vectorstore.neo4j.index-name` | `spring-ai-document-index` | Tên vector index |
| `spring.ai.vectorstore.neo4j.embedding-dimension` | Lấy từ index hoặc `EmbeddingModel` nếu không cấu hình | Số chiều vector |
| `spring.ai.vectorstore.neo4j.distance-type` | `cosine` | Phép đo tương đồng; hỗ trợ `cosine` và `euclidean` |
| `spring.ai.vectorstore.neo4j.label` | `Document` | Label của node tài liệu |
| `spring.ai.vectorstore.neo4j.embedding-property` | `embedding` | Property lưu vector |

`initialize-schema` mặc định là `false` trong các dòng Spring AI mới. Nếu muốn Spring AI tạo schema/index, phải bật rõ ràng. Trong production, có thể quản lý schema bằng migration riêng; khi đó giữ `false` và triển khai constraint/index theo quy trình hạ tầng. Tránh để nhiều instance ứng dụng cùng tự thay đổi schema khi khởi động.

Dimensions phải khớp với embedding model và vector index. Nếu đổi model hoặc dimensions, cần đánh giá và tạo index/generation mới thay vì ghi vector không tương thích vào cùng một index.

### 3.3. Thêm và tìm kiếm Document

Sau khi Spring Boot cấu hình `EmbeddingModel` và `Neo4jVectorStore`, có thể dùng API chung của Spring AI:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.neo4j.Neo4jVectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeVectorService {

    private final Neo4jVectorStore vectorStore;

    public KnowledgeVectorService(Neo4jVectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index() {
        Document document = Document.builder()
            .id("refund-policy:2026:chunk-001")
            .text("Khách hàng có thể yêu cầu hoàn tiền trong vòng 30 ngày kể từ ngày thanh toán.")
            .metadata(Map.of(
                "tenant_id", "tenant-a",
                "source_id", "refund-policy-2026",
                "language", "vi",
                "document_version", "2026"
            ))
            .build();

        vectorStore.add(List.of(document));
    }

    public List<Document> search(String question, String tenantId) {
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(8)
                .filterExpression("tenant_id == '" + tenantId + "'")
                .build()
        );
    }
}
```

Đoạn `filterExpression` dạng chuỗi trên chỉ minh họa cách truyền filter; trong ứng dụng thực tế nên tạo biểu thức bằng `FilterExpressionBuilder` với tenant ID lấy từ security context đã xác thực. Không nối dữ liệu không tin cậy trực tiếp vào filter expression.

Ví dụ DSL:

```java
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
var filter = b.and(
    b.eq("tenant_id", authenticatedTenantId),
    b.eq("language", "vi")
).build();

List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(8)
        .filterExpression(filter)
        .build()
);
```

Neo4jVectorStore chuyển portable metadata filter của Spring AI thành điều kiện `WHERE` theo cấu trúc metadata của node. Metadata cần được gắn nhất quán vào mọi chunk trong bước ingestion để filter có thể áp dụng đầy đủ.

## 4. Mở rộng graph từ Document node

Sau khi `vectorStore.add(...)` ghi document, ứng dụng có thể tạo các node thực thể và relationship liên quan. Nên dùng ID ổn định cho document và entity để thao tác có thể chạy lại mà không tạo trùng.

Ví dụ một chunk đề cập đến sản phẩm và quy trình:

```text
(:Document {id: "refund-policy:2026:chunk-001"})
  -[:MENTIONS]->(:Entity {id: "product:wallet", name: "Ví điện tử"})
  -[:MENTIONS]->(:Entity {id: "process:refund", name: "Hoàn tiền"})

(:Entity {id: "product:wallet"})
  -[:RELATED_TO {relation: "SUPPORTS"}]->
(:Entity {id: "process:refund"})
```

Có thể tạo relationship bằng Neo4j Java Driver. `Neo4jVectorStore` cung cấp native client là `Driver` thông qua `getNativeClient()`:

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.springframework.ai.vectorstore.neo4j.Neo4jVectorStore;
import org.springframework.stereotype.Service;

@Service
public class DocumentGraphWriter {

    private static final String MERGE_MENTIONS = """
        UNWIND $links AS link
        MATCH (d:Document {id: link.documentId})
        MERGE (e:Entity {id: link.entityId})
        SET e.name = link.name,
            e.kind = link.kind
        MERGE (d)-[:MENTIONS]->(e)
        """;

    private final Driver driver;

    public DocumentGraphWriter(Neo4jVectorStore vectorStore) {
        this.driver = vectorStore.getNativeClient()
            .orElseThrow(() -> new IllegalStateException(
                "Neo4jVectorStore không cung cấp native Driver"
            ));
    }

    public void connectEntities(String documentId) {
        List<Map<String, Object>> links = List.of(
            Map.of(
                "documentId", documentId,
                "entityId", "product:wallet",
                "name", "Ví điện tử",
                "kind", "PRODUCT"
            ),
            Map.of(
                "documentId", documentId,
                "entityId", "process:refund",
                "name", "Hoàn tiền",
                "kind", "PROCESS"
            )
        );

        try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            session.executeWrite(tx -> {
                tx.run(MERGE_MENTIONS, Map.of("links", links)).consume();
                return null;
            });
        }
    }
}
```

Trong ví dụ, `Document` node đã được tạo bởi `Neo4jVectorStore.add(...)`; truy vấn chỉ tìm node theo ID rồi tạo entity/relationship. Nếu cấu hình `label` của vector store khác `Document`, phải đổi label trong Cypher cho khớp. `MERGE` giúp thao tác liên kết có thể chạy lại mà không tạo thêm relationship trùng cùng cặp node và loại quan hệ.

Khi viết Cypher trực tiếp, lưu ý adapter Neo4j biểu diễn metadata theo các property key có tiền tố `metadata.`. Ví dụ filter `tenant_id` được ánh xạ thành property `metadata.tenant_id`; vì tên property có dấu chấm, hãy truy cập bằng backtick như ``d.`metadata.tenant_id` `` trong Cypher, không dùng `d.metadata.tenant_id` như một map lồng nhau.

`Driver` là client dùng chung do Spring quản lý; không đóng driver sau mỗi truy vấn. Mỗi thao tác tạo một `Session` ngắn hạn và đóng session bằng try-with-resources. Dùng parameter cho dữ liệu truy vấn, không ghép ID hoặc text người dùng vào chuỗi Cypher.

### Lưu ý về ranh giới transaction

`vectorStore.add(...)` và lệnh Cypher tạo relationship trong ví dụ là hai thao tác riêng. Nếu lần ghi vector thành công nhưng bước tạo graph relation thất bại, document vẫn tồn tại nhưng chưa có liên kết. Với ingestion production, cần ghi nhận trạng thái theo document, retry bước tạo graph relation theo ID ổn định hoặc dùng outbox/workflow có thể tiếp tục. Không giả định hai lời gọi ở hai tầng tự động nằm trong cùng một transaction Neo4j.

## 5. Truy xuất vector rồi mở rộng ngữ cảnh bằng graph

Một cách triển khai dễ kiểm soát là thực hiện retrieval theo hai bước:

1. Dùng `Neo4jVectorStore.similaritySearch(...)` lấy một tập document candidates có metadata filter.
2. Dùng ID của các document đó để truy vấn Cypher và lấy entity, relationship hoặc node liên quan.

Ví dụ service trả về các entity được nhắc đến và entity liên quan:

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.ai.vectorstore.neo4j.Neo4jVectorStore;
import org.springframework.stereotype.Service;

@Service
public class GraphAwareRetrievalService {

    private static final String EXPAND_GRAPH = """
        MATCH (d:Document)
        WHERE d.id IN $documentIds
          AND d.`metadata.tenant_id` = $tenantId
        OPTIONAL MATCH (d)-[:MENTIONS]->(e:Entity)
        OPTIONAL MATCH (e)-[:RELATED_TO]-(related:Entity)
        RETURN d.id AS documentId,
               collect(DISTINCT e.name) AS entities,
               collect(DISTINCT related.name) AS relatedEntities
        """;

    private final Neo4jVectorStore vectorStore;
    private final Driver driver;

    public GraphAwareRetrievalService(Neo4jVectorStore vectorStore) {
        this.vectorStore = vectorStore;
        this.driver = vectorStore.getNativeClient()
            .orElseThrow(() -> new IllegalStateException(
                "Không lấy được Neo4j Driver"
            ));
    }

    public List<GraphContext> retrieve(String question, String tenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var tenantFilter = b.eq("tenant_id", tenantId).build();

        List<Document> hits = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(10)
                .filterExpression(tenantFilter)
                .build()
        );

        List<String> documentIds = hits.stream()
            .map(Document::getId)
            .toList();

        if (documentIds.isEmpty()) {
            return List.of();
        }

        try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            return session.executeRead(tx -> tx.run(
                EXPAND_GRAPH,
                Map.of(
                    "documentIds", documentIds,
                    "tenantId", tenantId
                )
            ).list(record -> toGraphContext(record)));
        }
    }

    private static GraphContext toGraphContext(Record record) {
        return new GraphContext(
            record.get("documentId").asString(),
            record.get("entities").asList(value -> value.asString()),
            record.get("relatedEntities").asList(value -> value.asString())
        );
    }

    public record GraphContext(
        String documentId,
        List<String> entities,
        List<String> relatedEntities
    ) {
    }
}
```

Trong ví dụ, tenant được lọc ở cả `SearchRequest` và Cypher expansion. Lớp kiểm tra thứ hai giúp graph query chỉ trả dữ liệu đúng tenant ngay cả khi graph có node hoặc relationship bị gắn metadata sai. `tenantId` phải được lấy từ security context đã xác thực, không lấy từ input tùy ý của client.

Kết quả graph nên được giới hạn theo số lượng node, loại relationship và độ sâu traversal. Nếu một entity có hàng nghìn neighbor, không đưa toàn bộ neighborhood vào context. Chọn các loại quan hệ có ý nghĩa với câu hỏi, loại trùng node và giới hạn số neighbor để tránh làm context quá lớn.

## 6. Truy vấn vector và graph trong một câu Cypher

Với Neo4j 2026.01 trở lên, Cypher 25 giới thiệu `SEARCH` để truy vấn vector index trực tiếp. Khi đã có query vector, có thể tìm document candidates rồi mở rộng graph ngay trong cùng câu truy vấn:

```cypher
MATCH (d:Document)
  SEARCH d IN (
    VECTOR INDEX `spring-ai-document-index`
    FOR $queryVector
    LIMIT 20
  ) SCORE AS similarity
OPTIONAL MATCH (d)-[:MENTIONS]->(entity:Entity)
OPTIONAL MATCH (entity)-[:RELATED_TO]-(related:Entity)
WITH d, similarity,
     collect(DISTINCT entity.name) AS entities,
     collect(DISTINCT related.name) AS relatedEntities
RETURN d.id AS documentId,
       d.text AS text,
       similarity,
       entities,
       relatedEntities
ORDER BY similarity DESC
```

`$queryVector` phải được tạo bởi embedding model tương thích với vector đã lưu và có đúng số chiều của index. Câu Cypher trên minh họa việc kết hợp vector search và graph traversal; nó không tự tạo query embedding từ câu hỏi text.

Nếu cần filter tenant ngay trong vector search, Neo4j 2026.01+ có `WHERE` subclause trong `SEARCH`, nhưng các thuộc tính filter phải được hỗ trợ bởi schema/index của phiên bản Neo4j đang chạy. Với Spring AI, có thể dùng `SearchRequest.filterExpression(...)` để sử dụng portable metadata filter. Không chỉ lọc tenant sau khi lấy topK nếu việc đó có thể làm kết quả thiếu hoặc đưa ứng viên ngoài phạm vi vào ứng dụng.

### Neo4j phiên bản cũ hơn

Với các phiên bản chưa hỗ trợ `SEARCH`, thủ tục vector index truyền thống có thể được dùng:

```cypher
CALL db.index.vector.queryNodes(
  'spring-ai-document-index',
  $topK,
  $queryVector
)
YIELD node AS d, score
OPTIONAL MATCH (d)-[:MENTIONS]->(entity:Entity)
RETURN d.id AS documentId,
       d.text AS text,
       score,
       collect(DISTINCT entity.name) AS entities
ORDER BY score DESC
```

Neo4j giới thiệu `SEARCH` cho vector index từ 2026.01 và đánh dấu `db.index.vector.queryNodes()` deprecated từ 2026.04. Spring AI 2.1.0 tài liệu hóa mức tương thích Neo4j 5.15 trở lên; vì vậy cần phân biệt khả năng của adapter Spring AI với cú pháp Cypher native theo phiên bản Neo4j. Không giả định mọi phiên bản Neo4j đều hỗ trợ `SEARCH`.

Sau khi tạo index, kiểm tra trạng thái:

```cypher
SHOW VECTOR INDEXES;
```

Index phải ở trạng thái `ONLINE` trước khi truy vấn. Nếu còn `POPULATING`, vector search chưa thể sử dụng index đó.

## 7. Kết hợp vector, full-text và cấu trúc graph

Vector search tìm nội dung gần về ý nghĩa, nhưng có thể bỏ lỡ mã lỗi, tên sản phẩm, mã hợp đồng hoặc acronym chính xác. Full-text search tìm từ khóa chính xác; graph traversal tìm quan hệ và cấu trúc giữa các node. Neo4j có thể kết hợp nhiều nguồn retrieval:

| Tín hiệu | Mạnh ở điểm nào? | Ví dụ |
|---|---|---|
| Vector search | Ngữ nghĩa, diễn đạt lại, khái niệm tương tự | “không thể đăng nhập” tìm đoạn “xác thực thất bại” |
| Full-text search | Tên riêng, mã, từ khóa chính xác | `ERR-4021`, `Neo4jVectorStore`, `contract-009` |
| Graph traversal | Quan hệ nhiều bước, phụ thuộc, membership | Tìm dịch vụ phụ thuộc vào module có lỗi |
| Structural embedding | Tương đồng về topology hoặc neighborhood | Node có cấu trúc quan hệ giống một nhóm thực thể khác |

Neo4j hỗ trợ hybrid retrieval giữa full-text và vector search; Neo4j Graph Data Science có thể tạo structural embedding như FastRP để biểu diễn topology. Khi hợp nhất kết quả từ nhiều nguồn, không nên so sánh trực tiếp raw score vì các nguồn có thang điểm khác nhau. Có thể xếp hạng riêng từng danh sách rồi dùng Reciprocal Rank Fusion (RRF) hoặc Weighted RRF để hợp nhất theo rank.

Các ví dụ hybrid mới nhất của Neo4j dùng Cypher 25 và yêu cầu Neo4j 2026.09 trở lên để `SEARCH` truy vấn cả vector index lẫn full-text index. Nếu dùng phiên bản cũ hơn, cần dùng cú pháp/procedure tương ứng hoặc tách các bước truy vấn trong ứng dụng.

## 8. Quản lý ID, upsert và vòng đời graph

Document node cần có ID ổn định để vector store và graph relation cùng tham chiếu đúng một bản ghi. Một document nguồn thường được chia thành nhiều chunk, do đó mỗi chunk có ID riêng nhưng có thể cùng trỏ về một `Source` hoặc `Entity`.

Ví dụ quy ước:

```text
source_id: refund-policy-2026
document_id: refund-policy-2026:v3:chunk-0001
entity_id: product:wallet
```

Neo4jVectorStore hỗ trợ `upsert` với `EmbeddedDocument`. Khi ghi lại cùng ID, text, embedding và metadata của document được thay thế; metadata key không gửi trong lần upsert mới sẽ bị loại bỏ. Các property khác, label khác và relationship trên node được giữ lại. Điều này hữu ích khi cập nhật nội dung chunk mà vẫn giữ graph link, nhưng ứng dụng phải quản lý việc thêm/xóa relationship nếu entity extraction thay đổi.

Khi xóa document hoặc phiên bản, cần quyết định graph relationship được xử lý như thế nào:

- Xóa relationship `MENTIONS` và `FROM_SOURCE` gắn với document chunk đã xóa.
- Xóa node `Source` hoặc `Entity` chỉ khi không còn node khác tham chiếu và chính sách dữ liệu cho phép.
- Nếu chỉ đánh dấu phiên bản cũ không còn hiệu lực, cập nhật trạng thái metadata và filter retrieval; không để bản cũ tiếp tục được mở rộng vào graph context ngoài ý muốn.
- Dùng transaction hoặc workflow có thể retry để vector document và graph relationship không bị lệch trạng thái lâu dài.

Không xóa entity chỉ vì một document bị xóa. Một entity có thể được nhiều tài liệu hoặc quan hệ khác tham chiếu.

## 9. Metadata filter và phân quyền khi graph expansion

Metadata filter của Neo4jVectorStore được chuyển thành điều kiện `WHERE` trong truy vấn Neo4j. Các trường như `tenant_id`, `document_version`, `language`, `status` và `source_id` cần được gắn vào từng chunk.

Khi mở rộng graph, cần áp dụng lại phạm vi truy cập phù hợp:

1. Lấy tenant/user/role từ security context đã xác thực.
2. Lọc document candidates bằng `SearchRequest.filterExpression(...)`.
3. Khi truy vấn graph, giới hạn document ID và tenant; với entity dùng chung nhiều tenant, kiểm tra quyền theo quan hệ hoặc thuộc tính sở hữu.
4. Chỉ đưa node/relationship được phép vào context gửi cho LLM.
5. Không coi việc một entity được liên kết với document đã truy xuất là bằng chứng người dùng có quyền đọc mọi tài liệu khác của entity đó.

Graph traversal có thể đi qua nhiều nguồn dữ liệu. Nếu không kiểm soát quyền ở từng bước, một chunk hợp lệ có thể dẫn đến thông tin liên quan thuộc tenant hoặc nhóm quyền khác. Với ACL phức tạp, cần áp dụng policy tại truy vấn graph hoặc kiểm tra lại quyền qua hệ thống nguồn chuẩn.

## 10. Giới hạn graph traversal để tránh context phình to

Một node có thể có rất nhiều relationship. Nếu mở rộng nhiều tầng trên mọi loại quan hệ, một truy vấn top 10 document có thể tạo ra hàng nghìn node và làm context vượt giới hạn token.

Các nguyên tắc thực tế:

- Chỉ mở rộng những relationship có ý nghĩa với loại câu hỏi, ví dụ `MENTIONS`, `DEPENDS_ON`, `APPLIES_TO`.
- Giới hạn độ sâu traversal, thường bắt đầu với một hoặc hai bước rồi đo chất lượng.
- Giới hạn số neighbor mỗi entity và số entity mỗi document.
- Loại trùng theo ID trước khi tạo context.
- Giữ property cần thiết như tên, loại, quan hệ, confidence và source; không trả toàn bộ node property.
- Ưu tiên đường đi có evidence/source rõ ràng; tránh dùng quan hệ suy luận chưa được xác minh như dữ kiện chắc chắn.
- Ghi lại document ID và relationship path để có thể tạo citation hoặc giải thích vì sao context được thêm vào.

Không nên mở rộng toàn bộ graph chỉ vì vector retrieval tìm được một entity phổ biến. Graph context cần được chọn theo câu hỏi và giới hạn token của mô hình sinh.

## 11. Khi nào dùng Neo4jVectorStore, khi nào dùng native Cypher?

| Nhu cầu | API nên dùng | Lý do |
|---|---|---|
| Thêm document và tạo embedding | `Neo4jVectorStore.add(...)` | Spring AI quản lý embedding, metadata và ghi document |
| Tìm document tương tự | `Neo4jVectorStore.similaritySearch(...)` | Dùng `SearchRequest`, topK, threshold và portable metadata filter |
| Xóa theo ID hoặc metadata filter | `Neo4jVectorStore.delete(...)` | Giữ logic xóa ở abstraction chung |
| Tạo node entity và relationship | Neo4j `Driver` + Cypher | Đây là thao tác graph-specific |
| Mở rộng neighbor/path sau retrieval | Neo4j `Driver` + Cypher | Cần traversal và projection theo mô hình graph |
| Dùng vector SEARCH clause mới của Neo4j | Native Cypher qua `Driver` | Cho phép kết hợp vector index và graph pattern trong một query |
| Quản trị index hoặc constraint | Migration/Cypher quản trị | Kiểm soát schema theo môi trường triển khai |

Nên giữ phần lưu và tìm document thông thường qua `VectorStore`. Dùng native client cho thao tác graph-specific mà abstraction không biểu diễn. Cách này giữ service nghiệp vụ ít phụ thuộc Cypher hơn và tập trung các truy vấn đặc thù vào adapter hạ tầng.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ lưu vector mà không tạo relationship | Vector search chạy được nhưng không có graph context | Bổ sung entity extraction, resolution và graph writer trong ingestion |
| Dùng entity name làm ID | Trùng tên, khác ngôn ngữ hoặc đổi cách viết tạo node trùng | Dùng canonical ID ổn định từ hệ thống nguồn |
| Chunk ID không ổn định | Relationship trỏ đến node cũ sau khi chunking lại | Đưa source/version/chunking version vào ID hoặc quản lý mapping |
| Vector index khác dimensions | Document không được index hoặc query lỗi | Đồng bộ dimensions giữa `EmbeddingModel` và index |
| Dùng `initialize-schema` tùy tiện ở production | Nhiều instance có thể cạnh tranh khởi tạo schema | Quản lý schema/index bằng migration hoặc quy trình triển khai rõ ràng |
| Filter tenant ở vector search nhưng bỏ qua graph query | Có thể mở rộng sang entity/document ngoài quyền | Áp dụng tenant/access predicate trong graph traversal |
| Traversal quá sâu hoặc không giới hạn | Context lớn, query chậm và nhiều thông tin nhiễu | Giới hạn loại quan hệ, depth, fanout và số node |
| Nối chuỗi input vào Cypher | Nguy cơ Cypher injection | Dùng query parameters và allowlist tên label/relationship |
| So sánh raw score giữa full-text và vector | Hợp nhất ranking sai do score khác thang | Dùng rank fusion như RRF/WRRF |
| Xóa Document nhưng bỏ graph relationship | Graph có thể giữ liên kết mồ côi hoặc dữ liệu cũ | Quản lý lifecycle vector và graph trong workflow có retry |

## 13. Kiểm thử chất lượng truy xuất kết hợp graph

Đánh giá hệ thống theo từng tầng để biết graph có thực sự cải thiện retrieval hay chỉ làm context dài hơn.

| Nhóm kiểm thử | Điều cần đo |
|---|---|
| Vector retrieval | Recall@K, Precision@K, MRR hoặc nDCG của document candidates |
| Graph expansion | Tỷ lệ entity/relationship bổ sung đúng, độ chính xác đường đi và tỷ lệ node trùng |
| Context quality | Số token context, tỷ lệ evidence liên quan và khả năng truy vết nguồn |
| Answer quality | Citation correctness, groundedness và mức độ đầy đủ của câu trả lời |
| Performance | P50/P95 latency của vector search, graph traversal và tổng pipeline |
| Security | Tenant isolation, quyền trên entity dùng chung và không rò dữ liệu qua relationship |
| Lifecycle | Upsert, xóa version, retry graph writer và khả năng phục hồi sau lỗi một bước |

Tạo bộ câu hỏi có đáp án yêu cầu quan hệ nhiều bước và bộ câu hỏi chỉ cần tìm một đoạn văn. So sánh ba cấu hình: vector-only, vector + một bước graph expansion, và vector + graph expansion có giới hạn. Nếu graph không tăng chất lượng câu trả lời hoặc làm latency/context tăng quá mức, cần xem lại mô hình quan hệ và chiến lược mở rộng.

## 14. Checklist trước khi đưa Neo4j vào RAG

- [ ] Câu hỏi nghiệp vụ thực sự cần quan hệ giữa các thực thể hoặc traversal nhiều bước.
- [ ] Đã chọn Neo4j version đáp ứng yêu cầu của Spring AI và cú pháp Cypher muốn sử dụng.
- [ ] `EmbeddingModel`, dimensions và distance type khớp với vector index.
- [ ] Đã cấu hình `Neo4jVectorStore` và quyết định rõ ai quản lý schema/index.
- [ ] Document ID và entity ID ổn định, có uniqueness constraint phù hợp.
- [ ] Mọi chunk có metadata tenant, source, version và language cần thiết.
- [ ] Entity extraction/resolution tạo canonical ID và relationship type có kiểm soát.
- [ ] Graph writer dùng `MERGE`, query parameters và có thể retry an toàn.
- [ ] Vector retrieval và graph expansion áp dụng cùng phạm vi phân quyền.
- [ ] Traversal có giới hạn depth, relationship type, fanout và số token context.
- [ ] Có citation/provenance từ document ID và graph path về nguồn gốc.
- [ ] Đã kiểm thử upsert, xóa phiên bản và đồng bộ relationship.
- [ ] Đã benchmark vector-only so với graph-enriched retrieval về recall, latency và answer quality.
- [ ] Nếu dùng native `SEARCH`, đã xác nhận Neo4j version/Cypher 25 và index state `ONLINE`.

Neo4j phù hợp khi ứng dụng cần kết hợp tìm kiếm ngữ nghĩa với các quan hệ có cấu trúc. Spring AI `Neo4jVectorStore` đảm nhiệm việc lưu document, embedding và metadata; Neo4j `Driver` cùng Cypher đảm nhiệm việc tạo và truy vấn graph. Khi thiết kế ID, metadata, relationship, phân quyền và giới hạn traversal nhất quán, ứng dụng có thể biến các đoạn văn được tìm thấy thành context có liên hệ với thực thể và nguồn dữ liệu xung quanh.

## 15. Tài liệu tham khảo

- [Spring AI 2.1.0 — Neo4j Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html): starter, cấu hình `Neo4jVectorStore`, metadata filtering, upsert và native `Driver`.
- [Spring AI — Neo4jVectorStore API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/neo4j/Neo4jVectorStore.html): builder, `getNativeClient()` và các thao tác vector store.
- [Neo4j — Vector indexes](https://neo4j.com/docs/cypher-manual/current/indexes/search-indexes/vector-indexes/): tạo vector index, metric, HNSW và truy vấn index.
- [Neo4j — Cypher SEARCH clause](https://neo4j.com/docs/cypher-manual/current/clauses/search/): truy vấn vector/full-text index bằng Cypher 25.
- [Neo4j — Hybrid search](https://neo4j.com/developer/genai-ecosystem/hybrid-search/): kết hợp full-text, vector và structural search bằng RRF/WRRF.
- [Neo4j — MATCH clause](https://neo4j.com/docs/cypher-manual/current/clauses/match/): mô hình pattern và truy vấn node/relationship bằng Cypher.
