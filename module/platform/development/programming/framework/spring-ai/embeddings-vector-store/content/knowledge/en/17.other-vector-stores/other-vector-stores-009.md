# Building a Capability Matrix and Identifying Operations Requiring Native Clients

Spring AI supports many vector stores so applications can share ingestion and similarity search operations. However, a common API does not give every backend the same data model or identical capabilities. Redis can combine vector search with full-text search; Elasticsearch and OpenSearch offer query DSL, analyzers, and aggregations; Neo4j links vectors with graph relationships; MongoDB Atlas searches vectors inside documents; Pinecone organizes data by index and namespace; Weaviate supports hybrid retrieval and named vectors.

`VectorStore` lets business code invoke common operations without depending directly on each database. When a backend-specific capability is needed, an application can access the native client exposed by the integration via `getNativeClient()`, or configure a separate client if the integration does not expose one. This decision should rest on a capability matrix: which operations are supported by the common API, which have dedicated Spring AI configuration, and which truly require the native API.

This lesson uses Spring AI 2.1.0 as its reference baseline. Integration lists, starters, and specific capabilities can change across Spring AI, server, and client library versions. When implementing, cross-check against the exact version in use.

After this lesson, you will be able to:

- Distinguish the `VectorStore` API from a backend's native API.
- Group vector stores by data model and search strengths.
- Compare filters, hybrid search, indexes, namespaces, partitions, and graph retrieval.
- Identify operations suited for the common API versus operations requiring a native client.
- Check `getNativeClient()` safely using `Optional`.
- Identify opt-in capabilities such as `upsert` and searching with application-supplied query embeddings.
- Design adapters to isolate backend dependencies in Spring Boot applications.
- Select a vector store based on workload, data, operations, and scalability.

## 1. The Boundary Between the VectorStore API and Native Clients

### 1.1. Common VectorStore Operations

`VectorStore` is an application-layer abstraction. Core operations include:

| Operation | Purpose |
|---|---|
| `add(List<Document>)` | Writes `Document`s; the store uses the configured `EmbeddingModel` to generate vectors |
| `upsert(List<EmbeddedDocument>)` | Writes `Document`s alongside precomputed embeddings; works only on stores implementing this capability |
| `delete(List<String>)` | Deletes by ID |
| `delete(Filter.Expression)` | Deletes by metadata filter if the backend supports the expression |
| `similaritySearch(SearchRequest)` | Searches by query text, `topK`, threshold, and filter |
| `similaritySearch(float[], SearchRequest)` | Searches using an application-supplied query vector; works only on supporting stores |
| `getNativeClient()` | Returns the native client wrapped in `Optional` if provided by the implementation |

`VectorStoreRetriever` exposes a read-only surface so components that only search cannot invoke mutating operations. You can inject `VectorStoreRetriever` into RAG services and keep `VectorStore` restricted to ingestion services.

Example:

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

Separating interfaces enforces least privilege. A retrieval-only service does not depend on `add` or `delete`.

### 1.2. A Common API Does Not Mean Every Capability Exists

Common operations are shared, yet the API cannot express every backend-specific feature. For example:

- Creating or deleting indexes, collections, namespaces, partitions, or search pipelines.
- Selecting analyzers, scoring profiles, sparse vectors, named vectors, or hybrid queries.
- Running aggregations, facets, graph traversals, or custom SQL/CQL.
- Controlling consistency, durability, replicas, TTL, or transactions.
- Tuning server-level HNSW, IVF, quantization, or query plan parameters.
- Managing tenants, aliases, backups, snapshots, and lifecycles.

Before reaching for a native client, check in order:

1. Does `VectorStore` or `VectorStoreRetriever` already provide the required operation?
2. Does the integration offer a property or builder option to configure that capability?
3. Is there a specialized Spring AI API for that capability?
4. If still insufficient, does the integration expose a native client via `getNativeClient()`?
5. If not, can you inject a separate SDK client sharing connection/authentication settings?

