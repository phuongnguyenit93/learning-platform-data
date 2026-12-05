# Graph RAG and the Limitations of Pure Vector Retrievers

A vector retriever finds passages whose embeddings are semantically close to the question. This works well when a user asks about a concept, a procedure, or a specific passage in a document. However, many questions require connecting facts across multiple documents: which service depends on which component, which systems a change impacts, who owns a workflow, or how a chain of causes led to an incident. Passages semantically close to the question do not necessarily contain all the relationships needed to answer such queries.

Graph RAG (Graph Retrieval-Augmented Generation) adds a knowledge graph structure to the retrieval process. The system extracts entities and relationships from documents, links them back to source chunks, and combines semantic search with graph queries or traversals to gather additional related evidence. The model receives both text passages and explicit relationships, helping answer multi-hop questions with traceability to sources.

In `SPRING_AI_RAG`, Spring AI provides `VectorStore`, `Neo4jVectorStore`, the Modular RAG architecture, and the `DocumentRetriever` interface for building custom pipelines. Neo4j provides the graph database, Cypher, and vector indexing. Distinguish clearly: `Neo4jVectorStore` handles storing embeddings and similarity search in Neo4j; it does not automatically build an entity graph, extract relationships, or implement end-to-end Graph RAG. Applications combine these building blocks with the Neo4j Java Driver or Spring Data Neo4j to implement domain-appropriate graph retrieval.

## 1. Why Does Pure Vector Retrieval Have Limitations?

Vector search encodes questions and chunks as vectors and finds nearest neighbors using a metric such as cosine similarity. It excels at answering "which passages have content close to the question?". It does not automatically answer "through what chain of relationships are the entities in this passage connected?".

For example, suppose a knowledge base holds three documents:

- Document A: `Order API` calls `Inventory Service` to check stock.
- Document B: `Inventory Service` reads data from `Stock Database`.
- Document C: `Stock Database` is backed up by `Backup Service`.

A user asks: "If `Stock Database` goes down, which services in the order-processing flow are affected and which component handles backups?". Vector search can surface a passage mentioning `Stock Database`, yet it does not guarantee returning all three required relationships. Some chunks may never mention the phrase "order-processing flow", even though they hold an essential link.

A graph represents entities and relationships explicitly:

```mermaid
flowchart LR
    O[Order API] -->|CALLS| I[Inventory Service]
    I -->|READS_FROM| S[Stock Database]
    B[Backup Service] -->|BACKS_UP| S
    O -.->|source chunk A| A[Document A]
    I -.->|source chunk B| C[Document B]
    B -.->|source chunk C| D[Document C]
```

After locating `Stock Database` or a related chunk, a graph retriever can traverse relationships to uncover components farther along the knowledge network. Every edge and entity must still link back to its source chunk so the answer remains grounded in evidence.

### 1.1. Key Limitations of Pure Vector Retrievers

| Limitation | Why It Occurs | Example Difficult Question |
|---|---|---|
| No explicit relationship modeling | Embeddings capture passage semantics, not a typed relational model | "Which services depend directly and indirectly on this database?" |
| Hard to follow multi-hop chains | Each search ranks chunks independently; it does not traverse from entity to entity | "Through which components does A affect B?" |
| Lack of global view | topK favors snippets close to the query rather than summarizing corpus-wide themes | "What were the main root-cause categories across incidents this quarter?" |
| Confusing identically named entities | Two identically worded entities may belong to different tenants, products, or systems | "Which Spring service uses the `catalog` database?" |
| Weak at exact structural queries | Similarity cannot replace counting, relation filtering, or path checks | "How many services depend on component X?" |
| Fragmented provenance | Cross-chunk links must be stitched manually via IDs and metadata | "Why did the system conclude service A depends on C?" |

These limitations do not mean vector search is weak. Rather, vector search and graph search solve different classes of problems. For questions that merely require locating an explanatory passage, adding a graph can complicate architecture without improving results.

## 2. What Is Graph RAG?

Graph RAG is a RAG pattern that incorporates graph structures during data preparation and/or retrieval. The graph is typically a knowledge graph consisting of:

