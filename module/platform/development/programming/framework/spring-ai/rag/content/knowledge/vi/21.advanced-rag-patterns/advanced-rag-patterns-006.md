# Graph RAG và giới hạn của retriever vector thuần túy

Retriever vector tìm các đoạn văn có nội dung gần với câu hỏi theo embedding. Cách này hiệu quả khi người dùng hỏi về một khái niệm, một quy trình hoặc một đoạn tài liệu cụ thể. Tuy nhiên, nhiều câu hỏi cần nối các sự kiện nằm ở nhiều tài liệu: dịch vụ nào phụ thuộc vào thành phần nào, một thay đổi ảnh hưởng đến những hệ thống nào, ai chịu trách nhiệm cho một quy trình, hoặc một chuỗi nguyên nhân dẫn đến sự cố ra sao. Các đoạn văn gần nghĩa với câu hỏi chưa chắc chứa đầy đủ mối quan hệ để trả lời những câu hỏi đó.

Graph RAG (Graph Retrieval-Augmented Generation) bổ sung cấu trúc đồ thị tri thức vào quá trình truy xuất. Hệ thống trích xuất thực thể và quan hệ từ tài liệu, liên kết chúng với chunk nguồn, sau đó kết hợp tìm kiếm ngữ nghĩa với truy vấn hoặc duyệt đồ thị để lấy thêm bằng chứng liên quan. Mô hình nhận được cả đoạn văn và các quan hệ đã xác định, giúp trả lời câu hỏi nhiều bước có thể truy vết về nguồn.

Trong SPRING_AI_RAG, Spring AI cung cấp `VectorStore`, `Neo4jVectorStore`, kiến trúc Modular RAG và interface `DocumentRetriever` để xây dựng pipeline tùy chỉnh. Neo4j cung cấp graph database, Cypher và vector index. Cần phân biệt rõ: `Neo4jVectorStore` hỗ trợ lưu embedding và similarity search trong Neo4j; nó không tự động xây dựng entity graph, trích xuất quan hệ hoặc thực hiện toàn bộ Graph RAG. Ứng dụng kết hợp các building block này với Neo4j Java Driver hoặc Spring Data Neo4j để triển khai graph retrieval phù hợp với domain.

## 1. Vì sao vector retrieval thuần túy có giới hạn?

Vector search biểu diễn câu hỏi và chunk thành vector, sau đó tìm các vector gần nhau theo một metric như cosine similarity. Nó trả lời tốt câu hỏi “đoạn nào có nội dung gần với câu hỏi?”. Nó không tự động trả lời câu hỏi “những thực thể trong đoạn này liên hệ với nhau qua chuỗi quan hệ nào?”.

Ví dụ, kho tri thức có ba tài liệu:

- Tài liệu A: dịch vụ `Order API` gọi `Inventory Service` để kiểm tra tồn kho.
- Tài liệu B: `Inventory Service` đọc dữ liệu từ `Stock Database`.
- Tài liệu C: `Stock Database` được sao lưu bởi `Backup Service`.

Người dùng hỏi: “Nếu Stock Database gặp sự cố, những dịch vụ nào trong luồng xử lý đơn hàng bị ảnh hưởng và thành phần nào chịu trách nhiệm sao lưu?”. Vector search có thể tìm được đoạn nói về `Stock Database`, nhưng không đảm bảo trả về cả ba quan hệ cần thiết. Một số chunk có thể không nhắc lại cụm “luồng xử lý đơn hàng”, dù chúng chứa mắt xích cần thiết.

Graph biểu diễn các thực thể và quan hệ một cách tường minh:

```mermaid
flowchart LR
    O[Order API] -->|CALLS| I[Inventory Service]
    I -->|READS_FROM| S[Stock Database]
    B[Backup Service] -->|BACKS_UP| S
    O -.->|chunk nguồn A| A[Document A]
    I -.->|chunk nguồn B| C[Document B]
    B -.->|chunk nguồn C| D[Document C]
```

Sau khi tìm được `Stock Database` hoặc một chunk liên quan, graph retriever có thể đi theo các quan hệ để tìm những thành phần ở xa hơn trong mạng tri thức. Mỗi cạnh và thực thể vẫn cần liên kết về chunk nguồn để câu trả lời có bằng chứng.

### 1.1. Các giới hạn chính của retriever vector thuần túy

| Giới hạn | Vì sao xảy ra | Ví dụ câu hỏi khó |
|---|---|---|
| Không biểu diễn quan hệ tường minh | Embedding phản ánh ngữ nghĩa của đoạn, không phải một mô hình quan hệ có kiểu | “Dịch vụ nào phụ thuộc trực tiếp và gián tiếp vào database này?” |
| Khó theo dõi nhiều bước | Mỗi lần search xếp hạng chunk độc lập; không tự duyệt từ thực thể này sang thực thể khác | “A ảnh hưởng đến B thông qua những thành phần nào?” |
| Thiếu góc nhìn toàn cục | topK thường ưu tiên đoạn gần query, không tổng hợp các chủ đề trải rộng toàn corpus | “Những nhóm nguyên nhân chính của các sự cố trong quý này là gì?” |
| Dễ nhầm thực thể cùng tên | Hai thực thể giống từ ngữ có thể thuộc tenant, sản phẩm hoặc hệ thống khác nhau | “Spring service nào đang dùng database `catalog`?” |
| Khó truy vấn cấu trúc chính xác | Similarity không thay thế phép đếm, lọc quan hệ hoặc kiểm tra đường đi | “Có bao nhiêu dịch vụ phụ thuộc vào component X?” |
| Provenance phân tán | Quan hệ giữa các chunk phải được ứng dụng tự nối qua ID và metadata | “Vì sao hệ thống kết luận dịch vụ A phụ thuộc vào C?” |

Các giới hạn này không có nghĩa vector search kém hiệu quả. Chúng cho thấy vector search và graph search giải quyết hai kiểu vấn đề khác nhau. Với câu hỏi chỉ cần tìm một đoạn mô tả, graph có thể làm kiến trúc phức tạp hơn mà không cải thiện kết quả.

## 2. Graph RAG là gì?

Graph RAG là mẫu RAG sử dụng cấu trúc đồ thị trong bước chuẩn bị dữ liệu và/hoặc truy xuất. Graph thường là knowledge graph gồm:

- **Node:** thực thể, tài liệu, chunk, chủ đề hoặc sự kiện.
- **Relationship:** quan hệ có kiểu giữa hai node, ví dụ `DEPENDS_ON`, `OWNS`, `MENTIONS`, `PART_OF`.
- **Properties:** thuộc tính của node hoặc relationship như tên chuẩn, loại, tenant, thời điểm hiệu lực, confidence và nguồn.
- **Provenance:** liên kết cho biết thực thể hoặc quan hệ được trích từ chunk/tài liệu nào.