Do not use the native client merely because it exposes more methods. Whenever you drop down to a native API, application code takes direct responsibility for query syntax, mappings, version compatibility, and backend-specific semantics.

### 1.3. getNativeClient() Is an Optional Capability

In Spring AI 2.1, `VectorStore` defines a generic method:

~~~java
default <T> Optional<T> getNativeClient() {
    return Optional.empty();
}
~~~

Implementations may override this method to return a native client. Therefore:

- Never assume every `VectorStore` returns a client.
- Always handle the `Optional.empty()` case.
- Expect the exact client type for that specific implementation.
- Never cast `Object` blindly or use reflection to invoke APIs.
- Keep native clients out of general business services; place them behind backend-specific adapters.

Example with a concrete Redis bean:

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
                // Use the Redis client for Redis-specific commands,
                // such as inspecting search index information.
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

This snippet illustrates `Optional` handling; specific Redis command invocations depend on the client version managed by Spring AI in your project.

## 2. Vector Store Categories in Spring AI

Spring AI 2.1.0 includes numerous integrations, which can be grouped by underlying data system:

| Category | Representative Backends | Data Characteristics |
|---|---|---|
| Search engines | Elasticsearch, OpenSearch, Redis, Typesense | Vector search combined with full-text, filters, aggregations, or query DSL |
| Document databases | MongoDB Atlas, Couchbase | Vectors stored inside documents; supports combined document and field queries |
| Graph databases | Neo4j | Vectors attached to nodes; expandable via relationships and Cypher |
| Distributed databases | Apache Cassandra | CQL, partition/clustering keys, SAI, and vector similarity |
| Dedicated vector databases | Pinecone, Weaviate, Chroma | Focused on collections/indexes, vectors, metadata, and retrieval |
| Cloud search / managed retrieval | Azure AI Search, Amazon Bedrock Knowledge Bases | Managed index or retrieval pipeline services |
| Vector-capable databases | MariaDB, Oracle, Oracle Coherence, GemFire | Combines vectors with native platform data and query engines |
| Object storage vectors | Amazon S3 Vectors | Vector storage integrated into AWS storage services |

Additionally, `SimpleVectorStore` serves demos and testing; it is not designed for production. Azure Cosmos DB has an external integration maintained by the Azure Cosmos DB team and should not be confused with starters included in Spring AI core.

This list reflects integrations documented as of Spring AI 2.1.0. Not every integration offers identical support for `upsert`, precomputed query embeddings, filters, or native clients.

## 3. Capability Comparison Matrix by Backend

The strengths and native-client columns below serve as selection guidance. A capability may have a builder or property option before requiring native API calls.