- **Nodes:** entities, documents, chunks, topics, or events.
- **Relationships:** typed edges between two nodes, such as `DEPENDS_ON`, `OWNS`, `MENTIONS`, `PART_OF`.
- **Properties:** attributes on nodes or relationships such as canonical name, type, tenant, validity window, confidence, and source.
- **Provenance:** links indicating which chunk/document an entity or relationship was extracted from.

Graph RAG commonly pairs vector search with graph traversal. Vector search locates semantic entry points; graph traversal expands outward to connected entities and facts along relationships. Some structural questions can query the graph directly with Cypher without vector search.

### 2.1. Knowledge Graphs and Lexical Graphs

Graph RAG can maintain multiple structural layers:

| Layer | Nodes and Relationships | Purpose |
|---|---|---|
| Lexical/document graph | Document, Chunk, `HAS_CHUNK`, `NEXT_CHUNK` | Preserves document structure and chunk order |
| Entity/domain graph | Entity, `MENTIONS`, `DEPENDS_ON`, `OWNED_BY` | Models domain entities and relationships |
| Claim/fact graph | Claim, `SUPPORTED_BY`, `ASSERTED_IN` | Records assertions together with evidence and sources |
| Topic/community graph | Community, `MEMBER_OF`, `SUMMARIZED_BY` | Clusters broad themes and produces global summaries |

Not every system needs all four layers. You can start with chunk-to-entity and entity-to-entity links, then add claims or communities when real needs emerge.

### 2.2. Vector Search and Graph Search Complement Each Other

Vector search can match a chunk mentioning "Inventory Service" or describing stock handling even when the question uses different phrasing. Graph search can then walk from `Inventory Service` via `READS_FROM` to `Stock Database`, and retrieve chunks describing related services.

A graph does not replace the source text. Nodes and relationships guide navigation; original chunks supply linguistic context and detailed evidence. When generating answers, supply both structural paths and relevant source passages in the context.

## 3. Data Modeling for Graph RAG

Graph design starts with the business questions you need to answer. Avoid extracting every noun and verb into an untyped, schema-less graph.

For example, a software architecture domain might use this schema:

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

An `Entity` node can carry properties such as:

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

A relationship can carry:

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

This is an illustrative schema. For relationships backed by multiple sources, consider modeling `Fact` as its own node to attach multiple `Evidence` records or confirmations. Placing `sourceChunkId` directly on a relationship works for simple cases, but struggles when the same relationship is corroborated or refuted across multiple independent documents.

### 3.1. Choosing a Typed Relationship Schema

Relationship types should have clear, stable semantics:

| Relationship | Meaning | Example |
|---|---|---|
| `DEPENDS_ON` | One component depends on another | `Order API` depends on `Inventory Service` |
| `CALLS` | One service invokes another | `Order API` calls `Inventory Service` |
| `READS_FROM` | Component reads data from a store | `Inventory Service` reads `Stock Database` |
| `OWNED_BY` | Component is owned by a team or individual | `Inventory Service` belongs to `Platform Team` |
| `MENTIONS` | Chunk mentions an entity | Architecture chunk mentions `Inventory Service` |
| `PART_OF` | Entity belongs to a larger system or group | `Inventory Service` is part of `Order Platform` |

Avoid using a generic `RELATED_TO` edge for everything if queries depend on edge semantics. Typed edges make queries sharper, though an overly granular schema increases ingestion and maintenance effort. Model only the relationship types meaningful for your use cases.

### 3.2. Entity Resolution and Canonical IDs

One entity may appear under many names: `Inventory Service`, `inventory`, `inventory-api`. Conversely, a single name like `catalog` may refer to multiple distinct databases or services.

Entity resolution should combine:

- Canonical names and aliases.
- Entity types (`SERVICE`, `DATABASE`, `TEAM`, `PRODUCT`).
- Tenant or namespace.
- Parent system and environment.
- IDs from a CMDB, catalog, or authoritative registry.
- Chunk context and neighboring entities.

Never merge two nodes merely because their names look alike or their embeddings are close. Incorrect merges create false paths and risk cross-tenant leaks.

## 4. Building the Graph from Documents

Graph RAG requires an additional ingestion pipeline alongside chunking and embedding.

```mermaid
flowchart TD
    A[Document source] --> B[Parse and normalize]
    B --> C[Chunking + metadata]
    C --> D[Embed and save to VectorStore]
    C --> E[Entity / relation extraction]
    E --> F[Schema validation]
    F --> G[Entity resolution]
    G --> H[Verify provenance and policy]
    H --> I[Upsert nodes and relationships]
    I --> J[Graph index / summaries]
    D --> K[Graph RAG retrieval]
    J --> K
```