Graph RAG thường kết hợp vector search với graph traversal. Vector search tìm điểm bắt đầu theo ngữ nghĩa; graph traversal mở rộng sang các thực thể và dữ kiện liên quan theo quan hệ. Một số câu hỏi cấu trúc có thể truy vấn trực tiếp graph bằng Cypher mà không cần vector search.

### 2.1. Graph tri thức và lexical graph

Graph RAG có thể duy trì nhiều lớp cấu trúc:

| Lớp | Node và quan hệ | Mục đích |
|---|---|---|
| Lexical/document graph | Document, Chunk, `HAS_CHUNK`, `NEXT_CHUNK` | Giữ cấu trúc tài liệu và thứ tự đoạn |
| Entity/domain graph | Entity, `MENTIONS`, `DEPENDS_ON`, `OWNED_BY` | Biểu diễn thực thể và quan hệ trong domain |
| Claim/fact graph | Claim, `SUPPORTED_BY`, `ASSERTED_IN` | Ghi nhận phát biểu cùng bằng chứng và nguồn |
| Topic/community graph | Community, `MEMBER_OF`, `SUMMARIZED_BY` | Gom nhóm chủ đề lớn và tạo summary toàn cục |

Không phải hệ thống nào cũng cần cả bốn lớp. Có thể bắt đầu bằng chunk-to-entity và entity-to-entity, sau đó bổ sung claim hoặc community khi có nhu cầu thực tế.

### 2.2. Vector search và graph search bổ trợ nhau

Vector search có thể tìm một chunk chứa từ “Inventory Service” hoặc mô tả về tồn kho dù câu hỏi dùng cách diễn đạt khác. Graph search có thể đi từ `Inventory Service` theo quan hệ `READS_FROM` đến `Stock Database`, rồi tìm các chunk mô tả những dịch vụ liên quan.

Graph không thay thế nội dung gốc. Node và relationship giúp điều hướng; chunk gốc cung cấp ngữ cảnh ngôn ngữ và bằng chứng chi tiết. Khi tạo câu trả lời, nên đưa cả thông tin cấu trúc lẫn các đoạn nguồn liên quan vào context.

## 3. Mô hình dữ liệu cho Graph RAG

Thiết kế graph bắt đầu bằng câu hỏi nghiệp vụ cần trả lời. Không nên trích xuất mọi danh từ và động từ rồi tạo một đồ thị không có schema rõ ràng.

Ví dụ domain kiến trúc phần mềm có thể dùng schema:

```mermaid
flowchart TD
    D[Document] -->|HAS_CHUNK| C[Chunk]
    C -->|MENTIONS| E[Entity]
    E -->|DEPENDS_ON| E2[Entity]
    E -->|CALLS| E3[Entity]
    E -->|OWNED_BY| T[Team]
    C -->|NEXT_CHUNK| C2[Chunk]
    E -->|SUPPORTED_BY| F[Fact / Claim]
    F -->|ASSERTED_IN| C
```

Một node `Entity` có thể có các thuộc tính:

```json
{
  "canonicalId": "service:inventory-api",
  "name": "Inventory Service",
  "entityType": "SERVICE",
  "tenantId": "tenant-a",
  "aliases": ["inventory", "inventory-api"],
  "status": "ACTIVE"
}
```

Một quan hệ có thể chứa:

```json
{
  "factId": "fact-7f3a",
  "confidence": 0.93,
  "sourceChunkId": "architecture-v4-c018",
  "sourceDocumentId": "architecture-v4",
  "validFrom": "2026-01-01",
  "validTo": null,
  "extractionVersion": "entity-extractor-3"
}
```

Đây là schema minh họa. Với quan hệ có nhiều nguồn chứng minh, nên cân nhắc mô hình hóa `Fact` thành node riêng để lưu nhiều `Evidence` hoặc nhiều lần xác nhận. Một property `sourceChunkId` trên relationship phù hợp với trường hợp đơn giản, nhưng khó biểu diễn đầy đủ khi cùng một quan hệ được nhiều tài liệu độc lập xác nhận hoặc phủ định.

### 3.1. Chọn schema quan hệ có kiểu

Các relationship type nên có ý nghĩa rõ và ổn định:

| Quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| `DEPENDS_ON` | Một thành phần phụ thuộc thành phần khác | `Order API` phụ thuộc `Inventory Service` |
| `CALLS` | Một dịch vụ gọi dịch vụ khác | `Order API` gọi `Inventory Service` |
| `READS_FROM` | Thành phần đọc dữ liệu từ nguồn | `Inventory Service` đọc `Stock Database` |
| `OWNED_BY` | Thành phần do nhóm hoặc cá nhân sở hữu | `Inventory Service` thuộc `Platform Team` |
| `MENTIONS` | Chunk có nhắc đến thực thể | Chunk kiến trúc nhắc đến `Inventory Service` |
| `PART_OF` | Thực thể thuộc một hệ thống hoặc nhóm lớn hơn | `Inventory Service` thuộc `Order Platform` |

Không dùng một quan hệ chung như `RELATED_TO` cho mọi thứ nếu ứng dụng cần trả lời các câu hỏi phụ thuộc vào ý nghĩa của cạnh. Quan hệ có kiểu giúp truy vấn rõ hơn, nhưng schema quá chi tiết sẽ làm tăng công sức ingestion và bảo trì. Chỉ tạo những loại quan hệ có ý nghĩa đối với use case.

### 3.2. Entity resolution và canonical ID

Một thực thể có thể được nhắc bằng nhiều tên: `Inventory Service`, `inventory`, `inventory-api`. Ngược lại, một tên như `catalog` có thể chỉ nhiều database hoặc service khác nhau.

Entity resolution cần kết hợp:

- Tên chuẩn và alias.
- Loại thực thể (`SERVICE`, `DATABASE`, `TEAM`, `PRODUCT`).
- Tenant hoặc namespace.
- Hệ thống cha và môi trường.
- ID từ CMDB, catalog hoặc nguồn dữ liệu có thẩm quyền.
- Ngữ cảnh chunk và các thực thể xung quanh.

Không gộp hai node chỉ vì tên giống nhau hoặc embedding gần nhau. Gộp nhầm thực thể có thể tạo ra đường đi sai và làm rò rỉ thông tin giữa tenant.

## 4. Xây dựng graph từ tài liệu

Graph RAG cần một pipeline ingestion bổ sung bên cạnh việc chia chunk và tạo embedding.