| Backend | Model and Strengths | Suitable Common API | When to Use the Native Client |
|---|---|---|---|
| Redis | Hash/JSON, HNSW or FLAT, KNN/range search, and full-text | Add, similarity search, filters on declared metadata fields | `FT.CREATE`, `FT.INFO`, `FT.SEARCH`, aggregations, index/key/TTL management, and specialized Redis Search queries |
| Elasticsearch | Document index, dense vectors, lexical search, analyzers, and aggregations | Vector search, portable filters, upsert on supporting integrations | Custom mappings, analyzers, aliases, rescoring, script scores, aggregations/facets, and query DSL |
| OpenSearch | k-NN, lexical/hybrid search, index pipelines, and analytics | Vector search, portable filters, exact/approximate selection via config | Advanced query DSL, search pipelines, hybrid score normalization, aliases, index settings, and aggregations |
| MongoDB Atlas | Vectors inside documents, `$vectorSearch`, and full-text search | Add/search/filter, upsert in supporting versions | Aggregation pipelines, compound filters, index definitions, projections, `$lookup` joins, and complex document operations |
| Couchbase | JSON documents, Search Service, SQL++, and vector search | Add/search/filter via SQL++ filter translation | Custom SQL++, `SearchIndexManager`, FTS/hybrid queries, facets, and key-value durability |
| Neo4j | Embeddings on nodes, vector indexes, and graph relationships | Basic similarity search and filtering | Cypher traversal, path queries, graph expansion, transactions, and combining vector hits with relationships |
| Cassandra | CQL tables, partition/clustering keys, SAI, and JVector | Add/search/filter per supported schema | Custom CQL, schema/keyspaces, TTL, consistency, batching, partition design, and business table queries |
| Pinecone | Indexes, namespaces, dense/sparse vectors, and metadata | Add/search/filter; store-scoped namespace configuration | Index/namespace management, index statistics, sparse-dense hybrid queries, query options, and admin operations |
| Weaviate | Collections/objects, vectors, metadata, hybrid search, and multi-tenancy | Add/search/filter on configured fields | Named vectors, tenant lifecycle, BM25/vector hybrid, generative search, consistency, and specialized object queries |
| Chroma | Collections, embeddings, metadata, and vector queries | Basic add/search/filter | `where_document`, `include` fields, collection lifecycle, persistence, and custom query options |
| Azure AI Search | Search indexes, vector fields, OData filters, lexical/semantic search | Portable add/search/filter | Semantic configurations, scoring profiles, facets, suggesters, vector profiles, index admin, and advanced hybrid queries |
| Amazon Bedrock Knowledge Bases | Retrieval over AWS-managed knowledge bases | Store-configured similarity search | `BedrockAgentRuntimeClient` for `Retrieve`/`RetrieveAndGenerate`, and separate control-plane clients for knowledge base management |
| Typesense | Collections, vector queries, and text search | Add/search/filter within integration scope | Multi-search, facets, typo tolerance, sorting, grouping, and custom query parameters |
| MariaDB / Oracle / GemFire / Coherence | Vector search inside the corresponding database or data platform | `VectorStore` operations implemented by each integration | SQL, stored procedures, graph/relational joins, index management, transactions, and platform-specific features |

### 3.1. Redis: When You Need Cache, Text, and Vectors Together

Redis Search can store vectors alongside metadata in Hashes or JSON. The Spring AI integration lets you select HNSW or FLAT, distance metrics, and several HNSW parameters. Portable filters translate into Redis query syntax.

One important detail: metadata fields used in filters must be declared with appropriate types such as `TAG`, `TEXT`, or `NUMERIC`. `RedisVectorStore` also returns only metadata fields registered in `metadataFields`; if a field must appear in search results, register it explicitly rather than declaring only filter fields.

The native Redis client fits when you need index management outside Spring AI config, `FT.INFO` inspection, full-text queries, aggregations, radius search, or combining vectors with other Redis structures like TTL, streams, and caches. For simple `Document` additions and similarity search, `VectorStore` is usually sufficient.

### 3.2. Elasticsearch and OpenSearch: When Retrieval Is Part of a Search Platform

These two engines fit applications that already use search indexes, analyzers, lexical queries, and search observability. Spring AI maps portable metadata filters to each engine's query syntax. This does not mean the entire Elasticsearch Query DSL or OpenSearch Query DSL is represented inside `SearchRequest`.

Use the native client when you need to:

- Create mappings with specialized field types, analyzers, or vector configurations.
- Manage index aliases and rollovers.
- Run hybrid searches combining BM25 and vector scores with custom strategies.
- Use rescoring, script scores, pipelines, or aggregations/facets.
- Control exact/approximate k-NN and low-level index settings.

Elasticsearch and OpenSearch have distinct client SDKs. Never use one engine's client against the other merely because their APIs look similar.

### 3.3. MongoDB Atlas and Couchbase: When Vectors Belong to Business Documents

MongoDB Atlas Vector Search stores embeddings inside documents and uses `$vectorSearch` in aggregation pipelines. Spring AI supports basic schema/index setup, declared filter fields, and `Document` retrieval. When compound aggregations, `$lookup`, custom projections, or complex index administration are needed, the native MongoDB client is more suitable.

