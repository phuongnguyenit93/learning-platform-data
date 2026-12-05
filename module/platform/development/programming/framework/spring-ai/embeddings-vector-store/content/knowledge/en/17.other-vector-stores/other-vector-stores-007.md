# Neo4j When Linking Vector Retrieval with Graph Data

When a question only requires finding a passage semantically close to user input, a conventional vector store works well. However, many questions also depend on relationships among people, products, organizations, events, documents, or system components. For example, “Which policies apply to the products currently used by this customer?” requires finding policies semantically and then traversing relationships among customer, contract, product, and document.

Neo4j fits this class of problems because it combines graph storage with vector indexes in a single database. Spring AI's `Neo4jVectorStore` manages documents, metadata, and embeddings for semantic search; nodes and relationships in Neo4j add structure so the application can expand results across related entities.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, Neo4j is worth considering when an application needs both semantic retrieval and multi-hop relationship traversal. Its value lies not merely in storing vectors inside a graph database, but in combining vector retrieval with Cypher traversal to build context that captures relationships and explains provenance.

## 1. When Should You Choose Neo4j?

Neo4j models data as a graph of nodes, relationships, and properties. Nodes represent entities; relationships represent how entities connect; properties store attributes on nodes or relationships. Vector embeddings can be stored on nodes or relationships and queried through vector indexes.

Neo4j is helpful when questions combine two kinds of information:

- **Semantic:** finding documents, passages, or entities whose content is close to the question.
- **Structural:** following relationships to find subjects, sources, components, dependencies, conditions, or related entities.

Examples:

| Problem | What Vector Retrieval Finds | What Graph Traversal Adds |
|---|---|---|
| Customer support | Passage explaining how to resolve a payment error | Which plan the customer uses, which order owns the transaction, which service is tied to the error |
| Policy lookup | Policy passages close to the question | Which products, countries, customer segments, or contracts the policy applies to |
| Technical documentation | Passage describing an error or configuration | Which services depend on the failing module, owners, and impacted systems |
| Research | Articles or excerpts related to a topic | Authors, organizations, cited works, and relationships between concepts |
| Enterprise knowledge management | Document chunks with relevant content | Relationships across processes, roles, systems, assets, and regulations |

If an application only needs to store chunks and run straightforward similarity search without modeling rich relationships, PGvector or another dedicated vector store may be simpler. Neo4j shows its advantage when graph traversal is a genuine part of the retrieval logic.

## 2. Architecture Combining Neo4jVectorStore and the Graph

Spring AI provides `Neo4jVectorStore` to store `Document`s and execute similarity search. By default, documents are stored as nodes labeled `Document`; embeddings live in the `embedding` property, and metadata is stored alongside the document. Vector indexes support k-nearest-neighbors search via HNSW.

Applications can enrich the graph with business nodes and relationships created during the ingestion pipeline:

```mermaid
flowchart TD
    A[Source Documents] --> B[DocumentReader and Chunking]
    B --> C[Document chunks]
    C --> D[Neo4jVectorStore.add]
    D --> E[(Neo4j Document nodes + vector index)]
    B --> F[Entity / Relation extraction]
    F --> G[(Entity nodes and relationships)]
    E --> H[Vector similarity search]
    G --> I[Cypher graph traversal]
    H --> J[Document candidates]
    J --> I
    I --> K[Graph-enriched context]
    K --> L[LLM / RAG response]
```

Illustrative model:

```text
(:Document {id, text, metadata, embedding})
    -[:MENTIONS]->(:Entity {id, name, kind})
    -[:FROM_SOURCE]->(:Source {id, uri, title})

(:Entity)-[:RELATED_TO {relation, confidence}]->(:Entity)
(:Entity)-[:PART_OF]->(:Product)
(:Customer)-[:USES]->(:Product)
(:Contract)-[:COVERS]->(:Product)
```

`Neo4jVectorStore` manages document nodes and the vector index. The application is responsible for entity extraction, identifier normalization, relationship creation, and maintaining the business graph. The vector store does not automatically infer `MENTIONS`, `USES`, or `RELATED_TO` relationships from document text alone.

## 3. Integrating Neo4jVectorStore with Spring AI

### 3.1. Adding the Dependency