Key stages:

1. **Parse and chunk:** preserve `document_id`, `chunk_id`, section, page, version, and source.
2. **Embed:** generate chunk vectors for semantic search.
3. **Entity extraction:** identify entities, aliases, types, and required attributes.
4. **Relationship extraction:** extract relationships between entities matching the defined schema.
5. **Validation:** validate node types, relationship types, property types, and chunk support.
6. **Entity resolution:** match an existing canonical node or create a new one.
7. **Provenance:** link extracted entities and relationships to their source chunks.
8. **Upsert:** write records with stable IDs supporting updates and deletes.
9. **Enrichment:** optionally compute clusters, summaries, or derived facts.

### 4.1. LLM Extraction Does Not Guarantee Truth

An LLM can extract a plausible-sounding relationship not actually stated in the document. For instance, if the text states "Inventory Service reads stock from Stock Database", the model might infer "Stock Database is backed up by Backup Service" even when the chunk never mentions it.

Therefore, treat extracted output as candidate data. The application should:

- Constrain output to the schema.
- Verify every entity and relationship traces back to a source chunk.
- Store confidence and extractor version as evaluation metadata—never treat confidence as ground truth.
- Use domain rules or structured registries to confirm critical relationships.
- Require review for high-impact or low-confidence edges.
- Support recording negated or conflicting facts rather than overwriting old facts blindly.

### 4.2. Preserving Provenance at the Relationship Level

If the graph stores only `A-[:DEPENDS_ON]->B`, the application knows an edge exists in the graph but cannot tell which document proved it. For explanation, auditing, or data correction, provenance is mandatory.

At minimum, store:

- `source_document_id` and `source_chunk_id`.
- Source position such as page or section.
- Document effective date and ingestion timestamp.
- Extractor and schema version.
- Verification or approval status.
- Confidence or evidence category if available.

When multiple sources are involved, use a `Fact` node linked to subject, predicate, object, and independent `Evidence` nodes. This lets you preserve supporting sources, refuting sources, and change history without overwriting a single edge.

## 5. Types of Graph RAG Retrieval

There is no single graph retrieval pattern. The right strategy depends on the question and data layout.

### 5.1. Text-Based Retrieval: Vector First, Graph Second

This is a common hybrid pattern:

1. Run vector search to find chunks close to the question.
2. Collect entities mentioned by those chunks.
3. Traverse relationships from those entities within bounded hops.
4. Fetch chunks linked to neighboring entities.
5. Merge seed and expanded chunks, deduplicate, and preserve provenance.

Example question: "Which services are affected if Stock Database goes down?". Vector search finds chunks mentioning `Stock Database`; graph traversal walks incoming dependency edges to identify services reading from that database.

### 5.2. Entity-Based Retrieval (Local Retrieval)

The system resolves entities from the question via exact match, full-text search, or vector search over entity names/descriptions, then retrieves connected chunks, facts, and neighbor entities.

Well suited for questions about a specific entity:

- "Who owns Inventory Service?"
- "Which APIs call Billing Service?"
- "Which documents describe tenant A's catalog database?"

Disambiguation is critical. When multiple entities share a name, use entity type, tenant, environment, or surrounding entities to pick the right node.

### 5.3. Cluster-Based Retrieval (Global Retrieval)

For broad thematic questions like "What are the main risk categories across the entire system?", a handful of chunks close to the query rarely reflect corpus-wide themes.

Graph algorithms can cluster entities into communities, generate summaries per community, and embed those summaries for retrieval. Algorithms like Louvain or Leiden can aid community detection on sufficiently large graphs. Summaries help answer global questions; when concrete claims are needed, follow links down to underlying entities and source chunks to verify.

Community summaries are syntheses that can lose nuance or introduce errors. Never rely on them as sole evidence for exact figures, policy terms, or specific relationships.

### 5.4. Graph-Based Retrieval via NL2Cypher

For cleanly structured questions, a model can translate natural language into Cypher to query the graph directly.

Examples:

- "How many services depend directly on Inventory Service?"
- "Find paths of at most three hops from Order API to Stock Database."
- "Which services belong to Platform Team without a backup owner?"