Couchbase stores `Document`s in buckets/scopes/collections and uses the Search Service. The integration supports filter expressions translated into SQL++ filters. The native Couchbase SDK helps when joining via SQL++, managing search indexes, combining FTS and vector search, or using key-value APIs with durability levels.

### 3.4. Neo4j: When Answers Require Entity Relationships

Neo4j stores embeddings on nodes and uses vector indexes to find nodes close to a query. Its distinct strength is traversing relationships after finding nodes to retrieve related systems, owners, dependencies, events, or referenced documents.

`VectorStore` returns only `Document`s through the abstraction. When business logic needs queries like “find similar services and fetch dependent nodes within two relationship hops,” use the Neo4j Driver and Cypher inside a graph retrieval adapter.

### 3.5. Cassandra: When You Need Distributed Data and Partition Control

`CassandraVectorStore` operates on keyspaces/tables, partition keys, clustering keys, and metadata columns. Filtering on a metadata column requires that column to be part of the primary key or backed by an SAI index per integration guidance.

A native `CqlSession` is necessary to control schemas, CQL, TTL, consistency, partition keys, or combine vector retrieval with other business tables. Design partition keys around Cassandra access patterns; do not expect vector search to replace proper data partitioning.

### 3.6. Pinecone, Weaviate, and Chroma: When Using Dedicated Vector Databases

Pinecone organizes data by indexes and namespaces. Namespaces separate logical scopes, while metadata filters narrow candidates. The native Pinecone client fits index/namespace administration, index stats, sparse-dense queries, and parameters absent from `SearchRequest`.

Weaviate organizes objects inside collections and supports vector configuration, metadata filters, and hybrid capabilities. When you need named vectors, tenant lifecycles, BM25/vector fusion, or consistency options, check the integration's builder/API first; if unexposed, use `WeaviateClient`.

Chroma fits collection-based models and basic vector operations. The native client helps when you need `where_document`, `include` fields, collection lifecycles, persistence, or custom query options not represented by `VectorStore`.

### 3.7. Azure AI Search and Bedrock Knowledge Bases: When Choosing Managed Services

Azure AI Search combines vector search with full-text, semantic ranking, OData filters, scoring profiles, and facets. `AzureVectorStore` fits basic ingestion and similarity search. `SearchClient` or `SearchIndexClient` is necessary for advanced index design, semantic configurations, scoring profiles, suggesters, or hybrid queries.

Amazon Bedrock Knowledge Bases is a different model: AWS manages large portions of the ingestion and retrieval pipeline. The Spring AI integration focuses on similarity search. When an application needs `Retrieve` or `RetrieveAndGenerate` with custom configurations, use `BedrockAgentRuntimeClient`; creating or modifying knowledge bases and data sources belongs to the control plane and requires dedicated management clients rather than the runtime client.

## 4. Decision Table: Which Operations Need a Native Client?

| Need | Use Common API First? | When Native Is Needed |
|---|---|---|
| Add `Document`s and generate embeddings | Yes: `VectorStore.add` | When bulk APIs or specialized write options are needed |
| Delete by ID | Yes: `VectorStore.delete(List<String>)` | When complex query-based deletion or native bulk delete is needed |
| Top-K similarity search | Yes: `similaritySearch(SearchRequest)` | When custom query vectors, search profiles, or custom ranking options are needed |
| Basic metadata filtering | Yes: `Filter.Expression` | When non-portable operators, nested queries, or backend-specific expressions are needed |
| Upsert precomputed embeddings | Check support first | When the store lacks support or custom bulk/upsert semantics are needed |
| Search with precomputed query vector | Check support first | When the store lacks support or custom query parameters are needed |
| Hybrid lexical + vector | Only if exposed by integration | When BM25/vector fusion, RRF, reranking, or custom query pipelines are needed |
| Sparse/named/multiple vectors | Only if exposed by integration | When selecting vector fields, named vectors, or sparse queries |
| Collection/index/schema management | Usually outside `VectorStore` API scope | Use admin client or migrations |
| Aggregations/facets/grouping | Only if exposed by integration | Use query DSL or native aggregations |
| Graph traversal/SQL/CQL/joins | No | Use the database's native query API |
| Consistency, TTL, durability, replicas | Depends on integration config | Use native client when control beyond exposed options is required |
| Backups, snapshots, aliases, reindexing | No | Use backend admin or infrastructure APIs |