For Spring AI 2.1.x, the starter for Neo4j is:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-neo4j</artifactId>
</dependency>
```

Manage versions using your project's Spring AI BOM. Spring AI 2.1.0 documentation requires Neo4j 5.15 or later and an `EmbeddingModel` bean to generate embeddings when adding documents or searching by query text.

### 3.2. Configuring Connection and Vector Index

Example `application.yml`:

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

Key properties:

| Property | Spring AI 2.1.0 Default | Meaning |
|---|---|---|
| `spring.neo4j.uri` | `neo4j://localhost:7687` | Neo4j connection URI |
| `spring.neo4j.authentication.username` | `neo4j` | Connection username |
| `spring.ai.vectorstore.neo4j.initialize-schema` | `false` | Whether to create required schema and vector index |
| `spring.ai.vectorstore.neo4j.database-name` | `neo4j` | Target database |
| `spring.ai.vectorstore.neo4j.index-name` | `spring-ai-document-index` | Vector index name |
| `spring.ai.vectorstore.neo4j.embedding-dimension` | Taken from index or `EmbeddingModel` if unset | Vector dimensions |
| `spring.ai.vectorstore.neo4j.distance-type` | `cosine` | Similarity metric; supports `cosine` and `euclidean` |
| `spring.ai.vectorstore.neo4j.label` | `Document` | Document node label |
| `spring.ai.vectorstore.neo4j.embedding-property` | `embedding` | Property storing vectors |

`initialize-schema` defaults to `false` in recent Spring AI releases. To have Spring AI create the schema/index, enable it explicitly. In production, you can manage schemas through separate migrations; in that case keep `false` and deploy constraints/indexes via your infrastructure pipeline. Avoid letting multiple application instances concurrently modify the schema on startup.

Dimensions must match both the embedding model and the vector index. If you change models or dimensions, evaluate and create a new index/generation instead of writing incompatible vectors into the same index.

### 3.3. Adding and Searching Documents

Once Spring Boot configures `EmbeddingModel` and `Neo4jVectorStore`, you can use Spring AI's common API:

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
            .text("Customers may request a refund within 30 days from the payment date.")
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

The string `filterExpression` above only illustrates passing a filter; in real applications, build expressions using `FilterExpressionBuilder` with a tenant ID obtained from the authenticated security context. Never concatenate untrusted input directly into a filter expression.

DSL example:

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

`Neo4jVectorStore` converts Spring AI's portable metadata filters into `WHERE` conditions matching the node's metadata properties. Metadata must be attached consistently to every chunk during ingestion so filters apply uniformly.

## 4. Extending the Graph from Document Nodes

After `vectorStore.add(...)` persists documents, the application can create related entity nodes and relationships. Use deterministic IDs for both documents and entities so operations are idempotent across retries without creating duplicates.

For example, a chunk referencing a product and a process:

```text
(:Document {id: "refund-policy:2026:chunk-001"})
  -[:MENTIONS]->(:Entity {id: "product:wallet", name: "Digital Wallet"})
  -[:MENTIONS]->(:Entity {id: "process:refund", name: "Refund"})

(:Entity {id: "product:wallet"})
  -[:RELATED_TO {relation: "SUPPORTS"}]->
(:Entity {id: "process:refund"})
```