NL2Cypher requires the database schema, the question, and strict query-governance rules. Never execute raw LLM-generated Cypher unchecked. Use a read-only database account, label/relationship allowlists, depth and row limits, timeouts, write-clause blocking, and tenant enforcement. For recurring question patterns, parameterized query templates are usually safer and easier to maintain than letting a model generate arbitrary queries.

## 6. Graph RAG Example for Service Architecture

Suppose a system stores `Document` and `Entity` nodes with these relationships:

```text
(:Document)-[:MENTIONS]->(:Entity)
(:Entity)-[:DEPENDS_ON]->(:Entity)
(:Entity)-[:CALLS]->(:Entity)
(:Entity)-[:OWNED_BY]->(:Entity)
```

Question: "If `Stock Database` experiences an outage, which services are impacted within at most two dependency hops?".

Vector search locates chunks describing `Stock Database` or database outages. Graph traversal finds connected services via `DEPENDS_ON` or `READS_FROM`. The final output should include:

- The discovered services.
- The traversed relationship paths.
- Source chunks supporting each edge.
- Document tenant, version, and status.
- Scope caveats such as "based only on relationships recorded in the graph".

Never return only a list of service names without paths and sources. When an edge is wrong, users need to see which document produced that conclusion.

## 7. Using Neo4j with Spring AI

Spring AI 2.1.0 integrates `Neo4jVectorStore` to store embeddings and run similarity search in Neo4j. Neo4j is also a graph database capable of storing nodes and relationships. Applications can share one Neo4j database for chunk vectors and graph edges, or use a dedicated graph store depending on operational needs.

Keep these responsibilities distinct:

- `Neo4jVectorStore` implements `VectorStore` and handles vector retrieval.
- Neo4j Java Driver or Spring Data Neo4j handles node, relationship, and Cypher queries.
- Spring AI `DocumentRetriever` is the abstraction allowing custom retrievers to fetch `Document`s from a vector store, database, or knowledge graph.
- `RetrievalAugmentationAdvisor` orchestrates a custom `DocumentRetriever` within Modular RAG.

Spring AI does not automatically construct a full knowledge graph from documents simply by configuring `Neo4jVectorStore`. Entity extraction, entity resolution, relationship writes, graph traversal, and provenance checks remain the responsibility of your application pipeline or chosen integration libraries.

### 7.1. Neo4jVectorStore Dependencies and Configuration

With Spring Boot, add the starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-neo4j</artifactId>
</dependency>
```

Manage the starter version via the Spring AI BOM. Connection settings can live in `application.yml`:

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

`embedding-dimension` must match your actual embedding model. In production, manage schema initialization through controlled migrations and appropriate database privileges rather than enabling it blindly across all environments. Application accounts should adhere to least privilege.

### 7.2. Adding and Retrieving Document Vectors

With a `VectorStore` bean available, you can ingest chunks:

```java
List<Document> chunks = List.of(
    new Document(
        "architecture-v4-c018",
        "Order API calls Inventory Service to check inventory.",
        Map.of(
            "document_id", "architecture-v4",
            "tenant_id", "tenant-a",
            "document_version", "4",
            "title", "Order Platform Architecture",
            "section_path", "2.3 Inventory Check Flow"
        )
    )
);

vectorStore.add(chunks);