The guiding rule is to keep common operations on the shared API and switch to native APIs precisely at capability boundaries. Never rewrite an entire retrieval service simply because one index-management step needs a native client.

## 5. Opt-In Capabilities: Upsert and Precomputed Query Embeddings

Spring AI 2.1 introduces two useful operations when an application runs its own embedding pipeline:

- `upsert(List<EmbeddedDocument>)`: persists `Document`s alongside precomputed vectors.
- `similaritySearch(float[] queryEmbedding, SearchRequest)`: searches using a precomputed query vector.

Neither operation is guaranteed across all `VectorStore` implementations. The interface defaults may throw `UnsupportedOperationException`; invoke them only after confirming your implementation supports them.

Per Spring AI 2.1.0 documentation, these two operations are implemented on the following stores:

| Store | Upsert Precomputed Vectors | Search with Precomputed Query Vector |
|---|---:|---:|
| PGVector | Yes | Yes |
| Redis | Yes | Yes |
| Elasticsearch | Yes | Yes |
| Qdrant | Yes | Yes |
| OpenSearch | Yes | Yes |
| Neo4j | Yes | Yes |
| MongoDB Atlas | Yes | Yes |
| Typesense | Yes | Yes |
| MariaDB | Yes | Yes |
| Chroma | Yes | Yes |
| Couchbase | Yes | Yes |

This table reflects Spring AI 2.1.0 status; check your exact release before relying on these capabilities. Do not infer that Cassandra, Pinecone, Weaviate, Azure, or Bedrock support them merely because they implement `VectorStore`.

Example:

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

This example assumes the chosen backend implements both capabilities. Otherwise, handle `UnsupportedOperationException` or pick a supporting integration.

### 5.1. Guaranteeing a Shared Embedding Space

Vectors sharing the same dimension do not necessarily inhabit the same embedding space. Writing vectors from model A and querying with model B of the same dimension may still execute without error in the database, yet rankings become meaningless.

Track and govern:

- Model ID and version.
- Dimensions.
- Normalization settings.
- Distinct input types for documents and queries if required by the provider.
- Index similarity metric.
- Preprocessing pipeline version.

Store `embedding_model` and `embedding_version` in metadata or a collection/index catalog. When changing models, run migrations or separate indexes/namespaces properly; never mix vector spaces just because dimensions match.

## 6. Metadata Filters: Portable Syntax, Not Absolute Portability

Spring AI provides a filter DSL to avoid writing per-backend queries:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

SearchRequest request = SearchRequest.builder()
    .query("Access revocation procedure")
    .topK(10)
    .filterExpression(
        b.and(
            b.eq("tenant_id", "tenant-42"),
            b.eq("status", "published")
        ).build()
    )
    .build();
~~~

Each integration translates the expression into native syntax: Redis query syntax, Elasticsearch query string, OpenSearch query, Azure OData, Cassandra CQL, Couchbase SQL++, or Pinecone filter objects. Consequently, the exact same Java expression does not guarantee identical performance or semantics across every backend.

Differences to verify:

- Data types: `TAG`/`TEXT`/`NUMERIC`, `keyword`/`text`, JSON/scalars.
- Null comparisons and missing fields.
- Arrays, nested objects, and membership operators.
- Case sensitivity vs. case insensitivity.
- Pre-filtering vs. post-filtering relative to ANN search.
- Which fields must be pre-declared or pre-indexed.
- Which operators are not yet implemented by a given integration.