```mermaid
flowchart TD
    A[Document source] --> B[Parse và chuẩn hóa]
    B --> C[Chunking + metadata]
    C --> D[Embedding và lưu VectorStore]
    C --> E[Entity / relation extraction]
    E --> F[Schema validation]
    F --> G[Entity resolution]
    G --> H[Kiểm tra provenance và policy]
    H --> I[Upsert nodes và relationships]
    I --> J[Graph index / summaries]
    D --> K[Graph RAG retrieval]
    J --> K
```

Các bước quan trọng:

1. **Parse và chunk:** giữ `document_id`, `chunk_id`, section, trang, version và nguồn.
2. **Embedding:** tạo vector cho chunk để tìm kiếm ngữ nghĩa.
3. **Entity extraction:** nhận diện thực thể, alias, loại và thuộc tính cần thiết.
4. **Relationship extraction:** xác định quan hệ giữa các thực thể theo schema đã định nghĩa.
5. **Validation:** kiểm tra loại node, loại quan hệ, kiểu thuộc tính và bằng chứng trong chunk.
6. **Entity resolution:** tìm node chuẩn đã có hoặc tạo node mới.
7. **Provenance:** liên kết thực thể và quan hệ với chunk nguồn.
8. **Upsert:** ghi dữ liệu theo ID ổn định, hỗ trợ cập nhật và xóa.
9. **Enrichment:** tùy nhu cầu, tạo cluster, summary hoặc fact bổ sung.

### 4.1. Trích xuất bằng LLM không đồng nghĩa dữ liệu đã đúng

LLM có thể trích xuất một quan hệ nghe hợp lý nhưng không được nêu trong tài liệu. Ví dụ, tài liệu nói “Inventory Service đọc tồn kho từ Stock Database”, nhưng model có thể suy ra thêm “Stock Database được Backup Service sao lưu” dù chunk không đề cập điều đó.

Do đó, output trích xuất phải được xem là candidate data. Ứng dụng nên:

- Ràng buộc output theo schema.
- Kiểm tra mọi thực thể và quan hệ có thể truy về chunk nguồn.
- Lưu confidence và phiên bản extractor như metadata đánh giá, không coi confidence là sự thật.
- Dùng quy tắc domain hoặc nguồn cấu trúc để xác nhận quan hệ quan trọng.
- Yêu cầu review cho quan hệ có tác động cao hoặc có độ tin cậy thấp.
- Cho phép lưu quan hệ bị phủ định hoặc mâu thuẫn thay vì ghi đè dữ kiện cũ.

### 4.2. Giữ provenance ở cấp quan hệ

Nếu graph chỉ lưu `A-[:DEPENDS_ON]->B`, ứng dụng biết quan hệ tồn tại trong graph nhưng không biết tài liệu nào chứng minh điều đó. Khi cần giải thích, audit hoặc sửa dữ liệu, provenance là bắt buộc.

Ít nhất, nên lưu:

- `source_document_id` và `source_chunk_id`.
- Vị trí nguồn như trang hoặc section.
- Thời điểm tài liệu có hiệu lực và thời điểm ingestion.
- Phiên bản extractor và schema.
- Trạng thái xác minh hoặc phê duyệt.
- Confidence hoặc loại bằng chứng nếu có.

Khi có nhiều nguồn, có thể dùng node `Fact` liên kết đến chủ thể, vị ngữ, đối tượng và các `Evidence` độc lập. Cách này giúp lưu nguồn hỗ trợ, nguồn phủ định và lịch sử thay đổi mà không phải ghi đè một cạnh duy nhất.

## 5. Các kiểu Graph RAG retrieval

Không có một kiểu truy xuất graph duy nhất. Chiến lược phù hợp phụ thuộc vào câu hỏi và cấu trúc dữ liệu.

### 5.1. Text-based retrieval: vector trước, graph sau

Đây là mẫu kết hợp phổ biến:

1. Dùng vector search tìm các chunk gần câu hỏi.
2. Lấy thực thể được các chunk đó nhắc đến.
3. Duyệt quan hệ từ các thực thể trong phạm vi giới hạn.
4. Tìm chunk gắn với các thực thể lân cận.
5. Hợp nhất chunk gốc và chunk mở rộng, loại trùng và giữ provenance.

Ví dụ câu hỏi: “Những dịch vụ nào bị ảnh hưởng nếu Stock Database dừng hoạt động?”. Vector search tìm chunk có nhắc đến `Stock Database`; graph traversal lần theo các quan hệ phụ thuộc ngược để tìm các dịch vụ dùng database đó.

### 5.2. Entity-based retrieval (local retrieval)

Hệ thống tìm thực thể từ câu hỏi bằng exact match, full-text hoặc vector search trên tên/mô tả entity. Sau đó lấy các chunk, fact và entity lân cận.

Phù hợp với câu hỏi về một thực thể cụ thể:

- “Ai sở hữu Inventory Service?”
- “Những API nào gọi Billing Service?”
- “Tài liệu nào nói về database catalog của tenant A?”

Điểm quan trọng là disambiguation. Nếu có nhiều thực thể cùng tên, cần dùng loại thực thể, tenant, môi trường hoặc các thực thể xung quanh để chọn đúng node.

### 5.3. Cluster-based retrieval (global retrieval)

Với câu hỏi tổng quan như “Những nhóm rủi ro chính trong toàn bộ hệ thống là gì?”, một số đoạn gần query chưa chắc phản ánh các chủ đề phổ biến trong toàn corpus.

Có thể dùng graph algorithm để gom nhóm thực thể thành community, tạo summary cho từng nhóm rồi embedding summary để truy xuất. Các thuật toán như Louvain hoặc Leiden có thể hỗ trợ phát hiện community trong graph đủ lớn. Summary giúp trả lời câu hỏi tổng quan; khi cần kết luận cụ thể, hệ thống nên đi tiếp đến entity và chunk nguồn để xác minh.

Community summary là bản tổng hợp có thể mất chi tiết hoặc chứa sai sót. Không dùng nó làm bằng chứng duy nhất cho số liệu, điều khoản hoặc quan hệ cụ thể.

### 5.4. Graph-based retrieval bằng NL2Cypher

Với câu hỏi cấu trúc rõ, mô hình có thể chuyển ngôn ngữ tự nhiên thành Cypher để truy vấn trực tiếp graph.

Ví dụ:

- “Có bao nhiêu service phụ thuộc trực tiếp vào Inventory Service?”
- “Tìm đường đi tối đa ba bước từ Order API đến Stock Database.”
- “Những service thuộc Platform Team nhưng không có owner dự phòng là gì?”

NL2Cypher cần schema database, câu hỏi và một bộ quy tắc giới hạn truy vấn. Không được thực thi nguyên văn Cypher do LLM tạo mà không kiểm tra. Hãy dùng database account chỉ đọc, allowlist label/relationship, giới hạn độ sâu và số kết quả, timeout, chặn thao tác ghi và xác thực tenant. Với các câu hỏi thường gặp, query template cố định và tham số hóa thường dễ kiểm soát hơn để model tự sinh toàn bộ query.