List<Document> seeds = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Which services interact with Stock Database?")
        .topK(8)
        .filterExpression(
            new FilterExpressionBuilder()
                .eq("tenant_id", "tenant-a")
                .build()
        )
        .build()
);
```

This handles vector retrieval. Chunks must carry tenant metadata populated from a trusted server-side source. The example hardcodes a tenant for illustration; in production, derive the filter from the authenticated principal or server policy.

### 7.3. Linking Chunks to Entities

After `vectorStore.add(chunks)` creates document nodes, the ingestion pipeline can use the Neo4j Driver to link nodes by chunk ID to entity nodes. Parameterized Cypher example:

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

Parameters `$chunkId`, `$canonicalEntityId`, `$tenantId`, `$entityName`, `$entityType`, `$documentId`, `$confidence`, and `$extractorVersion` are passed explicitly by the application. Never concatenate raw document text into Cypher strings.

When writing relationships between entities, record provenance:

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

This example uses a fixed relationship type `DEPENDS_ON`. If multiple relationship types are needed, select query templates from an application allowlist or use explicit schema writers; never let an LLM dictate arbitrary label or relationship type names. When one relationship has multiple supporting sources, consider a separate `Fact` node to store each piece of evidence.

### 7.4. Querying the Graph from Vector Seeds

After vector search, take the seed chunk IDs and expand to connected chunks through shared entities. Cypher example bounded to two relationship hops:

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

This query follows the illustrative schema above. Metadata property names and how `Document` properties are stored must match your project's `Neo4jVectorStore` configuration. `seedIds`, `tenantId`, and `limit` must be query parameters. Bounding `*1..2` and `LIMIT` prevents unbounded graph walks.

In multi-tenant graphs, enforce access checks on seed nodes, intermediate entities, and neighbor documents. A path traversing a node belonging to another tenant can leak entity existence or dependency structure even if the final chunk is filtered out. For sensitive data, partition the graph or ensure every node and edge along the path stays within authorized boundaries.

## 8. Implementing a Custom DocumentRetriever Combining Vector and Graph

Spring AI defines `DocumentRetriever` with `retrieve(Query)` returning `List<Document>`. This interface can query a vector store, database, or knowledge graph. A custom retriever can use vector search for seeds and then the Neo4j Driver for graph expansion.

Example skeleton:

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
            throw new SecurityException("Missing authenticated tenant scope");
        }
        return tenantId;
    }
}
```

This implementation follows the illustrative schema; adjust packages, constructors, and metadata types to match your project's dependency versions. Key imports include `Document`, `VectorStore`, `SearchRequest`, `FilterExpressionBuilder`, `Query`, `DocumentRetriever`, plus Neo4j Java Driver types `Driver`, `Session`, and `SessionConfig`.

Important practices to preserve when finalizing:

- `tenant_id` in `Query.context()` must come from server-side authentication, never raw request payloads.
- Open a dedicated Neo4j `Session` per retrieval and close it via try-with-resources. `Driver` is thread-safe and shared; `Session` is not thread-safe.
- Graph queries use parameters, fixed relationship types, bounded hops, and `LIMIT`.
- Graph-expanded results are tagged with `graph_hops` and `retrieval_mode`; never fabricate vector similarity scores if none were computed.
- Deduplicate by stable chunk ID; keep seed documents first, then append graph-expanded chunks.
- Enforce tenant checks on both seeds and neighbors, and ensure graph relations cannot bridge across unauthorized boundaries.
- Validate provenance, version, status, and citations before passing documents into generation.

`requireTrustedTenant` merely illustrates the contract. The application must construct `Query` after authenticating the principal, for example:

```java
Query query = Query.builder()
    .text(userQuestion)
    .context(Map.of("tenant_id", authenticatedPrincipal.tenantId()))
    .build();

List<Document> evidence = graphDocumentRetriever.retrieve(query);
```

Never let the LLM choose or alter this tenant context.

## 9. Integrating the Custom Retriever with RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` accepts a `DocumentRetriever`. Thus, a combined vector-and-graph retriever plugs cleanly into Modular RAG:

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

This is the standard integration when the retriever receives sufficient request metadata. For dynamic tenant scopes, verify that the advisor wiring forwards authenticated context into `Query.context()` seen by your custom retriever. Verify this with an integration test on your exact Spring AI version. If propagation is not guaranteed, orchestrate manually as shown earlier or pass scope explicitly via an adapter—never rely on `ThreadLocal` across async executors or reactive streams.

`RetrievalAugmentationAdvisor` also supports query transformers, document joiners, document post-processors, and query augmenters. You can add `CompressionQueryTransformer` pre-retrieval for follow-ups, a reranker after graph expansion, and `ContextualQueryAugmenter` for context formatting. Not every use case needs every module; add stages incrementally when metrics confirm improvement.

## 10. Cypher Patterns for Graph Queries

Graph retrieval often relies on fixed Cypher query patterns. Example finding services directly or indirectly dependent on a database:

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

This query bounds paths between one and three edges. In Cypher, variable-length relationships enable multi-hop traversals; always set an upper bound to avoid path explosion. Node labels, relationship types, and property names must match your constructed schema.

Example retrieving source documents proving a relationship:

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