Spring AI documentation notes that some operators such as `IS NULL` and `IS NOT NULL` are not available across all vector stores. In Redis, metadata fields must declare explicit names and types; in Cassandra, metadata columns need a primary key or SAI index; in MongoDB Atlas, filterable metadata fields must be declared in the index definition.

### 6.1. Authorization Must Never Be Delegated to the Client

Tenant filters and access permissions must be constructed from the server-side security context. Never concatenate filter strings from user input. Native clients must likewise never bypass authenticated hard constraints.

If a business query requires a non-portable filter, build an adapter that accepts validated criteria objects and translates them into native queries. Never accept raw query DSL from HTTP requests.

## 7. Example Adapter Design for Native Capabilities

Business services should not know concrete classes from Redis, Elasticsearch, Neo4j, or Pinecone. Isolate those dependencies inside a dedicated adapter:

~~~java
public interface KnowledgeSearchExtensions {

    List<Document> searchWithHybridRanking(
        String question,
        SearchScope scope,
        int topK
    );
}
~~~

An Elasticsearch implementation can use `ElasticsearchVectorStore` for standard searches and `ElasticsearchClient` for advanced hybrid queries:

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

        // 1. Fetch candidate pool via VectorStore.
        // 2. Use native ElasticsearchClient if query DSL,
        //    lexical retrieval, rescoring, or aggregations are needed.
        // 3. Map results back to application Documents.
        throw new UnsupportedOperationException(
            "Implement the Elasticsearch-specific query for this deployment"
        );
    }
}
~~~

This adapter snippet is a structural skeleton illustrating architectural boundaries, not a complete production query. Actual query DSL structure must match your project's mappings and Elasticsearch Java Client version.

Benefits:

- Business services depend only on application interfaces.
- Backends can be swapped without rewriting core business flows.
- Native queries are centralized for testing and upgrades.
- Authorization, logging, timeouts, and error mapping are applied consistently.

### 7.1. Do Not Create a Second Native Path for Every Operation

When an operation already exists on `VectorStore`, use it unless there is a measured reason to drop down to native APIs. Maintaining two write paths risks divergence in IDs, metadata mappings, retries, transactions, and observability.

Name native operations after business capabilities, such as:

- `searchWithHybridRanking`
- `traverseRelatedEntities`
- `createSearchIndex`
- `fetchDocumentAggregates`
- `configureTenantNamespace`

Avoid vague interfaces like `executeNativeQuery(String query)` that couple the business layer directly to a query language and open injection risks.

## 8. Backend Shortlist by Workload

| Workload | Shortlist Candidates | Why Consider |
|---|---|---|
| Already running Redis and need cache + vectors + text | Redis | Shared infrastructure; Redis Search offers KNN and full-text |
| Already running Elasticsearch/OpenSearch | Elasticsearch or OpenSearch | Combines lexical, vector, analyzers, and aggregations |
| Business data already in MongoDB | MongoDB Atlas | Co-located vectors with documents and aggregation pipelines |
| Multi-hop relationship queries needed | Neo4j | Combines vector candidates with graph traversal |
| Distributed data, high write throughput | Cassandra | Partitioned distribution and vector search |
| Want a managed vector service | Pinecone or Weaviate Cloud | Minimizes database operations |
| Need hybrid search and flexible object schemas | Weaviate | Vector, metadata, and lexical/hybrid retrieval |
| Want vector search within enterprise cloud search | Azure AI Search | OData filters, semantic ranking, scoring profiles |
| Already operating Couchbase | Couchbase | Leverages document model, SQL++, and Search Service |
| Retrieval managed by AWS Knowledge Base | Bedrock Knowledge Bases | Uses managed pipeline and AWS runtime APIs |