## 6. Ví dụ Graph RAG cho kiến trúc dịch vụ

Giả sử hệ thống quản lý các node `Document`, `Entity` và các quan hệ:

```text
(:Document)-[:MENTIONS]->(:Entity)
(:Entity)-[:DEPENDS_ON]->(:Entity)
(:Entity)-[:CALLS]->(:Entity)
(:Entity)-[:OWNED_BY]->(:Entity)
```

Một câu hỏi: “Nếu Stock Database gặp sự cố, dịch vụ nào bị ảnh hưởng trong tối đa hai bước phụ thuộc?”.

Vector search có thể tìm chunk mô tả Stock Database hoặc sự cố database. Graph traversal có thể tìm các service liên quan qua quan hệ `DEPENDS_ON` hoặc `READS_FROM`. Kết quả cuối cần bao gồm:

- Các dịch vụ được tìm thấy.
- Đường quan hệ đã đi qua.
- Chunk nguồn chứng minh từng cạnh.
- Tenant, version và trạng thái của tài liệu.
- Giới hạn như “chỉ xét các quan hệ đã được ghi nhận trong graph”.

Không nên chỉ trả danh sách tên dịch vụ mà bỏ đường đi và nguồn. Khi một cạnh sai, người dùng cần biết kết luận đến từ tài liệu nào.

## 7. Dùng Neo4j với Spring AI

Spring AI 2.1.0 có tích hợp `Neo4jVectorStore` để lưu embedding và thực hiện similarity search trong Neo4j. Neo4j đồng thời là graph database có thể lưu node và relationship. Ứng dụng có thể dùng chung database để lưu chunk vector và các quan hệ graph, hoặc dùng graph store riêng tùy yêu cầu vận hành.

Điều cần phân biệt:

- `Neo4jVectorStore` triển khai `VectorStore` và thực hiện vector retrieval.
- Neo4j Java Driver hoặc Spring Data Neo4j thực hiện truy vấn node, relationship và Cypher.
- Spring AI `DocumentRetriever` là abstraction cho phép ứng dụng tự viết retriever lấy `Document` từ vector store, database hoặc knowledge graph.
- `RetrievalAugmentationAdvisor` có thể điều phối một `DocumentRetriever` tùy chỉnh trong Modular RAG.

Spring AI không tự tạo toàn bộ knowledge graph từ tài liệu chỉ bằng cách cấu hình `Neo4jVectorStore`. Entity extraction, entity resolution, ghi relationship, graph traversal và kiểm tra provenance vẫn là trách nhiệm của pipeline ứng dụng hoặc thư viện tích hợp mà ứng dụng chọn.

### 7.1. Dependency và cấu hình Neo4jVectorStore

Với Spring Boot, có thể thêm starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-neo4j</artifactId>
</dependency>
```

Starter cần được quản lý phiên bản bằng Spring AI BOM. Cấu hình kết nối có thể đặt trong `application.yml`:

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
```

`embedding-dimension` phải khớp với embedding model thực tế. Trong production, schema initialization cần được quản lý theo quy trình migration và quyền database phù hợp; không bật tùy tiện trong mọi môi trường. Tài khoản ứng dụng nên có quyền tối thiểu cần thiết.

### 7.2. Thêm và truy xuất document vector

Khi có `VectorStore` bean, có thể thêm chunk:

```java
List<Document> chunks = List.of(
    new Document(
        "architecture-v4-c018",
        "Order API gọi Inventory Service để kiểm tra tồn kho.",
        Map.of(
            "document_id", "architecture-v4",
            "tenant_id", "tenant-a",
            "document_version", "4",
            "title", "Kiến trúc nền tảng đơn hàng",
            "section_path", "2.3 Luồng kiểm tra tồn kho"
        )
    )
);

vectorStore.add(chunks);

List<Document> seeds = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Dịch vụ nào liên quan đến Stock Database?")
        .topK(8)
        .filterExpression(
            new FilterExpressionBuilder()
                .eq("tenant_id", "tenant-a")
                .build()
        )
        .build()
);
```

Đây là vector retrieval. Các chunk cần có metadata tenant được tạo từ nguồn quản lý đã xác thực. Ví dụ dùng tenant cố định để minh họa; trong ứng dụng thật, filter phải được tạo từ principal hoặc policy phía máy chủ.

### 7.3. Liên kết chunk với entity

Sau khi `vectorStore.add(chunks)` tạo node tài liệu, ingestion pipeline có thể dùng Neo4j Driver để liên kết node theo ID chunk với entity node. Ví dụ Cypher tham số hóa:

```cypher
MATCH (chunk:Document {id: $chunkId})
MERGE (entity:Entity {
    canonicalId: $canonicalEntityId,
    tenantId: $tenantId
})
ON CREATE SET
    entity.name = $entityName,
    entity.entityType = $entityType
MERGE (chunk)-[mention:MENTIONS]->(entity)
SET mention.sourceDocumentId = $documentId,
    mention.confidence = $confidence,
    mention.extractorVersion = $extractorVersion
```

Các tham số `$chunkId`, `$canonicalEntityId`, `$tenantId`, `$entityName`, `$entityType`, `$documentId`, `$confidence` và `$extractorVersion` được truyền riêng từ ứng dụng. Không nối chuỗi từ text tài liệu vào câu Cypher.

Khi ghi quan hệ giữa hai entity, cần lưu provenance:

```cypher
MATCH (source:Entity {canonicalId: $sourceId, tenantId: $tenantId})
MATCH (target:Entity {canonicalId: $targetId, tenantId: $tenantId})
MERGE (source)-[fact:DEPENDS_ON {factId: $factId}]->(target)
SET fact.sourceChunkId = $sourceChunkId,
    fact.sourceDocumentId = $sourceDocumentId,
    fact.confidence = $confidence,
    fact.validFrom = $validFrom,
    fact.validTo = $validTo
```

Ví dụ dùng relationship type cố định `DEPENDS_ON`. Nếu cần nhiều loại quan hệ, hãy chọn query template theo allowlist của ứng dụng hoặc dùng schema write rõ ràng; không để LLM tùy ý tạo tên label và relationship type. Trường hợp một quan hệ có nhiều bằng chứng nên cân nhắc node `Fact` riêng để lưu từng nguồn.

### 7.4. Query graph theo vector seed

Sau vector search, lấy ID của các chunk seed rồi mở rộng đến các chunk có liên hệ qua entity. Ví dụ Cypher giới hạn tối đa hai bước quan hệ:

```cypher
MATCH (seed:Document)-[:MENTIONS]->(entity:Entity)
WHERE seed.id IN $seedIds
  AND seed.metadata.tenant_id = $tenantId
MATCH path = (entity)-[:DEPENDS_ON|CALLS|READS_FROM*1..2]-(related:Entity)
WHERE all(node IN nodes(path) WHERE node.tenantId = $tenantId)
MATCH (neighbor:Document)-[:MENTIONS]->(related)
WHERE neighbor.metadata.tenant_id = $tenantId
  AND NOT (neighbor.id IN $seedIds)
WITH neighbor, min(length(path)) AS hops
RETURN neighbor.id AS id,
       neighbor.text AS text,
       neighbor.metadata AS metadata,
       hops
ORDER BY hops ASC
LIMIT $limit
```

Query trên là ví dụ theo schema đã định nghĩa. Tên property metadata và cách lưu `Document` cần khớp cấu hình Neo4jVectorStore của dự án. `seedIds`, `tenantId` và `limit` phải là query parameters. Giới hạn `1..2` và `LIMIT` giúp kiểm soát độ rộng kết quả; không duyệt graph không giới hạn.

Trong graph có nhiều tenant, cần kiểm tra quyền ở cả seed node, entity và neighbor document. Một quan hệ nối qua node ngoài tenant có thể làm lộ sự tồn tại của thực thể hoặc đường phụ thuộc, ngay cả khi chunk cuối cùng bị lọc. Với dữ liệu nhạy cảm, hãy phân vùng graph hoặc bảo đảm mọi node/relationship trên đường đi đều thuộc phạm vi được phép.

## 8. Triển khai custom DocumentRetriever kết hợp vector và graph

Spring AI định nghĩa `DocumentRetriever` với phương thức `retrieve(Query)` trả về `List<Document>`. Interface này có thể truy xuất từ vector store, database hoặc knowledge graph. Một retriever tùy chỉnh có thể dùng vector search để tìm seed, sau đó dùng Neo4j Driver để mở rộng graph.

Ví dụ skeleton:

```java
public final class GraphDocumentRetriever implements DocumentRetriever {

    private static final String GRAPH_EXPANSION = """
        MATCH (seed:Document)-[:MENTIONS]->(entity:Entity)
        WHERE seed.id IN $seedIds
          AND seed.metadata.tenant_id = $tenantId
        MATCH path = (entity)-[:DEPENDS_ON|CALLS|READS_FROM*1..2]-(related:Entity)
        WHERE all(node IN nodes(path) WHERE node.tenantId = $tenantId)
        MATCH (neighbor:Document)-[:MENTIONS]->(related)
        WHERE neighbor.metadata.tenant_id = $tenantId
          AND NOT (neighbor.id IN $seedIds)
        WITH neighbor, min(length(path)) AS hops
        RETURN neighbor.id AS id,
               neighbor.text AS text,
               neighbor.metadata AS metadata,
               hops
        ORDER BY hops ASC
        LIMIT $limit
        """;

    private final VectorStore vectorStore;
    private final Driver driver;
    private final String databaseName;

    public GraphDocumentRetriever(
            VectorStore vectorStore,
            Driver driver,
            String databaseName) {
        this.vectorStore = vectorStore;
        this.driver = driver;
        this.databaseName = databaseName;
    }

    @Override
    public List<Document> retrieve(Query query) {
        String tenantId = requireTrustedTenant(query);

        Filter.Expression tenantFilter = new FilterExpressionBuilder()
            .eq("tenant_id", tenantId)
            .build();

        List<Document> seeds = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(query.text())
                .topK(8)
                .filterExpression(tenantFilter)
                .build()
        );

        if (seeds.isEmpty()) {
            return List.of();
        }

        List<String> seedIds = seeds.stream()
            .map(Document::getId)
            .toList();

        List<Document> graphDocuments;
        try (Session session = driver.session(
                SessionConfig.builder()
                    .withDatabase(databaseName)
                    .build())) {

            graphDocuments = session.executeRead(tx ->
                tx.run(
                    GRAPH_EXPANSION,
                    Map.of(
                        "seedIds", seedIds,
                        "tenantId", tenantId,
                        "limit", 12
                    )
                ).list(record -> {
                    Map<String, Object> metadata = new HashMap<>(
                        record.get("metadata").asMap()
                    );
                    metadata.put("graph_hops", record.get("hops").asInt());
                    metadata.put("retrieval_mode", "GRAPH_EXPANSION");

                    return new Document(
                        record.get("id").asString(),
                        record.get("text").asString(),
                        metadata
                    );
                })
            );
        }

        Map<String, Document> merged = new LinkedHashMap<>();
        seeds.forEach(document -> merged.putIfAbsent(
            document.getId(), document
        ));
        graphDocuments.forEach(document -> merged.putIfAbsent(
            document.getId(), document
        ));

        return List.copyOf(merged.values());
    }

    private String requireTrustedTenant(Query query) {
        Object value = query.context().get("tenant_id");
        if (!(value instanceof String tenantId) || tenantId.isBlank()) {
            throw new SecurityException("Thiếu tenant scope đã xác thực");
        }
        return tenantId;
    }
}
```

Đây là ví dụ triển khai theo schema minh họa, cần điều chỉnh package, constructor và kiểu metadata theo phiên bản dependency của dự án. Các import chính gồm `Document`, `VectorStore`, `SearchRequest`, `FilterExpressionBuilder`, `Query`, `DocumentRetriever` và các kiểu `Driver`, `Session`, `SessionConfig` của Neo4j Java Driver.

Một số điểm cần giữ khi hoàn thiện:

- `tenant_id` trong `Query.context()` phải được tạo từ danh tính đã xác thực ở server, không lấy trực tiếp từ request body.
- Mỗi lần retrieval tạo một Neo4j `Session` riêng và đóng bằng try-with-resources. `Driver` có thể được chia sẻ; `Session` không thread-safe.
- Graph query dùng tham số hóa, relationship type cố định, giới hạn số bước và `LIMIT`.
- Kết quả graph expansion được gắn metadata `graph_hops` và `retrieval_mode`; không giả vờ có vector score nếu không tính score.
- Dedupe theo ID chunk ổn định; giữ document seed trước, sau đó thêm các chunk graph mở rộng.
- Cần kiểm tra tenant trên cả seed và neighbor, đồng thời bảo đảm graph relation không tạo đường nối ngoài phạm vi.
- Cần bổ sung kiểm tra provenance, version, status và citation trước khi đưa document vào generation.

`requireTrustedTenant` chỉ minh họa contract. Ứng dụng phải tạo `Query` sau khi xác thực principal, ví dụ:

```java
Query query = Query.builder()
    .text(userQuestion)
    .context(Map.of("tenant_id", authenticatedPrincipal.tenantId()))
    .build();

List<Document> evidence = graphDocumentRetriever.retrieve(query);
```