The graph path supplies structural relationships; the returned chunk provides textual evidence. If an edge lacks `sourceChunkId` or equivalent provenance, mark that relationship as lacking full citation support.

## 11. Safe NL2Cypher

NL2Cypher lets a model translate natural-language questions into graph queries. It offers flexibility for structured questions while introducing extra risk surface.

Never execute model-generated queries directly. A safer pipeline:

1. Provide a concise schema and the list of permitted relationship types.
2. Have the model return a structured query draft with separate parameters—never concatenate user input into query strings.
3. Parse and validate the query against an allowlist or AST validator.
4. Permit read-only operations only; block `CREATE`, `MERGE`, `DELETE`, `SET`, `REMOVE`, `DROP`, and disallowed procedures.
5. Enforce tenant and document status filters.
6. Bound traversal depth, result rows, timeouts, and payload size.
7. Execute using a read-only Neo4j database account.
8. Validate results and provenance before generation.

Cypher parameters protect literal values such as entity names and tenant IDs, but they do not replace structural query validation. Labels and relationship types should normally come from fixed query templates or allowlists—never accept arbitrary schema identifiers generated by a model.

For recurring queries like "find services depending on X", a parameterized template is easier to test and operate than NL2Cypher. Reserve NL2Cypher for cases requiring flexible query shapes where the application enforces rigorous query validation.

## 12. Graph RAG and Citations/Provenance

Graphs help explain why two entities are linked, but only when edges preserve provenance. An answer like "Order API is impacted because it depends on Inventory Service, which reads from Stock Database" requires evidence for both edges.

Maintain a trace structure:

| Component | Information to Retain |
|---|---|
| Seed node | Chunk or entity ID found by vector/exact search |
| Path | Sequence of entities and relationships traversed |
| Fact | Relationship ID, confidence, validity window, and verification state |
| Evidence | Chunk ID, document ID, version, and location |
| Retrieval | Query, filters, hop count, limit, and result ranking |
| Generation | Which claim relies on which fact/evidence |

Do not cite only an entity node when readers need to verify a statement. Map relationships back to source chunks, then resolve verified titles, URIs, and positions via the document registry.

If multiple documents corroborate an edge, return multiple evidence IDs. If conflicting or refuting sources exist, never delete them simply because another edge has higher confidence; retain status and effective dates so retrieval evaluates them accurately.

## 13. Security in Graph RAG

Graph traversal can walk from an authorized node into unauthorized neighbors. Filtering only the final documents is insufficient if traversed paths already leak sensitive entity names, counts, or relationships.

Enforce these principles:

- Derive tenant and access scope from the authenticated principal.
- Apply policy filters across seeds, entities, relationships, and neighbor documents.
- For strictly isolated data, consider separate databases or dedicated per-tenant subgraphs.
- Use least-privilege Neo4j accounts; RAG query accounts normally need read-only access.
- Use Cypher parameters, fixed query templates, and schema allowlists.
- Bound depth, path counts, result counts, and query timeouts.
- Never allow an LLM to run write queries or arbitrary procedures.
- Treat LLM-extracted entities and relationships as candidate data requiring validation.
- Guard against prompt injection inside chunks; never let document text invoke tools or drive graph queries.
- Never expose internal metadata or cross-tenant details in contexts, citations, or public traces.

A graph query can traverse through a node owned by another tenant and arrive back at a chunk owned by the current tenant. If cross-tenant edges are forbidden, block them at every hop rather than filtering only the final nodes. Graph layout and query policies must align with your application's authorization model.

## 14. Limitations and Costs of Graph RAG

Graph RAG adds relationship navigation at the price of substantial engineering overhead.