A shortlist never replaces benchmarking. Evaluate candidates on identical data, `EmbeddingModel`, query sets, filters, `topK`, Recall@K, p95 latency, ingestion throughput, and operational cost.

## 9. Decision Process for Adopting a Native Client

Before introducing a native client into a service, answer these questions:

1. Is the operation already covered by `VectorStore` or `VectorStoreRetriever`?
2. If not, does the integration expose a property or builder option?
3. Does the backend expose a native client via `getNativeClient()`?
4. Must the native operation share the same transaction or security scope?
5. Can native results be cleanly mapped back to `Document`s or application DTOs?
6. Are tests in place for filters, tenants, versions, and error handling?
7. Are latency and errors on the native path observable?
8. When upgrading Spring AI or SDKs, who owns updating the adapter?

Introduce a native client only when that capability delivers clear value or cannot be expressed through the common API. Never convert an entire codebase to native APIs just to access one minor feature.

## 10. Security and Operations When Using Native Clients

Native clients can grant broader permissions than `VectorStore`. Enforce strict controls:

- Use least-privilege service accounts.
- Separate read/search permissions from index create/delete permissions.
- Never log API keys, passwords, or raw connection strings.
- Enforce TLS and proper secret management.
- Apply timeouts, retries, and circuit breakers matching SDK semantics.
- Keep tenant filters server-side and test across multiple tenants.
- Parameterize queries; never concatenate input into SQL, CQL, Cypher, OData, or query DSL.
- Log backend, index/collection, query type, and latency without logging sensitive content.
- Manage indexes and schemas via migrations or deployment pipelines.

If a native operation alters index mappings or schemas, evaluate compatibility with Spring AI's `VectorStore`. A heavily customized index may violate the integration's default schema assumptions.

## 11. Migrating Between Vector Stores

Moving from backend A to backend B involves more than swapping a dependency. Map every dimension:

| Component | What to Verify During Migration |
|---|---|
| ID | Format and determinism |
| Content | Content field mapping and null/empty rules |
| Metadata | Nested objects, arrays, numeric types, nulls, and reserved fields |
| Embedding | Dimensions, model/version, normalization, and metric |
| Filter | Supported operators, null semantics, and metadata indexes |
| Ranking | Similarity/distance scores, thresholds, and tie-breaking |
| ANN index | Index type, build parameters, recall, and latency |
| Multi-tenancy | Namespaces, partitions, payload filters, or tenant keys |
| Consistency | Read-after-write guarantees, replicas, and visibility |
| Lifecycle | Deletes, upserts, TTL, compaction, backups, and restores |

Safe migration workflow:

1. Lock down a backend-neutral application-level schema.
2. Export data with deterministic IDs, metadata, and embedding profiles.
3. Provision target collections/indexes with matching dimensions and metrics.
4. Ingest data and verify counts, IDs, metadata, and vector dimensions.
5. Run a standard evaluation query suite on both backends.
6. Compare Recall@K, nDCG, latency, and filter correctness.
7. Run shadow traffic or canary rollouts.
8. Cut over traffic once quality thresholds are met.
9. Keep a rollback path and retire the old backend only after verifying recovery.