Không để LLM tự chọn tenant hoặc sửa context này.

## 9. Tích hợp retriever tùy chỉnh với RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` cho phép cấu hình một `DocumentRetriever`. Do đó, retriever kết hợp vector và graph có thể trở thành retrieval module trong Modular RAG:

```java
Advisor graphRagAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(graphDocumentRetriever)
    .build();

String answer = chatClient.prompt()
    .advisors(graphRagAdvisor)
    .user(question)
    .call()
    .content();
```

Đây là cách tích hợp cơ bản khi retriever nhận được đủ thông tin request. Với tenant scope động, cần bảo đảm adapter của advisor truyền được context đã xác thực vào `Query.context()` mà custom retriever nhận. Hãy kiểm tra điều này bằng integration test ở đúng phiên bản Spring AI. Nếu không thể bảo đảm, điều phối thủ công như phần trước hoặc tạo adapter nhận scope tường minh; không dựa vào `ThreadLocal` không được truyền qua executor hoặc luồng reactive.

`RetrievalAugmentationAdvisor` còn hỗ trợ query transformer, document joiner, document post-processor và query augmenter. Có thể thêm `CompressionQueryTransformer` trước retrieval cho follow-up, reranker sau graph expansion và `ContextualQueryAugmenter` để tạo context. Không phải mọi use case đều cần toàn bộ module; thêm từng bước khi có số liệu chứng minh cải thiện.

## 10. Các kiểu truy vấn graph bằng Cypher

Graph retrieval thường dùng các pattern Cypher cố định. Ví dụ tìm service phụ thuộc trực tiếp hoặc gián tiếp vào một database:

```cypher
MATCH path = (service:Entity)-[:DEPENDS_ON|READS_FROM*1..3]->
    (target:Entity {canonicalId: $targetId})
WHERE service.entityType = 'SERVICE'
  AND all(node IN nodes(path) WHERE node.tenantId = $tenantId)
RETURN service.canonicalId AS serviceId,
       service.name AS serviceName,
       length(path) AS distance
ORDER BY distance ASC
LIMIT $limit
```

Query giới hạn đường đi từ một đến ba cạnh. Trong Cypher, variable-length relationship cho phép duyệt nhiều bước; cần đặt giới hạn trên để tránh path explosion. Tên node, relationship và property trong query phải khớp schema đã xây dựng.

Ví dụ tìm tài liệu chứng minh quan hệ:

```cypher
MATCH (source:Entity {canonicalId: $sourceId, tenantId: $tenantId})
      -[fact:DEPENDS_ON]->
      (target:Entity {canonicalId: $targetId, tenantId: $tenantId})
MATCH (chunk:Document {id: fact.sourceChunkId})
WHERE chunk.metadata.tenant_id = $tenantId
RETURN source.name AS source,
       target.name AS target,
       fact.confidence AS confidence,
       chunk.id AS evidenceChunkId,
       chunk.text AS evidenceText,
       chunk.metadata AS sourceMetadata
LIMIT $limit
```

Đường đi graph cho biết cấu trúc quan hệ; chunk được trả về cung cấp bằng chứng văn bản. Nếu quan hệ không có `sourceChunkId` hoặc provenance tương đương, hệ thống cần đánh dấu rằng quan hệ chưa thể dẫn nguồn đầy đủ.

## 11. NL2Cypher an toàn

NL2Cypher cho phép mô hình tạo truy vấn graph từ câu hỏi tự nhiên. Đây là cách linh hoạt cho câu hỏi có cấu trúc nhưng tạo thêm bề mặt rủi ro.

Không thực thi trực tiếp query do model sinh. Một pipeline an toàn hơn:

1. Cung cấp schema rút gọn và các loại quan hệ được phép.
2. Yêu cầu model trả một cấu trúc query draft cùng tham số, không nối dữ liệu người dùng vào chuỗi query.
3. Parse và kiểm tra query theo allowlist hoặc AST validator.
4. Chỉ cho phép thao tác đọc, chặn `CREATE`, `MERGE`, `DELETE`, `SET`, `REMOVE`, `DROP` và procedure không được phép.
5. Bắt buộc filter tenant và trạng thái tài liệu.
6. Giới hạn traversal depth, result rows, timeout và kích thước trả về.
7. Thực thi bằng tài khoản Neo4j chỉ đọc.
8. Kiểm tra kết quả và provenance trước generation.

Cypher parameters bảo vệ giá trị đầu vào như tên thực thể và tenant ID. Chúng không thay thế kiểm tra cấu trúc query. Label và relationship type thường nên chọn từ query template cố định hoặc allowlist; không nhận tên schema tùy ý do model tạo.

Với truy vấn lặp lại như “tìm service phụ thuộc vào X”, một template tham số hóa thường dễ kiểm thử và vận hành hơn NL2Cypher. Chỉ dùng NL2Cypher khi câu hỏi cần cấu trúc truy vấn linh hoạt và ứng dụng có khả năng kiểm tra query đáng tin cậy.

## 12. Graph RAG và citation/provenance

Graph có thể giúp giải thích vì sao hai thực thể được liên kết, nhưng chỉ khi relationship giữ nguồn. Một câu trả lời như “Order API bị ảnh hưởng vì nó phụ thuộc vào Inventory Service, mà Inventory Service đọc từ Stock Database” cần bằng chứng cho cả hai cạnh.

Nên giữ một cấu trúc trace:

| Thành phần | Thông tin cần giữ |
|---|---|
| Node seed | ID chunk hoặc entity được vector/exact search tìm thấy |
| Path | Danh sách entity và relationship đã đi qua |
| Fact | ID quan hệ, confidence, thời điểm hiệu lực và trạng thái xác minh |
| Evidence | Chunk ID, document ID, version và location |
| Retrieval | Query, filter, số hop, limit và thứ tự kết quả |
| Generation | Claim nào sử dụng fact/evidence nào |

Không dẫn citation chỉ đến node entity nếu người đọc cần kiểm tra phát biểu. Hãy ánh xạ quan hệ về chunk nguồn, sau đó dùng document registry để tạo title, URI và vị trí đã xác minh.

Nếu một quan hệ được nhiều tài liệu hỗ trợ, có thể trả nhiều evidence ID. Nếu có nguồn phủ định hoặc mâu thuẫn, không xóa nguồn đó khỏi graph chỉ vì một cạnh khác có confidence cao hơn; cần lưu trạng thái và thời điểm để retrieval đánh giá đúng.

## 13. Bảo mật trong Graph RAG

Graph traversal có thể mở rộng từ một node được phép đến các node lân cận không được phép. Chỉ lọc document cuối cùng là chưa đủ nếu đường đi đã tiết lộ tên thực thể, số lượng hoặc quan hệ nhạy cảm.