| Limitation | Impact | Mitigation |
|---|---|---|
| Faulty entity extraction | Introduces nodes or edges absent from sources | Schema validation, provenance, review, and extractor tests |
| Faulty entity resolution | Merges distinct entities or creates duplicate nodes | Canonical IDs, namespaces, aliases, and source verification |
| Incomplete graph | Misses paths even when documents hold the facts | Track coverage and fall back to vector/full-text search |
| Stale graph | Returns outdated or superseded relationships | Versioning, valid-time tracking, re-ingestion, and edge retirement/updates |
| Path explosion | One seed fans out into too many nodes and chunks | Bound hops, edge types, fan-out, topK, and timeouts |
| Neighbor noise | Linked chunks do not help answer the question | Rerank, verify evidence, and cap context |
| Schema bias | Finds only relationships explicitly modeled | Monitor failed queries and evolve schema deliberately |
| Ingestion cost | LLM extraction, resolution, and graph writes raise cost/time | Batching, incremental updates, caching, and minimal edge types |
| Operational complexity | Requires managing graph schemas, indexes, backups, and consistency | Start with a narrow use case and prove value before scaling |
| Hard-to-interpret confidence | Similarity scores, extraction confidence, and hop distance differ in meaning | Keep signals distinct; never sum them arbitrarily |

Graph RAG is not automatically more accurate than vector RAG. When built from noisy extraction, retrieval can amplify errors by chaining multiple nodes across a single false edge. Provenance, validation, and question-level evaluation are therefore mandatory.

## 15. When Should You Use Graph RAG?

Graph RAG fits when questions depend on entity relationships, require multi-hop reasoning, or require explaining how conclusions connect to sources.

| Question Type | Appropriate Strategy |
|---|---|
| "What do the docs say about timeouts?" | Vector retrieval usually suffices |
| "Which services depend indirectly on database X?" | Vector seeds + graph traversal |
| "Who owns service A, and what other services does that team own?" | Entity retrieval + graph traversal |
| "How many orders contain product X?" | Structured database/graph query; avoid similarity search |
| "What are the top risk themes across the corpus?" | Community/cluster summaries + evidence retrieval |
| "Which document proves A depends on B?" | Graph path + provenance chunk |

Skip the graph when data consists mostly of independent passages, questions look for topically similar text, entity relationships play a minor role, or graph-building cost outweighs benefits. Start with vector search, log questions failing due to missing relationships, and introduce a graph specifically for those cases.

## 16. Evaluating Graph RAG

Evaluation must measure both retrieval quality and graph accuracy.

### 16.1. Evaluating Graph Construction

- Entity precision/recall: are extracted entities accurate and complete?
- Relation precision/recall: are relationship types and directions accurate?
- Entity resolution accuracy: are aliases merged cleanly?
- Provenance coverage: does every relationship trace back to a source?
- Freshness: are expired relationships updated or retired?
- Tenant isolation: do nodes and edges stay strictly scoped?

### 16.2. Evaluating Retrieval

- Recall@K and Precision@K of seed chunks.
- Multi-hop path recall: are the necessary intermediate links found?
- Path precision: are traversed paths valid under schema and source evidence?
- Entity disambiguation accuracy.
- Provenance completeness: do all critical edges have supporting chunks?
- Context size, duplicate rate, and share of graph-expanded chunks that are genuinely helpful.

### 16.3. Evaluating Answers

- Claim faithfulness: are statements backed by chunks/facts?
- Relation correctness: does the model interpret edge direction and type accurately?
- Citation coverage: does every edge or conclusion cite a source?
- Answer completeness on multi-hop questions.
- Abstention when graph edges are missing or sources conflict.
- Latency, token cost, and graph query cost.

Compare at least three setups on the same test set: vector-only, graph-only, and hybrid vector+graph. For hybrid, measure ablations across hop counts and edge types. Never judge solely on answer fluency; inspect exact paths and source citations.

## 17. Common Pitfalls and Fixes

| Symptom | Likely Cause | Fix |
|---|---|---|
| Vector seeds match, but graph fails to expand | Chunks lack entity links or IDs mismatch | Inspect `MENTIONS` links, canonical IDs, and ingestion lineage |
| Graph returns too many chunks | Excessive fan-out or overly broad edge traversal | Cap hops, relationship types, topK, and rerank |
| Answer merges two distinct same-named entities | Entity resolution lacks tenant/type/namespace | Use namespaced canonical IDs and disambiguation |
| Relationship lacks a source | Extraction pipeline omits provenance | Require source chunks on every fact prior to publish |
| Returns expired relationships | Missing valid-time or version handling | Filter by status and validity window |
| NL2Cypher query runs out of bounds | Executing raw LLM queries | Allowlist/AST validation, read-only account, and tenant filters |
| Graph-only misses fine details | Graph stores entities/edges without chunk text | Combine chunk retrieval and provenance |
| Graph RAG underperforms vector-only | Questions lack relational structure or extraction is noisy | Target appropriate question types, run ablations, and avoid forcing graphs |
| Non-deterministic results across runs | Graph mutates or queries lack deterministic tie-breakers | Track graph version/snapshot, query params, and tie-breakers |
| Cross-tenant leak via graph paths | Filtering only final documents, not intermediate nodes/edges | Enforce ACLs across every traversal hop or partition the graph |