Do not compare raw similarity scores across two backends if normalization rules differ. Compare ranking order, relevance judgments, and query behavior instead.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming all `VectorStore`s share identical features | Calling methods unsupported by the implementation | Check capabilities per version |
| Calling `upsert` on every store | Risk of `UnsupportedOperationException` | Verify the list of supporting stores |
| Calling `getNativeClient()` without checking `Optional` | Missing client errors or implementation-coupled code | Inspect `Optional` and use the right type |
| Using native clients directly across every service | Backend coupling spreads through the codebase | Place native operations behind an adapter |
| Assuming filter DSL has identical semantics in all DBs | Different filter results or query errors | Verify translators and test per backend |
| Failing to declare metadata fields/indexes | Filters fail or perform poorly | Declare fields and create required indexes |
| Sharing dimensions across different embedding models | Queries return plausible-looking yet semantically wrong hits | Govern embedding spaces and versions |
| Building query DSL strings via user input concatenation | Injection vulnerabilities and unauthorized data access | Parameterize and construct filters server-side |
| Using `SimpleVectorStore` in production | No scalability or data durability | Select a production-grade backend |
| Keeping the same threshold after switching backends | Different similarity score semantics | Recalibrate thresholds on a relevance set |
| Treating Bedrock Knowledge Base as a CRUD store | Expecting mutations not provided by the integration | Use appropriate knowledge base management APIs |
| Letting apps initialize indexes on every instance startup | Race conditions and unintended schema changes | Use migrations or explicit deployment steps |

## Takeaways

- `VectorStore` standardizes `add`, `delete`, and `similaritySearch`; `VectorStoreRetriever` provides read-only access.
- `getNativeClient()` is an optional capability returning `Optional`; not every store exposes a client.
- A common API cannot replace query DSL, graph traversal, aggregations, namespaces, partitions, consistency controls, or index management.
- Redis fits combining vectors, full-text, and caching; Elasticsearch/OpenSearch fit when search DSL and hybrid ranking are central.
- MongoDB Atlas and Couchbase fit document-centric vectors; Neo4j fits graph traversal; Cassandra fits CQL and partitioned distribution.
- Pinecone, Weaviate, and Chroma each carry distinct collection/vector models; Azure AI Search and Bedrock Knowledge Bases offer managed options.
- Spring AI 2.1.0 supports `upsert` and precomputed query embeddings on a specific subset of stores; always verify before calling.
- Metadata filters are portable syntactically, yet data types, operators, and performance remain backend-dependent.
- Encapsulate native clients behind adapters, keeping authorization and tenant scoping strictly server-side.
- Select backends and native API boundaries by benchmarking identical workloads rather than relying solely on feature checklists.

## References

- [Spring AI 2.1 – Vector Stores Reference](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore` API, `VectorStoreRetriever`, native clients, and integrations.
- [Spring AI 2.1.0 GA announcement](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): changes around `upsert` and searching with application-provided embeddings.
- [Spring AI – Redis](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html): metadata fields, HNSW/FLAT, full-text search, and native Redis client.
- [Spring AI – Elasticsearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html): index mappings, similarity, metadata filters, and Elasticsearch client.
- [Spring AI – OpenSearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html): exact/approximate k-NN, filters, and OpenSearch client.
- [Spring AI – MongoDB Atlas](https://docs.spring.io/spring-ai/reference/api/vectordbs/mongodb.html): `$vectorSearch`, indexes, metadata filters, and `MongoClient`.
- [Spring AI – Couchbase](https://docs.spring.io/spring-ai/reference/api/vectordbs/couchbase.html): bucket/scope/collection, SQL++ filters, and Search Service.
- [Spring AI – Neo4j](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html): vector indexes, graph database, and native `Driver`.
- [Spring AI – Apache Cassandra](https://docs.spring.io/spring-ai/reference/api/vectordbs/apache-cassandra.html): CQL, partition keys, SAI, and native `CqlSession`.
- [Spring AI – Pinecone](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html): indexes, namespaces, metadata filters, and native client.
- [Spring AI – Weaviate](https://docs.spring.io/spring-ai/reference/api/vectordbs/weaviate.html): collections/objects, metadata filters, and native `WeaviateClient`.
- [Spring AI – Azure AI Search](https://docs.spring.io/spring-ai/reference/api/vectordbs/azure.html): OData filters, index fields, and `SearchClient`.
- [Spring AI – Amazon Bedrock Knowledge Bases](https://docs.spring.io/spring-ai/reference/api/vectordbs/bedrock-knowledge-base.html): managed retrieval and `BedrockAgentRuntimeClient`.