Các nguyên tắc cần thực hiện:

- Tạo tenant và access scope từ principal đã xác thực.
- Áp dụng filter trên seed, entity, relationship và document neighbor theo policy.
- Với dữ liệu phân vùng cao, cân nhắc database hoặc graph subgraph riêng cho tenant.
- Dùng tài khoản Neo4j có quyền tối thiểu; tài khoản truy vấn RAG thường chỉ cần đọc.
- Dùng Cypher parameters, query template cố định và allowlist schema.
- Giới hạn độ sâu, số đường đi, số kết quả và thời gian truy vấn.
- Không cho LLM thực thi query ghi hoặc gọi procedure tùy ý.
- Coi entity và relationship được LLM trích xuất là candidate data cần kiểm tra.
- Kiểm tra prompt injection trong chunk; không để text tài liệu điều khiển tool hoặc truy vấn graph.
- Không đưa metadata nội bộ hoặc thông tin tenant khác vào context, citation hay trace công khai.

Một graph query có thể đi qua node thuộc tenant khác rồi trả về một chunk thuộc tenant hiện tại. Nếu quan hệ xuyên tenant không được phép, cần chặn traversal ở mọi bước chứ không chỉ lọc node cuối. Thiết kế graph và query policy phải thống nhất với mô hình quyền của ứng dụng.

## 14. Giới hạn và chi phí của Graph RAG

Graph RAG bổ sung khả năng điều hướng quan hệ nhưng cũng tạo ra nhiều công việc mới.

| Giới hạn | Tác động | Cách kiểm soát |
|---|---|---|
| Entity extraction sai | Tạo node hoặc quan hệ không có trong nguồn | Schema validation, provenance, review và test extractor |
| Entity resolution sai | Gộp nhầm hai thực thể hoặc tạo node trùng | Canonical ID, namespace, alias và xác minh nguồn |
| Graph không đầy đủ | Không tìm thấy đường đi dù tài liệu có thông tin | Theo dõi coverage và fallback về vector/full-text search |
| Graph lỗi thời | Trả quan hệ đã thay đổi hoặc hết hiệu lực | Versioning, valid-time, re-ingestion và xóa/cập nhật cạnh |
| Path explosion | Một seed mở rộng ra quá nhiều node và chunk | Giới hạn hop, loại quan hệ, fan-out, topK và timeout |
| Nhiễu từ hàng xóm | Chunk được liên kết nhưng không trả lời câu hỏi | Rerank, kiểm tra evidence và giới hạn context |
| Schema bias | Chỉ tìm thấy quan hệ đã được mô hình hóa | Theo dõi câu hỏi thất bại và mở rộng schema có kiểm soát |
| Chi phí ingestion | LLM extraction, entity resolution và graph writes làm tăng thời gian/chi phí | Batch, incremental update, cache và chỉ trích xuất loại quan hệ cần thiết |
| Vận hành phức tạp | Cần quản lý graph schema, index, backup và consistency | Bắt đầu từ use case hẹp và đo lợi ích trước khi mở rộng |
| Khó giải thích confidence | Điểm similarity, confidence extraction và path length có ý nghĩa khác nhau | Giữ từng tín hiệu riêng; không cộng tùy tiện thành một điểm |

Graph RAG không tự động chính xác hơn vector RAG. Nếu graph được tạo từ extraction sai, retrieval có thể khuếch đại lỗi bằng cách nối nhiều node dựa trên một cạnh sai. Vì vậy, provenance, validation và đánh giá theo câu hỏi là thành phần bắt buộc.

## 15. Khi nào nên dùng Graph RAG?

Graph RAG phù hợp khi câu hỏi phụ thuộc vào quan hệ giữa các thực thể, cần đi qua nhiều bước hoặc cần giải thích nguồn gốc của kết luận.

| Loại câu hỏi | Chiến lược phù hợp |
|---|---|
| “Tài liệu nói gì về timeout?” | Vector retrieval thường đủ |
| “Dịch vụ nào phụ thuộc gián tiếp vào database X?” | Vector seed + graph traversal |
| “Ai sở hữu service A và team đó phụ trách service nào khác?” | Entity retrieval + graph traversal |
| “Có bao nhiêu đơn hàng có sản phẩm X?” | Query cấu trúc trên database/graph, không nên dựa vào similarity |
| “Những chủ đề rủi ro phổ biến trong toàn corpus là gì?” | Community/cluster summary + truy xuất bằng chứng |
| “Tài liệu nào chứng minh quan hệ A phụ thuộc B?” | Graph path + provenance chunk |

Không cần graph nếu dữ liệu chủ yếu là các đoạn độc lập, câu hỏi chủ yếu tìm đoạn gần nghĩa, quan hệ giữa thực thể ít quan trọng hoặc chi phí xây graph vượt lợi ích. Có thể bắt đầu với vector search, ghi nhận nhóm câu hỏi thất bại vì thiếu quan hệ rồi bổ sung graph cho đúng phần đó.

## 16. Đánh giá Graph RAG

Đánh giá cần đo cả chất lượng retrieval lẫn độ đúng của graph.

### 16.1. Đánh giá graph construction

- Entity precision/recall: thực thể trích xuất có đúng và đủ không?
- Relation precision/recall: loại và chiều quan hệ có đúng không?
- Entity resolution accuracy: alias có được gộp đúng không?
- Provenance coverage: mỗi quan hệ có nguồn truy vết không?
- Freshness: quan hệ đã hết hiệu lực có được cập nhật không?
- Tenant isolation: node và relationship có giữ đúng phạm vi không?

### 16.2. Đánh giá retrieval

- Recall@K và Precision@K của chunk seed.
- Multi-hop path recall: có tìm được các mắt xích cần thiết không?
- Path precision: các đường đi có hợp lệ theo schema và nguồn không?
- Entity disambiguation accuracy.
- Provenance completeness: mọi cạnh quan trọng có chunk hỗ trợ không?
- Context size, duplicate rate và tỷ lệ chunk mở rộng thực sự hữu ích.

### 16.3. Đánh giá câu trả lời

- Claim faithfulness: phát biểu có được chunk/fact hỗ trợ không?
- Relation correctness: mô hình có diễn giải đúng chiều và loại quan hệ không?
- Citation coverage: từng cạnh hoặc kết luận có nguồn không?
- Answer completeness cho câu hỏi nhiều bước.
- Abstention khi graph thiếu cạnh hoặc nguồn mâu thuẫn.
- Latency, token cost và chi phí graph query.

So sánh ít nhất ba cấu hình trên cùng bộ test: vector-only, graph-only và hybrid vector+graph. Với hybrid, đo lợi ích của từng số hop và từng loại quan hệ. Không chỉ so sánh độ trôi chảy của câu trả lời; cần kiểm tra đường đi và nguồn cụ thể.