## 18. Recommended Implementation Workflow for SPRING_AI_RAG

When adding Graph RAG to the module, follow this sequence:

1. Collect real user questions that vector-only retrieval misses due to missing relationships or multi-hop needs.
2. Define the entity types, relationship types, and provenance needed for those questions.
3. Choose Neo4j or an appropriate graph database; decide whether to share infrastructure with the vector store.
4. Ingest documents/chunks and embeddings using Spring AI `VectorStore` or `Neo4jVectorStore`.
5. Extract entities and relationships matching the schema; validate and resolve before writing to the graph.
6. Link chunks to entities, storing source ID, version, tenant, and validity windows.
7. Build a custom `DocumentRetriever` combining vector seeds with bounded Cypher traversal.
8. Enforce tenant/access filters at every step and use parameterized queries.
9. Merge, deduplicate, and rerank chunks while preserving path/provenance metadata.
10. Assemble model context containing both evidence chunks and sourced relationship paths.
11. Validate claims, citations, and answer boundaries post-generation.
12. Benchmark vector-only, graph-only, and hybrid; monitor quality, latency, cost, and graph freshness.

Start with a narrow domain, a handful of entity/relationship types, and a targeted multi-hop question set. Expand the schema, add community summaries, or introduce NL2Cypher only after benchmarks prove value. Treat the graph schema as a versioned data contract with migrations and tests.

## 19. Hands-On Exercise

Suppose a knowledge base holds these documents:

- Document A: `Order API` calls `Inventory Service`.
- Document B: `Inventory Service` reads data from `Stock Database`.
- Document C: `Backup Service` backs up `Stock Database`.
- Document D: `Billing Service` calls `Payment Gateway`.

A user asks: "If `Stock Database` goes down, which components in the order flow could be affected and who is responsible for backups?".

Complete the following steps:

1. Design the necessary `Document` and `Entity` nodes and relationship types.
2. Define canonical IDs and aliases for the entities.
3. Extract relationships from A, B, and C, attaching source chunks to each edge.
4. Create a vector index for chunks and retrieve seeds related to `Stock Database`.
5. Write a Cypher query expanding at most two hops from the seeds, with tenant filtering and result limits.
6. Return the source chunks supporting each edge along the path.
7. Compare results against vector-only retrieval on the same question.
8. Add another `Stock Database` entity owned by tenant B and verify no cross-tenant path is traversed.
9. Simulate an inaccurate or expired edge and design how the system detects it.
10. Measure multi-hop path recall, citation coverage, latency, and ingestion/retrieval cost.

The exercise succeeds when the system identifies the exact links in the graph, preserves source evidence for every edge, blocks cross-tenant access, and clearly states the boundaries of its conclusion.

## Conclusion

Pure vector retrievers locate semantically similar passages but do not natively model or traverse chains of relationships between entities. Graph RAG adds a knowledge graph to resolve entities, multi-hop paths, global themes, and fact provenance, while vector search remains valuable for finding entry points and chunk text. In Spring AI, you can use `Neo4jVectorStore` for embedding search, `DocumentRetriever` for custom retrieval, and `RetrievalAugmentationAdvisor` to wire the pipeline, with Neo4j Driver or Spring Data Neo4j handling graph queries. Graph RAG quality hinges on schema design, entity resolution, provenance, freshness, ACLs, and traversal bounds. Introduce a graph only when real evaluation queries demand relationships and hybrid retrieval demonstrably improves evidence coverage or explainability.

## References

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference: Neo4j Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html)
- [Spring AI API: DocumentRetriever](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html)
- [Neo4j Labs: GraphRAG](https://neo4j.com/labs/genai-ecosystem/graphrag/)
- [Neo4j Java Driver Manual: Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Cypher Manual: MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/match/)
- [Neo4j Cypher Manual: Parameters](https://neo4j.com/docs/cypher-manual/current/syntax/parameters/)