Relationships can be created via the Neo4j Java Driver. `Neo4jVectorStore` exposes the underlying `Driver` via `getNativeClient()`:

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
                "Neo4jVectorStore did not provide a native Driver"
            ));
    }

    public void connectEntities(String documentId) {
        List<Map<String, Object>> links = List.of(
            Map.of(
                "documentId", documentId,
                "entityId", "product:wallet",
                "name", "Digital Wallet",
                "kind", "PRODUCT"
            ),
            Map.of(
                "documentId", documentId,
                "entityId", "process:refund",
                "name", "Refund",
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

In this example, the `Document` node was already created by `Neo4jVectorStore.add(...)`; the query simply matches the node by ID and merges entities/relationships. If the vector store's configured `label` differs from `Document`, update the label in Cypher to match. `MERGE` allows the linking step to be re-run without creating duplicate relationships between the same pair of nodes and relationship type.

When writing Cypher directly, note that the Neo4j adapter stores metadata as property keys prefixed with `metadata.`. For instance, a `tenant_id` filter maps to property `metadata.tenant_id`; because the property name contains a dot, reference it with backticks like ``d.`metadata.tenant_id` `` in Cypher, not `d.metadata.tenant_id` as a nested map.

`Driver` is a shared Spring-managed client; do not close the driver after each query. Open a short-lived `Session` per operation and close the session with try-with-resources. Always use query parameters for data instead of concatenating user IDs or text into Cypher strings.

### Notes on Transaction Boundaries

`vectorStore.add(...)` and the Cypher statement creating relationships in this example are two separate operations. If writing the vector succeeds while creating graph relationships fails, the document exists without links. For production ingestion, track per-document state, retry graph link creation using deterministic IDs, or use a resumable outbox/workflow. Never assume two calls across separate layers automatically share a single Neo4j transaction.

## 5. Retrieving Vectors Then Expanding Context via the Graph

A controllable pattern is executing retrieval in two steps:

1. Use `Neo4jVectorStore.similaritySearch(...)` to retrieve candidate documents with metadata filtering.
2. Pass those document IDs into a Cypher query to fetch related entities, relationships, or connected nodes.

Example service returning mentioned entities and related entities:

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
                "Failed to obtain Neo4j Driver"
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

In this example, the tenant is filtered in both `SearchRequest` and the Cypher expansion. The second check ensures the graph query returns only data belonging to the authorized tenant even if a node or relationship carries incorrect metadata. `tenantId` must come from the authenticated security context, never from arbitrary client input.

Graph results should be bounded by node count, relationship types, and traversal depth. If an entity has thousands of neighbors, do not dump the entire neighborhood into context. Select relationship types meaningful to the question, deduplicate nodes, and cap neighbor counts to prevent context bloat.

## 6. Vector and Graph Querying in a Single Cypher Statement

Starting with Neo4j 2026.01, Cypher 25 introduces `SEARCH` to query vector indexes directly. Once you have a query vector, you can retrieve document candidates and expand the graph in the same query:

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

`$queryVector` must be produced by an embedding model compatible with the stored vectors and match the index dimensions. The Cypher query above demonstrates combining vector search and graph traversal; it does not compute a query embedding from plain text by itself.

To filter by tenant directly inside vector search, Neo4j 2026.01+ provides a `WHERE` subclause inside `SEARCH`, though filterable properties must be supported by the running Neo4j version's schema/index. In Spring AI, you can use `SearchRequest.filterExpression(...)` for portable metadata filtering. Never filter by tenant solely after retrieving `topK`, as that can return too few results or pull out-of-scope candidates into the application.

### Older Neo4j Versions

For versions that do not yet support `SEARCH`, the traditional vector index procedure can be used:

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

Neo4j introduced `SEARCH` for vector indexes in 2026.01 and deprecated `db.index.vector.queryNodes()` starting in 2026.04. Spring AI 2.1.0 documents compatibility with Neo4j 5.15 and later; distinguish Spring AI adapter capabilities from Neo4j-version-specific native Cypher syntax. Do not assume every Neo4j version supports `SEARCH`.

After creating an index, inspect its status:

```cypher
SHOW VECTOR INDEXES;
```

The index must be in the `ONLINE` state before querying. If it is still `POPULATING`, vector search cannot use it yet.

## 7. Combining Vectors, Full-Text, and Graph Structure

Vector search matches semantically similar content, yet can miss exact error codes, product names, contract numbers, or acronyms. Full-text search matches exact keywords; graph traversal discovers relationships and structure across nodes. Neo4j can combine multiple retrieval signals:

| Signal | Where It Excels | Example |
|---|---|---|
| Vector search | Semantics, paraphrasing, related concepts | “unable to sign in” matches “authentication failed” |
| Full-text search | Proper nouns, codes, exact keywords | `ERR-4021`, `Neo4jVectorStore`, `contract-009` |
| Graph traversal | Multi-hop relationships, dependencies, membership | Finding services depending on a failing module |
| Structural embedding | Topological or neighborhood similarity | Nodes sharing structural patterns with another entity group |

Neo4j supports hybrid retrieval combining full-text and vector search; Neo4j Graph Data Science can compute structural embeddings such as FastRP to capture topology. When merging results from multiple signals, do not compare raw scores directly because different sources operate on different scales. Rank each list separately and combine via Reciprocal Rank Fusion (RRF) or Weighted RRF.

The latest Neo4j hybrid examples use Cypher 25 and require Neo4j 2026.09 or later so `SEARCH` can query both vector indexes and full-text indexes. On older versions, use the corresponding procedures/syntax or orchestrate separate query steps in the application.

## 8. Managing IDs, Upserts, and Graph Lifecycle

Document nodes need deterministic IDs so both the vector store and graph relationships point to the exact same record. A source document is usually split into multiple chunks, so each chunk has its own ID while still linking back to a shared `Source` or `Entity`.

Example convention:

```text
source_id: refund-policy-2026
document_id: refund-policy-2026:v3:chunk-0001
entity_id: product:wallet
```

`Neo4jVectorStore` supports `upsert` with `EmbeddedDocument`. Writing again with the same ID replaces the document's text, embedding, and metadata; metadata keys omitted from the new upsert are removed. Other properties, other labels, and relationships on the node are preserved. This is helpful when updating chunk content while keeping graph links intact, though the application must manage adding/removing relationships if entity extraction changes.

When deleting a document or version, decide how graph relationships should be handled:

- Delete `MENTIONS` and `FROM_SOURCE` relationships attached to deleted document chunks.
- Delete `Source` or `Entity` nodes only when no other nodes reference them and data policy permits.
- If merely deprecating an old version, update metadata status and retrieval filters so stale versions are not inadvertently expanded into graph context.
- Use transactions or retryable workflows so vector documents and graph relationships do not drift out of sync permanently.

Never delete an entity solely because one document was deleted. That entity may still be referenced by other documents or relationships.

## 9. Metadata Filtering and Authorization During Graph Expansion

`Neo4jVectorStore` metadata filters translate into `WHERE` conditions in Neo4j queries. Fields such as `tenant_id`, `document_version`, `language`, `status`, and `source_id` should be attached to every chunk.

During graph expansion, re-enforce the appropriate access scope:

1. Extract tenant/user/roles from the authenticated security context.
2. Filter candidate documents via `SearchRequest.filterExpression(...)`.
3. In the graph query, constrain document IDs and tenant; for entities shared across tenants, enforce permissions on relationships or ownership properties.
4. Pass only authorized nodes and relationships into the LLM context.
5. Never treat an entity's link to a retrieved document as authorization to read every other document linked to that entity.

Graph traversal can cross multiple data sources. Without access checks at every hop, an authorized chunk can lead to related information belonging to another tenant or permission group. For complex ACLs, enforce predicates inside the graph query or re-verify permissions against the authoritative source system.

## 10. Bounding Graph Traversal to Prevent Context Bloat

A node can have many relationships. Expanding multiple hops across all relationship types for top-10 documents can pull thousands of nodes and blow past LLM token limits.

Practical guidelines:

- Traverse only relationship types relevant to the question class, such as `MENTIONS`, `DEPENDS_ON`, `APPLIES_TO`.
- Cap traversal depth—usually start with one or two hops and measure quality.
- Cap neighbors per entity and entities per document.
- Deduplicate by ID before assembling context.
- Project only needed properties such as name, kind, relation, confidence, and source rather than returning all node properties.
- Prefer paths backed by clear evidence/sources; avoid treating unverified inferred edges as established facts.
- Retain document IDs and relationship paths to support citations and explain why context was included.

Do not expand the entire graph just because vector retrieval hits a popular entity. Graph context must be curated for the question and the generative model's token budget.

## 11. When to Use Neo4jVectorStore vs. Native Cypher?

| Need | Recommended API | Reason |
|---|---|---|
| Adding documents and generating embeddings | `Neo4jVectorStore.add(...)` | Spring AI handles embedding, metadata, and document persistence |
| Finding similar documents | `Neo4jVectorStore.similaritySearch(...)` | Uses `SearchRequest`, `topK`, threshold, and portable metadata filters |
| Deleting by ID or metadata filter | `Neo4jVectorStore.delete(...)` | Keeps deletion logic on the common abstraction |
| Creating entity nodes and relationships | Neo4j `Driver` + Cypher | Graph-specific operations |
| Expanding neighbors/paths post-retrieval | Neo4j `Driver` + Cypher | Requires graph-model traversal and projection |
| Using Neo4j's new vector `SEARCH` clause | Native Cypher via `Driver` | Combines vector index and graph patterns in one query |
| Managing indexes or constraints | Migrations / admin Cypher | Controls schema per deployment environment |

Keep standard document persistence and search on `VectorStore`. Use the native client for graph-specific operations outside the abstraction. This keeps business services less coupled to Cypher and isolates specialized queries inside infrastructure adapters.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only vectors without creating relationships | Vector search works, but no graph context exists | Add entity extraction, resolution, and a graph writer to ingestion |
| Using entity name as ID | Name collisions, multilingual variants, or spelling edits create duplicate nodes | Use deterministic canonical IDs from the source system |
| Unstable chunk IDs | Relationships point to stale nodes after re-chunking | Include source/version/chunking version in IDs or track mappings |
| Mismatched vector index dimensions | Documents fail to index or queries error out | Align dimensions across `EmbeddingModel` and index |
| Enabling `initialize-schema` casually in production | Multiple instances race to initialize schemas | Manage schemas/indexes via migrations or explicit deployment pipelines |
| Filtering tenant in vector search but omitting it in graph queries | Traversal leaks out-of-scope entities/documents | Enforce tenant/access predicates inside graph traversals |
| Unbounded or overly deep traversals | Bloated context, slow queries, and noisy output | Restrict relationship types, depth, fanout, and node counts |
| Concatenating user input into Cypher | Cypher injection vulnerability | Use query parameters and allowlist labels/relationship types |
| Comparing raw full-text and vector scores | Broken ranking fusion due to mismatched scales | Use rank fusion such as RRF/WRRF |
| Deleting `Document`s without cleaning up graph relationships | Graph retains orphan edges or stale links | Coordinate vector and graph lifecycles in a retryable workflow |

## 13. Testing Graph-Enhanced Retrieval Quality

Evaluate the system layer by layer to verify whether the graph actually improves retrieval or merely inflates context length.

| Test Area | What to Measure |
|---|---|
| Vector retrieval | Recall@K, Precision@K, MRR, or nDCG of document candidates |
| Graph expansion | Rate of accurate entity/relationship additions, path accuracy, and duplicate node rate |
| Context quality | Context token count, relevant evidence ratio, and source traceability |
| Answer quality | Citation correctness, groundedness, and answer completeness |
| Performance | P50/P95 latency of vector search, graph traversal, and full pipeline |
| Security | Tenant isolation, permissions on shared entities, and zero leakage across relationships |
| Lifecycle | Upsert, version deletion, graph writer retries, and recovery from partial failures |

Build one question set requiring multi-hop relationships and another requiring single-passage lookup. Compare three configurations: vector-only, vector + one-hop graph expansion, and vector + bounded graph expansion. If the graph does not improve answer quality or drives latency/context size too high, revisit your relationship model and expansion strategy.

## 14. Checklist Before Adopting Neo4j in RAG

- [ ] Business questions genuinely require entity relationships or multi-hop traversal.
- [ ] Selected Neo4j version satisfies Spring AI requirements and desired Cypher syntax.
- [ ] `EmbeddingModel`, dimensions, and distance type match the vector index.
- [ ] `Neo4jVectorStore` is configured and schema/index ownership is clearly assigned.
- [ ] Document IDs and entity IDs are deterministic with proper uniqueness constraints.
- [ ] Every chunk includes required tenant, source, version, and language metadata.
- [ ] Entity extraction/resolution produces canonical IDs and controlled relationship types.
- [ ] Graph writer uses `MERGE`, query parameters, and safe retry logic.
- [ ] Vector retrieval and graph expansion enforce identical authorization scopes.
- [ ] Traversals cap depth, relationship types, fanout, and context token budgets.
- [ ] Citations/provenance trace document IDs and graph paths back to original sources.
- [ ] Tested upserts, version deletions, and relationship synchronization.
- [ ] Benchmarked vector-only vs. graph-enriched retrieval on recall, latency, and answer quality.
- [ ] If using native `SEARCH`, verified Neo4j version/Cypher 25 support and `ONLINE` index state.

Neo4j fits when an application must combine semantic search with structured relationships. Spring AI's `Neo4jVectorStore` handles storing documents, embeddings, and metadata; Neo4j's `Driver` and Cypher handle building and querying the graph. When IDs, metadata, relationships, authorization, and traversal bounds are designed consistently, applications turn retrieved passages into context connected to surrounding entities and source data.

## 15. References

- [Spring AI 2.1.0 — Neo4j Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html): starter, `Neo4jVectorStore` configuration, metadata filtering, upsert, and native `Driver`.
- [Spring AI — Neo4jVectorStore API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/neo4j/Neo4jVectorStore.html): builder, `getNativeClient()`, and vector store operations.
- [Neo4j — Vector indexes](https://neo4j.com/docs/cypher-manual/current/indexes/search-indexes/vector-indexes/): creating vector indexes, metrics, HNSW, and querying indexes.
- [Neo4j — Cypher SEARCH clause](https://neo4j.com/docs/cypher-manual/current/clauses/search/): querying vector/full-text indexes with Cypher 25.
- [Neo4j — Hybrid search](https://neo4j.com/developer/genai-ecosystem/hybrid-search/): combining full-text, vector, and structural search via RRF/WRRF.
- [Neo4j — MATCH clause](https://neo4j.com/docs/cypher-manual/current/clauses/match/): pattern matching and querying nodes/relationships with Cypher.