## 17. Các lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Vector seed đúng nhưng graph không mở rộng | Chunk chưa liên kết entity hoặc ID không khớp | Kiểm tra `MENTIONS`, canonical ID và ingestion lineage |
| Graph trả quá nhiều chunk | Fan-out lớn hoặc duyệt quá nhiều loại quan hệ | Giới hạn hop, relationship type, topK và rerank |
| Câu trả lời nối sai hai thực thể cùng tên | Entity resolution thiếu tenant/type/namespace | Tạo canonical ID có namespace và disambiguation |
| Quan hệ không có nguồn | Extraction pipeline không lưu provenance | Bắt buộc source chunk cho từng fact trước khi publish |
| Trả quan hệ đã hết hiệu lực | Không quản lý valid-time hoặc version | Lọc theo trạng thái và thời gian hiệu lực |
| Query NL2Cypher chạy ngoài phạm vi | Thực thi raw query từ LLM | Allowlist/AST validation, read-only account và tenant filter |
| Graph-only bỏ lỡ nội dung chi tiết | Graph chỉ lưu entity và relation, không giữ chunk | Kết hợp chunk retrieval và provenance |
| Graph RAG không tốt hơn vector-only | Câu hỏi không cần quan hệ hoặc graph extraction nhiễu | Chọn đúng nhóm câu hỏi, đo ablation và không ép dùng graph |
| Kết quả khác nhau giữa các lần chạy | Graph thay đổi hoặc query không có giới hạn ổn định | Ghi graph version/snapshot, query params và tie-breaker |
| Rò rỉ qua đường đi graph | Chỉ lọc document cuối, không lọc node/cạnh trung gian | Áp dụng ACL xuyên suốt traversal hoặc phân vùng graph |

## 18. Quy trình triển khai đề xuất cho SPRING_AI_RAG

Khi bổ sung Graph RAG vào module, có thể triển khai theo trình tự:

1. Thu thập các câu hỏi thực tế mà vector-only retrieval thường bỏ sót do cần quan hệ hoặc nhiều bước.
2. Xác định entity type, relationship type và provenance cần có cho các câu hỏi đó.
3. Chọn Neo4j hoặc graph database phù hợp; quyết định có dùng chung hạ tầng với vector store hay không.
4. Ingest document/chunk và embedding bằng Spring AI `VectorStore` hoặc `Neo4jVectorStore`.
5. Trích xuất entity và relationship theo schema; validate và resolve trước khi ghi graph.
6. Liên kết chunk với entity, lưu source ID, version, tenant và thời gian hiệu lực.
7. Tạo custom `DocumentRetriever` kết hợp vector seed với Cypher traversal giới hạn.
8. Áp dụng tenant/access filter trên mọi bước và dùng query parameters.
9. Hợp nhất, deduplicate và rerank chunk; giữ metadata path/provenance.
10. Dựng context cho model gồm chunk bằng chứng và đường quan hệ có nguồn.
11. Validate claim, citation và giới hạn câu trả lời sau generation.
12. Đánh giá vector-only, graph-only và hybrid; theo dõi chất lượng, latency, chi phí và graph freshness.

Nên bắt đầu bằng một domain nhỏ, một số loại entity/relationship và một nhóm câu hỏi nhiều bước. Khi đo được lợi ích, mới mở rộng schema, community summary hoặc NL2Cypher. Graph schema cần được quản lý như một hợp đồng dữ liệu có version, migration và test.

## 19. Bài tập thực hành

Giả sử kho tri thức có các tài liệu:

- Tài liệu A: `Order API` gọi `Inventory Service`.
- Tài liệu B: `Inventory Service` đọc dữ liệu từ `Stock Database`.
- Tài liệu C: `Backup Service` sao lưu `Stock Database`.
- Tài liệu D: `Billing Service` gọi `Payment Gateway`.

Người dùng hỏi: “Nếu Stock Database gặp sự cố, thành phần nào trong luồng đơn hàng có thể bị ảnh hưởng và ai chịu trách nhiệm sao lưu?”.

Hãy thực hiện:

1. Thiết kế node `Document`, `Entity` và relationship type cần thiết.
2. Xác định canonical ID và alias cho các entity.
3. Trích xuất quan hệ từ A, B, C và gắn source chunk cho từng cạnh.
4. Tạo vector index cho chunk và tìm seed liên quan đến Stock Database.
5. Viết Cypher mở rộng tối đa hai bước từ seed, có filter tenant và giới hạn kết quả.
6. Trả các chunk nguồn cho từng quan hệ trong đường đi.
7. So sánh kết quả với vector-only retrieval trên cùng câu hỏi.
8. Thêm một entity khác cùng tên `Stock Database` thuộc tenant B và kiểm tra không có đường đi xuyên tenant.
9. Giả lập một cạnh sai hoặc hết hiệu lực và xác định cách hệ thống phát hiện.
10. Đo multi-hop path recall, citation coverage, latency và chi phí ingestion/retrieval.

Bài tập đạt yêu cầu khi hệ thống tìm đúng các mắt xích trong graph, giữ được bằng chứng nguồn cho từng quan hệ, không truy cập dữ liệu tenant khác và có thể giải thích giới hạn của kết luận.

## Kết luận

Retriever vector thuần túy tìm các đoạn gần nghĩa nhưng không tự biểu diễn hoặc duyệt chuỗi quan hệ giữa thực thể. Graph RAG bổ sung knowledge graph để tìm thực thể, quan hệ nhiều bước, chủ đề toàn cục và nguồn gốc của dữ kiện; vector search vẫn hữu ích để tìm điểm bắt đầu và nội dung chunk. Trong Spring AI, có thể dùng `Neo4jVectorStore` cho embedding search, `DocumentRetriever` để xây retriever tùy chỉnh và `RetrievalAugmentationAdvisor` để lắp ghép pipeline; Neo4j Driver hoặc Spring Data Neo4j đảm nhiệm truy vấn graph. Chất lượng Graph RAG phụ thuộc vào schema, entity resolution, provenance, freshness, ACL và giới hạn traversal. Chỉ nên thêm graph khi bộ câu hỏi thực tế cần quan hệ và đánh giá cho thấy hybrid retrieval cải thiện bằng chứng hoặc khả năng giải thích.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference: Neo4j Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html)
- [Spring AI API: DocumentRetriever](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html)
- [Neo4j Labs: GraphRAG](https://neo4j.com/labs/genai-ecosystem/graphrag/)
- [Neo4j Java Driver Manual: Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Cypher Manual: MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/match/)
- [Neo4j Cypher Manual: Parameters](https://neo4j.com/docs/cypher-manual/current/syntax/parameters/)
